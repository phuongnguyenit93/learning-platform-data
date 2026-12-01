# Lab so sánh tiến trình, namespace và dữ liệu giữa hai container cùng image

> **Chương:** Bài thực hành tổng hợp và đánh giá năng lực nền tảng

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Lab này giúp quan sát trực tiếp điều gì được dùng chung và điều gì được cô lập khi hai container được tạo từ cùng một image.

Hai container cùng image có cùng filesystem nền ban đầu và cùng chương trình được đóng gói, nhưng mỗi container thường có process namespace, mount namespace, network namespace và writable layer riêng. Cả hai vẫn dùng chung Linux kernel của host. Nếu gắn cùng một named volume vào cả hai container, dữ liệu trong volume có thể được chia sẻ dù process và các namespace vẫn độc lập.

Bài thực hành tạo hai container từ cùng image Alpine, so sánh image ID, PID, hostname, namespace và filesystem; sau đó kiểm tra cách named volume thay đổi phạm vi chia sẻ dữ liệu. Các bước dùng Docker CLI và có thể chạy trên Linux, macOS hoặc Windows có Docker Desktop. Một số phép quan sát namespace ở host chỉ áp dụng trực tiếp khi Docker Engine chạy trên Linux host.

## 1. Mục tiêu học tập

Sau lab, người học có thể:

- Tạo hai container độc lập từ cùng một image và xác minh chúng dùng cùng image ID.
- Quan sát process list và PID namespace của từng container.
- Phân biệt PID bên trong container với PID trên host.
- So sánh các namespace như PID, mount, network, UTS và IPC.
- Giải thích vì sao hai container dùng chung kernel nhưng có góc nhìn process và filesystem riêng.
- Quan sát writable layer riêng của từng container.
- Chứng minh file trong writable layer của container A không tự xuất hiện trong container B.
- Gắn cùng một named volume vào hai container và xác minh dữ liệu được chia sẻ.
- Dọn tài nguyên lab mà không xóa nhầm dữ liệu khác.

## 2. Mô hình cần hiểu trước khi thực hành

Image là mẫu filesystem và metadata bất biến dùng để tạo container. Khi tạo container, runtime kết hợp các image layers với một writable layer riêng cho container. Container còn được cấu hình các namespace để tạo góc nhìn cô lập đối với process, network, hostname, mount và các tài nguyên liên quan.

Sơ đồ khái quát:

```mermaid
flowchart TB
    subgraph HOST["Linux host"]
      K["Linux kernel dùng chung"]
      subgraph A["Container A"]
        PA["Process tree A"]
        NA["PID / mount / net / UTS namespaces A"]
        WA["Writable layer A"]
      end
      subgraph B["Container B"]
        PB["Process tree B"]
        NB["PID / mount / net / UTS namespaces B"]
        WB["Writable layer B"]
      end
      IMG["Các image layers dùng chung làm nền"]
      VOL["Named volume dùng chung khi được mount"]
      K --- A
      K --- B
      IMG --> WA
      IMG --> WB
      A --- VOL
      B --- VOL
    end
```

Sơ đồ cho thấy hai điểm quan trọng:

1. **Cùng image không có nghĩa cùng container.** Hai container có writable layer và process tree riêng, thường có namespace riêng.
2. **Dữ liệu có thể được chia sẻ có chủ đích.** Khi cùng mount một volume hoặc bind mount, cả hai container có thể truy cập cùng vùng lưu trữ.

Container không phải máy ảo có kernel riêng. Namespace tạo góc nhìn cô lập cho process; cgroups quản lý và giới hạn tài nguyên; filesystem của container được tạo từ image layers, writable layer và các mount được cấu hình.

## 3. Chuẩn bị môi trường lab

Yêu cầu:

- Docker Engine hoặc Docker Desktop đang hoạt động.
- Có thể chạy lệnh Docker CLI.
- Quyền tạo container và named volume.
- Terminal Bash, PowerShell hoặc một terminal hỗ trợ lệnh Docker.
- Không dùng tên container hoặc volume đang thuộc workload khác.

Ví dụ dùng image Alpine:

```bash
docker pull alpine:3.20
docker image inspect --format '{{.Id}}' alpine:3.20
```

Ghi lại image ID được trả về. Cả hai container trong lab phải dùng cùng image reference và cùng image ID tại thời điểm tạo.

Tag như alpine:3.20 có thể được cập nhật theo thời gian. Đối với lab tái lập hoặc môi trường cần kiểm soát chặt, ghi lại digest image đã dùng. Lab này ưu tiên lệnh ngắn, dễ quan sát; trong môi trường release nên pin digest theo chính sách dự án.

Kiểm tra Docker daemon:

```bash
docker version
docker info
```

Nếu Docker daemon không chạy, xử lý trạng thái Engine/Desktop trước khi tiếp tục. Không cần cài công cụ bổ sung vào image cho phần quan sát cơ bản vì Alpine có các lệnh BusyBox cần thiết.

## 4. Tạo hai container từ cùng một image

Tạo hai container chạy nền, có hostname khác nhau để dễ nhận biết:

```bash
docker run -d \
  --name ns-lab-a \
  --hostname app-a \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'

docker run -d \
  --name ns-lab-b \
  --hostname app-b \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Lệnh tạo hai container có:

- Image giống nhau: alpine:3.20.
- Command khởi động giống nhau: shell lặp và gọi sleep.
- Tên container khác nhau: ns-lab-a và ns-lab-b.
- Hostname khác nhau: app-a và app-b.
- Container ID và process tree khác nhau.

Xác minh:

```bash
docker ps --filter name=ns-lab
docker inspect --format 'Name={{.Name}} ImageID={{.Image}} HostPID={{.State.Pid}} Hostname={{.Config.Hostname}}' ns-lab-a ns-lab-b
```

Trường ImageID trong kết quả inspect phải giống nhau. Trường HostPID thường khác nhau vì mỗi container có process init riêng trên host. Hostname khác nhau vì đã được đặt riêng khi tạo container.

Nếu hai container không cùng ImageID, kiểm tra tag đã được pull hoặc cập nhật giữa hai lần tạo hay chưa. Đối với bài lab, có thể dùng image ID đã ghi lại làm đầu vào tạo container để tránh tag thay đổi giữa các bước.

## 5. So sánh process bên trong hai container

Mở process list của container A:

```bash
docker exec ns-lab-a ps
```

Làm tương tự với container B:

```bash
docker exec ns-lab-b ps
```

Trong mỗi container, tiến trình khởi động chính thường có PID 1. Tuy nhiên, PID 1 của A và PID 1 của B là hai process khác nhau. Mỗi container có process tree riêng và nhìn thấy các PID trong PID namespace của chính nó.

Để quan sát rõ hơn, tạo thêm một process chỉ trong container A:

```bash
docker exec -d ns-lab-a sleep 300
```

Kiểm tra cả hai:

```bash
docker exec ns-lab-a ps
docker exec ns-lab-b ps
```

Container A sẽ thấy process sleep mới. Container B không thấy process đó trong process list của nó. Cả hai container vẫn chạy cùng image; khác biệt đến từ process tree và PID namespace.

Process chạy bằng docker exec cũng thuộc các namespace của container được chỉ định. Nó không tạo một container mới và không thay đổi image.

### 5.1. PID bên trong container và PID trên host

Linux host có góc nhìn PID namespace bên ngoài. PID của tiến trình init container trên host thường khác PID mà container nhìn thấy bên trong.

Lấy PID host:

```bash
docker inspect --format '{{.State.Pid}}' ns-lab-a
docker inspect --format '{{.State.Pid}}' ns-lab-b
```

Trên Linux host, có thể gán vào biến và xem process:

```bash
PID_A=$(docker inspect --format '{{.State.Pid}}' ns-lab-a)
PID_B=$(docker inspect --format '{{.State.Pid}}' ns-lab-b)

ps -o pid,ppid,comm -p "$PID_A","$PID_B"
```

PID trả về từ inspect là PID host của process init container trong môi trường Docker Engine. Trong container, process init thường thấy mình là PID 1. Trên host, process đó có PID riêng trong PID namespace của host.

Có thể dùng docker top để xem process của container từ Docker daemon:

```bash
docker top ns-lab-a
docker top ns-lab-b
```

Kết quả docker top thường hiển thị PID theo góc nhìn host của daemon. Các cột và định dạng có thể phụ thuộc hệ điều hành.

Trên Docker Desktop, daemon chạy trong Linux VM. PID lấy từ inspect thuộc môi trường Linux VM, không nhất thiết là PID có thể tra trực tiếp trong Windows host. Khi đó dùng docker exec, docker top và quan sát namespace bên trong container để so sánh.

## 6. Quan sát PID namespace

Namespace là cơ chế của Linux kernel tạo góc nhìn cô lập cho một nhóm process. PID namespace kiểm soát PID mà process nhìn thấy và cách process được tổ chức trong cây process.

Chạy trong A:

```bash
docker exec ns-lab-a sh -c 'readlink /proc/1/ns/pid; cat /proc/1/status | grep NSpid'
```

Chạy trong B:

```bash
docker exec ns-lab-b sh -c 'readlink /proc/1/ns/pid; cat /proc/1/status | grep NSpid'
```

Đầu ra readlink thường có dạng:

```text
pid:[402653xxxx]
```

Số inode namespace trong hai container thường khác nhau, biểu thị hai PID namespace riêng. Giá trị cụ thể phụ thuộc host và lần chạy, không nên so sánh với ví dụ cố định.

NSpid trong /proc cung cấp thông tin PID qua các cấp namespace nếu kernel và vị trí procfs hiển thị trường này. Trên host, dòng này có thể thể hiện nhiều cấp PID; bên trong container, góc nhìn thường chỉ hiển thị PID thuộc namespace hiện tại.

### 6.1. Vì sao PID 1 đặc biệt?

Process đầu tiên trong PID namespace có vai trò init của namespace. Nó có trách nhiệm xử lý tín hiệu và thu gom process con đã kết thúc (reap zombie). Nếu ứng dụng chính không xử lý đúng vai trò này, container có thể để lại zombie process hoặc phản ứng không như mong muốn khi nhận SIGTERM.

Trong lab, command shell khởi động giữ container chạy. Ở ứng dụng thực tế, nên chọn entrypoint và init process phù hợp, đồng thời bảo đảm ứng dụng xử lý tín hiệu dừng đúng cách.

### 6.2. PID namespace không tạo kernel riêng

Hai container có PID namespace khác nhau nhưng cùng dùng kernel Linux của host. Kernel quản lý tất cả process; namespace điều chỉnh cách từng process nhìn thấy PID và process tree.

Vì vậy:

- Host hoặc tiến trình có quyền phù hợp có thể quan sát process của nhiều container.
- Container A không mặc định thấy process của B qua process list thông thường.
- Container có thể chia sẻ PID namespace nếu được cấu hình rõ ràng.
- Quyền truy cập /proc và capability vẫn ảnh hưởng khả năng quan sát process.

## 7. So sánh các namespace khác

Ngoài PID namespace, Docker có thể tạo các namespace khác cho container. Kiểm tra từ trong A:

```bash
docker exec ns-lab-a sh -c '
for ns in pid mnt net uts ipc cgroup; do
  if [ -e "/proc/1/ns/$ns" ]; then
    printf "%s: " "$ns"
    readlink "/proc/1/ns/$ns"
  fi
done'
```

Kiểm tra tương tự trong B:

```bash
docker exec ns-lab-b sh -c '
for ns in pid mnt net uts ipc cgroup; do
  if [ -e "/proc/1/ns/$ns" ]; then
    printf "%s: " "$ns"
    readlink "/proc/1/ns/$ns"
  fi
done'
```

Các loại namespace thường gặp:

| Namespace | Tài nguyên được cô lập | Điều quan sát trong lab |
|---|---|---|
| PID | Process ID và process tree | PID 1 và process list riêng |
| Mount | Mount table và filesystem view | Namespace inode khác; root filesystem của container |
| Network | Network interface, route, socket namespace | Namespace inode và cấu hình mạng khác |
| UTS | Hostname và domain name | app-a so với app-b |
| IPC | System V IPC và POSIX message queue namespace | Namespace inode khác |
| Cgroup | Góc nhìn hierarchy cgroup | Namespace inode nếu kernel hỗ trợ |
| User | UID/GID mapping và quyền user namespace | Phụ thuộc cấu hình daemon và userns-remap |

Không phải mọi Docker daemon đều bật user namespace riêng cho từng container. Nếu user namespace không được cấu hình, UID bên trong container có thể được ánh xạ trực tiếp theo cơ chế mặc định của daemon. Không suy luận user namespace riêng chỉ từ việc container có user khác nhau.

### 7.1. UTS namespace và hostname

Đã tạo A với hostname app-a và B với app-b. Kiểm tra:

```bash
docker exec ns-lab-a hostname
docker exec ns-lab-b hostname
```

Hostname khác nhau dù image giống nhau. UTS namespace cho phép container có hostname riêng mà không thay hostname của host hoặc container khác.

Nếu cấu hình --uts=host, container có thể chia sẻ UTS namespace với host. Khi đó hành vi và khả năng thay hostname phụ thuộc quyền và cấu hình.

### 7.2. Network namespace

Trong cấu hình bridge mặc định, mỗi container thường có network namespace riêng, với interface và địa chỉ IP riêng. Kiểm tra:

```bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.NetworkID}} {{.IPAddress}}{{end}}' ns-lab-a
docker inspect --format '{{range .NetworkSettings.Networks}}{{.NetworkID}} {{.IPAddress}}{{end}}' ns-lab-b
```

Địa chỉ IP thường khác nhau khi hai container được nối vào cùng bridge network mặc định. Network namespace tách interface, route và socket table; Docker network kết nối các namespace qua bridge hoặc driver tương ứng.

Có thể quan sát interface từ trong container:

```bash
docker exec ns-lab-a cat /proc/net/dev
docker exec ns-lab-b cat /proc/net/dev
```

Nếu dùng --network host trên Linux hoặc --network container:<name>, góc nhìn network có thể được chia sẻ theo cấu hình. Đây là ngoại lệ cần hiểu khi so sánh namespace.

### 7.3. Mount namespace

Mount namespace cô lập mount table và cách process nhìn thấy filesystem mount. Mỗi container có root filesystem được dựng từ image layers, writable layer và các mount bổ sung.

Hai container cùng image có thể thấy nội dung nền giống nhau nhưng có mount namespace riêng. Khi mount volume hoặc bind mount, chỉ container được cấu hình mount mới có đường dẫn đó, trừ khi cùng volume được mount vào container khác.

### 7.4. IPC namespace

IPC namespace tách các đối tượng IPC như System V IPC và POSIX message queue trong phạm vi hỗ trợ của kernel. Namespace riêng giúp các ứng dụng không vô tình dùng chung một số đối tượng IPC.

Docker có thể chia sẻ IPC namespace bằng cấu hình như --ipc=container:<name> hoặc dùng host IPC trong một số trường hợp. Khi đó ranh giới mặc định thay đổi.

## 8. So sánh filesystem và writable layer

Hai container được tạo từ cùng image có cùng nội dung filesystem nền. Tuy nhiên, mỗi container có writable layer riêng để lưu thay đổi không nằm trong volume hoặc bind mount.

Ghi file chỉ trong A:

```bash
docker exec ns-lab-a sh -c 'echo "file created in A" > /tmp/marker-a.txt'
```

Kiểm tra A:

```bash
docker exec ns-lab-a cat /tmp/marker-a.txt
```

Kiểm tra B:

```bash
docker exec ns-lab-b sh -c 'if [ -f /tmp/marker-a.txt ]; then cat /tmp/marker-a.txt; else echo "marker-a.txt is absent"; fi'
```

B không nhìn thấy file được ghi trong writable layer của A. Ghi một file riêng trong B:

```bash
docker exec ns-lab-b sh -c 'echo "file created in B" > /tmp/marker-b.txt'
docker exec ns-lab-b cat /tmp/marker-b.txt
```

A không nhìn thấy file marker-b.txt của B:

```bash
docker exec ns-lab-a sh -c 'if [ -f /tmp/marker-b.txt ]; then cat /tmp/marker-b.txt; else echo "marker-b.txt is absent"; fi'
```

Kết quả cho thấy writable layer được tách theo container. Cả hai vẫn có thể đọc file nền giống nhau, ví dụ:

```bash
docker exec ns-lab-a cat /etc/alpine-release
docker exec ns-lab-b cat /etc/alpine-release
```

Nội dung file release giống nhau vì được cung cấp từ cùng image.

### 8.1. Quan sát thay đổi bằng docker diff

Docker cung cấp lệnh diff để xem thay đổi trong writable layer của container:

```bash
docker diff ns-lab-a
docker diff ns-lab-b
```

File marker-a.txt xuất hiện trong danh sách thay đổi của A; marker-b.txt xuất hiện trong danh sách thay đổi của B. Ký hiệu và danh sách cụ thể tùy trạng thái container.

docker diff không phải công cụ so sánh toàn bộ dữ liệu đã mount từ volume hoặc bind mount. Nó tập trung vào thay đổi của container filesystem layer. Dữ liệu ghi vào volume không được xem là thay đổi của writable layer container.

### 8.2. Dữ liệu trong writable layer có vòng đời ngắn

Khi xóa container, writable layer của nó cũng bị loại bỏ. Tạo container mới từ cùng image không khôi phục file đã ghi vào writable layer của container cũ.

Ví dụ, sau khi đã kiểm tra dữ liệu trong A:

```bash
docker rm -f ns-lab-a
```

Tạo lại A từ cùng image:

```bash
docker run -d \
  --name ns-lab-a \
  --hostname app-a \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Kiểm tra file:

```bash
docker exec ns-lab-a sh -c 'if [ -f /tmp/marker-a.txt ]; then cat /tmp/marker-a.txt; else echo "marker-a.txt is absent after recreate"; fi'
```

File không còn vì container mới có writable layer mới. Nếu dữ liệu cần tồn tại qua recreate, hãy lưu trong named volume hoặc hệ thống lưu trữ bền vững phù hợp.

## 9. Chia sẻ dữ liệu bằng named volume

Named volume là vùng lưu trữ do Docker quản lý, có vòng đời độc lập với writable layer của container. Khi hai container mount cùng một volume vào cùng hoặc các đường dẫn khác nhau, chúng có thể đọc/ghi cùng dữ liệu.

Tạo volume cho lab:

```bash
docker volume create ns-lab-shared
```

Tạo hai container mới dùng cùng image và cùng volume:

```bash
docker run -d \
  --name data-lab-a \
  --hostname data-a \
  --mount type=volume,source=ns-lab-shared,target=/shared \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'

docker run -d \
  --name data-lab-b \
  --hostname data-b \
  --mount type=volume,source=ns-lab-shared,target=/shared \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Ghi file từ A:

```bash
docker exec data-lab-a sh -c 'echo "shared data written by A" > /shared/message.txt'
```

Đọc từ B:

```bash
docker exec data-lab-b cat /shared/message.txt
```

B nhìn thấy nội dung do A ghi. Ghi thêm từ B:

```bash
docker exec data-lab-b sh -c 'echo "second line written by B" >> /shared/message.txt'
docker exec data-lab-a cat /shared/message.txt
```

A cũng nhìn thấy nội dung mới. Hai container vẫn có PID namespace và writable layer riêng; chỉ vùng mount /shared đang tham chiếu cùng volume.

### 9.1. Shared volume không phải shared process memory

Named volume chia sẻ dữ liệu filesystem. Nó không khiến hai container nhìn thấy process của nhau và cũng không tự chia sẻ heap memory hoặc biến trong process.

Các loại chia sẻ cần phân biệt:

- **Chia sẻ image layers:** hai container dùng cùng nội dung nền bất biến.
- **Chia sẻ volume:** hai container truy cập cùng vùng dữ liệu được mount.
- **Chia sẻ PID namespace:** hai container có thể nhìn thấy process của nhau nếu được cấu hình chia sẻ PID namespace.
- **Chia sẻ network namespace:** hai container dùng chung interface, IP, route và port namespace nếu được cấu hình.
- **Chia sẻ IPC namespace:** hai container có thể truy cập chung một số đối tượng IPC trong namespace.
- **Chia sẻ kernel:** mọi container trên cùng Docker host dùng kernel của host.

Không đồng nhất các khái niệm này. Một container có thể chia sẻ volume nhưng không chia sẻ PID; hoặc chia sẻ PID namespace mà vẫn có filesystem root riêng.

### 9.2. Đồng thời truy cập và tính nhất quán dữ liệu

Khi hai process ghi cùng file trong volume, có thể xảy ra ghi đè, race condition hoặc dữ liệu không nhất quán. Docker mount volume không tự cung cấp khóa ứng dụng hay giao dịch dữ liệu.

Nếu nhiều container cùng truy cập dữ liệu:

- Thiết kế quy tắc owner và quyền ghi rõ ràng.
- Dùng file lock hoặc cơ chế đồng bộ phù hợp khi cần.
- Với database, dùng database engine và quy trình concurrency được hỗ trợ; không để nhiều process tùy tiện ghi trực tiếp vào file dữ liệu.
- Kiểm tra UID/GID và permission trên volume.
- Xác định chính sách backup, restore và retention.

## 10. So sánh mount và cấu hình container bằng inspect

Xem mount của từng container:

```bash
docker inspect --format '{{json .Mounts}}' data-lab-a
docker inspect --format '{{json .Mounts}}' data-lab-b
```

Cả hai kết quả phải thể hiện cùng volume name ns-lab-shared, dù container ID khác nhau.

Có thể kiểm tra volume:

```bash
docker volume inspect ns-lab-shared
```

docker inspect giúp xác minh cấu hình mà Docker daemon đã áp dụng. Không chỉ dựa vào file Compose hoặc lệnh đã gõ; hãy kiểm tra trạng thái thực tế của container.

So sánh cấu hình container A/B:

```bash
docker inspect --format 'Name={{.Name}} Image={{.Image}} PID={{.State.Pid}} NetworkMode={{.HostConfig.NetworkMode}} IPCMode={{.HostConfig.IpcMode}}' ns-lab-a ns-lab-b
```

Trường cấu hình cho biết image ID, PID init host và một số chế độ namespace/network được Docker áp dụng. Các trường có thể khác nhau tùy daemon và phiên bản.

## 11. Quan sát namespace từ Linux host

Phần này dành cho Docker Engine chạy trực tiếp trên Linux host. Lấy PID host của process init:

```bash
PID_A=$(docker inspect --format '{{.State.Pid}}' ns-lab-a)
PID_B=$(docker inspect --format '{{.State.Pid}}' ns-lab-b)
```

So sánh namespace inode:

```bash
for ns in pid mnt net uts ipc cgroup; do
  printf '%s A=' "$ns"
  readlink "/proc/$PID_A/ns/$ns"
  printf '%s B=' "$ns"
  readlink "/proc/$PID_B/ns/$ns"
done
```

Với cấu hình mặc định, PID, mount, network, UTS và IPC namespace thường khác nhau giữa hai container. Cgroup namespace có thể phụ thuộc kernel, daemon và cấu hình runtime. Không giả định tất cả namespace luôn riêng trong mọi cách chạy.

Có thể dùng lsns để xem danh sách namespace:

```bash
lsns -p "$PID_A"
lsns -p "$PID_B"
```

Dùng nsenter để chạy một lệnh trong namespace của container từ host:

```bash
sudo nsenter -t "$PID_A" -p -m -n -u -- ps
```

nsenter yêu cầu quyền phù hợp và công cụ có trên host. Lệnh này chỉ nhằm quan sát trong lab; không thay đổi namespace hoặc cấu hình container. Trên Docker Desktop, các PID thuộc Linux VM nên không thể dùng trực tiếp từ Windows host như trên Linux Engine native.

## 12. Thử nghiệm chia sẻ PID namespace có chủ đích

Mặc định, hai container có PID namespace riêng. Docker cho phép tạo container dùng PID namespace của container khác bằng cấu hình --pid=container:<name>.

Ví dụ tạo container phụ chia sẻ PID namespace của B:

```bash
docker run -d \
  --name pid-lab-sidecar \
  --pid=container:ns-lab-b \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Kiểm tra process list của B và sidecar:

```bash
docker exec ns-lab-b ps
docker exec pid-lab-sidecar ps
```

Hai container có thể nhìn thấy process thuộc PID namespace chung. Process tree và PID view được chia sẻ theo namespace đó, nhưng filesystem root và writable layer vẫn không tự động trở thành một.

Thí nghiệm này cho thấy namespace sharing là cấu hình có chủ đích. Nó không làm cho hai container trở thành một container; các ranh giới khác vẫn phụ thuộc cấu hình.

Xóa sidecar sau khi thử:

```bash
docker rm -f pid-lab-sidecar
```

Không chia sẻ PID namespace chỉ để tiện debug nếu workload không cần. Process visibility có thể làm tăng mức độ tương tác giữa container và cần được đánh giá cùng quyền, capability và chính sách bảo mật.

## 13. Bảng tổng hợp kết quả cần quan sát

Điền kết quả thực tế của môi trường vào bảng sau:

| Phép so sánh | Container A | Container B | Kết luận |
|---|---|---|---|
| Image ID | Ghi giá trị inspect | Ghi giá trị inspect | Phải giống nhau |
| Container ID | ID riêng | ID riêng | Khác nhau |
| PID init bên trong | Thường là 1 | Thường là 1 | Cùng số PID nhưng là process khác |
| PID init trên host | PID host A | PID host B | Khác nhau |
| Process list | Có process của A | Có process của B | Được cô lập theo PID namespace |
| PID namespace inode | Giá trị A | Giá trị B | Khác trong cấu hình mặc định |
| Hostname | app-a | app-b | Khác do UTS namespace/config |
| Network namespace | Giá trị A | Giá trị B | Thường khác trong bridge mặc định |
| File marker trong writable layer | File do A tạo | Không thấy file của A | Writable layer riêng |
| File trong named volume chung | Đọc được | Đọc được | Dữ liệu được chia sẻ |

Một số giá trị cụ thể như inode namespace, PID host và địa chỉ IP thay đổi theo lần chạy. Mục tiêu là so sánh quan hệ giống/khác, không ghi nhớ con số từ ví dụ.

## 14. Câu hỏi phân tích sau lab

1. Vì sao hai container có cùng image ID nhưng có container ID khác nhau?
2. Vì sao cả hai container đều thấy process init là PID 1, nhưng đó không phải cùng một process?
3. Process sleep được tạo trong A có xuất hiện trong process list của B không? Vì sao?
4. PID namespace khác nhau có nghĩa hai container dùng kernel khác nhau không?
5. Vì sao hostname app-a và app-b có thể khác dù cùng image?
6. Vì sao file tạo trong /tmp của A không xuất hiện trong B?
7. Khi nào file tạo trong container còn tồn tại sau khi container bị recreate?
8. Điều gì thay đổi khi cùng named volume được mount vào cả A và B?
9. Shared volume có khiến hai container nhìn thấy process hoặc memory của nhau không?
10. Nếu cấu hình --pid=container:ns-lab-b, process list của sidecar thay đổi thế nào?
11. Những rủi ro nào xuất hiện khi hai ứng dụng ghi đồng thời cùng một file trên volume?
12. Trên Docker Desktop, vì sao PID host từ inspect có thể không tra cứu được trong Windows?

## 15. Các tình huống mở rộng

### 15.1. Dùng cùng image nhưng command khác nhau

Tạo hai container từ cùng image nhưng truyền command khác:

```bash
docker run --rm alpine:3.20 uname -a
docker run --rm alpine:3.20 cat /etc/alpine-release
```

Image cung cấp filesystem và default metadata. Command khi tạo container quyết định tiến trình được chạy. Cùng image không bắt buộc cùng command, environment, hostname, network hoặc mount.

### 15.2. Dùng cùng image nhưng environment khác nhau

```bash
docker run --rm --name env-a -e APP_MODE=blue alpine:3.20 sh -c 'echo "$APP_MODE"'
docker run --rm --name env-b -e APP_MODE=green alpine:3.20 sh -c 'echo "$APP_MODE"'
```

Hai container dùng cùng image nhưng nhận cấu hình riêng. Environment của một container không tự thay đổi environment của container còn lại.

### 15.3. Dùng cùng image nhưng network namespace chung

Có thể tạo sidecar dùng network namespace của container chính:

```bash
docker run -d --name net-main alpine:3.20 sh -c 'while true; do sleep 3600; done'
docker run --rm --network container:net-main alpine:3.20 cat /proc/net/dev
```

Container thứ hai dùng network namespace của net-main. Vì cùng network namespace, hai process không thể bind cùng một địa chỉ/port độc lập như hai namespace riêng; port space được chia sẻ.

Xóa container chính sau khi thử:

```bash
docker rm -f net-main
```

### 15.4. Phân biệt image layer với writable layer

Image layers là nền bất biến được dùng chung khi storage driver hỗ trợ chia sẻ layer. Writable layer là phần ghi riêng cho container. Việc cùng image ID không có nghĩa hai container cùng ghi vào một filesystem mutable.

Khi container thay đổi file ở đường dẫn không được mount, thay đổi nằm trong writable layer của chính container. Khi ghi vào volume, dữ liệu thuộc volume và có thể tồn tại độc lập với container. Khi ghi vào bind mount, dữ liệu thuộc đường dẫn host được mount.

## 16. Các nguyên nhân khiến kết quả lab khác dự kiến

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Hai container không có cùng ImageID | Tag thay đổi hoặc một container dùng image khác | docker inspect Image và image inspect |
| B nhìn thấy process của A | PID namespace đang được chia sẻ hoặc process chạy với quyền đặc biệt | Kiểm tra HostConfig.PidMode và namespace inode |
| Hai container có cùng hostname | Không đặt hostname riêng hoặc chia sẻ UTS namespace | docker inspect Config.Hostname và UTS mode |
| IP hoặc network view không khác | Dùng host network hoặc chia sẻ network namespace | Kiểm tra NetworkMode và network namespace inode |
| File marker xuất hiện ở cả hai | Hai container đang mount chung volume/bind mount tại đường dẫn đó | docker inspect Mounts |
| File biến mất sau recreate | File chỉ nằm trong writable layer | Kiểm tra mount target và docker diff |
| PID trên Windows không tồn tại | Docker daemon chạy trong Linux VM của Desktop | Dùng docker exec/top hoặc kiểm tra trong VM |
| Namespace path không tồn tại | Kernel/runtime không expose loại namespace đó hoặc procfs hạn chế | Kiểm tra kernel và quyền truy cập |

Nếu kết quả khác dự kiến, kiểm tra cấu hình runtime thực tế bằng inspect trước khi kết luận cơ chế namespace hoạt động khác.

## 17. An toàn và giới hạn của bài lab

Lab chỉ tạo container Alpine, file tạm trong container và một named volume riêng. Không mount thư mục dữ liệu ứng dụng thật hoặc volume production.

Một số lưu ý:

- Không dùng --privileged cho bài thực hành này.
- Không mount toàn bộ host root filesystem vào container.
- Không chạy container với host PID/network namespace trừ khi đang học riêng về cấu hình đó trong môi trường kiểm soát.
- Không ghi dữ liệu thử nghiệm vào volume production.
- Không dùng chung tên ns-lab-* hoặc ns-lab-shared với workload khác.
- Không xóa volume nếu chưa xác nhận đúng tên và không còn dữ liệu cần giữ.
- Không chạy process tiêu thụ CPU vô hạn; lab dùng sleep để giữ container ở trạng thái chạy.
- Dùng quyền tối thiểu cần thiết cho các lệnh quan sát trên host.

Namespace tạo ranh giới cô lập nhưng không thay thế mọi biện pháp bảo mật. Cần kết hợp user mapping, capabilities, seccomp, LSM, cgroups, filesystem permissions và cấu hình network phù hợp.

## 18. Thu dọn tài nguyên lab

Sau khi hoàn thành các phép so sánh, xóa đúng container đã tạo:

```bash
docker rm -f ns-lab-a ns-lab-b data-lab-a data-lab-b
```

Xóa named volume của lab sau khi xác nhận không cần giữ dữ liệu:

```bash
docker volume rm ns-lab-shared
```

Kiểm tra:

```bash
docker ps -a --filter name=ns-lab
docker ps -a --filter name=data-lab
docker volume ls --filter name=ns-lab-shared
```

Các lệnh kiểm tra cuối nên không còn container hoặc volume lab. Nếu một container đã được xóa ở bước thử recreate, Docker rm có thể báo không tìm thấy tên đó; kiểm tra trạng thái và chỉ tiếp tục với tài nguyên còn tồn tại.

Không dùng docker system prune --volumes để dọn lab vì lệnh đó có thể xóa tài nguyên không thuộc bài thực hành.

## 19. Tiêu chí hoàn thành và đánh giá

Người học hoàn thành lab khi có thể cung cấp bằng chứng và giải thích được:

- [ ] Hai container được tạo từ cùng image ID.
- [ ] Container ID và PID init host khác nhau.
- [ ] Mỗi container thấy process list trong PID namespace của nó.
- [ ] Process được tạo riêng trong A không xuất hiện trong B theo cấu hình mặc định.
- [ ] PID namespace inode khác nhau trong cấu hình mặc định.
- [ ] Hostname của hai container khác nhau.
- [ ] Network namespace và mount namespace được quan sát, có giải thích theo cấu hình daemon.
- [ ] File ghi vào writable layer của A không xuất hiện trong B.
- [ ] File ghi vào writable layer của B không xuất hiện trong A.
- [ ] Cả hai container đọc được file trong named volume chung.
- [ ] Người học giải thích được volume sharing không đồng nghĩa PID/network namespace sharing.
- [ ] Tài nguyên lab được dọn đúng phạm vi.

Thang đánh giá gợi ý:

| Mức | Biểu hiện |
|---|---|
| Cơ bản | Tạo được hai container cùng image và xác minh image ID |
| Đạt | So sánh được process, hostname, namespace và writable layer |
| Tốt | Giải thích được PID host/container, volume sharing và các ngoại lệ namespace |
| Thành thạo | Phân tích được inspect output, nhận diện cấu hình chia sẻ namespace và đề xuất thiết kế lưu trữ phù hợp |

## 20. Kết luận

Hai container được tạo từ cùng image dùng chung nội dung image nền, nhưng có container identity, process tree và writable layer riêng. Các namespace như PID, mount, network, UTS và IPC tạo góc nhìn cô lập; cả hai container vẫn dùng chung kernel của host. Vì vậy, cùng image không có nghĩa hai container chia sẻ process hoặc dữ liệu ghi trong writable layer.

Named volume tạo cơ chế chia sẻ dữ liệu có chủ đích. Khi cùng mount một volume vào hai container, dữ liệu được ghi từ container này có thể được container kia đọc, trong khi PID namespace và các ranh giới khác vẫn độc lập. Hiểu rõ phạm vi image layer, writable layer, namespace và volume giúp thiết kế container an toàn, dự đoán đúng vòng đời dữ liệu và chẩn đoán hành vi runtime chính xác.

