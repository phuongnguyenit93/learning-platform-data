# Kiểm tra cấu hình, cổng, volume và giới hạn trước khi khởi chạy

Trước khi khởi chạy container, cần xác nhận image đúng phiên bản, cấu hình đã được render đầy đủ, cổng host không xung đột, volume trỏ tới đúng dữ liệu và quyền truy cập phù hợp, đồng thời CPU, memory cùng các giới hạn tiến trình nằm trong khả năng của host. Một cấu hình YAML hợp lệ chưa bảo đảm container có thể chạy an toàn: biến môi trường có thể bị nội suy thành chuỗi rỗng, port có thể vô tình mở ra mọi interface, volume có thể mount nhầm thư mục, còn memory limit quá thấp có thể khiến ứng dụng bị OOM ngay khi khởi động.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào bước preflight trước khi khởi chạy: kiểm tra cấu hình, cổng, volume và giới hạn tài nguyên để phát hiện sai lệch trước khi workload nhận traffic hoặc ghi dữ liệu.

## 1. Mục tiêu của bước preflight

Preflight là bước kiểm tra có hệ thống ngay trước khi tạo hoặc khởi chạy container. Mục tiêu là trả lời được các câu hỏi:

- Container sẽ chạy image nào, đúng digest và platform chưa?
- Docker Compose đã hợp nhất đúng các file cấu hình và biến môi trường chưa?
- Secret có được cung cấp qua cơ chế phù hợp không?
- Port nào được publish, bind trên interface nào và có bị chiếm không?
- Volume nào được mount, source có tồn tại và có đúng read/write mode không?
- Process có UID/GID và quyền truy cập dữ liệu phù hợp không?
- CPU, memory, PID, ulimit và các giới hạn khác có phù hợp với workload không?
- Health check, dependency, restart policy và logging đã được cấu hình hợp lý chưa?
- Có cấu hình nào vô tình cấp privileged, host namespace hoặc mount nhạy cảm không?

Preflight không chỉ kiểm tra cú pháp. Nó xác nhận cấu hình cuối cùng mà Docker sẽ nhận, các tài nguyên host thực tế và các điều kiện cần để ứng dụng khởi động.

## 2. Nhìn tổng thể các lớp cần kiểm tra

~~~text
Nguồn cấu hình
Dockerfile / Compose / env / secrets
              |
              v
      Render và xác thực cấu hình
              |
       +------+------+
       |      |      |
       v      v      v
     Image   Ports  Volumes
       |      |      |
       +------+------+
              |
              v
       Resource limits
              |
              v
    Security và dependencies
              |
              v
       Preflight decision
          /        \
         v          v
       PASS        FAIL
         |          |
         v          v
     Create/run   Sửa cấu hình
~~~

Nên thực hiện theo thứ tự từ cấu hình tĩnh đến kiểm tra tài nguyên host, rồi mới tạo container. Nếu một điều kiện quan trọng chưa đạt, dừng trước khi workload có thể ghi dữ liệu hoặc nhận traffic.

## 3. Xác nhận đúng Docker context và host

Trước hết, xác định Docker CLI đang thao tác với daemon nào:

~~~bash
docker context show
docker context ls
docker version
docker info
~~~

Docker CLI có thể kết nối local daemon, remote daemon hoặc Docker Desktop. Một port đang rảnh trên máy người dùng không có nghĩa port đó rảnh trên remote host. Đường dẫn bind mount cũng được diễn giải theo môi trường của daemon, không nhất thiết theo máy đang chạy CLI.

Ghi lại:

- Docker context và endpoint.
- Docker Engine version.
- Operating system và architecture.
- Storage driver.
- Cgroup driver và cgroup version.
- Docker Root Dir.
- Runtime mặc định.

Nếu đang triển khai lên host từ xa, mọi kiểm tra port, filesystem, disk capacity và resource phải thực hiện trên host chạy daemon.

## 4. Xác định image và artifact sẽ khởi chạy

Không nên chỉ dựa vào tag có thể thay đổi như latest. Xác nhận image reference, tag, digest và platform.

Liệt kê image local:

~~~bash
docker image ls
~~~

Kiểm tra metadata:

~~~bash
docker image inspect example/api:1.4.2
~~~

Xem các trường quan trọng:

~~~bash
docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} user={{.Config.User}} entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}' \
  example/api:1.4.2
~~~

Nếu triển khai theo digest:

~~~bash
docker pull registry.example.com/team/api@sha256:0123456789abcdef
~~~

Digest trong ví dụ phải được thay bằng digest đã xác minh từ registry. Dùng digest giúp liên kết kết quả kiểm thử, scan và triển khai với cùng một artifact bất biến.

Kiểm tra platform:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
docker info
~~~

Xác nhận image có manifest cho platform của host hoặc platform đã chọn. Sai kiến trúc có thể khiến process không khởi chạy dù pull và create thành công.

## 5. Kiểm tra cấu hình Docker Compose đã render

Compose có thể nhận cấu hình từ nhiều nguồn:

- compose.yaml hoặc docker-compose.yml.
- File override theo môi trường.
- File .env để nội suy biến.
- Biến môi trường của shell.
- Secret/config được khai báo riêng.
- Profile được bật khi chạy.

Kiểm tra cấu hình cuối cùng:

~~~bash
docker compose config
~~~

Nếu dùng nhiều file:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Nếu bật profile:

~~~bash
docker compose --profile production config
~~~

Lệnh config hiển thị mô hình Compose sau khi merge và interpolate. Nó giúp phát hiện:

- Sai tên service hoặc image.
- Biến chưa được khai báo.
- Port mapping sai.
- Volume source/target không đúng.
- Resource limit không được render như mong đợi.
- File override ghi đè cấu hình production.
- Profile khiến service cần thiết không được bật.

Output có thể chứa giá trị environment nhạy cảm. Không đưa nguyên output vào ticket hoặc log công khai nếu có password, token hay secret. Dùng cơ chế kiểm tra đã che dữ liệu nhạy cảm khi cần chia sẻ.

## 6. Kiểm tra biến môi trường và interpolation

Compose hỗ trợ nội suy biến như:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    environment:
      APP_MODE: production
      DATABASE_HOST: db.internal
~~~

Các dạng nội suy thường gặp gồm biến bắt buộc, giá trị mặc định khi chưa đặt và giá trị mặc định khi biến rỗng. Dùng cú pháp yêu cầu biến để Compose dừng sớm khi thiếu cấu hình thiết yếu, thay vì âm thầm truyền chuỗi rỗng vào ứng dụng.

Biến nội suy được lấy từ môi trường shell và file .env theo quy tắc Compose. Không giả định file env_file trong service cũng là nguồn cho mọi phép nội suy của Compose.

Kiểm tra biến bắt buộc trước deploy. Xác nhận giá trị sau khi render mà không làm lộ secret.

Không truyền secret dưới dạng build arg hoặc environment nếu có cơ chế secret phù hợp. Giá trị environment có thể được đọc qua Docker inspect bởi người có quyền truy cập daemon.

## 7. Kiểm tra secret và file cấu hình nhạy cảm

Trước khi chạy, xác nhận:

- Secret được lấy từ secret manager hoặc cơ chế quản lý secret được tổ chức phê duyệt.
- File secret tồn tại trên host/secret provider và có permission phù hợp.
- Container chỉ nhận secret cần cho service đó.
- Không commit secret vào repository hoặc build context.
- Không ghi secret vào command line, Dockerfile layer hoặc log.
- Có quy trình rotate và thu hồi credential.

Với Compose secrets:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ứng dụng cần đọc secret từ đường dẫn được mount, thường dưới /run/secrets. Hành vi và mức bảo vệ phụ thuộc triển khai Compose/platform; file-based Compose secret không tương đương mọi tính năng secret manager của orchestrator.

Kiểm tra source file có tồn tại, quyền đọc của process và không in nội dung secret khi debug.

## 8. Kiểm tra port mapping

Port mapping có dạng:

~~~text
HOST_IP:HOST_PORT:CONTAINER_PORT
~~~

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    ports:
      - "127.0.0.1:8080:8080"
~~~

Trong ví dụ, port 8080 trên loopback của host được chuyển tới port 8080 trong container. Ứng dụng bên trong container phải lắng nghe trên địa chỉ phù hợp, thường là 0.0.0.0 trong network namespace của container.

Nếu chỉ định:

~~~yaml
ports:
  - "8080:8080"
~~~

Docker thường publish trên mọi địa chỉ host phù hợp. Điều này có thể làm dịch vụ truy cập được từ các interface ngoài dự kiến, tùy firewall và network environment.

Trước khi publish, xác định:

- Client nào cần truy cập service.
- Chỉ truy cập localhost, private network hay Internet.
- Host IP nào được phép bind.
- Host port có bị service khác sử dụng không.
- Firewall/security group có cho phép traffic không.
- Reverse proxy hoặc ingress đã quản lý TLS/auth chưa.

Không publish port chỉ vì ứng dụng có EXPOSE trong Dockerfile. EXPOSE là metadata, không tự mở port trên host.

## 9. Phát hiện xung đột port trước khi khởi chạy

Trên Linux host:

~~~bash
ss -ltnp
ss -lunp
~~~

Kiểm tra các container đang publish port:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
~~~

Nếu port đã được sử dụng:

1. Xác định process hoặc container sở hữu port.
2. Xác định service đó có cần tiếp tục chạy không.
3. Chọn host port khác hoặc thay đổi topology.
4. Kiểm tra firewall và reverse proxy sau khi đổi.

Không dừng một process chỉ vì nó giữ port nếu chưa xác định chủ sở hữu và ảnh hưởng.

## 10. Phân biệt port trong container và port trên host

Container có network namespace riêng trong bridge mode. Ứng dụng lắng nghe port bên trong container, còn host port được publish để client bên ngoài truy cập.

Ví dụ:

~~~yaml
ports:
  - "127.0.0.1:8081:8080"
~~~

Client trên host truy cập 127.0.0.1:8081; Docker chuyển traffic tới port 8080 trong container.

Nếu ứng dụng chỉ bind 127.0.0.1:8080 bên trong container, traffic được chuyển tới interface container có thể không đến được socket đó. Cấu hình ứng dụng thường cần bind 0.0.0.0:8080.

Kiểm tra sau khi container chạy:

~~~bash
docker port api
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Đừng nhầm cổng ứng dụng listen với cổng host publish.

## 11. Kiểm tra exposure và giao thức

Port publish không tự cung cấp TLS, authentication hay authorization. Trước khi khởi chạy:

- Xác định service có chứa dữ liệu hoặc thao tác nhạy cảm không.
- Đặt authentication/authorization ở ứng dụng hoặc gateway.
- Dùng TLS ở đúng điểm kết thúc kết nối.
- Hạn chế bind host IP và firewall rule.
- Tránh expose cổng quản trị, debug hoặc metrics ra Internet.
- Không dùng host network nếu bridge/user-defined network đáp ứng nhu cầu.

Nếu reverse proxy đứng trước ứng dụng, thường chỉ cần publish port proxy và giữ backend trên network riêng. Tránh publish trực tiếp mọi port nội bộ.

## 12. Kiểm tra loại volume và source path

Compose hỗ trợ nhiều loại mount:

| Loại | Mục đích | Kiểm tra trước launch |
|---|---|---|
| Bind mount | Gắn path cụ thể của host | Source path, ownership, ACL, SELinux label |
| Named volume | Docker quản lý dữ liệu lâu dài | Volume name, driver, lifecycle, owner |
| tmpfs | Dữ liệu tạm trong memory | Dung lượng, mount options, tính không bền vững |
| Volume plugin | Storage bên ngoài | Driver, endpoint, credential và availability |

Bind mount ví dụ:

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
~~~

Source path tương đối được phân giải theo quy tắc Compose và vị trí file cấu hình/project. Kiểm tra path thực tế trên host của Docker daemon, đặc biệt khi dùng remote context hoặc Docker Desktop.

Named volume:

~~~yaml
services:
  api:
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

Kiểm tra volume hiện có:

~~~bash
docker volume ls
docker volume inspect app-data
~~~

Không nhầm named volume với thư mục bind mount. Named volume có lifecycle do Docker quản lý; xóa volume có thể làm mất dữ liệu bền vững.

## 13. Kiểm tra source path của bind mount

Trước khi khởi chạy, xác nhận:

- Source path tồn tại trên host.
- Path trỏ tới đúng thư mục hoặc file.
- Đường dẫn không bị typo hoặc phân giải thành thư mục khác.
- Filesystem đã mount và sẵn sàng.
- User của Docker daemon có thể truy cập source nếu môi trường yêu cầu.
- Path không trỏ nhầm vào thư mục rỗng do cú pháp mount tự tạo.

Trên Linux:

~~~bash
ls -ldn /srv/app/config /srv/app/data
findmnt -T /srv/app/data
df -h /srv/app/data
df -i /srv/app/data
~~~

Với cú pháp -v, một số trường hợp source path không tồn tại có thể được tạo thành thư mục. Cú pháp --mount thường báo lỗi nếu bind source path không tồn tại. Chọn cú pháp phù hợp và xác minh source trước.

## 14. Kiểm tra quyền truy cập volume

Xác định UID/GID mà process sẽ dùng:

~~~bash
docker image inspect --format '{{.Config.User}}' example/api:1.4.2
~~~

Nếu Compose override user, kiểm tra cấu hình cuối:

~~~bash
docker compose config
~~~

Kiểm tra owner/group và mode của source:

~~~bash
stat -c '%u:%g %a %n' /srv/app/data
namei -l /srv/app/data
getfacl -p /srv/app/data
~~~

Với Linux, kernel kiểm tra UID/GID số. Username trong container không tự động tương ứng username trên host. Cần xét supplementary groups, ACL, SELinux/AppArmor và user namespace mapping nếu có.

Không dùng chmod 777 hoặc chạy ứng dụng bằng root để bỏ qua preflight. Chọn UID/GID, group hoặc ACL cần thiết và kiểm tra bằng đúng process identity.

## 15. Kiểm tra read-only và read-write mount

Các dữ liệu cấu hình, chứng thư và file chỉ cần đọc nên được mount read-only khi có thể:

~~~yaml
services:
  api:
    volumes:
      - ./config:/app/config:ro
      - app-data:/var/lib/app
~~~

Volume app-data vẫn có thể ghi; config được mount read-only. Cách này giảm nguy cơ ứng dụng bị xâm nhập sửa cấu hình host.

Xác minh:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Ngoài mount read-only, có thể bật root filesystem read-only:

~~~yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
~~~

Ứng dụng cần ghi vào các path đã thiết kế như volume data hoặc tmpfs. Kiểm tra mọi path runtime như cache, PID file, temporary file và log trước khi bật read_only.

## 16. Kiểm tra dữ liệu hiện có và nguy cơ mount che dữ liệu

Mount vào một đường dẫn trong container sẽ che nội dung image tại target path trong thời gian mount.

Ví dụ image chứa file mặc định trong /app/config, nhưng bind mount thư mục host rỗng vào /app/config. Ứng dụng có thể không tìm thấy file dù file vẫn tồn tại trong image layer.

Trước launch:

- Kiểm tra nội dung source path.
- Xác nhận target path chính xác.
- Xác định mount có che file mặc định cần thiết không.
- Kiểm tra volume đã tồn tại từ lần triển khai trước chưa.
- Xác định dữ liệu cần migrate hoặc backup trước khi thay mount.

Với named volume mới, Docker có thể copy dữ liệu có sẵn từ image vào volume theo hành vi khởi tạo mặc định. Volume đã tồn tại sẽ giữ dữ liệu riêng. Không giả định mỗi lần recreate container sẽ khởi tạo lại volume từ image.

## 17. Kiểm tra dung lượng volume và filesystem

Trước khi chạy workload ghi dữ liệu, kiểm tra dung lượng và inode:

~~~bash
df -h /srv/app/data
df -i /srv/app/data
docker system df
~~~

Xem filesystem backing:

~~~bash
findmnt -T /srv/app/data
lsblk -o NAME,MAJ:MIN,TYPE,SIZE,FSTYPE,MOUNTPOINTS
~~~

Với NFS/CIFS hoặc volume plugin, cần kiểm tra capacity, quota và availability ở storage server. Host có dung lượng trống không đồng nghĩa remote volume có đủ quota.

Đối với database, queue hoặc ứng dụng ghi nhiều, xác định:

- Dung lượng dữ liệu hiện tại.
- Tốc độ tăng trưởng dự kiến.
- Dung lượng dành cho log, index, WAL và temporary files.
- Quota hoặc giới hạn storage.
- Chính sách backup và retention.

Không dùng Docker image cleanup hoặc volume prune để xử lý thiếu dung lượng khi chưa xác định dữ liệu nào có thể xóa.

## 18. Kiểm tra CPU limit

CPU limit thường được biểu diễn bằng quota/period hoặc số CPU tương đương. Trong Compose, có thể cấu hình:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    cpus: 1.5
~~~

Hoặc dùng các thuộc tính CPU khác theo Compose Specification và nền tảng:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    cpu_period: 100000
    cpu_quota: 150000
~~~

Quota 150000 trên period 100000 tương đương khoảng 1.5 CPU thời gian trong mỗi period, nếu kernel/controller hỗ trợ cấu hình đó.

Kiểm tra cấu hình cuối bằng docker compose config và inspect container sau create. Không chỉ nhìn giá trị YAML ban đầu.

CPU limit quá thấp có thể làm startup chậm, health check timeout hoặc ứng dụng không đạt throughput. Cân nhắc CPU reservation/weight và hard limit theo workload, đồng thời kiểm tra CPU của host.

## 19. Kiểm tra memory limit và memory reservation

Memory limit là giới hạn cứng đối với lượng memory cgroup cho phép workload sử dụng. Khi vượt ngưỡng, kernel có thể kích hoạt OOM kill.

Ví dụ Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 1g
    mem_reservation: 512m
~~~

Tên trường và semantics có thể phụ thuộc Compose version, deploy mode và engine. Xác minh bằng docker compose config, docker inspect và cgroup thực tế.

Khi chọn memory limit, tính đến:

- Heap hoặc runtime memory của ứng dụng.
- Native memory, thread stack và buffer.
- Cache và page cache tính vào cgroup theo cơ chế kernel.
- Sidecar/helper process nếu có.
- Startup peak, migration và warm-up.
- Số replica chạy đồng thời trên cùng host.

Đặt limit bằng đúng mức sử dụng trung bình thường không đủ. Phải có headroom cho peak và kiểm tra OOM behavior.

## 20. Kiểm tra memory của host và tổng ngân sách

Kiểm tra host:

~~~bash
free -h
docker stats
docker info
~~~

Đánh giá tổng ngân sách:

~~~text
Memory khả dụng cho workload
  = Memory host
  - OS và daemon
  - workload hiện hữu
  - dự phòng cho peak và vận hành
~~~

Tổng memory limit của các container có thể lớn hơn RAM vật lý nếu hệ thống overcommit. Điều đó không có nghĩa mọi container có thể đồng thời dùng hết limit.

Nếu nhiều service khởi động cùng lúc, startup peak có thể gây OOM dù mức sử dụng ổn định sau đó thấp hơn. Xem xét giới hạn concurrency, thứ tự start và resource headroom.

## 21. Kiểm tra PID limit và ulimit

Ứng dụng có thể tạo nhiều process/thread, mở file descriptor hoặc socket. Giới hạn PID:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    pids_limit: 200
~~~

Ulimit có thể cấu hình:

~~~yaml
services:
  api:
    image: example/api:1.0
    ulimits:
      nofile:
        soft: 4096
        hard: 8192
~~~

Trước launch, kiểm tra:

- Số worker/process tối đa của ứng dụng.
- Số thread và connection đồng thời.
- File descriptor cần cho socket, log, file dữ liệu.
- Giới hạn process của host và cgroup.
- Ulimit được Docker daemon/runtime chấp nhận.

Giới hạn quá thấp có thể gây lỗi fork, không tạo được thread, EMFILE hoặc từ chối kết nối. Giới hạn quá cao cũng có thể làm một workload chiếm tài nguyên host.

## 22. Kiểm tra I/O và storage constraints

Nếu container có block I/O limit hoặc weight, kiểm tra:

- Device path có đúng block device backing volume không.
- Kernel và cgroup controller có hỗ trợ không.
- Volume có nằm trên thiết bị đó không.
- BPS/IOPS có đủ cho startup, recovery và workload bình thường không.
- Weight có ý nghĩa trong môi trường tranh chấp thực tế không.

Không áp giới hạn I/O chỉ dựa trên tên mount point. Xác định thiết bị bằng findmnt và lsblk trên host.

Với database, I/O limit quá thấp có thể làm chậm recovery, WAL flush, checkpoint hoặc health check. Kiểm tra latency và queue cùng throughput.

## 23. Kiểm tra restart policy và health check

Restart policy quyết định Docker xử lý container khi process chính thoát:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Các policy thường gặp gồm no, on-failure, always và unless-stopped. Chọn theo vòng đời service và cách hệ thống vận hành.

Health check:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
~~~

Xác nhận healthcheck executable có trong image và có thể chạy bằng user của container. Start period cần đủ cho ứng dụng khởi tạo, nhưng không nên kéo dài để che lỗi readiness.

Unhealthy không đồng nghĩa process đã exited. Restart policy thường phản ứng với process exit, không tự động restart mọi container chỉ vì health status unhealthy.

## 24. Kiểm tra dependency và thứ tự khởi chạy

Một service có thể cần database, cache, message broker hoặc service discovery. Compose có thể khai báo dependency:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 10s
      timeout: 5s
      retries: 5
~~~

depends_on với điều kiện healthy có thể điều phối việc khởi chạy trong Compose, nhưng không thay thế retry logic của ứng dụng. Dependency có thể mất kết nối sau khi API đã chạy.

Trước launch:

- Xác nhận service dependency được khai báo và nằm trên network phù hợp.
- Xác nhận DNS service name.
- Xác nhận credential và secret.
- Kiểm tra health check thực sự phản ánh readiness cần thiết.
- Ứng dụng có retry/backoff và xử lý reconnect không?

## 25. Kiểm tra security options trước launch

Kiểm tra các tùy chọn có thể làm tăng quyền:

- privileged.
- network_mode: host, pid: host, ipc: host hoặc cgroup namespace host.
- devices và device_cgroup_rules.
- cap_add và cap_drop.
- security_opt.
- bind mount host path ở chế độ ghi.
- Docker socket hoặc host filesystem.
- user và user namespace.

Với service thông thường, ưu tiên:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
~~~

Chỉ thêm capability, device hoặc host namespace khi có yêu cầu kỹ thuật cụ thể. Kiểm tra quyền mount và dữ liệu trước khi khởi chạy.

## 26. Kiểm tra logging trước khi khởi chạy

Ứng dụng nên ghi log ra stdout/stderr hoặc có cấu hình logging driver phù hợp. Xác nhận:

- Log không chứa password, token hoặc secret.
- Có rotation hoặc giới hạn dung lượng log.
- Logging driver hoạt động trên daemon.
- Log destination có đủ dung lượng.
- Quyền ghi log file nếu ứng dụng ghi file riêng.

Ví dụ giới hạn log local:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
~~~

Tên driver và option cần được kiểm tra theo Docker Engine. Log không được rotate có thể làm đầy filesystem host.

## 27. Kiểm tra cấu hình Compose hoàn chỉnh

Ví dụ service có preflight rõ ràng:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    user: "10001:10001"
    environment:
      APP_MODE: production
      DATABASE_HOST: db.internal
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
      - app-data:/var/lib/app
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    cpus: 1.5
    mem_limit: 1g
    mem_reservation: 512m
    pids_limit: 200
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
    networks:
      - app-net

volumes:
  app-data:

networks:
  app-net:
    driver: bridge
~~~

Đây là cấu hình minh họa. Các trường resource và health check phải được xác nhận với phiên bản Compose/Engine đang dùng. Source ./config phải tồn tại trong môi trường của daemon; UID 10001 phải có quyền đọc; thư mục dữ liệu volume phải được khởi tạo phù hợp; port 8080 host phải rảnh và chỉ bind loopback theo yêu cầu.

Render cấu hình:

~~~bash
docker compose config
~~~

Nếu cấu hình không đúng, sửa nguồn YAML hoặc biến môi trường rồi render lại trước khi khởi chạy.

## 28. Preflight port, volume và tài nguyên bằng lệnh host

Trên Linux host, một bộ kiểm tra ban đầu:

~~~bash
# Docker daemon và context
docker context show
docker version
docker info

# Port đang lắng nghe
ss -ltnp
ss -lunp

# Dung lượng và inode
df -h
df -i

# Filesystem và thiết bị
findmnt -T /srv/app/data
lsblk -o NAME,MAJ:MIN,TYPE,SIZE,FSTYPE,MOUNTPOINTS

# Owner và permission
stat -c '%u:%g %a %n' /srv/app/data
namei -l /srv/app/data

# Container và volume hiện có
docker ps -a
docker volume ls
docker network ls
~~~

Các lệnh này là điểm bắt đầu. Chạy trên đúng host Docker daemon và thay path bằng đường dẫn thật của workload.

## 29. Tạo container trước, chưa start để kiểm tra cấu hình

Với Docker CLI, có thể tách create khỏi start:

~~~bash
docker pull example/api:1.4.2
docker create --name api-preflight \
  --publish 127.0.0.1:8080:8080 \
  --mount type=bind,source=/srv/app/config,target=/app/config,readonly \
  --mount source=app-data,target=/var/lib/app \
  --cpus 1.5 \
  --memory 1g \
  --pids-limit 200 \
  --user 10001:10001 \
  example/api:1.4.2
~~~

Sau create:

~~~bash
docker inspect api-preflight
docker inspect --format '{{json .HostConfig.PortBindings}}' api-preflight
docker inspect --format '{{json .Mounts}}' api-preflight
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}' api-preflight
~~~

Nếu cấu hình đúng, mới start:

~~~bash
docker start api-preflight
~~~

Nếu create đã thất bại, sửa port, mount, resource hoặc option trước khi thử lại. Nếu create thành công nhưng start thất bại, tiếp tục kiểm tra runtime, user, entrypoint và policy host.

## 30. Kiểm tra trạng thái sau khi khởi chạy

Sau start, xác nhận:

~~~bash
docker ps
docker ps -a
docker logs --timestamps --tail=200 api-preflight
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} health={{if .State.Health}}{{.State.Health.Status}}{{end}}' \
  api-preflight
~~~

Kiểm tra port:

~~~bash
docker port api-preflight
~~~

Kiểm tra resource:

~~~bash
docker stats --no-stream api-preflight
~~~

Kiểm tra mount:

~~~bash
docker inspect --format '{{json .Mounts}}' api-preflight
~~~

Xác nhận ứng dụng sẵn sàng bằng health check hoặc request kiểm thử từ đúng network/client. Container ở trạng thái running chưa bảo đảm service đã ready.

## 31. Phát hiện các cấu hình nguy hiểm trước launch

Một số cấu hình cần được xem xét kỹ:

| Cấu hình | Rủi ro | Hướng kiểm tra |
|---|---|---|
| Publish 0.0.0.0 hoặc bỏ host IP | Dịch vụ có thể mở trên mọi interface | Xác nhận client và firewall |
| Publish cổng quản trị | Lộ giao diện quản trị | Chỉ bind loopback/private network hoặc dùng gateway |
| Mount / hoặc /var/run/docker.sock | Quyền rộng lên host/daemon | Loại bỏ nếu không có yêu cầu đặc biệt |
| Bind mount read-write toàn thư mục host | Ứng dụng có thể sửa dữ liệu ngoài phạm vi | Thu hẹp source và dùng read-only khi có thể |
| privileged | Mở rộng capabilities/device access | Thay bằng capability/device tối thiểu |
| Không đặt memory limit trên host dùng chung | Một workload có thể gây áp lực memory lớn | Đặt ngân sách và giám sát |
| CPU quota quá thấp | Startup và health check có thể timeout | Đo workload và điều chỉnh |
| Không giới hạn log | Log có thể làm đầy disk | Cấu hình rotation |
| Restart policy không phù hợp | Restart loop hoặc khó dừng service | Chọn policy theo vận hành |

Không phải mọi cấu hình trong bảng đều luôn sai. Cần hiểu yêu cầu kỹ thuật, phạm vi truy cập và phương án giảm thiểu trước khi chấp nhận.

## 32. Các lỗi preflight thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Compose config báo biến rỗng | Thiếu biến shell hoặc .env | Khai báo biến bắt buộc và render lại |
| Image tag không khớp release | Dùng tag di chuyển hoặc sai tag | Xác minh digest |
| Port is already allocated | Port host đang được process/container khác dùng | Xác định owner, chọn port khác |
| Service không truy cập được từ host | Ứng dụng bind loopback bên trong container hoặc mapping sai | Kiểm tra listen address và port mapping |
| Bind source path không tồn tại | Sai path hoặc path theo host khác | Xác minh trên daemon host |
| Permission denied trên volume | UID/GID, ACL, LSM hoặc server policy | Kiểm tra owner số, group, ACL và policy |
| Volume chứa dữ liệu cũ | Named volume đã tồn tại | Kiểm tra và backup trước migration |
| Container bị OOM khi start | Memory limit thấp hoặc startup peak | Đo peak và điều chỉnh ngân sách |
| Health check timeout | Startup chậm, command sai hoặc thiếu binary | Xác minh healthcheck và start period |
| Không tạo được thread/process | PID limit hoặc ulimit quá thấp | Kiểm tra nhu cầu process và limits |
| Disk đầy ngay sau start | Log, temp hoặc dữ liệu ghi tăng nhanh | Kiểm tra filesystem, rotation và quota |
| Compose field bị bỏ qua/không hỗ trợ | Version/platform không hỗ trợ | Kiểm tra Compose/Engine và inspect kết quả |

## 33. Checklist preflight trước khi khởi chạy

### Image và cấu hình

- Đã xác nhận đúng Docker context và daemon host.
- Đã xác nhận image, tag/digest, architecture và source registry.
- Đã kiểm tra Entrypoint, Cmd, User và WorkingDir.
- Đã render Compose config với đúng file override, profile và environment.
- Biến bắt buộc không bị rỗng hoặc nội suy sai.
- Secret được cung cấp qua cơ chế phù hợp và không lộ trong log.

### Port và network

- Đã xác định client nào cần truy cập service.
- Host IP và host port được bind đúng phạm vi.
- Port chưa bị process/container khác chiếm.
- Port container khớp với địa chỉ/port ứng dụng listen.
- Firewall, reverse proxy và TLS đã được xem xét.
- Không publish port quản trị hoặc debug ngoài ý muốn.

### Volume và filesystem

- Source path và target path chính xác.
- Phân biệt rõ bind mount, named volume, tmpfs và plugin volume.
- Đã kiểm tra owner/group, UID/GID, supplementary groups và ACL.
- SELinux/AppArmor và user namespace được xem xét nếu host sử dụng.
- Read-only/read-write đúng mục đích.
- Đã đánh giá mount có che dữ liệu trong image không.
- Dung lượng, inode, quota và backup đáp ứng nhu cầu.

### Resource và runtime

- CPU limit/weight phù hợp workload.
- Memory limit có headroom cho startup peak.
- PID limit và ulimit đủ cho process/thread/file descriptor.
- I/O constraints không làm chậm startup hoặc recovery.
- Health check có binary và thời gian khởi tạo phù hợp.
- Restart policy phù hợp với quy trình vận hành.
- Dependency và network readiness đã được xác nhận.

### Bảo mật và vận hành

- Không bật privileged hoặc host namespace nếu không cần.
- Không mount Docker socket hoặc host path rộng ngoài yêu cầu.
- User không đặc quyền và capabilities được giới hạn.
- Logging có rotation và không chứa secret.
- Có kế hoạch quan sát, rollback và xử lý dữ liệu.
- Cấu hình cuối đã được inspect hoặc kiểm tra bằng lệnh tương đương.

## Kết luận

Kiểm tra trước khi khởi chạy giúp phát hiện sớm sai cấu hình và giảm rủi ro ảnh hưởng host hoặc dữ liệu. Hãy xác nhận đúng Docker context và image digest, render Compose config với đầy đủ biến/override, kiểm tra port theo host interface và xung đột, xác minh volume source/target cùng UID/GID/ACL/LSM, rồi đánh giá CPU, memory, PID, ulimit và I/O theo workload. Sau khi create, inspect port bindings, mounts và resource limits trước khi start; sau khi start, kiểm tra logs, health, port và mức sử dụng tài nguyên. Một container chỉ nên nhận traffic và ghi dữ liệu khi các điều kiện preflight quan trọng đã được xác nhận.
