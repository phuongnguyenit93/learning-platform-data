# Ranh giới module theo trách nhiệm và vòng đời tài nguyên

Module giúp đóng gói cấu hình hạ tầng để có thể sử dụng lại ở nhiều môi trường hoặc dự án. Tuy nhiên, việc chia cấu hình thành module không chỉ là chuyển các resource block sang nhiều thư mục. Một ranh giới module tốt cần phản ánh **trách nhiệm quản lý**, **mối liên hệ giữa các tài nguyên** và **vòng đời thay đổi** của thành phần được đóng gói.

Nếu chia quá nhỏ, người dùng phải truyền quá nhiều giá trị giữa các module và khó nhìn thấy kiến trúc tổng thể. Nếu gom quá nhiều chức năng vào một module, thay đổi nhỏ có thể ảnh hưởng đến tài nguyên không liên quan, đồng thời nhiều nhóm khó xác định ai chịu trách nhiệm. Thiết kế module cần cân bằng mức độ gắn kết bên trong với số lượng phụ thuộc bên ngoài.

## 1. Module là ranh giới cấu hình có trách nhiệm

Trong Terraform, module là tập hợp các tệp cấu hình được xử lý như một đơn vị. Module có thể nhận đầu vào, khai báo resource và data source, gọi module con và công bố output. Module gốc là thư mục mà người vận hành chạy Terraform; các module được gọi từ đó là module con.

Một module có ý nghĩa khi nó đóng gói một năng lực hạ tầng mà người dùng có thể hiểu qua mục đích và giao diện. Ví dụ:

- Module mạng tạo VPC, subnet, route và các liên kết thuộc trách nhiệm của mạng ứng dụng.
- Module lưu trữ tạo bucket cùng cấu hình mã hóa, versioning và lifecycle.
- Module cơ sở dữ liệu tạo database service, subnet group, cấu hình backup và các tham số liên quan.
- Module compute tạo nhóm máy chủ với image, loại máy, network interface và role phù hợp.

Mỗi module nên trả lời được ba câu hỏi:

1. Nó chịu trách nhiệm tạo hoặc quản lý những thành phần nào?
2. Người gọi cần cung cấp thông tin gì để sử dụng nó?
3. Nó công bố những giá trị nào để thành phần khác có thể tích hợp?

Nếu không thể trả lời rõ, ranh giới module có thể chưa phản ánh một trách nhiệm độc lập.

## 2. Chia module theo mức độ gắn kết và phụ thuộc

Hai khái niệm hữu ích khi thiết kế ranh giới là **cohesion** (mức độ gắn kết) và **coupling** (mức độ phụ thuộc).

- Module có cohesion cao chứa các tài nguyên cùng phục vụ một mục đích hoặc một năng lực hạ tầng.
- Module có coupling thấp cần ít thông tin từ module khác và không phụ thuộc vào chi tiết triển khai nội bộ của chúng.

Ví dụ, VPC, subnet và route table thường có quan hệ chặt chẽ vì cùng tạo nên mạng nền tảng. Chúng có thể thuộc một module mạng. Một database service có vòng đời, chính sách backup và chủ sở hữu riêng có thể thuộc module database, dù nó sử dụng subnet do module mạng cung cấp.

Không nên chia module chỉ theo loại resource hoặc số lượng dòng mã. Một module gồm một resource vẫn có thể hợp lý nếu nó là thành phần có giao diện và vòng đời riêng. Ngược lại, một module chứa nhiều resource vẫn có thể hợp lý nếu chúng luôn được quản lý cùng nhau như một năng lực thống nhất.

Một số dấu hiệu cho thấy ranh giới chưa tốt:

- Module phải nhận nhiều ID và thuộc tính nội bộ của module khác chỉ để hoàn thành một thao tác đơn giản.
- Hai module thường xuyên cần output của nhau, tạo phụ thuộc hai chiều.
- Một thay đổi trong module buộc nhiều module không liên quan phải cập nhật cùng lúc.
- Người dùng phải biết cấu trúc resource nội bộ mới có thể gọi module.
- Module có thể xóa hoặc thay thế tài nguyên thuộc trách nhiệm của nhóm khác.

## 3. Dùng vòng đời tài nguyên để xác định ranh giới

Vòng đời là chuỗi hoạt động từ tạo mới, cấu hình, cập nhật, mở rộng, thay thế đến ngừng sử dụng hoặc xóa tài nguyên. Các tài nguyên thường nên ở cùng một module khi chúng có chung mục tiêu và thường thay đổi theo cùng một nhịp.

Hãy xem xét các câu hỏi:

- Những tài nguyên nào luôn được tạo cùng nhau?
- Những tài nguyên nào cần được cập nhật hoặc thay thế trong cùng một đợt?
- Khi một thành phần bị xóa, thành phần nào phải được giữ lại?
- Nhóm nào chịu trách nhiệm vận hành và phê duyệt thay đổi?
- Tài nguyên nào có dữ liệu hoặc trạng thái cần bảo vệ riêng?

Ví dụ, ứng dụng có thể được triển khai và nâng cấp thường xuyên, trong khi VPC dùng chung chỉ thay đổi khi có kế hoạch mạng. Nếu gộp mạng và ứng dụng vào một module lớn, thay đổi ứng dụng có thể khiến người vận hành phải rà soát một kế hoạch chứa nhiều tài nguyên nền tảng không liên quan. Tách module mạng và module ứng dụng giúp từng nhóm thay đổi theo nhịp phù hợp.

Một mô hình tham khảo:

| Thành phần | Trách nhiệm chính | Vòng đời thường gặp |
|---|---|---|
| Network | VPC/VNet, subnet, route và kết nối nền tảng | Thay đổi ít, ảnh hưởng nhiều dịch vụ |
| Compute | Máy chủ, nhóm máy, cấu hình khởi tạo và role workload | Mở rộng, thay thế hoặc cập nhật theo ứng dụng |
| Storage | Bucket, volume, database và chính sách bảo vệ dữ liệu | Có yêu cầu retention, backup và ngăn xóa riêng |
| DNS | Zone và bản ghi thuộc phạm vi dịch vụ | Thay đổi theo endpoint, chuyển đổi hoặc phát hành |
| Application | Tài nguyên triển khai và cấu hình riêng của ứng dụng | Thay đổi thường xuyên theo phiên bản ứng dụng |

Đây là cách phân nhóm tham khảo. Ranh giới thực tế cần dựa trên quyền sở hữu, yêu cầu vận hành và khả năng của provider.

## 4. Phân biệt ranh giới module và ranh giới state

Một điểm dễ nhầm là module không đồng nghĩa với state độc lập. Trong Terraform, module con mặc định dùng cùng state với module gốc đã gọi nó. Tách một phần cấu hình sang thư mục module mới không tự tạo backend hoặc state mới.

**Ranh giới module** chủ yếu tổ chức cấu hình, giao diện và khả năng tái sử dụng. **Ranh giới state** xác định tập tài nguyên được theo dõi và quản lý cùng nhau trong một đơn vị trạng thái.

Hai ranh giới này có thể trùng nhau khi một root module quản lý một hệ thống độc lập. Tuy nhiên, một root module có thể gọi nhiều module con và tất cả tài nguyên vẫn nằm trong cùng state. Ngược lại, hai root module riêng có thể dùng chung một module tái sử dụng nhưng giữ state độc lập.

Nên cân nhắc state riêng khi:

- Tài nguyên có chủ sở hữu hoặc nhóm phê duyệt khác nhau.
- Vòng đời triển khai độc lập và cần giảm phạm vi ảnh hưởng khi apply.
- Tài nguyên có yêu cầu quyền truy cập hoặc bảo vệ state riêng.
- Một thành phần được dùng chung bởi nhiều hệ thống và không nên bị thay đổi bởi pipeline của một ứng dụng.
- Khối lượng hoặc tần suất thay đổi khiến việc quản lý chung gây khó khăn.

Việc tách state làm tăng nhu cầu trao đổi dữ liệu giữa các root module. Cần xác định giao diện cung cấp output, cách cập nhật và thứ tự triển khai. Tránh tạo quá nhiều state nhỏ khiến pipeline phải điều phối phức tạp.

## 5. Quyền sở hữu tài nguyên phải rõ ràng

Mỗi tài nguyên nên có một nguồn quản lý chính chịu trách nhiệm cho vòng đời của nó. Nếu nhiều state hoặc công cụ cùng quản lý một tài nguyên, chúng có thể ghi đè thuộc tính, đưa ra kế hoạch trái ngược hoặc làm mất ánh xạ state.

Ví dụ, nhóm nền tảng quản lý VPC và subnet dùng chung. Nhóm ứng dụng nhận VPC ID và subnet ID qua một giao diện đã thống nhất rồi tạo máy chủ của ứng dụng. Nhóm ứng dụng không cần khai báo lại VPC như một resource do mình sở hữu.

Có thể dùng các cách bàn giao sau:

- Input/output giữa các module trong cùng root module.
- Output được công bố từ root module và truyền qua pipeline.
- Data source để truy vấn tài nguyên đã tồn tại mà nhóm hiện tại không sở hữu.
- Remote state hoặc cơ chế chia sẻ thông tin có kiểm soát khi cần tích hợp giữa các state.
- Registry hoặc kho module nội bộ để phân phối cấu hình chuẩn.

Remote state có thể làm cho một root module phụ thuộc vào cấu trúc và quyền truy cập state của root module khác. Chỉ nên công bố những giá trị cần thiết và cấp quyền đọc tối thiểu. Với giao diện dài hạn, có thể dùng một kênh output hoặc API ổn định để giảm phụ thuộc trực tiếp vào cấu trúc state nội bộ.

## 6. Thiết kế giao diện module

Một module dễ sử dụng cần có giao diện nhỏ, rõ ràng và ổn định. Giao diện thường gồm:

- **Inputs:** các giá trị người gọi cần cung cấp, chẳng hạn CIDR, tên môi trường, loại máy hoặc ID mạng có sẵn.
- **Outputs:** các giá trị người gọi cần dùng tiếp, chẳng hạn VPC ID, subnet ID, endpoint hoặc tên bucket.
- **Defaults:** các mặc định an toàn và phù hợp với mục đích của module.
- **Validation:** kiểm tra kiểu dữ liệu, miền giá trị và các ràng buộc cần thiết.
- **Provider requirements:** nguồn và ràng buộc phiên bản provider mà module sử dụng.

Ví dụ module ứng dụng nhận ID subnet thay vì yêu cầu người gọi biết cách tạo subnet bên trong:

~~~hcl
variable "subnet_id" {
  type        = string
  description = "Subnet where the application instance will be placed"
}

variable "instance_type" {
  type        = string
  description = "Compute instance type"
}

variable "ami_id" {
  type        = string
  description = "Application machine image"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

output "instance_id" {
  description = "ID of the application instance"
  value       = aws_instance.application.id
}
~~~

Module chỉ cần thông tin đủ để tạo máy chủ. Nó không cần nhận CIDR, route table hay các thuộc tính nội bộ của VPC nếu không trực tiếp quản lý những thành phần đó.

Không nên công bố mọi thuộc tính nội bộ thành output. Output là một phần giao diện công khai; càng nhiều output không cần thiết thì người gọi càng dễ phụ thuộc vào chi tiết triển khai, khiến việc refactor khó hơn.

## 7. Ghép module theo hướng phụ thuộc một chiều

Một cấu trúc tốt thường có module nền tảng cung cấp đầu ra cho module phụ thuộc phía trên. Ví dụ:

~~~mermaid
flowchart TD
    A["Root module / môi trường"] --> B["Network module"]
    A --> C["Storage module"]
    A --> D["Application module"]
    B -->|"VPC ID, subnet IDs"| D
    C -->|"Bucket name / ARN"| D
~~~

Module mạng tạo VPC và subnet, sau đó xuất ID. Module lưu trữ tạo bucket và xuất tên hoặc ARN. Module ứng dụng nhận các giá trị đó để cấu hình workload. Module mạng không cần tham chiếu ngược đến output của ứng dụng.

Ví dụ gọi các module trong root module:

~~~hcl
module "network" {
  source     = "./modules/network"
  cidr_block = var.network_cidr
}

module "storage" {
  source      = "./modules/storage"
  bucket_name = var.application_log_bucket
}

module "application" {
  source         = "./modules/application"
  subnet_id      = module.network.private_subnet_ids[0]
  log_bucket_arn = module.storage.bucket_arn
}
~~~

Các tham chiếu output tạo quan hệ phụ thuộc tự nhiên. Terraform có thể suy ra rằng module ứng dụng cần chờ các output từ module mạng và module lưu trữ trước khi hoàn tất các thao tác liên quan.

Nếu hai module liên tục cần output của nhau, hãy xem xét:

- Gộp chúng nếu thực sự là một năng lực có cùng trách nhiệm và vòng đời.
- Tách phần giao tiếp chung thành module thứ ba.
- Đưa một giá trị thành input do root module hoặc pipeline cung cấp.
- Tách quy trình thành các giai đoạn nếu có quan hệ bootstrap.

Không nên thêm depends_on hai chiều để ép thứ tự; cách đó không giải quyết được nguyên nhân của phụ thuộc vòng.

## 8. Tổ chức module theo tầng và theo dịch vụ

Có hai cách tổ chức thường gặp:

**Theo tầng hạ tầng:** nhóm module theo network, compute, storage, security và DNS. Cách này phù hợp khi các tầng có chủ sở hữu hoặc vòng đời riêng, hoặc được nhiều ứng dụng dùng chung.

**Theo dịch vụ hoặc workload:** mỗi ứng dụng có module gốc ghép các thành phần mạng, compute, storage và quyền truy cập mà nó cần. Cách này giúp nhìn thấy toàn bộ hạ tầng của một dịch vụ trong cùng một điểm triển khai.

Hai cách có thể kết hợp. Module dùng chung theo tầng được xuất bản để các root module của ứng dụng gọi lại. Mỗi ứng dụng vẫn có thể có cấu hình riêng cho những tài nguyên mà nhóm ứng dụng sở hữu.

Ví dụ cấu trúc repository:

~~~text
infrastructure/
  modules/
    network/
    application/
    storage/
  environments/
    dev/
    staging/
    production/
~~~

Thư mục modules chứa các đơn vị tái sử dụng. Mỗi thư mục environments có thể là một root module với biến và state riêng cho môi trường. Cấu trúc thư mục chỉ là quy ước; điều quan trọng là mỗi root module có backend, đầu vào và phạm vi tài nguyên rõ ràng.

## 9. Khi nào không nên tạo module?

Không phải mọi đoạn cấu hình lặp đều cần trở thành module. Module tạo thêm giao diện, dependency và trách nhiệm bảo trì. Nếu abstraction không giúp người dùng hiểu hoặc tái sử dụng tốt hơn, nó có thể làm cấu hình phức tạp thêm.

Nên cân nhắc giữ cấu hình tại chỗ khi:

- Chỉ có một hoặc hai resource đơn giản và không có khả năng tái sử dụng thực tế.
- Các giá trị thay đổi thường xuyên theo từng trường hợp và không hình thành giao diện ổn định.
- Module chỉ chuyển tiếp gần như toàn bộ thuộc tính của một resource mà không thêm quy ước hay trách nhiệm.
- Người dùng phải truyền quá nhiều biến để điều khiển mọi chi tiết bên trong.
- Abstraction che khuất hành vi vòng đời hoặc làm khó việc rà soát plan.

Khi cấu hình bắt đầu lặp lại và các tài nguyên có mục đích rõ ràng, có thể trích xuất module sau. Việc tạo module nên giải quyết một nhu cầu thực tế thay vì chỉ nhằm làm cho cấu trúc thư mục trông đồng đều.

## 10. Refactor module mà không làm mất ánh xạ tài nguyên

Khi chuyển resource từ root module vào module con hoặc đổi cấu trúc module, địa chỉ tài nguyên trong Terraform có thể thay đổi. Ví dụ, địa chỉ từ aws_vpc.main có thể trở thành module.network.aws_vpc.this.

Nếu không thông báo cho Terraform rằng đây là cùng một tài nguyên, kế hoạch có thể đề xuất xóa tài nguyên cũ và tạo tài nguyên mới. Với mạng, database hoặc bucket đang chứa dữ liệu, điều đó có thể gây gián đoạn hoặc mất dữ liệu.

Khi refactor:

1. Ghi nhận địa chỉ resource trước và sau thay đổi.
2. Xác định tài nguyên nào vẫn là cùng một đối tượng thực tế.
3. Dùng moved block hoặc quy trình state mv phù hợp để cập nhật ánh xạ địa chỉ.
4. Không đồng thời thay đổi thuộc tính hoặc provider nếu không cần thiết cho việc refactor.
5. Chạy plan và xác nhận công cụ không đề xuất tạo mới hoặc xóa tài nguyên ngoài dự kiến.
6. Lưu lại kế hoạch và thực hiện trong quy trình có kiểm soát.

Ví dụ moved block:

~~~hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.this
}
~~~

Moved block giúp Terraform nhận biết việc đổi địa chỉ trong quá trình refactor. Cú pháp và khả năng sử dụng cần phù hợp với phiên bản Terraform của dự án. Với thay đổi state thủ công, cần sao lưu state và tuân theo quy trình khóa, phân quyền của backend.

## 11. Kiểm thử và quản lý phiên bản module

Module dùng chung có thể ảnh hưởng nhiều môi trường, vì vậy cần được kiểm tra trước khi phát hành:

- Format và validate cấu hình.
- Kiểm tra miền giá trị và validation của input.
- Chạy plan với các bộ đầu vào đại diện cho môi trường.
- Kiểm tra policy như mã hóa, tag, quyền truy cập và public exposure.
- Thử triển khai trong môi trường tạm hoặc môi trường kiểm thử khi phù hợp.
- Xác minh output, phụ thuộc và hành vi khi cập nhật hoặc hủy tài nguyên.

Với module được chia sẻ qua registry hoặc Git, nên phát hành phiên bản có chủ đích. Thay đổi giao diện input/output, mặc định hoặc hành vi vòng đời có thể là thay đổi không tương thích. Cần ghi chú nâng cấp, quy tắc tương thích và cách chuyển đổi cho bên sử dụng.

Khi gọi module từ registry, cố định version phù hợp. Khi lấy module từ Git, ưu tiên tag hoặc commit cụ thể cho quy trình cần tái lập. Không nên để môi trường sản xuất tự động lấy nhánh đang thay đổi liên tục.

## 12. Ví dụ thiết kế ranh giới cho ứng dụng web

Một ứng dụng web có thể dùng ba module:

1. **Network module:** tạo VPC, subnet riêng, route và các liên kết mạng nền tảng. Nhóm nền tảng sở hữu và thay đổi theo kế hoạch mạng.
2. **Storage module:** tạo bucket lưu log, bật mã hóa, versioning và lifecycle. Nhóm ứng dụng hoặc nhóm dữ liệu chịu trách nhiệm về retention.
3. **Application module:** tạo máy chủ hoặc nhóm máy, gắn subnet, role và cấu hình dịch vụ. Nhóm ứng dụng cập nhật theo phiên bản phát hành.

Root module ghép ba module bằng các output và input. Nếu VPC dùng chung cho nhiều ứng dụng, network module có thể được triển khai trong một root module và state riêng. Các ứng dụng nhận subnet ID qua giao diện đã thống nhất. Nếu mạng chỉ phục vụ một ứng dụng nhỏ và có cùng vòng đời, có thể giữ network module trong cùng root module với ứng dụng.

Quyết định phụ thuộc vào quyền sở hữu và vòng đời thực tế. Cùng một module tái sử dụng có thể được gọi trong nhiều root module, nhưng mỗi lần gọi vẫn tạo ra các instance tài nguyên thuộc state của root module tương ứng. Cần tránh dùng cùng một tài nguyên thực tế trong nhiều state khác nhau.

## 13. Nguyên tắc thiết kế ranh giới module

- Đóng gói theo năng lực hạ tầng và trách nhiệm rõ ràng.
- Giữ các tài nguyên có mức gắn kết cao và vòng đời tương tự trong cùng module.
- Hạn chế phụ thuộc giữa module; ưu tiên giao diện input/output nhỏ và ổn định.
- Thiết kế hướng phụ thuộc một chiều từ nền tảng đến workload.
- Phân biệt module với state; quyết định state boundary theo chủ sở hữu, quyền và vòng đời.
- Chỉ có một nguồn quản lý chính cho mỗi tài nguyên thực tế.
- Không tạo abstraction nếu nó không làm cấu hình dễ hiểu hoặc dễ dùng lại hơn.
- Khi refactor địa chỉ resource, bảo toàn ánh xạ state và kiểm tra plan.
- Kiểm thử module dùng chung và quản lý phiên bản trước khi phát hành.

Ranh giới module tốt giúp nhóm biết tài nguyên nào được quản lý cùng nhau, ai chịu trách nhiệm cho vòng đời và các thành phần trao đổi dữ liệu qua giao diện nào. Khi trách nhiệm, phụ thuộc và state được phân định rõ, cấu hình có thể được tái sử dụng mà vẫn dễ thay đổi, kiểm thử và vận hành.
