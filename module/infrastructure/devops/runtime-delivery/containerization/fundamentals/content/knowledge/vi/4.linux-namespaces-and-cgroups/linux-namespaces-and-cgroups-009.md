# Namespaces cô lập góc nhìn còn cgroups quản lý tài nguyên

## 1. Mục tiêu và phạm vi

Linux cung cấp nhiều cơ chế để một nhóm tiến trình có thể chạy trong môi trường được giới hạn. Hai nhóm cơ chế quan trọng nhất trong container là **namespaces** và **control groups (cgroups)**. Namespaces làm cho tiến trình nhìn thấy một góc nhìn riêng đối với các tài nguyên hệ thống như PID, network, mount và hostname. Cgroups tổ chức tiến trình thành nhóm để đo lường, phân bổ, ưu tiên và giới hạn việc sử dụng tài nguyên như CPU, bộ nhớ và số lượng task.

Hai cơ chế này giải quyết hai câu hỏi khác nhau:

- **Namespaces:** tiến trình nhìn thấy những gì và nhìn thấy theo phạm vi nào?
- **Cgroups:** tiến trình được sử dụng bao nhiêu tài nguyên và mức sử dụng đó được theo dõi hoặc giới hạn ra sao?

Một container Linux thường kết hợp namespaces, cgroups, filesystem, capabilities, seccomp và Linux Security Modules. Namespaces và cgroups là nền tảng quan trọng, nhưng bản thân chúng không tạo ra một máy ảo và cũng không thay thế toàn bộ mô hình bảo mật của hệ điều hành.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu đúng hai cơ chế này giúp giải thích vì sao container có góc nhìn riêng nhưng vẫn chia sẻ kernel host, cũng như vì sao một container cần giới hạn tài nguyên khi chạy cùng workload khác.

## 2. Phân biệt namespaces và cgroups

| Khía cạnh | Namespaces | Cgroups |
|---|---|---|
| Mục tiêu chính | Cô lập góc nhìn về tài nguyên và đối tượng hệ thống | Nhóm tiến trình, đo lường và điều khiển mức sử dụng tài nguyên |
| Câu hỏi trọng tâm | Tiến trình nhìn thấy tiến trình, mạng, mount hoặc định danh nào? | Nhóm tiến trình dùng bao nhiêu CPU, bộ nhớ, I/O hoặc task? |
| Cơ chế | Tạo các namespace riêng; tiến trình tham gia namespace theo từng loại | Đặt tiến trình vào một nhóm trong cây phân cấp cgroup |
| Ví dụ | PID namespace có bảng PID riêng; network namespace có giao diện và bảng định tuyến riêng | memory.max giới hạn bộ nhớ; cpu.max giới hạn thời gian CPU; pids.max giới hạn số task |
| Điều không tự giải quyết | Không tự giới hạn CPU hay bộ nhớ | Không tự tạo góc nhìn mạng hoặc PID riêng |
| Vai trò trong container | Cô lập môi trường mà tiến trình quan sát và tương tác | Quản lý tài nguyên và tác động của workload lên host |

Có thể hình dung một container có network namespace riêng nên tiến trình thấy giao diện mạng và địa chỉ của namespace đó. Cùng lúc, các tiến trình của container được đặt trong một cgroup có giới hạn bộ nhớ và CPU. Namespace quyết định góc nhìn mạng; cgroup quyết định mức tài nguyên nhóm tiến trình được phép dùng.

Không nên đồng nhất cgroup namespace với cgroup controller. Cgroup namespace làm thay đổi góc nhìn của tiến trình về đường dẫn và gốc cây cgroup. Việc thực sự giới hạn CPU hoặc bộ nhớ do các controller trong hệ thống cgroup thực hiện.

## 3. Namespaces hoạt động như thế nào?

### 3.1. Khái niệm và vòng đời

Namespace là một cơ chế của Linux kernel để phân chia góc nhìn đối với một số tài nguyên hệ thống. Mỗi tiến trình tham gia một namespace cho từng loại được hỗ trợ. Khi một tiến trình tạo tiến trình con, tiến trình con thường kế thừa namespace của cha, trừ khi có thao tác tạo hoặc tham gia namespace khác.

Kernel hỗ trợ tạo namespace mới bằng các cờ khi tạo tiến trình hoặc bằng system call chuyên dụng. Những thao tác thường gặp gồm:

- **clone() hoặc clone3():** tạo tiến trình mới và có thể yêu cầu tiến trình tham gia các namespace mới thông qua cờ tương ứng.
- **unshare():** tách tiến trình gọi ra khỏi một hoặc nhiều namespace hiện tại bằng cách tạo namespace mới.
- **setns():** đưa tiến trình vào một namespace đã tồn tại, nếu có đủ quyền và đáp ứng các điều kiện của kernel.

Mỗi namespace có định danh riêng. Có thể quan sát liên kết namespace của một tiến trình qua thư mục procfs tại /proc/PID/ns. Những mục này thường hiển thị dưới dạng symbolic link có inode định danh namespace.

Ví dụ, xem namespace của tiến trình hiện tại:

~~~bash
ls -l /proc/self/ns
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
~~~

Có thể so sánh kết quả giữa hai tiến trình. Nếu hai tiến trình có cùng loại namespace và cùng inode được hiển thị, chúng tham gia cùng một namespace cho loại đó. Nếu khác inode, chúng có góc nhìn thuộc hai namespace khác nhau.

Namespace có thể lồng nhau. Đặc biệt, PID namespace có quan hệ phân cấp: tiến trình trong namespace cha có thể nhìn thấy tiến trình ở namespace con theo quy tắc của kernel, trong khi tiến trình trong namespace con không nhìn thấy toàn bộ tiến trình ở namespace cha qua góc nhìn PID riêng của nó.

### 3.2. Các loại namespace thường gặp

Linux cung cấp nhiều loại namespace. Bảng sau nêu vai trò thực tế của từng loại:

| Loại namespace | Tài nguyên hoặc góc nhìn được cô lập | Ví dụ trong container |
|---|---|---|
| Mount (mnt) | Bảng mount và cách filesystem được gắn vào cây thư mục | Container có root filesystem và các volume mount riêng |
| Process ID (pid) | Không gian định danh PID và góc nhìn về tiến trình | Tiến trình chính trong container có thể mang PID 1 ở PID namespace của nó |
| Network (net) | Network stack: interface, địa chỉ, route, socket, port và một số thiết lập mạng | Container có interface loopback và veth riêng, được nối với bridge hoặc mạng khác |
| UTS | Hostname và NIS domain name | Container có hostname riêng |
| IPC | Một số cơ chế giao tiếp liên tiến trình như System V IPC và POSIX message queues | Các tiến trình trong container có phạm vi IPC riêng |
| User | Ánh xạ UID/GID và quyền người dùng giữa namespace với host | User root bên trong có thể được ánh xạ thành UID không đặc quyền trên host |
| Cgroup | Góc nhìn về gốc cây và đường dẫn cgroup của tiến trình | Tiến trình thấy cây cgroup trong phạm vi namespace được cấp |
| Time | Góc nhìn về một số clock như monotonic và boottime | Có thể cấu hình offset thời gian cho workload cần môi trường thời gian riêng |

Time namespace được bổ sung trong các kernel Linux hiện đại (từ dòng 5.6). Không phải mọi ứng dụng container đều cần namespace này. Tương tự, không nhất thiết phải tạo một namespace riêng cho mọi loại trong mọi trường hợp; runtime có thể chia sẻ một số namespace với host hoặc với container khác theo cấu hình.

### 3.3. PID namespace: góc nhìn về tiến trình

PID namespace tạo một không gian định danh tiến trình riêng. Một tiến trình có thể có PID khác nhau khi được nhìn từ các PID namespace lồng nhau. Tiến trình đầu tiên được tạo trong một PID namespace thường nhận PID 1 trong namespace đó.

PID 1 có vai trò đặc biệt: nó là init process của namespace. Khi tiến trình con kết thúc, PID 1 có trách nhiệm thu hồi trạng thái tiến trình zombie nếu tiến trình cha ban đầu không thu hồi. PID 1 cũng cần xử lý tín hiệu dừng phù hợp. Ứng dụng chạy trực tiếp làm PID 1 cần được thiết kế để nhận và xử lý tín hiệu như SIGTERM; nếu ứng dụng không thực hiện vai trò init hoặc thu hồi tiến trình con đúng cách, có thể dùng một init nhỏ như tini.

Có thể xem danh sách tiến trình trong namespace của container bằng lệnh:

~~~bash
docker exec orders-api ps -ef
~~~

Lệnh trên chỉ hiển thị được nếu image có công cụ ps. Một image tối giản có thể không chứa shell hoặc tiện ích quản trị; khi đó có thể xem từ host bằng các công cụ quan sát phù hợp.

PID namespace không giới hạn số lượng tiến trình. Việc giới hạn số task thuộc về cgroup pids controller.

### 3.4. Network namespace: góc nhìn về mạng

Network namespace có network stack riêng, gồm interface, địa chỉ IP, bảng định tuyến, bảng neighbor, quy tắc firewall và các socket gắn với namespace đó. Mỗi network namespace có interface loopback riêng và có thể có các thiết bị mạng ảo được nối với namespace khác.

Một cách nối phổ biến là tạo một cặp veth (virtual Ethernet). Một đầu nằm trong network namespace của container, đầu còn lại nằm ở host hoặc được nối vào Linux bridge. Host có thể thực hiện routing hoặc NAT để container giao tiếp ra ngoài.

~~~mermaid
flowchart LR
    subgraph Host["Network namespace của host"]
        B["Linux bridge"]
        V1["veth-host"]
        R["Host routing / NAT"]
        V1 --- B
        B --- R
    end
    subgraph Container["Network namespace của container"]
        V2["eth0"]
        L["lo"]
        A["Ứng dụng lắng nghe cổng"]
        V2 --- A
    end
    V1 --- V2
~~~

Cấu hình thực tế còn phụ thuộc vào network driver, firewall, route, DNS và chính sách của nền tảng. Port publishing của Docker thường thiết lập đường đi từ cổng host đến cổng container thông qua cơ chế mạng của engine; nó không có nghĩa tiến trình container dùng chung network namespace với host.

Một số chế độ có thể thay đổi ranh giới này. Ví dụ, cấu hình network host cho container khiến container dùng network namespace của host, nên tiến trình chia sẻ interface, địa chỉ và port space với host. Đây là lựa chọn cần cân nhắc vì làm giảm mức cô lập mạng và có thể gây xung đột cổng.

### 3.5. Mount namespace: góc nhìn về filesystem

Mount namespace cung cấp bảng mount riêng cho tiến trình. Khi container được tạo, runtime thường chuẩn bị root filesystem từ các image layers rồi đặt tiến trình trong mount namespace có cây thư mục phù hợp. Các volume hoặc bind mount được gắn vào những đường dẫn đã cấu hình.

Mount namespace không tự sao chép dữ liệu filesystem. Nó cô lập cách các mount được nhìn thấy và quản lý. Dữ liệu vẫn có thể nằm trên cùng thiết bị hoặc thư mục host nếu được bind mount vào container. Vì vậy, mount một đường dẫn nhạy cảm của host vào container vẫn tạo ra quyền truy cập thực đến dữ liệu đó theo quyền và tùy chọn mount đã cấu hình.

Mount propagation quyết định sự kiện mount hoặc unmount có lan truyền giữa các mount namespace hay không. Cấu hình propagation như private, shared hoặc slave ảnh hưởng đến cách các mount mới được quan sát giữa host và container. Với workload cần mount lồng nhau hoặc plugin lưu trữ, cần hiểu rõ chính sách propagation.

### 3.6. User namespace: ánh xạ định danh và quyền

User namespace cho phép ánh xạ UID và GID giữa namespace bên trong và hệ thống host. Một tiến trình có thể có UID 0 trong user namespace nhưng được ánh xạ thành một UID không đặc quyền trên host. Vì vậy, root bên trong namespace không nhất thiết là root có toàn quyền trên host.

Có thể xem bản đồ UID/GID của tiến trình hiện tại:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

User namespace là một thành phần quan trọng của rootless container. Khi runtime chạy không cần quyền root trên host, nó có thể dùng user namespace để ánh xạ danh tính và kết hợp với các cơ chế khác. Khả năng này vẫn chịu các giới hạn về kernel, cấu hình sysctl, filesystem, network và quyền của người dùng. Không phải mọi thao tác quản trị hoặc thiết bị đều khả dụng trong user namespace không đặc quyền.

### 3.7. UTS, IPC, cgroup và time namespace

UTS namespace cho phép đặt hostname riêng, giúp tiến trình trong container nhận diện môi trường của mình. IPC namespace tách một số đối tượng giao tiếp liên tiến trình để các workload không vô tình chia sẻ hàng đợi hoặc vùng nhớ dùng chung.

Cgroup namespace giới hạn góc nhìn của tiến trình về cây cgroup và đường dẫn tương ứng. Nó không tạo giới hạn CPU hoặc memory mới; các giới hạn đó vẫn được áp dụng bởi cgroup hierarchy và controllers ở host.

Time namespace cho phép điều chỉnh offset cho một số đồng hồ monotonic và boottime. Đây là cơ chế chuyên biệt phục vụ một số tình huống như checkpoint/restore hoặc thử nghiệm. Nó không thay đổi đồng hồ thời gian thực theo cách mà mọi ứng dụng đều nhìn thấy như một đồng hồ hệ thống độc lập.

## 4. Tạo và quan sát namespaces trên Linux

### 4.1. Dùng unshare để tạo namespace thử nghiệm

Tiện ích unshare trong gói util-linux có thể tạo một tiến trình trong các namespace mới. Ví dụ sau tạo mount, UTS, IPC, network và PID namespace mới, sau đó chạy shell:

~~~bash
sudo unshare --mount --uts --ipc --net --pid --fork --mount-proc bash
~~~

Trong shell mới, có thể quan sát:

~~~bash
hostname
ip address
ip route
ps -ef
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
~~~

Kết quả thường cho thấy hostname và network stack khác với host; danh sách tiến trình hiển thị theo PID namespace mới. Lệnh ip yêu cầu gói iproute2 và ps yêu cầu công cụ procps có sẵn trong môi trường.

Khi thoát shell, tiến trình thử nghiệm kết thúc. Namespace được kernel giải phóng khi không còn tiến trình hoặc tham chiếu giữ namespace đó. Việc tạo namespace có thể cần quyền phù hợp; khả năng tạo user namespace không đặc quyền phụ thuộc cấu hình của bản phân phối và kernel.

### 4.2. Tạo user namespace không đặc quyền

Có thể thử tạo user namespace và ánh xạ người dùng hiện tại thành root bên trong namespace:

~~~bash
unshare --user --map-root-user bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

Nếu lệnh bị từ chối, có thể do user namespace không đặc quyền bị vô hiệu hóa hoặc bị giới hạn trên host. Không nên tự ý thay đổi chính sách máy chủ dùng chung chỉ để chạy ví dụ.

### 4.3. Quan sát và tham gia namespace của container

Các công cụ hữu ích gồm:

~~~bash
# Liệt kê namespace và tiến trình liên quan
sudo lsns

# Xem namespace của một tiến trình
sudo ls -l /proc/1234/ns

# Chạy một lệnh trong network namespace của tiến trình 1234
sudo nsenter -t 1234 -n ip address

# Tham gia nhiều namespace của tiến trình đích
sudo nsenter -t 1234 -m -u -i -n -p -- bash
~~~

Thay 1234 bằng PID của tiến trình container trên host. PID trong kết quả ps bên trong container có thể khác PID mà host sử dụng. Có thể lấy PID host bằng docker inspect hoặc công cụ quản lý container.

Các lệnh nsenter có quyền cao và có thể làm thay đổi trạng thái hệ thống nếu chạy lệnh ghi hoặc cấu hình mạng. Khi chỉ quan sát, hãy dùng lệnh đọc trạng thái và xác định đúng PID trước khi tham gia namespace.

## 5. Cgroups quản lý tài nguyên như thế nào?

### 5.1. Khái niệm và cấu trúc phân cấp

Control groups là cơ chế kernel để tổ chức các tiến trình thành nhóm. Mỗi nhóm có thể được theo dõi và áp dụng chính sách tài nguyên. Cgroups được tổ chức theo cây phân cấp: một nhóm cha có thể có nhóm con, và các giới hạn hoặc chính sách ở cấp cha có thể ảnh hưởng đến toàn bộ nhóm con.

Một tiến trình thuộc một cgroup tại một thời điểm trong hierarchy tương ứng. Các tiến trình con thường kế thừa vị trí cgroup của cha khi được tạo, trừ khi runtime hoặc bộ quản lý hệ thống di chuyển chúng sang nhóm khác. Kernel áp dụng controller tại những cấp được cấu hình và hỗ trợ.

Cgroups phục vụ ba mục tiêu chính:

- **Accounting:** đo lường CPU, memory, I/O và số lượng task mà nhóm sử dụng.
- **Limiting:** đặt giới hạn hoặc ngưỡng để workload không tiêu thụ vượt mức được cấp.
- **Prioritization và distribution:** phân bổ tương đối tài nguyên giữa các nhóm hoặc giới hạn mức sử dụng theo chính sách.

Cgroups không tạo filesystem, PID hay network namespace riêng. Chúng tác động đến tiến trình theo nhóm và quản lý tài nguyên mà tiến trình sử dụng.

### 5.2. Cgroups v1 và v2

Linux từng sử dụng cgroups v1 với nhiều hierarchy riêng, trong đó các controller như cpu, memory và blkio có thể được gắn vào các cây khác nhau. Cgroups v2 cung cấp một hierarchy thống nhất với mô hình controller và giao diện được chuẩn hóa hơn. Nhiều hệ thống Linux hiện đại sử dụng cgroups v2, nhưng môi trường cũ hoặc cấu hình tương thích vẫn có thể dùng v1 hay chế độ hybrid.

| Đặc điểm | Cgroups v1 | Cgroups v2 |
|---|---|---|
| Cấu trúc | Có thể có nhiều hierarchy cho các controller khác nhau | Một hierarchy thống nhất |
| Giao diện | Tập file điều khiển thay đổi theo controller | Giao diện thống nhất và có quy tắc delegation rõ hơn |
| Phân cấp | Các controller có thể được tổ chức khác nhau | Controller được bật và phân phối qua cây v2 |
| Quan sát | Đọc các file trong hierarchy tương ứng | Đọc các file như cgroup.procs, cpu.stat, memory.current, memory.events |
| Tương thích | Còn gặp ở hệ thống cũ hoặc cấu hình đặc biệt | Được ưu tiên trên nhiều bản phân phối hiện đại |

Có thể kiểm tra filesystem cgroup đang được mount:

~~~bash
findmnt -t cgroup,cgroup2
stat -fc %T /sys/fs/cgroup
~~~

Nếu kết quả filesystem type là cgroup2fs, hệ thống đang sử dụng cgroup v2 tại mount point đó. Cách bật controller, quản lý delegation và tích hợp với systemd phụ thuộc vào cấu hình host.

### 5.3. Các controller phổ biến trong cgroups v2

| Controller | Tài nguyên | Ví dụ file hoặc thuộc tính |
|---|---|---|
| cpu | Băng thông CPU và trọng số tương đối | cpu.max, cpu.weight, cpu.stat |
| memory | Bộ nhớ đang dùng, ngưỡng và giới hạn | memory.current, memory.high, memory.max, memory.events |
| pids | Số lượng task trong nhóm | pids.current, pids.max, pids.events |
| io | Băng thông hoặc số thao tác I/O theo thiết bị | io.stat, io.max, io.weight |
| cpuset | CPU và memory node mà nhóm được phép sử dụng | cpuset.cpus, cpuset.mems |

Không phải controller nào cũng được bật trên mọi host. Cgroup v2 dùng file cgroup.controllers để cho biết controller nào có sẵn ở một nhóm và cgroup.subtree_control để bật controller cho các nhóm con theo quy tắc phân cấp. Systemd thường quản lý cây cgroup trên nhiều bản phân phối, vì vậy nên dùng giao diện của systemd hoặc container runtime thay vì sửa trực tiếp cây cgroup do hệ thống quản lý.

### 5.4. Giới hạn và đo lường CPU

Trong cgroups v2, cpu.max đặt quota và period cho nhóm. Ví dụ, giá trị 50000 100000 cho phép nhóm sử dụng tối đa 50.000 microsecond CPU trong mỗi chu kỳ 100.000 microsecond, tương đương khoảng một nửa một CPU logic trong dài hạn.

cpu.weight quy định trọng số tương đối khi các nhóm cạnh tranh CPU. Trọng số là chính sách chia sẻ tương đối, không phải một giới hạn cứng về số CPU. cpu.stat cung cấp bộ đếm về thời gian sử dụng và tình trạng throttling.

Sự khác biệt này quan trọng khi chẩn đoán hiệu năng. Một nhóm có quota thấp có thể bị throttling dù host vẫn còn CPU rảnh ở thời điểm khác trong chu kỳ. Ngược lại, nhóm chỉ đặt weight thấp có thể dùng thêm CPU nếu nhóm khác không cạnh tranh tài nguyên.

### 5.5. Giới hạn và theo dõi bộ nhớ

Các file phổ biến của memory controller trong cgroups v2:

- memory.current: lượng bộ nhớ hiện đang được tính cho cgroup.
- memory.high: ngưỡng áp lực; khi vượt, kernel có thể điều tiết bằng reclaim để giảm tốc độ cấp phát.
- memory.max: giới hạn cứng cho mức bộ nhớ của cgroup.
- memory.events: bộ đếm các sự kiện liên quan như high, max, oom và oom_kill.

Khi nhóm vượt memory.max, kernel có thể kích hoạt xử lý OOM trong phạm vi cgroup và kết thúc một hoặc nhiều tiến trình theo chính sách OOM. Việc giới hạn bộ nhớ của container có thể khiến tiến trình bị kill dù host vẫn còn bộ nhớ tổng thể. Vì vậy, khi ứng dụng đột ngột thoát, cần đối chiếu log, exit code và memory.events thay vì chỉ nhìn mức RAM còn trống của máy chủ.

### 5.6. Giới hạn số task và I/O

pids.max giới hạn số task có thể tồn tại trong cgroup và các nhóm con theo phạm vi controller. Task ở đây bao gồm các luồng kernel quản lý, vì vậy không nên hiểu đơn giản là số tiến trình hiển thị theo một lệnh ps. Giới hạn này giúp tránh workload tạo quá nhiều tiến trình hoặc thread làm cạn tài nguyên hệ thống.

io.max có thể áp dụng giới hạn đọc/ghi cho một thiết bị block theo các chỉ tiêu như bytes per second hoặc IOPS. io.stat cung cấp số liệu I/O. Tác động thực tế phụ thuộc vào loại thiết bị, filesystem, driver và cách workload truy cập dữ liệu.

## 6. Quan sát cgroup của tiến trình và container

### 6.1. Xem cgroup của một tiến trình

Linux cung cấp thông tin membership của tiến trình qua procfs:

~~~bash
cat /proc/self/cgroup
cat /proc/1234/cgroup
~~~

Trong cgroups v2, một dòng thường có dạng:

~~~text
0::/system.slice/example.service
~~~

Đường dẫn thể hiện vị trí của tiến trình trong hierarchy cgroup. Đường dẫn cụ thể phụ thuộc systemd, container runtime và cách nền tảng đặt tên nhóm. Với container, đường dẫn có thể chứa ID hoặc tên workload.

Có thể kiểm tra trạng thái controller và các số liệu ở đường dẫn tương ứng dưới /sys/fs/cgroup. Quyền đọc có thể bị giới hạn, và cgroup namespace có thể làm đường dẫn được nhìn thấy bên trong container khác với đường dẫn host.

### 6.2. Xem giới hạn tài nguyên của container Docker

Các lệnh sau giúp kiểm tra cấu hình và mức sử dụng:

~~~bash
# Xem cấu hình container
docker inspect orders-api

# Xem mức sử dụng CPU, memory, network và block I/O
docker stats orders-api

# Xem PID host của container
docker inspect --format '{{.State.Pid}}' orders-api
~~~

docker stats cung cấp số liệu tổng hợp thuận tiện. Để điều tra sâu, có thể xem cgroup path của PID host và đọc các file controller tương ứng. Cần lưu ý Docker có thể chạy với cgroups v1 hoặc v2 tùy host, nên tên file và cấu trúc hierarchy có thể khác nhau.

### 6.3. Ví dụ tạo container với giới hạn

~~~bash
docker run -d \
  --name worker \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  registry.example.com/team/worker:1.0
~~~

Ví dụ trên yêu cầu Docker giới hạn bộ nhớ, CPU và số lượng task cho container. Runtime chuyển các tùy chọn này thành cấu hình cgroup tương ứng trên host. Giá trị thực tế có thể được biểu diễn khác nhau tùy cgroups version và cấu hình engine.

Giới hạn quá thấp có thể khiến ứng dụng bị OOM kill, throttling hoặc không tạo được thread/process. Cần đặt giới hạn dựa trên đo lường workload, kiểm thử tải và mức dự phòng cần thiết, sau đó theo dõi số liệu trong production.

## 7. Cách namespaces và cgroups phối hợp khi tạo container

Khi runtime tạo container, nó chuẩn bị filesystem và cấu hình tiến trình, thiết lập namespace cần thiết, đặt tiến trình vào cgroup phù hợp rồi khởi chạy tiến trình. Thứ tự và chi tiết nội bộ tùy runtime, nhưng một nguyên tắc quan trọng là tiến trình phải được đặt dưới chính sách tài nguyên trước khi workload có cơ hội tiêu thụ tài nguyên không giới hạn.

~~~mermaid
flowchart TD
    A["Yêu cầu tạo container: image + config"] --> B["Chuẩn bị root filesystem và mount"]
    B --> C["Tạo hoặc tham gia namespaces"]
    C --> D["Đặt tiến trình vào cgroup"]
    D --> E["Áp dụng capabilities, seccomp và LSM policy"]
    E --> F["Khởi chạy tiến trình container"]
    F --> G["Kernel cung cấp góc nhìn namespace"]
    F --> H["Cgroup controllers đo và giới hạn tài nguyên"]
~~~

Có thể đọc kết quả phối hợp qua ví dụ:

- PID namespace khiến ứng dụng nhìn thấy PID 1 của container và các tiến trình thuộc phạm vi namespace.
- Network namespace cung cấp interface, địa chỉ và route của container.
- Mount namespace cung cấp cây thư mục với root filesystem và volume đã gắn.
- User namespace có thể ánh xạ root bên trong thành UID không đặc quyền trên host.
- Cgroup CPU giới hạn thời gian CPU mà nhóm tiến trình sử dụng.
- Cgroup memory giới hạn bộ nhớ và cung cấp sự kiện OOM.
- Cgroup pids ngăn nhóm tạo quá nhiều task.

~~~mermaid
flowchart LR
    P["Các tiến trình container"] --> NS["Namespaces: góc nhìn riêng"]
    P --> CG["Cgroups: nhóm tài nguyên"]
    NS --> V["PID, network, mount, UTS, IPC, user..."]
    CG --> R["CPU, memory, I/O, pids..."]
    V --> K["Linux kernel dùng chung"]
    R --> K
~~~

Từ sơ đồ này có thể thấy container không phải một kernel độc lập. Tiến trình có góc nhìn tài nguyên được phân tách và mức sử dụng được quản lý, nhưng các thao tác cuối cùng vẫn do kernel host thực hiện.

## 8. Namespaces và cgroups chưa đủ để bảo vệ container

Namespaces giảm khả năng một tiến trình nhìn thấy hoặc tác động đến tài nguyên thuộc phạm vi khác. Cgroups kiểm soát mức sử dụng tài nguyên. Tuy vậy, cả hai không phải ranh giới bảo mật tuyệt đối.

Một tiến trình vẫn có thể khai thác lỗ hổng kernel nếu có đường gọi system call phù hợp. Cấu hình quyền quá rộng, mount host nhạy cảm hoặc chạy container ở chế độ privileged có thể làm giảm hiệu quả cô lập. Vì vậy, runtime thường kết hợp thêm:

- **Linux capabilities:** loại bỏ quyền quản trị không cần thiết thay vì cấp toàn bộ quyền root.
- **Seccomp:** giới hạn nhóm system call tiến trình được phép gọi.
- **SELinux hoặc AppArmor:** áp dụng chính sách kiểm soát truy cập mandatory access control.
- **User namespace và rootless mode:** giảm quyền của tiến trình container trên host khi workload tương thích.
- **Read-only root filesystem:** giảm khả năng thay đổi filesystem của container; dữ liệu ghi được đưa vào volume riêng.
- **Device policy và mount policy:** chỉ cấp thiết bị, đường dẫn và quyền truy cập thật sự cần thiết.
- **Cập nhật host và runtime:** vá lỗi kernel, runtime và các thành phần hệ thống liên quan.

Cgroups cũng không phải cơ chế chống mọi hình thức tấn công từ chối dịch vụ. Giới hạn CPU, memory, pids và I/O giúp bảo vệ tài nguyên host, nhưng vẫn cần giám sát, giới hạn mạng, quota ở tầng ứng dụng và chính sách điều phối phù hợp.

## 9. Một số tình huống thực tế và cách chẩn đoán

| Triệu chứng | Cơ chế cần kiểm tra | Hướng điều tra |
|---|---|---|
| Container thấy hostname khác host | UTS namespace | Xem hostname trong container và cấu hình UTS |
| Container không thấy tiến trình host | PID namespace | So sánh /proc/PID/ns/pid và PID view |
| Container không truy cập được interface host | Network namespace | Kiểm tra interface, route, veth, bridge, firewall và port mapping |
| Container thấy filesystem khác host | Mount namespace | Kiểm tra root filesystem, bind mount, volume và propagation |
| Root trong container không phải root host | User namespace | Xem uid_map, gid_map và cấu hình rootless |
| Container bị throttling CPU | CPU cgroup controller | Xem cpu.max, cpu.stat và CPU quota/weight |
| Container bị OOM kill | Memory cgroup controller | Xem memory.max, memory.events, log và mức heap |
| Không tạo thêm được thread/process | PIDs controller hoặc giới hạn khác | Xem pids.max, pids.current và giới hạn của ứng dụng |
| Đọc/ghi chậm khi workload cạnh tranh I/O | I/O controller và storage path | Xem io.stat, io.max, filesystem, volume và thiết bị |

### Tình huống 1: tiến trình bị giới hạn CPU

Một worker xử lý tác vụ nền chạy chậm dù host có nhiều CPU rảnh. Nhóm vận hành kiểm tra cấu hình container và thấy CPU quota tương đương nửa CPU. cpu.stat cho thấy thời gian throttling tăng. Khi quota được điều chỉnh theo mức tải đo được, worker có thêm thời gian CPU và thông lượng cải thiện.

Bài học: CPU quota có thể giới hạn workload ngay cả khi tổng CPU host chưa bận. Cần phân biệt quota cứng với weight tương đối và quan sát số liệu throttling.

### Tình huống 2: ứng dụng bị OOM trong container

Một ứng dụng Java chạy trên host còn nhiều RAM nhưng container liên tục bị kết thúc. memory.events ghi nhận sự kiện max hoặc oom_kill. Giới hạn memory.max thấp hơn nhu cầu thực tế của heap cộng với native memory, thread stack và các vùng bộ nhớ khác.

Cách xử lý là đo tổng bộ nhớ thực tế, tính cả heap và native memory, rồi điều chỉnh giới hạn container và cấu hình runtime ứng dụng. Chỉ tăng heap đến sát memory.max có thể làm tình trạng OOM nghiêm trọng hơn.

### Tình huống 3: rootless container không truy cập được tài nguyên host

Một tiến trình có UID 0 bên trong user namespace nhưng không thể thay đổi cấu hình mạng hoặc đọc một tệp host. Đây có thể là hành vi đúng: UID 0 trong namespace được ánh xạ sang UID không đặc quyền ở host và không có capability cần thiết trong user namespace đó.

Cần xác định thao tác nào thực sự cần thiết, cấp quyền tối thiểu hoặc dùng một dịch vụ host chuyên trách. Không nên giải quyết bằng cách mặc định chuyển container sang privileged.

## 10. Bài thực hành đọc namespace và cgroup

Bài thực hành sau dùng một container thử nghiệm để quan sát hai cơ chế. Cần có Docker Engine trên Linux và quyền chạy lệnh Docker. Các tùy chọn hoặc đường dẫn cgroup có thể khác trên Docker Desktop vì container Linux có thể chạy bên trong một VM Linux.

### Bước 1: chạy container có giới hạn

~~~bash
docker run -d \
  --name ns-cgroup-lab \
  --hostname lab-container \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  alpine:3.20 \
  sleep 600
~~~

Image Alpine có thể được tải từ registry nếu chưa có trên máy. Tiến trình sleep giữ container chạy để có thể quan sát.

### Bước 2: so sánh góc nhìn bên trong và bên ngoài

~~~bash
docker exec ns-cgroup-lab hostname
docker exec ns-cgroup-lab sh -c 'readlink /proc/self/ns/pid; readlink /proc/self/ns/net; readlink /proc/self/ns/mnt'
docker inspect --format '{{.State.Pid}}' ns-cgroup-lab
~~~

Lệnh inspect trả PID của tiến trình container theo góc nhìn host. Có thể dùng PID đó để so sánh namespace trên host:

~~~bash
sudo ls -l /proc/12345/ns
sudo cat /proc/12345/cgroup
~~~

Thay 12345 bằng PID thực tế vừa lấy. Không nên sao chép PID minh họa nếu nó không khớp với máy đang thực hành.

### Bước 3: quan sát tài nguyên

~~~bash
docker stats ns-cgroup-lab
docker inspect ns-cgroup-lab
~~~

docker stats hiển thị mức CPU, memory và I/O tổng hợp. docker inspect cho biết cấu hình giới hạn mà Docker lưu cho container. Nếu host sử dụng cgroups v2, có thể đọc các file controller tại cgroup path tương ứng, chẳng hạn cpu.max, cpu.stat, memory.current, memory.max, memory.events và pids.current.

### Bước 4: kết thúc bài thực hành

~~~bash
docker stop ns-cgroup-lab
docker rm ns-cgroup-lab
~~~

Container thử nghiệm kết thúc và được xóa. Vì không tạo volume cho bài thực hành, không có dữ liệu bền vững nào được lưu lại.

## 11. Checklist thiết kế container với namespaces và cgroups

Trước khi đưa workload vào production, hãy xác định:

1. **PID:** container có cần PID namespace riêng không? Tiến trình chính xử lý tín hiệu dừng và thu hồi tiến trình con như thế nào?
2. **Network:** container cần interface, port, route và DNS nào? Có lý do cụ thể để chia sẻ network namespace với host không?
3. **Mount:** root filesystem có read-only được không? Volume nào cần gắn, quyền truy cập và mount propagation được cấu hình ra sao?
4. **User:** tiến trình có thể chạy bằng user không phải root không? Có thể dùng user namespace hoặc rootless mode không?
5. **IPC và UTS:** có cần chia sẻ IPC hoặc hostname với workload khác không?
6. **Cgroup:** đã đặt giới hạn CPU, memory, pids và I/O dựa trên số liệu tải chưa?
7. **Quan sát:** có thu thập cpu.stat, memory.events, pids.events và log ứng dụng để chẩn đoán không?
8. **Bảo mật:** capabilities, seccomp, SELinux/AppArmor, thiết bị và đường dẫn host đã được giới hạn chưa?
9. **Vòng đời:** runtime hoặc systemd có quản lý cgroup đúng cách khi restart, stop và xóa container không?

Thiết lập giới hạn nên phản ánh nhu cầu thực tế. Giới hạn quá chặt làm giảm thông lượng hoặc gây OOM; giới hạn quá rộng khiến một workload lỗi có thể ảnh hưởng đến các workload khác trên cùng host.

## 12. Kết luận

Namespaces và cgroups là hai cơ chế bổ sung cho nhau trong Linux container. Namespaces tạo góc nhìn riêng đối với PID, network, mount, UTS, IPC, user và một số tài nguyên khác. Cgroups nhóm tiến trình để đo lường, phân bổ và giới hạn CPU, memory, I/O và số lượng task.

Khi runtime tạo container, nó kết hợp các namespace cần thiết, chuẩn bị filesystem, đưa tiến trình vào cgroup phù hợp và áp dụng các chính sách quyền, system call cùng kiểm soát truy cập. Các tiến trình vẫn chạy trên kernel host dùng chung; mức cô lập và an toàn phụ thuộc vào cấu hình tổng thể.

Nếu container không nhìn thấy một tài nguyên, hãy kiểm tra namespace tương ứng. Nếu container dùng quá nhiều CPU, bộ nhớ, I/O hoặc tạo quá nhiều tiến trình, hãy kiểm tra cgroup controller tương ứng. Phân biệt đúng hai nhóm cơ chế giúp đọc cấu hình container, chẩn đoán sự cố và thiết kế giới hạn tài nguyên có căn cứ.
