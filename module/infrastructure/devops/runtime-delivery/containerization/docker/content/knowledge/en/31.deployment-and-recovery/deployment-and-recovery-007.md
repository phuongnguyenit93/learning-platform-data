# Quay lại image cũ và giới hạn khi dữ liệu hoặc cấu hình đã đổi

Giả sử phiên bản `app:v2` vừa triển khai gặp lỗi, còn `app:v1` trước đó hoạt động tốt. Trong Docker, bạn có thể dừng container mới và tạo lại container từ image v1, dùng `docker compose up` với một image reference cũ hoặc yêu cầu Swarm rollback service spec. Nhưng nếu v2 đã **thay schema database, ghi dữ liệu theo định dạng mới, rotate secret, thay network/config hoặc gửi message ra ngoài**, thao tác quay lại image v1 **không tự đảo ngược** những thay đổi ấy. Trường hợp xấu, v1 không khởi động được, đọc sai dữ liệu hoặc khởi động được nhưng âm thầm làm hỏng state mới.

Đây là bài của chương **Triển khai và phục hồi** trong mô-đun `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, gắn kiến trúc Docker Engine, image/container, volumes, Dockerfile, BuildKit, Compose, quản lý tài nguyên và bảo mật chuỗi cung ứng với thực tế vận hành release. Chủ đề trực tiếp là **quay lại image cũ và giới hạn khi dữ liệu hoặc cấu hình đã đổi**: xác định phạm vi rollback, truy vết image bất biến, thiết kế tính tương thích trước khi deploy, phân biệt rollback/forward-fix/data restore, và kiểm tra an toàn sau khi đổi phiên bản.

**Mục tiêu học tập:** hoàn thành bài, bạn có thể:

1. Phân biệt **image rollback**, **container recreation**, **Compose project update**, **Swarm service rollback**, **database restore** và **application state recovery**.
2. Giải thích vì sao tag `latest` không đủ để xác định artifact cũ; dùng image digest, commit/build ID và bằng chứng supply-chain.
3. Dự đoán những thay đổi **không bị hoàn tác** khi chọn image cũ: named/bind volumes, DB migrations, queues, object storage, secrets, config, network và hệ thống ngoài.
4. Thiết kế migration **expand–migrate–contract**, backward/forward compatibility, feature flags và rollback window.
5. Đặt quyết định **rollback image, roll forward, restore dữ liệu, PITR hoặc failover** theo mức ảnh hưởng, RPO/RTO và tính nhất quán.
6. Thực hiện lab Docker độc lập: chạy v1, tạo bản sao state, nâng sang v2, cố ý thay schema, chứng minh image-only rollback thất bại và thử phục hồi trên **volume mới** mà không ghi đè state gốc.
7. Soạn runbook trước/sau release, quan sát metrics/logs và ngăn các thao tác dọn dẹp làm mất bằng chứng hoặc dữ liệu thật.

> **Ranh giới an toàn:** Các lệnh có `docker stop/rm` trong bài chỉ được dùng trên **container có tên lab do bạn tự tạo**. Không chạy `docker volume rm`, `docker compose down -v`, `docker system prune`, restore đè dữ liệu, rollback database hoặc đổi image production chỉ để minh họa. Các ví dụ production là **runbook và cú pháp tham khảo**, không phải lời mời thực thi trên hệ thống đang phục vụ khách hàng.

## 1. Một release gồm nhiều loại trạng thái, không chỉ image

Mô hình đơn giản:

```mermaid
flowchart LR
    SRC["Source commit + CI build"] --> IMG["OCI image / digest"]
    IMG --> CTR["Container process"]
    CFG["Environment, configs, secrets"] --> CTR
    VOL["Named / bind volumes"] <--> CTR
    DB["External database / schema"] <--> CTR
    QUEUE["Queues + events + consumers"] <--> CTR
    EXT["Object store / third-party APIs"] <--> CTR
    ORCH["Compose / Swarm / rollout policy"] --> CTR
```

Một container đang chạy có thể được mô tả bằng **tuple**:

\[
\text{RuntimeRelease} =
(\text{ImageDigest}, \text{ConfigVersion}, \text{SecretRefs},
\text{DataSchema}, \text{ExternalState}, \text{DeploymentSpec})
\]

Đây là **mô hình tư duy**, không phải một Docker API object thật. Khi bạn đổi lại **chỉ** `ImageDigest`, những thành phần còn lại **thường không tự đổi**. Do đó, một “rollback thành công” ở lớp orchestrator chưa chắc là “dịch vụ phục hồi thành công”.

### 1.1. Ba lớp kết quả thường bị đánh đồng

| Lớp | Câu hỏi chính | Phép xác minh |
| --- | --- | --- |
| **Artifact** | Đúng image cũ, đúng platform và provenance chưa? | Immutable digest, release registry, image ID, build/run records |
| **Runtime** | Container/service đã chạy image đó, cấu hình nào? | `docker inspect`, Compose/Swarm desired state, config refs |
| **Business** | Dữ liệu vẫn đúng, request/queue/DB vẫn hoạt động chưa? | External probes, DB constraints, business metrics, reconciliation |

**`docker ps` báo Up hoặc Swarm service báo 3/3** chỉ hỗ trợ một phần của lớp Runtime. Điều đó **không chứng minh** business layer đã phục hồi.

### 1.2. Một chuỗi sự kiện gây rollback thất bại

```text
09:00  Release v1: image digest D1; database schema S1
09:10  Snapshot database tại S1 (RPO = thời điểm snapshot)
09:15  Deploy v2: image digest D2; schema migration S1 -> S2
09:20  v2 ghi 5.000 orders theo schema S2 và gửi webhooks
09:30  Healthcheck lỗi; operator muốn trở lại D1
09:31  Container v1 chạy lại từ image D1
09:32  v1 không đọc được schema S2; healthcheck 503

Kết quả: image rollback đã thực hiện,
         nhưng service/data rollback chưa đạt
```

Nếu khôi phục database snapshot `09:10` để v1 đọc được, **5.000 orders từ 09:20 có thể biến mất** trừ khi có cơ chế tái hòa giải/replay nhất quán. Nếu đã gửi webhooks, restore DB cũng **không thu hồi** side effects ở hệ thống đối tác.

## 2. Docker image bất biến theo digest, nhưng tag có thể dịch chuyển

Một Docker image gồm image configuration và các layers được nhận diện theo content digests; OCI manifest/index dùng digest để tham chiếu nội dung phát hành. **Tag** như `app:v1` hoặc `app:stable` là tên chỉ tới artifact và có thể bị registry/publisher **đổi điểm trỏ**.

| Định danh | Ví dụ | Khi nào đủ cho rollback? |
| --- | --- | --- |
| `:latest` | `registry.example/app:latest` | **Không đủ**; tag mutable, thiếu revision đáng tin |
| Semver tag | `app:2.3.1` | Hữu ích để đọc; chỉ đáng tin nếu registry policy bảo vệ bất biến |
| Commit-based tag | `app:git-a1b2c3d` | Truy vết tốt hơn, nhưng tag vẫn có thể bị ghi đè |
| Image digest | `app@sha256:<digest>` | Ràng buộc artifact cụ thể; cần đúng registry/index/platform |
| Container image ID | `sha256:...` từ `docker inspect` | Xác định image trong local daemon, **không luôn là registry manifest digest** |
| Release record | Commit, build run, digest, config, migrations | Cần để xác minh **toàn trạng thái** khi phục hồi |

### 2.1. Vì sao Dockerfile quay lại commit cũ vẫn chưa đủ?

Hai lần build cùng Dockerfile/source có thể tạo output khác do:

- `FROM base:tag` được resolve sang image digest mới.
- Package manager tải dependency mới vì không lock/hash đúng.
- BuildKit/compiler/runtime/toolchain version khác.
- Timestamp, code generation, build args hoặc external download thay đổi.
- Platform architecture khác (`linux/amd64` và `linux/arm64`).

Nếu chỉ chạy `git checkout OLD_COMMIT && docker build ...`, bạn đang **rebuild code cũ**, chưa chắc lấy lại **đúng bytes image đã chạy**. Trong incident cần rollback nhanh, cách ít biến số hơn là chọn **image digest cũ đã phát hành và kiểm chứng**, còn rebuild/reproduce là nhiệm vụ bổ sung khi cần.

### 2.2. Quản lý danh tính artifact ở release

```text
release_id: release-2026-11-30-a
source_repository: organization/service
source_commit: <full reviewed git SHA>
build_run_id: <trusted CI run ID>
registry_reference: registry.example.invalid/organization/service
image_index_digest: sha256:<actual digest>
platform: linux/amd64
runtime_config_revision: config-42
secrets_rotation_epoch: keyset-7
schema_revision: 23
db_backup_or_pitr_bookmark: <verified recoverable point>
deployment_spec_revision: deploy-18
rollback_eligibility: <approved / conditional / blocked>
```

Đây là **schema minh họa**, không chứa credentials thật; `example.invalid` và các placeholder không phải registry thật. Một bản release có thể chạy nhiều platform: phải kiểm tra digest ở cấp **image index** và platform-specific manifest khi rollback đa kiến trúc.

### 2.3. Các phép kiểm tra đọc-only

```bash
# Trên Docker context được phép quan sát:
docker context show
docker image ls --digests
docker image inspect IMAGE_REF \
  --format 'id={{.Id}} tags={{json .RepoTags}} digests={{json .RepoDigests}}'

docker container inspect CONTAINER_NAME \
  --format 'config_image={{.Config.Image}} image_id={{.Image}} created={{.Created}}'
```

`IMAGE_REF` và `CONTAINER_NAME` là placeholders cần thay theo artifact bạn được phép xem. `.RepoDigests` có thể trống với image chỉ build local chưa push/pull từ registry. **Không suy “RepoDigests trống tức image giả”**, cũng không nhầm image ID với digest của manifest/index đã publish.

### 2.4. Image cũ phải còn tồn tại và được phép pull

Kế hoạch rollback không có ý nghĩa nếu registry đã xóa/garbage-collect image digest, credentials pull hết hạn, signature policy không cho image cũ, hoặc worker trên platform khác không thể chạy manifest. Cần retention policy cho **N releases đủ dài**, mirror/backup registry khi cần và định kỳ thử **pull theo exact digest** trên môi trường phù hợp.

**Không hạ chuẩn supply-chain security chỉ để rollback:** image cũ có thể chứa CVE nghiêm trọng, signer bị thu hồi hoặc base image không còn được duyệt. Quyết định dùng artifact cũ phải cân bằng tác động sự cố và yêu cầu an ninh, có phê duyệt/exception rõ thời hạn.

## 3. Rollback image là thay container process, không “quay thời gian”

Container runtime sử dụng image làm bộ filesystem **read-only lower layers**, kết hợp writable layer riêng và mount volumes/bind mounts. Khi tạo lại container từ image cũ:

```mermaid
flowchart TD
    V2["App v2 container<br/>image D2"] --> W2["Writable container layer v2"]
    V2 --> DATA["Named volume /data<br/>schema S2, records mới"]
    V2 --> EXT["Database/queue/object store<br/>external side effects"]
    CHANGE["Rollback: stop/remove v2; create v1"] --> V1["App v1 container<br/>image D1"]
    V1 --> W1["NEW writable container layer"]
    V1 --> DATA
    V1 --> EXT
```

### 3.1. Những gì thay và không thay

| Thành phần | Khi quay về image cũ | Lưu ý |
| --- | --- | --- |
| Read-only image layers | **Thay bằng layers của image cũ** | Nếu đúng digest được pull |
| Container PID/process state | **Process mới**, trừ kỹ thuật đặc thù không nằm trong rollback thường | Connections/RAM/in-flight requests không được phục hồi |
| Container writable layer | Thường **được tạo lại** khi recreate | File chỉ ở layer cũ có thể mất, nếu không backup |
| Named Docker volume | **Không đổi chỉ vì image đổi** | State S2 vẫn còn nếu mount cùng volume |
| Bind-mounted host directory | **Không đổi** | Host paths/files còn theo cách đã thay |
| External SQL/NoSQL database | **Không tự rollback** | Schema, rows, migrations, transactions còn |
| Queue/stream offsets | **Không tự rollback** | Messages có thể đã ack/emit |
| Object store | **Không tự rollback** | Files/metadata bên ngoài vẫn mới |
| Application feature flags | **Không tự rollback** | Service config/flag store tồn tại riêng |
| Compose env/secrets/config | Chỉ đổi nếu bạn chọn revision cũ tương ứng | Thay image không tự phục hồi config revision |
| Network/ports/reverse proxy | Có thể không đổi hoặc phải recreate | Routing/certs/ingress cần kiểm chứng |
| Registry tag | Không nhất thiết đổi | Runtime có thể vẫn dùng image đã pull trước |

### 3.2. Vì sao container writable layer là nơi nguy hiểm để giữ dữ liệu

Nếu ứng dụng ghi `/app/database.sqlite` vào writable layer của container mà không mount volume, thay container bằng `docker rm`/`compose up --force-recreate` có thể **làm mất dữ liệu**. Docker volumes/bind mounts giúp tách persistence khỏi container lifecycle, nhưng bản thân chúng **không tạo snapshot/backup tự động**.

### 3.3. Lệnh `docker restart` không đổi image

```bash
docker restart CONTAINER_NAME
```

Lệnh này **restart process của cùng container**, sử dụng image/config đã gắn khi tạo container. Nó **không pull image tag cũ và không biến container từ v2 thành v1**. Để đổi image, cần **tạo container mới** từ image đã chọn hoặc để orchestrator recreate task/container theo spec mới.

### 3.4. Không xóa volume khi chỉ muốn đổi image

`docker compose down -v` hoặc `docker volume rm` có thể xóa volumes liên quan, gây mất dữ liệu. Đừng chạy chúng như bước rollback image thường. **Cần mô tả chính xác volumes nào thuộc project, external hay named**, và kế hoạch data recovery độc lập trước mọi thao tác teardown.

## 4. Rollback trong Docker Engine đơn lẻ: container được tạo lại

Trên một Docker Engine, bạn có thể giữ **hai image v1/v2** trong local image store hoặc registry, rồi tạo container mới từ version đã chọn. Thao tác cần quản lý **image reference, container create configuration, port mapping, volumes, secrets, restart policy, network và resource limits** một cách nhất quán.

### 4.1. Một kế hoạch rollback thực chất

```text
Trước release:
  Ghi exact image digest D1 + config C1 + schema/data S1
  Kiểm tra registry retention, backup và rollback compatibility

Deploy v2:
  Pull D2, kiểm tra signature/policy
  Stop/drain v1 theo availability strategy
  Create v2 với C2 + volumes
  Chạy smoke/readiness/business checks

Khi v2 lỗi:
  Đánh giá S2/C2 có đọc/ghi được bằng v1 không
  Nếu có: dùng D1 và config tương thích, vẫn gắn volume hiện có
  Nếu không: forward-fix hoặc data recovery có kế hoạch
  Xác minh dữ liệu/traffic, không chỉ container "Up"
```

### 4.2. Cú pháp minh họa (không dùng trên hệ thống thật nếu chưa có runbook)

```bash
# GIẢ ĐỊNH: các refs cũ/mới đã được release pipeline xác minh.
# Không chạy nguyên văn: MY_APP, MY_PORT và IMAGE_DIGEST là placeholders.
docker image inspect IMAGE_DIGEST_OLD
docker container inspect MY_APP \
  --format 'image={{.Config.Image}} image_id={{.Image}}'

# Quy trình container replacement chỉ được thực hiện
# khi đã có drain/backup/approval và chính xác phạm vi MY_APP.
# docker stop MY_APP
# docker rm MY_APP
# docker run -d --name MY_APP \
#   --mount type=volume,source=MY_DATA,target=/app/data \
#   --publish 127.0.0.1:MY_PORT:8080 \
#   IMAGE_DIGEST_OLD
```

Lệnh `docker run` ví dụ **cố tình chưa đầy đủ** cho production: thiếu user/security options, env/secrets, network, healthcheck, restart policy và limits. Vì vậy **không copy lại một command từ shell history rồi coi đó là rollback an toàn**. Hãy lưu container/service specification có kiểm soát phiên bản.

### 4.3. Image cũ không đồng nghĩa container ID cũ

Sau container recreation, container ID/PID và writable layer đổi. Ứng dụng có thể còn cùng **logical service name** hoặc container name nếu bạn xóa đối tượng cũ và tạo mới. Metrics nên gắn với **release/image digest, instance ID và schema version** để không nhầm "service name vẫn vậy" với "process chưa đổi".

### 4.4. Khi nào có thể rollback chỉ image?

Điều kiện tương đối thuận lợi:

- V2 thay code xử lý lỗi nhưng **không phá định dạng dữ liệu**.
- Schema DB mới chỉ **thêm cột/bảng** mà v1 vẫn đọc/ghi an toàn.
- Config/secrets cũ hoặc phiên bản tương thích vẫn sẵn có theo policy.
- Các event/protocol do v2 đã phát không tạo hành vi mà v1 không xử lý được.
- Load balancer, sessions và migrations đã có strategy để chuyển traffic.

Ngay cả khi mọi điều kiện trên đúng, phải đo **readiness, error rate, business invariants** sau rollback. Không tự động tuyên bố thành công khi container có PID.

## 5. Docker Compose: quay image về revision cũ nhưng volume vẫn là hiện tại

Compose giúp quản lý **project** gồm service definitions, env, networks và volumes. Đổi `services.api.image` từ image v2 sang image v1 rồi chạy `docker compose up -d` thường khiến Compose **recreate service container** khi cấu hình hoặc image thay đổi, nhưng dữ liệu persistent **không tự trở về snapshot trước release**.

### 5.1. File Compose minh họa có image ref tách khỏi YAML

```yaml
# compose.yaml — mô hình tham chiếu, dùng Docker Engine được phép.
name: rollback-demo

services:
  api:
    image: ${APP_IMAGE:?Must select approved immutable image reference}
    environment:
      APP_CONFIG_VERSION: ${APP_CONFIG_VERSION:?Set compatible config version}
      DATA_SCHEMA_EXPECTED: ${DATA_SCHEMA_EXPECTED:?Set expected schema}
    ports:
      - "127.0.0.1:18097:8080"
    volumes:
      - appdata:/data
    restart: unless-stopped

volumes:
  appdata:
```

Biến `APP_IMAGE` được cấp từ release records, ưu tiên registry digest đã verify thay vì `latest`. Các biến config/schema là **ý định minh họa**; ứng dụng phải thực sự đọc và kiểm chứng chúng. `appdata` vẫn được giữ qua recreate nếu không bị xóa. Phải dùng project name riêng và kiểm tra volume ownership trên host thật.

### 5.2. Các bước quan sát trước khi đổi image

```bash
# Đọc-only, trên project của bạn:
docker compose config
docker compose images
docker compose ps -a
docker compose config --services
```

`docker compose config` hiển thị model đã resolve/interpolate, có thể **lộ environment, mount paths hoặc secrets nếu cấu hình đưa giá trị vào YAML**, nên không đăng nguyên output vào ticket công khai. Ghi lại project name, image digest/ID, volumes, network và config commit trước khi thay bất kỳ giá trị nào.

### 5.3. Mẫu thay đổi có kiểm soát

Với một project Compose đã được version control và deployment pipeline tin cậy:

1. Xác định `APP_IMAGE` cho v1 bằng **approved digest** và config refs tương thích.
2. Kiểm tra migrations/state đang ở revision nào. Nếu v1 không tương thích với current state, **chưa thực hiện** `up`.
3. Kiểm tra model sau interpolation và source của env variables: `docker compose config -q`.
4. Thực hiện rollback theo window/traffic strategy: `docker compose up -d --no-deps api` ở project tương ứng **khi chính sách và dependency state cho phép**.
5. Quan sát container image ID, app readiness, DB/data invariants và client errors.
6. Giữ bản ghi release/traces và rollback image v2 trong trường hợp phải roll forward.

`--no-deps` tránh tự khởi động dependencies của service, **không bảo đảm những dependencies đó đang tương thích hoặc khỏe mạnh**. Nếu image tag mutable, Compose có thể cần pull image mong muốn trước; ưu tiên exact digest để loại mơ hồ.

### 5.4. Các lệnh có ý nghĩa khác nhau

| Lệnh | Ý nghĩa | Có tự phục hồi dữ liệu/config? |
| --- | --- | --- |
| `docker compose restart api` | Restart container hiện có | **Không**, cũng không đổi image sang v1 |
| `docker compose up -d api` | Tạo/recreate theo Compose model hiện tại nếu cần | **Không** phục hồi volume |
| `docker compose up -d --force-recreate api` | Ép recreate dù config/image chưa đổi | **Không**, có thể gây downtime |
| `docker compose pull api` | Tải image theo reference của config | **Không** thay container đang chạy |
| `docker compose down` | Dừng/remove project containers và networks theo scope | **Không** rollback image/data |
| `docker compose down -v` | Có thể xóa named/anonymous volumes của project theo semantics | **Rủi ro mất dữ liệu**, không dùng làm rollback |

Đặc biệt, **Compose không cung cấp lịch sử rollout/undo database giống transactional version control**. Nếu cần rollback, pipeline phải lưu **Git revision của Compose config và image digest**, không chỉ mong có một `docker compose rollback` tương đương Git.

### 5.5. Tránh sửa `.env` không kiểm soát

Compose interpolation dựa trên environment, `.env` và các file cấu hình được chọn. Một image D1 có thể cần `FEATURE_MODE=legacy`, nhưng operator chỉ đổi `APP_IMAGE` mà giữ `FEATURE_MODE=new` hoặc đã rotate `JWT_KEY_ID`, khiến v1 fail. Đóng gói **config refs/feature flags** trong release record và xác minh giá trị tương thích, không copy plaintext secrets từ một release cũ không còn an toàn.

## 6. Swarm service rollback: cơ chế điều phối chỉ biết service spec

Docker Swarm giữ service specification và có cơ chế **rolling update, update failure policies và rollback** ở cấp service. Nó có thể quay service về **cấu hình task trước đó** và tạo lại tasks theo spec đó. Tuy nhiên, **Swarm không snapshot/reverse migrations trên volumes/database** và cũng không thu hồi messages đã được xử lý.

### 6.1. Ví dụ chính sách update

```yaml
# Stack file mẫu (phong cách legacy version 3 cho Swarm).
version: "3.8"
services:
  api:
    image: registry.example.invalid/team/api:release-2
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 10s
        monitor: 30s
        failure_action: rollback
      rollback_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure
```

`registry.example.invalid` là placeholder **không pull được**, mẫu để đọc hiểu config chứ không phải triển khai thật. Với release, dùng digest đã ký/xác minh và kiểm tra worker nodes có thể pull. Config policies ảnh hưởng thứ tự/tốc độ và quyết định khi task update failure, **không phải health/business migration transaction**.

### 6.2. Các lệnh quan sát trên Swarm manager

```bash
docker service ls
docker service ps --no-trunc API_SERVICE
docker service inspect --pretty API_SERVICE
docker service inspect API_SERVICE --format '{{json .UpdateStatus}}'
```

`API_SERVICE` là placeholder. `UpdateStatus` có thể chưa có nếu chưa update. Task `Running` cho thấy runtime state, không nhất thiết API đã sẵn sàng hoặc dữ liệu tương thích.

### 6.3. Rollback service spec không đồng nghĩa rollback data

```bash
# CÚ PHÁP THAM KHẢO; không chạy trên cluster không thuộc quyền:
# docker service rollback API_SERVICE

# Hoặc theo release governance, update về exact digest cũ đã duyệt:
# docker service update --image REGISTRY/APP@sha256:ACTUAL_DIGEST API_SERVICE
```

Trước khi dùng trên cluster thật, kiểm tra phiên bản Docker CLI/service history và policy update. Nếu update có trigger rollback tự động, kết quả là **service desired spec trở về previous spec** trong phạm vi Swarm quản lý. **Database revision S2, queue offsets và external secrets không tự revert**.

### 6.4. Phân biệt Rollback và rollback_config

`deploy.update_config.failure_action: rollback` yêu cầu Swarm rollback **khi update thất bại theo tiêu chí Swarm theo dõi**. `rollback_config` điều chỉnh **cách rollout về spec cũ**, không mô tả rollback SQL hoặc khôi phục volume. Nếu app trả 200 nhưng trả **kết quả nghiệp vụ sai**, Swarm có thể không nhận biết lỗi đó; cần external signals và cơ chế quyết định rollback.

### 6.5. Không giả định mọi node có dữ liệu cũ

Khi service rollback, scheduler có thể tạo task trên node khác. Nếu dữ liệu nằm trong **local Docker volume** của node cũ, task mới có thể thấy một volume cùng tên **nhưng khác bytes**. Việc quay về image D1 cộng với storage không đúng khiến sự cố nghiêm trọng hơn. Thiết kế volume drivers, placement, database replication và khả năng restore phải được kiểm tra độc lập.

## 7. Database migration là điểm thường chặn image rollback

Ứng dụng không chỉ đọc mã. Nó đọc một **hợp đồng dữ liệu** gồm table/column names, types, constraints, enum values, indexes, JSON shapes, stored procedures và cả các giả định nghiệp vụ. Image v1 có thể đang kỳ vọng schema S1, trong khi v2 đã migrate lên S2.

### 7.1. Những thay đổi có rủi ro cao

| Thay đổi ở v2 | V1 có thể gặp điều gì sau rollback? |
| --- | --- |
| Đổi tên/xóa cột mà v1 vẫn truy vấn | Query lỗi `column does not exist` hoặc trả giá trị thiếu |
| Chuyển kiểu `text` sang `jsonb`/`integer` | Parse hoặc query không tương thích |
| Đổi enum/status values | V1 không hiểu trạng thái mới, rẽ nhánh sai |
| Thêm `NOT NULL` hoặc unique constraint | V1 ghi thiếu trường và nhận lỗi insert/update |
| Đổi primary key/key encoding | V1 tra cứu sai hoặc không thể giải mã |
| Chuyển JSON từ `{"count": 7}` sang `{"metrics":{"count":7}}` | Decoder v1 từ chối/đọc sai |
| Normalize/split một bảng | Các query và joins cũ sai, data migration có thể mất thông tin |
| Encrypt lại dữ liệu với key mới | V1 không có decrypt code/key tương ứng |
| Thay default timezone/currency/unit | V1 vẫn chạy nhưng xử lý sai nghiệp vụ |
| Xóa index lớn/chỉnh query plans | V1 chạy nhưng latency vượt SLO |
| Backfill/cleanup rows không thể phục hồi | Không có reverse operation an toàn |

**Tính tương thích là hành vi, không chỉ cú pháp SQL.** Một v1 đọc được cột mới chưa chắc **đúng logic nghiệp vụ** khi v2 tạo enum mới hoặc gửi request theo protocol mới.

### 7.2. Bảng tương thích theo hướng chạy ngược

Định nghĩa `App(v)` là mã ứng dụng của phiên bản v, `Data(S)` là trạng thái data/schema S:

| Ứng dụng | Schema S1 | Schema S2 |
| --- | --- | --- |
| App v1 | **Được kiểm thử** trước release | **Phải kiểm thử** trước khi cho rollback |
| App v2 | **Nên hỗ trợ trong quá trình chuyển đổi** | Trạng thái mục tiêu sau migration |

Với rolling deployment, một số thời điểm **v1 và v2 chạy đồng thời** trên các replicas. Vì vậy S2 không chỉ phải “hợp v2”, mà còn cần **compatible với v1 trong rollback window** nếu muốn rollback image an toàn. Nếu S2 phá v1, image-only rollback **phải bị chặn**, trừ khi có kế hoạch data recovery/reconciliation riêng.

### 7.3. Ví dụ SQL phá tương thích

Ứng dụng v1 đọc:

```sql
SELECT id, full_name FROM customers WHERE id = 101;
```

Release v2 thực hiện ngay:

```sql
-- MINH HỌA PHÁ TƯƠNG THÍCH; KHÔNG chạy trên database thật.
ALTER TABLE customers RENAME COLUMN full_name TO display_name;
```

V1 quay lại nhưng vẫn query `full_name` → lỗi. Trên database thật, tùy DB engine và migration transaction semantics, câu lệnh có thể lock table, gây downtime hoặc phá workflow khác. Không dùng demo migration như một hướng dẫn thay đổi production schema.

### 7.4. Nguy hiểm của “down migration” tự động

Một migration lên có thể **không đảo ngược được** nếu đã:

- Gộp/loại bỏ thông tin từ nhiều trường.
- Thay thế dữ liệu bằng hash/encryption không giữ reverse key.
- Xóa rows/cột/objects mà bản cũ cần.
- Ghi dữ liệu mới sau migration, không có chỗ thể hiện khi về schema cũ.
- Thay đổi external state hoặc phát events.

Ngay cả khi có file `down.sql`, việc chạy nó có thể xóa dữ liệu mới hoặc lock table. **Không tự động chạy down migration sau rollback image** nếu chưa được kiểm thử với dữ liệu đại diện, có snapshot/PITR và kế hoạch reconciliation.

### 7.5. Schema migration không đồng nghĩa image build

Đừng đặt mọi thay đổi schema trong Dockerfile `RUN` rồi kỳ vọng rollback image làm database trở lại. `RUN` chạy **lúc build** và không nên được dùng để tác động trực tiếp production database; migrations được quản lý như **release step riêng** với identity, permissions, version/checkpoint, idempotency và rollback/forward-fix plan.

## 8. Expand–migrate–contract: thiết kế để image rollback có cơ hội thành công

Thay vì đổi schema phá tương thích trong cùng thời điểm deploy, dùng tiến trình **nhiều release** có cửa sổ mà v1/v2 cùng chạy được.

```mermaid
flowchart LR
    S1["S1: chỉ full_name"] --> EXP["Expand S1+: thêm display_name nullable"]
    EXP --> CODE["App bridge đọc cả hai<br/>dual-write hoặc fallback"]
    CODE --> BACK["Backfill + verify"]
    BACK --> SWITCH["New app đọc display_name<br/>vẫn hỗ trợ fallback"]
    SWITCH --> GATE{"Rollback window đóng?<br/>Old writers đã hết?"}
    GATE -->|Chưa| CODE
    GATE -->|Có| CONTRACT["Contract: ngừng full_name<br/>drop sau approval"]
```

### 8.1. Giai đoạn A — Expand

Thêm cấu trúc mới **không xóa cấu trúc cũ**:

```sql
-- PostgreSQL ví dụ, chỉ minh họa syntax.
ALTER TABLE customers
ADD COLUMN display_name TEXT;
```

V1 tiếp tục đọc `full_name`; code mới có thể đọc/ghi `display_name` nếu có fallback. Tác động tới lock, disk, index và migration duration vẫn cần đánh giá theo DB/version/table size.

### 8.2. Giai đoạn B — Chạy code tương thích cả hai

- Một **bridge release** có thể đọc cột cũ khi mới chưa có giá trị, sau đó dùng dữ liệu mới.
- Khi ghi, có thể **dual-write** vào cả hai trường; cần xử lý transaction/error, tránh lệch hoặc mất event.
- Backfill dữ liệu cũ theo batches được quản lý; **đo số bản ghi chưa chuyển** và consistency checks.
- Nếu v1 còn chạy trong rollout, v1 có thể tiếp tục chỉ ghi trường cũ. Code mới phải xử lý trường hợp này.

### 8.3. Giai đoạn C — Chuyển luồng đọc

Khi kiểm chứng dữ liệu mới đã đầy đủ, chuyển reads sang `display_name` với feature flag/config. Trong **rollback window**, giữ cột cũ và đường fallback/dual write, chưa xóa. Khi v2 lỗi, có thể quay lại bridge/v1 image mà **không restore DB** nếu compatibility tests chứng minh an toàn.

### 8.4. Giai đoạn D — Contract sau khi hết nhu cầu rollback

Chỉ drop `full_name` khi:

1. Mọi app/worker/consumer versions cũ không còn yêu cầu nó.
2. Rollback policy đã chuyển sang **forward-fix hoặc restore** nếu phải quay xa.
3. Backfill và consistency checks đạt.
4. Có backup/PITR verified và change approval.
5. Downstream analytics, reporting, ETL, CDC consumers đã được cập nhật.

**Không gửi schema contraction cùng release image đầu tiên** rồi giả định có thể quay về trong vài phút.

### 8.5. Tương thích hai chiều không phải luôn có

Một số thay đổi không thể giữ hai phiên bản xử lý chung state an toàn: business rules mới, loại dữ liệu hoàn toàn mới, protocol breaking change, encryption key retirement hoặc migration có mất thông tin. Khi đó cần **tuyên bố release không rollback-image-only được**, dùng maintenance window, blue/green với data separation, data snapshots và recovery decision rõ.

## 9. Backup, snapshot, PITR và chi phí mất dữ liệu

Rollback image và restore database giải quyết **hai vấn đề khác nhau**:

- **Rollback image:** chọn mã/behaviour đã biết; **không tự quay dữ liệu**.
- **Snapshot/backup restore:** quay data về một thời điểm; có thể làm mất mọi thay đổi sau đó.
- **Point-in-time recovery (PITR):** có thể phục hồi tới thời điểm được hỗ trợ bởi backup + WAL/binlog/journal theo database, **không tự reconcile với các side effects ngoài DB**.
- **Forward-fix:** phát hành code/migration mới để đọc/khắc phục state hiện tại, cố giữ dữ liệu đã ghi sau release.
- **Failover:** chuyển traffic/workload qua instance/region khác; consistency phụ thuộc replication.

### 9.1. RPO/RTO khác nhau

**RPO (Recovery Point Objective):** lượng dữ liệu chấp nhận mất, đo bằng độ lùi giữa trạng thái phục hồi và thời điểm sự cố. **RTO (Recovery Time Objective):** thời gian mong muốn để đưa dịch vụ về mức phục vụ chấp nhận được.

Ví dụ minh họa:

```text
Snapshot:      09:10
Release v2:    09:15
Sự cố:         09:30
Restore:       09:10

Data gap cần reconciliation: ~20 phút
Ứng dụng có thể online lại sau 5 phút,
nhưng đã mất/reconcile data ra sao là câu hỏi riêng.
```

Đừng tự nhận RPO=0 chỉ vì có backup mỗi ngày hoặc database replication. Replication đồng bộ sai lệch/ghi nhầm vẫn có thể nhân bản **lỗi logic/xóa dữ liệu**; cần snapshots/PITR và restore testing.

### 9.2. Không backup một DB đang ghi bằng `cp` mù quáng

Copy filesystem của database đang chạy từ named volume có thể tạo backup **không nhất quán**, nhất là khi nhiều files/WAL/checkpoints đang thay đổi. Với PostgreSQL, MySQL, MongoDB... phải dùng công cụ backup/snapshot protocol được DB hỗ trợ, quiesce/transactional consistency/PITR phù hợp. **Không áp dụng lệnh `tar -czf /var/lib/docker/volumes/...` như hướng dẫn backup production database**.

### 9.3. Restore lên môi trường cách ly trước khi quyết định

Nếu dữ liệu đã lên S2 mà v1 không đọc được:

1. Giữ nguyên bản copy hiện tại S2 và thu evidence.
2. Chuẩn bị **bản restore clone vào volume/DB instance mới**, không ghi đè S2 trước khi phê duyệt.
3. Xác minh checksums/logs, schema S1, dữ liệu nghiệp vụ và khả năng v1 chạy được.
4. Xác định **transactions/events từ snapshot tới hiện tại** và cách replay/reconcile mà không double charge/double send.
5. Sau khi có quyết định RPO/RTO, mới chuyển traffic/cutover theo change plan.

Một snapshot kiểm thử được restore **chưa phải production recovery** nếu chưa xử lý identity, privacy/PII, DNS/ports, account access và integration side effects.

### 9.4. Backup cần test định kỳ

Retention, encryption, access control, restore speed, offsite copies, checksum/integrity, PITR checkpoints và simulation phải được kiểm thử. Một job backup “success” trong CI/logs không chứng minh backup có thể **khôi phục và thỏa business invariants**.

## 10. Rollback cấu hình, secrets và hạ tầng không tự đi cùng image

Application image là một đầu vào, nhưng những giá trị **được injection tại runtime** có thể thay đổi độc lập:

| Loại cấu hình | V2 đã thay gì? | V1 quay lại có thể hỏng ra sao? |
| --- | --- | --- |
| Environment variables | `API_MODE=v2` hoặc rename `DB_URL` | V1 bỏ qua hoặc không parse được giá trị mới |
| Compose/Stack YAML | Đổi command, port, network, healthcheck | V1 chạy nhưng lắng nghe sai port/không healthy |
| Config file trên bind mount | Format YAML/JSON mới | V1 parse lỗi hoặc dùng defaults nguy hiểm |
| Secrets | Rotate username/password/token | V1 dùng client/algorithm cũ không xác thực được |
| JWT signing key | Phát tokens với key/algorithm mới | V1 không verify được sessions còn sống |
| Encryption keys | Dữ liệu mới mã hóa với key K2 | V1 chỉ biết K1, không decrypt được |
| TLS cert/CA bundle | Đổi trust anchors | V1 từ chối peer cert hoặc hết hạn |
| External endpoint | API v2 yêu cầu protocol/headers mới | V1 gửi request không tương thích |
| Network/security policy | Chuyển port, network, ACL | Container Up nhưng traffic bị chặn |
| Feature flags | Bật schema/events mới theo tenant | V1 không hiểu state đã được tạo |

### 10.1. Không “khôi phục secret cũ” để chữa nhanh mà bỏ security

Nếu secret bị rotate do lộ hoặc thu hồi, quay image v1 có thể không dùng được. **Không khôi phục key đã bị revoke** chỉ để tương thích. Thay vào đó:

- Đánh giá ứng dụng v1 có hỗ trợ keyset mới không.
- Thiết kế **dual verification/key rotation window** khi chính sách cho phép, thay vì thay khóa đồng loạt không có bridge.
- Phát hành một **compatibility hotfix** (v1.1) có thể đọc/verify key mới nhưng giữ logic cũ.
- Nếu rollback image hoàn toàn không thể, **roll forward** với bản sửa thích hợp và đóng lỗ hổng.

Hãy ghi **secret reference/version ID** trong release record, **không ghi plaintext**. Bản ghi này giúp tái hiện config compatibility nhưng không làm rò token.

### 10.2. Quản lý cấu hình theo phiên bản

Một release record nên ràng buộc:

```text
app:
  image: digest D1
  config_spec: git commit C1
  env_schema: schema E1
  secret_references: K1 + K2 overlap (if approved)
  database_schema: S1 or compatible S2
  external_api_contract: A1
  feature_flags: snapshot/revision F1
```

Mẫu là sơ đồ, không phải file triển khai thật. **Đừng tự động quay mọi giá trị về C1/K1 nếu các giá trị đã thay vì bảo mật hoặc hạ tầng**. Cần ma trận: giá trị nào có thể quay, giá trị nào phải giữ mới và phiên bản app nào tương thích.

### 10.3. ConfigMap/Secret ngoài Docker cũng cần xét

Nếu ứng dụng deploy trên một nền tảng orchestration khác, config/secret refs có thể được reload hay immutable theo semantics riêng. Với Docker Compose/Swarm, một container có thể cần **recreate** để nhận env changes; Swarm configs/secrets object có lifecycle/cấp quyền riêng. **Không giả định chỉnh file/env trên host sẽ lập tức thay các biến môi trường của process đang chạy**.

### 10.4. Nếu network thay đổi cùng lúc release

Một image cũ có thể lắng nghe `8080`, còn Compose v2 publish `8443` hoặc đổi healthcheck path. Quay image D1 nhưng vẫn giữ port/ingress v2 làm healthcheck fail. Kiểm tra **service contract với load balancer, reverse proxy, DNS, firewall, network aliases và published ports**, không chỉ tags.

## 11. Message queues, external APIs và side effects không thể undo bằng image

Ứng dụng v2 có thể đã làm:

- Gửi payment request, email, SMS hoặc webhook cho đối tác.
- Acknowledge messages trong queue hoặc commit stream offsets.
- Ghi object vào S3-compatible storage hoặc CDN.
- Gửi event theo schema v2 mà v1 consumer không hiểu.
- Chạy scheduled job, batch ETL hoặc cleanup làm thay dữ liệu lâu dài.
- Đổi idempotency keys hoặc cách sinh business identifiers.

Khi v1 được khởi động lại, **những tác động này không tự đảo ngược**. Nếu v1 đọc offset mới hoặc retry một yêu cầu chưa có idempotency, có thể gây **xử lý trùng, mất event hoặc sai giao dịch**.

### 11.1. Event schema compatibility

| Thay đổi event payload ở v2 | Nguy cơ khi rollback consumer/producers |
| --- | --- |
| Thêm trường optional, consumer bỏ qua unknown fields | Có thể tương thích nếu schema/policy cho phép |
| Đổi tên/xóa trường bắt buộc | Consumer v1 parse lỗi |
| Thay numeric type/string/enum | Consumer v1 xử lý sai hoặc dead-letter |
| Thay meaning của `order.status` | Có thể xảy ra lỗi nghiệp vụ dù parse thành công |
| Thay format idempotency key | Xử lý trùng trên replay/retry |
| Chuyển event topic/partitioning key | Consumers cũ có thể không nhận đúng thứ tự/scope |

### 11.2. Mẫu transactional outbox và idempotency

**Transactional outbox** ghi business state + event intent trong cùng transaction của DB (khi DB hỗ trợ), worker gửi event sau. **Idempotent consumer** dùng event/request ID để tránh side effect lặp khi retry/replay. Những cơ chế này **không tạo rollback tự động**, nhưng giúp điều tra/reconcile khi phải quay trạng thái hoặc tái phát events sau một sự cố.

### 11.3. Chặn writes là quyết định nghiệp vụ

Khi release lỗi liên quan dữ liệu, có thể cần tạm dừng **writes/queue consumers/schedulers** để không làm tình trạng xấu thêm. Nhưng "chặn toàn bộ writes" có thể ảnh hưởng khách hàng hoặc làm queue backlog tăng; cần SRE/product/DB owner quyết định theo SLA/RPO, có cách drain và tiếp tục an toàn.

### 11.4. Không phát lại event một cách mù quáng

Restore snapshot S1 rồi replay events từ sau snapshot có thể cần kiểm tra:

1. Event log còn đủ retention và thứ tự phù hợp không?
2. Các event có idempotency keys và delivery semantics nào?
3. Side effects đã xảy ra với bên thứ ba chưa?
4. Có sự thay đổi business rules giữa v1/v2 khiến replay cho kết quả khác không?
5. Nếu events đã redacted/deleted theo privacy policy, có được phép dùng lại không?

Không thiết kế "replay mọi message để cứu data" mà thiếu kiểm soát **double charge/double notify**.

## 12. Quyết định rollback, roll forward, restore hay cô lập

Lựa chọn phải dựa trên **state compatibility và độ nghiêm trọng**, không chỉ “deploy gần đây nhất có lỗi”. Một flow đơn giản:

```mermaid
flowchart TD
    INCIDENT["Release v2 gây lỗi"] --> TRIAGE["Đo impact, giữ evidence<br/>xác định D2/C2/S2"]
    TRIAGE --> RISK{"Security compromise<br/>hoặc data corruption?"}
    RISK -->|Có| ISOLATE["Cô lập/freeze writes nếu cần<br/>điều tra integrity, revoke credentials"]
    RISK -->|Không| COMPAT{"App v1 + current data S2/config C2<br/>đã test an toàn?"}
    COMPAT -->|Có| ROLLBACK["Rollback image v1<br/>với config refs tương thích"]
    COMPAT -->|Không| SAFE{"Có forward-fix nhanh<br/>không mất dữ liệu?"}
    SAFE -->|Có| FORWARD["Roll forward bằng patch<br/>có canary/gates"]
    SAFE -->|Không| RECOVER["Backup/PITR/clone để evaluate<br/>reconcile side effects và RPO"]
    ISOLATE --> RECOVER
    ROLLBACK --> VERIFY["External probes + data invariants<br/>reconcile + audit"]
    FORWARD --> VERIFY
    RECOVER --> VERIFY
```

### 12.1. Ma trận quyết định

| Trạng thái sau v2 | Hướng thường hợp lý | Tại sao |
| --- | --- | --- |
| V2 có bug, không đổi schema/data/config | Image rollback D1 | Ít thay đổi và ít biến số |
| V2 thêm cột optional, v1 tương thích S2 đã test | Rollback D1 với state hiện có | Không cần restore data |
| V2 đổi schema S2 phá v1, dữ liệu mới quan trọng | Roll forward/compatibility fix | Giữ dữ liệu mới, không dùng v1 không tương thích |
| V2 làm hỏng dữ liệu nghiêm trọng | Cô lập/freeze, forensic, restore/PITR/reconcile | Chỉ quay app code không sửa data đã hỏng |
| V2 rotate secret vì credential cũ bị lộ | Roll forward với keyset mới hoặc bridge | Không khôi phục credential bị revoke |
| V2 gửi external side effects | Reconcile/compensating actions, idempotency | Restore image/DB không undo bên thứ ba |
| V2 thay Compose/ingress config | Rollback config có kiểm tra tương thích | Image D1 đơn lẻ chưa sửa network/contracts |
| Registry image D1 bị xóa/thu hồi | Chọn artifact được phép hoặc rebuild verified | Không hạ security policy chỉ vì tag cũ |
| V2 đã thực hiện destructive migration | Điều tra restore/forward-fix; rollback image có thể bị chặn | Down migration có thể mất dữ liệu |

### 12.2. Khi nào cần “stop the line”?

Nếu app đã ghi dữ liệu sai hoặc có nguy cơ tạo giao dịch tài chính trùng, có thể phải:

- Tắt feature flag gây lỗi hoặc vô hiệu hóa **một luồng ghi cụ thể**.
- Tạm dừng queue consumer/worker job gây sai state.
- Chuyển read-only mode hoặc failover sang bản ổn định.
- Cô lập endpoint deployment có bug để ngăn tiếp tục phát sinh dữ liệu sai.

Thao tác nào cũng có trade-off; phải có runbook, owner và impact assessment. **Không tự dừng DB hoặc xóa volumes** vì thấy có incident.

### 12.3. Rollback window là một cam kết kỹ thuật

Một tổ chức có thể định nghĩa:

```text
Window A: vừa deploy v2, schema S2 còn tương thích v1
          -> rollback D1 được phép trong X phút/giờ theo SLO

Window B: đã chuyển readers/writers sang dữ liệu mới
          -> rollback D1 chỉ khi compatibility test pass

Window C: đã drop schema cũ/rotate key bắt buộc
          -> D1 bị BLOCK, cần forward-fix hoặc data recovery
```

Giá trị X **không nên bịa theo mặc định**; chọn theo retention, traffic, data conversion, business impact, release architecture và thời gian thực tế có thể hoàn tác. Mốc đóng cửa sổ rollback phải được **ghi nhận và truyền thông**, không để operator thấy tag cũ rồi tự dùng.

## 13. Thiết kế triển khai để có thể quay lui mà không phá state

Rollback tốt nhất thường được **thiết kế trước release**, không phải tìm ra khi incident đã xảy ra.

### 13.1. Release manifest là hợp đồng phục hồi

Ghi ít nhất:

| Trường | Vì sao cần? |
| --- | --- |
| Source repo + full commit SHA | Biết mã nào đã được review |
| Build run/builder identity | Truy vết artifact và supply-chain trust |
| Registry image digest + platform | Tránh tag thay đổi hoặc pull sai architecture |
| Docker Compose/Stack/CLI spec revision | Khôi phục đúng env, volumes, ports, security limits |
| Secret **reference** và rotation policy | Không hạ bảo mật khi chọn image cũ |
| DB schema/migration revision | Xác nhận v1 còn đọc/ghi được S2 không |
| Config schema/feature flags | Tránh code cũ chạy với flags mới |
| Async event/consumer protocol version | Biết consumers/producers tương thích |
| Backup/PITR checkpoint được verify | Đường data recovery nếu image rollback bị chặn |
| Rollback eligibility, owner, expiry | Ai được phép thực hiện và khi nào không còn an toàn |

Nếu image D1 đã bị xóa hoặc keyset K1 bị revoked, manifest phải nêu **rollback blocked** và chọn forward-fix/alternative artifact được duyệt.

### 13.2. Pre-deploy compatibility gate

Trong CI/CD, test không chỉ `v2 + S2`:

| Test | Mục đích |
| --- | --- |
| v1 + S1 (baseline) | Đảm bảo v1 trên trạng thái trước migration |
| v2 + S1 | V2 có thể khởi động trước khi migration hoàn tất |
| v1 + S2 | **Rollback image-only có khả dụng không?** |
| v2 + S2 | Phục vụ sau migration |
| v1/v2 đồng thời + S2 | Rolling deployment, dual writers, compatibility |
| Rollback config/secrets | V1 có hiểu config hiện tại hoặc keyset mới không? |
| Replay/consumer mixed versions | Event fields/offset/idempotency có tương thích không? |
| Restore rehearsal | PITR/backup có khôi phục business invariants không? |

Các phép test chỉ chạy trên **data copies đã ẩn danh/được phép**, không tùy tiện copy production PII ra CI public runner. Tests xanh cũng không đảm bảo mọi data edge case production đã được bao phủ; cần canary/monitoring.

### 13.3. Progressive delivery: canary và blue/green

- **Canary:** đưa một phần nhỏ traffic sang D2; theo dõi error rate, latency, business metrics và data anomalies. Nếu rollback, vẫn phải đảm bảo D1 đọc/ghi được state do canary tạo.
- **Blue/green:** duy trì hai nhóm runtime phiên bản khác nhau; switch traffic khi v2 đạt readiness. Nếu hai nhóm **dùng chung DB** đã bị migrate phá v1, blue/green **không tự chữa compatibility**.
- **Feature flags:** tách deployment code khỏi activation feature, giảm nhu cầu rollback image; nhưng flags là **config state** phải version/monitor.
- **Shadow traffic:** có thể kiểm tra read logic, nhưng không gửi side effects như charge/email trong shadow nếu không có sandbox/dry-run an toàn.

### 13.4. Graceful deployment và session safety

Khi thay container:

1. Ngừng nhận requests mới qua traffic drain/readiness.
2. Chờ in-flight requests theo deadline/timeout.
3. Ngăn/ack queue jobs an toàn, ghi checkpoints/offsets đúng semantics.
4. Thực hiện migration riêng, với kiểm soát concurrency/locks.
5. Bắt đầu image mới và chờ readiness **có kiểm tra data contract**.
6. Chuyển traffic theo SLO; nếu thất bại, chọn decision matrix chứ không blind restart.

**V1 chạy lại với dữ liệu sai** có thể nguy hiểm hơn vài giây downtime. Với nghiệp vụ tài chính, thanh toán và dữ liệu cá nhân, tránh dùng “HTTP 200” làm điều kiện duy nhất để cho traffic quay lại.

## 14. Runbook rollback production: quan sát, quyết định, thực hiện, xác minh

Các bước sau là **quy trình có chủ sở hữu**, không phải script chạy tự động trên mọi Docker host.

### 14.1. P0 — Phân loại sự cố và giữ bằng chứng

- Xác định release D2/C2/S2 vừa có mặt ở những instances/nodes nào.
- Ghi timestamp, error/latency, queue backlogs, data write failures và customer impact.
- Lưu image digests, CI build/provenance, migrations log, Docker/Compose/Swarm config revision.
- Xác định có security incident hoặc data corruption không; nếu có, kích hoạt IR/data team thay vì chỉ rollback image.
- Chốt owner và change approval, phương án rollback traffic và cách liên lạc.

### 14.2. P1 — Freeze gây hại khi cần, tránh phá state

Nếu lỗi tạo dữ liệu sai, xem xét tắt feature flag hoặc chặn luồng ghi cụ thể theo policy. Không tự xóa containers/volumes/DB tables và không chạy down migration. Có thể tách traffic khỏi v2 qua load balancer nếu có healthy instances khác.

### 14.3. P2 — Xác minh rollback preconditions

| Câu hỏi | PASS khi |
| --- | --- |
| Artifact D1 có ở registry/được ký tin cậy? | Pull/verify được đúng digest/platform |
| D1 tương thích current schema S2? | Compatibility test/contract đạt |
| Config C1/C2 có schema được D1 hỗ trợ? | Validated config và feature flags |
| Secrets/keyset còn được cho phép? | No revoked key reintroduction |
| Volumes/storage có giữ đúng state? | Mount identity/driver/data location rõ |
| Queue consumers/events không gây double-write? | Idempotency/drain/replay plan rõ |
| External side effects v2 đã tạo? | Có reconciliation/compensation plan |
| Metrics/probe có phân biệt runtime vs business không? | Có external monitoring và data checks |
| Có rollback owner và rollback window? | Approval và scope rõ |

Nếu **một điều kiện bắt buộc fail**, chuyển sang forward-fix/data recovery. Không bỏ qua để đạt thời gian rollback mong muốn trên giấy.

### 14.4. P3 — Quyết định nhánh thực thi

**Nhánh A: image-only rollback hợp lệ.** Chọn D1 và runtime config tương thích, giữ current data, chạy traffic canary/readiness, quan sát business metrics, rồi mở rộng. Nếu một node fail hoặc migrations bất ngờ, ngừng roll back tiếp.

**Nhánh B: dữ liệu/config đã phá tương thích.** Ưu tiên **forward-fix**/bridge release có thể xử lý current state, hoặc prepare clone restore/PITR. Đánh giá data loss, side effects, RPO/RTO và approval trước cutover.

**Nhánh C: dữ liệu bị hỏng hoặc an ninh bị compromise.** Cô lập, bảo toàn evidence, rotate credentials nếu cần, quyết định khôi phục từ verified backup và cách reconciliation; không tự gắn volume nghi ngờ vào image cũ rồi cho nhận writes.

### 14.5. P4 — Xác minh sau khi thay runtime

- `Config.Image`/manifest digest của running container/service có đúng D1 không?
- Process/health/readiness ổn định qua khoảng monitor có ý nghĩa?
- Schema/feature flags/secret references có tương thích và **không downgrade security**?
- DB reads/writes, constraints, transaction counts và business invariants có đạt?
- Queue offsets/backlogs, duplicate sends/notifications, scheduler jobs có bình thường?
- Error/latency/SLO đo từ **client bên ngoài** có phục hồi?
- Có dữ liệu mới trong khoảng release bị ảnh hưởng cần reconciliation không?
- Có artifact/cache/volumes/backup nào cần giữ để root-cause và postmortem?

### 14.6. P5 — Post-incident

Viết timeline D1→D2→S2→decision→recovery, phân loại nguyên nhân là **code/config/data/infra/integrations**, gắn owner/action item và bổ sung **rollback compatibility tests** vào CI. Đừng chỉ ghi “rollback thành công” khi v1 trả 200 mà data errors/queue duplicates còn tồn tại.

## 15. Bài tập đọc release manifest trước khi làm lab

Xét ba lựa chọn:

```text
Candidate A
  image v1 D1; schema S1; config C1
  current data S2; D1 chưa test đọc S2

Candidate B
  image bridge D1.1; schema S1/S2; config C2
  current data S2; compatibility tests đã pass

Candidate C
  image v2 D2; hotfix D2.1; schema S2; config C2
  current data S2; v2.1 fix lỗi nhưng chưa smoke test
```

Nếu cần phục hồi nhanh mà không mất records mới, **Candidate A chưa đạt rollback gate**. Candidate B có đường rollback tương thích tốt hơn nếu tests đáng tin và secrets/security vẫn đúng. Candidate C có thể là **roll forward** phù hợp nếu qua smoke/canary và review. **Không có đáp án chung cho mọi tổ chức**: cần impact, SLA, RPO/RTO, security và mức tin cậy tests.

## 16. Chuẩn bị lab: hai image, một volume dữ liệu và schema S1/S2

Lab tái hiện **image-only rollback không thể đọc current schema** mà không cần Postgres/MySQL thật. Ta dùng Python standard library để lưu một file JSON trong Docker named volume, cho v1 chỉ hiểu schema 1, còn v2 hiểu cả schema 1/2 và có endpoint chủ động chuyển lên schema 2.

**Không sử dụng app này trong production.** Server không có authentication/TLS, chưa quản lý concurrency nhiều processes, không có database transaction/PITR thật và image tag chưa pin digest. Chúng được chọn để **chỉ dạy hành vi rollback**, không phải pattern app/DB production.

### 16.1. Điều kiện

- Docker Engine đã chạy Linux containers trên **máy/VM lab riêng**, có quyền tạo image, container và named volume.
- Có Docker Buildx hoặc `docker build` với BuildKit, có thể tải `python:3.13-alpine` và `alpine:3.23`.
- Shell host hỗ trợ Bash/POSIX commands và `curl`; Docker Desktop Windows có thể dùng WSL shell, nhưng Docker context, bind/listen address và shell quoting có thể khác.
- TCP loopback ports **18097** và **18098** chưa bị dùng; không gắn container vào mạng public.
- Không tồn tại resources **do người khác tạo** có tên `dr007-demo`, `dr007-clone`, volumes `dr007-data-live`, `dr007-pre-v2`, `dr007-restore-s1` hoặc image tags `dr007-app:v1/v2`.

**Trước mọi lệnh tạo**, chỉ kiểm tra:

```bash
docker context show
docker version
docker buildx version

# "not found" là mong đợi khi tên lab chưa tồn tại.
docker container inspect dr007-demo
docker container inspect dr007-clone
docker volume inspect dr007-data-live
docker volume inspect dr007-pre-v2
docker volume inspect dr007-restore-s1
docker image inspect dr007-app:v1
docker image inspect dr007-app:v2
```

Nếu một resource tên lab đã tồn tại, **không xóa/overwrite** nó để làm ví dụ. Chọn tên lab khác và sửa nhất quán tất cả lệnh, hoặc dừng thí nghiệm.

### 16.2. Cấu trúc thư mục nguồn

```text
dr007-image-rollback-lab/
├── Dockerfile
├── .dockerignore
└── app.py
```

```bash
# Bash/POSIX; tạo trong workspace lab riêng, không phải thư mục app thật:
mkdir -p dr007-image-rollback-lab
cd dr007-image-rollback-lab
pwd
```

### 16.3. File `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ARG APP_VERSION=v1
ENV APP_VERSION=$APP_VERSION
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY app.py /app/app.py
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Ở đây `APP_VERSION` chỉ là **nhãn công khai `v1`/`v2`**, không phải token. Không dùng `ARG` để truyền secrets trên pipeline thực. Image chạy dưới user mặc định để đơn giản hóa permissions của volume lab; production nên thiết kế non-root UID, ownership, immutable digest, limits, TLS/auth và threat model phù hợp.

### 16.4. File `.dockerignore`

```dockerignore
.git
.env
*.pem
*.key
__pycache__
backups
*.log
```

Không để credentials thật trong build context. Ứng dụng lab chỉ copy `app.py` nên không cần `COPY . .`.

## 17. Lab 1 — Viết API mô phỏng hợp đồng dữ liệu và build image v1/v2

Tạo file `app.py` với nội dung sau:

```python
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


VERSION = os.environ.get("APP_VERSION", "v1")
DATA_FILE = Path("/data/state.json")
STARTED_AT = time.time()
INSTANCE_ID = uuid.uuid4().hex
LOCK = threading.Lock()


def load_state():
    if not DATA_FILE.exists():
        return 1, 0

    obj = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("state must be an object")

    schema = obj.get("schema")
    if VERSION == "v1" and schema != 1:
        raise ValueError("v1 cannot read schema 2")

    if schema == 1:
        count = obj.get("count")
    elif schema == 2:
        metrics = obj.get("metrics")
        count = metrics.get("count") if isinstance(metrics, dict) else None
    else:
        raise ValueError("unsupported schema")

    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("invalid count")
    return schema, count


def save_state(schema, count):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if schema == 1:
        payload = {"schema": 1, "count": count}
    elif schema == 2:
        payload = {"schema": 2, "metrics": {"count": count}}
    else:
        raise ValueError("unsupported schema")

    temp = DATA_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    os.replace(temp, DATA_FILE)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = (json.dumps(payload, sort_keys=True) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/healthz", "/state"):
            self.reply(404, {"error": "not found"})
            return
        try:
            with LOCK:
                schema, count = load_state()
        except (ValueError, OSError) as exc:
            status = 503 if self.path == "/healthz" else 409
            self.reply(status, {"version": VERSION, "error": str(exc)})
            return

        if self.path == "/healthz":
            self.reply(200, {"ok": True, "version": VERSION})
        else:
            self.reply(200, {
                "version": VERSION,
                "instance_id": INSTANCE_ID,
                "started_at": STARTED_AT,
                "schema": schema,
                "count": count,
            })

    def do_POST(self):
        if self.path not in ("/increment", "/upgrade"):
            self.reply(404, {"error": "not found"})
            return
        if self.path == "/upgrade" and VERSION != "v2":
            self.reply(405, {"error": "upgrade only supported in v2"})
            return

        try:
            with LOCK:
                schema, count = load_state()
                if self.path == "/increment":
                    count += 1
                else:
                    # Explicit one-way data migration from S1 to S2.
                    schema = 2
                save_state(schema, count)
        except (ValueError, OSError) as exc:
            self.reply(409, {"version": VERSION, "error": str(exc)})
            return

        self.reply(200, {
            "version": VERSION, "schema": schema, "count": count
        })

    def log_message(self, format, *args):
        # Không in một log line cho từng request demo.
        pass


if __name__ == "__main__":
    print("app_version=" + VERSION + " instance_id=" + INSTANCE_ID, flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

**Hợp đồng cố ý không tương thích:**

- Image **v1** hiểu duy nhất `{"schema":1,"count":N}`.
- Image **v2** đọc được cả S1 và S2, nhưng endpoint `POST /upgrade` có thể ghi `{"schema":2,"metrics":{"count":N}}`.
- Khi S2 đã xuất hiện, v1 trả lỗi **HTTP 503** tại `/healthz` hoặc **409** tại `/state`, thay vì âm thầm sửa dữ liệu.
- `POST /increment` ghi vào **schema hiện tại** và tăng count. Chỉ endpoint `/upgrade` tạo thay đổi schema.
- `INSTANCE_ID` cho biết app process đã được restart/recreate sau rollback.

**Đây là ví dụ đơn giản có atomic file replacement**, không phải database transaction/storage engine production. Crash consistency, fsync, concurrent writers cross-container và data replication không được giải quyết; vì thế các lệnh lab sẽ **không** cho hai containers ghi cùng volume đồng thời.

### 17.1. Build hai image từ cùng một source

```bash
docker buildx build --progress=plain --load \
  --build-arg APP_VERSION=v1 \
  --tag dr007-app:v1 .

docker buildx build --progress=plain --load \
  --build-arg APP_VERSION=v2 \
  --tag dr007-app:v2 .
```

Kỳ vọng cả hai images dùng cùng script nhưng biến build `APP_VERSION` khác nhau; build outputs có thể khác. Hai tags này **chỉ là local lab tags**, không phải release digests bảo đảm bất biến.

### 17.2. Kiểm tra identity và sự khác nhau

```bash
docker image inspect dr007-app:v1 \
  --format 'id={{.Id}} env={{json .Config.Env}}'
docker image inspect dr007-app:v2 \
  --format 'id={{.Id}} env={{json .Config.Env}}'
```

Kỳ vọng có `APP_VERSION=v1` và `APP_VERSION=v2` tương ứng. Lệnh `docker image inspect` chỉ kiểm tra artifact metadata, chưa nói gì về **volume data hoặc trạng thái ứng dụng**.

## 18. Lab 2 — Chạy v1, tạo dữ liệu schema S1

**Chỉ tiếp tục trên Engine riêng**, không có container/volume tên trùng và image lab đã build. Nếu các lệnh `docker volume inspect` ở preflight thấy tên đã dùng, dừng và chọn tên khác thay vì ghi đè.

### 18.1. Tạo volume cho dữ liệu sống

```bash
docker volume create dr007-data-live
docker volume inspect dr007-data-live
```

Lệnh tạo volume **không tự tạo backup**. Named volume giữ file qua vòng đời container khi không bị xóa; nó vẫn nằm trên storage của daemon host. Nếu host/disk mất và không có backup khác, volume cũng có thể mất.

### 18.2. Chạy v1 trên loopback host

```bash
docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v1

docker ps --filter name=dr007-demo
```

Ứng dụng lab được bind host `127.0.0.1:18097`, tránh mở trực tiếp ra public network; điều đó **không thay TLS/auth** nếu chạy trên hạ tầng không tin cậy. Trên Docker Desktop, loopback binding liên quan backend forwarding; hãy xác minh bằng `docker port dr007-demo`.

### 18.3. Đợi HTTP sẵn sàng và đọc state

```bash
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done

curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Kỳ vọng trước khi có ghi:

```json
{
  "version": "v1",
  "instance_id": "a-unique-lab-value",
  "started_at": 1796000000.0,
  "schema": 1,
  "count": 0
}
```

`instance_id`/`started_at` là dữ liệu mẫu; kết quả thực thay đổi. `/state` chỉ đọc; file `state.json` sẽ được tạo khi ghi counter.

### 18.4. Ghi hai lần trên v1

```bash
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Kỳ vọng `count=2` và `schema=1`, ví dụ dữ liệu persistent:

```json
{
  "schema": 1,
  "count": 2
}
```

### 18.5. Ghi mốc runtime/image

```bash
docker container inspect dr007-demo \
  --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}}'

docker volume inspect dr007-data-live
```

**Mốc cần nhớ:** running image v1, data S1/count 2, container ID hiện tại, volume `dr007-data-live`. Lúc này rollback v1 chưa xảy ra; bạn mới chỉ tạo baseline.

## 19. Lab 3 — Tạo bản sao state S1 khi ứng dụng đã dừng

Ta cần một **bản sao trước khi migration** để chứng minh restore có thể đưa app cũ trở lại, nhưng **không được ghi đè volume dữ liệu sống**. Lab dùng container helper Alpine sao chép **một file JSON nhỏ khi ứng dụng đã stop**. Đây **không phải backup/PITR production**, và hai volumes trên cùng Docker host không phải phương án chống disk/host failure.

### 19.1. Dừng app trước khi copy

```bash
# Chỉ dừng đúng container của lab:
docker stop dr007-demo
docker ps -a --filter name=dr007-demo
```

Khi app ngừng, không có writer của **chính app lab** đang thay `state.json`. Với DB thật, cần engine-native consistent backup/quiesce; stop container trên production chỉ để copy thư mục thô không phải phương án chuẩn.

### 19.2. Tạo volume snapshot logic

```bash
# Chỉ khi tên dr007-pre-v2 chưa tồn tại từ một job khác.
docker volume create dr007-pre-v2

docker run --rm \
  --mount type=volume,source=dr007-data-live,target=/from,readonly \
  --mount type=volume,source=dr007-pre-v2,target=/to \
  alpine:3.23 \
  sh -eu -c 'test -f /from/state.json; test ! -e /to/state.json; cp -a /from/. /to/'
```

Nguồn mount `readonly`; destination là **volume mới của lab**. Điều kiện `test ! -e /to/state.json` giúp tránh ghi đè file có sẵn nếu tên volume đã bị dùng. Sau khi copy, có thể kiểm tra:

```bash
docker run --rm \
  --mount type=volume,source=dr007-pre-v2,target=/snapshot,readonly \
  alpine:3.23 \
  sh -ec 'cat /snapshot/state.json'
```

Kỳ vọng chứa `{"schema":1,"count":2}` theo thứ tự JSON writer tạo. **Không thay `dr007-data-live` bằng snapshot ở bước này.**

### 19.3. Khởi động lại app v1 với live volume

```bash
docker start dr007-demo

for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

**Kỳ vọng:** v1 vẫn đọc `schema=1, count=2`. `instance_id` đổi vì process restart do `docker stop/start`; đó **không phải** image rollback. Volume giữ state cũ và được mount lại.

### 19.4. Giới hạn bản sao này

- Hai Docker volumes nằm trên **cùng daemon host/storage** nên không chống mất host/disk.
- Đây là **cold copy của file JSON** trong lab, không phải atomic snapshot filesystem.
- Không có encryption/retention/PITR/offsite copy hoặc restore drill production.
- Nếu có concurrent writer khác ngoài lab, bản sao vẫn có thể không nhất quán.

Mục tiêu chỉ là minh họa **state nằm ngoài image** và có thể tạo clone khi dừng writer.

## 20. Lab 4 — Triển khai v2 và nâng data S1 thành S2

### 20.1. Thay image bằng container recreation

```bash
# Chỉ trên container dr007-demo của lab, không remove volume.
docker stop dr007-demo
docker rm dr007-demo

docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v2
```

Container mới có **image v2**, dùng **cùng volume `dr007-data-live`** với schema S1/count 2. `docker rm` không tự xóa named volume đang được quản lý riêng; lệnh này cũng không hề đụng `dr007-pre-v2`.

### 20.2. Chứng minh v2 đọc được S1 trước migration

```bash
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Kỳ vọng v2 trả `schema=1,count=2`. Bằng chứng này minh họa **v2 forward compatibility với S1** (đọc state cũ), chưa chứng minh v1 có thể đọc S2.

### 20.3. Nâng schema theo endpoint explicit

```bash
# Bước ghi schema mới — CHỈ dữ liệu của volume lab.
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/upgrade
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Kỳ vọng output cho thấy `schema=2,count=2`. Dữ liệu trên volume giờ có dạng:

```json
{
  "schema": 2,
  "metrics": {
    "count": 2
  }
}
```

### 20.4. Tạo hai thay đổi mới sau migration

```bash
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Kỳ vọng `schema=2,count=4`. Đây là **hai thay đổi chỉ xuất hiện sau checkpoint S1/count2**. Chúng đại diện cho records/orders mới trong một hệ thống thật (nhưng lab chỉ tăng counter, không có giao dịch).

### 20.5. Xác minh volume snapshot vẫn là S1

```bash
docker run --rm \
  --mount type=volume,source=dr007-pre-v2,target=/snapshot,readonly \
  alpine:3.23 \
  sh -ec 'cat /snapshot/state.json'
```

Kỳ vọng snapshot vẫn `schema=1,count=2`. Nó **không cập nhật theo** những lần ghi của v2, vì là volume clone riêng. Đây cũng là lý do restore backup cũ có **data gap**.

## 21. Lab 5 — Quay lại image v1 nhưng giữ dữ liệu S2: rollback thất bại

Đây là **thí nghiệm trọng tâm**. Chỉ thay image/container, không xóa hay restore volume `dr007-data-live`.

### 21.1. Thay v2 bằng v1 trên cùng volume

```bash
# Chỉ đúng dr007-demo trong VM của bạn.
docker stop dr007-demo
docker rm dr007-demo

docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v1
```

**Hành vi:** container mới chạy image `dr007-app:v1`, nhưng volume vẫn chứa `{"schema":2,"metrics":{"count":4}}`. Không có lệnh nào rollback dữ liệu.

### 21.2. Đợi process và kiểm tra health

```bash
# Lần đầu có thể connection refused nếu server chưa start.
sleep 2

# KHÔNG dùng -f: cần nhìn cả response HTTP 503.
curl -i --max-time 3 http://127.0.0.1:18097/healthz
curl -i --max-time 3 http://127.0.0.1:18097/state

docker ps --filter name=dr007-demo
docker container inspect dr007-demo \
  --format 'image_ref={{.Config.Image}} image_id={{.Image}} running={{.State.Running}}'
```

Kỳ vọng HTTP:

```text
GET /healthz -> HTTP 503
  {"version":"v1","error":"v1 cannot read schema 2"}

GET /state   -> HTTP 409
  {"version":"v1","error":"v1 cannot read schema 2"}
```

**Lưu ý:** Có thể `docker ps` vẫn báo container `Up` vì Python server process còn sống. Điều đó chứng minh **image runtime tồn tại**, nhưng application health/data compatibility thất bại. Không có bảo đảm automatic restart/healthcheck nào tự sửa được schema mismatch này.

### 21.3. Vì sao đổi lại image v2 có thể giúp?

Trong lab, v2 đọc được S2/count4, nên **forward-fix hoặc triển khai lại v2** sẽ giữ dữ liệu mới tốt hơn việc restore checkpoint S1/count2. Trên hệ thống thật, nếu v2 có bug nghiêm trọng, cần **v2.1 hotfix** đọc S2 mà loại bỏ lỗi, không nhất thiết triển khai lại binary lỗi y nguyên.

### 21.4. Các kết luận không được phép suy ra

- “Image rollback đã thành công vì `docker ps` Up” — **sai ở mức nghiệp vụ**.
- “Volume có dữ liệu S2 chứng minh Docker bị lỗi rollback” — **sai**, Docker không hứa rollback volume.
- “Chạy `docker restart dr007-demo` một lần nữa sẽ sửa schema” — **sai**, không thay data format.
- “Xóa volume để v1 tạo data mới là phục hồi” — **sai**, sẽ làm mất records trong live volume.
- “Tạo thêm replica v1 sẽ làm schema S2 tương thích” — **sai**, chỉ tăng instances lỗi.

## 22. Lab 6 — Phục hồi bản sao S1 trên volume mới, không ghi đè S2

Giữ container `dr007-demo` hiện tại (v1/volume S2) để so sánh; **không chạy ghi vào nó**. Tạo volume **khác** `dr007-restore-s1` và copy checkpoint vào đó.

### 22.1. Kiểm tra destination volume chưa tồn tại

```bash
# Nếu volume đã tồn tại, KHÔNG overwrite. Chọn tên khác.
docker volume inspect dr007-restore-s1
```

Kỳ vọng báo `No such volume` trước khi tạo. Đây là **preflight chống ghi đè**, không phải lỗi phải chữa bằng `prune`.

### 22.2. Clone checkpoint S1 sang volume restore mới

```bash
docker volume create dr007-restore-s1

docker run --rm \
  --mount type=volume,source=dr007-pre-v2,target=/from,readonly \
  --mount type=volume,source=dr007-restore-s1,target=/to \
  alpine:3.23 \
  sh -eu -c 'test -f /from/state.json; test ! -e /to/state.json; cp -a /from/. /to/'
```

Snapshot S1 là **source read-only**, volume restore mới là **destination**. Volume live S2 **không tham gia lệnh copy**, nên không bị ghi đè.

### 22.3. Chạy v1 với restored volume ở cổng khác

```bash
docker run -d \
  --name dr007-clone \
  --mount type=volume,source=dr007-restore-s1,target=/data \
  --publish 127.0.0.1:18098:8080 \
  dr007-app:v1

for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18098/healthz; then
    break
  fi
  sleep 1
done

curl -fsS --max-time 3 http://127.0.0.1:18098/state
```

Kỳ vọng `version=v1, schema=1, count=2`. Đây là **phục hồi được image cũ với bản sao dữ liệu cũ** trên một instance thử nghiệm khác, **chưa khôi phục những thay đổi từ v2**.

### 22.4. So sánh nguồn dữ liệu

| Nhánh | Image | Volume | Schema | Count kỳ vọng | Kết luận |
| --- | --- | --- | --- | --- | --- |
| `18097` hiện tại | v1 | `dr007-data-live` | S2 | 4 nhưng v1 không đọc được | Image-only rollback lỗi |
| `18098` clone | v1 | `dr007-restore-s1` | S1 | 2 | V1 hoạt động, **thiếu thay đổi mới** |
| Checkpoint | Không có app | `dr007-pre-v2` | S1 | 2 | Bản sao trước migration |

Một người quản trị chỉ nhìn **HTTP 200 ở cổng 18098** có thể tưởng “đã restore thành công không mất dữ liệu”. Thực tế lab mất **2 increments** so với dữ liệu S2 còn ở volume live. Với tiền/đơn hàng, đó là **data loss cần reconciliation**, không phải chi tiết nhỏ.

### 22.5. Còn dữ liệu S2 hay không?

Có: `dr007-data-live` vẫn chứa state S2/count4. Để chứng minh, dùng helper **đọc-only**:

```bash
docker run --rm \
  --mount type=volume,source=dr007-data-live,target=/current,readonly \
  alpine:3.23 \
  sh -ec 'cat /current/state.json'
```

**Không sửa dữ liệu live bằng `sed` hoặc copy checkpoint trực tiếp đè lên nó.** Lab được thiết kế để mọi phương án phục hồi có thể so sánh mà không tự phá state mới.

## 23. Lab 7 — Roll forward quay lại v2 với current state S2

Để hoàn chỉnh đối chiếu, đưa container `dr007-demo` (hiện đang v1 không đọc được S2) sang image v2 của lab trong khi **giữ nguyên volume S2**. Đây là ví dụ **quay về code hiểu current data**, không phải khuyến nghị tái deploy v2 lỗi trên production.

### 23.1. Đổi runtime về v2 trên live volume

```bash
# Chỉ container lab trên 18097:
docker stop dr007-demo
docker rm dr007-demo

docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v2
```

### 23.2. Xác nhận count mới vẫn còn

```bash
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done

curl -fsS --max-time 3 http://127.0.0.1:18097/state
curl -fsS --max-time 3 http://127.0.0.1:18098/state
```

Kỳ vọng:

```text
18097: v2 + S2 + count=4 (dữ liệu mới còn)
18098: v1 + S1 + count=2 (clone checkpoint cũ)
```

**Đây là minh họa forward compatibility**, không phải chứng minh mọi sự cố đều nên roll forward. Nếu v2 có lỗi logic làm hỏng dữ liệu, cần v2.1 hotfix, fix migration, hoặc recovery path khác dựa vào dữ liệu và business impact.

### 23.3. Câu hỏi sau lab

1. V1 image có thể chạy process với S2 nhưng `/healthz` fail: **lỗi nằm ở dữ liệu/schema contract**, không phải Docker image store.
2. V1 + S1 clone trả HTTP 200 nhưng count thấp hơn: **service available không đồng nghĩa data integrity đã đầy đủ**.
3. V2 + S2 trả HTTP 200/count4: **code tương thích state**, nhưng trong production vẫn phải xác minh lỗi gốc đã được khắc phục và side effects không sai.

## 24. Dọn resources của lab có kiểm soát

**Không dọn tự động volumes/data ở cuối bài.** Vì bài học nói về khôi phục, tốt hơn để người học kiểm tra volume nào chứa state nào trước khi quyết định xóa.

### 24.1. Liệt kê chính xác tài nguyên lab

```bash
docker ps -a --filter name=dr007-demo
docker ps -a --filter name=dr007-clone
docker volume inspect dr007-data-live
docker volume inspect dr007-pre-v2
docker volume inspect dr007-restore-s1
docker image inspect dr007-app:v1
docker image inspect dr007-app:v2
```

### 24.2. Dừng và xóa đúng containers lab nếu không còn dùng

```bash
# CHỈ thực hiện nếu đây là 2 containers do bạn tự tạo:
docker stop dr007-demo dr007-clone
docker rm dr007-demo dr007-clone
```

Các lệnh này **không xóa named volumes**, vì không có `-v` và volumes được đặt tên riêng. Nhưng nếu bạn đã sửa tên để dùng resources thật, phải xác minh trước và dừng; không coi bất kỳ container nào cùng tên đều thuộc về mình.

### 24.3. Có cần xóa volumes không?

**Không bắt buộc.** Giữ `dr007-data-live`, `dr007-pre-v2`, `dr007-restore-s1` nếu muốn tiếp tục so sánh. Nếu bạn **chủ động quyết định** loại bỏ dữ liệu lab sau khi xác minh ownership và không cần phục hồi nữa:

```bash
# OPTIONAL, KHÔNG chạy nếu còn cần dữ liệu lab:
# docker volume rm dr007-data-live dr007-pre-v2 dr007-restore-s1

# OPTIONAL, chỉ image tags do bạn build và không được dùng:
# docker image rm dr007-app:v1 dr007-app:v2
```

**Không sử dụng `docker system prune -a --volumes` hoặc `docker volume prune` làm bước học tập**. Những lệnh đó có phạm vi rộng hơn lab, có thể xóa tài nguyên liên quan tới dự án khác. Nếu VM dedicated/disposable, việc hủy VM sau khi đã xác nhận không có dữ liệu quan trọng còn nằm trên đó cũng cần được người sở hữu môi trường chấp thuận.

### 24.4. Tổng kết theo đúng ba khái niệm

| Hành động lab | Code | Data | Điều đã chứng minh |
| --- | --- | --- | --- |
| Build v1/v2 | Hai images | Chưa có | Image là artifact tách dữ liệu |
| Run v1 và ghi | v1 | S1/count2 | Named volume giữ state |
| Cold copy S1 | v1 | S1 checkpoint | Có bản sao để thử khôi phục |
| Deploy v2 + upgrade | v2 | S2/count4 | v2 tạo dữ liệu không tương thích ngược |
| Image-only rollback v1 | v1 | S2/count4 | Container Up nhưng v1 không đọc được |
| Clone restore S1 | v1 | S1/count2 | V1 chạy, nhưng thiếu 2 thay đổi |
| Roll forward v2 | v2 | S2/count4 | Giữ data mới trong tình huống lab |

## 25. Các tình huống triển khai thực tế

### Tình huống A — “Đổi tag là xong”

Một nhóm phát hành `registry/app:stable` cho v2 và sau đó push image v1 trở lại **cùng tag `stable`**. Các container đang chạy vẫn tiếp tục dùng image v2; vài node khác pull tag mới.

**Vấn đề:** mutable tag không làm runtime containers tự đổi image. Kết quả có thể là **cùng tag nhưng khác bytes/digests** giữa hosts, gây khó điều tra.

**Cách xử lý:** giữ release identity bằng immutable digest, update/recreate containers theo orchestrator, kiểm tra actual image ID/digest trên từng instance. Registry retention và signature verification phải giữ artifact D1 trước khi xảy ra sự cố.

### Tình huống B — “Compose down -v cho sạch”

Operator nhìn thấy error sau v2, chạy `docker compose down -v` rồi `up` bằng image v1. Application khởi động nhưng database trên named volume không còn.

**Vấn đề:** `down -v` có thể loại bỏ project volumes; dữ liệu persistent không phải cache có thể xóa tùy scope. Đổi image không đòi xóa data volume.

**Cách xử lý:** điều tra khả năng phục hồi volume/data qua backups/PITR theo đúng DB, không tiếp tục ghi vào vị trí có thể cần phục hồi forensic. Đưa vào runbook nguyên tắc **không xóa volumes khi rollback image**.

### Tình huống C — “Database đã đổi column”

V2 rename `users.username` thành `users.handle` và tạo rows mới. Rollback v1 khiến tất cả login queries báo lỗi column.

**Vấn đề:** S2 phá hợp đồng dữ liệu với v1. Một số rows đã được sinh chỉ theo schema mới nên down migration có thể không an toàn.

**Cách xử lý:** release compatibility hotfix đọc `handle` nhưng giữ logic cũ, hoặc thực hiện expand-contract theo nhiều giai đoạn. Chỉ dùng down migration khi đã kiểm thử, có backup và phương án cho rows mới.

### Tình huống D — “Khôi phục bản sao DB nhưng đơn hàng biến mất”

Snapshot DB trước deploy ở 14:00; v2 xử lý 1.000 đơn hàng đến 14:20. Sau lỗi, restore snapshot và chạy v1 cho HTTP 200, nhưng 1.000 đơn không còn trong DB.

**Vấn đề:** service availability phục hồi nhưng **RPO/data integrity không đạt**. Nếu payment gateway đã charge, số tiền ngoài DB vẫn tồn tại.

**Cách xử lý:** cô lập, đối soát events/payment records, quyết định replay/compensating actions và restore cutoff được phê duyệt. Không tuyên bố rollback thành công trước khi reconciled transactions.

### Tình huống E — “Secret đã rotate, image cũ không truy cập được”

V2 chuyển sang key K2 sau khi K1 bị nghi lộ; v1 chỉ hỗ trợ K1. Quay về image v1 và khôi phục K1 làm app chạy, nhưng lại cho phép credential bị lộ.

**Vấn đề:** phục hồi runtime đánh đổi security.

**Cách xử lý:** ưu tiên patch v1 hỗ trợ K2 hoặc v2.1 fix bug giữ K2. Nếu chính sách cho phép overlapping keys thì phải có cơ chế quản lý và thời hạn; **không tái kích hoạt K1 đã bị thu hồi**.

### Tình huống F — “Swarm auto-rollback nhưng event bị phát”

Swarm phát hiện tasks của v2 không đạt trạng thái mong đợi, rollback về service spec v1. Tuy nhiên vài task v2 đã gửi `OrderConfirmedV2` events và queue consumers v1 không hiểu trường mới.

**Vấn đề:** rollback service spec không thu hồi published events/acknowledged messages. Các consumers cũ có thể fail hoặc xử lý sai.

**Cách xử lý:** event schema compatibility, versioned consumers, dead-letter/replay policy, idempotency và tracing. Không chỉ xem `docker service ps` để kết luận toàn hệ thống ổn.

### Tình huống G — “Volume cùng tên nhưng ở node khác”

Một Swarm service dùng Docker local volume tên `dbdata` trên worker A. Sau update/rollback, task được đặt sang worker B có local volume cũng tên `dbdata`.

**Vấn đề:** hai volume cùng **tên logic** nhưng khác host có thể chứa **dữ liệu khác**. Scheduler không tự sao chép bytes của volume A sang B.

**Cách xử lý:** thiết kế stateful storage/replication/placement đúng; backup/restore, kiểm tra volume driver và node identity trước khi cho DB nhận writes.

### Tình huống H — “Feature flag đã bật cho 5% khách hàng”

V2 triển khai feature mới tạo records với state `PENDING_REVIEW_V2`. Sau đó D1 được chọn lại nhưng feature flag vẫn `enabled` và D1 không biết state mới.

**Vấn đề:** cùng một image có thể xử lý khác nhau do flags/config. Người sử dụng đã tạo state mới trước khi rollback.

**Cách xử lý:** freeze/disable feature flag có kiểm soát, bridge reader hỗ trợ enum mới, hoặc roll forward. Feature flag rollback **không tự chuyển record state về cũ**.

### Tình huống I — “Blue/green nhưng dùng chung DB”

Blue là v1, Green là v2; chuyển 5% traffic sang Green. V2 migration đổi schema chung, và cả Blue không còn đọc DB được.

**Vấn đề:** blue/green chỉ cô lập runtime/traffic nếu không thiết kế data contract. Shared DB là **coupling point** làm ảnh hưởng cả hai nhóm.

**Cách xử lý:** expand-contract, database version isolation khi phù hợp, migration choreography, canary data-compat tests và rollback window rõ.

### Tình huống J — “Cache/registry retention đã xóa image cũ”

Runbook ghi rollback D1, nhưng lifecycle policy registry đã dọn D1 từ một tháng trước. CI có thể rebuild code v1 nhưng dependency base tag đã thay.

**Vấn đề:** không còn chính artifact mà release record đã tin cậy.

**Cách xử lý:** giữ release digests đủ thời gian, kiểm tra retention/security policies, build reproducibility. Nếu cần rebuild lại, coi đó là **artifact mới cần test/sign/verify**, không tự tuyên bố identical D1.

### Tình huống K — “Lỗi do dữ liệu sai đã được replicate”

V2 ghi sai currency conversion vào primary DB; replicas đồng bộ lỗi này gần như ngay lập tức.

**Vấn đề:** DB replication không phải point-in-time backup. Failover sang replica có thể chỉ chuyển sang **bản sao cùng dữ liệu sai**.

**Cách xử lý:** incident containment, PITR hoặc application-level repair dựa vào audit/event logs, reconciliation theo nghiệp vụ, xác minh downstream. Không dùng image rollback làm biện pháp duy nhất.

### Tình huống L — “Readiness trả 200 nhưng nghiệp vụ lỗi”

Container v1 đã được recreate và `/healthz` trả 200, nhưng mọi request lấy order status trả dữ liệu null vì v1 không đọc được một số enum trong S2.

**Vấn đề:** healthcheck kiểm tra process lắng nghe, không kiểm tra đầy đủ business invariants.

**Cách xử lý:** thêm compatibility tests, synthetic business probes, data integrity checks, error budget thresholds và monitoring theo release cohort. Không dùng container `Running` làm tiêu chí kết thúc incident.

## 26. Bảng xử lý sự cố rollback theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `docker restart` nhưng app vẫn v2 | Restart cùng container, không đổi image | Inspect `Config.Image`, recreate từ exact D1 nếu an toàn |
| Đổi Compose `image` nhưng container chưa đổi | Chưa `up`/recreate, interpolation sai | `docker compose config`, inspect image ID |
| `docker compose up` báo image not found | D1 không còn registry hoặc thiếu auth/platform | Registry manifest/digest/credentials; không chạy tag thay thế mù |
| `docker pull app:old` ra digest khác mốc release | Mutable tag đã bị retag | Dùng archived verified digest, registry audit |
| RepoDigests trống sau local build | Chưa push/pull registry manifest | Không nhầm image ID với manifest digest |
| Container v1 Up nhưng endpoint 503 | DB/schema/config không tương thích | App errors, schema revision, config; đừng prune volumes |
| `Unknown column` hoặc decode error | Migration phá backward compatibility | Expand-contract/forward-fix hoặc restore clone |
| v1 không decrypt dữ liệu mới | Key/algorithm rotation | Keyset policy, compatibility fix, không reuse revoked key |
| v1 chạy nhưng login thất bại | JWT/OAuth/session config cũ | Token issuer/algorithm/key refs, graceful session plan |
| Queue backlog tăng sau rollback | Consumer v1 không hiểu event v2 | Event schema, DLQ, idempotency, bridge consumer |
| Duplicated payments/email | Replay/rollback không kiểm side effects | Audit transactions, idempotency, compensation |
| DB trở về snapshot nhưng thiếu orders | RPO/data gap | PITR/reconciliation theo event/payment records |
| Named volume vẫn S2 | Volumes độc lập image lifecycle | **Bình thường**; xem compatibility thay vì xóa |
| Volume trống sau Swarm reschedule | Local volume ở node khác | Storage driver/node placement/restore |
| `docker compose down -v` đã chạy | Volume bị xóa theo scope | Dừng writes, đánh giá backup/forensic, IR |
| Swarm rollback báo thành công nhưng business fail | Service spec rollback không undo DB/events | External probes/data checks, forward-fix |
| Rollback thất bại vì resource limit | App v1 cần khác RAM/CPU/config | Reconcile limits/health/readiness trước scale |
| Old image chứa lỗ hổng bị policy block | Security exception không được phép | Chọn verified hotfix/forward release |
| CI rollback dùng sai Docker context | Trỏ khác daemon/cluster | `docker context inspect`, release target identity |
| Healthcheck OK nhưng error rate vẫn cao | Probe quá nông, downstream lỗi | E2E synthetic checks, error tracing |
| App v1 chạy lại nhưng sessions/logout hàng loạt | Secret/session schema change | Compatibility, dual-read, user impact plan |
| Canary Green làm Blue fail | Shared DB schema đổi quá sớm | Expand-contract, isolate state, stop rollout |
| Snapshot copy không restore được | Backup chưa nhất quán/thiếu WAL | DB-native backup/PITR, restore testing |
| Rollback script chạy down migration tự động | Unsafe migration coupling | Stop automation, review migration/runbook |
| Port/ingress sai sau đổi image | Compose/Swarm spec và app listen port mismatch | Network/published ports/readiness config |
| Tasks 3/3 nhưng state thiếu | Orchestrator đếm tasks, không đo data | DB consistency + external business metrics |

### 26.1. Trình tự đọc-only trước khi thay thêm trạng thái

```bash
# Cần thay placeholders và xác minh đúng Docker context:
docker context show
docker version
docker container inspect CONTAINER_NAME \
  --format 'ref={{.Config.Image}} image_id={{.Image}} mounts={{json .Mounts}}'
docker image inspect IMAGE_REF \
  --format 'id={{.Id}} digests={{json .RepoDigests}}'

# Với Compose project đúng tên:
docker compose config --services
docker compose ps -a
docker compose images
```

Lưu ý `.Mounts`/Compose config có thể chứa host paths/nội dung nội bộ; không đưa nguyên văn ra ticket public. Lệnh `docker logs` có thể giúp đọc application error khi được phép, nhưng **không phải mọi bí mật trong log đều đã được redacted**.

### 26.2. Nhìn đúng ba trục trạng thái

```text
Trục 1: Running image D?  -> runtime/artifact identity
Trục 2: Data schema S?    -> persisted business state
Trục 3: Config/secrets C? -> environment/runtime contract

Rollback chỉ D2 -> D1, nếu S2/C2 chưa tương thích
  => không đủ điều kiện phục hồi
```

Nếu không chắc dữ liệu có tương thích, **dừng thao tác ghi phá hủy**, sao chép/restore clone để kiểm chứng và mời DB/application owner trước khi quyết định.

## 27. Checklist triển khai có đường rollback thật

### 27.1. Trước release

- [ ] Release D2 có exact digest/platform, commit, CI run/provenance được lưu?
- [ ] Artifact D1 được registry giữ đủ lâu và còn được security policy cho phép pull?
- [ ] Có cả D1/D2, config C1/C2, secret refs và deployment spec revision?
- [ ] Biết schema/migration revision hiện có và mục tiêu S2?
- [ ] Đã test **v1 đọc/ghi state S2** hoặc đánh dấu rollback image-only bị chặn?
- [ ] Migrations có plan expand–migrate–contract và đường compatibility?
- [ ] Dữ liệu mới (enum/event/status/object JSON) không phá consumers cũ trong rollback window?
- [ ] Đã định nghĩa rollback window và thời điểm contract/drop schema cũ?
- [ ] Có backup/PITR được restore thử ở môi trường cách ly, phù hợp RPO/RTO?
- [ ] Có xác nhận người sở hữu DB, storage, secret manager, queue và external integrations?
- [ ] Không dùng container writable layer như nơi duy nhất lưu state quan trọng?
- [ ] Volumes/bind mounts/storage driver/node placement đã được xác minh?
- [ ] Đã đánh giá security impact nếu phải dùng lại image/secret version cũ?
- [ ] Có canary/blue–green/progressive rollout, traffic draining, readiness?
- [ ] Có metrics/alerts đo business invariants ngoài HTTP health check?
- [ ] Có CI gate chặn destructive migration nếu rollback window chưa đóng?

### 27.2. Trong release

- [ ] Đã ghi timestamp/trạng thái D1/C1/S1 trước thay đổi?
- [ ] Migrations chạy bằng actor/quyền hạn riêng, có lock/idempotency theo DB?
- [ ] Rollout image theo plan, không cập nhật mọi replicas đồng thời nếu không cần?
- [ ] Đã đo request failures, latency, CPU/memory, DB locks và error budget?
- [ ] Consumer/producer versions và event schemas được theo dõi?
- [ ] Không publish/activate feature flag tạo data phá S1 trước compatibility gate?
- [ ] Registry/digest thực trên worker/container khớp release record?
- [ ] Backup checkpoint và lộ trình incident response vẫn khả dụng?

### 27.3. Khi phát hiện lỗi

- [ ] Đã phân biệt **code**, **data corruption**, **config**, **secret**, **network**, **external API**?
- [ ] Đã xác định hiện tại D2/C2/S2 và hậu quả của những writes mới?
- [ ] Có cần dừng đúng luồng writes/queue jobs gây hại thay vì dừng toàn hệ thống?
- [ ] Có bằng chứng v1 + current S2/C2 tương thích và an toàn không?
- [ ] Nếu không, đã chọn forward-fix/restore clone/PITR theo phê duyệt?
- [ ] Có đánh giá data gap, double transactions và external side effects?
- [ ] Không chạy `down -v`, `volume prune`, `rm -f` hoặc down migration tự động?
- [ ] Có owner và thông báo sự cố theo SLA/độ nhạy dữ liệu?

### 27.4. Sau phục hồi

- [ ] Runtime dùng đúng image digest được duyệt, không chỉ tag?
- [ ] Current schema/config/secret refs tương thích image đang chạy?
- [ ] External readiness/synthetic business probes và SLO đạt?
- [ ] DB counts/constraints/transactions/invariants đã đối soát?
- [ ] Queue offsets/retries/idempotency/external payment/webhook states đã được xem?
- [ ] Dữ liệu sau checkpoint bị ảnh hưởng có reconciliation plan/owner?
- [ ] Không còn mixed old/new workers dùng incompatible data protocol?
- [ ] Có record RPO/RTO thực đo, lost/duplicate events và residual risks?
- [ ] Evidence/logs/backups được giữ theo retention và privacy policy?
- [ ] Root cause và preventive tests/feature flags/rollout gates đã được cập nhật?

## 28. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** “Rollback image” chính xác là quay lại thành phần nào của một deployment? Những thành phần nào không tự quay lại?

**Câu 2.** Vì sao cùng tag `app:stable` không chứng minh hai machines chạy cùng artifact?

**Câu 3.** Image ID trong local `docker inspect` có luôn là digest của OCI index trên registry không?

**Câu 4.** `docker restart APP` có tải và áp dụng image cũ không?

**Câu 5.** Vì sao một container mới từ image v1 có thể vẫn đọc dữ liệu S2 được tạo bởi v2?

**Câu 6.** Named volume khác container writable layer ở điểm nào khi recreate?

**Câu 7.** Trong Compose, đổi `image:` rồi `docker compose up -d` có tự restore named volume về bản trước không?

**Câu 8.** `docker compose down -v` nguy hiểm ra sao đối với rollback dữ liệu?

**Câu 9.** Swarm `docker service rollback` có rollback SQL migrations không?

**Câu 10.** `update_config.failure_action: rollback` tự phát hiện mọi sai lệch nghiệp vụ không?

**Câu 11.** Vì sao có 3 replicas vẫn có thể mất dữ liệu khi task chuyển sang worker khác?

**Câu 12.** Cho một ví dụ migration phá backward compatibility dù v2 có thể đọc S1.

**Câu 13.** Vì sao `ALTER TABLE ... RENAME COLUMN` là thay đổi cần xét kỹ với v1 đang chạy?

**Câu 14.** Định nghĩa rollback window và khi nào nên đóng.

**Câu 15.** Mục tiêu của expand–migrate–contract là gì?

**Câu 16.** Vì sao dual-write cần đánh giá transaction/consistency riêng?

**Câu 17.** Down migration có luôn đảo ngược đủ data changes không?

**Câu 18.** Snapshot lúc 09:10, incident 09:30, restore snapshot. Khoảng data gap tiềm năng là bao lâu?

**Câu 19.** RPO và RTO khác nhau như thế nào?

**Câu 20.** Vì sao DB replication không tự thay PITR/backup khi app ghi sai?

**Câu 21.** Có thể dùng `cp` volume filesystem của database đang ghi để coi là backup nhất quán không?

**Câu 22.** Restore clone lên volume/database instance mới có lợi gì so với ghi đè data live ngay?

**Câu 23.** Nếu v2 tạo enum mới mà v1 không hiểu, nên làm gì trước khi rollback D1?

**Câu 24.** Nếu v1 chỉ hỗ trợ token signing key K1 đã bị thu hồi, có nên kích hoạt lại K1 để rollback không?

**Câu 25.** Vì sao image D1 với config C2 vẫn có thể lỗi dù D1 và data tương thích?

**Câu 26.** Feature flag revert có tự xóa business records đã được tạo dưới feature v2 không?

**Câu 27.** Một payment webhook đã gửi khi chạy v2. Rollback image/DB có thu hồi webhook đó không?

**Câu 28.** Tại sao queue offset/acks và event schema phải nằm trong rollback plan?

**Câu 29.** Idempotency giúp gì khi phải replay messages sau restore?

**Câu 30.** Khi nào chọn forward-fix thay vì rollback image?

**Câu 31.** Blue/green deployment có tự bảo đảm DB schema của Blue vẫn tương thích sau migration Green không?

**Câu 32.** Vì sao canary chưa đủ an toàn khi canary đã ghi data schema phá version cũ?

**Câu 33.** Nếu registry đã dọn image D1, có thể rebuild v1 và mặc định coi là artifact y hệt không?

**Câu 34.** Trong lab, sau khi v2 nâng schema S2 và count4, rollback v1 trên volume live trả kết quả gì?

**Câu 35.** V1 với clone volume S1/count2 hoạt động nhưng đã mất điều gì so với current state?

**Câu 36.** Vì sao lab không khôi phục checkpoint S1 đè lên volume live S2?

**Câu 37.** V2 với S2/count4 hoạt động lại có chứng minh deploy v2 bug đã được sửa không?

**Câu 38.** Khi image rollback báo success nhưng error rate và data invariants fail, nên kết luận gì?

**Câu 39.** Liệt kê ít nhất sáu trường phải có trong release manifest để rollback an toàn.

**Câu 40.** Thiết kế một pipeline gate kiểm chứng rollback eligibility cho v2 có schema migration.

### Gợi ý đáp án

1. Chọn lại image/runtime code (và recreate container/task theo spec); volumes, database, config/secrets, queues, objects và side effects ngoài không tự đổi.
2. Tags có thể được repush/retag mutable; hai hosts pull ở thời điểm khác nhau có thể nhận digests khác.
3. Không. Local image ID khác khái niệm registry manifest/index digest, nhất là multi-platform.
4. Không. Nó restart process của container hiện tại với image/config đã gắn; muốn đổi image cần recreate.
5. Vì named volume/external database còn giữ state hiện tại sau khi image/container bị thay.
6. Named volume có lifecycle tách container và thường sống qua recreate; writable layer gắn với container cũ và có thể mất khi remove.
7. Không. Compose chỉ áp model/image/container, không restore data volume.
8. Có thể xóa named/anonymous volumes của project, gây mất dữ liệu. Không dùng như rollback image.
9. Không. Swarm rollback service spec/task template, không chạy reverse DB migration/restore.
10. Không. Chính sách dựa vào điều kiện update được Swarm quan sát, không hiểu mọi business invariants.
11. Local volume tên giống nhau ở hai nodes không cùng bytes; scheduler chỉ chuyển/recreate task.
12. V2 hiểu S1 nhưng chuyển dữ liệu thành S2 với enum/JSON mới v1 không hiểu.
13. Query của v1 vẫn dùng tên cột cũ, có thể lỗi ngay sau rename; cần expand/bridge.
14. Khoảng v1 còn được chứng minh tương thích với current data/config; đóng khi schema/flags/keys đã contract và có phương án khác.
15. Thay đổi schema qua các bước tương thích, hỗ trợ mixed-version và rollback window, trì hoãn destructive changes.
16. Hai cách ghi có thể lệch nếu một ghi fail/transaction không atomic; cần consistency và backfill verification.
17. Không. Data có thể đã bị mất/chuyển không thể đảo ngược, có records mới hoặc external side effects.
18. Khoảng 20 phút thay đổi có thể mất/đòi reconciliation; thời gian thực phụ thuộc PITR và event logs.
19. RPO là mức dữ liệu chấp nhận mất; RTO là thời gian mục tiêu đưa dịch vụ trở lại mức hoạt động chấp nhận.
20. Replicas có thể sao chép cả data corruption/xóa nhầm; backup/PITR có restore point lịch sử.
21. Không bảo đảm. DB native backups/quiesce/snapshot protocol và WAL/checkpoints phải theo engine.
22. Giữ current data/evidence nguyên vẹn, kiểm thử khả năng đọc, đối soát rồi mới quyết định cutover.
23. Chạy compatibility tests/bridge reader hoặc forward-fix; không rollout v1 nếu không hiểu enum.
24. Không. Khôi phục key revoked có thể tái mở security exposure; dùng patched compatibility release với keyset mới.
25. Ports/env schema/feature flags/secret refs/network hay external endpoint C2 có thể không phù hợp app v1.
26. Không. Flag config chỉ đổi hành vi tiếp theo; records/side effects đã ghi còn.
27. Không. Cần compensating action/reconciliation với bên nhận, có idempotency.
28. Consumers cũ có thể parse sai messages mới; offsets/acks và replay có thể gây data gap/duplication.
29. Giảm double processing bằng event/request identifiers và deduplication policy, không tự giải quyết mọi side effect.
30. Khi dữ liệu/config mới phá v1 nhưng cần giữ records mới, hoặc v1 có lỗ hổng/secret không còn hợp lệ.
31. Không. Shared DB migration Green có thể làm Blue hỏng, cần data compatibility hoặc state isolation.
32. Canary có thể ghi state phá contract chung trước khi tỷ lệ traffic được mở rộng; phải gate data compatibility.
33. Không. Base/dependencies/build toolchain có thể thay; rebuilt image là artifact mới cần test/verify.
34. V1 process có thể Up, nhưng `/healthz` 503 và `/state` 409 vì S2 không tương thích.
35. Hai lần increment sau checkpoint, đại diện dữ liệu mới; phục hồi clone có data gap.
36. Để không phá S2/count4 đang chứa thay đổi mới, cho phép so sánh/điều tra và chọn recovery an toàn.
37. Không. Chỉ chứng minh code v2 đọc S2 trong lab; production cần hotfix và external business tests.
38. Chỉ runtime/image rollback, chưa phục hồi dịch vụ an toàn; cần triage data/config/side effects.
39. Source commit, CI run/builder, image digest/platform, config revision, secret refs, schema revision, backup checkpoint, rollback window/owner.
40. Build D2 từ trusted commit; migrate clone S1→S2; chạy test D1+S2 và mixed versions; verify config/secret/event contract; kiểm tra PITR; quyết định allow/block rollback theo release manifest.

## 29. Bảng nhớ nhanh: lệnh Docker và ý nghĩa rollback

| Lệnh/khái niệm | Làm gì? | Không làm gì? |
| --- | --- | --- |
| `docker image pull IMAGE@sha256:...` | Lấy artifact image xác định theo registry digest | Không đổi container đang chạy |
| `docker image inspect IMAGE` | Kiểm tra metadata local artifact | Không xác minh mọi business state |
| `docker container inspect NAME` | Kiểm tra config/image ID/mounts/trạng thái | Không chứng minh database tương thích |
| `docker restart NAME` | Restart một container hiện có | **Không chuyển v2 thành v1 image** |
| `docker stop` + `docker rm` + `docker run D1` | Tạo container mới với image D1 khi đã có plan | **Không restore volume/DB** |
| `docker compose config` | Hiển thị model được resolve | Không triển khai, không kiểm DB compatibility |
| `docker compose pull api` | Pull image theo config | Không recreate running container |
| `docker compose up -d api` | Áp Compose model, có thể recreate service | Không rollback schema/data |
| `docker compose down` | Dừng/remove containers/networks project theo scope | Không tự xóa mọi external persistent data |
| `docker compose down -v` | Có thể xóa volumes thuộc project/anonymous theo semantics | **Không phải rollback, rủi ro mất dữ liệu** |
| `docker service update --image ...` | Cập nhật Swarm service spec và tasks | Không phục hồi external DB/volumes |
| `docker service rollback SERVICE` | Quay Swarm service spec về trước theo history hỗ trợ | Không undo external side effects |
| Named volume | Duy trì state ngoài container writable layer | Không phải backup/PITR hoặc cross-node replication |
| DB-native backup/PITR | Có thể phục hồi data tới điểm đã chọn | Không tự đảo ngược payment/webhook/queue effects |
| Forward-fix | Sửa code/migration phù hợp current data | Không tự chứng minh data đã được reconcile |

Không bao giờ thực thi một lệnh chỉ dựa vào bảng này nếu thiếu **Docker context/owner, artifact digest, database compatibility, backup và approval**.

## 30. Tự đánh giá theo ba cấp

| Cấp | Mục tiêu học được | Cách tự chứng minh |
| --- | --- | --- |
| **Cơ bản** | Phân biệt image, container writable layer, volume, external DB | Giải thích vì sao v1 + S2 ở lab trả 503 |
| **Thực hành** | Biết lưu image revision, kiểm tra data compatibility, dùng clone để restore thử | So count2 snapshot với count4 live, không ghi đè |
| **Vận hành** | Thiết kế rollout/rollback gate và runbook chứa RPO/RTO, secrets, queues | Đưa quyết định v1/bridge/forward-fix theo ma trận, có evidence |

**Không phải một hệ thống đánh giá năng lực chính thức.** Mục tiêu là chống hai lỗi tư duy: (1) “tag cũ = trạng thái hệ thống cũ” và (2) “rollback image thành công = dữ liệu và nghiệp vụ đã được khôi phục”.

## Tài liệu tham khảo

### Docker Engine, image, container và volumes

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): lifecycle named volumes, mounts và persistence tách container.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): dữ liệu trên host, quyền và rủi ro dependency vào host paths.
- [Docker Docs — Docker Engine overview](https://docs.docker.com/engine/docker-overview/): phân biệt image/container/daemon/runtime.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): recreate container, `--mount`, ports, env và lifecycle.
- [Docker Docs — Docker container restart](https://docs.docker.com/reference/cli/docker/container/restart/): restart process hiện tại không tự đổi image.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): xem image ID/config/mounts/health.
- [Docker Docs — Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): local image metadata, tags và digests.

### Docker Compose, Swarm và phát hành image

- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): cách Compose áp model và recreate containers khi cần.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): tác dụng của `-v` và phạm vi teardown resources.
- [Docker Docs — Docker Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pull image không tự thay running container.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `image`, `healthcheck`, env, ports và volumes.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named/external volumes trong project.
- [Docker Docs — Deploy services in Swarm](https://docs.docker.com/engine/swarm/services/): desired state, update/rollback behavior và placement.
- [Docker Docs — Docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): service spec rollback theo khả năng Swarm.
- [Docker Docs — Docker service update](https://docs.docker.com/reference/cli/docker/service/update/): rolling updates và update options.
- [Docker Docs — Docker build best practices](https://docs.docker.com/build/building/best-practices/): image base tags/digests và build reproducibility considerations.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM và liên kết với artifacts.

### Data recovery và thiết kế thay đổi tương thích

- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): các hình thức backup và khôi phục theo database.
- [PostgreSQL Documentation — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): WAL/PITR, restore points và giới hạn vận hành.
- [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html): tư duy expand–migrate–contract cho thay đổi không phá tương thích.
- [Martin Fowler — BlueGreenDeployment](https://martinfowler.com/bliki/BlueGreenDeployment.html): deployment hai môi trường và ranh giới shared state.

**Kết luận:** Quay lại image cũ là một công cụ phục hồi **lớp mã thực thi/runtime**, không phải chức năng tua ngược toàn bộ hệ thống. Sau release v2, **schema/data S2, configs C2, secrets, queue offsets, object storage và external side effects** có thể đã thay đổi; vì vậy **v1 chỉ là lựa chọn rollback hợp lệ nếu được chứng minh đọc/ghi an toàn current state**. Giữ exact image digests và release manifest, xây migrations theo **expand–migrate–contract**, duy trì rollback window, backup/PITR và kiểm thử restore. Khi compatibility không còn, chọn **bridge release/forward-fix hoặc data recovery có reconciliation**, không chạy down migration, xóa volume hay restore đè theo phản xạ. Một sự cố chỉ kết thúc khi **image đúng, cấu hình tương thích, dữ liệu nhất quán và nghiệp vụ phục hồi**, không chỉ khi container báo `Up`.










