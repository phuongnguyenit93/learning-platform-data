# Thiết kế đầu vào CIDR và kiểm tra quan hệ giữa các dải mạng

## 1. Vì sao phải thiết kế CIDR trước khi tạo network?

CIDR (Classless Inter-Domain Routing) mô tả một dải địa chỉ IP bằng địa chỉ mạng và độ dài prefix. Trong Terraform, CIDR thường được dùng để khai báo VPC/VNet, subnet, route, security rule, peering và nhiều tài nguyên mạng khác.

Thiết kế CIDR không chỉ là chọn một dải IP còn trống. Các dải mạng phải có quan hệ rõ ràng để những hệ thống cần liên lạc có thể định tuyến được:

- Subnet phải nằm trong dải mạng cha.
- Các subnet cùng cấp cần không chồng lấn.
- Các VPC/VNet kết nối qua peering, VPN hoặc transit gateway cần có dải tương thích.
- Dải pod và service của Kubernetes không được xung đột với mạng node hoặc mạng doanh nghiệp.
- Địa chỉ dành cho tương lai cần được dự phòng để mở rộng mà không phải đánh lại toàn bộ sơ đồ.
- Dải IPv4 và IPv6 cần được quản lý riêng theo quy tắc của từng giao thức.

Nếu chọn CIDR không phù hợp, hệ thống có thể gặp lỗi route, không kết nối được qua peering/VPN, không thể mở rộng subnet hoặc phải di chuyển workload sang dải địa chỉ mới. Di chuyển địa chỉ mạng thường ảnh hưởng nhiều resource và có thể gây gián đoạn dịch vụ.

Vì vậy, CIDR nên được xem là một phần của kiến trúc và hợp đồng đầu vào của module Terraform. Module cần kiểm tra định dạng, prefix, quan hệ cha-con và quy tắc phân bổ trước khi tạo tài nguyên.

## 2. Cấu trúc của một CIDR

Một CIDR có dạng:

~~~text
<network-address>/<prefix-length>
~~~

Ví dụ:

~~~text
10.40.0.0/16
10.40.10.0/24
2001:db8:1200::/48
2001:db8:1200:1::/64
~~~

Prefix length cho biết số bit dành cho phần network. Phần bit còn lại biểu diễn địa chỉ host trong dải.

Với IPv4 có 32 bit:

- `10.40.0.0/16`: 16 bit network, 16 bit host.
- `10.40.10.0/24`: 24 bit network, 8 bit host.
- `10.40.10.0/28`: 28 bit network, 4 bit host.

Với IPv6 có 128 bit:

- `2001:db8:1200::/48`: 48 bit prefix, 80 bit còn lại.
- `2001:db8:1200:1::/64`: 64 bit prefix, 64 bit interface identifier.

Prefix càng lớn thì dải càng nhỏ. Ví dụ `/24` có ít địa chỉ hơn `/16`; `/28` nhỏ hơn `/24`.

## 3. Tính số địa chỉ từ prefix

Với IPv4, tổng số địa chỉ trong một CIDR là:

$$
2^{32-p}
$$

Trong đó p là prefix length.

| CIDR | Tổng địa chỉ IPv4 | Ghi chú |
|---|---:|---|
| `10.40.0.0/16` | 65.536 | Dải lớn, có thể chia thành nhiều subnet |
| `10.40.0.0/20` | 4.096 | 16 subnet /24 tương đương |
| `10.40.0.0/24` | 256 | Thường dùng cho một subnet workload |
| `10.40.0.0/26` | 64 | Phù hợp subnet nhỏ nếu provider cho phép |
| `10.40.0.0/28` | 16 | Dải nhỏ, cần kiểm tra giới hạn dịch vụ |

Trong mạng IPv4 truyền thống, network address và broadcast address không được gán cho host thông thường. Một số cloud provider còn giữ lại thêm địa chỉ cho gateway, DNS hoặc mục đích nội bộ. Do đó, số địa chỉ dùng được thực tế phụ thuộc nền tảng.

Không lấy tổng số địa chỉ CIDR làm số workload có thể triển khai. Hãy kiểm tra quy tắc reserve address, giới hạn prefix và yêu cầu của dịch vụ trên cloud provider đang sử dụng.

IPv6 không có broadcast theo cách của IPv4. Cách tính và quy tắc cấp phát cũng khác; không áp dụng phép trừ network/broadcast của IPv4 cho IPv6.

## 4. Phân biệt CIDR cha và CIDR con

Một dải mạng lớn có thể được chia thành nhiều dải nhỏ hơn. Ví dụ:

~~~text
VPC:          10.40.0.0/16
Public AZ-a:  10.40.0.0/24
Public AZ-b:  10.40.1.0/24
Private AZ-a: 10.40.10.0/24
Private AZ-b: 10.40.11.0/24
Database:     10.40.20.0/24
~~~

Các subnet con cần nằm hoàn toàn trong dải VPC cha. Một subnet `10.41.0.0/24` không thuộc `10.40.0.0/16`, dù prefix length của nó nhỏ hơn.

Với CIDR cùng độ dài prefix, các subnet có network address khác nhau theo đúng ranh giới prefix sẽ là các block riêng. Với prefix khác nhau, cần kiểm tra quan hệ bao chứa: `10.40.0.0/16` bao phủ `10.40.10.0/24`, nhưng `10.40.10.0/24` không bao phủ `10.40.0.0/16`.

Không suy ra quan hệ cha-con chỉ bằng cách nhìn vài octet đầu. Hãy dùng phép tính CIDR hoặc công cụ IPAM/policy để xác minh.

## 5. Các dải IPv4 private và những dải cần lưu ý

Ba dải private IPv4 thường dùng theo RFC 1918:

| Dải | Prefix | Phạm vi |
|---|---|---|
| `10.0.0.0 - 10.255.255.255` | `10.0.0.0/8` | Private |
| `172.16.0.0 - 172.31.255.255` | `172.16.0.0/12` | Private |
| `192.168.0.0 - 192.168.255.255` | `192.168.0.0/16` | Private |

Một dải thường bị nhầm là `100.64.0.0/10`, dải shared address dùng cho carrier-grade NAT theo RFC 6598. Đây không phải một trong ba dải RFC 1918. Trước khi sử dụng, cần kiểm tra khả năng xung đột với ISP, VPN hoặc hệ thống kết nối bên ngoài.

Dùng dải private không tự bảo đảm không trùng. Nhiều tổ chức chọn `10.0.0.0/16` cho mọi VPC và sau đó gặp xung đột khi kết nối qua VPN hoặc transit network.

Hãy xem toàn bộ không gian địa chỉ của tổ chức, bao gồm data center, chi nhánh, cloud account, cluster, đối tác và mạng người dùng trước khi cấp dải mới.

## 6. IPv6 và quy tắc phân bổ riêng

IPv6 có không gian địa chỉ rất lớn nhưng vẫn cần thiết kế phân cấp và tránh xung đột.

Một số loại địa chỉ:

- Global unicast thường thuộc `2000::/3`.
- Unique local address thuộc `fc00::/7`.
- Link-local thuộc `fe80::/10`.
- Documentation prefix `2001:db8::/32` dành cho ví dụ tài liệu, không dùng làm địa chỉ production.

Một subnet IPv6 trong nhiều kiến trúc thường dùng prefix /64, đặc biệt khi cần SLAAC. Tuy nhiên, yêu cầu cụ thể phụ thuộc cloud provider, loại subnet và dịch vụ.

Không giả định mọi hàm CIDR, policy hoặc provider xử lý IPv4 và IPv6 giống nhau. Cần xác định module nhận một giao thức hay cả hai, validate riêng từng loại và tránh dùng hàm IPv4-only cho IPv6.

Ví dụ biến IPv6:

~~~hcl
variable "ipv6_subnet_cidr" {
  description = "CIDR IPv6 của subnet"
  type        = string

  validation {
    condition = can(cidrhost(var.ipv6_subnet_cidr, 0)) &&
      can(regex(":", var.ipv6_subnet_cidr)) &&
      try(tonumber(split("/", var.ipv6_subnet_cidr)[1]) == 64, false)
    error_message = "ipv6_subnet_cidr phải là một CIDR IPv6 hợp lệ với prefix /64."
  }
}
~~~

Ví dụ trên kiểm tra CIDR có thể được xử lý, có dấu hiệu định dạng IPv6 và dùng prefix /64 theo yêu cầu của module minh họa. Nếu provider hoặc kiến trúc yêu cầu prefix khác, hãy thay điều kiện /64 bằng giới hạn đã được xác nhận. Kiểm tra này không thay thế việc xác minh allocation với IPAM.

## 7. Lập kế hoạch địa chỉ theo tầng

Một sơ đồ địa chỉ dễ vận hành thường phân bổ từ lớn đến nhỏ:

1. Enterprise aggregate hoặc dải IP do IPAM quản lý.
2. Region, cloud account hoặc business unit.
3. Environment như dev, staging và production.
4. VPC/VNet hoặc network domain.
5. Subnet theo tier và availability zone.
6. Dải dành riêng cho pod, service, VPN hoặc endpoint.

Ví dụ minh họa:

~~~text
Enterprise allocation: 10.64.0.0/10
├── Production region-a: 10.64.0.0/16
│   ├── Network VPC: 10.64.0.0/20
│   ├── Application VPC: 10.64.16.0/20
│   └── Data VPC: 10.64.32.0/20
├── Staging region-a: 10.65.0.0/16
└── Development region-a: 10.66.0.0/16
~~~

Đây là ví dụ về cách chia block, không phải quy tắc bắt buộc cho mọi tổ chức. Kích thước từng vùng phải dựa trên số subnet, số workload, số zone, tăng trưởng và giới hạn provider.

Phân cấp giúp nhóm biết dải nào thuộc môi trường nào, dễ tổng hợp route và giảm nguy cơ cấp trùng.

## 8. Dành chỗ cho tăng trưởng

Không phân bổ toàn bộ dải cha ngay từ đầu. Hãy để các block chưa dùng cho:

- Thêm availability zone.
- Tách workload mới.
- Mở rộng cluster.
- Thêm subnet database hoặc cache.
- Kết nối thêm VPC/VNet.
- Thêm VPN, transit gateway hoặc private endpoint.
- Mở rộng sang region khác.

Ví dụ, một VPC `10.64.0.0/16` có thể dùng một phần các subnet /24 ban đầu và giữ các netnum khác cho tương lai. Ghi lại block đã cấp và block dự trữ trong IPAM hoặc source of truth.

Không tái sử dụng một dải đang được giữ chỗ cho hệ thống khác nếu chưa xác nhận trạng thái ownership và route. Một dải “chưa thấy resource trong Terraform” không đồng nghĩa với dải đó chưa được hệ thống khác sử dụng.

## 9. CIDR phải tương thích với mạng kết nối

Khi thiết kế một VPC/VNet, hãy xét các mạng mà nó có thể kết nối trong tương lai:

- On-premises qua VPN hoặc Direct Connect/ExpressRoute.
- VPC/VNet khác qua peering.
- Transit gateway hoặc hub network.
- Kubernetes pod và service network.
- Shared services và management network.
- Partner network hoặc SaaS private connectivity.
- Mạng container và môi trường developer.

Hai mạng có CIDR overlap thường không thể định tuyến trực tiếp với nhau theo cách thông thường. NAT hoặc một lớp chuyển đổi địa chỉ có thể giải quyết một số tình huống, nhưng làm tăng độ phức tạp và không nên là phương án mặc định.

Kiểm tra overlap trước khi tạo peering, VPN hoặc route propagation. Việc Terraform tạo được resource không có nghĩa đường mạng sẽ hoạt động.

## 10. Những quan hệ cần kiểm tra giữa các dải

Khi nhận đầu vào CIDR, cần phân loại quan hệ:

| Quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Containment | Dải con nằm trong dải cha | `10.64.1.0/24` thuộc `10.64.0.0/16` |
| Disjoint | Hai dải không có địa chỉ chung | `10.64.1.0/24` và `10.64.2.0/24` |
| Overlap | Hai dải có một phần địa chỉ chung | `10.64.0.0/20` và `10.64.8.0/21` |
| Equal | Hai CIDR biểu diễn cùng một block | `10.64.0.0/24` và cùng block ở cách biểu diễn tương đương |
| Adjacent | Hai dải liền kề nhưng không overlap | `10.64.0.0/24` và `10.64.1.0/24` |

Một dải con hợp lệ phải thỏa mãn containment và không overlap với sibling subnet khác. Hai dải adjacent có thể gộp thành một aggregate lớn hơn nếu ranh giới và prefix phù hợp, nhưng không nên gộp chỉ dựa trên việc chúng nằm cạnh nhau.

## 11. Vì sao overlap nguy hiểm?

CIDR overlap có thể gây:

- Route ambiguity: router không thể chọn đường đi mong muốn cho mọi địa chỉ.
- Peering failure: cloud provider từ chối kết nối giữa các mạng có dải trùng.
- VPN conflict: địa chỉ remote trùng với local network.
- Kubernetes routing issue: pod/service CIDR xung đột với VPC hoặc mạng doanh nghiệp.
- DNS confusion: cùng địa chỉ được hiểu là hai endpoint khác nhau theo vị trí truy cập.
- NAT complexity: phải dịch địa chỉ để kết nối hai vùng trùng nhau.
- Security boundary confusion: policy dựa trên CIDR có thể áp dụng sai phạm vi.

Overlap có thể không gây lỗi ngay khi tạo một VPC cô lập. Vấn đề xuất hiện khi cần kết nối mạng đó với hệ thống khác. Vì vậy, kiểm tra phải bao gồm cả các dải đã cấp trong IPAM, không chỉ các resource nằm trong một state Terraform.

## 12. Terraform CIDR functions

Terraform có các hàm quan trọng để xử lý CIDR:

| Hàm | Mục đích |
|---|---|
| `cidrhost(prefix, hostnum)` | Tính địa chỉ host tại chỉ số trong dải |
| `cidrnetmask(prefix)` | Trả subnet mask IPv4 dạng dotted decimal |
| `cidrsubnet(prefix, newbits, netnum)` | Tạo một subnet con có kích thước cố định từ dải cha |
| `cidrsubnets(prefix, newbits...)` | Cấp tuần tự nhiều subnet con với kích thước có thể khác nhau |

Các hàm này giúp module tính địa chỉ nhất quán và giảm việc nhập thủ công từng subnet. Chúng không thay thế IPAM hoặc kiểm tra toàn cục với mạng ngoài Terraform.

Ví dụ tính subnet:

~~~hcl
locals {
  vpc_cidr = "10.64.0.0/16"

  public_a  = cidrsubnet(local.vpc_cidr, 8, 0)
  public_b  = cidrsubnet(local.vpc_cidr, 8, 1)
  private_a = cidrsubnet(local.vpc_cidr, 8, 10)
  private_b = cidrsubnet(local.vpc_cidr, 8, 11)
}
~~~

Với parent /16, thêm 8 bit subnet tạo ra /24. Netnum 0 và 1 tạo hai block đầu; netnum 10 và 11 tạo các block khác. Các block có cùng prefix và netnum khác nhau không overlap.

## 13. Hiểu cidrsubnet

Cú pháp:

~~~hcl
cidrsubnet(prefix, newbits, netnum)
~~~

- `prefix`: CIDR cha.
- `newbits`: số bit thêm vào prefix để tạo subnet nhỏ hơn.
- `netnum`: chỉ số subnet trong không gian được tạo bởi các bit mới.

Ví dụ:

~~~hcl
cidrsubnet("10.64.0.0/16", 8, 0)  # 10.64.0.0/24
cidrsubnet("10.64.0.0/16", 8, 1)  # 10.64.1.0/24
cidrsubnet("10.64.0.0/16", 8, 10) # 10.64.10.0/24
~~~

Khi parent là /16 và newbits là 8, có (2^8 = 256) subnet /24. Netnum hợp lệ nằm từ 0 đến 255.

Nếu netnum vượt phạm vi hoặc newbits tạo prefix không hợp lệ, Terraform sẽ báo lỗi khi đánh giá expression. Nên validate input trước để người dùng nhận thông báo dễ hiểu hơn.

## 14. Hiểu cidrsubnets

`cidrsubnets` cấp nhiều block liên tiếp theo kích thước được yêu cầu:

~~~hcl
locals {
  allocations = cidrsubnets(
    "10.64.0.0/16",
    4,
    4,
    8
  )
}
~~~

Kết quả là hai block /20 và một block /24 được cấp tuần tự từ dải cha, căn chỉnh theo ranh giới CIDR. Hàm phù hợp khi muốn phân bổ nhiều block kích thước khác nhau mà không tự tính netnum.

Tuy nhiên, thứ tự tham số có ý nghĩa. Thêm hoặc thay đổi một kích thước ở giữa danh sách có thể làm thay đổi vị trí các block được cấp sau đó. Nếu các subnet đã tồn tại và được Terraform quản lý, thay đổi allocation có thể gây diff hoặc replacement.

Đối với hạ tầng lâu dài, hãy coi danh sách allocation là hợp đồng ổn định. Không chèn thêm phần tử ở đầu danh sách mà chưa đánh giá tác động. Khi cần địa chỉ ổn định theo tên, dùng `cidrsubnet` với netnum được quản lý rõ ràng.

## 15. Validate một CIDR IPv4 đầu vào

Một variable CIDR cần kiểm tra ít nhất:

- Chuỗi có thể phân tích thành CIDR IPv4.
- Prefix nằm trong phạm vi module cho phép.
- Dải có đủ địa chỉ cho các subnet dự kiến.
- CIDR thuộc vùng địa chỉ được tổ chức cấp.
- Không xung đột với các dải đã tồn tại.

Ví dụ:

~~~hcl
variable "vpc_cidr" {
  description = "CIDR IPv4 của VPC"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr phải là một CIDR IPv4 hợp lệ."
  }

  validation {
    condition = try(
      tonumber(split("/", var.vpc_cidr)[1]) >= 16 &&
      tonumber(split("/", var.vpc_cidr)[1]) <= 20,
      false
    )
    error_message = "VPC CIDR trong module này phải có prefix từ /16 đến /20."
  }
}
~~~

Dải /16 đến /20 chỉ là giới hạn ví dụ cho module này. Không sao chép giới hạn đó sang mọi cloud provider hoặc mọi workload. Hãy chọn prefix theo nhu cầu địa chỉ, quy tắc provider và IPAM.

`can(cidrnetmask(...))` kiểm tra CIDR IPv4 có thể được xử lý bởi hàm netmask. Biểu thức prefix dùng `try` để chuyển lỗi parse thành false thay vì làm thông báo validation bị thay bằng lỗi expression.

## 16. Validate subnet netnum

Nếu module tạo các subnet /24 từ VPC CIDR, có thể nhận map tên subnet sang netnum:

~~~hcl
variable "subnet_netnums" {
  description = "Netnum /24 cho từng subnet"
  type        = map(number)

  validation {
    condition = length(var.subnet_netnums) > 0 &&
      length(distinct(values(var.subnet_netnums))) == length(var.subnet_netnums)

    error_message = "Mỗi subnet phải có một netnum riêng, không được trùng."
  }

  validation {
    condition = alltrue([
      for n in values(var.subnet_netnums) :
      n >= 0 && floor(n) == n && n < 256
    ])

    error_message = "Netnum phải là số nguyên từ 0 đến 255 khi chia VPC thành subnet /24."
  }
}
~~~

Ví dụ input:

~~~hcl
subnet_netnums = {
  public_a  = 0
  public_b  = 1
  private_a = 10
  private_b = 11
  database  = 20
}
~~~

Tạo CIDR bằng:

~~~hcl
locals {
  subnet_cidrs = {
    for name, netnum in var.subnet_netnums :
    name => cidrsubnet(var.vpc_cidr, 8, netnum)
  }
}
~~~

Với cùng parent và cùng newbits, netnum khác nhau tạo các subnet không overlap. Validation đảm bảo không dùng cùng netnum hai lần và không vượt phạm vi 256 block /24.

Nếu prefix VPC hoặc số bit chia subnet thay đổi, phải cập nhật giới hạn netnum tương ứng. Không giữ cố định 256 khi thiết kế mới dùng số newbits khác.

## 17. Tạo subnet từ một allocation map

Có thể mô hình hóa subnet theo tier và availability zone:

~~~hcl
variable "subnets" {
  description = "Subnet allocation theo tên"
  type = map(object({
    netnum = number
    tier   = string
    az     = string
  }))
}

locals {
  subnet_cidrs = {
    for name, subnet in var.subnets :
    name => cidrsubnet(var.vpc_cidr, 8, subnet.netnum)
  }

  subnet_metadata = {
    for name, subnet in var.subnets :
    name => {
      cidr = local.subnet_cidrs[name]
      tier = subnet.tier
      az   = subnet.az
    }
  }
}
~~~

Input ví dụ:

~~~hcl
subnets = {
  public_a = {
    netnum = 0
    tier   = "public"
    az     = "region-a"
  }
  private_a = {
    netnum = 10
    tier   = "private"
    az     = "region-a"
  }
  database_a = {
    netnum = 20
    tier   = "database"
    az     = "region-a"
  }
}
~~~

Cách tổ chức này tách allocation khỏi resource implementation. Module có thể dùng `for_each` trên map để tạo subnet, route table hoặc association theo metadata.

Khi dùng map, key nên ổn định và mang ý nghĩa vận hành. Không dùng index list thay đổi theo thứ tự nếu resource address cần giữ ổn định qua nhiều lần chỉnh sửa.

## 18. Kiểm tra trùng netnum và trùng CIDR

Nếu mọi subnet được tạo từ cùng một parent, cùng một `newbits` và netnum khác nhau, các block sẽ không overlap. Đây là cách đơn giản để bảo đảm không trùng trong phạm vi allocation do module quản lý.

Nếu nhận trực tiếp danh sách CIDR tự do, việc chỉ kiểm tra `distinct(var.subnet_cidrs)` là chưa đủ. Hai CIDR khác nhau vẫn có thể overlap, ví dụ:

~~~text
10.64.0.0/20
10.64.8.0/21
~~~

Hai chuỗi không giống nhau nhưng dải thứ hai nằm bên trong dải thứ nhất.

Không dùng so sánh chuỗi để kiểm tra overlap. Địa chỉ IP là giá trị số theo bit và prefix; so sánh văn bản có thể cho kết quả sai, đặc biệt với IPv6 hoặc biểu diễn rút gọn.

Với allocation tùy ý, dùng IPAM hoặc policy engine có khả năng tính CIDR overlap. Ví dụ, OPA có thể dùng built-in CIDR overlap để kiểm tra cặp dải sau khi lấy dữ liệu từ plan hoặc input đã chuẩn hóa.

## 19. Ví dụ policy kiểm tra overlap bằng OPA

Một rule Rego minh họa kiểm tra các subnet trong một danh sách:

~~~rego
package terraform.network

deny[msg] {
  some i
  some j
  i < j

  cidr_a := input.subnet_cidrs[i]
  cidr_b := input.subnet_cidrs[j]

  net.cidr_overlap(cidr_a, cidr_b)

  msg := sprintf("Subnet CIDR %s overlaps %s", [cidr_a, cidr_b])
}
~~~

Policy này kiểm tra mọi cặp CIDR trong input và phát hiện các cặp overlap. Cần kiểm tra cú pháp Rego và built-in theo phiên bản OPA đang dùng, đồng thời xác định schema input chính xác.

Có thể chạy policy trên dữ liệu đầu vào đã chuẩn hóa hoặc JSON plan được xuất từ Terraform. JSON plan có thể chứa thông tin nhạy cảm, vì vậy cần giữ file trong môi trường CI có phân quyền và xóa sau khi hoàn tất.

OPA policy không tự biết toàn bộ mạng on-premises hoặc các account khác. Muốn kiểm tra overlap toàn doanh nghiệp, cần đưa allocation từ IPAM/source of truth vào policy hoặc dùng API IPAM làm cổng cấp phát.

## 20. Kiểm tra subnet nằm trong VPC cha

Nếu module tự sinh subnet bằng `cidrsubnet`, containment được bảo đảm bởi cách tính từ prefix cha. Đây là cách tốt để giảm lỗi nhập nhầm CIDR con.

Nếu module nhận CIDR con trực tiếp từ caller, cần xác minh:

- CIDR con hợp lệ.
- CIDR con cùng giao thức với parent theo yêu cầu.
- Prefix con dài hơn hoặc bằng prefix cha theo quy tắc.
- Toàn bộ range nằm trong parent.
- CIDR con không overlap với sibling.
- CIDR con đáp ứng giới hạn provider.

Không chỉ kiểm tra địa chỉ đầu của subnet có nằm trong VPC. Một subnet có địa chỉ đầu nằm trong VPC nhưng phần cuối vượt ra ngoài VPC vẫn không hợp lệ.

Dùng IPAM hoặc policy CIDR-aware để kiểm tra containment và overlap của CIDR tùy ý. Nếu muốn HCL tự sinh subnet, dùng `cidrsubnet` hoặc `cidrsubnets` và validate các tham số allocation.

## 21. Dùng IPAM làm nguồn sự thật

Khi tổ chức có nhiều VPC/VNet, data center và kết nối đối tác, một module đơn lẻ không đủ thông tin để bảo đảm toàn cục không overlap.

IP Address Management (IPAM) lưu nguồn sự thật về:

- Dải aggregate được cấp.
- Dải đã phân bổ cho account, project hoặc environment.
- Dải đã dùng và dải được giữ chỗ.
- Owner của mỗi block.
- Thời điểm cấp phát và thu hồi.
- Quan hệ với region, VPC/VNet và network domain.
- Trạng thái kết nối với on-premises, VPN và transit.

Terraform có thể nhận CIDR đã được cấp từ IPAM thông qua input, data source hoặc quy trình pipeline. Khi có nhiều team cùng tạo mạng, nên có một allocation workflow để tránh hai pipeline cùng chọn một block.

Không coi Terraform state của một workspace là danh sách IPAM toàn tổ chức. Một state chỉ thể hiện phần tài nguyên mà root module quản lý.

## 22. Quan hệ CIDR với VPC peering và transit

Trước khi tạo VPC peering hoặc kết nối qua transit gateway, cần kiểm tra CIDR của các mạng liên quan.

Ví dụ:

~~~text
VPC-A: 10.64.0.0/16
VPC-B: 10.65.0.0/16
On-prem: 10.80.0.0/16
~~~

Các dải trên tách biệt, có thể định tuyến nếu route table, attachment, security policy và quyền cần thiết được cấu hình đúng.

Ví dụ có xung đột:

~~~text
VPC-A: 10.64.0.0/16
VPC-B: 10.64.16.0/20
~~~

VPC-B nằm trong VPC-A. Kết nối trực tiếp giữa hai mạng này sẽ gặp vấn đề định tuyến do overlap.

Peering và transit có quy tắc khác nhau theo cloud provider. Một số nền tảng từ chối overlap ngay khi tạo kết nối; một số mô hình có thể dùng NAT hoặc route isolation để xử lý tình huống đặc biệt. Hãy kiểm tra tài liệu provider và thiết kế mạng tổng thể.

## 23. Quan hệ với Kubernetes và container networks

CIDR không chỉ dùng cho VPC/VNet. Một cluster có thể sử dụng nhiều không gian địa chỉ:

- Node subnet: địa chỉ của VM hoặc node.
- Pod CIDR: địa chỉ cấp cho pod.
- Service CIDR: địa chỉ ảo của service.
- CNI overlay network: dải địa chỉ nội bộ của plugin mạng.
- Container bridge network: dải dùng trên host hoặc runtime.

Các dải này cần được kiểm tra với VPC, on-premises và VPN. Nếu Pod CIDR overlap với mạng có thể truy cập từ cluster, traffic có thể bị định tuyến sai hoặc không thể tới endpoint mong muốn.

Không giả định tất cả Kubernetes distribution dùng cùng cách cấp phát. Một số CNI cấp IP pod trực tiếp từ subnet VPC; một số dùng overlay; Service CIDR có thể được cấu hình riêng. Hãy xác định CNI và mô hình route trước khi chọn dải.

## 24. Subnet theo tier và availability zone

Một sơ đồ phổ biến chia subnet theo vai trò:

| Tier | Mục đích | Ví dụ tên |
|---|---|---|
| Public | Load balancer hoặc ingress cần public route | `public-a` |
| Private application | Máy chủ ứng dụng không nhận public inbound | `app-a` |
| Data | Database hoặc cache | `data-a` |
| Management | Bastion, endpoint quản trị hoặc công cụ vận hành | `mgmt-a` |
| Endpoint | Private service endpoint theo yêu cầu provider | `endpoint-a` |

Tên tier không quyết định subnet có public hay private. Route table, gateway, security group/network ACL và provider-specific settings mới quyết định khả năng truy cập.

Mỗi AZ thường cần subnet riêng nếu workload yêu cầu phân tán. Khi thiết kế, phải tính tổng số subnet và số địa chỉ mỗi subnet theo từng AZ.

## 25. Ước lượng capacity trước khi chọn prefix

Để chọn subnet size, hãy ước lượng:

- Số instance hoặc node tối đa.
- Số IP được cấp cho pod/ENI.
- Số địa chỉ reserve của provider.
- Tăng trưởng trong thời hạn thiết kế.
- Số endpoint và dịch vụ dùng IP riêng.
- Nhu cầu blue/green hoặc rolling deployment.
- Địa chỉ dành cho failover hoặc autoscaling.

Ví dụ một subnet /24 có 256 địa chỉ tổng. Nếu provider giữ lại 5 địa chỉ, số địa chỉ còn lại cho các resource khác sẽ thấp hơn 256. Nếu cluster có thể tăng tới 180 node và mỗi node tiêu thụ nhiều IP phụ, /24 có thể không đủ.

Không chọn /28 chỉ vì hiện tại có ít máy. Hãy xem peak capacity và kế hoạch mở rộng, đồng thời không cấp subnet quá lớn nếu làm cạn aggregate nhanh chóng.

## 26. Terraform module interface cho CIDR

Một module network nên làm rõ caller phải truyền gì và module sẽ tự tính gì.

Một interface có thể gồm:

~~~hcl
variable "vpc_cidr" {
  description = "CIDR IPv4 của mạng cha"
  type        = string
}

variable "subnet_netnums" {
  description = "Netnum /24 cho từng subnet"
  type        = map(number)
}

variable "availability_zones" {
  description = "Danh sách AZ được dùng"
  type        = list(string)
}
~~~

Các quy tắc nên được công bố trong description và validation:

- Parent CIDR là IPv4 hay IPv6.
- Prefix được phép.
- Kích thước subnet con.
- Phạm vi netnum.
- Netnum phải duy nhất.
- Key map có ý nghĩa ổn định.
- Số subnet tối thiểu/tối đa.
- Quan hệ subnet với AZ và tier.
- Dải nào được dành riêng.

Không để caller truyền đồng thời một CIDR con và netnum tạo ra CIDR khác cho cùng subnet. Hai nguồn sự thật cho cùng một giá trị dễ gây drift cấu hình và lỗi review.

## 27. Validate danh sách Availability Zone

CIDR allocation thường gắn với AZ. Danh sách AZ không nên rỗng hoặc chứa phần tử trùng:

~~~hcl
variable "availability_zones" {
  description = "Các AZ được dùng để tạo subnet"
  type        = list(string)

  validation {
    condition = length(var.availability_zones) > 0 &&
      length(distinct(var.availability_zones)) == length(var.availability_zones)

    error_message = "availability_zones phải có ít nhất một AZ và không được trùng."
  }
}
~~~

Tên AZ hợp lệ vẫn phụ thuộc account, region và provider. Validation trên chỉ kiểm tra danh sách không rỗng và không lặp; nó không chứng minh AZ tồn tại hoặc còn capacity.

Nếu cần xác minh AZ thực tế, dùng data source/provider hoặc policy phù hợp trong plan context.

## 28. CIDR allocation có tính ổn định qua các lần apply

Địa chỉ subnet là một phần của identity vận hành. Nếu thay đổi netnum hoặc thứ tự allocation, subnet có thể bị thay thế hoặc các route/resource phụ thuộc có thể thay đổi.

Một số nguyên tắc:

- Gán netnum cố định cho subnet đã tồn tại.
- Ghi allocation trong source of truth.
- Không tái sử dụng netnum của subnet đã xóa trước khi xác minh network cleanup.
- Không đổi parent CIDR tùy tiện.
- Không chèn phần tử đầu danh sách `cidrsubnets` mà chưa đánh giá dịch chuyển các block sau.
- Dùng map key ổn định để quản lý resource address.
- Review plan để phát hiện replacement trước khi apply.

Thay đổi CIDR của VPC hoặc subnet thường không giống đổi một tag. Nhiều provider không cho phép sửa CIDR theo cách đơn giản; có thể phải tạo subnet hoặc VPC mới và di chuyển workload.

## 29. Kiểm tra quan hệ CIDR ngoài Terraform

Một module có thể xác minh input cục bộ nhưng không biết toàn bộ dải đã được cấp trong tổ chức. Do đó, cần phối hợp:

- IPAM để cấp phát và lưu ownership.
- Policy-as-code để kiểm tra overlap, containment và allowlist.
- Pipeline để chặn plan không phù hợp.
- Network inventory để đối chiếu hệ thống đang chạy.
- Review kiến trúc trước khi tạo kết nối giữa các network domain.

Một policy có thể kiểm tra các dải trong plan với danh sách allocation đã được phê duyệt. Nếu policy phát hiện overlap, pipeline nên fail trước apply và đưa ra cả hai CIDR cùng owner để xử lý.

Không tự động “sửa” CIDR sang dải khác trong pipeline. Thay đổi địa chỉ có thể làm thay đổi resource identity, route và kết nối; cần quyết định của network owner.

## 30. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chọn dải private trùng với on-premises | VPN/peering không định tuyến đúng | Kiểm tra IPAM toàn tổ chức trước khi cấp |
| Chỉ kiểm tra subnet khác chuỗi | Bỏ sót CIDR overlap | Dùng phép tính CIDR hoặc policy CIDR-aware |
| Chỉ kiểm tra địa chỉ đầu | Subnet có thể vượt khỏi parent | Kiểm tra toàn bộ range/containment |
| Dùng sai prefix length | Thiếu địa chỉ hoặc lãng phí không gian | Ước lượng capacity và provider reserve |
| Dùng IPv4 netmask cho IPv6 | Validation sai giao thức | Tách logic IPv4/IPv6 |
| Tạo subnet bằng netnum trùng | Hai logical subnet trỏ cùng block | Validate netnum duy nhất |
| Thay thứ tự cidrsubnets | Allocation phía sau có thể dịch chuyển | Giữ danh sách allocation ổn định |
| Tái sử dụng block vừa xóa | Route hoặc resource cũ có thể còn tồn tại | Xác minh cleanup và IPAM release |
| Bỏ qua Pod/Service CIDR | Cluster không kết nối được mạng khác | Tính cả CNI và service network |
| Cho rằng tạo resource thành công là network hoạt động | Route hoặc firewall vẫn có thể sai | Kiểm tra end-to-end và policy |
| Dùng dải documentation trong production | Địa chỉ không phù hợp định tuyến công cộng | Dùng dải được IPAM cấp |
| Chọn subnet quá nhỏ | Hết IP khi autoscale | Tính peak capacity và reserve |

## 31. Quy trình thiết kế và review CIDR

Một quy trình thực tế:

**Bước 1 — Thu thập mạng hiện có**

- Lấy allocation từ IPAM.
- Liệt kê VPC/VNet, on-premises, VPN, peering và transit.
- Thu thập pod/service/container CIDR.
- Xác định mạng đối tác và shared services.

**Bước 2 — Xác định nhu cầu**

- Số region, account và environment.
- Số VPC/VNet.
- Số AZ và subnet tier.
- Peak workload IP requirement.
- Kế hoạch mở rộng.

**Bước 3 — Chọn parent block**

- Chọn dải được IPAM cấp.
- Kiểm tra private/global scope phù hợp.
- Kiểm tra không overlap với mạng kết nối.
- Dự phòng block cho tương lai.

**Bước 4 — Thiết kế subnet allocation**

- Chọn prefix từng tier.
- Gán netnum ổn định hoặc dùng allocation tuần tự có kiểm soát.
- Ghi lại owner, AZ và purpose.
- Xác định dải dành riêng.

**Bước 5 — Thêm validation và policy**

- Kiểm tra CIDR syntax và prefix.
- Kiểm tra netnum hoặc subnet key duy nhất.
- Kiểm tra containment và overlap.
- Kiểm tra provider-specific limits.
- Kiểm tra IPAM allocation còn hiệu lực.

**Bước 6 — Review plan**

- Kiểm tra create/update/replace/delete.
- Xác minh subnet CIDR không dịch chuyển ngoài ý muốn.
- Kiểm tra route, peering và security rule.
- Chỉ apply sau khi network owner chấp thuận.

## 32. Checklist review đầu vào CIDR

**Định dạng và prefix**

- CIDR có đúng IPv4/IPv6 theo module không?
- Prefix nằm trong giới hạn provider không?
- Subnet có đủ địa chỉ cho peak workload không?
- Có dùng documentation/test range trong production không?

**Quan hệ mạng**

- Subnet con có nằm hoàn toàn trong parent không?
- Sibling subnet có disjoint không?
- CIDR có overlap với on-premises, VPN hoặc peering không?
- Pod/service/container CIDR đã được tính chưa?
- Dải reserved có owner và lý do rõ ràng không?

**Terraform interface**

- Variable type và validation đã rõ chưa?
- Netnum có duy nhất và nằm trong phạm vi không?
- Allocation map có key ổn định không?
- cidrsubnets có bị thay đổi thứ tự ngoài ý muốn không?
- Module có tránh hai nguồn input mâu thuẫn cho cùng subnet không?

**Vận hành**

- Allocation có được đăng ký trong IPAM không?
- Có policy check trước apply không?
- Plan có thể hiện subnet replacement hoặc route changes không?
- Có người chịu trách nhiệm phê duyệt network design không?
- Có kế hoạch mở rộng và thu hồi dải không?

## 33. Ghi nhớ

CIDR mô tả một block địa chỉ bằng network prefix và phần host còn lại. Thiết kế tốt bắt đầu từ dải aggregate được cấp, chia theo region/account/environment rồi mới chia thành VPC/VNet và subnet. Mọi subnet con phải nằm trong parent, các block sibling phải không overlap, và toàn bộ dải phải tương thích với on-premises, VPN, peering, transit, Kubernetes và các network domain có thể kết nối.

Terraform cung cấp `cidrhost`, `cidrnetmask`, `cidrsubnet` và `cidrsubnets` để phân tích hoặc tạo subnet. Dùng parent CIDR cùng netnum cố định giúp allocation có tính lặp lại; validate netnum duy nhất để tránh hai subnet dùng cùng block. Với CIDR tùy ý, không kiểm tra overlap bằng so sánh chuỗi; hãy dùng IPAM hoặc policy engine có phép tính CIDR-aware.

CIDR là đầu vào kiến trúc và ảnh hưởng lâu dài đến route, peering, VPN, cluster và resource identity. Hãy kiểm tra capacity, provider-specific reserved addresses, prefix constraints và toàn bộ network inventory trước khi apply. Khi allocation đã được sử dụng, thay đổi CIDR cần được review như một migration hạ tầng có kiểm soát.
