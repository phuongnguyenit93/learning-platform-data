# Vòng đời tài nguyên và quan hệ phụ thuộc trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Một ứng dụng chạy trên Alibaba Cloud hiếm khi chỉ có một tài nguyên độc lập. Máy chủ ECS cần mạng VPC, vSwitch và Security Group; ứng dụng có thể truy cập ApsaraDB RDS, lưu tệp trên Object Storage Service (OSS), nhận lưu lượng qua bộ cân bằng tải và dùng các dịch vụ quan sát, phân quyền. Mỗi thành phần có vòng đời riêng, nhưng thao tác với một thành phần có thể ảnh hưởng đến nhiều thành phần khác.

Sau bài học, người học có thể:

- Giải thích các giai đoạn từ thiết kế, tạo, cấu hình, vận hành, thay đổi đến thu hồi tài nguyên Alibaba Cloud.
- Phân biệt trạng thái kỹ thuật, khả năng phục vụ, thời hạn thanh toán và sự tồn tại của dữ liệu.
- Nhận diện phụ thuộc bắt buộc khi tạo/xóa, phụ thuộc kết nối lúc chạy và phụ thuộc về bảo mật, dữ liệu, chi phí.
- Vẽ đồ thị phụ thuộc cho hệ thống dùng VPC, vSwitch, ECS, RDS, OSS và cân bằng tải.
- Đề xuất thứ tự triển khai, cập nhật, sao lưu và tháo dỡ có kiểm soát.
- Dùng Infrastructure as Code (IaC), nhật ký và kiểm kê để giảm lỗi thao tác thủ công.

**Phạm vi:** Bài tập trung vào tư duy quản lý vòng đời và phụ thuộc của hạ tầng Alibaba Cloud. Các tham số, hạn mức, tên trạng thái và khả năng xóa của từng dịch vụ có thể khác theo loại tài nguyên, region và phiên bản API; khi triển khai thật cần đối chiếu tài liệu của chính dịch vụ đó.

## 2. Tài nguyên, trạng thái và phụ thuộc là gì?

**Tài nguyên (resource)** là một thực thể được Alibaba Cloud quản lý, thường có mã định danh, vị trí triển khai, cấu hình, trạng thái và các thao tác API riêng. Ví dụ:

| Tài nguyên | Vai trò | Phạm vi/vị trí cần chú ý |
|---|---|---|
| VPC | Mạng riêng cô lập cho hệ thống | Theo region |
| vSwitch | Phân chia không gian địa chỉ của VPC | Theo zone trong VPC |
| Security Group | Kiểm soát lưu lượng mạng cho ECS và tài nguyên hỗ trợ | Gắn với VPC hoặc mạng tương ứng |
| ECS instance | Chạy hệ điều hành và ứng dụng | Một zone; gắn mạng, đĩa và cấu hình bảo mật |
| Cloud disk, snapshot | Lưu trữ khối, bản chụp dữ liệu | Có ràng buộc về vùng/zone và chính sách lưu giữ |
| ApsaraDB RDS | Cơ sở dữ liệu được quản lý | Region, cấu hình mạng và zone theo phiên bản/kiến trúc |
| OSS bucket | Không gian lưu object | Region của bucket; object có vòng đời riêng |
| ALB/NLB và thành phần gắn backend | Phân phối lưu lượng | Phụ thuộc cấu hình mạng và các đối tượng được liên kết |

**Trạng thái** là điều hệ thống quản lý báo cáo tại một thời điểm. **Sức khỏe dịch vụ** là khả năng đáp ứng yêu cầu thực tế. Hai khái niệm không tương đương: một ECS báo Running nhưng ứng dụng HTTP bên trong vẫn có thể lỗi; một RDS tồn tại nhưng người dùng không kết nối được do Security Group, định tuyến, cấu hình tài khoản hoặc lỗi ứng dụng.

**Quan hệ phụ thuộc** là điều kiện khiến thao tác trên tài nguyên A cần một tài nguyên hoặc một cấu hình B. Trong bài này, ký hiệu **B → A** nghĩa là A cần B tồn tại hoặc được chuẩn bị trước cho thao tác đang xét. Đây là hướng phân tích để lập kế hoạch, không nhất thiết là một liên kết cha–con mà Alibaba Cloud cưỡng chế ở mọi API.

Phân loại quan hệ để tránh nhầm lẫn:

1. **Phụ thuộc tạo lập bắt buộc:** vSwitch cần VPC; ECS triển khai trong VPC cần vSwitch và cấu hình mạng phù hợp.
2. **Phụ thuộc liên kết:** EIP có thể được cấp phát trước nhưng muốn truy cập một đối tượng đích thì cần thao tác associate; đăng ký một backend yêu cầu backend và đối tượng nhận liên kết tồn tại.
3. **Phụ thuộc vận hành:** ứng dụng chạy trên ECS cần RDS hoạt động để xử lý đơn hàng; hệ thống vẫn có thể tạo ECS khi RDS chưa sẵn sàng.
4. **Phụ thuộc dữ liệu và bảo mật:** dữ liệu đĩa cần bản sao lưu, ứng dụng cần quyền RAM và bí mật truy cập; xóa một đối tượng được dùng chung có thể ảnh hưởng nhiều dịch vụ.
5. **Phụ thuộc quản trị:** Resource Group, tag, hạn mức (quota), chính sách chi phí và quyền thao tác giúp quản lý tài nguyên nhưng không nên mặc định hiểu là một cây sở hữu vật lý.

Ví dụ: **RDS không nhất thiết là điều kiện để API tạo ECS thành công**, nhưng lại có thể là điều kiện để ứng dụng trên ECS vượt qua kiểm tra readiness. Phải vẽ đúng loại quan hệ trước khi sắp thứ tự triển khai.

## 3. Các giai đoạn trong vòng đời tài nguyên

Một vòng đời tham khảo có thể mô tả như sau:

~~~mermaid
flowchart LR
    A["Thiết kế và kiểm tra điều kiện"] --> B["Tạo / cấp phát"]
    B --> C["Chờ sẵn sàng"]
    C --> D["Cấu hình và liên kết"]
    D --> E["Vận hành, giám sát"]
    E --> F["Thay đổi / mở rộng"]
    F --> E
    E --> G["Ngừng sử dụng"]
    G --> H["Sao lưu, tách phụ thuộc"]
    H --> I["Release / xóa"]
    I --> J["Kiểm tra phần còn lại và chi phí"]
~~~

| Giai đoạn | Việc cần quyết định | Bằng chứng để chuyển bước |
|---|---|---|
| Thiết kế | Region/zone, CIDR, hạn mức, mô hình quyền, chi phí, dữ liệu cần giữ | Sơ đồ, danh sách phụ thuộc, cấu hình được duyệt |
| Cấp phát | Tạo VPC, vSwitch, Security Group, ECS, RDS, OSS... | API tạo tài nguyên trả về ID hoặc mã tác vụ |
| Chờ sẵn sàng | Theo dõi trạng thái chuyển tiếp, không giả định tài nguyên dùng được ngay | Trạng thái ổn định cùng kiểm tra cần thiết |
| Cấu hình/liên kết | Gắn đĩa, cấu hình mạng, quyền, bí mật, backend, DNS | Liên kết và truy cập đúng mục tiêu |
| Vận hành | Kiểm tra sức khỏe, log, cảnh báo, sao lưu, sử dụng và chi phí | SLO/health check, metric, bản sao lưu |
| Thay đổi | Tăng cấu hình, thay image, mở rộng, nâng cấp, cập nhật quyền | Kế hoạch thay đổi và xác minh sau triển khai |
| Ngừng sử dụng | Chặn traffic mới, chuyển người dùng, kết thúc tiến trình | Không còn workload phụ thuộc |
| Thu hồi | Tháo liên kết, xuất dữ liệu, xóa theo thứ tự phù hợp | Xác nhận tài nguyên và khoản phí còn tồn tại |

Đây là **mô hình quản trị**, không phải danh sách trạng thái API chung cho tất cả dịch vụ. Một tài nguyên có thể quay lại giai đoạn thay đổi nhiều lần; có dịch vụ chỉ hỗ trợ một số phép chuyển trạng thái, có thay đổi buộc phải thay thế hoàn toàn tài nguyên.

### 3.1. Phân biệt trạng thái tồn tại, phục vụ và tính phí

Với **ECS**, các trạng thái API có thể bao gồm Pending, Starting, Running, Stopping và Stopped. Trạng thái chuyển tiếp cần được theo dõi cho đến khi kết thúc. Một số trạng thái hiển thị trên Console được ánh xạ về trạng thái API khác nhau, vì vậy cần dùng thông tin phù hợp với công cụ tự động hóa.

- **Stop**: dừng hệ điều hành và workload; instance còn tồn tại và có thể khởi động lại. Chi phí còn phát sinh tùy hình thức thanh toán, chế độ dừng và các tài nguyên gắn kèm.
- **Release**: thu hồi instance. Đĩa hệ thống và các đĩa có tùy chọn xóa cùng instance có thể bị xóa; đĩa độc lập, EIP và snapshot được giữ lại theo cấu hình có thể tiếp tục phát sinh phí.
- **Delete object trong OSS**: thao tác trên dữ liệu, không phải thao tác xóa bucket. **Lifecycle rule của OSS** dùng để chuyển lớp lưu trữ hoặc xóa object theo điều kiện; đây là một vòng đời dữ liệu khác với vòng đời bucket.

Vì vậy, trước mỗi thao tác hãy trả lời bốn câu: **tài nguyên còn tồn tại không, ứng dụng có phục vụ không, dữ liệu nào còn lại và khoản phí nào vẫn chạy?**

### 3.2. Bất đồng bộ và tính nhất quán

Lệnh tạo tài nguyên có thể thành công ở tầng API trước khi tài nguyên sẵn sàng để kết nối. Tự động hóa cần:

- Đọc lại tài nguyên bằng ID; theo dõi trạng thái bằng cơ chế polling có giới hạn và timeout rõ ràng.
- Phân biệt lỗi tạm thời do chờ khởi tạo với lỗi cấu hình vĩnh viễn (sai region/zone, CIDR xung đột, thiếu quyền, vượt quota).
- Trước khi retry lệnh tạo, kiểm tra kết quả trước đó để tránh tạo trùng nếu yêu cầu đã được nhận nhưng phản hồi bị mất; dùng cơ chế idempotency/token nếu API hỗ trợ.
- Chạy health check ở tầng ứng dụng sau khi tài nguyên báo sẵn sàng; không dùng một lần gọi create thành công làm bằng chứng end-to-end.

## 4. Đọc đồ thị phụ thuộc của một ứng dụng Alibaba Cloud

Giả sử ứng dụng bán hàng có một ECS chạy API, RDS lưu đơn hàng, OSS lưu ảnh, ALB phân phối lưu lượng. ECS và RDS dùng hạ tầng mạng thuộc cùng một VPC. Sơ đồ sau thể hiện **các điều kiện triển khai tiêu biểu**, không phải toàn bộ các ràng buộc bắt buộc của từng SKU/dịch vụ:

~~~mermaid
flowchart TD
    VPC["VPC (region)"] --> VSA["vSwitch A (zone A)"]
    VPC --> VSB["vSwitch B (zone B)"]
    VPC --> SG["Security Group"]
    VSA --> ECS["ECS chạy ứng dụng"]
    SG --> ECS
    VSB --> RDS["ApsaraDB RDS"]
    VSA --> ALB["ALB / cấu hình zone"]
    VSB --> ALB
    ECS --> REG["Đăng ký backend"]
    ALB --> REG
    ECS --> APP["Ứng dụng sẵn sàng"]
    RDS --> APP
    OSS["OSS bucket chứa ảnh"] --> APP
    REG --> SERVE["Phục vụ lưu lượng"]
    APP --> SERVE
~~~

Cách đọc:

- **VPC → vSwitch → ECS**: chuỗi phụ thuộc tạo lập. Khi xóa, phải giải phóng hoặc chuyển các tài nguyên sử dụng vSwitch trước rồi mới xóa vSwitch; VPC được xóa cuối trong nhóm mạng.
- **VPC → Security Group → ECS**: Security Group cần được cấu hình trong mạng thích hợp; ECS cần gắn nhóm bảo mật theo thiết kế.
- **ECS và ALB → đăng ký backend**: không nhầm thao tác tạo ALB với thao tác đăng ký ECS làm backend. ALB có thể tồn tại khi chưa gắn ECS.
- **RDS/OSS → ứng dụng sẵn sàng**: đường phụ thuộc lúc chạy. Nếu chức năng ảnh có phương án hoạt động suy giảm, OSS có thể là phụ thuộc tùy chọn với một số endpoint; hãy ghi rõ theo nghiệp vụ.

**Những gì sơ đồ chưa thể hiện:** tuyến mạng, ACL, DNS, EIP/NAT, quyền truy cập dịch vụ, credential, snapshot, backup, kỳ hạn thanh toán, vùng hỗ trợ và những thay đổi do hệ thống tự co giãn. Đồ thị cần có thêm các lớp này khi dùng cho production.

### 4.1. Region và zone là ràng buộc thiết kế

VPC là tài nguyên **cấp region**; vSwitch thuộc **một zone** trong region đó. ECS phải dùng vSwitch ở zone phù hợp với instance, dòng máy và dung lượng còn sẵn. Các thành phần RDS, ALB/NLB có cấu hình zone riêng tùy sản phẩm. Một mô hình multi-zone cần chọn được zone hỗ trợ cho từng dịch vụ, dự trù CIDR không trùng, xem kết nối nội vùng và chi phí truyền dữ liệu.

Không giả định có thể đổi region hoặc zone của mọi tài nguyên bằng một thuộc tính. Nhiều thay đổi mạng/vị trí yêu cầu tạo tài nguyên thay thế và di chuyển dữ liệu hoặc lưu lượng.

### 4.2. Đồ thị tạo khác đồ thị tháo dỡ

Với quan hệ bắt buộc **A → B**, thường tạo A trước B, nhưng khi tháo dỡ phải tách/xóa B trước A. Tuy nhiên **không được máy móc đảo ngược toàn bộ đồ thị**:

- Phải bảo toàn dữ liệu trước khi xóa workload hoặc cơ sở dữ liệu.
- Cần gỡ backend, DNS, kết nối hay cấu hình chia sẻ đúng thứ tự để tránh gián đoạn.
- Dịch vụ dùng chung (VPC, KMS key, bucket chứa log tập trung) có thể còn người sử dụng khác; không được xóa chỉ vì ứng dụng A ngừng hoạt động.
- Một số tài nguyên được bảo vệ bằng chính sách hoặc chưa đủ điều kiện xóa, dù các thành phần trực tiếp đã tháo.

## 5. Ma trận phụ thuộc thường gặp

| Đối tượng cần quản lý | Phải có/kiểm tra trước khi tạo hoặc gắn | Trước khi xóa hoặc thay thế |
|---|---|---|
| VPC | Region, CIDR, quota, quy hoạch kết nối | Giải phóng tài nguyên trong VPC; tháo kết nối mạng liên quan như CEN nếu có |
| vSwitch | VPC tồn tại; zone, CIDR hợp lệ và không xung đột | Gỡ ECS/RDS/ENI và các liên kết còn sử dụng; kiểm tra route table, network ACL, chia sẻ |
| Security Group | Mạng phù hợp; quy tắc ingress/egress theo nguyên tắc tối thiểu | Gỡ khỏi instance/network interface hoặc tài nguyên liên quan |
| ECS instance | Image, instance type/zone còn sẵn, vSwitch, Security Group, quyền và quota | Chuyển traffic, sao lưu, kiểm tra đĩa/EIP/snapshot được xóa hay giữ |
| Cloud disk | Loại đĩa, zone tương thích, dung lượng, chính sách mã hóa | Ngắt sử dụng an toàn, snapshot, detach khi cần, kiểm tra tùy chọn release |
| RDS instance | Engine, gói dịch vụ, VPC/vSwitch, zone, tài khoản/quyền truy cập | Xuất/backup dữ liệu, chuyển kết nối, xem chính sách giữ backup và phí |
| OSS bucket | Region, tên bucket hợp lệ, quyền, mã hóa, quy tắc truy cập | Ngừng ghi; xử lý object hiện hành, các version, delete marker và multipart upload trước khi xóa bucket |
| Backend của cân bằng tải | Backend và các đối tượng target/listener/server group phù hợp tồn tại | Gỡ backend khỏi nhóm và chuyển lưu lượng trước khi release backend |
| Function Compute/event trigger | Hàm, nguồn sự kiện, quyền thực thi, kết nối VPC nếu dùng | Ngắt trigger/nguồn phát, kiểm tra retry/sự kiện tồn đọng và log trước khi xóa |

Ma trận là khung kiểm tra. Tên chính xác của thao tác và điều kiện xóa phụ thuộc vào tài nguyên, phương thức tạo và tài liệu dịch vụ tại thời điểm sử dụng.

## 6. Mô hình hóa phụ thuộc bằng Infrastructure as Code

IaC cho phép mô tả mục tiêu bằng mã, review thay đổi và nhận biết quan hệ từ các tham chiếu tài nguyên. Ví dụ tối thiểu với Terraform và Alibaba Cloud provider:

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type = string
}

variable "zone_id" {
  type = string
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "app" {
  vpc_name   = "learning-app-vpc"
  cidr_block = "10.20.0.0/16"
}

resource "alicloud_vswitch" "app" {
  vswitch_name = "learning-app-vswitch"
  vpc_id       = alicloud_vpc.app.id
  zone_id      = var.zone_id
  cidr_block   = "10.20.1.0/24"
}

resource "alicloud_security_group" "app" {
  security_group_name = "learning-app-sg"
  vpc_id              = alicloud_vpc.app.id
}
~~~

Điểm cần quan sát: **alicloud_vswitch.app.vpc_id** tham chiếu ID của VPC, vì vậy Terraform biết vSwitch phụ thuộc VPC. Security Group cũng tham chiếu VPC. Hai tài nguyên con có thể được lập kế hoạch song song sau khi VPC sẵn sàng nếu không có thêm ràng buộc.

Chạy trong môi trường thử nghiệm đã được cấp quyền, với region/zone thực tế có hỗ trợ tài nguyên:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan -var="region=<region-phu-hop>" -var="zone_id=<zone-phu-hop>"
# Xem kỹ plan, quyền, quota và chi phí trước khi thực hiện:
terraform apply -var="region=<region-phu-hop>" -var="zone_id=<zone-phu-hop>"
~~~

Đây là ví dụ cấu trúc phụ thuộc, chưa tạo ECS/RDS và chưa cấu hình Security Group rule. Trong dự án thật cần **khóa phiên bản provider đã được thử nghiệm**, quản lý thông tin xác thực an toàn, chọn backend lưu state có kiểm soát truy cập và khóa đồng thời (nếu backend hỗ trợ), review plan và tránh đưa secret vào mã/state không được bảo vệ.

**Phụ thuộc ngầm** xuất hiện khi một tài nguyên tham chiếu thuộc tính tài nguyên khác. **Phụ thuộc tường minh** (ví dụ thuộc tính Terraform depends_on) chỉ nên dùng khi tồn tại điều kiện thứ tự thật sự mà tham chiếu không biểu diễn được. Thêm phụ thuộc giả sẽ làm triển khai chậm, khó bảo trì và không giải quyết được phụ thuộc ứng dụng như việc RDS đã sẵn sàng nhận kết nối.

### 6.1. Không đồng nhất IaC state với trạng thái thực tế

- IaC state lưu ánh xạ giữa cấu hình và tài nguyên đã quản lý. Nếu ai đó chỉnh Security Group trực tiếp trên Console, có thể phát sinh **configuration drift**.
- Chạy plan/refresh theo quy trình để phát hiện drift; xem log ActionTrail hoặc Cloud Config để xác định thay đổi và bên thực hiện.
- Không tự ý xóa/tái tạo state để "sửa" lỗi; thay vào đó xác định tài nguyên thật còn tồn tại hay không, import hoặc điều chỉnh cấu hình khi thích hợp.
- Khi đổi thuộc tính buộc thay thế tài nguyên, hãy chuẩn bị phương án tạo mới, sao lưu/đồng bộ, chuyển lưu lượng và cuối cùng thu hồi tài nguyên cũ.

## 7. Thiết kế vòng đời cho một hệ thống nhiều dịch vụ

Lấy yêu cầu: dịch vụ API lưu đơn hàng trong RDS và ảnh sản phẩm trong OSS, có cân bằng tải phía trước. Trình tự hợp lý có thể là:

1. **Thiết kế:** chọn region, các zone cần dùng, CIDR VPC và từng vSwitch; xác định cách ECS/ALB kết nối, cổng truy cập RDS, mô hình lưu object, yêu cầu RPO/RTO và ngân sách.
2. **Thiết lập quyền và nhận diện:** dùng RAM role/policy tối thiểu cho người và workload; thống nhất tag như environment, application, owner, cost-center trên các tài nguyên hỗ trợ; tổ chức theo Resource Group.
3. **Tạo nền tảng mạng:** VPC, vSwitch ở các zone phù hợp, Security Group, quy tắc egress/ingress và tuyến đi cần thiết.
4. **Tạo tầng dữ liệu:** RDS, tài khoản/schema và cơ chế backup; OSS bucket với chính sách truy cập riêng tư, mã hóa, versioning/lifecycle khi phù hợp.
5. **Tạo tầng tính toán:** ECS, đĩa, cấu hình khởi động và quyền truy cập dịch vụ; đưa secret qua cơ chế quản lý bí mật thích hợp, không viết cố định trong image hoặc repository.
6. **Kết nối và mở lưu lượng:** triển khai ứng dụng, kiểm tra truy cập RDS/OSS, tạo hoặc cấu hình ALB và đăng ký backend, kiểm tra health rồi mới chuyển DNS/traffic.
7. **Vận hành:** thu thập metric và log, đặt cảnh báo, xác nhận backup có thể khôi phục, theo dõi quota và phí.
8. **Thay đổi có kiểm soát:** tạo phiên bản mới hoặc thêm capacity, thử nghiệm, chuyển dần lưu lượng, quan sát lỗi, quay lui nếu cần.
9. **Thu hồi:** khóa ghi/chuyển người dùng, sao lưu dữ liệu, ngắt liên kết, release tài nguyên dùng riêng, giữ lại tài nguyên dùng chung; xác minh hóa đơn và kiểm kê.

Phân biệt **thứ tự tạo tài nguyên** và **thứ tự kích hoạt dịch vụ**. Có thể tạo trước một ALB chưa có backend để chuẩn bị hạ tầng, nhưng không nên chuyển traffic vào listener khi backend chưa vượt qua health check.

## 8. Thu hồi tài nguyên an toàn: tình huống thực tế

Giả sử môi trường thực hành gồm một ECS, một RDS, một OSS bucket, một ALB và mạng VPC. Nhóm đã kết thúc bài tập và muốn tránh chi phí kéo dài.

**Bước 1 — Lập danh sách:** thu thập ID, region, Resource Group, tag, chủ sở hữu, tài nguyên phụ thuộc, chính sách thanh toán. Kiểm tra xem bất kỳ bucket, VPC, key hoặc log nào có đang được môi trường khác dùng chung hay không.

**Bước 2 — Chấm dứt sử dụng:** dừng việc nhận request mới, gỡ backend khỏi cân bằng tải sau khi ứng dụng đã drain kết nối, dừng cron/event trigger có thể tiếp tục ghi vào RDS/OSS. Nếu có DNS hoặc hệ thống ngoài trỏ vào dịch vụ thì xử lý chuyển hướng.

**Bước 3 — Bảo toàn dữ liệu:** xác nhận bản backup RDS và khả năng khôi phục; lưu snapshot/image ECS hoặc xuất dữ liệu đĩa cần giữ; quyết định thời gian giữ object, version, log và bản backup. Bản sao lưu phải có nơi lưu độc lập với tài nguyên chuẩn bị release khi cần.

**Bước 4 — Tháo liên kết và release:** gỡ backend, đĩa/EIP/ENI và các liên kết liên quan theo khả năng của từng dịch vụ; release ECS/RDS và cấu hình cân bằng tải khi chắc chắn không còn người dùng. Ghi lại tài nguyên được giữ: EIP, snapshot, đĩa độc lập, backup, log.

**Bước 5 — Dọn storage:** khi dữ liệu thật sự không cần nữa, xóa object OSS và các phiên bản/phần tải lên còn tồn tại, sau đó mới xóa bucket. OSS không cho xóa bucket chưa rỗng. Việc xóa bucket có thể không phục hồi; cần kiểm tra các ứng dụng phụ thuộc và tên bucket trước.

**Bước 6 — Dọn mạng:** giải phóng tài nguyên còn chiếm vSwitch, gỡ liên kết route/network ACL/share khi thích hợp, xóa vSwitch, Security Group và cuối cùng VPC. Trước khi xóa VPC, tháo các kết nối với dịch vụ mạng khác nếu có.

**Bước 7 — Xác minh:** kiểm kê lại ở từng region, xem dữ liệu/snapshot/log được giữ theo quyết định, các khoản phí còn phát sinh và sự kiện thay đổi trên ActionTrail. Ghi nhận tài nguyên đã thu hồi và các ngoại lệ cần theo dõi.

Các nhầm lẫn phổ biến:

| Tưởng rằng | Thực tế cần xác minh |
|---|---|
| ECS Stopped là hết tính phí | Nhiều thành phần vẫn có thể tính phí; phụ thuộc phương thức thanh toán và chế độ dừng |
| Release ECS sẽ dọn sạch mọi thứ | Đĩa, EIP, snapshot hoặc nguồn log độc lập có thể còn lại |
| Xóa bucket giống xóa một thư mục | Bucket cần trống, gồm cả phiên bản object/phần multipart liên quan; thao tác có thể không đảo ngược |
| Xóa ứng dụng xong là xóa được VPC | vSwitch, ENI, route, kết nối mạng và các tài nguyên khác vẫn có thể cản trở |
| Xóa resource group sẽ xóa tài nguyên bên trong | Resource Group là phương tiện quản lý; trước khi xóa phải chuyển hoặc xử lý tài nguyên còn thuộc nhóm |

## 9. Xử lý lỗi từ góc nhìn phụ thuộc

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý theo thứ tự |
|---|---|---|
| Không tạo được ECS | Zone/instance type không tương thích, thiếu vSwitch/SG, quota, quyền | Xác định region/zone, đọc lỗi API, kiểm tra quota và quyền rồi điều chỉnh trước khi retry |
| ECS Running nhưng API không healthy | Ứng dụng chưa sẵn sàng, RDS/OSS không kết nối được, sai rule/route/secret | Kiểm tra health/log ứng dụng, DNS và đường mạng, quyền truy cập, cấu hình kết nối |
| Không xóa được vSwitch/VPC | Vẫn có tài nguyên hoặc liên kết đang sử dụng | Liệt kê tài nguyên phụ thuộc, gỡ đúng liên kết, xác minh rồi xóa theo thứ tự ngược |
| Không xóa được OSS bucket | Còn object, version, delete marker, multipart upload hoặc thành phần liên quan | Kiểm kê, sao lưu nếu cần, dọn tất cả thành phần, thử xóa lại |
| IaC báo cần thay thế tài nguyên | Thuộc tính bất biến hoặc drift | Đọc plan và ảnh hưởng dữ liệu, lên phương án chuyển đổi trước khi apply |
| Chi phí vẫn tăng sau teardown | EIP, đĩa, snapshot, backup, lưu trữ log hoặc dịch vụ dùng chung vẫn tính phí | Đối chiếu billing theo loại dịch vụ/region/tag; gán chủ sở hữu và quyết định giữ/xóa |
| Thay đổi bất ngờ nhưng khó xác định người làm | Có thao tác ngoài IaC hoặc thiếu lưu vết | Tra ActionTrail và lịch sử cấu hình/quan hệ của Cloud Config nếu loại tài nguyên được hỗ trợ |

Một quy trình xử lý lỗi tốt ưu tiên: **xác nhận ID và region → phân loại lỗi và phụ thuộc → kiểm tra tác động dữ liệu → sửa điều kiện gốc → thực hiện lại → đọc lại trạng thái**. Không giải quyết lỗi xóa phụ thuộc bằng cách cưỡng bức xóa dữ liệu chưa được đánh giá.

## 10. Quan sát, bảo mật và chi phí xuyên suốt vòng đời

**Kiểm kê:** dùng Resource Center/Resource Management và các trang tài nguyên của dịch vụ để rà soát resource ID, loại, region, tag, Resource Group và chủ sở hữu. Cloud Config có thể hiển thị cấu hình và quan hệ của **các loại tài nguyên được hỗ trợ**, theo dõi lịch sử thay đổi và đánh giá tuân thủ.

**Kiểm toán:** ActionTrail ghi lại thao tác quản lý qua Console, API và công cụ phát triển; hữu ích khi cần biết ai tạo, sửa hoặc xóa tài nguyên và khi nào. Với nhu cầu lưu trữ dài hạn hoặc thu thập sự kiện dữ liệu, cần cấu hình trail phù hợp thay vì chỉ dựa vào lịch sử truy vấn mặc định.

**Giám sát:** dùng CloudMonitor, log ứng dụng, health check và cảnh báo ngân sách/quota. Theo dõi cả mức tiêu thụ tài nguyên, số lỗi kết nối và khả năng phục vụ ứng dụng. Tài nguyên còn Running không chứng minh rằng người dùng vẫn thao tác thành công.

**Phân quyền:** tránh sử dụng quyền quản trị tài khoản cho vận hành thường nhật; giới hạn thao tác tạo/xóa và quyền truy cập dữ liệu theo RAM role/policy. Với môi trường production, áp dụng kiểm soát thay đổi cho resource có dữ liệu và bổ sung biện pháp bảo vệ xóa nếu dịch vụ hỗ trợ.

**Chi phí:** gán tag khi có hỗ trợ; xem chi phí theo dịch vụ, region và vòng đời. Đặc biệt tính đến tài nguyên **đang dừng**, **đã tách nhưng còn tồn tại**, bản sao lưu và lưu trữ liên quan, cũng như phí truyền dữ liệu. Quyết định giữ dữ liệu phải ghi rõ **thời hạn và người chịu trách nhiệm**.

## 11. Bài thực hành: dựng và tháo đồ thị mạng nhỏ

**Bối cảnh:** môi trường thử nghiệm tạo một VPC, một vSwitch, một Security Group; chưa tạo ECS/RDS để tránh phí tính toán không cần thiết. Thực hiện trên tài khoản có quyền phù hợp và dự kiến chi phí/hạn mức của region lựa chọn.

**Nhiệm vụ A — Thiết kế**

1. Chọn region và zone hỗ trợ tạo vSwitch. Quy hoạch VPC CIDR 10.20.0.0/16 và vSwitch CIDR 10.20.1.0/24; xác nhận không trùng với mạng dự kiến kết nối.
2. Vẽ ba nút VPC, vSwitch, Security Group. Đánh dấu mũi tên phụ thuộc bắt buộc và ghi rõ trường tham chiếu ID.
3. Dự đoán điều gì xảy ra nếu xóa VPC trước vSwitch.

**Nhiệm vụ B — Triển khai và quan sát**

1. Tạo bộ cấu hình Terraform ở mục 6, điền region/zone và kiểm tra plan; chỉ apply khi đã hiểu thay đổi và đã xác nhận quyền.
2. Ghi lại ID VPC, vSwitch, Security Group trong môi trường thử nghiệm. Đọc trạng thái trên Console/API và đối chiếu với state IaC.
3. Nếu bài tập dùng Cloud Config/ActionTrail, tìm cấu hình và sự kiện tạo tài nguyên tương ứng; ghi nhận giới hạn phạm vi theo dõi thực tế.

**Nhiệm vụ C — Tháo dỡ**

1. Chạy Terraform plan ở chế độ destroy để xem các đối tượng được đề nghị xóa và mối quan hệ giữa chúng.
2. Kiểm tra lại không có tài nguyên mới nào được gắn thủ công vào VPC/vSwitch; sau đó thực hiện destroy theo quy trình thử nghiệm đã được duyệt.
3. Rà soát lại các tài nguyên qua Console và kiểm tra chi phí sau khi thu hồi. Không xóa nguồn dùng chung hoặc dữ liệu ngoài phạm vi bài tập.

~~~bash
terraform plan -destroy -var="region=<region-phu-hop>" -var="zone_id=<zone-phu-hop>"
# Chỉ chạy sau khi đã kiểm tra mục tiêu thu hồi:
terraform destroy -var="region=<region-phu-hop>" -var="zone_id=<zone-phu-hop>"
~~~

**Tiêu chí hoàn thành:** giải thích được vì sao vSwitch và Security Group cùng phụ thuộc VPC; chứng minh đã tạo đúng region/zone; nêu được thứ tự tháo dỡ; đọc lại được trạng thái sau xóa và xác định bất kỳ tài nguyên dư nào.

### Bài tập mở rộng trên giấy

Nếu bổ sung ECS chạy API, một RDS và OSS bucket, hãy lập bảng cho mỗi đối tượng gồm: ID dự kiến, region/zone, điều kiện trước khi tạo, phụ thuộc runtime, dữ liệu cần bảo vệ, cách thu hồi và tài nguyên có thể tiếp tục tính phí. Sau đó mô tả quy trình thay ECS cũ bằng ECS mới mà không mất đơn hàng, gồm health check, chuyển traffic, rollback và sao lưu RDS.

## 12. Câu hỏi tự kiểm tra

1. Tại sao một API create ECS trả về thành công chưa chứng minh ứng dụng đã sẵn sàng nhận traffic?
2. Trong quan hệ VPC → vSwitch → ECS, thứ tự tạo và thứ tự xóa khác nhau ra sao? Có trường hợp nào phải thêm bước trước khi xóa ECS?
3. Tại sao RDS thường là phụ thuộc vận hành của API nhưng có thể không phải phụ thuộc tạo lập của ECS?
4. Vì sao một ECS đã Stopped hoặc Release vẫn có thể liên quan đến chi phí?
5. Terraform biết thứ tự tạo VPC và vSwitch trong ví dụ từ đâu? Khi nào mới cần khai báo depends_on?
6. Vì sao không được xóa một OSS bucket dùng chung chỉ vì một dịch vụ đã dừng?
7. Khi tài nguyên bị thay đổi ngoài IaC, nên dùng nguồn thông tin nào để xác định thay đổi và tác nhân thực hiện?
8. Cần kiểm chứng những gì để kết luận một môi trường thử nghiệm thực sự đã được thu hồi?

**Gợi ý đáp án ngắn:** (1) phải chờ trạng thái ổn định, xác minh cấu hình và health; (2) tạo VPC trước, xóa ECS/phụ thuộc trước vSwitch rồi VPC và bảo vệ dữ liệu trước; (3) phụ thuộc kết nối ứng dụng không nhất thiết ràng buộc API cấp phát; (4) tùy chế độ tính phí và tài nguyên còn giữ; (5) tham chiếu ID sinh phụ thuộc ngầm, depends_on cho điều kiện không thể biểu diễn qua tham chiếu; (6) còn ứng dụng, dữ liệu và chủ sở hữu khác; (7) plan/state, ActionTrail, Cloud Config khi hỗ trợ; (8) kiểm kê theo region, dữ liệu còn giữ và đối soát phí.

## 13. Tài liệu tham khảo chính thức

- [Alibaba Cloud VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch) — phạm vi region/zone, tạo và xóa mạng, ví dụ Terraform.
- [ECS instance overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52) — vòng đời và trạng thái instance.
- [Release an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance) và [Stop an ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance) — khác biệt stop/release và lưu ý phí, dữ liệu.
- [Release a cloud disk](https://www.alibabacloud.com/help/en/ecs/user-guide/release-a-disk) — cơ chế giữ/xóa đĩa.
- [Delete OSS buckets](https://www.alibabacloud.com/help/en/oss/user-guide/delete-buckets) và [OSS lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/) — xóa bucket và vòng đời object.
- [Terraform Alibaba Cloud provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs) — tài nguyên, tham số, phiên bản provider.
- [Cloud Config configuration timeline](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-configuration-timeline-of-a-resource) và [ActionTrail overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — theo dõi thay đổi cấu hình, quan hệ và thao tác quản lý.
- [Delete a resource group](https://www.alibabacloud.com/help/en/resource-management/resource-group/user-guide/delete-a-resource-group) — điều kiện xóa Resource Group.

Các ví dụ trong bài dùng để học phương pháp. Trước khi thực hành trên môi trường thực tế, luôn xác minh tài liệu, khả năng dịch vụ tại region đã chọn, tác động dữ liệu và phí ở thời điểm triển khai.
