# Tách dữ liệu lâu dài khỏi thư mục cài đặt ứng dụng

Trong chương **Chuẩn bị ứng dụng để chạy đúng trong container**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một ứng dụng thường có cả file chương trình và dữ liệu phát sinh khi chạy. Hai nhóm file này có vòng đời khác nhau và cần được đặt ở những vị trí khác nhau trong filesystem.

Thư mục cài đặt ứng dụng thường chứa binary, thư viện, template và file tĩnh được đóng gói trong image. Dữ liệu lâu dài như database, file người dùng tải lên, trạng thái nghiệp vụ hoặc chỉ mục cần tồn tại qua nhiều lần thay container. Nếu lưu dữ liệu đó ngay trong thư mục cài đặt hoặc writable layer, dữ liệu có thể biến mất khi container bị thay thế, đồng thời làm image và quy trình triển khai khó dự đoán.

Nguyên tắc thiết kế là **đóng gói chương trình vào image, đặt trạng thái cần giữ ở đường dẫn dữ liệu riêng và gắn đường dẫn đó với volume hoặc storage phù hợp khi chạy container**. Cấu hình, log và dữ liệu tạm cũng cần được phân loại theo vòng đời riêng.

## 1. Phân biệt chương trình, cấu hình và dữ liệu trạng thái

Một container nên có ranh giới rõ giữa các loại nội dung:

- **Application files:** executable, JAR, thư viện, static assets và các file cần thiết để chạy ứng dụng. Chúng thuộc image và được thay đổi bằng cách build image mới.
- **Configuration:** thông số theo môi trường như endpoint, feature flag, mức log hoặc tên database. Chúng được cấp khi chạy qua environment variables, file cấu hình mount chỉ đọc hoặc secret manager.
- **Persistent state:** dữ liệu cần giữ qua lần restart, recreate hoặc upgrade container, ví dụ database, file upload, nội dung người dùng, trạng thái xử lý và dữ liệu nghiệp vụ.
- **Logs:** sự kiện vận hành và lỗi. Trong container, ứng dụng thường ghi log ra stdout/stderr để runtime thu thập; nếu cần file log, phải xác định rõ nơi lưu và chính sách xoay vòng.
- **Temporary data/cache:** file tạm, cache có thể tạo lại, socket và PID file. Chúng thường có thể đặt ở `/tmp`, `/run` hoặc cache directory có vòng đời ngắn.

| Nhóm | Ví dụ | Vòng đời mong muốn | Cách cung cấp phổ biến |
| --- | --- | --- | --- |
| Chương trình | `/opt/orders-api/app.jar` | Theo phiên bản image | Build và phát hành image |
| Cấu hình | `/etc/orders-api/application.yml` | Theo môi trường triển khai | Environment hoặc bind mount chỉ đọc |
| Dữ liệu nghiệp vụ | `/var/lib/orders-api` | Qua nhiều container | Named volume hoặc storage ngoài |
| File người dùng | `/var/lib/orders-api/uploads` | Qua upgrade và restart | Named volume hoặc object storage |
| Log | stdout/stderr | Theo chính sách logging | Container logging driver hoặc log platform |
| File tạm | `/tmp` | Có thể mất khi container dừng | Writable layer hoặc tmpfs |
| Cache | `/var/cache/orders-api` | Có thể tái tạo | Cache volume hoặc storage tạm tùy nhu cầu |

Không phải mọi ứng dụng đều cần tất cả các nhóm trên. Điều quan trọng là xác định dữ liệu nào cần giữ, dữ liệu nào có thể tái tạo và thành phần nào chịu trách nhiệm lưu trữ.

## 2. Vì sao không nên lưu dữ liệu lâu dài trong thư mục cài đặt?

Giả sử ứng dụng được cài ở `/app` và lưu file người dùng tại `/app/uploads`. Khi build image, thư mục `/app` thuộc filesystem của image. Khi container chạy, các thay đổi không được mount ra ngoài thường đi vào writable layer của container.

Nếu container bị xóa rồi tạo lại từ image, writable layer cũ bị xóa cùng container. Các file upload có thể mất. Ngay cả khi container được giữ nguyên, việc thay image bằng container mới có thể khiến ứng dụng nhìn thấy bộ file khác với dữ liệu mà nó tạo ra trước đó.

```mermaid
flowchart TD
    A[Image v1 chứa /app] --> B[Container v1]
    B --> C[File upload ghi trong /app/uploads]
    C --> D[Writable layer của container v1]
    D --> E[Xóa container v1]
    E --> F[Writable layer bị loại bỏ]
    A --> G[Container v2 từ image mới]
    G --> H[Không có file upload cũ]
```

Đặt dữ liệu lâu dài tại một đường dẫn riêng, chẳng hạn `/var/lib/orders-api`, rồi gắn named volume vào đường dẫn đó. Khi thay container, volume được gắn lại và dữ liệu tiếp tục tồn tại.

```mermaid
flowchart TD
    A[Image v1 hoặc v2] --> B[Container mới]
    V[(Named volume orders-data)] --> B
    B --> C[Ứng dụng đọc/ghi /var/lib/orders-api]
    D[Thay container] --> E[Container mới]
    V --> E
```

Việc tách đường dẫn dữ liệu khỏi thư mục cài đặt còn giúp image dễ tái lập hơn: cùng một image có thể chạy ở môi trường phát triển, kiểm thử và production với volume hoặc storage riêng mà không cần sửa nội dung image.

## 3. Chọn đường dẫn cho từng loại file

Linux có các quy ước filesystem hữu ích khi tổ chức ứng dụng. Container không bắt buộc phải tuân thủ toàn bộ cấu trúc của một máy chủ Linux truyền thống, nhưng dùng đường dẫn có ý nghĩa giúp người vận hành dễ hiểu và dễ quản lý.

| Đường dẫn | Mục đích thường gặp | Ví dụ trong ứng dụng container |
| --- | --- | --- |
| `/opt/<app>` | Bộ cài đặt hoặc ứng dụng tự quản lý | `/opt/orders-api/app.jar` |
| `/usr/local/bin` | Executable cài cục bộ | `/usr/local/bin/orders-cli` |
| `/etc/<app>` | Cấu hình hệ thống hoặc cấu hình ứng dụng | `/etc/orders-api/application.yml` |
| `/var/lib/<app>` | Dữ liệu trạng thái lâu dài | `/var/lib/orders-api/uploads`, metadata |
| `/var/log/<app>` | Log dạng file nếu ứng dụng thực sự cần | `/var/log/orders-api/` |
| `/var/cache/<app>` | Cache có thể tái tạo | `/var/cache/orders-api/` |
| `/run/<app>` | Runtime state ngắn hạn như PID/socket | `/run/orders-api/` |
| `/tmp` | File tạm | File upload trung gian, scratch file |

Với ứng dụng đóng gói đơn giản, `/app` cũng là thư mục cài đặt phổ biến. Nếu dùng `/app`, nên đặt dữ liệu lâu dài ở một đường dẫn khác như `/var/lib/app` hoặc `/data`.

### Dữ liệu lâu dài và dữ liệu có thể tái tạo

Không phải mọi file được tạo trong lúc chạy đều cần volume. Hãy phân loại theo khả năng mất dữ liệu:

- Database, file upload và dữ liệu người dùng: cần storage bền vững, backup và kế hoạch restore.
- Cache HTTP, cache template hoặc file đã tải có thể tạo lại: có thể dùng cache directory tạm hoặc volume tùy chi phí tái tạo.
- File trung gian của một request: thường đặt ở `/tmp` và xóa sau khi xử lý.
- PID file, Unix socket và lock file: thuộc runtime state, thường đặt ở `/run` hoặc thư mục tạm phù hợp, không cần giữ qua lần khởi động.
- Log: ưu tiên stdout/stderr; nếu ghi file thì cần log rotation và dung lượng giới hạn.

Đừng đưa toàn bộ `/var` hoặc `/app` vào một volume chỉ để giữ một thư mục con. Mount quá rộng có thể che khuất file ứng dụng, cấu hình hoặc file mặc định trong image.

## 4. Gắn persistent data bằng named volume

Named volume là lựa chọn phù hợp khi Docker cần quản lý dữ liệu độc lập với container. Tạo volume:

```bash
docker volume create orders-data
```

Chạy ứng dụng và gắn volume vào đường dẫn dữ liệu:

```bash
docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

Ứng dụng đọc và ghi dữ liệu tại `/var/lib/orders-api`. Trên host, dữ liệu do Docker volume driver quản lý; không nên dựa vào một đường dẫn nội bộ cụ thể của Docker Engine để truy cập trực tiếp. Dùng Docker CLI hoặc container helper để kiểm tra, backup và phục hồi volume.

Nếu container bị xóa, named volume vẫn tồn tại cho tới khi được xóa riêng. Tạo container mới và gắn cùng volume sẽ giúp ứng dụng tiếp tục sử dụng dữ liệu cũ:

```bash
docker rm -f orders-api

docker run -d \
  --name orders-api \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.1
```

Việc giữ volume không bảo đảm schema hoặc định dạng dữ liệu tương thích với image mới. Trước khi nâng cấp, cần có migration dữ liệu, backup và phương án rollback.

### Anonymous volume và named volume

Nếu Dockerfile khai báo `VOLUME` nhưng lệnh chạy không chỉ định mount cụ thể, Docker có thể tạo anonymous volume. Volume này có tên tự sinh, khó nhận biết và tái sử dụng hơn. Với dữ liệu production, nên khai báo named volume rõ ràng trong `docker run`, Compose hoặc nền tảng điều phối.

```dockerfile
VOLUME ["/var/lib/orders-api"]
```

Chỉ thị `VOLUME` đánh dấu mount point trong image. Nó không đặt tên volume, không chọn thư mục host và không tự tạo backup. Cấu hình runtime vẫn cần chỉ rõ volume muốn sử dụng.

## 5. Dùng bind mount khi dữ liệu cần nằm ở đường dẫn host

Bind mount gắn một đường dẫn cụ thể trên host vào container. Cách này hữu ích trong phát triển cục bộ, khi cần chia sẻ file hoặc khi dữ liệu được quản lý bởi một hệ thống bên ngoài Docker.

```bash
mkdir -p ./local-data

docker run -d \
  --name orders-api-dev \
  --mount type=bind,src="$(pwd)/local-data",dst=/var/lib/orders-api \
  orders-api:1.0
```

Thư mục `local-data` trên host trở thành nơi lưu dữ liệu lâu dài. Nếu container bị xóa, file vẫn còn trong thư mục đó. Tuy nhiên, bind mount phụ thuộc đường dẫn host, quyền file và cấu hình chia sẻ thư mục của Docker Desktop hoặc môi trường chạy.

Với môi trường production, named volume thường dễ quản lý cùng Docker Engine hơn. Nếu cần storage dùng chung nhiều máy, backup tập trung hoặc dung lượng mở rộng, nên xem xét storage backend hoặc dịch vụ lưu trữ phù hợp thay vì bind mount vào thư mục cục bộ của một host.

### Tránh mount nhầm lên thư mục cài đặt

Khi mount một thư mục host vào `/app`, nội dung mount che khuất nội dung `/app` có sẵn trong image. Nếu host directory rỗng, ứng dụng có thể không còn nhìn thấy JAR, binary hoặc static file được đóng gói trong image.

Hãy mount vào đúng thư mục dữ liệu như `/var/lib/orders-api`, không mount volume dữ liệu lên thư mục chứa chương trình. Nếu cần cấu hình file, mount riêng vào `/etc/orders-api` ở chế độ chỉ đọc.

## 6. Tách cấu hình khỏi dữ liệu và image

Cấu hình theo môi trường không nên được ghi cứng vào image nếu cùng image phải chạy ở nhiều môi trường. Có thể truyền cấu hình qua environment variables:

```bash
docker run -d \
  --name orders-api \
  -e APP_DATA_DIR=/var/lib/orders-api \
  -e DATABASE_URL=jdbc:postgresql://db:5432/orders \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

Với file cấu hình, dùng bind mount chỉ đọc:

```bash
docker run -d \
  --name orders-api \
  --mount type=bind,src="$(pwd)/config/application.yml",dst=/etc/orders-api/application.yml,readonly \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

Mật khẩu, token và private key không nên đặt trong image, Dockerfile, build argument hoặc file cấu hình được commit. Hãy cấp secret bằng cơ chế secret của nền tảng, secret manager hoặc mount có quyền hạn phù hợp. Cấu hình và dữ liệu cũng có vòng đời khác nhau: cấu hình có thể thay theo môi trường, còn dữ liệu cần giữ qua lần deploy.

## 7. Ví dụ Dockerfile tổ chức ứng dụng và dữ liệu riêng

Ví dụ ứng dụng Java ghi file trạng thái vào `/var/lib/orders-api`:

```dockerfile
FROM eclipse-temurin:21-jre

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app app \
    && install -d -o app -g app /opt/orders-api /var/lib/orders-api

WORKDIR /opt/orders-api
COPY --chown=app:app target/orders-api.jar /opt/orders-api/app.jar

ENV APP_DATA_DIR=/var/lib/orders-api
VOLUME ["/var/lib/orders-api"]

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/orders-api/app.jar"]
```

Trong Dockerfile:

- `/opt/orders-api` chứa JAR và được cập nhật bằng image mới.
- `/var/lib/orders-api` là nơi ứng dụng ghi dữ liệu lâu dài.
- `APP_DATA_DIR` cho ứng dụng biết đường dẫn dữ liệu.
- `VOLUME` đánh dấu mount point, còn runtime sẽ gắn named volume cụ thể.
- User `10001` chạy ứng dụng để giảm quyền trong container.

Thư mục dữ liệu được tạo và cấp quyền trước chỉ thị `VOLUME`. Khi volume mới được gắn vào mount point có nội dung, Docker có thể copy-up nội dung ban đầu từ image vào volume. Với named volume đã có dữ liệu, nội dung trong volume sẽ được giữ và che khuất nội dung bên dưới.

### Chạy với named volume

```bash
docker volume create orders-data

docker run -d \
  --name orders-api \
  -p 127.0.0.1:8080:8080 \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

Nếu ứng dụng báo lỗi quyền ghi, kiểm tra UID/GID của tiến trình và quyền của volume. Không mặc định chạy bằng root hoặc cấp `777`; hãy sửa ownership/mode đúng cho thư mục dữ liệu theo chính sách của hệ thống.

## 8. Khai báo dữ liệu persistent trong Docker Compose

Compose giúp khai báo service và named volume trong cùng file:

```yaml
services:
  api:
    image: orders-api:1.0
    environment:
      APP_DATA_DIR: /var/lib/orders-api
      DATABASE_URL: jdbc:postgresql://db:5432/orders
    volumes:
      - orders-data:/var/lib/orders-api
      - type: bind
        source: ./config
        target: /etc/orders-api
        read_only: true
    ports:
      - "127.0.0.1:8080:8080"
    read_only: true
    tmpfs:
      - /tmp
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD: local-lab-password
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  orders-data:
  db-data:
```

Ví dụ minh họa hai loại persistent state:

- `orders-data` lưu file hoặc trạng thái do ứng dụng API quản lý.
- `db-data` lưu database trong thư mục dữ liệu mặc định của PostgreSQL image.
- `./config` là bind mount chỉ đọc để cung cấp cấu hình.
- `tmpfs` cung cấp vùng tạm trong bộ nhớ cho `/tmp` khi root filesystem ở chế độ chỉ đọc.
- `read_only: true` làm root filesystem của service API chỉ đọc; ứng dụng chỉ ghi được vào các mount hoặc vùng tạm được cấp riêng.

Mật khẩu trong ví dụ chỉ là giá trị minh họa cho môi trường lab. Production cần dùng secret của nền tảng hoặc secret manager. Trong Compose, service API kết nối database bằng hostname `db` và cổng nội bộ 5432; không cần publish cổng database ra host nếu không có nhu cầu truy cập từ bên ngoài network Compose.

Khởi chạy:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 api db
```

Khi nâng cấp image API, giữ lại named volume `orders-data` và `db-data`. `docker compose down` dừng và xóa container/network của project nhưng mặc định giữ named volume. `docker compose down -v` xóa cả volume do project quản lý và có thể làm mất dữ liệu; chỉ dùng khi chủ đích reset lab.

## 9. Chạy ứng dụng với root filesystem chỉ đọc

Tách dữ liệu khỏi thư mục cài đặt giúp có thể bật root filesystem read-only. Cấu hình này hạn chế việc tiến trình ghi file tùy ý vào image filesystem và làm rõ nơi dữ liệu được phép tồn tại.

Ví dụ:

```bash
docker run -d \
  --name orders-api \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=volume,src=orders-data,dst=/var/lib/orders-api \
  orders-api:1.0
```

Trong cấu hình này:

- Root filesystem của container chỉ đọc.
- `/tmp` là tmpfs có giới hạn dung lượng, không phải dữ liệu lâu dài.
- `/var/lib/orders-api` là volume có quyền ghi cho dữ liệu cần giữ.
- Các đường dẫn khác chỉ ghi được nếu được mount hoặc cấp vùng ghi riêng.

Trước khi bật read-only, hãy xác định mọi đường dẫn ứng dụng ghi vào, bao gồm cache, thư mục upload tạm, file PID, socket và thư mục thư viện. Chuyển chúng tới đúng loại storage. Không biến cache hoặc file tạm thành dữ liệu bền vững nếu không cần.

## 10. Quyền sở hữu dữ liệu và UID/GID

Volume được truy cập bởi tiến trình trong container nhưng dữ liệu được lưu ở backend của engine hoặc host. Nếu ứng dụng chạy với UID/GID không có quyền trên thư mục mount, thao tác ghi sẽ thất bại.

Kiểm tra danh tính tiến trình và quyền thư mục:

```bash
docker exec orders-api id
docker exec orders-api ls -ldn /var/lib/orders-api
docker inspect orders-api --format '{{json .Mounts}}'
```

Với named volume mới, Docker có thể copy-up dữ liệu từ mount point trong image, bao gồm ownership ban đầu. Với volume đã tồn tại hoặc bind mount từ host, quyền hiện có sẽ ảnh hưởng đến khả năng ghi. Có thể dùng một bước khởi tạo có kiểm soát để đặt owner/mode, nhưng cần tránh thay đổi quyền rộng hoặc làm hỏng dữ liệu cũ.

Trên Linux, UID/GID bên trong container thường được ánh xạ trực tiếp hoặc qua user namespace tùy cấu hình. Rootless Docker và user namespace remapping có thể làm mapping khác với giá trị nhìn thấy trong container. Với bind mount trên Docker Desktop, quyền được chuyển đổi qua lớp chia sẻ file của nền tảng. Hãy kiểm tra trên đúng môi trường chạy thay vì giả định quyền giống nhau giữa mọi host.

## 11. Chuyển dữ liệu hiện có ra khỏi thư mục cài đặt

Nếu ứng dụng cũ đang lưu dữ liệu tại `/app/uploads`, việc thêm mount mới vào đường dẫn đó có thể che khuất dữ liệu hiện có. Trước khi chuyển đổi, cần sao chép dữ liệu cũ ra volume hoặc storage mới.

Quy trình tổng quát:

1. Xác định chính xác thư mục dữ liệu cũ và dung lượng cần chuyển.
2. Dừng ghi mới hoặc đưa ứng dụng vào maintenance mode để có bản sao nhất quán.
3. Backup dữ liệu cũ trước khi thay đổi cấu hình.
4. Tạo named volume hoặc storage đích.
5. Sao chép dữ liệu sang vị trí mới và giữ ownership/mode phù hợp.
6. Cập nhật cấu hình ứng dụng để dùng đường dẫn mới, ví dụ `/var/lib/orders-api/uploads`.
7. Gắn volume vào container mới và kiểm tra số file, checksum hoặc truy vấn nghiệp vụ.
8. Chỉ xóa dữ liệu cũ sau khi đã xác minh và có bản backup phục hồi.

### Ví dụ chuyển thư mục bằng container helper

Giả sử container cũ có dữ liệu tại `/app/uploads`. Có thể sao chép dữ liệu ra host:

```bash
mkdir -p ./migration/uploads
docker cp old-orders-api:/app/uploads/. ./migration/uploads/
```

Tạo volume mới:

```bash
docker volume create orders-uploads
```

Sao chép dữ liệu vào volume:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/migration/uploads",dst=/source,readonly \
  --mount type=volume,src=orders-uploads,dst=/target \
  alpine:3.20 \
  sh -c 'cp -a /source/. /target/'
```

Sau khi sao chép, điều chỉnh ownership của volume theo UID/GID mà ứng dụng mới sử dụng nếu cần. Gắn volume vào đường dẫn mới trong container:

```bash
docker run -d \
  --name orders-api-v2 \
  --mount type=volume,src=orders-uploads,dst=/var/lib/orders-api/uploads \
  orders-api:2.0
```

Kiểm tra ứng dụng đọc được dữ liệu cũ và có thể ghi dữ liệu mới. Với database hoặc dữ liệu đang thay đổi liên tục, dùng backup/dump hoặc snapshot nhất quán thay cho sao chép file thô khi ứng dụng vẫn đang ghi.

## 12. Backup, restore và vòng đời dữ liệu

Volume giúp dữ liệu tồn tại độc lập với container, nhưng không thay thế backup. Volume vẫn có thể bị xóa, storage bị hỏng hoặc ứng dụng ghi dữ liệu sai. Cần xác định:

- Dữ liệu nào cần backup và tần suất backup.
- Mục tiêu thời gian khôi phục (RTO) và mức mất dữ liệu chấp nhận được (RPO).
- Thời gian lưu bản backup và nơi lưu tách biệt với host/container gốc.
- Cách kiểm tra tính toàn vẹn và thử restore định kỳ.
- Quy trình migration schema và rollback khi nâng cấp ứng dụng.

Với file thông thường, có thể dùng container helper để đóng gói volume. Ví dụ:

```bash
mkdir -p ./backups

docker run --rm \
  --mount type=volume,src=orders-uploads,dst=/source,readonly \
  --mount type=bind,src="$(pwd)/backups",dst=/backup \
  alpine:3.20 \
  tar -C /source -czf /backup/orders-uploads.tar.gz .
```

Với database, ưu tiên công cụ backup native như `pg_dump`, `pg_basebackup` hoặc cơ chế snapshot phù hợp. Backup file dữ liệu database khi server đang ghi có thể tạo bản sao không nhất quán nếu không dùng phương thức được database hỗ trợ.

Restore nên được thử vào volume mới trước khi thay thế dữ liệu production. Sau restore, kiểm tra quyền, phiên bản dữ liệu, schema và khả năng đọc/ghi của ứng dụng.

## 13. Những lỗi thường gặp khi tách dữ liệu

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| File upload biến mất sau khi recreate container | Dữ liệu được ghi trong writable layer | Chuyển sang named volume hoặc storage bền vững |
| Ứng dụng không tìm thấy JAR sau khi thêm volume | Volume mount lên `/app` và che khuất file ứng dụng | Chuyển mount sang `/var/lib/<app>` |
| Ứng dụng báo `Permission denied` | UID/GID của process không có quyền trên volume | Kiểm tra owner/mode và cấp quyền tối thiểu |
| Volume mới có dữ liệu mặc định cũ | Docker copy-up nội dung tại mount point | Kiểm tra nội dung ban đầu hoặc dùng `volume-nocopy` khi phù hợp |
| Cập nhật image nhưng dữ liệu không đổi | Volume giữ trạng thái từ phiên bản trước | Chạy migration dữ liệu có kiểm soát |
| `docker compose down -v` làm mất dữ liệu | Lệnh đã xóa named volume của project | Restore từ backup; thay đổi quy trình dọn dẹp |
| Log chiếm đầy writable layer | Ứng dụng ghi log vào file trong filesystem container | Ghi stdout/stderr hoặc cấu hình log rotation và storage riêng |
| Cache phình lớn và tồn tại lâu | Cache bị đặt chung với persistent state | Phân tách cache, đặt giới hạn và cho phép tái tạo |

Khi điều tra, bắt đầu bằng việc xem mount thực tế:

```bash
docker inspect orders-api --format '{{json .Mounts}}'
docker exec orders-api df -h
docker exec orders-api mount
```

Đối chiếu đường dẫn ứng dụng đang ghi với destination của mount. Nếu đường dẫn không nằm trên volume hoặc bind mount, dữ liệu có thể đang ở writable layer.

## 14. Checklist thiết kế filesystem cho ứng dụng container

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Chương trình được cài ở đâu? | Đường dẫn ổn định trong image như `/opt/<app>` hoặc `/app` |
| Dữ liệu nghiệp vụ ở đâu? | Đường dẫn riêng như `/var/lib/<app>` hoặc `/data` |
| Cấu hình được cấp thế nào? | Environment, config mount chỉ đọc hoặc secret manager |
| Log được ghi ở đâu? | Ưu tiên stdout/stderr; nếu ghi file phải có rotation và giới hạn |
| File tạm ở đâu? | `/tmp`, `/run` hoặc tmpfs phù hợp |
| Mount có che khuất file ứng dụng không? | Không mount persistent volume lên thư mục cài đặt |
| Dùng loại storage nào? | Named volume, bind mount, tmpfs hoặc storage ngoài theo vòng đời |
| Quyền truy cập có đúng không? | UID/GID, owner, mode và security label phù hợp |
| Có backup và restore không? | Có bản backup, kiểm tra và quy trình phục hồi |
| Nâng cấp dữ liệu thế nào? | Có migration, kiểm thử tương thích và phương án rollback |
| Có thể bật read-only root filesystem không? | Mọi đường dẫn ghi đã được xác định và mount riêng |

## Những ngộ nhận thường gặp

**“Container bị xóa thì volume cũng bị xóa.”** Volume có vòng đời riêng. Xóa container thông thường không đồng nghĩa xóa named volume; volume chỉ mất khi bị xóa riêng hoặc bởi lệnh dọn dẹp có tùy chọn xóa volume.

**“Đặt dữ liệu trong thư mục ứng dụng là an toàn vì image vẫn còn.”** Image chứa phiên bản file tại thời điểm build. Thay đổi runtime trong writable layer không tự cập nhật image và có thể mất khi container bị thay.

**“Chỉ cần khai báo `VOLUME` là dữ liệu đã được backup.”** `VOLUME` chỉ đánh dấu mount point. Nó không tạo backup, không đặt tên volume và không quy định nơi lưu trên host.

**“Mount volume lên `/app` là cách đơn giản để giữ tất cả file.”** Mount có thể che khuất binary và file đã đóng gói trong image. Chỉ mount vào đường dẫn dành cho dữ liệu cần giữ.

**“Mọi file sinh ra khi chạy đều cần lưu lâu dài.”** Cache, file tạm, PID và socket thường có thể tái tạo. Chỉ dữ liệu có yêu cầu giữ qua vòng đời container mới cần persistent storage.

**“Volume dùng chung giữa nhiều container luôn an toàn.”** Nhiều writer có thể xung đột hoặc làm hỏng dữ liệu. Cần cơ chế đồng bộ, locking hoặc storage/ứng dụng hỗ trợ truy cập đồng thời.

**“Read-only root filesystem làm ứng dụng không thể chạy.”** Ứng dụng vẫn có thể chạy nếu các đường dẫn cần ghi được cấp volume hoặc tmpfs đúng mục đích.

## Kết luận

Tách dữ liệu lâu dài khỏi thư mục cài đặt giúp image có thể thay thế mà không làm mất trạng thái ứng dụng. Đặt chương trình trong `/opt/<app>` hoặc `/app`, cấu hình trong `/etc/<app>`, dữ liệu nghiệp vụ trong `/var/lib/<app>`, log ra stdout/stderr và file tạm trong `/tmp` hoặc tmpfs. Gắn named volume hoặc storage bền vững vào đường dẫn dữ liệu khi chạy container; dùng bind mount khi cần chia sẻ một đường dẫn host cụ thể.

Thiết kế này cần đi cùng quyền UID/GID phù hợp, backup/restore, migration dữ liệu và quy trình dọn dẹp an toàn. Trước khi thay đổi ứng dụng cũ, hãy sao chép dữ liệu ra storage riêng, xác minh dữ liệu và cập nhật cấu hình đường dẫn. Khi chương trình, cấu hình và trạng thái có vòng đời riêng, image sẽ dễ tái lập, container dễ thay thế và dữ liệu có thể được bảo toàn qua các lần triển khai.
