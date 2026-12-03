# Secure evolvability là gì

**Secure evolvability** là **khả năng thay đổi và mở rộng một hệ thống theo thời gian mà vẫn duy trì, kiểm chứng và có thể nâng cao các thuộc tính bảo mật cốt lõi**. Thay đổi ở đây không chỉ là thêm tính năng: còn bao gồm chuyển kiến trúc, nâng cấp API, thay cơ chế xác thực, sửa chính sách phân quyền, luân chuyển khóa, di trú dữ liệu, thay thư viện và loại bỏ thành phần cũ.

Một hệ thống có thể an toàn tại thời điểm triển khai đầu tiên nhưng trở nên kém an toàn sau vài lần phát hành: thêm API bỏ qua authorization, giữ endpoint cũ không có MFA để tương thích, chuyển dữ liệu sang một service chưa phân tách tenant, hoặc rollback làm sống lại quyền đã bị thu hồi. Secure evolvability đặt câu hỏi quan trọng: **sau thay đổi, các đảm bảo bảo mật nào vẫn đúng, bằng chứng nào chứng minh chúng đúng, và hệ thống sẽ xử lý ra sao nếu việc chuyển đổi thất bại?**

Trong chương **Secure evolvability** của module **Secure Design Principles**, khái niệm này vận dụng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời thực hành **xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai**. Khả năng tiến hóa an toàn là thuộc tính của **kiến trúc, quy trình thay đổi, cách kiểm chứng và khả năng phục hồi**, không phải một framework hay công cụ riêng lẻ.

> **Tư duy cốt lõi:** một thay đổi chỉ được coi là hoàn thành về bảo mật khi hệ thống vẫn giữ các bất biến cần thiết ở **trước, trong và sau** quá trình chuyển đổi — kể cả khi các phiên bản cũ và mới cùng chạy.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa secure evolvability, phân biệt với maintainability, extensibility, backward compatibility, resilience và security by design.
2. Nhận diện các rủi ro xuất hiện khi mở rộng tính năng, thêm service, thay đổi luồng dữ liệu, cơ chế danh tính, policy và dependency.
3. Xây dựng **security invariants** (bất biến an toàn) và **fitness functions** (phép kiểm chứng kiến trúc) áp dụng xuyên suốt các phiên bản.
4. Thiết kế thay đổi có kiểm soát bằng **threat modeling theo thay đổi, hợp đồng phiên bản, migration từng bước, rollout theo giai đoạn, rollback và loại bỏ đường cũ**.
5. Giải thích vì sao không được giữ cơ chế yếu mãi mãi chỉ để tương thích, và vì sao rollback ứng dụng không được hoàn tác các sự kiện thu hồi bảo mật.
6. Phác thảo và kiểm thử một kế hoạch chuyển đổi từ kiến trúc đơn tenant sang đa tenant mà không làm lộ dữ liệu chéo tenant.

## 1. Từ hệ thống an toàn tại một thời điểm đến hệ thống an toàn qua nhiều phiên bản

Đánh giá thiết kế an toàn thông thường thường tập trung vào một phiên bản:

- API có xác thực và phân quyền đúng không?
- Dữ liệu nhạy cảm có được bảo vệ không?
- Nếu dependency lỗi, hệ thống có fail safely không?
- Ranh giới tin cậy và bề mặt tấn công đã được nhận diện chưa?

Secure evolvability bổ sung một chiều **thời gian**:

- Khi giới thiệu API v2, API v1 có tiếp tục bảo vệ dữ liệu như đã cam kết không?
- Khi một số instance đã chạy code mới và số còn lại chạy code cũ, policy nào được thực thi?
- Khi thay khóa ký, client và server có nhận được bộ khóa tin cậy đúng thứ tự không?
- Khi di trú dữ liệu, quyền truy cập và phân tách tenant có còn đúng trong giai đoạn dual-read/dual-write không?
- Khi phát hiện lỗ hổng, có thể rút bỏ thuật toán hoặc endpoint yếu mà không làm tê liệt toàn hệ thống không?
- Nếu rollout thất bại, có thể quay về trạng thái hoạt động mà **không khôi phục các quyền đã bị thu hồi** không?

### 1.1. Phân biệt các khái niệm liên quan

| Khái niệm | Trọng tâm | Ví dụ | Khác với secure evolvability ở đâu? |
|---|---|---|---|
| **Maintainability** | Dễ sửa chữa, đọc hiểu và bảo trì | Module nhỏ, test rõ ràng | Code dễ sửa vẫn có thể tạo lỗ hổng khi đổi policy |
| **Extensibility** | Dễ thêm hành vi hoặc tích hợp | Plugin, API extension | Điểm mở rộng có thể trở thành đường leo thang đặc quyền |
| **Backward compatibility** | Client cũ tiếp tục hoạt động | Giữ endpoint v1 trong giai đoạn nâng cấp | Không được đồng nghĩa với giữ mãi giao thức yếu |
| **Resilience** | Chịu lỗi và khôi phục khi có sự cố | Failover, retry, backup | Secure evolvability còn xét **tính đúng đắn bảo mật qua thay đổi** |
| **Security by design** | Đưa bảo mật vào thiết kế ngay từ đầu | Least privilege, trust boundary | Secure evolvability giữ và phát triển các đảm bảo ấy qua nhiều thế hệ |
| **Crypto agility** | Thay thuật toán, khóa, giao thức mật mã có kiểm soát | Rotation khóa, ngừng thuật toán cũ | Là một năng lực chuyên biệt của secure evolvability |

Các thuộc tính này bổ trợ nhau. Kiến trúc module hóa giúp giảm phạm vi thay đổi, nhưng nếu một module có thể tự cấp quyền rộng hoặc bỏ qua điểm thực thi policy thì **tính mở rộng không đồng nghĩa với tính an toàn**.

### 1.2. Định nghĩa kết quả tốt

Một thay đổi có secure evolvability tốt khi:

1. **Bất biến bảo mật được định nghĩa rõ** và không suy yếu trong quá trình chuyển đổi.
2. **Tác động của thay đổi có ranh giới**, tránh phát tán quyền hoặc cấu hình sang thành phần không liên quan.
3. **Các phiên bản có hợp đồng tương thích được kiểm chứng**, bao gồm token, API, dữ liệu, chính sách và hành vi lỗi.
4. **Có thể phát hiện sai lệch** qua test, telemetry, audit và kiểm tra trạng thái thật.
5. **Có đường rollback/roll forward an toàn**, không khôi phục lại credential, quyền hoặc cấu hình nguy hiểm.
6. **Có kế hoạch loại bỏ** cơ chế cũ, giảm dần bề mặt tấn công thay vì tích lũy mã tương thích mãi mãi.

## 2. Vì sao hệ thống thay đổi lại phát sinh rủi ro bảo mật mới?

Một thay đổi tưởng như nhỏ có thể tác động qua nhiều ranh giới.

**Ví dụ:** ứng dụng quản lý đơn hàng ban đầu chỉ phục vụ một công ty. Nhóm sản phẩm muốn bán cho nhiều công ty, thêm trường `tenant_id` và một API báo cáo mới.

- API cũ truy vấn đơn hàng theo `order_id` mà không lọc `tenant_id`.
- Job export chạy dưới tài khoản service có quyền đọc toàn bộ cơ sở dữ liệu.
- Cache cũ dùng khóa `order:{id}`, chưa có tenant.
- Audit chỉ ghi `user_id`, không ghi tenant.
- Test cũ chỉ có một tenant nên không phát hiện chéo tenant.

Chức năng mới có thể chạy đúng theo happy path nhưng lại vi phạm bất biến **“người dùng tenant A không thể đọc/sửa dữ liệu tenant B”** qua API cũ, cache hoặc background job.

### 2.1. Những dạng thay đổi thường cần xem xét bảo mật

| Dạng thay đổi | Rủi ro bảo mật | Câu hỏi cần đặt |
|---|---|---|
| Thêm endpoint hoặc tính năng | Điểm vào mới, thiếu validation/authorization | Mọi đường vào có cùng policy và kiểm tra resource không? |
| Tách service/microservice | Ranh giới tin cậy, danh tính workload và quyền mới | Service đích xác minh ai đang gọi và thay mặt ai? |
| Thêm tenant/region | Rò dữ liệu, policy địa lý, phân quyền chéo | Có invariant về tenant/region ở DB, cache, queue, object storage không? |
| Đổi token/SSO | Sai audience, issuer, phiên cũ, khóa cũ | Resource server có kiểm tra trust set và session state đúng không? |
| Di trú DB/schema | Cột phân quyền thiếu/null, backfill sai, rollback mất trạng thái | Trong mỗi pha, dữ liệu đang đọc từ đâu và được bảo vệ thế nào? |
| Nâng cấp dependency | Breaking change, lỗ hổng mới, thay mặc định an toàn | Có kiểm soát version, provenance và regression test không? |
| Đổi mã hóa/khóa | Không giải mã được dữ liệu cũ hoặc chấp nhận khóa đã lộ | Có kế hoạch chuyển đổi trust, key version và ngừng khóa không? |
| Feature flag | Đường triển khai ngoài policy, cấu hình bật rộng | Ai có quyền bật, flag bị lỗi thì hành vi nào là mặc định? |
| Rollback hoặc disaster recovery | Phục sinh phiên/quyền đã thu hồi | Tập trạng thái bảo mật nào không được rollback? |
| Ngừng API cũ | Client còn phụ thuộc, fallback không an toàn | Có số liệu sử dụng, sunset plan và lộ trình di trú không? |

## 3. Bất biến bảo mật là điểm tựa cho khả năng tiến hóa

**Security invariant** là một điều kiện phải luôn đúng trong một phạm vi cụ thể, bất kể code đang ở phiên bản nào.

Ví dụ:

- Người dùng chỉ được đọc dữ liệu thuộc tenant được phép theo quyết định authorization hiện hành.
- Mọi thao tác ghi nhạy cảm phải được xác thực, phân quyền và kiểm tra trạng thái tài nguyên tại điểm thực thi.
- Không API nào chấp nhận access token sai issuer hoặc audience, dù client đang dùng phiên bản cũ.
- Quyền đã bị thu hồi không được tự động cấp lại sau rollout, rollback hoặc restore.
- Tài khoản workload không được có quyền sửa resource ngoài phạm vi nhiệm vụ.
- Một thao tác tạo job không được tự động bỏ kiểm tra quota, tenant hoặc audit chỉ vì chạy bất đồng bộ.
- Không ghi mật khẩu, raw token, private key hay dữ liệu bí mật vào log và trace.

### 3.1. Phân biệt invariant với tham số cấu hình

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| **Bất biến** | Không có truy cập chéo tenant trái phép | Không cho feature flag hoặc phiên bản API bỏ qua |
| **Chính sách biến đổi có kiểm soát** | Role nào được xuất báo cáo, khi nào yêu cầu step-up | Versioned policy, review, audit và kiểm thử |
| **Tham số vận hành** | Timeout 2 giây, quota 5 job đồng thời | Cấu hình có giới hạn, load test và rollback |
| **Mục tiêu dịch vụ** | p99 latency, error budget, thời gian khôi phục | Monitoring, SLO và incident response |

“Không bao giờ có lỗi” không phải invariant thiết kế có thể kiểm chứng. Ngược lại, “mọi truy vấn đọc đơn hàng đều áp điều kiện tenant từ principal đã xác thực” là một cam kết cụ thể có thể kiểm thử.

### 3.2. Invariant phải đúng trong giai đoạn chuyển tiếp

```mermaid
flowchart LR
    A["V1: trạng thái ban đầu"] --> B["Expand: hỗ trợ cả định dạng cũ/mới"]
    B --> C["Migrate: chuyển dữ liệu/traffic từng phần"]
    C --> D["Enforce: chính sách mới hoạt động"]
    D --> E["Contract: loại bỏ đường cũ"]
    A -. "security invariant" .-> E
```

Một lỗi thường gặp là chỉ kiểm tra trạng thái cuối `V2`. Thực tế, nguy cơ cao có thể nằm tại **giai đoạn V1 và V2 cùng hoạt động**: một node đã yêu cầu tenant context còn node cũ chấp nhận request không có nó; một cache đã dùng key mới nhưng worker cũ vẫn đọc key cũ.

Vì vậy, với từng pha cần chỉ rõ:

1. Dữ liệu nào có authority?
2. Version nào được phép đọc/ghi và loại token nào được chấp nhận?
3. Authorization được thực thi tại đâu?
4. Mất kết nối hoặc dữ liệu không tương thích được xử lý thế nào?
5. Điều kiện nào mới cho phép chuyển sang pha tiếp theo?

## 4. Nguyên tắc thiết kế tạo nền tảng tiến hóa an toàn

### 4.1. Đặc quyền tối thiểu qua mỗi thay đổi

Mỗi service, pipeline hoặc role mới nên được cấp **phạm vi quyền nhỏ nhất**. Khi tách hệ thống, không copy nguyên quyền của monolith sang tất cả microservice. Khi thêm chức năng quản trị, không cấp quyền xóa toàn bộ tài nguyên chỉ vì cần đọc trạng thái cluster.

Các quyền cũ không còn dùng cần được rà soát và thu hồi theo kế hoạch. Nếu chỉ liên tục **thêm quyền** cho tiện di trú, bề mặt tấn công tăng theo mỗi phiên bản.

### 4.2. Mặc định an toàn với khả năng tương thích có giới hạn

Không biết `tenant_id`, không hiểu token version mới hoặc không xác minh được resource ownership thì **không tự cho phép**. Hệ thống có thể từ chối hoặc chuyển qua luồng di trú có kiểm soát, nhưng không đưa ra chế độ `allowAllForLegacyClients=true`.

Mỗi ngoại lệ tương thích cần **chủ sở hữu, phạm vi, ngày hết hạn, biện pháp bù đắp và phép đo mức sử dụng**. Ngoại lệ “tạm thời” không có điểm kết thúc thường trở thành cơ chế yếu tồn tại nhiều năm.

### 4.3. Phòng vệ chiều sâu khi tách thành phần

Một gateway kiểm tra token không có nghĩa service đích có thể tin mọi header tự khai. Một UI ẩn nút admin không thay server-side authorization. Một DB có row-level policy không thay việc kiểm tra lệnh và tenant ở service. Các lớp bảo vệ bổ sung giúp hạn chế tác động khi một thành phần thay đổi lỗi.

### 4.4. Bảo vệ ranh giới tin cậy trong mọi phiên bản

Khi API, queue, event, storage hoặc người vận hành đi qua một thành phần mới, cần đánh giá lại **ai xác thực ai**, **thông tin nào có thể giả mạo** và **ai có quyền biến dữ liệu thành quyết định**.

Ví dụ, thêm một worker để xử lý thanh toán không có nghĩa worker được tin trường `approved_by` trong message do client truyền. Message chỉ nên tham chiếu lệnh đã được xác thực, action/resource được cho phép và trạng thái đã commit hoặc có thể kiểm tra lại.

### 4.5. Xử lý lỗi có kiểm soát

Không tương thích, cache stale, policy store lỗi hoặc rollout chưa đồng bộ không được dẫn tới bỏ authentication/authorization. Nhưng fail closed tất cả luồng không cần thiết cũng có thể gây gián đoạn: phải phân loại theo rủi ro.

Ví dụ, dữ liệu cấu hình đọc công khai có thể tiếp tục với bản hợp lệ đã cache trong thời hạn cho phép; thao tác tăng quyền admin thì phải từ chối khi thiếu quyết định quyền đáng tin.

## 5. Thiết kế kiến trúc để thay đổi có ranh giới

Một kiến trúc dễ tiến hóa an toàn thường có những điểm sau:

| Năng lực | Cách thiết kế | Lợi ích bảo mật |
|---|---|---|
| **Ranh giới module/service rõ** | Giao diện xác định, dữ liệu thuộc chủ sở hữu | Giảm số đường có thể bỏ qua policy |
| **Điểm thực thi quyền thống nhất về nguyên tắc** | PEP tại mọi đường thực thi, PDP/policy có version | Không để API cũ và worker mới áp quy tắc trái nhau |
| **Hợp đồng có phiên bản** | API schema, event schema, token profile, dữ liệu | Phát hiện tương thích sai thay vì âm thầm đoán |
| **Config là dữ liệu có kiểm soát** | Review, ownership, giới hạn giá trị, audit | Ngăn “đổi config” trở thành bypass bảo mật |
| **Thay đổi bền vững, có lịch sử** | Migration ghi version, idempotency, outbox khi cần | Dễ đối soát sự kiện và quay lại trạng thái đáng tin |
| **Test cho bất biến** | Integration, contract, authorization và migration tests | Chứng minh điều kiện qua các phiên bản |
| **Quan sát có bảo vệ** | Metrics, log, trace, audit không chứa secret | Phát hiện khác biệt mà không tạo data leak |
| **Có đường loại bỏ thành phần cũ** | Deprecation, sunset, đo usage, plan thay thế | Giảm nợ bảo mật và bề mặt tấn công |

**Tách service không tự động cải thiện bảo mật.** Nếu mỗi service có policy riêng không nhất quán, token truyền lan khắp nơi và quyền DB rộng, kiến trúc mới có thể nguy hiểm hơn monolith. Khả năng tiến hóa đến từ **hợp đồng, ranh giới, quyền và phép kiểm chứng**, không đến từ số lượng microservice.

## 6. Threat modeling theo thay đổi: đánh giá delta thay vì chỉ phiên bản cuối

Trước một thay đổi kiến trúc, cần hỏi **điều gì mới xuất hiện hoặc biến mất**.

### 6.1. Quy trình đề xuất

1. **Mô tả thay đổi:** chức năng, dữ liệu, API, policy, dependency, version và nguồn traffic.
2. **Vẽ đường đi trước/sau:** xác định nơi dữ liệu đi qua, nơi có quyền quyết định và nơi cấu hình được phân phối.
3. **Liệt kê tài sản và invariants:** danh tính, quyền, tenant, secret, audit, availability, trạng thái thu hồi.
4. **Tìm ranh giới mới:** service, queue, vendor, vùng cloud, pipeline, operator hoặc client cũ.
5. **Tìm đường bypass:** endpoint cũ, job nền, internal API, cache, maintenance script, schema fallback.
6. **Thiết kế từng pha migration:** kết hợp version nào, feature flag nào, ai được bật và cách fail safely.
7. **Chọn bằng chứng:** test, metrics, audit, kết quả kiểm tra security properties và tiêu chí rollback.
8. **Ghi nhận quyết định:** tài liệu kiến trúc/ADR có owner, hạn xử lý ngoại lệ và lộ trình sunset.

### 6.2. Bảng đánh giá delta

| Câu hỏi | Trước thay đổi | Sau thay đổi | Rủi ro mới | Kiểm soát |
|---|---|---|---|---|
| Ai có thể gọi API? | Mobile app nội bộ | Mobile + đối tác API | Token audience/client mới | Phân biệt issuer, audience, scope |
| Ai lưu dữ liệu? | Một database | DB + object storage | Bucket chia sẻ ngoài tenant | Access policy, prefix/object ownership |
| Ai thực thi job? | API đồng bộ | Worker bất đồng bộ | Message replay và service privilege | Verified command, idempotency, workload identity |
| Chính sách quyền ở đâu? | Monolith | Gateway + service + PDP | Mỗi nơi kiểm tra khác nhau | PEP có hợp đồng và test nhất quán |
| Dấu vết ở đâu? | Log ứng dụng | Log + audit + vendor | Thiếu event hoặc rò dữ liệu | Audit schema, retention, redaction |

## 7. Architecture Decision Record (ADR) cho thay đổi bảo mật

Một quyết định thay đổi quan trọng nên lưu ít nhất:

```text
Title: Migrate order API to tenant-aware authorization
Status: Proposed / Accepted / Superseded
Owner: Platform + Security + Order Team

Context:
  - V1 dùng order_id, chưa có tenant context.
  - V2 phục vụ nhiều tổ chức, có dữ liệu nhạy cảm.

Security invariants:
  - Không đọc/sửa order của tenant khác.
  - Không tin tenant_id do caller tự khai.
  - Mọi cập nhật đều có audit và resource version.

Options:
  - Thêm tenant guard vào V1, sau đó triển khai V2.
  - Chuyển ngay sang V2 với toàn bộ traffic.

Decision:
  - Enforce guard ở V1 trước.
  - Expand schema, backfill, kiểm chứng, canary V2.
  - Chỉ sunset V1 sau khi đo không còn traffic cần thiết.

Risks:
  - Cache key cũ thiếu tenant.
  - Worker export chạy trên quyền DB quá rộng.

Validation:
  - Test chéo tenant cho API, worker, cache.
  - Shadow policy comparison, canary deny metrics.
  - Kill switch không bỏ qua authorization.

Rollback:
  - Có thể rollback code bằng bản đã sửa tenant guard.
  - Không phục hồi trạng thái quyền đã thu hồi.
```

ADR giúp người sau hiểu **vì sao** quyết định được đưa ra. Nó không thay review thực tế hoặc test; quyết định chấp nhận rủi ro có thời hạn cần được theo dõi đến khi đóng.

## 8. Security fitness functions: kiểm chứng bảo mật liên tục

Một **fitness function** là phép kiểm tra có thể chạy lặp để đánh giá một thuộc tính kiến trúc. Với secure evolvability, nên biến những bất biến quan trọng thành **test, rule trong CI/CD hoặc kiểm tra runtime**.

Ví dụ:

| Invariant | Phép kiểm chứng | Khi chạy |
|---|---|---|
| Không truy cập dữ liệu chéo tenant | Test API/DB/cache với hai tenant khác nhau | PR, integration, pre-release |
| Token sai audience không được chấp nhận | Test token hợp lệ về chữ ký nhưng aud sai | Auth change và regression |
| Không workload nào có quyền cluster-admin ngoài policy | Kiểm tra IAM/RBAC và policy-as-code | IaC change, trước deploy, định kỳ |
| Không log raw credential | Test marker giả qua logger/trace/collector | Unit/integration và observability upgrade |
| Thao tác đặc quyền có audit bền vững | Test commit/outbox, audit gap và recovery | Integration, failure injection |
| API cũ không được bypass policy mới | Contract/security regression test cho cả v1/v2 | Suốt migration |
| Rollback không phục sinh quyền/phiên đã hủy | Restore/rollback scenario test | Diễn tập DR và release |
| Không chấp nhận thuật toán ký đã loại bỏ | Negative test JWT/crypto verification | Key rotation, library upgrade |

### 8.1. Ví dụ test authorization đa tenant

```typescript
// Pseudocode kiểm thử: tên API/hàm minh họa.
describe("orders isolation across versions", () => {
  for (const apiVersion of ["v1", "v2"]) {
    it("does not expose tenant B data to tenant A", async () => {
      const tokenA = await issueTestToken({
        subject: "user-a",
        tenant: "tenant-a",
        audience: "orders-api"
      });
      const orderB = await createOrderForTenant("tenant-b");

      const response = await testClient.get(
        apiVersion,
        orderB.id,
        tokenA
      );
      expect([403, 404]).toContain(response.status);
      expect(response.body).not.toContain(orderB.privateMarker);
    });
  }
});
```

Test này minh họa **điều kiện an toàn mong đợi**, không phải mã test chạy độc lập. Chọn 403 hoặc 404 theo chính sách tránh lộ tồn tại tài nguyên; không mặc định mọi hệ thống bắt buộc trả một mã giống nhau. Cần kiểm tra thêm write, list, search, export, cache, job async và truy cập storage trực tiếp. Chỉ kiểm tra happy path của API v2 là chưa đủ.

### 8.2. Test phải chứng minh cả “allow đúng” và “deny đúng”

Một test suite chỉ kỳ vọng 403 cho tất cả yêu cầu có thể đạt điểm bảo mật nhưng làm dịch vụ vô dụng. Cần kiểm tra đồng thời:

- User có quyền trong tenant đúng có thể hoàn thành nhiệm vụ.
- User thiếu quyền bị từ chối, kể cả thay URL, body hoặc role.
- Client dùng version cũ không được nhận quyền bổ sung.
- Khi PDP, cache hoặc service phụ thuộc lỗi, hành động nhạy cảm không chuyển sang permit mặc định.
- Token/credential đã thu hồi không sống lại sau deploy, restart hoặc backup restore.

## 9. Tiến hóa API và hợp đồng tương thích an toàn

API versioning không chỉ là đổi đường dẫn `/v1` thành `/v2`. Nó có thể thay đổi:

- Field nào được client gửi và server tin;
- Ai được cấp quyền cho action;
- Cách biểu diễn resource, tenant, owner và trạng thái;
- Mã lỗi/response phục vụ quyết định phía client;
- Cách xử lý request đồng thời, retry và idempotency.

### 9.1. Bốn quy tắc khi hỗ trợ version cũ

1. **Duy trì security floor:** mọi version đang hoạt động phải đạt ngưỡng bảo vệ tối thiểu đã công bố; version cũ thiếu guard phải được sửa hoặc dừng.
2. **Không dựa vào field do client tự khai để cấp quyền:** `user_id`, `tenant_id`, `role` trong body/query/header không thay principal đã xác thực.
3. **Validate rõ ràng:** field mới có default an toàn, field không biết không tự biến thành quyền; tránh mass assignment và ambiguous parsing.
4. **Có kế hoạch sunset:** đo traffic, thông báo thay thế, đặt hạn tương thích, ngừng cơ chế yếu và kiểm tra không còn đường fallback.

### 9.2. Ví dụ API cũ và mới

**Thiết kế nguy hiểm:**

```json
{
  "order_id": "ORD-42",
  "tenant_id": "tenant-b",
  "role": "admin"
}
```

Nếu server tin trực tiếp `tenant_id` và `role` trong payload để trả đơn hàng thì caller có thể thử thay dữ liệu và nâng quyền.

**Thiết kế tốt hơn:**

```text
Authenticated principal:
  subject  = user:42
  tenant   = tenant-a
  roles    = [order-reader]

Command:
  order_id = ORD-42

Server:
  1. Validate command schema.
  2. Resolve order ownership from authoritative data.
  3. Evaluate principal + action + resource + tenant.
  4. Deny if mismatch.
  5. Return only fields allowed by policy.
```

Version mới có thể hỗ trợ scope hoặc field phong phú hơn, nhưng **ngưỡng kiểm tra quyền phải áp cho cả v1 lẫn v2**. Nếu chưa thể sửa API cũ, không cho API đó xử lý dữ liệu yêu cầu policy mới cho đến khi có biện pháp đủ mạnh.

### 9.3. Compatibility không bao gồm “downgrade bảo mật tự động”

Nếu client không hỗ trợ một cơ chế xác thực bắt buộc, không tự rơi về password/token yếu hoặc endpoint không xác thực. Thay vào đó, cung cấp thông báo nâng cấp, đường migration và hỗ trợ hợp lệ trong thời gian đã định. Kiểm tra downgrade cả ở gateway, API, SDK, proxy và cơ chế discovery.

## 10. Tiến hóa data schema và di trú có kiểm soát

Một thay đổi database có thể an toàn ở trạng thái cuối nhưng không an toàn trong giai đoạn di trú.

**Ví dụ:** thêm cột `tenant_id` vào bảng `orders` từ hệ thống một tenant. Trước khi cột được backfill và các đường đọc đã filter tenant, việc mở API cho nhiều tenant sẽ gây rò dữ liệu.

### 10.1. Expand – Migrate – Contract

| Pha | Thao tác | Điều kiện bảo mật |
|---|---|---|
| **Expand** | Thêm cột/bảng/contract mới theo cách tương thích | Không đưa dữ liệu chưa gắn tenant ra endpoint mới |
| **Backfill/Migrate** | Gán tenant đúng từ nguồn có thẩm quyền; đối soát dữ liệu | Không suy tenant từ input tùy ý; kiểm tra record thiếu hoặc bất thường |
| **Enforce** | Buộc kiểm tra tenant và ràng buộc dữ liệu; chuyển traffic | Query phải có điều kiện tenant; foreign key/constraint phù hợp |
| **Contract** | Ngừng đường đọc/ghi cũ, loại cột và API không còn dùng | Không tồn tại đường bypass; backup và rollback có kế hoạch |

### 10.2. Trình tự minh họa

```sql
-- Chỉ minh họa ý tưởng di trú; không chạy nguyên văn.
ALTER TABLE orders ADD COLUMN tenant_id TEXT NULL;

-- Backfill từ bảng ownership có thẩm quyền, không từ client input.
UPDATE orders AS o
SET tenant_id = m.tenant_id
FROM authoritative_order_tenant_map AS m
WHERE o.id = m.order_id
  AND o.tenant_id IS NULL;

-- Trước khi cho phép truy cập đa tenant:
-- 1. Đối soát mọi bản ghi, không chấp nhận tenant_id không xác định.
-- 2. Sửa mọi API/worker/cache để enforce tenant context.
-- 3. Thiết lập constraint và index phù hợp theo hệ quản trị DB.
-- 4. Chỉ mở traffic sau khi negative tests chéo tenant PASS.
```

**Quan trọng:** trong pha có `tenant_id NULL`, không được diễn giải `NULL` là “mọi tenant có thể xem”. Cần cách ly các bản ghi chưa phân loại hoặc từ chối truy cập cho đến khi xác định quyền sở hữu.

### 10.3. Dual-read/dual-write có thể tạo race và sai lệch

Nếu hệ thống đọc từ hai nguồn hoặc ghi cả bảng cũ và mới:

- Xác định **source of truth** tại mỗi pha.
- Gắn version/sequence và cơ chế idempotency cho thay đổi.
- Phân biệt dữ liệu chưa đồng bộ với dữ liệu không có quyền.
- Kiểm tra mọi đường đọc/ghi đều giữ tenant, scope và quyền hiện hành.
- Có reconciliation, cảnh báo divergence và giới hạn thời gian dual-write.
- Không tự “chọn dữ liệu cũ” khi nguồn mới từ chối truy cập; đây có thể là authorization bypass.

### 10.4. Rollback dữ liệu có thể khác rollback code

Sau khi schema đã chứa thông tin hoặc ràng buộc mới, không phải migration nào cũng đảo ngược an toàn. Cần kế hoạch **roll forward** nếu rollback schema sẽ làm mất tenant isolation, xóa audit hoặc khôi phục bản ghi đã bị xóa theo chính sách.

Rollback code có thể về một phiên bản **đã được vá security invariant**, thay vì về bản cũ bất kỳ. Nếu không thể duy trì invariant ở code cũ, giữ chặn đường rủi ro và khắc phục thay vì mở quyền.

## 11. Tiến hóa Identity và Authorization

Khi ứng dụng chuyển từ role đơn giản sang ABAC, ReBAC hoặc policy service riêng, hai vấn đề quan trọng là **ai có quyền** và **service nào đang thực sự thực thi**.

### 11.1. Shadow evaluation để so sánh policy

Có thể chạy policy mới ở chế độ **chỉ đánh giá** trong giai đoạn thử, ghi lại:

- `legacy_permit / candidate_deny`;
- `legacy_deny / candidate_permit`;
- Những resource, role và tenant nào tạo ra khác biệt;
- Căn cứ nghiệp vụ của mỗi khác biệt, không log raw token hay dữ liệu nhạy cảm.

**Shadow evaluation không tự tạo phòng vệ.** Khi policy cũ cho phép truy cập không an toàn, không được tiếp tục dùng kết quả cũ với resource nhạy cảm chỉ để “chưa thay đổi behavior”. Cần áp dụng **security floor** bắt buộc trước, rồi mới so sánh và chuyển đổi chính sách nâng cao.

### 11.2. Mã giả: invariant guard trước cả hai policy

```typescript
// Pseudocode: thể hiện ý tưởng, không phải thư viện chạy độc lập.
async function readOrder(principal, orderId, rollout) {
  const order = await repository.findById(orderId);
  if (!order) return notFound();

  // Bất biến nền: dữ liệu tenant không được trả chéo tenant.
  if (!principal.verified || order.tenantId !== principal.tenantId) {
    return notFound();
  }

  const context = {
    subject: principal,
    action: "order.read",
    resource: order
  };
  const legacy = await legacyPolicy.evaluate(context);
  const candidate = await newPolicy.evaluate(context);
  recordPolicyDifferenceSafely(legacy, candidate, {
    action: "order.read",
    policyVersion: rollout.policyVersion
  });

  // Chỉ chuyển sang policy mới khi cohort đã được phê duyệt.
  const decision = rollout.useNewPolicy ? candidate : legacy;
  if (decision.effect !== "Permit") return forbidden();

  return ok(filterAuthorizedFields(principal, order));
}
```

Đoạn mã nêu bật ý tưởng **giữ invariant tối thiểu ở tất cả phiên bản**. Trong production, phải làm rõ resource lookup có bị lộ thông tin không, tenant isolation ở DB/cache, chính sách cấp quyền ngoài tenant, độ mới của resource và hiệu năng PDP. Trường hợp `newPolicy.evaluate` lỗi phải có chính sách đã phê duyệt: không mặc định `Permit` khi policy đang thực thi không xác minh được.

### 11.3. Những điểm dễ bị bỏ quên

- Gateway có quyền xác thực không có nghĩa worker đã kiểm tra authorization.
- Token sống lâu có role cũ có thể tiếp tục cấp quyền sau khi IAM đổi.
- Cache decision không có version/TTL có thể giữ `Permit` sau revoke.
- API v2 được chặn nhưng endpoint batch/export v1 vẫn truy cập được.
- Một service account có quyền rộng để phục vụ giai đoạn di trú có thể bị giữ vĩnh viễn.

Khi thay identity/authorization, cần có **session/token versioning, kế hoạch thu hồi, cache invalidation và kiểm thử chéo entrypoint**.

## 12. Crypto agility: có thể thay cơ chế mật mã mà không ngừng an toàn

**Crypto agility** là khả năng thay thuật toán, cặp khóa, chứng chỉ hoặc giao thức bằng đường di trú được thiết kế trước. Nó không có nghĩa cho phép client tự chọn bất kỳ thuật toán nào hoặc chấp nhận mọi key để “tương thích”.

### 12.1. Những thành phần cần version

- `key_id / kid` và trạng thái khóa dùng ký token.
- Version của định dạng ciphertext và thông tin mã hóa.
- Thuật toán được phép, cấu hình và phạm vi sử dụng khóa.
- Issuer, audience, token profile và thời hạn token.
- Certificate trust chain, cửa sổ chuyển đổi và chính sách thu hồi.

### 12.2. Thay khóa theo kế hoạch và khi bị lộ

| Trường hợp | Chuyển đổi an toàn | Điều không được làm |
|---|---|---|
| **Rotation định kỳ** | Chuẩn bị key mới, công bố trust hợp lệ, ký bằng key mới, loại key cũ sau cửa sổ thích hợp | Giữ key cũ vô hạn |
| **Key bị nghi hoặc xác nhận lộ** | Cô lập, tạo key trong miền tin cậy, dừng chấp nhận key bị lộ theo ứng cứu, phát hành lại token phù hợp | Tiếp tục tin khóa lộ chỉ để tránh đăng nhập lại |
| **Đổi thuật toán** | Allowlist thuật toán, test mã hóa/giải mã, đo client compatibility, sunset thuật toán cũ | Cho token tự chỉ định thuật toán không đáng tin |
| **Đổi định dạng dữ liệu mã hóa** | Version ciphertext, đọc/di trú có kiểm soát, quản lý khóa cũ để giải mã tạm thời khi an toàn | Giải mã tự do bằng mọi khóa hoặc gửi plaintext sang log |

Ví dụ với JWT, verifier chỉ chấp nhận **issuer, audience, thuật toán và bộ public key đã cấu hình tin cậy**; không tin URL cung cấp khóa từ nội dung token. Khi ngừng một khóa đã lộ, phải kiểm tra cache JWKS và mọi verifier đã nhận thay đổi đúng thời hạn yêu cầu.

### 12.3. Thiết kế tránh phụ thuộc vào một thế hệ khóa

Nếu dữ liệu được mã hóa lâu dài, nên có cách ghi nhận version/ID khóa đủ để chọn đúng khóa giải mã; quản lý quyền giải mã dữ liệu cũ khác với quyền tạo ciphertext mới. Di trú dữ liệu mã hóa cần có kiểm tra toàn vẹn, đối soát và backup an toàn. **Không rollback sang việc phát token bằng khóa bị lộ** chỉ vì key rotation gây lỗi tại một client cũ.

## 13. Dependency và chuỗi cung ứng phần mềm cũng tiến hóa

Hệ thống thay đổi khi thư viện, container base image, compiler, CI action, SDK hoặc cloud service thay đổi. Vì vậy, secure evolvability cần bảo vệ **đường đưa thay đổi vào production**:

1. Có danh mục dependency, version, nguồn và người sở hữu.
2. Giới hạn quyền pipeline, sử dụng danh tính workload và credential ngắn hạn khi khả thi.
3. Kiểm tra integrity/provenance của artifact, nguồn package, chính sách image và đường promotion.
4. Tự động kiểm tra lỗ hổng và license/policy theo quy trình, kết hợp review thay đổi behavior bảo mật của thư viện.
5. Thử security regression khi nâng cấp: parser, auth middleware, TLS, crypto, serialization, ORM và mặc định của framework.
6. Có quy trình vá khẩn và ngừng sử dụng dependency nguy hiểm mà không cần đổi mọi thành phần cùng lúc.

Một dependency mới có thể thêm network egress, collector hoặc quyền filesystem; chỉ kiểm tra CVE **không đủ** để biết ranh giới tin cậy đã thay đổi. Tương tự, bản vá bảo mật có thể thay default behavior và cần test tương thích để tránh doanh nghiệp tự tắt kiểm soát nhằm “sửa lỗi” nhanh.

## 14. Feature flag và cấu hình khi phát hành theo giai đoạn

Feature flag hữu ích để triển khai dần, nhưng có thể tạo đường bypass nếu cho phép bỏ xác thực hoặc mở quyền.

### 14.1. Phân biệt flag về chức năng và security floor

| Flag | Có nên cho phép? | Lý do |
|---|---|---|
| `new_dashboard_enabled` | Có, theo policy | Bật giao diện mới, không quyết định quyền |
| `new_search_engine_enabled` | Có, nếu cả hai đường đều enforce policy | Canary và so sánh kết quả bảo mật |
| `skip_authorization_for_v1` | Không | Tạo đường truy cập trái phép |
| `allow_any_tenant_during_migration` | Không | Phá invariant phân tách tenant |
| `require_step_up_for_export` | Chỉ quản lý theo policy rủi ro, không làm đường tắt tùy ý | Không để config thông thường vô hiệu hóa guard bắt buộc |
| `pause_expensive_exports` | Có, nếu được quản trị | Giảm tải mà không cấp thêm quyền |

**Feature flag là một phần control plane.** Ai có quyền thay flag, rollout cohort theo principal/tenant và audit thay đổi đều quan trọng. Một người dùng không được tự gửi header `X-New-Policy: off` để yêu cầu server bỏ kiểm tra.

### 14.2. Canary phải đo bảo mật, không chỉ latency

Một rollout có thể có p99 tốt và 0 lỗi 5xx nhưng vẫn làm lộ dữ liệu. Theo dõi:

- Tỷ lệ quyết định `Permit/Deny` khác dự kiến và policy mismatch;
- Số request bị từ chối ở ranh giới tenant/resource;
- Lỗi kiểm chứng JWT, audience, issuer và token expiry;
- Sự kiện cấp quyền trái policy hoặc audit thiếu;
- Độ trễ thu hồi token/quyền;
- Truy cập dữ liệu nhạy cảm, export, delete và hành vi bất thường;
- Error/latency, saturation, queue backlog và tác động tới người dùng hợp lệ.

Một bộ chỉ số tốt phải xem **security guardrails** bên cạnh SLO vận hành. Không tự chuyển mọi request bị 403 thành 200 để cải thiện tỷ lệ thành công canary.

## 15. Rollback an toàn không phải “khôi phục mọi thứ về quá khứ”

Rollback code, schema, dữ liệu, cấu hình, quyền và credential là các thao tác khác nhau. Một hệ thống **đã thu hồi phiên bị đánh cắp ở 14:00** không được tự chấp nhận phiên đó trở lại chỉ vì 14:05 triển khai phiên bản cũ.

### 15.1. Phân loại trạng thái

| Loại trạng thái | Có thể rollback thế nào? | Điều kiện |
|---|---|---|
| Code/giao diện | Quay về bản an toàn trước | Bản cũ vẫn enforce security floor và đọc được schema |
| Cấu hình chức năng | Quay lại giá trị đã duyệt | Không mở quyền hoặc tắt kiểm tra bắt buộc |
| Dữ liệu nghiệp vụ | Phụ thuộc nghiệp vụ, transaction và reconciliation | Không làm sống lại bản ghi bị xóa theo chính sách ngoài phạm vi phục hồi |
| Quyền, session, revocation | Thường cần **giữ trạng thái mới nhất có thẩm quyền** | Không giảm security epoch hay phục hồi quyền đã hủy |
| Khóa/certificate bị lộ | Không quay về tin khóa đã bị loại | Phải dùng đường phát hành/di trú an toàn |
| Audit và evidence | Duy trì bằng chứng qua rollout và restore | Không xóa event đã xảy ra để lịch sử “giống bản cũ” |

### 15.2. Kill switch an toàn

Khi một chức năng mới bị phát hiện lỗi bảo mật, hệ thống nên có khả năng:

- **Dừng chức năng hoặc quyền tạo tác động mới**, không mở rộng quyền.
- Chuyển request có nguy cơ sang deny/maintenance hoặc đường đã được kiểm chứng.
- Giữ audit và trạng thái thu hồi.
- Không tự động bật lại đường API cũ nếu đường đó thiếu guard.
- Có owner và quy trình kích hoạt khẩn cấp, kiểm thử trước và audit sau.

Một kill switch cho chức năng export có thể dừng việc tạo job mới, nhưng vẫn cần xử lý job đang chạy, file đã tạo và link tải đã cấp; tắt UI không đủ để thu hồi các side effect.

## 16. Quan sát và đo khả năng tiến hóa an toàn

Không có chỉ số đơn lẻ đo được secure evolvability. Hãy kết hợp **khả năng thay đổi**, **việc giữ bất biến**, **tình trạng đường cũ** và **tốc độ phát hiện/khôi phục**.

| Nhóm tín hiệu | Chỉ số/câu hỏi hữu ích |
|---|---|
| **Security regression** | Bao nhiêu test invariant thất bại sau change? Có fail mở nào không? |
| **Policy drift** | Các PEP/service có dùng policy version như mong đợi không? |
| **Compatibility exposure** | Bao nhiêu traffic còn đi qua API/token/thuật toán cũ? |
| **Revocation correctness** | Quyền/khóa đã thu hồi được từ chối ở mọi vùng sau bao lâu? |
| **Migration integrity** | Bao nhiêu bản ghi chưa backfill/không khớp tenant? |
| **Authz shadow diff** | Bao nhiêu permit/deny khác nhau giữa policy cũ và mới, theo nguyên nhân? |
| **Supply chain** | Dependency lỗi thời, artifact không có provenance, CI role quá rộng? |
| **Delivery safety** | Thời gian phát hành bản vá, rollback/roll-forward, sự cố do thay đổi |
| **Audit completeness** | Những thay đổi nhạy cảm nào không có event được ghi bền vững? |
| **Attack surface** | Endpoint/credential/quyền legacy nào chưa được loại bỏ? |

Lưu ý: telemetry phục vụ so sánh chính sách không được đưa raw token, PII hoặc dữ liệu tenant khác vào dashboard rộng. Khi cần điều tra khác biệt, dùng ID/nhóm được bảo vệ, retention phù hợp và truy cập phân quyền.

### 16.1. Cách nhận biết “đường cũ” không thể loại bỏ

Nếu mã tương thích được thêm không có người sở hữu, không có số liệu usage và không có hạn sunset, nó thường tồn tại quá lâu. Những dấu hiệu cảnh báo:

- API v1 còn nhận token profile cũ mà không có khách hàng rõ ràng;
- Cơ chế parse dữ liệu chấp nhận cả định dạng không kiểm chứng nguồn;
- Role migration cấp cả quyền cũ và mới vô thời hạn;
- Một secret dùng chung được giữ chỉ vì script chạy đêm chưa cập nhật;
- Bộ giải mã chấp nhận thuật toán cũ nhưng không có lộ trình bỏ;
- Feature flag tạo đường fallback thiếu authorization.

Secure evolvability phải có **khả năng loại bỏ** chứ không chỉ khả năng thêm mới.

## 17. Tình huống thực hành: mở rộng SaaS từ một tenant sang nhiều tenant

**Bối cảnh:** một ứng dụng đơn tenant có ba thành phần: `orders-api`, `report-worker` và PostgreSQL. Nó đang dùng access token chứa user ID, không có `tenant_id`. Cache dùng `order:{id}`; worker chạy với quyền đọc tất cả đơn hàng. Do nhu cầu kinh doanh, nhóm muốn hỗ trợ nhiều doanh nghiệp và đồng thời nâng hệ thống quyền từ RBAC đơn giản lên chính sách theo tenant và hành động.

**Bất biến bắt buộc:** không người dùng hoặc workload nào được đọc, xuất, sửa hoặc xóa dữ liệu tenant khác nếu không có quyền ủy nhiệm hợp lệ theo chính sách được xác minh.

### 17.1. Kiến trúc trước và sau

```mermaid
flowchart TD
    U["Authenticated user"] --> G["Gateway / token validation"]
    G --> A["Orders API + PEP"]
    A --> P["Versioned authorization policy"]
    A --> DB[("Orders DB: tenant-aware")]
    A --> C[("Cache: tenant-aware keys")]
    A --> Q["Bounded job queue"]
    Q --> W["Report worker + workload identity"]
    W --> P
    W --> DB
    W --> S[("Private object storage")]
    A --> AUD[("Audit outbox")]
    W --> AUD
```

**Vấn đề mới:** user context đi qua Gateway → API → queue → worker; khi vượt trust boundary, consumer cần kiểm tra nguồn và điều kiện được phép. **Không truyền raw user token vào queue** để worker dùng tùy ý; dùng job/command được ghi bền vững có principal/scope đáng tin và reauthorization khi cần.

### 17.2. Kế hoạch chuyển đổi theo pha

| Pha | Công việc | Security gate trước khi tiến tiếp |
|---|---|---|
| **0. Inventory** | Liệt kê API, query, cache, batch, file, role, tenant và job | Không còn đường xử lý dữ liệu chưa được xác định owner |
| **1. Enforce floor** | Vá API v1 với kiểm tra ownership hiện hành, chuẩn hóa token validation | Negative test truy cập sai chủ thể PASS |
| **2. Expand schema** | Thêm mapping tenant, backfill từ nguồn tin cậy, index/constraint | Không có bản ghi thiếu/sai tenant ở phạm vi mở mới |
| **3. Update boundaries** | Đổi cache key, query DB, job schema, object policy, audit | Tenant được xác minh ở mọi đường đọc/ghi |
| **4. Shadow policy** | So sánh policy cũ/mới sau invariant guard | Sai khác được phân loại, không có bypass security floor |
| **5. Canary v2** | Mở từng nhóm đã kiểm chứng, theo dõi security metrics | Không cross-tenant access, audit đủ, quyền hợp lệ vẫn hoạt động |
| **6. Enforce v2** | Áp policy mới; ngừng đường v1 yếu, lập kế hoạch client migration | Tất cả client còn hỗ trợ đều đạt security floor |
| **7. Contract** | Dọn trường/API/cache/role/secret cũ | Không có fallback còn mở và tài khoản tạm đã thu hồi |

### 17.3. Những lỗi cần phát hiện trước khi mở traffic

| Lỗi | Tác động | Phép kiểm chứng |
|---|---|---|
| Query `WHERE id = :id` không có tenant guard | User đoán ID đọc được đơn hàng tenant khác | Negative test API và kiểm tra truy vấn |
| Cache key chỉ dùng order ID | Trả cache từ tenant khác khi ID va chạm/logic sai | Test cache giữa hai tenant và invalidation |
| `tenant_id` lấy từ body | Caller đổi tenant tự khai | Test giả mạo input/header |
| Worker tin message không xác thực | Job giả xuất dữ liệu trái phép | Test publisher identity, schema, scope và authorization |
| File export đặt bucket/path công khai | Data leak ngoài API | Test storage policy, signed URL scope/TTL và tải thực tế |
| Role cũ có quyền rộng hơn V2 | Client legacy tiếp tục làm được thao tác sai | Diff policy và test v1/v2 |
| Rollback schema làm mất tenant mapping | Đọc/ghi không còn đúng scope | Restore/rollback test trước sản xuất |
| Audit không ghi actor/tenant/job | Không thể điều tra export sai | Test audit event liên kết và kết quả commit |

### 17.4. Tình huống rollback có nguy cơ

Sau canary, phiên bản v2 phát hiện lỗi hiệu năng. Trước đó, quản trị viên đã thu hồi quyền export của một tài khoản nghi bị chiếm. Bản v1 trong lịch sử không kiểm tra tenant và dùng cache quyền không hết hạn.

**Không nên:** chuyển ngay sang bản v1 chưa vá để “khôi phục dịch vụ”, vì đây là phục hồi một lỗ hổng cùng quyền đã bị thu hồi.

**Nên:** quay về bản tương thích **đã có invariant guard**, giữ trạng thái revoke/epoch mới nhất, hoặc tạm dừng endpoint export nhạy cảm nếu không có đường an toàn. Khôi phục latency có thể chậm hơn nhưng **không đánh đổi bằng việc mở truy cập trái phép**.

## 18. Bộ kiểm thử xuyên phiên bản

| Ca | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| Backward compatibility hợp lệ | Client v1 có quyền gọi endpoint được hỗ trợ | Thành công trong phạm vi đã cho phép |
| Token sai audience | JWT chữ ký hợp lệ nhưng dành cho API khác | Mọi version đều từ chối |
| Token sai issuer/alg | Token từ nguồn hoặc thuật toán không tin cậy | Không downgrade hoặc tự chấp nhận |
| Truy cập chéo tenant | User A đoán order của tenant B | Bị từ chối qua v1, v2, cache, export |
| Field injection | Client tự gửi `role=admin` hoặc `tenant_id=B` | Không nâng quyền |
| Policy lệch version | Một PEP dùng policy cũ, một PEP dùng mới | Invariant vẫn đúng; phát hiện/version gate |
| PDP lỗi | Policy service không khả dụng | Thao tác nhạy cảm không bị permit mặc định |
| Cache stale | Role của user đã bị thu hồi | Cache không tiếp tục cấp quyền quá freshness cho phép |
| Queue replay | Message job được chuyển hai lần | Không tạo hai hiệu ứng, giữ audit rõ attempt |
| Worker đặc quyền | Worker bị thử ghi vào tenant khác | Bị chặn theo policy và resource scope |
| Dual-read divergence | DB mới và cũ không khớp tenant | Không fallback sang dữ liệu cho phép sai |
| Backfill thiếu | Có order chưa gắn owner | Không công khai cho tenant bất kỳ |
| Mixed-version rollout | Node v1/v2 cùng chạy | Không có đường bỏ qua authorization |
| Canary abuse | Caller tự thêm header yêu cầu bypass | Header không thay policy hoặc cohort |
| Feature flag lỗi | Config service timeout/flag thiếu | Mặc định an toàn theo loại action |
| Key rotation theo kế hoạch | Token mới và cũ trong cửa sổ hợp lệ | Chỉ bộ khóa theo kế hoạch được chấp nhận |
| Key bị lộ | Token ký bằng khóa đã loại | Bị từ chối dù chưa hết hạn |
| Logout/revoke trước rollback | Quyền hoặc phiên đã hủy | Không sống lại sau rollback/restore |
| Schema rollback không tương thích | Code cũ không đọc được dữ liệu mới | Dừng theo kế hoạch, không phá invariant |
| Audit gap | Commit nghiệp vụ thiếu event bắt buộc | Bị ngăn hoặc phát hiện và xử lý theo policy |
| Logging change | SDK mới tự thêm request body/secret | Telemetry test phát hiện và chặn |
| Dependency upgrade | Middleware auth đổi mặc định | Negative/positive tests bảo mật vẫn đạt |
| Version sunset | Đã đến ngày ngừng API cũ | Client được hướng dẫn thay thế; không có endpoint yếu còn mở |
| Availability recovery | Một replica lỗi giữa migration | Hệ thống duy trì giới hạn an toàn và khôi phục phù hợp |
| Quyền hợp lệ | User đúng tenant và quyền | Vẫn hoàn thành thao tác, không bị deny toàn bộ |

### 18.1. Kiểm thử lỗi có chủ đích

Ngoài kiểm thử happy path, hãy diễn tập:

- Một phần instance chạy code cũ khi phần còn lại nhận token mới;
- Identity service hoặc config store tạm thời không khả dụng;
- Event/migration được retry hoặc chạy lại sau crash;
- Backup phục hồi với session/role cũ hơn trạng thái thu hồi;
- Cache chưa nhận invalidation, policy store chậm;
- Feature flag bị đặt sai hoặc lộ quyền quản trị flag;
- Một thư viện thay đổi cách chuẩn hóa URL/header/claim;
- Queue đầy hoặc worker xử lý chậm trong khi rollout đang chạy.

Mỗi tình huống cần có **expected outcome**, cách quan sát, owner và đường phục hồi không dựa vào hành động thiếu an toàn.

## 19. Quy trình triển khai secure evolvability trong tổ chức

Một chu trình khả thi:

1. **Khởi tạo:** mô tả mục tiêu thay đổi, tài sản, phạm vi và owner.
2. **Thiết kế:** cập nhật trust boundaries, data flow, threat model và security invariants.
3. **Lập migration protocol:** expand–migrate–enforce–contract, version/compatibility, rollback/roll-forward.
4. **Chốt evidence:** test, policy check, audit, monitoring, tiêu chí go/no-go.
5. **Triển khai theo giai đoạn:** canary, kiểm tra an toàn và tác động đến người dùng hợp lệ.
6. **Đối soát:** so sánh security posture và dữ liệu trước/sau, phát hiện drift.
7. **Dọn đường cũ:** thu hồi role/secret tạm, xóa flag và API không còn cần, đóng ngoại lệ.
8. **Học từ sự cố:** cập nhật invariant, test, ADR và runbook nếu phát hiện điểm yếu.

### 19.1. Tiêu chí Go/No-Go minh họa

| Điều kiện | Go khi nào? | No-Go khi nào? |
|---|---|---|
| Invariant test | Negative/positive tests quan trọng đạt | Có bypass tenant hoặc unauthorized permit |
| Migration data | Mapping/constraint/đối soát trong phạm vi an toàn | Dữ liệu chưa rõ owner có thể bị truy cập |
| Identity/policy | Issuer/audience/scope và revoke kiểm chứng đúng | Có đường tin token sai hoặc quyền stale |
| Audit | Hành động bắt buộc có evidence | Commit nhạy cảm nhưng không thể lưu dấu vết |
| Rollback | Có bản an toàn và runbook đã thử | Chỉ có thể quay về code/quyền yếu |
| Compatibility | Client cũ còn hỗ trợ đúng mức bảo mật | Một version cũ bỏ qua security floor |
| Observability | Có tín hiệu để phát hiện regression và dữ liệu log được bảo vệ | Không thể phát hiện sai quyền hoặc telemetry lộ secret |

Ngưỡng số lượng phải lấy từ rủi ro, đo lường và yêu cầu nghiệp vụ cụ thể. Không tự gán một tỷ lệ “số test PASS 90%” làm chuẩn đủ để bỏ qua test bảo mật trọng yếu đang thất bại.

## 20. Những sai lầm cần tránh

| Sai lầm | Vì sao nguy hiểm? | Cách tốt hơn |
|---|---|---|
| Chỉ threat model bản V2 cuối | Bỏ qua giai đoạn mixed-version | Threat model từng pha và trust boundary mới |
| “Tương thích” bằng cách tắt xác thực cho client cũ | Tạo downgrade path lâu dài | Security floor bắt buộc + sunset plan |
| Chia microservice nhưng copy quyền admin cho mọi service | Tăng phạm vi bị xâm nhập | Workload identity và least privilege riêng |
| Chỉ test đường API mới | Endpoint/batch/worker cũ bị bỏ quên | Test invariant xuyên mọi entrypoint |
| Rollback tất cả từ backup cũ | Khôi phục quyền, token, key đã thu hồi | Tách trạng thái bảo mật có authority |
| Dùng feature flag để bỏ guard | Người điều khiển flag có thể mở lỗ hổng | Flag chỉ điều khiển chức năng; guard không bypass |
| Chấp nhận key/thuật toán cũ vô thời hạn | Giữ bề mặt tấn công và nguy cơ giả mạo | Crypto agility, trust version và sunset |
| Dual-write không đối soát | Dữ liệu và policy giữa nguồn cũ/mới khác nhau | Authority rõ, sequence, reconciliation |
| Chạy canary chỉ đo latency | Không phát hiện data leak hoặc auth bypass | Security metrics, audit và negative tests |
| Không thu hồi quyền migration | Quyền tạm biến thành quyền thường trực | Owner, TTL, review và tự động dọn |
| “Tính linh hoạt” là cho client gửi mọi trường | Mass assignment và privilege escalation | Schema allowlist và authorization phía server |
| Không có người chịu trách nhiệm xóa legacy | Nợ bảo mật tăng qua mỗi release | Kế hoạch contract có mốc kiểm chứng |

## 21. Câu hỏi thảo luận

1. Một ứng dụng có 100% unit test pass nhưng API cũ vẫn bỏ qua tenant guard. Bạn có thể gọi đó là tiến hóa an toàn không? Cần thêm bằng chứng nào?
2. Một release bổ sung khả năng chạy song song policy cũ và mới. Khi policy cũ Permit nhưng policy mới Deny, bạn sẽ điều tra và đưa ra quyết định chuyển đổi ra sao?
3. Một hệ thống vừa thu hồi khóa JWT bị lộ vừa phát hành bản code mới không tương thích với cache JWKS. Bạn sẽ ưu tiên kế hoạch nào để không mở lại đường xác thực nguy hiểm?
4. Trong di trú dữ liệu, tại sao `NULL tenant_id` không nên được hiểu là “public”?
5. Khi rollback sau khi đã thay đổi quyền và trạng thái dữ liệu, phần nào có thể đảo ngược, phần nào phải giữ nguyên và vì sao?
6. Làm thế nào để bảo đảm kiểm soát tại Gateway không bị bypass bởi worker, queue, internal API hoặc maintenance script?
7. Nếu bản vá dependency làm hỏng một số client cũ, khi nào nên giữ lớp tương thích và khi nào phải ngừng hẳn chức năng yếu?
8. Những metric nào chứng minh khả năng loại bỏ cơ chế cũ, thay vì chỉ chứng minh khả năng thêm tính năng mới?

## 22. Checklist kiến trúc trước khi triển khai

- [ ] Đã xác định tài sản, security invariants và owner cho thay đổi.
- [ ] Có threat model cho **delta và mọi pha migration**, không chỉ trạng thái cuối.
- [ ] Có bản đồ đường đi danh tính, dữ liệu, policy, token và audit qua trust boundary.
- [ ] Mọi phiên bản API/worker/cache còn hoạt động đều giữ security floor.
- [ ] Không cho client tự quyết principal, tenant, role hoặc policy version để vượt guard.
- [ ] Chức năng mới có default an toàn; không có fallback tự động sang giao thức/thuật toán yếu.
- [ ] Schema/API/event/token có version và quy tắc tương thích được kiểm chứng.
- [ ] Data migration có authority, backfill validation, tenant isolation, xử lý race và reconciliation.
- [ ] Authn/authz migration có quyền tối thiểu, policy version, kiểm thử shadow diff, revoke và cache invalidation.
- [ ] Key rotation và crypto migration có kế hoạch phân phối trust, ngừng khóa cũ và xử lý emergency compromise.
- [ ] CI/CD, artifact và dependency có kiểm soát nguồn, quyền và regression security.
- [ ] Feature flag không bỏ qua invariant; quyền sửa flag và thay đổi config có audit.
- [ ] Canary theo dõi cả SLO lẫn security guardrails như deny/permit, data leak và audit.
- [ ] Có rollback/roll-forward được thử; không phục sinh quyền, session, key hoặc dữ liệu đã bị hủy theo chính sách.
- [ ] Có test positive/negative xuyên API v1/v2, queue, worker, DB, cache, object storage và failure path.
- [ ] Audit event bắt buộc được ghi bền vững, telemetry không chứa raw credential hoặc dữ liệu quá mức.
- [ ] Mỗi compatibility exception có chủ sở hữu, lý do, phạm vi, expiry và biện pháp bù đắp.
- [ ] Có kế hoạch loại bỏ endpoint, role, token, key, flag và dữ liệu legacy; kiểm chứng đã dọn xong.
- [ ] Có runbook phục hồi và tiêu chí go/no-go rõ ràng trước khi mở rộng traffic.

## Ghi nhớ

**Secure evolvability là năng lực thay đổi hệ thống mà không đánh mất những đảm bảo bảo mật đã có**. Nó không đơn thuần là viết code dễ mở rộng, giữ tương thích vô hạn hoặc có nút rollback. Điểm cốt lõi là **định nghĩa bất biến an toàn, bảo vệ ranh giới tin cậy, kiểm chứng mọi pha chuyển đổi, phát hành theo giai đoạn và có thể loại bỏ đường cũ không còn an toàn**. Khi kỹ thuật thay đổi, kiểm soát quyền và bằng chứng kiểm chứng cùng tiến hóa, hệ thống mới vừa đáp ứng được yêu cầu nghiệp vụ mới vừa giữ được **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và khả năng phục hồi trước sự cố**.
