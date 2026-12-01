# Phân biệt secrets của Compose với cơ chế quản lý bí mật có mã hóa

## Mục tiêu và bối cảnh

Trong chương **Cấu hình Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, các ứng dụng Docker không chỉ nhận cấu hình thông thường như tên service, port hay log level. Chúng còn cần dữ liệu nhạy cảm: mật khẩu database, API token, private key, khóa ký, thông tin xác thực để tải dữ liệu hoặc gọi hệ thống bên ngoài. Việc quản lý những giá trị này liên quan tới **Docker Engine, image, container, filesystem, BuildKit, Docker Compose** và trực tiếp ảnh hưởng đến bảo mật chuỗi cung ứng cũng như vận hành.

Docker Compose hỗ trợ phần `secrets:` để **khai báo nguồn bí mật và cấp quyền truy cập cho từng service**. Đây là tính năng quan trọng, nhưng cần tránh một ngộ nhận phổ biến: **gọi dữ liệu là `secret` trong Compose không có nghĩa Compose đã tự mã hóa file bí mật trên đĩa, tạo kho bí mật tập trung hoặc tự động xoay vòng credential**.

Bài học làm rõ ranh giới giữa **đưa bí mật vào container** (*secret delivery*) và **quản lý vòng đời bí mật có mã hóa** (*encrypted secret management*). Các ví dụ đầu tiên dùng Docker Compose V2 trên Docker Engine chạy **Linux containers**. Khi nhắc đến Docker Swarm, BuildKit hay nền tảng cloud, bài sẽ tách các cơ chế ra thay vì gộp chúng thành một tính năng duy nhất.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **secret**, cấu hình không nhạy cảm, environment variable, Compose `secrets`, Docker Swarm secrets, BuildKit build secrets và secret manager bên ngoài.
2. Giải thích được vì sao `services.<service>.secrets` phải cấp quyền **tường minh** dù top-level `secrets` đã khai báo nguồn.
3. Viết đúng Compose file dùng `file:` và `environment:` làm nguồn secret, truy cập nội dung qua `/run/secrets/<name>` trong Linux container.
4. Mô tả cơ chế **file bind mount** của Compose standalone/local và những giới hạn về mã hóa at-rest, quyền file, UID/GID, rotation và backup.
5. So sánh với **Docker Swarm secrets**: truyền qua mTLS, lưu trong Raft log được mã hóa, cung cấp cho task qua filesystem bộ nhớ trên Linux.
6. Đánh giá **secret manager/KMS/Vault/encrypted Git secrets** theo tính năng mã hóa, ACL/IAM, audit, versioning, rotation, recovery và phương thức cấp phát cho workload.
7. Phân biệt secret dùng **khi build image** (`RUN --mount=type=secret`) với secret dùng **khi chạy container** (`services.*.secrets`).
8. Thực hành cấp một secret **giả, không có giá trị thật** cho một service Compose và xác minh service khác không được cấp mount đó.
9. Thiết kế chu trình **provision → deploy → read → rotate → revoke → audit** mà không đưa secret vào image layers, Git, Dockerfile hoặc logs.
10. Điều tra lỗi secret không tồn tại, sai path, permission, sai image, stale mount và nhầm giữa `docker compose` với `docker stack deploy`.

> **Thông điệp quan trọng nhất:** Compose secrets giải quyết chủ yếu **cách ứng dụng nhận bí mật và service nào được cấp file bí mật**. Mã hóa dữ liệu lưu trữ, quản lý khóa mã hóa, kiểm soát truy cập tập trung và xoay vòng không tự xuất hiện chỉ nhờ viết `secrets:` trong `compose.yaml`.

## 1. Trước hết, bí mật cần được bảo vệ khỏi điều gì?

**Secret** là thông tin mà kẻ không có quyền sử dụng có thể gây thiệt hại nếu biết được. Ví dụ: password kết nối database, OAuth client secret, token repository/registry, private key TLS, API key trả phí hoặc khóa mã hóa ứng dụng. Ngược lại, port `8080`, hostname public hoặc log level `info` thường là **configuration**, không nhất thiết phải được xử lý như secret.

### 1.1. Bốn trạng thái cần bảo vệ

| Giai đoạn | Ví dụ bí mật xuất hiện ở đâu? | Nguy cơ | Biện pháp phù hợp |
| --- | --- | --- | --- |
| **At rest** | File trên host, backup, ổ đĩa CI runner, kho lưu trữ secrets | Đọc trộm file, mất đĩa, backup bị lộ | Mã hóa lưu trữ, phân quyền hệ thống file, KMS, backup mã hóa |
| **In transit** | Từ secret store đến workload/daemon, qua API hay mạng | Nghe lén, giả mạo endpoint | TLS/mTLS, IAM/workload identity, chứng thực peer |
| **In use** | File mount, bộ nhớ process, command line, environment | Process/host bị chiếm quyền, debug dump | Least privilege, isolation, giới hạn quyền, redaction |
| **Lifecycle** | Tạo, cập nhật, rotate, revoke, xóa, lưu audit | Secret hết hạn/lộ nhưng vẫn dùng được, không truy được trách nhiệm | Versioning, TTL, rotation, revocation, access logs |

Một giải pháp có **encryption at rest** không đồng nghĩa an toàn tuyệt đối: khi ứng dụng thật sự dùng secret, nó vẫn cần bản **giải mã** trong bộ nhớ hoặc file được cấp quyền để truy cập. Nếu host administrator, Docker daemon hoặc process có quyền đọc file đó bị chiếm quyền, mã hóa ổ đĩa không tự ngăn việc truy cập khi hệ thống đã mở khóa.

### 1.2. Phân biệt các lớp bảo vệ

- **Đóng gói thành file:** đưa secret vào path thay vì truyền trực tiếp trong environment/command line.
- **Phân quyền theo service:** chỉ service được khai báo mới thấy file secret do Compose cấp.
- **File permissions/ownership:** kernel quyết định process nào bên trong container hoặc trên host có thể đọc nguồn dữ liệu.
- **Encryption at rest:** giá trị lưu trên đĩa/backup được bảo vệ bằng cơ chế mã hóa và khóa riêng.
- **Encryption in transit:** dữ liệu được bảo vệ khi chuyển qua mạng.
- **Secret manager:** có thể thêm identity, policy, versioning, audit, rotation, dynamic credentials, revoke.

**Không thể suy ra lớp bảo vệ sau từ lớp trước.** Ví dụ mount `/run/secrets/db_password` chỉ đọc là một biện pháp giới hạn truy cập qua mount, không phải bằng chứng rằng `./secrets/db_password.txt` trên host đã được mã hóa.

### 1.3. Sơ đồ vòng đời bí mật

```mermaid
flowchart LR
    A["Nguồn tạo/Secret manager"] --> B["Kiểm soát danh tính<br/>và quyền đọc"]
    B --> C["Cấp bản plaintext<br/>cho workload cần dùng"]
    C --> D["Container process<br/>đọc secret"]
    A --> E["Rotation / version"]
    E --> C
    B --> F["Audit / revoke"]
    C -. "Tránh lưu vào<br/>image/logs/Git" .-> G["Build & runtime artifacts"]
```

Khi chọn công nghệ cần xác định **tài sản cần bảo vệ, người vận hành đáng tin, thời điểm giải mã và đối tượng có thể quan sát plaintext**. Không có cơ chế nào khiến một process vẫn dùng được secret mà hoàn toàn không có quyền truy cập bản rõ ở thời điểm sử dụng.

## 2. Bốn cơ chế thường bị gọi chung là “Docker secrets”

| Cơ chế | Vai trò chính | Nguồn dữ liệu và cách dùng | Có mã hóa at-rest tự động? |
| --- | --- | --- | --- |
| `environment:` / `env_file:` trong Compose | Đưa cấu hình vào process/container | Environment variables | **Không**; không phải secret store |
| `secrets:` của **Docker Compose standalone/local** | Cấp file bí mật theo từng service | Thường từ file host hoặc environment variable; mount file `/run/secrets/...` | **Không được Compose bảo đảm** chỉ vì khai báo `secrets:` |
| **Docker Swarm secrets** | Quản lý secrets cho Swarm services | Docker secret object, quyền service/task, lưu trong encrypted Raft log, cấp qua in-memory FS trên Linux | **Có**, với cơ chế mã hóa và giới hạn cụ thể của Swarm |
| **External encrypted secret manager** | Quản trị bí mật tập trung | Vault/cloud secrets/KMS hoặc Git-encrypted secrets cùng quy trình giải mã/cấp phát | **Phụ thuộc sản phẩm và cấu hình**, không phải chức năng tự có của Compose |
| **BuildKit secret mount** | Cấp bí mật tạm **trong quá trình build** | `RUN --mount=type=secret`, Compose `build.secrets` | Không tự trở thành runtime secret; được thiết kế để tránh ghi secret vào image khi sử dụng đúng |

Chú ý từ **“Docker secrets”** có thể ám chỉ cơ chế **Swarm** của Docker Engine hoặc cú pháp **`secrets` trong Compose Specification**. Hai công cụ có điểm giao nhau về cách ứng dụng đọc file, nhưng **khác nơi quản lý, cách lưu trữ và cơ chế bảo mật**.

### 2.1. `environment`/`env_file` không phải kho bí mật

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD: "demo-only"
```

`demo-only` chỉ là giá trị minh họa, image `example/api:1.0` là placeholder. Khi dùng giá trị thật trong `environment`, thông tin có thể xuất hiện ở **container configuration, inspection, debug output, process environment** hoặc logs nếu ứng dụng/CI in ra. `.env` hay `env_file` không mã hóa giá trị; chúng chỉ cung cấp nguồn biến cho Compose hoặc process.

Sự khác biệt không có nghĩa file secret hoàn toàn miễn nhiễm lộ lọt. Nó làm **giảm một số đường lộ qua environment/config metadata** và giúp xác định file mount ở service nào, trong khi plaintext vẫn phải được bảo vệ tại nguồn và runtime.

### 2.2. Compose secrets chủ yếu là mô hình phân phối

Với Docker Compose local Linux containers, tài liệu Docker mô tả việc cung cấp mỗi secret bằng **read-only single-file bind mount** vào container được cấp quyền. File ở `/run/secrets/...` có thể truy cập qua quyền filesystem. Nguồn file trên host vẫn phải được bảo vệ như dữ liệu nhạy cảm.

Việc Docker Compose chỉ gắn mount vào service được cấp **không đồng nghĩa** đã tạo mã hóa dữ liệu trên host, KMS key, cơ chế audit ai đọc file, expiry token hoặc quy trình rotation.

### 2.3. Swarm và external managers có phạm vi khác

Docker Swarm secret objects được quản lý trong swarm và cung cấp cho Swarm services; không nên gọi một file Compose local là “Swarm secret được mã hóa”. External manager có thể là dịch vụ chuyên biệt với IAM/KMS/audit/rotation, nhưng vẫn cần **cơ chế tích hợp** đưa plaintext đến ứng dụng. Compose file tự nó không biến thành client Vault hoặc cloud Secrets Manager.

## 3. Khai báo Compose secrets đúng hai cấp

Một Compose file muốn cấp secret cho service cần **hai bước**:

1. Khai báo nguồn bí mật trong top-level `secrets:`.
2. Cấp quyền cho từng service bằng `services.<service>.secrets:`.

Chỉ khai báo bước 1 **không tự cấp** secret cho mọi service trong project. Các services không được liệt kê phải tiếp tục hoạt động mà không nhận được mount secret đó.

### 3.1. Nguồn `file:` và cú pháp ngắn

Giả sử host có file `./secrets/db_password.txt` được cung cấp qua quy trình an toàn và **không commit lên Git**:

```yaml
services:
  database:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  pgdata: {}
```

Phần này minh họa cách **Docker Official PostgreSQL image** hỗ trợ quy ước `POSTGRES_PASSWORD_FILE`: biến môi trường chỉ chứa **đường dẫn tới file**, không chứa mật khẩu. Trong Linux container `database`, ứng dụng/entrypoint đọc giá trị từ `/run/secrets/db_password`. Không tự giả định mọi image đều hiểu hậu tố `_FILE`: đó là **quy ước được một số image hỗ trợ**, cần xác minh với image đang sử dụng.

Quan sát:

```text
Host (Docker daemon)
./secrets/db_password.txt   -- read-only mount -->   Container database
                                                  /run/secrets/db_password
```

Nếu thư mục chứa Compose file là project directory, đường dẫn tương đối được giải quyết theo quy tắc Compose files/project directory hiện hành. Với `-f` nhiều file và daemon từ xa cần kiểm tra **source path đã được giải quyết thực sự trên host nào**, không giả định đường dẫn trong laptop luôn được gửi tới remote daemon.

Lưu ý production PostgreSQL: việc thay nội dung `POSTGRES_PASSWORD_FILE` **không tự đổi mật khẩu của user đã tồn tại trong database**. Các biến khởi tạo của image thường chủ yếu áp dụng khi database data directory chưa được khởi tạo. Rotation cần **cập nhật credential trong DB và clients** cùng với đổi secret source, không chỉ thay file.

### 3.2. Nguồn `environment:`: tên biến, không phải chuỗi token trong YAML

Docker Compose còn hỗ trợ lấy secret từ **biến môi trường của quá trình chạy Compose**:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - api_token

secrets:
  api_token:
    environment: API_TOKEN
```

Trong cấu hình trên, `API_TOKEN` là **tên biến môi trường**, không phải giá trị bí mật. Docker Compose lấy giá trị nguồn từ biến được cấp ở phía client phù hợp; ứng dụng trong container đọc file `/run/secrets/api_token` nếu đã được cấp. `example/api:1.0` là image minh họa; nó **phải được lập trình để đọc file** hoặc có entrypoint phù hợp.

Ví dụ shell Bash dành cho **giá trị giả**:

```bash
# Demo only: giá trị này không phải credential dùng thật.
export API_TOKEN='demo-token-not-sensitive'
docker compose -f compose.yaml config
```

Không lưu API token thật ngay trong Compose file, trong script commit lên repository hoặc truyền qua command arguments dễ lưu shell history. Một CI secret store có thể cung cấp environment tạm cho job, nhưng việc đó **chỉ chuyển nơi lấy secret**, không chứng minh toàn bộ CI runner, shell, logs và storage đã an toàn.

**Tính tương thích:** `secrets.<name>.environment` được Docker Compose hỗ trợ, nhưng không được hỗ trợ theo cùng cách khi triển khai bằng `docker stack deploy`; xem phần phân biệt Swarm ở mục 6. Luôn xác minh version/CLI thực tế.

### 3.3. Cú pháp dài: đổi tên secret file bên trong container

Khi cần một file path xác định cho ứng dụng:

```yaml
services:
  worker:
    image: example/worker:1.0
    secrets:
      - source: service_api_token
        target: worker_token

secrets:
  service_api_token:
    file: ./secrets/worker_token.txt
```

`target: worker_token` làm file được đặt tại `/run/secrets/worker_token` đối với Linux container theo Compose semantics. `source` là tên secret key trong Compose model; `target` là tên file mà service nhìn thấy. Chỉ khai báo `secrets: [service_api_token]` sẽ dùng tên mặc định `/run/secrets/service_api_token`.

Đừng nhầm **target trong container** với đường dẫn source host. Thay `target` không tạo/mã hóa một bản bí mật mới và không tự động thay đổi quyền đọc của file source.

### 3.4. Có thể chọn đường dẫn tuyệt đối khác

Compose Specification cũng cho phép đặt một **target path** cụ thể khi được nền tảng hỗ trợ:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: /etc/myapp/secrets/api-token

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

Trước khi dùng path tùy chỉnh, đảm bảo parent directory/path tương thích trong image, user runtime có quyền và không che file quan trọng. Đường dẫn `/run/secrets/<name>` thường đơn giản, dễ review và tương thích với công cụ hơn.

### 3.5. Các thuộc tính `uid`, `gid`, `mode` có giới hạn triển khai

Long syntax của service secrets có thể mô tả ownership và mode:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - source: api_token
        target: api_token
        uid: "10001"
        gid: "10001"
        mode: 0o400

secrets:
  api_token:
    file: ./secrets/api-token.txt
```

**Cảnh báo đặc biệt quan trọng với Docker Compose local:** Khi source là `file:`, Compose dùng bind mount cho file nguồn; theo Docker Docs, các thuộc tính **`uid`, `gid`, `mode` không được thực thi như mong muốn và có thể bị bỏ qua**. Không tuyên bố rằng `uid: "10001"` bảo đảm file trở thành sở hữu UID 10001 trong mọi Compose local deployment.

Với nguồn `environment:`, hỗ trợ các thuộc tính này có khác và phụ thuộc Docker Compose implementation/version. Trong Compose Specification, `mode` mặc định có thể là `0444` (file đọc được bởi mọi user **bên trong container** theo Unix permissions), và quyền ghi không được áp dụng cho secret mount. Việc secret được mount read-only **không** đồng nghĩa chỉ root mới đọc được. Cần kiểm tra **mode, UID/GID thực tế trong container** và đánh giá liệu các process khác trong cùng container có thể truy cập không.

Nếu ứng dụng chạy non-root và file host nguồn có mode `0600` thuộc UID khác, việc cố đọc có thể trả `Permission denied`. Cách giải quyết đúng là chọn cơ chế secret delivery hỗ trợ workload identity/ownership hoặc quản lý source file permissions theo policy; **không mặc định `chmod 777` hay chạy ứng dụng root** để bỏ qua vấn đề.

### 3.6. Secret không được service cấp quyền sẽ không tự xuất hiện

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    secrets:
      - api_token

  metrics:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    # Không có secrets: api_token

secrets:
  api_token:
    file: ./secrets/demo_token.txt
```

`api` được cấp mount; `metrics` không được cấp. Điều này là cơ chế **least privilege theo service** trong Compose. Nhưng nếu cả hai container có một bind mount khác trỏ tới cùng host secret directory, hoặc có quyền Docker daemon/host cao, service không được cấp vẫn có thể có những con đường truy cập khác. **Không xem khai báo Compose secrets là sandbox bảo mật toàn diện.**

## 4. Secret file local thực sự nằm ở đâu?

Với Docker Compose chạy Linux containers trên Docker Engine thông thường, Docker Docs mô tả secret được cung cấp bằng **single-file bind mount** chỉ đọc. Tại thời điểm runtime:

```mermaid
flowchart LR
    H["Host source<br/>./secrets/api-token.txt<br/>plaintext khi lưu file thường"] --> M["Compose / Docker Engine<br/>read-only bind mount"]
    M --> A["Container api<br/>/run/secrets/api_token"]
    B["Container metrics<br/>không được cấp secret"] -. "Không có mount này<br/>theo Compose model" .-> M
```

Điều này tạo ra một số tính chất vận hành:

- **Nguồn host** tồn tại ngoài image và container writable layer, có thể vẫn còn sau `docker compose down`.
- Secret file **không cần** được đưa vào image bằng `COPY`; nếu làm vậy sẽ làm tăng rủi ro lưu plaintext trong image layers/build cache/registry.
- Mount là **read-only** theo cơ chế Compose; container không được chỉnh nội dung qua mount đó, nhưng **host/process có quyền khác** có thể vẫn thay hoặc đọc file nguồn.
- Nếu file host **không tồn tại**, cấu hình/mount có thể thất bại; không nên để Compose âm thầm dùng file rỗng rồi nghĩ credential hợp lệ.
- Khi đổi file nguồn trên host, một container đang chạy **không được bảo đảm hot-reload secret** theo cách ứng dụng mong muốn; read/reopen behavior, inode khi atomic rename và cơ chế mount đều có thể ảnh hưởng.
- `docker compose down` không phải lệnh xóa an toàn file source secret trên host. Việc revoke token ở hệ thống phát hành credential là hành động riêng.

### 4.1. Vì sao secret ở `/run/secrets` không có nghĩa tự nằm trong RAM?

Trong Swarm trên Linux, Docker secrets được mount từ **in-memory filesystem** cho task. Trong Compose local với nguồn `file:`, `/run/secrets/...` chỉ là **đường dẫn mặc định của mount**, nguồn file vẫn có thể nằm trên host filesystem thường. **Tên thư mục không quyết định cơ chế mã hóa hay vị trí lưu vật lý.**

Nếu file nguồn host nằm trên encrypted filesystem hoặc tmpfs được quản trị viên thiết kế riêng, dữ liệu có thể hưởng đặc tính của storage đó. Nhưng đây là **bảo vệ từ tầng host/storage**, không phải một bảo đảm tự động do Compose secret declaration.

### 4.2. `docker inspect` hữu ích nhưng không nên công bố toàn bộ

```bash
docker compose -p compose09_lab ps -q reader
docker inspect <container-id> --format '{{json .Mounts}}'
```

`<container-id>` là placeholder cho ID thật. Với local Compose, inspect có thể giúp xác định mount `Type`, `Source`, `Destination`, `RW`, song thông tin source path có thể tiết lộ cấu trúc thư mục nhạy cảm của host. **Không gửi nguyên Docker inspect, debug logs hoặc screenshots ra kênh công khai** khi chưa kiểm tra nội dung.

Về mặt bảo mật, kết quả `.Mounts[].RW=false` chỉ chứng minh mount read-only; nó không trả lời “host source đã mã hóa bằng KMS chưa?” hoặc “ai được quyền đọc file ở host?”.

### 4.3. Phạm vi nền tảng

Theo Docker Docs, **Compose secrets qua file mount** được hỗ trợ cho Linux containers; Windows containers có giới hạn đối với single-file bind mounts. Docker Swarm secrets trên Windows có cơ chế cung cấp khác và cũng không có cùng bảo đảm in-memory filesystem như Linux. Vì vậy đừng lấy ví dụ `/run/secrets/...` của Linux rồi khẳng định nó hoạt động nguyên văn trên Windows containers.

## 5. At-rest, in-transit, in-use: Compose local bảo vệ tới đâu?

Khi kiểm tra câu “Compose secrets có được mã hóa không?”, không thể trả lời chỉ bằng một từ **có/không** mà không nói rõ **backend và đoạn đường dữ liệu**. Với Compose local trên Linux, một file source có thể được tạo, lưu trên host, bind mount vào container, được ứng dụng đọc, rồi tồn tại cả trong backup hoặc log do ứng dụng tạo ra. Mỗi chặng có mô hình bảo vệ riêng.

### 5.1. Mã hóa at rest của file nguồn

Một file như:

```text
./secrets/db_password.txt
```

được tạo bằng editor hoặc công cụ CI và lưu trên ổ đĩa host **không tự được Compose mã hóa**. Nếu file ở filesystem plaintext, nó vẫn là plaintext khi ai đó được phép đọc file host. Để có at-rest encryption thực sự, cần cơ chế như **full-disk encryption, encrypted volume, filesystem encryption hoặc secret store có mã hóa**; phải quản lý khóa, khởi động, backup và recovery tương ứng.

Ngay cả khi ổ đĩa được mã hóa lúc tắt, hệ thống đang hoạt động có thể đã mở khóa volume: người có quyền cao trên host hoặc Docker daemon có thể tiếp cận secret. **Encryption at rest bảo vệ một nhóm threat model**, không thay thế least privilege và hardening host.

### 5.2. Mã hóa khi truyền (*in transit*)

Với Compose local, một file bind mount không đồng nghĩa có một giao thức truyền secret riêng được Docker Compose mã hóa giữa **secret manager và workload**. Trường hợp nguồn là file host được chia sẻ qua mount, dữ liệu được đọc qua filesystem. Nếu Docker daemon ở xa hoặc có hệ thống đưa secret từ kho quản trị về host, cần xác định **ai truyền qua mạng, dùng kênh nào, TLS/mTLS ở đâu và có xác thực danh tính không**.

Trong Docker Swarm, Docker Docs mô tả một cơ chế cụ thể: khi thêm secret, manager nhận secret qua kết nối mTLS của swarm; secret được lưu trong Raft log đã mã hóa. **Không suy diễn bảo đảm đó sang mọi trường hợp chạy `docker compose up` trên một daemon đơn lẻ.**

### 5.3. Khi đang dùng (*in use*)

Ứng dụng muốn kết nối DB bằng password cuối cùng phải có khả năng dùng credential đó. Một process được cấp quyền đọc file `/run/secrets/db_password` có thể đọc bản rõ vào bộ nhớ. Nếu ứng dụng log password, tạo core dump, in stack trace có secret hoặc chuyển secret thành biến môi trường rồi cho child processes kế thừa, dữ liệu vẫn có thể bị lộ.

Vì vậy:

- Process runtime cần chạy với user không đặc quyền theo khả năng image, chỉ đọc secrets được cấp.
- Không echo/cat secret thật ra terminal, CI logs, health logs hay metrics.
- Không mở debug endpoint trả về environment variables, config files hoặc request headers chứa token.
- Đánh giá quyền đọc `/proc`, core dumps, container capabilities, host access và debugging tools.
- Tách token theo service/action/TTL; nếu một secret bị lộ, phạm vi ảnh hưởng được giới hạn.

### 5.4. Backup, replication và “mất file source”

Nếu Compose file tham chiếu `./secrets/api-token.txt`, việc chỉ backup Compose YAML **không đảm bảo khôi phục được secret**. Ngược lại, backup nguyên project directory có thể **vô tình sao lưu plaintext secret** vào hệ thống ít được kiểm soát hơn.

Cần chính sách rõ ràng:

1. Source bí mật thuộc hệ thống nào và ai sở hữu?
2. Backup chứa plaintext, ciphertext hay chỉ metadata/secret reference?
3. Ai có quyền giải mã/restore? Khóa giải mã có được lưu riêng không?
4. Khi chuyển host, secret được provision an toàn thế nào?
5. Sau khi revoke, các backup chứa phiên bản cũ được quản lý theo retention nào?

**Không** đặt secret thật trong Git chỉ để thuận tiện cho restore. Nếu tổ chức cần lưu cấu hình bảo mật trong GitOps, dùng **encrypted secrets** với key management, review và quy trình giải mã rõ ràng.

### 5.5. Bảng đối chiếu những khẳng định đúng/sai

| Khẳng định | Đánh giá | Giải thích |
| --- | --- | --- |
| “Compose mount secret thành file, nên app có thể không cần password trong environment” | **Đúng, khi app hỗ trợ đọc file** | App phải sử dụng path hoặc `_FILE` convention |
| “Có `secrets:` thì file source host tự mã hóa” | **Sai** | Compose local không cấp bảo đảm mã hóa host source |
| “Chỉ service được cấp secret sẽ có Compose secret mount” | **Đúng theo model** | Không tự loại bỏ mọi con đường đọc host khác |
| “`RW=false` chứng minh nguồn đã được KMS bảo vệ” | **Sai** | Read-only mount khác encryption |
| “`/run/secrets/` luôn nằm trên tmpfs” | **Sai khi suy cho mọi backend** | Swarm Linux khác Compose local bind mounts |
| “Swarm secrets có encrypted Raft và mTLS” | **Đúng trong phạm vi Swarm** | Cần có Swarm services/secrets thực |
| “Password đã rotate trong kho sẽ tự đổi ở database và client” | **Sai** | Còn cần sync credential/version/reload/DB update |
| “KMS có thể bảo vệ key để giải mã secret source” | **Có thể, nếu tích hợp đúng** | Compose không tự gọi KMS từ `secrets: file:` |

## 6. Docker Swarm secrets: cơ chế có mã hóa, nhưng không phải Compose local

Docker Swarm là chế độ orchestration có managers, workers, services và tasks. **Swarm secrets** được tạo/quản lý bằng Docker Engine Swarm API và gán cho các **services** có quyền. Docker Docs mô tả các đặc tính:

- Secrets được quản lý bởi Swarm manager.
- Khi gửi tới manager, dùng **mutual TLS** giữa các thành phần Swarm.
- Bí mật được lưu trong **Raft log được mã hóa at rest**; log được đồng bộ giữa managers theo thiết kế của Swarm.
- Với task được cấp quyền trên Linux, secret được cung cấp trong **in-memory filesystem**, thường tại `/run/secrets/<name>`.
- Khi task ngừng, decrypted secret mount bị tháo khỏi môi trường task theo cơ chế Swarm.

Đây là **bảo đảm cụ thể của backend Swarm**. Nó không có nghĩa người sở hữu Swarm manager/root host có thể được bỏ qua trong threat model. Swarm managers và khóa giải mã cần được bảo vệ; tính năng **autolock** có thể giúp bảo vệ khóa giải mã lúc daemon khởi động lại, với đánh đổi về vận hành unlock/recovery.

### 6.1. Minh họa vòng đời Swarm secret (không phải lệnh lab)

```text
Secret source (do operator tạo)
      |
      v
Docker Swarm manager -- mTLS / policy / encrypted Raft log
      |
      v
Swarm service được cấp secret
      |
      v
Running task trên Linux: in-memory secret mount
      |
      v
Ứng dụng đọc /run/secrets/<name>
```

Một số lệnh quản trị:

```bash
# Chỉ để nhận diện cú pháp của Docker Swarm.
# KHÔNG chạy trên máy chung chưa được cấu hình Swarm.
docker secret ls
docker secret inspect <swarm-secret-name>
docker service inspect <swarm-service-name>
```

`<swarm-secret-name>` và `<swarm-service-name>` là placeholder. Không chạy `docker swarm init`, `docker secret create`, `docker service update` hoặc thao tác rotate trên cụm production để làm bài này. `docker secret inspect` cho metadata, **không phải lệnh dump plaintext của secret**.

### 6.2. `docker compose up` khác `docker stack deploy`

| Khía cạnh | `docker compose up` | `docker stack deploy` trong Swarm |
| --- | --- | --- |
| Môi trường chính | Docker Compose application trên Engine backend | Swarm stack/services |
| Thực thể thực thi | Containers theo Compose project | Swarm services/tasks |
| Source `file:` của Compose secrets | Local Compose cung cấp qua file bind mount | Swarm có cơ chế tạo secret object từ file khi deploy theo khả năng CLI |
| Source `environment:` của top-level Compose secret | Được Docker Compose hỗ trợ | **Không được** `docker stack deploy` hỗ trợ theo cùng cú pháp |
| Mã hóa lưu trữ | Không tự bảo đảm cho file nguồn local | Swarm encrypted Raft log cho secret objects |
| Cấp cho task | Container được Compose gắn single-file mount | Swarm manager cấp secret cho task được ủy quyền |
| Secret rotation | Cần quy trình update source và recreate/reload | Thường tạo phiên bản/secret mới và cập nhật services |

**Tính tương thích:** Một Compose file hợp lệ với `docker compose` **không mặc nhiên** hỗ trợ đầy đủ bởi `docker stack deploy`, đặc biệt các trường Compose mới và `secrets.environment`. Phải kiểm tra tài liệu CLI/Swarm version; tránh chuyển deployment mode chỉ bằng cách thay lệnh mà không kiểm tra lại cấu hình.

### 6.3. Swarm encryption không giải quyết mọi vấn đề

Ngay cả khi Swarm đã mã hóa secret ở Raft log và dùng mTLS:

- Process được cấp secret vẫn đọc được plaintext.
- Container/host có quyền cao vẫn là vùng phải bảo vệ.
- Ứng dụng có thể tự log/đưa secret vào payload hoặc image artifact.
- Cấp quyền quá rộng hoặc không revoke khi hết hạn vẫn là rủi ro.
- Rotation credentials của hệ thống ngoài (database, SaaS API) còn yêu cầu phối hợp với ứng dụng.

Vì vậy **Swarm encrypted secrets** là một tầng bảo vệ hữu ích; hệ thống production vẫn cần audit, least privilege, backup keys, identity và quy trình ứng phó.

## 7. Secret manager có mã hóa: Compose là consumer, không phải vault

Một secret manager chuyên dụng có thể cung cấp: **mã hóa tại nơi lưu trữ, quản lý key, kiểm soát IAM/ACL theo workload, phiên bản bí mật, audit access, TTL/rotation và đôi khi dynamic credentials**. Ví dụ nhóm giải pháp:

- **HashiCorp Vault** hoặc hệ thống vault nội bộ: policy, auth methods, dynamic leases và audit devices theo cấu hình.
- **Cloud secret services** như AWS Secrets Manager, Google Cloud Secret Manager, Azure Key Vault: storage đã mã hóa, IAM, auditing và API/versioning theo dịch vụ cụ thể.
- **KMS**: chuyên quản lý/áp dụng khóa mã hóa; có thể dùng để mã hóa/decrypt dữ liệu khác. **KMS không tự động là secret manager chứa mọi password**, trừ khi giải pháp xây dựng phần lưu trữ và lifecycle bên trên.
- **Encrypted configuration in Git** như SOPS hoặc quy trình GitOps tương đương: **ciphertext được commit**; giải mã khi triển khai bởi một danh tính có quyền tới key. Tài liệu/Git không chứa plaintext, nhưng runtime và bộ nhớ vẫn cần bảo vệ.
- **Kubernetes Secret + envelope encryption/CSI/external secrets**: behavior phụ thuộc cách bật encryption at rest, RBAC, kubelet/node access và plugin tích hợp. Không suy luận Kubernetes Secret mặc định đã được KMS mã hóa nếu chưa kiểm tra cluster config.

Không có một công thức duy nhất. Chọn giải pháp dựa trên nơi ứng dụng chạy, rủi ro host compromise, yêu cầu audit/compliance, tần suất rotation, uptime, SLA và ngân sách vận hành.

### 7.1. Hai mẫu tích hợp với Compose

**Mẫu A — Provision file trước khi chạy Compose:**

```mermaid
flowchart LR
  STORE["Encrypted secret store"] -->|"IAM/TLS, client có quyền"| JOB["Trusted deployment agent"]
  JOB -->|"Tạo file tạm có ACL phù hợp"| HOST["Host source /run/private/..."]
  HOST -->|"Compose file secret"| CON["Container /run/secrets/token"]
```

Deployment agent lấy secret qua authenticated API, ghi file vào đường dẫn host được bảo vệ (có thể là tmpfs/encrypted volume phù hợp), đặt quyền file tối thiểu, rồi `docker compose up`. Sau đó áp dụng chính sách xóa/cleanup file, revoke và rotate. **Vẫn có một điểm plaintext ở host và trong container**; phải quản lý quyền trên cả hai.

**Mẫu B — Runtime integration với identity riêng:**

```mermaid
flowchart LR
  APP["Container app"] -->|"Workload identity / mTLS"| VAULT["External secret manager"]
  VAULT -->|"Secret/short-lived credential"| APP
  AUDIT["Audit / policy / revoke"] --> VAULT
```

Ứng dụng hoặc một agent được tin cậy truy cập secret manager tại runtime, có thể cache trong bộ nhớ, refresh theo TTL và revoke khi kết thúc. Cách này không cần để Compose file biết plaintext, nhưng ứng dụng/agent cần **khởi tạo identity (bootstrap trust)**, xử lý mất mạng, token refresh và secret expiration.

**Không tự thêm plugin/API secret manager vào `secrets:` của Compose rồi cho rằng Compose đã tích hợp với dịch vụ đó.** Cần component hoặc deployment pipeline thực sự thực hiện lấy/giải mã/cấp secret.

### 7.2. Envelope encryption và KMS

Một mô hình thường gặp:

1. Dữ liệu secret được mã hóa bằng **data encryption key (DEK)**.
2. DEK được bảo vệ bằng **key encryption key (KEK)** thuộc KMS hoặc HSM.
3. Chỉ identity được phép mới gọi decrypt/unwrap phù hợp để dùng bản rõ.
4. Có audit và chính sách rotate KEK/DEK, kèm backup/recovery theo thiết kế.

Mô hình này giúp tách quyền lưu **ciphertext** khỏi quyền dùng **decryption key**, nhưng việc giải mã lúc deploy lại tạo ra plaintext tạm thời. Không đưa KEK trực tiếp vào Compose file hoặc environment của tất cả containers.

### 7.3. Đánh giá capability theo từng sản phẩm

| Yêu cầu | Câu hỏi kiểm chứng |
| --- | --- |
| Mã hóa at rest | Dữ liệu/ciphertext lưu ở đâu, dùng key nào, ai có quyền decrypt? |
| Truyền an toàn | API dùng TLS/mTLS, certificate validation và workload identity nào? |
| IAM/least privilege | Service A có đọc được secret của service B không? |
| Audit | Có log hoạt động read/modify/revoke, retention và cảnh báo bất thường? |
| Rotation | Có API/versioning, dual credentials window và ứng dụng tự reload không? |
| TTL/dynamic secrets | Secret có thể hết hạn/revoke tự động, app xử lý renew thế nào? |
| Disaster recovery | Backup key, secret versions và restore có được thử định kỳ? |
| Bootstrap trust | Workload lấy quyền gọi secret manager bằng gì? |
| Availability | Nếu secret store không reachable, startup/runtime nên fail-open hay fail-closed? |
| Multi-environment | Dev/staging/prod có phân vùng principals và scopes riêng không? |

Một secret manager không phải lựa chọn “an toàn tuyệt đối” nếu workload được cấp token có quyền `list/read` toàn bộ secrets hoặc CI xuất plaintext ra logs. **Chính sách và vận hành** quyết định mức độ bảo vệ thực tế.

## 8. Runtime secrets của Compose khác BuildKit build secrets

Trong Docker có **hai giai đoạn tách biệt**:

1. **Build time:** Dockerfile/BuildKit tạo image. Có thể cần token để tải một dependency private.
2. **Runtime:** Container đã khởi chạy. Ứng dụng có thể cần DB password/API token để xử lý công việc.

Compose hỗ trợ cả `services.<service>.build.secrets` **cho build** và `services.<service>.secrets` **cho runtime**. Dù tên gần giống nhau, chúng **không tự thay thế cho nhau**.

### 8.1. Vì sao không dùng `ARG`, `ENV` hoặc `COPY` để nhét token vào image?

**Anti-pattern**:

```dockerfile
# Không dùng với secret thật!
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
```

Build args và environment có thể lưu trong image metadata/history/provenance, cache hoặc image layers theo cách dùng. `RUN echo` tạo file trong layer càng làm tăng rủi ro; xóa file ở layer sau **không đảm bảo** token đã biến mất khỏi các layer/cache trước. `COPY secrets.txt /app/secrets.txt` cũng khiến plaintext có thể nằm trong build artifact được push lên registry.

Lựa chọn ưu tiên với BuildKit là secret mount tại **bước RUN cần nó**, không đưa token vào build args hoặc layer output:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN --mount=type=secret,id=package_token,required=true \
    sh -c 'test -s /run/secrets/package_token && echo "build secret accessible"'
```

Lệnh demo không in secret, chỉ kiểm tra file không rỗng. Trong bản build thật, lệnh có thể dùng credential để truy cập artifact repository và **không ghi giá trị ra output/layers/logs**. `RUN --mount=type=secret` cung cấp secret tạm trong execution step; nó **không tự cấp** token đó cho container production và không ngăn một script ác ý cố tình gửi secret ra mạng.

### 8.2. Cấp build secret bằng Compose

Ví dụ `compose.yaml`:

```yaml
services:
  builder-demo:
    build:
      context: .
      secrets:
        - package_token
    image: local/builder-demo:dev

secrets:
  package_token:
    environment: PACKAGE_TOKEN
```

Khi CLI/Engine hỗ trợ Compose build secrets:

```bash
# Giá trị giả cho học tập; không dùng token thật trong shell history.
export PACKAGE_TOKEN='demo-non-sensitive-build-token'
docker compose build builder-demo
```

Dockerfile trong build context phải có chỉ thị `RUN --mount=type=secret,id=package_token`; chỉ khai báo `build.secrets` không tự làm mọi lệnh `RUN` thấy secret và không tự mount cho runtime. Ở ví dụ này **không** có `services.builder-demo.secrets`, do đó container chạy từ image không được cấp runtime secret qua Compose.

### 8.3. Bảng phân biệt build-time và runtime

| Khía cạnh | BuildKit build secret | Compose runtime secret |
| --- | --- | --- |
| Khai báo grant | `services.app.build.secrets` và `RUN --mount` | `services.app.secrets` |
| Thời điểm | Khi BuildKit thực thi bước build cần secret | Khi Compose tạo/chạy container |
| Consumer | Build step | Runtime process |
| Mount mặc định | `/run/secrets/<id>` trong bước build | `/run/secrets/<name>` trong container |
| Persistence mong muốn | Không đưa vào image/layer nếu dùng đúng | Không bake vào image; mount ở runtime |
| Mã hóa nguồn | Phụ thuộc nơi giữ secret/host/CI/manager | Phụ thuộc nguồn host/manager/backend |
| Rủi ro | Build scripts không tin cậy có thể exfiltrate; cache/logs | Runtime/host compromise, permission, logs |

**Điểm bổ sung:** Registry credentials dùng để **pull base images hoặc push output images** còn có cơ chế xác thực riêng từ Docker client/BuildKit/registry. Không dùng một token registry push đầy quyền để thay thế DB password, package token và runtime app secret.

## 9. Bài thực hành A — Secret giả qua file, kiểm tra đúng service

Mục tiêu: tự quan sát một **Compose secret mount** và chứng minh `services.reader.secrets` khác `services.observer` không được cấp. Bài chỉ dùng **giá trị giả**, không cần secret manager thật, không thực thi mã phá hoại và không kiểm tra những dữ liệu không thuộc quyền học viên.

### 9.1. Điều kiện và giới hạn

- Docker Engine đang chạy **Linux containers**, Docker Compose V2 và có thể pull `busybox:1.36`.
- Docker context là **local/test daemon** của người học, không phải production/shared daemon.
- Sử dụng thư mục **mới** `compose09-lab/` và một project name **chưa được dùng** `compose09_lab`.
- Không commit `./secrets/` lên Git. Không thay giá trị demo bằng mật khẩu công ty, token thật hoặc private key.
- Lệnh shell ở phần này dùng **Bash trên Linux**; PowerShell/Windows cần điều chỉnh tạo file và quyền, đồng thời bảo đảm Engine đang chạy Linux containers.

Trước khi chạy:

```bash
docker version
docker compose version
docker context show
docker compose ls --all
docker ps -a --filter label=com.docker.compose.project=compose09_lab
```

Nếu project name đã tồn tại, chọn tên khác và dùng nhất quán trong mọi lệnh. Không xóa container của người khác chỉ vì tên giống ví dụ.

### 9.2. Chuẩn bị file nguồn với giá trị **không nhạy cảm**

Tạo thư mục mới `compose09-lab/`, cd vào đó, rồi thực hiện:

```bash
umask 077
mkdir -p ./secrets
printf 'demo-only-not-a-real-credential-v1\n' > ./secrets/demo_token.txt
chmod 600 ./secrets/demo_token.txt

test -s ./secrets/demo_token.txt
ls -l ./secrets/demo_token.txt
```

Trong lab, việc in metadata bằng `ls -l` là đủ; không cần `cat` nội dung. File này **là plaintext demo trên host**, nhưng đã có mode `0600` nhằm hạn chế người dùng thường trên filesystem Linux. `chmod 600` **không phải** encryption at rest; người có quyền cao/root có thể vẫn đọc file, và backup có thể sao chép plaintext.

Trong project thật, nên đưa `/secrets/` hoặc đường dẫn tương ứng vào `.gitignore` **và** có kiểm soát pre-commit/secret scanning. `.gitignore` chỉ ngăn Git tự thêm file chưa theo dõi; nó **không xóa bí mật đã commit trước đó** khỏi Git history.

### 9.3. Tạo `compose.yaml`

```yaml
name: compose09_default

services:
  reader:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    secrets:
      - demo_token

  observer:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    # Không cấp demo_token cho service này.

secrets:
  demo_token:
    file: ./secrets/demo_token.txt
```

Compose key `demo_token` trỏ vào file host, và **chỉ `reader` được cấp** nó. Tên project ở top-level bị `-p compose09_lab` trong bài lab ghi đè, giúp khẳng định quyền ưu tiên project name. Không cần `ports`, `volumes` hoặc một secret manager nào để kiểm tra mount cơ bản.

### 9.4. Kiểm tra cấu hình trước khi chạy

```bash
docker compose -p compose09_lab -f compose.yaml config
docker compose -p compose09_lab -f compose.yaml config --services
```

Kết quả mong đợi có hai services `reader`, `observer`; cấu hình top-level secret chỉ rõ nguồn file. **Đừng in `docker compose config` nguyên văn vào issue/CI logs có thể công khai**, vì trong dự án thật nó còn có thể chứa environment/paths/secret references nhạy cảm. Việc `config` thành công không chứng minh file secret đã được mã hóa.

### 9.5. Tạo hai services

```bash
docker compose -p compose09_lab -f compose.yaml up -d
docker compose -p compose09_lab -f compose.yaml ps
```

Kỳ vọng hai containers chạy với BusyBox `sleep`. Nếu Compose báo file source không tồn tại hoặc thiếu quyền, kiểm tra đường dẫn tương đối và quyền đọc của Docker client/daemon. Không tắt firewall hay dùng `--privileged` để chữa vấn đề filesystem.

### 9.6. Kiểm chứng reader đọc được file, không lộ giá trị

```bash
docker compose -p compose09_lab -f compose.yaml \
  exec -T reader sh -c \
  'test -r /run/secrets/demo_token && test -s /run/secrets/demo_token && echo "PASS: secret file exists and is readable"'
```

Với image BusyBox và cấu hình mẫu, lệnh dự kiến in:

```text
PASS: secret file exists and is readable
```

Không sử dụng `cat /run/secrets/demo_token` trên production vì nội dung có thể bị capture vào terminal/session recordings. Trong demo file chỉ chứa giá trị giả, nhưng xây thói quen **chỉ test điều kiện** thay vì hiển thị bí mật là quan trọng.

### 9.7. Kiểm chứng observer không có mount được cấp

```bash
docker compose -p compose09_lab -f compose.yaml \
  exec -T observer sh -c \
  'if test -e /run/secrets/demo_token; then echo "UNEXPECTED: secret path exists"; exit 1; else echo "PASS: no Compose secret mount"; fi'
```

Kỳ vọng observer in:

```text
PASS: no Compose secret mount
```

Điều này chứng minh phân quyền cấp mount **trong model đang chạy**, không chứng minh observer bị cô lập khỏi mọi nguồn dữ liệu host khác. Trong ứng dụng thật, hạn chế thêm bind mounts, Docker socket và quyền quá rộng.

### 9.8. Quan sát mount metadata

```bash
reader_id="$(docker compose -p compose09_lab -f compose.yaml ps -q reader)"
test -n "$reader_id"
docker inspect "$reader_id" --format '{{json .Mounts}}'
```

Trên Compose local/Linux, output thường cho biết file source host, destination `/run/secrets/demo_token` và read-only status. Giá trị `RW=false` mô tả **không cho ghi qua mount**, không nói nguồn host đã được mã hóa. Không gửi JSON inspect chưa kiểm tra sang hệ thống public vì có thể lộ host paths.

### 9.9. Kiểm tra user non-root trên file source mode 0600

Trong bài lab, BusyBox mặc định chạy root trong container. Để hiểu vì sao non-root app có thể gặp `Permission denied`, có thể dùng một phép thử chỉ đọc:

```bash
# Chỉ dùng file demo trong Compose project của bài.
docker compose -p compose09_lab -f compose.yaml \
  run --rm --user 10001:10001 reader \
  sh -c 'if test -r /run/secrets/demo_token; then echo readable; else echo permission-check-failed; fi'
```

Kết quả **phụ thuộc** quyền/ownership của host source, user namespace, Docker Desktop/OS và Compose implementation. Khi non-root không đọc được, giải pháp là thiết kế quyền/mount phù hợp, không tự `chmod 777`, không chown bừa file nhạy cảm trên host và không cấp root trong production chỉ để làm probe chạy.

### 9.10. Dọn đúng phạm vi, không xóa nguồn host ngoài ý muốn

```bash
docker compose -p compose09_lab -f compose.yaml ps -a
docker compose -p compose09_lab -f compose.yaml down

# File nguồn vẫn có thể tồn tại trên host:
test -f ./secrets/demo_token.txt
```

Lab không tạo named volumes nên không cần `down -v`. **Không** gọi `docker system prune`, `docker volume prune` hoặc xóa toàn bộ `./secrets` trong shared working directory. Nếu muốn xóa file **giả** tự tạo sau lab, xác minh tuyệt đối đường dẫn rồi xóa theo quy trình cleanup của mình:

```bash
# Chỉ là hướng dẫn, để dưới dạng comment vì thao tác xóa là không thể hoàn tác:
# rm -- ./secrets/demo_token.txt
```

Đừng suy luận rằng `docker compose down` tự revoke một API key thật. Nếu secret đã được cấp bởi bên thứ ba, revoke/expire phải được thực hiện **tại nhà cung cấp credential**.

## 10. Bài thực hành B — Đổi secret nguồn không có nghĩa ứng dụng đã rotate

**Rotation** nghĩa là thay thông tin xác thực cũ bằng thông tin mới và đảm bảo hệ thống thực sự chuyển sang phiên bản mới, đồng thời credential cũ được vô hiệu hóa khi an toàn. Đổi nội dung một file không tự động hoàn tất các bước đó.

### 10.1. Quan sát thay đổi file nguồn trong lab

Nếu đã dọn Compose project ở mục 9.10, bạn có thể chạy lại sau khi giữ `compose.yaml` và `./secrets/demo_token.txt` **giả**:

```bash
# Trong compose09-lab/; không chạy nếu project name đã được người khác dùng.
docker compose -p compose09_lab -f compose.yaml up -d

# Chỉ thay giá trị demo không nhạy cảm trên host:
printf 'demo-only-not-a-real-credential-v2\n' > ./secrets/demo_token.txt

# Tạo lại service được cấp mount để có một trạng thái dễ kiểm chứng:
docker compose -p compose09_lab -f compose.yaml \
  up -d --no-deps --force-recreate reader
```

Lệnh `--force-recreate` chủ động tạo lại `reader` và mount nó theo cấu hình hiện hành. Một số trường hợp ghi đè **nội dung tại cùng file** có thể được container đang chạy quan sát khi đọc lại; nhưng khi secret manager thay file theo chiến lược **atomic rename**, file bind-mounted trước đó có thể tiếp tục tham chiếu inode cũ. **Không đặt kỳ vọng hot rotation cho mọi loại source và application**.

Kiểm tra **chỉ với dummy string của lab**:

```bash
docker compose -p compose09_lab -f compose.yaml \
  exec -T reader sh -c \
  'if grep -qx "demo-only-not-a-real-credential-v2" /run/secrets/demo_token; then echo "PASS: demo v2 visible"; else echo "FAIL: demo v2 missing"; exit 1; fi'
```

Với **credential thật**, không gắn literal secret vào command line `grep`, CI scripts hoặc logs. Hãy xác minh rotation bằng **version metadata không nhạy cảm**, kết quả kết nối/authentication của ứng dụng, server-side audit hoặc test do backend cung cấp mà không in secret.

Sau khi kiểm chứng:

```bash
docker compose -p compose09_lab -f compose.yaml down
```

File dummy trên host vẫn thuộc vòng đời của host; không tự mất đi khi Compose dọn containers.

### 10.2. Quy trình rotation đúng nghĩa

Trong một hệ thống production, nên xác định:

1. **Create next version:** tạo credential mới tại backend/issuer; không ghi plaintext vào Git.
2. **Grant least privilege:** quyền của bản mới tối thiểu cần thiết, đúng service/environment.
3. **Stage delivery:** secret store/agent phân phối bản mới an toàn tới host/workload cần dùng.
4. **Apply change:** ứng dụng reload file được hỗ trợ hoặc recreate/rolling update containers một cách có kiểm soát.
5. **Verify:** test kết nối và nghiệp vụ bằng credential mới, quan sát lỗi auth/health/metrics.
6. **Revoke old:** chỉ vô hiệu hóa bản cũ sau khi xác nhận consumers đã chuyển; với một số hệ thống cần overlap có giới hạn.
7. **Audit and cleanup:** ghi nhận ai thực hiện, thời điểm, version IDs; xử lý bản sao cũ trên host, CI jobs, backups theo retention policy.

Nếu revoke cũ quá sớm, phiên bản app cũ đang chạy có thể mất kết nối. Nếu để cả hai vô thời hạn, token cũ bị lộ vẫn còn hiệu lực. Cần **rotation window**, rollback plan, metrics/alerting và thiết kế các clients có khả năng reconnect.

### 10.3. Thay file không đồng nghĩa đổi database password

Với PostgreSQL hoặc hệ thống tương tự:

```text
1. Secret manager cấp password mới.
2. Database user được cập nhật password theo quy trình DB.
3. Ứng dụng nhận secret mới và thiết lập kết nối mới.
4. Các kết nối/pool cũ được chuyển dần nếu cần.
5. Xác minh giao dịch thành công rồi revoke credential cũ.
```

Chỉ đổi `db_password.txt` mà không cập nhật **password thật ở database** thường sẽ khiến kết nối mới bị từ chối. Một số database hỗ trợ hai credentials/roles song song để cutover; một số khác không, cần thiết kế migration/maintenance window phù hợp. `POSTGRES_PASSWORD_FILE` không phải API đổi password cho role đang tồn tại.

### 10.4. Secret TTL và động lực chọn runtime integration

Với secret thay mỗi vài phút/giờ, pipeline tạo static host file và recreate toàn bộ container có thể phức tạp. Một secret agent hoặc SDK dùng workload identity, token TTL ngắn và refresh theo thời gian có thể phù hợp hơn. Tuy nhiên hệ thống này phải xử lý khi manager tạm unavailable, tránh đưa plaintext vào logs và có giới hạn retry/backoff.

**Thử nghiệm quan trọng:** revoke version cũ tại issuer, kiểm tra ứng dụng không còn chấp nhận nó. Xóa file local mà không revoke credential backend không chứng minh được đã xử lý xong sự cố.

## 11. CI/CD, Git và bảo mật chuỗi cung ứng

Quy trình build/deploy có thể làm lộ secret **trước cả khi Compose chạy**. Ví dụ CI chạy `echo "$TOKEN"`, đưa secret vào `docker build --build-arg`, upload artifacts/debug logs hoặc đóng gói thư mục `secrets/` vào build context. Secret delivery an toàn ở runtime không cứu được token đã nằm trong image build.

### 11.1. Thiết kế đường đi ít rủi ro

```mermaid
flowchart TB
    G["Git: Compose file + Dockerfile<br/>KHÔNG chứa plaintext secrets"] --> CI["CI/CD job có workload identity"]
    CI --> STORE["Secret manager/KMS<br/>encrypted storage + IAM/audit"]
    STORE -->|"TLS + cấp bản đúng phạm vi"| D["Trusted deploy process"]
    D -->|"File tạm có quyền tối thiểu<br/>hoặc runtime agent"| C["Compose container"]
    CI --> BUILD["BuildKit: secret mounts khi build"]
    BUILD --> REG["Registry: image không chứa credentials"]
    REG --> C
```

Điểm cần review:

- Không commit plaintext secret, private key, `.env` nhạy cảm hoặc token CI.
- `.dockerignore` loại bỏ những file/dirs bí mật khỏi build context; **nhưng `.dockerignore` không mã hóa hay xóa secrets khỏi Git**.
- Tránh `ARG`/`ENV` cho build secrets; dùng BuildKit secret/SSH mounts đúng phạm vi.
- Không dùng một token có quyền registry push, DB admin và secret manager admin cho cùng một CI job.
- CI có thể lấy **temporary credentials** bằng OIDC/workload identity khi nền tảng hỗ trợ; ưu tiên thời hạn ngắn và policy hẹp.
- Tránh `set -x`/shell tracing khi thao tác secret; kiểm soát redaction trong CI logs.
- Kiểm tra build artifacts, SBOM/provenance, image history, layers và cache ở mức được phép trước publish.
- Có chính sách dọn file secret plaintext tạm trên runner/host, không giả định job kết thúc là mọi bản sao đã biến mất.

### 11.2. `secrets:` không ngăn build context chứa bí mật

Giả sử Dockerfile:

```dockerfile
FROM alpine:3.22
COPY . /app
```

Nếu build context chứa `./secrets/db_password.txt` và không có `.dockerignore` phù hợp, `COPY .` có thể **đưa file vào image**, dù cùng Compose file còn khai báo runtime `secrets:`. Vì thế:

```text
Runtime Compose secrets  ≠  Docker build context exclusion
```

Sử dụng `.dockerignore`, tổ chức build context hẹp, không để plaintext secrets trong source tree và kiểm tra nội dung artifact. Dùng **BuildKit secret mount** cho credential chỉ cần trong một lệnh build.

### 11.3. Secret trong file cấu hình có mã hóa để đưa vào Git

Một quy trình GitOps có thể lưu ciphertext:

```text
Git repository:
  compose.yaml
  encrypted/secrets.enc.yaml      # ciphertext đã mã hóa
  policy/...

Deployment:
  authorized identity -> decrypt trong môi trường được bảo vệ
  -> cấp plaintext tạm cho workload -> audit / cleanup
```

SOPS/KMS hoặc giải pháp tương tự có thể giúp tạo ciphertext có thể review trong Git. Nhưng cần giải đáp **ai giữ khóa, ai được decrypt, key rotation, CI identity, thời điểm giải mã, plaintext đi đâu, làm sao revoke**. Nếu CI giải mã rồi in stdout hoặc lưu artifact plaintext, rủi ro đã quay trở lại.

Không đặt dữ liệu giả có định dạng `ENC[AES256_GCM,...]` rồi kết luận chúng an toàn: **ciphertext phải được tạo thực sự bởi công cụ mã hóa** và có key management đúng chính sách.

### 11.4. CI runner và host là một phần của trust boundary

Docker socket trên rootful daemon trao quyền rất cao cho tiến trình được phép điều khiển Docker Engine. Nếu runner xử lý Pull Request không tin cậy được cấp quyền Docker host chứa production secrets, mã build có thể cố truy cập file host, container khác hoặc Docker API. Tách runner/daemon, giới hạn file mounts và credentials là điều kiện cần bên cạnh việc đặt `secrets` trong Compose.

Với deployment nhiều môi trường, ưu tiên **mỗi environment có identity và secret namespace riêng**. Một file secret trên host của development không được dùng lại cho production; một token chỉ-read không nên được thay bằng token admin chỉ vì gặp lỗi permission.

## 12. External secrets và quản lý tài nguyên ngoài Compose

Compose Specification cho phép khai báo tham chiếu tới secret do **nền tảng bên ngoài** quản lý:

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - shared_credential

secrets:
  shared_credential:
    external: true
    name: organization_api_credential
```

Đây là **ví dụ về mô hình tham chiếu external**, không phải lời hứa rằng Docker Compose local sẽ tự tìm bí mật trong AWS/GCP/Azure/Vault. Nền tảng/CLI phải có **secret object hoặc integration tương thích**, và `organization_api_credential` cần tồn tại với quyền phù hợp. Nếu không, deployment có thể thất bại.

`name:` ở đây chỉ định **tên resource bên ngoài**, không phải giá trị plaintext; không đưa password/token vào `name`. `external: true` thường làm Compose không tự tạo/quản lý vòng đời resource đó. Secret được cấp cho đúng service bằng `services.api.secrets`, không phải tất cả services trong project.

### 12.1. Đừng nhầm tham chiếu external với mã hóa

Nếu platform external thực sự là Swarm secret object, dữ liệu có các bảo đảm của Swarm. Nếu platform là hệ thống tự xây gắn file từ host, bảo mật phụ thuộc cơ chế đó. Chỉ riêng từ khóa `external` **không xác nhận encrypted at rest**, còn `name:` không phải khóa giải mã.

Trước khi chọn external source, hỏi:

1. Resource này sống ở Swarm, cloud secret store, K8s hay đâu?
2. Docker Compose CLI/backend hiện tại **có hỗ trợ truy xuất** resource đó không?
3. Ai được phép read/rotate/delete? Có audit?
4. Runtime nhận secret qua API, file, memory mount hay environment?
5. Nếu storage/secret manager unavailable thì service cần fail như thế nào?

### 12.2. So sánh Compose `configs` với `secrets`

Compose còn có top-level `configs:` và `services.*.configs`. Chúng thích hợp với **cấu hình không nhạy cảm** như file cấu hình server, feature flags công khai hay nội dung cấu hình ứng dụng. Dù đều có thể được cấp qua file mount, hai thành phần mang **ý định sử dụng và phạm vi quyền** khác nhau.

| Dữ liệu | Thường dùng gì? |
| --- | --- |
| `LOG_LEVEL=info` | `environment:` hoặc config thông thường |
| File cấu hình public (`nginx.conf`) | `configs:` hoặc read-only bind mount theo yêu cầu |
| DB password/API token | `secrets:` + backend/secret manager phù hợp |
| Private key TLS | Secret management với quyền rất hẹp, kiểm soát rotation |
| Build-time package token | BuildKit `--mount=type=secret`, không runtime env/image layer |

Đừng đặt password vào `configs:` chỉ vì file mount cũng đọc được; cũng không cần đưa mọi cấu hình vô hại vào KMS nếu điều đó tạo chi phí vận hành không cần thiết.

## 13. Chẩn đoán khi Compose secret không hoạt động hoặc không an toàn

| Triệu chứng | Giả thuyết ưu tiên | Cách kiểm chứng/xử lý |
| --- | --- | --- |
| `service ... refers to undefined secret` | Service khai báo `secrets` nhưng thiếu top-level entry/tên sai | `docker compose config`, so sánh chính xác secret keys |
| `file ... not found` hoặc lỗi mount | Source `file:` không tồn tại, path resolve sai | Kiểm tra file host, `-f`/project directory, Docker context |
| Container không có `/run/secrets/token` | Service chưa được cấp secrets, target đổi tên/path, cấu hình cũ | `docker compose config`, `.Mounts`, recreate đúng project |
| `Permission denied` khi đọc secret | Non-root UID/GID, file source mode/ACL, SELinux/userns | Kiểm tra quyền thực tế, file metadata và runtime user |
| Đặt `uid/gid/mode` nhưng không đổi quyền | Compose local file-based secret dùng bind mount và bỏ qua trường | Xem nguồn `file:`/`environment:`, phiên bản và chọn cơ chế phù hợp |
| `environment: API_TOKEN` nhưng thiếu giá trị | Biến nguồn không tồn tại trong tiến trình Compose | Kiểm tra CI/host env an toàn, không in token |
| `POSTGRES_PASSWORD_FILE` không hoạt động ở image tùy biến | Image không hỗ trợ `_FILE` convention hoặc path sai | Xem image docs, entrypoint và app logic đọc file |
| Database vẫn yêu cầu password cũ | Đổi source file nhưng chưa đổi credential ở DB | Thực hiện rotation backend + app đồng bộ |
| App không thấy phiên bản mới sau khi host thay file | File bind-mounted giữ inode cũ, app cache, chưa reload | Kiểm tra phương pháp update, recreate/reload có kiểm soát |
| `docker compose config` có secret nhưng app không đọc | Top-level declaration không cấp tự động cho service | Xem `services.<service>.secrets` |
| `external secret not found` | Resource chưa có trong platform/backend hiện tại hoặc sai name | Kiểm tra backend/CLI, lifecycle và owner |
| `docker stack deploy` từ chối `environment:` secret | Khác biệt giữa Compose local và Swarm stack deploy | Dùng nguồn `file`/`external` theo Swarm docs |
| `docker secret ls` không thấy secret của Compose local | Local Compose không tạo Swarm secret object tương đương | Phân biệt deployment modes, đừng suy luận mất dữ liệu |
| File secret có `RW=false`, scanner vẫn cảnh báo plaintext host | Read-only mount không phải encryption-at-rest | Đánh giá host source/backup encryption, secret manager |
| `docker compose down` nhưng secret vẫn còn trên host | Source file có lifecycle riêng | Dọn an toàn, rotate/revoke tại issuer |
| CI log chứa API token | Debug `set -x`, echo, config dump, app output | Revoke token, dừng log rò rỉ, sửa pipeline |
| Image scan thấy password | Token bị `COPY`/`ARG`/`ENV`/`RUN` ghi vào layers | Tái build từ nguồn sạch, rotate secret, audit registry/cache |
| Hai services cùng thấy secret dù chỉ một service được cấp | Có shared bind mount/host access/extra privilege, hoặc config không như dự kiến | Inspect `.Mounts`, kiểm tra các đường truy cập và Docker socket |
| Secret manager tạm mất kết nối | Workload identity/network/TLS, provider outage hoặc token TTL | Xem provider audit/metrics, retry/backoff có giới hạn, fail policy |
| Windows container không mount single-file secret như Linux | Hạn chế implementation/OS | Xác minh nền tảng, chọn delivery mechanism tương thích |

### 13.1. Trình tự chẩn đoán ít gây tác động

```bash
# 1. Kiểm tra đúng Docker daemon và phiên bản Compose.
docker context show
docker version
docker compose version

# 2. Kiểm tra project/model; output có thể chứa paths/metadata nhạy cảm.
docker compose -p compose09_lab -f compose.yaml config

# 3. Kiểm tra service thuộc project đúng.
docker compose -p compose09_lab -f compose.yaml ps

# 4. Xác định mounts của một container có quyền.
reader_id="$(docker compose -p compose09_lab -f compose.yaml ps -q reader)"
if [ -n "$reader_id" ]; then
  docker inspect "$reader_id" --format '{{json .Mounts}}'
fi
```

Ví dụ dựa trên lab `compose09_lab`, không dùng với project khác nếu chưa thay đúng tên. Không sử dụng `docker compose down -v` để “làm mới secret” hoặc `docker system prune` khi chưa biết resource scope.

### 13.2. Kiểm tra quyền trong container mà không in secret

```bash
# Nếu reader trong lab đang chạy.
docker compose -p compose09_lab -f compose.yaml \
  exec -T reader sh -c '
    id
    ls -ld /run/secrets
    if test -r /run/secrets/demo_token; then
      echo "readable"
    else
      echo "not readable"
    fi
  '
```

`ls -l /run/secrets` có thể cho biết tên file, mode, owner nhưng không phải plaintext nội dung. Trong production, **tên file** cũng có thể tiết lộ thông tin nội bộ; cân nhắc mức độ chia sẻ logs. Đừng thay `test -r` bằng `cat` chỉ để người khác xem proof.

### 13.3. Quy trình điều tra nguyên nhân

```mermaid
flowchart TD
    A["Service thiếu secret hoặc auth thất bại"] --> B["Compose config: nguồn file/env/external"]
    B --> C{"Nguồn bí mật tồn tại<br/>và đúng backend?"}
    C -- "Không" --> D["Provision từ secret store<br/>theo identity cho phép"]
    C -- "Có" --> E{"Service được khai báo<br/>secrets grant?"}
    E -- "Không" --> F["Sửa services.<name>.secrets"]
    E -- "Có" --> G["Container inspect .Mounts<br/>kiểm tra path + RW"]
    G --> H{"Process có quyền<br/>đọc file không?"}
    H -- "Không" --> I["Kiểm tra UID/GID/mode,<br/>SELinux, userns"]
    H -- "Có" --> J{"Ứng dụng thực sự<br/>dùng secret mới?"}
    J -- "Không" --> K["Kiểm tra _FILE, reload,<br/>version và backend rotation"]
    J -- "Có" --> L["Kiểm tra IAM, TLS,<br/>issuer/audit và dependency"]
    D --> M["Thử lại trong repo/project test<br/>không in secret"]
    F --> M
    I --> M
    K --> M
    L --> M
```

Một app không xác thực được DB có thể do **mật khẩu bị rotate sai, chưa cập nhật DB, quyền thiếu, DNS sai, certificate hết hạn hoặc backend outage**. Đừng tự động kết luận `secrets:` không hoạt động rồi in password ra logs. Hãy kiểm tra **version IDs và audit metadata không nhạy cảm**.

### 13.4. Khi nghi lộ bí mật

`docker compose down` hoặc `rm` **không vô hiệu hóa credential** đã bị lộ. Quy trình ứng phó thường cần:

1. Giới hạn tác động hiện tại: khóa pipeline/host hoặc giảm quyền token khi cần.
2. **Revoke/rotate tại hệ thống phát hành** (DB/registry/API/secret manager).
3. Kiểm tra audit access, actions được thực hiện, secret scope và thời gian ảnh hưởng.
4. Tạo phiên bản mới với quyền hẹp/TTL ngắn, cập nhật các consumers có kiểm soát.
5. Làm sạch plaintext khỏi Git/artifact/logs/cache theo quy trình, nhận thức rằng backup/history có thể giữ bản cũ.
6. Xác minh workload mới hoạt động và các client dùng secret cũ không còn được phép.

Không tự xóa toàn bộ logs và evidence khi điều tra; phải bảo toàn thông tin cần thiết theo chính sách incident response. Đặc biệt nếu private key/token nằm trong public Git history hoặc image đã được push, **xóa một dòng ở commit mới không đủ**; rotation và đánh giá phạm vi lộ là bắt buộc.

## 14. Chọn cơ chế theo môi trường và threat model

### 14.1. Bảng quyết định thực dụng

| Tình huống | Cách tiếp cận hợp lý | Điều phải bổ sung |
| --- | --- | --- |
| Lab/POC local, giá trị **giả** | Compose `secrets: file:` | Không commit file, cleanup theo scope |
| Dev có credentials thật nhưng quyền hẹp | File/variable do vault hoặc dev secret tooling cấp tạm | Quyền host, TTL, không lưu Git/logs |
| CI build private dependencies | BuildKit `RUN --mount=type=secret` | CI identity, no echo, kiểm tra image/cache |
| Một host production dùng Compose standalone | Secret manager/provisioner → file bảo vệ → Compose mount, hoặc runtime agent | Encryption at-rest nguồn, IAM, audit, rotation, reload |
| Docker Swarm services | Swarm secrets + policy/rotation | Manager security, autolock khi cần, audit và lifecycle |
| Nhiều cloud deployments | Provider secret manager, workload identity, short-lived secrets | TLS, IAM, HA, cross-account restrictions |
| GitOps cần review cấu hình nhạy cảm | Encrypted secrets với SOPS/KMS và decrypt an toàn | Key governance, recipient policy, secret scanner |
| Workload cần credentials động/TTL vài phút | Vault/cloud short-lived credentials, agent/SDK | Renew/revoke, availability, cache, retry/backoff |
| Yêu cầu compliance/audit nghiêm ngặt | Central manager có versioning và access audit | Separation of duties, tests về restore và rotation |

Không có bằng chứng rằng **mọi** production app bắt buộc dùng một vendor secret manager cụ thể. Với mức độ rủi ro thấp và mô hình nhỏ, encrypted host storage + IAM + secret provisioning nghiêm ngặt có thể phù hợp; với nhiều dịch vụ, nhiều môi trường và rotation thường xuyên, central manager/identity-based delivery có thể giảm rủi ro và chi phí thủ công. Quyết định dựa trên **threat model, quy mô, SLA, yêu cầu audit và khả năng vận hành**.

### 14.2. Tối thiểu quyền cho các vai trò

| Danh tính | Quyền hợp lý | Điều nên tránh |
| --- | --- | --- |
| Developer local | Đọc secret **dev/test** được cấp | Dùng production password trong laptop |
| CI build worker | Lấy temporary token cần cho build | Quyền đọc mọi secrets hoặc lưu token trong image |
| CI release/deploy | Đọc/cấp secrets chỉ cho môi trường release được phê duyệt | Dùng credential DB admin cho toàn pipeline |
| Runtime API | Đọc secret của riêng service, đúng action và TTL | Quyền list/read toàn bộ vault |
| Secret operator | Rotate/create theo tách nhiệm vụ/audit | Một token admin dùng mọi automation |
| Auditor | Đọc metadata/audit logs | Mặc định có quyền đọc plaintext secret |

Với rootful Docker Engine, người có quyền điều khiển Docker daemon có thể có quyền truy cập host rộng. Tách `secrets` theo Compose service **không thay thế** phân quyền Docker socket và phân vùng runner/host.

### 14.3. Checklist kiểm toán secret delivery

| Câu hỏi kiểm tra | Bằng chứng cần tìm |
| --- | --- |
| Secret được tạo ở đâu? | Secret manager/issuer hoặc host source có owner rõ ràng |
| Có mã hóa at-rest không? | Cấu hình storage/KMS, key ownership, backup encryption |
| Có mã hóa transit không? | TLS/mTLS settings, endpoint identity, trust chain |
| Compose dùng `file`, `environment` hay `external`? | Effective Compose model được review có kiểm soát |
| Service nào được cấp? | `services.<name>.secrets`, `.Mounts`, application access tests |
| Non-root đọc được file? | Runtime UID/GID/ACL và kiểm tra không lộ plaintext |
| Secret có đi vào image không? | Dockerfile, `.dockerignore`, image artifacts/cache review |
| Ai có quyền rotate/revoke? | IAM/ACL và separation of duties |
| Các bản sao tạm được giữ bao lâu? | CI workspace, host, tmpfs, backup retention |
| Có log/audit đọc secret? | Provider audit policy, event monitoring |
| Ứng dụng có reload/renew không? | Kịch bản rotate thực tế, rolling rollout tests |
| Secret manager mất kết nối thì sao? | Startup/availability policy, bounded retry, alert |
| Có backup/restore khả dụng? | Diễn tập restore secret/keys mà không lộ plaintext |
| Có giới hạn Docker socket/host access? | Daemon permissions, runner isolation, no privileged |

**Một checklist được đánh dấu “PASS” chỉ khi có bằng chứng**, không phải vì YAML chứa `secrets:` hoặc một câu trả lời từ `docker compose config`. Việc kiểm chứng phải bao phủ cả **source → delivery → runtime → revoke/recovery**.

## 15. Bài tập vận dụng và tự đánh giá

### Bài tập A — Tìm khẳng định sai

Một developer khẳng định:

> “Chỉ cần chuyển password từ `environment:` sang `secrets: file:` thì Docker Compose đã mã hóa dữ liệu, quản lý khóa và tự xoay vòng khi password hết hạn.”

Hãy chỉ ra **ít nhất bốn điểm sai hoặc thiếu điều kiện**. Nêu khác biệt giữa:

- File được gắn read-only cho một service.
- Source file trên host có được mã hóa at-rest hay không.
- Ứng dụng có reload khi file đổi hay không.
- Password của backend/issuer có được rotate hay không.
- Có audit ai đọc/decrypt secret ở server hay không.

**Đáp án định hướng:** Compose local hỗ trợ delivery file và service grant; encryption/rotation/revoke/audit cần cơ chế khác hoặc quy trình vận hành bổ sung.

### Bài tập B — Service nào được cấp quyền?

Cho Compose:

```yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    secrets: [billing_key]

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]

secrets:
  billing_key:
    file: ./secrets/billing_key.txt
```

Trả lời:

1. `api` nhìn thấy secret tại path nào theo mặc định trên Linux container?
2. `worker` có tự thấy secret này qua Compose secret mount không?
3. File source host có bị Docker Compose mã hóa khi chạy không?
4. `docker compose down` có xóa file source trên host và revoke credential backend không?
5. Nếu cả hai services cùng mount `/host/secrets` bằng một bind mount khác, kết luận least privilege cần thay đổi thế nào?

### Bài tập C — Secret dùng từ environment

```yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - service_token

secrets:
  service_token:
    environment: SERVICE_TOKEN
```

Hãy giải thích:

- `SERVICE_TOKEN` phải được cấp ở đâu khi Compose chạy?
- Docker Compose local tạo đường dẫn runtime mặc định nào?
- Vì sao vẫn cần kiểm soát CI runner/shell/secret provider?
- Tại sao không được mặc định cùng cấu hình chạy nguyên văn với `docker stack deploy`?
- Nếu image chỉ đọc environment `SERVICE_TOKEN` mà không đọc file, chuyện gì sẽ xảy ra?

### Bài tập D — UID/GID và `file:` trên Compose local

Một ứng dụng chạy `USER 10001:10001`. File host `./secrets/key.pem` thuộc UID 0, mode `0600`. Compose:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    secrets:
      - source: key
        target: key.pem
        uid: "10001"
        gid: "10001"
        mode: 0o400

secrets:
  key:
    file: ./secrets/key.pem
```

Ứng dụng gặp `Permission denied`. Hãy giải thích vì sao đặt `uid`, `gid`, `mode` trong YAML **không đảm bảo quyền thực tế** đối với file-based local Compose secret. Đề xuất cách kiểm tra UID/ACL/source permissions và lựa chọn delivery mechanism khác khi cần. Vì sao không nên dùng `chmod 777` hoặc ép `user: root` cho production?

### Bài tập E — Build secret bị nhầm với runtime secret

Một team cần token để pull private packages lúc build và DB password lúc runtime:

```yaml
services:
  api:
    build:
      context: .
      secrets:
        - package_token
    secrets:
      - db_password

secrets:
  package_token:
    environment: PACKAGE_TOKEN
  db_password:
    file: ./secrets/db_password.txt
```

Hãy mô tả rõ consumer, thời điểm và file path của từng secret. Viết một `RUN --mount=type=secret,id=package_token,required=true` minh họa không log giá trị. Nếu image dùng `COPY . /app`, cần thêm biện pháp gì để không vô tình đưa file `db_password.txt` vào image?

### Bài tập F — So sánh Compose standalone, Swarm và Vault

Điền bảng so sánh:

| Câu hỏi | Compose local file secret | Docker Swarm secret | Vault/cloud secret manager |
| --- | --- | --- | --- |
| Secret nằm ở đâu khi chưa chạy app? | ? | ? | ? |
| Có encryption-at-rest do cơ chế tương ứng bảo đảm? | ? | ? | ? |
| Ai cấp quyền đọc? | ? | ? | ? |
| App đọc plaintext bằng cách nào? | ? | ? | ? |
| Khi rotate, client cần làm gì? | ? | ? | ? |
| Có cần IAM/audit/backup keys riêng không? | ? | ? | ? |

**Gợi ý:** Trong Swarm, encrypted Raft log là cơ chế cụ thể; secret manager có khả năng mã hóa nhưng còn phụ thuộc cấu hình IAM/KMS; Compose local chỉ gắn file nguồn theo Compose model.

### Bài tập G — Rotation không thành công

Sự cố: file `db_password.txt` đã thay bằng giá trị mới, container Compose đã recreate, nhưng ứng dụng không kết nối được database. Operator muốn tắt TLS hoặc in secret vào logs để debug.

Hãy đề xuất trình tự xác minh:

1. Source/file path/mount đọc được và đúng version ID chưa?
2. Backend database đã thật sự đổi password cho account đó chưa?
3. Ứng dụng có thực sự đọc file lúc startup không; có dùng `_FILE` convention không?
4. Có connection pool/long-lived sessions/cache đang giữ credential cũ không?
5. Network/DNS/TLS và quyền DB role có hoạt động không?
6. Có cần overlap window/rollback/revoke credential cũ theo quy trình không?

Vì sao **không** cần in plaintext password hoặc tắt TLS để trả lời các câu hỏi này?

### Bài tập H — Secret manager trong CI/CD

Một pipeline GitHub/GitLab/CI tương tự build image, push registry, sau đó deploy Compose lên VM. Secrets hiện được lưu trong một `.env` commit trên Git.

Hãy thiết kế lại:

- **Build secret** private package token được cấp khi build bằng BuildKit secret mount.
- **Registry credentials** chỉ đủ pull/push ở repository theo job; không thay DB password.
- **Runtime secret** DB/API được cấp từ secret manager qua deployment identity, không ghi plaintext vào Git.
- File tạm trên VM được bảo vệ, có quy trình cleanup/rotation; hoặc app agent lấy trực tiếp từ secret manager bằng workload identity.
- CI logs, Docker images, build cache và audit trail không lưu plaintext.
- Cơ chế thu hồi/đổi phiên bản credential nếu runner hay VM bị xâm nhập.

Phân biệt các bước cần kiểm soát **encryption at rest**, **TLS in transit** và **least privilege at runtime**.

### Bài tập I — Không nhầm `external: true` với Vault integration

```yaml
secrets:
  db_password:
    external: true
    name: corporate_database_secret
```

Một operator nói: “Chỉ cần thêm đoạn này là Compose tự gọi Azure Key Vault/Vault để lấy secret.” Hãy giải thích những yếu tố còn thiếu: backend/platform compatible, secret object hoặc plugin, workload identity, API authentication, decryption authority, secret lifecycle và một service thực sự được cấp grant.

### Bài tập J — Điều tra sự cố lộ bí mật

Đội phát hiện private API token đã bị ghi vào Docker image layer và CI logs, nhưng Compose cũng đã khai báo `secrets: file:`. Hãy phân tích vì sao Compose secrets **không thể sửa sự cố đã xảy ra ở build stage**, và đưa ra kế hoạch:

1. Revoke token bị lộ và ngăn pipeline tiếp tục phát hành artifact.
2. Xác định image tags/digests, registry visibility, cache/logs/backup có chứa secret.
3. Rebuild image sạch với `.dockerignore` và BuildKit secrets.
4. Phát hành credential mới giới hạn scope/TTL; cập nhật runtime delivery.
5. Kiểm chứng, audit và theo dõi lạm dụng.

Không xóa dấu vết điều tra hoặc ngụ ý chỉ sửa Compose YAML là đã loại được token khỏi image registry.

### Tiêu chí tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Nhận diện secret | Phân biệt secret và non-sensitive config |
| Hiểu Compose syntax | Viết top-level `secrets` và service grant |
| Đọc đúng path | Biết `/run/secrets/<name>` và `target` long syntax |
| Hiểu file source | Biết read-only bind mount khác encryption at rest |
| Hiểu quyền | Nhận biết giới hạn `uid/gid/mode` cho `file:` trong Compose local |
| Hiểu Swarm | Phân biệt encrypted Raft/mTLS/in-memory mount trên Linux |
| Hiểu external manager | Giải thích IAM/KMS/TTL/audit/rotation và bootstrap identity |
| Phân biệt build/runtime | Không đưa credential vào `ARG`/`ENV`/image layers |
| Thực hành an toàn | Không log plaintext, không commit files, chỉ dùng demo values |
| Biết rotation | Tạo, cấp, cập nhật backend, verify, revoke, audit |
| Biết xử lý lỗi | Xem config/mount/permission/version mà không in secret |
| Biết chọn công nghệ | Đưa ra phương án có căn cứ theo threat model |

## 16. Kết luận

**Docker Compose secrets** giúp khai báo nguồn và giới hạn **service nào được cấp file bí mật**, thường ở `/run/secrets/<name>` trên Linux containers. Đối với **Compose standalone/local**, file-based secrets được cung cấp qua read-only bind mounts; **không có bảo đảm rằng host source file được tự động mã hóa at rest**. `readonly`, `uid`, `gid`, `mode` và một đường dẫn tên “secrets” không thay thế encryption, key management hay audit.

**Docker Swarm secrets** là một cơ chế khác với encrypted Raft log, mTLS và in-memory secret mounts cho Linux tasks. **Secret managers bên ngoài** có thể bổ sung mã hóa, IAM, versioning, short-lived credentials, rotation và audit, nhưng vẫn cần tích hợp có chủ đích để chuyển plaintext tới workload hoặc để ứng dụng dùng workload identity đọc trực tiếp. **BuildKit secret mounts** lại dành cho bước build và không tự trở thành runtime secrets.

Khi thiết kế hệ thống Docker tin cậy, hãy bắt đầu bằng **threat model và vòng đời secret**: nguồn sinh → lưu trữ được bảo vệ → cấp cho đúng service/identity → dùng an toàn → rotation/revoke → audit/backup/recovery. Kiểm tra thực tế không chỉ qua `docker compose config` mà còn qua file/mount permissions, image/build artifacts, network identity và khả năng ứng dụng phục hồi sau credential rotation.

## Tài liệu tham khảo

- [Docker Docs — Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): cách cấp secrets từ `file`/`environment`, `/run/secrets`, giới hạn Linux, runtime và build-time.
- [Docker Docs — Compose file: secrets (top-level)](https://docs.docker.com/reference/compose-file/secrets/): nguồn file/environment/external, quản lý tên và phạm vi truy cập.
- [Docker Docs — Compose services: secrets](https://docs.docker.com/reference/compose-file/services/#secrets): short/long syntax, `source`, `target`, `uid`, `gid`, `mode` và giới hạn file-based mounts.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): phạm vi hỗ trợ secret mounts và lưu ý quyền với source `file:`.
- [Docker Docs — Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): Swarm encrypted Raft log, mTLS, in-memory task mounts, rotation và Windows differences.
- [Docker Docs — Lock your swarm](https://docs.docker.com/engine/swarm/swarm_manager_locking/): Swarm autolock, khóa giải mã và vận hành manager.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit `RUN --mount=type=secret`, credential scopes và tránh đưa secret vào image.
- [Docker Docs — Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `build.secrets` và phân biệt build-time với runtime.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ARG`, `ENV`, secret mounts và image build semantics.
- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/): cấu hình file không nhạy cảm khác với secret.
- [Docker Docs — Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): environment, env_file và phạm vi dữ liệu.
- [Docker Docs — Docker object labels](https://docs.docker.com/engine/manage-resources/labels/): metadata/runtime inspection cần được kiểm soát.
- [HashiCorp Vault documentation](https://developer.hashicorp.com/vault/docs): các khái niệm auth methods, policies, secrets engines, leases và audit.
- [AWS Secrets Manager User Guide](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html): secret storage, IAM, versions và rotation.
- [Google Cloud Secret Manager documentation](https://cloud.google.com/secret-manager/docs/overview): quản lý secret versions, IAM và audit.
- [Azure Key Vault documentation](https://learn.microsoft.com/en-us/azure/key-vault/general/overview): keys, secrets, certificates và access policies.
- [SOPS project documentation](https://github.com/getsops/sops): quy trình mã hóa file cấu hình trước khi commit Git.
