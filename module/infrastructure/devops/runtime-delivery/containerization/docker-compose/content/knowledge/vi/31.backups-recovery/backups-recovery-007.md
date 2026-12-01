# Xử lý xóa nhầm volume, đổi tên project hoặc mount sai đường dẫn trong Docker Compose

## Mục tiêu học tập

Một ứng dụng Docker Compose đang hoạt động có thể bỗng trả dữ liệu rỗng sau khi triển khai, trong khi container và healthcheck vẫn báo `running` hoặc `healthy`. Có ít nhất ba tình huống dễ bị nhầm với nhau: **volume thật sự bị xóa**, **project name đổi làm Compose dùng một volume khác**, hoặc **bind mount sai đường dẫn che khuất dữ liệu vẫn còn**. Hành động xử lý khác nhau đáng kể. Nếu chưa chẩn đoán mà chạy `docker compose down -v`, `docker volume prune` hoặc seed lại database, bạn có thể biến một sự cố cấu hình có thể sửa nhanh thành mất dữ liệu thật.

Bài thuộc chương **Sao lưu và phục hồi** của module `DEVOPS_DOCKER_COMPOSE`. Nội dung phục vụ mục tiêu dùng Compose khai báo và vận hành stack nhiều container có service, network, volume, biến môi trường và healthcheck, đồng thời thiết lập các thao tác backup, restore và xử lý sự cố trên host phát triển, kiểm thử hoặc vận hành.

Sau bài học, bạn có thể:

1. Phân biệt named volume, anonymous volume, bind mount và external volume; biết chính xác dữ liệu thuộc **Docker daemon host** nào.
2. Phân loại “dữ liệu biến mất” thành **dữ liệu bị hủy**, **đang nhìn nhầm volume/project/daemon**, **mount sai đè lên thư mục**, hoặc **ứng dụng mở sai database/path**.
3. Áp dụng quy trình phản ứng ban đầu **dừng ghi, giữ bằng chứng, không tạo/xóa thêm tài nguyên**, rồi kiểm tra Compose project, file cấu hình, mount thực tế và volume còn tồn tại.
4. Hiểu ảnh hưởng của `-p`, `COMPOSE_PROJECT_NAME`, top-level `name`, working directory và các thuộc tính `volumes.<key>.name`/`external`.
5. Dùng `docker compose config`, `ps -a`, `docker inspect` (phần `Mounts`), `docker volume ls` và `docker volume inspect` để truy vết volume đúng mà không dựa vào tên đoán.
6. Dựng lab gồm **Nginx web**, **Alpine seed** và **Alpine verify** có named volume chứa dấu vết dữ liệu, mount read-only và healthcheck. Lab chỉ dùng dữ liệu giả lập.
7. Mô phỏng đổi project name khiến một volume mới rỗng xuất hiện, rồi tìm lại volume cũ mà không ghi đè dữ liệu.
8. Mô phỏng bind mount trỏ sang thư mục trống, quan sát việc mount che dữ liệu, kiểm tra path trên daemon host và sửa model Compose.
9. Tạo backup tar có checksum từ một volume **đã ổn định**, kiểm tra archive, rồi restore sang **volume mới** và xác minh bằng hash/dấu vết ứng dụng.
10. Nêu giới hạn của việc chép raw filesystem khi database đang ghi; phân biệt backup nhất quán, database dump/snapshot, RPO/RTO, PITR và thử restore định kỳ.
11. Xây dựng runbook cho sự cố đã thực sự xóa volume, không hứa Docker có “thùng rác” để undelete, biết khi nào cần backup/snapshot hoặc hỗ trợ forensics.
12. Bảo vệ credentials, dữ liệu riêng tư, quyền Docker daemon, backup encryption/retention và không để một bài diễn tập làm hỏng dữ liệu staging/production.

> **Phạm vi và an toàn:** Lab mặc định **không xóa bất kỳ volume nào**. Ví dụ backup/restore sử dụng volume dữ liệu tĩnh trong một project demo và tạo đích mới để tránh ghi đè. Không thực hiện lệnh xóa, format, prune hoặc restore vào volume production mà chưa có quyền, bản backup được xác minh và kế hoạch ứng phó. Chưa có một lệnh `docker compose up` nào tự bảo đảm khả năng khôi phục dữ liệu.

## 1. “Mất dữ liệu” là triệu chứng, không phải kết luận

Khi người dùng báo “cơ sở dữ liệu trống sau deploy”, chưa đủ để kết luận volume đã bị xóa. Trước tiên hỏi:

- Ứng dụng đang chạy trên **đúng Docker context/host** không?
- Compose đang dùng **đúng project name** không?
- Container có mount **đúng volume/source** tại **đúng target** không?
- Ứng dụng có đọc đúng database/schema/path không?
- Dữ liệu **vẫn ở volume cũ** nhưng container mới đang mount volume khác?
- Dữ liệu bị một bind mount trống **che khuất**, không phải xóa?
- Volume đã bị remove/prune thật, hay database tự reset vì init script/migration?
- Có backup/snapshot/PITR được **kiểm tra restore** chưa?

### Bốn tình huống nhìn giống nhau

| Tình huống | Dấu hiệu người dùng thấy | Dữ liệu gốc có thể ở đâu? | Hành động đầu tiên |
|---|---|---|---|
| Named volume bị xóa thật | Container mới khởi tạo dữ liệu trống; inspect volume cũ không thấy | Backup, snapshot storage, external provider, dữ liệu còn trong bản sao khác | **Ngừng ghi**, giữ logs/audit, kiểm tra backup. |
| Đổi `-p`/project name | Stack chạy bình thường nhưng dùng volume mới `projectB_data` | Volume cũ `projectA_data` còn trên cùng daemon | Kiểm tra project và liệt kê/inspect volume cũ. |
| Sai bind mount path | File/DB không hiện, hoặc Docker tạo thư mục nguồn rỗng | Named volume ban đầu hoặc đúng host directory khác | Xem `docker inspect .Mounts` và path thực tế; **không seed lại**. |
| Sai app config/schema | Mount và volume đúng nhưng query không thấy record | Database/schema/bảng/namespace khác; query/credential có thể đổi | Kiểm tra cấu hình ứng dụng, logs và read-only query có kiểm soát. |

Một healthcheck `200 OK` có thể chỉ kiểm tra HTTP server còn sống; nó **không chứng minh** record nghiệp vụ vẫn có. Với dữ liệu quan trọng, cần phép kiểm chứng có ngữ nghĩa: marker, số bản ghi, checksum, migration version hoặc query nghiệp vụ read-only.

## 2. Luồng phản ứng đầu tiên: ưu tiên không gây thêm hại

~~~mermaid
flowchart TD
    A["Phát hiện dữ liệu trống/không thấy"] --> B["Dừng job ghi, migration, seed,<br/>cleanup tự động nếu được phép"]
    B --> C["Ghi nhận host/context, project,<br/>image, thời gian, config revision"]
    C --> D["docker compose config / ps / inspect<br/>volume ls / volume inspect"]
    D --> E{"Volume gốc còn trên daemon?"}
    E -->|Có| F{"Container mount đúng source/target?"}
    F -->|Không| G["Sai project, bind path,<br/>anonymous hoặc external mapping"]
    F -->|Có| H["Điều tra app DB/path/schema,<br/>entrypoint và dữ liệu"]
    E -->|Không| I["Xác định thao tác xóa, backup,<br/>snapshot/provider/PITR"]
    G --> J["Thử phục hồi read-only<br/>hoặc trên volume mới"]
    H --> J
    I --> J
    J --> K["Xác nhận tính toàn vẹn và<br/>recovery plan trước chuyển traffic"]
~~~

**Ưu tiên số một: tránh ghi thêm vào nơi có thể chứa dữ liệu quan trọng.** Chẳng hạn, một service database có init script tự tạo schema khi thư mục dữ liệu rỗng. Việc vội vàng `up -d`/seed lại trên volume sai vừa tạo có thể làm lẫn dữ liệu mới và cũ, khiến quá trình phục hồi khó hơn.

Trong sự cố production, quyết định tạm dừng writer hoặc chuyển hệ thống sang maintenance/read-only phải theo quyền và quy trình incident response của tổ chức. Không dừng/xóa toàn bộ production stack theo một câu lệnh sao chép từ bài học.

### Phải lưu gì trước khi thay đổi thêm?

Một gói chứng cứ tối thiểu:

~~~text
incident-evidence/
├── timestamp-and-context.txt
├── compose-effective-redacted.txt
├── compose-ps.txt
├── service-logs.txt
├── container-mounts.txt
├── volume-list.txt
├── volume-metadata.txt
├── last-known-good-release.txt
└── backup-inventory.txt
~~~

Tên file trên mô tả **artifact vận hành**, không phải lệnh bắt buộc phải tạo trong lab. Không dump toàn bộ environment, secrets, `docker inspect` hay raw `docker compose config` vào ticket/CI public; nhiều trường có thể chứa credential và đường dẫn nhạy cảm.

## 3. Bốn kiểu mount và vòng đời khác nhau

### 3.1. Named volume do Compose quản lý

~~~yaml
services:
  db:
    image: example/database:approved
    volumes:
      - db_data:/var/lib/database

volumes:
  db_data:
~~~

Đây là **snippet khái niệm**; image/đường dẫn database thực tế tùy engine, không copy làm stack chạy. Với project name `shopdev`, named volume thông thường được tạo theo tên dạng:

~~~text
shopdev_db_data
~~~

Khi đổi project name thành `shoptest`, Compose có thể tạo **volume khác** `shoptest_db_data`. Dữ liệu cũ không nhất thiết bị xóa; container mới chỉ không còn mount volume cũ nữa.

`docker compose down` mặc định **giữ named volume**. Còn `docker compose down -v` có thể xóa named volumes do Compose quản lý và anonymous volumes gắn với container trong project, tùy nguồn và khả năng quản lý; đây là thao tác **phá dữ liệu**, không phải cleanup vô hại.

### 3.2. Anonymous volume

~~~yaml
services:
  cache:
    image: example/cache:approved
    volumes:
      - /var/cache/app
~~~

Đây là một mount volume **không có tên được khai báo rõ**. Khi container bị thay hoặc xóa, việc tìm lại anonymous volume thường khó hơn vì không có tên logic `db_data` trong mô hình. `down -v` có thể xóa anonymous volume của container; không nên dùng anonymous volume cho dữ liệu database cần quy trình restore/ownership rõ ràng.

Một số image có `VOLUME` trong Dockerfile, nên cần xem cả mount **thực tế** của container. Không chỉ nhìn Compose YAML rồi kết luận không có volume nào.

### 3.3. Bind mount

~~~yaml
services:
  app:
    image: example/app:approved
    volumes:
      - ./data:/app/data
~~~

`./data` là **đường dẫn thư mục trên Docker daemon host** được Compose giải quyết theo ngữ nghĩa đường dẫn của invocation. Nó **không** phải named volume và thường **không** xuất hiện trong `docker volume ls`. Nếu source sai, ứng dụng có thể đọc nhầm thư mục rỗng.

Với cú pháp ngắn (và cơ chế tương thích tương ứng), Compose có thể tạo thư mục host source chưa tồn tại. Vì thế một lỗi gõ đường dẫn có thể làm xuất hiện **thư mục trống mới** thay vì báo lỗi rõ ràng.

Với long syntax, để chặn auto-create path trong Compose version hỗ trợ:

~~~yaml
services:
  app:
    volumes:
      - type: bind
        source: ./data
        target: /app/data
        bind:
          create_host_path: false
~~~

`create_host_path: false` giúp bắt lỗi **path chưa tồn tại**. Nó **không** phát hiện trường hợp path có tồn tại nhưng lại là thư mục **sai và đang rỗng**; điều đó vẫn cần kiểm chứng source path và nội dung.

### 3.4. External volume

~~~yaml
services:
  db:
    image: example/database:approved
    volumes:
      - db_data:/var/lib/database

volumes:
  db_data:
    external: true
    name: shared-db-data
~~~

Compose sẽ tìm volume tên `shared-db-data` đã được quản lý/khởi tạo bên ngoài project thay vì tự tạo theo tên project. Cách này hữu ích khi cần ánh xạ tường minh một volume có sẵn, nhưng có rủi ro:

- Nhiều project có thể trỏ tới **cùng dữ liệu** mà không biết.
- Không được cho hai database processes **cùng ghi** vào một data directory không hỗ trợ multi-writer.
- External volume không tự được Compose quản lý vòng đời giống named volume nội bộ; trách nhiệm backup/cleanup thuộc người quản lý resource.
- Đổi `name` hoặc `external` không được xem là thao tác migrate dữ liệu.
- Nếu volume chưa tồn tại, `external: true` thường khiến Compose báo lỗi thay vì tự tạo im lặng; đây là một lớp bảo vệ hữu ích khi mục tiêu phải dùng volume cụ thể.

## 4. Project name và tên volume: truy vết bằng mô hình, không đoán

Docker Compose xác định project name từ nguồn có mức ưu tiên khác nhau, gồm cờ `-p`/`--project-name`, `COMPOSE_PROJECT_NAME`, top-level `name` hoặc tên thư mục theo quy tắc CLI. Chỉ cần một lần deploy dùng project name khác, tập container/network/volume có thể chuyển sang một namespace mới.

Ví dụ:

~~~bash
docker compose -p labalpha up -d
docker compose -p labbeta up -d
~~~

Nếu model có:

~~~yaml
volumes:
  app_data:
~~~

tên volume Docker thường là:

~~~text
labalpha_app_data
labbeta_app_data
~~~

Đây là hai volume khác nhau. **Không có thao tác copy dữ liệu tự động** giữa chúng chỉ vì service name hoặc target mount trong container giống nhau.

### Có gì không đổi theo project?

| Resource | Thường scope theo project? | Điều cần kiểm tra |
|---|---|---|
| Compose-created named volume không có `name` cứng | Có | Tên thực tế, labels, mount target. |
| Compose-created network mặc định/user-defined | Có | Project name, external network, aliases. |
| Container service | Có | Compose labels/project, image ID, mounts. |
| Host port trên cùng daemon | **Không** | Cổng có thể xung đột giữa hai project. |
| External volume hoặc volume có `name` cứng | **Không tự động** | Nhiều project có thể cùng mount một resource. |
| Bind mount source directory | **Không tự động** | Path trên daemon host. |
| Docker daemon/context | **Không** | Hai Docker contexts có thể dùng host/data khác nhau. |
| Registry/local image tag | **Không tự động** | Tag và image cache có thể dùng chung daemon. |

**Chú ý:** `volumes: app_data: name: app_fixed` sẽ bỏ prefix project đối với volume đó. Vì thế chuỗi `labalpha_app_data` chỉ là dự đoán khi **không** dùng tên tuyệt đối/external; phải dùng `docker compose config` và `docker volume inspect` để xác nhận.

## 5. Chẩn đoán an toàn trước khi chạy lab hoặc phục hồi

Chỉ chạy những lệnh dưới đây trên Docker daemon mà bạn **được phép quản lý**.

### 5.1. Xác nhận daemon và Compose project

~~~bash
docker context show
docker compose version
docker version

docker compose -p labalpha -f compose.yaml config -q
docker compose -p labalpha -f compose.yaml config --volumes
docker compose -p labalpha -f compose.yaml ps -a
~~~

`config --volumes` liệt kê tên volume **logic** trong mô hình theo phiên bản CLI; cần đối chiếu với field `name`/`external` của effective model và volume metadata để tìm tên vật lý. Các lệnh trên là ví dụ, trước khi tạo lab file `compose.yaml` sẽ chưa có để validate.

### 5.2. Liệt kê volume trên daemon

~~~bash
docker volume ls
docker volume ls --filter label=com.docker.compose.project=labalpha
docker volume inspect labalpha_app_data
~~~

Docker Compose thường gắn labels cho resource do Compose quản lý. Nhưng không nên chỉ dựa vào label để khẳng định volume là của project hiện tại: external volume, volume cũ được tạo cách khác hoặc resource bị đổi quản lý có thể không mang label bạn dự đoán.

**Đừng tạo một volume mới chỉ để làm `docker volume inspect` “pass”.** Nếu tên cũ chưa được xác minh, việc tạo volume trùng/nhầm tên có thể khiến app nhìn thấy dữ liệu rỗng và che mất dấu hiệu của sự cố.

### 5.3. Kiểm tra chính xác mount của container

Nếu container hiện hữu:

~~~bash
cid="$(docker compose -p labalpha -f compose.yaml ps -q web)"

if [ -n "$cid" ]; then
  docker inspect --format \
    '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination "rw=" .RW}}{{end}}' \
    "$cid"
fi
~~~

Các trường quan trọng:

| Trường `.Mounts` | Ý nghĩa |
|---|---|
| `Type` | `volume`, `bind` hoặc kiểu mount khác. |
| `Name` | Tên named/anonymous volume nếu có; bind mount thường không có name tương ứng. |
| `Source` | Mountpoint host hoặc đường dẫn host bind source. |
| `Destination` | Path mà process bên trong container nhìn thấy. |
| `RW` | Container được mount read-write hay read-only; **không** phải ACL đầy đủ của backend storage. |

Có thể cần `docker inspect` từ principal có quyền Docker daemon. Đừng upload toàn bộ JSON inspect vào artifact công khai; nó có thể chứa environment, labels và host paths nhạy cảm. Mẫu ở đây chỉ in mount metadata, và ngay cả metadata này cũng cần phân quyền đọc phù hợp.

### 5.4. So với đường dẫn dữ liệu mà ứng dụng thực sự dùng

Ví dụ database ghi tại `/var/lib/database` nhưng volume được mount vào `/data`. Container vẫn có volume, song database có thể ghi vào **container writable layer**, khiến dữ liệu mất khi container bị recreate.

Vì vậy phải đối chiếu **ba nguồn**: (1) cấu hình path của ứng dụng/image, (2) `services.<service>.volumes.target`, (3) `docker inspect .Mounts.Destination`. Một mount “có tồn tại” chưa chắc đã bảo vệ đúng data directory.

## 6. Lab an toàn: Nginx đọc dữ liệu từ named volume

Lab dùng dữ liệu tĩnh để mọi thao tác backup tar có thể được thực hiện trong trạng thái **không còn writer**, tránh mô phỏng một DB đang ghi mà chụp filesystem không nhất quán.

### 6.1. Cấu trúc project

~~~text
compose-volume-recovery-lab/
├── compose.yaml
├── compose.bind.yaml
├── compose.use-old-volume.yaml
├── .env.alpha
├── .env.beta
├── .gitignore
├── site-empty/
└── backups/
~~~

Chạy ở Bash/Linux/macOS/WSL trên Docker Engine/desktop đã được cấp quyền:

~~~bash
mkdir -p compose-volume-recovery-lab
cd compose-volume-recovery-lab
mkdir -p site-empty backups
~~~

Chỉ tạo lab ở nơi không chứa dữ liệu thật. Không dùng `docker volume prune`, `down -v`, `rm -rf` hay đồng bộ file từ production vào project này.

`.gitignore` cho lab:

~~~gitignore
backups/
site-empty/
.env.local
secrets/
~~~

Các file `.env.alpha` và `.env.beta` chỉ có port demo, không có secrets. Với dự án thực tế, dùng secret manager và chính sách Git ignore phù hợp; **`.gitignore` không ngăn lộ những file đã từng được commit**, và không thay encryption/access control cho backup.

### 6.2. `compose.yaml`

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT}:80"
    volumes:
      - type: volume
        source: app_data
        target: /usr/share/nginx/html
        read_only: true
        volume:
          nocopy: true
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/index.html || exit 1"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  seed:
    image: alpine:3.20
    profiles: ["tools"]
    network_mode: none
    volumes:
      - app_data:/data
    command:
      - sh
      - -ec
      - |
        # Không ghi đè một record đã tồn tại.
        if [ -e /data/record.txt ]; then
          echo "STOP: existing record must not be overwritten" >&2
          exit 8
        fi
        printf '%s\n' \
          'record_id=DEMO-0042' \
          'owner=labalpha' \
          'record_version=1' > /data/record.txt
        printf '%s\n' \
          '<!doctype html>' \
          '<html lang="vi"><body><h1>Recovery lab</h1>' \
          '<p>Record DEMO-0042 from original volume</p>' \
          '</body></html>' > /data/index.html
        cd /data
        sha256sum record.txt > record.sha256
        echo "SEED: wrote demo files into app_data"

  verify:
    image: alpine:3.20
    profiles: ["tools"]
    network_mode: none
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: true
    command:
      - sh
      - -ec
      - |
        cd /data
        test -s record.txt
        test -s index.html
        sha256sum -c record.sha256
        grep -q '^owner=labalpha$' record.txt
        echo "VERIFY: ORIGINAL_MARKER_OK"

volumes:
  app_data:
~~~

### Vì sao thiết kế vậy?

- `web` chỉ **đọc** từ volume tại `/usr/share/nginx/html`, không ghi dữ liệu nghiệp vụ.
- `seed` chỉ được kích hoạt **thủ công** qua profile `tools`, không nằm trong luồng `up web`. Nó từ chối ghi nếu `record.txt` đã tồn tại, giảm rủi ro ghi đè dữ liệu demo.
- `verify` gắn volume read-only và kiểm tra marker, checksum của `record.txt`. Nó không tạo/ghi record mới.
- `volume.nocopy: true` trên web ngăn việc tự chép nội dung có sẵn từ `/usr/share/nginx/html` trong image Nginx vào **named volume mới rỗng**. Nếu không có cơ chế `nocopy`, Docker có thể copy-up file index mặc định của image khi mount volume mới lần đầu, gây hiểu nhầm “web vẫn có trang” dù dữ liệu thật chưa ở đó.
- Không service nào được mount Docker socket hoặc secrets thật. Profile `tools` chỉ là cơ chế lựa chọn service; **không phải quyền bảo mật**.
- `network_mode: none` cho seed/verify minh họa chúng không cần giao tiếp mạng để thao tác file trên volume.
- Không đặt `depends_on` từ web sang seed: bài cố ý phân biệt khởi tạo dữ liệu có kiểm soát với auto-init có thể che dấu một volume bị mất.

### 6.3. Hai env file cho hai project

`.env.alpha`:

~~~dotenv
WEB_PORT=8080
~~~

`.env.beta`:

~~~dotenv
WEB_PORT=8081
~~~

Port host **không** được project name cô lập, nên beta dùng 8081 để có thể quan sát hai stack trên cùng daemon mà không xung đột cổng.

### 6.4. Hàm gọi Compose nhất quán

Trong Bash session từ thư mục lab:

~~~bash
dca() {
  docker compose -p labalpha \
    --env-file .env.alpha \
    -f compose.yaml "$@"
}

dcb() {
  docker compose -p labbeta \
    --env-file .env.beta \
    -f compose.yaml "$@"
}
~~~

Các function chỉ là shortcut để giảm khả năng dùng nhầm `-p`, env file và Compose file. Sau khi mở terminal mới, cần định nghĩa lại các function. Nếu dùng Docker context remote, phải xác minh lại **daemon và đường dẫn host** trước khi thao tác.

## 7. Tạo dữ liệu gốc và xác minh trên project alpha

### 7.1. Preflight

~~~bash
docker context show
docker compose version

dca config -q
dca config --volumes
~~~

Khi model hợp lệ, chạy job seed **một lần** trên volume demo:

~~~bash
dca --profile tools run --rm -T seed
~~~

Vì project name là `labalpha` và volume logic là `app_data` không có name/external cố định, Docker Compose thường tạo:

~~~text
labalpha_app_data
~~~

Đối chiếu bằng lệnh thật:

~~~bash
docker volume ls --filter label=com.docker.compose.project=labalpha
docker volume inspect labalpha_app_data
~~~

Nếu thao tác khác đã tạo `labalpha_app_data` trước đó và có `record.txt`, seed sẽ báo STOP thay vì ghi đè. **Không xóa volume để seed lại nếu chưa biết dữ liệu trong đó là gì.**

### 7.2. Khởi động web và chạy verify

~~~bash
dca up -d web
dca ps -a

curl -i http://127.0.0.1:8080/index.html

dca --profile tools run --rm -T verify
~~~

Kỳ vọng:

- `/index.html` trả HTML có `Record DEMO-0042 from original volume`.
- `verify` in `record.txt: OK` từ `sha256sum -c` và marker `VERIFY: ORIGINAL_MARKER_OK`.
- `web` có healthcheck healthy sau khi HTTP endpoint đúng.
- `seed`/`verify` là one-shot container dùng `--rm`, nên không cần tồn tại trong `ps -a` sau khi chúng chạy xong.

Nếu verify fail, không tiến tới bước đổi project. Hãy xem `dca config`, `docker volume inspect`, mount, logs và quyền file; **đừng tự sửa marker cho khớp kỳ vọng**, vì mục đích là chứng minh dữ liệu cũ tồn tại.

### 7.3. Chụp mount thật của web alpha

~~~bash
web_alpha="$(dca ps -q web)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination "rw=" .RW}}{{end}}' \
  "$web_alpha"
~~~

Kỳ vọng có dòng `volume labalpha_app_data ... /usr/share/nginx/html rw=false` (định dạng/đường dẫn nguồn khác nhau theo Docker Engine). Đây là bằng chứng rằng Nginx **đang mount volume alpha**, không chỉ “nó có một thư mục tên html”.

## 8. Backup volume alpha khi writer đã kết thúc

Lab có writer `seed` chạy one-shot và đã thoát. Nginx chỉ đọc. Vì thế có thể tạo archive filesystem từ named volume trong trạng thái ổn định. **Không áp dụng cách tar nóng này làm mặc định cho PostgreSQL/MariaDB/Redis đang ghi.**

### 8.1. Kiểm tra nguồn và thư mục output

~~~bash
docker volume inspect labalpha_app_data
mkdir -p backups
~~~

**Quan trọng:** Lệnh mount một named volume qua Docker có thể **tạo volume mới nếu tên không tồn tại**. Vì vậy phải xác minh `docker volume inspect labalpha_app_data` thành công **trước** khi mount để backup; nếu inspect báo không tồn tại, **dừng**, không tự backup volume rỗng vừa được tạo.

### 8.2. Tạo tar và checksum từ container tạm

Trên Bash local/WSL dùng Docker daemon có thể truy cập thư mục host hiện tại:

~~~bash
docker run --rm --network none \
  --mount type=volume,source=labalpha_app_data,target=/source,readonly \
  --mount type=bind,source="$(pwd)/backups",target=/backup \
  alpine:3.20 sh -ec '
    cd /source
    tar -cf /backup/app-data-alpha.tar .
    cd /backup
    sha256sum app-data-alpha.tar > app-data-alpha.tar.sha256
  '
~~~

Giải thích:

- Source named volume được mount **read-only** tại `/source`.
- Thư mục backup host được bind mount read-write tại `/backup` để container có thể ghi archive/checksum.
- Helper container không cần network (`--network none`), không được mount Docker socket và tự xóa sau khi hoàn tất.
- `tar -cf` sao chép **các file hiện có** trong volume; nó không “chụp snapshot nhất quán” nếu có database đang ghi.
- `sha256sum` của archive hỗ trợ kiểm tra file lưu/di chuyển có bị thay đổi, **không** xác minh đầy đủ logic hoặc tính nhất quán transactional của app.
- Đường dẫn `$(pwd)/backups` phải tồn tại trên **host phía daemon** theo cơ chế bind mount đang dùng; với remote Docker context hoặc hệ điều hành khác, không mặc định thư mục trên laptop là nguồn bind của remote daemon.

### 8.3. Kiểm tra archive trước khi coi là backup hợp lệ

~~~bash
(
  cd backups
  sha256sum -c app-data-alpha.tar.sha256
  tar -tf app-data-alpha.tar
)
~~~

Output kỳ vọng chứa:

~~~text
./
./record.txt
./record.sha256
./index.html
~~~

Nếu hash hoặc archive listing fail, **không** coi backup đã thành công. Trong môi trường nghi có dữ liệu nhạy cảm, chỉ liệt kê filename cần thiết và phân quyền file backup; không in nội dung dữ liệu tùy tiện.

### 8.4. Những điều tar backup chưa giải quyết

- Không tự đảm bảo consistency nếu database còn ghi.
- Không tự lưu image digest, Compose config, encryption keys và dữ liệu dịch vụ ngoài volume.
- Không bảo đảm file archive còn đọc được sau vài tháng, hoặc restore có thể phục vụ app.
- Nếu file chỉ nằm **cùng disk/host** với volume gốc, hỏng disk/host có thể mất cả backup lẫn dữ liệu.
- Không định nghĩa retention, access control, audit, RPO/RTO hoặc các thử nghiệm disaster recovery.

Sau lab, backup quan trọng cần được đưa tới storage độc lập được bảo vệ, có checksum, kiểm soát quyền, mã hóa và retention theo chính sách tổ chức.

## 9. Sự cố thứ nhất: đổi project name và tưởng dữ liệu đã mất

### 9.1. Chạy cùng mô hình với project beta

Giả sử một người đổi lệnh triển khai từ `-p labalpha` sang `-p labbeta` nhưng giữ nguyên `compose.yaml`.

~~~bash
dcb config -q
dcb up -d web
dcb ps -a

curl -i http://127.0.0.1:8081/index.html
~~~

**Điều có thể quan sát:**

- Container `web` trong project beta vẫn có thể `running` vì Nginx process đã start.
- Healthcheck `/index.html` có thể báo `unhealthy` do volume chưa có file.
- `curl` có thể nhận HTTP 403/404 thay vì trang chứa `DEMO-0042`.
- Project beta đã có named volume **mới** `labbeta_app_data`, không phải volume alpha chứa dữ liệu.
- **Volume alpha không bị xóa bởi thao tác đổi `-p`.** Nginx beta chỉ đang đọc nơi khác.

Trong lab có `volume.nocopy: true`, Docker sẽ không copy file index mặc định của Nginx image vào một volume mới rỗng, giúp hiện tượng lộ rõ hơn. Với image/container khác, auto-init hoặc volume copy-up có thể khiến ứng dụng trả HTTP 200 dù dữ liệu thật vẫn đang ở nơi khác; vì thế status 200 không đủ làm bằng chứng dữ liệu đã được phục hồi.

### 9.2. So sánh volume alpha và beta

~~~bash
docker volume inspect labalpha_app_data
docker volume inspect labbeta_app_data

docker volume ls --filter label=com.docker.compose.project=labalpha
docker volume ls --filter label=com.docker.compose.project=labbeta
~~~

Quan sát tên, labels, creation time và mountpoint của hai volume. Không nhất thiết phải đọc trực tiếp `Mountpoint` trên host: với Docker Desktop/remote daemon, dữ liệu có thể ở trong VM hoặc storage backend khác; quyền Docker daemon và volume driver kiểm soát cách truy cập.

Chụp mount của container web beta:

~~~bash
web_beta="$(dcb ps -q web)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination}}{{end}}' \
  "$web_beta"
~~~

Kỳ vọng nó trỏ `labbeta_app_data`, trong khi web alpha trước đó trỏ `labalpha_app_data`.

### 9.3. Xác nhận dữ liệu gốc vẫn còn — chỉ đọc

~~~bash
docker volume inspect labalpha_app_data

docker run --rm --network none \
  --mount type=volume,source=labalpha_app_data,target=/data,readonly \
  alpine:3.20 sh -ec '
    cd /data
    test -s record.txt
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    echo "ORIGINAL_VOLUME_PRESENT"
  '
~~~

Lệnh đầu tiên **phải thành công** trước lệnh Docker run. Nếu tên volume không tồn tại, dừng lại và tìm backup/snapshot; đừng để thao tác mount nhầm làm tạo một volume rỗng dưới tên đang điều tra.

**Kết luận hợp lý:** Nếu record và checksum trong alpha còn nguyên mà beta không có, đây là lỗi **đổi project name/volume mapping**, không phải mất dữ liệu vật lý. Không restore đè lên alpha hoặc xóa beta một cách thiếu suy nghĩ.

### 9.4. Quyền ưu tiên: quay lại project name ban đầu

Với một sự cố triển khai, giải pháp đơn giản nhất có thể là sử dụng **đúng project name cũ** cho các lệnh điều hành, sau khi đã kiểm tra host/context và các thay đổi runtime:

~~~bash
dca ps -a
dca --profile tools run --rm -T verify
curl -i http://127.0.0.1:8080/index.html
~~~

Nếu alpha service đã bị dừng bởi một thao tác riêng (không xảy ra trong lab mặc định), người quản trị có thể dùng lại `-p labalpha` với **mô hình Compose đã review** để khởi động stack trên volume alpha. Đó là một quyết định thay đổi hoạt động, cần xem xét schema/app version và quyền ghi; không tự chạy startup/migration trên dữ liệu production chỉ vì đã tìm thấy volume cũ.

## 10. Ánh xạ volume cũ qua một project mới bằng `external: true`

Có lúc đội ngũ **muốn giữ project name mới** nhưng cần truy cập một volume từ project trước. Compose cho phép ánh xạ tên tường minh. Trong bài, ta chỉ cho **Nginx đọc**, không cho hai database writers cùng sử dụng một data directory.

### 10.1. `compose.use-old-volume.yaml`

~~~yaml
volumes:
  app_data:
    external: true
    name: labalpha_app_data
~~~

Điểm quan trọng:

- `app_data` vẫn là tên logic mà `web` mount.
- `external: true` thông báo rằng resource đã tồn tại ngoài vòng đời project beta; Compose không tự tạo nó.
- `name: labalpha_app_data` chỉ rõ **tên volume vật lý cũ**. Không phụ thuộc prefix `labbeta_`.
- Trước khi dùng, phải inspect và xác minh đây đúng volume có dữ liệu cần phục hồi.

### 10.2. Kiểm tra merge trước khi thay container

~~~bash
docker volume inspect labalpha_app_data

dcb -f compose.use-old-volume.yaml config -q
dcb -f compose.use-old-volume.yaml config
~~~

Cần xác minh trong output cấu hình hiệu lực có volume `app_data` là external và `name: labalpha_app_data`. Trên hệ thống thật, output config có thể lộ environment đã nội suy; dùng kênh review nội bộ và tránh đẩy nguyên config vào public log.

### 10.3. Chạy Nginx beta đọc volume alpha

~~~bash
dcb -f compose.use-old-volume.yaml up -d --no-deps web

curl -i http://127.0.0.1:8081/index.html

web_beta_reconnected="$(
  dcb -f compose.use-old-volume.yaml ps -q web
)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination "rw=" .RW}}{{end}}' \
  "$web_beta_reconnected"
~~~

Kỳ vọng trang beta có `DEMO-0042` và mount của nó là `labalpha_app_data` với `rw=false`. **Dữ liệu được nhìn thấy trở lại nhờ sửa mapping**, không phải do `restore` hay chạy seed.

### Những cảnh báo bắt buộc

1. **Không dùng cách này cho hai DB processes cùng ghi vào một volume.** Nhiều DB engine không hỗ trợ song song hai instances ghi cùng data directory; có thể gây hỏng dữ liệu ngay cả khi network/project khác nhau.
2. Trong lab, Nginx alpha và beta chỉ có mount **read-only**. Đối với hệ thống thật, cần dừng/hạn chế writer trước khi chuyển sang volume cũ, kiểm tra schema, ownership, backup và dự kiến downtime.
3. Nếu dùng `external: true`, trách nhiệm quản lý/xóa/backup volume không tự thuộc project beta. Không suy ra `down -v` của beta là thao tác quản lý volume alpha.
4. File override này chỉ dành cho **điều tra lab**; nếu đưa vào deploy lâu dài, phải có thiết kế ownership rõ và một lần chuyển giao dữ liệu được duyệt. Không dùng nó như giải pháp “chia sẻ database volume giữa môi trường”.
5. Nếu không chắc dữ liệu alpha nhất quán với bản ứng dụng beta, hãy **sao lưu rồi restore sang volume mới** thay vì bắt app mới ghi trực tiếp lên dữ liệu cũ.

### 10.4. Dọn project beta, giữ nguyên volume alpha

Khi kết thúc diễn tập ánh xạ:

~~~bash
dcb -f compose.use-old-volume.yaml down
~~~

**Không thêm `-v`.** Volume alpha không phải tài nguyên cần xóa, và bài lab muốn giữ backup cùng dữ liệu để tiếp tục thực hành. Khi chuyển qua bài bind mount, vẫn có thể tiếp tục dùng project alpha đã được seed từ trước.

## 11. Sự cố thứ hai: bind mount sai đường dẫn che khuất volume gốc

Một trường hợp thường gặp sau khi sửa Compose YAML:

- Ban đầu, ứng dụng mount named volume chứa dữ liệu tại `/usr/share/nginx/html`.
- Developer thêm bind mount một folder host trống **cùng target**.
- Process trong container nhìn thấy thư mục host trống thay vì nội dung volume.
- Người vận hành tưởng named volume đã mất; thật ra dữ liệu cũ **không bị xóa**, nó chỉ **không được mount tại target đang đọc**.

### 11.1. Tạo thư mục host trống có chủ đích

~~~bash
mkdir -p site-empty
~~~

Trong lab, `site-empty` trống là chủ ý. Trên production, một đường dẫn sai được tạo tự động có thể trông tương tự, nhưng không được giả định rằng mọi thư mục trống đều do Docker tạo.

### 11.2. `compose.bind.yaml` — override mount của web

~~~yaml
services:
  web:
    volumes:
      - type: bind
        source: ./site-empty
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
~~~

Hai file dùng **cùng target** `/usr/share/nginx/html`. Theo quy tắc merge của Compose đối với service volumes, target path là một khóa quan trọng để xác định mount được thay/merge. **Luôn kiểm tra model hiệu lực**; không đoán đơn giản rằng mọi danh sách YAML luôn bị thay hoàn toàn.

Lưu ý `create_host_path: false`:

- Bắt lỗi nếu `./site-empty` chưa tồn tại trên daemon host theo mô hình Compose hỗ trợ.
- Nhưng **không** bắt lỗi nếu `site-empty` có tồn tại mà đang rỗng — đúng tình huống mô phỏng.
- Không tạo snapshot/backup trước khi mount, cũng không kiểm tra ownership hoặc dữ liệu.
- Trên remote Docker context, đường dẫn bind phải tồn tại tại nơi daemon thực sự quản lý filesystem; path resolution từ máy client không tự bảo đảm nó có thật ở host remote.

### 11.3. Xem cấu hình trước khi chạy

~~~bash
dca -f compose.bind.yaml config -q
dca -f compose.bind.yaml config
~~~

Trong output cần xác nhận `web.volumes` cuối cùng dùng **type bind**, source là thư mục `site-empty` và target là `/usr/share/nginx/html`. Nếu model chứa nhiều mount conflict cùng target hoặc kết quả không như dự kiến, **dừng tại `config`**, không chạy `up`.

### 11.4. Áp dụng bind mount sai trong project alpha

~~~bash
dca -f compose.bind.yaml up -d --no-deps web

curl -i http://127.0.0.1:8080/index.html

web_alpha_bind="$(
  dca -f compose.bind.yaml ps -q web
)"

docker inspect --format \
  '{{range .Mounts}}{{println .Type .Name .Source "->" .Destination}}{{end}}' \
  "$web_alpha_bind"
~~~

Kỳ vọng:

- HTTP có thể là `404` hoặc `403` vì Nginx không còn thấy `index.html` trong target.
- `Mounts` của web là `Type=bind` và `Source` trỏ tới thư mục `site-empty`, không còn tới named volume alpha tại target ấy.
- `docker volume inspect labalpha_app_data` vẫn có volume alpha.
- `web` có thể `running` nhưng `unhealthy` do healthcheck `/index.html` fail.

**Không chạy `seed`** để tạo file mới trong thư mục sai hoặc vào một volume khác. Hành động đó làm sự cố khó đọc hơn mà không phục hồi nguồn dữ liệu gốc.

### 11.5. Xác minh dữ liệu gốc từ volume mà web không còn mount

~~~bash
docker volume inspect labalpha_app_data

docker run --rm --network none \
  --mount type=volume,source=labalpha_app_data,target=/data,readonly \
  alpine:3.20 sh -ec '
    cd /data
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    echo "DATA_STILL_IN_NAMED_VOLUME"
  '
~~~

Nếu lệnh này đạt, dữ liệu **không biến mất**. Người vận hành đã thay đường dẫn được mount vào process.

### 11.6. Phục hồi đúng mount mà không xóa dữ liệu

Bỏ override bind khỏi invocation, quay lại base:

~~~bash
dca config -q
dca up -d --no-deps web

curl -i http://127.0.0.1:8080/index.html

dca --profile tools run --rm -T verify
~~~

Compose có thể recreate `web` để thay mount config. Bởi `app_data` vẫn là volume cũ của project alpha, Nginx lại nhìn thấy `index.html` đúng và verify tiếp tục pass.

**Ghi nhận bài học:** Một thao tác recreate container để sửa mount **không đồng nghĩa xóa volume**. Ngược lại, một bind mount sai không tự động xóa nội dung volume cũ; nó khiến container đọc/ghi ở **nơi khác**. Nhưng nếu app đã ghi dữ liệu mới ở path sai, phải đánh giá sự khác biệt dữ liệu hai phía trước khi chuyển, tránh mất các thay đổi mới.

## 12. Những biến thể mount sai ngoài lab

### 12.1. Sai target path của database

Giả sử engine DB thật cần `/var/lib/postgresql/data` hoặc một path đặc thù của image, nhưng volume lại mount tại `/data`. Database có thể ghi vào container writable layer. Khi recreate, dữ liệu đó có thể mất dù named volume `db_data` vẫn tồn tại và hoàn toàn rỗng.

**Cách điều tra:** đọc tài liệu image, kiểm tra effective `volumes.target`, `docker inspect .Mounts` và đường dẫn thực tế engine đang sử dụng. Không chỉ dựa vào tên volume là “db_data”.

### 12.2. Sai relative path vì dùng nhiều file `-f`

~~~bash
docker compose \
  -f deploy/compose.yaml \
  -f deploy/overrides/dev.yaml \
  config
~~~

Các relative paths của nhiều Compose files được giải quyết theo quy tắc base/project directory, không nhất thiết theo thư mục riêng từng override. Nếu override ghi `./data` mà người đọc tưởng relative với `deploy/overrides/`, source thật có thể trỏ sang nơi khác.

**Cách phòng ngừa:** Kiểm tra `docker compose config` và `docker inspect .Mounts.Source`. Khi thiết kế repo, giữ path tường minh, chỉ rõ project directory và tránh dựa vào working directory ngẫu nhiên.

### 12.3. Remote Docker daemon và Docker Desktop

Khi Docker CLI kết nối tới remote Engine, bind mount source thuộc filesystem **host của daemon**, không phải tự động là laptop. Với Docker Desktop, đường dẫn host có thể được chia sẻ qua VM layer, dẫn tới host path hiện ra khác giữa Docker inspect và Windows/macOS filesystem.

Khi debug, hỏi “container chạy trên host nào?” trước khi hỏi “tại sao `./data` trên laptop có file mà container không thấy?”.

### 12.4. SELinux, UID/GID và file permissions

Có những trường hợp path/mount đúng nhưng process không đọc/ghi được:

- Host file owner hoặc POSIX permissions không cho UID/GID trong container truy cập.
- SELinux labels/contexts không phù hợp (trên host có SELinux).
- Filesystem mount read-only trong khi application cần write.
- Network filesystem/volume plugin có ACL hoặc locking semantics khác.
- Docker Desktop file-sharing permission chưa phù hợp.

Không vội dùng `chmod -R 777`, `--privileged` hoặc tắt SELinux để “thử”. Hãy xác định UID/GID của process, mount mode, file permissions, security labels, policy và cách thay đổi ít quyền nhất.

### 12.5. Symlink và path được tạo tự động

Một bind source có thể là symlink, path được deploy tool tạo, hoặc một thư mục rỗng được auto-create do typo trong cú pháp ngắn. Trước khi sửa, xác minh **đường dẫn canonical/thực tế và quyền sở hữu** trên daemon host. Đừng xóa một thư mục “trông sai” nếu chưa xác định có dữ liệu do ứng dụng ghi vào đó.

### 12.6. Anonymous volume che bind source hoặc image data

Một số image khai báo `VOLUME` tại data directory, và các Compose mounts có thể có target giao nhau. Thứ tự/độ ưu tiên thực tế cần xem từ `docker inspect .Mounts`. Khi data không xuất hiện, kiểm tra cả anonymous volume còn tồn tại thay vì chỉ `docker volume ls --filter name=<project>`.

## 13. Sự cố thứ ba: volume thật sự bị xóa

Khác hai tình huống trước, khi volume đã thực sự bị Docker xóa, Docker Engine **không có một lệnh phổ quát `docker volume undelete`**. Hành động khôi phục phụ thuộc backup, snapshot của storage backend, replica, database log/PITR, hoặc khả năng forensics của host/provider.

### 13.1. Những đường có thể dẫn tới mất dữ liệu

- Chạy `docker compose down -v` trên project có named volume cần giữ.
- Chạy `docker volume rm <volume>` nhầm đối tượng sau khi không còn container sử dụng.
- Chạy quy trình `docker volume prune` với phạm vi/option quá rộng, xóa các volume được coi là không sử dụng; ngữ nghĩa mặc định/`-a` có thể khác theo Docker version.
- Cleanup script CI dùng chung daemon, trùng project name/volume name với workload khác.
- Xóa/reset filesystem hoặc storage pool phía host/provider ngoài Docker.
- Đổi project, tạo volume rỗng rồi chạy seed/migration, sau đó xóa nhầm **volume gốc** vì tưởng nó “không còn dùng”.
- Thay mount type/target và để dữ liệu nằm trong container writable layer; khi container bị xóa, dữ liệu trong layer cũng không còn theo cách truy cập bình thường.

### 13.2. Phản ứng ngay: không cố tạo lại volume tên cũ rồi gọi là phục hồi

Một volume mới được tạo với **cùng tên** vẫn là resource mới, rỗng, trừ khi storage backend có cơ chế khôi phục riêng đã được thực hiện. Ví dụ:

~~~bash
docker volume create labalpha_app_data
~~~

Đây là **cú pháp tạo volume mới**, không phải lệnh phục hồi record cũ. **Không chạy lệnh này trong điều tra một volume còn chưa được xác minh là mất**: nó có thể che dấu tình trạng cũ và khiến script backup/restore nhầm resource.

Nếu `docker volume inspect labalpha_app_data` báo not found, cần:

1. Xác minh Docker context/daemon và project name đúng.
2. Tìm bằng `docker volume ls`, labels, tên custom/external và host/provider tương ứng.
3. Lưu event/audit/log triển khai, script cleanup, timestamp khi data biến mất.
4. Ngừng tạo/ghi volume mới lên cùng storage nếu có khả năng cần disk-level forensics.
5. Kiểm kê **bản backup/snapshot/replica/PITR độc lập** và kiểm tra khả năng đọc.
6. Chọn một **đích restore mới, tách biệt** để xác minh trước khi đưa traffic trở lại.

### 13.3. Các nguồn khôi phục có thể có

| Nguồn | Khả năng giúp khôi phục | Cần kiểm tra |
|---|---|---|
| Backup file/tar trước sự cố | Restore nội dung được backup nếu archive hợp lệ. | Thời điểm, checksum, tính nhất quán và app compatibility. |
| Snapshot filesystem/block storage | Khôi phục filesystem tại thời điểm snapshot. | Snapshot có application consistency không; restore thử ở volume/disk khác. |
| Volume driver/provider backup | Có thể có chức năng snapshot/restore riêng. | Plugin, quyền provider, tài liệu và retention. |
| DB dump | Khôi phục schema/data ở thời điểm dump. | Dump completeness, engine version, encoding, users/privileges. |
| PITR qua WAL/binlog/AOF theo engine | Khôi phục gần thời điểm sự cố nếu đã lưu log và base backup thích hợp. | Gaps, timeline, recovery point, thời gian và tính toàn vẹn. |
| Replica còn dữ liệu | Có thể là nguồn khôi phục sau khi kiểm tra replication và consistency. | Có nhận cùng lệnh xóa hay data corruption không; tránh failover mù. |
| Forensics host/storage | Có thể cứu phần dữ liệu tùy filesystem/SSD/driver. | Cần chuyên gia; **không được hứa có thể khôi phục**. |

**Không có backup, snapshot, replica hoặc log phù hợp thì có thể không khôi phục được dữ liệu.** Hành động an toàn là báo chính xác mức bất định và đánh giá mất mát theo RPO/RTO, không tạo “data giả” rồi coi đó là recovery.

### 13.4. Vì sao không nên chạy recovery tool ngay trên host đang có sự cố?

Một số thao tác như tạo volume, build image, prune, pull lớn hoặc chép file có thể ghi lên storage đang cần phục hồi và ghi đè block còn sót, làm giảm khả năng phân tích forensic. Khi nghi xóa dữ liệu production thật và chưa có backup đầy đủ, hãy cô lập ghi theo hướng dẫn incident response và làm việc với người có trách nhiệm storage/forensics. Không tự cài/chạy các công cụ recovery phá vỡ evidence chain.

## 14. Restore backup vào một **volume mới** thay vì đè dữ liệu gốc

Mục tiêu bài lab là chứng minh bản archive đã tạo có thể được restore **vào đích khác**. Ta không xóa `labalpha_app_data`, không dừng web alpha và không ghi vào volume gốc.

### 14.1. Kiểm tra backup trước

~~~bash
(
  cd backups
  sha256sum -c app-data-alpha.tar.sha256
  tar -tf app-data-alpha.tar
)
~~~

Chỉ dùng archive do bạn tạo trong lab hoặc nguồn tin cậy. Với archive từ bên ngoài, phải kiểm tra path traversal, symlink/hardlink và metadata nguy hiểm trước khi extract; không extract một tar không tin cậy vào host/volume nhạy cảm.

### 14.2. Tạo volume đích mới có tên được xác định rõ

Trong lab, ta chọn `restore_lab_data`. **Preflight:** xác nhận volume tên này chưa tồn tại:

~~~bash
docker volume inspect restore_lab_data
~~~

Nếu lệnh báo `No such volume` và bạn đã xác nhận daemon đúng, mới tạo:

~~~bash
docker volume create restore_lab_data
docker volume inspect restore_lab_data
~~~

**Nếu `restore_lab_data` đã tồn tại:** dừng và chọn một tên mới sau khi kiểm tra nó thuộc ai. `docker volume create` có thể idempotent khi trùng tên; không được dùng điều đó để giả định dữ liệu hiện có có thể bị ghi đè.

### 14.3. Restore archive vào volume trống

~~~bash
docker run --rm --network none \
  --mount type=volume,source=restore_lab_data,target=/restore \
  --mount type=bind,source="$(pwd)/backups",target=/backup,readonly \
  alpine:3.20 sh -ec '
    # Từ chối restore nếu target không còn trống.
    test -z "$(ls -A /restore)" || {
      echo "STOP: target volume is not empty" >&2
      exit 9
    }
    tar -xf /backup/app-data-alpha.tar -C /restore
    cd /restore
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    echo "RESTORE_VERIFY_OK"
  '
~~~

Lệnh này không mount `labalpha_app_data`; nó chỉ đọc archive từ host và ghi vào **restore_lab_data**.

**Vì sao kiểm tra target rỗng?** Restore đè file lên một database/application directory đã có dữ liệu có thể tạo ra hỗn hợp hai phiên bản. Với database, điều đó còn nguy hiểm hơn vì file metadata/log có thể không tương thích. Bài chủ động từ chối trạng thái nonempty thay vì trộn dữ liệu.

### 14.4. Xác minh lần hai qua mount read-only

~~~bash
docker volume inspect restore_lab_data

docker run --rm --network none \
  --mount type=volume,source=restore_lab_data,target=/data,readonly \
  alpine:3.20 sh -ec '
    cd /data
    sha256sum -c record.sha256
    grep -q "^owner=labalpha$" record.txt
    grep -q "DEMO-0042" index.html
    echo "SECOND_VERIFY_OK"
  '
~~~

Kết quả `RESTORE_VERIFY_OK` và `SECOND_VERIFY_OK` chứng minh **file giả lập và checksum** đúng trong volume mới. Đó là một restore drill ở mức file, **không phải** kiểm chứng backup nhất quán của một database có transaction.

### 14.5. Chạy Nginx đọc volume phục hồi (tùy chọn)

Nếu muốn chứng minh ứng dụng mới có thể đọc volume restore, tạo một override **riêng cho việc kiểm thử**, `compose.restore.yaml`:

~~~yaml
volumes:
  app_data:
    external: true
    name: restore_lab_data
~~~

Sử dụng project `labrestore` với env file/port riêng, ví dụ:

~~~dotenv
WEB_PORT=8082
~~~

Giả sử file này được lưu tên `.env.restore`, chạy:

~~~bash
docker compose -p labrestore \
  --env-file .env.restore \
  -f compose.yaml \
  -f compose.restore.yaml \
  config -q

docker compose -p labrestore \
  --env-file .env.restore \
  -f compose.yaml \
  -f compose.restore.yaml \
  up -d web

curl -i http://127.0.0.1:8082/index.html
~~~

**Cảnh báo:** `compose.restore.yaml` ánh xạ toàn bộ service dùng logical `app_data` tới volume restore. Trong kịch bản này **chỉ chạy web read-only**, không chạy `seed` hoặc bất kỳ writer nào trên restore target. Khi kết thúc diễn tập:

~~~bash
docker compose -p labrestore \
  --env-file .env.restore \
  -f compose.yaml \
  -f compose.restore.yaml \
  down
~~~

Không dùng `down -v`; volume restore là bản chứng minh dữ liệu và cần được quản lý theo chính sách riêng.

## 15. Những nguyên tắc khi phục hồi một volume **thật sự đã mất**

Lab trên giúp chứng minh quy trình kỹ thuật, nhưng sự cố thật còn cần:

1. **Đích restore tách biệt:** Dùng volume hoặc host/storage mới để tránh ghi đè dữ liệu cần điều tra, và tránh đụng project đang chạy.
2. **Nguồn backup rõ ràng:** Timestamp, backup ID, checksum, encryption key availability, engine version, retention.
3. **Mô hình ứng dụng đúng:** Image digest, DB engine/data format, environment, secrets, network, mount target và project name đã được xác minh.
4. **Tính nhất quán:** Nếu là database, dùng backup/dump/snapshot phù hợp, kiểm tra checkpoint/WAL/binlog và recovery logs theo engine.
5. **Application verification:** Read-only business query, checksum/sample data, schema version và test kết nối độc lập với HTTP health.
6. **Chuyển traffic có kiểm soát:** Dừng writer cũ, xác nhận chỉ một active writer hoặc topology replication hợp lệ, cập nhật mount/connection, kiểm tra health và smoke.
7. **Kế hoạch fallback:** Nếu restore không đạt, giữ bản nguồn/bằng chứng và không đè tiếp; cân nhắc restore backup sớm hơn hoặc forward fix.
8. **Audit:** Ghi ai thao tác, command, timestamp, lựa chọn RPO/RTO và dữ liệu có thể mất.
9. **Bảo mật:** Không dùng quyền Docker daemon rộng/`privileged` chỉ để cứu file; không upload backup chứa dữ liệu thật lên ticket public.
10. **Hậu kiểm:** Phân tích vì sao volume bị xóa và thêm guardrails: backup định kỳ, CI cleanup scope, policy hạn chế `down -v`/prune, xác minh project name/context.

Một file tar có hash đúng là **điều kiện cần**, không đủ để chứng minh application recovery đã thành công.

## 16. Vì sao không thể áp dụng tar nóng của lab cho mọi database?

Lab dùng Nginx đọc file tĩnh và một `seed` đã kết thúc. Đây là điều kiện khác hẳn một database đang xử lý transaction, cập nhật index, WAL/binlog, AOF hoặc nhiều file liên quan cùng lúc.

### 16.1. Ảnh chụp filesystem có thể không đồng nhất về thời điểm

Ví dụ một database cần ba file cập nhật đồng bộ:

~~~text
data/
├── table.dat        # dữ liệu
├── index.dat        # chỉ mục
└── log.dat          # journal/WAL
~~~

Một lệnh `tar` bắt đầu đọc `table.dat` trước khi transaction T commit nhưng lại đọc `index.dat` sau khi T commit. Archive có thể chứa trạng thái trộn của hai thời điểm. Dù tất cả file đều đọc được và `sha256sum` của archive pass, database có thể không khởi động hoặc dữ liệu logic không khớp.

Vì vậy phải phân biệt:

| Phương pháp | Tính chất | Khi nào phù hợp? |
|---|---|---|
| `tar` trên dữ liệu **bất biến/quiesced** | Snapshot ở mức file theo thời gian copy, không nhất thiết atomic. | Dữ liệu tĩnh, service/writer đã dừng và đã xác nhận không còn ghi. |
| Cold backup khi DB dừng đúng quy trình | Copy files lúc database đã flush/đóng theo cách engine hỗ trợ. | Khi có maintenance window và tài liệu engine cho phép. |
| Logical dump | Xuất schema/data qua giao thức database; có thể nhất quán theo cơ chế transaction của engine. | Restore/migrate có kiểm soát, backup theo DB hoặc subset; thời gian/khả năng PITR phụ thuộc engine. |
| Physical backup engine-aware | Sao chép file kèm log/checkpoint tương ứng do công cụ engine quản lý. | Database lớn cần backup/restore tốc độ cao, version compatibility được kiểm tra. |
| Filesystem/storage snapshot | Chụp volume/disk theo cơ chế backend. | Cần ứng dụng phối hợp freeze/checkpoint hoặc quy trình crash-consistency được engine hỗ trợ. |
| Base backup + WAL/binlog/PITR | Khôi phục tới một mốc thời gian/giao dịch cụ thể khi log liên tục đầy đủ. | Hệ thống yêu cầu RPO nhỏ, cần quy trình operator/engine rõ ràng. |

**Bản backup có thể giải nén được chưa chắc cơ sở dữ liệu phục hồi được.** Phải kiểm chứng bằng cách khởi động một instance restore độc lập và chạy kiểm tra dữ liệu/nghiệp vụ.

### 16.2. PostgreSQL: pattern `pg_dump` có kiểm soát

Một ví dụ **chỉ để hiểu pattern**, không phải lệnh chạy trong lab Nginx vì lab **không có service PostgreSQL**:

~~~bash
# Giả định Compose project có service "db" chạy PostgreSQL,
# principal có quyền SELECT/dump và app/environment cung cấp PGUSER,
# PGDATABASE cùng cơ chế xác thực hợp lệ.
docker compose exec -T db \
  sh -ec 'exec pg_dump -U "$PGUSER" -Fc "$PGDATABASE"' \
  > backups/postgres.dump
~~~

Ghi chú:

- `-T` tắt pseudo-TTY để stream dump binary/custom không bị thay đổi bởi TTY.
- `-Fc` là PostgreSQL custom format, phù hợp với `pg_restore`; kiểm tra bằng `pg_restore -l` và **diễn tập restore thật** vào DB mới.
- User, database và cơ chế authentication phải được cấp chính xác; snippet chỉ hoạt động khi service thật có các biến/công cụ phù hợp.
- `pg_dump` xử lý một database theo tính chất consistency của PostgreSQL snapshot, nhưng không tự backup mọi global object/role, replication configuration hoặc hệ thống bên ngoài.
- Không để password ngay trong command args hoặc upload stdout của lệnh có lỗi authentication chứa credential; dùng cơ chế secret/identity được duyệt.
- Với PITR cần base backup + WAL archiving và quy trình recovery riêng; `pg_dump` không tự cung cấp PITR.

**Không** chạy `pg_dump` vào một file mà không kiểm tra exit code, file size, định dạng và khả năng restore. Dung lượng file lớn không đủ làm bằng chứng backup hợp lệ.

### 16.3. MariaDB/MySQL: logical dump và transactional consistency

Với MariaDB/MySQL, người vận hành thường dùng `mariadb-dump`/`mysqldump` theo phiên bản DB. `--single-transaction` hỗ trợ snapshot nhất quán cho **transactional tables như InnoDB** khi điều kiện engine cho phép; nó không tự bảo đảm tất cả table engine, DDL đồng thời hoặc external dependencies nhất quán.

Cần kiểm tra:

- Service/engine version và lệnh dump tương thích.
- Privileges cần thiết, views/triggers/routines/events có được xuất đầy đủ không.
- Engine của từng bảng có transactional semantics không.
- Binary logs/PITR/replication position cần được ghi như thế nào.
- Cấu hình charset/collation, users/grants và thứ tự restore.
- Có migration app nào chạy song song trong lúc dump không.

Không thay một database backup procedure đã được kiểm chứng bằng `docker run alpine tar ... /var/lib/mysql` trên volume đang live chỉ vì command đó ngắn hơn.

### 16.4. Redis: RDB/AOF và named volume

Lab của bài không dùng Redis, nhưng trong ứng dụng Compose thực tế Redis có thể dùng:

- RDB snapshots theo cấu hình Redis.
- AOF với chính sách fsync/rewrite.
- Replication và backup/provider mechanisms.

Tùy durability mode, restore có thể mất một khoảng thay đổi gần nhất ngay cả khi image và named volume được khôi phục. Khi cần backup, sử dụng quy trình Redis phù hợp để có tập file nhất quán và kiểm tra khả năng start lại. Chép ngẫu nhiên các file AOF trong khi Redis đang rewrite/ghi có thể tạo bản sao không ổn định.

### 16.5. SQLite và ứng dụng lưu file

SQLite có journal/WAL và API backup chuyên dụng. Copy file `database.sqlite` đang mở mà bỏ qua WAL/SHM hoặc không dùng backup API/transaction phù hợp có thể làm mất thay đổi gần nhất hoặc tạo bản không nhất quán.

Với ứng dụng lưu file upload, cần xem một “bản ghi” có nhiều file/DB metadata hay không. Backup thư mục upload mà không backup database mapping tương ứng cùng recovery point có thể gây dangling references.

### 16.6. Quy trình restore DB luôn cần môi trường thử độc lập

Một restore drill hữu ích thường làm:

1. Chọn backup đúng timestamp/release, kiểm tra hash và encryption keys.
2. Dựng database instance **mới và cô lập**, với volume mới/host riêng.
3. Khôi phục bằng công cụ của engine.
4. Chờ recovery replay/checkpoint/migration theo hướng dẫn engine.
5. Chạy integrity checks và application-level read-only queries.
6. Xác minh số bảng, số bản ghi, key relationships, schema version và các sample records được phép.
7. Đo thời gian restore, record điểm dữ liệu cuối cùng, so RPO/RTO.
8. Chỉ khi đạt acceptance criteria mới lập kế hoạch chuyển ứng dụng/traffic.

Không test restore bằng cách **ghi trực tiếp lên volume production** đang cần bảo vệ.

## 17. RPO, RTO và “backup có thể restore” là ba câu hỏi khác nhau

### 17.1. RPO — chấp nhận mất dữ liệu tối đa tới đâu?

**Recovery Point Objective (RPO)** là khoảng cách tối đa về mặt thời điểm dữ liệu mà hệ thống có thể mất khi khôi phục sau sự cố.

Ví dụ chính sách quy định RPO 15 phút. Nếu backup gần nhất hợp lệ đã cách sự cố vài giờ và không có WAL/binlog/PITR, hệ thống có thể **không** đáp ứng RPO dù restore kỹ thuật thành công.

Không tính RPO bằng thời gian file archive được upload. Cần biết **dữ liệu trong backup được chụp nhất quán tại recovery point nào** và thay đổi nào sau đó còn có thể replay.

### 17.2. RTO — dịch vụ phải phục hồi trong bao lâu?

**Recovery Time Objective (RTO)** là thời gian tối đa được mục tiêu đặt ra để khôi phục dịch vụ sau sự cố. Nó gồm:

- Thời gian phát hiện và huy động người xử lý.
- Thời gian xác nhận backup, tạo storage/instance mới.
- Thời gian giải nén/restore/replay log/migration.
- Thời gian kiểm tra health/đối chiếu nghiệp vụ.
- Thời gian chuyển traffic, xác minh và truyền thông.

Một archive nhỏ có thể restore nhanh; database lớn với WAL và nhiều dependent services có thể lâu hơn nhiều. **Không coi `docker compose up -d` trả 0 là thời điểm hoàn thành RTO** khi ứng dụng chưa được chấp nhận về nghiệp vụ.

### 17.3. RPO/RTO quyết định chính sách backup

| Mức yêu cầu | Kiến trúc thường phải xem xét |
|---|---|
| Chấp nhận mất toàn bộ dữ liệu demo | Không cần backup dài hạn; phải ghi rõ disposable. |
| Chấp nhận mất dữ liệu theo ngày | Backup định kỳ và restore drill phù hợp. |
| Cần RPO ngắn | Backup thường xuyên, logs liên tục/replication/PITR theo engine. |
| Cần RTO ngắn | Restore automation đã thử, standby/replica, đủ tài nguyên và runbook. |
| Host/disk failure cũng phải sống sót | Backup ngoài host/storage zone, kiểm soát bản sao/retention. |
| Phải kiểm chứng tuân thủ | Lịch kiểm tra restore, audit, encryption, access review và báo cáo fail. |

Không có một cấu hình `volumes:` trong Compose tự đáp ứng tất cả yêu cầu này. Named volume giải quyết **vòng đời storage attach**, không phải chiến lược khôi phục đầy đủ.

## 18. Chính sách backup và restore drill

### 18.1. Backup theo vòng đời dữ liệu

Với ứng dụng nhiều container có DB, object upload và configuration, kiểm kê rõ:

| Thành phần | Có cần backup? | Cách thường phù hợp |
|---|---|---|
| Database transactional | Có nếu dữ liệu nghiệp vụ cần giữ | Engine-aware backup/dump + log/PITR nếu cần. |
| File upload/attachments | Có | Storage snapshot/copy với consistency và metadata được giữ. |
| Named volume cache có thể tái tạo | Tùy yêu cầu | Có thể không backup nếu mất cache chấp nhận được. |
| Logs/audit | Tùy retention/compliance | Centralized logging, archive được kiểm soát. |
| Compose YAML, Dockerfile, schema migrations | Có qua VCS/release artifact | Git revision + approval/signature. |
| Runtime secrets/encryption keys | Có chiến lược quản lý riêng | Secret manager/escrow/rotation; không đưa plaintext vào tar tùy tiện. |
| Registry images | Cần bảo đảm có artifact rollback/pull | Registry retention, immutable digest, provenance. |
| Docker daemon configuration | Tùy hạ tầng | Infrastructure-as-code, host configuration backup. |

Một backup container volume chỉ là **một mảnh** của recovery plan. Nếu thiếu khóa mã hóa hoặc runtime secrets phù hợp, database được restore đầy đủ vẫn có thể không phục vụ được ứng dụng.

### 18.2. Cần ít nhất một bản sao độc lập với host

Đặt `backups/app-data-alpha.tar` trên cùng disk là tốt cho lab nhưng chưa bảo vệ khỏi mất host. Trong sản xuất, nên có bản sao được quản lý ở storage độc lập (theo 3-2-1 hoặc chính sách tương đương), có encryption, access control, retention và kiểm tra restore.

Không upload database dump chứa dữ liệu cá nhân lên public CI artifact, chat channel hoặc issue tracker. Phạm vi truy cập phải được cấp theo vai trò và được audit.

### 18.3. Checksum khác application integrity

- `sha256sum -c`: cho biết file archive/record khớp hash đã lưu, **không** bảo đảm file có nguồn gốc tin cậy hoặc DB transactional-consistent.
- Archive listing: chứng minh archive có entries, **không** chứng minh ứng dụng đọc đúng schema.
- Restore thành công: chứng minh công cụ đã giải nén/khôi phục đến một mức nào đó, **không** chứng minh user-facing behavior đã pass.
- Application query: chứng minh một phần business invariants, **không** chứng minh mọi record trong DB đều đúng.

Một recovery plan nên có **nhiều tầng kiểm tra**, với kết quả và thời điểm được ghi lại.

### 18.4. Test restore định kỳ

Để không rơi vào tình trạng “backup có mỗi đêm nhưng chưa ai từng thử restore”, cần thực hiện drill:

1. Chọn một bản backup theo lịch, không chỉ bản mới nhất.
2. Phục hồi trên host/volume **tách biệt**, không dùng production active data directory.
3. Kiểm tra engine startup, schema, sample records, constraints và service readiness.
4. Đo thời gian đến khi người dùng có thể sử dụng chức năng mục tiêu.
5. Ghi RPO/RTO đạt hay không và lỗi gặp phải.
6. Dọn môi trường thử đúng ownership và retention; không xóa backup nguồn.
7. Ghi action items, chỉnh pipeline và lặp lại.

## 19. Tình huống “đổi project name” trong pipeline và cách phòng ngừa

### 19.1. Những thay đổi ngoài ý muốn thường gặp

Giả sử tuần trước deploy từ thư mục `myapp` nên project mặc định là `myapp`. Tuần này CI đổi tên working directory thành `myapp-release`, hoặc người vận hành thêm `-p myapp-prod-new`. Nếu không pin project name, volume mặc định có thể đổi.

Các biến thể khác:

- Top-level `name:` mới được thêm vào file Compose.
- Biến `COMPOSE_PROJECT_NAME` được export trong shell/CI.
- Invocation dùng `-f` khác hoặc `--project-directory` khác.
- Một CI job sử dụng project name theo build ID nhưng lại kỳ vọng state data giữ qua các job.
- Docker context trỏ sang daemon mới không có volume của host cũ.

Đừng nhìn một resource `myapp-release_db_data` rỗng rồi kết luận `myapp_db_data` đã mất. Tìm cả project và daemon cũ.

### 19.2. Cố định project name trong runbook

~~~bash
docker compose \
  -p myapp-prod \
  --env-file .env.production \
  -f compose.yaml \
  config -q
~~~

Đây là ví dụ cú pháp; cần file env và project thật đã được duyệt. Dùng **cùng `-p`, `-f`, env source, Docker context** trong preflight, up, ps, logs, backup và rollback.

Không nên tự động chèn commit SHA hoặc timestamp vào project name của một database stateful đang cần giữ named volume cố định. Project-per-job phù hợp với **CI disposable**, nhưng có thể tạo volume mới mỗi run nếu áp dụng nhầm vào production.

### 19.3. Dùng volume name cố định có phải giải pháp luôn đúng?

Một cấu hình như:

~~~yaml
volumes:
  db_data:
    name: myapp-prod-db-data
~~~

giảm phụ thuộc vào project prefix của volume. Nhưng nó cũng khiến **nhiều Compose projects** có thể cùng trỏ tới một storage nếu chạy trên cùng daemon.

Với production, cần xác định ai sở hữu volume, có được chia sẻ không, container nào có quyền RW, backup/cleanup nào có quyền tác động và khi nào cần `external: true`. Đừng chỉ đổi tên để “trông nhất quán” mà bỏ qua quản trị dữ liệu.

### 19.4. Di chuyển sang một project mới: migrate, không chỉ đổi `-p`

Nếu chủ đích đổi project name, hãy có kế hoạch:

1. Chụp danh sách volumes/data và schema version của project cũ.
2. Backup/dump/snapshot nhất quán tại recovery point.
3. Chuẩn bị project mới với network/secrets/image/permissions đúng.
4. Restore hoặc gắn lại volume theo chính sách một-writer, không tự chia sẻ data directory của DB.
5. Chuyển traffic khi smoke và data verification đạt.
6. Giữ rollback window, không xóa volume cũ quá sớm.
7. Cập nhật tên trong deployment automation, backup jobs, monitoring và runbook.
8. Chỉ thu hồi resource cũ khi có approval và backup đã xác minh.

Với một static site read-only như lab, reattach qua external volume là bài thử hợp lý. Với database thật, **copy/snapshot/restore có kiểm chứng** thường cho ranh giới vận hành rõ hơn so với để hai app cùng mount trực tiếp volume cũ.

## 20. Tự động kiểm tra trước khi ghi dữ liệu

Có thể bổ sung một **preflight read-only** để phát hiện mount nhầm trước khi app bắt đầu ghi. Pattern dưới đây áp dụng cho **lab alpha**, vì đã có marker và volume thật.

### 20.1. Kiểm tra volume nguồn đã tồn tại

~~~bash
docker context show
docker volume inspect labalpha_app_data
~~~

Nếu inspect fail, **không chạy seed hoặc create lại volume**. Tìm nguyên nhân sai context/project hoặc mất resource.

### 20.2. Kiểm tra container đang mount đúng loại và đích

Giả sử web alpha đang running:

~~~bash
web_id="$(dca ps -q web)"

if [ -z "$web_id" ]; then
  echo "STOP: web alpha is not running" >&2
else
  docker inspect --format \
    '{{range .Mounts}}{{if eq .Destination "/usr/share/nginx/html"}}{{printf "%s:%s:%t" .Type .Name .RW}}{{end}}{{end}}' \
    "$web_id"
fi
~~~

Kỳ vọng:

~~~text
volume:labalpha_app_data:false
~~~

Nếu kết quả là `bind::false` hoặc một tên volume khác, đừng sửa dữ liệu trong container trước khi xác minh nguồn đúng.

### 20.3. Kiểm tra marker và checksum read-only

~~~bash
dca --profile tools run --rm -T verify
~~~

**Điều kiện:** đã xác minh volume alpha thực sự tồn tại. Một lệnh `run verify` khi volume bị mất có thể khiến Docker tạo volume rỗng mới theo mô hình; vì vậy thứ tự `inspect → verify` là quan trọng.

### 20.4. Kiểm tra backup không chỉ vì file tồn tại

~~~bash
(
  cd backups
  test -s app-data-alpha.tar
  test -s app-data-alpha.tar.sha256
  sha256sum -c app-data-alpha.tar.sha256
)
~~~

Sau đó cần có **restore drill** định kỳ để xác nhận file có thể được phục hồi vào volume mới và app có thể đọc dữ liệu.

## 21. Runbook xử lý sự cố production: từ triệu chứng đến quyết định khôi phục

### Pha A — Đánh dấu thời điểm và bảo toàn chứng cứ

Ghi nhận:

- Phát hiện đầu tiên lúc nào? Dữ liệu mất từ thời điểm nào theo ứng dụng?
- Project/daemon/host/context đang sử dụng, ai vừa deploy hoặc cleanup?
- Image release/config revision/schema migration vừa thay đổi?
- Có jobs seed, init, prune, `down -v`, external volume changes hay automation nào chạy?
- Lượng data mất dự kiến, ảnh hưởng người dùng và mức nghiêm trọng.
- RPO/RTO đã được duyệt cho service này là bao nhiêu?

Nếu có thể làm an toàn, đưa writer vào maintenance/quiesce theo runbook. Không tự xóa container/volume để “dọn cho sạch”.

### Pha B — Chụp model và mount metadata

Chạy các lệnh read-only trong đúng context:

~~~bash
docker context show
docker compose -p <project> -f compose.yaml ps -a
docker compose -p <project> -f compose.yaml config --volumes
docker volume ls
docker volume inspect <volume-expected>
~~~

Đoạn có `<project>`/`<volume-expected>` là **template**, cần thay bằng giá trị đã xác minh; không copy dấu ngoặc góc vào shell và không tạo volume bằng tên đoán. Trong hiện trường thật, nếu có `--env-file`/nhiều `-f`, dùng **đúng invocation** của deployment, không chỉ một `-f compose.yaml` giản lược.

Sau đó xem `.Mounts` của container mục tiêu, logs và các data-path config. Không đăng toàn bộ `docker inspect` hoặc file secrets lên kênh public.

### Pha C — Phân loại chính xác

| Kết quả kiểm tra | Nhánh xử lý |
|---|---|
| Volume cũ còn, container mới dùng project khác | Khôi phục đúng `-p` hoặc migrate/cập nhật external mapping có kiểm soát. |
| Volume cũ còn, container gắn bind source sai | Sửa mount source/target và recreate service cần thiết; kiểm tra dữ liệu ở cả hai nơi. |
| Volume/mount đúng nhưng DB query rỗng | Điều tra schema, DB name, init/migration, privileges và data corruption. |
| Volume cũ không có trên daemon đang xem | Tìm daemon/context trước; nếu đúng là bị xóa, dùng backup/snapshot/PITR. |
| Backup không đạt checksum/restore | Không áp dụng lên production; tìm bản backup/snapshot khác. |
| Bản restore pass filesystem nhưng app lỗi | Xem engine compatibility, permissions, schema, secrets và app-level verification. |

### Pha D — Khôi phục thử tách biệt

Chọn recovery point, restore trên volume/host riêng, chạy integrity check và application read-only smoke. Với DB, tuân thủ quy trình engine-aware. Đừng rút ngắn bằng cách chép raw file vào live database directory nếu không có hướng dẫn cụ thể từ engine.

### Pha E — Quyết định chuyển traffic

Một người có trách nhiệm xác nhận:

- Recovery point và lượng dữ liệu có thể mất được chấp nhận.
- New instance có trạng thái dữ liệu và schema phù hợp.
- Không có hai writer cùng mở một DB data directory sai topology.
- Secret/identity/access control đúng môi trường.
- Backup gốc và incident evidence còn nguyên.
- Rollback/fallback và người theo dõi sau restore đã rõ.

### Pha F — Hậu kiểm

Root cause không nên dừng ở câu “ai đó chạy down”. Cần chỉ rõ **vì sao quyền, guardrails hoặc script cho phép thao tác ảnh hưởng dữ liệu quan trọng**, rồi sửa:

- Phân quyền Docker daemon/CI runner.
- Tách named volume stateful khỏi cleanup disposable.
- Pin project name và Docker context.
- Kiểm tra mount source/target trước start.
- Backup ngoài host và restore drill.
- Cảnh báo khi volume identity/DB marker thay đổi đột ngột.
- Review script xóa resource và xác nhận phạm vi ownership.

## 22. Những sai lầm làm sự cố nặng hơn

### Sai lầm A — Dùng `down -v` để “reset và thử lại”

Nếu ứng dụng đang đọc nhầm một volume rỗng, người vận hành chạy `down -v` có thể xóa volume của chính project đang điều tra, làm mất cả dữ liệu vừa ghi hoặc gây nhầm lẫn thêm. Với một project khác, lệnh có thể phá volume thật nếu scope bị chọn sai.

**Thay thế:** Xác minh context/project/mounts; chỉ dọn resource **disposable** với danh sách đã duyệt.

### Sai lầm B — Tạo volume đúng tên rồi coi đó là restore

`docker volume create old_name` chỉ tạo một resource mới nếu tên chưa tồn tại. Không khôi phục bytes đã bị xóa, không phục hồi transaction log và không đổi RPO.

**Thay thế:** Restore một backup/snapshot đã kiểm tra, ưu tiên vào đích mới.

### Sai lầm C — Chạy auto-seed/migration ngay khi thấy dữ liệu rỗng

Nếu container đang đọc nhầm volume/project, seed mới có thể tạo một database “hợp lệ nhưng không có dữ liệu thật”, che triệu chứng. Những thay đổi mới có thể phải merge về dữ liệu gốc bằng quy trình riêng.

**Thay thế:** Chặn writer/seed, tìm volume gốc, so data source trước khi tạo record.

### Sai lầm D — Gắn hai database writers vào một external volume

Hai server DB cùng ghi vào một data directory thông thường có nguy cơ corruption nghiêm trọng. Khác project name không làm việc này an toàn.

**Thay thế:** Migrate/backup/restore và cutover một writer, hoặc dùng replication/cluster được engine hỗ trợ.

### Sai lầm E — Tin HTTP 200/healthcheck là dữ liệu đã đủ

Một ứng dụng có thể trả health 200 khi chỉ kiểm tra process. Thậm chí app có thể tự tạo schema/data trống và healthcheck tiếp tục pass.

**Thay thế:** Dùng read-only business invariants, marker, schema version và số liệu kiểm tra hợp lệ.

### Sai lầm F — Tar raw DB đang ghi và không test restore

Một archive có checksum đúng vẫn có thể chứa file DB không nhất quán vì copy qua nhiều thời điểm.

**Thay thế:** Backup engine-aware hoặc quiesce/cold backup được hướng dẫn; diễn tập restore.

### Sai lầm G — Chỉ lưu backup cùng một disk

Khi disk/host mất, cả primary và backup có thể mất đồng thời.

**Thay thế:** Storage độc lập, encryption, retention, access control và kiểm tra restore.

### Sai lầm H — Coi file bind path là volume

`./data:/data` không xuất hiện như named volume trong `docker volume ls`; `docker volume inspect data` không phải cách kiểm tra nó.

**Thay thế:** Xem `docker inspect .Mounts.Source`, path và quyền trên daemon host.

### Sai lầm I — Dùng project name của CI cho database production

Một CI run dùng project name theo build ID là phù hợp với data disposable. Nếu áp dụng lên production stateful, mỗi lần deploy có thể tạo named volume mới và tưởng dữ liệu biến mất.

**Thay thế:** Project name cố định/có quản lý và migration path được duyệt.

### Sai lầm J — Xóa bản backup nguồn sau khi restore thử pass

Một lần kiểm tra restore không đủ bảo đảm không có lỗi logic ở các transaction khác hoặc không có rollback sau cutover.

**Thay thế:** Giữ nhiều restore points theo retention và tuân thủ change/incident policy trước khi xóa.

## 23. Bảng troubleshooting nhanh

| Triệu chứng | Khả năng | Kiểm tra trước khi viết/xóa |
|---|---|---|
| `docker compose up` tạo DB “trống” ngay sau đổi `-p` | Named volume mới theo project mới. | `-p`, `COMPOSE_PROJECT_NAME`, `docker volume ls`, labels. |
| Volume `old_project_db_data` còn nhưng app không thấy record | App mount volume khác hoặc query schema khác. | `docker inspect .Mounts`, DB config, read-only query. |
| `docker volume inspect app_data` báo not found | Tên logic không phải tên vật lý. | Effective model và volume tên `<project>_app_data`. |
| `docker volume inspect old_volume` báo not found | Sai context hoặc volume đã xóa thật. | `docker context show`, driver/provider inventory, backup. |
| Web HTTP 403 sau khi đổi project | Volume beta rỗng, `nocopy` ngăn copy default index. | Volume beta/alpha, mount target và file marker. |
| Web HTTP 200 nhưng dữ liệu nghiệp vụ vẫn thiếu | Image default content hoặc auto-init tạo trang/schema mới. | App-level marker, actual volume identity. |
| Bind mount source là thư mục mới trống | Typo/relative path và auto-create. | Effective config, `.Mounts.Source`, host path. |
| `create_host_path: false` vẫn không phát hiện sai source | Source đã tồn tại nhưng sai. | Xác minh canonical path và file expected. |
| File tồn tại trên laptop nhưng không ở container | Remote daemon/Docker Desktop path khác. | Docker context, daemon host mounts/file-sharing. |
| Mounted volume đúng nhưng DB không có dữ liệu | DB dùng target path khác hoặc schema khác. | Database config/path, inspect mounts, image docs. |
| Permission denied khi đọc volume | UID/GID, ACL, SELinux hoặc read-only mount. | Process identity, file labels/permission, logs. |
| `down` rồi volume vẫn tồn tại | Named volume được giữ theo mặc định. | `docker volume ls` và `inspect`. |
| `down -v` rồi mất named volume | Lệnh xóa volumes theo project scope. | Backup/snapshot/PITR; không tạo giả dữ liệu. |
| `docker volume prune` đã chạy | Có thể xóa unused volumes theo options/version. | Audit/log/volume inventory, backup; tránh chạy tiếp. |
| Archive hash pass nhưng DB không start | Raw hot backup không nhất quán hoặc version mismatch. | Engine-aware restore logs, backup metadata, compatibility. |
| Restore báo target không rỗng | Volume đích đã tồn tại hoặc tự chép file. | Chọn đích mới; **không** extract đè. |
| Restore thành công nhưng web không thấy file | Nginx mount volume khác hoặc target sai. | Effective Compose model và container mounts. |
| Không thể mở tar từ remote Docker daemon | Backup bind path không tồn tại trên daemon host. | Storage location, remote upload/download workflow có kiểm soát. |
| CI tự seed lại sau mỗi deploy | Seed chạy trong startup path và volume mới. | Compose profiles, one-shot init, project identity. |
| Hai DB dùng chung external volume và file corruption | Multi-writer không được hỗ trợ. | Dừng ghi có kiểm soát, engine recovery/backup; không chạy lại đồng thời. |
| Không tìm thấy backup cũ | Retention/path/identity không được quản lý. | Backup catalog, off-host store, audit. |
| RPO không đạt dù restore pass | Backup quá cũ hoặc thiếu WAL/binlog. | Recovery point metadata và PITR availability. |
| RTO không đạt dù `up -d` trả 0 | Khôi phục dữ liệu/validation/traffic lâu hơn kế hoạch. | Thời điểm app được chấp nhận và người dùng truy cập lại. |

## 24. Bài tập thực hành

### Bài A — Phân biệt mất thật và nhìn nhầm volume

Với lab alpha đã seed, chạy beta rồi so sánh kết quả `curl`/`volume inspect`. Chứng minh dữ liệu gốc vẫn nằm trong `labalpha_app_data`.

**Tiêu chí đạt:** Nêu được hai tên volume khác nhau và giải thích vì sao việc đổi `-p` không tự xóa record cũ.

### Bài B — Khôi phục bằng đúng project name

Giả sử một script triển khai đổi project name từ `labalpha` sang `labbeta`. Hãy đề xuất cách xác định context và chạy lại những thao tác **read-only** trên project cũ trước khi chạm database.

**Tiêu chí đạt:** Không dùng `docker volume create` để tự tạo volume theo tên suy đoán.

### Bài C — External mapping đọc-only

Dùng `compose.use-old-volume.yaml` để web beta đọc `labalpha_app_data`, xác minh mount `rw=false`.

**Tiêu chí đạt:** Hiểu đây là cách phục hồi mapping cho dữ liệu tĩnh, **không** phải mô hình hai DB writers chia sẻ volume.

### Bài D — Một bind mount che dữ liệu

Dùng `compose.bind.yaml`, xem `docker inspect .Mounts` rồi phục hồi bằng base. Đối chiếu marker trước/sau.

**Tiêu chí đạt:** Giải thích dữ liệu alpha còn nguyên dù web tạm trả 403/404.

### Bài E — Lỗi path đã tồn tại

Thêm `create_host_path: false` nhưng source là một thư mục host trống có thật. Vì sao Compose vẫn có thể chạy nhưng ứng dụng không thấy file?

**Tiêu chí đạt:** Phân biệt bảo vệ chống auto-create với kiểm tra đúng nội dung/path.

### Bài F — Đường dẫn tương đối khi dùng hai file `-f`

Một override ở thư mục khác khai báo `./uploads:/data`. Hãy xem `docker compose config` và container mounts để biết chính xác source thuộc thư mục nào.

**Tiêu chí đạt:** Không suy source path chỉ từ vị trí file override mà chưa đọc effective model.

### Bài G — Tạo và xác minh backup

Backup `labalpha_app_data` bằng mount read-only, tar, SHA-256; xem archive listing.

**Tiêu chí đạt:** Có archive, hash pass và biết vì sao chỉ dùng cách này khi writer đã dừng.

### Bài H — Restore sang volume mới

Dùng `restore_lab_data` với guard target rỗng, verify SHA-256 và marker read-only. Không xóa volume alpha.

**Tiêu chí đạt:** Kết quả `RESTORE_VERIFY_OK`/`SECOND_VERIFY_OK`, nguồn dữ liệu gốc còn.

### Bài I — Bản sao từ archive không tin cậy

Một file tar tải từ Internet có đường dẫn `../` hoặc symlink trỏ ra ngoài. Nêu vì sao không được extract trực tiếp vào host hoặc volume production.

**Tiêu chí đạt:** Có bước kiểm tra archive/provenance, sandbox và quyền tối thiểu.

### Bài J — Thật sự xóa volume nhưng chưa có backup

Giả sử một production named volume bị xóa và không tìm thấy bản backup. Hãy xây dựng thông báo sự cố xác thực: không khẳng định “khôi phục được”, nêu dữ liệu cần tìm trong snapshot/replica/PITR và việc phải ngừng ghi.

**Tiêu chí đạt:** Không tạo “volume cùng tên” rồi tuyên bố dữ liệu đã phục hồi.

### Bài K — Database nóng và raw tar

Một MariaDB service đang ghi liên tục; người vận hành dùng Alpine tar live volume và hash pass. Giải thích vì sao backup vẫn có thể không nhất quán; thiết kế giải pháp dump/snapshot/restore drill engine-aware.

### Bài L — RPO và RTO

Một hệ thống có mục tiêu RPO ngắn nhưng backup gần nhất hợp lệ rất cũ, còn không có PITR. Dù khôi phục thành công, hệ thống có đáp ứng RPO không? Trình bày điều cần đo để xác minh RTO.

### Bài M — Quyền truy cập và secret trong backup

Một database dump chứa thông tin khách hàng và encryption key/credential có thể xuất hiện ở file cấu hình. Thiết kế bảo vệ backup: encryption, secret management, access/audit, retention và kịch bản lộ artifact.

### Bài N — Backup ngoài host

Đặt archive lab trên cùng disk với volume. Một hỏng disk có thể ảnh hưởng những gì? Thiết kế lịch chuyển/kiểm chứng bản sao ngoài host và restore drill.

### Bài O — Preflight chống wrong volume

Viết script read-only kiểm tra đúng Docker context, `-p`, tên volume, mount target và marker trước khi một database writer được phép start.

**Tiêu chí đạt:** Script từ chối trường hợp volume không tồn tại hoặc mount sai; không tự tạo volume mới để vượt bước kiểm tra.

### Bài P — CI cleanup scope

Một CI job dùng `-p` trùng tên project staging và gọi `down -v` khi test kết thúc. Hãy phân tích rủi ro, đề xuất ephemeral runner/project unique, volume ownership và policy ngăn cleanup vượt phạm vi.

### Bài Q — Ứng dụng ghi dữ liệu vào container layer

Một image DB thực tế ghi tại `/var/lib/database` nhưng Compose mount volume vào `/data`. Giải thích vì sao dữ liệu có thể biến mất sau recreate và những thứ cần xem trước khi sửa.

### Bài R — Dữ liệu cũ và mới tồn tại ở hai nơi

Sau một ngày chạy trên volume mới do đổi project, đội vận hành tìm lại volume cũ. Hai phía có giao dịch khác nhau. Hãy đề xuất kế hoạch reconciliation ở tầng nghiệp vụ/DB thay vì copy đè file volume.

**Tiêu chí đạt:** Không cho hai DB cùng ghi một data directory; đánh giá conflict, transaction log và dữ liệu hợp lệ của cả hai nguồn.

## 25. Câu hỏi ôn tập

1. Vì sao “database trống” không đủ chứng minh named volume đã bị xóa?
2. Sự khác nhau giữa named volume, anonymous volume và bind mount là gì?
3. Vì sao `-p labalpha` và `-p labbeta` thường tạo hai named volumes khác nhau?
4. Những trường nào xác định project name của Compose?
5. `volumes.app_data.name` thay đổi quan hệ với project prefix như thế nào?
6. `external: true` có tác dụng gì khi khôi phục mapping tới volume cũ?
7. Vì sao không được cho hai database servers cùng ghi một external volume thông thường?
8. `docker compose down` khác `down -v` ở vòng đời dữ liệu nào?
9. Có nên dùng `docker volume create old_name` để “undelete” volume đã mất không?
10. Vì sao phải `docker volume inspect` trước khi mount một volume có tên cần điều tra?
11. Những field nào của `docker inspect .Mounts` giúp xác định mount sai?
12. Vì sao `Mounts.Type=bind` không nên được tìm bằng `docker volume inspect`?
13. `create_host_path: false` ngăn được loại lỗi nào và không ngăn được loại lỗi nào?
14. Khi dùng nhiều `-f`, relative bind source có thể khác suy đoán ra sao?
15. Vì sao Docker context remote ảnh hưởng tới path bind mount?
16. `volume.nocopy: true` giúp gì trong lab Nginx?
17. Vì sao Nginx có thể `running` nhưng trả 403 khi volume rỗng?
18. Khi nào file index mặc định trong image có thể bị copy vào named volume mới?
19. Vì sao static file backup của lab khác database hot backup?
20. Archive SHA-256 pass có đủ chứng minh DB transactional-consistent không?
21. Tại sao restore vào volume rỗng mới an toàn hơn extract đè data directory hiện có?
22. Những rủi ro nào có thể có khi extract một tar không tin cậy?
23. Nếu volume thật sự bị xóa, những nguồn phục hồi nào có thể còn?
24. Khi nào nên dừng ghi thay vì lập tức `up -d`?
25. Làm sao phân biệt lỗi volume với lỗi database name/schema?
26. Vì sao một healthcheck xanh chưa đủ làm acceptance criteria sau recovery?
27. RPO mô tả điều gì về điểm dữ liệu phục hồi?
28. RTO đo điều gì ngoài thời gian container start?
29. PITR cần những nguồn backup/log nào theo engine?
30. Vì sao backup lưu cùng host có thể mất cùng dữ liệu gốc?
31. Khi đổi project có chủ đích, cần migrate dữ liệu ra sao?
32. Vì sao không nên tự động seed database khi phát hiện volume mới rỗng?
33. Docker socket và registry token có nên xuất hiện trong backup artifact public không?
34. Nếu container writer đã ghi data vào volume mới, có nên chỉ quay về volume cũ mà bỏ dữ liệu mới không?
35. Những bằng chứng và guardrail nào giúp tránh lặp lại xóa nhầm volume?

## 26. Checklist ứng phó sự cố volume, project name và mount

| Câu hỏi | Bằng chứng/điều kiện để tiếp tục |
|---|---|
| Đang xem đúng Docker daemon/context? | `docker context show`, host/identity được phép. |
| Project name có đổi không? | `-p`/`COMPOSE_PROJECT_NAME`/`name` và revision triển khai. |
| Docker/Compose version đã ghi lại? | CLI/server version khi phân tích semantics. |
| Effective Compose config đúng? | Các file `-f`, env source, `volumes` có tên/target chính xác. |
| Container hiện hữu có mount gì? | `docker inspect .Mounts` theo type/name/source/destination/RW. |
| Named volume cũ có tồn tại không? | `docker volume ls`/`inspect` đúng tên, labels/driver. |
| Bind source có đúng path trên daemon host? | Resolved path, existence, owner, quyền, SELinux/ACL. |
| Ứng dụng có dùng đúng data directory/DB/schema? | Engine docs, app config và read-only query. |
| Đã dừng các writer/seed job gây biến đổi thêm? | Maintenance/quiesce approval và logs. |
| Có khả năng dữ liệu mới nằm ở path sai? | Inventory/read-only copy trước khi thay mapping. |
| Có nguy cơ hai writers dùng chung volume? | Ownership, topology/replication plan. |
| Backup có timestamp, checksum, encryption key? | Backup catalog và test đọc. |
| Backup có application consistency không? | Engine-aware backup/snapshot/dump procedure. |
| Đích restore mới và còn trống? | Volume inspect, ownership và isolation. |
| Đã kiểm tra archive an toàn trước extract? | Provenance, file list, traversal/symlinks. |
| Restore thử thành công chưa? | Integrity/app-level verification, schema, sample records. |
| RPO/RTO có đạt? | Recovery point/time và thời điểm service được chấp nhận. |
| Có quyết định chuyển traffic/rollback? | Owner approval, maintenance và fallback plan. |
| Không dùng `down -v`/prune để khắc phục? | Cleanup/runbook scope tường minh. |
| Backup nguồn và logs điều tra còn giữ? | Retention/access/audit sau cutover. |
| Đã xử lý nguyên nhân gốc? | Project pin, mount guard, backup/off-host, CI policy. |

## 27. Tóm tắt ba nhánh điều tra cần nhớ

| Nhánh | Hỏi đầu tiên | Hướng xử lý điển hình |
|---|---|---|
| **Đổi project name** | `docker volume inspect <old-project>_<volume>` có thấy data không? | Khôi phục đúng `-p` hoặc migrate/ánh xạ external read-only có kiểm soát. |
| **Mount sai đường dẫn** | `docker inspect .Mounts.Source/.Destination` có trỏ đúng không? | Sửa source/target, recreate service cần thiết, giữ nguyên data cũ và đánh giá data phát sinh ở nơi sai. |
| **Volume bị xóa thật** | Có backup/snapshot/replica/PITR nào chứng minh recovery point không? | Dừng ghi, giữ bằng chứng, restore sang volume mới, xác minh ứng dụng rồi mới cutover. |

**Ghi nhớ:** **Không phải mọi hiện tượng “mất dữ liệu” trong Docker Compose đều là mất bytes.** Đổi project name có thể tạo một named volume mới trong khi volume cũ còn nguyên; bind mount sai có thể che hoàn toàn dữ liệu ở target đang đọc; volume bị xóa thật thì **không có lệnh undelete phổ quát**, phải dựa vào backup/snapshot/PITR đã được kiểm chứng. Trước bất kỳ thao tác khôi phục nào, xác minh đúng Docker context, project name, effective Compose model, container mounts và danh tính volume. Đừng chạy seed, `down -v` hoặc prune theo phản xạ. Backup chỉ đáng tin khi có thể **restore vào đích tách biệt, kiểm tra toàn vẹn và chứng minh ứng dụng thực sự đọc được dữ liệu**.





