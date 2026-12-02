# Tmpfs cho dữ liệu tạm và giới hạn bảo vệ dữ liệu nhạy cảm

Khi một ứng dụng trong container cần tạo file tạm, cách đơn giản nhất là ghi vào `/tmp` hoặc một thư mục tương tự. Nhưng nếu đường dẫn ấy thuộc **writable layer của container**, dữ liệu có thể được ghi xuống bộ lưu trữ của Docker Engine, tồn tại trong suốt vòng đời container và trở thành đối tượng phải quản lý khi điều tra, sao lưu hoặc dọn dẹp.

**Tmpfs mount** cho phép ứng dụng dùng một thư mục nằm trên **filesystem tạm do kernel Linux quản lý**, thay vì dùng lớp ghi container hay một named volume bền vững. Đây là lựa chọn hữu ích cho file trung gian, dữ liệu làm việc ngắn hạn và một số nội dung nhạy cảm **không cần tồn tại sau khi container dừng**.

Tuy nhiên, cần hiểu giới hạn: tmpfs **không bảo đảm dữ liệu chỉ nằm trong chip RAM, không bao giờ xuất hiện trên đĩa hoặc không thể bị đọc bởi quản trị viên host**. Kernel có thể đẩy trang tmpfs vào swap nếu chính sách hệ thống cho phép; dữ liệu vẫn có thể xuất hiện trong bộ nhớ tiến trình, log, core dump hoặc được sao chép sang nơi lưu trữ khác. Tmpfs là **một cơ chế lưu trữ tạm**, không phải thay thế hoàn toàn cho Docker secrets, secret manager, mã hóa và kiểm soát quyền truy cập.

Bài thuộc chương **Bind mount và tmpfs** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Người học sẽ kết nối cơ chế filesystem của Docker Engine với kiến trúc container, tài nguyên memory/cgroup, Docker Compose và các biện pháp bảo mật khi đóng gói/triển khai ứng dụng bằng Dockerfile, BuildKit.

## 1. Mô hình: dữ liệu tạm được lưu ở đâu?

Một container có thể nhìn thấy nhiều kiểu filesystem dưới cùng một cây thư mục.

~~~mermaid
flowchart TB
    APP["Ứng dụng trong container"] --> W["/app/output<br/>writable layer"]
    APP --> T["/run/work<br/>tmpfs mount"]
    APP --> V["/data<br/>named volume"]
    APP --> B["/host-config<br/>bind mount"]
    W --> WD["Docker storage driver<br/>lưu trữ lớp ghi"]
    T --> K["Linux kernel tmpfs<br/>memory + có thể swap"]
    V --> VD["Volume driver/backend"]
    B --> HD["Đường dẫn trên Docker daemon host"]
~~~

Bốn đường dẫn trong container có thể trông giống nhau khi chạy `ls`, nhưng cơ chế lưu trữ và vòng đời hoàn toàn khác nhau.

| Cơ chế | Nguồn lưu trữ | Giữ dữ liệu sau khi container dừng/xóa? | Có thể chia sẻ? | Mục đích thường gặp |
| --- | --- | --- | --- | --- |
| Writable layer | Lớp ghi riêng của container | Khi chỉ dừng container, thường còn; khi xóa container, lớp ghi bị loại bỏ | Không phải kho chung giữa các container | File tạm thông thường |
| Named volume | Vùng lưu trữ do Docker quản lý | Thường có, độc lập với container | Có thể mount vào nhiều container khi backend cho phép | Database, uploads, dữ liệu ứng dụng |
| Bind mount | File/thư mục trên Docker daemon host | Theo vòng đời file host | Có thể dùng chung đường dẫn host | Phát triển, cấu hình, tích hợp host |
| **Tmpfs mount** | Filesystem tạm do Linux kernel quản lý | **Không**; nội dung mất khi mount bị gỡ/container dừng | Mount tmpfs riêng của container, không phải volume chia sẻ Docker | Scratch data, file tạm cần giới hạn tồn tại |

**Mấu chốt:** chọn tmpfs khi **mất dữ liệu sau khi container dừng là hành vi chấp nhận được**. Nếu mất dữ liệu làm hỏng nghiệp vụ, cần volume, database hoặc storage bền vững thích hợp.

### 1.1. Tmpfs khác bộ nhớ heap của ứng dụng

Tmpfs là **filesystem có đường dẫn**: ứng dụng mở, ghi, đọc và xóa file bằng API filesystem bình thường. Nó không giống việc lưu nội dung trong biến, heap hoặc một cấu trúc dữ liệu trong tiến trình.

- Ứng dụng có thể ghi `/run/work/item.tmp` bằng các hàm file I/O.
- Tiến trình khác trong cùng container có quyền phù hợp cũng có thể truy cập file đó.
- Page cache và các trang dữ liệu của tmpfs được Linux kernel quản lý; mức sử dụng có thể chịu giới hạn memory/cgroup.
- File có thể được kernel đưa vào swap tùy cấu hình; không được suy ra “tmpfs” đồng nghĩa “không bao giờ đụng tới disk”.

### 1.2. Linux container và giới hạn nền tảng

Docker tmpfs mounts chủ yếu áp dụng cho **Linux containers**. Với Docker Desktop trên macOS/Windows, Docker Engine Linux thường chạy trong VM: tmpfs nằm trong hệ thống Linux của VM/daemon, không phải một thư mục RAM filesystem trực tiếp trên máy desktop.

Nếu đang sử dụng **Windows containers**, không giả định cú pháp tmpfs và hành vi Linux hoạt động như ví dụ. Trước khi áp dụng, kiểm tra loại container runtime, Docker Engine và phiên bản Compose/BuildKit tương ứng.

## 2. Vòng đời của tmpfs: biến mất khi nào?

Để hiểu tmpfs, theo dõi một container từ lúc tạo đến lúc dừng.

~~~mermaid
flowchart LR
    A["docker run<br/>tạo container + mount tmpfs"] --> B["Ứng dụng ghi file tạm"]
    B --> C["Container đang chạy<br/>file truy cập được"]
    C --> D["docker stop / container dừng"]
    D --> E["Tmpfs mount bị gỡ<br/>dữ liệu tạm mất"]
    E --> F["docker start / restart<br/>mount mới, trống"]
~~~

### 2.1. Stop và restart không giữ nội dung tmpfs

Khác với named volume, dữ liệu trong tmpfs mount **không được giữ qua lần dừng container**. Khi container được chạy lại, Docker tạo lại mount tạm, không khôi phục file đã ghi ở phiên chạy trước.

Vì vậy:

- `docker stop` làm dữ liệu tmpfs không còn được sử dụng khi mount bị gỡ.
- `docker start` không mang lại file tmpfs cũ.
- `docker restart` cũng không phải biện pháp bảo toàn dữ liệu tạm.
- Restart policy `always` hoặc `unless-stopped` không biến tmpfs thành storage bền vững.
- `docker rm` xóa container; tmpfs không phải named volume cần xóa thủ công sau đó.

Điều này là **một tính năng** cho dữ liệu thực sự tạm, nhưng là **sự cố nghiêm trọng** nếu dùng tmpfs cho transaction chưa commit, cơ sở dữ liệu, uploads chưa được chuyển sang storage bền vững hoặc cache bắt buộc để ứng dụng khởi động.

### 2.2. Có thể tmpfs tồn tại khi process ứng dụng bị lỗi?

Không được dùng một quy tắc đơn giản kiểu “ứng dụng crash thì toàn bộ dữ liệu tự được xóa ngay”. Mấu chốt là **vòng đời mount/container thực tế**. Nếu ứng dụng phụ chết nhưng container vẫn chạy hoặc một process khác còn quyền truy cập, file tmpfs có thể vẫn ở đó. Nếu container dừng và mount bị gỡ, dữ liệu không được bảo toàn cho lần chạy tiếp theo.

Đối với ứng dụng cần xóa dữ liệu sau từng request/session, **tự xóa file đúng lúc** vẫn cần thiết; không chỉ trông chờ container dừng.

### 2.3. Dữ liệu tạm không đồng nghĩa tự động được xóa an toàn khỏi mọi bộ nhớ

Sau khi file bị xóa hoặc mount bị gỡ, không còn đường dẫn bình thường để đọc nội dung qua filesystem đó. Tuy nhiên, không thể từ việc xóa mount mà khẳng định mọi byte đã được xóa an toàn khỏi swap, dump, bộ nhớ kernel hoặc các bản sao mà chương trình/host từng tạo.

**Khi đánh giá bí mật:** giới hạn vòng đời file là một biện pháp; chống truy xuất dữ liệu bộ nhớ và bản sao cần thêm kiểm soát ở host, kernel, ứng dụng và pipeline.

## 3. Cú pháp Docker CLI: --tmpfs và --mount type=tmpfs

Docker cho phép tạo tmpfs mount khi chạy container. Hai cách khai báo phổ biến:

~~~bash
# Cú pháp gọn; hỗ trợ một số tùy chọn mount Linux
docker run --rm --tmpfs /run/work alpine:3.21 \
  sh -c 'echo hello > /run/work/data.tmp; cat /run/work/data.tmp'

# Cú pháp --mount tường minh
docker run --rm \
  --mount type=tmpfs,target=/run/work \
  alpine:3.21 \
  sh -c 'echo hello > /run/work/data.tmp; cat /run/work/data.tmp'
~~~

Cả hai chạy Alpine trên Linux containers, tạo một vùng tmpfs tại `/run/work`, ghi file rồi đọc lại **trong cùng phiên chạy container**. Do `--rm` xóa container sau khi command kết thúc, file chỉ tồn tại trong thời gian mount còn hoạt động.

### 3.1. Cú pháp --mount có giới hạn dung lượng và mode

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/run/private,tmpfs-size=16777216,tmpfs-mode=0700 \
  alpine:3.21 \
  sh -c 'printf "temporary\n" > /run/private/note.txt; cat /run/private/note.txt'
~~~

Trong ví dụ:

- `type=tmpfs`: nguồn là Linux tmpfs, không phải `type=volume` hay `type=bind`.
- `target=/run/private`: vị trí mount trong container.
- `tmpfs-size=16777216`: giới hạn dung lượng filesystem tmpfs được cấu hình, ở đây là **16 MiB** theo đơn vị byte của tùy chọn.
- `tmpfs-mode=0700`: quyền truy cập dự kiến trên thư mục gốc tmpfs. Đây là *directory mode*, không tự làm mọi file tạo bên trong có mode `0600`.
- `--rm`: chỉ áp dụng cho container thí nghiệm, không cần thiết để tmpfs mất tính bền vững.

**Giới hạn size không phải lượng RAM đặt trước.** Tmpfs có thể tiêu thụ ít hơn hoặc gần mức giới hạn tùy số trang được ghi. Nó cũng chịu giới hạn và điều kiện thực tế của host/cgroup. Nếu ứng dụng ghi quá giới hạn, thao tác ghi có thể lỗi `No space left on device` dù Docker host vẫn còn dung lượng đĩa vật lý.

### 3.2. --tmpfs với noexec, nosuid, nodev

Cú pháp `--tmpfs` hỗ trợ các tùy chọn mount Linux bổ sung, tùy Docker Engine/kernel:

~~~bash
docker run --rm \
  --tmpfs /run/private:rw,noexec,nosuid,nodev,size=16m,mode=0700 \
  alpine:3.21 \
  sh -c 'echo hello > /run/private/item; cat /run/private/item'
~~~

Các flag phổ biến:

| Tùy chọn | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `rw` | Cho phép ghi tại mount | Vẫn chịu UID/GID và permissions |
| `size=16m` | Giới hạn dung lượng của tmpfs | Không phải giới hạn tổng memory của container |
| `mode=0700` | Quyền của thư mục gốc mount | Không quyết định quyền mọi file về sau |
| `noexec` | Chặn thực thi file trực tiếp từ mount theo cơ chế mount flag | Không ngăn một chương trình đọc nội dung file rồi diễn giải nó |
| `nosuid` | Bỏ tác dụng nâng quyền qua setuid/setgid binaries trên mount | Không chặn mọi đường leo thang đặc quyền |
| `nodev` | Không diễn giải device special files trên mount như thiết bị | Không thay thế device policy/capability của container |

Các flag giảm khả năng dùng file tạm cho những mục đích không mong muốn, nhưng **không phải tường lửa cho dữ liệu**. Nếu ứng dụng có quyền đọc file, nó vẫn có thể in nội dung ra log, gửi qua mạng hoặc sao chép vào volume khác.

**Lưu ý cú pháp:** `--mount type=tmpfs` và `--tmpfs` không có tập con tùy chọn giống hệt nhau trên mọi phiên bản Docker. Khi cần `noexec`, `nosuid`, `nodev`, dùng cú pháp được Docker Engine đang triển khai hỗ trợ và kiểm tra mount thực tế sau khi tạo.

### 3.3. Tmpfs là mount theo container, không phải Docker volume có tên

Khác với:

~~~bash
docker volume create app-data
~~~

tmpfs được khai báo **tại đường dẫn trong một container**, không tạo named volume quản lý bởi `docker volume ls`. Không thể dùng một chuỗi `source=shared-tmpfs` trong lệnh `docker volume inspect` để lấy lại dữ liệu tmpfs sau khi container dừng.

Khai báo `--tmpfs /run/work` ở hai container khác nhau tạo hai tmpfs mounts độc lập theo thông lệ Docker. **Chúng không tự chia sẻ file chỉ vì có cùng đường dẫn đích**.

## 4. Thực hành: xác minh dữ liệu biến mất sau stop/start

Bài thực hành này có thể kiểm tra được hoàn toàn trên Linux Docker Engine; cần quyền Docker CLI, image `alpine:3.21`, không cần kết nối mạng từ container. **Không ghi secret thật vào các file thử nghiệm**.

### Bước 1. Kiểm tra tránh trùng tên

~~~bash
docker ps -a --filter name=tmpfs-lab-009
~~~

Nếu đã có container `tmpfs-lab-009` thuộc ứng dụng khác, **không xóa hoặc ghi đè**. Chọn tên thí nghiệm khác và thay nhất quán trong mọi lệnh.

### Bước 2. Chạy container có tmpfs giới hạn kích thước

~~~bash
docker run -d \
  --name tmpfs-lab-009 \
  --memory 128m \
  --mount type=tmpfs,target=/run/work,tmpfs-size=16777216,tmpfs-mode=0700 \
  alpine:3.21 \
  sh -c 'sleep 3600'
~~~

Ý nghĩa:

- Dùng image Alpine đơn giản để có `sh`, `cat`, `df`, `mount`.
- `--memory 128m`: ví dụ giới hạn memory của container theo khả năng cgroup.
- `tmpfs-size=16777216`: giới hạn filesystem tmpfs ở 16 MiB.
- `tmpfs-mode=0700`: thư mục mount chỉ có thể được truy cập bởi user sở hữu theo quyền mode; ví dụ mặc định chạy root để dễ kiểm chứng, **không phải cấu hình non-root hoàn chỉnh cho production**.
- Lệnh `sleep` giữ container chạy trong một khoảng đủ để kiểm tra.

Giới hạn memory và giới hạn tmpfs **là hai loại giới hạn khác nhau**; Docker/kernel có thể tính memory tmpfs vào memory cgroup cùng nhiều loại memory khác. Không vì đặt cả hai mà mặc định tmpfs không thể gây áp lực bộ nhớ hoặc không bao giờ dùng swap.

### Bước 3. Ghi file giả lập, kiểm tra dung lượng

~~~bash
docker exec tmpfs-lab-009 sh -c \
  'printf "temporary-example\n" > /run/work/session.txt'

docker exec tmpfs-lab-009 cat /run/work/session.txt

docker exec tmpfs-lab-009 df -h /run/work
docker exec tmpfs-lab-009 ls -ld /run/work
~~~

Kết quả đọc file:

~~~text
temporary-example
~~~

`df` giúp quan sát dung lượng/giới hạn mà filesystem báo cáo; `ls -ld` giúp xem mode/owner. Không cần làm đầy tmpfs để chứng minh giới hạn vì việc cố ghi tràn có thể gây áp lực memory không cần thiết.

### Bước 4. Quan sát thông tin từ Docker Engine

~~~bash
docker inspect tmpfs-lab-009 \
  --format 'Mounts={{json .Mounts}}'

docker inspect tmpfs-lab-009 \
  --format 'HostConfig.Mounts={{json .HostConfig.Mounts}}'

docker stats --no-stream tmpfs-lab-009
~~~

Các trường `.Mounts` và `.HostConfig.Mounts` cho biết metadata mount theo dạng Docker Engine trả về; cấu trúc và mức độ chi tiết có thể khác tùy phiên bản. Với cú pháp `--mount`, `.HostConfig.Mounts` thường chứa định nghĩa tmpfs theo cấu hình yêu cầu.

Trong container Alpine, có thể kiểm tra trực tiếp cơ chế mount:

~~~bash
docker exec tmpfs-lab-009 sh -c \
  'mount | grep " /run/work "'
~~~

Nếu command hiển thị một dòng với filesystem type `tmpfs`, đây là bằng chứng trực tiếp về mount được đặt tại `/run/work`. Cách hiển thị `mount` phụ thuộc hệ điều hành và công cụ trong image.

`docker stats` chỉ báo cáo tổng quan tài nguyên container, **không phải bộ đo chính xác riêng cho tmpfs**. Mức sử dụng còn gồm các trang nhớ, cache và hoạt động khác.

### Bước 5. Dừng container và chạy lại

~~~bash
docker stop tmpfs-lab-009
docker start tmpfs-lab-009

docker exec tmpfs-lab-009 sh -c \
  'test ! -e /run/work/session.txt && echo "tmpfs file disappeared after restart"'
~~~

Nếu thành công, phép kiểm chứng in:

~~~text
tmpfs file disappeared after restart
~~~

Tệp đã ghi trong mount của phiên chạy trước **không được khôi phục** khi container chạy lại. Nếu bạn quên đường dẫn mount và lệnh kiểm tra nhắm vào thư mục khác, kết luận sẽ sai; luôn đối chiếu thông tin `inspect` và `mount`.

### Bước 6. Dọn container thí nghiệm

~~~bash
docker rm -f tmpfs-lab-009
~~~

Không cần `docker volume rm`, vì bài thực hành **không tạo named volume**. Không xóa hoặc prune các container/volume khác chỉ để dọn một ví dụ.

## 5. Tmpfs với root filesystem read-only

Một cấu hình bảo mật thường gặp là đặt root filesystem của container ở chế độ chỉ đọc để hạn chế thay đổi filesystem, rồi cấp **một vài vị trí ghi tạm có chủ đích** qua tmpfs.

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m \
  alpine:3.21 \
  sh -c 'echo ok > /tmp/result.txt; cat /tmp/result.txt'
~~~

Trong ví dụ này:

- `--read-only` làm root filesystem của container được mount read-only theo cấu hình runtime.
- `--tmpfs /tmp:...` cho phép ghi vào **một mount riêng** ở `/tmp`.
- Khi container kết thúc, file `/tmp/result.txt` không còn là dữ liệu bền vững.
- `noexec`, `nosuid`, `nodev` giảm một số hành vi nguy hiểm nếu backend hỗ trợ.

**Giới hạn:** root filesystem read-only **không biến các volume/bind mounts read-write thành read-only**. Mỗi mount cần được kiểm tra riêng. Ứng dụng có thể cần nhiều thư mục ghi như `/run`, `/var/tmp` hoặc directory do runtime/framework tạo, và việc chọn `noexec` có thể làm hỏng ứng dụng thực sự cần thực thi file tại thư mục tạm.

Một pattern production có thể là:

~~~text
Image layer / cấu hình      read-only
Thư mục tạm của ứng dụng    tmpfs có size giới hạn
Dữ liệu nghiệp vụ          volume hoặc dịch vụ lưu trữ bền vững
Secret runtime             cơ chế cấp secret chuyên dụng
Log                        stdout/stderr tới hệ thống logging
~~~

Đây là kiến trúc phân nhiệm dữ liệu, không phải cam kết rằng mọi file luôn nằm đúng nơi: ứng dụng phải được cấu hình và kiểm thử để sử dụng từng đường dẫn như dự kiến.

## 6. Compose: khai báo tmpfs cho service

Docker Compose hỗ trợ tmpfs trong khai báo service trên môi trường có Docker Engine phù hợp. Có thể dùng cú pháp ngắn:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - "echo working > /run/work/item.txt; cat /run/work/item.txt; sleep 3600"
    tmpfs:
      - /run/work:size=16m,mode=0700
~~~

Đây là file `compose.yaml` **dành cho Linux containers**. `tmpfs` ở đây là mount tạm của service container, không phải `volumes:` ở cấp top-level.

Có thể chạy và kiểm tra:

~~~bash
docker compose config
docker compose up -d worker
docker compose exec worker cat /run/work/item.txt
docker compose ps
~~~

Nếu command chưa tạo file ngay lúc service start, kiểm tra log/tiến trình rồi thử lại. `docker compose config` cho thấy cấu hình sau nội suy, nhưng vẫn cần `docker inspect` để xác minh mount thật trên container được tạo.

Một lựa chọn khác là khai báo trong `volumes` của service theo cú pháp long mount của Compose có hỗ trợ `type: tmpfs`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: tmpfs
        target: /run/work
        tmpfs:
          size: 16777216
~~~

**Lưu ý:** schema/tùy chọn được Compose hỗ trợ có thể khác theo phiên bản. Nếu bạn cần `mode` hoặc flag bảo mật cụ thể, kiểm tra phiên bản Compose/Docker Engine hiện có và đối chiếu mount sau triển khai; không coi hai ví dụ là cam kết tương đương hoàn toàn trên mọi platform.

### 6.1. Scale nhiều replica không tạo một tmpfs dùng chung

Nếu service Compose có nhiều replicas/instances, mỗi container nhận **tmpfs riêng**. Hai container cùng mount `/run/work` không thể đọc chung file chỉ nhờ cùng target path.

Khi cần dữ liệu dùng chung giữa các instance, chọn volume/backend phù hợp hoặc một dịch vụ bên ngoài như database, object storage, queue. Nếu dữ liệu là secret cần phân phối tới nhiều replicas, nên cấp qua secret manager/cơ chế secret của orchestrator, không cố biến tmpfs thành shared volume.

### 6.2. Cập nhật cấu hình cần áp dụng lên container thật

Thay `tmpfs` trong file Compose không tự thay mount của container cũ. Hãy xác minh cấu hình bằng:

~~~bash
docker compose config
docker compose ps -q worker
~~~

Sau đó dùng ID container để `docker inspect` và đánh giá cách cập nhật/tái tạo service phù hợp. **Recreate hoặc restart làm mất dữ liệu tmpfs**, nên các file có giá trị nghiệp vụ chưa được xử lý phải được chuyển đi trước khi triển khai.

## 7. Dùng tmpfs cho dữ liệu nhạy cảm: có lợi gì?

Dữ liệu “nhạy cảm” có thể là session artifacts, file giải nén chứa thông tin cá nhân, bản sao tạm của credential, đầu vào giải mã, tài liệu trung gian hoặc bộ đệm dữ liệu người dùng.

Tmpfs có một số lợi ích có điều kiện:

- **Giảm ghi vào writable layer/container storage** khi ứng dụng thực sự chỉ ghi vào mount tmpfs.
- **Giới hạn thời gian tồn tại theo container**: không mang tệp tạm sang lần restart tiếp theo.
- **Giảm nguy cơ vô tình đóng gói tệp tạm vào image**, nếu tmpfs chỉ được mount ở runtime, không có bước sao chép file đó sang layer.
- **Giảm dấu vết file trên filesystem bền vững thông thường**, trong điều kiện host không chuyển dữ liệu tmpfs sang swap/dump hoặc các bản sao khác.
- **Giới hạn dung lượng** để tránh một thư mục tạm phát triển không kiểm soát, nếu ứng dụng xử lý đúng trường hợp hết chỗ.

Tuy nhiên, **lợi ích lưu trữ tạm khác với cơ chế bảo mật secret**. Tmpfs không tự xác thực người đọc, không mã hóa nội dung trong memory và không giới hạn dữ liệu đi qua network hoặc log.

### 7.1. Mô hình đe dọa: tmpfs chống được gì, không chống được gì?

| Rủi ro | Tmpfs có giúp không? | Điều kiện/giới hạn |
| --- | --- | --- |
| Tệp trung gian bị giữ lại trong writable layer sau khi ứng dụng xong | Có thể giảm nếu ứng dụng chỉ ghi vào tmpfs | Phải đảm bảo không tạo bản sao khác |
| File tồn tại sau khi container dừng rồi chạy lại | Có, mount mới không giữ file cũ | Không bảo đảm xóa an toàn khỏi swap/dump |
| Thư mục tạm chiếm dung lượng storage driver | Có, phần file tmpfs không dùng lớp ghi bình thường | Có thể gây áp lực RAM/swap thay vì disk layer |
| Container khác đọc tmpfs bằng cùng đường dẫn `/run/work` | Tmpfs riêng theo container giúp không tự chia sẻ | Không chống người có đặc quyền host/runtime |
| Một process khác **trong cùng container** đọc file | Không tự chặn | Cần UID/GID/mode, ranh giới tiến trình |
| Người quản trị host/root hoặc Docker daemon bị chiếm quyền | Không bảo vệ đầy đủ | Có thể đọc memory, file, namespace hoặc khởi chạy công cụ đặc quyền |
| Ứng dụng ghi secret vào stdout/stderr | Không | Cần hygiene logging, secret redaction |
| Bí mật bị đưa vào environment variables hoặc command arguments | Không | `docker inspect`, process inspection và log có thể lộ |
| Bí mật bị kernel swap hoặc host hibernate/dump | Không bảo đảm tránh | Phụ thuộc host swap, encryption, memory management |
| Malware có quyền của ứng dụng đọc file | Không | Cần kiểm soát code, quyền, chính sách runtime |
| Data loss khi host/container crash | Không giúp, còn tăng tính dễ mất | Dùng storage bền vững cho dữ liệu nghiệp vụ |

**Phân biệt hai mục tiêu:** “không duy trì file tạm sau khi container kết thúc” là một mục tiêu mà tmpfs phù hợp; “secret không thể bị đọc hoặc lưu lại ở bất kỳ đâu” là mục tiêu **rộng hơn rất nhiều**.

## 8. Swap, memory cgroup và các giới hạn bảo mật

### 8.1. Tmpfs có thể bị swap ra bộ lưu trữ

Linux tmpfs sử dụng memory được kernel quản lý và **có thể sử dụng swap** khi hệ thống cho phép. Điều này quan trọng với bí mật: dữ liệu có khả năng xuất hiện trong swap trên host hoặc trong VM của Docker Desktop.

Vì vậy, câu khẳng định “tmpfs luôn 100% ở RAM và không bao giờ nằm trên disk” **không chính xác như một bảo đảm tổng quát**. Khả năng swap chịu ảnh hưởng kernel, cách cấu hình host, cgroup, cơ chế quản lý swap và phiên bản runtime.

Các biện pháp có thể xem xét ở **cấp quản trị host**, theo chính sách tổ chức:

- Kiểm soát cấu hình swap và giới hạn swap cho container khi được hỗ trợ.
- Mã hóa swap/storage theo yêu cầu an toàn thông tin.
- Quản lý hibernate, core dump, crash dump, debug/forensics và các công cụ quan sát memory.
- Kiểm tra Docker Engine chạy trên host hay VM, và ai có quyền quản trị môi trường đó.

**Không tự ý tắt swap toàn host production** chỉ để thử một ví dụ: thay đổi này có thể ảnh hưởng ổn định hệ thống, OOM và workload khác. Phải có đánh giá tài nguyên và thẩm quyền của quản trị viên.

### 8.2. Tmpfs-size khác --memory

| Giới hạn | Ý nghĩa | Không nên hiểu là |
| --- | --- | --- |
| `tmpfs-size=...` / `size=...` | Giới hạn dung lượng của một mount tmpfs | Tổng RAM container được dùng |
| `--memory` | Giới hạn memory theo cgroup nếu runtime hỗ trợ | Dung lượng tmpfs được cấp phát trước |
| Swap/memory-swap policy | Kiểm soát hành vi memory và swap theo host/runtime | Bằng chứng không tồn tại bản sao ở disk |
| Dung lượng host/storage khác | Tài nguyên đĩa của Docker Engine, volume, bind mount | Chỉ tiêu trực tiếp cho tmpfs filesystem |

Dữ liệu tmpfs có thể được tính vào memory usage của container. Một application vừa tiêu thụ heap nhiều vừa ghi tmpfs lớn có thể gặp OOM hoặc write errors. Do đó, cần **hai cấp đánh giá**: giới hạn kích thước mount và ngân sách memory tổng.

### 8.3. Khi tmpfs đầy hoặc container thiếu RAM

Có hai loại lỗi khác nhau:

1. **Tmpfs đầy:** việc ghi file có thể báo `No space left on device` hoặc lỗi dung lượng. Kiểm tra `df -h` tại đường dẫn tmpfs và `tmpfs-size`.
2. **Thiếu memory/cgroup:** container có thể bị OOM-killed hoặc ứng dụng thất bại do không cấp phát được bộ nhớ. Kiểm tra `docker stats`, `docker inspect .State.OOMKilled`, giới hạn memory và sự kiện runtime.

Tăng `tmpfs-size` bừa bãi không giải quyết thiếu RAM, thậm chí có thể cho phép workload tiêu thụ thêm memory. Ngược lại, tăng `--memory` không tự khắc phục giới hạn 16 MiB của một mount tmpfs.

## 9. Quyền non-root và file mode trên tmpfs

Một vấn đề phổ biến: app được thiết kế chạy non-root, nhưng thư mục tmpfs được tạo với owner/mode không cho UID đó ghi.

Ví dụ:

~~~bash
# Ví dụ có thể thất bại vì user 10001 không sở hữu thư mục mode 0700
docker run --rm \
  --user 10001:10001 \
  --mount type=tmpfs,target=/run/private,tmpfs-size=16777216,tmpfs-mode=0700 \
  alpine:3.21 \
  sh -c 'echo test > /run/private/item.txt'
~~~

Nếu root thư mục tmpfs thuộc root với mode `0700`, user `10001` sẽ bị `Permission denied`. Lỗi này không có nghĩa `tmpfs` “không dùng được với non-root”; nó có nghĩa cấu hình owner/mode **không phù hợp**.

### 9.1. Những hướng xử lý đúng

- Sử dụng cách cấu hình **owner/UID/GID** của tmpfs mount được runtime/kernel hỗ trợ, khi có.
- Dùng **init/chown có kiểm soát** trước khi chuyển sang user non-root nếu kiến trúc runtime cho phép.
- Thiết kế user/group và directory modes cho application; tệp chứa secret nên có mode hẹp thích hợp.
- Chỉ mở quyền truy cập cho user/group cần sử dụng, không mặc định `mode=0777`.
- Kiểm tra lại trên host/rootless/user namespaces thực tế; quyền hiển thị trong container có thể liên quan UID mapping.

Nếu runtime không hỗ trợ các tùy chọn ownership cần thiết, cần thay phương pháp mount, init hoặc chọn vị trí ghi tương thích; không tự nâng đặc quyền toàn container để tránh một lỗi permission.

### 9.2. tmpfs-mode không quyết định mode của từng file

Giả sử thư mục `/run/private` có `0700`, nhưng ứng dụng tạo file với mode khác và `umask` không phù hợp. Quyền file là kết quả của **flags tạo file, umask, ACL và owner**. Với dữ liệu nhạy cảm, phải kiểm tra cả quyền thư mục và từng file.

~~~bash
# Trong một container thử nghiệm có tmpfs /run/private:
umask 077
printf 'example\n' > /run/private/note.txt
ls -l /run/private/note.txt
~~~

Đoạn này là ví dụ shell **bên trong container đã mount tmpfs**, không phải lệnh mặc định trên host. `umask 077` giúp các file mới không cấp quyền cho group/other theo quyền khởi tạo, nhưng không thay thế permission check khi file đã tồn tại hoặc ứng dụng tự chỉ định mode.

### 9.3. Mode có thể thay đổi khi mount được tái tạo

Vì mount tmpfs **được tái tạo** khi container khởi động lại, không nên dựa vào một lần `chmod`/ `chown` thủ công bên trong container trước đó để bảo đảm quyền vẫn đúng mãi. Cấu hình owner/mode cần là một phần **có thể tái lập** của cách tạo container hoặc quy trình khởi tạo mỗi lần start.

## 10. Tmpfs khác Docker secrets và BuildKit secrets

Không nên trộn lẫn ba khái niệm chỉ vì cả ba có thể xuất hiện như file trong container.

| Cơ chế | Giai đoạn sử dụng | Nguồn và cách cấp | Ranh giới quan trọng |
| --- | --- | --- | --- |
| `docker run --tmpfs` | **Runtime** của một container | Mount vùng filesystem tạm; ứng dụng tự ghi file | Không tự phân phối, mã hóa hay xoay vòng secret |
| Docker Swarm service secrets | **Runtime** của service Swarm | Secret được khai báo/cấp cho service theo cơ chế Swarm | Quản lý quyền cấp phát khác; file secret có thể xuất hiện trong in-memory filesystem tùy môi trường |
| Docker Compose `secrets:` | **Runtime** của Compose service | Source từ file hoặc môi trường/cơ chế được hỗ trợ | Không mặc định mọi Compose secret đều được bảo đảm là tmpfs ở host |
| BuildKit `RUN --mount=type=secret` | **Build time** trong một bước `RUN` | Builder cấp secret tạm thời trong quá trình build | Không phải cơ chế cung cấp secret runtime |
| Secret manager ngoài Docker | Runtime/deploy tùy tích hợp | Identity/ACL/audit/rotation theo hệ thống quản lý | Cần triển khai cơ chế cấp phát vào ứng dụng một cách an toàn |

### 10.1. Tmpfs không tự tạo secret

Khi bạn mount:

~~~bash
docker run --rm \
  --tmpfs /run/private \
  alpine:3.21 \
  sh -c 'ls -la /run/private'
~~~

Docker chỉ tạo **thư mục tạm**. Docker không tự mang token từ vault, không thực thi rotation và không quyết định ứng dụng nào được biết token. Nếu một tiến trình ghi secret vào đó, người có khả năng đọc tiến trình/file vẫn có thể truy xuất.

### 10.2. BuildKit secret mount không phải tmpfs runtime

Ví dụ trong Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=api_token,required=true \
    test -s /run/secrets/api_token
~~~

Build CLI:

~~~bash
# Placeholder; chỉ chạy với nguồn secret do tổ chức cho phép
docker build \
  --secret id=api_token,src=/approved/path/token-file \
  -t secret-check:local .
~~~

BuildKit secret mount cấp file **cho đúng bước build** theo backend hỗ trợ, tránh phải `COPY` bí mật vào layer. Nó không tự xuất hiện khi chạy container từ image đã build.

Ngược lại, `docker run --tmpfs` tạo thư mục runtime nhưng **không cung cấp credential**. Muốn ứng dụng nhận secret an toàn, cần thiết kế cách cấp phát, hạn chế đọc, xoay vòng, thu hồi và dọn bản sao.

### 10.3. Compose secrets cần xem nguồn cụ thể

Với Docker Compose, secret có thể bắt nguồn từ một **file trên host** rồi được đưa vào container qua cơ chế Compose/backend. Không thể nói chỉ vì service đọc từ `/run/secrets/name` thì secret chắc chắn **không nằm trên đĩa host**. Phải kiểm tra định nghĩa secret, vị trí nguồn, quyền và đặc tính triển khai hiện tại.

**Thực hành bảo mật tốt:** dùng secret manager hoặc cơ chế secrets của orchestrator khi cần quản lý bí mật. Dùng tmpfs để giảm lưu file tạm khi ứng dụng cần làm việc trên dữ liệu đã cấp, nhưng coi nó là **một lớp bổ sung**, không phải giải pháp bảo mật trọn vẹn.

## 11. Cần dùng tmpfs cho dữ liệu nào?

| Loại dữ liệu | Tmpfs phù hợp? | Lý do |
| --- | --- | --- |
| File tạm khi giải nén/biến đổi dữ liệu, được tiêu thụ ngay | Thường có, nếu bộ nhớ cho phép | Không cần tồn tại sau container dừng |
| Buffer cho xử lý batch có thể chạy lại hoàn toàn | Có điều kiện | Phải chấp nhận mất giữa chừng và có retry/idempotency |
| File khóa/Unix socket/runtime state ngắn hạn | Thường có, nếu ứng dụng yêu cầu | Phù hợp vòng đời process/container |
| Bản sao tạm của secret đã được cấp hợp lệ | Có điều kiện nghiêm ngặt | Giảm lưu vào writable layer nhưng cần quyền, swap, log và cleanup |
| Upload đang xử lý nhưng chưa lưu bền vững | Chỉ khi có thể tái nhận/tái xử lý | Restart mất dữ liệu, có thể ảnh hưởng người dùng |
| Database data directory | **Không** cho dữ liệu cần bền vững | Dừng container làm mất dữ liệu |
| Queue state chưa xác nhận hoặc transaction chưa commit | Thường không | Mất state có thể gây mất job/giao dịch |
| Artifact cần giữ cho nhiều container/nodes | Không phù hợp | Tmpfs không là shared volume |
| Log cần audit/điều tra lâu dài | Không phù hợp | Không có retention; nên gửi log ra hệ thống tập trung |
| Cache cần tái sử dụng qua nhiều lần deploy | Thường không | Tmpfs mất khi dừng/restart |

Một hệ thống có thể phối hợp **tmpfs cho scratch space**, **named volume hoặc object storage cho dữ liệu cần giữ**, và **secret manager cho credentials**. Điều này giúp phân loại dữ liệu theo vòng đời và rủi ro thay vì chỉ theo kích thước file.

## 12. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `docker run --tmpfs` không được hỗ trợ | Runtime/platform không hỗ trợ Linux tmpfs hoặc cú pháp không phù hợp | Xem Docker Engine/container OS; đối chiếu `docker run --help` |
| Ứng dụng ghi file báo `Permission denied` | Mode/owner của tmpfs không phù hợp với UID/GID hoặc user namespace | `id`, `ls -ld`, `mount`, cấu hình tmpfs mode/ownership |
| `No space left on device` dù host còn disk | Tmpfs đạt giới hạn `size` | `df -h` trên mount, `tmpfs-size`, kích thước file |
| Container bị OOM khi dùng tmpfs | Page tmpfs, heap và cache cùng tạo áp lực memory | `docker stats`, `.State.OOMKilled`, memory limits |
| File tạm biến mất khi `docker restart` | Đúng lifecycle của tmpfs | Di chuyển dữ liệu cần bền vững sang volume/storage khác |
| Cùng path `/tmp` ở hai container nhưng không thấy chung file | Mỗi container có mount riêng | Dùng shared volume/backend nếu mục tiêu là chia sẻ |
| File có trong image nhưng sau mount bị mất | Tmpfs che nội dung tại mount target | Chọn target riêng; không mount đè executable/config quan trọng |
| `--read-only` mà vẫn ghi được `/tmp` | `/tmp` là mount tmpfs writable | Inspect các mount, không coi `--read-only` là toàn bộ mount read-only |
| Dữ liệu bị lộ dù đã ở tmpfs | Secret còn trong env/log/network/swap/process memory | Xem cơ chế cấp secret, quyền, host policy, logging |
| Service Compose không nhận cấu hình tmpfs mới | Container chưa được tạo lại/phiên bản Compose chưa hỗ trợ tùy chọn | `docker compose config`, `up`, `docker inspect` |
| `df` báo dung lượng khác dự kiến | Sai mount target, option không áp dụng hoặc đang nhìn filesystem khác | `mount`, `df -h PATH`, inspect `HostConfig.Mounts` |
| `chmod/chown` mất sau restart | Tmpfs mới được tạo lại | Cấu hình quyền qua mount/init mỗi lần khởi động |
| App không thể chạy script trong tmpfs | Mount có `noexec` | Đánh giá nhu cầu; không bỏ noexec tùy tiện nếu không cần |
| Dùng tmpfs khiến hiệu năng kém/host swap nhiều | Memory pressure và page swapping | Đo `docker stats`, host memory/swap, giảm kích thước, đổi kiến trúc |
| `docker volume ls` không thấy tmpfs | Tmpfs không phải named volume | Kiểm tra container mounts thay vì danh sách Docker volumes |

### 12.1. Chuỗi lệnh kiểm tra thực tế

~~~bash
# 1. Đúng Docker daemon và context
docker context show
docker version

# 2. Xem cấu hình mount của container
docker inspect TEN_CONTAINER \
  --format 'Mounts={{json .Mounts}}'

docker inspect TEN_CONTAINER \
  --format 'Config={{json .HostConfig.Mounts}}'

# 3. Kiểm tra resource và nguyên nhân dừng
docker stats --no-stream TEN_CONTAINER

docker inspect TEN_CONTAINER \
  --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}}'

# 4. Đọc log ứng dụng (không đưa secret vào kết quả công khai)
docker logs --tail 50 TEN_CONTAINER
~~~

Đối với image có shell và công cụ filesystem, có thể kiểm tra thêm:

~~~bash
docker exec TEN_CONTAINER sh -c \
  'id; mount | grep tmpfs; df -h /run/work; ls -ld /run/work'
~~~

Những lệnh `docker exec` chỉ chạy nếu container đang chạy và image chứa `sh`, `mount`, `df`, `ls`. Với image `scratch` hoặc distroless không có shell, ưu tiên `docker inspect` và cơ chế debug bên ngoài có quyền phù hợp.

**Lưu ý với bảo mật:** việc đọc `docker logs`, kiểm tra tệp secret hoặc dump môi trường tiến trình có thể thu thập dữ liệu nhạy cảm. Không sao chép log/dump ra tài liệu công khai khi chưa kiểm soát quyền và redaction.

## 13. Quy trình lựa chọn tmpfs trong production

Trước khi cấp một tmpfs mount cho service, nên xác định:

1. **Vòng đời dữ liệu:** file có thể mất khi restart, crash hoặc deploy lại không?
2. **Mức nhạy cảm:** cần tránh writable layer, swap, host dump hay sao lưu nào? Tmpfs chỉ giải quyết được phần nào?
3. **Dung lượng và tốc độ tăng:** lớn nhất bao nhiêu MiB, có nguy cơ bị dữ liệu người dùng không tin cậy làm đầy không?
4. **Tài nguyên container:** memory cgroup có đủ cho heap + tmpfs + runtime overhead không?
5. **Quyền truy cập:** UID/GID, mode của thư mục, umask và quyền từng file có đúng không?
6. **Mount options:** `noexec`, `nosuid`, `nodev` có phù hợp yêu cầu ứng dụng không?
7. **Chia sẻ dữ liệu:** file chỉ phục vụ một container hay phải nhiều replicas/nodes cùng truy cập?
8. **Phương án lỗi:** khi tmpfs đầy/OOM/restart, ứng dụng retry, rollback hay mất dữ liệu?
9. **Cấp phát secret:** ứng dụng lấy secret từ đâu, xoay vòng và thu hồi thế nào?
10. **Kiểm chứng:** đã test stop/start, quyền non-root, dung lượng, logging và triển khai Compose chưa?

Mẫu phân loại đường dẫn:

~~~text
/app                 mã và cấu hình trong image, thường read-only
/run/work            tmpfs cho dữ liệu làm việc ngắn hạn
/run/private         tmpfs được cấu hình quyền hẹp khi thật sự cần
/data                named volume hoặc backend bền vững
stdout / stderr      log gửi đến hệ thống thu thập
secrets manager      nơi quản lý credential và vòng đời của nó
~~~

Những đường dẫn trên chỉ là quy ước minh họa. Ứng dụng và Dockerfile thực tế phải được cấu hình đúng để ghi vào nơi mong muốn; một đường dẫn tên `/run/private` không tự trở thành bảo mật nếu không mount, permission và policy phù hợp.

## 14. Câu hỏi tự kiểm tra

1. **Tmpfs có được Docker lưu như named volume không?** Không; nó là mount filesystem tạm được tạo cho container.
2. **File trong tmpfs có tồn tại sau khi container dừng rồi start lại không?** Không, mount mới không khôi phục file cũ.
3. **Hai container cùng dùng `--tmpfs /tmp` có tự nhìn thấy cùng file không?** Không.
4. **Vì sao tmpfs không phải storage lý tưởng cho database?** Dữ liệu cần bền vững sẽ mất khi container dừng.
5. **`tmpfs-size=16777216` có cấp phát sẵn 16 MiB RAM ngay khi container start không?** Không; nó mô tả giới hạn kích thước mount.
6. **Tmpfs có thể sử dụng swap không?** Có, tùy kernel và cấu hình host; không bảo đảm dữ liệu luôn chỉ nằm trong RAM vật lý.
7. **Mount `noexec` có ngăn chương trình đọc file từ tmpfs không?** Không; nó chủ yếu chặn thực thi file trực tiếp qua mount.
8. **`--read-only` có chặn ghi vào tmpfs đã cấu hình `rw` không?** Không nhất thiết; tmpfs là mount riêng.
9. **Vì sao chạy non-root có thể bị `Permission denied` với `tmpfs-mode=0700`?** User runtime không phải owner của thư mục root tmpfs.
10. **`tmpfs-mode=0700` có tự làm mọi file bên trong thành `0600` không?** Không; phụ thuộc mode tạo file/umask/owner.
11. **Tmpfs có tự cấp token từ secret manager không?** Không; nó chỉ cung cấp chỗ chứa file tạm.
12. **BuildKit secret mount dùng ở thời điểm nào?** Trong bước build `RUN`, không phải runtime container.
13. **Vì sao Compose secrets không được mặc định coi là tmpfs trên host?** Cách cấp nguồn secret phụ thuộc định nghĩa Compose/backend; file gốc có thể nằm trên disk.
14. **Tmpfs có thể bảo vệ khỏi một attacker có quyền root/Docker daemon host không?** Không bảo vệ đầy đủ; quyền host có thể cho truy cập bộ nhớ/file/process.
15. **Khi ứng dụng báo `No space left on device` ở tmpfs, cần xem gì?** Mount đúng target, `df`, `tmpfs-size` và tổng memory.
16. **Khi ứng dụng OOM dù tmpfs còn dung lượng, vì sao?** Memory cgroup/host có thể hết dù mount size chưa đạt.
17. **Đâu là nơi lưu upload quan trọng sau khi được xử lý?** Volume hoặc storage bền vững, không phải tmpfs duy nhất.
18. **Vì sao cần dọn file tạm trước lúc container dừng?** Vì container có thể còn chạy lâu hoặc còn process khác có quyền đọc; lifecycle tmpfs không thay thế cleanup theo phiên xử lý.

## Tài liệu tham khảo

- [Docker Docs – tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): cách dùng `--tmpfs`, `--mount type=tmpfs`, vòng đời, giới hạn và cảnh báo swap.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): so sánh bind mount với tmpfs và volume.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): lưu trữ bền vững và khả năng chia sẻ.
- [Docker Docs – Docker run](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn mount, giới hạn memory và root filesystem read-only.
- [Docker Docs – Compose services, tmpfs](https://docs.docker.com/reference/compose-file/services/#tmpfs): khai báo tmpfs cho service.
- [Docker Docs – Compose services, volumes](https://docs.docker.com/reference/compose-file/services/#volumes): cú pháp long mount cho service.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts ở thời điểm build.
- [Docker Docs – Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): cơ chế Docker Swarm secrets tại runtime.
- [Linux kernel documentation – tmpfs](https://docs.kernel.org/filesystems/tmpfs.html): tmpfs, memory và khả năng sử dụng swap.

**Mô hình ghi nhớ:** **Tmpfs là filesystem tạm gắn với container trên Linux**, phù hợp với file trung gian có thể mất sau stop/restart; nó không phải named volume dùng chung và không thay thế storage bền vững. Chọn `--tmpfs` hoặc `--mount type=tmpfs` với giới hạn size và quyền phù hợp, kiểm chứng mount lẫn memory usage. Đối với **dữ liệu nhạy cảm**, tmpfs có thể giảm lưu vào writable layer nhưng **không loại trừ swap, dump, quyền host, rò rỉ log hay bản sao khác**; cần kết hợp secret management, runtime hardening và chính sách host để đạt mục tiêu bảo mật.
