# Cloud Enterprise Network và Transit Router trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vai trò của **Cloud Enterprise Network (CEN)**, **Transit Router (TR)** và các kết nối mạng thành viên trong kiến trúc hybrid cloud, multi-VPC, multi-account và multi-region.
2. Phân biệt VPC attachment, Virtual Border Router (VBR), IPsec-VPN, Cloud Connect Network (CCN), Express Connect Router (ECR) và inter-region connection theo phạm vi hỗ trợ.
3. Mô tả cách dữ liệu đi qua VPC route table, TR attachment và TR route table; phân biệt **route association**, **route propagation**, **route synchronization** và **routing policy**.
4. Thiết kế mô hình hub-and-spoke, tách mạng production/development, kết nối data center và kết nối DR giữa các Region trên Alibaba Cloud.
5. Xây dựng checklist về CIDR, đường đi hai chiều, bảo mật, tính sẵn sàng, giám sát, quyền RAM và chi phí.
6. Chẩn đoán các lỗi phổ biến như CIDR chồng lấn, thiếu tuyến trả lời, sai route table, chặn security group và giới hạn băng thông liên vùng.

## 1. Bài toán: nhiều mạng riêng phải trao đổi dữ liệu

Một ứng dụng trong module **CLOUD_PROVIDERS_ALIBABA** có thể sử dụng ECS hoặc ACK chạy API, ApsaraDB RDS lưu dữ liệu, OSS lưu tệp và các dịch vụ serverless, sự kiện, giám sát. Ban đầu toàn bộ workload có thể nằm trong một VPC. Nhưng khi hệ thống mở rộng, nhóm kỹ thuật thường gặp các nhu cầu:

- Tách VPC cho **production** và **development**, đồng thời dùng chung một số dịch vụ vận hành.
- Tách tài khoản Alibaba Cloud giữa các phòng ban nhưng vẫn cho các hệ thống được phép kết nối qua IP riêng.
- Nối data center/on-premises với VPC để sử dụng dịch vụ nội bộ hoặc chuyển dần workload lên cloud.
- Kết nối VPC ở hai Region để sao chép dữ liệu, vận hành tập trung hoặc xây dựng phương án khôi phục thảm họa.
- Kiểm soát luồng mạng giữa nhiều VPC mà không tạo mạng ngang hàng riêng cho từng cặp.

Ví dụ: ba VPC cùng Region cần trao đổi có chọn lọc, một data center phải truy cập production và một VPC DR ở Region khác cần nhận dữ liệu. Khi mọi VPC tự kết nối trực tiếp từng cặp, số liên kết và tuyến định nghĩa thủ công tăng nhanh. Mô hình trung tâm định tuyến giúp giảm số đường kết nối cần quản lý và tạo nơi kiểm soát route tập trung.

**Cloud Enterprise Network (CEN)** là dịch vụ Alibaba Cloud dùng để kết nối các mạng riêng, bao gồm VPC, data center và mạng ở nhiều Region/tài khoản theo những kiểu network instance được hỗ trợ. **Transit Router (TR)** là thành phần định tuyến chính của CEN trong một Region. Để lưu lượng thực sự đi qua được, cần cấu hình cả attachment, route table, quảng bá tuyến, chính sách lọc và lớp bảo mật.

## 2. CEN và Transit Router hoạt động như thế nào?

### 2.1. Các thành phần cốt lõi

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| **CEN instance** | Không gian quản trị logic của mạng CEN | Gom các Transit Router và kết nối liên quan; một CEN instance có tối đa **một TR cho mỗi Region** |
| **Transit Router (TR)** | Trung tâm chuyển tiếp tuyến trong hoặc giữa Region | Mỗi TR thuộc một Region; có các attachment và route table |
| **Network instance attachment** | Kết nối một tài nguyên mạng vào TR | Ví dụ VPC, VBR, ECR, CCN hoặc IPsec-VPN tùy phiên bản và Region |
| **Inter-region connection** | Liên kết hai Transit Router ở hai Region khác nhau | Phải cấu hình kết nối liên vùng, route và băng thông/thanh toán phù hợp |
| **TR route table** | Bảng tra cứu next hop cho gói tin đi vào qua attachment | Có bảng hệ thống và, với Enterprise Edition, bảng custom |
| **VPC route table** | Chọn nơi gửi gói IP ra khỏi vSwitch/VPC | Cần đường tới TR hoặc ENI liên quan nếu muốn đi tới mạng ngoài VPC |
| **Routing policy** | Lọc/điều chỉnh việc quảng bá tuyến | Không thay thế security group hoặc kiểm soát ứng dụng |
| **Network Intelligence Service (NIS)** | Phân tích đường đi theo cấu hình mạng | Hỗ trợ chẩn đoán, nhưng không thay kiểm thử gửi gói dữ liệu thật |

### 2.2. Sơ đồ hub-and-spoke một Region

~~~mermaid
flowchart TB
    subgraph SG["Region Singapore"]
      CEN["CEN instance"]
      TRSG["Transit Router Enterprise Edition"]
      CEN --- TRSG
      SHOP["VPC shop-prod\n10.64.0.0/16"]
      DEV["VPC shop-dev\n10.65.0.0/16"]
      SHARED["VPC platform-shared\n10.66.0.0/16"]
      SHOP -- "VPC attachment" --> TRSG
      DEV -- "VPC attachment" --> TRSG
      SHARED -- "VPC attachment" --> TRSG
    end
    IDC["Data center\n10.0.0.0/12"]
    IDC -- "Express Connect + VBR\nhoặc IPsec-VPN" --> TRSG
~~~

Các attachment là các **điểm nối** đến Transit Router. TR nhận gói từ attachment nguồn, tra route table có liên kết với attachment đó, rồi chuyển gói đến attachment đích. Như vậy ta có thể chủ động cho production truy cập platform nhưng không cho development kết nối thẳng production.

**Có attachment chưa đồng nghĩa đã thông mạng.** Vẫn phải có tuyến từ VPC nguồn tới TR, tuyến trên TR tới mạng đích, tuyến chiều về và các rule bảo mật cho phép.

### 2.3. Transit Router Enterprise Edition và Basic Edition

Alibaba Cloud có hai phiên bản Transit Router:

| Tiêu chí | **Enterprise Edition** | **Basic Edition** |
| --- | --- | --- |
| Trạng thái | Phiên bản được khuyến nghị cho thiết kế mới | Phiên bản cũ, chỉ còn được tạo tại phạm vi Region CCN được hỗ trợ |
| TR route table | Bảng hệ thống và **custom route tables** | Bảng hệ thống, không hỗ trợ custom route table như Enterprise |
| Route propagation | Học route qua cấu hình propagation giữa attachment và route table | Mô hình cũ, hạn chế hơn |
| Điều khiển phân đoạn mạng | Có association, propagation, custom routes và routing policy phù hợp | Ít lựa chọn phân tách linh hoạt hơn |
| VPC connection | Có quy tắc vSwitch/AZ và ENI dành cho attachment | Cách kết nối và hạn chế khác phiên bản mới |
| IPsec-VPN attachment trực tiếp | Được hỗ trợ ở Region tương ứng | Không được hỗ trợ |
| Liên vùng | Có thể dùng bandwidth plan hoặc pay-by-data-transfer theo điều kiện | Có giới hạn về chế độ cấp băng thông |

Theo tài liệu CEN cập nhật năm 2026, **Enterprise Edition** là lựa chọn mặc định phù hợp cho kiến trúc mới. Khi bảo trì hệ thống cũ, hãy xác minh edition của từng TR trước khi dùng hướng dẫn có custom route table, propagation hay VPN attachment.

## 3. Những mạng nào có thể kết nối với TR?

### 3.1. VPC connection

Một **VPC attachment** kết nối VPC với TR trong cùng Region. Ví dụ VPC có ECS chạy API và VPC khác chứa dịch vụ dùng chung; mỗi VPC có attachment đến cùng TR.

Với **Enterprise Edition**, Alibaba Cloud tạo một **Elastic Network Interface (ENI)** trên mỗi vSwitch được chọn để kết nối VPC; mỗi ENI chiếm một IP riêng. Ở Region có nhiều Availability Zone được hỗ trợ cho loại TR này, tạo VPC connection thường cần **ít nhất hai vSwitch ở hai AZ khác nhau**; Region chỉ có một AZ yêu cầu ít nhất một vSwitch. Cần:

1. Kiểm tra Region và các AZ/vSwitch được TR hỗ trợ.
2. Đảm bảo các vSwitch đã chọn còn IP để TR tạo ENI.
3. Chọn vSwitch ở AZ phù hợp với workload để tránh vòng qua ENI ở AZ khác và giảm độ trễ.
4. Kiểm tra các route tự thêm vào VPC; cấu hình mặc định có thể tạo các tuyến RFC 1918 rộng.
5. Đọc lại cấu hình VPC attachment, bảng route TR và bảng route VPC sau khi kết nối.

**Ví dụ:** VPC shop 10.64.0.0/16 ở Singapore có hai vSwitch 10.64.0.0/24 (AZ A) và 10.64.1.0/24 (AZ B). Khi gắn vào TR Enterprise Edition, cần bảo đảm cả hai vSwitch có IP trống cho các ENI của attachment, bên cạnh IP cho ECS/RDS/ACK.

### 3.2. VBR và Express Connect

**Express Connect** cung cấp kết nối riêng giữa data center và hạ tầng Alibaba Cloud theo phạm vi sản phẩm. Ở phía cloud, **Virtual Border Router (VBR)** là thực thể mạng liên quan tới đường kết nối chuyên dụng; có thể attach VBR vào TR.

~~~mermaid
flowchart LR
    DC["On-premises data center"] --> CE["Thiết bị mạng khách hàng"]
    CE --> EC["Express Connect circuit"]
    EC --> VBR["Virtual Border Router"]
    VBR --> TR["Transit Router"]
    TR --> VPCA["VPC production"]
    TR --> VPCB["VPC shared"]
~~~

Các phần cần xác minh:

- Đường truyền vật lý, thiết bị khách hàng và VBR hoạt động.
- CIDR mạng data center không chồng lấn VPC hoặc mạng cần định tuyến.
- BGP/static route trên đường kết nối và route table TR được cấu hình đúng.
- Có tuyến chiều về từ VPC tới data center.
- Có quyền kết nối đúng account nếu VBR và TR khác tài khoản.

Kết nối riêng **không mặc nhiên mã hóa toàn bộ payload ứng dụng**. Dữ liệu nhạy cảm có thể vẫn cần TLS hoặc cơ chế mã hóa đầu cuối tương ứng với yêu cầu tổ chức.

### 3.3. IPsec-VPN attachment

**IPsec-VPN** giúp nối data center hoặc mạng ngoài cloud với TR qua đường hầm được mã hóa. Với thiết kế CEN mới, có thể gắn IPsec-VPN connection trực tiếp vào **Enterprise Edition Transit Router** khi sản phẩm/Region hỗ trợ.

Những thành phần thường cần:

1. **Customer Gateway** thể hiện thiết bị/đầu cuối phía khách hàng.
2. **IPsec connection**, thông số IKE/IPsec và thông tin peer hai phía.
3. **Transit Router attachment** đến IPsec connection.
4. Đường định tuyến từ data center tới VPC và đường về từ VPC tới data center.
5. Security group, ACL, firewall và kiểm tra truy cập tới dịch vụ đích.

Theo tài liệu Alibaba Cloud, kết nối IPsec mới từ **26/11/2024** mặc định sử dụng thiết kế **dual-tunnel**. Điều này tăng tính sẵn sàng ở lớp VPN, nhưng vẫn phải cấu hình thiết bị phía khách hàng, route và thực hiện failover test. Không nên mặc định hai tunnel hoạt động chính xác nếu chưa kiểm chứng.

**Chú ý:** VPN attachment trực tiếp vào Transit Router có điều kiện Region/edition và chính sách route riêng. Khi cần kết nối site-to-site qua VPN Gateway tới VPC rồi tới TR, đó là một topology khác, cần xác nhận route/NAT và cách tính phí.

### 3.4. CCN và ECR

- **Cloud Connect Network (CCN)** xuất hiện trong các tình huống dùng mạng của **Smart Access Gateway** hoặc một số thiết kế mạng doanh nghiệp hiện hữu; có thể kết nối CCN vào TR ở Region phù hợp.
- **Express Connect Router (ECR)** giúp tổ chức kết nối Express Connect trong các cấu hình được hỗ trợ; attachment ECR có đặc điểm route và hỗ trợ khác VBR.

Không thay thế VBR bằng ECR hoặc CCN bằng IPsec-VPN chỉ vì chúng cùng xuất hiện trên màn hình CEN. Luôn xác minh topology on-premises, loại TR, vùng hỗ trợ, route source và quyền account.

### 3.5. Liên vùng giữa hai Transit Router

Khi VPC ở hai Region cần kết nối riêng:

1. Tạo hoặc xác định **TR ở mỗi Region** trong cùng CEN instance.
2. Attach VPC/nguồn dữ liệu vào TR tương ứng.
3. Tạo **inter-region connection** giữa hai TR.
4. Chọn chế độ băng thông và giới hạn phù hợp, cấu hình route association/propagation/synchronization.
5. Kiểm thử hai chiều và theo dõi sử dụng băng thông, độ trễ, lỗi.

~~~mermaid
flowchart LR
    subgraph SG["Region Singapore"]
        SHOP["VPC shop-prod\n10.64.0.0/16"] --> TRSG["TR Singapore"]
        SHARED["VPC shared\n10.66.0.0/16"] --> TRSG
    end
    TRSG -- "Inter-region connection\nBandwidth / CDT" --> TRHK["TR Hong Kong"]
    subgraph HK["Region Hong Kong"]
        TRHK --> DR["VPC DR\n10.67.0.0/16"]
    end
~~~

Liên vùng **không tự đồng bộ dữ liệu hoặc chuyển ứng dụng sang DR**. Nó chỉ cung cấp đường kết nối mạng; RDS replication, sao lưu, DNS/failover và quy trình khôi phục vẫn phải được thiết kế và thử nghiệm riêng.

## 4. Luồng một gói tin qua Transit Router

Giả sử:

- VPC **shop-prod = 10.64.0.0/16** chứa ECS **10.64.16.10**.
- VPC **platform-shared = 10.66.0.0/16** chứa dịch vụ log **10.66.20.20**.
- Cả hai VPC được attach vào Enterprise Edition TR Singapore.

Đường đi được kỳ vọng:

~~~mermaid
flowchart LR
    SRC["ECS 10.64.16.10"] --> VRT["Route table vSwitch/VPC nguồn"]
    VRT --> ATTA["VPC attachment shop"]
    ATTA --> TRT["TR route table gắn với attachment shop"]
    TRT --> ATTB["VPC attachment shared"]
    ATTB --> DRT["Route table phía VPC shared"]
    DRT --> DST["Service 10.66.20.20"]
    DST -. "Cần tuyến chiều về tương ứng" .-> SRC
~~~

1. **VPC nguồn:** ECS gửi gói tới 10.66.20.20, không thuộc CIDR local. Bảng route VPC chọn next hop tới TR/attachment.
2. **TR:** Dựa vào **route table được association với attachment nguồn**, TR tra đích 10.66.0.0/16 và chọn attachment của VPC shared.
3. **VPC đích:** Gói được chuyển vào VPC shared tới dịch vụ đích theo route nội bộ.
4. **Chiều về:** Dịch vụ shared trả gói tới 10.64.16.10. Các bảng route phía shared và TR phải có tuyến dẫn về shop.
5. **Bảo mật:** Security group, network ACL, firewall/OS và chính sách ứng dụng cần cho phép đúng luồng. Route đúng chỉ chứng minh có đường chuyển tiếp dự kiến, chưa chứng minh cổng ứng dụng được phép hoặc ứng dụng hoạt động.

**Điểm cần kiểm tra:** Hai bảng route được tham gia là **VPC route table** và **TR route table**. Chúng có chức năng khác nhau; cấu hình một nơi không bảo đảm nơi còn lại đã đúng.

## 5. Bốn khái niệm route thường bị nhầm

### 5.1. Route association: attachment dùng bảng nào để chuyển tiếp?

**Association** nối một network instance attachment với **một TR route table dùng để tra cứu khi traffic đi vào TR qua attachment đó**. Với Enterprise Edition, có thể dùng route table hệ thống hoặc tạo custom route table.

Ví dụ attachment shop-prod được liên kết với bảng **rt-prod**. Khi gói từ shop-prod tới TR, TR sẽ tra **rt-prod**, không tra mặc định mọi bảng cùng lúc.

Thay bảng association có thể làm traffic đổi tuyến ngay. Nếu bật route synchronization, việc đổi association còn có thể **rút các route đã đồng bộ vào VPC** rồi đồng bộ route từ bảng mới, gây gián đoạn. Phải xem đầy đủ tuyến trước khi sửa.

### 5.2. Route propagation: TR học tuyến từ đâu?

**Propagation** là thao tác cho một TR route table **học/nhận route từ một attachment**. Các nguồn có khả năng quảng bá tuyến khác nhau:

| Attachment | Route được học theo thiết kế mặc định hoặc khi cấu hình |
| --- | --- |
| **VPC** | Các **system routes** của VPC; custom route trong system route table có thể cần publish riêng, custom route từ custom VPC route table không tự publish như system route |
| **VBR** | Một số static routes của VBR có next hop là Express Connect và route BGP |
| **ECR** | Các route mà next hop là VBR theo loại kết nối |
| **IPsec-VPN** | Route đích và route BGP của IPsec connection |
| **Inter-region connection** | Route của TR phía đối diện theo điều kiện route synchronization/propagation |

Nhờ propagation, rt-prod có thể học route **10.66.0.0/16** từ VPC shared, thay vì người vận hành thêm static route cho từng subnet. Nếu tắt propagation, route đã học theo quan hệ này có thể bị **rút khỏi bảng**, làm lưu lượng mất đường đi.

### 5.3. Route synchronization: đẩy tuyến từ TR về network instance

**Route synchronization** liên quan tới việc đưa các route trong TR route table được association trở lại các route table của network instance được hỗ trợ. Nó khác chiều với route propagation ở trên.

- **Propagation:** network instance → TR route table.
- **Synchronization:** TR route table → route table phía VPC/VBR/IPsec hoặc TR bên kia tùy loại attachment và cách hỗ trợ.

Không phải attachment nào cũng có cùng phương thức bật route synchronization. Với VPC connection, giao diện hỗ trợ các tùy chọn liên quan trực tiếp trong phần attachment; với inter-region connection, cấu hình ở phần connection chi tiết. Kiểm tra trạng thái thực tế, thay vì chỉ tin rằng route đã xuất hiện trên một phía thì chắc chắn phía còn lại cũng biết.

**Ví dụ:** TR đã học route 10.67.0.0/16 đến Region DR. Nếu VPC shop chưa có route tới TR cho 10.67.0.0/16 (hoặc một prefix bao phủ phù hợp), packet từ shop vẫn không vào TR. Route synchronization hoặc một tuyến VPC được thêm thủ công có thể giải quyết tùy thiết kế.

### 5.4. Routing policy: cho phép tuyến nào được quảng bá?

**Routing policy** có thể lọc route theo prefix/nguồn/thuộc tính và sửa các thuộc tính định tuyến theo tính năng được hỗ trợ. Dùng routing policy để:

- Tránh quảng bá route môi trường dev sang prod.
- Chỉ cho phép quảng bá mạng production được phê duyệt sang data center.
- Ngăn xuất hiện route không mong muốn qua inter-region connection.
- Điều chỉnh ưu tiên route trong topology có nhiều đường.

Routing policy làm việc ở **mặt phẳng điều khiển định tuyến**; nó không thay thế các chính sách chặn packet như security group, ACL hoặc firewall.

### 5.5. Bảng so sánh ngắn

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Association** | Gói vào TR từ attachment này tra bảng nào? | shop attachment → rt-prod |
| **Propagation** | Bảng này học prefix của attachment nào? | rt-prod học 10.66.0.0/16 từ shared |
| **Synchronization** | Route trên TR có được đẩy về network instance? | route DR được đồng bộ vào bảng của VPC shop |
| **Static/custom route** | Có cần nhập đích và next hop thủ công? | rt-prod có 10.67.0.0/16 → inter-region attachment |
| **Routing policy** | Route nào được phép quảng bá, với thuộc tính gì? | chặn 10.65.0.0/16 của dev đến prod |

## 6. Lưu ý về route tự động khi tạo VPC attachment

Trong giao diện tạo VPC connection cho Enterprise Edition TR, Alibaba Cloud có các lựa chọn nâng cao thường **được bật mặc định**, gồm:

1. Associate với **default TR route table**.
2. Propagate system routes của VPC vào **default TR route table**.
3. Tự tạo các tuyến trỏ tới TR trong route table của VPC.

Tùy chọn thứ ba có thể thêm ba prefix **10.0.0.0/8**, **172.16.0.0/12**, **192.168.0.0/16** vào các route table VPC với next hop là TR. Đây là **ba route rất rộng**, bao phủ phần lớn không gian IPv4 private. Chúng giúp lưu lượng private có đường vào TR, nhưng cũng có thể ảnh hưởng tới topology đã có hoặc làm traffic đi vào TR ngoài chủ đích.

Khi VPC đã có route trùng/chồng lấn ở các prefix này, console có thể dừng quảng bá route tự động và yêu cầu người vận hành tự thêm tuyến. Không nên giả định auto route luôn được cài.

**Khuyến nghị:** Với hệ thống yêu cầu tách mạng chặt, hãy xem trước ba checkbox, chọn route table theo thiết kế, cân nhắc static route đích cụ thể và kiểm tra bằng **Route Entry** sau khi attach. Việc thay đổi route production nên diễn ra theo quy trình change management có kiểm thử.

## 7. Thiết kế phân đoạn mạng với custom TR route tables

Enterprise Edition cho phép tạo **custom route tables** để kiểm soát forwarding. Đây là cách phổ biến để triển khai mô hình hub-and-spoke có phân đoạn.

### 7.1. Ví dụ mạng của công ty thương mại điện tử

| Mạng | CIDR | Mục đích | Được phép kết nối |
| --- | --- | --- | --- |
| **VPC shop-prod** | 10.64.0.0/16 | API/DB production | shared, IDC cần thiết, DR |
| **VPC shop-dev** | 10.65.0.0/16 | Development và testing | shared, không vào production |
| **VPC platform-shared** | 10.66.0.0/16 | DNS/log/monitoring có kiểm soát | prod, dev, IDC tùy nhu cầu |
| **On-premises IDC** | 10.0.0.0/12 | Hệ thống kế thừa | prod và shared theo policy |
| **VPC DR** | 10.67.0.0/16 | Sao lưu/khôi phục liên vùng | prod và một số hệ thống platform |

Mọi CIDR trong bảng **không chồng lấn**. Nếu on-premises đang dùng dải 10.64.0.0/16 thì phải cấp lại trước khi kết nối; việc có CEN không giải quyết định tuyến khi địa chỉ đích giống nhau.

### 7.2. Gợi ý bảng định tuyến TR

Để thể hiện yêu cầu “dev chỉ vào shared, prod vào shared/IDC/DR”, tạo các route table như sau:

| TR route table | Attachment association | Những prefix cần có trong bảng để đáp ứng luồng dự kiến |
| --- | --- | --- |
| **rt-prod** | VPC shop-prod | 10.66.0.0/16 → shared; 10.0.0.0/12 → IDC; 10.67.0.0/16 → DR |
| **rt-dev** | VPC shop-dev | 10.66.0.0/16 → shared; **không có** route tới 10.64.0.0/16 |
| **rt-shared** | VPC platform-shared | 10.64.0.0/16 → prod; 10.65.0.0/16 → dev; 10.0.0.0/12 → IDC nếu cần |
| **rt-idc** | VBR/IPsec connection từ IDC | 10.64.0.0/16 → prod; 10.66.0.0/16 → shared; **không có** route tới dev |
| **rt-dr** (tại TR Region DR) | DR VPC | 10.64.0.0/16 → inter-region connection về Singapore; route cần thiết khác theo policy |

Lưu ý đây là **ma trận tuyến mong muốn**, không phải cấu hình đã hoàn chỉnh. Cần triển khai đủ propagation/association/synchronization ở **cả hai TR**, định nghĩa đường trả lời và lọc route quảng bá. Nếu dùng dynamic route, bảo đảm table chỉ học các prefix cho phép. Nếu dùng static route, phải bảo trì theo vòng đời. Một mạng shared có khả năng forward trung gian cần được kiểm soát để tránh vô tình mở đường giữa prod và dev.

### 7.3. Vì sao phân đoạn không thể chỉ kiểm tra một chiều?

Giả sử dev có route đến shared, nhưng shared không có route trả về dev. Kết quả là SYN từ 10.65.20.10 có thể đến 10.66.20.20, nhưng phản hồi TCP không quay về nguồn. Tương tự, một mạng có thể route được nhưng bị firewall từ chối cổng 443.

Để kết luận một luồng **A → B** hoạt động, hãy kiểm tra:

1. Route từ A đến B ở bảng VPC/IDC nguồn.
2. Association của attachment A với TR route table.
3. Route trong bảng TR tới attachment B.
4. Route từ B về A ở VPC/IDC đích và các bảng TR tương ứng.
5. Bảo mật hai chiều của flow và ứng dụng thực sự lắng nghe ở đích.
6. Nếu qua Region, route và trạng thái inter-region connection ở cả hai TR, băng thông và policy.

## 8. Kết nối nhiều Region và thiết kế DR

### 8.1. Topology hai Region

~~~mermaid
flowchart LR
    subgraph A["Singapore"]
      AP["VPC prod 10.64.0.0/16"] --> TRA["TR SG"]
    end
    TRA -- "Inter-region connection" --> TRB["TR HK"]
    subgraph B["Hong Kong"]
      TRB --> DR["VPC DR 10.67.0.0/16"]
    end
    TRA -. "Routing policy / bandwidth" .-> TRB
~~~

Các bước về mặt thiết kế:

1. Lập bảng IP toàn bộ mạng và bảo đảm **không overlap**.
2. Xác định Region hỗ trợ Enterprise TR, số AZ khả dụng và yêu cầu dữ liệu.
3. Attach VPC prod vào TR Singapore, VPC DR vào TR Hong Kong.
4. Tạo inter-region connection giữa hai TR.
5. Chọn chế độ băng thông/billing; đặt giới hạn phù hợp với RPO/RTO và tốc độ replication dự kiến.
6. Cấu hình route theo từng chiều, đặc biệt đường trả về, và giới hạn prefix được quảng bá.
7. Kiểm tra tác động của route trong mỗi VPC, security group, DNS và firewall.
8. Thử ứng dụng thực tế; đưa hoạt động kiểm tra đường truyền vào runbook DR.

### 8.2. Hai chế độ cấp băng thông liên vùng

| Chế độ | Cách tính/kiểm soát | Phù hợp khi |
| --- | --- | --- |
| **Allocate from bandwidth plan** | Mua bandwidth plan rồi phân băng thông cho kết nối liên vùng; chi phí theo gói và thời gian thuê | Dịch vụ ổn định lâu dài, nhu cầu peak tương đối dự đoán được |
| **Pay-by-data-transfer** | Tính chi phí theo dữ liệu truyền giữa Region qua **Cloud Data Transfer (CDT)**; có ngưỡng giới hạn bandwidth | Lưu lượng biến động, thử nghiệm, tạm thời hoặc không muốn đặt gói cố định |

**Enterprise Edition** hỗ trợ cả hai chế độ trong phạm vi điều kiện/quota; **Basic Edition** có giới hạn khác. Giá, giới hạn Mbps, khả năng cấp quota và tuyến Gold/Platinum có thể khác Region, thời điểm và loại connection. Không lấy một con số bandwidth cố định làm chuẩn cho mọi cặp Region.

**Bài toán minh họa:** Cần gửi 500 GB log/backup giữa hai Region mỗi tháng. Số byte trung bình không nói lên băng thông **đỉnh**; nếu hệ thống chuyển 250 GB trong một giờ sau sự cố, phải tính throughput tại thời điểm đó. Khi đánh giá phương án, đo cả dữ liệu thực tế, lượng retransmission, băng thông đỉnh và chi phí theo cơ chế đang sử dụng.

### 8.3. Kết nối mạng không đồng nghĩa sẵn sàng cao ở tầng ứng dụng

Một hệ thống có CEN inter-region connection vẫn có thể không phục hồi được nếu:

- DB không có replication/backup đúng chính sách.
- DNS hoặc endpoint ứng dụng chưa chuyển sang Region DR.
- Security group ở DR chưa cho phép luồng dịch vụ.
- Ứng dụng dựa vào IP cố định ở Region cũ.
- Dung lượng ECS/ACK/RDS tại DR không đủ và quota chưa được chuẩn bị.
- Tuyến DR chưa được phép học hoặc quảng bá sang môi trường production.

**RPO** (mức mất dữ liệu tối đa cho phép) và **RTO** (thời gian phục hồi tối đa cho phép) phải được đặt theo nghiệp vụ, rồi thử nghiệm để xác minh. CEN là một phần của thiết kế DR, không tự đáp ứng RPO/RTO.

## 9. Kết nối nhiều tài khoản và mạng on-premises

### 9.1. Cross-account attachment

Trong doanh nghiệp, account của mạng trung tâm có thể khác account sở hữu VPC sản xuất. Khi attach resource **khác tài khoản**, người sở hữu tài nguyên phải cấp quyền cho tài khoản/TR tương ứng theo quy trình **cross-account authorization**.

Các điểm cần chuẩn bị:

- ID của tài khoản CEN/TR và tài khoản sở hữu VPC/VBR.
- RAM authorization, service-linked role hoặc quyền theo hướng dẫn của loại network instance.
- Thỏa thuận ai thanh toán **connection fee / data processing fee** khi công cụ cho phép chọn billing owner.
- Người chịu trách nhiệm cập nhật route table, security group và giám sát hai phía.

**Không chia sẻ AccessKey** để thay thế quy trình cross-account authorization; dùng role/ủy quyền chính thức và nguyên tắc quyền tối thiểu.

### 9.2. Hybrid bằng VPN hay Express Connect?

| Tiêu chí | **IPsec-VPN qua Internet** | **Express Connect + VBR** |
| --- | --- | --- |
| Kết nối đến cloud | Đường hầm IPsec qua mạng công cộng | Đường kết nối riêng theo sản phẩm và hạ tầng được hỗ trợ |
| Bảo mật đường truyền | IPsec mã hóa tunnel nếu cấu hình đúng | Kết nối riêng không mặc nhiên là mã hóa đầu cuối |
| Độ trễ / ổn định | Phụ thuộc tuyến Internet và băng thông hai đầu | Phụ thuộc đường chuyên dụng, thiết bị, nhà cung cấp và topology |
| Phù hợp | Lab, kết nối chi nhánh, nhu cầu linh hoạt hoặc dự phòng | Data center chính, kết nối lâu dài, nhu cầu SLA/throughput riêng |
| Thành phần CEN | IPsec connection attachment trên Enterprise TR hỗ trợ | VBR attachment (và đường chuyên dụng) |
| Vận hành | Quản lý tunnel, cấu hình IKE/IPsec, BGP/static route, khóa | Quản lý VBR, mạch kết nối, BGP/static route, thiết bị mạng |

Nhiều tổ chức dùng cả hai để dự phòng, nhưng cần kiểm tra route preference, BGP policy, tránh **asymmetric routing** qua thiết bị kiểm tra trạng thái và diễn tập failover. Hai đường truyền không bảo đảm HA nếu chúng dùng chung điểm lỗi vật lý hoặc quy tắc chuyển tuyến sai.

### 9.3. Bảo mật mạng hybrid

Vì CEN định tuyến trong hạ tầng riêng, không nên mặc định dữ liệu đã được mã hóa ở tầng ứng dụng. Trong thiết kế có dữ liệu quan trọng:

- Dùng **TLS/mTLS** hoặc mã hóa phù hợp cho dữ liệu khi truyền, kể cả trên kết nối chuyên dụng.
- Chỉ quảng bá các CIDR cần kết nối; tránh quảng bá toàn bộ không gian private không cần thiết.
- Phân đoạn network bằng custom TR tables, routing policies và firewall/security group.
- Kiểm soát IAM/RAM với tài nguyên CEN, TR, attachment, route table, VPN/VBR.
- Theo dõi thay đổi định tuyến và cấu hình bằng log kiểm toán phù hợp.
- Tách network ownership của team platform khỏi quyền quản trị ECS, RDS và ứng dụng.

## 10. Chi phí, giám sát và năng lực mở rộng

### 10.1. Các nhóm phí có thể phát sinh

Theo mô hình tính phí CEN hiện hành trên Alibaba Cloud, các nhóm chi phí chính của **Enterprise Edition TR** gồm:

| Nhóm phí | Đối tượng | Cách hình dung |
| --- | --- | --- |
| **Connection fee** | Attachment nội Region như VPC, VBR, VPN, ECR theo điều kiện sản phẩm | Đơn giá × số attachment × thời gian kết nối |
| **Traffic processing fee** | Lưu lượng inbound vào TR từ network instances được tính phí | Đơn giá theo GB × lượng traffic tính phí |
| **Inter-region bandwidth/data transfer fee** | Lưu lượng kết nối giữa hai Region | Thuê bandwidth plan hoặc theo GB dữ liệu qua CDT tùy chế độ |
| **Phí của dịch vụ liên quan** | VPN Gateway, Express Connect circuit, ECS, EIP, monitoring... | Tính riêng theo từng sản phẩm và cấu hình |

**Ví dụ tính toán giả định (không phải bảng giá Alibaba Cloud):**

- Có 3 VPC attachments cùng một Region trong 30 ngày.
- Đơn giá minh họa connection là **0,01 USD/attachment/giờ**.
- Chi phí connection tham khảo: \(3 \times 30 \times 24 \times 0,01 = 21,60\) USD.
- Nếu 200 GB traffic được tính phí xử lý với đơn giá giả định **0,02 USD/GB**, phí traffic minh họa là **4 USD**.
- Tổng hai khoản minh họa **25,60 USD**, **chưa gồm** liên vùng, dịch vụ khác, thuế, ưu đãi và các hạng mục tính phí thực tế.

Chỉ dùng phép tính này để hiểu cấu trúc hóa đơn; trước triển khai hãy đối chiếu **Billing Overview**, calculator và cặp Region đang sử dụng.

### 10.2. Điều gì làm chi phí tăng?

- Duy trì nhiều attachment không còn sử dụng.
- Gửi lượng lớn dữ liệu giữa Region hoặc đi qua TR nhiều lần do topology không hợp lý.
- Replication, backup, log forwarding hoặc đồng bộ DB liên tục sang Region khác.
- Chọn băng thông plan lớn hơn mức cần thiết hoặc dùng pay-by-data-transfer khi pattern lưu lượng không phù hợp.
- Có nhiều lớp VPN/Express Connect hoặc thành phần trung gian cùng phát sinh phí.

Gắn tag cho các tài nguyên CEN/connection có hỗ trợ, phân bổ theo **project/owner/costcenter**, đặt budget và cảnh báo. Cần theo dõi traffic thực tế để tối ưu, vì CIDR và route không phản ánh lượng GB đã truyền.

### 10.3. Giám sát đường liên kết

Các tín hiệu nên quan sát:

1. Trạng thái **Transit Router** và từng network attachment.
2. Số lượng route được học/đồng bộ, route conflict và thay đổi route bất thường.
3. Băng thông sử dụng, throughput, độ trễ và packet loss liên Region.
4. Trạng thái VPN tunnels, BGP sessions hoặc mạch Express Connect.
5. Độ trễ ứng dụng, lỗi kết nối tới DB/API và thời gian xử lý của dịch vụ.
6. Chi phí theo attachment/connection và data transfer.

Tùy loại dịch vụ, dùng **CloudMonitor**, khả năng giám sát CEN và **NIS** cho chẩn đoán mạng. Thiết lập cảnh báo có người nhận và một runbook xác định chủ sở hữu từng liên kết.

### 10.4. Path analysis và kiểm thử thực tế

**NIS Path Analysis** có thể đánh giá đường đi giữa nguồn và đích dựa trên trạng thái và cấu hình mạng, bao gồm route, security group, network ACL và tài nguyên chuyển tiếp.

Đặc điểm quan trọng: **Path Analysis không gửi traffic thật và không kiểm tra data plane**. Sau khi kết quả cấu hình cho thấy đường đi hợp lệ, vẫn cần kiểm thử:

- Từ máy nguồn truy cập đúng hostname/IP và cổng TCP/UDP ứng dụng.
- Thử cả chiều đi và chiều về, nhất là data center, VPN, DR.
- Xác minh DNS trả về endpoint có thể tới được.
- Kiểm tra ứng dụng hoặc database có thực sự xử lý request.
- Khi có thay đổi route/băng thông, đo lại latency và throughput ở tải phù hợp.

## 11. Quy trình triển khai CEN có kiểm soát

Quy trình sau phù hợp cho một bài lab hoặc một đợt triển khai có phê duyệt:

### Bước 1 – Thu thập yêu cầu

Liệt kê VPC, account, Region, owner, CIDR, AZ, subnet, nguồn/đích cần giao tiếp, cổng và băng thông dự kiến. Mô tả rõ luồng **được phép** và **phải bị chặn**. Với DR, ghi RPO/RTO và lưu lượng replication.

### Bước 2 – Kiểm tra IP và quyền

- CIDR của các VPC, IDC và pod/service network không chồng lấn trong miền cần định tuyến.
- Có quyền RAM quản lý CEN/TR và quyền cross-account khi cần.
- VPC có vSwitch hợp lệ ở AZ hỗ trợ, còn IP cho ENI.
- Các sản phẩm VBR/VPN/ECR/CCN được hỗ trợ ở Region và edition đã chọn.
- Xác định người chịu phí, mô hình billing và ngân sách.

### Bước 3 – Tạo CEN và TR

Trong CEN console, tạo CEN instance hoặc chọn instance đã được phê duyệt. Tạo Enterprise Edition TR ở Region cần kết nối. Một CEN instance có một TR mỗi Region; kiểm tra edition và thông số sau khi tạo.

### Bước 4 – Tạo attachment

Gắn VPC với TR tại cùng Region, chọn vSwitch/AZ. Nếu có on-premises, gắn VBR qua Express Connect hoặc IPsec-VPN connection (đúng quy trình của từng loại). Với tài nguyên khác account, hoàn tất authorization trước.

### Bước 5 – Thiết kế route tables

Xác định bảng hệ thống hay custom table, gán association theo attachment, cấu hình propagation từ nguồn cần thiết và kiểm tra route được học. Không mặc định giữ nguyên mọi tùy chọn tự động nếu cần phân đoạn prod/dev.

### Bước 6 – Cấu hình tuyến tới mạng nguồn/đích

Kiểm tra các VPC route tables có next hop dẫn tới TR cho mạng đích. Bật route synchronization hoặc thêm route thủ công theo hỗ trợ. Đảm bảo route chiều về tới đúng nguồn, xác nhận routing policy không lọc nhầm.

### Bước 7 – Kết nối inter-region

Nếu có mạng khác Region, tạo inter-region connection giữa hai TR. Chọn chế độ bandwidth, kiểm tra route quảng bá hai phía, hạn mức, chi phí và yêu cầu cross-border nếu có.

### Bước 8 – Kiểm tra bảo mật và luồng ứng dụng

Rà soát security group, ACL, firewall, TLS/MTLS, IAM/RAM. Kiểm thử các luồng cho phép lẫn các luồng phải bị chặn; dùng NIS Path Analysis để kiểm tra cấu hình, sau đó kiểm thử data plane.

### Bước 9 – Vận hành

Tạo dashboard/cảnh báo, runbook sự cố, quản lý thay đổi route, quy trình giải quyết route conflict và báo cáo chi phí. Với môi trường lab, chỉ thu hồi tài nguyên do mình tạo theo quyền được giao và kiểm tra phí kết nối còn phát sinh.

## 12. Thực hành tổng hợp: nối production, shared, IDC và DR

**Bối cảnh:** Công ty bán hàng đang vận hành:

| Vùng mạng | CIDR | Thành phần giả định |
| --- | --- | --- |
| **VPC shop-prod (Singapore)** | 10.64.0.0/16 | API ECS 10.64.16.10, RDS private |
| **VPC shop-dev (Singapore)** | 10.65.0.0/16 | API thử nghiệm 10.65.16.10 |
| **VPC shared (Singapore)** | 10.66.0.0/16 | Logging 10.66.20.20 |
| **Data center** | 10.0.0.0/12 | Hệ thống legacy 10.1.20.20 |
| **VPC DR (Hong Kong)** | 10.67.0.0/16 | Ứng dụng standby 10.67.16.10 |

**Yêu cầu:** prod → shared, prod ↔ IDC, prod ↔ DR; dev → shared; **dev không được vào prod, IDC hoặc DR**. Kết nối VPC/IDC cùng Region và inter-region phải qua CEN/TR. Đội platform muốn theo dõi chi phí và thực hiện diễn tập mất kết nối.

### Nhiệm vụ A – Vẽ topology

Vẽ sơ đồ có ít nhất:

1. Một **CEN instance**.
2. Enterprise Edition **TR Singapore** và **TR Hong Kong**.
3. Bốn VPC attachments đúng Region.
4. Một attachment on-premises qua **VBR/Express Connect** hoặc **IPsec-VPN**.
5. Một **inter-region connection** giữa hai TR.
6. Custom route tables hoặc policy để giới hạn luồng dev.

Nêu tại sao không cần tạo VPC peering cho mọi cặp VPC trong mô hình này.

### Nhiệm vụ B – Lập bảng route

Điền cho từng luồng:

| Luồng | Route nguồn → TR | TR tới đích | Route chiều về | Kết quả mong muốn |
| --- | --- | --- | --- | --- |
| Prod 10.64.16.10 → Shared 10.66.20.20 | Có | Có 10.66.0.0/16 | Có 10.64.0.0/16 | **Cho phép** |
| Dev 10.65.16.10 → Shared 10.66.20.20 | Có | Có 10.66.0.0/16 | Có 10.65.0.0/16 | **Cho phép** |
| Dev 10.65.16.10 → Prod 10.64.16.10 | Có thể đi vào TR | **Không có route / bị policy chặn** | Không áp dụng | **Từ chối** |
| Prod 10.64.16.10 → IDC 10.1.20.20 | Có | Có 10.0.0.0/12 | Có 10.64.0.0/16 | **Cho phép** |
| Prod 10.64.16.10 → DR 10.67.16.10 | Có | Inter-region connection | Có route về qua TR Hong Kong | **Cho phép** |

Sau phần route, bổ sung cột **security group/firewall**, vì có route mới chỉ là điều kiện cần. Với giao tiếp RDS, chỉ mở cổng DB từ những nguồn thực sự sử dụng.

### Nhiệm vụ C – Chẩn đoán một sự cố

Tình huống: sau khi attach VPC shared, ECS prod không kết nối được tới dịch vụ log 10.66.20.20:443.

Lần lượt kiểm tra:

1. CIDR có trùng không? Các dải 10.64/16 và 10.66/16 là khác nhau.
2. Route table của vSwitch/ECS prod có next hop trỏ tới TR cho 10.66/16 hoặc route bao phủ hợp lệ không?
3. Attachment prod có đang ở đúng **rt-prod** không?
4. **rt-prod** có được propagate route 10.66/16 từ shared không?
5. Attachment shared đã association với bảng chứa route trả về 10.64/16 chưa?
6. Security group và firewall shared có cho phép TCP/443 từ nguồn prod không?
7. Dịch vụ log có lắng nghe TCP/443 trên đúng IP không?
8. NIS Path Analysis cho biết gì? Kiểm thử TCP thực tế có thành công không?

Nếu sửa chỉ bằng cách bật route propagation mà VPC nguồn chưa có route vào TR, sự cố **có thể vẫn tồn tại**. Đây là cách phân biệt route học trên TR với route trong VPC.

### Nhiệm vụ D – Ước tính và bảo vệ chi phí

Lập bảng dự kiến gồm số VPC/VBR/VPN attachments, thời gian sử dụng, GB xử lý qua TR, lượng GB liên vùng, peak Mbps, bandwidth plan hoặc pay-by-data-transfer. Thử hai kịch bản:

- **Kịch bản ổn định:** Replication liên tục, lưu lượng tương đối đều → xem xét bandwidth plan.
- **Kịch bản biến động:** Chỉ chuyển dữ liệu lớn khi test DR → xem xét pay-by-data-transfer và giới hạn băng thông.

Không cần phát sinh lưu lượng hay mua bandwidth plan thật trong lab. Bài tập yêu cầu **giải thích công thức và dữ liệu phải đo**, không yêu cầu thanh toán dịch vụ.

### Tiêu chí đạt

Một thiết kế đạt khi có sơ đồ mạng và ma trận luồng rõ ràng; route đi/về đúng; prod/dev được phân đoạn; các account có quyền hợp lệ; có kế hoạch HA, giới hạn chi phí và quy trình kiểm tra traffic thực. Với liên vùng, RPO/RTO và phục hồi ứng dụng phải được xử lý riêng.

## 13. Những lỗi thường gặp

| Lỗi | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **CIDR VPC/on-premises chồng lấn** | CEN route conflict, không đến đúng mạng đích | Quy hoạch lại địa chỉ; nếu bắt buộc dùng NAT, thiết kế ánh xạ rõ và kiểm thử hai chiều |
| **Đã attach VPC nhưng thiếu VPC route tới TR** | TR có route nhưng ECS không đưa gói vào attachment | Kiểm tra VPC route table, auto route hoặc static route |
| **Nhầm association và propagation** | Route nằm ở một bảng nhưng traffic tra bảng khác | Xem attachment association và route table chứa route |
| **Thiếu route trả về** | SYN đến đích nhưng TCP timeout | Bổ sung route chiều về trên VPC/TR/VBR/VPN tương ứng |
| **Tự động quảng bá route quá rộng** | Dev bất ngờ thấy route tới production | Dùng custom tables, routing policy và rà soát default settings |
| **Chặn security group/ACL** | Ping hoặc route có vẻ hợp lệ, TCP ứng dụng không đến | Mở đúng nguồn, port, hướng và kiểm tra app listener |
| **Thiếu IP cho ENI của TR** | Tạo VPC attachment thất bại | Chọn vSwitch còn IP, đúng AZ được hỗ trợ |
| **Sai edition của TR** | Không thấy custom route tables hoặc VPN attachment | Kiểm tra Enterprise/Basic Edition và hỗ trợ Region |
| **Quên inter-region connection** | Hai VPC khác Region đã attach TR nhưng không liên lạc | Tạo kết nối giữa TR, đặt bandwidth và kiểm tra route hai phía |
| **Băng thông hoặc quota liên vùng không đủ** | Throughput thấp, packet loss hoặc transfer chậm | Giám sát usage, điều chỉnh bandwidth/quota theo loại connection |
| **Đường kết nối không mã hóa dữ liệu nhạy cảm** | Thiếu TLS/mTLS ở ứng dụng trên private link | Bổ sung mã hóa dữ liệu phù hợp |
| **Quá tin vào Path Analysis** | Mô phỏng báo reachable nhưng ứng dụng vẫn lỗi | Kiểm thử data plane, DNS, dịch vụ và quyền ở cả hai đầu |
| **Không đo cost của attachment và traffic** | Chi phí tăng sau khi mở thêm VPC/DR | Theo dõi connection-hours, GB processing và inter-region transfer |

## 14. Câu hỏi tự kiểm tra

**1. Một CEN instance có thể có bao nhiêu Transit Router trong cùng một Region?**

Tối đa **một TR cho mỗi Region** trong cùng CEN instance. Một CEN instance có thể dùng các TR ở nhiều Region để kết nối liên vùng.

**2. Đã gắn hai VPC vào một Enterprise TR, vì sao vẫn không giao tiếp?**

Có thể thiếu route VPC vào TR, thiếu association hoặc propagation, thiếu route chiều về, CIDR chồng lấn hoặc security group/ACL chặn. Attachment chỉ là một phần của cấu hình.

**3. Association khác propagation ở điểm nào?**

**Association** chọn bảng mà TR dùng để forward lưu lượng đi vào từ attachment. **Propagation** quyết định route table học những tuyến nào từ attachment.

**4. Route synchronization có phải là propagation không?**

Không. Propagation đưa route từ network instance **vào TR table**, còn synchronization có thể đưa route từ TR table **ra network instance** được hỗ trợ.

**5. Một VPC 10.64.0.0/16 và VPC khác 10.64.128.0/17 có thể thiết kế kết nối CEN trực tiếp mà không xử lý overlap không?**

Không nên. Dải /17 nằm trong /16; hai mạng có địa chỉ giao nhau, gây xung đột định tuyến. Cần quy hoạch lại hoặc có thiết kế chuyển đổi địa chỉ rất rõ ràng.

**6. Custom route tables giúp gì khi cần tách dev và prod?**

Chúng cho phép attachment của dev và prod tra các bảng khác nhau, mỗi bảng học/nhận chỉ những route được phép. Vẫn cần bảo vệ bằng security group/firewall.

**7. CEN inter-region connection tự sao chép RDS và tự động failover ứng dụng không?**

Không. Nó cung cấp đường kết nối mạng. Sao chép dữ liệu, DNS chuyển hướng, năng lực dự phòng và quy trình DR thuộc giải pháp ứng dụng/dữ liệu.

**8. Khi liên vùng có lưu lượng rất không đều, nên đánh giá chế độ tính phí nào?**

So sánh **pay-by-data-transfer** với **bandwidth plan** dựa trên tổng GB, peak Mbps, thời lượng, giá và quota tại cặp Region; không quyết định chỉ từ số GB trung bình.

**9. NIS Path Analysis xác nhận traffic thật được gửi thành công hay chỉ kiểm tra cấu hình?**

NIS Path Analysis đánh giá **đường đi theo trạng thái và cấu hình**, không gửi packet thật. Phải kiểm thử TCP/UDP và ứng dụng thực tế sau đó.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **CEN** | Cloud Enterprise Network, dịch vụ kết nối mạng riêng trên Alibaba Cloud |
| **TR / Transit Router** | Thành phần định tuyến của CEN trong một Region |
| **VPC attachment** | Kết nối một VPC với TR cùng Region |
| **VBR** | Virtual Border Router, thành phần liên quan tới Express Connect trong mạng hybrid |
| **ECR** | Express Connect Router, thành phần kết nối Express Connect theo topology được hỗ trợ |
| **CCN** | Cloud Connect Network, mô hình kết nối cho các trường hợp mạng doanh nghiệp được hỗ trợ |
| **IPsec-VPN** | Kết nối mạng qua tunnel IPsec được mã hóa |
| **Inter-region connection** | Kết nối hai Transit Router ở hai Region khác nhau |
| **Association** | Liên kết attachment với TR route table dùng để tra cứu forwarding |
| **Propagation** | TR route table nhận route từ attachment |
| **Route synchronization** | Đồng bộ route từ TR tới network instance theo khả năng hỗ trợ |
| **Routing policy** | Quy tắc lọc/điều chỉnh việc quảng bá tuyến |
| **ENI** | Elastic Network Interface, giao diện mạng dùng để gắn kết tài nguyên mạng |
| **Hub-and-spoke** | Kiến trúc nhiều mạng nhánh đi qua trung tâm định tuyến |
| **NIS** | Network Intelligence Service, công cụ phân tích và chẩn đoán kết nối |
| **CDT** | Cloud Data Transfer, cơ chế tính phí dữ liệu theo lưu lượng trong những tình huống hỗ trợ |
| **RPO/RTO** | Mức mất dữ liệu cho phép / thời gian khôi phục mục tiêu |

## Tài liệu tham khảo chính thức

Các trang Alibaba Cloud dưới đây được đối chiếu theo tài liệu cập nhật năm **2026**. Tên menu, giá, quota, tính năng theo edition và vùng hỗ trợ có thể thay đổi; cần kiểm tra lại trong console trước triển khai thật.

1. [Transit routers và nguyên lý hoạt động](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work).
2. [Tạo và quản lý Transit Router](https://www.alibabacloud.com/help/en/cen/user-guide/transit-routers).
3. [Tạo VPC connection](https://www.alibabacloud.com/help/en/cen/user-guide/connect-vpcs).
4. [Route propagation](https://www.alibabacloud.com/help/en/cen/user-guide/route-learning).
5. [Route synchronization](https://www.alibabacloud.com/help/en/cen/user-guide/route-synchronization).
6. [Custom Transit Router route tables](https://www.alibabacloud.com/help/en/cen/user-guide/custom-route-tables).
7. [Routing policies](https://www.alibabacloud.com/help/en/cen/user-guide/routing-policy-overview/).
8. [Tạo inter-region connection](https://www.alibabacloud.com/help/en/cen/user-guide/manage-inter-region-connections).
9. [Tạo VBR connection](https://www.alibabacloud.com/help/en/cen/user-guide/connect-vbrs).
10. [Kết nối on-premises bằng IPsec-VPN](https://www.alibabacloud.com/help/en/cen/user-guide/attach-an-ipsec-vpn-connection-to-a-transit-router).
11. [Ví dụ kết nối hybrid trong một Region](https://www.alibabacloud.com/help/en/cen/getting-started/connect-network-instances-in-the-same-region).
12. [CEN billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules).
13. [Dùng NIS Path Analysis để chẩn đoán](https://www.alibabacloud.com/help/en/cen/user-guide/work-with-the-reachability-analyzer).
14. [Alibaba Cloud VPC route tables](https://www.alibabacloud.com/help/en/vpc/vpc-route-table/).

**Ghi nhớ:** CEN tạo nền tảng kết nối mạng riêng, Transit Router quyết định cách chuyển gói giữa các attachment và route table quyết định phạm vi có đường đi. Muốn hệ thống hybrid hoặc multi-region hoạt động ổn định, phải kết hợp **CIDR không chồng lấn**, **route đi/về đúng**, **quyền truy cập phù hợp**, **giám sát khả dụng** và **kiểm soát chi phí liên kết**.
