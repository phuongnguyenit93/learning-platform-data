# Kết quả xác định và khả năng tái lập môi trường

Infrastructure as Code (IaC) giúp mô tả trạng thái hạ tầng mong muốn bằng mã và để công cụ đưa hạ tầng thực tế về trạng thái đó. Tuy nhiên, chỉ viết cấu hình dưới dạng mã chưa đủ để bảo đảm các lần chạy cho kết quả ổn định. Nếu phiên bản provider thay đổi, image được chọn theo nhãn `latest`, dữ liệu tra cứu bên ngoài đổi hoặc nhiều pipeline cùng sửa một state, cùng một yêu cầu có thể tạo ra những kết quả khác nhau.

Một quy trình IaC đáng tin cậy cần ba đặc tính có liên hệ với nhau:

- **Kết quả xác định (deterministic):** với cùng mã, đầu vào, phiên bản công cụ và dữ liệu phụ thuộc, quá trình lập kế hoạch cho cùng một kết quả có thể giải thích và kiểm tra.
- **Tính lặp an toàn (idempotency):** thực hiện cùng một thao tác nhiều lần không tiếp tục tạo thêm thay đổi ngoài ý muốn sau khi trạng thái mong muốn đã đạt.
- **Hội tụ (convergence):** qua một hoặc nhiều lần đối chiếu và áp dụng, trạng thái thực tế tiến gần đến trạng thái mong muốn và duy trì trong giới hạn đã định.

Ba đặc tính này hỗ trợ khả năng tái lập môi trường: nhóm có thể tạo lại môi trường phát triển, kiểm thử, staging hoặc production từ cùng một phiên bản cấu hình và các đầu vào được kiểm soát.

## 1. Trạng thái mong muốn và trạng thái thực tế

Mã IaC mô tả trạng thái mong muốn (desired state). Hạ tầng đang tồn tại trên nền tảng cloud hoặc trung tâm dữ liệu là trạng thái thực tế (actual state). Công cụ IaC đọc cấu hình, state và thông tin từ provider để xác định khác biệt, sau đó đề xuất hoặc thực hiện các thao tác cần thiết.

Có thể mô hình hóa quy trình như sau:

~~~mermaid
flowchart TD
    D["Mã và đầu vào mô tả trạng thái mong muốn"] --> P["Đọc state và hạ tầng thực tế"]
    A["Hạ tầng thực tế"] --> P
    S["State đã lưu"] --> P
    P --> DIFF["Tính toán sai lệch"]
    DIFF --> PLAN["Kế hoạch thay đổi"]
    PLAN --> APPROVE{"Rà soát và phê duyệt"}
    APPROVE -- "Đạt" --> APPLY["Áp dụng"]
    APPROVE -- "Cần sửa" --> D
    APPLY --> VERIFY["Xác minh trạng thái"]
    VERIFY --> NEXT["Đối chiếu lần tiếp theo"]
    NEXT --> P
~~~

Ví dụ, mã khai báo nhóm máy chủ web cần tối thiểu ba máy chủ. Nếu thực tế chỉ có hai máy chủ, công cụ có thể đề xuất tăng số lượng. Sau khi thay đổi được áp dụng và xác minh, lần đối chiếu tiếp theo nên cho thấy không còn thay đổi cần thiết, miễn là đầu vào và hạ tầng không đổi.

State giúp công cụ ghi nhớ ánh xạ giữa địa chỉ tài nguyên trong cấu hình và đối tượng thực tế. State không phải là định nghĩa trạng thái mong muốn; mã nguồn mới là nơi nhóm thể hiện mong muốn đó. Cần giữ state nhất quán, có khóa khi ghi đồng thời, có sao lưu và được bảo vệ vì nó có thể chứa dữ liệu nhạy cảm.

## 2. Kết quả xác định (deterministic)

Một quy trình có kết quả xác định khi các đầu vào được kiểm soát tạo ra kết quả có thể dự đoán. Trong IaC, đầu vào không chỉ là các file mã. Chúng còn bao gồm:

- Phiên bản Terraform, Ansible hoặc công cụ IaC đang chạy.
- Phiên bản provider, plugin, module và thư viện.
- Giá trị biến theo môi trường và các tệp cấu hình được nạp.
- Tài khoản, project, region, tenant và danh tính thực thi.
- Image, package, container image và artifact được triển khai.
- Kết quả đọc từ data source, remote state và API bên ngoài.
- Những giá trị được sinh ra trong lúc chạy, như thời gian hiện tại hoặc số ngẫu nhiên.

Nếu một trong các đầu vào này thay đổi ngoài dự kiến, cùng một mã có thể tạo plan khác nhau. Vì vậy, khi điều tra sự khác biệt giữa hai lần triển khai, cần lưu lại phiên bản mã, phiên bản công cụ, tham số đầu vào và nguồn dữ liệu đã sử dụng.

### Ví dụ về đầu vào không ổn định

Giả sử một máy chủ được tạo từ image mới nhất thỏa một bộ lọc:

~~~hcl
data "aws_ami" "linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.linux.id
  instance_type = var.instance_type
}
~~~

Khi nhà cung cấp phát hành image mới, data source có thể trả về ID khác dù mã IaC không thay đổi. Lần lập kế hoạch sau có thể đề xuất thay thế máy chủ. Hành vi này có thể hữu ích nếu mục tiêu là luôn dùng image mới nhất, nhưng nó không phù hợp với yêu cầu tái lập chính xác một phiên bản môi trường.

Với môi trường cần kiểm soát, nên đưa ID image đã được kiểm thử thành đầu vào rõ ràng:

~~~hcl
variable "approved_ami_id" {
  description = "ID image đã được kiểm thử và phê duyệt cho môi trường"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
}
~~~

Một lựa chọn khác là truy vấn image theo một phiên bản phát hành cụ thể và điều kiện đủ chặt. Cách nào phù hợp phụ thuộc chính sách cập nhật image của tổ chức. Điều quan trọng là quyết định cập nhật phải được thể hiện thành thay đổi có thể xem xét.

## 3. Tính lặp an toàn (idempotency)

Một thao tác có tính lặp an toàn nếu áp dụng thao tác đó nhiều lần với cùng điều kiện không làm kết quả tiếp tục thay đổi sau khi đã đạt trạng thái đích.

Có thể biểu diễn đơn giản bằng hàm biến đổi trạng thái F: `F(F(x)) = F(x)`. Trong đó `x` là trạng thái ban đầu. Sau lần áp dụng đầu tiên, lần áp dụng tiếp theo không tạo thêm khác biệt nếu trạng thái vẫn được giữ nguyên và các đầu vào không thay đổi.

Với IaC khai báo, nhóm mô tả trạng thái mong muốn. Công cụ so sánh trạng thái đó với thực tế và chỉ thực hiện những thao tác cần thiết. Ví dụ, khi một nhóm bảo mật đã có đúng quy tắc ingress, chạy lại cấu hình không nên tạo thêm một nhóm bảo mật mới hoặc nhân đôi quy tắc đó.

Tính lặp an toàn đặc biệt hữu ích khi:

- Pipeline được chạy lại sau khi timeout hoặc mất kết nối.
- Một bước triển khai cần retry do lỗi tạm thời.
- Nhân viên vận hành chạy lại quy trình sau khi xử lý một phần sự cố.
- Công cụ quản lý cấu hình được gọi theo lịch để kiểm tra và sửa sai lệch.
- Nhiều môi trường cần được tạo từ cùng một định nghĩa.

### Idempotency không đồng nghĩa với kết quả xác định

Hai khái niệm có liên hệ nhưng không giống nhau.

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Kết quả xác định | Cùng đầu vào được kiểm soát tạo ra cùng kết quả | Cùng mã, image ID, provider và biến môi trường tạo ra cùng plan |
| Tính lặp an toàn | Chạy lại thao tác không tiếp tục tạo thay đổi khi đã đạt trạng thái đích | Chạy apply lần hai không còn thay đổi cần thực hiện |
| Hội tụ | Trạng thái thực tế tiến gần đến trạng thái mong muốn qua các lần đối chiếu | Bộ điều khiển liên tục phát hiện và sửa số replica bị thiếu |

Một thao tác có thể lặp an toàn nhưng vẫn không xác định giữa hai lần chạy nếu đầu vào thay đổi. Ví dụ, một cấu hình luôn chọn image mới nhất có thể chạy thành công và ổn định trong từng lần áp dụng, nhưng kết quả giữa tuần này và tuần sau khác nhau khi image mới xuất hiện.

Ngược lại, một thao tác có kết quả xác định vẫn có thể không lặp an toàn nếu nó luôn tạo một đối tượng mới mỗi lần chạy, chẳng hạn script tạo tên tài nguyên duy nhất theo thời gian mà không kiểm tra tài nguyên đã tồn tại.

## 4. Hội tụ (convergence) và cơ chế đối chiếu liên tục

Hội tụ là quá trình đưa trạng thái thực tế về gần trạng thái mong muốn. Mỗi vòng đối chiếu đọc trạng thái hiện tại, tính sai lệch, thực hiện hành động khắc phục phù hợp và kiểm tra kết quả.

~~~mermaid
flowchart LR
    A["Đọc trạng thái thực tế"] --> B["So sánh với trạng thái mong muốn"]
    B --> C{"Có sai lệch?"}
    C -- "Không" --> D["Giữ trạng thái và tiếp tục giám sát"]
    C -- "Có" --> E["Thực hiện hành động điều chỉnh"]
    E --> F["Xác minh kết quả"]
    F --> A
~~~

Ví dụ, một hệ thống điều phối container mong muốn duy trì bốn replica của một dịch vụ. Nếu một container dừng bất thường, bộ điều khiển phát hiện số replica sẵn sàng chỉ còn ba và tạo container thay thế. Khi số replica trở lại bốn và health check đạt, hệ thống đã hội tụ về trạng thái mong muốn.

Trong IaC, hội tụ có thể diễn ra theo hai cách:

- **Theo yêu cầu:** người vận hành hoặc pipeline chạy plan và apply khi có thay đổi.
- **Theo chu kỳ hoặc liên tục:** công cụ kiểm tra trạng thái định kỳ và khởi chạy hành động điều chỉnh khi phát hiện sai lệch.

Một hệ thống chỉ hội tụ khi có khả năng thực hiện hành động phù hợp và môi trường cho phép đạt trạng thái đích. Nếu cấu hình yêu cầu tài nguyên vượt quota, thiếu quyền, phụ thuộc không tồn tại hoặc hai bộ điều khiển liên tục ghi đè lẫn nhau, hệ thống có thể không hội tụ.

Hội tụ cũng không có nghĩa là mọi thứ phải giống nhau tuyệt đối ở mọi thời điểm. Một số thuộc tính có tính động, chẳng hạn địa chỉ IP được cấp tự động, số lượng replica thay đổi theo tải hoặc trạng thái health check. Nhóm cần xác định thuộc tính nào phải ổn định, thuộc tính nào được phép thay đổi và ngưỡng nào được xem là đạt.

## 5. Nguồn gây ra kết quả không ổn định

Một môi trường khó tái lập thường không xuất phát từ một lỗi đơn lẻ. Những khác biệt nhỏ trong công cụ, dữ liệu hoặc quy trình có thể cộng dồn và tạo ra kết quả triển khai khác nhau.

| Nguồn thay đổi | Vì sao gây khác biệt | Cách kiểm soát |
|---|---|---|
| Provider hoặc module không khóa phiên bản | Schema, mặc định và hành vi có thể đổi | Khai báo phiên bản, commit lock file và rà soát nâng cấp |
| Image hoặc package dùng nhãn `latest` | Nội dung nhãn có thể trỏ đến artifact mới | Ghim phiên bản hoặc digest đã kiểm thử |
| Data source truy vấn quá rộng | Kết quả có thể đổi khi tài nguyên mới xuất hiện | Dùng ID hoặc bộ lọc ổn định, xác nhận tính duy nhất |
| Giá trị thời gian hoặc ngẫu nhiên | Mỗi lần chạy có thể sinh giá trị mới | Chỉ sinh khi cần và giữ kết quả theo vòng đời phù hợp |
| Biến môi trường không được ghi nhận | Máy chạy local và CI có thể dùng giá trị khác | Khai báo đầu vào rõ ràng và lưu cấu hình triển khai |
| Provider alias hoặc region sai | Tài nguyên được đọc hoặc tạo ở phạm vi khác | Khai báo rõ tài khoản, project, region và danh tính |
| API có eventual consistency | Dữ liệu vừa tạo chưa thể đọc ngay | Dùng cơ chế retry có giới hạn và kiểm tra readiness |
| Nhiều pipeline cùng ghi state | Các thao tác có thể đụng độ hoặc áp dụng plan cũ | Khóa state và giới hạn chạy đồng thời |
| Thay đổi thủ công ngoài IaC | Hạ tầng thực tế lệch khỏi mã | Phát hiện drift và đồng bộ thay đổi có kiểm soát |
| Artifact được build lại từ nguồn không cố định | Cùng mã nguồn có thể tạo gói khác nhau | Khóa dependency, build trong môi trường chuẩn và lưu digest |

### Giá trị thời gian và số ngẫu nhiên

Các hàm trả về thời gian hiện tại hoặc giá trị ngẫu nhiên có thể làm plan thay đổi ở mỗi lần chạy. Nếu một thuộc tính của tài nguyên luôn được đặt bằng thời gian hiện tại, lần plan tiếp theo có thể tiếp tục đề xuất cập nhật.

Ví dụ minh họa một giá trị thay đổi theo thời gian:

~~~hcl
resource "example_resource" "demo" {
  description = format("created-at-%s", timestamp())
}
~~~

Đây là mẫu không phù hợp nếu mục tiêu là giữ description ổn định: giá trị có thể đổi mỗi lần đánh giá cấu hình. Nếu cần ghi nhận thời điểm tạo, nên lưu thời điểm đó như dữ liệu gắn với một sự kiện hoặc vòng đời tạo tài nguyên, thay vì tính lại trong mỗi lần đối chiếu.

Với giá trị ngẫu nhiên, cần xác định khi nào được phép đổi. Nếu cần một hậu tố duy nhất nhưng ổn định qua các lần apply, dùng cơ chế lưu state hoặc tạo giá trị từ một đầu vào ổn định phù hợp. Không nên tạo tên mới ở mọi lần chạy vì điều đó có thể khiến công cụ thay thế tài nguyên liên tục.

## 6. Khóa phiên bản công cụ và phụ thuộc

Mã IaC chỉ là một phần của đầu vào. Provider, module, plugin và công cụ chạy mã cũng ảnh hưởng đến kết quả.

Với Terraform, cần quản lý ít nhất:

- Phiên bản Terraform CLI được dùng trong phát triển và CI.
- Ràng buộc phiên bản provider trong cấu hình.
- File `.terraform.lock.hcl` để ghi nhận phiên bản provider đã chọn và checksum.
- Phiên bản module được gọi từ registry hoặc nguồn Git.
- Phiên bản hệ điều hành, image runner và công cụ phụ trợ khi chúng ảnh hưởng đến quá trình build hoặc triển khai.

Ví dụ khai báo ràng buộc provider và module:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

module "network" {
  source  = "example-org/network/aws"
  version = "3.2.1"
}
~~~

Ràng buộc provider cho phép một dải phiên bản tương thích. File lock ghi nhận phiên bản provider cụ thể đã được chọn cùng checksum; cần commit file này vào hệ thống quản lý mã nguồn để các máy chạy dùng cùng bộ provider. Trong CI, có thể dùng:

~~~bash
terraform init -lockfile=readonly
~~~

Tùy chính sách dự án, có thể chọn ràng buộc provider hẹp hơn. Khi nâng cấp, thực hiện có chủ đích, xem xét thay đổi và cập nhật lock file trong một commit có thể rà soát. Không nên để mỗi pipeline tự chọn phiên bản mới nhất mà không lưu lại kết quả.

Với module lấy từ Git, nên tham chiếu tag hoặc commit cụ thể thay vì nhánh thay đổi liên tục. Với module registry, chỉ định phiên bản rõ ràng giúp tránh tự động nhận thay đổi mới.

## 7. Khóa artifact và dữ liệu triển khai

Một cấu hình có thể xác định nhưng vẫn tạo ra môi trường khác nếu artifact được tham chiếu thay đổi nội dung.

Ví dụ, container image có tag `app:stable` có thể được đẩy lại với nội dung mới trong khi tag vẫn giữ nguyên. Một lần triển khai sau đó sẽ kéo image khác mà không có thay đổi trong file IaC.

Để tái lập, cần nhận diện artifact bằng phiên bản bất biến hoặc digest:

~~~text
registry.example.com/team/application@sha256:...
~~~

Digest đại diện cho nội dung artifact. Nếu digest không đổi, hệ thống có thể xác định chính xác image cần triển khai. Tag vẫn hữu ích cho con người, nhưng không nên là bằng chứng duy nhất về nội dung đã triển khai nếu tag có thể bị ghi đè.

Các loại artifact khác cũng cần quản lý tương tự:

- Package hệ điều hành và thư viện ứng dụng.
- AMI hoặc image máy ảo.
- Helm chart và manifest triển khai.
- Binary, archive và file cấu hình được sinh từ pipeline.
- Script khởi tạo và công cụ bootstrap.

Một bản ghi triển khai nên lưu commit mã nguồn, phiên bản công cụ, phiên bản module/provider, image digest và các giá trị cấu hình quan trọng. Với bí mật, ghi nhận định danh hoặc phiên bản secret trong hệ thống quản lý bí mật; không đưa giá trị bí mật vào Git hoặc log chỉ để tái lập.

## 8. Quản lý biến và khác biệt giữa các môi trường

Tái lập môi trường không có nghĩa là mọi môi trường phải dùng cùng một giá trị. Development, staging và production có thể khác nhau về kích thước máy chủ, CIDR, số replica, tên miền hoặc tài khoản cloud. Điều cần giữ ổn định là cách cấu hình được diễn giải và cách các khác biệt được khai báo.

Nên tách:

- **Mã dùng chung:** module, resource và quy tắc cấu hình.
- **Đầu vào theo môi trường:** giá trị biến, region, tài khoản, kích thước và endpoint.
- **Bí mật:** lấy từ secret manager hoặc cơ chế cấp phát an toàn tại thời điểm chạy.
- **Artifact đã phê duyệt:** phiên bản ứng dụng, image và package tương ứng.

Ví dụ:

~~~hcl
variable "environment" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "approved_ami_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type

  tags = {
    Environment = var.environment
  }
}
~~~

Mỗi môi trường truyền bộ giá trị đã được quản lý riêng. Pipeline cần ghi nhận phiên bản tệp biến hoặc định danh cấu hình được dùng để triển khai. Nếu dùng biến môi trường hoặc biến được nhập từ hệ thống CI, phải bảo đảm tên, kiểu, giá trị mặc định và nguồn cấp được kiểm soát.

Không nên đưa giá trị bí mật vào file biến được commit. Tái lập một môi trường không đòi hỏi lưu mật khẩu hoặc token cố định trong mã nguồn. Hãy tái lập quyền truy cập bằng danh tính workload, secret manager và quy trình cấp phát phù hợp.

## 9. State, drift và nhiều bộ điều khiển

Drift là khác biệt giữa cấu hình được quản lý và hạ tầng thực tế. Drift có thể xuất hiện do thao tác thủ công, một pipeline khác, dịch vụ tự điều chỉnh hoặc một hệ thống quản lý khác.

Khi phát hiện drift, cần phân loại:

1. **Thay đổi ngoài ý muốn:** ví dụ ai đó vô tình mở cổng mạng. Cần đánh giá rủi ro và đưa hạ tầng về trạng thái đã phê duyệt.
2. **Thay đổi có chủ đích:** ví dụ đội vận hành tăng dung lượng để xử lý sự cố. Cần cập nhật mã IaC hoặc ghi nhận thay đổi theo quy trình phù hợp.
3. **Thuộc tính động do nền tảng quản lý:** ví dụ một trường được dịch vụ tự cập nhật. Cần xác định nó có thuộc phạm vi kiểm soát của cấu hình hay không.
4. **Xung đột quyền sở hữu:** hai công cụ cùng sửa một tài nguyên. Cần phân định rõ công cụ nào là nguồn quản lý chính.

Nếu nhiều bộ điều khiển liên tục sửa cùng một thuộc tính theo hai giá trị mong muốn khác nhau, hệ thống có thể rơi vào vòng lặp thay đổi thay vì hội tụ. Vì vậy, mỗi tài nguyên và thuộc tính cần có chủ sở hữu rõ ràng. Cơ chế như `ignore_changes` trong Terraform chỉ nên dùng cho thuộc tính được chủ động giao cho hệ thống khác quản lý và phải có lý do được ghi nhận; dùng quá rộng có thể che giấu drift thật.

Backend state cần hỗ trợ khóa khi nhiều người hoặc pipeline có thể áp dụng thay đổi. Khóa giúp ngăn hai tiến trình ghi đồng thời vào cùng state, nhưng không tự bảo đảm một plan cũ vẫn còn hợp lệ sau khi hạ tầng thay đổi. Vì vậy, cần tạo plan gần thời điểm áp dụng, áp dụng đúng plan đã được phê duyệt và lập kế hoạch lại khi state hoặc đầu vào đã thay đổi.

## 10. Thiết kế pipeline để chạy lặp an toàn

Một pipeline tốt biến các nguyên tắc trên thành các bước có thể thực thi và kiểm tra.

~~~mermaid
flowchart TD
    A["Commit mã và cấu hình"] --> B["Chọn toolchain và dependencies đã khóa"]
    B --> C["Format, validate, lint và security scan"]
    C --> D["Tạo plan với đầu vào đã ghi nhận"]
    D --> E["Kiểm tra policy và review"]
    E --> F{"Được phê duyệt?"}
    F -- "Không" --> A
    F -- "Có" --> G["Apply đúng plan đã duyệt"]
    G --> H["Xác minh hạ tầng và dịch vụ"]
    H --> I["Lưu bằng chứng và metadata triển khai"]
    I --> J["Chạy plan kiểm tra lần nữa"]
    J --> K{"Còn sai lệch ngoài dự kiến?"}
    K -- "Không" --> L["Hoàn tất"]
    K -- "Có" --> M["Điều tra drift hoặc đầu vào thay đổi"]
    M --> D
~~~

Các kiểm soát chính:

**Dùng cùng đầu vào ở plan và apply.** Không tạo plan với một bộ biến rồi apply bằng bộ biến khác. Khi sử dụng Terraform, có thể lưu plan vào file và áp dụng đúng file đó sau khi phê duyệt. File plan cần được bảo vệ vì có thể chứa dữ liệu nhạy cảm.

**Ngăn chạy đồng thời trên cùng state.** Dùng backend có hỗ trợ khóa và giới hạn concurrency của pipeline. Khóa state giúp bảo vệ thao tác ghi, còn quy tắc concurrency giúp tránh nhiều luồng thay đổi cùng một phạm vi.

**Tách quyền theo giai đoạn.** Job kiểm tra mã chỉ cần quyền đọc cần thiết; job apply cần quyền ghi và chỉ chạy khi đáp ứng điều kiện phê duyệt. Dùng danh tính theo môi trường và quyền tối thiểu.

**Lưu dấu vết triển khai.** Ghi lại commit, plan, người phê duyệt, danh tính chạy, phiên bản công cụ, artifact digest và kết quả xác minh. Điều này giúp tái tạo hoặc điều tra một lần triển khai cụ thể.

**Không bỏ qua sai lệch sau apply.** Sau khi áp dụng, chạy kiểm tra để xác nhận hạ tầng đã đạt trạng thái mong muốn. Nếu plan tiếp theo vẫn có thay đổi, cần giải thích nguyên nhân thay vì mặc định rằng lần apply trước đã hoàn tất.

## 11. Kiểm chứng idempotency và khả năng tái lập

Kiểm chứng nên được thực hiện ở môi trường thử nghiệm có thể kiểm soát, với đầu vào và phụ thuộc được khóa. Không cần chạy lại thao tác phá hủy trên production chỉ để chứng minh tính lặp an toàn.

Một quy trình kiểm chứng thực tế:

1. Tạo môi trường thử nghiệm từ một commit và bộ đầu vào đã ghi nhận.
2. Chạy format, validate, kiểm tra bảo mật và tạo plan.
3. Rà soát plan, áp dụng thay đổi và xác minh các tiêu chí chấp nhận.
4. Chạy plan lần nữa với cùng commit, toolchain và đầu vào.
5. Xác nhận không còn thay đổi ngoài dự kiến.
6. Tạo lại môi trường trong một workspace sạch bằng cùng phiên bản cấu hình và artifact.
7. So sánh các thuộc tính cần tái lập; giải thích những giá trị động được cho phép khác nhau.
8. Trong môi trường thử nghiệm, tạo một drift có kiểm soát để xác nhận công cụ phát hiện và đưa trạng thái về đúng chính sách.

Với Terraform, `terraform plan -detailed-exitcode` có thể hỗ trợ kiểm tra kết quả:

- Mã thoát `0`: plan thành công và không có thay đổi cần thực hiện.
- Mã thoát `1`: có lỗi khi tạo plan.
- Mã thoát `2`: plan thành công và có thay đổi được đề xuất.

Trong CI, cần diễn giải mã thoát đúng mục đích. Mã `2` không tự động là lỗi; nó cho biết có thay đổi cần được xem xét. Mã `0` ở lần plan sau apply là tín hiệu tốt về idempotency trong phạm vi các thuộc tính mà công cụ quản lý, nhưng vẫn cần xác minh hành vi của dịch vụ.

Có thể dùng một bảng kiểm chứng như sau:

| Lần kiểm tra | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Lần triển khai đầu | Môi trường chưa có tài nguyên | Plan thể hiện thay đổi cần thiết; apply tạo đúng tài nguyên |
| Lần plan thứ hai | Mã, state, đầu vào và phụ thuộc không đổi | Không còn thay đổi ngoài dự kiến |
| Lần chạy lại pipeline | Cùng commit và cấu hình | Không tạo tài nguyên trùng hoặc thay đổi lặp |
| Tạo lại môi trường | Workspace sạch, cùng toolchain và artifact | Tạo được môi trường tương đương theo tiêu chí đã định |
| Kiểm tra drift | Thay đổi ngoài mã trong môi trường thử nghiệm | Drift được phát hiện và xử lý theo chính sách |
| Thay đổi phiên bản có chủ đích | Nâng provider, module hoặc image | Plan phản ánh thay đổi, có review và bằng chứng kiểm thử |

## 12. Xử lý khi hệ thống không hội tụ

Nếu mỗi lần chạy đều tạo ra một plan mới, không nên chỉ tiếp tục apply. Cần tìm nguyên nhân khiến trạng thái không ổn định.

Một số dấu hiệu thường gặp:

- Plan liên tục thay đổi một thuộc tính được tính bằng thời gian hiện tại.
- Data source trả về ID khác giữa các lần chạy.
- Provider đọc giá trị mặc định khác với giá trị khai báo.
- Dịch vụ bên ngoài ghi đè thuộc tính do IaC quản lý.
- Một pipeline khác cập nhật cùng tài nguyên.
- API trả về lỗi tạm thời hoặc dữ liệu chưa nhất quán.
- State không được khóa hoặc đang tham chiếu workspace/backend sai.
- Giá trị bí mật hoặc biến đầu vào được xoay vòng ngoài quy trình triển khai.

Cách điều tra nên đi theo thứ tự:

1. So sánh commit và bộ đầu vào giữa các lần chạy.
2. Xác nhận phiên bản CLI, provider, module và artifact.
3. Xem chi tiết plan để tìm thuộc tính thay đổi và tài nguyên liên quan.
4. Đối chiếu state với hạ tầng thực tế và lịch sử thao tác.
5. Xác định chủ sở hữu của thuộc tính đang thay đổi.
6. Sửa nguồn gây sai lệch, sau đó tạo plan mới và rà soát lại.

Nếu API có eventual consistency, có thể cần retry có giới hạn, khoảng chờ tăng dần và điều kiện readiness cụ thể. Retry phải an toàn: cùng một yêu cầu được gửi lại không được tạo tài nguyên trùng. Nếu provider hoặc API không cung cấp cơ chế idempotency cho thao tác tạo, cần dùng khóa định danh ổn định hoặc bước kiểm tra tồn tại trước khi tạo.

## 13. Các lỗi thường gặp và cách phòng tránh

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng `latest` cho artifact production | Nội dung triển khai thay đổi mà không có commit cấu hình tương ứng | Ghim phiên bản hoặc digest đã kiểm thử |
| Không commit provider lock file | Máy khác hoặc CI có thể cài provider khác | Commit lock file và dùng chế độ chỉ đọc khi khởi tạo |
| Dùng timestamp làm thuộc tính luôn được tính lại | Plan liên tục đề xuất cập nhật | Lưu thời điểm theo sự kiện hoặc vòng đời tạo |
| Script luôn tạo tài nguyên mới | Chạy lại tạo đối tượng trùng | Kiểm tra định danh và cập nhật theo trạng thái mong muốn |
| Nhiều công cụ quản lý cùng thuộc tính | Các bộ điều khiển ghi đè lẫn nhau | Phân định chủ sở hữu và ranh giới quản lý |
| Apply bằng đầu vào khác với plan | Thay đổi thực tế khác nội dung đã review | Dùng cùng commit, biến và plan đã phê duyệt |
| Không khóa state | Các lần apply đồng thời có thể xung đột | Dùng backend có locking và giới hạn concurrency |
| Chỉ kiểm tra apply thành công | Dịch vụ có thể chưa khỏe hoặc chưa sẵn sàng | Kiểm tra health, smoke test và metrics |
| Không ghi nhận phiên bản artifact | Không thể tái tạo chính xác lần triển khai | Lưu commit, digest, phiên bản công cụ và cấu hình |
| Bỏ qua mọi drift bằng ignore_changes | Sai lệch thật bị che giấu | Chỉ bỏ qua thuộc tính có chủ sở hữu khác và có lý do rõ |

## Danh sách kiểm tra cho môi trường có thể tái lập

- [ ] Trạng thái mong muốn được mô tả rõ bằng mã và đầu vào có phiên bản.
- [ ] Phiên bản CLI, provider, module và công cụ phụ trợ được kiểm soát.
- [ ] Lock file và checksum phụ thuộc được lưu trong hệ thống quản lý mã nguồn.
- [ ] Image, package và artifact được nhận diện bằng phiên bản hoặc digest ổn định.
- [ ] Data source có điều kiện truy vấn rõ ràng và không phụ thuộc tùy tiện vào dữ liệu mới nhất.
- [ ] Giá trị thời gian, ngẫu nhiên và giá trị động có vòng đời được xác định.
- [ ] Khác biệt giữa các môi trường được truyền qua đầu vào có quản lý.
- [ ] State có backend phù hợp, khóa ghi, sao lưu và kiểm soát truy cập.
- [ ] Một tài nguyên hoặc thuộc tính có chủ sở hữu quản lý rõ ràng.
- [ ] Plan được tạo từ đúng commit và đầu vào sẽ dùng khi apply.
- [ ] Lần plan sau apply không còn thay đổi ngoài dự kiến.
- [ ] Có kiểm thử tạo lại môi trường và xác minh dịch vụ theo tiêu chí chấp nhận.
- [ ] Bằng chứng triển khai gồm commit, phiên bản công cụ, artifact digest và kết quả xác minh.

Khi mã, công cụ, dữ liệu đầu vào và artifact đều được kiểm soát, các lần triển khai có thể cho kết quả dự đoán được. Tính lặp an toàn giúp chạy lại quy trình mà không tạo thêm thay đổi ngoài ý muốn; cơ chế hội tụ giúp phát hiện và xử lý sai lệch khi hạ tầng thay đổi. Kết hợp cả ba đặc tính này tạo nền tảng để tái lập môi trường nhất quán và vận hành IaC đáng tin cậy.

