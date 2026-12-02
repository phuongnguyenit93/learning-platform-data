# Root filesystem chỉ đọc và các điểm ghi cần cấp riêng

Trong chương **Bảo mật runtime và giảm quyền của container**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một biện pháp hardening quan trọng là chạy container với root filesystem chỉ đọc, sau đó cấp riêng những vị trí mà ứng dụng thật sự cần ghi.

Khi root filesystem chỉ đọc, tiến trình không thể tùy ý sửa file trong filesystem gốc của container. Các điểm ghi cần thiết như dữ liệu nghiệp vụ, file tạm, socket runtime, cache hoặc upload được cung cấp qua volume, bind mount hay tmpfs. Cách tổ chức này giảm khả năng attacker sửa binary, thay cấu hình, cài persistence hoặc ghi file vào các thư mục không dự kiến sau khi khai thác ứng dụng.

Read-only root filesystem không có nghĩa toàn bộ filesystem mà container nhìn thấy đều chỉ đọc. Một volume được mount ở chế độ ghi vẫn ghi được; tmpfs vẫn nhận dữ liệu tạm; bind mount cũng có thể ghi nếu không đặt read-only. Vì vậy, cần lập danh sách điểm ghi có chủ đích, gắn đúng loại mount và kiểm tra quyền của user chạy ứng dụng.

## 1. Root filesystem của container gồm những gì?

Image được tạo từ các layer filesystem. Khi tạo container, runtime kết hợp các layer image với filesystem layer dành cho container và các mount được cấu hình lúc chạy. Trong chế độ mặc định, tiến trình thường có thể ghi vào writable layer của container. Khi bật read-only root filesystem, runtime mount filesystem gốc của container ở chế độ chỉ đọc.

Có thể hình dung:

~~~text
Container filesystem view
├── /usr                 image files, read-only
├── /bin                 image files, read-only
├── /etc                 image files, read-only (trừ mount riêng)
├── /opt/app             application binaries, read-only
├── /var/lib/app         named volume, writable nếu được cấp
├── /tmp                 tmpfs, writable và tạm thời
├── /run/app             tmpfs, writable và tạm thời
└── /etc/app             bind mount cấu hình, thường read-only
~~~

Root filesystem là lớp nền chứa các đường dẫn như /usr, /etc, /opt và các thư mục khác của image. Mount được gắn vào một đường dẫn sẽ che khuất nội dung bên dưới tại mount point đó. Do đó, volume hoặc tmpfs có thể ghi dù root filesystem được đặt read-only.

~~~mermaid
flowchart TD
    A[Image filesystem] --> B[Root filesystem của container]
    B --> C[Read-only mount]
    C --> D[/usr, /etc, /opt/app: chỉ đọc]
    C --> E[/var/lib/app: volume riêng]
    C --> F[/tmp và /run/app: tmpfs riêng]
    C --> G[/etc/app: bind mount chỉ đọc]
    E --> H[Dữ liệu cần giữ lâu dài]
    F --> I[Dữ liệu tạm theo vòng đời container]
    G --> J[Cấu hình được quản lý bên ngoài]
~~~

Read-only root filesystem làm giảm vùng mà tiến trình có thể thay đổi, nhưng không tự bảo vệ dữ liệu trên volume được cấp quyền ghi. Nếu ứng dụng bị khai thác, attacker vẫn có thể sửa hoặc xóa dữ liệu trong các mount ghi mà tiến trình được phép truy cập.

## 2. Vì sao nên bật read-only root filesystem?

Trong container thông thường, attacker chiếm được process có thể tìm cách ghi file vào writable layer: thay binary, sửa script, tạo file cấu hình, cài công cụ hoặc lưu payload để tồn tại qua một số thao tác vận hành. Nếu root filesystem chỉ đọc, nhiều thao tác ghi này sẽ thất bại.

Các lợi ích chính:

- **Giảm persistence trong filesystem gốc:** process bị chiếm khó ghi binary hoặc script vào /usr, /bin, /opt và các vị trí không được cấp mount ghi.
- **Giảm thay đổi ngoài dự kiến:** ứng dụng chỉ ghi được vào những đường dẫn đã thiết kế.
- **Làm rõ ranh giới dữ liệu:** cấu hình, dữ liệu lâu dài và dữ liệu tạm được tách khỏi image.
- **Hỗ trợ tái tạo container:** trạng thái ứng dụng được lưu trong volume hoặc dịch vụ dữ liệu có chủ đích.
- **Phát hiện giả định sai của ứng dụng:** lỗi ghi vào rootfs chỉ ra những thư mục runtime cần được cấp riêng.

Read-only rootfs là một lớp hardening. Nó không thay thế non-root, capabilities tối thiểu, seccomp, AppArmor/SELinux, network policy, resource limits hay cập nhật image/kernel.

## 3. Phân loại các điểm ghi của ứng dụng

Trước khi bật read-only, cần xác định mọi đường dẫn ứng dụng có thể ghi. Có thể phân loại thành ba nhóm:

| Nhóm dữ liệu | Ví dụ đường dẫn | Loại mount thường phù hợp | Vòng đời |
| --- | --- | --- | --- |
| Dữ liệu nghiệp vụ lâu dài | /var/lib/app, database data directory, upload | Named volume hoặc storage ngoài | Cần tồn tại qua recreate |
| Dữ liệu tạm | /tmp, /var/tmp, file giải nén | tmpfs | Có thể mất khi container dừng |
| Runtime state | /run/app, PID file, Unix socket | tmpfs hoặc volume tùy nhu cầu | Thường chỉ cần khi process đang chạy |
| Cache có thể tạo lại | /var/cache/app, package/runtime cache | tmpfs hoặc volume cache | Có thể xóa và tái tạo |
| Log | stdout/stderr hoặc /var/log/app | Logging driver hoặc volume | Theo chính sách lưu log |
| Cấu hình | /etc/app, certificate, config file | Bind mount/secret chỉ đọc | Được quản lý bên ngoài image |
| File upload | /srv/app/uploads | Named volume hoặc object storage | Cần tồn tại qua lần triển khai |
| PID và lock | /run/app/app.pid, lock file | tmpfs | Không cần giữ sau khi process kết thúc |

Không phải mọi thư mục có tên cache đều có thể xóa tùy ý; một số ứng dụng lưu trạng thái quan trọng trong cache. Hãy đọc tài liệu ứng dụng và quan sát hành vi thực tế trước khi chọn loại mount.

### Các đường dẫn thường cần chú ý

- /tmp: file tạm, socket tạm hoặc file được tạo trong quá trình xử lý request.
- /var/tmp: dữ liệu tạm có thể tồn tại lâu hơn /tmp theo quy ước hệ thống; trong container, cần xác định ứng dụng có dựa vào semantics này không.
- /run và /var/run: PID file, Unix socket và runtime state; /var/run thường là symlink tới /run.
- /var/cache: cache ứng dụng hoặc thư viện.
- /var/log: file log nếu ứng dụng không ghi stdout/stderr.
- $HOME: cache, config người dùng, history hoặc file runtime của thư viện.
- /dev/shm: shared memory; Docker thường cấp tmpfs riêng và có thể điều chỉnh bằng --shm-size.

Với ứng dụng Java, java.io.tmpdir thường trỏ tới /tmp. Một số thư viện native hoặc công cụ có thể giải nén file vào thư mục tạm; cần kiểm thử nếu mount /tmp dùng noexec. Ứng dụng Node.js, Python, .NET hoặc Go cũng có thể ghi cache, file tạm hay runtime state theo cấu hình riêng.

## 4. Chọn đúng loại mount cho từng điểm ghi

Ba loại mount thường dùng để cấp điểm ghi:

### Named volume

Named volume phù hợp với dữ liệu cần tồn tại qua việc xóa và tạo lại container. Docker quản lý vòng đời volume độc lập với container.

~~~bash
docker volume create app-data

docker run -d \
  --name app \
  --read-only \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  example/app:1.0
~~~

Root filesystem chỉ đọc, còn /var/lib/app có thể ghi vào volume app-data theo quyền filesystem. Khi container bị xóa và tạo lại với cùng volume, dữ liệu vẫn còn.

Named volume không tự động backup hoặc mã hóa. Cần có chính sách backup, quyền truy cập và retention phù hợp.

### tmpfs

tmpfs tạo filesystem tạm trong bộ nhớ cho đường dẫn cần ghi nhưng không cần giữ qua vòng đời container.

~~~bash
docker run -d \
  --name app \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777 \
  --tmpfs /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750 \
  example/app:1.0
~~~

Trong ví dụ:

- /tmp được cấp tmpfs tối đa 64 MiB và mode 1777.
- /run/app có tmpfs tối đa 16 MiB, owner UID/GID 10001 và mode 0750.
- noexec, nosuid và nodev giảm một số cách sử dụng mount.
- Nội dung tmpfs mất khi mount/container kết thúc.

Dung lượng tmpfs tiêu thụ bộ nhớ và có thể chịu ảnh hưởng bởi memory cgroup và swap policy. size là giới hạn tối đa, không nhất thiết được cấp phát toàn bộ ngay khi tạo. Không đặt kích thước quá lớn mà không tính vào ngân sách memory của host.

Tùy chọn noexec có thể làm hỏng ứng dụng giải nén rồi chạy helper binary từ thư mục tạm. Chỉ bật khi đã kiểm thử. nosuid và nodev cũng cần được đánh giá theo nhu cầu ứng dụng.

### Bind mount

Bind mount dùng một đường dẫn cụ thể trên host. Nó phù hợp với cấu hình, certificate hoặc dữ liệu do hệ thống bên ngoài quản lý.

Mount cấu hình ở chế độ chỉ đọc:

~~~bash
docker run -d \
  --name app \
  --read-only \
  --mount type=bind,src="$(pwd)/config",dst=/etc/app,readonly \
  example/app:1.0
~~~

Container có thể đọc file cấu hình nhưng không sửa được thư mục nguồn qua mount này. Bind mount ghi có thể được dùng cho dữ liệu cần trao đổi với host, nhưng làm tăng coupling và cần kiểm soát owner, permission, SELinux label và đường dẫn nguồn.

### Bảng lựa chọn

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Database hoặc dữ liệu người dùng | Named volume hoặc storage chuyên dụng | Cần tồn tại độc lập với container |
| File tạm trong request | tmpfs | Không cần giữ sau vòng đời container |
| PID/socket runtime | tmpfs tại /run/... | Trạng thái chỉ cần khi process chạy |
| Cấu hình do operator quản lý | Bind mount read-only hoặc secret mount | Container chỉ cần đọc |
| Log | stdout/stderr và logging driver | Tách log khỏi filesystem container |
| Cache tái tạo được | tmpfs hoặc volume cache | Chọn theo dung lượng và khả năng tạo lại |
| File upload lớn | Named volume hoặc object storage | Cần dung lượng và chính sách retention rõ ràng |

## 5. Bật read-only root filesystem bằng Docker CLI

Docker hỗ trợ --read-only khi tạo container:

~~~bash
docker run -d \
  --name web \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777 \
  --mount type=volume,src=web-data,dst=/var/lib/web \
  --mount type=bind,src="$(pwd)/config",dst=/etc/web,readonly \
  --publish 127.0.0.1:8080:8080 \
  example/web:1.0
~~~

Lệnh giả định:

- Volume web-data đã được tạo hoặc Docker có thể tạo theo cách mount đã chọn.
- Thư mục config tồn tại trên host.
- Ứng dụng chạy bằng UID/GID 10001 và lắng nghe cổng 8080.
- Ứng dụng chỉ cần ghi vào /tmp và /var/lib/web.
- Cấu hình trong /etc/web chỉ cần đọc.

Nếu ứng dụng cần ghi vào /run, /var/cache hoặc $HOME, phải cấp mount tương ứng. Không nên tắt --read-only chỉ để bỏ qua một lỗi Read-only file system; hãy xác định đường dẫn nào cần ghi và chọn loại mount đúng.

Tạo volume trước nếu muốn quản lý rõ ràng:

~~~bash
docker volume create web-data
~~~

Kiểm tra cấu hình sau khi tạo:

~~~bash
docker inspect web --format '{{.HostConfig.ReadonlyRootfs}}'
docker inspect web --format '{{json .Mounts}}'
~~~

ReadonlyRootfs phải là true; danh sách mount cho biết target nào có thể ghi hoặc chỉ đọc theo cấu hình.

## 6. Cấu hình trong Docker Compose

Compose hỗ trợ thuộc tính read_only cho service, cùng tmpfs và volumes để cấp các điểm ghi riêng.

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
      - /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777
      - /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750
    volumes:
      - type: volume
        source: app-data
        target: /var/lib/app
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
    ports:
      - "127.0.0.1:8080:8080"

volumes:
  app-data:
~~~

Trong cấu hình:

- read_only: true đặt root filesystem của service ở chế độ chỉ đọc.
- tmpfs cấp vùng ghi tạm cho /tmp và /run/app.
- Named volume app-data giữ dữ liệu tại /var/lib/app.
- Bind mount ./config chỉ cho phép đọc.
- cap_drop: ALL và no-new-privileges là các lớp hardening bổ sung, cần kiểm thử tương thích ứng dụng.

Cú pháp tmpfs và các tùy chọn mount phụ thuộc nền tảng/runtime. Hãy kiểm tra Compose file bằng docker compose config và thử khởi động trên đúng môi trường triển khai.

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
~~~

Nếu một service có nhiều điểm ghi, khai báo mount riêng cho từng đường dẫn thay vì cấp quyền ghi rộng cho /var hoặc /home.

## 7. Chuẩn bị quyền ghi cho non-root user

Read-only rootfs thường được triển khai cùng non-root user. Khi đó, không chỉ cần mount writable mà còn phải bảo đảm UID/GID của tiến trình có quyền ghi vào mount.

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -u 10001 -G app app \
    && mkdir -p /var/lib/app /run/app \
    && chown -R 10001:10001 /var/lib/app /run/app \
    && chmod 1777 /tmp

WORKDIR /opt/app
COPY --chown=10001:10001 app /opt/app/app

USER 10001:10001
ENTRYPOINT ["/opt/app/app"]
~~~

Ứng dụng chạy bằng UID/GID 10001. Tuy nhiên, khi mount volume lên /var/lib/app, quyền của volume thực tế sẽ quyết định process có ghi được hay không. Với named volume rỗng, Docker có thể khởi tạo nội dung từ mount point trong image theo hành vi copy-up; volume đã có dữ liệu thì quyền hiện tại của volume được giữ.

Nếu volume được tạo sẵn hoặc được provision từ storage bên ngoài, cần chuẩn bị ownership phù hợp. Có thể dùng init job hoặc thao tác quản trị storage để thiết lập quyền trước khi ứng dụng chạy. Không nên chạy ứng dụng bằng root chỉ để sửa quyền mỗi lần khởi động.

### Kiểm tra UID/GID và permission

~~~bash
docker exec api id
docker exec api ls -ldn /var/lib/app /run/app /tmp
docker exec api sh -c 'touch /var/lib/app/write-test'
~~~

Nếu image không có shell hoặc lệnh id, ls, touch, dùng một helper container được kiểm soát gắn cùng volume hoặc công cụ chẩn đoán trên host.

### Rootless và user namespace

Với rootless Docker hoặc user namespace remapping, UID/GID trong container có thể được ánh xạ sang ID khác trên host. Bind mount đặc biệt nhạy cảm với mapping này. Cần kiểm tra quyền từ góc nhìn của tiến trình trong container và quyền thực tế trên host; không giả định UID 10001 trong container luôn là UID 10001 trên host.

## 8. Thiết kế điểm ghi cho các loại ứng dụng

### API stateless

API stateless thường không cần lưu trạng thái nghiệp vụ trong rootfs. Có thể:

- Đặt rootfs read-only.
- Dùng tmpfs cho /tmp và /run/app.
- Ghi log ra stdout/stderr.
- Lưu upload hoặc dữ liệu cần giữ vào object storage hoặc volume riêng.
- Mount cấu hình và certificate ở chế độ chỉ đọc.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    user: "10001:10001"
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777
      - /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750
    volumes:
      - type: bind
        source: ./config
        target: /etc/app
        read_only: true
~~~

Nếu ứng dụng ghi cache hoặc file upload, phải cấp vị trí riêng hoặc chuyển sang storage ngoài.

### Database

Database cần ghi vào data directory và có thể cần thêm WAL, transaction log, socket hoặc file tạm. Ví dụ PostgreSQL:

~~~yaml
services:
  db:
    image: postgres:16
    read_only: true
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=128m
      - /run/postgresql:rw,noexec,nosuid,nodev,size=16m
    stop_grace_period: 2m

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ví dụ minh họa các điểm ghi thường gặp; data directory, socket và temp directory thực tế phụ thuộc image và cấu hình PostgreSQL. Phải kiểm thử đúng image/version trước khi bật read-only rootfs. Không đưa WAL hoặc tablespace sang mount khác nếu chưa có thiết kế backup và recovery phù hợp.

### Worker xử lý file

Worker có thể cần thư mục tạm để giải nén hoặc xử lý file lớn. Dữ liệu đầu vào/đầu ra cần giữ phải được mount riêng; vùng staging có thể dùng tmpfs nếu giới hạn dung lượng phù hợp.

~~~yaml
services:
  worker:
    image: example/worker:1.0
    read_only: true
    user: "10001:10001"
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=256m,mode=1777
    volumes:
      - type: volume
        source: job-data
        target: /var/lib/worker
      - type: bind
        source: ./trusted-input
        target: /input
        read_only: true

volumes:
  job-data:
~~~

Không dùng tmpfs cho file lớn nếu nó có thể làm memory pressure hoặc OOM. Với dữ liệu staging lớn, dùng volume tạm có quota hoặc storage riêng.

## 9. Log, cache và thư mục home

### Log

Ứng dụng container nên ưu tiên ghi log ra stdout/stderr để Docker logging driver hoặc nền tảng thu thập log quản lý. Nếu ứng dụng bắt buộc ghi file, cấp volume hoặc tmpfs cho đúng thư mục log và thiết lập rotation/retention. Không mount toàn bộ /var/log ở chế độ ghi nếu chỉ một service cần một thư mục con.

### Cache

Cache có thể được tạo lại thường phù hợp với tmpfs nếu nhỏ và không cần giữ. Cache lớn hoặc tốn chi phí tạo lại có thể cần volume riêng. Trước khi xóa cache, xác nhận nó không chứa trạng thái quan trọng hoặc dữ liệu cần giữ.

### HOME

Một số runtime và thư viện ghi vào $HOME, ví dụ .cache, .config, history hoặc file runtime của thư viện. Nếu HOME trỏ tới /root trong khi process chạy non-root và rootfs read-only, ứng dụng có thể lỗi. Có thể đặt HOME vào thư mục tạm:

~~~dockerfile
ENV HOME=/tmp/app-home
~~~

Sau đó tạo thư mục với permission phù hợp lúc khởi động hoặc dùng tmpfs riêng cho đường dẫn đó. Nếu nội dung trong HOME cần tồn tại, cấp volume riêng thay vì tmpfs.

## 10. Các điểm ghi đặc thù cần kiểm tra

| Thành phần | Điểm ghi có thể phát sinh | Cách xử lý |
| --- | --- | --- |
| PID file | /run, /var/run | tmpfs tại đúng runtime directory |
| Unix socket | /run/app, /var/run/app | tmpfs hoặc socket mount được quản lý |
| Java temp | /tmp, java.io.tmpdir | tmpfs đủ dung lượng; kiểm tra noexec |
| JVM crash dump | Đường dẫn dump cấu hình | Tắt nếu không cần hoặc cấp mount có quota |
| Python bytecode/cache | __pycache__, $HOME/.cache | Đặt cache vào tmpfs hoặc cấu hình không ghi bytecode nếu phù hợp |
| Node cache | $HOME/.npm, cache thư viện | Tắt cache runtime hoặc cấp volume/cache riêng |
| File upload | Thư mục upload ứng dụng | Named volume hoặc object storage |
| Database temp | Thư mục tạm của engine | tmpfs hoặc storage tạm đủ dung lượng |
| Package manager | /var/cache, /var/lib | Không chạy cài package khi runtime; chuẩn bị trong image build |
| Core dump | Working directory hoặc cấu hình kernel | Tắt hoặc cấp vị trí có kiểm soát |
| Shared memory | /dev/shm | Điều chỉnh --shm-size khi cần |
| Certificate update | /etc/ssl, trust store | Build vào image hoặc mount cấu hình read-only đã chuẩn bị |

Ứng dụng có thể có đường dẫn ghi riêng do framework hoặc biến môi trường điều khiển. Hãy kiểm tra tài liệu và log khi chạy với rootfs read-only để xác định chính xác.

## 11. Read-only rootfs không làm mọi mount thành read-only

Một container có thể đồng thời có:

- Root filesystem chỉ đọc.
- Volume dữ liệu đọc/ghi.
- tmpfs đọc/ghi.
- Bind mount cấu hình chỉ đọc.
- Secret mount chỉ đọc.
- Một số mount đặc biệt do runtime quản lý.

Quyền của từng mount được quyết định riêng. Vì vậy, câu “container chạy read-only” thường là cách nói tắt cho rootfs chỉ đọc, không có nghĩa process không thể ghi bất kỳ dữ liệu nào.

Ví dụ:

~~~bash
docker run --read-only \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  --mount type=bind,src="$(pwd)/config",dst=/etc/app,readonly \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  example/app:1.0
~~~

Trong cấu hình này, process có thể ghi vào /var/lib/app và /tmp, đọc cấu hình tại /etc/app, nhưng không thể ghi tùy ý vào phần root filesystem còn lại.

Nếu mount volume ở chế độ read-only, ứng dụng sẽ không ghi được vào đó dù volume vốn có thể ghi. Với --mount, dùng thuộc tính readonly hoặc read-only theo cú pháp CLI được hỗ trợ; với Compose, dùng read_only: true trên volume entry.

## 12. Kiểm chứng read-only root filesystem

Sau khi chạy container, kiểm tra cấu hình runtime:

~~~bash
docker inspect app --format '{{.HostConfig.ReadonlyRootfs}}'
docker inspect app --format '{{json .Mounts}}'
~~~

Thử ghi vào một đường dẫn thuộc rootfs:

~~~bash
docker exec app sh -c 'touch /etc/read-only-probe'
~~~

Với rootfs read-only, thao tác trên dự kiến thất bại với lỗi Read-only file system hoặc lỗi quyền tương ứng. Để phân biệt lỗi mount với lỗi permission, xem thông báo cụ thể và mount options.

Thử ghi vào tmpfs:

~~~bash
docker exec app sh -c 'touch /tmp/write-probe && ls -l /tmp/write-probe'
~~~

Thử ghi vào volume:

~~~bash
docker exec app sh -c 'touch /var/lib/app/write-probe && ls -l /var/lib/app/write-probe'
~~~

Hai thao tác sau chỉ thành công nếu mount tồn tại, ở chế độ ghi và UID/GID của process có quyền. Nếu image không có shell hoặc lệnh touch, dùng một helper container phù hợp hoặc kiểm tra từ host.

Kiểm tra mount table trong container:

~~~bash
docker exec app sh -c 'cat /proc/self/mountinfo'
~~~

findmnt có thể trình bày dễ đọc hơn nếu image có công cụ đó. Trên host, có thể kết hợp docker inspect, mount và thông tin runtime để xác minh mount source, target và read-only flag.

## 13. Chẩn đoán lỗi sau khi bật read-only

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Read-only file system khi khởi động | Ứng dụng ghi vào rootfs | Xác định path và cấp tmpfs/volume phù hợp |
| Permission denied trên volume | UID/GID hoặc mode không cho phép ghi | Kiểm tra owner, group, ACL và user namespace |
| API chạy nhưng request upload lỗi | Thư mục upload chưa được mount | Cấp named volume hoặc object storage |
| Database không khởi động | Data, WAL, socket hoặc temp path chưa được cấp | Kiểm tra cấu hình engine và mount từng path cần thiết |
| Ứng dụng không tạo PID/socket | /run hoặc thư mục con chỉ đọc | Cấp tmpfs với owner/mode đúng |
| Java không chạy helper trong /tmp | tmpfs có noexec nhưng ứng dụng cần thực thi file tạm | Bỏ noexec cho mount cụ thể sau đánh giá rủi ro hoặc đổi đường dẫn |
| Cache bị mất sau restart | Cache nằm trên tmpfs | Chấp nhận tái tạo hoặc chuyển sang volume nếu cần giữ |
| Container khởi động được nhưng mất dữ liệu sau recreate | Dữ liệu ghi vào tmpfs hoặc writable layer | Chuyển dữ liệu lâu dài sang volume/storage ngoài |
| Volume ghi được nhưng rootfs vẫn thay đổi | Mount đang che một phần đường dẫn; cấu hình read-only chưa bật | Kiểm tra ReadonlyRootfs và mount list |
| Compose báo cấu hình mount sai | Cú pháp hoặc tính năng không được phiên bản hỗ trợ | Chạy docker compose config, kiểm tra phiên bản |

### Tìm đường dẫn đang bị ghi

Có thể dùng nhiều cách:

- Đọc log ứng dụng để tìm EROFS (read-only filesystem), EACCES hoặc Permission denied.
- Chạy ứng dụng trong môi trường thử nghiệm với strace -f -e trace=file nếu công cụ và quyền cho phép.
- Kiểm tra cấu hình framework như temp directory, cache path, upload path và log path.
- So sánh mount table trước/sau khi chạy.
- Tạo test với rootfs read-only rồi bổ sung từng mount một để xác định đúng điểm ghi.

Không nên cấp quyền ghi cho toàn bộ /var, /etc hoặc / chỉ để làm ứng dụng chạy. Hãy cấp đúng thư mục nhỏ nhất và kiểm tra lại.

## 14. Read-only rootfs trong Kubernetes

Kubernetes có thuộc tính readOnlyRootFilesystem trong securityContext của container. Những điểm ghi cần thiết được cấp qua volumeMounts, ví dụ emptyDir cho dữ liệu tạm và PersistentVolumeClaim cho dữ liệu lâu dài.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web
spec:
  containers:
    - name: web
      image: example/web:1.0
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
      volumeMounts:
        - name: tmp
          mountPath: /tmp
        - name: app-data
          mountPath: /var/lib/web
  volumes:
    - name: tmp
      emptyDir:
        medium: Memory
        sizeLimit: 64Mi
    - name: app-data
      persistentVolumeClaim:
        claimName: web-data
~~~

emptyDir với medium Memory dùng tmpfs; dữ liệu bị xóa khi Pod bị loại bỏ. PersistentVolumeClaim cung cấp storage có vòng đời riêng theo chính sách storage class và reclaim policy. Các mount này có thể ghi dù root filesystem của container chỉ đọc.

Kubernetes manifest là ví dụ khái niệm; cần cấu hình StorageClass/PVC và quyền filesystem phù hợp. Với nhiều container cùng mount volume, cần xác định access mode và hành vi driver.

## 15. Rủi ro và giới hạn của các điểm ghi riêng

Read-only rootfs giảm khả năng sửa filesystem nền, nhưng mount ghi vẫn là bề mặt tấn công:

- Volume chứa dữ liệu nhạy cảm có thể bị đọc hoặc xóa nếu process bị chiếm.
- Bind mount ghi có thể làm thay đổi file trên host.
- tmpfs có thể bị lấp đầy, gây memory pressure.
- Volume cache hoặc upload có thể tăng dung lượng tới khi hết storage.
- Mount có quyền quá rộng có thể cho phép process sửa file của workload khác.
- Dữ liệu tạm có thể vô tình chứa token hoặc secret.

Biện pháp giảm rủi ro:

1. Chỉ mount thư mục cần thiết.
2. Dùng read-only cho config, certificate và input không cần sửa.
3. Chọn tmpfs cho dữ liệu tạm và đặt size limit.
4. Đặt quota/monitoring cho volume nếu storage hỗ trợ.
5. Dùng UID/GID và permission tối thiểu.
6. Tách volume theo ứng dụng hoặc loại dữ liệu.
7. Không mount host root hoặc Docker socket.
8. Sao lưu volume dữ liệu lâu dài.
9. Giám sát disk usage, inode và memory.
10. Kiểm thử restore và vòng đời dữ liệu.

## 16. Checklist triển khai read-only root filesystem

| Hạng mục | Câu hỏi cần xác nhận |
| --- | --- |
| Root filesystem | read_only/--read-only đã bật chưa? |
| User | Ứng dụng có chạy bằng non-root UID/GID không? |
| /tmp | Có cần ghi không, dung lượng tối đa bao nhiêu, noexec có tương thích không? |
| /run | PID/socket cần ở đâu, owner và mode có đúng không? |
| $HOME | Runtime có ghi cache/config vào home không? |
| Cache | Cache có thể tái tạo hay cần volume riêng? |
| Logs | Ứng dụng ghi stdout/stderr hay file? |
| Database/data | Dữ liệu lâu dài đã mount vào named volume/storage riêng chưa? |
| Upload | File người dùng có được giữ qua recreate không? |
| Config/secrets | Mount có read-only và quyền đọc tối thiểu không? |
| Permissions | UID/GID có ghi được đúng mount không? |
| tmpfs | Size limit và memory budget đã được tính chưa? |
| Bind mount | Source path trên host có đúng và được bảo vệ không? |
| Runtime | Đã kiểm tra docker inspect và mount table chưa? |
| Restore | Dữ liệu volume có backup và quy trình phục hồi không? |
| Compatibility | Đã thử startup, request, shutdown và recreate với rootfs read-only chưa? |

## Những ngộ nhận thường gặp

**“Bật --read-only là container không ghi được ở bất kỳ đâu.”** Root filesystem chỉ đọc; volume và tmpfs được mount ở chế độ ghi vẫn có thể nhận dữ liệu.

**“Chỉ cần cấp volume cho /var.”** Mount rộng làm tăng bề mặt ghi và che khuất nhiều nội dung image. Hãy cấp từng đường dẫn ứng dụng thực sự cần.

**“tmpfs phù hợp với mọi dữ liệu tạm, không cần giới hạn.”** tmpfs dùng bộ nhớ và có thể gây memory pressure. Cần đặt size và tính vào memory budget.

**“Volume có thể ghi thì process nào cũng ghi được.”** UID/GID, mode, ACL, user namespace và mount options vẫn quyết định quyền truy cập.

**“Rootfs read-only thay thế non-root.”** Process chạy root vẫn có quyền rộng trên các mount được cấp và có thể có capabilities nhạy cảm. Nên kết hợp non-root và giảm capabilities.

**“Log phải ghi vào /var/log.”** Container thường có thể ghi log ra stdout/stderr để logging driver thu thập, tránh cần mount ghi chỉ cho log file.

**“Lỗi Read-only file system có nghĩa phải tắt read-only.”** Thường chỉ ra một điểm ghi chưa được thiết kế. Hãy xác định path và cấp mount nhỏ nhất phù hợp.

## Kết luận

Read-only root filesystem giúp giới hạn nơi tiến trình container có thể thay đổi sau khi khởi chạy. Để ứng dụng hoạt động, hãy phân loại đường dẫn ghi thành dữ liệu lâu dài, dữ liệu tạm, runtime state, cache và log; sau đó cấp named volume, bind mount hoặc tmpfs đúng vị trí và quyền. Cấu hình non-root, ownership phù hợp, mount read-only cho dữ liệu chỉ đọc và giới hạn dung lượng giúp giảm rủi ro từ các điểm ghi được cấp.

Trước khi triển khai, kiểm tra hành vi ghi của ứng dụng, xác minh ReadonlyRootfs, mount list, UID/GID và thử các thao tác ghi trong môi trường thử nghiệm. Dữ liệu cần giữ phải nằm trong volume hoặc storage có backup; dữ liệu tạm có thể đặt trên tmpfs với giới hạn phù hợp. Kết hợp read-only rootfs với capabilities tối thiểu, seccomp, LSM và giám sát tạo ra một cấu hình runtime dễ kiểm soát và dễ tái tạo hơn.
