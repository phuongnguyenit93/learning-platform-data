# Hiểu thực thi song song và các giới hạn do API hoặc phụ thuộc

**Chương: Đồ thị phụ thuộc**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi một cấu hình có nhiều tài nguyên, Terraform cần xác định thao tác nào phải chờ thao tác nào và thao tác nào có thể chạy đồng thời. Cơ chế này ảnh hưởng trực tiếp đến thời gian triển khai, mức sử dụng API, khả năng phục hồi khi có lỗi và độ an toàn của thay đổi.

Terraform dùng đồ thị phụ thuộc để sắp xếp các thao tác. Những node đã thỏa mãn các quan hệ phụ thuộc có thể được xử lý song song, trong giới hạn concurrency của lần chạy. Tuy nhiên, số thao tác độc lập không phải giới hạn duy nhất: API của nhà cung cấp có quota, provider có cơ chế retry và thời gian chờ riêng, còn một số phụ thuộc buộc Terraform phải tuần tự hóa công việc. Hiểu các giới hạn này giúp chọn mức song song phù hợp và thiết kế cấu hình có thể dự đoán.

## 1. Đồ thị phụ thuộc điều khiển thứ tự thực thi

Terraform xây dựng đồ thị có hướng không chu trình (Directed Acyclic Graph, DAG) từ cấu hình và các quan hệ giữa tài nguyên. Mỗi node đại diện cho một đối tượng hoặc một thao tác trong quá trình đánh giá và thay đổi cấu hình. Một cạnh thể hiện quan hệ phụ thuộc: nếu B cần A, Terraform phải hoàn thành thao tác cần thiết với A trước khi thực hiện thao tác phụ thuộc ở B.

Ví dụ một ứng dụng cần VPC, hai subnet và hai máy ảo:

~~~text
                 VPC
                /   \
          Subnet A   Subnet B
              |         |
          Instance A Instance B
~~~

Terraform phải tạo VPC trước hai subnet. Sau khi VPC sẵn sàng, hai subnet có thể được tạo đồng thời vì chúng không phụ thuộc lẫn nhau. Khi từng subnet sẵn sàng, máy ảo tương ứng có thể được tạo. Hai nhánh có thể tiến triển song song nếu không có giới hạn khác.

Đồ thị phụ thuộc không dựa trên thứ tự các block xuất hiện trong file .tf. Việc đặt resource A trước resource B trong văn bản không có nghĩa Terraform sẽ thực hiện A trước B. Terraform xác định quan hệ từ tham chiếu thuộc tính, depends_on, module và các ràng buộc khác rồi lên lịch dựa trên đồ thị.

## 2. Phụ thuộc ngầm được suy ra từ tham chiếu

Khi một resource sử dụng thuộc tính của resource khác, Terraform tự tạo phụ thuộc ngầm. Đây là cách ưu tiên vì quan hệ dữ liệu được thể hiện trực tiếp trong biểu thức.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"
}

resource "aws_subnet" "a" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}

resource "aws_subnet" "b" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.2.0/24"
}
~~~

Hai subnet tham chiếu aws_vpc.main.id, nên cả hai phụ thuộc vào VPC. Terraform không cần depends_on bổ sung cho quan hệ này. Khi VPC được tạo và ID có sẵn, hai subnet trở thành những thao tác có thể chạy song song.

Tham chiếu trực tiếp thể hiện cả thứ tự và dữ liệu cần truyền. Terraform biết subnet cần ID của VPC nào, đồng thời biết không thể hoàn thành subnet trước khi ID đó được xác định.

## 3. Nhận diện công việc có thể chạy song song

Các node không có quan hệ phụ thuộc trực tiếp hoặc gián tiếp với nhau có thể đủ điều kiện chạy đồng thời. Trong thực tế, Terraform có thể xử lý nhiều nhóm thao tác cùng lúc:

- Tạo các subnet độc lập sau khi VPC đã sẵn sàng.
- Tạo nhiều security group độc lập khi các đầu vào của chúng đã có.
- Đọc nhiều data source độc lập trong quá trình plan.
- Triển khai các module không phụ thuộc lẫn nhau.
- Xóa các tài nguyên độc lập khi thứ tự phụ thuộc cho phép.

Ví dụ, hai resource subnet ở phần trước cùng chờ VPC nhưng không chờ nhau. Khi VPC hoàn tất, Terraform có thể gửi thao tác tạo cả hai subnet trong cùng giai đoạn thực thi. Nếu một subnet mất nhiều thời gian hơn, nhánh còn lại vẫn có thể tiếp tục.

Khả năng song song là cơ hội để rút ngắn thời gian triển khai, không phải cam kết mọi thao tác độc lập sẽ bắt đầu đúng cùng một thời điểm. Terraform còn phải tuân thủ giới hạn parallelism, trạng thái của từng node, provider operation, API quota và tài nguyên của máy chạy.

## 4. Ví dụ về một nhánh phụ thuộc và hai nhánh song song

Ví dụ sau tạo một VPC, hai subnet và hai EC2 instance:

~~~hcl
variable "ami_id" {
  description = "Approved AMI ID for the application"
  type        = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_vpc" "application" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "a" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.70.1.0/24"
}

resource "aws_subnet" "b" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.70.2.0/24"
}

resource "aws_instance" "a" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.a.id
}

resource "aws_instance" "b" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.b.id
}
~~~

Đồ thị logic của ví dụ:

1. Terraform tạo VPC.
2. Sau khi VPC sẵn sàng, subnet A và subnet B có thể được tạo song song.
3. Khi subnet A sẵn sàng, instance A có thể được tạo; khi subnet B sẵn sàng, instance B có thể được tạo.

Thời gian hoàn thành phụ thuộc vào nhánh chậm hơn, mức song song cho phép và thời gian API xử lý. Việc tăng số node độc lập không làm giảm thời gian của một thao tác đơn lẻ đang bị giới hạn bởi API.

## 5. Điều chỉnh mức song song bằng -parallelism

Terraform có tùy chọn dòng lệnh **-parallelism=n** để giới hạn số thao tác đồng thời khi đi qua đồ thị. Giá trị mặc định là **10**. Tùy chọn này thường được dùng với plan, apply và destroy.

Ví dụ:

~~~bash
terraform plan -parallelism=5
terraform apply -parallelism=5
terraform destroy -parallelism=2
~~~

Với **-parallelism=5**, Terraform giới hạn tối đa năm thao tác đồ thị được xử lý đồng thời trong lần chạy đó. Các phụ thuộc vẫn được tôn trọng: nếu một node chưa sẵn sàng do node khác chưa hoàn tất, nó không được chạy chỉ vì còn chỗ trong giới hạn.

Mức song song thấp có thể hữu ích khi:

- API thường trả lỗi throttling hoặc rate limit.
- Tài khoản hoặc region có quota thấp.
- Provider hoặc dịch vụ đích không xử lý tốt nhiều thay đổi cùng lúc.
- Hệ thống cần giảm tải lên control plane trong thời gian bảo trì.

Mức song song cao hơn có thể rút ngắn thời gian khi có nhiều thao tác độc lập và API còn đủ năng lực. Nhưng tăng giá trị không bảo đảm triển khai nhanh hơn: API có thể throttling, provider phải retry, hoặc các thao tác vẫn bị nối tiếp bởi dependency. Hãy điều chỉnh dựa trên kết quả đo và lỗi thực tế.

**-parallelism** là giới hạn ở cấp lần chạy Terraform, không phải bộ giới hạn tốc độ API chính xác. Một thao tác resource có thể gọi API nhiều lần, polling trạng thái hoặc retry. Vì vậy, ngay cả **-parallelism=1** cũng không bảo đảm chỉ có một request API tại một thời điểm.

## 6. Giới hạn API và hiện tượng throttling

Nhà cung cấp cloud và các dịch vụ API thường áp dụng giới hạn theo tài khoản, region, dịch vụ, loại request hoặc khoảng thời gian. Khi nhiều thao tác cùng gọi API, hệ thống có thể:

- Từ chối request vì vượt tốc độ cho phép.
- Trả lỗi throttling, rate exceeded, HTTP 429 hoặc thông báo tương đương.
- Tạm thời không cấp đủ capacity để tạo thêm tài nguyên.
- Trả kết quả chậm do hàng đợi hoặc tải cao.
- Áp dụng quota tổng số tài nguyên, khiến thao tác tạo mới thất bại dù tốc độ request không cao.

Ví dụ, một lần apply có thể tạo nhiều security group, policy, instance và load balancer cùng lúc. Dù các resource độc lập về mặt dependency, API của dịch vụ vẫn có thể giới hạn số thao tác tạo trong một khoảng thời gian.

Cần phân biệt hai loại giới hạn:

| Loại giới hạn | Ý nghĩa | Cách xử lý thường gặp |
|---|---|---|
| Rate limit / throttling | Số request hoặc thao tác trong một khoảng thời gian vượt ngưỡng | Giảm concurrency, dùng retry/backoff của provider, chia nhỏ đợt thay đổi |
| Service quota / capacity | Tổng số tài nguyên hoặc capacity được phép sử dụng đã chạm giới hạn | Kiểm tra quota, dọn tài nguyên không dùng hoặc yêu cầu tăng quota |

Giảm parallelism có thể giảm áp lực request đồng thời, nhưng không giải quyết quota tổng đã hết. Ngược lại, yêu cầu tăng quota không sửa được một dependency cycle hoặc một API đang giới hạn tốc độ request.

## 7. Provider retry, backoff và eventual consistency

Terraform giao các thao tác cụ thể cho provider. Provider gọi API, xử lý phản hồi và có thể chờ dịch vụ hoàn tất một tác vụ bất đồng bộ. Tùy provider và resource, provider có thể triển khai retry, exponential backoff, polling hoặc waiter để xử lý lỗi tạm thời và chờ trạng thái mong muốn.

Không phải mọi lỗi API đều có thể retry an toàn. Lỗi xác thực, cấu hình sai, quyền bị từ chối hoặc quota đã hết thường cần sửa nguyên nhân. Retry liên tục không làm credential hợp lệ hoặc tạo thêm quota.

Một vấn đề khác là **eventual consistency**. Một API có thể báo thao tác tạo đã thành công, nhưng một API đọc khác chưa nhìn thấy đối tượng ngay lập tức. Ví dụ, sau khi tạo policy hoặc quyền IAM, một truy vấn hoặc dịch vụ khác có thể chưa quan sát được thay đổi trong một khoảng thời gian ngắn.

Khi gặp tình huống này:

- Kiểm tra provider có waiter hoặc retry cho resource và data source liên quan không.
- Dùng thuộc tính timeouts nếu resource của provider hỗ trợ và thời gian mặc định không phù hợp.
- Xác minh trạng thái thực tế qua API hoặc công cụ quan sát phù hợp.
- Tránh thêm depends_on chỉ để hy vọng tạo ra khoảng chờ cố định; dependency chỉ điều khiển thứ tự, không bảo đảm hệ thống bên ngoài đã nhất quán.
- Tránh dùng sleep cố định làm giải pháp mặc định nếu provider có cơ chế chờ trạng thái tốt hơn.

Một dependency đúng chỉ bảo đảm thao tác trước được Terraform xem là hoàn tất theo kết quả provider trả về. Nó không tự bảo đảm mọi hệ thống downstream đã đồng bộ hoặc mọi replica đã nhìn thấy thay đổi.

## 8. Dùng depends_on đúng phạm vi

Terraform tự suy ra phần lớn quan hệ phụ thuộc từ tham chiếu. **depends_on** dùng để bổ sung quan hệ phụ thuộc hành vi mà Terraform không thể suy ra trực tiếp từ biểu thức.

Ví dụ, máy ảo cần chờ policy được gắn vào IAM role trước khi khởi tạo workload:

Đoạn cấu hình dưới đây giả định IAM role và instance profile đã được khai báo ở phần khác của module. Tham chiếu instance profile tạo dependency dữ liệu; depends_on bổ sung dependency hành vi với thao tác gắn policy.

~~~hcl
resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.application_policy_arn
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

Instance đã tham chiếu instance profile, nhưng điều đó không nhất thiết thể hiện rằng việc gắn policy phải hoàn tất trước khi instance được tạo. **depends_on** bổ sung yêu cầu thứ tự này.

Không nên thêm depends_on cho mọi resource để “chắc chắn”. Phụ thuộc không cần thiết sẽ giảm số node có thể chạy song song, làm plan/apply lâu hơn và có thể trì hoãn data source đến apply. Với module-level depends_on, phạm vi phụ thuộc có thể rộng: các resource và data source trong module phụ thuộc vào các resource thuộc module được chỉ định. Chỉ dùng khi toàn bộ ranh giới đó thực sự cần chờ.

## 9. Phụ thuộc trong module và data source

### 9.1. Module

Module có thể nhận dữ liệu từ resource hoặc module khác thông qua input variable. Khi một đối số module tham chiếu thuộc tính resource, Terraform suy ra dependency tương ứng.

~~~hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  vpc_id = module.network.vpc_id
}
~~~

Module application cần output vpc_id từ module network, vì vậy Terraform phải hoàn thành phần tạo giá trị output đó trước khi thực hiện các thao tác phụ thuộc trong module application.

Nếu một module cần chờ một module khác vì lý do hành vi mà không có tham chiếu dữ liệu, có thể dùng depends_on trên module block. Tuy nhiên, phụ thuộc module-level thường rộng hơn một tham chiếu resource cụ thể; hãy cân nhắc truyền output cần thiết để mô tả dependency chính xác hơn.

### 9.2. Data source

Data source thường được đọc trong plan khi các đối số truy vấn đã biết. Nếu đối số hoặc dependency liên quan đến resource đang thay đổi, Terraform có thể trì hoãn việc đọc đến apply. Khi đó, kết quả data source và các thuộc tính phụ thuộc có thể hiện là unknown trong plan.

Ví dụ:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.80.0.0/16"
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
~~~

VPC ID chỉ có sau khi provider tạo VPC. Terraform có thể phải chờ thao tác tạo VPC hoàn tất rồi mới truy vấn subnet. Nếu subnet được tạo bởi một bước khác ngoài cấu hình này, cần bảo đảm API đã trả về chúng trước khi data source đọc.

## 10. Dependency cycle và cách xử lý

DAG phải không có chu trình. Nếu A phụ thuộc B, B phụ thuộc C và C lại phụ thuộc A, Terraform không thể tìm ra thứ tự thực thi hợp lệ. Khi đó, plan thường báo lỗi cycle.

Ví dụ về quan hệ vòng:

~~~text
Resource A -> Resource B
     ^             |
     |             v
     +---------- Resource C
~~~

Chu trình có thể xuất hiện do:

- Hai resource tham chiếu lẫn nhau qua thuộc tính.
- depends_on được khai báo theo hai chiều.
- Module A phụ thuộc module B trong khi module B lại phụ thuộc module A.
- Thiết kế module gộp hai giai đoạn vòng đời vốn cần được tách riêng.

Cách xử lý:

1. Đọc thông báo cycle để xác định các node tham gia chu trình.
2. Xác định quan hệ dữ liệu nào là bắt buộc và quan hệ nào được thêm dư thừa.
3. Xóa depends_on không cần thiết; ưu tiên tham chiếu dữ liệu đúng chiều.
4. Tách tài nguyên hoặc module theo giai đoạn nếu hai nhóm thực sự cần thông tin của nhau ở các thời điểm khác nhau.
5. Dùng input/output hoặc ID được quản lý rõ ràng để tạo ranh giới giữa các giai đoạn.

Không giải quyết cycle bằng cách tăng hoặc giảm parallelism. Parallelism chỉ giới hạn số thao tác đồng thời; nó không thay đổi tính hợp lệ của đồ thị.

## 11. Thứ tự khi thay thế và xóa tài nguyên

Đồ thị phụ thuộc cũng điều khiển thứ tự khi Terraform thay thế hoặc xóa tài nguyên. Nếu B phụ thuộc A, Terraform thường phải xử lý B trước khi xóa A để không phá vỡ quan hệ đang tồn tại. Thứ tự tạo và thứ tự hủy vì vậy có thể ngược nhau.

Lifecycle meta-argument **create_before_destroy** có thể yêu cầu Terraform tạo đối tượng thay thế trước khi xóa đối tượng cũ:

~~~hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Tùy quan hệ phụ thuộc, Terraform có thể lan truyền hành vi create-before-destroy tới các dependency liên quan. Cơ chế này hữu ích khi cần giảm gián đoạn, nhưng đòi hỏi hệ thống cho phép hai phiên bản cùng tồn tại tạm thời. Nếu tên tài nguyên hoặc quota chỉ cho phép một đối tượng, thao tác tạo mới trước có thể thất bại.

Khi review plan, cần kiểm tra rõ resource nào bị tạo mới, resource nào bị xóa và thứ tự dự kiến. Không suy luận rằng mọi replacement đều có thể diễn ra song song hoặc luôn không gây downtime.

## 12. Nhiều lần chạy Terraform và state locking

**-parallelism** giới hạn thao tác trong một lần chạy Terraform. Nó không điều phối tất cả các tiến trình Terraform khác, pipeline khác hoặc người vận hành đang gọi cùng API.

Hai tình huống cần phân biệt:

- **Cùng một state:** remote backend có hỗ trợ locking có thể khóa state trong thời gian thao tác ghi, giúp tránh hai lần apply đồng thời ghi đè trạng thái của nhau.
- **Các state khác nhau:** mỗi lần chạy có thể không khóa state của lần chạy còn lại, dù cả hai cùng thao tác trên một tài khoản hoặc dịch vụ cloud. Chúng vẫn có thể cạnh tranh API quota hoặc sửa các tài nguyên dùng chung.

State locking không phải API rate limiter và không giới hạn concurrency trên toàn tài khoản cloud. Nó chỉ phối hợp quyền truy cập state theo cơ chế backend. Nếu nhiều stack cùng quản lý hoặc thay đổi các đối tượng liên quan, cần thiết kế ranh giới ownership và quy trình phối hợp rõ ràng.

Không nên chạy nhiều apply đồng thời trên cùng state chỉ để rút ngắn thời gian. Với nhiều state khác nhau, hãy cân nhắc giới hạn concurrency ở cấp CI/CD nếu các pipeline cùng sử dụng quota hoặc tài nguyên dùng chung.

## 13. Đọc và trực quan hóa đồ thị

Terraform có lệnh **terraform graph** để xuất đồ thị ở định dạng DOT. Có thể dùng Graphviz để chuyển DOT thành hình ảnh, giúp xem các quan hệ phụ thuộc phức tạp.

Ví dụ:

~~~bash
terraform init
terraform graph -type=plan > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
~~~

Lệnh **dot** thuộc Graphviz và cần được cài riêng. Đồ thị lớn có thể chứa nhiều node nội bộ và cạnh phụ thuộc, vì vậy nên tập trung vào một module hoặc một nhóm resource khi phân tích.

Khi đọc đồ thị, hãy tìm:

- Node gốc mà nhiều nhánh cùng phụ thuộc.
- Các nhánh độc lập có thể thực hiện song song.
- Các cạnh phụ thuộc được thêm bởi depends_on.
- Những chuỗi phụ thuộc dài làm chậm đường găng.
- Chu trình hoặc quan hệ vòng nếu cấu hình không hợp lệ.

Đường găng (critical path) là chuỗi thao tác phụ thuộc dài nhất quyết định thời điểm sớm nhất mà một nhóm thay đổi có thể hoàn tất. Tăng parallelism không rút ngắn được thời gian của các thao tác nằm nối tiếp trên đường găng; muốn cải thiện cần giảm thời gian từng thao tác hoặc thiết kế lại dependency hợp lý.

## 14. Điều chỉnh parallelism theo dữ liệu vận hành

Không có một mức parallelism tối ưu cho mọi module. Có thể bắt đầu với mặc định, sau đó đo thời gian và lỗi trong các lần chạy đại diện.

Một cách tiếp cận thực tế:

1. Chạy plan/apply trong môi trường thử nghiệm với mức mặc định.
2. Ghi nhận thời gian hoàn thành, số thao tác độc lập, lỗi throttling, retry và timeout.
3. Nếu có throttling lặp lại, giảm concurrency từng bước, ví dụ từ 10 xuống 5 rồi 3.
4. Nếu API ổn định và nhiều thao tác độc lập vẫn chờ do giới hạn quá thấp, thử tăng từng bước trong môi trường kiểm soát.
5. So sánh cả thời gian hoàn thành và độ ổn định, không chỉ nhìn vào tốc độ của một lần chạy.
6. Đưa mức phù hợp vào pipeline và tiếp tục theo dõi khi quy mô tài nguyên hoặc quota thay đổi.

Ví dụ giảm concurrency trong pipeline:

~~~bash
terraform plan -parallelism=4 -out="deployment.tfplan"
terraform apply -parallelism=4 deployment.tfplan
~~~

Trong môi trường có giới hạn API chặt, có thể dùng mức thấp hơn. Tuy nhiên, nếu provider thực hiện nhiều request trong một thao tác hoặc có nhiều pipeline khác cùng gọi API, cần điều chỉnh cả phía provider, pipeline và quota dịch vụ. Không dùng parallelism thấp như cách che giấu lỗi cấu hình hoặc lỗi quyền.

## 15. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể có | Hướng xử lý |
|---|---|---|
| Apply chậm dù có nhiều resource | Nhiều dependency nối tiếp hoặc depends_on quá rộng | Kiểm tra DAG, loại bỏ dependency dư thừa |
| API trả lỗi throttling | Quá nhiều thao tác hoặc request đồng thời | Giảm -parallelism, xem retry/backoff và giới hạn pipeline |
| Tạo tài nguyên thất bại vì quota | Đã chạm giới hạn tổng tài nguyên hoặc capacity | Kiểm tra quota và yêu cầu tăng giới hạn nếu cần |
| Data source chưa tìm thấy tài nguyên vừa tạo | API chưa nhất quán hoặc truy vấn chạy quá sớm | Dùng waiter/retry của provider, kiểm tra dependency và timeout được hỗ trợ |
| Plan báo cycle | Các resource/module phụ thuộc vòng | Xác định chu trình, loại bỏ cạnh dư thừa hoặc tách giai đoạn |
| Tăng parallelism nhưng không nhanh hơn | Đường găng dài, API chậm hoặc provider retry | Phân tích thời gian từng thao tác và dependency |
| Hai pipeline gây xung đột state | Cùng ghi một state hoặc ownership không rõ | Dùng backend locking và phối hợp lịch apply |
| Hai stack khác state vẫn bị throttling | Cùng sử dụng API quota của tài khoản/dịch vụ | Điều phối concurrency ở cấp CI/CD hoặc provider |
| Replacement gây gián đoạn | Thứ tự tạo/xóa hoặc giới hạn tên/quota | Review lifecycle, khả năng coexist và kế hoạch rollout |

## 16. Checklist trước khi tối ưu triển khai

- Các dependency dữ liệu đã được thể hiện bằng tham chiếu thuộc tính chưa?
- depends_on có chỉ dùng cho phụ thuộc hành vi thật sự cần thiết không?
- Có nhánh độc lập nào đang bị tuần tự hóa bởi dependency quá rộng không?
- Có API throttling, timeout hoặc quota cạn trong log provider không?
- Mức -parallelism có phù hợp với API, provider và runner không?
- Provider có retry, backoff, waiter hoặc timeout phù hợp cho resource liên quan không?
- Data source có thể được đọc trong plan hay bị trì hoãn đến apply?
- Có nhiều pipeline hoặc state cùng thao tác trên tài nguyên và quota dùng chung không?
- Plan có replacement hoặc destroy cần xem xét thứ tự và khả năng coexist không?
- Đồ thị có cycle hoặc đường găng dài có thể thiết kế lại không?

## 17. Kết luận

Terraform thực thi song song bằng cách đi qua đồ thị phụ thuộc và xử lý các node đã sẵn sàng, trong giới hạn concurrency của lần chạy. Tham chiếu thuộc tính tạo dependency ngầm; **depends_on** bổ sung các quan hệ hành vi không thể suy ra trực tiếp. Cấu hình càng thể hiện dependency chính xác thì Terraform càng có cơ hội xử lý các nhánh độc lập đồng thời.

Khả năng song song còn bị giới hạn bởi API rate limit, service quota, provider retry, eventual consistency, thời gian chờ và các lần chạy khác cùng sử dụng hệ thống. Hãy dùng **-parallelism** như một giới hạn concurrency có thể điều chỉnh, đọc đồ thị để tìm đường găng, xử lý cycle đúng nguyên nhân và phối hợp state locking với điều phối CI/CD. Những bước này giúp plan/apply nhanh hơn khi có thể, đồng thời giữ triển khai ổn định và có thể kiểm soát.
