# Ưu tiên ghép các thành phần nhỏ có trách nhiệm cụ thể

Một hệ thống hạ tầng thường được tạo từ nhiều phần có chức năng khác nhau: mạng, bảo mật, máy chủ ứng dụng, cơ sở dữ liệu, cân bằng tải, DNS và giám sát. Khi viết Infrastructure as Code (IaC), nhóm có thể đặt tất cả tài nguyên vào một cấu hình lớn hoặc chia chúng thành những thành phần nhỏ hơn rồi ghép lại thành môi trường hoàn chỉnh.

Cách ghép các thành phần nhỏ (composition) giúp tái sử dụng cấu hình, giới hạn phạm vi thay đổi và làm rõ trách nhiệm của từng phần. Tuy nhiên, chia nhỏ không có nghĩa là tách mọi resource thành một module riêng. Một thành phần nên gom những tài nguyên có quan hệ chặt chẽ, cùng phục vụ một mục đích và thường được thay đổi hoặc quản lý cùng nhau.

Bài học này trình bày cách chọn ranh giới module, thiết kế hợp đồng đầu vào/đầu ra và ghép các thành phần thành một hệ thống có thể hiểu, kiểm thử và vận hành.

## 1. Composition trong IaC là gì?

Composition là cách xây dựng một cấu hình hoàn chỉnh bằng cách kết hợp nhiều thành phần có trách nhiệm rõ ràng. Mỗi thành phần đóng gói một phần chức năng, nhận các giá trị đầu vào cần thiết và cung cấp đầu ra cho thành phần khác.

Ví dụ, một môi trường web có thể được cấu thành từ:

- Thành phần network tạo VPC, subnet và định tuyến.
- Thành phần security tạo các nhóm bảo mật và quy tắc truy cập.
- Thành phần database tạo dịch vụ dữ liệu và cấu hình sao lưu.
- Thành phần application tạo nhóm máy chủ hoặc workload ứng dụng.
- Thành phần edge tạo load balancer và cấu hình điểm truy cập.
- Thành phần observability cấu hình log, metric và cảnh báo.

Một root module hoặc lớp điều phối có nhiệm vụ ghép các thành phần này bằng cách truyền output của thành phần này thành input của thành phần khác.

~~~mermaid
flowchart TD
    ROOT["Root module / môi trường"] --> NET["Network module"]
    ROOT --> SEC["Security module"]
    ROOT --> DB["Database module"]
    ROOT --> APP["Application module"]
    ROOT --> EDGE["Edge / Load balancer module"]
    NET --> SEC
    NET --> DB
    NET --> APP
    SEC --> DB
    SEC --> APP
    DB --> APP
    APP --> EDGE
~~~

Sơ đồ mô tả quan hệ khái quát. Các module không nhất thiết phụ thuộc trực tiếp vào nhau qua mọi cặp. Root module truyền các giá trị cần thiết và để công cụ xác định thứ tự từ những tham chiếu đó.

Composition có ba lợi ích chính:

1. **Tái sử dụng:** cùng một thành phần có thể được dùng ở nhiều môi trường hoặc dự án với đầu vào khác nhau.
2. **Giới hạn phạm vi thay đổi:** thay đổi cấu hình mạng có thể được xem xét riêng với thay đổi triển khai ứng dụng.
3. **Làm rõ trách nhiệm:** người đọc biết phần nào sở hữu resource, chính sách và vòng đời của từng nhóm chức năng.

## 2. Một thành phần nên có một trách nhiệm cụ thể

Nguyên tắc một trách nhiệm (single responsibility) khuyến khích mỗi module tập trung vào một mục đích chính và có một nhóm lý do thay đổi tương đối thống nhất.

Ví dụ, module network có thể chịu trách nhiệm tạo mạng, subnet và route table. Các tài nguyên này cùng hình thành một miền mạng và thường được thiết kế, kiểm thử, vận hành cùng nhau. Nếu module network đồng thời tạo database, triển khai ứng dụng và cấu hình dashboard, nó có quá nhiều lý do thay đổi.

Một module có trách nhiệm rõ ràng thường có các đặc điểm:

- Có mục đích dễ diễn đạt bằng một câu.
- Nhóm resource bên trong cùng phục vụ mục đích đó.
- Có đầu vào và đầu ra đủ rõ để thành phần khác sử dụng.
- Không quản lý những thuộc tính thuộc quyền sở hữu của module khác.
- Có vòng đời và ranh giới thay đổi có thể giải thích.
- Có thể kiểm thử bằng cách cung cấp các đầu vào xác định và kiểm tra đầu ra.

Một trách nhiệm không đồng nghĩa với đúng một resource. Module network có thể chứa VPC, subnet, route table và association vì chúng cùng tạo thành một đơn vị mạng. Tách từng resource thành module riêng có thể làm người dùng phải truyền quá nhiều ID và khiến cấu hình khó đọc hơn.

## 3. Chọn ranh giới module theo cohesion và coupling

Hai khái niệm hữu ích khi thiết kế thành phần là **cohesion** (mức độ gắn kết nội bộ) và **coupling** (mức độ phụ thuộc giữa các thành phần).

**Cohesion cao** nghĩa là các resource trong cùng module có quan hệ chức năng rõ ràng và cùng phục vụ một mục đích. Ví dụ, VPC, subnet và route table có mức gắn kết cao khi module chịu trách nhiệm xây dựng một mạng ứng dụng.

**Coupling thấp** nghĩa là các module cần ít hiểu biết về chi tiết nội bộ của nhau. Module application chỉ cần nhận danh sách subnet, security group ID và endpoint database. Nó không cần biết module network đặt tên từng route table ra sao hoặc tạo subnet bằng bao nhiêu resource nội bộ.

| Dấu hiệu | Thiết kế có cohesion cao, coupling thấp | Thiết kế có cohesion thấp hoặc coupling cao |
|---|---|---|
| Trách nhiệm | Các resource cùng phục vụ một mục đích | Một module gom nhiều chức năng không liên quan |
| Giao tiếp | Dùng input/output rõ ràng | Truy cập hoặc giả định chi tiết nội bộ |
| Thay đổi | Một thay đổi thường nằm trong một thành phần | Thay đổi nhỏ kéo theo sửa nhiều module |
| Tái sử dụng | Có thể dùng lại với đầu vào khác | Bị gắn cứng vào một môi trường cụ thể |
| Kiểm thử | Có thể kiểm thử từng thành phần | Phải dựng toàn bộ hệ thống mới kiểm tra được một phần |

Không có công thức cố định để xác định số lượng resource hoặc dòng mã trong một module. Ranh giới tốt là ranh giới giúp nhóm hiểu quyền sở hữu, thay đổi và vận hành thành phần đó.

## 4. Tránh hai thái cực: module khổng lồ và module quá vụn

### Module khổng lồ (god module)

Một module khổng lồ có thể tạo mạng, database, máy chủ, DNS, quyền truy cập và dashboard trong cùng một khối. Ban đầu cách này có vẻ tiện vì người dùng chỉ cần gọi một module. Nhưng theo thời gian, các chức năng có vòng đời khác nhau bị buộc chung.

Ví dụ:

- Nhóm mạng muốn thay đổi CIDR nhưng không muốn chạm tới database.
- Nhóm ứng dụng muốn nâng image mà không thay đổi chính sách mạng.
- Nhóm dữ liệu muốn nâng cấp database theo cửa sổ bảo trì riêng.
- Nhóm bảo mật cần rà soát rule độc lập với triển khai ứng dụng.

Nếu tất cả nằm trong một module, mỗi thay đổi có thể làm plan lớn và khó review. Module cũng khó tái sử dụng vì phải hỗ trợ nhiều tổ hợp tùy chọn.

### Module quá vụn (over-fragmentation)

Ở thái cực còn lại, mỗi resource được đóng gói thành một module riêng. Người dùng phải gọi nhiều module, truyền nhiều ID và duy trì các mối liên kết nhỏ lẻ.

Ví dụ, module chỉ tạo một subnet nhưng không có lý do tái sử dụng hoặc chính sách riêng có thể khiến cấu hình root dài hơn mà không tăng tính rõ ràng. Một thay đổi tạo subnet có thể phải sửa đồng thời module subnet, module route association và module network root.

### Cân bằng theo mục đích

Nên nhóm các resource có quan hệ chức năng và vòng đời gần nhau. Tách khi một nhóm có trách nhiệm, quyền sở hữu, nhịp thay đổi hoặc yêu cầu kiểm soát khác biệt rõ ràng.

Một số câu hỏi giúp quyết định:

- Các resource này có luôn được tạo và thay đổi cùng nhau không?
- Có nhóm hoặc vai trò vận hành riêng chịu trách nhiệm cho chúng không?
- Thành phần khác có thể dùng phần này mà không cần dùng toàn bộ phần còn lại không?
- Input/output có thể diễn đạt ngắn gọn và ổn định không?
- Tách ra có làm giảm phạm vi thay đổi hoặc tăng khả năng kiểm thử không?
- Chi phí truyền dữ liệu và điều phối giữa các module có lớn hơn lợi ích không?

## 5. Thiết kế hợp đồng giữa các module

Module giao tiếp với nhau qua **interface** hay hợp đồng: tập hợp input mà module yêu cầu và output mà module cung cấp.

Một hợp đồng tốt cần:

- Đặt tên input/output theo ý nghĩa nghiệp vụ hoặc hạ tầng.
- Chỉ yêu cầu đầu vào thật sự cần thiết.
- Xác định kiểu dữ liệu, giá trị mặc định và ràng buộc hợp lệ.
- Không yêu cầu người gọi biết resource nội bộ.
- Tránh xuất dữ liệu nhạy cảm nếu không cần thiết.
- Giữ giao diện ổn định khi thay đổi cách triển khai bên trong.

Ví dụ, module network có thể nhận CIDR và số lượng subnet, sau đó xuất VPC ID cùng danh sách subnet ID. Module application chỉ cần dùng các output đó.

~~~hcl
module "network" {
  source = "./modules/network"

  name                = var.environment_name
  vpc_cidr            = var.vpc_cidr
  application_subnets = var.application_subnet_cidrs
  database_subnets    = var.database_subnet_cidrs
}

module "application" {
  source = "./modules/application"

  name              = var.environment_name
  subnet_ids        = module.network.application_subnet_ids
  security_group_id = module.application_security.security_group_id
  image_id          = var.application_image_id
}
~~~

Ví dụ minh họa cách ghép module. Module network có thể thay đổi số resource nội bộ hoặc cách tạo subnet mà không buộc module application biết chi tiết đó, miễn là output contract vẫn được giữ ổn định.

### Input nên mô tả ý định

Thay vì yêu cầu module application nhận một tên resource nội bộ như aws_subnet.private_a, hãy truyền danh sách subnet ID có ý nghĩa rõ ràng. Người gọi chỉ cần biết ứng dụng sẽ chạy ở những subnet nào.

Một input có thể được kiểm tra bằng kiểu dữ liệu và validation:

~~~hcl
variable "application_subnet_ids" {
  description = "Danh sách subnet dùng cho workload ứng dụng"
  type        = list(string)

  validation {
    condition     = length(var.application_subnet_ids) > 0
    error_message = "Cần cung cấp ít nhất một subnet ứng dụng."
  }
}
~~~

Validation nên kiểm tra điều kiện thuộc phạm vi module có thể xác nhận. Không nên lặp lại mọi chính sách của toàn hệ thống trong từng module con.

### Output chỉ công khai điều cần thiết

Output giúp module khác sử dụng kết quả. Không nên xuất toàn bộ thuộc tính của resource chỉ vì có thể xuất. Giao diện càng rộng, module gọi càng dễ phụ thuộc vào chi tiết triển khai.

~~~hcl
output "application_subnet_ids" {
  description = "Các subnet dành cho workload ứng dụng"
  value       = aws_subnet.application[*].id
}

output "vpc_id" {
  description = "ID của mạng ảo"
  value       = aws_vpc.this.id
}
~~~

Nếu output chứa dữ liệu nhạy cảm, cần xem xét kỹ nơi nó được hiển thị và lưu trong state. Đánh dấu output là sensitive chỉ hỗ trợ che một số cách hiển thị; giá trị vẫn có thể tồn tại trong state.

## 6. Root module là nơi ghép các thành phần

Root module thường đóng vai trò composition root: nơi khai báo các module con, truyền đầu vào và kết nối output. Nó mô tả cấu trúc môi trường cụ thể, trong khi module con đóng gói cách tạo từng năng lực hạ tầng.

Ví dụ cấu trúc thư mục:

~~~text
infrastructure/
  environments/
    development/
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
    production/
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    security-group/
      main.tf
      variables.tf
      outputs.tf
    database/
      main.tf
      variables.tf
      outputs.tf
    application/
      main.tf
      variables.tf
      outputs.tf
    load-balancer/
      main.tf
      variables.tf
      outputs.tf
~~~

Trong cấu trúc này:

- modules/ chứa các thành phần có thể tái sử dụng.
- environments/development/ và environments/production/ là root module cho từng môi trường.
- Root module chọn module nào được dùng và cung cấp giá trị khác nhau theo môi trường.
- Mỗi root module có thể có backend/state riêng theo quyết định kiến trúc.

Không phải mọi dự án đều cần đúng cấu trúc này. Dự án nhỏ có thể chỉ cần một root module và vài module con. Điều quan trọng là phân biệt cấu hình tái sử dụng với cấu hình điều phối một môi trường cụ thể.

## 7. Ghép module để tạo đồ thị phụ thuộc

Khi output của module này được truyền vào input của module khác, công cụ có thể suy ra dependency giữa các module.

Ví dụ một root module có thể kết nối network, security, database, application và load balancer:

~~~hcl
module "network" {
  source = "../../modules/network"

  vpc_cidr            = var.vpc_cidr
  application_subnets = var.application_subnets
  database_subnets    = var.database_subnets
}

module "edge_security" {
  source = "../../modules/security-group"

  vpc_id = module.network.vpc_id
  role   = "edge"
}

module "application_security" {
  source = "../../modules/security-group"

  vpc_id       = module.network.vpc_id
  role         = "application"
  source_sg_id = module.edge_security.security_group_id
}

module "database_security" {
  source = "../../modules/security-group"

  vpc_id       = module.network.vpc_id
  role         = "database"
  source_sg_id = module.application_security.security_group_id
}

module "database" {
  source = "../../modules/database"

  subnet_ids         = module.network.database_subnet_ids
  security_group_id = module.database_security.security_group_id
}

module "application" {
  source = "../../modules/application"

  subnet_ids        = module.network.application_subnet_ids
  security_group_id = module.application_security.security_group_id
  database_endpoint = module.database.endpoint
  image_id          = var.application_image_id
}

module "load_balancer" {
  source = "../../modules/load-balancer"

  public_subnet_ids = module.network.public_subnet_ids
  security_group_id = module.edge_security.security_group_id
  target_ids        = module.application.instance_ids
}
~~~

Các output/input tạo ra quan hệ phụ thuộc. Ví dụ, module application cần network, security và database; load balancer cần network, edge security và các instance của application.

~~~mermaid
flowchart TD
    N["network"] --> ES["edge security"]
    N --> AS["application security"]
    ES --> AS
    N --> DS["database security"]
    AS --> DS
    N --> DB["database"]
    DS --> DB
    N --> APP["application"]
    AS --> APP
    DB --> APP
    N --> LB["load balancer"]
    ES --> LB
    APP --> LB
~~~

Ví dụ trên minh họa hợp đồng và đồ thị ở cấp module, không phải một bộ mã hoàn chỉnh có thể áp dụng nguyên trạng. Tên output và cách tạo resource phải khớp với interface thực tế của từng module.

## 8. Ranh giới module không đồng nghĩa với ranh giới state

Một hiểu lầm thường gặp là mỗi module phải có state riêng. Trong Terraform, các module con thường cùng nằm trong một root module và được quản lý trong cùng một state. Module là ranh giới tổ chức và tái sử dụng mã; state là ranh giới quản lý vòng đời và trạng thái của một lần triển khai.

Tách state là một quyết định kiến trúc riêng. Có thể cần tách khi:

- Hai miền hạ tầng có chủ sở hữu hoặc quyền truy cập khác nhau.
- Các phần có vòng đời và tần suất thay đổi rất khác nhau.
- Một phần cần được triển khai độc lập.
- Quy mô state hoặc phạm vi ảnh hưởng quá lớn.
- Chính sách bảo mật yêu cầu cô lập dữ liệu trạng thái.

Tách state cũng tạo thêm công việc: phải truyền dữ liệu giữa state, quản lý thứ tự triển khai, xử lý output từ xa, kiểm soát version và phục hồi nhiều state khi có sự cố.

Không nên tách state chỉ vì đã tạo thêm module. Một mạng, security group và máy chủ có thể nằm trong cùng một root module nếu nhóm muốn quản lý chúng như một đơn vị thay đổi. Ngược lại, database có thể ở state riêng khi có nhóm sở hữu và chính sách vòng đời độc lập.

## 9. Quản lý dependency và tránh vòng phụ thuộc giữa module

Một module không nên cần output của module khác trong khi module đó lại cần output ngược lại. Quan hệ vòng khiến công cụ không thể xác định thứ tự hợp lệ.

Ví dụ, module application cần địa chỉ load balancer để cấu hình callback; đồng thời module load balancer cần output từ application để đăng ký target. Nếu cả hai module trực tiếp tham chiếu nhau, có thể hình thành chu trình.

Các cách thiết kế lại:

1. Xác định giá trị nào thực sự cần biết trước.
2. Tách một hợp đồng hoặc tài nguyên dùng chung thành module độc lập.
3. Dùng endpoint ổn định được tạo ở một lớp riêng nếu kiến trúc cho phép.
4. Truyền giá trị qua input từ root module hoặc một hệ thống cấu hình đã xác định.
5. Tách quy trình thành giai đoạn khi quan hệ thực sự cần dữ liệu được tạo ở giai đoạn trước.

Không nên thêm depends_on ở cấp module để che một quan hệ vòng. Cần thay đổi cấu trúc hợp đồng hoặc vòng đời để dependency trở thành một chiều.

## 10. Chia sẻ cấu hình mà không chia sẻ trách nhiệm sở hữu

Tái sử dụng module không có nghĩa nhiều root module hoặc công cụ cùng sở hữu một resource.

Ví dụ, module security-group có thể được gọi ở development và production. Mỗi lần gọi tạo một nhóm bảo mật riêng với input riêng. Hai môi trường dùng chung mã nhưng không chia sẻ state hoặc cùng sửa một resource.

Cần phân biệt:

- **Chia sẻ mã:** nhiều nơi sử dụng cùng module hoặc thư viện cấu hình.
- **Chia sẻ dữ liệu đầu vào:** nhiều module nhận cùng một giá trị như VPC ID hoặc image digest.
- **Chia sẻ resource:** nhiều thành phần cùng tham chiếu tới một tài nguyên đã tồn tại.
- **Chia sẻ state:** nhiều người hoặc pipeline truy cập cùng dữ liệu trạng thái.

Chia sẻ mã thường giúp chuẩn hóa. Chia sẻ resource cần hợp đồng rõ ràng. Chia sẻ state cần kiểm soát quyền và khóa đồng thời. Tránh để hai module độc lập cùng khai báo quản lý một resource vì có thể gây xung đột và drift.

## 11. Tái sử dụng theo môi trường

Một module có thể được dùng ở nhiều môi trường với đầu vào khác nhau. Cấu trúc hạ tầng có thể giống nhau nhưng quy mô, chính sách và cấu hình vận hành khác biệt.

| Thuộc tính | Development | Production |
|---|---|---|
| Số máy ứng dụng | Ít bản sao | Nhiều bản sao theo năng lực tải |
| Kích thước máy | Nhỏ | Theo yêu cầu hiệu năng |
| Sao lưu database | Theo lịch phù hợp thử nghiệm | Chính sách chặt chẽ và kiểm tra phục hồi |
| Truy cập quản trị | Nhóm phát triển được cấp quyền | Giới hạn theo vai trò vận hành |
| Quan sát | Đủ để phát hiện lỗi phát triển | Metrics, log, alert và lưu giữ theo chính sách |

Root module có thể truyền các giá trị khác nhau vào cùng module:

~~~hcl
module "application" {
  source = "../../modules/application"

  environment   = var.environment
  subnet_ids    = module.network.application_subnet_ids
  instance_type = var.application_instance_type
  min_replicas  = var.application_min_replicas
}
~~~

Mục tiêu là dùng chung quy tắc triển khai, đồng thời thể hiện khác biệt có chủ đích trong cấu hình môi trường. Không nên sao chép toàn bộ module cho mỗi môi trường rồi chỉnh sửa riêng vì các bản sao có thể dần lệch nhau.

## 12. Phiên bản và tương thích của module dùng chung

Khi module được nhiều nhóm hoặc repository sử dụng, thay đổi interface có thể ảnh hưởng tới nhiều nơi. Cần quản lý version và tương thích.

Một cách thực hành:

- Ghi rõ input/output và ví dụ sử dụng.
- Dùng semantic versioning hoặc quy ước phiên bản tương đương.
- Giữ thay đổi tương thích trong bản cập nhật nhỏ nếu có thể.
- Thông báo khi đổi tên input/output hoặc thay đổi mặc định có tác động.
- Viết hướng dẫn nâng cấp khi loại bỏ hoặc đổi hành vi cũ.
- Kiểm thử module độc lập và kiểm thử tích hợp ở root module.
- Khóa phiên bản module đã được kiểm thử trong môi trường quan trọng.

Ví dụ tham chiếu module registry với phiên bản cụ thể:

~~~hcl
module "network" {
  source  = "example-org/network/cloud"
  version = "2.4.1"

  vpc_cidr = var.vpc_cidr
}
~~~

Nếu module được lấy từ Git, nên tham chiếu một release hoặc commit bất biến theo quy ước của nhóm. Một nhánh phát triển có thể thay đổi mà không cần cập nhật mã gọi module, khiến lần khởi tạo sau tải nội dung khác.

## 13. Kiểm thử thành phần và kiểm thử tích hợp

Module có thể được kiểm tra độc lập trước khi ghép vào môi trường lớn.

**Kiểm thử module** tập trung vào hợp đồng và hành vi riêng:

- Input hợp lệ có tạo ra output đúng định dạng không?
- Input thiếu hoặc không hợp lệ có tạo thông báo lỗi rõ ràng không?
- Resource được tạo với các thuộc tính bắt buộc không?
- Output có vô tình công khai secret không?
- Module có tạo thêm tài nguyên ngoài trách nhiệm đã mô tả không?

**Kiểm thử tích hợp** xác minh các module hoạt động cùng nhau:

- Output network có thể được module application sử dụng không?
- Security rule có cho phép đúng luồng kết nối không?
- Application có kết nối được database không?
- Load balancer có nhận được các target khỏe mạnh không?
- Các module có tạo dependency cycle hoặc hành động thay thế ngoài dự kiến không?

Có thể dùng validate, plan, test framework của công cụ, policy check và môi trường thử nghiệm. Kiểm thử module riêng không thay thế kiểm thử tích hợp vì lỗi có thể xuất hiện ở ranh giới giữa các module.

## 14. Những sai lầm thường gặp

**“Module càng nhỏ càng tốt.”** Module quá vụn làm tăng số interface và dependency. Kích thước nên dựa trên trách nhiệm và mức gắn kết.

**“Một module phải tạo đúng một resource.”** Một module có thể quản lý nhiều resource nếu chúng cùng phục vụ một năng lực và có vòng đời gần nhau.

**“Module dùng chung thì state cũng phải dùng chung.”** Chia sẻ mã và chia sẻ state là hai quyết định khác nhau. Nhiều root module có thể dùng cùng mã module nhưng quản lý state độc lập.

**“Root module chỉ là nơi gọi module.”** Root module còn mô tả cách ghép thành phần cho một môi trường, truyền cấu hình và thể hiện dependency ở cấp hệ thống.

**“Có output là có thể xuất mọi thuộc tính.”** Output quá rộng khiến module gọi phụ thuộc vào chi tiết nội bộ và làm interface khó thay đổi.

**“Dùng chung module nghĩa là mọi môi trường giống nhau.”** Môi trường có thể dùng chung cấu trúc nhưng nhận các giá trị đầu vào khác nhau theo chính sách.

**“Thêm depends_on sẽ giải quyết mọi vấn đề thứ tự.”** Dependency tường minh không thay thế thiết kế interface đúng và không giải quyết được mọi vấn đề readiness hoặc chu trình.

**“Thay đổi nội bộ module luôn an toàn.”** Thay đổi cách triển khai có thể làm thay thế resource, đổi output hoặc ảnh hưởng state. Cần kiểm tra plan ở root module sử dụng nó.

## 15. Ví dụ tổng hợp: ghép các module cho một dịch vụ web

Giả sử nhóm xây dựng dịch vụ web có ba môi trường development, staging và production. Nhóm muốn chuẩn hóa mạng, bảo mật, database, ứng dụng và điểm truy cập.

Thiết kế các thành phần:

- **Network:** tạo VPC, subnet ứng dụng, subnet database và định tuyến.
- **Security:** tạo các nhóm bảo mật theo vai trò, chỉ cho phép luồng kết nối cần thiết.
- **Database:** tạo database, cấu hình backup và xuất endpoint cùng thông tin kết nối không nhạy cảm.
- **Application:** tạo workload ứng dụng, nhận subnet, security group, image và database endpoint.
- **Load balancer:** tạo điểm truy cập và đăng ký target từ module application.

Root module chịu trách nhiệm kết nối các output và input. Development có thể dùng ít bản sao, database nhỏ và thời gian lưu log ngắn hơn; production có thể dùng nhiều bản sao, backup chặt chẽ và quyền truy cập giới hạn.

Khi nhóm muốn đổi image ứng dụng:

1. Chỉ cập nhật đầu vào image của module application.
2. Tạo plan ở root module production.
3. Kiểm tra resource application có bị thay thế không và load balancer có bị ảnh hưởng không.
4. Xác minh database, network và security không có thay đổi ngoài dự kiến.
5. Review, apply và kiểm tra health check.
6. Lưu lại phiên bản module, image digest và kết quả triển khai.

Khi nhóm muốn đổi CIDR mạng, thay đổi nằm ở module network nhưng có thể ảnh hưởng nhiều module downstream. Plan cần được xem xét trên toàn root module vì subnet ID, route và kết nối của ứng dụng/database có thể bị thay đổi hoặc thay thế.

Ví dụ cho thấy module giúp giới hạn trách nhiệm trong mã, nhưng không làm biến mất dependency ở cấp hệ thống. Root module vẫn cần thể hiện và kiểm soát tác động tổng thể.

## 16. Checklist trước khi tạo hoặc thay đổi module

Trước khi đóng gói một nhóm resource thành module, hãy trả lời:

- Module giải quyết một mục đích cụ thể nào?
- Các resource bên trong có cohesion đủ cao không?
- Có resource nào thuộc trách nhiệm của nhóm khác không?
- Input có diễn đạt ý định và tránh lộ chi tiết nội bộ không?
- Output có tối thiểu và đủ cho thành phần gọi không?
- Có thể dùng module ở môi trường khác chỉ bằng cách thay input không?
- Dependency có được thể hiện qua output/input rõ ràng không?
- Có nguy cơ dependency cycle không?
- Vòng đời module có phù hợp với resource và state không?
- Có cần versioning và hướng dẫn nâng cấp không?
- Có kiểm thử module riêng và kiểm thử tích hợp không?
- Plan ở root module có thay thế hoặc xóa resource ngoài dự kiến không?

Ưu tiên ghép các thành phần nhỏ có trách nhiệm cụ thể giúp cấu hình IaC dễ hiểu và tái sử dụng. Hãy nhóm những resource có mục đích, quyền sở hữu và vòng đời gần nhau; công khai hợp đồng input/output vừa đủ; dùng root module để kết nối thành phần; và kiểm tra tác động ở cấp toàn hệ thống trước khi áp dụng thay đổi.

