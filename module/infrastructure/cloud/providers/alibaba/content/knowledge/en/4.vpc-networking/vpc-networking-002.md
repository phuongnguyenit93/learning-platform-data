# Lập kế hoạch CIDR và tránh chồng lấn địa chỉ trong Alibaba Cloud VPC

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Giải thích địa chỉ IPv4, CIDR, network prefix và cách tính kích thước một subnet.
2. Chọn dải địa chỉ cho VPC và vSwitch trên Alibaba Cloud theo nhu cầu tài nguyên, Region, Availability Zone và khả năng mở rộng.
3. Kiểm tra tính **bao hàm** và **không chồng lấn** của các CIDR giữa vSwitch, VPC, data center, mạng container và hệ thống kết nối qua VPN, Express Connect hoặc CEN.
4. Sử dụng bảng phân bổ IP và **IP Address Manager (IPAM)** để ghi nhận, cấp phát, dự trữ và phát hiện xung đột.
5. Thiết kế một phương án cấp phát có khoảng dự phòng cho ECS, RDS, ACK, dịch vụ serverless sử dụng VPC và các thành phần mạng.
6. Phân tích hậu quả của việc chọn sai CIDR, đề xuất hướng khắc phục và kiểm chứng tuyến kết nối sau thay đổi.

## 1. Vì sao CIDR là quyết định kiến trúc từ đầu?

Trong dịch vụ **CLOUD_PROVIDERS_ALIBABA**, một ứng dụng Spring Boot hoặc API bán hàng có thể chạy trên ECS, ACK hoặc nền tảng serverless; dữ liệu được lưu trong ApsaraDB RDS, ảnh nằm ở OSS và các tác vụ được kích hoạt qua dịch vụ sự kiện. Thành phần được kết nối qua **Virtual Private Cloud (VPC)** sẽ cần địa chỉ IP riêng, khả năng định tuyến và các lớp kiểm soát truy cập.

Lập kế hoạch CIDR là quyết định **không gian địa chỉ** trước khi tạo các thành phần đó. Nếu không có kế hoạch:

- VPC production và VPC disaster recovery có thể được cấp cùng địa chỉ **10.0.0.0/16**.
- Mạng nội bộ doanh nghiệp đã dùng **192.168.1.0/24**, trong khi một vSwitch cũng được cấp chính dải này.
- Hai đội cùng dùng **172.17.0.0/16**, một đội cho VPC, một đội cho bridge Docker.
- vSwitch quá nhỏ, đến khi ACK thêm node hoặc pod thì không còn đủ IP.
- Sau khi kết nối qua **Cloud Enterprise Network (CEN)** hoặc VPN, router không biết phải chuyển lưu lượng tới mạng nào vì các đích trùng nhau.

Hậu quả có thể là không kết nối được tới RDS, luồng đi sai đường, lỗi DNS/route khó chẩn đoán, hoặc cần tạo lại subnet và di chuyển workload. Vì CIDR của vSwitch **không sửa được sau khi tạo**, một bảng cấp phát tốt giúp tránh công việc chuyển đổi tốn kém.

**Nguyên tắc xuyên suốt:** Mỗi mạng cần được định tuyến qua lại phải có dải IP không chồng lấn với các mạng đích liên quan. Cần lập kế hoạch vượt ra ngoài một VPC: bao gồm các VPC khác, on-premises, mạng bên thứ ba và các dải pod/service của container.

## 2. Kiến thức nền: IPv4, subnet mask và CIDR

### 2.1. IPv4 gồm 32 bit

Một địa chỉ IPv4 như **10.64.18.25** có 32 bit, thường được biểu diễn thành bốn số thập phân từ 0 đến 255. **CIDR** (*Classless Inter-Domain Routing*) viết theo dạng:

~~~text
10.64.18.0/24
^^^^^^^^^^ ^^^
Địa chỉ   Prefix length: 24 bit mạng
~~~

Trong **/24**, 24 bit đầu xác định mạng và 8 bit còn lại là phần có thể thay đổi trong dải. Như vậy dải chứa:

\[
2^{32-24} = 2^8 = 256\ \text{địa chỉ IPv4}
\]

Ví dụ:

| CIDR | Subnet mask | Địa chỉ đầu | Địa chỉ cuối | Tổng địa chỉ |
| --- | --- | --- | --- | ---: |
| **10.64.0.0/16** | 255.255.0.0 | 10.64.0.0 | 10.64.255.255 | 65.536 |
| **10.64.16.0/20** | 255.255.240.0 | 10.64.16.0 | 10.64.31.255 | 4.096 |
| **10.64.18.0/24** | 255.255.255.0 | 10.64.18.0 | 10.64.18.255 | 256 |
| **10.64.18.0/25** | 255.255.255.128 | 10.64.18.0 | 10.64.18.127 | 128 |
| **10.64.18.128/25** | 255.255.255.128 | 10.64.18.128 | 10.64.18.255 | 128 |
| **10.64.18.64/26** | 255.255.255.192 | 10.64.18.64 | 10.64.18.127 | 64 |
| **10.64.18.128/27** | 255.255.255.224 | 10.64.18.128 | 10.64.18.159 | 32 |
| **10.64.18.160/28** | 255.255.255.240 | 10.64.18.160 | 10.64.18.175 | 16 |
| **10.64.18.176/29** | 255.255.255.248 | 10.64.18.176 | 10.64.18.183 | 8 |

**Đừng nhầm:** /16 có không gian địa chỉ **lớn hơn** /24; số sau dấu gạch càng lớn thì dải càng nhỏ. Dải /20 chứa \(2^{24-20}=16\) subnet /24 nếu chia đều.

### 2.2. Vị trí network boundary

Không phải chuỗi số bất kỳ kèm /24 hoặc /26 đều là địa chỉ mạng được căn chỉnh đúng.

Ví dụ:

- **10.64.18.0/24** là CIDR chuẩn.
- **10.64.18.64/26** là CIDR chuẩn, bao phủ .64–.127.
- **10.64.18.128/26** là CIDR chuẩn, bao phủ .128–.191.
- **10.64.18.70/26** là **địa chỉ host nằm trong** 10.64.18.64/26; đây không phải địa chỉ bắt đầu của subnet /26.

Một khối /26 thay đổi theo bội số 64 ở octet cuối: **0, 64, 128, 192**. Một khối /25 bắt đầu ở **0 hoặc 128**. Với /23, octet thứ ba tăng theo bội số **2**.

Trong công cụ kiểm tra, phải **chuẩn hóa CIDR** về network address trước khi so sánh. Dùng thư viện IP thay vì so sánh chuỗi văn bản.

### 2.3. Tổng địa chỉ khác địa chỉ gán được trên Alibaba Cloud

Trong một **vSwitch IPv4** của Alibaba Cloud, hệ thống dự trữ **địa chỉ đầu tiên và ba địa chỉ cuối cùng**. Không thể cấp các địa chỉ này cho ECS và tài nguyên cloud thông thường. Ví dụ vSwitch **192.168.1.0/24**:

~~~text
192.168.1.0/24: 256 địa chỉ

Hệ thống dự trữ:
  192.168.1.0
  192.168.1.253
  192.168.1.254
  192.168.1.255

Dải còn lại có thể cấp:
  192.168.1.1 đến 192.168.1.252
=> 252 địa chỉ trước các hạn chế hoặc mức chiếm dụng của dịch vụ cụ thể.
~~~

Với vSwitch IPv4 có prefix hợp lệ trên Alibaba Cloud:

\[
\text{IPv4 có thể gán ở vSwitch} = 2^{32-p} - 4
\]

| Prefix vSwitch | Tổng IPv4 | Dự trữ hệ thống | Còn lại theo phép tính |
| --- | ---: | ---: | ---: |
| **/23** | 512 | 4 | 508 |
| **/24** | 256 | 4 | 252 |
| **/25** | 128 | 4 | 124 |
| **/26** | 64 | 4 | 60 |
| **/27** | 32 | 4 | 28 |
| **/28** | 16 | 4 | 12 |
| **/29** | 8 | 4 | 4 |

Đây là **giới hạn địa chỉ lý thuyết sau dự trữ**, không phải cam kết số ECS, ENI hoặc pod tối đa: còn phụ thuộc giới hạn loại instance, quota, cơ chế cấp phát ENI, sản phẩm và tài nguyên đã chiếm IP. Không áp dụng máy móc công thức IPv4 này cho IPv6.

## 3. Dải địa chỉ riêng và giới hạn Alibaba Cloud

### 3.1. RFC 1918

Ba dải IPv4 private thường dùng để lập kế hoạch VPC:

| Dải RFC 1918 | Số địa chỉ lý thuyết | Ví dụ VPC |
| --- | ---: | --- |
| **10.0.0.0/8** | 16.777.216 | 10.64.0.0/16 |
| **172.16.0.0/12** | 1.048.576 | 172.20.0.0/16 |
| **192.168.0.0/16** | 65.536 | 192.168.100.0/24 |

Các địa chỉ private **không được định tuyến trực tiếp trên Internet công cộng**, nhưng có thể kết nối nội bộ qua VPN/Express Connect hoặc liên mạng private khi cấu hình tuyến phù hợp. Chỉ vì hai VPC không nhìn thấy nhau hiện tại không có nghĩa có thể an toàn cấp cùng CIDR: nếu tương lai cần kết nối, xung đột sẽ xuất hiện.

**Lưu ý đặc thù Alibaba Cloud:**

- Tài liệu VPC khuyến nghị sử dụng các dải RFC 1918, thường chọn **/16** cho VPC để dự phòng mở rộng. Một số tài liệu sản phẩm mô tả các prefix được hỗ trợ trải từ **/8 đến /28** tùy dải và cách tạo; hãy kiểm tra giới hạn cụ thể thay vì hiểu khuyến nghị /16 là yêu cầu bắt buộc.
- Alibaba Cloud **không cho dùng** các dải **100.64.0.0/10**, **224.0.0.0/4**, **127.0.0.0/8**, **169.254.0.0/16** (và các dải con của chúng) làm IPv4 CIDR VPC.
- Tránh cấp trùng với mạng văn phòng, on-premises, cloud khác, VPN của đối tác, mạng Docker mặc định **172.17.0.0/16**, dải pod/service Kubernetes và mạng cần kết nối sau này.
- Chỉ dùng địa chỉ public làm không gian riêng nếu sản phẩm có khả năng và tổ chức thực sự có nhu cầu/giấy phép phù hợp; trong bài thực hành nên dùng RFC 1918.

### 3.2. VPC và vSwitch có giới hạn khác nhau

| Thành phần | Cấp định nghĩa | Quy tắc CIDR quan trọng |
| --- | --- | --- |
| **VPC** | Thuộc một **Region** | Có primary IPv4 CIDR; dự kiến nhiều vSwitch và tăng trưởng; tránh trùng với các VPC/mạng cần kết nối |
| **vSwitch** | Thuộc một **Availability Zone** trong VPC | CIDR nằm **bên trong** primary hoặc secondary CIDR của VPC; **không chồng lấn** với vSwitch khác trong cùng VPC |
| **Route table** | Định nghĩa đường đi cho các destination prefix | Route không thể tự giải quyết hai mạng đích trùng địa chỉ bằng cách nhìn hostname hoặc tên dự án |
| **Secondary IPv4 CIDR của VPC** | Dải bổ sung cho VPC | Phải **không chồng lấn với primary hoặc các secondary CIDR hiện có**; tạo vSwitch từ dải bổ sung theo hỗ trợ |
| **IPAM pool** | Không gian quản lý cấp phát | Cấp CIDR từ pool theo rule, giúp tránh cấp trùng trong phạm vi được quản lý |

Tài liệu lập kế hoạch mạng Alibaba Cloud nêu mask của vSwitch IPv4 thường trong **/16 đến /29**. CIDR vSwitch **không được giống hệt** CIDR VPC; nó phải là **dải con thực sự**. Ví dụ:

~~~text
VPC: 10.64.0.0/16

Hợp lệ:
  vSwitch A: 10.64.0.0/24
  vSwitch B: 10.64.1.0/24
  vSwitch C: 10.64.2.0/23

Không hợp lệ:
  vSwitch X: 10.65.0.0/24     # Ngoài VPC
  vSwitch Y: 10.64.0.128/25   # Chồng lấn với vSwitch A
  vSwitch Z: 10.64.0.0/16     # Trùng nguyên CIDR VPC
~~~

**Khả năng chỉnh sửa:** Sau khi tạo vSwitch, CIDR IPv4/IPv6 của vSwitch không thể chỉnh sửa tại chỗ. VPC primary IPv4 CIDR cũng **không được chỉnh qua console**; tài liệu hiện có mô tả API **ModifyVpcAttribute** với điều kiện để mở rộng/thu hẹp primary CIDR trong phạm vi hỗ trợ. Không nên dựa vào thao tác đó như kế hoạch sửa lỗi chính. Secondary CIDR có thể mở rộng không gian địa chỉ VPC, nhưng không làm biến mất các xung đột định tuyến với mạng bên ngoài.

## 4. Hiểu chính xác “chồng lấn CIDR”

Hai CIDR **chồng lấn** khi giao của hai tập địa chỉ **khác rỗng**. Nó không đòi hỏi hai dải phải giống hệt nhau.

| Dải A | Dải B | Chồng lấn? | Vì sao? |
| --- | --- | --- | --- |
| **10.64.0.0/16** | **10.65.0.0/16** | Không | Khác octet thứ hai, hai mạng /16 độc lập |
| **10.64.0.0/16** | **10.64.128.0/17** | **Có** | Mọi IP trong /17 nằm bên trong /16 |
| **10.64.1.0/24** | **10.64.1.128/25** | **Có** | Dải /25 là một nửa của /24 |
| **10.64.1.0/25** | **10.64.1.128/25** | Không | Hai nửa liền nhau của /24, không có IP chung |
| **10.64.0.0/23** | **10.64.2.0/23** | Không | Khối đầu là .0–.1, khối sau là .2–.3 ở octet thứ ba |
| **172.16.0.0/12** | **172.17.0.0/16** | **Có** | 172.17/16 nằm bên trong 172.16–172.31/12 |
| **192.168.10.0/24** | **192.168.11.0/24** | Không | Hai /24 kề nhau và tách biệt |

### 4.1. Trực quan phân chia không gian địa chỉ

~~~text
VPC A: 10.64.0.0/16
├── 10.64.0.0/24       vSwitch web AZ A
├── 10.64.1.0/24       vSwitch web AZ B
├── 10.64.16.0/24      vSwitch app AZ A
├── 10.64.17.0/24      vSwitch app AZ B
├── 10.64.32.0/26      vSwitch data AZ A
├── 10.64.32.64/26     vSwitch data AZ B
├── 10.64.48.0/23      vSwitch pod AZ A
└── 10.64.50.0/23      vSwitch pod AZ B

VPC B: 10.65.0.0/16     # Không trùng VPC A
VPC C: 10.64.128.0/17   # Trùng VPC A, vì là dải con của A
~~~

VPC C có địa chỉ “khác tên” nhưng vẫn **xung đột** với VPC A. Vì vậy việc chỉ so sánh chuỗi CIDR, ví dụ **10.64.0.0/16 != 10.64.128.0/17**, **không đủ** để kết luận an toàn.

### 4.2. Kiểm tra bằng khoảng số hoặc thư viện IP

Ở mức thuật toán, hai CIDR A và B giao nhau khi:

\[
A_{\mathrm{start}} \le B_{\mathrm{end}}
\quad\text{và}\quad
B_{\mathrm{start}} \le A_{\mathrm{end}}
\]

Phải chuyển CIDR thành địa chỉ đầu/cuối chuẩn hóa trước khi so sánh. Các thư viện IP phổ biến có hàm kiểm tra overlap nên không cần tự tính bit cho hệ thống thật.

Ví dụ Python **chỉ để minh họa và tự chạy trong môi trường học tập**, sử dụng thư viện chuẩn **ipaddress**:

~~~python
from ipaddress import ip_network

networks = {
    "onprem": ip_network("10.0.0.0/12"),
    "shop-prod": ip_network("10.64.0.0/16"),
    "shop-dev": ip_network("10.65.0.0/16"),
    "future-dr": ip_network("10.64.128.0/17"),
}

names = list(networks)
for index, name_a in enumerate(names):
    for name_b in names[index + 1:]:
        if networks[name_a].overlaps(networks[name_b]):
            print("OVERLAP:", name_a, name_b)

vpc = ip_network("10.64.0.0/16")
vswitch = ip_network("10.64.16.0/24")
print("vSwitch thuộc VPC:", vswitch.subnet_of(vpc))
print("Hai khối xung đột:", vpc.overlaps(ip_network("10.64.128.0/17")))
~~~

Kết quả mong đợi: **shop-prod** và **future-dr** bị báo overlap; vSwitch là subnet hợp lệ của VPC. **ip_network** với chế độ strict mặc định cũng giúp phát hiện đầu vào không căn chỉnh đúng network address, thay vì lặng lẽ chấp nhận một host/prefix.

## 5. Quy trình lập kế hoạch CIDR từ toàn hệ thống

Khi triển khai dịch vụ Alibaba Cloud, nên lập kế hoạch **từ phạm vi rộng đến phạm vi hẹp**.

### Bước 1 – Kiểm kê tất cả mạng có thể kết nối

Liệt kê:

- Các VPC ở mọi account và Region có nhu cầu kết nối.
- Mạng tại văn phòng, data center, chi nhánh, mạng máy phát triển qua VPN.
- Dải trong các cloud khác và mạng đối tác qua VPN, Express Connect hoặc CEN.
- CIDR của pod và Service trong ACK, bridge Docker hoặc mạng overlay.
- Các CIDR đã được dự trữ cho backup, disaster recovery, mở rộng Region hoặc dự án tương lai.

Lập bảng inventory với owner, account, Region, dải CIDR, mục đích, trạng thái, ngày cấp phát và kết nối mong đợi. Không chỉ kiểm tra mạng đang hoạt động: cả dải **reserved** cũng phải được giữ khỏi cấp phát trùng.

### Bước 2 – Tách pool địa chỉ theo miền quản trị

Ví dụ tổ chức quyết định sử dụng **10.0.0.0/8** làm không gian private tổng. Đây là **phương án minh họa**, phải kiểm tra với mạng thực của tổ chức trước khi triển khai:

| Khối CIDR | Mục đích dự kiến | Trạng thái |
| --- | --- | --- |
| **10.0.0.0/12** | Mạng on-premises hiện có | Đã sử dụng/không cấp cho VPC |
| **10.16.0.0/12** | Dự phòng mở rộng chi nhánh | Reserved |
| **10.32.0.0/12** | Dự trữ hệ thống thứ ba | Reserved |
| **10.64.0.0/12** | Pool cho Alibaba Cloud nhiều dự án | Cấp phát có quản lý |
| **10.80.0.0/12** | Pool tương lai cho cloud khác hoặc phục hồi | Reserved |

Trong pool **10.64.0.0/12**, có thể chia VPC theo block **/16** để dễ đọc và chuẩn bị kết nối:

| VPC | Region/vai trò | CIDR | Ghi chú |
| --- | --- | --- | --- |
| **vpc-shop-prod-sg** | Singapore, shop production | **10.64.0.0/16** | Ưu tiên ổn định |
| **vpc-shop-dev-sg** | Singapore, shop development | **10.65.0.0/16** | Phân tách khỏi prod |
| **vpc-analytics-prod-sg** | Singapore, analytics production | **10.66.0.0/16** | Khác dự án |
| **vpc-shop-dr-hk** | Hong Kong, dự phòng thảm họa | **10.67.0.0/16** | Dự kiến kết nối CEN |
| **Dải 10.68.0.0/14** | Dự phòng thêm VPC | **10.68.0.0–10.71.255.255** | Chưa phân bổ |

Các CIDR trên không chồng lấn với nhau và không chồng lấn với **10.0.0.0/12**. Region minh họa bằng tên địa lý; khi tạo tài nguyên thực tế phải kiểm tra Region ID, sản phẩm, tính năng và zone có sẵn.

### Bước 3 – Chia VPC thành vSwitch theo AZ và mục đích

Một VPC thuộc **một Region**; các vSwitch thuộc các AZ trong Region đó. Dùng nhiều vSwitch ở các AZ khác nhau để thiết kế ứng dụng có khả năng chịu lỗi theo sản phẩm hỗ trợ, nhưng phải cấp **CIDR riêng** cho từng vSwitch.

Ví dụ trong **vpc-shop-prod-sg = 10.64.0.0/16**:

| vSwitch | AZ logic | CIDR | Tổng IP / có thể cấp theo quy tắc -4 | Vai trò |
| --- | --- | --- | --- | --- |
| **vsw-shop-web-a** | AZ A | **10.64.0.0/24** | 256 / 252 | ALB và thành phần front-end liên quan theo yêu cầu dịch vụ |
| **vsw-shop-web-b** | AZ B | **10.64.1.0/24** | 256 / 252 | Khả năng mở rộng/điều phối khi lỗi |
| **vsw-shop-app-a** | AZ A | **10.64.16.0/24** | 256 / 252 | ECS ứng dụng, worker |
| **vsw-shop-app-b** | AZ B | **10.64.17.0/24** | 256 / 252 | ECS ứng dụng, worker |
| **vsw-shop-db-a** | AZ A | **10.64.32.0/26** | 64 / 60 | DB và hạ tầng dữ liệu phù hợp cấu hình |
| **vsw-shop-db-b** | AZ B | **10.64.32.64/26** | 64 / 60 | Nhóm địa chỉ DB tại AZ còn lại |
| **vsw-shop-pod-a** | AZ A | **10.64.48.0/23** | 512 / 508 | Pool IP pod nếu ACK sử dụng Terway và vSwitch riêng |
| **vsw-shop-pod-b** | AZ B | **10.64.50.0/23** | 512 / 508 | Pool IP pod trong AZ B |
| **Chưa cấp phát** | Dự phòng | **10.64.64.0/18** | 16.384 tổng IP | Dành cho tăng trưởng/khả năng DR trong tương lai |

Tên **AZ A/B là nhãn logic**, không mặc định là mã zone thực tế trên Alibaba Cloud. Danh sách vSwitch là một phương án để học cách cấp phát; từng dịch vụ (RDS, ALB, ACK) có yêu cầu chọn vSwitch/AZ riêng cần kiểm tra lúc triển khai. Mỗi vùng địa chỉ đã cấp không chồng lấn với vùng khác.

### Bước 4 – Dự toán địa chỉ với khoảng tăng trưởng

Không chỉ đếm số ECS hôm nay. Có thể cần IP cho:

- ECS và **Elastic Network Interface (ENI)**, kể cả các private IP thứ cấp.
- RDS hoặc dịch vụ có endpoint/private network.
- ACK node, pod, ENI và IP trong quá trình rolling upgrade; cách tính khác nhau giữa **Terway** và **Flannel**.
- Các thành phần mạng, điểm cuối, máy vận hành, staging và tài nguyên tăng tạm thời khi scale-out.

Giả sử một AZ cần **180 địa chỉ** ở đỉnh tải và tổ chức đặt khoảng dự phòng **40%**:

\[
180 \times 1.4 = 252\ \text{địa chỉ}
\]

vSwitch **/24** còn 252 địa chỉ theo quy tắc dự trữ -4, tức **vừa chạm ngưỡng** và không còn dư cho sai số, IP đã chiếm, yêu cầu ENI hoặc thay đổi thiết kế. Chọn **/23** với **508 địa chỉ có thể cấp theo phép tính** sẽ có biên độ an toàn hơn, nếu dự báo và quy mô dự án cho phép.

Với container, phải dự toán theo **đỉnh số pod** và cách cấp IP của CNI, không chỉ theo số node. Đặt buffer riêng cho rolling update, autoscaling và giai đoạn chuyển phiên bản. Chọn vSwitch quá nhỏ tạo điểm nghẽn dù CPU còn dư.

### Bước 5 – Dự trữ dải tương lai

Dự phòng cần được ghi vào **inventory/IPAM** với owner và mục đích. Chỉ để một vùng “trống” trên sơ đồ mà không khóa quy trình cấp phát chưa đủ, vì đội khác có thể sử dụng.

Ví dụ:

- Dự trữ một số /24 tiếp theo cho app và tác vụ nền.
- Dự trữ block lớn có alignment phù hợp cho pod vSwitch ở hai AZ.
- Dành /16 chưa dùng cho Region DR và VPC mới.
- Dành dải riêng cho mạng đối tác đã có kế hoạch kết nối.

Kiểm tra chính sách và quota của Alibaba Cloud trước khi tạo quá nhiều vSwitch: một CIDR rất lớn chưa chắc mang lại hiệu quả nếu gây khó khăn khi chia nhỏ về sau.

## 6. CIDR khi kết nối VPC với mạng khác

### 6.1. Các đường kết nối cần tính trước

| Kiểu kết nối | Mục đích | Vấn đề CIDR cần xác minh |
| --- | --- | --- |
| **VPC peering** | Kết nối private giữa hai VPC được hỗ trợ | Hai phía định tuyến đến địa chỉ riêng phải có mạng đích phân biệt, không trùng |
| **Cloud Enterprise Network (CEN)** | Tổ chức kết nối nhiều VPC, Region, account hoặc mạng riêng | CIDR/vSwitch route trùng có thể bị xung đột quảng bá hoặc định tuyến |
| **VPN Gateway** | Kết nối mạng văn phòng/on-premises qua VPN | Mạng remote và local phải tránh overlap, đồng thời đúng route và chính sách tunnel |
| **Express Connect** | Kết nối private đến data center | Phải kiểm tra CIDR phía cloud, data center và chính sách route |
| **ACK Flannel/Terway** | Kết nối node, pod và Service | CIDR pod/Service/vSwitch phải phù hợp plugin, không đè lên mạng được định tuyến |
| **Môi trường multi-cloud** | Kết nối ứng dụng sang cloud khác | Không thể coi các dải RFC 1918 trong cloud khác là mặc định an toàn |

Chọn CIDR đúng **không tự tạo kết nối**. Vẫn cần cấu hình peering/CEN/VPN/Express Connect, route table, policy, security group và firewall phù hợp. Nhưng nếu CIDR trùng, việc thêm route đơn thuần thường không thể làm hai mạng cùng địa chỉ giao tiếp trực tiếp và có tính xác định.

### 6.2. Vì sao CEN gặp khó khi địa chỉ trùng?

Giả sử:

~~~text
VPC shop:       10.64.0.0/16
  vSwitch A:    10.64.1.0/24

VPC analytics:  10.65.0.0/16
  vSwitch B:    10.64.1.0/24   # Sai trong ví dụ này: nằm ngoài CIDR analytics
~~~

Ví dụ trên có **hai lỗi**: vSwitch B nằm ngoài CIDR VPC của chính nó và trùng vSwitch A. Đó là lỗi thiết kế có thể phát hiện **trước khi tạo tài nguyên**.

Xét trường hợp khác hợp lệ ở từng VPC nhưng xung đột khi kết nối:

~~~text
VPC shop:        10.64.0.0/16
  vSwitch A:     10.64.1.0/24

VPC analytics:   10.64.0.0/16
  vSwitch B:     10.64.1.0/24

Mỗi vSwitch nằm trong CIDR VPC của mình.
Nhưng các route đến 10.64.1.0/24 không phân biệt được hai đích.
~~~

Tài liệu CEN của Alibaba Cloud mô tả việc các vSwitch ở hai VPC quảng bá **cùng subnet** khiến transit router không thể quyết định đường đến VPC đích tương ứng; kết nối giữa các vSwitch xung đột có thể thất bại. Trong một số trường hợp trùng **một phần**, các subnet **không trùng** vẫn có thể giao tiếp, nhưng thiết kế nên ưu tiên **CIDR VPC độc nhất** ngay từ đầu để dễ vận hành và mở rộng.

### 6.3. Tuyến mặc định không sửa được sai lầm trùng địa chỉ

Route đến **10.64.1.0/24** nói rằng đích thuộc mạng này, không tự nói “đây là mạng shop” hay “đây là mạng analytics”. Hai host trong hai VPC cùng IP **10.64.1.10** không thể được phân biệt chỉ bằng IP đích khi đi qua cùng miền định tuyến.

**NAT** có thể được cân nhắc như một giải pháp chuyển đổi địa chỉ cho hệ thống legacy không thể đổi CIDR ngay. Tuy nhiên, NAT thêm ánh xạ, trạng thái kết nối, chi phí và độ phức tạp; cần kiểm tra đường đi hai chiều, DNS, log và các ứng dụng chứa IP tĩnh. NAT là biện pháp tình huống, không thay cho một kế hoạch CIDR không chồng lấn.

### 6.4. Hệ thống container là một nguồn overlap dễ bị bỏ sót

Trên ACK cần phân biệt:

- **VPC CIDR:** Không gian mạng nền cho vSwitch.
- **Node vSwitch:** IP của ECS node và thành phần liên quan.
- **Pod CIDR/Pod vSwitch:** Phụ thuộc CNI. Với **Flannel**, pod dùng CIDR container ảo, được định tuyến theo cơ chế Flannel; với **Terway**, pod IP lấy từ pod vSwitch và ENI theo kiến trúc của sản phẩm.
- **Service CIDR:** Cấp địa chỉ ClusterIP bên trong Kubernetes; không phải subnet vSwitch.

Ví dụ được thiết kế để **không trùng dải**:

| Thành phần | CIDR | Ghi chú |
| --- | --- | --- |
| VPC của ACK | **10.64.0.0/16** | Mạng VPC |
| Node vSwitch AZ A | **10.64.16.0/24** | Dải node |
| Node vSwitch AZ B | **10.64.17.0/24** | Dải node |
| Pod vSwitch Terway AZ A | **10.64.48.0/23** | Dải trong VPC |
| Pod vSwitch Terway AZ B | **10.64.50.0/23** | Dải trong VPC |
| Service CIDR | **172.21.0.0/20** | Không trùng VPC/pod vSwitch |
| Flannel pod CIDR (phương án thay thế Terway) | **172.20.0.0/16** | Chỉ dùng nếu chọn Flannel; không trùng VPC và service |

**Không cấu hình cùng lúc hai mô hình CNI chỉ vì bảng có cả Terway và Flannel.** Khi chọn CNI, thực hiện kế hoạch theo mô hình đó và kiểm tra yêu cầu của phiên bản ACK. CIDR pod/service của nhiều cluster và mạng on-premises phải được đối chiếu tùy kịch bản kết nối. Service CIDR và Flannel container CIDR thường **không thể thay đổi sau khi tạo cluster**, nên phải chọn trước khi triển khai.

**Tình huống thực tế:** Docker dùng bridge mặc định **172.17.0.0/16** trên ECS, trong khi một vSwitch cần truy cập có CIDR **172.17.0.0/24**. Linux có thể chọn route cục bộ qua docker0 thay vì gửi gói tin vào VPC, khiến ứng dụng mất kết nối. Giải pháp gốc là thiết kế dải Docker/container không trùng với toàn bộ mạng cần kết nối.

## 7. IP Address Manager (IPAM) và quản trị CIDR quy mô lớn

Theo tài liệu Alibaba Cloud, **IP Address Manager** hỗ trợ thiết kế pool, cấp CIDR cho VPC, dự trữ dải, quan sát mức sử dụng và phát hiện chồng lấn. Với hệ thống nhiều tài khoản/Region, IPAM giảm rủi ro các đội tự chọn trùng dải.

~~~mermaid
flowchart TB
    ROOT["IPAM"]
    ROOT --> SCOPE["Private scope: IPv4"]
    SCOPE --> POOL["Pool tổng: 10.64.0.0/12"]
    POOL --> SG["Pool Singapore"]
    POOL --> DR["Pool DR/Hong Kong"]
    SG --> P1["Cấp VPC shop-prod: 10.64.0.0/16"]
    SG --> P2["Cấp VPC shop-dev: 10.65.0.0/16"]
    DR --> P3["Cấp VPC shop-dr: 10.67.0.0/16"]
    ROOT -. "Resource discovery" .-> AUDIT["Phát hiện overlap & theo dõi sử dụng"]
~~~

### 7.1. Scope, pool, allocation và reservation

| Thành phần IPAM | Chức năng | Ví dụ |
| --- | --- | --- |
| **IPAM instance** | Nơi tổ chức quản lý IP và các Region hoạt động | Một IPAM do đội platform quản lý |
| **Private scope** | Không gian địa chỉ IPv4 riêng | Toàn bộ mạng riêng công ty dự kiến kết nối |
| **IPAM pool/sub-pool** | Phân tầng các dải dùng cấp phát | 10.64.0.0/12 → pool theo Region/dự án |
| **Allocation** | Ghi nhận dải đã cấp cho VPC hoặc mục đích khác | 10.64.0.0/16 cho shop-prod |
| **Custom allocation/reservation** | Giữ trước dải, kể cả on-premises hoặc cloud khác | 10.0.0.0/12 là mạng on-premises |
| **Resource discovery** | Nhận diện VPC/vSwitch có trong phạm vi cho phép | Tìm dải chưa quản lý hoặc chồng lấn |

IPAM có thể chia **nhiều private scope** và cho phép các scope tồn tại những CIDR giống nhau trong những trường hợp cần phân tách độc lập. Nhưng **tách scope trong IPAM không làm hai mạng trùng địa chỉ trở nên định tuyến được với nhau**. Khi dự kiến kết nối các môi trường, cần có chính sách duy nhất cho không gian địa chỉ chung.

### 7.2. Cách dùng thực tế

1. Kiểm kê CIDR đã sử dụng ở VPC, data center, cloud khác và container.
2. Tạo IPAM, chọn các Region hoạt động phù hợp.
3. Xây private scope/pool theo Region, đơn vị kinh doanh hoặc môi trường.
4. Ghi giữ các CIDR ngoài Alibaba Cloud dưới dạng custom allocation/reservation để tránh cấp trùng.
5. Cấp CIDR cho VPC **từ IPAM pool**, theo prefix và quy tắc đã duyệt.
6. Bật/thiết lập resource discovery để tìm VPC/vSwitch chưa được quản lý và theo dõi mức sử dụng.
7. Dùng quyền RAM/control policy và quy trình change request để hạn chế việc tạo VPC với CIDR tùy tiện khi tổ chức cần chuẩn hóa.

Với bài học, một bảng inventory được quản lý chặt cũng có thể minh họa nguyên tắc này; nhưng khi số account/Region tăng, IPAM giúp tự động hóa cấp phát và giảm sai sót thao tác tay. Kiểm tra tính khả dụng, quota và điều kiện sử dụng IPAM tại Region hiện hành.

### 7.3. Mẫu bảng kiểm kê địa chỉ

~~~yaml
# Bản kê khai minh họa, KHÔNG phải cấu hình IPAM API chính thức
address-plan:
  owner: team-platform
  primary-space: 10.0.0.0/8
  reservations:
    - cidr: 10.0.0.0/12
      purpose: onprem
      status: in-use
    - cidr: 10.16.0.0/12
      purpose: future-branch-offices
      status: reserved
  cloud-pool: 10.64.0.0/12
  allocations:
    - name: vpc-shop-prod-sg
      region: ap-southeast-1
      cidr: 10.64.0.0/16
      owner: team-commerce
      environment: prod
    - name: vpc-shop-dev-sg
      region: ap-southeast-1
      cidr: 10.65.0.0/16
      owner: team-commerce
      environment: dev
    - name: vpc-shop-dr-hk
      region: cn-hongkong
      cidr: 10.67.0.0/16
      owner: team-platform
      environment: dr
~~~

Để dùng trong môi trường thực tế, nên ghi thêm **account ID quản trị, nguồn phê duyệt, vùng cấp phát, trạng thái, ngày phân bổ, danh sách vSwitch, kết nối liên quan và người phụ trách**. Hạn chế đưa thông tin xác thực hoặc bí mật vào inventory.

## 8. Phát hiện overlap và thiếu dung lượng trước khi triển khai

### 8.1. Checklist kỹ thuật

Trước khi tạo VPC hoặc vSwitch:

1. **Hợp lệ:** CIDR là IPv4 network được căn chỉnh đúng prefix và thuộc dải cho phép của sản phẩm.
2. **Không chồng lấn VPC:** CIDR dự định cấp không giao với VPC khác cần kết nối hoặc dải đã reserve.
3. **Không chồng lấn với on-premises/multi-cloud:** So sánh cả VPN, Express Connect, CEN và peer dự kiến.
4. **Bao hàm:** Mỗi vSwitch nằm hoàn toàn trong primary/secondary CIDR VPC tương ứng, nhưng không trùng nguyên CIDR VPC.
5. **Không chồng lấn vSwitch:** Trong cùng VPC, mọi vSwitch có dải riêng.
6. **Đủ địa chỉ:** Tính số IP cần cấp ở đỉnh tải cộng tăng trưởng, địa chỉ hệ thống dự trữ và IP trong quá trình nâng cấp.
7. **Không trùng container:** Kiểm tra dải Flannel pod, Terway pod vSwitch, Kubernetes Service, Docker bridge.
8. **Có chủ sở hữu và reservation:** Ghi mọi dải cấp phát/dự trữ vào IPAM hoặc danh mục có quản lý.
9. **Có phương án dự phòng:** Dành block cho AZ mới, cluster mới, scale-out hoặc DR.
10. **Có khả năng xác minh:** Sau tạo, kiểm tra VPC/vSwitch details, route table, IPAM resource discovery và kết nối cần thiết.

### 8.2. Kiểm tra tự động bằng thư viện địa chỉ

Khi không có IPAM hoặc muốn kiểm tra file IaC trước khi triển khai, có thể dùng một script nhỏ để phát hiện xung đột. Đây là **mã Python minh họa**, không phải lệnh Alibaba Cloud:

~~~python
from ipaddress import ip_network

vpcs = {
    "shop-prod": "10.64.0.0/16",
    "shop-dev": "10.65.0.0/16",
    "analytics-prod": "10.66.0.0/16",
    "dr": "10.67.0.0/16",
}

vswitches = {
    "web-a": "10.64.0.0/24",
    "web-b": "10.64.1.0/24",
    "app-a": "10.64.16.0/24",
    "app-b": "10.64.17.0/24",
    "data-a": "10.64.32.0/26",
    "data-b": "10.64.32.64/26",
}

def find_overlaps(cidr_map):
    items = [(name, ip_network(cidr)) for name, cidr in cidr_map.items()]
    return [
        (name_a, name_b)
        for i, (name_a, a) in enumerate(items)
        for name_b, b in items[i + 1:]
        if a.overlaps(b)
    ]

vpc_net = ip_network(vpcs["shop-prod"])
for name, cidr in vswitches.items():
    subnet = ip_network(cidr)
    assert subnet.subnet_of(vpc_net) and subnet != vpc_net, name

assert not find_overlaps(vpcs), "VPC CIDR conflict"
assert not find_overlaps(vswitches), "vSwitch CIDR conflict"

print("CIDR plan: valid for the checked IPv4 overlap rules")
~~~

Mã chỉ kiểm tra những dải **đã khai báo**; nếu thiếu mạng on-premises, pod/service hoặc VPC ở tài khoản khác, nó không thể phát hiện xung đột với phần bị thiếu. Nó cũng chưa kiểm tra quota, giới hạn từng sản phẩm, hệ thống dự trữ, route thực tế hoặc quyền RAM. Để sử dụng như kiểm tra triển khai, cần mở rộng dữ liệu đầu vào và tích hợp quy trình quản lý địa chỉ chính thức.

### 8.3. Đo IP utilization

Một vSwitch có tổng 256 địa chỉ không có nghĩa hệ thống còn 256 IP khả dụng. Khi giám sát cần tính:

\[
\text{Tỷ lệ sử dụng} =
\frac{\text{Số IP đã cấp}}{\text{Số IP có thể cấp theo dịch vụ}} \times 100\%
\]

Ví dụ vSwitch /24 còn **252 IP khả dụng về mặt địa chỉ** sau dự trữ, đã cấp **189**:

\[
\frac{189}{252} \times 100\% = 75\%
\]

Ngưỡng cảnh báo nên phản ánh tốc độ tăng trưởng và thời gian cần để thêm vSwitch, không chỉ dựa vào phần trăm cố định. Chú ý IP được cấp cho ENI/pod vẫn có thể chiếm chỗ ngay cả khi ứng dụng không có nhiều request.

## 9. Xử lý khi phát hiện CIDR đã chồng lấn

### 9.1. Khoanh vùng xung đột

Một lỗi kết nối có thể xuất phát từ nhiều nguyên nhân. Khi nghi chồng lấn:

1. Thu thập CIDR của hai bên: VPC primary/secondary, vSwitch, on-premises, container, service network.
2. Đọc **route table** của VPC và thông tin route CEN/transit router/VPN/Express Connect (nếu có).
3. Kiểm tra CIDR giao nhau bằng phép overlap thay vì nhìn chuỗi hoặc tên tài nguyên.
4. Xem địa chỉ IP thực tế của nguồn/đích, đường đi dự kiến và security group/ACL/firewall.
5. Nếu là ACK, xem pod CIDR, service CIDR, CNI và route nội bộ của node; kiểm tra xung đột với docker0.
6. Xác định mạng nào có khả năng đổi địa chỉ và mức độ ảnh hưởng tới dữ liệu, DNS, ứng dụng và kết nối ngoài.

### 9.2. Hướng giải quyết ưu tiên

| Giải pháp | Khi nên dùng | Giới hạn/rủi ro |
| --- | --- | --- |
| **Cấp lại CIDR không trùng cho VPC mới** | Chưa triển khai hoặc chưa có dữ liệu quan trọng | Phải cập nhật IaC, route, allowlist và hồ sơ IP |
| **Tạo vSwitch mới không trùng rồi di chuyển workload** | Xung đột ở vSwitch đã có tài nguyên | Có thể cần thay ENI/IP, cấu hình ứng dụng, kế hoạch cutover và downtime |
| **Thêm secondary CIDR và tạo vSwitch mới** | VPC thiếu địa chỉ hoặc cần vùng địa chỉ thay thế không trùng | Không đổi CIDR cũ; vẫn phải di chuyển workload và kiểm tra route |
| **Điều chỉnh mạng on-premises/container** | Dải đích có thể đổi ở lớp đối tác hoặc Docker/ACK | Cần phối hợp nhiều đội, có thể ảnh hưởng endpoint đang dùng |
| **NAT chuyển đổi địa chỉ** | Hai bên legacy khó đổi CIDR trong thời gian ngắn | Tăng độ phức tạp, cần ánh xạ hai chiều và kiểm tra log/DNS |
| **Tách miền định tuyến không kết nối** | Hai môi trường thực sự độc lập vĩnh viễn | Không đáp ứng nhu cầu kết nối sau này; vẫn cần ghi ngoại lệ IPAM |

**Không xóa vSwitch đang chạy rồi tạo lại ngay.** Cần lập migration plan, backup dữ liệu, tạo tài nguyên mới, chuyển traffic có kiểm soát, xác minh IP/DNS/route và chuẩn bị rollback. Việc thêm secondary CIDR giải quyết **thiếu dung lượng**, nhưng không tự giải quyết va chạm của các mạng cũ.

### 9.3. Kế hoạch chuyển đổi mẫu

Giả sử VPC prod đang dùng **10.64.0.0/16**, VPC DR cũng dùng **10.64.0.0/16** và cần kết nối qua CEN:

1. Chọn CIDR mới không trùng, ví dụ **10.67.0.0/16**, và giữ dải này trong IPAM.
2. Tạo VPC/vSwitch mới cho DR theo dải mới; nếu sử dụng secondary CIDR trong VPC hiện hữu phải kiểm tra khả năng và giới hạn sản phẩm.
3. Chuẩn bị workload, dữ liệu sao lưu/replication, cấu hình database và endpoint DNS phù hợp.
4. Tạo kết nối CEN và route cần thiết đến dải mới; kiểm tra security group, firewall và phân quyền.
5. Kiểm thử kết nối ứng dụng, hiệu năng và khôi phục trước khi chuyển traffic.
6. Chuyển traffic theo kế hoạch, theo dõi log và lỗi; hoàn tất bàn giao và thu hồi tài nguyên cũ theo quy trình.
7. Cập nhật inventory/IPAM, sơ đồ mạng và tài liệu ứng phó sự cố.

Việc thay địa chỉ cho hệ thống production thường là thay đổi có ảnh hưởng lớn; vì vậy **ngăn overlap trước triển khai** là mục tiêu ưu tiên của bài học.

## 10. Lập kế hoạch CIDR và an toàn hệ thống

CIDR giúp phân loại mạng và xác định phạm vi route, nhưng **không thay thế an ninh mạng**.

- Dùng **security group**, network ACL và chính sách truy cập để kiểm soát luồng thực tế giữa ECS, ACK, RDS và các dịch vụ khác.
- Giới hạn quyền RAM đối với thao tác tạo VPC, vSwitch, route table, IPAM pool và kết nối CEN.
- Với VPC dùng chung, phân tách quyền quản trị mạng khỏi quyền quản trị workload.
- Ghi lại thay đổi CIDR/route trong log quản trị và sơ đồ kiến trúc.
- Dùng CloudMonitor hoặc các khả năng quan sát phù hợp để theo dõi tài nguyên và cảnh báo thiếu IP.
- Khi thiết kế đa AZ, CIDR riêng giữa các AZ là điều kiện cần để triển khai; vẫn phải cấu hình cân bằng tải, replication, backup và failover.

Không nên xem **“địa chỉ private”** là đồng nghĩa với **“tự động an toàn”**. Mọi kết nối private được cấp sai quyền vẫn có thể tạo đường truy cập không mong muốn.

### 10.1. IPv6 khi dùng dual-stack

CIDR IPv6 dùng địa chỉ **128 bit**, vì vậy không dùng công thức \(2^{32-p}\) của IPv4. Alibaba Cloud hỗ trợ IPv6 ở những VPC/vSwitch và sản phẩm tương ứng. Khi thiết kế dual-stack cần cấp phát prefix IPv6, kiểm tra giới hạn IPv6 vSwitch, rule bảo mật, DNS, kết nối upstream và các hệ thống chỉ hỗ trợ IPv4.

Alibaba Cloud dự trữ **địa chỉ IPv6 đầu tiên và chín địa chỉ cuối** của mỗi IPv6 vSwitch CIDR. Tránh áp dụng quy tắc “trừ bốn” của IPv4 cho IPv6. Để lập kế hoạch IPv6 chính xác, hãy theo tài liệu IPv6 của loại VPC và Region đang dùng.

## 11. Thực hành: thiết kế mạng cho shop trên Alibaba Cloud

**Đề bài:** Doanh nghiệp chuẩn bị đưa ứng dụng **shop** lên Alibaba Cloud, có:

- Một VPC production và một VPC development ở Singapore.
- Một VPC DR tại một Region khác và nhu cầu kết nối CEN.
- Hai AZ trong production để chạy ECS/ACK và database.
- Mạng on-premises **10.0.0.0/12** đã được sử dụng.
- ACK có nhu cầu pod networking, ứng dụng có thể mở rộng gấp đôi tải hiện tại.
- Đội platform muốn cấp phát có quản lý, giám sát địa chỉ còn trống và tránh chồng lấn.

### Nhiệm vụ A – Tính dải địa chỉ

1. Cho biết số địa chỉ lý thuyết của **/16, /23, /24, /26**.
2. Tính số IP còn lại sau quy tắc dự trữ của Alibaba Cloud ở từng vSwitch.
3. Với **180 IP** ở đỉnh tải và buffer **40%**, so sánh **/24** với **/23**.
4. Chứng minh **10.64.0.0/16** không trùng **10.65.0.0/16**, nhưng trùng **10.64.128.0/17**.

### Nhiệm vụ B – Thiết kế sơ đồ cấp phát

Đề xuất bảng có các trường:

| Trường | Ví dụ cần ghi |
| --- | --- |
| Owner/Account | team-commerce, tài khoản production |
| Region và AZ | ap-southeast-1, AZ logic A/B |
| VPC CIDR | 10.64.0.0/16 |
| vSwitch CIDR | 10.64.16.0/24 |
| Loại workload | ECS API, database, ACK node/pod |
| IP đã dùng / còn có thể cấp | Đo từ console/IPAM |
| Kết nối liên quan | CEN đến DR, VPN đến on-premises |
| Trạng thái | In use, reserved, planned |

Giải thích vì sao mỗi vSwitch nằm trong CIDR VPC, không chồng lấn và có đủ IP. Ghi riêng Service CIDR và pod CIDR nếu dùng ACK; xác nhận mô hình CNI trước khi phân bổ.

### Nhiệm vụ C – Phát hiện sai sót

Xem bốn đề xuất sau:

| Đề xuất | Hợp lệ không? | Giải thích |
| --- | --- | --- |
| VPC A 10.64.0.0/16, VPC B 10.65.0.0/16 | **Hợp lệ về overlap** | Hai mạng không giao nhau, vẫn cần kiểm tra chính sách và Region |
| vSwitch A 10.64.1.0/24, vSwitch B 10.64.1.128/25 trong cùng VPC | **Không** | B nằm trong A |
| VPC 10.64.0.0/16, vSwitch 10.64.1.0/24 | **Hợp lệ về bao hàm** | Subnet con trong VPC, cần đối chiếu các vSwitch khác |
| VPC 10.64.0.0/16, Flannel pod 10.64.200.0/24 | **Không phù hợp** | Pod CIDR Flannel chồng lấn không gian VPC |

Nếu một doanh nghiệp đã dùng **172.17.0.0/16** cho Docker, hãy đề xuất cách tránh va chạm với vSwitch dự kiến ở **172.17.0.0/24**. Nêu phương án kiểm tra trước khi sửa cấu hình.

### Nhiệm vụ D – Triển khai thử trong console, nếu có môi trường lab

1. Kiểm tra danh sách VPC/vSwitch có sẵn và đối chiếu với bảng CIDR trước khi tạo gì mới.
2. Nếu được cấp quyền, tạo IPAM pool hoặc thực hành mô phỏng bằng bảng inventory, reserve các dải on-premises.
3. Trong VPC console, chọn Region và tạo VPC/vSwitch theo dải đã kiểm tra.
4. Xem CIDR trong VPC details, hệ thống route, IP có thể cấp, và xác nhận không xuất hiện overlap.
5. Thử thêm một vSwitch CIDR **không chồng lấn** theo quy tắc; với ví dụ xung đột, phân tích lý do bằng công cụ kiểm tra mà không cần tạo tài nguyên sai.
6. Đọc kết quả trên IPAM/Resource Discovery hoặc inventory, ghi người sở hữu và dải đã cấp.
7. Thu hồi các tài nguyên thử nghiệm thuộc quyền quản lý theo quy trình; kiểm tra không để lại kết nối hoặc tài nguyên phụ.

**Tiêu chí hoàn thành:** Bảng cấp phát có owner, Region, VPC, vSwitch, pod/service, reservation và kiểm tra overlap; các phép tính địa chỉ đúng; có dự phòng cho hai AZ và tăng trưởng; giải thích được vì sao sai CIDR làm kết nối CEN/VPN/ACK thất bại.

## 12. Lỗi phổ biến và cách phòng tránh

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ kiểm tra trùng chuỗi CIDR | Không phát hiện /17 nằm trong /16 | So sánh hai **dải địa chỉ**, dùng hàm overlap |
| Cho rằng /24 luôn có 254 IP dùng được | Tính dư IP trên Alibaba Cloud | Trừ **4 địa chỉ dự trữ** ở vSwitch IPv4 và kiểm tra quota |
| Cho rằng /28 lớn hơn /24 | Chọn subnet quá nhỏ | Nhớ prefix lớn hơn thì subnet nhỏ hơn |
| Dùng một CIDR cho VPC prod và DR | Route CEN/peering xung đột khi kết nối | Cấp khối VPC độc nhất theo toàn miền dự kiến kết nối |
| Chọn CIDR VPC mà bỏ qua on-premises | VPN/Express Connect không tới được đích | Kiểm kê toàn bộ on-prem/cloud/đối tác trước khi cấp |
| vSwitch chồng lấn nhau | Không tạo được topology đúng; tuyến nội bộ mâu thuẫn | Cấp subnet riêng, kiểm tra bao hàm và overlap |
| vSwitch quá nhỏ cho ACK pods/ENIs | Không scale được dù CPU còn | Dự toán đỉnh tải, buffer, rolling update và CNI |
| Dùng Docker 172.17/16 trùng mạng đích | Route cục bộ docker0 chiếm đường đi | Tách dải Docker/container khỏi VPC và mạng connected |
| Tin rằng chỉ cần thêm secondary CIDR là hết xung đột | CIDR cũ vẫn còn và route vẫn có thể trùng | Di chuyển workload có kế hoạch, sửa route và kiểm thử |
| Tạo VPC từ account khác không qua IPAM | Dải bị cấp trùng, khó tổng hợp inventory | Dùng pool trung tâm, quy trình phê duyệt và resource discovery |
| Nhầm CIDR với bảo mật | Tưởng subnet private tự chặn toàn bộ truy cập | Bổ sung RAM, security group, ACL, policy và giám sát |
| Không dự trữ dải cho tương lai | Mở rộng vùng hoặc thêm AZ phải tái cấu trúc | Dành không gian tăng trưởng và ghi reservation từ đầu |

## 13. Câu hỏi tự kiểm tra

**1. CIDR 10.64.4.0/22 bao phủ những địa chỉ nào?**

Dải có \(2^{10} = 1.024\) IPv4, từ **10.64.4.0** đến **10.64.7.255**. Một khối /22 được căn chỉnh theo bội số 4 ở octet thứ ba.

**2. Một vSwitch /26 có bao nhiêu địa chỉ sau khi trừ hệ thống dự trữ?**

/26 có **64** địa chỉ; trừ bốn địa chỉ hệ thống của Alibaba Cloud còn **60** địa chỉ có thể cấp theo phép tính.

**3. Hai CIDR 10.64.16.0/24 và 10.64.16.128/25 có chồng lấn không?**

**Có.** Dải /25 nằm hoàn toàn trong /24, dù biểu diễn khác chuỗi ký tự.

**4. Vì sao nên cấp VPC prod 10.64.0.0/16, VPC DR 10.67.0.0/16 thay vì dùng chung 10.64.0.0/16?**

Nếu kết nối qua CEN/VPN/peering để phục hồi, hai mạng riêng biệt cần đích IP phân biệt. CIDR VPC độc nhất giúp tránh xung đột route.

**5. Có thể đổi IPv4 CIDR của một vSwitch đang chạy không?**

Không chỉnh trực tiếp CIDR của vSwitch sau khi tạo. Cần thiết kế vSwitch/dải mới và di chuyển workload theo kế hoạch.

**6. Flannel pod CIDR và Service CIDR cần chú ý gì?**

Chúng phải không giao nhau với nhau và với các CIDR mạng liên quan; Flannel pod CIDR cần không chồng lấn VPC/vSwitch và mạng được định tuyến. Tùy cấu hình ACK, các dải này có thể không đổi sau tạo cluster.

**7. IPAM có cho phép hai scope khác nhau chứa dải IP trùng nhau không?**

Có thể trong hai miền quản lý tách biệt, nhưng điều đó **không cho phép định tuyến trực tiếp** nếu về sau các mạng trùng được kết nối. Thiết kế vẫn phải dựa trên nhu cầu interconnect.

**8. Chọn subnet /24 cho 180 địa chỉ dự kiến kèm 40% buffer có an toàn không?**

180 × 1,4 = **252**, vừa đúng mức tính toán còn lại của vSwitch /24. Nên dự phòng thêm bằng /23 hoặc thiết kế mở rộng khác sau khi xét quota, ENI và workload.

## 14. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| **CIDR** | Cách ký hiệu một mạng bằng network address và số bit prefix, ví dụ 10.64.0.0/16 |
| **Prefix length** | Số bit IPv4 dùng cho phần mạng; càng lớn, subnet càng nhỏ |
| **Subnet mask** | Cách biểu diễn các bit mạng dưới dạng thập phân, ví dụ 255.255.255.0 |
| **RFC 1918** | Ba dải IPv4 private chuẩn cho mạng nội bộ |
| **VPC** | Mạng riêng ảo thuộc một Region của Alibaba Cloud |
| **vSwitch** | Phân đoạn mạng (subnet) thuộc một AZ trong VPC |
| **Overlap** | Hai dải CIDR có ít nhất một địa chỉ IP chung |
| **Secondary CIDR** | Dải địa chỉ bổ sung cho VPC nhằm mở rộng không gian cấp phát |
| **IPAM** | IP Address Manager, quản trị pool, allocation, reservation và xung đột IP |
| **ENI** | Elastic Network Interface, giao diện mạng có thể dùng địa chỉ IP riêng |
| **CEN** | Cloud Enterprise Network, hệ thống kết nối private giữa các mạng/VPC |
| **Pod CIDR** | Không gian địa chỉ dành cho pod Kubernetes theo plugin mạng |
| **Service CIDR** | Không gian địa chỉ dành cho Kubernetes Service ClusterIP |
| **Terway / Flannel** | Hai cơ chế mạng container với cách cấp IP và định tuyến khác nhau |
| **IP utilization** | Tỷ lệ địa chỉ đã dùng trong số địa chỉ có thể cấp |

## Tài liệu tham khảo chính thức

Thông số và giới hạn có thể thay đổi theo sản phẩm, Region và thời điểm. Các trang dưới đây là điểm kiểm tra khi thiết kế hoặc triển khai thật:

1. [Alibaba Cloud – Plan networks for VPC](https://www.alibabacloud.com/help/en/vpc/vpc-network-planning).
2. [Alibaba Cloud – VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch).
3. [Alibaba Cloud – VPC frequently asked questions](https://www.alibabacloud.com/help/en/vpc/frequently-asked-questions).
4. [Alibaba Cloud – IP Address Manager](https://www.alibabacloud.com/help/en/vpc/ip-address-management-ipam/).
5. [Alibaba Cloud – Address planning with IPAM](https://www.alibabacloud.com/help/en/vpc/address-planning).
6. [Alibaba Cloud – Use IPAM to plan and create a VPC](https://www.alibabacloud.com/help/en/vpc/use-ipam-to-create-a-vpc).
7. [Alibaba Cloud – Resolve overlapping vSwitch CIDR blocks in CEN](https://www.alibabacloud.com/help/en/cen/what-do-i-do-if-the-cidr-blocks-of-vswitches-overlap-with-each-other).
8. [Alibaba Cloud – Connect VPCs across different regions using CEN](https://www.alibabacloud.com/help/en/cen/getting-started/inter-region-vpc-interworking).
9. [Alibaba Cloud – Plan networks for an ACK managed cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning).

**Ghi nhớ:** Hãy chọn **CIDR không chồng lấn trong toàn bộ miền mạng sẽ kết nối**, chia thành các vSwitch đủ lớn theo AZ và workload, dự trữ dải tăng trưởng, rồi ghi nhận qua inventory hoặc IPAM. Phép tính subnet đúng từ đầu giúp xây dựng Alibaba Cloud an toàn, mở rộng được và dễ vận hành hơn.
