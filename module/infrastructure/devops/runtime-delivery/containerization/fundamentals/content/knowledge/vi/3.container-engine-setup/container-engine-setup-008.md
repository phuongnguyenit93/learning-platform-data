# Quyền truy cập Docker socket và hệ quả của nhóm docker

Docker CLI giao tiếp với Docker Engine thông qua Docker API. Trên Linux, cách kết nối cục bộ phổ biến là Unix domain socket tại đường dẫn **/var/run/docker.sock** (thường liên kết đến **/run/docker.sock**). Quyền truy cập socket quyết định tiến trình nào có thể gửi yêu cầu đến daemon. Với Docker Engine chạy bằng quyền root, người có thể điều khiển daemon thường có khả năng kiểm soát gần như toàn bộ host. Vì vậy, thêm một tài khoản vào nhóm **docker** là một quyết định cấp quyền đặc biệt nhạy cảm.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý Docker socket là một phần của bảo mật runtime: nó xác định ai được quyền yêu cầu engine tạo, thay đổi hoặc xóa container và tài nguyên trên host.

## 1. Docker socket nằm ở đâu trong kiến trúc?

Khi chạy lệnh Docker, CLI thường gửi một yêu cầu HTTP đến Docker API. Với kết nối cục bộ trên Linux, dữ liệu API được truyền qua Unix domain socket thay vì một cổng TCP. Daemon nhận yêu cầu, kiểm tra quyền truy cập và thực hiện thao tác thông qua các thành phần runtime liên quan.

~~~mermaid
flowchart LR
    U[Người dùng hoặc CI job] --> C[Docker CLI]
    C -->|Docker API qua Unix socket| S["/var/run/docker.sock"]
    S --> D[dockerd]
    D --> K[containerd]
    K --> R[runc hoặc runtime OCI]
    R --> H[Kernel và tài nguyên host]
~~~

Sơ đồ mô tả luồng khái quát. Chi tiết triển khai có thể khác theo phiên bản Docker Engine và runtime. Điểm cần nhớ là quyền mở socket cho phép gửi yêu cầu đến Docker daemon; socket là cổng điều khiển engine, không phải thư mục chứa dữ liệu container.

Docker CLI có thể kết nối đến endpoint khác thông qua Docker context hoặc biến môi trường. Vì thế, không phải mọi lệnh Docker đều dùng socket cục bộ. Endpoint có thể là Unix socket, TCP endpoint hoặc kết nối SSH tới host từ xa.

### 1.1. Unix domain socket và quyền hệ thống tệp

Unix domain socket là một cơ chế giao tiếp giữa các tiến trình trên cùng hệ điều hành. Socket có thể xuất hiện như một mục đặc biệt trong filesystem, cho phép hệ điều hành áp dụng quyền sở hữu và quyền truy cập theo user, group và các ACL.

Trên nhiều cài đặt Docker Engine rootful của Linux, socket thường có quyền tương tự:

~~~text
srw-rw---- 1 root docker ... /var/run/docker.sock
~~~

Trong ví dụ này:

- **root** là user sở hữu socket.
- **docker** là group sở hữu socket.
- Owner và group có quyền đọc/ghi; các user khác không có quyền theo mode bits.
- Ký tự **s** ở đầu cho biết đây là socket.

Đây là cấu hình thường gặp, không phải giá trị bất biến. Đường dẫn, owner, group và mode có thể thay đổi theo bản phân phối, cách cài đặt, cấu hình daemon hoặc chế độ rootless. Hãy kiểm tra trên host đang vận hành thay vì mặc định rằng mọi máy đều giống ví dụ.

Có thể quan sát socket bằng:

~~~bash
ls -l /var/run/docker.sock
stat -c '%A %U:%G %n' /var/run/docker.sock
~~~

Nếu đường dẫn không tồn tại, Docker có thể chưa chạy, dùng endpoint khác hoặc cài đặt theo cách khác. Kiểm tra Docker context và cấu hình dịch vụ trước khi kết luận rằng socket đã bị xóa.

### 1.2. CLI và daemon được phân quyền riêng

Docker CLI là chương trình client. Cài đặt CLI không tự động cấp quyền điều khiển daemon. Một người dùng có thể chạy được lệnh **docker --version** nhưng vẫn không có quyền kết nối Docker Engine.

Trên Linux, quyền truy cập socket được hệ điều hành kiểm tra khi tiến trình mở kết nối. Nếu user không phải owner, tiến trình cần thuộc group có quyền phù hợp hoặc được cấp quyền qua ACL. Sau khi kết nối thành công, daemon tiếp nhận các yêu cầu API theo quyền mà endpoint cho phép.

Lớp kiểm tra quyền của socket chỉ trả lời câu hỏi ai được kết nối. Nó không tự phân biệt một user được phép xem container nhưng không được tạo container có đặc quyền. Khi user có quyền truy cập socket rootful thông thường, API cung cấp phạm vi điều khiển rất rộng.

## 2. Nhóm docker có ý nghĩa gì?

Trên nhiều hệ thống Linux, gói Docker tạo group tên **docker** và cấu hình socket để group đó có quyền kết nối. Khi thêm user vào group này, tiến trình mới của user sẽ nhận group bổ sung trong danh sách group của tiến trình. User có thể chạy lệnh Docker mà không cần thêm **sudo** trước mỗi lệnh, miễn là socket và daemon được cấu hình tương ứng.

Kiểm tra group hiện tại:

~~~bash
getent group docker
id
id ten-nguoi-dung
~~~

Lệnh đầu hiển thị các thành viên được ghi trong cơ sở dữ liệu group. Lệnh **id** hiển thị user và group mà tiến trình shell hiện tại đang sử dụng. Danh sách thành viên trong file group và group credentials của một tiến trình đang chạy có thể chưa đồng bộ ngay sau khi thay đổi quyền.

### 2.1. Thêm user vào nhóm docker

Chỉ quản trị viên hoặc người được giao quản lý host mới nên cấp quyền này. Trên hệ thống Linux dùng group **docker**, thao tác phổ biến là:

~~~bash
sudo usermod -aG docker ten-nguoi-dung
~~~

Tùy chọn **-aG** thêm group vào danh sách group bổ sung mà vẫn giữ các group hiện có. Nếu bỏ **-a**, lệnh usermod có thể thay thế danh sách group bổ sung hiện tại và vô tình làm mất quyền truy cập các tài nguyên khác.

Sau khi thêm user, cần đăng xuất rồi đăng nhập lại để phiên làm việc mới nhận group membership. Trong một terminal có thể mở shell mới với group đích bằng:

~~~bash
newgrp docker
~~~

**newgrp** mở một shell mới với group được chọn; kết quả kiểm tra nên dựa trên tiến trình thực tế sẽ chạy Docker. Có thể xác nhận bằng **id** và thử một thao tác đọc an toàn như **docker ps**.

Không nên coi việc thêm vào group là thao tác tiện ích nhỏ. Trên daemon rootful, quyền này tương đương trao khả năng điều khiển một dịch vụ có đặc quyền cao. Hãy yêu cầu phê duyệt theo chính sách quản trị máy chủ, ghi nhận lý do và giới hạn đối tượng được cấp.

### 2.2. Thu hồi quyền nhóm docker

Khi một người không còn cần điều khiển Docker Engine, quản trị viên có thể xóa họ khỏi group:

~~~bash
sudo gpasswd -d ten-nguoi-dung docker
~~~

Thay đổi này cập nhật cơ sở dữ liệu group, nhưng các tiến trình đã chạy có thể vẫn giữ group credentials cũ. Người dùng cần kết thúc các phiên đăng nhập liên quan và đăng nhập lại; với máy chủ nhạy cảm, quản trị viên nên kiểm tra các tiến trình hoặc phiên dịch vụ còn tồn tại trước khi xác nhận quyền đã được thu hồi hoàn toàn.

Sau đó xác minh:

~~~bash
getent group docker
id ten-nguoi-dung
~~~

Nếu tài khoản có nhiều cách nhận group membership, ví dụ qua hệ thống quản lý danh tính tập trung hoặc cấu hình ACL riêng trên socket, chỉ xóa khỏi group chưa chắc đã thu hồi mọi đường truy cập. Cần kiểm tra nguồn cấp quyền thực tế.

## 3. Vì sao nhóm docker có thể tương đương quyền root?

Với Docker Engine rootful, daemon thường chạy với quyền root trên host. Một client có quyền gửi yêu cầu tùy ý đến daemon có thể yêu cầu daemon thực hiện các thao tác vượt quá quyền thông thường của user, chẳng hạn tạo container với quyền cao, truy cập filesystem host qua mount, thay đổi cấu hình mạng hoặc quản lý các container và volume khác.

Ví dụ về tác động ở mức kiến trúc:

- Client có thể yêu cầu tạo container với cấu hình đặc quyền hoặc capabilities mở rộng.
- Client có thể yêu cầu gắn các đường dẫn từ host vào container, tùy quyền daemon và chính sách host.
- Client có thể tạo, dừng, xóa container, image, network và volume thuộc phạm vi daemon quản lý.
- Client có thể thay đổi trạng thái workload khác hoặc làm gián đoạn dịch vụ đang chạy.

Do daemon có quyền cao, các yêu cầu này có thể tạo đường đi từ quyền điều khiển Docker đến quyền kiểm soát host. User không nhất thiết trở thành UID 0 trong mọi tiến trình shell, nhưng quyền điều khiển rootful daemon thường được xem là **root-equivalent** (tương đương root về mặt năng lực kiểm soát hệ thống).

Điều này giải thích vì sao việc thêm user vào group docker có thể tạo ra một ranh giới bảo mật lớn hơn nhiều so với quyền đọc log hoặc xem trạng thái container. Nếu một tài khoản bị xâm nhập, kẻ tấn công có thể sử dụng quyền điều khiển daemon để tác động đến host và các workload khác.

### 3.1. Container không tự giới hạn quyền của Docker daemon

Namespaces và cgroups giúp cô lập tiến trình container và quản lý tài nguyên. Tuy nhiên, Docker daemon rootful hoạt động ở phía host và có thể tạo môi trường chạy theo yêu cầu từ client được ủy quyền. Quyền truy cập Docker API vì vậy nằm bên ngoài ranh giới thông thường của một container.

Việc ứng dụng chạy trong container không có nghĩa user điều khiển daemon chỉ có quyền trong container đó. Nếu một container được gắn Docker socket của host, tiến trình bên trong container có thể gửi yêu cầu đến daemon thông qua socket được mount. Khi đó, quyền thực tế phụ thuộc daemon và endpoint được cung cấp; container có thể trở thành một đường điều khiển host.

Không nên mount Docker socket vào container của ứng dụng, job CI hoặc công cụ bên thứ ba nếu không có đánh giá rủi ro và kiểm soát đặc biệt. Các cơ chế như seccomp, AppArmor hoặc SELinux có thể bổ sung bảo vệ cho workload, nhưng không nên dùng chúng làm lý do để trao quyền truy cập socket rootful một cách rộng rãi.

### 3.2. Rủi ro trong môi trường CI/CD

Một runner CI thường thực thi mã từ repository, pull request hoặc pipeline. Nếu runner có quyền truy cập Docker socket của host, mã được chạy trong job có thể điều khiển daemon và ảnh hưởng đến các job khác, cache, image, volume hoặc host tùy cấu hình.

Rủi ro tăng cao khi nhiều nhóm hoặc nhiều repository không cùng mức tin cậy dùng chung một runner có socket rootful. Một pipeline bị chiếm quyền có thể vượt khỏi phạm vi workspace của chính nó. Vì thế, không nên coi Docker socket là một thiết bị build tiện lợi có thể mount cho mọi job.

Các lựa chọn giảm thiểu gồm:

- Dùng runner riêng, tạm thời và được hủy sau job cho workload không tin cậy.
- Tách runner theo nhóm dự án và mức độ tin cậy; tránh chia sẻ daemon đặc quyền giữa các tenant không liên quan.
- Dùng môi trường build biệt lập như VM riêng hoặc dịch vụ build được quản lý.
- Tránh mount socket host vào container của job; nếu cần daemon riêng, đánh giá mô hình daemonless hoặc daemon trong môi trường cô lập.
- Giới hạn credential registry, secret và quyền truy cập artifact theo từng pipeline.

## 4. Cách kiểm tra và chẩn đoán quyền truy cập

Khi gặp lỗi kết nối Docker, hãy xác định endpoint và quyền thực tế trước khi thay đổi permission.

### 4.1. Xác định endpoint đang dùng

~~~bash
docker context ls
docker context inspect
printf '%s\n' "$DOCKER_HOST"
~~~

Docker context cho biết endpoint được chọn cho các lệnh CLI. Biến môi trường **DOCKER_HOST** có thể ghi đè endpoint tùy cấu hình client. Nếu endpoint là SSH hoặc TCP, quyền truy cập không được quyết định chỉ bởi mode của file **/var/run/docker.sock**.

### 4.2. Kiểm tra socket và group

~~~bash
ls -l /var/run/docker.sock
stat -c '%A %U:%G %n' /var/run/docker.sock
getent group docker
id
~~~

So sánh owner, group và mode của socket với group credentials của shell. Nếu user vừa được thêm vào group, hãy tạo phiên đăng nhập mới rồi kiểm tra lại. Nếu socket thuộc group khác, đừng tự ý đổi owner hoặc mode trước khi hiểu cấu hình dịch vụ đã tạo socket.

### 4.3. Phân biệt lỗi permission với lỗi daemon

Một số tình huống thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| permission denied khi kết nối socket | User không thuộc group có quyền; ACL hoặc mode không phù hợp | Kiểm tra **id**, **getent group** và **stat** |
| Không tìm thấy socket | Daemon chưa chạy, socket path khác hoặc endpoint đang trỏ sai | Kiểm tra service, Docker context và **DOCKER_HOST** |
| Kết nối bị từ chối | Socket tồn tại nhưng daemon chưa lắng nghe hoặc dịch vụ lỗi | Kiểm tra trạng thái Docker Engine và log dịch vụ |
| Lệnh kết nối nhầm host | Context hoặc biến môi trường chọn endpoint từ xa | Xem **docker context ls**, **docker context inspect** và **DOCKER_HOST** |
| Vẫn bị từ chối sau khi thêm group | Shell hoặc service đang dùng group credentials cũ | Đăng xuất/đăng nhập lại, kiểm tra **id** trong đúng tiến trình |

Trên hệ thống dùng systemd, quản trị viên có thể kiểm tra trạng thái và log dịch vụ bằng:

~~~bash
sudo systemctl status docker
sudo journalctl -u docker --since "15 minutes ago"
~~~

Tên service và cách quản lý daemon có thể khác trên bản phân phối hoặc cách cài đặt khác nhau. Các lệnh trên áp dụng cho môi trường Linux dùng systemd và service tên **docker**.

## 5. Những cách cấp quyền nguy hiểm cần tránh

### 5.1. Không mở socket cho mọi user bằng chmod 666 hoặc 777

Một cách xử lý vội lỗi permission là mở quyền đọc/ghi socket cho tất cả user. Điều đó có thể khiến mọi tài khoản cục bộ kết nối đến Docker daemon rootful và có năng lực kiểm soát host. Quyền 777 còn cấp các bit thực thi không có ý nghĩa cần thiết cho socket trong tình huống này và che khuất vấn đề quản trị quyền.

Không dùng các lệnh như sau để khắc phục lỗi truy cập:

~~~bash
sudo chmod 666 /var/run/docker.sock
sudo chmod 777 /var/run/docker.sock
~~~

Hãy xác định đúng người dùng, group hoặc ACL cần thiết và đánh giá mức quyền mà việc cấp đó mang lại. Nếu cần user chạy Docker, hãy xử lý membership theo quy trình được phê duyệt hoặc chọn mô hình rootless.

### 5.2. Không đổi owner socket tùy tiện

Socket thường được tạo lại khi daemon hoặc socket unit khởi động. Việc dùng **chown** thủ công có thể chỉ có hiệu lực tạm thời, bị ghi đè khi dịch vụ khởi động lại và khiến trạng thái quyền không nhất quán. Nếu cần thay đổi group hoặc mode, hãy dùng cơ chế cấu hình chính thức của hệ thống và hiểu rõ cách service tạo socket.

### 5.3. ACL vẫn là cấp quyền điều khiển daemon

ACL có thể cấp quyền kết nối cho một user cụ thể mà không cần thêm user vào group chung. Đây là cách biểu đạt quyền chi tiết hơn ở lớp filesystem, nhưng không thu hẹp API mà user được phép gọi sau khi kết nối. Với daemon rootful, user có ACL ghi vào socket vẫn có thể có năng lực root-equivalent.

Vì vậy, ACL chỉ giải quyết phạm vi ai được mở socket. Nó không phải cơ chế phân quyền Docker API theo từng thao tác. Chỉ dùng ACL khi có nhu cầu rõ ràng, có quản lý thay đổi và kiểm tra quyền sau khi daemon tạo lại socket.

## 6. Các mô hình an toàn hơn

### 6.1. Dùng sudo khi quyền quản trị cần được kiểm soát

Trên một host quản trị đơn giản, yêu cầu chạy lệnh Docker qua **sudo** có thể làm rõ rằng thao tác đang sử dụng quyền quản trị. Cách này tận dụng log và chính sách sudo của hệ thống, nhưng không làm cho Docker API trở nên ít quyền hơn: người được phép chạy lệnh Docker với quyền root vẫn có thể điều khiển daemon ở mức rộng.

Nếu dùng sudo, cần giới hạn người được cấp, xem xét quy tắc sudo và lưu vết các thao tác quản trị. Không nên tạo quy tắc sudo quá rộng mà không hiểu rằng lệnh Docker có thể cho phép thực hiện nhiều hành động trên host.

### 6.2. Cân nhắc Docker rootless mode

Rootless mode chạy Docker daemon và container trong user namespace dưới một tài khoản không đặc quyền, thay vì chạy daemon bằng root của host. Socket của rootless daemon thường nằm trong runtime directory của user, ví dụ:

~~~text
unix:///run/user/1000/docker.sock
~~~

Đường dẫn cụ thể phụ thuộc UID, biến môi trường runtime và cấu hình user. Có thể kiểm tra endpoint của Docker context đang dùng để xác nhận.

Rootless mode giảm tác động của việc daemon hoặc container bị điều khiển: quyền cao nhất của daemon bị giới hạn theo user sở hữu nó, nên việc kiểm soát daemon không mặc nhiên tương đương quyền root của host. Tuy vậy, người có quyền truy cập socket rootless vẫn có thể điều khiển tài nguyên của user đó, đọc hoặc sửa dữ liệu user có quyền truy cập và gây ảnh hưởng đến các workload thuộc daemon. Vì vậy, socket rootless cũng cần được bảo vệ.

Rootless có các yêu cầu và giới hạn vận hành riêng, chẳng hạn cấu hình user namespace, subordinate UID/GID, mạng, cgroup và khả năng bind vào cổng đặc quyền. Cần xác nhận workload và hệ điều hành hỗ trợ trước khi chuyển đổi.

### 6.3. Quản lý Docker daemon từ xa qua SSH hoặc TLS

Không nên mở Docker API trên TCP không mã hóa và không xác thực ra mạng. Người có thể truy cập endpoint Docker API rootful từ xa thường có năng lực điều khiển host tương tự người có quyền ghi vào socket cục bộ.

Khi cần quản trị từ xa, ưu tiên:

- Kết nối SSH tới host bằng tài khoản được kiểm soát, xác thực khóa và chính sách truy cập phù hợp.
- Hoặc cấu hình TLS cho Docker daemon, xác minh chứng thư phía server và giới hạn client được phép kết nối.
- Giới hạn interface, firewall và mạng quản trị; không công khai API ra Internet.
- Ghi log, luân chuyển credential và thu hồi quyền khi không còn nhu cầu.

Docker context hỗ trợ endpoint từ xa qua SSH trong những môi trường phù hợp. Kết nối SSH không tự làm daemon trở thành ít quyền hơn; nó bảo vệ kênh quản trị và dựa vào quyền của tài khoản từ xa.

### 6.4. Proxy API và authorization plugin

Trong một số kiến trúc, proxy trước Docker socket hoặc authorization plugin có thể giới hạn các yêu cầu API được chấp nhận. Đây là biện pháp bổ sung dành cho tình huống cần cung cấp một tập thao tác hạn chế cho client.

Proxy phải áp dụng allowlist endpoint và phương thức thực sự cần thiết, xử lý đúng phiên bản API, bảo vệ socket upstream và tránh cho client đường vòng truy cập trực tiếp daemon. Authorization plugin cần được cấu hình và kiểm thử để bảo đảm chính sách áp dụng nhất quán cho các API liên quan. Không nên giả định một proxy chung hoặc plugin bất kỳ sẽ tự động biến Docker API thành hệ thống phân quyền chi tiết an toàn.

## 7. Bảo vệ Docker socket trong container và pipeline

Một container có thể nhìn thấy socket host nếu socket được bind mount vào container. Việc mount này thường được dùng trong một số công cụ quản lý hoặc pipeline, nhưng nó tạo ra một kênh điều khiển daemon host.

Trước khi cấp socket cho container, cần trả lời:

1. Container và mã chạy bên trong có cùng mức độ tin cậy với host hay không?
2. Container có thực sự cần toàn bộ Docker API hay chỉ cần một thao tác hẹp hơn?
3. Có thể dùng daemon riêng, rootless daemon, SSH tới một builder biệt lập hoặc dịch vụ build chuyên dụng không?
4. Nếu container bị xâm nhập, phạm vi ảnh hưởng đến host và workload khác là gì?
5. Socket có bị chia sẻ giữa các job hoặc tenant khác nhau không?

Với pipeline chạy mã không tin cậy, lựa chọn tốt thường là runner tạm thời trong VM riêng hoặc builder biệt lập, được hủy sau khi hoàn tất. Nếu tổ chức bắt buộc dùng socket chung, cần giới hạn repository và người có quyền chạy job, tách runner theo mức tin cậy, bảo vệ secret, theo dõi hoạt động và có quy trình thay mới host khi nghi ngờ bị xâm nhập.

## 8. Quy trình cấp và rà soát quyền đề xuất

Một quy trình quản trị quyền truy cập có thể thực hiện theo các bước:

1. **Xác định nhu cầu:** người dùng cần build, vận hành hay chỉ xem trạng thái? Tìm phương án ít quyền hơn trước khi cấp quyền điều khiển daemon.
2. **Xác định endpoint:** kiểm tra Docker context, socket path, daemon rootful hay rootless và owner/group hiện tại.
3. **Đánh giá tác động:** xác định workload, dữ liệu và host nào có thể bị ảnh hưởng nếu tài khoản hoặc pipeline bị xâm nhập.
4. **Phê duyệt:** ghi nhận chủ sở hữu, lý do, thời hạn và phạm vi truy cập.
5. **Cấp quyền có kiểm soát:** thêm vào group hoặc cấu hình cơ chế truy cập đã chọn; không mở socket cho mọi user.
6. **Xác minh:** kiểm tra group credentials, endpoint và thao tác tối thiểu cần thiết.
7. **Theo dõi:** rà soát thành viên group, ACL, tài khoản từ xa, runner và các container được mount socket.
8. **Thu hồi:** xóa quyền khi hết nhu cầu, kết thúc phiên cũ và xác nhận không còn đường truy cập khác.

Một số lệnh kiểm tra nhanh trên Linux:

~~~bash
# Xem owner, group và mode của socket
stat -c '%A %U:%G %n' /var/run/docker.sock

# Xem thành viên group docker
getent group docker

# Xem group của phiên shell hiện tại
id

# Xem endpoint Docker CLI đang chọn
docker context inspect

# Xác nhận daemon có phản hồi bằng một thao tác đọc
docker ps
~~~

Các lệnh chỉ quan sát trạng thái. Thao tác thêm hoặc xóa group cần quyền quản trị và quy trình phê duyệt phù hợp.

## 9. Tình huống thực tế

Một nhóm phát triển có máy Linux dùng chung cho nhiều kỹ sư. Một thành viên gặp lỗi permission denied khi chạy **docker ps**. Quản trị viên kiểm tra thấy socket thuộc group **docker**, mode cho phép group đọc/ghi, nhưng tài khoản chưa thuộc group. Trước khi thêm user, quản trị viên xác nhận thành viên cần quyền điều khiển daemon và hiểu đây là quyền gần tương đương root trên host. Sau khi được phê duyệt, quản trị viên thêm user vào group, yêu cầu đăng nhập lại và xác minh bằng **id** cùng **docker ps**.

Ở tình huống thứ hai, một runner CI dùng chung socket của Docker Engine rootful cho nhiều repository. Một repository nhận pull request từ nguồn chưa tin cậy. Nếu job chạy mã tùy ý với socket đó, mã có thể gửi yêu cầu tới daemon và ảnh hưởng đến host hoặc workload khác. Nhóm vận hành chuyển job không tin cậy sang runner tạm thời trong VM riêng, giới hạn credential và hủy runner sau job. Việc này thu hẹp phạm vi ảnh hưởng nếu pipeline bị xâm nhập.

Hai tình huống cho thấy cùng một cơ chế cấp quyền có thể phù hợp với host cá nhân được quản trị chặt nhưng không phù hợp với runner đa tenant. Quyết định phải dựa trên mức độ tin cậy của user, mã thực thi và phạm vi tài nguyên mà daemon có thể điều khiển.

## 10. Những hiểu lầm thường gặp

**“Nhóm docker chỉ giúp bỏ sudo.”** Trên daemon rootful, thành viên group thường có thể điều khiển daemon với quyền cao và có năng lực root-equivalent trên host.

**“Container đã cô lập nên mount Docker socket không nguy hiểm.”** Socket cung cấp đường điều khiển Docker daemon của host. Tiến trình trong container có thể sử dụng quyền của endpoint đó, vượt ra ngoài phạm vi filesystem và namespace thông thường của chính container.

**“Chỉ cần chmod 666 để mọi người chạy được Docker.”** Cách này mở quyền ghi socket cho mọi user cục bộ và có thể trao quyền điều khiển host rộng rãi. Cần quản lý người dùng được cấp quyền và endpoint cụ thể.

**“Xóa user khỏi group là quyền biến mất ngay ở mọi tiến trình.”** Tiến trình đang chạy có thể giữ group credentials cũ. Cần kết thúc phiên liên quan và xác minh lại.

**“Rootless Docker không cần bảo vệ socket.”** Rootless giảm phạm vi đặc quyền so với daemon rootful, nhưng socket vẫn cho phép điều khiển daemon và tài nguyên của user sở hữu nó.

**“Dùng SSH hoặc TLS làm Docker API ít quyền hơn.”** SSH và TLS bảo vệ kênh kết nối và danh tính client. Quyền thao tác vẫn phụ thuộc tài khoản từ xa và cấu hình Docker daemon.

## 11. Nguyên tắc vận hành

Hãy coi quyền truy cập Docker socket là quyền quản trị container engine. Trước khi cấp quyền, xác định daemon đang chạy rootful hay rootless, endpoint nào được sử dụng, ai có thể chạy mã trên host và tài nguyên nào daemon kiểm soát. Không mở socket cho tất cả user, không mount socket vào workload không tin cậy và không chia sẻ daemon rootful giữa các tenant có mức độ tin cậy khác nhau.

Khi cần quyền rộng, hãy ghi nhận phê duyệt và thường xuyên rà soát thành viên group, ACL, endpoint từ xa cùng runner CI. Khi có thể, ưu tiên rootless mode, builder biệt lập hoặc runner tạm thời để giới hạn tác động. Việc quản lý socket đúng cách giúp duy trì ranh giới giữa user, workload và host trong toàn bộ vòng đời xây dựng, triển khai và vận hành container.
