# Rủi ro mount Docker socket hoặc đường dẫn nhạy cảm của host

Bind mount cho phép container truy cập một file hoặc thư mục nằm trên host. Cơ chế này hữu ích khi ứng dụng cần đọc cấu hình, ghi dữ liệu hoặc dùng một socket Unix để giao tiếp với dịch vụ bên ngoài. Tuy nhiên, mount các đường dẫn quản trị như Docker socket, container runtime socket, thư mục gốc của host, thư mục chứa credential hoặc các filesystem hệ thống có thể làm mất phần lớn ranh giới cô lập mà container cung cấp.

Đặc biệt, quyền truy cập vào Docker socket của một daemon rootful thường tương đương quyền quản trị rất cao trên host. Client có thể gọi Docker API để tạo, điều khiển container và yêu cầu daemon mount đường dẫn host. Việc mount socket với tùy chọn chỉ đọc không biến API thành giao diện chỉ đọc: tiến trình vẫn có thể kết nối socket và gửi các request được daemon cho phép. Tương tự, mount một thư mục host ở chế độ read-only vẫn có thể làm lộ dữ liệu nhạy cảm mà ứng dụng trong container không cần biết.

Trong chương **Bảo mật runtime và giảm quyền của container**, người học tìm hiểu cách giới hạn quyền, kiểm soát mount và giảm bề mặt tấn công của workload. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Bind mount mở rộng quyền truy cập của container

Container có filesystem riêng được tạo từ image và các lớp ghi. Khi bind mount một đường dẫn host vào container, runtime làm cho đối tượng trên host xuất hiện tại một vị trí trong filesystem của container.

Ví dụ một cấu hình chỉ đọc:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-api:1.0
~~~

Ứng dụng nhìn thấy nội dung của /srv/orders/config tại /etc/orders. Mount chỉ đọc ngăn thao tác ghi qua mount đó từ container thông thường, nhưng tiến trình vẫn đọc được mọi file mà quyền Unix và chính sách bảo mật cho phép. Nếu thư mục nguồn chứa token, private key hoặc file cấu hình có mật khẩu, dữ liệu đó vẫn có thể bị đọc và gửi ra ngoài qua một kênh mạng khác.

Bind mount còn có thể mở đường ghi vào host nếu được khai báo writable. Khi container có quyền ghi vào thư mục host, ứng dụng có thể sửa, tạo hoặc xóa file trong phạm vi quyền của mount và quyền filesystem. Nếu mount một thư mục rộng như /etc, /root hoặc toàn bộ /, hậu quả có thể ảnh hưởng cấu hình, credential và hoạt động của host.

### 1.1. Phạm vi quyền được cấp bởi mount

Đánh giá mount cần trả lời bốn câu hỏi:

- **Nguồn:** đường dẫn nào trên host được đưa vào container?
- **Đích:** tiến trình nào trong container có thể truy cập đường dẫn đó?
- **Chế độ:** mount cho phép đọc, ghi hay thực hiện thao tác đặc biệt?
- **Nội dung:** bên trong nguồn có file, socket, thiết bị, submount hoặc credential nào?

Tên đích trong container không làm giảm độ nhạy của nguồn. Mount /root/.ssh vào /tmp/keys vẫn đang cấp quyền đọc các khóa SSH của host nếu quyền truy cập cho phép.

### 1.2. Read-only không đồng nghĩa dữ liệu bí mật

Read-only bảo vệ tính toàn vẹn của nguồn khỏi thao tác ghi qua mount đó; nó không cung cấp tính bí mật. Một tiến trình bị xâm nhập vẫn có thể đọc dữ liệu và gửi nội dung ra mạng nếu được cấp quyền đọc và có kết nối phù hợp.

Ngược lại, mount writable có thể cho phép tiến trình bị xâm nhập sửa cấu hình hoặc thay executable trên host. Vì vậy, phải giới hạn cả phạm vi nguồn lẫn chế độ truy cập; chỉ thêm readonly không đủ nếu nguồn vốn chứa dữ liệu không nên lộ cho workload.

## 2. Docker socket là gì?

Docker Engine thường cung cấp Docker API qua một Unix domain socket. Trên nhiều cài đặt Linux rootful, đường dẫn phổ biến là /var/run/docker.sock, thường liên kết đến /run/docker.sock. Client như Docker CLI kết nối socket để gửi request quản lý image, container, network, volume và các tài nguyên khác.

Socket không phải một file dữ liệu thông thường. Nó là điểm giao tiếp với một dịch vụ quản trị đang chạy. Tiến trình có quyền kết nối socket có thể gọi các endpoint mà daemon cho phép, trong phạm vi quyền của daemon và cấu hình authorization.

Kiểm tra socket trên host:

~~~bash
stat -c '%A %U:%G %n' /var/run/docker.sock
~~~

Trên cài đặt rootful phổ biến, socket thường thuộc root và nhóm docker, với quyền nhóm cho phép kết nối. Cấu hình thực tế phụ thuộc bản phân phối và cách cài Docker.

### 2.1. Vì sao quyền truy cập socket có thể tương đương root?

Docker daemon rootful thường có quyền quản trị host để tạo namespace, mount filesystem, cấu hình network và quản lý container. Người dùng có quyền gửi request quản trị tới daemon có thể yêu cầu daemon thực hiện thao tác dưới quyền của nó.

Một client được cấp quyền Docker API có thể:

- Liệt kê, tạo, dừng và xóa container.
- Tạo hoặc thay đổi network và volume.
- Yêu cầu container mới dùng quyền cao hoặc cấu hình đặc biệt.
- Yêu cầu daemon bind mount đường dẫn host vào một container.
- Truy cập dữ liệu hoặc tài nguyên host mà daemon có thể quản lý.

Do đó, mount Docker socket vào một ứng dụng không tin cậy có thể biến ứng dụng đó thành một bên điều khiển Docker daemon. Nếu daemon chạy rootful, rủi ro có thể mở rộng tới toàn host.

### 2.2. Nhóm docker thường có quyền rất cao

Trên cấu hình Docker rootful phổ biến, thành viên nhóm docker có thể kết nối tới socket của daemon. Vì daemon có quyền root, quyền thành viên nhóm này thường được xem là tương đương quyền quản trị root trên host về mặt an ninh.

Không thêm người dùng hoặc service account vào nhóm docker chỉ để tránh dùng sudo. Hãy cấp quyền Docker daemon như cấp quyền quản trị host: có phê duyệt, mục đích rõ ràng, kiểm soát danh tính và audit.

### 2.3. Docker socket trong container

Một số công cụ giám sát, dashboard, automation hoặc CI runner mount socket host để điều khiển Docker:

~~~yaml
services:
  automation:
    image: example/automation:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Container automation có thể dùng Docker API của daemon trên host. Đây là một quyền quản trị mạnh, không chỉ là quyền đọc trạng thái. Nếu ứng dụng, plugin hoặc người dùng của ứng dụng bị xâm nhập, kẻ tấn công có thể tận dụng quyền API được cấp.

Chỉ dùng mẫu này khi chức năng thực sự cần điều khiển daemon và workload được tin cậy ở mức tương đương người quản trị Docker host. Không mount socket vào web application thông thường, ứng dụng nhận mã người dùng hoặc container chạy tác vụ không tin cậy.

## 3. Mount socket ở chế độ readonly vẫn không biến API thành read-only

Một nhầm lẫn phổ biến là dùng hậu tố :ro hoặc thuộc tính read_only cho Docker socket rồi cho rằng container chỉ có thể đọc thông tin. Read-only mount áp dụng cho thao tác filesystem trên mount point. Nó không phải bộ lọc HTTP/API và không phân tích phương thức hoặc endpoint Docker API.

Ví dụ:

~~~yaml
services:
  monitor:
    image: example/docker-monitor:1.0
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /var/run/docker.sock
        read_only: true
~~~

Thuộc tính read_only có thể ngăn container thay thế hoặc xóa đường dẫn socket qua mount. Tuy nhiên, tiến trình vẫn có thể mở kết nối Unix socket và gửi request đến daemon nếu quyền truy cập socket cho phép. Nó có thể thực hiện các thao tác API mà daemon cho phép, kể cả thao tác thay đổi tài nguyên.

Muốn giới hạn API, cần một lớp kiểm soát API riêng như authorization plugin hoặc proxy có whitelist endpoint và phương thức được phép. Một proxy chỉ lọc đường dẫn cũng cần được đánh giá kỹ: endpoint tưởng như chỉ đọc có thể trả dữ liệu nhạy cảm; endpoint quản trị được cho phép có thể mở đường tới thao tác mạnh hơn.

### 3.1. Phân biệt quyền filesystem với quyền giao thức

| Cấu hình | Kiểm soát điều gì? | Không bảo đảm điều gì? |
|---|---|---|
| Bind mount readonly | Ghi/xóa/thay đổi mount point qua filesystem mount | Không giới hạn API request trên Unix socket |
| Socket permission | Ai được kết nối socket theo quyền hệ thống | Không giới hạn endpoint sau khi kết nối |
| API authorization | Endpoint hoặc thao tác mà client được phép gọi | Không thay thế bảo vệ host path và daemon |
| Proxy API có whitelist | Chuyển tiếp tập request đã chọn | Không tự động an toàn nếu whitelist quá rộng hoặc proxy bị chiếm quyền |

### 3.2. Khi cần quan sát Docker, hãy cấp giao diện hẹp

Nếu service chỉ cần hiển thị số lượng container hoặc metrics, cân nhắc:

- Dùng exporter chuyên biệt chỉ thu thập các chỉ số cần thiết.
- Đặt một API proxy với danh sách endpoint tối thiểu và kiểm thử từng request.
- Thu thập metrics từ agent chạy trên host rồi gửi tới hệ thống giám sát.
- Dùng log, event stream hoặc telemetry đã được lọc thay vì cấp quyền điều khiển daemon.
- Tách thành phần quản trị khỏi ứng dụng phục vụ người dùng.

Một proxy socket không tự động biến Docker API thành an toàn. Cần xem xét ai có thể gọi proxy, endpoint nào được mở, thông tin nào được trả về và liệu request được phép có thể dẫn đến quyền cao hơn hay không.

## 4. Các đường dẫn host nhạy cảm thường gặp

Không chỉ Docker socket mới nguy hiểm. Các đường dẫn sau thường chứa dữ liệu hoặc giao diện quản trị có độ nhạy cao:

| Đường dẫn trên host | Rủi ro khi mount vào container |
|---|---|
| / | Có thể lộ hoặc cho phép sửa gần như toàn bộ filesystem host tùy chế độ mount |
| /etc | Cấu hình hệ thống, thông tin mạng, tài khoản dịch vụ và một số credential |
| /root | SSH keys, shell history, cấu hình quản trị và file riêng của root |
| /home | Dữ liệu người dùng, SSH keys, token và file cá nhân |
| /var/run hoặc /run | Unix socket, PID file và giao diện quản trị của dịch vụ |
| /var/lib/docker | Metadata, layer, volume và dữ liệu nội bộ Docker Engine |
| /run/containerd/containerd.sock | API quản trị containerd trên các host dùng containerd |
| /run/crio/crio.sock | API quản trị CRI-O trên các host dùng CRI-O |
| /proc | Thông tin tiến trình và kernel; nội dung phụ thuộc namespace/mount |
| /sys | Thông tin và một số giao diện điều khiển thiết bị/kernel/cgroup |
| /dev | Device node có thể cho phép tương tác phần cứng hoặc kernel interface |
| /var/lib/kubelet | Dữ liệu và cấu hình liên quan workload Kubernetes trên node |
| Thư mục credential cloud/CI | Token, key hoặc thông tin xác thực có thể cấp quyền ra hệ thống bên ngoài |

Danh sách này không bao quát mọi môi trường. Một thư mục ứng dụng cũng có thể nhạy cảm nếu chứa file cấu hình production, signing key, backup database hoặc token.

### 4.1. Mount toàn bộ root filesystem

Mount root filesystem của host vào container tạo phạm vi truy cập rất rộng. Nếu writable, tiến trình có thể sửa file host trong phạm vi quyền mount và quyền kernel cho phép. Nếu readonly, tiến trình vẫn có thể đọc cấu hình, dữ liệu người dùng, khóa và credential có thể truy cập được.

Không dùng bind mount root host chỉ để container đọc một vài thông tin. Hãy xác định đúng file hoặc thư mục tối thiểu cần thiết, tạo một giao diện dữ liệu hẹp và mount riêng.

### 4.2. Mount /proc và /sys

/proc và /sys là các filesystem đặc biệt cung cấp thông tin tiến trình, kernel, thiết bị và cgroup. Container thường có các mount proc/sys được cấu hình phù hợp với namespace của nó. Mount trực tiếp cây host vào container có thể làm lộ thông tin tiến trình hoặc giao diện kernel vượt phạm vi cần thiết.

Một số file trong /sys có thể cho phép thay đổi trạng thái hệ thống nếu có quyền phù hợp. Việc ghi vào chúng có thể ảnh hưởng host hoặc thiết bị. Không mount toàn bộ /proc hoặc /sys từ host vào container chỉ để đọc một chỉ số; ưu tiên API hoặc metric exporter.

### 4.3. Mount /dev và thiết bị

Device node cho phép tiến trình tương tác với thiết bị hoặc driver. Cấp một device có thể cần thiết cho GPU, accelerator hoặc phần cứng cụ thể, nhưng nên dùng cơ chế device request và quyền tối thiểu được runtime hỗ trợ. Không mount toàn bộ /dev hoặc chạy privileged chỉ để làm cho một thiết bị xuất hiện.

Kiểm soát thiết bị cần phối hợp device cgroup, quyền Unix, capability và driver. Một thiết bị được cấp cho container vẫn có thể có bề mặt tấn công ở kernel hoặc firmware.

## 5. Socket runtime khác cũng là giao diện quản trị

Host có thể chạy containerd, CRI-O hoặc runtime khác. Socket của chúng cung cấp API quản lý container, task, image hoặc sandbox. Mount các socket này vào workload có thể trao quyền điều khiển runtime ở mức cao.

Ví dụ các socket thường gặp:

- /run/containerd/containerd.sock
- /var/run/containerd/containerd.sock
- /var/run/crio/crio.sock
- Socket của Kubernetes CRI hoặc runtime tùy cấu hình node

Tên và vị trí socket phụ thuộc bản phân phối và cấu hình runtime. Hãy kiểm kê tất cả Unix socket được mount, không chỉ tìm đúng chuỗi docker.sock.

### 5.1. Vì sao không nên cấp runtime socket cho workload ứng dụng?

Một workload ứng dụng thường chỉ cần phục vụ request hoặc xử lý dữ liệu. Nó không cần tạo task container, tải image, thay đổi runtime hay truy cập metadata của workload khác. Cấp runtime socket làm tăng quyền của ứng dụng vượt xa chức năng nghiệp vụ.

Nếu cần một controller điều khiển runtime, tách nó thành thành phần quản trị riêng, xác thực client, giới hạn API và lưu audit log. Không dùng chung socket quản trị với container tiếp nhận input không tin cậy.

## 6. Rủi ro theo chế độ mount

### 6.1. Writable bind mount

Writable bind mount cho phép container ghi vào nguồn host nếu quyền filesystem và chính sách bảo mật cho phép. Hậu quả có thể gồm:

- Thay đổi cấu hình host hoặc service khác.
- Ghi đè executable, script hoặc file được host thực thi sau đó.
- Xóa dữ liệu hoặc làm hỏng file.
- Thêm nội dung vào thư mục được hệ thống khác tin cậy.
- Ghi credential mới hoặc sửa file cấu hình để duy trì truy cập.

Hạn chế writable mount vào đúng thư mục dữ liệu mà ứng dụng cần ghi. Không mount /etc, /usr, /bin, /root hoặc root host writable cho ứng dụng thông thường.

### 6.2. Read-only bind mount

Read-only mount ngăn ghi qua mount trong điều kiện container không có quyền đặc biệt để thay đổi mount. Nhưng dữ liệu vẫn có thể bị đọc; tiến trình có thể sao chép nội dung ra mạng hoặc log. Một thư mục nguồn có submount cũng cần kiểm tra recursive mount behavior và trạng thái của từng submount.

Trên Linux, tùy chọn bind-recursive=readonly của Docker yêu cầu kernel hỗ trợ recursive read-only mount, thường cần kernel 5.12 trở lên. Hành vi và khả năng hỗ trợ phải được kiểm tra trên runtime thực tế. Không giả định mount cha readonly luôn làm mọi submount chỉ đọc trên mọi kernel.

### 6.3. Mount file đơn lẻ

Mount riêng file cấu hình có thể hẹp hơn mount cả thư mục. Tuy nhiên, nếu file chứa password hoặc token, ứng dụng vẫn được quyền đọc nội dung. Mount file readonly không ngăn tiến trình gửi secret ra ngoài. Cần cấp secret theo service, giới hạn quyền đọc và xoay vòng credential.

### 6.4. Mount propagation

Bind mount có thể dùng các chế độ propagation như private, rprivate, shared, rshared, slave hoặc rslave. Propagation quyết định sự kiện mount/unmount có lan giữa các mount namespace hay không. Dùng chế độ chia sẻ rộng có thể làm thay đổi mount nhìn thấy giữa host và container.

Phần lớn ứng dụng không cần mount propagation đặc biệt. Giữ mặc định phù hợp của runtime; chỉ dùng shared/slave khi có yêu cầu rõ ràng như một hệ thống quản lý mount hoặc storage plugin, và đánh giá chiều lan truyền cùng quyền mount.

## 7. Mối liên hệ với privileged, capabilities và namespace

Bind mount nhạy cảm thường trở nên nguy hiểm hơn khi kết hợp với quyền runtime rộng:

- --privileged cấp nhiều quyền và thiết bị hơn đáng kể so với container thông thường.
- CAP_SYS_ADMIN bao gồm nhiều thao tác quản trị kernel và mount, có bề mặt quyền rất rộng.
- --pid=host chia sẻ PID namespace với host, làm thay đổi phạm vi quan sát tiến trình.
- --network=host chia sẻ network namespace trên Linux host mode.
- User namespace remapping hoặc rootless có thể giảm tác động của một số quyền root trong container, nhưng không làm an toàn một Docker socket rootful được cấp cho container.
- Mount Docker socket cho phép gọi API daemon; capability trong container không phải lớp lọc API của daemon.

Không dùng --privileged để xử lý lỗi permission denied trước khi hiểu chính xác quyền nào đang thiếu. Ưu tiên chạy bằng user không đặc quyền, loại bỏ capability không cần thiết và cấp một device hoặc mount cụ thể nếu runtime hỗ trợ.

### 7.1. Root trong container không phải lúc nào cũng là root host

Với user namespace remapping hoặc rootless container, UID 0 bên trong container có thể được ánh xạ sang UID không đặc quyền trên host. Điều này giảm một số tác động của việc chiếm quyền root trong container.

Tuy nhiên, nếu container được cấp socket của daemon rootful, client vẫn có thể gửi yêu cầu tới daemon đang có quyền host. User namespace của tiến trình client không biến Docker API thành một API giới hạn. Rootless Docker giảm phạm vi quyền của daemon xuống user chạy daemon, nhưng kẻ kiểm soát daemon vẫn có thể truy cập dữ liệu và tiến trình thuộc phạm vi user đó.

### 7.2. Quyền Docker daemon và multi-tenancy

Trên một host dùng chung, người có quyền điều khiển Docker daemon có thể ảnh hưởng container của nhóm khác. Không coi project name, container user hoặc network riêng là ranh giới giữa các tenant nếu họ vẫn chia sẻ cùng một daemon quản trị.

Với workload không tin cậy hoặc tenant có mức tin cậy khác nhau, cân nhắc daemon riêng, VM riêng, runner ephemeral hoặc nền tảng sandbox chuyên biệt.

## 8. Nguyên tắc thiết kế mount an toàn

Một mount an toàn bắt đầu từ nhu cầu của ứng dụng:

1. Xác định file hoặc thư mục ứng dụng thực sự cần.
2. Dùng nguồn chuyên biệt, không mount cả thư mục cha nếu không cần.
3. Chọn readonly nếu ứng dụng chỉ đọc.
4. Cấp writable chỉ cho thư mục dữ liệu mà ứng dụng phải ghi.
5. Không mount socket quản trị vào workload không cần điều khiển runtime.
6. Kiểm tra nội dung nguồn có secret, symlink hoặc submount không.
7. Chạy ứng dụng bằng UID/GID không đặc quyền và quyền đọc tối thiểu.
8. Bỏ capability không cần, bật no-new-privileges và dùng seccomp/AppArmor/SELinux phù hợp.
9. Đặt root filesystem readonly nếu ứng dụng cho phép, rồi cấp tmpfs/volume hẹp cho vị trí cần ghi.
10. Kiểm tra mount thực tế sau khi container được tạo.

### 8.1. Ví dụ mount cấu hình hẹp

~~~bash
docker run -d \
  --name orders-api \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,src=/srv/orders/prod-config,dst=/etc/orders,readonly \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  example/orders-api:1.0
~~~

Ví dụ này không cấp Docker socket hoặc root host path. Ứng dụng chỉ đọc thư mục cấu hình được chọn, root filesystem readonly và /tmp là vùng tạm riêng. Cần bảo đảm UID 10001 có quyền đọc file; nếu ứng dụng cần ghi dữ liệu bền vững, cấp named volume hoặc bind mount riêng đúng thư mục dữ liệu.

### 8.2. Mount thư mục dữ liệu cần ghi

~~~bash
docker run -d \
  --name report-worker \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,src=/srv/reports/output,dst=/var/lib/reports \
  example/report-worker:1.0
~~~

Trong ví dụ, chỉ thư mục output được cấp quyền ghi. Người vận hành cần tạo thư mục nguồn, gán quyền sở hữu hoặc ACL phù hợp và kiểm tra ứng dụng không ghi ra đường dẫn host khác.

## 9. Quản lý Docker socket an toàn

Ưu tiên không cấp socket host cho container. Nếu có yêu cầu quản trị thực sự, hãy tách chức năng đó thành một thành phần tin cậy và giới hạn quyền.

### 9.1. Không mount socket nếu chỉ cần metrics

Nếu mục tiêu là giám sát:

- Dùng exporter chỉ công bố metrics cần thiết.
- Thu thập metrics từ host agent hoặc hệ thống monitoring.
- Không để web UI công khai giữ socket quản trị.
- Giới hạn quyền truy cập endpoint metrics và loại bỏ dữ liệu nhạy cảm.

### 9.2. Dùng proxy API có whitelist khi không thể tránh socket

Một proxy có thể chỉ cho phép một số endpoint cần thiết, chẳng hạn một tập request liệt kê trạng thái. Nhưng cần kiểm tra:

- Endpoint và HTTP method được cho phép.
- Request body có thể tạo tài nguyên hoặc thay đổi trạng thái không.
- Response có lộ environment, command, mount path hoặc metadata nhạy cảm không.
- Client có thể gửi path hoặc tham số làm proxy vượt whitelist không.
- Proxy có quyền truy cập socket gốc rộng đến mức nào.
- Ai có thể gọi proxy và cách xác thực/audit.

Không dùng một proxy với quyền truy cập API rộng rồi chỉ dựa vào nhãn read-only trong tên service. Kiểm thử whitelist bằng các request bị cấm và xác minh daemon không nhận chúng.

### 9.3. Rootless Docker

Rootless Docker chạy daemon và container trong phạm vi user không đặc quyền, giảm mức ảnh hưởng nếu daemon hoặc container bị xâm nhập so với daemon rootful. Socket rootless thường nằm dưới runtime directory của user, chẳng hạn /run/user/UID/docker.sock.

Rootless không loại bỏ mọi rủi ro:

- Daemon vẫn có quyền trong phạm vi user sở hữu nó.
- Dữ liệu trong home directory và credential của user vẫn có thể bị lộ.
- Quyền truy cập socket rootless vẫn cho phép điều khiển daemon đó.
- Một số tính năng network, storage hoặc device có thể khác rootful mode.

Dùng user riêng cho daemon rootless, hạn chế dữ liệu trong home và không cấp socket cho workload không tin cậy.

### 9.4. Remote Docker API

Không expose Docker API qua TCP không mã hóa hoặc không xác thực. Cổng TCP 2375 thường được dùng cho API không TLS; nếu mở ra mạng, client có thể có quyền quản trị daemon mà không có lớp bảo vệ phù hợp.

Nếu cần điều khiển daemon từ xa, ưu tiên Docker context qua SSH hoặc API TLS với certificate client được quản lý an toàn. Hạn chế network reachability, xác thực danh tính, ghi audit log và không chia sẻ private key giữa các workload.

## 10. Bảo vệ đường dẫn host nhạy cảm

### 10.1. Không mount thư mục rộng để lấy một file

Nếu ứng dụng chỉ cần một chứng chỉ CA, mount đúng file chứng chỉ hoặc một thư mục chỉ chứa CA công khai đã chọn. Không mount toàn bộ /etc/ssl hoặc /etc nếu ứng dụng không cần mọi nội dung trong đó.

Nếu cần timezone, chỉ cấp file hoặc cơ chế phù hợp của image. Nếu cần cấu hình DNS, dùng cơ chế resolver của runtime thay vì mount toàn bộ /etc.

### 10.2. Credential và private key

Không mount toàn bộ /root/.ssh, home directory của operator hoặc thư mục credential cloud vào container. Cấp đúng secret cho đúng service bằng secret manager, Compose secrets hoặc một file mount hẹp với quyền đọc giới hạn.

Private key cần quyền sở hữu, mode và vòng đời riêng. Không cho phép container ghi đè key trên host; không dùng chung một key quản trị cho nhiều workload. Ghi nhận nơi secret được mount và thu hồi credential khi workload không còn cần.

### 10.3. Runtime data và Docker storage

Không mount /var/lib/docker hoặc thư mục data của containerd vào ứng dụng. Đây là vùng nội bộ của runtime; thay đổi trực tiếp có thể làm hỏng metadata, layer, snapshot hoặc volume. Nếu cần backup hoặc quan sát, dùng công cụ và API được runtime hỗ trợ.

### 10.4. Symlink, submount và đường dẫn được tính động

Một đường dẫn nguồn có thể chứa symlink hoặc mount point lồng. Nếu pipeline tạo đường dẫn mount từ input bên ngoài, cần chuẩn hóa và xác minh nó nằm trong thư mục cho phép trước khi gọi Docker. Không nối chuỗi path từ dữ liệu không tin cậy rồi mount thẳng vào host.

Kiểm tra:

~~~bash
realpath /srv/orders/config
findmnt -R /srv/orders/config
~~~

Xác minh đường dẫn canonical, chủ sở hữu, quyền và các submount. Nếu cần bảo đảm cây mount chỉ đọc, kiểm tra hỗ trợ recursive readonly trên kernel/runtime tương ứng.

## 11. Kiểm kê mount và socket trong container

Kiểm tra cấu hình thực tế bằng Docker inspect:

~~~bash
docker inspect -f '{{range .Mounts}}{{println .Type .Source "->" .Destination "RW=" .RW}}{{end}}' orders-api
~~~

Lệnh hiển thị loại mount, nguồn host, đích trong container và cờ RW. Cần đọc từng dòng để xác định socket hoặc host path nhạy cảm.

Xem các bind khai báo:

~~~bash
docker inspect -f '{{json .HostConfig.Binds}}' orders-api
~~~

Xem capabilities và privileged:

~~~bash
docker inspect -f 'privileged={{.HostConfig.Privileged}} capAdd={{json .HostConfig.CapAdd}} capDrop={{json .HostConfig.CapDrop}}' orders-api
~~~

Xem security options:

~~~bash
docker inspect -f '{{json .HostConfig.SecurityOpt}}' orders-api
~~~

Trong container Linux, có thể xem mount table:

~~~bash
cat /proc/self/mountinfo
~~~

Không phải image nào cũng có findmnt hoặc các tiện ích shell. Có thể lấy metadata từ host bằng Docker CLI mà không cần cài công cụ vào image.

### 11.1. Tìm mount rủi ro trong Compose

Khi review file Compose hoặc cấu hình triển khai, tìm các pattern cần giải thích:

~~~text
/var/run/docker.sock
/run/containerd/containerd.sock
/run/crio/crio.sock
/:/host
/etc:/host-etc
/root
/home
/var/lib/docker
/proc
/sys
/dev
privileged: true
network_mode: host
pid: host
~~~

Đây là danh sách tín hiệu để review, không phải kết luận tự động rằng mọi cấu hình đều sai. Ví dụ một agent hạ tầng có thể cần một device cụ thể hoặc host PID namespace; khi đó phải ghi rõ mục đích, quyền tối thiểu và cách cô lập bổ sung.

### 11.2. Xác định ai có quyền socket

Trên host Linux:

~~~bash
stat -c '%A %U:%G %n' /var/run/docker.sock
getent group docker
~~~

Kiểm tra thành viên nhóm docker và các service account có thể truy cập socket. Nếu socket được bind vào container, kiểm tra UID/GID bên trong container và quyền truy cập thực tế. Không thay mode socket thành 0666 để khắc phục permission denied.

## 12. Docker Compose: cấu hình cần review

Một service thông thường không nên mount Docker socket:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
~~~

Ví dụ cấp cấu hình hẹp, root filesystem readonly và giảm quyền. Cần xác nhận ứng dụng có thể chạy với UID 10001, cấu hình có quyền đọc và các thư mục ghi cần thiết đã được cấp riêng.

Một cấu hình cần review kỹ:

~~~yaml
services:
  controller:
    image: example/controller:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /:/host
    privileged: true
~~~

Cấu hình này cấp đồng thời Docker API, root filesystem host và quyền privileged. Tác động vượt xa nhu cầu của một ứng dụng thông thường và có thể cho phép thành phần controller điều khiển daemon cùng truy cập dữ liệu host rộng. Không triển khai cấu hình như vậy nếu chưa có threat model, biện pháp cô lập riêng và phê duyệt quản trị rõ ràng.

## 13. Quy trình review một mount

Khi gặp một bind mount hoặc socket mount, thực hiện lần lượt:

1. Xác định service và chức năng cần mount.
2. Xác minh đường dẫn nguồn canonical trên host.
3. Liệt kê nội dung nhạy cảm trong nguồn và các symlink/submount.
4. Xác định service có cần đọc, ghi hay chỉ giao tiếp qua socket.
5. Nếu là socket, xác định API mà client có thể gọi và quyền của daemon đích.
6. Thu hẹp nguồn và đích; bỏ các mount không cần thiết.
7. Chuyển sang readonly nếu chỉ cần đọc, nhưng vẫn đánh giá rủi ro lộ dữ liệu.
8. Dùng secret manager hoặc secret mount thay cho mount home/credential directory.
9. Kiểm tra user, group, capabilities, privileged, namespaces và security profile.
10. Kiểm tra mount propagation và recursive submount nếu có.
11. Xác minh bằng docker inspect sau khi triển khai.
12. Ghi nhận chủ sở hữu, mục đích, thời hạn và cách thu hồi quyền mount.

## 14. Kịch bản rủi ro và cách giảm thiểu

| Kịch bản | Tác động | Biện pháp giảm thiểu |
|---|---|---|
| Web app mount Docker socket | Lỗ hổng web có thể trở thành quyền điều khiển daemon | Bỏ socket; dùng API/metrics hẹp |
| CI runner dùng chung socket rootful | Pipeline không tin cậy có thể tác động host hoặc job khác | Runner ephemeral, daemon riêng hoặc builder cô lập |
| Mount /root/.ssh readonly | Secret SSH có thể bị đọc và gửi ra ngoài | Không mount; cấp key riêng qua secret mechanism |
| Mount /etc writable | Có thể thay đổi cấu hình host | Không mount; cấp đúng file cần đọc ở readonly |
| Mount /var/lib/docker | Lộ và có thể làm hỏng dữ liệu nội bộ runtime | Dùng API và công cụ backup chính thức |
| Mount /proc hoặc /sys của host | Lộ thông tin tiến trình/kernel hoặc giao diện điều khiển | Dùng namespace mặc định và exporter |
| Mount /dev rộng | Mở quyền truy cập thiết bị và driver | Chỉ cấp device cụ thể, quyền tối thiểu |
| Dùng socket proxy quá rộng | Proxy trở thành đường điều khiển daemon | Whitelist hẹp, xác thực, audit và test endpoint |
| Dùng rootless nhưng mount home rộng | Dữ liệu user sở hữu daemon vẫn có thể bị lộ | User riêng, home tối thiểu và mount hẹp |

## 15. Lỗi cấu hình và dấu hiệu cần điều tra

| Dấu hiệu | Câu hỏi cần đặt ra |
|---|---|
| Container có /var/run/docker.sock | Ứng dụng có thực sự cần điều khiển Docker không? Ai có thể gửi request tới nó? |
| Socket được mount :ro | Có nhầm read-only filesystem với read-only API không? |
| Container chạy privileged | Chức năng nào cần quyền này? Có thể thay bằng device/capability cụ thể không? |
| Mount /:/host | Tại sao cần toàn bộ root filesystem? Có thể cấp một file hoặc thư mục hẹp hơn không? |
| Mount /root hoặc /home | Có credential hoặc dữ liệu cá nhân nào bị lộ không? |
| Mount containerd/CRI socket | Workload có quyền tạo hoặc quản lý workload khác không? |
| Mount writable tới /etc hoặc /usr | Container có thể thay đổi cấu hình hoặc executable host nào? |
| Socket TCP Docker mở trên host | Có TLS, xác thực, firewall và giới hạn mạng không? |
| Thành viên nhóm docker không rõ mục đích | Vì sao tài khoản đó cần quyền tương đương quản trị daemon? |

## 16. Checklist bảo mật trước khi phát hành

- Không mount Docker socket vào workload ứng dụng thông thường.
- Mọi socket runtime được mount đều có chủ sở hữu, mục đích và quyền API được ghi nhận.
- Không xem :ro trên Docker socket là bộ lọc API chỉ đọc.
- Không expose Docker API qua TCP không xác thực hoặc không mã hóa.
- Không mount root filesystem, home, credential hoặc thư mục hệ thống rộng nếu không có yêu cầu được phê duyệt.
- Mỗi bind mount chỉ cấp đúng file/thư mục cần thiết.
- Mount chỉ đọc khi workload không cần ghi; đánh giá riêng nguy cơ đọc/lộ dữ liệu.
- Writable mount giới hạn vào đúng thư mục dữ liệu.
- Đã kiểm tra symlink, submount và mount propagation.
- Container chạy bằng user không đặc quyền khi có thể.
- Capability được drop tối đa; privileged chỉ dùng khi có lý do đặc biệt.
- Bật no-new-privileges và security profile phù hợp.
- Rootless daemon hoặc daemon riêng được cân nhắc cho workload cần quyền runtime.
- Docker group và quyền socket được quản lý như quyền quản trị host.
- docker inspect xác nhận mount thực tế khớp cấu hình đã review.
- Có audit log, quy trình thu hồi quyền và kiểm tra định kỳ.

## 17. Nguyên tắc kết luận

Mount Docker socket có thể trao cho container quyền điều khiển Docker daemon; với daemon rootful, quyền này thường tương đương quyền quản trị rất cao trên host. Tùy chọn readonly trên mount point không biến Docker API thành API chỉ đọc. Muốn giới hạn thao tác phải dùng authorization hoặc proxy API được thiết kế và kiểm thử chặt chẽ, đồng thời ưu tiên không cấp socket nếu ứng dụng chỉ cần metrics hoặc trạng thái.

Mount đường dẫn host nhạy cảm cũng làm giảm cô lập. Read-only vẫn có thể làm lộ credential và dữ liệu; writable có thể cho phép thay đổi cấu hình hoặc file host. Hãy cấp đúng file/thư mục tối thiểu, quản lý secret riêng, kiểm tra socket, symlink và submount, chạy container với user và capability tối thiểu, rồi xác minh cấu hình runtime bằng Docker inspect.

Project, network riêng hoặc tên container không thay thế ranh giới quyền của Docker daemon. Với workload không tin cậy, hãy dùng daemon/runner cô lập hoặc VM riêng và tránh chia sẻ giao diện quản trị host.
