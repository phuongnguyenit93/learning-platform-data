# Số lần truy cập vượt quyền

Một ứng dụng có thể triển khai xác thực mạnh và mã hóa dữ liệu nhưng vẫn để xảy ra tình huống nhân viên xem hồ sơ ngoài phạm vi công việc, khách hàng truy cập đơn hàng của người khác hoặc một API trả dữ liệu dù người gọi không có quyền. Khi theo dõi chất lượng bảo vệ quyền riêng tư, chỉ hỏi “có bao nhiêu yêu cầu bị trả HTTP 403?” là chưa đủ. Một yêu cầu bị chặn thành công là dấu hiệu kiểm soát đang hoạt động, còn **một lượt truy cập trái phép đã thành công** có thể nghiêm trọng hơn nhiều và đôi khi lại mang mã HTTP 200.

Bài học **“Số lần truy cập vượt quyền”** thuộc chương **Đo lường và cải tiến** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Mục tiêu là biến yêu cầu **Privacy by Design**, giới hạn mục đích, phân quyền, giảm thu thập, minh bạch, lưu giữ/xóa và đánh giá tác động quyền riêng tư thành các phép đo **đúng ngữ nghĩa, có thể kiểm chứng, không tạo thêm rủi ro khi ghi log**.

Sau bài học, người học có thể:

- Phân biệt **nỗ lực truy cập không đủ quyền**, **yêu cầu bị chặn**, **nghi vấn kiểm soát sai** và **truy cập trái phép thực sự xảy ra**.
- Thiết kế số đo theo hành vi, vai trò, đối tượng dữ liệu và kết quả kiểm tra quyền; không nhầm số HTTP 401/403 với số vụ vi phạm dữ liệu.
- Xây dựng cấu trúc sự kiện kiểm toán (*audit event*) tối thiểu, đủ để điều tra và tổng hợp.
- Tính số lần, tỷ lệ, xu hướng và phạm vi chủ thể bị ảnh hưởng; xử lý retry, sự kiện trùng, false positive và thiếu khả năng quan sát.
- Sử dụng kiểm thử có quyền và dữ liệu giả để phát hiện **Broken Object Level Authorization (BOLA/IDOR)**, quyền quá rộng và đường xuất dữ liệu.
- Chuyển kết quả đo thành hành động sửa phân quyền, cải tiến quy trình, xử lý sự cố và rà soát quyền truy cập theo định kỳ.

## 1. “Truy cập vượt quyền” là gì?

**Truy cập vượt quyền** xảy ra khi một chủ thể hoặc thành phần hệ thống cố gắng hoặc thực hiện hành động đối với dữ liệu/tài nguyên **ngoài phạm vi quyền được cấp cho hành động, đối tượng, thời điểm hoặc mục đích đó**.

Chủ thể có thể là người dùng cuối, nhân viên, tài khoản dịch vụ, workload, đối tác API hoặc tác vụ nền. Hành động không chỉ là đọc: còn có tìm kiếm, tải xuống, sửa, xóa, chia sẻ, export, tạo token truy cập và gửi dữ liệu sang một consumer khác.

Ba ví dụ:

1. Người dùng A thay mã đối tượng trong URL để yêu cầu xem đơn hàng của B. Server trả **403** và không tiết lộ dữ liệu: đây là **nỗ lực không đủ quyền được chặn**.
2. Người dùng A yêu cầu cùng đối tượng, server trả **200 kèm đơn hàng của B**: nếu A không được phép xem, đây là **truy cập trái phép thành công** cần điều tra và xử lý.
3. Nhân viên hỗ trợ có quyền mở hồ sơ khách hàng trong phạm vi xử lý yêu cầu, nhưng dùng quyền để xem hồ sơ không liên quan cho mục đích cá nhân. Nếu hệ thống chỉ kiểm tra vai trò “support”, truy cập có thể được cho phép về mặt kỹ thuật dù **không phù hợp với mục đích/nhiệm vụ được giao**.

Do đó, khi thiết kế phép đo phải xét:

| Yếu tố | Câu hỏi kiểm tra |
| --- | --- |
| **Danh tính/chủ thể** | Ai hoặc dịch vụ nào thực hiện yêu cầu? Có xác thực đáng tin cậy không? |
| **Hành động** | Đọc, sửa, xóa, xuất, chia sẻ hay gọi tác vụ nền? |
| **Đối tượng** | Hồ sơ, bản ghi, tệp, tenant, danh sách hoặc tài nguyên nào? |
| **Quan hệ quyền** | Chủ thể có được cấp quyền với **đúng đối tượng và hành động** không? |
| **Bối cảnh** | Vai trò, nhiệm vụ, tổ chức, tenant, trạng thái ủy quyền, thời điểm và điều kiện truy cập là gì? |
| **Mục đích** | Xử lý có phục vụ mục đích đã thông báo/được phép không? |
| **Kết quả thực tế** | Yêu cầu bị chặn, trả dữ liệu, ghi dữ liệu, phát event hay chuyển tiếp cho bên khác? |

**Xác thực khác với ủy quyền.** Đăng nhập hợp lệ chỉ chứng minh danh tính theo cơ chế xác thực; không chứng minh người đó có quyền đọc mọi bản ghi. Tương tự, một tài khoản dịch vụ hợp lệ không nên có quyền truy cập toàn bộ dữ liệu chỉ vì nó thuộc mạng nội bộ.

## 2. Phải tách các loại sự kiện trước khi đếm

Một dashboard chỉ ghi “unauthorized access: 120” sẽ gây hiểu sai nếu 119 yêu cầu bị chặn và một lượt đã thật sự trả dữ liệu.

| Nhãn đề xuất | Định nghĩa vận hành | Cách đưa vào số đo |
| --- | --- | --- |
| **Denied attempt** | Policy từ chối thao tác vì không đủ quyền; không có truy cập thành công tại điểm kiểm soát đó | Đếm riêng số yêu cầu bị từ chối; không tự xem là vi phạm dữ liệu đã xảy ra |
| **Authentication failure** | Không xác thực được (token thiếu/hết hạn/sai, đăng nhập lỗi) | Chỉ số xác thực riêng; không mặc định là thử truy cập bản ghi người khác |
| **Allowed legitimate access** | Yêu cầu được cho phép phù hợp với quyền và mục đích đã đánh giá | Dùng làm chỉ số nền phù hợp, không ghi nội dung hồ sơ |
| **Suspected over-privileged access** | Có dấu hiệu thao tác ngoài nhiệm vụ hoặc chính sách quyền chưa đủ chặt | Đếm nghi vấn, cần xác minh với owner/đơn vị phụ trách |
| **Confirmed unauthorized access** | Có bằng chứng đủ rằng truy cập không được phép đã thực hiện thành công | Chỉ số sự kiện đã xác minh, cần đánh giá tác động và xử lý |
| **Confirmed unauthorized disclosure** | Dữ liệu thực sự được tiết lộ tới một bên không được phép theo chứng cứ | Phân loại hậu quả riêng; cân nhắc quy trình sự cố privacy |
| **Policy/configuration gap** | Hệ thống cho phép đường truy cập ngoài phạm vi được thiết kế, có hoặc chưa có khai thác | Chỉ số lỗi kiểm soát và tỷ lệ khắc phục |
| **Not determined** | Thiếu log, thiếu bối cảnh hoặc chưa thể biết dữ liệu đã được trả hay chưa | Không ép về 0; ghi mức bất định và việc cần xác minh |

Các nhãn có thể được điều chỉnh theo quy trình tổ chức, nhưng không nên gộp **nghi vấn**, **nỗ lực bị chặn** và **sự kiện thành công đã xác nhận** vào cùng một tổng mà không giải thích.

### HTTP status chỉ là dấu hiệu, không phải chân lý

- **401 Unauthorized** theo thông lệ HTTP thường nói về thiếu hoặc không có thông tin xác thực hợp lệ, không phải lúc nào cũng là “vượt quyền” ở cấp đối tượng.
- **403 Forbidden** thường biểu thị server từ chối thao tác, nhưng một API có thể trả **404** để tránh tiết lộ sự tồn tại của đối tượng.
- **200 OK** không chứng minh truy cập hợp lệ: lỗi BOLA có thể trả dữ liệu người khác bằng 200.
- **5xx, timeout hoặc retry** có thể vẫn phát sinh thao tác ở downstream trước khi client nhận lỗi.
- **Webhook, message queue, export batch** không nhất thiết có HTTP status cho từng đối tượng.

Vì vậy, phép đo đáng tin cậy cần dữ kiện từ **quyết định ủy quyền ở server** và **kết quả thực thi**, không chỉ từ access log của reverse proxy.

## 3. Mô hình đo: request, lần từ chối, vụ việc và người bị ảnh hưởng

Trước khi viết câu lệnh đếm, xác định **đơn vị đo**. Một người gửi 500 request tự động không có nghĩa đã xảy ra 500 vụ vi phạm, và một lần export có thể ảnh hưởng tới 10.000 bản ghi.

| Đơn vị đo | Diễn giải | Cảnh báo khi sử dụng |
| --- | --- | --- |
| **Request/operation** | Một thao tác đến endpoint hoặc job | Retry, phân trang, batch khiến số tăng |
| **Authorization decision** | Một quyết định ALLOW/DENY của policy engine | Một request có thể chứa nhiều quyết định theo trường/bản ghi |
| **Denied attempt** | Thao tác không đủ quyền bị chặn tại ranh giới | Không chứng minh người gọi có ý định xấu |
| **Access event thực tế** | Một lần dữ liệu được đọc/trả/ghi/đẩy tới nơi nhận | Cần đo tại điểm xuất dữ liệu, không chỉ khi API bắt đầu |
| **Case/sự cố** | Nhóm sự kiện liên quan cùng nguyên nhân hoặc chủ thể theo điều tra | Cần quy tắc gộp, trạng thái xác nhận và tránh đếm trùng |
| **Affected object** | Bản ghi/tệp/đối tượng dữ liệu bị truy cập ngoài quyền | Không tự bằng số người |
| **Affected data subject** | Chủ thể dữ liệu có thông tin bị ảnh hưởng | Cần xác minh định danh duy nhất và phạm vi dữ liệu |

### Ví dụ minh họa

Giả sử trong một ngày hệ thống ghi:

- 300 yêu cầu xem hồ sơ với token đã hết hạn.
- 40 yêu cầu bị policy từ chối vì người gọi không có quyền đối với hồ sơ.
- 2 yêu cầu được server trả thành công nhưng sau điều tra xác nhận người gọi không được phép xem.
- Trong 2 yêu cầu đó, một request là export chứa 120 bản ghi thuộc 115 người.

Khi báo cáo, **không thể kết luận có 342 vụ rò rỉ**. Một cách diễn đạt đúng là: có 300 lỗi xác thực, 40 nỗ lực bị từ chối theo quyền và 2 yêu cầu truy cập trái phép thành công đã xác nhận; số đối tượng/chủ thể bị ảnh hưởng cần được đối soát, và một export có thể làm tăng phạm vi tác động đáng kể.

## 4. Xây dựng chỉ số có mẫu số và phạm vi rõ

Đếm số tuyệt đối rất hữu ích để điều tra, nhưng khó so sánh giữa tuần có một triệu request với tuần chỉ có mười nghìn request. Nên kết hợp **đếm**, **tỷ lệ** và **mức độ ảnh hưởng**, đồng thời trình bày phạm vi bao phủ của hệ thống ghi nhận.

### 4.1. Các chỉ số nền

Đặt:

- \(D\): số **authorization decisions bị từ chối** trong phạm vi quan sát.
- \(A\): số **authorization decisions được cho phép** trong cùng phạm vi.
- \(C\): số lần **truy cập trái phép thành công đã xác nhận** theo quy tắc đếm cụ thể.
- \(S\): số vụ việc đã xác nhận sau điều tra và khử trùng lặp.
- \(N\): tổng số chủ thể dữ liệu duy nhất xác định bị ảnh hưởng bởi các vụ được xác nhận.

Một tỷ lệ bị từ chối có thể được tính:

\[
\text{Denied decision rate} = \frac{D}{A + D}\times 100\%
\]

**Điều kiện:** chỉ dùng công thức khi A và D đến từ cùng điểm kiểm soát, kỳ đo và loại quyết định; mẫu số khác 0. Không đưa hàng triệu tác vụ không liên quan vào mẫu số để tạo tỷ lệ đẹp hơn.

Số truy cập trái phép đã xác nhận \(C\) là chỉ số kết quả điều tra, **không phải** phần bù của tỷ lệ DENY. Một hệ thống không ghi đủ log vẫn có thể báo \(C=0\) vì chưa phát hiện được gì, chứ không phải mọi truy cập đều hợp lệ.

### 4.2. Bộ chỉ số nên xem cùng nhau

| Chỉ số | Cách hiểu | Mục đích |
| --- | --- | --- |
| Số denied attempts | Tổng lần policy từ chối | Nhận diện cấu hình sai, lỗi UX, script lặp hoặc hành vi bất thường |
| Denied decision rate | DENY trên tổng quyết định phù hợp | Quan sát biến động có chuẩn hóa theo lưu lượng |
| Số suspected over-privileged accesses | Các dấu hiệu cần điều tra | Đo khối lượng phát hiện, không tự gọi là vi phạm |
| Số confirmed unauthorized accesses | Lượt truy cập thành công trái quyền được xác nhận | Theo dõi hậu quả và ưu tiên khắc phục |
| Số privacy incidents liên quan truy cập | Sự cố đã gộp theo quy tắc điều tra | Đo hiệu quả ứng phó theo vụ |
| Số chủ thể dữ liệu bị ảnh hưởng | Số người duy nhất theo chứng cứ | Hiểu phạm vi tác động đến con người |
| Coverage của authorization audit | Tỷ lệ đường truy cập nhạy cảm có bằng chứng kiểm tra quyền và logging phù hợp | Biết nơi các phép đếm có thể bỏ sót |
| Thời gian phát hiện và thu hồi quyền | Độ trễ từ dấu hiệu đến kiểm soát có hiệu lực | Đánh giá khả năng hạn chế tiếp diễn |
| Tỷ lệ tái diễn theo nguyên nhân gốc | Lỗi cùng loại phát sinh lại sau khắc phục | Đánh giá cải tiến có bền vững hay không |

Không nên tự đặt một ngưỡng “số lần bị từ chối cho phép” rồi coi dưới ngưỡng là an toàn. Ngưỡng cảnh báo phải xét **đặc điểm hệ thống, lưu lượng bình thường, độ nhạy dữ liệu, quyền của tài khoản và chi phí sai lệch**.

## 5. Đâu là bằng chứng để đo?

Một sự kiện audit hữu ích cần ghi cả **quyết định kiểm tra quyền** và **trạng thái xử lý thực tế**. Nếu chỉ ghi ở middleware trước khi controller chạy, có thể bỏ sót dữ liệu bị truy cập từ batch job, message consumer, export hoặc cache.

~~~mermaid
flowchart LR
    U[Người dùng / service account] --> G[Gateway xác thực]
    G --> P[Ứng dụng kiểm tra quyền]
    P -->|ALLOW / DENY| L[Audit events tối thiểu]
    P -->|Nếu ALLOW| D[Đọc/ghi đối tượng]
    D --> R[Response / export / event]
    R --> O[Thực thi và quan sát kết quả]
    O --> L
    L --> M[Chuẩn hóa, khử trùng lặp, phân loại]
    M --> A[Điều tra và xác nhận]
    A --> K[Chỉ số và kế hoạch cải tiến]
~~~

### Các nguồn bằng chứng phổ biến

| Nguồn | Có thể quan sát | Giới hạn |
| --- | --- | --- |
| Identity provider | Xác thực, phiên, thay đổi vai trò, token | Không biết một request đã trả hồ sơ nào |
| API gateway | Đường gọi, kết quả HTTP, endpoint, thời điểm | Không nhất thiết có quyết định cấp đối tượng hay mục đích |
| Authorization service/policy engine | Quyết định ALLOW/DENY và lý do ở mức chính sách | Không luôn chứng minh dữ liệu đã được trả hay lưu |
| Business service | Chủ thể, đối tượng, hành động, điều kiện nghiệp vụ và kết quả | Cần ghi log đúng chỗ; có thể bỏ sót nhánh lỗi |
| Database audit/row-level controls | Truy vấn, quyền đọc bảng, đối tượng hoặc hàng tùy khả năng | Một truy vấn có thể trả nhiều bản ghi; cần đối chiếu danh tính cuối |
| Object storage/export logs | Lượt tải tệp, URL, phiên, dung lượng | Không tự chứng minh người nhận đã đọc hết nội dung |
| Message broker/consumer | Quyền subscribe, phát event, đích nhận và ack | Không phải mọi lần nhận là một lần truy cập của con người |
| SIEM/observability | Tương quan nhiều nguồn, phát hiện xu hướng | Có thể thiếu dữ liệu, trùng lặp hoặc lưu PII ngoài phạm vi |
| Access review và nhật ký nghiệp vụ | Quyền thực tế theo nhiệm vụ và thời điểm | Cần con người xác minh việc sử dụng quyền có phù hợp mục đích không |

**Không thể suy ra “không có truy cập vượt quyền” khi hệ thống chưa bao phủ đủ điểm ghi nhận.** Cần định kỳ đối soát bản đồ luồng dữ liệu với vùng đo: API, dịch vụ nền, dữ liệu ngoại tuyến, quản trị viên, export, nhà cung cấp và môi trường dự phòng.

## 6. Mẫu cấu trúc một audit event tối thiểu

Nhiều tổ chức ghi raw request và response để thuận tiện điều tra. Cách này có thể tạo ra kho dữ liệu cá nhân thứ hai, với phạm vi người đọc lớn hơn hệ thống gốc. Nên ghi **metadata tối thiểu đủ trả lời: ai/cái gì/ở đâu/quyền nào/kết quả ra sao**.

~~~json
{
  "event_id": "authz-evt-demo-0042",
  "occurred_at": "2026-11-30T04:00:00Z",
  "service": "profile-api",
  "environment": "isolated-test",
  "action": "read_profile",
  "resource_type": "profile",
  "resource_ref": "opaque-profile-demo-99",
  "actor_ref": "opaque-actor-demo-42",
  "actor_kind": "end_user",
  "authn_status": "authenticated",
  "authz_decision": "DENY",
  "reason_code": "OBJECT_NOT_IN_SCOPE",
  "policy_version": "profile-access-v3",
  "execution_outcome": "not_executed",
  "correlation_id": "trace-demo-0042"
}
~~~

Đây là ví dụ hoàn toàn **hư cấu**. Hai giá trị actor_ref và resource_ref không chứa tên/email, nhưng vẫn có thể liên kết với một người nếu hệ thống nội bộ có bảng ánh xạ. Vì vậy chúng thường vẫn phải được bảo vệ như dữ liệu có khả năng liên kết, phân quyền theo nhiệm vụ và đặt thời hạn lưu phù hợp.

### Nên ghi gì, nên tránh gì?

| Trường | Thực hành phù hợp | Điều nên tránh |
| --- | --- | --- |
| event_id / correlation_id | Mã ngẫu nhiên, giới hạn phạm vi và thời gian liên kết | Dùng email, số giấy tờ, token xác thực làm ID |
| actor_ref / resource_ref | Mã tham chiếu hoặc pseudonym có kiểm soát | Họ tên, số điện thoại hoặc URL chứa PII trực tiếp |
| action / resource_type | Enum chuẩn hóa | Ghi nguyên request body hoặc nội dung tệp |
| authz_decision / reason_code | ALLOW/DENY và lý do ở mức mã | Exception có thể in nguyên dữ liệu nhạy cảm |
| policy_version | Phiên bản chính sách để truy vết thay đổi | Lưu khóa bí mật hoặc toàn bộ cấu hình nhạy cảm |
| execution_outcome | Có thực thi/đọc/trả/ghi hay bị chặn | Coi ALLOW đồng nghĩa đã đọc thành công |
| network context | Chỉ giữ thông tin tối thiểu để điều tra theo rủi ro | Thu IP, vị trí chính xác hoặc fingerprinting vô hạn |

**Không đưa access token, OTP, mật khẩu, khóa API, email/địa chỉ thô, dữ liệu sức khỏe, hồ sơ trẻ em hay toàn bộ payload vào audit log** trừ tình huống đặc biệt có cơ sở và kiểm soát được đánh giá cụ thể. Nên quản lý quyền đọc log, mã hóa, retention và cơ chế xóa theo chính sách áp dụng.

### Chuẩn hóa kết quả để tránh nhầm lẫn

Một enum có thể dùng:

- authz_decision: ALLOW, DENY, NOT_EVALUATED, ERROR.
- execution_outcome: not_executed, completed, partially_completed, failed_before_data, unknown.
- review_status: unreviewed, suspected, confirmed_unauthorized, confirmed_legitimate, inconclusive.

**Chỉ review_status được xác minh** mới nên đi vào chỉ số “confirmed unauthorized access”. Không tự động chuyển DENY thành confirmed_unauthorized, vì truy cập đã bị ngăn; cũng không tự động chuyển ALLOW thành legitimate khi rule có thể đang quá rộng.

## 7. Cách đếm không bị phóng đại bởi sự kiện trùng

Hệ thống phân tán có retry, queue, nhiều lớp logging và export nhiều trang. Một thao tác có thể sinh hàng chục dòng. Cần định nghĩa **khóa khử trùng lặp** trước khi đo.

### Phân biệt bốn mã định danh

1. **event_id:** một bản ghi audit riêng biệt; nếu event được gửi lại theo at-least-once, cùng event_id có thể trùng nhiều lần trong kho.
2. **request_id / operation_id:** định danh thao tác logic để gộp các điểm quan sát hoặc retry khi phù hợp.
3. **correlation_id:** nối nhiều dịch vụ trong một luồng; không tự đồng nghĩa một yêu cầu độc lập.
4. **case_id:** định danh vụ việc điều tra gồm nhiều thao tác, cần được người chịu trách nhiệm phân loại.

Ví dụ một truy cập trái phép thông qua export có ba giai đoạn: tạo job, đọc tệp và tải kết quả. Tùy câu hỏi, ta có thể đếm **ba operation**, **một vụ việc**, **một tệp xuất** hoặc **nhiều chủ thể bị ảnh hưởng**. Không có một số duy nhất phù hợp mọi mục đích.

### Quy tắc đề xuất

- Đếm denied decision theo **event_id duy nhất ở đúng điểm kiểm soát**, hoặc theo operation_id nếu chỉ cần số thao tác logic bị chặn.
- Đếm confirmed unauthorized access dựa trên **operation_id + object/action** hoặc đơn vị điều tra đã thống nhất; không nhân số vì cùng event được nhiều hệ thống ghi lại.
- Đếm case theo **case_id**, có quan hệ tới nhiều event và kết luận sau điều tra.
- Đếm affected data subjects bằng định danh duy nhất trong **vùng phân tích được phân quyền**, không đưa danh sách chủ thể lên dashboard.
- Nếu thiếu ID đáng tin cậy, đánh dấu số là **ước lượng**, mô tả phương pháp và giới hạn; không tự bịa số chính xác.

## 8. Ví dụ SQL: tỷ lệ từ chối và số vụ đã xác nhận

Giả sử bảng audit_events trong **môi trường minh họa** có các cột: event_id, occurred_at, service, action, authz_decision, execution_outcome. Bảng reviewed_cases có case_id và review_status. Dữ liệu đầu vào đã được chuẩn hóa và chỉ chứa metadata cần thiết.

~~~sql
-- Ví dụ PostgreSQL, KHÔNG chạy trực tiếp trên production chưa được phép.
-- Đếm một quyết định theo event_id trong một khoảng thời gian đã xác định.
WITH unique_events AS (
    SELECT DISTINCT ON (event_id)
        event_id, occurred_at, service, authz_decision
    FROM audit_events
    WHERE occurred_at >= TIMESTAMP '2026-11-01'
      AND occurred_at < TIMESTAMP '2026-12-01'
      AND service = 'profile-api'
      AND authz_decision IN ('ALLOW', 'DENY')
    ORDER BY event_id, occurred_at DESC
)
SELECT
    COUNT(*) FILTER (WHERE authz_decision = 'DENY') AS denied_decisions,
    COUNT(*) AS all_evaluated_decisions,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE authz_decision = 'DENY')
        / NULLIF(COUNT(*), 0),
        2
    ) AS denied_rate_percent
FROM unique_events;
~~~

Kết quả phản ánh **những quyết định được ghi nhận trong phạm vi lọc**, không chứng minh mọi truy cập đã đi qua hệ thống audit. Nếu cùng thao tác có nhiều quyết định theo field hoặc object, cần thêm loại policy/decision point vào định nghĩa phép đếm; event_id phải được quản lý đủ ổn định để khử trùng lặp.

Để đếm **vụ việc đã điều tra xác nhận**, dùng một kho kết quả review riêng:

~~~sql
-- Đây là số CASE được xác minh, không phải số request hay số người.
SELECT COUNT(DISTINCT case_id) AS confirmed_cases
FROM reviewed_cases
WHERE review_status = 'confirmed_unauthorized'
  AND confirmed_at >= TIMESTAMP '2026-11-01'
  AND confirmed_at < TIMESTAMP '2026-12-01';
~~~

Hai câu lệnh dùng **ngày sự kiện** và **ngày xác nhận** khác nhau; nếu đưa lên dashboard phải ghi rõ định nghĩa. Một vụ xảy ra tháng trước nhưng xác nhận tháng này có thể xuất hiện ở chỉ số theo ngày xác nhận mà không xuất hiện ở chỉ số theo ngày xảy ra. Nên hỗ trợ cả hai góc nhìn khi cần, tránh cộng chúng như hai vụ riêng.

### Kiểm tra số đo nền

Một phép đếm chỉ đáng tin khi có thể đối soát với số request hoặc job hợp lệ trong cùng phạm vi. Ví dụ, khi một service deployment làm giảm đột ngột audit event từ hàng chục nghìn xuống gần 0, điều đó có thể là **hỏng pipeline ghi log**, không phải chất lượng phân quyền đã cải thiện.

## 9. Ví dụ Python: phân loại đúng trước khi cộng

Đoạn mã sau minh họa một phép tính trên **dữ liệu giả lập trong bộ nhớ**, không phải thuật toán quyết định pháp lý hay hệ thống phát hiện gian lận hoàn chỉnh.

~~~python
from collections import Counter


def summarize_access_events(events: list[dict]) -> dict:
    """Đếm event duy nhất và chỉ số đã xác minh, không gom sai trạng thái."""
    unique = {}
    for event in events:
        unique[event["event_id"]] = event

    decisions = Counter(
        item["authz_decision"]
        for item in unique.values()
        if item.get("authz_decision") in {"ALLOW", "DENY"}
    )

    confirmed_operations = {
        (item["operation_id"], item["resource_ref"], item["action"])
        for item in unique.values()
        if item.get("review_status") == "confirmed_unauthorized"
        and item.get("execution_outcome") == "completed"
    }

    denominator = decisions["ALLOW"] + decisions["DENY"]
    denied_rate = decisions["DENY"] / denominator if denominator else None

    return {
        "denied_decisions": decisions["DENY"],
        "evaluated_decisions": denominator,
        "denied_rate": denied_rate,
        "confirmed_unauthorized_operations": len(confirmed_operations),
    }


def test_denied_attempt_is_not_confirmed_breach():
    sample = [
        {
            "event_id": "evt-1",
            "operation_id": "op-1",
            "resource_ref": "profile-demo-b",
            "action": "read_profile",
            "authz_decision": "DENY",
            "execution_outcome": "not_executed",
            "review_status": "unreviewed",
        },
        {
            "event_id": "evt-2",
            "operation_id": "op-2",
            "resource_ref": "profile-demo-c",
            "action": "read_profile",
            "authz_decision": "ALLOW",
            "execution_outcome": "completed",
            "review_status": "confirmed_unauthorized",
        },
        {  # Mẫu bị gửi lại cùng event_id, không tính thêm.
            "event_id": "evt-2",
            "operation_id": "op-2",
            "resource_ref": "profile-demo-c",
            "action": "read_profile",
            "authz_decision": "ALLOW",
            "execution_outcome": "completed",
            "review_status": "confirmed_unauthorized",
        },
    ]
    report = summarize_access_events(sample)
    assert report["denied_decisions"] == 1
    assert report["evaluated_decisions"] == 2
    assert report["denied_rate"] == 0.5
    assert report["confirmed_unauthorized_operations"] == 1
~~~

**Giới hạn:** mã trên giả định event_id là duy nhất, operation_id/resource_ref/action có mặt trong các event được xác nhận, và kết luận review_status là đáng tin. Trong hệ thống thật, bản ghi cùng event_id nhưng nội dung xung đột phải được xử lý theo quy tắc nguồn và phiên bản; không được lặng lẽ cho bản cuối ghi đè. Các thao tác hoàn thành một phần, export hàng loạt, sửa/xóa và dữ liệu đã chuyển cho bên thứ ba cần mô hình hậu quả riêng.

Đặc biệt, trường review_status phải được xác lập bởi **quy trình điều tra có bằng chứng**, không dùng mã tự động suy rằng ALLOW là hợp lệ hoặc DENY là vi phạm dữ liệu.

## 10. Đo phạm vi ảnh hưởng mà không lộ danh sách người dùng

Một vụ truy cập trái phép có thể chỉ liên quan một hồ sơ hoặc một bản export lớn. **Số lần truy cập** và **số chủ thể dữ liệu chịu ảnh hưởng** là hai câu hỏi khác nhau. Dashboard tổng hợp nên thể hiện mức độ ảnh hưởng nhưng không tự công bố danh sách danh tính.

### Tách đối tượng và chủ thể

| Kiểu truy cập | Đơn vị thô | Đơn vị cần đối soát |
| --- | --- | --- |
| Mở một hồ sơ | 1 profile object | 1 người, hoặc nhiều người nếu hồ sơ chứa dữ liệu bên thứ ba |
| Tải 1 tệp CSV | 1 download operation | Số bản ghi, số người duy nhất, loại dữ liệu liên quan |
| Xem 20 trang dữ liệu | 20 page requests | Tập ID dữ liệu duy nhất, bản ghi trùng, dữ liệu đã trả |
| Subscribe sai vào topic | 1 subscription change | Event đã được nhận, thời gian, các chủ thể có dữ liệu trong payload |
| Xem thông tin từ backup | 1 thao tác truy cập storage | Phạm vi thực tế của object hoặc snapshot được đọc |

Trong vùng xử lý sự cố được phân quyền, có thể đếm **định danh chủ thể duy nhất** rồi đưa ra dashboard số tổng. Cần đánh giá cả nhóm nhỏ hoặc lát cắt quá chi tiết: bảng “một người bị ảnh hưởng, loại bệnh hiếm, khu vực X” vẫn có thể tạo nguy cơ nhận dạng. Phân tách quyền xem báo cáo quản trị và quyền xem hồ sơ điều tra chi tiết.

**Không tự lấy số người bằng số dòng tệp**: một người có thể có nhiều bản ghi, một bản ghi có thể chứa thông tin của nhiều người, dữ liệu giả danh có thể không khôi phục được ID duy nhất khi thiếu quyền. Khi chưa xác minh, ghi *unknown* hoặc một khoảng ước lượng có giải thích.

## 11. Phân tích bất thường: tránh báo động giả và bỏ sót

Số denied attempts tăng có thể đến từ nhiều nguyên nhân:

- Một phiên hết hạn làm ứng dụng liên tục retry.
- Client bị lỗi, vẫn gọi API cũ sau khi người dùng đổi vai trò.
- Crawler hoặc script kiểm thử dùng tài khoản thử trong phạm vi được phép.
- Người dùng tự nhấp vào đường dẫn đến tài nguyên đã bị thu hồi.
- Một người liên tục thử ID của đối tượng khác hoặc dùng tài khoản bị chiếm đoạt.
- Policy mới phát hiện các trường hợp trước đây được cho phép quá rộng.

Chỉ số **giảm** cũng không phải lúc nào tốt: policy có thể bị tắt, middleware không chạy, log bị lỗi hoặc attacker đã tìm ra đường bypass.

### Cách điều tra tăng đột biến

1. Xác minh **độ phủ và tính toàn vẹn log**: pipeline có đầy đủ, timestamp có đồng bộ và bộ lọc dashboard có đổi không?
2. Phân tách theo **service, operation, policy version và loại đối tượng**, ở mức tổng hợp không làm lộ PII.
3. Kiểm tra có release, thay đổi vai trò/ACL, hết hạn token hàng loạt hay sự cố client không.
4. Đối soát dữ liệu với chủ hệ thống/nhóm bảo mật: nỗ lực vô tình, hành vi bất thường hay nghi vấn khai thác.
5. Với nguy cơ truy cập thành công ngoài quyền, chuyển sang **quy trình điều tra và phản ứng sự cố**; không chỉ tăng độ nhạy biểu đồ.
6. Ghi kết luận, mức chắc chắn và hành động khắc phục; cập nhật quy tắc cảnh báo nếu cần.

**Tỷ lệ từ chối cao không mặc định là kiểm soát kém**, cũng không mặc định là kiểm soát tốt. Ý nghĩa phụ thuộc chất lượng policy, lưu lượng và hành vi đáng quan tâm. Một hệ thống có thể chặn nhiều nỗ lực độc hại; cũng có thể gây nhầm quyền cho người dùng hợp lệ.

## 12. Kịch bản xác minh kiểm soát: BOLA/IDOR và quyền theo mục đích

Không được kiểm thử bằng cách tự ý mở hồ sơ của người dùng thật. Hãy tạo **hai tài khoản thử A/B với dữ liệu hư cấu**, phân quyền đã xác định, rồi kiểm tra các đường truy cập được phép.

### Bài test BOLA minh họa

~~~text
Tài khoản thử A sở hữu object A-101
Tài khoản thử B sở hữu object B-202

1. A yêu cầu GET /profiles/A-101 -> chỉ trả dữ liệu A được phép xem
2. A yêu cầu GET /profiles/B-202 -> từ chối, không trả dữ liệu B
3. A yêu cầu PATCH /profiles/B-202 -> từ chối và không thay đổi dữ liệu B
4. A thử export có cả A-101 và B-202 -> chỉ nhận phạm vi được phép
5. Thu hồi quyền của A -> yêu cầu sau thu hồi không đọc được object mới
6. Thử các trạng thái cache, phân trang, retry và API phiên bản cũ
~~~

### Ma trận kiểm thử cần có

| Mã | Điều kiện | Kết quả mong đợi và bằng chứng |
| --- | --- | --- |
| AUTHZ-01 | A đọc đối tượng của B | Bị từ chối tại server, không trả dữ liệu B; audit decision và outcome đúng |
| AUTHZ-02 | A sửa/xóa đối tượng của B | Không thay đổi dữ liệu B; kiểm tra cả tác vụ nền |
| AUTHZ-03 | A yêu cầu export gồm nhiều đối tượng khác quyền | Không xuất đối tượng vượt quyền; có đối soát số bản ghi ở test |
| AUTHZ-04 | Người dùng chưa đăng nhập | Bị chặn theo chính sách xác thực; sự kiện phân loại authentication riêng |
| AUTHZ-05 | Người dùng đổi vai trò hoặc bị thu hồi quyền | API/consumer/cache cập nhật quyền đúng thời gian mục tiêu |
| AUTHZ-06 | Tài khoản dịch vụ đọc topic không thuộc mục đích | Broker/consumer từ chối và có audit hợp lệ |
| AUTHZ-07 | Một manager xem hồ sơ ngoài đơn vị phụ trách | Kiểm tra điều kiện tổ chức/tenant, không chỉ tên vai trò |
| AUTHZ-08 | Nhân viên hỗ trợ xem hồ sơ ngoài nhiệm vụ | Cần ràng buộc nhiệm vụ hoặc cơ chế giám sát/phê duyệt thích hợp |
| AUTHZ-09 | API trả HTTP 404 khi đối tượng không thuộc quyền | Không tiết lộ nội dung hoặc sự tồn tại; audit vẫn ghi quyết định thật |
| AUTHZ-10 | Yêu cầu bị retry hoặc audit event gửi lại | Dashboard không đếm trùng trái quy tắc |
| AUTHZ-11 | API trả dữ liệu khi policy báo ALLOW do cấu hình sai | Quy trình điều tra có thể phân loại confirmed unauthorized từ bằng chứng |
| AUTHZ-12 | Lệnh export được gửi thành công nhưng job phía sau lỗi | Không suy outcome chỉ từ HTTP 202; kiểm tra file và event thực tế |
| AUTHZ-13 | Ghi audit với dữ liệu canary nhạy cảm | Log có metadata đủ điều tra nhưng không chứa payload/secret không cần |
| AUTHZ-14 | Đổi phiên bản policy hoặc triển khai dịch vụ mới | Độ phủ log, loại sự kiện và bảng tổng hợp vẫn nhất quán |

Trong môi trường thật, phải kiểm tra cả **Object Level Authorization, Function Level Authorization, thuộc tính/field-level access và tenant isolation**. Một người có quyền xem “danh sách khách hàng” chưa chắc được xem mọi trường trong từng bản ghi. Việc chỉ kiểm tra role ở giao diện không thay thế ủy quyền tại server và tầng dữ liệu.

## 13. Từ tín hiệu đến điều tra và phản ứng sự cố privacy

Khi có dấu hiệu vượt quyền, phải phân biệt **nỗ lực bị chặn** với **khả năng dữ liệu đã bị truy cập hoặc sửa**. Một chuỗi 403 có thể được xử lý như tín hiệu bảo mật; một yêu cầu đã trả hồ sơ người khác cần đánh giá tác động tới dữ liệu cá nhân.

~~~mermaid
flowchart TD
    A[Phát hiện bất thường hoặc báo cáo truy cập sai] --> B[Xác minh loại log và bằng chứng]
    B --> C{Chỉ bị chặn hay có khả năng thực thi trái quyền?}
    C -- Bị chặn --> D[Phân tích xu hướng, cải thiện policy/UX, theo dõi]
    C -- Chưa rõ / có thể thành công --> E[Kích hoạt điều tra có quyền]
    E --> F[Khoanh vùng hệ thống, đối tượng, thời gian, người nhận]
    F --> G[Giới hạn truy cập tiếp diễn và bảo toàn chứng cứ tối thiểu]
    G --> H[Đánh giá tác động quyền riêng tư và nghĩa vụ áp dụng]
    H --> I[Khắc phục, xác minh, thông báo khi cần]
    I --> J[Hậu kiểm và cập nhật chỉ số]
    D --> J
~~~

### Các câu hỏi điều tra trọng tâm

1. **Đã có thao tác trái quyền thành công chưa?** Nếu chưa biết, cần thu thập bằng chứng gì mà không lan truyền thêm dữ liệu cá nhân?
2. **Đường nào bị ảnh hưởng?** Endpoint, job, export, cache, event, quyền của tài khoản dịch vụ hay giao diện quản trị?
3. **Chủ thể/bên nhận là ai?** Có thể xác minh actor và đối tượng dữ liệu theo quyền hạn thích hợp không?
4. **Ảnh hưởng loại dữ liệu nào?** Dữ liệu liên hệ, sức khỏe, tài chính, trẻ em, vị trí hoặc thông tin nhạy cảm trong ghi chú tự do?
5. **Hậu quả tiềm ẩn là gì?** Xem trái phép, tải về, sử dụng sai mục đích, sửa/xóa hồ sơ hoặc chuyển tiếp ra bên ngoài?
6. **Rủi ro còn tiếp diễn không?** Có thể thu hồi quyền, khóa token, vô hiệu hóa export hay ngừng chia sẻ, đồng thời giữ chứng cứ hợp lệ?
7. **Những nghĩa vụ nào được kích hoạt?** Phối hợp bộ phận quyền riêng tư/pháp chế đánh giá theo pháp luật và hợp đồng áp dụng, không suy mốc thời gian chung từ dashboard.

**Không có công thức “một confirmed access = phải thông báo theo mọi luật”.** Nghĩa vụ xác minh, thông báo cho cơ quan, tổ chức liên quan hoặc người bị ảnh hưởng phụ thuộc vai trò xử lý, bối cảnh, mức rủi ro, khu vực pháp lý và quy định cụ thể. Mọi quyết định cần được ghi nhận có căn cứ, kể cả khi kết luận chưa đủ điều kiện thông báo tại thời điểm đánh giá.

## 14. Lưu ý đặc biệt: nhân viên nội bộ, tài khoản đặc quyền và quyền theo nhiệm vụ

Rủi ro không chỉ đến từ bên ngoài. Tài khoản quản trị hoặc hỗ trợ có thể có quyền kỹ thuật rộng để giải quyết sự cố, nhưng việc **dùng quyền vượt nhiệm vụ** vẫn có thể xâm phạm quyền riêng tư.

### Các lớp kiểm soát cần đối chiếu

- **Least privilege:** mỗi vai trò chỉ có quyền cần cho nhiệm vụ, giới hạn theo phạm vi khách hàng/đơn vị/tenant.
- **Just-in-time hoặc elevation có kiểm soát:** quyền cao được cấp trong thời gian và lý do cụ thể khi phù hợp.
- **Segregation of duties:** thao tác nhạy cảm hoặc export khối lượng lớn có thể cần phê duyệt/kiểm soát độc lập.
- **Purpose limitation:** có thể yêu cầu mã ticket, nhiệm vụ, ca hỗ trợ hoặc quan hệ công việc để xem hồ sơ nhạy cảm.
- **Periodic access review:** rà soát người nghỉ việc, đổi vai trò, tài khoản dịch vụ cũ và quyền không còn cần thiết.
- **Break-glass access:** đường truy cập khẩn cấp được phép theo điều kiện rõ ràng, ghi nhận đủ để hậu kiểm mà không ngăn hành động cần thiết cho an toàn.

Một sự kiện “người hỗ trợ xem 100 hồ sơ” có thể là bất thường nhưng **chưa đủ kết luận trái phép** nếu họ đang xử lý vụ việc hợp lệ. Cần review quan hệ công việc, mục đích, quyết định phân quyền và bằng chứng liên quan. Không dùng giám sát nhân viên vượt mức cần thiết hoặc công bố lịch sử truy cập chi tiết cho người không có quyền.

## 15. Quyền riêng tư của dữ liệu đo lường

Để giảm truy cập vượt quyền, tổ chức có thể muốn thu thêm IP, vị trí thiết bị, ID phiên, thói quen thao tác và lịch sử người dùng. **Công cụ đo lường không nên trở thành một hệ thống theo dõi quá mức.**

### Các nguyên tắc thực thi

1. **Thu thập metadata đúng mục đích:** actor_ref, loại thao tác, quyết định policy, trạng thái thực thi và thời điểm; chỉ giữ thông tin mạng/thiết bị khi cần và có căn cứ.
2. **Tách vai trò:** dashboard tổng hợp cho quản lý, bảng sự kiện cho nhóm điều tra có quyền, ánh xạ danh tính ở kho kiểm soát riêng.
3. **Không lưu raw payload mặc định:** nếu phải điều tra một hồ sơ cụ thể, dùng quy trình truy xuất dữ liệu có quyền và audit lại hoạt động đó.
4. **Bảo vệ log:** mã hóa, quyền truy cập theo nhiệm vụ, ghi nhận người xem, thời hạn xóa, quản lý bản xuất và backup.
5. **Hạn chế nhóm nhỏ:** không hiển thị biểu đồ theo tổ hợp thuộc tính khiến một người dễ bị nhận diện.
6. **Đảm bảo tính toàn vẹn:** sự kiện audit cần được bảo vệ trước sửa/xóa trái phép, đồng bộ thời gian và có biện pháp phát hiện mất dữ liệu.
7. **Quản lý nhà cung cấp:** nếu gửi log cho dịch vụ giám sát ngoài tổ chức, kiểm tra bên nhận, mục đích, vị trí xử lý và retention.
8. **Minh bạch và quyền của chủ thể:** xem xét nội dung thông báo, yêu cầu hợp lệ và các nghĩa vụ đối với dữ liệu cá nhân phát sinh từ chính telemetry.

**Mâu thuẫn cần xử lý:** log phải đủ tin cậy để điều tra và đáp ứng nghĩa vụ, nhưng cũng không nên lưu toàn bộ hành vi cá nhân vô hạn. Giải pháp là thiết kế field tối thiểu, phân quyền theo cấp, retention theo mục đích và ngoại lệ giữ chứng cứ được kiểm soát khi cần.

### Không sử dụng số đo để tạo động cơ sai

Nếu KPI chỉ khen “càng ít denied requests càng tốt”, đội sản phẩm có thể vô tình giảm logging, bỏ policy check hoặc mở quyền quá rộng. Ngược lại, KPI thưởng “càng nhiều lần chặn càng tốt” có thể khuyến khích hệ thống từ chối người dùng hợp lệ. Nên đo **tính chính xác của quyền**, **khả năng phát hiện**, **khả năng ngăn truy cập sai**, **phạm vi ảnh hưởng** và **hiệu quả khắc phục** cùng nhau.

## 16. Tình huống thực tế giả lập: xuất nhầm dữ liệu khách hàng

**Bối cảnh:** một dịch vụ hỗ trợ khách hàng cho phép nhân viên export danh sách ticket được phân công. Thực tế, API kiểm tra quyền xem chức năng export nhưng **không lọc bản ghi theo nhóm phụ trách**. Trong đợt rà soát, một nhân viên có quyền hợp lệ với chức năng xuất đã tạo tệp chứa ticket của đơn vị khác.

### Dấu hiệu ban đầu

Hệ thống có một request HTTP 200 cho /support/export và ghi thành công. Dashboard chỉ xem HTTP 403 ghi nhận **0 denied attempts** ở endpoint đó trong ngày. Điều này không phản ánh thực tế: server đã cho phép một export vượt phạm vi dữ liệu.

### Cách đo và xác minh

| Bước | Hành động | Bằng chứng hoặc đầu ra |
| --- | --- | --- |
| 1 | Xác nhận quyền của nhân viên tại thời điểm thao tác | Vai trò, nhóm phụ trách, phạm vi bản ghi theo chính sách |
| 2 | Xác định file export thực tế gồm loại và số bản ghi nào | Metadata export; đối soát đối tượng trong vùng có quyền |
| 3 | Kiểm tra ai đã tải hoặc nhận tệp | Job result, access log, chia sẻ và bản sao theo phạm vi điều tra |
| 4 | Phân biệt lỗi chính sách với truy cập trái phép đã xác nhận | Có thể kết luận theo bằng chứng thay vì status 200/403 |
| 5 | Ngăn tái diễn | Dừng/giới hạn export sai quyền; bổ sung filter theo tenant/team và kiểm tra từng object |
| 6 | Đánh giá tác động | Loại dữ liệu cá nhân, số người duy nhất, nơi nhận, khả năng dùng sai |
| 7 | Kiểm thử lại | Tài khoản thử team A không thể export dữ liệu team B; đo audit và hiệu lực phân quyền |

### Tại sao chỉ số ban đầu đánh lừa?

**Số denied attempts bằng 0** vì không có policy từ chối. Đây chính là lỗi phân quyền: hệ thống **không kiểm tra đủ**. KPI cần bổ sung độ phủ kiểm soát theo đối tượng và số truy cập trái phép được xác nhận qua review/test, không chỉ dựa vào tỷ lệ 403.

Hậu kiểm còn cần hỏi: vì sao policy chỉ kiểm tra quyền cấp chức năng, vì sao contract test không bao phủ dữ liệu trong export, ai được thêm trường vào tệp và liệu có luồng tương tự trong các báo cáo, API batch hoặc job khác không?

### Cách viết phát hiện phù hợp

> Trong môi trường giả lập, quyền export được kiểm tra ở cấp chức năng nhưng không giới hạn tập bản ghi theo nhóm phụ trách. Một thao tác được đánh dấu thành công đã tạo tệp gồm dữ liệu ngoài phạm vi tài khoản thử. Cần sửa bộ lọc quyền ở phía server, kiểm chứng từng bản ghi trong tệp export và đánh giá dữ liệu đã được truy cập ở hệ thống thực tế theo phạm vi được phê duyệt.

Không được từ mã nguồn hoặc một bài test giả lập kết luận ngay có bao nhiêu khách hàng thật bị lộ. Phải xác minh bằng chứng từ môi trường tương ứng và quy trình ứng phó.

## 17. Cách chuyển chỉ số thành vòng lặp cải tiến

Đo lường chỉ có giá trị khi dẫn tới hành động **giảm rủi ro và tránh tái diễn**, không dừng ở việc làm dashboard đẹp.

~~~mermaid
flowchart LR
    A[Chuẩn hóa chính sách và điểm đo] --> B[Thu thập audit metadata tối thiểu]
    B --> C[Đối soát và phân loại nghi vấn]
    C --> D[Điều tra, xác minh hậu quả]
    D --> E[Ưu tiên khắc phục theo rủi ro]
    E --> F[Kiểm thử phân quyền và luồng dữ liệu]
    F --> G[Đo lại, rà soát coverage]
    G --> A
~~~

### Mẫu bảng theo dõi hành động

| Phát hiện | Giả thuyết nguyên nhân | Hành động | Chủ sở hữu | Bằng chứng đóng việc |
| --- | --- | --- | --- | --- |
| 403 tăng sau đổi vai trò | Client dùng phiên/quyền cũ hoặc cache chưa đồng bộ | Kiểm tra thu hồi phiên, UX và policy | App + IAM | Test đổi vai trò và đối soát log |
| Export ngoài phạm vi được phép | Thiếu object-level/tenant authorization | Bổ sung filter server-side và test chéo tenant | API owner | Test BOLA/export không có bản ghi B |
| Không biết job nền đã truy cập gì | Thiếu audit cho consumer/service account | Bổ sung điểm đo tối thiểu | Platform team | Test có event ở đường job và retention phù hợp |
| Một event bị đếm ba lần | Log trùng qua nhiều nguồn | Chuẩn hóa ID và phép de-dup | Observability team | Đối soát số quyết định với fixture |
| Không biết số người ảnh hưởng | Thiếu cách map object sang chủ thể | Thiết kế truy vấn điều tra có quyền | Privacy + Data owner | Diễn tập đếm người duy nhất không đưa PII lên dashboard |
| Quyền quản trị quá rộng | Quyền mặc định không được rà soát | Least privilege, JIT và access review | IAM + Data owner | Bằng chứng thay đổi role và review định kỳ |

### Chu kỳ xem lại gợi ý

Các nhóm có thể định nghĩa nhịp vận hành khác nhau, ví dụ:

- **Gần thời gian thực:** theo dõi tín hiệu truy cập bất thường nghiêm trọng và tình trạng pipeline ghi audit.
- **Hàng tuần:** review nhóm bất thường, false positive, các lỗi đang tái diễn, tác động từ release.
- **Hàng tháng hoặc theo chu kỳ quản trị:** xem xu hướng đã chuẩn hóa theo lưu lượng, coverage các endpoint nhạy cảm, hiệu lực hành động khắc phục, quyền tài khoản dịch vụ.
- **Sau sự cố hoặc thay đổi lớn:** cập nhật threat model, bảng quyền, DPIA/bản đồ dữ liệu và ca kiểm thử hồi quy.

Các nhịp này chỉ là ví dụ tổ chức công việc; không phải mốc pháp lý bắt buộc. Thời hạn ứng phó sự cố, thông báo và lưu giữ phải theo quy định, hợp đồng và mức rủi ro áp dụng.

## 18. Bài tập áp dụng và câu hỏi tự kiểm tra

### Bài tập A — Đọc dashboard cho đúng

Trong tuần này, một hệ thống tăng từ 100 lên 600 denied decisions, trong khi tổng authorization decisions tăng từ 10.000 lên 60.000. Có thể kết luận tình hình truy cập vượt quyền xấu đi sáu lần không?

*Gợi ý:* số tuyệt đối tăng sáu lần nhưng tỷ lệ đều là \(1\%\). Cần xem loại request, policy, log coverage, người gọi, release và dấu hiệu nguy cơ thực tế; không kết luận chỉ từ tổng. Nếu hệ thống mới ghi nhận đầy đủ hơn, mức tăng có thể phản ánh **khả năng quan sát**, không phải hành vi xấu hơn.

### Bài tập B — Truy cập thành công nhưng trái quyền

Một tài khoản thử trong tenant A gọi GET /users/tenant-b-test-user và nhận HTTP 200 cùng dữ liệu của tài khoản thử thuộc tenant B. Access log không có 403.

*Gợi ý:* đây là bằng chứng lỗi phân quyền trong **môi trường thử**. Nên kiểm tra object-level/tenant authorization, log decision và đường dữ liệu; không dùng hồ sơ thật để thử hoặc suy ra tác động production khi chưa có bằng chứng.

### Bài tập C — Báo cáo số người bị ảnh hưởng

Một bản export có 2.000 dòng nhưng mỗi khách hàng có thể có nhiều giao dịch. Đội hỗ trợ đưa ra thông báo “2.000 khách hàng bị ảnh hưởng” mà chưa đối soát.

*Gợi ý:* phân biệt dòng, đối tượng và người duy nhất; xác minh quyền truy cập file, dữ liệu thực sự trong tệp và số chủ thể trong vùng xử lý có thẩm quyền. Nếu chưa biết, ghi **chưa xác định**, không dùng một giá trị đo thô để thông báo như con số cuối.

### Bài tập D — KPI có động cơ sai

Sau khi tăng chỉ tiêu “giảm số 403”, nhóm phát triển bỏ một lần kiểm tra đối tượng ở API. Số 403 giảm mạnh.

*Gợi ý:* đây là ví dụ **Goodhart's law** trong đo lường: tối ưu một con số có thể làm hỏng mục tiêu bảo vệ. Cần đo coverage, test BOLA và confirmed unauthorized access, xem lại việc bỏ check và trách nhiệm code review.

### Bài tập E — Quyền hợp lệ nhưng mục đích sai

Nhân viên hỗ trợ có thể mở nhiều hồ sơ khách hàng để xử lý ticket. Hệ thống phát hiện một lượt xem không gắn với ticket được phân công.

*Gợi ý:* đây là **nghi vấn**, chưa đủ kết luận trái phép; kiểm tra nhiệm vụ hợp lệ, break-glass hoặc tình huống hỗ trợ chưa cập nhật hệ thống. Cần quy trình review có quyền, tránh theo dõi nhân viên vượt mức hoặc gắn nhãn vi phạm khi chưa có bằng chứng.

## 19. Checklist đo lường số lần truy cập vượt quyền

### Định nghĩa và dữ liệu đầu vào

- [ ] Phân biệt sự kiện xác thực lỗi, bị từ chối quyền, nghi vấn, truy cập trái phép thành công và vụ việc đã xác nhận.
- [ ] Đã xác định rõ đơn vị đếm: request, decision, operation, case, object hay người bị ảnh hưởng.
- [ ] Biết mẫu số, phạm vi dịch vụ, thời gian, điểm kiểm soát và trạng thái thực thi khi tính tỷ lệ.
- [ ] Không xem 401/403 là toàn bộ truy cập vượt quyền và không xem 200 là bằng chứng hợp lệ.
- [ ] Có bảng quyền theo đối tượng, thao tác, tenant, nhiệm vụ và mục đích khi cần.

### Khả năng quan sát và chất lượng phép đo

- [ ] Các đường nhạy cảm gồm API, batch, export, event, file, tài khoản dịch vụ và quản trị được đánh giá độ phủ audit.
- [ ] Audit event ghi metadata tối thiểu, policy version, quyết định và kết quả thực tế.
- [ ] Có quy tắc de-dup cho event, operation và case; không đếm retry/sự kiện gửi lại như vụ mới.
- [ ] Phân biệt ngày xảy ra và ngày xác nhận khi tổng hợp vụ việc.
- [ ] Có kiểm tra hỏng pipeline, thiếu event, lệch thời gian và thay đổi phiên bản policy.
- [ ] Dashboard chỉ hiển thị dữ liệu tổng hợp phù hợp và không làm lộ danh tính/nhóm nhỏ ngoài quyền.

### Điều tra và cải tiến

- [ ] Mọi confirmed unauthorized access có bằng chứng review, owner và phạm vi ảnh hưởng theo khả năng xác minh.
- [ ] Số chủ thể bị ảnh hưởng được đối soát riêng, không tự suy từ số request hoặc số dòng.
- [ ] Các trường hợp nghi ngờ/không đủ chứng cứ được ghi đúng trạng thái, không ép về 0 hoặc xác nhận sai.
- [ ] Test BOLA/IDOR, export, tenant, đổi vai trò, cache và quyền theo nhiệm vụ được dùng định kỳ với dữ liệu giả.
- [ ] Sự cố có nguy cơ ảnh hưởng dữ liệu cá nhân được chuyển quy trình đánh giá tác động và nghĩa vụ thông báo theo quy định áp dụng.
- [ ] Có kế hoạch sửa quyền, mục đích, log và quy trình với người phụ trách, thời hạn và test xác nhận.
- [ ] Đã bảo vệ chính dữ liệu audit: phân quyền, mã hóa, retention, quyền dữ liệu, chia sẻ cho bên thứ ba và dọn bằng chứng.
- [ ] KPI được xem cùng coverage, số truy cập trái phép đã xác nhận, rủi ro đối với người và hiệu lực khắc phục, không chỉ số 403.

**Ghi nhớ:** “số lần truy cập vượt quyền” chỉ là một chỉ số hữu ích khi biết **đang đếm điều gì**. Nỗ lực bị chặn, kiểm tra quyền sai, truy cập thành công trái quyền và số người bị ảnh hưởng là những thực thể khác nhau. Một hệ thống bảo vệ quyền riêng tư tốt cần **chặn đúng, phát hiện đúng, đo đúng và cải tiến liên tục**, đồng thời bảo đảm công cụ giám sát không thu thập hoặc chia sẻ thêm dữ liệu cá nhân ngoài mục đích.
