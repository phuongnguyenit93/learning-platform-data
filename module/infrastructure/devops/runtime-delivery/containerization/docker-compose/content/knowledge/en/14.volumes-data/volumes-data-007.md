# Đọc thông tin volume và xác minh dữ liệu sau khi container được tái tạo trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Volume và dữ liệu  
> **Bài học:** Đọc thông tin volume và xác minh dữ liệu sau khi container được tái tạo

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **container mới không đồng nghĩa dữ liệu mới** nếu ứng dụng lưu vào volume bền vững.
2. Phân biệt **named volume**, **anonymous volume**, **bind mount** và lớp ghi của filesystem container.
3. Đọc kết quả `docker volume ls`, `docker volume inspect` và `docker container inspect` để biết volume có tên gì, dùng driver nào, được gắn ở đâu và thuộc Compose project nào.
4. Thiết kế phép thử có bằng chứng để kiểm tra dữ liệu **trước và sau khi container được tái tạo** bằng `docker compose up --force-recreate`.
5. Dự đoán ảnh hưởng của `docker compose stop`, `restart`, `up`, `down`, `down -v` và `--renew-anon-volumes` lên dữ liệu.
6. Phân biệt lỗi mất dữ liệu thật với lỗi **gắn nhầm volume**, **thay project name**, **đổi đường dẫn mount**, **khác Docker Engine/context** hoặc **đọc sai database**.
7. Biết rằng dữ liệu vẫn còn sau recreate **chưa phải là backup**, và cần kế hoạch backup, restore, migration, secrets, healthcheck riêng cho ứng dụng.

## 1. Tình huống thực tế: Cập nhật container xong thấy “database trống”

Một stack Compose có thể gồm API, PostgreSQL, worker và một dịch vụ kiểm thử. Khi nâng cấp image hoặc thay cấu hình, người vận hành chạy:

~~~bash
docker compose up -d --force-recreate
~~~

Lệnh này có thể thay container cũ bằng container mới. Câu hỏi quan trọng là: **dữ liệu trong PostgreSQL có được giữ lại không?**

Câu trả lời phụ thuộc vào **dữ liệu được ghi ở đâu**, không chỉ phụ thuộc vào ID của container.

Nếu dữ liệu nằm trong thư mục của filesystem container và không có mount bền vững, xóa/tạo lại container có thể làm mất thay đổi ở lớp ghi cũ. Nếu database ghi vào **named volume** gắn đúng thư mục dữ liệu, volume tồn tại độc lập với vòng đời container và có thể được gắn lại vào container mới.

### Ba đối tượng cần tách bạch

| Đối tượng | Vai trò | Ví dụ |
| --- | --- | --- |
| **Image** | Định nghĩa phần mềm và các layer chỉ đọc khi tạo container | `postgres:17-alpine` |
| **Container** | Tiến trình, filesystem khả biến của container và cấu hình chạy tại một thời điểm | Container `db` trước/sau recreate |
| **Volume** | Nơi lưu dữ liệu do Docker quản lý, có vòng đời tách khỏi container | `volume_recreate_lab_pg_data` |

Một phép kiểm tra đúng phải xác minh **cả hai**:

1. **Container đã thay đổi thật** — ID mới khác ID cũ.
2. **Dữ liệu vẫn được đọc từ đúng mount** — file hoặc bản ghi có cùng giá trị sau khi container mới chạy.

Chỉ thấy `docker compose ps` báo `running` không chứng minh dữ liệu được giữ. Chỉ thấy volume có tên trong `docker volume ls` cũng chưa chứng minh ứng dụng đang dùng volume đó.

## 2. Dữ liệu có thể nằm ở những đâu?

### 2.1. Lớp ghi của container

Nếu một service chạy:

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

và bạn tạo file trong container:

~~~bash
docker compose exec files sh -c 'echo sample > /tmp/sample.txt'
~~~

file được ghi vào filesystem khả biến của container nếu `/tmp` không được mount riêng. Nó thường tồn tại khi bạn **stop/start cùng container**, nhưng không phải một cơ chế lưu trữ bền vững khi container bị **xóa và tạo lại**.

Thực hành này không nên dùng để lưu database, user upload, queue state hay dữ liệu nghiệp vụ.

### 2.2. Named volume

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - notes_data:/data

volumes:
  notes_data: {}
~~~

Compose tạo hoặc sử dụng một Docker-managed volume có khóa `notes_data` và mount nó tại `/data` trong container. Dữ liệu ghi trong `/data` nằm trên volume, không chỉ ở lớp ghi của container.

Ở cấu hình thông thường, Compose đặt **tên volume thực** dựa trên project name và khóa volume, ví dụ `volume_recreate_lab_notes_data`. Tên thực tế còn phụ thuộc `name`, `-p` hoặc biến cấu hình project; không nên đoán nếu chưa inspect.

### 2.3. Anonymous volume

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - /data
~~~

Không có tên nguồn ở trước `:/data` nên Docker tạo volume vô danh. Nó cũng nằm ngoài lớp ghi container, nhưng **khó tham chiếu và quản lý ổn định hơn**.

Compose có thể giữ/reuse anonymous volume khi tái tạo container trong một số luồng `up`, nhưng sau `down` các volume này không được tự gắn lại một cách ổn định bằng tên như named volume. `docker compose up --renew-anon-volumes` (hoặc `-V`) yêu cầu tạo anonymous volume mới thay vì dùng lại dữ liệu từ container trước.

**Đối với dữ liệu bền vững cần truy vết và tái gắn qua nhiều vòng đời, ưu tiên named volume hoặc một external volume được quản trị rõ ràng.**

### 2.4. Bind mount

~~~yaml
services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./local-data:/data
~~~

Đường dẫn `./local-data` là thư mục phía **host Docker Engine** theo cách Compose/runtime giải quyết bind mount; nội dung được chia sẻ vào `/data` trong container.

Bind mount hữu ích cho source code hoặc file trao đổi với host, nhưng phụ thuộc vào đường dẫn, quyền file và môi trường chạy. Trên Docker Desktop, host path được chuyển qua lớp VM tích hợp; với Docker context từ xa, cần đặc biệt phân biệt đường dẫn CLI và filesystem mà daemon có thể truy cập.

### 2.5. Bảng so sánh cho mục đích “recreate vẫn giữ dữ liệu”

| Nơi ghi | Stop/start cùng container | Recreate container | Sau `down` rồi `up` | Nên dùng cho dữ liệu cần giữ? |
| --- | --- | --- | --- | --- |
| Filesystem container không mount | Thường còn | **Không bảo đảm; thường mất** lớp ghi cũ | **Không** | Không |
| Named volume | Còn | **Còn** nếu gắn lại đúng volume | **Còn** theo mặc định | Có |
| Anonymous volume | Còn | Có thể được reuse tùy thao tác | Không tự tái gắn ổn định | Không ưu tiên |
| Bind mount | Còn trên nguồn host | Còn nếu cùng host path | Còn nếu cùng host path | Có, nếu kiểm soát nguồn/backup/quyền |
| External named volume | Còn | Còn nếu vẫn tham chiếu đúng | Còn; không thuộc lifecycle Compose project | Có, nếu quy trình sở hữu rõ ràng |

Đây là **mô hình kỳ vọng** khi volume không bị xóa, sửa ngoài ý muốn hoặc hư hỏng. Nó không bảo đảm về backup, tính nhất quán ứng dụng hay khả năng truy cập cross-host.

## 3. Hiểu đường đi của dữ liệu khi container được tái tạo

~~~mermaid
flowchart TB
    I["Image postgres:17-alpine"] --> C1["Container db cũ"]
    I --> C2["Container db mới"]
    V[("Named volume pg_data<br/>Giữ dữ liệu độc lập")]
    C1 -->|"mount /var/lib/postgresql/data"| V
    C2 -->|"mount lại cùng đích"| V
    R["docker compose up --force-recreate"] -->|"xóa / thay container"| C1
    R -->|"tạo container mới"| C2
~~~

Ý nghĩa:

- Image có thể giữ nguyên hoặc đổi tag/digest.
- Container cũ và mới có **ID khác nhau**.
- `pg_data` được dùng lại nếu project name, cấu hình volumes và tên nguồn vẫn tương ứng.
- PostgreSQL đọc cùng thư mục dữ liệu trên volume khi container mới khởi động.

Không thể suy từ sơ đồ rằng **mọi** lần thay image PostgreSQL đều an toàn. Nâng cấp **major version** của PostgreSQL có yêu cầu migration tương ứng, và image có thể thay đổi đường dẫn dữ liệu mặc định ở những phiên bản khác. Ví dụ bài lab **cố định `postgres:17-alpine` và đích `/var/lib/postgresql/data`** để kiểm tra riêng hành vi lưu trữ khi recreate, không kiểm thử nâng cấp database.

## 4. Đọc danh sách volume bằng Docker CLI

### 4.1. `docker volume ls`

~~~bash
docker volume ls
~~~

Kết quả điển hình:

~~~text
DRIVER    VOLUME NAME
local     volume_recreate_lab_notes_data
local     volume_recreate_lab_pg_data
~~~

Tên trong ví dụ chỉ đúng khi project name là `volume_recreate_lab` và các khóa volume tương ứng là `notes_data`, `pg_data`. Thực tế cần xem output lệnh thay vì giả định.

Dùng bộ lọc theo tên:

~~~bash
docker volume ls --filter "name=volume_recreate_lab"
~~~

Bộ lọc theo tên hữu ích khi nghiên cứu nhanh nhưng có thể trả về nhiều volume có tên gần giống. Đừng coi sự trùng prefix là bằng chứng về quyền sở hữu.

### 4.2. Lọc theo nhãn Compose

Volume được Compose quản lý thường có các nhãn như:

- `com.docker.compose.project`: tên project mà Compose đã dùng khi tạo tài nguyên.
- `com.docker.compose.volume`: khóa volume ở cấp `volumes` trong cấu hình Compose.

Ví dụ:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=volume_recreate_lab"
docker volume ls --filter "label=com.docker.compose.volume=pg_data"
~~~

Các nhãn này giúp truy vết volume của một project. Tuy nhiên, **external volume tạo trước bởi công cụ khác có thể không mang nhãn Compose**, và không phải tài nguyên nào có tên tương tự cũng thuộc project đang chạy.

### 4.3. `docker volume inspect`

~~~bash
docker volume inspect volume_recreate_lab_pg_data
~~~

Output JSON có thể chứa những trường như:

~~~json
[
  {
    "CreatedAt": "2026-11-30T00:00:00Z",
    "Driver": "local",
    "Labels": {
      "com.docker.compose.project": "volume_recreate_lab",
      "com.docker.compose.volume": "pg_data"
    },
    "Mountpoint": "/var/lib/docker/volumes/volume_recreate_lab_pg_data/_data",
    "Name": "volume_recreate_lab_pg_data",
    "Options": null,
    "Scope": "local"
  }
]
~~~

**Đây là output minh họa**; thời gian tạo, đường dẫn mount, options, labels và thông tin driver thay đổi theo Docker Engine và volume thực tế.

| Trường | Cách đọc | Điều **không** thể kết luận chỉ từ trường đó |
| --- | --- | --- |
| `Name` | Tên volume thật trong Docker Engine | Ứng dụng hiện đang dùng đúng volume này |
| `Driver` | Plugin/driver quản lý volume, thường là `local` | Volume đã được backup |
| `Mountpoint` | Vị trí mount mà Engine/driver báo | Có thể và nên sửa dữ liệu trực tiếp qua host path |
| `Labels` | Metadata dùng truy vết và quản trị | Dữ liệu bên trong đã đúng hoặc an toàn |
| `Scope` | Phạm vi mà driver/Engine thông báo | Nhiều Docker Engines tự động chia sẻ cùng dữ liệu |
| `CreatedAt` | Thời điểm tạo volume | Thời điểm bản ghi cuối được ghi trong database |
| `Options` | Tùy chọn driver nếu có | Ứng dụng đã sử dụng tùy chọn đúng |

Trên Docker Desktop, `Mountpoint` thường là đường dẫn **trong Linux VM của Engine**, không phải đường dẫn trực tiếp trên macOS/Windows host. Với remote Docker context, đường dẫn thuộc host Engine từ xa. Không thao tác thủ công vào `_data` của database đang chạy: có nguy cơ sai quyền và hỏng dữ liệu.

### 4.4. Format để trích đúng trường cần thiết

~~~bash
docker volume inspect volume_recreate_lab_pg_data --format '{{.Name}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{.Driver}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{.Mountpoint}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{json .Labels}}'
~~~

Những lệnh trên lấy thông tin từ **Docker Engine hiện tại**, không phải từ YAML lý thuyết. Với volume dùng driver đặc biệt hoặc môi trường Desktop, cách hiển thị mountpoint có thể khác.

## 5. Đọc volume được gắn vào **container nào** bằng inspect

`docker volume inspect` mô tả volume, nhưng khi cần chắc chắn container đang dùng **đúng volume và đúng đường dẫn**, hãy xem `.Mounts` của container.

### 5.1. Lấy ID container từ service

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Sau đó thay `CONTAINER_ID` bằng ID của service cần kiểm tra:

~~~bash
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
~~~

Ví dụ một phần kết quả của container database:

~~~json
[
  {
    "Type": "volume",
    "Name": "volume_recreate_lab_pg_data",
    "Source": "/var/lib/docker/volumes/volume_recreate_lab_pg_data/_data",
    "Destination": "/var/lib/postgresql/data",
    "Driver": "local",
    "Mode": "rw",
    "RW": true
  }
]
~~~

Đây là JSON **minh họa** và đã rút gọn. Nếu container có secret mount, tmpfs hoặc các mount khác, danh sách thực tế có thể dài hơn.

### 5.2. Những trường quyết định phép kiểm tra dữ liệu

| Trường `.Mounts` | Ý nghĩa | Câu hỏi chẩn đoán |
| --- | --- | --- |
| `Type` | `volume`, `bind`, `tmpfs`... | Có thật là named volume không, hay bind mount? |
| `Name` | Tên Docker volume nếu là volume mount | Có đúng tên volume đã inspect? |
| `Source` | Vị trí nguồn theo Engine | Có đang trỏ tới nguồn mong đợi? |
| `Destination` | Đường dẫn trong container | Có đúng thư mục mà ứng dụng ghi? |
| `RW` | Mount read-write hay read-only | Ứng dụng có quyền ghi dữ liệu không? |
| `Driver` | Driver quản lý volume, nếu áp dụng | Có phải driver mà môi trường yêu cầu? |

**Quan trọng:** volume tồn tại với tên đúng nhưng gắn ở `/data` trong khi ứng dụng thực sự ghi vào `/var/lib/postgresql/data` thì dữ liệu database vẫn có thể nằm ở nơi khác. Phải xác minh **đường dẫn ứng dụng thật sự dùng**.

### 5.3. Kết hợp nhãn, mount và nội dung

Một quy trình truy vết tốt đi theo thứ tự:

~~~text
Compose project / service / khóa volume
                │
                ▼
docker compose ps -q SERVICE
                │
                ▼
docker container inspect ID → .Mounts
                │
                ▼
docker volume inspect TÊN_VOLUME
                │
                ▼
Đọc file / truy vấn DB bên trong container
~~~

Không dùng một kết quả riêng lẻ thay thế toàn bộ chuỗi bằng chứng.

## 6. Thực hành: Stack gồm file marker và PostgreSQL có named volume

Bài lab được thiết kế để kiểm chứng **đúng hai kiểu dữ liệu**:

1. Một file văn bản do chúng ta chủ động ghi vào `notes_data`.
2. Một bản ghi SQL thật nằm trong `pg_data` của PostgreSQL.

Cả hai service chạy trong cùng một Compose project. Database có secret và healthcheck; có network nội bộ để mở rộng thành stack API hoặc worker khi cần.

### 6.1. Cấu trúc thư mục

~~~text
volume-recreate-lab/
├── compose.yaml
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục mới cho bài thực hành. **Bash/Zsh:**

~~~bash
mkdir -p volume-recreate-lab/secrets
cd volume-recreate-lab
printf '%s' 'local-lab-password-only' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force volume-recreate-lab\secrets | Out-Null
Set-Location volume-recreate-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-lab-password-only',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
~~~

Mật khẩu trong ví dụ **chỉ dành cho lab**. Trong môi trường thật, dùng cơ chế quản lý bí mật thích hợp và không commit secret.

### 6.2. `compose.yaml` đầy đủ

~~~yaml
name: volume_recreate_lab

services:
  files:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - notes_data:/data
    networks:
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  notes_data: {}
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 6.3. Vì sao cấu hình này phù hợp để kiểm tra recreate?

- `name: volume_recreate_lab`: đặt project name ổn định cho bài thực hành. Nếu dùng thêm `-p` hoặc `COMPOSE_PROJECT_NAME`, tên project hiệu lực sẽ đổi theo mức ưu tiên của Compose.
- `files.volumes: [notes_data:/data]`: file trong `/data` được ghi vào named volume `notes_data`.
- `db.volumes: [pg_data:/var/lib/postgresql/data]`: thư mục dữ liệu PostgreSQL 17 được gắn named volume `pg_data`.
- `volumes: notes_data, pg_data`: khai báo hai volume được Compose quản lý theo project.
- `POSTGRES_PASSWORD_FILE`: image PostgreSQL đọc mật khẩu từ file secret; không cần đưa mật khẩu vào YAML.
- `healthcheck`: dùng `pg_isready` để quan sát thời điểm PostgreSQL sẵn sàng nhận kết nối.
- `backend`: network nội bộ của project; ví dụ không publish DB ra host.
- `files` giữ tiến trình `sleep` để có thể chạy `docker compose exec` và đọc/ghi file qua CLI.

**Lưu ý:** ví dụ sử dụng đúng target mount cho PostgreSQL **17**. Với phiên bản major khác, phải kiểm tra tài liệu image và layout `PGDATA` trước khi dùng lại nguyên dòng mount.

### 6.4. Kiểm tra cấu hình và khởi động

~~~bash
docker context show
docker compose config --quiet
docker compose up -d
docker compose ps
~~~

`docker context show` nhắc bạn ghi nhận **Engine hiện hành**. `config --quiet` kiểm tra cú pháp và tham chiếu Compose; nó không chứng minh volume đã được tạo hoặc PostgreSQL đã sẵn sàng. `up -d` mới tạo tài nguyên cần thiết.

Quan sát logs và trạng thái health:

~~~bash
docker compose logs --tail=30 db
docker compose ps
~~~

Chỉ tiếp tục thao tác SQL sau khi `db` healthy hoặc truy vấn `psql` kết nối thành công. `up -d` không bảo đảm mọi ứng dụng đã sẵn sàng ngay lập tức.

### 6.5. Ghi dữ liệu vào named volume `notes_data`

~~~bash
docker compose exec files sh -c 'printf "%s\n" "marker=before-recreate" > /data/checkpoint.txt'
docker compose exec files cat /data/checkpoint.txt
~~~

Kết quả mong đợi:

~~~text
marker=before-recreate
~~~

Ta cố ý ghi vào `/data/checkpoint.txt` vì `/data` là **đích mount của named volume**.

Nếu ghi vào `/tmp/checkpoint.txt` thay vì `/data/checkpoint.txt`, phép thử sẽ kiểm tra lớp ghi container hoặc một mount khác, không chứng minh tính bền vững của `notes_data`.

### 6.6. Ghi một bản ghi PostgreSQL thật

Tạo bảng:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "CREATE TABLE IF NOT EXISTS milestones (id integer PRIMARY KEY, note text NOT NULL);"
~~~

Ghi một marker có khóa cố định, cho phép chạy lại nếu cần:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "INSERT INTO milestones (id, note) VALUES (1, 'before-recreate') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"
~~~

Kiểm tra bản ghi:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Kết quả minh họa:

~~~text
 id |       note
----+-----------------
  1 | before-recreate
(1 row)
~~~

`psql` trong container là công cụ PostgreSQL client. Ví dụ dựa vào cách image PostgreSQL 17 cấu hình truy cập local trong container và user `app` đã được khởi tạo qua `POSTGRES_USER`. Nếu kết nối local bị từ chối do chính sách xác thực đã tùy biến, hãy kiểm tra cấu hình database và cấp credential theo cơ chế được phép; không in mật khẩu vào logs.

### 6.7. Kiểm tra tên volume trên Engine

~~~bash
docker volume ls --filter "label=com.docker.compose.project=volume_recreate_lab"
~~~

Bạn nên thấy hai volume do project tạo, với tên tương tự:

~~~text
volume_recreate_lab_notes_data
volume_recreate_lab_pg_data
~~~

Inspect riêng từng volume:

~~~bash
docker volume inspect volume_recreate_lab_notes_data
docker volume inspect volume_recreate_lab_pg_data
~~~

Nếu tên thực khác, dùng **tên trong `docker volume ls`** hoặc kết quả `.Mounts`, không cố truy vấn tên phỏng đoán.

### 6.8. Kiểm tra mount đang được container sử dụng

Lấy ID:

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Thay `FILES_ID` và `DB_ID` bằng ID thực tế:

~~~bash
docker container inspect FILES_ID --format '{{json .Mounts}}'
docker container inspect DB_ID --format '{{json .Mounts}}'
~~~

Tìm ít nhất:

| Container | `Type` | `Name` kỳ vọng | `Destination` |
| --- | --- | --- | --- |
| `files` | `volume` | `volume_recreate_lab_notes_data` | `/data` |
| `db` | `volume` | `volume_recreate_lab_pg_data` | `/var/lib/postgresql/data` |

Không dựa vào một tên dự đoán mà bỏ qua `Destination`. Nếu DB ghi vào chỗ khác, phép thử persistence sẽ sai mục tiêu.

## 7. Kiểm chứng chính: Recreate container rồi đối chiếu dữ liệu

### 7.1. Ghi nhận ID trước khi recreate

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Lưu hai ID vào ghi chú của bạn. Trong môi trường có Bash, có thể tự động hóa:

~~~bash
FILES_BEFORE=$(docker compose ps -q files)
DB_BEFORE=$(docker compose ps -q db)
printf "files before: %s\n" "$FILES_BEFORE"
printf "db before: %s\n" "$DB_BEFORE"
~~~

Trên PowerShell:

~~~powershell
$filesBefore = docker compose ps -q files
$dbBefore = docker compose ps -q db
Write-Output "files before: $filesBefore"
Write-Output "db before: $dbBefore"
~~~

### 7.2. Tạo lại cả hai container

~~~bash
docker compose up -d --force-recreate
docker compose ps
~~~

`--force-recreate` yêu cầu Compose tạo lại container dù cấu hình/image chưa thay đổi. Lệnh này **không đồng nghĩa xóa named volume** và không tự gọi `down -v`.

Đợi `db` healthy; nếu dùng Compose plugin có hỗ trợ `up --wait`, có thể dùng cơ chế chờ đó thay vì tự polling. Không coi container `running` là đồng nghĩa PostgreSQL đã nhận query.

### 7.3. Chứng minh ID đã đổi

~~~bash
docker compose ps -q files
docker compose ps -q db
~~~

Trong Bash, nếu đã lưu biến:

~~~bash
FILES_AFTER=$(docker compose ps -q files)
DB_AFTER=$(docker compose ps -q db)

test "$FILES_BEFORE" != "$FILES_AFTER" && echo "files container recreated"
test "$DB_BEFORE" != "$DB_AFTER" && echo "db container recreated"
~~~

Trong PowerShell:

~~~powershell
$filesAfter = docker compose ps -q files
$dbAfter = docker compose ps -q db

Write-Output "files changed: $($filesBefore -ne $filesAfter)"
Write-Output "db changed: $($dbBefore -ne $dbAfter)"
~~~

Nếu ID không đổi, kiểm tra bạn có đang so sánh đúng project/service, lệnh `up` có thành công hay không, hoặc có đang dùng cùng Docker context không. Với bài này, **đổi ID** là bằng chứng container thực sự đã được tạo lại; thao tác `restart` sẽ không cho bằng chứng đó.

### 7.4. Đọc lại dữ liệu file sau recreate

~~~bash
docker compose exec files cat /data/checkpoint.txt
~~~

Kết quả kỳ vọng **không đổi**:

~~~text
marker=before-recreate
~~~

### 7.5. Truy vấn lại database sau recreate

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Kết quả kỳ vọng:

~~~text
 id |       note
----+-----------------
  1 | before-recreate
(1 row)
~~~

Nếu cả hai phép thử đều đạt và ID container đã đổi, bạn có bằng chứng mạnh rằng **named volumes được tái sử dụng đúng sau khi tạo container mới**.

### 7.6. Kiểm tra lại mount sau recreate

Không dừng ở việc file/SQL còn đó. Hãy đối chiếu lại:

~~~bash
docker compose ps -q files
docker compose ps -q db
docker volume inspect volume_recreate_lab_notes_data --format '{{.Name}}'
docker volume inspect volume_recreate_lab_pg_data --format '{{.Name}}'
~~~

Inspect `.Mounts` của hai container **mới** bằng ID mới. Kết quả cần cho thấy cùng tên named volume và cùng destination. Điều này phân biệt **tái gắn nguồn cũ** với trường hợp ứng dụng tình cờ khởi tạo dữ liệu mặc định giống nhau trong một nguồn mới.

### Bảng bằng chứng nên lưu

| Bằng chứng | Trước recreate | Sau recreate | Kỳ vọng |
| --- | --- | --- | --- |
| Container ID của `files` | ID A | ID B | **Khác** |
| Container ID của `db` | ID C | ID D | **Khác** |
| Tên volume ở `files.Mounts` | `..._notes_data` | `..._notes_data` | **Giống** |
| Tên volume ở `db.Mounts` | `..._pg_data` | `..._pg_data` | **Giống** |
| `/data/checkpoint.txt` | `marker=before-recreate` | `marker=before-recreate` | **Giống** |
| SQL `milestones(id=1)` | `before-recreate` | `before-recreate` | **Giống** |
| Healthcheck PostgreSQL | Healthy trước khi test | Healthy trước khi query | Đạt |

Dòng ID và mount cùng với nội dung file/SQL cho phép diễn giải rõ: **tiến trình/container thay đổi, nơi lưu trữ bền vững không bị thay**.

## 8. Phép kiểm tra bổ sung: `down` rồi `up`

Sau khi đã kiểm chứng recreate, thử tiếp vòng đời project:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=volume_recreate_lab"
docker compose up -d
docker compose ps
~~~

Ý nghĩa:

1. `down` xóa container và network do project tạo, **nhưng mặc định không xóa named volume**.
2. `docker volume ls` xác nhận `notes_data` và `pg_data` còn trên Engine.
3. `up` tạo container mới và gắn lại các volume theo tên cấu hình.
4. Sau khi DB healthy, truy vấn lại file và SQL.

~~~bash
docker compose exec files cat /data/checkpoint.txt
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Kết quả kỳ vọng tiếp tục giữ `before-recreate` ở cả hai nguồn.

### Chú ý: `down -v` là thao tác khác hoàn toàn

~~~bash
docker compose down -v
~~~

Lệnh trên yêu cầu xóa các **named volumes được khai báo trong phần `volumes`** và **anonymous volumes gắn vào container** thuộc project (trong phạm vi Compose có thể quản lý); external volumes được khai báo `external: true` không bị Compose xóa.

**Đây là lệnh phá hủy dữ liệu có chủ đích. Không chạy trong bài thực hành khi còn muốn xác minh dữ liệu cũ.**

Nếu cần reset lab từ đầu, phải chắc chắn dữ liệu là dùng một lần và không chứa thông tin cần giữ. Một lệnh khác như `docker volume rm` hoặc các tùy chọn prune cũng có thể xóa dữ liệu nếu dùng sai; không áp dụng khi chưa xác nhận tên và quyền sở hữu volume.

## 9. Vì sao đổi project name dễ bị hiểu nhầm là mất dữ liệu?

Compose thường đặt tên named volume theo mẫu:

~~~text
<project-name>_<volume-key>
~~~

Giả sử ban đầu chạy:

~~~bash
docker compose -p inventory_dev up -d
~~~

nếu khóa volume là `pg_data`, volume thực có thể tên `inventory_dev_pg_data`.

Sau đó một người chạy cùng `compose.yaml` nhưng đổi project:

~~~bash
docker compose -p inventory_test up -d
~~~

Compose có thể tạo `inventory_test_pg_data`, **một volume khác**. PostgreSQL thấy thư mục trống và khởi tạo database mới. Người vận hành tưởng dữ liệu đã mất, trong khi `inventory_dev_pg_data` có thể vẫn còn nguyên.

### Cách phân biệt

~~~bash
docker volume ls
docker volume inspect inventory_dev_pg_data
docker volume inspect inventory_test_pg_data
~~~

Kiểm tra giá trị project name:

~~~bash
docker compose config
~~~

Hoặc ghi rõ `-p` và dùng nhất quán ở toàn bộ chuỗi lệnh. `COMPOSE_PROJECT_NAME` và `name:` ở gốc Compose cũng ảnh hưởng tên project theo thứ tự ưu tiên riêng.

**Không đổi project name rồi kết luận volume cũ đã bị xóa.** Trước tiên tìm volume theo nhãn, tên và mount.

### Dùng `name` cố định cho volume khi thật sự cần

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data:
    name: shared_pg_data
~~~

`name: shared_pg_data` đặt tên Docker volume rõ ràng, không tự thêm project prefix. Tuy nhiên, khi Compose **quản lý** volume có tên cố định, nhiều projects có thể đụng cùng tài nguyên và lifecycle có thể gây xung đột. Với volume đã được quản trị bên ngoài, nên dùng `external: true` kèm `name` và quy trình ownership rõ ràng:

~~~yaml
volumes:
  pg_data:
    external: true
    name: shared_pg_data
~~~

External volume phải tồn tại trước; Compose không tự tạo hoặc xóa nó theo vòng đời project. **Không cho hai PostgreSQL instances cùng ghi vào một data directory chỉ để dùng chung dữ liệu**: đó không phải phương thức replication và có thể gây hỏng database.

## 10. Named volume so với anonymous volume và bind mount sau recreate

### 10.1. Named volume: nguồn dễ truy vết

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - state:/state

volumes:
  state: {}
~~~

Khi thay container, Compose tìm đúng named volume dựa trên cấu hình. Bạn có thể `docker volume inspect` volume đó ngay cả sau `down`.

### 10.2. Anonymous volume: có dữ liệu nhưng không có tên ổn định do bạn quản lý

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - /state
~~~

Sau khi container bị xóa, anonymous volume có thể vẫn nằm trên Engine nhưng Compose không có **khóa named volume** ổn định để tìm và gắn lại trong lần `up` mới. `--renew-anon-volumes` tạo lại anonymous volumes mới khi recreate, nên dữ liệu ở anonymous volume trước đó không được dùng cho container mới.

Có thể dùng anonymous volume cho dữ liệu tạm theo thiết kế, nhưng không nên dựa vào nó như kho lưu trữ cần truy vết qua `down`/`up`.

### 10.3. Bind mount: tính bền vững phụ thuộc host path

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./host-state:/state
~~~

Nếu một container mới dùng **cùng host path** và quyền đọc/ghi thích hợp, dữ liệu vẫn hiện diện. Nhưng nếu CI chạy ở thư mục khác, Engine khác hoặc đường dẫn host không tồn tại/không được chia sẻ, container mới có thể đọc một vị trí khác.

Một bind mount không xuất hiện trong `docker volume ls` như named volume. Để kiểm tra, dùng `docker container inspect ID --format '{{json .Mounts}}'`; `Type` sẽ là `bind` và `Source` là đường dẫn host.

### 10.4. Anonymous volume do image khai báo `VOLUME`

Một số image có Dockerfile `VOLUME /path` hoặc cơ chế tạo volume ngầm khi container chạy. Điều này có thể dẫn tới anonymous volume ngoài ý định nếu Compose không gắn nguồn cụ thể tại đường dẫn ứng dụng dùng.

Đừng dựa vào suy đoán từ Dockerfile. Kiểm tra `.Mounts` của **container thực tế** để biết `Type`, `Name`, `Destination`. Với database, hãy khai báo named volume rõ ràng tại đúng target.

## 11. Những lỗi thường gặp khi “volume vẫn còn nhưng dữ liệu không thấy”

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra ưu tiên |
| --- | --- | --- |
| `docker volume ls` còn volume nhưng app trống | Container mới dùng volume khác hoặc mount khác | `docker container inspect ID --format '{{json .Mounts}}'` |
| PostgreSQL vừa chạy đã khởi tạo database mới | Volume nguồn trống, project name đổi hoặc `PGDATA` đổi | Tên volume, destination, logs init database |
| File `checkpoint.txt` mất sau recreate | Trước đó ghi vào `/tmp` chứ không phải `/data` | Đối chiếu nơi ghi với `Destination` |
| `down` xong thấy không còn container | Đây là hành vi bình thường; named volume vẫn có thể còn | `docker volume ls`, sau đó `up` |
| `down -v` xong mất dữ liệu | Đã yêu cầu xóa volume thuộc project | Kiểm tra kế hoạch backup/restore; tránh lặp lại trên môi trường thật |
| Đổi `-p` rồi DB xuất hiện trống | Mỗi project dùng named volume có prefix khác | `docker volume ls` và Compose project name |
| `docker volume inspect` báo không tồn tại | Sai tên, Docker context khác hoặc volume đã bị xóa | `docker context show` và `docker volume ls` |
| Volume mount đúng nhưng ứng dụng không ghi được | UID/GID, mode, read-only mount hoặc policy filesystem | `RW`, user, logs, quyền file trong container |
| Volume có mountpoint lạ trên Windows/macOS | Docker Desktop sử dụng VM Linux | Xem trong Engine/CLI; không tự sửa file theo đường dẫn VM |
| CI lần nào cũng database mới | Runner/Engine ephemeral, project name và volume bị thay mỗi job | Thiết kế test data/seed; không kỳ vọng volume tự tồn tại qua runner |
| Dữ liệu SQL không thấy nhưng file marker còn | Kết nối nhầm database, schema, user hoặc cluster | `psql -d appdb`, `SELECT current_database()`, mount DB |
| App ghi được nhưng sau restart lỗi database | Data corruption, quyền hoặc migration; không chỉ volume lifecycle | Logs, backup, version compatibility, healthcheck |
| Volume có `Driver: local` nhưng muốn dùng trên host khác | Local volume không tự được đồng bộ giữa Engines | Thiết kế replication/backup hoặc storage driver phù hợp |
| `--renew-anon-volumes` khiến state mất | Đang dựa vào anonymous volume thay vì named | Chuyển sang named volume để truy vết |
| Dữ liệu đã bị xóa bởi script cleanup | Lệnh prune/rm/down -v chạy ngoài ý muốn | Audit pipeline, tách môi trường, đặt policy bảo vệ dữ liệu |

### Cách điều tra khi thấy database “mới tinh”

~~~text
Xác định đúng Docker context / Engine
                   │
                   ▼
Xác định project name thực tế (-p / COMPOSE_PROJECT_NAME / name)
                   │
                   ▼
docker volume ls + docker volume inspect
                   │
                   ▼
docker compose ps -q db
                   │
                   ▼
docker container inspect DB_ID → Mounts
                   │
                   ▼
So sánh Name + Destination với đường dẫn data của ứng dụng
                   │
                   ▼
Kiểm tra logs DB, database/schema và truy vấn marker
                   │
                   ▼
Chỉ sau đó mới đánh giá dữ liệu mất thật hay gắn nhầm nguồn
~~~

Một sai sót phổ biến là xóa ngay các volume “trông có vẻ cũ” khi DB báo trống. Làm như vậy có thể xóa **chính dữ liệu cũ cần khôi phục**.

## 12. Tạo lại container khác nâng cấp dữ liệu ứng dụng

### 12.1. Recreate giữ volume nhưng không bảo đảm tương thích phiên bản

Giả sử container DB cũ chạy PostgreSQL 17, dữ liệu volume có layout của PostgreSQL 17. Nếu bạn đổi sang một major version khác, việc gắn lại volume không tự nâng cấp định dạng dữ liệu. Cần quy trình migration/upgrade được database hỗ trợ, có backup và rollback plan.

Tương tự, image của ứng dụng mới có thể thay đổi:

- Đường dẫn dữ liệu nội bộ.
- Quyền UID/GID để truy cập dữ liệu.
- Format file hoặc schema database.
- Biến môi trường điều khiển vị trí lưu trữ.
- Ý nghĩa của healthcheck và logic khởi tạo.

Vì vậy bài lab cố ý giữ **cùng phiên bản image**, chỉ thay **container ID** để cô lập biến cần kiểm thử.

### 12.2. Volume không tương đương backup

Ngay cả khi dữ liệu còn sau hàng chục lần recreate, nó vẫn có thể bị mất do:

- Lệnh xóa volume ngoài ý muốn.
- Hỏng filesystem hoặc hỏng phần cứng.
- Lỗi ứng dụng xóa/sửa dữ liệu hợp lệ về mặt filesystem.
- Ransomware, quyền truy cập sai hoặc sự cố host.
- Migration database lỗi.
- Thất bại trong quá trình chuyển sang Engine hoặc máy khác.

Với PostgreSQL, sử dụng phương pháp backup/restore được hỗ trợ như `pg_dump`/`pg_restore` hoặc giải pháp backup vật lý nhất quán theo hướng dẫn database. Không sao chép thô thư mục dữ liệu PostgreSQL khi database đang ghi như thể đó là backup nhất quán.

**Phép thử persistence sau recreate trả lời “dữ liệu có còn trên cùng volume không?”, không trả lời “chúng ta có thể khôi phục sau sự cố host không?”.**

### 12.3. Kiểm thử restore mới là bằng chứng backup

Một chiến lược thực tế có thể yêu cầu:

1. Backup định kỳ và lưu ra nơi khác với host chứa volume.
2. Kiểm tra file backup và quyền truy cập.
3. Restore vào môi trường cô lập, không ghi đè DB chính.
4. Chạy truy vấn kiểm chứng dữ liệu và ứng dụng.
5. Ghi nhận thời gian khôi phục, mức dữ liệu có thể mất và cách quản lý secret.

Docker Compose có thể điều phối dịch vụ, volume và network cho quy trình test restore, nhưng không tự cung cấp backup nhất quán chỉ nhờ khai báo `volumes`.

## 13. Cẩn trọng với network, secrets và CI khi kiểm tra volume

### 13.1. Không cần publish PostgreSQL để kiểm tra volume

Trong bài lab, SQL được chạy bằng:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM milestones ORDER BY id;"
~~~

Vì lệnh chạy bên trong container `db`, không cần `ports: ["5432:5432"]`. Điều này giúp giảm phạm vi cổng mở ra host trong môi trường phát triển.

Nếu API cần kết nối database, API chỉ cần cùng network phù hợp và dùng hostname `db`, cổng container `5432`. Network và volume giải quyết **hai vấn đề khác nhau**.

### 13.2. Secret không được dùng làm dữ liệu thử nghiệm bền vững

Mật khẩu ở `/run/secrets/db_password` phục vụ xác thực và có vòng đời/cách cấp riêng. Đừng dùng đường dẫn secret làm nơi ghi marker để chứng minh volume. Trong Docker Compose local, secret được cấp từ file theo cơ chế runtime; nó **không phải named volume** `pg_data` và không nhất thiết được quản lý theo cùng quy trình backup.

### 13.3. CI cần phép thử có môi trường riêng

Một bài kiểm thử tích hợp có thể thực hiện:

1. Tạo Compose project name riêng cho job, ví dụ qua `-p`.
2. Khởi động DB và chờ healthcheck.
3. Ghi một marker dữ liệu qua SQL hoặc API.
4. Lưu ID container và tên volume.
5. Chạy `up -d --force-recreate`.
6. Kiểm tra ID thay, volume giữ nguyên và marker còn.
7. Dọn project theo chính sách test data.

Nếu runner CI dùng Docker Engine ephemeral, **không nên kỳ vọng volume còn qua hai job hoặc hai runner khác nhau**. Mục tiêu của test là chứng minh persistence **trong cùng một phiên Engine** qua recreate, không phải giữa các máy khác nhau.

### 13.4. Cẩn trọng với cleanup của CI

Trên một môi trường test hoàn toàn dùng một lần, pipeline có thể được cấu hình xóa cả named volume sau khi đã thu thập bằng chứng. Tuy nhiên phải xác định đúng project name/Engine và không chạy dọn dẹp lên volume dev hoặc production.

Trong pipeline chạy đồng thời, đừng đặt `volumes.<key>.name` chung cho mọi job nếu không có chủ đích chia sẻ state: dùng tên volume theo project mặc định sẽ giảm nguy cơ job nọ dùng nhầm dữ liệu job kia.

## 14. Checklist trước khi kết luận dữ liệu được giữ qua recreate

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Dữ liệu ghi vào đâu? | Đường dẫn file/PGDATA đúng mount destination |
| Volume thuộc loại nào? | `Type` trong container `.Mounts`: `volume` hay `bind` |
| Volume thực tên gì? | `Name` trong `.Mounts` và `docker volume inspect` |
| Driver nào quản lý? | `Driver`/`Options` của volume |
| Đang làm việc trên Engine nào? | `docker context show` |
| Compose project name có ổn định không? | `name`, `-p` hoặc `COMPOSE_PROJECT_NAME` |
| Container có được tạo lại thật không? | ID trước/sau **khác** |
| Volume có được gắn lại đúng không? | `Name` và `Destination` trước/sau **giống** |
| File marker còn không? | `cat /data/checkpoint.txt` có cùng nội dung |
| SQL marker còn không? | `SELECT` trên đúng database/schema trả cùng bản ghi |
| DB đã sẵn sàng chưa? | Healthcheck và truy vấn thành công |
| Có lệnh xóa volume nào không? | Kiểm tra history/pipeline, đặc biệt `down -v`/`rm`/prune |
| Có backup/restore plan không? | Bằng chứng backup ngoài volume và restore thử |
| Có giữ nguyên major version DB không? | Version compatibility và migration plan |

Nếu tất cả bằng chứng cốt lõi đều đạt, bạn có thể kết luận ở phạm vi thử nghiệm: **container đã được tái tạo và dữ liệu còn trên named volume gắn lại đúng chỗ**.

## 15. Câu hỏi và bài tập thực hành

**Bài 1 — Phân biệt dữ liệu.** Một container ghi `/tmp/a.txt` và `/data/b.txt`, trong đó `/data` là named volume. Khi chạy `up --force-recreate`, file nào có cơ sở để kỳ vọng vẫn còn? Vì sao?

**Bài 2 — Đọc volume inspect.** Cho metadata có `Name=inventory_pg_data`, `Driver=local`, `Mountpoint=/var/lib/docker/volumes/.../_data` và labels Compose. Những thông tin nào cho biết volume thuộc project? Những thông tin nào **chưa chứng minh** DB đang sử dụng volume?

**Bài 3 — Đọc container inspect.** `.Mounts` của `db` trả `Name=inventory_pg_data`, `Destination=/backup` trong khi PostgreSQL ghi dữ liệu tại `/var/lib/postgresql/data`. Vì sao kết quả `docker volume inspect` vẫn có thể hoàn toàn hợp lệ nhưng DB không bền vững như mong đợi?

**Bài 4 — Thực hành file.** Dựng stack ở mục 6, ghi `/data/checkpoint.txt`, ghi lại container ID, chạy `up -d --force-recreate` rồi kiểm tra ID mới và file còn nội dung cũ.

**Bài 5 — Thực hành SQL.** Tạo bảng `milestones`, ghi marker `before-recreate`, recreate service `db` và truy vấn lại. Tại sao phép thử SQL bổ sung bằng chứng mà việc chỉ đọc file trong volume không cung cấp?

**Bài 6 — Vòng đời.** So sánh hậu quả của `docker compose restart`, `up --force-recreate`, `down` và `down -v` đối với named volume trong bài. Lệnh nào **có chủ đích xóa volume** và cần tránh khi dữ liệu còn quan trọng?

**Bài 7 — Project name.** Ban đầu project `inventory_dev` dùng `pg_data`, sau đó chạy với `-p inventory_ci` và thấy DB trống. Hãy nêu lệnh kiểm tra xem volume cũ có còn không và vì sao đổi project name có thể tạo volume mới.

**Bài 8 — Anonymous volume.** Service khai báo `volumes: ["/state"]` mà không đặt tên nguồn. Vì sao không nên dùng cấu hình này để dựa vào dữ liệu qua nhiều lần `down`/`up`? `--renew-anon-volumes` có ý nghĩa gì?

**Bài 9 — Docker Desktop.** `docker volume inspect` trả `Mountpoint` bên trong Linux VM. Vì sao không nên tìm ngay đường dẫn đó trên host Windows/macOS rồi chỉnh tay file PostgreSQL?

**Bài 10 — CI.** Thiết kế job kiểm chứng database persistence: khởi động, chờ healthy, ghi marker, lưu IDs/mounts, recreate, truy vấn lại, dọn dẹp. Nêu cách tránh làm ảnh hưởng volume của job khác trên cùng Engine.

**Bài 11 — Backup.** Vì sao một named volume được giữ qua recreate vẫn không phải backup? Đề xuất quy trình sao lưu và kiểm thử restore với PostgreSQL mà không sao chép thô thư mục đang được DB ghi.

**Bài 12 — External volume.** Cho:

~~~yaml
volumes:
  data:
    external: true
    name: shared_data
~~~

Ai chịu trách nhiệm tạo và xóa `shared_data`? `docker compose down -v` có phải cách phù hợp để xóa volume này không? Vì sao không nên cho hai database servers ghi đồng thời vào cùng một data directory?

**Bài 13 — Điều tra sự cố.** Sau nâng cấp image, PostgreSQL không đọc được data directory dù `docker volume ls` vẫn có volume. Liệt kê thứ tự kiểm tra từ Docker context, project name, mount destination, quyền filesystem, database version đến logs; giải thích vì sao không nên xóa volume để “thử lại”.

**Tiêu chí hoàn thành:** Bạn dùng được `docker volume ls/inspect` và `docker container inspect .Mounts`, chứng minh container ID đổi còn volume Name/Destination và marker dữ liệu được giữ nguyên, phân biệt được `down` với `down -v`, và nhận diện được giới hạn của persistence so với backup/restore.

## Kết luận

**Container có thể được thay mới trong khi dữ liệu vẫn còn** vì named volume có vòng đời độc lập với container. Để chứng minh điều đó, đừng chỉ nhìn `running` hay tên volume: hãy đối chiếu **container ID trước/sau**, `.Mounts` của container mới, `docker volume inspect` và một **marker dữ liệu thật** trong file hoặc PostgreSQL. Phân biệt named, anonymous và bind mounts; giữ ổn định project name và đường dẫn dữ liệu; tránh `down -v` khi còn cần dữ liệu. Trong một stack Docker Compose có network, secrets và healthcheck, việc kiểm chứng persistence là bước quan trọng giúp tái tạo môi trường phát triển/kiểm thử tích hợp, nhưng vẫn phải có backup, restore và kế hoạch migration để bảo vệ dữ liệu trước những sự cố vượt ra ngoài vòng đời container.
