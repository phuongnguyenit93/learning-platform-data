# Khởi chạy môi trường học tập bằng Docker và lưu trữ dữ liệu bền vững

## 1. Mục tiêu và bối cảnh

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, Elasticsearch là công cụ lập chỉ mục và tìm kiếm document, hỗ trợ tìm kiếm toàn văn, phân tích dữ liệu bằng aggregation, tính điểm liên quan (relevance scoring), truy vấn vector và tích hợp Java/Spring Data Elasticsearch. Trước khi thực hành mapping, analyzer hoặc Query DSL, cần có một môi trường Elasticsearch chạy được, có thể kiểm tra bằng HTTP API và giữ nguyên dữ liệu khi container được tạo lại.

Sau bài này, người học có thể:

1. Khởi động một node Elasticsearch bằng Docker Compose và gọi REST API.
2. Giải thích vai trò của image, container, port, environment variable và Docker volume.
3. Tạo một document, dừng/xóa container rồi chứng minh document vẫn tồn tại sau khi chạy lại.
4. Phân biệt tính bền vững của volume với sao lưu và khôi phục (snapshot/restore).
5. Nhận biết các lỗi phổ biến về bộ nhớ, cổng, phân quyền thư mục, mật khẩu và giới hạn bộ nhớ ảo.

**Phạm vi:** môi trường học tập trên máy cá nhân, **một node**. Cấu hình mẫu có xác thực bằng mật khẩu nhưng dùng HTTP không mã hóa, chỉ mở cổng trên `127.0.0.1` để thuận tiện học tập. Không sử dụng nguyên cấu hình này để triển khai production hoặc công khai Elasticsearch trên Internet.

## 2. Các thành phần và luồng dữ liệu

Elasticsearch chạy thành tiến trình trong container. API HTTP của node lắng nghe ở cổng `9200` bên trong container; Docker ánh xạ cổng này về máy chủ. Các file index, shard, translog và trạng thái liên quan được lưu tại `/usr/share/elasticsearch/data`. Một **named volume** gắn vào đường dẫn đó giúp dữ liệu tồn tại độc lập với vòng đời của container.

```mermaid
flowchart LR
    A["Ứng dụng Java / curl trên máy học"] -->|"HTTP 127.0.0.1:9200"| B["Docker port mapping"]
    B --> C["Container Elasticsearch<br/>1 node"]
    C -->|"Đọc/ghi index, shard, translog"| D[("Docker named volume<br/>esdata")]
```

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| Docker image | Bộ phần mềm Elasticsearch và runtime theo phiên bản xác định | Ghim tag cụ thể, tránh thay đổi bất ngờ khi dùng `latest`. |
| Container | Một lần chạy của image | Có thể dừng, xóa và tạo lại. |
| Port `9200` | REST API HTTP của Elasticsearch | Mẫu chỉ bind vào `127.0.0.1` trên máy học. |
| Port `9300` | Giao tiếp transport giữa các node | Không cần publish trong bài một node. |
| Named volume `esdata` | Lưu các file dữ liệu Elasticsearch | `docker compose down` giữ volume; `down -v` xóa volume do Compose quản lý. |
| `.env` | Chứa mật khẩu ban đầu cho môi trường mẫu | Không đưa vào Git; đổi mật khẩu ví dụ trước khi dùng. |

Volume giúp chống mất dữ liệu do xóa **container**, không bảo vệ trước việc xóa volume, lỗi ổ đĩa hoặc xóa index bằng API. Một bản sao lưu Elasticsearch đúng nghĩa sử dụng cơ chế **snapshot/restore** tới repository được cấu hình riêng.

## 3. Điều kiện trước khi bắt đầu

- Có **Docker Engine + Docker Compose plugin** (lệnh `docker compose`); trên Windows/macOS có thể dùng Docker Desktop.
- Máy có đủ RAM và dung lượng đĩa. Với Docker Desktop, nên cấp tối thiểu **4 GB RAM** cho Docker; bài mẫu dành khoảng **2 GB** cho container và **1 GB JVM heap**. Đây là mức cho thao tác cơ bản, không phù hợp tác vụ vector/ML nặng.
- Có terminal và công cụ HTTP như `curl`. Trong Windows PowerShell, gọi `curl.exe` để tránh alias của `curl` trên một số phiên bản PowerShell.
- Cổng `9200` trên máy chưa bị ứng dụng khác chiếm dụng.

Kiểm tra công cụ:

```bash
docker --version
docker compose version
docker info
```

Nếu `docker info` báo không thể kết nối Docker daemon, hãy khởi động Docker Desktop/daemon trước khi tiếp tục.

> Ví dụ ghim image `docker.elastic.co/elasticsearch/elasticsearch:9.5.7` để các bước có thể lặp lại. Khi chọn phiên bản khác, hãy kiểm tra tag thực tế tại registry của Elastic, đọc yêu cầu hệ thống của phiên bản đó và giữ cùng phiên bản giữa các sản phẩm Elastic Stack có kết nối với nhau.

## 4. Tạo cấu hình Docker Compose

Tạo một **thư mục thực hành riêng** trên máy, chẳng hạn `elasticsearch-lab`, rồi tạo hai file `.env` và `compose.yaml` như dưới đây. Đây là các file người học tạo trong thư mục thực hành của mình, không phải các file cấu hình bên trong source code của module.

**File `.env`:**

```dotenv
# Chỉ là mật khẩu minh họa: thay bằng mật khẩu riêng trước khi chạy
ELASTIC_PASSWORD=ThayMatKhauLab2026A1
```

Với dự án có Git, thêm `.env` vào `.gitignore`. Trong thực tế nên quản lý mật khẩu qua secret phù hợp, không lưu mật khẩu thật trong tài liệu, mã nguồn hoặc câu lệnh được ghi vào lịch sử shell.

**File `compose.yaml`:**

```yaml
name: elasticsearch-lab

services:
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:9.5.7
    env_file:
      - .env
    environment:
      node.name: es-lab
      cluster.name: es-learning-cluster
      discovery.type: single-node
      xpack.security.enabled: "true"
      xpack.security.http.ssl.enabled: "false"
      ES_JAVA_OPTS: "-Xms1g -Xmx1g"
    ports:
      - "127.0.0.1:9200:9200"
    volumes:
      - esdata:/usr/share/elasticsearch/data
    mem_limit: 2g
    ulimits:
      nofile:
        soft: 65535
        hard: 65535

volumes:
  esdata:
```

Giải thích các dòng quan trọng:

- `discovery.type: single-node` cho phép tự tạo cluster một node, phù hợp phòng lab; không đại diện cho cấu hình cluster chịu lỗi.
- `xpack.security.enabled: "true"` bật xác thực. `ELASTIC_PASSWORD` được đọc từ `.env` thông qua `env_file` để thiết lập mật khẩu bootstrap cho tài khoản `elastic` khi khởi tạo trạng thái bảo mật lần đầu.
- `xpack.security.http.ssl.enabled: "false"` tắt TLS ở lớp HTTP **chỉ cho bài lab nội bộ**; xác thực vẫn bật. Do đó URL trong các ví dụ là `http://`. Nếu cấu hình TLS theo hướng dẫn production, URL phải đổi thành `https://` và client phải tin cậy CA phù hợp.
- `ports` ánh xạ `127.0.0.1:9200` trên máy tới `9200` trong container; dịch vụ khác trên cùng Docker network có thể gọi theo tên `elasticsearch:9200`.
- `volumes` gắn named volume `esdata` vào đúng thư mục dữ liệu của Elasticsearch. Đây là phần quyết định thử nghiệm về lưu trữ bền vững.
- `mem_limit: 2g` giới hạn RAM container; `ES_JAVA_OPTS` cố định heap `1g` khi học. Trong production, ưu tiên cơ chế tự định cỡ heap của Elasticsearch và phân bổ tài nguyên theo khuyến nghị chính thức.
- `nofile` tăng giới hạn số file descriptor theo nhu cầu của Elasticsearch.

**Lưu ý về bảo mật:** Vì người học đã khai báo cấu hình bảo mật thủ công, quy trình tự sinh chứng chỉ TLS và enrollment token của Elasticsearch có thể không chạy như ví dụ cài đặt mặc định. Không áp dụng các lệnh dùng `https://` hoặc `http_ca.crt` của hướng dẫn tự cấu hình TLS vào bài lab HTTP này. Khi chuyển sang nhiều node hay môi trường mạng chung, phải thiết lập bảo mật transport/HTTP và chứng chỉ phù hợp.

## 5. Khởi chạy và kiểm tra API

Tại thư mục chứa `compose.yaml`:

```bash
# Kiểm tra cú pháp và cấu hình Compose
docker compose config --quiet

# Tải image (nếu chưa có) và khởi động ở chế độ detached
docker compose up -d

# Xem container và cổng
docker compose ps

# Theo dõi log khởi động (Ctrl+C chỉ thoát chế độ xem log)
docker compose logs -f --tail=100 elasticsearch
```

Chờ đến khi log cho thấy node đã khởi động và có thể phục vụ request. Mở terminal khác, gọi API bằng tài khoản `elastic`; `-u elastic` để `curl` hỏi mật khẩu tương tác, giúp không ghi mật khẩu vào lệnh:

```bash
# Linux/macOS/WSL
curl -u elastic http://localhost:9200
curl -u elastic "http://localhost:9200/_cluster/health?pretty"

# Windows PowerShell: dùng curl.exe với cùng tham số
curl.exe -u elastic http://localhost:9200
```

Phản hồi của API gốc thường chứa tên node, tên cluster, số phiên bản và thông tin build. API `_cluster/health` trả về trạng thái `green`, `yellow` hoặc `red`:

- `green`: các primary và replica shard đều được phân bổ.
- `yellow`: các primary shard hoạt động nhưng còn replica chưa được phân bổ. Với một node, trạng thái này có thể xuất hiện khi index có một replica mặc định; không đồng nghĩa document đã mất.
- `red`: có primary shard chưa được phân bổ, cần kiểm tra log và tình trạng cluster.

Nếu gọi API mà không có thông tin xác thực, server thường phản hồi `401 Unauthorized`. Đây là dấu hiệu xác thực đang bật, không phải Docker bị lỗi.

## 6. Thực hành: chứng minh document được giữ khi tạo lại container

Mục tiêu là tạo một document, đọc lại, xóa **container** bằng Compose nhưng giữ volume, rồi đọc lại chính document đó sau khi khởi động lần nữa.

### Bước 1 — Ghi document

Trong thư mục lab, tạo file `sample.json` với nội dung:

```json
{
  "course": "Elasticsearch",
  "lesson": "Docker va volume",
  "tags": ["docker", "persistence", "search"],
  "completed": false
}
```

Gọi API tạo/upsert document `lesson-1` vào index `lab_lessons`:

```bash
# Linux/macOS/WSL dùng curl; Windows PowerShell thay curl bằng curl.exe
curl -u elastic -X PUT \
  "http://localhost:9200/lab_lessons/_doc/lesson-1?refresh=wait_for" \
  -H "Content-Type: application/json" \
  --data-binary "@sample.json"
```

Trên **PowerShell**, nhập toàn bộ lệnh trên một dòng, dùng `curl.exe` và bỏ ký tự nối dòng `\` của Bash:

```powershell
curl.exe -u elastic -X PUT "http://localhost:9200/lab_lessons/_doc/lesson-1?refresh=wait_for" -H "Content-Type: application/json" --data-binary "@sample.json"
```

Kết quả thành công có trường `_index` bằng `lab_lessons`, `_id` bằng `lesson-1` và `result` bằng `created` hoặc `updated`. Tùy trạng thái ban đầu, HTTP thường là `201` khi mới tạo hoặc `200` khi cập nhật.

### Bước 2 — Đọc để xác nhận

```bash
curl -u elastic "http://localhost:9200/lab_lessons/_doc/lesson-1?pretty"
curl -u elastic "http://localhost:9200/_cat/indices?v"
```

Kỳ vọng API lấy document trả `found: true` và trường `_source` chứa nội dung đã ghi. Trên PowerShell, thay `curl` bằng `curl.exe`.

### Bước 3 — Hủy container rồi tạo lại

```bash
# Dừng và xóa container/network của project, giữ named volume
docker compose down

# Xem volume vẫn tồn tại (tên thường là elasticsearch-lab_esdata)
docker volume ls

# Tạo lại container, gắn vào volume cũ
docker compose up -d
docker compose ps
```

Khi node sẵn sàng, đọc lại:

```bash
curl -u elastic "http://localhost:9200/lab_lessons/_doc/lesson-1?pretty"
```

**Tiêu chí đạt:** vẫn thấy `found: true` và `_source.lesson` là `"Docker va volume"` dù container đã được thay mới. Nguyên nhân là data path nằm trên named volume, không nằm trong lớp file tạm của container.

### Bước 4 — Phân biệt các lệnh dừng/xóa

| Lệnh | Tác động | Trạng thái named volume |
| --- | --- | --- |
| `docker compose stop` | Dừng container, không xóa container | Giữ |
| `docker compose start` | Chạy lại container hiện có | Giữ |
| `docker compose down` | Dừng và xóa container/network do project quản lý | **Giữ** |
| `docker compose up -d` | Tạo/chạy các dịch vụ theo cấu hình | Dùng lại volume cùng tên thuộc project |
| `docker compose down -v` | Dừng/xóa container, network **và các volume do Compose quản lý** | **Xóa dữ liệu lab** trong named volume này |

Chỉ thực hiện `docker compose down -v` khi muốn **xóa sạch dữ liệu thực hành**. Sau khi volume bị xóa, việc `up -d` tạo volume mới và index `lab_lessons` sẽ không còn. Đây không phải thao tác cần thiết để hoàn thành thử nghiệm bền vững.

## 7. Named volume và bind mount khác nhau thế nào?

Docker có hai cách lưu dữ liệu host thường gặp:

| Tiêu chí | Named volume | Bind mount |
| --- | --- | --- |
| Ví dụ | `esdata:/usr/share/elasticsearch/data` | `./esdata:/usr/share/elasticsearch/data` |
| Nơi lưu | Docker quản lý vị trí vật lý | Người học chọn đường dẫn host |
| Ưu điểm | Ít lỗi đường dẫn và quyền ghi, dễ dùng trong bài lab | Dễ quan sát/thao tác với cấu trúc thư mục từ host |
| Điểm cần chú ý | Phải quản lý vòng đời volume và snapshot riêng | Cần quyền sở hữu/ghi phù hợp; khác biệt giữa Linux, WSL2 và Docker Desktop |

Elasticsearch trong image chính thức chạy với danh tính `uid:gid 1000:0`. Nếu thay named volume bằng bind mount trên Linux, thư mục host phải cho phép người dùng đó đọc và ghi. Lỗi thường gặp là mount được nhưng Elasticsearch báo `AccessDeniedException` hoặc `permission denied` khi mở data path. Không chỉnh sửa trực tiếp các file Lucene/shard trong volume để "sửa index"; hãy dùng Elasticsearch API và cơ chế snapshot/restore.

**Không chia sẻ đồng thời một data directory cho hai node Elasticsearch.** Mỗi node cần thư mục dữ liệu riêng; không sao chép nóng các file trong đó để làm backup.

## 8. Xử lý các sự cố thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `bind: address already in use` ở cổng `9200` | Cổng host đã được sử dụng | Kiểm tra tiến trình/port; đổi mapping thành `127.0.0.1:9201:9200` và dùng URL `localhost:9201`. |
| Container thoát đột ngột, `exit 137` hoặc báo OOM | Docker/host thiếu RAM | Xem `docker compose ps` và `docker compose logs elasticsearch`; cấp thêm RAM hoặc giảm tải. Không tăng heap vượt giới hạn bộ nhớ container. |
| Log báo `vm.max_map_count` quá thấp | Kernel host/VM giới hạn số memory mapping | Với Elasticsearch mới, kiểm tra giới hạn `1048576`; trên Linux có thể chạy `sudo sysctl -w vm.max_map_count=1048576` và cấu hình bền vững trong `/etc/sysctl.conf`. Trên Docker Desktop/WSL2 phải chỉnh ở Linux VM/host thực sự chạy engine theo tài liệu nền tảng. |
| `401 Unauthorized` | Chưa gửi thông tin đăng nhập hoặc mật khẩu sai | Dùng `-u elastic`; nếu volume cũ đã khởi tạo, sửa `.env` không tự đổi mật khẩu tài khoản đã lưu. Có thể đặt lại bằng `docker compose exec elasticsearch bin/elasticsearch-reset-password -u elastic -i` và đồng bộ `.env` để lần sau sử dụng. |
| Client báo `wrong version number`, `Empty reply` hoặc TLS/SSL error | Dùng `https://` đối với lab HTTP, hoặc ngược lại | Kiểm tra cấu hình `xpack.security.http.ssl.enabled`; bài này gọi `http://localhost:9200`. |
| `permission denied` trên `/usr/share/elasticsearch/data` | Bind mount không cho phép UID container ghi | Chuyển về named volume hoặc chỉnh quyền thư mục host phù hợp với `1000:0`. |
| Cluster `yellow` dù index truy cập được | Replica không thể nằm cùng node với primary trên cluster một node | Trong lab có thể đặt `number_of_replicas: 0` cho index; với production phải thiết kế nhiều node và phân bổ shard đúng yêu cầu. |
| Document biến mất sau khi chạy lại | Từng dùng `down -v`, thay tên project/volume, hoặc không mount đúng data path | Xem `docker volume ls`, `docker compose config`, kiểm tra volume được gắn vào `/usr/share/elasticsearch/data` và dùng lại cùng project name. |

Khi gặp lỗi khởi động, thứ tự điều tra có ích là: `docker compose ps` → `docker compose logs --tail=200 elasticsearch` → `docker compose config` → kiểm tra RAM, kernel và volume. Thông báo lỗi gốc trong log thường đáng tin cậy hơn việc thử xóa container/volume nhiều lần.

## 9. Ranh giới giữa phòng lab và hệ thống thực tế

Môi trường một node đủ để nghiên cứu index, mapping, analyzer, Query DSL, relevance, aggregation và thử kết nối Java hoặc Spring Data Elasticsearch qua `http://localhost:9200`. Tùy phiên bản client Java/Spring Data, cần kiểm tra khả năng tương thích với major version của Elasticsearch.

Trước khi dùng ở production, cần thiết kế thêm:

- TLS cho HTTP và transport, quản lý certificate/secret và quyền truy cập theo nguyên tắc tối thiểu; không chỉ dựa vào mật khẩu tài khoản `elastic`.
- Nhiều node, cấu hình replica, quorum, phân vùng failure domain và giám sát cluster health/shard allocation.
- Chiến lược memory/heap, disk watermark, giới hạn hệ điều hành, retention và tài nguyên đủ cho workload aggregation hoặc vector search.
- Snapshot repository, lịch backup và **kiểm thử restore**. Không dùng `docker cp` hay chép thư mục data đang hoạt động làm quy trình backup.
- Ghim phiên bản, kiểm tra hướng dẫn nâng cấp và giữ tương thích Elasticsearch/Kibana/client.

Các thiết lập một node, tắt HTTP TLS và giới hạn cổng ở loopback trong bài học nhằm đơn giản hóa thí nghiệm. Khi chạy trên server chia sẻ hoặc kết nối từ máy khác, phải thay bằng cấu hình triển khai có bảo mật đầy đủ.

## 10. Bài tập củng cố

1. **Bền vững:** tạo thêm document `lesson-2`, thực hiện `docker compose down` rồi `up -d` và chứng minh cả `lesson-1` và `lesson-2` vẫn tồn tại.
2. **Tìm nguyên nhân:** đổi cổng host từ `9200` sang `9201`, giải thích vì sao cổng HTTP trong container vẫn là `9200`; xác nhận bằng một request tới `localhost:9201`.
3. **Phân tích volume:** xác định tên volume bằng `docker volume ls`, giải thích vì sao `down -v` có thể làm mất dữ liệu và đề xuất cách sao lưu phù hợp cho Elasticsearch.
4. **Đọc health:** tạo index có replica và giải thích vì sao `yellow` có thể xuất hiện với cluster một node; phân biệt `yellow` và `red` về khả năng đọc primary shard.

**Kết quả mong đợi:** người học chạy được Elasticsearch, gửi request xác thực tới REST API, tự chứng minh dữ liệu vẫn còn sau khi container được tái tạo, và hiểu điều kiện khiến dữ liệu thực sự có thể bị mất.

## Tài liệu tham khảo chính thức

- [Elastic — Start a single-node Elasticsearch cluster in Docker](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-basic)
- [Elastic — Start a multi-node cluster with Docker Compose](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-compose)
- [Elastic — Configure Elasticsearch Docker images in production](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-prod)
- [Elastic — Configure Elasticsearch with Docker](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/install-elasticsearch-docker-configure)
- [Elastic — Automatic security setup](https://www.elastic.co/docs/deploy-manage/security/self-auto-setup)
- [Elastic — Increase virtual memory](https://www.elastic.co/docs/deploy-manage/deploy/self-managed/vm-max-map-count)
