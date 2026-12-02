# Chia state theo phạm vi sở hữu và vòng đời thay vì chỉ theo số lượng tài nguyên

Terraform state là bản ghi ánh xạ giữa địa chỉ resource trong cấu hình và đối tượng thực tế mà Terraform đang quản lý. Khi một hệ thống lớn dần, việc đặt mọi tài nguyên vào một state có thể làm plan chậm, khóa state kéo dài và tăng phạm vi ảnh hưởng của một lần apply. Tuy nhiên, chia state chỉ vì số lượng resource đã vượt một con số tùy ý thường tạo ra nhiều ranh giới khó vận hành: các nhóm phải trao đổi dữ liệu qua nhiều state, pipeline phải điều phối nhiều lần chạy và việc thay đổi một thành phần có thể đòi hỏi cập nhật đồng thời ở nhiều nơi.

Một state nên đại diện cho một phạm vi có chủ sở hữu, quyền thay đổi và vòng đời tương đối rõ ràng. Số lượng tài nguyên, thời gian refresh, độ dài plan và mức độ tranh chấp khóa là những tín hiệu để đánh giá khả năng mở rộng. Chúng cần được xem cùng với mức độ phụ thuộc, yêu cầu bảo mật và cách tổ chức đội ngũ. Trong module Terraform này, cách phân chia state phải hỗ trợ quy trình plan/apply có kiểm soát, bảo vệ state và giúp phát hiện drift mà không làm tăng rủi ro vận hành.

## 1. State đại diện cho điều gì?

Terraform state lưu thông tin cần thiết để Terraform biết resource trong cấu hình tương ứng với đối tượng nào ở nền tảng đích. State có thể chứa:

- Địa chỉ resource và module, cùng định danh đối tượng do provider trả về.
- Thuộc tính đã đọc từ API và các giá trị cần thiết để lập kế hoạch thay đổi.
- Quan hệ phụ thuộc được Terraform ghi nhận trong quá trình quản lý.
- Metadata về phiên bản, lineage và serial của state.
- Giá trị nhạy cảm do provider hoặc cấu hình đưa vào state.

State không phải bản sao đầy đủ của mã HCL và cũng không phải bản sao lưu dữ liệu ứng dụng. Mã HCL mô tả trạng thái mong muốn; provider đọc và thay đổi API; state duy trì ánh xạ để Terraform tiếp tục quản lý các đối tượng qua nhiều lần chạy.

Một root module thường được gắn với một state. Khi chạy Terraform trong thư mục root module, Terraform làm việc với backend và workspace tương ứng để đọc hoặc cập nhật state. Nếu nhiều root module dùng các state khác nhau, mỗi root module có thể được lập kế hoạch và áp dụng độc lập theo ranh giới đã thiết kế.

Ví dụ:

```text
terraform/
  foundation/
    main.tf
    outputs.tf
    backend.tf
  platform/
    main.tf
    outputs.tf
    backend.tf
  workloads/
    main.tf
    backend.tf
```

Trong cấu trúc này, `foundation`, `platform` và `workloads` là các root module riêng. Mỗi root module có thể dùng một state riêng nếu quyền sở hữu và vòng đời của chúng khác nhau. Các module con được gọi từ một root module thường vẫn nằm trong cùng state của root module đó; việc tạo thư mục module con không tự tạo ra state mới.

## 2. Chọn ranh giới theo quyền sở hữu và vòng đời

Trước khi tách state, hãy xác định ai chịu trách nhiệm cho từng nhóm tài nguyên và nhóm đó thay đổi theo nhịp nào. Các câu hỏi sau thường giúp tìm ra ranh giới tự nhiên:

1. **Chủ sở hữu:** nhóm nào thiết kế, review, apply và xử lý sự cố cho nhóm tài nguyên này?
2. **Vòng đời:** tài nguyên được tạo, nâng cấp, thay thế và xóa cùng với thành phần nào?
3. **Quyền truy cập:** có cần giới hạn người hoặc pipeline được phép đọc state hay apply không?
4. **Tần suất thay đổi:** nhóm tài nguyên có thay đổi thường xuyên độc lập với phần còn lại không?
5. **Phụ thuộc:** các nhóm có cần dữ liệu của nhau khi lập kế hoạch không? Phụ thuộc có ổn định và có thể biểu diễn bằng một hợp đồng đầu ra nhỏ không?
6. **Phạm vi sự cố:** một plan sai hoặc một thao tác xóa nhầm có thể ảnh hưởng đến những dịch vụ nào?
7. **Tính nhất quán:** có cần thay đổi nhiều nhóm tài nguyên như một đơn vị gần như nguyên tử không?

Ví dụ, network dùng chung có thể có vòng đời dài và do nhóm nền tảng sở hữu. Cluster Kubernetes có thể do nhóm platform quản lý, trong khi namespace và workload do các nhóm ứng dụng quản lý. Tách theo các ranh giới này cho phép nhóm ứng dụng triển khai thường xuyên mà không cần quyền thay đổi network hoặc cluster.

| Nhóm tài nguyên | Chủ sở hữu điển hình | Vòng đời | State có thể phù hợp |
| --- | --- | --- | --- |
| Network, subnet, routing dùng chung | Nhóm foundation/network | Dài hạn, thay đổi có kiểm soát | `foundation` |
| Cluster Kubernetes và node pool | Nhóm platform | Theo phiên bản nền tảng và năng lực cluster | `platform` |
| Namespace, service account, workload của ứng dụng | Nhóm ứng dụng | Theo vòng đời ứng dụng | `workload-<team>` hoặc `workload-<service>` |
| DNS zone hoặc tài nguyên dùng chung toàn tổ chức | Nhóm network/platform | Dài hạn, quyền thay đổi hạn chế | State riêng theo miền sở hữu nếu cần ranh giới quyền |

Đây là ví dụ định hướng, không phải cấu trúc bắt buộc. Một nhóm nhỏ có thể quản lý network và cluster trong cùng một state nếu cùng chủ sở hữu, cùng nhịp thay đổi và cùng yêu cầu quyền. Một tổ chức lớn có thể tách chúng ra để giới hạn quyền và blast radius. Ranh giới nên phản ánh thực tế vận hành.

## 3. Vì sao số lượng tài nguyên không đủ để quyết định?

Số lượng resource là một chỉ số dễ đo, nhưng hai state có cùng số lượng resource có thể có đặc tính hoàn toàn khác nhau. Một state có nhiều bản ghi DNS đơn giản có thể plan nhanh hơn state nhỏ nhưng chứa các resource cần nhiều lần gọi API hoặc refresh dữ liệu lớn.

Những yếu tố tác động tới hiệu năng và khả năng mở rộng gồm:

- **Thời gian refresh:** provider phải truy vấn API để đọc trạng thái hiện tại. Một số API phản hồi nhanh, một số API chậm hoặc giới hạn tần suất.
- **Độ phức tạp provider:** resource có schema lớn, nhiều data source hoặc nhiều thao tác đọc có thể làm plan lâu hơn.
- **Đồ thị phụ thuộc:** nhiều phụ thuộc chặt chẽ làm giảm khả năng thực hiện song song và tăng độ khó khi thay đổi.
- **Khóa state:** các thao tác ghi vào cùng state thường phải tuần tự hóa. Nhiều pipeline cùng chờ một khóa sẽ tạo tranh chấp.
- **Dung lượng state và plan:** state lớn làm tăng chi phí tải, giải mã, xử lý và lưu artifact.
- **Mức độ thay đổi:** nhiều resource thay đổi cùng lúc có thể làm plan dài và tăng số thao tác API trong apply.
- **Phạm vi quyền:** một state chứa nhiều miền sở hữu có thể buộc phải cấp quyền rộng cho nhiều người hoặc pipeline.

Nên đo thời gian `terraform init`, refresh/plan, thời gian chờ khóa và apply theo từng root module. Ghi lại xu hướng qua nhiều lần chạy thay vì quyết định từ một lần plan bất thường. Nếu một state chậm do API provider hoặc mạng, tách state có thể không giải quyết nguyên nhân gốc.

Số lượng resource có thể là dấu hiệu cần đánh giá lại khi state ngày càng lớn, nhưng quyết định cuối cùng cần cân nhắc cả lợi ích giảm phạm vi thay đổi và chi phí điều phối giữa các state.

## 4. So sánh một state lớn và nhiều state theo miền sở hữu

| Tiêu chí | Một state lớn | Nhiều state theo miền sở hữu |
| --- | --- | --- |
| Phụ thuộc nội bộ | Có thể tham chiếu trực tiếp trong cùng đồ thị Terraform | Cần hợp đồng dữ liệu giữa các root module |
| Plan/apply | Một lần chạy có thể tác động nhiều miền | Có thể chạy độc lập theo miền |
| Phạm vi quyền | Thường cần quyền đọc/ghi state rộng hơn | Có thể giới hạn quyền theo state |
| Tranh chấp khóa | Nhiều nhóm cùng state có thể phải chờ nhau | Tranh chấp được phân tán theo từng state |
| Blast radius | Một apply có thể bao phủ nhiều hệ thống | Thay đổi thường giới hạn trong một miền |
| Điều phối | Ít pipeline hơn, nhưng plan có thể lớn | Cần pipeline và thứ tự giữa các miền |
| Độ phức tạp | Ít hợp đồng liên state | Cần quản lý output, version và phụ thuộc |
| Di chuyển tài nguyên | Thường đơn giản hơn khi còn một state | Cần quy trình chuyển quyền sở hữu giữa state |

Không có lựa chọn nào luôn tốt hơn. Một state duy nhất có lợi khi các resource luôn được thay đổi cùng nhau và có cùng nhóm vận hành. Nhiều state phù hợp khi nhóm tài nguyên có quyền, vòng đời hoặc lịch triển khai khác nhau. Tránh chia nhỏ đến mức mỗi resource có một state riêng vì chi phí hợp đồng, pipeline, quyền truy cập và xử lý sự cố sẽ tăng nhanh.

## 5. Ví dụ phân chia theo tầng nền tảng

Giả sử một tổ chức có ba tầng:

- Foundation tạo network và lưu thông tin kết nối dùng chung.
- Platform tạo cluster Kubernetes trong network đó.
- Workloads triển khai namespace và ứng dụng lên cluster.

Sơ đồ phụ thuộc:

```mermaid
flowchart TD
    A[Foundation state] -->|network outputs| B[Platform state]
    B -->|cluster connection contract| C[Workloads state]
    C --> D[Application resources]
    B --> E[Cluster resources]
    A --> F[Network resources]
```

Mỗi state có một root module và một backend key riêng. Ví dụ backend S3:

```hcl
# foundation/backend.tf
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "foundation/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

```hcl
# platform/backend.tf
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

```hcl
# workloads/backend.tf
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "workloads/payments/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Các giá trị bucket, key và region ở đây là ví dụ. Cấu hình backend cần tuân theo loại backend, phiên bản Terraform và cơ chế khóa mà tổ chức thực sự sử dụng. Với backend S3, cần xác minh khả năng hỗ trợ locking bằng lock file trong phiên bản Terraform đang chạy và cấp quyền cần thiết cho cả state object lẫn lock object. Không sao chép cấu hình ví dụ vào môi trường thật nếu chưa kiểm tra backend hiện tại.

Backend được khai báo trong từng root module. Khi khởi tạo lần đầu hoặc thay đổi backend, Terraform cần `terraform init` với cấu hình tương ứng. Backend block không hỗ trợ tham chiếu biến Terraform thông thường; thông tin thay đổi theo môi trường có thể được truyền qua `-backend-config` hoặc cơ chế khởi tạo được chuẩn hóa của nhóm. Không đưa secret backend vào mã nguồn.

## 6. Thiết kế hợp đồng đầu ra giữa các state

Khi tách state, một root module không còn tham chiếu trực tiếp resource của root module khác. Cần công bố một tập dữ liệu đầu ra ổn định để state tiêu thụ biết cách kết nối với phần phụ thuộc.

Ví dụ foundation công bố thông tin network:

```hcl
output "network_id" {
  description = "ID network dùng chung"
  value       = aws_vpc.shared.id
}

output "private_subnet_ids" {
  description = "Danh sách subnet riêng cho workload"
  value       = aws_subnet.private[*].id
}
```

Platform có thể đọc output từ foundation qua `terraform_remote_state`:

```hcl
data "terraform_remote_state" "foundation" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "foundation/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_eks_cluster" "main" {
  name = "platform-cluster"

  # Các cấu hình IAM và node group được lược bỏ trong ví dụ.
  vpc_config {
    subnet_ids = data.terraform_remote_state.foundation.outputs.private_subnet_ids
  }
}
```

Ví dụ minh họa hợp đồng giữa hai state. Trong cấu hình thực tế, resource cluster còn cần role, security group, phiên bản Kubernetes và các thuộc tính bắt buộc khác. Cần kiểm tra schema của provider đang khóa.

`terraform_remote_state` thuận tiện nhưng có một giới hạn bảo mật quan trọng: để đọc outputs, người dùng hoặc pipeline cần quyền truy cập state snapshot ở backend. State snapshot có thể chứa nhiều thuộc tính nhạy cảm hơn các output được công bố. Vì vậy, không nên coi việc chỉ khai báo một output là ranh giới bảo mật giữa các nhóm.

Nếu consumer chỉ cần một vài giá trị kết nối, có thể công bố chúng qua một kênh có quyền hẹp hơn như parameter store, secret manager, service catalog hoặc artifact có kiểm soát. Ví dụ, foundation có thể ghi network ID và subnet IDs vào parameter store; platform chỉ được đọc các parameter cần thiết. Cách này giảm nhu cầu cấp quyền đọc toàn bộ state.

Hợp đồng output nên:

- Có tên rõ nghĩa và mô tả mục đích.
- Chỉ công bố dữ liệu consumer thực sự cần.
- Tránh đưa secret hoặc thông tin định danh nhạy cảm vào output không cần thiết.
- Duy trì tính tương thích khi thay đổi cấu trúc.
- Có quy ước version hoặc quy trình thông báo khi output bị đổi tên hay xóa.
- Ghi rõ producer, consumer và người chịu trách nhiệm.

Không nên để consumer phụ thuộc vào hàng chục thuộc tính nội bộ của producer. Hợp đồng càng nhỏ thì producer càng có thể tái cấu trúc resource bên trong mà không làm hỏng các state khác.

## 7. Phân biệt state với workspace và module

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Mục đích | Có tạo ranh giới state độc lập không? |
| --- | --- | --- |
| Module con | Tái sử dụng và tổ chức cấu hình HCL | Không, module con được quản lý trong state của root module gọi nó |
| Workspace | Duy trì nhiều state riêng cho cùng một cấu hình root module | Có state riêng theo workspace, nhưng không tự tạo ranh giới quyền truy cập mạnh |
| Root module/backend key riêng | Tách cấu hình, backend và vòng đời triển khai | Có, khi mỗi root module dùng state/backend riêng |

Workspace hữu ích khi cùng một cấu hình cần triển khai nhiều bản sao có cấu trúc tương tự, ví dụ môi trường thử nghiệm ngắn hạn. Tuy nhiên, workspace trong cùng backend thường chia sẻ cơ chế truy cập và pipeline. Nếu production cần quyền truy cập, phê duyệt hoặc lịch triển khai khác staging, nên cân nhắc root module/backend/state tách biệt và quyền IAM riêng.

Module con giúp chia cấu hình thành thành phần tái sử dụng nhưng không làm giảm kích thước state của root module. Nếu mục tiêu là tách quyền sở hữu hoặc giảm blast radius, chỉ chuyển code vào thư mục module con sẽ không đạt mục tiêu đó.

## 8. Quản lý phụ thuộc giữa các state

Terraform xây dựng đồ thị phụ thuộc bên trong một lần chạy. Đồ thị đó không tự điều phối các state độc lập. Nếu platform phụ thuộc foundation, pipeline hoặc hệ thống orchestration phải bảo đảm foundation đã được tạo và outputs cần thiết đã sẵn sàng trước khi chạy platform.

Một quy trình điển hình:

1. Chạy plan/apply foundation khi có thay đổi network.
2. Kiểm tra outputs và trạng thái API của network.
3. Chạy plan/apply platform với hợp đồng đầu vào đã được xác nhận.
4. Chờ cluster API sẵn sàng và xác thực quyền truy cập.
5. Chạy plan/apply workloads.

Không nên để một state tự động chạy lại tất cả producer chỉ vì consumer cần đọc một output. Điều đó làm tăng quyền và có thể khiến thay đổi ở tầng nền tảng lan sang ứng dụng.

Phụ thuộc liên state cần được thiết kế một chiều. Nếu foundation cần output từ platform trong khi platform lại cần output từ foundation, hai state có thể tạo vòng phụ thuộc ở cấp pipeline. Hãy tách phần dữ liệu dùng chung thành hợp đồng độc lập hoặc điều chỉnh ranh giới sở hữu để loại bỏ chu trình.

Khi output producer thay đổi, consumer cần được kiểm tra và triển khai theo thứ tự phù hợp. Nên có kiểm thử hợp đồng hoặc bước xác minh schema output trước khi chạy consumer. Đối với dữ liệu ổn định như ID network, có thể giữ nguyên tên output trong thời gian dài và chỉ thay đổi khi có kế hoạch chuyển đổi.

## 9. Khóa state, chạy đồng thời và quyền truy cập

Locking bảo vệ state khỏi các thao tác ghi đồng thời. Mỗi state cần cơ chế khóa được backend hỗ trợ và được cấu hình đúng. Tuy nhiên, khóa của một state không tạo khóa giao dịch chung cho nhiều state.

Ví dụ, foundation và platform có thể bị cập nhật đồng thời vì chúng có state riêng. Nếu platform đang đọc network ID trong khi foundation thay đổi hoặc thay thế network, kết quả có thể không nhất quán. Pipeline phải điều phối thứ tự và kiểm tra điều kiện trước khi triển khai consumer.

Các nguyên tắc vận hành:

- Dùng backend có locking phù hợp và không tắt khóa để tăng tốc.
- Chỉ cho phép một luồng apply có quyền ghi vào mỗi state tại một thời điểm.
- Tách quyền đọc state khỏi quyền ghi nếu backend và quy trình cho phép.
- Cấp quyền theo nhóm sở hữu; pipeline của workload không nên có quyền ghi foundation nếu không cần.
- Bảo vệ state và plan như dữ liệu nhạy cảm; hạn chế quyền tải artifact.
- Ghi nhận người chạy, commit, workspace, backend key và thời điểm của từng lần apply.
- Thiết kế pipeline để consumer chỉ chạy khi producer ở trạng thái đã xác nhận.

Nếu backend hỗ trợ khóa, thao tác apply thường giữ khóa trong giai đoạn cần bảo vệ state. Thời gian giữ khóa kéo dài có thể do refresh chậm, provider API timeout hoặc nhiều thao tác nối tiếp. Hãy đo thời gian chờ khóa và thời gian thực thi để xác định vấn đề. Không tự xóa lock record hoặc dùng force-unlock khi chưa xác minh tiến trình sở hữu khóa đã dừng.

## 10. Tách state để giảm blast radius

Blast radius là phạm vi tài nguyên có thể bị ảnh hưởng bởi một thay đổi hoặc lỗi. Tách state theo chủ sở hữu và vòng đời giúp giới hạn tập resource mà một plan/apply có thể tác động. Tuy vậy, state riêng không tự bảo đảm an toàn nếu cùng một pipeline vẫn có quyền ghi tất cả state hoặc nếu các nhóm có thể thay đổi chung một đối tượng qua nhiều công cụ.

Một thiết kế tốt cần bảo đảm:

- Mỗi đối tượng hạ tầng có một state sở hữu vòng đời rõ ràng.
- Không có hai state cùng quản lý một resource thật.
- Quyền ghi state phù hợp với người chịu trách nhiệm.
- Consumer chỉ đọc dữ liệu cần thiết từ producer.
- Các bước triển khai và phá hủy được điều phối theo phụ thuộc.
- Các resource có quan hệ cần thay đổi cùng nhau vẫn được giữ trong cùng một đơn vị triển khai khi cần tính nhất quán.

Ví dụ, nếu một security group được dùng chung bởi nhiều ứng dụng, nên có một nhóm sở hữu security group và công bố ID hoặc hợp đồng cần thiết. Các workload không nên cùng khai báo resource đó trong state riêng của từng ứng dụng. Nếu từng ứng dụng cần rule riêng, hãy xác định rõ cách quản lý rule và giới hạn quyền thay đổi để tránh xung đột.

## 11. Quy trình di chuyển tài nguyên giữa các state

Chia một state hiện có thành nhiều state là thay đổi quyền sở hữu, không chỉ là di chuyển tệp HCL. Cần bảo đảm mỗi resource chỉ được một state quản lý khi hoàn tất. Vì các backend state riêng không có giao dịch nguyên tử chung, phải có cửa sổ bảo trì và kế hoạch khôi phục.

Quy trình tham khảo:

1. **Lập bản đồ sở hữu.** Liệt kê resource bằng `terraform state list`, xác định root module đích, owner, provider và phụ thuộc. Không dựa riêng vào tên thư mục để phân chia.
2. **Chọn nhóm di chuyển.** Ưu tiên nhóm có vòng đời và owner rõ ràng. Ghi lại resource address hiện tại và address đích.
3. **Chuẩn bị root module mới.** Tạo HCL mô tả đúng các đối tượng hiện hữu, cấu hình provider và backend key riêng. Chưa apply thay đổi tạo mới hoặc xóa.
4. **Lập kế hoạch phụ thuộc.** Xác định output/contract producer-consumer, quyền truy cập và thứ tự pipeline sau khi tách.
5. **Đóng băng apply.** Tạm dừng pipeline và thao tác thủ công trên cả state nguồn lẫn state đích. Lock từng state không ngăn hai state cùng quản lý một đối tượng.
6. **Sao lưu state.** Lưu bản sao state nguồn và state đích theo quy trình bảo mật, ghi serial, lineage, thời điểm và nơi lưu. State backup có thể chứa bí mật.
7. **Nhập đối tượng vào state đích.** Dùng import block hoặc `terraform import` theo phiên bản Terraform và resource provider. Kiểm tra ID import, provider và resource address.
8. **Xác minh state đích.** Chạy plan ở root module đích và kiểm tra không có thay đổi ngoài dự kiến. Điều chỉnh HCL để khớp với đối tượng hiện có trước khi tiếp tục.
9. **Bỏ quyền sở hữu ở state nguồn.** Sau khi state đích đã được xác nhận, dùng quy trình phù hợp để loại bỏ binding cũ khỏi state nguồn mà không xóa hạ tầng. Với CLI, `terraform state rm` chỉ xóa binding khỏi state; nó không xóa đối tượng thật. Phải kiểm tra chính xác address trước khi chạy.
10. **Xác minh cả hai phía.** State nguồn không còn quản lý resource đã chuyển; state đích quản lý đúng đối tượng; plan của cả hai không đề xuất tạo/xóa ngoài ý muốn.
11. **Mở lại pipeline.** Chỉ cho phép apply sau khi ownership map, contract và quyền truy cập đã được cập nhật.

Với Terraform 1.5 trở lên, import block có thể mô tả việc nhập resource trong cấu hình:

```hcl
import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}

resource "aws_vpc" "shared" {
  # Khai báo các thuộc tính mong muốn phù hợp với VPC hiện hữu.
  cidr_block = "10.40.0.0/16"
}
```

Đây là ví dụ minh họa; resource cần khai báo đầy đủ các thuộc tính phù hợp với đối tượng thật và schema provider đang dùng. Import block được xử lý khi chạy plan/apply theo quy trình Terraform, nên cần review plan và không apply trong cửa sổ di chuyển nếu chưa được phê duyệt.

`terraform state mv` và `moved` block thường dùng để đổi địa chỉ resource trong cùng một state, ví dụ khi chuyển resource vào module con hoặc đổi tên resource. Chúng không tự thiết lập một backend/state độc lập mới. Với việc chuyển quyền sở hữu sang state khác, cần quy trình import ở state đích và loại bỏ binding khỏi state nguồn theo kế hoạch đã kiểm soát.

Nếu quá trình di chuyển dừng giữa chừng, giữ nguyên trạng thái đóng băng, xác định resource hiện đang được state nào quản lý và đối chiếu backup. Không chạy apply ở cả hai state để “sửa” tình trạng trùng lặp. Khôi phục quyền sở hữu theo runbook và chỉ mở lại pipeline khi ánh xạ đã rõ ràng.

## 12. Những lỗi thiết kế thường gặp

| Lỗi thiết kế | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Chia state theo số lượng resource cố định | Các nhóm có vòng đời khác nhau vẫn bị trộn; state nhỏ nhưng phụ thuộc phức tạp | Xác định owner, vòng đời, quyền và phụ thuộc trước |
| Mỗi resource một state | Tăng số backend key, pipeline, output và điểm lỗi | Gom resource có cùng owner và vòng đời |
| Chỉ tạo module con rồi kỳ vọng có state riêng | Module con vẫn thuộc state root module | Tạo root module/backend riêng khi thực sự cần state độc lập |
| Dùng workspace làm ranh giới bảo mật | Quyền truy cập backend có thể vẫn cho phép đọc nhiều workspace | Tách backend, IAM role hoặc state key với quyền riêng |
| Hai state cùng quản lý một đối tượng | Các lần apply có thể ghi đè hoặc xóa lẫn nhau | Xác định một owner và hoàn tất chuyển giao state |
| Consumer đọc quá nhiều remote state | Phụ thuộc chặt và mở rộng quyền đọc state | Công bố output tối thiểu qua hợp đồng hoặc hệ thống cấu hình |
| Không điều phối pipeline liên state | Consumer chạy khi producer chưa sẵn sàng | Xây dựng thứ tự, kiểm tra output và readiness |
| Tách các resource cần thay đổi nguyên tử | Triển khai dở dang giữa nhiều state | Giữ các resource liên quan trong cùng đơn vị triển khai hoặc thiết kế orchestration có bước bù trừ |
| Dùng force-unlock tùy tiện | Có thể cho phép hai tiến trình cùng ghi state | Xác minh owner và tiến trình trước khi xử lý lock |

## 13. Đánh giá khi nào nên tách state

Hãy xem xét tách state khi có một hoặc nhiều dấu hiệu:

- Nhiều nhóm cần quyền apply độc lập và không nên có quyền ghi state của nhau.
- Nhóm tài nguyên có vòng đời hoặc lịch triển khai khác biệt rõ ràng.
- Một lần plan/apply ảnh hưởng đến phạm vi quá rộng so với thay đổi thường ngày.
- Tranh chấp khóa hoặc thời gian plan tăng do nhiều nhóm dùng chung state.
- Cần giới hạn dữ liệu nhạy cảm trong state theo miền sở hữu.
- Có thể xác định hợp đồng output nhỏ, ổn định giữa các nhóm.

Hãy giữ state chung khi các resource cần được thay đổi cùng nhau, có cùng owner và phụ thuộc chặt đến mức tách ra làm quy trình khó kiểm soát hơn. Nếu hiệu năng là vấn đề duy nhất, trước tiên đo refresh, API latency, concurrency và provider behavior. Có thể cần tối ưu provider, giảm data source dư thừa, điều chỉnh pipeline hoặc tăng năng lực API trước khi thay đổi kiến trúc state.

Một quyết định tách state nên đi kèm tài liệu ngắn ghi rõ:

- Phạm vi tài nguyên và owner.
- Backend, workspace và quyền truy cập.
- Contract outputs được công bố.
- Consumer và thứ tự triển khai.
- Cách khóa và điều phối apply.
- Quy trình import/migration và khôi phục.
- Chỉ số theo dõi plan time, lock wait và số lần thay đổi.

## 14. Bài tập tình huống

Một nền tảng đang dùng một state để quản lý network, cluster Kubernetes, DNS và workload của ba ứng dụng. Nhóm network chỉ triển khai vài lần mỗi tháng, nhóm platform nâng cấp cluster theo lịch riêng, còn nhóm ứng dụng triển khai nhiều lần mỗi ngày. Các pipeline của ứng dụng thường phải chờ khóa state dù chỉ thay image của một Deployment.

Hãy thiết kế lại ranh giới state:

1. Xác định owner và vòng đời của network, cluster, DNS và từng workload.
2. Chọn nhóm resource nào cần ở cùng state vì có phụ thuộc và cần thay đổi cùng nhau.
3. Đề xuất backend key và quyền truy cập cho mỗi state.
4. Chọn dữ liệu tối thiểu cần công bố từ network tới cluster, từ cluster tới workload.
5. Xác định pipeline nào chạy trước, điều kiện nào chứng minh producer đã sẵn sàng.
6. Viết kế hoạch di chuyển có thời gian đóng băng apply, backup state, import, loại bỏ binding cũ và xác minh.
7. Đề xuất các chỉ số để chứng minh việc tách state cải thiện thời gian chờ khóa và phạm vi tác động.

Một thiết kế có thể giữ network và DNS dùng chung trong state foundation, cluster trong state platform, và workload của mỗi ứng dụng trong state riêng nếu nhóm ứng dụng có quyền và lịch triển khai độc lập. Tuy nhiên, nếu DNS record được tạo và xóa cùng ứng dụng, nó có thể thuộc workload state. Hãy giải thích lựa chọn dựa trên owner, vòng đời và hợp đồng phụ thuộc thay vì chỉ dựa trên số resource.

## 15. Câu hỏi tự kiểm tra

1. Vì sao số lượng resource không đủ để xác định ranh giới state?
2. Phân biệt root module, module con và workspace trong quản lý state.
3. Một state riêng giúp giới hạn blast radius và quyền truy cập như thế nào?
4. Vì sao `terraform_remote_state` cần được đánh giá về quyền truy cập và dữ liệu nhạy cảm?
5. Tại sao locking của từng state không thay thế điều phối pipeline giữa nhiều state?
6. Phân biệt `terraform state mv` với việc chuyển quyền sở hữu resource sang một state khác.
7. Khi nào nên giữ nhiều resource trong cùng state để bảo đảm thay đổi đồng bộ?
8. Những bước nào cần hoàn tất trước khi mở lại apply sau một lần di chuyển state?

Việc phân chia state là quyết định về quyền sở hữu, vòng đời và vận hành. Khi ranh giới phản ánh cách tổ chức thực sự quản lý hạ tầng, Terraform có thể lập kế hoạch trong phạm vi phù hợp, giảm tranh chấp và giới hạn tác động của thay đổi. Khi ranh giới chỉ dựa trên một ngưỡng số lượng, chi phí điều phối và rủi ro phụ thuộc liên state có thể lớn hơn lợi ích hiệu năng.
