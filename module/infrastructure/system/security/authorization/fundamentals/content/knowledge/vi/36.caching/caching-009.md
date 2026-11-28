# Cache stampede trong hệ thống phân quyền

**Cache stampede** (còn gọi là *thundering herd* hoặc *cache dogpile*) xảy ra khi nhiều request cùng cần một dữ liệu/đáp án từ cache, nhưng entry tương ứng đang thiếu, vừa hết hạn hoặc vừa bị vô hiệu hóa. Thay vì một request tính toán rồi chia sẻ kết quả, hàng trăm request đồng thời truy vấn nguồn dữ liệu hoặc thực hiện cùng phép tính đắt tiền, gây quá tải và kéo dài thời gian phản hồi.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, đây là vấn đề của chương **Caching** khi tối ưu hóa việc ra quyết định phân quyền theo **chủ thể, hành động, tài nguyên và ngữ cảnh**. Các quyết định có thể cần tra cứu RBAC, ABAC, quyền ở mức đối tượng, tenant, policy và thông tin xác thực; do đó một đợt cache miss đồng thời có thể gây tải lớn lên policy engine, cơ sở dữ liệu hoặc dịch vụ quan hệ quyền.

Điểm cần giữ xuyên suốt: **chống cache stampede là tối ưu hiệu năng; tính đúng đắn của phân quyền luôn có ưu tiên cao hơn.** Đặc biệt, không được dùng một quyết định `ALLOW` đã cũ để che giấu sự cố cache nếu role đã bị thu hồi hoặc ngữ cảnh ABAC đã thay đổi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một key nóng (hot key) vừa hết hạn có thể tạo hàng loạt lần tính lại quyết định phân quyền.
2. Phân biệt cache stampede với cache penetration, hot key, stale authorization decision và lỗi cache invalidation.
3. Áp dụng request coalescing/singleflight, khóa phân tán, TTL jitter, giới hạn đồng thời và cách xử lý quá tải.
4. Thiết kế luồng kiểm tra quyền tại server bảo toàn ranh giới tenant, scope, phiên bản role/policy và điều kiện ABAC trong lúc xử lý stampede.
5. Kiểm thử đồng thời, mất kết nối cache, thu hồi quyền và tính đúng đắn của cache sau khi policy thay đổi.

## 1. Cache stampede diễn ra như thế nào?

Giả sử một dashboard gọi liên tục:

```text
authorize(user:u_42, action:project:read, resource:project:p_17,
          tenant:t_acme, policyRevision:v12)
```

Một quyết định trước đó được cache trong 20 giây. Đúng lúc entry hết hạn, 300 request cùng tới. Nếu mỗi request đều thấy `MISS` rồi gọi policy engine độc lập, có thể xảy ra:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant Cache as Decision cache
    participant PDP as Policy engine / DB
    A->>Cache: GET key
    B->>Cache: GET key
    C->>Cache: GET key
    Cache-->>A: MISS
    Cache-->>B: MISS
    Cache-->>C: MISS
    A->>PDP: evaluate cùng decision
    B->>PDP: evaluate cùng decision
    C->>PDP: evaluate cùng decision
    PDP-->>A: ALLOW
    PDP-->>B: ALLOW
    PDP-->>C: ALLOW
```

Thay vì một phép đánh giá quyền, hệ thống thực hiện ba phép trong sơ đồ; với thực tế hàng trăm hoặc hàng nghìn request, mức lãng phí lớn hơn nhiều. Một chính sách thường đòi hỏi nhiều phép đọc role assignment, group membership, ACL tài nguyên, thuộc tính của resource và phiên bản policy. Khi DB chậm vì tải tăng, các request tiếp tục chồng lên nhau, dẫn đến hiệu ứng dây chuyền.

### 1.1. Những thời điểm stampede thường xuất hiện

- **Cold start:** hệ thống vừa triển khai, cache trống, nhiều request cùng đổ vào endpoint.
- **TTL đồng loạt:** nhiều entry được tạo trong cùng thời điểm (ví dụ ngay sau deployment) và hết hạn cùng lúc.
- **Invalidation diện rộng:** admin thay đổi policy hoặc định nghĩa role, khiến hàng loạt decision key phải tính lại.
- **Cache node lỗi hoặc mất kết nối:** mọi instance chuyển sang nguồn quyền trong cùng thời điểm.
- **Một key quá nóng:** nhiều request lặp cùng phép kiểm tra, ví dụ cùng service principal dùng chung tài nguyên; một lần miss đủ tạo tải đột biến.
- **Truy vấn quyền theo danh sách:** một request cần kiểm tra quyền của hàng trăm tài nguyên; nhiều request song song có thể nhân số lần gọi policy engine.

Một mô hình gần đúng: nếu có `N` request đồng thời miss cùng key và một phép tính mất `L` mili giây, cách làm ngây thơ có thể tạo **xấp xỉ N phép tính** trong khoảng đó. Cơ chế gộp request trong *một tiến trình* có thể giảm thành **một phép tính cho cùng key tại cùng thời điểm trên tiến trình ấy**, nếu đầu vào và điều kiện dùng chung thực sự tương đương.

### 1.2. Phân biệt các vấn đề cache gần nhau

| Hiện tượng | Dấu hiệu | Cách xử lý chính |
| --- | --- | --- |
| **Stampede** | Nhiều request miss **cùng key** và tính lại đồng thời | Singleflight, khóa phân tán, giới hạn đồng thời |
| **Cache penetration** | Nhiều key không tồn tại hoặc không có khả năng cache, liên tục miss | Kiểm tra đầu vào, hạn chế truy vấn, negative caching khi an toàn |
| **Hot key** | Một key nhận lượng request rất cao, kể cả khi cache hit | Tối ưu đọc, phân tải, cache gần ứng dụng |
| **Stale decision** | Cache hit nhưng `ALLOW/DENY` không còn đúng | Revision, invalidation, TTL phù hợp, đánh giá lại khi cần |
| **Cache avalanche** | Hàng loạt key khác nhau hết hạn/cùng mất khả dụng | TTL jitter, phân bổ tải, phục hồi có kiểm soát |

Những vấn đề này có thể đồng thời xảy ra. Ví dụ một thay đổi policy làm invalidation hàng nghìn key; trong mỗi key nóng lại có nhiều request song song miss. Khi đó cần cả chiến lược phân tải trên diện rộng và gộp tính toán theo từng key.

## 2. Ràng buộc an toàn trước khi tối ưu

Đối với authorization, cache key không thể chỉ là `userId` hoặc `roleId`. Kết quả được xác định bởi bộ dữ kiện được policy sử dụng:

```text
Decision = evaluate(
  subject, action, resource, tenant, scope,
  roleAssignments, resourceAttributes,
  policyVersion, authenticationContext, environment
)
```

Ví dụ `u_42` có `project_editor` tại `p_17`, không có tại `p_19`. Nếu coalescing theo `(userId, action)`, request sửa tài liệu ở `p_19` có thể nhận nhầm kết quả `ALLOW` của `p_17`. Đây là lỗi BOLA/IDOR do **gộp sai đối tượng**, nghiêm trọng hơn việc hệ thống chậm.

| Thành phần phân quyền | Phải bảo toàn khi tạo key/gộp request |
| --- | --- |
| Chủ thể | `principalId`, loại danh tính, trạng thái xác thực và ủy quyền khi chính sách sử dụng |
| Hành động | Tên action chuẩn hóa: `document:read` khác `document:update` |
| Tài nguyên | Loại tài nguyên, ID, tenant, scope và quan hệ cấp đối tượng cần thiết |
| Chính sách | Phiên bản policy, phiên bản role/permission definition liên quan |
| Trạng thái quyền | Revision đáng tin cậy của role binding, ACL và group membership |
| ABAC | Thuộc tính tài nguyên, MFA, network zone, điều kiện thời gian và các dependency động khác |

**Chỉ gộp các request được phép dùng chung cùng một kết quả ở cùng một thời điểm.** Trường hợp policy dựa vào nonce, quota, số lần sử dụng, trạng thái chống gian lận hoặc thao tác một lần thì thường không nên chia sẻ/cached kết quả.

### 2.1. Ba nguồn sự thật khác nhau

1. **Danh tính:** mỗi request vẫn phải xác thực phiên/token theo cơ chế hệ thống; cache decision không thay bước này.
2. **Trạng thái quyền:** role assignment, ACL, membership, thuộc tính và policy được đọc từ nguồn có thẩm quyền với mức nhất quán thích hợp.
3. **Kết quả tạm thời:** cache quyết định chỉ được sử dụng khi phiên bản và ngữ cảnh của nguồn sự thật còn hợp lệ.

Khi actor bị thu hồi `tenant_admin`, việc vừa xảy ra stampede không phải lý do chấp nhận một `ALLOW` cũ. Nếu không xác minh được dữ kiện quyền tại thời điểm request, hệ thống phải xử lý lỗi một cách an toàn theo chính sách, chẳng hạn trả `503 Service Unavailable` cho sự cố hạ tầng. Không đổi lỗi hạ tầng thành `403` mang vẻ như một quyết định policy đã được đánh giá.

## 3. Các kỹ thuật giảm stampede

### 3.1. Singleflight: gộp các request đồng thời trong cùng instance

**Singleflight** hoặc *request coalescing* giữ một `Promise` đang tính cho mỗi key. Request đầu tiên tính; request sau cùng key **chờ cùng Promise**, thay vì gọi policy engine thêm lần nữa. Khi xong, Promise phải được xóa khỏi bảng in-flight, kể cả khi thất bại.

```text
100 request same key trên một instance
  -> 1 request trở thành leader (compute)
  -> 99 request follower chờ kết quả
  -> 1 lần gọi policy engine (nếu cùng trạng thái)
```

Ưu điểm là triển khai đơn giản, không cần khóa phân tán. Giới hạn là nếu có 8 instance, về lý thuyết vẫn có tối đa 8 leader cho cùng key; đồng thời, đầu vào phân quyền cần được chuẩn hóa và gắn revision tin cậy **trước khi** gộp. Nếu phần nạp ACL/role trước singleflight mới là nút thắt, cần xem lại phạm vi gộp, batch lookup hoặc cache dữ liệu phụ thuộc với mức nhất quán phù hợp.

### 3.2. Khóa phân tán: phối hợp nhiều instance

Nếu nhiều instance dùng chung Redis, có thể dùng một **lease** ngắn theo key để chỉ một instance chịu trách nhiệm tính lại và ghi cache:

```mermaid
flowchart TD
    A[Cache miss] --> B{Giành lease theo key?}
    B -- Có --> C[Leader đọc lại cache]
    C --> D{Đã có entry hợp lệ?}
    D -- Có --> E[Dùng entry còn hợp lệ]
    E --> H
    D -- Không --> F[Đánh giá policy từ nguồn tin cậy]
    F --> G[Ghi entry phù hợp TTL/revision]
    G --> H[Nhả lease nếu còn sở hữu]
    B -- Không --> I[Follower chờ có giới hạn + jitter]
    I --> J{Đã có entry hợp lệ?}
    J -- Có --> K[Trả entry]
    J -- Không --> L{Hết thời gian chờ?}
    L -- Không --> I
    L -- Có --> M[Fallback theo ngân sách tải, hoặc báo tạm thời không sẵn sàng]
```

Với Redis, thao tác nhận lease thường dùng `SET lockKey token NX PX leaseMs`. **Token phải ngẫu nhiên và riêng cho mỗi chủ sở hữu**; khi nhả lease, dùng lệnh nguyên tử chỉ xóa khi token vẫn khớp, tránh xóa nhầm lease của instance khác. Lease phải có hạn để tránh lock kẹt khi process crash.

Tuy nhiên, lease hết hạn trong lúc leader vẫn đang chạy có thể làm hai instance cùng tính; **khóa phân tán chủ yếu giảm tải, không đảm bảo exactly-once**. Với thao tác ghi trạng thái chung cần tính nhất quán mạnh, dùng phiên bản/fencing hoặc so sánh điều kiện khi ghi. Riêng quyết định phân quyền, điểm quyết định bảo mật vẫn là revision/ngữ cảnh tin cậy, không phải việc có giành được lock hay không. Follower không được xem việc giữ lock hoặc thấy lock hết hạn là bằng chứng `ALLOW`.

Giữ thời gian chờ có giới hạn. Khi leader chậm, đừng cho tất cả follower tự đồng loạt đánh giá: điều đó tạo một stampede thứ hai. Có thể giới hạn tổng số request được phép fallback, trả lỗi tạm thời hoặc áp dụng backpressure theo yêu cầu độ sẵn sàng của API.

### 3.3. TTL jitter: tránh hết hạn đồng loạt

Nếu đặt TTL cố định là 60 giây cho hàng nghìn key được tạo trong cùng khoảng thời gian, chúng có thể cùng hết hạn. TTL jitter chọn ngẫu nhiên một TTL **không vượt quá giới hạn an toàn**:

```text
maxAllowedTtl = min(configTtl, policyValidUntil - now, contextValidUntil - now)
actualTtl     = randomBetween(0.75 * maxAllowedTtl, maxAllowedTtl)
```

Các mốc chỉ minh họa; trong hệ thống thật, phải xét cả ngày hết hạn quyền, phiên xác thực, thời điểm MFA hết hiệu lực và ranh giới ABAC (ví dụ giờ làm việc kết thúc). Jitter phân tán thời điểm hết hạn, nhưng **không có tác dụng hợp thức hóa một kết quả stale** và không thay yêu cầu invalidation khi policy/role thay đổi.

### 3.4. Prewarming và cập nhật chủ động

Có thể chủ động nạp một số decision phổ biến sau deploy hoặc trước thời gian tải cao **khi biết chính xác đầu vào, policy version và trạng thái quyền**, để tránh cold start. Không nên tạo sẵn `ALLOW` chỉ vì một người dùng thường có quyền; prewarm cần đi qua cùng policy engine và các kiểm tra của đường request thật.

Với nhiều tenant, prewarming có thể tạo ra tải lớn và làm lộ thông tin nếu khóa không được cô lập. Giới hạn số key, ngân sách truy vấn và quyền của tiến trình chạy prewarm.

### 3.5. Giới hạn đồng thời, queue và load shedding

Singleflight giảm trùng lặp **trên cùng key**; nếu 10.000 request hỏi 10.000 key khác nhau, nó không giảm đáng kể tải. Khi đó cần:

- **Semaphore/concurrency limit** giới hạn số phép policy evaluation đồng thời cho mỗi instance hoặc trên toàn hệ thống.
- **Queue có kích thước và timeout giới hạn** để tránh tăng bộ nhớ vô hạn.
- **Rate limiting** theo principal, tenant, endpoint và nguồn gọi khi phù hợp, đồng thời tránh để một tenant độc chiếm tài nguyên.
- **Batch evaluation** khi policy engine hỗ trợ để xử lý nhiều resource cùng một lần mà vẫn kiểm tra từng resource.
- **Circuit breaker** đối với dịch vụ quyền đang lỗi, kèm một fallback an toàn; không tự động `ALLOW`.

Nếu vượt ngân sách xử lý, có thể trả `429` khi người gọi vượt giới hạn hoặc `503` khi dịch vụ không đủ năng lực. Phân biệt các lỗi này với `403` do policy từ chối.

### 3.6. Có nên dùng stale-while-revalidate?

Với cache thông thường, `stale-while-revalidate` trả dữ liệu cũ ngay lập tức và tính lại trong nền, giúp giảm stampede. **Đối với quyết định phân quyền, đây là kỹ thuật rủi ro cao.**

Nếu admin thu hồi role lúc 10:00:05 nhưng decision `ALLOW` cũ vẫn được phục vụ trong khi revalidate, người dùng có thể tiếp tục truy cập trái phép. Do đó:

| Loại kết quả | Khi stale | Hướng xử lý |
| --- | --- | --- |
| `ALLOW` cho hành động nhạy cảm | Có thể cấp quyền đã bị thu hồi | **Không phục vụ stale; kiểm tra mới từ nguồn đáng tin cậy** |
| `ALLOW` cho thao tác ít nhạy cảm | Vẫn có nguy cơ sai phạm vi hoặc ngữ cảnh | Chỉ cân nhắc nếu chính sách cho phép bounded staleness rõ ràng và đã xác minh revision/ngữ cảnh cần thiết |
| `DENY` | Có thể từ chối người vừa được cấp quyền | Chỉ dùng nếu chấp nhận độ trễ cấp quyền và phân biệt được quyết định policy với lỗi hệ thống |
| Lỗi/timeout | Không phải quyết định phân quyền | Không cache thành `ALLOW`; trả lỗi/fallback theo chính sách |

Trong phần lớn endpoint ghi/sửa/xóa dữ liệu, thao tác quản trị role và truy cập tài nguyên nhạy cảm, nên chọn **chờ kết quả mới có giới hạn hoặc fail closed** thay vì dùng `ALLOW` stale.

## 4. Triển khai singleflight an toàn ở server

Ví dụ TypeScript sau sử dụng `Map<string, Promise<Decision>>` để gộp các phép đánh giá đang chạy trong cùng một instance. Đây là **mã minh họa**, không phải thư viện đầy đủ để dùng nguyên xi cho production:

```ts
type Decision = {
  effect: "allow" | "deny";
  cacheable: boolean;
  obligations: string[];
  validUntilMs: number;
};

const inFlight = new Map<string, Promise<Decision>>();

async function singleflight(
  key: string,
  work: () => Promise<Decision>
): Promise<Decision> {
  const running = inFlight.get(key);
  if (running) return running;

  const task = work();
  inFlight.set(key, task);
  try {
    return await task;
  } finally {
    if (inFlight.get(key) === task) inFlight.delete(key);
  }
}

async function authorize(
  authenticated: AuthenticatedRequest,
  action: string,
  resourceRef: ResourceRef
): Promise<Decision> {
  // Lấy tenant từ danh tính đã xác thực, đọc policy/revision đủ mới;
  // kiểm tra scope, ABAC và ranh giới tenant trước khi tạo cache key.
  const facts = await loadTrustedAuthzFacts(authenticated, action, resourceRef);

  if (facts.sensitiveAction || !facts.dependenciesKnown) {
    return policyEngine.evaluate(facts); // Không cache hoặc dùng stale ALLOW.
  }

  const key = "authz:v4:" + sha256(canonicalJson({
    tenantId: facts.tenantId,
    principal: facts.principal,
    action: facts.action,
    resource: facts.resourceIdentity,
    scope: facts.scope,
    principalRevision: facts.principalRevision,
    resourceRevision: facts.resourceRevision,
    policyRevision: facts.policyRevision,
    context: facts.policyRelevantContext
  }));

  async function readValidCache(): Promise<Decision | null> {
    try {
      const entry = await cache.get(key);
      if (entry && entry.expiresAtMs > Date.now()) return entry.decision;
    } catch (err) {
      metrics.increment("authz_cache_read_error");
    }
    return null;
  }

  const hit = await readValidCache();
  if (hit) return hit;

  return singleflight(key, async () => {
    // Double-check: một request khác có thể đã điền cache.
    const secondHit = await readValidCache();
    if (secondHit) return secondHit;

    // Lỗi policy engine phải lan ra thành lỗi hệ thống thích hợp,
    // không được âm thầm chuyển thành ALLOW.
    const decision = await policyEngine.evaluate(facts);
    const maxTtlMs = 3_000; // Minh họa, không phải TTL khuyến nghị chung.
    const hardExpiryMs = Math.min(
      Date.now() + maxTtlMs,
      decision.validUntilMs,
      facts.contextValidUntilMs
    );
    // Jitter chỉ rút ngắn thời gian sống; giữ cứng mốc hết hạn.
    const ttlMs = Math.floor(
      (hardExpiryMs - Date.now()) * (0.75 + Math.random() * 0.25)
    );

    if (decision.cacheable && decision.obligations.length === 0 &&
        ttlMs > 0) {
      const expiresAtMs = Math.min(hardExpiryMs, Date.now() + ttlMs);
      const writeTtlMs = Math.floor(expiresAtMs - Date.now());
      try {
        if (writeTtlMs > 0) {
          await cache.set(key,
            { decision, expiresAtMs },
            { ttlMs: writeTtlMs }
          );
        }
      } catch (err) {
        metrics.increment("authz_cache_write_error");
      }
    }
    return decision;
  });
}
```

**Cần hiểu giới hạn của ví dụ:**

1. `loadTrustedAuthzFacts` có thể vẫn là bước đắt tiền trước singleflight. Cần đo chính xác nút thắt; có thể batch hoặc gộp phần đọc dữ liệu nếu biết chắc những request tương đương, nhưng không gộp mù quáng trước xác thực/kiểm tra tenant.
2. `Map` được giữ trong bộ nhớ tiến trình: khi nhiều instance chạy song song, mỗi instance có leader riêng. Cần theo dõi số in-flight key, giới hạn tài nguyên và cân nhắc distributed lease nếu policy engine là tài nguyên khan hiếm.
3. Revision trong key chỉ hữu ích nếu chúng **đủ mới**. Nếu role đã revoke nhưng `facts.principalRevision` vẫn đọc từ replica cũ, cache có thể trả `ALLOW` sai. Muốn thu hồi có hiệu lực ngay, cần snapshot nhất quán hoặc kiểm tra trực tiếp phù hợp.
4. Cache key phải phân biệt cả những context ảnh hưởng kết quả; thông tin có thời hạn phải giới hạn `validUntilMs`. Không đưa token, mật khẩu hoặc dữ liệu nhạy cảm thô vào key.
5. `ALLOW` kèm `obligations` (ví dụ bắt buộc xác thực lại hoặc ghi approval) được bỏ qua cache trong ví dụ để tránh quên thực thi nghĩa vụ.
6. Việc cùng chờ một Promise không miễn trừ timeout, hủy request và giới hạn số follower. Nếu policy engine ngừng phản hồi, hệ thống phải giải phóng tài nguyên và trả lỗi phù hợp.

### 4.1. Biến thể với distributed lease

Một cách triển khai ở nhiều instance:

```text
1. GET decisionKey, kiểm tra TTL + revision.
2. Nếu MISS, cố gắng SET lockKey randomToken NX PX leaseMs.
3. Leader:
     - GET lại decisionKey (double-check).
     - Đánh giá theo facts đủ mới.
     - Chỉ ghi decision với key/revision tương ứng, TTL an toàn.
     - Release lease bằng compare-token-and-delete nguyên tử.
4. Follower:
     - Chờ ngắn với jitter và có deadline.
     - GET lại decisionKey và xác minh revision + expiry.
     - Nếu deadline hết, đi qua fallback có giới hạn hoặc trả lỗi tạm thời.
```

Không dùng distributed lock như một cơ chế ủy quyền: người giữ lock **không có thêm quyền**, follower **không được mặc định `ALLOW`** vì leader đã bắt đầu tính. Trường hợp cả Redis và policy engine đều lỗi, hệ thống phải bảo vệ tài nguyên bằng cách từ chối xử lý thao tác có rủi ro hoặc trả lỗi hạ tầng.

## 5. Khi cấp hoặc thu hồi quyền làm phát sinh stampede

Thay đổi role, ACL, group membership, thuộc tính tài nguyên hoặc policy có thể vô hiệu hóa nhiều decision key. Dưới đây là trình tự mong muốn sau một lần **revoke**:

```text
T0: authorize(u_42, document:update, doc_17) = ALLOW
    cache chứa key phiên bản principalRev=81.

T1: Admin revoke project_editor của u_42 tại p_17.
    Transaction commit: assignment bị thu hồi,
    principalRev tăng từ 81 lên 82; ghi audit/outbox.

T2: 200 request update doc_17 tới cùng lúc.
    Mỗi request xác thực và lấy revision đủ mới (=82).
    Key mới khác key rev=81 => MISS.

T3: Singleflight/lease cho phép ít request đánh giá policy mới.
    Decision mới = DENY; các follower chỉ nhận DENY hợp lệ.

T4: Event invalidation dọn key rev=81; TTL cũng dần xóa cache cũ.
```

Trong thực tế, nếu revision ở `T2` còn bị đọc từ replica trễ hoặc cache invalidation đến chậm, cơ chế chống stampede **không sửa được** lỗi stale decision. Cần xác định cam kết nhất quán sau revoke trước khi chọn giải pháp: với các quyền cao, đường kiểm tra phải bảo đảm không tái dùng `ALLOW` đã bị thu hồi.

Ngược lại, một lần **grant** có thể khiến negative cache `DENY` đã cũ cản người được cấp quyền. Vấn đề có thể ít nghiêm trọng hơn stale `ALLOW`, nhưng vẫn ảnh hưởng tính đúng đắn và trải nghiệm. Revision và invalidation cần áp dụng cho cả hai hướng.

### 5.1. Tại sao không nên tắt kiểm tra quyền khi quá tải?

Một anti-pattern thường gặp là:

```ts
// SAI: lỗi cache/PDP không phải bằng chứng được cấp quyền.
if (cacheUnavailable || policyTimeout) {
  return { effect: "allow" };
}
```

Đường khôi phục đúng cần tách riêng:

- **Cache lỗi, policy engine còn hoạt động:** đánh giá trực tiếp với số lượng đồng thời được giới hạn.
- **Cache hoạt động, entry đã hết hạn:** không trả `ALLOW` stale cho thao tác nhạy cảm; thực hiện kiểm tra mới.
- **Policy engine hoặc dữ kiện quyền không sẵn sàng:** không tự sinh quyết định cho phép; phản hồi lỗi hoặc từ chối thao tác theo chính sách fail closed.
- **Request bị từ chối do policy:** trả `403` thích hợp, và ghi log/audit đúng loại từ chối.

Sự chậm trễ là vấn đề vận hành; bỏ qua phân quyền sẽ biến sự cố hiệu năng thành sự cố an ninh.

## 6. Giám sát và chẩn đoán

Chỉ số `cache_hit_rate` thấp chưa đủ chứng minh stampede, vì nhiều request duy nhất cũng tạo miss. Cần đo mối tương quan giữa **số request miss cùng key** và **số lần thật sự đánh giá policy**.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `authz_cache_hit_rate`, `authz_cache_miss_rate` | Quan sát tình trạng cache theo endpoint/tenant |
| `authz_singleflight_leader_total` | Số lần một instance thực sự tính lại key |
| `authz_singleflight_join_total` | Số request được gộp chờ leader |
| `authz_singleflight_wait_ms` | Thời gian follower chờ, đặc biệt p95/p99 |
| `authz_policy_eval_total`, `authz_policy_eval_ms` | Tải và độ trễ của policy engine/DB |
| `authz_inflight_keys`, `authz_waiters` | Số key đang tính và số follower chờ |
| `authz_lock_acquire_failed_total`, `authz_lease_expired_total` | Tranh chấp và sự cố distributed lease |
| `authz_invalidation_delay_ms`, `authz_stale_decision_detected_total` | Độ mới của trạng thái quyền và nguy cơ bảo mật |
| `authz_overload_reject_total`, `authz_cache_error_total` | Backpressure và lỗi hạ tầng cache |

Ví dụ: nếu 500 request cùng miss một key trong 100 ms mà policy engine thực hiện 500 lần cùng một đánh giá, đó là dấu hiệu rõ của stampede. Nếu chính sách vẫn thực thi đúng nhưng p99 tăng, cần tối ưu đồng thời. Nếu quyết định cũ tiếp tục được phục vụ sau revoke, đó là **lỗi tính đúng đắn cần ưu tiên xử lý**.

Đối với log, liên kết `request_id`, `trace_id`, `tenant_id`, action, loại tài nguyên, revision và trạng thái `cache_hit`/`singleflight_follower`/`policy_evaluated`. Không ghi raw JWT, session token hay thông tin nhạy cảm; chỉ dùng định danh/giá trị đã giảm thiểu phù hợp chính sách log. Audit các thao tác cấp/thu hồi role phải được ghi tại nguồn thay đổi, không lệ thuộc vào cache hit/miss.

## 7. Chiến lược kiểm thử

Các test cần kiểm tra **hiệu năng khi trùng miss** và **quyền được thực thi chính xác**:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| 100 request cùng key, cùng snapshot quyền, cache trống trên một instance | Một leader đánh giá; follower dùng chung kết quả; không phát sinh 100 lần gọi policy engine |
| 100 request nhưng khác user/resource/action/tenant | Không gộp sai key, kết quả theo từng đối tượng |
| TTL nhiều key cùng hết hạn | Tải tính lại được phân bố nhờ jitter/giới hạn đồng thời; không làm DB sụp |
| Leader tính lỗi hoặc timeout | Các request chờ nhận lỗi phù hợp; entry in-flight được xóa để có thể retry |
| Process leader crash khi có distributed lease | Lease hết hạn; follower có thể phục hồi có giới hạn, không deadlock vô thời hạn |
| Lease hết hạn trước khi leader hoàn thành | Không coi lock là bảo đảm exactly-once, kết quả ghi cache được kiểm soát bằng revision/TTL |
| Revoke role khi cache chứa `ALLOW` | Request mới theo cam kết nhất quán phải `DENY`, kể cả lúc stampede |
| Grant role khi cache chứa `DENY` | Quyền mới có hiệu lực theo cam kết thời gian đã công bố |
| Resource chuyển từ `draft` sang `locked` | Không gộp/tái dùng `ALLOW` theo resource revision cũ |
| Cache bị mất kết nối | Policy engine được gọi qua limiter; không tự mặc định `ALLOW` |
| Policy engine cũng không sẵn sàng | Không có truy cập trái phép; lỗi hạ tầng được báo đúng |
| ABAC có hạn MFA hoặc mốc thời gian | Entry và singleflight không vượt qua expiry của điều kiện |

### 7.1. Ví dụ kiểm thử đồng thời

Đoạn mã kiểm thử minh họa cho cơ chế `singleflight` đơn giản:

```ts
it("gop 100 request trung key thanh mot lan policy evaluation", async () => {
  let evaluations = 0;
  const gate = deferred<void>(); // Promise được test điều khiển.

  const work = async (): Promise<Decision> => {
    evaluations++;
    await gate.promise;
    return {
      effect: "allow",
      cacheable: true,
      obligations: [],
      validUntilMs: Date.now() + 1_000
    };
  };

  const requests = Array.from({ length: 100 }, () =>
    singleflight("tenantA:user42:document17:read:v12", work)
  );

  expect(evaluations).toBe(1);
  gate.resolve();
  const results = await Promise.all(requests);
  expect(results).toHaveLength(100);
  expect(results.every(x => x.effect === "allow")).toBe(true);
});
```

Đây là test minh họa cho **cơ chế gom Promise**, không chứng minh endpoint authorization là an toàn. Integration test phải thực sự tạo principal, tenant, role assignment, tài nguyên, policy và cache; sau đó phát request đồng thời qua server rồi đổi role/ACL giữa các đợt để kiểm tra **effective permission**, nhất là BOLA/IDOR và truy cập chéo tenant.

### 7.2. Bài tập tình huống

Một SaaS có hai tenant `t_red` và `t_blue`. User `u_8` có `project_editor` tại `t_red/project:p_1`. Hệ thống cache quyết định `document:update` với TTL 30 giây, có 6 instance API và Redis dùng chung.

Tình huống:

1. 600 request sửa cùng `doc_A` tới khi cache `ALLOW` vừa hết hạn.
2. Ngay sau đó admin thu hồi `project_editor` và phát event invalidation, nhưng worker xử lý event trễ 5 giây.
3. Một request khác cố sửa `doc_B` của `t_blue` với cùng `userId` cục bộ.
4. Redis bị mất kết nối trong 10 giây, policy engine vẫn hoạt động nhưng chỉ xử lý an toàn 50 đánh giá đồng thời.

**Yêu cầu:** Đề xuất cache key, chiến lược giảm stampede và phản hồi của API trong cả bốn bước. Giải thích cách chứng minh hệ thống không trả `ALLOW` sai sau revoke.

**Đáp án tham khảo:** Key phải phân biệt tenant, subject, action, resource, scope, trạng thái ABAC và policy/assignment revision. Dùng singleflight trên mỗi instance có thể giảm số lần đánh giá cho một key từ 600 xuống tối đa khoảng 6 trong thời điểm chồng lấp; có thể dùng distributed lease nếu cần giảm thêm. Sau revoke, quyết định cũ bị loại khi server đọc revision mới từ nguồn đủ nhất quán; event invalidation trễ không được trở thành cơ sở cho phép dùng `ALLOW` cũ. Request ở `t_blue` phải kiểm tra tenant độc lập và bị từ chối nếu không có quyền. Khi Redis lỗi, dùng limiter để chỉ tối đa 50 đánh giá đồng thời, các request còn lại chờ có deadline hoặc nhận lỗi `503`; không trả `ALLOW` vì cache unavailable.

## 8. Ghi nhớ

**Cache stampede** tạo ra nhiều phép đánh giá trùng lặp khi cache đồng thời miss hoặc bị invalidation. Công cụ quan trọng gồm **singleflight**, **distributed lease có thời hạn**, **TTL jitter**, **batch evaluation** và **giới hạn tải**. Trong hệ thống phân quyền, mọi cơ chế gộp request phải dùng key đại diện đúng cho **chủ thể – hành động – tài nguyên – ngữ cảnh – tenant – phiên bản chính sách/quyền**. Không phục vụ `ALLOW` stale cho thao tác nhạy cảm, không coi lỗi cache là quyền truy cập và không để cơ chế chống quá tải bỏ qua kiểm tra ở server.
