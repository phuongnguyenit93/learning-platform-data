# Resource ID, endpoint và quy ước đặt tên trên Alibaba Cloud

Khi xây dựng ứng dụng trên **Alibaba Cloud**, một tài nguyên thường xuất hiện dưới nhiều hình thức: tên mà kỹ sư đặt để dễ nhận biết, ID do hệ thống cấp để gọi API, địa chỉ endpoint để kết nối và các tag để phục vụ quản trị. Nhầm lẫn những giá trị này có thể khiến ứng dụng gọi sai region, cấu hình sai quyền truy cập hoặc thao tác nhầm tài nguyên production.

Bài học thuộc chương **Tổng quan Alibaba Cloud** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Các khái niệm dưới đây sẽ được sử dụng xuyên suốt khi triển khai mạng VPC, máy chủ ECS, lưu trữ OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Mục tiêu là biết **xác định đúng tài nguyên, kết nối đúng dịch vụ và đặt tên có hệ thống**, tạo nền tảng cho hạ tầng an toàn, có khả năng mở rộng, dễ giám sát và phân bổ chi phí.

Sau bài học, người học có thể:

- Phân biệt resource ID, resource name, region/zone ID, ARN, tag, endpoint và địa chỉ truy cập thực tế của ứng dụng.
- Chọn đúng public endpoint hoặc internal/VPC endpoint theo dịch vụ, region và vị trí của bên gọi.
- Thiết kế quy ước đặt tên phù hợp với giới hạn của từng loại tài nguyên, đặc biệt là OSS bucket.
- Truyền ID giữa các tài nguyên bằng Infrastructure as Code (IaC), ghi nhận metadata phục vụ vận hành và xử lý các lỗi định danh thường gặp.

## 1. Bức tranh tổng thể: định danh khác với địa chỉ kết nối

Giả sử nhóm phát triển vận hành dịch vụ `orders` tại Singapore và lưu tệp hóa đơn trên OSS. Những giá trị sau phục vụ các mục đích khác nhau:

| Khái niệm | Ví dụ minh họa | Trả lời câu hỏi |
| --- | --- | --- |
| **Account ID** | `<account-id>` | Tài nguyên thuộc tài khoản Alibaba Cloud nào? |
| **Region ID** | `ap-southeast-1` | Tài nguyên được triển khai ở vùng nào? |
| **Zone ID** | Một zone khả dụng trong `ap-southeast-1` | Một tài nguyên có ràng buộc zone nằm ở đâu? |
| **Resource ID** | `i-<id-do-ecs-cap>`, `vpc-<id-do-vpc-cap>` | API phải tham chiếu đến đối tượng cụ thể nào? |
| **Resource name** | `acme-prod-orders-api-apse1-01` | Con người nhận biết đối tượng này như thế nào? |
| **Tag** | `environment=prod`, `project=orders` | Lọc, kiểm kê và phân bổ chi phí theo tiêu chí gì? |
| **API endpoint** | `ecs.ap-southeast-1.aliyuncs.com` | SDK/API gửi yêu cầu quản lý tới dịch vụ ở đâu? |
| **Resource access address** | `<bucket>.oss-ap-southeast-1.aliyuncs.com` | Truy cập dữ liệu hoặc kết nối ứng dụng tới tài nguyên bằng địa chỉ nào? |
| **ARN** | `acs:ram::<account-id>:role/<role-name>` | Trong ngữ cảnh RAM, tài nguyên hoặc principal được biểu diễn để phân quyền như thế nào? |

**Nguyên tắc cốt lõi:** một cái tên dễ đọc không thay thế resource ID; resource ID không phải là hostname; endpoint không xác định duy nhất một tài nguyên. Khi tra cứu hoặc vận hành, cần ghi nhận cả **tài khoản, dịch vụ, region, loại tài nguyên và ID**. Zone được bổ sung nếu loại tài nguyên có ràng buộc zone.

```text
Tài khoản Alibaba Cloud
  └── Region: ap-southeast-1 (Singapore)
       ├── VPC: ID do Alibaba Cloud cấp, tên do đội vận hành đặt
       │    └── vSwitch: ID riêng, nằm trong một zone
       │         └── ECS: InstanceId riêng, có private IP
       └── OSS: bucket có tên duy nhất toàn OSS, object có object key

Ứng dụng / CLI / SDK ──[endpoint của dịch vụ trong region]──> API Alibaba Cloud
                                    └──[resource ID / bucket + object key]──> Đối tượng
```

## 2. Resource ID: ai tạo và sử dụng khi nào?

**Resource ID** là định danh do dịch vụ cấp khi tạo đối tượng. API thường dùng ID để đọc trạng thái, cập nhật cấu hình, gắn tag hoặc tham chiếu tài nguyên phụ thuộc. ID là một chuỗi dữ liệu *opaque*: hãy lưu và chuyển tiếp nguyên vẹn, không tự phân tích phần hậu tố để suy ra account, region hay thứ tự tạo.

| Dịch vụ / đối tượng | Trường ID thường gặp | Cách sử dụng |
| --- | --- | --- |
| ECS instance | `InstanceId`, thường có tiền tố `i-` | Tra cứu, khởi động hoặc quản lý máy ảo cụ thể |
| VPC | `VpcId`, thường có tiền tố `vpc-` | Gắn vSwitch và các thành phần mạng vào đúng VPC |
| vSwitch | `VSwitchId`, thường có tiền tố `vsw-` | Chọn mạng con để đặt ECS hoặc tài nguyên khác |
| Security Group | `SecurityGroupId`, thường có tiền tố `sg-` | Chọn nhóm chính sách kiểm soát lưu lượng |
| ApsaraDB RDS instance | `DBInstanceId` | Chỉ rõ instance cơ sở dữ liệu khi gọi API quản trị |
| OSS bucket | **Bucket name** | Định danh bucket trong OSS; không dùng một ECS-like instance ID |
| OSS object | **Object key** trong bucket | Định danh tệp/đối tượng, ví dụ `invoices/2026/0001.pdf` |

Các tiền tố trong bảng giúp đọc log; **không dùng tiền tố như hợp đồng định dạng cho mọi dịch vụ và mọi thời kỳ**. Hãy lấy ID thực tế từ phản hồi API, Terraform output, Resource Center hoặc trang chi tiết của dịch vụ. Ví dụ, khi API tạo VPC trả về `VpcId`, phải truyền đúng giá trị đó vào yêu cầu tạo vSwitch; tên VPC chỉ để người vận hành dễ tra cứu.

Lưu ý về vòng đời:

1. Tên hiển thị của nhiều loại tài nguyên có thể chỉnh sửa; ID của chính tài nguyên đó được giữ trong quá trình đổi tên, nếu dịch vụ hỗ trợ đổi tên.
2. Khi xóa rồi tạo lại tài nguyên, tài nguyên mới có thể nhận ID mới dù dùng lại tên cũ. Vì vậy không xem tên là khóa chính trong hệ thống triển khai.
3. Tên OSS bucket không thể đổi sau khi tạo; muốn dùng tên khác phải lập kế hoạch tạo bucket và di chuyển dữ liệu/cấu hình liên quan.
4. ID không tự cấp quyền. Quyền truy cập vẫn được kiểm tra theo RAM policy, identity, network policy và cấu hình dịch vụ.

### Resource ID và ARN không giống nhau

Trong **Resource Access Management (RAM)**, policy có thể tham chiếu tài nguyên qua **Alibaba Cloud Resource Name (ARN)**. Một dạng ARN trong policy là:

```text
acs:<ram-code>:<region>:<account-id>:<relative-resource-id>
```

Ví dụ ARN của một RAM role:

```text
acs:ram::<account-id>:role/orders-readonly
```

Ở ví dụ này, trường region để trống theo dạng ARN của RAM role. Một số API quản lý tài nguyên sử dụng biểu diễn `arn:acs:...`; vì vậy **phải tra định dạng ARN do API hoặc dịch vụ đang dùng quy định**, không tự nối tiền tố vào một resource ID. Khi viết RAM policy, chỉ sử dụng ARN và action được tài liệu phân quyền của dịch vụ hỗ trợ; tránh wildcard rộng chỉ vì dễ cấu hình.

## 3. Region, zone và endpoint

**Region** là phạm vi địa lý triển khai dịch vụ, ví dụ `ap-southeast-1` (Singapore). **Zone** là miền khả dụng bên trong region, áp dụng cho những tài nguyên như vSwitch và ECS. Khi làm việc với một API theo region, ta thường cần cả `RegionId` và endpoint tương ứng. Chọn sai region có thể khiến API không tìm thấy ID dù tài nguyên vẫn tồn tại ở region khác.

### 3.1 Các loại địa chỉ thường gặp

| Loại | Ví dụ tại Singapore | Sử dụng |
| --- | --- | --- |
| ECS public API endpoint | `https://ecs.ap-southeast-1.aliyuncs.com` | Gọi OpenAPI quản lý ECS qua mạng công cộng |
| ECS VPC API endpoint | `https://ecs-vpc.ap-southeast-1.aliyuncs.com` | Gọi OpenAPI ECS qua mạng nội bộ được hỗ trợ trong cùng region |
| OSS public endpoint | `https://oss-ap-southeast-1.aliyuncs.com` | Cấu hình OSS SDK/CLI truy cập OSS qua public network |
| OSS internal endpoint | `https://oss-ap-southeast-1-internal.aliyuncs.com` | ECS hoặc dịch vụ tương thích trong cùng region truy cập OSS qua mạng nội bộ |
| OSS bucket domain | `https://<bucket>.oss-ap-southeast-1.aliyuncs.com` | Domain hướng tới một bucket cụ thể, dùng trong ngữ cảnh truy cập object |
| Kết nối RDS | Địa chỉ kết nối hiển thị trên trang instance RDS | Ứng dụng kết nối tới database theo network type, cổng và cấu hình instance |
| Truy cập ứng dụng trên ECS | Private IP, public IP, EIP hoặc domain của load balancer | Client truy cập **ứng dụng đã triển khai**, không phải ECS OpenAPI |

Địa chỉ trong bảng là **ví dụ thực tế cho region `ap-southeast-1`**. Mỗi sản phẩm có danh sách endpoint riêng; không nên suy luận một cách máy móc từ endpoint của ECS sang RDS, ACK, Function Compute hoặc EventBridge. Hãy tra bảng *Endpoints* trong tài liệu API hoặc OpenAPI Explorer của **đúng dịch vụ, region và loại mạng**.

### 3.2 Hai luồng kết nối cần phân biệt

```mermaid
flowchart LR
    A[Pipeline triển khai / SDK] -->|HTTPS + RAM credentials| B[ECS OpenAPI endpoint]
    B -->|InstanceId| C[Quản lý ECS instance]
    D[Ứng dụng chạy trong ECS] -->|HTTPS + quyền OSS| E[OSS internal endpoint]
    E -->|Bucket + Object key| F[Đọc hoặc ghi object]
```

Luồng đầu tiên là **control plane**: API thay đổi hoặc đọc cấu hình hạ tầng. Luồng thứ hai là **data plane**: ứng dụng truy cập dữ liệu cần sử dụng. Dù cùng đi qua HTTPS, mỗi luồng có endpoint, request, quyền RAM và cách xử lý lỗi khác nhau.

### 3.3 Chọn public hay internal/VPC endpoint

- **Từ máy phát triển hoặc CI bên ngoài Alibaba Cloud:** thường dùng public endpoint đã được dịch vụ công bố, qua HTTPS và xác thực phù hợp.
- **Từ ECS hoặc workload trong VPC cùng region:** ưu tiên internal/VPC endpoint khi dịch vụ hỗ trợ; kiểm tra khả năng truy cập mạng và DNS. Điều này có thể giảm độ trễ và chi phí truyền dữ liệu so với đường public, tùy sản phẩm và loại lưu lượng.
- **Khác region:** không mặc định coi private endpoint có thể truy cập xuyên region, kể cả khi có kết nối mạng giữa các VPC. Kiểm tra hỗ trợ và thiết kế riêng cho nhu cầu liên vùng.
- **Đối với người dùng Internet:** không đưa internal endpoint hoặc private IP vào cấu hình client công cộng. Cân nhắc ứng dụng qua load balancer, domain phù hợp hoặc signed URL cho object, theo yêu cầu bảo mật.

**Trường hợp OSS cần nhớ:** khi cấu hình tham số `endpoint` cho OSS SDK, thường truyền domain **cấp dịch vụ** `oss-ap-southeast-1.aliyuncs.com` (hoặc biến thể `-internal`), đồng thời truyền **bucket name** ở tham số riêng. Không đặt `<bucket>.` vào `endpoint` nếu SDK mong đợi endpoint cấp dịch vụ; việc trộn hai giá trị có thể gây lỗi định tuyến hoặc chữ ký.

Ví dụ cấu hình *minh họa* (tên khóa do ứng dụng tự định nghĩa, không phải schema chung của Alibaba Cloud SDK):

```yaml
cloud:
  alibaba:
    region-id: ap-southeast-1
    ecs-api-endpoint: https://ecs.ap-southeast-1.aliyuncs.com
    oss:
      bucket: acme-prod-orders-files-apse1-7f2c
      endpoint: https://oss-ap-southeast-1-internal.aliyuncs.com
```

Đoạn cấu hình này chỉ phù hợp với ứng dụng có đường mạng nội bộ đến OSS Singapore. Nếu chạy từ laptop ngoài Alibaba Cloud, thay bằng public OSS endpoint. Credential nên lấy từ cơ chế cấp quyền an toàn (chẳng hạn RAM role cùng STS khi phù hợp), không nhúng AccessKey vào file cấu hình hoặc mã nguồn.

## 4. Quy ước đặt tên: để con người đọc được, máy vận hành được

Alibaba Cloud có nhiều sản phẩm với giới hạn tên khác nhau. Vì vậy, một **quy ước nội bộ** cần có hai tầng: mẫu tên dễ nhận biết và bộ quy tắc hợp lệ riêng cho từng loại tài nguyên.

Một mẫu tên gọn cho tài nguyên có thể đặt tên tùy ý là:

```text
<org>-<env>-<app>-<component>-<region-short>-<sequence>
```

| Thành phần | Ý nghĩa | Giá trị ví dụ |
| --- | --- | --- |
| `org` | Mã tổ chức hoặc đơn vị phụ trách | `acme` |
| `env` | Môi trường triển khai | `dev`, `stg`, `prod` |
| `app` | Sản phẩm hoặc dự án | `orders` |
| `component` | Vai trò tài nguyên | `vpc`, `vsw`, `api`, `db`, `files` |
| `region-short` | Mã ngắn do đội tự định nghĩa và ghi rõ ánh xạ | `apse1` ↔ `ap-southeast-1` |
| `sequence` | Phân biệt nhiều đối tượng cùng vai trò | `01`, `02` |

Ví dụ áp dụng thống nhất:

| Đối tượng | Tên gợi ý | Ghi chú |
| --- | --- | --- |
| VPC | `acme-prod-orders-vpc-apse1-01` | Phạm vi mạng của ứng dụng |
| vSwitch | `acme-prod-orders-vsw-apse1a-01` | Mã `apse1a` là tên nội bộ để chỉ zone đã chọn |
| Security Group | `acme-prod-orders-sg-apse1-01` | Chỉ là tên hiển thị, không thay `SecurityGroupId` |
| ECS phục vụ API | `acme-prod-orders-api-apse1-01` | Dùng `InstanceId` khi tự động hóa |
| OSS bucket | `acme-prod-orders-files-apse1-7f2c` | Hậu tố giúp giảm xác suất trùng; vẫn phải kiểm tra tính khả dụng toàn cục |
| RDS hiển thị | `acme-prod-orders-db-apse1-01` | Kiểm tra thuộc tính tên thực tế trước khi áp dụng |

Nếu doanh nghiệp triển khai nhiều zone, nên đưa mã zone vào tên tài nguyên gắn zone; nếu không, mã region là đủ. Đừng chọn quy ước dài đến mức tên bị cắt và mất phần phân biệt quan trọng.

### 4.1 Quy tắc bắt buộc của OSS bucket

Đối với **bucket OSS thông thường**, tên:

1. Phải **duy nhất trên toàn bộ OSS**, kể cả giữa các tài khoản và region.
2. Dài **3–63 ký tự**.
3. Chỉ gồm chữ thường `a-z`, chữ số `0-9` và dấu gạch nối `-`.
4. Phải bắt đầu và kết thúc bằng chữ thường hoặc chữ số.
5. Không thể đổi tên sau khi tạo.

| Tên | Kết quả | Lý do |
| --- | --- | --- |
| `acme-prod-orders-files-apse1-7f2c` | Hợp lệ về cú pháp | Còn cần kiểm tra tên đã được dùng hay chưa |
| `Acme-Orders` | Không hợp lệ | Có chữ hoa |
| `acme_orders` | Không hợp lệ | Có dấu gạch dưới `_` |
| `acme-orders-` | Không hợp lệ | Kết thúc bằng `-` |

**Đừng áp dụng các điều kiện 3–63 ký tự của bucket OSS cho tất cả dịch vụ.** Tên ECS, VPC, database, RAM role, object key và resource group có quy tắc riêng; một số tên có thể chấp nhận ký tự mà OSS bucket cấm. Quy ước chung nên ưu tiên chữ thường, số và dấu `-` để dễ tái sử dụng, nhưng từng resource vẫn phải được kiểm tra theo API đang tạo.

### 4.2 Tags và resource groups bổ sung cho tên

Không nên cố nhét toàn bộ thông tin vận hành vào một chuỗi tên. Với tài nguyên hỗ trợ tag, dùng bộ khóa nhất quán, ví dụ:

```yaml
environment: prod
project: orders
owner_team: platform
cost_center: commerce
managed_by: terraform
data_classification: internal
```

- Tên giúp đọc log và console nhanh; **tag** giúp lọc tài nguyên, phân nhóm, đối chiếu chủ sở hữu và phân bổ chi phí.
- **Resource group** hỗ trợ gom các tài nguyên được hỗ trợ để tổ chức quản trị; đây là cơ chế riêng với tag, tên và RAM policy.
- Tag key/value có phân biệt chữ hoa, chữ thường. Chọn một chuẩn như `environment=prod`, tránh tồn tại đồng thời `Env=PROD`, `env=production`, `environment=prod` mà không có chính sách chuyển đổi.
- Không đưa mật khẩu, AccessKey, token, dữ liệu cá nhân hay thông tin nhạy cảm vào tên và tag; một số bề mặt quản trị và báo cáo chi phí hiển thị tag dưới dạng văn bản thuần.
- Khả năng gắn tag, hạn mức và tag policy có thể khác nhau theo dịch vụ. Xác minh tài nguyên có hỗ trợ trước khi dựa vào tag cho tự động hóa hoặc kiểm soát tuân thủ.

## 5. Thực hành: truyền đúng ID bằng Terraform

Ví dụ dưới đây tạo VPC và vSwitch trong Singapore. Giá trị `vpc_id` của vSwitch lấy trực tiếp từ **ID mà Alibaba Cloud trả về sau khi tạo VPC**, chứ không điền bằng tên dễ đọc. Tài khoản chạy Terraform phải có quyền phù hợp và đã cấu hình cơ chế xác thực an toàn cho provider.

```hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

provider "alicloud" {
  region = "ap-southeast-1"
}

data "alicloud_zones" "available" {
  available_resource_creation = "VSwitch"
}

resource "alicloud_vpc" "orders" {
  vpc_name   = "acme-prod-orders-vpc-apse1-01"
  cidr_block = "10.40.0.0/16"

  tags = {
    environment = "prod"
    project     = "orders"
    managed_by  = "terraform"
  }
}

resource "alicloud_vswitch" "orders" {
  vswitch_name = "acme-prod-orders-vsw-apse1-01"
  cidr_block   = "10.40.1.0/24"
  vpc_id       = alicloud_vpc.orders.id
  zone_id      = data.alicloud_zones.available.zones[0].id
}

output "vpc_id" {
  value = alicloud_vpc.orders.id
}

output "vswitch_id" {
  value = alicloud_vswitch.orders.id
}
```

Trong môi trường đã cài Terraform và có quyền truy cập, người học có thể chạy `terraform init` rồi `terraform plan` để xem kế hoạch trước khi triển khai. Chỉ chạy `terraform apply` trong tài khoản lab được cho phép, vì thao tác này thực sự tạo hạ tầng. Zone được chọn từ danh sách hiện có; với production, nên chọn zone dựa trên kiến trúc và khả năng hỗ trợ của dịch vụ cần triển khai, thay vì mặc định dùng phần tử đầu tiên.

Điểm cần quan sát là ba giá trị độc lập:

- `vpc_name`: tên do ta chọn, phục vụ nhận biết.
- `alicloud_vpc.orders.id`: ID hệ thống cấp, dùng để tạo quan hệ phụ thuộc.
- `region` ở provider và `zone_id` ở vSwitch: vị trí tạo tài nguyên.

Nếu đưa tài nguyên được tạo bằng Terraform vào ứng dụng khác, nên truyền ID qua outputs và hệ thống cấu hình có quản lý, không sao chép cứng một ID từ môi trường dev sang prod. Terraform state có thể chứa dữ liệu nhạy cảm; phải bảo vệ quyền đọc/ghi state và không phát tán state hoặc thông tin xác thực qua log.

## 6. Ghi nhận tài nguyên để vận hành, giám sát và kiểm soát chi phí

Một bản ghi inventory tối thiểu có thể chứa:

```json
{
  "cloud": "alibaba",
  "accountAlias": "commerce-prod",
  "service": "ecs",
  "resourceType": "instance",
  "regionId": "ap-southeast-1",
  "zoneId": "<zone-id-thuc-te>",
  "resourceId": "<InstanceId-thuc-te>",
  "resourceName": "acme-prod-orders-api-apse1-01",
  "tags": {
    "environment": "prod",
    "project": "orders",
    "cost_center": "commerce"
  }
}
```

Đây là **mẫu dữ liệu đề xuất cho nội bộ**, không phải cấu trúc JSON mà mọi API Alibaba Cloud đều trả về. Nó hỗ trợ kết nối log triển khai, cảnh báo vận hành, chi phí và chủ sở hữu trong cùng một hệ thống tra cứu. Khi điều tra sự cố, nên lưu thêm mã lỗi và `RequestId` của API; không cần ghi mật khẩu hoặc secret vào log.

Có thể dùng **Resource Center** để xem resource ID, tên, loại, region, tags và thông tin cấu hình của những tài nguyên được hỗ trợ. Để quản trị đa tài khoản, không giả định tên tài nguyên là duy nhất: phải kèm ngữ cảnh account và region trong công cụ inventory, bảng CMDB hoặc dashboard.

## 7. Các lỗi phổ biến và cách xác minh

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| API báo không tìm thấy ECS/VPC | Chọn sai `RegionId`, sai account, sai resource ID hoặc tài nguyên đã bị thay thế | Xác minh account và region trong console/Resource Center, lấy ID đang tồn tại, kiểm tra thao tác API |
| Không truy cập được OSS từ laptop | Đang cấu hình internal endpoint | Sử dụng public endpoint phù hợp với region và xác minh chính sách truy cập |
| OSS báo `NoSuchBucket` hoặc lỗi chuyển hướng/kết nối | Nhầm bucket name, bucket thuộc region khác hoặc endpoint không đúng | Đối chiếu bucket name và region của bucket, chọn endpoint tương ứng |
| OSS lỗi chữ ký hoặc request không hợp lệ | Ghép bucket name vào trường SDK `endpoint`, sai region khi ký hoặc credential không phù hợp | Tách `endpoint` và `bucket`, kiểm tra region, kiểu chữ ký và cấu hình SDK |
| API `AccessDenied` / HTTP 403 | Principal không đủ quyền, policy hoặc network policy hạn chế | Kiểm tra RAM role/user, action, resource ARN, policy và mã lỗi cụ thể; không cấp quyền rộng chỉ để thử |
| Tạo OSS bucket bị từ chối | Tên sai cú pháp hoặc đã tồn tại toàn cục | Kiểm tra regex theo quy tắc bucket, thay bằng tên khả dụng và duy nhất |
| Dashboard gom lẫn dev với prod | Tên/tag thiếu môi trường hoặc dùng nhiều kiểu tag | Chuẩn hóa `environment`, ánh xạ account, region, ID và đối chiếu lại inventory |

**Trình tự chẩn đoán gợi ý:** xác định **ai gọi** (account/RAM principal) → **gọi dịch vụ nào** → **ở region nào** → **endpoint nào** → **ID, bucket và object key nào** → **quyền và tuyến mạng nào**. Kiểm tra `RequestId` và error code trong phản hồi chính thức trước khi kết luận nguyên nhân.

## 8. Bài tập áp dụng

**Tình huống:** một nhóm triển khai hệ thống `orders` ở `ap-southeast-1`, có ECS chạy API, VPC, vSwitch và OSS lưu chứng từ. Nhóm cần vận hành cả `dev` và `prod`, theo dõi chi phí theo dự án và hạn chế truy cập dữ liệu qua public network từ workload backend.

1. Đề xuất tên cho VPC, vSwitch, ECS và bucket OSS của `prod`. Chỉ rõ đâu là tên do người quản trị đặt, đâu là ID phải lấy từ phản hồi hệ thống. Xác minh tên bucket có tính duy nhất trước khi tạo.
2. Giả sử backend chạy trên ECS tại Singapore, hãy chọn OSS internal endpoint; nếu công cụ chạy từ máy cá nhân ngoài Alibaba Cloud thì chọn endpoint nào? Nêu lý do.
3. Trong sơ đồ Terraform, chỉ ra vì sao `vpc_id = alicloud_vpc.orders.id` an toàn hơn việc truyền `vpc_name` hoặc chép một chuỗi ID thủ công.
4. Tạo bộ tag tối thiểu gồm `environment`, `project`, `owner_team`, `cost_center`, `managed_by`; ghi rõ danh sách giá trị hợp lệ để mọi môi trường sử dụng nhất quán.
5. Bạn nhận log `ResourceNotFound` nhưng nhìn thấy ECS cùng tên trong console. Hãy liệt kê trình tự xác minh account, region, ID và thời điểm tạo/xóa trước khi thay đổi code.

**Tiêu chí hoàn thành:** người học giải thích được mỗi trường dùng làm gì, không xem endpoint là ID, không lấy tên hiển thị làm khóa duy nhất, chọn đúng network endpoint và đưa ra được quy ước tên + tag có thể áp dụng đồng bộ.

## Tài liệu tham khảo chính thức

- [ECS API Endpoints](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-endpoint) — tra public/VPC endpoint theo region.
- [OpenAPI Endpoints](https://www.alibabacloud.com/help/en/openapi/endpoints) — phân biệt central, regional, public và VPC endpoint.
- [OSS Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints) và [Access OSS via endpoints and bucket domains](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-via-bucket-domain-name) — cách chọn endpoint và bucket domain.
- [OSS Bucket naming conventions](https://www.alibabacloud.com/help/en/oss/user-guide/bucket-naming-conventions) — các giới hạn tên bucket.
- [RAM Policy elements](https://www.alibabacloud.com/help/en/ram/policy-elements) — cấu trúc ARN và ý nghĩa các thành phần.
- [Resource Center: View resource details](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/view-the-details-of-a-resource) — tra cứu resource ID, name, type, region và tag.
- [Best practices for tag design](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/best-practices-for-tag-design) — tiêu chuẩn hóa tag để tìm kiếm và phân bổ chi phí.
- [VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch) — mẫu Terraform sử dụng ID của VPC khi tạo vSwitch.
