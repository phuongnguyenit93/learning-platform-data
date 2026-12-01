# Phân biệt `down` thông thường với `down --volumes`

## Mục tiêu và bối cảnh

Trong chương **Volume và dữ liệu** của module **DEVOPS_DOCKER_COMPOSE**, chúng ta sử dụng Docker Compose để dựng và vận hành ứng dụng nhiều container có service, network, volume, biến môi trường và healthcheck. Sau một phiên phát triển hoặc kiểm thử tích hợp, cần dọn container và network nhưng đôi khi **phải giữ database**, đôi khi lại **muốn xóa toàn bộ dữ liệu thử nghiệm để chạy từ đầu**.

Hai lệnh trông rất giống nhau:

~~~bash
docker compose down
docker compose down --volumes
~~~

Tuy nhiên, sự khác biệt về dữ liệu là rất lớn. `docker compose down` dừng và gỡ các container, cùng network do project quản lý theo phạm vi mặc định, nhưng **không tự xóa named volume**. Tùy chọn `--volumes` (viết tắt `-v`) yêu cầu xóa thêm **named volume được khai báo trong mục `volumes:` của mô hình Compose** và **anonymous volume gắn với các container bị gỡ**.

**Cảnh báo:** Nếu volume chứa database, tệp upload hoặc trạng thái quan trọng, `down --volumes` có thể gây mất dữ liệu không thể phục hồi nếu không có bản sao lưu.

Sau bài học, bạn có thể:

- Mô tả chính xác những tài nguyên `down` và `down --volumes` gỡ bỏ hoặc giữ lại.
- Phân biệt **named volume**, **anonymous volume**, **bind mount**, dữ liệu trong **lớp ghi container** và **external volume**.
- Dự đoán dữ liệu nào sống sót sau chu kỳ `up → down → up`, dữ liệu nào biến mất sau `down -v`.
- Giải thích vì sao anonymous volume có thể **vẫn tồn tại sau `down` nhưng không tự được gắn lại** khi tạo container mới.
- Dùng lệnh kiểm tra Compose, nhãn project, mount và volume trước khi xóa.
- Thực hành một stack **Redis + Alpine writer** để kiểm chứng cả ba kiểu lưu trữ.
- Chọn cách dọn stack an toàn cho dev/CI, dự án dùng nhiều project và dữ liệu cần backup.

## 1. Phân biệt `stop`, `down` và `down --volumes`

Trước hết, xét một project Compose đã có service `api`, `cache` và network mặc định.

| Lệnh | Container của service hiện tại | Network do Compose quản lý | Named volume trong `volumes:` | Dữ liệu trong lớp ghi container |
| --- | --- | --- | --- | --- |
| `docker compose stop` | **Giữ**, chỉ dừng tiến trình | Giữ | Giữ | Giữ vì container chưa bị xóa |
| `docker compose start` | Khởi động lại các container đã dừng | Tiếp tục dùng tài nguyên có sẵn | Giữ | Giữ |
| `docker compose down` | **Dừng và xóa** | **Gỡ** network mặc định và network không external thuộc mô hình | **Giữ** | **Mất** cùng container bị xóa |
| `docker compose down --volumes` | **Dừng và xóa** | **Gỡ** như `down` | **Xóa** named volume thuộc phạm vi tùy chọn | **Mất** cùng container bị xóa |

Bảng cần được đọc cùng các ngoại lệ:

- `down` mặc định xử lý container của **service hiện đang được định nghĩa trong mô hình Compose**. Container thuộc service cũ đã bỏ khỏi mô hình có thể là **orphan**; muốn dọn thêm chúng phải xem xét `--remove-orphans`.
- Network/volume khai báo `external: true` có vòng đời nằm **ngoài project**; Compose không xóa chúng bằng `down` hay `down --volumes`.
- **Anonymous volume** không bị xóa bởi `down` theo mặc định, nhưng có thể bị xóa bởi `down --volumes` nếu đang gắn vào các container bị gỡ.
- **Bind mount** trỏ tới đường dẫn host, không phải Docker managed volume cần xóa khi `down -v`; tệp trong thư mục host không tự bị xóa.
- Cả hai lệnh không mặc nhiên xóa image: muốn quản lý image phải dùng hành động/tùy chọn khác, ví dụ `--rmi`.

`-v` và `--volumes` là **hai cách viết cùng một tùy chọn của lệnh `docker compose down`**:

~~~bash
docker compose down -v
docker compose down --volumes
~~~

Chúng không phải hai mức xóa khác nhau. Khi thấy `-v` trong lệnh `docker run -v source:target`, đó là **cờ gắn volume** của lệnh khác, không nên nhầm với cờ xóa volume của `down`.

## 2. Cần hiểu chính xác dữ liệu nằm ở đâu

Compose có nhiều cơ chế lưu dữ liệu. Nếu chưa biết dữ liệu nằm ở loại mount nào, rất dễ hiểu sai kết quả của `down`.

### 2.1. Named volume: tên ổn định, dùng lại được

~~~yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

- `cache_data` là **tên logical** trong Compose file.
- Nếu project name là `store_dev`, Docker thường tạo volume vật lý tên `store_dev_cache_data`, trừ khi cấu hình tên tường minh hoặc external.
- `/data` là đường dẫn volume được gắn **bên trong container Redis**.
- Nếu Redis thực sự ghi dữ liệu vào `/data`, volume có thể giữ các tệp này qua việc xóa/tạo lại container.

Khi `docker compose down` xóa container Redis, named volume vẫn có tên ổn định để `up` lần sau gắn lại. Với `down --volumes`, volume `cache_data` trong mục `volumes:` sẽ nằm trong phạm vi yêu cầu xóa.

**“Đã mount volume” không chứng minh ứng dụng có ghi đúng vào mount.** Nếu ứng dụng ghi vào `/tmp` thay vì `/data`, phần dữ liệu đó vẫn có thể mất cùng container ở cả hai cách `down`.

### 2.2. Anonymous volume: có dữ liệu nhưng không có tên logic ổn định

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - /scratch
~~~

Dòng `- /scratch` là một volume mount chỉ có **đường đích**, không cung cấp tên nguồn. Docker tạo một **anonymous volume** với tên ngẫu nhiên và gắn vào `/scratch`.

Cần ghi nhớ hai sự thật cùng lúc:

1. Khi container bị xóa bằng `docker compose down`, anonymous volume **không bị xóa mặc định**.
2. Vì nó không có tên ổn định trong mô hình Compose, lần `up` mới **không tự gắn lại volume cũ**; một anonymous volume mới có thể được tạo và file cũ không xuất hiện trong container mới.

Vì vậy, không thể kết luận “dữ liệu đã mất khỏi Docker Engine” chỉ vì `cat /scratch/file.txt` không còn thấy nội dung sau `down → up`. Dữ liệu có thể đang nằm trong **anonymous volume cũ không còn được tham chiếu**.

Nếu cần dữ liệu dễ sử dụng lại, nên chọn **named volume** hoặc bind mount có đường dẫn rõ ràng.

### 2.3. Bind mount: lưu vào đường dẫn host

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./host-data:/host-data
~~~

Đường dẫn `./host-data` được giải quyết dựa trên ngữ cảnh của Compose file. Nội dung `/host-data` mà container ghi sẽ nằm trong thư mục host tương ứng.

- `docker compose down` **không xóa** thư mục/file `./host-data`.
- `docker compose down --volumes` cũng **không xóa** thư mục/file này.
- Tuy nhiên, ứng dụng hoặc người dùng **vẫn có thể sửa/xóa** nội dung bind mount qua thao tác khác. `down -v` không xóa bind mount không có nghĩa bind mount tự động an toàn hoặc đã được backup.

Trên Docker Desktop, đường dẫn và quyền mount đi qua lớp tích hợp filesystem của hệ điều hành host; nếu có lỗi permission hoặc thư mục chưa được chia sẻ, cần xử lý riêng.

### 2.4. Lớp ghi của container: không được volume bảo vệ

Nếu chương trình lưu `/tmp/report.txt` mà `/tmp` **không có mount**, tệp nằm trong lớp ghi của container.

- `stop` giữ container nên tệp còn.
- `start` dùng lại container nên tệp có thể còn.
- `down` xóa container nên tệp không còn cùng container đó.
- `down --volumes` cũng xóa container nên tệp không còn.

Lựa chọn **có hay không có `--volumes` chỉ quyết định thêm việc xóa các Docker volumes thuộc phạm vi**; nó không bảo vệ dữ liệu trong container writable layer khi container bị gỡ.

### 2.5. External volume: có vòng đời riêng

~~~yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - shared_data:/data

volumes:
  shared_data:
    external: true
    name: shared-redis-data
~~~

Trong ví dụ này, volume có tên thực là `shared-redis-data` **phải tồn tại trước**; Compose không tự tạo volume external. Cả `down` lẫn `down --volumes` đều **không xóa** volume khai báo `external: true`.

Đừng nhầm `external: true` với `name:` đơn thuần:

~~~yaml
volumes:
  cache_data:
    name: shared-redis-data
~~~

Trong trường hợp **không có `external: true`**, `name:` chỉ định đúng tên vật lý, **không tự thêm tiền tố project**, nhưng volume vẫn là tài nguyên nằm trong phạm vi Compose quản lý. Nếu được khai báo ở mục `volumes:`, `down --volumes` có thể yêu cầu xóa volume đó. Dùng tên tường minh giống nhau ở nhiều project có nguy cơ chia sẻ dữ liệu và dọn nhầm; không coi `name:` là cơ chế bảo vệ volume khỏi xóa.

## 3. Bảng kết quả theo từng kiểu dữ liệu

Giả sử stack có đúng các mount đã khai báo, và lệnh được chạy trong **đúng project**.

| Nơi chứa dữ liệu | `stop → start` | `down → up` | `down --volumes → up` |
| --- | --- | --- | --- |
| Named volume `cache_data:/data` do Compose quản lý | Giữ | **Giữ, tự gắn lại** | **Bị xóa rồi tạo mới**, dữ liệu cũ mất nếu không khôi phục |
| Anonymous volume `/scratch` | Giữ | Volume cũ còn nhưng **không tự gắn lại**; thường thấy mount mới | Anonymous volume gắn container bị gỡ được **xóa**; lần `up` có mount mới |
| Bind mount `./host-data:/host-data` | Giữ | **Giữ**, cùng đường dẫn host | **Giữ**, không bị `down -v` xóa |
| File `/tmp/report.txt` ngoài các mount | Giữ | **Mất** vì container bị gỡ | **Mất** vì container bị gỡ |
| Volume `external: true` | Giữ | **Giữ** | **Giữ** vì do bên ngoài quản lý |

Cột `down → up` giả định project name, tên volume, các mount path và cấu hình nguồn dữ liệu vẫn nhất quán. Nếu thay `-p`, đổi `volumes.*.name` hoặc đổi đường dẫn mount, Compose có thể dùng volume khác; dữ liệu cũ chưa chắc đã mất, mà chỉ **không còn gắn vào đúng chỗ**.

### Vì sao `down --volumes` không nhất thiết “xóa sạch mọi volume của project”?

Cờ này có phạm vi cụ thể:

- Xóa **named volumes được khai báo trong phần `volumes:` của mô hình hiện tại**.
- Xóa **anonymous volumes đang gắn với các container mà `down` gỡ**.
- **Không xóa external volumes**.
- **Không tự dọn** mọi anonymous volume đã bị bỏ lại bởi những lần `down` trước; chúng không còn gắn với container đang bị gỡ.
- **Không tự xóa** volume cũ không còn được khai báo trong Compose model hiện tại chỉ vì tên của nó trông giống project.
- **Không xóa bind mount** hay mọi dữ liệu ở đường dẫn host.

Nếu một volume đang được container ngoài phạm vi lệnh sử dụng, Docker có thể từ chối thao tác xóa do volume đang được dùng. Điều đó không thay đổi yêu cầu phải xác minh chủ sở hữu và backup trước khi đưa ra lệnh phá hủy dữ liệu.

## 4. Sơ đồ vòng đời của một named volume

~~~mermaid
flowchart TD
    A["compose.yaml<br/>volumes: cache_data:"] --> B["docker compose up -d"]
    B --> C["Container Redis + volume dữ liệu"]
    C --> D{"Lệnh dọn?"}
    D -->|"docker compose stop"| E["Giữ container, network, volume"]
    E --> F["docker compose start"]
    F --> C
    D -->|"docker compose down"| G["Gỡ container và network<br/>Giữ cache_data"]
    G --> H["docker compose up -d"]
    H --> I["Container mới gắn lại<br/>cache_data cũ"]
    I --> C
    D -->|"docker compose down --volumes"| J["Gỡ container/network<br/>và yêu cầu xóa cache_data"]
    J --> K["docker compose up -d"]
    K --> L["Tạo volume mới<br/>Không có dữ liệu cũ"]
~~~

Đây là cơ sở để lựa chọn cách dọn:

- **Muốn cập nhật container, giữ database:** dùng `down` không có `-v` hoặc để `up` quản lý recreate phù hợp.
- **Muốn reset dữ liệu test:** cân nhắc `down -v` **chỉ sau khi** xác nhận phạm vi và dữ liệu có thể mất.
- **Muốn giữ cả container để khởi động lại nhanh:** dùng `stop/start`.

## 5. Cú pháp và các tùy chọn dễ nhầm

### `down` bình thường

~~~bash
docker compose down
~~~

Compose dừng và gỡ các container service trong mô hình hiện tại cùng network thông thường do project quản lý. Nó **giữ lại named volume** và anonymous volume theo mặc định, nhưng anonymous volume cũ không có định danh tự động để lần `up` mới gắn lại.

### `down --volumes` / `down -v`

~~~bash
docker compose down --volumes
# Tương đương:
docker compose down -v
~~~

Ngoài việc dừng/gỡ container và network, Compose xóa các volumes thuộc phạm vi cờ. Đây **không phải** một lệnh “chỉ dọn network” và không nên dùng theo thói quen khi dữ liệu cần bảo toàn.

### `down --remove-orphans` là chuyện khác

~~~bash
docker compose down --remove-orphans
~~~

Tùy chọn này thêm việc gỡ container của những service **không còn được định nghĩa trong mô hình hiện tại** nhưng thuộc cùng Compose project. Nó **không đồng nghĩa** `--volumes`. Nếu kết hợp các cờ:

~~~bash
docker compose down --remove-orphans --volumes
~~~

thì vừa có rủi ro xóa orphan containers, vừa có rủi ro xóa volumes theo phạm vi `--volumes`. Phải đánh giá **cả hai** loại tác động, nhất là khi tổ hợp `-f` và profiles thay đổi.

### `down --rmi` cũng độc lập

~~~bash
docker compose down --rmi local
~~~

`--rmi` điều khiển việc xóa image theo chế độ được hỗ trợ, **không tương đương với `--volumes`**. Cách xử lý image không bảo đảm dữ liệu volume sẽ được giữ hay xóa theo ý muốn; đừng dùng tên cờ gần giống nhau để suy đoán tác dụng.

### `docker compose up -V` khác `down -v`

`up -V` (hay `up --renew-anon-volumes`) yêu cầu tạo lại **anonymous volumes** thay vì lấy dữ liệu từ container cũ khi Compose tái tạo container. Nó **không phải** cách xóa named volume như `down --volumes`. Nếu mục tiêu là giữ database trong named volume, đừng nhầm hai loại dữ liệu này.

## 6. Trước khi xóa: xác định đúng project và đúng volume

Đầu vào của một lệnh `down` bao gồm **Docker context, project name, danh sách Compose files, profiles và biến môi trường**. Nếu lúc `up` dùng `-p store_dev` nhưng khi `down` lại bỏ `-p`, bạn có thể thao tác vào project khác hoặc nghĩ rằng dữ liệu biến mất.

### Kiểm tra chỉ đọc

~~~bash
docker context show
docker compose ls --all
docker compose -p store_dev config --quiet
docker compose -p store_dev config --volumes
docker compose -p store_dev config
docker compose -p store_dev ps -a
~~~

- `config --volumes` hiển thị **tên logical volumes được khai báo trong mô hình**; chưa phải bằng chứng tất cả dữ liệu chỉ nằm ở những volume đó.
- `config` toàn bộ giúp phát hiện `volumes:`, `external: true`, `name:`, bind mounts, mount path của service và giá trị nội suy.
- `ps -a` hiển thị container của service kể cả khi đã dừng; dùng để xác nhận đang quản lý đúng project.
- Nếu stack được khởi động bằng nhiều tệp `-f`, `--profile` hoặc `--env-file`, hãy dùng **đúng các tùy chọn đó** khi kiểm tra và dọn.

### Xem volume thật trên Docker Engine

~~~bash
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=store_dev"
~~~

Compose thường gắn nhãn `com.docker.compose.project` và `com.docker.compose.volume` cho **named volumes do Compose quản lý**. Volume external hoặc anonymous có thể không xuất hiện trong bộ lọc này theo cách bạn kỳ vọng. Vì vậy **không dùng duy nhất kết quả filter nhãn** để khẳng định đã thấy toàn bộ dữ liệu.

Sau khi biết tên volume vật lý, kiểm tra:

~~~bash
docker volume inspect store_dev_cache_data
~~~

Đây chỉ là **tên ví dụ**, thay bằng tên thật. Lệnh inspect hiển thị `Name`, `Driver`, `Mountpoint`, nhãn và thuộc tính khác của volume; đường `Mountpoint` là nơi Docker quản lý dữ liệu, không phải đường dẫn nên thao tác/xóa trực tiếp bằng shell host.

### Xem chính xác mount của container

Nếu còn container hoạt động, lấy ID:

~~~bash
docker compose -p store_dev ps -q cache
~~~

Với ID thực tế đã nhận được:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination .Source}}{{end}}' <CONTAINER_ID>
~~~

Khi đọc kết quả:

- `Type=volume`, `Name=store_dev_cache_data`, `Destination=/data`: named volume Redis.
- `Type=volume`, `Name=<chuoi-ngau-nhien>`, `Destination=/scratch`: anonymous volume.
- `Type=bind`, `Destination=/host-data`: bind mount, xem `Source` để biết thư mục host thật.

**Chỉ thay placeholder sau khi đã quan sát ID/tên thật**. Không chạy lệnh xóa theo chuỗi tên suy đoán.

## 7. Lab: chứng minh `down` và `down --volumes` bằng dữ liệu thật

Lab này tạo một stack hai service:

- **`cache`** dùng Redis, bật AOF và gắn **named volume `cache_data`** vào `/data`, có healthcheck.
- **`writer`** dùng Alpine, gắn một **anonymous volume** tại `/scratch` và một **bind mount** tại `/host-data`, chờ Redis healthy trước khi khởi động.

Ta sẽ ghi ba loại dữ liệu rồi so sánh hai lần dọn.

**Yêu cầu:** Docker Engine/Desktop hoạt động, `docker compose version` chạy được, image Redis/Alpine có thể được tải. Tạo một thư mục **riêng cho lab**, tránh dùng project name trùng môi trường khác. Không dùng dữ liệu thật.

### Bước 1: Tạo thư mục lab và `compose.yaml`

Tạo thư mục `host-data` bên cạnh `compose.yaml` (có thể dùng `mkdir host-data`). Điều này giúp nhìn thấy bind mount rõ ràng.

~~~text
down-volumes-lab/
├── compose.yaml
└── host-data/
~~~

Tạo `compose.yaml`:

~~~yaml
name: down-volumes-lab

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
      retries: 5

  writer:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do sleep 60; done"]
    volumes:
      - /scratch
      - ./host-data:/host-data
    depends_on:
      cache:
        condition: service_healthy

volumes:
  cache_data:
~~~

Trong lab không publish cổng Redis ra host; service `writer` cũng không cần cổng host. Vì hai service cùng mạng mặc định của project, có thể dùng hostname `cache` nếu ứng dụng muốn truy cập Redis. Tuy nhiên `writer` ở đây chỉ phục vụ **quan sát mount**, không thực hiện logic Redis.

**Lưu ý về dữ liệu Redis:** lệnh `--appendonly yes` bật Redis AOF; image Redis chính thức dùng `/data` cho dữ liệu. Các phép thử còn gọi `SAVE` để ghi snapshot, giúp quan sát rõ dữ liệu tồn tại trên volume qua lần tạo lại container. Đây không phải thay thế cho backup production.

### Bước 2: Kiểm tra cấu hình và khởi động

~~~bash
docker compose config --quiet
docker compose config --volumes
docker compose config
docker compose up -d
docker compose ps
~~~

`config --volumes` dự kiến liệt kê tên logical `cache_data`. Phần `services.writer.volumes` trong `config` còn cho thấy các mount `/scratch` và `/host-data`.

Compose tạo network mặc định cho project, named volume `down-volumes-lab_cache_data` và một anonymous volume có tên ngẫu nhiên gắn vào `writer`.

### Bước 3: Ghi dữ liệu vào ba kiểu lưu trữ

Ghi Redis:

~~~bash
docker compose exec cache redis-cli PING
docker compose exec cache redis-cli SET lesson_key "named-volume-survives"
docker compose exec cache redis-cli SAVE
docker compose exec cache redis-cli GET lesson_key
~~~

Kết quả kỳ vọng: `PONG`, `OK`, `OK`, `"named-volume-survives"`.

Ghi tệp vào anonymous volume và bind mount:

~~~bash
docker compose exec writer sh -c "echo anonymous-first > /scratch/run.txt"
docker compose exec writer sh -c "echo bind-kept > /host-data/keep.txt"

docker compose exec writer cat /scratch/run.txt
docker compose exec writer cat /host-data/keep.txt
~~~

Hai lệnh `cat` lần lượt in `anonymous-first` và `bind-kept`.

**Ghi chú:** Bạn có thể mở `host-data/keep.txt` ngay trên host để xem nội dung. Ngược lại, không nên thao tác trực tiếp vào thư mục quản lý nội bộ của Docker named/anonymous volume qua host.

### Bước 4: Ghi nhận volume trước khi dọn

~~~bash
docker volume ls --filter "label=com.docker.compose.project=down-volumes-lab"
docker volume inspect down-volumes-lab_cache_data
docker compose ps -q writer
~~~

Từ container ID `writer`, kiểm tra các mount:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <WRITER_CONTAINER_ID>
~~~

Bạn nên thấy:

~~~text
volume  <anonymous-volume-name>   /scratch
bind                                 /host-data
~~~

Thứ tự dòng và khoảng trắng là ví dụ; `Name` của bind mount có thể rỗng. **Ghi lại tên thật của anonymous volume** gắn tại `/scratch` để đối chiếu sau lần `down`. Không dùng tên mẫu trong các lệnh tiếp theo.

### Bước 5: Chạy `down` **không** có `--volumes`

~~~bash
docker compose down
docker compose ps -a
docker volume inspect down-volumes-lab_cache_data
~~~

Kỳ vọng:

1. Container `cache` và `writer` cùng network mặc định bị gỡ theo phạm vi Compose.
2. `docker compose ps -a` không còn hai container service hiện tại.
3. Lệnh inspect named volume `down-volumes-lab_cache_data` **vẫn thành công**.
4. `host-data/keep.txt` trên host vẫn còn.
5. Anonymous volume đã ghi tên ở bước 4 **vẫn có thể tồn tại** dù không còn container dùng nó.

Để xác nhận ý thứ năm, dùng:

~~~bash
docker volume inspect <TEN_ANONYMOUS_VOLUME_DA_GHI>
~~~

Nếu volume vẫn tồn tại, lệnh trả metadata; nó không cho phép suy ra rằng lần `up` tiếp theo sẽ tự tìm về volume đó.

### Bước 6: Dựng lại sau `down` để xem dữ liệu nào được gắn lại

~~~bash
docker compose up -d

docker compose exec cache redis-cli GET lesson_key
docker compose exec writer cat /host-data/keep.txt
docker compose exec writer sh -c "if test -e /scratch/run.txt; then echo found-old-file; else echo new-anonymous-volume; fi"
~~~

Kết quả dự kiến:

| Vị trí | Kết quả |
| --- | --- |
| Redis trong named volume `cache_data` | `"named-volume-survives"` |
| Bind mount `host-data/keep.txt` | `bind-kept` |
| Anonymous mount `/scratch/run.txt` | `new-anonymous-volume` — không tự gắn lại volume cũ |

Đừng hiểu `new-anonymous-volume` là Docker vừa xóa volume cũ. Volume cũ có thể vẫn tồn tại trên host với tên ngẫu nhiên nhưng **không được tự tái gắn**.

Đây là điểm khác nhau giữa **tồn tại vật lý** và **có được tái sử dụng tự động**. Với dữ liệu quan trọng, anonymous volume không phù hợp làm nơi lưu trữ duy nhất.

### Bước 7: Chuẩn bị dữ liệu để kiểm chứng `down --volumes`

Ghi thêm vào **container mới**:

~~~bash
docker compose exec cache redis-cli SET lesson_key "will-be-removed"
docker compose exec cache redis-cli SAVE
docker compose exec writer sh -c "echo anonymous-second > /scratch/run.txt"
docker compose exec writer cat /scratch/run.txt
~~~

Kiểm tra ID `writer` mới và ghi nhận tên anonymous volume **hiện đang gắn** vào `/scratch`:

~~~bash
docker compose ps -q writer
docker inspect --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}' <WRITER_CONTAINER_ID_MOI>
~~~

Tên này thường **khác tên anonymous volume đã ghi trước lần `down` đầu tiên**.

### Bước 8: Thực hiện `down --volumes` — chỉ trong lab

Sau khi xác nhận đây là project lab và dữ liệu Redis có thể xóa:

~~~bash
docker compose down --volumes
~~~

Tương đương:

~~~bash
docker compose down -v
~~~

**Chỉ chạy một trong hai dòng, không cần chạy cả hai để “xóa kỹ hơn”.**

Kiểm tra:

~~~bash
docker compose ps -a
docker volume inspect down-volumes-lab_cache_data
~~~

Lệnh inspect named volume **dự kiến thất bại** (thường báo không tìm thấy volume). Đây là kết quả mong muốn khi đã chọn xóa dữ liệu của lab.

Nếu đã ghi lại tên anonymous volume **được gắn ở bước 7**, thử:

~~~bash
docker volume inspect <TEN_ANONYMOUS_VOLUME_O_BUOC_7>
~~~

Lệnh dự kiến cũng thất bại vì anonymous volume này thuộc container bị gỡ cùng `--volumes`.

**Nhưng** anonymous volume cũ đã tách khỏi container ở bước 5 có thể **vẫn còn tồn tại**. `down --volumes` không duyệt và xóa toàn bộ volume không còn dùng trên Docker Engine.

Cuối cùng, `host-data/keep.txt` trên host vẫn phải có nội dung `bind-kept`: bind mount **không thuộc đối tượng bị xóa** của cờ `--volumes`.

### Bước 9: Dựng lại để xác nhận named volume đã bị reset

~~~bash
docker compose up -d
docker compose exec cache redis-cli GET lesson_key
docker compose exec writer cat /host-data/keep.txt
~~~

Kết quả dự kiến:

- `GET lesson_key` trả `(nil)`, vì Redis chạy với **named volume mới** không còn dữ liệu cũ.
- File `host-data/keep.txt` vẫn là `bind-kept`.
- `/scratch` lại là một anonymous volume mới.

Kết thúc lab, nếu không muốn giữ volume Redis mới tạo:

~~~bash
docker compose down --volumes
~~~

**Không chạy `docker volume prune` để “dọn nốt” nếu chưa đánh giá tài nguyên của các dự án khác.** Prune tác động rộng trên Docker Engine; volume anonymous cũ không còn dùng phải được nhận diện riêng nếu cần xóa có chủ đích. File `host-data/keep.txt` vẫn là file host và không bị Compose xóa.

## 8. Khi nào nên dùng lệnh nào?

| Nhu cầu | Lệnh phù hợp | Vì sao |
| --- | --- | --- |
| Tạm dừng dịch vụ, muốn `start` lại chính container đó | `docker compose stop` | Giữ container, writable layer, network và volume |
| Tắt stack dev cuối ngày nhưng giữ Redis/PostgreSQL | `docker compose down` | Gỡ container/network; giữ named volume |
| Áp dụng thay đổi image/config, muốn giữ dữ liệu | `docker compose up -d` với cấu hình đúng | Compose có thể tạo lại container mà giữ mount phù hợp |
| Reset database test hoàn toàn khi được phép hủy dữ liệu | `docker compose down --volumes` | Xóa named volume trong model và anonymous volume gắn container |
| Xóa container service đã bỏ khỏi YAML | Xem xét `--remove-orphans` sau kiểm tra | Đây là vấn đề orphan, **khác với xóa volume** |
| Dùng external volume phục vụ nhiều stack | Không xóa qua `down -v`; quản lý riêng theo chính sách | Compose không sở hữu vòng đời external volume |
| Muốn dọn image/cache build | Dùng công cụ image/build riêng có kiểm soát | Không liên quan trực tiếp đến dữ liệu volume |

**CI/integration test:** `down -v` hữu ích để mỗi lượt test bắt đầu từ dữ liệu trống, nhưng chỉ khi project name riêng, không dùng volume chung và toàn bộ dữ liệu test có thể bỏ. Nếu CI chạy đồng thời nhiều job trên cùng Engine, phải đặt project name duy nhất để tránh ảnh hưởng lẫn nhau.

**Dev cá nhân:** `down` là lựa chọn mặc định an toàn hơn khi giữ database, nhưng không thay thế backup. Volume vẫn có thể bị xóa bởi lệnh khác, lỗi phần cứng, sai Docker context hoặc chính ứng dụng.

**Staging/production:** không chọn `down -v` như bước vận hành thường lệ. Trước mọi thao tác phá hủy, cần chủ sở hữu xác nhận, backup/restore đã kiểm tra và kế hoạch rollback phù hợp.

## 9. Những điều `down -v` không tự giải quyết

### 9.1. Volume được đặt tên chung giữa nhiều project

Giả sử hai Compose project dùng:

~~~yaml
volumes:
  database_data:
    name: central-database-volume
~~~

Đây là **tên vật lý chung** trên Docker Engine, không có tiền tố project. Nếu không có `external: true`, một project chạy `down -v` có thể yêu cầu xóa volume đó theo mô hình của mình. Nếu volume đang được container khác sử dụng, Docker có thể từ chối xóa; nếu không còn container gắn, vẫn có rủi ro mất dữ liệu ngoài ý muốn.

Cách phòng tránh: dùng named volume có tên tự sinh theo project cho các bản sao độc lập, hoặc dùng `external: true` với quy trình sở hữu và backup riêng khi thực sự cần volume dùng chung.

### 9.2. Thay project name làm dữ liệu “biến mất”

~~~bash
docker compose -p dev_alpha up -d
docker compose -p dev_alpha down
docker compose -p dev_beta up -d
~~~

Project `dev_beta` thường tạo named volume **khác** với `dev_alpha`. Nếu Redis ở beta trả `(nil)`, không thể kết luận dữ liệu của alpha đã bị xóa; cần kiểm tra đúng volume `dev_alpha_cache_data`. Trước khi gọi `down -v`, hãy xác nhận **project name**.

### 9.3. Đổi tên volume hoặc đổi Compose file

Nếu trước đây volume tên `old_db`, sau đó YAML đổi thành `db_data`, một `down -v` chạy theo mô hình **mới** không nhất thiết bao quát named volume cũ không còn khai báo. Điều này có thể để lại tài nguyên cần quản lý riêng, nhưng cũng là lý do **không suy đoán tên volume để xóa hàng loạt**.

Khi có nhiều file Compose, profiles hoặc `-f` khác nhau, hãy kiểm tra `docker compose config` ở **đúng bộ cấu hình** trước khi dọn.

### 9.4. Named volume không tự bảo đảm backup hay tương thích ứng dụng

Khi nâng phiên bản Redis/PostgreSQL hoặc đổi cấu trúc thư mục dữ liệu:

- Volume có thể vẫn tồn tại, nhưng image mới có thể cần migration hoặc từ chối đọc dữ liệu cũ.
- Healthcheck healthy không chứng minh toàn bộ dữ liệu đã khôi phục đúng.
- Nếu ứng dụng sử dụng đường mount mới, có thể đang đọc **volume khác** hoặc dữ liệu mới.
- `down -v` không phải công cụ sửa lỗi dữ liệu; nó chỉ xóa tài nguyên được chỉ định.

Hãy tách **backup, migration, kiểm thử phục hồi** khỏi thao tác dọn container.

### 9.5. Anonymous volume bị bỏ lại

Sau nhiều lần `down` không có `-v`, các anonymous volume không còn gắn với container có thể tích lũy. `down -v` của lần chạy sau **không tự động gom mọi volume cũ** để xóa. Việc kiểm kê và giải phóng volume không sử dụng cần được thực hiện theo chính sách riêng, có kiểm tra tên/nhãn/nguồn gốc.

Lệnh `docker volume prune` hoặc `docker system prune --volumes` có **phạm vi Docker Engine rộng hơn** một Compose project. Không sử dụng như cách thay thế vô điều kiện cho `docker compose down`.

## 10. Quy trình an toàn trước khi xóa volume

Khi thấy yêu cầu “reset môi trường”, hãy thực hiện theo thứ tự:

1. **Xác nhận Docker context**: đang kết nối đúng máy/Engine hay không?
2. **Xác nhận project name**: có dùng `-p`, `COMPOSE_PROJECT_NAME` hoặc `name:` không?
3. **Xác nhận Compose model**: đúng file `-f`, profile, nguồn biến nội suy và mục `volumes:`?
4. **Xác định mọi mount liên quan**: named, anonymous, bind, external và writable layer; dữ liệu thực tế đang nằm ở đâu?
5. **Xác nhận quyền xóa**: đây là dữ liệu test có thể tái tạo hay dữ liệu cần giữ? Có project khác cùng dùng volume không?
6. **Backup và thử khôi phục nếu cần**: ưu tiên cơ chế của database/ứng dụng. Một bản copy ngẫu nhiên khi database đang ghi chưa chắc nhất quán.
7. **Chọn lệnh nhỏ nhất đáp ứng nhu cầu**: `stop`, `down` hay `down --volumes`; không thêm `-v` vì thói quen.
8. **Đọc kết quả và xác minh sau lệnh**: `docker volume inspect`, `docker volume ls` và phép thử ứng dụng phù hợp.

Một bộ lệnh kiểm tra trước khi quyết định:

~~~bash
docker context show
docker compose ls --all
docker compose config --quiet
docker compose config --volumes
docker compose config
docker compose ps -a
docker volume ls
~~~

Đây **không phải dry run của `down -v`**: các lệnh chỉ giúp kiểm tra phạm vi. Docker Compose không có một chế độ dry-run phổ quát bảo đảm dự báo hết mọi hệ quả dữ liệu của việc xóa volume. Phải hiểu chính xác mô hình và tài nguyên thật.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| `down` rồi `up` Redis vẫn có dữ liệu | Named volume được giữ và gắn lại | Hành vi bình thường; xem `volumes:`, `docker volume inspect` |
| `down --volumes` rồi Redis trống | Named volume bị xóa, lần `up` tạo mới | Dự kiến nếu reset lab; khôi phục backup nếu mất dữ liệu thật |
| File ở `/scratch` mất sau `down → up` dù không dùng `-v` | Anonymous volume cũ không tự gắn lại | Kiểm tra mount/volume cũ; dùng named volume để lưu lâu dài |
| File ở `./host-data` vẫn tồn tại sau `down -v` | Đây là bind mount, không phải volume Compose sẽ xóa | Không coi đây là lỗi; quản lý thư mục host riêng |
| External volume vẫn còn sau `down -v` | `external: true` trao quyền sở hữu vòng đời cho bên ngoài | Quản lý bằng quy trình riêng; không tự xóa |
| `down -v` không xóa một volume cũ có nhãn project | Volume không còn trong `volumes:` hiện tại hoặc đã bị tách khỏi container | Đối chiếu model cũ/mới, mount, nhãn và chủ sở hữu |
| Volume không xóa được vì `volume is in use` | Container khác vẫn gắn volume | Kiểm tra container sử dụng; không ép xóa khi chưa hiểu quyền sở hữu |
| Đổi `-p` làm app khởi động như dữ liệu trống | Named volume mới được tạo cho project mới | Kiểm tra cả project và tên volume thật trước khi kết luận mất dữ liệu |
| `down` giữ volume nhưng database vẫn lỗi | Ứng dụng ghi sai path, thay image, migration hoặc permission | Kiểm tra logs, mount path, schema và backup |
| `down -v` rồi file trong image vẫn còn | File gốc nằm trong image hoặc được tạo lại khi startup | Phân biệt image layer với dữ liệu đã ghi vào volume |
| `docker volume ls` nhiều volume tên lạ | Có thể là anonymous volumes từng gắn container | Kiểm tra `docker volume inspect`; tránh dọn tràn lan |
| Cần khôi phục dữ liệu đã xóa bởi `down -v` | Volume đã bị xóa, không có undelete đáng tin cậy | Dùng backup đã kiểm tra nếu có; tránh tiếp tục ghi đè tài nguyên ngoài ý muốn |

### Phân biệt “không thấy dữ liệu” và “dữ liệu đã bị xóa”

Để chẩn đoán chính xác, hỏi:

- Volume còn tồn tại theo `docker volume inspect` không?
- Container mới đang mount **đúng volume cũ** không?
- Ứng dụng ghi vào đúng đường dẫn đó không?
- Dữ liệu có thể đã được copy/khởi tạo lại từ image khi tạo volume trống không?
- Có thay đổi project name, thư mục hoặc file Compose khiến mount source khác trước không?

Chỉ sau khi kiểm tra các điểm này mới nên kết luận dữ liệu thực sự đã bị xóa bởi một lệnh có `--volumes`.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Sau `docker compose down`, named volume `cache_data` khai báo ở top-level `volumes:` có bị xóa theo mặc định không?  
**Đáp án:** Không. Container/network thông thường bị gỡ, nhưng named volume vẫn tồn tại.

**Câu 2.** `docker compose down -v` khác `docker compose down --volumes` không?  
**Đáp án:** Không. `-v` là tên rút gọn của `--volumes` cho cùng lệnh.

**Câu 3.** Khi `down --volumes`, những loại volume nào thuộc phạm vi xóa?  
**Đáp án:** Named volumes khai báo trong top-level `volumes:` của mô hình hiện tại và anonymous volumes gắn vào container bị gỡ. External volume không bị xóa.

**Câu 4.** Vì sao một file trong anonymous volume biến mất khỏi container mới sau `down → up` dù không dùng `--volumes`?  
**Đáp án:** Anonymous volume cũ không tự được gắn lại. Nó có thể vẫn tồn tại trên Docker Engine nhưng container mới nhận volume khác.

**Câu 5.** `down -v` có xóa file trong thư mục host `./uploads` được bind vào container không?  
**Đáp án:** Không tự xóa. Bind mount được quản lý như đường dẫn host, không nằm trong phạm vi xóa của `down -v`.

**Câu 6.** File `/tmp/result.json` không gắn volume có còn sau `down` không?  
**Đáp án:** Không. Container bị xóa thì lớp ghi của container cũng mất, dù không có `-v`.

**Câu 7.** Một volume có `name: shared-db` nhưng **không có** `external: true`. Nó có được bảo vệ khỏi `down -v` không?  
**Đáp án:** Không. `name:` chỉ đặt tên thật; volume có thể vẫn thuộc phạm vi xóa của Compose.

**Câu 8.** Một project chuyển từ `-p dev_a` sang `-p dev_b` và Redis trả `(nil)`. Có kết luận volume của `dev_a` đã bị xóa không?  
**Đáp án:** Không. Thường là project mới dùng named volume khác; phải kiểm tra volume cũ.

**Câu 9.** Muốn giữ container để `start` lại, nên dùng `stop` hay `down`?  
**Đáp án:** `stop`, vì `down` gỡ container và network thông thường.

**Câu 10.** Có thể dùng `down -v` làm bước cleanup định kỳ trên production database không?  
**Đáp án:** Không nên. Đây là thao tác có thể xóa dữ liệu; production cần quy trình backup, migration, ownership và phê duyệt rõ ràng.

**Ghi nhớ:** `down` gỡ **container + network** nhưng giữ named volumes; `down --volumes` còn yêu cầu xóa **named volumes được khai báo + anonymous volumes đang gắn**. Bind mounts và external volumes vẫn do cơ chế khác quản lý; dữ liệu trong lớp ghi container bị mất ở **cả hai** cách `down`.

## Tài liệu tham khảo

- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): phạm vi mặc định, `-v/--volumes`, `--remove-orphans`, external networks/volumes và lưu ý anonymous volumes.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/tạo lại container và cơ chế giữ mounted volumes.
- Docker Docs — [Compose file reference: Volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes, `external`, `name`, labels và chia sẻ volume.
- Docker Docs — [Docker storage: Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, mount và vòng đời.
- Docker Docs — [Docker storage: Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths và những tác động khi container ghi file.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--volumes` để xem tên logical volumes trong mô hình.
- Docker Docs — [`docker volume inspect`](https://docs.docker.com/reference/cli/docker/volume/inspect/) và [`docker volume ls`](https://docs.docker.com/reference/cli/docker/volume/ls/): xác minh volumes trước/sau dọn.
- Docker Docs — [Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): khác biệt giữa cleanup có phạm vi project và prune ở cấp Engine.
