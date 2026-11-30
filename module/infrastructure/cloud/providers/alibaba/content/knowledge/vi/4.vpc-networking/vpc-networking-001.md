# VPC, vSwitch và phân bố subnet theo Availability Zone trên Alibaba Cloud

## 1. Bài toán và mục tiêu

Một ứng dụng ban đầu có thể chỉ cần một máy chủ ECS kết nối cơ sở dữ liệu. Khi đưa ứng dụng lên Production, hệ thống phải tách mạng cho ứng dụng và dữ liệu, mở rộng số máy chủ, xử lý lỗi của một Availability Zone (AZ), đồng thời kết nối có kiểm soát đến Internet và các dịch vụ dùng chung. Nếu thiết kế CIDR, vSwitch và vùng triển khai thiếu nhất quán từ đầu, việc bổ sung ECS, RDS hoặc cụm container sau này có thể vướng cạn địa chỉ, xung đột mạng hoặc phụ thuộc vào một AZ.

Trong chương **Nền tảng mạng VPC** của module **CLOUD_PROVIDERS_ALIBABA**, bài này tập trung vào ba thành phần nền tảng:

- **Virtual Private Cloud (VPC):** mạng riêng ảo ở cấp Region, giúp tổ chức các tài nguyên cloud trong phạm vi địa chỉ và cấu hình định tuyến do người dùng quản lý.
- **vSwitch:** đơn vị chia mạng con IPv4/IPv6 (tùy năng lực dịch vụ và cấu hình), thuộc một VPC và gắn với **một Availability Zone** cụ thể.
- **Availability Zone (AZ):** vùng sẵn sàng trong một Region; việc phân tán workload qua các AZ giúp thiết kế khả năng chịu lỗi, nhưng không tự động bảo đảm tính sẵn sàng cao.

Sau bài học, người học có thể giải thích đúng phạm vi Region–AZ–VPC–vSwitch, lập kế hoạch CIDR không chồng lấn, bố trí subnet theo tầng ứng dụng và AZ, phân biệt định tuyến với phân quyền truy cập, xây dựng sơ đồ mạng mẫu cho ECS/ACK/RDS, và kiểm tra khả năng mở rộng cùng các điểm lỗi đơn lẻ.

## 2. Mối quan hệ Region, AZ, VPC và vSwitch

### 2.1. Mô hình phân cấp

```text
Alibaba Cloud
  |
  +-- Region: region-x
        |
        +-- VPC: orders-prod-vpc  (10.42.0.0/16)
              |
              +-- AZ A
              |     +-- vSwitch app-a  (10.42.0.0/24)
              |     +-- vSwitch data-a (10.42.10.0/24)
              |
              +-- AZ B
                    +-- vSwitch app-b  (10.42.1.0/24)
                    +-- vSwitch data-b (10.42.11.0/24)
```

Sơ đồ là **quan hệ quản lý**, chưa thể hiện tất cả tuyến mạng hoặc chính sách bảo mật. Một VPC có thể có nhiều vSwitch ở nhiều AZ trong cùng Region; mỗi vSwitch gắn với một AZ. VPC không tự kéo dài qua nhiều Region. Khi ứng dụng cần hoạt động ở nhiều Region, phải thiết kế các VPC và giải pháp liên kết, định tuyến, dữ liệu và chuyển đổi lưu lượng tương ứng.

| Thành phần | Phạm vi | Quyết định chính | Điều không nên hiểu nhầm |
| --- | --- | --- | --- |
| **Region** | Khu vực địa lý/triển khai do Alibaba Cloud cung cấp | Độ trễ, vị trí dữ liệu, dịch vụ khả dụng, quy định | Không phải tất cả Region đều có cùng AZ hoặc tính năng |
| **AZ** | Vùng sẵn sàng bên trong một Region | Vị trí hạ tầng phục vụ mục tiêu chịu lỗi | Nhiều AZ không có nghĩa dữ liệu tự được nhân bản |
| **VPC** | Một Region | Không gian địa chỉ mạng, phạm vi quản trị mạng, kết nối đến mạng khác | Không phải một subnet và không phải mạng toàn cầu |
| **vSwitch** | Một AZ trong một VPC | Dải địa chỉ con để gắn tài nguyên cần mạng VPC | Không phải router vật lý hay tài nguyên bao trùm nhiều AZ |
| **Route Table** | Định tuyến cho những vSwitch được liên kết theo cấu hình | Gói tin đi tới next hop nào theo đích | Có route không đồng nghĩa được Security Group cho phép |
| **Security Group** | Tập quy tắc truy cập gắn với các loại tài nguyên mạng hỗ trợ | Cho phép hoặc hạn chế lưu lượng đến/đi | Không thay thế sơ đồ CIDR và route |
| **Network ACL** | Kiểm soát ở cấp vSwitch theo tính năng hỗ trợ | Bổ sung kiểm soát lưu lượng subnet | Không tự tạo kết nối giữa các subnet |

Mỗi ECS đặt trong một AZ, kết nối với vSwitch ở AZ phù hợp thông qua giao diện mạng. Các dịch vụ khác như RDS, ACK, ALB hoặc hệ thống serverless có cách chọn vSwitch/AZ riêng; phải kiểm tra tính năng đa AZ thực tế của từng dịch vụ.

### 2.2. Hai tài nguyên trong hai AZ có giao tiếp được không?

Trong cùng VPC và cùng Region, các tài nguyên thuộc những vSwitch khác nhau thường có thể giao tiếp qua mạng riêng nếu có đường định tuyến phù hợp và các lớp kiểm soát truy cập cho phép. Điều này **không** có nghĩa mọi cổng đều tự mở hoặc mọi dịch vụ đều có thể truy cập mà không cần cấu hình.

Ví dụ, ECS ở `10.42.0.20` trong `app-a` có thể cần kết nối đến RDS ở dải `10.42.11.0/24`. Khi chẩn đoán, phải kiểm tra địa chỉ đích/endpoint, route, Security Group, Network ACL nếu áp dụng, cấu hình truy cập của RDS, DNS và tường lửa trên máy.

VPC giúp tổ chức kết nối nội bộ trong Region; thiết kế HA yêu cầu thêm phân bố instance, load balancing, sao chép dữ liệu và thử nghiệm lỗi AZ.

## 3. CIDR: nền tảng của việc chia vSwitch

### 3.1. Hiểu CIDR và kích thước subnet

CIDR viết theo dạng `địa-chỉ-mạng/độ-dài-prefix`, chẳng hạn `10.42.0.0/16`. Với IPv4, một prefix `/p` có tổng cộng `2^(32-p)` địa chỉ **theo lý thuyết**. Số IP gắn được cho ECS/ENI ít hơn vì nền tảng dành một số địa chỉ cho mục đích hệ thống và vì giới hạn sản phẩm.

| CIDR | Tổng địa chỉ IPv4 lý thuyết | Thường dùng cho |
| --- | ---: | --- |
| `/16` | 65.536 | Không gian địa chỉ VPC tương đối rộng |
| `/20` | 4.096 | Nhóm subnet cần nhiều IP |
| `/22` | 1.024 | Tầng ứng dụng hoặc container với mật độ cao hơn |
| `/24` | 256 | Subnet ứng dụng hoặc cơ sở dữ liệu quy mô vừa |
| `/26` | 64 | Subnet nhỏ, cần đánh giá số IP khả dụng |
| `/28` | 16 | Dải rất nhỏ, dễ thiếu địa chỉ khi tăng quy mô |

Các con số trên **không phải số IP khả dụng** để cấp cho tài nguyên. Trước khi chốt subnet, cần kiểm tra dải CIDR được Alibaba Cloud cho phép cho VPC/vSwitch, địa chỉ hệ thống được giữ lại, quota và mức sử dụng của dịch vụ chạy trong subnet đó.

Giả sử VPC là `10.42.0.0/16`. Hai mạng con `10.42.0.0/24` và `10.42.1.0/24` không chồng lấn. Trái lại, `10.42.0.0/23` bao phủ cả `10.42.0.0/24` lẫn `10.42.1.0/24`; không thể đồng thời sử dụng chúng làm các vSwitch độc lập trong cùng không gian địa chỉ như sơ đồ đã định.

### 3.2. Các quy tắc cần tuân thủ

1. **CIDR của vSwitch phải nằm trong không gian địa chỉ được VPC cấp**, theo các ràng buộc hỗ trợ của Alibaba Cloud.
2. **Các CIDR vSwitch trong cùng VPC không được chồng lấn**. Điều này đúng cả khi vSwitch ở hai AZ khác nhau.
3. **Địa chỉ mạng phải căn đúng ranh giới prefix**: `10.42.1.0/24` đúng; `10.42.1.7/24` không phải địa chỉ đầu mạng của subnet `/24`.
4. **Tránh chồng lấn với mạng dự kiến kết nối về sau**, như VPC khác, văn phòng, VPN và trung tâm dữ liệu on-premises. Xung đột CIDR khiến định tuyến hoặc tích hợp dịch vụ liên VPC phức tạp.
5. **Dự phòng cho tăng trưởng**: các ENI, secondary IP, pod container, gateway và tài nguyên managed service có thể tiêu thụ IP ngoài số lượng ECS dễ nhìn thấy.

Với IPv6, cơ chế cấp địa chỉ và giới hạn sản phẩm khác IPv4; không lấy bảng tính `/24` IPv4 để suy ra thiết kế IPv6. Nên lập kế hoạch IPv6 riêng khi có nhu cầu và xác nhận tính năng hỗ trợ trên VPC, vSwitch và loại tài nguyên liên quan.

### 3.3. Tại sao không nên dùng đúng một vSwitch lớn?

Một vSwitch lớn có thể giảm công phân bổ IP lúc đầu nhưng khiến khó kiểm soát cách đặt tài nguyên theo AZ và loại workload. Nếu chỉ có một vSwitch ở AZ A, các ECS gắn vSwitch đó không thể được đặt đồng thời ở AZ B bằng chính vSwitch ấy.

Chia nhiều vSwitch theo AZ và tầng mạng mang lại cấu trúc rõ ràng hơn. Tuy nhiên, **nhiều vSwitch không mặc định tạo cách ly bảo mật**: nếu route nội bộ và policy cho phép, các subnet vẫn trao đổi dữ liệu được. Muốn hạn chế truy cập phải thiết kế Security Group, ACL, quyền dịch vụ và các kiểm soát liên quan.

## 4. Thiết kế phân bố subnet theo Availability Zone

### 4.1. Ba tầng mạng trong hai AZ

Hãy thiết kế ứng dụng đặt hàng `Orders` trong một Region có hai AZ đáp ứng được loại tài nguyên cần triển khai. Chia VPC `10.42.0.0/16` thành ba loại vSwitch ở mỗi AZ:

| Vai trò vSwitch | AZ A | AZ B | Thành phần dự kiến |
| --- | --- | --- | --- |
| **Ingress** | `ingress-a: 10.42.20.0/24` | `ingress-b: 10.42.21.0/24` | Thành phần tiếp nhận lưu lượng, load balancer khi tính năng yêu cầu vSwitch |
| **Application** | `app-a: 10.42.0.0/24` | `app-b: 10.42.1.0/24` | ECS hoặc node/pod ACK theo mô hình mạng sử dụng |
| **Data** | `data-a: 10.42.10.0/24` | `data-b: 10.42.11.0/24` | RDS hoặc dịch vụ dữ liệu hỗ trợ cấu hình vSwitch/AZ tương ứng |

Ví dụ đặt địa chỉ theo mục đích dễ đọc, nhưng không yêu cầu các dải cùng loại phải đứng liền nhau. Cả sáu subnet đều thuộc VPC `10.42.0.0/16` và không chồng lấn.

```mermaid
flowchart TB
    U["Người dùng Internet"] --> L["Điểm vào dịch vụ / Load Balancer"]
    subgraph R["Region: VPC 10.42.0.0/16"]
      subgraph ZA["Availability Zone A"]
        IA["ingress-a\n10.42.20.0/24"]
        AA["app-a\n10.42.0.0/24\nECS / ACK"]
        DA["data-a\n10.42.10.0/24"]
      end
      subgraph ZB["Availability Zone B"]
        IB["ingress-b\n10.42.21.0/24"]
        AB["app-b\n10.42.1.0/24\nECS / ACK"]
        DB["data-b\n10.42.11.0/24"]
      end
    end
    L --> IA
    L --> IB
    IA --> AA
    IB --> AB
    AA --> DA
    AB --> DB
```

Sơ đồ thể hiện **ý định triển khai**, không khẳng định mỗi loại Load Balancer hoặc cơ sở dữ liệu đều dùng vSwitch theo đúng cách đã vẽ. Khi tạo dịch vụ thực tế, chọn các AZ và vSwitch theo quy định của sản phẩm, cấu hình health check/failover và xác nhận thành phần có thể triển khai đa AZ trong Region đã chọn.

### 4.2. Phân tách theo AZ khác phân tách theo tầng

Hai trục phân bổ phục vụ hai mục đích khác nhau:

- **Theo AZ:** giảm phụ thuộc một vùng sẵn sàng; ví dụ `app-a` và `app-b` chứa các replica ứng dụng ở hai AZ.
- **Theo tầng:** giúp tổ chức IP, quyền truy cập và vận hành; ví dụ ECS application không nằm trong cùng dải với thành phần dữ liệu.

Có thể chọn nhiều hoặc ít vSwitch hơn dựa trên thực tế. Một hệ thống nhỏ có thể bắt đầu với `app-a` và `app-b`, còn cơ sở dữ liệu sử dụng cơ chế vSwitch riêng theo yêu cầu dịch vụ. Một cụm ACK cần số lượng IP lớn có thể cần subnet riêng cho node/pod theo chế độ mạng mà cụm hỗ trợ.

### 4.3. Sai lầm phổ biến: một AZ có một subnet, AZ khác không có

Nếu có hai bản sao ứng dụng nhưng cả hai đều sử dụng vSwitch trong AZ A, hệ thống vẫn phụ thuộc vào AZ A. Tương tự, đưa ECS sang hai AZ trong khi RDS, NAT hoặc hệ thống lưu trữ chỉ có một điểm lỗi chung có thể khiến ứng dụng không phục hồi khi AZ đó lỗi.

Do đó, thiết kế đa AZ phải được đánh giá **theo luồng yêu cầu hoàn chỉnh**, từ DNS/load balancer đến ứng dụng, dữ liệu, hàng đợi, đường outbound và các dependency khác.

## 5. “Public subnet” và “Private subnet” trong Alibaba Cloud

Trong tài liệu thiết kế mạng, người ta thường gọi các subnet là *public* hoặc *private*. Đây là **cách đặt nhãn theo kiến trúc truy cập**, không phải loại vSwitch tự động làm tài nguyên có hay không có Internet.

- **Ingress/public-facing tier:** có thành phần dịch vụ được cấu hình tiếp nhận lưu lượng công khai, chẳng hạn Load Balancer có loại truy cập Internet phù hợp. Tính công khai phụ thuộc endpoint, EIP/gateway và quyền truy cập, không phải tên vSwitch `ingress-a`.
- **Private application tier:** ECS hoặc container dùng địa chỉ riêng; người dùng ngoài Internet không gọi trực tiếp được nếu không có đường truy cập được cấu hình. Ứng dụng vẫn có thể cần outbound để cập nhật phần mềm hoặc gọi API bên ngoài.
- **Private data tier:** dịch vụ dữ liệu chỉ chấp nhận kết nối từ các danh tính và mạng ứng dụng được duyệt; tránh đưa database trực tiếp ra Internet nếu không có nhu cầu được phê duyệt.

Ví dụ, `orders-api` cần nhận HTTP(S) từ Internet nhưng RDS không cần công khai:

```text
Internet
  |
  v
Internet-facing load balancer / endpoint
  |
  v
ECS hoặc ACK trên vSwitch application (IP riêng)
  |
  v
RDS private endpoint trên mạng dữ liệu
```

Muốn ECS private chủ động truy cập Internet, thường cần giải pháp outbound như NAT Gateway/SNAT và cấu hình định tuyến phù hợp, hoặc cơ chế Internet access khác được dịch vụ hỗ trợ. NAT không tự tạo khả năng truy cập vào máy từ Internet. EIP, public endpoint và security policy phải được thiết kế riêng; đặt tên một subnet `public` không tự cấp địa chỉ public cho ECS.

## 6. Định tuyến, Security Group và Network ACL

### 6.1. Route Table xác định đường đi

VPC có các cơ chế định tuyến mạng nội bộ; người thiết kế sử dụng route table gắn với vSwitch theo tính năng dịch vụ hỗ trợ. Mỗi route thường có đích (destination CIDR) và next hop. Các tuyến có thể phục vụ giao tiếp nội VPC, đến NAT Gateway, VPC peering, Cloud Enterprise Network (CEN), VPN hoặc kết nối chuyên dụng tùy kiến trúc.

| Luồng | Điều cần kiểm tra về mạng |
| --- | --- |
| ECS `app-a` đến ECS `app-b` | Cả hai thuộc đúng VPC, địa chỉ đích đúng, route nội VPC còn hiệu lực |
| ECS private ra Internet | Cơ chế outbound (ví dụ NAT/SNAT), route, quota, Security Group và DNS |
| VPC Orders đến VPC Shared Services | CEN/peering hoặc kết nối được hỗ trợ, CIDR không xung đột, route hai chiều |
| ECS đến mạng văn phòng | VPN/Express Connect/CEN theo thiết kế, định tuyến khứ hồi, firewall |
| Người dùng Internet tới ứng dụng | Endpoint public/load balancer, listener, health check, policy và backend |

**Route cho phép gói tin biết đường đi; nó không cấp quyền bảo mật.** Nếu route đúng nhưng Security Group chặn TCP/443 thì kết nối vẫn thất bại. Nếu route thiếu đường về, tình trạng timeout cũng có thể xảy ra dù phía gửi được cấu hình đúng.

### 6.2. Phân biệt Security Group và Network ACL

| Đặc điểm | Security Group | Network ACL |
| --- | --- | --- |
| Mục tiêu | Kiểm soát truy cập cho tài nguyên mạng như ECS/ENI theo hỗ trợ | Kiểm soát lưu lượng ở ranh giới vSwitch |
| Cơ chế gắn | Gắn theo tài nguyên/giao diện mạng | Liên kết với vSwitch theo tính năng hỗ trợ |
| Trạng thái kết nối | Thông thường được thiết kế có trạng thái (stateful) | Quy tắc ACL không theo dõi trạng thái kết nối (stateless) |
| Phạm vi thực hành | Cho load balancer gọi ứng dụng, ứng dụng gọi DB theo cổng | Bổ sung ranh giới kiểm soát giữa nhóm subnet |
| Khi chẩn đoán | Kiểm tra ingress/egress và nhóm bảo mật hai đầu | Kiểm tra cả chiều đi và chiều về, kể cả cổng phản hồi |

Ví dụ luồng `app-a` tới RDS qua TCP/3306 cần được cho phép bởi các quy tắc bảo mật và cơ chế kiểm soát truy cập của RDS. Với Network ACL stateless, cả yêu cầu và lưu lượng phản hồi phải qua được các quy tắc tương ứng. Với Security Group, kiểm tra nguyên tắc stateful và cấu hình thực tế của tài nguyên đang dùng.

Không nên coi nhiều vSwitch như một “tường lửa” mặc định. Tách subnet là **công cụ tổ chức mạng**, còn chính sách truy cập được cấu hình bằng các cơ chế bảo mật cụ thể.

## 7. Lập kế hoạch dung lượng IP và khả năng mở rộng

### 7.1. Dự báo theo IP thực sự tiêu thụ

Với mỗi vSwitch, ước lượng số IP cần cấp cho tài nguyên trong trạng thái bình thường và khi mở rộng:

```text
IP cần thiết =
  IP cho workload hiện tại
  + IP cho scale-out / rolling deployment
  + IP phụ cho ENI hoặc container
  + IP cho load balancer / managed service nếu có
  + lượng dự phòng theo yêu cầu vận hành
```

Công thức là công cụ lập kế hoạch, không phải quy tắc phân bổ của Alibaba Cloud. Quyết định subnet size phải căn theo **địa chỉ khả dụng** và quota thực tế.

Ví dụ `app-a` đang có 30 ECS, dự kiến có thể tăng lên 80 ECS và cần tăng tạm thời khi triển khai phiên bản mới. Nếu kiến trúc còn sử dụng secondary ENI, pod có IP riêng hoặc node dự phòng, subnet `/24` có thể đủ hoặc có thể cần rộng hơn; phải kiểm tra cách dịch vụ tiêu thụ địa chỉ, không chỉ nhân số ECS.

### 7.2. Lưu ý đặc biệt cho ACK và dịch vụ quản lý

Cách cấp IP trong Alibaba Cloud Container Service for Kubernetes (ACK) phụ thuộc mô hình networking/CNI, ví dụ nhu cầu ENI và địa chỉ cho pod khi dùng các cấu hình liên quan. Đặt tất cả workload và pod vào một vSwitch quá nhỏ có thể dẫn đến lỗi cấp phát địa chỉ ngay cả khi CPU và RAM vẫn còn.

Tương tự, các dịch vụ managed database hoặc load balancer có yêu cầu cụ thể về vSwitch, AZ và dung lượng IP. Đọc yêu cầu của dịch vụ trước khi cố định CIDR; không mặc định mỗi tài nguyên chỉ cần đúng một IPv4.

### 7.3. Chừa không gian cho tương lai

Trong VPC `10.42.0.0/16`, ví dụ bài học mới dùng các dải `10.42.0.0/24`, `10.42.1.0/24`, `10.42.10.0/24`, `10.42.11.0/24`, `10.42.20.0/24`, `10.42.21.0/24`. Phần còn lại là không gian có thể lập kế hoạch cho dịch vụ mới, nhưng không có nghĩa tất cả địa chỉ chưa dùng đều tự do nếu có ràng buộc cấu hình hoặc CIDR phụ.

Nên lập bảng phân bổ CIDR với các cột `VPC`, `CIDR`, `AZ`, `Role`, `Owner`, `Purpose`, `Status`, `Capacity`. Kiểm tra trùng lặp trước khi tạo vSwitch mới và khi kết nối VPC với mạng bên ngoài.

**Quy tắc vận hành:** thay đổi CIDR hoặc AZ của một vSwitch đang chạy không phải thao tác “đổi nhãn”; việc di chuyển tài nguyên có thể cần tạo vSwitch mới và chuyển workload theo quy trình phù hợp. Hãy để dư địa chỉ và kiểm tra khả năng thay đổi CIDR của VPC/vSwitch trên phiên bản dịch vụ đang dùng trước khi triển khai.

## 8. Khả năng sẵn sàng cao khi dùng nhiều AZ

### 8.1. Sơ đồ đa AZ chưa phải hệ thống đa AZ

Một sơ đồ có `app-a` và `app-b` chỉ thực sự giúp tăng khả năng chịu lỗi nếu:

1. Có instance/pod hoạt động ở **cả hai AZ** thay vì chỉ tạo sẵn vSwitch.
2. Điểm vào có khả năng chuyển lưu lượng sang backend khỏe mạnh và kiểm tra health check.
3. Cơ sở dữ liệu có phương án HA, backup, replication hoặc khôi phục phù hợp; cần xác nhận loại RDS/engine/cấu hình hỗ trợ đa AZ.
4. Các phụ thuộc như NAT, hệ thống cache, queue, DNS và kênh triển khai không tạo điểm lỗi đơn lẻ.
5. Năng lực của AZ còn lại đủ gánh tải khi AZ kia mất, có xem xét quota và khả năng cấp phát.
6. Đã kiểm thử trường hợp mất một AZ, mất mạng, instance không phản hồi và rollback dữ liệu.

Ví dụ, ứng dụng có 2 ECS ở AZ A và 2 ECS ở AZ B nhưng một database đơn AZ tại A sẽ vẫn có nguy cơ ngừng hoạt động khi AZ A gặp sự cố. Giải pháp là thiết kế HA riêng cho database và xác minh cơ chế failover thực tế, không đơn thuần tạo `data-b`.

### 8.2. Vị trí AZ ảnh hưởng độ trễ và chi phí

Đặt ứng dụng và database khác AZ vẫn có thể hoạt động trong VPC, nhưng lưu lượng qua AZ có thể phát sinh độ trễ hoặc chi phí tùy dịch vụ và biểu phí. Đổi lại, phân tán AZ giúp xây dựng phương án chịu lỗi tốt hơn. Cân bằng giữa mục tiêu RTO/RPO, độ trễ, chi phí, mật độ IP và khả năng của dịch vụ.

Tên AZ và số AZ khả dụng khác nhau theo Region và có thể thay đổi khả năng cấp tài nguyên theo từng thời điểm. Không hardcode một Zone ID học từ ví dụ vào mọi môi trường; hãy tra AZ được hỗ trợ cho ECS/ACK/RDS/Load Balancer và loại instance tương ứng.

### 8.3. Một VPC hay nhiều VPC?

Một VPC có nhiều vSwitch là lựa chọn phù hợp khi các thành phần cùng Region và cùng miền quản trị mạng. Nếu Production cần ranh giới tin cậy độc lập với Development, có thể thiết kế **tài khoản và VPC riêng** cho từng môi trường. Resource Directory và RAM hỗ trợ quản trị tổ chức, còn VPC/vSwitch phục vụ kiến trúc mạng.

Khi hai VPC phải trao đổi dữ liệu, dùng dịch vụ kết nối được Alibaba Cloud hỗ trợ, ví dụ VPC Peering hoặc Cloud Enterprise Network (CEN), kèm định tuyến, bảo mật, DNS và kiểm tra CIDR. Không mặc định hai VPC trong cùng tài khoản hoặc cùng Region tự thông nhau.

## 9. Ví dụ Infrastructure as Code bằng Terraform

Mẫu sau tạo một VPC và sáu vSwitch theo thiết kế ở mục 4. Nó chỉ mô tả **mạng nền tảng**; chưa tạo ECS, RDS, security group, NAT hoặc load balancer. `zone_a` và `zone_b` là biến đầu vào thực tế của Region được chọn; cần kiểm tra AZ có sẵn và hỗ trợ dịch vụ trước khi triển khai.

```hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type        = string
  description = "Alibaba Cloud Region, e.g. cn-hangzhou"
}

variable "zone_a" {
  type        = string
  description = "First available AZ in the selected Region"
}

variable "zone_b" {
  type        = string
  description = "Second available AZ in the selected Region"
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "orders" {
  vpc_name   = "orders-prod-vpc"
  cidr_block = "10.42.0.0/16"
}

locals {
  vswitches = {
    "app-a"     = { cidr = "10.42.0.0/24",  zone = var.zone_a }
    "app-b"     = { cidr = "10.42.1.0/24",  zone = var.zone_b }
    "data-a"    = { cidr = "10.42.10.0/24", zone = var.zone_a }
    "data-b"    = { cidr = "10.42.11.0/24", zone = var.zone_b }
    "ingress-a" = { cidr = "10.42.20.0/24", zone = var.zone_a }
    "ingress-b" = { cidr = "10.42.21.0/24", zone = var.zone_b }
  }
}

resource "alicloud_vswitch" "tier" {
  for_each     = local.vswitches
  vpc_id       = alicloud_vpc.orders.id
  vswitch_name = format("orders-prod-%s", each.key)
  cidr_block   = each.value.cidr
  zone_id      = each.value.zone
}
```

Trong một project thực, cần quản lý provider version và credentials an toàn, dùng state backend phù hợp, review thay đổi trước khi áp dụng. Ví dụ file `terraform.tfvars` của từng môi trường:

```hcl
region = "cn-hangzhou"
zone_a = "<zone-id-a>"
zone_b = "<zone-id-b>"
```

Các chuỗi `<zone-id-a>` và `<zone-id-b>` là **placeholder**, không phải Zone ID hợp lệ. Lấy Zone ID thực từ console/API cho Region đang dùng. Với tài nguyên đi kèm, kiểm tra quota, điều kiện dịch vụ và các chi phí có thể phát sinh.

Quy trình triển khai thử (trong môi trường lab được phép):

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
# Kiểm tra plan rồi mới cân nhắc terraform apply trong lab.
```

Mẫu IaC cho thấy ràng buộc quan trọng: **mọi vSwitch tham chiếu cùng VPC ID, nhưng mỗi vSwitch được gắn Zone ID của một AZ**. Dù sáu CIDR khác nhau, Terraform vẫn sẽ không khắc phục được sự thiếu dung lượng hoặc loại dịch vụ không hỗ trợ AZ được chọn.

## 10. Quy trình thiết kế VPC và vSwitch từ đầu

### Bước 1: Xác định phạm vi và dependency

Liệt kê Region dự kiến, yêu cầu vị trí dữ liệu, loại workload (ECS, ACK, RDS, OSS, serverless), luồng Internet, mạng doanh nghiệp và mạng dùng chung. Phân biệt dịch vụ đặt trực tiếp trong VPC với dịch vụ truy cập qua endpoint; không giả định mọi dịch vụ cloud đều cần một vSwitch.

### Bước 2: Chọn chiến lược VPC

Xác định VPC theo môi trường, đơn vị quản trị hoặc ranh giới bảo mật. Với hệ thống Production, cân nhắc VPC trong tài khoản Production riêng để giới hạn tác động từ Dev. Kiểm tra khả năng tích hợp với các VPC hoặc CIDR on-premises đã tồn tại.

### Bước 3: Phân bổ không gian CIDR

Chọn CIDR VPC không xung đột; phân dải theo AZ và tầng ứng dụng, dành vùng dự phòng. Với mỗi subnet, tính số IP cần cho tải bình thường, scale-out, failover, pod/ENI và tài nguyên dịch vụ, rồi chọn prefix theo quy tắc của Alibaba Cloud.

### Bước 4: Chọn AZ và xây dựng bảng placement

Chọn ít nhất hai AZ nếu mục tiêu HA yêu cầu và dịch vụ hỗ trợ. Lập bảng `Workload → AZ → vSwitch → CIDR → Owner`. Xác nhận instance type, RDS edition, ACK và load balancer hỗ trợ các AZ dự kiến; tính đến trường hợp AZ không đủ capacity khi scale.

### Bước 5: Thiết kế kết nối và ranh giới bảo mật

Vẽ rõ inbound, east-west (nội VPC), outbound và kết nối hybrid/inter-VPC. Chọn route table, NAT, load balancer, CEN/peering, VPN và endpoint theo luồng thực tế. Quy định Security Group và Network ACL nếu dùng; chỉ mở cổng cần thiết.

### Bước 6: Triển khai bằng IaC và kiểm thử

Tạo VPC/vSwitch trước, sau đó thiết lập route, quyền truy cập, các tài nguyên ứng dụng và cơ sở dữ liệu. Chạy kiểm tra connectivity từ đúng nguồn tới đúng đích. Đánh giá failover bằng cách ngừng một backend ở lab và quan sát health check, đường truyền, database và logging.

### Bước 7: Giám sát và quản lý thay đổi

Theo dõi IP còn trống, mức tăng ENI/pod, sự kiện mạng, route thay đổi, lỗi kết nối và chi phí outbound/cross-AZ. Quản lý đổi CIDR, thêm AZ và mở rộng vSwitch qua change request và plan được review. Lưu sơ đồ cập nhật cùng danh sách owner và tài khoản.

## 11. Kiểm tra kết nối và xử lý sự cố

Khi một máy ở `app-a` không kết nối được đến database ở `data-b`, kiểm tra theo lớp để tránh sửa sai chỗ:

| Triệu chứng | Điều cần kiểm tra | Cách xác nhận |
| --- | --- | --- |
| Không thể tạo ECS trong subnet | AZ không hỗ trợ loại ECS, quota, địa chỉ IP vSwitch đã cạn | Xem lỗi cấp phát, danh sách IP/ENI và AZ/instance type |
| VPC tạo được nhưng vSwitch bị từ chối | CIDR nằm ngoài VPC, chồng lấn hoặc prefix không hợp lệ | Đối chiếu bảng CIDR và các subnet đã tạo |
| ECS cùng VPC không trao đổi được | Sai IP đích, Security Group, Network ACL, OS firewall, route | Test đúng port từ đúng nguồn, đối chiếu network path |
| App không kết nối RDS | Whitelist/security controls của RDS, endpoint, port, route, DNS | Test từ một ECS trong subnet ứng dụng với credential hợp lệ |
| Private ECS không truy cập Internet | Chưa cấu hình NAT/SNAT, route outbound, DNS hoặc SG | Test phân giải DNS và đường đi tới endpoint được phép |
| Internet không truy cập ứng dụng | Chưa có public endpoint, listener/health check sai, SG chặn | Kiểm tra DNS, EIP hoặc LB, health check và backend |
| Hai VPC không giao tiếp | Thiếu peering/CEN, route hai chiều, chồng CIDR hoặc chặn quyền | So sánh CIDR, kết nối, route table và policy hai đầu |
| ACK không tăng được số pod | Thiếu IP trong vSwitch/ENI hoặc quota của node/network | Xem trạng thái pod/node, địa chỉ vSwitch và giới hạn CNI |
| Hệ thống vẫn ngừng khi AZ A lỗi | Backend, database, gateway hoặc dependency vẫn tập trung ở AZ A | Truy vết toàn bộ luồng, diễn tập AZ failure và health check |

**Quy trình chẩn đoán khuyến nghị:**

1. Ghi rõ **nguồn** (account, VPC, vSwitch, AZ, IP), **đích** (IP/endpoint, port, Region) và thời điểm.
2. Xác nhận DNS và địa chỉ đích; phân biệt kết nối đến endpoint riêng với endpoint Internet.
3. Xác nhận route cho cả chiều đi và về, kể cả next hop NAT/CEN/VPN nếu có.
4. Kiểm tra Security Group, Network ACL và quyền dịch vụ của phía đích.
5. Kiểm tra tiến trình ứng dụng, OS firewall, listener và trạng thái resource.
6. Dùng log, metric và khả năng chẩn đoán mạng được hỗ trợ trong môi trường để kết luận nguyên nhân, sau đó kiểm thử lại đúng luồng bị lỗi.

Đừng suy luận `ping` thất bại đồng nghĩa TCP/443 không hoạt động: ICMP có thể bị chặn trong khi ứng dụng vẫn kết nối tốt. Ngược lại, việc mở route nội VPC chưa chứng minh cổng dịch vụ có thể truy cập.

## 12. Bài thực hành: thiết kế mạng cho hệ thống Orders hai AZ

**Bối cảnh:** Công ty vận hành API Orders trên ECS hoặc ACK, lưu dữ liệu ở RDS, cần tiếp nhận HTTPS, truy cập outbound có kiểm soát và chịu được sự cố một AZ. Region dự kiến có ít nhất hai AZ hỗ trợ các tài nguyên được chọn; cấp cho nhóm một tài khoản lab riêng.

**Nhiệm vụ:**

1. Chọn VPC `10.42.0.0/16`, lập bảng sáu vSwitch như mục 4 với tên, CIDR, AZ, vai trò và dung lượng IP dự kiến. Chứng minh không có hai CIDR chồng nhau.
2. Vẽ luồng `Client → Internet-facing endpoint/LB → ECS/ACK → RDS`; ghi rõ subnet nào đặt từng thành phần, nơi dùng IP riêng và nơi cấp public endpoint.
3. Tạo VPC và vSwitch bằng Terraform hoặc console trong lab. Xác minh tất cả vSwitch thuộc cùng VPC, nhưng có hai Zone ID khác nhau.
4. Đề xuất Security Group: Internet chỉ được đi tới entry point qua HTTPS; backend ứng dụng chỉ nhận lưu lượng cần thiết; cơ sở dữ liệu chỉ nhận cổng DB từ nguồn đã duyệt. Bổ sung Network ACL nếu có mục tiêu riêng.
5. Thiết kế đường outbound cho ECS private và đường đi từ VPC Orders đến một VPC Shared Services, nêu dịch vụ kết nối và kiểm tra không trùng CIDR.
6. Lập kế hoạch mở rộng từ 20 lên 120 instance/pod, gồm rolling update, ENI, IP dự phòng và việc phân bố tải khi mất một AZ.
7. Xây dựng ít nhất bốn phép thử: kết nối được phép, kết nối phải bị chặn, scale thử và failover một backend/AZ trong lab. Ghi phương pháp đo và tiêu chí đạt/trượt.

**Mẫu bảng nghiệm thu:**

| Test | Điều kiện thực hiện | Tiêu chí đạt |
| --- | --- | --- |
| T01 — placement | Xem thông tin VPC/vSwitch và địa chỉ ECS | Đúng VPC, hai AZ, sáu CIDR không chồng |
| T02 — truy cập hợp lệ | Gọi HTTPS đến endpoint công khai đã cấu hình | Backend phản hồi; đường đi tới app đúng thiết kế |
| T03 — truy cập bị chặn | Thử truy cập RDS trực tiếp từ nguồn không được phép | Kết nối bị chặn theo policy dự kiến |
| T04 — outbound | ECS private gọi endpoint cho phép qua NAT | Thành công; ECS không cần public IP riêng |
| T05 — failover | Cho một backend trong AZ A ngừng nhận lưu lượng | LB chuyển sang backend khỏe mạnh ở AZ B trong ngưỡng mục tiêu đã đặt |
| T06 — mở rộng | Tạo thêm workload trong subnet lab | Không hết IP trước mục tiêu đã tính; cảnh báo/quota được theo dõi |

**Đầu ra mong đợi:** sơ đồ mạng, bảng CIDR/AZ, Terraform hoặc cấu hình console, ma trận luồng mạng và biên bản kiểm thử. Không cần chạy dịch vụ có phí kéo dài nếu mục tiêu học tập chỉ yêu cầu thiết kế; khi dùng lab thật, xóa tài nguyên sau nghiệm thu theo quy định để kiểm soát chi phí.

## 13. Những điểm cần ghi nhớ

- **VPC thuộc một Region; vSwitch thuộc một AZ của VPC.** Muốn phân bố ứng dụng qua nhiều AZ phải tạo và sử dụng vSwitch phù hợp ở từng AZ.
- **CIDR vSwitch phải không chồng lấn và nằm trong dải hợp lệ của VPC.** Hãy dự báo IP cho ENI, pod, scale-out và dịch vụ quản lý trước khi cố định kích thước subnet.
- **Tách subnet không tự tách bảo mật.** Route table quyết định đường đi, còn Security Group, Network ACL và các cơ chế dịch vụ kiểm soát truy cập.
- **Public/private là ý định kết nối, không phải thuộc tính tự động theo tên vSwitch.** Đường vào Internet và đường ra Internet cần các thành phần cũng như cấu hình riêng.
- **Nhiều AZ chỉ là nền tảng cho HA.** Ứng dụng, dữ liệu, load balancer, gateway và dependency phải có phương án chịu lỗi và được kiểm thử.
- **Thiết kế mạng phải đi cùng quản trị tài khoản, RAM, giám sát và chi phí**, vì hạ tầng Alibaba Cloud có thể trải từ ECS, OSS, RDS đến container và serverless.

Khi áp dụng thực tế, xác nhận thông số theo tài liệu hiện hành của Alibaba Cloud về **Virtual Private Cloud (VPC)**, **vSwitch**, **Route Table**, **Security Group**, **Network ACL**, **NAT Gateway**, **CEN**, và trang yêu cầu mạng/AZ của từng dịch vụ ECS, ACK, RDS và Load Balancer. Các Region, Zone ID, quota, chính sách giá và năng lực sản phẩm có thể khác nhau.
