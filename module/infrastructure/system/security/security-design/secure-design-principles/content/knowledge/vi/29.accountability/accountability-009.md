# Xác định sự kiện cần audit

**Xác định sự kiện cần audit** (*audit event identification*) là quá trình lựa chọn những hành động và thay đổi trạng thái mà hệ thống **bắt buộc phải ghi nhận bằng chứng có cấu trúc**, để có thể quy trách nhiệm, phát hiện sai phạm, điều tra sự cố và kiểm chứng việc thực thi chính sách. Không phải mọi dòng log đều là audit event; ngược lại, một hành động quan trọng không thể bị bỏ qua chỉ vì ứng dụng đã bật distributed tracing.

Trong chương **Accountability** thuộc module **Secure Design Principles**, công việc này kết nối trực tiếp với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, xác định ranh giới tin cậy và đánh giá quyết định kiến trúc trước khi triển khai**. Khi thiết kế chức năng cấp quyền, xuất dữ liệu, duyệt thanh toán hoặc thay đổi cấu hình, cần quyết định **trước khi viết mã** những bằng chứng nào phải có, ai chịu trách nhiệm tạo ra chúng và chuyện gì xảy ra nếu không ghi được.

> **Nguyên tắc:** audit **đúng sự kiện, đúng mức chi tiết, đúng kết quả thực tế**. Ghi thật nhiều không đồng nghĩa với kiểm toán tốt; ghi thiếu sự kiện cốt lõi khiến hệ thống không thể giải thích ai đã làm gì hoặc điều gì thực sự xảy ra.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đưa ra tiêu chí xác định sự kiện audit dựa trên **tác động, quyền lực của hành động, trách nhiệm giải trình, nhu cầu điều tra và yêu cầu lưu giữ**.
2. Lập **danh mục sự kiện audit** cho danh tính, phân quyền, quản trị, truy cập dữ liệu, vòng đời dữ liệu, thay đổi nghiệp vụ và hệ thống phân tán.
3. Phân biệt **attempt**, **decision**, **commit**, **completion**, **denial** và **failure** để không ghi nhận sai kết quả.
4. Thiết kế event contract gồm actor, action, resource, tenant, decision, outcome, correlation và dữ liệu thay đổi tối thiểu.
5. Xác định sự kiện **không được sampling**, sự kiện có thể tổng hợp và log chẩn đoán không cần giữ như audit trail.
6. Chọn điểm phát event, cách gắn audit với transaction, quy tắc xử lý lỗi và kiểm thử tính đầy đủ.

## 1. Vì sao cần lựa chọn sự kiện có phương pháp?

Giả sử ứng dụng quản lý khách hàng ghi lại mọi HTTP request nhưng **không ghi khi ai đó thay đổi vai trò của một nhân viên**. Sau khi dữ liệu bị xuất trái phép, đội điều tra chỉ thấy `POST /users/17/roles → 200`. Không rõ người nào thực hiện, role nào bị thêm, lệnh đã commit hay chưa, quyết định phân quyền dựa vào chính sách nào. Hàng triệu dòng debug log cũng không lấp được khoảng trống đó.

Ngược lại, nếu ghi toàn bộ request/response body của mọi người dùng, hệ thống có thể:

- Thu thập không cần thiết dữ liệu cá nhân và bí mật xác thực.
- Làm tăng chi phí lưu trữ, tìm kiếm và xử lý sự cố.
- Tạo thêm một kho dữ liệu nhạy cảm có nhiều người được phép đọc.
- Tạo tải lớn lên audit collector, làm tăng nguy cơ mất sự kiện thật sự quan trọng.

Vì vậy, câu hỏi không phải “**có bật log hay chưa?**”, mà là:

- Sự kiện nào cần làm bằng chứng cho một **hành động có tác động bảo mật hoặc nghiệp vụ đáng kể**?
- Sự kiện nào thể hiện **nỗ lực bị từ chối**, ngay cả khi không có thay đổi dữ liệu?
- Sự kiện nào chứng minh **kết quả cuối cùng**, không chỉ request đã được nhận?
- Bằng chứng nào đủ để truy vết **nguồn phát sinh, quyết định và hậu quả** mà không lưu dữ liệu quá mức?

## 2. Phân biệt audit event với dữ liệu quan sát khác

| Loại thông tin | Mục đích | Ví dụ | Có tự thay thế audit không? |
|---|---|---|---|
| **Audit event** | Bằng chứng hành động, quyết định và kết quả để giải trình | `iam.role.granted`, `data.export.completed` | Có thể là nguồn chính nếu đạt yêu cầu toàn vẹn và đầy đủ |
| **Application log** | Chẩn đoán hành vi/lỗi phần mềm | `connection pool exhausted` | **Không**; thường thiếu actor, tài nguyên và outcome |
| **Distributed trace** | Theo dõi đường đi và latency của request | `trace_id`, span từ gateway đến DB | **Không**; thường bị sampling, không nhất thiết gắn commit |
| **Metric** | Quan sát tổng hợp vận hành/bảo mật | Số login fail, số export theo giờ | **Không**; không trả lời được từng actor/resource |
| **Business/domain event** | Thông báo một thay đổi nghiệp vụ cho hệ thống khác | `InvoiceApproved` | Có thể cung cấp bằng chứng, nhưng cần kiểm tra provenance, authorization và retention |
| **State history** | Lưu các phiên bản của dữ liệu | `status: PENDING → APPROVED` | Không đủ nếu không biết actor hoặc vì sao được cho phép |

Một sự kiện có thể phục vụ nhiều mục đích, nhưng **thiết kế theo hợp đồng audit** phải được xác lập rõ. Ví dụ domain event phát cho queue thông thường có thể bị xóa sau vài ngày, trong khi audit trail của quyết định thay đổi IAM cần quyền truy xuất và thời hạn lưu giữ khác.

### 2.1. Audit “đã cố gắng” khác audit “đã thành công”

Một lệnh nhạy cảm thường có các mốc:

```text
REQUEST_RECEIVED
     |
     v
AUTHENTICATED / AUTHENTICATION_FAILED
     |
     v
AUTHORIZATION_PERMITTED / AUTHORIZATION_DENIED
     |
     v
BUSINESS_VALIDATION_PASSED / REJECTED
     |
     v
STATE_COMMITTED / ROLLED_BACK
     |
     v
EXTERNAL_EFFECT_COMPLETED / FAILED / PENDING
```

Không phải hệ thống nào cũng cần phát event cho **mọi bước**. Nhưng nếu một nghiệp vụ cần biết ai cố cấp quyền admin và ai thực sự đã được cấp, phải có bằng chứng cho **nỗ lực** và **kết quả commit**. Nếu API nhận job bất đồng bộ, `job.accepted` không đồng nghĩa với `job.completed`.

## 3. Khung tiêu chí chọn sự kiện

Để tránh bỏ sót hoặc ghi mọi thứ vô tội vạ, đánh giá mỗi nhóm hành động theo các tiêu chí sau.

| Tiêu chí | Câu hỏi cần trả lời | Dấu hiệu ưu tiên ghi audit |
|---|---|---|
| **Thay đổi quyền lực** | Hành động có thể thêm/bớt quyền, đổi policy, credential, trust không? | Cấp admin, đổi IAM, đổi khóa, bật impersonation |
| **Dữ liệu nhạy cảm** | Hành động có đọc hàng loạt, xuất, chia sẻ, sửa/xóa thông tin mật không? | Export hồ sơ, tải backup, đổi nhãn dữ liệu |
| **Tác động nghiệp vụ** | Hành động có dẫn đến tiền, trạng thái pháp lý/hợp đồng, quyền lợi hoặc thay đổi khó đảo ngược không? | Duyệt chi tiền, hoàn tiền, thay người thụ hưởng |
| **Ranh giới tin cậy** | Dữ liệu/quyền đi qua tenant, tổ chức, API, service, vùng hoặc vendor khác không? | Delegation, kết nối đối tác, job gửi dữ liệu ra ngoài |
| **Dấu hiệu xâm nhập** | Nỗ lực bị từ chối có thể là chỉ báo dò quét, brute force, leo thang không? | Login fail, gọi API bị deny, kiểm tra quyền admin thất bại |
| **Khả năng phục hồi** | Hành động có thể làm hệ thống mất năng lực phục hồi hoặc che dấu vết? | Xóa backup, tắt audit, đổi RTO/retention, thay control plane |
| **Nhu cầu điều tra** | Nếu có tranh chấp sau này, ai cần chứng minh điều gì? | Ai duyệt, ai tải, trước/sau là gì, ai phê duyệt ngoại lệ |
| **Nghĩa vụ áp dụng** | Có ràng buộc hợp đồng, chính sách, quy định hoặc cam kết giám sát cụ thể? | Hệ thống theo lĩnh vực/khu vực yêu cầu bằng chứng riêng |

Mỗi nhóm hành động cần được gắn với **data owner, system owner và người chịu trách nhiệm audit/security**. Không dùng danh sách sự kiện minh họa trong bài để suy ra một nghĩa vụ pháp lý cố định cho mọi tổ chức; quy định phải được đánh giá theo bối cảnh thực.

### 3.1. Mức ưu tiên sự kiện

Một mô hình thực hành có thể chia thành:

| Mức | Diễn giải | Cách thực thi |
|---|---|---|
| **A – Bắt buộc/critical** | Hành động đặc quyền, thay đổi quyền/trust, dữ liệu rất nhạy cảm, hậu quả lớn | Event phải được ghi bền vững theo chính sách; không bị sampling; phải có xử lý khi audit lỗi |
| **B – Audit theo chính sách/context** | Hoạt động có rủi ro vừa, truy cập dữ liệu nhạy cảm, thay đổi nghiệp vụ phổ biến | Ghi theo mục đích/scope và granularity đã định; có thể tổng hợp trong phạm vi đáp ứng bằng chứng |
| **C – Telemetry hỗ trợ** | Hoạt động kỹ thuật ít tác động, chẩn đoán hiệu năng | Log/metric/trace có sampling và retention phù hợp, không mặc định là audit bắt buộc |

Các nhãn A/B/C **không phải tiêu chuẩn công nghiệp**; tổ chức có thể chọn tên khác. Một hoạt động “đọc dữ liệu” có thể là A nếu liên quan dữ liệu cực nhạy cảm hoặc tải hàng loạt, dù “đọc trang công khai” thường chỉ cần C.

### 3.2. Ma trận đánh giá nhanh

Đặt các câu hỏi:

1. Hành động có **tạo, đổi, hủy** một quyền, khóa, chính sách hay cấu hình tin cậy?
2. Hành động có **truy cập, di chuyển hoặc hủy** dữ liệu cá nhân/nhạy cảm?
3. Hành động có tạo **tác động tài chính, pháp lý, hợp đồng hoặc vận hành không dễ phục hồi**?
4. Hành động có thể bị lạm dụng dù bị **từ chối** và cần phục vụ điều tra?
5. Nếu hệ thống không ghi event, có còn cách đáng tin để **quy trách nhiệm và tái dựng kết quả**?

Nếu câu trả lời làm nổi bật rủi ro đáng kể, cần đưa action vào danh mục đánh giá audit và ghi rõ **lý do bắt buộc/không bắt buộc**, thay vì chọn theo cảm tính của từng lập trình viên.

## 4. Danh mục sự kiện audit theo nhóm

### 4.1. Xác thực, phiên và khôi phục danh tính

| Sự kiện đề xuất | Khi nào phát? | Thông tin tối thiểu | Độ ưu tiên tham khảo |
|---|---|---|---|
| `auth.login.succeeded` | Đăng nhập được xác nhận, tạo phiên thành công | Subject, client/app, phương thức auth, thời gian, session reference giảm nhạy cảm | B |
| `auth.login.failed` | Nỗ lực đăng nhập không thành công | Mã nguyên nhân chuẩn hóa, tài khoản tham chiếu nếu phù hợp, nguồn đã giảm nhạy cảm | B hoặc A theo rủi ro |
| `auth.mfa.changed` | Thêm/xóa phương thức MFA hoặc thay điều kiện xác thực | Actor, subject bị ảnh hưởng, loại thay đổi, outcome | A |
| `auth.password_reset.completed` | Reset credential thành công | Actor/subject, phương thức khôi phục, session/token bị hủy | A |
| `auth.account.disabled` | Khóa hoặc vô hiệu hóa tài khoản | Actor, target, lý do chuẩn hóa, policy, outcome | A |
| `auth.session.revoked` | Thu hồi phiên hoặc tất cả phiên của user | Actor, target, scope, security epoch/định danh giảm nhạy cảm | A khi rủi ro cao |
| `auth.refresh_reuse.detected` | Phát hiện reuse/replay refresh token | Subject/grant reference, detection, hành động thu hồi | A |

**Không ghi** mật khẩu, cookie, session ID thô, access/refresh token, mã OTP hoặc mã khôi phục. Nỗ lực đăng nhập thất bại có lưu lượng lớn nên cần thiết kế chống flood: hạn chế dữ liệu event, kết hợp bộ đếm/cảnh báo và cơ chế ghi bền vững phù hợp. Không để attacker dùng login fail vô hạn để làm đầy audit storage.

### 4.2. Phân quyền và quyền đặc biệt

| Sự kiện | Khi nào phát? | Ghi thêm để giải thích |
|---|---|---|
| `iam.role.granted` / `iam.role.revoked` | Role binding đã thay đổi | Actor, target principal, role cũ/mới, scope, trước/sau version |
| `iam.policy.updated` | Chính sách cấp quyền đã commit | Policy ID/version, approver, phạm vi ảnh hưởng |
| `authz.privileged_action.denied` | Thử thao tác đặc quyền nhưng bị từ chối | Action, resource, principal, quyết định/policy, reason code an toàn |
| `iam.service_account.created` | Tạo danh tính workload có quyền | Workload, môi trường, scope/owner |
| `iam.impersonation.started` / `ended` | Bắt đầu/kết thúc thao tác thay mặt người khác | Actor thật, acting-as subject, ticket/lý do, thời hạn, phạm vi |
| `iam.break_glass.activated` | Sử dụng đường quản trị khẩn cấp | Actor, mục đích/sự cố, thời gian, quyền cấp, phê duyệt nếu có |
| `iam.privileged_session.ended` | Kết thúc phiên JIT/quyền cao | Người dùng, tài nguyên, quyền bị gỡ, hiệu lực thực tế |

Một thao tác `PERMIT` theo PDP nhưng DB rollback **không được ghi là đã cấp role**. Ngược lại, quyết định `DENY` với quyền cao có thể quan trọng dù không có thay đổi dữ liệu. Chính sách audit cần phân biệt hai loại.

### 4.3. Dữ liệu nhạy cảm, quyền riêng tư và vòng đời dữ liệu

| Sự kiện | Khi nào? | Rủi ro được giám sát |
|---|---|---|
| `sensitive_record.accessed` | Truy cập dữ liệu đặc biệt nhạy cảm theo tiêu chí đã định | Xem hồ sơ không đúng mục đích, truy cập vượt phạm vi |
| `data.bulk_read.performed` | Đọc hàng loạt/tăng bất thường theo ngưỡng chính sách | Thu thập dữ liệu dù API chỉ hiển thị danh sách |
| `data.export.requested` | Xin tạo job/export dataset | Ai xin, bộ lọc, mục đích, đích, nhãn |
| `data.export.completed` / `failed` | File thật sự được tạo hoặc thất bại | Job ID, số hàng/byte, trạng thái, loại dữ liệu |
| `data.export.downloaded` | File được tải/phát cho người nhận theo nguồn bằng chứng | Actor tải, job/file reference, kênh và outcome |
| `data.share.external_approved` | Cho phép chia sẻ cho tổ chức/vùng ngoài | Mục đích, bên nhận, approval ID, scope và thời hạn |
| `data.classification.changed` | Tăng/giảm độ nhạy cảm của dataset/trường | Ai đổi, nhãn trước/sau, căn cứ/phê duyệt |
| `data.retention.changed` | Thay thời gian lưu, chính sách xóa | Phạm vi, version và người chấp thuận |
| `data.bulk_delete.committed` | Xóa hàng loạt được commit | Tenant, scope, số bản ghi thực xóa, job/reference |
| `backup.restored` / `backup.deleted` | Khôi phục/xóa bản sao dữ liệu | Người thực hiện, backup ID, phạm vi, outcome |

**Lưu ý về đọc dữ liệu:** không phải mọi truy vấn SQL hoặc lượt xem trang đều phải thành event độc lập. Chọn granularity theo phân loại dữ liệu và nhu cầu điều tra: có nơi cần ghi từng hồ sơ bị đọc; có nơi đủ ghi mỗi lượt đọc tập dữ liệu kèm phạm vi, mục đích và số lượng. Nếu quy định yêu cầu truy vết từng hồ sơ, aggregation không được làm mất khả năng quy trách nhiệm.

**Lưu ý về tải file:** log phát hành signed URL chứng minh **đã cấp liên kết**, chưa chứng minh đã tải dữ liệu. Muốn audit hành vi tải thật, cần có bằng chứng từ proxy/storage access log có liên kết với principal/job; xác định giới hạn nếu provider không có tín hiệu đáng tin.

### 4.4. Thay đổi nghiệp vụ có tác động lớn

| Sự kiện | Thời điểm và điều kiện ghi | Thông tin before/after cần xét |
|---|---|---|
| `payment.destination.changed` | Đổi tài khoản/người nhận tiền đã commit | Định danh đã giảm nhạy cảm, version, người duyệt |
| `expense.approved` / `rejected` | Chuyển trạng thái hợp lệ đã commit | Từ/trạng thái đến, owner, actor, policy |
| `payment.refund.committed` | Hoàn tiền thực sự được ghi nhận | Reference, số tiền, loại tiền, authorization |
| `limit.increased` | Tăng hạn mức giao dịch/tín dụng | Giá trị trước/sau, actor, approval |
| `order.cancelled` | Hủy đơn có hệ quả nghiệp vụ | Trạng thái trước/sau, lý do chuẩn hóa |
| `contract.terms.changed` | Điều chỉnh điều khoản quan trọng | Phiên bản tài liệu, người chấp thuận |

Không nhất thiết đưa **toàn bộ nội dung hợp đồng hoặc số tài khoản ngân hàng** vào audit. Lưu định danh/version, trường đã đổi, tham chiếu tới nơi chứa chứng cứ được bảo vệ; nếu cần before/after để điều tra, thực hiện masking hoặc mã hóa theo chính sách.

### 4.5. Control plane, cấu hình và bảo vệ chính hệ thống audit

| Sự kiện | Vì sao cần? |
|---|---|
| `deployment.production.applied` | Biết pipeline/actor nào thay phiên bản đang chạy và khi nào |
| `network.policy.changed` | Phát hiện mở rộng đường truy cập hoặc mất cô lập |
| `security.config.changed` | Truy dấu việc tắt xác thực, đổi TTL, sửa rule bảo vệ |
| `secret.rotated` / `key.disabled` | Chứng minh vòng đời bí mật/khóa, không ghi giá trị secret |
| `controlplane.privileged_operation.executed` | Truy thao tác thay đổi tài nguyên cluster/cloud |
| `audit.collection.disabled` / `enabled` | Phát hiện hành vi vô hiệu hóa cơ chế bằng chứng |
| `audit.retention.changed` / `audit.events.exported` | Bảo vệ chính nhật ký trước đọc/xóa trái phép |
| `backup.policy.changed` / `recovery.test.completed` | Truy trách nhiệm khôi phục và thay phương án phục hồi |
| `incident.break_glass.used` | Đối soát quyền khẩn cấp và hành động trong sự cố |

Một người có thể sửa IAM, xóa deployment, tắt audit và xóa backup nếu các quyền không được phân tách. Những sự kiện này cần được lưu trong miền có mức độc lập hợp lý, bảo vệ khỏi chính chủ thể đang tạo hành động.

## 5. Tạo audit event catalog có người chịu trách nhiệm

Một danh mục hữu ích là **hợp đồng giữa đội sản phẩm, bảo mật, nền tảng, kiểm toán và người sở hữu dữ liệu**. Mỗi event cần các cột:

| Cột | Nội dung |
|---|---|
| `event_name` | Tên ổn định, biểu đạt đúng **điều đã xảy ra** |
| `business_action` | Hành động/luồng thực tế, endpoint, job hoặc service tương ứng |
| `trigger_point` | Khi nhận lệnh, sau PDP, sau DB commit hay sau external confirmation |
| `priority` | A/B/C theo rủi ro tổ chức; có bắt buộc không? |
| `owner` | Team sở hữu sự kiện và người chịu trách nhiệm nội dung |
| `required_fields` | Principal, resource, tenant, decision, outcome, correlation, version... |
| `evidence_source` | Nguồn dữ liệu đáng tin để xác định kết quả |
| `retention_and_access` | Thời hạn, phân loại, quyền xem, xuất và xóa |
| `failure_behavior` | Nếu không ghi được thì từ chối, persist outbox hay cho telemetry suy giảm |
| `validation_tests` | Test chứng minh event đúng, đủ và không lộ bí mật |

Ví dụ rút gọn:

| Event | Trigger | Owner | Mức | Đường lưu bằng chứng |
|---|---|---|---|---|
| `iam.role.granted` | Sau khi thay role thành công | Identity Team | A | Audit bền vững + kho chống sửa |
| `data.export.requested` | Job được tiếp nhận bền vững | Data Platform | A/B | Job transaction/outbox |
| `data.export.completed` | File được ghi và xác nhận thành công | Export Worker Team | A/B | Job state/outbox |
| `user.profile.viewed` | Truy cập hồ sơ cụ thể, theo policy dữ liệu | Customer Service | B | Event truy cập có hạn mức |
| `cache.hit` | Cache trả kết quả | Platform | C | Metric/trace tùy chọn |

Độ ưu tiên là **ví dụ**, không phải quyết định thay cho người sở hữu chính sách. Danh mục nên có version và được cập nhật khi thêm tính năng mới, đổi quyền, thay đường dữ liệu hoặc có yêu cầu điều tra mới.

### 5.1. Quy trình đi từ threat model sang catalog

1. **Liệt kê tài sản quan trọng:** người dùng/quyền, bí mật, dữ liệu theo phân loại, cấu hình hệ thống, tiền và workflow.
2. **Liệt kê hành động lên mỗi tài sản:** tạo, đọc, cấp quyền, thay, xuất, chia sẻ, vô hiệu hóa, xóa, khôi phục, phê duyệt.
3. **Đánh giá abuse case:** user tò mò đọc hồ sơ sai quyền; admin bị chiếm cấp quyền; worker giả tạo sự kiện; thao tác xóa log.
4. **Xác định bằng chứng tối thiểu:** để xác minh hoặc bác bỏ từng abuse case, cần ai, làm gì, đối tượng, nguồn quyền, kết quả và quan hệ nhân quả.
5. **Chọn trigger chính xác:** event trước kiểm tra, quyết định deny, commit hay hiệu ứng ngoài; tránh đặt tên gây nhầm.
6. **Phân loại mức bắt buộc:** retention, khả năng sampling, yêu cầu đồng bộ và phản ứng khi pipeline audit lỗi.
7. **Gán owner và kiểm thử:** lập bảng catalog, schema, test, cảnh báo thiếu event và quy trình thay đổi.

Không để việc chọn event do thư viện logging tự quyết định: thư viện không biết một thao tác `POST /approve` có tác động tài chính hay một `GET /export` có thể tiết lộ dữ liệu nhạy cảm.

## 6. Chọn đúng điểm phát audit event

**Khi nào ghi** quan trọng không kém **ghi điều gì**. Những lớp khác nhau chứng minh những mốc khác nhau.

| Điểm phát | Biết được gì? | Không thể tự chứng minh gì? |
|---|---|---|
| Edge/Gateway | Request đến, xác thực sơ bộ, endpoint, kết quả tầng edge | DB commit, phân quyền theo bản ghi trong service |
| Authentication service/IdP | Login, MFA, token/session phát hành/thu hồi | Action nghiệp vụ thật trong hệ thống khác |
| Authorization PDP/PEP | Permit/Deny, policy version, principal/resource đã xét | Tác động cuối nếu transaction hoặc side effect lỗi |
| Domain service | Guard nghiệp vụ, hành động, before/after state | Download thực qua storage nếu không được xác nhận |
| DB transaction/outbox | Thay đổi đã commit và sự kiện gắn với commit | Xử lý bên ngoài sau commit đã hoàn tất |
| Async worker | Từng attempt, idempotency, side effect worker | Người dùng cuối có thật sự bấm nút nếu không có delegation evidence |
| Cloud/storage/provider audit | Object download, IAM/control-plane change, giao dịch ngoài | Policy nghiệp vụ đầy đủ của ứng dụng nếu thiếu liên kết |

### 6.1. Cùng một lệnh, nhiều kết quả

Với export dữ liệu, có thể cần:

```text
data.export.attempted     -> Caller yêu cầu xuất
data.export.denied        -> Authorization hoặc policy không cho phép
data.export.job_accepted  -> Job đã ghi bền vững, chưa tạo file
data.export.completed     -> File được ghi đầy đủ theo scope
data.export.failed        -> Job không tạo thành công
data.export.downloaded    -> Bằng chứng tải thực tế từ đường phân phối
data.export.expired       -> File đã quá hạn / thu hồi theo policy
```

Không cần bắt buộc phát tất cả event cho mọi export; danh mục phải quy định cụ thể. Quan trọng là **tên và outcome không ngụ ý sự kiện đã hoàn thành khi thực tế chưa hoàn thành**.

### 6.2. Phản hồi HTTP 2xx không phải bằng chứng duy nhất

`202 Accepted` thể hiện request đã được nhận để xử lý theo hợp đồng; job có thể thất bại sau đó. `200 OK` cũng có thể chỉ phản ánh một tầng API proxy, trong khi transaction bên dưới đã rollback nếu code sai. Audit nên dựa trên **nguồn có thẩm quyền cho sự thay đổi**, như trạng thái DB đã commit, provider transaction reference hoặc kết quả được xác nhận ở service sở hữu nghiệp vụ.

## 7. Audit event schema tối thiểu

Một event contract tốt phải phân biệt **người khởi xướng**, **workload thực thi**, **quyết định**, **thay đổi** và **kết quả**.

```json
{
  "schema_version": 1,
  "event_id": "evt-8d72",
  "event_name": "iam.role.granted",
  "occurred_at": "2026-12-03T04:40:23.121Z",
  "actor": {
    "type": "human",
    "id": "user:administrator-17",
    "authn_level": "phishing_resistant_mfa"
  },
  "executing_workload": "iam-service",
  "action": "iam.role.grant",
  "resource": {
    "type": "role-binding",
    "id": "binding-73",
    "tenant_id": "alpha",
    "version_before": 3,
    "version_after": 4
  },
  "target": {
    "principal_id": "user:operator-9",
    "role_id": "billing-approver"
  },
  "authorization": {
    "decision": "Permit",
    "decision_id": "dec-41",
    "policy_version": "iam-policy-v8"
  },
  "outcome": "COMMITTED",
  "correlation_id": "corr-9951",
  "causation_id": "cmd-240",
  "source_service": "iam-service",
  "environment": "production"
}
```

Ví dụ cho thấy **không cần ghi token**, secret, header Authorization hay toàn bộ người dùng; chỉ ghi dữ kiện đủ xác nhận một role đã được cấp. Trong triển khai thật, các định danh cần duy nhất, schema version được quản lý, thời gian lấy từ nguồn phù hợp và actor từ principal đã xác thực.

### 7.1. Các trường thường bắt buộc

| Trường | Tại sao cần? | Ghi chú |
|---|---|---|
| `event_id` | Dedup và định danh event | Không phải bằng chứng xác thực nguồn |
| `event_name`/`schema_version` | Hiểu đúng ý nghĩa và phiên bản hợp đồng | Không đổi nghĩa tên event âm thầm |
| `actor_id`, `actor_type` | Biết danh tính khởi xướng | Có thể là user, service, scheduler |
| `executing_workload` | Biết component thực thi | Tách actor con người khỏi service |
| `on_behalf_of` khi có | Giải thích delegated action | Chỉ nhận từ ủy quyền đáng tin |
| `action`/`resource`/`tenant` | Xác định phạm vi | Tránh ID chéo tenant không cần thiết |
| `decision`/`policy_version` khi có | Giải thích Permit/Deny | Quyết định khác kết quả commit |
| `outcome`/`reason_code` | Mô tả điều đã xảy ra | Dùng mã chuẩn hóa, không copy exception có secret |
| `occurred_at`/`recorded_at` | Kiểm tra thứ tự và độ trễ | Theo dõi clock skew, không chỉ tin client timestamp |
| `correlation_id`/`causation_id` | Liên kết request và tác vụ nền | Không dùng làm chứng cứ định danh độc lập |

Không phải event công khai có đầy đủ subject; ví dụ login failed trước khi xác thực có thể chỉ có **subject được khai báo hoặc tín hiệu đã giảm nhạy cảm**, không được ghi như “người dùng thật sự đã thực hiện”. Event schema phải có khả năng biểu diễn **actor chưa được xác thực**, tránh quy kết sai.

## 8. Quy tắc phân biệt attempt, decision và outcome

Các trạng thái minh họa:

| Thuộc tính | Giá trị mẫu | Nghĩa |
|---|---|---|
| `phase=ATTEMPT` | `action.attempted` | Có người gửi yêu cầu, chưa quyết định |
| `decision=DENY` | `authz.action.denied` | Chính sách không cho phép; không nhất thiết đã ghi vào DB |
| `decision=PERMIT` | `authz.action.permitted` | Policy cho phép, chưa khẳng định side effect hoàn tất |
| `outcome=COMMITTED` | `resource.changed` | Thay đổi được commit trong hệ thống nguồn |
| `outcome=FAILED` | `job.failed` | Không hoàn tất; phải có reason code phù hợp |
| `outcome=PENDING_CONFIRMATION` | `payment.sent_to_provider` | Chưa có bằng chứng tác động ngoài |
| `outcome=COMPLETED` | `payment.provider_confirmed` | Có xác nhận đáng tin của hệ thống ngoài |

Trong thiết kế, định nghĩa **event state machine** hoặc các cặp sự kiện riêng cho thao tác dài. Không ghi cùng một `event_id` cho mọi lần retry; từng attempt có thể có ID riêng, cùng tham chiếu `command_id` và `job_id`, trong khi business effect chỉ có một lần hợp lệ.

### 8.1. Sự kiện từ chối có thể rất quan trọng

Audit denial thường cần cho:

- Truy cập trái phép vào dataset nhạy cảm hoặc tenant khác.
- Thử cấp quyền cao khi không đủ thẩm quyền.
- Nỗ lực dùng token/certificate bị thu hồi hoặc sai audience trên endpoint nhạy cảm.
- Nhiều lần sửa policy/backup/audit nhưng bị chặn.
- Thử thao tác đã bị đóng theo trạng thái nghiệp vụ, ví dụ hoàn tiền sau khi giao dịch bị hủy.

Với denial số lượng cực lớn do bot, phải có chính sách **giới hạn tải, tổng hợp có kiểm soát, cảnh báo và lưu bằng chứng theo mức rủi ro**. Đừng để yêu cầu “ghi mọi login failed không giới hạn” tự trở thành DoS. Nhưng cũng không được sampling các denial có nghĩa vụ ghi riêng nếu hợp đồng audit yêu cầu mỗi lần phải được lưu.

## 9. Phân loại sự kiện theo mức chi tiết và quyền riêng tư

Đừng biến audit thành bản sao toàn bộ database. Mức chi tiết nên đáp ứng **câu hỏi kiểm toán** với dữ liệu tối thiểu.

| Loại action | Mức bằng chứng thường hữu ích | Điều cần tránh |
|---|---|---|
| Đổi role | Actor, target principal, role/scope trước–sau, decision, commit | Raw JWT, secret hoặc full user profile |
| Xem hồ sơ nhạy cảm | Actor, resource ID, mục đích, thời gian, loại dữ liệu | Sao chép toàn bộ nội dung hồ sơ |
| Xuất dữ liệu | Dataset, filter đã chuẩn hóa, phân loại, số hàng, đích được phê duyệt, job ID | Raw CSV, presigned URL, thông tin cá nhân từng dòng nếu không cần |
| Đổi mật khẩu | Account reference, phương thức reset, kết quả, session bị thu hồi | Mật khẩu cũ/mới, reset token |
| Sửa số tiền | Bản ghi, giá trị before/after cần thiết, currency, phê duyệt | Thông tin thanh toán nhạy cảm không liên quan |
| Xóa nhiều bản ghi | Số bản ghi commit, scope/tenant, batch ID, outcome | Toàn bộ payload dữ liệu đã xóa trong audit log |
| Đổi secret | Secret ID, action, version và kết quả | Secret value, private key |
| Truy cập audit | Ai tìm kiếm/export bản ghi audit, phạm vi/case, outcome | Ghi nguyên bản dữ liệu điều tra vào audit |

Sử dụng **allowlist trường** thay vì serialize toàn bộ request:

```typescript
// Pseudocode: chỉ những trường trong schema được phép xuất sang audit.
function buildRoleGrantAudit(principal, binding, decision, commandId) {
  return {
    event_name: "iam.role.granted",
    actor_id: principal.id, // principal server đã xác thực
    actor_type: principal.type,
    target_id: binding.principalId,
    role_id: binding.roleId,
    tenant_id: binding.tenantId,
    resource_id: binding.id,
    outcome: "COMMITTED",
    decision_id: decision.id,
    policy_version: decision.policyVersion,
    causation_id: commandId
  };
}
```

**Không** nhận trường `principal`, `decision` hay `binding` từ JSON caller mà không xác minh. Nếu nội dung audit đến từ biến có thể chứa dữ liệu người dùng như `reason`, cần ràng buộc độ dài, encode đúng định dạng, redaction và kiểm soát injection để không tạo dòng log giả.

### 9.1. Phân loại chính dữ liệu audit

Audit chứa liên kết danh tính, hành vi, tài nguyên, địa chỉ nguồn hoặc dữ liệu nội bộ. Do vậy cần:

- Phân loại audit store theo dữ liệu nhạy cảm nhất mà nó chứa.
- Mã hóa truyền tải/lưu trữ theo yêu cầu và IAM với quyền đọc, ghi, quản trị retention tách biệt.
- Xác định retention, xóa hoặc giữ phục vụ điều tra theo chính sách và ràng buộc áp dụng.
- Kiểm soát export audit và lưu chính audit cho hành động đọc/xuất log nhạy cảm.
- Cảnh giác với dữ liệu có thể tái nhận diện từ hash hoặc metadata; hash đơn giản không mặc nhiên làm dữ liệu vô danh.

## 10. Event catalog được đưa vào code và review như thế nào?

Một danh mục chỉ tồn tại trong bảng tính rất dễ lệch với mã nguồn khi đội ngũ thêm endpoint. Có thể mô hình hóa metadata event dưới dạng cấu hình hoặc hợp đồng schema.

```yaml
events:
  iam.role.granted:
    owner: identity-team
    priority: A
    trigger: after_transaction_commit
    mandatory: true
    fields:
      - event_id
      - actor_id
      - target_principal_id
      - role_id
      - resource_scope
      - decision_id
      - outcome
      - correlation_id
    raw_payload_allowed: false
  data.export.completed:
    owner: data-platform
    priority: A
    trigger: artifact_ready
    mandatory: true
    fields:
      - event_id
      - actor_id
      - executing_workload
      - job_id
      - dataset_id
      - tenant_id
      - row_count
      - outcome
    raw_payload_allowed: false
```

Đây là **ví dụ manifest**, không phải file cấu hình đang tồn tại trong dự án. Các giá trị priority và danh sách field phải được chủ sở hữu dữ liệu và security team phê duyệt.

Một quy trình review chức năng mới nên hỏi:

1. Chức năng thêm **hành động nào** trên đối tượng dữ liệu/tài nguyên?
2. Trong threat model, có hành động nào người dùng hoặc workload **không được làm** nhưng có thể thử?
3. Có thay đổi quyền, chia sẻ dữ liệu, xuất hàng loạt, sửa tài chính, xóa backup hoặc hạ mức bảo mật không?
4. Cần truy vấn audit nào để giải quyết khiếu nại: “Ai thay đổi?” “Có thành công?” “Lúc nào?” “Tại sao được cho phép?”
5. Sự kiện được tạo ở lớp có **bằng chứng thật** hay chỉ trên đường HTTP?
6. Đã có regression test chứng minh event không mất khi lỗi transaction, retry hay khi producer crash chưa?

Nếu thêm một API nhạy cảm mà **không cập nhật event catalog/test**, nên coi đó là điểm cần review trước khi phát hành.

## 11. Phòng vệ chiều sâu khi phát và lưu sự kiện

Một audit event là **dữ liệu đầu vào cho hệ thống kiểm toán** và cũng có thể bị giả mạo. Không đặt niềm tin tuyệt đối vào trường `event_name` mà producer gửi.

```mermaid
flowchart LR
    U["User / Client"] --> G["Gateway + Authentication"]
    G --> S["Domain Service + Authorization"]
    S --> DB[("Business DB + Audit Outbox")]
    DB --> P["Trusted Publisher"]
    P --> C["Authenticated Audit Collector"]
    C --> A[("Protected Audit Store")]
    A --> Q["Read-only Audit Search / RBAC"]
    Q --> I["Investigator"]
    A --> V["Integrity / Gap Verification"]
    V --> K["Independent Checkpoint"]
```

| Ranh giới | Điều cần kiểm tra |
|---|---|
| Client → Gateway | Không tin actor, tenant, role hoặc correlation như nguồn cấp quyền |
| Gateway → Domain service | Token đúng audience, principal tin cậy, action/resource được kiểm tra ở service sở hữu |
| Service → DB/outbox | Audit cho thao tác đã commit được ghi cùng transaction; error/denial theo đường riêng |
| Publisher → Collector | Workload identity, TLS/mTLS khi phù hợp, event schema, nguồn hợp lệ, giới hạn kích thước |
| Collector → Store | Chỉ append, dedupe, bảo vệ retention/integrity, kiểm tra gap và lỗi ghi |
| Store → Người điều tra | Phân quyền đọc theo scope, tenant, case và độ nhạy cảm; audit chính hành vi tra cứu |

### 11.1. Outbox cho thay đổi có audit bắt buộc

Nếu nghiệp vụ thay đổi state trong DB và cần chứng minh commit, mô hình điển hình:

```sql
BEGIN;

UPDATE role_bindings
SET role_id = :new_role_id,
    version = version + 1
WHERE id = :binding_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version;

-- Nếu UPDATE không ảnh hưởng đúng một dòng: ROLLBACK.
-- Chỉ sau khi xác nhận cập nhật hợp lệ:
INSERT INTO audit_outbox
  (event_id, event_name, actor_id, resource_id, resource_version,
   decision_id, outcome, occurred_at)
VALUES
  (:event_id, 'iam.role.granted', :verified_actor_id,
   :binding_id, :next_version, :decision_id,
   'COMMITTED', CURRENT_TIMESTAMP);

COMMIT;
```

Đây là mã SQL **minh họa**, không thể chạy độc lập: application phải kiểm tra số dòng cập nhật, tính hợp lệ của role/scope, authorization, xử lý transaction và dedup/idempotency. Quan trọng là một lỗi ghi outbox bắt buộc làm transaction rollback, **không cho phép commit thay đổi đặc quyền rồi âm thầm bỏ audit**.

Publisher có thể gửi event sau commit, retry khi collector lỗi và consumer xử lý idempotent. Nếu đã ghi outbox nhưng chưa gửi tới kho tập trung, hệ thống cần theo dõi **backlog/độ trễ** và có quy tắc khi backlog đầy. Outbox bền vững không có nghĩa sự kiện đã được lưu ở kho kiểm toán cuối cùng.

### 11.2. Denied event và failed attempt

Một lệnh bị từ chối thường **không có transaction nghiệp vụ được commit**; event denial phải được phát bằng đường audit riêng đã được bảo vệ. Không ghi denial vào transaction rồi rollback tất cả và tưởng rằng event vẫn còn. Với khối lượng denial cao, chọn cơ chế giới hạn/tổng hợp phù hợp, đồng thời giữ bằng chứng bắt buộc theo chính sách.

## 12. Khi nào được sampling hoặc tổng hợp?

Không thể dùng một chiến lược sampling cho mọi sự kiện.

| Loại dữ liệu | Chiến lược tham khảo | Điều kiện quan trọng |
|---|---|---|
| Thay đổi IAM/khóa/backup/control plane mức A | Ghi từng event, không sampling | Có bảo đảm bền vững, kiểm tra gap và phản ứng khi thất bại |
| Thao tác export/xóa/duyệt nhạy cảm mức A | Ghi từng quyết định/commit cần chứng minh | Phân biệt job accepted/completed, bảo vệ provenance |
| Truy cập dữ liệu nhạy cảm mức B | Ghi từng truy cập hoặc tổng hợp theo policy | Không làm mất khả năng quy trách nhiệm theo yêu cầu |
| Login failure/denial hàng loạt | Có thể kết hợp sự kiện trọng yếu, counter, windowed aggregation | Không để flood làm sập audit; giữ thông tin đủ điều tra |
| Cache hit, timing, heartbeat mức C | Metric, sampling trace/log | Không quảng bá dữ liệu lấy mẫu là audit đầy đủ |

Đừng dùng **số dòng log ít hơn** làm bằng chứng đã kiểm soát sự kiện tốt. Với aggregation, cần biết cửa sổ thời gian, khóa nhóm, nguồn, số lượng, giới hạn mất dữ liệu và cách đối soát. Với A bắt buộc, nếu dùng batching để vận chuyển vẫn phải giữ **mỗi event riêng có thể truy xuất**, không thay bằng một counter tổng.

## 13. Vấn đề đặc biệt với hệ thống đa tenant và phân tán

### 13.1. Tenant và delegation

Một admin tenant A không được đọc audit của tenant B chỉ vì có quyền quản trị trong ứng dụng. Audit event cần giữ tenant/resource scope từ nguồn tin cậy để cả quá trình tạo, lưu và truy vấn đều phân tách đúng.

Khi support agent thao tác thay mặt khách:

```json
{
  "event_name": "support.impersonated_access",
  "actor": "support-agent:17",
  "acting_as": "customer:81",
  "delegation_reference": "case:SC-90",
  "tenant_id": "alpha",
  "resource": "customer:81",
  "action": "customer.profile.read",
  "outcome": "PERFORMED"
}
```

Nếu chỉ ghi `customer:81`, audit quy trách nhiệm nhầm cho khách hàng. Trường delegation chỉ đáng tin khi xác thực quyền hỗ trợ, thời hạn và tham chiếu phê duyệt tại server.

### 13.2. Message retry và thứ tự sự kiện

Một worker nhận cùng event hai lần từ queue có thể ghi hai “attempt” nhưng chỉ được tạo một “business effect” nếu idempotency đúng. Giữ:

- `command_id`: hành động được khởi xướng.
- `event_id`: sự kiện nghiệp vụ được phát.
- `job_id`: công việc bất đồng bộ.
- `causation_id`: lệnh/sự kiện trực tiếp tạo bước tiếp.
- `aggregate_version`: thứ tự commit theo đối tượng.
- `attempt_id`: từng lần xử lý worker, nếu cần điều tra.

Không suy luận nhân quả chỉ từ timestamp vì clock skew, retry và event đến trễ. Nếu kết quả bên thứ ba chưa xác nhận, ghi trạng thái chờ và phát event hoàn tất khi có chứng cứ hợp lệ, thay vì thông báo thành công từ bước gửi request.

## 14. Tính toàn vẹn, tính đầy đủ và khả năng đối soát

Mỗi event bắt buộc cần:

- **Nguồn gốc đáng tin:** chỉ service được phép phát loại event tương ứng, danh tính workload được xác thực.
- **Tính toàn vẹn:** storage có quyền sửa/xóa hạn chế; tamper-evident hash/signature hoặc log bất biến theo threat model.
- **Tính đầy đủ:** sequence/outbox offset/gap detection, so khớp bản ghi nghiệp vụ và số sự kiện cần có.
- **Khả năng phục hồi:** backup, retention, replay idempotent và quyền truy vấn khi production gặp sự cố.
- **Độ chính xác:** outcome phản ánh commit/side effect thực, không chỉ request/response thành công.

**Tamper-evident không có nghĩa không thể bị sửa**. Hash chain chỉ hữu ích khi có checkpoint/neo đối chiếu được bảo vệ độc lập; nếu producer đã bị chiếm, nó vẫn có thể phát một event không đúng sự thật ngay từ đầu. Đối soát nhiều nguồn (DB history, IAM, provider, object storage) là lớp phòng vệ bổ sung.

### 14.1. Đối soát sự kiện bắt buộc

Ví dụ mỗi lần commit `role_binding.version` tăng phải có một event audit tương ứng.

```text
Business transaction:
  binding_id = "binding-73"
  version    = 4
  actor_id   = "user:administrator-17"

Required audit event:
  event_name       = "iam.role.granted"
  resource_id      = "binding-73"
  resource_version = 4

Reconciliation:
  missing event for committed binding version? -> alert and investigate
  duplicate event ID? -> dedupe delivery, preserve attempt telemetry
  audit event without matching commit? -> investigate outcome/provenance
```

Mỗi hệ thống phải quyết định nguồn nào là authority cho version và commit; reconciliation không nên coi mọi event đến trễ là giả. Cần cửa sổ thời gian, độ trễ chấp nhận, chính sách retry và tín hiệu khi vượt ngưỡng.

## 15. Khi ghi audit thất bại: fail safe theo hành động

Nếu collector hoặc storage đầy, hệ thống phải biết **sự kiện nào bắt buộc phải có trước khi tiếp tục**:

| Tình huống | Hành vi đề xuất |
|---|---|
| Cấp quyền admin, đổi khóa, xóa backup mà audit bền vững là điều kiện bắt buộc | Từ chối/không commit nếu không thể ghi bằng chứng bắt buộc |
| Thay đổi nghiệp vụ quan trọng có outbox trong transaction | Có thể commit khi audit intent đã được ghi bền vững; queue/collector gửi lại sau |
| Export dữ liệu nhạy cảm mà không đáp ứng nghĩa vụ audit | Không phát hành hoặc không cho tải cho đến khi đáp ứng kiểm soát theo policy |
| Đăng nhập thất bại hàng loạt | Dùng cơ chế chống flood, rate limit và tổng hợp có kiểm soát; tránh cạn disk/CPU |
| Log debug hoặc trace lấy mẫu | Có thể bỏ bớt/suy giảm theo chính sách, không làm nghẽn luồng nghiệp vụ thiết yếu |

Khi outbox bắt buộc đầy, cần phản hồi lỗi hạ tầng phù hợp, không hiển thị như thể user không có quyền. Nếu service hạ tầng audit lỗi, cũng không được **mặc định bỏ qua mọi yêu cầu audit** để giữ tính sẵn sàng. Chính sách cần cân bằng theo loại hành động, ghi rõ trước sự cố và kiểm thử.

## 16. Bài tập tình huống: tính năng xuất hồ sơ khách hàng

**Bối cảnh:** nền tảng hỗ trợ khách hàng cho phép nhân viên xem ticket trong tenant mình. Một tính năng mới cho phép xuất CSV; backend tạo job nền, ghi file vào object storage và trả liên kết tải ngắn hạn. Nhân viên quản trị có thể cấp quyền `tickets.export` cho đồng nghiệp.

Hãy xác định **những sự kiện cần audit** để trả lời:

1. Ai đã cấp quyền export, cho ai, thuộc tenant nào, có phê duyệt không?
2. Ai đã yêu cầu export? Những cột và bản ghi nào thuộc phạm vi được duyệt?
3. Job được nhận, thực thi và tạo file thành công ở thời điểm nào?
4. Ai đã **thực sự tải** file, bằng đường proxy hay signed URL?
5. Nếu job thất bại và retry ba lần, số lần dữ liệu bị xuất và số lần thao tác là bao nhiêu?
6. Nếu một user tenant A thử export tenant B, có bằng chứng từ chối không?
7. Nếu audit storage lỗi khi ai đó cố cấp quyền export, hành động có được thực hiện không?

### 16.1. Một phương án chọn event

| Event | Trigger và nguồn bằng chứng | Mức ưu tiên tham khảo |
|---|---|---|
| `iam.permission.granted` | Commit quyền `tickets.export` và approval/scope | A |
| `data.export.attempted` | Caller đã xác thực xin export, phạm vi chuẩn hóa | B |
| `data.export.denied` | PEP/PDP từ chối theo quyền/tenant/purpose | A/B tùy dữ liệu |
| `data.export.job_accepted` | Job được lưu bền vững trước trả `202` | A/B |
| `data.export.completed` | Worker xác nhận file đúng scope đã ghi vào private store | A/B |
| `data.export.failed` | Worker dừng mà không có file được công bố | B |
| `data.export.downloaded` | Proxy/storage có bằng chứng file được truy cập | A/B |
| `data.export.revoked` / `expired` | Tệp hoặc quyền tải bị thu hồi/hết hạn | B |
| `audit.storage.failure_detected` | Phát hiện thiếu capacity/khả năng ghi audit | A với control plane |

Danh sách có thể điều chỉnh theo rủi ro. Mỗi event cần actor, executing workload, tenant, dataset/job ID, decision/outcome, correlation/causation và thời điểm. **Không lưu nội dung CSV hoặc raw signed URL**.

### 16.2. Ma trận kiểm thử tối thiểu

| Ca kiểm thử | Đầu vào / tình huống | Kỳ vọng audit |
|---|---|---|
| Cấp role thành công | Admin có quyền cấp `tickets.export` | Có event sau commit, role/scope trước-sau đúng |
| Cấp role bị từ chối | User thường thử cấp role | Denial đủ actor/action, không có event commit |
| Client giả actor | Body có `actor_id=admin` | Event dùng principal server xác thực |
| Tenant khác | User tenant A yêu cầu xuất B | Denial theo policy, không có file B |
| Đọc trang công khai | GET trang sản phẩm public | Không phát audit A không cần thiết, telemetry có thể được lấy mẫu |
| Export được nhận | API trả `202`, job vẫn đang chờ | `job_accepted`, chưa có `completed` |
| Export thành công | Worker hoàn tất ghi object | `completed` có scope, số hàng/byte và job ID |
| Export thất bại | Job lỗi giữa chừng | `failed`, không có `completed` giả |
| Download thực | User tải qua proxy | Event chỉ khi nguồn tải xác nhận giao tệp theo định nghĩa |
| Signed URL chỉ được cấp | Chưa có request tới object storage | Có event phát link nếu cần, **không** ghi downloaded |
| Retry job | Message chuyển 3 lần | Phân biệt attempt và một business effect hợp lệ |
| Audit DB rollback | UPDATE và outbox cùng transaction lỗi | Không có thay đổi IAM mà thiếu event bắt buộc |
| Audit collector down | Outbox còn capacity | Ghi bền vững và gửi lại; theo dõi lag |
| Outbox đầy | Không còn khả năng ghi audit cấp quyền | Từ chối thay đổi đặc quyền |
| Log injection | Giá trị do user gửi chứa newline/JSON | Không làm giả cấu trúc event khác |
| Secret trong body | Request có cookie/token/password | Không có credential thô trong audit |
| Audit chéo tenant | Investigator A tìm event B | Bị từ chối, không lộ metadata B |
| Producer phát event giả | Workload không được phép phát `iam.role.granted` | Collector từ chối/đánh dấu nguồn không đáng tin |
| Event thiếu trường | Không có resource ID hoặc outcome bắt buộc | Schema validation phát hiện lỗi |
| Lệch đồng hồ | Worker chậm và sự kiện đến muộn | Dùng resource version/causation, không suy sai thứ tự |
| Bản ghi thiếu audit | Có commit thay role mà không có event | Reconciliation phát hiện và cảnh báo |
| Thay retention audit | Admin sửa chính sách lưu trữ | Audit riêng, version/phê duyệt rõ |

### 16.3. Câu hỏi review kiến trúc

- Sự kiện nào đang **bắt buộc nhưng chỉ tồn tại trong debug log**?
- Có event nào đặt tên “success” trước khi DB commit hoặc hệ thống ngoài xác nhận không?
- Một hành động nhạy cảm diễn ra qua API, background job hoặc đường admin khác có phát **cùng loại bằng chứng** không?
- Actor, tenant, resource và role đến từ nguồn có thẩm quyền hay dữ liệu client tự khai?
- Làm sao chứng minh không có lỗ hổng theo thời gian giữa **change committed** và **audit persisted**?
- Có cách phân biệt một job bị retry 5 lần với 5 lần xuất dữ liệu thật không?
- Khi không ghi được audit, hoạt động nào bị từ chối; hoạt động nào được phép suy giảm, và vì sao?
- Bằng chứng có đủ để truy nguyên mà không lưu secret hoặc toàn bộ dữ liệu nhạy cảm không?

## 17. Checklist trước triển khai

- [ ] Có inventory các tài sản và hành động nhạy cảm: authentication, IAM, secret, data access/export/delete, transaction và control plane.
- [ ] Đã xác định các sự kiện **attempt, deny, permit, commit, async completion và failure** cần ghi theo rủi ro.
- [ ] Danh mục audit có event name, trigger, owner, schema, retention, priority và hành vi khi thất bại.
- [ ] Event bắt buộc không bị sampling như telemetry; các trường hợp tổng hợp có quy tắc và bằng chứng phù hợp.
- [ ] Nguồn tạo event biết **kết quả thật**; event commit gắn với transaction/outbox hoặc bằng chứng có thẩm quyền.
- [ ] Actor, workload, delegation, tenant và resource được lấy từ nguồn tin cậy, không tin client tự khai.
- [ ] Có correlation/causation, job/event ID và resource version để liên kết xử lý bất đồng bộ/retry.
- [ ] Audit không ghi raw token, cookie, private key, mật khẩu, OTP, presigned URL và dữ liệu quá mức cần thiết.
- [ ] Có schema validation, version, field allowlist, chống injection và giới hạn kích thước event.
- [ ] Producer, collector, storage và audit search có IAM tối thiểu; phân tách quyền sửa/xóa/retention.
- [ ] Có monitoring lag, backlog, gap, duplicate, integrity verification và đối soát với state nghiệp vụ.
- [ ] Có chính sách fail safe theo nhóm sự kiện bắt buộc, không để audit dependency thành cửa hậu bỏ kiểm soát.
- [ ] Đã kiểm thử denial, rollback, retry, đồng thời, multi-tenant, logging outage, tamper và khôi phục.
- [ ] Quy trình review feature mới bắt buộc đánh giá tác động tới audit event catalog.

## Ghi nhớ

**Xác định sự kiện cần audit** là quyết định thiết kế về **điều gì bắt buộc phải chứng minh sau này**. Hãy bắt đầu từ tài sản, quyền lực của hành động, khả năng lạm dụng và câu hỏi điều tra; sau đó chọn đúng event, đúng điểm phát, đúng kết quả và mức dữ liệu tối thiểu. Audit mạnh không phải là ghi mọi request mà là **không bỏ sót sự kiện có ý nghĩa, không ghi thành công giả và không để dấu vết bị vô hiệu hóa hoặc sửa đổi dễ dàng**. Khi mỗi chức năng quan trọng có event contract, chủ sở hữu, bảo vệ theo vòng đời và kiểm thử đầy đủ, hệ thống mới đạt được trách nhiệm giải trình thực chất trong thiết kế an toàn.
