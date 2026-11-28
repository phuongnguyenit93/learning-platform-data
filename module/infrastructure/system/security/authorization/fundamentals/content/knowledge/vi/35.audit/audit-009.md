# Audit review: Rà soát bằng chứng phân quyền

## Mục tiêu bài học

Sau bài này, người học có thể:

1. Giải thích **audit review** trong hệ thống phân quyền khác gì với thu thập audit log, giám sát cảnh báo và kiểm tra quyền của một người dùng.
2. Xác định bằng chứng cần thu thập để đánh giá quyền đã cấp, thay đổi chính sách và các quyết định cho phép hoặc từ chối truy cập.
3. Thực hiện quy trình rà soát từ xác định phạm vi, đối soát quyền, điều tra bất thường đến khắc phục và xác nhận lại.
4. Nhận diện các vấn đề như quyền dư thừa, quyền hết nhu cầu, truy cập xuyên tenant trái phép, thiếu kiểm tra quyền trên server và thiếu dấu vết kiểm toán.
5. Lập kết luận có người chịu trách nhiệm, có bằng chứng và có thể kiểm tra lại.

## 1. Audit review là gì?

Trong module **Security Authorization Fundamentals**, authorization là bước quyết định một **chủ thể** (subject) có được thực hiện một **hành động** (action) trên một **tài nguyên** (resource) trong **ngữ cảnh** (context) cụ thể hay không. Authentication chỉ xác định danh tính; tài khoản đăng nhập thành công vẫn có thể bị từ chối đọc dữ liệu của tenant khác.

**Audit review** là hoạt động rà soát có chủ đích các **quyền đang tồn tại**, **thay đổi quyền/chính sách** và **bằng chứng truy cập thực tế** để trả lời ba câu hỏi:

- **Quyền có phù hợp không?** Ai đang có quyền gì, do đâu, với phạm vi tài nguyên và tenant nào, còn lý do kinh doanh hợp lệ hay không?
- **Quyết định truy cập có đúng không?** Khi yêu cầu xảy ra, cơ chế thực thi trên server đã áp dụng đúng chính sách đang có hiệu lực hay chưa?
- **Có thể giải trình và sửa sai không?** Ai phê duyệt, dữ liệu nào chứng minh, sai lệch được xử lý ra sao và ai xác nhận việc xử lý?

Thu thập log là điều kiện đầu vào, chưa phải kết quả rà soát. Một dòng log ghi `ALLOW` chỉ cho biết hệ thống đã ra quyết định cho phép; **không tự chứng minh quyết định đó đúng**. Reviewer cần đối chiếu với chính sách, chủ sở hữu dữ liệu, quyền được duyệt và điều kiện tại thời điểm xảy ra truy cập.

| Hoạt động | Câu hỏi chính | Kết quả |
|---|---|---|
Audit logging | Hệ thống đã ghi nhận sự kiện gì? | Bản ghi có thời gian, chủ thể, hành động, đối tượng, quyết định, dấu liên kết |
Monitoring/alerting | Có dấu hiệu bất thường nào cần xử lý ngay? | Cảnh báo, sự cố, tín hiệu vận hành |
Access review/recertification | Quyền đã cấp cho người dùng hoặc service còn cần thiết? | Giữ, thu hồi, giới hạn hoặc phê duyệt lại quyền |
**Authorization audit review** | Quyền, chính sách và việc thực thi có nhất quán, hợp lệ và kiểm chứng được? | Phát hiện, bằng chứng, hành động khắc phục, xác minh và phê duyệt kết quả |

Audit review có thể thực hiện **định kỳ** (ví dụ hằng quý cho các quyền thông thường), **theo mức độ rủi ro** (thường xuyên hơn với quyền quản trị/xuất dữ liệu) hoặc **khi có sự kiện kích hoạt** (thay đổi vai trò, nghỉ việc, thay đổi policy, phát hiện truy cập lạ, sự cố). Chu kỳ cụ thể phải do tổ chức lựa chọn và ghi nhận, không có một chu kỳ chung phù hợp mọi hệ thống.

## 2. Phạm vi kiểm tra trong một hệ thống phân quyền

Reviewer phải nhìn vào cả **trạng thái quyền** lẫn **quyết định truy cập theo thời gian**.

| Đối tượng rà soát | Điều cần đối chiếu | Rủi ro thường gặp |
|---|---|---|
Danh tính người dùng, service account, API client | Trạng thái hoạt động, chủ sở hữu, tenant, vòng đời | Tài khoản nghỉ việc vẫn có quyền; service account không có owner |
Role và nhóm (RBAC) | Membership, role được gán, quyền suy ra từ role, cấp quyền trực tiếp | Role quá rộng, tích lũy quyền khi đổi nhóm, quyền vượt nhu cầu |
Thuộc tính và điều kiện (ABAC) | Tenant, bộ phận, trạng thái tài nguyên, thời gian, thiết bị, môi trường | Thuộc tính cũ/sai, điều kiện bị bỏ qua hoặc bị tin theo dữ liệu client |
Quyền cấp trên đối tượng | Owner, sharing, ACL, thời hạn chia sẻ | Người không liên quan vẫn đọc/sửa được tài nguyên cụ thể |
Ranh giới tenant | `actorTenant`, `resourceTenant`, ngoại lệ đã duyệt | IDOR/BOLA, truy cập dữ liệu của khách hàng khác |
Chính sách và điểm thực thi | Policy version, nơi kiểm tra trên server, default deny | Endpoint, job, export hoặc đường truy cập nội bộ bỏ qua authorization |
Quyền nhạy cảm | Quản trị, impersonation, đổi role, xuất hàng loạt, break-glass | Đặc quyền kéo dài hoặc không có phê duyệt và truy vết |
Nhật ký và bằng chứng | Độ đầy đủ, tính toàn vẹn, khả năng liên kết theo request | Không tái dựng được ai đã truy cập gì và tại sao |

Với RBAC, không chỉ kiểm tra tên role mà phải **mở rộng role thành tập hành động thực tế**. Với ABAC, phải đánh giá giá trị thuộc tính và quy tắc ở **thời điểm yêu cầu**, vì trạng thái hôm nay có thể khác quá khứ. Với quyền trên đối tượng và multi-tenant, kiểm tra quyền trên một endpoint tổng quát là chưa đủ: cùng hành động `read` nhưng tài nguyên A và B có thể cho kết quả khác nhau.

Đặc biệt cần bao phủ các tuyến dễ bị bỏ sót: REST/GraphQL, job nền, message consumer, batch export, truy vấn trực tiếp từ service, API nội bộ và thao tác quản trị. Giao diện ẩn nút không thay thế kiểm tra quyền tại server.

## 3. Bằng chứng cần thiết

Trước khi kết luận, xác định **nguồn dữ liệu**, **mốc thời gian**, **phiên bản chính sách** và **người chịu trách nhiệm**. Một cuộc review có thể dùng:

| Nguồn | Bằng chứng tối thiểu | Dùng để xác minh |
|---|---|---|
Hệ thống danh tính/HR hoặc quản lý service account | ID ổn định, trạng thái, owner, tenant, ngày ngừng hoạt động | Chủ thể có còn hợp lệ không |
Kho quyền hiện hành và lịch sử thay đổi | Role, direct grant, ACL, scope, thời hạn, người cấp, thời điểm cấp/thu hồi | Quyền nào có hiệu lực tại thời điểm cần kiểm |
Policy repository hoặc policy registry | Policy ID, version, thay đổi, review/approval | Quy tắc chính xác nào đã áp dụng |
Authorization decision log | Chủ thể, hành động, resource, tenant, kết quả ALLOW/DENY, reason, request/correlation ID | Quyết định đã được tính toán thế nào |
Log thực thi tại server/API gateway | Endpoint/job, kết quả thực thi, trạng thái phản hồi, request ID | Quyết định có được thực thi hay bị bỏ qua |
Phiếu yêu cầu/phê duyệt ngoại lệ | Người yêu cầu, người duyệt, lý do, giới hạn phạm vi, thời hạn | Quyền nhạy cảm hoặc xuyên tenant có căn cứ hay không |
Test, cấu hình triển khai, kiểm kê endpoint | Kiểm thử từ chối, kiểm thử xuyên tenant, kết quả kiểm tra điểm thực thi | Phát hiện đường đi chưa được bảo vệ |

Một event phục vụ audit thường cần: `occurred_at` (UTC), `request_id`, `actor_id`, `actor_tenant_id`, `action`, `resource_type`, `resource_id` hoặc mã định danh được bảo vệ, `resource_tenant_id`, `decision`, `reason_code`, `policy_id`, `policy_version`, `enforcement_result` và nguồn phát sinh. Nếu quyết định phụ thuộc thuộc tính biến động, cần lưu tham chiếu tới snapshot/phiên bản thuộc tính đủ để tái dựng bối cảnh.

Ví dụ một bản ghi **giả lập, đã lược bỏ dữ liệu nhạy cảm**:

```json
{
  "occurred_at": "2026-11-20T08:12:31Z",
  "request_id": "req-7b19",
  "actor_id": "user-042",
  "actor_tenant_id": "tenant-a",
  "action": "invoice.export",
  "resource_type": "invoice",
  "resource_id": "inv-518",
  "resource_tenant_id": "tenant-b",
  "decision": "ALLOW",
  "enforcement_result": "PERMITTED",
  "reason_code": "role.finance_export",
  "policy_id": "invoice-access",
  "policy_version": "v12",
  "source": "billing-api"
}
```

Đây là **dấu hiệu cần điều tra**, không phải kết luận chắc chắn có lỗ hổng: reviewer phải kiểm tra xem `user-042` có quyền hỗ trợ xuyên tenant được phê duyệt, có thời hạn và đúng phạm vi hay không. Nếu thiếu phê duyệt hoặc policy không cho phép, đó là quyền vượt ranh giới tenant cần xử lý.

**Chất lượng bằng chứng:** đồng bộ thời gian, dùng ID ổn định, ghi nhận cả `ALLOW` lẫn `DENY`, liên kết log quyết định với log thực thi và ghi lại thời gian mất log. Bảo vệ log khỏi sửa/xóa trái phép bằng phân quyền, lưu trữ bền vững và cơ chế phát hiện thay đổi theo mức rủi ro. Không ghi access token, mật khẩu, session secret, payload chứa dữ liệu cá nhân hoặc toàn bộ nội dung tài liệu vào audit log. Chỉ người có nhiệm vụ được truy cập bằng chứng; thời gian lưu và xóa phải theo chính sách áp dụng.

Nếu luồng audit bắt buộc phải có bằng chứng cho hành động đặc quyền, thiết kế cần xác định rõ hành vi khi hệ thống lưu log gặp sự cố (ví dụ hàng đợi bền vững hoặc từ chối hành động theo chính sách rủi ro). Không được mặc định im lặng bỏ qua việc mất log rồi xem bằng chứng là đầy đủ.

## 4. Quy trình audit review có thể lặp lại

```mermaid
flowchart TD
    A["Xác định phạm vi và tiêu chí"] --> B["Thu thập snapshot và log"]
    B --> C["Đối soát quyền, policy, phê duyệt"]
    C --> D["Điều tra sai lệch và kiểm tra thực thi"]
    D --> E["Ghi nhận phát hiện, ưu tiên xử lý"]
    E --> F["Thu hồi/sửa policy/sửa code"]
    F --> G["Kiểm thử lại và xác nhận bằng chứng"]
    G --> H["Ký duyệt, lưu hồ sơ, lên lịch review tiếp"]
    D -->|Thiếu dữ liệu| B
```

### Bước 1 — Đặt câu hỏi, chọn phạm vi và tiêu chí

Ghi rõ hệ thống/tenant/endpoint, khoảng thời gian, nhóm quyền, nguồn dữ liệu và người review. Định nghĩa trước **quyền hợp lệ** theo nguyên tắc least privilege: vai trò công việc nào cần hành động nào, tài nguyên nào, điều kiện nào và trong bao lâu. Danh mục quyền nhạy cảm cần ưu tiên gồm cấp quyền, thay đổi chính sách, impersonation, đọc dữ liệu nhạy cảm và xuất dữ liệu hàng loạt.

Ví dụ phạm vi: “Review toàn bộ quyền `invoice.export` trong tháng 11, bao gồm cấp quyền trực tiếp, role Finance, service account, exception hỗ trợ khách hàng và mọi lần `ALLOW`.”

### Bước 2 — Chụp trạng thái và xác minh độ đầy đủ

Xuất danh sách principal, role/ACL/grant, tenant, policy version, sự kiện cấp/thu hồi quyền, log quyết định và log thực thi trong cùng khoảng thời gian. Kiểm tra độ phủ của nguồn dữ liệu, trùng lặp/mất sự kiện, chênh thời gian và phân quyền đọc log. **Trạng thái quyền hiện tại không đủ để suy ra quyền ở thời điểm quá khứ**; cần lịch sử thay đổi hoặc snapshot có dấu thời gian.

Nếu thiếu log hoặc không có lịch sử thay đổi, đánh dấu **giới hạn bằng chứng** và chủ động bổ sung nguồn xác minh; không đánh giá “đạt” chỉ vì chưa thấy bất thường.

### Bước 3 — Đối soát entitlement với nhu cầu và phê duyệt

Với từng principal, xác định quyền hiệu lực = quyền từ các role/nhóm + quyền trực tiếp + ACL/quan hệ + điều kiện ABAC + các ngoại lệ được phép. Đối chiếu với owner, nhiệm vụ, tenant, phê duyệt và thời hạn; xem quyền có bị kế thừa ngoài dự kiến không. Đặc biệt tìm:

- Principal đã nghỉ việc, bị vô hiệu hóa, không còn owner nhưng quyền vẫn tồn tại.
- Quyền trực tiếp hoặc role quá rộng, quyền quản trị cố định thay vì quyền tạm thời có giới hạn.
- Exception hết hạn nhưng vẫn cho phép truy cập.
- Service account dùng chung, có quyền truy cập nhiều tenant mà không có ranh giới rõ ràng.
- Người có thể tự cấp, tự phê duyệt và tự sử dụng cùng một quyền nhạy cảm (thiếu phân tách trách nhiệm).

Không mặc định quyền không được sử dụng trong một khoảng thời gian là vô ích; phải xác nhận với chủ sở hữu nghiệp vụ, đặc biệt đối với quyền dùng khi khẩn cấp.

### Bước 4 — Kiểm tra các quyết định và điểm thực thi

Lấy mẫu theo rủi ro: mọi thay đổi quyền nhạy cảm, mọi truy cập xuyên tenant, các đợt export lớn, biến động đột ngột; sau đó lấy mẫu đại diện phần lưu lượng thường. Với mỗi sự kiện, tái dựng `subject + action + resource + context + policy_version`, tính kết quả **đáng lẽ phải có** và so với quyết định/việc thực thi thực tế.

Thử cả **đường được phép** và **đường bị từ chối**: user của tenant A không được đọc invoice riêng tenant B, user chỉ có `invoice.read` không được `invoice.export`, tài khoản bị thu hồi quyền phải bị chặn ngay theo cơ chế hiệu lực của hệ thống. Kiểm tra trên endpoint, job và luồng export thực tế; không dựa vào ảnh giao diện.

Ví dụ truy vấn phát hiện **ứng viên** truy cập xuyên tenant (PostgreSQL; bảng và cột chỉ minh họa):

```sql
SELECT a.occurred_at, a.request_id, a.actor_id,
       a.actor_tenant_id, a.resource_tenant_id,
       a.resource_id, a.action, a.policy_version
FROM authorization_audit AS a
WHERE a.decision = 'ALLOW'
  AND a.enforcement_result = 'PERMITTED'
  AND a.actor_tenant_id IS DISTINCT FROM a.resource_tenant_id
  AND NOT EXISTS (
    SELECT 1
    FROM approved_cross_tenant_access AS x
    WHERE x.actor_id = a.actor_id
      AND x.resource_tenant_id = a.resource_tenant_id
      AND x.action = a.action
      AND x.valid_from <= a.occurred_at
      AND a.occurred_at < x.valid_until
      AND (x.resource_id IS NULL OR x.resource_id = a.resource_id)
  );
```

Truy vấn giả định bảng ngoại lệ chứa phê duyệt có hiệu lực và đã được xác minh về scope, owner, trạng thái. Trường hợp service toàn cục, công việc được ủy quyền, tài nguyên chia sẻ hoặc actor chưa được gán tenant cần được mô hình hóa và rà soát riêng. **Một bản ghi nằm trong kết quả là tín hiệu điều tra, chưa tự động là vi phạm**. Ngược lại, sự kiện không xuất hiện trong truy vấn cũng không chứng minh hệ thống an toàn: endpoint có thể không ghi log hoặc không gọi bộ kiểm tra phân quyền.

### Bước 5 — Ghi phát hiện và ưu tiên

Mỗi phát hiện cần tối thiểu: mã phát hiện, hành vi/điều kiện gây ra, phạm vi ảnh hưởng, thời gian, bằng chứng với ID truy vết, chính sách kỳ vọng, quyết định thực tế, mức độ nghiêm trọng và lý do, owner khắc phục, hạn xử lý, trạng thái. Mức ưu tiên dựa trên **khả năng khai thác, tính nhạy cảm, phạm vi tài nguyên, số tenant và tác động**, không chỉ số lượng log.

Ví dụ: truy cập thành công vào dữ liệu tenant khác thường cần ưu tiên cao vì phá vỡ ranh giới dữ liệu. Một quyền cấp dư nhưng chưa phát sinh truy cập vẫn là sai lệch phải xử lý; việc “chưa từng dùng” không xóa rủi ro. Khi có dấu hiệu sự cố đang diễn ra, chuyển ngay sang quy trình ứng phó sự cố thay vì chờ kết thúc đợt review.

### Bước 6 — Khắc phục, xác minh và ký duyệt

Tùy nguyên nhân, thu hồi grant, giảm scope role, kết thúc session/token nếu cần, sửa thuộc tính sai, sửa policy hoặc đặt kiểm tra tại endpoint/job còn bỏ sót. Mọi thay đổi cần có người thực hiện và thời điểm áp dụng; tránh sửa dữ liệu lịch sử để làm “đẹp” kết quả.

Reviewer xác minh bằng **trạng thái quyền sau sửa**, **negative test**, **log mới** và **sự phù hợp với policy**. Owner nghiệp vụ phê duyệt quyền còn cần thiết; bộ phận an toàn hoặc người kiểm tra độc lập xác nhận xử lý phát hiện mức cao. Người sở hữu quyền nhạy cảm không tự phê duyệt quyền của chính mình. Cuối cùng ghi ngày review tiếp theo và lưu hồ sơ trong kho có phân quyền.

## 5. Tình huống thực hành: quyền xuất hóa đơn trong SaaS đa tenant

Một hệ thống hóa đơn có `tenant-a` và `tenant-b`. Role `viewer` chỉ được `invoice.read` trong tenant của mình; `finance` được `invoice.export` trong tenant; nhân viên hỗ trợ chỉ được truy cập tenant khách hàng khi có phê duyệt tạm thời đúng phạm vi.

| Bằng chứng | Quan sát | Kỳ vọng | Hành động review |
|---|---|---|---|
E1: `user-011`, role `viewer`, tenant A, `invoice.read` invoice A → ALLOW | Đúng tenant, đúng action | ALLOW | Giữ làm mẫu đường hợp lệ |
| E2: `user-011`, role `viewer`, tenant A, `invoice.export` invoice A → ALLOW | Role chỉ có quyền đọc | DENY | Tìm direct grant, sai mapping role hoặc endpoint bỏ kiểm tra; thu hồi/sửa và test lại |
| E3: `user-042`, tenant A, `invoice.export` invoice B → ALLOW, không tìm thấy ngoại lệ hợp lệ | Vượt tenant | DENY | Ưu tiên điều tra; hạn chế truy cập, kiểm tra policy và phạm vi dữ liệu bị ảnh hưởng |
| E4: `svc-report`, quyền `invoice.export`, không có owner, không dùng 120 ngày | Quyền còn tồn tại nhưng thiếu người chịu trách nhiệm | Chỉ giữ khi có nhu cầu được xác nhận | Tìm owner, kiểm tra lịch chạy, giảm scope hoặc thu hồi theo quy trình |
| E5: `user-057` bị thu hồi role, nhưng request sau thời điểm thu hồi vẫn ALLOW | Có thể do cache/token còn hiệu lực | Theo thời điểm hiệu lực thu hồi đã định nghĩa | So thời gian và cơ chế propagation, sửa nếu vượt giới hạn cho phép |

Đối với E2, reviewer nên lấy `request_id`, tìm log quyết định và log API, tra role/grant tại **đúng thời điểm**. Nếu PDP đã trả `DENY` nhưng API vẫn phản hồi dữ liệu, lỗi nằm ở **điểm thực thi (PEP)**. Nếu PDP trả `ALLOW` trái với role được duyệt, cần kiểm tra quyền hiệu lực, dữ liệu thuộc tính và chính sách. Hai nguyên nhân này dẫn tới hai cách sửa khác nhau.

Mẫu hồ sơ phát hiện:

```text
Finding: AUTH-REV-017
Phạm vi: billing-api / tenant-b / invoice.export
Thời điểm: 2026-11-20T08:12:31Z
Evidence: req-7b19, grant snapshot 2026-11-20, policy invoice-access v12
Kỳ vọng: DENY nếu không có ngoại lệ xuyên tenant hợp lệ
Thực tế: ALLOW + PERMITTED; chưa tìm thấy phê duyệt
Phân loại: cần điều tra khẩn; đánh giá tác động trước khi chốt mức độ
Owner: nhóm Billing + nhóm IAM
Khắc phục: khóa đường truy cập sai; sửa policy/PEP hoặc grant theo nguyên nhân
Xác minh: request xuyên tenant bị DENY; request hợp lệ cùng tenant vẫn ALLOW
Kết luận: chỉ đóng sau khi có bằng chứng, reviewer độc lập xác nhận
```

## 6. Câu hỏi kiểm tra và chỉ số hiệu quả

Để cuộc review có thể được kiểm toán lại, tối thiểu phải trả lời được:

1. **Ai** review, **review cái gì**, trong **khoảng thời gian nào**, dựa trên phiên bản policy nào?
2. Quyền có được phê duyệt, đúng scope tenant/object, đúng thời hạn và đúng nhu cầu?
3. Có đường truy cập nào thiếu enforcement, có `ALLOW` sai hoặc `DENY` đáng nghi cần điều tra?
4. Bằng chứng có đủ để kiểm tra các kết luận không? Khoảng mất log nào chưa thể đánh giá?
5. Phát hiện đã giao cho ai, xử lý lúc nào và kiểm thử sau sửa cho kết quả gì?
6. Ai ký duyệt kết luận, các ngoại lệ còn mở và lần review tiếp theo là khi nào?

Một số chỉ số có ích để theo dõi theo kỳ: tỷ lệ quyền nhạy cảm được review đúng hạn; số grant mồ côi/hết hạn; tỷ lệ phát hiện được khắc phục và xác minh; thời gian đóng phát hiện theo mức rủi ro; tỷ lệ endpoint/job có bằng chứng authorization; tỷ lệ thiếu log/correlation ID. **Chỉ số đẹp không thay thế kiểm tra bằng chứng:** 100% dòng log được xem xét không có ý nghĩa nếu một luồng export không hề phát log.

## 7. Sai lầm thường gặp

- **Chỉ xem log `DENY`.** `ALLOW` sai là rủi ro trực tiếp; cần so quyết định với quyền đáng lẽ được phép.
- **Chỉ so role hiện tại.** Thay đổi grant, thuộc tính và policy khiến quyết định lịch sử có thể bị đánh giá sai nếu không có dữ liệu theo thời gian.
- **Chỉ hỏi người dùng có cần quyền không.** Owner nghiệp vụ và người phê duyệt độc lập cần đối soát với phạm vi công việc; tránh tự phê duyệt.
- **Gộp tenant và tổ chức thành một quyền tổng quát.** Phải xét tenant và từng object, nhất là với tài nguyên chia sẻ.
- **Tin rằng có log nghĩa là đã chặn.** Cần chứng minh quyết định được thực thi trên server; log từ PDP không thay thế log kết quả của PEP.
- **Xem thiếu dữ liệu là “không có vấn đề”.** Ghi rõ lỗ hổng quan sát và lập việc bổ sung telemetry/kiểm thử.
- **Thu hồi quyền xong là đóng phát hiện.** Phải kiểm tra lại đường bị từ chối, đường hợp lệ và tác động cache/token; lưu bằng chứng trước và sau sửa.

## 8. Bài tập tự đánh giá

Giả sử một reviewer phát hiện `svc-export` có quyền xuất dữ liệu của mọi tenant vì một policy mới được triển khai; các lần export đều có log `ALLOW`, nhưng không có hồ sơ phê duyệt cho phạm vi toàn hệ thống.

**Yêu cầu:** Nêu ít nhất ba nguồn bằng chứng cần bổ sung, một cách khoanh vùng rủi ro ngay, hai phép thử xác minh sau khi sửa và người cần phê duyệt kết quả.

**Gợi ý đáp án:** Đối chiếu danh tính/owner của service, lịch sử grant, phiên bản policy triển khai, request log và phiếu phê duyệt; tạm giới hạn scope hoặc chặn export xuyên tenant theo quy trình ứng phó; thử `svc-export` xuất tenant được cấp quyền (nên ALLOW) và tenant khác (phải DENY), đồng thời kiểm tra log PEP và PDP; yêu cầu owner nghiệp vụ cùng reviewer độc lập xác nhận. Nếu thiếu thông tin về tác động thực tế, ghi rõ “chưa xác định” rồi tiếp tục điều tra, không tuyên bố an toàn.

**Tiêu chí hoàn thành:** Một cuộc authorization audit review đạt yêu cầu khi **phạm vi và tiêu chí rõ**, **bằng chứng đủ và có thể truy vết**, **quyền và quyết định được đối soát với chính sách tại đúng thời điểm**, **sai lệch có owner**, và **khắc phục được kiểm chứng trước khi đóng**.
