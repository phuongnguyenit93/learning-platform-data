# Chạy lệnh kiểm tra bằng docker exec

Khi một container đang chạy nhưng ứng dụng phản hồi lỗi, người vận hành cần biết tiến trình nào đang hoạt động, tệp cấu hình nào được nạp, service có lắng nghe đúng cổng và dữ liệu có được gắn đúng vị trí hay không. **`docker exec`** cho phép chạy một **tiến trình mới bên trong container đang chạy**, sử dụng môi trường container đó để kiểm tra trực tiếp. Đây là công cụ quan trọng trong giai đoạn quan sát và chẩn đoán của Docker Engine.

Bài học thuộc chương **Kiểm tra và nhật ký** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Khả năng chạy lệnh kiểm tra hỗ trợ người học làm việc với image, container, network, volume, Dockerfile, BuildKit và Compose; đồng thời xác minh cấu hình, quyền truy cập, giới hạn tài nguyên, vấn đề triển khai và các dấu hiệu lỗi vận hành. Ví dụ tập trung vào **Linux container** và chỉ sử dụng tài nguyên thử nghiệm có tên rõ ràng.

## 1. `docker exec` thực sự làm gì?

Cú pháp cơ bản:

```bash
docker exec [OPTIONS] CONTAINER COMMAND [ARG...]
```

Lệnh Docker CLI gửi yêu cầu tới **Docker Engine hiện được chọn**. Engine phối hợp với container runtime để khởi chạy một tiến trình bổ sung **trong các namespace, filesystem và ngữ cảnh container phù hợp**. Tiến trình đó sử dụng cùng môi trường chạy liên quan, nhưng không thay thế tiến trình chính và không tạo một container mới.

```mermaid
flowchart LR
    CLI["Docker CLI: docker exec"] --> ENG["Docker Engine"]
    ENG --> RT["Container runtime"]
    RT --> MAIN["Container đang chạy"]
    MAIN --> P1["Tiến trình chính / PID 1"]
    MAIN --> P2["Tiến trình mới: COMMAND"]
    MAIN --> FS["Filesystem và mount"]
    MAIN --> NET["Network namespace"]
    P2 --- FS
    P2 --- NET
```

Ví dụ, một container Nginx có tiến trình chính phục vụ HTTP. `docker exec` có thể mở thêm tiến trình `nginx -t` để kiểm tra cú pháp cấu hình, trong lúc Nginx chính vẫn đang phục vụ ứng dụng.

```bash
docker exec web nginx -t
```

Lệnh này giả định có container **đang chạy** tên `web` và image chứa chương trình `nginx`.

**Những điều cần phân biệt:**

| Công cụ | Đối tượng và cơ chế | Dùng khi nào? |
| --- | --- | --- |
| `docker exec` | Tạo thêm tiến trình trong container đang chạy | Kiểm tra tệp, tiến trình, DNS, cấu hình ứng dụng |
| `docker run` | Tạo và chạy **container mới** từ image | Thử image, tạo môi trường tách biệt |
| `docker start` | Khởi động container đã được tạo nhưng đang dừng | Đưa container cũ trở lại trạng thái chạy |
| `docker attach` | Gắn terminal vào luồng chuẩn của tiến trình chính/container | Quan sát/tương tác trực tiếp với tiến trình đã có |
| `docker logs` | Đọc đầu ra được logging driver lưu hoặc cung cấp | Xem lịch sử stdout/stderr của container |
| `docker inspect` | Đọc metadata và cấu hình Docker Engine ghi nhận | Kiểm tra mounts, network, image ID, environment, state |
| `docker top` | Liệt kê tiến trình container từ góc nhìn Docker/host | Xem process ngay cả khi image không có lệnh `ps` |

`docker exec` **không khởi động lại `ENTRYPOINT`/`CMD` của image**. Nó chỉ chạy lệnh được chỉ định dưới dạng một tiến trình mới. Tiến trình này phải chạy khi container còn hoạt động; nếu tiến trình chính của container kết thúc và container ngừng chạy, phiên `exec` cũng không còn môi trường để tiếp tục.

## 2. Chọn đúng container trước khi thực thi

Một Docker CLI có thể kết nối đến Engine cục bộ hoặc Engine từ xa qua context. Một tên container như `api` có thể tồn tại ở nhiều Engine. Vì vậy, trước lệnh kiểm tra, hãy xác nhận **daemon, container và trạng thái**:

```bash
docker context show
docker ps
docker ps -a
docker inspect --format \
  'name={{.Name}} id={{.Id}} status={{.State.Status}}' \
  web
```

`docker ps` chỉ liệt kê container đang chạy, còn `docker ps -a` bao gồm container đã dừng. Lệnh `docker exec` cần container ở trạng thái phù hợp để thực thi tiến trình mới, thông thường là `running`; container `exited`, `created`, `dead` hoặc đang `paused` không thể được kiểm tra như một container đang thực thi lệnh bình thường.

Nếu muốn chỉ rõ Engine từ xa cho một lệnh:

```bash
docker --context staging ps
docker --context staging exec web nginx -t
```

Tên context `staging` là ví dụ; cần tồn tại và trỏ đúng Engine được phép thao tác. `docker exec` thực thi lệnh **trên daemon/container đích**, chứ không thực thi chương trình cục bộ trên laptop. Vì vậy, file, network, đường dẫn mount và công cụ bên trong container đích có thể khác hoàn toàn máy chạy CLI.

Không cần `docker exec` chỉ để lấy các metadata đã có bằng `docker inspect`; kiểm tra cấu hình trước khi truy cập bên trong thường giúp tránh lệnh không cần thiết.

## 3. Chế độ tương tác: `-i`, `-t` và `-it`

Hai tùy chọn thường gặp:

- `-i` hoặc `--interactive`: giữ luồng **stdin** mở để có thể nhập dữ liệu cho tiến trình.
- `-t` hoặc `--tty`: cấp một **pseudo-TTY** cho tiến trình.
- `-it`: kết hợp cả hai, thường dùng để mở terminal tương tác trong container.

Ví dụ:

```bash
# Mở shell tương tác trong container có /bin/sh
docker exec -it web sh

# Cùng mục đích khi image có Bash
docker exec -it web bash
```

Lệnh `bash` **không luôn có sẵn**. Các image tối giản dựa trên Alpine thường có `sh` nhưng không có `bash`; image distroless hoặc `scratch` có thể không chứa shell nào.

| Cách chạy | Tình huống phù hợp | Đặc điểm |
| --- | --- | --- |
| `docker exec web ls /` | Lệnh một lần, không cần nhập | Không cấp TTY, dễ dùng trong script |
| `docker exec -i web sh` | Nhập lệnh/script qua stdin | Giữ stdin nhưng không cấp TTY |
| `docker exec -t web ...` | Chương trình cần TTY nhưng không cần giữ stdin tương tác | Có thể gặp lỗi nếu môi trường gọi không hỗ trợ terminal |
| `docker exec -it web sh` | Người vận hành thao tác trực tiếp qua shell | Nhập lệnh và nhìn kết quả trong phiên tương tác |
| `docker exec -d web COMMAND` | Chạy tiến trình mới ở chế độ tách nền | Không chờ/thu trực tiếp output như lệnh thường |

**Trong CI/CD hoặc pipeline thu log**, thường nên tránh `-t` nếu không thực sự cần terminal: pseudo-TTY có thể thay đổi định dạng output, kết hợp luồng stdout/stderr và gây lỗi `the input device is not a TTY` khi môi trường thực thi không có TTY phù hợp.

Khi vào shell, dùng `exit` để kết thúc **shell vừa tạo**, không phải dừng toàn bộ container:

```sh
exit
```

Đừng nhầm với `docker attach`: với `attach`, bạn kết nối đến tiến trình container đã có; việc nhập điều khiển hoặc gửi signal có thể ảnh hưởng tiến trình chính theo cấu hình terminal và Docker CLI.

## 4. Thực hành: kiểm tra Nginx bằng `docker exec`

Ví dụ dưới đây tạo một container Nginx riêng chỉ để thực hành, sau đó dùng `exec` để quan sát service, tệp cấu hình và kết nối mạng nội bộ.

**Điều kiện:** Docker Engine hoặc Docker Desktop hỗ trợ Linux containers, có quyền dùng CLI và tải được `nginx:alpine`. Trước khi chạy, bảo đảm không có container quan trọng trùng tên `exec-lab`.

### Bước 1. Tạo container

```bash
docker run -d \
  --name exec-lab \
  nginx:alpine

docker ps --filter "name=^/exec-lab$"
```

Không cần `-p` vì ta sẽ kiểm tra kết nối HTTP **bên trong container**; ví dụ không công bố cổng ra host. `nginx:alpine` có Nginx, BusyBox và shell `sh` phù hợp với các bước thực hành. Nội dung có thể thay đổi theo tag và phiên bản image được tải.

### Bước 2. Xem danh sách tiến trình

```bash
docker exec exec-lab ps
docker top exec-lab
```

Lệnh đầu chạy chương trình `ps` **trong container**, quan sát các PID theo namespace tương ứng. Lệnh sau gọi Docker Engine để liệt kê tiến trình container; kết quả có thể có cách đánh số hoặc định dạng khác và không phụ thuộc công cụ `ps` trong image. Khi debug, sử dụng kết hợp để nhận biết tiến trình chính và worker Nginx.

### Bước 3. Kiểm tra file và cấu hình Nginx

```bash
docker exec exec-lab ls -l /etc/nginx
docker exec exec-lab nginx -t
docker exec exec-lab cat /etc/nginx/nginx.conf
```

`nginx -t` kiểm tra cú pháp và khả năng truy cập những file cần thiết của cấu hình Nginx; nếu lệnh báo thành công thì **chỉ chứng minh kết quả kiểm tra cấu hình**, không chứng minh hệ thống bên ngoài truy cập được service.

Cẩn trọng khi in toàn bộ tệp cấu hình production: một số tệp có thể chứa thông tin nhạy cảm như credential hoặc đường dẫn bí mật. Trong vận hành thực tế, chỉ đọc các phần cần thiết và tránh sao chép nội dung nhạy cảm vào hệ thống log chung.

### Bước 4. Kiểm tra HTTP từ bên trong

```bash
docker exec exec-lab wget -qO- http://127.0.0.1:80/
```

Lệnh thực thi HTTP request từ **network namespace của container** tới Nginx đang lắng nghe bên trong. Nếu nhận được HTML mặc định, Nginx có thể phục vụ HTTP tại loopback của container.

**Không suy ra** người dùng ngoài host có thể truy cập website: bài thực hành chưa công bố cổng `-p`, và trạng thái mạng bên ngoài còn phụ thuộc Docker network, DNS, route, firewall và reverse proxy.

### Bước 5. Mở shell kiểm tra thủ công

```bash
docker exec -it exec-lab sh
```

Bên trong shell:

```sh
pwd
id
ls -l /usr/share/nginx/html
exit
```

Lệnh `exit` chỉ đóng shell vừa mở. Kiểm tra rằng container vẫn chạy:

```bash
docker ps --filter "name=^/exec-lab$"
```

### Bước 6. Dọn dẹp

```bash
docker stop exec-lab
docker rm exec-lab
```

Dừng có thời gian chờ rồi xóa **đúng container thử nghiệm**. Không sử dụng lệnh xóa hàng loạt container từ bộ lọc tùy tiện trong môi trường có service thực.

## 5. Thay đổi user, thư mục làm việc và biến môi trường cho một lệnh

`docker exec` có các tùy chọn thay đổi **ngữ cảnh của tiến trình kiểm tra**, không phải thay đổi toàn bộ cấu hình container.

### 5.1. `--user` hoặc `-u`

Mặc định tiến trình `exec` chạy theo cấu hình người dùng mà Docker áp dụng cho container, trừ khi có ghi đè. Có thể chỉ định UID, tên người dùng hoặc UID:GID phù hợp:

```bash
# Quan sát danh tính tiến trình kiểm tra theo cấu hình mặc định
docker exec exec-lab id

# Chỉ định tài khoản root riêng cho lệnh kiểm tra
docker exec --user 0 exec-lab id
```

Ví dụ thứ hai chỉ minh họa cách tùy chọn hoạt động, **không khuyến nghị nâng quyền tùy tiện trong production**. Dù tiến trình chính của container có thể đang chạy với user không phải root, người có quyền điều khiển Docker daemon thường có thể thực hiện nhiều thao tác đặc quyền trong container. Quyền thực tế còn phụ thuộc user namespace, capabilities, filesystem, seccomp và cấu hình runtime.

Nếu chỉ cần kiểm tra quyền truy cập của ứng dụng, hãy thử với UID/GID ứng dụng đang sử dụng. Chạy lệnh kiểm tra với UID 0 có thể che giấu lỗi permission mà chính tiến trình ứng dụng gặp phải.

### 5.2. `--workdir` hoặc `-w`

Chọn thư mục làm việc ban đầu cho tiến trình mới:

```bash
docker exec --workdir /usr/share/nginx/html exec-lab pwd
docker exec -w /usr/share/nginx/html exec-lab ls -l
```

Đường dẫn phải tồn tại và truy cập được theo quyền của tiến trình. Tùy chọn này không chuyển thư mục làm việc của Nginx đang chạy; nó chỉ ảnh hưởng tiến trình `pwd`/`ls` do `exec` khởi chạy.

### 5.3. `--env` hoặc `-e`

Chỉ định biến môi trường bổ sung hoặc ghi đè **cho tiến trình mới**:

```bash
docker exec --env DIAG_MODE=1 exec-lab printenv DIAG_MODE
```

Kết quả kỳ vọng là `1`. Giá trị biến `DIAG_MODE` không được áp dụng ngược cho tiến trình Nginx chính và không thay đổi biến môi trường đã gắn với container khi tạo.

Docker CLI còn hỗ trợ `--env-file` trong các phiên bản có tùy chọn này để đặt biến cho tiến trình exec. Tuy nhiên, dù dùng `-e` hay tệp biến môi trường, không truyền password/token vào lệnh được lưu trong shell history hoặc công cụ giám sát khi có giải pháp secrets phù hợp.

### 5.4. Tham số thuộc đúng lệnh nào?

```bash
docker exec --user 0 --workdir /tmp --env DEBUG=1 exec-lab sh
```

Ở đây `--user`, `--workdir`, `--env` được Docker CLI xử lý **trước tên container**. `sh` nằm sau tên container là **chương trình trong container**. Cấu hình này không làm Docker daemon hoặc toàn bộ container đổi user, working directory hay environment.

Không đặt các tùy chọn của Docker CLI sau tên chương trình rồi mong CLI áp dụng chúng cho Engine; khi đó chúng có thể trở thành tham số của chương trình được chạy.

## 6. Khi cần pipe, redirect hoặc chuỗi lệnh

Docker CLI không tự cung cấp một shell để diễn giải dấu `|`, `>`, `&&` bên trong container. Ví dụ:

```bash
docker exec exec-lab ps
```

chạy trực tiếp một chương trình. Nếu thêm pipe ở terminal host như:

```bash
docker exec exec-lab ps | grep nginx
```

thì `grep` chạy **ở máy host** (khi host có `grep`), còn `ps` chạy trong container. Điều này có thể phù hợp để lọc output, nhưng phải nhận biết ranh giới thực thi.

Muốn pipe và redirect **bên trong container**, gọi shell ở container:

```bash
docker exec exec-lab sh -c 'ps | grep nginx'
docker exec exec-lab sh -c 'ls -l /etc/nginx > /tmp/nginx-files.txt'
docker exec exec-lab cat /tmp/nginx-files.txt
```

Các câu lệnh này giả định image có `sh` và `grep`. Ví dụ redirect ghi file `/tmp/nginx-files.txt` vào **filesystem của container**; file sẽ có thể tồn tại qua `stop/start` cùng container nhưng không được bảo đảm còn sau khi xóa và tạo lại container, trừ khi được đặt trong volume/bind mount.

Quoting khác nhau giữa Bash, PowerShell và Windows CMD. Khi viết script tự động hóa đa nền tảng, hãy xác định rõ lớp shell nào diễn giải ký tự đặc biệt (host hay container) và kiểm thử quoting, nhất là với dấu `$`, nháy đơn/đôi và đường dẫn chứa khoảng trắng.

**Lưu ý:** sử dụng `docker exec` để chỉnh sửa file đang chạy chỉ nên là bước chẩn đoán có chủ đích. Nếu sửa cấu hình ứng dụng bằng tay, thay đổi đó có thể bị mất khi container được tạo lại và khiến production lệch khỏi Dockerfile/Compose/IaC đã được duyệt.

## 7. `docker exec` và kiểm tra tiến trình, mạng, volume

Bên cạnh Nginx, các lệnh sau minh họa những nhóm kiểm tra phổ biến; cần thay `CONTAINER` bằng ID/tên thực tế và bảo đảm image có lệnh tương ứng.

| Mục tiêu | Ví dụ | Cần diễn giải |
| --- | --- | --- |
| Kiểm tra user hiện tại | `docker exec CONTAINER id` | UID/GID của tiến trình kiểm tra, không tự chứng minh quyền mọi tiến trình |
| Danh sách tiến trình | `docker exec CONTAINER ps` | Các PID mà công cụ trong container nhìn thấy |
| Kiểm tra hostname | `docker exec CONTAINER hostname` | Hostname theo UTS namespace |
| Xem DNS resolver | `docker exec CONTAINER cat /etc/resolv.conf` | Cấu hình resolver mà tiến trình container đọc |
| Xem thông tin mount | `docker exec CONTAINER cat /proc/self/mountinfo` | Mount theo góc nhìn tiến trình mới |
| Xem ánh xạ UID | `docker exec CONTAINER cat /proc/self/uid_map` | Ánh xạ danh tính của tiến trình |
| Kiểm tra tệp dữ liệu | `docker exec CONTAINER ls -ld /data` | Quyền/khả năng nhìn thấy đường dẫn `/data` |
| Kiểm tra endpoint nội bộ | `docker exec CONTAINER wget -qO- http://127.0.0.1:8080/` | Ứng dụng có phản hồi ở loopback/cổng trong container, khi có `wget` |
| Xem cgroup | `docker exec CONTAINER cat /proc/self/cgroup` | Vị trí cgroup được nhìn thấy, không phải bản báo cáo toàn bộ giới hạn |

Kiểm tra mạng cần phân biệt hai chiều:

- **Bên trong container:** request tới `127.0.0.1` của container xác minh listener nội bộ; truy vấn tên service giúp kiểm tra DNS giữa container trên Docker network thích hợp.
- **Từ host hoặc bên ngoài:** cần kiểm tra port publish, firewall, route, proxy và load balancer. Có thể dùng `docker port CONTAINER`, `docker inspect` hoặc công cụ mạng ở host; chỉ nhìn `docker exec` chưa đủ.

Kiểm tra volume tương tự: `docker exec ... ls /data` chỉ chứng minh container thấy đường dẫn đó. Để biết nó là **named volume, bind mount hay lớp ghi của container**, cần đối chiếu:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER
```

Các vấn đề permission trong volume có thể phụ thuộc UID/GID, mount option, rootless/user namespace, chính sách LSM và loại filesystem của host.

## 8. Container tối giản không có shell hoặc công cụ chẩn đoán

Một lỗi thường gặp:

```text
exec: "bash": executable file not found in $PATH
```

Đây có thể đơn giản là image **không cài Bash**. Thử `sh` khi phù hợp:

```bash
docker exec -it CONTAINER sh
```

Nhưng một số image production cố tình không chứa shell, package manager hoặc `ps`, `curl`, `wget`. Điều này thường giúp giảm thành phần cần bảo trì và bề mặt tấn công. Không nên sửa image production chỉ để thêm công cụ chẩn đoán nếu quy trình có giải pháp ít tác động hơn.

Các lựa chọn tùy môi trường:

1. **Ưu tiên quan sát bên ngoài:** `docker inspect`, `docker logs`, `docker top`, `docker stats`, `docker events`, healthcheck và telemetry.
2. **Thực thi chương trình đã có trong image:** nếu image không có shell nhưng chứa binary ứng dụng có lệnh status/check riêng, có thể dùng `docker exec CONTAINER /path/to/app healthcheck`.
3. **Debug bằng công cụ nền tảng hỗ trợ:** một số phiên bản Docker cung cấp `docker debug` hoặc tiện ích debug với bộ công cụ riêng; kiểm tra khả năng hỗ trợ, quyền và chính sách trước khi dùng.
4. **Tạo môi trường debug tương đương:** dựng một container thử nghiệm từ image phù hợp hoặc môi trường staging có công cụ quan sát, đồng thời tránh truy cập dữ liệu nhạy cảm không cần thiết.

Không thể `docker exec` một chương trình **không tồn tại trong filesystem/container runtime**; Docker CLI không tự tải hay cài binary bên ngoài. `docker exec -it ... bash` thất bại không có nghĩa Docker Engine hoặc namespace bị lỗi.

## 9. Giới hạn và rủi ro khi dùng `docker exec`

`docker exec` hữu ích nhưng có tác động thực tế lên ứng dụng đang chạy. Một lệnh tưởng như chỉ kiểm tra có thể tiêu thụ CPU, bộ nhớ, mở file, kết nối database hoặc làm thay đổi trạng thái.

### 9.1. Lệnh kiểm tra cũng dùng tài nguyên của container

Tiến trình bổ sung thường thuộc phạm vi resource control của container. Chạy `find` trên cây dữ liệu rất lớn, `grep` trên file log hàng chục GB hay chương trình kiểm tra tạo nhiều child process có thể làm tăng CPU/memory, gây timeout hoặc ảnh hưởng giới hạn cgroups. Khi điều tra tình trạng OOM, tránh chạy một công cụ debug quá nặng ngay trong container đang thiếu bộ nhớ.

### 9.2. Không mặc định chạy với quyền cao hơn

`docker exec --privileged` có thể thay đổi giới hạn đặc quyền của tiến trình exec khi runtime hỗ trợ; `docker exec -u 0` yêu cầu chạy với UID root bên trong. Đừng sử dụng chúng làm bước kiểm tra đầu tiên. Trước hết, thử lệnh đọc dưới quyền phù hợp với ứng dụng và kiểm tra quyền mà container đã được cấp.

Người có quyền truy cập Docker daemon có thể điều khiển container, đọc mount hoặc tác động đến host khi daemon chạy đặc quyền và cấu hình không hạn chế; vì vậy **quyền gọi `docker exec` phải được quản lý như quyền quản trị nhạy cảm**.

### 9.3. Không xem container như máy chủ để sửa thủ công lâu dài

Thay đổi bằng `docker exec`, ví dụ chỉnh một file cấu hình trong lớp ghi, thường không phản ánh vào Dockerfile, Compose hay image nguồn. Khi container bị xóa/tạo lại, phần sửa đó có thể mất. Đối với bản sửa chính thức, cập nhật mã nguồn hoặc cấu hình quản lý, build lại image khi cần rồi triển khai theo quy trình.

Dữ liệu trong volume có vòng đời riêng và có thể bị thay đổi lâu dài khi `exec` ghi vào mount. Đọc/ghi file trong volume production cần tuân theo quy trình backup và quyền truy cập của hệ thống.

### 9.4. Khi kết quả rỗng chưa chắc dịch vụ khỏe

`docker exec CONTAINER true` trả mã thoát `0` chỉ cho thấy có thể chạy chương trình `true` trong container đó. Nó không chứng minh API phục vụ request, database ổn định hay service qua load balancer đã sẵn sàng. Hãy kết hợp healthcheck, log ứng dụng, endpoint readiness và metrics.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng / lỗi | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `container ... is not running` | Container đã `exited`, chưa chạy hoặc đang restart | `docker ps -a`, `docker inspect .State`, `docker logs` |
| `Container ... is paused` | Tiến trình container đang bị đóng băng | Xem trạng thái; `docker unpause` theo quyền quản trị rồi kiểm tra |
| `executable file not found in $PATH` | Thiếu binary hoặc PATH không chứa lệnh | Kiểm tra image và chương trình có sẵn; dùng đường dẫn tuyệt đối nếu đúng |
| `bash: not found` hoặc lỗi tương đương | Image tối giản chỉ có `sh` hoặc không có shell | Thử `sh`, dùng lệnh trực tiếp hoặc công cụ debug bên ngoài |
| `permission denied` khi đọc file | User thực thi không có quyền, mount/read-only/LSM hạn chế | `id`, quyền tệp, `.Mounts`, `--user`, cấu hình bảo mật |
| `the input device is not a TTY` | Chạy `-t` trong CI/pipeline không có terminal tương thích | Bỏ `-t` khi không cần giao diện tương tác |
| Lệnh trong `exec` trả lỗi khác 0 | Công cụ trong container thất bại, không nhất thiết Docker Engine hỏng | Đọc stderr, exit code và ý nghĩa của chính công cụ |
| `docker exec` treo | Lệnh đang đợi input, I/O, network hoặc tài nguyên | Xem `-i`, lệnh chính, `docker stats`, timeout công cụ và log |
| Lệnh chạy trên container khác mong muốn | Docker context/Engine hoặc tên container sai | `docker context show`, `docker ps`, inspect ID |
| Chạy lệnh HTTP trong container thành công nhưng không truy cập từ host | Không publish port, firewall, route, proxy hoặc cấu hình listener | Kiểm tra `docker port`, `docker inspect`, network, kết nối từ host |
| `docker exec` không thấy dữ liệu mong muốn | Sai đường dẫn, volume chưa mount, permission hoặc môi trường khác | Xem `.Mounts`, `pwd`, `ls`, UID/GID, context |
| Tiến trình chính thoát khi đang `exec` | Vòng đời tiến trình bổ sung phụ thuộc container còn chạy | Điều tra exit code, `docker events` và logs của PID 1 |

### Kiểm tra mã thoát của lệnh

Lệnh không tương tác có thể trả exit code của chương trình chạy trong container:

```bash
docker exec exec-lab nginx -t
```

Trong shell Bash, dùng `echo $?` ngay sau lệnh để xem mã thoát. Trong PowerShell, dùng `$LASTEXITCODE`. Việc lệnh trả khác `0` có thể do lỗi ứng dụng/cú pháp/permission, hoặc không tạo được tiến trình trong container; hãy đọc thông báo lỗi để phân biệt.

Khi dùng `-d`, Docker tách việc chạy tiến trình nên bạn không có cùng luồng stdout/stderr và mã thoát đồng bộ của chương trình như khi gọi bình thường. Đối với kiểm tra sức khỏe và automation cần kết quả rõ ràng, ưu tiên chế độ không tách nền.

## 11. `docker exec` trong Docker Compose

Compose quản lý các container theo **project** và **service name**. Để chạy lệnh kiểm tra trên một service:

```bash
docker compose ps
docker compose exec web nginx -t
```

Ví dụ giả định Compose project đã chạy và có service `web` sử dụng Nginx. Với Compose, bạn tham chiếu **service** thay cho tên container được Compose tự sinh.

Điểm khác về giao diện:

- `docker exec` gọi trực tiếp một container bằng ID hoặc tên.
- `docker compose exec` tìm container của service trong project Compose đang chọn.
- Trong nhiều phiên bản Compose, `docker compose exec` **cấp TTY mặc định**; dùng `-T` để tắt TTY trong script/CI nếu cần.
- Nếu một service có nhiều replica, có thể cần chỉ định index bằng `--index` để chọn instance cụ thể, tùy phiên bản Compose.

Ví dụ:

```bash
docker compose exec -T web nginx -t
docker compose exec -T web cat /etc/nginx/nginx.conf
```

Chỉ dùng lệnh khi service hiện hữu và đang chạy; lệnh `docker compose exec` không tự tạo hoặc khởi động service đã dừng. Khi thay đổi cấu hình Compose, `exec` không cập nhật các container hiện có; phải sử dụng quy trình `docker compose up` phù hợp để tạo lại service nếu cần.

Với Docker context từ xa, cả `docker exec` và Compose exec sẽ làm việc với **Docker Engine được chọn**. Luôn kiểm tra endpoint trước khi thao tác lên môi trường staging/production.

## 12. Quy trình kiểm tra một container gặp lỗi

Giả sử ứng dụng web báo HTTP 502 từ reverse proxy trong khi Docker ghi container là `running`. Một trình tự điều tra giúp thu thập bằng chứng mà ít gây tác động:

```mermaid
flowchart TD
    A["Xác định Docker context và container ID"] --> B["docker ps / inspect: trạng thái, image, mount, network"]
    B --> C["docker logs: lỗi ứng dụng và thời điểm"]
    C --> D{"Có thể chạy lệnh trong container?"}
    D -->|Có| E["docker exec: tiến trình, config, listener, DNS, file"]
    D -->|Không| F["docker top / stats / inspect / telemetry"]
    E --> G["Thử endpoint nội bộ, đối chiếu host và proxy"]
    F --> G
    G --> H["Xác định nguyên nhân, sửa cấu hình nguồn và triển khai"]
```

Cách áp dụng:

1. **Xác nhận đích:** `docker context show`, `docker ps`, container ID và môi trường.
2. **Xem trạng thái:** `docker inspect` để biết container `running`, exit code, health, cổng publish, network và mounts.
3. **Đọc log:** `docker logs --timestamps --tail 100 CONTAINER` nếu logging driver hỗ trợ.
4. **Kiểm tra từ trong container:** `docker exec CONTAINER ...` chạy các lệnh chỉ đọc như `ps`, `id`, `nginx -t`, `cat /etc/resolv.conf`, hoặc công cụ request đến localhost nếu image có.
5. **Đối chiếu từ bên ngoài:** thử network, route, port publish, reverse proxy, chứng chỉ hoặc dependency theo kiến trúc.
6. **Khắc phục có kiểm soát:** sửa Dockerfile, Compose, cấu hình hoặc dependency nguồn; tạo lại container khi cần thay đổi image/runtime thay vì chỉ sửa thủ công bằng `exec`.
7. **Xác minh sau khắc phục:** healthcheck, log, metrics, request thực tế và tài nguyên.

`docker exec` cung cấp một góc nhìn **ngay bên trong container**, nhưng không thay thế quan sát hệ thống từ Engine, host và người dùng cuối.

## 13. Tự kiểm tra kiến thức

1. `docker exec` khác `docker run` và `docker attach` ở điểm nào?
2. Vì sao `docker exec CONTAINER sh` có thể thất bại dù container đang chạy bình thường?
3. `-i`, `-t` và `-it` có ý nghĩa gì? Vì sao không nên luôn dùng `-it` trong CI?
4. `docker exec --user 0 CONTAINER id` có làm tiến trình chính của container chuyển sang root không?
5. Tùy chọn `--workdir` và `--env` tác động đến phạm vi nào của container?
6. Khi chạy `docker exec CONTAINER ps | grep nginx`, `grep` thực thi trên host hay trong container? Làm sao pipe bên trong?
7. Kết quả request `http://127.0.0.1:80` thành công từ `docker exec` có chứng minh host ngoài truy cập được Nginx không?
8. `docker exec CONTAINER ls /data` có đủ chứng minh `/data` đang nằm trong named volume không? Cần xem thêm gì?
9. Vì sao sửa tệp cấu hình bằng `docker exec` có thể mất tác dụng khi container được tạo lại?
10. Khi image distroless không có shell, bạn có những cách nào để thu thập thông tin khác?
11. Tại sao cần kiểm tra context/daemon trước lệnh `docker exec` trong môi trường nhiều máy chủ?
12. Trong Compose, `docker compose exec -T web ...` khác `docker exec` ở cách chọn đối tượng và hành vi TTY thế nào?
13. Nếu `docker exec CONTAINER true` trả mã `0`, có thể kết luận ứng dụng hoàn toàn khỏe mạnh không?
14. Một lệnh kiểm tra nặng có thể khiến container đạt giới hạn CPU/bộ nhớ không? Vì sao?

**Ghi nhớ:** `docker exec` chạy **một tiến trình bổ sung trong container đang chạy** để kiểm tra filesystem, tiến trình, mạng và cấu hình ứng dụng. Hãy chọn đúng Engine/container, biết khi nào cần `-i`/`-t`, dùng `--user`/`--workdir`/`--env` đúng phạm vi, ưu tiên lệnh ít tác động và đối chiếu với `docker inspect`, `docker logs`, metrics cùng kết quả phục vụ thực tế.
