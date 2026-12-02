# Nâng cấp Compose CLI và kiểm tra thay đổi tính năng trước khi áp dụng

## Mục tiêu và bối cảnh

Trong chương **Bảo trì và nâng cấp** của module **DEVOPS_DOCKER_COMPOSE**, Docker Compose là công cụ để khai báo và vận hành nhiều container cùng nhau: API, database/cache, network, named volume, cấu hình môi trường, secrets, dependency, healthcheck và các thao tác tạo/dừng/nâng cấp stack. Khi ứng dụng đã chạy ổn định, thay đổi phiên bản **Compose CLI** cũng là một thay đổi hạ tầng cần kiểm soát, ngay cả khi không đổi một dòng trong `compose.yaml`.

Các sự cố có thể gặp sau khi cập nhật công cụ:

- Một khóa Compose mới được hỗ trợ ở máy phát triển nhưng **runner CI cũ** không nhận ra, hoặc ngược lại.
- Hai bản CLI ghép `-f compose.yaml -f compose.prod.yaml` cho model khác kỳ vọng; một host port cũ vẫn được publish vì sequence `ports` bị **append**.
- Container bị recreate không cần thiết khi `up` do thay đổi cách chuẩn hóa hoặc phát hiện sai khác config; một restart có thể làm gián đoạn API.
- Script CI parse output dạng bảng/tiến trình rồi hỏng khi format thay đổi.
- Cập nhật Docker Desktop làm đổi cả Compose, Docker CLI/Engine hoặc Buildx, nên không thể đổ mọi lỗi cho Compose.
- Một tính năng trong Compose Specification có thể được tài liệu hiện hành mô tả nhưng **CLI cụ thể** vẫn chưa hỗ trợ.
- Thay đổi image tag/digest, environment, volumes, secrets hoặc project name bị lẫn với việc nâng cấp CLI, khiến việc xác định nguyên nhân khó hơn.

**Mục tiêu bài học:** nâng cấp **Compose CLI có kế hoạch**, so sánh release notes và feature gates, kiểm tra model cuối, chạy regression lab trước khi áp dụng vào project thật, và chuẩn bị rollback mà không làm mất dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt Compose CLI/plugin, Docker CLI, Docker Engine/API, Buildx, Docker Desktop, Compose Specification và legacy `docker-compose`.
2. Ghi nhận **bản CLI đang được thực thi** và đường dẫn plugin, Docker context/daemon, Buildx, môi trường runner.
3. Xác định tính năng có **ngưỡng phiên bản tối thiểu**, thay vì suy từ trường `version:` trong YAML.
4. Lập ma trận tương thích và đọc release notes theo thay đổi CLI/schema/parser, network/volume, build, flags, API, logging và security.
5. Cài/nâng cấp bằng nguồn tin cậy, pin phiên bản, kiểm tra checksum/supply chain và tránh đè nhầm plugin của người dùng.
6. So sánh model trước–sau bằng `docker compose config --quiet`, `--format json`, `--hash` (nếu có), kiểm tra thay đổi về ports, mounts, secrets, dependencies và services.
7. Hiểu giới hạn của `--dry-run`: dự báo hành động nhưng không thay thế runtime smoke test hoặc backup.
8. Làm lab **Python API + Redis AOF + config + secret + healthcheck** với project baseline và preview riêng, dùng `!override` để chứng minh thay đổi merge behavior.
9. Kiểm chứng volume không bị mất, Redis data bền vững, profile tool chạy đúng, secret không bị in ra, API healthy/ready và network service DNS đúng.
10. Tổ chức canary, rollout CI/dev→staging→production, tiêu chí go/no-go, theo dõi sau triển khai và rollback công cụ.
11. Phân biệt rollback Compose CLI với rollback image/application schema/database.
12. Viết runbook khi CLI không nhận YAML, xung đột plugin, sai Docker context, lệnh `up` bất ngờ recreate hoặc CI thay đổi output.

**Ràng buộc an toàn:** Bài tập **không nâng cấp Docker Engine/host thật**, không chạy `docker compose down --volumes` trên project có dữ liệu thật, không đưa production secrets vào bản so sánh config. Các thao tác làm thay đổi stack chỉ thực hiện trên Docker host sandbox có quyền phù hợp.

## 1. Phân biệt các phiên bản trước khi quyết định nâng cấp

Tên “Docker Compose” có thể chỉ nhiều thành phần khác nhau:

| Thành phần | Lệnh/đối tượng nhận diện | Vai trò | Nâng cấp cái này có tác động gì? |
| --- | --- | --- | --- |
| **Compose CLI** (plugin hiện đại) | `docker compose version` | Parse/normalize Compose model; gửi thao tác tạo/chạy/update container tới Engine | Có thể đổi cờ CLI, tính năng và cách ánh xạ model thành Engine requests |
| **Docker CLI** | `docker --version` | Frontend gọi Docker API và các CLI plugins | Có thể đổi plugin discovery, CLI options, API negotiation |
| **Docker Engine/daemon** | `docker version` (Server) | Quản lý container/network/volume thực tế trên host | Có thể đổi runtime/storage/network/Engine API; **không tự thay đổi chỉ vì nâng Compose plugin** |
| **Buildx/BuildKit** | `docker buildx version` | Build images, caching, multi-platform | Có thể tác động `docker compose build` nếu thay cùng lúc |
| **Docker Desktop** | Phiên bản Desktop trong UI | Phân phối và quản lý Docker CLI/Engine VM/Compose/Buildx theo platform | Một upgrade Desktop **có thể nâng nhiều thành phần cùng lúc** |
| **Compose Specification** | Các thuộc tính được mô tả trong Compose file reference | Định nghĩa cách diễn giải Compose model | Tài liệu có thể mô tả thuộc tính mà bản CLI cũ chưa thực thi |
| **Standalone legacy** | `docker-compose version` | Lệnh dấu gạch nối, từng phổ biến với Python V1 | Không nên coi tương đương `docker compose` hoặc plugin hiện đại |
| **Image và runtime ứng dụng** | `image: ...@sha256:...` hoặc tag | Chạy code API/Postgres/Redis cụ thể | Thay image **khác** nâng Compose CLI |
| **Repository/package nguồn** | `docker-compose-plugin`/Desktop/manual binary | Kênh phân phối binary Compose | Cách cập nhật, pin/rollback và quyền vận hành phụ thuộc nguồn |

**Đặc biệt về thuật ngữ “V2”:** `docker compose` thường được gọi là Compose V2 để phân biệt với standalone Python V1. Theo thời gian, chính phiên bản của công cụ plugin có thể tiếp tục tiến qua **major mới**; điều bạn cần ghi là kết quả thực của `docker compose version`, **không** giả định lúc nào cũng là `v2.x`. Các ngưỡng trong tài liệu như “Requires Docker Compose 2.24.0” là mốc lịch sử tính năng xuất hiện; cần đánh giá cả release notes của bản định nâng lên.

### 1.1. Những lệnh inventory trước change window

Chạy từ terminal sẽ thực hiện thao tác nâng cấp, ghi lại kết quả **đã được duyệt và loại dữ liệu nhạy cảm**:

~~~bash
# 1. Đúng Docker daemon nào?
docker context show
docker version

# 2. Version Compose đang được Docker CLI gọi:
docker compose version

# 3. Kiểm tra plugin path phía Client nếu CLI/daemon cung cấp trường này:
docker info --format '{{range .ClientInfo.Plugins}}{{if eq .Name "compose"}}{{.Path}}{{end}}{{end}}'

# 4. Nếu có build:
docker buildx version

# 5. Legacy command có tồn tại hay không? (lỗi command not found là bình thường)
docker-compose version
~~~

Không phải hệ thống nào cũng cài `docker-compose` dấu gạch nối. **Đừng tự chạy lệnh nâng cấp V1 rồi tưởng đã cập nhật plugin cho `docker compose`.**

Với nhiều Docker contexts, output `docker compose version` là version client local đang thực thi, còn phần Server của `docker version` là Engine ở **context được chọn**, có thể là remote host. Nâng plugin trên laptop không tự cập nhật plugin được cài trong runner CI hoặc trên các máy của người vận hành khác.

### 1.2. Trường `version:` trong Compose YAML không pin CLI

Một file cũ có thể viết:

~~~yaml
version: "3.8"
services:
  app:
    image: nginx:alpine
~~~

Theo Compose Specification hiện đại, top-level `version` là thuộc tính **obsolete/informative**: Compose vẫn dùng schema hiện hành của công cụ để phân tích, không chuyển về một parser cũ chỉ vì bạn ghi `3.8`.

**Không** dùng `version: "3.8"` để làm khóa tương thích. Hãy pin phiên bản Compose CLI trong runner/image/managed installation, validate thực tế và kiểm tra feature floor. Nếu cần bỏ `version` để giảm warning, tách thành **một thay đổi model riêng**, không trộn cùng lúc với upgrade CLI khi đang điều tra regression.

### 1.3. Tại sao Engine API vẫn quan trọng?

CLI là client kết nối Engine API. Một tính năng Compose mới có thể parse thành công nhưng:

- Engine quá cũ không nhận API field hoặc runtime option.
- Plugin mới và Docker CLI cũ có vấn đề tương thích.
- Buildx/BuildKit quá cũ cho build feature.
- Remote Engine khác platform/architecture với máy chạy CLI.
- Docker Desktop VM có lựa chọn network/filesystem khác Linux native.

Vì vậy **`docker compose config --quiet` thành công chưa đủ**: bước sau phải thử `up`, healthcheck, networking, volumes/secrets và các thao tác được dùng thật trên Engine tương đương production.

## 2. Lập hồ sơ thay đổi trước khi chọn bản nâng cấp

Một đề xuất nâng Compose CLI nên có tối thiểu:

~~~text
Change: Upgrade Compose CLI
Component scope: Compose CLI plugin only / Desktop bundle / tool image
Old Compose version:  (điền từ lệnh version thực)
New Compose version:  (điền bản đã được phê duyệt)
Docker CLI/Engine:    (ghi cả Client và Server)
Buildx:               (nếu ảnh hưởng build)
Architecture/OS:      Linux amd64/arm64, macOS, Windows, CI runner...
Docker context:       đúng host sandbox/staging/production
Affected projects:    project name, -f list, profiles, env-file, images
Features required:    khóa YAML/cờ CLI và min version
Expected behavior:    parse, ports, volumes, networks, health, secrets, build, logs
Backup/rollback:      binary/package cũ, application/data safeguards
Acceptance:           model parity + smoke + no unintended recreate + monitoring
Owners/approvals:     ...
~~~

### 2.1. Release notes phải được đọc theo **khoảng phiên bản**

Nếu hiện tại là A và mục tiêu B, xem **tất cả thay đổi từ A đến B**, không chỉ nội dung bản B. Ưu tiên nguồn:

- [Docker Compose release notes chính thức](https://docs.docker.com/compose/release-notes/).
- [GitHub Releases của docker/compose](https://github.com/docker/compose/releases) để xem tags, assets, SHA-256/checksums, thay đổi, regression fixes và provenance khi có.
- [Compose File Reference](https://docs.docker.com/reference/compose-file/) và tài liệu từng field.
- [Docker Engine release notes](https://docs.docker.com/engine/release-notes/) **chỉ khi** change window cũng động đến Engine.
- Release notes của Docker Desktop/Buildx nếu hai công cụ đó cũng thay.

**Không hard-code “latest version” trong pipeline nâng cấp.** Bản mới nhất tại lúc viết có thể khác lúc chạy. Ghi **version/tag/digest được phép** trong change request và thử chính bản đó.

### 2.2. Ma trận rủi ro cần kiểm tra

| Nhóm thay đổi | Ví dụ | Thử nghiệm bắt buộc |
| --- | --- | --- |
| Parser/Compose Specification | Field/tag mới, validation/unknown keys | `config --quiet` và expected model |
| Merge và interpolation | `-f` order, `!override`, `!reset`, shell env priority | So sánh ports, environment, configs/secrets/mount targets |
| Project identity | `-p`, `name:`, `COMPOSE_PROJECT_NAME` | Không vô tình tạo project/network/volume mới |
| Startup/dependency | `depends_on`, `service_healthy`, `restart` | Kiểm tra thứ tự và readiness thực |
| Secrets/configs | File-backed secrets, service grants, permissions | Tệp mount đúng service, không log secret |
| Network/ports | Host bind IP, port uniqueness, DNS alias | Không mở ngoài ý muốn, không xung đột host port |
| Volumes/mounts | Named/external/bind volumes, relative paths | Data giữ nguyên sau recreate, không nhầm storage |
| Image management | Pull policy, digest, Buildx cache | Không thay image khi chỉ định nâng CLI |
| Service lifecycle | `up`/`down`/`restart`/`rm`/orphans | Không remove/recreate trái dự kiến |
| CLI flags/outputs | `--dry-run`, `--format`, log/progress | CI scripts không parse nhầm |
| Engine/API compatibility | Remote daemon/OS/version | Canary runtime trên Engine tương đương |
| Security | Sửa bug hoặc thay default behavior | Least privilege, socket access, CVE và supply chain |
| Performance | Parallel pulls/creates, build concurrency | Disk/CPU/memory/network không vượt ngưỡng |

### 2.3. Feature gates là **yêu cầu phiên bản CLI**, không phải version của YAML

Dưới đây là các mốc được nêu trong Docker Compose reference/Compose specification. Chúng giúp nhận diện một model đòi **mức CLI tối thiểu**; vẫn phải xác minh trên bản thực tế và đọc notes khi có thay đổi lớn.

| Thuộc tính / tính năng | Mốc được tài liệu nêu | Rủi ro khi dùng CLI cũ hơn |
| --- | --- | --- |
| `depends_on.<dep>.restart: true` | Docker Compose 2.17.0 | Không có semantics restart dependency như kỳ vọng |
| `depends_on.<dep>.required: false` | Docker Compose 2.20.0 | CLI cũ không hiểu/không áp optional dependency |
| `services.<name>.attach: false` | Docker Compose 2.20.0 | Log handling khác hoặc field không nhận |
| `services.<name>.develop` | Docker Compose 2.22.0 | Dev/watch synchronization model không được hỗ trợ |
| `env_file` long syntax `required: false` | Docker Compose 2.24.0 | Optional env file có thể bị xem là bắt buộc |
| Merge tag `!override` | Docker Compose 2.24.4 | YAML tag bị từ chối hoặc không thể thay hoàn toàn sequence |
| `env_file` long syntax `format: raw` | Docker Compose 2.30.0 | Chuỗi có dấu `$`/quotes có thể bị parse khác |
| Global `--dry-run` | Kiểm tra trong `docker compose --help` của phiên bản mục tiêu | Không phải mọi bản cũ đều có cùng flag hoặc hành vi |

**Ví dụ optional dependency:**

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      optional_metrics:
        condition: service_started
        required: false
  optional_metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [metrics]
~~~

Trên bản hỗ trợ `required: false`, thiếu service metrics tùy chọn không nhất thiết ngăn web start; nhưng phiên bản cũ hơn phải được kiểm tra rõ. Ví dụ chỉ trình bày schema, không phải mô hình production hoàn chỉnh.

**Ví dụ env file raw:**

~~~yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - path: ./demo.env
        format: raw
~~~

`format: raw` phục vụ giữ nguyên giá trị có quotes/`$`; đây **không phải cơ chế mã hóa secret**. Nếu nội dung chứa credential thật, việc đưa vào environment vẫn có rủi ro lộ qua runtime/metadata.

### 2.4. `!override` và bug “mở thêm port ngoài ý muốn”

Xét base:

~~~yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
~~~

Nếu override chỉ viết:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18443:80"
~~~

Theo merge rules, các phần tử `ports` có unique key tương ứng tuple `{ip,target,published,protocol}`. Port 18080 và 18443 khác nhau nên có thể **cả hai được giữ** trong model sau merge.

Muốn **chỉ** còn port mới trên bản CLI hỗ trợ:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18443:80"
~~~

Vì vậy upgrade để dùng `!override` không chỉ là “thêm cú pháp đẹp”: nó thay đổi **security posture của host ports**. Chỉ tin vào cấu hình cuối được `docker compose config` render và kiểm thử runtime; không dựa vào mắt nhìn hai YAML fragments.

**Ghi chú:** `!reset` xóa giá trị theo default type, còn `!override` thay hoàn toàn giá trị theo chỉ định; đây là YAML tags riêng của Compose, nên một generic YAML linter chưa biết constructor của tags có thể báo lỗi dù Compose mới hiểu được. CI cần công cụ/lint configuration phù hợp, không xóa tags bừa.

## 3. Chọn kênh nâng cấp phù hợp môi trường

### 3.1. Linux cài Compose plugin qua Docker package repository

Với Debian/Ubuntu có repository Docker chính thức, tài liệu Docker hướng dẫn cập nhật plugin như sau:

~~~bash
sudo apt-get update
sudo apt-get install docker-compose-plugin
docker compose version
~~~

**Lệnh này chọn phiên bản package phù hợp repository hiện tại**, không tự pin phiên bản được change control phê duyệt. Nếu cần một bản chính xác:

~~~bash
apt-cache madison docker-compose-plugin
~~~

Chọn đúng package version có trong repository, xét dependency, rồi **thực hiện thay đổi trên host được phê duyệt**. Ví dụ mẫu (không copy nguyên placeholder):

~~~bash
APPROVED_PKG_VERSION="REPLACE_WITH_EXACT_APT_PACKAGE_VERSION"
sudo apt-get install "docker-compose-plugin=$APPROVED_PKG_VERSION"
docker compose version
~~~

Đừng suy version dạng `v2.24.4` là một package version có thể dùng trực tiếp; Debian package version thường có hậu tố/build metadata. Không tự nâng `docker-ce`/Engine hoặc `containerd.io` chỉ vì cần update CLI, trừ khi đã xét tương thích/dependencies và duyệt trong cùng change.

Trên hệ RPM, có thể dùng nguồn package Docker đã được quản lý:

~~~bash
dnf list --showduplicates docker-compose-plugin
# Chọn version được phép rồi nâng package theo tooling của distro.
~~~

Tên package, hệ thống `dnf/yum` và repository có thể khác theo distro. Trên host production, dùng cơ chế package manager, fleet management hoặc base image chuẩn của tổ chức thay vì thao tác ad hoc.

### 3.2. Docker Desktop: thay đổi có thể rộng hơn Compose

Trên macOS, Windows và một số môi trường Desktop Linux, Docker Desktop **đóng gói Compose**. Việc upgrade Desktop thường không phải nâng một binary plugin đơn độc; nó có thể thay Docker Engine trong VM, Docker CLI, networking, filesystem sharing và Buildx.

Trước khi cập nhật:

1. Ghi Docker Desktop version và Compose/Engine/Buildx Client+Server.
2. Kiểm tra release notes/Desktop compatibility OS.
3. Đánh giá ảnh hưởng đến volumes, contexts, Kubernetes nếu bật, proxies, filesystem mounts và VPN.
4. Backup dữ liệu quan trọng; không giả định snapshot VM tự đủ phục hồi.
5. Thử trên máy sandbox hoặc CI runner tương tự.
6. Có phương án hỗ trợ/rollback cho đúng Desktop version, **không** tự downgrade Engine data directory.

Trong Docker Desktop, không mặc định lệnh `apt-get install docker-compose-plugin` trên host sẽ thay phiên bản CLI thực sự được Desktop phân phối.

### 3.3. Manual plugin: kiểm tra nguồn, hash và quyền ưu tiên

Docker docs cho phép cài Compose plugin thủ công, nhưng **manual installs không tự động update**. Những đường dẫn plugin thường thấy:

~~~text
$HOME/.docker/cli-plugins/docker-compose
/usr/local/lib/docker/cli-plugins/docker-compose
/usr/local/libexec/docker/cli-plugins/docker-compose
... đường dẫn package theo distro
~~~

Một binary trong user-level CLI plugin directory có thể được CLI ưu tiên so với package plugin, khiến `apt upgrade` thành công nhưng `docker compose version` vẫn trả bản cũ. Dùng plugin path inspection, kiểm tra owner/quyền và loại bỏ nguồn xung đột **sau khi có rollback plan**; không xóa file bất kỳ theo phỏng đoán.

**Không thực hiện `curl ... | sh` hoặc tải binary không kiểm tra nguồn/chữ ký.** Nếu cần cài side-by-side để test, dùng release tag đã duyệt, asset phù hợp OS/architecture, checksum hoặc signature/provenance từ nguồn chính thức, và lưu binary ở đường dẫn **không phải** thư mục plugin đang hoạt động.

Ví dụ quy trình **chỉ dành cho sandbox Linux x86_64**, bắt buộc thay placeholder trước khi chạy:

~~~bash
# Giữ tag version được duyệt trong ticket/release lock.
RELEASE_TAG="vREPLACE_WITH_APPROVED_RELEASE"
ASSET="docker-compose-linux-x86_64"
mkdir -p tools

curl -fL --retry 3 \
  "https://github.com/docker/compose/releases/download/$RELEASE_TAG/$ASSET" \
  -o "tools/$ASSET"

curl -fL --retry 3 \
  "https://github.com/docker/compose/releases/download/$RELEASE_TAG/$ASSET.sha256" \
  -o "tools/$ASSET.sha256"

(cd tools && sha256sum -c "$ASSET.sha256")
chmod 0755 "tools/$ASSET"

# Không cài đè plugin system:
./tools/docker-compose-linux-x86_64 version
~~~

Với Linux arm64, chọn asset `docker-compose-linux-aarch64`, không lấy nhầm x86_64. Trên macOS/Windows dùng assets và phương thức kiểm chứng phù hợp platform. Nếu asset checksum/signature không xác thực, **dừng**, không chmod và chạy thử binary.

**Phân biệt checksum với trust:** Hash phải được đối chiếu từ nguồn phát hành tin cậy; nếu attacker thay cả binary và checksum trên kênh phân phối thì kiểm tra cục bộ không chứng minh publisher identity. Cần áp dụng chính sách chữ ký/provenance và software supply chain của tổ chức.

### 3.4. Giữ binary cũ để rollback, không chỉ ghi nhớ số version

Trước upgrade:

- Lưu chính xác package/binary artifact đã được cấp phép (hoặc registry/image runner cũ có digest), version, SHA, platform và vị trí truy xuất.
- Ghi rõ nơi plugin được tìm thấy, các PATH/user-level plugin overrides.
- Ghi Docker Engine/CLI/Buildx versions tương thích của bản đã qua kiểm thử.
- Có quyền và hướng dẫn khôi phục package/binary cũ trong change window.
- Không chạm vào data directory của Docker Engine trong thao tác rollback Compose CLI.
- Nếu đã thay Docker Desktop/Engine cùng lúc, rollback phức tạp hơn nhiều; đó là **change scope khác**, cần phương án riêng.

## 4. Quy trình nâng cấp có kiểm soát

~~~mermaid
flowchart TD
    I["Inventory CLI / Engine / contexts"] --> R["Review release notes + CVE + feature floor"]
    R --> B["Lấy binary/package candidate đã verify"]
    B --> V["Static validation: config/merge/interpolation"]
    V --> D["Diff semantic model + dry-run"]
    D --> S["Sandbox runtime: network/volumes/secrets/health"]
    S --> C{"Gate PASS?"}
    C -->|"Không"| X["Dừng rollout, giữ bản cũ, chẩn đoán"]
    C -->|"Có"| T["CI + staging/canary"]
    T --> P["Phê duyệt production rollout"]
    P --> O["Quan sát sau nâng + rollback readiness"]
~~~

### 4.1. Trước nâng cấp (preflight)

- Đúng Docker context và host? Có phải Engine remote không?
- Đúng project names và Compose file list `-f` theo thứ tự?
- Shell/CI variables `COMPOSE_FILE`, `COMPOSE_PROFILES`, `COMPOSE_PROJECT_NAME` có ghi đè dự kiến?
- Các `--env-file` chứa dữ liệu nào? Có secret bị nội suy trực tiếp vào `environment` và sẽ lộ khi render config?
- CLI đang dùng plugin từ package, Desktop hay user-level override?
- Cập nhật có đổi Engine/Buildx/images cùng lúc không?
- Dữ liệu quan trọng đã có backup/off-host và restore plan chưa?
- Có migration database hoặc thay secret không? Nếu có, **tách change** hoặc có matrix phục hồi phối hợp.
- Có người duyệt ngưỡng outage, test rollback và canary behavior không?

### 4.2. Static validation: không được thay thế bằng “YAML parse OK”

Ví dụ trong project thật (chỉ khi đã kiểm soát secrets/output):

~~~bash
docker compose \
  -p review-project \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --quiet

docker compose \
  -p review-project \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --services
~~~

Đây là **mẫu cú pháp**; cần những file được đặt tên thực sự trước khi chạy. `config --quiet` kiểm tra model/merge/interpolation nhưng **không tạo container** và **không chứng minh app chạy được**.

Với config không chứa secret thật, có thể xuất JSON để so sánh:

~~~bash
docker compose -p review-project \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --format json > model-candidate.json
~~~

**Chỉ lưu `model-candidate.json` vào khu vực có quyền phù hợp.** Compose config có thể chứa environment được nội suy, đường dẫn secret, mount paths hoặc hostname. Không commit hoặc upload raw config chứa credentials vào artifact công khai.

### 4.3. So sánh theo **ngữ nghĩa**, không phải chỉ text diff

Một bản CLI mới có thể thay thứ tự keys, format/normalization, tiến trình in output hoặc thông điệp warning. Text diff lớn không tự nghĩa deployment thay đổi.

Các đối tượng cần đối chiếu:

| Nhóm | Điều so sánh thực |
| --- | --- |
| Project/service identity | Project name, tên service, replica intent, profiles |
| Images | Tag/digest, pull/build policy, platform |
| Ports | Host IP, published port, target port, protocol, exposure |
| Network | Network aliases, service DNS, `internal`, external names |
| Mounts/volumes | Source/target, read-only, named vs external, volume names |
| Configs/secrets | Logical name, file source/target, service grants, permission intent |
| Environment | Chỉ key và non-secret values được phép kiểm tra |
| Health/dependencies | Probe command, interval/timeout/retries, `depends_on` conditions |
| Restart/resources | Policies, memory/CPU/PIDs, security opts |
| Orphans/lifecycle | Những container có nguy cơ bị remove/recreate |
| Tool output | CI parsers dùng JSON hay parse bảng bằng `awk`/`grep` |

**Đừng xem `docker compose config --hash` là checksum của dữ liệu runtime.** Hash có thể giúp nhận diện service config model nhưng không chứng minh storage state hoặc tính tương thích ứng dụng; nếu cách tính thay giữa các bản, phải phân tích field semantic trước khi quyết định recreate.

### 4.4. `--dry-run`: dự báo thay đổi, không phải runtime test

Trên CLI hỗ trợ, lệnh ví dụ:

~~~bash
docker compose \
  -p review-project \
  -f compose.yaml \
  --dry-run up -d
~~~

Trước khi dùng trên bản cũ, kiểm tra `docker compose --help` có flag `--dry-run`. Theo Docker CLI docs, dry-run trình bày kế hoạch thao tác mà không áp thay đổi application stack; dùng để nhìn pull/build/create/start/recreate dự kiến.

Nó **không** kiểm chứng được DB connectivity, secret permissions, healthcheck runtime, migration hay dữ liệu bền vững. Hơn nữa, nó có thể cần kết nối Engine để đọc trạng thái. Đừng dùng dry-run với Docker context production khi chưa có quyền truy cập hoặc khi thông tin project nhạy cảm.

### 4.5. Canary và production rollout

Một thứ tự thực tế:

1. **CI sandbox:** validation và smoke test với pinned candidate CLI.
2. **Dev/test:** thử project thật không có dữ liệu production, dữ liệu synthetic.
3. **Staging:** cùng topology/Engine version gần production, backup/restore dress rehearsal.
4. **Canary production:** đổi CLI trên một **runner/host được phép** xử lý một phạm vi nhỏ; không tác động toàn fleet cùng lúc.
5. **Production rộng hơn:** theo change window, kiểm tra trước/sau bằng cùng bộ script.
6. **Theo dõi:** events, process restarts, unexpected recreation, port binding, network, resource IO và lỗi nghiệp vụ.
7. **Đóng change:** ghi version thực đang chạy, artifact hash, kết quả gates và quyết định giữ/rollback.

Một dự án Compose dùng **một Docker host** không mặc nhiên có rolling update zero-downtime. Khi CLI mới chạy `up -d`, một container đơn có thể bị recreate và ngắt kết nối. Nếu có SLA cao, cần load balancer, nhiều replica/hosts, traffic draining hoặc maintenance window phù hợp.

## 5. Lab kiểm chứng tương thích: CLI hiện tại và CLI ứng viên

Lab này tách **thay công cụ** khỏi **thay application image**, sử dụng:

- `cache`: Redis 7, healthcheck `PING`, AOF trên named volume.
- `app`: Python 3 HTTP server đọc biến môi trường, file config và file secret, kết nối Redis qua service DNS.
- `inspector`: service theo profile `diagnostics`, chỉ kiểm tra DNS và xác nhận **không** được cấp app secret.
- `compose.yaml`: model cơ sở tương thích với nhiều bản Compose V2.
- `compose.preview.yaml`: sử dụng `ports: !override`, yêu cầu CLI hỗ trợ tag này, để **chỉ publish cổng mới**.
- `env/lab.env`: giá trị nội suy không bí mật.
- Hai project: `compose-upgrade-base` và `compose-upgrade-preview`, không chia sẻ network/volume.
- Hai CLI: bản đang có qua `docker compose` và bản ứng viên được gọi bằng **đường dẫn binary đã xác minh**, không thay binary mặc định.

**Không cần nâng cấp thật plugin hệ thống để học lab.** Nếu chưa có binary ứng viên đã verify, thực hiện các bước với CLI hiện tại và ghi rõ đây là kiểm tra hành vi **một phiên bản**, không phải A/B upgrade.

### 5.1. Điều kiện và thư mục

Yêu cầu: Docker Engine/Desktop hỗ trợ Linux containers, Docker Compose CLI hiện tại, quyền chạy sandbox containers, internet/pull đã được phê duyệt hoặc image đã có sẵn; host ports TCP **18661** và **18662** chưa bị chiếm. Có Python 3 trên host cho bước tạo token demo và kiểm tra JSON, `curl` cho HTTP smoke tests.

~~~text
compose-cli-upgrade-lab/
├── compose.yaml
├── compose.preview.yaml
├── app.py
├── env/
│   └── lab.env
├── config/
│   └── banner.txt
├── private/
│   └── lab_token
├── tools/
│   └── docker-compose-linux-x86_64    # tùy chọn, bản ứng viên đã verify
├── .audit/                             # JSON models từ lab, không commit
└── .gitignore
~~~

Các đường dẫn shell bên dưới dành cho Linux/macOS/WSL với shell POSIX. Với Windows PowerShell, dùng biến và path phù hợp platform. Nếu chạy Docker Engine remote, published `127.0.0.1` thuộc **Docker host**, không nhất thiết truy cập được từ laptop chạy CLI.

Tạo thư mục phụ:

~~~bash
mkdir -p env config private tools .audit
chmod 700 private .audit
~~~

`.gitignore`:

~~~gitignore
private/
tools/
.audit/
.env.local
*.pem
*.key
~~~

**Không chạy lab trên Docker context production.** Kiểm tra:

~~~bash
docker context show
docker compose version
docker version
~~~

### 5.2. Tạo input cấu hình không bí mật

`env/lab.env`:

~~~dotenv
LAB_FLAVOR=baseline
LAB_BASE_PORT=18661
LAB_PREVIEW_PORT=18662
~~~

`config/banner.txt`:

~~~text
COMPOSE_UPGRADE_COMPATIBILITY_LAB
~~~

Dùng token giả được sinh trên máy lab, không in nội dung:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

path = Path("private/lab_token")
path.parent.mkdir(parents=True, exist_ok=True)
if path.exists():
    raise SystemExit("Refusing to overwrite lab token")
path.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
path.chmod(0o600)
print("Lab token created: [REDACTED]")
PY
~~~

File token **không chứa production credential**. Trong Compose local, secret file-backed không phải vault/KMS và nguồn file trên host vẫn cần bảo vệ. Python image trong lab dùng user mặc định để đọc được secret source file; khi chạy non-root production cần thiết kế owner/ACL/secret provider và kiểm tra quyền thực.

### 5.3. Viết `app.py`

~~~python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FLAVOR = os.environ["APP_FLAVOR"]
CACHE_HOST = os.environ["CACHE_HOST"]
BANNER = Path("/etc/lab-banner.txt").read_text(
    encoding="utf-8"
).strip()
LAB_TOKEN = Path("/run/secrets/lab_token").read_text(
    encoding="utf-8"
).strip()

if len(LAB_TOKEN) < 16:
    raise RuntimeError("Lab token file is missing or invalid")


def cache_ready():
    try:
        with socket.create_connection((CACHE_HOST, 6379), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = conn.recv(64)
        return reply.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in headers, token hoặc request body.
        pass

    def send_text(self, code, value):
        payload = value.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            ready = cache_ready()
            self.send_text(
                200 if ready else 503,
                "ready\n" if ready else "cache-not-ready\n",
            )
            return

        if self.path == "/":
            self.send_text(
                200,
                f"flavor={FLAVOR}\n"
                f"banner={BANNER}\n"
                f"cache_ready={cache_ready()}\n"
                "secret_loaded=yes\n",
            )
            return

        self.send_text(404, "not-found\n")


print("Lab app started; secret is not logged", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

App không xuất token qua HTTP/logs; chỉ công bố một cờ cho biết secret đã load. Nó không có TLS/auth/rate limiting nên chỉ dành cho loopback sandbox. `/readyz` thử `PING` qua service DNS, còn `/healthz` chỉ kiểm tra process HTTP còn đáp ứng.

### 5.4. Tạo `compose.yaml` cơ sở

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - private_app
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: "no"

  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
    environment:
      APP_FLAVOR: ${LAB_FLAVOR:?LAB_FLAVOR is required}
      CACHE_HOST: cache
      PYTHONDONTWRITEBYTECODE: "1"
    configs:
      - source: app_banner
        target: /etc/lab-banner.txt
    secrets:
      - lab_token
    networks:
      - private_app
    ports:
      - "127.0.0.1:${LAB_BASE_PORT:?LAB_BASE_PORT is required}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    restart: "no"

  inspector:
    image: python:3.12-alpine
    profiles: [diagnostics]
    networks:
      - private_app
    command:
      - python
      - -c
      - |
        import socket
        from pathlib import Path

        ip = socket.gethostbyname("cache")
        assert not Path("/run/secrets/lab_token").exists()
        print("cache_dns_resolved=yes")
        print("inspector_secret_present=no")
    restart: "no"

volumes:
  cache_data:

networks:
  private_app:

configs:
  app_banner:
    file: ./config/banner.txt

secrets:
  lab_token:
    file: ./private/lab_token
~~~

**Những ranh giới cần kiểm tra:**

- `cache_data` là volume logical. Khi hai project khác `-p`, Compose tự đặt tên volume vật lý khác nhau, trừ khi bạn dùng `external: true` hoặc `name:` cố định.
- `private_app` là network của project; service `app` tìm `cache` qua service-name DNS.
- `app` được cấp config `app_banner` và secret `lab_token`; `inspector` không được cấp secret.
- `cache` không publish Redis port ra host; `app` chỉ publish trên loopback.
- `depends_on.condition: service_healthy` có ý nghĩa khi Compose điều phối `up`, không bảo đảm Engine tự khởi động lại các container theo dependency order sau host reboot.
- `restart: "no"` cố tình tránh tự restart che mất exit state trong lab; production có thể chọn policy khác sau khi đánh giá.
- Không khai báo `container_name` cố định, tránh xung đột giữa hai project.
- Không có top-level `version:`; CLI hiện hành đọc Compose Specification phù hợp khả năng bản đó.

### 5.5. Tạo override dùng tính năng cần kiểm chứng: `compose.preview.yaml`

~~~yaml
services:
  app:
    environment:
      APP_FLAVOR: preview
    ports: !override
      - "127.0.0.1:${LAB_PREVIEW_PORT:?LAB_PREVIEW_PORT is required}:8000"
~~~

**Kết quả mong muốn sau merge:**

- `APP_FLAVOR=preview` ghi đè giá trị base.
- **Chỉ một** published port 18662 của preview, **không còn port 18661** trong project preview.
- Service cache, named volume, config, secret, healthcheck và dependency còn nguyên.

Một CLI quá cũ có thể từ chối YAML tag `!override`; điều đó là bằng chứng feature gate chưa đáp ứng, **không phải lý do xóa tag** mà vô tình mở thêm cổng.

### 5.6. Chuẩn bị bản CLI ứng viên **không đè bản đang chạy**

Nếu tổ chức đã phân phối binary ứng viên đã verify, đặt tại:

~~~text
./tools/docker-compose-linux-x86_64
~~~

Trên Linux x86_64:

~~~bash
CANDIDATE="./tools/docker-compose-linux-x86_64"
"$CANDIDATE" version
docker compose version
~~~

Hai kết quả phải ghi rõ **candidate** và **baseline hiện tại**. Nếu chưa có candidate, dùng quy trình nguồn+checksum ở mục 3.3 sau khi chọn real release tag. **Không chạy script tải placeholder `vREPLACE_WITH_APPROVED_RELEASE` nguyên văn**.

Với ARM/Windows/macOS, binary name và invocation khác. Chạy đúng binary executable theo OS/architecture; đừng đổi tên asset x86_64 rồi thử trên CPU khác.

Cũng phải kiểm tra Docker context/`DOCKER_HOST`/`DOCKER_CONTEXT` của phiên shell. Một binary standalone bản mới có thể kết nối Engine remote hiện hành và thao tác lên **cùng daemon**; nó không tạo “sandbox Engine riêng” chỉ vì nằm trong thư mục `tools`.

### 5.7. Baseline CLI: kiểm tra model cơ sở **không tạo container**

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --quiet

docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --services

docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --profiles
~~~

Kỳ vọng có `app`, `cache` và profile `diagnostics` cho inspector. Output `config --services` có thể liệt kê cả service tùy chọn trong model, không đồng nghĩa inspector sẽ chạy khi `up -d` mặc định.

Để ghi một bản JSON model **chỉ dùng data giả của lab**:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --format json > .audit/base-current.json
~~~

**Không áp dụng cách xuất JSON raw vào thư mục artifact public nếu model production có secret nội suy.** Lab có file-backed secret nên JSON model chứa source path, không chứa token value được đọc trong process.

### 5.8. Candidate CLI: kiểm tra cùng model trước khi thử tag mới

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --quiet

"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  config --format json > .audit/base-candidate.json
~~~

So sánh model baseline/candidate:

~~~bash
diff -u .audit/base-current.json .audit/base-candidate.json
~~~

Lệnh `diff` có thể trả exit code `1` nếu khác nhau; **không kết luận ngay là upgrade thất bại**. Đọc semantic differences: image, ports, mounts, environment, secret grants, service names, healthcheck, network và volume sources. Có thể chỉ khác key order/chuẩn hóa output giữa các phiên bản.

Nếu cần so sánh sau khi sắp xếp key, dùng `jq -S` nếu đã cài:

~~~bash
jq -S . .audit/base-current.json > .audit/base-current.sorted.json
jq -S . .audit/base-candidate.json > .audit/base-candidate.sorted.json
diff -u .audit/base-current.sorted.json .audit/base-candidate.sorted.json
~~~

Đây là đối chiếu output JSON, **không thay** việc kiểm tra semantic model. Nếu output có secret values thật, hạn chế file/quyền và **không** lưu vào CI artifacts không bảo vệ.

### 5.9. Candidate CLI: validate `!override` và xuất model preview

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet

"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --format json > .audit/preview-candidate.json
~~~

Dùng script Python trên host để kiểm tra **chính xác một published port** trong JSON candidate:

~~~bash
python3 - <<'PY'
import json
from pathlib import Path

base = json.loads(Path(".audit/base-candidate.json").read_text())
preview = json.loads(Path(".audit/preview-candidate.json").read_text())

def assert_one_port(model, expected):
    ports = model["services"]["app"]["ports"]
    assert len(ports) == 1, ports
    item = ports[0]
    assert str(item["published"]) == str(expected), item
    assert str(item["target"]) == "8000", item
    assert item.get("host_ip") == "127.0.0.1", item

assert_one_port(base, 18661)
assert_one_port(preview, 18662)
assert base["services"]["app"]["environment"]["APP_FLAVOR"] == "baseline"
assert preview["services"]["app"]["environment"]["APP_FLAVOR"] == "preview"

print("Semantic model gate PASS: ports and APP_FLAVOR")
PY
~~~

Nếu parser output trong bản CLI có schema JSON khác kỳ vọng, **đừng âm thầm bỏ qua gate**; điều chỉnh parser dựa trên schema thực và review thay đổi. Mục tiêu là chứng minh port 18661 **không rò** vào preview sau khi merge.

Có thể kiểm thử CLI cũ với override:

~~~bash
docker compose -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet
~~~

Nếu bản baseline **cũ hơn mốc hỗ trợ `!override`**, việc fail khi parse là kết quả đúng với feature gate. Nếu baseline cũng đã hỗ trợ, cả hai cùng pass — không phải lỗi và cũng không chứng minh candidate tốt hơn.

### 5.10. Xem kế hoạch bằng `--dry-run`

Chỉ khi candidate hỗ trợ trong `--help`:

~~~bash
"$CANDIDATE" --help
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  --dry-run up -d
~~~

Kỳ vọng CLI mô tả những thao tác có thể thực hiện mà không đưa application stack vào trạng thái deployed. Kiểm tra có pull/create/start, dependency health readiness, port/volume/network nào.

**Không đọc output dry-run rồi kết luận:**

- Secret file chắc chắn đọc được khi Python start.
- Healthcheck đã thành công ở runtime thật.
- Redis data sẽ giữ nguyên khi recreate.
- `docker compose up` tương lai chắc chắn không gián đoạn request.
- App image/Engine API đều tương thích dưới tải production.

Dry-run là **một gate trong chuỗi**, không phải toàn bộ bài test.

### 5.11. Deploy baseline project bằng CLI hiện tại

**Chỉ thực hiện trên Docker Engine sandbox**:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml \
  --env-file env/lab.env \
  up -d
~~~

Xem trạng thái/log:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env ps --all

docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  logs --timestamps --tail=30 app cache
~~~

Trên **Docker host**:

~~~bash
curl -i http://127.0.0.1:18661/healthz
curl -i http://127.0.0.1:18661/readyz
curl http://127.0.0.1:18661/
~~~

Kỳ vọng:

~~~text
flavor=baseline
banner=COMPOSE_UPGRADE_COMPATIBILITY_LAB
cache_ready=True
secret_loaded=yes
~~~

Thời điểm ban đầu Redis có thể chưa sẵn sàng vài giây; hãy chờ healthcheck và thử lại. `cache_ready=True` đến từ Python boolean, không phải trạng thái health của Docker.

Nếu chạy từ laptop nối remote Docker Engine, `127.0.0.1:18661` có thể nằm trên remote host; cần truy cập qua kênh được cấp quyền (ví dụ SSH tunnel) thay vì mở published port công khai.

### 5.12. Deploy project preview bằng candidate CLI

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  up -d
~~~

Đọc trạng thái:

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  ps --all

"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  logs --timestamps --tail=30 app cache
~~~

Kiểm tra HTTP trên Docker host:

~~~bash
curl -i http://127.0.0.1:18662/healthz
curl -i http://127.0.0.1:18662/readyz
curl http://127.0.0.1:18662/
~~~

Kỳ vọng:

~~~text
flavor=preview
banner=COMPOSE_UPGRADE_COMPATIBILITY_LAB
cache_ready=True
secret_loaded=yes
~~~

**Quan trọng:** Trên project preview, `ports: !override` bảo đảm service app chỉ publish port 18662 theo model. Tuy nhiên **project baseline riêng** vẫn có thể publish port 18661 cùng lúc. Nếu thấy 18661 đang lắng nghe trên host, kiểm tra **container/project owner** trước khi kết luận preview vô tình giữ port cũ.

### 5.13. Chứng minh network, volume và secrets không bị trộn giữa projects

Ghi key Redis ở baseline:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec cache redis-cli SET lesson:cli baseline
~~~

Đọc baseline:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec cache redis-cli GET lesson:cli
~~~

Kỳ vọng `baseline`.

Đọc cùng key từ preview:

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  exec cache redis-cli GET lesson:cli
~~~

Kỳ vọng `(nil)`. Do `-p` khác nhau, hai stack dùng network và volume riêng mặc định.

Liệt kê có lọc:

~~~bash
docker network ls --filter "label=com.docker.compose.project=compose-upgrade-base"
docker network ls --filter "label=com.docker.compose.project=compose-upgrade-preview"

docker volume ls --filter "label=com.docker.compose.project=compose-upgrade-base"
docker volume ls --filter "label=com.docker.compose.project=compose-upgrade-preview"
~~~

Lưu ý: project name tách biệt **không** tự ngăn chia sẻ `external` volume hoặc Docker daemon quyền cao. Trong lab không có external volumes và không đặt physical name cố định.

Kiểm tra app secret file **tồn tại nhưng không in giá trị**:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec app python -c \
  "from pathlib import Path; print(Path('/run/secrets/lab_token').is_file())"
~~~

Kỳ vọng `True`.

Chạy inspector từ preview, không có secret grant:

~~~bash
"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  run --rm --no-deps inspector
~~~

Kỳ vọng:

~~~text
cache_dns_resolved=yes
inspector_secret_present=no
~~~

Điều đó chứng minh service DNS trong network hoạt động và inspector **không nhận file secret theo service grant**. Nó **không** chứng minh người có quyền quản trị Docker Engine không đọc được file nguồn.

### 5.14. Kiểm tra persistence qua stop/start

Dừng **chỉ Redis baseline**, không xóa volume:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  stop cache
~~~

Trong lúc Redis stopped, `GET /readyz` của baseline có thể trả HTTP 503. Điều này không nhất thiết do CLI nâng cấp: app vẫn sống nhưng cache dependency không sẵn sàng.

Start lại:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  start cache
~~~

Sau khi cache ready, đọc key:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  exec cache redis-cli GET lesson:cli
~~~

Kỳ vọng `baseline` còn tồn tại. Named volume Redis AOF giúp dữ liệu qua **dừng sạch**, nhưng không bảo đảm mọi write đã fsync trong một power-loss đột ngột. Với production cần backup/restore plan, không xem named volume là bản backup ngoài host.

### 5.15. Kiểm tra candidate CLI trên **container được tạo bởi bản cũ**

Đây là phép thử có giá trị cao: thay Compose CLI mà **không** thay model/app image, xem nó có muốn recreate container đã có không.

Ghi ID của app baseline:

~~~bash
BEFORE="$(docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env ps -q app)"
printf 'before=%s\n' "$BEFORE"
~~~

Chạy `config` với candidate trên **cùng project và cùng file set**:

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  config --quiet
~~~

Sau đó dùng dry-run của candidate nếu được hỗ trợ:

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  --dry-run up -d
~~~

**Gate:** Nếu candidate đề nghị recreate app/cache bất ngờ dù image/model không cố ý đổi, không áp ngay trên production. Điều tra service config, image/platform, Compose labels, plugin behavior và Engine version. Trong sandbox riêng, có thể thử áp `up -d` thật để hiểu vì sao.

Để kiểm chứng có thực sự giữ ID trong sandbox, **chỉ khi được phép thay đổi lab containers**:

~~~bash
"$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  up -d --no-deps app

AFTER="$("$CANDIDATE" -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env ps -q app)"
printf 'after=%s\n' "$AFTER"
~~~

- Nếu `BEFORE == AFTER` và health vẫn tốt, ứng dụng không bị recreate trong trường hợp đã kiểm tra.
- Nếu ID khác, ứng dụng đã bị recreate; điều này **có thể là regression hoặc một thay đổi dự kiến**, cần xem events/logs/model diff và phát hiện tác nhân thực.
- Không lấy việc cùng ID làm bằng chứng mọi request không gián đoạn; kiểm tra metrics, health/ready và user-visible behavior.

**Quan trọng:** `--no-deps` chỉ điều khiển dependency của thao tác `up`, không đảm bảo client process không bị restart; nó không phải flag “no disruption”.

### 5.16. Dọn hai project chính xác, không đụng dữ liệu khác

Sau lab, để giữ named volumes:

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  down

"$CANDIDATE" -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  down
~~~

Mặc định `down` xóa containers/network nhưng **giữ named volumes**. Chỉ với dữ liệu **hoàn toàn disposable** của lab và đã kiểm tra đúng hai project, mới dùng `down --volumes` để xóa volumes.

Đừng chạy `docker system prune` hay `docker volume prune` trên Engine dùng chung chỉ để “dọn sau upgrade”. Hai lệnh có thể tác động tài nguyên của project khác và làm mất dữ liệu chưa có backup.

Sau khi cleanup, bạn có thể xóa các file tạm `.audit/` và candidate binary **theo chính sách giữ chứng cứ change**. Không đẩy JSON model có paths/credentials hoặc private token vào Git.

## 6. Phân biệt “kiểm tra tính năng CLI” và “kiểm tra nâng cấp cả hệ thống”

Bài lab đã tạo được một số bằng chứng, nhưng mỗi loại có phạm vi:

| Kiểm tra | Có thể chứng minh | Không chứng minh được |
| --- | --- | --- |
| `compose version` | Binary version được gọi | Engine đúng bản, API tương thích với mọi feature |
| `config --quiet` | Model parse/resolve/merge thành công | App process/secret permissions/DB thực sự chạy |
| JSON model semantic gate | Port, env, service grants sau merge đúng ý định | Kernel networking hoặc host port thực tế chắc chắn mở đúng |
| `--dry-run up -d` | Những thao tác Compose dự kiến | Mọi runtime path và data integrity khi recreate |
| `up -d` trên sandbox | Pull/create/start và service lifecycle cơ bản | Tải production, latency, failure recovery hoàn chỉnh |
| Health/readiness | Probe hiện tại thành công | 100% nghiệp vụ/downstreams tốt |
| Redis GET sau stop/start | Key trong volume còn qua dừng sạch | Durability khi power-loss hoặc backup off-host |
| Inspector không thấy secret | Không được grant secret file vào service cụ thể | Host/Docker admin không thể đọc source secret |
| Same container ID | Không bị recreate ở phép thử cụ thể | Không có downtime, không có restart/process glitch nào |
| Log/metrics sau canary | Có bằng chứng vận hành ngắn hạn | Tương thích với mọi khối lượng/case chưa thử |
| Restore drill | Có thể phục hồi data/version được thử | Mọi backup tương lai đều tốt |

Một upgrade Compose CLI thành công cần **tập bằng chứng**: version + model parity + runtime smoke + operation-specific tests + observation + rollback readiness. Không biến một dòng `docker compose config --quiet` trả 0 thành tiêu chuẩn duy nhất.

## 7. CI/CD gate cho một Compose CLI mới

Một tổ chức có nhiều môi trường nên biến kiểm chứng thành **job bắt buộc** thay vì phụ thuộc vào người vận hành mở terminal và nhìn bằng mắt.

### 7.1. Ma trận kiểm thử theo môi trường

| Trục | Những trường hợp cần chọn | Vì sao |
| --- | --- | --- |
| Compose CLI | Đang chạy, candidate được duyệt | Đo compatibility delta |
| Docker Engine | Bản cùng loại với staging/production; remote Engine nếu dùng | Phát hiện API/runtime incompatibility |
| OS/architecture | Linux amd64, Linux arm64, Desktop/Windows theo fleet | Binary/plugin paths và mount behavior khác |
| Compose file combinations | Base, base+dev, base+test, base+staging, base+prod | Merge semantics phụ thuộc thứ tự `-f` |
| Profiles | Mặc định, debug, migrations, backup, integration | Optional services có thể chưa từng được test |
| Env file/interpolation | Giá trị đủ, giá trị thiếu, shell override | Phát hiện source precedence/required variables |
| Feature gates | Model dùng field/tag mới và model cũ | Không cho parser silently ignore behavior cần thiết |
| Service lifecycle | Up, start/stop, restart, recreate, down không xóa volume | Tìm khác biệt vận hành |
| Storage | Named/bind/external volumes, dữ liệu trước/sau recreate | Phát hiện đổi tên project/volume gây mất dữ liệu nhìn thấy |
| Network | DNS, internal network, published ports, loopback | Đặc biệt ngăn exposure ngoài ý muốn |
| Secrets/configs | Chỉ grant cho service cần thiết, UID/mode thực | Ngăn lộ/không đọc được secret |
| CI output | JSON, logs và exit code | Pipeline không phụ thuộc text format tự do |

**Không cần chạy tổ hợp đầy đủ nếu chi phí quá cao**, nhưng mọi đường triển khai có thể chạm production phải có tối thiểu một test được đại diện. Với tính năng mới rủi ro cao, như merge ports, bắt buộc có **test đầu ra cụ thể**, không chỉ `config --quiet`.

### 7.2. Chặn merge khi CLI của runner quá cũ

Một pipeline có thể pin image runner chứa Docker CLI/Compose plugin version đã phê duyệt. Nếu dùng feature mới:

- Ghi **minimum supported Compose release** trong tài liệu repository.
- Bảo đảm developer, CI, staging và deploy runner đều hỗ trợ hoặc fail-fast trước thao tác `up`.
- Với `!override`, không “fallback” sang override sequence không có tag nếu điều đó làm mở thêm host port.
- Với `env_file.required:false`, kiểm tra file optional thực sự bị bỏ qua khi vắng, không khiến startup fail hoặc lén lấy .env khác.
- Với `depends_on.required:false`, kiểm tra đúng service graph và cảnh báo.
- Với `env_file.format: raw`, thử chuỗi chứa `$`/quotes bằng dữ liệu test; tránh dùng giá trị production làm test fixture.

Ví dụ một gate tối thiểu kiểu shell POSIX (chạy trong repository chứa đúng các file của lab, không phải production):

~~~sh
#!/bin/sh
set -eu

: "${CANDIDATE_COMPOSE_BIN:?Provide verified candidate executable}"

"$CANDIDATE_COMPOSE_BIN" version
umask 077
mkdir -p .audit

"$CANDIDATE_COMPOSE_BIN" \
  -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet

"$CANDIDATE_COMPOSE_BIN" \
  -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --format json > .audit/model-ci.json
~~~

**Chú ý:** Gate trên ghi model JSON vào thư mục `.audit` với `umask 077`, không in trực tiếp ra stdout. Trong lab dữ liệu đều là giả; với production **không** in resolved environment/secret paths lên CI log công khai. Hãy phân tích những trường an toàn trong workspace được cấp quyền rồi xóa theo retention; không tự đưa thư mục `.audit` vào CI artifacts.

### 7.3. Dừng pipeline khi feature gate không pass

Thay vì “try next version” tự động khi parser từ chối, chọn một trong ba hướng có phê duyệt:

1. **Nâng CLI runner** lên release đã kiểm thử hỗ trợ field/tag mới.
2. **Không đưa feature mới vào model** cho đến khi fleet hoàn thành nâng cấp.
3. **Tạo model khác có semantic tương đương** với CLI cũ, đã test security và lifecycle — không chỉ xóa tag hoặc field để YAML hết lỗi.

Trường hợp `!override` nguy hiểm vì cách “sửa nhanh” bằng xóa tag có thể **thêm published ports**, làm rộng exposure. Một parser chấp nhận YAML chưa chứng minh **ngữ nghĩa bảo mật** chính xác.

## 8. Runbook rollout Compose CLI trên host/runner được phép

### Giai đoạn A — chuẩn bị trước change window

1. Đặt **phạm vi**: chỉ Compose CLI plugin, hay bao gồm Docker Desktop/Engine/Buildx?
2. Ghi **bản cũ, bản mới được duyệt**, OS/architecture, Docker context, package source và binary path.
3. Ghi **Docker Engine Server version**, kiểm tra min API requirements của ứng dụng.
4. Freeze Compose file revisions, `-f` order, env files, profiles, image digests và các flags deploy.
5. Tạo **backup/off-host** cho database/uploads và xác minh restore plan nếu có rủi ro recreate.
6. Kiểm tra tình trạng hiện tại: `docker compose ps --all`, logs, health, container IDs, volume/network names.
7. Chạy `config --quiet`, lưu **semantic baseline** ở nơi có quyền phù hợp.
8. Kiểm tra release notes/CVE và compatibility matrix; nêu rõ các thay đổi có nguy cơ security.
9. Chuẩn bị artifact/package **bản cũ** và lệnh rollback đã thử.
10. Phân công owner, người phê duyệt, điều kiện dừng/rollback và thời điểm quan sát sau update.

### Giai đoạn B — test candidate

~~~bash
# Chỉ đọc: xác định đúng Docker context/Engine.
docker context show
docker version
docker compose version

# Candidate standalone đã verify (ví dụ Linux x86_64 từ lab).
./tools/docker-compose-linux-x86_64 version

# Validate model trong sandbox, không tạo containers.
./tools/docker-compose-linux-x86_64 \
  -p compose-upgrade-preview \
  -f compose.yaml -f compose.preview.yaml \
  --env-file env/lab.env \
  config --quiet
~~~

Đây là lệnh **lab**; trên project thật thay đường dẫn theo quyền và tài nguyên thực. Không tự chuyển Docker context sang production chỉ vì candidate pass.

Thứ tự gate:

- `config` và semantic model diff.
- `--dry-run` khi có, xem container nào dự kiến recreate/pull/build.
- Sandbox `up` và HTTP/DB/cache/service DNS/healthcheck.
- Thao tác `stop/start`, persistence và không làm mất named volumes.
- Test output CI và scripts phụ thuộc Compose.
- Staging/canary tương ứng với production.

### Giai đoạn C — áp package/CLI change có kiểm soát

Trên Linux repository-managed hosts, dùng package manager theo chính sách version pin. Với manual install, kiểm tra asset hash/signature và plugin path; với Docker Desktop, theo kênh update/chính sách Fleet và backup riêng của Desktop.

**Thao tác nâng Compose plugin thường không buộc xóa hoặc recreate containers đang chạy**, vì Engine tiếp tục quản lý chúng. Nhưng **lần gọi `docker compose up` tiếp theo** có thể phát hiện config/image thay đổi và tạo lại container. Vì vậy:

- Không gộp việc cập nhật plugin, đổi image tag, database migration và cleanup volume vào một thao tác duy nhất.
- Không dùng `docker compose down` như bước “chuyển phiên bản CLI”.
- Không dùng `docker compose down --volumes` hoặc `docker volume prune` để “làm sạch cache”.
- Không thêm `--remove-orphans` trừ khi đã liệt kê và phê duyệt những containers sẽ bị gỡ.
- Không dùng `docker compose pull` trong change “CLI only” nếu việc tải image mới chưa nằm trong kế hoạch.
- Không dùng `docker compose up --force-recreate` chỉ để chứng minh CLI mới hoạt động; đó là một thay đổi lifecycle khác.

### Giai đoạn D — postflight và quan sát

Ghi:

~~~bash
docker compose version
docker context show
docker version
docker compose ls --all
docker compose ps --all
~~~

Trong đúng thư mục và tham số project:

~~~bash
docker compose -p approved-project \
  -f compose.yaml \
  config --quiet

docker compose -p approved-project \
  -f compose.yaml \
  ps --all

docker compose -p approved-project \
  -f compose.yaml \
  logs --timestamps --since 10m --tail=100
~~~

Các lệnh chỉ minh họa; phải dùng **đúng list `-f`, profiles và `--env-file` mà production thật sử dụng**. Dùng sai project name khi postflight có thể khiến CLI không tìm thấy service, rồi người vận hành tưởng phải `up` lại.

Quan sát:

- Container IDs có thay đổi ngoài kế hoạch không?
- Health/readiness và endpoint nghiệp vụ có pass?
- Event stream có `destroy/create` hoặc restart loop không?
- Host ports, bind IP và DNS routing có đúng?
- Named volumes/external volumes vẫn mount đúng source?
- DB/readiness và secrets/credentials có được cấp đúng service?
- Ảnh hưởng tới build pipeline, pulls, logs, Docker Compose output parsers?
- Chênh CPU/RAM/I/O/disk do thay runtime behavior có nằm trong ngưỡng?
- Có lỗi mới ở Docker Engine daemon logs không?

## 9. Kế hoạch rollback nếu gặp regression

Rollback cần **tách ba trường hợp**:

| Mức lỗi | Giải pháp | Điều không được giả định |
| --- | --- | --- |
| CLI mới parse/model sai nhưng chưa `up` | Không rollout; chạy lại binary/package cũ trong sandbox để xác minh | Không cần xóa containers/volumes |
| Đã nâng CLI trên host, containers vẫn ổn | Khôi phục plugin package/binary cũ đã duyệt, kiểm tra version/path, revalidate model | Plugin rollback **không tự rollback** application image/config |
| Đã `up` và recreate/upgraded app/data | Kế hoạch application rollback/restore riêng; kiểm tra schema/data compatibility | Đổi Compose CLI về bản cũ **không đảo ngược** migration, dữ liệu mới hay volume changes |
| Cập nhật Docker Desktop/Engine cùng lúc | Dùng rollback/backup theo platform/vendor, kiểm tra Engine data directory và VM | Không tự downgrade Engine storage/metadata bằng cách ghi đè binary |
| Secret bị gắn nhầm hoặc lộ | Thu hồi/rotate credential, sửa grants/target, audit | Chỉ rollback CLI không xóa được secret đã lộ |
| Published port bị mở thêm | Chặn exposure qua firewall/proxy được phê duyệt, sửa merge, deploy model đúng | `config --quiet` pass không có nghĩa port đã an toàn |

### 9.1. Các điều kiện dừng rollout sớm

Dừng ngay việc mở rộng rollout nếu gặp một trong các điều sau:

- Candidate không parse được model cần dùng, hoặc silently bỏ qua field bắt buộc.
- Model sau merge có **thêm host port** hoặc đổi host bind IP ngoài kế hoạch.
- Service nhận thừa secret/config grant hoặc mount nhầm volume.
- Candidate muốn recreate DB/cache/app ngoài phạm vi được phê duyệt.
- Health/readiness/smoke test fail, crash loops hoặc lỗi authorization tăng.
- Chuyển project/volume identity làm dữ liệu trông như “biến mất”.
- Engine không tương thích API, Docker daemon lỗi hoặc Buildx không xây được image chuẩn.
- Không thể lấy binary cũ/restore state cần thiết theo RTO.
- Logs/monitoring không đủ để quyết định có nên tiếp tục.
- Change window hết hoặc không còn người chịu trách nhiệm theo dõi.

### 9.2. Rollback một CLI plugin được quản lý bằng package

Cách chính xác phụ thuộc package repo và distro:

1. Xem package version **trước upgrade** đã ghi trong change request.
2. Kiểm tra artifact/package đó còn sẵn và có checksum/nguồn tin cậy.
3. Áp package version cũ bằng cơ chế quản lý package chính thức, nếu được vendor hỗ trợ.
4. Kiểm tra plugin path và `docker compose version` thực sau rollback.
5. Chạy `config --quiet`/semantic diff và đánh giá state container **trước khi gọi `up`**.
6. Ghi lại hành động trong change audit.

**Không tự chạy `apt-get remove docker-compose-plugin` trên host để rollback** nếu chưa kiểm tra rằng lệnh này sẽ làm mất CLI cần cho các deploy/CI khác. Và đừng xóa một binary user-level override mà chưa biết nó có phải bản duy nhất được dùng hay không.

### 9.3. Rollback không phải “down tất cả rồi up bản cũ”

Một anti-pattern:

~~~bash
# KHÔNG LÀM trên production chỉ để rollback CLI:
docker compose down --volumes
docker compose up -d --build --force-recreate
~~~

Lệnh trên có thể xóa database/uploads named volumes, build/pull image khác và recreate mọi container. Nó không phải quy trình rollback CLI.

Rollback công cụ ưu tiên khôi phục **executable/plugin selection** và đánh giá model, để Engine tiếp tục giữ data/runtime không bị can thiệp ngoài ý muốn. Nếu cần restore application/database, đó phải là một change/incident procedure riêng với backup/approval.

## 10. Các sự cố nâng cấp thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `docker compose` vẫn in version cũ sau khi cập nhật package | User-level plugin path đang override bản package | `docker info --format` plugin path, kiểm tra quyền/path, sửa theo change |
| `docker-compose` và `docker compose` khác kết quả | Hai executable khác nhau (V1 legacy/plugin/standalone) | Ghi cả hai version, chuẩn hóa lệnh dùng trong CI |
| CI runner hiểu YAML nhưng laptop không | Mismatch Compose CLI feature floor | Pin bản CLI min trong runners/dev image |
| Parser báo unknown tag `!override` | Compose trước ngưỡng hỗ trợ hoặc dùng generic YAML linter | Nâng CLI/linter đúng loại, không xóa tag vô điều kiện |
| Merge làm hai ports cùng published | Không dùng `!override` hoặc kỳ vọng sequence bị thay khi thực tế append | Xem `config` canonical ports, thêm test ngữ nghĩa |
| `version: "3.8"` có warning obsolete | Top-level version không còn chọn schema | Review và bỏ field trong change riêng khi an toàn |
| `env_file.required:false` fail | CLI cũ hoặc path sai | Kiểm tra min version và file resolution |
| `env_file.format: raw` có biến khác kỳ vọng | Bản CLI thiếu feature hoặc parser format khác | Dùng test fixture non-secret chứa `$`/quotes |
| `config --quiet` pass nhưng `up` fail | Engine API/image/mount/secret/runtime khác | Dùng sandbox runtime, logs, Engine/Buildx versions |
| `--dry-run` là unknown flag | CLI cũ/khác | Kiểm tra `--help`, không dùng flag không hỗ trợ |
| `config --format json` diff lớn | Key order, normalization, serializer thay | So sánh semantic fields và JSON sorted |
| Project mới tự xuất hiện | Thiếu `-p` hoặc `name`/working directory thay | Ghi project name, `docker compose ls --all` |
| Container ID thay bất ngờ | `up` recreate theo config/image/policy, CLI behavior khác | Event timeline, diff config, image digest, labels |
| Named volume dường như trống | Project name đổi tạo volume vật lý mới | Kiểm tra `docker volume ls` theo project; đừng xóa volume cũ |
| Cache/DB chưa ready | Startup race, healthcheck/dependency khác | Logs, `service_healthy`, retry/reconnect trong app |
| CLI mới build lỗi | Buildx/BuildKit/Engine/architecture incompatibility | `docker buildx version`, builder info, CI build regression |
| Docker Desktop upgrade làm mount khác | Thay VM/filesystem sharing/OS behavior | Tách kiểm thử Desktop khỏi plugin-only |
| Docker context đang trỏ production | User chạy lệnh trên Engine remote khác | `docker context show` trước mọi lệnh làm thay đổi state |
| Service inspector nhìn thấy secret | Grant thừa hoặc mount host quá rộng | Review `services.<name>.secrets`/volumes, giảm quyền |
| Bind port thay từ loopback sang 0.0.0.0 | Model merge/interpolation sai | So sánh host_ip/published và firewall |
| CI script phụ thuộc bảng `ps` rồi lỗi | Output format thay theo CLI | Dùng `--format json` khi được hỗ trợ, parser có schema check |
| Log mới bị mất trường timestamp | CLI flags/driver/format khác | Kiểm tra `logs --timestamps` và retention |
| Plugin binary chạy sai architecture | Tải nhầm linux x86_64/arm64 | Chọn đúng release asset và checksum |
| Checksum không khớp | Binary bị lỗi hoặc nguồn không tin cậy | Dừng, tải lại từ nguồn chính thức, verify signature |
| Client và Engine API không tương thích | Docker CLI/Engine quá cũ hoặc remote daemon khác | Ghi Client/Server versions, thử Engine tương đương |
| Bản cũ không rollback được | Không lưu artifact/package/đổi Desktop cả Engine | Chuẩn bị rollback trước rollout; không downgrade data dir tùy tiện |
| `down --volumes` làm mất DB data | Dùng cleanup sai trong change window | Restore từ backup; loại bỏ lệnh phá hủy khỏi runbook |
| API vẫn running nhưng readiness 503 | Dependency hoặc credential lỗi | Health/ready, logs, DNS, secret paths, DB/cache |
| `--remove-orphans` xóa service ngoài ý định | Profile/file set khác giữa lệnh | Liệt kê containers/orphans trước, không tự động remove |
| Registry image bị đổi trong lúc upgrade CLI | Dùng mutable tag hoặc gọi `pull` không kiểm soát | Pin digest, tách image rollout khỏi CLI rollout |

### 10.1. Cách chẩn đoán theo ít thay đổi nhất

Trước khi “sửa nhanh” bằng `up --force-recreate`:

~~~bash
docker context show
docker version
docker compose version
docker buildx version
docker compose ls --all
docker compose ps --all
~~~

Với đúng model/project (lab minh họa):

~~~bash
docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env config --quiet

docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  config --services

docker compose -p compose-upgrade-base \
  -f compose.yaml --env-file env/lab.env \
  logs --timestamps --tail=100 app cache
~~~

Dùng `docker inspect` khi cần trạng thái/container ID và mount thực, nhưng **chỉ trích trường cần thiết**, tránh in environment/secrets đầy đủ. Nếu dữ liệu cần forensics, thu thập snapshot trước khi `down`/`rm`, vì xóa container sẽ làm mất metadata cần điều tra.

## 11. Checklist duyệt trước khi áp dụng CLI mới

1. **Xác định đúng CLI executable path**, không chỉ ghi lệnh `docker compose`.
2. **Ghi phiên bản hiện tại và ứng viên**, nguồn package/binary, checksum và kiến trúc OS.
3. **Ghi Docker context/Engine Client+Server**; phân biệt CLI local với daemon remote.
4. **Xác định change scope**: plugin-only hay Desktop/Engine/Buildx.
5. **Đọc release notes cho toàn bộ khoảng nâng cấp**, không chỉ bản đích.
6. **Liệt kê feature floors** của model mới, đặc biệt parser tags và long syntax.
7. **Không dựa vào top-level `version:`** để pin parser.
8. **Giữ exact `-f` order, `-p`, profiles, env files và cwd** ở mọi phép thử.
9. **Kiểm tra interpolation precedence**, không để shell variables âm thầm override target.
10. **`config --quiet` pass** trên mọi tổ hợp file/target cần deploy.
11. **Diff model JSON theo ngữ nghĩa**, không chỉ diff text/YAML.
12. **Kiểm tra published ports và host IP** để không mở ngoài ý muốn.
13. **Kiểm tra secret/config service grants và mount targets**, không đưa secret value vào logs.
14. **Kiểm tra named/external volumes và project identity** không dẫn tới đổi storage.
15. **Kiểm tra networks/service DNS** giữa các service cần liên lạc.
16. **Kiểm tra healthcheck/depends_on** bằng runtime trên sandbox.
17. **Kiểm tra `--dry-run` nếu CLI hỗ trợ**, phân tích proposed actions.
18. **Kiểm tra Buildx/images** nếu pipeline thực dùng `compose build/pull`.
19. **Chạy smoke test** API, DB, cache, network, config và secret mounts.
20. **Kiểm tra stop/start/data persistence**, không nhầm named volume là backup.
21. **Không tự thêm `--force-recreate` hoặc `--remove-orphans`** nếu chưa duyệt.
22. **Không chạy `down --volumes` để chuyển CLI version**.
23. **Giữ bản CLI cũ đã verify** và quy trình rollback từng package/platform.
24. **Có backup/restore plan** cho dữ liệu quan trọng nếu hành động sau upgrade có thể recreate/migrate.
25. **Kiểm thử CI parsers/logs và exit codes**, nhất là scripts dùng output tự do.
26. **Stage rollout** qua CI/dev/staging/canary trước production.
27. **Đặt điều kiện go/no-go** rõ: features, model, uptime, errors, latency, resource usage.
28. **Có người theo dõi** sau change window và đường liên lạc xử lý sự cố.
29. **Ghi lại outcome**: binary SHA/version, project IDs, test results, diff và quyết định.
30. **Đưa min CLI version vào repository policy** để ngăn model dùng feature vượt khả năng runner.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** `docker compose version` và `docker version` kiểm tra cùng một thứ không?  
**Đáp án:** Không. Lệnh đầu hiển thị Compose CLI; lệnh sau hiển thị Docker CLI/Engine Client và Server.

**Câu 2.** Nâng Compose plugin trên laptop có tự nâng remote Docker Engine không?  
**Đáp án:** Không. Plugin là client, daemon thuộc host/context riêng.

**Câu 3.** Nâng Docker Desktop có nhất thiết là plugin-only không?  
**Đáp án:** Không. Desktop có thể cập nhật Compose, Engine, CLI, VM/networking và Buildx cùng lúc.

**Câu 4.** Lệnh `docker-compose` dấu gạch nối luôn là V1 cũ không?  
**Đáp án:** Không nhất thiết, nhưng có thể trỏ executable khác. Cần kiểm tra version/path, không suy từ tên lệnh.

**Câu 5.** Ghi `version: "3.8"` có bắt bản CLI mới dùng schema 3.8 không?  
**Đáp án:** Không. Top-level version hiện là informative/obsolete, không pin Compose CLI parser.

**Câu 6.** Để biết CLI có hiểu `!override` hay không, nên làm gì?  
**Đáp án:** Xem feature floor/release notes và chạy `config --quiet` trên file dùng tag với binary thực.

**Câu 7.** Khi override thêm port 18443 nhưng base có 18080, vì sao có thể xuất hiện cả hai?  
**Đáp án:** `ports` merge theo unique port key, hai published ports khác nhau thường được giữ cả hai trừ khi replace rõ bằng `!override`.

**Câu 8.** `!override` là tag YAML chung mà mọi linter đều hiểu không?  
**Đáp án:** Không. Đây là Compose-specific tag; generic YAML parser cần hỗ trợ hoặc cấu hình phù hợp.

**Câu 9.** `config --quiet` pass đã chứng minh secret file có permission đúng trong container chưa?  
**Đáp án:** Chưa, cần runtime test của service được cấp secret.

**Câu 10.** `--dry-run up -d` có thay runtime smoke test không?  
**Đáp án:** Không. Nó dự báo thao tác, không đảm bảo app health/DB/network/secret thực.

**Câu 11.** Vì sao so sánh JSON models cần xét semantic fields?  
**Đáp án:** Key order/normalization có thể đổi giữa CLI versions mà không đổi runtime intent.

**Câu 12.** Vì sao kiểm tra host IP của ports ngoài số port?  
**Đáp án:** Bind `127.0.0.1` khác `0.0.0.0` về phạm vi truy cập và rủi ro bảo mật.

**Câu 13.** Trong lab, project base và preview có cùng named volume không?  
**Đáp án:** Không theo default project-scoped naming; chúng chỉ chia sẻ nếu cố ý dùng external/fixed name.

**Câu 14.** Token trong lab được cấp cho inspector không?  
**Đáp án:** Không. Chỉ app có `services.app.secrets`; inspector chỉ kiểm tra không thấy secret file.

**Câu 15.** Vì sao không in `docker compose config` của production vào log CI?  
**Đáp án:** Có thể chứa environment resolved, secret paths và dữ liệu nhạy cảm.

**Câu 16.** Một candidate parser không hiểu field bắt buộc thì nên tự bỏ field để deploy không?  
**Đáp án:** Không. Cần nâng CLI tương thích, hoãn feature hoặc thiết kế model tương đương đã review.

**Câu 17.** Thay đổi Compose CLI có bắt buộc recreate mọi container đang chạy không?  
**Đáp án:** Không mặc định; containers do Engine quản lý. Nhưng `up` sau đó có thể recreate theo model/behavior và phải được kiểm tra.

**Câu 18.** `docker compose restart` có áp dụng Compose YAML mới không?  
**Đáp án:** Không; khi cần cập nhật service config phải dùng `up` đúng model để recreate khi thích hợp.

**Câu 19.** Vì sao không gọi `docker compose pull` khi change scope chỉ là CLI?  
**Đáp án:** Pull có thể làm đổi image khi tag mutable, tạo thêm biến gây khó chẩn đoán.

**Câu 20.** `down --volumes` có phải bước rollback CLI không?  
**Đáp án:** Không. Nó có thể xóa dữ liệu named volumes và không thay CLI binary.

**Câu 21.** Nếu `apt-get install docker-compose-plugin` thành công nhưng `docker compose version` không đổi, kiểm tra gì?  
**Đáp án:** Plugin path/overrides, package version thực và Docker CLI plugin discovery.

**Câu 22.** Vì sao cần bản binary/package cũ đã verify trước rollout?  
**Đáp án:** Để rollback CLI nhanh và có thể kiểm chứng provenance, không phải tìm một bản cũ bất kỳ sau sự cố.

**Câu 23.** Nếu CLI rollback rồi DB migration vẫn ở phiên bản mới, vấn đề được giải quyết chưa?  
**Đáp án:** Chưa chắc. Application/data rollback và schema compatibility là quy trình riêng.

**Câu 24.** `on-failure`, healthcheck và startup order có thể được kiểm tra bằng `config` thôi không?  
**Đáp án:** Không. Model parse chỉ một phần; cần thử lifecycle/runtime và dependency readiness.

**Câu 25.** Nếu CI runner pin CLI cũ còn developer dùng bản mới, rủi ro là gì?  
**Đáp án:** Developer commit field/tag mà runner không hiểu hoặc xử lý khác, làm deploy fail/sai.

**Câu 26.** Vì sao cần test các Compose profiles?  
**Đáp án:** Service tùy chọn có thể chứa feature/mount/secret chưa từng được parse hoặc chạy trong model mặc định.

**Câu 27.** Một project Docker Compose có thể rolling update zero-downtime chỉ nhờ đổi CLI không?  
**Đáp án:** Không. Cần topology, replicas, load balancer, traffic draining và kế hoạch rollout riêng.

**Câu 28.** Sau upgrade muốn biết app đã bị recreate hay chưa, so sánh gì?  
**Đáp án:** Container ID, events `destroy/create`, config/image, timestamps và deployment logs.

**Câu 29.** Khi binary asset checksum thất bại, hành động đúng là gì?  
**Đáp án:** Dừng, kiểm tra nguồn/cơ chế xác thực, không cài hoặc chạy binary chưa được tin cậy.

**Câu 30.** Tiêu chí kết thúc một change Compose CLI nên là gì?  
**Đáp án:** Version/path xác nhận, model semantic gates pass, runtime smoke pass, không có lifecycle/data/security regression, monitoring ổn và rollback sẵn sàng.

**Ghi nhớ:** **Nâng Compose CLI không chỉ là chạy lệnh update package.** Một thay đổi an toàn bắt đầu từ inventory đúng CLI/daemon/context, đọc release notes và feature floor, pin verified candidate, so sánh model theo ngữ nghĩa, thử trên project sandbox, kiểm tra data/secret/network/health, rồi mới rollout có quan sát và rollback. **Đừng để một thao tác cập nhật công cụ âm thầm biến thành thay image, recreate database hoặc xóa volumes.**

## Tài liệu tham khảo

- Docker Docs — [Overview of installing Docker Compose](https://docs.docker.com/compose/install/): Desktop, Linux CLI plugin và legacy standalone.
- Docker Docs — [Install/update Compose plugin on Linux](https://docs.docker.com/compose/install/linux/): package repository, manual install và verify version.
- Docker Docs — [Uninstall Compose](https://docs.docker.com/compose/install/uninstall/): plugin locations và cách xác định executable được cài.
- Docker Docs — [Compose release notes](https://docs.docker.com/compose/release-notes/) và [GitHub docker/compose releases](https://github.com/docker/compose/releases): thay đổi theo phiên bản, release assets và checksums.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `--dry-run`, `-f`, `-p`, profiles và flags.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): interpolation, canonical model, `--quiet`, `--format json`, service hashes.
- Docker Docs — [Compose Specification](https://docs.docker.com/reference/compose-file/): cấu trúc model hiện hành.
- Docker Docs — [Version and name elements](https://docs.docker.com/reference/compose-file/version-and-name/): top-level `version` obsolete/informative.
- Docker Docs — [Compose merge rules](https://docs.docker.com/reference/compose-file/merge/): mapping, sequence, ports uniqueness, `!reset` và `!override`.
- Docker Docs — [Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): thứ tự `-f`, đường dẫn tương đối, merge.
- Docker Docs — [Compose services](https://docs.docker.com/reference/compose-file/services/): `develop`, `attach`, runtime options.
- Docker Docs — [Compose container specification: env_file](https://docs.docker.com/reference/compose-file/container-spec/): optional `env_file.required` và `format: raw` cùng version floors.
- Docker Docs — [Compose workload specification: depends_on](https://docs.docker.com/reference/compose-file/workload-spec/): `restart: true`, `required: false` và health dependencies.
- Docker Docs — [Environment variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `--env-file` và precedence.
- Docker Docs — [Project names](https://docs.docker.com/compose/how-tos/project-name/): project identity và resource naming.
- Docker Docs — [Use profiles](https://docs.docker.com/compose/how-tos/profiles/): service profile selection và target behavior.
- Docker Docs — [Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-backed secrets và service-specific grants.
- Docker Docs — [Volumes in Compose](https://docs.docker.com/compose/how-tos/volumes/): named volumes và persistence.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate và lifecycle.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): tác động lên network, volumes và orphan resources.
- Docker Docs — [`docker compose events`](https://docs.docker.com/reference/cli/docker/compose/events/): timeline create/start/die/destroy.
- Docker Docs — [Docker Engine release notes](https://docs.docker.com/engine/release-notes/): đọc riêng nếu upgrade Engine trong cùng change.
- Docker Docs — [Buildx](https://docs.docker.com/build/buildx/): công cụ build và mối liên hệ với BuildKit.
