# Dọn tài nguyên của tác vụ CI mà không ảnh hưởng công việc khác

## 1. CI hoàn thành nhưng Docker host ngày càng đầy: vấn đề thực sự là gì?

Một máy chạy CI được chia sẻ bởi nhiều tác vụ: pipeline A build API, pipeline B kiểm thử integration với database, pipeline C publish image. Mỗi job có thể tạo container, network, image tags, volume tạm và cache. Nếu job kết thúc nhưng không cleanup, Docker host có thể thiếu disk, hết subnet/IP hoặc tồn tại tài nguyên không còn người quản lý. Nhưng một lệnh dọn “mọi thứ không dùng” có thể phá cache của job khác hoặc xóa dữ liệu vẫn cần giữ.

Ví dụ nguy hiểm trên runner dùng chung:

```bash
# ANTI-PATTERN: không thực hiện trên shared runner.
docker system prune -a --volumes --force
```

Lệnh trên không biết container hay volume nào thuộc về **job vừa kết thúc**. Tài nguyên được đánh giá “không dùng” ở thời điểm dọn chưa chắc là thứ được phép xóa. Một job khác có thể đang chuẩn bị dùng image cache, một volume tạm có thể chứa artifact chưa được thu thập, hoặc một service đang giữa giai đoạn thay container.

**Nguyên tắc:** cleanup là hành động dựa trên **quyền sở hữu và vòng đời**, không dựa đơn thuần trên việc Docker coi tài nguyên đang “unused”.

Trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này kết nối Docker Engine, container/network/volume, BuildKit cache, Compose và quy trình CI/CD nhằm giúp runner được dọn sạch **có kiểm soát, có bằng chứng và không đụng chạm công việc khác**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại tài nguyên Docker được tạo bởi một job và tài nguyên chia sẻ.
2. Thiết kế namespace/identity riêng cho mỗi lần chạy CI, tránh va chạm giữa các job song song.
3. Dùng `docker compose -p` để quản lý container/network theo project và cleanup đúng phạm vi.
4. Viết shell `trap` dọn ngay cả khi test thất bại và vẫn bảo toàn exit code.
5. Dọn container tạo bằng `docker run` theo ID/label đã xác minh, không xóa theo tên chung.
6. Hiểu vì sao image, named volume, build cache và Buildx builder cần policy khác nhau.
7. Xử lý job bị kill/timeout và tài nguyên mồ côi mà không đụng tài nguyên job đang chạy.
8. Thiết kế shared runner an toàn hơn qua phân tách Engine, quyền truy cập và audit.

### 1.2. Một thay đổi nhỏ có thể ảnh hưởng nhiều pipeline

```mermaid
flowchart TD
    E["Shared Docker Engine"] --> A["Job A: compose project ci_A"]
    E --> B["Job B: compose project ci_B"]
    E --> C["Job C: buildx builder / cache"]
    E --> S["Shared image cache / base images"]
    A --> AC["Containers + network A"]
    B --> BC["Containers + network B"]
    C --> CC["Build artifacts / cache C"]
    D["Cleanup của Job A"] --> AC
    D -.->|"Không được xóa"| BC
    D -.->|"Không được prune"| CC
    D -.->|"Không được prune"| S
```

Nếu mỗi job có một Engine/VM/runner ngắn hạn riêng, toàn bộ VM có thể được hủy sau khi artifact đã thu thập; đó là cách cô lập mạnh. Khi nhiều jobs chia sẻ Docker daemon, cần **định danh và quy tắc ownership** chặt chẽ hơn.

## 2. Phân biệt ba loại tài nguyên trước khi quyết định xóa

| Loại | Ví dụ | Ai có quyền quyết định cleanup? | Xử lý khuyến nghị |
|---|---|---|---|
| **Chỉ thuộc job** | Container test, network Compose riêng, file tạm riêng, named volume được tạo dành riêng cho job | Job owner/CI orchestrator | Dọn khi job kết thúc sau khi thu thập evidence |
| **Được dùng chung** | Base image layers, Docker daemon, registry mirror, BuildKit cache của builder chung, network shared | Quản trị runner/nền tảng | Có retention/quota/GC policy riêng, không để một job prune |
| **External/persistent** | Volume database dùng chung, registry artifact đã push, network external, secret store, Docker socket | Service owner/platform/security | Không xóa theo lifecycle job trừ khi có hợp đồng explicit và approval |

### 2.1. Tài nguyên “không còn container dùng” chưa chắc thuộc job

Một image layer không được container nào dùng ngay lúc kiểm tra có thể là cache giúp các job khác build nhanh. Một named volume không được mount hiện tại có thể chứa dữ liệu test đã được lưu để debug. Do đó:

- **`docker image prune`** tìm image không còn được tham chiếu theo semantics prune, không lọc theo owner của CI job.
- **`docker volume prune`** có thể xóa volume không được container sử dụng, không hiểu hợp đồng retention của dự án.
- **`docker system prune`** có phạm vi đa loại tài nguyên và không nên là bước cleanup mặc định của một job trên shared Engine.
- **`docker builder prune`/`docker buildx prune`** có thể ảnh hưởng cache phục vụ nhiều builds.

Các lệnh trên có chỗ dùng trong **GC tập trung được quản trị**, nhưng không thay thế cleanup job-scoped.

### 2.2. Lưu ý tài nguyên bên ngoài Docker

CI có thể tạo:

- Thư mục làm việc Git/checkouts và artifacts.
- Container registry tags đã push.
- Credential file, Unix sockets hoặc SSH agents.
- Cloud test databases, buckets, tunnels hoặc ephemeral environments.
- Local port reservations, firewall rules hoặc temporary DNS entries.

`docker compose down` không xóa các tài nguyên bên ngoài project Docker. Mỗi loại phải có owner, chính sách thu thập/retention và quy trình dọn riêng. **Không xóa remote registry images chỉ vì job local đã kết thúc**: chúng có thể đang được deploy hoặc dùng làm release artifact.

## 3. Điều kiện an toàn tối thiểu của một thao tác cleanup

Một thao tác xóa nên vượt qua năm câu hỏi:

1. **Đúng Engine chưa?** `docker context show` chỉ tới daemon/runner dự kiến, không phải production hoặc một remote host khác?
2. **Đúng owner chưa?** Resource có ID/label/project name trùng định danh job, và định danh đó có đủ duy nhất không?
3. **Đúng lifecycle chưa?** Job đã kết thúc, artifacts/logs đã được thu thập; không có thao tác song song đang dùng resource?
4. **Đúng loại chưa?** Container/network tạm khác image cache, named volume và external network.
5. **Có thể khôi phục/điều tra không?** Có backup/evidence cần giữ, log deletion và xử lý lỗi cleanup?

### 3.1. Kiểm tra Docker context ở đầu và cuối job

```bash
# Lệnh chỉ đọc.
docker context show
docker version
docker info --format \
  'Engine={{.Name}} Root={{.DockerRootDir}} OS={{.OSType}}'
```

Nếu người vận hành dùng một remote context, `docker compose down` sẽ tác động **Engine từ xa**. Với Docker Desktop hoặc rootless mode, cũng phải xác định daemon thực chứ không suy theo thư mục hiện tại.

Trong CI, runner nên cố định Docker endpoint bằng cấu hình đáng tin và **không cho untrusted code đổi `DOCKER_HOST`, context hoặc Docker socket của cleanup phase**. Trên runner có quyền cao, cleanup của một job cần được cô lập khỏi code chưa đáng tin.

### 3.2. Dùng resource ID, không suy đoán theo tên dễ trùng

Tên như `test-db`, `integration-api`, `tmp`, `latest` có thể trùng giữa jobs. Nếu script làm:

```bash
# ANTI-PATTERN: không biết container này thuộc job nào.
docker rm -f test-db
```

thì một job có thể xóa database đang được job khác sử dụng.

Thay vào đó, dùng định danh job duy nhất, project Compose riêng hoặc **container ID đã ghi nhận sau khi tạo**. Việc dùng label để lọc hữu ích, nhưng label là metadata có thể được một actor có quyền Docker tạo/giả mạo; **label không phải boundary bảo mật giữa các users có quyền điều khiển cùng daemon**.

### 3.3. Không cho một job làm “janitor” toàn Docker host

Nên tách:

- **Job cleanup:** dọn những resource được tạo trong đúng job.
- **Runner garbage collection:** quy trình riêng theo TTL/quota, có lock, kiểm tra job còn hoạt động, owner và retention.
- **Platform maintenance:** xử lý data-root, disk, engine upgrades, shared cache, backup và registry retention.

Đây là ba trách nhiệm khác nhau. Không chuyển việc thứ hai/thứ ba vào shell `after_script`/`post` của mọi pipeline.

## 4. Định danh duy nhất cho mỗi lần chạy CI

Một pipeline có thể chạy lại, retry job, chạy nhiều nhánh đồng thời hoặc có nhiều projects trên cùng runner. Nếu tất cả dùng tên project Compose `integration-tests` thì cleanup của job A có thể dọn container của job B.

### 4.1. Xây project name từ metadata của CI

Ý tưởng:

```text
ci_<project-id>_<pipeline-id>_<job-id>_<attempt>
```

Ví dụ minh họa:

```text
ci_42_1087_90021_1
ci_42_1087_90022_1
ci_42_1087_90021_2
```

Những tên này khác nhau giữa job và retry. Các con số chỉ minh họa, **không được dùng làm định danh cố định cho runner production**.

**CI provider nào cũng có metadata khác nhau.** Một số cung cấp job ID riêng cho từng attempt, số khác dùng attempt tách biệt; nhiều CI installations có số ID trùng nhau. Trên runner dùng chung nhiều tổ chức, cần thêm runner/CI namespace đã được platform cấp phát hoặc một opaque unique ID từ orchestrator.

### 4.2. Chuẩn hóa và validate thay vì cắt chuỗi tùy ý

Một ví dụ Bash dành cho CI provider dùng các ID dạng số:

```bash
#!/usr/bin/env bash
set -euo pipefail

# CI platform phải cung cấp các giá trị đã được xác thực.
: "${CI_PROJECT_ID:?CI_PROJECT_ID required}"
: "${CI_PIPELINE_ID:?CI_PIPELINE_ID required}"
: "${CI_JOB_ID:?CI_JOB_ID required}"
: "${CI_RUN_ATTEMPT:=1}"

for value in "$CI_PROJECT_ID" "$CI_PIPELINE_ID" \
             "$CI_JOB_ID" "$CI_RUN_ATTEMPT"; do
  case "$value" in
    ""|*[!0-9]*) echo "CI ID must be numeric" >&2; exit 2 ;;
  esac
done

PROJECT="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}_${CI_RUN_ATTEMPT}"
printf 'Compose project = %s\n' "$PROJECT"
```

Script cố ý **không bỏ qua ký tự lạ**, không biến hai định danh khác nhau thành một slug chung khi normalize. Khi CI IDs là UUID/string, hãy thiết kế canonicalization và uniqueness riêng, bảo đảm ký tự hợp lệ, chiều dài giới hạn và không đụng project khác. Một hash rút gọn có thể dùng cho tên ngắn nhưng phải cân nhắc collision và lưu nguyên ID trong metadata audit.

### 4.3. Giữ nguyên project name trong toàn bộ vòng đời

```bash
docker compose -p "$PROJECT" -f compose.ci.yaml up -d
docker compose -p "$PROJECT" -f compose.ci.yaml ps -a
docker compose -p "$PROJECT" -f compose.ci.yaml logs --tail=100
docker compose -p "$PROJECT" -f compose.ci.yaml down
```

Lệnh `up` và `down` phải dùng **cùng `-p` và các file Compose có liên quan**. Nếu `up` chạy ở project A mà `down` mặc định tính project name từ thư mục khác, tài nguyên A vẫn tồn tại hoặc script có thể tác động project ngoài ý định.

### 4.4. Thêm labels để audit, không biến label thành quyền bảo mật

Docker Compose tự gắn các label như `com.docker.compose.project` và `com.docker.compose.service` cho resource do Compose tạo. Có thể gắn thêm nhãn business để trace:

```yaml
services:
  app:
    image: busybox:1.36
    labels:
      com.example.ci.owner: "integration-tests"
      com.example.ci.run-id: "${CI_RUN_ID:?CI_RUN_ID required}"
```

`CI_RUN_ID` phải do CI cấp và kiểm soát, không lấy giá trị trùng lặp do người dùng tùy ý cung cấp. Namespace `com.example.ci.*` chỉ là ví dụ; trong tổ chức nên dùng tên miền/định danh thực do mình sở hữu. Labels giúp lọc/quan sát, nhưng job khác có quyền Docker Engine vẫn có thể đọc hoặc dùng nhãn tương tự.

## 5. Docker Compose: vòng đời tài nguyên của project CI

Compose quản lý những resource nó tạo theo **project scope**. Trong một project tách biệt, lệnh:

```bash
docker compose -p "$PROJECT" -f compose.ci.yaml down
```

thường dừng/xóa containers và networks mặc định do project tạo. Nó **không đồng nghĩa xóa toàn bộ image, builder caches hoặc named volumes**.

| Hành động | Phạm vi chính | Rủi ro / điều kiện |
|---|---|---|
| `docker compose -p P up -d` | Tạo/start services/networks của P | Có thể trùng host port hoặc external resource |
| `docker compose -p P stop` | Dừng containers của P | Giữ container/network/volume cho debug |
| `docker compose -p P down` | Dừng/xóa containers và networks do P quản lý | Named volumes thường được giữ |
| `docker compose -p P down -v` | Ngoài down, xóa named volumes khai báo và anonymous volumes gắn với containers theo semantics Compose | Có thể **mất dữ liệu**; chỉ dùng khi ownership/data policy rõ |
| `docker compose -p P down --rmi all` | Ngoài down, xóa images được services dùng | **Không hợp lý mặc định trên shared Engine**; cache/image có thể dùng chung |
| `docker compose -p P down --remove-orphans` | Xóa thêm containers trong cùng project không còn trong config hiện tại | Chỉ an toàn khi P duy nhất và bạn sở hữu toàn bộ project |

Không thể dùng câu “Compose đã tự tạo resource” để suy rằng bạn sở hữu **external network/volume** đã được khai báo. `external: true` nghĩa resource có lifecycle bên ngoài project và không nên bị job xóa.

### 5.1. Vì sao ưu tiên `down`, không dùng `docker system prune`?

`down` có ý thức về một Compose project; một lệnh prune cấp Engine không biết job owner. Khi mỗi job có project name riêng và không dùng shared resources một cách ngầm định, `down` giúp giảm **blast radius**.

Nhưng nếu bạn cố tình gán hai jobs cùng `-p` hoặc dùng `container_name` tĩnh, Compose project isolation bị phá. Cleanup an toàn bắt đầu từ **lúc tạo resource**, không phải lúc gọi lệnh dọn.

### 5.2. Tránh `container_name` cố định trên runner dùng chung

```yaml
# ANTI-PATTERN khi có nhiều jobs song song:
services:
  db:
    image: postgres:17-alpine
    container_name: test-db
```

Tên Docker container là tài nguyên cấp Engine. Dù Compose projects khác nhau, `test-db` vẫn có thể trùng tên. Để Compose tự đặt tên theo project/service và replica, hoặc nếu có nhu cầu rất đặc biệt, dùng tên được platform cấp riêng cho từng job.

**Không đổi sang tên dựa trên branch** rồi coi là duy nhất: hai pipeline trên cùng branch vẫn có thể chạy đồng thời.

## 6. Lab A — Hai Compose jobs độc lập, dọn A không làm ảnh hưởng B

Lab này là minh họa trọng tâm của bài. Bạn sẽ tạo **hai Compose projects riêng** trên cùng Docker Engine, chạy container BusyBox đơn giản rồi dọn một project. Kết quả đạt khi project còn lại **vẫn hoạt động**.

### 6.1. Điều kiện và ranh giới

- Dùng Docker Engine/Compose plugin trong môi trường học tập, **không chạy trên production**.
- Có thể cần quyền pull `busybox:1.36` từ Docker Hub lần đầu.
- Không dùng `container_name`, không khai báo `ports`, không tạo volume, không gắn Docker socket.
- Hai tên `ci_cleanup_demo_a` và `ci_cleanup_demo_b` **chỉ dùng nếu chắc chắn chưa có project cùng tên**. Trong hệ thống CI thực, thay bằng IDs duy nhất được orchestrator cấp, như phần 4.
- Không sửa file cấu hình Docker daemon, không khởi động lại Engine.

Tạo thư mục lab riêng:

```text
ci-cleanup-lab/
└── compose.ci.yaml
```

### 6.2. File `compose.ci.yaml`

```yaml
services:
  probe:
    image: busybox:1.36
    command: ["sh", "-c", "echo job-started; sleep 600"]
    labels:
      com.example.ci.kind: "cleanup-lab"
    networks:
      - private

networks:
  private: {}
```

`sleep 600` giúp container còn chạy để quan sát trước/sau cleanup. Đây không phải app cần liveness/healthcheck; mục tiêu chỉ là giữ một tiến trình minh họa. Không phụ thuộc một cổng host, nên không có xung đột port giữa project A và B.

### 6.3. Preflight tránh xóa nhầm project đã tồn tại

Trong thư mục chứa `compose.ci.yaml`:

```bash
docker context show
docker compose version

docker ps -a \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker ps -a \
  --filter label=com.docker.compose.project=ci_cleanup_demo_b

docker network ls \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker network ls \
  --filter label=com.docker.compose.project=ci_cleanup_demo_b
```

Nếu một trong các project đã tồn tại, **không tiếp tục với tên đó và không chạy `down` để “làm sạch trước”**. Hãy dùng tên khác do chính bạn kiểm soát; nếu trong CI, yêu cầu platform cấp project name duy nhất.

Các lệnh trên chỉ là một bước quan sát. **Kiểm tra không tồn tại không phải locking nguyên tử**: nếu hai jobs đồng thời dùng cùng tên, cả hai vẫn có thể vượt qua preflight. Do đó bắt buộc có CI-run identity duy nhất và tránh phép ghép tên có collision.

### 6.4. Tạo hai project

```bash
docker compose -p ci_cleanup_demo_a -f compose.ci.yaml up -d
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml up -d

docker compose -p ci_cleanup_demo_a -f compose.ci.yaml ps -a
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml ps -a
```

Compose tự đặt tên containers/networks dựa theo project, ví dụ hình thức minh họa:

```text
ci_cleanup_demo_a-probe-1
ci_cleanup_demo_b-probe-1
ci_cleanup_demo_a_private
ci_cleanup_demo_b_private
```

Tên thực có thể khác tùy Compose version. Không viết script dựa trên một mẫu tên suy đoán nếu có thể dùng project labels và Compose CLI.

### 6.5. Xác minh cả hai đang chạy

```bash
docker compose -p ci_cleanup_demo_a -f compose.ci.yaml logs probe
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml logs probe

docker ps \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker ps \
  --filter label=com.docker.compose.project=ci_cleanup_demo_b
```

Kỳ vọng: có container cho project A và B, cả hai logs có `job-started`, hai project tách riêng. Nếu image pull thất bại do mạng hoặc Docker Engine không chạy, cần xử lý điều đó trước khi đánh giá cleanup.

### 6.6. Chỉ dọn project A

```bash
docker compose -p ci_cleanup_demo_a \
  -f compose.ci.yaml down
```

Lệnh được ràng buộc bằng **`-p ci_cleanup_demo_a`**, không dùng wildcard hay prune.

Kiểm tra lại:

```bash
docker ps -a \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a
docker network ls \
  --filter label=com.docker.compose.project=ci_cleanup_demo_a

docker compose -p ci_cleanup_demo_b -f compose.ci.yaml ps -a
docker compose -p ci_cleanup_demo_b -f compose.ci.yaml logs --tail=10 probe
```

**Điều kiện PASS:** containers/networks của A không còn (trong phạm vi do Compose quản lý), còn container của B vẫn chạy hoặc còn ở trạng thái dự kiến nếu đã hết `sleep`. Nếu B không còn, cần điều tra collision, thời gian container tự kết thúc hoặc một tác vụ cleanup bên ngoài; không kết luận ngay nguyên nhân do `down` nếu thiếu bằng chứng.

### 6.7. Dọn project B sau khi kiểm chứng

```bash
docker compose -p ci_cleanup_demo_b \
  -f compose.ci.yaml down
```

Không dùng `down -v` vì lab không có volume cần xóa. Lệnh `down` ở đây chỉ dành cho các project bạn đã tạo trong bài tập, không được tái sử dụng tùy tiện trên shared CI host đang chạy jobs khác.

### 6.8. Ma trận bằng chứng của lab

| Thời điểm | Project A | Project B | Kết luận |
|---|---|---|---|
| Trước lab | Không tồn tại | Không tồn tại | Không đụng tài nguyên cũ |
| Sau hai lệnh `up -d` | Container/network A | Container/network B | Hai nhóm độc lập |
| Sau `down` project A | A đã được dọn | B còn chạy/dữ liệu không đổi | Cleanup đúng phạm vi |
| Sau `down` project B | Không còn A | B đã được dọn | Không còn resource lab do Compose quản lý |

Lab chỉ xác minh containers/networks. **Image BusyBox có thể tiếp tục được giữ trong cache**, và đó không phải dấu hiệu cleanup thất bại trên shared runner.

## 7. Lab B — Dọn khi test thất bại nhưng giữ đúng exit code

Trong CI, một test thất bại phải làm job thất bại **ngay cả khi cleanup thành công**. Ngược lại, một test thành công nhưng cleanup lỗi không nên bị ghi thành hoàn toàn sạch sẽ.

### 7.1. Vì sao lệnh cuối có thể làm mất lỗi gốc?

Mẫu sai:

```bash
# ANTI-PATTERN trong script không bật chế độ kiểm soát lỗi:
run_integration_tests  # trả exit 17
docker compose down    # trả exit 0
# Script có thể kết thúc 0 -> CI báo PASS giả.
```

Mẫu khác cũng nguy hiểm: bật `set -e` rồi gọi `up -d`, nếu lệnh fail trước khi tới `down` thì resources đã tạo một phần vẫn còn. Phải đăng ký cleanup **trước thao tác có thể tạo resources**.

### 7.2. Script CI với trap và project identity riêng

Đoạn dưới giả định các biến ID dạng số được CI cung cấp, file `compose.ci.yaml` là file lab ở phần 6. Dùng Bash và chạy trên một **CI runner thử nghiệm đã được phép**. Không chạy nguyên văn trên shared runner thật khi chưa xác nhận project name unique và Docker context.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_PROJECT_ID:?}"
: "${CI_PIPELINE_ID:?}"
: "${CI_JOB_ID:?}"
: "${CI_RUN_ATTEMPT:=1}"

for value in "$CI_PROJECT_ID" "$CI_PIPELINE_ID" \
             "$CI_JOB_ID" "$CI_RUN_ATTEMPT"; do
  case "$value" in
    ""|*[!0-9]*) echo "Invalid CI identifier" >&2; exit 2 ;;
  esac
done

PROJECT="ci_${CI_PROJECT_ID}_${CI_PIPELINE_ID}_${CI_JOB_ID}_${CI_RUN_ATTEMPT}"
FILE=compose.ci.yaml

# Trên shared Engine, platform phải bảo đảm uniqueness:
# nếu thấy dấu vết trùng tên thì FAIL, không down "làm sạch".
if [ -n "$(docker ps -aq \
    --filter "label=com.docker.compose.project=$PROJECT")" ] ||
   [ -n "$(docker network ls -q \
    --filter "label=com.docker.compose.project=$PROJECT")" ]; then
  echo "Project collision: $PROJECT" >&2
  exit 3
fi

cleanup() {
  original_rc=$?
  trap - EXIT
  set +e
  docker compose -p "$PROJECT" -f "$FILE" down --timeout 15
  cleanup_rc=$?
  if [ "$cleanup_rc" -ne 0 ]; then
    echo "Cleanup failed for $PROJECT; escalate to runner owner" >&2
    if [ "$original_rc" -eq 0 ]; then
      original_rc=70
    fi
  fi
  exit "$original_rc"
}

# Gắn trap trước lệnh tạo container.
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker compose -p "$PROJECT" -f "$FILE" up -d
docker compose -p "$PROJECT" -f "$FILE" ps -a

# Smoke test phải thực sự trả non-zero nếu thất bại.
docker compose -p "$PROJECT" -f "$FILE" \
  exec -T probe sh -c 'test -x /bin/sh'

# Mô phỏng lỗi chỉ trong CI lab:
if [ "${SIMULATE_TEST_FAILURE:-0}" = "1" ]; then
  echo "Intentional test failure in isolated lab" >&2
  exit 17
fi

echo "CI checks passed"
```

**Điểm cần hiểu:**

1. `set -Eeuo pipefail` giúp phát hiện nhiều lỗi shell; `trap cleanup EXIT` chạy khi shell đi qua đường kết thúc thông thường.
2. `cleanup()` bắt `$?` **ngay lập tức**, tránh status gốc bị lệnh dọn ghi đè.
3. `down` chỉ áp dụng `PROJECT` và `FILE` đã chốt; không gọi prune hay `down -v`.
4. Khi test trả 17 nhưng cleanup thành công, script vẫn trả **17**.
5. Khi test pass nhưng cleanup thất bại, script trả **70** để CI không tuyên bố đã dọn sạch.
6. `trap INT/TERM` cho đường thoát có thể được xử lý, nhưng **SIGKILL, mất điện, node crash hoặc hard timeout có thể bỏ qua trap hoàn toàn**.
7. Preflight collision làm giảm rủi ro nhưng **không phải khóa nguyên tử**. Platform phải cấp project ID duy nhất, không để jobs tự đoán tên.

Đối với CI provider có hook after-job riêng, nó vẫn nên áp dụng scope này và giữ trạng thái test/cleanup rõ ràng. Hook ấy không được bảo đảm chạy sau khi runner bị cưỡng bức dừng.

### 7.3. Kiểm tra hai đường kết thúc

Trong môi trường lab, cung cấp CI IDs **thực sự duy nhất** do bạn kiểm soát cho một lượt thử (không dùng project đang tồn tại). Khi `SIMULATE_TEST_FAILURE=0`, mong đợi job pass và project đã dọn. Khi `SIMULATE_TEST_FAILURE=1`, mong đợi exit 17 nhưng project **vẫn được dọn**.

Không cần cố tình gửi `SIGKILL` vào CI runner để test cleanup. Test trường hợp signal/crash phải thuộc môi trường sandbox và có owner giám sát; khi runner chết đột ngột, nhiệm vụ dọn sẽ chuyển sang cơ chế thu hồi mồ côi.

### 7.4. Khi nào cần giữ resource để debug thay vì dọn ngay?

Một số pipeline có chế độ giữ container hoặc volume cho điều tra, nhưng cần:

- Được opt-in rõ và phê duyệt khi liên quan dữ liệu nhạy cảm.
- Ghi job owner, thời hạn retention, project name và lý do.
- Hạn chế quyền truy cập vào image, env, logs, volume chứa secret.
- Có expiration và cleanup do runner administrator quản lý.

Không để một biến `KEEP_EVERYTHING=true` bị untrusted PR tùy ý bật trên shared runner trong thời gian vô hạn.

## 8. Cleanup container tạo bằng `docker run` thay vì Compose

Không phải mọi CI job dùng Compose. Có job chỉ gọi:

```bash
docker run -d --name job-test busybox:1.36 sleep 120
```

Trên Engine dùng chung, `job-test` có thể trùng hoặc bị một job khác dùng. Nên tạo container với **run identity** và ghi lại ID thực.

### 8.1. Gắn nhãn và lưu container ID khi tạo

```bash
# RUN_ID phải là ID duy nhất do CI tạo/cấp phát.
: "${RUN_ID:?RUN_ID required}"
case "$RUN_ID" in
  *[!a-zA-Z0-9_-]*|"")
    echo "Invalid RUN_ID" >&2
    exit 2
    ;;
esac

CONTAINER_ID=$(docker run -d \
  --label "com.example.ci.run-id=$RUN_ID" \
  --label "com.example.ci.kind=ephemeral-test" \
  --name "ci-$RUN_ID-probe" \
  busybox:1.36 sleep 120)

printf 'Created container: %s\n' "$CONTAINER_ID"
```

`docker run` trả container ID khi chạy detached thành công. Nếu command fail, `CONTAINER_ID` không được coi là hợp lệ. Shell script phải có trap/cleanup theo vòng đời tương tự phần 7; nếu có nhiều containers, quản lý danh sách IDs thay vì một biến cuối.

### 8.2. Verify owner trước khi xóa

Chỉ dùng `CONTAINER_ID` mà job đã ghi nhận sau khi tạo. Thao tác thực cần kiểm tra container vẫn tồn tại và đọc đúng label sở hữu:

```bash
if docker container inspect "$CONTAINER_ID" >/dev/null 2>&1; then
  ACTUAL_RUN_ID=$(docker inspect "$CONTAINER_ID" \
    --format '{{index .Config.Labels "com.example.ci.run-id"}}')
  if [ "$ACTUAL_RUN_ID" = "$RUN_ID" ]; then
    docker rm -f "$CONTAINER_ID"
  else
    echo "Ownership mismatch; refuse deletion" >&2
    exit 4
  fi
fi
```

`docker rm -f` có thể gửi signal/kill đối với container chạy; chỉ dùng khi container thuộc job và đã hết thời gian cần giữ. Một lựa chọn ưu tiên hơn là stop graceful rồi remove theo runbook, đặc biệt nếu service cần flush logs/artifacts:

```bash
# Chỉ dùng trên container ID đã verify owner.
docker stop --time 10 "$CONTAINER_ID"
docker rm "$CONTAINER_ID"
```

Nếu `stop` trả lỗi vì container đã exited, cần kiểm tra trạng thái rồi xử lý theo nhánh thích hợp, không chuyển ngay sang xóa wildcard. Với ID có thể rỗng, luôn validate trước mọi lệnh xóa.

### 8.3. Vì sao không xóa mọi container theo một phần tên?

```bash
# ANTI-PATTERN: có thể khớp job khác.
docker ps -aq --filter name=test | xargs docker rm -f
```

Filter `name=test` không chứng minh quyền sở hữu. Thậm chí một label `com.example.ci.owner=tests` cũng có thể được nhiều jobs dùng. Cần định danh **duy nhất**, đối chiếu với manifest tài nguyên do job tạo, và quyết định dọn theo owner/lifecycle.

### 8.4. Container ID và label có cần cả hai?

ID giúp chọn đúng object đã tạo, label giúp **kiểm tra intent/audit**. Dùng cùng nhau mạnh hơn chỉ dùng name. Nhưng cả ID/label cũng không chống được job độc hại nếu nó có toàn quyền truy cập Docker daemon: job ấy có thể xóa resource của người khác bằng Docker API. Bảo mật thực sự cần **Engine isolation hoặc runner access controls**, không chỉ code cleanup đẹp.

## 9. Named volumes, anonymous volumes, bind mounts và dữ liệu cần giữ

Container/network có thể dọn theo project; dữ liệu thì cần suy xét thêm. Một volume chứa database phục vụ test, artifact chưa thu thập hoặc fixture đáng giữ không giống một container đã kết thúc.

### 9.1. Mỗi loại lưu trữ có vòng đời khác nhau

| Lưu trữ | Thường được tạo ở đâu | Hành vi khi `compose down` | Cách xử lý an toàn |
|---|---|---|---|
| **Named volume của job** | Compose `volumes` hoặc `docker volume create` | Thường được giữ, trừ khi dùng `-v`/xóa cụ thể | Xác minh owner và retention trước khi xóa |
| **Anonymous volume** | `VOLUME` trong image hoặc mount không tên | Không tự xóa theo `down` thông thường, khó gắn lại theo tên ổn định | Tránh tạo không cần thiết; thiết kế cleanup cụ thể hoặc ephemeral runner |
| **Bind mount** | Đường dẫn host runner | `down` không xóa nội dung host | Workspace/temp-dir owner và CI workspace cleanup riêng |
| **tmpfs** | File/directory lưu trong bộ nhớ tạm của container | Mất khi container bị xóa/dừng theo semantics runtime | Phù hợp dữ liệu không cần persistence, lưu ý memory limits |
| **External volume** | Platform hoặc service khác provisioning | Compose không sở hữu để dọn | Giữ nguyên; owner riêng thực hiện quản lý |

### 9.2. Nếu CI cần database test có dữ liệu tạm

Có hai lựa chọn:

- **Volume riêng theo job:** tạo tên/label duy nhất, sau khi tests và lưu artifacts xong mới xóa đúng volume đó. Không dùng chung tên `pgdata` giữa nhiều projects.
- **Ephemeral storage:** với data không cần persist qua container recreate, cân nhắc tmpfs hoặc dữ liệu được seed lại, tùy khả năng database và mức memory.

Đừng dùng `docker volume prune -f` để “dọn tất cả dữ liệu test” trên runner dùng chung. Nó nhìn trạng thái mount, không nhìn business ownership.

### 9.3. Minh họa tạo named volume có ownership

Trên **Engine lab**, với `RUN_ID` đã được CI cấp duy nhất và validate như phần 8:

```bash
VOLUME="ci_${RUN_ID}_scratch"

# Nếu đã tồn tại, dừng và điều tra. Không nhận vơ làm của mình.
if docker volume inspect "$VOLUME" >/dev/null 2>&1; then
  echo "Volume name collision: $VOLUME" >&2
  exit 4
fi

docker volume create \
  --label "com.example.ci.run-id=$RUN_ID" \
  "$VOLUME"
```

Đoạn trên chỉ tạo volume tạm có label; không mount vào production service. Nó không giải quyết hoàn toàn race tạo đồng thời: project/run ID độc nhất cần được **orchestrator bảo đảm**. Không xem label là bằng chứng mật mã.

### 9.4. Khi xóa volume, kiểm tra owner và người dùng cuối

Chỉ sau khi jobs/tests đã kết thúc, containers gắn volume đã dừng/xóa và dữ liệu cần lưu đã được thu thập:

```bash
if docker volume inspect "$VOLUME" >/dev/null 2>&1; then
  OWNER=$(docker volume inspect "$VOLUME" \
    --format '{{index .Labels "com.example.ci.run-id"}}')
  if [ "$OWNER" = "$RUN_ID" ]; then
    # docker volume rm sẽ từ chối khi volume còn đang được dùng.
    docker volume rm "$VOLUME"
  else
    echo "Volume owner mismatch: refuse deletion" >&2
    exit 5
  fi
fi
```

Không thêm `-f` để cố xóa khi volume đang có container dùng. Nếu bị báo `volume is in use`, kiểm tra container nào đang mount nó, tránh stop/remove tài nguyên của job khác. Tên và label đúng vẫn chưa đủ nếu volume **đã được trao cho một consumer có vòng đời riêng**.

### 9.5. Bind mount không do Docker tự xóa

Ví dụ service test có mount:

```yaml
services:
  app:
    image: busybox:1.36
    volumes:
      - type: bind
        source: ./test-output
        target: /results
```

`docker compose down` xóa container/network theo project nhưng không xóa `./test-output` trên host. Với CI, tốt hơn tạo thư mục scratch trong workspace riêng và để **runner workspace lifecycle** chịu trách nhiệm dọn sau khi upload artifacts.

Nếu script tự xóa, chỉ xóa **đường dẫn scratch chính xác mà chính job tạo**; không dùng `rm -rf "$WORKSPACE"` khi `WORKSPACE` có thể rỗng, symlink, trỏ ra ngoài root được phép hoặc là thư mục chia sẻ. Dùng `mktemp -d` với thư mục được cho phép, lưu absolute path, kiểm tra tồn tại/quyền sở hữu và bảo vệ khỏi thay thế symlink trước khi dọn.

### 9.6. `down -v` không phải default cleanup

Ví dụ một service CI có:

```yaml
volumes:
  testdb:

services:
  db:
    image: postgres:17-alpine
    volumes:
      - testdb:/var/lib/postgresql/data
```

Nếu project name duy nhất, volume thường được đặt tên có prefix project; nhưng đó vẫn là dữ liệu. Chỉ khi môi trường test **có hợp đồng dữ liệu disposable** và không có artifacts cần giữ mới xem xét:

```bash
# CHỈ TRONG CI LAB với project unique, dữ liệu dùng một lần.
docker compose -p "$PROJECT" -f compose.ci.yaml down -v
```

Trong sản phẩm này, lệnh là **ví dụ theo điều kiện**, không phải bước mặc định của lab phần 6. Với external volume, không xóa bất kỳ thứ gì chỉ vì cùng project dùng nó; owner của external resource phải quản trị riêng.

## 10. Image tags, layers, BuildKit cache và Buildx builders

Đây là nhóm dễ gây mất hiệu năng cho jobs khác khi bị xóa theo cách “dọn sạch Docker”.

### 10.1. Image tag riêng khác shared image layers

Một job có thể build:

```bash
# Template: RUN_ID đã được cấp từ CI, tên image repo đã kiểm soát.
docker build -t "ci-local-api:$RUN_ID" .
```

Tag `ci-local-api:$RUN_ID` có thể là alias dành riêng cho job, nhưng các **layers** bên dưới có thể được cache/chia sẻ với image khác. Khi cleanup, không dùng `docker image prune -a` chỉ để xóa tag đó.

Nếu tổ chức có chính sách loại bỏ image tag local của job, trước hết xác minh exact tag/ID, không còn container dùng và không có consumer khác dựa vào tag; sau đó có thể **untag đúng reference**:

```bash
# CHỈ khi tag chính xác thuộc job, không dùng wildcard.
# docker image rm "ci-local-api:$RUN_ID"
```

Lệnh bị comment vì image có thể còn phục vụ bước test hoặc incident analysis; **nếu không chắc quyền sở hữu, giữ cache và để runner GC xử lý**. Không dùng `docker image rm -f` để ép dọn shared layers.

### 10.2. `docker image ls` không cho biết quyền sở hữu

```bash
docker image ls
docker system df
```

Hai lệnh quan sát dung lượng/tên image, nhưng không khẳng định image nào là artifact của riêng một job. Docker image có thể có nhiều tags; một tag bị xóa chưa chắc layers biến mất. Đó là hành vi bình thường của content-addressed image store.

Đối với image đã push registry, lifecycle có thể thuộc **release retention**. Không xóa remote image/tag/digest sau khi job xong nếu chưa được release owner cho phép.

### 10.3. Shared BuildKit cache là tài nguyên nền tảng

BuildKit cache giảm thời gian build, đặc biệt trong CI. Lệnh `docker builder prune` hoặc `docker buildx prune` có thể thu hồi cache đang có giá trị cho job khác khi dùng cùng builder/Engine.

Một pipeline nên:

- Dùng cache có namespace và policy rõ, ví dụ các cache refs riêng theo repository/branch khi phù hợp.
- Phân biệt cache được export tới registry/remote storage với local builder cache.
- Không gọi prune cache của **builder dùng chung** trong `after_script`.
- Để platform administrator cấu hình disk quotas, GC và retention trên shared runners.

**Cache không phải dữ liệu phát hành**, nhưng cũng không phải thứ một job bất kỳ có thể dọn theo ý riêng.

### 10.4. Nếu mỗi job có Buildx builder riêng

Ví dụ định hướng, chỉ dùng trong một runner có khả năng tạo Docker-container builder và tên được cấp riêng:

```bash
# BUILD_RUN_ID: identifier unique, validated; không đụng builder có sẵn.
BUILDER="ci_${BUILD_RUN_ID}_builder"

docker buildx create --name "$BUILDER" --driver docker-container

# Khi build, chọn đúng builder mà job sở hữu, không dựa vào default.
docker buildx build --builder "$BUILDER" \
  --platform linux/amd64 \
  --tag "ci-build-$BUILD_RUN_ID:local" \
  --load \
  .

# SAU khi output cần thiết đã lưu, chỉ remove builder do job tạo.
docker buildx rm "$BUILDER"
```

Đây là **template**, không chạy khi chưa có Dockerfile, CI-provided ID, Buildx và quyền tạo builder. `--load` trong ví dụ chỉ dành cho **một platform**, không đồng nghĩa xuất multi-platform index lên registry. Builder `docker-container` có thể tạo một container BuildKit và state riêng. Cleanup có thể loại bỏ state/cache của builder đó tùy cơ chế/flags, nên chỉ xóa khi đã xác nhận **builder không còn được job/runner khác dùng**.

Không dùng `docker buildx rm` lên builder mặc định hoặc builder được chia sẻ chỉ vì tên nó xuất hiện trong `docker buildx ls`.

### 10.5. Preflight builder ownership

```bash
docker buildx ls
docker buildx inspect "$BUILDER"
```

Những lệnh này dùng để **quan sát** builder đã xác định, không chứng minh nó thuộc job. Việc tạo/dọn builder nên được CI quản lý bằng một registry resource manifest và dựa vào ID chỉ job mình cấp phát; nếu tên đã tồn tại, **fail trước khi tạo, không “remove để lấy lại tên”**.

### 10.6. Khi runner là ephemeral

Một runner/VM/Engine được tạo mới cho mỗi job và bị hủy hoàn toàn sau khi artifacts được lưu có thể đơn giản hóa cleanup. Rủi ro chia sẻ giảm đáng kể vì không có job khác cùng daemon; tuy vậy cần:

- Bảo đảm VM/runner thật sự **chỉ thuộc một job**.
- Không để credentials/volume/host mounts nằm trên hệ thống ngoài VM mà không được dọn.
- Upload logs/test results trước khi hủy.
- Áp dụng TTL/kill/reaper cho VM mồ côi.
- Quản lý remote cache và registry artifacts riêng.

**Ephemeral runner là kiến trúc cô lập**, không phải giấy phép cho job dùng `docker system prune -a --volumes` trên mọi context.

## 11. Race condition, concurrency và retry: nguồn gốc của xóa nhầm

CI không phải một script chạy đơn lẻ. Có nhiều pipeline đang làm việc trên một Docker host, và scheduler có thể restart/retry jobs sau timeout. Cleanup an toàn phải chịu được tính đồng thời đó.

### 11.1. Tại sao đặt project name theo branch không đủ?

Ví dụ hai jobs của `feature/payment` cùng chạy:

```text
Job 101 → project feature_payment
Job 102 → project feature_payment
```

Job 101 finish và chạy `docker compose -p feature_payment down`, trong khi Job 102 vẫn đang test. **Tên project giống nhau biến hai jobs thành cùng nhóm tài nguyên Compose**, phá giả định ownership.

Nguyên tắc: project name cần ràng buộc với **mỗi job attempt**, không chỉ repository, branch, commit SHA hoặc PR number. Một commit có thể được build nhiều lần song song.

### 11.2. Preflight “không tồn tại” không thay thế cấp phát ID duy nhất

Hai jobs có thể cùng quan sát “tên project X chưa tồn tại” rồi cùng tạo X. Đây là **time-of-check/time-of-use race** (TOCTOU).

```mermaid
sequenceDiagram
    participant A as Job A
    participant B as Job B
    participant E as Docker Engine
    A->>E: Kiểm tra project P có tồn tại?
    B->>E: Kiểm tra project P có tồn tại?
    E-->>A: Không thấy
    E-->>B: Không thấy
    A->>E: docker compose -p P up
    B->>E: docker compose -p P up
    A->>E: docker compose -p P down
    Note over B,E: Job B có thể bị ảnh hưởng
```

Giải pháp mạnh hơn:

- CI orchestration cấp **run identity duy nhất** theo phạm vi runner/daemon.
- Nếu có khả năng tái sử dụng cùng identity, dùng **lock do platform quản lý**, có TTL và xác minh trạng thái trước khi giải phóng.
- Không dùng cùng `-p` cho nhiều jobs đang chạy.
- Nếu yêu cầu isolation bảo mật giữa tenants, **tách Docker Engines/runners**, không dựa vào Compose project label.

### 11.3. External networks và volumes có thể phá project isolation

Ví dụ:

```yaml
services:
  app:
    image: busybox:1.36
    networks:
      - shared

networks:
  shared:
    external: true
    name: integration-network
```

Dù mỗi job có `-p` riêng, cả hai vẫn gắn vào `integration-network`. Compose `down` không xóa external network, và đó là **đúng**: mạng này thuộc lifecycle bên ngoài project.

Tương tự, external volume hoặc bind mount tới cùng host directory có thể khiến các jobs tương tác lẫn nhau. Nếu tests yêu cầu cô lập, dùng resource riêng cho từng job hoặc mô hình dữ liệu partition/locking được thiết kế; đừng mặc định `-p` là đủ.

### 11.4. Host port cũng là tài nguyên chung

Hai projects cùng khai báo:

```yaml
ports:
  - "127.0.0.1:8080:8080"
```

có thể xung đột vì cả hai muốn bind host port 8080 trên cùng Engine. Cách xử lý không phải chạy một job với quyền host network cao hơn.

Ưu tiên:

1. Test service-to-service trên Compose network qua service name, **không publish host port** nếu không cần.
2. Khi cần test từ host, dùng host port được CI/platform cấp duy nhất hoặc automatic port allocation và đọc port thực từ `docker compose port`.
3. Nếu yêu cầu chính xác một host port tĩnh, dùng runner/Engine cô lập hoặc lock job resource.

Trong lab phần 6 không dùng `ports` để tránh vấn đề này.

### 11.5. Image tag cũng có thể bị ghi đè đồng thời

`docker build -t app:ci .` của job A và B trên cùng daemon dùng **cùng tag mutable**. Job B có thể thay mapping tag trước khi A kịp chạy test, dù các image layers vẫn tồn tại.

Giải pháp: gắn tag riêng theo run ID, test đúng image ID/digest mà job vừa build; khi publish, ghi nhận registry manifest/index digest và không dựa vào shared floating tag trong pipeline.

## 12. Job bị timeout, bị hủy hoặc runner crash: vì sao vẫn có orphan?

`trap cleanup EXIT` giúp trong nhiều đường thoát thông thường, nhưng **không phải cơ chế thu hồi tuyệt đối**:

- `SIGKILL` không thể bị shell bắt.
- CI provider có thể dừng cả process group hoặc runner VM đột ngột.
- Máy mất điện, Docker daemon mất kết nối hoặc disk đầy giữa cleanup.
- Script bị kill trước khi ghi resource ID/label hoặc trước khi upload manifest.
- Plugin after-job/post-job có thể không chạy trong một số trạng thái.

Do vậy cần tầng thứ hai: **orphan detector/reaper** được quản trị bởi CI platform.

### 12.1. Tách job cleanup và reaper

```mermaid
flowchart LR
    J["Job-scoped cleanup: trap/finally"] --> S{"Cleanup thành công?"}
    S -->|"Có"| O["Ghi evidence, kết thúc job"]
    S -->|"Không / runner chết"| M["Resource manifest + labels + runner inventory"]
    M --> R["Platform orphan sweeper"]
    R --> C{"Owner job đã terminal và TTL qua?"}
    C -->|"Không"| W["Giữ nguyên, kiểm tra lại"]
    C -->|"Có"| D["Recheck owner, lease, consumers"]
    D --> E["Remove chỉ resource đã xác minh"]
    E --> A["Audit + alert nếu lỗi"]
```

Reaper không nên chạy bằng quyền CI job bình thường. Nó cần có **quyền/quy trình riêng**, hiểu trạng thái từ CI scheduler và không nhận một label đơn lẻ làm bằng chứng đủ để xóa.

### 12.2. Bản ghi mà reaper cần

| Trường | Ý nghĩa |
|---|---|
| CI provider/instance | Tránh ID trùng giữa nhiều CI installations |
| Project/pipeline/job/attempt ID | Xác định người sở hữu chính xác |
| Docker context/Engine identity | Biết tài nguyên nằm ở host nào |
| Compose project và resource IDs | Thu hồi theo danh sách do job tạo |
| CreatedAt/last heartbeat/lease | Biết tài nguyên có thể đã mồ côi từ bao giờ |
| CI job terminal status | Không xóa job còn running/queued |
| Cleanup status | Đã thử dọn? lỗi gì? |
| Retention flag/expiry | Giữ dữ liệu khi incident cần điều tra |
| Exception/owner/approval | Cho phép xử lý tình huống không bình thường |

Không dựa vào `CreatedAt > 30 phút` rồi kết luận resource mồ côi: integration test hợp lệ có thể chạy nhiều giờ.

### 12.3. Lệnh inventory chỉ đọc cho người quản trị

```bash
# Quan sát containers có nhãn CI riêng của tổ chức.
docker ps -a \
  --filter label=com.example.ci.kind=ephemeral-test \
  --format 'ID={{.ID}} NAME={{.Names}} CREATED={{.CreatedAt}}'

# Quan sát Compose project labels.
docker ps -a \
  --filter label=com.docker.compose.project \
  --format 'ID={{.ID}} NAME={{.Names}}'

docker network ls --filter label=com.docker.compose.project
docker volume ls --filter label=com.example.ci.run-id
docker buildx ls
```

Những lệnh trên **không xóa gì**. Một số tài nguyên có thể bị xóa/tạo ngay sau inventory; để xóa, reaper phải xác minh lại ngay trước thao tác và phối hợp lock/lease khi cần.

### 12.4. Thu hồi mồ côi nên có hai pha

**Pha 1 — Đánh dấu nghi mồ côi:**

1. Đọc inventory từ Engine và resource manifest.
2. Tra cứu trạng thái job qua CI scheduler **có thẩm quyền**.
3. Kiểm tra TTL/retention và có upload artifact đang dang dở không.
4. Phân loại containers, networks, volumes, builders và caches.
5. Tạo bản xem trước/dry run của các resource dự kiến xóa.

**Pha 2 — Xóa sau xác minh:**

1. Giữ lock/lease cần thiết, kiểm tra lại job vẫn terminal.
2. Đối chiếu exact IDs, owner metadata, Docker context và consumers.
3. Dừng/xóa containers theo graceful policy.
4. Xóa **network và volume chỉ thuộc job**, khi không còn consumers và không có retention requirement.
5. Xóa builder riêng nếu được cấp phát cho job; không prune shared caches/images.
6. Ghi ID đã xóa, thời điểm, kết quả và lỗi; cảnh báo nếu thiếu quyền hoặc ownership không khớp.

Đây là **quy trình vận hành**, không phải một lệnh shell xóa mọi thứ theo label. Khi phát hiện bất nhất, reaper nên **fail closed**: bỏ qua resource có tranh chấp và báo người quản trị.

### 12.5. TTL không phải sự cho phép xóa mọi thứ

TTL là một điều kiện để đánh giá orphan, không phải quyền sở hữu. Một volume có dữ liệu phục vụ incident review đã được đánh dấu `keep-until=...` có thể cần giữ sau khi job kết thúc. Ngược lại, một container đang chạy nhưng CI scheduler đã báo job terminal có thể vẫn đang thực thi do cleanup lỗi; cần quyết định phù hợp SLA và chính sách.

## 13. Artifact và logs phải được thu thập **trước** khi xóa container

Một cleanup quá sớm có thể làm mất evidence của chính test thất bại. Để tránh:

```text
Test run
   ↓
Ghi exit status
   ↓
Thu logs/metrics/results/coverage (sanitize)
   ↓
Upload artifact lên CI storage theo retention policy
   ↓
Cleanup container/network/volume riêng
   ↓
Verify đã dọn, giữ exit status gốc
```

### 13.1. Docker logs có thể mất khi container bị xóa

```bash
# Trước docker compose down, trong đúng project:
docker compose -p "$PROJECT" -f compose.ci.yaml ps -a
docker compose -p "$PROJECT" -f compose.ci.yaml logs \
  --timestamps --no-color --tail=200
```

Nếu muốn lưu logs thành CI artifact, đường dẫn phải nằm trong **workspace output của job** và được pipeline upload. Không gửi logs có token, password, request header Authorization hoặc dữ liệu khách hàng lên repository công khai.

Một số logging drivers/collectors không cung cấp logs giống nhau qua `docker logs`; việc không có output CLI chưa chắc chứng minh ứng dụng không phát log. Theo dõi collector tương ứng.

### 13.2. Thứ tự quan trọng khi có named volume

Với database/container integration test:

1. Dừng workload sinh dữ liệu mới hoặc tạo snapshot nhất quán theo loại DB.
2. Xuất test results và artifacts cần giữ.
3. Xác nhận upload/snapshot thành công.
4. Dừng/xóa containers của **job đó**.
5. Chỉ sau đó mới xét xóa named volume riêng, nếu disposable và không có retention exception.

Không xóa volume trước khi copy artifacts hoặc chạy `down -v` theo thói quen khi test fail. Một test fail chính là lúc có thể cần giữ log/fixture để điều tra.

### 13.3. Nếu artifact upload thất bại thì sao?

Phải có policy:

- Với dữ liệu test không nhạy cảm và có thể tái tạo: có thể retry upload hữu hạn rồi cleanup, ghi cảnh báo.
- Với dữ liệu cần cho incident nghiêm trọng: có thể chuyển sang **retention có TTL/approval**.
- Với dữ liệu nhạy cảm: không giữ vô thời hạn trên shared runner; dùng nơi lưu an toàn được phân quyền.

Đừng mặc định “upload fail thì không cleanup bao giờ” trên máy có hạn mức dung lượng. Cũng đừng mặc định “cleanup trước, lưu logs sau” khi logs chỉ tồn tại trong container.

### 13.4. Đừng để output artifact thành input build của job khác

Nếu CI dùng chung workspace hoặc BuildKit context:

- Không để logs/test coverage chứa token bị `COPY . .` đưa vào image.
- Dùng `.dockerignore` và workspace riêng cho outputs.
- Không tái sử dụng thư mục scratch giữa jobs mà không cách ly.
- Cleanup file tạm phải theo đúng root đã được job tạo, không xóa parent directory chia sẻ.

Việc dọn resources cuối job là quan trọng, nhưng **cô lập input ngay khi build** cũng cần thiết để tránh rò rỉ và nhầm artifacts giữa jobs.

## 14. Tích hợp cleanup vào các kiểu job CI khác nhau

### 14.1. One-shot test container

Nếu chỉ cần chạy lệnh test một lần và không cần container sống lâu để debug, Docker hỗ trợ:

```bash
# Chỉ dùng trong môi trường được phép pull image này.
docker run --rm --network none busybox:1.36 \
  sh -c 'echo ci-smoke; test -x /bin/sh'
```

`--rm` yêu cầu Docker tự xóa container khi nó kết thúc theo cơ chế runtime. Nó giúp giảm cleanup thủ công, nhưng **không bảo đảm thu hồi mọi resources job tạo**, ví dụ custom networks, named volumes, images, builders hoặc file host.

Nếu container bị dừng đột ngột do daemon/host lỗi, cần quan sát trạng thái thực. Nếu cần logs/coverage từ container sau khi exit, phải **xuất chúng trước khi container bị tự xóa**; `--rm` không phù hợp khi job cần giữ container để thu evidence sau đó.

### 14.2. One-shot service trong Compose

Với integration test có services phụ thuộc (ví dụ database + test runner), Compose hỗ trợ tùy chọn chạy foreground và kết thúc khi test container xong:

```bash
# TEMPLATE: yêu cầu service "test" trong compose.ci.yaml thực sự tồn tại.
docker compose -p "$PROJECT" -f compose.ci.yaml up \
  --abort-on-container-exit \
  --exit-code-from test
```

`--exit-code-from test` cho phép code kết thúc của service test được phản ánh ở lệnh Compose theo semantics của phiên bản hiện tại; `--abort-on-container-exit` dừng các service còn lại khi một container kết thúc. **Nó không tự xóa project containers/networks**; vẫn cần chạy `down` trong `trap/finally` sau khi thu logs/results.

Đừng dùng `-d` cùng mô hình muốn nhận exit code foreground này; detached execution sẽ cần cơ chế wait/inspect khác.

### 14.3. Pipeline jobs chạy trên Kubernetes hoặc cloud runners

Nếu CI thực thi các pods/VMs tự hủy theo TTL, Docker cleanup chỉ là một phần:

- K8s Job/pod TTL và namespace isolation không tự xóa registry tags hoặc object storage artifacts.
- Docker-in-Docker sidecar có image/cache/state riêng, chịu vòng đời của pod theo cấu hình.
- Remote Docker daemon **ngoài** pod có thể giữ containers/networks sau khi pod bị xóa.
- Cache được export tới registry/cloud storage phải theo retention của nơi đó.

Phải biết Docker Engine thực nằm ở đâu. “Runner pod đã mất” không chứng minh tất cả resources nó tạo trên một remote Engine cũng đã được dọn.

### 14.4. CI provider `after_script`, `post` và `finally`

Mỗi CI platform có cú pháp cleanup khác nhau. Một số hook chạy trong **shell hoặc container khác** nên các biến được đặt động trong main script không tự tồn tại.

Vì vậy cần ghi lại thông tin không nhạy cảm như `project ID`, created resource IDs và Docker context vào **job metadata/manifest được quản lý an toàn** để cleanup phase có thể tìm đúng tài nguyên. Tránh phụ thuộc một biến shell không được persist.

Không giả định hook sau job được chạy trong mọi dạng cancellation hoặc node loss. Đồng bộ với scheduler và có orphan reaper là phương án cho lỗi bất thường.

### 14.5. Dùng runner riêng cho job không đáng tin

Pull request từ fork/untrusted contributors có thể sửa Dockerfile hoặc shell test. Nếu chúng được phép gọi Docker socket rootful của shared host, actor có thể đọc/xóa containers và mounts của jobs khác bất kể bạn đặt labels/project names thế nào.

Vì thế, thay vì chỉ dựa vào lệnh cleanup, hãy dùng sandbox/isolated runners, credentials ngắn hạn, network egress policy và quyền registry tối thiểu. Với rootful Docker, quyền truy cập socket/`docker` group là **quyền có thể tương đương quản trị host**; tuyệt đối không coi đó là một quyền test ít đặc quyền.

## 15. Security boundary của shared Docker daemon

### 15.1. Project isolation là quản lý tên, không phải cách ly bảo mật

Compose project prefixes, Docker labels và container names có mục tiêu **tổ chức tài nguyên**. Chúng không ngăn một user có quyền Docker API gọi:

```text
docker rm -f <container-of-other-project>
docker volume rm <other-volume>
docker network rm <other-network>
```

Những dòng trên chỉ là **minh họa quyền nguy hiểm**, không phải lệnh cần chạy. Khi cùng daemon cho nhiều tenants, người nắm Docker API thường có thể vượt khỏi namespace do Compose tạo. Không giao Docker rootful socket cho untrusted jobs và mong labels sẽ bảo vệ jobs khác.

### 15.2. Thứ tự ưu tiên phòng vệ

| Biện pháp | Giúp hạn chế gì? | Giới hạn |
|---|---|---|
| Engine/VM ephemeral cho từng job | Tránh tác động chéo giữa jobs | Cần quản lý cost, cache, artifacts bên ngoài |
| Separate runners theo trust level | Giảm nguy cơ untrusted code truy cập production CI resources | Vẫn phải cô lập credentials và networks |
| Compose project ID duy nhất | Giảm xóa nhầm do đặt tên trùng | Không phải ACL/security boundary |
| Resource labels và manifest IDs | Trace/verify ownership | Có thể bị giả mạo bởi actor có Docker API |
| Minimal container privileges | Giảm khả năng container tác động host | Docker socket/privileged có thể phá mô hình |
| Scoped registry/CI credentials | Giảm tác động khi token lộ | Không sửa được Docker Engine bị chiếm |
| Cleanup trap + orphan reaper | Giảm resource leak | Cần lease, retention, failure handling |
| Host-level GC có quota và review | Giữ disk ổn định trên shared runner | Không thay job-specific cleanup |

### 15.3. Các anti-pattern bảo mật cần tránh

- Gắn `/var/run/docker.sock` vào untrusted container để chạy cleanup mà không có cơ chế bảo vệ.
- Dùng `--privileged` cho test containers chỉ để Docker CLI “hoạt động”.
- Cấp token registry admin cho job chỉ cần pull/test image.
- Đặt `DOCKER_HOST` trỏ tới production daemon trong CI config mặc định.
- Mount `/var/lib/docker` hoặc host root filesystem vào container test.
- Chạy `docker system prune --force` theo lịch ngay khi các jobs còn hoạt động mà không có GC coordination.
- Lưu toàn bộ `docker inspect`/`docker compose config` vào artifact công khai khi chúng có secrets.

**Cleanup phải làm giảm rủi ro, không được biến thành lý do mở thêm quyền.**

## 16. Quan sát, đo lường và cảnh báo cleanup

Cleanup có thể “thành công” ở cấp lệnh nhưng vẫn để lại tài nguyên không được theo dõi. Một runner dùng chung nên có số đo:

| Metric/evidence | Mục đích | Ai chịu trách nhiệm |
|---|---|---|
| Containers còn sót theo project/run ID | Phát hiện job chưa dọn | Runner platform |
| Networks theo CI label còn sau TTL | Phát hiện network orphan | Runner platform |
| Named volumes do CI tạo mà không có owner active | Kiểm soát disk và data retention | Runner/platform + data owner |
| Disk/inode usage của Docker Root Dir | Ngăn disk full | Platform |
| BuildKit cache usage và GC events | Cân bằng hiệu năng/dung lượng | Platform |
| Cleanup duration và exit code | Phát hiện timeout/lệnh lỗi | CI job |
| CI jobs terminal nhưng resources vẫn sống | Trigger orphan analysis | Scheduler/reaper |
| Registry artifact retention và storage | Giữ khả năng deploy/rollback | Release/registry owner |
| Incident hold/retention exceptions | Tránh xóa evidence cần giữ | Incident owner |

### 16.1. Lệnh quan sát không phá hoại

```bash
docker system df
docker ps -a
docker network ls
docker volume ls
docker image ls
docker buildx ls
```

Khi lưu output, thêm timestamp/context/Engine identity để phân biệt những lần chạy và tránh đánh giá nhầm dữ liệu của remote daemon.

### 16.2. Không dùng dung lượng host làm tiêu chí job ownership

`docker system df` cho biết tài nguyên nào chiếm chỗ, **không cho biết job nào được phép xóa chúng**. Nếu disk pressure cao do shared cache, phải áp dụng GC/quota theo policy. Nếu do job orphan, phải xác minh ownership từ scheduler/resource manifest trước khi xóa.

### 16.3. Nên có cảnh báo thay vì đợi disk đầy

Một số chỉ báo có thể gồm:

- Dung lượng/available inodes xuống dưới ngưỡng cảnh báo.
- Số orphan resources tăng liên tục.
- Cleanup fail rate hoặc median cleanup time tăng bất thường.
- Builder containers của job đã terminal tồn tại quá TTL.
- Một CI project thường xuyên để lại named volume sau thời điểm job kết thúc.

Ngưỡng cụ thể phụ thuộc dung lượng, tần suất jobs, retention policy và workload; không dùng một con số chung cho mọi tổ chức.

## 17. Troubleshooting khi cleanup không đúng kỳ vọng

| Triệu chứng | Giả thuyết ưu tiên | Hướng xác minh / sửa |
|---|---|---|
| Job A cleanup làm container job B biến mất | Trùng Compose project name hoặc script xóa theo tên/label quá rộng | Kiểm tra `-p`, labels, job IDs, thay cơ chế cấp phát unique |
| `docker compose down` báo không có gì nhưng vẫn còn container | Sai project, sai Docker context, file Compose khác hoặc orphan service | Đối chiếu `com.docker.compose.project`, context, cấu hình thực |
| Named volume còn sau `down` | Compose mặc định giữ named volumes | Đánh giá dữ liệu/owner rồi quyết định cleanup riêng |
| Network external không được xóa | Resource không thuộc project | Đúng kỳ vọng; để network owner quản lý |
| Job bị fail nhưng container còn | Không đăng ký trap trước `up`, runner SIGKILL/node crash hoặc cleanup lỗi | Kiểm tra job logs; bổ sung trap và reaper |
| Job test fail mà CI vẫn xanh | Cleanup command trả 0 ghi đè exit code test | Lưu original `$?`, preserve status trong `finally` |
| Tests pass nhưng CI xanh dù `down` fail | Cleanup error bị bỏ qua | Trả non-zero hoặc cảnh báo/handoff theo policy |
| Container lặp tên `test-db` | `container_name` tĩnh, nhiều jobs dùng chung Engine | Bỏ container_name hoặc dùng ID riêng |
| Docker host port 8080 đã được dùng | Hai projects publish cùng host port | Dùng service-to-service network, auto port hoặc isolated runner |
| Image tag `latest` trỏ build job khác | Hai jobs cùng dùng mutable tag | Run-scoped tag/digest, policy publish |
| `docker image rm` không giảm disk | Layers vẫn dùng chung hoặc cache còn được giữ | Kiểm tra `docker system df`, để GC admin xử lý |
| `docker image rm` từ chối | Image/container khác đang tham chiếu | Không ép `-f`, kiểm tra consumers |
| `docker volume rm` báo in use | Còn container dùng volume, có thể từ job khác | Inspect mounts, dừng đúng owner khi được phép |
| Build cache đầy disk | Shared builder cache thiếu GC policy | Admin thiết lập GC/quota thay vì job tự prune |
| `docker buildx rm` xóa nhầm builder | Dùng builder name mặc định/chung | Create dedicated builder và giữ manifest owner |
| CI job canceled không chạy after script | Runner hard timeout/signal bị kill | Orphan reaper có scheduler state và TTL |
| Reaper xóa resource của job còn chạy | Chỉ dựa vào tuổi resource, không kiểm tra lease/job | Recheck status, lock, active heartbeat và ownership |
| Logs mất ngay khi test fail | Container xóa trước khi collect artifacts | Thu log/test report trước `down` và upload an toàn |
| Secret nằm trong CI cleanup artifact | Lưu nguyên inspect/config/log | Chọn fields, redact, rotate token bị lộ |
| Docker context đổi giữa job | Untrusted job thay `DOCKER_HOST` hoặc context | Pin endpoint, isolate cleanup identity, verify Engine |
| Tên project khác nhau nhưng data chồng nhau | Shared bind mount/external volume/network | Kiểm tra external resource lifecycle và isolation |
| Runner mới vẫn thấy orphan từ lần trước | Engine/shared data-root không ephemeral | Kiểm tra runner architecture, reaper/TTL và leak history |
| Cleanup lặp lại báo resource not found | Resource đã bị dọn bởi lần trước hoặc race | Thiết kế cleanup idempotent có verify, không xóa wildcard để bù |
| Error `no space left on device` sau nhiều builds | Image/cache/volumes chưa có retention/GC | Phân loại đối tượng, áp dụng platform GC, tránh prune trong job |

### 17.1. `down` thất bại giữa chừng

Nếu một lệnh `docker compose down` trả lỗi vì network vẫn còn endpoints hoặc daemon API tạm thời không đáp ứng:

1. Ghi lại exit status, error logs và context.
2. Xem project containers/networks/volumes còn gì bằng lệnh **chỉ đọc**.
3. Xác định endpoint nào còn dùng network; không force-disconnect container của project khác.
4. Nếu tài nguyên vẫn thuộc job, thử cleanup có giới hạn theo runbook.
5. Nếu ownership/cross-job dependency không rõ, dừng và bàn giao runner administrator.

Không sửa bằng `docker network prune` hoặc restart Docker daemon hàng loạt khi một project cleanup fail.

### 17.2. Nếu cleanup hook chạy hai lần

Một CI framework hoặc reaper có thể gọi cleanup lại sau lần đầu. Cleanup nên **idempotent** trong phạm vi cho phép: project đã không còn là kết quả chấp nhận được, không lấy một ID cũ rồi áp nó cho resource mới. Việc “not found” có thể là bình thường, nhưng **ownership mismatch** không phải lỗi có thể tự động bỏ qua.

### 17.3. Nếu volume bị giữ lại vì investigation

Ghi rõ owner, lý do, TTL, nơi lưu secrets, người duyệt và điều kiện xóa. Không gắn thêm volume đó vào một job khác để “tái sử dụng cache” khi chưa có chủ trương; dữ liệu có thể chứa secret hoặc trạng thái test chưa sạch.

## 18. Runbook chuẩn: tạo, sử dụng, dọn và xác minh tài nguyên CI

Khi triển khai ở một CI platform thực, hãy dùng một runbook nhất quán thay vì để mỗi team tự viết lệnh xóa với phạm vi không rõ.

### 18.1. Giai đoạn trước khi tạo tài nguyên

| Kiểm tra | Tại sao cần? | Kết quả mong muốn |
|---|---|---|
| Docker Engine/runner được gán cho job | Tránh chạy trên production context | Engine identity đúng theo scheduler |
| Trust level của source/job | Không để untrusted PR dùng socket đặc quyền | Runner được cô lập phù hợp |
| Unique project/run ID | Tránh xung đột concurrent jobs/retries | Run ID có namespace và uniqueness |
| Resource types dự kiến | Biết container, network, volume, builder nào sẽ được tạo | Resource manifest/dự toán |
| Có external dependencies? | Tránh xóa shared volume/network/registry tag | Danh sách external resources giữ nguyên |
| Artifacts cần lưu? | Không xóa test logs/data quá sớm | Artifact collection plan |
| Cleanup failure policy | Phân biệt test fail với dọn fail | Exit semantics, alert và reaper owner |

Trên host chia sẻ, cần có chính sách duy nhất về Docker API endpoint, tên project và quyền tác động để tránh các jobs tự nhận chung một resource.

### 18.2. Giai đoạn tạo resource

1. Dùng `PROJECT`/`RUN_ID` duy nhất, không chỉ branch hoặc tên repository.
2. Dùng Compose `-p` cố định hoặc ghi lại container IDs từ `docker run`.
3. Gắn labels nhất quán cho các resource cần truy vết.
4. Tránh `container_name` cố định và host ports cố định.
5. Không mount external volume/data nếu test không cần.
6. Không dùng `privileged` hoặc gắn Docker socket cho mã không tin cậy.
7. Đăng ký cleanup trap/finally trước thao tác có thể tạo một phần tài nguyên.

### 18.3. Giai đoạn kiểm thử

- Chạy smoke/integration/security tests trong project của job.
- Ghi nhận test exit code, không để cleanup che mất kết quả.
- Thu logs, coverage, result files, container IDs và metrics được phép.
- Nếu một test thất bại, **không vội xóa log trước khi lưu**, nhưng cũng không tự giữ container mãi mãi.
- Đánh dấu artifacts cần lưu theo retention policy.

### 18.4. Giai đoạn cleanup

Thứ tự thường dùng:

```text
1. Dừng tạo thêm resources và thu artifacts
2. Dừng/xóa đúng containers của job (graceful nếu phù hợp)
3. Xóa đúng networks do project/job tạo
4. Đánh giá/xóa volumes riêng đã hết nhu cầu retention
5. Xóa Buildx builder riêng nếu được cấp phát cho job
6. Không prune images/cache/volumes dùng chung
7. Verify số resource còn lại và ghi kết quả
```

Nếu dùng Compose, bước 2–3 thường gộp vào `docker compose -p "$PROJECT" -f ... down`. Bước volume/builder cần decision riêng. Nếu cleanup bị lỗi, **không thay bằng lệnh rộng hơn**; cần dựa vào error và owner.

### 18.5. Giai đoạn hậu kiểm

Ví dụ các lệnh chỉ đọc trong đúng Engine:

```bash
docker ps -a --filter "label=com.docker.compose.project=$PROJECT"
docker network ls --filter "label=com.docker.compose.project=$PROJECT"

# Các volumes/builders riêng cần kiểm tra theo manifest của job:
docker volume ls --filter "label=com.example.ci.run-id=$RUN_ID"
docker buildx ls
```

**Điều kiện PASS không phải “không còn bất kỳ image nào trên host”**. Nó là:

- Containers/networks **thuộc job đã được dọn**.
- Volumes/builders riêng đã dọn hoặc đã được gắn retention exception rõ ràng.
- Những resources của jobs khác vẫn tồn tại/đạt trạng thái mong muốn.
- CI test result được giữ đúng, cleanup result được ghi.
- Shared image layers, cache, external resources không bị xóa do job cleanup.

### 18.6. Giao diện bàn giao từ job tới runner platform

Một mẫu metadata để audit, không chứa token:

```json
{
  "ci_instance": "ci.example.invalid",
  "project_id": "42",
  "pipeline_id": "1087",
  "job_id": "90021",
  "attempt": "1",
  "docker_engine": "runner-lab-01",
  "compose_project": "ci_42_1087_90021_1",
  "resource_types": ["containers", "networks"],
  "artifact_upload": "complete",
  "cleanup": "completed",
  "retained_resources": []
}
```

Đây là **ví dụ định dạng**. Trong hệ thống thật, tên trường phải theo schema nội bộ; không coi các chuỗi do job tự viết là dữ liệu có thẩm quyền nếu runner/scheduler có nguồn trạng thái đáng tin hơn. Nếu `cleanup=failed`, cần record exact IDs và lỗi để reaper xử lý.

## 19. Khi cleanup vô tình ảnh hưởng một job khác

Không chỉ cần phòng ngừa; runbook cũng phải nêu hành vi khi xảy ra sự cố.

### 19.1. Các tín hiệu cảnh báo

- Job B mất container đúng lúc Job A chạy `down`.
- Một host network có nhiều project endpoints đột ngột biến mất.
- Named volume bị xóa khiến database test/ứng dụng mất dữ liệu.
- BuildKit builder được chia sẻ bị remove, nhiều jobs build thất bại.
- Cache bị prune diện rộng, thời gian build tăng đột biến và disk/network load tăng.
- Cleanup logs có lệnh `prune -a` hoặc wildcard không có owner filter.

### 19.2. Phản ứng ban đầu

1. **Dừng thao tác cleanup rộng hơn** và giữ nguyên logs/evidence.
2. Xác định đúng Docker Engine/context và job đã phát lệnh.
3. Ghi thời gian, resource IDs, project labels, tên jobs và chuỗi command đã thực thi.
4. Thông báo owners của jobs/services bị ảnh hưởng; đánh giá có data loss hay security impact không.
5. Không tự recreate volume/database trống để “làm xanh CI” nếu có dữ liệu cần phục hồi.
6. Khôi phục service/cache/data theo owner-approved recovery plan.
7. Cập nhật isolation, unique naming, lock/lease và cleanup gates để ngăn tái diễn.

Khi ảnh hưởng production hoặc làm lộ secret, cần chuyển thành incident có quy trình phối hợp bảo mật, dữ liệu và hạ tầng; không chỉ sửa script rồi đóng ticket.

### 19.3. Bài học về kiểm soát blast radius

Một workflow cleanup được thiết kế tốt có hai tính chất:

- **Dù lệnh cleanup bị gọi nhầm thời điểm**, nó vẫn chỉ nhắm vào resource riêng của job và từ chối khi ownership không rõ.
- **Dù cleanup không chạy**, orphan reaper/TTL có thể thu hồi sau khi xác minh job đã kết thúc, không cần lệnh prune mọi tài nguyên.

Không có một cờ Docker CLI đơn lẻ bảo đảm cả hai tính chất. Chúng là kết quả của identity, isolation, lifecycle và audit.

## 20. Checklist kiểm tra trước khi đưa CI cleanup vào production runner

### 20.1. Quyền và phân vùng

1. Docker Engine/context dùng cho job có đúng host/runner được phép?
2. Untrusted PR code có bị tách khỏi rootful Docker socket và production secrets?
3. Mỗi job attempt có ID duy nhất trên đúng phạm vi shared daemon?
4. CI platform có quản lý collisions/locks thay vì tin preflight đơn lẻ?
5. Compose project name có được truyền nhất quán qua `-p` ở mọi lệnh?
6. Có tránh `container_name` và host port cố định giữa jobs song song?
7. External network/volume/registry artifacts có owner và retention riêng?
8. Quyền build/pull/push registry có được giới hạn tối thiểu?

### 20.2. Cleanup và dữ liệu

9. Cleanup `trap/finally` được đăng ký **trước** lệnh tạo resource?
10. Original test exit code được giữ sau cleanup?
11. Nếu cleanup fail mà test pass, job có báo lỗi đúng policy?
12. Không có `docker system prune`/`volume prune`/`builder prune` trong job-scoped cleanup?
13. `docker compose down` có dùng đúng project/file và tránh `-v` khi chưa có hợp đồng dữ liệu?
14. Với `docker run`, có lưu ID và verify label/owner trước xóa?
15. Với named volumes, có kiểm tra data retention và consumer trước xóa?
16. Có phân biệt bind mount host directory với volume do Docker quản lý?
17. Shared image cache và builder có được để platform GC xử lý?
18. Nếu job có dedicated Buildx builder, có record ownership và chỉ remove builder riêng đó?
19. Logs/test results/coverage có được thu thập trước khi xóa containers/volumes?
20. Artifact upload có redaction, retention và access control phù hợp?

### 20.3. Recovery và hậu kiểm

21. Job bị SIGKILL/timeout/node crash có orphan reaper do platform quản lý?
22. Orphan reaper có xác minh authoritative job status, TTL, locks và resource ownership?
23. Retention exceptions cho incident có owner/expiry rõ, không giữ vô thời hạn?
24. Cleanup có idempotent trong phạm vi an toàn và fail-closed khi ownership mismatch?
25. Có xác minh project A được dọn nhưng project B vẫn chạy trong lab?
26. Có ghi Docker Engine identity, project ID, created/deleted resource IDs và timestamps?
27. Có cảnh báo disk/inodes, orphan count, cleanup failures và shared cache pressure?
28. Có quy trình dừng cleanup rộng nếu phát hiện tác động chéo?
29. Có kiểm tra release artifacts/registry tags **không bị xóa** theo lifecycle job?
30. Runbook và script có được code review/test trên isolated runner trước khi sử dụng rộng?

Nếu một tiêu chí rủi ro cao chưa đạt, ưu tiên **runner isolation và phân tách quyền** thay vì bù bằng một script nhiều wildcard và hy vọng nó không chọn nhầm.

## 21. Câu hỏi tự kiểm tra

1. Tại sao `docker system prune -a --volumes` không phù hợp làm cleanup mặc định của shared CI job?
2. “Unused” và “job-owned” khác nhau như thế nào?
3. Phân biệt ephemeral per-job resource, shared cache và external/persistent resource.
4. Tại sao `docker context show` là bước preflight quan trọng?
5. CI job identity nên bao gồm những thành phần nào để tránh collision khi retry?
6. Vì sao tên project dựa trên branch hoặc commit SHA là chưa đủ?
7. Một preflight “project không tồn tại” có bảo vệ khỏi TOCTOU race không?
8. `docker compose -p P down` khác `docker system prune` ở phạm vi nào?
9. `docker compose down` mặc định có xóa named volumes và images không?
10. Khi nào `docker compose down -v` có thể hợp lý và khi nào nguy hiểm?
11. Tại sao `container_name: test-db` là anti-pattern trên runner chạy jobs song song?
12. Việc dùng external network có còn được Compose project isolation bảo vệ hoàn toàn không?
13. Hai projects có tên khác nhau nhưng cùng publish host port 8080 thì điều gì xảy ra?
14. Vì sao label giúp truy vết nhưng không phải một security boundary?
15. Tại sao Docker rootful socket nên được xem là quyền có thể tương đương quản trị host?
16. Khi dùng `docker run`, vì sao lưu container ID mạnh hơn xóa theo chuỗi `test` trong tên?
17. Vì sao cần verify label owner ngay trước khi xóa container/volume?
18. `docker run --rm` tự dọn những gì, và không dọn những gì?
19. Lệnh `docker compose up --exit-code-from test` có tự xóa toàn bộ project không?
20. Vì sao `trap cleanup EXIT` được đăng ký trước lệnh `up -d`?
21. Trong Bash, tại sao phải lưu `$?` trước khi thực hiện bất cứ lệnh cleanup nào?
22. Test trả 17 và cleanup trả 0 thì exit code cuối nên là gì?
23. Test trả 0 nhưng cleanup thất bại thì CI nên thể hiện ra sao?
24. Vì sao `SIGKILL` và node crash tạo khả năng còn container orphan?
25. Orphan reaper cần thông tin gì ngoài tuổi resource?
26. Tại sao không thể xóa tất cả resource có label `ci` sau khi quá TTL?
27. Vì sao `docker volume prune` không tự biết volume nào cần giữ để điều tra?
28. Tại sao `docker image rm` một tag chưa chắc giảm disk usage?
29. BuildKit shared cache nên do job cleanup hay runner platform GC quản lý?
30. Khi nào có thể xóa dedicated Buildx builder?
31. Vì sao logs/test artifacts phải được thu trước khi xóa container?
32. Nếu artifact upload thất bại, quyết định cleanup hay retention dựa vào những yếu tố nào?
33. CI jobs chạy trên ephemeral pods có bảo đảm remote Docker Engine cũng được dọn không?
34. Khi hai jobs cùng dùng một host directory bind mount, project names riêng có đủ cô lập dữ liệu không?
35. Những điều kiện nào cần đạt để tuyên bố cleanup thành công mà không ảnh hưởng jobs khác?

### Gợi ý đối chiếu

- **Câu 1–4:** Cleanup phải theo ownership/lifecycle, không theo “unused”. Docker context phải là đúng Engine của job.
- **Câu 5–7:** Run ID duy nhất theo job attempt và CI namespace; branch/commit không đủ; preflight thiếu locking dễ gặp race.
- **Câu 8–13:** Compose `-p` giới hạn project; `down` mặc định giữ image/named volume. `down -v` chỉ khi data disposable. External resources và host ports có thể vẫn chia sẻ.
- **Câu 14–18:** Labels/IDs hỗ trợ audit nhưng không thay Engine isolation. `--rm` chủ yếu dọn container khi exit, không dọn mọi Docker/host resource.
- **Câu 19–23:** Foreground test/Compose exit semantics cần `down` sau đó; trap sớm và bảo toàn original exit status.
- **Câu 24–27:** Runner crash cần reaper có scheduler status, TTL, lease/lock và resource manifest. Không dùng `volume prune` theo owner suy đoán.
- **Câu 28–30:** Images/layers/cache có thể chia sẻ; dedicated builder chỉ xóa khi đã xác nhận owner và không còn consumer.
- **Câu 31–35:** Thu artifacts trước khi down, chính sách retention khi upload fail, không quên remote/external state và chứng minh job khác không bị ảnh hưởng.

## 22. Kết luận

**Dọn tài nguyên CI an toàn không có nghĩa xóa càng nhiều càng tốt.** Nó có nghĩa là mỗi tác vụ tạo tài nguyên trong một **phạm vi được định danh duy nhất**, ghi được ownership, dọn đúng project/container/network/volume tạm khi hết vòng đời, bảo toàn kết quả test và giữ nguyên image cache, builder, external resources hoặc dữ liệu của job khác.

Đối với Compose, `docker compose -p <PROJECT> -f <FILE> down` là công cụ hữu ích khi project name thật sự duy nhất; `down -v` cần đánh giá dữ liệu riêng, còn `docker system prune` và các prune cấp Engine **không phải cleanup mặc định của một job**. Với `docker run`, cần ghi ID và verify owner trước khi xóa. Với job bị hủy đột ngột, cần orphan reaper do platform quản lý thay vì dựa hoàn toàn vào `trap`.

Khi kết hợp **CI identity, runner isolation, cleanup có exit semantics rõ, artifact retention, reaper có TTL/lock và hậu kiểm resources còn lại**, hệ thống CI/CD có thể chạy đồng thời, sử dụng tài nguyên hiệu quả và dọn sau mỗi job mà không gây gián đoạn hoặc mất dữ liệu của những công việc khác.
