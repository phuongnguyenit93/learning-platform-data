# Network boundary là gì và xác định như thế nào?

Một hệ thống có thể chạy trên nhiều mạng và môi trường khác nhau: Internet, mạng văn phòng, mạng cloud, cụm Kubernetes, trung tâm dữ liệu, kết nối VPN và mạng của đối tác. Các thành phần này không nên được xem như một vùng duy nhất. Mỗi vùng có tài sản, người dùng, mức độ phơi lộ và quy tắc kết nối riêng. **Network boundary (ranh giới mạng)** là điểm phân chia giữa các vùng mạng hoặc miền kết nối, nơi chính sách quyết định lưu lượng nào được phép đi qua, theo hướng nào và với điều kiện nào.

Trong quản lý attack surface, ranh giới mạng giúp trả lời những câu hỏi thực tế: tài sản nào có thể được tiếp cận từ Internet; máy chủ nào có thể kết nối đến cơ sở dữ liệu; workload nào được gọi dịch vụ quản trị cloud; kết nối của đối tác đi vào vùng nào; và một tài khoản hoặc máy trạm bị xâm phạm có thể tiếp cận đến đâu. Việc lập bản đồ các ranh giới này giúp kiểm kê điểm tiếp xúc, xác định phạm vi kiểm thử, phát hiện kết nối thừa và ưu tiên thu hẹp đường đi của tác nhân.

## 1. Ranh giới mạng, vùng mạng và chu vi mạng

Các khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Network zone (vùng mạng)** | Tập hợp tài sản có đặc điểm kết nối hoặc chính sách truy cập tương tự | Vùng public, vùng ứng dụng, vùng dữ liệu, vùng quản trị |
| **Network boundary (ranh giới mạng)** | Điểm hoặc lớp kiểm soát phân tách các vùng và áp dụng chính sách lưu lượng | Firewall giữa vùng ứng dụng và vùng dữ liệu; security group giới hạn kết nối đến máy chủ |
| **Network perimeter (chu vi mạng)** | Ranh giới được dùng để mô tả phạm vi mạng của một tổ chức hoặc hệ thống so với bên ngoài | Kết nối từ Internet vào mạng doanh nghiệp |
| **Network segmentation (phân đoạn mạng)** | Cách chia mạng thành các vùng nhỏ hơn và giới hạn kết nối giữa chúng | Tách mạng người dùng, máy chủ, quản trị và cơ sở dữ liệu |
| **Trust boundary (ranh giới tin cậy)** | Điểm mà dữ liệu, danh tính hoặc quyền chuyển giữa các miền có mức tin cậy khác nhau | Dịch vụ nhận dữ liệu từ đối tác hoặc workload sử dụng danh tính cloud |

Ranh giới mạng thường hỗ trợ thực thi một ranh giới tin cậy, nhưng hai khái niệm không hoàn toàn trùng nhau. Hai workload có thể nằm trong cùng subnet nhưng vẫn thuộc các miền tin cậy khác nhau vì dùng danh tính, dữ liệu hoặc chủ sở hữu khác nhau. Ngược lại, một ranh giới tin cậy có thể được thực thi bằng nhiều lớp: mạng, danh tính, xác thực ở tầng ứng dụng và chính sách dữ liệu.

Ranh giới mạng cũng không nhất thiết là một bức tường vật lý. Nó có thể là firewall, router, route table, security group, network policy, gateway, private endpoint hoặc một tổ hợp các cơ chế cloud. Trong kiến trúc hiện đại, một ứng dụng có thể không có một chu vi duy nhất; các dịch vụ được phân tán qua nhiều tài khoản cloud, vùng mạng và nhà cung cấp.

## 2. Những loại ranh giới mạng cần đưa vào bản đồ

Khi khảo sát bề mặt tấn công, hãy phân loại ranh giới theo hướng lưu lượng và mục đích kết nối. Một hệ thống thường có nhiều loại cùng tồn tại.

### 2.1. Ranh giới vào từ Internet (north-south ingress)

Đây là nơi lưu lượng từ Internet hoặc mạng bên ngoài đi vào hệ thống. Các thành phần thường gặp gồm DNS, CDN, WAF, load balancer, API gateway, reverse proxy, firewall biên và cổng VPN.

Với mỗi điểm vào, cần ghi nhận tên miền hoặc địa chỉ được công bố, giao thức và cổng, dịch vụ đích, môi trường, cơ chế lọc, yêu cầu xác thực ở các lớp liên quan và chủ sở hữu. Cần phân biệt một địa chỉ IP công khai với một dịch vụ thực sự có thể truy cập: firewall, định tuyến, listener và cấu hình gateway đều ảnh hưởng đến khả năng tiếp cận.

### 2.2. Ranh giới giữa các vùng nội bộ (east-west)

Lưu lượng east-west là lưu lượng giữa các máy chủ, dịch vụ hoặc workload bên trong môi trường. Ví dụ: frontend gọi backend, backend truy vấn cơ sở dữ liệu, dịch vụ đơn hàng gửi thông điệp đến message broker hoặc workload gọi dịch vụ quản lý bí mật.

Một mạng nội bộ phẳng cho phép nhiều thành phần kết nối tự do có thể làm tăng phạm vi ảnh hưởng khi một máy bị xâm phạm. Vì vậy, cần xác định những nhóm tài sản nào thực sự cần giao tiếp, giao thức nào được dùng và kết nối có bị giới hạn theo nguồn, đích hay danh tính workload hay không.

### 2.3. Ranh giới ra ngoài (egress)

Egress là lưu lượng từ hệ thống đi đến Internet, đối tác hoặc dịch vụ bên ngoài. Các kết nối này có thể phục vụ cập nhật phần mềm, gửi email, gọi API thanh toán, tải package hoặc gửi dữ liệu đến nền tảng phân tích.

Nếu mọi máy chủ đều được phép kết nối tùy ý ra Internet, một workload bị chiếm quyền có thể dễ dàng liên lạc với hạ tầng bên ngoài hoặc gửi dữ liệu ra ngoài. Bản đồ cần ghi rõ nguồn được phép đi ra, đích hoặc nhóm đích, giao thức, mục đích nghiệp vụ, cách kiểm soát DNS/proxy và nơi lưu log. Danh sách đích cho phép nên có chủ sở hữu và được rà soát định kỳ.

### 2.4. Ranh giới quản trị và điều khiển

Kênh quản trị thường có quyền tác động lớn hơn lưu lượng ứng dụng thông thường. Ví dụ gồm SSH, RDP, bastion host, VPN quản trị, cloud console, API control plane, Kubernetes API server và giao diện thiết bị mạng.

Nên tách đường quản trị khỏi đường phục vụ người dùng, giới hạn nguồn truy cập, yêu cầu xác thực mạnh và ghi nhận hoạt động. Không nên để giao diện quản trị có thể truy cập rộng chỉ vì nó nằm trong mạng nội bộ. Cần kiểm kê cả đường truy cập khẩn cấp và tài khoản có đặc quyền.

### 2.5. Ranh giới giữa cloud, trung tâm dữ liệu và đối tác

Trong môi trường hybrid hoặc multi-cloud, ranh giới có thể nằm ở VPN site-to-site, kết nối dedicated, transit gateway, VPC/VNet peering, private link hoặc gateway kết nối đối tác. Cần xác định hai phía sở hữu kết nối, dải địa chỉ, định tuyến, chính sách lọc, cơ chế xác thực và trách nhiệm vận hành.

Kết nối riêng tư không đồng nghĩa với tin cậy tuyệt đối. Một kết nối private có thể đưa lưu lượng từ mạng của đối tác vào gần tài sản nội bộ; phạm vi được quảng bá và quyền truy cập cần được giới hạn theo mục đích.

### 2.6. Ranh giới trong container và Kubernetes

Trong nền tảng container, ranh giới có thể xuất hiện giữa node, namespace, pod, service và control plane. Cần xem xét network policy, ingress controller, service exposure, quyền truy cập API server, kết nối đến metadata service và đường ra ngoài của pod.

Namespace là cơ chế tổ chức tài nguyên; bản thân việc đặt hai workload ở hai namespace khác nhau không tự động chứng minh rằng lưu lượng giữa chúng đã bị chặn. Phải kiểm tra chính sách mạng và hành vi thực tế của plugin mạng đang sử dụng.

## 3. Xác định ranh giới mạng từ kiến trúc và cấu hình thực tế

Sơ đồ kiến trúc là điểm khởi đầu, nhưng không đủ để kết luận phạm vi truy cập. Ranh giới có thể thay đổi do route table, rule firewall, security group, peering, listener hoặc cấu hình tự động được triển khai sau khi sơ đồ được tạo. Nên kết hợp nhiều nguồn bằng chứng và ghi lại thời điểm xác minh.

### Bước 1: Chốt phạm vi khảo sát

Ghi rõ hệ thống, tài khoản cloud, môi trường, vùng địa lý, mạng, cụm và tổ chức liên quan. Phân biệt production với development, staging, sandbox và mạng quản trị. Xác định những mạng của nhà cung cấp hoặc đối tác có kết nối đến phạm vi đang khảo sát.

Phạm vi cần mô tả cả những tài sản nằm ngoài quyền sở hữu trực tiếp nhưng có kết nối hoặc có khả năng ảnh hưởng đến hệ thống. Ghi rõ giả định và giới hạn quyền quan sát để tránh coi một phần chưa kiểm kê là không tồn tại.

### Bước 2: Thu thập danh mục vùng và thành phần kết nối

Đối chiếu sơ đồ mạng, CMDB hoặc danh mục tài sản với dữ liệu từ cloud account, VPC/VNet, subnet, route table, firewall, security group, load balancer, DNS, VPN, proxy, gateway và nền tảng container. Bổ sung các kết nối của đối tác, nhà cung cấp và hệ thống SaaS có liên quan.

Với mỗi vùng, ghi tên, mục đích, môi trường, dải địa chỉ hoặc định danh mạng, chủ sở hữu, mức độ quan trọng, tài sản chính và cách kết nối với vùng khác. Không cần đưa mọi địa chỉ IP vào tài liệu tổng quan nếu chúng được quản lý trong hệ thống kiểm kê chuyên dụng; cần có tham chiếu đủ rõ để tra cứu.

### Bước 3: Ghi nhận luồng đi qua từng ranh giới

Với mỗi luồng, xác định nguồn, đích, chiều đi, giao thức, cổng, mục đích, danh tính liên quan, dữ liệu được truyền và cơ chế kiểm soát. Phân biệt luồng được yêu cầu bởi nghiệp vụ với luồng chỉ tồn tại do cấu hình mặc định hoặc lịch sử triển khai.

Một rule cho phép `0.0.0.0/0` đến một listener không tự mô tả toàn bộ khả năng tiếp cận. Cần đối chiếu listener, định tuyến, rule ở các lớp mạng, chính sách gateway và cấu hình dịch vụ đích. Tương tự, một rule nội bộ rộng có thể tạo kết nối ngoài dự kiến giữa nhiều vùng.

### Bước 4: Xác định điểm kiểm soát và chủ sở hữu

Đánh dấu nơi chính sách được thực thi: firewall vật lý hoặc ảo, ACL, security group, network ACL, cloud firewall, network policy, proxy, WAF hay gateway. Ghi rõ nhóm chịu trách nhiệm thay đổi rule, nhóm sở hữu tài sản đích và quy trình phê duyệt kết nối.

Nếu một luồng đi qua nhiều lớp kiểm soát, hãy ghi lại từng lớp có ý nghĩa. Không giả định một firewall duy nhất bảo vệ toàn bộ đường đi.

### Bước 5: Đối chiếu với trạng thái đang chạy

So sánh tài liệu với cấu hình được triển khai và dữ liệu quan sát hợp lệ như flow log, firewall log, DNS log hoặc telemetry từ nền tảng. Xác minh những kết nối được mô tả là cần thiết có đang hoạt động và những kết nối bị cấm không xuất hiện ngoài dự kiến.

Việc quét hoặc thử kết nối chủ động chỉ được thực hiện trên dải địa chỉ, thời gian và hệ thống đã được cho phép. Với tài sản của đối tác hoặc nhà cung cấp, cần có phạm vi và sự chấp thuận tương ứng.

## 4. Mẫu thông tin cần ghi cho một ranh giới mạng

Một bản đồ có ích phải cho biết không chỉ ranh giới nằm ở đâu mà còn chính sách nào đang áp dụng và ai chịu trách nhiệm. Có thể dùng cấu trúc sau trong CMDB, hệ thống quản lý cấu hình hoặc tài liệu kiến trúc:

| Trường | Nội dung cần ghi |
|---|---|
| Boundary ID và tên | Định danh duy nhất, tên dễ nhận biết |
| Vùng nguồn và vùng đích | Hai miền mạng được phân tách |
| Tài sản liên quan | Gateway, firewall, workload hoặc dịch vụ đi qua ranh giới |
| Hướng lưu lượng | Ingress, egress hoặc east-west; một chiều hay hai chiều |
| Giao thức và cổng | Chỉ rõ giao thức, cổng và listener liên quan |
| Mục đích | Nhu cầu nghiệp vụ hoặc vận hành của kết nối |
| Chính sách | Rule cho phép/chặn, điều kiện nguồn, đích và danh tính |
| Dữ liệu và mức độ nhạy cảm | Loại dữ liệu có thể đi qua ranh giới |
| Chủ sở hữu | Nhóm quản lý mạng và chủ sở hữu dịch vụ |
| Bằng chứng | Nguồn cấu hình, log hoặc ticket phê duyệt |
| Lần xác minh gần nhất | Thời điểm, người xác minh và kết quả |

Ví dụ, thay vì ghi “backend được kết nối database”, hãy mô tả “nhóm workload backend production được phép mở kết nối TCP đến listener cơ sở dữ liệu production trên cổng đã được phê duyệt; các mạng người dùng và workload development không có đường kết nối tương ứng; rule do nhóm nền tảng quản lý và được xác minh bằng cấu hình cùng flow log”. Mô tả cụ thể giúp người đọc đánh giá được phạm vi truy cập và kiểm tra được bằng chứng.

## 5. Ví dụ: phân vùng mạng cho một cửa hàng trực tuyến

Giả sử một cửa hàng trực tuyến có website công khai, API, dịch vụ đơn hàng, cơ sở dữ liệu, hệ thống quản trị và pipeline triển khai. Có thể mô hình hóa các vùng và luồng chính như sau:

~~~mermaid
flowchart LR
    Internet["Internet / khách hàng"] --> Edge["Vùng biên: CDN, WAF, Load Balancer"]
    Edge --> App["Vùng ứng dụng: Web và API"]
    App --> Data["Vùng dữ liệu: Database"]
    App --> Queue["Vùng tích hợp: Message Broker"]
    Queue --> Worker["Vùng xử lý: Worker"]
    Worker --> Data
    Admin["Mạng quản trị / Bastion"] --> Control["Control Plane / máy chủ quản trị"]
    Control --> App
    Partner["Mạng đối tác thanh toán"] --> PartnerGW["Gateway tích hợp"]
    PartnerGW --> App
    CI["CI/CD"] --> Registry["Artifact Registry"]
    Registry --> App
~~~

Sơ đồ trên là mô hình khái niệm. Khi triển khai, một vùng có thể trải qua nhiều subnet hoặc tài khoản cloud, và một thành phần có thể có nhiều giao diện mạng. Cần bổ sung chi tiết định tuyến và chính sách thực tế trước khi dùng sơ đồ làm căn cứ thay đổi cấu hình.

Một số câu hỏi cần trả lời cho mô hình này:

- Internet có thể kết nối trực tiếp đến database hoặc worker không, hay chỉ đến listener ở vùng biên?
- API có thể truy cập mọi cổng của database hay chỉ listener cần thiết?
- Worker có được phép kết nối Internet tùy ý không, hay chỉ đến các dịch vụ đã phê duyệt?
- Kết nối đối tác có bị giới hạn ở gateway tích hợp và các API cần dùng không?
- Mạng quản trị có tách khỏi đường truy cập của khách hàng không? Ai được phép vào bastion?
- Pipeline có thể truy cập control plane hoặc máy chủ production bằng quyền nào?

### Một đường tấn công có thể phát sinh từ ranh giới quá rộng

Giả sử một máy chủ ứng dụng bị xâm phạm. Nếu rule mạng cho phép mọi máy trong subnet ứng dụng kết nối đến tất cả cổng của database, tác nhân có thể thử tiếp cận nhiều dịch vụ dữ liệu hơn nhu cầu của ứng dụng. Nếu cùng subnet còn chứa worker có quyền cao, phạm vi di chuyển ngang có thể tiếp tục mở rộng.

Khi đó, vấn đề không chỉ là máy chủ ứng dụng có lỗ hổng. Cấu hình ranh giới đã tạo điều kiện để một điểm bị xâm phạm tiếp cận nhiều tài sản khác. Có thể giảm đường đi bằng cách tách nhóm workload, giới hạn nguồn và đích, chỉ cho phép giao thức cần thiết, dùng danh tính dịch vụ phù hợp và giám sát các kết nối bất thường. Kiểm soát mạng bổ trợ cho xác thực và phân quyền ở tầng ứng dụng; nó không thay thế việc kiểm tra quyền trên từng yêu cầu và từng dữ liệu.

## 6. Nguyên tắc thiết kế ranh giới mạng an toàn

Khi thiết kế hoặc rà soát ranh giới, hãy áp dụng các nguyên tắc sau:

1. **Chỉ mở kết nối có mục đích rõ ràng.** Mỗi luồng cần có lý do nghiệp vụ, chủ sở hữu và đích đến xác định.
2. **Mặc định từ chối, cho phép theo nhu cầu.** Rule rộng hoặc tạm thời cần có thời hạn, người chịu trách nhiệm và kế hoạch thu hồi.
3. **Giới hạn cả ingress và egress.** Kiểm soát lưu lượng đi vào giúp giảm điểm tiếp xúc; kiểm soát lưu lượng đi ra giúp hạn chế liên lạc ngoài dự kiến và đường rò rỉ dữ liệu.
4. **Phân đoạn theo chức năng và mức độ quan trọng.** Tách vùng người dùng, ứng dụng, dữ liệu, quản trị, build và môi trường thử nghiệm khi có khác biệt về quyền hoặc rủi ro.
5. **Giảm khả năng di chuyển ngang.** Một workload chỉ nên tiếp cận những dịch vụ nó cần, kể cả khi các thành phần cùng nằm trong mạng riêng.
6. **Bảo vệ riêng đường quản trị.** Dùng nguồn truy cập giới hạn, xác thực mạnh, ghi log và quy trình cấp quyền phù hợp.
7. **Kết hợp mạng với danh tính.** Xác minh danh tính workload hoặc người dùng ở những nơi phù hợp; vị trí mạng không phải bằng chứng duy nhất để tin cậy.
8. **Theo dõi thay đổi và cấu hình lệch chuẩn.** Rule mới, peering mới, route mới hoặc dịch vụ chuyển sang public cần được phát hiện, phê duyệt và cập nhật bản đồ.

Không phải mọi hệ thống đều cần chia thành thật nhiều subnet hoặc áp dụng cùng một sản phẩm kiểm soát. Thiết kế cần cân bằng mức cô lập, độ phức tạp vận hành, độ trễ, tính sẵn sàng và khả năng quan sát. Điều quan trọng là mỗi đường kết nối quan trọng đều có mục đích, phạm vi và người chịu trách nhiệm rõ ràng.

## 7. Xác minh và theo dõi ranh giới theo thời gian

Ranh giới mạng có thể thay đổi khi triển khai dịch vụ mới, thêm subnet, mở listener, cập nhật route, kết nối tài khoản cloud hoặc cấp quyền cho đối tác. Vì vậy, việc lập bản đồ cần gắn với vòng đời thay đổi.

Một quy trình rà soát thực tế có thể gồm:

- **Trước thay đổi:** xác định vùng nguồn, vùng đích, giao thức, mục đích, chủ sở hữu và tác động đến các ranh giới hiện có.
- **Khi phê duyệt:** kiểm tra rule có giới hạn đúng nguồn/đích, có thời hạn nếu chỉ phục vụ tạm thời và có phương án rollback.
- **Sau triển khai:** đối chiếu cấu hình thực tế, kiểm tra kết nối cần thiết và xác nhận các đường không được phép vẫn bị chặn.
- **Định kỳ:** rà soát rule không còn được sử dụng, đích egress không rõ chủ sở hữu, kết nối đối tác hết hạn và quyền quản trị quá rộng.
- **Khi có sự cố:** dùng bản đồ và log để xác định các vùng có thể đã tiếp cận, sau đó thu hẹp phạm vi điều tra theo bằng chứng.

Một số chỉ số hỗ trợ quản lý gồm số luồng được phê duyệt nhưng chưa có chủ sở hữu, số rule cho phép nguồn hoặc đích quá rộng, số kết nối public chưa được xác nhận, số kết nối tạm thời quá hạn và tỷ lệ ranh giới có bằng chứng xác minh gần đây. Các chỉ số này cần được xem cùng mức độ quan trọng của tài sản và chất lượng dữ liệu; số rule giảm không tự động chứng minh hệ thống an toàn hơn.

## 8. Sai lầm thường gặp

- **Cho rằng mạng nội bộ là đáng tin cậy:** máy nội bộ, tài khoản VPN hoặc workload vẫn có thể bị xâm phạm.
- **Chỉ xem xét lưu lượng đi vào:** bỏ qua egress và các kết nối east-west có thể tạo đường tấn công đáng kể.
- **Coi subnet là ranh giới bảo mật hoàn chỉnh:** subnet chỉ là một phần của kiến trúc; cần xác minh route, rule và chính sách thực thi.
- **Nhầm kết nối riêng tư với kết nối an toàn:** private peering hoặc VPN vẫn cần giới hạn dải mạng, dịch vụ và danh tính.
- **Bỏ qua control plane:** đường quản trị cloud, Kubernetes và CI/CD có thể tác động đến nhiều tài sản dù không phục vụ lưu lượng người dùng.
- **Không kiểm tra cấu hình đang chạy:** sơ đồ cũ có thể không phản ánh rule hoặc kết nối hiện tại.
- **Không gắn chủ sở hữu và thời điểm rà soát:** rule tồn tại lâu sau khi nhu cầu ban đầu kết thúc.
- **Dựa hoàn toàn vào firewall:** kiểm soát mạng không thay thế xác thực, phân quyền, mã hóa và kiểm soát ở tầng ứng dụng.

## 9. Tự kiểm tra

1. Một API chỉ được công bố qua load balancer có những ranh giới mạng nào cần ghi nhận từ Internet đến dịch vụ đích?
2. Vì sao cần kiểm soát cả lưu lượng east-west và egress khi một máy chủ ứng dụng bị xâm phạm?
3. Một kết nối VPN từ đối tác vào cloud có đủ căn cứ để cho phép truy cập toàn bộ subnet nội bộ không? Cần bổ sung những thông tin nào?
4. Hai pod nằm ở hai namespace khác nhau có chắc chắn bị cô lập mạng không? Bạn sẽ xác minh bằng nguồn cấu hình và bằng chứng nào?
5. Khi một rule firewall tạm thời được mở để xử lý sự cố, những thông tin nào cần lưu để bảo đảm rule được rà soát và thu hồi?

Khi trả lời được các câu hỏi này, bạn có thể mô tả ranh giới mạng như những điểm phân chia có chính sách giữa các vùng kết nối, xác định các luồng được phép đi qua và đánh giá phạm vi tiếp cận của từng tài sản. Đây là nền tảng để kiểm kê attack surface trên mạng, giới hạn đường di chuyển của tác nhân và duy trì phạm vi kiểm thử phù hợp khi kiến trúc thay đổi.
