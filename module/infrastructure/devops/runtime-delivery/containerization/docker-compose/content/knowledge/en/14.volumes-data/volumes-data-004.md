# Hiểu tên volume theo project và ảnh hưởng của thay đổi tên project

## 1. Bài toán: đổi project name, dữ liệu biến đi đâu?

Bạn có một stack Docker Compose gồm API và PostgreSQL. Hôm qua, chạy `docker compose up -d` vẫn thấy đầy đủ bảng và bản ghi; hôm nay đổi tên thư mục dự án, đổi `name:` trong Compose hoặc chạy thêm `-p staging`, rồi khởi động lại stack. Database vẫn báo “ready to accept connections” nhưng ứng dụng lại thấy **database rỗng như lần đầu cài đặt**.

Một khả năng rất thường gặp là: **Compose đã tạo và gắn một named volume mới**, bởi volume mặc định được đặt tên theo **Compose project**. Dữ liệu cũ thường vẫn nằm trong volume thuộc project cũ, chứ không tự biến mất. Tuy nhiên, dữ liệu **có thể bị mất thật** nếu người vận hành xóa nhầm volume bằng `down -v`, `docker volume rm` hoặc thao tác dọn dẹp khác.

Trong chương **Volume và dữ liệu** của module **DEVOPS_DOCKER_COMPOSE**, bài này giúp bạn hiểu:

- Vì sao một khai báo logic `volumes: data:` có thể tạo ra các volume vật lý như `catalog-dev_data` và `catalog-it_data`.
- Project name được chọn như thế nào và khi đổi tên, những tài nguyên nào sẽ thay đổi theo.
- Tại sao `docker compose down` thường giữ dữ liệu, còn `down -v` có thể xóa dữ liệu.
- Khi nào nên để Compose tự đặt tên volume, khi nào nên dùng `name:` hay `external: true`.
- Cách kiểm tra, tách môi trường dev/test, tái sử dụng volume cũ hoặc di chuyển dữ liệu an toàn khi đổi project.

Đây là kỹ năng nền tảng khi dùng Docker Compose dựng stack nhiều container có service, network, biến môi trường, healthcheck, secrets và dữ liệu bền vững trong phát triển hoặc kiểm thử tích hợp.

> **Câu quan trọng nhất:** **đổi project name không tự đổi tên volume đang có và cũng không tự di chuyển dữ liệu**. Compose thường nhìn thấy một tên volume vật lý mới, tạo nó nếu chưa tồn tại rồi mount vào container mới.

## 2. Phân biệt tên logic của volume và tên vật lý trên Docker Engine

Giả sử `compose.yaml`:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Có **hai tầng tên**:

1. `db_data` trong `services.db.volumes` và `volumes.db_data` là **khóa logic** của Compose model, dùng để liên kết service tới khai báo volume.
2. Tên vật lý trong Docker Engine thường được Compose tạo theo quy tắc **`<project>_<volume-key>`**. Ví dụ project `catalog-dev` sẽ có volume `catalog-dev_db_data`.

Sơ đồ:

```mermaid
flowchart TD
    Y["compose.yaml<br/>volumes: db_data"]
    D["Docker Engine"]
    P1["Project catalog-dev"]
    P2["Project catalog-it"]
    C1["Container db của catalog-dev"]
    C2["Container db của catalog-it"]
    V1["Named volume<br/>catalog-dev_db_data"]
    V2["Named volume<br/>catalog-it_db_data"]
    Y --> P1
    Y --> P2
    P1 --> C1
    P2 --> C2
    D --> V1
    D --> V2
    C1 -->|"mount /var/lib/postgresql/data"| V1
    C2 -->|"mount /var/lib/postgresql/data"| V2
```

Hai project dùng **cùng một tệp Compose**, cùng tên service `db`, cùng khóa `db_data` và thậm chí cùng image PostgreSQL. Nhưng theo quy tắc đặt tên mặc định, chúng nhận **hai named volume khác nhau** trên cùng Docker Engine.

### Các khái niệm không được trộn lẫn

| Khái niệm | Ví dụ | Đóng vai trò gì? |
|---|---|---|
| Compose project name | `catalog-dev` | Định danh một instance ứng dụng Compose trên một Engine. |
| Volume key trong Compose | `db_data` | Tên logic dùng trong YAML để service tham chiếu. |
| Tên volume vật lý | `catalog-dev_db_data` | Tên mà Docker Engine dùng để nhận diện named volume. |
| Mount destination | `/var/lib/postgresql/data` | Đường dẫn **trong container** nơi filesystem của volume xuất hiện. |
| Image | `postgres:17-alpine` | Khuôn mẫu tạo container, không phải nơi lưu dữ liệu database lâu dài. |
| Docker context/Engine | `desktop-linux` hoặc một Engine staging | Xác định **bộ tài nguyên Docker nào** đang được thao tác. |

**Tên volume vật lý không phải đường dẫn filesystem trên host.** Docker volume driver quyết định cách lưu và gắn dữ liệu thực tế; Docker Desktop và remote Engine có thể lưu volume trong VM hoặc host khác. Để quản lý volume, ưu tiên Docker CLI thay vì tự sửa thư mục nội bộ `/var/lib/docker/volumes`.

## 3. Project name được chọn như thế nào?

Để biết volume mới sẽ mang tên gì, trước hết phải biết **project name hiệu lực**. Docker Compose thường chọn theo thứ tự ưu tiên từ cao xuống thấp:

1. `docker compose -p NAME ...` hoặc `--project-name NAME`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Khóa `name:` ở cấp cao nhất của Compose model; khi ghép nhiều tệp `-f`, giá trị `name` cuối cùng có thể được sử dụng.
4. Tên thư mục project chứa cấu hình Compose (hoặc thư mục tệp Compose đầu tiên khi có nhiều `-f`).
5. Tên thư mục làm việc hiện tại trong trường hợp không chỉ định cấu hình bằng tệp.

Ví dụ:

```yaml
name: inventory

services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - results:/results

volumes:
  results: {}
```

| Lệnh/cách chạy | Project name hiệu lực | Tên volume mặc định |
|---|---|---|
| `docker compose up -d` | `inventory` | `inventory_results` |
| `docker compose -p inventory-dev up -d` | `inventory-dev` | `inventory-dev_results` |
| `COMPOSE_PROJECT_NAME=inventory-ci docker compose up -d` | `inventory-ci` | `inventory-ci_results` |
| Bỏ root `name:` và các cơ chế ghi đè | Thường lấy tên thư mục project | `<project-directory>_results` |

Dòng lệnh đặt biến môi trường ở đầu chỉ minh họa cú pháp **Bash**; PowerShell có cú pháp riêng. Dùng `-p` là cách rõ ràng nhất khi muốn chủ động chọn project cho một lần chạy cụ thể.

Khi chuyển thư mục repository hoặc đổi tên thư mục cha, project name **chỉ thay đổi vì thư mục** nếu bạn đang dựa vào quy tắc tên thư mục; nếu đã dùng `-p` hoặc root `name:` ổn định, đổi thư mục không nhất thiết đổi project.

### Project name phải hợp lệ

Theo quy tắc Docker Compose, project name chỉ gồm chữ thường `a-z`, chữ số `0-9`, `-`, `_`, và bắt đầu bằng chữ thường hoặc số. Chẳng hạn `billing_dev` và `billing-it` hợp lệ. Đừng đưa tên branch Git chứa `/`, ký tự hoa hay khoảng trắng thẳng vào `-p` mà không chuẩn hóa.

### Không chỉ volume đổi tên

Khi thay project name từ `catalog-dev` sang `catalog-it` trên **cùng Engine**, Compose thường tạo nhóm tài nguyên mới:

| Tài nguyên | Project cũ | Project mới |
|---|---|---|
| Container service `db` | `catalog-dev-db-1` (tên V2 thường gặp) | `catalog-it-db-1` |
| Default network | `catalog-dev_default` | `catalog-it_default` |
| Named volume `db_data` | `catalog-dev_db_data` | `catalog-it_db_data` |
| Image `postgres:17-alpine` | Có thể dùng chung kho image của Engine | Có thể dùng chung image |
| Bind mount `./data:/data` | Phụ thuộc đường dẫn nguồn trên host | **Không tự thêm prefix project** |
| Host port `8080` | Thuộc không gian cổng host | Có thể **xung đột** khi hai project cùng publish |

Vì vậy, **project khác tên là ranh giới quản lý tài nguyên mặc định**, không phải ranh giới an ninh tuyệt đối. Các project có thể chia sẻ host port, host filesystem, image và tài nguyên dùng chung nếu được cấu hình theo cách đó.

## 4. Cơ chế volume bền vững và vòng đời container

Named volume được Docker Engine quản lý ngoài writable layer của container. Khi một service mount:

```yaml
services:
  app:
    image: alpine:3.21
    volumes:
      - app_data:/data
    command: ["sleep", "3600"]

volumes:
  app_data: {}
```

nội dung ghi vào `/data` được lưu trong **named volume**, không phải chỉ trong filesystem ghi tạm của container. Việc Compose tạo lại container của **cùng project** với cùng tham chiếu volume thường gắn lại chính volume ấy.

### So sánh ba loại mount

| Kiểu mount | Ví dụ trong service | Định danh/vòng đời | Có bị đổi theo project name? |
|---|---|---|---|
| **Named volume mặc định** | `app_data:/data` | Docker volume có tên do Compose đặt | **Có**, vì tên mặc định mang prefix project. |
| **Bind mount** | `./host-data:/data` | Tham chiếu đường dẫn của host/Engine | **Không theo quy tắc prefix volume**; phụ thuộc đường dẫn nguồn. |
| **Anonymous volume** | `/data` | Docker tạo volume không có tên logic ổn định trong Compose | Không thể dựa vào project prefix để tìm lại như named volume. |

Anonymous volume có thể vẫn tồn tại sau khi container bị xóa, nhưng vì không có tên ổn định trong mô hình, một lần `up` tiếp theo **không được bảo đảm tự gắn lại đúng anonymous volume cũ**. Với database hoặc dữ liệu cần giữ, nên sử dụng **named volume rõ ràng** hoặc chiến lược lưu trữ được quản trị phù hợp.

Bind mount cũng có thể bền vững, nhưng việc đổi đường dẫn thư mục dự án làm đường dẫn `./host-data` trỏ sang vị trí khác, từ đó khiến ứng dụng **trông như mất dữ liệu**. Đó là một nguyên nhân khác với đổi tên named volume theo project, cần chẩn đoán riêng.

## 5. Điều gì thật sự xảy ra khi đổi tên project?

Giả sử ban đầu dùng:

```bash
docker compose -p shop-dev up -d
```

với:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Docker Compose thường tạo `shop-dev_db_data`. Sau khi database đã có dữ liệu, bạn chạy:

```bash
docker compose -p shop-test up -d
```

trên **cùng Docker Engine**, từ **cùng tệp Compose**.

Compose coi `shop-test` là **một project khác** và tìm volume `shop-test_db_data`. Nếu volume đó chưa tồn tại, Engine tạo volume mới. PostgreSQL gắn volume mới có thể khởi tạo data directory mới; ứng dụng vì vậy thấy database trống, dù `shop-dev_db_data` vẫn còn.

### Những điều không tự xảy ra

- Compose **không tự đổi tên** `shop-dev_db_data` thành `shop-test_db_data`.
- Compose **không tự copy** dữ liệu từ volume cũ sang volume mới.
- Compose **không tự xóa** volume cũ chỉ vì bạn gọi `up` với tên project mới.
- Chạy `docker compose -p shop-test down` không đồng nghĩa dọn tất cả tài nguyên từng tạo từ file Compose này dưới project `shop-dev`.
- Việc cùng dùng image PostgreSQL **không** làm hai volume có chung dữ liệu.

### Đừng nhầm “database rỗng” với “dữ liệu đã bị xóa”

Khi một service mới được khởi tạo, một số image như PostgreSQL có thể chạy initialization trên data directory **chưa có database**. Log có thể xuất hiện thông báo khởi tạo mới; đó là dấu hiệu image đang nhìn vào volume mới/sạch, **chưa chứng minh** dữ liệu cũ đã mất.

Trước khi thử “khôi phục” bằng cách chạy lệnh hủy volume, hãy kiểm tra tên volume cũ và mới, Docker context, mount thực tế và trạng thái backup.

## 6. Xác minh volume thuộc project nào

### 6.1. Liệt kê theo tên và nhãn

Một số lệnh an toàn, chỉ đọc:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker volume ls
docker volume ls --filter label=com.docker.compose.project=shop-dev
docker volume ls --filter label=com.docker.compose.project=shop-test
```

Docker Compose gắn các nhãn quản lý với nhiều volume do nó tạo, ví dụ:

- `com.docker.compose.project=shop-dev`: project đã tạo/quản lý volume.
- `com.docker.compose.volume=db_data`: khóa logic của volume trong Compose.

Có thể xem metadata của volume:

```bash
docker volume inspect shop-dev_db_data
```

Lệnh `inspect` cho biết các trường như `Name`, `Driver`, `Mountpoint`, `Labels`, `Scope`. Không nên suy ra “volume không tồn tại” chỉ vì bộ lọc nhãn không thấy kết quả: volume external, volume được tạo bằng Docker CLI hoặc volume cũ có thể không mang các nhãn Compose như mong đợi.

### 6.2. Xem container đang mount đúng volume nào

Nếu service `db` đang chạy, trước tiên lấy container ID:

```bash
docker compose -p shop-dev ps -q db
```

Trên Bash, có thể dùng:

```bash
docker inspect "$(docker compose -p shop-dev ps -q db)" \
  --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'
```

Kết quả minh họa:

```text
volume shop-dev_db_data /var/lib/postgresql/data
```

Nếu service chưa tạo container, `ps -q` có thể trả rỗng. Khi đó dùng `docker volume ls` và `docker volume inspect` để tìm volume hiện có, hoặc kiểm tra lại model cấu hình.

**Không chỉ dựa vào tên container**: người dùng có thể đặt `container_name` cố định. Metadata mount và labels giúp xác minh tài nguyên đáng tin cậy hơn so với đoán tên.

## 7. Lab tự chứa: hai project, hai volume, hai bộ dữ liệu

Lab này cố tình **không dùng database** để bạn kiểm chứng chính xác cơ chế đặt tên volume mà không có rủi ro khởi tạo hoặc làm hỏng dữ liệu DB. Chỉ cần Docker Engine và Compose V2 hoạt động.

### 7.1. Tạo compose.yaml

Trong thư mục thực hành `volume-project-lab`, tạo một tệp:

```yaml
name: volume-demo

services:
  writer:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data: {}
```

Bản thân `name: volume-demo` là giá trị mặc định của project. Trong lab, mọi lệnh chủ động dùng `-p` nên **ghi đè root `name`**. Service `writer` tồn tại để chúng ta chạy `exec` ghi và đọc một file trong volume; nó không publish cổng host nên hai project có thể chạy song song mà không tranh cổng.

### 7.2. Chạy project thứ nhất và ghi dữ liệu

Từ thư mục `volume-project-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet

docker compose -p catalog-dev up -d
docker compose -p catalog-dev exec writer sh -c 'printf "%s\n" "created-by-catalog-dev" > /data/marker.txt'
docker compose -p catalog-dev exec writer cat /data/marker.txt
```

Đầu ra mong đợi:

```text
created-by-catalog-dev
```

Tệp được ghi vào mount `/data`, nên nằm trong named volume `catalog-dev_data`.

### 7.3. Chạy một project khác từ cùng file

Không sửa YAML, chạy:

```bash
docker compose -p catalog-it up -d
docker compose -p catalog-it exec writer sh -c 'if test -f /data/marker.txt; then cat /data/marker.txt; else echo "marker not found in catalog-it"; fi'
```

Nếu `catalog-it` chưa được sử dụng trước đó, kết quả dự kiến là:

```text
marker not found in catalog-it
```

Đó là hành vi đúng: `catalog-it_data` là volume mới, **khác** `catalog-dev_data`. Nếu thấy marker cũ, cần điều tra xem bạn đã dùng đúng project/Engine hay chưa và `catalog-it_data` có tồn tại từ một lượt thực hành trước hay không.

### 7.4. Xem hai volume riêng biệt

```bash
docker volume ls --filter label=com.docker.compose.project=catalog-dev
docker volume ls --filter label=com.docker.compose.project=catalog-it

docker volume inspect catalog-dev_data
docker volume inspect catalog-it_data
```

Bạn sẽ thường thấy hai tên vật lý:

```text
catalog-dev_data
catalog-it_data
```

Cả hai có khóa logic `data` trong Compose nhưng thuộc hai project riêng. Mỗi volume giữ dữ liệu độc lập theo mặc định.

### 7.5. Down không làm mất named volume

Chạy:

```bash
docker compose -p catalog-dev down
docker compose -p catalog-it down
```

Dừng/xóa container và network **không tự xóa named volume** với `down` thông thường. Kiểm tra:

```bash
docker volume ls
docker volume inspect catalog-dev_data
```

Sau đó khởi động lại `catalog-dev`:

```bash
docker compose -p catalog-dev up -d
docker compose -p catalog-dev exec writer cat /data/marker.txt
```

Dự kiến vẫn in:

```text
created-by-catalog-dev
```

Đây là bằng chứng rằng tên **project + volume key** ổn định cho phép Compose gắn lại named volume và giữ dữ liệu qua vòng đời container.

Để kết thúc phần này mà vẫn giữ dữ liệu lab:

```bash
docker compose -p catalog-dev down
```

### 7.6. Đối chiếu thao tác nguy hiểm: down -v

**Không cần chạy lệnh sau trong lab** nếu mục tiêu là giữ dữ liệu:

```bash
# CHỈ MINH HỌA: xóa volume của project có thể làm mất dữ liệu
docker compose -p catalog-dev down -v
```

`down -v` yêu cầu xóa những named volumes khai báo trong phần `volumes` của model cùng anonymous volumes gắn với container, trong phạm vi quản lý của Compose; **khác** với `down` thông thường. Tài nguyên `external: true` không được Compose xóa theo cách này.

Trước mọi cleanup có `-v`, cần chắc chắn project name, Engine, volume vật lý và khả năng khôi phục dữ liệu. Đừng dùng `down -v` chỉ vì lỗi kết nối DB hoặc thấy database rỗng sau khi đổi project.

## 8. Khi nào tên volume không được thêm prefix project?

Có hai trường hợp quan trọng: **tên vật lý được chỉ định tường minh** và **volume external**.

### 8.1. volumes.<key>.name — tên vật lý tường minh

```yaml
services:
  writer:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data:
    name: shared-data
```

Trong mọi project dùng cấu hình này trên cùng Engine, khóa logic vẫn là `data` nhưng tên vật lý là **`shared-data`**, không tự thành `catalog-dev_shared-data` hay `catalog-it_shared-data`.

Tuy nhiên, nếu hai project cùng mount `shared-data`:

- Dữ liệu được chia sẻ ở mức Docker volume.
- Hai ứng dụng có thể ghi đè hoặc gây lỗi nếu thao tác lên cùng file.
- Compose có thể coi volume không-external là tài nguyên thuộc mô hình; các thao tác cleanup, đặc biệt `down -v`, trở nên rủi ro và có thể gặp vấn đề ownership/labels.
- Tên tường minh **không tự cấp chính sách sao lưu, phân quyền hoặc khóa ghi**.

Vì vậy, **đừng dùng `name: shared-data` chỉ để “chữa” cảm giác mất dữ liệu** mà chưa thiết kế rõ vòng đời và trách nhiệm sở hữu.

### 8.2. external: true — dùng volume đã tồn tại

```yaml
services:
  writer:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data:
    external: true
    name: catalog-dev_data
```

Ý nghĩa:

- Khóa logic `data` trong project mới trỏ đến volume vật lý đã tồn tại `catalog-dev_data`.
- Compose **không tạo volume này** nếu nó chưa tồn tại; thay vào đó có lỗi yêu cầu chuẩn bị volume external.
- Compose **không sở hữu vòng đời xóa** của external volume; `docker compose down -v` không xóa volume được khai báo external qua mô hình này.
- Việc volume đang có nhãn `com.docker.compose.project=catalog-dev` không có nghĩa chỉ project cũ mới có thể mount. Nhãn chủ yếu phản ánh **nguồn quản lý ban đầu**, không phải cơ chế ACL.

Khi khai báo volume external, không trộn các thuộc tính tạo volume như `driver`, `driver_opts` vào cùng phần cấu hình; Compose Specification giới hạn các thuộc tính hợp lệ trong trường hợp `external: true`, với `name` là tùy chọn để chỉ tên vật lý.

### So sánh ba cách đặt tên

| Cách khai báo root `volumes` | Tên vật lý khi project là `catalog-it` | Hành vi vòng đời |
|---|---|---|
| `data: {}` | `catalog-it_data` | Compose có thể tạo và quản lý volume theo project. |
| `data: {name: shared-data}` | `shared-data` | Tên không được thêm prefix; cần đặc biệt cẩn trọng với chia sẻ và cleanup. |
| `data: {external: true, name: catalog-dev_data}` | `catalog-dev_data` | Volume phải có sẵn và được quản lý vòng đời bên ngoài project đang dùng. |

**Không có cơ chế “tự di chuyển dữ liệu” nào ở cả ba cách.** Chúng chỉ xác định volume nào được tìm hoặc tạo và gắn vào container.

## 9. Thực hành nâng cao: đổi project nhưng cố ý dùng lại volume cũ

Đây là bài thực hành **chỉ dành cho file marker của lab**, không thực hiện trực tiếp trên PostgreSQL có dữ liệu thật.

Giả sử bạn đã chạy phần 7, đang có volume `catalog-dev_data` và đã dừng container của project `catalog-dev` bằng `down` **không có `-v`**.

### 9.1. Tạo tệp override cho project mới

Tạo thêm `compose.reuse.yaml` trong thư mục lab:

```yaml
volumes:
  data:
    external: true
    name: catalog-dev_data
```

Giữ `compose.yaml` ban đầu. Khi dùng hai tệp `-f`, Compose ghép mô hình rồi dùng phần volume external trong override.

Trước khi chạy, xác minh source volume thật sự tồn tại:

```bash
docker volume inspect catalog-dev_data
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next config --quiet
```

Nếu `docker volume inspect` báo không tìm thấy, **không khởi động** để rồi thử sai lung tung. Bạn cần xác minh lại Engine, project name gốc và tình trạng dữ liệu trước khi tiếp tục.

### 9.2. Chạy project mới với volume cũ

Chỉ sau khi chắc chắn **project cũ đã ngừng ghi dữ liệu**, chạy:

```bash
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next up -d
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next exec writer cat /data/marker.txt
```

Kết quả dự kiến:

```text
created-by-catalog-dev
```

Đây là lần chạy project **catalog-next** nhưng nó **cố ý mount volume vật lý của catalog-dev**. Điều này chứng minh ranh giới đặt tên mặc định là một quy ước, không phải khóa bảo vệ volume khỏi project khác.

Dừng project mới bằng đúng bộ tệp cấu hình:

```bash
docker compose -f compose.yaml -f compose.reuse.yaml -p catalog-next down
```

Volume `catalog-dev_data` vẫn còn vì thuộc cấu hình external của project mới.

### 9.3. Cảnh báo cực kỳ quan trọng cho database

**Không chạy hai instance PostgreSQL độc lập cùng ghi vào một thư mục PGDATA**, kể cả khi một instance thuộc project cũ và một instance thuộc project mới. Dùng chung named volume không tạo ra cơ chế cluster, leader election, locking hay phân tán dữ liệu an toàn. PostgreSQL có thể từ chối khởi động hoặc dữ liệu bị hỏng nếu cấu hình sai.

Nếu cần đổi project cho database thật, hãy:

1. Xác định ai đang sở hữu dữ liệu và phiên bản PostgreSQL/runtime.
2. Sao lưu và **kiểm tra khả năng khôi phục**.
3. Dừng ghi và dừng database cũ một cách sạch sẽ trước khi project mới mount volume cũ.
4. Bảo đảm image và cấu hình mới tương thích với data directory hiện có.
5. Chỉ cho phép **một** instance sử dụng volume ghi dữ liệu tại một thời điểm, trừ khi hệ thống lưu trữ/DB được thiết kế đặc biệt cho phương án khác.

Việc giữ nguyên volume không giải quyết mọi vấn đề khác khi đổi project: hostname trong network, port host, biến môi trường, secrets, UID/GID của tiến trình và đường dẫn mount vẫn có thể thay đổi.

## 10. Ba chiến lược khi đổi tên project ở môi trường thật

### Chiến lược A — Giữ project name ổn định

Đây thường là cách **đơn giản nhất** nếu chỉ đổi tên thư mục repository hoặc refactor cách triển khai.

Ví dụ bạn muốn project luôn là `billing-dev`, dù thư mục đổi tên:

```yaml
name: billing-dev

services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - data:/data

volumes:
  data: {}
```

Hoặc chủ động chạy:

```bash
docker compose -p billing-dev up -d
```

Ưu điểm: Compose tiếp tục tìm `billing-dev_data` và những tài nguyên theo project cũ. Nhược điểm: phải bảo đảm không có **hai hệ thống độc lập** trên cùng Engine vô tình dùng chung tên project `billing-dev`.

Cẩn thận khi chạy tệp Compose **khác nhau nhưng cùng tên project**: một số container có thể bị xem là orphan, và các thao tác `--remove-orphans` hoặc `down` có thể ảnh hưởng tới tài nguyên của luồng khác. **Project name không phải tên tùy ý không có hậu quả vận hành.**

### Chiến lược B — Project mới, tiếp tục dùng volume cũ có chủ đích

Khi yêu cầu là **đổi định danh stack nhưng giữ nguyên data directory**, có thể khai báo `external: true` và trỏ về tên volume cũ sau khi đã dừng app/DB cũ.

Ưu điểm: tránh copy toàn bộ dữ liệu khi tương thích về định dạng và quyền. Nhược điểm: project mới vẫn phụ thuộc volume có tên/nhãn lịch sử; cần tài liệu ownership và quy trình cleanup rõ ràng.

Không dùng `down -v` trên project **cũ** khi nó vẫn coi volume là tài nguyên được quản lý, nhất là khi project mới đang dùng volume đó. Hãy để một quy trình bảo trì dữ liệu riêng quyết định lúc nào volume được xóa.

### Chiến lược C — Project mới, volume mới, di chuyển dữ liệu có kiểm soát

Khi cần tách hoàn toàn môi trường hoặc muốn volume mới thuộc project mới, hãy tạo volume mới và thực hiện **di chuyển dữ liệu** thay vì chỉ đổi tên project.

Ví dụ với dữ liệu tệp thông thường trong volume, sau khi dừng mọi tiến trình đang ghi và xác minh backup:

```bash
docker volume inspect billing-old_data
docker volume create billing-new_data
docker run --rm \
  -v billing-old_data:/source:ro \
  -v billing-new_data:/target \
  alpine:3.21 sh -c 'cp -a /source/. /target/'
```

**Đây là ví dụ minh họa theo cú pháp Bash và chỉ dành cho tệp thông thường.** Cần xác minh đúng tên volume thực tế, Engine, owner/mode và quyền ghi trước khi chạy. `docker volume create billing-new_data` tạo volume bằng Docker CLI, không tự gắn các nhãn Compose của project `billing-new`. Nếu Compose sau đó quản lý volume này, hãy thiết kế rõ cách khai báo `external: true` hoặc quy trình ownership thay vì mặc định nó được Compose tạo.

Đối với **PostgreSQL/MySQL**, **không coi `cp -a` trên database đang chạy là backup hợp lệ**. Hãy dùng phương án backup/restore hoặc replication/migration được chính database hỗ trợ, bảo đảm snapshot nhất quán và kiểm chứng tính toàn vẹn. Ví dụ PostgreSQL có thể dùng `pg_dump`/`pg_restore` phù hợp, nhưng kế hoạch khôi phục còn cần roles, extensions, schema, phiên bản và thời gian dừng ghi.

### Bảng chọn chiến lược

| Mục tiêu | Cách tiếp cận phù hợp | Rủi ro cần quản lý |
|---|---|---|
| Đổi tên thư mục dự án nhưng giữ stack như cũ | Giữ `-p` hoặc root `name:` ổn định | Trùng tên project với ứng dụng khác trên Engine. |
| Đổi tên project và giữ volume vật lý cũ | Dừng workload cũ; project mới dùng `external: true`, `name: <old-volume>` | Ownership, cleanup, không được ghi đồng thời với DB cũ. |
| Tạo môi trường dev và test độc lập | Hai project name khác nhau, để Compose tự đặt tên volume | Cổng host, bind mount hoặc tài nguyên external có thể vẫn xung đột. |
| Chuyển DB sang project mới nhưng có dữ liệu độc lập | Backup/restore sang volume mới được kiểm soát | Tính nhất quán, compatibility, rollback, quyền và dung lượng. |
| Chia sẻ dữ liệu read-only giữa các service | Có thể dùng volume external với mount `:ro` khi phù hợp | Không tự bảo đảm ACL, cách dữ liệu được tạo/cập nhật và bảo mật. |

## 11. Những yếu tố khác có thể khiến data “không còn”

Không phải mọi trường hợp dữ liệu trống đều do đổi project.

### 11.1. Đổi khóa volume trong Compose

Giả sử cùng project `billing-dev`, bạn đổi:

```yaml
volumes:
  db_data: {}
```

thành:

```yaml
volumes:
  postgres_data: {}
```

đồng thời đổi mount của service từ `db_data:/var/lib/postgresql/data` sang `postgres_data:/var/lib/postgresql/data`. Compose sẽ tìm **`billing-dev_postgres_data`** thay vì **`billing-dev_db_data`**. Đây là thay đổi tên **khóa logic**, có tác động tương tự đổi project prefix.

### 11.2. Đổi vị trí mount trong container

```yaml
volumes:
  - db_data:/different/location
```

Nếu ứng dụng PostgreSQL vẫn đọc `/var/lib/postgresql/data`, nó **không thấy dữ liệu đã mount ở vị trí khác**, dù volume cũ còn nguyên. Cần kiểm tra đường dẫn dữ liệu thực mà image sử dụng, không chỉ tên volume.

### 11.3. Đổi Engine hoặc Docker context

Cùng một lệnh:

```bash
docker compose -p billing-dev up -d
```

nhưng chạy trên Engine laptop và Engine staging tạo **hai nhóm tài nguyên vật lý độc lập**. Cùng tên `billing-dev_db_data` trên hai Engine **không có nghĩa chúng chứa cùng dữ liệu**.

Hãy xem `docker context show`, `docker info` và `docker volume ls` trên **đúng endpoint**. Nếu `DOCKER_HOST` hoặc `DOCKER_CONTEXT` được cấu hình, cần kiểm tra endpoint hiệu lực, không chỉ nhìn tên context mặc định.

### 11.4. Đổi bind mount path

Với `./data:/data`, đổi thư mục làm việc/đường dẫn project có thể trỏ `./data` sang thư mục host khác. Việc này không liên quan quy tắc project prefix dành cho named volume. Kiểm tra đường dẫn được Compose resolve và volume mounts thực tế.

### 11.5. Sai quyền hoặc ownership

Named volume có dữ liệu nhưng service chạy với UID/GID khác có thể không đọc/ghi được. Đổi `user:`, đổi image hoặc chạy trên nền tảng khác có thể phát sinh `Permission denied`. Đừng xử lý bằng cách xóa volume hoặc `chmod -R 777`; hãy kiểm tra quyền, owner, mount mode và yêu cầu ứng dụng.

### 11.6. Thay mật khẩu khởi tạo database

Với nhiều image database, biến mật khẩu khởi tạo và các script init chỉ có tác dụng khi **data directory chưa có database**. Đổi `POSTGRES_PASSWORD_FILE` hoặc biến môi trường sau khi volume đã được khởi tạo **không tự thay mật khẩu database**. Cần dùng quy trình thay đổi credential của DB và giữ secrets đồng bộ.

## 12. Cẩn trọng khi xóa và dọn tài nguyên

| Thao tác | Tác động thường gặp đối với named volume |
|---|---|
| `docker compose stop` | Dừng container, không xóa named volume. |
| `docker compose up -d` cùng project/model | Dùng hoặc gắn lại volume theo tên; có thể recreate container khi cần. |
| `docker compose down` | Xóa container/network do Compose quản lý; **giữ named volume** mặc định. |
| `docker compose down -v` | **Có thể xóa** named volume khai báo trong model và anonymous volume liên quan. |
| `docker volume rm <name>` | Yêu cầu xóa volume vật lý được chỉ định, thường cần không còn container sử dụng. |
| `docker volume prune` | Xóa volume không được sử dụng theo phạm vi và tùy chọn của Docker; cần kiểm tra kỹ, kể cả khi hiện không có container mount. |
| `docker compose down` với volume external | Không xóa external volume theo cấu hình đó. |

**Lưu ý:** volume được gắn vào container đã dừng có thể vẫn được Docker xem là “đang sử dụng”. Ngược lại, một volume không có container nào mount **chưa chắc đã hết giá trị**: nó có thể chứa dữ liệu cần giữ để khôi phục hệ thống. Không suy luận “unused = disposable”.

### Kiểm tra trước khi cleanup

1. Xác định **Docker Engine/context** đích.
2. Xác định **project name** đã dùng khi tạo dữ liệu.
3. Liệt kê và `inspect` các volume liên quan.
4. Đối chiếu container nào đang mount volume đó.
5. Kiểm tra backup và thử khôi phục nếu dữ liệu quan trọng.
6. Chỉ sau đó thực hiện lệnh xóa được phê duyệt, đúng phạm vi.

Với một project đổi tên, **đừng chạy `down -v` lặp lại ở cả tên cũ lẫn tên mới** chỉ vì muốn “làm sạch”. Đây là cách dễ xóa cả dữ liệu cần phục hồi.

## 13. Tình huống CI, kiểm thử tích hợp và môi trường dùng chung

Project name giúp chạy nhiều bản application stack trên cùng Engine. Ví dụ mỗi pipeline job dùng:

```text
COMPOSE_PROJECT_NAME=ci_1042
COMPOSE_PROJECT_NAME=ci_1043
```

Dù cả hai dùng khóa `db_data`, volume mặc định là `ci_1042_db_data` và `ci_1043_db_data`. Nhờ đó test trong job này không tự ghi vào database của job kia.

Tuy vậy, để cô lập thực tế cần thêm:

- Mỗi job có **project name riêng**, được chuẩn hóa và không trùng.
- Không dùng `volumes.<key>.name` cố định cho các database test chạy song song.
- Không để nhiều job trỏ cùng thư mục bind mount chứa dữ liệu ghi nếu không có cơ chế chia sẻ.
- Không publish trùng host port trên cùng Engine; khi test giao tiếp nội bộ thì dùng service DNS và container port.
- Quản lý secrets và biến môi trường theo job, không làm rò rỉ sang project khác.
- Đợi database healthy theo healthcheck, đồng thời test/app vẫn cần retry khi dependency gián đoạn.
- Dọn container và network đúng project; **chỉ xóa volume test khi dữ liệu thực sự có thể bỏ**, không xóa nhầm volume của job khác.

Nếu job CI chết giữa chừng, named volume có thể vẫn còn. Nên có quy trình kiểm kê/retention theo nhãn project và tuổi tài nguyên, đồng thời kiểm tra dữ liệu trước khi tự động prune.

## 14. Bảng khắc phục sự cố nhanh

| Triệu chứng | Giả thuyết cần kiểm tra | Thao tác ưu tiên |
|---|---|---|
| Đổi tên thư mục xong DB rỗng | Project name mặc định đổi theo thư mục | Xác định project cũ/mới, liệt kê volume theo tên/nhãn. |
| Đổi `-p` từ `dev` sang `test`, mất dữ liệu | Compose dùng `test_db_data` thay vì `dev_db_data` | Xác nhận hai volume, chọn cách giữ project/reuse/migrate. |
| `docker compose down` xong vẫn còn volume | Hành vi mặc định giữ named volume | Bình thường; không chạy `-v` khi chưa muốn xóa dữ liệu. |
| `down -v` xong không thấy volume | Volume do Compose quản lý đã bị xóa | Dừng mọi thao tác ghi, đánh giá khôi phục từ backup; không hứa lấy lại được. |
| `docker volume ls --filter label=...` không thấy volume | External/manual volume không có nhãn Compose | Xem `docker volume ls` toàn bộ và `inspect` tên dự kiến. |
| Tên volume không có project prefix | Có `volumes.*.name` hoặc `external: true` | Kiểm tra Compose model đã nội suy và metadata. |
| Hai project ảnh hưởng dữ liệu của nhau | Cùng trỏ volume vật lý hoặc bind mount | Kiểm tra `Mounts`; tách volume, không để DB ghi chung. |
| DB báo `Permission denied` | UID/GID/mount mode không phù hợp | Kiểm tra quyền và owner, không xóa volume để “sửa”. |
| Đổi project nhưng app báo cổng host bị chiếm | Hai stack muốn publish cùng host port | Đổi host port hoặc dừng đúng stack; volume không liên quan. |
| Dữ liệu cũ còn nhưng app đọc bảng khác | DB/schema/name/connection string đổi | Kiểm tra database thực, user, schema, biến môi trường và logs. |
| Cùng tên project nhưng trên server khác dữ liệu khác | Engine/context khác | Xác minh endpoint và volume store nơi app chạy. |
| Volume còn nhưng không được mount lại | Đổi volume key hoặc đường dẫn mount | Kiểm tra `services.*.volumes` và tên vật lý được resolve. |

## 15. Bài tập tự kiểm tra

### Bài 1 — Dự đoán tên volume

Cho:

```yaml
name: notes

services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - files:/data

volumes:
  files: {}
```

Nếu chạy `docker compose -p notes-it up -d` trên một Engine chưa có volume, tên volume vật lý theo quy tắc mặc định là gì?

**Đáp án:** **`notes-it_files`**. Tùy chọn `-p notes-it` ưu tiên hơn root `name: notes`.

### Bài 2 — Vì sao DB có vẻ “mất dữ liệu”?

Hôm trước bạn chạy `docker compose -p orders-dev up -d`; hôm sau chạy `docker compose -p orders-test up -d`. Cả hai cùng dùng `db_data:/var/lib/postgresql/data`. Bạn có cơ sở kết luận dữ liệu cũ đã bị xóa chưa?

**Đáp án:** **Chưa.** Thông thường có hai volume `orders-dev_db_data` và `orders-test_db_data`. Phải kiểm tra Engine, `docker volume ls`, `inspect` và mount của container trước khi kết luận. Dữ liệu mới trống có thể vì project mới dùng volume mới.

### Bài 3 — Named volume khác bind mount ra sao?

Với `db_data:/data`, thay project name sẽ ảnh hưởng gì? Với `./data:/data` thì sao?

**Đáp án:** Named volume mặc định mang project prefix, nên đổi project name có thể tạo volume khác. Bind mount dùng **đường dẫn host**; không tự thêm project prefix, nhưng đổi đường dẫn/thư mục nguồn có thể khiến nó trỏ sang dữ liệu khác.

### Bài 4 — Khi nào nên external?

Một project mới phải đọc dữ liệu từ volume `oldproject_reports` đã tồn tại. Bạn muốn Compose **không tự tạo và không tự xóa** volume đó. Viết khai báo root volume thế nào?

**Đáp án:**

```yaml
volumes:
  reports:
    external: true
    name: oldproject_reports
```

Service phải mount `reports:/đường/dẫn/phù/hợp`. Dù volume được khai báo external, vẫn cần kiểm soát quyền và việc nhiều service cùng đọc/ghi dữ liệu.

### Bài 5 — Cleanup có xóa dữ liệu không?

Giải thích khác biệt giữa:

```bash
docker compose -p reports-dev down
docker compose -p reports-dev down -v
```

**Đáp án:** `down` thường giữ named volumes; `down -v` còn yêu cầu xóa named volumes khai báo trong model và anonymous volumes liên quan, có thể làm mất dữ liệu. External volumes không được Compose xóa qua cấu hình external.

### Bài 6 — Hai database dùng một volume?

Hai project PostgreSQL cùng mount volume `shared-postgres-data` vào `/var/lib/postgresql/data`, rồi chạy đồng thời để “chia sẻ một database”. Có an toàn không?

**Đáp án:** **Không.** Việc dùng chung thư mục dữ liệu không tạo thành cluster; hai PostgreSQL độc lập cùng ghi có thể hỏng dữ liệu hoặc từ chối khởi động. Muốn chia sẻ database, nên có **một** database service được truy cập qua mạng theo mô hình quyền phù hợp, hoặc xây dựng replication/cluster chính thức.

### Bài 7 — Tìm tài nguyên trong Docker Engine

Bạn biết project cũ là `billing-dev`, khóa volume là `data` nhưng không chắc volume còn tồn tại. Hai lệnh chỉ đọc nào nên chạy trước?

**Đáp án gợi ý:**

```bash
docker info --format 'Engine={{.Name}}'
docker volume ls
docker volume inspect billing-dev_data
```

Nếu không thấy volume theo tên, kiểm tra root volume có `name:`/`external: true` hay không và có đang ở đúng Docker context hay không; không tự tạo một volume cùng tên rồi tưởng đó là dữ liệu cũ.

---

## Tài liệu tham khảo

- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Use a volume in Docker Compose](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Specify a Compose project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker volume ls](https://docs.docker.com/reference/cli/docker/volume/ls/)
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)
- [Docker Docs — Compose services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)

**Ghi nhớ:** với named volume không có tên vật lý tường minh, Compose thường đặt tên theo **`<project>_<volume-key>`**. Đổi project name làm thay đổi tên volume mà Compose tìm, nên ứng dụng có thể gắn một volume mới và thấy dữ liệu rỗng trong khi volume cũ vẫn còn. Luôn xác minh **Docker Engine, project name, volume key, tên volume vật lý và mount thực tế** trước khi dọn dẹp hoặc chuyển dữ liệu. Để đổi project an toàn, hãy giữ tên project ổn định, tái sử dụng volume external có kiểm soát hoặc sao lưu/khôi phục sang volume mới — **không để các database độc lập ghi chung một data directory**.
