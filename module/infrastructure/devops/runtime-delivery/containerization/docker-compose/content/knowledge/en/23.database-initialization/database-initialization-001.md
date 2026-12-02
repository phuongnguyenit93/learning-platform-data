# Khai báo dịch vụ cơ sở dữ liệu với image và volume phù hợp trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Cơ sở dữ liệu và khởi tạo  
> **Bài học:** Khai báo dịch vụ cơ sở dữ liệu với image và volume phù hợp

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn một **image cơ sở dữ liệu** có nguồn gốc, phiên bản và kiến trúc phù hợp với môi trường phát triển hoặc kiểm thử tích hợp.
2. Khai báo một service PostgreSQL trong Compose với `image`, `environment`, `secrets`, `networks`, `volumes` và `healthcheck`, hiểu tác dụng riêng của từng thành phần.
3. Giải thích vì sao **đường dẫn mount phải trùng thư mục dữ liệu mà image thật sự sử dụng**, không phải một đường dẫn bất kỳ.
4. Phân biệt **named volume**, **bind mount**, **anonymous volume** và **tmpfs**, chọn nơi lưu thích hợp cho database và tránh mất dữ liệu khi container được tạo lại.
5. Biết khi nào cơ chế initialization của image PostgreSQL chạy và vì sao đổi `POSTGRES_USER`, `POSTGRES_DB` hoặc thêm SQL init script **không khởi tạo lại một volume đã có cluster**.
6. Dựng một stack có PostgreSQL và client kiểm thử riêng trong profile `test`; khởi tạo schema/seed, truy vấn qua Docker network, rồi chứng minh dữ liệu vẫn tồn tại sau `up --force-recreate` và `down`/`up`.
7. Đọc `docker compose ps`, `docker volume inspect`, `docker container inspect .Mounts` và logs để chẩn đoán lỗi path, permission, phiên bản, healthcheck, credential và data directory.
8. Phân biệt **dữ liệu bền qua vòng đời container** với **backup/restore**, migration và yêu cầu bảo mật ở môi trường vận hành thực tế.

## 1. Bài toán: Container mới nhưng dữ liệu phải còn nguyên

Trong hệ thống Docker Compose nhiều container, API/worker có thể được thay mới mỗi ngày; database lại chứa các bản ghi cần giữ qua các lần deploy hoặc chạy lại bài test.

Giả sử bạn dùng:

~~~bash
docker compose up -d
docker compose up -d --force-recreate db
~~~

Container database có thể đổi ID sau lệnh thứ hai. Dữ liệu sẽ được giữ nếu container mới **gắn lại đúng nguồn bền vững tại đúng data directory**, image tương thích với cluster hiện có và không có thao tác xóa/hỏng dữ liệu.

Ngược lại, các tình huống sau dễ khiến dữ liệu có vẻ “mất”:

- Database ghi vào lớp filesystem của container thay vì một mount bền vững.
- Volume được mount vào `/data` nhưng PostgreSQL lại sử dụng `/var/lib/postgresql/data`.
- Bạn thay Compose project name nên Compose tạo **named volume có tên mới**.
- Bạn đổi major version image làm layout/data format không còn tương thích.
- Bạn chạy `docker compose down -v` hoặc `docker volume rm`.
- Bạn đổi biến `PGDATA`, mount source hay chạy ở Docker Engine/context khác.
- Bạn tưởng init SQL sẽ chạy lại sau khi cluster đã tồn tại, nên không thấy schema mới.

Mục tiêu của bài không chỉ là “chạy được một container PostgreSQL”, mà là **khai báo chính xác ranh giới giữa image, tiến trình database và dữ liệu bền vững**.

### Sơ đồ tổng quan

~~~mermaid
flowchart TB
    A["API / worker"] -->|"db:5432 trên backend network"| DB["Container db<br/>PostgreSQL 17"]
    T["Client test theo profile test"] -->|"db:5432"| DB
    S["Compose secret<br/>db_password"] -->|"POSTGRES_PASSWORD_FILE"| DB
    V[("Docker named volume<br/>pg_data")] <-->|"mount /var/lib/postgresql/data"| DB
    I["Image postgres:17-alpine"] --> DB
    H["healthcheck pg_isready"] --> DB
~~~

Trong sơ đồ:

- Image cung cấp phần mềm PostgreSQL, entrypoint và công cụ đi kèm.
- Container chạy tiến trình và cấu hình tại một thời điểm.
- Volume lưu các file của database cluster **ngoài vòng đời lớp ghi container**.
- Secret cung cấp mật khẩu ban đầu, còn network giới hạn những service có đường giao tiếp trực tiếp trong Compose topology.
- Healthcheck báo tín hiệu về mức sẵn sàng theo phép kiểm tra đã chọn, **không thay thế SQL integration test**.

## 2. Chọn database image trước khi viết `compose.yaml`

### 2.1. Ưu tiên image có provenance rõ ràng

Với PostgreSQL, ví dụ dùng Docker Official Image:

~~~yaml
services:
  db:
    image: postgres:17-alpine
~~~

Chọn image theo những tiêu chí sau:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| **Nguồn gốc** | Image do ai phát hành, có tài liệu, chính sách bảo mật và cập nhật không? |
| **Major version** | Ứng dụng/driver/migration của dự án hỗ trợ PostgreSQL major version nào? |
| **Variant** | Alpine hay Debian-based phù hợp với extension, locale, thư viện native và công cụ debug của dự án? |
| **Architecture** | Manifest hỗ trợ Linux/amd64, Linux/arm64 hoặc nền tảng mà runner/developer dùng không? |
| **Khả năng cập nhật** | Có kế hoạch vá bản minor, test compatibility và phát hành lại image không? |
| **Volume layout** | Image dùng data directory nào, biến `PGDATA` ra sao, có Dockerfile `VOLUME` không? |
| **Entrypoint/init** | Image có hỗ trợ `POSTGRES_*`, `_FILE` và `/docker-entrypoint-initdb.d` theo tài liệu của phiên bản đó không? |

Trong bài thực hành, chọn `postgres:17-alpine` để có đường dẫn data directory minh họa rõ ràng. Đây **không phải tuyên bố PostgreSQL 17 là phiên bản mới nhất** hay lựa chọn tốt nhất cho mọi dự án.

### 2.2. Phân biệt tag major, minor và digest

Ví dụ:

~~~yaml
image: postgres:17-alpine
~~~

Tag này giữ ở nhánh PostgreSQL 17 với variant Alpine nhưng có thể được cập nhật theo thời gian. Điều đó thuận tiện để lấy bản vá, đồng thời khiến cùng chuỗi tag **không nhất thiết trỏ tới cùng image digest mãi mãi**.

Ở CI/production cần tái tạo chặt, có thể pin image theo digest đã kiểm thử:

~~~yaml
# Minh họa cú pháp; không dùng digest giả làm image thật.
image: postgres:17-alpine@sha256:<digest-da-xac-minh>
~~~

Dòng trên **không chạy được khi chưa thay placeholder bằng digest thật**. Với multi-platform image, cần chọn manifest/digest phù hợp chính sách platform của bạn. Không tự nghĩ ra digest trong cấu hình vận hành.

Không dùng `latest` cho database nếu bạn cần kiểm soát major upgrade: một thay đổi không chủ đích có thể đưa cluster vào quy trình nâng cấp chưa được chuẩn bị.

### 2.3. Alpine và Debian-based image có đánh đổi

| Variant | Thường phù hợp | Điểm cần kiểm tra |
| --- | --- | --- |
| `postgres:17-alpine` | Lab đơn giản, môi trường cần image gọn | libc musl, package/extension native, locale và công cụ chẩn đoán |
| Một tag PostgreSQL 17 dựa trên Debian | Hệ sinh thái thư viện/extension yêu cầu glibc hoặc gói Debian | Kích thước image, danh sách package và chính sách vá |
| Image database tự build | Cần extension, CA certificates hoặc cấu hình đóng gói riêng | Dockerfile, update base image, SBOM/scanning, provenance |
| Image từ vendor khác | Có hợp đồng hỗ trợ hoặc tính năng đặc thù | Entrypoint, biến môi trường, đường dẫn data, upgrade path **có thể khác** |

Không giả định rằng mọi image chứa PostgreSQL đều hỗ trợ cùng biến `POSTGRES_PASSWORD_FILE` hoặc cùng mount target. Khi đổi image/vendor, cần đọc lại **tài liệu của image đó** và kiểm chứng bằng container thực tế.

### 2.4. Phân biệt đổi image patch với major upgrade database

Tạo lại container dùng cùng major PostgreSQL 17 và volume cũ là một phép thử persistence thông thường. Nhưng đổi từ major này sang major khác không thể coi là “chỉ thay tag và `up`”.

Cluster PostgreSQL có định dạng dữ liệu theo major version. Nâng cấp major thường yêu cầu quy trình được PostgreSQL hỗ trợ như `pg_upgrade` hoặc dump/restore, có backup, validation và rollback plan.

**Quy tắc:** pin phiên bản dùng để xây lab, và đừng tự thay major trong quá trình kiểm chứng vòng đời volume.

## 3. Bốn vị trí lưu dữ liệu và mức phù hợp với database

| Nguồn dữ liệu | Compose syntax | Hành vi khi recreate | Khuyến nghị cho PostgreSQL |
| --- | --- | --- | --- |
| **Lớp ghi container** | Không mount data directory | Có thể mất khi container cũ bị xóa | **Không dùng** cho dữ liệu cần giữ |
| **Named volume** | `pg_data:/var/lib/postgresql/data` | Giữ dữ liệu nếu volume được tái gắn đúng | **Lựa chọn mặc định hợp lý** cho Compose local |
| **Bind mount** | `./pg-data:/var/lib/postgresql/data` | Giữ trên host path nếu đúng nguồn/permission | Dùng khi có lý do kiểm soát dữ liệu từ host |
| **Anonymous volume** | `- /var/lib/postgresql/data` | Có thể tồn tại nhưng khó tái gắn ổn định qua `down`/`up` | Không ưu tiên cho state quan trọng |
| **tmpfs** | `tmpfs: ["/var/lib/postgresql/data"]` | Dữ liệu không bền qua vòng đời mount | **Không dùng** cho DB cần durability |

### 3.1. Named volume là gì?

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data: {}
~~~

`pg_data` ở vế trái là **khóa Compose volume**; `/var/lib/postgresql/data` là **đường dẫn trong container** mà PostgreSQL 17 sử dụng theo cấu hình mặc định của image.

Compose thường tạo volume thật theo tên project, chẳng hạn:

~~~text
database_init_lab_pg_data
~~~

khi project name là `database_init_lab`. Tuy nhiên tên thật còn phụ thuộc `name`/`-p`/`COMPOSE_PROJECT_NAME` hoặc `volumes.<key>.name`. Hãy kiểm tra `docker volume ls` và `.Mounts`, **đừng suy đoán tên rồi xóa nhầm volume**.

### 3.2. Bind mount có phù hợp không?

Ví dụ:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - type: bind
        source: ./local-pgdata
        target: /var/lib/postgresql/data
        bind:
          create_host_path: false
~~~

Bind mount lưu dữ liệu theo đường dẫn host và có thể phù hợp khi đội vận hành chủ động kiểm soát filesystem đó. Nhưng nó làm phát sinh trách nhiệm:

- Tạo source path trước, tránh vô tình tạo thư mục rỗng khi gõ nhầm.
- Đảm bảo UID/GID, quyền truy cập, SELinux/ACL và filesystem semantics phù hợp.
- Trên Docker Desktop macOS/Windows, file sharing qua VM có thể có độ trễ và ngữ nghĩa I/O khác Linux native; cơ sở dữ liệu có nhiều thao tác nhỏ, `fsync` và file locks nên được **đánh giá riêng**, thường ưu tiên named volume khi không cần host bind.
- Với remote Docker Engine, source path là phía Engine/daemon; đường dẫn trên laptop không tự động trở thành mount source của máy từ xa.

Không sửa thủ công các file trong PostgreSQL data directory khi database đang chạy. Nếu cần xuất dữ liệu, dùng công cụ backup/database interface, không chỉnh file trên đĩa như text.

### 3.3. Tại sao không để mặc định anonymous volume?

Một số official images có khai báo `VOLUME` trong Dockerfile. Nếu người dùng không tạo named volume rõ ràng cho đúng data directory, Docker có thể tạo **anonymous volume**. Dữ liệu không nhất thiết nằm trong lớp ghi container, nhưng khi container bị xóa rồi tạo mới, volume cũ có thể bị bỏ lại và **không tự gắn lại bằng một tên ổn định trong Compose project**.

Để có kết quả tái tạo được và dễ quan sát:

~~~yaml
volumes:
  - pg_data:/var/lib/postgresql/data
~~~

thường tốt hơn so với trông chờ một anonymous volume được Engine tạo ngầm.

### 3.4. Tmpfs không phải nơi lưu database bền vững

Tmpfs hữu ích cho file trung gian không cần giữ và cần hạn mức bộ nhớ rõ. Nhưng database cần tính bền vững sau sự cố/recreate. Mount data directory PostgreSQL trên tmpfs chỉ phù hợp **kịch bản test dùng một lần có chủ đích chấp nhận mất dữ liệu**, không phải cấu hình phát triển có state hoặc production.

Tmpfs cũng không đồng nghĩa dữ liệu luôn nằm hoàn toàn trong RAM, không thể swap, hoặc mặc nhiên được mã hóa. Không chọn tmpfs chỉ vì một benchmark ngắn có thời gian ghi thấp.

## 4. Đúng **đường dẫn data directory** quan trọng hơn tên volume

### 4.1. PostgreSQL 17 trong bài lab

Đối với image `postgres:17-alpine` và cấu hình mặc định đang dùng trong bài:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data
~~~

Đích mount `/var/lib/postgresql/data` trùng với vùng dữ liệu mà image kỳ vọng. Nếu bạn tự đặt `PGDATA`, cần kiểm tra vị trí thật:

~~~yaml
environment:
  PGDATA: /var/lib/postgresql/data/pgdata
volumes:
  - pg_data:/var/lib/postgresql/data
~~~

Cấu hình này minh họa một thư mục con `pgdata` **nằm trong volume**, có thể hữu ích khi cần kiểm soát đường dẫn; nhưng không tự thêm `PGDATA` nếu chưa cần, và không áp dụng cho mọi image/phiên bản.

### 4.2. Anti-pattern: gắn volume nhưng ứng dụng vẫn ghi bên ngoài

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/archive

volumes:
  pg_data: {}
~~~

Ở đây PostgreSQL không tự đổi data directory thành `/archive` chỉ vì có volume đó. Container có thể ghi dữ liệu vào `/var/lib/postgresql/data` thông qua một volume tự tạo hoặc nguồn khác, khiến bạn kiểm tra `pg_data` nhưng thấy rỗng.

Câu hỏi đúng là: **giá trị `PGDATA` và `.Mounts[].Destination` có tương ứng hay không?**

### 4.3. Không copy mù quáng mount path sang major version khác

Cách bố trí thư mục mặc định của Docker Official Image có thể thay đổi giữa các major version, đáng chú ý ở các bản PostgreSQL mới. Trước khi đổi image sang major 18 hoặc khác, hãy đọc tài liệu image của phiên bản **cụ thể** về `PGDATA`, `VOLUME` và đường dẫn mount được khuyến nghị. Không dùng một snippet PostgreSQL 17 như hợp đồng vĩnh viễn cho mọi phiên bản.

### 4.4. Volume mount có thể che nội dung có sẵn trong image

Khi mount một volume lên một đường dẫn trong container, nội dung của nguồn mount trở thành nội dung nhìn thấy tại target; dữ liệu trong image tại cùng target có thể bị che. Với volume mới, Docker có cơ chế sao chép dữ liệu ban đầu ở một số trường hợp, nhưng không nên dựa vào cơ chế này để tạo database schema.

**Database initialization phải được kiểm chứng qua logs và truy vấn SQL**, không phải từ suy đoán volume tự copy một thư mục mặc định.

## 5. Image entrypoint và quá trình khởi tạo PostgreSQL lần đầu

Docker Official Image PostgreSQL có cơ chế nhận biến môi trường để tạo cluster/user/database khi **data directory chưa chứa cluster đã khởi tạo**.

Các biến thường gặp trong dòng image dùng cho bài:

| Biến | Vai trò ở lần init đầu | Giới hạn |
| --- | --- | --- |
| `POSTGRES_USER` | Tên database superuser ban đầu do entrypoint tạo | Không tự đổi owner/user trên cluster cũ |
| `POSTGRES_DB` | Database khởi tạo ban đầu | Không tự đổi tên database có sẵn |
| `POSTGRES_PASSWORD` | Mật khẩu ban đầu; nhạy cảm nếu đặt trực tiếp vào config | Không tự reset password của cluster đã có |
| `POSTGRES_PASSWORD_FILE` | Đường dẫn file chứa mật khẩu để entrypoint đọc | Cần file thật sự tồn tại và image hỗ trợ hậu tố `_FILE` |
| `PGDATA` | Thư mục dữ liệu PostgreSQL sẽ sử dụng | Phải nhất quán với volume mount và layout image |
| `POSTGRES_INITDB_ARGS` | Tham số bổ sung cho `initdb` trong lần init đầu | Không có tác dụng chạy lại `initdb` trên volume đã có cluster |

**Quan trọng:** những biến khởi tạo này chủ yếu có ý nghĩa khi entrypoint gặp **data directory chưa được khởi tạo**. Sửa chúng sau khi đã có cluster **không thay user/password/schema/database** của dữ liệu cũ.

### 5.1. Mô hình vòng đời lần đầu và những lần sau

~~~mermaid
flowchart TD
    S["Container PostgreSQL bắt đầu"] --> Q{"PGDATA đã chứa cluster?"}
    Q -->|"Chưa"| I["initdb + tạo user/database"]
    I --> SQL["Chạy các file /docker-entrypoint-initdb.d"]
    SQL --> P["Khởi động PostgreSQL chính"]
    Q -->|"Rồi"| SKIP["Bỏ qua first-run initialization"]
    SKIP --> P
    P --> R["Nhận kết nối trên cổng 5432"]
    R --> C["Dừng / recreate container"]
    C --> S
~~~

Một volume mới có thể cần initialization. Một volume cũ chứa database đã khởi tạo thì container mới phải **tái sử dụng** dữ liệu đó.

### 5.2. SQL và shell scripts trong `/docker-entrypoint-initdb.d`

Image PostgreSQL hỗ trợ thực thi một số loại file khởi tạo tại thư mục `/docker-entrypoint-initdb.d` trong lần khởi tạo cluster đầu tiên theo cơ chế entrypoint của image.

Ví dụ:

~~~yaml
volumes:
  - pg_data:/var/lib/postgresql/data
  - type: bind
    source: ./db/init
    target: /docker-entrypoint-initdb.d
    read_only: true
    bind:
      create_host_path: false
~~~

Đây là hai mount có vai trò **khác nhau**:

- `pg_data`: nơi lưu database cluster bền vững.
- `./db/init`: tập script dùng để **khởi tạo lần đầu**, không phải nơi chứa database data files.

Không mount `./db/init` chồng lên `/var/lib/postgresql/data`. Và không dùng init scripts làm công cụ migration mỗi khi deploy: chúng **không được thiết kế chạy lại trên cluster đã tồn tại**.

### 5.3. Initialization lỗi giữa chừng có thể để lại cluster chưa hoàn chỉnh

Nếu `initdb` đã tạo xong cấu trúc data directory nhưng một SQL script sau đó thất bại, lần khởi động tiếp theo có thể thấy cluster đã tồn tại và **không tự chạy lại các script còn thiếu**.

Quy trình xử lý:

1. Đọc log để tìm file và câu lệnh đầu tiên bị lỗi.
2. Kiểm tra trạng thái database/schema thực tế.
3. Nếu là môi trường test trống hoàn toàn và được phép xóa, reset volume theo quy trình có kiểm soát.
4. Nếu đã có dữ liệu, **không xóa volume**: sửa bằng migration/SQL được review và có backup/rollback.

Không tăng healthcheck retries để giải quyết lỗi SQL init có tính xác định.

## 6. Một service database Compose cần những trường nào?

Mẫu ngắn minh họa:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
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
      start_period: 15s

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Điều cần hiểu cho từng trường:

| Trường | Vai trò | Sai lầm thường gặp |
| --- | --- | --- |
| `image` | Chọn binary/entrypoint/version/variant | Dùng `latest` rồi thay major không kiểm soát |
| `restart` | Chính sách khởi động lại khi container thoát theo điều kiện | Coi restart loop là cách tự sửa mọi lỗi database |
| `environment` | Cấu hình entrypoint/tiến trình | Nghĩ `POSTGRES_PASSWORD_FILE` sẽ đổi password cluster cũ |
| `secrets` | Cấp file bí mật vào container | Nghĩ Docker Compose local có secret manager tập trung mặc định |
| `volumes` | Mount dữ liệu bền vững tại đúng target | Gắn volume sai đường dẫn hoặc xóa bằng `down -v` |
| `networks` | Đường giao tiếp nội bộ với app/client | Cho rằng `expose` là tường lửa |
| `healthcheck` | Phép thử sẵn sàng được lặp định kỳ | Nghĩ `pg_isready` chứng minh mọi SQL, auth và schema đều đúng |
| `ports` *(không có)* | Không publish DB qua host port | Thêm `5432:5432` dù app chỉ cần giao tiếp nội bộ |

Một database có thể chạy tốt mà **không cần `ports`**. Service khác cùng network dùng `db:5432`. Để quản trị từ host, cân nhắc đường truy cập an toàn riêng theo yêu cầu thay vì mặc định mở database cho mọi interface.

## 7. Thực hành có thể tái tạo: PostgreSQL + client test

Bài lab gồm:

- `db`: PostgreSQL 17 trên named volume, mật khẩu từ secret, healthcheck.
- `db-client`: container PostgreSQL client chạy **một lần** theo profile `test`, kết nối DB bằng Docker DNS.
- `db/init/001_schema.sql`: SQL tạo schema bảng và seed **chỉ khi volume chưa có cluster**.

Lab không publish cổng PostgreSQL ra host và không build image tùy chỉnh; tất cả file có thể tạo bằng editor rồi chạy Compose.

### 7.1. Cấu trúc thư mục

~~~text
database-init-lab/
├── compose.yaml
├── .gitignore
├── db/
│   └── init/
│       └── 001_schema.sql
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục với Bash/Zsh:

~~~bash
mkdir -p database-init-lab/db/init database-init-lab/secrets
cd database-init-lab
printf '%s' 'local-demo-only-change-me' > secrets/db_password.txt
~~~

Với PowerShell:

~~~powershell
New-Item -ItemType Directory -Force database-init-lab\db\init | Out-Null
New-Item -ItemType Directory -Force database-init-lab\secrets | Out-Null
Set-Location database-init-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-only-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Đây là mật khẩu **chỉ dành cho lab**. Trong môi trường thật, chọn secret đủ mạnh, quản lý vòng đời/quyền truy cập theo hệ thống phù hợp và không commit vào repository.

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
~~~

**Không cần tạo trước thư mục dữ liệu trên host** vì bài sử dụng named volume, không phải bind mount data directory.

### 7.2. File `db/init/001_schema.sql`

~~~sql
CREATE TABLE IF NOT EXISTS demo_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO demo_events (message)
VALUES ('seeded-on-first-init');
~~~

Script tạo bảng và chèn một marker ban đầu. Không coi `CREATE TABLE IF NOT EXISTS` là migration framework; nó không kiểm tra đầy đủ khác biệt schema hoặc version, và `INSERT` ở đây vẫn tạo một hàng mới **nếu người vận hành chạy lại SQL thủ công**.

Trong quy trình chuẩn của Docker Official Image, file `001_schema.sql` được đưa vào cơ chế first-run init. Khi cluster đã tồn tại, restart hoặc recreate container **không tự chạy lại SQL này**.

### 7.3. File `compose.yaml` đầy đủ

~~~yaml
name: database_init_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
      - type: bind
        source: ./db/init
        target: /docker-entrypoint-initdb.d
        read_only: true
        bind:
          create_host_path: false
    networks:
      - backend
    stop_grace_period: 30s
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U app -d appdb"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  db-client:
    profiles: ["test"]
    image: postgres:17-alpine
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -v ON_ERROR_STOP=1 \
          -c 'SELECT id, message FROM demo_events ORDER BY id;'
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGUSER: app
      PGDATABASE: appdb
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.4. Đọc cấu hình theo đường đi dữ liệu

~~~mermaid
flowchart LR
    C["db-client (profile test)"] -->|"PGHOST=db:5432"| D["db / postgres:17-alpine"]
    PASS["db_password file secret"] -->|"read as file"| D
    PASS -->|"read for client connection"| C
    INIT["./db/init/001_schema.sql"] -->|"read-only first-run scripts"| D
    D -->|"data files"| V[("pg_data named volume")]
~~~

Các ràng buộc quan trọng:

1. `db` không có profile, nên `docker compose up -d` tạo/chạy database.
2. `db-client` thuộc profile `test`, không chạy trong lần `up -d` mặc định.
3. `pg_data` được mount vào **data directory PostgreSQL 17**.
4. `./db/init` được mount **read-only** tại thư mục init scripts, không phải đường dẫn dữ liệu.
5. `db_password` được cấp cho service thật sự cần đọc; demo client có quyền đọc secret để kiểm thử kết nối có xác thực.
6. PostgreSQL không publish `5432` lên host; client kết nối bằng hostname Docker DNS `db` trên network `backend`.
7. `stop_grace_period: 30s` cho tiến trình database thêm khoảng thời gian dừng theo cấu hình; không thay backup/transaction design.
8. `pg_isready` kiểm tra listener và khả năng nhận kết nối, **không phải phép xác minh dữ liệu SQL hoặc password đúng**.

### 7.5. Vì sao dùng `$$` trong command của client?

Trong Compose:

~~~yaml
command:
  - |
    export PGPASSWORD="$$(cat /run/secrets/db_password)"
    psql -v ON_ERROR_STOP=1 -c 'SELECT 1;'
~~~

`$$` bảo vệ dấu `$` để Compose không nội suy nó như biến host; sau khi Compose xử lý, shell **bên trong client container** nhận `$(cat /run/secrets/db_password)` và đọc nội dung file secret.

Lệnh `psql` sử dụng biến `PGHOST`, `PGUSER`, `PGDATABASE`, `PGPORT` để kết nối tới DB. Biến `PGPASSWORD` được tạo trong tiến trình client test, không cần đưa giá trị bí mật vào Compose YAML.

`PGPASSWORD` là cơ chế tiện cho lab; trong vận hành thật, xem xét `PGPASSFILE`, secret provider và cách quản lý process environments theo chính sách an toàn. Không in giá trị mật khẩu hoặc cả environment vào log.

## 8. Khởi động và xác minh first-run initialization

### 8.1. Kiểm tra Docker context và Compose model

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

Kết quả `config --quiet` thành công cho biết cấu hình hợp lệ ở mức Compose, **chưa chứng minh** image chạy được, mount đúng hay SQL đã thực thi.

**Bảo mật:** `docker compose config` có thể in các giá trị môi trường hoặc cấu hình nhạy cảm nếu bạn đặt secret sai chỗ. Không đăng toàn bộ output lên CI logs công khai.

### 8.2. Khởi động database

~~~bash
docker compose up -d db
docker compose ps -a
docker compose logs --timestamps --tail=120 db
~~~

Lần đầu, logs thường cho thấy quá trình initdb và thực thi file dưới `/docker-entrypoint-initdb.d`; sau đó PostgreSQL chính được chạy.

Đừng kiểm tra SQL ngay lúc container vừa hiện `Up`: database có thể còn `starting`. Chờ trạng thái healthy bằng:

~~~bash
docker compose ps
~~~

hoặc, nếu phiên bản Compose plugin hỗ trợ:

~~~bash
docker compose up -d --wait db
~~~

Nếu database bị `unhealthy`, đọc log và kết quả healthcheck trước khi tăng `retries`. Lỗi SQL init, mật khẩu, quyền mount hoặc data format không tự biến mất chỉ vì chờ nhiều lần hơn.

### 8.3. Truy vấn SQL ngay trong container

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
~~~

Kết quả minh họa:

~~~text
 id |        message
----+----------------------
  1 | seeded-on-first-init
(1 row)
~~~

Lệnh này dùng Unix-domain socket/local connection bên trong container theo chính sách auth mặc định tương ứng của image/lab. Nếu bạn đã tùy chỉnh PostgreSQL authentication, cần cung cấp credential theo cách được phép.

Để kiểm tra cluster/database thực tế đang kết nối:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT current_database(), current_user, version();"
~~~

Không dùng mỗi `ps` hoặc `pg_isready` để kết luận bảng đã được tạo.

### 8.4. Chạy client độc lập để kiểm chứng Docker network và password

Sau khi database healthy:

~~~bash
docker compose run --rm --no-deps db-client
~~~

Kết quả kỳ vọng cũng có marker `seeded-on-first-init`. Ở đây:

- `db-client` là service được **chỉ định trực tiếp**, nên có thể được chạy mà không bật toàn bộ profile `test`.
- `--no-deps` nói rằng DB đã được khởi động và kiểm tra trước; không yêu cầu Compose khởi động lại phụ thuộc khi chạy client.
- `--rm` xóa container client dùng một lần; **không xóa `pg_data`**.
- Không cần publish DB port lên host để client gọi `db:5432`.

Nếu muốn để Compose tự xét dependency, có thể bỏ `--no-deps`; vẫn cần đọc trạng thái/health/logs để xác minh khi có lỗi.

## 9. Kiểm tra named volume và mount thật trên Engine

### 9.1. Tìm volume đúng

~~~bash
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=database_init_lab"
~~~

Tên volume thực của lab thường có dạng:

~~~text
database_init_lab_pg_data
~~~

Nếu dùng `-p` hoặc biến project name khác, tên có thể đổi. Hãy lấy **tên thật** trong output `docker volume ls`.

Inspect:

~~~bash
docker volume inspect database_init_lab_pg_data
docker volume inspect database_init_lab_pg_data --format '{{.Name}} {{.Driver}} {{.Mountpoint}}'
~~~

`Driver=local` thường là lựa chọn Docker-managed đơn giản. `Mountpoint` thuộc Docker Engine, có thể là đường dẫn **trong VM của Docker Desktop** hoặc trên remote daemon, không nhất thiết nằm trực tiếp trên host từ đó bạn gõ CLI.

### 9.2. Inspect container `db`

Lấy ID:

~~~bash
docker compose ps -q db
~~~

Thay `DB_CONTAINER_ID` bằng giá trị thật:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

Bạn cần thấy ít nhất:

| Mount | `Type` | `Destination` | Ý nghĩa |
| --- | --- | --- | --- |
| `pg_data` | `volume` | `/var/lib/postgresql/data` | Database cluster/data files |
| `./db/init` | `bind` | `/docker-entrypoint-initdb.d` | Init scripts read-only |

Secret mount có thể xuất hiện thêm tùy Engine/Compose; không coi số lượng mount đúng bằng hai là điều kiện bắt buộc.

### 9.3. Kết hợp nguồn và dữ liệu

Một phép xác minh đầy đủ là:

~~~text
docker compose config → expected mount target
                   │
                   ▼
docker compose ps -q db → container ID
                   │
                   ▼
docker container inspect ID → .Mounts
                   │
                   ▼
docker volume inspect actual name → driver / labels
                   │
                   ▼
psql SELECT marker → dữ liệu thực tế
~~~

Volume có tên hợp lệ không đủ chứng minh PostgreSQL đang **sử dụng** nó. Hãy đối chiếu `Destination` với data directory của image.

## 10. Tạo lại container: dữ liệu có còn không?

### 10.1. Ghi thêm một marker sau khi DB đã khởi tạo

~~~bash
docker compose exec -T db psql -U app -d appdb -c "INSERT INTO demo_events (message) VALUES ('written-before-recreate');"
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
~~~

Bây giờ kỳ vọng có **hai dòng**: marker do first-run init và marker ghi sau đó.

### 10.2. Ghi container ID trước khi thay

~~~bash
docker compose ps -q db
~~~

Bạn có thể lưu ID vào ghi chú. Với Bash/Zsh:

~~~bash
DB_BEFORE="$(docker compose ps -q db)"
printf "before=%s\n" "$DB_BEFORE"
~~~

PowerShell:

~~~powershell
$dbBefore = docker compose ps -q db
Write-Output "before=$dbBefore"
~~~

### 10.3. Tạo lại database container có chủ đích

~~~bash
docker compose up -d --force-recreate db
docker compose ps -a
docker compose logs --timestamps --tail=60 db
~~~

Chờ DB healthy, sau đó lấy ID mới:

~~~bash
docker compose ps -q db
~~~

Trong Bash:

~~~bash
DB_AFTER="$(docker compose ps -q db)"
test "$DB_BEFORE" != "$DB_AFTER" && echo "container recreated"
~~~

PowerShell:

~~~powershell
$dbAfter = docker compose ps -q db
Write-Output "container changed: $($dbBefore -ne $dbAfter)"
~~~

**ID mới khác ID cũ** là bằng chứng Compose đã thay container. Nhưng còn cần kiểm tra volume và nội dung.

### 10.4. Truy vấn marker sau recreate

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
docker compose run --rm --no-deps db-client
~~~

Kỳ vọng cả hai marker vẫn còn:

~~~text
seeded-on-first-init
written-before-recreate
~~~

Và logs của PostgreSQL **không thực hiện lại toàn bộ first-run initialization** vì data directory trên `pg_data` đã có cluster.

Không kết luận volume hỏng nếu kết quả khác dự kiến trước khi kiểm tra project name, nguồn volume, data directory và database đang kết nối.

### 10.5. Đối chiếu .Mounts sau recreate

~~~bash
docker compose ps -q db
docker volume inspect database_init_lab_pg_data --format '{{.Name}}'
~~~

Dùng ID mới để inspect `.Mounts`. Trước/sau phải cùng volume name và destination.

| Bằng chứng | Trước recreate | Sau recreate | Kỳ vọng |
| --- | --- | --- | --- |
| Container ID | ID A | ID B | **Khác** |
| Volume name | `..._pg_data` | `..._pg_data` | **Giống** |
| Destination | `/var/lib/postgresql/data` | `/var/lib/postgresql/data` | **Giống** |
| Init marker | Có | Có | **Giống** |
| Marker thêm sau init | Có | Có | **Giống** |
| DB readiness | Healthy trước test | Healthy trước query | Đạt |

Phép thử này chỉ kết luận **persistence trong cùng Docker Engine và cùng volume**, chưa chứng minh khả năng phục hồi dữ liệu sau hỏng host hoặc di chuyển sang máy khác.

## 11. `down`/`up` và rủi ro xóa volume

### 11.1. Dừng/xóa container nhưng giữ named volume

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=database_init_lab"
docker compose up -d db
docker compose ps
~~~

Theo mặc định, `docker compose down` xóa container và network do project quản lý nhưng **không xóa named volume** khai báo ở cấp `volumes`. Khi `up`, Compose tìm và gắn lại cùng nguồn nếu project/volume name không thay đổi.

Sau khi DB healthy, kiểm tra:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, message FROM demo_events ORDER BY id;"
~~~

### 11.2. `down -v` là thao tác phá hủy dữ liệu

~~~bash
docker compose down -v
~~~

Lệnh trên yêu cầu xóa các **named volumes được khai báo trong Compose** và anonymous volumes gắn vào container mà Compose quản lý, trong phạm vi tài nguyên có thể xóa; external volumes không bị Compose xóa theo cơ chế đó.

**Không chạy lệnh này trong bài kiểm tra persistence khi còn cần dữ liệu.** Chỉ dùng để reset **môi trường test dùng một lần** sau khi xác nhận đúng Docker context, project name, nguồn dữ liệu và chính sách cleanup.

Với PostgreSQL thực tế, hãy có backup/restore trước mọi thao tác hủy volume. Named volume không phải một cơ chế bảo vệ trước lệnh xóa ngoài ý muốn.

### 11.3. Đổi project name không nhất thiết là mất dữ liệu

Với project mặc định `database_init_lab`, volume có thể tên `database_init_lab_pg_data`.

Nếu chạy:

~~~bash
docker compose -p database_init_ci up -d db
~~~

Compose có thể tạo nguồn mới tên `database_init_ci_pg_data`. Database trông như lần init đầu. Nguồn cũ có thể vẫn nằm trên Engine.

Kiểm tra:

~~~bash
docker volume ls
docker volume inspect database_init_lab_pg_data
docker volume inspect database_init_ci_pg_data
~~~

**Không xóa volume cũ trước khi xác nhận dữ liệu thật sự ở đâu.** Nếu cần external/shared volume, hãy thiết kế ownership/lifecycle rõ thay vì tùy tiện dùng cùng volume cho nhiều project.

## 12. Kết nối database qua Compose network và port

### 12.1. Container-to-container dùng service name và container port

Trong lab, client gửi tới:

~~~text
host = db
port = 5432
~~~

Hostname `db` được Docker DNS giải quyết cho các container cùng user-defined network `backend`. Không dùng `localhost:5432` trong `db-client`: `localhost` tại đây là **chính db-client container**.

Tương tự, nếu sau này thêm service API:

~~~yaml
services:
  api:
    image: example/api:tested
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
~~~

Đoạn này chỉ minh họa **kết nối/biến môi trường**, image `example/api:tested` không phải image được cung cấp để chạy lab. Một ứng dụng thật phải có driver và logic retry/health phù hợp.

### 12.2. Database không cần publish port cho các service cùng mạng

Lệnh:

~~~yaml
ports:
  - "5432:5432"
~~~

publish một cổng từ container ra host với phạm vi bind tùy cấu hình Engine. **Không cần** khi chỉ có API/client bên trong backend network kết nối database.

Nếu cần quản trị từ **chính host** trên một lab riêng, có thể dùng:

~~~yaml
ports:
  - "127.0.0.1:5433:5432"
~~~

Host dùng `127.0.0.1:5433`, còn container khác cùng backend vẫn dùng `db:5432`. Loopback binding giới hạn phạm vi publish tương đối so với mọi interface nhưng **không phải authentication**; các tiến trình khác trên host vẫn có thể kết nối, và cấu hình Docker/network cụ thể cần được kiểm tra.

### 12.3. `expose` không phải firewall

~~~yaml
expose:
  - "5432"
~~~

`expose` chủ yếu mô tả cổng dự kiến phục vụ nội bộ; không thay thế việc app thực sự lắng nghe, không lọc peer cùng network và không publish lên host. Thêm hay xóa `expose` không phải phương án để bảo vệ database khỏi một container không tin cậy đã được gắn cùng network.

Để giảm bề mặt truy cập, chỉ nối DB với service cần dùng, không publish host port khi không cần, và vẫn cấu hình authentication/authorization thích hợp.

## 13. Healthcheck, depends_on và thời điểm DB sẵn sàng

### 13.1. `pg_isready` kiểm tra những gì?

Healthcheck ví dụ:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 20s
~~~

Nó kiểm tra **PostgreSQL server có đang chấp nhận kết nối theo phép thử `pg_isready`**. Một lần trả thành công **không chứng minh** rằng:

- Mật khẩu của ứng dụng là đúng.
- User có đủ quyền tạo/ghi bảng.
- Schema/migration đã hoàn tất.
- Các dữ liệu seed cần thiết đã có.
- API có thể thực hiện giao dịch nghiệp vụ end-to-end.

Vì vậy lab vẫn cần `psql SELECT` để kiểm tra dữ liệu và `db-client` để xác minh kết nối từ container khác bằng mật khẩu file secret.

### 13.2. `depends_on.condition: service_healthy` không phải reconnect logic

Khai báo:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

giúp Compose chờ DB healthy **trong giai đoạn khởi tạo dependent service** theo hỗ trợ của Compose.

Sau đó, nếu DB restart hoặc network bị gián đoạn, ứng dụng cần tự xử lý kết nối lỗi, timeout, reconnect, transaction retry và idempotency. `depends_on` không tự truyền lại các request SQL đã thất bại.

### 13.3. Không “sửa” database khởi tạo lỗi bằng tăng retry vô hạn

Nếu `pg_isready` thất bại liên tục, xem:

~~~bash
docker compose logs --timestamps --tail=150 db
docker compose ps -a
~~~

Lỗi do SQL sai, quyền data directory, disk full hoặc database files không tương thích sẽ không tự hết chỉ vì tăng `retries: 10` lên 100.

Ngược lại, nếu initialization hợp lệ thật sự tốn nhiều thời gian trên CI, hãy đo rồi điều chỉnh `start_period`/`timeout` hợp lý, có deadline test và cảnh báo khi khởi động vượt ngưỡng.

## 14. Những bẫy image, volume và quyền file

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| PostgreSQL initdb mỗi lần chạy | Volume không được gắn lại đúng, project name thay, data path sai | Inspect volume Name/Destination và `PGDATA` |
| `database files are incompatible with server` | Đổi major version image khi tái dùng cluster cũ | Khôi phục image đúng version; lên kế hoạch migration/upgrade |
| `Permission denied` trên PGDATA | UID/GID, bind mount, ACL/SELinux hoặc read-only | Inspect `.Mounts`, user, quyền nguồn và policy host |
| `initdb: directory exists but is not empty` | Mount path có file lạ hoặc cấu trúc PGDATA không hợp lệ | Kiểm tra nội dung/PGDATA; không xóa dữ liệu chưa backup |
| `password authentication failed` | Password/role sai; volume cũ giữ credential ban đầu | Kiểm tra kết nối/auth, reset bằng SQL được phép |
| Đổi `POSTGRES_PASSWORD_FILE` nhưng password DB không đổi | Biến init không áp dụng lại trên cluster đã tồn tại | Dùng `ALTER ROLE` theo quy trình bảo mật |
| Thêm `002_more.sql` nhưng bảng không có | Init scripts chỉ chạy khi cluster khởi tạo lần đầu | Chạy migration được quản lý |
| DB unhealthy dù logs cho thấy server chạy | Healthcheck sai host/user/db/timeout, init chưa xong | Inspect `.State.Health.Log`, kiểm tra probe thực |
| Docker báo port already allocated | Có container/process khác publish cùng host port | Không publish DB nếu không cần; chọn cổng host khác |
| `db-client` không phân giải `db` | Sai network, project/target service, Docker DNS | `docker compose config`, inspect Networks |
| `db-client` mở TCP được nhưng query lỗi | Auth/schema/permission không đúng | `psql` với user/db thực, đọc lỗi cụ thể |
| Mở `docker volume inspect` thấy mountpoint lạ | Docker Desktop VM/remote daemon | Xem đúng Docker context, không chỉnh file DB trực tiếp |
| `docker volume ls` còn nhưng DB trống | Gắn nhầm volume hoặc database/schema | Đối chiếu `.Mounts`, `current_database()`, query marker |
| Container dừng sau `down` nhưng data còn | `down` mặc định giữ named volume | `docker volume ls` rồi `up` |
| Data mất sau `down -v` | Đã yêu cầu xóa volume thuộc project | Restore từ backup nếu có; cải thiện cleanup policy |
| Postgres data trên bind mount rất chậm ở Desktop | File sharing qua VM, nhiều small-file I/O/fsync | Cân nhắc named volume; benchmark workload thật |
| CI job mới thấy DB trống | Runner mới/ephemeral Engine, volume/project riêng | Seed data theo job; không dựa vào state từ runner cũ |
| `restart: always` tạo vòng lỗi liên tục | Root cause không được sửa; entrypoint cứ thất bại | Đọc log/ExitCode trước khi đổi restart policy |

### 14.1. Chuỗi điều tra trước khi kết luận dữ liệu bị mất

~~~text
1. Docker context / Engine đúng chưa?
                  │
                  ▼
2. Project name thực tế là gì?
                  │
                  ▼
3. Image tag/major version có đổi không?
                  │
                  ▼
4. docker compose config: volume target và PGDATA?
                  │
                  ▼
5. docker volume ls/inspect: nguồn thật là volume nào?
                  │
                  ▼
6. docker container inspect .Mounts: DB đang dùng nguồn nào?
                  │
                  ▼
7. docker compose logs: init mới hay dùng cluster cũ?
                  │
                  ▼
8. psql SELECT: đúng database/user/schema/marker chưa?
                  │
                  ▼
9. Mới quyết định phục hồi, migration hoặc sửa mount
~~~

Không xóa volume “trông cũ” ngay khi thấy database trống: nó có thể chứa **chính dữ liệu cũ mà bạn đang tìm**.

### 14.2. Cách đọc một số metadata

~~~bash
docker compose ps -q db
docker volume ls
docker volume inspect database_init_lab_pg_data
~~~

Lấy container ID thực tế rồi:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
docker container inspect DB_CONTAINER_ID --format '{{json .State.Health}}'
docker container inspect DB_CONTAINER_ID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restartCount={{.RestartCount}}'
~~~

- `.Mounts` cho thấy `Type`, `Name`, `Source`, `Destination`, `RW`.
- `.State.Health` cho thấy kết quả probes nếu image/service có healthcheck.
- `ExitCode`/`OOMKilled`/`RestartCount` giúp phân biệt crash, OOM và healthcheck failure, nhưng một giá trị riêng lẻ không đủ chứng minh nguyên nhân.

## 15. Backup, migration và khả năng tái tạo dữ liệu

### 15.1. Named volume **không phải backup**

Volume giữ dữ liệu qua vòng đời container thông thường, nhưng không tự ngăn:

- Xóa dữ liệu bằng SQL hợp lệ nhưng nhầm đối tượng.
- Xóa nhầm volume, hỏng filesystem/host hoặc malware.
- Lỗi migration/upgrade phá schema/data.
- Mất Docker Engine/VM hoặc runner ephemeral.
- Cấp quyền sai làm dữ liệu bị đọc/sửa trái phép.

Muốn bảo vệ dữ liệu, cần backup được lưu **ngoài failure domain của volume**, kiểm thử restore và có kế hoạch nâng cấp.

### 15.2. Backup logical PostgreSQL

Ví dụ tạo dump **không chứa mật khẩu** bằng kết nối local trong lab:

~~~bash
docker compose exec -T db pg_dump -U app -d appdb -Fc > appdb.dump
~~~

Lệnh này chạy trong **Bash/Zsh/PowerShell trên host** để redirect dữ liệu nhị phân ra file `appdb.dump` trên host. `-T` tắt pseudo-TTY, phù hợp cho binary dump. Đặt file dump ngoài repo công khai và quản lý như dữ liệu nhạy cảm; dump có thể chứa thông tin cá nhân/bí mật của ứng dụng.

**Không** dùng cách sau làm backup an toàn của database đang chạy:

~~~bash
# KHÔNG NÊN: copy trực tiếp thư mục data đang ghi và coi là backup nhất quán
cp -r /var/lib/postgresql/data ./backup
~~~

Đường dẫn trong ví dụ này thuộc container/Engine, và việc copy thô khi DB đang hoạt động có thể tạo bản sao không nhất quán. Dùng `pg_dump`/`pg_restore`, công cụ backup vật lý có hỗ trợ hoặc chiến lược do database vendor khuyến nghị.

### 15.3. Backup chỉ có giá trị khi đã thử restore

Quy trình phù hợp:

1. Lưu backup với quyền truy cập và mã hóa phù hợp.
2. Kiểm tra file backup được tạo thành công và không rỗng.
3. Restore vào **database/project cô lập**, không ghi đè database đang dùng.
4. Chạy SQL kiểm chứng số hàng/schema, và integration test ứng dụng.
5. Ghi nhận thời gian phục hồi, khả năng mất dữ liệu, phiên bản PostgreSQL và các extensions đi kèm.

Đối với một hệ thống quan trọng, cần thêm lịch backup, retention, monitoring, RPO/RTO, replication hoặc WAL archiving phù hợp. Những việc đó nằm ngoài khả năng tự động của `volumes` trong Compose.

### 15.4. Init scripts khác migration

| Nhu cầu | Cách xử lý phù hợp |
| --- | --- |
| Tạo schema và seed **lần đầu** cho DB trống | `/docker-entrypoint-initdb.d` |
| Thêm cột/index/schema sau khi hệ thống đã chạy | Migration có phiên bản, thứ tự và rollback plan |
| Thay mật khẩu của user hiện có | `ALTER ROLE`/quy trình rotation được phê duyệt |
| Nâng PostgreSQL major version | Quy trình nâng cấp được hỗ trợ, backup/restore, validation |
| Tái tạo dữ liệu test ở CI | Seed và teardown theo job/project cô lập |
| Khôi phục sau hỏng dữ liệu | Backup + restore đã kiểm chứng, không chỉ recreate container |

Không trộn migration liên tục vào first-run init scripts rồi kỳ vọng mỗi lần `docker compose up` sẽ chạy lại.

## 16. Thiết kế cho CI và kiểm thử tích hợp

### 16.1. CI cần database độc lập và có điểm bắt đầu xác định

Một pipeline đáng tin cậy có thể:

1. Chọn Compose project name **riêng cho job**.
2. Cấp secret qua CI secret provider/file với quyền phù hợp.
3. Khởi động database và chờ healthy trong deadline.
4. Chạy init/seed từ image hoặc một migration job có kiểm soát.
5. Chạy smoke test/SQL integration test và kiểm tra exit code.
6. Thu logs/health/metadata khi lỗi mà không lộ secret.
7. Dọn container/network/volume test theo chính sách và chỉ khi dữ liệu thật sự dùng một lần.

Ví dụ project name riêng:

~~~bash
docker compose -p database_ci_42 config --quiet
docker compose -p database_ci_42 up -d --wait db
docker compose -p database_ci_42 run --rm --no-deps db-client
docker compose -p database_ci_42 down
~~~

`--wait` yêu cầu Compose plugin có hỗ trợ. Nếu không, thay bằng polling `docker compose ps` và test `psql` trong một khoảng thời gian giới hạn.

**Dùng nhất quán `-p database_ci_42` cho tất cả lệnh của cùng job.** Nếu lệnh `down` thiếu `-p`, nó có thể thao tác lên project khác.

### 16.2. CI có nên giữ volume giữa hai job?

Thường **không**: runner ephemeral, job name khác nhau hoặc isolation policy khiến volume cũ không được dùng lại. Nếu test cần dữ liệu cố định, hãy khởi tạo dữ liệu bằng SQL/fixtures theo job và xác minh sau khi start.

Tránh dùng một global volume name cố định cho nhiều job đồng thời, vì hai database processes cùng ghi vào một data directory **không phải replication** và có nguy cơ phá dữ liệu.

### 16.3. Chạy test từ container cùng network

Nếu CI chỉ cần kết nối DB để chạy integration tests, không cần:

~~~yaml
ports:
  - "5432:5432"
~~~

Client test như `db-client` nằm cùng backend network, dùng `db:5432` và có secret phù hợp. Điều này giảm xung đột host port giữa các job và giảm bề mặt truy cập.

### 16.4. Cẩn trọng với cleanup

Trên runner dùng một lần có project name tách biệt, pipeline có thể có bước xóa volume test có chủ đích. Nhưng **không copy một lệnh `down -v` từ CI sang môi trường dev hoặc production** khi chưa xác nhận đúng Docker context, project name và ownership của dữ liệu.

Khi job thất bại, đặt bước thu thập logs/artifacts và cleanup trong khối `finally`/`always` của pipeline, vì script dừng khi lệnh test trả non-zero có thể bỏ qua các lệnh dọn ở cuối.

## 17. Checklist trước khi dùng database Compose trong dự án

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Image lấy từ đâu? | Nguồn đáng tin và tài liệu hỗ trợ rõ |
| Major version có phù hợp app/extension? | Compatibility matrix/test |
| Tag/digest có được kiểm soát? | Pin và kế hoạch cập nhật bản vá |
| Image có hỗ trợ platform của runner? | Manifest và thử chạy trên kiến trúc mục tiêu |
| Data directory thực là gì? | Tài liệu image, `PGDATA` và mount target |
| Mount là named volume hay bind? | `services.db.volumes` và `.Mounts` |
| Nếu dùng bind, quyền/file sharing phù hợp? | UID/GID, ACL/SELinux, I/O validation |
| Volume name có ổn định? | Project name, volume key, `docker volume inspect` |
| Dữ liệu có được giữ khi recreate? | Container ID đổi, volume name và SQL marker giữ |
| Secret file có được cấp đúng? | `POSTGRES_PASSWORD_FILE` và quyền file |
| Có lộ password trong YAML/log không? | Không |
| Database có host port không cần thiết? | Không publish nếu chỉ giao tiếp nội bộ |
| Các service ở đúng network? | Client gọi `db:5432` từ cùng backend |
| Healthcheck có đúng và đủ thời gian? | `pg_isready`, logs, readiness test |
| Init script có được chạy ở first run? | Logs và SQL marker |
| Sau first run có migration strategy? | Không dựa vào init script chạy lại |
| `down -v` có bị dùng vô tình? | Cleanup policy kiểm soát |
| Major upgrade có kế hoạch dữ liệu? | Backup/migration/rollback |
| Có backup ngoài Docker volume? | File/backup storage và restore test |
| CI có tách project và dữ liệu? | Project name theo job, seed/cleanup rõ |
| Có truy vấn SQL end-to-end? | Không chỉ dựa vào healthy state |

Checklist bao quát đúng phạm vi `DEVOPS_DOCKER_COMPOSE`: cấu hình service, network, volume, môi trường, healthcheck và secrets, đồng thời đảm bảo một stack phát triển/kiểm thử tích hợp có thể tái tạo và chẩn đoán được.

## 18. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Chọn image.** Vì sao `postgres:17-alpine` phù hợp cho bài lab nhưng không nhất thiết là lựa chọn đúng cho production có native extension? Cần kiểm tra những gì trước khi quyết định dùng Alpine/Debian-based variant?

**Bài 2 — Image tag.** Khác biệt giữa `postgres:17-alpine` và image được pin bằng digest đã xác minh là gì? Vì sao `latest` có thể nguy hiểm cho database có state?

**Bài 3 — Mount đúng target.** Với PostgreSQL 17 trong lab, vì sao `pg_data:/var/lib/postgresql/data` đúng mục tiêu hơn `pg_data:/archive`? Bạn sẽ dùng lệnh nào xác nhận container đang mount đúng?

**Bài 4 — Vòng đời.** Named volume, anonymous volume, bind mount và tmpfs khác nhau ra sao khi chạy `up --force-recreate` và `down`/`up`? Loại nào nên ưu tiên cho DB cần giữ dữ liệu?

**Bài 5 — First-run init.** Mô tả chuỗi `initdb`, tạo user/database và thực thi `/docker-entrypoint-initdb.d`. Vì sao một file `002_new_table.sql` được thêm vào sau khi cluster đã tồn tại không tự được chạy?

**Bài 6 — Secrets.** `POSTGRES_PASSWORD_FILE` giúp tách mật khẩu ra khỏi YAML như thế nào? Vì sao sửa file mật khẩu sau khi DB đã được khởi tạo **không tự đổi mật khẩu role hiện có**?

**Bài 7 — Healthcheck.** `pg_isready` chứng minh điều gì và không chứng minh điều gì? Tại sao cần thêm phép thử đăng nhập/`SELECT` trước khi kết luận API sẽ chạy đúng?

**Bài 8 — Thực hành lab.** Tạo các file ở mục 7, chạy `docker compose up -d db`, đọc logs khởi tạo, sau đó truy vấn bảng `demo_events` từ trong container và từ `db-client`.

**Bài 9 — Recreate.** Ghi marker `written-before-recreate`, lưu container ID, chạy `up --force-recreate db`, kiểm tra ID khác và query hai marker còn nguyên. Những bằng chứng nào cho thấy volume cũ được gắn lại?

**Bài 10 — `down` so với `down -v`.** Lệnh nào giữ named volume theo mặc định? Lệnh nào có thể xóa dữ liệu? Vì sao không nên chạy `down -v` để “sửa” một database không đọc được?

**Bài 11 — Project name.** Trước đó dùng project `database_init_lab`, sau chuyển sang `-p database_ci_42` và thấy DB trống. Hãy mô tả cách kiểm tra xem volume cũ có còn không và vì sao đây chưa đủ để kết luận mất dữ liệu.

**Bài 12 — Network.** Vì sao `db-client` kết nối tới `db:5432` thay vì `127.0.0.1:5432`? Khi nào mới cần publish host port, và giới hạn của loopback binding là gì?

**Bài 13 — Quyền file.** PostgreSQL báo `Permission denied` ở data directory. Bạn sẽ kiểm tra mount type, source path, UID/GID, SELinux/ACL và bind-mount performance theo thứ tự nào? Vì sao `chmod -R 777` không phải giải pháp chuẩn?

**Bài 14 — Major upgrade.** DB cũ đang dùng data files của PostgreSQL 17, một người đổi tag lên major mới rồi chạy `up -d`. Rủi ro là gì? Nêu các bước backup/migration/restore/validation cần có trước thay đổi.

**Bài 15 — Backup.** Một nhóm nói “có named volume là đủ an toàn, không cần backup”. Hãy nêu ít nhất bốn sự cố mà named volume không ngăn được và cách kiểm thử restore.

**Bài 16 — CI.** Thiết kế workflow gồm project name riêng, secret cấp tạm, start/wait DB, seed/migrate, SQL integration test có exit code và cleanup. Vì sao không nên dùng chung một data volume cho hai job PostgreSQL đồng thời?

**Bài 17 — Thay đổi init SQL.** Sau first-run, bạn đổi `001_schema.sql` để thêm cột. Tại sao recreate container không làm bảng tự đổi? Viết kế hoạch migration phù hợp cho database đã có dữ liệu.

**Bài 18 — Điều tra sự cố.** Sau deploy, PostgreSQL “trông như DB mới”. Lập luồng điều tra gồm Docker context, Compose project name, image major version, `PGDATA`, `.Mounts`, volume inspect, logs và SQL marker, không làm mất nguồn dữ liệu cũ.

**Tiêu chí hoàn thành:** Bạn chọn image đúng phạm vi, khai báo `pg_data` gắn **đúng data directory**, cấp secret và network hợp lý, có healthcheck, chứng minh first-run init bằng SQL, và xác nhận dữ liệu còn sau khi container mới được tạo. Bạn cũng phân biệt được persistence với backup/migration và biết tránh các thao tác phá hủy volume ngoài ý muốn.

## Kết luận

Khai báo database trong Docker Compose không chỉ là chọn `image: postgres:...` rồi chạy `up`. Một service đáng tin cậy phải **chọn image/major version phù hợp**, **gắn named volume vào đúng data directory của image**, **cấp credential qua cơ chế bí mật**, hạn chế network/host ports, có healthcheck và phép thử SQL end-to-end. Cơ chế first-run initialization của PostgreSQL chỉ dùng để tạo cluster/schema ban đầu khi data directory chưa có dữ liệu; restart hoặc recreate với cùng named volume **không tự chạy lại init scripts**, cũng không tự áp dụng mật khẩu/major upgrade mới. Hãy chứng minh bằng **container ID, mount metadata, logs và SQL marker** rằng dữ liệu được giữ, đồng thời duy trì backup/restore, migration và cleanup có kiểm soát. Đó là nền tảng để dựng stack phát triển hoặc kiểm thử tích hợp nhiều container có thể tái tạo mà vẫn bảo vệ trạng thái database.
