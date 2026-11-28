# Timeout budget trong phân quyền: kiểm soát độ trễ mà không mở quyền khi lỗi

## 1. Mục tiêu bài học

Một endpoint có thể kiểm tra quyền rất đúng về mặt logic nhưng vẫn gây gián đoạn nếu mỗi lần xác minh quyền đều chờ truy vấn database, cache hoặc dịch vụ policy quá lâu. **Timeout budget** là cách xác định **tổng thời gian tối đa** mà một request, một bước phân quyền và từng lời gọi phụ thuộc được phép sử dụng; các giới hạn này phối hợp thành một **deadline** chung để hệ thống trả lời hoặc từ chối có kiểm soát.

Chương **Performance** thuộc module **SECURITY_AUTHORIZATION_FUNDAMENTALS** xem hiệu năng là một phần của thiết kế phân quyền theo **subject – action – resource – context**. Người học cần phân biệt xác thực danh tính với quyết định cấp quyền và bảo đảm RBAC, ABAC, quyền cấp đối tượng và tenant được thực thi tại server ngay cả khi request gần hết thời gian.

Sau bài này, người học có thể:

- Phân biệt *request timeout*, *deadline*, *timeout budget*, *remaining budget*, *latency SLO* và *retry budget*.
- Phân rã ngân sách end-to-end giữa gateway, authentication, PIP, PDP, service, database và phản hồi; tính đường găng khi có các bước chạy song song.
- Lan truyền deadline và tín hiệu hủy qua các lời gọi kiểm tra quyền, tránh chờ đợi hoặc retry vượt thời gian còn lại.
- Chọn hành vi **fail closed** khi PIP/PDP chậm hoặc lỗi, đồng thời phân biệt `DENY` với `UNAVAILABLE/TIMEOUT`.
- Đánh giá đánh đổi giữa cache quyền, làm mới membership, timeout, độ sẵn sàng và rủi ro dùng dữ liệu quyền cũ.
- Thiết kế metric, trace, log và kiểm thử tải/lỗi cho các tình huống tail latency, retry storm, cache miss và thu hồi quyền.

## 2. Timeout budget là gì?

Giả sử API có giới hạn phục vụ request trong 300 ms. Nếu middleware xác thực mất 80 ms, authorization mất 150 ms và truy vấn nghiệp vụ mất 120 ms, tổng thời gian xử lý đã vượt 300 ms trước cả khi tính phản hồi. Chỉ đặt `timeout=300ms` cho **mỗi** downstream call sẽ làm request có thể chờ nhiều lần 300 ms và không đạt giới hạn tổng.

| Khái niệm | Ý nghĩa thực tế |
| --- | --- |
| **Latency** | Thời gian xử lý quan sát được, ví dụ từ lúc gateway nhận request đến lúc trả response. |
| **SLO** | Mục tiêu dịch vụ, ví dụ “99% request hợp lệ hoàn tất trong 300 ms” tại điểm đo đã định nghĩa. SLO là mục tiêu thống kê, không đồng nghĩa mọi request đều được hoàn tất. |
| **Deadline** | Thời điểm cuối cùng một thao tác còn được phép tiếp tục; deadline nên được lan truyền xuyên các thành phần. |
| **Timeout** | Giới hạn một thao tác được chờ, ví dụ tối đa 40 ms để lấy membership từ DB. |
| **Timeout budget** | Phần thời gian dành cho request hoặc một giai đoạn; ví dụ authorization được cấp tối đa 80 ms trong 300 ms tổng. |
| **Remaining budget** | Khoảng thời gian từ thời điểm hiện tại đến deadline sau khi đã tiêu tốn thời gian thực tế. |
| **Safety margin** | Khoảng dự phòng cho lịch trình thực thi, trả response và biến động nhỏ; không phải quyền tự động kéo dài deadline. |
| **Retry budget** | Giới hạn số lần/chi phí retry để tránh nhân tải và phá deadline. |

Với thời gian được đo bằng **đồng hồ đơn điệu** trong cùng tiến trình:

~~~text
remaining_ms = max(0, deadline_at_ms - monotonic_now_ms)
child_timeout_ms = min(remaining_ms, dependency_limit_ms)
~~~

Nếu `remaining_ms = 0`, không nên bắt đầu thêm truy vấn hay đánh giá policy có thể tốn thời gian. Khi truyền deadline qua mạng, cần dùng cơ chế của giao thức/thư viện để biểu diễn thời gian còn lại hoặc deadline có tính đến sai lệch đồng hồ; không tự trừ timestamp tuyệt đối từ hai máy có đồng hồ không đồng bộ.

### 2.1. Request timeout không thay thế authorization timeout

- **Gateway timeout:** giới hạn thời gian gateway chờ upstream; có thể trả `504 Gateway Timeout` nếu upstream không phản hồi kịp.
- **Application deadline:** giới hạn toàn bộ xử lý ở backend, bao gồm cả thời gian chờ trong queue và các dependency.
- **Authorization budget:** một phần của deadline tổng dành cho tra cứu thuộc tính, lấy role/membership và đánh giá chính sách.
- **Dependency timeout:** giới hạn riêng cho database, HTTP call hoặc policy engine, thường ngắn hơn authorization budget.
- **Client timeout:** client có thể ngừng chờ sớm hơn; server cần nhận biết hủy và dừng công việc không cần thiết khi có thể.

Các mức này phải được cấu hình nhất quán. Một tầng không nên có timeout dài hơn nhiều so với deadline thực tế của request rồi tiếp tục chạy sau khi kết quả đã không còn được dùng.

## 3. Phân chia ngân sách end-to-end

Giả sử nhóm đặt **mục tiêu thiết kế** cho endpoint `GET /tenants/{tenantId}/documents/{id}` là tối đa **300 ms** trong điều kiện đã quy định. Đây là **số minh họa** để học cách phân bổ, không phải benchmark hoặc khuyến nghị dùng nguyên xi trong mọi môi trường.

| Giai đoạn | Ngân sách minh họa | Thành phần |
| --- | ---: | --- |
| Nhận request, định tuyến, queue và gateway | 30 ms | Gateway/ingress |
| Xác thực token hoặc session | 35 ms | Authentication middleware |
| **Authorization** | **80 ms** | PIP, PDP, policy adapter |
| Xử lý nghiệp vụ, truy vấn/đọc dữ liệu | 115 ms | Service/repository |
| Serialization và gửi phản hồi | 20 ms | API/response |
| **Dự phòng** | **20 ms** | Biến động nhỏ, scheduling |
| **Tổng** | **300 ms** | Deadline end-to-end |

~~~mermaid
flowchart LR
    R[Request: 300 ms] --> G[Gateway 30 ms]
    G --> A[Authn 35 ms]
    A --> Z[Authz 80 ms]
    Z --> B[Business 115 ms]
    B --> O[Response 20 ms]
    O --> M[Dự phòng 20 ms]
~~~

**Giới hạn quan trọng:** các con số trên là **phân bổ thiết kế**, không phải bằng chứng xác suất rằng p99 của tổng request bằng tổng p99 của từng thành phần. Latency có tương quan, có queue và có nhánh song song; phải đo **p95/p99 của request thực** và các đường xử lý chính. Tổng các budget bằng deadline giúp đặt ranh giới, còn SLO chỉ được xác nhận bằng số liệu quan sát.

Nếu authn chỉ dùng 10 ms thay vì 35 ms, request có thể còn nhiều thời gian tổng; nhưng authorization vẫn nên có **trần riêng** để tránh một PIP bị treo chiếm hết phần của service. Ngược lại, nếu gateway/queue tiêu tốn quá lâu và deadline chung gần hết, PIP không được dùng trọn 80 ms theo cấu hình cứng.

### 3.1. Chia tiếp 80 ms cho authorization

Đối với tài liệu đa tenant, một quyết định phân quyền có thể cần: kiểm tra principal đã xác thực, lấy object để biết tenant/owner, tra membership/role hiện tại, lấy thuộc tính ABAC và chạy PDP.

| Phần việc | Giới hạn minh họa | Quan hệ thời gian |
| --- | ---: | --- |
| Kiểm tra input và chuẩn hóa ngữ cảnh | 10 ms | Trước bước gọi dependency |
| Đọc object và membership/thuộc tính từ PIP | 40 ms cho đường găng | Hai truy vấn độc lập có thể chạy song song, tùy tính đúng đắn |
| Đánh giá policy qua PDP | 12 ms | Sau khi có dữ liệu cần thiết |
| Ghi/đẩy audit theo yêu cầu thiết kế | 5 ms | Nếu phải đồng bộ, nằm trên đường găng |
| Dự phòng nội bộ | 13 ms | Cho biến động ngắn |
| **Tổng ngân sách authorization** | **80 ms** | Không vượt deadline cha |

Giả sử hai truy vấn độc lập cùng bắt đầu sau bước chuẩn hóa: object cần 35 ms, membership cần 28 ms. Thời gian đường găng của hai truy vấn **xấp xỉ 35 ms** cộng overhead, không phải 63 ms. Tuy nhiên, điều kiện song song phải hợp lệ: nếu không biết tenant thật trước khi lấy membership, có thể truy vấn membership theo tenant trong route để tối ưu, **nhưng bắt buộc đối chiếu route tenant với tenant của object do server đọc được** trước khi cho phép.

~~~mermaid
flowchart TD
    S[Principal đã xác minh] --> N[Chuẩn hóa yêu cầu]
    N --> R[Đọc resource và tenant thật]
    N --> I[Đọc membership theo tenant yêu cầu]
    R --> V[Đối chiếu tenant và thuộc tính]
    I --> V
    V --> P[PDP: RBAC / ABAC / object]
    P -->|PERMIT| X[Tiếp tục nghiệp vụ]
    P -->|DENY| D[Chặn]
    P -->|ERROR hoặc TIMEOUT| E[Không cấp quyền, xử lý lỗi]
~~~

Nếu policy cần thêm một phép tra cứu phụ thuộc vào kết quả của truy vấn trước, bước đó là **tuần tự** và phải dành ngân sách riêng trên đường găng. Không tối ưu bằng cách bỏ kiểm tra tenant, owner, trạng thái tài liệu hay membership.

## 4. Đặt deadline ở đúng chỗ trong luồng phân quyền

Một kiến trúc điển hình:

~~~text
HTTP request
  -> authn: verify issuer, signature, audience, expiry
  -> authz entry: remaining deadline + subject + action
     -> PIP: resource (tenantId, ownerId, state)
     -> PIP: membership/role/attributes hiện hành
     -> PDP: evaluate(subject, action, resource, context)
     -> decision: PERMIT | DENY | UNAVAILABLE
  -> PEP: chỉ chạy nghiệp vụ nếu PERMIT và request còn hợp lệ
  -> DB/action + audit + response
~~~

Các nguyên tắc triển khai:

1. **Xác định deadline một lần** tại tầng nhận request hoặc ingress, sau khi đã tính cả thời gian request ở queue nếu có. Mỗi tầng con chỉ dùng thời gian **còn lại**.
2. **Áp cả giới hạn tổng và giới hạn dependency**: `min(deadline còn lại, giới hạn PIP/PDP)`.
3. **Truyền tín hiệu hủy (cancellation)** qua HTTP client, DB driver, PDP client và công việc xử lý; xác định driver nào thực sự hỗ trợ hủy.
4. **Đừng retry theo timeout cố định** khi ngân sách không đủ cho lần tiếp theo, hoặc khi retry có thể nhân tải gây sự cố.
5. **Kiểm tra quyền trước tác dụng nghiệp vụ**; khi deadline đã kết thúc, không “giả sử ALLOW” để hoàn thành request.
6. **Ghi nhận trạng thái quyết định** rõ ràng: policy từ chối khác với PIP timeout. Tách hai trường hợp để trả lỗi, thống kê và điều tra đúng.

### 4.1. Vì sao phải truyền deadline thay vì để mỗi tầng tự đặt timeout?

Giả sử giai đoạn gateway và authn đã mất 170 ms trên deadline 300 ms. Ở điểm bắt đầu authorization, chỉ còn 130 ms cho cả authorization, nghiệp vụ và phản hồi. Nếu PIP dùng timeout 100 ms, PDP tiếp tục 50 ms và business 100 ms, server đã vượt deadline từ lâu.

Deadline lan truyền giúp thành phần con biết request đã gần hết thời gian. Ngay cả khi PIP được cấu hình tối đa 40 ms, nó phải chọn mức thấp hơn nếu deadline còn lại nhỏ hơn 40 ms; PEP cần giữ ngân sách cho nghiệp vụ, đồng thời tuân thủ deadline chung.

### 4.2. Kết quả quyết định phải biểu diễn được lỗi

Hàm policy thường trả về `PERMIT` hoặc `DENY`; nhưng trên đường network còn có lỗi:

| Kết quả nội bộ | Ý nghĩa | Hành động của PEP |
| --- | --- | --- |
| `PERMIT` | Đã đánh giá đủ điều kiện và cho phép | Chỉ tiếp tục nếu request vẫn còn hiệu lực và không vượt điều kiện bảo mật khác |
| `DENY` | Đã đánh giá policy và từ chối | Không thực hiện nghiệp vụ; thường `403` hoặc `404` che tồn tại |
| `UNAVAILABLE` / `TIMEOUT` | Không có được quyết định tin cậy do PIP/PDP/deadline lỗi | **Không thực hiện nghiệp vụ**; trả lỗi phù hợp, ví dụ `503`, hoặc `504` tại gateway |

Hết hạn chờ không tương đương user thiếu quyền, vì vậy không nên ghi mọi timeout là `DENY` trong analytics. Về **thực thi**, cả `DENY` và `UNAVAILABLE` đều **không được phép**; về **quan sát và khắc phục**, lý do phải được tách rõ.

## 5. Ví dụ TypeScript: deadline cho điểm phân quyền

Pseudocode dưới đây minh họa một endpoint tài liệu. Các hàm `loadDocument`, `loadMembership`, `policy.evaluate` và `verifyAccessToken` đại diện cho adapter thật, được cấu hình tin cậy. Ứng dụng cần xác định rõ khả năng hủy của database driver và HTTP client.

~~~ts
type AuthzDecision =
  | { kind: "PERMIT" }
  | { kind: "DENY"; reason: string }
  | { kind: "UNAVAILABLE"; reason: "TIMEOUT" | "DEPENDENCY_ERROR" };

type AuthenticatedSubject = {
  id: string;
  issuer: string;
  scopes: ReadonlySet<string>;
};

type AuthorizationInput = {
  subject: AuthenticatedSubject;
  action: "documents:read" | "documents:update";
  documentId: string;
  requestedTenantId: string;
  deadlineAtMs: number;      // performance.now() + budget còn lại
  requestSignal: AbortSignal;
};

async function authorizeDocument(
  input: AuthorizationInput
): Promise<AuthzDecision> {
  const remainingMs = Math.floor(input.deadlineAtMs - performance.now());
  if (remainingMs <= 0 || input.requestSignal.aborted) {
    return { kind: "UNAVAILABLE", reason: "TIMEOUT" };
  }

  // Node.js hiện đại: timeout signal và hủy từ request cha cùng có hiệu lực.
  const signal = AbortSignal.any([
    input.requestSignal,
    AbortSignal.timeout(remainingMs)
  ]);

  try {
    // Có thể song song vì membership được tra theo tenant trong route,
    // và tenant route sẽ được đối chiếu với tenant thật của document.
    const [document, membership] = await Promise.all([
      loadDocument({
        id: input.documentId,
        tenantId: input.requestedTenantId,
        signal
      }),
      loadMembership({
        issuer: input.subject.issuer,
        subjectId: input.subject.id,
        tenantId: input.requestedTenantId,
        signal
      })
    ]);

    if (signal.aborted) return { kind: "UNAVAILABLE", reason: "TIMEOUT" };

    if (!document || !membership) {
      return { kind: "DENY", reason: "NOT_ACCESSIBLE" };
    }
    if (document.tenantId !== input.requestedTenantId ||
        membership.tenantId !== document.tenantId ||
        !membership.active) {
      return { kind: "DENY", reason: "TENANT_OR_MEMBERSHIP" };
    }

    const result = await policy.evaluate({
      subject: input.subject,
      membership,
      action: input.action,
      resource: document,
      context: { tenantId: document.tenantId }
    }, { signal });

    if (signal.aborted) return { kind: "UNAVAILABLE", reason: "TIMEOUT" };
    if (result === "PERMIT") return { kind: "PERMIT" };
    if (result === "DENY") {
      return { kind: "DENY", reason: "POLICY_DENIED" };
    }
    // Không coi trạng thái bất thường từ PDP là quyết định policy hợp lệ.
    return { kind: "UNAVAILABLE", reason: "DEPENDENCY_ERROR" };
  } catch (error) {
    if (signal.aborted) return { kind: "UNAVAILABLE", reason: "TIMEOUT" };
    // Ghi error đã loại bỏ dữ liệu nhạy cảm trong tầng logging/monitoring.
    return { kind: "UNAVAILABLE", reason: "DEPENDENCY_ERROR" };
  }
}
~~~

Điểm cần đọc kỹ:

- Deadline dùng `performance.now()` là đồng hồ đơn điệu **trong một tiến trình**. Tạo deadline từ thời gian còn lại của request cha; không chuyển nguyên số này sang tiến trình khác.
- `AbortSignal.any` ghép hủy do client/ngữ cảnh cha và hủy do hết ngân sách. Với hệ Node.js cũ, cần adapter tương đương đã được kiểm thử.
- Hai lời gọi PIP phải **thực sự truyền** tín hiệu hủy tới adapter. Chỉ timeout Promise bọc ngoài, để SQL/HTTP vẫn chạy, có thể tạo tải ẩn khi hệ thống chậm.
- `loadDocument` phải lọc theo tenant tin cậy trong điều kiện truy vấn, và kết quả vẫn được đối chiếu tenant. Role/membership phải lấy từ nguồn server, không từ body của client.
- Hàm ví dụ chỉ cho `PERMIT` khi đủ dữ liệu và policy có quyết định hoàn chỉnh. Nếu PDP hỗ trợ `NotApplicable` hoặc `Indeterminate`, adapter phải ánh xạ các trạng thái đó sang đường **không cấp quyền** theo hợp đồng đã chốt.
- Nếu hủy đến sát thời điểm cho phép, handler vẫn phải kiểm tra deadline và điều kiện trước khi ghi. Đối với thao tác cập nhật có race giữa kiểm tra và ghi, cần transaction hoặc điều kiện ghi phù hợp để bảo đảm quyền/trạng thái tài nguyên không bị thay đổi ngoài ý muốn.

**PEP/handler minh họa:**

~~~ts
const decision = await authorizeDocument(authzInput);

switch (decision.kind) {
  case "DENY":
    return response.sendStatus(403); // hoặc 404 khi cần che object
  case "UNAVAILABLE":
    // Không tạo side effect nghiệp vụ khi chưa có quyết định đáng tin.
    return response.sendStatus(503);
  case "PERMIT":
    break;
}

// Handler phải tiếp tục tuân thủ deadline và policy nghiệp vụ trước khi ghi.
if (requestSignal.aborted || performance.now() >= requestDeadlineAtMs) {
  return response.sendStatus(503);
}
return documentService.executeAuthorizedAction();
~~~

Mã là ví dụ về **cách sử dụng kết quả và deadline**, chưa đủ để chạy độc lập. Ứng dụng thật phải có response mapping, log và transaction nhất quán; không được tùy tiện đổi `503` thành `200` hoặc đi vào code nghiệp vụ khi policy engine không trả được quyết định. Nếu gateway đã đóng kết nối vì timeout, backend vẫn phải hủy công việc hoặc ngăn tác dụng không mong muốn theo hợp đồng.

## 6. Retry, circuit breaker và giới hạn tài nguyên

Khi authz chậm do PIP/PDP, retry có thể giúp một lỗi mạng thoáng qua; nhưng cũng có thể nhân lưu lượng và làm dịch vụ đang nghẽn tệ hơn. Giả sử một request gọi PIP tối đa ba lần, và mỗi lần có timeout 40 ms: chỉ riêng chuỗi retry đã có thể dùng 120 ms, vượt ngân sách authz 80 ms.

### 6.1. Quy tắc retry có giới hạn

1. Chỉ retry **lỗi có khả năng tạm thời** và thao tác có tính idempotent hoặc cơ chế retry an toàn; không retry `DENY` do chính sách.
2. Có **giới hạn số lần thử**, jitter/backoff hợp lý và cả ngân sách retry tổng; không để nhiều tầng cùng retry không phối hợp.
3. Trước lần retry, kiểm tra `remaining budget`: nếu không còn đủ thời gian tối thiểu để thử và trả kết quả, dừng, trả lỗi an toàn.
4. Không kéo dài deadline cha khi retry. Hạn chờ của lần thử tiếp theo là mức nhỏ hơn giữa trần per-attempt và thời gian còn lại.
5. Dùng metric để phát hiện retry storm, đặc biệt khi PIP chứa dữ liệu membership dùng cho mọi request.

~~~text
remaining = deadline - now
if remaining <= required_minimum:
    return UNAVAILABLE
attempt_timeout = min(per_attempt_limit, remaining - response_margin)
~~~

Ví dụ: authorization còn 25 ms, khoảng dự phòng trả response 8 ms, per-attempt timeout 40 ms. Lời gọi PIP kế tiếp tối đa chỉ có **17 ms**. Nếu mức thấp đó không đủ khả năng hoàn tất có ích, bỏ retry và từ chối có kiểm soát.

### 6.2. Circuit breaker và bulkhead

- **Circuit breaker:** sau nhiều lỗi/timeout, có thể tạm ngừng gọi phụ thuộc hỏng và trả `UNAVAILABLE` nhanh. Nó **không** được biến thành “bỏ qua policy để giữ hệ thống hoạt động”.
- **Bulkhead/concurrency limit:** giới hạn số request authz cùng chờ PIP/PDP để tránh một dependency chậm chiếm hết connection pool và worker của API.
- **Queue timeout:** thời gian nằm trong queue cũng tiêu tốn deadline. Nếu request đã quá hạn trước khi vào worker, từ chối sớm.
- **Load shedding:** khi quá tải, từ chối request có kiểm soát để giảm nghẽn; không nới quyền hoặc tắt xác minh token.

Cẩn trọng với **hedged request** (gửi cùng truy vấn sang nhiều replica để giảm tail latency): chỉ phù hợp nếu nghiệp vụ truy vấn đọc được phép, dữ liệu các replica đủ nhất quán cho quyết định quyền và có giới hạn tải. Không dùng nó như cách tự động xử lý việc quyền vừa bị thu hồi nhưng các replica vẫn chưa đồng bộ.

## 7. Cache giúp hiệu năng nhưng có ranh giới bảo mật

Cache có thể giảm thời gian tra membership, thuộc tính tài nguyên hoặc kết quả policy. Tuy nhiên, cache một quyết định `PERMIT` quá lâu có thể khiến user đã bị gỡ quyền vẫn thực hiện được hành động.

| Loại dữ liệu cache | Lợi ích | Rủi ro và điều kiện bắt buộc |
| --- | --- | --- |
| Khóa công khai/JWKS của issuer đáng tin | Giảm gọi network khi xác minh chữ ký | Cần tôn trọng cơ chế quay vòng khóa và issuer/algorithm allowlist |
| Membership/role hiện tại | Giảm độ trễ PIP | Thiết lập TTL, invalidation khi đổi quyền, cache key gắn issuer + subject + tenant |
| Thuộc tính resource | Giảm DB read | Dữ liệu owner, tenant, classification, state có thể thay đổi; cần kiểm soát version |
| Kết quả `DENY` | Có thể giảm tải các request không có quyền | Chú ý việc cấp quyền mới và TTL; cache phải gắn đúng context |
| Kết quả `PERMIT` | Giảm đánh giá PDP | **Nhạy cảm nhất** với thu hồi role, membership hoặc cập nhật object/policy |

Ví dụ cache decision theo `subjectId` đơn thuần là lỗi: quyền còn phụ thuộc **issuer, tenant, action, resource, policy version và các thuộc tính ngữ cảnh**. Cache key phải bao gồm hoặc liên kết an toàn tới những yếu tố ảnh hưởng kết quả; đồng thời có TTL và chiến lược vô hiệu hóa khi dữ liệu thay đổi.

### 7.1. Có được dùng quyết định PERMIT cũ khi PIP/PDP timeout?

**Mặc định: không.** Nếu không có một chính sách đã được phê duyệt về mức độ tươi mới và hiệu lực của dữ liệu, việc dùng `PERMIT` cũ khi phụ thuộc bị lỗi là **fail open** dưới hình thức cache.

Đối với trường hợp thực sự được phép chấp nhận dữ liệu có độ trễ, hệ thống cần quy định cụ thể:

- Loại hành động nào được phép dựa trên cache và trong tối đa bao lâu.
- Cách ràng buộc cache với subject, tenant, resource, action, phiên bản policy và trạng thái thu hồi.
- Điều kiện không được dùng cache, chẳng hạn xóa dữ liệu, đổi quyền, export nhạy cảm hoặc tài khoản bị khóa.
- Cách đo và kiểm thử **thời gian hiệu lực của việc thu hồi quyền**.

Không để timeout tự động nới TTL. Nếu nguồn quyền bắt buộc phải mới mà PIP/PDP không khả dụng, trả lỗi và không thực hiện hành động. Có thể ưu tiên cache **dữ liệu ít nhạy cảm và đúng quy tắc**, prefetch hoặc tính toán trước khi request đến; nhưng mọi tối ưu vẫn phải duy trì bất biến phân quyền.

## 8. Đo latency và quan sát timeout

Tối ưu khi chưa đo thường dẫn tới điều chỉnh sai điểm nghẽn. Một request đã mất thời gian ở gateway, authentication hoặc queue thì tăng timeout PDP có thể không giải quyết được vấn đề.

### 8.1. Metric nên theo dõi

| Metric | Câu hỏi trả lời |
| --- | --- |
| End-to-end latency (p50, p95, p99) theo route và loại request | Người dùng có đạt SLO không; tail latency ở đâu? |
| Authentication latency và lỗi token validation | Xác thực đang chiếm bao nhiêu ngân sách? |
| Authorization latency tổng, PIP và PDP riêng | Bước nào là điểm nghẽn trên đường găng? |
| Timeout rate / unavailable rate theo dependency | PIP/PDP/DB có đang hết budget hay ngắt kết nối? |
| Deny rate theo policy reason code | Tỷ lệ từ chối do chính sách có thay đổi bất thường không? |
| Cache hit/miss, eviction, invalidation lag | Cache có giảm latency mà vẫn tôn trọng thu hồi quyền không? |
| Retry attempts, queue wait, active concurrency | Có dấu hiệu retry storm hoặc saturation không? |
| Remaining budget tại điểm vào/ra authz | Authorization có nhận được đủ thời gian từ các tầng trước không? |

Định nghĩa rõ cách đo: latency tính tại gateway hay ứng dụng; thời gian chờ queue có bao gồm không; phân vị tính theo khoảng thời gian và traffic nào; các request timeout có được ghi đúng vào thống kê không. Không đánh giá hiệu năng chỉ bằng trung bình: một số ít request rất chậm có thể gây lỗi với client và làm queue tăng đột biến.

### 8.2. Distributed tracing

~~~text
HTTP GET /documents/{id}                 total: 248 ms
  gateway + queue                        22 ms
  authentication                         17 ms
  authorization                          68 ms
    PIP resource lookup                  32 ms ──┐ song song
    PIP membership lookup                44 ms ──┘
    PDP evaluation                       11 ms
    adapter / validation / overhead      13 ms
  service / repository                   116 ms
  response / serialization               25 ms
~~~

Các số trong trace giả lập trên là ví dụ. Khi có lời gọi song song, thời gian các span con **có thể chồng lấn**; tổng của chúng không bằng chính xác span cha. Dùng timeline thực để tìm đường găng, queue, số lần retry, thời gian chờ connection pool và vị trí hủy bị chậm.

Trong log/audit, ghi request ID/trace ID, action, policy version, effect/reason code, dependency name, `remaining_budget_ms` và thời gian dùng **ở mức an toàn**. Không log raw access token/refresh token, dữ liệu tài nguyên nhạy cảm hoặc nội dung policy bí mật. Các ID nhạy cảm cần được xử lý theo quy định dữ liệu.

## 9. Kiểm thử timeout budget và các trường hợp lỗi

Không chỉ kiểm thử rằng một dependency chậm dẫn đến HTTP error. Cần chứng minh **không có hành động trái phép xảy ra trước hoặc sau khi đã hết deadline**.

| Tình huống test | Kỳ vọng |
| --- | --- |
| Token hợp lệ, PIP/PDP nhanh | Quyền được đánh giá đúng, request hợp lệ hoàn tất trong budget |
| Thiếu scope/role hoặc cross-tenant | `DENY` theo policy; không bị đổi thành `PERMIT` vì cần tối ưu |
| PIP timeout trước khi trả membership | Không cho phép; PEP trả lỗi hoặc từ chối an toàn theo hợp đồng |
| PDP timeout | Không dùng quyết định mặc định `ALLOW`; không thực hiện nghiệp vụ |
| Deadline đã hết trước authorization | Không bắt đầu truy vấn PIP mới; trả lỗi an toàn |
| Client hủy request trong lúc chờ PIP | Lan truyền cancellation tới adapter; dừng việc không còn cần thiết |
| Retry PIP với ngân sách chỉ còn vài ms | Không retry vượt deadline, số attempt không vượt giới hạn |
| Cache PERMIT đã cũ sau khi gỡ role | Không tiếp tục cấp quyền ngoài SLA thu hồi đã quy định |
| Cache key thiếu tenant/action/resource | Test phải phát hiện việc tái sử dụng quyết định giữa các ngữ cảnh |
| Dữ liệu thuộc tính thiếu hoặc sai kiểu | Không cấp quyền; lý do rõ ràng, không có side effect |
| DB trả permission rồi treo khi ghi | Không lặp thao tác không idempotent vô hạn; xử lý trạng thái/transaction theo hợp đồng |
| Lưu lượng tăng và connection pool cạn | Tỷ lệ timeout được báo động; không tự tắt authz để giải tỏa tải |

### 9.1. Ví dụ kiểm thử bằng đồng hồ giả

Đoạn pseudocode sử dụng Vitest để xác nhận authz không cấp quyền khi PIP không trả lời. Phần fixture có thể hiện thực bằng fake dependency **tôn trọng AbortSignal**; trong hệ thống thật cần thêm integration test với adapter/driver thực.

~~~ts
it("fails closed when membership lookup exceeds the deadline", async () => {
  // Một fixture giả lập lookup không hoàn tất trước khi bị abort.
  const h = createAuthzHarness({
    membership: ({ signal }) => new Promise((_resolve, reject) => {
      signal.addEventListener(
        "abort",
        () => reject(new Error("aborted")),
        { once: true }
      );
    })
  });

  const result = await h.authorizeWithBudget({
    subject: "user_42",
    action: "documents:update",
    documentId: "doc_A1",
    tenantId: "tenant_A",
    budgetMs: 20
  });

  expect(result.kind).toBe("UNAVAILABLE");
  expect(h.businessWrites.count()).toBe(0);
});
~~~

Ví dụ trên tạo deadline rất ngắn để kiểm thử logic; test có thể cần **fake clock hoặc kiểm soát scheduler** để tránh phụ thuộc vào thời gian wall clock trên CI. Mỗi test phải dọn listener/timer và kiểm tra không có công việc nền tồn đọng. Để chứng minh lỗi thật không gây side effect, viết thêm integration test qua endpoint với DB và policy adapter thử nghiệm, không chỉ unit test một wrapper timer.

### 9.2. Load test và chaos/fault injection

1. **Baseline:** đo p50/p95/p99 của request có quyền và bị từ chối, với hit/miss cache riêng.
2. **Tăng tải:** tăng đồng thời và QPS có kiểm soát; quan sát queueing, connection pool, PDP/PIP latency và số timeout.
3. **Chèn lỗi có chủ đích:** thêm chậm 30/60/120 ms ở PIP hoặc PDP, ngắt kết nối, trả 5xx, giả lập token/membership vừa bị thu hồi.
4. **Kiểm tra hành vi:** request vượt budget không ghi dữ liệu ngoài quyền; retry không tăng vô hạn; circuit breaker không bypass policy.
5. **Điều chỉnh:** chọn timeout và concurrency limit từ phân phối thực và rủi ro nghiệp vụ, rồi chạy lại đúng workload để so sánh.

Các phép thử cần cách ly dữ liệu và phụ thuộc thử nghiệm; không dùng quyền admin production hay token thật. Khi khảo sát các endpoint nhạy cảm như thay role, export và xóa, ưu tiên bất biến an toàn hơn việc cố duy trì throughput bằng một quyết định quyền cũ.

## 10. Các lỗi thiết kế timeout thường gặp

**Lỗi 1 – đặt timeout độc lập 300 ms tại mọi service.** Nhiều tầng có thể chờ tuần tự, khiến một request mất nhiều giây. **Sửa:** dùng một deadline chung, mỗi lời gọi lấy `min(remaining, per-dependency cap)`.

**Lỗi 2 – hết thời gian thì mặc định cho phép.** PIP bị chậm và handler chạy business logic vì “không kịp kiểm tra”. **Sửa:** trạng thái `UNAVAILABLE/TIMEOUT` phải chặn side effect và được ghi nhận riêng.

**Lỗi 3 – retry nhiều lớp.** Gateway retry API, API retry PDP và PDP retry PIP, làm bùng tải khi phụ thuộc lỗi. **Sửa:** chỉ rõ tầng sở hữu retry, giới hạn attempt và budget tổng.

**Lỗi 4 – cache PERMIT không có ràng buộc ngữ cảnh.** Cùng subject nhưng khác tenant/resource bị dùng lại kết quả cũ. **Sửa:** cache key và invalidation theo tập thuộc tính ảnh hưởng đến quyền; kiểm thử thu hồi.

**Lỗi 5 – timeout Promise nhưng không hủy I/O.** HTTP response được trả nhanh hơn nhưng DB query và các kết nối vẫn chạy, gây cạn pool. **Sửa:** truyền cancellation xuống driver, đo tác vụ tiếp tục sau abort và giới hạn concurrency.

**Lỗi 6 – dùng mỗi p50 hoặc average.** Phần lớn request nhanh nhưng p99 quá chậm làm client timeout. **Sửa:** đo tail latency, queue, cache miss và đường găng cho từng loại request.

**Lỗi 7 – đánh đồng `403` và `503`.** Monitoring không phân biệt bị từ chối theo policy với timeout của dịch vụ cấp quyền. **Sửa:** tách effect/reason code; trả lỗi theo hợp đồng, nhưng mọi lỗi đều không cấp quyền.

**Lỗi 8 – phản hồi 503 nhưng vẫn ghi dữ liệu.** Handler timeout ở ngoài nhưng một tác vụ ghi đã được enqueue. **Sửa:** kiểm tra deadline trước ghi, cancellation, transaction và cơ chế chống thao tác lặp khi retry.

## 11. Bài thực hành: thiết kế budget cho API đa tenant

**Bài toán:** API đọc và cập nhật tài liệu có mục tiêu request latency **300 ms**. Token/session được xác minh ở server; policy cần subject, action, resource, tenant membership và context. Tenant A và B phải cách ly, editor chỉ sửa object mình sở hữu. Khi PIP/PDP không đáp ứng, hệ thống phải từ chối có kiểm soát.

**Yêu cầu:**

1. Vẽ đường đi request từ gateway đến response, chỉ ra các bước cần có trước khi kết luận `PERMIT`.
2. Dùng bảng budget ở mục 3 làm điểm bắt đầu; thay bằng số đo của hệ thống thử nghiệm và giải thích các bước nào chạy tuần tự/song song.
3. Thêm `requestDeadline` và `authorizationDeadline` vào handler. Dùng thời gian còn lại trước mỗi PIP/PDP call và dừng khi không đủ budget.
4. Cài đặt cancellation ở dependency adapter và giới hạn retry; chứng minh một request bị hủy không để lại quá nhiều truy vấn nền.
5. Thiết kế cache membership hoặc policy decision nếu cần, nêu rõ key, TTL, invalidation và thời gian thu hồi quyền cam kết.
6. Viết test cho PIP timeout, PDP timeout, client abort, role bị gỡ, cache miss và request có quyền trong giới hạn.
7. Chạy load test có kiểm soát; ghi lại p50/p95/p99, timeout rate và số request bị từ chối do policy so với do dependency.

**Câu hỏi tính nhanh:** Authorization còn 80 ms. Chuẩn hóa mất 10 ms, PIP resource và membership chạy song song lần lượt 31 ms và 39 ms, PDP 12 ms, audit đồng bộ 5 ms. Bỏ qua overhead khác, thời gian đường găng là:

~~~text
10 + max(31, 39) + 12 + 5 = 66 ms
80 - 66 = 14 ms dự phòng
~~~

Nếu hai PIP bắt buộc chạy tuần tự, thời gian trở thành **10 + 31 + 39 + 12 + 5 = 97 ms** và vượt 80 ms. Hãy xem có thể gộp/truy vấn song song một cách **đúng nghiệp vụ**, giảm round trip hoặc tăng hiệu năng nguồn thuộc tính hay không; **không** loại bỏ điều kiện quyền để lấy đủ thời gian.

### Câu hỏi tự kiểm tra

**1. Vì sao timeout của PIP không được trả về PERMIT?** Vì hệ thống chưa có đủ dữ liệu tin cậy để kết luận quyền. Timeout phải dẫn tới đường không cấp quyền.

**2. Authz có budget 80 ms, nhưng deadline cha chỉ còn 25 ms; có được chờ đủ 80 ms không?** Không. Trần thực tế là phần thời gian còn lại của request, thường còn phải trừ phần dành cho xử lý/response.

**3. Hai PIP chạy song song lần lượt 30 ms và 45 ms; có cộng thành 75 ms không?** Không, nếu thực sự độc lập và cùng khởi chạy, phần truy vấn trên đường găng gần 45 ms cộng overhead.

**4. Quyết định PERMIT vừa được cache nhưng role admin bị gỡ; request sau có thể dùng nó không?** Chỉ khi hợp đồng bảo mật chấp nhận độ trễ thu hồi đó và cache có kiểm soát version/TTL/invalidation. Với hành động nhạy cảm cần tính tươi mới cao, không được dùng cache cũ như một fallback mặc định.

**5. Tại sao cần phân biệt timeout với policy DENY trong metric?** Vì nguyên nhân và cách khắc phục khác nhau: sai/thiếu quyền khác với dependency quá tải; cả hai đều phải ngăn thao tác trái phép.

## 12. Ghi nhớ

Timeout budget đặt **giới hạn thời gian có phối hợp** cho toàn bộ request và đặc biệt cho đường xác minh quyền. Một thiết kế đúng phải lan truyền deadline, đo thời gian còn lại, giới hạn lời gọi phụ thuộc/retry, hủy công việc không cần thiết và giữ kiểm tra **RBAC, ABAC, object-level, tenant** ở phía server. Khi không có quyết định phân quyền đáng tin vì lỗi hoặc timeout, PEP phải **không cho phép thực hiện nghiệp vụ**. Mọi cải thiện hiệu năng bằng cache, song song hóa, circuit breaker và bulkhead chỉ có giá trị khi các bất biến bảo mật và cam kết thu hồi quyền tiếp tục được giữ.

### Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền phía server và mặc định từ chối.
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/) — deadline và cơ chế lan truyền thời gian còn lại qua lời gọi dịch vụ.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — quan sát đường xử lý và latency của lời gọi phụ thuộc.
- [Node.js — AbortSignal](https://nodejs.org/api/globals.html#class-abortsignal) — tín hiệu hủy và timeout trong các API hỗ trợ.
