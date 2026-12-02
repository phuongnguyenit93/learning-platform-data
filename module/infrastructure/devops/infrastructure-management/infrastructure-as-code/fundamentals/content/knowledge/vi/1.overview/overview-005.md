# Tài nguyên, cấu hình, môi trường và vòng đời thay đổi

Infrastructure as Code (IaC) là cách mô tả và quản lý hạ tầng bằng các tệp có thể đọc, rà soát, kiểm thử và quản lý phiên bản. Thay vì tạo máy chủ, mạng hay quyền truy cập bằng những thao tác thủ công rời rạc, nhóm phát triển mô tả trạng thái hạ tầng mong muốn trong mã. Công cụ IaC so sánh mô tả đó với trạng thái đã biết và hạ tầng thực tế, sau đó đề xuất hoặc thực hiện các thay đổi cần thiết.

Để hiểu một hệ thống IaC, cần phân biệt bốn khái niệm liên kết chặt chẽ: **tài nguyên** là những thành phần hạ tầng được quản lý; **cấu hình** mô tả thuộc tính và mối quan hệ của chúng; **môi trường** xác định nơi cấu hình được áp dụng cùng các giá trị đầu vào tương ứng; **vòng đời thay đổi** quy định cách một thay đổi đi từ mã nguồn đến hạ tầng đang chạy và được theo dõi sau đó.

## 1. Tài nguyên: những thành phần tạo nên hạ tầng

Tài nguyên (resource) là một đối tượng hạ tầng mà nhà cung cấp hoặc nền tảng có thể tạo, đọc, cập nhật hay xóa thông qua API. Tùy hệ thống, tài nguyên có thể gồm:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Tính toán | Máy ảo, nhóm máy, cụm Kubernetes, hàm serverless | Chạy ứng dụng và tác vụ |
| Mạng | Mạng riêng, subnet, bảng định tuyến, bộ cân bằng tải, DNS | Kết nối và kiểm soát luồng lưu lượng |
| Lưu trữ | Đĩa, bucket đối tượng, hệ thống tệp, bản sao lưu | Lưu dữ liệu và phục hồi dữ liệu |
| Danh tính và bảo mật | Người dùng dịch vụ, role, policy, security group, khóa mã hóa | Xác định quyền và ranh giới bảo vệ |
| Dịch vụ nền tảng | Cơ sở dữ liệu quản lý, hàng đợi, registry, secret store | Cung cấp năng lực dùng chung cho ứng dụng |

Một tài nguyên thường có định danh, thuộc tính cấu hình và trạng thái vòng đời. Chẳng hạn, một máy ảo có thể có kích thước, image hệ điều hành, subnet, nhóm bảo mật, nhãn và trạng thái hoạt động. Mỗi thuộc tính đều có thể ảnh hưởng đến chi phí, hiệu năng, khả năng truy cập hoặc mức độ an toàn của hệ thống.

Tài nguyên cũng có quan hệ với nhau. Máy ảo có thể cần subnet; subnet thuộc về một mạng; bộ cân bằng tải chuyển yêu cầu đến nhóm máy; role cấp quyền cho một dịch vụ truy cập bucket. Mô hình IaC cần thể hiện những quan hệ này để công cụ hiểu thứ tự và tác động của các thay đổi.

## 2. Cấu hình: mô tả trạng thái mong muốn

Cấu hình IaC là tập hợp khai báo về tài nguyên, thuộc tính, tham số và quan hệ phụ thuộc. Trong cách tiếp cận khai báo (declarative), người viết mô tả kết quả mong muốn, ví dụ “có một subnet thuộc mạng này”, còn công cụ xác định các thao tác cần thực hiện để đạt kết quả đó.

Điều này khác với một kịch bản mệnh lệnh (imperative) liệt kê tuần tự từng lệnh tạo, sửa hoặc xóa đối tượng. Cấu hình khai báo giúp người đọc tập trung vào trạng thái đích và giúp công cụ tính toán kế hoạch thay đổi. Dù vậy, thứ tự vẫn có ý nghĩa khi các tài nguyên phụ thuộc nhau. Nhiều công cụ tự suy ra phụ thuộc từ tham chiếu giữa tài nguyên; chỉ khai báo phụ thuộc tường minh khi quan hệ đó không thể hiện qua tham chiếu thông thường.

Một cấu hình Terraform rút gọn có thể mô tả mạng, subnet và máy ảo như sau:

```hcl
variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "subnet_cidr" {
  type = string
}

variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name        = "${var.environment}-vpc"
    Environment = var.environment
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  tags = {
    Name        = "${var.environment}-app-subnet"
    Environment = var.environment
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  tags = {
    Name        = "${var.environment}-app"
    Environment = var.environment
  }
}
```

Ví dụ trên dùng cú pháp Terraform và tài nguyên AWS để minh họa. Cấu hình provider, thông tin xác thực và các quy tắc mạng chi tiết được lược bỏ. Tham chiếu `aws_vpc.main.id` tạo quan hệ phụ thuộc giữa subnet và mạng; tham chiếu `aws_subnet.app.id` tạo quan hệ giữa máy ảo và subnet. Công cụ có thể dựa vào đồ thị phụ thuộc này để xác định thứ tự tạo tài nguyên.

Một cấu hình IaC thường được tổ chức từ các thành phần sau:

- **Provider** kết nối công cụ với nền tảng hoặc API cần quản lý, chẳng hạn một nhà cung cấp đám mây.
- **Resource** khai báo đối tượng hạ tầng mà cấu hình sở hữu vòng đời.
- **Input variable** nhận giá trị có thể thay đổi theo môi trường, như vùng triển khai, kích thước máy hoặc dải địa chỉ mạng.
- **Local value** đặt tên cho biểu thức được tính từ những giá trị khác, giúp tránh lặp lại logic.
- **Data source** đọc thông tin về một đối tượng có sẵn để cấu hình có thể tham chiếu đến nó.
- **Output** công bố một số giá trị sau khi áp dụng, chẳng hạn địa chỉ dịch vụ hoặc định danh mạng.
- **Module** đóng gói một nhóm tài nguyên và giao diện đầu vào/đầu ra để tái sử dụng ở nhiều nơi.

Nên tách phần cấu hình dùng chung khỏi các giá trị thay đổi theo môi trường. Cách tổ chức này giúp cùng một mô-đun được áp dụng nhất quán cho nhiều môi trường, đồng thời làm rõ những khác biệt có chủ đích.

## 3. Môi trường: cùng một cấu hình, các bối cảnh triển khai khác nhau

Môi trường (environment) là một bối cảnh triển khai có mục đích, dữ liệu, quyền truy cập và mức độ quan trọng riêng. Một quy trình phổ biến có các môi trường sau:

| Môi trường | Mục đích | Đặc điểm thường gặp |
|---|---|---|
| Development (dev) | Phát triển tính năng và thử nghiệm nhanh | Dữ liệu thử nghiệm, chi phí thấp, thay đổi thường xuyên |
| Test hoặc staging | Kiểm tra tích hợp và mô phỏng gần với vận hành | Cấu hình gần production, có bước kiểm tra trước phát hành |
| Production (prod) | Phục vụ người dùng thật | Quyền hạn chặt chẽ, thay đổi có phê duyệt, yêu cầu sẵn sàng và sao lưu cao |

Các môi trường có thể dùng chung cấu trúc mô-đun nhưng nhận giá trị đầu vào khác nhau. Ví dụ, dev dùng máy có kích thước nhỏ và một mạng thử nghiệm; production dùng cấu hình có khả năng chịu tải cao hơn, mạng được phân đoạn và chính sách sao lưu nghiêm ngặt hơn. Những khác biệt này cần được thể hiện rõ trong biến đầu vào hoặc cấu hình theo môi trường, thay vì sửa trực tiếp mã nguồn mỗi lần triển khai.

Mức độ cô lập môi trường cần phù hợp với rủi ro. Các môi trường quan trọng thường được tách bằng tài khoản, subscription hoặc project riêng; có danh tính triển khai, quyền, mạng và kho state riêng. Tách state giúp một lần chạy ở dev không vô tình tác động đến tài nguyên production. Terraform workspace có thể hữu ích khi nhiều bản triển khai dùng cùng cấu hình và cùng mô hình quyền, nhưng không nên xem workspace là ranh giới bảo mật thay thế cho việc cô lập tài khoản và quyền truy cập.

Một quy trình phát hành tốt thường đưa cùng phiên bản mô-đun qua các môi trường, chỉ thay đổi bộ giá trị đầu vào đã được quản lý. Nhờ đó, kết quả kiểm thử ở staging có ý nghĩa hơn khi triển khai production. Nếu mỗi môi trường có một bản sao mã nguồn được sửa riêng, các khác biệt dễ tích tụ và khó xác định môi trường nào phản ánh thiết kế chuẩn.

## 4. State: thông tin để theo dõi tài nguyên đã quản lý

Với công cụ như Terraform, state lưu ánh xạ giữa địa chỉ tài nguyên trong cấu hình và đối tượng thực tế trên nền tảng, cùng các thông tin cần thiết để lập kế hoạch cho lần chạy tiếp theo. State giúp công cụ biết tài nguyên nào thuộc quyền quản lý của cấu hình, theo dõi định danh do nền tảng cấp và tính toán thay đổi.

State có vai trò quan trọng nhưng cần được hiểu đúng:

- Cấu hình thể hiện trạng thái mà nhóm muốn đạt được.
- Nền tảng cung cấp trạng thái thực tế của tài nguyên tại thời điểm được truy vấn.
- State ghi nhận mối liên hệ và dữ liệu quản lý mà công cụ cần để so sánh, cập nhật.

State không phải bản sao hoàn hảo, luôn tức thời của toàn bộ hạ tầng. Người hoặc hệ thống khác có thể thay đổi tài nguyên sau lần chạy gần nhất. Vì vậy, công cụ cần đọc lại thông tin từ provider khi lập kế hoạch để phát hiện sai lệch.

Trong nhóm làm việc, state nên được lưu ở backend dùng chung có kiểm soát truy cập, mã hóa, sao lưu và hỗ trợ khóa khi thao tác đồng thời. Không nên đưa state vào kho mã nguồn công khai. State có thể chứa thuộc tính nhạy cảm được trả về từ provider, kể cả khi giá trị đó không xuất hiện trực tiếp trong tệp cấu hình. Thuộc tính `sensitive` trong Terraform chủ yếu kiểm soát cách giá trị được hiển thị; nó không tự loại bỏ giá trị khỏi state. Vì thế, cần bảo vệ backend và hạn chế quyền đọc state như bảo vệ một kho dữ liệu quan trọng.

## 5. Vòng đời của một thay đổi IaC

Một thay đổi hạ tầng nên đi qua quy trình có thể rà soát và truy vết. Quy trình cụ thể tùy công cụ và tổ chức, nhưng thường gồm các bước sau:

1. **Xác định nhu cầu.** Làm rõ lý do thay đổi, tài nguyên liên quan, môi trường đích, ảnh hưởng dự kiến và cách xác minh kết quả.
2. **Sửa mã nguồn.** Cập nhật cấu hình, mô-đun hoặc giá trị đầu vào trong nhánh làm việc. Mỗi thay đổi nên có phạm vi rõ ràng và có thể giải thích.
3. **Kiểm tra tĩnh.** Định dạng mã, kiểm tra cú pháp và xác thực cấu hình. Với Terraform, `terraform fmt -check` và `terraform validate` là các bước kiểm tra thường dùng sau khi khởi tạo thư mục làm việc.
4. **Tạo kế hoạch.** Chạy `terraform plan` hoặc lệnh tương đương để xem tài nguyên nào sẽ được tạo, cập nhật, thay thế hay xóa. Đặc biệt chú ý thay đổi thay thế tài nguyên, xóa dữ liệu, mở rộng quyền và thay đổi mạng.
5. **Rà soát và phê duyệt.** Người có trách nhiệm xem kế hoạch, xác nhận đúng môi trường, phạm vi, tác động, chi phí và phương án khôi phục. Production thường cần quy tắc phê duyệt chặt hơn dev.
6. **Áp dụng.** Chạy kế hoạch đã được chấp thuận bằng danh tính triển khai có quyền tối thiểu cần thiết. Với Terraform, có thể lưu kế hoạch bằng `terraform plan -out=change.plan` rồi áp dụng chính tệp kế hoạch đó bằng `terraform apply change.plan` để giảm nguy cơ nội dung được áp dụng khác với nội dung đã rà soát.
7. **Xác minh.** Kiểm tra tài nguyên, kết nối, quyền, log, metric và hoạt động của ứng dụng. Việc lệnh apply hoàn tất chưa đủ để kết luận dịch vụ vận hành đúng.
8. **Theo dõi và cập nhật.** Theo dõi sai lệch cấu hình, sự cố và nhu cầu mới; đưa thay đổi tiếp theo trở lại mã nguồn và quy trình rà soát.

```mermaid
flowchart TD
    A[Nhu cầu thay đổi] --> B[Sửa mã IaC]
    B --> C[Định dạng và xác thực]
    C --> D[Tạo kế hoạch]
    D --> E[Rà soát và phê duyệt]
    E --> F[Áp dụng vào môi trường]
    F --> G[Xác minh và giám sát]
    G --> H[Phát hiện sai lệch hoặc nhu cầu mới]
    H --> B
```

Kế hoạch thay đổi là một điểm kiểm soát quan trọng. Nó giúp người rà soát nhìn thấy tác động trước khi công cụ thay đổi hạ tầng. Một kế hoạch có nhiều thao tác xóa hoặc thay thế cần được xem xét kỹ, nhất là với cơ sở dữ liệu, ổ đĩa, mạng và danh tính. Các cơ chế như bảo vệ xóa, phê duyệt môi trường, giới hạn quyền và lưu nhật ký giúp giảm khả năng một thay đổi ngoài ý muốn gây gián đoạn.

## 6. Sai lệch cấu hình và thay đổi ngoài quy trình

Sai lệch cấu hình (configuration drift) xảy ra khi hạ tầng thực tế khác với trạng thái được mô tả trong mã IaC. Ví dụ, một kỹ sư thay đổi quy tắc firewall trực tiếp trên giao diện quản trị để xử lý sự cố, trong khi mã nguồn vẫn giữ quy tắc cũ. Lần lập kế hoạch tiếp theo có thể phát hiện sự khác biệt đó.

Khi phát hiện drift, nhóm cần xác định thay đổi thủ công có phải là yêu cầu hợp lệ hay không:

- Nếu thay đổi thủ công là chủ đích và cần duy trì, cập nhật mã IaC để mô tả trạng thái mới, sau đó rà soát và áp dụng theo quy trình.
- Nếu thay đổi thủ công không được phép hoặc không còn cần thiết, dùng kế hoạch để đưa tài nguyên về trạng thái đã khai báo sau khi xác nhận tác động.
- Nếu tài nguyên đã tồn tại nhưng chưa được cấu hình quản lý, đánh giá cách nhập (import) tài nguyên vào state và bổ sung mô tả phù hợp trước khi áp dụng thay đổi tiếp theo.

Không nên sửa state bằng tay như một cách xử lý drift thông thường. Cần dùng các thao tác được công cụ hỗ trợ và lưu lại lý do thay đổi để duy trì khả năng truy vết. Trong tình huống khẩn cấp, thao tác trực tiếp có thể cần thiết để khôi phục dịch vụ; sau đó nhóm cần ghi nhận, cập nhật mã và đưa môi trường trở lại quy trình quản lý.

## 7. Tổ chức mã, bí mật và tự động hóa an toàn

Mã IaC nên được quản lý trong hệ thống kiểm soát phiên bản cùng với lịch sử thay đổi, người thực hiện và nội dung rà soát. Cấu trúc thư mục và mô-đun cần giúp người đọc nhận ra thành phần dùng chung, môi trường triển khai và điểm cấu hình đầu vào. Mô-đun nên có giao diện nhỏ, tên biến rõ nghĩa, giá trị mặc định hợp lý và mô tả cho các tham số quan trọng.

Thông tin xác thực, mật khẩu, token và khóa riêng không nên được ghi trực tiếp vào mã nguồn hoặc tệp biến được commit. Nên lấy bí mật từ secret manager hoặc cơ chế cấp phát bí mật của nền tảng triển khai. Dùng danh tính ngắn hạn và quyền tối thiểu khi có thể; tránh chia sẻ một tài khoản có quyền quản trị cho mọi pipeline. Cũng cần nhớ rằng bí mật có thể xuất hiện trong state, log hoặc đầu ra của công cụ, do đó phải kiểm soát quyền và cách lưu trữ các dữ liệu này.

Trong CI/CD, một luồng thường gặp là: khi tạo pull request, pipeline kiểm tra định dạng, xác thực và tạo kế hoạch; người rà soát xem kế hoạch cùng thay đổi mã; sau khi được chấp thuận và đáp ứng điều kiện nhánh, pipeline áp dụng vào môi trường được bảo vệ. Pipeline nên ghi lại phiên bản mã, danh tính thực hiện, kế hoạch và kết quả. Quyền áp dụng production cần được giới hạn và gắn với bước phê duyệt phù hợp.

## 8. Ví dụ xuyên suốt

Giả sử một nhóm cần triển khai dịch vụ web ở dev, staging và production. Nhóm tạo một mô-đun gồm mạng, subnet, máy chạy ứng dụng, quyền truy cập và đầu ra là địa chỉ dịch vụ. Các giá trị như dải mạng, kích thước máy, số bản sao và cấu hình sao lưu được truyền từ bộ đầu vào của từng môi trường.

Khi cần tăng kích thước máy ở staging, kỹ sư thay đổi giá trị đầu vào trong nhánh làm việc. Pipeline kiểm tra cấu hình và tạo kế hoạch. Người rà soát xác nhận kế hoạch chỉ thay đổi nhóm máy dự kiến, không thay thế mạng hay xóa ổ đĩa. Sau khi được phê duyệt, pipeline áp dụng thay đổi và nhóm kiểm tra ứng dụng, metric và log. Nếu kết quả đạt yêu cầu, cùng phiên bản mô-đun và thay đổi đầu vào phù hợp được đưa qua quy trình phát hành production.

Vài ngày sau, một quy tắc mạng bị sửa trực tiếp trên giao diện quản trị. Lần lập kế hoạch kế tiếp phát hiện drift. Nhóm xác định thay đổi đó có cần thiết hay không, cập nhật mã nếu cần giữ lại, rồi đưa thay đổi qua rà soát và áp dụng. Nhờ vậy, mã nguồn tiếp tục phản ánh hạ tầng được quản lý và nhóm có thể giải thích ai đã thay đổi điều gì, vì sao và ở môi trường nào.

## 9. Những nguyên tắc cần ghi nhớ

- Mô tả tài nguyên và quan hệ phụ thuộc một cách rõ ràng để công cụ có thể lập kế hoạch nhất quán.
- Dùng cấu hình và mô-đun dùng chung, truyền khác biệt môi trường qua các giá trị đầu vào được quản lý.
- Coi state là dữ liệu vận hành quan trọng: dùng backend an toàn, sao lưu, khóa khi cần và giới hạn quyền truy cập.
- Luôn xem kế hoạch trước khi áp dụng, đặc biệt khi có thao tác xóa, thay thế, thay đổi quyền hoặc mạng.
- Xác minh dịch vụ sau khi áp dụng và theo dõi drift để phát hiện thay đổi ngoài quy trình.
- Quản lý bí mật ngoài mã nguồn, bảo vệ state và cấp quyền tối thiểu cho người cũng như pipeline.
- Đưa thay đổi qua kiểm soát phiên bản, rà soát và CI/CD để lịch sử hạ tầng có thể kiểm tra và tái tạo.

IaC tạo ra một cách làm có hệ thống để mô tả, triển khai và duy trì hạ tầng. Khi tài nguyên, cấu hình, môi trường, state và quy trình thay đổi được tổ chức nhất quán, nhóm có thể tái tạo môi trường đáng tin cậy hơn, hiểu trước tác động của thay đổi và giảm sai lệch giữa mã nguồn với hạ tầng đang vận hành.
