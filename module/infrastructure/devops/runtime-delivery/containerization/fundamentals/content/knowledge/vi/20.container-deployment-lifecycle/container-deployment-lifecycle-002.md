# Tạo lại container khi đổi image hoặc cấu hình thay vì sửa trực tiếp

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, bài học này giải thích vì sao container nên được thay thế khi cần đổi image hoặc cấu hình khởi tạo. Container được tạo từ image cùng một tập cấu hình tại thời điểm create; thay đổi Dockerfile, tag image, environment variable hay port mapping không tự sửa container đang chạy. Quy trình triển khai nên tạo container mới từ image và cấu hình đã xác định, xác minh nó hoạt động rồi chuyển traffic theo chiến lược phù hợp.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Việc tạo lại container là thao tác vận hành cốt lõi để đưa thay đổi image/cấu hình vào môi trường chạy mà vẫn bảo toàn dữ liệu cần giữ và có khả năng quay lui.

## 1. Image, container và cấu hình khởi tạo

Image là mẫu chỉ đọc dùng để tạo container. Image gồm các lớp filesystem và metadata như command mặc định, entrypoint, user, working directory, environment mặc định, exposed ports và volume declarations. Khi tạo container, runtime kết hợp image với cấu hình runtime được cung cấp để tạo một container cụ thể.

Container có thêm trạng thái riêng:

- Writable layer của container.
- Environment variables được truyền lúc create.
- Command/entrypoint override.
- Port bindings và network attachments.
- Mounts, volumes và bind mounts.
- Resource limits, restart policy, security options và các thiết lập runtime khác.

Những thiết lập này thuộc cấu hình của container đã được tạo. Sửa Dockerfile hoặc Compose YAML trên đĩa không tự cập nhật cấu hình của container đang tồn tại. Tương tự, thay đổi tag trong registry không làm container hiện tại chuyển sang image mới.

```mermaid
flowchart TB
    SRC[Source code + Dockerfile] --> BUILD[Build image]
    BUILD --> IMG[Image digest]
    CFG[Runtime configuration] --> CREATE[Create container]
    IMG --> CREATE
    CREATE --> RUN[Running container]
    RUN --> WRITE[Writable layer + process state]
    DATA[Named volumes / external data] -. persist independently .-> CREATE
    DATA -. survive replacement .-> RUN
```

Khi cần cập nhật image hoặc cấu hình create-time, quy trình phổ biến là:

1. Xác định source revision và image mới.
2. Chuẩn bị cấu hình runtime mới.
3. Pull hoặc build image.
4. Tạo container mới từ image và cấu hình mới.
5. Xác minh health, kết nối và chức năng.
6. Chuyển traffic hoặc hoàn tất thay thế theo cách triển khai.
7. Giữ lại image/config version trước đó để rollback khi cần.

## 2. Vì sao không sửa trực tiếp container đang chạy?

Container được thiết kế để tạo từ image và cấu hình xác định. Sửa trực tiếp filesystem trong container đang chạy có thể tạo ra trạng thái khác với image gốc và khó tái tạo.

Ví dụ, kỹ sư có thể vào container và sửa file:

```bash
docker exec -it orders-api sh
```

Sau đó dùng editor hoặc shell command thay đổi `/app/config/application.yml`. Thay đổi có thể hoạt động tạm thời, nhưng:

- Không được ghi nhận trong Dockerfile hoặc cấu hình triển khai.
- Container mới tạo từ cùng image sẽ không có thay đổi đó.
- Khi container bị recreate, writable layer cũ bị bỏ và thay đổi có thể mất.
- Hai replica có thể chạy hai nội dung cấu hình khác nhau.
- Khó truy vết ai sửa, sửa lúc nào và chính xác sửa gì.
- Khó kiểm thử, rollback hoặc tái tạo môi trường.

Sửa trực tiếp có thể hữu ích cho chẩn đoán ngắn hạn trong lab, nhưng kết quả cần được đưa trở lại source/config quản lý và triển khai qua quy trình chuẩn. Không dùng `docker exec` như quy trình phát hành phiên bản.

## 3. Những thay đổi nào yêu cầu recreate?

| Thay đổi | Container hiện tại tự nhận thay đổi? | Cách áp dụng phổ biến |
|---|---|---|
| Image mới được build hoặc pull | Không | Recreate container từ image mới |
| Tag image được cập nhật trên registry | Không | Pull tag mới rồi recreate; tốt hơn là pin digest |
| Dockerfile hoặc entrypoint trong image thay đổi | Không | Build image mới và recreate |
| Environment variable truyền lúc create | Không | Cập nhật cấu hình và recreate |
| Command/entrypoint override | Không | Recreate với command mới |
| Port mapping | Không | Recreate với port bindings mới |
| Network attachment/IPAM settings | Không tự đổi theo Compose file | Cập nhật network và recreate/reconnect theo nhu cầu |
| Resource limit, restart policy hoặc security options | Không phải mọi thuộc tính đều thay đổi được khi container chạy | Dùng `docker update` cho các thuộc tính được hỗ trợ; nếu cấu hình không hỗ trợ update thì recreate |
| Nội dung file trên bind mount | Có thể nhìn thấy thay đổi của file host, tùy mount và cách ứng dụng đọc file | Reload ứng dụng hoặc recreate theo quy trình cấu hình |
| Nội dung named volume | Thường được container nhìn thấy trực tiếp qua mount | Cập nhật dữ liệu theo quy trình ứng dụng; không cần recreate chỉ vì nội dung volume đổi |

`docker update` có thể thay đổi một số giới hạn tài nguyên và restart policy được Docker hỗ trợ, nhưng không biến container hiện tại thành một container được tạo từ image/config mới. Cần phân biệt cập nhật thuộc tính runtime được hỗ trợ với thay đổi định nghĩa container.

## 4. Writable layer và dữ liệu cần giữ

Mỗi container có writable layer riêng nằm trên các image layers chỉ đọc. Dữ liệu được ghi vào filesystem của container có thể biến mất khi container bị xóa/recreate.

Không nên lưu dữ liệu cần tồn tại lâu dài chỉ trong writable layer, ví dụ:

- Database files.
- User uploads.
- Tệp giao dịch hoặc tài liệu cần lưu giữ.
- Queue/spool data cần tồn tại qua lần thay thế container.
- Các file state mà ứng dụng cần sau restart/recreate.

Hãy đặt dữ liệu bền vững trong named volume, bind mount có quản lý hoặc hệ thống lưu trữ bên ngoài. Container mới có thể mount lại cùng volume để tiếp tục sử dụng dữ liệu.

### 4.1. Ví dụ dữ liệu database trong named volume

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Khi service `db` được recreate từ image mới, named volume `db-data` vẫn tồn tại và được mount lại vào đường dẫn dữ liệu PostgreSQL. Việc giữ volume không có nghĩa image mới luôn tương thích với format dữ liệu cũ; cần đọc hướng dẫn nâng cấp database, backup và migration trước khi đổi major version.

### 4.2. Bind mount cho file do host quản lý

```yaml
services:
  api:
    image: example/orders-api:1.0
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

Bind mount đưa thư mục host vào container. Container mới có thể mount cùng source path. File được host cập nhật có thể xuất hiện trong container tùy loại mount; tuy nhiên ứng dụng có tự reload hay không là chuyện khác. Nếu ứng dụng chỉ đọc cấu hình một lần lúc startup, cần reload có kiểm soát hoặc recreate để nạp cấu hình mới.

### 4.3. Anonymous volume và dữ liệu khó quản lý

Anonymous volume có thể được tạo tự động khi image khai báo `VOLUME` hoặc khi runtime yêu cầu. Khi recreate container, việc giữ hay tạo volume mới phụ thuộc lệnh và tùy chọn được dùng. Nếu dữ liệu cần được quản lý lâu dài, nên khai báo named volume có tên rõ ràng và backup/restore theo quy trình.

Không dùng `docker compose down -v` khi cần giữ named volume. Tùy chọn `-v` yêu cầu xóa các volume được Compose quản lý cho project và có thể làm mất dữ liệu.

## 5. Thay đổi image: build/pull và recreate

### 5.1. Build image mới

Sau khi sửa source hoặc Dockerfile, build image mới:

```bash
docker build -t registry.example.com/platform/orders-api:1.5.0 .
```

Với Compose:

```bash
docker compose build api
```

Build tạo image mới theo build context và Dockerfile. Nó không tự thay image mà container hiện tại đang sử dụng.

### 5.2. Pull image mới từ registry

Nếu image đã được pipeline build và push:

```bash
docker pull registry.example.com/platform/orders-api:1.5.0
```

Hoặc:

```bash
docker compose pull api
```

Pull cập nhật image trong local image store. Container hiện tại vẫn chạy với image ID đã dùng lúc create. Muốn sử dụng image vừa pull, cần recreate container.

### 5.3. Dùng digest để xác định image chính xác

Tag có thể được cập nhật để trỏ sang image khác. Với môi trường cần tính tái lập và rollback rõ ràng, nên dùng digest:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

Digest ở đây là placeholder minh họa. Trong triển khai thật, lấy digest do registry/build pipeline trả về. Lưu digest đang chạy để có thể xác định và quay lại đúng artifact trước đó.

### 5.4. Recreate bằng Docker CLI

Với một container chạy từ image mới, quy trình thủ công có thể gồm:

```bash
docker stop orders-api
docker rm orders-api
docker run -d \
  --name orders-api \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  --env-file ./config/orders-api.env \
  --mount type=volume,src=orders-data,dst=/var/lib/orders \
  registry.example.com/platform/orders-api:1.5.0
```

Ví dụ này minh họa việc tạo container mới từ image mới, đồng thời cấp lại restart policy, port, environment file và named volume. Trước khi xóa container cũ, cần xác nhận dữ liệu cần giữ đã nằm trong volume/external storage và cấu hình cũ đã được lưu để rollback.

Đối với workload quan trọng, không nên thực hiện thủ công từng lệnh mà không có quy trình kiểm soát. Dùng Compose hoặc hệ thống triển khai để quản lý cấu hình và thứ tự thay thế.

## 6. Thay đổi cấu hình: environment, command, port và mounts

### 6.1. Environment variables

Environment variables của container được cố định khi tạo process/container. Thay file `.env` hoặc giá trị `environment` trong Compose không sửa environment của process đang chạy.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.5.0
    environment:
      APP_PROFILE: production
      LOG_LEVEL: INFO
```

Sau khi thay `LOG_LEVEL` trong Compose file, cần recreate service để process mới nhận giá trị mới, trừ khi ứng dụng có một cơ chế cấu hình động riêng được thiết kế và kiểm soát.

Không ghi password hoặc token nhạy cảm vào file `.env` được commit. Dùng secrets hoặc secret manager phù hợp; khi secret được rotate, cần bảo đảm container mới nhận đúng secret version và ứng dụng có quy trình reconnect.

### 6.2. Command và entrypoint

Command/entrypoint override được áp dụng lúc create. Sửa Compose `command` hoặc Dockerfile `ENTRYPOINT` không thay đổi process đang chạy. Rebuild image nếu entrypoint nằm trong image, hoặc recreate với command override mới nếu cấu hình nằm ở Compose/runtime.

### 6.3. Port và network

Port bindings và network settings thuộc cấu hình create/runtime. Nếu đổi host port, network membership hoặc static IP trong Compose, cần để Compose recreate/reconfigure container theo hỗ trợ của phiên bản. Kiểm tra `docker inspect` sau deploy để xác nhận port/network thực tế.

### 6.4. File cấu hình được mount

Với bind mount thư mục, file host được cập nhật có thể nhìn thấy ngay trong container. Nhưng ứng dụng có thể cache config trong memory và không tự đọc lại. Với bind mount một file đơn lẻ, cách thay file bằng thao tác atomic rename trên host có thể tạo khác biệt do mount giữ tham chiếu đến inode cũ tùy filesystem/implementation. Cần kiểm tra hành vi thực tế.

Các chiến lược thường dùng:

- Dùng config versioned và recreate container để nạp version mới.
- Gọi reload endpoint/signal nếu ứng dụng hỗ trợ reload an toàn.
- Dùng orchestrator/config provider có cơ chế cập nhật và rollout được xác định.
- Giữ cấu hình nhạy cảm trong secret store, giới hạn quyền đọc và ghi log.

Không giả định rằng file mount đổi thì ứng dụng tự cập nhật mọi cấu hình.

## 7. Recreate container bằng Docker Compose

Compose đọc YAML, resolve image/configuration và so sánh với trạng thái container hiện có. Khi phát hiện thay đổi cần áp dụng, `docker compose up` có thể dừng và recreate service container.

### 7.1. Cập nhật image và cấu hình

Một workflow phổ biến:

```bash
docker compose config
docker compose pull api
docker compose up -d api
```

`docker compose config` kiểm tra và render Compose model sau nội suy biến. `pull` lấy image đã khai báo. `up -d` tạo hoặc cập nhật container theo model mới và giữ các volume được khai báo để tái sử dụng.

Nếu service dùng Dockerfile build tại chỗ:

```bash
docker compose build api
docker compose up -d api
```

Compose có thể phát hiện image/configuration thay đổi và recreate container. Nếu cần buộc recreate dù Compose không phát hiện khác biệt:

```bash
docker compose up -d --force-recreate api
```

### 7.2. Chỉ recreate service cần thay đổi

Nếu chỉ API đổi image, có thể giới hạn thao tác:

```bash
docker compose up -d --no-deps api
```

`--no-deps` ngăn Compose tự khởi động/recreate các dependency được khai báo cho service đó. Chỉ dùng khi dependency đã hoạt động và không cần thay đổi. Nếu database hoặc network dependency cũng cần cập nhật, không bỏ qua chúng.

### 7.3. Điều khiển việc recreate

Một số tùy chọn hữu ích:

| Tùy chọn | Ý nghĩa |
|---|---|
| `--force-recreate` | Buộc recreate container dù Compose không phát hiện thay đổi |
| `--no-recreate` | Không recreate container đang tồn tại |
| `--no-deps` | Không khởi động/recreate dependency của service được chỉ định |
| `--pull always` | Luôn thử pull image trước khi chạy nếu image reference cho phép |
| `--build` | Build image trước khi tạo/cập nhật container |
| `--renew-anon-volumes` | Tạo volume mới cho anonymous volumes thay vì dùng lại volume cũ |
| `--remove-orphans` | Xóa container thuộc project nhưng không còn service trong Compose model |

Đọc `docker compose up --help` trên phiên bản đang dùng vì tùy chọn và behavior có thể khác theo release. `--renew-anon-volumes` có thể làm ứng dụng không còn thấy dữ liệu trong anonymous volume cũ; chỉ dùng khi đã hiểu rõ dữ liệu cần giữ.

### 7.4. `restart` không giống `recreate`

```bash
docker compose restart api
```

`restart` dừng và khởi động lại container hiện có. Nó không pull image mới, không áp dụng environment/port/command mới từ Compose YAML và không thay đổi image mà container đang sử dụng.

Khi cần đổi image hoặc cấu hình create-time, dùng `docker compose up` để recreate theo model mới. Khi chỉ cần khởi động lại process/container sau sự cố mà không đổi định nghĩa, `restart` mới là thao tác phù hợp.

## 8. Vòng đời trước và sau khi recreate

Một lần recreate thường đi qua các trạng thái:

1. Compose xác định service cần thay đổi.
2. Image mới được pull/build nếu cần.
3. Container cũ được dừng theo timeout/grace period.
4. Container cũ được thay thế bằng container mới theo cấu hình mới.
5. Volume/network được gắn lại hoặc tạo theo Compose model.
6. Process mới khởi động và health check bắt đầu.
7. Operator xác minh service và traffic.

Với một service/replica duy nhất, quá trình thay thế có thể tạo khoảng downtime vì container cũ phải dừng trước hoặc trong khi container mới được tạo. Docker Compose trên một host không tự bảo đảm rolling update hay zero downtime chỉ nhờ `up -d`.

Nếu yêu cầu không gián đoạn, cần kiến trúc có nhiều replica và cơ chế traffic routing/health-aware rollout, ví dụ reverse proxy/load balancer kết hợp chiến lược blue-green hoặc orchestrator có rolling update. Phải xác minh khả năng tương thích dữ liệu và session giữa các phiên bản.

## 9. Bảo toàn dữ liệu khi recreate

### 9.1. Tách application image và persistent data

Image chứa code, runtime và file bất biến cần cho ứng dụng. Persistent data nên nằm ngoài container writable layer.

Ví dụ:

```yaml
services:
  api:
    image: example/orders-api:1.5.0
    volumes:
      - uploads:/app/uploads

  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  uploads:
  db-data:
```

Khi API hoặc database được recreate, Compose mount lại named volume. Tuy nhiên, dữ liệu phải tương thích với phiên bản ứng dụng/database mới.

### 9.2. Backup trước thay đổi có rủi ro

Trước khi nâng cấp database, đổi schema hoặc thay format file, cần:

- Xác định volume và external storage đang giữ dữ liệu.
- Chọn backup method nhất quán với ứng dụng/database.
- Kiểm tra backup có thể restore.
- Ghi nhận version image hiện tại và schema version.
- Xác định migration có thể rollback hay chỉ forward-fix.
- Lập kế hoạch tương thích giữa phiên bản cũ và mới.

Không xem việc volume còn tồn tại là bằng chứng dữ liệu có thể phục hồi. Backup chỉ có giá trị khi quy trình restore đã được kiểm tra.

### 9.3. Migration dữ liệu và schema

Nếu phiên bản mới yêu cầu schema mới, migration phải được điều phối rõ ràng. Các chiến lược thường dùng:

- Expand/contract: thêm cấu trúc tương thích trước, triển khai code mới, chuyển dữ liệu rồi mới xóa cấu trúc cũ ở release sau.
- Migration job chạy một lần và phải kết thúc thành công trước khi API mới nhận traffic.
- Backup/restore hoặc snapshot trước migration có rủi ro.
- Duy trì khả năng code cũ và mới cùng đọc/ghi dữ liệu trong thời gian rollout nếu dùng nhiều replica.

Không khởi động đồng thời nhiều migration process nếu migration không được thiết kế idempotent/lock an toàn.

## 10. Health check và readiness sau recreate

Container mới ở trạng thái `Up` chưa chắc đã sẵn sàng nhận traffic. Cần kiểm tra:

- Process chính đã khởi động và không thoát ngay.
- Health check chuyển sang `healthy` nếu image có `HEALTHCHECK`.
- Readiness endpoint trả trạng thái cho phép phục vụ.
- Dependency cần thiết có thể truy cập.
- Log không có lỗi cấu hình, migration hoặc authentication.
- Port/network/volume đúng như cấu hình mong muốn.

Ví dụ:

```bash
docker compose ps
docker compose logs --tail=100 api
docker inspect <api-container> --format '{{json .State.Health}}'
```

Nếu dùng load balancer, chỉ chuyển traffic đến instance đã ready. Với ứng dụng có startup lâu, đặt health check start period và timeout phù hợp để không đánh dấu unhealthy quá sớm.

## 11. Rollback khi image hoặc cấu hình mới gặp lỗi

Rollback cần có artifact và cấu hình phiên bản trước đó. Trước deploy, lưu:

- Image digest hoặc tag bất biến của bản hiện tại.
- Compose file/config version đã deploy.
- Secret/config version reference phù hợp.
- Schema/database version và kế hoạch tương thích.
- Các thay đổi external dependency hoặc network.

Nếu release mới lỗi, khôi phục image/config version trước rồi recreate lại:

```bash
docker compose pull api
docker compose up -d api
```

Các lệnh trên chỉ có ý nghĩa sau khi Compose file đã được đổi về image reference và cấu hình phiên bản trước. Nếu dùng digest, đặt lại đúng digest đã ghi nhận trước deploy.

Không chỉ đổi tag về `latest` hoặc `stable` nếu tag có thể đã bị cập nhật. Rollback theo digest cụ thể giúp xác định artifact chính xác hơn.

### 11.1. Rollback code không luôn rollback được data

Nếu release mới đã chạy migration phá vỡ tương thích, quay lại image cũ có thể không hoạt động với schema mới. Trước migration cần đánh giá khả năng tương thích ngược và cách phục hồi dữ liệu. Một số migration không thể đảo ngược an toàn; khi đó cần forward-fix hoặc restore từ backup đã kiểm tra.

### 11.2. Giữ lại image cũ

Không xóa image cũ ngay sau deploy. Giữ artifact theo retention policy đủ lâu cho rollback, điều tra và audit. Registry retention cần bảo đảm digest đã deploy không bị garbage-collect trong thời gian còn cần.

## 12. Chiến lược triển khai ít gián đoạn

### 12.1. Recreate đơn giản trên một host

Với ứng dụng nội bộ hoặc lab, có thể chấp nhận downtime ngắn:

```bash
docker compose pull api
docker compose up -d api
docker compose ps
```

Đây là quy trình đơn giản nhưng không bảo đảm zero downtime. Client cần có retry phù hợp và operator cần xác minh service sau thay thế.

### 12.2. Blue-green

Blue-green dùng hai nhóm instance:

- Blue: phiên bản đang phục vụ traffic.
- Green: phiên bản mới được tạo và kiểm tra riêng.

Sau khi green ready, load balancer/proxy chuyển traffic sang green. Nếu có lỗi, chuyển lại blue. Cách này cần đủ tài nguyên chạy song song và dữ liệu phải tương thích trong giai đoạn hai phiên bản cùng tồn tại.

### 12.3. Rolling update

Rolling update thay từng replica theo đợt. Cần có nhiều replica, health-aware traffic routing, giới hạn số instance unavailable và khả năng tương thích dữ liệu. Docker Compose local không cung cấp scheduler cluster và rolling update orchestration tương đương một nền tảng điều phối; không nên coi việc `up -d` là rolling update.

### 12.4. Reverse proxy và nhiều container độc lập

Trên một host, có thể tạo container mới với tên/port nội bộ khác, kiểm tra rồi cập nhật reverse proxy để chuyển traffic. Tuy nhiên, cần quản lý service discovery, volume, session, connection draining và dọn container cũ sau khi xác nhận. Không để hai phiên bản cùng ghi dữ liệu nếu schema/behavior không tương thích.

## 13. Docker Compose mẫu với image version và volume ổn định

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.5.0
    restart: unless-stopped
    environment:
      APP_PROFILE: production
      LOG_LEVEL: INFO
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - uploads:/app/uploads
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/live"]
      interval: 20s
      timeout: 3s
      retries: 3
      start_period: 30s

volumes:
  uploads:
```

Khi đổi image version hoặc environment variable, cập nhật Compose file rồi chạy:

```bash
docker compose config
docker compose pull api
docker compose up -d api
docker compose ps
```

Compose thay container theo model mới và gắn lại named volume `uploads`. Dữ liệu upload không nằm trong writable layer nên có thể tồn tại qua recreate. Cần xác minh permission và tương thích ứng dụng với dữ liệu cũ.

Ví dụ health check dùng `curl`, vì vậy image phải có công cụ này. Nếu image không có, thay bằng probe phù hợp được đóng gói hoặc dùng endpoint/tool sẵn có.

## 14. Những lệnh cần phân biệt

| Lệnh | Hành vi | Dùng khi |
|---|---|---|
| `docker restart CONTAINER` | Restart cùng container hiện tại | Cần khởi động lại process mà không đổi image/config |
| `docker stop` + `docker start` | Dừng và chạy lại cùng container | Vận hành thủ công với cấu hình hiện có |
| `docker rm` + `docker run` | Xóa container cũ và tạo container mới | Thay đổi image hoặc create-time config bằng CLI |
| `docker compose restart SERVICE` | Restart container service hiện tại | Không cần áp dụng image/Compose model mới |
| `docker compose up -d SERVICE` | Tạo/cập nhật service theo Compose model, recreate khi cần | Thay image hoặc cấu hình service |
| `docker compose up -d --force-recreate SERVICE` | Buộc thay container | Cần chắc chắn tạo lại dù Compose không phát hiện thay đổi |
| `docker compose down` | Dừng/xóa container và network của project | Dừng toàn bộ project; volume named mặc định được giữ |
| `docker compose down -v` | Ngoài container/network, yêu cầu xóa volume thuộc project | Chỉ khi chủ đích xóa dữ liệu volume |

Không dùng `restart` để mong nhận image mới. Không dùng `down -v` như bước mặc định của deployment vì có thể xóa persistent data.

## 15. Quy trình triển khai có kiểm soát

Một checklist triển khai có thể gồm:

1. Xác nhận source revision, image digest và cấu hình release.
2. Build/test image hoặc pull artifact đã được CI phát hành.
3. Xem Compose model bằng `docker compose config`.
4. Xác định dữ liệu persistent, backup và migration cần thiết.
5. Ghi lại image/config version hiện tại để rollback.
6. Kiểm tra port, network, volume, secret và resource settings của bản mới.
7. Pull/build image mới.
8. Recreate service theo chiến lược được chọn.
9. Kiểm tra process, health, readiness, dependency và log.
10. Kiểm tra request nghiệp vụ và metric sau khi chuyển traffic.
11. Giữ image/config cũ theo retention policy.
12. Rollback hoặc forward-fix nếu điều kiện xác minh không đạt.

Với dịch vụ có dữ liệu, thêm bước backup/restore verification và migration compatibility. Với nhiều replica, bổ sung traffic drain, rollout batch và kiểm soát số instance unavailable.

## 16. Thực hành: đổi image và cấu hình bằng Compose

Thực hiện trong project lab, dùng image và dữ liệu thử nghiệm.

### 16.1. Tạo Compose file phiên bản đầu

```yaml
services:
  web:
    image: nginx:1.26-alpine
    environment:
      APP_RELEASE: v1
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - web-data:/usr/share/nginx/html

volumes:
  web-data:
```

Khởi động:

```bash
docker compose up -d
docker compose ps
docker compose exec web sh -c 'echo persistent-data > /usr/share/nginx/html/release.txt'
```

Ghi nhận container ID, image và nội dung file trong named volume.

### 16.2. Đổi image/config

Sửa Compose file sang image version khác đã được chọn cho lab và đổi `APP_RELEASE`:

```yaml
services:
  web:
    image: nginx:1.27-alpine
    environment:
      APP_RELEASE: v2
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - web-data:/usr/share/nginx/html

volumes:
  web-data:
```

Kiểm tra model và recreate:

```bash
docker compose config
docker compose pull web
docker compose up -d web
```

### 16.3. Xác minh container mới và dữ liệu còn lại

```bash
docker compose ps
docker compose exec web printenv APP_RELEASE
docker compose exec web cat /usr/share/nginx/html/release.txt
```

Xác nhận environment mới là `v2`, container dùng image mới và file `release.txt` trong named volume vẫn còn. Có thể so sánh container ID trước/sau để nhận biết container đã được thay thế.

### 16.4. Thử rollback

Đổi Compose file về image/config phiên bản đầu, sau đó chạy `docker compose up -d web` để recreate. Xác nhận environment quay lại `v1` và dữ liệu volume vẫn còn.

### 16.5. Dọn dẹp

```bash
docker compose down
```

Lệnh này giữ named volume `web-data`. Nếu đây chỉ là dữ liệu lab và muốn xóa, kiểm tra đúng project rồi mới dùng:

```bash
docker compose down -v
```

## 17. Lỗi thường gặp khi recreate

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Đã sửa Compose nhưng container vẫn dùng image cũ | Chỉ chạy `restart`, chưa pull/build hoặc chưa `up` để recreate | Pull/build image và chạy `docker compose up -d SERVICE` |
| Environment trong process không đổi | Environment được chốt lúc create | Cập nhật Compose config và recreate container |
| File sửa trong container biến mất sau deploy | Thay đổi nằm trong writable layer | Đưa dữ liệu cần giữ vào named volume/bind mount hoặc external storage |
| Recreate làm database không khởi động | Volume/data format không tương thích image mới hoặc permission sai | Kiểm tra migration, owner/mode và database upgrade path |
| Upload biến mất | Upload nằm trong container filesystem hoặc anonymous volume bị thay | Dùng named volume/external object storage và xác minh mount |
| Port conflict khi tạo container mới | Host port đang được service khác giữ | Kiểm tra mapping/listener và chọn port/bind phù hợp |
| Container mới `Up` nhưng không phục vụ | Ứng dụng chưa ready, health check sai hoặc dependency lỗi | Kiểm tra readiness, health, log và dependency |
| Compose không recreate dù mong đợi | Thay đổi không nằm trong phần Compose so sánh hoặc image tag chưa được pull | Kiểm tra config/image ID và dùng `--force-recreate` khi có chủ đích |
| `--force-recreate` làm downtime | Service chỉ có một instance hoặc không có traffic switching | Dùng nhiều replica/proxy/orchestrator nếu cần giảm gián đoạn |
| Rollback image nhưng ứng dụng vẫn lỗi | Schema/data đã thay đổi không tương thích ngược | Thiết kế migration expand/contract, backup và rollback data plan |
| Volume bị xóa | Dùng `down -v` hoặc remove volume | Restore từ backup; tránh xóa volume trong deployment thông thường |

## 18. Nguyên tắc vận hành

- Xem image và container config là đầu vào cố định của một lần create.
- Thay đổi Dockerfile/image, environment, command, port hoặc security settings bằng quy trình tạo container mới.
- Dùng image tag bất biến hoặc digest để nhận diện artifact chính xác.
- Dùng `docker compose up` để áp dụng Compose model; phân biệt với `restart`.
- Chỉ dùng `--force-recreate` khi cần và hiểu tác động downtime.
- Đặt dữ liệu cần giữ trong named volume, bind mount có kiểm soát hoặc external storage.
- Không lưu state quan trọng trong writable layer của container.
- Backup và kiểm tra khả năng restore trước migration có rủi ro.
- Xác minh health/readiness và request thực tế trước khi coi release thành công.
- Lưu image/config version trước đó để rollback.
- Không dùng `docker compose down -v` như thao tác deploy mặc định.
- Nếu cần zero downtime, dùng nhiều instance và cơ chế routing/rollout phù hợp; không giả định Compose đơn host tự cung cấp rolling update.

## 19. Kết luận

Container đang chạy được tạo từ image và cấu hình tại thời điểm create. Sửa Dockerfile, đổi image tag, environment variable, command hoặc port mapping không tự cập nhật container hiện tại. Khi cần áp dụng những thay đổi này, hãy build/pull image và recreate container bằng Docker CLI hoặc Compose.

Quy trình recreate an toàn cần tách application image khỏi persistent data, giữ named volume hoặc external storage, kiểm tra health/readiness, ghi lại digest/config version và chuẩn bị rollback. Với Compose, `up -d` áp dụng model mới và recreate khi cần; `restart` chỉ khởi động lại container cũ. Tạo lại container theo cấu hình có kiểm soát giúp deployment có thể tái lập, dễ truy vết và giảm sai lệch giữa các môi trường.
