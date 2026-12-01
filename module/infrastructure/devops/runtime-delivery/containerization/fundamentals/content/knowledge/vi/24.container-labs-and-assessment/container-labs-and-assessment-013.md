# Bài đánh giá lựa chọn image, mạng, lưu trữ và giới hạn tài nguyên cho một ứng dụng

Bài đánh giá này yêu cầu thiết kế cách đóng gói và vận hành một ứng dụng web/API bằng container trên một Docker host có tài nguyên hữu hạn. Người học phải lựa chọn image phù hợp, phân tách network, quyết định dữ liệu nào cần lưu bền vững, thiết lập volume và giới hạn CPU/memory/PID, sau đó giải thích cách kiểm chứng cấu hình. Một thiết kế đạt yêu cầu cần cân bằng khả năng chạy, khả năng bảo trì, bảo mật và mức sử dụng tài nguyên; chỉ viết được một file Compose chạy qua cú pháp là chưa đủ.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tổng hợp các năng lực đó trong một tình huống có yêu cầu cụ thể, có sản phẩm cần nộp, tiêu chí chấp nhận và rubric để tự đánh giá.

## 1. Mục tiêu đánh giá

Sau bài này, người học có thể:

- Chọn image và base image dựa trên runtime, dependency, platform, vòng đời hỗ trợ và bề mặt tấn công.
- Thiết kế network để chỉ công bố những endpoint cần thiết.
- Phân biệt dữ liệu tạm, dữ liệu bền vững, named volume và bind mount.
- Chọn quyền sở hữu dữ liệu phù hợp với user chạy trong container.
- Phân bổ CPU, memory và PID limit theo ngân sách host.
- Viết cấu hình Compose có thể đọc, kiểm tra và vận hành.
- Kiểm chứng image, network, mount và resource limits sau khi tạo container.
- Giải thích trade-off và những giả định còn cần đo bằng thử nghiệm tải.

## 2. Tình huống

Bạn được giao triển khai một ứng dụng quản lý đơn hàng nội bộ tên order-api. Ứng dụng có kiến trúc gồm reverse proxy, API và PostgreSQL. API được viết bằng Java 21/Spring Boot; database lưu trạng thái đơn hàng; người dùng tải lên một số tài liệu đính kèm.

Môi trường triển khai có các thông tin:

| Thành phần | Yêu cầu hoặc giới hạn |
|---|---|
| Docker host | Linux, 4 vCPU, RAM 8 GiB |
| Ngân sách hệ thống | Dành khoảng 2 GiB cho OS, Docker daemon, monitoring và dự phòng vận hành |
| Ứng dụng | Một API Spring Boot chạy Java 21 |
| Database | PostgreSQL, dữ liệu hiện tại khoảng 50 GiB |
| File upload | Dữ liệu đính kèm cần tồn tại sau khi recreate API container |
| Truy cập | Người dùng đi qua reverse proxy HTTPS |
| Network | Database không được truy cập trực tiếp từ client bên ngoài |
| Image | Phải truy vết được source revision và image digest |
| Bảo mật | Process ứng dụng chạy bằng user không đặc quyền; secret không ghi trong image |
| Tài nguyên | Không để một container có thể sử dụng không giới hạn CPU hoặc memory trên host dùng chung |
| Khôi phục | Database và file upload cần có backup theo chính sách của tổ chức |

Bạn có thể giả định Docker Compose plugin và Docker Engine đã được cài trên host. Bạn chưa được cung cấp kết quả benchmark, vì vậy mọi resource limit ban đầu phải được xem là cấu hình khởi điểm và cần xác minh bằng đo đạc.

## 3. Sơ đồ kiến trúc cần thiết kế

Thiết kế tối thiểu gồm ba service:

~~~text
Client
  |
  | HTTPS
  v
Reverse proxy
  |
  | network edge
  v
Order API
  |
  | network data
  v
PostgreSQL

Persistent data:
  PostgreSQL  -> named volume db_data
  Uploads     -> named volume api_uploads
~~~

Các nguyên tắc ban đầu:

- Chỉ reverse proxy nhận traffic từ host hoặc ingress.
- API chỉ nhận request từ reverse proxy và giao tiếp với database.
- PostgreSQL chỉ tham gia network dữ liệu.
- Database không publish port ra host.
- Dữ liệu database và file upload không nằm trong writable layer của container.
- Secret được cấp lúc runtime bằng cơ chế phù hợp.
- Mỗi service có resource limit phù hợp với vai trò.

Bạn có thể đề xuất kiến trúc khác nếu giải thích được cách nó đáp ứng toàn bộ yêu cầu.

## 4. Phần A — Lựa chọn image

### 4.1. Nhiệm vụ

Chọn image cho:

1. order-api.
2. PostgreSQL.
3. Reverse proxy.

Với từng image, ghi rõ:

- Repository và tag dự kiến.
- OS/architecture hoặc platform.
- Runtime cần có.
- Vì sao chọn base image đó.
- Thành phần nào không cần đưa vào runtime image.
- Cách pin image bằng digest trong môi trường phát hành.
- Cách cập nhật bản vá mà không làm mất khả năng truy vết.

### 4.2. Tiêu chí lựa chọn

Đối với API Java:

- Dùng JRE runtime image nếu ứng dụng chỉ cần chạy JAR; không đưa Maven/JDK vào runtime stage nếu không cần.
- Ưu tiên base image được bảo trì và có nguồn phát hành đáng tin cậy.
- Chọn đúng Java major version và kiến trúc CPU.
- Chạy bằng UID/GID không đặc quyền.
- Dùng multi-stage build để tách compile/test khỏi runtime.
- Không copy .env, private key, credential hoặc thư mục .git vào image.

Đối với PostgreSQL:

- Chọn major version đã được ứng dụng hỗ trợ.
- Xác định chính sách cập nhật minor/patch release.
- Dùng image chính thức hoặc nguồn đã được tổ chức phê duyệt.
- Giữ data directory trong volume riêng.
- Không dùng latest làm định danh phát hành.

Đối với reverse proxy:

- Chọn image có hỗ trợ TLS, cấu hình route và logging cần thiết.
- Giữ cấu hình ở file được quản lý hoặc image đã version hóa.
- Chỉ mở cổng cần thiết.

### 4.3. Ví dụ Dockerfile cho API

Đoạn dưới minh họa multi-stage build. Đường dẫn JAR, phiên bản Maven và base image cần khớp với repository thực tế:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN useradd --system --uid 10001 --create-home app
COPY --from=build /workspace/target/*.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong pipeline phát hành, thay tag base image bằng reference đã xác minh và pin digest. Bước test phải chạy trước build release hoặc được gắn với chính image digest sẽ phát hành. Không dùng build lại một image khác sau khi đã kiểm tra rồi mặc nhiên coi đó là cùng artifact.

File .dockerignore tối thiểu cần xem xét:

~~~text
.git
.env
.env.*
target
*.log
secrets/
~~~

Chỉ ignore các path mà Dockerfile không cần. Nếu dự án dùng Maven Wrapper, file .mvn và mvnw có thể cần được đưa vào build context.

## 5. Phần B — Thiết kế network

### 5.1. Nhiệm vụ

Vẽ network topology và chỉ ra service nào tham gia từng network. Xác định:

- Host port nào được publish.
- Port nào chỉ tồn tại trong network nội bộ.
- Service nào có thể phân giải DNS tên service nào.
- Database có thể nhận kết nối từ client bên ngoài hay không.
- Traffic HTTPS kết thúc ở reverse proxy hay ở API.

### 5.2. Thiết kế khuyến nghị

Tạo hai user-defined bridge network:

- edge: kết nối reverse proxy với API.
- data: kết nối API với PostgreSQL, đặt internal: true nếu database network không cần truy cập ra ngoài.

Reverse proxy chỉ tham gia edge. API tham gia cả edge và data. PostgreSQL chỉ tham gia data.

~~~text
                 Host / Ingress
                       |
                127.0.0.1:8443
                       |
                 +-----------+
                 |  proxy    |
                 +-----------+
                       |
                 network edge
                       |
                 +-----------+
                 | order-api |
                 +-----------+
                       |
                 network data
                       |
                 +-----------+
                 | postgres  |
                 +-----------+
~~~

API có thể truy cập database bằng DNS service name db trên network data. Client bên ngoài không có đường truy cập trực tiếp tới database nếu không publish port và firewall/host policy cũng không mở đường khác.

### 5.3. Cổng publish

Chỉ publish cổng reverse proxy theo topology thực tế. Ví dụ:

~~~yaml
ports:
  - "127.0.0.1:8443:443"
~~~

Binding loopback phù hợp khi có ingress hoặc load balancer trên cùng host. Nếu client truy cập trực tiếp host, cần bind vào địa chỉ interface được phép và cấu hình firewall tương ứng. Không mặc định publish 8080:8080 cho API hoặc 5432:5432 cho PostgreSQL.

EXPOSE trong Dockerfile là metadata mô tả cổng ứng dụng; nó không tự publish port trên host.

## 6. Phần C — Lựa chọn lưu trữ và quyền sở hữu dữ liệu

### 6.1. Nhiệm vụ

Phân loại dữ liệu thành:

- Dữ liệu cần tồn tại qua container recreate.
- Dữ liệu tạm có thể tạo lại.
- Cấu hình và secret.
- Log và dữ liệu quan sát.

Với mỗi nhóm, chọn writable layer, named volume, bind mount, tmpfs hoặc hệ thống lưu trữ bên ngoài; giải thích lý do.

### 6.2. Thiết kế khuyến nghị

| Dữ liệu | Nơi lưu | Lý do |
|---|---|---|
| PostgreSQL data directory | Named volume db_data | Tách dữ liệu khỏi lifecycle container |
| File upload | Named volume api_uploads | Giữ file khi API container được thay thế |
| Cấu hình proxy | Bind mount read-only hoặc image cấu hình riêng | Dễ quản lý phiên bản và giới hạn ghi |
| Database password | Runtime secret | Không bake vào image hoặc commit vào Git |
| Temporary files | tmpfs hoặc thư mục tạm trong container | Không cần giữ lâu dài |
| Application logs | stdout/stderr và logging driver | Dễ thu thập, rotate và giám sát |

Không đặt database data trong writable layer. Không dùng anonymous volume cho dữ liệu quan trọng nếu cần quản lý lifecycle rõ ràng.

### 6.3. Quyền sở hữu

API image chạy bằng UID/GID 10001:10001 trong ví dụ. Volume upload phải cho phép identity đó đọc/ghi đúng thư mục cần thiết. PostgreSQL image có user riêng; không chown volume database bằng UID của API.

Trên Linux host, quyền truy cập được kiểm tra bằng UID/GID số, mode bits, ACL và các policy như SELinux. Username trong container không tự động khớp username host.

Với named volume mới, kiểm tra ownership thực tế sau lần khởi tạo đầu tiên. Với volume đã tồn tại, Dockerfile thay đổi không tự sửa metadata của volume đó.

### 6.4. Backup và khôi phục

Thiết kế cần ghi rõ:

- Công cụ backup native của PostgreSQL hoặc phương án physical backup phù hợp.
- Cách backup file upload.
- Cơ chế đảm bảo consistency giữa database metadata và file upload.
- Nơi lưu backup độc lập với Docker host.
- Retention, encryption, checksum và người chịu trách nhiệm.
- Restore test và thứ tự khôi phục.

Nếu database lưu metadata tham chiếu file upload, backup database và upload phải có điểm nhất quán chung hoặc có quy trình đối soát. Hai bản backup được tạo ở hai thời điểm khác nhau có thể làm metadata tham chiếu tới file không có trong bản sao.

## 7. Phần D — Giới hạn tài nguyên

### 7.1. Nhiệm vụ

Đề xuất CPU, memory và PID limit cho từng service. Tổng ngân sách cần để lại headroom cho OS, Docker daemon, monitoring, page cache và các tác vụ vận hành.

### 7.2. Ngân sách host

Host có 4 vCPU và 8 GiB RAM. Giả định khoảng 2 GiB dành cho OS, daemon, monitoring và dự phòng cơ bản. Phần còn lại là ngân sách tối đa tham khảo cho workload; không nên cấp hết phần đó dưới dạng hard limit nếu còn workload khác.

Một cấu hình khởi điểm có thể là:

| Service | CPU limit khởi điểm | Memory limit khởi điểm | PID limit khởi điểm |
|---|---:|---:|---:|
| Reverse proxy | 0,25 CPU | 256 MiB | 64 |
| Order API | 1 CPU | 1,5 GiB | 128 |
| PostgreSQL | 1,5 CPU | 2,5 GiB | 256 |
| Tổng | 2,75 CPU | 4,25 GiB | 448 |

Các con số này là giả định để bắt đầu đánh giá, không phải sizing production đã được chứng minh. Cần benchmark, theo dõi peak memory, CPU throttling, số thread/process, connection count và database cache để điều chỉnh.

### 7.3. Ý nghĩa giới hạn

- cpus: giới hạn lượng CPU time tương đương số CPU được phép dùng; không phải CPU reservation.
- mem_limit hoặc memory limit tương ứng: giới hạn cứng; vượt ngưỡng có thể kích hoạt OOM kill.
- pids_limit: giới hạn số process/task trong cgroup theo semantics của runtime/kernel.
- CPU shares/weight: trọng số tương đối khi tranh chấp CPU, không tương đương hard quota.
- Memory reservation: ngưỡng mềm/đảm bảo tương đối tùy runtime; không thay thế hard limit.

Không chọn memory limit chỉ bằng mức dùng trung bình. Cần tính startup peak, heap, native memory, thread stack, cache và số replica.

## 8. Phần E — Hoàn thiện cấu hình Compose

Đây là cấu hình tham khảo để học viên phát triển. Các image reference phải được thay bằng artifact đã build/kiểm tra và tag/digest đã xác minh; secret file phải tồn tại; proxy config và healthcheck của API cần được chuẩn bị theo ứng dụng.

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8443:443"
    volumes:
      - ./deploy/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./deploy/tls:/etc/nginx/tls:ro
    networks:
      - edge
    cpus: "0.25"
    mem_limit: 256m
    pids_limit: 64
    depends_on:
      api:
        condition: service_healthy

  api:
    image: registry.example.com/team/order-api:1.0
    user: "10001:10001"
    environment:
      SPRING_CONFIG_IMPORT: optional:configtree:/run/secrets/
      SPRING_DATASOURCE_URL: jdbc:postgresql://db:5432/orders
      SPRING_DATASOURCE_USERNAME: orders_app
    secrets:
      - source: db_password
        target: spring.datasource.password
    volumes:
      - api_uploads:/var/lib/order-api/uploads
    networks:
      - edge
      - data
    depends_on:
      db:
        condition: service_healthy
    cpus: "1.0"
    mem_limit: 1536m
    pids_limit: 128
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data
    cpus: "1.5"
    mem_limit: 2560m
    pids_limit: 256
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_app -d orders"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 20s

volumes:
  db_data:
  api_uploads:

networks:
  edge:
    driver: bridge
  data:
    driver: bridge
    internal: true

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Các điểm cần hoàn thiện trước khi dùng:

- Thay image ví dụ bằng image API đã build và các image proxy/database đã kiểm tra; pin digest cho release.
- Đảm bảo deploy/nginx.conf, deploy/tls và secret file tồn tại trong môi trường Compose.
- /app/healthcheck phải là chương trình có trong API image và kiểm tra readiness thực sự. Nếu không có, thay bằng healthcheck phù hợp; không giữ một lệnh giả định.
- Spring Boot cần hỗ trợ đọc cấu hình từ config tree. SPRING_CONFIG_IMPORT yêu cầu property file secret có tên khớp property spring.datasource.password.
- Chứng thư TLS phải được cấp và rotate theo quy trình riêng.
- Nếu host ingress không cùng máy, đổi host binding theo địa chỉ được phê duyệt và firewall policy.
- Cần kiểm tra cấu hình Compose với phiên bản Docker Compose đang dùng; không giả định mọi thuộc tính resource được hỗ trợ giống nhau trên mọi runtime.

Database không có ports mapping. API cũng không publish port trực tiếp ra host. API chỉ nhận traffic từ proxy qua network edge, và truy cập database qua network data.

## 9. Phần F — Kiểm chứng thiết kế

Học viên phải đưa ra các lệnh hoặc bằng chứng tương đương để chứng minh thiết kế hoạt động.

### 9.1. Kiểm tra cấu hình

~~~bash
docker compose config
~~~

Xác nhận image, volume, network, secret và resource limits được render đúng. Không chia sẻ output nguyên vẹn nếu chứa secret.

### 9.2. Pull image và kiểm tra metadata

~~~bash
docker compose pull
docker image inspect registry.example.com/team/order-api:1.0
~~~

Kiểm tra OS, architecture, digest, user, entrypoint, command và labels. Trong pipeline, ghi lại digest cụ thể.

### 9.3. Khởi chạy và kiểm tra trạng thái

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100
~~~

Xác nhận database healthy trước khi API nhận traffic. Kiểm tra healthcheck API và proxy.

### 9.4. Kiểm tra network và port

~~~bash
docker network ls
docker network inspect <project>_edge
docker network inspect <project>_data
docker port <proxy-container>
~~~

Chứng minh:

- Host chỉ publish port của proxy.
- API không có host port binding.
- PostgreSQL không có host port binding.
- API phân giải được db trong network data.
- Container không thuộc network không thể truy cập endpoint nội bộ theo thiết kế.

### 9.5. Kiểm tra volume

~~~bash
docker volume ls
docker volume inspect <project>_db_data
docker volume inspect <project>_api_uploads
docker inspect --format '{{json .Mounts}}' <api-container>
~~~

Tạo một file upload thử, recreate API container rồi xác nhận file vẫn tồn tại. Thực hiện trên dữ liệu test, không thao tác trực tiếp trên dữ liệu production.

### 9.6. Kiểm tra resource

~~~bash
docker stats --no-stream
docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' <api-container>
~~~

Đối chiếu giá trị thực tế với cấu hình mong đợi. Sau đó chạy workload test và quan sát CPU throttling, memory peak, OOM events, PID usage và latency.

## 10. Yêu cầu sản phẩm cần nộp

Nộp một gói thiết kế gồm:

1. Bảng lựa chọn image cho proxy, API và database, kèm lý do và chiến lược pin digest.
2. Sơ đồ network thể hiện service membership, cổng publish và đường truy cập database.
3. Bảng phân loại dữ liệu, mount type, backup method và data owner.
4. Bảng CPU, memory và PID limit cho từng service, kèm cách tính ngân sách.
5. File Compose hoàn chỉnh hoặc cấu hình tương đương.
6. Danh sách lệnh preflight và kiểm chứng sau khi chạy.
7. Giải thích các giả định, rủi ro và phép đo còn cần thực hiện.

Không đưa password, private key hoặc secret thật vào bài nộp. Dùng giá trị giả lập và ghi rõ cách secret được cấp khi runtime.

## 11. Tiêu chí chấp nhận

Thiết kế được xem là đạt khi:

- Image phù hợp với runtime và platform, không dùng latest làm định danh release.
- API chạy bằng user không đặc quyền.
- Image có thể truy vết tới source revision và digest.
- Chỉ reverse proxy publish port theo phạm vi được yêu cầu.
- Database không publish trực tiếp ra host.
- Network phân tách được traffic edge và data.
- Database data và uploads nằm trong storage bền vững.
- Secret không được bake vào image hoặc ghi thẳng vào repository.
- Resource limits được đặt cho từng service và tổng ngân sách có headroom.
- Có health check và dependency readiness phù hợp.
- Có kế hoạch backup/restore cho database và file upload.
- Có lệnh hoặc bằng chứng xác minh port, mounts và resource limits sau triển khai.

## 12. Rubric chấm điểm

| Hạng mục | Điểm | Bằng chứng cần có |
|---|---:|---|
| Image và runtime | 20 | Base image phù hợp, multi-stage, non-root, digest và metadata |
| Network | 20 | Phân tách edge/data, chỉ publish proxy, database không lộ |
| Storage và ownership | 20 | Named volume phù hợp, quyền đúng, backup/restore và retention |
| Resource limits | 20 | CPU, memory, PID có cơ sở và tổng ngân sách hợp lý |
| Kiểm chứng và giải thích | 20 | Compose config, inspect, health, stats, trade-off và rủi ro |
| **Tổng** | **100** | |

Gợi ý mức đánh giá:

- **90–100:** Thiết kế nhất quán, kiểm chứng được, giải thích rõ trade-off và có kế hoạch vận hành.
- **75–89:** Đáp ứng yêu cầu chính, còn thiếu một số bằng chứng hoặc chi tiết tối ưu.
- **60–74:** Chạy được ở mức cơ bản nhưng còn điểm yếu về network, storage, resource hoặc kiểm chứng.
- **Dưới 60:** Thiếu một hay nhiều yêu cầu cốt lõi hoặc thiết kế có rủi ro vận hành rõ rệt.

## 13. Câu hỏi phân tích sau khi hoàn thành

1. Nếu API chuyển từ Java 21 sang Java 25, những lớp nào của image cần thay đổi và cần kiểm thử lại điều gì?
2. Vì sao database không nên publish port chỉ để tiện debug? Có thể truy cập database an toàn từ môi trường quản trị bằng cách nào?
3. Nếu API được scale thành ba replica, named volume local cho uploads còn phù hợp không? Khi nào cần object storage hoặc shared storage?
4. Nếu database container bị recreate, điều gì bảo đảm dữ liệu vẫn tồn tại?
5. Nếu memory limit API giảm từ 1,5 GiB xuống 512 MiB, cần quan sát những chỉ số nào để quyết định có phù hợp?
6. CPU quota khác CPU shares/weight ở điểm nào?
7. Nếu container bị OOMKilled, cần kiểm tra log, inspect và cgroup metrics nào?
8. Vì sao docker compose down -v có thể nguy hiểm với dữ liệu database?
9. Nếu host chỉ có 2 vCPU và 4 GiB RAM, bạn sẽ điều chỉnh topology hoặc resource budget ra sao?
10. Nếu reverse proxy và API cùng nằm trong một network bridge, rủi ro và trade-off là gì?

## 14. Tình huống mở rộng

### Tình huống A — API cần scale ngang

Lưu lượng tăng và cần chạy ba API replica. Đánh giá:

- Cách reverse proxy cân bằng tải.
- API có stateless thực sự không.
- Session được lưu ở đâu.
- Upload có cần truy cập chung giữa các replica không.
- Database connection pool và tổng số connection.
- Tổng CPU/memory budget sau khi nhân số replica.

Nếu uploads nằm trong local named volume của từng container, file do replica A ghi có thể không có trên replica B. Đề xuất object storage hoặc shared storage phù hợp và giải thích consistency.

### Tình huống B — Database tăng trưởng nhanh

Dữ liệu tăng từ 50 GiB lên 300 GiB. Đánh giá:

- Dung lượng filesystem và quota.
- IOPS/throughput và latency.
- Backup window và thời gian restore.
- Snapshot/replication.
- Retention và chi phí lưu trữ.
- Kế hoạch migration sang storage phù hợp.

Không chỉ tăng memory limit để giải quyết vấn đề dung lượng disk.

### Tình huống C — Host thiếu memory

Host bắt đầu có OOM events khi API và database cùng chịu tải. Thu thập:

- docker stats.
- Container state và OOMKilled.
- Memory current/max trong cgroup.
- JVM heap và native memory.
- PostgreSQL shared buffers/cache.
- Tổng memory của các service và host.

Đề xuất điều chỉnh theo bằng chứng đo được, không tăng limit vượt RAM vật lý mà không đánh giá overcommit.

### Tình huống D — Khôi phục sau khi xóa nhầm volume

Volume database bị xóa nhưng backup còn tồn tại. Lập kế hoạch:

1. Xác định backup ID, thời điểm và database version.
2. Xác minh checksum và encryption key.
3. Tạo volume mới.
4. Restore theo phương pháp native.
5. Kiểm tra consistency và dữ liệu nghiệp vụ.
6. Khôi phục kết nối ứng dụng trong môi trường cô lập.
7. Chuyển traffic sau khi xác nhận.

Ghi rõ RPO/RTO thực tế và dữ liệu có thể mất.

## 15. Mẫu báo cáo quyết định thiết kế

Học viên có thể dùng cấu trúc sau:

~~~text
Application:
Source revision:
Image references and digests:

Image decisions:
- Proxy:
- API:
- Database:

Network:
- Published host ports:
- Internal networks:
- Service-to-service paths:

Storage:
- Database volume:
- Upload volume:
- Config/secrets:
- Backup and restore:
- Data owner:

Resource budget:
- Proxy CPU / memory / PIDs:
- API CPU / memory / PIDs:
- Database CPU / memory / PIDs:
- Host headroom:

Validation:
- Compose config:
- Image inspect:
- Network inspect:
- Volume inspect:
- Health:
- Resource observations:

Risks and assumptions:
Next measurements:
~~~

## 16. Tự đánh giá trước khi nộp

Trước khi nộp, tự trả lời:

- Tôi có giải thích được vì sao chọn từng image không?
- Tôi có thể chỉ ra chính xác port nào mở trên host không?
- Database có đường truy cập trực tiếp từ client bên ngoài không?
- Nếu xóa/recreate API container, upload có còn không?
- Nếu database container bị thay thế, dữ liệu có còn trong volume không?
- Tôi có biết ai chịu trách nhiệm dữ liệu và cách restore không?
- Tổng resource limit có phù hợp host và có headroom không?
- Tôi có kiểm tra cấu hình thực tế sau khi Compose render không?
- Tôi có bằng chứng runtime khớp với thiết kế không?
- Tôi có thể giải thích trade-off và những điều cần benchmark tiếp không?

## Kết luận

Bài đánh giá yêu cầu người học đưa ra một thiết kế container có thể giải thích và kiểm chứng từ image đến runtime. Image cần đúng runtime, platform và có digest truy vết; network cần giới hạn đường truy cập và không công bố database; volume phải giữ dữ liệu qua vòng đời container, có ownership và backup rõ ràng; CPU, memory và PID limits phải dựa trên ngân sách host cùng phép đo thực tế. Một thiết kế tốt không chỉ khởi chạy thành công mà còn có thể được kiểm tra, cập nhật, phục hồi và mở rộng mà không làm mất dữ liệu hoặc cấp quyền vượt nhu cầu.
