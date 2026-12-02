# Khai báo named volume và gắn vào đúng đường dẫn dữ liệu

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích tại sao filesystem của container không phải vị trí phù hợp để lưu dữ liệu cần giữ lâu dài và vai trò của **named volume** trong Docker Compose.
- Khai báo named volume ở cấp cao nhất của YAML rồi gắn vào **đúng đường dẫn dữ liệu trong container** bằng cú pháp ngắn và dài.
- Phân biệt named volume, bind mount và anonymous volume; nhận biết đâu là **nguồn lưu trữ** và đâu là **đường dẫn đích bên trong container**.
- Xác định thư mục lưu dữ liệu theo **image, phiên bản image và cấu hình thực tế** của PostgreSQL, Redis và ứng dụng riêng; tránh suy đoán đường dẫn.
- Kiểm tra mount bằng `docker compose config`, `docker compose ps`, `docker inspect` và bài thử ghi/đọc dữ liệu.
- Dự đoán kết quả khi chạy `up`, `stop`, `restart`, `down`, `down -v` hoặc tái tạo container; phòng mất dữ liệu do đổi project name, volume name và mount path.
- Áp dụng quy trình kiểm tra, sao lưu và khôi phục hợp lý trước khi cập nhật image, thay đổi cấu hình database hoặc dọn stack.

Bài thuộc chương **Volume và dữ liệu** của module **DEVOPS_DOCKER_COMPOSE**. Trong module này, Docker Compose dùng để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố. Named volume giúp tách vòng đời **dữ liệu** khỏi vòng đời **container**, nhưng nó chỉ bảo vệ dữ liệu nếu được gắn **đúng thư mục ứng dụng thực sự sử dụng**.

## 1. Tại sao container cần volume?

Khi Docker tạo container từ image, container có một lớp filesystem có thể ghi. Nếu ứng dụng lưu file trong lớp này, file thường còn trong lúc **chính container ấy** tồn tại và qua thao tác `stop`/`start`. Tuy nhiên khi container bị **xóa và tạo lại**, lớp ghi gắn với container cũ không còn là nguồn dữ liệu của container mới.

Ví dụ một service database ghi dữ liệu vào thư mục `/var/lib/postgresql/data`. Nếu bạn không cấu hình nơi lưu bền vững phù hợp, việc Compose recreate service có thể tạo một database trống hoặc làm dữ liệu cũ không còn truy cập được như trước.

Docker volume giải quyết nhu cầu này bằng cách gắn một vùng lưu trữ có vòng đời riêng vào một đường dẫn trong container:

```text
Docker daemon host / volume storage
       |
       | named volume: project_db_data
       |
       v
+------------------------------------------+
| Container db                             |
|                                          |
| /var/lib/postgresql/data  <── volume     |
|           ^                              |
|           | PostgreSQL ghi dữ liệu vào   |
+------------------------------------------+

Container bị thay mới ──> volume vẫn có thể được gắn lại.
```

**Ba khái niệm quan trọng:**

1. **Volume source**: tài nguyên lưu trữ bên ngoài lớp ghi của container, ví dụ named volume `db_data` do Compose quản lý.
2. **Mount target**: đường dẫn **bên trong container** mà ứng dụng ghi/đọc dữ liệu, ví dụ `/var/lib/postgresql/data`.
3. **Mount mapping**: kết nối volume source với mount target. Việc mapping thành công **không tự chứng minh** ứng dụng thực sự dùng đúng đường dẫn đó.

Vì vậy, mục tiêu không chỉ là “có khai báo volume trong YAML”. Bạn phải biết **ứng dụng ghi ở đâu** và xác minh file/dữ liệu thật sự nằm trong volume đã gắn.

## 2. Phân biệt named volume, bind mount và anonymous volume

| Kiểu lưu trữ | Cú pháp Compose điển hình | Vùng lưu trữ được xác định bởi | Khi phù hợp |
| --- | --- | --- | --- |
| **Named volume** | `db_data:/var/lib/postgresql/data` | Tên volume do Docker quản lý; thường gắn với project Compose. | Database, Redis có persistence, dữ liệu cần giữ khi container recreate. |
| **Bind mount** | `./src:/app/src` | Đường dẫn cụ thể trên máy **chạy Docker daemon**. | Mã nguồn phát triển, file cấu hình có chủ đích, chia sẻ file với host. |
| **Anonymous volume** | `/var/lib/postgresql/data` | Volume Docker tự cấp tên ngẫu nhiên, không đặt tên trong Compose. | Dữ liệu tạm hoặc trường hợp image/ứng dụng chủ ý dùng volume ẩn danh. |

Dù đều là mount, ba loại có khác biệt lớn.

### 2.1. Named volume

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

`db_data` ở **bên trái** dấu `:` là tên **logic** của volume trong Compose; `/var/lib/postgresql/data` ở **bên phải** là thư mục **bên trong container db**. Docker thường lưu named volume trong vùng do daemon quản lý, không phải thư mục `./db_data` cạnh YAML.

Named volume thường dễ di chuyển giữa những lần tạo lại container **trên cùng daemon**, nhưng không tự động được sao lưu, mã hóa hoặc đồng bộ sang daemon khác.

### 2.2. Bind mount

Ví dụ:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

`./site` là đường dẫn trên host, được Compose resolve theo quy tắc đường dẫn của project và các file `-f`; `/usr/share/nginx/html` là đường dẫn trong container. Với bind mount, bạn có thể sửa file trong `./site` và ứng dụng có thể nhìn thấy ngay. Việc sửa có được phản ánh ra HTTP hay không còn tùy cache và hành vi ứng dụng.

**Không nhầm:** `db_data:/data` là named volume; `./db_data:/data` là bind mount. Chỉ thêm `./` đã chuyển ý nghĩa bên trái từ **volume name** sang **host path**.

### 2.3. Anonymous volume

Ví dụ:

```yaml
services:
  app:
    image: some-image
    volumes:
      - /var/lib/app/data
```

Chỉ định mỗi target như trên khiến Docker dùng một anonymous volume. Anonymous volume vẫn có thể chứa dữ liệu; “anonymous” **không** có nghĩa file tự động biến mất ngay khi container dừng. Nhưng vì thiếu tên ổn định để quản lý, việc tái gắn, sao lưu và dọn dẹp dễ nhầm hơn named volume. Với database cần dữ liệu bền vững, ưu tiên named volume được đặt tên tường minh.

Tùy chọn `docker compose up -V` / `--renew-anon-volumes` ảnh hưởng cách Compose tái sử dụng anonymous volumes khi recreate; nó không phải thao tác thay tên named volume đã khai báo.

## 3. Khai báo named volume đúng hai cấp

Cú pháp tối thiểu gồm **hai nơi**: một nơi gắn volume vào service và một nơi định nghĩa volume trong top-level `volumes`.

```yaml
name: volume-example

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Giải thích từng dòng:

- `services.cache.volumes`: service `cache` được mount volume tại `/data`.
- `cache_data:/data`: bên trái là tên volume logic, bên phải là đường dẫn trong Redis container.
- `volumes.cache_data` ở **cấp cao nhất**: Compose biết phải quản lý tài nguyên volume tên `cache_data`.
- `redis:7-alpine`: image Redis 7, có thư mục dữ liệu `/data`.
- `--appendonly yes`: Redis bật AOF để ghi dữ liệu bền vững, làm lab dễ chứng minh dữ liệu còn sau khi thay container.

### 3.1. Sơ đồ cấp YAML

```text
compose.yaml
|
+-- services:
|   +-- cache:
|       +-- image: redis:7-alpine
|       +-- volumes:                     <-- GẮN vào container
|           +-- cache_data:/data
|
+-- volumes:                               <-- KHAI BÁO nguồn
    +-- cache_data:
```

**Hai lỗi khác nhau:**

- Chỉ viết top-level `volumes: cache_data:` mà **không có** `services.cache.volumes`: volume được khai báo nhưng **không gắn vào service**; dữ liệu Redis sẽ không được bảo vệ bởi khai báo đó.
- Chỉ viết `services.cache.volumes: ["cache_data:/data"]` nhưng quên top-level `volumes.cache_data`: mô hình Compose có thể bị từ chối vì **named volume không được khai báo**.

Những mount dạng bind có source là đường dẫn host (ví dụ `./src:/app/src`) không cần khai báo trong top-level `volumes`. Đừng tạo top-level volume cho source bind path.

### 3.2. Cú pháp ngắn và cú pháp dài

**Dạng ngắn:**

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

**Dạng dài tương đương về ý nghĩa mount chính:**

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - type: volume
        source: cache_data
        target: /data

volumes:
  cache_data:
```

| Thuộc tính dạng dài | Ý nghĩa |
| --- | --- |
| `type: volume` | Chọn loại Docker volume, không phải bind mount. |
| `source: cache_data` | Tên logic ở top-level `volumes`. |
| `target: /data` | Đường dẫn **trong container**. |
| `read_only: true` | Mount chỉ đọc. Chỉ phù hợp khi ứng dụng không cần ghi vào dữ liệu đó. |
| `volume.nocopy: true` | Không sao chép nội dung có sẵn ở mount target trong image vào một volume trống khi gắn lần đầu. |

Ví dụ volume read-only dùng để chia sẻ dữ liệu đã tạo với một service chỉ đọc:

```yaml
services:
  writer:
    image: busybox:stable
    command: ["sh", "-c", "mkdir -p /data && echo example > /data/message.txt"]
    volumes:
      - shared_data:/data

  reader:
    image: busybox:stable
    command: ["cat", "/data/message.txt"]
    volumes:
      - type: volume
        source: shared_data
        target: /data
        read_only: true

volumes:
  shared_data:
```

Ví dụ này chỉ minh họa quyền mount. Muốn `reader` chạy sau khi `writer` đã tạo file, phải điều phối thứ tự chạy hoặc dùng bài kiểm tra riêng; chỉ khai báo chung volume **không tự đồng bộ thời điểm dữ liệu được ghi**. Các container cùng ghi vào một named volume cũng không tự có cơ chế khóa, đồng bộ hay tính nhất quán ở cấp ứng dụng.

## 4. Chọn **đúng đường dẫn dữ liệu** theo image

Một named volume gắn đúng cú pháp nhưng **sai target** vẫn có thể gây mất trạng thái khi tạo lại container.

Giả sử Redis đang ghi AOF vào `/data`, nhưng bạn khai báo:

```yaml
# SAI cho Redis 7 theo cấu hình này:
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/backup

volumes:
  cache_data:
```

Compose có thể tạo và mount volume `cache_data` ở `/backup` bình thường, nhưng Redis vẫn ghi dữ liệu vào `/data`. Dữ liệu trong `/data` không nằm trong **volume bạn vừa gắn tại `/backup`**. Sau khi container cũ bị xóa hoặc recreate, bạn có thể thấy Redis trống và tưởng Docker đã làm mất dữ liệu của named volume.

**Sửa đúng:**

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

### 4.1. Bảng đường dẫn dữ liệu thường gặp

| Image/cấu hình minh họa | Đường dẫn mount thường dùng | Điều kiện cần xác minh |
| --- | --- | --- |
| `redis:7-alpine` với AOF/RDB mặc định | `/data` | `dir` thực tế của Redis và chế độ persistence; Redis chạy trong container không tự bật AOF nếu không được cấu hình. |
| `postgres:16-alpine` theo mặc định image chính thức | `/var/lib/postgresql/data` | `PGDATA`, version tag và Dockerfile/image reference. |
| `mysql:8.0` theo mặc định image chính thức | `/var/lib/mysql` | `datadir` được ứng dụng thực sự sử dụng; cấu hình image/version có thể thay đổi. |
| `mariadb:11` theo mặc định image chính thức | `/var/lib/mysql` | `datadir` thực tế và quyền ghi trong image. |
| Ứng dụng nội bộ, ví dụ ghi file upload | Theo đường dẫn ứng dụng khai báo, ví dụ `/app/uploads` | Đường dẫn được ứng dụng dùng, working directory, quyền và mount option. |

Đây là **ví dụ có giới hạn theo image/tag**. Không sao chép mù quáng một target sang mọi major version. Cụ thể, khi đổi **major version PostgreSQL**, hãy đọc tài liệu của **đúng tag** vì layout, `PGDATA` và hướng dẫn mount có thể khác; **đừng mặc định** một đường dẫn ví dụ cho `postgres:16-alpine` áp dụng nguyên xi cho mọi phiên bản PostgreSQL mới.

### 4.2. Kiểm tra tài liệu và cấu hình hiệu lực của image

Trước khi khai báo volume cho image mới, kiểm tra:

1. Tài liệu image chính thức mô tả thư mục dữ liệu nào và có hỗ trợ biến `PGDATA`, `dir` hoặc `datadir` không.
2. File cấu hình thực tế của ứng dụng có đổi thư mục mặc định không.
3. Entrypoint có tạo thư mục phụ hoặc điều chỉnh quyền sở hữu trước khi chạy không.
4. Các Dockerfile hoặc image base có khai báo `VOLUME` mặc định không; một `VOLUME` ẩn có thể dẫn tới anonymous volume nếu bạn không mount đè đúng đường dẫn.
5. Có cần mount **thư mục cha** thay vì thư mục con theo hướng dẫn của phiên bản image không.

Ví dụ với PostgreSQL 16 mặc định:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: learning
      POSTGRES_USER: learning
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Trong ví dụ, password được cấp bằng secret **ngoài YAML**, và file secret thật cần được tạo bằng quy trình an toàn. `pg_data` gắn ở thư mục dữ liệu phù hợp với **image `postgres:16-alpine` theo mặc định**. Khi tùy chỉnh `PGDATA`, phải đối chiếu vị trí mount với đường dẫn dữ liệu thực tế và bảo đảm thư mục đó nằm **bên trong vùng volume**. Mẫu này không chứng minh container sẽ chạy nếu secret file chưa có hoặc Docker Engine chưa sẵn sàng.

### 4.3. Đường dẫn host và đường dẫn container không được đánh đồng

Với named volume:

```yaml
volumes:
  - pg_data:/var/lib/postgresql/data
```

`/var/lib/postgresql/data` **không phải** đường dẫn bạn cần tạo sẵn trong thư mục repo. Đó là đường dẫn trong container. Docker Engine quản lý nơi lưu volume trên daemon host.

Trên Docker Desktop, Engine có thể chạy bên trong VM; vị trí `Mountpoint` trong kết quả `docker volume inspect` không nhất thiết là một thư mục bạn có thể mở trực tiếp trong macOS/Windows Explorer. Trên remote Docker context, storage nằm ở **host chạy daemon từ xa**, không phải trên laptop gọi CLI.

Không nên chỉnh trực tiếp file vật lý trong thư mục storage nội bộ của Docker từ host: có thể phá quyền, cấu trúc, WAL/AOF hoặc làm hỏng dữ liệu. Muốn đọc/backup, dùng công cụ ứng dụng hoặc container tạm mount volume có kiểm soát.

## 5. Volume được tạo và đặt tên như thế nào?

Với:

```yaml
name: training-stack

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Compose thường tạo volume thực tế tên dạng:

```text
training-stack_cache_data
```

`cache_data` là tên logic trong Compose model; `training-stack_cache_data` là tên volume được quản lý trên Docker Engine theo project name.

**Tên project ảnh hưởng tới volume.** Nếu bạn đổi `-p` hoặc `COMPOSE_PROJECT_NAME` và gọi `up`, Compose có thể tạo một **volume khác**, dù trong YAML vẫn ghi `cache_data`. Redis/PostgreSQL mới có thể bắt đầu với dữ liệu trống. Volume cũ chưa chắc mất — nó có thể vẫn tồn tại dưới tên project trước đó.

### 5.1. Khi nào nên dùng tên volume cố định?

Compose cho phép chỉ định tên volume thực tế:

```yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
    name: training-cache-data
```

Trường `name: training-cache-data` nói Docker sử dụng tên volume **không tự thêm tiền tố project**. Việc này đôi khi cần khi nhiều Compose project phải truy cập cùng dữ liệu, nhưng làm giảm khả năng cách ly của mỗi project.

**Cảnh báo:** Hai project dùng chung named volume với cùng tên thực tế có thể vô tình cùng đọc/ghi dữ liệu; chạy song song hai instance database trên cùng thư mục dữ liệu có thể gây **hỏng dữ liệu nghiêm trọng**. Đừng dùng `name:` cố định chỉ để “đỡ khó nhớ” nếu mục tiêu là tách biệt dev và CI.

### 5.2. Volume `external`

Nếu volume đã được quản trị từ trước, có thể dùng:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - existing_db_data:/var/lib/postgresql/data

volumes:
  existing_db_data:
    external: true
    name: database-data-managed-outside-compose
```

Trong cấu hình này, Docker Compose **không tự tạo** volume `database-data-managed-outside-compose` nếu nó không tồn tại; bạn hoặc hệ thống quản trị phải tạo/chuẩn bị trước. Compose cũng **không xóa external volume** khi `down -v` dọn project.

Trước khi gắn một external volume vào database, xác nhận volume thuộc đúng môi trường, đúng schema/data version và không có một writer khác đang sử dụng. **External không đồng nghĩa đã backup hoặc có quyền đọc phù hợp**.

### 5.3. Tách dữ liệu theo môi trường

Một quy ước an toàn:

| Môi trường | Project name | Named volume logic | Tên volume vật lý thường thấy |
| --- | --- | --- | --- |
| Dev cá nhân | `course_dev` | `db_data` | `course_dev_db_data` |
| Kiểm thử tích hợp | `course_ci` | `db_data` | `course_ci_db_data` |
| Staging | `course_staging` | `db_data` | `course_staging_db_data` |

Những tên này minh họa cách Compose thêm tiền tố project khi **không** có top-level volume `name` cố định hoặc `external`. Chọn project name riêng là cách đơn giản để tránh dev/CI dùng chung volume tình cờ. Cũng cần tách host ports và các tài nguyên `external` nếu các stack chạy trên cùng Docker Engine.

## 6. Vòng đời container không phải vòng đời dữ liệu

Các lệnh Compose thường gặp có tác động rất khác nhau:

| Thao tác | Tác động đến container | Tác động mặc định tới named volume |
| --- | --- | --- |
| `docker compose up -d` lần đầu | Tạo và khởi động container. | Tạo volume nếu chưa tồn tại rồi mount. |
| `docker compose up -d` khi image/cấu hình đổi | Có thể dừng và **recreate** container. | Thông thường dùng lại named volume đang tham chiếu. |
| `docker compose up -d --force-recreate` | Ép tái tạo container. | Named volume vẫn được mount lại nếu tên/mount không đổi. |
| `docker compose stop` | Dừng container, không xóa. | Giữ nguyên. |
| `docker compose restart` | Restart container cũ. | Giữ nguyên. |
| `docker compose down` | Xóa container và network do Compose quản lý. | **Không xóa named volume theo mặc định**. |
| `docker compose down -v` | Dọn container/network và volume phù hợp. | **Có thể xóa named volumes khai báo ở top-level và anonymous volumes được gắn vào container**, mất dữ liệu nếu không backup. |
| `docker compose up -V` | Có thể tạo lại container theo các điều kiện bình thường. | `-V` làm mới **anonymous volumes** khi container được tái tạo, không phải lệnh xóa named volumes. |

**Phát biểu chính xác:** volume giúp dữ liệu **có thể** sống lâu hơn container, nhưng không ngăn việc xóa volume, không tự có backup và không làm ứng dụng đúng khi đổi đường dẫn mount hoặc image major version.

### 6.1. Vì sao gọi `down` rồi `up` thường vẫn còn dữ liệu?

Khi `down` kết thúc, container và network được dọn, còn named volume vẫn tồn tại trên cùng daemon. Lần `up` kế tiếp, nếu project name và volume mapping không đổi, Compose tìm lại đúng volume đó và gắn vào target của container mới.

Điều kiện cần là:

- Đang kết nối **cùng Docker daemon/context**.
- Tên project và tên volume vật lý vẫn trùng với volume đã lưu dữ liệu.
- Mount target vẫn là **đường dẫn ứng dụng thực sự đọc**.
- Image/ứng dụng mới có khả năng đọc dữ liệu cũ và quyền filesystem cho phép.
- Không có thao tác `down -v`, `docker volume rm` hoặc cleanup khác đã xóa dữ liệu.

Nếu một trong những điều kiện trên khác, có thể nhìn thấy một database mới trống dù volume cũ vẫn còn ở nơi khác.

### 6.2. `down -v` phải được coi là thao tác dữ liệu có rủi ro cao

Trước khi dùng `down -v` cho môi trường test có dữ liệu cần giữ, xác minh:

1. `docker context show` đang trỏ tới daemon nào.
2. `docker compose -p <project> ps` có đúng project không.
3. Volume nào sẽ bị ảnh hưởng và chúng có chứa dữ liệu quan trọng hay không.
4. Backup có tồn tại và đã được thử khôi phục chưa.
5. Cùng bộ file `-f` và `-p` được dùng giữa `up`, `down`, `config` hay chưa.

Đừng dùng `docker volume prune` để “sửa lỗi” không tìm thấy dữ liệu. Đây là thao tác dọn volume cấp daemon có thể ảnh hưởng nhiều project, không chỉ bài lab đang làm.

## 7. Lần mount đầu: dữ liệu sẵn trong image và hiện tượng che khuất

Cơ chế mount có thể tạo ra hai hiệu ứng dễ gây nhầm lẫn.

### 7.1. Nội dung có sẵn trong image có thể được sao chép vào volume trống

Khi gắn **một named volume mới, rỗng** vào thư mục trong container đã có file, Docker thường **sao chép nội dung hiện có tại mount target trong image vào volume** lần đầu, trừ khi cấu hình ngăn sao chép. Điều này được gọi là *copy-up/population* của volume.

Ví dụ một image có sẵn `/app/defaults/sample.txt`; bạn mount volume rỗng vào `/app/defaults`. Lần tạo container đầu có thể thấy file sample được đưa vào volume.

Tùy chọn dạng dài:

```yaml
services:
  app:
    image: example/app
    volumes:
      - type: volume
        source: app_data
        target: /app/defaults
        volume:
          nocopy: true

volumes:
  app_data:
```

`volume.nocopy: true` tắt việc sao chép nội dung đã có từ image vào volume khi gắn lần đầu. `example/app` chỉ là image placeholder; ví dụ này nhằm giải thích trường `nocopy`, không phải stack có thể chạy ngay.

### 7.2. Mount có thể che những file ở đường dẫn đích trong image

Khi một volume **đã có dữ liệu** được mount vào `/app/data`, nội dung ở đường dẫn `/app/data` vốn nằm trong lớp image có thể bị **che bởi nội dung của volume**. Ứng dụng nhìn thấy file trong volume, không phải file image bên dưới trong cùng mount path.

Vì thế:

- Đổi image không nhất thiết làm file cấu hình/dữ liệu ở đường dẫn đã mount trở thành bản mới từ image.
- Mount cả thư mục ứng dụng `/app` có thể vô tình che code hoặc tệp cấu hình mà image cần.
- Đừng mount volume vào một thư mục “trông có vẻ hợp lý” nhưng không được image thiết kế để lưu dữ liệu.
- Với database, cần kiểm tra thư mục lưu dữ liệu chính xác và cơ chế khởi tạo của entrypoint.

Một volume đã có dữ liệu **không tự bị overwrite** bởi những file cùng tên trong image khi container được tái tạo. Muốn nâng cấp cấu trúc dữ liệu, dùng quy trình ứng dụng/database phù hợp.

## 8. Thực hành: chứng minh Redis giữ dữ liệu qua recreate và `down`

Đây là lab trực tiếp tập trung vào named volume. Không cần tạo service web hay database khác. Phần chạy thật cần Docker Engine hoạt động và có thể tải image Redis; không được chạy lệnh dọn volume trên project chứa dữ liệu cần giữ.

### 8.1. Tạo thư mục và tệp Compose

Trong một thư mục riêng ví dụ `redis-volume-lab`, tạo `compose.yaml`:

```yaml
name: redis-volume-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  cache_data:
```

Ở đây:

- Service `cache` chạy Redis.
- Redis 7 sử dụng `/data` để lưu file persistence theo cấu hình này.
- `cache_data` là named volume được Docker tạo và gắn tại `/data`.
- `--appendonly yes` bật persistence AOF, giúp quan sát dữ liệu sau khi thay container.
- Healthcheck gọi `redis-cli ping`; kết quả `PONG` giúp Compose đánh giá service sẵn sàng.

**Không khai báo `ports`**: mọi lệnh kiểm tra Redis được thực hiện từ trong container bằng `docker compose exec`, nên không cần mở Redis ra host. Điều này an toàn và đơn giản hơn so với publish cổng 6379.

### 8.2. Kiểm tra cấu hình trước khi chạy

Trong thư mục `redis-volume-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --volumes
docker compose config --services
```

Kỳ vọng:

- `config --quiet` thành công nếu YAML hợp lệ.
- `config --volumes` chứa `cache_data`.
- `config --services` chứa `cache`.

Lưu ý `config --volumes` chỉ liệt kê volume trong **mô hình Compose**; lệnh không xác nhận volume vật lý đã được tạo hoặc có dữ liệu.

### 8.3. Khởi chạy và xác minh Redis

```bash
docker compose up -d
docker compose ps
docker compose exec cache redis-cli ping
```

Kỳ vọng `redis-cli ping` trả `PONG`. Nếu Redis chưa sẵn sàng ngay sau `up -d`, kiểm tra `docker compose ps` và `docker compose logs cache` rồi thử khi healthcheck đã báo healthy. Bài lab không giả định một khoảng thời gian chờ cố định.

### 8.4. Ghi dữ liệu và đọc lại

```bash
docker compose exec cache redis-cli SET course:key "named-volume-survives"
docker compose exec cache redis-cli GET course:key
```

Kỳ vọng:

```text
OK
"named-volume-survives"
```

Đây là dữ liệu **ở cấp ứng dụng Redis**. Cấu hình AOF yêu cầu Redis ghi dữ liệu vào thư mục `/data` được mount; khi Redis dừng bình thường, dữ liệu có thể được phục hồi từ volume ở lần chạy tiếp theo.

### 8.5. Quan sát volume mà Docker đã tạo

```bash
docker volume ls
```

Với project `redis-volume-lab` và tên logic `cache_data`, volume vật lý thường có tên:

```text
redis-volume-lab_cache_data
```

Bạn có thể kiểm tra metadata:

```bash
docker volume inspect redis-volume-lab_cache_data
```

Kết quả thường chứa `Name`, `Driver`, `Mountpoint` và `Labels`. `Mountpoint` là đường dẫn của daemon, không nhất thiết là đường dẫn dễ truy cập từ máy chạy CLI.

Muốn kiểm tra mount của **container**, trước tiên lấy ID:

```bash
docker compose ps -q cache
```

Sau đó dùng ID thực tế thay cho ký hiệu `<container-id>`:

```bash
docker inspect <container-id>
```

Trong danh sách `Mounts`, tìm:

- `Type: volume`.
- `Name` là volume `redis-volume-lab_cache_data`.
- `Destination: /data`.
- Quyền đọc/ghi thích hợp cho Redis.

**Đừng chỉ dựa vào `docker volume ls`:** volume tồn tại không chứng minh service đã mount nó vào đúng target. Bản ghi mount của container mới cho biết đường đi đang được sử dụng.

### 8.6. Ép tái tạo container, kiểm tra dữ liệu vẫn còn

```bash
docker compose up -d --force-recreate cache
docker compose ps
docker compose exec cache redis-cli GET course:key
```

Kỳ vọng vẫn nhận `"named-volume-survives"`.

`--force-recreate` buộc Compose tạo container mới dù YAML không đổi. Named volume `cache_data` vẫn được dùng lại theo tên, nên dữ liệu Redis còn nếu tiến trình cũ dừng bình thường và mount không thay đổi.

Để chứng minh **container thực sự đổi**, so sánh `docker compose ps -q cache` trước và sau lệnh `--force-recreate`. Không nên so sánh tên container vì tên có thể được dùng lại trong project.

### 8.7. Dùng `down`, sau đó `up` lại

```bash
docker compose down
docker volume ls
docker compose up -d
docker compose exec cache redis-cli GET course:key
```

Kỳ vọng key vẫn trả `"named-volume-survives"`. `down` xóa container/network của project nhưng **mặc định giữ named volume**.

Nếu key không còn, kiểm tra project name, Docker context, mount target, trạng thái AOF và volume thực tế. Không kết luận dữ liệu đã bị Docker xóa chỉ vì tên container thay đổi.

### 8.8. Thử lỗi mount sai đường dẫn trên project test riêng

**Không sửa lab đang chứa dữ liệu cần giữ nếu bạn chưa backup.** Tạo một project thử nghiệm tách biệt và dùng tên volume khác, hoặc chỉ phân tích tĩnh lỗi sau:

```yaml
name: redis-wrong-mount-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - wrong_data:/backup

volumes:
  wrong_data:
```

Mặc dù `config --quiet` có thể thành công, Redis không được hướng dẫn ghi AOF vào `/backup`. Nó vẫn dùng `/data` theo thiết lập của image/command. `wrong_data` không bảo vệ dữ liệu Redis thật. Điều này cho thấy **hợp lệ về YAML không bằng đúng về lưu trữ**.

Nếu muốn sửa, đổi thành `wrong_data:/data` **trước khi tạo dữ liệu**, hoặc lập kế hoạch migration khi đã có dữ liệu. Không xóa volume cũ trong quá trình chẩn đoán.

### 8.9. Dọn lab có kiểm soát

Khi muốn **giữ dữ liệu** để thử lại:

```bash
docker compose down
```

Khi chủ động muốn **xóa toàn bộ dữ liệu Redis của lab** và đã xác nhận chính xác Docker daemon/project:

```bash
# CHỈ chạy với project thực hành có thể bỏ toàn bộ dữ liệu.
docker compose down -v
```

Lệnh `down -v` có thể xóa named volume `cache_data` và dữ liệu bên trong; không làm điều này trên database quan trọng. Nếu trước đó đã `down` và volume trở thành volume không được attach, việc xóa cần một quyết định quản lý volume riêng, không nên tự dùng `docker volume prune` hàng loạt.

## 9. Named volume dùng cho PostgreSQL và dữ liệu có cấu trúc

Redis thuận tiện cho lab, nhưng database quan hệ đặt thêm yêu cầu về schema, transaction và backup nhất quán.

Ví dụ PostgreSQL 16:

```yaml
name: pg-volume-demo

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Cấu hình cần file secret hợp lệ đã được tạo ngoài Git và Docker Engine/registry hoạt động trước khi chạy. Không đặt password thật vào `POSTGRES_PASSWORD` trong tài liệu hoặc repository.

### 9.1. Khởi tạo database và volume đã có dữ liệu

Các image database thường có entrypoint khởi tạo dữ liệu khi thư mục dữ liệu **trống**. Với PostgreSQL official image, script trong `/docker-entrypoint-initdb.d` được xử lý trong quá trình khởi tạo một database mới, **không chạy lại mỗi lần container recreate** khi thư mục dữ liệu đã có database.

Do đó:

- Thay `POSTGRES_DB` hoặc `POSTGRES_USER` trong Compose sau khi database đã khởi tạo **không tự tạo lại** database hoặc user tương ứng.
- Thay file secret password **không tự đổi password SQL** đã lưu trong PostgreSQL.
- Thay image major version **không tự nâng cấp định dạng dữ liệu**. Cần quy trình backup, upgrade/migration riêng.
- Khi muốn tạo database test từ đầu, phải có quyết định rõ ràng về xóa/reset **volume thử nghiệm**, không làm theo thói quen trên volume production.

### 9.2. Tại sao nâng image cần thận trọng?

Đổi `postgres:16-alpine` sang một major version mới có thể thay yêu cầu về cấu trúc thư mục, quyền, `PGDATA` và format dữ liệu. Không phải cứ named volume tồn tại là PostgreSQL mới đọc được ngay. Phải đọc hướng dẫn của tag đích, backup và thử migration trên bản sao dữ liệu.

Tương tự, Redis bật AOF và Redis không bật persistence có hành vi khác nhau khi container bị mất lớp filesystem. Khả năng giữ dữ liệu phụ thuộc **cả mount lẫn chính sách ghi của ứng dụng**.

## 10. Sao lưu và kiểm tra khôi phục trước khi thay đổi volume

**Named volume không phải backup.** Một volume vẫn có thể bị xóa bởi lệnh quản trị, hỏng do lỗi filesystem, bị ghi hỏng bởi ứng dụng hoặc mất nếu host/daemon gặp sự cố.

### 10.1. Các nguyên tắc backup

1. Xác định volume vật lý, project, Docker daemon/context và mount target đang dùng.
2. Chọn phương pháp sao lưu **nhất quán** với ứng dụng.
3. Với database đang hoạt động, ưu tiên công cụ backup ứng dụng như `pg_dump`/`pg_dumpall`, cơ chế snapshot phù hợp hoặc quy trình backup được vendor hỗ trợ.
4. Không giả định copy file volume trong khi database đang ghi liên tục sẽ cho backup nhất quán.
5. Lưu bản backup **ngoài cùng volume** và kiểm tra khả năng khôi phục trên môi trường cô lập.
6. Đảm bảo backup được bảo vệ về quyền truy cập, mã hóa và thời gian lưu giữ khi chứa dữ liệu nhạy cảm.

### 10.2. Ví dụ backup filesystem khi ứng dụng đã dừng an toàn

Với volume Redis lab đã được dừng và **không có writer khác**, có thể mount read-only vào container tạm để nén file. Ví dụ Bash Linux/macOS/WSL chạy với Docker daemon local:

```bash
# Chỉ làm sau khi đã dừng app và xác minh tên volume vật lý.
mkdir -p backups

docker run --rm \
  -v redis-volume-lab_cache_data:/source:ro \
  -v "$PWD/backups":/backup \
  alpine:3.20 \
  tar -czf /backup/cache_data.tar.gz -C /source .
```

Đây là ví dụ minh họa cơ chế mount volume vào container khác để backup, không phải quy trình backup production hoàn chỉnh. Nếu dùng PowerShell Windows hoặc daemon remote, cách truyền đường dẫn host sang `docker run -v` khác và cần xác minh; không sao chép nguyên `"$PWD/backups"` của Bash để mặc định hoạt động trong mọi shell.

**Không dùng cách tar trực tiếp khi database đang ghi để khẳng định backup nhất quán.** Với PostgreSQL, dùng backup logic/physical được hỗ trợ và quy trình khôi phục phù hợp. Không restore vào volume đang có writer hoạt động.

### 10.3. Khi thay tên hoặc đường dẫn volume

Giả sử ban đầu gắn `db_data:/var/lib/postgresql/data`, sau đó muốn đổi thành `new_db_data:/var/lib/postgresql/data`. Container mới sẽ sử dụng **volume khác**. Docker không tự copy dữ liệu `db_data` sang `new_db_data`.

Một quy trình an toàn:

1. Xác minh volume cũ và tạo backup nhất quán.
2. Dừng ứng dụng để tránh ghi trong lúc migration khi cần.
3. Chuẩn bị volume mới và restore dữ liệu theo hướng dẫn của ứng dụng.
4. Kiểm tra owner/permission, định dạng dữ liệu và khả năng khởi động.
5. Thử đọc/ghi, healthcheck và tích hợp trên một project cô lập.
6. Chỉ sau khi xác minh khôi phục mới thay cấu hình chính và quyết định thời điểm xóa volume cũ.

Không “giải quyết” database trống bằng cách chạy `down -v` rồi `up` khi chưa biết volume cũ ở đâu.

## 11. Quy trình xác minh volume trước khi triển khai

Một checklist dành cho DevOps khi đọc bất kỳ service nào có dữ liệu:

| Bước | Câu hỏi | Cách kiểm tra |
| --- | --- | --- |
| **1. Mô hình Compose** | Có top-level volume và service gắn đúng source không? | `docker compose config --quiet`, `docker compose config --volumes`. |
| **2. Đường dẫn đích** | Ứng dụng thật sự ghi vào mount target nào? | Tài liệu image/tag, cấu hình ứng dụng như `PGDATA`, Redis `dir` hoặc MySQL `datadir`. |
| **3. Kiểu mount** | Đây là named volume, bind hay anonymous? | Đọc `services.<name>.volumes`, `docker inspect` trong runtime. |
| **4. Project/context** | Volume nằm ở daemon nào, tên vật lý là gì? | `docker context show`, project name, `docker volume inspect`. |
| **5. Runtime** | Container có mount đúng target và quyền phù hợp không? | `docker compose ps`, `docker inspect <container-id>`, log ứng dụng. |
| **6. Dữ liệu** | Có ghi dữ liệu vào đúng volume và đọc lại sau recreate/down được không? | Bài kiểm tra ghi–đọc ở cấp ứng dụng; restart/recreate có kiểm soát. |
| **7. An toàn** | Có backup nhất quán, quyền phù hợp và kế hoạch rollback không? | Quy trình backup/restore và kiểm thử môi trường cô lập. |

Dùng đúng bộ `-f`, `-p` và môi trường biến khi gọi `config`, `up`, `ps` và `down`. Nếu đổi tên project hoặc Docker context giữa các lệnh, việc kiểm tra có thể nhắm vào **volume khác** dù tệp Compose nhìn giống hệt nhau.

## 12. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `config` báo named volume chưa khai báo | Service dùng `cache_data:/data` nhưng thiếu top-level `volumes.cache_data`. | Khai báo volume ở đúng cấp YAML; chạy lại `config --quiet`. |
| `config` thành công nhưng dữ liệu mất sau recreate | Mount sai target; ứng dụng ghi nơi khác; persistence chưa bật; thay volume name/project. | Kiểm tra dữ liệu dir của ứng dụng, `docker inspect .Mounts`, image/tag và project. |
| Redis chạy nhưng key không còn sau `down`/`up` | Redis không ghi bền vững hoặc volume mount ngoài `dir` thực, dùng volume mới. | Xác minh Redis persistence/AOF, `/data`, tên volume và trạng thái dừng bình thường. |
| Database trống sau đổi `-p` | Compose tạo volume có tiền tố project mới; volume cũ có thể vẫn tồn tại. | Kiểm tra `docker volume ls` và đúng project/daemon, không xóa vội volume cũ. |
| File trong image “biến mất” sau mount | Volume có dữ liệu che nội dung ở đường dẫn đích của image. | Kiểm tra nội dung volume, mount target và quy tắc copy-up; thiết kế lại mount nếu cần. |
| `Permission denied` khi DB ghi dữ liệu | UID/GID, quyền volume, filesystem/SELinux hoặc thư mục không phù hợp. | Xem log, tài liệu image và quyền thực tế; sửa bằng quy trình phù hợp, không tự chmod 777. |
| `docker volume inspect` trả không tìm thấy | Sai tên volume vật lý, đang dùng context khác, volume chưa được tạo hoặc đã xóa. | Xem tên project, `docker volume ls`, `docker context show`. |
| Dữ liệu không còn sau `down -v` | Volume đã bị xóa theo đúng cờ, không phải hành vi mặc định `down`. | Kiểm tra backup; dừng thao tác dọn dữ liệu và xử lý khôi phục. |
| Image PostgreSQL mới không chạy với volume cũ | Format dữ liệu, mount layout hoặc major version không tương thích. | Dừng cập nhật, kiểm tra hướng dẫn version, backup và quy trình upgrade. |
| `POSTGRES_DB` đổi nhưng database không đổi | Biến khởi tạo chỉ có tác dụng khi dữ liệu ban đầu chưa có. | Thực hiện thay đổi SQL/migration; không reset volume production. |
| Hai service database ghi vào cùng volume | Dùng top-level `name` cố định hoặc `external` vô tình chia sẻ; nhiều writer không hỗ trợ phối hợp. | Tách volume từng instance và kiểm tra project/owner; không chạy đồng thời hai database trên cùng data dir. |
| Dữ liệu không xuất hiện trong folder repo | Named volume do daemon quản lý, không phải `./folder`. | Dùng `docker volume inspect` và công cụ backup phù hợp thay vì tìm thư mục repo. |
| `down` rồi `up` trên remote context đọc dữ liệu khác | Context chuyển sang Docker daemon khác, volume tồn tại ở host khác. | Xác minh `docker context show` và vị trí dữ liệu trước triển khai. |

Không coi mọi vấn đề “dữ liệu trống” là volume đã bị xóa. **Sai đường dẫn đích**, sai tên project, sai daemon hoặc ứng dụng chưa bật persistence đều có thể tạo cùng triệu chứng.

## 13. Bài tập tự đánh giá

### Tình huống 1 — Volume có khai báo nhưng không được dùng

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]

volumes:
  cache_data:
```

**Hỏi:** Có thể khẳng định dữ liệu Redis đang nằm trong `cache_data` không?

**Đáp án:** Không. Volume mới chỉ được khai báo ở top-level, chưa có mount tại `services.cache.volumes`. Cần thêm `cache_data:/data` vào service và xác minh Redis dùng `/data` theo cấu hình.

### Tình huống 2 — Mount sai đích

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/backup

volumes:
  cache_data:
```

**Hỏi:** Vì sao `config --quiet` có thể hợp lệ nhưng Redis mất key sau khi container bị thay?

**Đáp án:** Compose chỉ thấy mapping hợp lệ. Redis vẫn ghi persistence vào `/data` trong cấu hình này, không phải `/backup`. Volume `cache_data` không chứa file persistence thực tế. Sửa mount thành `cache_data:/data` và thực hành ghi–đọc lại.

### Tình huống 3 — Đổi project name

Project `team_dev` có volume logic `db_data` và đã lưu dữ liệu. Người học chạy cùng YAML với `-p team_ci`.

**Hỏi:** Vì sao database có thể hiện ra trống? Dữ liệu cũ đã bị xóa chưa?

**Đáp án:** Compose có thể tạo một named volume mới theo tên project `team_ci_db_data`; volume `team_dev_db_data` có thể vẫn còn trên daemon cũ. Cần xác minh tên volume và context, không kết luận đã xóa dữ liệu.

### Tình huống 4 — Lệnh dọn dữ liệu

`docker compose down` khác `docker compose down -v` ra sao?

**Đáp án:** `down` mặc định xóa container/network của project mà giữ named volumes. `down -v` còn có thể xóa named volumes khai báo trong Compose và anonymous volumes được gắn vào container, dẫn tới mất dữ liệu. External volumes không bị Compose xóa. Với dữ liệu quan trọng, cần backup và kiểm tra project/context trước.

### Tình huống 5 — Nâng image PostgreSQL

Service dùng `postgres:16-alpine` với `pg_data:/var/lib/postgresql/data`. Nhóm muốn nâng lên major version mới.

**Hỏi:** Có thể chỉ thay tag image rồi tin rằng mọi dữ liệu sẽ được đọc đúng vì named volume còn tồn tại không?

**Đáp án:** Không. Giữ volume khác với tương thích database. Cần đọc tài liệu tag image đích, xác minh target/`PGDATA`, kiểm tra định dạng dữ liệu, backup nhất quán và dùng quy trình upgrade/migration được hỗ trợ.

### Tình huống 6 — Hai container cùng volume

Một service ghi file upload, service khác chỉ tạo thumbnail từ file upload. Nhóm muốn mount cùng named volume.

**Đáp án gợi ý:** Có thể mount cùng volume nếu ứng dụng được thiết kế cho việc đó; nên để service xử lý thumbnail mount read-only nếu chỉ đọc và đảm bảo cơ chế phối hợp khi file chưa ghi xong. Không áp dụng lối chia sẻ tùy tiện này cho hai PostgreSQL instances cùng sử dụng một data directory.

### Checklist hoàn thành

- Tôi hiểu **named volume được quản lý bởi Docker**, còn đường dẫn mount nằm trong filesystem của container.
- Tôi viết đúng cả `services.<service>.volumes` và top-level `volumes`.
- Tôi xác minh **đường dẫn ứng dụng thực sự ghi dữ liệu**, không chỉ kiểm tra YAML hợp lệ.
- Tôi phân biệt named volume, bind mount và anonymous volume bằng source/target.
- Tôi biết `up`, recreate và `down` mặc định thường giữ named volume; `down -v` có thể xóa dữ liệu.
- Tôi hiểu đổi tên project, volume hoặc Docker context có thể dẫn tới một volume khác, không nhất thiết volume cũ đã mất.
- Tôi biết bảo toàn volume không đồng nghĩa có backup, tương thích image version hoặc dữ liệu nhất quán.
- Tôi có thể chứng minh persistence qua bài lab Redis ghi–đọc trước/sau recreate và `down`.

## Tài liệu tham khảo

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — đặc điểm named/anonymous volumes, copy-up, lifecycle và lưu trữ do daemon quản lý.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/) — top-level `volumes`, `name`, `external` và cách tham chiếu.
- [Docker Docs — Compose services volumes](https://docs.docker.com/reference/compose-file/services/#volumes) — short/long syntax, `type`, `source`, `target`, `read_only` và `volume.nocopy`.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — recreate container và bảo toàn mounted volumes.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — mặc định giữ named volumes và tác động của `-v`.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra mô hình service, mount và volume.
- [Docker Docs — Manage data in Docker](https://docs.docker.com/engine/storage/) — lựa chọn volume hoặc bind mount theo nhu cầu.
- [Docker Docs — PostgreSQL official image](https://hub.docker.com/_/postgres) và [Redis official image](https://hub.docker.com/_/redis) — kiểm tra đường dẫn dữ liệu và cách khởi tạo theo từng tag/image.
