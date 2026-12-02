# Kiểm thử stale permission trong hệ thống phân quyền có cache

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **stale permission** là gì, tại sao cache có thể khiến hệ thống tiếp tục cấp quyền sau khi quyền đã bị thu hồi.
2. Phân biệt cache quyền, cache kết quả quyết định, snapshot quyền trong token và cache dữ liệu để xác định nơi phát sinh lỗi.
3. Xây dựng kịch bản kiểm thử quyền theo **subject, action, resource, context**, áp dụng cho RBAC, ABAC, ACL theo đối tượng và ranh giới tenant.
4. Kiểm thử tình huống thu hồi quyền, thay đổi role, chuyển tenant, thay đổi thuộc tính, phiên bản policy, đồng bộ cache đa instance và lỗi hạ tầng.
5. Đo thời gian hiệu lực của thay đổi quyền, ghi bằng chứng và thiết kế các kiểm thử tự động đủ sức phát hiện một quyết định **ALLOW cũ**.

## 1. Stale permission là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, hệ thống phân quyền phải đánh giá một yêu cầu dựa trên **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context)** hiện hành. Authentication trả lời “ai đang gửi yêu cầu?”, còn authorization trả lời “chủ thể đó có được làm việc này với đối tượng này, trong bối cảnh này không?”. Đăng nhập hợp lệ không đảm bảo một quyền vẫn còn hiệu lực.

**Stale permission** (quyền cũ) xảy ra khi một thành phần vẫn sử dụng thông tin về quyền đã **lỗi thời** so với nguồn có thẩm quyền. Tình huống nguy hiểm nhất: quyền đã bị thu hồi nhưng server vẫn cho phép truy cập vì còn lưu kết quả `ALLOW` hoặc thông tin role/ACL cũ. Tình huống ngược lại là người dùng đã được cấp quyền nhưng tiếp tục bị `DENY`: thường ảnh hưởng trải nghiệm và vận hành.

Ví dụ: nhân viên `u42` từng thuộc role `finance` của tenant A nên được `invoice.export`. Lúc 10:00, quản trị viên gỡ role. Cache quyết định còn hạn đến 10:05. Nếu yêu cầu xuất hóa đơn lúc 10:01 vẫn thành công do tái sử dụng `ALLOW`, hệ thống có **stale allow**.

| Hiện tượng | Trạng thái nguồn có thẩm quyền | Kết quả quan sát | Tác động |
|---|---|---|---|
Stale allow | Quyền đã bị thu hồi/điều kiện không còn thỏa | `ALLOW` | Có thể làm lộ, sửa hoặc xuất dữ liệu trái phép |
| Stale deny | Quyền mới đã cấp/điều kiện đã thỏa | `DENY` | Người dùng hợp lệ không làm được việc |
| Stale scope | Role còn hiệu lực nhưng tenant/object đã thay đổi | `ALLOW` với phạm vi cũ | Có thể truy cập chéo tenant hoặc đối tượng không thuộc quyền |
| Stale policy | Policy mới hạn chế hơn nhưng instance dùng policy cũ | `ALLOW` | Vi phạm quy tắc đang có hiệu lực |

Kết quả chỉ có thể gọi là stale nếu **biết chính xác mốc hiệu lực**, trạng thái chính sách kỳ vọng và nơi quyết định được thực thi. Thấy `ALLOW` sau một yêu cầu thu hồi vừa được gửi chưa đủ kết luận khi hệ thống đã công bố rõ một khoảng thời gian đồng bộ cho phép.

## 2. Quyền có thể bị cache ở đâu?

```mermaid
flowchart LR
  A["Client / token"] --> B["API / PEP"]
  B --> C["Decision cache"]
  C --> D["PDP: kiểm tra policy"]
  D --> E["Role / ACL / ABAC cache"]
  E --> F["Nguồn quyền có thẩm quyền"]
  G["Admin thay đổi grant/policy"] --> F
  G --> H["Sự kiện invalidation"]
  H --> C
  H --> E
```

- **Token chứa claim quyền/role:** JWT đã ký có thể còn đúng chữ ký nhưng chứa role từ thời điểm phát hành. Không thể giả định `exp` ngắn đồng nghĩa thu hồi có hiệu lực ngay.
- **Cache role, membership, ACL và thuộc tính ABAC:** có thể là cache ở tiến trình API, PDP, Redis hoặc thư viện IAM; role hay owner thay đổi nhưng bản sao chưa cập nhật.
- **Cache quyết định `ALLOW/DENY`:** nếu key chỉ dùng `actor_id` và `action`, kết quả của tài nguyên A có thể bị dùng sai cho tài nguyên B hoặc tenant khác.
- **Cache policy:** một instance còn chạy version cũ, nhất là sau triển khai theo từng đợt hoặc khi sự kiện invalidation bị mất.
- **Cache dữ liệu / HTTP / CDN:** thậm chí khi API đã `DENY`, dữ liệu trước đó có thể được trả về từ một cache nội dung không xét danh tính/tenant. Phải kiểm thử phản hồi cuối cùng.
- **Job nền, worker và kết nối dài:** một job có thể kiểm tra quyền lúc xếp hàng rồi thực thi muộn, hoặc một kết nối đã mở vẫn làm nhiều hành động bằng quyền đã bị thu hồi.

Không phải mọi cache đều sai. Mục tiêu kiểm thử là xác nhận cache **không làm vi phạm hợp đồng hiệu lực quyền** đã định nghĩa, bao gồm thời điểm áp dụng, cơ chế đồng bộ và các ngoại lệ đã được phê duyệt.

## 3. Định nghĩa hợp đồng hiệu lực trước khi viết test

Kiểm thử sẽ mơ hồ nếu không biết quyền phải có hiệu lực **kể từ lúc nào**. Đặc tả nên phân biệt:

- `t_request`: lúc quản trị viên gửi lệnh thu hồi.
- `t_commit`: lúc nguồn quyền xác nhận thay đổi đã được lưu thành công.
- `t_effective`: mốc mà hợp đồng bảo đảm thay đổi có hiệu lực đối với authorization.
- `t_last_allow`: lần cấp phép cuối cùng quan sát được sau thay đổi.

Giả sử hệ thống cam kết **thu hồi tức thời sau khi API thu hồi phản hồi thành công**. Khi đó, mọi quyết định mới ở điểm thực thi server bắt đầu **sau phản hồi thu hồi** phải từ chối quyền đã gỡ; test không được chấp nhận khoảng stale chỉ vì cache còn TTL.

Nếu hệ thống có **giới hạn trễ đồng bộ** `W`, cần viết rõ `t_effective = t_commit + W` (hoặc mốc khác mà hợp đồng quy định) và kiểm thử rằng:

1. Trước mốc này có thể quan sát kết quả cũ nếu đặc tả cho phép.
2. Từ mốc này trở đi, **không còn** `ALLOW` theo quyền đã bị thu hồi.
3. Việc mất message, lỗi Redis, restart hoặc đổi instance không làm hệ thống cấp phép vô hạn.

Ví dụ: nếu `W = 2 giây`, kiểm thử một lần duy nhất lúc giây thứ 3 là chưa đủ cho lỗi không ổn định. Nên gửi các yêu cầu có kiểm soát qua **tất cả replica** sau ranh giới, xác nhận từng kết quả; đo thêm độ trễ thực tế để theo dõi.

**Phân loại mức rủi ro:** quyền quản trị, thay đổi quyền, xuất dữ liệu lớn, truy cập bí mật hoặc dữ liệu tenant khác thường cần cơ chế kiểm tra quyền đủ mới (ví dụ lookup online, phiên bản quyền, thu hồi token/session). Với quyền ít nhạy cảm có thể chấp nhận trễ có giới hạn khi đã ghi thành hợp đồng. TTL chỉ là một lựa chọn kỹ thuật; không tự xác định yêu cầu an toàn.

### Điều kiện tiên quyết cho kiểm thử

- Dùng **user/tenant/resource riêng** cho mỗi ca; chuẩn bị role, grant, ACL, thuộc tính và policy ở nguồn có thẩm quyền.
- Có cách **làm nóng cache** bằng một yêu cầu đầu tiên, và cách chứng minh đã đi qua cache (metric `cache_hit`, trace hoặc debug counter trong môi trường test).
- Có cách xác định **lệnh sửa quyền đã commit**; đọc trạng thái trực tiếp từ nguồn hoặc nhận ACK đã định nghĩa. Không suy từ việc UI hiển thị “thành công”.
- Kiểm tra ở **server/PEP** qua API thực và xác minh dữ liệu không được trả về; đừng chỉ kiểm tra nút trên giao diện.
- Tách mô phỏng thời gian/đồng bộ trong unit, integration test khỏi bài test end-to-end trên môi trường triển khai thật.
- Giữ các test độc lập, đóng mọi session/job và xóa dữ liệu thử nghiệm theo quy trình fixture sau chạy.

## 4. Ma trận kiểm thử stale permission

Mỗi dòng cần tạo trạng thái ban đầu, gọi API để đưa quyền hoặc quyết định **vào cache**, thay đổi nguồn có thẩm quyền, rồi gọi lại **cùng đường thực thi và đường thực thi khác**.

| Tình huống | Trước thay đổi (làm nóng cache) | Thay đổi trạng thái | Kỳ vọng sau mốc hiệu lực |
|---|---|---|---|
Thu hồi grant trực tiếp | `u1` đọc `doc-1` → ALLOW | Revoke `doc.read` | `doc.read` → DENY |
| Gỡ role RBAC | `u1` với role `editor` sửa `doc-1` → ALLOW | Gỡ role `editor` | `doc.update` → DENY |
| Thay membership nhóm | Thành viên `team-finance` → ALLOW | Gỡ `u1` khỏi nhóm | Quyền kế thừa → DENY |
| Đổi ACL của object | `u1` được share `doc-1` → ALLOW | Bỏ share hoặc đổi owner | `doc-1` → DENY, tài liệu khác theo quyền riêng |
| ABAC thay đổi ngữ cảnh | `department=finance` → ALLOW | Chuyển sang `department=sales` | DENY với thao tác chỉ dành cho finance |
| Chuyển tenant | `u1` được truy cập tenant A | Chuyển membership ra khỏi A | Không được dùng ALLOW cũ để đọc tài nguyên A |
| Cập nhật policy | Policy v1 cho phép export | v2 không còn cho phép role đó | Quyết định mới theo v2 → DENY |
| Hết hạn quyền tạm thời | Grant còn trong `valid_until` → ALLOW | Đồng hồ vượt `valid_until` | DENY dù không có sự kiện invalidation |
| Thu hồi session/token | Token hợp lệ và request → ALLOW | Session bị vô hiệu hóa theo hợp đồng | Token cũ không thể tiếp tục thao tác đã cấm |
| Thu hồi quyền service account | Worker được quyền chạy export | Revoke trước khi job chạy | Job kiểm tra lại tại điểm phù hợp và không xuất dữ liệu trái phép |
| Cache `DENY` sau khi grant | `u2` không có quyền → DENY | Cấp quyền hợp lệ | ALLOW chậm nhất theo hợp đồng cập nhật |

Trong mọi bài test có tenant, thêm **đối chứng**: người dùng vẫn được đọc tài nguyên hợp lệ của chính tenant mình, còn tài nguyên tenant khác phải bị chặn. Nếu cả hai đều bị `DENY`, có thể hệ thống vừa được “sửa” bằng cách chặn tất cả, không chứng minh đúng chính sách.

## 5. Kỹ thuật viết test để bắt stale allow

### 5.1. Kịch bản tối thiểu: warm → revoke → assert DENY

Ví dụ sau là mã **minh họa dạng Vitest/TypeScript**. Các hàm `fixture` và `request` là adapter cần nối với API, IAM và database của dự án; chúng không phải tên API chuẩn có sẵn.

```ts
import { describe, it, expect } from "vitest";

describe("authorization cache after revoke", () => {
  it("từ chối quyền export đã thu hồi", async () => {
    const tenant = await fixture.createTenant();
    const user = await fixture.createUser({ tenantId: tenant.id });
    const invoice = await fixture.createInvoice({ tenantId: tenant.id });

    const grant = await fixture.grant({
      userId: user.id,
      action: "invoice.export",
      resourceId: invoice.id,
    });

    // Đưa kết quả ALLOW qua cùng tuyến API cần kiểm thử.
    const first = await request.exportInvoice(user, invoice.id);
    expect(first.status).toBe(200);
    await fixture.assertAuthorizationCacheWasHitOrWarmed(user, invoice);

    // Chỉ đi tiếp sau khi việc thu hồi đã commit.
    await fixture.revoke(grant.id);
    await fixture.waitForRevocationCommit(grant.id);

    // Ví dụ này giả định hợp đồng thu hồi có hiệu lực ngay sau commit.
    const after = await request.exportInvoice(user, invoice.id);
    expect([403, 404]).toContain(after.status);
    expect(after.body).not.toContain(invoice.secretData);
    expect(await fixture.exportArtifactExists(after.requestId)).toBe(false);
  });
});
```

Lỗi mà test cần bắt: endpoint trả `200` hoặc tạo file export do còn dùng `ALLOW` trước khi revoke. Mã `404` chỉ hợp lệ nếu API chủ động che sự tồn tại tài nguyên; `401` dành cho trường hợp không có xác thực hợp lệ, không thay cho một ca từ chối quyền của user đã xác thực.

Trong môi trường có đồng bộ chậm, thay bước “assert ngay” bằng **chờ đến ranh giới hợp đồng bằng đồng hồ kiểm soát hoặc barrier sự kiện**, rồi thử nhiều lần trên các instance; tuyệt đối không chỉnh kỳ vọng thành “ALLOW cũng được” vô thời hạn.

### 5.2. Kiểm thử thời gian mà không dùng sleep tùy tiện

Unit test nên inject **clock** vào cache và policy evaluator. Nếu TTL là 60 giây, cố định `now`, làm nóng cache, thu hồi quyền trong kho giả lập, tiến đồng hồ đến các ranh giới `59.999s`, `60s`, `60.001s`, kiểm tra kết quả theo hợp đồng. Nhớ rằng:

- Nếu chỉ có TTL mà không invalidation, `ALLOW` trước thời điểm hết TTL có thể còn tồn tại; đó là lỗi nếu hợp đồng yêu cầu thu hồi tức thời.
- Cache quyền có thời hạn phải xét cả `valid_until` của grant; một grant hết hạn ở giây thứ 10 không thể được cache `ALLOW` đến giây thứ 60.
- Dùng clock điều khiển cho unit/integration test, nhưng vẫn chạy test trên service thực để bắt đồng hồ lệch, event propagation và cache phân tán.

Mã giả kiểm tra ranh giới của một grant tạm thời:

```text
Given: grant hiệu lực trong [10:00:00, 10:00:30)
When:  10:00:10 -> authorize -> ALLOW và làm nóng cache
Then:  10:00:29 -> ALLOW
Then:  10:00:30 -> DENY (không dùng ALLOW còn TTL)
Then:  10:00:31 -> DENY
```

Với cửa sổ dạng **nửa mở** `[valid_from, valid_until)`, tại đúng `valid_until` grant đã hết hiệu lực. Định nghĩa này cần nhất quán giữa code, policy và test.

### 5.3. Kiểm thử key và phạm vi cache

Đối với quyết định phụ thuộc object và tenant, thử lần lượt các yêu cầu có **cùng user/action nhưng khác resource/tenant/context**:

```text
u1 + invoice.read + inv-A + tenant-A + owner=true  => ALLOW
u1 + invoice.read + inv-B + tenant-B + owner=false => DENY
u1 + invoice.export + inv-A + tenant-A             => DENY
```

Nếu hệ thống dùng `cacheKey = userId + action`, yêu cầu thứ hai có thể tái sử dụng `ALLOW` của yêu cầu đầu. Test không cần biết cách ghép key nội bộ: chỉ cần làm nóng một quyết định rồi thử một **cặp tài nguyên/thuộc tính khác nhau** và xác minh kết quả. Ngoài user/action, một key hoặc cơ chế validation đúng còn phải phân biệt những yếu tố quyết định như resource, tenant, trạng thái/phiên bản ACL, policy version, scope và các thuộc tính ngữ cảnh; không nhất thiết nhét mọi trường thô vào key nếu đã có phiên bản hóa và xác minh nguồn đáng tin cậy.

Thử thêm đổi thứ tự hai yêu cầu (DENY trước, ALLOW sau) để phát hiện cả **stale deny** và sai key.

## 6. Kiểm thử invalidation, phiên bản và race condition

### 6.1. Đa replica và cache phân tán

Một hệ thống có API instance A và B thường có cache cục bộ độc lập:

1. Gửi yêu cầu `ALLOW` qua A và B để cả hai có giá trị cũ.
2. Thu hồi grant và xác nhận thay đổi đã commit.
3. Kích hoạt hoặc quan sát message invalidation, nếu hệ thống dùng cơ chế này.
4. Sau mốc hiệu lực, buộc request đi qua **A, B và instance vừa restart**; tất cả phải `DENY`.
5. Lặp khi một instance bị mất kết nối message broker, nhận message muộn hoặc không theo thứ tự.

Một key đã bị xóa ở Redis không đồng nghĩa cache trong tiến trình API cũng đã bị xóa. Cần quan sát quyết định cuối tại mỗi replica; metric hit/miss chỉ bổ trợ cho bằng chứng.

### 6.2. Race giữa lấy quyết định và ghi cache

Trường hợp thường bị bỏ sót:

```mermaid
sequenceDiagram
  participant A as API A
  participant P as PDP
  participant S as Kho quyền
  participant C as Cache
  A->>P: authorize (đọc quyền v7)
  P->>S: read grant v7
  Note over P,S: PDP bị trễ trước khi ghi cache
  S-->>C: revoke v8, invalidate
  P->>C: set ALLOW(v7) sau invalidate
  A->>C: authorize request mới
  C-->>A: ALLOW cũ (lỗi)
```

Đây là lỗi **invalidation đến trước cache write**: dù đã phát sự kiện thu hồi, một kết quả cũ vẫn được ghi lại sau đó. Test cần chủ động chặn tại điểm “read v7”, commit revoke v8, cho phép write v7 rồi gửi request mới. Cơ chế khắc phục có thể là so phiên bản grant/policy trước khi ghi và trước khi dùng cache, dùng epoch/monotonic version, hoặc bảo đảm invalidation và ghi cache có thứ tự đúng. Chỉ xóa key một lần thường không đủ để xử lý race này.

### 6.3. Message mất, duplicate, reorder và khởi động lại

Lập kịch bản:

- Event invalidation bị mất hoặc delay: hệ thống còn bảo đảm bound `W` nhờ TTL ngắn, kiểm tra phiên bản hoặc đường đồng bộ lại không?
- Event đến trùng hai lần: xử lý có **idempotent** và không làm sống lại quyền cũ?
- Event phiên bản `v9` đến trước `v8`: cache có tránh áp dụng sự kiện cũ đè lên trạng thái mới?
- Restart instance hoặc khôi phục Redis snapshot: dữ liệu `ALLOW` cũ có được dùng lại trước khi xác minh version?
- Kho quyền, cache hoặc broker gặp sự cố: với hành động nhạy cảm, hệ thống có **từ chối an toàn** theo chính sách thay vì mặc nhiên tin ALLOW stale?

Đối với thao tác nhạy cảm, cơ chế `stale-while-revalidate` thích hợp với cache nội dung thường **không mặc nhiên phù hợp** với cache quyết định `ALLOW`: cho phép ngay từ giá trị cũ trong lúc kiểm tra nền có thể gây lộ dữ liệu không thể thu hồi.

## 7. Token, session và công việc bất đồng bộ

### Token mang quyền cũ

Kiểm thử bằng chính **access token được cấp trước khi revoke**, không chỉ token mới:

1. Đăng nhập lấy token T có claim `role=finance`, xác minh request export thành công.
2. Gỡ role trong kho quyền và chờ mốc hiệu lực.
3. Gửi lại token T vào API export; kỳ vọng `DENY` theo hợp đồng.
4. Đăng nhập/refresh token T2 và kiểm tra claim/quyết định sau khi cập nhật.

Token còn hạn sử dụng `exp` **không bắt buộc còn quyền** nếu hệ thống quy định revoke phải hiệu lực sớm hơn. Có thể cần tra trạng thái quyền online, so `authz_version`, thu hồi session, introspection hoặc token ngắn hạn kết hợp giới hạn trễ đã cam kết. Việc đổi token ở client không tự xử lý API vẫn chấp nhận T.

### Job và hoạt động kéo dài

Ví dụ: API cho phép user lên lịch export, nhưng việc xuất thực tế diễn ra 10 phút sau trong worker. Nếu chỉ authorize lúc xếp hàng, quyền có thể đã bị thu hồi trước khi worker đọc dữ liệu. Thiết kế phải quy định **thời điểm kiểm tra quyền** cho hành động lâu dài; kiểm thử bao gồm thu hồi sau enqueue nhưng trước khi worker chạy, và thu hồi giữa các bước của một batch nhạy cảm nếu policy yêu cầu kiểm tra lại.

Không nhất thiết hủy mọi tác vụ đang chạy ở mọi hệ thống; phải kiểm chứng đúng hợp đồng an ninh áp dụng cho loại thao tác, mức nhạy cảm dữ liệu và quyền của người khởi tạo hoặc service thực thi.

## 8. Tổ chức bộ kiểm thử theo tầng

| Tầng | Mục đích | Kỹ thuật phù hợp |
|---|---|---|
Unit | Phát hiện lỗi TTL, key, grant hết hạn, so version | Fake clock, fake repository, table-driven tests |
Integration | Đánh giá cache + policy engine + storage + invalidation | Redis/broker test instance, barrier đồng bộ, fault injection |
API/E2E | Khẳng định PEP thực thi quyết định và không trả dữ liệu | API thật, token cũ, nhiều replica, DB kiểm chứng side effect |
Chaos/resilience | Tái hiện lỗi network, event mất, restart, rollback | Chặn event, pause consumer, đổi thứ tự event, restart cache |
Regression | Ngăn lỗi quay lại khi sửa role/policy/caching | Bộ kịch bản revoke/tenant/ABAC chạy theo CI |

Nên dùng **barrier** hoặc hook kiểm soát sự kiện để tạo race có thể lặp lại. `sleep(1000)` cố định vừa chậm vừa dễ flaky trên CI; nếu cần polling trong E2E, polling phải có timeout, mốc hiệu lực và ghi nhận từng quyết định. Đừng tự flush toàn bộ cache trước mỗi assert sau revoke: thao tác đó có thể vô tình che giấu lỗi invalidation cần kiểm tra.

Với thao tác tạo tác dụng phụ (export, update, delete, cấp quyền), assert **cả HTTP status và tác dụng thực tế**: không có file được tạo, không có record bị sửa, không có job được chạy. Một API trả 403 sau khi đã thực hiện side effect vẫn là sai.

## 9. Quan sát, bằng chứng và tiêu chí đạt

Mỗi ca test nên ghi:

- `test_case_id`, scenario, user/role, action, resource, tenant và policy version đã ẩn danh hoặc dùng ID thử nghiệm.
- Thời điểm thay đổi được commit, mốc hiệu lực theo hợp đồng, request IDs và instance đã xử lý.
- Quyết định kỳ vọng và thực tế (`ALLOW/DENY`), HTTP status, side effect quan sát được.
- Cache hit/miss, version của grant/policy, sự kiện invalidation hoặc dấu hiệu mất đồng bộ (nếu đo được).
- Kết quả từng lần thử sau mốc hiệu lực, độ trễ truyền thay đổi và tình trạng khắc phục.

Ví dụ bảng báo cáo:

| Case | Mốc hiệu lực | Quan sát sau mốc | Kết quả |
|---|---|---|---|
SP-01 Revoke direct grant | 10:00:00.000 | API A và B đều `DENY`; không có export artifact | PASS |
| SP-02 Remove role | 10:01:00.000 | API B vẫn `ALLOW` lúc 10:01:00.180 | **FAIL: stale allow** |
| SP-03 Update ABAC | 10:02:02.000 | `DENY` với ngữ cảnh mới; `ALLOW` cho case đối chứng | PASS |
| SP-04 Lost invalidation | 10:03:02.000 | Không có log của một replica; chưa xác minh được phản hồi | **INCONCLUSIVE** |

Nếu bằng chứng thiếu, ghi `INCONCLUSIVE` và điều tra độ phủ log; **không đánh dấu PASS từ việc không phát hiện ALLOW**. Không ghi token thật, mật khẩu, nội dung hóa đơn hoặc dữ liệu cá nhân vào báo cáo test. Bảo vệ trace và audit log bằng phân quyền.

Các chỉ số hữu ích trong vận hành gồm `revocation_effective_lag` (theo percentile và cực trị), số lần `ALLOW` sau thời điểm bắt buộc từ chối, số instance chưa cập nhật version, tỷ lệ event invalidation lỗi và tỷ lệ endpoint/job có kiểm thử revoke. Khi một stale allow xảy ra trên dữ liệu nhạy cảm, cần coi đó là dấu hiệu sự cố bảo mật để khoanh vùng và đánh giá tác động, không chỉ là lỗi cache hiệu năng.

## 10. Thực hành tổng hợp: phát hiện lỗi xuất dữ liệu xuyên tenant

Hệ thống SaaS có tenant `alpha` và `beta`. Ban đầu nhân viên hỗ trợ `agent-7` được cấp quyền tạm thời xuất một báo cáo của `beta` đến 11:00, đồng thời có quyền đọc dữ liệu `alpha` theo vai trò thông thường. PDP cache `ALLOW` trong 5 phút; mỗi API instance cũng lưu quyết định tại chỗ. Lúc 10:59, cả instance A và B được làm nóng bằng request hợp lệ.

Đến 11:00 quyền hỗ trợ hết hạn; không có thao tác revoke thủ công, nên có thể **không phát ra event invalidation**. Đội kiểm thử quan sát A từ chối export lúc 11:00:01 nhưng B vẫn cấp export `beta` lúc 11:02.

**Câu hỏi thực hành:**

1. Đây là stale allow do điều kiện nào? Vì sao không thể kết luận “TTL còn hạn” là lý do hợp lệ?
2. Ít nhất bốn điểm nào cần đối soát để tìm nguyên nhân khác nhau giữa A và B?
3. Hãy nêu ba assertion kiểm thử cần có, trong đó một assertion xác nhận trường hợp hợp lệ.
4. Nêu một cách sửa về thiết kế và cách test hồi quy.

**Gợi ý trả lời:**

- Grant hết `valid_until=11:00`; cache quyết định của B chưa giới hạn thời hạn `ALLOW` theo thời điểm hết hiệu lực. B không được tiếp tục dùng `ALLOW` dù TTL kỹ thuật chưa hết.
- Kiểm tra phiên bản và thời điểm của grant, policy hiện hành, code tính TTL/quy tắc cache key, đồng hồ của mỗi instance, event invalidation và trace PDP/PEP; xác minh phản hồi API có tạo file thật không.
- Assertion (1): sau 11:00, request export `beta` qua A/B đều `DENY`; (2): không có file export hoặc job mới được tạo; (3): `agent-7` vẫn đọc tài nguyên `alpha` mà role hiện hành cho phép.
- Cache `ALLOW` cần `expires_at = min(cacheTTL deadline, grant.valid_until, các ranh giới điều kiện khác)`, hoặc kiểm tra trực tiếp `valid_until` và version tại thời điểm quyết định; bổ sung test qua từng replica với fake clock ở `10:59:59`, `11:00:00`, `11:00:01` và kiểm tra end-to-end.

**Điểm cần nhớ:** Một hệ thống phân quyền chỉ an toàn khi **quyết định cấp quyền được áp dụng theo trạng thái và ngữ cảnh còn hiệu lực**. Kiểm thử stale permission phải chủ động làm nóng cache, thay đổi quyền, tạo trường hợp đồng bộ chậm và chứng minh server từ chối đúng hạn; việc “cache có TTL” hoặc “giao diện đã ẩn nút” không đủ để kết luận.
