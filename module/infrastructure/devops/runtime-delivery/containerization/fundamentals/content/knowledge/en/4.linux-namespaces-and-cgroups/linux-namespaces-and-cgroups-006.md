# IPC namespace và cô lập tài nguyên giao tiếp liên tiến trình

Trong chương **Cơ chế cô lập bằng Linux namespaces và cgroups**, bài học này giải thích cách IPC namespace cô lập các tài nguyên giao tiếp liên tiến trình trên Linux. Nội dung tập trung vào những loại IPC nằm trong phạm vi namespace, cách Linux quản lý các đối tượng System V IPC và POSIX message queue, cách kiểm tra namespace, cũng như cách chia sẻ IPC có chủ đích giữa các container.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Khi thực hành xây dựng, phân phối và chạy image, người học cần hiểu rằng mỗi container có thể có không gian IPC riêng, dùng chung không gian IPC với container khác hoặc tham gia IPC namespace của môi trường Linux host. Quyết định này ảnh hưởng đến khả năng nhìn thấy đối tượng IPC, tính tương thích của ứng dụng, giới hạn tài nguyên và bề mặt bảo mật.

## 1. IPC là gì?

IPC (Inter-Process Communication) là nhóm cơ chế cho phép các tiến trình trao đổi dữ liệu và phối hợp hoạt động. Một ứng dụng có thể dùng IPC để truyền thông điệp, chia sẻ vùng nhớ, đồng bộ thao tác hoặc báo hiệu giữa các tiến trình.

Trên Linux, các cơ chế IPC thường gặp gồm:

- **Shared memory:** nhiều tiến trình ánh xạ cùng một vùng nhớ để đọc hoặc ghi dữ liệu. Đây là cách trao đổi dữ liệu nhanh khi các tiến trình cần truy cập cùng nội dung.
- **Semaphore:** đồng bộ quyền truy cập vào tài nguyên dùng chung, ví dụ bảo đảm chỉ một tiến trình ghi vào cấu trúc dữ liệu tại một thời điểm.
- **Message queue:** gửi và nhận thông điệp theo hàng đợi, giúp tiến trình trao đổi dữ liệu mà không cần cùng truy cập một vùng nhớ.
- **Pipe và FIFO:** truyền luồng byte giữa các tiến trình có quan hệ hoặc thông qua một tên file trong filesystem.
- **Socket:** trao đổi dữ liệu cục bộ hoặc qua mạng, thường dùng trong kiến trúc client/server.
- **Signal và file descriptor:** báo hiệu sự kiện hoặc chuyển giao quyền truy cập đến tài nguyên đang mở.

IPC namespace không cô lập tất cả các cơ chế trên. Nó có phạm vi cụ thể trong kernel Linux; vì vậy cần phân biệt loại tài nguyên IPC đang sử dụng trước khi dự đoán hai tiến trình ở các namespace khác nhau có thể giao tiếp với nhau hay không.

## 2. IPC namespace cô lập những gì?

IPC namespace là một Linux namespace dùng để tách các tài nguyên IPC nhất định giữa các nhóm tiến trình. Mỗi IPC namespace có tập đối tượng và định danh riêng đối với:

1. **System V shared memory:** các segment được tạo bằng `shmget()` và truy cập bằng `shmat()`.
2. **System V semaphore:** các semaphore set được tạo bằng `semget()` và thao tác bằng `semop()`.
3. **System V message queue:** các hàng đợi được tạo bằng `msgget()` và sử dụng qua `msgsnd()`/`msgrcv()`.
4. **POSIX message queue:** các hàng đợi được mở bằng `mq_open()` và thao tác bằng các API `mq_send()`/`mq_receive()`.

Những đối tượng này có không gian định danh riêng trong từng IPC namespace. Một tiến trình trong namespace A không thể tìm thấy đối tượng System V IPC chỉ tồn tại trong namespace B thông qua các định danh IPC của A. Các bảng hiển thị tương ứng trong `/proc/sysvipc` và các tham số IPC của kernel cũng được gắn với namespace phù hợp.

Sơ đồ sau mô tả hai container có IPC namespace riêng và hai container chủ động chia sẻ cùng namespace:

```mermaid
flowchart TB
    K[Linux kernel]
    K --> N1[IPC namespace A]
    K --> N2[IPC namespace B]
    N1 --> A1[Container A]
    N1 --> AOBJ[System V SHM / semaphore / queue]
    N2 --> B1[Container B]
    N2 --> BOBJ[System V SHM / semaphore / queue]

    K --> NS[IPC namespace dùng chung]
    NS --> C1[Container C]
    NS --> C2[Container D]
    NS --> SOBJ[Đối tượng IPC được chia sẻ]
```

Khi A và B có namespace riêng, các đối tượng System V IPC của chúng được quản lý riêng. Khi C và D cùng tham gia một IPC namespace, cả hai có thể tìm thấy các đối tượng IPC thuộc namespace đó, nếu quyền truy cập của đối tượng cho phép.

### 2.1. Những tài nguyên không thuộc IPC namespace

Không nên hiểu IPC namespace là một ranh giới cho mọi cách giao tiếp giữa tiến trình. Một số cơ chế phổ biến được quản lý bởi thành phần khác của kernel:

| Cơ chế | Ranh giới hoặc cơ chế quản lý chính |
|---|---|
| Pipe và anonymous pipe | File descriptor được tạo và truyền giữa tiến trình; không được tách riêng chỉ bằng IPC namespace |
| FIFO | Đối tượng filesystem; khả năng nhìn thấy phụ thuộc mount namespace và quyền truy cập đường dẫn |
| TCP/UDP socket | Network namespace quản lý network stack và socket mạng |
| Unix domain socket có đường dẫn | Filesystem và mount namespace quyết định khả năng nhìn thấy đường dẫn socket; quyền file cũng được áp dụng |
| Abstract Unix domain socket trên Linux | Network namespace quản lý không gian tên socket abstract |
| Signal | Cơ chế quản lý tiến trình và quyền của kernel; không được cô lập bằng IPC namespace |
| POSIX shared memory (`shm_open`) | Trên Linux thường được biểu diễn qua tmpfs tại `/dev/shm`; khả năng nhìn thấy phụ thuộc mount và cách mount được chia sẻ |
| Named POSIX semaphore (`sem_open`) | Trên Linux thường dùng đối tượng trong `/dev/shm`; cần xem xét mount namespace và cấu hình filesystem |

POSIX message queue thuộc IPC namespace, trong khi POSIX shared memory và named POSIX semaphore trên Linux thường được truy cập thông qua `/dev/shm`. `/dev/shm` là một mount tmpfs; container runtime thường cung cấp mount riêng cho container. Do đó, khi phân tích hai container có nhìn thấy cùng dữ liệu POSIX shared memory hay không, cần kiểm tra cả mount namespace và cách Docker/runtime thiết lập `/dev/shm`, thay vì chỉ nhìn vào IPC namespace.

## 3. Các loại System V IPC

### 3.1. Shared memory

System V shared memory cho phép nhiều tiến trình ánh xạ cùng một segment vào không gian địa chỉ của chúng. Tiến trình tạo segment bằng `shmget()`, sau đó gắn segment vào vùng nhớ của mình bằng `shmat()`. Khi hoàn tất, tiến trình có thể tháo vùng nhớ bằng `shmdt()` và điều khiển vòng đời segment bằng `shmctl()`.

Ví dụ, một tiến trình xử lý dữ liệu có thể ghi kết quả vào shared memory; một tiến trình khác trong cùng IPC namespace có thể đọc kết quả đó mà không cần gửi từng bản sao qua socket. Cách này nhanh nhưng yêu cầu thiết kế đồng bộ cẩn thận để tránh đọc dữ liệu chưa hoàn tất hoặc ghi đè dữ liệu đang được tiến trình khác sử dụng.

Các segment System V shared memory thuộc IPC namespace đã tạo ra chúng. Tiến trình trong namespace khác không thể dùng ID cục bộ để truy cập segment đó. Quyền sở hữu, user/group ID, mode bits và các kiểm tra quyền của kernel vẫn quyết định tiến trình trong cùng namespace có được phép truy cập hay không.

### 3.2. Semaphore

System V semaphore được tổ chức thành các semaphore set. Ứng dụng tạo set bằng `semget()` và thao tác bằng `semop()`. Các semaphore có thể dùng để đồng bộ tiến trình, ví dụ khóa một vùng dữ liệu dùng chung trước khi cập nhật.

Semaphore không tự động bảo vệ dữ liệu. Các tiến trình phải thống nhất giao thức sử dụng khóa, xử lý lỗi và phục hồi khi một tiến trình kết thúc bất thường. IPC namespace tách các semaphore set giữa các namespace, nhưng không thay thế thiết kế đồng bộ của ứng dụng.

### 3.3. Message queue

System V message queue cho phép tiến trình gửi thông điệp vào hàng đợi bằng `msgsnd()` và nhận thông điệp bằng `msgrcv()`. Mỗi queue có ID, quyền truy cập và giới hạn dung lượng riêng. Một tiến trình có thể gửi thông điệp rồi kết thúc; tiến trình nhận có thể đọc thông điệp sau đó nếu queue vẫn còn tồn tại và quyền truy cập phù hợp.

IPC namespace tách các queue giữa các namespace. Hai tiến trình cùng IPC namespace có thể dùng ID queue phù hợp để trao đổi thông điệp. Hai tiến trình ở hai namespace riêng không nhìn thấy cùng tập queue System V chỉ vì chúng cùng chạy trên một Linux host.

## 4. POSIX message queue và `/dev/mqueue`

POSIX message queue cung cấp API có tên như `mq_open()`, `mq_send()`, `mq_receive()` và `mq_unlink()`. Trên Linux, các queue này thuộc IPC namespace. Filesystem `mqueue` thường được mount tại `/dev/mqueue` để có thể quan sát các queue đang tồn tại.

Ví dụ kiểm tra trong một môi trường Linux có hỗ trợ POSIX message queue:

```bash
mount | grep mqueue
ls -la /dev/mqueue
```

Nếu `/dev/mqueue` chưa được mount, việc quan sát qua filesystem có thể không khả dụng dù kernel hỗ trợ POSIX message queue. Việc mount filesystem `mqueue` và việc cô lập IPC namespace là hai phần liên quan nhưng khác nhau: namespace xác định tập queue, còn mount làm lộ giao diện filesystem để truy cập và quan sát.

Các giới hạn như kích thước tối đa của một message, số lượng queue và tổng số message được điều khiển bởi các tham số IPC của kernel. Một số tham số này có phạm vi theo IPC namespace, giúp các môi trường có thể cấu hình quota IPC riêng.

## 5. IPC namespace, mount namespace và `/dev/shm`

Một nguồn nhầm lẫn phổ biến là xem `/dev/shm` như thể nó được cô lập hoàn toàn bởi IPC namespace. Trên Linux, POSIX shared memory objects được biểu diễn qua filesystem tmpfs, thường mount tại `/dev/shm`. Named POSIX semaphore cũng thường sử dụng đối tượng trong filesystem này.

Điều đó tạo ra mối quan hệ giữa các cơ chế:

- **IPC namespace** tách System V IPC và POSIX message queue.
- **Mount namespace** tạo góc nhìn mount riêng, có thể cung cấp một mount `/dev/shm` riêng cho container.
- **Filesystem permissions** và user namespace tiếp tục ảnh hưởng đến quyền đọc, ghi và ánh xạ đối tượng.

Trong Docker, mỗi container thông thường có cấu hình `/dev/shm` riêng. Có thể điều chỉnh dung lượng tmpfs này bằng `--shm-size`, ví dụ:

```bash
docker run --rm --shm-size=256m nginx:alpine
```

Tùy chọn này thay đổi dung lượng `/dev/shm` của container. Nó không phải là tùy chọn tạo IPC namespace và cũng không đặt giới hạn cho toàn bộ System V IPC. Nếu ứng dụng dùng POSIX shared memory nhiều, cần xác định rõ nhu cầu `/dev/shm`; nếu ứng dụng dùng System V shared memory, cần xem các quota IPC tương ứng.

## 6. Cách tạo, quan sát và tham gia IPC namespace

Linux cung cấp các system call và công cụ để tạo hoặc tham gia namespace:

- `clone()` với cờ `CLONE_NEWIPC` tạo tiến trình trong IPC namespace mới.
- `unshare()` với `CLONE_NEWIPC` tách tiến trình khỏi IPC namespace hiện tại và chuyển sang namespace mới.
- `setns()` cho phép một tiến trình tham gia namespace đã tồn tại thông qua file descriptor đại diện namespace, nếu đáp ứng yêu cầu quyền.

Các lệnh tiện ích thường dùng:

| Lệnh | Mục đích |
|---|---|
| `lsns -t ipc` | Liệt kê các IPC namespace mà hệ thống quan sát được |
| `readlink /proc/<PID>/ns/ipc` | Hiển thị định danh namespace IPC của tiến trình |
| `ipcs -a` | Liệt kê các đối tượng System V IPC có thể nhìn thấy trong namespace hiện tại |
| `ipcs -m` | Liệt kê System V shared memory segments |
| `ipcs -s` | Liệt kê System V semaphore sets |
| `ipcs -q` | Liệt kê System V message queues |
| `ipcrm` | Xóa đối tượng System V IPC theo ID |
| `ipcmk` | Tạo System V shared memory, semaphore set hoặc message queue |

### 6.1. So sánh namespace của hai tiến trình

Trên Linux host, có thể so sánh IPC namespace của hai tiến trình bằng cách đọc liên kết trong `/proc`:

```bash
readlink /proc/1234/ns/ipc
readlink /proc/5678/ns/ipc
```

Kết quả thường có dạng `ipc:[402653xxxx]`. Nếu hai tiến trình hiển thị cùng inode namespace, chúng đang tham chiếu cùng IPC namespace. Nếu khác inode, chúng thuộc hai IPC namespace khác nhau. Thay PID mẫu bằng PID thực tế của tiến trình cần kiểm tra.

Có thể xem namespace của tiến trình hiện tại:

```bash
readlink /proc/self/ns/ipc
lsns -t ipc
```

Quyền đọc thông tin tiến trình phụ thuộc cấu hình `/proc`, user namespace và quyền của người dùng. Trên hệ thống nhiều người dùng, một số PID có thể không hiển thị hoặc không đọc được.

### 6.2. Tạo IPC namespace mới bằng `unshare`

Lệnh sau mở một shell trong IPC namespace mới:

```bash
sudo unshare --ipc --fork sh
```

Trong shell mới, kiểm tra các đối tượng System V IPC:

```bash
ipcs -a
readlink /proc/self/ns/ipc
```

Namespace mới có tập đối tượng IPC riêng. Nếu tạo một shared memory segment hoặc message queue trong shell này, tiến trình thuộc IPC namespace ban đầu sẽ không nhìn thấy đối tượng System V tương ứng. Khi thoát shell và không còn tiến trình hay tham chiếu nào giữ namespace, kernel có thể thu hồi namespace và các đối tượng IPC thuộc về nó.

Việc tạo hoặc tham gia IPC namespace thường yêu cầu `CAP_SYS_ADMIN` trong user namespace liên quan. Trên hệ thống có user namespace, quyền và ánh xạ UID/GID cần được xem xét cùng với IPC namespace; không nên mặc định rằng mọi tiến trình có UID 0 trong container đều có quyền quản trị host.

## 7. IPC namespace trong Docker container

Docker Engine có thể tạo IPC namespace riêng cho container hoặc cấu hình nhiều container dùng chung một namespace. Các chế độ thường gặp:

| Tùy chọn `--ipc` | Ý nghĩa |
|---|---|
| `private` | Tạo IPC namespace riêng cho container; đây thường là chế độ mặc định |
| `shareable` | Tạo IPC namespace riêng nhưng cho phép container khác tham gia chia sẻ |
| `container:<name hoặc ID>` | Tham gia IPC namespace của container được chỉ định |
| `host` | Dùng IPC namespace của môi trường host chạy Docker Engine |

Sau khi build image `ipc-lab` ở phần thực hành bên dưới, có thể tạo container với IPC namespace riêng và kiểm tra các đối tượng System V IPC:

```bash
docker run --rm --ipc=private ipc-lab ipcs -a
```

Ví dụ chia sẻ IPC namespace giữa hai container:

```bash
docker run -d --name ipc-owner \
  --ipc=shareable \
  debian:bookworm-slim sleep infinity

docker run --rm \
  --ipc=container:ipc-owner \
  ipc-lab ipcs -a
```

Container thứ hai sử dụng IPC namespace của `ipc-owner`. Đây là cách phù hợp khi hai thành phần được thiết kế để trao đổi dữ liệu bằng cùng một cơ chế IPC và cần chia sẻ không gian định danh đó.

`--ipc=host` dùng IPC namespace của host mà Docker Engine đang chạy. Trên Docker Desktop, Docker Engine chạy bên trong Linux VM, do đó “host” trong ngữ cảnh này là môi trường Linux VM của Docker Desktop, không phải kernel Windows hoặc macOS. Trên Linux server cài Docker Engine trực tiếp, host thường là IPC namespace của Linux host đó.

Không nên bật `--ipc=host` chỉ để khắc phục một lỗi ứng dụng mà chưa hiểu nguyên nhân. Chế độ này làm container nhìn thấy các đối tượng IPC trong namespace host và có thể làm tăng nguy cơ xung đột tên, truy cập dữ liệu hoặc ảnh hưởng đến workload khác. Quyền truy cập từng đối tượng vẫn chịu kiểm tra permission của kernel, nhưng phạm vi nhìn thấy đã rộng hơn.

## 8. Thực hành: kiểm tra chia sẻ System V shared memory giữa hai container

Bài thực hành sau tạo một image nhỏ có công cụ `ipcmk` và `ipcs`, sau đó chứng minh hai container dùng chung IPC namespace có thể nhìn thấy cùng một System V shared memory segment.

### 8.1. Tạo image công cụ

Tạo một thư mục thực hành và lưu Dockerfile sau vào đó:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends util-linux \
    && rm -rf /var/lib/apt/lists/*
CMD ["sleep", "infinity"]
```

Build image:

```bash
docker build -t ipc-lab .
```

### 8.2. Tạo container sở hữu IPC namespace

Khởi chạy container với chế độ `shareable`:

```bash
docker run -d --name ipc-a \
  --ipc=shareable \
  ipc-lab
```

Tạo một System V shared memory segment có kích thước 4096 byte và liệt kê các segment:

```bash
docker exec ipc-a ipcmk -M 4096
docker exec ipc-a ipcs -m
```

Lệnh `ipcmk` in ra ID của segment mới. Lệnh `ipcs -m` cho thấy segment trong IPC namespace của container `ipc-a`.

### 8.3. Tham gia namespace và quan sát

Khởi chạy container thứ hai, tham gia IPC namespace của `ipc-a`:

```bash
docker run --rm \
  --ipc=container:ipc-a \
  ipc-lab ipcs -m
```

Kết quả liệt kê sẽ có segment mà `ipc-a` vừa tạo. Điều đó chứng minh hai container đang nhìn thấy cùng System V IPC namespace.

Chạy thêm một container với namespace riêng:

```bash
docker run --rm --ipc=private ipc-lab ipcs -m
```

Container này không nhìn thấy segment thuộc namespace của `ipc-a`. Kết quả có thể chỉ hiển thị header hoặc danh sách rỗng.

### 8.4. Dọn dẹp

Xóa container thử nghiệm:

```bash
docker rm -f ipc-a
```

Khi IPC namespace không còn tiến trình hoặc tham chiếu giữ lại, kernel sẽ thu hồi namespace và các đối tượng IPC thuộc về nó. Không dùng các lệnh xóa IPC trên host một cách tùy tiện vì có thể ảnh hưởng đến ứng dụng khác.

## 9. Quota IPC và vai trò của cgroups

IPC namespace cung cấp phạm vi định danh và một số tham số IPC riêng. Trên Linux, các tham số có thể quan sát trong `/proc/sys/kernel` gồm:

| Tham số | Ý nghĩa khái quát |
|---|---|
| `kernel.shmmax` | Kích thước tối đa của một System V shared memory segment |
| `kernel.shmall` | Tổng số trang bộ nhớ có thể dùng cho System V shared memory |
| `kernel.shmmni` | Số lượng System V shared memory segment tối đa |
| `kernel.msgmax` | Kích thước tối đa của một message System V |
| `kernel.msgmnb` | Dung lượng mặc định tối đa của một System V message queue |
| `kernel.msgmni` | Số lượng System V message queue tối đa |
| `kernel.sem` | Các giới hạn cấu hình cho System V semaphore |

Có thể xem các giá trị hiện tại bằng:

```bash
sysctl kernel.shmmax kernel.shmall kernel.shmmni
sysctl kernel.msgmax kernel.msgmnb kernel.msgmni
sysctl kernel.sem
```

Các tham số IPC phù hợp được quản lý theo IPC namespace, giúp một namespace có thể dùng giới hạn riêng. Tuy nhiên, điều đó không có nghĩa IPC namespace thay thế cgroups.

| Cơ chế | Trách nhiệm chính |
|---|---|
| IPC namespace | Tách tập đối tượng System V IPC và POSIX message queue; cung cấp phạm vi cho một số IPC sysctl |
| Mount namespace | Tách góc nhìn mount, ví dụ filesystem `/dev/shm` |
| cgroups | Theo dõi và giới hạn mức tiêu thụ tài nguyên như CPU, memory, PID và I/O của nhóm tiến trình |
| User namespace và permission | Ánh xạ danh tính và kiểm soát quyền truy cập đối tượng |

Ví dụ, một ứng dụng có thể tạo quá nhiều shared memory segment trong giới hạn của IPC namespace nhưng vẫn tiêu thụ bộ nhớ đáng kể. Cần theo dõi và đặt giới hạn memory bằng cgroups để quản lý tài nguyên thực tế. Ngược lại, đặt memory limit không tự tạo một IPC namespace riêng và không ngăn tiến trình nhìn thấy các đối tượng IPC trong namespace mà nó đang tham gia.

## 10. Lựa chọn mô hình IPC cho ứng dụng container

### Dùng IPC namespace riêng

Đây là lựa chọn phù hợp cho phần lớn container độc lập. Mỗi workload có tập đối tượng System V IPC riêng, giảm xung đột định danh và giới hạn khả năng quan sát tài nguyên IPC của container khác.

### Chia sẻ IPC giữa các container

Chỉ chia sẻ khi các container thực sự cần dùng chung System V IPC hoặc POSIX message queue. Ví dụ, một tiến trình tạo shared memory và semaphore để một tiến trình phụ đọc dữ liệu từ vùng nhớ đó. Các tiến trình phải thống nhất cấu trúc dữ liệu, quyền truy cập, giao thức đồng bộ và vòng đời đối tượng.

### Dùng IPC namespace của host

Chỉ cân nhắc khi ứng dụng có yêu cầu tương thích cụ thể với IPC của host và đã đánh giá tác động bảo mật. Chế độ này mở rộng phạm vi nhìn thấy của container; cần kiểm soát quyền, danh tính, đối tượng IPC và vòng đời tiến trình.

Trước khi chọn, hãy trả lời các câu hỏi:

1. Ứng dụng đang dùng System V IPC, POSIX message queue, POSIX shared memory, socket hay pipe?
2. Những tiến trình nào cần nhìn thấy cùng một đối tượng IPC?
3. Có thể dùng IPC namespace riêng và chia sẻ có chọn lọc giữa các container không?
4. `/dev/shm` có đủ dung lượng và được mount theo cách ứng dụng mong đợi không?
5. Quota IPC, memory limit và quyền truy cập đã phù hợp chưa?
6. Nếu container dùng chung IPC namespace, việc một container bị xâm nhập có thể ảnh hưởng đến tiến trình nào khác?

## 11. Lỗi thường gặp khi làm việc với IPC namespace

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Container không tìm thấy System V shared memory | Hai tiến trình thuộc IPC namespace khác nhau | So sánh `/proc/<PID>/ns/ipc`, kiểm tra `docker inspect` và chế độ `--ipc` |
| Hai container không thấy cùng message queue | Chúng dùng IPC namespace riêng hoặc queue đã bị xóa | Kiểm tra `ipcs -q`, `/dev/mqueue` và chế độ IPC của từng container |
| POSIX shared memory không nhìn thấy ở container khác | `/dev/shm` là mount riêng hoặc mount namespace khác nhau | Kiểm tra `mount`, `df -h /dev/shm`, đường dẫn và mount configuration |
| Ứng dụng báo hết dung lượng shared memory | `/dev/shm` quá nhỏ hoặc quota System V IPC đã đạt giới hạn | Phân biệt POSIX shm với System V shm; kiểm tra `--shm-size`, `df -h /dev/shm` và `sysctl kernel.shm*` |
| Không tạo được IPC namespace | Thiếu capability hoặc bị giới hạn bởi runtime/chính sách bảo mật | Kiểm tra quyền `CAP_SYS_ADMIN`, user namespace, seccomp và cấu hình runtime |
| Không xóa được IPC object | Tiến trình khác đang sử dụng hoặc thiếu quyền sở hữu/quản trị | Kiểm tra `ipcs -a`, UID/GID, mode bits và chủ sở hữu đối tượng |
| IPC object tồn tại sau khi ứng dụng kết thúc | Namespace còn tiến trình hoặc tham chiếu giữ lại; ứng dụng chưa xóa đối tượng | Kiểm tra tiến trình trong namespace, vòng đời namespace và trạng thái đối tượng IPC |

Khi debug, hãy xác định loại IPC trước, sau đó kiểm tra namespace, mount, permission và quota theo đúng cơ chế. Cách tiếp cận này tránh điều chỉnh `--shm-size` khi vấn đề thực tế nằm ở System V IPC, hoặc chuyển sang `--ipc=host` trong khi nguyên nhân chỉ là hai container đang dùng namespace riêng theo mặc định.

## 12. Kết luận

IPC namespace cô lập các đối tượng System V shared memory, semaphore, message queue và POSIX message queue giữa các nhóm tiến trình trên Linux. Nó giúp container có không gian IPC riêng, đồng thời cho phép chia sẻ IPC namespace có chủ đích khi nhiều container cần phối hợp. Các cơ chế như pipe, socket mạng, POSIX shared memory và named POSIX semaphore còn chịu ảnh hưởng bởi file descriptor, network namespace, mount namespace và filesystem.

Để vận hành container an toàn, cần chọn đúng loại IPC, xác định tiến trình nào cần chia sẻ, cấu hình namespace phù hợp, kiểm tra quyền và quota, đồng thời dùng cgroups để quản lý tài nguyên thực tế. Hiểu ranh giới giữa IPC namespace, mount namespace và cgroups giúp chẩn đoán lỗi giao tiếp chính xác và tránh mở rộng quyền chia sẻ IPC quá mức cần thiết.
