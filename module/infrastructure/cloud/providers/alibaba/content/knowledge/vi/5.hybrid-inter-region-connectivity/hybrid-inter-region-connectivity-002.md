# Kết nối nhiều VPC trong cùng Region

## 1. Bài toán và kết quả học tập

Mỗi **Virtual Private Cloud (VPC)** trên Alibaba Cloud là một miền mạng riêng. Hai ứng dụng có địa chỉ IP riêng thuộc hai VPC khác nhau, dù cùng Region và cùng tài khoản, **không mặc nhiên liên lạc với nhau bằng địa chỉ riêng**. Muốn kết nối, người thiết kế phải chọn cơ chế interconnect phù hợp, lập kế hoạch địa chỉ, định tuyến hai chiều và cấu hình các lớp kiểm soát lưu lượng.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, sự kiện, giám sát và quản lý chi phí. Một kiến trúc thực tế có thể dùng VPC riêng cho frontend/backend, VPC chứa dịch vụ chia sẻ, VPC cho dữ liệu và VPC cho sandbox. Bài này tập trung vào **kết nối nhiều VPC trong một Region**, làm nền cho thiết kế mạng lai và liên vùng ở các bài tiếp theo.

Sau bài học, bạn có thể:

- Giải thích vì sao hai VPC cùng Region vẫn tách biệt; phân biệt Region, Zone, VPC, vSwitch, route table, security group và network ACL.
- So sánh **VPC Peering Connection**, **Cloud Enterprise Network (CEN) với Transit Router (TR)** và **PrivateLink** theo phạm vi, định tuyến, mở rộng và chi phí.
- Lập kế hoạch CIDR không chồng lấn; xác định đường đi và đường về của gói tin.
- Kết nối hai VPC bằng VPC Peering và nhiều VPC bằng Enterprise Edition Transit Router trong cùng Region.
- Thiết kế bảng định tuyến TR, **route table association**, **route propagation** và **route synchronization** để hạn chế kết nối ngoài ý muốn.
- Chẩn đoán lỗi kết nối bằng route table, SG/NACL, Reachability Analyzer và quan sát traffic.
- Đề xuất kiến trúc mở rộng, bảo mật và chi phí cho hệ thống nhiều nhóm ứng dụng.

**Phạm vi:** tất cả VPC trong ví dụ đều ở **cùng một Region**. Kết nối liên Region yêu cầu thiết kế thêm và không được mặc định chỉ vì những VPC đã nằm trong cùng CEN.

## 2. Những khái niệm mạng cần phân biệt

| Khái niệm | Ý nghĩa | Ảnh hưởng tới kết nối nhiều VPC |
| --- | --- | --- |
| **Region** | Khu vực địa lý triển khai | Bài này giả định cùng một Region; dịch vụ và giá vẫn phụ thuộc Region cụ thể |
| **Availability Zone (AZ)** | Vùng hạ tầng trong Region | Chọn nhiều AZ để giảm rủi ro lỗi một AZ |
| **VPC** | Mạng ảo độc lập với khối IPv4 CIDR riêng | Cần interconnect khi tài nguyên hai VPC giao tiếp qua IP riêng |
| **vSwitch** | Phân mạng đặt trong một AZ thuộc VPC | Liên kết với route table; chứa ECS/ENI/endpoint |
| **Route table** | Tập tuyến chọn next hop cho gói tin | Phải có tuyến đến VPC đối tác **và** tuyến quay về |
| **Security group (SG)** | Lọc lưu lượng ở cấp instance/ENI tùy dịch vụ | Quy định nguồn, đích, giao thức và cổng được phép |
| **Network ACL (NACL)** | Bộ lọc lưu lượng ở cấp vSwitch | Stateless; cần rule cho cả lượt đi và lượt về |
| **Peering connection** | Kết nối riêng giữa một cặp VPC | Không có định tuyến bắc cầu (*non-transitive*) |
| **CEN / Transit Router** | Mô hình kết nối các network instance qua bộ định tuyến trung tâm | Hỗ trợ nhiều VPC; có chính sách bảng tuyến tập trung |
| **PrivateLink** | Công bố/tiêu thụ một dịch vụ qua endpoint riêng | Phù hợp chia sẻ API/dịch vụ cụ thể, không kết nối toàn bộ CIDR VPC |

Kết nối riêng không đồng nghĩa mọi port được phép. **Routing quyết định nơi gói tin đi**, còn **SG/NACL, host firewall và quyền ứng dụng** quyết định lưu lượng có được xử lý hay không.

Ví dụ: một máy ECS trong VPC ứng dụng gọi RDS qua địa chỉ nội bộ của RDS thuộc VPC khác. Trước khi kết nối DB thành công, cần ít nhất: RDS hỗ trợ mô hình kết nối từ VPC nguồn và cung cấp endpoint phù hợp; tuyến hai chiều hợp lệ; kiểm soát mạng cho cổng DB; quyền truy cập DB đúng; tên miền/địa chỉ DB trả về đích có thể truy cập.

## 3. So sánh ba cách kết nối

| Tiêu chí | **VPC Peering** | **CEN Enterprise Edition TR** | **PrivateLink** |
| --- | --- | --- | --- |
| Mục đích | Kết nối IP riêng giữa **hai VPC** | Kết nối **nhiều VPC** cùng hub định tuyến | Cho client gọi **một dịch vụ** qua endpoint |
| Số lượng kết nối | Mỗi cặp VPC cần peering nếu muốn trực tiếp liên lạc | Mỗi VPC gắn vào TR, chính sách route quyết định ai nhìn thấy ai | Mỗi dịch vụ có endpoint service và endpoint phù hợp |
| Định tuyến bắc cầu | **Không** | Có thể định tuyến qua TR theo bảng route và policy | Không mang ý nghĩa transit toàn mạng |
| Quản trị tuyến | Tuyến trên route table hai VPC | TR route table + association/propagation + VPC routes | DNS/endpoint, chính sách dịch vụ, SG |
| Kết nối khác tài khoản | Có, cần bên nhận chấp nhận | Có, cần ủy quyền từ account sở hữu VPC | Có, theo cơ chế cho phép kết nối endpoint |
| Cô lập giữa nhóm | Quản lý theo từng cặp và route | Nhiều TR route table để phân đoạn | Cô lập ở mức dịch vụ cung cấp |
| Chi phí cùng Region | Theo tài liệu hiện hành: **không tính phí peering intra-region** | **Phí VPC connection và data forwarding** | Phí endpoint/service; tra báo giá hiện hành |
| Lựa chọn điển hình | 2 VPC cần trao đổi nội bộ đơn giản | Nhiều VPC, nhiều tài khoản, chính sách mạng tập trung | Chỉ cần truy cập API chia sẻ giữa VPCs |

**Quy tắc chọn nhanh:** hai VPC có nhu cầu rõ ràng và route đơn giản có thể dùng Peering; ba VPC trở lên, nhiều nhóm vận hành hoặc cần phân đoạn tập trung thì đánh giá CEN Enterprise Edition TR; chỉ xuất bản một backend API cho nhiều bên tiêu thụ có thể cân nhắc PrivateLink.

CEN không tự tạo bảo mật Zero Trust; Peering không tự mở quyền truy cập mọi cổng; PrivateLink chỉ phù hợp khi dạng dịch vụ và sản phẩm hỗ trợ endpoint.

## 4. Thiết kế địa chỉ IP trước khi triển khai

**CIDR chồng lấn** là lỗi nền tảng khiến kết nối không hoạt động hoặc route không thể phân giải đúng. Hai VPC có thể tồn tại độc lập với CIDR giống nhau, nhưng nếu cần định tuyến trực tiếp giữa chúng, phải dùng khối địa chỉ **không chồng lấn**. Việc cùng Region không tự giải quyết xung đột.

Ví dụ hệ thống thương mại điện tử đặt tại Region Singapore (`ap-southeast-1`), **các giá trị chỉ để học**:

| VPC | Mục đích | VPC CIDR | vSwitch AZ A | vSwitch AZ B |
| --- | --- | --- | --- | --- |
| `vpc-app` | ECS/ACK cho API | `10.10.0.0/16` | `10.10.1.0/24` | `10.10.2.0/24` |
| `vpc-data` | Dịch vụ lưu trữ giao dịch | `10.20.0.0/16` | `10.20.1.0/24` | `10.20.2.0/24` |
| `vpc-shared` | DNS, monitoring, dịch vụ chung | `10.30.0.0/16` | `10.30.1.0/24` | `10.30.2.0/24` |
| `vpc-dev` | Lab và CI thử nghiệm | `10.40.0.0/16` | `10.40.1.0/24` | `10.40.2.0/24` |

**Lưu ý:** AZ A/B chỉ biểu thị hai AZ khác nhau có hỗ trợ sản phẩm tại Region được chọn, **không phải tên AZ thực tế**. Khi tạo Enterprise Edition TR cần chọn vSwitch tại các AZ được hỗ trợ và để lại đủ địa chỉ IP trống cho ENI của TR.

Khi lập địa chỉ cho dự án thực:

1. Kiểm kê VPC hiện có, subnet/vSwitch, mạng on-premises, VPN, kết nối thuê riêng và CIDR đối tác.
2. Dành dải CIDR không trùng nhau cho từng môi trường và có khoảng dự phòng mở rộng.
3. Thiết kế đủ không gian cho vSwitch, ACK pod/service CIDR, IP của node, endpoint và tăng trưởng.
4. Kiểm tra tuyến hiện hành như `0.0.0.0/0`, tuyến NAT, peering và tuyến CEN trước khi tạo route mới.
5. Ghi chủ sở hữu CIDR, Region, account và mục đích để review kiến trúc.

Các dải IPv4 riêng theo RFC 1918 gồm `10.0.0.0/8`, `172.16.0.0/12` và `192.168.0.0/16`. Khi bật một số **advanced settings mặc định** của Enterprise Edition TR, CEN có thể thêm ba tuyến tổng quát tới chính các dải này vào route table VPC. Phải kiểm tra tương tác với VPN/on-premises hoặc route đã tồn tại. Nếu route trùng đích, cần cấu hình thủ công hoặc điều chỉnh thiết kế. **Không mặc định rằng TR chỉ thêm tuyến chính xác tới từng VPC đối tác.**

Nếu hai VPC đã trùng CIDR, ưu tiên **đổi địa chỉ hoặc di trú** một VPC. Một số trường hợp có thể dùng VPC NAT Gateway để dịch địa chỉ, nhưng NAT tăng chi phí, thay đổi cách quan sát IP nguồn và không tương đương định tuyến trực tiếp; cần thiết kế riêng.

## 5. Mô hình 1: VPC Peering cho kết nối từng cặp

**VPC Peering Connection** cho phép tài nguyên ở hai VPC dùng IP riêng để liên lạc mà không cần internet gateway. Peering hỗ trợ **cùng tài khoản** hoặc **khác tài khoản**, cùng hoặc khác Region. Trong bài này chỉ dùng **cùng Region**.

~~~mermaid
flowchart LR
    subgraph A["VPC app: 10.10.0.0/16"]
      EA["ECS app: 10.10.1.10"]
    end
    subgraph B["VPC data: 10.20.0.0/16"]
      EB["ECS test DB: 10.20.1.20"]
    end
    EA --> RA["VPC app route table"]
    RA --> P["Peering connection"]
    P --> RB["VPC data route table"]
    RB --> EB
    EB -. "Đường về bằng route ngược" .-> EA
~~~

### 5.1. Điều kiện chuẩn bị

- Hai VPC tồn tại trong **cùng Region** và có CIDR không trùng.
- Có quyền RAM phù hợp để tạo peering connection và quản lý route table. Với kết nối khác account, chủ VPC phía nhận cần **Accept** yêu cầu kết nối.
- Xác định các vSwitch chứa tài nguyên sẽ giao tiếp, cùng route table gắn với từng vSwitch.
- Thiết kế SG, NACL và host firewall theo **source CIDR/cổng cụ thể**, tránh cấp `0.0.0.0/0` khi không cần.
- Nếu áp dụng lần đầu, kiểm tra yêu cầu kích hoạt **Cloud Data Transfer (CDT)** hoặc điều kiện sản phẩm theo console hiện hành.

### 5.2. Các bước triển khai trên console

1. Mở **VPC Console → VPC Peering Connection**, chọn Region.
2. Chọn **Create VPC Peering Connection**; khai báo VPC yêu cầu (`vpc-app`) và VPC nhận (`vpc-data`).
3. Nếu cùng account, yêu cầu tự được chấp nhận. Nếu khác account, chủ VPC nhận phải **Accept** yêu cầu.
4. Thêm **route hai chiều** trên đúng route table gắn với vSwitch chứa nguồn và đích; nếu console hỗ trợ tự thêm route thì kiểm tra kết quả thực tế.
5. Cấu hình SG/NACL cho lưu lượng nghiệp vụ.
6. Kiểm tra TCP/ICMP từ ECS nguồn và chiều ngược; sử dụng **Reachability Analyzer** khi có hỗ trợ.

Bảng tuyến ví dụ:

| Route table | Destination CIDR | Next hop | Lý do |
| --- | --- | --- | --- |
| Của vSwitch app | `10.20.0.0/16` | Peering `pcx-app-data` | App tới data |
| Của vSwitch data | `10.10.0.0/16` | Cùng peering `pcx-app-data` | Data trả lời app |

Tên `pcx-app-data` ở đây là **bí danh minh họa**, không phải ID tài nguyên thật. Với mỗi route table đang gắn cho vSwitch có nguồn/đích, kiểm tra route riêng; tuyến đặt vào route table không sử dụng sẽ không giúp lưu lượng.

### 5.3. Peering không chuyển tiếp bắc cầu

~~~mermaid
flowchart LR
    A["VPC A"] <-->|Peering A-B| B["VPC B"]
    B <-->|Peering B-C| C["VPC C"]
    A -.- X["Không có tuyến transit A → C qua B"]
    X -.- C
~~~

Nếu VPC A peering với B và B peering với C, **A không thể dùng B như router để tới C** qua hai peering đó. Muốn A và C liên lạc trực tiếp phải tạo peering A–C và tuyến hai chiều, hoặc chọn kiến trúc CEN phù hợp.

Với `n` VPC cần kết nối đầy đủ theo từng cặp, số peering tối đa là:

\[
  N_{\text{peering}} = \frac{n(n-1)}{2}
\]

Ví dụ 5 VPC trong full mesh cần **10 peering**, cùng nhiều route table phải quản lý. Peering đơn giản với hai VPC nhưng dễ tăng gánh nặng điều hành khi mạng lớn.

## 6. Mô hình 2: CEN Enterprise Edition Transit Router

**Cloud Enterprise Network (CEN)** kết nối các **network instance**. Trong mỗi CEN instance, một Region có **một Transit Router**; những VPC muốn giao tiếp qua cùng TR phải có kết nối (**attachment / VPC connection**) đến TR đó. Trong cùng Region, chúng dùng **intra-region connections**; **không cần inter-region connection hoặc bandwidth plan liên vùng**.

Alibaba Cloud có **Basic Edition** và **Enterprise Edition** TR. Enterprise Edition là mô hình được khuyến nghị cho thiết kế mới; Basic Edition thuộc loại cũ, không còn mua mới tại đa số Region ngoài những Region CCN được hỗ trợ. Một số hành vi định tuyến khác nhau giữa hai phiên bản; phần tiếp theo nói về **Enterprise Edition TR**.

~~~mermaid
flowchart TB
    subgraph R["Cùng một Region – CEN instance cen-company"]
      TR["Enterprise Edition Transit Router"]
      A["VPC app: 10.10.0.0/16"] <-->|Attachment app| TR
      D["VPC data: 10.20.0.0/16"] <-->|Attachment data| TR
      S["VPC shared: 10.30.0.0/16"] <-->|Attachment shared| TR
      DEV["VPC dev: 10.40.0.0/16"] <-->|Attachment dev| TR
    end
~~~

Bốn attachment **không có nghĩa bốn VPC tự động được phép truy cập mọi VPC còn lại**. Khả năng liên lạc phụ thuộc TR route table association, propagation, tuyến từ VPC tới TR, SG, NACL và chính sách ứng dụng.

### 6.1. CEN TR có ba yếu tố định tuyến

**(a) Attachment — kết nối VPC vào TR.** Enterprise Edition TR dùng ENI đặt trong vSwitch hỗ trợ ở VPC. Với Region nhiều AZ, thường phải chọn **ít nhất hai vSwitch ở hai AZ khác nhau** mà TR hỗ trợ và còn IP trống; cấu hình này hỗ trợ khôi phục trước sự cố AZ.

**(b) Route table association — chọn bảng tuyến cho lưu lượng đi vào.** Một attachment liên kết với **một** TR route table. Khi packet đến TR từ attachment đó, TR dùng bảng tuyến đã association để quyết định next hop.

**(c) Route propagation — đưa tuyến vào TR route table.** Attachment có thể quảng bá các tuyến của VPC vào TR route table. Một route table chỉ chuyển tiếp tới đích nếu có tuyến phù hợp (học được hoặc tĩnh).

~~~text
Nguồn ECS trong VPC A
  ↓ (VPC A route table: đích VPC B → TR)
Attachment A / ENI
  ↓ (Association quyết định tra TR route table nào)
Transit Router route table
  ↓ (Tìm tuyến đã propagate hoặc static tới attachment B)
Attachment B / ENI
  ↓ (VPC B / vSwitch / SG / NACL)
ECS đích trong VPC B

Reply từ B về A: cần tuyến và chính sách hợp lệ theo chiều ngược.
~~~

**Association không giống propagation.** Attachment liên kết với bảng tuyến X để **đọc tuyến khi gửi traffic vào TR**, nhưng có thể quảng bá CIDR của mình vào một hoặc nhiều bảng tuyến khác. Tách hai thao tác này giúp xây dựng phân đoạn mạng.

### 6.2. Route synchronization và tuyến trong VPC

Một lỗi phổ biến là **TR đã học CIDR của VPC B**, nhưng ECS ở VPC A không gửi gói tin tới TR do route table của VPC A thiếu next hop. Với Enterprise Edition TR:

- Khi tạo VPC connection, tùy **advanced settings**, hệ thống có thể tự đặt **ba route tổng quát RFC 1918** với next hop trỏ TR vào các VPC route table. Những tuyến này không thay thế kiểm tra route conflict.
- Khi **Route Synchronization** được bật, tuyến từ TR route table được đồng bộ xuống các route table VPC theo cơ chế được hỗ trợ. Tính năng này **không mặc định bật** chỉ vì bạn đã tạo attachment.
- Nếu không dùng hai cơ chế trên, tạo route VPC cần thiết **thủ công** với đích cụ thể và next hop là VPC connection/TR tương ứng.
- Route synchronization sử dụng quota tuyến; tắt nó có thể **rút các tuyến đã đồng bộ**, làm gián đoạn đường mạng.

| Thao tác | Điểm đặt | Câu hỏi phải trả lời |
| --- | --- | --- |
| **TR route propagation** | Từ VPC attachment vào TR route table | TR có biết địa chỉ mạng đích không? |
| **TR route table association** | Attachment sử dụng TR route table nào | Gói tin vào TR sẽ tra bảng tuyến nào? |
| **VPC route / route synchronization** | Tuyến từ nguồn trong VPC hướng đến TR | Gói tin từ ECS có đi đến TR ngay từ đầu không? |

Không tự động gộp các khái niệm trên thành một thao tác “bật CEN”. Khi troubleshooting, kiểm tra từng bảng tuyến theo **đường đi cụ thể**.

## 7. Thực hành CEN: kết nối ba VPC cùng Region

Giả sử chỉ ba VPC `vpc-app`, `vpc-data`, `vpc-shared` cần giao tiếp qua IP riêng. Môi trường là **lab với tài khoản và tài nguyên thử nghiệm**, tại một Region có hỗ trợ Enterprise Edition TR.

### 7.1. Điều kiện trước khi tạo

1. Đã có ba VPC với CIDR **không chồng lấn** (`10.10.0.0/16`, `10.20.0.0/16`, `10.30.0.0/16`).
2. Mỗi VPC có vSwitch tại AZ được TR hỗ trợ; với Region đa AZ, ưu tiên hai AZ và còn IP cho ENI của TR.
3. Có RAM permission đủ để tạo CEN, TR, VPC connection và cấu hình tuyến. Trong môi trường nhiều account, có ủy quyền từ chủ VPC.
4. Đã xác định endpoint/port để kiểm thử (ví dụ ECS app → ECS mock DB qua TCP 3306), không thử trên database thật chưa phê duyệt.
5. Đã biết route mặc định, peering và VPN hiện có để tránh xung đột.

### 7.2. Tạo CEN và TR

1. Mở **CEN Console**, chọn **Create CEN Instance**; đặt tên `cen-company-lab`.
2. Trong CEN instance, chọn **Create Transit Router** ở Region chứa ba VPC.
3. Chọn **Enterprise Edition** khi Region hỗ trợ; ghi lại TR ID và Region.
4. Kiểm tra trạng thái TR sẵn sàng trước khi kết nối VPC.

### 7.3. Tạo các VPC connection

1. Mở chi tiết TR, chọn **Create Connection → Intra-region Connection**.
2. Chọn loại **VPC**, chọn `vpc-app`, đặt attachment name như `app-attach`.
3. Chọn vSwitch ở AZ được hỗ trợ và đủ IP. Xác minh account thanh toán nếu có lựa chọn **payer**.
4. Với lab full connectivity, có thể giữ **association với default TR route table** và **propagation vào bảng mặc định** để đơn giản; kiểm tra tùy chọn **auto-add routes to VPC** vì có thể tạo ba tuyến RFC 1918.
5. Lặp lại cho `vpc-data` và `vpc-shared`; vào **Intra-region Connections** xem đủ ba connection ở trạng thái hoạt động.
6. Vào **TR route tables → route entries** xem đã học CIDR của ba VPC. Vào route table của từng VPC xem tuyến tới các CIDR đối tác có next hop trỏ về TR.

**Không làm trực tiếp trên production theo hướng dẫn lab.** Default route table đủ cho lab nhưng có thể khiến tất cả attachment có tuyến tới nhau. Môi trường thật nên chọn route table/propagation theo nguyên tắc **chỉ những luồng được phép mới có tuyến**, rồi tiếp tục kiểm soát ở SG/NACL và ứng dụng.

### 7.4. Kiểm tra các lớp mạng

| Kiểm tra | Vị trí | Kết quả mong đợi |
| --- | --- | --- |
| Attachment A/B/C | TR → Intra-region Connections | Cả ba connection hoạt động |
| TR association | TR route table | Mỗi attachment gắn với bảng đúng dự kiến |
| TR propagation / route entry | TR route table | CIDR ba VPC ở bảng cần thiết, không overlap/conflict |
| Tuyến từ VPC A | Route table vSwitch ECS A | Có tuyến tới `10.20.0.0/16` và `10.30.0.0/16` qua TR |
| Tuyến từ VPC B | Route table vSwitch ECS B | Có route quay về `10.10.0.0/16` |
| SG và NACL | ECS/vSwitch mỗi bên | Cho phép đúng traffic và chiều trả lời |
| Connectivity test | ECS A → ECS B | Kết nối TCP trên cổng nghiệp vụ được phép |

Nếu lab dùng **advanced settings tự động**, tuyến VPC có thể là các mạng RFC 1918 tổng quát thay vì CIDR cụ thể. Khi kiểm tra, đánh giá **tuyến thực tế khớp đích và next hop**, không dựa vào giả định route phải có đúng ký hiệu `/16`.

## 8. Phân đoạn lưu lượng bằng TR route table

Trong mô hình nhiều tài khoản, kết nối thành công **không đồng nghĩa mọi mạng nên truy cập chéo nhau**. Một mô hình phổ biến là *hub-and-spoke*: `vpc-app`, `vpc-data`, `vpc-dev` là các nhánh; `vpc-shared` chứa dịch vụ DNS, monitoring hoặc inspection được duyệt.

Ví dụ mục tiêu:

- `app` cần liên lạc `data` trên cổng ứng dụng quy định, và dùng một số dịch vụ trong `shared`.
- `dev` chỉ cần một số dịch vụ `shared`, **không** cần đường mạng tới `data` production.
- `data` chỉ trả lời những luồng hợp lệ từ `app`, không cho nhánh thử nghiệm truy cập.

~~~mermaid
flowchart TB
    A["Attachment app"] --> TA["TR route table: rt-app"]
    D["Attachment data"] --> TD["TR route table: rt-data"]
    S["Attachment shared"] --> TS["TR route table: rt-shared"]
    DEV["Attachment dev"] --> TV["TR route table: rt-dev"]
    TA -. "Các tuyến cho phép" .-> D
    TA -. "Các tuyến cho phép" .-> S
    TD -. "Đường về được cho phép" .-> A
    TV -. "Chỉ có tuyến shared" .-> S
    TV -.- X["Không học tuyến data-prod"]
~~~

Ma trận **mong muốn**, cần hiện thực bằng association + propagation/static route tại **các bảng cụ thể**:

| Nguồn → đích | App | Data | Shared | Dev |
| --- | ---: | ---: | ---: | ---: |
| **App** | Nội bộ | Có | Có | Không |
| **Data** | Có, cho luồng trả lời hợp lệ | Nội bộ | Có nếu cần | Không |
| **Shared** | Có theo dịch vụ | Có nếu cần | Nội bộ | Có theo dịch vụ |
| **Dev** | Không | Không | Có | Nội bộ |

**Lưu ý kỹ thuật:** route table chỉ giới hạn khả năng định tuyến, **không biết trạng thái session**. Nếu một route B→A tồn tại để trả lời, theo định tuyến thuần túy B cũng có thể chủ động gửi gói tới A. Dùng SG (stateful), NACL (stateless), firewall hoặc policy dịch vụ để đảm bảo hướng truy cập và port đúng mục tiêu.

**Quy trình hiện thực:**

1. Tạo các TR route table cho từng miền bảo mật hoặc nhóm có cùng quyền kết nối.
2. **Associate** attachment mỗi nhóm vào bảng tuyến mà traffic **đi từ** nhóm đó sẽ sử dụng.
3. Cấu hình **propagation** hoặc static routes vào từng bảng chỉ cho đích cần thiết, bao gồm tuyến trả lời.
4. Cấu hình tuyến từ VPC vào TR phù hợp; nếu dùng route synchronization, xác nhận tuyến đồng bộ từ đúng TR route table.
5. Đặt SG/NACL với nguồn và cổng tối thiểu; kiểm thử cả **positive** và **negative** theo ma trận.

Trong doanh nghiệp lớn, có thể triển khai **inspection VPC** và Cloud Firewall, nhưng cần thiết kế đường đi/đường về tránh bất đối xứng và bảo đảm HA cho điểm kiểm tra. Chỉ gắn firewall ở VPC shared không bảo đảm mọi traffic qua firewall.

## 9. Kết nối VPC khác tài khoản trong cùng Region

Một tổ chức dùng **Resource Directory** có thể có các member account riêng cho production, development, security và network hub. Kết nối cross-account hỗ trợ Peering hoặc CEN, nhưng phải phân biệt quyền quản trị và quyền truy cập dữ liệu.

**VPC Peering cross-account:**

1. Account chủ VPC gửi tạo peering connection tới account/VPC bên nhận.
2. Chủ VPC bên nhận **Accept** yêu cầu.
3. Mỗi bên định cấu hình route trên route table mình sở hữu.
4. Cả hai bên kiểm tra SG, NACL, route và policy dịch vụ.

**CEN cross-account:**

1. Chọn account sở hữu **CEN/TR** (thường network-hub account) và account sở hữu VPC.
2. Account sở hữu VPC **ủy quyền** cho account/TR được chỉ định kết nối VPC qua cơ chế Alibaba Cloud hỗ trợ.
3. Từ CEN/TR, tạo attachment tới VPC đã được ủy quyền.
4. Cấu hình association, propagation, tuyến VPC và kiểm soát lưu lượng; chỉ ủy quyền **không tự tạo kết nối mạng**.
5. Xác nhận account chịu phí connection/data forwarding và quy trình phê duyệt thay đổi.

RAM permission để **quản trị** kết nối (ai được attach, sửa route) khác với SG/NACL và quyền ứng dụng để **sử dụng** kết nối. Nếu developer có quyền đọc CEN, điều đó không đồng nghĩa ECS của họ kết nối được DB; cấu hình mạng mở cũng không tự cấp tài khoản DB hay quyền OSS.

Với cùng Region, không cần inter-region connection chỉ vì hai VPC thuộc **khác account**; cần ủy quyền đúng, attachment và tuyến đúng.

## 10. Bảo mật: kết nối IP không bằng quyền truy cập ứng dụng

| Lớp | Kiểm tra thiết yếu | Ví dụ |
| --- | --- | --- |
| CEN TR / Peering routes | Chỉ có tuyến giữa nhóm được phép | `dev` không có route tới `data-prod` |
| SG nguồn | Cho phép egress đến đích/cổng cần thiết | ECS app → TCP 3306 trên data-test |
| SG đích | Cho phép ingress từ CIDR/SG hợp lệ theo khả năng sản phẩm | ECS mock DB nhận TCP 3306 từ `10.10.1.0/24` |
| NACL hai phía | Cho phép cả request và response ở vSwitch | Stateless: mở port trả lời phù hợp |
| Host firewall | Không chặn gói tin khi đã qua mạng | `firewalld`/`iptables`/Windows Firewall |
| DNS | Tên nội bộ trỏ đúng IP riêng trong VPC đích | `db.internal.example` → `10.20.1.20` |
| TLS và xác thực ứng dụng | Mã hóa, định danh dịch vụ, secret tối thiểu | Kết nối DB qua TLS, account DB chỉ có quyền cần |
| RAM/Resource policy | Quyền truy cập API điều khiển/OSS/RDS | RAM role gọi API quản trị; bucket policy cho object |
| Log và giám sát | Quan sát lưu lượng và thay đổi cấu hình | Flow logs, ActionTrail, CloudMonitor, alert |

**Security group là stateful**: lưu lượng phản hồi của kết nối hợp lệ được xử lý theo trạng thái. **Network ACL là stateless**: phải thiết lập rule ingress/egress theo cả hai chiều và cổng trả lời (thường ephemeral ports). Nếu cả SG và NACL cùng tồn tại, các điều kiện cần thiết đều phải cho phép.

Với backend dùng **OSS hoặc RDS**, đường giao tiếp có thể có **endpoint và chính sách riêng**. Không suy rằng mọi dịch vụ managed đều dùng cùng mô hình IP như ECS. Kiểm tra hướng dẫn của chính sản phẩm: kết nối RDS từ VPC khác có thể cần tính năng/endpoint hỗ trợ và whitelist hoặc cấu hình bổ sung; OSS dùng endpoint theo Region, có thể không cần luồng VPC-to-VPC như kết nối ECS trực tiếp.

**Nên thử cổng thật** thay vì chỉ dùng `ping`: nhiều host/SG không cho ICMP, và ping thành công không chứng minh TCP 3306 hoặc HTTPS 443 thông suốt.

## 11. Quan sát, thử đường đi và xử lý sự cố

### 11.1. Thử kết nối từ ECS nguồn

Lệnh trên ECS Linux trong lab, thay địa chỉ giả định bằng IP thực của máy đích:

~~~bash
# ICMP chỉ có ý nghĩa khi SG/NACL/OS máy đích cho phép.
ping -c 4 10.20.1.20

# Thử cổng TCP nghiệp vụ trên service test thật đang lắng nghe.
# nc cần cài sẵn hoặc dùng công cụ tương đương.
nc -vz -w 3 10.20.1.20 3306

# Nếu thử HTTP(S), cần endpoint ứng dụng thực.
curl --connect-timeout 5 --max-time 10 -v http://10.30.1.30:8080/health
~~~

Ví dụ PowerShell trên Windows ECS:

~~~powershell
Test-NetConnection -ComputerName 10.20.1.20 -Port 3306
~~~

Lệnh trên **không phải kết quả chạy thật**; IP và cổng phải thay theo môi trường lab. Nếu port 3306 không có service lắng nghe thì connection refused có thể chứng minh đường mạng đến host, nhưng **không** chứng minh kết nối database thành công.

### 11.2. Dùng Reachability Analyzer và logs

- **Network Intelligence Service (NIS) Reachability Analyzer** giúp phân tích cấu hình đường mạng, route, SG/NACL, peering để tìm chỗ không tới được mà không nhất thiết gửi lưu lượng thật.
- Với CEN, xem **Network Topology**, trạng thái VPC attachments, **TR route table**, route conflict và **CEN flow logs** nếu Region/sản phẩm hỗ trợ.
- Với lưu lượng và chi phí, xem chỉ số **monitoring/metering** của VPC connection trên TR và đối chiếu CloudMonitor.
- **ActionTrail** giúp truy nguyên ai đổi route, attachment hoặc SG khi cấu hình và API tương ứng được ghi nhận.
- Thu **thời điểm, nguồn IP/vSwitch/SG, đích IP/cổng, VPC/route table ID, attachment ID và hướng lưu lượng** khi mở ticket.

### 11.3. Runbook khoanh vùng từ ngoài vào trong

| Triệu chứng | Nguyên nhân hay gặp | Nơi kiểm tra |
| --- | --- | --- |
| Tạo Peering không thành công | CIDR chồng lấn, thiếu quyền, khác account chưa Accept | VPC Peering, RAM, account nhận |
| Peering Active nhưng không kết nối được | Thiếu tuyến một chiều hoặc route đặt sai bảng | Route table vSwitch mỗi phía |
| CEN có hai attachment Active nhưng không ping được | Association/propagation sai, thiếu tuyến VPC→TR | TR route tables, VPC route tables |
| Một số subnet đi được, subnet khác không | vSwitch dùng route table khác; CIDR overlap từng phần | vSwitch, route conflict |
| Traffic chỉ đi một chiều | Route quay về thiếu hoặc NACL chặn gói trả lời | Route hai chiều, SG/NACL, firewall |
| TCP timeout nhưng ICMP được | Cổng bị chặn hoặc server không lắng nghe | SG, NACL, host firewall, service port |
| Sau khi thêm peering bắt đầu lỗi | Route giữa peering và CEN chồng lấn/ưu tiên khác | System/custom routes, route conflict |
| CEN cross-account đã ủy quyền nhưng không đi được | Hai VPC chưa attach cùng CEN/TR, thiếu tuyến | CEN instance/Region/TR/attachment |
| Độ trễ tăng ở một AZ | ENI TR nằm AZ khác hoặc đường đi vòng | AZ/vSwitch gắn TR, latency từng AZ |
| Bật route sync rồi mất đường mạng | Route mới/rút route, quota, đổi TR route table | Đồng bộ route, quota, diff trước/sau |
| Chi phí tăng khi thêm VPC | Phí connection + data forwarding của Enterprise Edition TR | Báo giá, metering, payer account |

**Quy trình kết luận:** xác nhận `source → destination` cụ thể, xem route trên vSwitch nguồn, TR/peering, vSwitch đích, chiều về, cuối cùng SG/NACL/host/service. Một `timeout` đơn lẻ chưa đủ khẳng định lỗi CEN.

## 12. CEN route conflict và CIDR trùng lặp

Alibaba Cloud có thể báo **Route Conflict** trên VPC hoặc CEN khi:

- Hai VPC có **CIDR hoặc vSwitch CIDR trùng** và được kết nối cùng CEN.
- VPC đồng thời dùng CEN và VPC Peering có **route đích chồng lấn** (chi tiết ưu tiên/ảnh hưởng khác nhau theo Basic/Enterprise Edition).
- Vượt **route quota** hoặc cấu hình mạng có nhiều prefix trùng.

Hướng xử lý:

1. Xác định route xung đột, CIDR gốc và vSwitch sử dụng CIDR.
2. Nếu hai VPC overlap, ưu tiên thiết kế lại CIDR hoặc di trú. Không thêm một route `/16` trùng để “ghi đè”.
3. Nếu peering và CEN cùng tồn tại, xem **system route** và **custom route**, độ đặc hiệu prefix và quy tắc ưu tiên của phiên bản.
4. Nếu quota hết, xem CloudMonitor system event hoặc Quota Center; tránh nhân bản tuyến không cần thiết.
5. Nếu dùng NAT Gateway, xác nhận luồng một/nhiều chiều và nguyên tắc dịch địa chỉ.

Không trộn Peering và CEN vào cùng một cặp mạng mà không ghi lại **ý định route**: đường song song có thể gây bất đối xứng và khó debug.

## 13. Khả năng sẵn sàng và vận hành thay đổi

### 13.1. Nhiều AZ

Đối với Enterprise Edition TR trong Region đa AZ, Alibaba Cloud yêu cầu vSwitch tại **hai AZ được hỗ trợ** khi tạo VPC connection. Mỗi vSwitch dùng IP cho ENI của TR; chọn các AZ/vSwitch đang chứa workload để tránh đường đi qua AZ khác gây tăng độ trễ. Kiểm tra subnet còn đủ IP và khả năng một AZ mất điện/mạng.

Với VPC Peering, tính sẵn sàng ứng dụng còn phụ thuộc số ECS, database, load balancer và AZ bố trí. Kết nối mạng tốt không cứu hệ thống có toàn bộ instance trong một AZ lỗi.

### 13.2. Quy trình thay đổi an toàn

- Đổi **TR route table association** khi có route synchronization làm thay đổi route đồng bộ.
- **Tắt route synchronization** có thể rút tất cả route đã đồng bộ.
- Thay vSwitch của VPC connection có thể gây gián đoạn ngắn; đọc cảnh báo sản phẩm.
- Xóa peering/attachment hoặc sửa route trên production có thể làm mất đường giữa hệ thống.

Trước khi đổi: lưu cấu hình route và sơ đồ dependency, duyệt cửa sổ bảo trì, chuẩn bị rollback, giám sát metric và connectivity test từ nhiều điểm. Sau thay đổi: kiểm tra **đường đi** và **đường về**, TCP nghiệp vụ, metrics/flow logs, cập nhật tài liệu mạng.

### 13.3. Giám sát định kỳ

Theo dõi trạng thái connection, route synchronization, route conflicts, dropped traffic, packet loss, latency p95/p99 giữa các AZ, lỗi ứng dụng và tăng trưởng dung lượng mạng. Gắn nhãn VPC/attachment theo ứng dụng, môi trường, account và chủ sở hữu để phân bổ chi phí.

## 14. Mô hình chi phí và cách lựa chọn

Với **VPC Peering cùng Region**, tài liệu sản phẩm hiện hành nêu **không tính phí peering** dù cùng hay khác account. Tuy nhiên ECS, endpoint, log, đường truyền và sản phẩm phụ trợ khác vẫn có thể phát sinh chi phí riêng.

Với **Enterprise Edition TR**, kịch bản cùng Region có ít nhất hai nhóm phí: **connection** và **data forwarding**. Xác định **payer account** khi gắn VPC khác account. Không đưa **bandwidth plan liên Region** vào ước tính khi thiết kế chỉ cùng Region.

Mô hình TCO tham khảo (không phải hóa đơn chính thức):

~~~text
TCO_network_per_month =
  recurring_connection_fees
  + traffic_forwarding_fees
  + private_endpoint_or_NAT_fees_if_used
  + monitoring_and_log_retention
  + network_inspection_and_operations
~~~

| Mẫu nhu cầu | Phương án nên đánh giá | Đánh đổi |
| --- | --- | --- |
| 2 VPC, 1 luồng giao tiếp, tiết kiệm | Peering | Route hai chiều, không transit |
| 5–20 VPC, nhiều account, route tập trung | CEN Enterprise Edition TR | Phí connection/traffic, cần quản trị propagation/association |
| Nhiều VPC chỉ cần một API từ shared | PrivateLink | Kiểm tra endpoint service, DNS, giá và quyền |
| VPC trùng CIDR | Đổi CIDR/di trú; cân nhắc NAT khi cần | NAT tăng phức tạp và mất tính trong suốt IP |
| Yêu cầu inspection tập trung | CEN/TR, VPC bảo mật, firewall | Cần đường đối xứng, HA, route, chi phí |

Khi chuyển Peering sang CEN, so sánh số cặp kết nối, tần suất thêm/bớt VPC, nhu cầu cô lập, lưu lượng và công sức vận hành. Đừng chỉ đếm giá thuê kết nối: xử lý route conflict cũng tốn thời gian.

## 15. Case study: VPC ứng dụng, dữ liệu và nền tảng chung

**Tình huống giả định:** nền tảng bán hàng tại Alibaba Cloud Singapore có:

- `vpc-app`: API chạy trên ECS/ACK.
- `vpc-data`: ECS giả lập kho dữ liệu; dịch vụ DB được cấp endpoint phù hợp.
- `vpc-shared`: DNS và monitoring.
- `vpc-dev`: môi trường học tập/thử nghiệm.

**Yêu cầu:** API cần TCP tới dịch vụ dữ liệu; monitoring cần metrics từ app/data; dev chỉ dùng dịch vụ chung, không nhìn thấy data production; network team quản lý nhiều account.

Thiết kế đề xuất:

1. Giữ CIDR không chồng lấn: app `10.10.0.0/16`, data `10.20.0.0/16`, shared `10.30.0.0/16`, dev `10.40.0.0/16`.
2. Dùng **CEN Enterprise Edition TR** trong network-hub account cùng Region, có ủy quyền từ member VPC.
3. Gắn mỗi VPC qua attachment, chọn AZ phù hợp, tổ chức TR route table theo miền bảo mật.
4. Đảm bảo tuyến trả lời giữa app/data/shared nhưng không quảng bá tuyến data tới TR route table dev. **Không** chỉ dựa vào absence of route nếu có tuyến RFC 1918 tổng quát trên VPC; rà next hop/TR table cùng SG/NACL.
5. SG dữ liệu chỉ mở cổng DB từ subnet app cần; SG shared chỉ mở cổng dịch vụ; giữ host firewall, DB auth/TLS.
6. Dùng NIS Reachability Analyzer, TCP tests, CEN topology/flow logs chứng minh luồng hợp lệ và **dev → data** bị chặn.
7. Theo dõi phí, Route Conflict, thay đổi route và thời gian phản hồi.

### Bảng acceptance test

| Test | Nguồn | Đích/cổng | Kỳ vọng |
| --- | --- | --- | --- |
| A1 | ECS app | ECS mock DB `10.20.1.20:3306` | Được phép |
| A2 | ECS data | ECS app, cổng health | Theo matrix, có thể chặn kết nối mới; traffic trả lời A1 vẫn hoạt động |
| A3 | ECS app | Shared metrics `10.30.1.30:8080` | Được phép nếu service lắng nghe |
| A4 | ECS dev | ECS mock DB `10.20.1.20:3306` | Bị chặn |
| A5 | ECS dev | Shared metrics được duyệt | Được phép |
| A6 | ECS app sau khi tắt một AZ lab | Dịch vụ dự phòng AZ khác | Hoạt động trong RTO đã định |

Kết quả kiểm thử phải ghi **cấu hình và bằng chứng môi trường lab**, không dùng độ trễ hoặc trạng thái thành công trong tài liệu Alibaba Cloud làm số đo thật.

## 16. Bài tập tự thực hành

Cho bốn VPC cùng Region:

~~~yaml
# Dữ liệu bài tập, không phải manifest cấu hình trực tiếp cho Alibaba Cloud.
region: ap-southeast-1
vpcs:
  - { name: app, cidr: 10.11.0.0/16 }
  - { name: data, cidr: 10.12.0.0/16 }
  - { name: shared, cidr: 10.13.0.0/16 }
  - { name: sandbox, cidr: 10.14.0.0/16 }
requirements:
  - app -> data: TCP 3306
  - app -> shared: TCP 443
  - sandbox -> shared: TCP 443
  - sandbox -> data: DENY
~~~

**Nhiệm vụ:**

1. Vẽ sơ đồ **CEN TR** với bốn attachment và ít nhất hai TR route table. Ghi association và propagation.
2. Viết bảng tuyến cần ở vSwitch app, data, shared, sandbox; giải thích đường về và nguy cơ các tuyến `10.0.0.0/8`.
3. Soạn **test matrix** với source IP, destination IP, TCP port, SG/NACL và cả hai chiều.
4. Giả sử `sandbox` và `data` cùng CIDR `10.14.0.0/16`: nêu vì sao trực tiếp thất bại và hai cách thay đổi kiến trúc.
5. Nếu mỗi VPC khác account: ai ủy quyền, ai tạo attachment, ai thanh toán?
6. So sánh số Peering cần cho **4 VPC full mesh** với số TR attachment; giải thích route và chi phí.
7. Viết runbook 6–10 bước cho lỗi “mọi attachment Active nhưng app không truy cập được data”.

**Tiêu chí đạt:** không CIDR overlap; hiểu VPC-to-TR, association, propagation, return route; nêu SG/NACL; phân đoạn sandbox/data hợp lý; biết non-transitive peering, phí intra-region và kiểm thử tích cực/tiêu cực.

## 17. Câu hỏi tự kiểm tra

**1. Hai VPC cùng Region có mặc nhiên ping nhau bằng private IP không?** Không. Cần peering hoặc CEN với route và bộ lọc mạng phù hợp.

**2. Tại sao A peering B, B peering C nhưng A không tới C?** Peering **không hỗ trợ transitive routing**; phải tạo A–C hoặc dùng kiến trúc khác.

**3. CEN đã có hai attachment nhưng vẫn không truyền được dữ liệu?** Kiểm tra CIDR, attachment, TR association/propagation, tuyến VPC→TR, đường về và SG/NACL.

**4. TR route propagation có tự thêm mọi route vào VPC route table không?** Không. Propagation vào TR khác với tuyến trong VPC; route synchronization hoặc auto-add/manual route là thao tác khác.

**5. SG mở TCP 443 ở VPC đích đã đủ chưa?** Chưa. Cần route, chiều về, NACL/host firewall và dịch vụ đang lắng nghe, cùng xác thực ứng dụng.

**6. Vì sao CIDR không nên chồng lấn?** Router không thể phân biệt chính xác đích cùng prefix nếu không có chiến lược NAT hoặc đổi kiến trúc.

**7. Kết nối hai VPC cùng Region bằng Enterprise Edition TR có phí không?** Có, connection và data forwarding. Peering intra-region hiện được tài liệu nêu miễn phí peering.

**8. CEN có thay TLS/DB authentication không?** Không. CEN tạo đường mạng; tầng ứng dụng vẫn cần quyền, mã hóa và audit.

## 18. Tài liệu Alibaba Cloud để kiểm chứng trước khi triển khai

Các nguồn chính thức sau mô tả bước và giới hạn theo phiên bản. Tên console, quota, Region hỗ trợ và giá có thể đổi; đối chiếu đúng account và ngày triển khai.

1. [CEN – Connect VPCs in the same region](https://www.alibabacloud.com/help/en/cen/getting-started/connect-vpcs-in-same-region-with-transit-router): lab kết nối VPC cùng Region qua TR.
2. [CEN – Create a VPC connection](https://www.alibabacloud.com/help/en/cen/user-guide/connect-vpcs): ENI/vSwitch, AZ, cross-account, advanced settings và route mặc định.
3. [CEN – How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work): Enterprise Edition và Basic Edition.
4. [CEN – Associated forwarding](https://www.alibabacloud.com/help/en/cen/user-guide/associated-forwarding): attachment association với TR route table.
5. [CEN – Route synchronization](https://www.alibabacloud.com/help/en/cen/user-guide/route-synchronization): đồng bộ route từ TR xuống network instance, quota và cảnh báo.
6. [CEN – Configure route entries for a network instance](https://www.alibabacloud.com/help/en/cen/user-guide/configure-a-route-for-a-network-instance): tuyến thủ công cho VPC/VBR.
7. [VPC – VPC peering connection](https://www.alibabacloud.com/help/en/vpc/vpc-peer-to-peer-connection): cùng Region, cross-account, tuyến hai chiều, non-transitive, Reachability Analyzer và giá.
8. [CEN – Troubleshoot route conflict](https://www.alibabacloud.com/help/en/cen/why-does-a-vpc-route-table-or-cen-prompt-the-route-conflict-error-message): xung đột CIDR/peering/CEN và quota.
9. [CEN – Why VPCs in different accounts cannot communicate](https://www.alibabacloud.com/help/en/cen/why-do-vpcs-within-different-alibaba-cloud-accounts-fail-to-access-each-other-after-the-required-authorization-is-completed): cross-account authorization.
10. [CEN – FAQ about billing](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules-faq): phí connection/data forwarding, Basic Edition.
11. [VPC – Access control](https://www.alibabacloud.com/help/en/vpc/access-control): SG stateful và NACL stateless.
12. [PrivateLink – Overview](https://www.alibabacloud.com/help/en/privatelink/what-is-a-private-network-connection): truy cập dịch vụ so với kết nối mạng.
13. [CEN – View network instance connections](https://www.alibabacloud.com/help/en/cen/user-guide/view-network-instance-connections): trạng thái, monitoring và route association.

**Điểm cần mang sang bài tiếp theo:** thiết kế nhiều VPC bắt đầu từ **địa chỉ không trùng**, chọn **topology**, xây dựng **định tuyến hai chiều**, áp dụng **kiểm soát lưu lượng**, đo **khả năng kết nối** và theo dõi **chi phí**. Các nguyên tắc này tiếp tục đúng khi thêm mạng on-premises hoặc liên Region, nhưng cần xem sản phẩm và giới hạn riêng từng kịch bản.
