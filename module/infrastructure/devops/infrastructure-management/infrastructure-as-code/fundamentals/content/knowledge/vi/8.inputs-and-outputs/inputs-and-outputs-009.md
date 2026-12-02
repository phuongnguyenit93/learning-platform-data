# Phân biệt đánh dấu nhạy cảm với mã hóa hoặc bảo vệ bí mật

Trong Infrastructure as Code (IaC), cấu hình thường chứa những giá trị không nên xuất hiện công khai: mật khẩu cơ sở dữ liệu, token, private key, chuỗi kết nối hoặc thông tin nhận diện nội bộ. Nhiều công cụ cho phép đánh dấu một biến hay đầu ra là nhạy cảm (sensitive) để hạn chế hiển thị giá trị trong giao diện và log thông thường. Tuy nhiên, thao tác đánh dấu này không tự mã hóa dữ liệu, không giới hạn mọi quyền đọc và cũng không quản lý vòng đời của bí mật.

Đây là một khác biệt quan trọng khi tổ chức đầu vào và đầu ra của IaC. Một giá trị được ẩn trên màn hình vẫn có thể được lưu trong state, tệp plan, log của công cụ hoặc hệ thống CI. Muốn bảo vệ bí mật, nhóm cần kết hợp phân loại dữ liệu, kiểm soát truy cập, mã hóa, nơi lưu trữ phù hợp và quy trình cấp phát, luân chuyển, thu hồi.

Trong module DEVOPS_IAC_FUNDAMENTALS, hiểu rõ ranh giới này giúp quản lý đầu vào và đầu ra an toàn, bảo vệ state và plan, đồng thời thiết kế pipeline CI/CD có thể truy vết mà không làm lộ thông tin xác thực.

## 1. Đánh dấu sensitive có ý nghĩa gì?

Đánh dấu sensitive là khai báo cho công cụ biết một giá trị cần được xử lý như dữ liệu nhạy cảm khi hiển thị. Ví dụ, Terraform cho phép đánh dấu input variable và output là sensitive = true.

~~~hcl
variable "database_password" {
  description = "Mật khẩu cho tài khoản ứng dụng"
  type        = string
  sensitive   = true
}

resource "example_database_user" "application" {
  username = "application"
  password = var.database_password
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
~~~

Khai báo trên giúp Terraform che giá trị trong một số đầu ra CLI thông thường và thể hiện rằng dữ liệu cần được bảo vệ khi hiển thị. Nó hỗ trợ giảm nguy cơ vô tình để lộ bí mật khi người vận hành đọc kết quả plan hoặc apply.

Tuy nhiên, sensitive chủ yếu là nhãn phân loại và quy tắc hiển thị. Nó không biến chuỗi mật khẩu thành ciphertext, không tạo khóa mã hóa, không giới hạn ai có thể đọc state và không tự ngăn chương trình khác truy xuất giá trị.

Vì vậy, cần tách hai câu hỏi:

- **Có nên hiển thị giá trị này không?** Đánh dấu sensitive giúp che giá trị trong những đầu ra được công cụ hỗ trợ.
- **Ai có thể lấy được giá trị và dữ liệu được bảo vệ thế nào khi lưu hoặc truyền?** Câu hỏi này cần mã hóa, phân quyền, quản lý bí mật và kiểm soát hệ thống lưu trữ.

## 2. Bốn cơ chế thường bị nhầm lẫn

| Cơ chế | Mục đích | Điều cơ chế đó không tự bảo đảm |
| --- | --- | --- |
| Đánh dấu sensitive hoặc masking | Hạn chế hiển thị giá trị trong CLI, giao diện hoặc log được hỗ trợ | Không mã hóa dữ liệu và không thay thế phân quyền |
| Mã hóa (encryption) | Bảo vệ tính bí mật khi dữ liệu được lưu hoặc truyền | Không ngăn người có quyền và có khóa hợp lệ đọc dữ liệu |
| Kiểm soát truy cập (access control) | Giới hạn danh tính nào được đọc, ghi hoặc sử dụng dữ liệu | Không bảo vệ dữ liệu nếu bị sao chép ra nơi không kiểm soát |
| Quản lý bí mật (secrets management) | Lưu trữ, cấp phát, luân chuyển, thu hồi và kiểm toán việc sử dụng secret | Không tự bảo đảm ứng dụng hoặc pipeline không ghi secret ra log |

Các cơ chế này bổ trợ cho nhau. Một bí mật được bảo vệ tốt thường cần được lưu trong hệ thống phù hợp, mã hóa khi lưu và truyền, chỉ cấp cho danh tính cần thiết, và được che khi hiển thị.

### 2.1. Masking không phải mã hóa

Masking thay giá trị thật bằng dấu sao hoặc chuỗi che trong phần hiển thị. Ví dụ, giao diện có thể hiển thị ******** thay cho mật khẩu. Giá trị gốc vẫn tồn tại ở nơi công cụ lưu hoặc sử dụng nó.

Người có quyền truy cập vào state, tệp plan hoặc nguồn dữ liệu ban đầu có thể vẫn lấy được giá trị thật. Do đó, việc nhìn thấy dấu sao trên màn hình không chứng minh dữ liệu đã được mã hóa.

### 2.2. Mã hóa không thay thế quyền truy cập

Mã hóa biến dữ liệu thành dạng không thể đọc trực tiếp nếu không có khóa phù hợp. Khi một hệ thống hoặc người dùng có quyền giải mã, dữ liệu lại trở về dạng rõ.

Nếu một pipeline có quyền đọc state và quyền sử dụng khóa giải mã, pipeline đó vẫn có thể truy xuất bí mật. Vì vậy, mã hóa cần đi cùng phân quyền, kiểm soát danh tính, quản lý khóa và ghi nhận hoạt động truy cập.

### 2.3. Hashing có mục đích khác

Hashing tạo ra giá trị băm một chiều, thường dùng để xác minh dữ liệu hoặc lưu mật khẩu theo cơ chế xác thực phù hợp. Hashing không giống encryption: dữ liệu băm không được giải mã để lấy lại giá trị ban đầu.

Một ứng dụng cần gửi mật khẩu hoặc token tới dịch vụ đích thường phải nhận được secret gốc, do đó cần một cơ chế lưu trữ và cấp phát bí mật phù hợp. Không thể thay mật khẩu kết nối bằng một giá trị hash rồi kỳ vọng dịch vụ đích xác thực như trước, trừ khi giao thức được thiết kế riêng cho cơ chế đó.

## 3. Giá trị sensitive vẫn có thể nằm trong state và plan

Đây là giới hạn quan trọng cần hiểu khi dùng Terraform. Đánh dấu một biến hoặc output là sensitive không có nghĩa Terraform loại bỏ giá trị khỏi dữ liệu quản lý.

### 3.1. State có thể chứa giá trị ở dạng đọc được

State lưu ánh xạ giữa cấu hình và tài nguyên thực tế, cùng các thuộc tính mà provider theo dõi. Nếu một thuộc tính nhạy cảm được truyền cho resource và provider lưu thuộc tính đó trong state, giá trị có thể xuất hiện trong state ở dạng rõ.

Điều này có nghĩa:

- File state cục bộ có thể chứa mật khẩu, token hoặc dữ liệu nhạy cảm.
- Backend từ xa có thể lưu state cùng các giá trị đó.
- Bản sao lưu state cũng có thể chứa các giá trị tương tự.
- Người có quyền đọc state có thể lấy được thông tin nhạy cảm, tùy thuộc vào dữ liệu mà provider lưu.

Đánh dấu sensitive = true giúp hạn chế hiển thị nhưng không loại bỏ rủi ro khi lưu trữ. Cần xem state như dữ liệu nhạy cảm ngay cả khi màn hình CLI không hiện giá trị.

### 3.2. Tệp plan cũng cần được bảo vệ

Plan được lưu để review hoặc chuyển từ bước kiểm tra sang bước apply có thể chứa dữ liệu cấu hình, bao gồm giá trị nhạy cảm. Một tệp plan không nên được xem là artifact thông thường có thể chia sẻ rộng rãi.

Nếu pipeline tạo plan file, cần:

- Giới hạn quyền đọc và tải xuống artifact.
- Đặt thời hạn lưu giữ phù hợp.
- Không đưa plan vào kho mã nguồn hoặc nơi chia sẻ công khai.
- Bảo vệ nơi lưu trữ bằng mã hóa và chính sách truy cập.
- Không in nội dung plan hoặc dữ liệu nhạy cảm vào log không được kiểm soát.

### 3.3. Đầu ra máy đọc được có thể tiết lộ giá trị

Một số lệnh xuất dữ liệu có cấu trúc hoặc API của công cụ có thể cung cấp giá trị thật cho chương trình tự động, dù CLI thông thường đã che giá trị. Ví dụ, các đầu ra JSON phục vụ xử lý máy có thể chứa nội dung nhạy cảm.

Do đó, không nên gửi trực tiếp kết quả terraform output -json, terraform show -json hoặc nội dung state tới log, dashboard hay hệ thống phân tích nếu chưa đánh giá cách chúng xử lý dữ liệu nhạy cảm. Nếu một bước tự động cần giá trị, hãy giới hạn quyền, phạm vi sử dụng và nơi lưu kết quả.

## 4. Mã hóa dữ liệu khi lưu và khi truyền

Mã hóa cần bao phủ cả nơi dữ liệu được lưu và đường truyền giữa các thành phần.

### 4.1. Mã hóa khi lưu trữ (encryption at rest)

Mã hóa khi lưu trữ bảo vệ dữ liệu trên ổ đĩa, object storage, cơ sở dữ liệu hoặc backend state. Với IaC, những nơi cần xem xét gồm:

- Backend lưu state từ xa.
- Bản sao lưu state và plan.
- Artifact CI/CD có chứa cấu hình hoặc kết quả triển khai.
- Tệp cấu hình tạm, cache và thư mục làm việc của runner.
- Kho lưu trữ log và dữ liệu kiểm toán.

Backend từ xa có thể hỗ trợ mã hóa phía máy chủ và tích hợp dịch vụ quản lý khóa như KMS. Cần xác minh cấu hình mã hóa thực tế, phạm vi áp dụng cho bản sao lưu và quyền sử dụng khóa. Nếu dùng state cục bộ, không nên giả định file tự được mã hóa chỉ vì hệ điều hành hoặc ổ đĩa có một cơ chế bảo vệ khác; cần đánh giá chính sách thiết bị, mã hóa ổ đĩa và quyền truy cập.

### 4.2. Mã hóa khi truyền (encryption in transit)

Khi công cụ IaC giao tiếp với backend, secret manager hoặc API của nhà cung cấp, kết nối cần được bảo vệ bằng TLS và xác minh chứng thư phù hợp.

Mã hóa khi truyền giúp giảm nguy cơ bị nghe lén hoặc sửa đổi dữ liệu trên đường mạng. Tuy nhiên, TLS không bảo vệ dữ liệu sau khi nó được ghi vào log, state, plan hoặc tệp tạm ở một đầu cuối. Mỗi điểm lưu trữ vẫn cần được bảo vệ riêng.

### 4.3. Quản lý khóa mã hóa

Khóa mã hóa phải được bảo vệ và phân quyền như một tài sản quan trọng. Nhóm cần xác định:

- Danh tính nào được phép dùng khóa để mã hóa hoặc giải mã?
- Khóa được quản lý bởi ai và ở hệ thống nào?
- Có ghi nhận và cảnh báo hoạt động sử dụng khóa không?
- Cách luân chuyển, vô hiệu hóa và khôi phục khóa là gì?
- Bản sao lưu có còn giải mã được khi khóa cũ bị thu hồi không?

Nếu khóa giải mã được cấp quá rộng, mã hóa có thể chỉ bảo vệ dữ liệu trước người không có quyền truy cập hệ thống mà không bảo vệ trước người có quyền đọc backend và dùng khóa.

## 5. Quản lý bí mật bằng secret manager

Secret manager là hệ thống chuyên dụng để lưu, cấp phát và quản lý dữ liệu xác thực như mật khẩu, token, private key và chứng thư. Thay vì ghi secret cố định vào mã IaC hoặc tệp biến, pipeline hay workload có thể lấy secret khi cần bằng danh tính được cấp.

Một luồng tham khảo:

~~~mermaid
flowchart TD
    A["Danh tính pipeline hoặc workload"] --> B["Xác thực với secret manager"]
    B --> C{"Có quyền lấy secret?"}
    C -->|Không| D["Từ chối và ghi nhận sự kiện"]
    C -->|Có| E["Cấp secret trong phạm vi cần thiết"]
    E --> F["Ứng dụng hoặc provider sử dụng"]
    F --> G["Không ghi secret vào log"]
    G --> H["Thu hồi hoặc hết hạn theo chính sách"]
~~~

Secret manager thường cung cấp một số khả năng:

- Lưu trữ secret tập trung và kiểm soát quyền truy cập.
- Mã hóa dữ liệu và quản lý khóa.
- Ghi log danh tính, thời điểm và hoạt động truy cập.
- Luân chuyển secret và quản lý phiên bản.
- Cấp thông tin xác thực ngắn hạn hoặc động khi hệ thống hỗ trợ.
- Thu hồi secret khi không còn cần thiết hoặc khi phát hiện bị lộ.

Sử dụng secret manager không tự động làm mọi thứ an toàn. Nếu pipeline lấy secret rồi in ra log, ghi vào artifact hoặc lưu vào state, bí mật vẫn có thể bị lộ. Cần thiết kế đường đi của dữ liệu từ lúc lấy đến lúc sử dụng và xóa bỏ dữ liệu tạm khi không còn cần thiết.

## 6. Truyền đầu vào nhạy cảm vào IaC

### 6.1. Không commit secret vào mã nguồn

Không ghi mật khẩu, token hoặc private key trực tiếp trong file .tf, file .tfvars được commit, script hoặc cấu hình ví dụ. Kho mã nguồn có lịch sử commit; xóa một giá trị ở phiên bản mới không xóa nó khỏi lịch sử cũ.

Nếu secret đã bị commit, cần coi nó là đã lộ: thu hồi hoặc luân chuyển secret, đánh giá phạm vi ảnh hưởng và xử lý lịch sử kho mã nguồn theo quy trình bảo mật của tổ chức. Chỉ xóa dòng khỏi file hiện tại là chưa đủ.

### 6.2. Biến môi trường không phải kho bí mật

Terraform hỗ trợ truyền input variable qua biến môi trường có tiền tố TF_VAR_. Đây là cách tiện lợi để CI truyền giá trị vào quy trình, nhưng biến môi trường không tự mã hóa giá trị và có thể bị lộ qua cấu hình runner, tiến trình con, dump chẩn đoán hoặc script ghi môi trường ra log.

Nếu dùng biến môi trường, cần giới hạn danh tính và phạm vi job, bảo vệ log, tránh bật chế độ debug không cần thiết và không truyền secret qua tham số dòng lệnh dễ xuất hiện trong lịch sử hoặc danh sách tiến trình.

### 6.3. Lấy secret trực tiếp từ hệ thống quản lý bí mật

Một lựa chọn khác là dùng tích hợp provider hoặc cơ chế xác thực của nền tảng để lấy secret. Cần lưu ý rằng nếu secret được đưa vào một thuộc tính resource mà Terraform quản lý và provider lưu thuộc tính đó trong state, giá trị vẫn có thể xuất hiện trong state.

Do đó, việc lấy secret từ secret manager giải quyết bài toán nguồn cấp và vòng đời bí mật, nhưng không tự giải quyết bài toán secret có bị lưu vào state hay không. Cần kiểm tra hành vi provider, thuộc tính resource và cơ chế hỗ trợ của công cụ.

### 6.4. Giá trị ephemeral và giới hạn sử dụng

Một số phiên bản Terraform hỗ trợ ephemeral input hoặc ephemeral resource trong những ngữ cảnh được cho phép. Các giá trị ephemeral được thiết kế để không được lưu vào state hoặc plan theo quy tắc của tính năng. Tuy nhiên, không phải mọi biến hay thuộc tính resource đều có thể dùng giá trị ephemeral; việc sử dụng phụ thuộc phiên bản Terraform và vị trí tham chiếu.

Không nên giả định rằng chỉ cần đánh dấu sensitive là giá trị sẽ trở thành ephemeral. Sensitive điều khiển hiển thị; ephemeral điều khiển việc lưu giữ trong những ngữ cảnh được hỗ trợ. Cần đọc tài liệu phiên bản đang dùng và xác minh provider có hỗ trợ luồng dữ liệu đó không.

## 7. Bảo vệ đầu ra và log

Đầu ra (output) có thể được dùng bởi module khác, pipeline hoặc người vận hành. Trước khi xuất một giá trị, cần xác định nó có thực sự cần thiết ở bước tiếp theo hay không.

Ví dụ:

~~~hcl
output "database_endpoint" {
  description = "Endpoint để ứng dụng kết nối"
  value       = example_database.main.endpoint
}

output "database_password" {
  description = "Mật khẩu tài khoản ứng dụng"
  value       = var.database_password
  sensitive  = true
}
~~~

Endpoint có thể là dữ liệu cấu hình thông thường tùy kiến trúc; mật khẩu cần được bảo vệ. Dù output được đánh dấu sensitive, nếu không cần thiết cho caller, lựa chọn an toàn hơn là không xuất mật khẩu ra output. Có thể để ứng dụng lấy secret trực tiếp từ secret manager theo danh tính của nó.

Trong CI/CD, cần xem log là một nơi có thể làm rò rỉ dữ liệu. Một số nguồn rò rỉ thường gặp:

- In toàn bộ biến môi trường hoặc cấu hình khi debug.
- Dùng chế độ trace làm lộ lệnh có chứa secret.
- In response body từ API hoặc dữ liệu JSON của Terraform.
- Lưu file plan, state, tệp .tfvars hoặc output vào artifact có quyền truy cập rộng.
- Ghi secret vào thông báo lỗi, exception, crash dump hoặc telemetry.
- Chia sẻ log với hệ thống bên ngoài mà không có chính sách lọc dữ liệu.

Masking trong CI có thể giúp che một số giá trị đã đăng ký, nhưng không bảo đảm mọi cách mã hóa, chia nhỏ hoặc biến đổi secret đều được phát hiện. Không nên dựa duy nhất vào tính năng masking của nền tảng CI.

## 8. Quyền truy cập và vòng đời của bí mật

Một secret chỉ nên được cấp cho danh tính cần sử dụng nó, trong phạm vi và thời gian tối thiểu.

Các nguyên tắc quan trọng:

- **Đặc quyền tối thiểu:** pipeline chỉ được đọc những secret cần cho job; workload chỉ được đọc secret thuộc dịch vụ của nó.
- **Danh tính thay cho secret dài hạn:** ưu tiên workload identity, role hoặc thông tin xác thực ngắn hạn khi nền tảng hỗ trợ.
- **Tách môi trường:** secret staging và production cần có ranh giới truy cập riêng.
- **Luân chuyển:** thay đổi mật khẩu, token và khóa theo lịch hoặc khi có sự cố; cập nhật consumer theo quy trình không gây gián đoạn.
- **Thu hồi:** vô hiệu hóa secret khi không còn dùng, khi nhân sự hoặc workload thay đổi quyền, hoặc khi nghi ngờ bị lộ.
- **Kiểm toán:** ghi nhận ai hoặc workload nào truy cập secret, vào thời điểm nào và từ đâu.
- **Tránh nhân bản:** không sao chép secret qua nhiều file cấu hình, biến CI và kho lưu trữ nếu có thể lấy từ một nguồn có thẩm quyền.

Luân chuyển secret cần được phối hợp với ứng dụng. Nếu đổi mật khẩu ở dịch vụ đích trước khi ứng dụng nhận giá trị mới, kết nối có thể bị gián đoạn. Có thể dùng cơ chế hai phiên bản còn hiệu lực trong một khoảng chuyển tiếp nếu dịch vụ hỗ trợ, sau đó thu hồi phiên bản cũ.

## 9. Quy trình xử lý một secret trong CI/CD

Giả sử pipeline cần tạo một tài khoản ứng dụng trong cơ sở dữ liệu và cấu hình dịch vụ để kết nối.

1. Pipeline xác thực bằng danh tính workload hoặc danh tính liên kết với hệ thống CI.
2. Danh tính chỉ được cấp quyền lấy secret hoặc tạo thông tin xác thực trong phạm vi môi trường tương ứng.
3. Secret manager cấp giá trị cần thiết; pipeline không ghi giá trị ra log hoặc artifact.
4. IaC nhận đầu vào theo cơ chế phù hợp với công cụ và provider. Nhóm kiểm tra liệu thuộc tính resource có khiến secret được ghi vào state hoặc plan hay không.
5. Nếu công cụ cần lưu thuộc tính nhạy cảm vào state, backend state phải được bảo vệ bằng mã hóa, quyền truy cập tối thiểu, locking và sao lưu có kiểm soát.
6. Ứng dụng lấy secret trực tiếp từ secret manager nếu kiến trúc cho phép, tránh xuất secret qua Terraform output.
7. Pipeline chạy kiểm thử kết nối mà không in chuỗi kết nối hoặc thông tin xác thực.
8. Secret được luân chuyển hoặc thu hồi theo vòng đời; log truy cập được giữ để kiểm toán.

Quy trình này cần được kiểm thử cả đường thành công lẫn đường lỗi. Ví dụ, khi secret manager từ chối quyền, pipeline phải dừng mà không in giá trị đầu vào hoặc response nhạy cảm.

## 10. Phân tích một số tình huống thường gặp

| Tình huống | Vì sao đánh dấu sensitive chưa đủ? | Kiểm soát cần bổ sung |
| --- | --- | --- |
| Mật khẩu được đánh dấu sensitive nhưng nằm trong state local | File state vẫn có thể chứa giá trị rõ và nằm trên ổ đĩa hoặc bản sao lưu | Backend phù hợp, mã hóa ổ đĩa hoặc backend, phân quyền và sao lưu an toàn |
| Plan được lưu làm artifact cho mọi thành viên dự án tải xuống | Plan có thể chứa dữ liệu nhạy cảm dù CLI đã che giá trị | Hạn chế quyền tải, thời hạn lưu giữ, mã hóa và kiểm soát chia sẻ |
| CI lấy secret từ biến môi trường rồi bật debug | Script hoặc trace có thể in giá trị ra log | Tắt trace không cần thiết, giới hạn quyền job, lọc log và dùng cơ chế cấp secret an toàn |
| Output mật khẩu được đánh dấu sensitive | Công cụ có thể cung cấp giá trị thật qua giao diện máy đọc được hoặc state | Không xuất secret nếu không cần; caller lấy từ secret manager |
| Secret manager cấp token nhưng ứng dụng ghi token vào log | Nguồn cấp an toàn không kiểm soát cách consumer sử dụng dữ liệu | Thiết kế log redaction, kiểm thử và giới hạn thời gian sống của token |
| Backend được mã hóa nhưng nhiều người có quyền đọc và giải mã | Người có quyền vẫn có thể lấy dữ liệu rõ | Phân quyền tối thiểu, tách vai trò, kiểm toán và kiểm soát khóa |

## 11. Checklist rà soát trước khi triển khai

- Biến hoặc output nào chứa dữ liệu nhạy cảm đã được nhận diện chưa?
- Giá trị nào thực sự cần xuất ra output và giá trị nào có thể được lấy trực tiếp từ secret manager?
- Việc đánh dấu sensitive đã được áp dụng cho những đầu ra cần che chưa?
- State, plan, bản sao lưu và artifact có thể chứa secret không?
- Backend state có mã hóa, locking, sao lưu và phân quyền phù hợp không?
- Kết nối tới backend, secret manager và API có dùng TLS và xác minh chứng thư không?
- Danh tính pipeline và workload có quyền tối thiểu và phạm vi môi trường riêng không?
- Log, trace, JSON output và thông báo lỗi có thể làm lộ dữ liệu không?
- Secret có quy trình luân chuyển, thu hồi và kiểm toán không?
- Nếu secret manager hoặc backend từ chối truy cập, pipeline có dừng an toàn không?

## Kết luận

Đánh dấu sensitive giúp hạn chế hiển thị dữ liệu trong những đầu ra mà công cụ hỗ trợ. Mã hóa bảo vệ dữ liệu khi lưu hoặc truyền; kiểm soát truy cập giới hạn danh tính được phép đọc và sử dụng; secret manager quản lý việc lưu trữ, cấp phát, luân chuyển và thu hồi bí mật. Mỗi cơ chế giải quyết một phần khác nhau của bài toán.

Trong IaC, giá trị sensitive vẫn có thể xuất hiện trong state, plan, đầu ra máy đọc được và log nếu quy trình không được bảo vệ. Vì vậy, cần giảm số nơi secret đi qua, tránh xuất secret không cần thiết, bảo vệ backend và artifact, cấp quyền tối thiểu, quản lý khóa và kiểm tra cách pipeline xử lý dữ liệu. Khi những lớp kiểm soát này được thiết kế cùng nhau, đầu vào và đầu ra của IaC mới có thể được vận hành an toàn và truy vết rõ ràng.
