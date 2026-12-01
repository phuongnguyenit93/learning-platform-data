# Secrets, configs và cách cấp cho task

Trong Docker Swarm, một ứng dụng có thể chạy trên nhiều worker nodes và được thay thế bởi scheduler khi triển khai phiên bản mới. Nếu ứng dụng cần password cơ sở dữ liệu, TLS private key hoặc tệp cấu hình, cách đưa các giá trị này vào image, biến môi trường hay chép tay lên từng node sẽ phát sinh rủi ro lộ lọt, sai phiên bản và khó xoay vòng.

**Swarm secrets và Swarm configs** là hai loại tài nguyên dành cho **service tasks**:

- **Secret** là dữ liệu nhạy cảm như password, token, private key. Swarm giữ object trong control plane, phân phối cho task được cấp quyền và trên Linux mount nội dung đã giải mã dưới dạng file trong in-memory filesystem.
- **Config** là dữ liệu cấu hình **không nhạy cảm** như Nginx configuration, feature flags, routing rules. Swarm phân phối dưới dạng file tới task được cấp quyền nhưng không dùng cùng cơ chế RAM-disk bảo vệ của secrets.
- **Service** định nghĩa trạng thái mong muốn (image, replicas, secrets/config references, mount target và policy). **Task** là lần thực thi của service trên một node. Khi task mới được tạo theo service spec, runtime mount những file mà task được cấp.

**Tạo một secret không đồng nghĩa cấp secret cho mọi container.** Để một task đọc được file, phải **grant object trong service spec**; container đứng độc lập dùng `docker run` không truy cập trực tiếp Swarm secret/config objects.

Bài thuộc chương **Docker Swarm** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, liên kết bảo mật chuỗi cung ứng, Docker Engine, image/container, Compose, volume và vận hành rollout. Người học sẽ thực hành trên **Swarm lab riêng**, dùng dữ liệu giả, không in nội dung secret vào logs.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt secret, config, service, task, manager, worker và vòng đời object.
2. Hiểu cách Swarm cấp secret/config cho task, đường mount Linux và giới hạn Windows.
3. Nêu ranh giới bảo mật của Raft, mTLS, in-memory secret và vai trò người sở hữu Docker daemon.
4. Dùng `docker secret create/ls/inspect/rm` và `docker config create/ls/inspect/rm`.
5. Grant bằng `docker service create --secret/--config`, đặt `source`, `target`, `uid`, `gid`, `mode`.
6. Kiểm chứng task nhận file bằng service inspect/logs và thử quyền truy cập **mà không đọc plaintext secret ra console**.
7. Xoay vòng qua object v2, rolling update, xác minh và rollback có kiểm soát.
8. Viết stack file với `secrets`/`configs`, giải thích khác biệt `docker stack deploy` và `docker compose up`.
9. Chẩn đoán missing object, lỗi permission, sai target, task update failure và application không reload credential.
10. Xây dựng checklist least privilege, release gate, audit và cleanup.

**Phạm vi:** Linux Swarm services làm ví dụ chính. Lệnh quản trị cần truy cập **Swarm manager**; không tự `docker swarm init` trên máy có workload thật.

## 2. Swarm cấp dữ liệu theo service, rồi task

~~~mermaid
flowchart TD
    ADMIN["CI / Swarm admin"] --> MANAGER["Swarm manager<br/>service spec + encrypted Raft log"]
    S["Secret token_v1"] --> MANAGER
    C["Config settings_v1"] --> MANAGER
    MANAGER --> SERVICE["Service api: grant secret + config"]
    SERVICE --> A["Task replica A trên node 1"]
    SERVICE --> B["Task replica B trên node 2"]
    A --> FA["/run/secrets/demo_token<br/>/etc/demo-settings.ini"]
    B --> FB["/run/secrets/demo_token<br/>/etc/demo-settings.ini"]
    MANAGER --> OTHER["Service metrics: chỉ được grant config riêng"]
    OTHER -.-> NO["Không tự nhiên đọc được token của api"]
~~~

Các đối tượng khác vòng đời:

| Đối tượng | Chức năng | Khi nào thay đổi |
| --- | --- | --- |
| Swarm secret | Một immutable object chứa dữ liệu nhạy cảm | Tạo v2 khi bytes phải đổi |
| Swarm config | Một immutable object chứa settings | Tạo v2 khi nội dung đổi |
| Service | Desired state và danh sách objects được grant | `service update` hoặc `stack deploy` |
| Task | Đơn vị scheduler tạo để chạy một replica | Thay khi task hỏng, scale hoặc service spec đổi |
| Task container | Process, network và filesystem view | Mount file khi task start; tháo khi task dừng |
| Manager | Control plane, Raft, grant policy, scheduling | Cần bảo vệ quyền quản trị |
| Worker | Chạy tasks được schedule | Nhận nội dung cho tasks liên quan |

Một secret có thể dùng chung cho nhiều services **nếu chủ đích cấp**, nhưng không tự chia sẻ theo overlay network. Task nhận file vì service có reference, không vì container tìm thấy object bằng tên qua DNS.

### 2.1. Luồng cấp và thu hồi

~~~mermaid
sequenceDiagram
    participant CI as Operator/CI
    participant M as Swarm manager
    participant W as Worker
    participant T as Task process
    CI->>M: docker secret create token_v1
    M->>M: Store in encrypted Raft log
    CI->>M: service create --secret token_v1
    M->>W: Schedule task + grant data
    W->>T: Mount secret as file (Linux in-memory)
    T->>T: Read path when needed
    CI->>M: service update to token_v2
    M->>W: New desired task spec
    W->>T: Stop old task and remove mount
    W->>T: Start new task with v2
~~~

**Không có thao tác cập nhật bytes trong file của một task đang chạy** chỉ vì đã tạo secret v2. Khi service spec thay, Swarm tạo task mới theo update strategy. Trong rolling update, tasks cũ và mới có thể đồng thời dùng **hai phiên bản**.

### 2.2. Task có thể chạy trên node khác manager

`docker service ps` trên manager cho biết task được lên lịch vào node nào. Lệnh `docker ps` trên manager chỉ thấy **container của daemon manager**; nó không tự hiển thị mọi container trên workers. Muốn `docker exec` vào task, phải truy cập đúng **node đang chạy task** và có quyền quản trị container tại đó.

## 3. Bảng so sánh secret, config và các cơ chế khác

| Tiêu chí | Swarm secret | Swarm config |
| --- | --- | --- |
| Dùng cho | Credential, certificate private key, token | App config, Nginx config, public policy |
| Grant theo service | Có | Có |
| Linux default file path | `/run/secrets/<secret_name>` | `/<config_name>` |
| Linux runtime mount | In-memory filesystem | File mount không dùng RAM-disk của secret |
| Manager state | Encrypted Raft log | Cũng vào encrypted Raft log, nhưng **không phải secret** |
| Dữ liệu tự thành `ENV`? | Không | Không |
| Đổi bytes object tại chỗ? | Không | Không |
| Linux file owner/mode | Có thể cấu hình | Có thể cấu hình |
| Giới hạn nội dung | Khoảng **500 KB**/object | Khoảng **500 KB**/object |
| Dùng với standalone `docker run`? | **Không** | **Không** |
| Cách cập nhật | Tạo mới → update service → thu hồi bản cũ | Tạo mới → update service → thu hồi bản cũ |

Sự khác biệt giữa configs và secrets **không chỉ là tên object**. Docker Docs mô tả cả hai được đưa vào Raft log có mã hóa ở manager, nhưng configs **không được thiết kế để bảo vệ secret tại runtime** và không sử dụng RAM-disk secret mount. Không lưu password trong config chỉ vì đường truyền được bảo vệ.

### 3.1. So với biến môi trường

~~~text
DB_PASSWORD=actual-secret-value     ← tránh đưa credential vào service env
DB_PASSWORD_FILE=/run/secrets/dbpw   ← chỉ là đường dẫn không nhạy cảm
~~~

Docker **không tự đọc secret rồi set env**. Entry point hoặc application phải hỗ trợ `*_FILE` hoặc tự mở file. Giá trị env thường có thể lộ trong `docker service inspect`, logs, crash dump hoặc telemetry; với password nên dùng file secret.

### 3.2. So với các hình thức lưu trữ khác

- **Dockerfile `ARG`/`ENV`:** dữ liệu có thể đi vào image metadata, history, provenance, logs; không đưa runtime secret vào đó.
- **BuildKit secret mount:** dùng khi `RUN` trong giai đoạn build phải truy cập credential; nó không tự cấp runtime credential cho service.
- **Named volume:** dữ liệu bền vững như database/uploads; có lifecycle/backup khác, không phải secret management.
- **Bind mount:** source path phải hiện diện trên đúng node (hoặc backend hỗ trợ); dễ gây scheduling/permission issues nếu dùng để phát credential thủ công.
- **External secret manager:** hữu ích khi cần dynamic credentials, IAM, audit, rotation/TTL; phải xây application integration riêng.

## 4. Bảo vệ dữ liệu: manager Raft, worker và Linux tmpfs

### 4.1. Manager và control plane

Khi tạo object, dữ liệu được gửi tới manager bằng kênh quản lý được bảo vệ; Swarm dùng mTLS cho liên lạc control plane. Secrets/configs là thành phần state lưu trong **encrypted Raft log**, replicated giữa managers để có HA.

Điều này **không có nghĩa bất cứ ai có quyền truy cập manager đều không thể đọc secret**. Quản trị viên có quyền triển khai một service được grant secret hoặc thay đổi image/entrypoint để đọc dữ liệu, nên Docker API/manager là **security boundary có đặc quyền cao**.

### 4.2. Chỉ tasks có grant nhận nội dung

Trên Linux, secret đã giải mã được mount dưới dạng file trong **in-memory filesystem** của task. File được unmount khi task dừng; node không được grant task đó thì không tự nhận decrypted secret. Config được mount dưới dạng file nhưng không có cùng bảo đảm RAM-disk của secret.

**Không nói “secret tuyệt đối không bao giờ chạm disk ở bất kỳ đâu”.** Một ứng dụng có quyền đọc secret có thể tự ghi nó sang volume, stdout, cache, crash dump hoặc truyền qua network. Host root/admin và memory/swap protections của hạ tầng vẫn thuộc threat model.

### 4.3. Một node tạm mất kết nối manager

Task đang chạy với data đã cấp thường vẫn dùng được secret/config hiện có khi worker mất liên lạc với manager. Các thay đổi mới phải chờ node nhận lại desired state. Vì vậy, `--secret-rm` không nên được xem là cách **tức thời** vô hiệu hóa một credential ở nơi sử dụng khi network bị partition.

Với thu hồi khẩn cấp, phải đổi/revoke credential **tại hệ thống đích** (database, API provider, CA) và xử lý node isolation theo quy trình incident response.

### 4.4. Swarm autolock và backup

Swarm autolock bảo vệ quá trình mở khóa Raft encryption key sau manager restart. Khi bật, phải lưu unlock key an toàn, bảo đảm người trực và có phương án phục hồi manager. Đây là **quyết định vận hành cấp cluster**, không làm trong lab hoặc production khi chưa có change control.

Backup manager state cần được bảo vệ như sensitive cluster data. Không dùng một bản copy Raft state từ máy lạ như file cấu hình bình thường.

## 5. Giới hạn của bảo mật theo service

- Một process trong task được grant có thể đọc secret để làm việc; nếu process bị khai thác, attacker có thể lạm dụng quyền đó.
- Linux file mode `0444` mặc định có thể để các process khác **trong cùng task container** đọc file; không đồng nghĩa các containers khác tự thấy secret.
- UID/GID/mode giúp hạn chế quyền file nhưng không thay authorization ứng dụng, mTLS, network isolation hoặc host root controls.
- Đừng mount `/var/run/docker.sock` vào service bình thường: nó có thể cho phép điều khiển rootful daemon.
- Không đẩy secret ra `docker logs` để “kiểm tra đúng nội dung”.
- Nếu cần revoke cấp tốc, không chỉ thay Swarm object; còn phải cập nhật credential bên dịch vụ thật.
- Sửa service image, entrypoint, placement hay task permissions đều là hành động có thể ảnh hưởng cách secret bị dùng.

### 5.1. Windows containers có sự khác biệt quan trọng

Windows containers **không có cơ chế tmpfs như Linux** cho Swarm secrets. Docker Docs nêu rằng secret có thể được lưu plaintext trong root filesystem của running Windows task container rồi được dọn khi container dừng. Nên bảo vệ Docker root volume bằng BitLocker theo hướng dẫn phù hợp.

Windows dùng directory/symlinks đặc thù, với mặc định tại `C:\ProgramData\Docker\secrets` hoặc `C:\ProgramData\Docker\configs`; **UID/GID/mode không được hỗ trợ như Linux**. Không chuyển ví dụ `/run/secrets` hoặc Linux file permissions nguyên xi sang Windows service.

## 6. Preflight: xác nhận đang ở Swarm manager của lab

Trước khi tạo object:

~~~bash
docker context show
docker version
docker info --format 'SwarmState={{.Swarm.LocalNodeState}} ControlAvailable={{.Swarm.ControlAvailable}}'
docker node ls
docker service ls
docker secret ls
docker config ls
~~~

Giải thích:

- `SwarmState=active`: daemon là thành viên của Swarm.
- `ControlAvailable=true`: thông thường daemon đóng vai trò manager có thể quản trị.
- `docker node ls` cần manager; worker có thể báo not a manager.
- Nếu `SwarmState=inactive`, không tự khởi tạo Swarm trên host có dữ liệu hoặc workload production.

**Yêu cầu lab:** một Docker Engine/Linux VM thử nghiệm có Swarm mode và manager được cấp quyền; có thể pull `alpine:3.21`. Nếu chưa có Swarm, nhờ người quản trị thiết lập **cluster lab riêng** theo tài liệu `docker swarm init` và địa chỉ advertise phù hợp, hoặc chỉ thực hiện phần đọc/thiết kế.

### 6.1. Chỉ dùng dữ liệu tổng hợp

Lab sử dụng prefix `swlab007_` và literal giả `demo-only-swarm-007-v1`. Đây **không phải credentials thật**. Trước khi thao tác, kiểm tra tên service, config và secret không thuộc ai khác:

~~~bash
docker service ls --filter name=swlab007_
docker secret ls --filter name=swlab007_
docker config ls --filter name=swlab007_
~~~

Nếu đã có object cùng tên, chọn prefix mới **nhất quán** trong mọi lệnh. Không xóa hoặc ghi đè object của người khác; các lệnh create sẽ từ chối tên trùng.

## 7. Tạo secret và config

### 7.1. Secret qua stdin

~~~bash
printf 'demo-only-swarm-007-v1\n' \
  | docker secret create swlab007_token_v1 -
~~~

Dấu `-` nghĩa là Docker CLI lấy bytes từ stdin. Ngoài lab, nội dung secret nên đến từ secret manager hoặc file được bảo vệ, **không đặt password thật trực tiếp vào command line, Git, logs hoặc CI YAML**.

~~~bash
docker secret ls --filter name=swlab007_
docker secret inspect swlab007_token_v1 \
  --format 'Name={{.Spec.Name}} ID={{.ID}}'
~~~

`docker secret inspect` trả metadata, **không cho lấy lại plaintext secret từ control plane**. Việc manager không hiển thị nội dung bằng inspect không bảo đảm manager bị xâm nhập không thể tổ chức một service để đọc secret.

### 7.2. Config qua stdin

~~~bash
printf 'version=1\nfeature_enabled=true\n' \
  | docker config create swlab007_settings_v1 -
~~~

~~~bash
docker config ls --filter name=swlab007_
docker config inspect swlab007_settings_v1 \
  --format 'Name={{.Spec.Name}} ID={{.ID}}'
~~~

Config có thể được inspect/đọc theo những cách khác với secret; đừng chứa dữ liệu nhạy cảm. Cả secret và config có giới hạn dữ liệu xấp xỉ **500 KB**; không phù hợp cho database dumps hoặc file lớn.

### 7.3. Nội dung hai object là bất biến

Không có quy trình đổi nội dung object `swlab007_token_v1` hoặc `swlab007_settings_v1` tại chỗ. Sửa **file local** đã dùng trong `create` cũng không làm Swarm object thay đổi. Để xoay vòng, tạo `v2`, cập nhật service spec và xóa v1 khi không còn reference.

## 8. Grant cho service bằng --secret và --config

Khi không có custom target, trên Linux:

~~~text
Secret: swlab007_token_v1
  → /run/secrets/swlab007_token_v1

Config: swlab007_settings_v1
  → /swlab007_settings_v1
~~~

Nhằm tránh phải sửa code mỗi khi rotate, chọn target ổn định:

~~~text
Secret source v1/v2 → /run/secrets/demo_token
Config source v1/v2 → /etc/swlab007-settings.ini
~~~

### 8.1. Tạo service với file owner/mode rõ ràng

~~~bash
docker service create \
  --name swlab007_reader \
  --replicas 1 \
  --user 10001:10001 \
  --restart-condition none \
  --secret source=swlab007_token_v1,target=demo_token,uid=10001,gid=10001,mode=0400 \
  --config source=swlab007_settings_v1,target=/etc/swlab007-settings.ini,uid=10001,gid=10001,mode=0444 \
  alpine:3.21 \
  sh -c '
    if test -s /run/secrets/demo_token && test -r /run/secrets/demo_token; then
      echo "secret file readable; content intentionally hidden"
    else
      echo "secret missing or unreadable" >&2; exit 1
    fi
    if test -r /etc/swlab007-settings.ini; then
      grep "^version=" /etc/swlab007-settings.ini
    else
      echo "config missing or unreadable" >&2; exit 1
    fi
    sleep 3600
  '
~~~

Đây là **lệnh thay đổi Swarm cluster**, chỉ chạy trong lab sau khi xác nhận hai objects đã tạo. `--user 10001:10001` kết hợp secret owner/mode `10001:10001,0400` để ứng dụng không cần root đọc secret. Config không nhạy cảm nên ví dụ dùng `0444`.

**Chú ý:** Docker Docs mô tả default Linux mode thường là `0444`, không phải “secret chỉ root mới đọc”. `uid`, `gid`, `mode` giúp hạn chế quyền **bên trong task container**, nhưng process đã được cấp secret vẫn có thể đọc đúng những file cần dùng. Không dùng `chmod 777` hay `--privileged` để khắc phục lỗi quyền một cách đại trà.

### 8.2. Target và source không giống nhau

Trong CLI `--secret source=swlab007_token_v1,target=demo_token`, `source` là tên object trong Swarm và `target` là **tên file** đặt dưới `/run/secrets/` trên Linux. Với config, `target=/etc/swlab007-settings.ini` là **đường dẫn file tuyệt đối**.

Một service khác chỉ có secret object ở manager nhưng không được grant sẽ **không có** file tại `/run/secrets/demo_token` vì trùng path tên. File tồn tại theo task mount, không phải theo namespace Docker DNS.

## 9. Kiểm chứng service và task mà không in secret

Trên Swarm manager:

~~~bash
docker service ls --filter name=swlab007_reader
docker service ps --no-trunc swlab007_reader

docker service inspect swlab007_reader \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'

docker service inspect swlab007_reader \
  --format 'Configs={{json .Spec.TaskTemplate.ContainerSpec.Configs}}'

docker service logs --tail 30 swlab007_reader
~~~

Kết quả log của task đang chạy bình thường được kỳ vọng như:

~~~text
secret file readable; content intentionally hidden
version=1
~~~

**Không cần in nội dung secret để chứng minh app có quyền đọc file.** Phần inspect chỉ cho biết `SecretID`/`SecretName`, target path, UID/GID/mode hoặc những references cấu hình tương đương; nó không đưa secret raw bytes ra một lệnh `docker secret inspect`.

### 9.1. Kiểm tra quyền file ở đúng node

~~~bash
docker service ps --no-trunc swlab007_reader

# Lệnh sau chỉ xem container của daemon hiện tại, không phải toàn cluster
docker ps --filter label=com.docker.swarm.service.name=swlab007_reader \
  --format 'ID={{.ID}} Name={{.Names}}'
~~~

Nếu task nằm trên **node hiện tại** và đã xác minh ID:

~~~bash
docker exec CONTAINER_ID \
  sh -c 'id; ls -l /run/secrets/demo_token /etc/swlab007-settings.ini'
~~~

`CONTAINER_ID` là placeholder. Lệnh chỉ in metadata, không in secret. Trong cluster nhiều nodes, manager không thể `docker exec` từ xa vào một task ở worker khác bằng local Engine API; phải dùng đúng daemon/node và tuân thủ phân quyền chẩn đoán.

### 9.2. Secret không xuất hiện trong image

Secret là **runtime mount** cấp cho Swarm task, không được COPY vào image layer. Không tạo một `docker commit` thử nghiệm với task chứa secret thật; dù Swarm mount không được đưa vào image theo thiết kế, chính ứng dụng có thể đã copy secret vào writable layer, logs hoặc cache.

Nếu file từ secret còn xuất hiện trong image được build hoặc trong artifact backup, cần điều tra **application behavior**, không được tuyên bố “Docker secrets bị hỏng” chỉ từ việc nhìn thấy một bản sao ngoài mount.

### 9.3. Một task đọc file, nhiều tasks có thể cùng được grant

Khi scale service:

~~~bash
# Có tác động cluster, chỉ trong lab và nếu đủ tài nguyên
docker service scale swlab007_reader=2
docker service ps swlab007_reader
~~~

Mỗi task replica có thể đọc secret/config được grant theo cùng service spec. **Không có nghĩa Swarm ghi secret vào một volume dùng chung giữa replicas.** Mỗi task được cung cấp mount riêng; đây là lý do giải pháp phù hợp hơn việc đồng bộ host paths thủ công tới từng worker.

Trong thực tế, task có thể bị scheduler thay trên node khác bất kỳ lúc nào. Giữ credential riêng khỏi image giúp scale/replace mà không build lại image, nhưng không biến một ứng dụng stateful thành hệ thống HA chỉ nhờ `--replicas=2`.

## 10. Vòng đời object: tạo, grant, revoke, xóa

~~~mermaid
flowchart LR
    C["Create secret/config object"] --> O["Object bất biến trong Swarm"]
    O --> G["Grant vào service task template"]
    G --> T["Scheduler tạo task"]
    T --> M["Task mount file"]
    M --> U["service update: add/rm references"]
    U --> N["Task mới theo spec mới"]
    N --> STOP["Task cũ ngừng và mount gỡ"]
    STOP --> RM["Object cũ không còn references thì mới xóa"]
~~~

Bảng lệnh:

| Thao tác | Secrets | Configs |
| --- | --- | --- |
| Tạo object | `docker secret create` | `docker config create` |
| List object | `docker secret ls` | `docker config ls` |
| Inspect metadata | `docker secret inspect` | `docker config inspect` |
| Grant khi tạo service | `docker service create --secret` | `docker service create --config` |
| Grant thêm khi update | `docker service update --secret-add` | `docker service update --config-add` |
| Bỏ grant | `docker service update --secret-rm` | `docker service update --config-rm` |
| Xóa object | `docker secret rm` | `docker config rm` |

**Không có thao tác đổi trực tiếp bytes của một secret/config object đã tạo.** Trong giai đoạn rollout, một phần tasks có thể vẫn dùng v1, phần còn lại dùng v2; đừng vô hiệu hóa v1 quá sớm nếu ứng dụng chưa chuyển hết.

### 10.1. Tại sao xóa object có thể bị từ chối?

~~~text
secret 'swlab007_token_v1' is in use by ... service
~~~

Đây thường là cơ chế bảo vệ **object đang được service tham chiếu**, không phải lỗi permissions của Unix filesystem. Cần:

1. Xác nhận service references của object.
2. Cập nhật hoặc gỡ service để bỏ reference theo change plan.
3. Đợi rollout hội tụ, xác minh task mới.
4. Sau khi không còn reference, xóa object nếu retention/rollback policy cho phép.

**Không xóa service production chỉ để Docker cho xóa secret.**

## 11. Xoay vòng secrets: thay source, giữ target

Để không phải sửa application code mỗi lần đổi credential, dùng tên object có phiên bản và **file target ổn định**:

~~~text
Swarm source 1: swlab007_token_v1  ──┐
                                     ├── /run/secrets/demo_token
Swarm source 2: swlab007_token_v2  ──┘
                (chọn một theo mỗi task spec)
~~~

### 11.1. Tạo secret v2 của lab

~~~bash
printf 'demo-only-swarm-007-v2\n' \
  | docker secret create swlab007_token_v2 -
~~~

Lưu ý: trong môi trường thực, tạo secret v2 có thể **cần tạo credential mới trước ở database/provider**. Docker không tự tạo password của ứng dụng và không tự sửa quyền IAM bên hệ thống đích.

### 11.2. Update service chỉ thay secret

~~~bash
docker service update \
  --secret-rm swlab007_token_v1 \
  --secret-add source=swlab007_token_v2,target=demo_token,uid=10001,gid=10001,mode=0400 \
  --update-parallelism 1 \
  --update-delay 5s \
  --update-failure-action pause \
  swlab007_reader
~~~

Lệnh thay **service spec** và Swarm sẽ tạo tasks mới theo rolling strategy. Nó không chỉnh bytes của file v1 và không thực hiện “hot swap” trong process cũ.

Nếu có lỗi khi update:

~~~bash
docker service ps --no-trunc swlab007_reader
docker service inspect swlab007_reader \
  --format 'UpdateStatus={{json .UpdateStatus}}'
docker service logs --tail 100 swlab007_reader
~~~

Khi `--update-failure-action pause`, quá trình rollout có thể dừng tại task lỗi để người vận hành điều tra. Phải đọc trạng thái, không suy “CLI trả exit code 0” là mọi replicas đã healthy.

### 11.3. Ba giai đoạn rotation thật

| Giai đoạn | Hệ thống đích (ví dụ DB/API) | Swarm service | Yêu cầu |
| --- | --- | --- | --- |
| Chuẩn bị | Tạo/cho phép credential v2, giữ v1 nếu policy cho phép | Vẫn dùng v1 | Cả hai có thể cùng hợp lệ |
| Chuyển | Bảo đảm v2 hoạt động | Grant v2, replace tasks từng bước | Health/readiness, traffic, logs |
| Thu hồi | Thu hồi credential v1 sau khi không còn client cần | Xóa reference v1, giữ rollback policy | Đánh giá rollback/downtime |

Nếu hệ thống đích **chỉ hỗ trợ một credential tại một thời điểm**, cần có kế hoạch maintenance và update order phù hợp; Swarm secret rotation **không tự đảm bảo zero downtime**.

### 11.4. Vì sao rollback cần xét v1?

~~~bash
# Chỉ khi được phê duyệt trong môi trường tương ứng
docker service rollback swlab007_reader
~~~

Rollback có thể khôi phục service spec trước đó, bao gồm secret references v1. Nhưng nếu password/token v1 đã bị revoke, rollback container **không** làm credential v1 sống lại.

Trong incident thu hồi credential do bị lộ, **không** tái cho phép credential cũ chỉ để rollout thuận tiện. Phải có image/config/credential fallback đáp ứng security policy.

## 12. Xoay vòng configs: object mới và tập tin đích ổn định

Tạo config v2:

~~~bash
printf 'version=2\nfeature_enabled=false\n' \
  | docker config create swlab007_settings_v2 -
~~~

Sau đó update:

~~~bash
docker service update \
  --config-rm swlab007_settings_v1 \
  --config-add source=swlab007_settings_v2,target=/etc/swlab007-settings.ini,uid=10001,gid=10001,mode=0444 \
  --update-parallelism 1 \
  --update-delay 5s \
  --update-failure-action pause \
  swlab007_reader
~~~

Kiểm tra:

~~~bash
docker service ps --no-trunc swlab007_reader
docker service inspect swlab007_reader \
  --format 'Configs={{json .Spec.TaskTemplate.ContainerSpec.Configs}}'
docker service logs --tail 50 swlab007_reader
~~~

Kỳ vọng task mới in:

~~~text
secret file readable; content intentionally hidden
version=2
~~~

**Nếu ứng dụng chỉ nạp config lúc startup, thay config object không làm process đang chạy đọc lại file ngay.** Việc thay task thường giúp ứng dụng khởi động từ cấu hình mới, nhưng cần kiểm tra `service update`, health/readiness và version thực sự được process sử dụng.

### 12.1. Có thể thay secret và config trong một lần update

Sau khi đã tạo cả v2 objects, có thể phối hợp thay references trong **một thay đổi service spec** thay vì hai lần thay tasks:

~~~bash
# Mẫu dùng khi service hiện còn tham chiếu cả hai v1 objects
docker service update \
  --secret-rm swlab007_token_v1 \
  --secret-add source=swlab007_token_v2,target=demo_token,uid=10001,gid=10001,mode=0400 \
  --config-rm swlab007_settings_v1 \
  --config-add source=swlab007_settings_v2,target=/etc/swlab007-settings.ini,uid=10001,gid=10001,mode=0444 \
  --update-parallelism 1 \
  --update-failure-action pause \
  swlab007_reader
~~~

**Không chạy ngay sau hai bước lab 11 và 12:** lúc đó service đã dùng v2, không còn references v1 để xóa. Đây là **phương án thay thế** nếu muốn phối hợp chuyển secret và config chỉ trong một service update.

Cập nhật nhiều object cùng lúc cần đảm bảo tương thích giữa chúng, chẳng hạn app v2 cần config schema v2 và credential v2. Đừng gộp thay đổi không liên quan khiến điều tra lỗi khó hơn.

### 12.2. Config versioning và tiêu chuẩn đặt tên

Tên gợi ý:

~~~text
payments_db_password_202611
payments_app_settings_20261130
web_tls_key_2026q4
nginx_config_v18
~~~

Tránh đưa **giá trị secret** vào object name/labels. Chỉ đặt metadata đủ quản trị: service owner, môi trường, phiên bản, thay đổi liên quan và lịch trình revoke.

### 12.3. Templated configs có những trường hợp đặc biệt

Swarm configs có khả năng dùng `--template-driver golang` trong môi trường hỗ trợ; nội dung template có thể được render theo context khi task container được tạo.

~~~bash
# Mẫu chỉ khi đã chuẩn bị file template có nội dung hợp lệ
docker config create \
  --template-driver golang \
  app_config_template_v1 \
  /path/to/app-config.tmpl
~~~

Không dùng template để in secret ra config. **Config templates không phải external secret manager**, và metadata/env được đưa vào template có nguy cơ hiển thị. Tính năng này cũng không thay đổi nguyên tắc immutable object.

## 13. Khi ứng dụng thực tế đọc secrets/configs

### 13.1. Ứng dụng tự đọc file

Ví dụ Python đọc secret nhưng **không in nội dung**:

~~~python
from pathlib import Path

secret_path = Path("/run/secrets/db_password")
config_path = Path("/etc/myapp/settings.ini")

db_password = secret_path.read_text(encoding="utf-8").rstrip("\n")
app_config = config_path.read_text(encoding="utf-8")

if not db_password:
    raise RuntimeError("Database password file is empty")

# db_password chỉ được dùng để tạo kết nối DB an toàn,
# không đưa vào logs, metrics, exception text.
~~~

`rstrip("\n")` trong code là ví dụ xử lý newline cuối file. **Không xóa whitespace tùy tiện trong credentials thật**: một số hệ thống coi dấu cách/newline là một phần credential; cách parse phải theo đặc tả secret format.

### 13.2. Một số image hỗ trợ biến *_FILE

Ví dụ mô hình:

~~~yaml
environment:
  DB_PASSWORD_FILE: /run/secrets/db_password
~~~

Tuy nhiên, **`DB_PASSWORD_FILE` không phải biến chuẩn của Docker**; phải kiểm tra image/entrypoint app có hỗ trợ đúng biến này hay không. MySQL, MariaDB, Postgres hoặc ứng dụng tùy chỉnh có thể dùng tên khác hoặc không hỗ trợ.

### 13.3. DB password và TLS certificate có vòng đời khác

- **DB password:** thay secret file không tự sửa mật khẩu của user trong database. Với một số DB official images, environment `*_FILE` chỉ áp dụng **khi khởi tạo data directory lần đầu**; DB data đã tồn tại vẫn giữ credential được lưu trong database.
- **TLS certificate/private key:** web server có thể chỉ đọc lúc startup, cần reload hoặc task restart, và cần certificate chain/key khớp.
- **OAuth/API token:** provider có thể hỗ trợ overlap thời gian giữa hai tokens hoặc revoke tức thời, ảnh hưởng update/rollback strategy.
- **Feature config:** app có thể cần restart hoặc hỗ trợ hot reload theo semantics riêng.

**Swarm quản lý phân phối file, không quản lý semantics của ứng dụng nhận file.**

## 14. Docker Stack: khai báo secrets/configs trong Compose-like YAML

Docker Swarm có `docker stack deploy` dùng file Compose-compatible để quản trị **Swarm services**. Một mẫu có **objects đã tạo trước và khai báo `external: true`**:

~~~yaml
services:
  api:
    image: alpine:3.21
    user: "10001:10001"
    command:
      - sh
      - -c
      - 'test -r /run/secrets/demo_token && grep "^version=" /etc/swlab007-settings.ini && sleep 3600'
    secrets:
      - source: app_token
        target: demo_token
        uid: "10001"
        gid: "10001"
        mode: 0400
    configs:
      - source: app_settings
        target: /etc/swlab007-settings.ini
        uid: "10001"
        gid: "10001"
        mode: 0444
    deploy:
      replicas: 1
      update_config:
        parallelism: 1
        order: stop-first
        failure_action: pause

  observer:
    image: alpine:3.21
    command: ["sh", "-c", "cat /public-settings.ini; sleep 3600"]
    configs:
      - source: app_settings
        target: /public-settings.ini
    deploy:
      replicas: 1

secrets:
  app_token:
    external: true
    name: swlab007_token_v2

configs:
  app_settings:
    external: true
    name: swlab007_settings_v2
~~~

Lưu làm `swlab007-stack.yml` trong một thư mục **lab riêng**. Các references `swlab007_token_v2` và `swlab007_settings_v2` phải đã tồn tại trên **đúng Swarm**. Ở đây:

- `api` có secret và config.
- `observer` **chỉ** được cấp config, không có secret.
- `source: app_token` là **key logic trong YAML**, ánh xạ tới object Swarm `name: swlab007_token_v2`.
- `target: demo_token` quyết định filename của secret trong task Linux.
- `deploy.update_config` quản lý cách thay tasks theo service update.
- Các files mặc định là read-only, writable mode bits trong khai báo không biến chúng thành writable.
- `alpine:3.21` là image demo; production cần image digest/signature và ứng dụng thực.

### 14.1. Kiểm tra YAML trước khi deploy

~~~bash
docker stack config --compose-file swlab007-stack.yml
~~~

Lệnh đánh giá cấu hình đầu vào, nhưng **không chứng minh objects external có tồn tại trên manager hoặc task sẽ chạy được**. Kiểm tra thêm:

~~~bash
docker secret inspect swlab007_token_v2 \
  --format '{{.Spec.Name}}'
docker config inspect swlab007_settings_v2 \
  --format '{{.Spec.Name}}'
~~~

### 14.2. Deploy stack trên Swarm manager lab

~~~bash
docker stack deploy \
  --compose-file swlab007-stack.yml \
  swlab007

docker stack services swlab007
docker stack ps --no-trunc swlab007

docker service inspect swlab007_api \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'

docker service inspect swlab007_observer \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'
~~~

`swlab007_api` và `swlab007_observer` là tên dự kiến khi `docker stack deploy` đặt prefix stack. Dữ liệu xuất từ `docker service inspect` chứng minh service spec grant references, **không chứng minh service không có lỗ hổng hoặc process không tự rò rỉ dữ liệu**.

### 14.3. Stack deploy khác docker compose up

| Tác vụ | `docker stack deploy` | `docker compose up` |
| --- | --- | --- |
| Đích | Swarm services qua manager | Containers và networks trên Docker Engine/context |
| Secrets | Swarm secret objects | Có thể là file bind mounts/local Compose mechanism |
| Configs | Swarm configs | Cơ chế Compose/runtime tương ứng, không đồng nhất |
| Scheduling | Swarm tasks trên các nodes | Một Docker Engine/Compose deployment |
| `deploy.replicas` | Swarm scheduler | Một số Compose options có hỗ trợ khác nhau |
| `build:` | **Không build image trong stack deploy** | Có thể build image qua Compose |
| `depends_on` | Không phải cơ chế startup-order của Swarm | Compose có behavior riêng |
| Truy cập manager | Cần | Không yêu cầu Swarm manager |
| Quyền file cho `secrets.file` | Swarm task secret/config grant | Compose local file bind-mount có thể không honor uid/gid/mode |

Để stack chạy, **image phải tồn tại trong registry mà các nodes có thể pull** hoặc có mặt đúng nơi cần. `docker stack deploy` không thay thế `docker buildx build --push`. Lab dùng public Alpine nên không cần build trước.

### 14.4. Có thể khai báo file làm source khi deploy stack

Một stack file khác có thể định nghĩa:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt

configs:
  nginx_config:
    file: ./nginx.conf
~~~

`docker stack deploy` tạo **Swarm objects** từ local files khi stack được deploy; còn với `external: true` thì dùng object đã có và fail nếu nó thiếu. Source files ở **máy đang chạy CLI deploy**, không phải file path mà worker tự truy cập sau này.

**Đừng commit `./secrets/db_password.txt` vào repository.** Với credentials thật, ưu tiên CI secret manager + Swarm create/rotation process được audit; làm rõ ai quản lý lifecycle object nếu stack tự tạo.

### 14.5. Không giả định mọi tính năng Compose chạy trong Swarm

`docker stack deploy` hỗ trợ **tập con/phiên bản** của Compose schema; những tính năng mới dành riêng `docker compose` có thể bị bỏ qua hoặc không tương thích. Đặc biệt, top-level secret nguồn `environment:` của Compose **không được hỗ trợ bởi `docker stack deploy`** theo tài liệu.

Ví dụ **chỉ phù hợp Compose local ở phiên bản hỗ trợ**, không chuyển nguyên sang stack:

~~~yaml
secrets:
  token:
    environment: MY_TOKEN
~~~

Dùng source file được quản lý hoặc external Swarm secret object thay thế. Luôn xem warnings khi `docker stack deploy`, không nghĩ `docker compose config` pass là Swarm stack sẽ hoạt động y hệt.

## 15. Rolling update và zero-downtime: các giả định cần kiểm chứng

Thay service secret/config reference **có thể làm task bị thay thế**. Một policy như:

~~~text
replicas = 3
parallelism = 1
order = stop-first
delay = 5s
failure_action = pause
~~~

sẽ ảnh hưởng đến số replicas sẵn sàng và thời gian rollout. Với `stop-first`, Swarm có thể dừng task cũ rồi mới start task mới, nên **không bảo đảm zero downtime** nếu service có ít replicas hoặc startup lâu.

`start-first` có thể giúp giảm gián đoạn nhưng tạo **chồng lấn tasks**: phải kiểm tra port-binding constraints, volume locking, database migrations, network capacity và credential overlap trước khi bật.

### 15.1. Secret đã revoke có thể vẫn được dùng trong task cũ

Task đang chạy, đặc biệt trên worker mất liên lạc manager, có thể tiếp tục truy cập file đã được cấp cho tới khi task dừng/unmount. Tách bạch:

- **Revoke grant ở Swarm service spec:** ngăn cấp cho task mới theo spec đã cập nhật.
- **Revoke credential ở hệ thống đích:** làm password/token/certificate không còn được chấp nhận theo hệ thống xác thực.
- **Stop/rotate task:** chuyển workloads sang version mới và chấm dứt process giữ secret cũ.

Một thay đổi không tự thay thế hai bước còn lại. Với incident lộ token, cần chính sách **fail-closed** và response có chủ đích thay vì chờ rollout tự kết thúc.

### 15.2. Audit rollout và healthchecks

~~~bash
docker service ps --no-trunc swlab007_reader
docker service inspect swlab007_reader \
  --format 'UpdateStatus={{json .UpdateStatus}}'
docker service inspect swlab007_reader \
  --format 'Spec={{json .Spec.TaskTemplate.ContainerSpec}}'
~~~

Trường `Spec` có thể bao gồm **environment variables/metadata**. Chỉ chạy command dump toàn spec ở môi trường được phép và rà soát trước khi chia sẻ log; không gán `DB_PASSWORD` trực tiếp vào env trong service thật.

Healthcheck nên đo một chức năng có ích nhưng **không in secret** hoặc gửi credentials vào URL query string.

## 16. Thiết kế least-privilege cho service tasks

Bắt đầu từ câu hỏi **service thật sự cần gì?**

| Service | Secret cần grant | Config cần grant | Không nên grant |
| --- | --- | --- | --- |
| `api` | Token DB riêng cho role API | App settings | Root DB password, cert của service khác |
| `proxy` | TLS private key và certificate khi bảo mật phù hợp | Reverse-proxy config | DB credentials |
| `worker` | Queue credential riêng | Worker settings | HTTPS proxy private key |
| `metrics` | Chỉ token scrape nếu hệ thống yêu cầu | Metrics config | Application DB password |
| `migration-job` | Credential được cấp thời hạn theo migration | Migration flags | Credential giữ vĩnh viễn sau job |

**Cùng Swarm network không phải cùng quyền secret.** Hạn chế tại service spec, giảm capabilities, chạy non-root khi có thể, không mount Docker socket, bảo vệ manager/worker hosts và tránh đặt secret vào environment hoặc image.

### 16.1. Target path và quyền Linux

Khi service chạy non-root:

~~~text
process user: 10001:10001
secret file:   /run/secrets/demo_token
owner/mode:    10001:10001, 0400
config file:   /etc/swlab007-settings.ini
mode:          0444
~~~

Nếu secret mount vẫn ở `root:root 0400`, app UID 10001 có thể nhận `Permission denied`. Sửa **UID/GID/mode của grant theo policy**, không `chmod` trực tiếp file read-only được Swarm mount.

### 16.2. Permissions và object metadata là hai khái niệm khác

`mode=0400` kiểm soát OS file read permission trong task; nó không quyết định **ai có thể gọi `docker service update` để grant object**. Quyền CLI/API manager còn phải được kiểm soát riêng (quản trị viên, CI credentials, network access, audit).

### 16.3. Tránh in bí mật vào logs hoặc health output

Những anti-pattern:

~~~bash
# Các ví dụ KHÔNG ĐƯỢC dùng với secret thật:
docker exec CONTAINER_ID cat /run/secrets/db_password
set -x
echo "$DB_PASSWORD"
~~~

Giải pháp an toàn là kiểm tra file exists/size/permissions, kiểm thử kết nối thực với redacted errors và ghi audit sự kiện thay phiên bản. **Không đưa nội dung token/password vào CI stdout, JSON log, crash reporter, metrics label hoặc command argument**.

## 17. Windows tasks: những điểm phải thiết kế riêng

Swarm secrets và configs có hỗ trợ Windows services, nhưng **không giả định giống Linux**:

- Không có RAM-disk/tmpfs tương đương để lưu decrypted secrets như Linux.
- Docker Docs ghi nhận secrets trong running Windows containers có thể tồn tại dạng plaintext trên container root filesystem, được loại bỏ khi container stop.
- Nên bật BitLocker cho volume Docker root phù hợp để bảo vệ dữ liệu at rest.
- Windows dùng `C:\ProgramData\Docker\secrets` và `C:\ProgramData\Docker\configs` theo cơ chế internal directories/symlinks; đừng hard-code internal implementation paths.
- UID/GID/mode Linux cho secrets/configs **không áp dụng** theo cách Linux.
- Windows task identity/ACL và khả năng đọc secret phải kiểm tra với đúng user/system permissions.
- Windows app phải đọc target path Windows; `/run/secrets/... ` không phải đường mặc định.

Các ví dụ lab Linux Alpine/`--user 10001` trong bài **không chuyển nguyên dạng** thành Windows service.

## 18. Xóa lab có kiểm soát và giữ rollback window

Sau khi đã xác nhận service/stack chỉ thuộc lab, thứ tự dọn:

~~~bash
# 1. Dừng service tạo bằng docker service create (chỉ của lab)
docker service rm swlab007_reader

# 2. Nếu đã deploy stack lab độc lập thì dừng stack đó
docker stack rm swlab007

# 3. Xác nhận không còn service nào dùng objects
docker service ls --filter name=swlab007_
docker secret ls --filter name=swlab007_
docker config ls --filter name=swlab007_
~~~

Chỉ sau khi **không còn service references**, các lệnh sau mới được dùng để xóa objects giả **do chính lab tạo**:

~~~bash
docker secret rm swlab007_token_v1 swlab007_token_v2
docker config rm swlab007_settings_v1 swlab007_settings_v2
~~~

Lệnh `docker stack rm` có thể xóa objects **do chính stack tạo/quản lý**, trong khi external objects có lifecycle độc lập; không dựa vào giả định mọi config/secret đều được xóa cùng stack. Chờ tasks terminate và kiểm tra reference trước khi xóa.

**Trên production:** có retention/rollback window, kiểm tra mọi services còn dùng secret/config, backup và audit. Không dùng `docker swarm leave --force` để dọn một bài thực hành trên host chung; thao tác ấy có thể gây hỏng/gián đoạn cluster.

## 19. Triệu chứng và hướng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Bước đọc/kiểm tra đầu tiên |
| --- | --- | --- |
| `This node is not a swarm manager` | CLI trỏ worker, không phải manager | `docker context show`, `docker info .Swarm` |
| `This node is not a swarm manager` dù đã login đúng host | Daemon khác/context khác, role thay đổi | `docker node ls` tại manager được cấp quyền |
| `This node is not a swarm manager` với `docker secret ls` | Secret admin command cần manager | Kiểm tra Swarm membership/role |
| `This node is not part of a swarm` | Swarm mode inactive | `docker info`; dùng lab cluster riêng |
| `secret not found` khi service create/update | Sai object name/cluster, chưa tạo | `docker secret ls`, `docker context show` |
| `config not found` khi service deploy | Sai external object name | `docker config ls`, stack YAML mapping |
| `secret already exists` | Name immutable object bị trùng | Liệt kê objects, tạo tên version mới |
| `config already exists` | Chỉnh file local không cập nhật object | Tạo config version mới, đổi reference |
| `secret is in use by service` khi rm | Service spec còn tham chiếu | `docker service inspect` và remove grant trước |
| `config is in use by service` khi rm | Service còn grant | `--config-rm`, rollout rồi cleanup |
| App không thấy `/run/secrets/demo_token` | Target name sai hoặc service không được grant | `service inspect .Spec.TaskTemplate.ContainerSpec.Secrets` |
| App đọc `/run/secrets/token_v1` nhưng chỉ có `demo_token` | Nhầm source và target | Xem service spec, sửa app/file path |
| Secret file Permission denied | Non-root user khác UID/GID/mode | `docker service inspect`, `ls -l`, `id` ở đúng task |
| Config file Permission denied | Target/mode, parent path, LSM | Inspect configs, read-only runtime checks |
| Config file không thay dù source file local đã sửa | Swarm config là immutable snapshot | Create v2, service update |
| Task mới chạy nhưng ứng dụng vẫn dùng v1 | App cache, source/target sai, external credential chưa đổi | App reload semantics, service spec, service logs |
| Rolling update dừng tại `paused` | Task mới fail/healthcheck timeout | `service inspect .UpdateStatus`, `service ps --no-trunc` |
| Stack `observer` cũng có secret | Stack YAML vô tình grant rộng | Review `services.observer.secrets`, inspect service |
| `docker ps` manager không thấy task | Task đặt trên worker node khác | `docker service ps`, node column |
| `docker exec` không thấy container ID | CLI dùng daemon khác node task | SSH/context đúng node, xác minh ID |
| `docker compose up` có `secrets.file` nhưng không thấy Swarm object | Local Compose dùng cơ chế khác | So `compose up` vs `stack deploy` |
| `docker stack deploy` báo không hỗ trợ secret `environment:` | Compose-only feature | Dùng `file:` hoặc `external:` |
| Stack báo `build` unsupported/ignored | Swarm stack không build image | Push image tới registry trước |
| Task không pull được image trên worker | Image chưa ở registry/quyền registry | `docker service ps --no-trunc`, registry access |
| Secret file tồn tại nhưng DB không nhận password mới | Credential ở DB chưa được thay | Kiểm tra backend account rotation |
| Task cũ tiếp tục dùng v1 khi network partition | Worker còn dữ liệu đã cấp | Xem node state, external revoke policy |
| Secret từ Swarm bị thấy trong app log | App hoặc startup script đã in secret | Ngừng tiết lộ, redact, rotate credential |
| Config chứa một token trong output inspect | Phân loại nhầm secret thành config | Di chuyển sang secret và rotate credential |
| Windows service không có `/run/secrets` | Windows khác Linux | Xem Windows target paths/ACL và docs |
| Windows UID/GID/mode không hoạt động | Các Linux attrs bị bỏ qua | Dùng Windows security model |
| `service logs` trống | Driver/log config hoặc process chưa log | `service ps`, node logs, app behavior |
| Xóa stack nhưng external object vẫn còn | `external: true` không thuộc stack lifecycle | Kiểm tra references rồi xóa object riêng |
| Không xóa được secret cũ sau rotation | Một service khác còn reference v1 | Liệt kê service specs theo quyền, phối hợp owners |

### 19.1. Quy trình read-only trong incident

~~~bash
# A. Đúng manager và swarm?
docker context show
docker version
docker info --format 'Swarm={{.Swarm.LocalNodeState}} Manager={{.Swarm.ControlAvailable}}'

# B. Objects có tồn tại?
docker secret ls
docker config ls

# C. Service spec grant những gì?
docker service inspect TEN_SERVICE \
  --format 'Secrets={{json .Spec.TaskTemplate.ContainerSpec.Secrets}}'
docker service inspect TEN_SERVICE \
  --format 'Configs={{json .Spec.TaskTemplate.ContainerSpec.Configs}}'

# D. Task đang chạy ở node nào, có lỗi gì?
docker service ps --no-trunc TEN_SERVICE
docker service inspect TEN_SERVICE \
  --format 'UpdateStatus={{json .UpdateStatus}}'

# E. Chỉ lấy logs đã được kiểm soát/redact
docker service logs --tail 100 TEN_SERVICE
~~~

Thay `TEN_SERVICE` bằng tên service thật, không chạy với placeholder. Những lệnh này chỉ đọc cluster state, nhưng **vẫn có thể hiển thị endpoint, image names, labels hoặc environment metadata nhạy cảm**. Không chia sẻ raw output khi chưa rà soát nội dung.

### 19.2. Cây chẩn đoán

~~~mermaid
flowchart TD
    A["Task không đọc được secret/config"] --> M{"Đang ở Swarm manager?"}
    M -->|Không| CTX["Docker context / manager role"]
    M -->|Có| OBJ{"Source object tồn tại?"}
    OBJ -->|Không| MAKE["Kiểm tra version / external source"]
    OBJ -->|Có| GRANT{"Service spec grant đúng object?"}
    GRANT -->|Không| SP["Sửa service/stack declaration"]
    GRANT -->|Có| TASK{"Task mới đã chạy đúng node?"}
    TASK -->|Không| PS["docker service ps / rollout errors"]
    TASK -->|Có| FILE{"File path + UID/GID/mode đúng?"}
    FILE -->|Không| PERM["Sửa target/file ownership theo policy"]
    FILE -->|Có| APP{"Ứng dụng đã reload credentials/config?"}
    APP -->|Không| RESTART["Kiểm tra startup/reload và backend rotation"]
    APP -->|Có| OK["Test kết nối, log redaction và release readiness"]
~~~

Điều tra theo thứ tự trên để không nhầm **Swarm object không tồn tại** với **application path sai**, cũng không nhầm **file mount thành công** với **credential thật ở DB đã được đổi**.

## 20. Những tình huống sản xuất thường gặp

### 20.1. Cấp TLS key cho reverse proxy

Một reverse proxy cần private key/certificate và cấu hình listener:

~~~text
Service gateway:
  secret gateway_tls_key_2026q4 → /run/secrets/tls.key
  secret gateway_tls_cert_2026q4 → /run/secrets/tls.crt
  config gateway_nginx_v18 → /etc/nginx/conf.d/default.conf
~~~

Thực tế, public TLS certificate có thể không nhạy cảm nhưng private key **bắt buộc được bảo vệ**. Docker secret không thay CA policy, revocation, validation hostname/SAN, TLS configuration hoặc mTLS giữa các services.

Nếu Nginx cần reload, chọn rolling task update hoặc cơ chế reload được cấp quyền; không nghĩ việc tạo một secret v19 tự làm task đang chạy dùng nó.

### 20.2. Database password: nhất quán giữa client và backend

Giả sử API đang dùng `db_password_v1`:

1. Tạo credential v2 trong database theo cơ chế database hỗ trợ.
2. Tạo Swarm secret v2 từ nguồn bảo mật.
3. Cấp service API quyền dùng v2; giữ v1 được chấp nhận trong giai đoạn chuyển nếu chính sách cho phép.
4. Theo dõi task update, connection pool, retry và lỗi xác thực.
5. Thu hồi v1 tại database khi không còn client cũ cần.
6. Xóa Swarm secret v1 sau thời gian rollback và khi không còn service references.

**Không kết luận đã xoay vòng database password chỉ vì `docker secret ls` có object mới**. DB có thể lưu mật khẩu trong dữ liệu bền vững và không tự cập nhật từ file `*_FILE` khi service DB được restart.

### 20.3. Một worker bị cô lập khỏi manager

Task có thể tiếp tục đọc secret đã cấp khi node disconnected. Việc CI chạy `docker service update --secret-rm` trên manager không lập tức xóa mọi khả năng sử dụng secret cũ ở worker mất liên lạc.

Runbook incident cần phân biệt:

- Thu hồi identity/credential tại external provider.
- Khôi phục hoặc cô lập worker node.
- Drain/redeploy tasks an toàn khi kết nối phục hồi.
- Đánh giá node compromise và forensic evidence.
- Audit các service specs và secret grants sau sự cố.

### 20.4. Developer thấy secrets hoạt động với compose up nhưng không với stack deploy

`docker compose up` và `docker stack deploy` đều có các trường `secrets`, nhưng:

- Nguồn `environment:` thuộc Compose hiện đại **không hỗ trợ** cho Swarm stack deployment.
- Compose local file secret có thể được bind mount và bỏ qua `uid`/`gid`/`mode` theo loại source.
- Stack yêu cầu image đã pull/push được ở cluster nodes.
- Một số Compose keys không có hiệu lực trên stack.
- Stack tạo/quản lý Swarm objects hoặc tham chiếu external objects, không chỉ file path local.

Do đó cần test trên **Swarm staging** có nodes, OS và Engine versions tương tự production; không dùng `docker compose config` thay cho `docker stack config`.

## 21. Những giả định không nên đưa vào thiết kế bảo mật

### 21.1. “Secret nằm ở tmpfs nên không thể lộ”

Sai. Secret nằm trong file mount in-memory **trên Linux task**, nhưng app có thể in ra log, đưa vào network, dùng trong shell args hoặc chép vào persistent storage. Bộ nhớ, host admin, dump hoặc cấu hình Windows vẫn cần kiểm soát riêng.

### 21.2. “Config lưu trong Raft mã hóa nên dùng được cho password”

Sai. Config không có cùng semantics secret file tại runtime; cấu hình thường không nhạy cảm và có thể được kiểm tra/hiển thị. Dùng Swarm secret cho dữ liệu cần bảo vệ.

### 21.3. “Secret object name giống nhau giữa các Swarm là đủ”

Không. Một cluster dev và prod có thể có secret cùng tên nhưng bytes khác nhau. Điều đó đôi khi là một **tính năng** để app dùng path ổn định qua môi trường; cần bảo đảm secret đúng môi trường và đúng owner. Không copy prod credential vào dev để cho “giống dữ liệu”.

### 21.4. “Đổi secret v2 là mọi task đổi ngay”

Không. Service spec phải cập nhật, tasks phải được thay, worker phải nhận grant mới, ứng dụng phải đọc file; có thể có rolling overlap hoặc network partition.

### 21.5. “Xóa secret trong Swarm đã thu hồi token”

Không. Token có thể vẫn được hệ thống đích chấp nhận. Thu hồi ở provider/DB/CA và điều phối workloads mới là rotation hoàn chỉnh.

### 21.6. “Mode 0444 là mọi cluster service đọc được”

Không. Quyền file chỉ có ý nghĩa **trong task được cấp mount**. Một service không grant secret thì không có file, dù tên secret được biết.

### 21.7. “Healthcheck pass là security pass”

Không. Healthcheck có thể chỉ đọc một config, trả HTTP 200, không xác minh identity/credential scope, log redaction hay quyền cấp secret. Kiểm thử chức năng và security review vẫn cần riêng.

## 22. Checklist triển khai Swarm secrets/configs

### 22.1. Trước khi tạo objects

- [ ] Đã chọn đúng Docker context và Swarm manager.
- [ ] Đã phân loại secret và config, **không đưa credential vào config**.
- [ ] Input secret có nguồn đáng tin, không bị in vào build logs/CI stdout.
- [ ] Đã xác định application target path và có hay không support `*_FILE`.
- [ ] Đã xác định owner UID/GID, file mode và runtime user của task.
- [ ] Đã đặt object names có version, service owner và environment rõ ràng.
- [ ] Đã kiểm soát quyền quản trị manager/API, lưu unlock keys đúng quy trình.
- [ ] Đã kiểm tra giới hạn dữ liệu khoảng 500 KB và phân loại Windows/Linux.

### 22.2. Trước khi service/stack deploy

- [ ] Service **chỉ được grant** objects nó cần.
- [ ] Config không chứa token, private key, password hoặc dữ liệu nhạy cảm.
- [ ] Image đã được build/push tới registry mà mọi nodes cần thiết có thể pull.
- [ ] Task chạy non-root theo nhu cầu và file quyền phù hợp; không dùng privileged để bypass.
- [ ] Rolling update parallelism/order/failure action phù hợp với số replicas.
- [ ] Backend credentials có quy trình overlap/revoke rõ ràng.
- [ ] Có secret/config v1 rollback window theo policy.
- [ ] `docker stack config` và compatibility của Swarm deployment đã được kiểm tra.
- [ ] Không dùng `environment:` secrets trong `docker stack deploy`.
- [ ] Không chia sẻ live secrets qua labels, command arguments, env hoặc service logs.

### 22.3. Sau khi deploy/rotate

- [ ] `docker service ps --no-trunc` cho thấy đúng tasks/nodes và trạng thái ổn định.
- [ ] `docker service inspect` cho thấy đúng source/target của secrets/configs.
- [ ] App đọc file thành công, **không in secret plaintext**.
- [ ] Kiểm thử ứng dụng xác nhận credential mới hoạt động với backend thật.
- [ ] Các tasks cũ đã hết dùng v1 trước khi revoke theo kế hoạch.
- [ ] Đã đánh giá partition/offline workers và trường hợp rollback.
- [ ] External credentials cũ được revoke tại hệ thống đích khi đủ điều kiện.
- [ ] Objects cũ bị xóa đúng owner/retention window, không xóa references còn dùng.
- [ ] Logs, crash reports, backups và metrics không chứa secret bị lộ.
- [ ] Quản trị viên ghi lại version, update status, changes và incident/audit records.

## 23. Câu hỏi tự kiểm tra

1. **Swarm secret là gì?** Object chứa dữ liệu nhạy cảm được manager cấp cho service tasks được chỉ định.
2. **Swarm config dùng cho gì?** Cấu hình không nhạy cảm, phân phối dưới dạng file cho tasks.
3. **Tạo secret có tự làm mọi container đọc được không?** Không; phải grant cho service.
4. **Task là gì?** Một đơn vị thực thi của service được scheduler tạo trên node.
5. **Swarm manager khác worker thế nào?** Manager quản lý state/scheduler, worker chạy tasks.
6. **Lệnh nào xem một daemon là manager?** `docker info` `Swarm.LocalNodeState` và `ControlAvailable`.
7. **Swarm secrets dùng trực tiếp trong standalone docker run không?** Không; đó là tính năng của Swarm services.
8. **Secret file Linux mặc định ở đâu?** `/run/secrets/<secret_name>`.
9. **Config file Linux mặc định ở đâu?** `/<config_name>`.
10. **`source` và `target` khác nhau ra sao?** Source là Swarm object, target là filename/path trong task.
11. **Docker tự tạo `DB_PASSWORD_FILE` không?** Không; app/entrypoint cần đọc file và env path do người vận hành cấu hình.
12. **Vì sao không đưa password trực tiếp vào environment?** Có nhiều đường lộ qua inspect/logs/process metadata.
13. **Raft log chứa objects thế nào?** Dữ liệu quản trị được lưu trong encrypted Raft log trên managers.
14. **Configs trong Raft mã hóa có dùng thay secrets được không?** Không; runtime protection và mục đích khác.
15. **Secret decrypted trên Linux task được mount ở đâu?** File trong in-memory filesystem.
16. **Worker không chạy task có grant có tự nhận secret không?** Không theo mô hình phân phối của Swarm.
17. **Secret/config có giới hạn kích thước khoảng bao nhiêu?** Khoảng 500 KB mỗi object.
18. **`docker secret inspect` có trả plaintext không?** Không; trả metadata.
19. **`docker service inspect` cho thấy gì về secret?** Object refs, mount targets và quyền file theo service spec.
20. **Mode `0444` có nghĩa mọi service đọc được secret không?** Không; chỉ file trong task được grant.
21. **Vì sao dùng `uid=10001,gid=10001,mode=0400`?** Cho app non-root được đọc secret mà không mở cho mọi user trong task.
22. **Có thể cập nhật bytes của secret v1 tại chỗ không?** Không; tạo v2 rồi thay reference.
23. **Có thể thay bytes của config v1 tại chỗ không?** Không; tạo config mới.
24. **Thay source v2, giữ target `demo_token` có ích gì?** App không cần đổi path.
25. **Đổi service secret có làm mọi task hiện tại được sửa file ngay không?** Không; scheduler thay tasks theo update plan.
26. **Tại sao cần rolling update?** Chuyển các replicas sang task spec mới có kiểm soát.
27. **`stop-first` có đảm bảo không downtime không?** Không; còn tùy số replicas và readiness.
28. **`start-first` có rủi ro gì?** Chồng lấn tasks, port/volume conflicts và load tăng.
29. **Vì sao không xóa v1 ngay sau tạo v2?** Service cũ/rollback có thể còn reference và cần credential.
30. **Rollback service spec có tự khôi phục mật khẩu DB đã revoke không?** Không.
31. **Task đang chạy trên worker mất kết nối có thể dùng secret cũ không?** Có thể tới khi task dừng/unmount.
32. **Vì sao phải revoke external credential?** Bỏ Swarm grant không đủ làm token/password vô hiệu ở provider.
33. **`docker stack deploy` và `docker compose up` secret giống hệt nhau không?** Không; một bên dùng Swarm objects, bên kia có thể dùng local bind mount.
34. **`docker stack deploy` có build Dockerfile không?** Không; image phải sẵn có và pull được.
35. **Nguồn `environment:` secret hỗ trợ trong docker stack deploy không?** Không theo Docker Docs; dùng file/external object.
36. **`external: true` nói gì?** Object tồn tại và được quản lý ngoài stack; không tạo/ghi đè từ file hiện tại.
37. **`docker ps` trên manager thấy container ở worker không?** Không; local Docker daemon chỉ liệt kê local containers.
38. **Vì sao `docker service ps` quan trọng?** Cho task placement, desired/current state và errors.
39. **Cơ chế Windows secret có giống Linux tmpfs không?** Không; cần xử lý filesystem/BitLocker/ACL riêng.
40. **Đặt một token thật trong config có an toàn không?** Không; phân loại lại và dùng secret.
41. **Dùng `docker service logs` nên tránh gì?** In raw secret/token/password.
42. **Khi nào xóa object cũ?** Khi service refs đã bỏ, rollout/rollback policy cho phép và backend đã thu hồi nếu cần.
43. **Manager bị xâm nhập có thể nguy hiểm thế nào?** Có quyền thay service và khai thác các tài nguyên control plane.
44. **Secret rotation có phải certificate/DB account rotation tự động không?** Không.
45. **Thiết kế tốt nhất cho Swarm config/secret?** Versioned immutable objects, grant tối thiểu, target ổn định, rollout/verify có kiểm soát.

## 24. Tài liệu tham khảo chính thức

- [Docker Docs – Manage sensitive data with Docker secrets](https://docs.docker.com/engine/swarm/secrets/): cơ chế lưu trong Raft, cấp cho service, mount Linux/Windows, rotation và giới hạn.
- [Docker Docs – Store configuration data using Docker Configs](https://docs.docker.com/engine/swarm/configs/): config objects, mount defaults, templating và config rotation.
- [Docker Docs – Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): service tasks, grants, update, networking.
- [Docker Docs – docker service create](https://docs.docker.com/reference/cli/docker/service/create/): flags `--secret`, `--config`, source/target/uid/gid/mode.
- [Docker Docs – docker service update](https://docs.docker.com/reference/cli/docker/service/update/): `--secret-add/rm`, `--config-add/rm`, rolling update/rollback options.
- [Docker Docs – docker service inspect](https://docs.docker.com/reference/cli/docker/service/inspect/): xem task template và service spec.
- [Docker Docs – docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task state, node placement và lỗi.
- [Docker Docs – docker service logs](https://docs.docker.com/reference/cli/docker/service/logs/): đọc stdout/stderr của tasks.
- [Docker Docs – docker secret inspect](https://docs.docker.com/reference/cli/docker/secret/inspect/): secret metadata, không lấy plaintext.
- [Docker Docs – docker config inspect](https://docs.docker.com/reference/cli/docker/config/inspect/): config metadata.
- [Docker Docs – Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): stack deployment và Compose compatibility.
- [Docker Docs – Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): khác biệt file delivery khi `docker compose up`.
- [Docker Docs – Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/): file/environment/external declarations, stack limitation.
- [Docker Docs – Compose configs reference](https://docs.docker.com/reference/compose-file/configs/): configs YAML và cách cấp cho services.
- [Docker Docs – Compose services specification](https://docs.docker.com/reference/compose-file/services/): secret/config target, uid/gid/mode.
- [Docker Docs – Protect manager encryption keys with swarm autolock](https://docs.docker.com/engine/swarm/swarm_manager_locking/): autolock/unlock và rủi ro vận hành manager.
- [Docker Docs – Swarm mode security](https://docs.docker.com/engine/swarm/how-swarm-mode-works/pki/): mTLS và node identities.
- [Docker Docs – BuildKit secrets](https://docs.docker.com/build/building/secrets/): credential cho build stage, không đồng nghĩa runtime Swarm secret.

**Mô hình ghi nhớ:** **Swarm secret dành cho dữ liệu nhạy cảm; config dành cho dữ liệu không nhạy cảm.** Cả hai được **tạo thành immutable objects trên manager**, sau đó **grant theo service spec**; scheduler cấp dữ liệu dưới dạng file cho **từng task**, không phải cho mọi container. Linux secret được mount trong in-memory filesystem tại `/run/secrets/<name>`, config có cơ chế mount khác. **Xoay vòng = tạo object v2 → cập nhật service references/rolling tasks → xác minh ứng dụng và backend → revoke credential cũ → xóa object cũ khi không còn dùng.** Không để lộ raw secrets trong env, image, logs hay command output; không nhầm `docker compose up` với `docker stack deploy`; và không coi việc thay Swarm object là tự động thay mật khẩu ở hệ thống đích.
