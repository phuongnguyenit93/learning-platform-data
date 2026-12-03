# Access approval

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích access approval (phê duyệt quyền truy cập) và vai trò của nó trong quản trị định danh và truy cập (IAM governance).
- Xác định thông tin cần có trong một yêu cầu truy cập để người phê duyệt đánh giá đúng nhu cầu và rủi ro.
- Phân biệt người yêu cầu, người quản lý, chủ sở hữu dữ liệu/hệ thống, người phê duyệt và người cấp quyền.
- Áp dụng nguyên tắc quyền tối thiểu, need-to-know, phân tách nhiệm vụ và phê duyệt theo mức rủi ro.
- Thiết kế luồng phê duyệt cho quyền thông thường, quyền nhạy cảm, quyền đặc quyền, quyền tạm thời và quyền khẩn cấp.
- Kiểm tra việc cấp quyền có đúng với nội dung đã phê duyệt và lưu được bằng chứng truy vết.
- Theo dõi, rà soát và thu hồi quyền khi nhu cầu thay đổi hoặc kết thúc.

## 1. Access approval là gì?

**Access approval (phê duyệt quyền truy cập) là quyết định có thẩm quyền xác nhận một cá nhân, tài khoản hoặc dịch vụ được phép truy cập một tài nguyên cụ thể với phạm vi quyền, mục đích và thời hạn xác định.** Quyết định cần dựa trên nhu cầu công việc, mức độ nhạy cảm của tài nguyên, rủi ro và các quy tắc quản trị của tổ chức.

Trong quản trị IAM, access approval là điểm kiểm soát nối nhu cầu nghiệp vụ với việc cấp quyền kỹ thuật. Người dùng có thể cần truy cập một ứng dụng, thư mục, cơ sở dữ liệu, môi trường đám mây, hệ thống tài chính hoặc chức năng quản trị. Trước khi quyền được cấp, tổ chức cần xác định người đó cần làm gì, cần đến dữ liệu nào, quyền nào là đủ và ai có trách nhiệm chấp thuận.

Ví dụ, một nhân viên mới trong bộ phận kế toán cần xem báo cáo thanh toán. Quản lý trực tiếp xác nhận nhu cầu công việc; chủ sở hữu ứng dụng hoặc dữ liệu xác nhận vai trò được phép truy cập; bộ phận IAM cấp đúng nhóm quyền sau khi các phê duyệt hợp lệ hoàn tất. Nếu nhân viên cần quyền tạo và sửa lệnh thanh toán, yêu cầu có thể cần thêm phê duyệt theo quy tắc phân tách nhiệm vụ và mức rủi ro.

Phê duyệt không đồng nghĩa với cấp quyền. Người phê duyệt quyết định quyền nào được phép; nhóm IAM hoặc hệ thống provisioning thực hiện cấu hình. Sau khi cấp, cần kiểm tra quyền thực tế khớp với quyết định. Một yêu cầu được phê duyệt không cho phép kỹ thuật viên tự mở rộng quyền vì lý do thuận tiện.

Access approval là một phần của vòng đời định danh: cấp quyền khi bắt đầu vai trò, điều chỉnh khi thay đổi nhiệm vụ và thu hồi khi không còn nhu cầu. Nếu chỉ kiểm soát ở lần cấp đầu mà không xem xét thay đổi sau đó, quyền tích lũy có thể vượt xa nhu cầu thực tế.

## 2. Mục tiêu và nguyên tắc phê duyệt

Một quy trình phê duyệt quyền truy cập cần bảo đảm quyền được cấp có mục đích, có căn cứ, đúng phạm vi và có thể truy vết. Các nguyên tắc sau thường được sử dụng.

### Quyền tối thiểu (least privilege)

Chỉ cấp tập quyền nhỏ nhất cần thiết để hoàn thành nhiệm vụ. Nếu người dùng chỉ cần xem báo cáo, không cấp quyền sửa dữ liệu hoặc quản trị hệ thống. Quyền bổ sung cần có lý do và được phê duyệt riêng.

### Nhu cầu được biết (need-to-know)

Người dùng chỉ được truy cập thông tin cần thiết cho trách nhiệm được giao. Việc thuộc cùng phòng ban hoặc cùng cấp quản lý không tự động tạo quyền xem mọi dữ liệu của đơn vị.

### Mục đích rõ ràng

Yêu cầu cần nêu nhiệm vụ hoặc quy trình nghiệp vụ cần hỗ trợ. Các lý do chung như “phục vụ công việc” hoặc “cần quyền để xử lý nhanh” chưa đủ để xác định quyền phù hợp.

### Phê duyệt đúng thẩm quyền

Người phê duyệt phải có trách nhiệm đối với hoạt động, dữ liệu hoặc hệ thống liên quan và có quyền chấp thuận loại quyền được yêu cầu. Chức danh cao không tự động đồng nghĩa với quyền phê duyệt mọi tài nguyên.

### Phân tách nhiệm vụ (segregation of duties)

Không cấp tổ hợp quyền có thể cho phép một cá nhân tự thực hiện và che giấu một giao dịch hoặc hành động rủi ro. Ví dụ, một người không nên vừa tạo nhà cung cấp, vừa phê duyệt nhà cung cấp và tự phát hành thanh toán nếu quy tắc kiểm soát yêu cầu tách biệt.

### Thời hạn phù hợp

Quyền cần được cấp trong thời gian cần thiết. Quyền cho dự án, hỗ trợ kỹ thuật hoặc xử lý sự cố nên có ngày hết hạn hoặc điều kiện thu hồi rõ ràng.

### Có thể truy vết

Yêu cầu, phê duyệt, cấp quyền, thay đổi và thu hồi phải liên kết được với nhau. Hồ sơ cần cho biết ai yêu cầu, ai phê duyệt, quyền nào được cấp, khi nào và trên cơ sở nào.

## 3. Các vai trò trong quy trình access approval

Phân định trách nhiệm giúp tránh việc người cần quyền tự xác nhận nhu cầu, tự phê duyệt và tự cấp quyền mà không có kiểm tra phù hợp.

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Người yêu cầu (requester) | Nêu tài nguyên, quyền, mục đích, thời hạn và nhu cầu nghiệp vụ. | Nhân viên yêu cầu quyền xem báo cáo tài chính. |
| Quản lý trực tiếp (line manager) | Xác nhận nhiệm vụ, quan hệ công việc, nhu cầu và thời gian cần quyền. | Quản lý xác nhận nhân viên đang phụ trách đối soát. |
| Chủ sở hữu dữ liệu (data owner) | Quyết định ai được truy cập dữ liệu và ở mức nào theo phân loại, mục đích và rủi ro. | Chủ sở hữu dữ liệu khách hàng phê duyệt quyền xem tập dữ liệu. |
| Chủ sở hữu hệ thống/ứng dụng (system/application owner) | Xác nhận vai trò, phạm vi hệ thống, điều kiện kỹ thuật và tác động vận hành. | Chủ ứng dụng xác nhận nhóm quyền phù hợp. |
| Chủ sở hữu nghiệp vụ/quy trình | Xác nhận quyền có phù hợp với nhiệm vụ và quy tắc nghiệp vụ không. | Chủ quy trình thanh toán kiểm tra xung đột quyền. |
| An toàn thông tin/IAM governance | Xác định yêu cầu bảo mật, kiểm tra rủi ro, quy tắc SoD và ngoại lệ. | Nhóm IAM rà soát yêu cầu quyền quản trị. |
| Người phê duyệt có thẩm quyền | Đưa ra quyết định trong phạm vi được giao; đặt điều kiện hoặc từ chối. | Giám đốc đơn vị phê duyệt quyền nhạy cảm theo ma trận. |
| Nhóm cấp quyền (provisioner) | Cấu hình đúng quyền đã được phê duyệt và lưu bằng chứng thực hiện. | IAM vận hành thêm người dùng vào nhóm truy cập được duyệt. |
| Người rà soát độc lập | Kiểm tra mẫu, xung đột quyền, quyền quá hạn và sự khớp giữa phê duyệt với quyền thực tế. | Kiểm soát nội bộ rà soát quyền đặc quyền. |

Trong tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò nếu chính sách cho phép. Tuy nhiên, các xung đột quan trọng cần được nhận diện và có kiểm soát bù trừ. Người yêu cầu không nên tự phê duyệt quyền của mình; người cấp quyền không nên tự quyết định thay đổi phạm vi quyền đã được duyệt.

## 4. Nội dung của một access request đầy đủ

Người phê duyệt chỉ có thể đưa ra quyết định tốt nếu yêu cầu có đủ thông tin. Một yêu cầu truy cập nên chứa:

| Trường | Nội dung cần ghi |
|---|---|
| Request ID | Mã yêu cầu duy nhất để truy vết. |
| Người dùng/định danh | Họ tên hoặc định danh cá nhân, loại tài khoản và đơn vị. |
| Tài nguyên | Hệ thống, ứng dụng, dữ liệu, môi trường, thư mục hoặc chức năng cần truy cập. |
| Quyền yêu cầu | Vai trò/nhóm quyền cụ thể; xem, tạo, sửa, xóa, phê duyệt, xuất dữ liệu hay quản trị. |
| Mục đích nghiệp vụ | Nhiệm vụ hoặc quy trình cần thực hiện. |
| Phạm vi | Dữ liệu, đơn vị, khách hàng, môi trường hoặc đối tượng được phép thao tác. |
| Thời hạn | Ngày bắt đầu, ngày kết thúc hoặc điều kiện thu hồi. |
| Cơ sở | Vai trò công việc, dự án, hợp đồng, ticket hoặc yêu cầu quản lý. |
| Mức nhạy cảm | Phân loại dữ liệu, mức đặc quyền và tác động nếu lạm dụng. |
| Phê duyệt cần thiết | Quản lý, data owner, system owner, chủ quy trình hoặc chức năng chuyên môn. |
| Xung đột cần kiểm tra | Tổ hợp quyền SoD, quyền hiện có và ngoại lệ liên quan. |
| Thông tin bổ sung | Thiết bị, vị trí, kết nối, nhà cung cấp hoặc yêu cầu kiểm soát bổ sung. |

Yêu cầu không nên chỉ ghi tên một nhóm quyền mà không giải thích tác dụng. Người yêu cầu có thể không biết tên kỹ thuật của quyền; biểu mẫu nên cho phép chọn vai trò nghiệp vụ hoặc mô tả nhiệm vụ để chủ sở hữu hệ thống ánh xạ sang quyền kỹ thuật phù hợp.

### Ví dụ yêu cầu chưa đủ và yêu cầu tốt hơn

**Yêu cầu chưa đủ:** “Cấp quyền admin cho tôi để hỗ trợ dự án.”

**Yêu cầu có thể đánh giá:** “Cấp quyền quản trị chỉ đọc trên môi trường kiểm thử của ứng dụng CRM cho tài khoản cá nhân trong thời gian từ ngày 10 đến ngày 20 để kiểm tra cấu hình tích hợp. Không yêu cầu quyền thay đổi dữ liệu hoặc truy cập môi trường sản xuất. Chủ dự án xác nhận nhiệm vụ; chủ ứng dụng phê duyệt phạm vi; quyền tự hết hạn vào ngày kết thúc.”

Yêu cầu thứ hai giúp người phê duyệt hiểu được mục đích, phạm vi, quyền cần thiết và thời hạn. Nếu cần quyền ghi hoặc quyền sản xuất, người yêu cầu phải giải thích thêm và chịu đánh giá rủi ro tương ứng.

## 5. Phân loại quyền và mức phê duyệt

Mức phê duyệt nên dựa trên tác động của quyền, không chỉ dựa trên tên hệ thống hoặc cấp bậc người dùng.

### Quyền thông thường

Quyền thông thường hỗ trợ công việc hằng ngày, phạm vi hạn chế và ít khả năng gây tác động lớn. Có thể dùng phê duyệt của quản lý hoặc chủ sở hữu ứng dụng theo vai trò đã định nghĩa trước. Hệ thống vẫn cần kiểm tra điều kiện và lưu lịch sử cấp quyền.

### Quyền nhạy cảm

Quyền nhạy cảm cho phép truy cập dữ liệu mật, dữ liệu cá nhân, hồ sơ nhân sự, dữ liệu tài chính hoặc thông tin có ảnh hưởng lớn. Cần xem xét thêm ý kiến của data owner, chủ quy trình hoặc chức năng bảo vệ dữ liệu. Phạm vi quyền nên được giới hạn theo dữ liệu và mục đích.

### Quyền đặc quyền (privileged access)

Quyền đặc quyền cho phép thay đổi cấu hình, quản trị hệ thống, tạo tài khoản, cấp quyền, truy cập dữ liệu diện rộng hoặc thay đổi cơ chế bảo mật. Quyền này cần phê duyệt tăng cường, xác thực mạnh, giám sát, giới hạn thời gian và rà soát định kỳ.

### Quyền xung đột (conflicting access)

Một số tổ hợp quyền có thể vi phạm SoD hoặc tạo khả năng gian lận. Hệ thống cần kiểm tra quyền hiện tại trước khi cấp quyền mới, không chỉ xem xét quyền được yêu cầu riêng lẻ.

### Quyền tạm thời và quyền khẩn cấp

Quyền tạm thời phục vụ nhiệm vụ có thời hạn; quyền khẩn cấp dùng khi cần hành động ngay để xử lý sự cố hoặc khôi phục dịch vụ. Cả hai đều cần phạm vi, người phê duyệt, thời hạn, ghi nhật ký và cơ chế rà soát sau khi sử dụng.

Ví dụ ma trận phê duyệt tham khảo:

| Loại quyền | Phê duyệt tối thiểu tham khảo | Kiểm soát bổ sung |
|---|---|---|
| Quyền đọc thông thường theo vai trò | Quản lý trực tiếp hoặc chủ sở hữu ứng dụng theo quy chế | Kiểm tra vai trò và ghi nhận cấp quyền. |
| Quyền sửa dữ liệu nghiệp vụ | Quản lý và chủ sở hữu dữ liệu/quy trình | Kiểm tra phạm vi, SoD và nhật ký thay đổi. |
| Quyền truy cập dữ liệu nhạy cảm | Chủ sở hữu dữ liệu và quản lý có thẩm quyền | Giới hạn dữ liệu, MFA, giám sát và rà soát định kỳ. |
| Quyền quản trị hệ thống/sản xuất | Chủ sở hữu hệ thống và cấp phê duyệt theo mức rủi ro; tham vấn an toàn thông tin khi cần | MFA, PAM/JIT, ghi phiên, thời hạn và kiểm tra độc lập. |
| Quyền có xung đột SoD | Cấp có thẩm quyền theo quy chế ngoại lệ | Phân tích xung đột, biện pháp bù trừ và ngày hết hạn. |
| Quyền khẩn cấp | Người có thẩm quyền khẩn cấp được chỉ định | Ghi nhận lý do, giám sát phiên, rà soát hồi cứu và thu hồi. |

Bảng trên chỉ minh họa. Tổ chức cần xác định chức danh, ngưỡng và tuyến phê duyệt thực tế trong chính sách IAM và ma trận thẩm quyền.

## 6. Luồng phê duyệt quyền truy cập

Một quy trình thống nhất giúp yêu cầu được xem xét, thực hiện và kiểm tra theo cùng tiêu chí.

```mermaid
flowchart TD
    A[Người dùng gửi access request] --> B[Kiểm tra định danh và thông tin yêu cầu]
    B --> C{Đủ thông tin?}
    C -->|Không| D[Yêu cầu bổ sung hoặc từ chối hồ sơ]
    D --> A
    C -->|Có| E[Kiểm tra vai trò, quyền hiện có và xung đột SoD]
    E --> F[Chuyển đúng quản lý/chủ sở hữu phê duyệt]
    F --> G{Quyết định}
    G -->|Từ chối| H[Ghi lý do và thông báo]
    G -->|Yêu cầu sửa| D
    G -->|Phê duyệt| I[Provisioning cấp đúng phạm vi]
    I --> J[Xác minh quyền thực tế và thông báo]
    J --> K[Theo dõi, rà soát và thu hồi khi hết nhu cầu]
```

### Bước 1: Tiếp nhận yêu cầu

Người dùng hoặc quản lý gửi yêu cầu qua kênh được phê duyệt, chẳng hạn hệ thống IAM, service desk hoặc quy trình quản lý nhân sự. Yêu cầu phải gắn với định danh cá nhân hoặc định danh dịch vụ có chủ sở hữu.

### Bước 2: Kiểm tra tính đầy đủ và hợp lệ

Hệ thống hoặc đầu mối IAM kiểm tra tài khoản, trạng thái người dùng, hệ thống đích, quyền yêu cầu, mục đích và thời hạn. Yêu cầu thiếu thông tin cần được trả lại để bổ sung. Không nên tiếp tục chỉ vì có người gửi yêu cầu qua email.

### Bước 3: Đánh giá quyền hiện có và xung đột

Kiểm tra vai trò, nhóm quyền, quyền kế thừa, tài khoản khác và các quy tắc SoD. Việc cấp thêm một quyền nhỏ có thể tạo ra tổ hợp quyền nguy hiểm khi kết hợp với quyền đã có.

### Bước 4: Chuyển phê duyệt

Định tuyến yêu cầu đến đúng người dựa trên tài nguyên, dữ liệu, loại quyền và mức rủi ro. Có thể cần nhiều phê duyệt theo thứ tự hoặc song song. Hệ thống cần ghi nhận danh tính, thời điểm và quyết định của từng người.

### Bước 5: Thực hiện quyết định

Khi được duyệt, nhóm provisioning cấp đúng quyền, phạm vi và thời hạn. Nếu yêu cầu bị từ chối hoặc chỉ được duyệt một phần, không cấp phần bị từ chối. Nếu cần thay đổi nội dung, phải quay lại bước phê duyệt tương ứng.

### Bước 6: Xác minh sau cấp

Đối chiếu quyền thực tế trên hệ thống với quyết định đã duyệt. Kiểm tra nhóm quyền, phạm vi dữ liệu, môi trường, ngày hết hạn và các quyền kế thừa. Ghi lại kết quả, thông báo người dùng và chủ sở hữu.

### Bước 7: Theo dõi và rà soát

Quyền được theo dõi theo chu kỳ và sự kiện. Khi nhân viên chuyển vai trò, kết thúc dự án, nghỉ việc hoặc nhà cung cấp chấm dứt hợp đồng, cần đánh giá và điều chỉnh/thu hồi quyền liên quan.

## 7. Phê duyệt dựa trên vai trò và thuộc tính

Tổ chức có thể dùng mô hình RBAC, ABAC hoặc kết hợp để hỗ trợ access approval.

### Role-Based Access Control (RBAC)

RBAC gán quyền cho vai trò nghiệp vụ hoặc kỹ thuật, sau đó gán người dùng vào vai trò phù hợp. Ví dụ, vai trò “nhân viên đối soát” có quyền xem giao dịch và lập báo cáo nhưng không có quyền tự phê duyệt thanh toán.

RBAC giúp chuẩn hóa yêu cầu và giảm phê duyệt từng quyền nhỏ. Tuy nhiên, vai trò cần được thiết kế đúng, có chủ sở hữu, được rà soát và tránh tích lũy quyền quá rộng. Nếu vai trò không phản ánh công việc thực tế, phê duyệt theo vai trò có thể tạo ra quyền không cần thiết.

### Attribute-Based Access Control (ABAC)

ABAC sử dụng thuộc tính như đơn vị, vị trí, loại dữ liệu, thiết bị, thời gian, trạng thái rủi ro hoặc quan hệ với tài nguyên để quyết định truy cập. Ví dụ, người dùng chỉ được xem hồ sơ của đơn vị mình, từ thiết bị được quản lý và trong điều kiện xác thực phù hợp.

ABAC có thể hỗ trợ quyết định chi tiết nhưng phụ thuộc vào chất lượng thuộc tính, nguồn dữ liệu và quy tắc chính sách. Phê duyệt cần xác định ai chịu trách nhiệm về thuộc tính, ai được phép thay đổi và cách xử lý khi dữ liệu thuộc tính sai hoặc lỗi thời.

### Kết hợp RBAC và ABAC

RBAC có thể xác định vai trò cơ bản; ABAC giới hạn thêm theo ngữ cảnh. Ví dụ, vai trò “chuyên viên nhân sự” được xem hồ sơ nhân sự, nhưng chỉ được truy cập hồ sơ thuộc phạm vi đơn vị phụ trách và chỉ khi có mục đích nghiệp vụ hợp lệ.

Dù dùng mô hình nào, tổ chức vẫn cần quyết định ai có thẩm quyền xác nhận nhu cầu và rủi ro. Công cụ tự động hóa có thể thực thi quy tắc nhưng không thay thế trách nhiệm quản trị đối với vai trò, thuộc tính và ngoại lệ.

## 8. Phê duyệt quyền đặc quyền

Quyền đặc quyền có khả năng ảnh hưởng đến nhiều người dùng, dữ liệu và hệ thống. Vì vậy, cần quy trình nghiêm ngặt hơn quyền thông thường.

Các yêu cầu nên xem xét:

- Có lý do nghiệp vụ hoặc kỹ thuật cụ thể và được xác nhận bởi chủ sở hữu hệ thống.
- Quyền được giới hạn theo nhiệm vụ, môi trường và phạm vi cần thiết.
- Tài khoản cá nhân được sử dụng thay cho tài khoản dùng chung khi có thể.
- MFA hoặc phương thức xác thực mạnh được áp dụng theo chính sách.
- Quyền được cấp theo thời gian cần thiết, ưu tiên just-in-time (JIT) thay cho quyền thường trực nếu phù hợp.
- Hoạt động được ghi nhật ký, giám sát và có thể truy vết đến cá nhân.
- Quyền được rà soát thường xuyên hơn theo mức rủi ro.
- Có quy trình thu hồi khẩn cấp khi tài khoản bị xâm phạm hoặc người dùng thay đổi vai trò.

### Just-in-time và just-enough access

Just-in-time (JIT) cấp quyền trong khoảng thời gian ngắn khi có nhu cầu được phê duyệt. Just-enough access (JEA) giới hạn quyền vào đúng thao tác cần thiết. Hai cách tiếp cận này giúp giảm thời gian và phạm vi phơi lộ của quyền đặc quyền.

Ví dụ, kỹ sư cần khởi động lại một dịch vụ trên môi trường sản xuất. Thay vì giữ quyền quản trị thường trực, người đó gửi yêu cầu nêu dịch vụ, thao tác và thời gian. Sau phê duyệt, hệ thống cấp quyền trong một khoảng ngắn, ghi lại phiên và tự thu hồi sau khi hoàn thành.

Không nên phê duyệt quyền đặc quyền chỉ dựa trên cấp bậc hoặc thâm niên. Cần xem xét nhiệm vụ, năng lực, xung đột quyền và mức giám sát.

## 9. Quyền tạm thời, quyền dự án và quyền khẩn cấp

### Quyền tạm thời

Quyền tạm thời phục vụ một nhiệm vụ có thời hạn, chẳng hạn kiểm thử, hỗ trợ hoặc thay thế nhân sự. Yêu cầu cần nêu ngày bắt đầu, ngày kết thúc, mục đích và người chịu trách nhiệm. Hệ thống nên tự động hết hạn hoặc tạo tác vụ thu hồi có người theo dõi.

### Quyền dự án

Quyền dự án cần giới hạn theo thành viên, môi trường, dữ liệu và giai đoạn. Khi thành viên rời dự án hoặc dự án kết thúc, quyền phải được rà soát. Không nên giữ quyền chỉ vì người dùng từng tham gia dự án.

### Quyền khẩn cấp/break-glass

Break-glass access là quyền truy cập đặc biệt dùng trong tình huống khẩn cấp khi quy trình thông thường không đáp ứng được nhu cầu bảo vệ hoặc khôi phục. Cần quy định:

- Tình huống nào được phép sử dụng.
- Ai được kích hoạt và ai phải được thông báo.
- Cách xác thực, kiểm soát và ghi nhật ký.
- Phạm vi quyền tối thiểu và thời gian hiệu lực.
- Cách bảo vệ thông tin xác thực khẩn cấp.
- Rà soát độc lập sau khi sử dụng.
- Thu hồi, đổi thông tin xác thực và đóng hồ sơ sau sự kiện.

Quyền break-glass không phải cách thay thế quy trình phê duyệt thông thường. Mọi lần sử dụng cần có lý do, thời điểm, người dùng, thao tác và kết quả được ghi lại. Nếu quyền được sử dụng ngoài điều kiện, cần đánh giá theo quy trình xử lý sự cố hoặc vi phạm kiểm soát.

## 10. Quản lý từ chối, phê duyệt một phần và ngoại lệ

Không phải mọi yêu cầu đều được chấp thuận toàn bộ. Người phê duyệt có thể từ chối, yêu cầu sửa hoặc phê duyệt với điều kiện.

| Quyết định | Cách xử lý |
|---|---|
| Phê duyệt | Ghi rõ quyền, phạm vi, thời hạn và điều kiện; chuyển provisioning. |
| Từ chối | Ghi lý do và thông báo cho người yêu cầu; không cấp quyền. |
| Phê duyệt một phần | Chỉ cấp phần quyền được duyệt; phần còn lại cần yêu cầu/phê duyệt riêng nếu vẫn cần. |
| Yêu cầu bổ sung | Trả lại để làm rõ mục đích, phạm vi, bằng chứng hoặc người phê duyệt. |
| Phê duyệt có điều kiện | Ghi điều kiện, người theo dõi, thời hạn và cách xác minh. |
| Ngoại lệ SoD/chính sách | Phân tích rủi ro, biện pháp bù trừ, cấp phê duyệt và ngày hết hạn. |

Một ngoại lệ không nên được phê duyệt bằng câu “đồng ý cho thuận tiện”. Cần nêu quy tắc nào không thể đáp ứng, lý do, quyền cụ thể, rủi ro, biện pháp bù trừ, người chịu trách nhiệm và thời điểm xem xét lại.

Nếu người phê duyệt có xung đột lợi ích hoặc không có thẩm quyền đối với dữ liệu/hệ thống, yêu cầu cần được chuyển đến người khác. Im lặng hoặc không phản hồi không được coi là chấp thuận trừ khi có cơ chế rõ ràng, hợp lệ và được tổ chức phê duyệt; mặc định cần quyết định minh thị.

## 11. Kiểm tra xung đột SoD trước khi phê duyệt

SoD (segregation of duties) ngăn một cá nhân có tổ hợp quyền cho phép tự thực hiện các bước đối nghịch hoặc che giấu sai phạm. Access approval cần xét cả quyền mới và quyền hiện có.

Ví dụ tổ hợp cần xem xét:

- Tạo nhà cung cấp và phê duyệt nhà cung cấp.
- Tạo lệnh thanh toán và phê duyệt/phát hành thanh toán.
- Tạo người dùng và phê duyệt quyền của chính người dùng đó.
- Thay đổi mã nguồn và tự phê duyệt triển khai sản xuất.
- Quản trị hệ thống và tự sửa/xóa nhật ký hoạt động.
- Tạo hoặc thay đổi dữ liệu lương và phê duyệt chi trả lương.

Kiểm tra xung đột có thể được thực hiện bằng ma trận SoD, phân tích vai trò, công cụ IAM hoặc hệ thống quản lý giao dịch. Khi phát hiện xung đột, có thể:

1. Từ chối quyền gây xung đột.
2. Cấp vai trò khác đáp ứng nhu cầu mà không tạo xung đột.
3. Chia nhiệm vụ giữa các cá nhân.
4. Giới hạn phạm vi hoặc thời gian quyền.
5. Áp dụng kiểm soát bù trừ độc lập và phê duyệt ngoại lệ nếu được phép.

Không nên chỉ kiểm tra từng quyền riêng lẻ. Hai quyền có vẻ hợp lệ khi xét riêng có thể tạo ra tổ hợp nguy hiểm khi cùng thuộc một người dùng.

## 12. Phê duyệt cho tài khoản dịch vụ và tài khoản phi con người

Không chỉ con người mới cần access approval. Tài khoản dịch vụ, workload identity, API key và tài khoản tích hợp cũng cần chủ sở hữu và mục đích rõ ràng.

Yêu cầu tạo hoặc mở rộng tài khoản phi con người cần nêu:

- Ứng dụng, dịch vụ hoặc workload sử dụng định danh.
- Chủ sở hữu nghiệp vụ và chủ sở hữu kỹ thuật.
- Tài nguyên, API, dữ liệu và thao tác cần truy cập.
- Lý do không thể dùng định danh có phạm vi hẹp hơn.
- Cơ chế xác thực, lưu giữ và luân chuyển bí mật.
- Môi trường và nguồn kết nối được phép.
- Cách ghi nhật ký, giám sát và phát hiện sử dụng bất thường.
- Ngày rà soát, điều kiện hết hạn hoặc cách thu hồi khi ứng dụng ngừng hoạt động.

Không nên cấp quyền rộng cho tài khoản dịch vụ chỉ vì khó xác định quyền nhỏ nhất. Cần dùng quyền theo chức năng, giới hạn tài nguyên, quản lý bí mật và rà soát quyền theo chu kỳ. Tài khoản không có chủ sở hữu hoặc không còn hoạt động cần được điều tra và thu hồi theo quy trình.

## 13. Provisioning và xác minh sau phê duyệt

Sau khi có quyết định hợp lệ, nhóm provisioning thực hiện cấp quyền theo quy trình chuẩn. Việc thực hiện cần bảo đảm:

- Danh tính đích đã được xác minh và đang ở trạng thái hợp lệ.
- Quyền được cấp đúng vai trò, phạm vi, môi trường và thời hạn đã phê duyệt.
- Không thêm quyền ngoài yêu cầu đã duyệt.
- Quyền kế thừa hoặc quyền mặc định không tạo ra phạm vi vượt dự kiến.
- Thông tin xác thực và phương thức đăng nhập được thiết lập theo chính sách.
- Nhật ký cấp quyền liên kết với Request ID và người thực hiện.
- Người dùng và chủ sở hữu được thông báo về kết quả và điều kiện sử dụng.

### Kiểm tra khớp giữa quyết định và quyền thực tế

Có thể thực hiện đối chiếu:

| Nội dung đã duyệt | Trạng thái thực tế cần xác minh |
|---|---|
| Tài khoản cá nhân cụ thể | Đúng định danh, không cấp nhầm cho tài khoản tương tự. |
| Vai trò/nhóm quyền | Nhóm được gán đúng và không có nhóm bổ sung ngoài phê duyệt. |
| Tài nguyên/phạm vi | Chỉ truy cập được dữ liệu, ứng dụng và môi trường đã duyệt. |
| Quyền thao tác | Read/write/delete/admin khớp với nội dung quyết định. |
| Thời hạn | Có ngày hết hạn hoặc cơ chế thu hồi đúng yêu cầu. |
| Kiểm soát bổ sung | MFA, PAM, giới hạn thiết bị hoặc giám sát đã được áp dụng khi yêu cầu. |

Nếu phát hiện cấp sai, cần sửa ngay theo mức độ rủi ro, đánh giá liệu quyền sai đã được sử dụng hay chưa và lưu hồ sơ. Không nên chỉ chỉnh cấu hình rồi xóa dấu vết sai lệch.

## 14. Thay đổi vai trò và thu hồi quyền

Quyền truy cập phải thay đổi cùng với nhu cầu công việc. Sự kiện cần kích hoạt rà soát gồm:

- Nhân viên chuyển bộ phận hoặc thay đổi chức năng.
- Người dùng được điều chuyển tạm thời hoặc kết thúc dự án.
- Nhân viên nghỉ việc hoặc hợp đồng nhà thầu chấm dứt.
- Thay đổi phạm vi dịch vụ hoặc trách nhiệm của nhà cung cấp.
- Ứng dụng, hệ thống hoặc tài khoản dịch vụ ngừng sử dụng.
- Có sự cố, nghi ngờ lộ thông tin xác thực hoặc vi phạm chính sách.
- Quyền không được sử dụng trong thời gian dài hoặc chủ sở hữu không còn xác nhận nhu cầu.

Khi nhân viên chuyển vai trò, không nên chỉ cộng quyền mới vào quyền cũ. Cần đánh giá lại toàn bộ quyền hiện có, thu hồi quyền không còn phù hợp và kiểm tra xung đột mới. Khi nghỉ việc, quy trình cần phối hợp với HR, quản lý, IAM và chủ sở hữu hệ thống để khóa/thu hồi đúng thời điểm theo chính sách.

Quyền tạm thời cần tự hết hạn hoặc tạo tác vụ thu hồi có người chịu trách nhiệm. Nếu hệ thống không hỗ trợ tự động hết hạn, cần có báo cáo và cảnh báo để không bỏ sót.

## 15. Rà soát và tái xác nhận quyền (access recertification)

Access approval là quyết định tại một thời điểm; recertification là hoạt động rà soát lại để xác nhận quyền hiện tại vẫn cần thiết và phù hợp. Hai hoạt động bổ trợ cho nhau.

Rà soát có thể được thực hiện theo chu kỳ hoặc theo sự kiện. Tần suất phụ thuộc mức nhạy cảm, đặc quyền, mức rủi ro và thay đổi của hệ thống. Quyền quản trị và dữ liệu nhạy cảm thường cần xem xét thường xuyên hơn quyền thông thường.

Người rà soát cần thấy đủ thông tin để đưa ra quyết định:

- Người dùng và trạng thái công việc hiện tại.
- Hệ thống, vai trò và quyền cụ thể.
- Mục đích hoặc nhiệm vụ liên quan.
- Thời điểm cấp và lần sử dụng gần nhất nếu có dữ liệu phù hợp.
- Quyền nhạy cảm, đặc quyền hoặc xung đột SoD.
- Ngoại lệ, ngày hết hạn và lịch sử quyết định.

Kết quả rà soát có thể là giữ nguyên, giảm quyền, thu hồi, chuyển chủ sở hữu hoặc yêu cầu làm rõ. Nếu quản lý không phản hồi, tổ chức cần áp dụng cơ chế chuyển cấp hoặc xử lý theo chính sách; không nên mặc định im lặng là xác nhận nhu cầu tiếp tục.

## 16. Bằng chứng và khả năng kiểm toán

Một quy trình access approval có thể được kiểm tra khi hồ sơ liên kết được toàn bộ chuỗi từ nhu cầu đến quyền thực tế.

| Bằng chứng | Điều có thể chứng minh |
|---|---|
| Chính sách và ma trận thẩm quyền | Ai được yêu cầu, phê duyệt và cấp quyền; quy tắc cho từng loại quyền. |
| Access request | Người yêu cầu, tài nguyên, quyền, mục đích, phạm vi và thời hạn. |
| Phê duyệt điện tử/văn bản | Người quyết định, thời điểm, nội dung và điều kiện phê duyệt. |
| Kết quả kiểm tra SoD | Xung đột đã được phát hiện, xử lý hoặc phê duyệt ngoại lệ. |
| Nhật ký provisioning | Ai cấp quyền, thời điểm, nhóm quyền và kết quả thực hiện. |
| Bản ghi cấu hình/quyền thực tế | Quyền được cấp khớp với nội dung đã duyệt. |
| Hồ sơ MFA/PAM/JIT | Kiểm soát tăng cường cho quyền nhạy cảm và đặc quyền. |
| Hồ sơ hết hạn/thu hồi | Quyền tạm thời đã kết thúc và quyền không còn cần thiết đã bị thu hồi. |
| Hồ sơ recertification | Quyền đã được rà soát, xác nhận hoặc điều chỉnh. |
| Hồ sơ ngoại lệ | Lý do, rủi ro, biện pháp bù trừ, người phê duyệt và thời hạn. |

Khi kiểm tra một mẫu, có thể truy vết theo hai chiều:

- Từ yêu cầu đến quyết định, provisioning và quyền hiện tại để xác nhận cấp đúng.
- Từ một quyền trên hệ thống về yêu cầu và phê duyệt để xác nhận quyền có căn cứ.

Nếu quyền tồn tại nhưng không tìm được yêu cầu hoặc phê duyệt, cần xác minh nguồn gốc và đánh giá như một sai lệch. Nếu có phê duyệt nhưng quyền chưa được cấp, cần xác nhận trạng thái và tránh hiểu nhầm rằng người dùng đã có quyền.

## 17. Chỉ số theo dõi access approval

Chỉ số giúp đánh giá tốc độ, chất lượng và mức độ tuân thủ của quy trình. Không nên tối ưu thời gian phê duyệt bằng cách bỏ qua kiểm tra cần thiết.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian xử lý yêu cầu | Thời gian từ lúc gửi đến quyết định hoặc cấp quyền. | Tách thời gian chờ người yêu cầu bổ sung và thời gian xử lý nội bộ. |
| Tỷ lệ yêu cầu đầy đủ ngay lần đầu | Chất lượng thông tin đầu vào. | Phân tích các trường thường thiếu để cải thiện biểu mẫu. |
| Tỷ lệ phê duyệt đúng thẩm quyền | Mức tuân thủ tuyến phê duyệt. | Cần kiểm tra vai trò và phạm vi thẩm quyền tại thời điểm quyết định. |
| Tỷ lệ cấp quyền khớp phê duyệt | Mức chính xác của provisioning. | Kiểm tra bằng dữ liệu quyền thực tế, không chỉ trạng thái ticket. |
| Số quyền đặc quyền thường trực | Mức phơi lộ từ quyền quản trị dài hạn. | Phân loại theo hệ thống và lý do cần quyền thường trực. |
| Tỷ lệ quyền tạm thời hết hạn đúng hạn | Hiệu lực thu hồi tự động hoặc theo quy trình. | Kiểm tra cả quyền còn tồn tại sau ngày hết hạn. |
| Tỷ lệ xung đột SoD được xử lý | Mức kiểm soát các tổ hợp quyền không tương thích. | Tách xung đột đã loại bỏ và ngoại lệ còn hiệu lực. |
| Tỷ lệ recertification hoàn tất đúng hạn | Mức độ rà soát quyền định kỳ. | Không tính phê duyệt hàng loạt thiếu xem xét như rà soát chất lượng. |
| Số quyền không có chủ sở hữu/căn cứ | Phát hiện quyền mồ côi hoặc không truy vết được. | Ưu tiên quyền nhạy cảm và đặc quyền. |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, người sở hữu, tần suất và ngưỡng chuyển cấp. Cần xem xét cả chất lượng quyết định và hiệu lực kiểm soát, không chỉ số lượng yêu cầu xử lý.

## 18. Ví dụ tổng hợp: phê duyệt quyền truy cập dữ liệu nhân sự

Một nhân viên mới gia nhập bộ phận nhân sự và cần truy cập hệ thống hồ sơ nhân viên. Vai trò công việc yêu cầu xem thông tin liên hệ và trạng thái hợp đồng của nhân viên thuộc đơn vị phụ trách. Nhân viên không cần xem bảng lương toàn công ty, thay đổi tài khoản ngân hàng hoặc phê duyệt chi trả.

### Yêu cầu

Quản lý gửi yêu cầu với vai trò “HR case officer”, phạm vi đơn vị được phân công, quyền xem hồ sơ cần thiết và thời hạn theo quan hệ công việc. Yêu cầu liên kết với mã nhân sự và hệ thống đích.

### Đánh giá và phê duyệt

Quản lý trực tiếp xác nhận nhiệm vụ. Chủ sở hữu dữ liệu nhân sự xác nhận phạm vi dữ liệu. Chủ sở hữu ứng dụng ánh xạ vai trò nghiệp vụ sang nhóm quyền kỹ thuật. IAM kiểm tra người dùng, quyền hiện có và xung đột SoD. Vì yêu cầu không bao gồm dữ liệu lương hoặc quyền phê duyệt, có thể không cần tuyến phê duyệt của chủ sở hữu quy trình chi trả; kết luận này cần theo ma trận nội bộ.

### Cấp quyền và xác minh

IAM gán vai trò được duyệt, kiểm tra người dùng chỉ xem được hồ sơ trong phạm vi đơn vị và không có quyền sửa dữ liệu nhạy cảm ngoài nhiệm vụ. Kết quả cấp quyền được liên kết với request ID. Chủ sở hữu ứng dụng hoặc cơ chế kiểm tra tự động xác minh nhóm quyền thực tế.

### Thay đổi vai trò

Sau sáu tháng, nhân viên chuyển sang bộ phận tuyển dụng. Hệ thống nhân sự tạo sự kiện thay đổi vai trò. IAM rà soát quyền hiện có, thu hồi quyền xem hồ sơ của đơn vị cũ và gửi yêu cầu phê duyệt cho quyền mới. Không giữ quyền cũ chỉ vì nhân viên có thể cần tra cứu trong tương lai; nếu cần truy cập hồ sơ cũ, phải có mục đích và phê duyệt riêng.

Ví dụ cho thấy phê duyệt quyền cần bám theo nhiệm vụ và phạm vi dữ liệu, đồng thời phải được cập nhật khi quan hệ công việc thay đổi.

## 19. Lỗi thường gặp trong access approval

- **Phê duyệt theo chức danh:** cho rằng quản lý hoặc nhân viên cấp cao được truy cập mọi dữ liệu. Cần xét nhiệm vụ, phạm vi và quyền hạn thực tế.
- **Yêu cầu không có mục đích:** chỉ ghi tên nhóm quyền, khiến người phê duyệt không thể đánh giá tính cần thiết.
- **Người dùng tự phê duyệt:** tạo xung đột lợi ích và làm mất kiểm tra độc lập.
- **Chỉ kiểm tra quyền mới:** bỏ qua quyền hiện có và xung đột SoD khi kết hợp.
- **Phê duyệt quá rộng:** cấp quyền admin hoặc toàn bộ dữ liệu khi nhu cầu chỉ cần một thao tác nhỏ.
- **Không đặt thời hạn:** quyền dự án hoặc hỗ trợ tiếp tục tồn tại sau khi nhiệm vụ kết thúc.
- **Phê duyệt và provisioning không khớp:** kỹ thuật viên cấp thêm quyền hoặc nhầm tài khoản.
- **Dùng tài khoản chung:** không xác định được cá nhân thực hiện hành động.
- **Coi im lặng là phê duyệt:** quyền được cấp khi người có thẩm quyền chưa đưa ra quyết định.
- **Không xử lý ngoại lệ:** quyền xung đột được giữ mà không có biện pháp bù trừ hoặc ngày hết hạn.
- **Rà soát hình thức:** quản lý xác nhận hàng loạt mà không xem quyền, nhiệm vụ và ngoại lệ.
- **Không thu hồi khi thay đổi vai trò:** quyền tích lũy qua nhiều vị trí và tạo ra mức truy cập vượt nhu cầu.
- **Không lưu bằng chứng:** không thể chứng minh ai đã yêu cầu, phê duyệt hoặc thực hiện cấp quyền.

## 20. Bài tập áp dụng

Một công ty dịch vụ tài chính sử dụng hệ thống quản lý giao dịch. Nhân viên vận hành có thể tạo giao dịch; quản lý nhóm có thể phê duyệt giao dịch; nhóm IAM cấp vai trò trong hệ thống. Một nhân viên được điều chuyển sang nhóm hỗ trợ kỹ thuật và yêu cầu quyền truy cập dữ liệu giao dịch, quyền sửa cấu hình và quyền quản trị môi trường sản xuất để xử lý lỗi. Người quản lý mới phê duyệt toàn bộ yêu cầu trong một ticket nhưng không nêu thời hạn. Kiểm tra quyền hiện tại cho thấy nhân viên vẫn giữ quyền tạo giao dịch từ vị trí cũ.

**Yêu cầu:**

1. Xác định thông tin còn thiếu trong access request.
2. Phân loại các quyền được yêu cầu theo mức độ nhạy cảm và đặc quyền.
3. Xác định các vai trò cần tham gia phê duyệt và lý do.
4. Phân tích xung đột SoD giữa quyền tạo giao dịch, phê duyệt giao dịch, sửa cấu hình và quản trị sản xuất.
5. Đề xuất quyền tối thiểu phù hợp với nhiệm vụ hỗ trợ kỹ thuật.
6. Xác định cách xử lý quyền cũ và thời hạn cho quyền mới.
7. Liệt kê bằng chứng cần lưu từ yêu cầu đến provisioning và xác minh.
8. Đề xuất chỉ số hoặc kiểm tra định kỳ để phát hiện quyền tích lũy.

**Gợi ý phân tích:**

- Yêu cầu cần nêu lỗi cần xử lý, hệ thống, môi trường, thao tác, dữ liệu, thời gian và lý do cần quyền sản xuất.
- Quyền tạo giao dịch và phê duyệt giao dịch có thể là tổ hợp xung đột; quyền quản trị có thể cho phép thay đổi cơ chế kiểm soát nên cần tuyến phê duyệt tăng cường.
- Người quản lý mới xác nhận nhu cầu công việc nhưng có thể cần chủ sở hữu hệ thống, chủ sở hữu dữ liệu và an toàn thông tin phê duyệt các quyền nhạy cảm.
- Có thể cấp quyền đọc log hoặc truy cập môi trường hỗ trợ thay cho quyền quản trị sản xuất thường trực; nếu cần thao tác đặc quyền, dùng JIT/JEA và ghi phiên.
- Quyền tạo giao dịch cũ cần được đánh giá và thu hồi nếu không còn thuộc nhiệm vụ; không chỉ cộng quyền mới.
- Phê duyệt phải có thời hạn, điều kiện và người chịu trách nhiệm rà soát. Ticket cần liên kết quyết định, nhật ký cấp quyền và kết quả kiểm tra thực tế.

## Ghi nhớ

- Access approval là quyết định có thẩm quyền về người được truy cập tài nguyên nào, với quyền, phạm vi, mục đích và thời hạn cụ thể.
- Phê duyệt tách biệt với provisioning; quyền thực tế phải khớp với nội dung được duyệt.
- Áp dụng least privilege, need-to-know, SoD, thẩm quyền phù hợp và thời hạn rõ ràng.
- Yêu cầu cần xác định người dùng, tài nguyên, quyền, mục đích, phạm vi, thời hạn và cơ sở nghiệp vụ.
- Mức phê duyệt cần tương xứng với độ nhạy cảm, đặc quyền, tác động và xung đột quyền.
- Quyền đặc quyền, tạm thời, khẩn cấp và tài khoản dịch vụ cần kiểm soát tăng cường, ghi nhật ký và rà soát.
- Kiểm tra quyền hiện có trước khi cấp mới; thay đổi vai trò cần rà soát và thu hồi quyền cũ.
- Bằng chứng phải liên kết yêu cầu, phê duyệt, provisioning, xác minh và recertification.

Access approval giúp tổ chức bảo đảm quyền truy cập gắn với nhiệm vụ thực tế, được quyết định bởi đúng người và được triển khai trong phạm vi kiểm soát. Khi quy trình có thẩm quyền rõ ràng, kiểm tra xung đột, thời hạn và bằng chứng, tổ chức giảm nguy cơ cấp quyền quá mức và duy trì trách nhiệm giải trình trong quản trị IAM.
