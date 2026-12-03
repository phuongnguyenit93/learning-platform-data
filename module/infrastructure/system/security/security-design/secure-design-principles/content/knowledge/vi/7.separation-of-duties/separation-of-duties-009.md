# Đánh đổi giữa phân quyền và usability

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **phân tách nhiệm vụ** (*separation of duties — SoD*) và **đặc quyền tối thiểu** (*least privilege*) giúp giảm sai sót, lạm dụng quyền và gian lận, nhưng có thể làm tăng thao tác hoặc thời gian chờ của người dùng.
2. Phân biệt giới hạn quyền theo vai trò với ràng buộc **không tự phê duyệt hành động do chính mình đề xuất**; nhận diện các tổ hợp quyền xung đột.
3. Chọn mức kiểm soát phù hợp với rủi ro, giá trị tài sản và khả năng vận hành thay vì áp dụng mọi yêu cầu phê duyệt cho mọi thao tác.
4. Thiết kế luồng phê duyệt hai người, phân quyền theo phạm vi, cấp quyền đúng lúc (*just-in-time — JIT*) và quyền khẩn cấp có kiểm soát để giảm ma sát sử dụng mà vẫn giữ bất biến bảo mật.
5. Đo lường tác động đến trải nghiệm và hiệu quả kiểm soát, xây dựng bộ kiểm thử và ghi lại đánh đổi trong quyết định kiến trúc trước khi triển khai.

## 1. Vì sao bảo mật và tính dễ sử dụng có thể xung đột?

Giả sử một doanh nghiệp cần chi tiền hoàn trả cho nhà cung cấp. Nếu một nhân viên có thể **tạo nhà cung cấp, thay đổi tài khoản ngân hàng, lập lệnh chuyển tiền và tự phê duyệt**, công việc diễn ra nhanh nhưng một tài khoản bị chiếm quyền hoặc một người có ý định gian lận có thể tạo thiệt hại lớn.

Doanh nghiệp vì thế chia các bước: người đề xuất tạo yêu cầu, người phê duyệt độc lập kiểm tra và chấp thuận, còn hệ thống thanh toán chỉ thực thi yêu cầu đã đủ điều kiện. Thiết kế này giúp ngăn một chủ thể tự hoàn thành cả chuỗi hành động rủi ro, nhưng phát sinh những câu hỏi vận hành:

- Người phê duyệt không trực tuyến thì yêu cầu xử lý thế nào?
- Có phải mọi khoản thanh toán nhỏ đều cần chờ hai người?
- Người dùng phải đăng nhập lại hoặc nhập thêm mã nhiều lần có dẫn đến làm việc ngoài hệ thống không?
- Một nhóm ít nhân sự có đủ người để tách vai trò không?
- Khi phải khôi phục dịch vụ gấp, ai được phép thao tác và ai kiểm tra sau đó?

Đây là **đánh đổi giữa mức bảo vệ và khả năng sử dụng thực tế** (*usability*): số bước, thời gian hoàn thành, độ dễ hiểu, khả năng phục hồi khi người phê duyệt vắng mặt và rủi ro người dùng tìm cách đi vòng quy trình.

Mục tiêu thiết kế không phải tối đa hóa số cửa phê duyệt. Mục tiêu là **ngăn đúng các chuỗi hành động nguy hiểm** bằng số bước cần thiết, có lý do rõ ràng và có khả năng kiểm chứng.

## 2. Phân biệt các khái niệm cốt lõi

| Khái niệm | Câu hỏi chính | Ví dụ | Ảnh hưởng đến usability |
|---|---|---|---|
| **Đặc quyền tối thiểu** | Chủ thể chỉ cần được làm gì? | Nhân viên hỗ trợ xem trạng thái thanh toán nhưng không sửa số tài khoản. | Giảm nút/chức năng hiển thị; đôi khi cần xin quyền bổ sung. |
| **Phân tách nhiệm vụ (SoD)** | Những bước nào không được do cùng một chủ thể hoàn tất? | Người tạo yêu cầu không được tự phê duyệt yêu cầu đó. | Thêm người, bước và độ trễ phối hợp. |
| **Xác thực mạnh** | Có đủ bằng chứng ai đang thực hiện? | MFA hoặc xác thực bổ sung trước khi phê duyệt giao dịch nhạy cảm. | Thêm thao tác; có thể thiết kế kích hoạt theo rủi ro. |
| **Phê duyệt độc lập** | Người thứ hai có kiểm tra thực chất không? | Người phê duyệt nhìn thấy đối tượng, số tiền và phần thay đổi cần chấp nhận. | Thêm thời gian đọc/đánh giá; giảm lỗi phê duyệt mù. |
| **Cấp quyền tạm thời (JIT)** | Quyền có cần tồn tại liên tục không? | Quyền thay cấu hình production cấp trong cửa sổ bảo trì có thời hạn. | Có bước xin quyền nhưng tránh duy trì quyền rộng vô hạn. |
| **Audit** | Có thể xác minh ai đã làm gì, khi nào và theo cơ sở nào? | Ghi người đề xuất, người duyệt, phiên bản yêu cầu, kết quả. | Cần hệ thống ghi nhận đáng tin; nên hạn chế nhập liệu trùng. |

**SoD khác RBAC thuần túy.** Một hệ thống có hai vai trò `requester` và `approver` vẫn chưa thực thi SoD nếu cùng một người có cả hai vai trò và được tự phê duyệt. Ngược lại, một người có thể sở hữu hai vai trò trong những ngữ cảnh khác nhau mà vẫn an toàn nếu hệ thống áp dụng ràng buộc cụ thể đối với từng giao dịch.

### SoD tĩnh và SoD động

**Static Separation of Duties (SSoD)** đặt ràng buộc ngay khi **gán vai trò**. Ví dụ tài khoản không thể đồng thời được gán vai trò `payment_creator` và `payment_approver`. Cách này dễ kiểm tra và kiểm toán nhưng thiếu linh hoạt với nhóm nhỏ hoặc nhân sự kiêm nhiệm.

**Dynamic Separation of Duties (DSoD)** cho phép một người có thể có nhiều vai trò nhưng hạn chế **kết hợp vai trò/hành động trong cùng phiên hoặc cùng giao dịch**. Ví dụ một người có thể tạo yêu cầu A và phê duyệt yêu cầu B của đồng nghiệp, nhưng không bao giờ phê duyệt yêu cầu do chính mình tạo. Kiểm soát động thường linh hoạt hơn nhưng yêu cầu backend lưu danh tính tác giả, ngữ cảnh tài nguyên, trạng thái và kiểm tra nhất quán ở mọi đường xử lý.

| Tiêu chí | SoD tĩnh | SoD động |
|---|---|---|
| Đơn vị áp dụng | Tổ hợp vai trò đã cấp cho danh tính | Hành động, giao dịch, phiên hoặc tài nguyên cụ thể |
| Điểm mạnh | Quy tắc đơn giản; khó có tổ hợp quyền xung đột ngay từ lúc cấp quyền | Phù hợp nhóm kiêm nhiệm; giảm số vai trò riêng và tránh chặn công việc hợp lệ |
| Hạn chế | Dễ gây thiếu người thay thế; nhiều vai trò và tài khoản | Cần lưu ngữ cảnh và ngăn đường đi vòng, race condition, ủy quyền giả |
| Ví dụ | Không gán đồng thời quyền tạo và duyệt nhà cung cấp | Người tạo yêu cầu không thể duyệt chính yêu cầu đó |

Không có phương án mặc định đúng cho mọi chức năng. Cần xuất phát từ **chuỗi hành động có thể gây thiệt hại**, không chỉ từ danh sách chức danh.

## 3. Xác định tổ hợp quyền nguy hiểm (*toxic combinations*)

Một quyền riêng lẻ có thể hợp lý, nhưng kết hợp nhiều quyền tạo ra một đường lạm dụng.

| Chuỗi thao tác | Tổ hợp đáng lo | Tác động tiềm ẩn | Điểm nên tách |
|---|---|---|---|
| Quản lý nhà cung cấp | Tạo nhà cung cấp + sửa tài khoản nhận tiền + duyệt thanh toán | Chuyển tiền sang tài khoản giả | Tách người cập nhật thông tin nhận tiền và người phê duyệt chi; thêm xác minh thay đổi tài khoản |
| Triển khai phần mềm | Sửa mã + tự duyệt PR + triển khai production + tắt cảnh báo | Đưa thay đổi gây hại mà không có kiểm tra độc lập | Review của người khác; phê duyệt triển khai theo rủi ro; kiểm soát quyền thay cảnh báo |
| Quản lý danh tính | Cấp quyền quản trị + tự duyệt + xóa audit | Tạo quyền cao rồi che dấu | Phê duyệt độc lập, audit được bảo vệ và giới hạn quyền thay đổi policy |
| Quản lý khóa | Tạo/xuất khóa + tự cấp quyền sử dụng + xóa nhật ký | Lộ hoặc sử dụng khóa không bị phát hiện | Tách kiểm soát khóa, giới hạn hành động và giám sát |
| Dữ liệu khách hàng | Xuất dữ liệu hàng loạt + đổi chính sách chia sẻ + cấp URL public | Rò rỉ dữ liệu quy mô lớn | Quyền xuất theo phạm vi, xem lại nội dung và chính sách chia sẻ riêng |

Các dòng trên là kịch bản phân tích rủi ro, không phải một quy định rằng luôn cần đúng hai người. Có chức năng nên bị cấm hoàn toàn, có chức năng cần nhiều mức phê duyệt, còn một số thao tác nguy cơ thấp có thể được tự động hóa dưới chính sách được duyệt trước.

### Đánh giá chuỗi quyền từ góc nhìn kẻ tấn công

Giả sử một tài khoản `operator` bị lộ. Hãy hỏi: “Với **tất cả quyền đang có**, tài khoản đó có thể đi từ điểm bắt đầu đến hậu quả nào mà không cần bước kiểm tra độc lập?” Câu hỏi này phải bao gồm quyền trên API, console quản trị, pipeline CI/CD, kho secret, database, queue, bản sao dữ liệu và cơ chế thay đổi chính sách.

**Ranh giới tin cậy** có thể nằm giữa người đề xuất và người phê duyệt, giữa dịch vụ workflow và hệ thống thực thi, hoặc giữa nhóm vận hành và hạ tầng bảo vệ audit. Không được xem một màn hình phê duyệt là lớp độc lập nếu người đề xuất có quyền sửa database đánh dấu `approved` hoặc sửa mã pipeline bỏ qua bước kiểm tra.

## 4. Phân tích mức rủi ro để chọn mức ma sát phù hợp

Các thao tác không có mức rủi ro như nhau. Để tránh tạo quy trình cồng kềnh, phân loại theo **ảnh hưởng**, **khả năng khôi phục**, **phạm vi dữ liệu**, **khả năng lạm dụng** và **thời gian phải phản ứng**.

| Tình huống | Đặc điểm | Mẫu kiểm soát có thể cân nhắc |
|---|---|---|
| Xem dashboard thông thường | Chỉ đọc dữ liệu đã được cấp; tác động hạn chế | Tự phục vụ sau xác thực và phân quyền; không cần người thứ hai |
| Sửa mô tả đơn hàng chưa chốt | Có thể hoàn tác; phạm vi hẹp | Quyền theo đối tượng, xác nhận thao tác, log; có thể không cần duyệt |
| Đổi thông tin nhận tiền | Có thể dẫn đến thất thoát; cần xác minh nguồn nhận | Kiểm tra bổ sung, thông báo thay đổi và duyệt độc lập nếu rủi ro yêu cầu |
| Xuất nhiều dữ liệu cá nhân | Khó thu hồi sau khi đã tải; phạm vi lớn | Giới hạn phạm vi, duyệt theo rủi ro, hạn chế URL, audit bắt buộc |
| Cấp quyền quản trị toàn hệ thống | Quyền rộng, ảnh hưởng nhiều thành phần | JIT, xác thực mạnh, hai người khi cần, TTL và giám sát |
| Khôi phục khẩn cấp sau sự cố | Chậm xử lý gây gián đoạn nhưng quyền khẩn cấp cũng nguy hiểm | Luồng break-glass giới hạn, ghi dấu ngay, hậu kiểm độc lập |

Các tiêu chí này nên gắn với một **mô hình rủi ro của tổ chức**, không biến thành ngưỡng tiền hay số lần phê duyệt được chọn tùy tiện. Mức phê duyệt phải phản ánh chính sách đã được thông qua và được kiểm thử theo ngưỡng.

### Ma trận quyết định thiết kế

| Mức rủi ro dự kiến | Điểm kiểm soát | Cách giảm phiền hà |
|---|---|---|
| Thấp, dễ đảo ngược | Phân quyền theo vai trò/tài nguyên, log và xác nhận hợp lý | Cho phép tự phục vụ, giao diện rõ ràng, không yêu cầu duyệt lặp |
| Trung bình, có tác động giới hạn | Xác thực bổ sung hoặc duyệt theo điều kiện, giới hạn phạm vi và thời gian | Hiển thị chính xác thay đổi, dùng người duyệt phù hợp, thông báo theo ngữ cảnh |
| Cao, khó đảo ngược | Đề xuất–duyệt độc lập, bằng chứng bất biến, quyền thực thi giới hạn, audit | Tự động kiểm tra điều kiện thường quy, chỉ đưa ngoại lệ cần người xem |
| Khẩn cấp | Quyền tạm thời theo tình huống, xác thực mạnh, cảnh báo và hậu kiểm | Luồng thao tác ngắn, có thời hạn, không tạo tài khoản toàn quyền cố định |

**Phê duyệt hiệu quả phải giảm rủi ro cụ thể.** Nếu người duyệt không có đủ dữ liệu, không hiểu tác động hoặc luôn bấm “Approve” mà không xem, tăng số lần phê duyệt có thể chỉ tăng thời gian chờ.

## 5. So sánh ba thiết kế cho một quy trình

Ví dụ nghiệp vụ: một nhân viên đề xuất thay đổi tài khoản thanh toán của nhà cung cấp.

| Thiết kế | Trải nghiệm | Lợi ích bảo mật | Rủi ro/giới hạn |
|---|---|---|---|
| **A. Một người làm tất cả** | Hoàn thành nhanh, không chờ duyệt | Ít kiểm soát bổ sung | Một tài khoản bị lộ hoặc người nội bộ lạm dụng có thể tự thực hiện toàn bộ chuỗi |
| **B. Hai người duyệt tất cả thao tác** | Nhiều bước, người dùng phải chờ kể cả thay đổi nhỏ | Tách quyết định khỏi người tạo; dễ diễn giải | Nghẽn khi vắng người; dễ phê duyệt hình thức, người dùng tìm đường đi vòng |
| **C. SoD theo rủi ro và giao dịch** | Đường thường quy tự động nếu an toàn; thay đổi nhạy cảm có duyệt độc lập | Ràng buộc đúng giao dịch, giảm tắc nghẽn nếu chính sách và dữ liệu tốt | Logic và kiểm thử phức tạp hơn; cần kiểm soát quyền đổi ngưỡng/chính sách |

Lựa chọn C thường đáng cân nhắc khi có thể phân loại rủi ro đáng tin, nhưng **không được giảm mức kiểm soát bằng cách cho phép người đề xuất sửa trường rủi ro do client gửi**. Ngưỡng, chính sách và thuộc tính đánh giá phải được tính/xác minh ở phía máy chủ, lưu vết phiên bản và bảo vệ quyền cập nhật.

## 6. Luồng maker–checker có ít ma sát nhưng vẫn độc lập

Một quy trình phê duyệt thường dùng mô hình **maker–checker**: một người tạo đề xuất, người khác kiểm tra và chấp thuận. Với thay đổi nhạy cảm:

```mermaid
flowchart TD
    A["Maker tạo yêu cầu"] --> B["Server xác thực, kiểm tra quyền và phạm vi"]
    B --> C["Đóng băng payload/phiên bản, đánh giá rủi ro"]
    C --> D{"Có cần duyệt độc lập?"}
    D -- "Không, chính sách cho phép" --> E["Bộ thực thi kiểm tra lại điều kiện"]
    D -- "Có" --> F["Checker nhận bản tóm tắt thay đổi"]
    F --> G{"Checker hợp lệ, khác maker, quyền còn hiệu lực?"}
    G -- "Không" --> X["Từ chối / yêu cầu người duyệt hợp lệ"]
    G -- "Có" --> H["Ghi duyệt gắn payload và version"]
    H --> E
    E --> I{"Phiên bản và quyền còn hợp lệ?"}
    I -- "Không" --> X
    I -- "Có" --> J["Thực thi nguyên tử hoặc qua workflow an toàn"]
    J --> K["Audit kết quả, thông báo"]
```

Thiết kế một trải nghiệm tốt có thể áp dụng:

- **Một biểu mẫu đề xuất duy nhất**, thu thập đủ thông tin ngay lần đầu; tự điền dữ liệu không nhạy cảm và báo lỗi trước khi gửi duyệt.
- **Hiển thị bản so sánh trước/sau** cho checker: tài nguyên nào, thay đổi cụ thể, phạm vi, mức ảnh hưởng và bằng chứng.
- **Thông báo theo ngữ cảnh**, đưa người duyệt đến đúng yêu cầu và hành động cần thực hiện, tránh yêu cầu tìm qua nhiều màn hình.
- **Định tuyến đến người duyệt đủ quyền và không xung đột** dựa trên vai trò, phạm vi, trạng thái trực tuyến và chính sách ủy quyền.
- **Cho phép từ chối kèm lý do hoặc yêu cầu chỉnh sửa**, nhưng sửa payload phải khiến phê duyệt cũ không còn hiệu lực.
- **Giữ trạng thái minh bạch**: người đề xuất biết đang chờ ai/nhóm nào, bước còn thiếu, thời hạn và lý do bị trả lại.

Những lựa chọn này cải thiện usability trong khi giữ ranh giới bảo mật. Chúng không thể thay thế điều kiện server xác định **ai được làm gì đối với yêu cầu nào**.

### Bất biến của quy trình

Với một yêu cầu thay đổi `request_id`:

1. **Maker không thể tự checker:** `approver_principal_id != creator_principal_id` theo định danh đáng tin cậy; phải chú ý cùng một người dùng nhiều tài khoản.
2. **Checker có quyền đúng phạm vi:** quyền phê duyệt phải áp dụng cho loại hành động, tổ chức/tenant và giới hạn liên quan.
3. **Phê duyệt gắn đúng nội dung:** checker đã duyệt payload và version nào thì hệ thống chỉ được thực thi nội dung đó; thay đổi có ý nghĩa phải yêu cầu duyệt lại.
4. **Quyền vẫn hợp lệ tại điểm thực thi:** hệ thống xử lý thu hồi quyền, hết hạn phê duyệt và thay đổi trạng thái theo chính sách.
5. **Không bỏ qua trạng thái:** chỉ yêu cầu đã đáp ứng điều kiện mới được chuyển sang `APPROVED` và thực thi.
6. **Có audit đáng tin:** ghi định danh chủ thể, hành động, phiên bản, thời điểm và kết quả, nhưng không ghi secret hoặc dữ liệu nhạy cảm không cần thiết.

**Không dùng mỗi một trường `approved: true` trong request từ client làm bằng chứng phê duyệt.** Quyết định phải được kiểm tra và lưu ở backend hoặc workflow engine đáng tin cậy.

## 7. Ví dụ minh họa phân quyền tại backend

Ví dụ Python dưới đây minh họa phần **kiểm tra điều kiện phê duyệt**. Hệ thống thật phải lấy `Principal` từ phiên đã xác thực và truy vấn `ChangeRequest` từ kho dữ liệu có kiểm soát, không nhận nguyên dạng object do client tự gửi.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Principal:
    principal_id: str
    tenant_id: str
    permissions: frozenset[str]
    authenticated: bool


@dataclass(frozen=True)
class ChangeRequest:
    request_id: str
    tenant_id: str
    creator_id: str
    status: str
    expires_at: datetime
    payload_version: int


def may_approve(
    actor: Principal,
    request: ChangeRequest,
    now: datetime,
) -> bool:
    if not actor.authenticated:
        return False
    if not actor.principal_id or actor.principal_id == request.creator_id:
        return False
    if actor.tenant_id != request.tenant_id:
        return False
    if "vendor:bank-change:approve" not in actor.permissions:
        return False
    if request.status != "PENDING" or now >= request.expires_at:
        return False
    return True
```

Đoạn mã này chỉ là **predicate** kiểm tra điều kiện cơ bản, chưa cập nhật trạng thái hay thực hiện thay đổi. Nó không thay thế kiểm tra danh tính thực, kiểm tra quan hệ nhân sự, giới hạn giá trị/rủi ro, xác thực bổ sung và kiểm soát giao dịch đồng thời.

Các ca test nền tảng:

```python
from datetime import timedelta


def test_maker_cannot_approve_own_request():
    now = datetime.now(timezone.utc)
    maker = Principal(
        "alice", "tenant-a", frozenset({"vendor:bank-change:approve"}), True
    )
    request = ChangeRequest(
        "req-1", "tenant-a", "alice",
        "PENDING", now + timedelta(hours=1), 3
    )
    assert may_approve(maker, request, now) is False


def test_checker_must_match_tenant_and_permission():
    now = datetime.now(timezone.utc)
    request = ChangeRequest(
        "req-1", "tenant-a", "alice",
        "PENDING", now + timedelta(hours=1), 3
    )
    wrong_tenant = Principal(
        "bob", "tenant-b", frozenset({"vendor:bank-change:approve"}), True
    )
    no_permission = Principal("bob", "tenant-a", frozenset(), True)
    assert may_approve(wrong_tenant, request, now) is False
    assert may_approve(no_permission, request, now) is False


def test_valid_independent_checker():
    now = datetime.now(timezone.utc)
    checker = Principal(
        "bob", "tenant-a", frozenset({"vendor:bank-change:approve"}), True
    )
    request = ChangeRequest(
        "req-1", "tenant-a", "alice",
        "PENDING", now + timedelta(hours=1), 3
    )
    assert may_approve(checker, request, now) is True
```

### Phần quan trọng phải triển khai ở mức giao dịch

Trong hệ thống thực, hai checker có thể cùng click hoặc maker sửa nội dung đúng lúc checker chấp thuận. Vì vậy một hàm kiểm tra riêng lẻ **chưa đủ**:

- Khi lưu phê duyệt, backend phải kiểm tra lại quyền, trạng thái, `payload_version` và người đề xuất từ dữ liệu đáng tin cậy trong một **transaction/điều kiện cập nhật nguyên tử**.
- Dùng khóa hoặc điều kiện `WHERE status = 'PENDING' AND version = ...` phù hợp để ngăn hai request cùng chuyển trạng thái sai.
- Phê duyệt phải gắn với bản nội dung cụ thể (version hoặc digest); thay đổi thông tin tài khoản, số tiền hoặc phạm vi sau duyệt phải khiến phê duyệt cũ bị vô hiệu.
- Dịch vụ thực thi không được chỉ tin message có trường `approved=true`; nó phải kiểm tra trạng thái/phạm vi đã được hệ thống workflow chấp thuận, xử lý retry và idempotency.
- Khi nguồn policy hoặc kho trạng thái phê duyệt không khả dụng, **không thực hiện tác động nhạy cảm** theo nguyên tắc fail secure.

### Quy tắc “khác tài khoản” không phải lúc nào cũng “khác người”

Nếu cùng một người có tài khoản nhân viên và tài khoản quản trị, so sánh hai `principal_id` thô có thể chưa đủ. Hệ thống cần mô hình danh tính có thể xác định **cá nhân hoặc chủ thể độc lập** phù hợp chính sách, kể cả quan hệ tài khoản ủy quyền. Tách nhiệm vụ là về **sự độc lập trong quyền quyết định**, không chỉ khác chuỗi tên đăng nhập.

## 8. Giảm ma sát bằng quyền vừa đủ, cấp đúng lúc và tự động hóa

### 8.1. Cấp quyền có phạm vi (scoped authorization)

Thay vì quyền `admin` rộng, phân quyền cho những thao tác như `vendor:view`, `vendor:edit-bank`, `vendor:approve-bank-change`, có ràng buộc tenant và phạm vi tài nguyên. Người dùng nhìn thấy các hành động mình thực sự có thể làm, ít phải thử thao tác rồi nhận `403`.

Tuy nhiên, chia quyền quá nhỏ có thể tạo **role explosion**: quá nhiều nhóm và ngoại lệ khiến người quản trị lẫn người dùng khó hiểu. Có thể sử dụng vai trò nghiệp vụ dễ hiểu làm nền, kết hợp thuộc tính bối cảnh (ABAC) và chính sách tập trung cho những quyết định cần chi tiết.

### 8.2. Quyền đúng lúc (JIT) và quyền trong thời gian ngắn

Một kỹ sư đôi khi cần chạy thao tác production hiếm gặp. Cấp quyền quản trị vĩnh viễn giúp đỡ tốn thao tác nhưng tăng nguy cơ khi tài khoản bị lộ. JIT cấp quyền trong một khoảng thời gian và phạm vi cụ thể sau khi các điều kiện phê duyệt được đáp ứng.

Một thiết kế JIT hữu ích cần có:

- Định danh người yêu cầu, lý do, tài nguyên, quyền cần cấp và thời hạn.
- Kiểm tra xung đột SoD ở bước **yêu cầu, phê duyệt và sử dụng**.
- Thu hồi quyền hoặc làm hết hạn tự động; xác minh các token/phiên còn hiệu lực theo khả năng của nền tảng.
- Audit việc cấp quyền và những thao tác quan trọng trong cửa sổ đó.
- Khả năng tự phục vụ cho yêu cầu ít rủi ro, duyệt độc lập khi tác động lớn.

JIT có thể giảm quyền tồn tại lâu dài, nhưng **tăng sự phụ thuộc vào hệ thống phê duyệt và cấp phát quyền**. Cần thiết kế khi dịch vụ đó lỗi: không tự cấp quyền rộng làm fallback.

### 8.3. Tự động hóa kiểm tra điều kiện thường quy

Hệ thống có thể tự động xác minh schema, nguồn dữ liệu, quyền, mức ảnh hưởng, chính sách và sự trùng lặp để checker chỉ tập trung vào quyết định quan trọng. Tự động hóa có ích khi:

- Quy tắc đủ rõ, được kiểm thử và có chủ sở hữu.
- Quyết định tự động được gắn phiên bản chính sách và được audit.
- Thuộc tính rủi ro lấy từ nguồn tin cậy phía server.
- Ngoại lệ không bị âm thầm phê duyệt khi nguồn đánh giá lỗi.

Tự động phê duyệt mọi thứ chỉ để giảm thời gian chờ có thể phá vỡ mục tiêu SoD. Nếu một thao tác đòi hỏi **đánh giá độc lập có ý nghĩa**, bộ máy chính sách không mặc nhiên thay thế trách nhiệm đó.

### 8.4. Giảm thao tác xác thực lặp

SSO, xác thực mạnh phù hợp với phiên, và **step-up authentication** chỉ khi làm hành động rủi ro có thể giảm yêu cầu đăng nhập liên tục. Nhưng cần xác định sự kiện nào yêu cầu xác minh mới, thời hạn hiệu lực, ràng buộc phiên và cách thu hồi. Việc giảm thao tác nhập mật khẩu không nên biến thành tái sử dụng token dài hạn không được bảo vệ.

## 9. Khi thiếu người, người duyệt vắng mặt hoặc có sự cố khẩn cấp

SoD khó triển khai khi nhóm chỉ có hai hoặc ba người, trực ngoài giờ, hoặc cần khôi phục dịch vụ ngay. Đây là các tình huống phải được thiết kế trước.

### 9.1. Ủy quyền phê duyệt

Có thể chỉ định người duyệt thay thế hoặc phân công nhóm trực theo lịch, với những điều kiện:

- Người được ủy quyền phải có quyền phê duyệt đúng loại giao dịch và **không phải người tạo yêu cầu**.
- Ủy quyền có phạm vi và thời hạn; không giúp người đề xuất tự duyệt qua một tài khoản khác.
- Có audit người ủy quyền, người thực hiện, nguồn quyền và thời điểm.
- Khi quyền người thay thế bị thu hồi hoặc ủy quyền hết hạn, yêu cầu chưa được xử lý cần được định tuyến lại.

Một người duyệt chung cho cả nhóm có thể trở thành nút cổ chai hoặc tài khoản chia sẻ nguy hiểm. Ưu tiên danh tính cá nhân và nhóm người duyệt đủ điều kiện có phân công rõ.

### 9.2. Tách nhiệm vụ theo thời điểm hoặc thực thể

Nếu nhóm quá nhỏ để tách vai trò tĩnh, có thể cân nhắc **SoD động**, review độc lập theo đợt với hành động rủi ro thấp, hoặc kiểm soát bổ sung khi thay đổi nhạy cảm. Ví dụ một nhân viên được tạo và duyệt các yêu cầu của **người khác**, nhưng không được duyệt yêu cầu của chính họ; chính sách vẫn cần bảo vệ chống thông đồng và ủy quyền vòng.

Với thao tác có thiệt hại không thể khôi phục, chỉ hậu kiểm có thể không đủ. Khi không tìm được người phê duyệt độc lập, hệ thống cần chính sách rõ về việc **dừng, chuyển cấp hoặc sử dụng luồng khẩn cấp**, thay vì âm thầm bỏ kiểm soát.

### 9.3. Break-glass: quyền khẩn cấp có kiểm soát

Luồng *break-glass* chỉ dùng khi có sự cố được xác định và chậm thao tác có thể gây hại lớn. Một thiết kế cần:

1. Xác thực mạnh và ghi lý do/mã sự cố; cấp đúng quyền cần thiết, trong thời hạn ngắn.
2. Phát cảnh báo ngay tới người/nhóm có thẩm quyền, có audit chống sửa/xóa không phù hợp.
3. Hạn chế thao tác và khả năng xuất dữ liệu; không dùng mật khẩu quản trị mặc định hoặc tài khoản dùng chung không truy vết.
4. Tự thu hồi sau thời hạn và có **review độc lập sau sự cố**.
5. Kiểm thử tình huống cấp quyền lỗi hoặc audit không hoạt động; xác định thao tác nào bắt buộc phải dừng.

Hậu kiểm giúp truy trách nhiệm và phát hiện lạm dụng nhưng không tự ngăn tác động đã xảy ra. Break-glass là **ngoại lệ có rủi ro được quản lý**, không phải cách để biến mọi thao tác khó thành đường đi bỏ qua phê duyệt.

## 10. Tập trung vào usability: đo điều gì?

Một giải pháp có thể chặn được truy cập trái quyền nhưng khiến nhân viên chờ nhiều ngày hoặc chia sẻ tài khoản để “giải quyết nhanh”. Cần đo cả **hiệu quả bảo vệ** và **tác động đến người dùng**.

| Nhóm chỉ số | Ví dụ đo | Cách diễn giải |
|---|---|---|
| **Tốc độ** | Thời gian từ gửi đề xuất đến phê duyệt, p50/p95, thời gian chờ người duyệt | Chậm bất thường có thể do phân công kém, không nhất thiết do số bước bắt buộc |
| **Hoàn thành công việc** | Tỷ lệ yêu cầu hoàn tất, bị từ chối, hết hạn, hủy bỏ; số lần gửi lại | Giúp tìm nơi quy trình khó hiểu hoặc chính sách quá rộng |
| **Ma sát xác thực** | Tần suất step-up, lỗi xác thực, mất phiên khi chuyển bước | Cần phân biệt lỗi trải nghiệm với những lần từ chối đúng chính sách |
| **Tuân thủ quy trình** | Số trường hợp tự duyệt bị chặn, sai phạm vi, quyền JIT hết hạn, ngoại lệ | Đo được kiểm soát có thực sự hoạt động và có bị đi vòng không |
| **Chất lượng phê duyệt** | Tỷ lệ checker trả lại yêu cầu vì thiếu dữ liệu; số thay đổi phải đảo lại | Phản ánh mức độ dễ hiểu và quyết định có căn cứ |
| **Năng lực ứng phó** | Thời gian cấp quyền khẩn cấp, thời gian thu hồi, tỷ lệ hậu kiểm đúng hạn | Cho biết kiểm soát có phù hợp nhu cầu vận hành không |
| **Rủi ro còn lại** | Phát hiện tổ hợp quyền xung đột, quyền dài hạn không cần thiết, lạm dụng được điều tra | Không nên suy ra “an toàn tuyệt đối” chỉ vì không có sự cố được phát hiện |

**Đặt ngưỡng mục tiêu theo dữ liệu và nghĩa vụ của tổ chức**, không áp một mức thời gian phê duyệt cho tất cả quy trình. So sánh trước/sau thay đổi và phân tích theo cấp rủi ro: một yêu cầu nhạy cảm có thể cần nhiều thời gian hơn thao tác thường quy.

### Cách tránh tối ưu nhầm chỉ số

Giảm số phút phê duyệt bằng nút “Approve all” có thể giúp KPI tốc độ nhưng phá hỏng kiểm tra độc lập. Tăng tỷ lệ từ chối cũng không mặc nhiên là tăng bảo mật; có thể quyền cấp sai hoặc giao diện khó hiểu. Cần xem **chất lượng, hậu điều kiện và dấu vết** bên cạnh tốc độ.

Khi khảo sát người dùng, nên hỏi điều gì khó thực hiện, bước nào thiếu thông tin và có điểm nào khiến họ dùng email, bảng tính hay tài khoản chung để xử lý ngoài hệ thống. Những đường vòng này thường là tín hiệu của thiết kế chưa phù hợp.

## 11. Kiểm thử thiết kế phân quyền và trải nghiệm

### Ma trận kiểm thử SoD

| ID | Tình huống | Kỳ vọng bảo mật |
|---|---|---|
| S01 | Maker gửi request rồi tự phê duyệt bằng cùng tài khoản | Bị từ chối; không thực thi thay đổi |
| S02 | Maker đăng nhập tài khoản thứ hai cùng một cá nhân để duyệt | Bị chặn nếu chính sách yêu cầu hai cá nhân độc lập; kiểm tra ánh xạ danh tính |
| S03 | Checker khác người nhưng không có quyền hoặc sai tenant | Bị từ chối; không ghi phê duyệt hợp lệ |
| S04 | Checker đủ quyền chấp thuận đúng payload/version | Được ghi nhận có audit và chỉ thực thi nội dung được duyệt |
| S05 | Maker sửa số tài khoản nhận tiền sau khi đã được duyệt | Phê duyệt trước không còn hiệu lực; bắt buộc duyệt nội dung mới |
| S06 | Hai checker bấm duyệt đồng thời hoặc client gửi lại request | Không có trạng thái sai hoặc thực thi hai lần; cập nhật nguyên tử/idempotent |
| S07 | Quyền checker bị thu hồi trước lúc phê duyệt | Không được dùng quyền cũ hoặc cache hết hạn để duyệt |
| S08 | Dịch vụ kiểm tra quyền/approval store bị timeout | Không auto-approve; xử lý lỗi có thể quan sát và thử lại có kiểm soát |
| S09 | Người duyệt vắng, yêu cầu được ủy quyền cho người thay thế | Người thay thế phải đúng phạm vi và độc lập với maker; có audit ủy quyền |
| S10 | Quyền JIT hết hạn khi thao tác chưa hoàn tất | Không tiếp tục dùng quyền hết hạn theo chính sách; xử lý trạng thái an toàn |
| S11 | Break-glass được kích hoạt ngoài tình huống được phép | Bị từ chối; không tự cấp quyền cao; phát hiện yêu cầu bất thường |
| S12 | Hệ thống thực thi nhận message có trường `approved=true` nhưng không có phê duyệt hợp lệ | Không thực thi tác động; kiểm tra nguồn và trạng thái backend |

Đừng chỉ kiểm tra HTTP `403` hoặc exception. Với các ca trên, cần xác minh **không có thay đổi trái phép ở database, queue, tài nguyên, quyền và audit**, đặc biệt khi request bất đồng bộ hoặc retry.

### Kiểm thử usability

Kết hợp kiểm thử hành vi với người dùng đại diện: một nhân viên đề xuất, một checker, người trực vận hành và người quản trị quyền. Có thể kiểm tra:

- Người tạo có biết vì sao yêu cầu phải được duyệt và đang chờ bước nào không?
- Người duyệt có đủ thông tin trước/sau và phạm vi tác động để phát hiện sai sót không?
- Khi từ chối, giao diện có hướng dẫn cách sửa và gửi lại mà không xóa sạch nội dung hợp lệ không?
- Người không đủ quyền có thấy đường xin quyền phù hợp, thay vì một lỗi khó hiểu không?
- Khi phiên hết hạn giữa quy trình, dữ liệu đề xuất có được lưu an toàn và không tự cấp lại quyền không?
- Người vận hành có thể xử lý tình huống người duyệt vắng mặt mà vẫn giữ ràng buộc độc lập không?

Đánh giá này phát hiện lỗi trải nghiệm mà unit test quyền không thấy, nhưng **người dùng thao tác thuận tiện không chứng minh quyền backend đúng**. Cần hai nhóm bằng chứng bổ sung nhau.

## 12. Tình huống thực hành: triển khai production

Một nhóm nhỏ xây dựng dịch vụ đơn hàng. Ban đầu, mỗi kỹ sư có quyền merge mã, thay cấu hình production, triển khai và tắt cảnh báo. Khi có lỗi, ai đang trực cũng có thể sửa rất nhanh. Tuy nhiên, nếu tài khoản kỹ sư bị lộ hoặc commit độc hại được thêm vào, cùng một chủ thể có thể đưa mã lên production và giảm khả năng phát hiện.

Nhóm muốn áp dụng SoD nhưng vẫn phải phát hành bản sửa lỗi kịp thời. Hãy đánh giá các phương án:

| Phương án | Bảo vệ | Khả năng sử dụng | Vấn đề cần giải quyết |
|---|---|---|---|
| A. Mọi kỹ sư giữ quyền admin thường trực | Yếu đối với lạm dụng một tài khoản và chuỗi thay đổi quyền rộng | Nhanh nhưng khó truy trách nhiệm | Thu hẹp quyền; bỏ quyền tắt audit/giám sát khỏi người deploy |
| B. Mọi PR và mọi deploy cần hai người duyệt, không ngoại lệ | Có điểm kiểm tra độc lập | Dễ nghẽn, kể cả thay đổi ít rủi ro | Phân loại rủi ro; khả năng thay thế checker, quy trình khẩn cấp |
| C. Review độc lập với thay đổi nhạy cảm; deploy qua pipeline quyền giới hạn; JIT cho thao tác production trực tiếp | Giảm rủi ro theo chuỗi hành động | Phần thường quy được tự động hóa, ngoại lệ có kiểm soát | Test đường bypass, bảo vệ policy/pipeline, audit và thu hồi quyền |

### Thiết kế tham khảo cho phương án C

1. **Thay đổi mã:** nhánh chính có cơ chế review phù hợp; tác giả không thể tự duyệt thay đổi thuộc diện bắt buộc checker.
2. **Pipeline:** danh tính triển khai chỉ có quyền với đúng môi trường/dịch vụ; artifact được liên kết với commit và kết quả kiểm tra.
3. **Thay đổi cấu hình nhạy cảm:** yêu cầu tách người đề xuất và người phê duyệt; checker thấy diff cấu hình, ảnh hưởng và kế hoạch hoàn tác.
4. **Deploy thường quy:** tự động qua workflow có kiểm soát nếu đáp ứng điều kiện rủi ro; không trao quyền admin trực tiếp cho mọi người phát hành.
5. **Sự cố khẩn cấp:** JIT hoặc break-glass có thời hạn, xác thực mạnh, ghi dấu, cảnh báo và hậu kiểm độc lập.
6. **Khả năng phục hồi:** người duyệt thay thế được chỉ định hợp lệ; nếu hệ thống phê duyệt lỗi, thao tác rủi ro cao không tự bypass.

### Câu hỏi phân tích

- Người merge code có được sửa luôn policy bắt buộc review hoặc tắt audit không? Nếu có, phân tách trách nhiệm có thể chỉ tồn tại trên giấy.
- Pipeline có thực sự kiểm tra nguồn artifact đã được duyệt hay chỉ nhận một tham số `approved=true`?
- Checker có biết sự thay đổi thực tế hoặc chỉ nhìn một tiêu đề “release hotfix”?
- Ai có quyền bật break-glass, trong bao lâu, người nào có thể hậu kiểm và thu hồi?
- Có đo được thời gian chờ và lý do vướng của những trường hợp deploy bình thường hay không?

Những câu hỏi này giúp xác định **nguồn tin cậy và quyền quyết định** xuyên qua người dùng, CI/CD và hạ tầng, thay vì coi mỗi màn hình duyệt là một lớp bảo mật độc lập.

## 13. Ghi nhận đánh đổi bằng Architecture Decision Record

Ví dụ một bản ghi quyết định ngắn:

> **ADR-SEC-SoD-09 — Phê duyệt thay đổi quyền production theo rủi ro**
>
> **Bối cảnh:** Quyền thay cấu hình và triển khai đang được cấp rộng; yêu cầu bắt mọi thao tác cần hai người khiến nhóm trực gặp chậm trễ.
>
> **Mục tiêu bảo mật:** Không chủ thể nào có thể tự đề xuất, tự duyệt và thực thi một thay đổi quyền production thuộc nhóm rủi ro cao. Phê duyệt phải gắn với nội dung, phạm vi và phiên bản.
>
> **Phương án:** (A) Quyền admin thường trực; (B) Hai người duyệt mọi thao tác; (C) Luồng theo rủi ro, JIT và tách quyền duyệt/thực thi.
>
> **Quyết định:** Chọn C; thao tác rủi ro cao bắt buộc checker độc lập, trường hợp thường quy tự động khi đủ điều kiện. Mọi đường thực thi và cấp quyền dùng policy backend đáng tin cậy.
>
> **Lý do:** Giảm các chuỗi quyền nguy hiểm mà vẫn giữ tốc độ xử lý cho thay đổi ít rủi ro.
>
> **Đánh đổi:** Tăng độ phức tạp policy, quản lý danh tính, expiry, audit và test race condition; phải bảo vệ quyền sửa chính sách phân loại.
>
> **Rủi ro còn lại:** Thông đồng giữa hai người, giả mạo danh tính, sai phân loại rủi ro và thay đổi đường thực thi mới. Cần phát hiện, review và cập nhật chính sách.
>
> **Bằng chứng:** Test không tự duyệt, thử thay payload sau duyệt, kiểm tra quyền worker/pipeline, thu hồi JIT, xử lý timeout và đo p95 thời gian hoàn tất theo nhóm rủi ro.
>
> **Chủ sở hữu/xem lại:** Nhóm nền tảng và bảo mật; xem lại khi thêm vai trò, luồng deploy hoặc yêu cầu khẩn cấp mới.

Một ADR hữu ích ghi rõ **đánh đổi usability đã được chấp nhận vì rủi ro nào** và **bằng chứng nào chứng minh kiểm soát vẫn hoạt động**. Nếu sau này muốn bỏ một bước duyệt, nhóm có cơ sở đánh giá thay vì dựa vào cảm giác “quy trình quá chậm”.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm hoặc gây phiền hà? | Cách khắc phục |
|---|---|---|
| Gán hai role nhưng một người có thể tự duyệt | SoD danh nghĩa; không có ràng buộc theo giao dịch | Kiểm tra creator và approver từ danh tính đáng tin cậy, khi ghi phê duyệt |
| Chặn mọi thao tác bằng hai người | Tăng độ trễ cho cả hành động ít rủi ro; thúc đẩy làm ngoài hệ thống | Phân loại rủi ro và tự động hóa những điều kiện được duyệt rõ ràng |
| Quyền quá chi tiết nhưng không có mô hình nghiệp vụ | Role explosion; người dùng không hiểu quyền nào cần xin | Vai trò nghiệp vụ, thuộc tính theo tài nguyên và chính sách thống nhất |
| Ủy quyền cho tài khoản chung | Không còn truy vết cá nhân, có thể biến maker thành checker | Danh tính cá nhân, ủy quyền theo phạm vi và kiểm tra độc lập |
| Phê duyệt nhưng thay được payload sau đó | Checker không duyệt nội dung thực thi | Gắn phê duyệt với version/digest; sửa nội dung bắt buộc duyệt lại |
| Chỉ kiểm tra quyền trên UI | API, worker hoặc pipeline có thể bị gọi trực tiếp | Thực thi policy tại backend và điểm tạo side effect |
| Dùng cache quyền không có cơ chế thu hồi | Checker đã bị thu hồi vẫn có thể duyệt | TTL và chính sách invalidation rõ; fail closed khi không chứng minh được quyền |
| Cho bypass vô thời hạn khi có sự cố | Ngoại lệ trở thành quyền admin thường trực | Break-glass giới hạn thời gian, phạm vi, cảnh báo và hậu kiểm |
| Chỉ đo số phê duyệt thành công | Không biết người dùng đang chờ, bị chặn sai hay lách luật | Đo thời gian, thất bại, chất lượng kiểm tra và vi phạm bất biến |

## 15. Checklist review trước khi phát hành

- [ ] Đã xác định tài sản, chuỗi hành động nguy hiểm và tổ hợp quyền xung đột.
- [ ] Rõ thao tác nào cần SoD tĩnh, SoD động hoặc chỉ cần quyền tối thiểu theo tài nguyên.
- [ ] Người đề xuất không thể tự phê duyệt giao dịch rủi ro bằng cùng hay tài khoản khác thuộc cùng chủ thể khi chính sách yêu cầu người độc lập.
- [ ] Có kiểm tra checker theo danh tính, tenant, hành động, tài nguyên và phạm vi quyền từ nguồn tin cậy.
- [ ] Phê duyệt gắn payload và version; thay đổi nội dung sau duyệt làm mất hiệu lực phê duyệt trước.
- [ ] Lưu trạng thái và thực thi bảo đảm tính nguyên tử/idempotency phù hợp, kể cả khi retry hoặc có nhiều request đồng thời.
- [ ] Mọi đường đi qua API, worker, pipeline và admin console đều phải qua kiểm soát tương đương.
- [ ] Chính sách đánh giá rủi ro, ngưỡng và quyền sửa policy được bảo vệ; client không thể tự đánh dấu rủi ro thấp.
- [ ] Có luồng ủy quyền, thay thế checker và break-glass được giới hạn, ghi audit và kiểm tra độc lập.
- [ ] Quyền JIT có thời hạn, phạm vi, người chịu trách nhiệm và cơ chế thu hồi rõ ràng.
- [ ] Khi policy hoặc hệ thống phê duyệt không khả dụng, hành động nhạy cảm không tự được cho phép.
- [ ] Giao diện hiển thị thay đổi có ý nghĩa, bước đang chờ, lý do từ chối và cách tiếp tục hợp lệ.
- [ ] Có chỉ số về p50/p95 thời gian phê duyệt, yêu cầu bị tắc, quy trình đi vòng và hiệu quả kiểm soát.
- [ ] Test bao gồm tự duyệt, sai phạm vi, quyền thu hồi, sửa payload, đồng thời, timeout và khẩn cấp.
- [ ] Có ADR hoặc quyết định được duyệt nêu đánh đổi, rủi ro còn lại, cách đo và thời điểm xem lại.

**Ghi nhớ:** Phân tách nhiệm vụ mạnh khi nó **ngăn một chủ thể tự hoàn thành chuỗi hành động nguy hiểm** tại đúng ranh giới tin cậy. Usability tốt khi người dùng hiểu quyền của mình, hoàn thành công việc hợp lệ mà không bị chặn bởi những bước không mang lại bảo vệ thực chất. Thiết kế cần kết hợp đặc quyền tối thiểu, phê duyệt độc lập theo rủi ro, quyền tạm thời, mặc định từ chối khi thiếu quyết định hợp lệ và kiểm thử các đường đi vòng trước khi triển khai.
