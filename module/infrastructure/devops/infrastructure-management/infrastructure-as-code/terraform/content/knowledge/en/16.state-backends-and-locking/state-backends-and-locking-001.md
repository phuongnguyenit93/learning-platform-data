# Phân biệt backend cục bộ với backend từ xa

Terraform cần một nơi lưu state để ghi nhớ các resource mà cấu hình đang quản lý và liên kết địa chỉ Terraform với đối tượng thực tế. Backend quyết định Terraform lưu state ở đâu và cung cấp những cơ chế nào để đọc, ghi, khóa state. Lựa chọn backend ảnh hưởng trực tiếp tới khả năng cộng tác, sao lưu, phục hồi và bảo vệ dữ liệu hạ tầng.

Backend cục bộ (local backend) lưu state trên hệ thống tệp của máy chạy Terraform. Backend từ xa (remote backend) lưu state ở một dịch vụ hoặc kho lưu trữ bên ngoài, chẳng hạn Amazon S3, Azure Blob Storage, Google Cloud Storage hoặc HCP Terraform. Mỗi loại có đặc điểm riêng về vận hành và bảo mật; backend từ xa thường phù hợp hơn khi nhiều người hoặc pipeline cùng quản lý một hạ tầng.

Bài học này giải thích cách hai loại backend hoạt động, khi nào nên dùng từng loại, các yêu cầu về locking và bảo vệ state, cùng quy trình chuyển state từ local backend sang remote backend.

## 1. Backend giữ vai trò gì trong Terraform?

Terraform dùng state để theo dõi tài nguyên đã được tạo hoặc tiếp nhận vào phạm vi quản lý. State chứa địa chỉ resource, định danh từ provider, các thuộc tính và metadata cần cho những lần plan/apply tiếp theo.

Backend xác định nơi và cách state được lưu trữ. Luồng xử lý khái quát:

~~~mermaid
flowchart TD
    A["Terraform CLI"] --> B["Đọc cấu hình HCL"]
    A --> C["Kết nối backend"]
    C --> D["Đọc state"]
    B --> E["Terraform Core lập kế hoạch"]
    D --> E
    E --> F["Provider đọc hoặc thay đổi hạ tầng"]
    F --> G["Backend ghi state mới"]
~~~

Backend không thay thế provider. Provider giao tiếp với nền tảng như AWS hoặc Azure để đọc và quản lý tài nguyên; backend lưu state và cung cấp cơ chế cần thiết để Terraform làm việc với state đó.

Backend được khai báo trong khối **terraform** của root module. Nếu không khai báo backend khác, Terraform sử dụng backend **local** theo mặc định.

~~~hcl
terraform {
  required_version = ">= 1.5.0"
}
~~~

Cấu hình trên dùng local backend mặc định. State thường được lưu trong tệp **terraform.tfstate** tại thư mục làm việc của root module.

### 1.1. Backend gắn với root module

Backend được khai báo ở root module và được khởi tạo bằng **terraform init**. Child module không tự cấu hình backend riêng; nó sử dụng state context của root module gọi nó.

Một root module chỉ cấu hình một backend tại một thời điểm. Nếu cần các môi trường có backend hoặc ranh giới quyền truy cập độc lập, có thể dùng các root module riêng hoặc cấu hình backend phù hợp theo quy trình triển khai.

### 1.2. Backend không phải provider

| Thành phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| Backend | Lưu state, quản lý truy cập state và locking theo khả năng hỗ trợ | local, s3, azurerm, gcs, remote |
| Provider | Gọi API của nền tảng để quản lý resource và đọc data source | hashicorp/aws, hashicorp/azurerm |
| Terraform Core | Đọc HCL, lập dependency graph, tính plan và điều phối provider/backend | Terraform CLI/Core |

Ví dụ, một dự án có thể dùng AWS provider để tạo VPC trên AWS, đồng thời dùng S3 backend để lưu state. Backend và provider có thể cùng truy cập AWS nhưng phục vụ hai mục đích riêng.

## 2. Backend cục bộ (local backend)

Local backend lưu state trong hệ thống tệp của máy đang chạy Terraform. Đây là backend mặc định khi cấu hình không khai báo backend khác.

Có thể khai báo tường minh:

~~~hcl
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}
~~~

Thuộc tính **path** chỉ vị trí tệp state. Nếu không khai báo khối backend, Terraform vẫn dùng local backend với vị trí mặc định.

### 2.1. Cách local backend hoạt động

Khi chạy **terraform plan** hoặc **terraform apply**, Terraform đọc state từ tệp cục bộ. Nếu thao tác làm thay đổi state, Terraform ghi state mới vào đường dẫn đã cấu hình và có thể tạo bản backup theo cơ chế của local backend.

Ví dụ cấu trúc thư mục:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
├── .terraform/
├── .terraform.lock.hcl
├── terraform.tfstate
└── terraform.tfstate.backup
~~~

- **main.tf**, **variables.tf**, **outputs.tf** chứa cấu hình HCL.
- **.terraform/** chứa metadata làm việc và dữ liệu khởi tạo cục bộ.
- **.terraform.lock.hcl** khóa lựa chọn phiên bản provider.
- **terraform.tfstate** chứa state hiện tại.
- **terraform.tfstate.backup** có thể chứa bản state trước đó.

Không commit state hoặc backup vào Git. State có thể chứa thông tin nhạy cảm, định danh nội bộ, địa chỉ mạng và dữ liệu provider trả về.

### 2.2. Khả năng khóa state của local backend

Local backend có cơ chế khóa state để ngăn nhiều tiến trình Terraform trên cùng môi trường làm việc ghi state đồng thời. Khi một thao tác giữ khóa, tiến trình khác có thể phải chờ hoặc nhận thông báo không lấy được lock.

Tuy nhiên, khóa cục bộ không phải giải pháp điều phối đáng tin cậy cho nhiều máy làm việc độc lập. Nếu mỗi kỹ sư có một bản sao repository và một tệp state riêng, mỗi người có thể tạo plan từ một state khác nhau. Lock của một máy không tự khóa tệp state trên máy khác.

Không nên đặt state local trong thư mục đồng bộ tệp hoặc ổ đĩa chia sẻ rồi giả định cơ chế khóa cục bộ sẽ bảo vệ mọi người. Cơ chế đồng bộ có thể tạo bản sao, ghi đè hoặc xung đột ngoài dự đoán của Terraform.

### 2.3. Ưu điểm của local backend

Local backend phù hợp trong những trường hợp đơn giản:

- Học Terraform trên máy cá nhân.
- Thực hành trong môi trường thử nghiệm dùng một người.
- Phát triển module chưa cần state dùng chung.
- Thử nghiệm nhanh cấu hình không quản lý tài nguyên quan trọng.
- Làm việc ngoại tuyến với một state cục bộ đã được chuẩn bị.

Local backend không cần thiết lập dịch vụ lưu trữ state riêng. Người học có thể bắt đầu với một thư mục và chạy Terraform CLI ngay.

### 2.4. Hạn chế của local backend

Khi dự án có nhiều người hoặc pipeline, local backend bộc lộ các hạn chế:

- State nằm trên máy cá nhân, khó chia sẻ nhất quán.
- Mỗi bản sao repository có thể có state riêng.
- Không có cơ chế locking phân tán giữa các máy độc lập.
- Backup và phục hồi phụ thuộc quy trình của người vận hành.
- Quyền truy cập state phụ thuộc quyền filesystem và máy lưu trữ.
- Khó kiểm toán tập trung ai đã đọc hoặc cập nhật state.
- Pipeline cần truyền hoặc khôi phục state theo cách riêng nếu không có backend dùng chung.

Vì những lý do này, local backend thường phù hợp với học tập, thử nghiệm và dự án cá nhân hơn là môi trường nhóm hoặc production.

## 3. Backend từ xa (remote backend)

Remote backend lưu state ở một dịch vụ hoặc hệ thống lưu trữ bên ngoài máy chạy Terraform. Người dùng và pipeline có thể truy cập cùng một state theo quyền được cấp.

Một số backend phổ biến:

| Backend | Nơi lưu state | Ví dụ nền tảng |
|---|---|---|
| **s3** | Object trong S3 bucket | Amazon Web Services |
| **azurerm** | Blob trong Azure Storage | Microsoft Azure |
| **gcs** | Object trong Cloud Storage bucket | Google Cloud |
| **remote** | Workspace trên Terraform Cloud/HCP Terraform | HCP Terraform |
| **kubernetes** | Secret trong Kubernetes | Kubernetes API |

Mỗi backend có cấu hình, quyền truy cập, khả năng workspace và cơ chế locking riêng. Không nên giả định mọi remote backend đều hỗ trợ cùng một tính năng.

### 3.1. Luồng làm việc với remote backend

Khi đã cấu hình remote backend, Terraform CLI kết nối tới nơi lưu state để đọc và ghi dữ liệu. Khi backend hỗ trợ locking, Terraform có thể lấy khóa trước các thao tác cần bảo vệ state và giải phóng khóa khi hoàn tất.

~~~mermaid
flowchart TD
    A["Kỹ sư hoặc CI/CD"] --> B["Terraform CLI"]
    B --> C["Remote backend"]
    C --> D["Shared state"]
    B --> E["Terraform Core"]
    E --> F["Provider"]
    F --> G["Cloud API"]
    G --> E
    E --> C
    C --> D
~~~

Các thành viên có thể làm việc với cùng state thay vì tự duy trì các bản state riêng. Backend và quyền truy cập được thiết kế đúng giúp giảm nguy cơ nhiều tiến trình cùng ghi đè dữ liệu.

Remote backend không tự động bảo đảm an toàn. Cần cấu hình xác thực, quyền truy cập, mã hóa, backup/versioning và locking theo khả năng của dịch vụ.

### 3.2. Một số lợi ích của remote backend

- **State dùng chung:** kỹ sư và pipeline làm việc trên cùng state.
- **Locking tập trung:** backend có hỗ trợ có thể điều phối thao tác đồng thời.
- **Backup và versioning:** dịch vụ lưu trữ có thể giữ lịch sử phiên bản hoặc bản phục hồi.
- **Kiểm soát quyền:** IAM/RBAC giới hạn ai có thể đọc hoặc ghi state.
- **Tính sẵn sàng:** state không phụ thuộc vào một máy cá nhân.
- **Tích hợp CI/CD:** pipeline có thể truy cập state bằng danh tính được cấp quyền.
- **Audit:** dịch vụ lưu trữ hoặc nền tảng quản lý có thể ghi nhận truy cập và thay đổi.

Lợi ích thực tế phụ thuộc cách cấu hình và vận hành. Một bucket không bật versioning, quyền truy cập quá rộng hoặc thiếu locking vẫn có thể tạo ra rủi ro lớn.

## 4. So sánh local backend và remote backend

| Tiêu chí | Local backend | Remote backend |
|---|---|---|
| Vị trí state | Hệ thống tệp cục bộ | Dịch vụ hoặc kho lưu trữ bên ngoài |
| Chia sẻ state | Khó chia sẻ giữa nhiều máy | Có thể dùng chung theo quyền truy cập |
| Locking | Khóa cục bộ trong môi trường làm việc | Tùy backend; có thể hỗ trợ khóa dùng chung |
| Cộng tác nhóm | Dễ phân tán state nếu mỗi người có bản riêng | Phù hợp hơn cho nhiều người và CI/CD |
| Backup | Người vận hành tự tổ chức | Có thể dùng versioning/backup của dịch vụ |
| Phân quyền | Chủ yếu theo quyền filesystem/máy | Có thể dùng IAM, RBAC hoặc chính sách dịch vụ |
| Audit | Hạn chế, phụ thuộc máy và quy trình | Có thể tích hợp audit log của dịch vụ |
| Khởi tạo | Thường đơn giản, ít cấu hình | Cần cấu hình backend và xác thực |
| Phụ thuộc mạng | Không cần kết nối backend từ xa | Cần kết nối dịch vụ lưu state |
| Tình huống phù hợp | Học tập, thử nghiệm, cá nhân | Nhóm, pipeline và môi trường quan trọng |

### 4.1. Chọn backend theo quy mô và rủi ro

Local backend có thể là lựa chọn hợp lý khi một người học cách viết HCL hoặc thử nghiệm resource tạm thời. Khi nhiều người cần cùng quản lý một hạ tầng, remote backend giúp tạo một nguồn state dùng chung và cơ chế locking tập trung nếu backend hỗ trợ.

Với production, lựa chọn backend cần tính đến quyền truy cập, mã hóa, khôi phục, audit và cách pipeline xác thực. Chỉ chuyển state lên một nơi lưu trữ từ xa chưa đủ; phải thiết kế vận hành xung quanh backend đó.

## 5. Cấu hình remote backend với Amazon S3

Ví dụ dưới đây dùng S3 backend để lưu state. Bucket phải được tạo và chuẩn bị trước khi Terraform khởi tạo backend; không thể dùng chính resource trong root module đang khởi tạo để tạo bucket backend, vì Terraform cần backend trước khi có thể quản lý các resource đó.

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Trong ví dụ:

- **bucket** là bucket lưu state.
- **key** là đường dẫn object state trong bucket.
- **region** là region của bucket.
- **encrypt** yêu cầu mã hóa object state theo hỗ trợ của backend.
- **use_lockfile = true** bật cơ chế locking bằng file khóa trong S3 ở các phiên bản Terraform hỗ trợ.

Tùy chọn **use_lockfile** của S3 backend yêu cầu Terraform 1.10.0 trở lên. Nếu dùng phiên bản khác hoặc backend khác, hãy kiểm tra tài liệu tương ứng để chọn cơ chế khóa phù hợp.

### 5.1. Cấu hình quyền truy cập AWS

Terraform cần danh tính AWS có quyền phù hợp để truy cập bucket và đối tượng state. Có thể dùng:

- IAM role gắn với runner hoặc máy ảo.
- AWS IAM Identity Center/profile cho môi trường phát triển.
- Web identity hoặc role assumption trong CI/CD.
- Cơ chế credential chain do AWS SDK hỗ trợ.

Không ghi access key hoặc secret key trực tiếp trong khối backend, tệp HCL hoặc repository. Backend configuration có thể được lưu trong metadata cục bộ và plan file; thông tin xác thực nên được cấp qua môi trường hoặc cơ chế danh tính an toàn.

Quyền tối thiểu cần thiết phụ thuộc vào cách cấu hình backend và locking. Hãy cấp quyền đọc/ghi object state, liệt kê vị trí cần thiết và quản lý object lock file theo yêu cầu của S3 backend. Không cấp quyền rộng toàn bucket nếu chỉ cần truy cập một prefix.

### 5.2. Bật versioning và bảo vệ bucket

Nên bật S3 bucket versioning để có thể khôi phục phiên bản state trước đó nếu state bị ghi nhầm hoặc cần điều tra. Cũng nên:

- Bật mã hóa khi lưu trữ.
- Giới hạn truy cập bằng IAM policy.
- Chặn truy cập công khai.
- Bật audit log theo chính sách tổ chức.
- Dùng lifecycle phù hợp cho dữ liệu và bản backup.
- Xác định quy trình khôi phục state đã được kiểm thử.

Versioning hỗ trợ khôi phục nhưng không thay thế quy trình backup và kiểm soát state. Khi khôi phục một phiên bản cũ, cần kiểm tra lại hạ tầng thực tế và plan trước khi tiếp tục quản lý.

## 6. Khả năng locking phụ thuộc backend

State locking ngăn nhiều thao tác Terraform đồng thời ghi vào cùng state khi backend hỗ trợ cơ chế khóa. Khi một lệnh cần khóa state, Terraform yêu cầu backend tạo lock. Nếu lock đang được giữ, thao tác mới thường phải chờ hoặc kết thúc với thông báo không lấy được khóa.

### 6.1. Backend local

Local backend có cơ chế khóa trong môi trường filesystem cục bộ. Cơ chế này giúp ngăn các tiến trình trên cùng môi trường làm việc đồng thời sửa một state.

Nó không tạo ra khóa phân tán dùng chung cho các bản sao state độc lập trên những máy khác nhau. Vì vậy, không thể dùng local backend để điều phối an toàn một nhóm có nhiều bản state riêng.

### 6.2. Backend từ xa

Remote backend có thể cung cấp khóa tập trung, nhưng khả năng và cách cấu hình tùy backend:

- S3 backend có thể dùng lock file trong S3 khi bật **use_lockfile**.
- Một số backend cloud có locking tích hợp.
- Một số backend hoặc dịch vụ có thể dùng cơ chế khóa riêng.
- Backend không hỗ trợ locking cần được vận hành với biện pháp điều phối khác; không nên giả định Terraform tự khóa được.

Luôn kiểm tra tài liệu backend đang dùng để biết locking có được hỗ trợ, cần bật hay cần quyền nào.

### 6.3. Xử lý khi không lấy được lock

Khi Terraform báo không lấy được state lock:

1. Kiểm tra có plan/apply hoặc pipeline khác đang chạy hay không.
2. Xác định thao tác đang giữ lock có còn hoạt động không.
3. Chờ thao tác hợp lệ hoàn tất rồi thử lại.
4. Chỉ cân nhắc force-unlock khi đã xác minh lock bị bỏ lại và có quy trình cho phép.

Không dùng **-lock=false** như cách xử lý thường xuyên. Tắt khóa có thể cho phép nhiều tiến trình cùng cập nhật state và làm hỏng tính nhất quán.

**terraform force-unlock** cũng không phải cách xóa lock tùy tiện. Chỉ sử dụng khi chắc chắn thao tác giữ lock đã dừng và lock không còn đại diện cho một hoạt động hợp lệ.

## 7. Backend configuration và giới hạn của HCL

Backend được khởi tạo trước khi Terraform đánh giá biến đầu vào, local value hoặc data source. Vì vậy, backend block không thể tham chiếu:

- Input variable như **var.region**.
- Local value như **local.state_bucket**.
- Data source.
- Resource attribute.
- Module output.

Ví dụ sau không hợp lệ:

~~~hcl
variable "state_bucket" {
  type = string
}

terraform {
  backend "s3" {
    bucket = var.state_bucket
    key    = "network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
~~~

Terraform cần biết backend trước khi có thể đọc state và đánh giá các biến của cấu hình. Vì vậy, giá trị backend phải được cung cấp bằng cấu hình tĩnh hoặc partial configuration.

### 7.1. Dùng partial backend configuration

Có thể để trống một số thông tin trong backend block:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Sau đó truyền cấu hình khi chạy init:

~~~bash
terraform init -backend-config=backend-dev.hcl
~~~

Tệp **backend-dev.hcl**:

~~~hcl
bucket       = "company-terraform-state"
key          = "network/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Có thể dùng nhiều tệp cấu hình backend cho các môi trường khác nhau, nhưng cần bảo đảm mỗi lần init đang chọn đúng backend và đúng state location. Không đưa secret vào các tệp này; backend config có thể được ghi lại trong metadata hoặc plan file.

### 7.2. Backend và workspace

Một số backend hỗ trợ nhiều workspace và ánh xạ mỗi workspace tới một state riêng. Cách đặt tên hoặc đường dẫn state có thể khác nhau theo backend.

Ví dụ S3 backend có thể dùng **workspace_key_prefix** để lưu state của các workspace khác nhau dưới các key riêng. Cần đọc tài liệu S3 backend để xác định đường dẫn thực tế và tránh trùng key giữa các root module.

Không phải backend nào cũng hỗ trợ workspace theo cùng cách. Nếu cần state tách biệt mạnh giữa dev và production, có thể dùng backend hoặc root module riêng, kèm quyền truy cập độc lập.

## 8. Khởi tạo backend và chuyển state

Khi thay đổi backend hoặc cấu hình backend, cần chạy **terraform init** để Terraform khởi tạo lại backend.

### 8.1. Khởi tạo lần đầu với remote backend

Quy trình cơ bản:

1. Chuẩn bị dịch vụ lưu state, bucket hoặc storage container.
2. Cấu hình mã hóa, versioning và quyền truy cập.
3. Khai báo backend trong root module hoặc partial config.
4. Cấp credential bằng cơ chế an toàn.
5. Chạy **terraform init**.
6. Kiểm tra workspace và state sau khi khởi tạo.
7. Chạy plan để xác nhận Terraform đang làm việc với đúng hạ tầng.

~~~bash
terraform init -backend-config=backend-dev.hcl
terraform workspace show
terraform state list
terraform plan
~~~

Nếu dự án chưa có state, backend mới sẽ được khởi tạo cho cấu hình đó. Nếu đang có local state, Terraform có thể đề nghị chuyển state sang backend mới.

### 8.2. Chuyển từ local backend sang remote backend

Giả sử dự án ban đầu dùng local state trong **terraform.tfstate** và muốn chuyển sang S3 backend.

Trước tiên, chuẩn bị bucket và cập nhật backend configuration. Sau đó chạy:

~~~bash
terraform init -migrate-state
~~~

Terraform phát hiện backend configuration thay đổi và hướng dẫn chuyển state hiện có sang backend mới. Review lời nhắc và xác nhận đúng nguồn, đích trước khi tiếp tục.

Không xóa local state ngay sau khi migration. Giữ bản backup theo chính sách, xác minh remote state và chỉ dọn dữ liệu cũ khi đã chắc chắn migration thành công.

### 8.3. Phân biệt -migrate-state và -reconfigure

| Tùy chọn | Mục đích | Khi sử dụng |
|---|---|---|
| **terraform init -migrate-state** | Chuyển state hiện có sang backend mới hoặc cấu hình backend mới | Khi muốn giữ và di chuyển state |
| **terraform init -reconfigure** | Bỏ cấu hình backend đã lưu cục bộ và khởi tạo lại theo cấu hình hiện tại, không tự di chuyển state | Khi chủ đích dùng backend/state location khác và đã xử lý state riêng |

Không dùng **-reconfigure** thay cho migration nếu cần giữ resource đang được quản lý trong local state. Nếu bỏ cấu hình backend cũ mà không chuyển state, Terraform có thể khởi tạo backend mới không có state và plan đề xuất tạo lại tài nguyên.

### 8.4. Xác minh sau migration

~~~bash
terraform workspace show
terraform state list
terraform output
terraform plan
~~~

Kiểm tra:

- Backend mới đang được chọn đúng.
- Workspace tương ứng đã được chuyển.
- Số lượng và địa chỉ resource trong state hợp lý.
- Output quan trọng còn đúng.
- Plan không đề xuất tạo lại toàn bộ hạ tầng.
- Không có thay đổi ngoài dự kiến do provider hoặc cấu hình backend.

Nếu plan đề xuất tạo mới hàng loạt resource vốn đang tồn tại, dừng lại và kiểm tra state location, workspace, backend key/prefix và migration result trước khi apply.

## 9. Bảo mật state với từng loại backend

State có thể chứa dữ liệu nhạy cảm như password, token, endpoint nội bộ, thông tin mạng hoặc các thuộc tính provider trả về. Cần bảo vệ state dù dùng local hay remote backend.

### 9.1. Bảo vệ local state

Với local backend:

- Giới hạn quyền đọc tệp state trên filesystem.
- Mã hóa ổ đĩa hoặc thiết bị lưu trữ theo chính sách.
- Không commit **terraform.tfstate** và file backup vào Git.
- Không gửi state qua email, chat hoặc nơi lưu trữ không được bảo vệ.
- Sao lưu state có kiểm soát và bảo vệ bản backup.
- Xóa bản sao tạm khi không còn cần thiết theo quy trình tổ chức.

Tệp **.gitignore** có thể loại bỏ các file state và thư mục làm việc:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
crash.log
crash.*.log
tfplan
*.tfplan
~~~

Không bỏ qua **.terraform.lock.hcl**. Lock file provider thường nên được commit để giữ lựa chọn phiên bản nhất quán.

### 9.2. Bảo vệ remote state

Với remote backend:

- Bật mã hóa khi lưu trữ và truyền tải theo khả năng dịch vụ.
- Giới hạn quyền đọc/ghi state theo nguyên tắc least privilege.
- Bật versioning hoặc cơ chế backup tương đương.
- Dùng khóa state nếu backend hỗ trợ.
- Bật audit log để theo dõi truy cập.
- Không cho phép public access tới object/container state.
- Quản lý credential bằng role, workload identity hoặc secret manager.
- Xác định quy trình phục hồi và kiểm tra định kỳ.

Remote backend làm state thuận tiện hơn cho nhóm nhưng cũng tập trung dữ liệu vào một dịch vụ. Quyền truy cập quá rộng có thể khiến nhiều người đọc được toàn bộ state, kể cả dữ liệu không liên quan tới công việc của họ.

### 9.3. Sensitive không thay thế backend security

Đánh dấu biến hoặc output **sensitive = true** giúp che dữ liệu trong một số đầu ra Terraform. Nó không mã hóa state và không xóa giá trị khỏi state hoặc plan file.

Vì vậy, backend cần được bảo vệ ngay cả khi các output đã đánh dấu sensitive. Người có quyền đọc state có thể tiếp cận dữ liệu thật tùy theo nội dung và cách lưu trữ.

## 10. Remote backend và remote operations

Hai khái niệm này liên quan nhưng không giống nhau:

- **Remote backend** nói về nơi lưu state và cơ chế backend cung cấp.
- **Remote operations** nói về nơi thực thi các thao tác Terraform như plan và apply.

Ví dụ S3 backend thường lưu state từ xa nhưng Terraform CLI vẫn thực hiện plan/apply trên máy hoặc runner đang chạy lệnh. Một nền tảng như HCP Terraform có thể vừa lưu state vừa thực thi các operation trên môi trường từ xa theo cấu hình workspace.

Do đó, dùng remote backend không có nghĩa mã Terraform hoặc provider operation tự động chạy trên máy chủ của dịch vụ backend. Cần xác định riêng nơi lưu state, nơi thực thi và danh tính được dùng trong mỗi môi trường.

## 11. Các lỗi thường gặp khi chọn và vận hành backend

### Dùng local backend cho nhiều máy độc lập

Mỗi máy có thể có state riêng và không chia sẻ locking. Nhóm dễ tạo plan từ những trạng thái khác nhau. Dùng remote backend hoặc thiết kế một quy trình điều phối state dùng chung phù hợp.

### Cho rằng remote backend luôn có locking

Locking phụ thuộc backend và cấu hình. Kiểm tra tài liệu backend, bật cơ chế khóa nếu có và cấp quyền tương ứng.

### Cho rằng remote backend tự động mã hóa và backup

Khả năng mã hóa, versioning và backup tùy dịch vụ và cấu hình. Kiểm tra các thiết lập thực tế thay vì chỉ dựa vào tên remote backend.

### Commit local state vào Git

State có thể chứa secret và dữ liệu hạ tầng. Loại bỏ state/backup khỏi Git, bảo vệ bản backup và kiểm tra lịch sử repository nếu từng commit nhầm.

### Đưa credential vào backend block

Backend config có thể được lưu trong metadata cục bộ và plan file. Dùng credential chain, role hoặc biến môi trường thay vì hardcode access key.

### Dùng -reconfigure khi cần migration

**-reconfigure** không chuyển state từ backend cũ sang backend mới. Nếu cần giữ resource đang được quản lý, dùng migration có kiểm soát bằng **-migrate-state**.

### Xóa state cũ trước khi xác minh migration

Nếu remote state chưa được ghi đúng, xóa local state có thể khiến mất liên kết quản lý resource. Giữ backup và xác minh state list, output, plan trước khi dọn dữ liệu cũ.

### Dùng chung một key state cho nhiều root module

Hai root module ghi cùng một state location có thể gây xung đột và quản lý nhầm resource. Mỗi root module/môi trường cần state location được thiết kế rõ ràng và duy nhất.

### Nhầm remote state với data source terraform_remote_state

**terraform_remote_state** là data source cho phép một cấu hình đọc output từ state khác. Nó không phải tên gọi chung của remote backend. Quyền truy cập state nguồn vẫn cần được bảo vệ vì người đọc có thể cần quyền truy cập tới state object nền tảng.

## 12. Chọn backend theo tình huống

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Học Terraform trên laptop | Local backend | Khởi tạo đơn giản, không cần dịch vụ lưu trữ |
| Thử nghiệm module dùng một người | Local backend | Dễ tạo và xóa môi trường tạm |
| Nhóm nhiều kỹ sư quản lý chung một hạ tầng | Remote backend có locking | State dùng chung và điều phối cập nhật |
| CI/CD triển khai staging/production | Remote backend có quyền và audit rõ ràng | Runner truy cập cùng state, kiểm soát danh tính |
| Production có yêu cầu phục hồi | Remote backend có versioning/backup | Có khả năng khôi phục và kiểm toán tốt hơn |
| Môi trường có ranh giới quyền truy cập riêng | Backend/state location tách biệt | Giới hạn quyền theo môi trường và nhóm vận hành |

Đây là hướng dẫn lựa chọn, không phải quy tắc tuyệt đối. Cần đánh giá dịch vụ backend, chi phí, khả năng sẵn sàng, yêu cầu tuân thủ và quy mô vận hành của hệ thống.

## 13. Quy trình vận hành backend an toàn

Một quy trình chuẩn có thể gồm:

1. Chọn backend phù hợp với số người dùng, pipeline và mức độ quan trọng của hạ tầng.
2. Tạo trước storage và cấu hình mã hóa, versioning, quyền truy cập.
3. Xác định state location duy nhất cho từng root module và môi trường.
4. Bật locking nếu backend hỗ trợ.
5. Cấp credential bằng role hoặc workload identity.
6. Khởi tạo backend bằng **terraform init**.
7. Nếu chuyển từ local, dùng **terraform init -migrate-state** và giữ backup.
8. Xác minh workspace, state list, output và plan sau migration.
9. Commit cấu hình backend không chứa secret và provider lock file.
10. Hướng dẫn mọi thành viên chạy init với backend config thống nhất.
11. Theo dõi audit, backup và lock failure.
12. Kiểm tra định kỳ khả năng phục hồi state.

Với môi trường production, nên có người chịu trách nhiệm quản lý backend, quyền truy cập và quy trình phục hồi. Thay đổi backend hoặc state location cần được review như một thay đổi hạ tầng quan trọng.

## 14. Ghi nhớ

Local backend lưu state trên hệ thống tệp của máy chạy Terraform. Nó dễ thiết lập và phù hợp học tập hoặc thử nghiệm cá nhân, nhưng khó chia sẻ state nhất quán giữa nhiều máy. Local backend có khóa cục bộ, song không thay thế locking phân tán cho một nhóm.

Remote backend lưu state ở dịch vụ bên ngoài, giúp nhiều kỹ sư và pipeline dùng chung state theo quyền được cấp. Khả năng locking, workspace, mã hóa và backup phụ thuộc backend cụ thể; cần cấu hình và kiểm tra từng tính năng.

Khi chuyển backend, hãy dùng **terraform init -migrate-state** nếu cần giữ state hiện có. **-reconfigure** chỉ khởi tạo lại theo cấu hình backend mới, không tự chuyển state. Luôn bảo vệ state, xác minh backend/workspace và chạy plan sau migration trước khi tiếp tục apply hạ tầng.
