# Phân biệt số sê-ri chứng chỉ với định danh chủ thể được xác thực

Một chứng chỉ số có nhiều trường dữ liệu, nhưng mỗi trường trả lời một câu hỏi khác nhau. **Số sê-ri chứng chỉ (certificate serial number)** nhận diện một chứng chỉ do một CA phát hành. **Định danh chủ thể (subject identifier)** cho biết chứng chỉ đại diện cho người dùng, thiết bị, máy chủ, dịch vụ hoặc workload nào. Hai giá trị này không thể thay thế cho nhau.

Số sê-ri thường được dùng để tra cứu chứng chỉ trong CRL, OCSP, kho lưu trữ và nhật ký phát hành. Định danh chủ thể được dùng để ánh xạ chứng chỉ đã xác minh đến một danh tính trong miền quản trị, sau đó đánh giá trạng thái và quyền của danh tính đó. Nếu hệ thống dùng số sê-ri làm mã người dùng, việc gia hạn hoặc cấp lại chứng chỉ có thể tạo ra một “người dùng mới” ngoài ý muốn. Nếu hệ thống dùng một tên hiển thị không duy nhất làm khóa ánh xạ, chứng chỉ của hai chủ thể khác nhau có thể bị gán nhầm vào cùng tài khoản.

Bài học này phân biệt vai trò của số sê-ri, tên chủ thể, Subject Alternative Name (SAN), dấu vân tay chứng chỉ và định danh nội bộ ổn định. Nội dung thuộc phạm vi bảo mật và PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Số sê-ri chứng chỉ nhận diện điều gì?

Số sê-ri là một trường trong chứng chỉ X.509, được CA phát hành gán cho chứng chỉ. Theo quy tắc X.509, CA phải bảo đảm số sê-ri là duy nhất đối với các chứng chỉ do chính CA đó phát hành. Phạm vi duy nhất này gắn với CA phát hành; số sê-ri không phải một mã toàn cầu tự mô tả danh tính chủ thể.

Ví dụ, CA `Workload Issuing CA` có thể phát hành chứng chỉ với số sê-ri `1042`, trong khi một CA khác cũng có thể phát hành chứng chỉ mang số sê-ri `1042`. Hai số giống nhau không có nghĩa đó là cùng chứng chỉ hoặc cùng chủ thể. Để xác định một chứng chỉ trong ngữ cảnh phát hành, cần xem xét ít nhất CA phát hành cùng số sê-ri; nhiều hệ thống còn lưu dấu vân tay của toàn bộ chứng chỉ để nhận diện chính xác bản chứng chỉ.

### Số sê-ri được dùng vào việc gì?

- Tra cứu chứng chỉ cụ thể trong hệ thống quản lý của CA.
- Xác định mục thu hồi tương ứng trong CRL của CA phát hành.
- Xác định chứng chỉ được hỏi trong OCSP, kết hợp với thông tin định danh CA.
- Liên kết bản ghi phát hành, gia hạn, thu hồi và kiểm toán.
- Phân biệt các lần cấp chứng chỉ khác nhau cho cùng một chủ thể.
- Hỗ trợ điều tra khi một chứng chỉ cụ thể bị cấp sai hoặc bị xâm phạm.

Số sê-ri không trả lời ai đang sử dụng chứng chỉ, người đó thuộc tổ chức nào, chứng chỉ đại diện cho dịch vụ nào hoặc chủ thể được phép thực hiện hành động gì. Nó là định danh của **đối tượng chứng chỉ**, không phải định danh lâu dài của **chủ thể**.

### Số sê-ri không phải bí mật

Số sê-ri thường được công bố cùng chứng chỉ và có thể xuất hiện trong CRL, phản hồi OCSP hoặc log. Không nên dùng số sê-ri như mật khẩu, token bí mật hoặc bằng chứng xác thực. Biết số sê-ri không chứng minh người biết nó sở hữu chứng chỉ hay kiểm soát khóa riêng.

## 2. Định danh chủ thể trong chứng chỉ là gì?

Chứng chỉ liên kết khóa công khai với một chủ thể hoặc các thuộc tính định danh theo chính sách phát hành. Thông tin chủ thể có thể nằm trong trường `Subject` và các phần mở rộng, đặc biệt là `Subject Alternative Name` (SAN). Loại thuộc tính phù hợp phụ thuộc vào danh tính cần xác thực.

Ví dụ về các loại định danh:

- Máy chủ: tên DNS hoặc địa chỉ IP.
- Người dùng: định danh tài khoản hoặc thuộc tính cá nhân đã được xác minh theo chính sách.
- Thiết bị: mã thiết bị thuộc danh mục quản lý.
- Dịch vụ hoặc workload: URI hoặc định danh thuộc một namespace do tổ chức quản lý.
- Tổ chức: tên hoặc mã định danh tổ chức theo hồ sơ cấp phát.

Một thuộc tính xuất hiện trong chứng chỉ chưa tự động trở thành định danh đáng tin. CA phải xác minh quyền hoặc bằng chứng liên quan trước khi phát hành; bên xác thực phải kiểm tra chuỗi và so khớp thuộc tính với mục tiêu mong đợi. Ví dụ, một yêu cầu CSR có thể tự khai tên `admin.example.internal`, nhưng chữ ký CSR chỉ chứng minh người tạo yêu cầu có khả năng sử dụng khóa riêng tương ứng. Nó không tự chứng minh người đó có quyền đối với tên DNS đó.

### Subject và SAN

`Subject` là tên phân biệt (Distinguished Name, DN) của chủ thể trong chứng chỉ. DN có thể chứa các thuộc tính như tên thông thường, tổ chức hoặc đơn vị tổ chức. Tuy nhiên, tên hiển thị có thể trùng, thay đổi hoặc không đủ để xác định duy nhất một chủ thể.

SAN cho phép thể hiện nhiều loại định danh như DNS name, IP address, URI và các dạng tên khác theo tiêu chuẩn. Với xác thực máy chủ, tên DNS hoặc IP mục tiêu thường được kiểm tra trong SAN theo quy tắc áp dụng. Với workload hoặc danh tính dịch vụ, URI trong SAN có thể được dùng để ánh xạ đến hồ sơ nội bộ.

Không nên giả định trường `Subject` luôn là định danh chính hoặc mọi loại SAN đều có thể được so sánh theo cùng một quy tắc. Chính sách phải xác định loại định danh nào được phép, cách chuẩn hóa và nguồn dữ liệu nào xác minh thuộc tính đó.

## 3. Phân biệt các giá trị nhận diện thường gặp

Trong vận hành PKI, nhiều giá trị có thể được dùng để tra cứu nhưng có phạm vi và ý nghĩa khác nhau.

| Giá trị | Nhận diện điều gì? | Phạm vi và giới hạn |
|---|---|---|
| Số sê-ri | Một chứng chỉ do CA phát hành | Duy nhất trong phạm vi CA phát hành; không phải mã chủ thể toàn cầu |
| Issuer / CA phát hành | Nguồn đã ký chứng chỉ | Tên Issuer có thể không đủ để nhận diện khóa CA; cần xác minh đường dẫn và khóa |
| Cặp Issuer + Serial | Một chứng chỉ trong phạm vi phát hành | Thường dùng tra cứu chứng chỉ và mục thu hồi; cần định danh CA chính xác |
| Dấu vân tay chứng chỉ | Bản chứng chỉ cụ thể dựa trên hàm băm của dữ liệu chứng chỉ | Thay đổi nếu chứng chỉ được cấp lại với nội dung hoặc chữ ký khác |
| Subject DN | Tên chủ thể được ghi trong chứng chỉ | Có thể trùng hoặc thay đổi; không mặc nhiên là định danh duy nhất |
| SAN | Thuộc tính định danh thay thế như DNS, IP hoặc URI | Cần đúng loại, namespace, quy tắc so khớp và nguồn xác minh |
| Dấu vân tay khóa công khai | Khóa công khai cụ thể | Có thể giữ nguyên khi gia hạn cùng khóa hoặc thay đổi khi luân chuyển khóa |
| Định danh nội bộ ổn định | Chủ thể trong hệ thống quản lý danh tính | Được tổ chức quản lý qua nhiều lần cấp chứng chỉ; cần quy trình cấp và thay đổi |

Một hệ thống tốt lưu riêng các giá trị này thay vì đặt tất cả vào một trường chung tên `identity` hoặc `certificate_id`. Cách đặt tên và mô hình dữ liệu rõ ràng giúp tránh nhầm số sê-ri với tài khoản, nhầm dấu vân tay với chủ thể hoặc nhầm CA phát hành với danh tính người dùng.

## 4. Vì sao số sê-ri không thể làm định danh chủ thể lâu dài?

Một chủ thể có thể được cấp nhiều chứng chỉ trong suốt vòng đời. Mỗi lần cấp mới, gia hạn hoặc thay khóa có thể tạo ra số sê-ri khác. Chủ thể vẫn là cùng một người dùng, thiết bị hoặc dịch vụ nếu danh tính trong hệ thống quản lý chưa thay đổi.

Ngược lại, hai chứng chỉ có thể có cùng số sê-ri nhưng do hai CA khác nhau phát hành. Vì vậy, số sê-ri không đủ để nhận diện toàn cầu một chủ thể và cũng không đủ để xác định duy nhất chứng chỉ nếu bỏ qua CA phát hành.

### Ví dụ gia hạn

Một dịch vụ có định danh nội bộ `service-A`. CA cấp chứng chỉ đầu tiên với số sê-ri `1042`. Khi chứng chỉ gần hết hạn, dịch vụ được xác minh lại và nhận chứng chỉ mới với số sê-ri `2087`. Nếu hệ thống dùng số sê-ri làm mã danh tính, nó có thể tạo hai hồ sơ chủ thể khác nhau cho cùng một dịch vụ. Điều đó có thể làm mất liên kết quyền, lịch sử hoặc cấu hình khi gia hạn.

Thiết kế phù hợp là giữ định danh nội bộ `service-A`, đồng thời ghi nhận hai chứng chỉ ở hai khoảng thời gian khác nhau:

```text
Danh tính nội bộ: service-A
          |
          +------------------------------+
          |                              |
          v                              v
Chứng chỉ cũ                       Chứng chỉ mới
Issuer: CA-Workload                Issuer: CA-Workload
Serial: 1042                       Serial: 2087
Status: SUPERSEDED                 Status: ACTIVE
          |                              |
          +---------- cùng chủ thể ------+
```

Số sê-ri giúp phân biệt chứng chỉ cũ và mới. Định danh nội bộ giúp duy trì quan hệ với cùng chủ thể. Mỗi liên kết cần có thời điểm hiệu lực và trạng thái để bên xác thực không vô tình chấp nhận chứng chỉ cũ sau khi nó đã hết hạn hoặc bị thu hồi.

## 5. Định danh nội bộ ổn định và ánh xạ chủ thể

Định danh nội bộ ổn định là mã mà tổ chức hoặc hệ thống quản lý danh tính gán cho một chủ thể. Mã này không nên phụ thuộc vào số sê-ri chứng chỉ, dấu vân tay chứng chỉ hoặc một khóa công khai có thể được luân chuyển.

Định danh nội bộ có thể là mã người dùng, mã thiết bị, URI định danh workload hoặc một giá trị duy nhất khác trong miền quản trị. Không có một định dạng bắt buộc cho mọi tổ chức; điều quan trọng là định danh có phạm vi rõ, được cấp bởi nguồn có thẩm quyền và không bị tái sử dụng tùy tiện.

### Đặc tính cần có

- **Duy nhất trong miền:** phân biệt được các chủ thể trong tổ chức, tenant hoặc namespace.
- **Ổn định:** không đổi chỉ vì chứng chỉ được gia hạn hoặc khóa được thay.
- **Có nguồn gốc:** được tạo và quản lý bởi hệ thống có thẩm quyền.
- **Có thể kiểm toán:** mọi thay đổi liên kết đều có người hoặc hệ thống thực hiện, thời điểm và lý do.
- **Không tái sử dụng tùy tiện:** tránh gán lại mã của chủ thể đã kết thúc cho một chủ thể khác.
- **Có trạng thái vòng đời:** hỗ trợ active, disabled, suspended hoặc terminated theo quy ước quản trị.

### Quy trình ánh xạ

Sau khi nhận chứng chỉ, bên xác thực không nên dùng số sê-ri để tìm tài khoản trực tiếp. Quy trình tổng quát gồm:

1. Xác minh chữ ký, chuỗi chứng chỉ và trust anchor.
2. Kiểm tra thời hạn, mục đích, thuật toán và trạng thái thu hồi.
3. Xác minh bên trình chứng chỉ có thể sử dụng khóa riêng tương ứng trong phiên hiện tại.
4. Lấy thuộc tính định danh được phép từ Subject hoặc SAN theo profile.
5. Kiểm tra namespace, tenant, tổ chức và loại chủ thể.
6. Tra cứu thuộc tính đã xác minh trong registry hoặc hệ thống danh tính có thẩm quyền.
7. Ánh xạ đến đúng định danh nội bộ ổn định.
8. Kiểm tra trạng thái chủ thể và áp dụng chính sách cấp quyền.

Nếu không tìm được một ánh xạ duy nhất hoặc dữ liệu định danh mâu thuẫn, hệ thống nên từ chối hoặc chuyển sang quy trình xử lý được phê duyệt. Không tự chọn bản ghi đầu tiên có tên gần giống.

## 6. Một chứng chỉ có thể chứa nhiều thuộc tính định danh

SAN có thể chứa nhiều tên hoặc loại định danh. Ví dụ, chứng chỉ máy chủ có thể chứa nhiều DNS name cho cùng một dịch vụ; chứng chỉ workload có thể chứa URI định danh và một thuộc tính bổ sung theo profile. Việc có nhiều thuộc tính không có nghĩa mỗi thuộc tính đại diện cho một chủ thể khác nhau.

Chính sách cần xác định:

- Thuộc tính nào là định danh chính để ánh xạ.
- Thuộc tính nào chỉ là bí danh hoặc tên bổ sung.
- Các thuộc tính có phải cùng thuộc một chủ thể hay không.
- Nguồn nào xác minh quyền đối với từng thuộc tính.
- Có cho phép nhiều tenant hoặc namespace trong một chứng chỉ không.
- Cách xử lý khi một thuộc tính bị thay đổi hoặc chuyển sang chủ thể khác.

### Không gộp các loại tên

Tên DNS, địa chỉ IP, URI và email là các loại định danh khác nhau. Không nên chuyển đổi chúng thành một chuỗi chung rồi so sánh mà bỏ qua ngữ nghĩa. Ví dụ, một chuỗi trông giống tên DNS trong trường URI không tự động có cùng ý nghĩa với SAN kiểu DNS.

Việc chuẩn hóa cũng cần theo loại dữ liệu. So sánh tên DNS cần tuân thủ quy tắc tên miền và wildcard; so sánh URI cần xác định thành phần nào có ý nghĩa định danh; mã thiết bị có thể phân biệt chữ hoa/chữ thường theo quy ước của registry. Không áp dụng một phép chuyển chữ thường hoặc loại bỏ ký tự chung cho mọi loại định danh.

## 7. Số sê-ri trong CRL và OCSP

Số sê-ri rất quan trọng trong quản lý thu hồi vì CRL liệt kê các chứng chỉ bị thu hồi theo số sê-ri trong phạm vi của CA phát hành. Khi kiểm tra CRL, bên xác thực cần biết CRL thuộc CA nào và có bao phủ chứng chỉ đang xét hay không.

OCSP cũng xác định chứng chỉ cần tra cứu bằng cấu trúc `CertID`, trong đó có thông tin băm liên quan đến tên và khóa của CA phát hành cùng số sê-ri chứng chỉ. Điều này cho thấy số sê-ri cần được đặt trong ngữ cảnh CA; chỉ gửi một con số không đủ để xác định chứng chỉ cần kiểm tra.

### Ví dụ hai CA có cùng số sê-ri

| CA phát hành | Số sê-ri | Chủ thể | Trạng thái |
|---|---:|---|---|
| CA-Workload | 1042 | `service-A` | Revoked |
| CA-Device | 1042 | `device-17` | Good |

Nếu hệ thống chỉ lưu `serial=1042` và không lưu CA phát hành, nó không thể phân biệt hai chứng chỉ. Một lần tra cứu hoặc cập nhật trạng thái có thể áp dụng nhầm cho chứng chỉ còn lại. Khóa tra cứu cần chứa định danh CA chính xác cùng số sê-ri; tùy yêu cầu kiểm toán, nên lưu thêm dấu vân tay chứng chỉ.

### Thu hồi chứng chỉ không nhất thiết chấm dứt toàn bộ danh tính

Nếu một chủ thể có nhiều chứng chỉ, thu hồi một chứng chỉ thường nhắm đến chứng chỉ cụ thể đó. Ví dụ, một người dùng có chứng chỉ trên thiết bị công việc và một chứng chỉ khác trên thiết bị dự phòng. Việc thu hồi chứng chỉ của thiết bị bị mất không tự động có nghĩa tài khoản người dùng phải bị chấm dứt hoàn toàn.

Ngược lại, nếu nguyên nhân thu hồi là tài khoản bị xâm nhập hoặc chủ thể không còn đủ điều kiện, tổ chức có thể cần thu hồi nhiều chứng chỉ, vô hiệu hóa tài khoản và chấm dứt các phiên. Quyết định phụ thuộc nguyên nhân và chính sách vòng đời; không suy ra trạng thái toàn bộ chủ thể chỉ từ một số sê-ri.

## 8. Dấu vân tay chứng chỉ và dấu vân tay khóa công khai

Dấu vân tay chứng chỉ là giá trị băm tính trên biểu diễn chứng chỉ. Nó giúp nhận diện chính xác một bản chứng chỉ cụ thể. Nếu CA phát hành lại chứng chỉ với số sê-ri mới, thời hạn mới hoặc chữ ký mới, dấu vân tay toàn bộ chứng chỉ cũng thay đổi.

Dấu vân tay khóa công khai được tính từ khóa công khai. Nếu chứng chỉ mới được cấp với cùng cặp khóa, dấu vân tay khóa công khai có thể giữ nguyên dù số sê-ri và dấu vân tay chứng chỉ thay đổi. Nếu chủ thể luân chuyển khóa, dấu vân tay khóa công khai cũng thay đổi.

| Sự kiện | Số sê-ri | Dấu vân tay chứng chỉ | Dấu vân tay khóa công khai | Định danh nội bộ |
|---|---|---|---|---|
| Gia hạn, giữ nguyên khóa | Thường thay đổi | Thay đổi | Có thể giữ nguyên | Giữ nguyên nếu cùng chủ thể |
| Gia hạn và thay khóa | Thường thay đổi | Thay đổi | Thay đổi | Giữ nguyên nếu cùng chủ thể |
| Cấp chứng chỉ khác cho cùng chủ thể | Khác theo lần cấp | Khác | Có thể khác | Có thể giữ nguyên |
| Hai CA phát hành chứng chỉ cùng số sê-ri | Có thể giống nhau | Khác nếu nội dung khác | Có thể giống hoặc khác | Tùy chủ thể |
| Chuyển giao dịch vụ sang chủ sở hữu mới | Chứng chỉ mới thường được cấp | Thay đổi | Theo khóa mới hoặc chính sách chuyển giao | Cần đánh giá thay đổi chủ thể và quyền |

Không có một giá trị nào trong bảng thay thế hoàn toàn các giá trị còn lại. Hệ thống nên lưu số sê-ri cùng CA để tra cứu phát hành/thu hồi, dấu vân tay để nhận diện bản chứng chỉ, khóa công khai để theo dõi khóa và định danh nội bộ để quản lý chủ thể.

## 9. Mô hình dữ liệu ánh xạ an toàn

Một mô hình quản lý có thể tách thành ba nhóm bản ghi:

### Bản ghi chủ thể

| Trường | Ví dụ ý nghĩa |
|---|---|
| `principal_id` | Định danh nội bộ ổn định |
| `principal_type` | User, device, service hoặc workload |
| `namespace` / `tenant` | Miền quản trị của chủ thể |
| `owner` | Chủ sở hữu hoặc bộ phận chịu trách nhiệm |
| `account_status` | Active, disabled, suspended hoặc terminated |
| `created_at` / `ended_at` | Mốc vòng đời chủ thể |

### Bản ghi chứng chỉ

| Trường | Ví dụ ý nghĩa |
|---|---|
| `issuer_id` | Định danh CA phát hành đã được xác minh |
| `serial_number` | Số sê-ri trong phạm vi CA |
| `certificate_fingerprint` | Dấu vân tay của bản chứng chỉ cụ thể |
| `public_key_fingerprint` | Dấu vân tay khóa công khai |
| `subject_dn` | Subject DN trong chứng chỉ |
| `san_identifiers` | Các định danh SAN đã phân tích theo loại |
| `not_before` / `not_after` | Thời hạn chứng chỉ |
| `certificate_status` | Active, revoked, expired hoặc superseded |
| `key_usage_profile` | Mục đích sử dụng được phép |

### Bản ghi liên kết

| Trường | Ví dụ ý nghĩa |
|---|---|
| `principal_id` | Chủ thể nội bộ được liên kết |
| `certificate_reference` | Tham chiếu bản ghi chứng chỉ cụ thể |
| `mapping_source` | Nguồn xác minh định danh |
| `mapping_purpose` | Xác thực máy chủ, client, thiết bị hoặc workload |
| `valid_from` / `valid_until` | Khoảng thời gian liên kết có hiệu lực |
| `mapping_status` | Pending, active, ended hoặc rejected |
| `approved_by` | Người hoặc hệ thống phê duyệt |
| `change_reason` | Lý do tạo, thay đổi hoặc kết thúc liên kết |

Tách bản ghi giúp một chủ thể có thể có nhiều chứng chỉ theo thời gian hoặc nhiều chứng chỉ cho các mục đích khác nhau. Nó cũng giúp thu hồi một chứng chỉ mà không xóa lịch sử chủ thể, đồng thời cho phép điều tra chứng chỉ nào được dùng tại một thời điểm cụ thể.

## 10. Ánh xạ phải có phạm vi và mục đích

Một thuộc tính định danh có thể xuất hiện trong nhiều môi trường hoặc tenant. Ví dụ, URI `spiffe://example.internal/service/payments` có thể chỉ duy nhất nếu namespace `example.internal` được quản lý thống nhất và không có cơ chế cấp trùng. Một tên ngắn như `payments` có thể xuất hiện ở nhiều tenant.

Ánh xạ cần giới hạn theo:

- Loại chủ thể: người dùng, thiết bị, máy chủ, dịch vụ hoặc workload.
- Namespace và tenant.
- CA hoặc đường dẫn phát hành được chấp nhận.
- Profile và mục đích chứng chỉ.
- Môi trường như production, staging hoặc test.
- Khoảng thời gian hiệu lực của liên kết.
- Trạng thái tài khoản và điều kiện quản lý hiện tại.

Không nên cho phép chứng chỉ thử nghiệm được ánh xạ vào danh tính sản xuất chỉ vì trường SAN giống nhau. Cũng không nên ánh xạ chứng chỉ client và chứng chỉ máy chủ vào cùng một quyền chỉ vì chúng có chung Subject DN.

### Một chủ thể, nhiều vai trò

Một tổ chức có thể cấp cho cùng một người dùng nhiều chứng chỉ: một chứng chỉ xác thực người dùng, một chứng chỉ ký tài liệu và một chứng chỉ cho thiết bị. Các chứng chỉ này có thể cùng liên kết với một hồ sơ người dùng nhưng mục đích và quyền khác nhau. Hệ thống cần kiểm tra profile, EKU/KU và ngữ cảnh trước khi dùng liên kết để cấp quyền.

Tương tự, một dịch vụ có thể có chứng chỉ cho mTLS nội bộ và chứng chỉ cho xác thực máy chủ. Không nên mặc định mọi chứng chỉ liên kết với cùng `principal_id` đều có thể thay thế lẫn nhau.

## 11. Gia hạn, thay khóa và thay đổi chủ thể

### Gia hạn cùng khóa

Khi gia hạn, CA thường phát hành một chứng chỉ mới với số sê-ri mới và thời hạn mới. Khóa công khai có thể giữ nguyên. Hệ thống cần tạo bản ghi chứng chỉ mới và liên kết với cùng định danh nội bộ sau khi xác minh lại điều kiện cấp phát. Bản ghi chứng chỉ cũ được giữ trong lịch sử và chuyển trạng thái theo chính sách.

### Gia hạn cùng lúc thay khóa

Khi luân chuyển khóa, số sê-ri, dấu vân tay chứng chỉ và dấu vân tay khóa công khai có thể đều thay đổi. Định danh nội bộ chỉ nên giữ nguyên nếu có bằng chứng rằng chủ thể vẫn là cùng đối tượng và yêu cầu thay khóa được gửi bởi người hoặc hệ thống có thẩm quyền. Không chỉ dựa vào việc chứng chỉ mới chứa cùng một chuỗi tên.

### Thay đổi tên hoặc bí danh

Nếu tên DNS, URI hoặc thuộc tính SAN thay đổi, cần xác minh quyền đối với tên mới và xác định đó là thay đổi thuộc tính của cùng chủ thể hay chuyển giao sang chủ thể khác. Nếu một tên được chuyển từ dịch vụ A sang dịch vụ B, liên kết cũ phải được kết thúc và quyền của A không được tự động chuyển sang B.

### Chấm dứt chủ thể

Khi người dùng rời tổ chức, thiết bị bị thanh lý hoặc dịch vụ bị ngừng, hệ thống cần cập nhật trạng thái chủ thể, thu hồi hoặc ngừng chấp nhận các chứng chỉ liên quan và chấm dứt quyền theo chính sách. Việc chỉ đánh dấu một số sê-ri là đã thu hồi có thể chưa đủ nếu chủ thể có nhiều chứng chỉ hoặc phiên đang hoạt động.

## 12. Tránh các lỗi ánh xạ và chiếm đoạt danh tính

Nếu hệ thống gán chứng chỉ vào tài khoản chỉ dựa trên một tên hiển thị hoặc một số sê-ri, đối thủ có thể khai thác sự trùng lặp, thay đổi tên hoặc cấp phát từ CA khác để gây nhầm lẫn.

Các kiểm soát quan trọng gồm:

1. Chỉ sử dụng định danh được xác minh theo profile và nguồn có thẩm quyền.
2. Phân biệt loại SAN và áp dụng quy tắc so khớp đúng loại.
3. Giới hạn ánh xạ theo namespace, tenant, CA, mục đích và môi trường.
4. Không dùng số sê-ri đơn lẻ làm định danh chủ thể hoặc khóa tra cứu toàn cục.
5. Không dùng Subject DN hoặc Common Name làm định danh duy nhất nếu chưa có bảo đảm về tính duy nhất và vòng đời.
6. Xác minh quyền yêu cầu cấp mới hoặc thay thế chứng chỉ.
7. Duy trì lịch sử liên kết, không ghi đè bản ghi cũ khi gia hạn.
8. Không tái sử dụng định danh nội bộ hoặc bí danh đã kết thúc mà không có quy trình chuyển giao.
9. Kiểm tra trạng thái chủ thể trước khi duy trì quyền qua lần gia hạn.
10. Ghi nhận người phê duyệt, nguồn bằng chứng và lý do thay đổi.

### Không ánh xạ tự động theo tên giống nhau

Hai chứng chỉ có cùng Subject DN hoặc SAN không nhất thiết thuộc cùng một chủ thể. Có thể có CA khác nhau, tenant khác nhau, môi trường khác nhau hoặc một thuộc tính đã được chuyển giao. Ánh xạ cần dựa trên nguồn xác minh và phạm vi quản trị, không chỉ dựa vào so sánh chuỗi.

Nếu một chứng chỉ không ánh xạ duy nhất đến một chủ thể được phép, kết quả nên là từ chối hoặc chờ quy trình đăng ký/phê duyệt. Việc tự động gắn vào tài khoản có tên gần nhất có thể dẫn đến chiếm đoạt danh tính và quyền truy cập.

## 13. Ví dụ: hai chứng chỉ có cùng số sê-ri

Một hệ thống nhận hai chứng chỉ:

| Thuộc tính | Chứng chỉ A | Chứng chỉ B |
|---|---|---|
| CA phát hành | CA-User | CA-Device |
| Số sê-ri | 5001 | 5001 |
| Subject | `CN=Alex` | `CN=Alex` |
| SAN | URI của tài khoản người dùng | URI của thiết bị |
| Mục đích | Xác thực client người dùng | Xác thực thiết bị |

Nếu hệ thống chỉ lưu số sê-ri `5001` hoặc chỉ dùng `CN=Alex`, nó có thể nhầm hai chứng chỉ. Một chứng chỉ đại diện cho người dùng; chứng chỉ kia đại diện cho thiết bị. Hai CA khác nhau cũng có thể phát hành cùng số sê-ri trong phạm vi riêng của họ.

Hệ thống cần xác minh CA và đường dẫn của từng chứng chỉ, đọc SAN đúng loại, ánh xạ đến đúng loại chủ thể và áp dụng mục đích. Chứng chỉ A có thể liên kết với hồ sơ người dùng; chứng chỉ B liên kết với hồ sơ thiết bị. Không có lý do để tự động cấp quyền giống nhau cho cả hai.

## 14. Ví dụ: gia hạn chứng chỉ nhưng giữ nguyên danh tính

Một workload có định danh ổn định `workload:payments-worker` trong registry của tổ chức. Chứng chỉ hiện tại có Issuer là `Workload CA`, số sê-ri `A17F`, SAN URI thuộc namespace nội bộ và khóa công khai `K1`.

Đến kỳ gia hạn, workload tạo cặp khóa mới `K2`. CA xác minh yêu cầu, trạng thái workload và quyền của hệ thống yêu cầu, sau đó phát hành chứng chỉ mới với số sê-ri `B82C` và SAN URI đã được xác minh. Hệ thống kiểm tra chuỗi, mục đích, thời hạn, trạng thái thu hồi và xác nhận khóa riêng mới tương ứng với khóa công khai trong chứng chỉ.

Sau khi xác minh, hệ thống tạo liên kết mới giữa chứng chỉ `B82C` và cùng định danh `workload:payments-worker`. Chứng chỉ `A17F` được giữ trong lịch sử và chuyển sang trạng thái đã thay thế hoặc thu hồi theo kế hoạch. Quyền của workload được đánh giá từ hồ sơ và chính sách hiện tại, không được sao chép từ số sê-ri cũ sang số sê-ri mới.

Nếu workload đã bị xóa trước khi yêu cầu gia hạn, registry phải từ chối tạo liên kết mới dù CSR có chữ ký hợp lệ và SAN có cùng chuỗi URI. Chứng minh quyền kiểm soát khóa không thay thế việc xác minh chủ thể còn tồn tại và có quyền yêu cầu chứng chỉ.

## 15. Kiểm thử ánh xạ số sê-ri và định danh chủ thể

Kiểm thử cần chứng minh số sê-ri được dùng để nhận diện chứng chỉ, còn định danh chủ thể được dùng để liên kết đến hồ sơ quản trị.

| Tình huống | Kết quả mong đợi |
|---|---|
| Cùng chủ thể được gia hạn, số sê-ri mới | Chứng chỉ mới liên kết với cùng định danh nội bộ sau khi xác minh |
| Hai CA khác nhau phát hành cùng số sê-ri | Hai chứng chỉ được phân biệt bằng CA phát hành và số sê-ri |
| Cùng Subject DN nhưng SAN khác nhau | Ánh xạ theo thuộc tính định danh và profile; không gộp chỉ vì DN giống nhau |
| Cùng SAN nhưng thuộc tenant khác | Từ chối ánh xạ chéo tenant nếu chính sách không cho phép |
| Chứng chỉ có số sê-ri nhưng không có thuộc tính định danh được yêu cầu | Không tự suy ra chủ thể; xử lý theo profile |
| Chứng chỉ bị thu hồi nhưng tài khoản vẫn Active | Từ chối chứng chỉ cụ thể; tài khoản có thể cần thông tin xác thực khác |
| Tài khoản bị chấm dứt nhưng chứng chỉ chưa hết hạn | Từ chối theo trạng thái chủ thể và xử lý thu hồi |
| Dấu vân tay chứng chỉ thay đổi khi gia hạn cùng khóa | Cập nhật bản ghi chứng chỉ; giữ định danh nội bộ nếu cùng chủ thể |
| Khóa công khai thay đổi khi luân chuyển khóa | Xác minh khóa mới và quyền yêu cầu trước khi duy trì ánh xạ |
| Bí danh được chuyển sang chủ thể khác | Kết thúc liên kết cũ và phê duyệt liên kết mới |
| Chứng chỉ thử nghiệm có tên giống chứng chỉ sản xuất | Không ánh xạ chéo môi trường |
| Một chủ thể có nhiều chứng chỉ cho các mục đích khác nhau | Mỗi chứng chỉ chỉ được dùng trong phạm vi profile tương ứng |

### Kiểm thử thu hồi

Tạo hai chứng chỉ thử nghiệm có cùng số sê-ri nhưng thuộc hai CA khác nhau. Thu hồi chứng chỉ của CA thứ nhất và xác minh rằng trạng thái thu hồi chỉ áp dụng cho chứng chỉ trong phạm vi CA đó. Chứng chỉ thứ hai phải được đánh giá theo CRL/OCSP và chính sách của CA phát hành riêng. Bài kiểm thử này giúp phát hiện hệ thống tra cứu chỉ bằng số sê-ri.

## 16. Quy trình chẩn đoán khi ánh xạ sai

Khi chứng chỉ được chấp nhận về mặt mật mã nhưng ánh xạ đến tài khoản sai hoặc không tìm được chủ thể, cần kiểm tra theo thứ tự:

1. Xác định chính xác chứng chỉ nhận được bằng dấu vân tay và số sê-ri.
2. Xác minh CA phát hành và đường dẫn đến trust anchor.
3. Kiểm tra Subject DN, SAN và loại định danh thực tế.
4. Xác định profile và mục đích của chứng chỉ.
5. Kiểm tra quy tắc chuẩn hóa, phân biệt hoa thường và namespace.
6. Kiểm tra khóa tra cứu có bao gồm CA phát hành cùng số sê-ri hay không.
7. Kiểm tra registry có nhiều bản ghi trùng hoặc bí danh đã hết hiệu lực không.
8. Kiểm tra khoảng thời gian và trạng thái của liên kết chứng chỉ-chủ thể.
9. Xác minh sự kiện gia hạn, thay khóa, chuyển giao hoặc thu hồi gần nhất.
10. Kiểm tra trạng thái tài khoản và quyền hiện tại sau khi xác định đúng chủ thể.

Không sửa dữ liệu ánh xạ trực tiếp chỉ để kết nối hoạt động trở lại. Cần xác định nguồn gốc sai lệch, bằng chứng xác minh và người có thẩm quyền phê duyệt thay đổi. Ghi lại trạng thái trước/sau để hỗ trợ kiểm toán.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
|---|---|---|
| Dùng số sê-ri làm mã người dùng | Gia hạn tạo ra danh tính mới hoặc làm mất liên kết quyền | Dùng định danh nội bộ ổn định |
| Chỉ lưu số sê-ri, không lưu CA phát hành | Nhầm chứng chỉ của các CA khác nhau | Lưu định danh CA cùng số sê-ri |
| Coi số sê-ri là bí mật | Thiết kế xác thực dựa trên dữ liệu công khai | Dùng bằng chứng kiểm soát khóa và xác minh danh tính |
| Dùng Subject CN làm khóa chính | Tên trùng hoặc thay đổi dẫn đến ánh xạ sai | Dùng định danh được xác minh và namespace |
| Coi mọi SAN là cùng loại | So khớp sai DNS, IP, URI hoặc định danh khác | Phân tích và so khớp theo kiểu dữ liệu |
| Dùng dấu vân tay chứng chỉ làm danh tính lâu dài | Mỗi lần cấp lại trở thành một chủ thể mới | Dùng dấu vân tay cho bản chứng chỉ, principal ID cho chủ thể |
| Dùng dấu vân tay khóa làm danh tính duy nhất | Luân chuyển khóa làm mất liên kết chủ thể | Duy trì ánh xạ khóa theo thời gian |
| Ánh xạ chỉ dựa trên CA | Nhiều loại chủ thể do cùng CA cấp bị gộp | Kiểm tra định danh, profile và phạm vi |
| Gộp chứng chỉ của nhiều tenant | Quyền có thể bị cấp chéo | Giới hạn ánh xạ theo tenant và namespace |
| Ghi đè bản ghi cũ khi gia hạn | Mất lịch sử và khó điều tra | Lưu các bản ghi chứng chỉ và khoảng hiệu lực riêng |
| Thu hồi một serial rồi khóa nhầm toàn bộ tài khoản | Chủ thể hợp lệ khác bị ảnh hưởng | Phân biệt thu hồi chứng chỉ và trạng thái chủ thể |

## 18. Bảng kiểm thiết kế ánh xạ

Trước khi dùng chứng chỉ để xác định chủ thể, hãy xác nhận:

1. Số sê-ri được lưu trong ngữ cảnh CA phát hành, không dùng như mã chủ thể toàn cầu.
2. Dấu vân tay chứng chỉ được dùng để nhận diện bản chứng chỉ cụ thể khi cần.
3. Dấu vân tay khóa công khai được phân biệt với dấu vân tay chứng chỉ.
4. Subject DN và SAN được diễn giải theo profile và loại định danh.
5. Nguồn xác minh quyền đối với từng thuộc tính định danh được xác định.
6. Định danh nội bộ ổn định có phạm vi, nguồn cấp phát và quy tắc vòng đời rõ ràng.
7. Ánh xạ bao gồm CA, profile, mục đích, tenant, namespace và khoảng thời gian.
8. Gia hạn và thay khóa tạo bản ghi chứng chỉ mới mà không làm mất lịch sử chủ thể.
9. Thu hồi một chứng chỉ không tự động bị hiểu là chấm dứt toàn bộ chủ thể nếu chính sách không yêu cầu.
10. Trạng thái tài khoản và quyền được kiểm tra sau khi ánh xạ.
11. Các trường hợp số sê-ri trùng giữa CA, Subject trùng, SAN sai tenant và gia hạn đã được kiểm thử.
12. Mọi thay đổi liên kết đều có bằng chứng, người phê duyệt và lý do kiểm toán.

## 19. Những điều cần ghi nhớ

Số sê-ri là định danh của chứng chỉ trong phạm vi CA phát hành. Nó hữu ích cho tra cứu, CRL, OCSP và kiểm toán, nhưng không phải mã danh tính của người dùng, thiết bị hay dịch vụ. Khi cần xác định một chứng chỉ, phải đặt số sê-ri trong ngữ cảnh CA; dấu vân tay chứng chỉ có thể nhận diện chính xác bản chứng chỉ.

Định danh chủ thể được thể hiện qua Subject hoặc SAN theo profile và cần được xác minh, so khớp với nguồn có thẩm quyền. Hệ thống nên ánh xạ thuộc tính đó đến một định danh nội bộ ổn định. Định danh nội bộ được duy trì qua các lần gia hạn và thay khóa nếu chủ thể vẫn là cùng đối tượng; các bản chứng chỉ và khóa riêng vẫn có bản ghi, trạng thái và khoảng hiệu lực riêng.

Tách biệt số sê-ri, thuộc tính định danh, dấu vân tay, khóa công khai và định danh nội bộ giúp tránh nhầm lẫn khi gia hạn, thu hồi hoặc chuyển giao. Sau khi ánh xạ đúng chủ thể, hệ thống vẫn cần kiểm tra trạng thái tài khoản và chính sách cấp quyền. Nhờ vậy, một chứng chỉ hợp lệ được gắn với đúng danh tính và chỉ nhận quyền phù hợp với phạm vi đã được phê duyệt.
