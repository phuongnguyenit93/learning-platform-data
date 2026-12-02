# Từ image đã kiểm chứng đến cấu hình triển khai có thể lặp lại

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Sau khi một image đã được build, scan và xác minh, bước tiếp theo là triển khai nó bằng cấu hình có thể xem xét, lưu phiên bản, tái sử dụng giữa các môi trường và khôi phục khi release gặp lỗi.

Một deployment có thể lặp lại cần xác định rõ **artifact nào được chạy**, **cấu hình nào được áp dụng**, **secret lấy từ đâu**, **tài nguyên và quyền runtime ra sao**, cùng **cách kiểm tra và rollback**. Image đã kiểm chứng là đầu vào quan trọng, nhưng chưa đủ để bảo đảm hai lần triển khai có cùng hành vi. Cấu hình, platform, secret version, volume, network, runtime và trạng thái dữ liệu bên ngoài cũng ảnh hưởng kết quả.

Mục tiêu là tạo một release record có thể trả lời: phiên bản nào đang chạy, được build từ source nào, đã qua kiểm tra gì, dùng cấu hình nào, triển khai ở môi trường nào và có thể quay về bản trước bằng cách nào.

## 1. Phân biệt image, deployment configuration và runtime state

Một lần triển khai container có ba lớp thông tin khác nhau:

| Lớp | Nội dung | Ví dụ |
| --- | --- | --- |
| Image artifact | Nội dung bất biến được đóng gói | OCI manifest/index digest, filesystem layers, image config |
| Deployment configuration | Cách chạy artifact trong một môi trường | Compose file, Kubernetes manifest, ports, env, volumes, limits, probes |
| Runtime/external state | Trạng thái bên ngoài image và cấu hình | Secret value/version, database data, network, host kernel, runtime version |

Image chứa ứng dụng và dependency đã đóng gói. Deployment configuration chỉ định cách runtime tạo container từ image. Runtime/external state gồm những thứ có thể thay đổi độc lập như dữ liệu volume, secret được rotate, DNS, database schema và phiên bản kernel.

~~~mermaid
flowchart TD
    S[Source revision + locked dependencies] --> B[Build pipeline]
    B --> I[Image artifact]
    I --> V[Verify digest, signature, SBOM, scan]
    V --> R[Approved release artifact]
    C[Versioned deployment configuration] --> D[Deployment]
    R --> D
    X[Secrets, volumes, networks, runtime] --> D
    D --> O[Running workload]
    O --> M[Health, logs, metrics, deployment record]
~~~

Không nên gộp ba lớp thành một khái niệm “image version”. Cùng một image digest có thể chạy ở staging và production với cấu hình, secret và tài nguyên khác nhau. Ngược lại, cùng một Compose file có thể triển khai image digest khác nếu file được cập nhật.

## 2. Bắt đầu từ image đã kiểm chứng

Trước khi triển khai, xác định chính xác image cần phát hành. Quy trình build nên tạo artifact có thể nhận diện và kiểm chứng độc lập.

Một release image thường cần:

- Repository và image name.
- Digest của OCI manifest hoặc image index.
- Platform được hỗ trợ như linux/amd64 và linux/arm64.
- Source revision hoặc commit.
- Build pipeline/run ID và builder identity.
- SBOM gắn với đúng digest.
- Kết quả vulnerability scan và policy evaluation.
- Signature và provenance/attestation nếu pipeline sử dụng.
- Thời điểm build và thời điểm xác minh.

### Tag và digest có vai trò khác nhau

Tag như orders-api:2.4.0 giúp con người đọc và tìm image, nhưng có thể được cập nhật để trỏ tới nội dung khác. Digest như orders-api@sha256:... định danh nội dung manifest hoặc index.

Triển khai production nên tham chiếu digest đã được phê duyệt:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Có thể giữ tag làm metadata để dễ đọc, nhưng runtime nên lấy đúng digest. Nếu tag bị push lại, deployment theo digest vẫn trỏ tới artifact đã xác minh.

Với image đa nền tảng, digest của image index có thể chứa manifest con cho nhiều platform. Runtime chọn manifest phù hợp với node. Release record nên ghi cả index digest và platform thực tế được kiểm thử/triển khai khi cần truy vết chi tiết.

### Kiểm tra image trên registry

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.4.0
~~~

Lệnh cho biết image index/manifest và các platform được publish. Sau khi xác định digest, kiểm tra lại theo digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

Thay IMAGE_DIGEST bằng giá trị thực. Không dùng chuỗi placeholder trong cấu hình triển khai.

### Xác minh chữ ký và nguồn phát hành

Nếu pipeline ký image bằng cosign key pair, verifier có thể kiểm tra chữ ký bằng public key đã được tin cậy:

~~~bash
cosign verify \
  --key cosign.pub \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

Nếu dùng keyless signing, policy cần xác minh identity của signer, issuer và điều kiện workflow thay vì chỉ chấp nhận bất kỳ chữ ký hợp lệ nào.

Có thể xác minh provenance attestation theo policy của tổ chức:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

Cú pháp và loại predicate phụ thuộc phiên bản công cụ, loại attestation và cách pipeline phát hành. Hãy dùng đúng verifier policy đã được thiết lập. Chữ ký hợp lệ chứng minh đối tượng được ký không bị thay đổi và signer phù hợp; nó không tự chứng minh mã nguồn không có lỗ hổng.

### Kiểm tra SBOM và lỗ hổng

SBOM cần trỏ tới đúng image digest. Có thể dùng scanner để tạo hoặc kiểm tra inventory:

~~~bash
syft registry.example.com/team/orders-api@sha256:IMAGE_DIGEST \
  -o cyclonedx-json \
  > orders-api.sbom.cdx.json

grype registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
~~~

Pipeline nên lưu SBOM, checksum, scanner version và kết quả policy cùng release record. Nếu image được rebuild, dù source revision không đổi, digest có thể thay đổi do base image hoặc dependency; cần tạo và kiểm tra SBOM mới.

## 3. Promote cùng một artifact qua các môi trường

Một nguyên tắc quan trọng của release là build một artifact rồi promote artifact đó qua dev, staging và production. Không nên build lại image riêng cho mỗi môi trường nếu mục tiêu là chứng minh artifact đã kiểm thử chính là artifact được phát hành.

~~~mermaid
flowchart LR
    A[Build once] --> B[Verify image digest]
    B --> C[Deploy to development]
    C --> D[Integration tests]
    D --> E[Promote same digest to staging]
    E --> F[Acceptance / load / security checks]
    F --> G[Approval]
    G --> H[Promote same digest to production]
~~~

Cấu hình có thể khác theo môi trường, nhưng image digest nên giữ nguyên trong cùng một release. Ví dụ:

| Môi trường | Image digest | Cấu hình khác nhau |
| --- | --- | --- |
| Development | Digest A | Debug logging, dữ liệu thử nghiệm, ít tài nguyên |
| Staging | Digest A | Gần production, endpoint kiểm thử, dữ liệu đã ẩn danh |
| Production | Digest A | Secret production, resource limits, logging và policy production |

Nếu cần build lại vì phát hiện lỗi hoặc thay đổi dependency, đó là artifact mới. Phải tạo digest mới, scan/verify lại và chạy lại các bước kiểm thử cần thiết trước khi promote.

### Không promote bằng tag có thể thay đổi

Một pipeline dùng tag latest hoặc stable ở mọi môi trường có thể vô tình triển khai nội dung khác nhau nếu tag bị cập nhật giữa các lần pull. Thay vào đó, pipeline cần lưu digest sau khi push và truyền digest đó qua các stage.

Ví dụ metadata trong pipeline:

~~~text
IMAGE_REPOSITORY=registry.example.com/team/orders-api
IMAGE_TAG=2.4.0
IMAGE_DIGEST=sha256:<digest-thuc>
SOURCE_REVISION=<commit-sha>
PLATFORM=linux/amd64
~~~

Các giá trị trong ngoặc nhọn là placeholder. Release automation cần lấy chúng từ output build/push và registry, không tự suy ra từ tag.

## 4. Quản lý deployment configuration dưới dạng mã

Deployment configuration nên được lưu trong version control, được review và gắn với release. Cấu hình có thể gồm:

- Image digest và platform.
- Environment variables không nhạy cảm.
- Tham chiếu tới secrets.
- Port, network và service discovery.
- Volume và mount options.
- CPU, memory và PID limits.
- User, capabilities, read-only root filesystem và security options.
- Healthcheck, dependency và restart behavior.
- Logging, labels và metadata.
- Migration/initialization job nếu có.

Cấu hình dưới dạng mã giúp biết ai thay đổi, thay đổi khi nào, lý do và cách quay lại phiên bản trước. Không chỉnh sửa trực tiếp cấu hình production mà không ghi lại vào nguồn quản lý chính thức; thay đổi thủ công tạo configuration drift và làm lần triển khai tiếp theo khó tái lập.

### Tách cấu hình chung và cấu hình theo môi trường

Có thể duy trì một cấu hình nền cùng các giá trị riêng theo môi trường. Ví dụ:

~~~text
deploy/
├── compose.yaml
├── config/
│   ├── app-defaults.yaml
│   ├── app-staging.yaml
│   └── app-production.yaml
└── environments/
    ├── staging.env.example
    └── production.env.example
~~~

Cấu hình không nhạy cảm có thể được lưu trong repository. File ví dụ chỉ chứa tên biến và giá trị giả lập; không commit secret thật. Cần quy định rõ file nào là nguồn chuẩn và cách merge/override để tránh hai môi trường vô tình nhận cấu hình khác nhau ngoài dự kiến.

## 5. Phân biệt .env, env_file và secrets

Docker Compose có một số cơ chế truyền cấu hình, nhưng chúng không có cùng mục đích:

| Cơ chế | Mục đích | Lưu ý |
| --- | --- | --- |
| .env cạnh Compose file | Nội suy biến trong Compose model | Không tự động có nghĩa mọi biến đều được truyền vào container |
| environment | Đặt biến môi trường cho process trong container | Giá trị có thể xuất hiện trong metadata/process inspection |
| env_file | Nạp tập biến môi trường vào service | Không phải kho secret; cần bảo vệ file và quyền truy cập |
| Compose secrets | Cấp secret dưới dạng file cho service được khai báo | Cần kiểm tra backend/implementation và nguồn secret |
| External secret manager | Quản lý, rotate và audit secret | Cần identity và quyền truy cập phù hợp |

Không đặt password, private key, token hoặc credential production vào Dockerfile, build argument, image layer hay file .env được commit. Build argument không phải cơ chế bảo vệ secret: dữ liệu có thể bị lưu trong build metadata/cache tùy cách dùng.

Ví dụ service đọc secret từ file được mount:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
    environment:
      APP_ENV: production
      DB_HOST: db
      DB_NAME: orders
      DB_USER: orders_app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là ví dụ Compose cho môi trường có file secret được quản lý ngoài repository. Không commit ./secrets/db_password.txt; trong production nên tích hợp secret manager hoặc cơ chế cấp secret phù hợp với nền tảng. Ứng dụng cần hỗ trợ đọc biến dạng DB_PASSWORD_FILE hoặc có logic đọc file secret.

### Secret rotation và repeatability

Secret value có thể thay đổi mà không cần rebuild image. Vì vậy, release record nên lưu secret reference/version hoặc secret manager version ID nếu được phép, không lưu giá trị secret.

Khi rotate secret:

1. Tạo secret version mới trong hệ thống quản lý.
2. Cấp quyền đọc cho workload identity.
3. Triển khai cấu hình tham chiếu version mới.
4. Kiểm tra kết nối tới dependency.
5. Thu hồi version cũ sau khi xác nhận không còn workload sử dụng.
6. Ghi lại thời điểm và kết quả rotation.

Không ghi secret vào log hoặc release record. Muốn tái lập môi trường cần biết secret version/reference và quy trình cấp quyền, không cần sao chép giá trị bí mật vào repository.

## 6. Ví dụ Compose cho cấu hình triển khai có thể lặp lại

Ví dụ sau minh họa một API và PostgreSQL. Image API được pin bằng digest; database data được giữ trong named volume; password được cấp qua secret file; root filesystem API chỉ đọc và các giới hạn runtime được khai báo rõ.

~~~yaml
services:
  db:
    image: postgres:16@sha256:POSTGRES_DIGEST
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_app -d orders"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
    stop_grace_period: 1m
    restart: unless-stopped

  api:
    image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
    platform: linux/amd64
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      APP_ENV: production
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: orders
      DB_USER: orders_app
      DB_PASSWORD_FILE: /run/secrets/db_password
      LOG_LEVEL: info
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    tmpfs:
      - /tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777
      - /run/app:rw,noexec,nosuid,nodev,size=16m,uid=10001,gid=10001,mode=0750
    volumes:
      - type: bind
        source: ./config/app-production.yaml
        target: /etc/orders/app.yaml
        read_only: true
    ports:
      - "127.0.0.1:8080:8080"
    cpus: 1.5
    mem_limit: 768m
    pids_limit: 256
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 15s
    restart: unless-stopped
    stop_grace_period: 30s

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Các giá trị POSTGRES_DIGEST và IMAGE_DIGEST là placeholder, phải thay bằng digest thực đã được kiểm chứng. Nếu muốn dùng image index đa nền tảng, pin index digest và bỏ platform cố định hoặc chọn platform theo môi trường. Trong ví dụ, platform được đặt rõ là linux/amd64 để minh họa một deployment có target cụ thể.

Cấu hình trên cũng có các giả định cần xác minh:

- PostgreSQL image hỗ trợ POSTGRES_PASSWORD_FILE.
- API hỗ trợ DB_PASSWORD_FILE và healthcheck command.
- API chạy được với UID/GID 10001 và root filesystem chỉ đọc.
- File cấu hình tồn tại và chỉ chứa thông tin không nhạy cảm.
- Compose implementation hỗ trợ các thuộc tính đã dùng.
- Secret file được tạo bên ngoài repository và có permission phù hợp.
- Volume PostgreSQL có quy trình backup/restore độc lập.

Không copy nguyên ví dụ vào production mà chưa thay digest, kiểm tra version Compose, kiểm thử healthcheck, quyền volume và quy trình secret.

## 7. Khóa các tham số có thể làm thay đổi kết quả triển khai

Để triển khai có thể lặp lại, cần kiểm soát các nguồn thay đổi:

### Image và dependency

- Pin image bằng digest.
- Pin base image trong Dockerfile bằng digest theo quy trình cập nhật.
- Dùng lockfile cho dependency ứng dụng.
- Pin version của build tool và scanner.
- Lưu source revision và build provenance.
- Xác định platform/architecture.
- Tránh tải package không khóa version trong bước startup.

### Deployment configuration

- Lưu Compose/Kubernetes manifests trong Git.
- Review thay đổi qua pull request hoặc quy trình phê duyệt.
- Dùng schema validation và config rendering trước deploy.
- Không tạo giá trị mặc định ngầm khác nhau giữa các môi trường.
- Ghi lại config revision/hash trong release record.

### Runtime và host

- Ghi nhận Docker Engine/containerd/runtime version.
- Ghi nhận OS, kernel và cgroup mode khi ảnh hưởng tới behavior.
- Kiểm soát platform của node.
- Ghi nhận policy security, network và storage class.
- Duy trì baseline host được hỗ trợ và cập nhật.

### External state

- Tham chiếu secret version.
- Ghi nhận database schema/migration version.
- Quản lý volume lifecycle và backup.
- Ghi nhận endpoint/dependency bên ngoài theo environment.
- Không coi dữ liệu persistent là một phần của image.

Không thể bảo đảm hai môi trường có runtime state giống hệt nhau chỉ bằng một Compose file. Mục tiêu thực tế là mọi khác biệt có chủ đích đều được khai báo, version hóa và có thể kiểm tra.

## 8. Kiểm tra cấu hình trước khi triển khai

Trước khi chạy workload, kiểm tra Compose model:

~~~bash
docker compose config --quiet
docker compose config --images
~~~

config --quiet xác thực cấu hình theo phiên bản Compose hỗ trợ; config --images liệt kê image reference. Nếu cần xem cấu hình đã nội suy, hãy kiểm tra đầu ra ở môi trường an toàn vì giá trị từ biến môi trường có thể chứa dữ liệu nhạy cảm. Không đẩy output có secret vào log CI.

Kiểm tra image đã được pull theo digest:

~~~bash
docker pull registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
docker image inspect registry.example.com/team/orders-api@sha256:IMAGE_DIGEST \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'
~~~

Cần xác nhận image reference đúng, platform phù hợp và digest khớp release record. Sau đó mới triển khai:

~~~bash
docker compose pull
docker compose up -d --wait --wait-timeout 120
docker compose ps
~~~

--wait yêu cầu phiên bản Compose hỗ trợ và cần healthcheck phù hợp nếu muốn chờ trạng thái healthy. Nếu môi trường chưa hỗ trợ, dùng bước kiểm tra trạng thái và health riêng trong pipeline.

### Kiểm tra runtime sau deploy

~~~bash
docker compose ps
docker compose logs --tail=200 api
docker inspect orders-api --format '{{.Config.Image}}'
docker inspect orders-api --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}'
docker inspect orders-api --format '{{.HostConfig.ReadonlyRootfs}}'
~~~

Tên container thực tế phụ thuộc project/service/container index. Có thể dùng docker compose ps -q api để lấy container ID rồi inspect đúng ID. Kiểm tra image digest, user, mounts, ports, limits và security options theo release config.

## 9. Healthcheck, readiness và khả năng phục hồi

Một deployment có thể lặp lại cần xác định điều kiện service sẵn sàng. Container ở trạng thái running chưa chắc đã nhận request được.

- **Startup order:** service nào được start trước.
- **Health:** probe do runtime thực hiện có thành công không.
- **Readiness:** ứng dụng có thể nhận loại request cần thiết không.
- **Liveness:** process có còn hoạt động hay cần phục hồi theo cơ chế nền tảng.

Compose depends_on dạng ngắn chỉ biểu diễn thứ tự khởi động. Dạng dài có thể chờ service_healthy hoặc service_completed_successfully. Healthcheck phải kiểm tra điều kiện có ý nghĩa với client. Ứng dụng vẫn cần retry/reconnect vì dependency có thể mất kết nối sau startup.

Ví dụ API healthcheck:

~~~yaml
healthcheck:
  test: ["CMD", "/app/healthcheck"]
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 15s
~~~

Probe phải có trong image và chạy được dưới user, filesystem và network namespace của container. Không giả định curl hoặc wget có sẵn trong image tối giản.

Với migration, dùng job riêng và chỉ khởi động API sau khi job kết thúc thành công. Migration cần tương thích trong giai đoạn rollout/rollback; tránh migration phá vỡ schema mà bản ứng dụng trước vẫn cần.

## 10. Quản lý volume và dữ liệu qua các lần triển khai

Image và container có thể được thay thế, còn dữ liệu cần giữ phải có vòng đời độc lập.

| Dữ liệu | Nơi lưu phù hợp | Kiểm soát cần có |
| --- | --- | --- |
| Database | Named volume hoặc storage chuyên dụng | Backup, restore, snapshot consistency, retention |
| Upload | Volume hoặc object storage | Access control, lifecycle và backup |
| Cache | tmpfs hoặc cache volume | Có thể tái tạo, giới hạn dung lượng |
| Runtime socket/PID | tmpfs | Xóa theo vòng đời process |
| Log | stdout/stderr và logging backend | Retention, rotation, access control |
| Config | Version-controlled file/config object | Review, checksum/revision, read-only |
| Secret | Secret manager hoặc secret mount | Rotation, access policy, audit |

Không dùng docker compose down -v trong quy trình triển khai thông thường nếu muốn giữ named volumes; tùy chọn -v xóa volume được Compose quản lý và có thể làm mất dữ liệu. Việc xóa volume cần quy trình riêng, backup và phê duyệt phù hợp.

Trước khi nâng cấp database image hoặc schema, xác nhận tương thích dữ liệu và backup có thể restore. Rollback image không tự rollback database schema hoặc dữ liệu đã thay đổi.

## 11. Quy trình release từ build tới production

Một pipeline release có thể chia thành các gate:

~~~mermaid
flowchart TD
    A[Commit source] --> B[Build image]
    B --> C[Push và lấy digest]
    C --> D[Generate SBOM + provenance]
    D --> E[Scan và verify signature]
    E --> F{Policy pass?}
    F -->|Không| X[Block release và xử lý finding]
    F -->|Có| G[Render/validate deployment config]
    G --> H[Deploy development]
    H --> I[Smoke và integration tests]
    I --> J[Promote cùng digest tới staging]
    J --> K[Acceptance / load / security checks]
    K --> L{Approval}
    L -->|Không| X
    L -->|Có| M[Deploy production]
    M --> N[Health, metrics, logs và release record]
    N --> O[Close release hoặc rollback]
~~~

Các gate nên có đầu vào và đầu ra rõ ràng:

| Gate | Kiểm tra | Bằng chứng lưu lại |
| --- | --- | --- |
| Build | Build thành công từ source revision đã khóa | Build ID, commit, builder, artifact digest |
| Inventory | SBOM đúng final image và platform | SBOM, checksum, scanner version |
| Security | Signature/provenance và vulnerability policy | Verification result, findings, exception |
| Config | Manifest hợp lệ, image digest đúng, secret reference có sẵn | Config revision, validation output |
| Development | Container start, health và chức năng cơ bản | Test report, logs |
| Staging | Tích hợp, tải, migration và acceptance | Test report, migration version |
| Production | Deployment, health, metrics và smoke test | Deployment ID, digest, config revision |
| Close | Xác nhận release ổn định hoặc rollback hoàn tất | Release status và incident/change reference |

Không nên bỏ qua gate chỉ vì một tag “đã từng chạy được”. Mỗi lần release cần kiểm chứng artifact và cấu hình cụ thể sẽ triển khai.

## 12. Triển khai có kiểm soát với Docker Compose

Compose phù hợp cho môi trường đơn host hoặc workflow cần điều phối nhóm container trên một Docker Engine. Một quy trình triển khai cơ bản:

1. Checkout đúng commit chứa deployment configuration.
2. Nạp biến không nhạy cảm và cấp secret theo cơ chế đã chọn.
3. Kiểm tra digest và xác minh image.
4. Validate Compose model.
5. Pull image theo digest.
6. Chạy migration/initialization nếu release yêu cầu.
7. Cập nhật service.
8. Chờ health và chạy smoke test.
9. Lưu release record.
10. Theo dõi logs, metrics và resource usage.

Lệnh triển khai:

~~~bash
docker compose config --quiet
docker compose pull
docker compose up -d --wait --wait-timeout 120
docker compose ps
~~~

Compose không cung cấp rolling update đa node như một orchestrator cluster. Khi up thay đổi service, container có thể bị recreate và gây gián đoạn tùy topology. Với yêu cầu zero-downtime hoặc rollout nhiều replica trên nhiều node, cần nền tảng orchestration có cơ chế rollout phù hợp hoặc kiến trúc reverse proxy/blue-green được thiết kế riêng.

## 13. Rolling update, blue-green và canary

Với hệ thống cần giảm gián đoạn, có thể chọn chiến lược rollout theo khả năng nền tảng:

- **Rolling update:** thay từng replica theo batch, duy trì số instance phục vụ trong quá trình cập nhật.
- **Blue-green:** triển khai phiên bản mới ở môi trường song song, kiểm tra rồi chuyển traffic.
- **Canary:** chuyển một phần traffic tới phiên bản mới, theo dõi metrics trước khi tăng tỷ lệ.
- **Recreate:** dừng phiên bản cũ rồi tạo phiên bản mới; đơn giản nhưng có thể gây downtime.

Khi triển khai container, cần giữ image digest và config revision cho từng replica/release. Health/readiness phải đủ tin cậy để không đưa instance chưa sẵn sàng vào traffic.

Không phải mọi nền tảng đều hỗ trợ mọi chiến lược. Docker Compose đơn host thường cần thiết kế thêm proxy hoặc quy trình blue-green; Kubernetes Deployment hỗ trợ rolling update qua strategy, maxSurge và maxUnavailable.

Ví dụ Kubernetes Deployment dùng image digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:IMAGE_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
~~~

Ví dụ minh họa cấu trúc rollout. Production cần thêm securityContext, secret/config references, startupProbe nếu ứng dụng khởi động lâu, topology constraints và policy phù hợp. Readiness probe kiểm soát việc nhận traffic; liveness probe kiểm tra process cần được phục hồi hay không.

## 14. Rollback phải khôi phục cả image và cấu hình

Rollback không chỉ là đổi tag về bản trước. Một release có thể thay đổi image, config, secret reference, database schema, network hoặc volume. Cần lưu đủ dữ liệu để quay về trạng thái vận hành trước đó.

Release record nên giữ:

- Image digest cũ và mới.
- Deployment config revision cũ và mới.
- Secret reference/version, không lưu secret value.
- Database migration/schema version.
- Volume/snapshot/backup reference khi thay đổi dữ liệu.
- Platform và runtime version.
- Thời điểm deploy và kết quả health/smoke test.
- Người hoặc workflow phê duyệt.
- Lý do rollback và release được khôi phục.

### Quy trình rollback

1. Xác định phiên bản đang lỗi và phạm vi ảnh hưởng.
2. Chọn release record trước đó đã được xác minh.
3. Khôi phục image digest và config revision tương ứng.
4. Kiểm tra secret reference còn hợp lệ.
5. Xác minh database schema tương thích với ứng dụng cũ.
6. Triển khai lại và chờ readiness/health.
7. Chạy smoke test và kiểm tra metrics.
8. Ghi nhận kết quả, nguyên nhân và hành động tiếp theo.

Nếu migration đã thay đổi schema theo hướng không tương thích ngược, rollback image có thể làm ứng dụng cũ lỗi. Vì vậy, migration nên ưu tiên mô hình expand-and-contract: thêm cấu trúc tương thích, triển khai code mới, chuyển dữ liệu, rồi chỉ xóa cấu trúc cũ sau khi không còn phiên bản cũ cần dùng.

Không tự động restore volume hoặc database snapshot chỉ vì deployment mới thất bại. Restore dữ liệu có thể làm mất giao dịch phát sinh sau snapshot; cần quyết định theo RPO/RTO và quy trình phục hồi dữ liệu.

## 15. Quản lý configuration drift

Configuration drift xảy ra khi cấu hình runtime khác với cấu hình được quản lý trong repository/release record. Ví dụ operator sửa environment variable trực tiếp, thay port, đổi resource limit hoặc pull tag mới mà không cập nhật deployment source.

Hậu quả:

- Không thể tái tạo deployment từ Git.
- Staging và production có khác biệt không được ghi nhận.
- Rollback không khôi phục được trạng thái thật.
- Điều tra sự cố thiếu bằng chứng cấu hình.
- Lần deploy kế tiếp có thể ghi đè thay đổi thủ công.

Biện pháp:

- Chỉ định một nguồn cấu hình chuẩn.
- Review mọi thay đổi bằng version control.
- Ghi config commit/hash vào release record.
- Định kỳ so sánh desired state với runtime state.
- Hạn chế quyền sửa trực tiếp trên host/cluster.
- Nếu có emergency change, cập nhật lại nguồn chuẩn ngay sau khi xử lý.
- Không lưu output chứa secret vào log audit công khai.

Với Docker Compose, có thể lưu commit của Compose file và kiểm tra docker inspect để so sánh image, environment, mounts, ports và resource settings. Với Kubernetes, theo dõi manifest/GitOps state và trạng thái resource thực tế.

## 16. Release record: bằng chứng để tái lập deployment

Một release record có thể được lưu dưới dạng metadata không chứa secret:

~~~yaml
release:
  application: orders-api
  release_version: "2.4.0"
  source_revision: "abc123def456"
  image:
    reference: registry.example.com/team/orders-api
    digest: "sha256:IMAGE_DIGEST"
    platform: linux/amd64
  verification:
    signature: verified
    provenance: verified
    sbom: "orders-api-2.4.0.cdx.json"
    vulnerability_policy: passed
  deployment:
    environment: production
    config_revision: "deploy-config-789"
    runtime: docker-engine
    deployed_at: "2026-12-01T10:30:00Z"
    secret_references:
      - "orders-db-password:version-12"
    migration_version: "20261201_03"
  rollback:
    previous_image_digest: "sha256:PREVIOUS_DIGEST"
    previous_config_revision: "deploy-config-742"
~~~

Các digest, revision và timestamp ở trên là ví dụ. Pipeline cần điền giá trị thực. Release record không chứa password, token hay private key; nó chỉ tham chiếu tới secret version trong hệ thống quản lý.

Record này cho phép trả lời:

- Source commit nào tạo image?
- Image digest nào đã được scan và ký?
- SBOM nào mô tả artifact?
- Config revision nào được dùng?
- Secret version nào được tham chiếu?
- Migration nào đã chạy?
- Deployment được thực hiện lúc nào và bởi workflow nào?
- Có thể khôi phục image/config nào?

## 17. Tự động hóa triển khai mà vẫn kiểm soát được

Pipeline có thể tự động hóa các bước lặp lại, nhưng mỗi bước cần có điều kiện thành công rõ ràng:

~~~text
1. Resolve source revision
2. Build image with locked inputs
3. Push image and capture digest
4. Generate SBOM and provenance
5. Scan and evaluate policy
6. Verify signature/attestation
7. Render and validate deployment config
8. Deploy to development
9. Run smoke/integration tests
10. Promote the same digest
11. Deploy to staging and collect approval
12. Deploy to production
13. Verify health and business smoke tests
14. Store release record
15. Monitor and close or rollback
~~~

Không nên để pipeline tiếp tục khi digest chưa được xác định, signature verification thất bại, image không có platform cần thiết hoặc cấu hình không hợp lệ. Exception phải có người chịu trách nhiệm, lý do, phạm vi và thời hạn.

Pipeline cần xử lý an toàn retry. Ví dụ lệnh deploy bị timeout không có nghĩa deployment chưa xảy ra; trước khi chạy lại, hãy kiểm tra runtime state để tránh tạo thay đổi trùng hoặc migration chạy lặp.

## 18. Kiểm tra sau triển khai

Sau khi deploy, xác nhận cả artifact lẫn behavior:

### Artifact identity

- Container đang chạy đúng image digest đã phê duyệt.
- Platform thực tế khớp platform được kiểm thử.
- Image signature/provenance verification đã qua.
- SBOM và scan result thuộc đúng digest.

### Runtime configuration

- User, capabilities và security options đúng.
- Root filesystem và mount đúng chế độ.
- Ports, networks và service discovery đúng.
- Resource limits và restart policy đúng.
- Secret reference được mount và process đọc được.
- Volume được gắn đúng, dữ liệu còn nguyên.

### Application behavior

- Health/readiness đạt.
- Smoke test nghiệp vụ thành công.
- Logs không có lỗi startup/migration.
- Latency, error rate và resource usage trong ngưỡng.
- Dependency bên ngoài kết nối được.
- Không có replica cũ hoặc digest không mong muốn còn phục vụ traffic.

Có thể dùng release gate theo thời gian quan sát sau deploy. Nếu error rate, latency hoặc crash loop vượt ngưỡng, dừng rollout và kích hoạt quy trình rollback/incident.

## 19. Các lỗi thường gặp khi cố gắng tái lập deployment

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Hai môi trường chạy code khác nhau | Dùng tag mutable hoặc build lại riêng từng môi trường | Promote cùng digest |
| Deploy không tái lập được | Config thay đổi ngoài Git | Khôi phục nguồn chuẩn và ghi config revision |
| Container thiếu secret | Secret reference/version chưa được cấp | Kiểm tra identity, permission và secret mount |
| API khởi động trước database | Chỉ dựa vào thứ tự start | Healthcheck, dependency condition và retry |
| App ghi lỗi sau khi bật read-only | Chưa cấp writable path cần thiết | Xác định path và cấp tmpfs/volume nhỏ nhất |
| Dữ liệu mất sau recreate | Ghi vào writable layer hoặc tmpfs | Chuyển dữ liệu lâu dài sang volume/storage |
| Rollback image nhưng app vẫn lỗi | Schema/config đã thay đổi không tương thích | Thiết kế migration tương thích ngược và rollback plan |
| Digest không khớp release record | Registry copy/rebuild hoặc lấy nhầm artifact | Xác minh manifest digest và platform |
| Signature verification thất bại | Sai key/identity, subject digest hoặc attestation | Dừng release và kiểm tra signer/subject policy |
| Scan result không khớp image | SBOM/scan gắn với tag hoặc digest khác | Scan và gắn lại theo digest chính xác |
| Compose config lộ secret trong CI log | Ghi output đã nội suy ra log | Không dump cấu hình có secret; dùng secret manager |
| Deploy command timeout | Client mất kết nối trong khi runtime đã thay đổi | Kiểm tra trạng thái thực tế trước khi retry |

## 20. Checklist trước, trong và sau release

| Giai đoạn | Câu hỏi cần xác nhận |
| --- | --- |
| Trước release | Source revision, build inputs và image digest đã được ghi nhận chưa? |
| Trước release | Signature, provenance, SBOM và vulnerability policy đã được xác minh chưa? |
| Trước release | Digest có platform phù hợp với môi trường đích không? |
| Trước release | Deployment config đã review, version hóa và validate chưa? |
| Trước release | Secret reference và quyền truy cập đã sẵn sàng chưa? |
| Trước release | Volume, backup và migration plan đã rõ chưa? |
| Trong release | Có promote cùng digest qua các môi trường không? |
| Trong release | Health/readiness và smoke test có đạt không? |
| Trong release | Migration có tương thích với rollout/rollback không? |
| Trong release | Runtime đang dùng đúng config revision không? |
| Sau release | Release record đã lưu đầy đủ chưa? |
| Sau release | Metrics/logs có nằm trong ngưỡng không? |
| Sau release | Có phát hiện config drift hoặc image digest ngoài dự kiến không? |
| Rollback | Image, config, secret reference và schema có thể quay lại tương thích không? |

## Những ngộ nhận thường gặp

**“Image đã scan thì có thể triển khai ở mọi nơi.”** Image còn phải phù hợp OS/architecture, được xác minh nguồn phát hành và chạy với cấu hình, secret, volume cùng runtime phù hợp.

**“Dùng cùng tag là dùng cùng image.”** Tag có thể thay đổi. Dùng digest để nhận diện artifact bất biến.

**“Cùng image digest nghĩa là deployment giống hệt.”** Config, secret version, volume, network, host kernel và runtime vẫn có thể khác.

**“Mỗi môi trường nên build image riêng.”** Việc build lại làm mất bằng chứng rằng artifact đã kiểm thử chính là artifact production. Hãy build một lần rồi promote cùng digest; chỉ tạo artifact mới khi có thay đổi cần thiết.

**“Có release record thì không cần rollback test.”** Record chỉ mô tả trạng thái và đường quay lại. Cần kiểm tra image cũ, config, secret access và schema thực sự tương thích.

**“Rollback container sẽ khôi phục dữ liệu.”** Container rollback không tự khôi phục volume hoặc database. Dữ liệu cần backup/restore plan riêng.

**“Compose up thành công nghĩa release đã an toàn.”** Cần kiểm tra health, smoke test, logs, metrics, digest và cấu hình runtime sau deploy.

**“Secret version nên được ghi cùng giá trị vào release record.”** Chỉ lưu reference/version và metadata cần thiết; không đưa secret value vào record hoặc Git.

## Kết luận

Triển khai có thể lặp lại bắt đầu từ image đã được nhận diện bằng digest, xác minh chữ ký/provenance, gắn SBOM và vượt qua policy bảo mật. Artifact đó được promote qua các môi trường cùng một digest, trong khi deployment configuration được lưu phiên bản và review riêng. Secret, volume, resource limits, healthcheck, user và security options phải được khai báo rõ để runtime tạo workload theo cách có thể kiểm tra.

Mỗi release cần lưu image digest, source revision, config revision, secret references, migration version, kết quả verification và thông tin deployment. Sau khi triển khai, xác nhận artifact thực tế, readiness, smoke test và metrics. Khi có lỗi, rollback phải khôi phục cả image lẫn cấu hình tương thích, đồng thời đánh giá schema và dữ liệu persistent. Kết hợp artifact bất biến, configuration-as-code, secret management, release gates và release record giúp nhóm vận hành tái tạo deployment, điều tra thay đổi và cập nhật ứng dụng an toàn hơn.
