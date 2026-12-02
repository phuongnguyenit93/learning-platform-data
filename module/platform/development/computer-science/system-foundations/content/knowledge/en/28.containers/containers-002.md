# Namespace: phân tách tiến trình, mạng, mount và các góc nhìn hệ thống

## 1. Namespace giải quyết vấn đề gì?

Một máy Linux có thể chạy nhiều ứng dụng cùng lúc. Nếu mọi tiến trình đều nhìn thấy cùng một danh sách PID, cùng hostname, cùng giao diện mạng và cùng cây mount, các ứng dụng có thể vô tình hoặc cố ý tác động đến nhau. Chẳng hạn, một tiến trình có thể nhìn thấy tiến trình của ứng dụng khác, chiếm cổng mạng mà ứng dụng kia cần, hoặc nhìn thấy các thư mục được mount trên máy chủ.

**Namespace** là cơ chế của nhân Linux cho phép một nhóm tiến trình có góc nhìn riêng đối với một số tài nguyên hoặc đối tượng hệ thống. Mỗi nhóm namespace tạo ra một phạm vi quan sát: tiến trình trong đó có thể thấy một tập PID, giao diện mạng, mount point, hostname hoặc tài nguyên IPC nhất định.

Container Linux thường kết hợp nhiều namespace để tạo môi trường chạy có vẻ độc lập với các container khác và với máy chủ. Ví dụ, một container có thể có PID namespace riêng, network namespace riêng và mount namespace riêng. Ứng dụng bên trong container nhìn thấy một môi trường hệ thống được giới hạn theo các namespace mà runtime đã tạo.

Trong môn **Computer Science System Foundations**, namespace kết nối kiến thức về tiến trình, hệ điều hành, hệ thống tệp, mạng, quyền truy cập và ảo hóa. Nó giải thích một phần cơ chế mà container dùng để cô lập góc nhìn của ứng dụng trong khi vẫn chia sẻ kernel của máy chủ.

## 2. Namespace là góc nhìn được kernel quản lý

Namespace không tạo ra một kernel mới. Các tiến trình trong container vẫn gọi system call vào kernel Linux đang chạy trên máy chủ. Kernel quyết định mỗi tiến trình được nhìn thấy đối tượng nào dựa trên namespace mà tiến trình tham gia.

~~~mermaid
flowchart TB
    K["Một Linux kernel trên máy chủ"]
    K --> H["Các tiến trình thuộc host namespace"]
    K --> C1["Nhóm tiến trình container A"]
    K --> C2["Nhóm tiến trình container B"]
    C1 --> N1["PID · NET · MNT · UTS · IPC · USER"]
    C2 --> N2["PID · NET · MNT · UTS · IPC · USER"]
~~~

Sơ đồ chỉ minh họa khái niệm. Mỗi loại namespace được quản lý riêng; hai container có thể chia sẻ một số namespace hoặc có cấu hình cô lập khác nhau. Không có quy tắc rằng mỗi container luôn phải có một namespace mới cho mọi loại.

Ví dụ, nếu hai container dùng chung network namespace, chúng cùng nhìn thấy các giao diện mạng, địa chỉ IP và không gian cổng của namespace đó. Nếu chúng có network namespace riêng, mỗi container có thể có giao diện và cấu hình mạng riêng.

Namespace cũng không đồng nghĩa với việc tạo một máy ảo. Máy ảo thường mô phỏng hoặc ảo hóa phần cứng để chạy một hệ điều hành khách với kernel riêng. Container thường cô lập góc nhìn tài nguyên bằng các cơ chế của kernel máy chủ và chia sẻ kernel đó.

## 3. Các loại namespace trong Linux

Linux cung cấp nhiều loại namespace. Tên loại thường xuất hiện trong các lệnh như unshare, lsns và trong đường dẫn /proc/<pid>/ns.

| Loại | Đối tượng hoặc góc nhìn được cô lập | Ví dụ tác dụng |
|---|---|---|
| PID | Không gian định danh tiến trình | Container có danh sách PID riêng; tiến trình đầu tiên thường mang PID 1 bên trong namespace |
| Mount (MNT) | Danh sách mount point và cây mount | Container có thể nhìn thấy root filesystem và các mount point riêng |
| Network (NET) | Ngăn xếp mạng | Có giao diện, địa chỉ IP, route, firewall và socket riêng |
| UTS | Hostname và NIS domain name | Container có thể có hostname riêng |
| IPC | Một số cơ chế IPC của kernel | Phân tách System V IPC và POSIX message queue theo namespace |
| User | Ánh xạ UID/GID và quyền người dùng | UID 0 bên trong có thể được ánh xạ thành UID không đặc quyền ở host |
| Cgroup | Góc nhìn về hệ thống phân cấp cgroup | Tiến trình có thể thấy một gốc cgroup khác |
| Time | Một số đồng hồ kernel như monotonic và boottime | Có thể đặt độ lệch thời gian cho tiến trình trong namespace |

Các namespace có thể lồng nhau. Một tiến trình trong namespace con thường chỉ nhìn thấy phần tài nguyên thuộc phạm vi của nó; tiến trình ở namespace cha có thể quan sát một phần hoặc toàn bộ tiến trình ở namespace con tùy loại namespace và quyền truy cập. Vì vậy, “cô lập” không có nghĩa là mọi đối tượng hoàn toàn vô hình với host.

### 3.1. PID namespace: phân tách danh sách tiến trình

PID namespace tạo không gian định danh PID riêng. Một tiến trình có thể mang PID khác nhau khi được quan sát từ các namespace khác nhau. Tiến trình ở namespace cha có thể nhìn thấy tiến trình thuộc namespace con bằng PID trong góc nhìn của cha; tiến trình ở namespace con không nhìn thấy tiến trình cha hoặc các tiến trình ngoài phạm vi của nó qua danh sách PID thông thường.

Khi tạo một PID namespace mới, tiến trình đầu tiên được tạo trong namespace đó có PID 1. Tiến trình này đóng vai trò đặc biệt:

- Là tiến trình gốc trong namespace PID mới.
- Có thể nhận các tiến trình mồ côi được nhận nuôi khi tiến trình cha của chúng kết thúc.
- Cần thu hồi trạng thái của tiến trình con đã kết thúc để tránh zombie.
- Có ngữ nghĩa xử lý tín hiệu đặc biệt đối với PID 1 trong namespace.

Nếu PID 1 kết thúc, kernel sẽ kết thúc các tiến trình còn lại trong PID namespace đó. Vì vậy, chương trình chạy làm PID 1 trong container cần xử lý tín hiệu và thu hồi tiến trình con đúng cách. Một số image dùng init nhỏ như tini để làm nhiệm vụ này.

Một điểm dễ nhầm: tiến trình hiện tại không thể tự chuyển PID namespace của chính nó theo cách thông thường. Khi một tiến trình tham gia PID namespace mới, namespace đó áp dụng cho các tiến trình con được tạo sau đó. Đây là lý do công cụ tạo namespace thường kết hợp thao tác fork.

### 3.2. Mount namespace: cây mount riêng

Mount namespace cho mỗi nhóm tiến trình một danh sách mount point riêng. Tiến trình trong namespace có thể thấy một cây hệ thống tệp khác, ví dụ root filesystem của container thay vì root filesystem của host.

~~~mermaid
flowchart TB
    subgraph HOST["Mount namespace của host"]
      HR["/"]
      HVAR["/var"]
      HDATA["/data"]
      HR --> HVAR
      HR --> HDATA
    end
    subgraph CONT["Mount namespace của container"]
      CR["/"]
      CAPP["/app"]
      CPROC["/proc"]
      CR --> CAPP
      CR --> CPROC
    end
~~~

Mount namespace tạo góc nhìn riêng về mount point, nhưng không tự động sao chép nội dung của mọi thiết bị lưu trữ. Một bind mount có thể làm cùng một thư mục hoặc tệp trên host xuất hiện tại một đường dẫn trong container. Khi đó, hai bên có thể nhìn cùng nội dung dữ liệu dù cây mount khác nhau.

Cần chú ý **mount propagation** (lan truyền sự kiện mount). Nếu các mount được cấu hình ở chế độ shared, một số thay đổi mount có thể lan sang namespace khác. Runtime thường thiết lập chế độ propagation phù hợp để tránh thay đổi mount bên trong container vô tình ảnh hưởng đến host. Các chế độ phổ biến gồm shared, slave và private; lựa chọn chính xác phụ thuộc mục đích chia sẻ mount.

Mount namespace cũng không đồng nghĩa với quyền truy cập đầy đủ hoặc an toàn tuyệt đối. Một tiến trình vẫn cần quyền phù hợp để mount hoặc truy cập đối tượng. Cấu hình root filesystem, bind mount, quyền sở hữu và các cơ chế bảo vệ khác đều quan trọng.

### 3.3. Network namespace: ngăn xếp mạng riêng

Network namespace cô lập nhiều đối tượng mạng của kernel. Mỗi network namespace có thể có:

- Danh sách giao diện mạng và địa chỉ IP riêng.
- Bảng định tuyến riêng.
- Bảng neighbor và cấu hình mạng liên quan.
- Không gian cổng TCP/UDP riêng.
- Quy tắc firewall/netfilter riêng theo namespace.
- Socket và trạng thái mạng thuộc namespace đó.

Một network namespace mới thường bắt đầu với giao diện loopback ở trạng thái down. Nếu cần sử dụng 127.0.0.1 hoặc ::1, phải bật loopback trong namespace đó.

Các container cần kết nối mạng thường dùng cặp **veth** (virtual Ethernet). Một đầu veth được đặt trong network namespace của container, đầu còn lại nằm ở namespace khác, thường là host hoặc bridge. Hai đầu hoạt động như hai đầu của một dây mạng ảo.

~~~mermaid
flowchart LR
    APP["Ứng dụng trong container"]
    V1["veth0<br/>container"]
    V2["veth-host<br/>host"]
    BR["Linux bridge"]
    OUT["Mạng ngoài / gateway"]

    APP --> V1
    V1 --- V2
    V2 --> BR --> OUT
~~~

Cặp veth tạo đường kết nối giữa hai namespace; bridge, route, NAT và firewall quyết định cách lưu lượng đi tiếp. Namespace riêng không tự động cung cấp kết nối Internet. Runtime hoặc quản trị viên cần cấu hình giao diện, địa chỉ, route, DNS và quy tắc lọc phù hợp.

### 3.4. UTS namespace: hostname riêng

UTS namespace cô lập hostname và NIS domain name. Một container có thể có hostname riêng mà không đổi hostname mà tiến trình host nhìn thấy.

Ví dụ, một ứng dụng có thể đọc hostname qua lệnh hostname hoặc system call và nhận tên của container. Việc đặt hostname không tự động tạo bản ghi DNS hay tên miền có thể truy cập từ mạng; đó là các chức năng khác cần cấu hình riêng.

### 3.5. IPC namespace: phân tách cơ chế IPC

IPC namespace phân tách các đối tượng IPC như System V IPC identifiers và POSIX message queue namespaces. Nhờ đó, các nhóm tiến trình có thể sử dụng một số tên hoặc định danh IPC mà không nhìn thấy đối tượng của nhóm khác.

Không phải mọi cơ chế IPC đều được phân tách bởi IPC namespace. Pipe gắn với file descriptor được chia sẻ giữa các tiến trình. Unix domain socket dạng pathname phụ thuộc đường dẫn trong filesystem và mount namespace; socket dạng abstract trên Linux thuộc phạm vi network namespace. Vì vậy, cần xét đúng loại endpoint và cách chia sẻ descriptor khi phân tích khả năng nhìn thấy.

### 3.6. User namespace: ánh xạ UID và GID

User namespace cung cấp ánh xạ giữa UID/GID bên trong namespace và UID/GID bên ngoài. Điều này cho phép một tiến trình có thể có UID 0 (root) bên trong user namespace nhưng tương ứng với một UID không đặc quyền trên host.

Ví dụ, một container có thể nhìn thấy tiến trình của chính nó đang chạy với UID 0, trong khi host ánh xạ UID đó thành một UID thông thường. Các quyền đặc biệt trong user namespace chỉ có hiệu lực trong phạm vi namespace và các namespace con mà nó sở hữu theo quy tắc kernel; chúng không tự động trao quyền root trên host.

User namespace giúp giảm nhu cầu chạy container bằng tài khoản root thực trên host. Tuy vậy, cấu hình ánh xạ UID/GID, quyền truy cập filesystem, capabilities và chính sách kernel vẫn phải được thiết lập đúng. Một số bản phân phối Linux có thể hạn chế việc tạo user namespace không đặc quyền.

### 3.7. Cgroup namespace: góc nhìn về cgroup

Cgroup namespace thay đổi góc nhìn của tiến trình đối với đường dẫn và gốc của hệ thống phân cấp cgroup. Nó giúp tiến trình trong container không nhất thiết nhìn thấy cùng đường dẫn cgroup như host.

Cần phân biệt namespace này với **cgroups**. Cgroups là cơ chế nhóm và giới hạn/đo mức sử dụng tài nguyên như CPU, memory, I/O và số tiến trình. Cgroup namespace chủ yếu điều chỉnh góc nhìn về hệ thống phân cấp; bản thân nó không đặt hạn mức CPU hay RAM. Muốn giới hạn tài nguyên, runtime phải cấu hình cgroup tương ứng.

### 3.8. Time namespace: góc nhìn đồng hồ

Time namespace cho phép đặt độ lệch đối với một số đồng hồ kernel, đặc biệt là CLOCK_MONOTONIC và CLOCK_BOOTTIME. Nó hữu ích trong một số tình huống cần mô phỏng hoặc điều chỉnh góc nhìn thời gian của nhóm tiến trình.

Time namespace không phải đồng hồ thời gian thực riêng hoàn chỉnh. Nó không làm cho mọi nguồn thời gian, thiết bị hoặc dịch vụ bên ngoài tự động dùng cùng một giờ khác. Ứng dụng phân tán vẫn cần hiểu timestamp, đồng bộ đồng hồ và múi giờ theo đúng giao thức.

## 4. Tạo và quan sát namespace

Linux cung cấp các công cụ dòng lệnh để thử nghiệm namespace. Các ví dụ dưới đây dành cho môi trường Linux; quyền cần thiết và tính khả dụng phụ thuộc kernel, bản phân phối và cấu hình bảo mật. Không chạy các lệnh có quyền quản trị trên máy sản xuất nếu chưa hiểu ảnh hưởng của chúng.

### 4.1. Quan sát namespace của tiến trình

Mỗi tiến trình có các liên kết namespace trong thư mục /proc/<pid>/ns. Có thể xem namespace của shell hiện tại:

~~~sh
readlink /proc/$$/ns/pid
readlink /proc/$$/ns/mnt
readlink /proc/$$/ns/net
readlink /proc/$$/ns/user
~~~

Kết quả thường hiển thị dạng như pid:[402653xxxx]. Số inode trong dấu ngoặc giúp nhận diện namespace; các tiến trình có cùng loại namespace và cùng inode thường tham gia cùng một namespace đó.

Lệnh lsns liệt kê các namespace đang được hệ thống nhận biết:

~~~sh
lsns
~~~

Có thể lọc theo một tiến trình:

~~~sh
lsns -p "$$"
~~~

Quyền truy cập /proc và thông tin namespace có thể bị giới hạn bởi cấu hình hệ thống. Không phải mọi namespace đang tồn tại đều có một tiến trình dễ thấy; một namespace có thể được giữ lại bằng file descriptor hoặc bind mount.

### 4.2. Tạo PID namespace thử nghiệm

Trên Linux có util-linux, có thể tạo PID namespace và mount lại /proc để danh sách tiến trình phản ánh namespace mới:

~~~sh
sudo unshare --fork --pid --mount-proc sh
~~~

Bên trong shell mới:

~~~sh
echo "$$"
ps -ef
readlink /proc/self/ns/pid
~~~

Shell mới thường là PID 1 trong PID namespace. Tùy môi trường, lệnh có thể bị chặn bởi chính sách bảo mật hoặc thiếu công cụ. Thoát shell để kết thúc phiên thử nghiệm.

Tùy chọn --mount-proc tạo mount namespace và mount proc filesystem phù hợp với PID namespace mới. Nếu chỉ tạo PID namespace nhưng vẫn dùng /proc được mount từ namespace khác, công cụ quan sát có thể hiển thị danh sách PID không khớp với góc nhìn mong đợi.

### 4.3. Tạo network namespace thử nghiệm

Có thể tạo network namespace tạm thời:

~~~sh
sudo unshare --net sh
~~~

Bên trong shell mới, xem giao diện:

~~~sh
ip link
~~~

Thông thường chỉ thấy loopback. Bật loopback rồi kiểm tra:

~~~sh
ip link set lo up
ip addr
~~~

Đây là namespace mạng tách biệt; nó chưa có đường kết nối đến mạng host hay Internet. Để kết nối, cần cấu hình thêm veth, bridge hoặc route. Khi thoát shell, namespace có thể được giải phóng nếu không còn tiến trình hay tham chiếu nào giữ nó.

### 4.4. Tạo mount namespace thử nghiệm

~~~sh
sudo unshare --mount sh
~~~

Trong shell mới, có thể xem các mount point:

~~~sh
findmnt
~~~

Thay đổi mount trong namespace được cấu hình phù hợp sẽ chỉ thay đổi góc nhìn mount của namespace đó. Tuy nhiên, nếu mount propagation đang ở chế độ chia sẻ, một số sự kiện có thể lan ra namespace khác. Vì vậy, không nên mặc định mọi mount namespace đều hoàn toàn private nếu chưa kiểm tra cấu hình propagation.

## 5. Tham gia namespace và công cụ nsenter

Namespace có thể được tham chiếu thông qua file descriptor hoặc đường dẫn trong /proc. unshare tạo namespace mới cho tiến trình hoặc các tiến trình con được tạo sau đó; nsenter dùng cơ chế setns của kernel để một tiến trình mới tham gia namespace đã tồn tại, nếu người gọi có đủ quyền. Với PID namespace, việc tham gia ảnh hưởng đến tiến trình con được tạo sau đó chứ không đổi PID namespace của tiến trình gọi.

Ví dụ, để chạy một shell nhìn theo network namespace và mount namespace của tiến trình có PID được lưu trong biến PID:

~~~sh
sudo nsenter -t "$PID" --net --mount -- sh
~~~

Để kiểm tra namespace PID, mount hoặc network của một tiến trình, có thể so sánh các đường dẫn /proc/<pid>/ns/<type> hoặc dùng lsns. Công cụ nsenter có nhiều tùy chọn; việc tham gia user namespace, PID namespace và các namespace khác chịu các quy tắc quyền riêng.

Không nên nhầm việc “nhìn vào namespace” với việc “sở hữu tiến trình”. nsenter tạo tiến trình mới với góc nhìn namespace đã chọn; nó không biến tiến trình đó thành tiến trình ban đầu hay tự động cấp quyền truy cập mọi tài nguyên.

## 6. Namespace phối hợp với container runtime

Một container runtime như containerd, Docker hoặc một công cụ tương tự thường phối hợp nhiều cơ chế kernel:

1. Chuẩn bị root filesystem của container, chẳng hạn giải nén image thành các lớp filesystem.
2. Tạo hoặc chọn các namespace cần thiết như PID, mount, network, UTS, IPC và user.
3. Thiết lập mount point, bind mount, quyền truy cập và các thiết lập filesystem.
4. Thiết lập mạng, chẳng hạn tạo veth, nối bridge và cấu hình địa chỉ/route.
5. Cấu hình cgroups để giới hạn hoặc đo CPU, RAM, I/O và số tiến trình.
6. Áp dụng các lớp bảo vệ như Linux capabilities, seccomp và Linux Security Modules (LSM).
7. Khởi chạy tiến trình chính trong môi trường đã cấu hình.

~~~mermaid
flowchart TD
    R["Container runtime"]
    R --> NS["Tạo namespace"]
    R --> FS["Chuẩn bị root filesystem và mount"]
    R --> CG["Cấu hình cgroups"]
    R --> SEC["Capabilities · seccomp · LSM"]
    R --> NET["Cấu hình network"]
    NS --> P["Khởi chạy tiến trình container"]
    FS --> P
    CG --> P
    SEC --> P
    NET --> P
~~~

Đây là mô hình khái quát. Thứ tự và chi tiết triển khai phụ thuộc runtime, cấu hình container và phiên bản kernel. Container có thể chia sẻ network namespace với host, dùng chung IPC namespace hoặc không tạo user namespace mới; không nên giả định mọi container đều có cấu hình giống nhau.

## 7. Namespace khác cgroups như thế nào?

Namespace và cgroups giải quyết hai vấn đề khác nhau nhưng thường được dùng cùng nhau.

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| Namespace | Tiến trình nhìn thấy những đối tượng nào? | PID namespace giới hạn danh sách PID; network namespace có giao diện mạng riêng |
| Cgroups | Nhóm tiến trình được dùng bao nhiêu tài nguyên và được đo như thế nào? | Giới hạn CPU, RAM, I/O hoặc số tiến trình |

Một container có PID namespace riêng nhưng không có giới hạn CPU vẫn có thể sử dụng nhiều CPU nếu host còn tài nguyên và chính sách cho phép. Ngược lại, một nhóm tiến trình có cgroup giới hạn RAM nhưng dùng chung PID namespace với host vẫn nhìn thấy danh sách PID theo namespace chung.

Để hiểu container đầy đủ, cần kết hợp cả cô lập góc nhìn lẫn quản lý tài nguyên. Namespace giúp xác định phạm vi đối tượng; cgroups giúp kiểm soát mức tiêu thụ tài nguyên.

## 8. Namespace và bảo mật

Namespace góp phần cô lập container nhưng không phải ranh giới bảo mật duy nhất. Các container chia sẻ kernel host, nên một lỗ hổng kernel có thể ảnh hưởng vượt ra ngoài phạm vi một container. Một cấu hình sai cũng có thể làm lộ dữ liệu hoặc trao quyền quá rộng.

Một số nguyên tắc bảo vệ thường được áp dụng:

- **Chạy với quyền tối thiểu:** tránh chạy ứng dụng bằng root host khi không cần; cân nhắc user namespace và UID/GID mapping.
- **Giảm Linux capabilities:** chỉ cấp các capability cần thiết cho chức năng ứng dụng.
- **Dùng seccomp:** giới hạn tập system call mà tiến trình được phép gọi.
- **Dùng LSM:** áp dụng chính sách như AppArmor hoặc SELinux tùy hệ thống.
- **Giới hạn cgroups:** đặt hạn mức CPU, RAM, I/O và số tiến trình phù hợp.
- **Hạn chế mount nhạy cảm:** tránh bind mount các đường dẫn quan trọng của host vào container nếu không cần; dùng chế độ chỉ đọc khi phù hợp.
- **Giữ kernel và runtime được cập nhật:** giảm nguy cơ bị khai thác qua lỗi đã biết.

Không nên coi UID 0 bên trong container luôn tương đương root host; cũng không nên coi UID 0 bên trong luôn vô hại. Mức quyền thực tế phụ thuộc user namespace, capabilities, mount, LSM, seccomp và cấu hình runtime.

## 9. Những hiểu lầm thường gặp

**“Mỗi container có một kernel riêng.”** Container thông thường dùng chung kernel của host. Namespace và cgroups tạo môi trường cô lập ở cấp hệ điều hành; máy ảo mới thường chạy kernel khách riêng.

**“PID 1 trong container giống hệt một tiến trình bình thường.”** PID 1 có ngữ nghĩa đặc biệt về tín hiệu và việc nhận nuôi tiến trình mồ côi. Nếu tiến trình chính không xử lý tín hiệu hoặc thu hồi tiến trình con, container có thể gặp vấn đề khi dừng hoặc để lại zombie.

**“Mount namespace sao chép toàn bộ dữ liệu.”** Nó tạo góc nhìn mount riêng. Bind mount có thể vẫn tham chiếu cùng nội dung trên host; thay đổi dữ liệu có thể được nhìn thấy ở cả hai nơi.

**“Network namespace tự cung cấp Internet.”** Nó cô lập ngăn xếp mạng. Cần thêm cấu hình giao diện, route, gateway, DNS và NAT hoặc kết nối mạng thích hợp.

**“Cgroup namespace giới hạn CPU và RAM.”** Cgroup namespace thay đổi góc nhìn về phân cấp cgroup. Việc giới hạn tài nguyên do cgroups và cấu hình tương ứng thực hiện.

**“Namespace đủ để bảo mật container.”** Namespace là một lớp cô lập. Bảo mật còn cần quyền tối thiểu, capabilities, seccomp, LSM, cấu hình filesystem, cgroups và cập nhật kernel.

## 10. Cách phân tích một container đang chạy

Khi cần hiểu container nhìn thấy hệ thống như thế nào, có thể kiểm tra theo trình tự:

1. **PID:** tiến trình nào là PID 1 bên trong? Nó có thu hồi tiến trình con và xử lý tín hiệu không?
2. **Mount:** root filesystem là gì? Có bind mount nào trỏ về host? Mount propagation được cấu hình ra sao?
3. **Network:** container có network namespace riêng không? Giao diện, IP, route, DNS và cổng được thiết lập thế nào?
4. **User:** UID/GID trong container ánh xạ sang host ra sao? Tiến trình có capability nào?
5. **IPC và UTS:** container có dùng chung IPC namespace với nhóm khác không? Hostname nào được nhìn thấy?
6. **Cgroups:** CPU, RAM, I/O và số tiến trình có hạn mức nào? Có dấu hiệu bị throttle hoặc OOM không?
7. **Bảo mật:** seccomp, LSM, mount read-only và các quyền đặc biệt đã được áp dụng chưa?

Một quan sát trong container có thể khác quan sát từ host mà không có mâu thuẫn: hai tiến trình đang nhìn hai namespace khác nhau. Khi điều tra, hãy xác định PID và namespace của tiến trình trước khi kết luận rằng một giao diện mạng, mount point hoặc tiến trình “không tồn tại”.

## 11. Kết nối với nền tảng hệ thống

Namespace cho thấy hệ điều hành có thể cung cấp các góc nhìn khác nhau lên cùng một kernel. Cơ chế này dựa trên tiến trình và cấu trúc dữ liệu kernel, đồng thời tương tác với:

- **Tiến trình và luồng:** mỗi task tham gia các namespace; việc tạo tiến trình con và chuyển namespace chịu quy tắc của kernel.
- **Bộ nhớ và filesystem:** mount namespace thay đổi cây mount được nhìn thấy; root filesystem và bind mount quyết định dữ liệu nào xuất hiện trong container.
- **Mạng:** network namespace tách các đối tượng mạng; veth và bridge kết nối các namespace với nhau.
- **Quyền và bảo mật:** user namespace, capabilities, seccomp và LSM phối hợp để kiểm soát hành động của tiến trình.
- **Quản lý tài nguyên:** cgroups theo dõi và giới hạn tài nguyên mà namespace không tự giới hạn.
- **Ảo hóa:** container chia sẻ kernel, còn máy ảo thường cung cấp môi trường phần cứng ảo và kernel khách riêng.

Hiểu namespace giúp người học giải thích tại sao container có thể nhìn thấy một PID 1, một hostname, một cây filesystem và một cấu hình mạng riêng trong khi vẫn chạy trên cùng kernel với các container khác. Đây là nền tảng để đọc cấu hình container, khoanh vùng sự cố và đánh giá ranh giới cô lập của hệ thống.

## 12. Ghi nhớ

- Namespace là cơ chế kernel Linux phân tách góc nhìn của nhóm tiến trình đối với một số tài nguyên và đối tượng hệ thống.
- PID, mount, network, UTS, IPC, user, cgroup và time namespace quản lý các phạm vi khác nhau.
- PID namespace tạo không gian PID riêng; tiến trình đầu tiên là PID 1 và cần xử lý tín hiệu, thu hồi tiến trình con.
- Mount namespace tách danh sách mount point; bind mount có thể vẫn chia sẻ cùng dữ liệu với host.
- Network namespace tách ngăn xếp mạng; veth, bridge và route giúp kết nối các namespace.
- User namespace ánh xạ UID/GID; UID 0 bên trong không tự động là root host.
- Namespace khác cgroups: namespace quyết định góc nhìn, cgroups quản lý và đo mức sử dụng tài nguyên.
- Container runtime kết hợp namespace với root filesystem, cgroups, mạng và các cơ chế bảo mật.
- Namespace là một lớp cô lập quan trọng nhưng không thay thế các biện pháp bảo mật khác.

