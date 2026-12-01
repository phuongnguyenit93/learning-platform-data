# Bàn giao nhật ký, sức khỏe và thông tin phiên bản sau triển khai

## 1. Bàn giao sau triển khai: vì sao “đã chạy lệnh deploy” là chưa đủ?

Một lệnh `docker compose up -d` có thể trả exit code 0 khi container được tạo, trong khi ứng dụng vẫn khởi động lỗi, chưa kết nối được database, trả HTTP 500 hoặc đang chạy **image khác với release đã được phê duyệt**. Ngay cả khi `docker ps` cho thấy container `Up`, đội trực vận hành vẫn cần biết **đã triển khai phiên bản nào, kiểm tra sức khỏe ra sao, log và dashboard ở đâu, điều kiện nào phải rollback, ai chịu trách nhiệm nếu có sự cố**.

Bước **bàn giao sau triển khai** (*post-deployment handoff*) là chuyển từ người/công cụ thực hiện thay đổi sang người hoặc hệ thống chịu trách nhiệm duy trì dịch vụ. Đó không chỉ là một thông báo “deploy done”, mà là một bộ **bằng chứng có thể truy vết** và **quyết định chấp nhận trạng thái mới**.

Ví dụ: Nhóm phát triển triển khai API `orders` bằng Docker Compose trên một Linux host. CI báo đã build/push image `registry.example.com/team/orders:2.4.0`. Tuy nhiên, tag có thể bị thay đổi; một container vẫn chạy image cũ, healthcheck chỉ kiểm tra process còn sống và log HTTP 503 đang tăng. Nếu báo cáo chỉ ghi “Đã deploy 2.4.0”, đội on-call không có đủ dữ liệu để xác định tính đúng đắn hoặc khôi phục khi cần.

**Câu hỏi tối thiểu sau mỗi deployment:**

1. **Thay đổi gì?** Source commit, release ID, image repository/digest, Compose/Swarm spec, configs/migrations đã áp dụng.
2. **Thực sự chạy gì?** Container/service/task IDs, node hoặc host, số replicas, image identity của **instances hiện tại**, thời điểm rollout.
3. **Ứng dụng có khỏe không?** Container state, healthcheck, readiness, dependency checks, request-level smoke test và xu hướng SLI/SLO.
4. **Quan sát ở đâu?** Logs, metrics, traces, dashboard, alert rule, correlation IDs, retention và quyền truy cập khi có sự cố.
5. **Có rủi ro gì còn mở?** Warnings, failed tasks, schema migration, degraded dependency, giới hạn tài nguyên, exceptions.
6. **Ai chịu trách nhiệm?** Người thực hiện, người phê duyệt, primary/secondary on-call, điều kiện escalation.
7. **Lùi lại thế nào?** Digest release trước, cấu hình trước, khả năng re-pull/recreate, backup/migration compatibility và trigger rollback.

### 1.1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt trạng thái **deployed**, **running**, **healthy**, **ready** và **đáp ứng yêu cầu người dùng**.
- Thiết kế một gói bàn giao có thông tin nguồn mã, image digest, config revision, container/node identity, thời gian và quyết định release.
- Thu thập logs qua `docker logs`, `docker compose logs` hoặc nguồn tập trung, bảo toàn timestamp và không làm lộ secrets.
- Kiểm chứng Docker `HEALTHCHECK`, health status, container exit/restart, readiness/smoke tests, dependency connectivity và golden signals.
- Phân biệt **image tag**, **image config ID**, **registry manifest/index digest** và các labels OCI như `org.opencontainers.image.revision`.
- Quan sát version **đã chạy thật** trên container cụ thể, thay vì chỉ tin vào CI push hoặc YAML mong muốn.
- Viết mẫu handoff có người phụ trách, mốc xác nhận, links chứng cứ, ngưỡng theo dõi, rollback và recovery constraints.
- Thực hiện lab Docker Compose với Nginx tối giản, healthcheck, log và nhãn version; xác minh đầu/cuối mà không chạm workload production.
- Xử lý trường hợp deploy thành công về kỹ thuật nhưng healthcheck FAIL, lỗi 5xx tăng, log bị mất hoặc một replica đang chạy image cũ.
- Lập runbook và checklist release acceptance liên kết CI/CD, Docker Engine, monitoring và incident response.

Bài thuộc chương **Triển khai và phục hồi** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nó nối các phần Docker Engine, container lifecycle, Dockerfile/BuildKit, Compose, networking, volumes, bảo mật chuỗi cung ứng và chẩn đoán vào yêu cầu thực tế: **người tiếp nhận ca trực có thể chứng minh điều gì đang chạy và chủ động khôi phục khi hệ thống suy giảm**.

> **Phạm vi:** Ví dụ dành cho Docker Engine Linux containers, Docker Compose v2 và một số lệnh Swarm khi cần. Các tham số, giá trị SLI và đầu ra ví dụ là **minh họa**, không phải kết quả chạy lệnh thật. Chỉ thực hành trên daemon/host được phép; không chạy deploy, restart, prune hoặc rollback trên production chỉ để học. Không đưa credentials, dữ liệu cá nhân hay log nhạy cảm vào biên bản bàn giao.

### 1.2. Bàn giao là một “hợp đồng thông tin” giữa những vai trò

| Vai trò | Cung cấp | Xác nhận |
| --- | --- | --- |
| CI/CD hoặc release operator | Build/release digest, commit, change IDs, deployment command, outcome | Không bỏ qua failed jobs/steps |
| Application owner | Semantics health/readiness, migration impact, smoke tests và ngưỡng SLO | Chức năng nghiệp vụ hoạt động |
| Infrastructure/SRE | Host/node, networking/storage, CPU/RAM/disk, monitoring links, alert status | Năng lực vận hành và phục hồi |
| Security/release approver (nếu áp dụng) | Image provenance, vulnerability exceptions, secret/config changes | Release đáp ứng security gate |
| On-call người tiếp nhận | Ca trực, kênh escalation, runbook, rollback triggers | Có đủ bằng chứng và quyền để phản ứng |

Nếu một role không được chỉ định rõ, phần tương ứng phải ghi **NEEDS_REVIEW**, không tự gán “đã kiểm chứng”. Một handoff tốt là **đối tượng có thể review lại**, không phụ thuộc việc người đã deploy còn online.

## 2. Bốn lớp bằng chứng và luồng chấp nhận release

### 2.1. Từ build tới bàn giao

```mermaid
flowchart TD
    Source["Source commit + reviewed change"] --> CI["CI build/test/scan"]
    CI --> Registry["Published image digest\n+ provenance"]
    Registry --> Deploy["Deploy Compose/Swarm\napproved config + secret refs"]
    Deploy --> Inventory["Observe actual containers/tasks\nIDs, image IDs, replicas"]
    Inventory --> Health["Health/readiness\nsmoke test + dependencies"]
    Health --> Telemetry["Logs, metrics, traces\nbaseline vs current"]
    Telemetry --> Gate{"Acceptance criteria met?"}
    Gate -->|Yes| Handoff["Record handoff\nowner + evidence + watch window"]
    Gate -->|No| Triage["Contain/diagnose\nfix or rollback per plan"]
    Triage --> Health
    Handoff --> Monitor["On-call monitoring\nalerts and escalation"]
```

Một quy trình đầy đủ không phải chỉ đi theo một nhánh happy path. Nó phải định nghĩa rõ khi **không đủ thông tin** hoặc khi một test **không thể quan sát**:

- **PASS:** Có bằng chứng khách quan đạt điều kiện cụ thể.
- **FAIL:** Bằng chứng cho thấy một điều kiện không đạt.
- **PENDING:** Đang chờ khởi động, warmup, migration hoặc cửa sổ theo dõi; chưa được tuyên bố thành công.
- **NOT_OBSERVABLE:** Tool/permission/logging driver không cung cấp thông tin; cần nguồn thay thế, không tự chấm PASS.
- **WAIVED/EXCEPTION:** Chỉ dùng khi có owner, nguyên nhân, controls bù trừ, thời hạn và phê duyệt theo policy.

### 2.2. Bốn lớp phải nhất quán

| Lớp | Ví dụ câu hỏi | Bằng chứng thường dùng |
| --- | --- | --- |
| **Release intent** | CI muốn triển khai artifact nào và cấu hình nào? | Git commit, release ID, registry digest, approved Compose/stack spec |
| **Runtime reality** | Engine đang chạy đúng artifact trên đúng hosts chưa? | `docker inspect`, `docker compose ps`, `docker service ps`, node/container IDs |
| **Behavioral health** | Service đã sẵn sàng phục vụ đúng nghiệp vụ chưa? | Healthcheck, HTTP smoke, DB connectivity, error rate, p95/p99 latency |
| **Operational continuity** | Khi lỗi phát sinh, có quan sát, cảnh báo và phục hồi được không? | Logs/metrics/traces links, on-call/owner, alert rules, rollback/test record |

Một release có thể PASS ở lớp 1 nhưng FAIL ở lớp 2 vì worker chưa pull được image mới; PASS ở lớp 2 nhưng FAIL lớp 3 vì ứng dụng không tương thích schema; PASS lớp 3 trong vài phút nhưng lớp 4 FAIL vì logs/alerts không được chuyển vào monitoring.

### 2.3. Không chọn một dòng output làm kết luận chung

Một số kết luận sai thường gặp:

- `docker compose up -d` exit code 0 → **không** chứng minh mọi HTTP request 2xx.
- `docker ps STATUS Up` → **không** chứng minh healthcheck đã pass.
- `docker inspect .State.Health.Status=healthy` → **không** chứng minh truy vấn nghiệp vụ hoặc dependency chain đã khỏe.
- `docker service ls REPLICAS 4/4` → **không** chứng minh p95 latency không tăng.
- `docker compose config` khớp tag release → **không** chứng minh container hiện tại đang chạy digest đó.
- Một image tag `:stable` → **không** là định danh bất biến khi tag có thể được chuyển.
- Logs trống → **không** chứng minh không có lỗi: có thể app không ghi stdout, logging driver/collector bị mất hoặc filter time sai.

**Định nghĩa chấp nhận phải gắn với mục tiêu dịch vụ**, và bằng chứng phải đo được đúng tầng đó.

### 2.4. Cửa sổ quan sát trước và sau deploy

Một release handoff có thể chia:

1. **T-15 phút (baseline):** Error rate, latency, saturation, container restarts, disk/memory, log ingestion và dependency status.
2. **T0 (start):** Ghi run ID, actor, artifact digest và config revision được phê duyệt.
3. **T1 (rollout complete theo orchestrator):** Containers/tasks mong đợi đã tạo, đang running, image IDs/digests đúng.
4. **T2 (app acceptance):** Health/readiness/smoke tests PASS, các SLI trở về vùng chấp nhận.
5. **T3 (watch window):** Theo dõi ít nhất trong khoảng đủ để phát hiện failure mode của app, tùy chính sách tải/traffic.
6. **T4 (handoff):** Gắn kết quả, dashboard/log queries, người nhận ca và rollback criteria.

Các thời điểm là ví dụ trình tự, **không có quy tắc chung rằng 15 phút baseline hay 10 phút watch window là đủ**. Với ứng dụng low traffic hoặc có batch jobs theo giờ, phải có kiểm tra bổ sung phù hợp.

## 3. Thông tin phiên bản: từ Git commit đến container thật

### 3.1. Những định danh rất dễ bị nhầm

| Định danh | Ví dụ | Ý nghĩa | Có bất biến không? |
| --- | --- | --- | --- |
| Source revision | Git commit SHA `5a3f...` | Snapshot source code được build | Commit hash định danh source object, nhưng repo trust vẫn cần |
| Build/run ID | `ci-2026-11-30-1842` | Lần chạy pipeline | ID không tự nói bytes image |
| Semantic version | `2.4.0` | Phiên bản phát hành do team quy định | Tên version không tự bảo đảm image bytes |
| Image tag | `team/api:2.4.0` | Reference trong registry | Có thể mutable nếu registry không enforce immutability |
| **Registry digest** | `sha256:<manifest-hash>` | Content-addressed registry manifest hoặc multi-platform index | Digest định danh bytes của manifest/index đó |
| Image config ID | `docker inspect .Image` hoặc `docker image inspect .Id` | ID của image config content được Engine dùng | Không tự bằng registry manifest/index digest |
| Container ID | `7a13...` | Instance đang thực thi trên một Engine | Thay khi recreate |
| Swarm task ID | `task123...` | Đơn vị thực thi theo desired state | Thay khi task được thay thế |
| Config revision | `config-commit` hoặc SHA spec | Phiên bản cấu hình runtime | Chỉ có ý nghĩa nếu lưu dấu vết immutable |
| Schema/migration version | `20261130_03` | Trạng thái DB/application data | **Không** tự quay lại khi rollback image |

**Cần phân biệt hai dấu sha256:** `docker image inspect .Id` thường đại diện image config ID; registry reference `image@sha256:...` đại diện manifest hoặc index. Chúng có thể khác nhau mà **không phải lỗi**.

### 3.2. Gắn metadata ở build-time bằng OCI image labels

Ví dụ Dockerfile **minh họa**:

```dockerfile
FROM nginx:alpine

ARG APP_VERSION=0.1.0
ARG GIT_REVISION=local-demo

LABEL org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$GIT_REVISION" \
      org.opencontainers.image.title="Handoff demo" \
      org.opencontainers.image.description="Demo only"

COPY index.html /usr/share/nginx/html/index.html
```

Các giá trị `APP_VERSION`/`GIT_REVISION` là metadata **không nhạy cảm**, phù hợp với `ARG` và `LABEL`. Không đưa API token, CI secret hoặc DB password vào labels — người có quyền inspect image có thể đọc chúng.

Bản production nên pin base image theo digest hoặc policy quản lý cập nhật base, ghi Git commit thật và xây trên trusted runner. Một Dockerfile có labels do tác giả tự ghi **không tự chứng minh provenance**; cần CI attestation/signature theo yêu cầu bảo mật.

### 3.3. Quan sát container nào đang chạy image nào?

Trên **đúng Docker daemon** và với container ID thật:

```bash
docker context show

docker inspect --format \
  'container={{.Id}} name={{.Name}} config_image={{.Config.Image}} image_config_id={{.Image}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'image_version={{index .Config.Labels "org.opencontainers.image.version"}} image_revision={{index .Config.Labels "org.opencontainers.image.revision"}}' \
  TEN_CONTAINER_ID

docker image inspect --format \
  'id={{.Id}} repo_digests={{json .RepoDigests}}' \
  TEN_IMAGE
```

Ghi nhớ:

- `.Config.Image` trên container phản ánh image reference lúc tạo container; nếu đó là tag, tag có thể đã trỏ digest khác về sau.
- `.Image` trên container là image config ID được dùng để tạo instance; nó không tự bằng registry digest.
- Labels có thể có trong container config nếu image chứa chúng, nhưng container labels cũng có thể được override lúc tạo; phải kiểm chứng nguồn và trust.
- `.RepoDigests` chỉ có giá trị khi Engine có thông tin reference theo registry digest; image build local chưa push/pull có thể có danh sách rỗng.
- Với multi-platform release, cần lưu digest của index và digest manifest theo platform nếu phục vụ truy vết chi tiết.

**Nguồn sự thật nên là một chuỗi:** reviewed source revision → CI build ID → pushed registry digest → approved deployment spec → actual container image ID/digest + application version endpoint/log. Không dừng ở tên tag.

### 3.4. Version endpoint và startup log cần thống nhất với image

Đối với ứng dụng API, có thể cung cấp một endpoint nội bộ/authenticated như `/internal/version` với:

```json
{
  "service": "orders",
  "version": "2.4.0",
  "revision": "5a3f...",
  "build_id": "ci-2026-11-30-1842"
}
```

Đây là **JSON minh họa**, không phải API bắt buộc. Đừng lộ cấu hình nhạy cảm, host credentials, private source path hoặc secret ID/value trong version endpoint. Nếu endpoint public, đánh giá mức thông tin cho phép công khai; đôi khi chỉ cần version/build metadata không nhạy cảm.

Có thể emit **một structured log khi startup** chứa `service`, `release`, `revision`, `instance_id` và `config_revision`. Khi nhiều replicas chạy song song trong canary/rolling deploy, version identity trong request/trace giúp xác định tỷ lệ lỗi thuộc phiên bản nào.

### 3.5. Version drift qua replicas

Một service chạy bốn replicas:

```text
api.1 image digest D2, version 2.4.0  healthy
api.2 image digest D2, version 2.4.0  healthy
api.3 image digest D1, version 2.3.9  healthy
api.4 image digest D2, version 2.4.0  starting
```

**Không được** tuyên bố “đã rollout thành công 2.4.0” chỉ vì Compose YAML hoặc Swarm service spec đã yêu cầu D2. Cần có chính sách xử lý canary/mixed versions và thời điểm cutover. Trong một rolling update, tạm thời mixed versions có thể là **được thiết kế**, không phải lỗi; cuối rollout cần đạt **tỷ lệ desired instances tại revision đã phê duyệt**, trừ khi deployment deliberately canary.

Lưu mapping instance ID → revision/digest, biết thời điểm lấy snapshot và phân tích logs/metrics theo version. Nếu app không hỗ trợ backward compatibility trong khoảng mixed rollout, kiểm soát update order/migration theo chính sách.

## 4. Preflight: chuẩn bị gói bàn giao ngay từ trước khi deploy

### 4.1. Thông tin tối thiểu cần chốt

Trước khi thay đổi runtime, ghi:

- **Mục tiêu:** service/stack/project name, environment, region/host/cluster, owner, change ID và maintenance window.
- **Image:** repository, release tag, *approved digest*, platform, source revision, CI run, SBOM/provenance/signature nếu có policy.
- **Runtime spec:** Compose file/stack spec revision, env/config *references* (không phải secret values), resources/mount/network/ports.
- **Dependencies:** DB schema state, feature flags, migration plan, external services, storage backup/restore.
- **Baseline:** Metrics hiện tại, alerts, known issues, logs/traces query, uptime/error budget.
- **Acceptance:** Số replicas, expected health/readiness, smoke test cases, ngưỡng SLI theo SLO đã duyệt.
- **Recovery:** Previous *known-good* digest/config, migration rollback compatibility, backup checkpoint, trigger quyết định và người có quyền rollback.
- **Trách nhiệm:** Release operator, reviewer, on-call contact, escalation và các giới hạn có thể chấp nhận.

Nếu thiếu previous-known-good digest hoặc khả năng lấy image cũ, ghi rõ **ROLLBACK_RISK**, không tuyên bố “revert tag là xong”.

### 4.2. Baseline phải có cùng phạm vi đo

Một bảng baseline mẫu, **không phải số liệu production**:

| Tín hiệu | Trước deploy | Điều kiện chấp nhận sau deploy |
| --- | ---: | --- |
| Running/desired replicas | 3/3 | 3/3 đúng revision mới |
| Readiness success | 99.9% | Không dưới ngưỡng được service owner duyệt |
| 5xx error rate | 0.2% | Không vượt release/SLO threshold |
| p95 latency | 110 ms | Không tăng vượt mức dự kiến/sai budget |
| Container restarts | 0 trong 30 phút | Không có restart loop mới |
| Log ingestion | 100% instances gửi logs | Đúng số instances và có correlation |
| DB connection failures | 0 | Không tăng bất thường |
| Disk/inodes headroom | Đủ vận hành | Không chạm ngưỡng nguy hiểm |

Các giá trị 99.9%, 0.2% hay 110 ms chỉ minh họa. Hệ thống có traffic thấp, batch workloads hoặc canary 1% cần phép đo và watch window riêng. **Không đặt một threshold có tính chuẩn toàn ngành từ bảng ví dụ**.

### 4.3. Xác nhận Docker context và project trước bất kỳ lệnh nào

```bash
docker context show
docker version

# Nếu dùng Docker Compose v2:
docker compose config --services
docker compose config --images

# Chỉ quan sát trạng thái hiện tại.
docker compose ps --all
```

`docker compose config` có thể nội suy environment/secrets và lộ dữ liệu khi chia sẻ. Chỉ lưu nội dung **được redact**, không upload nguyên env vào handoff. Với Compose deploy dùng nhiều `-f` hoặc `--project-name`, phải ghi đúng tổ hợp flags; chạy trong thư mục khác có thể tạo **một project khác** thay vì cập nhật ứng dụng hiện hữu.

### 4.4. Ghi trạng thái trước deploy để so được sau deploy

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
docker compose ps --all
docker compose images
docker compose logs --since 15m --timestamps --tail 100
```

Đây là các lệnh quan sát, nhưng `logs` có thể chứa thông tin nhạy cảm. Khi dùng Docker Desktop hoặc PowerShell, cú pháp `date -u` có thể không có; dùng timestamp UTC từ môi trường tương ứng.

Một snapshot chỉ có giá trị khi gắn **đúng daemon, project, service, thời điểm và release**. Không so số liệu của staging trước deploy với production sau deploy rồi kết luận regression.

## 5. Thu thập nhật ký sau deploy: đúng nguồn, đúng mốc thời gian, đúng quyền

### 5.1. Tại sao logs là phần bắt buộc trong handoff?

Logs giúp trả lời: service khởi động lúc nào, có lỗi kết nối dependency không, request nào thất bại, task/container nào ghi lỗi, release nào tạo sự kiện và có thể liên kết với trace/request ID không.

Nhưng logs chỉ là **một dạng quan sát**, không thay SLI/SLO metrics. Một ứng dụng có thể trả 503 mà không emit error log, hoặc log nhiều warnings nhưng nghiệp vụ vẫn bình thường. Bàn giao cần đưa **truy vấn và nơi truy cập logs**, không nhất thiết gửi một tệp log hàng GB.

### 5.2. Docker logging driver và vị trí logs

Ứng dụng container nên ghi thông điệp vận hành qua **stdout/stderr** theo hợp đồng logging được thiết kế. Docker Engine thu thập và chuyển tiếp qua logging driver; có thể là `local`, `json-file`, `journald`, `syslog` hoặc driver/collector khác.

Các lệnh đọc cấu hình (cần đúng Engine và container ID):

```bash
docker info --format '{{.LoggingDriver}}'

docker inspect --format \
  '{{json .HostConfig.LogConfig}}' \
  TEN_CONTAINER_ID
```

Giá trị từ `docker info` là default logging driver của Engine; container có thể override. Truy cập `docker logs`/`docker compose logs` phụ thuộc driver và cấu hình hỗ trợ đọc lại logs; với external driver, logs có thể chỉ có ở hệ thống tập trung hoặc sử dụng cache local nếu Docker version/config hỗ trợ.

Không coi “`docker logs` trống” là chứng minh service không ghi lỗi; kiểm tra container identity, stdout/stderr behavior, driver/collector và retention.

### 5.3. Lệnh logs cho container và Compose service

```bash
# Container cụ thể trên đúng Engine:
docker logs --timestamps --since 30m --tail 200 TEN_CONTAINER_ID

# Tất cả containers của một Compose service trong project đã chọn:
docker compose logs \
  --timestamps \
  --since 30m \
  --tail 200 \
  --no-color \
  api

# Theo dõi liên tục trong một ca trực (dừng bằng Ctrl+C):
docker compose logs --follow --timestamps --tail 50 api
```

Giải thích:

- `--timestamps` giúp đối chiếu logs với mốc rollout và metrics (thường định dạng RFC3339/RFC3339Nano theo Engine).
- `--since 30m` chọn cửa sổ tương đối; khi sự cố có mốc tuyệt đối, dùng timestamp được tool hỗ trợ để truy vết nhất quán.
- `--tail 200` giới hạn lượng log hiển thị, giảm noise và rủi ro rò PII khi chia sẻ.
- `docker compose logs api` chỉ có ý nghĩa với đúng Compose project/service; nó **không tự bao phủ** mọi tasks trên Swarm hay mọi vùng của cluster.
- `--follow` là lệnh giữ kết nối terminal; không đưa vào job CI nếu không có cơ chế timeout/quản lý.

Nếu `api` là placeholder chưa tồn tại, thay đúng service thực. **Không in nguyên logs production lên kênh công khai**; dùng link truy vấn logging platform có kiểm soát quyền.

### 5.4. Log có cấu trúc và correlation ID

Một sự kiện log **giả định**:

```json
{
  "timestamp": "2026-11-30T13:15:02.448Z",
  "level": "ERROR",
  "service": "orders",
  "release": "2.4.0",
  "revision": "5a3f...",
  "container_id": "7a13...",
  "request_id": "req-9f2e",
  "trace_id": "2b7e...",
  "event": "db_connection_timeout",
  "duration_ms": 1500,
  "error_code": "DB_TIMEOUT"
}
```

Một schema hữu ích có `timestamp`, severity, service, version/revision, instance/node identity, environment, request/trace correlation và mã lỗi **không lộ dữ liệu người dùng**.

Tránh log password, Authorization/Cookie headers, access tokens, private keys, toàn bộ connection strings, query parameters chứa PII hoặc nội dung request nhạy cảm. Nếu cần forensic/debug ở production, phải có cơ chế redaction/access control và thời hạn lưu rõ.

### 5.5. Timestamp và đồng bộ đồng hồ

Handoff thường so trước/sau rollout theo UTC. Cần chú ý:

- Log timestamps của Docker/collector và event time do application emit có thể khác do clock skew/processing delay.
- Không lấy timestamp máy client đang nhìn dashboard làm thời gian ứng dụng xử lý request.
- Ghi timezone và time range; nhất quán UTC cho truy vấn liên môi trường.
- Khi có nhiều replicas và queued logs, ingestion time có thể muộn hơn event time.
- Khi logs bị mất gói hoặc collector chậm, có thể thấy gap không tương ứng với downtime ứng dụng.

Nếu một log xuất hiện “trước khi deploy” dù do image mới phát ra, cần kiểm tra clock, correlation với container start/image identity và ingestion delay trước khi kết luận deployment timeline sai.

### 5.6. Phân biệt ứng dụng im lặng và pipeline log bị mất

| Triệu chứng | Khả năng giải thích | Kiểm chứng |
| --- | --- | --- |
| `docker logs` trống | App không stdout/stderr; logging driver không đọc được; container ID sai | Driver, log config, app logging contract, aggregator |
| Có startup log nhưng không có request log | Access log tắt hoặc traffic không tới instance | HTTP smoke, routing, log level |
| Chỉ một replica có logs | Collector/pod/node labels, task ID filter sai | Lọc từng instance và runtime inventory |
| Logs thiếu phút đầu sau deploy | Collector lag, startup buffer, clock skew | So event time/ingestion time và health timeline |
| Logs quá lớn gây disk pressure | Log level/rotation sai, app loop | Log driver settings, retention và disk telemetry |
| 5xx tăng nhưng không có ERROR log | App chưa log failure path hoặc proxy trả lỗi | App+proxy logs, metrics/traces và synthetic test |
| Có ERROR log nhưng SLI bình thường | Non-fatal path, retry thành công hoặc background task | Phân loại severity/impact, không bỏ qua bừa |

### 5.7. Retention, bảo vệ và vị trí link bàn giao

Một handoff nên ghi:

- Log platform/index/stream và **query đã lọc theo service, environment, release/digest, time range**.
- Các fields dùng correlation `request_id`/`trace_id`.
- Retention và ai có quyền truy cập; logs là dữ liệu có thể nhạy cảm.
- Log ingestion health/coverage: có log từ **tất cả instances cần quan sát** không?
- Mốc deploy và known error signatures cần watch.
- Cách lấy logs khi container đã exit hoặc bị recreate, gồm collector và thời hạn lưu.

Không tự truncate/xóa logs để “cho sạch” sau deploy. Với incident cần logs làm bằng chứng; log rotation là chính sách vận hành **có sẵn**, không phải một lệnh xóa tùy tiện khi lỗi.

## 6. Sức khỏe sau deploy: container Up, healthy và ready khác nhau

### 6.1. Năm mức kiểm chứng cần tách biệt

| Mức | Câu hỏi | Ví dụ bằng chứng | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| **Created** | Container/task đã được tạo? | `docker ps -a`, task object | Process đã chạy hoặc phục vụ được |
| **Running** | PID 1/process còn chạy? | `State.Running=true`, `docker ps` | Process không bị deadlock, endpoint đáp ứng |
| **Healthy** | Docker `HEALTHCHECK` có PASS? | `.State.Health.Status=healthy` | Mọi dependency, endpoint/SLI nghiệp vụ đều tốt |
| **Ready** | Instance có thể nhận request cần phục vụ? | Readiness endpoint qua đường mạng thực | Toàn bộ giao dịch end-to-end đạt SLO |
| **Serving correctly** | Hệ thống hoàn thành giao dịch người dùng với chất lượng chấp nhận? | Synthetic transaction, 5xx, p95 latency, trace | Sự cố tương lai sẽ không xảy ra |

Docker Engine có native **health status** khi image/container khai báo `HEALTHCHECK`; “readiness” theo nghĩa orchestrator và ứng dụng **không phải một trường riêng phổ quát trong Docker standalone**. Một endpoint `/readyz` được tự xây dựng chỉ mang ý nghĩa theo contract đã định nghĩa. Đừng gọi mọi probe `/health` là readiness nếu nó chỉ trả mã 200 khi web server process còn sống.

### 6.2. Image `HEALTHCHECK` định nghĩa điều gì?

Ví dụ Dockerfile:

```dockerfile
FROM nginx:alpine

HEALTHCHECK --interval=10s --timeout=3s \
  --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:80/ || exit 1
```

- Probe chạy **bên trong filesystem/network namespace của container**, gọi HTTP trên `127.0.0.1:80` của container đó.
- Exit code 0 thường báo probe success; non-zero báo failure.
- `--interval` kiểm soát nhịp thăm dò; `--timeout` giới hạn thời gian một probe; `--retries` là số lần thất bại liên tiếp dùng để chuyển unhealthy theo engine semantics.
- `--start-period` là thời gian grace cho startup failures; **không** tự bảo đảm app đủ ấm/đã migrate DB.
- Probe dùng `wget`; image thực phải có binary/flags tương thích. Với `nginx:alpine` thông thường có BusyBox wget, nhưng phải kiểm chứng trên image digest/platform được dùng.
- Nếu ứng dụng trả HTTP 200 tại `/` dù không kết nối được DB, probe này vẫn có thể PASS khi chức năng chính FAIL.

Với healthcheck phức tạp, giữ nó **nhẹ, có giới hạn thời gian, không gây side effect** và không chứa credentials trong args/logs. Không tạo probe gọi thao tác ghi database trong mỗi vài giây.

### 6.3. Quan sát healthcheck hiện tại

```bash
docker ps --format \
  'id={{.ID}} name={{.Names}} status={{.Status}}'

# Trên container có Healthcheck:
docker inspect --format \
  'status={{.State.Status}} running={{.State.Running}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  TEN_CONTAINER_ID

# Chỉ xem metadata healthcheck đã cấu hình:
docker inspect --format '{{json .Config.Healthcheck}}' \
  TEN_CONTAINER_ID
```

Giải thích:

- `running=true` nhưng `health=starting` nghĩa là chưa có đủ bằng chứng healthy.
- `health=unhealthy` nghĩa là probe đang fail theo semantics của Docker, không tự chỉ ra nguyên nhân.
- `health=not-configured` nghĩa là image/container không có Docker healthcheck; **không đồng nghĩa healthy**.
- `docker inspect` có thể cung cấp `.State.Health.Log` và output probe gần đây; dữ liệu có thể chứa thông tin nhạy cảm nếu script probe không an toàn. Không copy nguyên ra ticket công khai.
- Container có `State.ExitCode!=0` sau khi exit thường cần xem startup command, logs và dependency/permission errors.

### 6.4. Standalone Docker không tự thay container unhealthy trong mọi trường hợp

Một nhầm lẫn nguy hiểm: “đã khai báo `HEALTHCHECK` nên nếu app unhealthy Docker sẽ tự restart”.

Trong Docker Engine standalone, health status là **tín hiệu quan sát**; restart policies như `unless-stopped` chủ yếu xét **container process exit**. Một container vẫn `Running` nhưng `unhealthy` **không nhất thiết tự được restart**. Compose `depends_on: condition: service_healthy` (nếu implementation hỗ trợ) có thể ảnh hưởng **startup ordering**, không biến Compose thành hệ thống tự chữa lành mọi readiness failure sau deploy.

Trong Swarm, orchestrator xử lý task lifecycle, health failures/restart policies theo semantics version/service config; nhưng vẫn phải xác minh task replacement, application readiness và tác động traffic thật. Handoff phải ghi rõ **cơ chế nào thực sự hành động khi unhealthy**: alert on-call, auto-remediation được kiểm soát hay orchestration policy.

### 6.5. Liveness, readiness và startup checks có mục tiêu khác nhau

- **Liveness:** Process có còn khả năng tiến triển không? Nếu fail, orchestration có thể cần restart *khi có chính sách phù hợp*.
- **Readiness:** Instance có đủ điều kiện nhận request lúc này không, ví dụ DB pool, migration, config loaded?
- **Startup:** Quá trình khởi động lâu có đang tiến triển không, tránh coi “chưa sẵn sàng” là thất bại lập tức.
- **Synthetic transaction:** Từ bên ngoài, một request/giao dịch đại diện đi qua routing/auth/service/dependencies có hoàn thành không?

Đây là các **khái niệm thiết kế**, không tự ánh xạ 1–1 vào các flag Docker Compose. Nếu app chỉ có một endpoint health, cần viết contract nó kiểm tra những dependencies nào và không kiểm tra những gì.

### 6.6. Smoke test qua đường truy cập thực

Giả sử dịch vụ HTTP publish trên loopback host `127.0.0.1:18081`:

```bash
# Trên Docker host hoặc đúng môi trường có đường truy cập tương ứng:
curl --fail --silent --show-error \
  --max-time 5 \
  http://127.0.0.1:18081/
```

HTTP probe này kiểm tra host port được publish và HTTP response; khác với Dockerfile healthcheck gọi loopback **bên trong container**. Nếu dùng remote Docker context, `127.0.0.1` trên laptop **không phải** loopback của daemon host. Cần chạy test ở một điểm truy cập hợp lệ, ví dụ một runner bên ngoài theo network/security policy.

Với API thật, smoke test cần thể hiện hành vi nghiệp vụ có ý nghĩa mà không phá dữ liệu: kiểm tra response schema, auth path phù hợp, một read-only transaction và một phép ghi test vào môi trường test nếu policy cho phép. **Không tạo đơn hàng/charge thanh toán thật** chỉ để xác nhận release.

### 6.7. Chẩn đoán probe bất thường

| Health hiện tại | Có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| `starting` lâu | App startup chậm, dependency wait, start-period không phù hợp | Xem startup logs/metrics và tiêu chuẩn readiness, không chỉ tăng timeout vô hạn |
| `unhealthy` ngay sau init | Probe path sai, thiếu binary `curl/wget` hoặc process lỗi | `.Config.Healthcheck`, probe output/exit code, app logs |
| `healthy` nhưng proxy trả 502 | Container local healthy nhưng ingress/DNS/port/firewall sai | External smoke, proxy logs/metrics, published port |
| `healthy` nhưng DB fail | Probe quá nông, app handler lỗi | Dependency-aware readiness, request metrics/traces |
| Restart count tăng | Process exit/crash/OOM/daemon restart | `docker inspect .RestartCount`, exit code, OOMKilled, memory metrics |
| `not-configured` | Không có Docker healthcheck | Bổ sung health contract/test ngoài Docker, báo NOT_OBSERVABLE |
| Health trở lại healthy nhưng 5xx còn tăng | Probe và traffic path khác, canary mixed versions | So request route, release identity, SLO metrics |
| Một replica unhealthy | Host-specific mount/secret/network/resource hoặc rollout drift | Quan sát instance-level health/logs và node identity |

## 7. Metrics, traces và golden signals trong cửa sổ sau triển khai

### 7.1. Vì sao logs và healthcheck chưa đủ?

Giả sử ba containers đều healthy nhưng API latency p95 tăng từ 120 ms lên 2.5 s. Healthcheck mất 4 ms vì gọi `/health` không qua DB, nên vẫn PASS. Một release acceptance dựa chỉ vào healthcheck sẽ bỏ qua regression nghiêm trọng.

Cần tối thiểu các nhóm tín hiệu:

- **Traffic:** Requests/s, consumers/messages processed, batch throughput.
- **Errors:** 5xx/4xx theo ngữ nghĩa, timeouts, error budgets, queue failures.
- **Latency:** p50/p95/p99 theo endpoint hoặc critical flow; tránh đánh giá từ average duy nhất.
- **Saturation:** CPU throttling, memory pressure, OOM events, disk/inodes, connection pool, queue depth.
- **Dependency health:** Database latency/errors, outbound HTTP, DNS, message broker, object storage.
- **Deployment signals:** Container restarts, desired/running replicas, image revisions, rollout status, migration events.

Không thể suy SLO của cả ứng dụng chỉ từ `docker stats` vì công cụ này đo tài nguyên runtime chứ không hiểu HTTP transactions. Ngược lại, một p95 đẹp khi gần như không có traffic có thể đánh lừa; ghi mẫu đo và request count.

### 7.2. Metrics đối chiếu theo release identity

Một ví dụ dashboard:

```text
Dashboard: Orders API / production
Release cutover: 2026-11-30T13:15:00Z
Slices:
  environment=production
  service=orders
  revision=5a3f...
  version=2.4.0
  instance_id=<container_or_task_id>
Panels:
  request rate, 5xx, p95, p99, CPU, memory, restart count
  queue depth, DB errors, log ingestion, deployment events
```

**Đây là cấu trúc gợi ý**, không phải labels/metric names được Docker tự sinh ra. Instrumentation phải phát release labels một cách nhất quán; quá nhiều nhãn high-cardinality như mỗi request ID trong metrics có thể gây nổ cardinality/cost. Request/trace IDs thường thích hợp hơn ở logs/traces.

Đối với rolling update, cần so SLI của **cả traffic tổng** và của **từng version đang chạy**; nếu only average across versions, lỗi ở một canary ít traffic có thể bị che.

### 7.3. Traces giúp phân biệt lỗi app và dependency

Một trace hoặc request correlation có thể thể hiện:

```text
request_id=req-9f2e
release=2.4.0
GET /orders/summary
  -> auth service: 35 ms
  -> orders handler: 40 ms
  -> database query: 1500 ms (timeout)
result: HTTP 503
```

Các thời gian và IDs là minh họa. Handoff nên nêu cách mở trace theo request/trace ID, mức sampling và retention, ai được xem dữ liệu. Không cần sao chép payload chứa thông tin khách hàng vào handoff.

### 7.4. Cách nhận diện lỗi chỉ xuất hiện sau rollout

Một phép so đối tượng rõ ràng:

1. Trước deploy, xác định baseline trong cùng khung giờ/tải hoặc thời điểm đối chứng phù hợp.
2. Khi deploy bắt đầu, tạo event marker trên dashboard/trace platform (nếu có).
3. Chia traffic theo `release_version`/`instance` để tìm lỗi tương quan với digest mới.
4. Kiểm tra dependencies: DB, message broker, upstream API, feature flags, schema state.
5. Đối chiếu logs bằng timestamp + correlation ID + container/task identity.
6. Nếu regression vượt ngưỡng được duyệt, áp dụng release gate/rollback đã thiết kế.

Đừng kết luận “do image mới” chỉ vì hai sự kiện xảy ra gần nhau. Nhưng cũng đừng chờ đủ chứng cứ root cause nếu **ngưỡng an toàn buộc rollback** đã bị vi phạm và rollback được đánh giá có thể thực hiện an toàn.

### 7.5. Cửa sổ chấp nhận phải có traffic và chức năng đại diện

Tùy kiểu ứng dụng:

| Kiểu workload | Chức năng đại diện | Dấu hiệu cần theo dõi |
| --- | --- | --- |
| HTTP API | Auth + read-only business transaction | 5xx, p95/p99, dependency response, routing |
| Background worker | Một message/job test được phép | Queue lag, retries, dead-letter, duplicate side effects |
| Batch job theo giờ | Một dry run hoặc scheduled test phù hợp | Completion, data quality, runtime, exit code |
| Web server | Static/dynamic endpoint qua external ingress | Response status/body, TLS, 404/502, latency |
| Database service | Connection và query read-only kiểm chứng schema | Replication lag, WAL, disk, availability |
| Stateful app | Upload/download synthetic artifact test trong sandbox | Persistence, volume mount, data integrity |

Nếu không có traffic, “không có lỗi 5xx” chỉ có thể nghĩa **không có request**. Với low-traffic services, cần synthetic test có ý nghĩa hoặc kéo dài watch window đến khi có workload thật.

### 7.6. Ở Docker Compose và Swarm, observability nằm ở các lớp khác nhau

- Compose: `docker compose ps`/`logs` quan sát project trên Docker daemon hiện tại; app metrics thường do collector riêng.
- Swarm: `docker service ls/ps/inspect` cho manager desired/task state, còn container-level logs/metrics nằm ở từng worker/collector và chịu ảnh hưởng driver.
- Host-level: OS disk/inode/memory/network và Docker daemon health có thể suy giảm dù application process còn chạy.
- External ingress: Load balancer/reverse proxy metrics cho traffic thực; healthy container không đồng nghĩa ingress gửi request đến nó.

Handoff nên cung cấp links đến **đúng dashboard scope** (cluster/project/service/env), không chỉ hướng dẫn người trực tự mở `docker ps` bất kỳ và đoán.

## 8. Các điều kiện chấp nhận: đặt release gate rõ ràng

### 8.1. Một bảng quyết định thực dụng

| Gate | Điều kiện mong muốn | Bằng chứng | Nếu không đạt |
| --- | --- | --- | --- |
| Artifact identity | Đúng digest, source revision và release | Registry/CI metadata + container inspect | Không tuyên bố rollout hoàn tất; điều tra drift |
| Runtime inventory | Đúng service/project, replicas và nodes | Compose/Swarm ps, container/task IDs | Triage scheduling/startup/restarts |
| Health | Healthcheck PASS hoặc health contract có kiểm chứng | Inspect health status và probe output phù hợp | PENDING/FAIL tùy startup policy |
| Readiness | Endpoint/contract đúng dependency | Smoke test từ đúng network entrypoint | Không chuyển traffic hoặc rollback theo policy |
| Traffic & errors | Trong error budget/threshold | Dashboard SLI với số mẫu và thời gian | Rollback/containment khi vượt ngưỡng |
| Latency | Không có regression ngoài budget | p95/p99 theo critical endpoint | Phân tích trace, giảm traffic hoặc rollback |
| Logs/traces | Query được, đủ instances, không rò secrets | Log/trace platform + sample đã redact | Không bàn giao như hoàn tất nếu logging là điều kiện bắt buộc |
| Storage/data | Schema/data integrity và backup status hợp lệ | DB checks, migration record, backup/restore evidence | Ngăn rollback mù hoặc thay đổi dữ liệu |
| Security | Không có release blocker | Scan/attestation/exception approval | Hold/rollback/exception theo policy |
| Recovery | Known-good artifact + runbook khả dụng | Digest cũ, config, recovery dry run | Gắn explicit ROLLBACK_RISK/hold |

Hệ thống có yêu cầu an toàn cao có thể cần thêm compliance gates. Release acceptance phải **được chủ sở hữu phê duyệt trước deploy**; không giảm ngưỡng tùy tiện sau khi regression xuất hiện để “giữ trạng thái xanh”.

### 8.2. Trạng thái kết luận: ACCEPTED, WATCHING, FAILED, ROLLED_BACK

- **ACCEPTED:** Đã đạt các gate bắt buộc, có mốc evidence và on-call nhận trách nhiệm.
- **WATCHING:** Các check tức thời đạt nhưng còn cửa sổ quan sát hoặc long-running jobs chưa hoàn thành. Có người chịu trách nhiệm, mốc kết thúc và rollback trigger rõ.
- **FAILED/HOLD:** Có gate bắt buộc FAIL hoặc thiếu bằng chứng không được waiver; không tuyên bố triển khai thành công.
- **ROLLED_BACK:** Đã thực hiện recovery/revert theo kế hoạch; **phải xác minh lại artifact/dữ liệu/health** sau rollback, không tự coi rollback command success là khôi phục hoàn tất.

Nếu rollback bị chặn bởi database schema incompatibility, phải **escalate với kế hoạch phục hồi dữ liệu** thay vì tự động rollback app về phiên bản không tương thích.

### 8.3. Các ngưỡng chỉ là ví dụ, phải được đặt theo SLO

Ví dụ *giả định* cho một HTTP API:

```text
acceptance:
  expected_instances: 3
  rollout_revision: approved_digest_D2
  health_instances: 3/3 healthy
  smoke_test: 3/3 critical endpoints pass
  post_deploy_watch: 30 minutes
  abort_if:
    - service_5xx_rate_above: 2% for 5 minutes
    - p95_latency_above: 2x approved baseline for 10 minutes
    - new_critical_errors: yes
  owner: <RELEASE_OWNER>
```

Các con số không phải tiêu chuẩn áp dụng cho mọi hệ thống. Cần xét request count, baseline ổn định, canary coverage, release window và độ nghiêm trọng. Một lỗi bảo mật/tiền tệ nghiêm trọng có thể đòi containment tức thì mà không đợi 5 phút. Trong thực tế, một stop/rollback condition có thể là threshold trong monitoring automation nhưng phải được cấu hình phê duyệt và kiểm thử trước.

### 8.4. Bàn giao phải có “ai quyết định” và “ai thực hiện”

Một mô hình ngắn:

- Release operator theo dõi đến khi các gate ban đầu PASS.
- On-call chỉ nhận ACCEPTED/WATCHING khi có links logs/dashboards và release digest.
- Service owner quyết định nghiệp vụ khi có data compatibility issue, schema migration hoặc partial rollout.
- Incident commander/quy trình sự cố điều phối khi ảnh hưởng người dùng.
- Người có quyền deployment thực thi rollback; có thể khác người phê duyệt.
- Mọi quyết định và timestamp được ghi audit, không thay bằng “đã nhắn trong chat”.

Nếu team nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng **trách nhiệm và đường escalation vẫn cần ghi**.

## 9. Lab Compose: thu nhật ký, health status và version từ một release

Mục tiêu lab là tạo một HTTP container đơn giản, ghi version vào image labels và trang web, khai báo healthcheck, xem logs và xác minh actual container image. **Bài lab không sử dụng registry credentials, private data, cloud deployments hoặc Swarm production.**

### 9.1. Điều kiện và ranh giới an toàn

- Chỉ chạy trên Docker Engine/Compose v2 **lab được cấp quyền**, không dùng host đang phục vụ ứng dụng thật.
- Dùng thư mục mới `handoff-lab`, Compose project name `handofflab`. Nếu thư mục/project, image tag hoặc port đã được dùng, hãy chọn tên/port riêng rồi thay nhất quán, **không xóa/ghi đè tài nguyên đang có**.
- Có khả năng pull `nginx:alpine` từ registry tin cậy và có đủ disk/CPU/memory; base image tag chỉ dùng cho lab. Production cần base image pin digest và scan.
- Dùng host port `127.0.0.1:18081` nếu chưa có process khác bind; nếu port đã bận thì chọn port được phép.
- Không dùng Docker socket bind, privileged mode, host network, service credentials hoặc lệnh prune.
- Ví dụ sử dụng shell POSIX cho các câu lệnh quan sát; PowerShell/công cụ khác cần điều chỉnh cú pháp.

### 9.2. Cấu trúc ba tệp do người học tạo trong thư mục lab

```text
handoff-lab/
├── Dockerfile
├── compose.yaml
├── index.html
└── .dockerignore     # tùy chọn, được khuyến nghị
```

Nội dung `index.html` — chỉ có dữ liệu công khai:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Handoff lab</title></head>
<body>
  <h1>Handoff demo</h1>
  <p>Release: 0.1.0</p>
</body>
</html>
```

Để tạo container, đây là Dockerfile trong cùng thư mục:

```dockerfile
FROM nginx:alpine

ARG APP_VERSION=0.1.0
ARG GIT_REVISION=local-lab

LABEL org.opencontainers.image.title="Handoff lab" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$GIT_REVISION"

COPY index.html /usr/share/nginx/html/index.html

HEALTHCHECK --interval=10s --timeout=3s \
  --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:80/ || exit 1
```

Một file `.dockerignore` phù hợp:

```dockerignore
.git
.env
.env.*
*.pem
*.key
**/secrets/**
```

Không dùng `COPY . .` để kéo mọi files. `index.html` được COPY rõ; secret files không phải build input của ví dụ. `HEALTHCHECK` chỉ xác minh HTTP root path nội bộ hoạt động, **không kiểm tra database hay nghiệp vụ**.

### 9.3. Compose định nghĩa release và published port của lab

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        APP_VERSION: "0.1.0"
        GIT_REVISION: "local-lab"
    image: local/handoff-lab:0.1.0
    ports:
      - "127.0.0.1:18081:80"
    restart: "no"
```

Giải thích:

- `build.context: .` lấy nội dung đúng thư mục lab; `image` là một **tag local mutable**, không tự có registry digest.
- `APP_VERSION`/`GIT_REVISION` đi vào labels, là dữ liệu public, không phải token.
- Loopback publish ở host nhằm giảm khả năng truy cập từ mạng ngoài; vẫn cần tuân thủ firewall/host security. Một Docker Engine remote có loopback **ở daemon host**, không phải laptop.
- `restart: "no"` đơn giản hóa lab; nếu web process exit, Compose không tự lặp restart. Đây không phải khuyến nghị cho production.
- Không tạo named volumes hoặc external DB, nên dọn lab không ảnh hưởng dữ liệu stateful nếu giữ đúng phạm vi.

### 9.4. Xác minh context/project rồi triển khai

Từ **đúng thư mục `handoff-lab`**:

```bash
docker context show
docker compose version

# Kiểm tra cấu hình đã resolve và service name.
docker compose -p handofflab config --services
docker compose -p handofflab config --images

# Chỉ sau khi đã xác nhận đây là daemon/project lab mới:
docker compose -p handofflab up -d --build
```

`up -d --build` tạo/build image và chạy service, **có thay đổi runtime state**, không phải lệnh quan sát. Nếu project `handofflab` đã tồn tại với dữ liệu/workloads khác, **không chạy**. Hãy dùng tên khác và kiểm tra đầu ra config trước.

### 9.5. Chờ và kiểm tra container/health

```bash
docker compose -p handofflab ps --all

# Lấy container ID duy nhất của service web thuộc project lab:
CID=$(docker compose -p handofflab ps -q web)

# Kiểm tra có lấy được ID trước khi inspect:
printf 'container_id=%s\n' "$CID"

docker inspect --format \
  'running={{.State.Running}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}} image_config_id={{.Image}}' \
  "$CID"
```

Kỳ vọng theo thời điểm đo:

- Ngay sau `up` có thể thấy `health=starting`.
- Sau khi web server sẵn sàng và vài lần probe, `health=healthy`.
- Nếu `unhealthy`, cần đọc logs/healthcheck output, không coi Docker Compose `up -d` exit code 0 là acceptance.
- `CID` là **runtime instance ID**; nó có thể thay khi recreate.
- Nếu Compose service được scale hoặc dự án có nhiều containers cùng service, `ps -q` có thể trả nhiều dòng; lab cố ý chỉ có một replica. Không tái sử dụng snippet này nguyên văn cho multi-replica production.

**Không dùng vòng lặp vô hạn** để chờ health. Nếu chưa healthy trong thời gian chấp nhận, lấy log/state và báo PENDING/FAIL thay vì tự chấp nhận.

### 9.6. Đọc version và revision thực sự của container

```bash
docker inspect --format \
  'version={{index .Config.Labels "org.opencontainers.image.version"}} revision={{index .Config.Labels "org.opencontainers.image.revision"}}' \
  "$CID"

docker inspect --format \
  'created_from={{.Config.Image}} image_config_id={{.Image}}' \
  "$CID"

docker image inspect --format \
  'image_id={{.Id}} repo_digests={{json .RepoDigests}}' \
  local/handoff-lab:0.1.0
```

Kỳ vọng `version=0.1.0`, `revision=local-lab` theo Dockerfile/Compose. `RepoDigests` có thể rỗng vì đây là **image build local chưa push**; **không tự điền giả một registry digest** cho lab. Container image config ID là evidence về bytes đã được tạo trên daemon, còn production cần registry digest/provenance được CI ghi nhận.

Nếu tag `local/handoff-lab:0.1.0` bị ghi đè bằng image khác sau khi container tạo, `docker image inspect` theo tag có thể xem image **mới**, trong khi `CID` vẫn tham chiếu image config ID cũ. Bởi vậy **luôn inspect container instance**, không chỉ tag.

### 9.7. Thu logs và kiểm thử HTTP từ host phù hợp

```bash
docker compose -p handofflab logs \
  --timestamps --since 10m --tail 100 web

# Chỉ trên chính daemon host của lab hoặc môi trường có thể truy cập host port:
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18081/

# Đọc lại log sau request để tìm Nginx access entry.
docker compose -p handofflab logs \
  --timestamps --since 5m --tail 100 web
```

Kỳ vọng body chứa `Handoff demo` và `Release: 0.1.0`. Với Nginx official image thông thường, access/error logs được định tuyến đến stdout/stderr; phải kiểm tra output thực tế trên image đã chọn. Nếu lệnh `curl` chạy từ laptop trong khi Docker context trỏ remote server, `localhost` của laptop không phải daemon host; **đừng kết luận app fail** trước khi xác định network location.

Từ kết quả lab, một handoff ghi:

```text
environment: disposable lab
project: handofflab
service: web
expected_version: 0.1.0
actual_version_label: 0.1.0
source_revision_label: local-lab
container_id: <ACTUAL_CID>
image_config_id: <ACTUAL_SHA256_CONFIG_ID>
registry_digest: NOT_APPLICABLE (local image only)
health_status: healthy (at <UTC_TIMESTAMP>, if measured)
smoke: HTTP 200 with expected body
logs: docker compose -p handofflab logs --timestamps --since 10m web
owner: <LAB_OPERATOR>
```

Không tự điền “healthy” nếu lúc kiểm tra health còn starting/unhealthy. Mẫu là **cách ghi bằng chứng**, không phải báo cáo đã đo.

### 9.8. Positive và negative acceptance tests

Lab có hai phép thử tích cực:

1. Health probe trong container PASS và status `healthy`.
2. HTTP từ host/điểm truy cập dự kiến trả về nội dung `Release: 0.1.0`.

Một phép kiểm tra về **khả năng phát hiện sai version** có thể làm bằng cách so expected version trong handoff với actual label, **không cần cố tạo lỗi production**. Ví dụ nếu người vận hành nhập kỳ vọng `0.2.0` nhưng actual vẫn `0.1.0`, gate **artifact identity FAIL** dù HTTP 200/healthy.

Đừng sửa nginx config tùy tiện hoặc ngắt mạng daemon production chỉ để thử healthcheck FAIL. Để test probe failure trong lab mở rộng, chọn một thư mục khác/container disposable và có rollback rõ.

### 9.9. Dọn lab theo phạm vi, không xóa rộng

Chỉ sau khi xác nhận đang ở **đúng thư mục/project lab**:

```bash
docker compose -p handofflab ps --all

# Xóa containers/network chỉ thuộc project lab.
# Không dùng -v (xóa volumes), không dùng --rmi all hay prune.
docker compose -p handofflab down
```

`down` mặc định không xóa mọi local images và named volumes; lab này không khai báo volume. Nếu người học muốn giữ image để luyện kiểm tra version, không cần xóa nó. Không chạy `docker system prune -a --volumes` vì phạm vi vượt xa lab.

**Bài học chính từ lab:** Handoff phải có **lệnh deploy, identity container đã chạy, version/revision labels, healthcheck result, HTTP smoke, log query, timestamp và owner**, không chỉ dòng “`up -d` completed”.

## 10. Mẫu biên bản bàn giao sau deploy có thể điền và review

Một handoff nên đủ ngắn để người trực dùng ngay, nhưng không thiếu những trường quyết định. Không chứa plaintext secrets, dump logs/raw env hoặc thông tin cá nhân không cần thiết.

### 10.1. Mẫu Markdown

```markdown
# Post-deploy handoff — <SERVICE> / <ENVIRONMENT>

## Định danh & thay đổi
- Change/ticket: <CHANGE_ID>
- Release owner / approver: <OWNER> / <APPROVER>
- On-call receiving / backup: <ONCALL> / <SECONDARY>
- Deployment start (UTC): <START>
- Deployment completed (UTC): <END>
- Docker context / Compose project / Swarm cluster: <IDENTITY>
- Service(s) and nodes: <SERVICE_AND_NODE_SCOPE>
- Source commit & CI run: <COMMIT>, <RUN_URL>
- Image repository + approved registry digest: <IMAGE@SHA256>
- Image config ID(s) on instances: <ACTUAL_CONFIG_ID_LIST>
- Runtime spec/config revision: <CONFIG_REVISION>
- Database migration/feature flag revisions: <MIGRATION_OR_NA>

## Trạng thái runtime và ứng dụng
- Desired/running replicas: <X/Y>
- Containers/tasks: <INSTANCE_IDS_AND_NODES>
- Observed version labels/app version endpoint: <VALUES>
- Healthcheck: <PASS/FAIL/PENDING/NOT_OBSERVABLE>
- Readiness/smoke tests: <TEST_NAMES_RESULTS_LINKS>
- 5xx / p95 / queue/backlog: <BEFORE_AFTER_AND_TIME_WINDOW>
- Dependencies/storage/backup state: <SUMMARY>

## Quan sát
- Logs link/query + time window: <LOGS_LINK>
- Metrics dashboard + release filter: <METRICS_LINK>
- Trace query/correlation method: <TRACES_LINK>
- Monitoring/alert coverage: <ALERTS_STATUS>
- Known warnings/open issues: <ITEMS_OR_NONE>

## Quyết định và phục hồi
- Status: <ACCEPTED|WATCHING|FAILED|ROLLED_BACK>
- Watch window end (UTC): <END_TIME>
- Rollback triggers & decision owner: <TRIGGERS/OWNER>
- Previous known-good image digest/spec: <DIGEST/SPEC>
- Backup/migration compatibility: <BACKUP/COMPATIBILITY>
- Rollback commands/runbook link: <APPROVED_RUNBOOK_LINK>
- Escalation channel & SLA: <CONTACT_AND_POLICY>
- Evidence/approvals references: <LINKS>
```

Mẫu dùng placeholders cố ý; khi hoàn thành cần thay bằng giá trị đã đo, hoặc `NOT_APPLICABLE` có lý do. Không ghi `PASS` chỉ vì không có dashboard. Những link logs/traces phải được cấp quyền thích hợp, không phải URL công khai chứa access token.

### 10.2. Ví dụ rút gọn cho một release giả định

```text
Service/environment: orders / staging
Release request: CHG-1012 (minh họa)
Source: commit 5a3f... / CI run-1842
Approved image: registry.example.com/team/orders@sha256:<DIGEST>
Actual running: 3/3 instances, 3/3 correct image revision
Runtime config: compose spec revision c81b...
Health: 3/3 healthy; readiness: 3/3 pass
Smoke: GET /orders/summary 200; response schema pass
SLI: 5xx 0.2% -> 0.3% (within approved threshold)
p95: 110 ms -> 116 ms (within approved threshold)
Logs: <RESTRICTED_LOG_QUERY>, UTC T0..T0+30m
Known issue: NONE confirmed
Status: WATCHING until <UTC_TIME>
Known-good release: prior approved digest D1, re-pull verified
Data change: no migration
Handoff from/to: release-operator -> oncall-primary
```

Đây là ví dụ giả định; các số 0.2%, 0.3%, 110 ms, 116 ms không phải dữ liệu thật hoặc tiêu chuẩn khuyến nghị. Khi `Status=WATCHING`, người nhận vẫn phải có trách nhiệm quan sát và mốc kết thúc cụ thể.

### 10.3. Bộ bằng chứng nên là links hoặc IDs, không phải tệp log khổng lồ

| Evidence | Ghi trong handoff | Lý do |
| --- | --- | --- |
| CI run | Run ID/URL, commit, test summary | Truy nguồn build |
| Registry artifact | Repository, manifest/index digest, signature/provenance refs | Tái triển khai đúng bytes |
| Runtime state | Container/task IDs, node, image config ID, timestamps | So desired state với reality |
| Logs | Query link theo release/time/instance | Chẩn đoán sau shift handover |
| Health | Health status, probe contract và timestamp | Biết check nào đã PASS |
| Functional test | Request/Test ID, assertion, timing | Chứng minh nghiệp vụ |
| Metrics | Dashboard/SLO snapshot/baseline link | So regression |
| Config/data | Config revision, secret version *reference*, migration/backup state | Giải thích thay đổi runtime/data |
| Rollback | Previous digest, runbook, owner/approver, tests | Khôi phục có thể thực hiện |
| Open issues | Risk/exception ID, assignee, follow-up date | Tránh mất thông tin qua ca trực |

**Không đưa plaintext secret**, session tokens hoặc sensitive customer payload vào evidence. Với chính sách lưu giữ hạn chế, link đến nguồn tập trung có quyền và retention còn hiệu lực được ưu tiên hơn đính kèm logs không kiểm soát.

### 10.4. Ghi chính xác mức độ quan sát

Nếu một service thiếu Docker healthcheck nhưng có external readiness probe:

```text
docker_healthcheck: NOT_CONFIGURED
external_readiness: PASS (3/3; endpoint /readyz)
observability_note: Docker inspect health status unavailable by design
```

Không bịa `docker_healthcheck: healthy`. Nếu Swarm logs không đọc được do logging driver external, ghi query của collector và xác nhận coverage. Ghi giới hạn đo giúp on-call **không tin nhầm một khoảng trống trong bằng chứng thành trạng thái tốt**.

### 10.5. Bàn giao khi nhiều service thay đổi đồng thời

Với Compose/Swarm stack gồm `frontend`, `api`, `worker` và `db`, cần một **release umbrella record** cho change và từng **service record** cho image/version, replicas, health và logs. Một dashboard tổng cho toàn stack có thể che việc worker đang trễ queue trong khi API vẫn healthy.

Nếu database migration diễn ra giữa các service, ghi thứ tự thay đổi và dependency/compatibility matrix. Không bàn giao “stack healthy” nếu chỉ kiểm tra một HTTP service trong stack.

## 11. Rollback và phục hồi: bàn giao cả cách quay lại trạng thái tốt

### 11.1. Rollback là hành động nhiều chiều

Một thay đổi deployment có thể bao gồm:

- **Application image:** Từ digest D1 sang D2.
- **Runtime spec:** Env/config references, resource limits, network, mounts, healthcheck.
- **Secrets:** Credential version, TLS certificate, runtime secret reference.
- **Database:** Schema migration, backfill, dữ liệu phát sinh sau deploy.
- **Feature flags:** Tính năng bật theo user segment, rollout percentage.
- **External dependencies:** Cache format, message schema, event contracts, third-party configuration.

Thay image về D1 **không** có nghĩa database schema/data, secrets hoặc external side effects tự quay lại. Vì vậy, trước khi handoff phải ghi **rollback scope**: chỉ revert image? Revert config? Có cần database forward-fix/restore hoặc feature flag disable? Có ảnh hưởng đến giao dịch đã hoàn tất?

### 11.2. Điều kiện trước khi hứa “rollback trong một lệnh”

| Điều kiện | Câu hỏi phải trả lời |
| --- | --- |
| Artifact | Registry còn giữ digest D1? All nodes có thể pull? Chữ ký/provenance đã xác minh? |
| Spec | Có bản cấu hình Compose/Swarm trước release được lưu immutable không? |
| Secrets | Credentials/certificate cũ còn hợp lệ hoặc có thể rotate an toàn không? |
| Data | Migration backward-compatible? Có write mới không thể undo? Backup nào phục hồi được? |
| Traffic | Có cách drain/route traffic khi rollback? Port/connection state có phù hợp? |
| Observability | Có logs/metrics và smoke test để xác minh **sau rollback** không? |
| Responsibility | Ai phê duyệt, ai thực hiện, ai nhận sự cố và khi nào escalate? |

Nếu một điều kiện quan trọng chưa đạt, handoff ghi rõ **ROLLBACK_RISK** cùng phương án ứng phó, không ghi mặc định “rollback bằng previous tag”.

### 11.3. Docker Compose: revert spec và tạo lại đúng artifact

Trong deployment dùng Compose, khôi phục thường liên quan việc:

1. Xác định release trước đã được chấp nhận: image digest D1 và config revision C1.
2. Đảm bảo code/config file nguồn của deployment định nghĩa **đúng D1/C1**, secrets/mounts cần thiết vẫn sẵn sàng.
3. Kiểm tra `docker compose config` và tác động recreate/down/up.
4. Trên môi trường được phê duyệt, pull image theo digest nếu cần, cập nhật/recreate service với chính Compose project.
5. Kiểm tra container image identity, health/readiness/smoke/logs như một **release mới**.
6. Đánh giá dữ liệu/schema, ghi incident và version rollback đã được xác minh.

Cú pháp **minh họa**, KHÔNG chạy trên production khi chưa có change approval:

```bash
# Giả định Compose file đã được đưa về approved image digest D1
# và config C1, đúng project/daemon; D1 phải là digest thật.
docker compose config --images
docker compose pull api

# Chỉ sau đánh giá tác động và phê duyệt:
docker compose up -d --no-build api

# Kiểm chứng lại:
docker compose ps --all
docker compose logs --timestamps --since 15m --tail 100 api
```

`docker compose up -d --no-build` áp dụng config hiện tại, có thể recreate khi image/config thay đổi; **nó không tự “quay về phiên bản trước”** nếu Compose file vẫn trỏ D2. Không dùng `docker compose down -v` như bước rollback mặc định: có nguy cơ xóa named volumes và dữ liệu. Và không chạy `docker compose restart` rồi mong ứng dụng lấy image digest cũ vì restart container không thay image bytes.

### 11.4. Swarm: service rollback không đồng nghĩa rollback dữ liệu

Trên manager được ủy quyền:

```bash
# Lệnh có thay đổi cluster state; chỉ sử dụng trong runbook được duyệt.
docker service rollback TEN_SERVICE

# Chỉ đọc trạng thái sau thao tác:
docker service inspect --pretty TEN_SERVICE
docker service ps --no-trunc TEN_SERVICE
```

Swarm có thể sử dụng service update/rollback configs để thay task specification. Cần kiểm tra image digest của tasks mới, trạng thái update/rollback, health và logs; tính sẵn sàng phụ thuộc nodes/registry/constraints/resources. Lệnh rollback không tự reverse DB migration hay phục hồi local volume từ node khác.

Ở Swarm nhiều nodes, một task cũ có thể vẫn xuất hiện trong `docker service ps` history. Không nhầm mọi dòng lịch sử với replicas Running của phiên bản hiện tại.

### 11.5. Roll-forward đôi khi an toàn hơn rollback

Nếu database đã dùng schema mới và image D1 không còn tương thích, rollback application binary có thể **gây hỏng dữ liệu hoặc outage lớn hơn**. Có thể cần:

- Tắt một feature flag cụ thể.
- Roll-forward patch trên D2 để khắc phục lỗi.
- Chuyển traffic khỏi phiên bản lỗi nếu kiến trúc canary cho phép.
- Khôi phục backup trong quy trình riêng với đánh giá **RPO/RTO và dữ liệu phát sinh sau checkpoint**.
- Pause ingest/queue theo chính sách để giảm mất dữ liệu trước khi sửa.

Đây là quyết định của service/data owner và incident commander, không phải “Docker là immutable nên rollback luôn an toàn”.

### 11.6. Sau rollback vẫn phải bàn giao lại

Một báo cáo sau recovery cần:

```text
incident: INC-2026-001 (minh họa)
reason: p95 latency exceeded approved release gate
previous desired release: D2
rollback action: deploy known-good D1 + approved config C1
observed running: 3/3 containers on D1 (at verified UTC time)
smoke: PASS
dependency/data integrity: PASS or documented exception
metrics: 5xx/p95 returned within accepted range
logs: linked incident query with D1/D2 filters
operator and approver: recorded
open actions: root cause, pipeline fix, follow-up monitoring
```

**Không** ghi `Status=ROLLED_BACK; healthy` nếu chưa kiểm tra actual running instances và nghiệp vụ. Việc rollback command exit 0 chỉ là một phần evidence.

## 12. Cửa sổ theo dõi và bàn giao ca trực sau khi release

### 12.1. Ai giữ trách nhiệm giữa deploy và ổn định?

Một chiến lược vận hành:

1. **Release operator** theo dõi rollout và initial acceptance ngay sau triển khai.
2. **Application owner** xác nhận chức năng, dependency compatibility và schema.
3. **On-call** nhận release khi có gói evidence và escalation/rollback runbook.
4. Trong trạng thái WATCHING, **nêu đích danh người trực** và thời hạn phải review lại.
5. Khi alert vượt trigger, on-call mở incident theo policy, gọi owner/release operator và áp dụng containment/rollback an toàn.
6. Khi hết watch window, kiểm tra metrics/logs và cập nhật status ACCEPTED hoặc FAILED, không để ticket “watching” vĩnh viễn.

Không có một khoảng watch window chung cho mọi dịch vụ. Batch job chạy mỗi 24 giờ phải có quan sát cycle hoặc synthetic test phù hợp; không thể suy “đã qua 10 phút không lỗi” là job ngày mai chắc chắn sẽ chạy.

### 12.2. Checklist của người nhận ca trong hai phút đầu

Người nhận có thể kiểm nhanh:

- Service, environment, Docker context/cluster và release ID là gì?
- Approved registry digest và **actual running image IDs/digests** là gì?
- Đã đủ replicas chưa? Có task/container nào restart/rejected/unhealthy không?
- Health contract có kiểm tra dependency quan trọng hay chỉ kiểm tra process?
- Smoke test từ network entrypoint thực đã PASS chưa?
- Dashboard/logs/traces được link đúng environment/release/time window chưa?
- Alert coverage đang hoạt động hay có silence/maintenance window chưa hết?
- Có migration/feature flag/known issues cần quan sát không?
- Rollback trigger, previous digest và người có quyền rollback đã được xác định chưa?
- Giờ hết watch window và escalation contact là gì?

Nếu một câu trả lời quan trọng trống, người nhận phải **gắn nhu cầu bổ sung** thay vì xác nhận bằng “seen”.

### 12.3. Alert và notification phải có hành động tiếp theo

Một cảnh báo hữu ích nên mang:

- Môi trường/service và severity rõ.
- Threshold/time window dựa SLO, số liệu baseline và thời gian phát sinh.
- Release change event và image revision labels nếu có.
- Dashboard/logs/traces links để triage.
- Runbook hoặc hướng dẫn first-response, người nhận on-call.
- Tác động người dùng hoặc dependency.
- Thời gian yêu cầu acknowledgement/escalation theo chính sách.

Ví dụ alert chỉ ghi “Container unhealthy” không đủ nếu có nhiều projects/hosts và không nêu instance/container ID. Nhưng alert chứa toàn bộ database URL/password cũng **không được phép**.

### 12.4. Xử lý log gap và dashboard delay

Sau deploy, một hệ thống telemetry có thể có độ trễ. Handoff nên phân biệt:

- **App not emitting:** Không có request hoặc logger cấu hình sai.
- **Collector not ingesting:** Agent/driver/mạng lỗi, logs tồn tại ở node nhưng không lên platform.
- **Query mismatch:** Filter dùng old container IDs, old version, timezone hoặc project sai.
- **Retention expired:** Data đã vượt thời hạn lưu hoặc rotation bị cấu hình không phù hợp.
- **Permissions denied:** On-call không có quyền xem index/dashboard cần thiết.

Một log pipeline chậm 5 phút không tự là app outage, nhưng **là rủi ro khả năng điều tra**. Nếu log coverage là release gate bắt buộc, ghi WATCHING/FAIL hoặc exception có phê duyệt; không tự biến khoảng trống thành PASS.

### 12.5. Deployment marker và annotation

Nếu monitoring platform hỗ trợ annotations/deployment markers, đánh dấu:

```text
event: deploy
service: orders
environment: production
timestamp: 2026-11-30T13:15:00Z
source_revision: 5a3f...
image_registry_digest: sha256:<MANIFEST_DIGEST>
config_revision: c81b...
deployment_id: deploy-1842
```

Marker hỗ trợ đối chiếu regression nhưng **không chứng minh root cause**. Cần xác minh correlation với request logs/traces, instance versions và dependencies.

### 12.6. Bàn giao qua team/timezone khác nhau

Khi bàn giao giữa đội làm release và đội trực ở múi giờ khác:

- Dùng **UTC timestamps và links cố định/time ranges** thay “lúc nãy”, “sáng nay”.
- Ghi ngày/tháng/năm đầy đủ ở change IDs và watch end.
- Không chỉ gửi screenshot không có labels/axes/timezone.
- Ghi rõ release status hiện tại, ai sẽ kiểm tra tiếp vào giờ nào.
- Dùng incident/change management workflow có audit thay vì chỉ DM cá nhân.
- Đảm bảo on-call có quyền truy cập dashboard/registry/runbook và người thay thế khi owner vắng.
- Nếu hệ thống yêu cầu phê duyệt để rollback, ghi kênh và quy trình xin phê duyệt trước.

### 12.7. Bàn giao không có nghĩa kết thúc trách nhiệm release

Sau khi on-call nhận, release operator vẫn có thể phải phối hợp nếu:

- Có regression tương quan với code/config vừa thay.
- Một migration cần fix forward hoặc restore data.
- Image đã bị gỡ khỏi registry hoặc signing/provenance gặp vấn đề.
- Feature flags/canary routing cần thay đổi.
- Alert rules mới thiếu coverage hoặc logs không truy vết được.
- Root cause analysis/action items còn mở.

Ranh giới trách nhiệm nên được mô tả trong playbook, tránh tình huống cả hai nhóm đều nghĩ bên kia đã tiếp quản.

## 13. Runbook xử lý lỗi khi bàn giao sau triển khai

### 13.1. Phân loại nhanh: lỗi thuộc lớp nào?

| Triệu chứng | Nguyên nhân khả dĩ | Hành động đầu tiên |
| --- | --- | --- |
| `docker compose up -d` báo success, app HTTP 503 | Process chạy nhưng app chưa ready/dependency fail | Health contract, app/proxy logs, external smoke, DB connectivity |
| `docker compose ps` có container `Up` nhưng health `unhealthy` | Probe path/command fail hoặc app lỗi | `docker inspect .State.Health`, health logs và stdout/stderr |
| `health=starting` kéo dài | Startup/migration chậm, start-period/probe sai, container resources | Startup timeline, health outputs, CPU/memory, dependency |
| `health=not-configured` | Image/container không khai báo Healthcheck | Ghi NOT_CONFIGURED; external readiness/smoke test, không gán healthy |
| Container liên tục exit/restart | Crash, OOMKilled, permission, missing config | `.State.ExitCode`, `.State.OOMKilled`, `.RestartCount` và logs |
| App healthy nhưng public endpoint 502 | Published ports/ingress/DNS/edge proxy khác internal probe | External routing/network, LB logs, TLS và upstream health |
| App healthy nhưng 5xx/p95 cao | Probe quá nông, dependency regression hoặc bad code path | SLI dashboard, trace và smoke nghiệp vụ |
| Một instance chạy release cũ | Partial rollout/canary, image pull/recreate thất bại | Image IDs/revisions theo instance, deployment state |
| `docker image inspect RepoDigests` rỗng | Image mới build local, chưa registry pull/push hoặc metadata thiếu | CI registry release digest, không bịa digest |
| Config YAML có tag mới, container dùng image ID cũ | Container chưa recreate, tag mutable hoặc context/project khác | Container `.Image`, `.Config.Image`, Compose project/deploy history |
| `docker logs` trống | Driver không đọc lại được, app log file nội bộ, wrong container | LogConfig, collector logs, app logger, instance scope |
| Logs có nhưng thiếu timestamp/correlation | Logger/collector format sai hoặc query không parse | RFC3339 event time, structured fields, trace/request IDs |
| Logs chỉ có một trong bốn replicas | Filter container ID cũ, collector node chưa ingest | Mapping instances/nodes và log coverage |
| Dashboard “all green” nhưng không có traffic | Không có requests hoặc instrumentation missing | Request count, synthetic transaction và SLO sample size |
| Alert không kêu dù 5xx tăng | Rule silence, label filter sai, monitor outage | Alert rule status, routing, deploy marker, escalation |
| Swarm `service ls 4/4` nhưng users lỗi | Running tasks không đồng nghĩa ready/business healthy | `service ps`, service logs, external SLI |
| Swarm task errors bị cắt ngắn | Output `service ps` truncated | `docker service ps --no-trunc` và worker logs |
| App không tìm thấy file sau rollout | Runtime bind/volume che image file, config path changed | `docker inspect .Mounts`, spec revision, ownership |
| Rollback image PASS nhưng DB đọc lỗi | Schema/state đã tiến lên và backward-incompatible | Data/migration owner, backup/forward-fix plan |
| Log platform có dữ liệu nhưng on-call không truy cập được | Permissions/retention/link scope sai | Thử link bằng identity người nhận, update access policy |
| Metrics mất sau deploy | Instrumentation không export, collector label/version filter sai | Metric pipeline, scrape endpoints, instance labels |
| Restore artifact không pull được | Registry digest retention/auth/network/platform thiếu | Release registry ledger và registry/node pull test |
| Build tag `:stable` trỏ D2 nhưng container đang D1 | Mutable tag, container không recreate hoặc cache | Container image config ID và registry manifest digest |
| Container bị OOM nhưng health đôi khi healthy | Restart loop và health giữa các lần restart | OOMKilled/restarts over time, memory limits/cgroup metrics |
| Handoff ACCEPTED nhưng watch window chưa hết | Quy trình chấp nhận sai, không ai phụ trách follow-up | Ghi WATCHING + owner + mốc kiểm lại |
| Deploy lúc 09:00 nhưng log ghi 02:00 | UTC/local mismatch hoặc clock skew | Timestamps/timezone/ingestion delay |

### 13.2. Sáu bước phản ứng khi một gate không đạt

**Bước 1 — Giữ đúng phạm vi.** Xác định Docker context/daemon, Compose project hoặc Swarm cluster, environment, service, release ID và timestamp. Tránh “sửa nhầm staging/prod” chỉ vì shell đang ở thư mục khác.

**Bước 2 — Chụp trạng thái trước thay đổi.** Lấy service/container/task IDs, image config IDs/revision labels, health, restart/exits và logs/metrics trong release window. Không xóa/recreate ngay vì có thể làm mất logs hoặc runtime evidence.

**Bước 3 — Xác định tầng lỗi.** Registry artifact chưa deploy? Containers không Running? Health probe FAIL? External traffic FAIL? SLI regression? Log collector FAIL? Data/volume/migration mismatch? Mỗi tầng có cách xử lý khác nhau.

**Bước 4 — Đánh giá tác động và time budget.** Nếu lỗi nghiêm trọng vượt release abort gate, dùng quy trình incident/containment đã phê duyệt. Không chờ forensic đầy đủ khi đang gây tác động người dùng, nhưng cũng không rollback DB không tương thích một cách mù quáng.

**Bước 5 — Áp thay đổi tối thiểu có kế hoạch.** Ví dụ sửa ingress routing, restore secret reference, tạo đúng image digest, điều chỉnh rollout/health path, rollback image/config hoặc roll-forward patch theo owner decision. Không dùng `docker system prune`, `down -v`, bỏ healthcheck hoặc tăng privileges như lời giải “tạm” nếu không đánh giá rủi ro.

**Bước 6 — Xác minh lại và cập nhật handoff.** Sau remediation, đo actual image identity, health/readiness/smoke/SLI/log coverage, data integrity, watch window và owner. Cập nhật trạng thái ACCEPTED/WATCHING/FAILED/ROLLED_BACK cùng chứng cứ.

### 13.3. Bộ lệnh quan sát ngắn dành cho Compose

Ví dụ trên project/service được phép:

```bash
docker context show
docker compose ps --all
docker compose images
docker compose logs --timestamps --since 15m --tail 100 api

# Kiểm tra container thực (thay ID thật):
docker inspect --format \
  'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  TEN_CONTAINER_ID

docker inspect --format \
  'image={{.Config.Image}} config_id={{.Image}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  TEN_CONTAINER_ID
```

Nếu `api` là placeholder không tồn tại, phải chọn service đúng từ `docker compose config --services`. Những lệnh này chủ yếu đọc trạng thái, nhưng `docker compose logs` có thể xuất dữ liệu nhạy cảm. Không chạy `docker compose down`/`up` trong triage nếu chưa có quyền thay đổi.

### 13.4. Bộ lệnh quan sát ngắn dành cho Swarm

Trên manager có quyền:

```bash
docker node ls
docker service ls
docker service inspect --pretty TEN_SERVICE
docker service ps --no-trunc TEN_SERVICE

# Logs nếu logging driver/support tương thích:
docker service logs --timestamps --since 15m --tail 100 TEN_SERVICE
```

- `docker service ls` cho desired/running replicas (tùy mode/CLI).
- `docker service ps` cho tasks hiện tại và task history, node placement, errors.
- `docker service logs` phụ thuộc logging driver/collector; không phải tất cả deployment dùng được.
- `docker ps` trên manager chỉ thấy containers thuộc daemon đó, **không hiển thị tất cả worker containers**.
- Nếu mất Raft quorum, việc điều phối/rollback có thể bị giới hạn; cần cluster recovery runbook, không chỉ service update.

### 13.5. Không “sửa” mất bằng chứng bằng cách xóa nguồn

Các thao tác không được coi là first response mặc định:

- `docker rm -f` trên container nghi lỗi trước khi lưu logs/inspect.
- `docker compose down -v` hoặc `docker volume prune` khi không rõ data ownership.
- `docker system prune -a` để “xóa cache trước khi kiểm tra image”.
- `docker logs` vào ticket public chưa redaction.
- `docker exec cat /run/secrets/*` để “xác minh secret được cấp”.
- `docker inspect .Config.Env` rồi paste nguyên output có thể chứa passwords.
- `docker login -p TOKEN` trong shell history để thử lại registry auth.
- Thêm `privileged: true`, mount Docker socket hoặc bỏ LSM/healthchecks để application “chạy xanh”.
- Tắt alert rules/đổi SLO sau deploy chỉ vì dashboard báo đỏ.
- Dùng `docker compose restart` để thử nạp image mới mà không hiểu recreate semantics.
- Đo sức khỏe bằng một HTTP request qua localhost của **sai Docker host**.

Mục tiêu của triage là giữ khả năng điều tra, sửa theo nguồn lỗi thật và bảo vệ dữ liệu — không biến mất log hoặc làm dashboard xanh giả.

## 14. Mười lăm tình huống cần phân tích khi bàn giao

### 14.1. Tình huống A — Deploy exit 0 nhưng health vẫn starting

Sau `docker compose up -d`, người vận hành gửi “đã thành công” ngay. Service xử lý schema migration trong hai phút, health status mới `starting` và các requests trả 503.

**Yêu cầu:** Phân biệt CREATED/RUNNING/HEALTHY/READY. Chọn thời điểm PENDING/WATCHING và acceptance criteria sau migration. Người nhận ca cần những thông tin nào thay cho câu “đã chạy lệnh”?

### 14.2. Tình huống B — Container healthy nhưng người dùng không truy cập được

Dockerfile healthcheck gọi `127.0.0.1:8080/health` trong container. External traffic đi qua TLS reverse proxy và DNS public; proxy trả 502 do upstream port sai.

**Yêu cầu:** Vì sao healthcheck PASS không chứng minh ingress? Thiết kế smoke test từ external vantage point, xem proxy/ingress logs, service publish port và timestamps; xác định ai chịu trách nhiệm sửa.

### 14.3. Tình huống C — Tag 2.4.0 nhưng container cũ vẫn chạy

CI push `api:2.4.0` hôm nay, Compose spec cũng ghi `api:2.4.0`. Image tag tại registry đã thay digest, nhưng container đang chạy có image config ID cũ từ tuần trước.

**Yêu cầu:** So `.Config.Image`, `.Image`, registry digest và release ledger. Vì sao restart không tự bảo đảm nạp image mới? Cần recreate theo approved spec/digest và kiểm tra version trên instance ra sao?

### 14.4. Tình huống D — Một replica không có logs sau deploy

Service có bốn containers; tập trung logs chỉ thấy ba `container_id`. Container thứ tư vẫn trả traffic thành công.

**Yêu cầu:** Đánh giá collector/driver/permissions/filter, log retention và required coverage. Có thể gán "logs PASS" cho release không? Nếu có waiver, ai phê duyệt, khi nào phải bổ sung?

### 14.5. Tình huống E — Healthcheck healthy nhưng queue worker chết nghiệp vụ

Một background worker nhận task từ broker, process vẫn sống và Docker healthcheck chỉ chạy `true`. Queue lag tăng nhanh, dead-letter tăng, nhưng container `healthy`.

**Yêu cầu:** Thay health contract bằng kiểm tra hữu ích nào? Chọn job/synthetic event test, queue metrics, error logs, release version và rollback/forward-fix trigger. Vì sao `docker stats` không thay được business health?

### 14.6. Tình huống F — Rollback image không khôi phục dữ liệu

Deploy D2 thực hiện migration làm thay schema. D2 lỗi; operator rollback image về D1 nhưng D1 không đọc schema mới.

**Yêu cầu:** Phân loại ROLLBACK_RISK, migration compatibility, backups/RPO/RTO và khả năng roll-forward. Vì sao không chạy restore backup khi chưa xem dữ liệu mới phát sinh?

### 14.7. Tình huống G — Logs sai timezone

Release đánh dấu 13:15 UTC nhưng application log local timezone hiển thị 20:15, collector ingest 13:18 UTC. Một kỹ sư gắn nhầm lỗi thuộc release trước.

**Yêu cầu:** Chuẩn hóa event time/ingestion time và conversion UTC+7, map theo container ID/revision. Vì sao một timestamp không có timezone có thể khiến root-cause analysis sai?

### 14.8. Tình huống H — Service 3/3 nhưng HTTP 500 tăng

Swarm service hiển thị `3/3`; cả ba tasks Running. Một phiên bản mới gọi private dependency qua credentials sai, tạo HTTP 500 trong 10% requests.

**Yêu cầu:** Cần metrics/correlation/traces nào để quy lỗi theo version? Số replicas và healthcheck có đủ chấp nhận không? Định nghĩa rollback/containment trigger có xét error budget.

### 14.9. Tình huống I — Logs và dashboard không mở được với tài khoản on-call

Release operator xem dashboard bằng tài khoản admin, nhưng người trực đêm không có quyền đọc logs index và trace service.

**Yêu cầu:** Handoff có đạt điều kiện operational continuity không? Kiểm tra link/permissions bằng identity người nhận, tạo role quyền đọc tối thiểu, không chia sẻ admin credentials để vượt lỗi.

### 14.10. Tình huống J — Docker image build local không có RepoDigests

Trong lab `docker image inspect local/app:dev` trả `RepoDigests: []`. Một báo cáo tự điền `registry_digest=sha256:image_id` từ `.Id` cho “đủ trường”.

**Yêu cầu:** Giải thích image config ID vs registry manifest digest. Handoff nên ghi gì khi chưa push/pull từ registry? Khi release thật, thu digest ở bước nào?

### 14.11. Tình huống K — Synthetic test PASS nhưng không đủ traffic

Một dịch vụ xử lý đơn hàng thật có synthetic GET `/health` 200 trong 5 phút, nhưng chưa có người dùng nào đi qua flow thanh toán sau deploy.

**Yêu cầu:** Chọn trạng thái WATCHING và kế hoạch đo request count, real/business transactions hoặc test sandbox có ý nghĩa. Tránh thao tác ghi dữ liệu tài chính thật bằng synthetic test không được phép.

### 14.12. Tình huống L — Rollback được nhưng version endpoint vẫn nói D2

Sau một rollback được duyệt, Docker container mới chạy image config ID thuộc D1. Nhưng version endpoint `/internal/version` vẫn trả `2.4.0` vì app lấy version từ một environment variable còn giá trị D2.

**Yêu cầu:** Phân tích version metadata drift giữa image labels, config, endpoint và release ledger; làm sao đảm bảo response version được lấy từ build artifact đáng tin và được cập nhật thống nhất? Có thể kết luận rollback success chỉ từ image ID không?

### 14.13. Tình huống M — Cảnh báo disk tăng khi đang watch release

Sau deploy, disk usage của Docker host tăng 20GB, trong khi logs ngày càng nhiều và container writable layer nhỏ; app vẫn healthy.

**Yêu cầu:** Khi nào cần `docker system df`, logging driver/rotation, host filesystem và inode metrics? Vì sao không chạy `docker system prune --volumes` trong lúc on-call vừa nhận ca? Có thể đánh dấu ACCEPTED nếu disk headroom đã vượt ngưỡng nguy hiểm không?

### 14.14. Tình huống N — Swarm task rescheduled sang worker khác

Service stateful có local volume trên worker-1. Sau node Drain, Swarm tạo task mới ở worker-2, health probe HTTP trả 200 nhưng dữ liệu người dùng không xuất hiện.

**Yêu cầu:** Phân biệt task/instance version health với data integrity, locality và replication. Handoff phải có storage/data verification và node placement, không chỉ “service healthy”.

### 14.15. Tình huống O — Release job đã xong nhưng on-call chưa nhận

CI pipeline kết thúc đúng giờ, logs/health PASS. Handoff ticket còn trống primary on-call, watch window end và rollback decision owner.

**Yêu cầu:** Vì sao vận hành chưa được bàn giao hoàn tất? Ai phải giữ ownership trong WATCHING, làm sao escalation khi owner vắng, và loại evidence nào cần gắn vào change record?

## 15. Bài tập, câu hỏi và checklist hoàn thành bàn giao

### 15.1. Bài tập 1 — Thiết kế handoff tối thiểu

Cho một dịch vụ HTTP có hai replicas trên Compose, sử dụng release digest D2 và database schema đã migrate. Hãy tạo một biên bản tối thiểu bao gồm:

- Tên service/environment, change ID, release owner và người nhận ca.
- Source revision/CI run, registry digest D2, runtime config revision và migration ID.
- Hai container IDs, actual image IDs, health statuses và logs query theo instances.
- External smoke test, error rate/p95 trước/sau và watch window.
- Previous known-good digest D1, schema compatibility, rollback owner/decision criteria.
- Kết luận ACCEPTED/WATCHING/FAILED kèm bằng chứng và timestamp.

Chấm PASS chỉ khi version thực tế, sức khỏe, dữ liệu và đường quan sát khớp với release intent.

### 15.2. Bài tập 2 — Phát hiện version drift

Một deployment mang spec `image: app:2.4.0`; container A đã dùng image config ID X, container B dùng ID Y. Registry có approved digest D2.

**Yêu cầu:** Xác định cần đọc các lệnh/nguồn nào để chứng minh X/Y có phải image config ID thuộc D2 trên platform tương ứng. Vì sao không chỉ so chuỗi `:2.4.0` hoặc đồng nhất X/Y trực tiếp với manifest digest? Chọn cách ghi evidence khi rollout vẫn mixed.

### 15.3. Bài tập 3 — Đọc health status có điều kiện

Một container có `State.Running=true`, `State.Health.Status=unhealthy`, RestartCount=0. App trả HTTP 200 ở root nhưng transaction yêu cầu DB thường xuyên timeout.

**Yêu cầu:** Xác định health contract hiện tại có kiểm tra gì, vì sao RestartCount=0 không mâu thuẫn unhealthy và nên test dependency/transaction thế nào. Đưa quyết định release theo gate, không tự bỏ `HEALTHCHECK` để làm dashboard xanh.

### 15.4. Bài tập 4 — Viết query logs có thể bàn giao

Giả sử logs có các fields `service`, `environment`, `release`, `container_id`, `request_id`, `timestamp`, `level` và `error_code`. Hãy đề xuất query logic cho:

- Tất cả error logs thuộc release D2 trong 30 phút sau deploy.
- Các requests thất bại liên quan trace/request ID `req-9f2e`.
- Log coverage theo từng container hiện đang Running.
- Các events về DB timeout so với baseline D1.

Tránh đưa token/PII vào query URL và báo cáo.

### 15.5. Bài tập 5 — Quyết định rollback

Một release đã vượt ngưỡng 5xx và được xem là FAILED. Previous image digest D1 còn trong registry, nhưng migration D2 không backward-compatible và đã có dữ liệu mới.

**Yêu cầu:** Viết decision tree chọn containment, feature flag, roll-forward patch hoặc restore theo owner policy. Nêu RPO/RTO, backup integrity, new writes, downtime và yêu cầu phê duyệt; vì sao rollback chỉ image có thể nguy hiểm?

### 15.6. Bài tập 6 — So health nội bộ và đường người dùng

Healthcheck trong container gọi `127.0.0.1:80/` PASS, nhưng probe từ load balancer tới endpoint TLS bị 502.

**Yêu cầu:** Tìm điểm khác nhau giữa internal loopback, Docker published port, firewall/LB configuration và external traffic. Chỉ ra logs/proxy metrics cần link trong handoff.

### 15.7. Bài tập 7 — Bàn giao mixed-release canary

Một canary 10% chạy D2, 90% chạy D1; D2 có 1% 5xx, D1 có 0.1%. Tổng 5xx còn dưới release global threshold.

**Yêu cầu:** Vì sao phải theo dõi metrics **theo version**, traffic-weighted sample size và user segment? Đề xuất guardrail riêng cho canary trước khi mở rộng traffic, không dùng chỉ số toàn cluster che lỗi.

### 15.8. Bài tập 8 — Thiết kế operational acceptance không phụ thuộc người deploy

Một ca trực đêm chỉ có on-call mới, không có SSH quyền root. Họ cần xác minh deploy và rollback theo approval.

**Yêu cầu:** Thiết kế read-only dashboard/logs/CI release ledger và một cơ chế delegated deploy/rollback đã duyệt, không chia sẻ Docker socket root/admin PAT. Xác định dữ liệu nào cần xuất sẵn trong biên bản để người trực không phụ thuộc vào kỹ sư deploy ban đầu.

### 15.9. Câu hỏi tự kiểm tra

1. Vì sao `docker compose up -d` trả mã 0 chưa đủ để kết luận release được chấp nhận?
2. Bàn giao sau deploy khác thông báo “đã triển khai” ở những loại bằng chứng nào?
3. Ai cần được ghi nhận trong handoff ngoài release operator?
4. Phân biệt Created, Running, Healthy, Ready và Serving correctly.
5. Docker Healthcheck có kiểm tra được một giao dịch nghiệp vụ end-to-end mặc định không?
6. `health=starting` có đồng nghĩa health đã PASS không?
7. Container không khai báo `HEALTHCHECK` thì nên ghi healthy hay NOT_CONFIGURED?
8. Trong Docker standalone, `unhealthy` có tự khiến container restart trong mọi trường hợp không?
9. Vì sao `restart: unless-stopped` không thay readiness và rollback policy?
10. Internal loopback probe và external ingress smoke test khác nhau ở chỗ nào?
11. Docker Compose `depends_on: condition: service_healthy` giải quyết trường hợp gì, không giải quyết trường hợp gì?
12. Những fields nào trong `docker inspect .State` có ích khi chẩn đoán crash/restart/OOM?
13. `docker logs --timestamps` giúp điều tra timeline như thế nào?
14. Vì sao timestamp của application và ingestion time của collector có thể không giống nhau?
15. `docker info .LoggingDriver` khác `container.HostConfig.LogConfig` ở phạm vi nào?
16. Khi `docker logs` trống, cần kiểm tra những nguyên nhân nào trước khi kết luận không có lỗi?
17. Vì sao một URL dashboard/log query không nên chứa credentials/token?
18. Structured log nên có những fields nào để liên kết request với release/instance?
19. Những nội dung nào tuyệt đối không nên đưa vào logs và biên bản bàn giao?
20. Image tag khác registry manifest/index digest như thế nào?
21. `docker inspect .Image` và registry `image@sha256:...` có luôn bằng nhau không?
22. Vì sao `docker image inspect .RepoDigests` có thể rỗng khi build image local?
23. Làm thế nào xác minh actual version của từng instance khi rollout có nhiều replicas?
24. Version endpoint và OCI image labels có thể bị drift theo những cách nào?
25. Vì sao một service `3/3` không đồng nghĩa chức năng nghiệp vụ healthy?
26. Khi cả ba replicas Running nhưng p95 tăng gấp ba, cần quan sát gì?
27. Golden signals gồm những nhóm gì và chúng bổ sung logs thế nào?
28. Khi release có quá ít requests, 5xx=0 có tự chứng minh success không?
29. Vì sao cần phân tách SLI theo canary version thay vì chỉ xem trung bình toàn cluster?
30. Những mục nào phải có trong baseline trước khi deploy?
31. Trạng thái WATCHING khác ACCEPTED ở trách nhiệm và mốc thời gian nào?
32. Khi một gate bắt buộc NOT_OBSERVABLE, có thể tự gán PASS không?
33. Nếu một database migration không backward-compatible, rollback image cũ có những nguy cơ gì?
34. `docker compose restart` có tự thay image bytes sau khi source tag đổi không?
35. `docker service rollback` có tự restore database volume không?
36. Những metadata nào cần lưu để một release có thể được tái triển khai/rollback theo đúng digest?
37. Vì sao không nên dùng `docker compose down -v` trong runbook rollback mặc định?
38. Logs/metrics/traces nên được bàn giao dưới dạng nguồn truy cập nào, có giới hạn quyền ra sao?
39. Khi on-call không có quyền xem logs, ai chịu trách nhiệm khắc phục trước khi handoff hoàn tất?
40. Sau rollback command thành công, cần kiểm chứng lại những mục gì?
41. Tại sao healthcheck nội bộ PASS nhưng proxy có thể trả 502?
42. Vì sao disk/inodes, CPU throttling và OOM vẫn cần theo dõi sau release?
43. Trong Swarm, `docker ps` trên manager có hiển thị tất cả container của các worker không?
44. Vì sao release evidence phải có Docker context/Compose project/Swarm cluster?
45. Người nhận ca cần làm gì khi handoff không có previous known-good digest?
46. Sự khác biệt giữa release intent và runtime reality ảnh hưởng rollback như thế nào?
47. Vì sao một link log query chỉ lọc `service` mà không lọc `release`/`environment` có thể gây sai kết luận?
48. Trong incident, vì sao không được xóa container cũ trước khi thu thập logs/metadata?
49. Khi nào nên dùng feature flag/roll-forward thay vì rollback image?
50. Cần điều kiện gì để khẳng định release đã được **bàn giao có thể vận hành**, không chỉ deploy kỹ thuật?

### 15.10. Checklist trước khi thực hiện triển khai

**Định danh và quyền truy cập**

- [ ] Xác nhận service/environment, Docker context/daemon, project/stack/cluster và owner.
- [ ] Có change/release ticket, người phê duyệt, deployment window và on-call.
- [ ] Source commit, CI run, tests/scans, approved image **registry digest** đã được lưu.
- [ ] Runtime spec/Compose files, config revision và secret references được xác định, không ghi plaintext secrets.
- [ ] Image có version/revision metadata hoặc API version endpoint phù hợp với policy.
- [ ] Các node/worker có thể pull đúng artifact digest theo auth/network policy.

**Dữ liệu, sức khỏe và kế hoạch rollback**

- [ ] Có baseline logs/5xx/p95/traffic, error budget, restarts và dependency state.
- [ ] Có mô tả rõ `HEALTHCHECK`, readiness/smoke tests và expected replicas.
- [ ] Đã kiểm tra backup/restore, schema migration compatibility, data state và RPO/RTO nếu liên quan.
- [ ] Previous known-good digest/config được giữ và có thể re-pull/redeploy.
- [ ] Rollback triggers, người quyết định và runbook được phê duyệt.
- [ ] Hệ thống có monitoring/logging collector/alerts hoạt động trước khi thay đổi.
- [ ] Có chính sách watch window theo workload, không đặt thời gian quá ngắn theo thói quen.

### 15.11. Checklist ngay sau khi deploy

**Runtime**

- [ ] Ghi UTC deploy start/end, CI deployment run ID và change ID.
- [ ] Đúng Docker context/Compose project/Swarm cluster; không quan sát nhầm môi trường.
- [ ] Đủ desired/running replicas; không có task rejected/pending hoặc bất thường chưa giải thích.
- [ ] Container/task IDs, node IDs/hostnames và image config IDs được ghi.
- [ ] Actual version/revision của **từng instance** khớp approved release hoặc canary policy.
- [ ] Không có restart loop/exit/OOM mới; CPU/memory/disk/inodes trong vùng an toàn.

**Sức khỏe và chức năng**

- [ ] Healthcheck được đánh giá đúng contract; nếu không có thì ghi NOT_CONFIGURED.
- [ ] Startup/readiness PASS theo mục tiêu nghiệp vụ và dependencies.
- [ ] Smoke tests thực thi qua đúng network entrypoint, đúng environment.
- [ ] Error rate và p95/p99 không regression vượt ngưỡng đã duyệt.
- [ ] Với worker/batch, có job/queue/synthetic tests và không tăng dead-letter bất thường.
- [ ] Với data, migration/integrity/persistence đã được owner xác minh.
- [ ] Với canary/mixed-release, đã so metrics theo từng version và traffic share.

**Nhật ký và tín hiệu vận hành**

- [ ] Logs có UTC timestamps/correlation và đủ instance coverage.
- [ ] Log driver/collector được xác minh; không chỉ dựa logs trống.
- [ ] Dashboard/trace/log query links trỏ đúng release/environment/time range.
- [ ] Release marker/annotation và alerts routing/retention/permissions đã được kiểm tra.
- [ ] Không đưa tokens/PII vào log screenshots, reports hoặc metadata.
- [ ] Known warnings/alerts có owner, severity, next action và hạn xử lý.

### 15.12. Checklist bàn giao cho on-call

- [ ] Handoff record có change ID, owner/approver và người nhận ca/backup cụ thể.
- [ ] Source commit, build ID, release digest, config/migration revision và timestamp đầy đủ.
- [ ] Mọi actual container/task versions và health statuses có bằng chứng, không suy từ tag.
- [ ] Có links logs/metrics/traces và người nhận có quyền mở được.
- [ ] Có mốc watch window end và ai phải review lại status.
- [ ] Release status là ACCEPTED/WATCHING/FAILED/ROLLED_BACK với lý do.
- [ ] Rollback/forward-fix triggers và decision/implementation owners rõ ràng.
- [ ] Previous digest/config, data compatibility và recovery/backup policy được nêu cụ thể.
- [ ] Có kênh incident/escalation và các cảnh báo cần chú ý.
- [ ] Hạn chế còn mở được ghi thành issue/action item có người chịu trách nhiệm.
- [ ] Tránh dùng lời hứa chung “nếu lỗi sẽ rollback” khi chưa có artifact/data plan.
- [ ] Người nhận xác nhận đã đủ thông tin vận hành, không chỉ xác nhận đã đọc tin nhắn.

### 15.13. Checklist sau rollback/khôi phục

- [ ] Có incident/change reference, lý do kích hoạt và phê duyệt hành động.
- [ ] Đã ghi rõ rollback image, config, feature flag hay dữ liệu — không gộp chung.
- [ ] Actual running containers/tasks đã khớp release **được chọn để khôi phục**.
- [ ] Registry digest/OCI revision labels và application version endpoint nhất quán.
- [ ] Health/readiness/smoke tests PASS lại trên đúng điểm truy cập.
- [ ] Error rate/latency/queue/dependency metrics trở về mức chấp nhận.
- [ ] Database/schema/data integrity và backup/replication đã được kiểm chứng.
- [ ] Logs/traces của cả phiên bản lỗi và phiên bản phục hồi còn truy vấn được.
- [ ] Alert watch window tiếp tục với owner rõ; không kết thúc incident ngay khi lệnh rollback exit 0.
- [ ] Có root cause follow-up, lessons learned, test/prevention action và review trước release tiếp theo.

### 15.14. Bảng quyết định nhanh cho người trực

| Câu hỏi tại thời điểm nhận ca | Nguồn bắt đầu | Phân tích tiếp |
| --- | --- | --- |
| Đây có đúng host/project đang deploy? | `docker context show`, `docker compose ps` | Project/cluster identity, release run |
| Container đang chạy phiên bản nào? | `docker inspect .Image`, labels | Registry digest/source commit mapping |
| Image đã được push đúng release chưa? | CI run + registry digest/attestation | Tag immutability, manifest/index |
| Process đã chạy chưa? | `docker ps`, `.State.Running` | Exit code/restart count/OOM |
| Docker healthcheck PASS chưa? | `docker inspect .State.Health` | Probe contract, health log |
| Người dùng có truy cập được không? | External smoke test + ingress metrics | Proxy/LB/network và business SLI |
| Có regression sau deploy không? | 5xx/p95/traffic + release marker | Trace/logs theo revision |
| Logs có đủ và có thể truy vấn không? | Compose/container logs + collector | Log driver, retention, permissions |
| Service có quá ít traffic để đánh giá không? | Request count + synthetic tests | WATCHING/longer window |
| Có thể rollback image không? | Previous digest/config + registry | Migration/data compatibility, backup |
| Lệnh rollback chạy thành công, đã phục hồi chưa? | Actual revision + smoke/SLI | Data health, watch period |
| Có cần escalate không? | Gate status + error budget + incident runbook | Owner/on-call/approver |
| On-call tiếp tục theo dõi gì? | Handoff ticket + alerts + dashboards | Watch end và next review |

### 15.15. Một ví dụ báo cáo kết luận gọn nhưng có thể kiểm chứng

```text
CHANGE: CHG-1012 / orders / staging
INTENDED: commit 5a3f..., registry digest D2, config C2
ACTUAL: 3/3 instances verified at D2 (container IDs linked)
HEALTH: 3/3 healthy; readiness + external smoke PASS
SLO: 5xx/p95 within approved gate for measured traffic
LOGS: dashboard link scoped to revision and UTC deployment window
DATA: migration none; backup check N/A
WATCH: until <UTC_TIMESTAMP>, owner <ONCALL>
RECOVERY: previous approved D1 + C1, re-pull tested
STATUS: WATCHING (not yet ACCEPTED)
OPEN: confirm end-of-window SLI and update ticket
```

Đây là **báo cáo minh họa**, không phải dữ liệu thật. Nếu một field không được đo, ghi `NOT_OBSERVABLE`/`PENDING` kèm lý do; không dùng số đo dự kiến làm kết quả thực.

### 15.16. Tóm tắt để ghi nhớ

- **Đúng bản phát hành:** Không chỉ tin tag; nối source revision → CI run → registry digest → actual container image → app version.
- **Đúng sức khỏe:** Không chỉ tin `Up` hoặc `healthy`; kiểm tra readiness, synthetic/functional flow, metrics và dependencies.
- **Đúng nhật ký:** Biết logs nằm ở driver/collector nào, có timestamp/correlation/instance/release, retention và quyền truy cập.
- **Đúng khả năng phục hồi:** Có previous-known-good artifact, config/data compatibility, rollback triggers và người có quyền quyết định.
- **Đúng trách nhiệm:** Handoff cần owner, người nhận ca, cửa sổ theo dõi, trạng thái và bằng chứng; không chỉ “deploy done”.

**Ghi nhớ:** Sau triển khai Docker, một hệ thống chỉ thực sự được **bàn giao vận hành** khi người nhận có thể trả lời bằng bằng chứng: **phiên bản nào đang chạy trên instance nào, ứng dụng có phục vụ đúng hay không, log/metrics/traces ở đâu, và khi sai thì ai quyết định cách phục hồi nào an toàn**. Hãy lưu version theo digest và revision, quan sát health **lẫn** hành vi nghiệp vụ, gắn UTC timeline/correlation cho logs, rồi chuyển trách nhiệm kèm watch window và rollback plan. **Thành công của lệnh triển khai không thay thế thành công của ứng dụng và khả năng phục hồi.**
