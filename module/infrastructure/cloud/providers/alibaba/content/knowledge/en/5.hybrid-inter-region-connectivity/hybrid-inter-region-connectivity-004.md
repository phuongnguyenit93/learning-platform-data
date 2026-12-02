# Định tuyến giữa nhiều region và nhiều tài khoản trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Trong chương **Kết nối lai và liên vùng** của module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách kết nối những hệ thống Alibaba Cloud nằm ở các **region** và **tài khoản** khác nhau. Đây là nền tảng để doanh nghiệp mở rộng ứng dụng dùng VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ sự kiện, đồng thời giữ được phân đoạn bảo mật, quan sát đường truyền và kiểm soát chi phí.

Một ứng dụng thực tế có thể phân bố như sau:

- Hệ thống giao dịch hoạt động trong VPC sản xuất thuộc tài khoản A tại Hong Kong.
- Dịch vụ đối tác nằm trong VPC riêng thuộc tài khoản B tại Singapore.
- Hạ tầng phân tích dữ liệu thuộc tài khoản C, cũng tại Singapore, phải được tách khỏi hệ thống giao dịch.
- Trung tâm dữ liệu của doanh nghiệp kết nối tới Alibaba Cloud qua VPN hoặc đường truyền chuyên dụng.

Từng mạng có địa chỉ và người quản lý riêng. Yêu cầu không chỉ là “các mạng nhìn thấy nhau”, mà là **định tuyến đúng nguồn và đích, chỉ công bố các mạng cần thiết, không biến mọi VPC thành một miền tin cậy chung**.

Sau bài học, người học có thể:

1. Phân biệt **region**, **VPC**, **vSwitch**, **tài khoản Alibaba Cloud** và ranh giới định tuyến.
2. Chọn giữa **VPC Peering Connection**, **Cloud Enterprise Network (CEN)** với **Transit Router (TR)** và các lựa chọn kết nối lai cho một bài toán cụ thể.
3. Giải thích các bước chuyển tiếp gói tin qua **route table của VPC**, **TR route table**, **attachment** và **inter-region connection**.
4. Thiết kế **association**, **route propagation**, route tĩnh và phân đoạn mạng theo mức độ tin cậy.
5. Phân tích điều kiện cần để kết nối VPC **khác tài khoản** an toàn, kể cả quyền cho phép tạo liên kết.
6. Lập kế hoạch CIDR không trùng lặp, phòng tránh đường bất đối xứng, chặn truy cập trái phép và tính trước chi phí liên vùng.
7. Kiểm tra hai chiều kết nối, xử lý lỗi định tuyến và lập runbook vận hành.

Bài trình bày nguyên tắc thiết kế và các sơ đồ **minh họa**. Tính năng và thao tác cụ thể của Alibaba Cloud có thể thay đổi theo loại TR, region, mạng nguồn, quyền tài khoản và phiên bản dịch vụ; cần đối chiếu tài liệu chính thức của từng sản phẩm trước khi triển khai.

## 2. Region, tài khoản và ranh giới mạng không đồng nghĩa

### 2.1. Region và Availability Zone

**Region** là vùng địa lý triển khai dịch vụ Alibaba Cloud, thường gồm một hoặc nhiều **Availability Zone (AZ)**. Một **VPC** thuộc một region cụ thể; các vSwitch nằm trong VPC và gắn với AZ. Việc mở rộng từ hai AZ trong cùng region sang hai region khác nhau đòi hỏi thiết kế mạng liên vùng.

Ví dụ:

| Thành phần | Vị trí | Vai trò |
| --- | --- | --- |
| VPC-HK-PROD | Region Hong Kong | Ứng dụng giao dịch |
| VPC-SG-SERVICE | Region Singapore | API dịch vụ đối tác |
| VPC-SG-ANALYTICS | Region Singapore | Phân tích dữ liệu |
| Trung tâm dữ liệu | Mạng doanh nghiệp | Hệ thống legacy |

**Cùng region** không có nghĩa hai VPC tự kết nối. **Khác region** cũng không có nghĩa không thể kết nối bằng IP riêng: có thể thiết lập mạng liên vùng khi chọn đúng sản phẩm, tuyến và chính sách.

### 2.2. Tài khoản Alibaba Cloud là ranh giới quản trị

Hai VPC thuộc hai tài khoản khác nhau được quản lý theo quyền sở hữu riêng. Khi một tài khoản cho tài khoản khác kết nối VPC của mình, cần quy trình **ủy quyền/đồng ý** phù hợp và quyền RAM cho người thực hiện.

Không nên nhầm:

- **Quyền cấu hình:** Ai được tạo kết nối, gắn VPC, sửa route table hoặc phê duyệt tài nguyên khác tài khoản?
- **Quyền chuyển tiếp:** Khi attachment đã được tạo, route nào được chấp nhận và công bố?
- **Quyền truy cập ứng dụng:** Gói tin được định tuyến tới đích rồi, Security Group, ACL, firewall, xác thực dịch vụ và quyền dữ liệu có cho phép không?

Ví dụ, chủ tài khoản B đồng ý gắn VPC-SG-SERVICE vào một CEN do A quản lý **không có nghĩa mọi ECS của A được truy cập mọi cổng của B**. Cần quản lý cả route và quy tắc bảo mật tại từng nơi.

### 2.3. Mạng điều khiển và mạng dữ liệu

**Control plane** là nơi tạo attachment, khai báo route, phê duyệt liên kết và đặt chính sách. **Data plane** là nơi gói tin ứng dụng thật đi qua. Có thể có attachment và route được cấu hình thành công ở control plane nhưng kết nối TCP vẫn thất bại vì chiều về, SG, firewall hoặc DNS.

Mô hình kiểm tra:

~~~mermaid
flowchart TD
    A["Người quản trị và quyền RAM"] --> B["Cấu hình CEN/TR/Peering/route"]
    B --> C["Control plane tạo đường chuyển tiếp"]
    D["Ứng dụng ở VPC nguồn"] --> E["Data plane: VPC route -> attachment -> liên vùng -> VPC đích"]
    C -. "Cung cấp cấu hình cho" .-> E
    E --> F["SG / ACL / firewall / dịch vụ đích"]
    F --> G["Ứng dụng nhận request và gửi response"]
~~~

## 3. Lựa chọn cách kết nối VPC

Không phải mọi kiến trúc cần một mạng hub lớn. Chọn mô hình dựa trên số VPC, số region, quyền sở hữu, nhu cầu chia sẻ tuyến và chi phí.

| Lựa chọn | Trường hợp phù hợp | Đặc điểm cần lưu ý |
| --- | --- | --- |
| **VPC Peering Connection** | Cặp VPC có nhu cầu kết nối trực tiếp, tương đối đơn giản | Cấu hình peering và route ở cả hai phía; peering không tạo chuyển tiếp trung gian tự động qua VPC thứ ba |
| **CEN với Transit Router** | Nhiều VPC, nhiều region, nhiều tài khoản hoặc mở rộng tới mạng doanh nghiệp | Quản lý attachment và route table theo mạng trung tâm; cần thiết kế association/propagation và chi phí |
| **VPN Gateway / IPsec-VPN** | Kết nối mạng doanh nghiệp với Alibaba Cloud qua đường Internet mã hóa; có thể là kết nối dự phòng | Phải xem khả năng tương thích thiết bị, băng thông, dự phòng, định tuyến tĩnh hoặc động |
| **Express Connect và kết nối liên quan** | Kết nối lai qua đường truyền chuyên dụng, yêu cầu hiệu năng hoặc chính sách riêng | Cần thiết kế thiết bị/đường truyền, BGP hoặc route, SLA, dự phòng và chi phí |
| **Kết nối qua dịch vụ ứng dụng** | Chỉ cần gọi API/nhận sự kiện, không cần định tuyến IP toàn mạng | Có thể giảm yêu cầu mạng liên vùng; cần kiểm soát xác thực và chi phí truyền dữ liệu |

**VPC peering** thường phù hợp khi chỉ cần đường trực tiếp giữa một vài VPC. Với nhiều VPC, nếu tạo kết nối mesh, số lượng cặp tăng nhanh. Với **n** VPC cần liên thông từng cặp, số kết nối tối đa của mesh đầy đủ là:

\[
\frac{n(n-1)}{2}
\]

Ví dụ 6 VPC có thể cần đến 15 liên kết trực tiếp. Đây là lý do mô hình trung tâm như CEN/TR được cân nhắc, nhưng không có nghĩa tất cả các VPC được gắn vào TR phải nhìn thấy nhau.

**Không giả định tính bắc cầu của peering:** VPC-A peering với VPC-B và VPC-B peering với VPC-C không tự làm VPC-A truy cập VPC-C thông qua VPC-B. Để kết nối nhiều chặng qua trung tâm, dùng sản phẩm có khả năng định tuyến trung chuyển được hỗ trợ và cấu hình rõ ràng.

## 4. CEN và Transit Router: thành phần của kiến trúc nhiều vùng

**Cloud Enterprise Network (CEN)** là dịch vụ mạng giúp tổ chức kết nối các mạng riêng trên Alibaba Cloud và các mạng ngoài đám mây theo khả năng hỗ trợ. **Transit Router (TR)** đóng vai trò định tuyến trung tâm, thường được triển khai theo region và liên kết với những mạng được attach.

Những khái niệm chính:

| Khái niệm | Mục đích |
| --- | --- |
| **CEN instance** | Phạm vi quản lý một mạng doanh nghiệp gồm các region và attachment liên quan |
| **Transit Router** | Điểm trung chuyển định tuyến trong một region |
| **VPC attachment** | Kết nối một VPC với TR khi loại VPC/region và cấu hình hỗ trợ |
| **Other network attachment** | Kết nối tới loại mạng khác được hỗ trợ như VBR, VPN/CCN hoặc khả năng mở rộng tương ứng |
| **Inter-region connection** | Kết nối các TR ở những region khác nhau, có băng thông/chi phí theo mô hình dịch vụ |
| **TR route table** | Xác định hướng chuyển tiếp đến prefix/attachment đích cho các gói đi vào TR |
| **Association** | Chọn TR route table dùng để tra cứu lưu lượng đến từ một attachment theo mô hình TR được hỗ trợ |
| **Route propagation** | Kiểm soát việc tuyến của attachment được quảng bá/học vào những TR route table nào, theo cơ chế sản phẩm |
| **VPC route table** | Quyết định gói rời vSwitch/VPC theo next hop nào, ví dụ đến TR tương ứng |

Tài liệu Alibaba Cloud phân biệt các thế hệ/chế độ Transit Router, trong đó **Enterprise Edition Transit Router** hỗ trợ các khả năng quản lý route table linh hoạt. Cách tạo association, bật propagation và cấu hình liên kết khác nhau theo loại TR; không áp dụng một quy trình máy móc cho mọi region.

### 4.1. Topology hai region

~~~mermaid
flowchart LR
    subgraph HK["Hong Kong region"]
      V1["VPC-HK-PROD\n10.16.0.0/16"]
      TR1["TR-HK\nRoute tables"]
      V1 <-->|"VPC attachment"| TR1
    end
    subgraph SG["Singapore region"]
      TR2["TR-SG\nRoute tables"]
      V2["VPC-SG-SERVICE\n10.24.0.0/16"]
      V3["VPC-SG-ANALYTICS\n10.32.0.0/16"]
      TR2 <-->|"VPC attachment"| V2
      TR2 <-->|"VPC attachment"| V3
    end
    TR1 <-->|"Inter-region connection"| TR2
~~~

Sơ đồ thể hiện **các liên kết có thể cấu hình**, chưa xác nhận VPC-HK-PROD, VPC-SG-SERVICE và VPC-SG-ANALYTICS được phép trao đổi mọi lưu lượng. Quyết định nằm ở **bảng định tuyến của VPC/TR và chính sách bảo mật**.

### 4.2. Gói tin qua nhiều lớp route table

Để ECS nguồn ở Hong Kong gọi ECS đích tại Singapore qua CEN/TR, thường cần:

1. Route của **VPC nguồn** đưa địa chỉ đích ngoài VPC sang TR hoặc next hop được sản phẩm quy định.
2. TR tại region nguồn có route cho mạng đích đi qua **inter-region connection**.
3. TR region đích có route đến **VPC attachment đích**.
4. Route của VPC đích hỗ trợ **đường phản hồi** về mạng nguồn qua TR.
5. SG, network ACL, firewall và ứng dụng ở hai đầu cho phép đúng luồng.

**Attachment tồn tại không thay thế route table.** Nếu các thành phần nằm đúng vùng nhưng thiếu một route, gói vẫn có thể không đến đích hoặc không trở về được.

## 5. Cách đọc route: destination, next hop và ưu tiên

Bảng định tuyến là tập các ánh xạ từ **destination prefix** sang **next hop**. Ví dụ:

| Prefix đích | Next hop dự kiến | Ý nghĩa |
| --- | --- | --- |
| 10.16.0.0/16 | Local route | Mạng nội bộ VPC-HK-PROD |
| 10.24.0.0/16 | TR-HK | Lưu lượng tới VPC dịch vụ tại Singapore |
| 10.32.0.0/16 | Không có route được công bố | Không định tuyến trực tiếp từ PROD tới ANALYTICS |
| 0.0.0.0/0 | Next hop egress được phê duyệt nếu cần | Route mặc định, không dùng để thay tuyến liên vùng nếu không có thiết kế rõ |

Các route mẫu mô tả **đường đi mong muốn**; cách khai báo next hop cụ thể phụ thuộc giao diện, loại route table và mô hình CEN/TR.

Khi có nhiều route cùng khớp một IP, nguyên tắc IP routing phổ biến là **longest prefix match**: prefix cụ thể nhất được ưu tiên. Ví dụ nếu cùng tồn tại:

~~~text
10.24.0.0/16    -> next-hop-A
10.24.20.0/24   -> next-hop-B
~~~

thì gói đến **10.24.20.25** khớp cả hai prefix và đi theo tuyến **/24** theo quy tắc khớp tiền tố dài nhất. Tuy nhiên, cùng prefix có thể liên quan mức ưu tiên của loại route, trạng thái học tuyến và cơ chế giải quyết xung đột riêng của CEN/TR. Không xem longest prefix match là toàn bộ quy tắc ưu tiên khi quản trị route control plane.

### 5.1. Tách route tại VPC và TR

**VPC route table** là nơi các instance trong vSwitch xác định next hop khi gửi gói ra mạng ngoài VPC. **TR route table** là nơi TR chọn attachment hoặc inter-region connection cho lưu lượng đến TR.

Một cấu hình có đủ route trong TR nhưng không có route trong VPC nguồn vẫn thất bại: ECS không gửi gói sang TR. Ngược lại, VPC có route đến TR nhưng TR thiếu route đích cũng không thành công.

### 5.2. Đường đi phải có chiều về

Đối với TCP, luồng request:

~~~text
SRC 10.16.10.10:52340
    -> DST 10.24.20.30:443
~~~

cần đường phản hồi:

~~~text
SRC 10.24.20.30:443
    -> DST 10.16.10.10:52340
~~~

Vì vậy phải đánh giá route **từ nguồn đến đích** và **từ đích về nguồn**. Một ACL stateless có thể còn yêu cầu rule chiều phản hồi tới ephemeral port. Nếu dùng NAT hoặc firewall stateful ở giữa, đường đi bất đối xứng có thể khiến thiết bị không nhận diện đúng trạng thái kết nối.

## 6. Association và propagation trong Transit Router

Trong thiết kế TR hỗ trợ nhiều route table, hai thao tác dễ bị nhầm là **association** và **route propagation**.

### 6.1. Association chọn bảng tra cứu cho lưu lượng vào

Khi một VPC attachment gửi gói vào TR, TR cần biết dùng bảng định tuyến nào để quyết định next hop. **Association** liên kết attachment với route table phục vụ mục đích này theo khả năng của loại TR.

Câu hỏi của association là: **“Gói từ attachment này sẽ tra cứu ở bảng nào?”**

Ví dụ: attachment của **VPC-HK-PROD** được gắn với bảng **RT-PROD**; bảng này có route tới **10.24.0.0/16** nhưng không có route tới **10.32.0.0/16**. Như vậy RT-PROD chỉ biểu đạt đường tới VPC dịch vụ.

### 6.2. Propagation quyết định tuyến nào được học

**Route propagation** xác định liệu route từ một attachment được học/công bố vào TR route table nào. Nó phục vụ việc cập nhật thông tin mạng cho bảng định tuyến, không trực tiếp đồng nghĩa đã mở quyền ứng dụng.

Câu hỏi của propagation là: **“Route mà attachment quảng bá sẽ xuất hiện trong bảng nào?”**

Ví dụ: prefix **10.24.0.0/16** từ phía VPC-SG-SERVICE được cung cấp qua các thành phần CEN/TR tới bảng mà VPC-HK-PROD dùng để tra cứu. Việc này không buộc prefix của **VPC-SG-ANALYTICS** cũng phải được học.

**Quan trọng:** Một số route có thể cần tạo tĩnh, và route liên vùng có quy tắc học/truyền khác route nội vùng. Khi sử dụng chính thức, xác nhận các bước truyền tuyến qua inter-region connection, trạng thái advertisement, khả năng route filter/map, tình trạng route bị từ chối và chính sách của từng phiên bản TR.

### 6.3. Minh họa phân tách prod và analytics

~~~mermaid
flowchart TD
    PROD["Attachment PROD"] --> RTP["Association: RT-PROD"]
    RTP --> SVC["Route 10.24.0.0/16 qua Singapore"]
    RTP -. "Không có route analytics" .-> NO["10.32.0.0/16 không khả dụng"]
    ANA["Attachment ANALYTICS"] --> RTA["Association: RT-ANALYTICS"]
    RTA --> SHARED["Chỉ học những prefix được phê duyệt"]
~~~

Ngay cả khi cùng một CEN instance, doanh nghiệp có thể cần route table khác nhau cho mạng production, analytics, shared services hoặc môi trường kiểm thử. Tuy nhiên, **route table riêng không tự bảo đảm cách ly tuyệt đối** nếu còn route khác, attachment liên tài khoản khác hoặc mạng trung gian cho phép chuyển tiếp. Phải kiểm thử từ nhiều nguồn và kết hợp Security Group/firewall.

### 6.4. Route tĩnh và route học tự động

| Khía cạnh | Route tĩnh | Route được học/propagate |
| --- | --- | --- |
| Cách tạo | Khai báo prefix và next hop cụ thể | Học từ attachment hay cơ chế route propagation được hỗ trợ |
| Mức kiểm soát | Rõ đường đi do người quản trị quyết định | Có thể cập nhật khi kết nối hoặc prefix thay đổi |
| Rủi ro | Quên cập nhật khi topology đổi; next hop lỗi | Học nhầm prefix, truyền quá rộng hoặc gặp xung đột route |
| Kiểm tra | Đối chiếu prefix/next hop, ưu tiên và reachability | Kiểm tra trạng thái propagation, bảng nhận route và route bị loại |

Dù chọn cách nào, phải có **inventory prefix** và quy tắc ai được phép công bố tuyến nào.

## 7. Kế hoạch IP và xử lý CIDR trùng nhau

### 7.1. Tránh chồng lấn ngay từ đầu

Mạng liên vùng thường gặp vấn đề **overlapping CIDR**: hai tài khoản vô tình tạo VPC cùng dải **10.0.0.0/16**. Khi kết nối, hệ thống định tuyến có thể không phân biệt được đích; một số sản phẩm hoặc loại attachment có thể không cho phép kết nối các mạng xung đột.

Ví dụ hoạch định:

| Mạng | CIDR ví dụ | Chủ sở hữu |
| --- | --- | --- |
| VPC-HK-PROD | 10.16.0.0/16 | Account A |
| VPC-SG-SERVICE | 10.24.0.0/16 | Account B |
| VPC-SG-ANALYTICS | 10.32.0.0/16 | Account C |
| On-premises HQ | 172.20.0.0/16 | Network team |
| VPC staging dự kiến | 10.48.0.0/16 | Account A |

Các mạng không chồng lấp và còn khoảng trống để thêm vSwitch hoặc VPC mới. Khi thiết kế thực tế, không cấp cả khối **10.0.0.0/8** cho mọi bên nếu nhu cầu chỉ là vài prefix nhỏ.

### 7.2. Vì sao trùng CIDR không thể sửa bằng một route mới?

Giả sử tài khoản A và B đều có **10.16.0.0/16**. Nếu một máy trong A cần gọi **10.16.2.10** của B, cùng địa chỉ đích đó có thể được hiểu là mạng nội bộ của A. Route local trong VPC và quy tắc định tuyến có thể ngăn việc gửi gói ra CEN theo mong muốn. Thêm static route tùy tiện có thể phá kết nối nội bộ hoặc bị giới hạn bởi loại route.

Các hướng giải quyết thường được cân nhắc:

- **Đổi địa chỉ IP** cho VPC/ứng dụng ở một phía khi còn có thể.
- **Phân tách các mạng** và chuyển sang tương tác ở cấp dịch vụ qua endpoint/API thay vì định tuyến thẳng.
- **NAT/address translation** ở một kiến trúc được Alibaba Cloud hỗ trợ và đã kiểm chứng, nếu thực sự không thể đổi CIDR; phải giải quyết cả định tuyến hai chiều, mapping IP, quan sát và chi phí.

Không mặc định CEN/TR tự hỗ trợ NAT trùng CIDR chỉ vì kết nối được tạo thành công. NAT phải được cấu hình ở sản phẩm/điểm mạng phù hợp và được kiểm thử kỹ.

### 7.3. Sổ quản lý địa chỉ IP

Doanh nghiệp nên duy trì **IPAM** hoặc bảng phân bổ CIDR gồm: tài khoản, region, VPC, địa chỉ đang sử dụng, prefix được công bố, môi trường, chủ sở hữu và kế hoạch mở rộng. Kiểm tra sự chồng lấn trước khi tạo VPC mới hoặc nhận một đối tác vào mạng trung tâm.

Lưu ý cả IPv6 nếu dịch vụ và kiến trúc sử dụng. Định tuyến IPv6, hỗ trợ attachment, route và firewall cần được xác minh riêng; không suy ra từ cấu hình IPv4.

## 8. Kết nối VPC khác tài khoản: quyền sở hữu và ủy quyền

Một tài khoản quản lý mạng trung tâm có thể kết nối tài nguyên mạng của tài khoản khác khi quy trình của Alibaba Cloud cho phép và có ủy quyền hợp lệ. Cách tạo kết nối khác tài khoản còn phụ thuộc CEN/TR, hình thức sharing/authorization, loại attachment và chính sách tổ chức.

### 8.1. Mô hình trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Chủ VPC (Account B) | Xác nhận VPC, CIDR, dữ liệu cần chia sẻ; phê duyệt cơ chế attach và route của phía mình |
| Chủ CEN/TR (Account A hoặc tài khoản network hub) | Tạo/duy trì kết nối được cấp phép, TR route table, route propagation và inter-region connection |
| Nhóm an ninh | Rà soát phạm vi truy cập, luồng được phép, phân đoạn, log và quy trình khôi phục |
| Chủ ứng dụng | Xác định endpoint, cổng, nguồn/đích và kiểm thử nghiệp vụ |
| Nhóm tài chính | Xác định tài khoản thanh toán từng thành phần, dự báo băng thông và lưu lượng |

**Cross-account attachment** chỉ nên được thực hiện sau khi chủ VPC và chủ mạng trung tâm thống nhất phạm vi kết nối. Khi một dự án kết thúc, cần cơ chế thu hồi quyền, ngắt attachment và dọn route.

### 8.2. Quy trình kết nối ở mức nguyên tắc

1. **Xác định hai tài khoản và CEN đích.** Kiểm tra account ID và VPC ID trong hệ thống quản lý được phép, tránh dán dữ liệu nhạy cảm vào tài liệu công khai.
2. **Xác minh tương thích.** Region hỗ trợ loại TR/attachment cần dùng, CIDR không xung đột, VPC và vSwitch đáp ứng điều kiện sản phẩm.
3. **Chuẩn bị quyền RAM tối thiểu.** Người quản trị chỉ được cấp khả năng tạo, xem, sửa association/propagation và attachment cần thiết; không dùng tài khoản chủ cho script.
4. **Thiết lập cơ chế cho phép khác tài khoản.** Chủ VPC cung cấp authorization hoặc cơ chế Resource Directory/resource sharing tương ứng mà sản phẩm hỗ trợ.
5. **Tạo attachment và đợi trạng thái sẵn sàng.** Ghi rõ chủ sở hữu attachment, vùng, phí liên quan và cấu hình route.
6. **Cấu hình route table VPC và TR.** Chỉ đưa vào các prefix đã được phê duyệt.
7. **Cấu hình SG, ACL và dịch vụ.** Chỉ mở cổng mà ứng dụng thật cần.
8. **Thử lưu lượng cả hai chiều và lưu bằng chứng.** Sau đó cập nhật sơ đồ và phân công vận hành.

Tên nút, vai trò người bấm xác nhận và thứ tự cấp phép trên Console có thể khác nhau. Không đoán quyền chỉ từ nhãn “Administrator” của một người dùng RAM; phải kiểm tra chính sách hiệu lực và tài liệu của tính năng kết nối khác tài khoản.

### 8.3. Tại sao quyền RAM không thay route?

Cho một RAM user quyền tạo attachment hoặc sửa route chỉ là **quyền quản trị control plane**. RAM policy đó không tự đẩy tuyến vào bảng route và không cấp kết nối TCP/443 cho mọi ECS. Ngược lại, một mạng đã kết nối được cũng không mặc nhiên cho ứng dụng đọc object OSS, cơ sở dữ liệu hoặc secret của tài khoản khác; các chính sách dữ liệu vẫn độc lập.

## 9. Luồng liên region và khả năng truyền tuyến xuyên biên giới vùng

Khi hai TR nằm ở hai region khác nhau, **inter-region connection** là thành phần kết nối chúng theo mô hình CEN được hỗ trợ. Hạ tầng này có các yêu cầu về khả năng cung cấp vùng, băng thông, chính sách định tuyến và tính phí riêng.

### 9.1. Điều kiện để lưu lượng thực sự đi qua

Kiểm tra theo thứ tự:

1. Hai vùng có TR phù hợp và được kết nối cùng kiến trúc CEN.
2. Inter-region connection tồn tại và đang hoạt động.
3. Route trong TR vùng nguồn chỉ đến đúng kết nối liên region.
4. Route trong TR vùng đích chỉ đến đúng VPC attachment đích.
5. Route phía VPC đích hỗ trợ phản hồi, và các route liên vùng chiều về có thể sử dụng.
6. Các chính sách lọc (SG, ACL, firewall) cho phép gói đi và về.

Một số cơ chế tuyến liên vùng chỉ hoạt động khi bật đúng propagation/route synchronization. Khi kết nối hiển thị **Available** nhưng bảng TR không thấy prefix cần thiết, cần xem **route advertisement**, association, propagation và quy tắc loại bỏ route.

### 9.2. Băng thông và độ trễ

Kết nối cùng region thường có độ trễ khác liên region. Giữa Hong Kong và Singapore, độ trễ còn phụ thuộc đường thực tế, dịch vụ, sự cố, ứng dụng và thời điểm; **không suy ra SLA hoặc số mili giây cố định** chỉ từ khoảng cách địa lý.

Cần tính:

- **Băng thông yêu cầu:** throughput trung bình, giờ cao điểm, traffic backup và khả năng burst.
- **Lưu lượng truyền hai chiều:** request nhỏ nhưng response lớn hoặc ngược lại.
- **Độ nhạy độ trễ:** synchronous database calls, transaction cross-region hoặc chatty microservices có thể kém hiệu quả.
- **Dự phòng:** có thể dùng nhiều AZ và nhiều đường/trạng thái kết nối được sản phẩm hỗ trợ, kiểm tra failover thay vì chỉ dựa vào nhãn HA.
- **Chi phí:** theo mô hình giá dịch vụ hiện hành, có thể liên quan kết nối, bandwidth, lưu lượng xử lý và truyền liên vùng.

Trước khi chốt kiến trúc, xác nhận tính phí và giới hạn vùng trên bảng giá/Console chính thức. Không dùng một con số giá cũ cho tất cả region.

### 9.3. Không truyền mọi luồng qua liên region nếu không cần

Ví dụ ứng dụng Hong Kong gọi cơ sở dữ liệu ở Singapore cho từng request nhỏ có thể tăng độ trễ và traffic liên vùng. Một phương án khác là dùng **API cấp cao**, caching, dữ liệu bản sao theo chính sách, hoặc gửi sự kiện bất đồng bộ; các giải pháp đó đòi hỏi thiết kế nhất quán dữ liệu và bảo mật riêng.

Mục tiêu không phải luôn tạo tunnel IP giữa mọi thành phần. Cần chọn **đúng ranh giới dịch vụ** để giảm số kết nối cần quản trị.

## 10. Bài toán đầy đủ: ba VPC, ba tài khoản, hai region

Xét một hệ thống có ba tài khoản:

| Mạng | Tài khoản | Region | CIDR | Mục đích |
| --- | --- | --- | --- | --- |
| VPC-HK-PROD | A | Hong Kong | 10.16.0.0/16 | Frontend và application |
| VPC-SG-SERVICE | B | Singapore | 10.24.0.0/16 | API đối tác |
| VPC-SG-ANALYTICS | C | Singapore | 10.32.0.0/16 | Dữ liệu phân tích |

**Yêu cầu nghiệp vụ:**

- Application tại **10.16.10.10** (A) được gọi API **10.24.20.30:443** (B).
- API ở B có thể trả lời request đến từ A.
- Analytics ở C không được có đường truy cập trực tiếp từ A qua mạng trung tâm.
- Không cho phép Internet truy cập trực tiếp ECS API ở B.
- Hệ thống cần có phương án quan sát và thu hồi kết nối khi dự án kết thúc.

### 10.1. Thiết kế kết nối

1. Dựng CEN/TR hoặc sử dụng topology CEN hiện có phù hợp; TR-HK gắn VPC A, TR-SG gắn VPC B và C nếu có nhu cầu hợp lệ.
2. Thiết lập **inter-region connection** giữa TR-HK và TR-SG.
3. Với VPC B và C thuộc tài khoản khác, thực hiện đúng cơ chế authorization/attachment.
4. Tạo route table theo môi trường, ưu tiên không học tuyến C vào bảng mà A sử dụng.
5. Chỉ công bố **10.16.0.0/16** và **10.24.0.0/16** ở các bảng cần cho kết nối A↔B.
6. Không tạo route A→C hoặc C→A qua các bảng/đường khác, trừ khi có yêu cầu riêng được phê duyệt.
7. Giới hạn SG và firewall tại B chỉ nhận HTTPS từ các máy/SG hợp lệ của A; chỉ dựa trên đường CEN là chưa đủ.

### 10.2. Bảng tuyến cần thấy ở từng lớp

| Điểm kiểm tra | Prefix đích | Next hop mong đợi |
| --- | --- | --- |
| VPC-HK-PROD route table | 10.24.0.0/16 | TR-HK |
| TR-HK route table nhận gói từ VPC A | 10.24.0.0/16 | Inter-region connection tới TR-SG |
| TR-SG route table nhận gói từ phía HK | 10.24.0.0/16 | Attachment VPC-SG-SERVICE |
| VPC-SG-SERVICE route table | 10.16.0.0/16 | TR-SG |
| TR-SG route table nhận gói từ VPC B | 10.16.0.0/16 | Inter-region connection tới TR-HK |
| TR-HK route table nhận gói từ phía SG | 10.16.0.0/16 | Attachment VPC-HK-PROD |
| Bảng route phục vụ kết nối A/B | 10.32.0.0/16 | Không có tuyến tới C trong miền kết nối A/B |

Bảng trên là **đích đến logic của thiết kế**. Tên chính xác của attachment, chi tiết route entry và cơ chế truyền tuyến khác nhau theo cấu hình thực tế; một số bảng có thể tự học prefix theo propagation được bật, một số cần route tĩnh hoặc cấu hình bổ sung.

### 10.3. Ma trận lưu lượng

| Nguồn | Đích | Protocol/cổng | Mong đợi | Kiểm soát |
| --- | --- | --- | --- | --- |
| 10.16.10.10 (A) | 10.24.20.30 (B) | TCP/443 | Cho phép | Route hai chiều và SG/firewall ở B |
| 10.24.20.30 (B) | 10.16.10.10 (A) | TCP response | Cho phép phản hồi | Route đối xứng hợp lệ và rule phản hồi nếu ACL stateless |
| 10.16.10.10 (A) | 10.32.20.10 (C) | TCP/443 | Không cho phép | Không có đường trong miền route A/C, firewall/SG bổ sung |
| Nguồn Internet | 10.24.20.30 (B) | TCP/443 | Không cho kết nối trực tiếp | Không tạo public endpoint không được duyệt, SG và ACL |
| 10.24.20.30 (B) | Mạng khác trong CEN | Mọi cổng không cần thiết | Không cho phép | Route và kiểm soát egress có chủ đích |

Một dòng **“không có route”** là kiểm soát phạm vi kết nối nhưng cần được hỗ trợ bằng SG/firewall và rà soát các đường thay thế. Nếu một thành phần C có public endpoint hoặc kết nối peering khác, việc chặn trong một TR route table không tự chặn tất cả con đường.

### 10.4. Theo dấu một request

~~~text
Client in A:        10.16.10.10:52014
API in B:           10.24.20.30:443

1) Client ECS trong VPC A
2) VPC A route: 10.24.0.0/16 -> TR-HK
3) TR-HK route table: 10.24.0.0/16 -> inter-region to SG
4) TR-SG route table: 10.24.0.0/16 -> VPC B attachment
5) VPC B / SG / ACL / firewall kiểm tra lưu lượng tới 10.24.20.30:443
6) API B gửi response tới 10.16.10.10:52014
7) VPC B route -> TR-SG -> inter-region -> TR-HK -> VPC A
8) Client A nhận response nếu các bộ lọc và đường về cho phép
~~~

Nếu request đến B nhưng response không về A, kiểm tra **route B→A**, ACL phản hồi, NAT/firewall trung gian và trạng thái phiên TCP. Chỉ dựa vào route A→B là chưa đủ.

## 11. Phân đoạn và bảo mật trên mạng đa tài khoản

Một mạng CEN/TR có thể giúp nhiều tài khoản kết nối nhanh, đồng thời làm tăng tác động của việc **quảng bá sai prefix hoặc mở quá rộng chính sách SG**. Thiết kế phân đoạn phải có từ đầu.

### 11.1. Tách môi trường và mức độ tin cậy

Một cách tổ chức:

- **Shared services:** DNS nội bộ, giám sát, dịch vụ chung được các bên phê duyệt sử dụng.
- **Production:** ứng dụng và dữ liệu sản xuất, chỉ có những route cần thiết.
- **Staging/Development:** giới hạn truy cập vào production; tránh mạng kiểm thử có đường ngang tới dữ liệu thật.
- **Partner:** VPC đối tác hoặc các tài khoản bên ngoài, công bố ít prefix nhất.
- **On-premises:** mạng doanh nghiệp, có firewall và route policy độc lập.

Ở Enterprise TR hỗ trợ nhiều route table, sử dụng association/propagation tách miền theo nhu cầu. Dù vậy, cách ly phải được kiểm chứng từ thực tế bằng **negative test** và rà soát những liên kết khác.

### 11.2. Định tuyến không phải quyền truy cập ứng dụng

CEN/TR chuyển gói tới đúng mạng không có nghĩa ECS được quyền vào mọi dịch vụ. Ví dụ app A được gửi TCP tới VPC B nhưng vẫn phải qua SG, ACL, host firewall, TLS, authentication, authorization và quy tắc database. Nếu API gọi OSS hoặc RDS của tài khoản B, các chính sách dịch vụ/RAM tương ứng vẫn quyết định quyền dữ liệu.

Khi thiết kế luồng A→B:

- Chỉ cho phép nguồn thực tế, ví dụ **10.16.10.0/24**, thay vì toàn bộ **10.0.0.0/8**.
- Chỉ mở cổng API cần dùng, ví dụ TCP/443.
- Cân nhắc xác thực dịch vụ giữa tài khoản/microservice thay vì tin cậy chỉ dựa vào IP.
- Theo dõi sự thay đổi route để không xuất hiện đường vòng ngoài miền kiểm soát.

### 11.3. Default route và egress tập trung

Không nên đưa **0.0.0.0/0** qua CEN/TR như một thao tác tiện lợi. Một route mặc định học hoặc công bố nhầm có thể chuyển toàn bộ lưu lượng Internet của VPC qua mạng trung tâm, tạo sự cố, tăng chi phí, phá định tuyến đối xứng hoặc làm mất kiểm soát egress.

Nếu muốn centralized egress, phải thiết kế rõ NAT, firewall, capacity, tính sẵn sàng, giám sát và route policy. Nếu không có yêu cầu, nên giữ route liên vùng theo **prefix cụ thể**.

### 11.4. Lưu lượng bất đối xứng

Một phiên có thể đi **A→TR-HK→TR-SG→B** nhưng về lại theo **VPN/Express Connect** hoặc đường peering khác. Thiết bị firewall stateful hoặc NAT trên một nhánh có thể không thấy đủ hai chiều để duy trì session; phép đo độ trễ và dự báo chi phí cũng không còn chính xác.

Kiểm tra đường về trong trường hợp có nhiều attachment, route học từ BGP, đường dự phòng và route ưu tiên khác nhau. Đừng xử lý bằng cách mở toàn bộ SG nếu nguyên nhân nằm ở return path.

## 12. Liên hệ với kết nối lai: VPN, Express Connect và BGP

Vì bài thuộc chương **Kết nối lai và liên vùng**, người học cần hiểu rằng định tuyến đa region/đa tài khoản thường đi cùng mạng **on-premises**.

Ví dụ trụ sở dùng **172.20.0.0/16** cần truy cập API ở VPC-SG-SERVICE. Tổ chức có thể kết nối on-premises tới Alibaba Cloud qua phương thức được hỗ trợ rồi liên kết route vào kiến trúc CEN/TR, với điều kiện các thành phần, region và mô hình attachment tương thích.

~~~mermaid
flowchart LR
    DC["On-premises\n172.20.0.0/16"] --> EDGE["VPN hoặc đường truyền chuyên dụng"]
    EDGE --> TRHK["Transit Router / mạng trung tâm"]
    TRHK --> TRSG["Inter-region connection"]
    TRSG --> SGVPC["VPC-SG-SERVICE\n10.24.0.0/16"]
~~~

**Hình là sơ đồ logic**, không khẳng định mọi phương thức VPN/Express Connect phải đi qua đúng thứ tự hoặc một loại attachment như nhau.

### 12.1. Route tĩnh và BGP

Ở kết nối lai, **BGP** có thể được dùng để trao đổi tuyến giữa mạng doanh nghiệp và Alibaba Cloud khi sản phẩm/thiết bị hỗ trợ. So với route tĩnh, BGP giúp tự động học các prefix được công bố, nhưng đòi hỏi kiểm soát prefix và route policy kỹ lưỡng.

Một sai sót thường gặp là quảng bá **0.0.0.0/0** hoặc **10.0.0.0/8** trong khi chỉ cần **172.20.0.0/16**. Điều này có thể tạo đường mặc định ngoài mong muốn hoặc thu hút lưu lượng tới mạng on-premises.

Cần xem:

1. **Prefix được quảng bá và được chấp nhận** tại từng phía.
2. **Đường về** từ on-premises tới VPC và từ VPC về on-premises.
3. **Dự phòng đường truyền** và cách lựa chọn route khi một tuyến lỗi.
4. **Thiết bị firewall/NAT** và việc kết nối có giữ được trạng thái khi failover.
5. **Quyền và phân đoạn** ở cả mạng doanh nghiệp và mạng Alibaba Cloud.

### 12.2. DNS qua nhiều miền

IP reachability không đồng nghĩa ứng dụng phân giải được hostname. Nếu API B được gọi qua tên riêng, ví dụ **api.internal.example.invalid**, hãy thiết kế DNS resolver, vùng DNS riêng, forwarder hoặc khả năng chia sẻ phân giải tên theo dịch vụ được hỗ trợ.

Tránh đặt một tên private mà chỉ VPC B tự phân giải, rồi kỳ vọng ECS ở VPC A có cùng kết quả. DNS resolution, endpoint IP, TTL, firewall cho DNS và quyền quản trị DNS đều cần xem xét riêng.

### 12.3. Quyền dữ liệu và tuân thủ

Kết nối liên region có thể làm **dữ liệu đi qua biên giới vùng địa lý**. Khi dữ liệu nhạy cảm hoặc có yêu cầu về nơi lưu trữ/xử lý, cần đánh giá chính sách tổ chức và nghĩa vụ pháp lý theo khu vực áp dụng. Bản thân khả năng tạo mạng liên vùng không đồng nghĩa mọi loại dữ liệu đều được phép sao chép giữa vùng.

## 13. Quy trình cấu hình có kiểm soát

Quy trình dưới đây áp dụng ở mức kiến trúc, bất kể triển khai bằng Console, API hay Infrastructure as Code (IaC).

### Bước 1 — Lập inventory topology

Ghi rõ:

- Account owner, VPC ID, region, AZ và các vSwitch liên quan.
- VPC CIDR, prefix on-premises, prefix đối tác, địa chỉ IPv6 nếu có.
- CEN/TR instance, loại TR, attachment dự kiến và quyền tạo chúng.
- Đường kết nối khác đang hoạt động: peering, VPN, Express Connect, Internet/NAT.
- Nhu cầu traffic, cổng/ứng dụng, băng thông, dự kiến chi phí và người phê duyệt.

### Bước 2 — Xây dựng bảng luồng và IPAM

Tạo **flow matrix** theo ứng dụng: nguồn, đích, giao thức/cổng, số lượng traffic, yêu cầu latency và lý do. Xác nhận **không trùng CIDR** giữa các miền muốn nối với nhau. Thống nhất phạm vi tuyến mỗi tài khoản được phép quảng bá.

### Bước 3 — Chọn topology

Với ít VPC, cân nhắc peering trực tiếp. Với nhiều region/tài khoản/đường lai, xem khả năng CEN/TR và chi phí. Chọn route table theo mức độ tin cậy, không chỉ theo region.

### Bước 4 — Thiết lập quyền liên tài khoản

Chủ VPC và chủ kết nối trung tâm xác nhận ủy quyền theo cơ chế Alibaba Cloud hỗ trợ. Kiểm tra RAM permission của người thực hiện, chính sách phê duyệt thay đổi và cách thu hồi attachment. Dùng quyền tối thiểu cho công cụ tự động hóa.

### Bước 5 — Tạo connection và attachment

Tạo CEN/TR, VPC attachment, các attachment lai nếu cần và inter-region connection. Chờ trạng thái kết nối được hệ thống công nhận là sẵn sàng. Ghi lại loại kết nối, region, bandwidth và các thuộc tính quan trọng. Không triển khai song song quá nhiều thay đổi lớn khiến khó khoanh vùng lỗi.

### Bước 6 — Cấu hình route table có chủ đích

Kiểm tra **VPC route tables**, **TR route tables**, association và propagation. Chỉ đưa các prefix cần thiết vào miền kết nối, cân nhắc route tĩnh/động, sự trùng lặp, route priority và điều kiện nhận route. Kiểm tra cả chiều đi lẫn chiều về.

### Bước 7 — Khóa ranh giới bảo mật

Cập nhật SG, network ACL nếu áp dụng, firewall, DNS và kiểm soát ở tầng ứng dụng. Giới hạn egress không cần thiết. Không mở quy tắc **0.0.0.0/0** chỉ vì chưa biết CIDR nguồn thực tế; hãy xác định IP mà endpoint đích nhìn thấy qua NAT/LB.

### Bước 8 — Kiểm thử trước khi chuyển traffic sản xuất

Thử một luồng thành công đã được phê duyệt, một luồng phải bị chặn và một ca đường phản hồi. Xác nhận status attachment/route, lưu bằng chứng từ hệ thống giám sát và log phù hợp. Không giả lập lỗi bằng thao tác phá hủy tài nguyên production.

### Bước 9 — Vận hành và bàn giao

Lưu sơ đồ kết nối, route tables, quyền chủ sở hữu, đường rollback, phương thức liên hệ khẩn cấp và lịch rà soát. Thiết lập ngưỡng cảnh báo về băng thông/chi phí, số kết nối và lỗi ứng dụng theo dịch vụ đo lường đang dùng.

## 14. Mẫu hồ sơ tuyến và checklist cấu hình

Một ví dụ **khai báo ý định thiết kế** sau đây dùng YAML để thuận tiện đọc và kiểm tra. Đây **không phải** cú pháp nhập trực tiếp vào Alibaba Cloud API, Terraform hoặc Console.

~~~yaml
network_design:
  name: prod-hk-to-service-sg
  owner: cloud-network-team

  source:
    account_ref: account-a
    region: hong-kong
    vpc_ref: vpc-hk-prod
    cidr: 10.16.0.0/16

  destination:
    account_ref: account-b
    region: singapore
    vpc_ref: vpc-sg-service
    cidr: 10.24.0.0/16

  connectivity:
    service: cen-transit-router
    inter_region_required: true
    cross_account_authorization: required

  allowed_flows:
    - source_prefix: 10.16.10.0/24
      destination_prefix: 10.24.20.0/24
      protocol: tcp
      destination_port: 443
      purpose: partner-api

  route_intent:
    source_vpc_to_destination: via-tr-hk
    tr_hk_to_singapore: inter-region-connection
    tr_sg_to_destination_vpc: service-vpc-attachment
    return_path: via-tr-sg-and-tr-hk
    analytics_prefix_propagation_to_prod: false

  verification:
    positive: app-a-to-api-b-443
    negative: app-a-to-analytics-c-443
    response_path: validated
    cost_owner: network-budget-owner
~~~

Mẫu giúp reviewer hiểu nguồn/đích và phạm vi mong muốn trước khi kiểm tra cấu hình thực tế. Trường **analytics_prefix_propagation_to_prod: false** chỉ là **ý định**, phải xác nhận bằng việc đọc route table thật và kiểm thử đường khác.

### 14.1. Bảng quản lý tuyến

| Route ID | Điểm áp dụng | Destination CIDR | Next hop | Nguồn tạo | Owner | Lý do |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | VPC-HK-PROD | 10.24.0.0/16 | TR-HK | Static hoặc cơ chế VPC được hỗ trợ | Team A | Kết nối API |
| R02 | TR-HK/RT-PROD | 10.24.0.0/16 | Link đến TR-SG | Propagated/static tùy thiết kế | Network team | Liên region |
| R03 | TR-SG/RT-TO-SERVICE | 10.24.0.0/16 | VPC B attachment | Propagated/static | Team B | Đến đích |
| R04 | VPC-SG-SERVICE | 10.16.0.0/16 | TR-SG | Static hoặc cơ chế VPC được hỗ trợ | Team B | Return path |
| R05 | TR-SG/RT-SERVICE | 10.16.0.0/16 | Link đến TR-HK | Propagated/static | Network team | Return path |
| R06 | TR-HK/RT-FROM-SG | 10.16.0.0/16 | VPC A attachment | Propagated/static | Team A | Return path |

**Lưu ý:** Route ID và tên bảng trong bảng là định danh tài liệu. Những thực thể thật có thể có tên và cơ chế route riêng.

### 14.2. Thử nghiệm theo hướng kết nối

Các công cụ như **ping**, **traceroute**, **tracert**, **nc**, **curl** hoặc công cụ phân tích mạng trong Console có thể giúp thu thập tín hiệu, nhưng chúng không phản ánh toàn bộ nội bộ CEN. Một số next hop hạ tầng không hiện ra trong traceroute; ICMP có thể bị chặn ngay cả khi TCP/443 hoạt động.

Trong ECS Linux thử nghiệm được phép:

~~~bash
# Kiểm tra DNS của API đích
getent hosts api.internal.example.invalid

# Kiểm tra TCP đến địa chỉ/private endpoint đích
nc -vz -w 3 10.24.20.30 443

# Kiểm tra HTTPS khi dịch vụ thử nghiệm có chứng chỉ/tên phù hợp
curl --connect-timeout 3 -I https://api.internal.example.invalid
~~~

Tên miền **example.invalid** dùng để minh họa; cần thay bằng private hostname thật trong môi trường thử nghiệm. Không suy luận cấu hình đúng chỉ từ một ping: cần kiểm tra đúng protocol/cổng và response.

## 15. Troubleshooting định tuyến đa vùng và nhiều tài khoản

### 15.1. Những triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Attachment hiển thị sẵn sàng nhưng TCP timeout | Thiếu route VPC/TR, SG/ACL chặn hoặc return path sai | Xem bảng route thực tế ở mọi chặng, kiểm tra SG/ACL và kết nối mới |
| A gọi được B nhưng B không gọi ngược được A | Chỉ có Allow hoặc route cho luồng do A khởi tạo | Phân biệt **phản hồi cùng phiên** với **kết nối mới từ B**; kiểm tra quyền chiều mới |
| Kết nối B ổn, C vô tình truy cập được | Propagation vào route table quá rộng, SG cho CIDR lớn | Kiểm tra association, propagation và kiểm thử negative từ C |
| Không tạo được attachment khác tài khoản | Thiếu authorization, RAM permission, VPC/region không tương thích | Kiểm tra quyền của cả hai chủ và yêu cầu sản phẩm |
| Route remote prefix không xuất hiện | Chưa bật propagation/synchronization, xung đột prefix hoặc lọc route | Kiểm tra route advertisement, trạng thái route và bảng mục tiêu |
| Một số đích IP đi nhầm đường | CIDR chồng lấn hoặc tuyến cụ thể hơn | So sánh longest prefix match, route priority và toàn bộ bảng |
| Truy cập bằng IP được nhưng hostname thất bại | DNS private zone/forwarder chưa thiết kế | Kiểm tra resolver và quyền truy vấn DNS qua từng miền |
| Chỉ lỗi sau khi failover | Đường bất đối xứng, phiên NAT/firewall mất trạng thái | Kiểm tra route active/standby, return path và session tracking |
| Ứng dụng chậm khi gọi API liên region | RTT, request chatty, băng thông hoặc giới hạn kết nối | Đo latency p50/p95, throughput, số round-trip và thời gian API |
| Phát sinh chi phí mạng bất thường | Traffic backup/sync, hairpin liên region, egress sai route | Đối chiếu usage/billing và traffic matrix |

### 15.2. Cách kiểm tra từ lớp dưới lên

~~~mermaid
flowchart TD
    A["Kết nối thất bại"] --> B{"Nguồn/đích/CIDR có đúng?"}
    B -->|Không| C["Sửa thiết kế IP hoặc DNS"]
    B -->|Có| D{"Attachment và inter-region connection hoạt động?"}
    D -->|Không| E["Kiểm tra trạng thái, quyền, băng thông và dịch vụ"]
    D -->|Có| F{"VPC source route tới TR?"}
    F -->|Không| G["Kiểm tra route table của vSwitch/VPC"]
    F -->|Có| H{"TR route đi và TR đích đúng?"}
    H -->|Không| I["Kiểm tra association, propagation, route xung đột"]
    H -->|Có| J{"Đường về và các bộ lọc hợp lệ?"}
    J -->|Không| K["Kiểm tra reverse route, SG, ACL, NAT, firewall"]
    J -->|Có| L["Kiểm tra listener, TLS, DNS và authorization ứng dụng"]
~~~

Sơ đồ là **phương pháp điều tra** chứ không mô tả thứ tự vật lý của mọi gói. Nếu một lớp không hỗ trợ loại attachment hoặc route hiện tại, phải đổi thiết kế tương thích thay vì cố thêm rule.

### 15.3. Phân biệt lỗi route với lỗi ứng dụng

- **No route/unreachable:** Có thể do prefix không tồn tại trong bảng hoặc next hop không hoạt động; cũng có thể do hệ thống đích chủ động trả lỗi.
- **Timeout:** Có thể do route bị thiếu, return path bị chặn, ACL/firewall, dịch vụ không phản hồi hoặc độ trễ vượt giới hạn.
- **Connection refused:** Thường gợi ý đích hoặc firewall chủ động từ chối phiên TCP, nhưng vẫn cần kiểm tra cụ thể.
- **HTTP 401/403:** Đường TCP/TLS có thể đã thành công; vấn đề nằm ở xác thực/quyền ứng dụng, không mặc nhiên là CEN.
- **DNS failure:** Tên chưa phân giải, dù IP private có thể vẫn reachable.

Khi điều tra, ghi rõ thời gian, region, account, VPC/vSwitch, IP nguồn/đích, port, loại attachment, route hiệu lực và thay đổi gần nhất. So sánh **cấu hình đang chạy** với bản thiết kế, tránh chỉ dựa vào việc CLI hoặc IaC đã áp dụng thành công.

## 16. Giám sát, dự phòng và kiểm soát chi phí

### 16.1. Quan sát mạng liên vùng

Tùy sản phẩm và cấu hình, có thể sử dụng thống kê băng thông của CEN/TR, CloudMonitor, tính năng flow logging/traffic analysis, nhật ký thay đổi trong ActionTrail và thông tin sức khỏe kết nối. Những nguồn này đo các hiện tượng khác nhau:

- **Metrics:** băng thông, throughput, lỗi hoặc trạng thái kết nối theo dịch vụ.
- **Flow logs:** thông tin luồng IP tại loại network interface/attachment được hỗ trợ; không nhất thiết chứa payload hoặc mọi hop.
- **Change audit:** ai tạo/sửa route, attachment, policy và khi nào.
- **Application telemetry:** latency, tỉ lệ lỗi, timeout, số lượng request.

Cần kiểm tra khả năng hỗ trợ theo region, phí ghi log, thời hạn lưu và giới hạn dữ liệu nhạy cảm. Không coi việc bật một dịch vụ giám sát là bằng chứng mọi thay đổi route và mọi packet đều được ghi đầy đủ.

### 16.2. High availability và failover

Kết nối hai region không tự tạo **khả năng phục hồi ứng dụng**. Ứng dụng còn phụ thuộc DNS, database replication, thứ tự khởi động, giới hạn băng thông và cơ chế failover.

Với hạ tầng quan trọng:

1. Phân tách AZ khi sản phẩm hỗ trợ và thiết kế dự phòng attachment/đường lai phù hợp.
2. Kiểm tra các giới hạn của TR/connection trong region, thiết bị và cấu hình dự phòng.
3. Đo thời gian khôi phục thực tế qua diễn tập an toàn.
4. Kiểm thử cả return path sau chuyển tuyến.
5. Kiểm tra tài nguyên của ứng dụng tại region dự phòng có đủ dữ liệu và quyền truy cập.

Không giả định CEN bảo đảm hai region tự động failover workload; chuyển traffic giữa region và đồng bộ dữ liệu phải được thiết kế riêng.

### 16.3. Dự toán và giới hạn chi phí

Các yếu tố có thể ảnh hưởng chi phí:

| Nhóm chi phí | Câu hỏi cần trả lời |
| --- | --- |
| Kết nối/TR/attachment | Có phí theo loại tài nguyên, thời gian hoặc lượng traffic xử lý không? |
| Inter-region bandwidth/traffic | Chi phí theo bandwidth package, kết nối, lưu lượng hoặc chính sách giá nào tại region hiện tại? |
| Đường lai | Có chi phí VPN, Express Connect, thiết bị/đường truyền nhà mạng không? |
| NAT/Internet egress | Traffic có đi vòng ra Internet hoặc qua NAT ngoài dự kiến không? |
| Logging/monitoring | Lưu lượng log, thời gian lưu, dashboard và cảnh báo có tính phí không? |
| Kiến trúc ứng dụng | Có nhiều request nhỏ hoặc truyền data backup xuyên region không? |

Mô hình tính phí và giới hạn quota của Alibaba Cloud thay đổi theo thời điểm, region và sản phẩm. Trước khi triển khai, người chịu trách nhiệm chi phí cần kiểm tra **bảng giá, quota và Billing/Cost Management hiện hành**. Không dùng ước lượng đơn giá hoặc SLA không được xác minh.

## 17. Bài thực hành: thiết kế và xác minh kết nối A↔B, cô lập C

**Bối cảnh:** Một đội phát triển vận hành ứng dụng tại Hong Kong (A), có API đối tác ở Singapore (B), trong khi hệ thống analytics (C) cũng ở Singapore. Mục tiêu là A gọi được B qua IP private, C vẫn cô lập ở cấp route và bảo mật. Nhóm có ba tài khoản được phân quyền hợp lệ.

**Dữ liệu bài tập:**

- **A / Hong Kong / 10.16.0.0/16**, ECS test **10.16.10.10**.
- **B / Singapore / 10.24.0.0/16**, ECS API **10.24.20.30:443**.
- **C / Singapore / 10.32.0.0/16**, ECS analytics **10.32.20.10**.
- Không có prefix trùng nhau; chỉ có nhu cầu **A→B:TCP/443** và phản hồi tương ứng.

### Phần A — Thiết kế topology

1. Vẽ từng tài khoản, region, VPC và TR.
2. Chọn CEN/TR hoặc giải pháp khác, nêu lý do phù hợp với hai region và nhiều tài khoản.
3. Ghi lại chủ sở hữu VPC, chủ mạng trung tâm và bên phải chấp thuận cross-account attachment.
4. Xác định nguồn/băng thông traffic ước lượng và nhóm chịu trách nhiệm chi phí.
5. Đánh dấu điểm firewall, SG, ACL, DNS cần kiểm tra.

### Phần B — Bảng route và route isolation

Lập bảng cho các thành phần:

- VPC A: route tới **10.24.0.0/16**.
- TR-HK: route tới B qua kết nối liên region.
- TR-SG: route tới B qua attachment đích.
- VPC B: route về **10.16.0.0/16**.
- TR-SG/TR-HK: route chiều về tới A.
- Miền kết nối A/B: xác nhận không học route **10.32.0.0/16** của C.

Giải thích **association** dùng để chọn bảng cho gói từ A/B và **propagation** quyết định tiền tố nào xuất hiện trong bảng tương ứng. Nếu nền tảng hoặc loại TR đang sử dụng hỗ trợ khác nhau, ghi chú chính xác thay đổi so với mô hình lý thuyết.

### Phần C — Kiểm thử chiều đi, chiều về và trường hợp bị cấm

| Test | Điểm thử | Kỳ vọng |
| --- | --- | --- |
| T01 | A gọi B:443 | Kết nối TCP/TLS thành công nếu API, route và bảo mật đúng |
| T02 | B trả lời phiên do A khởi tạo | Gói phản hồi về được A |
| T03 | A gọi C:443 | Không tạo được đường truy cập theo mô hình đã duyệt |
| T04 | A cố truy cập B:5432 | Bị chặn nếu không có nhu cầu và rule tương ứng |
| T05 | B khởi tạo một kết nối mới tới A ngoài các luồng được phép | Không được phép trừ khi có flow riêng được phê duyệt |
| T06 | Tắt giả lập route trả về trong bảng mô phỏng | Dự đoán đúng hiện tượng request đi được nhưng response không về |
| T07 | Đổi DNS hostname B sang IP sai trong mô phỏng | Phân biệt lỗi DNS với lỗi route |

Chỉ thao tác trên sandbox hoặc môi trường có phê duyệt. Các bài thử làm gián đoạn route/attachment phải được thực hiện trong mô phỏng nếu không có kế hoạch rollback và thời gian bảo trì riêng.

### Phần D — Diễn tập thay đổi

Giả sử A cần truy cập thêm API B ở TCP/8443 trong một tuần. Hãy trình bày:

1. Bên nào phải phê duyệt mở luồng mới?
2. Có cần thay route nếu prefix B giữ nguyên không?
3. SG/firewall ở B cần thay đổi gì và nên giới hạn nguồn nào?
4. Cách kiểm tra access logs, metrics và chi phí bổ sung ra sao?
5. Đến hạn một tuần, ai chịu trách nhiệm thu hồi rule tạm?

**Gợi ý:** Nếu route tới 10.24.0.0/16 đã tồn tại và đúng, việc thêm cổng 8443 thường là thay đổi **quyền truy cập tầng mạng/dịch vụ**, không bắt buộc thay route. Dù vậy phải kiểm tra SG/ACL, firewall và trạng thái listener thực tế.

### Tiêu chí hoàn thành

- Đọc đúng từng lớp: **route VPC → TR trong region nguồn → kết nối liên region → TR trong region đích → VPC đích**.
- Có tuyến phản hồi và hiểu tác động của route bất đối xứng.
- Phân biệt **cross-account authorization**, **association**, **propagation** và **SG/ACL/firewall**.
- Chứng minh route tới C không hiện ra trong miền kết nối A/B và có kiểm soát ngăn đường thay thế.
- Có kế hoạch IPAM, owner, chi phí, quan sát và rollback.
- Có tối thiểu một positive test, một negative test và một phép kiểm tra chiều phản hồi hoặc suy luận tương đương.

## 18. Tóm kết kiến thức để áp dụng vào hạ tầng thật

Định tuyến đa region và đa tài khoản là bài toán **đường đi + quyền sở hữu + kiểm soát truy cập + vận hành**. Một kết nối chỉ đáng tin cậy khi kỹ sư trả lời được:

- **Địa chỉ nguồn/đích là gì, có chồng lấn CIDR không?**
- **Route trong VPC nguồn, TR nguồn, TR đích và VPC đích dẫn qua đâu?**
- **Luồng phản hồi có đường hợp lệ và có bị firewall/ACL chặn không?**
- **Attachment thuộc tài khoản nào, ai đã cấp quyền kết nối?**
- **Association và propagation đang khiến các prefix nào được học hoặc nhìn thấy?**
- **Mạng nào phải được cô lập, có đường peering/VPN/Internet thay thế nào không?**
- **Độ trễ, băng thông, log, khả năng khôi phục và chi phí được theo dõi thế nào?**

Đây là tư duy nền tảng để kết nối an toàn các ứng dụng Alibaba Cloud giữa nhiều region, nhiều tài khoản và môi trường on-premises, đồng thời mở rộng theo nhu cầu thực tế mà không làm mất kiểm soát mạng, tài nguyên và chi phí.
