# Lab chẩn đoán lỗi cổng, DNS, permission và entrypoint từ bằng chứng vận hành

## Bối cảnh và mục tiêu

Một container có thể được tạo thành công nhưng ứng dụng vẫn không phục vụ được yêu cầu. Client có thể không kết nối được qua host port; container không phân giải được hostname của service khác; process bị từ chối đọc file được mount; hoặc runtime không khởi chạy được executable được khai báo làm entrypoint.

Các triệu chứng này dễ bị gộp thành một nhận định chung như “container không chạy”. Cách xử lý hiệu quả là phân loại lỗi theo lớp và thu thập bằng chứng trước khi thay đổi cấu hình:

- **Port và listener:** kiểm tra ứng dụng lắng nghe ở địa chỉ/port nào, container port được publish ra host ra sao và client đang kết nối từ đâu.
- **DNS và network:** kiểm tra hostname có phân giải trong đúng network namespace, container có chung network và route hay không.
- **Permission:** đối chiếu user/UID/GID của process với owner, group, mode và mount option của file hoặc volume.
- **Entrypoint và command:** xác minh image config, executable, shebang, quyền thực thi, kiến trúc binary và exit code.
- **Runtime evidence:** dùng inspect, logs, events, process state và trạng thái health để xác định lỗi xuất hiện ở giai đoạn nào.

Bài học thuộc chương **Bài thực hành tổng hợp và đánh giá năng lực nền tảng** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân loại lỗi port, DNS, permission và entrypoint từ triệu chứng.
- Thu thập trạng thái, cấu hình và log bằng Docker CLI.
- Phân biệt host port với container port và listener address.
- Xác định lỗi DNS do sai service name hoặc network membership.
- Kiểm tra route, resolver và khả năng kết nối TCP.
- Đối chiếu UID/GID, file ownership, mode và mount.
- Đọc Entrypoint/Cmd và xác định nguyên nhân process không khởi chạy.
- Dùng một phép thử có kiểm soát để xác nhận giả thuyết.
- Sửa đúng lớp cấu hình và chạy lại phép kiểm chứng.
- Ghi lại bằng chứng trước/sau, cleanup tài nguyên lab an toàn.

## Nguyên tắc điều tra: triệu chứng, bằng chứng, giả thuyết và phép thử

Không bắt đầu bằng việc thay đổi nhiều tham số cùng lúc. Với mỗi lỗi, thực hiện theo chuỗi:

1. **Ghi nhận triệu chứng:** thông báo lỗi, thời điểm, client, container và thao tác vừa thực hiện.
2. **Thu thập bằng chứng:** inspect, logs, events, listener, DNS response, mount và permission.
3. **Đặt giả thuyết:** nêu nguyên nhân cụ thể có thể giải thích bằng chứng.
4. **Chọn phép thử phân biệt:** thay đổi hoặc truy vấn tối thiểu để xác nhận hay bác bỏ giả thuyết.
5. **Sửa nguyên nhân:** chỉ thay port, network, ownership hoặc command liên quan.
6. **Kiểm chứng lại:** chạy cùng phép thử và xác nhận hành vi mong đợi.
7. **Lưu kết quả:** ghi lại cấu hình trước/sau và bằng chứng đã loại bỏ secret.

Ví dụ, connection refused không tự động có nghĩa DNS lỗi. Nếu hostname đã phân giải thành IP nhưng port không có listener, sửa DNS sẽ không giải quyết được. Tương tự, Permission denied thường cần kiểm tra UID/GID và mount policy trước khi thử chạy container bằng root.

## Chuẩn bị lab và phạm vi tài nguyên

### Yêu cầu

Cần Docker Engine hoặc Docker Desktop hoạt động, quyền tạo container/network/volume và một terminal có Docker CLI. Lab sử dụng các image phổ biến:

- nginx:alpine để tạo HTTP server.
- alpine:3.21 làm client và môi trường kiểm tra permission.
- nicolaka/netshoot làm toolbox có ss, dig, nc và các tiện ích mạng.

Nếu môi trường không cho phép tải netshoot, có thể dùng toolbox được tổ chức phê duyệt có các tiện ích tương đương. Không cần cài công cụ debug vào image ứng dụng.

### Tên tài nguyên lab

Các tên sau dành riêng cho bài thực hành:

| Loại | Tên |
|---|---|
| Network | lab-app, lab-data |
| Container web sai port | web-port-bad |
| Container web đúng port | web-port-ok |
| Backend DNS | backend |
| Client DNS | client |
| Volume permission | perm-lab |
| Volume test file | /data/report.txt |
| Image entrypoint lỗi | lab/entrypoint-bad |
| Image entrypoint đúng | lab/entrypoint-ok |

Trước khi bắt đầu, kiểm tra các tên này chưa được dùng cho tài nguyên khác:

    docker ps -a
    docker network ls
    docker volume ls
    docker image ls

Nếu có tên trùng, chọn tên khác cho toàn bộ bài lab. Không xóa tài nguyên không rõ owner.

## Phần A: Chẩn đoán lỗi port và listener

### Tình huống

Nginx mặc định lắng nghe TCP port 80 trong container. Người vận hành publish host port 18081 tới container port 8080. Container ở trạng thái Running nhưng client gọi http://127.0.0.1:18081 không nhận được response.

### Bước 1: Tạo container với mapping sai

    docker run -d \
      --name web-port-bad \
      -p 127.0.0.1:18081:8080 \
      nginx:alpine

Cấu trúc mapping là:

    host-address:host-port:container-port

Trong lệnh trên:
- Host bind address: 127.0.0.1.
- Host port: 18081.
- Container port: 8080.
- Nginx mặc định lắng nghe: 80.

Docker không tự đổi port ứng dụng từ 80 sang 8080. Mapping hiện tại chuyển traffic tới port 8080 bên trong container, nơi Nginx không lắng nghe.

### Bước 2: Thu thập runtime evidence

Kiểm tra trạng thái:

    docker ps -a --filter name=web-port-bad
    docker inspect web-port-bad

Kiểm tra port mapping:

    docker port web-port-bad
    docker inspect --format '{{json .HostConfig.PortBindings}}' web-port-bad

Kiểm tra log:

    docker logs --tail 100 web-port-bad

Nginx có thể khởi động bình thường và log không có lỗi. Điều đó phù hợp với giả thuyết ứng dụng vẫn chạy nhưng mapping sai.

### Bước 3: Kiểm tra listener trong network namespace

Dùng toolbox chia sẻ network namespace của container:

    docker run --rm \
      --network container:web-port-bad \
      nicolaka/netshoot \
      ss -lnt

Kết quả dự kiến cho thấy Nginx lắng nghe port 80, không phải 8080. Có thể xác minh cấu hình Nginx:

    docker exec web-port-bad nginx -T

Lệnh docker exec ở đây gọi trực tiếp executable nginx, không cần shell trong container.

Nếu không dùng netshoot, có thể kiểm tra bằng cách chạy một client trong cùng network hoặc dùng công cụ host tham gia network namespace. Không kết luận port từ riêng thông tin EXPOSE trong image; EXPOSE là metadata, không chứng minh process đang listen.

### Bước 4: Thử kết nối và xác định lớp lỗi

Từ host:

    curl -v http://127.0.0.1:18081/

Từ toolbox:

    docker run --rm \
      --network container:web-port-bad \
      nicolaka/netshoot \
      nc -vz 127.0.0.1 80

Phép thử thứ hai xác nhận listener nội bộ trên port 80. Nếu kết nối nội bộ thành công nhưng host mapping không đến được port đó, cần đối chiếu port binding.

### Bước 5: Sửa mapping

Dừng và xóa container lab sai:

    docker rm -f web-port-bad

Tạo lại với host port 18081 map tới container port 80:

    docker run -d \
      --name web-port-ok \
      -p 127.0.0.1:18081:80 \
      nginx:alpine

Kiểm tra:

    docker port web-port-ok
    curl -i http://127.0.0.1:18081/

Response HTTP từ Nginx xác nhận đường đi host port tới listener container đã hoạt động.

### Phân biệt các trường hợp port

| Triệu chứng | Bằng chứng cần xem | Nguyên nhân có thể |
|---|---|---|
| Host nhận connection refused | Port binding và listener nội bộ | Mapping tới port không có listener hoặc process chưa chạy |
| Host timeout | Route, firewall, bind address và policy | Packet bị drop hoặc đường đi không thông |
| Container khác gọi service bị refused | Listener address/port của service | App chỉ bind loopback hoặc sai container port |
| Host gọi được nhưng container khác không gọi được | Network membership và DNS | Service không chung network hoặc client dùng sai hostname |
| Port không truy cập từ máy khác | Host bind address | Port chỉ publish trên 127.0.0.1 |
| docker port không có output | HostConfig.PortBindings | Container không publish port hoặc khai báo sai |

Không cần publish port để hai container cùng user-defined network giao tiếp với nhau. Container-to-container thường dùng service/container name và container port.

## Phần B: Chẩn đoán lỗi DNS do khác network

### Tình huống

Container backend chạy trên network lab-data. Client chạy trên network lab-app và gọi hostname backend. Docker embedded DNS không đăng ký tên service trong network mà client không tham gia.

### Bước 1: Tạo hai network

    docker network create lab-app
    docker network create lab-data

Kiểm tra:

    docker network ls

User-defined bridge network cung cấp DNS tích hợp cho các container tham gia cùng network. Hai network độc lập có phạm vi DNS riêng.

### Bước 2: Chạy backend

    docker run -d \
      --name backend \
      --network lab-data \
      nginx:alpine

Kiểm tra network membership:

    docker network inspect lab-data
    docker inspect --format '{{json .NetworkSettings.Networks}}' backend

Xác nhận backend chỉ tham gia lab-data.

### Bước 3: Chạy client trong network khác

    docker run -d \
      --name client \
      --network lab-app \
      alpine:3.21 \
      sleep 3600

Thử phân giải hostname:

    docker exec client nslookup backend

Kết quả không phân giải được là bằng chứng client chưa thấy tên backend trong DNS của network hiện tại. Không cần đổi DNS server công cộng; vấn đề là phạm vi network membership.

### Bước 4: Kiểm tra resolver và network

    docker exec client cat /etc/resolv.conf
    docker network inspect lab-app
    docker network inspect lab-data

Trong user-defined network, Docker thường cung cấp embedded DNS resolver. Tên container và network alias được phân giải trong phạm vi network phù hợp.

Nếu hostname sai, cần sửa tên. Nếu hostname đúng nhưng container không cùng network, cần thay đổi network membership theo kiến trúc được phép.

### Bước 5: Kết nối backend vào network chung

    docker network connect lab-app backend

Kiểm tra lại:

    docker network inspect lab-app
    docker exec client nslookup backend

Thử HTTP:

    docker exec client wget -qO- http://backend/

Kết quả HTML mặc định từ Nginx chứng minh client phân giải được tên và kết nối được backend qua network chung.

### Bước 6: Rút ra cách sửa bền vững

Trong môi trường thật, khai báo network rõ ràng trong Compose hoặc cấu hình orchestrator. Không dựa vào IP container vì IP có thể thay đổi khi container được recreate.

Nếu hai service cần giao tiếp, nối chúng vào một network chung có chủ đích. Không nối tất cả workload vào một network rộng chỉ để sửa lỗi DNS; network segmentation là một phần của ranh giới bảo mật.

## Phần C: Chẩn đoán lỗi permission trên volume

### Tình huống

Ứng dụng chạy bằng UID 10001 cần đọc file /data/report.txt trong named volume. File thuộc root và có mode 600. Container chạy bằng UID 10001 nhận Permission denied.

### Bước 1: Tạo volume và file có quyền hạn chế

    docker volume create perm-lab

Tạo file bằng container chạy root:

    docker run --rm \
      --user 0:0 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'printf "lab report data\n" > /data/report.txt && chown 0:0 /data/report.txt && chmod 600 /data/report.txt'

Kiểm tra owner và mode bằng container có công cụ:

    docker run --rm \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      ls -ln /data

Kết quả dự kiến:
- UID owner: 0.
- GID owner: 0.
- Mode: -rw-------.

### Bước 2: Chạy bằng UID ứng dụng

    docker run --rm \
      --user 10001:10001 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'id; ls -ln /data; cat /data/report.txt'

Lệnh cat sẽ thất bại vì UID 10001 không phải owner, không thuộc group được cấp quyền và file không cấp quyền cho others.

Đây là bằng chứng permission ở filesystem. Container có thể Running và volume mount thành công nhưng process vẫn không có quyền đọc nội dung.

### Bước 3: Thu thập bằng chứng bổ sung

Kiểm tra user cấu hình:

    docker inspect --format '{{.Config.User}}' CONTAINER_NAME

Kiểm tra mount:

    docker inspect --format '{{json .Mounts}}' CONTAINER_NAME

Trong container debug, xem UID/GID và mode:

    id
    ls -ln /data
    stat /data/report.txt

Với container đang chạy, có thể dùng docker exec gọi trực tiếp id, ls hoặc stat nếu image chứa các executable đó. Nếu image distroless không có công cụ, dùng toolbox hoặc host-side inspection theo quyền được phép.

Cần phân biệt:
- Permission trên file và thư mục cha.
- Owner/group theo UID/GID numeric.
- Read/write/execute bit.
- Read-only mount.
- User namespace mapping hoặc rootless mode.
- SELinux/AppArmor label và policy.
- ACL hoặc filesystem đặc thù.

Quyền đọc file còn phụ thuộc execute permission trên từng thư mục cha. Một file có mode 644 vẫn không truy cập được nếu process không traverse được directory.

### Bước 4: Sửa quyền theo nguyên tắc least privilege

Trong lab, chuyển ownership cho UID/GID ứng dụng:

    docker run --rm \
      --user 0:0 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'chown 10001:10001 /data/report.txt && chmod 640 /data/report.txt'

Kiểm tra lại:

    docker run --rm \
      --user 10001:10001 \
      --mount source=perm-lab,target=/data \
      alpine:3.21 \
      sh -c 'id; ls -ln /data; cat /data/report.txt'

Lần này UID 10001 là owner và có quyền đọc. Mode 640 cũng cấp quyền đọc cho group, nhưng không cấp cho others.

Trong production, quyền phải phù hợp user của ứng dụng và chính sách tổ chức. Có thể dùng init container hoặc bước chuẩn bị volume để đặt owner. Không dùng chmod 777 để né lỗi; cách đó mở quyền rộng cho mọi user và che giấu nguyên nhân.

### Bước 5: Kiểm tra mount read-only

Một trường hợp khác là file có quyền ghi nhưng volume được mount read-only. Kiểm tra:

    docker inspect --format '{{json .Mounts}}' CONTAINER_NAME

Tìm RW: false hoặc cấu hình mount readonly. Nếu ứng dụng cần ghi, sửa mount mode theo yêu cầu; nếu dữ liệu cần chỉ đọc, giữ read-only và điều chỉnh ứng dụng không ghi vào đó.

## Phần D: Chẩn đoán lỗi entrypoint và command

### Tình huống

Image khai báo ENTRYPOINT trỏ đến /app/start.sh, nhưng file không tồn tại trong image. Container không thể khởi chạy process chính.

### Bước 1: Tạo Dockerfile lỗi

Tạo file Dockerfile.bad:

    FROM alpine:3.21
    ENTRYPOINT ["/app/start.sh"]

Build image:

    docker build -f Dockerfile.bad -t lab/entrypoint-bad .

Chạy:

    docker run --name entry-bad lab/entrypoint-bad

Runtime sẽ báo lỗi không tìm thấy executable /app/start.sh hoặc lỗi tương đương. Container có thể ở trạng thái created/exited tùy runtime và phiên bản; cần dùng inspect để xác nhận thực tế.

### Bước 2: Đọc image config và runtime evidence

    docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' lab/entrypoint-bad
    docker ps -a --filter name=entry-bad
    docker inspect entry-bad
    docker logs entry-bad

Image config cho biết lệnh được yêu cầu. Runtime state và error cho biết lỗi xảy ra lúc tạo process hay sau khi process đã chạy. Nếu container không được tạo thành công, lệnh inspect/logs có thể không có object để đọc; giữ lại thông báo lỗi trực tiếp từ docker run.

### Bước 3: Phân biệt các lỗi entrypoint

| Triệu chứng | Nguyên nhân thường gặp | Bằng chứng |
|---|---|---|
| Executable file not found | Entrypoint/Cmd trỏ tới path không có trong image | Image config, filesystem listing |
| Permission denied khi exec | File không có execute bit hoặc policy chặn | ls -l, UID, mount và security policy |
| no such file or directory dù script tồn tại | Shebang interpreter không tồn tại hoặc CRLF làm sai interpreter path | head, file, byte cuối dòng và interpreter |
| exec format error | Binary sai kiến trúc hoặc file format | file, ELF machine, image platform |
| Process thoát ngay với code 1/2 | Script chạy nhưng command/config bên trong lỗi | docker logs, exit code và command |
| Process chạy nhưng service không nghe port | Entrypoint khởi động sai mode hoặc app bind sai | ps, logs, ss -lntp |

Không gộp lỗi executable không tồn tại, lỗi permission và lỗi kiến trúc thành một nguyên nhân. Mỗi loại cần phép thử riêng.

### Bước 4: Sửa Dockerfile

Tạo start.sh:

    #!/bin/sh
    set -eu
    echo "entrypoint started"
    exec "$@"

Tạo Dockerfile.good:

    FROM alpine:3.21
    WORKDIR /app
    COPY start.sh /app/start.sh
    RUN chmod 755 /app/start.sh
    ENTRYPOINT ["/app/start.sh"]
    CMD ["sleep", "3600"]

Build và chạy:

    docker build -f Dockerfile.good -t lab/entrypoint-ok .
    docker run -d --name entry-ok lab/entrypoint-ok

Kiểm tra:

    docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' entry-ok
    docker logs entry-ok
    docker top entry-ok

Entrypoint script dùng exec để thay shell bằng process đích, giúp tín hiệu dừng được chuyển tới process chính theo cách phù hợp.

### Bước 5: Kiểm tra CRLF và shebang

Script shell thường cần:
- Shebang trỏ tới interpreter tồn tại, ví dụ #!/bin/sh.
- Line ending LF trong môi trường Linux.
- Execute bit nếu được gọi trực tiếp.
- Kiến trúc và định dạng đúng nếu executable là binary.

Nếu file được tạo trên Windows, CRLF có thể khiến kernel tìm interpreter với ký tự carriage return ở cuối path. Có thể chuẩn hóa line ending trong source control hoặc build stage. Không nên giải quyết bằng cách gọi shell khác mà không hiểu nguyên nhân.

### Bước 6: Phân biệt ENTRYPOINT và CMD

- ENTRYPOINT xác định executable chính của container.
- CMD cung cấp default command hoặc default arguments cho ENTRYPOINT.
- Khi chạy docker run IMAGE arg1, args thường thay thế CMD hoặc được nối vào ENTRYPOINT tùy dạng khai báo.
- Dùng --entrypoint để override executable khi debug có chủ đích.

Exec form:

    ENTRYPOINT ["/app/start.sh"]
    CMD ["serve"]

Shell form:

    ENTRYPOINT /app/start.sh

Shell form thường được thực thi thông qua shell mặc định và có thể ảnh hưởng cách truyền signal/PID 1. Với ứng dụng container, exec form thường dễ dự đoán hơn.

## Quy trình tổng hợp chẩn đoán bốn lớp

Khi gặp một container không phục vụ, thu thập evidence theo thứ tự:

### 1. Xác nhận trạng thái và command

    docker ps -a
    docker inspect CONTAINER
    docker logs --tail 200 CONTAINER
    docker events --since 15m

Xác định container có được tạo, process có chạy, exit code, restart và error.

### 2. Kiểm tra entrypoint trước khi kiểm tra network

Nếu process không khởi chạy, port và DNS có thể không phải nguyên nhân gốc. Kiểm tra image config, executable path, user, shebang, file mode và architecture.

### 3. Nếu process chạy, kiểm tra listener

    docker port CONTAINER
    docker inspect --format '{{json .HostConfig.PortBindings}}' CONTAINER

Dùng ss -lntp trong đúng network namespace để xác định listener address/port. Phân biệt port nội bộ với host port.

### 4. Kiểm tra DNS và network membership

    docker network ls
    docker network inspect NETWORK
    docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER

Thử getent hosts, nslookup hoặc dig từ đúng container/network. Nếu DNS đúng, thử TCP bằng nc hoặc HTTP bằng curl.

### 5. Kiểm tra quyền khi lỗi liên quan file

    docker inspect --format '{{.Config.User}}' CONTAINER
    docker inspect --format '{{json .Mounts}}' CONTAINER

Đối chiếu UID/GID và mode bằng công cụ có sẵn hoặc toolbox. Kiểm tra cả thư mục cha, read-only mount và security policy.

### 6. Sửa một nguyên nhân mỗi lần

Không đồng thời đổi port, DNS, user và entrypoint. Thay một yếu tố rồi chạy lại phép thử tương ứng. Nếu kết quả thay đổi, ghi nhận quan hệ giữa thay đổi và triệu chứng.

## Bảng đối chiếu triệu chứng và bằng chứng

| Triệu chứng quan sát | Lớp cần kiểm tra | Bằng chứng ưu tiên | Phép thử xác nhận |
|---|---|---|---|
| Host không gọi được port publish | Port mapping/listener | docker port, inspect PortBindings, ss | curl từ host và nc trong namespace |
| Container gọi service bằng hostname thất bại | DNS/network | resolv.conf, network inspect, DNS answer | nslookup/getent từ client |
| Hostname phân giải nhưng TCP refused | Listener/port | ss, app logs, target port | nc tới IP:port |
| TCP timeout | Route/firewall/policy | ip route, network membership, policy | traceroute/tcpdump theo quyền |
| Process báo Permission denied khi đọc file | UID/GID/mode/mount | id, ls -ln, stat, inspect Mounts | chạy cùng user và đọc file |
| Container thoát ngay khi start | Entrypoint/Cmd/runtime | image inspect, state, exit code, logs | gọi executable hoặc kiểm tra file/interpreter |
| exec format error | Binary/platform | image architecture, file/ELF metadata | chạy trên platform native hoặc kiểm tra binfmt |
| App chạy nhưng không nhận traffic | Bind address/readiness | ss, health, logs | gọi listener từ network namespace khác |

## Lưu bằng chứng và tránh thay đổi không cần thiết

Một phiếu điều tra ngắn nên ghi:

- Thời điểm và môi trường.
- Container ID, image tag/digest và host.
- Command/Entrypoint/Cmd/User.
- State, exit code, restart count và health.
- Port binding và listener.
- Network membership, DNS query/answer.
- Mount, UID/GID, owner và mode.
- Log liên quan đã loại bỏ secret.
- Giả thuyết, phép thử và kết quả.
- Thay đổi đã thực hiện và kết quả sau sửa.

Không đưa password, token, private key hoặc dữ liệu người dùng vào output chia sẻ. Tránh bật privileged, chạy root hoặc mở rộng network chỉ để “thử xem có được không”. Quyền debug cần đúng phạm vi và được thu hồi sau khi hoàn tất.

## Cleanup lab

Dừng và xóa các container đã tạo:

    docker rm -f web-port-ok backend client entry-ok

Nếu container entry-bad tồn tại, xóa nó:

    docker rm -f entry-bad

Xóa network:

    docker network rm lab-app lab-data

Xóa volume permission:

    docker volume rm perm-lab

Xóa image lab nếu không cần:

    docker image rm lab/entrypoint-bad lab/entrypoint-ok

Chỉ xóa tài nguyên có đúng tên lab và đã xác nhận không còn được sử dụng. Không dùng docker system prune --volumes để dọn bài này vì phạm vi rộng hơn các tài nguyên vừa tạo.

## Bài tập đánh giá

Thực hiện trong môi trường lab riêng và nộp bằng chứng cho từng phần:

1. Tạo một container web publish sai container port; chứng minh container Running nhưng host request thất bại.
2. Dùng inspect và ss xác định port ứng dụng thực sự lắng nghe; sửa mapping và xác nhận HTTP thành công.
3. Tạo hai network riêng, đặt backend và client ở hai network khác nhau; ghi lại DNS failure.
4. Kết nối backend vào network chung, phân giải hostname và gọi HTTP thành công.
5. Tạo file trong volume với owner root và mode 600; chạy reader bằng UID khác để tái hiện Permission denied.
6. Dùng ls -ln, id và inspect xác định nguyên nhân; sửa ownership/mode theo least privilege và đọc thành công.
7. Build image có ENTRYPOINT trỏ tới file không tồn tại; lưu lỗi runtime và image config.
8. Sửa Dockerfile, bảo đảm script có shebang, LF và execute bit; xác nhận process khởi chạy.
9. Với mỗi lỗi, ghi triệu chứng, bằng chứng, giả thuyết, phép thử, sửa đổi và kết quả.
10. Cleanup đúng container, network, volume và image của lab.

Một bài làm đạt yêu cầu phải chỉ ra được bằng chứng phân biệt giữa lỗi port, DNS, permission và entrypoint; không chỉ liệt kê lệnh đã chạy.

## Ghi nhớ

Chẩn đoán container cần bắt đầu từ bằng chứng runtime. docker inspect, docker logs, docker events và docker ps -a cho biết trạng thái, cấu hình command, exit code, mount và network. Với lỗi port, đối chiếu host binding với listener thực tế; EXPOSE không chứng minh ứng dụng đang nghe port. Với lỗi DNS, kiểm tra resolver và network membership từ chính client container.

Với Permission denied, đối chiếu UID/GID của process với owner, group, mode, thư mục cha, mount option và security policy. Với lỗi entrypoint, xác minh executable path, shebang, line ending, execute bit, binary format và image architecture. Sửa đúng một nguyên nhân mỗi lần rồi chạy lại phép thử đã dùng để xác nhận.

Lab tạo bốn lỗi có kiểm soát và yêu cầu người học lưu lại triệu chứng, bằng chứng trước/sau, kết quả phép thử và cleanup. Cách làm này giúp phân biệt lỗi ở runtime, network, filesystem và process startup thay vì thay đổi cấu hình theo cảm tính.
