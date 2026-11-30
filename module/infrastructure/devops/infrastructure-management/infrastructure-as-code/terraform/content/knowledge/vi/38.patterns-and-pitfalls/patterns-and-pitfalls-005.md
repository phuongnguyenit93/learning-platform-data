# Tránh một state quá rộng hoặc quá nhiều state phụ thuộc vòng lặp

Trong chương **Mẫu thiết kế và lỗi thường gặp** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài học này trình bày cách chọn ranh giới Terraform state để hệ thống có thể thay đổi, vận hành và khôi phục một cách có kiểm soát. Một state quá rộng khiến nhiều nhóm và nhiều vòng đời triển khai dùng chung khóa, quyền truy cập và phạm vi ảnh hưởng. Ngược lại, chia state quá nhỏ có thể tạo ra mạng lưới phụ thuộc chặt chẽ, buộc các pipeline phải chạy theo thứ tự phức tạp và thậm chí tạo ra vòng lặp giữa các state.

Thiết kế tốt cần cân bằng ba yếu tố: mỗi state có một phạm vi sở hữu rõ ràng, các state trao đổi với nhau qua hợp đồng đầu ra ổn định, và quan hệ phụ thuộc giữa chúng tạo thành đồ thị có hướng không chu trình (DAG). Terraform xây dựng đồ thị phụ thuộc trong từng lần plan của một state; các state độc lập không tự chia sẻ một đồ thị triển khai chung. Vì vậy, ranh giới state cũng là ranh giới điều phối, bảo mật, khóa và khôi phục mà nhóm phải chủ động thiết kế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tác động của state quá rộng và state bị phân mảnh quá mức.
- Chọn ranh giới state dựa trên vòng đời, quyền sở hữu, tần suất thay đổi, bảo mật và phụ thuộc.
- Phân biệt module Terraform với state và hiểu giới hạn của CLI workspace.
- Thiết kế luồng phụ thuộc một chiều, nhận diện và tháo gỡ phụ thuộc vòng giữa các state.
- Chia sẻ dữ liệu giữa state qua output có hợp đồng rõ ràng và lựa chọn cơ chế phù hợp với yêu cầu bảo mật.
- Lập kế hoạch tách hoặc gộp state, kiểm tra plan và tránh để hai state cùng quản lý một tài nguyên.

## 1. State là ranh giới quản lý và vận hành

Terraform state ánh xạ địa chỉ tài nguyên trong cấu hình tới đối tượng thực tế trên nền tảng đích. State còn lưu các thuộc tính cần thiết để Terraform lập kế hoạch thay đổi. Mỗi lần `plan`, `apply`, refresh hoặc thao tác state đều làm việc với state của root module và backend đang được chọn.

Khi nhiều thành phần không liên quan cùng nằm trong một state, một thay đổi nhỏ có thể phải chờ khóa của toàn bộ state. Người có quyền đọc state có thể nhìn thấy dữ liệu của nhiều hệ thống hơn mức cần thiết. Một lỗi trong quá trình apply hoặc một lần khôi phục state cũng có thể ảnh hưởng tới nhiều nhóm tài nguyên cùng lúc.

Khi mỗi nhóm tài nguyên được tách thành một state riêng dù chúng có quan hệ phụ thuộc dày đặc, nhóm vận hành phải quản lý nhiều backend key, quyền truy cập, pipeline, bản sao lưu và lịch triển khai. Thay đổi ở một state có thể yêu cầu cập nhật liên tiếp các state khác. Nếu các state tham chiếu đầu ra của nhau theo hai chiều, việc triển khai sẽ tạo thành vòng phụ thuộc mà không có thứ tự an toàn.

| Thiết kế | Lợi ích | Chi phí hoặc rủi ro |
|---|---|---|
| Một state lớn cho nhiều hệ thống | Ít backend key và ít bước điều phối | Khóa dùng chung, quyền đọc rộng, plan lớn, phạm vi sự cố và khôi phục lớn |
| Một state cho từng tài nguyên nhỏ | Phạm vi mỗi state hẹp | Quá nhiều hợp đồng liên kết, pipeline phức tạp, nhiều thao tác đồng bộ và khó thay đổi cùng lúc |
| State theo ranh giới sở hữu và vòng đời | Phạm vi thay đổi và quyền truy cập rõ, phụ thuộc có thể tổ chức thành DAG | Cần thiết kế hợp đồng giữa các state và quy trình triển khai theo lớp |

Không có số lượng state tối ưu cho mọi hệ thống. Ranh giới hợp lý là nơi một nhóm có thể quản lý một tập tài nguyên có vòng đời và trách nhiệm tương đối thống nhất, đồng thời cung cấp những giá trị ổn định cho các nhóm phụ thuộc.

## 2. Chọn ranh giới state theo tiêu chí nào?

Không nên tách state chỉ vì một loại tài nguyên có một block HCL riêng, hoặc gộp tất cả vào một state chỉ để giảm số thư mục. Hãy đánh giá các tiêu chí sau cùng nhau.

### Vòng đời và tần suất thay đổi

Những tài nguyên thường được tạo, nâng cấp và hủy cùng nhau có thể phù hợp trong một state. Ví dụ, một cụm ứng dụng và các thành phần gắn chặt với cụm đó có thể được quản lý cùng nhau nếu cùng nhóm sở hữu và cùng quy trình phát hành.

Ngược lại, mạng nền tảng dùng chung cho nhiều ứng dụng thường có vòng đời dài hơn. Thay đổi cấu hình ứng dụng hàng ngày không nên buộc pipeline phải lập kế hoạch trên toàn bộ mạng nền tảng. Tách mạng thành state riêng giúp nhóm ứng dụng nhận các ID mạng đã được công bố và không cần có quyền ghi vào state của mạng.

### Quyền sở hữu và quyền truy cập

State là một đơn vị bảo mật quan trọng vì state có thể chứa giá trị nhạy cảm. Nếu hai nhóm có quyền đọc khác nhau, hoặc một nhóm được phép thay đổi nhưng nhóm kia chỉ được sử dụng đầu ra, nên cân nhắc tách state. Quyền đọc state từ xa có thể rộng hơn quyền xem một vài output được công bố trong mã Terraform.

Ranh giới sở hữu cần trả lời được: nhóm nào chịu trách nhiệm thay đổi tài nguyên, ai được chạy apply, ai xử lý drift, ai sao lưu và ai khôi phục khi có sự cố. Một tài nguyên không nên đồng thời thuộc quyền quản lý của hai state.

### Phụ thuộc và khả năng thay đổi độc lập

Các tài nguyên có quan hệ phụ thuộc dày đặc, cần thay đổi nguyên tử hoặc thường xuyên được cập nhật cùng nhau có thể nên ở cùng một state. Các thành phần có thể tiêu thụ thông tin ổn định qua output hoặc API và thay đổi độc lập phù hợp hơn với các state khác nhau.

Nếu tách hai tài nguyên mà hầu như lần nào thay đổi tài nguyên A cũng phải cập nhật B, việc tách có thể chỉ chuyển độ phức tạp từ đồ thị Terraform sang pipeline. Hãy xem xét lại ranh giới hoặc tạo một giao diện ổn định giữa chúng.

### Quy mô, khóa và phạm vi sự cố

State lớn có thể làm tăng thời gian đọc, refresh và lập kế hoạch, đồng thời tăng khả năng nhiều người phải chờ cùng một khóa. Tách state theo nhóm thay đổi độc lập giúp giảm cạnh tranh khóa và giới hạn tác động của một lần apply. Tuy nhiên, mỗi state mới cũng cần backend, chính sách truy cập, retention, cảnh báo và quy trình phục hồi tương ứng.

### Môi trường và yêu cầu tuân thủ

Development, staging và production thường cần state riêng để phân tách quyền, dữ liệu và lịch triển khai. Nếu các môi trường cần tài khoản cloud, subscription, project, vùng hoặc chính sách mã hóa khác nhau, dùng backend key và quyền truy cập độc lập. Chỉ đổi CLI workspace không tạo ra ranh giới bảo mật tương đương với các backend hoặc tài khoản được tách biệt.

## 3. Module, workspace và state có vai trò khác nhau

Ba khái niệm này thường bị nhầm lẫn khi thiết kế dự án:

| Khái niệm | Giải quyết vấn đề gì? | Có tạo state độc lập không? |
|---|---|---|
| Module | Tổ chức và tái sử dụng cấu hình HCL | Không. Module con thông thường dùng chung state của root module |
| CLI workspace | Dùng nhiều state cho cùng một cấu hình và backend | Có state riêng theo workspace, nhưng không tự tạo ranh giới quyền truy cập hoặc vòng đời độc lập |
| Backend key/root configuration riêng | Tách nơi lưu state và quy trình vận hành | Có, nếu cấu hình backend và quyền được thiết kế độc lập |

Chia một cấu hình lớn thành nhiều module giúp mã dễ đọc và tái sử dụng, nhưng không làm giảm phạm vi state. Nếu các module cùng được gọi từ một root module, Terraform vẫn lập một đồ thị và ghi vào cùng state. Muốn có ranh giới state độc lập, cần có các root configuration hoặc đơn vị triển khai riêng, mỗi đơn vị dùng backend key và quyền truy cập phù hợp.

CLI workspace có ích khi cùng một cấu hình được triển khai thành các bản sao tương tự trong một backend. Tuy nhiên, các workspace thường dùng chung cấu hình backend, cơ chế xác thực và quyền truy cập lưu trữ. Workspace không phải ranh giới bảo mật mạnh cho các môi trường có yêu cầu phân quyền khác nhau. Cần kiểm tra mô hình workspace của dự án trước khi chọn nó làm ranh giới môi trường.

## 4. Thiết kế đồ thị phụ thuộc một chiều

Khi tách state, hãy vẽ quan hệ phụ thuộc trước khi tạo backend key. Một cấu trúc phổ biến là các lớp nền tảng có vòng đời dài cung cấp thông tin cho các lớp phía trên:

```mermaid
flowchart TD
    A[Foundation: tài khoản, DNS zone, danh tính dùng chung] --> B[Network: VPC, subnet, route]
    B --> C[Platform: cluster, node pool, add-on]
    C --> D[Workloads: namespace, ứng dụng, dịch vụ]
    A --> D
```

Trong sơ đồ này, mỗi state công bố một tập đầu ra cần thiết cho lớp kế tiếp. Thay đổi mạng có thể yêu cầu đánh giá lại platform, nhưng thay đổi workload thông thường không cần sửa state mạng. Pipeline triển khai theo thứ tự từ nền tảng lên workload; khi hủy, thứ tự thường đi ngược lại sau khi đã xử lý các thành phần phụ thuộc.

Một đồ thị phụ thuộc tốt có các đặc điểm:

- Các mũi tên thể hiện rõ state nào cung cấp thông tin cho state nào.
- Quan hệ phụ thuộc chủ yếu đi theo một chiều, từ lớp nền tảng tới lớp tiêu thụ.
- Đầu ra giữa các state có số lượng nhỏ, ý nghĩa rõ và ít thay đổi.
- Không có hai state phải đọc output của nhau để cùng hoàn thành một lần triển khai.
- Mỗi tài nguyên có một state sở hữu duy nhất.

Terraform tự xây dựng dependency graph trong phạm vi một lần plan. Nếu state `platform` đọc output của state `network`, Terraform không tự đảm bảo pipeline đã apply `network` phiên bản mới nhất trước khi chạy `platform`. Đó là trách nhiệm của bộ điều phối CI/CD hoặc quy trình phát hành. Tách state đồng nghĩa với việc phải thiết kế thứ tự triển khai và cách xử lý lỗi giữa các bước.

## 5. Chia sẻ dữ liệu giữa các state qua hợp đồng đầu ra

State nguồn nên công bố những thông tin mà state tiêu thụ thực sự cần. Ví dụ, state mạng có thể cung cấp VPC ID và danh sách subnet riêng tư cho state triển khai cluster.

Trong root configuration của state mạng:

```hcl
output "network_contract" {
  description = "Thông tin mạng được công bố cho các state tiêu thụ"
  value = {
    vpc_id             = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
  }
}
```

Trong root configuration của state cluster:

```hcl
variable "state_bucket" {
  type        = string
  description = "Bucket lưu Terraform state của nền tảng"
}

variable "aws_region" {
  type        = string
  description = "Vùng chứa state và hạ tầng"
}

data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.state_bucket
    key    = "network/prod/terraform.tfstate"
    region = var.aws_region
  }
}

module "cluster" {
  source = "./modules/cluster"

  vpc_id             = data.terraform_remote_state.network.outputs.network_contract.vpc_id
  private_subnet_ids = data.terraform_remote_state.network.outputs.network_contract.private_subnet_ids
}
```

Ví dụ minh họa một state mạng lưu ở S3 và một state cluster đọc output của nó. Cần cấu hình xác thực backend theo môi trường chạy, không nhúng access key hoặc secret vào HCL. Root module tiêu thụ cần được chạy sau khi state mạng đã được khởi tạo và có output tương ứng.

`terraform_remote_state` thuận tiện để đọc output, nhưng người dùng dữ liệu nguồn cần có quyền đọc object state. Trong nhiều backend, quyền đó đồng nghĩa có thể đọc toàn bộ nội dung state, bao gồm các giá trị nhạy cảm không được công bố thành output. Nếu các nhóm có mức tin cậy khác nhau, hãy cân nhắc một giao diện dữ liệu hẹp hơn như tham số trong Parameter Store, DNS, secret manager, API nội bộ hoặc data source của provider. Không xuất bí mật trong output chỉ để truyền giữa các state.

### Hợp đồng output cần ổn định

Output giữa các state là một giao diện mà state tiêu thụ phụ thuộc vào. Hãy đặt tên có ý nghĩa, mô tả mục đích, giữ kiểu dữ liệu rõ ràng và chỉ công bố các trường cần thiết. Thay đổi tên output hoặc cấu trúc object có thể làm hỏng consumer dù tài nguyên nền tảng vẫn hoạt động.

Khi cần thay đổi hợp đồng, có thể triển khai theo giai đoạn: thêm output mới, cập nhật consumer để đọc output mới, xác nhận các consumer đã chuyển đổi, rồi mới xóa output cũ. Với các thay đổi lớn, ghi rõ phiên bản hợp đồng hoặc duy trì hai dạng output trong thời gian chuyển tiếp.

Không nên dùng output để chia sẻ dữ liệu chỉ vì tiện. Nếu consumer có thể tra cứu một tài nguyên ổn định bằng data source và có quyền phù hợp, việc tra cứu trực tiếp có thể giảm sự phụ thuộc vào cấu trúc state nguồn. Tuy nhiên, cần chọn một nguồn sự thật duy nhất và tránh để cấu hình vừa đọc output vừa tự tra cứu cùng một tài nguyên theo cách không nhất quán.

## 6. Nhận diện và tháo gỡ phụ thuộc vòng

Phụ thuộc vòng xuất hiện khi hai state cần thông tin của nhau để triển khai. Ví dụ, state `network` xuất subnet ID cho state `platform`, trong khi state `network` lại cần một role ARN chỉ được tạo trong state `platform` để hoàn tất cấu hình mạng. Khi đó:

```mermaid
flowchart LR
    A[State network] -->|subnet IDs| B[State platform]
    B -->|role ARN| A
```

Không có thứ tự triển khai nào giải quyết được vòng lặp này nếu cả hai đầu ra đều chỉ có sau khi state tương ứng apply thành công. Chạy `network` trước thì thiếu role ARN; chạy `platform` trước thì thiếu subnet ID. Retry pipeline không giải quyết được thiết kế vòng.

### Cách 1: Tách thành phần dùng chung thành state nền tảng

Nếu cả hai state cần một tài nguyên dùng chung, đưa quyền sở hữu tài nguyên đó vào một state nền tảng có vòng đời phù hợp. Hai state tiêu thụ cùng đọc đầu ra từ state nền tảng; state nền tảng không đọc ngược output của consumer.

Ví dụ, nếu nhiều ứng dụng cần private DNS zone, state foundation sở hữu zone và công bố zone ID. Các state ứng dụng tạo record của riêng mình trong zone đó. Foundation không cần đọc địa chỉ IP hay tên service do ứng dụng tạo ra để tiếp tục tồn tại.

### Cách 2: Đảo chiều trách nhiệm sở hữu

Đôi khi vòng lặp xuất hiện vì một state đang quản lý tài nguyên thuộc về nhóm khác. Hãy chuyển quyền sở hữu sang state có vòng đời và trách nhiệm phù hợp hơn. Ví dụ, state mạng không nên phải quản lý IAM role chỉ dành cho một workload nếu role đó có thể thuộc state danh tính hoặc workload.

### Cách 3: Truyền đầu vào ở thời điểm triển khai

Nếu một giá trị không cần được state nguồn quản lý, có thể truyền nó vào consumer từ pipeline, hệ thống cấu hình hoặc API được kiểm soát. Điều này phù hợp với dữ liệu môi trường hoặc định danh đã được cấp bởi quy trình khác. Cần ghi rõ nguồn sự thật, xác thực kiểu và kiểm tra giá trị trước khi plan.

### Cách 4: Dùng data source để tra cứu tài nguyên ổn định

Consumer có thể dùng data source của provider để tra cứu một tài nguyên đã tồn tại, thay vì đọc toàn bộ state của producer. Cách này hữu ích khi tài nguyên có tên hoặc ID ổn định và API có thể truy vấn. Tuy nhiên, cần đảm bảo quyền đọc, bộ lọc đủ cụ thể và kết quả không mơ hồ giữa các môi trường.

Không giải quyết phụ thuộc vòng bằng cách sao chép thủ công output giữa các file `.tfvars` mà không có quy trình đồng bộ. Cách làm đó chỉ che giấu vòng lặp, tạo ra giá trị cũ và làm mất dấu nguồn sự thật.

## 7. Dấu hiệu một dự án đang gộp hoặc tách state chưa hợp lý

| Dấu hiệu quan sát được | Vấn đề có thể có | Hướng xem xét |
|---|---|---|
| Pipeline thường xuyên chờ state lock dù thay đổi ở các hệ thống khác nhau | Nhiều nhóm dùng chung state lớn | Tách theo nhóm sở hữu và vòng đời độc lập |
| Plan mất nhiều thời gian dù thay đổi rất nhỏ | State chứa nhiều tài nguyên không liên quan hoặc refresh quá rộng | Xem lại phạm vi root module và ranh giới state |
| Một nhóm cần quyền đọc state của nhiều hệ thống chỉ để lấy một ID | Hợp đồng giữa các state quá rộng | Công bố dữ liệu hẹp qua output hoặc hệ thống cấu hình |
| Thay đổi một output làm hỏng nhiều pipeline | Consumer phụ thuộc chặt vào cấu trúc output | Ổn định hợp đồng, thêm output mới theo giai đoạn |
| Một lần triển khai cần chạy nhiều state theo chuỗi dài | Phân mảnh quá mức hoặc phụ thuộc quá dày | Gộp các thành phần cùng vòng đời hoặc giảm số cạnh phụ thuộc |
| Hai state đọc output của nhau | Phụ thuộc vòng | Tách tài nguyên chung hoặc chuyển trách nhiệm sở hữu |
| Hai state cùng khai báo một tài nguyên thực tế | Trùng quyền sở hữu | Chọn một state duy nhất và lập kế hoạch chuyển ownership |
| Một thay đổi ở dev có thể tác động tới production | Ranh giới môi trường hoặc quyền chưa tách tốt | Tách backend, key, credentials và pipeline theo môi trường |

Không nên dùng số lượng tài nguyên hay số dòng HCL làm tiêu chí duy nhất. Một state có nhiều tài nguyên vẫn có thể hợp lý nếu chúng thuộc cùng một hệ thống và thay đổi cùng nhau. Một state nhỏ cũng có thể thiết kế kém nếu nó cần đọc nhiều output, phụ thuộc vào nhiều pipeline và không có khả năng triển khai độc lập.

## 8. Quy trình tách state an toàn

Tách state là thay đổi quyền sở hữu Terraform đối với các tài nguyên đang tồn tại. Nếu thực hiện thiếu kiểm soát, Terraform có thể đề xuất tạo lại hoặc xóa tài nguyên, hoặc hai state có thể cùng quản lý một đối tượng. Hãy thực hiện theo trình tự:

1. **Kiểm kê state hiện tại.** Ghi lại backend, workspace, lineage, serial, danh sách resource address, ID thực tế, module, dependency và nhóm đang sở hữu.
2. **Chọn ranh giới mới.** Xác định tài nguyên nào thuộc state nguồn, state đích, và đầu ra nào cần công bố. Vẽ DAG mới để phát hiện phụ thuộc vòng trước khi thay đổi cấu hình.
3. **Chuẩn bị consumer và producer.** Tạo hợp đồng output tối thiểu, quyền đọc cần thiết và thứ tự triển khai. Không công bố dữ liệu bí mật.
4. **Đóng băng các writer.** Tạm dừng apply và các thao tác state liên quan. Xác nhận lock đã được giải phóng theo quy trình và không có pipeline khác đang chạy.
5. **Sao lưu và ghi nhận metadata.** Giữ bản state đầy đủ trước khi chuyển, bảo vệ file và ghi lại lineage/serial để có thể đối chiếu.
6. **Chuyển quyền sở hữu tài nguyên.** Dùng quy trình di chuyển state hoặc import phù hợp với backend và phiên bản Terraform. Nếu chuyển bằng import, phải phối hợp việc thêm tài nguyên vào state đích và bỏ ánh xạ khỏi state nguồn để cuối cùng chỉ còn một state quản lý đối tượng. Không chạy apply ở cả hai state trong giai đoạn chuyển tiếp.
7. **Kiểm tra riêng từng state.** Plan state nguồn để xác nhận nó không còn định tạo, thay thế hoặc xóa tài nguyên đã chuyển. Plan state đích để xác nhận các tài nguyên được nhận diện đúng và không bị đề xuất tạo mới ngoài dự kiến.
8. **Kiểm tra điều phối.** Chạy thử pipeline theo thứ tự DAG, xác nhận output producer đã tồn tại trước khi consumer chạy và đánh giá cách xử lý khi một bước thất bại.
9. **Mở lại triển khai và lưu hồ sơ.** Ghi lại state ownership mới, backend key, output contract, quyền truy cập và kế hoạch quay lui. Chỉ mở lại các writer sau khi hai phía đã được xác minh.

Nếu chỉ đổi địa chỉ tài nguyên trong cùng một state khi tái cấu trúc module, `moved` block hoặc `terraform state mv` có thể giúp giữ nguyên ánh xạ. Đây là refactor địa chỉ trong state; nó không tự tạo backend hay ranh giới state mới. Di chuyển tài nguyên giữa hai backend độc lập cần quy trình riêng và phải theo dõi việc chuyển ownership ở cả hai phía.

## 9. Ví dụ lựa chọn kiến trúc

Một nhóm quản lý nền tảng AWS cho nhiều sản phẩm. Mạng VPC và subnet thay đổi vài lần mỗi năm, Kubernetes cluster được nâng cấp theo lịch nền tảng, còn ứng dụng phát hành nhiều lần mỗi tuần. Ba nhóm có quyền truy cập và lịch triển khai khác nhau.

Một cấu trúc hợp lý có thể gồm:

| State | Tài nguyên sở hữu | Output công bố |
|---|---|---|
| `foundation-prod` | Tài nguyên dùng chung, DNS zone, cấu hình nền tảng tài khoản | Zone ID, định danh nền tảng cần thiết |
| `network-prod` | VPC, subnet, route, gateway, security boundary dùng chung | VPC ID, subnet IDs, thông tin mạng ổn định |
| `platform-prod` | Kubernetes cluster, node pool, add-on nền tảng | Cluster endpoint/ID và thông tin kết nối không bí mật cần thiết |
| `orders-prod` | Namespace, service và tài nguyên hạ tầng riêng của ứng dụng orders | Endpoint hoặc định danh dịch vụ được công bố |
| `billing-prod` | Namespace, service và tài nguyên hạ tầng riêng của ứng dụng billing | Endpoint hoặc định danh dịch vụ được công bố |

Các ứng dụng tiêu thụ thông tin mạng và platform theo hợp đồng. Thay đổi cấu hình `orders` không cần khóa state `billing`. Nhóm network có thể cập nhật subnet mà không phải quản lý cấu hình ứng dụng. Pipeline thực hiện foundation trước network, network trước platform và platform trước workload. Nếu một workload cần thông tin của workload khác, hãy đánh giá xem đó có phải dữ liệu dịch vụ nên được trao đổi qua DNS hoặc service registry hay không, thay vì buộc hai Terraform state phụ thuộc trực tiếp vào nhau.

Kiến trúc này chỉ là ví dụ. Nếu một sản phẩm có một nhóm nhỏ sở hữu cả mạng, cluster và workload, thay đổi cùng một lịch và cần triển khai đồng bộ, gộp một số lớp có thể đơn giản hơn. Quyết định nên dựa trên quyền sở hữu, vòng đời, bảo mật và cấu trúc phụ thuộc thực tế.

## 10. Tự kiểm tra

1. Vì sao chia một root module thành nhiều module con không tự làm giảm phạm vi Terraform state?
2. Trong trường hợp nào một state lớn làm tăng rủi ro vận hành và bảo mật?
3. Vì sao tách mỗi tài nguyên thành một state riêng có thể làm quy trình triển khai phức tạp hơn?
4. Nếu state `network` cần output từ `platform` trong khi `platform` cũng cần output từ `network`, có thể tháo gỡ vòng phụ thuộc bằng những cách nào?
5. Khi tách tài nguyên sang state mới, cần xác minh điều gì để tránh hai state cùng quản lý một đối tượng?

Hãy chọn ranh giới state theo quyền sở hữu và vòng đời của tài nguyên. Giữ các phụ thuộc giữa state đi theo một chiều, công bố dữ liệu qua hợp đồng ổn định và kiểm tra cả state nguồn lẫn state đích trước khi mở lại pipeline. Cách tổ chức đó giúp Terraform quản lý hạ tầng có thể mở rộng mà vẫn giữ được khả năng kiểm soát thay đổi và khôi phục.
