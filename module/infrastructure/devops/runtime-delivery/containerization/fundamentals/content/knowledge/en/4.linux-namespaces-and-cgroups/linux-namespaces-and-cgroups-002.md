# PID namespace và sự khác nhau giữa PID trong container với trên host

Một tiến trình Linux có thể mang PID khác nhau khi được quan sát từ các PID namespace khác nhau. Vì vậy, cùng một ứng dụng có thể nhìn thấy mình là PID `1` bên trong container, trong khi hệ điều hành host nhìn thấy tiến trình đó với PID `28471`. Đây là hành vi bình thường của Linux PID namespace, cơ chế tạo không gian định danh tiến trình riêng cho từng nhóm tiến trình.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng bằng image, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. PID namespace là một phần quan trọng của ranh giới cô lập: nó kiểm soát cách tiến trình được đánh số, nhìn thấy và quản lý trong cây tiến trình. Hiểu được ánh xạ PID giúp đọc đúng kết quả `ps`, `docker top`, `docker inspect` và chẩn đoán các vấn đề liên quan đến tiến trình trong container.

## 1. PID là gì và PID namespace giải quyết vấn đề nào?

PID (Process Identifier) là số định danh mà kernel cấp cho một tiến trình trong một PID namespace. Các công cụ như `ps`, `top`, `kill` và nhiều giao diện trong `/proc` dùng PID để tham chiếu đến tiến trình.

Nếu mọi container đều dùng chung một không gian PID với host, tiến trình trong container có thể nhìn thấy danh sách tiến trình của host và các container khác. Các ứng dụng cũng phải dùng chung một vùng số PID. Điều này làm giảm mức cô lập và có thể gây xung đột khi phần mềm giả định tiến trình chính của nó có PID `1`.

PID namespace cho phép kernel duy trì một góc nhìn riêng về cây tiến trình và các PID. Mỗi namespace có không gian đánh số riêng, bắt đầu từ PID `1`. Một tiến trình thuộc namespace con vẫn là một tiến trình của cùng Linux kernel; kernel chỉ cung cấp cho nó một PID khác khi quan sát từ namespace khác nhau.

```mermaid
flowchart TB
    H[PID namespace của host] --> C[PID namespace của container]
    C --> P1[Container PID 1<br/>ứng dụng chính]
    C --> P2[Container PID 2<br/>worker]
    H --> O[Tiến trình khác trên host]
    H --> V[Host thấy ứng dụng chính<br/>PID 28471]
```

PID `28471` trong sơ đồ chỉ là ví dụ minh họa. PID thực tế do kernel cấp và có thể thay đổi mỗi lần container được tạo.

## 2. Một tiến trình có thể có nhiều PID

PID namespace được tổ chức theo quan hệ cha-con. Namespace ban đầu của hệ thống thường được gọi là PID namespace ban đầu (initial PID namespace). Khi tạo một PID namespace con, các tiến trình bên trong namespace đó nhận PID riêng, đồng thời vẫn có PID tương ứng trong các namespace tổ tiên.

Một tiến trình trong namespace con có một định danh trong namespace của chính nó và một định danh trong mỗi namespace tổ tiên. Vì vậy, cùng một tiến trình có thể có:

- PID `28471` khi được nhìn từ PID namespace của host.
- PID `1` khi được nhìn từ PID namespace của container.

Ví dụ sau mô tả cùng một tiến trình qua hai góc nhìn:

| Góc nhìn | PID | Ý nghĩa |
|---|---:|---|
| Bên trong container | `1` | Tiến trình đầu tiên của PID namespace container |
| Trên host Linux | `28471` | PID của tiến trình đó trong PID namespace ban đầu |

PID ở mỗi namespace được cấp và quản lý độc lập. PID `1` của container không có nghĩa host cũng đang có một tiến trình PID `1` mới. PID `1` của host vẫn là tiến trình init của hệ thống, thường là `systemd` trên nhiều bản phân phối Linux hiện đại.

### 2.1. Namespace lồng nhau

PID namespace có thể lồng nhiều tầng. Ví dụ, một tiến trình có thể nằm trong namespace con A, và namespace A lại nằm trong namespace con B của host. Tiến trình đó có PID riêng trong cả ba tầng. Mỗi namespace chỉ hiển thị các tiến trình thuộc namespace đó và các namespace con của nó theo quy tắc phân cấp.

```mermaid
flowchart TD
    H[Host PID namespace<br/>PID 28471] --> A[Container A PID namespace<br/>PID 12]
    A --> B[PID namespace lồng bên trong<br/>PID 1]
    B --> W[Tiến trình worker]
```

Trong ví dụ, tiến trình worker có thể được nhìn thấy với PID `28471` từ host, PID `12` từ namespace A và PID `1` từ namespace B. Một tiến trình ở namespace con không thể nhìn ngược lên để liệt kê tiến trình thuộc namespace cha thông qua góc nhìn PID của nó.

### 2.2. PID và PPID cũng phụ thuộc góc nhìn

PPID (Parent Process ID) là PID của tiến trình cha. Vì PID được ánh xạ theo namespace, giá trị PPID hiển thị cũng phụ thuộc góc nhìn. Một tiến trình có thể có PID cha khác nhau khi quan sát từ host và từ container.

Nếu tiến trình cha nằm ngoài PID namespace của tiến trình con, quan hệ cha-con vẫn tồn tại trong kernel, nhưng trong namespace con, PPID có thể hiển thị là `0` vì tiến trình cha không có định danh nhìn thấy được ở namespace đó. Khi tiến trình cha kết thúc, kernel sẽ chuyển tiến trình mồ côi cho tiến trình init hoặc một child subreaper phù hợp trong namespace.

## 3. Phạm vi nhìn thấy và quyền điều khiển tiến trình

PID namespace ảnh hưởng đến danh sách tiến trình mà một tiến trình có thể quan sát. Khi `/proc` được mount phù hợp với PID namespace của container, các công cụ như `ps` và `top` bên trong container chỉ hiển thị các tiến trình thuộc góc nhìn namespace đó.

Một tiến trình ở PID namespace con:

- Nhìn thấy tiến trình thuộc namespace của nó và các namespace con theo quy tắc phân cấp.
- Không thể liệt kê tiến trình chỉ thuộc namespace cha hoặc namespace ngang hàng thông qua PID view của nó.
- Không thể dùng PID trong namespace con để trực tiếp tham chiếu một tiến trình chỉ tồn tại trong namespace cha.
- Có thể quản lý tiến trình trong phạm vi nhìn thấy nếu các kiểm tra quyền và chính sách bảo mật khác cho phép.

Tiến trình ở namespace cha có thể nhìn thấy tiến trình thuộc namespace con. Khả năng gửi tín hiệu hoặc tác động đến tiến trình vẫn chịu các quy tắc quyền của Linux, capability, user namespace và các cơ chế bảo mật khác. PID namespace tạo ra ranh giới định danh và khả năng nhìn thấy; nó không tự thay thế toàn bộ cơ chế phân quyền.

Kernel cung cấp giao diện namespace qua `/proc/<pid>/ns/pid`. Đây là một symbolic link đến đối tượng PID namespace. Có thể so sánh các đường dẫn này để xác định hai tiến trình có thuộc cùng PID namespace hay không: cùng đối tượng namespace sẽ có cùng định danh inode trong biểu diễn của kernel.

## 4. PID 1 bên trong container có vai trò đặc biệt

Khi một PID namespace mới được tạo, tiến trình đầu tiên được tạo trong namespace đó nhận PID `1`. Trong container, tiến trình PID `1` thường là lệnh `ENTRYPOINT` hoặc `CMD` của image, hoặc một chương trình init nhỏ do runtime khởi chạy.

PID `1` có trách nhiệm quan trọng:

1. **Làm tiến trình gốc của namespace:** các tiến trình khác trong namespace được tạo từ nó hoặc từ cây tiến trình phát sinh bên dưới.
2. **Thu nhận tiến trình mồ côi:** khi tiến trình cha kết thúc, tiến trình con mồ côi được chuyển cho init của namespace hoặc child subreaper phù hợp.
3. **Thu hồi tiến trình zombie:** init cần gọi `wait()` hoặc các biến thể phù hợp để thu hồi trạng thái của tiến trình con đã kết thúc.
4. **Xử lý tín hiệu dừng:** PID `1` có một số quy tắc xử lý tín hiệu đặc biệt của kernel, nên ứng dụng chạy trực tiếp ở PID `1` cần xử lý tín hiệu dừng một cách chủ động.

### 4.1. Vì sao ứng dụng chạy ở PID 1 cần xử lý tín hiệu?

Tiến trình init của một PID namespace có hành vi đặc biệt đối với tín hiệu có hành động mặc định. Một số tín hiệu không làm tiến trình PID `1` kết thúc theo hành động mặc định như đối với tiến trình thông thường, trừ những trường hợp đặc biệt như `SIGKILL` và `SIGSTOP`. Do đó, ứng dụng chạy trực tiếp ở PID `1` nên cài đặt handler cho tín hiệu mà nó cần xử lý, đặc biệt là tín hiệu dừng.

Khi người vận hành chạy:

```bash
docker stop web
```

Docker gửi tín hiệu dừng (mặc định là `SIGTERM`, trừ khi cấu hình stop signal khác) đến tiến trình chính của container. Nếu tiến trình PID `1` không xử lý tín hiệu phù hợp, container có thể tiếp tục chạy cho đến hết thời gian chờ; sau đó Engine gửi `SIGKILL` để kết thúc container.

Vì vậy, ứng dụng nên xử lý `SIGTERM`, dừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy một cách có kiểm soát, đóng kết nối và thoát. Nếu ứng dụng được bọc bởi shell script, script cần chuyển tiếp tín hiệu đúng cách.

### 4.2. Dùng exec form để tiến trình ứng dụng nhận tín hiệu

Trong Dockerfile, exec form giúp tiến trình ứng dụng trở thành tiến trình chính thay vì chạy bên dưới một shell wrapper không chuyển tiếp tín hiệu:

```dockerfile
FROM alpine:3.20
COPY server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Với shell form, ví dụ:

```dockerfile
ENTRYPOINT /usr/local/bin/server
```

Docker thường chạy lệnh qua `/bin/sh -c`. Khi đó shell có thể trở thành PID `1`; nếu script không `exec` ứng dụng hoặc không chuyển tiếp tín hiệu, ứng dụng có thể không nhận tín hiệu dừng như mong muốn.

Nếu container cần quản lý nhiều tiến trình con, có thể dùng init nhỏ:

```bash
docker run --init --name web my-web-image
```

Tùy chọn `--init` yêu cầu Docker chạy một init process nhỏ làm PID `1`. Init này chuyển tiếp tín hiệu và thu hồi tiến trình con đã kết thúc, trong khi ứng dụng chính chạy ở PID tiếp theo, thường là PID `2`. Ứng dụng vẫn nên xử lý tín hiệu dừng đúng cách.

### 4.3. Điều gì xảy ra khi PID 1 kết thúc?

Nếu tiến trình init của PID namespace kết thúc, kernel gửi `SIGKILL` đến các tiến trình còn lại trong namespace. Namespace đó không thể tiếp tục tạo tiến trình mới. Trong Docker, khi tiến trình chính kết thúc, container chuyển sang trạng thái đã dừng; Engine và runtime thu dọn các tài nguyên liên quan theo vòng đời container.

## 5. PID namespace được tạo và sử dụng như thế nào?

Linux cung cấp các system call để tạo hoặc tham gia namespace. Khi tạo PID namespace, các tiến trình con mới sẽ được đặt trong namespace mới. Hai cơ chế thường gặp ở cấp kernel là:

- `clone()` với cờ `CLONE_NEWPID`: tạo tiến trình con trong PID namespace mới.
- `unshare()` với cờ `CLONE_NEWPID`: tạo PID namespace mới cho các tiến trình con tiếp theo của tiến trình gọi; bản thân tiến trình hiện tại vẫn ở namespace cũ.

Tiến trình có thể tham gia một PID namespace khác bằng `setns()`, nhưng việc thay đổi PID namespace áp dụng cho các tiến trình con được tạo sau đó; PID của tiến trình đang gọi không thay đổi giữa chừng.

Container runtime phối hợp tạo namespace trước khi khởi chạy tiến trình container. Runtime cũng chuẩn bị filesystem, mount một phiên bản `/proc` phản ánh đúng PID namespace và thiết lập các cơ chế cô lập khác như mount, network, user namespace và cgroups.

Docker thường tạo PID namespace riêng cho mỗi container. Có hai cấu hình chia sẻ PID namespace cần biết:

| Cấu hình | Hành vi |
|---|---|
| Mặc định | Container có PID namespace riêng |
| `--pid=host` | Container dùng PID namespace của host Engine |
| `--pid=container:<name-or-id>` | Container dùng chung PID namespace với container được chỉ định |

Ví dụ chạy container chia sẻ PID namespace với host trên Linux:

```bash
docker run --rm --pid=host alpine ps
```

Container có thể nhìn thấy cây tiến trình của host Engine. Cấu hình này có thể hữu ích cho công cụ giám sát hoặc chẩn đoán hệ thống, nhưng làm giảm mức cô lập và cần được cấp quyền phù hợp.

Ví dụ hai container chia sẻ PID namespace:

```bash
docker run -d --name app alpine sleep 600
docker run --rm --pid=container:app alpine ps -ef
```

Container thứ hai nhìn thấy tiến trình của container `app` vì hai container dùng chung PID namespace. Khi chia sẻ PID namespace, các container có thể quan sát và tương tác với tiến trình của nhau theo quyền kernel và các chính sách bảo mật đang áp dụng.

Trên Docker Desktop, `--pid=host` đề cập đến PID namespace của môi trường Linux backend chạy Engine. PID đó không nhất thiết là PID của tiến trình tương ứng trên Windows hoặc macOS host.

## 6. Quan sát PID từ bên trong container và từ host

Thực hành là cách dễ nhất để thấy cùng một tiến trình có hai PID khác nhau. Ví dụ dưới đây tạo container chạy lệnh `sleep` trong nền:

```bash
docker run -d --name pid-demo alpine sleep 600
```

### 6.1. Xem PID bên trong container

Chạy:

```bash
docker exec pid-demo ps -o pid,ppid,comm
```

Kết quả minh họa:

```text
PID   PPID  COMMAND
1     0     sleep
```

Lệnh `sleep` là tiến trình đầu tiên của PID namespace container nên có PID `1`. Giá trị PPID `0` thể hiện tiến trình cha của nó không có PID nhìn thấy trong namespace này.

Có thể kiểm tra thông tin tiến trình PID `1` qua procfs:

```bash
docker exec pid-demo sh -c 'cat /proc/1/status | grep -E "^(Name|Pid|PPid|NSpid):"'
```

Các trường `Pid`, `PPid` và `NSpid` giúp quan sát định danh tiến trình. Chi tiết hiển thị của `NSpid` phụ thuộc góc nhìn procfs và kernel.

### 6.2. Lấy PID mà host nhìn thấy

Trên Linux host, lấy PID của tiến trình init container:

```bash
host_pid="$(docker inspect --format '{{.State.Pid}}' pid-demo)"
echo "$host_pid"
```

Trường `.State.Pid` trong kết quả inspect của Docker Engine trên Linux là PID của tiến trình container init khi nhìn từ host. Ví dụ kết quả có thể là `28471`.

Xem tiến trình đó từ host:

```bash
ps -o pid,ppid,comm -p "$host_pid"
docker top pid-demo -eo pid,ppid,comm
```

Kết quả minh họa:

```text
PID     PPID    COMMAND
28471   28390   sleep
```

Trong container, tiến trình `sleep` có PID `1`; trên host, cùng tiến trình có PID `28471`. `docker top` hiển thị tiến trình theo góc nhìn host của Engine đang quản lý container.

### 6.3. Xem ánh xạ PID qua NSpid

Trên Linux host, đọc file status của tiến trình:

```bash
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$host_pid/status"
```

Trên kernel Linux hiện đại, trường `NSpid` liệt kê các PID của tiến trình theo các tầng PID namespace trong cây namespace. Ví dụ minh họa khi quan sát từ host:

```text
Name:   sleep
Pid:    28471
PPid:   28390
NSpid:  28471  1
```

Ở ví dụ này, tiến trình có PID `28471` trong PID namespace của host và PID `1` trong PID namespace của container. `NSpid` rất hữu ích khi một tiến trình nằm trong nhiều PID namespace lồng nhau.

### 6.4. So sánh định danh PID namespace

Trên Linux host, có thể xem namespace của tiến trình container và namespace của shell hiện tại:

```bash
readlink "/proc/$host_pid/ns/pid"
readlink /proc/self/ns/pid
```

Hai đường dẫn thường hiển thị dạng `pid:[402653xxxx]`. Nếu hai tiến trình thuộc cùng PID namespace, định danh namespace sẽ giống nhau. Nếu khác, số inode trong symbolic link thường khác nhau.

Có thể liệt kê PID namespace trên hệ thống bằng:

```bash
lsns -t pid
```

Hoặc lọc theo tiến trình:

```bash
lsns -t pid -p "$host_pid"
```

Các lệnh này cần chạy trên Linux host có công cụ `util-linux` phù hợp. Trong Docker Desktop, đường dẫn `/proc` và PID mà Docker Engine trả về thuộc Linux backend; việc kiểm tra trực tiếp từ hệ điều hành host có thể không áp dụng.

Sau khi thực hành, xóa container thử nghiệm:

```bash
docker rm -f pid-demo
```

## 7. PID namespace và cgroups giải quyết hai vấn đề khác nhau

PID namespace và cgroups thường được dùng cùng nhau trong container nhưng có mục đích riêng:

| Cơ chế | Câu hỏi chính | Ví dụ |
|---|---|---|
| PID namespace | Tiến trình được nhìn thấy và đánh số như thế nào? | Container nhìn thấy tiến trình chính là PID `1` |
| cgroups | Nhóm tiến trình được dùng tối đa bao nhiêu tài nguyên? | Giới hạn CPU, memory hoặc số lượng task |

PID namespace cô lập góc nhìn về tiến trình và không gian PID. cgroups theo dõi, phân nhóm và áp dụng giới hạn tài nguyên cho các tiến trình. Controller `pids` của cgroups có thể giới hạn số lượng task mà một cgroup được phép tạo.

Ví dụ, giới hạn số process/task của container:

```bash
docker run --rm --pids-limit 100 alpine sh -c 'sleep 300 & wait'
```

Tùy phiên bản Engine và cấu hình cgroup của host, giới hạn này được thực thi qua pids controller. Nó giới hạn số lượng task, không quyết định PID của tiến trình bắt đầu từ số nào và cũng không thay thế PID namespace.

Tương tự, giới hạn bộ nhớ hoặc CPU được cấu hình bằng các tùy chọn như `--memory` và `--cpus`. Một container có PID namespace riêng vẫn có thể tiêu thụ nhiều CPU hoặc bộ nhớ nếu không có giới hạn tài nguyên phù hợp.

## 8. PID namespace không phải máy ảo

Container và máy ảo có thể đều tạo ra môi trường mà ứng dụng nhìn thấy một cây tiến trình riêng, nhưng cơ chế nền tảng khác nhau.

| Đặc điểm | Container với PID namespace | Máy ảo |
|---|---|---|
| Kernel | Dùng chung kernel của host Linux | Có kernel riêng trong guest OS |
| PID | PID được ánh xạ theo namespace trên cùng kernel | PID thuộc hệ điều hành guest; host hypervisor không dùng cùng PID space |
| Cô lập tiến trình | Dựa vào namespaces, cgroups và cơ chế bảo mật kernel | Dựa vào ranh giới máy ảo và cơ chế hypervisor, cùng các lớp bảo mật bên trong guest |
| Khởi động | Tạo namespace và tiến trình trên kernel đang chạy | Khởi động một hệ điều hành guest |
| Chi phí vận hành | Thường nhẹ hơn vì không cần kernel guest riêng | Thường cần thêm tài nguyên cho guest OS và kernel |

PID namespace không tạo một kernel mới. Nó chỉ thay đổi góc nhìn và định danh tiến trình trên cùng kernel Linux. Vì vậy, lỗi kernel hoặc cấu hình bảo mật của host có thể ảnh hưởng đến nhiều container cùng lúc.

## 9. Lưu ý bảo mật và vận hành

PID namespace bổ sung một lớp cô lập hữu ích, nhưng mức bảo vệ cuối cùng phụ thuộc vào toàn bộ cấu hình container và host.

- Tránh dùng `--pid=host` nếu ứng dụng không cần quan sát cây tiến trình của host.
- Cẩn trọng khi chia sẻ PID namespace giữa các container vì tiến trình trong các container có thể quan sát và tương tác với nhau theo quyền được cấp.
- Không mount `/proc` từ host vào container theo cách làm lộ góc nhìn tiến trình của host ngoài nhu cầu đã được đánh giá.
- Kết hợp PID namespace với user namespace, capability tối thiểu, seccomp, AppArmor hoặc SELinux và cgroups phù hợp.
- Đảm bảo tiến trình PID `1` xử lý tín hiệu dừng và thu hồi tiến trình con; dùng `--init` khi ứng dụng cần một init process nhỏ.
- Dùng `docker top`, `docker inspect` và `/proc/<pid>/status` để đối chiếu góc nhìn host/container khi chẩn đoán.
- Nhớ rằng PID host có thể thay đổi sau khi container được tạo lại; không lưu PID tạm thời làm định danh lâu dài cho container.

PID namespace cũng không che giấu các thông tin mà ứng dụng được cấp quyền truy cập qua bind mount, socket, thiết bị hoặc các giao diện host khác. Việc cấu hình mount và quyền truy cập cần được xem xét cùng với namespace.

## 10. Ghi nhớ

- PID là định danh tiến trình trong một PID namespace; cùng một tiến trình có thể có PID khác nhau ở host và container.
- PID namespace được tổ chức theo cây cha-con; tiến trình trong namespace con có PID tương ứng trong các namespace tổ tiên.
- Bên trong container, tiến trình chính thường có PID `1`; host nhìn thấy tiến trình đó bằng một PID khác.
- PID `1` có trách nhiệm xử lý tín hiệu và thu hồi tiến trình con; nếu nó kết thúc, kernel kết thúc các tiến trình còn lại trong namespace.
- `/proc`, `NSpid`, `docker top`, `docker inspect` và `/proc/<pid>/ns/pid` giúp quan sát và đối chiếu PID.
- `--pid=host` và `--pid=container:<name-or-id>` thay đổi cách container chia sẻ PID namespace.
- PID namespace điều khiển góc nhìn tiến trình; cgroups điều khiển và giới hạn tài nguyên.
- Container vẫn dùng chung kernel Linux với host, vì vậy PID namespace không tương đương một máy ảo.

Khi phân biệt được PID trong container với PID trên host, người vận hành có thể đọc đúng cây tiến trình, gửi tín hiệu đến đúng đối tượng và xác định ranh giới cô lập đang được áp dụng cho container.
