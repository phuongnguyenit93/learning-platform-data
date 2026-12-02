# Host asset

Máy chủ, máy trạm, máy ảo và nút tính toán là những nơi ứng dụng, dịch vụ và dữ liệu thực sự chạy. Chúng kết nối với mạng, nhận danh tính, lưu thông tin xác thực, thực thi mã và cung cấp các điểm quản trị. Nếu một host bị bỏ sót khỏi danh mục tài sản hoặc không có chủ sở hữu rõ ràng, tổ chức có thể không biết ai cần vá lỗi, ai được phép thay đổi cấu hình, dữ liệu nào đang nằm trên đó và đường nào có thể dẫn từ host tới hệ thống quan trọng.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, quản lý host asset là một phần của kiểm kê tài sản và giảm bề mặt tấn công. Mục tiêu là nhận diện từng host có liên quan, hiểu vai trò và mức phơi bày của nó, liên kết host với chủ sở hữu, danh tính, mạng, workload và dữ liệu, sau đó ưu tiên gia cố và theo dõi thay đổi.

## 1. Host asset là gì?

**Host asset** là một hệ thống tính toán có danh tính và vòng đời quản lý riêng, có khả năng chạy hệ điều hành hoặc môi trường thực thi và tham gia vào hoạt động của tổ chức. Host có thể là thiết bị vật lý, máy ảo, máy chủ cloud, máy trạm của nhân viên, máy chủ tại văn phòng, nút trong cụm tính toán hoặc thiết bị chuyên dụng có khả năng thực thi và kết nối mạng.

Các ví dụ thường gặp:

| Nhóm host | Ví dụ | Đặc điểm cần quản lý |
|---|---|---|
| Máy chủ vật lý | Server trong trung tâm dữ liệu, máy chủ tại chi nhánh | Phần cứng, firmware, hệ điều hành, vị trí vật lý, cổng quản trị và kết nối mạng |
| Máy ảo | VM trên nền tảng ảo hóa nội bộ hoặc cloud | Instance ID, image nguồn, snapshot, cấu hình máy, security group và vòng đời cấp phát |
| Máy trạm | Laptop, desktop, workstation của nhân viên hoặc nhà thầu | Người sử dụng, trạng thái mã hóa ổ đĩa, EDR, quyền local admin, cập nhật và khả năng truy cập từ xa |
| Máy chủ cloud | Compute instance, bare-metal instance, máy chủ trong tài khoản cloud | Cloud account/project, region, subnet, role gắn với máy, metadata service và cấu hình công khai |
| Nút cụm tính toán | Kubernetes node, worker node, node xử lý dữ liệu | Cluster, node pool, workload đang chạy, quyền của node và luồng quản trị |
| Host chuyên dụng | Thiết bị mạng có hệ điều hành, appliance bảo mật, máy chủ điều khiển công nghiệp | Firmware, giao diện quản trị, giao thức chuyên dụng, giới hạn cập nhật và phụ thuộc nhà cung cấp |

Ranh giới giữa host và workload cần được ghi rõ. Một máy ảo có thể chạy nhiều dịch vụ; một Kubernetes node có thể chạy nhiều pod; một container có thể được tạo và hủy liên tục. Host là tài sản nền tảng hoặc thiết bị thực thi, còn ứng dụng, container image, pod và tiến trình là workload hoặc thành phần chạy trên host. Mối quan hệ giữa chúng rất quan trọng khi lần theo đường tấn công.

Host cũng không đồng nghĩa với địa chỉ IP hay hostname. IP có thể thay đổi, hostname có thể được tái sử dụng và một host có thể có nhiều giao diện mạng. Cần dùng mã định danh ổn định của nền tảng hoặc tổ chức, rồi liên kết các tên và địa chỉ đang được sử dụng với mã đó.

## 2. Vì sao cần kiểm kê host asset?

Một host thường nằm giữa nhiều phần của bề mặt tấn công:

- Host nhận kết nối từ người dùng, đối tác, dịch vụ khác hoặc mạng quản trị.
- Host thực thi mã ứng dụng và xử lý dữ liệu.
- Host sử dụng tài khoản dịch vụ, workload identity, khóa hoặc secrets.
- Host có thể truy cập cơ sở dữ liệu, kho lưu trữ, API nội bộ hoặc mặt phẳng điều khiển cloud.
- Host tạo log và tín hiệu bảo mật để phát hiện hoạt động bất thường.

Khi host không có trong kiểm kê, các quy trình bảo mật có thể không áp dụng đúng: máy không được vá, không có EDR, không được sao lưu, không nằm trong phạm vi giám sát hoặc không được thu hồi khi ngừng sử dụng. Một host cũ vẫn kết nối vào mạng có thể trở thành điểm vào ít được chú ý; một máy thử nghiệm có quyền production có thể tạo đường đi tới dữ liệu quan trọng.

Kiểm kê tốt giúp trả lời các câu hỏi:

1. Host nào đang tồn tại hoặc có thể truy cập hệ thống?
2. Host phục vụ chức năng gì, thuộc môi trường nào và ai chịu trách nhiệm?
3. Host đang chạy hệ điều hành, phiên bản và workload nào?
4. Host có thể được truy cập từ đâu, qua giao diện nào và bằng danh tính nào?
5. Host kết nối tới dữ liệu, dịch vụ và ranh giới tin cậy nào?
6. Những kiểm soát nào đang hoạt động và bằng chứng cập nhật gần nhất là gì?
7. Host có còn cần thiết không, và quy trình thu hồi đã hoàn tất chưa?

## 3. Xây dựng bản ghi host có thể kiểm chứng

Một bản ghi host cần đủ thông tin để đội vận hành tìm được đúng tài sản, hiểu tác động và giao việc xử lý cho đúng người. Không nên dựa vào một trường đơn lẻ như IP hoặc tên máy để xác định host.

### 3.1. Định danh và vị trí

Các trường định danh nên bao gồm:

| Trường | Ý nghĩa |
|---|---|
| Asset ID | Mã định danh ổn định trong CMDB hoặc hệ thống kiểm kê |
| Platform ID | Instance ID, VM ID, device ID hoặc mã do nền tảng quản lý cấp |
| Hostname/FQDN | Tên máy hiện tại và tên miền đầy đủ nếu có |
| Serial hoặc hardware ID | Số serial hay mã phần cứng đối với thiết bị vật lý |
| IP và interface | Địa chỉ IPv4/IPv6, giao diện mạng và thời điểm ghi nhận |
| Vị trí | Cloud account/project, region, zone, cluster, trung tâm dữ liệu hoặc địa điểm |
| Môi trường | Production, staging, development, test hoặc lab |
| Trạng thái vòng đời | Đang yêu cầu, đang cấp phát, hoạt động, bảo trì, ngừng hoạt động hoặc đã thu hồi |

Các giá trị có thể thay đổi phải đi kèm thời điểm quan sát. Ví dụ, IP được ghi nhận từ DHCP hôm qua không đủ để kết luận host hiện tại đang dùng địa chỉ đó. Nếu một hostname được tái sử dụng, lịch sử ánh xạ phải giúp phân biệt tài sản cũ và tài sản mới.

### 3.2. Vai trò và chủ sở hữu

Mỗi host cần có người hoặc nhóm chịu trách nhiệm. Nên phân biệt các vai trò sau:

- **Chủ sở hữu nghiệp vụ (business owner):** chịu trách nhiệm về mục đích, mức quan trọng và tác động nghiệp vụ khi host ngừng hoạt động.
- **Chủ sở hữu kỹ thuật (technical owner):** chịu trách nhiệm thiết kế, cấu hình, vận hành và xử lý thay đổi của host.
- **Đơn vị quản lý (custodian/operator):** trực tiếp quản trị phần cứng, hệ điều hành, nền tảng ảo hóa hoặc dịch vụ cloud.
- **Đầu mối bảo mật:** phối hợp đánh giá rủi ro, theo dõi kiểm soát và xử lý phát hiện bảo mật.

Một người có thể đảm nhiệm nhiều vai trò, nhưng bản ghi phải thể hiện trách nhiệm nào đang được giao. Nhóm chung như “IT” hoặc “Cloud” thường chưa đủ để chuyển một phát hiện cụ thể thành công việc có người nhận. Cần có nhóm sở hữu và kênh liên hệ đang hoạt động.

### 3.3. Cấu hình, workload và dữ liệu

Ghi nhận các thuộc tính giúp hiểu host đang làm gì và có thể gây tác động tới đâu:

- Nhà cung cấp hoặc nền tảng, loại máy, CPU, bộ nhớ và kiến trúc nếu liên quan.
- Hệ điều hành, phiên bản, kernel, firmware và trạng thái hỗ trợ.
- Vai trò máy: web server, application server, database host, bastion, worker, endpoint người dùng hoặc thiết bị chuyên dụng.
- Dịch vụ và cổng đang lắng nghe; agent quản trị và công cụ truy cập từ xa.
- Workload, ứng dụng, container runtime, cluster và image liên quan.
- Dữ liệu được xử lý hoặc lưu trữ; mức phân loại và yêu cầu bảo vệ.
- Danh tính máy, service account, workload identity, secrets và chứng thư có thể được sử dụng.
- Chính sách sao lưu, phục hồi, logging, EDR và quản lý cấu hình.

Không nên lưu giá trị bí mật như mật khẩu, private key hoặc token vào CMDB. Chỉ ghi nhận loại thông tin xác thực, hệ thống quản lý bí mật, chủ sở hữu và quy trình thu hồi tương ứng.

## 4. Phát hiện host từ nhiều nguồn

Không một nguồn dữ liệu nào phản ánh đầy đủ tất cả host. Nên kết hợp dữ liệu từ các hệ thống quản lý, nền tảng và quan sát đang có, sau đó đối chiếu theo định danh.

| Nguồn | Có thể phát hiện hoặc xác minh | Giới hạn cần lưu ý |
|---|---|---|
| CMDB hoặc danh mục tài sản | Asset ID, chủ sở hữu, mục đích, trạng thái và vòng đời | Có thể thiếu host tạo tự động hoặc thông tin chưa được cập nhật |
| Cloud inventory/API | Instance, account/project, region, tag, subnet, role và trạng thái máy | Có thể bỏ sót tài khoản hoặc vùng chưa được kết nối vào quy trình kiểm kê |
| Nền tảng ảo hóa | VM, hypervisor, template, snapshot và cấu hình tài nguyên | Cần liên kết VM với hệ thống nghiệp vụ và người sở hữu |
| EDR/endpoint management | Thiết bị đã cài agent, hệ điều hành, trạng thái bảo vệ và lần kết nối gần nhất | Host chưa cài hoặc agent bị tắt có thể không xuất hiện |
| DHCP, DNS và IPAM | Ánh xạ tên, IP, lease và vùng mạng | Dữ liệu có tính thời điểm; IP không phải định danh bền vững |
| Mạng và firewall | Host phát sinh lưu lượng, cổng mở, vùng mạng và kết nối | Quan sát lưu lượng không tự xác định được chủ sở hữu hoặc mục đích |
| Vulnerability management | Host được quét, hệ điều hành và phát hiện lỗ hổng | Phạm vi quét và thông tin xác thực có thể không bao phủ mọi tài sản |
| IaC và hệ thống triển khai | Host được khai báo trong cấu hình và quy trình cấp phát | Cấu hình khai báo có thể khác trạng thái đang chạy |
| Procurement và quản lý thiết bị | Thiết bị được mua, cấp phát hoặc trả lại | Không phản ánh đầy đủ cấu hình và trạng thái kết nối hiện tại |
| Log xác thực và quản trị | Host hoặc danh tính đã truy cập hệ thống | Nhật ký có thể thiếu, hết hạn hoặc không gắn được với asset ID |

### Quy trình đối chiếu

1. Thu thập bản ghi từ các nguồn đã được phép sử dụng.
2. Chuẩn hóa hostname, ID nền tảng, serial, account, region và địa chỉ mạng.
3. Ghép bản ghi bằng ID ổn định trước; chỉ dùng hostname hoặc IP làm tín hiệu bổ trợ.
4. Xử lý trường hợp một host có nhiều IP, nhiều hostname hoặc nhiều agent record.
5. Phát hiện tài sản chỉ có ở một nguồn, tài sản trùng và tài sản không còn được quan sát.
6. Giao xác minh cho chủ sở hữu kỹ thuật hoặc nhóm vận hành.
7. Cập nhật trạng thái và lưu nguồn, thời điểm, độ tin cậy của từng kết luận.

Ví dụ, cloud inventory có một VM đang chạy nhưng CMDB không có bản ghi tương ứng. Đây là tài sản chưa được đối chiếu, không phải bằng chứng ngay lập tức rằng VM là trái phép. Cần xác minh account, tag, người tạo, workload và chủ sở hữu; sau đó bổ sung hồ sơ hoặc xử lý theo quy trình quản trị tài sản.

## 5. Phân loại host theo mức phơi bày và vai trò

Phân loại giúp nhóm bảo mật biết host nào cần kiểm soát nghiêm ngặt hơn và kiểm thử ở đâu. Có thể kết hợp nhiều chiều thay vì gắn một nhãn đơn giản.

### 5.1. Theo khả năng tiếp cận

- **Internet-facing:** có địa chỉ hoặc dịch vụ có thể được truy cập trực tiếp từ Internet.
- **Partner-facing:** có kết nối với mạng hoặc dịch vụ của đối tác.
- **Internal:** chỉ có thể tiếp cận qua mạng hoặc danh tính nội bộ.
- **Management plane:** dùng để quản trị host, hạ tầng, tài khoản hoặc hệ thống khác.
- **Isolated/restricted:** nằm trong vùng mạng giới hạn và chỉ có một số đường truy cập được phê duyệt.

Phân loại cần dựa trên đường đi thực tế, bao gồm firewall, load balancer, VPN, proxy, peering, route và quyền truy cập. Host không có IP công khai vẫn có thể bị tiếp cận qua một host trung gian hoặc dịch vụ nội bộ đã bị xâm nhập.

### 5.2. Theo mức quan trọng

Đánh giá vai trò nghiệp vụ, dữ liệu, quyền và tác động khi host bị kiểm soát:

| Mức | Ví dụ | Hệ quả cần cân nhắc |
|---|---|---|
| Rất cao | Bastion quản trị, máy chủ định danh, host chứa khóa hoặc xử lý dữ liệu trọng yếu | Có thể mở đường tới nhiều hệ thống hoặc quyền rộng |
| Cao | Máy chủ production, database host, runner triển khai production | Có thể ảnh hưởng trực tiếp tới dịch vụ hoặc dữ liệu quan trọng |
| Trung bình | Máy chủ staging có kết nối nội bộ, máy trạm xử lý nghiệp vụ | Có thể trở thành bước trung gian hoặc chứa dữ liệu không công khai |
| Thấp hơn | Máy lab cô lập, thiết bị thử nghiệm không có dữ liệu thật | Tác động thường giới hạn hơn nhưng vẫn cần kiểm soát kết nối và vòng đời |

Mức quan trọng không thay thế đánh giá rủi ro. Một host lab có thể trở nên rủi ro cao nếu giữ secrets production hoặc kết nối được vào mạng quản trị. Ngược lại, một host công khai có thể có tác động giới hạn nếu chỉ phục vụ nội dung tĩnh và được cô lập tốt.

## 6. Liên kết host với bề mặt tấn công

Để đánh giá host, cần hiểu các điểm tương tác và quan hệ của nó. Một host có thể có nhiều điểm vào:

- Cổng dịch vụ ứng dụng hoặc API đang lắng nghe.
- SSH, RDP, giao diện quản trị, agent hỗ trợ hoặc remote management.
- Giao diện cloud control plane, hypervisor hoặc Kubernetes node management.
- Tác vụ định kỳ, job runner, agent cập nhật và công cụ triển khai.
- Dịch vụ chia sẻ tệp, cơ sở dữ liệu hoặc giao thức nội bộ.
- Danh tính máy và quyền truy cập tới API, secrets hoặc kho dữ liệu.

Với mỗi host, hãy ghi nhận nguồn truy cập, cổng/giao thức, dịch vụ đích, phương thức xác thực, danh tính được sử dụng và mục tiêu có thể truy cập tiếp. Các kết nối đi ra cũng quan trọng: host có thể gọi API bên ngoài, tải package, gửi dữ liệu hoặc truy cập control plane.

### Theo dõi ranh giới tin cậy

Host có thể nằm ở một hoặc nhiều ranh giới:

- Internet hoặc mạng đối tác sang vùng DMZ.
- Mạng người dùng sang mạng máy chủ.
- Host ứng dụng sang cơ sở dữ liệu.
- Workload trên node sang dịch vụ quản trị của cluster.
- Máy ảo sang cloud control plane hoặc metadata service.
- Host build sang kho artifact và môi trường triển khai.

Ở mỗi ranh giới, xác định dữ liệu và danh tính đi qua, quyền được sử dụng, kiểm soát xác thực và khả năng giám sát. Đừng mặc định rằng host thuộc mạng nội bộ thì mọi tiến trình trên đó đều đáng tin cậy.

### Ví dụ về một đường tấn công

Một máy chủ web production nhận lưu lượng từ Internet. Ứng dụng có lỗ hổng xử lý đầu vào và chạy bằng tài khoản dịch vụ có quyền đọc nhiều kho dữ liệu. Nếu host đồng thời có quyền truy cập SSH từ một vùng quản trị rộng, kẻ tấn công có thể tìm cách chuyển từ lỗi ứng dụng sang truy cập dữ liệu hoặc di chuyển sang hệ thống khác.

Sơ đồ sau minh họa một chuỗi giả định cần kiểm chứng:

```mermaid
flowchart LR
    A["Internet"] --> B["Load balancer / WAF"]
    B --> C["Web host"]
    C --> D["Application process"]
    D --> E["Service identity"]
    E --> F["Database / object storage"]
    C -. "Quản trị từ xa" .-> G["Management network"]
    G --> H["Bastion / admin host"]
    classDef exposed fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class A,B,C exposed
    class D,E,F,G,H internal
```

Đây là mô hình minh họa, không khẳng định rằng một host cụ thể có lỗ hổng hoặc quyền như vậy. Khi áp dụng, cần xác minh cấu hình mạng, tiến trình, danh tính, quyền dữ liệu và log thực tế. Các biện pháp như thu hẹp quyền service identity, tách vùng quản trị, giới hạn kết nối đi ra và giám sát tiến trình giúp giảm khả năng nối các bước thành một đường tấn công hoàn chỉnh.

## 7. Gia cố host theo vai trò

Gia cố host bắt đầu bằng baseline phù hợp với loại hệ điều hành và vai trò, sau đó kiểm tra trạng thái thực tế. Một cấu hình an toàn cho máy trạm không nhất thiết phù hợp với database host hoặc thiết bị chuyên dụng.

### Hệ điều hành và phần mềm

- Dùng phiên bản hệ điều hành và firmware còn được hỗ trợ; lập kế hoạch thay thế phiên bản hết vòng đời.
- Áp dụng bản vá theo mức độ nghiêm trọng, khả năng tiếp cận và mức quan trọng của host.
- Gỡ hoặc tắt dịch vụ, package, cổng và tài khoản mặc định không cần thiết.
- Dùng cấu hình chuẩn có quản lý phiên bản; phát hiện drift giữa baseline và trạng thái đang chạy.
- Hạn chế phần mềm được cài và kiểm soát nguồn cài đặt.

### Danh tính và quyền

- Dùng tài khoản cá nhân cho truy cập tương tác và danh tính riêng cho workload.
- Hạn chế quyền local administrator/root; cấp quyền nâng cao theo nhu cầu và thời hạn.
- Bật MFA cho truy cập quản trị khi có thể; dùng bastion hoặc giải pháp quản lý truy cập tập trung.
- Không nhúng secrets trong image, script, user data hoặc file cấu hình dễ đọc.
- Lưu secrets trong hệ thống quản lý chuyên dụng, giới hạn quyền và xoay vòng khi cần.
- Thu hồi tài khoản, khóa và chứng thư khi host hoặc người dùng không còn cần truy cập.

### Mạng và bề mặt dịch vụ

- Chỉ mở cổng và giao thức cần thiết; giới hạn nguồn truy cập theo vai trò.
- Phân đoạn host theo môi trường, chức năng và mức nhạy cảm.
- Hạn chế kết nối đi ra để giảm khả năng tải công cụ, truyền dữ liệu hoặc di chuyển ngang.
- Tách giao diện quản trị khỏi lưu lượng nghiệp vụ.
- Bảo vệ dịch vụ metadata và giao diện điều khiển của nền tảng theo khuyến nghị của nhà cung cấp.
- Rà soát định kỳ các rule firewall, security group, route và kết nối VPN.

### Phát hiện và phục hồi

- Cài và duy trì EDR/endpoint protection phù hợp với nền tảng.
- Thu thập log xác thực, thay đổi quyền, tiến trình, dịch vụ, cấu hình và kết nối quan trọng.
- Đồng bộ thời gian để có thể đối chiếu sự kiện giữa host và dịch vụ khác.
- Theo dõi trạng thái agent, lần gửi log cuối, cập nhật và chính sách bảo vệ.
- Sao lưu dữ liệu và cấu hình cần thiết; kiểm tra khả năng khôi phục theo yêu cầu nghiệp vụ.
- Xác định quy trình cô lập host, bảo toàn bằng chứng và xây dựng lại từ image đáng tin cậy.

### Host cloud và máy ảo

Với host cloud, bổ sung các kiểm soát theo nền tảng:

- Gắn host với đúng account/project, region, subnet, security group và chủ sở hữu.
- Dùng image chuẩn đã được kiểm tra và cập nhật; quản lý image, snapshot và template theo vòng đời.
- Gắn workload identity với quyền tối thiểu; tránh khóa truy cập dài hạn trong máy.
- Kiểm tra khả năng truy cập metadata service và giới hạn quyền lấy thông tin định danh từ đó.
- Theo dõi thay đổi tag, role, địa chỉ công khai, disk, snapshot và cấu hình mạng.
- Xóa hoặc thu hồi snapshot, disk và IP không còn cần thiết theo quy trình lưu giữ.

### Host chạy container và cụm điều phối

Host container cần được quản lý ở cả lớp node và workload:

- Dùng node image được duy trì và vá lỗi; giới hạn quyền quản trị node.
- Tách node pool theo mức tin cậy và loại workload khi kiến trúc yêu cầu.
- Không cho workload không tin cậy dùng đặc quyền của host hoặc mount tài nguyên nhạy cảm nếu không có lý do.
- Hạn chế quyền của container runtime và service account; áp dụng chính sách network phù hợp.
- Theo dõi pod, image, node assignment và thay đổi cấu hình cluster để nối workload với host tương ứng.
- Khi pod hoặc container được thay thế, vẫn giữ được lịch sử liên kết với node, image và danh tính đã chạy nó.

Với thiết bị chuyên dụng hoặc hệ thống cũ không thể cập nhật theo cách thông thường, cần ghi rõ giới hạn, biện pháp bù trừ như phân đoạn mạng, allowlist, giám sát bổ sung và kế hoạch thay thế.

## 8. Quản lý vòng đời host

Host phải có quy trình từ khi được yêu cầu đến khi thu hồi. Mỗi giai đoạn đều có thể tạo hoặc đóng điểm vào.

| Giai đoạn | Việc cần thực hiện | Bằng chứng cần lưu |
|---|---|---|
| Yêu cầu | Nêu mục đích, môi trường, dữ liệu, mức quan trọng và chủ sở hữu | Yêu cầu cấp phát và phê duyệt |
| Cấp phát | Chọn image, mạng, danh tính, baseline và công cụ quản lý | Cấu hình ban đầu, asset ID và nguồn tạo |
| Bàn giao | Gắn business owner, technical owner, nhóm vận hành và kênh liên hệ | Bản ghi tài sản đã xác nhận |
| Vận hành | Vá lỗi, giám sát, sao lưu, rà soát quyền và kiểm tra baseline | Trạng thái kiểm soát, log và lịch sử thay đổi |
| Thay đổi | Đánh giá tác động khi đổi vai trò, mạng, dữ liệu, image hoặc quyền | Hồ sơ thay đổi và kết quả xác minh |
| Bảo trì | Theo dõi thời gian ngừng, quyền truy cập hỗ trợ và cấu hình tạm thời | Nhật ký bảo trì và xác nhận khôi phục |
| Thu hồi | Gỡ khỏi mạng, thu hồi danh tính, xử lý dữ liệu và cập nhật inventory | Xác nhận xóa/thu hồi và trạng thái cuối |

Không nên đánh dấu host đã thu hồi chỉ vì máy không còn phản hồi ping hoặc đã bị xóa khỏi một bảng quản lý. Cần kiểm tra instance, disk, snapshot, IP, DNS, tài khoản, khóa, chứng thư, bản sao lưu và kết nối phụ thuộc. Nếu dữ liệu phải được giữ theo chính sách, ghi rõ nơi lưu, quyền truy cập và thời hạn.

## 9. Phát hiện sai lệch và host không được quản lý

Các dấu hiệu cần điều tra gồm:

- Host đang chạy trong cloud nhưng không có asset record hoặc owner.
- Host có trong CMDB nhưng lâu ngày không thấy trên nền tảng hoặc mạng.
- Host không có EDR, agent quản lý hoặc log gửi về trong thời gian dài.
- Host dùng hệ điều hành hết hỗ trợ hoặc có bản vá quan trọng chưa áp dụng.
- Host xuất hiện cổng, dịch vụ, IP công khai hoặc quyền mới ngoài thay đổi được phê duyệt.
- Host thử nghiệm có dữ liệu thật, secrets hoặc kết nối tới production.
- Host đã ngừng sử dụng nhưng tài khoản, snapshot, disk hoặc rule mạng vẫn tồn tại.

Một dấu hiệu đơn lẻ có thể có nguyên nhân hợp lệ. Ví dụ, agent không kết nối có thể do host đang tắt hoặc mạng bảo trì. Hãy ghi lại nguồn phát hiện, thời điểm, độ tin cậy và kết quả xác minh trước khi kết luận. Những host không có owner hoặc không thể xác định mục đích cần được chuyển tới quy trình quản trị tài sản để chỉ định người xử lý.

Để phát hiện drift, so sánh trạng thái mong muốn trong IaC hoặc baseline với trạng thái thực tế. Khi có sai lệch, xác định đó là thay đổi hợp lệ chưa cập nhật tài liệu, cấu hình ngoài quy trình hay dấu hiệu xâm nhập. Tránh tự động sửa một host quan trọng nếu chưa hiểu tác động vận hành và quy trình thay đổi yêu cầu phê duyệt.

## 10. Ưu tiên xử lý host theo rủi ro

Không thể xử lý mọi host cùng lúc. Nên ưu tiên theo khả năng bị tiếp cận, mức quan trọng, quyền và dữ liệu, tình trạng kiểm soát và độ chắc chắn của thông tin.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Phơi bày | Host có dịch vụ công khai, kết nối đối tác hoặc giao diện quản trị rộng không? |
| Tài sản phía sau | Host xử lý dữ liệu nào và hỗ trợ dịch vụ nghiệp vụ nào? |
| Quyền | Host hoặc workload có quyền quản trị, đọc dữ liệu rộng hay triển khai mã không? |
| Tình trạng bảo vệ | Hệ điều hành còn hỗ trợ không, bản vá và EDR có hoạt động không? |
| Kết nối | Host có thể truy cập mạng, secrets, database hoặc control plane nào? |
| Khả năng phát hiện | Log, cảnh báo và người chịu trách nhiệm có sẵn sàng không? |
| Độ tin cậy dữ liệu | Asset ID, owner, cấu hình và trạng thái có được xác minh gần đây không? |

Ví dụ về quyết định ưu tiên:

| Host | Nhận định | Việc nên làm trước |
|---|---|---|
| Web host production có IP công khai, OS sắp hết hỗ trợ | Phơi bày cao và rủi ro bản vá tăng | Lập kế hoạch nâng cấp, rà soát dịch vụ/cổng, kiểm tra EDR và quyền ứng dụng |
| Bastion có quyền quản trị nhiều vùng nhưng chưa bật MFA | Có thể mở rộng quyền truy cập tới nhiều host | Bật MFA, giới hạn nguồn, dùng truy cập theo yêu cầu và ghi log phiên |
| Máy trạm nhân viên không gửi log EDR | Thiếu khả năng phát hiện và phản ứng | Xác minh agent, trạng thái thiết bị và khả năng kết nối quản lý |
| VM thử nghiệm có role đọc bucket production | Môi trường không phải production vẫn có quyền dữ liệu thật | Thu hẹp hoặc thu hồi role, kiểm tra dữ liệu và secrets trên VM |
| Máy chủ cũ đã tắt nhưng còn snapshot và tài khoản dịch vụ | Tài sản có thể còn dữ liệu và quyền tồn dư | Xác nhận nhu cầu lưu trữ, giới hạn truy cập, thu hồi danh tính và lịch xóa |

Khi quyết định ưu tiên, ghi rõ bằng chứng, người chịu trách nhiệm, hành động, thời hạn và tiêu chí hoàn tất. Nếu không thể vá ngay, dùng biện pháp tạm thời phù hợp như cô lập mạng, tắt dịch vụ không cần, hạn chế nguồn truy cập hoặc tăng giám sát; đồng thời đặt thời hạn xem xét lại.

## 11. Theo dõi chất lượng inventory

Danh mục host chỉ hữu ích khi được cập nhật và có thể đối chiếu. Một số chỉ số vận hành có thể theo dõi:

- Tỷ lệ host đang hoạt động có Asset ID và chủ sở hữu được xác nhận.
- Số host hoạt động chỉ xuất hiện trong một nguồn dữ liệu.
- Số host thiếu EDR, logging hoặc công cụ quản lý bắt buộc.
- Số host chạy hệ điều hành hết hỗ trợ hoặc quá hạn vá lỗi.
- Số host có giao diện quản trị hoặc dịch vụ công khai chưa được phê duyệt.
- Số host không có lần xác minh gần đây hoặc chưa xác định được mục đích.
- Số host đã ngừng nhưng còn IP, disk, snapshot, tài khoản hoặc quyền.
- Thời gian trung bình từ phát hiện host mới đến khi có owner và baseline.

Mỗi chỉ số cần định nghĩa phạm vi và mẫu số. Ví dụ, tỷ lệ host có EDR chỉ nên tính trên những loại host mà giải pháp EDR hỗ trợ và chính sách yêu cầu cài đặt. Thiết bị chuyên dụng có ngoại lệ phải được ghi nhận riêng cùng biện pháp bù trừ.

Nên đặt lịch đối chiếu định kỳ và kích hoạt cập nhật khi có sự kiện: tạo máy mới, thay đổi mạng, đổi owner, nâng cấp hệ điều hành, thêm workload, thay đổi role hoặc thu hồi host. Với môi trường cloud và container có tính động cao, nên dùng nguồn inventory tự động và lưu lịch sử để theo dõi tài sản tồn tại ngắn hạn.

## 12. Ví dụ áp dụng: kiểm kê cụm máy chủ ứng dụng

Một nhóm vận hành có ba VM chạy ứng dụng đặt hàng, một VM chạy worker xử lý hóa đơn và một bastion để quản trị. Danh mục ban đầu chỉ ghi hostname và IP. Khi đối chiếu cloud inventory, EDR và CMDB, nhóm phát hiện một VM worker không có owner, bastion dùng role có quyền rộng và một VM staging vẫn truy cập được bucket production.

Nhóm bổ sung hồ sơ theo từng host:

| Host | Vai trò | Owner | Điểm cần xử lý |
|---|---|---|---|
| app-prod-01 | Web/application production | Nhóm nền tảng ứng dụng | Xác nhận cổng, baseline, EDR và quyền workload |
| app-prod-02 | Web/application production | Nhóm nền tảng ứng dụng | Đối chiếu phiên bản OS và kết nối database |
| app-prod-03 | Web/application production | Nhóm nền tảng ứng dụng | Kiểm tra cấu hình mạng và lịch vá |
| invoice-worker-01 | Xử lý hóa đơn | Chưa xác định, cần giao owner | Xác định dữ liệu, danh tính và quyền kho lưu trữ |
| bastion-admin-01 | Quản trị host | Nhóm hạ tầng | Thu hẹp role, bật MFA và ghi log phiên |
| app-stage-01 | Staging | Nhóm phát triển | Thu hồi quyền đọc bucket production nếu không có nhu cầu |

Tiếp theo, nhóm xác minh các điểm vào và đường kết nối, cập nhật owner, áp dụng baseline theo vai trò và ghi lại bằng chứng khắc phục. Họ cũng kiểm tra rằng worker chỉ đọc vùng dữ liệu cần thiết, bastion chỉ truy cập các host được phê duyệt và staging không còn quyền production không cần thiết. Sau khi thay đổi, inventory được đối chiếu lại với cloud inventory và EDR.

Kết quả không chỉ là danh sách sáu máy. Nhóm đã biết mỗi host làm gì, ai chịu trách nhiệm, host có thể truy cập từ đâu, quyền nào đang được dùng và đường nào có thể dẫn tới dữ liệu quan trọng.

## 13. Danh sách tự kiểm tra

Trước khi coi một host asset đã được quản lý, hãy kiểm tra:

1. Host có Asset ID hoặc định danh nền tảng ổn định, hostname và vị trí hiện tại không?
2. Có business owner, technical owner và nhóm vận hành rõ ràng không?
3. Đã biết hệ điều hành, phiên bản, vai trò, workload và dữ liệu liên quan chưa?
4. Đã xác định giao diện quản trị, dịch vụ lắng nghe, nguồn truy cập và kết nối đi ra chưa?
5. Danh tính máy, quyền, secrets và chứng thư có được quản lý theo nguyên tắc tối thiểu không?
6. Host có baseline, bản vá, EDR, logging, sao lưu và quy trình phục hồi phù hợp không?
7. Host đã được đối chiếu giữa CMDB, cloud inventory, EDR và nguồn mạng chưa?
8. Trạng thái vòng đời và quy trình thu hồi có xử lý cả disk, snapshot, IP, DNS và danh tính không?
9. Các ngoại lệ hoặc sai lệch có owner, bằng chứng, thời hạn và tiêu chí đóng không?

Nếu chưa trả lời được, hãy ghi rõ phần thiếu, nguồn cần xác minh và người chịu trách nhiệm. Một host asset được quản lý tốt phải có danh tính rõ ràng, mục đích và owner cụ thể, đường truy cập có thể giải thích, kiểm soát có bằng chứng và trạng thái vòng đời được cập nhật.
