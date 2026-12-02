# Phân loại trong Zero Trust

## 1. Bối cảnh và mục tiêu

Trong mô hình bảo mật dựa trên ranh giới mạng truyền thống, một người dùng hoặc dịch vụ đã vào được mạng nội bộ có thể được mặc định tin cậy quá mức. Điều này đặc biệt nguy hiểm khi dữ liệu được sao chép giữa API, cơ sở dữ liệu, công cụ phân tích, kho lưu trữ, log và môi trường kiểm thử. Một tài khoản hợp lệ vẫn có thể bị chiếm quyền; một thiết bị nội bộ vẫn có thể nhiễm mã độc; một nhân viên có quyền xem một phần hồ sơ không có nghĩa là được tải toàn bộ hồ sơ.

**Zero Trust** đặt trọng tâm vào việc bảo vệ từng tài nguyên, không trao quyền chỉ vì vị trí mạng. Mỗi yêu cầu truy cập phải được đánh giá theo danh tính, quyền hạn, trạng thái thiết bị, ngữ cảnh, rủi ro và chính sách hiện hành. Với tài nguyên dữ liệu, **nhãn phân loại** là một trong những thuộc tính quan trọng để quyết định ai được xem dữ liệu nào, vì mục đích gì, trong điều kiện nào và với mức chi tiết bao nhiêu.

Bài học thuộc module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hướng tới khả năng thiết kế chính sách phân loại và tối thiểu hóa dữ liệu xuyên suốt vòng đời: kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, giới hạn thu thập, lưu giữ, xóa, đồng thời bảo vệ dữ liệu trong log, bản sao và môi trường kiểm thử.

Sau bài học, người học có thể:

- Phân biệt **phân loại dữ liệu** với xác thực, phân quyền vai trò và mã hóa.
- Xây dựng bộ nhãn có tiêu chí rõ ràng, áp dụng từ cấp trường dữ liệu tới tệp, tập dữ liệu và bản sao.
- Biến nhãn phân loại thành điều kiện của chính sách truy cập Zero Trust theo ngữ cảnh.
- Thiết kế các biện pháp giảm mức lộ dữ liệu: từ chối, lọc trường, masking, giới hạn xuất dữ liệu, retention và xóa.
- Nhận biết lỗi phổ biến khi nhãn bị thiếu, thất lạc khi sao chép, bị hạ mức sai hoặc không được thực thi ở các đường truy cập phụ.

## 2. Phân loại dữ liệu đóng vai trò gì trong Zero Trust?

**Phân loại dữ liệu (data classification)** là quá trình xác định mức độ nhạy cảm và tác động nếu dữ liệu bị truy cập, tiết lộ, sửa đổi hoặc mất ngoài dự kiến. Kết quả thường được biểu diễn bằng một **nhãn phân loại (classification label)** cùng các thuộc tính bổ sung như loại dữ liệu, chủ sở hữu, mục đích sử dụng và thời hạn lưu giữ.

Ví dụ, một phiếu hỗ trợ khách hàng có thể chứa nội dung yêu cầu thông thường, số điện thoại và thông tin xác minh danh tính. Ba trường này không nhất thiết có cùng độ nhạy cảm. Nếu toàn bộ phiếu được xem như một khối “nội bộ”, hệ thống có thể cấp nhiều dữ liệu cá nhân hơn nhu cầu xử lý thực tế.

Trong Zero Trust, phân loại bổ sung câu trả lời cho câu hỏi **“Tài nguyên này cần được bảo vệ ở mức nào?”**. Hệ thống vẫn phải xét các câu hỏi khác:

| Câu hỏi khi ra quyết định | Ví dụ thuộc tính | Vai trò |
| --- | --- | --- |
| Ai đang yêu cầu? | Danh tính đã xác thực, nhóm, vai trò, thuộc tính công việc | Xác định chủ thể và quyền được giao |
| Đang truy cập cái gì? | Nhãn phân loại, loại dữ liệu, chủ sở hữu, tập trường | Xác định rủi ro và mức bảo vệ của tài nguyên |
| Để làm gì? | Mục đích hỗ trợ khách hàng, vận hành, kiểm toán | Giới hạn việc sử dụng đúng mục đích được chấp thuận |
| Trong hoàn cảnh nào? | Thiết bị được quản lý, tín hiệu rủi ro, thời điểm, phiên | Áp dụng điều kiện động, giảm tin cậy khi rủi ro tăng |
| Được thực hiện thao tác nào? | Đọc, sửa, tìm kiếm, tải xuống, chia sẻ, xóa | Giới hạn quyền tới đúng hành động cần thiết |
| Được nhận bao nhiêu dữ liệu? | Các trường được phép, số bản ghi, mức masking | Thực hiện nguyên tắc tối thiểu hóa dữ liệu |

Ba khái niệm dễ nhầm lẫn cần được tách bạch:

1. **Nhãn phân loại** mô tả tính nhạy cảm của tài nguyên; nó không tự cấp quyền truy cập.
2. **Mức cho phép/thuộc tính của chủ thể** mô tả một điều kiện để xét quyền; một người có mức cho phép cao không mặc nhiên có nhu cầu xem mọi dữ liệu ở mức thấp hơn.
3. **Quyết định truy cập** được tính từ chính sách, nhiều thuộc tính và ngữ cảnh tại thời điểm yêu cầu; kết quả có thể là từ chối hoặc cho phép với điều kiện, ví dụ chỉ trả các trường đã che.

**Nguyên tắc cốt lõi:** nhãn giúp hệ thống hiểu tài nguyên, nhưng cơ chế thực thi chính sách phải đảm bảo quyền tối thiểu, mục đích hợp lệ và kiểm tra liên tục. Phân loại đơn thuần không đủ để tạo thành Zero Trust.

## 3. Thiết kế hệ thống nhãn phân loại

### 3.1. Một bộ nhãn tham khảo

Không có một danh sách nhãn bắt buộc cho mọi tổ chức. Bảng sau là ví dụ để triển khai và phải được hiệu chỉnh theo rủi ro, hợp đồng, yêu cầu pháp lý và đặc thù ngành:

| Nhãn | Đặc điểm | Ví dụ | Kiểm soát điển hình |
| --- | --- | --- | --- |
| `PUBLIC` – Công khai | Đã được phê duyệt để phổ biến rộng rãi | Tài liệu hướng dẫn sản phẩm đã xuất bản | Quản lý tính toàn vẹn, quy trình phê duyệt công bố |
| `INTERNAL` – Nội bộ | Chỉ dành cho nhân sự/hệ thống được phép trong tổ chức | Quy trình xử lý yêu cầu nội bộ, lịch vận hành | Danh tính hợp lệ, giới hạn chia sẻ ngoài tổ chức |
| `CONFIDENTIAL` – Mật | Rò rỉ có thể gây thiệt hại đáng kể hoặc vi phạm cam kết | Hợp đồng chưa công bố, hồ sơ khách hàng có thông tin liên hệ | Quyền theo nhiệm vụ, mã hóa, giám sát truy cập, hạn chế xuất |
| `RESTRICTED` – Hạn chế nghiêm ngặt | Dữ liệu rất nhạy cảm, tác động cao nếu lộ lọt | Thông tin xác minh danh tính, khóa bí mật, dữ liệu sức khỏe nhạy cảm khi có | Chính sách cụ thể cho từng mục đích, kiểm soát mạnh thiết bị/phiên, masking, kiểm toán và hạn chế sao chép |

Các ví dụ chỉ là hướng dẫn. Số điện thoại, mã định danh hoặc hồ sơ sức khỏe có thể thuộc nhóm nhãn khác nhau tùy bối cảnh và quy định áp dụng. **Phân loại không thay thế việc nhận diện dữ liệu cá nhân, bí mật kinh doanh hay nghĩa vụ theo luật.** Một dữ liệu có thể mang đồng thời nhiều nhãn thuộc những trục khác nhau.

Nên duy trì ít nhất hai chiều thông tin:

- **Mức nhạy cảm:** `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`.
- **Loại dữ liệu/nghĩa vụ:** `personal_data`, `payment`, `credential`, `contract`, `business_secret`, `regulated`, v.v.

Mức nhạy cảm chủ yếu hướng dẫn độ chặt của kiểm soát. Loại dữ liệu và nghĩa vụ quyết định biện pháp chuyên biệt, chẳng hạn không đưa thông tin xác thực vào log, áp dụng thời hạn lưu giữ cho hồ sơ hoặc xử lý yêu cầu xóa dữ liệu cá nhân.

### 3.2. Phân loại theo rủi ro và mục đích

Đối với từng tài sản dữ liệu, người chịu trách nhiệm dữ liệu (**data owner**) nên xem xét:

1. **Nguồn gốc:** dữ liệu do khách hàng cung cấp, hệ thống sinh ra, đối tác chuyển giao hay tổng hợp từ nguồn khác?
2. **Nội dung:** có định danh cá nhân, thông tin tài chính, bí mật xác thực, dữ liệu thuộc hợp đồng hoặc dữ liệu có thể kết hợp để tái nhận diện không?
3. **Tác động:** mất bí mật, sai lệch hoặc mất tính sẵn sàng gây hậu quả gì cho cá nhân, tổ chức và nghĩa vụ pháp lý?
4. **Mục đích hợp lệ:** những nghiệp vụ nào cần dùng dữ liệu? Có trường nào được thu thập nhưng không cần cho mục đích đó?
5. **Phạm vi chia sẻ:** bộ phận, dịch vụ, nhà cung cấp hoặc bên thứ ba nào thực sự cần truy cập?
6. **Vòng đời:** cần giữ trong bao lâu, ai chịu trách nhiệm xóa, bản sao và bản sao lưu xử lý ra sao?

Một tài sản chưa được xác định nhãn **không nên mặc định thành `PUBLIC`**. Chính sách có thể tạm chặn sử dụng, chuyển vào vùng chờ phân loại hoặc gán một mức bảo vệ an toàn theo quy định của tổ chức. Việc hạ nhãn cần có căn cứ và phê duyệt; một dịch vụ tiêu thụ dữ liệu không được tự ý giảm nhãn chỉ để vượt qua kiểm soát.

### 3.3. Nhãn và metadata đi kèm

Một tài nguyên có thể được mô tả như sau (đây là dữ liệu minh họa, không phải chuẩn metadata phổ quát):

```yaml
resource:
  id: support-ticket-482
  owner: customer-support
  classification: CONFIDENTIAL
  categories: [personal_data, contact_information]
  allowed_purposes: [resolve_support_request]
  region: VN
  retention_policy: support-ticket-180-days
  lineage: [customer-support-api]
  fields:
    ticket_id: INTERNAL
    issue_summary: INTERNAL
    customer_phone: CONFIDENTIAL
    identity_document: RESTRICTED
```

Ý nghĩa của các trường:

- `owner` xác định ai chịu trách nhiệm định nghĩa và rà soát nhãn.
- `classification` ở cấp tài nguyên thể hiện mức bảo vệ cho tài nguyên tổng thể; có thể bằng mức nghiêm ngặt nhất của các trường được đóng gói bên trong.
- `categories` hỗ trợ chính sách dành riêng cho dữ liệu cá nhân, thông tin xác thực hoặc loại dữ liệu có yêu cầu đặc biệt.
- `allowed_purposes` gắn sử dụng dữ liệu với mục đích nghiệp vụ được chấp thuận.
- `retention_policy` tham chiếu quy tắc hết hạn/xóa được quản lý tập trung.
- `lineage` hỗ trợ truy vết dữ liệu đã đi qua hệ thống nào để cập nhật nhãn, thu hồi hoặc xóa bản sao.

Tránh đặt giá trị dữ liệu nhạy cảm thực tế vào chính metadata, tên tệp hay nhãn. Metadata cũng cần kiểm soát truy cập vì thông tin về sự tồn tại và cấu trúc tài nguyên có thể nhạy cảm.

## 4. Kiến trúc thực thi chính sách trong Zero Trust

Theo mô hình tham chiếu Zero Trust của NIST SP 800-207, có thể phân biệt thành phần **ra quyết định chính sách** với thành phần **thực thi quyết định**. Tên gọi triển khai cụ thể tùy hệ thống, nhưng các vai trò thường được hiểu như sau:

- **Policy Engine (PE):** đánh giá tín hiệu và chính sách để quyết định cho phép hay từ chối.
- **Policy Administrator (PA):** thực hiện việc thiết lập, điều chỉnh hoặc kết thúc đường truy cập theo quyết định của PE.
- **Policy Enforcement Point (PEP):** chặn hoặc cho phép luồng truy cập tại điểm thực thi, chẳng hạn cổng API, proxy, lớp dịch vụ hoặc cổng truy cập dữ liệu.
- **Nguồn thuộc tính:** danh tính, tình trạng thiết bị, nhãn dữ liệu, chính sách mục đích, tín hiệu rủi ro và các thông tin cần thiết khác.

```mermaid
flowchart LR
    U["Người dùng / Dịch vụ"] -->|"Yêu cầu đọc dữ liệu"| PEP["PEP: API / data gateway"]
    PEP -->|"Yêu cầu đánh giá"| PE["Policy Engine"]
    IAM["Danh tính & thuộc tính chủ thể"] --> PE
    POSTURE["Tình trạng thiết bị / rủi ro"] --> PE
    CATALOG["Catalog dữ liệu & nhãn phân loại"] --> PE
    POLICY["Chính sách quyền, mục đích, retention"] --> PE
    PE -->|"Quyết định"| PA["Policy Administrator"]
    PA -->|"Thiết lập / chấm dứt quyền truy cập"| PEP
    PEP -->|"Truy cập được kiểm soát"| DATA[("Kho dữ liệu")]
    PEP -->|"Sự kiện kiểm toán tối thiểu"| AUDIT["Audit / Giám sát"]
```

Sơ đồ mô tả logic, không yêu cầu mỗi khối là một dịch vụ độc lập. Trong một ứng dụng nhỏ, các vai trò có thể được tích hợp; trong hệ thống lớn, quyết định và thực thi có thể phân tán. Khi cần lọc dữ liệu ở cấp trường/bản ghi, nơi trả dữ liệu vẫn phải áp dụng đầy đủ giới hạn đã quyết định, kể cả khi truy cập đi qua nhiều lớp.

Ví dụ: nhân viên chăm sóc khách hàng đăng nhập hợp lệ để xem một phiếu hỗ trợ. PE có thể xác nhận quyền đọc `issue_summary`, nhưng chỉ cho xem `customer_phone` dưới dạng che số và từ chối hoàn toàn `identity_document`. Việc người đó dùng VPN công ty hoặc đã đăng nhập thành công không tự mở toàn bộ hồ sơ.

### 4.1. Nhãn là thuộc tính trong quyết định ABAC

**Attribute-Based Access Control (ABAC)** kiểm tra nhiều thuộc tính của chủ thể, tài nguyên, hành động và môi trường. Nhãn phân loại của dữ liệu thường nằm trong nhóm thuộc tính tài nguyên.

Một quyết định có thể được mô hình hóa như sau:

```text
decision = evaluate(
    subject = {identity, role, team, verified_session},
    resource = {classification, categories, owner, allowed_purposes},
    action = {read, export, modify, delete},
    context = {requested_purpose, device_posture, risk, time}
)
```

Kết quả cần đủ chi tiết cho điểm thực thi, ví dụ: `DENY`, hoặc `ALLOW` cùng các ràng buộc `allowed_fields`, `row_filter`, `masking_rules`, `export_allowed`, `expiry`. Nếu bộ thực thi không có khả năng áp dụng ràng buộc bắt buộc thì phải từ chối hoặc chuyển sang đường xử lý đã được kiểm soát.

### 4.2. Xác minh liên tục và quyền theo ngữ cảnh

“Liên tục” không nhất thiết có nghĩa là thực hiện xác thực đầy đủ trên từng byte dữ liệu. Hệ thống cần xác định điểm và tần suất đánh giá lại hợp lý: khi mở phiên, gọi API, truy cập tài nguyên nhạy cảm, thay đổi trạng thái thiết bị, tăng rủi ro, đổi vai trò hoặc khi quyền hết hạn. Một quyết định đã cấp trước đó không bảo đảm tiếp tục hợp lệ nếu ngữ cảnh thay đổi.

Mỗi hành động có thể có chính sách khác nhau. Quyền `read` không mặc nhiên bao gồm `export`, `share`, `bulk_download` hoặc `delete`. Thao tác xuất dữ liệu với số lượng lớn thường cần ràng buộc chặt hơn việc xem một bản ghi đơn lẻ.

## 5. Từ nhãn phân loại đến chính sách truy cập

### 5.1. Ma trận chính sách minh họa

Giả sử hệ thống hỗ trợ khách hàng chứa bốn nhóm dữ liệu. Ma trận dưới đây biểu diễn một **chính sách ví dụ**, không phải danh sách quyền chuẩn cho mọi tổ chức.

| Chủ thể và mục đích | Dữ liệu `INTERNAL` | Dữ liệu `CONFIDENTIAL` | Dữ liệu `RESTRICTED` | Xuất hàng loạt |
| --- | --- | --- | --- | --- |
| Nhân viên hỗ trợ, xử lý phiếu được giao | Đọc nội dung phiếu | Chỉ các trường cần thiết; số liên hệ có thể bị che | Từ chối, trừ luồng xác minh được ủy quyền riêng | Từ chối mặc định |
| Chuyên viên xác minh, mục đích xác minh danh tính | Đọc thông tin liên quan | Chỉ trường phục vụ xác minh | Quyền ngắn hạn, thiết bị phù hợp, kiểm toán, giới hạn phạm vi | Từ chối mặc định |
| Dịch vụ thống kê, mục đích báo cáo | Dữ liệu tổng hợp phù hợp | Chỉ dữ liệu đã giảm định danh/tối thiểu theo chính sách | Từ chối dữ liệu thô | Chỉ xuất tập kết quả được duyệt |
| Tài khoản khách hàng | Chỉ tài nguyên của chính mình theo chính sách | Trường thuộc hồ sơ của mình nếu đã xác thực phù hợp | Theo luồng xác minh riêng, nếu được phép | Giới hạn định dạng/phạm vi và tốc độ |

Trong thực tế, chính sách nên đưa thêm điều kiện **phạm vi sở hữu** (`tenant_id`, phiếu được giao, quan hệ khách hàng), **mục đích**, **trạng thái thiết bị**, **rủi ro** và **thời hạn**. Phân loại cao chỉ làm tăng yêu cầu bảo vệ; nó không xác định đủ người được quyền truy cập.

### 5.2. Ví dụ logic quyết định và biến đổi dữ liệu

Giả sử API trả một phiếu hỗ trợ. Các bước sau là *pseudocode* có chủ đích để minh họa thứ tự kiểm soát; khi triển khai thực tế cần ràng buộc kiểu dữ liệu, chính sách trung tâm, xử lý lỗi và kiểm tra chặt chẽ hơn.

```text
function authorizeAndProject(request, ticket):
    if not request.identity.isAuthenticated:
        return DENY("unauthenticated")

    if ticket.classification is UNKNOWN:
        return DENY("unclassified_resource")

    if not isAssignedToTicket(request.identity, ticket.id):
        return DENY("out_of_scope")

    if request.purpose != "resolve_support_request":
        return DENY("purpose_not_allowed")

    if request.action != "read":
        return DENY("action_not_allowed")

    if not sessionAndDeviceMeetPolicy(request, ticket.classification):
        return DENY("insufficient_assurance")

    allowedFields = {"ticket_id", "issue_summary", "status"}

    if request.role == "support_agent":
        allowedFields += {"customer_phone_masked"}

    # Projection phải diễn ra ở backend trước khi dữ liệu ra khỏi vùng tin cậy.
    result = projectOnly(ticket, allowedFields)
    audit({actorId: request.identity.id,
           resourceId: ticket.id,
           action: request.action,
           decision: "allow",
           purpose: request.purpose})
    return ALLOW(result)
```

Điểm đáng chú ý: phía máy chủ chọn **danh sách trường được phép** rồi mới tạo phản hồi. Việc tải toàn bộ hồ sơ về trình duyệt và chỉ ẩn trường bằng giao diện không bảo vệ được dữ liệu. Tương tự, truy vấn SQL `SELECT *` rồi mới lọc ở trình duyệt, xuất CSV hoặc gửi vào hệ thống logging có thể làm lộ dữ liệu trước khi masking phát huy tác dụng.

Với thao tác bị từ chối, hệ thống cũng cần ghi sự kiện kiểm toán có kiểm soát, nhưng **không ghi giá trị trường bị từ chối**. Quyết định từ chối có thể được trình bày cho người dùng bằng thông báo ngắn, tránh tiết lộ sự tồn tại hoặc loại dữ liệu nhạy cảm nếu chính metadata đó phải được bảo vệ.

### 5.3. Kiểm soát tương ứng với nhãn

Nhãn có thể kích hoạt nhiều lớp bảo vệ, chứ không chỉ bật/tắt quyền đọc:

| Lớp kiểm soát | Ứng dụng của phân loại | Lưu ý triển khai |
| --- | --- | --- |
| Phân quyền | Kiểm tra quyền theo nhãn, mục đích, chủ thể, ngữ cảnh | Mặc định từ chối khi không thể xác minh điều kiện bắt buộc |
| Giảm dữ liệu trả về | Lọc hàng, chọn trường, masking, tổng hợp | Áp dụng tại backend hoặc tầng dữ liệu được kiểm soát |
| Mã hóa | Chọn yêu cầu bảo vệ khi truyền và lưu trữ | Mã hóa không biến dữ liệu nhạy cảm thành dữ liệu công khai |
| Kiểm soát sao chép/chia sẻ | Hạn chế download, export, kết nối bên thứ ba | Phân biệt rõ xem trực tiếp với xuất hàng loạt |
| Ghi log và giám sát | Tạo sự kiện truy cập theo mức rủi ro | Không ghi payload nhạy cảm hay bí mật xác thực |
| Retention và xóa | Áp chính sách lưu giữ theo loại dữ liệu/mục đích | Bao phủ cả bản sao, cache, chỉ mục và bản sao lưu theo quy trình |
| Dữ liệu phát triển/kiểm thử | Tạo dữ liệu tổng hợp hoặc dữ liệu đã xử lý phù hợp | Không mặc định sao chép dữ liệu sản xuất xuống môi trường thử nghiệm |

## 6. Phân loại trong toàn bộ vòng đời dữ liệu

Phân loại có tác dụng khi nhãn tiếp tục đi cùng dữ liệu qua các bước **thu thập → xử lý → lưu trữ → chia sẻ → lưu giữ → xóa**. Một bảng đã gắn nhãn vẫn có thể trở thành nguồn rò rỉ nếu bản xuất, log hoặc bản sao không nhận được kiểm soát tương ứng.

### 6.1. Kiểm kê và giới hạn thu thập

Bước đầu tiên là xác định dữ liệu nào tồn tại, ai chịu trách nhiệm và dữ liệu chảy qua những hệ thống nào. Có thể lập danh mục gồm `asset_id`, chủ sở hữu, nguồn, nhãn, loại dữ liệu, mục đích, người nhận, hệ thống lưu trữ và chính sách retention.

Ở đây, **tối thiểu hóa dữ liệu (data minimization)** bắt đầu ngay từ thiết kế biểu mẫu và API: chỉ thu thập trường thực sự cần cho mục đích đã xác định. Không nên thu thập ảnh giấy tờ chỉ vì “có thể cần sau này” nếu nghiệp vụ hiện tại chỉ cần mã phiếu hỗ trợ. Ít dữ liệu được thu thập hơn đồng nghĩa ít đối tượng cần phân loại, kiểm soát, sao lưu và xóa hơn.

Khi rà soát một trường dữ liệu, hãy hỏi: trường này hỗ trợ thao tác nào, có phương án ít nhạy cảm hơn không, ai dùng, dùng trong bao lâu và có cần lưu giá trị thô không?

### 6.2. Gắn nhãn tại đúng độ hạt

Nhãn có thể gắn ở các cấp khác nhau:

- **Trường/cột:** ví dụ `customer_phone` là `CONFIDENTIAL`, `identity_document` là `RESTRICTED`.
- **Bản ghi/hàng:** bản ghi gắn với một vụ việc đặc biệt có thể cần điều kiện truy cập riêng dù thuộc cùng bảng.
- **Bảng, đối tượng, tệp, tài liệu:** cấp bảo vệ tổng thể phải phản ánh dữ liệu thực sự chứa bên trong.
- **Tập dữ liệu, báo cáo, bản xuất:** nhãn được xác định từ nguồn và kết quả biến đổi, không chỉ từ tên báo cáo.

Khi nhiều trường được đóng gói thành một tệp không thể kiểm soát riêng theo trường, chính sách an toàn thường lấy **mức nghiêm ngặt nhất** trong các thành phần làm nhãn bảo vệ của toàn bộ tệp. Điều đó không có nghĩa mọi trường bên trong đều trở thành nhạy cảm như nhau; hệ thống vẫn cần metadata chi tiết để áp dụng tối thiểu hóa khi có thể.

### 6.3. Lan truyền nhãn và chống hạ mức sai

Khi dữ liệu được nhân bản, tổng hợp hoặc chuyển định dạng, cần có quy tắc **label propagation**:

1. **Sao chép nguyên trạng:** bản sao kế thừa nhãn và nghĩa vụ của nguồn.
2. **Ghép nhiều nguồn:** xem xét mức nghiêm ngặt nhất và rủi ro mới phát sinh do kết hợp dữ liệu.
3. **Rút gọn hoặc masking:** không tự động hạ nhãn; phải đánh giá liệu còn tái nhận diện hoặc khôi phục thông tin được không.
4. **Tổng hợp/thống kê:** chỉ xem xét hạ nhãn khi đã đánh giá nguy cơ suy luận, tập nhỏ, dữ liệu phụ trợ và quy trình phê duyệt.
5. **Xuất/chia sẻ:** lưu lineage, mục đích, đối tượng nhận, thời hạn và quyền sử dụng tiếp theo; kiểm soát không mất khi đổi định dạng.

Ví dụ, dữ liệu tuổi và mã bưu chính khi tách riêng có thể ít nhạy cảm, nhưng khi kết hợp với lịch sử giao dịch và thông tin định danh lại tăng khả năng tái nhận diện. Hệ thống không được cho rằng tổng hợp dữ liệu luôn làm giảm rủi ro.

**Masking** là che bớt giá trị khi trình bày; **pseudonymization** thay thế định danh bằng mã khác nhưng vẫn có thể liên kết lại nếu tồn tại khóa/bảng ánh xạ; **ẩn danh hóa thực sự (anonymization)** đòi hỏi đánh giá rằng việc nhận diện lại không còn khả thi theo ngữ cảnh và rủi ro thực tế. Các phép biến đổi này khác nhau về tính đảo ngược và nghĩa vụ bảo vệ. Chỉ mã hóa hoặc thay tên cột không đủ căn cứ để hạ nhãn.

### 6.4. Bảo vệ đường truy cập phụ

Một chính sách phân loại chỉ đặt ở giao diện người dùng dễ bị bỏ qua bởi các đường truy cập sau:

| Đường đi của dữ liệu | Rủi ro thường gặp | Biện pháp cần có |
| --- | --- | --- |
| API nội bộ hoặc dịch vụ nền | Tài khoản dịch vụ có quyền rộng, không kiểm tra mục đích | Xác thực workload, quyền theo tài nguyên/hành động, thời hạn ngắn |
| SQL, công cụ BI, notebook | Truy vấn toàn bảng, xuất bản ghi cá nhân | Bộ lọc hàng/cột, giới hạn xuất, workspace được kiểm soát |
| Hệ thống tìm kiếm, chỉ mục, cache | Bản sao không giữ nhãn hoặc quyền truy cập | Lan truyền nhãn, lọc tại truy vấn và trước khi trả kết quả |
| Log, trace, thông báo lỗi | Payload, token, số giấy tờ đi vào log | Allowlist trường log, masking, quyền và retention riêng |
| Bản sao lưu, bản chụp dữ liệu | Dữ liệu tồn tại quá lâu hoặc được phục hồi sai phạm vi | Mã hóa, phân quyền, hạn lưu giữ, quy trình xóa/phục hồi |
| Môi trường phát triển/kiểm thử | Dữ liệu thật bị nhân bản tới nơi ít kiểm soát | Dữ liệu tổng hợp, dữ liệu đã xử lý phù hợp, giới hạn truy cập |
| Chia sẻ với đối tác | Mục đích và thời hạn sử dụng không theo nguồn | Hợp đồng/chính sách trao đổi, kiểm soát nhận, lineage, thu hồi |

Với log và telemetry, mục tiêu là **ghi đủ để kiểm toán và điều tra**, nhưng không ghi giá trị nhạy cảm không cần thiết. Những trường như `actor_id`, `resource_id`, `action`, `decision`, `purpose`, mã chính sách và thời điểm thường hữu ích hơn việc ghi toàn bộ request/response. Ngay cả các định danh trong log cũng phải được kiểm soát truy cập và retention.

### 6.5. Retention, xóa và bản sao

Phân loại và mục đích sử dụng giúp xác định **dữ liệu phải giữ bao lâu**. Thời hạn cụ thể phải dựa trên nhu cầu nghiệp vụ và yêu cầu pháp lý/hợp đồng liên quan; nhãn `RESTRICTED` không có nghĩa là cứ giữ càng lâu càng tốt hoặc luôn phải xóa ngay lập tức.

Một quy trình hoàn chỉnh cần:

- Có chính sách retention gắn với loại dữ liệu và mục đích sử dụng, có điều kiện ngoại lệ hợp lệ như yêu cầu lưu giữ phục vụ tranh chấp.
- Hết hạn thì chặn sử dụng thông thường, xóa hoặc ẩn danh hóa theo chính sách đã duyệt.
- Theo dõi nơi dữ liệu đã đi tới: bản xuất, cache, chỉ mục tìm kiếm, bản sao vận hành, bản sao lưu.
- Quản lý việc xóa và hết hạn bản sao lưu theo khả năng kỹ thuật, lịch vòng đời và yêu cầu lưu giữ; tránh khẳng định đã xóa sạch mọi bản sao nếu chưa có bằng chứng.
- Kiểm tra rằng dữ liệu được khôi phục từ bản sao lưu không tái xuất hiện ngoài phạm vi chính sách đang có hiệu lực.

## 7. Tình huống thực hành: phiếu hỗ trợ thay đổi địa chỉ giao hàng

Một công ty có hệ thống xử lý yêu cầu đổi địa chỉ giao hàng. Nhân viên hỗ trợ cần đọc nội dung yêu cầu và trạng thái đơn hàng; bộ phận giao nhận cần địa chỉ giao hàng được duyệt; nhóm thống kê chỉ cần số lượng yêu cầu theo khu vực. Hệ thống có thể lưu ảnh giấy tờ nếu một quy trình xác minh đặc biệt thực sự yêu cầu, nhưng không nên biến việc thu thập ảnh thành mặc định cho mọi phiếu.

### Bước 1: Lập danh mục các trường

| Trường | Mục đích thực tế | Nhãn minh họa | Kiểm soát đề xuất |
| --- | --- | --- | --- |
| `ticket_id`, `status` | Theo dõi tiến trình yêu cầu | `INTERNAL` | Xem theo phạm vi công việc |
| `request_summary` | Hiểu yêu cầu đổi địa chỉ | `INTERNAL` hoặc cao hơn nếu chứa dữ liệu cá nhân | Hạn chế nhập tự do thông tin nhạy cảm, kiểm tra nội dung |
| `delivery_address` | Giao hàng đến địa chỉ mới | `CONFIDENTIAL` | Chỉ hỗ trợ/giao nhận trong phạm vi đơn, không xuất đại trà |
| `customer_phone` | Liên hệ khi cần xác minh | `CONFIDENTIAL` | Hiển thị dạng che khi không cần số đầy đủ |
| `verification_document` | Xác minh theo trường hợp đặc biệt | `RESTRICTED` | Chỉ nhóm xác minh, quyền có thời hạn, có chứng cứ mục đích |
| `area_code` trong báo cáo tổng hợp | Thống kê khối lượng xử lý | Đánh giá sau tổng hợp | Kiểm tra kích thước nhóm và nguy cơ suy luận |

### Bước 2: Định nghĩa chính sách theo thao tác

- `support_agent` chỉ đọc phiếu được giao, xem các trường hỗ trợ xử lý và số điện thoại đã che; không được tải ảnh xác minh.
- `delivery_service` chỉ nhận địa chỉ và thông tin giao nhận cần thiết của đơn đủ điều kiện, trong thời gian thực hiện giao hàng; không được thấy nội dung xác minh.
- `verification_officer` được truy cập tài liệu xác minh qua luồng riêng, với danh tính và phiên phù hợp, lý do truy cập, giới hạn thời gian và sự kiện kiểm toán.
- `analytics_job` nhận dữ liệu đã được giảm định danh và tổng hợp theo mục đích báo cáo; việc xuất dữ liệu thô bị từ chối mặc định.

### Bước 3: Thực thi ở backend

Giả sử yêu cầu truy cập có các thuộc tính:

```json
{
  "subject": {"id": "agent-17", "role": "support_agent"},
  "resource": {"id": "support-ticket-482", "classification": "CONFIDENTIAL"},
  "action": "read",
  "purpose": "resolve_support_request",
  "context": {"managed_device": true, "session_risk": "low"}
}
```

Kết quả phù hợp có thể là:

```json
{
  "decision": "ALLOW_WITH_CONSTRAINTS",
  "allowed_fields": ["ticket_id", "status", "request_summary", "customer_phone_masked"],
  "row_scope": "assigned_tickets_only",
  "export_allowed": false,
  "recheck_on": ["assignment_change", "session_risk_change"]
}
```

PEP phải xác minh phạm vi phiếu được giao và áp dụng phép chiếu các trường được phép trước khi trả phản hồi. `managed_device` và `session_risk` ở ví dụ là tín hiệu chính sách; chúng không tự bảo đảm truy cập được phép. Nếu tác nhân truy cập một phiếu không được giao, thay mục đích sang `bulk_marketing_export` hoặc thiết bị không đáp ứng yêu cầu, chính sách phải đưa ra quyết định phù hợp, thường là từ chối.

### Bước 4: Theo dõi dữ liệu dẫn xuất

Khi hệ thống tạo tệp CSV báo cáo, bản xuất cần được đánh giá nhãn độc lập theo nội dung thực tế, giới hạn tập bản ghi và mục đích. Nếu CSV chứa địa chỉ giao hàng từng khách hàng thì không thể tự gán `PUBLIC` chỉ vì tên tệp là “báo cáo tổng hợp”. Nếu báo cáo chỉ có thống kê đã đánh giá nguy cơ tái nhận diện, tổ chức có thể xét mức thấp hơn theo quy trình phê duyệt.

### Bước 5: Hết hạn và xóa

Khi kết thúc thời gian lưu giữ theo chính sách, hệ thống xử lý phiếu và các dữ liệu dẫn xuất cần được rà soát để xóa/ẩn danh hóa theo quy tắc. Sự kiện kiểm toán được giữ theo thời hạn riêng nếu có căn cứ, không lưu vĩnh viễn payload của phiếu dưới danh nghĩa “để debug”.

## 8. Quy trình triển khai trong một hệ thống thực tế

Một nhóm kỹ thuật có thể áp dụng theo thứ tự sau:

1. **Xác định phạm vi:** chọn luồng dữ liệu quan trọng như hồ sơ khách hàng hoặc báo cáo tài chính; liệt kê ứng dụng, API, bảng, tệp, đối tác và các bản sao liên quan.
2. **Phân công chủ sở hữu:** mỗi tài sản có người chịu trách nhiệm phê duyệt nhãn, mục đích, người nhận và thời hạn lưu giữ.
3. **Thống nhất taxonomy:** định nghĩa nhãn, tiêu chí định danh, cách xử lý trường hợp chưa phân loại, nguyên tắc gộp và hạ nhãn.
4. **Gắn nhãn nguồn:** ưu tiên trường và bản ghi nhạy cảm; xây dựng metadata/catalog với thông tin lineage và phiên bản chính sách.
5. **Định nghĩa nhu cầu truy cập:** xác định vai trò, công việc, mục đích, loại thao tác và dữ liệu tối thiểu cần trả.
6. **Viết chính sách kiểm soát:** áp dụng đồng thời phạm vi sở hữu, nhãn, loại dữ liệu, ngữ cảnh và tín hiệu rủi ro; mặc định từ chối khi thiếu điều kiện bắt buộc.
7. **Đặt PEP tại đường ra dữ liệu:** kiểm soát API, dịch vụ nền, truy vấn, export và các tích hợp; loại bỏ việc chỉ ẩn trường bằng frontend.
8. **Xử lý vòng đời:** đảm bảo nhãn đi qua biến đổi, chỉ mục, cache, log, sao lưu và dữ liệu thử nghiệm; áp retention, xóa và quy trình khôi phục.
9. **Kiểm tra tình huống lạm dụng:** tài khoản đúng vai trò nhưng sai phạm vi, đổi mục đích, truy cập bản xuất, mất nhãn, dữ liệu ghép nguồn, rủi ro thiết bị thay đổi.
10. **Đo lường và cải tiến:** kiểm tra tỷ lệ gắn nhãn, đường dữ liệu chưa kiểm soát, sự kiện từ chối, ngoại lệ và mức giảm trường nhạy cảm được trả về.

### 8.1. Một số chỉ số để kiểm chứng hiệu quả

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Tỷ lệ tài sản có owner và nhãn hợp lệ | Khả năng biết dữ liệu nào đang tồn tại và chịu trách nhiệm bởi ai |
| Số đường truy cập chưa đi qua PEP | Nguy cơ chính sách bị bỏ qua qua BI, export, dịch vụ nền |
| Số nhãn thiếu/sai sau quá trình sao chép, biến đổi | Độ tin cậy của label propagation và lineage |
| Tỷ lệ yêu cầu bị từ chối vì sai mục đích/phạm vi | Khả năng thực thi chính sách; cần điều tra bất thường thay vì chỉ đặt mục tiêu giảm số lượng |
| Số trường nhạy cảm trả về theo từng nghiệp vụ | Mức độ tối thiểu hóa dữ liệu được áp dụng thực tế |
| Số bản sao hết hạn chưa xử lý | Hiệu quả retention, xóa và kiểm soát vòng đời |

Các chỉ số này cần được diễn giải theo bối cảnh. Tỷ lệ từ chối cao có thể phản ánh chính sách đang chặn truy cập bất hợp lệ, cũng có thể cho thấy thiết kế quyền hoặc trải nghiệm nghiệp vụ chưa phù hợp. Chỉ đếm số nhãn được gắn không cho biết nhãn đó có đúng hoặc thực sự được thực thi hay không.

### 8.2. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Xem “trong mạng nội bộ” là điều kiện đủ để xem dữ liệu | Quyền lan rộng khi tài khoản/thiết bị bị xâm nhập | Đánh giá tài nguyên, chủ thể, mục đích và ngữ cảnh ở từng đường truy cập |
| Chỉ phân loại ở cấp cơ sở dữ liệu hoặc cấp tài liệu quá rộng | Không thể giới hạn trường có mức nhạy cảm khác nhau | Bổ sung nhãn ở cấp trường, bản ghi hoặc tập dữ liệu phù hợp |
| Thiếu nhãn thì cho phép | Tài nguyên mới, bản xuất hoặc dữ liệu dẫn xuất lọt khỏi chính sách | Cơ chế an toàn khi không rõ nhãn: từ chối/chờ phân loại theo quy định |
| Tin rằng RBAC hoặc mã hóa đủ để thực hiện Zero Trust | Có thể đọc vượt mục đích, truy cập rộng sau giải mã | Kết hợp nhãn, phạm vi công việc, ABAC, lọc trường và giám sát |
| Masking chỉ ở giao diện | Dữ liệu thô đã tới trình duyệt, log hoặc kết nối thứ ba | Thực thi phép chiếu/masking tại lớp tin cậy ở backend |
| Cho rằng dữ liệu đã giả danh là công khai | Vẫn có khả năng liên kết hoặc tái nhận diện | Đánh giá rủi ro trước khi hạ nhãn; bảo vệ khóa ánh xạ |
| Cấp quyền xem đồng nghĩa quyền tải xuống | Xuất hàng loạt vượt nhu cầu công việc | Chính sách riêng cho `read`, `export`, `share` và giới hạn số lượng |
| Xóa bản chính nhưng bỏ quên bản sao | Dữ liệu tiếp tục tồn tại trong cache, index, backup, test | Quản lý lineage, retention và quy trình xóa/phục hồi |

## 9. Những nguyên tắc cần ghi nhớ

Phân loại trong Zero Trust là cách chuyển sự hiểu biết về **độ nhạy cảm và mục đích của dữ liệu** thành điều kiện kiểm soát có thể thực thi. Một nhãn có giá trị khi người sử dụng dữ liệu hiểu nó, hệ thống mang nhãn qua các phép biến đổi và các điểm truy cập thực sự áp dụng chính sách tương ứng.

Đối với module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, cần liên kết chặt chẽ bốn hoạt động: **kiểm kê đúng tài sản → phân loại đúng nội dung → cấp quyền và trả đúng lượng dữ liệu cần thiết → giữ và xóa đúng vòng đời**. Zero Trust đưa các quyết định đó vào từng lần truy cập dựa trên bằng chứng hiện có; việc gắn nhãn chỉ là điểm khởi đầu của chuỗi kiểm soát.

**Tài liệu tham khảo định hướng:** NIST SP 800-207 (*Zero Trust Architecture*) trình bày các nguyên tắc và thành phần logic của Zero Trust; NIST SP 800-60 cung cấp cách tiếp cận phân loại thông tin theo tác động. Khi áp dụng vào một tổ chức cụ thể, cần kết hợp chính sách nội bộ, yêu cầu hợp đồng và quy định bảo vệ dữ liệu hiện hành.
