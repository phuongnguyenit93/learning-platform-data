# Non-standard port review: rà soát cổng dịch vụ không theo chuẩn

Một máy chủ có thể cung cấp website qua cổng 443, nhưng cũng có thể mở thêm cổng 8443 cho giao diện quản trị, 9000 cho API nội bộ hoặc một cổng cao do ứng dụng tự cấu hình. Những cổng này có thể là một phần hợp lệ của kiến trúc, cũng có thể là dịch vụ thử nghiệm bị bỏ quên, giao diện quản trị phơi lộ hoặc một thay đổi chưa được ghi nhận. Nếu chỉ kiểm tra các cổng quen thuộc như 22, 80 và 443, đội ngũ bảo mật có thể bỏ sót những điểm tiếp xúc quan trọng.

**Non-standard port review** là hoạt động rà soát có phạm vi nhằm phát hiện, nhận diện, xác minh và đánh giá các dịch vụ đang lắng nghe trên những cổng không nằm trong cấu hình chuẩn hoặc không khớp với baseline của hệ thống. Mục tiêu là hiểu cổng nào đang mở, dịch vụ nào sử dụng cổng đó, ai sở hữu, vì sao cần kết nối và những đối tượng nào có thể truy cập. Kết quả được dùng để cập nhật attack surface inventory, phát hiện dịch vụ không được phê duyệt và thu hẹp điểm tiếp xúc có rủi ro.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, việc rà soát cổng là một phần của discovery có kiểm soát. Nó bổ sung cho kiểm kê tài sản, điểm vào, ranh giới mạng, danh tính và đường tấn công. Một cổng không theo chuẩn không tự động là lỗ hổng; một dịch vụ chạy trên cổng quen thuộc cũng không mặc nhiên an toàn. Cần đánh giá dịch vụ, quyền truy cập, cấu hình và bối cảnh của tài sản.

## 1. Cổng mạng, giao thức và dịch vụ

Một port (cổng) là số định danh được dùng trong giao tiếp TCP hoặc UDP để phân biệt các điểm cuối dịch vụ trên một địa chỉ IP. Cổng luôn gắn với giao thức vận chuyển: TCP/443 và UDP/443 là hai điểm cuối khác nhau, dù có cùng số cổng. Một số giao thức như ICMP không sử dụng khái niệm cổng TCP/UDP.

Các dải cổng được IANA phân loại như sau:

| Dải | Tên thường dùng | Mô tả |
|---|---|---|
| 0–1023 | System Ports / Well-Known Ports | Các cổng hệ thống, thường gắn với những giao thức phổ biến |
| 1024–49151 | User Ports / Registered Ports | Các cổng được đăng ký cho ứng dụng hoặc dịch vụ |
| 49152–65535 | Dynamic / Private Ports | Dải thường dùng cho cổng động hoặc cổng tạm thời |

Việc phân loại theo dải không cho biết một dịch vụ có an toàn hay không. Ứng dụng có thể chạy trên cổng đã đăng ký hoặc cổng động; hệ điều hành và phần mềm cũng có thể sử dụng dải cổng tạm thời khác nhau tùy nền tảng. Trong bài học này, **non-standard port** chủ yếu có nghĩa là cổng không được kỳ vọng theo baseline của tài sản, vai trò máy chủ hoặc thiết kế mạng của tổ chức. Ví dụ, máy chủ web production bất ngờ lắng nghe TCP/5000 có thể cần điều tra dù 5000 không nằm trong một dải cổng đặc biệt.

Cần phân biệt bốn khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Port** | Điểm cuối được xác định bởi địa chỉ IP, giao thức và số cổng | `192.0.2.10/TCP/8443` |
| **Service** | Phần mềm hoặc chức năng đang xử lý kết nối | Web server, SSH daemon, database listener |
| **Listener** | Tiến trình hoặc socket đang chờ kết nối đến | Tiến trình web lắng nghe trên `0.0.0.0:8443` |
| **Exposure** | Khả năng một tác nhân hoặc vùng mạng tiếp cận điểm cuối | Cổng chỉ mở trên loopback, trong VPC hoặc trên Internet |

Một cổng đang lắng nghe trên `127.0.0.1` có phạm vi tiếp cận khác với cổng bind trên mọi giao diện mạng. Một rule firewall cho phép kết nối đến cổng cũng chưa chắc làm dịch vụ có thể truy cập nếu route, load balancer hoặc listener không tồn tại. Ngược lại, một cổng nội bộ có thể tiếp cận được từ workload khác dù không công khai trên Internet.

## 2. Vì sao cần rà soát cổng không theo chuẩn?

Các dịch vụ không nằm trong baseline thường bị bỏ qua trong kiểm kê định kỳ. Một số nguyên nhân phổ biến:

- Nhà phát triển bật cổng debug, metrics hoặc giao diện thử nghiệm rồi quên tắt khi triển khai production.
- Một sản phẩm dùng cổng thay thế để tránh xung đột với dịch vụ khác nhưng tài liệu firewall và inventory chưa được cập nhật.
- Một ứng dụng mới được cài đặt tự mở listener hoặc tạo rule mạng ngoài quy trình thay đổi.
- Cổng quản trị, database, message broker hoặc dashboard chỉ được dự định dùng nội bộ nhưng bị mở ra subnet rộng hoặc Internet.
- Container, Kubernetes Service, NodePort, Ingress hoặc load balancer công bố thêm cổng mà nhóm vận hành không nhận biết.
- Dịch vụ cũ vẫn chạy sau khi ứng dụng được di chuyển hoặc thay thế.
- NAT, port forwarding, reverse proxy hoặc tunnel làm một cổng nội bộ có thể tiếp cận từ một điểm khác.

Rà soát cổng không theo chuẩn giúp phát hiện chênh lệch giữa kiến trúc dự kiến và trạng thái thực tế. Nó cũng giúp tìm các điểm vào chưa có chủ sở hữu, các đường quản trị bị phơi lộ và những dịch vụ cần được đưa vào kiểm thử bảo mật có phạm vi.

## 3. Dấu hiệu cần chú ý khi rà soát

Một số nhóm cổng thường cần xác minh kỹ vì có thể cung cấp quyền truy cập hoặc thông tin vận hành quan trọng. Số cổng chỉ là manh mối ban đầu; không thể kết luận dịch vụ chỉ dựa vào số cổng.

| Nhóm dịch vụ | Ví dụ cổng thường gặp | Nội dung cần xem xét |
|---|---|---|
| Web thay thế và giao diện ứng dụng | 8080, 8000, 8443, 9443 | Trang quản trị, API, môi trường thử nghiệm, TLS và xác thực |
| Cơ sở dữ liệu | 1433, 1521, 3306, 5432, 6379, 27017 | Phạm vi nguồn được phép, xác thực, mã hóa và dữ liệu có thể truy cập |
| Quản trị từ xa | 22, 2222, 3389, 5900 | Danh tính, MFA, nguồn truy cập, bastion và log phiên |
| Cache và message broker | 5672, 5671, 9092, 11211 | Xác thực client, mã hóa, quyền topic/queue và phân đoạn mạng |
| Metrics, debug và dashboard | 3000, 5000, 5601, 9090, 9100 | Có lộ thông tin nội bộ, endpoint debug hoặc chức năng quản trị không |
| Dịch vụ tùy biến | Cổng do ứng dụng hoặc nhà cung cấp quy định | Chủ sở hữu, giao thức, cấu hình, nhu cầu nghiệp vụ và phạm vi truy cập |

Các cổng trong bảng là ví dụ thường thấy, không phải danh sách đầy đủ hoặc quy tắc nhận diện chắc chắn. Dịch vụ có thể chạy trên cổng khác, cổng có thể được dùng cho nhiều giao thức và một cổng có thể được chuyển tiếp đến dịch vụ khác qua NAT hoặc proxy.

Những dấu hiệu nên được đưa vào danh sách điều tra gồm:

- Cổng lắng nghe trên giao diện public trong khi baseline chỉ cho phép truy cập private.
- Dịch vụ quản trị hoặc database nhận kết nối từ dải nguồn rộng hơn nhu cầu.
- Listener không có chủ sở hữu hoặc không có mục đích được ghi nhận.
- Cổng mới xuất hiện sau một thay đổi nhưng không có ticket hoặc cấu hình IaC tương ứng.
- Cổng debug, metrics hoặc health endpoint tiết lộ thông tin cấu hình, phiên bản, đường dẫn nội bộ hay dữ liệu vận hành.
- Cổng đang mở trên môi trường production nhưng chỉ được phép ở development hoặc staging.
- Một cổng không được dùng theo log nhưng vẫn mở và không có lý do duy trì.

## 4. Chuẩn bị một đợt review có kiểm soát

Trước khi thu thập dữ liệu hoặc thực hiện quét chủ động, cần xác định rõ phạm vi. Discovery có kiểm soát giúp tránh ảnh hưởng dịch vụ và bảo đảm kết quả có thể quy về đúng tài sản.

### 4.1. Xác định phạm vi và quyền thực hiện

Ghi rõ:

- Tài sản, hostname, địa chỉ IPv4/IPv6, subnet, tài khoản cloud và môi trường thuộc phạm vi.
- Những dải địa chỉ, dịch vụ hoặc thiết bị bị loại trừ.
- Giao thức và dải cổng được phép kiểm tra.
- Địa chỉ nguồn của máy thực hiện discovery để đội vận hành nhận biết trong log.
- Cửa sổ thời gian, giới hạn tốc độ và điều kiện dừng khi có dấu hiệu ảnh hưởng.
- Người phê duyệt, nhóm vận hành liên hệ và phương án xử lý nếu dịch vụ bất thường.

Chỉ quét tài sản do tổ chức sở hữu hoặc có ủy quyền rõ ràng. Không suy ra quyền kiểm tra từ việc một máy chủ hoặc cổng có thể truy cập qua Internet. Nếu phạm vi có nhà cung cấp hoặc đối tác, phải xác định chính xác tài sản và quyền kiểm tra trước khi thực hiện.

### 4.2. Thu thập baseline trước khi quét

Baseline mô tả các cổng và dịch vụ được kỳ vọng cho từng vai trò tài sản. Ví dụ:

| Vai trò tài sản | Dịch vụ dự kiến | Phạm vi truy cập dự kiến |
|---|---|---|
| Reverse proxy public | HTTPS/TCP 443 | Internet đến load balancer hoặc proxy |
| Web application | HTTPS/TCP 8443 nội bộ hoặc cổng đã quy định | Chỉ từ proxy hoặc workload được phép |
| Database production | Cổng database theo cấu hình | Chỉ từ nhóm backend production cần truy cập |
| Bastion quản trị | SSH/TCP 22 hoặc cổng thay thế được phê duyệt | Chỉ từ mạng quản trị và danh tính phù hợp |
| Metrics collector | Cổng metrics đã cấu hình | Chỉ từ hệ thống giám sát được phép |

Baseline nên đến từ kiến trúc, CMDB, IaC, cấu hình triển khai, firewall/security group và chủ sở hữu dịch vụ. Ghi rõ ngoại lệ đã được phê duyệt, ngày hết hạn và người chịu trách nhiệm. Nếu không có baseline, đánh dấu kết quả là cần xác minh thay vì tự kết luận mọi cổng lạ đều trái phép.

## 5. Thu thập bằng chứng: kết hợp nguồn thụ động và chủ động

Không cần bắt đầu bằng quét toàn bộ cổng. Nguồn thụ động và cấu hình tại máy chủ thường giúp xác định phần lớn điểm cần review với tác động thấp hơn.

### 5.1. Nguồn thụ động và dữ liệu cấu hình

Các nguồn hữu ích gồm:

- Cloud asset inventory, firewall, security group, network ACL, load balancer và NAT gateway.
- Flow log, firewall log, proxy log và telemetry mạng để xác định kết nối thực tế.
- IaC, manifest Kubernetes, Helm chart, cấu hình container và pipeline triển khai.
- CMDB, danh mục ứng dụng, sơ đồ mạng và hồ sơ thay đổi.
- Cấu hình dịch vụ, bảng tiến trình và socket listener trên máy chủ thuộc quyền quản lý.

Trên Linux, quản trị viên có thể xem listener TCP/UDP bằng lệnh chỉ đọc:

```bash
sudo ss -lntup
```

Trên Windows, có thể xem các kết nối TCP đang lắng nghe và endpoint UDP:

```powershell
Get-NetTCPConnection -State Listen
Get-NetUDPEndpoint
```

Kết quả tại máy chủ cho biết socket và tiến trình cục bộ nhưng không tự chứng minh rằng cổng có thể truy cập từ một mạng khác. Cần đối chiếu với địa chỉ bind, route, firewall trên máy, firewall mạng, NAT và load balancer.

### 5.2. Discovery chủ động với phạm vi giới hạn

Khi được phép, có thể dùng công cụ quét cổng để xác minh các điểm cuối từ góc nhìn mạng đã chỉ định. Bắt đầu bằng các cổng cần xác minh hoặc danh sách cổng ứng dụng đã được phê duyệt. Chỉ mở rộng phạm vi khi có lý do và cửa sổ kiểm tra phù hợp.

Ví dụ dưới đây minh họa kiểm tra TCP trên một máy thử nghiệm thuộc dải tài liệu TEST-NET-1. Thay địa chỉ bằng một hostname/IP nằm trong phạm vi được phê duyệt trước khi chạy:

```bash
nmap -sT -sV --version-light -p 8080,8443,9000,9443,10000 --reason --max-rate 20 -oA nonstandard-port-review 192.0.2.10
```

Ý nghĩa các tùy chọn chính:

- `-sT`: dùng TCP connect scan.
- `-sV --version-light`: thử nhận diện dịch vụ với mức dò phiên bản nhẹ.
- `-p`: chỉ định các cổng cần kiểm tra.
- `--reason`: hiển thị lý do công cụ phân loại trạng thái cổng.
- `--max-rate 20`: giới hạn tốc độ gửi probe tối đa theo cấu hình ví dụ.
- `-oA`: lưu kết quả ở các định dạng phục vụ đối chiếu.

Nếu cần kiểm tra UDP, hãy thực hiện riêng, bắt đầu với tập cổng nhỏ đã được phê duyệt và tốc độ thấp. UDP thường khó phân biệt trạng thái hơn TCP vì nhiều dịch vụ không phản hồi với probe không phù hợp. Không nên diễn giải trạng thái `open|filtered` như bằng chứng chắc chắn rằng dịch vụ đang hoạt động.

Quét toàn bộ 65.535 cổng TCP/UDP có thể tạo nhiều lưu lượng, phát sinh cảnh báo hoặc ảnh hưởng thiết bị yếu. Chỉ mở rộng đến dải rộng khi phạm vi, mục đích, cửa sổ và giới hạn tốc độ đã được thống nhất. Với hệ thống nhạy cảm hoặc thiết bị công nghiệp, ưu tiên nguồn cấu hình và log trước khi cân nhắc phép thử chủ động.

### 5.3. Hiểu kết quả quét đúng cách

Các trạng thái thường gặp trong công cụ quét:

| Trạng thái | Cách hiểu | Hành động tiếp theo |
|---|---|---|
| `open` | Có dịch vụ chấp nhận kết nối trên giao thức/cổng được kiểm tra | Nhận diện dịch vụ, xác minh chủ sở hữu và phạm vi truy cập |
| `closed` | Máy đích phản hồi nhưng không có ứng dụng chấp nhận kết nối tại thời điểm kiểm tra | So sánh với baseline và xác minh lại nếu kết quả mâu thuẫn |
| `filtered` | Bộ lọc hoặc thiết bị mạng ngăn công cụ xác định trạng thái | Kiểm tra firewall, route và nguồn quét; không kết luận cổng đóng |
| `open|filtered` | Không đủ phản hồi để phân biệt cổng mở với bị lọc, thường gặp ở UDP | Đối chiếu cấu hình và log; dùng phép xác minh phù hợp hơn nếu được phép |
| `unfiltered` | Có thể tiếp cận cổng nhưng công cụ chưa xác định nó mở hay đóng | Dùng phương pháp xác minh bổ sung trong phạm vi cho phép |

Kết quả phản ánh góc nhìn của máy quét, giao thức, thời điểm và đường mạng cụ thể. Quét từ Internet, VPN và subnet ứng dụng có thể cho kết quả khác nhau. Một cổng không phản hồi không chứng minh rằng nó không tồn tại; firewall có thể đang lọc hoặc chỉ cho phép một nguồn cụ thể.

## 6. Nhận diện dịch vụ và xác minh mục đích

Khi phát hiện cổng mở ngoài baseline, bước tiếp theo là xác định chính xác dịch vụ. Không nên chỉ dựa vào số cổng hoặc banner vì ứng dụng có thể dùng cổng thay thế, banner có thể bị thay đổi và reverse proxy có thể che giấu dịch vụ phía sau.

Đối chiếu nhiều bằng chứng:

1. **Giao thức và phản hồi:** xác định TCP hay UDP, giao thức ứng dụng và hành vi phản hồi cơ bản.
2. **Tiến trình và cấu hình máy chủ:** xem socket gắn với PID nào, binary, service unit, container hoặc cấu hình listener nào.
3. **Chứng thư và TLS:** kiểm tra hostname, thời hạn, issuer và cấu hình TLS khi dịch vụ sử dụng TLS.
4. **Kiến trúc và định tuyến:** kiểm tra cổng có nằm sau load balancer, NAT, ingress controller, reverse proxy hay service mesh không.
5. **Chủ sở hữu và nhu cầu nghiệp vụ:** hỏi nhóm vận hành hoặc nhóm ứng dụng về chức năng, người dùng và lý do cổng cần tồn tại.
6. **Log và cấu hình thay đổi:** xác định thời điểm listener xuất hiện, ai thay đổi và có ticket triển khai tương ứng không.

Với Kubernetes, cần đối chiếu `containerPort`, `Service` type, `nodePort`, `hostPort`, Ingress/Gateway và NetworkPolicy. Khai báo `containerPort` trong manifest không tự động có nghĩa cổng được công bố ra bên ngoài. `NodePort` hoặc `LoadBalancer` có thể tạo đường truy cập khác với cổng của container; cần xác minh đường đi và chính sách thực tế.

Với cloud, một cổng có thể được mở bởi security group, firewall policy, load balancer listener hoặc rule do hệ thống tự động tạo. Cần kiểm tra cả cấu hình cấp tài nguyên và cấu hình cấp mạng để biết nguồn nào được phép tiếp cận.

## 7. Đánh giá rủi ro và ưu tiên xử lý

Không xếp hạng chỉ dựa trên việc cổng có số lớn hay khác cổng mặc định. Một cổng tùy biến được giới hạn trong mạng quản trị có thể phù hợp; một cổng HTTPS tiêu chuẩn mở cho toàn Internet nhưng dẫn đến dashboard quản trị vẫn có thể rủi ro cao.

Đánh giá từng phát hiện theo các yếu tố:

- **Khả năng tiếp cận:** Internet, mạng đối tác, mạng người dùng, subnet ứng dụng hay chỉ loopback?
- **Loại dịch vụ:** web, database, quản trị, debug, metrics, message broker hay dịch vụ tùy biến?
- **Danh tính và quyền:** có yêu cầu xác thực, MFA, client certificate hoặc quyền theo vai trò không?
- **Dữ liệu và chức năng:** dịch vụ có thể đọc dữ liệu nhạy cảm, thay đổi cấu hình hoặc thực hiện hành động đặc quyền không?
- **Cấu hình bảo vệ:** TLS, giới hạn nguồn, rate limit, phân đoạn mạng, logging và kiểm soát ở tầng ứng dụng có phù hợp không?
- **Tình trạng phần mềm:** phiên bản, bản vá, cấu hình mặc định và lỗ hổng đã biết.
- **Mức độ cần thiết:** cổng có phục vụ nhu cầu hiện tại, có chủ sở hữu và được phê duyệt không?
- **Khả năng lan rộng:** từ dịch vụ này có thể tiếp cận tài sản, danh tính hoặc môi trường khác không?

Ví dụ, một dashboard metrics không yêu cầu xác thực nhưng chỉ bind trên loopback và được truy cập qua một proxy quản trị có xác thực có bối cảnh khác với dashboard bind trên mọi giao diện và cho phép truy cập từ Internet. Phải đánh giá toàn bộ đường truy cập và kiểm soát, không chỉ nhìn thấy tên dịch vụ.

## 8. Mẫu ghi nhận phát hiện

Mỗi cổng ngoài baseline cần có bản ghi đủ để tái xác minh và chuyển cho đúng chủ sở hữu:

| Trường | Nội dung |
|---|---|
| Asset ID | Định danh máy chủ, workload hoặc dịch vụ |
| Endpoint | IP/hostname, giao thức, cổng và giao diện bind nếu biết |
| Vị trí | Account/project, region, subnet, môi trường và vùng mạng |
| Kết quả discovery | Trạng thái, thời điểm, điểm quan sát và công cụ/phiên bản |
| Nhận diện dịch vụ | Tên dịch vụ, tiến trình, phiên bản và độ tin cậy nhận diện |
| Baseline | Cổng được kỳ vọng, lý do và ngoại lệ được phê duyệt |
| Exposure | Nguồn có thể truy cập, firewall/rule, NAT, LB hoặc proxy liên quan |
| Chủ sở hữu | Nhóm kỹ thuật, chủ sở hữu nghiệp vụ và người phê duyệt |
| Đánh giá | Dữ liệu/chức năng có thể ảnh hưởng, mức ưu tiên và lý do |
| Xử lý | Giữ, giới hạn nguồn, đổi cấu hình, tắt dịch vụ hoặc điều tra thêm |
| Bằng chứng | Kết quả quét, cấu hình, log, ticket và thời điểm xác minh lại |

Ví dụ minh họa:

| Trường | Giá trị |
|---|---|
| Endpoint | `app-prod-01 / TCP / 8443` |
| Kết quả | `open` từ subnet người dùng nội bộ |
| Dịch vụ | Web console quản trị ứng dụng, nhận diện đã được xác minh bằng cấu hình máy chủ |
| Baseline | Console chỉ được truy cập từ subnet quản trị qua bastion |
| Exposure | Firewall cho phép toàn bộ CIDR nội bộ |
| Chủ sở hữu | Nhóm Application Platform |
| Ưu tiên | Cao do giao diện quản trị có quyền thay đổi cấu hình |
| Hướng xử lý | Giới hạn nguồn về mạng quản trị, yêu cầu xác thực mạnh và xác minh lại |

Các tên và địa chỉ trong ví dụ chỉ nhằm minh họa cách ghi nhận. Trong báo cáo thực tế, dùng định danh, kết quả và bằng chứng thu thập từ tài sản được phép kiểm tra.

## 9. Khắc phục và xác minh sau thay đổi

Sau khi xác nhận một cổng không cần thiết hoặc bị phơi lộ sai phạm vi, chọn biện pháp phù hợp:

1. **Gỡ listener không còn cần thiết:** tắt dịch vụ hoặc cấu hình ứng dụng để không bind trên giao diện không cần dùng.
2. **Giới hạn nguồn và đích:** chỉnh firewall, security group, network ACL, NetworkPolicy hoặc rule gateway để chỉ cho phép luồng nghiệp vụ cần thiết.
3. **Đưa dịch vụ quản trị về đường truy cập phù hợp:** sử dụng bastion, VPN hoặc access proxy có xác thực và ghi log.
4. **Bảo vệ dịch vụ cần duy trì:** bật xác thực, TLS, phân quyền, cập nhật phần mềm và tắt debug hoặc endpoint nhạy cảm.
5. **Cập nhật cấu hình gốc:** sửa IaC, manifest, template, pipeline hoặc tài liệu để listener không xuất hiện trở lại sau lần triển khai kế tiếp.
6. **Xác minh từ các góc nhìn liên quan:** kiểm tra lại từ mạng được phép và mạng không được phép; xác nhận luồng hợp lệ còn hoạt động.
7. **Cập nhật inventory và ngoại lệ:** ghi trạng thái mới, bằng chứng, chủ sở hữu và ngày rà soát tiếp theo.

Không đóng cổng theo cảm tính. Một cổng có thể phục vụ health check, đồng bộ dữ liệu, tích hợp đối tác hoặc một chức năng quan trọng. Trước khi tắt, xác nhận phụ thuộc và tác động; nếu chưa rõ mục đích, ghi nhận chủ sở hữu và thực hiện điều tra theo quy trình thay đổi.

## 10. Theo dõi liên tục và ngăn cổng ngoài baseline tái xuất hiện

Rà soát một lần chỉ phản ánh trạng thái tại thời điểm kiểm tra. Cổng mới có thể xuất hiện khi cài phần mềm, triển khai container, thay đổi security group, thêm listener load balancer hoặc bật tính năng quản trị. Nên kết hợp phát hiện định kỳ với giám sát thay đổi cấu hình.

Các sự kiện nên kích hoạt review:

- Máy chủ hoặc workload mới được tạo, thay đổi vai trò hoặc chuyển môi trường.
- Ứng dụng mới cài đặt hoặc thay đổi port binding.
- Firewall, security group, route table, NAT hoặc load balancer được cập nhật.
- Kubernetes Service, Ingress, Gateway, NodePort hoặc NetworkPolicy thay đổi.
- Thêm VPN, peering, kết nối đối tác hoặc đường truy cập quản trị.
- Phát hiện listener mới, dịch vụ không có chủ sở hữu hoặc cổng không khớp baseline.

Các chỉ số có thể theo dõi gồm số listener ngoài baseline, số cổng public chưa được phê duyệt, tỷ lệ cổng có dịch vụ và chủ sở hữu đã xác minh, số ngoại lệ quá hạn, thời gian xử lý cổng phơi lộ rủi ro cao và tỷ lệ phát hiện được xác minh lại sau khắc phục. Cần phân biệt số cổng với số dịch vụ và số đường tiếp cận; một dịch vụ có thể có nhiều cổng hoặc nhiều đường truy cập.

## 11. Sai lầm thường gặp

- **Chỉ quét các cổng phổ biến:** bỏ qua cổng tùy biến, cổng cao và UDP.
- **Cho rằng cổng cao là nguy hiểm:** số cổng không cho biết mức độ rủi ro nếu chưa biết dịch vụ và phạm vi truy cập.
- **Cho rằng cổng không chuẩn chắc chắn là độc hại:** có thể là cấu hình hợp lệ cần được ghi nhận và phê duyệt.
- **Đồng nhất cổng mở với dịch vụ dễ bị khai thác:** cần nhận diện phần mềm, phiên bản, cấu hình, xác thực và bối cảnh.
- **Đồng nhất `filtered` với `closed`:** kết quả lọc không chứng minh dịch vụ không tồn tại.
- **Chỉ kiểm tra TCP:** bỏ qua các dịch vụ UDP hoặc giao thức khác.
- **Chỉ quét từ một vị trí:** không thấy được khác biệt giữa Internet, VPN, mạng quản trị và subnet ứng dụng.
- **Không kiểm tra IPv6, NAT và proxy:** có thể bỏ sót đường truy cập không thể hiện trong sơ đồ IPv4 đơn giản.
- **Không cập nhật baseline:** kết quả discovery không thể phân biệt thay đổi hợp lệ với cổng bất thường.
- **Không xác minh sau khi đóng cổng:** listener hoặc rule có thể được tự động tạo lại ở lần triển khai tiếp theo.

## 12. Tự kiểm tra

1. Vì sao `TCP/8443` không tự cho biết dịch vụ đang chạy là HTTPS, giao diện quản trị hay một ứng dụng tùy biến?
2. Một cổng báo `filtered` có đủ căn cứ để kết luận dịch vụ đã tắt không? Cần đối chiếu thêm nguồn nào?
3. Khi một listener chỉ bind trên `127.0.0.1`, điều đó ảnh hưởng thế nào đến khả năng tiếp cận từ mạng khác?
4. Vì sao cần kiểm tra cả TCP và UDP, cũng như nhiều góc nhìn mạng khác nhau?
5. Khi phát hiện cổng quản trị không nằm trong baseline, bạn cần thu thập bằng chứng nào trước khi đề xuất giới hạn hoặc tắt dịch vụ?

Khi trả lời được các câu hỏi này, bạn có thể thực hiện một đợt rà soát cổng không theo chuẩn có phạm vi rõ ràng, nhận diện dịch vụ bằng nhiều nguồn bằng chứng, đánh giá đúng đường tiếp cận và chuyển phát hiện cho chủ sở hữu xử lý. Kết quả cần được đưa trở lại inventory và baseline để các thay đổi tiếp theo có thể được phát hiện, giải thích và kiểm soát.
