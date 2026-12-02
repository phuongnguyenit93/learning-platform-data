# Presigned URL và cấp quyền tải lên hoặc tải xuống có thời hạn trên Alibaba Cloud OSS

## 1. Bài toán và mục tiêu

Trong ứng dụng bán hàng, người dùng tải ảnh đại diện, chứng từ hoặc tài liệu lên **Object Storage Service (OSS)**, còn nhân viên được phép tải hóa đơn về trong khoảng thời gian ngắn. Nếu ứng dụng trung chuyển mọi byte qua Spring Boot/ECS, máy ứng dụng vừa xử lý xác thực vừa phải chịu thêm băng thông, bộ nhớ, thời gian giữ kết nối và khả năng nghẽn khi nhiều người upload.

**Presigned URL** (URL có chữ ký, có thời hạn) giải quyết một phần bài toán: backend xác minh người dùng và **ký trước một thao tác OSS cụ thể**; trình duyệt hoặc đối tác sau đó gửi **GET/PUT trực tiếp tới OSS** bằng URL đó mà không cần biết AccessKey của backend. Đây là một cách ủy quyền ngắn hạn cho từng object và thao tác, không phải cơ chế đăng nhập người dùng.

Bài thuộc chương **Object Storage Service**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học sẽ kết nối kiến thức về RAM/STS, VPC/ECS, OSS, backend Spring Boot, mạng, CORS, audit và chi phí để xây dựng luồng upload/download an toàn.

Sau bài, người học có thể:

1. Giải thích cơ chế URL ký sẵn, giới hạn của **GET**, **PUT**, TTL, bucket và object key.
2. Phân biệt **Signature V4**, RAM permission, STS credentials, bucket policy, CORS và URL signing.
3. Thiết kế luồng **backend cấp quyền → browser upload trực tiếp → backend xác minh kết quả**.
4. Tạo presigned GET và PUT bằng OSS SDK với ví dụ Java và Python.
5. Phát hiện lỗi **SignatureDoesNotMatch**, **AccessDenied**, URL hết hạn, sai region/Host và lỗi CORS.
6. Hiểu vì sao presigned PUT **có thể dùng nhiều lần** trước khi hết hạn và có thể ghi đè cùng object key.
7. Chọn presigned PUT, **POST Policy**, **STS + OSS SDK** hoặc multipart cho từng nhu cầu.
8. Đặt kiểm soát bảo mật, log, giám sát, ngân sách và quy trình thử nghiệm/thu hồi.

## 2. Presigned URL là gì và không phải là gì?

Một presigned URL là **địa chỉ OSS có các tham số xác thực trong query string**, do bên có quyền tạo ra bằng khóa ký hợp lệ. URL gắn với phương thức HTTP, object key, thời hạn và những header/query đã đưa vào chữ ký.

| Yếu tố | Ý nghĩa | Ví dụ |
|---|---|---|
| Bucket | Không gian chứa object | shop-private-docs |
| Region | Vị trí bucket để ký và gọi OSS | ap-southeast-1 |
| Object key | Đường dẫn logic đến object | uploads/user-42/7c9a.png |
| HTTP method | Thao tác được cấp quyền | GET hoặc PUT |
| Expires | Khoảng sống của chữ ký | 300 giây |
| Signed headers | Header client phải gửi chính xác nếu đã ký | Content-Type: image/png |
| Signer identity | RAM principal/role tạo chữ ký | Role được cấp GetObject hoặc PutObject |
| URL | Địa chỉ OSS + query signature | HTTPS URL có x-oss-signature |

**Phạm vi URL được xác định bởi chữ ký và quyền của principal ký.** Một URL GET không tự thành quyền PUT; một URL PUT cho object A không được sửa path để ghi vào object B mà vẫn hợp lệ. Khi OSS nhận request, OSS kiểm tra tính hợp lệ của chữ ký, thời gian và các chính sách quyền đang áp dụng.

### 2.1. Đây là bearer capability, không phải token một lần

**Ai sở hữu URL còn hiệu lực có thể sử dụng quyền mà URL cấp**. OSS không tự biết người đang dùng URL có phải người dùng mà ứng dụng ban đầu đã xác thực hay không.

- **GET URL có thể truy cập nhiều lần** khi còn hợp lệ; truyền cho người khác đồng nghĩa chia sẻ quyền tải xuống.
- **PUT URL có thể dùng nhiều lần** trong thời gian hợp lệ; các lần PUT cùng object key có thể **ghi đè object** (hoặc tạo version mới nếu bucket bật versioning).
- Ngắn hạn **không có nghĩa single-use**; để đạt nghiệp vụ “mỗi người chỉ upload một lần”, backend phải tự quản lý **upload ticket**, object key ngẫu nhiên, trạng thái và luật hoàn tất.
- Không có chức năng mặc định “thu hồi đúng một URL đã phát” như xóa một session trong database. Có thể chờ TTL, thay đổi quyền/chứng thực, xóa/di chuyển object hoặc thay khóa khi phù hợp, nhưng những hành động này có tác động rộng và cần đánh giá.

### 2.2. Không nhầm với URL object thường

Với bucket **public-read**, URL trực tiếp có thể đọc được không cần chữ ký; việc tạo GET signed URL không làm bucket tự động private. Với bucket **private**, request không có quyền thường bị từ chối, còn URL ký hợp lệ có thể cho phép GET/PUT trong phạm vi được cấp. **Bucket ACL, policy, object ACL và quyền RAM** vẫn quyết định kết quả thực tế.

Không cung cấp **AccessKey ID/Secret** cho trình duyệt hoặc thiết bị người dùng chỉ để hỗ trợ upload. AccessKey là credential gốc; URL ký sẵn chỉ bộc lộ quyền hạn hẹp trong thời gian ngắn, dù bản thân URL vẫn phải được bảo vệ.

## 3. Luồng hệ thống: backend ký, client truyền trực tiếp đến OSS

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Browser / mobile app
    participant API as Spring Boot / ECS backend
    participant IAM as RAM / STS role
    participant OSS as OSS private bucket
    U->>API: POST /uploads/authorize + metadata
    API->>API: Xác thực user, quota, path, loại file
    API->>IAM: Lấy credential phù hợp (ở server)
    IAM-->>API: Credential/role đã giới hạn
    API->>API: Tạo random object key và V4 PUT URL
    API-->>U: PUT URL + expiry + signed headers + ticket
    U->>OSS: HTTPS PUT file theo signed URL
    OSS-->>U: HTTP 200 + ETag
    U->>API: POST /uploads/complete + ticket
    API->>OSS: Kiểm tra object metadata/size/checksum
    OSS-->>API: HEAD/metadata kết quả
    API->>API: Validate, scan/quarantine nếu cần
    API-->>U: Upload hoàn tất hoặc đang kiểm tra
~~~

**Hai tuyến truyền khác nhau:**

1. **Control plane:** client ↔ backend để xác thực, phát quyền, tạo ticket và ghi trạng thái.
2. **Data plane:** client ↔ OSS để truyền file trực tiếp. File lớn không nhất thiết đi qua ECS backend.

Ưu điểm là giảm áp lực I/O ở backend, nhưng không loại bỏ trách nhiệm kiểm soát người dùng, kích cỡ file, định dạng thật, nội dung độc hại, tác vụ xử lý sau upload và hóa đơn phát sinh từ OSS.

### 3.1. Luồng tải xuống có thời hạn

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người xem
    participant API as Backend
    participant OSS as OSS private bucket
    U->>API: GET /documents/123/download-link
    API->>API: Kiểm tra ACL/quyền nghiệp vụ với document 123
    API->>API: Tra object key thật, ký GET 120 giây
    API-->>U: HTTPS presigned GET URL
    U->>OSS: GET object qua URL
    OSS-->>U: File bytes / HTTP status
~~~

Backend **không** nhận đường dẫn arbitrary từ client rồi ký bất kỳ object nào. Thay vào đó, client đưa **document ID**; backend truy vấn metadata được quản lý để tìm object key và xác minh chủ sở hữu, trạng thái, phân loại dữ liệu trước khi ký.

## 4. Signature V4: cấu trúc và thời hạn

Alibaba Cloud OSS khuyến nghị **Signature Version 4 (V4)** với thuật toán **OSS4-HMAC-SHA256**. Trong triển khai mới, dùng SDK hỗ trợ V4 thay vì viết thủ công thuật toán HMAC, canonical request, encode path/query hoặc dùng các ví dụ V1 cũ. OSS Signature V1 bị hạn chế và ngừng duy trì cho nhóm khách hàng/bucket mới theo lộ trình từ năm 2025.

### 4.1. Các tham số chính của V4

Một URL dạng minh họa (chữ ký đã rút gọn, **không thể dùng để truy cập thật**):

~~~text
https://shop-private-docs.oss-ap-southeast-1.aliyuncs.com/
  invoices/2026/invoice-123.pdf
  ?x-oss-signature-version=OSS4-HMAC-SHA256
  &x-oss-credential=EXAMPLEKEY%2F20261129%2Fap-southeast-1%2Foss%2Faliyun_v4_request
  &x-oss-date=20261129T020000Z
  &x-oss-expires=120
  &x-oss-signature=EXAMPLE_REDACTED
~~~

Trên thực tế URL phải **ở một dòng, được URL-encode đúng, không chứa dấu cách/xuống dòng thừa**. Các giá trị trên chỉ nhằm giải thích tham số:

| Query parameter | Ý nghĩa |
|---|---|
| x-oss-signature-version | Phiên bản chữ ký OSS4-HMAC-SHA256 |
| x-oss-credential | AccessKey ID + ngày + region + service + phạm vi ký |
| x-oss-date | Thời điểm ký UTC theo định dạng ISO 8601 rút gọn |
| x-oss-expires | Thời gian hợp lệ tính bằng giây từ x-oss-date |
| x-oss-signature | Giá trị HMAC để OSS xác thực request |
| x-oss-security-token | Bắt buộc khi URL được ký bằng credential STS |
| x-oss-additional-headers | Các header tùy chọn được yêu cầu tham gia chữ ký |

Không nên thay bất kỳ query parameter, domain, path hay header đã được ký sau khi URL phát hành. Việc thêm tham số xử lý ảnh, thay đổi header hoặc encode lại URL có thể làm **SignatureDoesNotMatch** nếu ảnh hưởng canonical request.

### 4.2. Giới hạn TTL quan trọng

Theo tài liệu V4 của OSS:

| Nguồn credential ký | TTL V4 hợp lệ | Giới hạn hiệu lực thực tế |
|---|---:|---|
| AccessKey pair hợp lệ | 1 đến **604.800 giây** (7 ngày) | TTL, quyền và điều kiện credential/policy |
| Temporary credential STS | 1 đến **43.200 giây** (12 giờ) | **Không thể sử dụng sau khi STS token hết hạn**, dù x-oss-expires chưa hết |

Ví dụ STS còn 10 phút nhưng backend ký một URL có TTL 30 phút: **đừng hứa URL dùng được đủ 30 phút**. Hiệu lực khả dụng phụ thuộc điều kiện đồng thời của URL, STS token và quyền hiện hành. Trong ứng dụng thực, nên giới hạn TTL theo **cả TTL nghiệp vụ và thời gian sống còn lại của STS** với buffer nhỏ cho độ lệch đồng hồ.

**Đề xuất vận hành** (không phải giới hạn bắt buộc của OSS):

- Link tải chứng từ cá nhân: thường **60–300 giây**.
- Link upload ảnh hồ sơ: thường **3–10 phút**.
- File lớn hoặc mạng chậm: dựa trên thời gian khởi tạo request, đặc điểm upload và chiến lược multipart/resumable; không tăng TTL quá dài chỉ để tránh lỗi trải nghiệm.
- Nếu người dùng hết hạn, **xác thực lại và cấp URL mới** cho đúng object/ticket.

### 4.3. Đồng hồ và khoảng hợp lệ

V4 sử dụng **x-oss-date** và **x-oss-expires**. Theo tài liệu OSS, thời điểm request phải thỏa điều kiện bắt đầu với độ lệch cho phép khoảng 15 phút trước x-oss-date và không muộn hơn thời điểm kết thúc. Backend ký cần dùng đồng hồ được đồng bộ (NTP) và region chính xác.

Đừng giải quyết lỗi hết hạn bằng cách đặt thời gian system clock tùy ý hoặc sửa trực tiếp query string; sửa nguồn tạo chữ ký và phát hành URL mới. Lưu thời điểm hết hạn trong response của ứng dụng để client chủ động yêu cầu link mới.
## 5. Quyền RAM/STS: ai được phép ký và ai được phép dùng URL?

**Ký URL được thực hiện cục bộ bởi SDK**, thường không cần gọi trực tiếp OSS để xin phép ký. Tuy nhiên URL chỉ được OSS chấp nhận nếu **principal sở hữu credential dùng để ký** có quyền tương ứng tại thời điểm request, cùng các kiểm soát như bucket policy và điều kiện STS.

| URL dự kiến | Quyền OSS tối thiểu thường dùng | Mục đích |
|---|---|---|
| Presigned GET cho object | **oss:GetObject** | Tải/đọc đúng object |
| Presigned PUT cho object | **oss:PutObject** | Tạo hoặc ghi object |
| Backend kiểm tra object sau PUT | **oss:GetObject** hoặc quyền lấy metadata tương ứng | HEAD/xác minh object |
| Multipart upload | Quyền cho các thao tác multipart phù hợp | Initiate, UploadPart, Complete/Abort |
| Xóa object theo nghiệp vụ | **oss:DeleteObject** (nếu thật sự cần) | Không cấp chỉ vì ứng dụng có upload |

Đối với người dùng ứng dụng, quyền không đồng nghĩa quyền RAM trực tiếp: backend là bên **xác thực người dùng nghiệp vụ** và quyết định có nên cấp URL hay không.

### 5.1. Tài khoản cấp quyền theo nguyên tắc tối thiểu

**Không ký bằng AccessKey của root account**. Với backend ECS, ACK hoặc Function Compute, ưu tiên **RAM role và temporary credentials** thông qua cơ chế instance role/pod identity hoặc cơ chế ủy quyền được dịch vụ hỗ trợ; SDK lấy credential từ provider chain mà không chứa khóa trong source code.

Ví dụ chính sách RAM **minh họa** cho một signing service chuyên cấp PUT vào prefix uploads/ và GET cho cùng prefix:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject",
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:shop-private-docs/uploads/*"
      ]
    }
  ]
}
~~~

Đây là ví dụ phạm vi **prefix**, không phải bộ chính sách production đầy đủ. Tùy khả năng kiểm tra metadata, quy trình multipart, điều kiện account/region và bucket policy, ứng dụng có thể cần quyền khác. Đừng cấp **oss:*** trên **acs:oss:*:*:** chỉ vì muốn dùng SDK nhanh.

Tách role/đường API **GET** và **PUT** khi mức độ nhạy cảm cao: signing service chỉ có quyền upload không nên tự động được đọc hóa đơn thuộc một bucket khác; hệ thống phát link tải hóa đơn chỉ được GET các object phù hợp chính sách.

### 5.2. STS và thời gian sống của signing key

Khi ký bằng **Security Token Service (STS)**:

1. Backend được ủy quyền AssumeRole hoặc nhận credentials qua role của dịch vụ.
2. SDK tạo URL với AccessKey ID/Secret tạm thời và **security token** đi kèm.
3. URL chứa tham số **x-oss-security-token**; người dùng sử dụng URL nhưng **không nhận SecretAccessKey**.
4. OSS kiểm tra chữ ký, thời gian, token và quyền được cấp cho role/session.
5. Hết thời hạn STS session, URL do phiên đó ký cũng không còn dùng được.

Sử dụng STS tăng khả năng giới hạn quyền và giảm tác động lộ khóa lâu dài, nhưng URL đã cấp vẫn là **bí mật ngắn hạn**. Không đồng nhất “STS token trong URL” với việc người dùng có thể dùng nó để tạo request khác: người dùng không có secret để ký yêu cầu khác nếu chỉ được cung cấp URL presigned.

### 5.3. Bucket policy và các giới hạn khác

Ngay cả khi URL có chữ ký hợp lệ, request vẫn có thể bị chặn bởi:

- Bucket policy không cho principal ký truy cập.
- Quy tắc IP/VPC/network conditions không khớp IP của **client** tải file trực tiếp.
- Object không tồn tại (GET), hoặc policy/ngữ cảnh mã hóa không cho đọc.
- Quy tắc chống public access hoặc ACL/authorization tổng hợp không cho thao tác.
- OSS endpoint/region sai, thời gian hoặc signed headers không khớp.

Đặc biệt khi backend ký ở VPC nhưng người dùng upload từ Internet, **IP nguồn của request PUT là IP người dùng**, không phải IP của backend. Nếu RAM/bucket policy khóa **acs:SourceIp** chỉ vào IP NAT của ECS backend, request client trực tiếp có thể bị **AccessDenied**. Cần thiết kế điều kiện quyền theo đường đi thật thay vì mở toàn bộ quyền để chữa lỗi.

## 6. Thiết kế presigned GET để tải xuống có thời hạn

**Tình huống:** nhân viên cần tải hóa đơn **invoice-123.pdf** thuộc đơn hàng đã được họ phân quyền. Bucket private lưu object tại key **invoices/2026/order-123.pdf**.

Luồng nên là:

1. Người dùng gửi **document ID** và bearer/session token tới backend.
2. Backend kiểm tra danh tính, tenant ID, quan hệ với tài liệu, trạng thái phê duyệt và quyền **download**.
3. Backend truy vấn database để lấy **object key** nội bộ; không nhận bucket/key tùy ý rồi ký.
4. Backend ký **GET** với TTL ngắn và trả URL cho đúng người dùng qua **HTTPS**.
5. Client tải trực tiếp từ OSS. URL có thể dùng lại trước khi hết hạn; backend ghi **audit sự kiện phát link**, OSS access logging (nếu bật) ghi sự kiện tải thực tế.
6. Khi URL hết hạn, người dùng xin lại link và backend **kiểm tra quyền một lần nữa**.

### 6.1. Phân biệt phát URL với đã tải xuống

Backend phát link thành công không đồng nghĩa client đã đọc object. Có thể xảy ra URL hết hạn, mất mạng, người dùng không bấm tải, request GET bị chặn hoặc file không tồn tại.

Không đánh dấu trạng thái **Downloaded** chỉ vì API ký trả 200. Nếu nghiệp vụ cần audit tải thực tế, phải kết hợp **OSS server access logs**, ứng dụng client callback không đáng tin cậy nếu dùng đơn lẻ, và cơ chế correlating object/request/time đã được thiết kế.

### 6.2. Tên file tải xuống và response headers

Có thể muốn tên file hiển thị khác object key hoặc mở PDF trong trình duyệt thay vì tải về. Các response header như **Content-Disposition**, **Content-Type**, xử lý Range hoặc response override có thể phụ thuộc tham số GET và tính năng SDK.

Nếu đưa **response-content-disposition** hay tham số xử lý ảnh vào request được ký, **phải ký đúng tham số đó** từ đầu. Việc người dùng tự nối thêm query vào URL có thể phá chữ ký hoặc sinh ra semantics không được phép.

Không đặt object key có chứa thông tin định danh nhạy cảm rõ ràng nếu có thể tránh; object key thường xuất hiện trong URL, logs và request. Dùng ID ngẫu nhiên/opaque và lưu tên hiển thị trong database.

## 7. Thiết kế presigned PUT cho upload trực tiếp

**Tình huống:** khách hàng upload ảnh đại diện dưới 5 MiB, backend tạo key **uploads/user-42/uuid.png** và ký PUT TTL 300 giây. Browser tải file **trực tiếp tới OSS**, sau đó báo backend kiểm tra.

### 7.1. Phân biệt các ràng buộc

| Đặc điểm | Có thể gắn vào chữ ký PUT? | Cách áp dụng |
|---|---|---|
| Bucket và object key | Có | Backend tự tạo key; URL không được sửa path |
| HTTP method | Có | PUT khác GET/HEAD |
| Thời hạn | Có | expires ngắn, hiệu lực còn phụ thuộc STS |
| Content-Type | Có thể đưa vào header ký | Client phải gửi **giá trị trùng khớp** |
| Một số x-oss-* metadata | Có thể ký theo SDK | Giữ nguyên header ký; quản lý semantics |
| Chỉ dùng một lần | **Không phải tính năng mặc định** | Ticket/state machine, object version, kiểm tra ở backend |
| Giới hạn chính xác kích thước upload | Không nên chỉ dựa vào URL PUT đơn giản | Backend kiểm tra sau upload; cân nhắc POST Policy cho ràng buộc trước khi nhận |
| Xác minh MIME/thực chất file | Không chỉ nhờ Content-Type | Sniff/scan ở backend hoặc pipeline xử lý |
| Tránh overwrite | Không tự bảo đảm | Key ngẫu nhiên + ticket/conditional write/versioning nếu hỗ trợ |
| Phát quyền theo từng user | Không do OSS tự biết user app | Backend authN/authZ trước khi ký |

**Quan trọng:** header **Content-Type** chỉ là khai báo do client gửi. Dù đã ký đúng Content-Type, kẻ gửi vẫn có thể upload nội dung độc hại bên trong file giả ảnh. Với file nhận từ người dùng, cần kiểm tra magic bytes, decode an toàn, virus scan, kích cỡ thật, MIME và quy trình **quarantine → verified → publish**.

### 7.2. Tại sao PUT URL lặp lại là nguy cơ?

Giả sử backend ký PUT cho **profile.png** trong 10 phút và trả URL. Một người upload ảnh hợp lệ, backend đánh dấu ảnh đã kiểm tra. Nhưng nếu URL bị rò rỉ trong thời hạn, người khác có thể **PUT lần thứ hai vào cùng key** và thay object đã xác nhận.

Cách giảm rủi ro:

1. Sử dụng **object key ngẫu nhiên**, không dùng cố định profile.png cho upload nhận từ client.
2. Tạo **ticket** với trạng thái **AUTHORIZED → UPLOADED → VALIDATED → PUBLISHED/REJECTED**.
3. Upload vào **quarantine prefix** mà ứng dụng không công bố trực tiếp.
4. Sau kiểm tra, **copy/di chuyển logic** sang key xuất bản khác hoặc ghi tham chiếu tới một **version ID** đã xác minh, tùy thiết kế.
5. Nếu cần chống write-after-validate, dùng cơ chế object versioning, điều kiện PUT và quyền viết được thiết kế đúng; không mặc định ticket tự vô hiệu hóa URL tại OSS.
6. TTL ngắn và phân tách quyền GET/PUT; khi hoàn tất không tiếp tục cấp link cho cùng key.

### 7.3. Tải file lớn bằng presigned PUT

Một presigned PUT đơn lẻ thích hợp tệp nhỏ/vừa, mạng tương đối ổn định. Đối với video vài GiB hoặc upload phải tiếp tục sau mất mạng, cân nhắc **Multipart Upload**:

- Tạo upload session (InitiateMultipartUpload), xác thực quyền/định danh object.
- Chia file thành parts và cấp chữ ký phù hợp cho **UploadPart** nếu dùng presigned per-part.
- Upload parts, ghi part number + ETag, sau đó thực hiện **CompleteMultipartUpload** có kiểm soát.
- Với failure, resume những part chưa hoàn tất; hủy multipart dang dở sau thời hạn lưu.
- Quản lý signing/complete ở server để không cho client tự hợp nhất nội dung không được kiểm chứng.

Tuy có thể tạo presigned URL cho từng part, độ phức tạp, số lần round-trip và kiểm soát thứ tự/ETag tăng lên. Với app upload lớn thường xuyên, **STS temporary credentials + OSS SDK uploader/resumable upload** phù hợp hơn. Với browser upload dạng HTML form có điều kiện kích cỡ, cân nhắc **POST Policy**.
## 8. Ví dụ Java: phát presigned GET/PUT dùng OSS Signature V4

Java/Spring Boot backend có thể dùng OSS SDK for Java với **GeneratePresignedUrlRequest** và **SignVersion.V4**. Ví dụ dưới đây chỉ minh họa dịch vụ ký. Cần thêm dependency OSS Java SDK tương thích vào ứng dụng và **xác minh quyền người dùng trước khi gọi các hàm ký**.

~~~java
import com.aliyun.oss.ClientBuilderConfiguration;
import com.aliyun.oss.HttpMethod;
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSClientBuilder;
import com.aliyun.oss.common.auth.CredentialsProviderFactory;
import com.aliyun.oss.common.comm.SignVersion;
import com.aliyun.oss.model.GeneratePresignedUrlRequest;
import java.net.URL;
import java.util.Date;

public final class OssV4PresignService implements AutoCloseable {
    private final OSS oss;
    private final String bucket;

    public OssV4PresignService(
            String endpoint, String region, String bucket) {
        this.bucket = bucket;

        ClientBuilderConfiguration config =
                new ClientBuilderConfiguration();
        config.setSignatureVersion(SignVersion.V4);

        // Demo: credential từ môi trường SERVER, không từ browser.
        // Production: ưu tiên RAM role và temporary credentials.
        oss = OSSClientBuilder.create()
                .endpoint(endpoint)
                .region(region)
                .credentialsProvider(
                    CredentialsProviderFactory
                        .newEnvironmentVariableCredentialsProvider())
                .clientConfiguration(config)
                .build();
    }

    public URL signUpload(String controlledKey,
                          String contentType,
                          long ttlSeconds) {
        requireShortTtl(ttlSeconds);

        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                    bucket, controlledKey, HttpMethod.PUT);

        request.setExpiration(new Date(
                System.currentTimeMillis() + ttlSeconds * 1000L));

        // Nếu Content-Type được ký, client phải gửi đúng giá trị.
        request.setContentType(contentType);
        return oss.generatePresignedUrl(request);
    }

    public URL signDownload(String controlledKey,
                            long ttlSeconds) {
        requireShortTtl(ttlSeconds);

        GeneratePresignedUrlRequest request =
                new GeneratePresignedUrlRequest(
                    bucket, controlledKey, HttpMethod.GET);

        request.setExpiration(new Date(
                System.currentTimeMillis() + ttlSeconds * 1000L));

        return oss.generatePresignedUrl(request);
    }

    private static void requireShortTtl(long seconds) {
        // Đây là policy của ứng dụng, không phải giới hạn V4.
        if (seconds < 1 || seconds > 900) {
            throw new IllegalArgumentException("TTL must be 1..900s");
        }
    }

    @Override
    public void close() {
        oss.shutdown();
    }
}
~~~

Giá trị tạo service minh họa: endpoint **https://oss-ap-southeast-1.aliyuncs.com**, region **ap-southeast-1**, bucket đã tồn tại. Server ký đúng key **uploads/user-42/opaque-id.png** do backend tự tạo; không nhận bucket/key tùy ý từ client.

Khi tích hợp Spring Boot:

- **POST /api/uploads/authorize** kiểm tra user, quota, file metadata, sinh key, lưu ticket rồi mới gọi **signUpload**.
- **GET /api/documents/{id}/download-link** kiểm tra tenant/ACL và tra object key nội bộ rồi gọi **signDownload**.
- Đăng ký OSS client theo vòng đời bean và shutdown đúng; không tạo client cho mỗi HTTP request.
- Tránh in **presigned URL đầy đủ** vào application logs, error logs, access logs, tracing hoặc analytics.
- Trong production, thay EnvironmentVariableCredentialsProvider bằng **role/STS provider** phù hợp. Chính sách 900 giây của ví dụ không tự biết STS hết hạn khi nào; cần tính TTL theo credential session còn lại.

### 8.1. Kiểm thử bằng curl

Sau khi backend trả URL hợp lệ:

~~~bash
# Dùng URL PUT thực, giữ nguyên toàn bộ query signature.
curl -X PUT \
  -H "Content-Type: image/png" \
  --upload-file "./avatar.png" \
  "<PRESIGNED_PUT_URL>"

# Cần GET URL riêng sau khi upload được xác minh.
curl -L -o "./downloaded-avatar.png" \
  "<PRESIGNED_GET_URL>"
~~~

Thay placeholder bằng URL thật **chỉ ở máy thử được cấp quyền**, không xuất URL ra CI/build logs. Để kiểm tra lỗi, ghi **HTTP status** và **x-oss-request-id**, tuyệt đối không ghi full query signature. Trên Windows PowerShell 5.1, dùng **curl.exe** thay cho alias curl.

Nếu PUT được ký kèm Content-Type hoặc các x-oss-* headers, request phải gửi **chính xác các headers đã ký**. Dùng GET URL để PUT sẽ không hợp lệ. Đừng sửa query string hoặc encode lại object key bằng tay.

## 9. Ví dụ Python SDK V2: tạo URL và signed headers

OSS SDK Python V2 có package **alibabacloud_oss_v2** với API **client.presign**. Kết quả **PresignResult** cung cấp **method, url, expiration và signed_headers**. Ví dụ chỉ tạo chữ ký, không upload object:

~~~python
from datetime import timedelta
import alibabacloud_oss_v2 as oss

BUCKET = "shop-private-docs"
REGION = "ap-southeast-1"

config = oss.config.load_default()
config.credentials_provider = (
    oss.credentials.EnvironmentVariableCredentialsProvider()
)
config.region = REGION
client = oss.Client(config)

put_result = client.presign(
    oss.PutObjectRequest(
        bucket=BUCKET,
        key="uploads/user-42/opaque-uuid.png",
        content_type="image/png",
    ),
    expires=timedelta(seconds=300),
)

get_result = client.presign(
    oss.GetObjectRequest(
        bucket=BUCKET,
        key="invoices/2026/order-123.pdf",
    ),
    expires=timedelta(seconds=120),
)

# Trả qua HTTPS cho user đã được phân quyền; không log result.url.
for name, result in [("PUT", put_result), ("GET", get_result)]:
    print(
        name,
        "method=", result.method,
        "expires=", result.expiration,
        "signed header names=", list(result.signed_headers or {}),
    )
~~~

Cài SDK Python V2 từ package chính thức (ví dụ **pip install alibabacloud-oss-v2**) trong môi trường sandbox được cấp quyền. Khi triển khai app thật, dùng credential từ RAM role hoặc STS provider được hỗ trợ; ví dụ môi trường chỉ phục vụ minh họa. V2 hỗ trợ ký V4 và xử lý canonical query thay vì viết thủ công.

**Lưu ý:** client sử dụng URL phải gửi đúng **method và signed_headers** trả về. Với Content-Type đã ký là **image/png**, gửi text/plain hoặc không gửi Content-Type có thể làm request trả 403. Ký GET và PUT là hai request độc lập, không thể tái sử dụng GET URL để upload.

## 10. Upload từ trình duyệt: cấu hình CORS đúng

Giả sử ứng dụng chạy tại **https://app.example.com**, còn browser PUT tới endpoint OSS của bucket. Hai địa chỉ khác origin nên browser cần **Cross-Origin Resource Sharing (CORS)**.

### 10.1. Cấu hình CORS minh họa

Trong **OSS Console → Bucket → CORS**, đặt theo nhu cầu thực tế:

| Thuộc tính | Giá trị thử nghiệm | Mục đích |
|---|---|---|
| AllowedOrigins | https://app.example.com | Giới hạn website được browser chấp nhận |
| AllowedMethods | PUT, GET, HEAD (POST nếu dùng POST Policy) | Những phương thức app sử dụng |
| AllowedHeaders | Content-Type, x-oss-* hoặc * khi cần và đã đánh giá | Cho preflight và signed headers |
| ExposeHeaders | ETag, x-oss-request-id | Frontend đọc thông tin xác minh/debug |
| MaxAgeSeconds | 600 | Cache preflight trong trình duyệt |

OSS xử lý preflight **OPTIONS** theo CORS rule. **CORS không thay cho xác thực**: curl/mobile client có thể gửi request ngoài trình duyệt dù website không nằm trong AllowedOrigins; OSS vẫn phải kiểm tra signed URL, RAM và bucket policy. Không cấu hình AllowedOrigins là **\*** rồi coi bucket đã được bảo vệ.

### 10.2. Giao kèo API phát upload ticket

Backend tự thiết kế response schema, ví dụ:

~~~json
{
  "ticketId": "upl-7a13",
  "method": "PUT",
  "url": "<PRESIGNED_PUT_URL>",
  "headers": {
    "Content-Type": "image/png"
  },
  "expiresAt": "2026-11-29T10:05:00Z"
}
~~~

Đây là **giao kèo của ứng dụng**, không phải response bắt buộc của OSS. Backend chỉ phát sau authentication/authorization/quota checks. URL và headers trong response phải tương ứng nhau.

### 10.3. Frontend gọi PUT và báo hoàn tất

~~~javascript
async function uploadAvatar(file) {
  const ticketResponse = await fetch("/api/uploads/authorize", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      displayName: file.name,
      declaredSize: file.size,
      declaredType: file.type
    })
  });
  if (!ticketResponse.ok) throw new Error("Not authorized");
  const ticket = await ticketResponse.json();

  // Không đưa token/cookie của ứng dụng vào request tới OSS.
  const ossResponse = await fetch(ticket.url, {
    method: ticket.method,
    headers: ticket.headers,
    body: file
  });
  if (!ossResponse.ok) {
    throw new Error("OSS upload failed: " + ossResponse.status);
  }

  const completeResponse = await fetch("/api/uploads/complete", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticketId: ticket.ticketId })
  });
  if (!completeResponse.ok) {
    throw new Error("Upload not yet validated");
  }
  return await completeResponse.json();
}
~~~

Client có thể kiểm tra trước file.size và file.type để cải thiện UX, nhưng backend phải xác minh **object thực tế** sau khi upload. Browser không gửi application JWT sang OSS, không thêm custom Authorization header tự phát và không tự sửa query URL. Nếu cần đọc ETag hoặc x-oss-request-id trong JavaScript, cấu hình **ExposeHeaders** thích hợp.

### 10.4. Lỗi CORS khác lỗi chữ ký

- **curl PUT thành công, browser báo CORS**: tập trung kiểm tra **Origin, AllowedMethods, AllowedHeaders** và preflight.
- **HTTP 403 SignatureDoesNotMatch**: request tới được OSS nhưng khác chữ ký; kiểm tra Content-Type, x-oss headers, path, Host và TTL.
- **HTTP 403 AccessDenied**: có thể do quyền principal/STS/bucket policy hoặc điều kiện IP nguồn không phù hợp.
- **HTTP 200 từ PUT nhưng backend chưa công bố file**: có thể là đúng thiết kế nếu đang ở trạng thái **quarantine/validation**.
## 11. Thiết kế upload ticket và xác minh sau khi tải lên

Presigned PUT chỉ là quyền gửi bytes vào OSS. Ứng dụng vẫn cần **quy trình nghiệp vụ** để biết người nào gửi file, file đã hợp lệ hay chưa và có được công bố hay không.

### 11.1. Định nghĩa trạng thái ticket

~~~mermaid
stateDiagram-v2
    [*] --> Authorized: User được cấp PUT URL
    Authorized --> Uploaded: Client báo PUT thành công
    Authorized --> Expired: Hết TTL mà chưa nhận file
    Uploaded --> Validating: Backend HEAD/scan/checksum
    Validating --> Published: File hợp lệ + commit
    Validating --> Rejected: MIME, kích cỡ hoặc nội dung sai
    Rejected --> [*]: Cleanup/quarantine
    Published --> [*]: Cấp GET khi có quyền
    Expired --> [*]: Cleanup theo retention
~~~

**State machine ở backend không tự ràng buộc OSS.** Ví dụ khi ticket đã Published, URL PUT cũ vẫn có thể ghi object key gốc trước khi hết hạn. Do đó, **không nên công bố trực tiếp key tạm đã được ký PUT** nếu người dùng có thể còn quyền ghi. Phương án thường an toàn hơn là dùng key tạm có TTL ngắn, validate nội dung, sau đó copy tới key xuất bản chỉ backend có quyền PUT; hoặc dùng version ID được chốt và kiểm soát quyền phù hợp.

### 11.2. Giao kèo nội bộ tham khảo

~~~json
{
  "ticketId": "upl-7a13",
  "tenantId": "tenant-example",
  "ownerUserId": "user-42",
  "bucket": "shop-private-docs",
  "temporaryKey": "quarantine/tenant-example/upl-7a13/input.png",
  "finalKey": "published/tenant-example/objects/7a13.png",
  "declaredMime": "image/png",
  "maxAcceptedSizeBytes": 5242880,
  "allowedChecksum": null,
  "expiresAt": "2026-11-29T10:05:00Z",
  "status": "AUTHORIZED",
  "attemptCount": 0
}
~~~

Dữ liệu này phải nằm trong **database hoặc metadata store chỉ backend điều khiển**. Không đưa cả tenantId, bucket hoặc key nội bộ ra frontend nếu không cần; response client tối thiểu có **ticket ID, method, URL, expiresAt, signed headers**.

### 11.3. Phần backend phải làm trước khi ký

1. Xác thực user/token/session và tenant; không để guest ký link tùy ý.
2. Kiểm tra quyền upload theo resource, quota, loại nội dung được phép.
3. Tạo **object key opaque/ngẫu nhiên**, không ghép trực tiếp tên file do người dùng nhập để tránh path confusion và lộ PII.
4. Đặt bucket/prefix từ cấu hình backend, không nhận bucket hoặc object key nguyên trạng từ request.
5. Kiểm tra TTL theo chính sách app và thời gian sống credential.
6. Lưu ticket có **deadline, expected MIME, size policy, owner, nonce** và trạng thái.
7. Phát PUT URL với HTTP method, key, Content-Type và headers tương ứng.
8. Ghi audit **đã phát quyền cho ai, lúc nào, đối với ticket nào**, không ghi full URL.

### 11.4. Phần backend phải làm sau upload

1. Client báo **ticketId**, backend lấy ticket theo chủ sở hữu; không tin client khai “upload xong”.
2. Đọc metadata thực bằng **HeadObject/GetObject** (theo quyền phù hợp), kiểm tra bucket/key đã lưu ở backend, size, Content-Type, ETag và version nếu cần.
3. Kiểm tra file magic bytes, decode, scan malware và kiểm tra định dạng/ảnh hưởng đến ứng dụng. Không dùng Content-Type tự khai báo như bằng chứng duy nhất.
4. Thực hiện quy tắc **không công bố** nếu file vượt giới hạn, nguy hiểm hoặc không đúng loại.
5. Nếu hợp lệ, copy hoặc chốt version sang vùng published theo cách không để PUT URL cũ ghi đè kết quả được công bố.
6. Commit metadata trạng thái **VALIDATED/PUBLISHED** có điều kiện để callback retry không tạo record trùng.
7. Lên lịch xóa temporary objects, failed uploads và multipart uploads không hoàn tất theo retention.
8. Chỉ sau đó phát **GET presigned URL** khi người dùng yêu cầu và được phép.

**Không dùng ETag làm checksum MD5 một cách máy móc**. ETag của OSS có thể không tương đương MD5 của toàn bộ file trong các trường hợp multipart/encryption; dùng checksum phù hợp như CRC64, Content-MD5 hoặc checksum ứng dụng theo đặc tính upload và cách SDK hỗ trợ.

## 12. Chọn presigned PUT, POST Policy, STS hay backend proxy

| Tiêu chí | Presigned PUT | POST Policy + signature | STS credentials + OSS SDK | Backend nhận file rồi chuyển |
|---|---|---|---|---|
| Phù hợp | Một file, upload đơn giản | HTML form upload kèm ràng buộc | Nhiều file, multipart/resumable, client SDK | Cần kiểm tra streaming/kiểm soát rất chặt hoặc client không thể gọi OSS |
| Client cần AccessKey Secret? | Không | Không | Không có Secret dài hạn, nhưng có STS credentials tạm | Không |
| Phương thức chính | HTTP PUT | multipart/form-data POST | Nhiều API do role cho phép | Upload tới backend |
| Hạn chế kích cỡ trước khi upload | Không nên dựa vào PUT đơn giản | **POST Policy hỗ trợ content-length-range** | Phải thiết kế policy/validation phù hợp | Backend có thể giới hạn request body |
| Hỗ trợ resumable | Không thuận lợi khi chỉ ký một PUT | Không | **Có SDK uploader/multipart** | Tùy backend thiết kế |
| Mức độ phức tạp | Thấp | Trung bình | Cao hơn vì cấp credential tạm | Backend phải chịu data plane |
| Rủi ro | URL lộ/reuse/overwrite | Policy sai điều kiện, link bị lạm dụng | Credential STS bị dùng vượt phạm vi nếu policy rộng | Tốn băng thông/CPU backend, lớn khó scale |
| Nên chọn khi | Avatar/ảnh hoặc PDF đơn lẻ | Form upload muốn điều kiện kích cỡ/key/prefix | Video, nhiều part, ứng dụng mobile đa thao tác | Yêu cầu kiểm tra nội dung đồng bộ trước khi ghi OSS |

**Ví dụ POST Policy:** backend tạo policy có điều kiện object key/prefix, **content-length-range**, các trường form bắt buộc và expiry; client upload theo form. Đây không phải **presigned PUT URL** và phương pháp ký/form khác. POST Policy phù hợp khi cần từ chối upload quá kích cỡ từ đầu theo điều kiện policy, thay vì nhận file vào quarantine rồi mới xóa.

**Ví dụ STS:** client nhận temporary AccessKey ID/Secret/Token có scope được giới hạn; dùng OSS SDK thực hiện multipart hoặc resumable upload. Phải bảo vệ STS token, ràng buộc prefix/operation, TTL và cơ chế thay/refresh credential. Không cấp role quyền toàn bucket hoặc cho phép DeleteObject tùy tiện.

**Chọn backend proxy khi cần:** không phải mọi hệ thống đều nên dùng direct upload. Có trường hợp đối tác chỉ có kết nối với API gateway, yêu cầu DLP/inspection đồng bộ hoặc giới hạn pháp lý khiến backend phải nhận dữ liệu. Khi đó cần thiết kế streaming, max body, virus scan, rate limiting và capacity đúng; không để file lớn nằm toàn bộ trong heap JVM.

## 13. Bảo mật presigned URL và quản trị rủi ro

### 13.1. Các nguồn rò rỉ thường gặp

Một presigned URL có query chứa chữ ký và, với STS, token bảo mật. Dù không chứa AccessKey Secret, URL vẫn **trao quyền thực tế**.

| Nguồn rò rỉ | Nguy cơ | Kiểm soát |
|---|---|---|
| Application access logs | Full query được lưu nhiều tuần | Redact x-oss-signature, x-oss-security-token, credential/query |
| Chat/email/ticket | Link bị forward ngoài ý muốn | TTL ngắn, link chỉ gửi người có quyền qua HTTPS |
| Trình duyệt history, referrer | URL có thể xuất hiện ngoài dự kiến | Referrer-Policy: no-referrer, kiểm soát link/navigation |
| Analytics/APM | Trace tự thu full URL | URL query scrubbing, field allowlist |
| Reverse proxy/CDN | Cache hoặc log URL có signature | Không thay đường ký tùy tiện; kiểm tra cache key và auth |
| Network không mã hóa | URL/query bị xem trộm | Dùng HTTPS trên mọi chặng |
| URL PUT còn hạn sau publish | Ghi đè object đã được kiểm tra | Key tạm + publish riêng + TTL ngắn |
| Quyền signer quá rộng | Lỗi app cho phép ký key nhạy cảm | RAM least privilege, validate key server-side |

**Không log full presigned URL** kể cả tại môi trường staging nếu dùng bucket chứa dữ liệu thật. Khi cần debug, chỉ log **ticketId, method, object key định danh nội bộ, TTL, error code, x-oss-request-id**; bảo vệ logs vì object key cũng có thể là metadata nhạy cảm.

### 13.2. Hết hạn có nghĩa là thu hồi tuyệt đối?

Không. **Khi URL hết hạn OSS từ chối request khởi tạo sau khoảng hợp lệ**; điều đó không thể thu hồi các bản đã tải về, cache hoặc dữ liệu khách đã lưu trước đó. Một luồng tải đang diễn ra cũng cần xem điều kiện xác thực ở thời điểm OSS nhận request thay vì suy đoán “file tự mất” đúng giây hết hạn.

Các cách phản ứng nếu URL bị phát hành nhầm:

1. Nếu URL còn hạn, đánh giá thay đổi **quyền signer, credential hoặc bucket policy** có thể vô hiệu hóa request, nhưng sẽ ảnh hưởng URL khác dùng cùng role/credential.
2. Với link tải dữ liệu cần khóa ngay, cân nhắc **đổi object key/version, xóa quyền đọc hoặc di chuyển dữ liệu** theo chính sách; nhớ kiểm tra cache/CDN và bản sao.
3. Với PUT, ngăn publish từ vùng tạm và **không để writable key trùng key đã công bố**.
4. Ghi incident, đánh giá những request OSS đã xảy ra và gửi thông tin cho nhóm bảo mật theo quy trình.

### 13.3. Signed URL không thay thế quyền nghiệp vụ

Khách hàng A không được phát GET URL cho hóa đơn khách hàng B chỉ vì backend có **oss:GetObject** toàn bucket. RAM bảo vệ nền tảng; **ứng dụng phải kiểm tra owner/tenant/resource permission** trước khi dùng quyền nền tảng để ký thay người dùng.

Không đặt URL có chữ ký trong HTML public, tệp JavaScript cấu hình, QR code không có kiểm soát hoặc API response cache public. Khi GET URL đi qua một tầng CDN, cần thẩm định kỹ việc cache, origin fetch và signature; không giả định CDN tự xác thực user.

## 14. Versioning, tải nhiều lần và URL qua CDN

### 14.1. Object versioning và khả năng tái sử dụng

Bucket bật **versioning** có thể lưu nhiều phiên bản sau những PUT đến cùng key. Điều này giúp giảm rủi ro mất vĩnh viễn dữ liệu khi ghi đè, nhưng không làm URL PUT trở thành one-time.

Với GET:

- URL GET ký cho **key hiện tại** có thể đọc nội dung khác nếu object bị ghi đè trước khi URL hết hạn, tùy trạng thái/versioning.
- Nếu cần phát đúng một bản cố định của tài liệu, ký request tham chiếu **versionId** có hỗ trợ và lưu version ID trong metadata đã được xác minh.
- VersionId là thông tin cần được đưa vào request **trước khi ký**; không cho client tự thêm sau đó.
- Không dựa vào GET URL như bằng chứng nội dung luôn bất biến nếu backend vẫn cho ghi đè cùng key.

### 14.2. OSS endpoint khác CDN accelerated domain

Với **OSS presigned URL**, hostname, canonical query và một số headers được ký; thay endpoint OSS sang hostname CDN không tự bảo đảm chữ ký còn đúng. Ví dụ, URL ký cho **bucket.oss-region.aliyuncs.com** rồi sửa thành **cdn.example.com** có thể thất bại do **Host** khác và mô hình auth origin.

Khi phân phối nội dung private qua CDN:

- Dùng mô hình **private OSS origin fetch + CDN URL authentication** do sản phẩm hỗ trợ, tách quyền CDN truy xuất OSS với quyền khách truy cập CDN.
- Nếu cố dùng OSS signed URL qua CDN, phải xác minh cụ thể hành vi Host/query signing, cache key và quy tắc origin; không coi hai loại chữ ký là tương đương.
- Không cache public các URL GET cá nhân hóa hoặc response chỉ nên cấp cho một user. Presigned URL bản chất là bearer token.
- Quyền upload PUT trực tiếp thường hướng đến OSS endpoint, không tự đi qua CDN static cache.

### 14.3. Tại sao không dùng URL public của OSS để “né hết hạn”?

Nếu tải hóa đơn từ bucket public-read, mọi ai biết URL có thể tiếp tục tải sau thời điểm backend muốn thu hồi. Do đó cần phân loại **public asset** (ảnh marketing, CSS, JS) và **private document** (hóa đơn, hồ sơ) thành bucket/prefix/policy phù hợp. Với private document, không bật public-read chỉ vì gặp lỗi 403 trong lúc kiểm thử URL ký.

## 15. Giám sát, chi phí và audit

### 15.1. Các chỉ số nên theo dõi

| Tín hiệu | Ý nghĩa | Nguồn |
|---|---|---|
| Số lần cấp PUT/GET URL | Nhu cầu và tốc độ tạo quyền | Backend application metrics |
| URL issuance denied | User bị từ chối do ACL/quota | Backend security audit |
| PUT success/failure | Tỷ lệ upload trực tiếp thành công | Client telemetry + OSS logs/metrics |
| GET success/failure | Tỷ lệ tải đúng object | Client + OSS server access logs nếu bật |
| 403 SignatureDoesNotMatch | Sai headers, URL bị sửa, region/Host | OSS error body và x-oss-request-id |
| 403 AccessDenied | IAM/bucket policy/source IP | OSS logs, RAM policy |
| Ticket expired vs uploaded | UX hoặc đường truyền chậm | Ticket database |
| Quarantine/scan rejected | File không hợp lệ hoặc độc hại | Validation service |
| Orphan temporary objects | PUT dở dang hoặc không complete | OSS inventory/lifecycle/metadata reconciliation |
| OSS requests/bytes/storage | Đối soát phí | OSS monitoring và billing |
| API latency cấp URL | Hiệu năng auth/backend | APM/SLS/CloudMonitor |

### 15.2. Phát link không đồng nghĩa OSS đọc/ghi thành công

Quá trình SDK **generatePresignedUrl/client.presign** thường là tính toán chữ ký **cục bộ**. Khi thấy service trả HTTP 200 cho việc cấp URL, điều đó chỉ chứng minh backend đã tạo response theo logic của nó; không chứng minh principal có quyền GetObject/PutObject tại OSS hoặc object tồn tại.

Để đo thực, cần xem **client gửi request**, OSS response, trạng thái object và logs. Sử dụng **x-oss-request-id** khi mở sự cố với dịch vụ OSS; nếu browser cần đọc header này phải cấu hình CORS ExposeHeaders.

### 15.3. Chi phí phát sinh ở đâu?

Một presigned URL **không tự tạo phí tính theo mỗi chữ ký cục bộ** trong mô hình thông thường, nhưng khi client dùng URL, OSS có thể tính phí:

- **Request operations**: PUT, GET, HEAD, multipart theo loại request và storage class.
- **Storage capacity**: object, version cũ, bản tạm, lifecycle retention và các bản sao nếu có.
- **Data transfer**: outbound Internet, liên region hoặc các loại traffic theo bảng giá.
- **Data processing/security**: xử lý ảnh, scan malware, logging, event triggers, Function Compute theo cấu hình.
- **KMS** và giải mã (nếu dùng), cùng chi phí audit/log lưu trữ.

Không giả định upload trực tiếp miễn phí; việc không đi qua ECS giảm tải backend nhưng không loại phí OSS/traffic. TTL dài và URL PUT lặp có thể gây upload rác, ghi nhiều version và tăng hóa đơn. Dùng **quota người dùng, rate limit ở API phát URL, bucket lifecycle, ngân sách và cảnh báo traffic**.

### 15.4. Tách biệt audit tại hai nơi

Backend log: **ai được cấp quyền, cho ticket/object nào, quyết định auth và TTL**.

OSS log: **request nào thực sự truy cập object, thời điểm, IP nguồn, HTTP status, request ID và bytes** (phụ thuộc loại logging bật). Dùng object key opaque và ticket mapping để liên kết hai nguồn theo điều kiện riêng tư. Không chỉ dùng user-agent hoặc IP như định danh user đáng tin cậy.
## 16. Bảng xử lý sự cố presigned URL

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra theo thứ tự |
|---|---|---|
| **403 SignatureDoesNotMatch** khi PUT | Content-Type hoặc x-oss-* header khác giá trị đã ký | So method, signed headers, giá trị header thực, URL gốc |
| **403 SignatureDoesNotMatch** ngay cả GET | URL bị encode lại, thay Host/path/query, region khác | Tạo link V4 mới, dùng endpoint đúng và không sửa query |
| **403 AccessDenied** | Signer không có GetObject/PutObject, bucket policy, IP source policy | RAM policy, bucket policy và IP thực của client |
| **403 SecurityTokenExpired** hoặc lỗi token | STS hết hạn dù URL x-oss-expires còn | Kiểm tra session expiration; cấp credential/link mới |
| **403 / 400 liên quan URL expiry** | x-oss-expires hết hạn hoặc giá trị ngoài giới hạn | So x-oss-date UTC, expires, đồng hồ server |
| **Request quá sớm** | Đồng hồ backend ký chạy trước thực tế | Đồng bộ NTP, kiểm tra thời gian V4 |
| **404 NoSuchKey** khi GET | Key không tồn tại, khác chữ hoa/thường hoặc chưa publish | HEAD theo key lưu ở DB, kiểm tra version |
| **405 MethodNotAllowed** | Client gọi method khác hoặc endpoint không phù hợp | So GET/PUT/HEAD, endpoint bucket/region |
| **Browser báo CORS** còn curl PUT thành công | Bucket thiếu CORS hoặc header/method preflight không được phép | DevTools OPTIONS, AllowedOrigins/Methods/Headers |
| **Upload 200 nhưng tải về 403** | Signer PUT không có GetObject; chưa cấp GET URL | Phân quyền riêng GET, kiểm tra trạng thái published |
| **Upload thành công nhưng dữ liệu bị thay** | Dùng lại PUT URL trong TTL hoặc object key trùng | Random key, quarantine, publish key riêng, versioning |
| **403 khi gửi Authorization** | Client gửi header app JWT hoặc ký header mâu thuẫn | Không gửi Authorization app đến OSS, dùng đúng signed headers |
| **URL dùng trên backend nhưng lỗi ở client** | Endpoint internal, source IP policy hoặc CORS | Ký URL public endpoint cho client ngoài VPC; kiểm tra mạng |
| **File bị tải sai MIME/tên file** | Content-Type/Content-Disposition không đúng hoặc thiếu ký parameter | Metadata object và response overrides đã ký |
| **Link download bị cache công khai** | CDN/proxy/cache config sai | Tách private access, không cache shared, kiểm tra CDN |
| **Đã revoke user nhưng link vẫn dùng được** | URL là bearer capability, TTL chưa hết và điều kiện OSS vẫn cho phép | Đánh giá incident, quyền signer, key/version, giảm TTL |
| **Chi phí request/bytes tăng đột ngột** | Chia sẻ GET URL rộng, PUT lặp, retry vô hạn, orphan versions | OSS logs/billing, app rate limit, lifecycle, audit |

### 16.1. Các bước kiểm tra một lỗi 403

1. Lấy **x-oss-request-id** và **error code** từ response, che toàn bộ token/signature trước khi ghi ticket.
2. Xác nhận URL còn hạn và signer role/credential không bị hết hạn.
3. So **HTTP method** với method đã ký: PUT/GET là hai quyền khác nhau.
4. So **bucket, region, endpoint, key, path encoding**, query và Host.
5. Nếu có signed headers, so **từng giá trị** (nhất là Content-Type/Content-MD5/x-oss-*).
6. Kiểm tra RAM permission, bucket policy, điều kiện IP/network và tính tồn tại của object.
7. Nếu chỉ trình duyệt lỗi, xem **preflight OPTIONS/CORS** và khác biệt browser so với curl.
8. Sửa lỗi ở nguồn ký hoặc cấu hình quyền, **phát URL mới**; không chỉnh query signature của URL cũ.

**Chú ý về mã HTTP:** OSS có nhiều error code cụ thể; không thể quy mọi lỗi hết hạn thành cùng một mã trạng thái. Dùng **ErrorCode + RequestId + thông tin HTTP** để điều tra chính xác.

### 16.2. Kiểm thử đầu vào độc hại và lỗi nghiệp vụ

- Đổi Content-Type từ **image/png** sang **text/plain** sau khi ký → PUT phải bị từ chối nếu Content-Type là phần request được ký.
- Đổi object key trong URL bằng cách sửa path → signature không còn khớp.
- Thử PUT hai lần vào **cùng URL chưa hết hạn** trong sandbox → có thể ghi đè, xác nhận lý do cần key tạm/quarantine.
- Upload file lớn hơn quota app qua URL PUT → chứng minh **validation sau upload** có thể từ chối publish nhưng không tự ngăn phí upload; nếu muốn điều kiện trước khi nhận file, thử **POST Policy**.
- Gửi cùng **ticket complete** hai lần → backend phải idempotent, không tạo hai record hoặc gửi hai sự kiện thanh toán.
- Dùng URL sau khi TTL kết thúc → OSS từ chối request mới; ứng dụng yêu cầu link mới sau khi xác thực lại.

Không thực hiện các ca âm tính trên bucket chứa dữ liệu khách hàng thật. Luôn dùng key thử nghiệm riêng và TTL ngắn, cleanup object sau lab.

## 17. Bài thực hành: cấp quyền GET/PUT OSS trong 5 phút

### 17.1. Chuẩn bị sandbox

Điều kiện: một tài khoản Alibaba Cloud được cấp quyền thử nghiệm, **bucket private** ở region được hỗ trợ, máy sinh URL có SDK V4, danh tính RAM chỉ có quyền trong prefix lab, ngân sách và quy trình dọn dữ liệu.

Dữ liệu mẫu:

| Thành phần | Giá trị lab (minh họa) |
|---|---|
| Region | ap-southeast-1 |
| Bucket | shop-private-docs (phải thay bucket được cấp thực tế) |
| Prefix PUT | lab/uploads/user-42/ |
| Key PUT | lab/uploads/user-42/uuid-demo.png |
| Key GET | lab/published/example.pdf |
| PUT TTL | 300 giây |
| GET TTL | 120 giây |
| MIME dự kiến | image/png |
| Domain frontend | https://app.example.com (nếu thực hành browser) |

**Không cần tạo bucket mới nếu môi trường không cho phép hoặc có chi phí.** Có thể thực hiện phần thiết kế và phân tích request trên giấy, dùng những URL giả đã rút gọn, không dùng credential thật trong bài nộp.

### Phần A — Thử tải xuống (GET)

1. Tạo **example.pdf** trong prefix lab bằng principal có quyền ghi. Đặt ACL/bucket private.
2. Xác minh GET object URL **không có chữ ký** bị từ chối khi dùng client không có credential.
3. Backend xác thực một user được cấp quyền và ký **GET** cho đúng object, TTL 120 giây.
4. Dùng curl hoặc trình duyệt tải và kiểm tra file đúng nội dung/checksum dự kiến.
5. Thử dùng URL **lần thứ hai trước khi hết hạn** và ghi nhận kết quả.
6. Sau TTL, thử request mới và ghi **OSS error code**; xác thực lại và phát URL mới.
7. Thử đổi path trong URL (trong sandbox) để thấy chữ ký không còn hợp lệ.

**Bằng chứng:** thời điểm phát link, method, object key (có thể che bớt), TTL, status, request ID và hash file. Không lưu URL thật chưa hết hạn vào báo cáo công khai.

### Phần B — Thử tải lên (PUT)

1. Backend xác thực user và tạo **ticket** cùng object key ngẫu nhiên thuộc prefix lab/quarantine.
2. Ký **PUT** với **Content-Type: image/png** và TTL 300 giây.
3. Gửi file PNG mẫu qua curl bằng đúng signed header; kiểm tra HTTP status và ETag.
4. Backend kiểm tra object tồn tại, kích cỡ đúng, MIME và magic bytes; đánh dấu **VALIDATED**.
5. Từ ticket, publish sang key khác; chỉ khi có quyền mới cấp GET URL.
6. Trước khi PUT URL hết hạn, thử PUT lại cùng key tạm với file khác trong sandbox để chứng minh **reuse/overwrite**; không làm với key đã published.
7. Test sai Content-Type hoặc sửa query để xác minh **SignatureDoesNotMatch**.
8. Sau khi ticket hết hạn, không cho client tạo thêm object mới với URL cũ.

**Bằng chứng:** ticket ID, object key ngẫu nhiên, method, signed headers, status sau validation, checksum và cách xử lý tái sử dụng URL.

### Phần C — Thử CORS trong trình duyệt

1. Thêm CORS cho origin test **https://app.example.com** và phương thức PUT, GET, HEAD.
2. Từ DevTools Network, xem **OPTIONS** và request **PUT**; phân biệt URL backend với URL OSS.
3. Bỏ AllowedOrigins phù hợp (chỉ trong sandbox) và thử lại để thấy browser bị chặn.
4. Thử cùng presigned PUT bằng curl: có thể vẫn được OSS chấp nhận vì curl không thi hành browser CORS.
5. Khôi phục CORS rule và kiểm tra signed headers không bị client tự sửa.

### Phần D — Chi phí và dọn dẹp

1. Ghi số lượt PUT/GET/HEAD, số byte tải xuống và tổng dung lượng object (kể cả version tạm).
2. Ước lượng request charge, storage và outbound traffic theo **bảng giá OSS của region thực**.
3. Ngừng phát link, đợi hoặc vô hiệu hóa các quyền còn hạn theo kế hoạch thử nghiệm.
4. Xóa object lab/quarantine/versions không cần giữ; dọn multipart upload dang dở nếu có.
5. Gỡ CORS rule lab nếu không còn dùng và thu hồi temporary role/policy chỉ dành cho thử nghiệm.
6. Xác minh không xóa nhầm bucket dùng chung hoặc policy của ứng dụng khác.

**Tiêu chí đạt:** giải thích được tại sao GET/PUT hoạt động với bucket private; chứng minh TTL, method và signed headers; phân biệt CORS với AccessDenied; thấy rõ PUT URL có thể reuse; mô tả được cách backend bảo vệ quyền, validate và cleanup.

## 18. Tình huống vận hành thực tế và cách lựa chọn

### 18.1. Ảnh đại diện người dùng

- Client gửi metadata để backend cấp PUT URL.
- Key vào prefix quarantine theo **user ID nội bộ + UUID**, không dùng tên file gốc.
- TTL 3–5 phút, MIME dự kiến, giới hạn dung lượng ở app và validate lại bằng OSS HEAD/scan.
- Publish ảnh đã được xác minh sang key không còn có PUT URL mà client giữ.
- Ảnh có thể công khai qua URL/CDN riêng sau khi được duyệt; không dùng raw quarantined object.

### 18.2. Hóa đơn và tài liệu cá nhân

- Bucket private, tài liệu có opaque object key.
- Backend xác minh **tenant, chủ sở hữu, trạng thái hóa đơn và quyền tải** trước khi ký GET.
- TTL ngắn (ví dụ 120 giây); audit issuance và access logs tại OSS.
- Không đưa raw presigned URL vào email hàng loạt hoặc logs; nếu link cần sống lâu hơn, gửi **đường dẫn ứng dụng** yêu cầu xác thực lại rồi mới cấp presigned URL.
- Khi user mất quyền, ứng dụng ngừng cấp link mới. Với link còn hạn, phải hiểu rủi ro bearer URL và quy trình phản ứng khẩn cấp.

### 18.3. Video lớn cần upload tiếp tục sau mất mạng

- Một PUT URL cho toàn bộ video không thuận tiện nếu tệp lớn và mạng chập chờn.
- Cân nhắc **STS + OSS SDK multipart/resumable uploader**, role chỉ cho prefix upload của user.
- Nếu cần presigned per-part, backend phải quản lý upload ID, part numbers, ETags, quyền Complete/Abort và cleanup.
- Sử dụng lifecycle rule để dọn multipart dở dang, checkpoint upload ở client và xác minh file sau khi Complete.

### 18.4. Đối tác thứ ba tải báo cáo tự động

- Đối tác chỉ được GET đúng file/report trong khung thời gian, không nhận root AccessKey.
- Nếu tích hợp là automation ổn định, cân nhắc cơ chế identity federation/STS phù hợp hơn việc trao một URL dài nhiều ngày.
- Khi chỉ là chia sẻ tệp ngắn hạn, GET presigned V4 qua HTTPS đủ đơn giản; gửi qua kênh an toàn, không gắn URL vào log/email có nhiều người nhận.
- Giám sát IP/request volume bất thường; không giả định presigned URL nhận diện được đối tác đang dùng.

## 19. Câu hỏi tự đánh giá

1. Presigned URL giúp backend tránh vận chuyển byte file theo cơ chế nào?
2. HTTP method, object key, signed headers và TTL có tác động gì tới chữ ký V4?
3. Vì sao presigned PUT không thể mặc định coi là “chỉ dùng một lần”?
4. Hạn hiệu lực V4 tối đa khi ký bằng AccessKey là bao nhiêu? Khi ký bằng STS là bao nhiêu?
5. Vì sao STS hết hạn có thể khiến URL chết trước x-oss-expires?
6. Tại sao SDK có thể ký thành công dù OSS sau đó trả AccessDenied?
7. Trường hợp người dùng tải hóa đơn, backend phải tra document ID và quyền ra sao?
8. Bucket private có thể tải file qua presigned GET không? Tại sao?
9. CORS có phải là cơ chế ngăn curl upload từ bên thứ ba không?
10. Vì sao Content-Type đã ký không đủ để chứng minh file thực sự là PNG?
11. Tại sao ghi đè key tạm sau khi validate là nguy hiểm? Cách tách publish key giải quyết gì?
12. Khi browser lỗi nhưng curl thành công, bước đầu nên kiểm tra gì?
13. Sự khác nhau giữa lỗi SignatureDoesNotMatch và AccessDenied?
14. Khi nào nên chọn POST Policy thay cho presigned PUT?
15. Khi nào nên dùng STS + OSS SDK multipart/resumable upload?
16. Có thể sửa hostname OSS signed URL thành hostname CDN mà không ký lại không?
17. Phát URL 200 từ backend có chứng minh OSS PUT/GET thành công không?
18. Đã xóa tài khoản user trong app, GET URL cũ có tự hết hiệu lực ngay không?
19. Những khoản phí nào có thể phát sinh khi người dùng dùng presigned URL?
20. Cần lưu dữ liệu audit nào mà không làm rò rỉ URL?

**Gợi ý đáp án:** (1) backend chỉ ký, client truyền trực tiếp tới OSS; (2) định danh request đã ký, sửa sẽ bị từ chối; (3) URL bearer có thể dùng nhiều lần và PUT có thể ghi đè; (4) 7 ngày AccessKey, 12 giờ STS và còn phụ thuộc STS expiration; (5) credentials tạm đã hết hạn; (6) ký thực hiện cục bộ, OSS kiểm tra quyền tại request; (7) kiểm tra owner/tenant và tra object key server-side; (8) có, vì URL cung cấp signature của principal có quyền; (9) không, CORS chỉ do browser thực thi; (10) đó là header do client khai báo, cần scan/decode; (11) phải publish sang key/version không còn writable bằng URL cũ; (12) preflight/AllowedOrigin/Headers; (13) chữ ký sai so với bị policy cấm; (14) cần điều kiện form/kích cỡ trước upload; (15) tệp lớn, mạng không ổn định, cần resume; (16) không mặc định, Host có thể nằm trong chữ ký; (17) không; (18) không tự động; (19) request/storage/traffic/log/processing; (20) user, ticket, method, key kiểm soát, thời gian, status, request ID nhưng không full signed query.

## 20. Tài liệu chính thức Alibaba Cloud

Các tài liệu sau được dùng làm cơ sở để đối chiếu thuật toán, SDK, quyền, TTL và phương án upload. Khi triển khai thực tế, chọn tài liệu đúng phiên bản SDK và bucket/region; OSS có thể cập nhật điều kiện, giới hạn và lỗi API.

- [V4 signatures in presigned URLs (recommended)](https://www.alibabacloud.com/help/en/oss/developer-reference/add-signatures-to-urls) — cấu trúc x-oss-*, giới hạn TTL 7 ngày/12 giờ và signed headers.
- [Upload using presigned URLs](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — cách cấp PUT URL, điều kiện ký và lặp PUT.
- [Download/preview using presigned URLs](https://www.alibabacloud.com/help/en/oss/user-guide/how-to-obtain-the-url-of-a-single-object-or-the-urls-of-multiple-objects) — chia sẻ GET/preview object trong thời gian có hạn.
- [Java SDK V1: upload by presigned URL with V4 signing](https://www.alibabacloud.com/help/en/oss/developer-reference/upload-an-object-using-a-signed-url-generated-with-oss-sdk-for-java) — mẫu ClientBuilderConfiguration và SignVersion.V4.
- [Python SDK V2: presigned PUT](https://www.alibabacloud.com/help/en/oss/developer-reference/upload-an-object-using-a-signed-url-generated-with-oss-sdk-for-python-v2) — PresignResult với method, url, expiration và signed headers.
- [Python SDK V2: presigned GET](https://www.alibabacloud.com/help/en/oss/developer-reference/download-an-object-using-a-signed-url-generated-with-oss-sdk-for-python-v2) — request GetObject và expires.
- [Direct client uploads: STS, POST Policy and presigned URL](https://www.alibabacloud.com/help/en/oss/user-guide/uploading-objects-to-oss-directly-from-clients/) — so sánh các phương pháp upload.
- [Server-side signing for PostObject](https://www.alibabacloud.com/help/en/oss/user-guide/obtain-signature-information-from-the-server-and-upload-data-to-oss) — ký POST Policy với điều kiện upload.
- [Configure CORS for OSS](https://www.alibabacloud.com/help/en/oss/user-guide/configure-cross-origin-resource-sharing) — AllowedOrigins, methods, headers và preflight.
- [Migrate V1 signatures to V4](https://www.alibabacloud.com/help/en/oss/developer-reference/guidelines-for-upgrading-v1-signatures-to-v4-signatures) — vòng đời V1, lý do nên chọn V4.
- [V4 signed URL expiry errors](https://www.alibabacloud.com/help/en/oss/user-guide/0002-00000236) — thời hạn ngoài khoảng cho phép và chẩn đoán request.
- [OSS Python SDK V1 → V2 migration](https://www.alibabacloud.com/help/en/oss/developer-reference/python-sdk-v1-to-v2-migration-guide) — đổi sign_url thành presign và chuẩn hóa cấu hình client.

**Kết luận:** presigned URL là cách ủy quyền thao tác **GET/PUT trên object cụ thể trong thời gian có hạn** mà không cần đưa AccessKey dài hạn cho client. Hệ thống an toàn không dừng ở việc sinh URL: backend phải **xác thực người dùng, kiểm tra quyền, giới hạn TTL, quản lý ticket và key, xác minh file, chống dùng lại URL để ghi đè nội dung đã công bố, audit request và thu hồi dữ liệu tạm**.
