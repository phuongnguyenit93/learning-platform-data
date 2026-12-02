# Cấp configs hoặc secrets và nhận diện giới hạn của Compose cục bộ

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, bài học này hướng dẫn khai báo `configs` và `secrets`, cấp chúng cho đúng service và đọc dữ liệu từ file được mount trong container. Bài học cũng phân biệt Compose chạy cục bộ trên một Docker Engine với cơ chế phân phối config/secret của Docker Swarm hoặc một nền tảng điều phối.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quản lý cấu hình và thông tin nhạy cảm là một phần của vận hành container: dữ liệu cần được cấp đúng nơi, theo quyền tối thiểu và theo giới hạn bảo mật thực tế của nền tảng.

## 1. Phân biệt configuration và secret

Ứng dụng thường cần dữ liệu cấu hình khi chạy. Có thể chia thành hai nhóm:

- **Config** là dữ liệu cấu hình không được xem là bí mật, ví dụ file cấu hình ứng dụng, danh sách feature flag, cấu hình reverse proxy hoặc certificate công khai.
- **Secret** là dữ liệu có thể cấp quyền truy cập hoặc làm lộ thông tin nhạy cảm, ví dụ password database, API token, private key, signing key hoặc credential của dịch vụ bên ngoài.

Phân loại theo tác động nếu dữ liệu bị lộ, không chỉ dựa vào tên file. Một file YAML có thể chứa secret nếu trong đó có password; một certificate public thường không phải secret, nhưng private key đi kèm là secret.

Compose cung cấp hai khối top-level `configs` và `secrets`. Service phải khai báo rõ tài nguyên nào được cấp cho mình. Dữ liệu sau đó được cung cấp cho container dưới dạng file, giúp ứng dụng đọc cấu hình hoặc secret từ một đường dẫn xác định.

| Tiêu chí | `configs` | `secrets` |
|---|---|---|
| Mục đích | Cấp dữ liệu cấu hình không bí mật | Cấp dữ liệu nhạy cảm |
| Ví dụ | `application.yml`, cấu hình Nginx | Database password, API token, private key |
| Cách ứng dụng nhận | File được mount vào container | File được mount vào container |
| Quyền truy cập | Chỉ cấp cho service cần cấu hình | Chỉ cấp cho service cần secret; kiểm soát chặt hơn |
| Yêu cầu bảo vệ | Tính toàn vẹn, phiên bản và quyền đọc | Bảo mật nguồn, phân phối, quyền truy cập, rotation và audit |

Không dùng `configs` để né quy trình quản lý secret. Nếu file có dữ liệu xác thực hoặc khóa riêng, hãy xem toàn bộ file là secret.

## 2. Cấu trúc khai báo configs và secrets

Hai khối được khai báo ở cấp cao nhất của Compose file, cùng cấp với `services`, `networks` và `volumes`.

Ví dụ cấu trúc tối giản:

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - app-config
    secrets:
      - db-password

configs:
  app-config:
    file: ./config/application.yml

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Có ba bước chính:

1. Khai báo nguồn dữ liệu ở top-level `configs` hoặc `secrets`.
2. Cấp tên tài nguyên cho service trong phần cấu hình của service đó.
3. Cấu hình ứng dụng đọc file tại đường dẫn mount bên trong container.

Tên `app-config` và `db-password` là tên logic trong Compose model. Chúng không nhất thiết trùng với tên file nguồn. Nếu không chỉ định `target`, tên tài nguyên thường được dùng làm tên file đích dưới thư mục mount mặc định.

## 3. Cấp config cho service

### 3.1. Config từ file trên host

Ví dụ file cấu hình `./config/application.yml`:

```yaml
server:
  port: 8080

logging:
  level:
    root: INFO
```

Khai báo và cấp config:

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - source: app-config
        target: /etc/orders/application.yml
        mode: 0444

configs:
  app-config:
    file: ./config/application.yml
```

Compose lấy nội dung từ file nguồn và cung cấp cho service `api` tại `/etc/orders/application.yml`. Thuộc tính `target` xác định đường dẫn file trong container. `mode` mô tả quyền đọc dự kiến theo Compose Specification; khả năng áp dụng chính xác các thuộc tính ownership/mode còn phụ thuộc nguồn config và implementation.

### 3.2. Cấp cùng một config cho nhiều service

Một config không nhạy cảm có thể được cấp cho nhiều service:

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - source: shared-ca-bundle
        target: /etc/ssl/certs/company-ca.pem

  worker:
    image: example/orders-worker:1.0
    configs:
      - source: shared-ca-bundle
        target: /etc/ssl/certs/company-ca.pem

configs:
  shared-ca-bundle:
    file: ./config/company-ca.pem
```

Service chỉ nhận config khi được liệt kê trong phần `configs` của nó. Điều này giúp tránh đưa mọi file cấu hình vào mọi container.

### 3.3. Dùng long syntax

Long syntax cho phép chỉ định rõ `source`, `target`, `uid`, `gid` và `mode`:

```yaml
services:
  api:
    configs:
      - source: app-config
        target: /etc/orders/application.yml
        uid: "10001"
        gid: "10001"
        mode: 0440
```

Các thuộc tính này hữu ích khi nền tảng hỗ trợ quản lý ownership và permission của file config. Với file-backed config trong Compose cục bộ, implementation có thể dùng bind mount trực tiếp; khi đó `uid`, `gid` hoặc `mode` có thể không được áp dụng như mong đợi. Cần kiểm tra quyền của file nguồn trên host và xác minh hành vi của phiên bản Compose đang chạy.

## 4. Cấp secret cho service

### 4.1. Secret từ file trên host

Giả sử ứng dụng cần password database. Tạo file `./secrets/db-password.txt` chứa password được cấp từ secret manager hoặc quy trình bảo mật của nhóm. Không ghi giá trị thật vào Compose file hoặc tài liệu hướng dẫn.

Khai báo secret:

```yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - source: db-password
        target: db-password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db-password

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Compose cấp secret `db-password` cho service `api` dưới dạng file. Với secret không chỉ định `target`, đường dẫn mặc định thường là `/run/secrets/<secret_name>`. Ứng dụng cần hỗ trợ đọc password từ file được chỉ định bởi `DB_PASSWORD_FILE` hoặc cần một lớp cấu hình chuyển file content vào thư viện kết nối.

Ví dụ trên chỉ truyền đường dẫn file qua environment; giá trị password không được đặt trực tiếp trong environment variable.

### 4.2. Cấp secret cho đúng service

Nếu chỉ database cần password khởi tạo, chỉ cấp secret cho service database. Nếu API cũng cần xác thực với database bằng cùng credential, cấp cho API theo nhu cầu thực tế:

```yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - db-password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db-password

  db:
    image: postgres:16
    secrets:
      - db-password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db-password

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Image PostgreSQL chính thức hỗ trợ biến `POSTGRES_PASSWORD_FILE` trong các phiên bản phù hợp. Ứng dụng API cũng phải được lập trình để đọc file. Docker không tự động biến secret file thành biến `DB_PASSWORD`.

### 4.3. Đặt target và permission

Có thể đổi đường dẫn secret trong container:

```yaml
services:
  api:
    secrets:
      - source: signing-key
        target: /run/credentials/signing-key.pem
        uid: "10001"
        gid: "10001"
        mode: 0400

secrets:
  signing-key:
    file: ./secrets/signing-key.pem
```

Trong Compose Specification, `target` xác định file đích; `uid`, `gid` và `mode` mô tả quyền mong muốn. Tuy nhiên, khi Compose cục bộ triển khai file-backed secret bằng bind mount, các thuộc tính này có thể không được áp dụng vì bind mount giữ ownership và permission từ file host. Không giả định `mode: 0400` luôn có hiệu lực; cần kiểm tra thực tế trong container và bảo vệ file nguồn trên host.

## 5. Ứng dụng đọc config và secret từ file

Ứng dụng cần được cấu hình để đọc đúng đường dẫn mount. Một số image chính thức hỗ trợ biến dạng `_FILE`, nhưng đây là quy ước của từng image chứ không phải hành vi tự động của Docker.

Ví dụ ứng dụng Java có thể nhận đường dẫn:

```yaml
services:
  api:
    image: example/orders-api:1.0
    secrets:
      - db-password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db-password
```

Trong Java, có thể đọc nội dung file:

```java
import java.nio.file.Files;
import java.nio.file.Path;

String passwordFile = System.getenv("DB_PASSWORD_FILE");
String dbPassword = Files.readString(Path.of(passwordFile)).strip();
```

Trong ứng dụng thực tế, cần xử lý trường hợp biến đường dẫn chưa được đặt, file không tồn tại, quyền đọc bị từ chối hoặc file rỗng. Không ghi nội dung secret ra log khi xử lý lỗi.

Với Spring Boot, có thể map đường dẫn secret vào một property rồi đọc nội dung file trong component cấu hình, hoặc dùng cơ chế hỗ trợ config tree của phiên bản Spring Boot phù hợp. Cần phân biệt property chứa đường dẫn file với property chứa giá trị bí mật.

## 6. Giới hạn bảo mật của Compose cục bộ

Đây là điểm trọng tâm của bài học. Cú pháp `secrets` trong Compose file không tự động có nghĩa secret đã được lưu trữ và phân phối an toàn như Docker Swarm secrets.

Khi chạy `docker compose up` cục bộ trên một Docker Engine, file-backed configs và secrets thường được cung cấp cho container bằng cơ chế mount từ file nguồn trên host. Docker Compose không tạo một secret control plane có mã hóa và phân phối cluster-wide giống Swarm. File nguồn vẫn tồn tại trên host và được bảo vệ bởi quyền truy cập filesystem, ACL, quyền người dùng và chính sách backup của host.

Các giới hạn cần nhận diện:

- Secret file nguồn không tự động được mã hóa chỉ vì được khai báo trong khối `secrets`.
- Người hoặc tiến trình có quyền đọc file nguồn trên host vẫn có thể đọc secret.
- Docker daemon và người có quyền quản trị host có thể kiểm soát container và mount.
- Với file-backed source, `uid`, `gid` và `mode` có thể không được Compose cục bộ áp dụng như thuộc tính secret object thực sự.
- Compose cục bộ không cung cấp mô hình phân phối secret qua nhiều node, task authorization và encrypted Raft store như Swarm.
- Thay nội dung file nguồn không bảo đảm ứng dụng đang chạy tự nhận secret mới; thường cần recreate container hoặc cơ chế reload do ứng dụng hỗ trợ.
- Backup, snapshot, đồng bộ file và log của pipeline có thể vô tình sao chép hoặc làm lộ secret.

Vì vậy, Compose secrets trong môi trường local giúp chuẩn hóa cách khai báo và mount secret vào container, nhưng không thay thế secret manager hoặc cơ chế quản lý bí mật của nền tảng production.

## 7. So sánh Compose cục bộ với Docker Swarm

Docker Swarm có mô hình quản lý service trên cluster. Secret và config được tạo thành đối tượng của Swarm, manager phân phối chúng đến task được cấp quyền và quản lý vòng đời theo service.

| Khía cạnh | Docker Compose cục bộ | Docker Swarm services |
|---|---|---|
| Phạm vi | Một Docker Engine/host được điều khiển bởi Compose | Cluster gồm manager và worker nodes |
| File-backed secret | Thường mount file nguồn từ host vào container | Secret object được tạo và phân phối bởi Swarm |
| Bảo vệ khi lưu trữ | Phụ thuộc filesystem, ACL và bảo vệ host | Secret được mã hóa trong Raft log của Swarm và khi truyền giữa các node theo cơ chế Swarm |
| Phạm vi cấp quyền | Service trong Compose project được khai báo mount | Chỉ service/task được cấp secret mới nhận secret |
| Mount trong Linux task | Thường là file mount dựa trên host source | Secret được mount trong filesystem tạm trong memory của task container |
| Quản lý nhiều node | Không cung cấp scheduler/secret distribution cluster-wide | Swarm quản lý placement và phân phối secret đến node chạy task được cấp quyền |
| Cập nhật secret | Cập nhật file nguồn và triển khai/reload container theo quy trình | Secret object không sửa nội dung tại chỗ; tạo secret mới và cập nhật service |

Swarm secrets không phải giải pháp duy nhất cho production. Kubernetes Secrets kết hợp RBAC, encryption at rest và external secret provider; các nền tảng cloud có secret manager riêng. Cần chọn cơ chế theo nền tảng thực tế và cấu hình bảo vệ tương ứng.

## 8. Ví dụ Swarm secret và config

Trong Swarm, secret và config được tạo bằng các lệnh quản trị cluster. Ví dụ tạo secret từ file:

```bash
docker secret create db_password ./secrets/db-password.txt
```

Tạo config không nhạy cảm:

```bash
docker config create orders_config ./config/application.yml
```

Sau đó cấp chúng cho Swarm service:

```bash
docker service create \
  --name orders-api \
  --secret db_password \
  --config source=orders_config,target=/etc/orders/application.yml \
  --env DB_PASSWORD_FILE=/run/secrets/db_password \
  registry.example.com/platform/orders-api:1.0
```

Service chỉ nhận secret/config được chỉ định. Secret được mount dưới `/run/secrets/` theo tên mặc định; config được mount tại target đã khai báo. Khi cập nhật secret, tạo object mới với tên/version mới rồi cập nhật service để chuyển sang secret mới. Sau khi xác nhận không còn task dùng secret cũ, có thể thu hồi object cũ theo quy trình.

Các lệnh `docker secret` và `docker config` quản lý object Swarm; chúng yêu cầu Docker Engine đang ở chế độ Swarm và quyền phù hợp trên manager. Chúng không phải lệnh để tạo secret object cho một Compose project cục bộ thông thường.

## 9. Compose file mẫu dùng configs và secrets

Ví dụ sau mô tả một API và database. File config chứa cài đặt không bí mật; file secret chứa password. Chỉ các service cần dữ liệu mới được cấp mount.

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.0
    configs:
      - source: orders-app-config
        target: /etc/orders/application.yml
    secrets:
      - source: db-password
        target: db-password
    environment:
      APP_CONFIG_FILE: /etc/orders/application.yml
      DB_PASSWORD_FILE: /run/secrets/db-password
    networks:
      - backend

  db:
    image: postgres:16
    secrets:
      - db-password
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders
      POSTGRES_PASSWORD_FILE: /run/secrets/db-password
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

configs:
  orders-app-config:
    file: ./config/application.yml

secrets:
  db-password:
    file: ./secrets/db-password.txt

networks:
  backend:
    driver: bridge

volumes:
  db-data:
```

Trong ví dụ:

- `orders-app-config` là config không bí mật được mount cho API tại `/etc/orders/application.yml`.
- `db-password` là secret file được cấp cho API và database.
- API nhận đường dẫn secret qua `DB_PASSWORD_FILE`; ứng dụng phải đọc file đó.
- Image PostgreSQL sử dụng `POSTGRES_PASSWORD_FILE` theo cơ chế hỗ trợ của image.
- `db-data` lưu dữ liệu database độc lập với container.
- `backend` cung cấp mạng nội bộ cho hai service.

Đây là ví dụ về cách Compose local biểu diễn và mount file-backed configs/secrets. Nó không có nghĩa file nguồn được mã hóa trong một secret store của Compose. Trong production, thay nguồn file local bằng secret manager hoặc nền tảng điều phối có kiểm soát phân phối phù hợp.

## 10. Bảo vệ file nguồn và repository

Khi dùng Compose cục bộ, bảo vệ file nguồn là trách nhiệm quan trọng vì file vẫn nằm trên host.

### 10.1. Không commit secret

Thêm thư mục chứa secret local vào `.gitignore`:

```gitignore
secrets/
*.secret
.env
.env.*
```

Không đưa secret vào build context nếu Dockerfile không cần. Có thể thêm đường dẫn tương ứng vào `.dockerignore` để tránh vô tình gửi secret cho builder.

`.gitignore` chỉ ngăn Git theo dõi file chưa được track; nó không xóa secret đã commit trước đó khỏi lịch sử repository. Nếu secret đã bị commit hoặc chia sẻ, cần rotate/revoke credential và xử lý lịch sử theo quy trình bảo mật.

### 10.2. Giới hạn quyền file trên Linux

Ví dụ tạo file secret với quyền chỉ chủ sở hữu đọc:

```bash
install -d -m 0700 ./secrets
install -m 0600 /secure/source/db-password.txt ./secrets/db-password.txt
```

Lệnh trên minh họa tạo thư mục và file với permission hạn chế. Owner cần là tài khoản chạy Docker Compose hoặc tài khoản được phép cung cấp file. Không cấp quyền đọc cho mọi user nếu không cần.

Trên Windows và Docker Desktop, dùng ACL của NTFS để giới hạn người dùng được đọc file nguồn. Quyền trong Linux container và quyền truy cập file host có thể được ánh xạ qua lớp chia sẻ filesystem; hãy xác minh trên nền tảng đang chạy.

### 10.3. Bảo vệ backup và log

File secret có thể xuất hiện trong backup thư mục dự án, snapshot ổ đĩa, đồng bộ cloud hoặc artifact CI. Cần xác định rõ những vị trí này có được mã hóa và giới hạn quyền hay không. Không in nội dung secret, không bật shell tracing với lệnh có chứa giá trị nhạy cảm và không chia sẻ output `docker compose config` nếu output đã nội suy secret.

## 11. Giới hạn của Compose cục bộ và lựa chọn nền tảng

Compose cục bộ rất hữu ích cho phát triển, kiểm thử tích hợp và chạy một ứng dụng nhiều container trên một Docker Engine. Tuy nhiên, không nên xem nó là một cluster orchestrator hoàn chỉnh.

| Nhu cầu | Compose cục bộ | Khi cần nền tảng khác |
|---|---|---|
| Chạy nhiều service trên một host | Phù hợp | Không nhất thiết cần nền tảng khác |
| Mount file config/secret vào container | Có thể dùng file-backed configs/secrets | Cần secret manager khi yêu cầu quản lý tập trung hoặc audit |
| Mã hóa secret trong control plane và phân phối qua nhiều node | Không cung cấp mô hình Swarm secret store | Dùng Swarm, Kubernetes hoặc nền tảng điều phối/secret manager phù hợp |
| Tự động scheduling và rescheduling trên cluster | Không có scheduler cluster | Dùng orchestrator |
| Rolling update và quản lý replica trên nhiều node | Không phải chức năng orchestration cluster của Compose local | Dùng Swarm/Kubernetes hoặc nền tảng tương đương |
| Service discovery trong project local | Có DNS giữa service cùng network | Với cluster, dùng service discovery của orchestrator |
| Quản lý secret rotation tập trung | Cần tự phối hợp file, triển khai và ứng dụng | Dùng secret manager/provider tích hợp với nền tảng |

Compose có thể là công cụ phát triển tốt ngay cả khi production dùng Kubernetes hoặc Swarm. Điều quan trọng là hiểu phần nào là Compose model và phần nào phụ thuộc vào tính năng của Docker Engine hoặc orchestrator đích.

## 12. Cập nhật config và secret

Với file-backed config/secret trong Compose local, thay đổi file trên host không bảo đảm ứng dụng đang chạy tự tải lại nội dung. Cách mount, cache file và khả năng reload phụ thuộc implementation cùng ứng dụng.

Quy trình an toàn thường gồm:

1. Tạo phiên bản config hoặc secret mới trong nguồn quản lý.
2. Kiểm tra nội dung, định dạng, owner và permission.
3. Triển khai lại hoặc recreate service để mount phiên bản mới nếu cần.
4. Xác nhận ứng dụng đọc được file và hoạt động bình thường.
5. Thu hồi hoặc xóa phiên bản cũ sau khi chắc chắn không còn consumer sử dụng.

Với Swarm, secret object hiện có là bất biến; tạo secret mới với tên/version mới rồi cập nhật service để dùng secret mới. Với secret manager, dùng cơ chế versioning và rotation mà nhà cung cấp hỗ trợ.

Không ghi đè password database mà chưa phối hợp cập nhật database và tất cả ứng dụng consumer. Một quy trình rotation cần có giai đoạn chuyển tiếp để tránh ứng dụng cũ và mới sử dụng credential không đồng bộ.

## 13. Kiểm tra cấu hình và chẩn đoán

Kiểm tra Compose model trước khi triển khai:

```bash
docker compose config
docker compose config --services
```

Output của `docker compose config` có thể chứa giá trị sau nội suy, gồm cả dữ liệu nhạy cảm nếu cấu hình sai cách. Chỉ xem trong môi trường phù hợp và không lưu output vào log công khai.

Sau khi chạy:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
```

Kiểm tra mount trong container:

```bash
docker compose exec api ls -l /run/secrets
docker compose exec api ls -l /etc/orders
```

Không dùng `cat` để in secret ra terminal hoặc log khi không cần. Có thể kiểm tra file tồn tại, owner, mode và kích thước mà không tiết lộ nội dung.

Một số lỗi thường gặp:

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Service không tìm thấy secret | Chưa khai báo secret top-level hoặc chưa cấp cho service | Kiểm tra `secrets` ở cả hai cấp và tên `source` |
| File secret không tồn tại | Sai đường dẫn `file` hoặc file nguồn không có trên host | Kiểm tra đường dẫn tương đối theo Compose project và quyền đọc |
| Ứng dụng báo password rỗng | Ứng dụng đọc sai path hoặc không hỗ trợ biến `_FILE` | Kiểm tra target mount và logic đọc file của ứng dụng |
| File secret có quyền rộng hơn dự kiến | Local Compose dùng bind mount và không áp dụng `mode` như secret object Swarm | Bảo vệ file nguồn bằng permission/ACL host và kiểm tra trong container |
| Config không cập nhật sau khi sửa file | Ứng dụng cache nội dung hoặc container chưa được recreate | Dùng cơ chế reload được hỗ trợ hoặc triển khai lại service |
| Secret xuất hiện trong Git | File đã bị track hoặc commit trước khi thêm `.gitignore` | Rotate secret, loại bỏ khỏi quy trình và xử lý lịch sử repository |
| `docker secret create` báo lỗi | Docker Engine chưa ở Swarm mode hoặc lệnh chạy không trên manager | Kiểm tra Swarm state và quyền manager; phân biệt với Compose local |
| `docker compose config` in ra secret | Giá trị nhạy cảm được nội suy trực tiếp vào model | Không chia sẻ output; chuyển secret sang file/provider và kiểm soát quyền |

## 14. Thực hành: cấp config và secret cho API

### 14.1. Chuẩn bị file cấu hình

Tạo `config/application.yml` với các giá trị không nhạy cảm:

```yaml
server:
  port: 8080

logging:
  level:
    root: INFO
```

Tạo `secrets/db-password.txt` bằng một quy trình bảo mật trên máy lab. Không đưa password thật vào source control.

### 14.2. Khai báo Compose file

```yaml
services:
  api:
    image: example/orders-api:1.0
    configs:
      - source: app-config
        target: /etc/orders/application.yml
    secrets:
      - db-password
    environment:
      APP_CONFIG_FILE: /etc/orders/application.yml
      DB_PASSWORD_FILE: /run/secrets/db-password

configs:
  app-config:
    file: ./config/application.yml

secrets:
  db-password:
    file: ./secrets/db-password.txt
```

Ứng dụng cần hỗ trợ đọc cấu hình tại `APP_CONFIG_FILE` và secret tại `DB_PASSWORD_FILE`. Compose chỉ mount file; nó không tự thay đổi code để đọc file.

### 14.3. Kiểm tra và chạy

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=100 api
```

Kiểm tra file tồn tại mà không in nội dung secret:

```bash
docker compose exec api test -r /run/secrets/db-password
docker compose exec api test -r /etc/orders/application.yml
```

Nếu lệnh `test` trả exit code 0, file tồn tại và process gọi lệnh có quyền đọc. Điều đó chưa chứng minh ứng dụng đã dùng đúng giá trị; cần kiểm tra log ứng dụng đã được lọc và kết quả kết nối thực tế.

### 14.4. Dọn dẹp

```bash
docker compose down
```

Lệnh này dừng và xóa container/network do project tạo nhưng không mặc định xóa file nguồn config/secret trên host. Xóa file lab theo chính sách bảo mật sau khi chắc chắn không còn cần dùng. Nếu file từng chứa credential đã dùng, xóa file không thay thế việc rotate/revoke credential.

## 15. Nguyên tắc vận hành an toàn

- Dùng `configs` cho dữ liệu không bí mật và `secrets` cho dữ liệu nhạy cảm.
- Chỉ cấp config/secret cho service thực sự cần chúng.
- Ưu tiên mount secret thành file và để ứng dụng đọc từ file path.
- Không ghi secret vào Dockerfile `ENV`, `ARG`, Compose YAML được commit hoặc image layer.
- Với Compose local, bảo vệ file nguồn bằng ACL/permission host; không giả định secret được mã hóa tự động.
- Hiểu giới hạn của `uid`, `gid`, `mode` khi file-backed source được triển khai bằng bind mount.
- Không chia sẻ output đã nội suy từ `docker compose config` nếu có secret.
- Dùng secret manager hoặc secret distribution của orchestrator khi cần kiểm soát tập trung, audit, rotation và multi-node.
- Version hóa config/secret và phối hợp cập nhật consumer khi rotate.
- Xác minh ứng dụng thực sự đọc file và không ghi nội dung secret ra log.

## 16. Kết luận

Compose `configs` và `secrets` cung cấp cách khai báo dữ liệu ở cấp project rồi cấp file cho từng service. Config phù hợp với dữ liệu cấu hình không bí mật; secret dành cho password, token và khóa riêng. Ứng dụng phải đọc file tại target đã khai báo, còn Compose chịu trách nhiệm tạo mount theo implementation của nền tảng.

Với Compose cục bộ, file-backed config/secret thường dựa trên file và bind mount của host. Cú pháp `secrets` giúp chuẩn hóa cấu hình service nhưng không tạo secret store mã hóa và phân phối qua cluster như Docker Swarm. Hãy bảo vệ file nguồn, giới hạn quyền truy cập, kiểm tra hành vi mount và dùng secret manager hoặc orchestrator phù hợp khi yêu cầu production cần phân phối, audit, rotation và bảo vệ tập trung.
