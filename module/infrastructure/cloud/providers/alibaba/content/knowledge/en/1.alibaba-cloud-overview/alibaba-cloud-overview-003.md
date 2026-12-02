# Region, Availability Zone và phạm vi tài nguyên trên Alibaba Cloud

Trong lộ trình **CLOUD_PROVIDERS_ALIBABA**, người học sẽ xây dựng và vận hành ứng dụng trên Alibaba Cloud bằng các dịch vụ như VPC, ECS, OSS, cơ sở dữ liệu, container và serverless. Trước khi tạo tài nguyên hoặc triển khai hệ thống, cần trả lời ba câu hỏi: **Tài nguyên được đặt ở đâu? Sự cố ở phạm vi nào có thể ảnh hưởng đến nó? Tài nguyên nào có thể kết nối hoặc được sử dụng chung?** Region, Availability Zone và phạm vi tài nguyên là nền tảng để trả lời những câu hỏi này.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Region** (khu vực triển khai) và **Availability Zone / Zone** (vùng sẵn sàng) theo vị trí địa lý và miền sự cố.
- Phân loại tài nguyên theo phạm vi **toàn cục**, **Region** hoặc **Zone**, thay vì giả định mọi dịch vụ tuân theo một quy tắc giống nhau.
- Giải thích vì sao VPC có thể chứa nhiều vSwitch ở các Zone khác nhau, trong khi một ECS và đĩa thông thường được gắn với một Zone cụ thể.
- Thiết kế sơ bộ hệ thống một Zone, nhiều Zone và nhiều Region theo yêu cầu độ trễ, tính sẵn sàng, khôi phục thảm họa và chi phí.
- Kiểm tra Region/Zone trước khi tạo dịch vụ, kết nối mạng hoặc lập kế hoạch di chuyển dữ liệu.

## 2. Region và Availability Zone là gì?

### 2.1. Region: vị trí địa lý cấp khu vực

Một **Region** là khu vực địa lý nơi Alibaba Cloud cung cấp tài nguyên điện toán và dịch vụ. Mỗi Region có một **Region ID** dùng trong API, SDK và công cụ hạ tầng dưới dạng mã, chẳng hạn `cn-hangzhou` (China — Hangzhou) hoặc `ap-southeast-1` (Singapore).

Chọn Region ảnh hưởng trực tiếp đến:

1. **Độ trễ tới người dùng**: vị trí gần người dùng thường giúp giảm độ trễ, nhưng kết quả thực tế còn phụ thuộc đường truyền và nhà mạng.
2. **Vị trí lưu trữ dữ liệu**: các quy định về nơi cư trú dữ liệu (data residency), hợp đồng và yêu cầu tuân thủ cần được xem xét từ đầu.
3. **Khả năng cung cấp dịch vụ**: không phải sản phẩm, loại máy ECS hoặc tính năng nào cũng có mặt tại mọi Region.
4. **Kết nối nội bộ**: tài nguyên ở các Region khác nhau không tự động nằm trong cùng một mạng riêng.
5. **Chi phí**: giá tài nguyên, băng thông, truyền dữ liệu và dịch vụ liên vùng có thể khác nhau theo Region.

Đối với phần lớn tài nguyên có chọn Region lúc tạo, không tồn tại thao tác đơn giản để đổi thuộc tính Region tại chỗ. Chuyển sang Region khác thường đòi hỏi **tạo tài nguyên đích, sao chép/đồng bộ dữ liệu, cập nhật cấu hình và chuyển lưu lượng**. Phương án cụ thể phụ thuộc dịch vụ.

### 2.2. Availability Zone: miền sự cố bên trong Region

Một **Availability Zone** (thường viết **AZ**, trong tài liệu Alibaba Cloud cũng gọi là **Zone**) là một khu vực hạ tầng độc lập về nguồn điện và mạng trong một Region. Một Region có thể có nhiều Zone, với mã Zone riêng; số Zone và tính năng hỗ trợ phải kiểm tra theo Region và từng sản phẩm.

Các Zone trong cùng Region được kết nối bằng mạng nội bộ có độ trễ thấp. Tuy nhiên, chúng được thiết kế thành những **miền sự cố tách biệt**: sự cố hạ tầng cục bộ tại một Zone không nhất thiết gây ảnh hưởng tới Zone khác. Bởi vậy, đặt hai bản sao ứng dụng vào hai Zone khác nhau giúp giảm rủi ro điểm lỗi đơn (single point of failure).

**Giới hạn quan trọng:** triển khai nhiều Zone không tương đương triển khai nhiều Region. Nếu sự cố ảnh hưởng đến cả Region, các thành phần đặt trong những Zone của Region đó vẫn có thể ngừng hoạt động.

```mermaid
flowchart TB
    Account["Tài khoản Alibaba Cloud"]
    Account --> R1["Region R1"]
    Account --> R2["Region R2"]
    R1 --> A1["Zone A"]
    R1 --> B1["Zone B"]
    R2 --> A2["Zone A"]
    R2 --> B2["Zone B"]
    A1 --> ECS1["ECS ứng dụng 1"]
    B1 --> ECS2["ECS ứng dụng 2"]
    A2 --> ECS3["ECS dự phòng"]
    classDef zone fill:#edf4ff,stroke:#5980b9,color:#172333
    class A1,B1,A2,B2 zone
```

Sơ đồ trên chỉ mô tả **quan hệ vị trí**. ECS ở Region R2 không tự động nhận mã nguồn, dữ liệu, cấu hình hoặc lưu lượng từ Region R1; các cơ chế đồng bộ và chuyển đổi khi sự cố phải được thiết kế riêng.

### 2.3. So sánh nhanh

| Tiêu chí | Region | Availability Zone |
| --- | --- | --- |
| Ý nghĩa | Phạm vi địa lý triển khai dịch vụ | Miền hạ tầng và miền sự cố bên trong Region |
| Quan hệ | Một Region có thể gồm nhiều Zone | Mỗi Zone thuộc một Region xác định |
| Mục tiêu khi chọn | Gần người dùng, tuân thủ, danh mục dịch vụ, chi phí | Phân tán rủi ro, vị trí máy/đĩa và độ trễ nội vùng |
| Kết nối | Hai Region cần cấu hình kết nối phù hợp nếu muốn dùng mạng riêng | Nhiều Zone trong cùng VPC có thể kết nối qua mạng nội bộ, tùy quy tắc mạng |
| Khả năng chịu lỗi | Cần ít nhất một Region khác cho kế hoạch khôi phục sự cố toàn Region | Nhiều Zone giúp giảm tác động của lỗi tại một Zone |

## 3. Phạm vi tài nguyên: global, regional và zonal

**Phạm vi tài nguyên (resource scope)** cho biết tài nguyên được tạo, quản lý, định tuyến hoặc sử dụng ở cấp nào. Đây là một thuộc tính của **từng dịch vụ và từng loại tài nguyên**; không nên suy luận chỉ từ tên dịch vụ.

- **Toàn cục (global)**: các đối tượng quản trị có hiệu lực xuyên Region theo quy tắc của sản phẩm, ví dụ danh tính và chính sách RAM. “Toàn cục” không có nghĩa mọi tài nguyên được RAM cấp quyền cũng trở thành toàn cục.
- **Cấp Region (regional)**: tài nguyên gắn với một Region; khi thao tác trong console/API thường phải chọn đúng Region. Ví dụ VPC, security group hoặc OSS bucket.
- **Cấp Zone (zonal)**: tài nguyên có vị trí ở một Zone cụ thể. Ví dụ ECS, vSwitch và đĩa khối thông thường.

### 3.1. Bản đồ phạm vi của những tài nguyên thường gặp

| Dịch vụ / tài nguyên | Phạm vi chính | Hệ quả thực tế |
| --- | --- | --- |
| **RAM**: user, role, policy | Toàn cục | Danh tính và chính sách có thể dùng để cấp quyền cho dịch vụ ở nhiều Region; quyền cụ thể vẫn phải khớp ARN, action và điều kiện chính sách. |
| **VPC** | Region | Một VPC chứa các vSwitch ở nhiều Zone **của cùng Region**; không mở rộng chính VPC đó sang Region khác. |
| **vSwitch** (mạng con trong VPC) | Zone | Mỗi vSwitch thuộc đúng một Zone; muốn triển khai ECS ở Zone khác phải chọn/tạo vSwitch tại Zone đó. |
| **ECS instance** | Zone | Máy ảo được đặt ở Zone đã chọn; loại instance và dung lượng cung cấp có thể khác giữa các Zone. |
| **Cloud disk / EBS thông thường** | Zone | Đĩa và ECS gắn đĩa cần tương thích về Zone; không thể mặc nhiên gắn một đĩa của Zone A trực tiếp vào ECS ở Zone B. |
| **Security group** | Region và VPC | Có thể áp dụng cho các ECS phù hợp trong cùng VPC/Region, kể cả khác Zone; không sử dụng một nhóm trực tiếp xuyên Region. |
| **Custom ECS image** | Region | Để dùng ở Region khác cần sao chép image tới Region đích theo cơ chế ECS. |
| **Snapshot ECS** | Region | Snapshot có phạm vi Region; sao lưu hoặc khôi phục xuyên Region cần kiểm tra tính năng/cơ chế sao chép tương ứng. |
| **OSS bucket** | Region | Region được chọn khi tạo bucket và không đổi trực tiếp; tất cả object trong bucket thuộc Region của bucket. OSS không yêu cầu người dùng chọn Zone cho từng object. |
| **ApsaraDB RDS instance** | Region; bố trí theo Zone | Region được cố định lúc tạo; dịch vụ/phiên bản hỗ trợ các lựa chọn single-zone, multi-zone hoặc di chuyển Zone theo điều kiện cụ thể. |

> **Phân biệt vị trí và phạm vi quản trị:** một tài nguyên có thể quản lý ở cấp Region nhưng vẫn triển khai các thành phần xử lý ở nhiều Zone. Ví dụ RDS là instance thuộc một Region; cấu hình nhiều Zone của nó có thể đặt bản chính và bản dự phòng ở các Zone khác nhau. Không được suy ra rằng mọi dịch vụ regional đều có khả năng chịu lỗi đa Zone theo mặc định.

### 3.2. Mối quan hệ VPC, vSwitch, ECS và bảo mật

Giả sử một ứng dụng chạy tại Region R1 với VPC `10.20.0.0/16`:

```text
Region R1
└── VPC app-vpc (10.20.0.0/16)                 [regional]
    ├── vSwitch app-a (10.20.1.0/24) — Zone A  [zonal]
    │   └── ECS app-1                           [zonal]
    ├── vSwitch app-b (10.20.2.0/24) — Zone B  [zonal]
    │   └── ECS app-2                           [zonal]
    └── Security group app-sg                  [regional, trong VPC]

Region R2
└── VPC dr-vpc (CIDR không trùng)               [regional riêng]
    └── vSwitch dr-a — Zone A                  [zonal riêng]
```

`app-1` và `app-2` có thể giao tiếp bằng địa chỉ IP riêng nếu cấu hình route, security group, network ACL và các quy tắc bảo mật cho phép. **Cùng Region không có nghĩa tự động thông mạng**: hai VPC riêng biệt vẫn cần cơ chế như VPC Peering Connection hoặc Cloud Enterprise Network (CEN), tùy mô hình. Kết nối xuyên Region cũng cần cấu hình mạng phù hợp; không được giả định rằng có đường truyền riêng chỉ vì cùng tài khoản.

Về phân quyền, **RAM** kiểm soát người hoặc dịch vụ nào được gọi API; **security group** và những thành phần mạng khác kiểm soát lưu lượng tới/từ ECS. Hai lớp giải quyết những vấn đề khác nhau và đều phải được cấu hình.

### 3.3. Trường hợp dễ nhầm: OSS và kết nối cùng Region

OSS bucket có phạm vi Region và được truy cập qua **endpoint**. Chẳng hạn ở Region `cn-hangzhou`:

- Endpoint Internet: `oss-cn-hangzhou.aliyuncs.com`.
- Endpoint nội bộ: `oss-cn-hangzhou-internal.aliyuncs.com`.

Nếu ECS và bucket ở **cùng Region**, sử dụng endpoint nội bộ phù hợp thường giúp giao tiếp qua mạng Alibaba Cloud mà không đi qua Internet công cộng; cần đối chiếu biểu phí và cấu hình DNS thực tế. Bucket ở Region khác sẽ không tự trở thành tài nguyên nội bộ của ECS chỉ bằng cách đổi địa chỉ endpoint.

Khi cần sao chép object sang Region thứ hai, có thể thiết lập **OSS Cross-Region Replication (CRR)** giữa hai bucket. CRR là cơ chế sao chép **bất đồng bộ**, có độ trễ và giới hạn; không thể coi là đồng bộ tức thời, cũng không mặc nhiên thay thế phương án backup/restore và khôi phục ứng dụng. Các cấu hình cấp bucket như bucket policy hoặc lifecycle rule cần được đánh giá riêng vì không phải mọi cấu hình đều được CRR đồng bộ.

## 4. Đặt tài nguyên ở đâu để vừa nhanh vừa có khả năng chịu lỗi?

### 4.1. Một Zone: đơn giản, nhưng có điểm lỗi tập trung

Trong môi trường học tập hoặc thử nghiệm, một ECS cùng vSwitch và cơ sở dữ liệu ở một Zone giúp giảm số thành phần phải cấu hình. Đổi lại, sự cố Zone đó có thể khiến toàn bộ ứng dụng ngừng hoạt động. Việc tạo nhiều ECS **trong cùng Zone** vẫn chưa loại bỏ rủi ro Zone.

### 4.2. Nhiều Zone trong một Region: mức nền cho ứng dụng cần sẵn sàng cao

Một thiết kế ứng dụng web có thể gồm:

```mermaid
flowchart TB
    Client["Người dùng"] --> LB["Cân bằng tải hỗ trợ đa Zone"]
    subgraph REG["Region R1 — một VPC"]
      subgraph AZA["Zone A"]
        A["vSwitch A + ECS app-1"]
        DB1["RDS: node chính (minh họa)"]
      end
      subgraph AZB["Zone B"]
        B["vSwitch B + ECS app-2"]
        DB2["RDS: node dự phòng (minh họa)"]
      end
      DB1 -. "Sao chép theo cấu hình RDS" .-> DB2
    end
    LB --> A
    LB --> B
    A --> DB1
    B --> DB1
```

**Điều kiện để kiến trúc thực sự chịu lỗi:**

1. Ứng dụng có ít nhất hai instance hoạt động độc lập; trạng thái phiên không chỉ nằm trong bộ nhớ một instance, hoặc có giải pháp lưu trữ phiên dùng chung.
2. Thành phần cân bằng tải phải được triển khai và cấu hình theo khả năng multi-zone của đúng sản phẩm, đồng thời có kiểm tra sức khỏe để ngừng gửi yêu cầu đến instance hỏng.
3. Cơ sở dữ liệu phải có chế độ HA/multi-zone hỗ trợ thực sự; **hai ECS khác Zone không tự làm cho một RDS single-zone trở nên chịu lỗi**.
4. Các phụ thuộc khác như cache, message queue, NAT, cấu hình ứng dụng, secrets và giám sát cũng phải được xem xét theo miền sự cố của chúng.
5. Hệ thống phải được thử nghiệm failover và phục hồi dữ liệu, thay vì chỉ kiểm tra trạng thái `Running` trên console.

### 4.3. Nhiều Region: phục vụ địa lý rộng hoặc khôi phục sự cố lớn

Khi mục tiêu là phục hồi sau sự cố toàn Region hoặc đáp ứng yêu cầu lưu trữ dữ liệu đa khu vực, cần một phương án **multi-region**: vùng chính xử lý tải thường ngày, vùng phụ có năng lực phục hồi hoặc hoạt động song song.

| Kiến trúc | Chống lỗi của một instance | Chống lỗi của một Zone | Chống lỗi toàn Region | Chi phí/vận hành |
| --- | --- | --- | --- | --- |
| Một instance, một Zone | Không | Không | Không | Thấp nhất, đơn giản nhất |
| Nhiều instance, một Zone | Có thể, nếu có cân bằng tải | Không | Không | Tăng theo số instance |
| Nhiều Zone, một Region | Có, nếu phân tán đúng cách | Có thể, nếu **mọi phụ thuộc trọng yếu** đều có HA | Không | Cao hơn, cần cơ chế failover |
| Nhiều Region | Có thể | Có thể | Có thể, **nếu** dữ liệu, định tuyến và quy trình chuyển vùng đã được thiết kế/kiểm thử | Cao và phức tạp hơn đáng kể |

Các khái niệm cần xác định trước khi chọn mô hình:

- **RTO (Recovery Time Objective)**: thời gian gián đoạn tối đa chấp nhận được khi phục hồi.
- **RPO (Recovery Point Objective)**: lượng dữ liệu tối đa có thể mất, biểu diễn bằng khoảng thời gian giữa dữ liệu cuối cùng được giữ lại và lúc xảy ra sự cố.
- **Failover**: chuyển xử lý sang instance, Zone hoặc Region khác. Mức tự động phụ thuộc đúng dịch vụ và cấu hình của ứng dụng.

Ví dụ: một yêu cầu **RPO gần bằng 0** không thể được bảo đảm chỉ bằng OSS CRR bất đồng bộ; phải đánh giá cơ chế nhất quán dữ liệu, tần suất sao lưu và độ trễ sao chép. Tương tự, có sẵn một Region phụ không có nghĩa **RTO ngắn** nếu chưa chuẩn bị DNS, cấu hình, dữ liệu và thao tác chuyển tải.

## 5. Cách chọn Region và Zone theo nhu cầu thực tế

Giả sử một nền tảng bán hàng phục vụ khách tại Việt Nam và các nước Đông Nam Á, sử dụng ECS, OSS và RDS. Nhóm triển khai đang cân nhắc Region gần người dùng, sau đó chọn các Zone cho môi trường production.

| Bước | Điều cần kiểm tra | Quyết định hoặc đầu ra |
| --- | --- | --- |
| 1. Xác định người dùng | Khách truy cập ở đâu? Có yêu cầu dữ liệu phải nằm trong một quốc gia/khu vực cụ thể không? | Danh sách Region ứng viên sau khi kiểm tra pháp lý và yêu cầu dữ liệu. |
| 2. Kiểm tra dịch vụ | Region đó có đúng loại ECS, engine/phiên bản RDS, tính năng OSS, ALB và các dịch vụ cần dùng không? | Loại bỏ Region không đáp ứng tính năng. |
| 3. Đo kết nối | Độ trễ thực tế từ vị trí người dùng, hệ thống đối tác và nguồn dữ liệu; đường truyền giữa các thành phần. | Region chính có độ trễ chấp nhận được, dựa trên số liệu đo. |
| 4. Lập sơ đồ mạng | CIDR VPC, CIDR vSwitch từng Zone, kết nối đối tác và các VPC hiện có. | Các dải IP không chồng lấn; phương án peering/CEN nếu cần. |
| 5. Kiểm tra Zone | Có ít nhất hai Zone hỗ trợ loại ECS và cấu hình RDS dự định dùng? Có đủ dung lượng tài nguyên và hạn mức? | Chọn Zone A/B dựa trên khả năng cung cấp thực tế. |
| 6. Xác định mức chịu lỗi | SLA/SLO nội bộ, RTO, RPO, cách đặt dữ liệu và phụ thuộc. | Chọn single-zone, multi-zone hoặc multi-region có căn cứ. |
| 7. Ước tính chi phí | Giá theo Region, số bản sao, lưu lượng inter-zone/inter-region, dữ liệu ra Internet, sao lưu. | Dự toán trước khi tạo tài nguyên tốn phí. |

Không nên chọn một Zone chỉ vì tên chữ cái của nó. Kiểm tra **tồn kho loại ECS**, **Zone thực sự được RDS và cân bằng tải hỗ trợ**, cùng danh sách `zone_id` từ API/console. Kế hoạch cũng phải tính tới việc hạn mức (quota) và khả năng cung cấp thay đổi theo thời gian.

## 6. Thực hành: dựng khung VPC hai Zone bằng Terraform

Bài tập dưới đây chỉ tạo **sơ đồ mạng cơ sở**: một VPC ở một Region và hai vSwitch ở hai Zone. Chưa triển khai ECS/RDS/ALB nên chưa thể kết luận ứng dụng có HA. Ví dụ dùng Alibaba Cloud Terraform Provider; tài khoản chạy lệnh cần quyền phù hợp và cấu hình xác thực an toàn bằng môi trường hoặc cơ chế được nhà cung cấp hỗ trợ.

```hcl
terraform {
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 1.0"
    }
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-1" # Ví dụ: Singapore; kiểm tra thực tế trước khi chạy.
}

provider "alicloud" {
  region = var.region
}

# Liệt kê Zone có thể tạo vSwitch trong Region đã chọn.
data "alicloud_zones" "available" {
  available_resource_creation = "VSwitch"
}

resource "alicloud_vpc" "app" {
  vpc_name   = "learning-app-vpc"
  cidr_block = "10.20.0.0/16"
}

# Điều kiện tiên quyết: Region phải trả về ít nhất 2 Zone thích hợp.
resource "alicloud_vswitch" "app_a" {
  vpc_id     = alicloud_vpc.app.id
  zone_id    = data.alicloud_zones.available.zones[0].id
  cidr_block = "10.20.1.0/24"
  vswitch_name = "learning-app-a"
}

resource "alicloud_vswitch" "app_b" {
  vpc_id     = alicloud_vpc.app.id
  zone_id    = data.alicloud_zones.available.zones[1].id
  cidr_block = "10.20.2.0/24"
  vswitch_name = "learning-app-b"
}

output "region_id" {
  value = var.region
}

output "selected_zones" {
  value = [
    alicloud_vswitch.app_a.zone_id,
    alicloud_vswitch.app_b.zone_id
  ]
}
```

**Ý nghĩa của ví dụ:** `alicloud_vpc.app` là tài nguyên cấp Region; hai `alicloud_vswitch` dùng chung `vpc_id` nhưng có hai `zone_id` khác nhau. Mỗi CIDR con (`10.20.1.0/24`, `10.20.2.0/24`) nằm trong CIDR của VPC và không chồng lấn.

Thực hiện có kiểm soát trong môi trường thực hành:

1. Kiểm tra Region, Zone, quyền và cấu hình Terraform Provider. Tra cứu Zone hỗ trợ loại ECS/RDS dự kiến, bởi data source trên mới lọc khả năng tạo **vSwitch**.
2. Lưu cấu hình thành `main.tf`, chạy `terraform init` rồi `terraform plan`; kiểm tra tài nguyên và Region dự kiến trước khi áp dụng.
3. Chỉ khi đã kiểm tra ngân sách và phạm vi tài khoản, chạy `terraform apply`. Xác minh VPC xuất hiện ở đúng Region và hai vSwitch nằm ở hai Zone khác nhau.
4. Ghi nhận `region_id`, `selected_zones`, `vpc_id` và CIDR. Nếu tiếp tục bài thực hành, triển khai hai ECS vào hai vSwitch; kiểm tra IP riêng, security group và đường đi mạng bằng phép thử phù hợp.
5. Khi kết thúc môi trường tạm, chạy `terraform plan -destroy` để kiểm tra và `terraform destroy` sau khi chắc chắn không có dữ liệu/tài nguyên cần giữ lại.

> **Giới hạn của ví dụ:** cú pháp chọn `zones[0]` và `zones[1]` giả định có ít nhất hai Zone và danh sách trả về thích hợp tại thời điểm chạy. Với production, nên xác nhận từng Zone theo instance type, khả năng sẵn có và yêu cầu HA; không dùng thứ tự phần tử như một cam kết kiến trúc cố định.

## 7. Những nhầm lẫn thường gặp và cách sửa

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Cùng tài khoản thì ECS ở Region A truy cập được IP riêng của ECS ở Region B.” | Tài khoản là phạm vi quản trị; kết nối mạng liên Region cần cấu hình tuyến/kết nối và kiểm soát truy cập phù hợp. |
| “Hai ECS ở cùng Region đã là HA.” | Nếu cùng Zone, lỗi Zone vẫn có thể làm hỏng cả hai; nếu khác Zone, các phụ thuộc dùng chung vẫn có thể là điểm lỗi đơn. |
| “VPC có nhiều Zone nên vSwitch cũng có nhiều Zone.” | VPC cấp Region, nhưng **mỗi vSwitch nằm trong một Zone**. |
| “Có thể chuyển ECS, RDS hay OSS sang Region khác bằng cách sửa trường Region.” | Thường phải dùng quy trình migration/sao chép/khôi phục theo từng dịch vụ; OSS bucket không đổi trực tiếp Region. |
| “RDS thuộc Region nên mặc định đã chịu lỗi nhiều Zone.” | Khả năng multi-zone phụ thuộc phiên bản, cấu hình triển khai và Region; phải chọn và xác minh chế độ HA thích hợp. |
| “Có RAM policy cấp quyền là mạng thông.” | RAM cho phép hoặc từ chối hành động API; kết nối ứng dụng vẫn phụ thuộc VPC, route, security group và whitelist. |
| “Dữ liệu OSS sao chép qua CRR sẽ có ngay ở Region dự phòng.” | CRR bất đồng bộ; cần xác định độ trễ, phạm vi đồng bộ và cách chuyển hệ thống sang Region phụ. |
| “Dùng endpoint Internet và endpoint nội bộ có cùng chi phí/đường đi.” | Đường đi, tính ổn định và cách tính phí khác nhau; ECS/OSS cùng Region nên xem xét endpoint nội bộ và kiểm tra tài liệu phí hiện hành. |

## 8. Bài tập tình huống và tiêu chí hoàn thành

**Bối cảnh:** Hệ thống API có hai ECS xử lý request, một RDS MySQL, một OSS bucket lưu file tải lên. Khách hàng muốn hệ thống vẫn hoạt động khi **một Zone** ngừng hoạt động, đồng thời cần kế hoạch mở rộng sang Region thứ hai khi doanh nghiệp phát triển.

Hãy đề xuất một sơ đồ gồm Region, VPC, ít nhất hai vSwitch, ECS, cân bằng tải, RDS và OSS. Sau đó mô tả rõ:

1. Mỗi tài nguyên có phạm vi gì? Chỉ ra những thành phần bắt buộc phải ở cùng Region hoặc cùng Zone để hoạt động theo cách đề xuất.
2. Request đi từ người dùng đến ECS ở Zone A/B như thế nào? Cơ chế nào dừng gửi request tới ECS không khỏe?
3. RDS có chế độ HA/multi-zone nào ở Region dự kiến? Nếu chỉ có RDS single-zone, điểm lỗi còn lại ở đâu?
4. OSS bucket nằm ở Region nào, dùng endpoint nào từ ECS, và dữ liệu sẽ được sao chép sang Region khác bằng cách nào?
5. Nếu toàn bộ Region chính gặp sự cố, những bước nào phải thực hiện để chuyển request, khôi phục dữ liệu và kiểm tra hệ thống hoạt động trở lại?

**Đạt yêu cầu khi:** sơ đồ phân biệt đúng phạm vi Region/Zone, không sử dụng một vSwitch xuyên Zone, nhận diện đủ điểm lỗi đơn, xác định được ít nhất một phương án failover và nêu rõ RTO/RPO cần kiểm thử. Một sơ đồ có hai ECS khác Zone **chưa đủ** nếu database hoặc tầng truy cập còn phụ thuộc vào một Zone duy nhất.

## 9. Ghi nhớ để áp dụng ở các bài sau

**Region quyết định vị trí địa lý và ranh giới lớn của dịch vụ; Zone quyết định nơi đặt tài nguyên hạ tầng và một miền sự cố bên trong Region; scope quyết định tài nguyên có thể được tạo, quản lý và sử dụng ở đâu.** Khi xây dựng Alibaba Cloud với ECS, VPC, OSS, RDS và các dịch vụ container/serverless, hãy xác định scope của từng tài nguyên trước khi viết IaC hoặc thiết kế HA. Kiểm tra mức hỗ trợ thực tế của sản phẩm và thử phục hồi mới có thể kết luận kiến trúc đáp ứng yêu cầu độ tin cậy.

### Tài liệu chính thức tham khảo

- [Alibaba Cloud — Regions and zones (hướng dẫn lựa chọn)](https://www.alibabacloud.com/help/en/cloud-migration-guide-for-beginners/latest/regions-and-zones)
- [ECS — Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones)
- [ECS — Resource locations](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-47)
- [VPC — VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch)
- [RDS — FAQ about regions and zones](https://www.alibabacloud.com/help/en/rds/support/faq-about-regions-and-zones)
- [OSS — Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints)
- [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/)
- [RAM — Resilience in RAM](https://www.alibabacloud.com/help/en/ram/support/resilience-in-ram)
