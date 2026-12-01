# Bài đánh giá giải thích ranh giới cô lập và rủi ro của cấu hình container đã cho

## 1. Mục tiêu đánh giá

Container giúp đóng gói và chạy ứng dụng trong một môi trường có filesystem, process, network và giới hạn tài nguyên riêng. Tuy nhiên, mức cô lập phụ thuộc trực tiếp vào cấu hình runtime. Một container chạy với namespace riêng, capability bị giới hạn và filesystem được quản lý có ranh giới khác hẳn một container được cấp quyền privileged, dùng host namespace, mount thư mục gốc của host và truy cập Docker socket.

Bài đánh giá yêu cầu người học đọc một cấu hình Docker Compose, xác định cơ chế cô lập nào vẫn còn, cơ chế nào đã bị chia sẻ hoặc nới lỏng, sau đó giải thích đường tác động đến host và đề xuất biện pháp giảm thiểu. Trọng tâm là hiểu ranh giới thực tế của container, không chỉ nhận diện tên tùy chọn.

Bài học thuộc chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Đánh giá cấu hình cần kết nối các khái niệm này để nhận diện quyền mà tiến trình container thực sự có trên host.

Sau bài học, người học có thể:

- Phân biệt container với máy ảo và xác định kernel mà container sử dụng.
- Giải thích vai trò của PID, network, mount, IPC, UTS, user và cgroup namespaces.
- Phân biệt namespaces với cgroups: cô lập góc nhìn và giới hạn tài nguyên.
- Đọc các tùy chọn privileged, cap_add, user, pid, network_mode, security_opt và volumes.
- Đánh giá rủi ro khi chia sẻ host PID/network namespace.
- Nhận diện tác động của bind mount host root và Docker socket.
- Giải thích rủi ro của secret trong environment và filesystem ghi được.
- Đề xuất cấu hình giảm quyền, giới hạn tài nguyên và bảo vệ dữ liệu.
- Dùng Docker CLI để kiểm chứng cấu hình thực tế thay vì chỉ dựa vào file Compose.
- Trình bày kết luận theo bằng chứng, mức độ rủi ro và biện pháp xử lý.

## 2. Ranh giới cô lập của container

### 2.1. Container chia sẻ kernel host

Container không khởi động một kernel riêng. Trên Linux, các tiến trình container sử dụng kernel Linux của host và được cô lập bằng những cơ chế của kernel như namespaces, cgroups, capabilities, seccomp, LSM và filesystem mount.

Máy ảo truyền thống có guest kernel riêng chạy trên phần cứng ảo do hypervisor cung cấp. Container dùng chung kernel với host, vì vậy một lỗ hổng kernel hoặc một cấu hình cấp quyền quá rộng có thể làm ranh giới giữa container và host yếu đi.

~~~mermaid
flowchart TB
    subgraph VM["Mô hình máy ảo"]
        V1["Ứng dụng guest"] --> V2["Guest user space"]
        V2 --> V3["Guest kernel"]
        V3 --> V4["Hypervisor"]
        V4 --> V5["Phần cứng"]
    end
    subgraph CT["Mô hình container Linux"]
        C1["Ứng dụng A"] --> C3["Kernel Linux dùng chung"]
        C2["Ứng dụng B"] --> C3
        C3 --> C4["Host hardware"]
        C5["Namespaces, cgroups, capabilities, LSM"] -. "Áp dụng chính sách" .-> C3
    end
~~~

Container vẫn có ranh giới hữu ích khi được cấu hình đúng. Nhưng không nên xem container như một VM có kernel riêng hoặc giả định mọi tiến trình trong container đều bị giới hạn tuyệt đối khỏi host.

### 2.2. Namespace cô lập góc nhìn

Namespaces tạo các góc nhìn riêng cho một nhóm tài nguyên của tiến trình. Một số namespace quan trọng:

| Namespace | Góc nhìn được cô lập | Ví dụ |
|---|---|---|
| PID | Cây process và PID | Process trong container có PID 1 riêng |
| Network | Interface, route, port, network stack | Container có network namespace riêng |
| Mount | Cây mount và filesystem mount | Container nhìn thấy root filesystem riêng |
| IPC | System V IPC và POSIX message queues | Tách vùng giao tiếp IPC |
| UTS | Hostname và domain name | Container có hostname riêng |
| User | UID/GID và ánh xạ user | Root trong container có thể được map sang UID khác trên host |
| Cgroup | Góc nhìn về hierarchy cgroup | Tiến trình thấy cgroup namespace riêng khi được bật |

Namespace chỉ thay đổi phạm vi tài nguyên mà tiến trình nhìn thấy hoặc quản lý. Nó không tự đặt hạn mức CPU, RAM hay số process; nhiệm vụ đó thuộc cgroups và chính sách liên quan.

### 2.3. Cgroups quản lý tài nguyên

Control groups (cgroups) cho phép kernel tổ chức, đo lường và áp dụng giới hạn tài nguyên cho nhóm tiến trình. Tùy phiên bản kernel, cgroup version và runtime, có thể kiểm soát:

- CPU quota hoặc mức phân bổ CPU.
- Bộ nhớ và hành vi khi vượt giới hạn.
- Số lượng process/thread qua pids controller.
- I/O của thiết bị block khi controller và driver hỗ trợ.
- Một số chỉ số sử dụng và thống kê.

Nếu không cấu hình giới hạn, container có thể tiêu thụ phần lớn tài nguyên host trong phạm vi những gì host cho phép. Namespace riêng không ngăn một process tạo nhiều thread, cấp phát RAM lớn hoặc sử dụng CPU liên tục.

### 2.4. Capabilities chia nhỏ quyền của root

Linux capabilities tách một số quyền quản trị truyền thống của root thành các quyền riêng, ví dụ:

- **CAP_NET_ADMIN:** quản lý cấu hình mạng.
- **CAP_SYS_ADMIN:** nhóm quyền rất rộng liên quan đến nhiều thao tác quản trị kernel.
- **CAP_SYS_PTRACE:** hỗ trợ ptrace và quan sát/điều khiển process theo các kiểm soát khác.
- **CAP_CHOWN:** thay đổi owner của file.
- **CAP_SETUID** và **CAP_SETGID:** thay đổi UID/GID của tiến trình.

Docker thường bỏ nhiều capability khỏi container mặc định và giữ một tập giới hạn. **cap_add** bổ sung quyền; **cap_drop** loại bỏ quyền. Không nên cấp **SYS_ADMIN** hoặc **NET_ADMIN** chỉ để xử lý một lỗi chưa được chẩn đoán.

### 2.5. Các lớp bảo vệ bổ sung

| Cơ chế | Vai trò |
|---|---|
| Seccomp | Lọc system call mà process được phép gọi |
| AppArmor/SELinux | Áp dụng chính sách kiểm soát truy cập bắt buộc |
| no-new-privileges | Ngăn tiến trình tăng đặc quyền qua cơ chế như setuid/file capabilities khi exec |
| Read-only root filesystem | Hạn chế ghi vào root filesystem của container |
| User namespace/remapping | Ánh xạ UID/GID container sang ID khác trên host |
| Device restrictions | Giới hạn thiết bị mà container có thể truy cập |
| Resource limits | Hạn chế tác động về CPU, memory, PID và I/O |

Các cơ chế này bổ sung cho nhau. Không một tùy chọn đơn lẻ nào thay thế toàn bộ mô hình phòng thủ nhiều lớp.

## 3. Cấu hình cần đánh giá

Giả sử nhóm vận hành nhận được file Compose sau trong một môi trường Linux chạy Docker Engine rootful:

~~~yaml
services:
  api:
    image: example.internal/orders-api:latest
    container_name: orders-api
    user: "0:0"
    privileged: true
    pid: host
    network_mode: host
    cap_add:
      - SYS_ADMIN
      - NET_ADMIN
      - SYS_PTRACE
    security_opt:
      - seccomp:unconfined
      - apparmor:unconfined
    environment:
      APP_ENV: production
      DB_HOST: 10.20.0.15
      DB_PASSWORD: example-lab-password
    volumes:
      - /:/host:rw
      - /var/run/docker.sock:/var/run/docker.sock
      - ./orders-data:/var/lib/orders
    restart: unless-stopped
~~~

Đây là cấu hình minh họa có chủ đích chứa nhiều rủi ro để phục vụ đánh giá. Không triển khai cấu hình này trên máy thật hoặc môi trường có dữ liệu quan trọng.

### 3.1. Bối cảnh giả định

- Docker Engine chạy trên Linux host với daemon rootful.
- Ứng dụng API chỉ cần nhận request và truy cập database qua mạng.
- Dữ liệu nghiệp vụ cần ghi vào một thư mục dữ liệu riêng.
- Ứng dụng không cần quản trị network host, đọc process host, truy cập thiết bị hay điều khiển Docker daemon.
- Database password trong ví dụ là giá trị giả định dùng để nhận diện cách secret được truyền.

Nếu yêu cầu nghiệp vụ khác, người đánh giá phải nêu rõ yêu cầu nào thực sự cần quyền đặc biệt và tại sao. Không suy luận rằng mọi quyền đang có đều cần thiết chỉ vì cấu hình hiện tại đã khai báo chúng.

## 4. Phân tích từng thiết lập rủi ro

### 4.1. privileged: true

**privileged: true** yêu cầu Docker tạo container với mức quyền rất rộng. Trên Docker Engine Linux, chế độ này cấp tập capabilities rộng hơn đáng kể, cho phép truy cập nhiều thiết bị host và nới lỏng một số lớp bảo vệ mặc định như seccomp, AppArmor hoặc device restrictions tùy môi trường.

Tác động:

- Tiến trình có nhiều quyền kernel hơn nhu cầu thông thường của ứng dụng.
- Một lỗi trong ứng dụng có thể trở thành điểm tựa để thực hiện thao tác quản trị host.
- Các giới hạn thiết bị và chính sách mặc định bị suy giảm.
- Khó chứng minh ứng dụng chỉ có quyền tối thiểu cần thiết.

privileged không có nghĩa container tự trở thành một máy ảo hoặc chắc chắn đã thoát container. Tuy nhiên, nó làm giảm mạnh các rào cản bảo vệ và tăng hậu quả nếu ứng dụng hoặc dependency bị khai thác.

Hướng xử lý: bỏ privileged; chỉ cấp capability cụ thể hoặc device cụ thể nếu có yêu cầu đã được xác minh. Với API thông thường, thường không cần privileged.

### 4.2. user: "0:0"

Thiết lập này chạy tiến trình chính dưới UID 0 và GID 0 bên trong container. Trên daemon rootful không bật user namespace remapping, UID 0 trong container thường được ánh xạ trực tiếp tới root trên host ở lớp user ID.

Không nên kết luận rằng root trong container mặc định có toàn bộ quyền root host: namespaces, capabilities, seccomp, LSM và mount vẫn có thể giới hạn thao tác. Tuy vậy, khi kết hợp với privileged, Docker socket hoặc bind mount host root ghi được, chạy UID 0 làm tác động của lỗi nghiêm trọng hơn.

Hướng xử lý:

- Chạy bằng UID/GID không đặc quyền, ví dụ **10001:10001**.
- Chỉ cấp quyền đọc/ghi trên thư mục dữ liệu cần thiết.
- Cân nhắc user namespace remapping hoặc rootless mode khi phù hợp.
- Kiểm tra image có hỗ trợ chạy non-root và thư mục runtime có quyền phù hợp.

### 4.3. pid: host

Container chia sẻ PID namespace với host. Tiến trình có thể nhìn thấy cây process host theo góc nhìn PID và có thể tương tác với process khác trong phạm vi quyền Linux cho phép.

Rủi ro:

- Lộ tên process, command line hoặc metadata tiến trình host.
- Tăng khả năng quan sát và nhắm mục tiêu process nhạy cảm.
- Kết hợp với CAP_SYS_PTRACE có thể mở rộng khả năng debug hoặc can thiệp process, tùy các kiểm soát ptrace, UID và LSM.
- Làm suy yếu kỳ vọng rằng process trong container chỉ nhìn thấy process thuộc container.

pid: host không tự động cho phép mọi thao tác với mọi process. Quyền thực tế vẫn phụ thuộc UID, capabilities, ptrace policy và các lớp bảo vệ khác. Tuy nhiên, API thông thường không cần chia sẻ PID namespace với host.

Hướng xử lý: bỏ pid: host, giữ PID namespace riêng. Nếu cần giám sát host, dùng agent chuyên dụng với quyền tối thiểu và giao diện thu thập metrics được thiết kế riêng.

### 4.4. network_mode: host

Container dùng network namespace của host thay vì network namespace riêng. Trên Linux, process container có thể sử dụng interface, địa chỉ IP, route và port của host theo quyền được cấp.

Rủi ro:

- Ứng dụng có thể bind port trực tiếp trên host.
- Không còn lớp cô lập network namespace riêng cho container.
- Dịch vụ nội bộ chỉ lắng nghe trên loopback host có thể trở thành mục tiêu truy cập từ container.
- Xung đột port giữa ứng dụng host và container.
- Kết hợp CAP_NET_ADMIN có thể cho phép thay đổi cấu hình mạng nếu các kiểm soát còn lại cho phép.

Với host network mode, Docker không thực hiện port mapping theo cách bridge network. Không nên thêm ports để kỳ vọng giới hạn địa chỉ publish khi đã chọn host mode.

Hướng xử lý: dùng bridge network mặc định hoặc network riêng do Compose quản lý. Publish đúng port cần thiết, giới hạn host binding vào interface phù hợp và không cấp NET_ADMIN nếu ứng dụng không quản trị mạng.

### 4.5. cap_add: SYS_ADMIN, NET_ADMIN, SYS_PTRACE

Các capability này mở rộng quyền của tiến trình:

| Capability | Quyền liên quan | Rủi ro trong cấu hình |
|---|---|---|
| SYS_ADMIN | Nhiều thao tác quản trị kernel, mount và namespace tùy ngữ cảnh | Tăng đáng kể bề mặt tấn công |
| NET_ADMIN | Thay đổi interface, route, firewall và cấu hình network trong phạm vi namespace được phép | Có thể tác động network host khi kết hợp host network và quyền tương ứng |
| SYS_PTRACE | Thực hiện ptrace theo các kiểm soát khác | Tăng khả năng quan sát hoặc can thiệp process |

SYS_ADMIN thường được xem là capability rất rộng và cần tránh cấp cho ứng dụng thông thường. Nếu một chức năng thật sự cần capability, phải xác định system call và thao tác cụ thể, thử nghiệm trong môi trường cô lập và chỉ cấp quyền nhỏ nhất.

Hướng xử lý: bắt đầu từ **cap_drop: [ALL]**, sau đó chỉ bổ sung capability có bằng chứng về nhu cầu. Một API web thông thường thường không cần ba capability trong ví dụ.

### 4.6. seccomp:unconfined và apparmor:unconfined

**seccomp:unconfined** yêu cầu không áp dụng profile seccomp mặc định cho container. Process có thể gọi nhiều system call hơn so với khi dùng profile lọc mặc định.

**apparmor:unconfined** tắt profile AppArmor cho container trên host có AppArmor hỗ trợ. Khi không có profile LSM phù hợp, một lớp bảo vệ bổ sung bị loại bỏ.

Rủi ro tăng lên khi ứng dụng hoặc thư viện bị khai thác, vì tiến trình có ít hạn chế hơn khi gọi kernel hoặc truy cập tài nguyên.

Hướng xử lý:

- Bỏ các giá trị unconfined.
- Giữ profile seccomp mặc định của Docker trừ khi có lý do cụ thể.
- Dùng profile AppArmor/SELinux phù hợp với workload.
- Kiểm tra log từ kernel/LSM khi ứng dụng cần quyền bị từ chối.
- Tránh tắt toàn bộ lớp bảo vệ chỉ để làm cho một lệnh chạy được.

### 4.7. Bind mount /:/host:rw

Mount thư mục gốc / của host vào /host trong container ở chế độ read-write. Điều này đưa gần như toàn bộ cây filesystem host vào phạm vi nhìn thấy của container.

Rủi ro:

- Ứng dụng có thể đọc file cấu hình, metadata và dữ liệu host mà quyền filesystem cho phép.
- Khi chạy rootful, privileged và UID 0, tiến trình có thể sửa hoặc xóa nhiều file quan trọng.
- Có thể truy cập dữ liệu của workload khác, file cấu hình hệ thống hoặc credential lưu trên host.
- Một thao tác ghi nhầm có thể làm hỏng host.

Mount namespace riêng không cứu được tình huống này: container vẫn có mount namespace riêng, nhưng bind mount đã đưa một cây filesystem host vào namespace đó.

Hướng xử lý: bỏ mount /. Chỉ mount thư mục dữ liệu chuyên biệt, ví dụ named volume tại /var/lib/orders. Nếu cần file cấu hình, mount đúng file ở chế độ read-only. Không mount toàn bộ host root cho API.

### 4.8. Mount /var/run/docker.sock

Docker socket cung cấp quyền gọi Docker Engine API. Người có quyền truy cập socket có thể yêu cầu daemon tạo, chạy, xóa container và thao tác với image, network, volume theo quyền daemon.

Trên daemon rootful, quyền điều khiển Docker socket thường tương đương mức kiểm soát rất cao đối với host. Một tiến trình có thể yêu cầu daemon tạo container mới với bind mount host root hoặc cấu hình đặc quyền. Vì vậy, Docker socket thường là một đường dẫn leo thang quyền quan trọng.

Rủi ro:

- Ứng dụng bị khai thác có thể điều khiển Docker daemon.
- Có thể tạo container mới với quyền cao hơn.
- Có thể đọc hoặc sửa volume, image và network của daemon.
- Có thể tác động các workload khác trên cùng host.

Hướng xử lý:

- Không mount Docker socket vào ứng dụng nghiệp vụ.
- Nếu cần điều khiển Docker, tách thành dịch vụ quản lý có xác thực, phân quyền và API hẹp.
- Dùng socket proxy chỉ khi hiểu rõ API được cho phép; proxy không tự biến daemon thành an toàn.
- Cân nhắc rootless daemon và phân quyền theo phạm vi workload.

### 4.9. Bind mount ./orders-data:/var/lib/orders

Đây là bind mount tương đối từ thư mục orders-data trên host vào /var/lib/orders trong container. Mount cho phép ghi vì không có tùy chọn read-only.

Bind mount có thể là lựa chọn đúng khi cần dữ liệu nằm ở thư mục host cụ thể, nhưng cần xác minh:

- Đường dẫn source được Compose phân giải thành đâu.
- Owner, group và permission của thư mục.
- Thư mục có chứa dữ liệu nhạy cảm hoặc file ngoài phạm vi ứng dụng không.
- Backup, retention và dung lượng filesystem.
- Ứng dụng có thực sự cần ghi vào source hay chỉ cần đọc.

Nếu dữ liệu là trạng thái ứng dụng cần tồn tại qua recreate, named volume có thể dễ quản lý hơn. Nếu dùng bind mount, nên dùng đường dẫn rõ ràng và giới hạn quyền truy cập ở host.

### 4.10. Secret trong environment

DB_PASSWORD được khai báo trực tiếp trong environment. Giá trị có thể xuất hiện trong cấu hình triển khai, metadata inspect hoặc môi trường của tiến trình tùy cách chạy và quyền truy cập.

Rủi ro:

- Lộ secret qua file Compose, repository hoặc CI log.
- Người có quyền inspect container có thể đọc cấu hình environment.
- Secret có thể bị in ra log do ứng dụng hoặc script ghi toàn bộ environment.
- Secret khó luân chuyển nếu bị hard-code trong nhiều nơi.

Hướng xử lý:

- Dùng secret manager hoặc cơ chế secrets phù hợp với nền tảng.
- Trong Compose, dùng secrets file được bảo vệ hoặc nguồn secret được quản lý bên ngoài.
- Cho ứng dụng đọc secret từ file mount tại runtime khi image hỗ trợ.
- Giới hạn quyền đọc file và không ghi secret vào log.
- Luân chuyển secret nếu đã bị commit hoặc lộ.

Docker Compose secrets dạng file có thể được mount thành file trong container; cơ chế bảo vệ và khả năng tích hợp phụ thuộc cách triển khai. Không nên coi file secret trong repository là an toàn chỉ vì service khai báo secrets.

## 5. Rủi ro tài nguyên: thiếu giới hạn cgroups

Cấu hình ví dụ không khai báo giới hạn CPU, memory hoặc PID. Cgroups vẫn có thể được runtime sử dụng để tổ chức tiến trình, nhưng nếu không đặt quota/limit phù hợp, workload có thể tiêu thụ nhiều tài nguyên host.

### 5.1. CPU

Process có thể sử dụng CPU liên tục, làm tăng latency của workload khác. Cấu hình giới hạn CPU cần phù hợp với số core và đặc điểm tải. Trong Compose, cpus có thể đặt giới hạn tương đối rõ ràng cho service.

### 5.2. Memory

Nếu không giới hạn memory, tiến trình có thể tăng cấp phát cho đến khi host thiếu RAM. Khi có memory limit, container có thể bị OOM kill khi vượt ngưỡng. Cần chọn mức phù hợp với working set, cache và đỉnh tải; limit quá thấp cũng gây restart hoặc lỗi xử lý request.

### 5.3. PID

Không giới hạn số process có thể khiến ứng dụng hoặc dependency tạo quá nhiều process/thread. Điều này làm cạn PID trên host hoặc ảnh hưởng workload khác. pids_limit giới hạn số process/task trong cgroup theo khả năng của runtime/kernel.

### 5.4. I/O và dung lượng đĩa

Giới hạn I/O phụ thuộc kernel, cgroup version, storage driver và thiết bị. Cần kiểm tra khả năng hỗ trợ thực tế. Cgroup không tự áp hạn mức dung lượng cho named volume hay bind mount; dung lượng filesystem cần được giám sát và quản lý bằng cơ chế storage riêng.

### 5.5. Rủi ro trong cấu hình đã cho

| Tài nguyên | Cấu hình | Hậu quả có thể |
|---|---|---|
| CPU | Không có quota rõ ràng | Một workload chiếm nhiều CPU |
| Memory | Không có memory limit rõ ràng | Host thiếu RAM, OOM ảnh hưởng tiến trình khác |
| PID | Không có pids limit | Cạn PID hoặc tạo quá nhiều process |
| I/O | Không có policy được nêu | I/O contention với workload khác |
| Disk | Bind mount ghi được, không có quota trong cấu hình | Dữ liệu/log tăng đến khi filesystem đầy |

## 6. Tổng hợp ranh giới nào còn và ranh giới nào đã bị nới lỏng

| Cơ chế | Trạng thái trong cấu hình | Nhận định |
|---|---|---|
| PID namespace | Chia sẻ host qua pid: host | Mất góc nhìn process riêng |
| Network namespace | Chia sẻ host qua network_mode: host | Mất network stack riêng |
| Mount namespace | Vẫn có namespace riêng, nhưng bind mount / đưa host root vào | Ranh giới filesystem bị suy giảm nghiêm trọng |
| User namespace | Không khai báo remapping; daemon rootful giả định | UID 0 có thể tương ứng root host |
| IPC namespace | Không khai báo ipc: host | Thường vẫn riêng theo mặc định |
| UTS namespace | Không khai báo uts: host | Thường vẫn riêng theo mặc định |
| Cgroup namespace | Phụ thuộc cấu hình/runtime | Không thể kết luận chỉ từ Compose snippet |
| Cgroup limits | Không khai báo CPU/memory/PID limit | Thiếu hạn mức tài nguyên rõ ràng |
| Capabilities | privileged và cap_add rộng | Quyền tiến trình được mở rộng mạnh |
| Seccomp | unconfined | Mất lọc system call mặc định |
| AppArmor | unconfined | Mất profile AppArmor cho container nếu host hỗ trợ |
| Docker daemon API | Docker socket được mount | Container có đường điều khiển daemon |
| Host filesystem | / được mount read-write | Tiến trình có thể truy cập cây filesystem host |
| Secret | Password trong environment | Tăng nguy cơ lộ qua config/inspect/log |

Không được kết luận IPC, UTS hoặc cgroup namespace đã chia sẻ host nếu cấu hình không thể hiện điều đó. Người đánh giá phải phân biệt rõ dữ kiện được cung cấp với giả định cần kiểm tra.

## 7. Phân tích đường tác động và kịch bản sự cố

### 7.1. Ứng dụng API bị khai thác

Giả sử một endpoint có lỗ hổng thực thi lệnh. Kẻ tấn công có thể chạy lệnh dưới quyền tiến trình trong container. Khi cấu hình có privileged, Docker socket, host root bind mount và UID 0, tiến trình có nhiều đường tiếp cận tài nguyên host hơn.

~~~mermaid
flowchart TD
    A["Lỗ hổng trong API"] --> B["Thực thi lệnh trong container"]
    B --> C["Đọc Docker socket hoặc host mount"]
    C --> D["Yêu cầu Docker daemon tạo workload khác / sửa host file"]
    D --> E["Ảnh hưởng workload và host"]
~~~

Đây là mô hình rủi ro, không phải khẳng định mọi khai thác đều thành công. Khả năng thực tế phụ thuộc daemon rootful/rootless, quyền socket, user namespace, LSM, filesystem và các kiểm soát host.

### 7.2. Secret bị lộ

Nếu process có thể đọc environment, log debug hoặc endpoint diagnostics, password database có thể bị lộ. Nếu cùng container còn có Docker socket và host mount, phạm vi tác động có thể rộng hơn một credential database đơn lẻ.

Biện pháp:

- Không hard-code secret.
- Hạn chế quyền inspect và truy cập container.
- Dùng secret file/manager.
- Không ghi environment hoặc secret vào log.
- Luân chuyển credential nếu nghi ngờ lộ.

### 7.3. Process host bị quan sát hoặc tác động

pid: host làm process host xuất hiện trong góc nhìn container. CAP_SYS_PTRACE làm tăng quyền debug/ptrace, nhưng vẫn còn các kiểm soát khác. Kết hợp với quyền cao và LSM bị tắt, khả năng tác động process nhạy cảm tăng lên.

Biện pháp: dùng PID namespace riêng, không cấp SYS_PTRACE, dùng công cụ quan sát host qua metrics/log/API được kiểm soát.

### 7.4. Network host bị lộ

Host network làm ứng dụng chia sẻ network namespace. Một service chỉ bind trên loopback host có thể trở thành đích truy cập từ process container. Ứng dụng cũng có thể bind port host và gây xung đột.

Biện pháp: bridge network, publish đúng port, firewall, network segmentation và chỉ cấp quyền quản trị mạng khi thực sự cần.

### 7.5. Host hoặc workload khác bị ảnh hưởng do cạn tài nguyên

Một request bất thường hoặc vòng lặp lỗi có thể tạo process, cấp phát RAM hoặc dùng CPU liên tục. Thiếu giới hạn cgroups làm tăng nguy cơ ảnh hưởng toàn host.

Biện pháp: CPU/memory/PID limits, request timeout, queue bound, concurrency limit, monitoring và autoscaling theo nền tảng.

## 8. Cấu hình giảm thiểu cho ứng dụng API

Ví dụ dưới đây thể hiện cấu hình chặt chẽ hơn cho một API thông thường. Cần điều chỉnh UID, đường dẫn dữ liệu, secret source và giới hạn tài nguyên theo ứng dụng thật.

~~~yaml
services:
  api:
    image: example.internal/orders-api:1.0
    user: "10001:10001"
    init: true
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      APP_ENV: production
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - orders-data:/var/lib/orders
    mem_limit: 512m
    cpus: 1.0
    pids_limit: 128
    restart: unless-stopped

volumes:
  orders-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Các điểm chính:

- Không dùng privileged.
- Không chia sẻ PID hoặc network namespace của host.
- Không cấp thêm capabilities nếu chưa có nhu cầu.
- Giữ seccomp và LSM profile mặc định của host/runtime.
- Chạy non-root.
- Root filesystem read-only; /tmp là tmpfs riêng.
- Chỉ mount named volume cho dữ liệu ứng dụng.
- Không mount Docker socket hoặc host root.
- Publish port trên loopback trong ví dụ; thay bằng interface phù hợp nếu cần nhận traffic từ bên ngoài.
- Giới hạn memory, CPU và PID.
- Đưa password qua secret file và yêu cầu ứng dụng đọc DB_PASSWORD_FILE.

read_only: true không làm mọi mount trở thành read-only. Named volume orders-data vẫn ghi được; tmpfs /tmp cũng cho phép ghi theo cấu hình. Nếu ứng dụng cần ghi thêm thư mục cache hoặc runtime, khai báo tmpfs hoặc volume riêng cho đúng đường dẫn.

Docker Compose secrets dạng file thường được mount thành file read-only trong container theo cơ chế của Compose. Bảo vệ file nguồn trên host và không commit secret thật vào repository.

## 9. Kiểm chứng cấu hình thực tế

File Compose chỉ là đầu vào. Runtime có thể áp dụng default, override hoặc cấu hình khác. Sau khi triển khai lab an toàn, kiểm tra container thực tế.

### 9.1. Xem cấu hình đã được Compose phân giải

~~~bash
docker compose config
~~~

Kiểm tra các trường privileged, pid, network_mode, cap_add, security_opt, user, volumes, secrets và giới hạn tài nguyên. Không đưa secret thật vào output được chia sẻ hoặc log CI.

### 9.2. Xem cấu hình container

~~~bash
docker inspect orders-api
~~~

Có thể trích xuất một số trường:

~~~bash
docker inspect orders-api --format '{{.HostConfig.Privileged}}'
docker inspect orders-api --format '{{.HostConfig.PidMode}}'
docker inspect orders-api --format '{{.HostConfig.NetworkMode}}'
docker inspect orders-api --format '{{json .HostConfig.CapAdd}}'
docker inspect orders-api --format '{{json .HostConfig.CapDrop}}'
docker inspect orders-api --format '{{json .HostConfig.SecurityOpt}}'
docker inspect orders-api --format '{{json .Mounts}}'
docker inspect orders-api --format '{{.HostConfig.Memory}}'
docker inspect orders-api --format '{{.HostConfig.NanoCpus}}'
docker inspect orders-api --format '{{.HostConfig.PidsLimit}}'
~~~

Tên trường hoặc cách thể hiện có thể khác theo phiên bản Docker. Kiểm tra cấu hình thực tế trên daemon đang chạy.

### 9.3. Kiểm tra process và namespace

Trên Linux host, có thể kiểm tra PID host của container và namespace link:

~~~bash
docker inspect --format '{{.State.Pid}}' orders-api
lsns
~~~

Lấy PID host từ inspect, sau đó so sánh /proc/<pid>/ns/* của process container với process host phù hợp. Nếu cùng namespace inode, chúng đang tham chiếu cùng namespace. Cần quyền host phù hợp để đọc thông tin này.

### 9.4. Kiểm tra cgroups

Trên Linux, kiểm tra cgroup của process:

~~~bash
cat /proc/<pid>/cgroup
~~~

Cgroup v2 thường hiển thị hierarchy thống nhất. Đọc các file controller phù hợp trong cgroup filesystem để xem memory.max, cpu.max, pids.max hoặc các giá trị runtime đã áp dụng. Đường dẫn cụ thể phụ thuộc systemd, cgroup driver và cấu hình host.

### 9.5. Quan sát sử dụng tài nguyên

~~~bash
docker stats orders-api
~~~

docker stats cho biết mức sử dụng hiện tại, không thay thế cấu hình hạn mức. Đối chiếu số liệu quan sát với memory limit, CPU quota và pids limit đã cấu hình.

## 10. Bài đánh giá

Đọc lại cấu hình ở mục 3 và trả lời các câu hỏi sau. Mỗi câu cần nêu bằng chứng từ một trường cấu hình, cơ chế Linux liên quan, hậu quả có thể và biện pháp giảm thiểu.

### Câu 1 — Ranh giới kernel

Container trong cấu hình có kernel riêng không? Nếu không, điều đó tạo ra hệ quả gì khi ứng dụng bị khai thác?

### Câu 2 — PID và network

pid: host và network_mode: host thay đổi những góc nhìn nào? Nêu ít nhất hai rủi ro vận hành hoặc bảo mật cho mỗi tùy chọn.

### Câu 3 — Quyền tiến trình

Phân tích tổ hợp user: "0:0", privileged: true và ba capability được thêm. Vì sao không thể đánh giá từng tùy chọn hoàn toàn độc lập?

### Câu 4 — Mount host

Bind mount /:/host:rw làm thay đổi ranh giới filesystem ra sao? Nêu hai loại dữ liệu hoặc tài nguyên host có thể bị ảnh hưởng.

### Câu 5 — Docker socket

Vì sao mount /var/run/docker.sock vào API có thể tạo đường điều khiển host? Trình bày một kịch bản tác động có thể xảy ra khi API bị khai thác.

### Câu 6 — Secret

Secret trong environment có thể lộ qua những bề mặt nào? Đề xuất cách truyền và luân chuyển credential.

### Câu 7 — Cgroups

Cấu hình thiếu những giới hạn tài nguyên nào? Nêu tác động của CPU, memory và PID exhaustion đến workload khác.

### Câu 8 — Phần bảo vệ còn lại

Những namespace nào vẫn có thể riêng theo cấu hình đã cho? Vì sao phải nói rõ điều chưa thể kết luận thay vì gán mọi namespace thành host-shared?

### Câu 9 — Ưu tiên xử lý

Chọn năm thay đổi cần thực hiện đầu tiên trước khi triển khai ứng dụng API này. Giải thích thứ tự dựa trên mức độ tác động và khả năng giảm rủi ro.

### Câu 10 — Kiểm chứng

Nêu ít nhất năm lệnh hoặc nguồn bằng chứng dùng để xác nhận cấu hình thực tế sau khi triển khai.

## 11. Rubric chấm điểm

Tổng điểm đề xuất: 100.

| Tiêu chí | Điểm | Yêu cầu đạt |
|---|---:|---|
| Hiểu container và kernel | 10 | Giải thích đúng container chia sẻ kernel host |
| Namespaces | 20 | Phân tích PID, network, mount và không suy diễn namespace không được khai báo |
| Capabilities và privileged | 15 | Nêu tác động của privileged, UID 0 và capability bổ sung |
| Host mount và Docker socket | 20 | Nhận diện đúng hai đường truy cập host có mức độ nghiêm trọng cao |
| Secrets và dữ liệu | 10 | Nêu bề mặt lộ secret và cách bảo vệ |
| Cgroups và tài nguyên | 10 | Nhận diện thiếu CPU, memory, PID limits |
| Biện pháp giảm thiểu | 10 | Đề xuất cấu hình phù hợp với API thông thường |
| Bằng chứng kiểm chứng | 5 | Nêu lệnh và trường inspect phù hợp |

Mức đánh giá:

- **90–100:** Phân tích đúng cơ chế, chỉ ra quan hệ giữa các quyền, có ưu tiên xử lý và bằng chứng kiểm chứng rõ.
- **75–89:** Nhận diện được phần lớn rủi ro và đưa ra biện pháp phù hợp, còn thiếu một số chi tiết về tương tác giữa cơ chế.
- **60–74:** Hiểu các tùy chọn chính nhưng còn nhầm namespace với cgroups hoặc chưa giải thích được đường tác động.
- **Dưới 60:** Chỉ liệt kê tùy chọn mà chưa giải thích hậu quả, hoặc đề xuất biện pháp không xử lý nguyên nhân.

## 12. Đáp án tham khảo và giải thích

### Câu 1 — Ranh giới kernel

Container không có kernel riêng. Nó dùng kernel Linux host; namespaces và cgroups tạo góc nhìn, giới hạn và accounting cho tiến trình. Nếu ứng dụng bị khai thác, tiến trình vẫn có thể gọi system call của kernel trong phạm vi được cho phép. Cấu hình privileged, seccomp unconfined, AppArmor unconfined, host mount và Docker socket làm tăng tác động tiềm tàng của lỗi.

### Câu 2 — PID và network

pid: host chia sẻ PID namespace, khiến tiến trình container nhìn thấy process host. Rủi ro gồm lộ metadata process và tăng khả năng nhắm mục tiêu hoặc ptrace process khi quyền khác cho phép.

network_mode: host chia sẻ network namespace, khiến container dùng network stack của host. Rủi ro gồm bind port trực tiếp trên host, truy cập dịch vụ loopback host và mất lớp phân tách network namespace. Với host network, port mapping không hoạt động theo cách bridge network.

### Câu 3 — Quyền tiến trình

user: "0:0" chạy process với UID/GID 0 trong container. Trên daemon rootful không remap user, UID 0 thường map trực tiếp với root host. privileged: true cấp quyền rộng và nới lỏng nhiều hạn chế. SYS_ADMIN, NET_ADMIN, SYS_PTRACE mở rộng thêm khả năng quản trị, network và ptrace.

Các tùy chọn tương tác với nhau. Ví dụ, NET_ADMIN có tác động lớn hơn khi container dùng host network; SYS_PTRACE đáng lo hơn khi dùng host PID namespace; UID 0 và privileged làm tăng hậu quả khi có bind mount host root hoặc Docker socket.

### Câu 4 — Mount host

/:/host:rw đưa cây filesystem root của host vào container ở chế độ ghi. Tiến trình có thể đọc/sửa file theo quyền thực tế, đặc biệt nguy hiểm khi kết hợp rootful privileged. Tài nguyên có thể bị ảnh hưởng gồm file cấu hình hệ điều hành, dữ liệu workload khác, credential, thư mục hệ thống hoặc file runtime. Mount namespace vẫn tồn tại nhưng không ngăn truy cập vào cây filesystem đã bind mount.

### Câu 5 — Docker socket

Docker socket là giao diện điều khiển Docker daemon. Với daemon rootful, quyền gọi API thường cho phép thao tác ở mức kiểm soát rất cao. Nếu API bị khai thác, kẻ tấn công có thể gọi Docker API tạo container khác, yêu cầu bind mount host root hoặc chạy workload với quyền cao, rồi tác động host. Không mount socket vào API nghiệp vụ.

### Câu 6 — Secret

Environment có thể bị đọc qua inspect, quyền truy cập Docker daemon, process environment hoặc log/debug do ứng dụng tạo. Đưa secret vào secret manager hoặc secret file được bảo vệ; giới hạn quyền đọc, không in secret, không commit file thật và luân chuyển credential khi có dấu hiệu lộ.

### Câu 7 — Cgroups

Cấu hình không nêu CPU quota, memory limit hoặc pids limit. CPU exhaustion làm tăng latency; memory exhaustion có thể kích hoạt OOM và ảnh hưởng host; PID exhaustion làm tiến trình khác không tạo được process/thread. Cần đặt cpus, mem_limit, pids_limit phù hợp và theo dõi bằng docker stats.

### Câu 8 — Phần bảo vệ còn lại

Mount namespace có thể vẫn riêng nhưng bị suy giảm vì bind mount host root. IPC và UTS không được khai báo chia sẻ host nên thường vẫn riêng theo mặc định. Cgroup namespace phụ thuộc runtime/kernel/config; không đủ dữ kiện để kết luận chỉ từ snippet. Phải phân biệt tùy chọn hiện diện với default của nền tảng và kiểm chứng trên host.

### Câu 9 — Ưu tiên xử lý

Một thứ tự hợp lý:

1. Bỏ mount Docker socket và host root /, vì chúng tạo đường truy cập/điều khiển host rất lớn.
2. Bỏ privileged, pid: host, network_mode: host và các capability rộng không cần thiết.
3. Chuyển process sang non-root và áp dụng cap_drop: ALL, chỉ bổ sung quyền có căn cứ.
4. Khôi phục seccomp/LSM profile, thêm no-new-privileges và read-only root filesystem.
5. Đưa secret ra khỏi environment, giới hạn mount dữ liệu và đặt CPU/memory/PID limits.

Thứ tự có thể điều chỉnh theo môi trường và threat model. Điều quan trọng là loại bỏ trước những đường tác động trực tiếp tới host, rồi thu hẹp quyền và bổ sung kiểm soát dữ liệu/tài nguyên.

### Câu 10 — Kiểm chứng

Có thể dùng:

~~~bash
docker compose config
docker inspect orders-api
docker inspect orders-api --format '{{.HostConfig.Privileged}}'
docker inspect orders-api --format '{{.HostConfig.PidMode}}'
docker inspect orders-api --format '{{.HostConfig.NetworkMode}}'
docker inspect orders-api --format '{{json .HostConfig.CapAdd}}'
docker inspect orders-api --format '{{json .HostConfig.SecurityOpt}}'
docker inspect orders-api --format '{{json .Mounts}}'
docker inspect orders-api --format '{{.HostConfig.Memory}}'
docker inspect orders-api --format '{{.HostConfig.PidsLimit}}'
docker stats orders-api
~~~

Trên Linux host có thể bổ sung kiểm tra /proc/<pid>/ns/*, lsns và /proc/<pid>/cgroup. Không đưa output chứa secret hoặc thông tin host nhạy cảm vào báo cáo công khai.

## 13. Những kết luận sai cần tránh

### 13.1. Container luôn an toàn vì có namespace

Namespace chỉ cô lập một số góc nhìn. Quyền, mount, kernel, capability, LSM, seccomp và cgroups đều ảnh hưởng đến ranh giới thực tế.

### 13.2. Root trong container luôn là root host

Không phải lúc nào cũng đúng. User namespace remapping và rootless mode có thể ánh xạ UID/GID khác. Tuy nhiên, trên daemon rootful không remap, UID 0 thường tương ứng root host; cấu hình privileged và host mount càng làm rủi ro tăng.

### 13.3. Có cgroups nghĩa là tài nguyên đã được giới hạn

Cgroups có thể được runtime dùng để tổ chức process và đo lường. Nếu không đặt limit, không thể mặc định CPU, memory hoặc PID đã bị giới hạn ở mức phù hợp.

### 13.4. Mount namespace riêng nghĩa là không thể truy cập host filesystem

Một bind mount có thể đưa thư mục host vào container. Ranh giới mount namespace vẫn tồn tại nhưng container nhìn thấy mount được cấp. Quyền truy cập phụ thuộc permission, user mapping, mount flags và lớp bảo vệ khác.

### 13.5. Docker socket chỉ là một file socket bình thường

Socket là giao diện điều khiển daemon. Quyền truy cập socket có thể tương đương quyền quản trị rất cao trên host rootful. Không cấp socket cho workload không đáng tin cậy.

### 13.6. Read-only root filesystem bảo vệ mọi dữ liệu

read_only chỉ làm root filesystem của container read-only. Volume, bind mount hoặc tmpfs có thể vẫn ghi được theo cấu hình. Cần kiểm tra từng mount và quyền của nó.

## 14. Quy trình đánh giá cấu hình container

Khi nhận một file Compose hoặc lệnh docker run, có thể dùng quy trình sau:

1. **Xác định môi trường:** Linux host hay Docker Desktop, daemon rootful hay rootless, user namespace remapping có bật không.
2. **Đọc quyền đặc biệt:** privileged, cap_add, devices, security_opt và user.
3. **Đọc namespace mode:** pid, network, ipc, uts, user và cgroup namespace nếu có.
4. **Đọc mount:** source, destination, read/write, propagation và loại volume.
5. **Đọc quyền điều khiển runtime:** Docker socket, containerd socket hoặc API quản trị.
6. **Đọc secrets:** environment, file, secret manager và quyền đọc.
7. **Đọc resource policy:** CPU, memory, PID, I/O và disk quota.
8. **Đọc network exposure:** published port, host mode, network segmentation và firewall.
9. **Đối chiếu nhu cầu ứng dụng:** mỗi quyền đặc biệt phải gắn với một yêu cầu cụ thể.
10. **Ưu tiên khắc phục:** loại bỏ quyền host rộng, giảm privilege, giới hạn dữ liệu và tài nguyên.
11. **Kiểm chứng runtime:** dùng Compose config, inspect, stats và thông tin namespace/cgroup trên host.
12. **Ghi nhận ngoại lệ:** nêu lý do, chủ sở hữu, phạm vi, thời hạn và biện pháp giám sát cho mọi quyền cần giữ.

## 15. Checklist đánh giá ranh giới cô lập

Trước khi chấp nhận cấu hình container, xác nhận:

- Container dùng kernel host và threat model đã tính đến rủi ro kernel chung.
- Không bật privileged nếu workload không có nhu cầu đặc biệt đã được phê duyệt.
- PID, network, IPC và UTS namespace không chia sẻ host ngoài chủ đích.
- Không mount / hoặc thư mục nhạy cảm của host.
- Không mount Docker socket vào ứng dụng nghiệp vụ.
- Tiến trình chạy non-root khi có thể.
- cap_drop: ALL được áp dụng và chỉ bổ sung capability cần thiết.
- Seccomp và AppArmor/SELinux không bị tắt tùy tiện.
- no-new-privileges được bật khi phù hợp.
- Root filesystem read-only và chỉ mở các vùng ghi cần thiết.
- Secret không hard-code trong Compose hoặc image.
- Volume và bind mount có source, destination, owner và retention rõ.
- CPU, memory và PID limits phù hợp với tải.
- Port chỉ publish trên interface cần thiết.
- Có logging, monitoring và quy trình cập nhật image.
- Runtime config đã được kiểm tra bằng inspect.
- Ngoại lệ bảo mật có lý do, người sở hữu và thời hạn xem xét.

## 16. Kết luận

Ranh giới cô lập của container được tạo bởi nhiều cơ chế phối hợp. Namespaces giới hạn góc nhìn về process, network, mount, IPC, UTS và user; cgroups tổ chức và giới hạn tài nguyên; capabilities, seccomp, AppArmor/SELinux và user mapping kiểm soát những thao tác tiến trình có thể thực hiện. Container vẫn chia sẻ kernel Linux của host, vì vậy cấu hình quyền và mount có ảnh hưởng trực tiếp đến mức độ an toàn.

Cấu hình đánh giá đã nới lỏng nhiều ranh giới cùng lúc: privileged, UID 0, host PID, host network, capability rộng, seccomp/AppArmor unconfined, bind mount host root ghi được và Docker socket. Secret được đặt trong environment, còn CPU, memory và PID limits không được nêu. Các thiết lập này kết hợp tạo đường tác động lớn từ ứng dụng tới host và workload khác.

Với API thông thường, hãy bỏ quyền host không cần thiết, chạy non-root, giữ namespace riêng, drop capabilities, dùng profile bảo vệ mặc định, mount đúng thư mục dữ liệu, quản lý secret riêng và đặt resource limits. Cuối cùng, kiểm chứng cấu hình thực tế bằng Compose config, Docker inspect, stats và thông tin namespace/cgroup trên host. Một đánh giá tốt luôn phân biệt dữ kiện đã thấy, giả định môi trường và điều cần kiểm tra thêm.
