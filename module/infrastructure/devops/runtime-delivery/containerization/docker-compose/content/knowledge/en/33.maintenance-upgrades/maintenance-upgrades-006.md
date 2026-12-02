# Dọn orphan container, image, network và volume theo phạm vi xác minh

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích **orphan container** trong Docker Compose là gì và vì sao nó khác **stopped container**, **dangling image**, **unused network** hoặc **unreferenced volume**.
- Xác định chính xác **Docker context/daemon**, **Compose project name**, các file `-f`, profiles, service names và labels trước khi chọn tài nguyên cần dọn.
- Phân biệt việc dọn **trong phạm vi Compose project** bằng `docker compose up/down --remove-orphans` với các lệnh `docker ... prune` ảnh hưởng **toàn Docker daemon**.
- Sử dụng `docker compose ps -a`, `docker ps -a`, `docker compose ls`, `docker image ls`, `docker network ls/inspect`, `docker volume ls/inspect` và `docker system df -v` để lập inventory.
- Đánh giá **ai đang sở hữu, tham chiếu và dùng chung** container, image, network, volume và build cache; không suy ra “có thể xóa” chỉ từ tên hoặc trạng thái `Exited`.
- Hiểu tác động của `docker compose down`, `down --remove-orphans`, `down -v`, `down --rmi`, `docker compose rm` và các loại prune; phân biệt **thao tác có thể tái tạo** và **xóa dữ liệu không thể khôi phục nếu thiếu backup**.
- Xây dựng quy trình dọn dẹp theo cấp độ rủi ro, có **bản ghi trước/sau**, người phê duyệt, backup/restore test, khoảng bảo trì, dry-run nếu CLI hỗ trợ và rollback phù hợp.
- Thực hành lab không dùng dữ liệu thật: tạo một orphan container sau khi **thay mô hình Compose**, phát hiện qua project labels, thử `up --remove-orphans` trên đúng project; chứng minh named volume vẫn giữ dữ liệu trừ khi cố ý xóa.
- Viết checklist bảo trì định kỳ cho dev/test/CI và single-host deployment, tránh các anti-pattern như `docker system prune -a --volumes` trên shared host hoặc `chmod/chown` không liên quan.
- Phân biệt vấn đề **disk pressure**, **lifecycle drift**, **project name thay đổi** và **tài nguyên đang được dự định tái sử dụng**, từ đó chọn dọn hoặc giữ lại có căn cứ.

Bài thuộc chương **Bảo trì và nâng cấp**, module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn dùng Docker Compose để khai báo và vận hành stack nhiều container gồm service, network, volume, biến môi trường, healthcheck; thực hành dựng môi trường phát triển/kiểm thử tích hợp tái tạo được, quản lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

**Thông điệp xuyên suốt:** một lệnh cleanup “thành công” không chứng minh kết quả **an toàn**. Mục tiêu là xóa đúng tài nguyên **sau khi đã xác minh owner, dependency, tính bền vững, backup và phạm vi**, thay vì giải phóng nhiều GB nhất có thể trong một lần chạy.

## 1. Phân loại đối tượng cần dọn

Trong Docker, một Compose project có thể tạo nhiều loại tài nguyên khác nhau. Chúng không có cùng vòng đời hoặc cùng mức rủi ro khi xóa.

| Loại | Dấu hiệu | Khi nào có thể cân nhắc dọn? | Điểm cần kiểm chứng |
| --- | --- | --- | --- |
| **Orphan container** | Container có label project hiện tại, nhưng service không còn trong **mô hình Compose hiện hành**. | Sau rename/remove service hoặc đổi cấu hình có chủ đích và không còn sử dụng container đó. | Effective `-f`/profiles, project labels, dữ liệu trong writable layer/anonymous mounts, người sở hữu. |
| **Stopped service container** | Container có `Exited` hoặc `Created`, vẫn thuộc một service trong model. | Service không còn cần giữ container đó, log/state đã lưu và có thể tái tạo. | Container này có thể được dùng làm chứng cứ sự cố; stopped ≠ orphan. |
| **Dangling image** | Image không có tag thông thường, thường xuất hiện trong danh sách `dangling=true`. | Image không được container nào tham chiếu và không thuộc chiến lược rollback. | Image layers/shared cache, digests, cơ hội rollback. |
| **Unused image** | Image không được container hiện tại nào dùng theo định nghĩa CLI, kể cả image còn tag. | Có policy retention và bảo đảm có thể pull/rebuild khi cần. | Image `--prune -a` rộng hơn dangling-only; registry không phải lúc nào cũng sẵn. |
| **Unused network** | Docker network không có container đang kết nối theo điều kiện prune. | Network không còn thuộc stack/project đang dùng, không external/shared. | Docker network thuộc nhiều owners, static IP/aliases, external networks. |
| **Unreferenced volume** | Volume không còn được container nào tham chiếu theo định nghĩa công cụ. | Chỉ sau khi xác minh data không quan trọng hoặc backup/restore đã đủ. | Stopped container refs, anonymous vs named, external/driver, backup retention. |
| **Build cache** | Các intermediate layers/BuildKit cache records. | Khi host disk pressure/retention cho phép và chấp nhận build lại chậm hơn. | Cache không giống image, volume hay dữ liệu ứng dụng. |
| **Writable layer/logs** | File sinh trong lớp ghi container, stdout/stderr logs. | Sau khi thu thập bằng chứng cần thiết, xóa đúng container hay áp dụng log rotation. | Database/file uploads có thể đang ghi sai đường dẫn ngoài named volume. |

**Không đồng nhất:**

- “Orphan” là khái niệm **quan hệ giữa container thuộc project và Compose model hiện tại**.
- “Unused” phụ thuộc **thời điểm và cách công cụ xác định tham chiếu**, không chứng minh business owner đã cho phép xóa.
- “Dangling” là một thuộc tính **image**, không phải một kiểu container hay volume.
- “Anonymous” nói về **cách volume được đặt tên/khởi tạo**, không có nghĩa nội dung là rác.
- “External” trong Compose nói tài nguyên do nơi khác quản lý, **không** mặc nhiên an toàn để prune ở Docker daemon.

### 1.1. Sơ đồ tài nguyên thường gặp

```text
Docker Engine / daemon
├── project: shop
│   ├── service web -> container shop-web-1
│   ├── service db  -> container shop-db-1
│   ├── network shop_default
│   └── volume shop_db_data (PostgreSQL database)
├── project: ci-492
│   ├── service test -> container ci-492-test-1
│   ├── network ci-492_default
│   └── volume ci-492_cache_data
├── standalone container (không phải Compose)
├── external network dùng chung
├── images/layers có thể dùng cho nhiều projects
└── BuildKit cache / logs / metadata
```

Nhìn tên `shop_...` hay `ci-...` **không đủ** làm bằng chứng. Docker Compose V2 có thể sinh tên dùng dấu `-`, phiên bản tương thích có thể sinh tên khác, và admin có thể custom name. Cần đọc **labels, mounts và ownership**.

### 1.2. Những thao tác không có cùng mức độ phá hủy

Từ ít rủi ro đến nhiều rủi ro (chỉ là thứ tự gợi ý; từng môi trường cần đánh giá):

1. **Quan sát**: `ps`, `logs`, `inspect`, `system df`, `config`.
2. **Dừng một container đã duyệt**: có thể gây downtime nhưng thường không xóa volume/data.
3. **Remove đúng stopped/obsolete container**: mất writable layer và có thể mất logs local; named volume thường còn.
4. **Gỡ network đã xác minh không dùng**: có thể cản reconnect/deploy nếu có external user phụ thuộc.
5. **Dọn unused/dangling images/build cache đã review**: có thể làm rollback chậm hoặc phải pull lại.
6. **Xóa named/anonymous volume**: có thể mất **dữ liệu không thể tái tạo** nếu chưa có backup.
7. **Prune toàn daemon kèm volumes**: phạm vi rộng; không phù hợp làm bước “dọn định kỳ” mặc định trên host dùng chung.

Trong production, việc xóa container đang chạy hoặc recreate cũng có rủi ro cao nếu không có phương án graceful shutdown, backup và khung bảo trì.

## 2. Orphan container là gì trong Docker Compose?

### 2.1. Định nghĩa theo effective Compose model

Compose gắn nhãn dự án/service cho container nó quản lý, thường gồm:

```text
com.docker.compose.project=<project-name>
com.docker.compose.service=<service-name>
```

Giả sử ngày đầu `compose.yaml` có:

```yaml
name: cleanup-training

services:
  api:
    image: nginx:stable-alpine

  old_worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
```

Sau khi deployment chuyển sang:

```yaml
name: cleanup-training

services:
  api:
    image: nginx:stable-alpine
```

Container `old_worker` được tạo từ project `cleanup-training` **có thể vẫn tồn tại** trên daemon. Với effective model chỉ còn `api`, Compose xem container từ `old_worker` thuộc project nhưng service hiện không được định nghĩa là một **orphan**.

Không tự kết luận đây là “rác”:

- Nó có thể đang thực hiện background job cuối cùng.
- Container writable layer có thể chứa log hoặc file cần thu hồi.
- Nó có thể là service thuộc **profile hoặc override chưa được bật**.
- Nó có thể được tạo bởi một release đang được rollback.
- Người vận hành có thể đang chạy nhiều nhánh code với **cùng project name**, vô tình tạo hiện tượng orphan tương đối.

Do đó `--remove-orphans` là thao tác dọn **có chọn mục tiêu theo Compose model**, nhưng vẫn phải xem nó sẽ xóa gì và vì sao.

### 2.2. Orphan không giống stopped service

Nếu `api` có trong Compose model nhưng container của `api` đã `Exited`, nó là **stopped container của service hiện hành**, không phải orphan chỉ vì không chạy. Ngược lại, `old_worker` có thể đang chạy `Up` nhưng vẫn là orphan vì service không còn trong model.

Kiểm tra:

```bash
docker compose ps -a
docker compose config --services
```

Lệnh `ps -a` có thể liệt kê container đã dừng và orphan theo mặc định/khả năng phiên bản CLI; đối chiếu **service labels với danh sách services** mới có kết luận vững hơn.

### 2.3. Orphan không mặc nhiên “không ai sử dụng”

Trong môi trường nhiều file:

```bash
docker compose -f compose.yaml -f compose.worker.yaml up -d
```

Sau đó ai đó chỉ dùng:

```bash
docker compose -f compose.yaml up -d --remove-orphans
```

Nếu `compose.worker.yaml` là nơi định nghĩa service worker và worker đang chạy cùng project, nó **có thể bị xem là orphan bởi model một file**. Đây là một trong những lý do không đưa `--remove-orphans` vào mọi lệnh `up` khi CI/developer cùng dùng project name nhưng không đồng bộ file set.

**Quy tắc:** project identity + **toàn bộ file `-f`** + profile set phải đúng với phiên bản ứng dụng đang được vận hành.

### 2.4. Project name là ranh giới cực kỳ quan trọng

Compose có nhiều cách xác định project name:

- `docker compose -p ten-project`.
- Biến `COMPOSE_PROJECT_NAME`.
- Top-level `name:` trong Compose model.
- Default theo project directory/đường dẫn nếu không được khai báo.

Thứ tự ưu tiên theo Docker Docs: `-p` cao nhất, sau đó `COMPOSE_PROJECT_NAME`, top-level `name`, rồi cơ chế project directory mặc định.

Nếu `-p prod` và `-p staging` được dùng trên cùng daemon, chúng thường có containers/networks/named volumes khác nhau. Nếu bạn đổi `-p` khi điều tra, có thể nhìn project khác rồi nghĩ containers vừa biến mất.

Một sai lầm nguy hiểm là lệnh:

```text
docker compose -p prod down --remove-orphans
```

được copy từ một tài liệu lên Docker context sản xuất, trong khi người dùng muốn dọn lab. Dù Compose tự giới hạn theo project labels, **project sai vẫn gây downtime thật**.

### 2.5. Profiles và one-off containers

Service nằm trong một `profile` có thể không xuất hiện trong effective model của lệnh hiện tại nếu profile không được kích hoạt. Orphan behavior và one-off containers do `docker compose run` còn phụ thuộc Compose version/labels và cách model được chọn. Không suy đoán “profile off nghĩa là xóa được” hoặc “run --rm nghĩa là không có data còn lại”: một one-off container có thể gắn named/anonymous volume quan trọng.

Khi điều tra, ghi lại `--profile`, `COMPOSE_PROFILES` và các service được chọn, đồng thời xem labels/container metadata thực tế.

## 3. Xác minh phạm vi trước khi xóa bất kỳ thứ gì

### 3.1. Bốn câu hỏi bắt buộc

Trước mỗi lệnh xóa:

1. **Đúng daemon chưa?** `docker context show` trỏ laptop, Docker Desktop VM, server staging hay production?
2. **Đúng project chưa?** Tên project hiệu lực là gì, có `-p`/`COMPOSE_PROJECT_NAME`/top-level `name` không?
3. **Đúng Compose model chưa?** Có dùng cùng `-f`, `--env-file`, `profiles` và commit release như lúc deploy?
4. **Ai sở hữu và dùng data?** Container khác, services khác, external volumes/networks, CI jobs hoặc rollback plan có còn tham chiếu không?

### 3.2. Inventory chỉ-đọc

Từ thư mục chứa project, với chính xác các flags đã deploy (ví dụ chưa thêm `-p` để tránh nhầm):

```bash
docker context show
docker compose version
docker compose ls
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose ps -a
```

`docker compose config` có thể in giá trị biến môi trường đã nội suy hoặc đường dẫn secret. **Không đưa output thô lên CI log công khai** nếu có password/token/PII.

Để nhìn Docker daemon toàn cục:

```bash
docker ps -a
docker image ls -a
docker network ls
docker volume ls
docker system df -v
```

Các lệnh cuối thuộc **toàn daemon**, bao gồm projects khác. Chúng là inventory, **không** phải danh sách được phép xóa.

### 3.3. Lọc container theo project label

Giả sử project đã được xác minh là `cleanup-training`:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-training" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Label "com.docker.compose.service"}}'
```

Đầu ra tùy Docker CLI version; nếu template xử lý nested label không hỗ trợ hoặc gây lỗi, dùng lệnh đơn giản:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-training"
```

và xem labels chi tiết bằng `docker inspect` từng container ID đã xác minh.

**Không** xóa bằng regex kiểu `docker rm $(docker ps -aq --filter name=cleanup)`: name match có thể quá rộng, project khác có tên tương tự, và kết quả thay đổi theo thời điểm. Docker Compose labels mới là điểm đối chiếu mạnh hơn cho các containers do Compose quản lý.

### 3.4. Lọc network/volume theo nhãn với caveat

```bash
docker network ls \
  --filter "label=com.docker.compose.project=cleanup-training"

docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-training"
```

Thường các network/volume Compose **tạo** có labels của project, nhưng:

- External network/volume có thể **không được Compose gắn project label**.
- Tài nguyên được quản trị thủ công có thể mang label bất kỳ.
- Volume driver/remote storage có thể có semantics khác Docker local.
- Label nói “được tạo/liên quan project”, **không** bảo đảm không còn người sử dụng.

Để kiểm tra container refs trên volume:

```bash
docker ps -a --filter "volume=<TEN_VOLUME_THUC_TE>"
```

Đây là mẫu minh họa: thay `<TEN_VOLUME_THUC_TE>` bằng tên thực tế từ `docker compose volumes` hoặc `docker volume ls`, không nhập nguyên dấu `< >`. Kể cả khi Docker không thấy container hiện tham chiếu, volume có thể vẫn là bản backup/data restore được chủ động giữ lại.

### 3.5. Image thường không có “owner project” đơn giản

Các images như `nginx:stable-alpine`, `postgres:16-alpine` hoặc image build local **có thể được chia sẻ qua nhiều projects**. `docker image ls` không phải một inventory “image thuộc project X” đáng tin chỉ nhờ tag hoặc name. Đừng tự filter tên project để xóa toàn bộ images.

Kiểm tra:

- Có container **đang chạy hoặc đã dừng** nào tham chiếu image không.
- Image tag/digest có nằm trong rollback retention không.
- Image được pull từ registry có thể tải lại không, có license/network outage risk không.
- Có layers dùng chung không và `docker system df -v` báo unique/shared bytes ra sao.

### 3.6. Không nhầm “không được container nào mount” với “xóa an toàn”

Named volume có thể **không còn attached** sau `docker compose down`, nhưng vẫn chứa toàn bộ PostgreSQL/Redis data. Khi đó `docker volume ls` báo tồn tại, `docker volume prune` có thể xem là unused theo điều kiện command, nhưng business owner vẫn muốn giữ để khởi động lại ngày mai.

**Kết luận:** lệnh prune chỉ biết runtime references, không biết backup obligations, retention policy, ngày phục hồi hay mục đích pháp lý của dữ liệu. Đối với volumes, **ownership/approval và backup phải vượt trên nhãn “dangling/unused”.**

## 4. Những lệnh Compose dọn project và phạm vi tác động

### 4.1. `docker compose up --remove-orphans`

Lệnh:

```bash
docker compose up -d --remove-orphans
```

có hai ý nghĩa trong cùng thao tác:

1. Reconcile/tạo/chạy services theo **effective Compose model** của invocation hiện tại.
2. Dọn các **orphan containers** mà Compose nhận diện thuộc **project hiện tại** nhưng không thuộc model đó.

Nó **không** là lệnh xóa toàn bộ images, mọi stopped containers hay những named volumes không dùng. Tuy vậy, nó có thể **dừng/xóa một orphan đang chạy**, gây mất công việc chưa hoàn thành và xóa writable layer/logs đi cùng container.

Chỉ dùng sau khi xác nhận:

- Đúng Docker context/server và Compose project name.
- Đúng toàn bộ files `-f` và profiles của release.
- Các service bị “mất khỏi model” thực sự đã được ngừng sử dụng.
- Container cũ không giữ file chưa được mount, log sự cố hoặc job cần drain.
- Có backup và thời điểm thích hợp nếu thao tác ảnh hưởng production.

### 4.2. `docker compose down`

Lệnh:

```bash
docker compose down
```

mặc định dừng và gỡ containers của các services được định nghĩa trong project model, đồng thời gỡ các networks mà Compose tạo và được phép gỡ. Named volumes và external volumes **không bị xóa mặc định**. Anonymous volumes mặc định không bị xóa nhưng không có tên ổn định để `up` mới tự tái sử dụng.

Cần phân biệt:

- `docker compose stop`: dừng containers nhưng để chúng tồn tại.
- `docker compose down`: dừng rồi remove service containers/network của project, có thể gây downtime; giữ named volumes theo mặc định.
- `docker compose down --remove-orphans`: ngoài service containers hiện trong model, còn dọn orphan containers được nhận diện.
- `docker compose down -v`: bổ sung xóa volumes theo phạm vi Compose; xem rủi ro mục 4.4.

**Không xem `down` là một bước kiểm tra vô hại.** Trên host sản xuất, nó có thể hạ toàn bộ ứng dụng. Khi chỉ muốn xử lý một orphan, cân nhắc điều tra và dùng lệnh chính xác hơn trong cửa sổ bảo trì.

### 4.3. `down --remove-orphans` và `up --remove-orphans` khác nhau

| Lệnh | Services hiện trong model | Orphan của project | Network | Volume |
| --- | --- | --- | --- | --- |
| `up -d --remove-orphans` | Tạo/chạy/reconcile. | Xóa orphan được Compose phát hiện. | Giữ/tạo network cần chạy. | Gắn volumes theo model; không chủ đích xóa named data volumes. |
| `down --remove-orphans` | Dừng và gỡ containers hiện tại. | Gỡ orphan. | Gỡ networks do project tạo khi hợp lệ. | Mặc định không gỡ named volumes. |
| `down` | Dừng và gỡ containers hiện tại. | Không tự chọn xóa mọi orphan nếu không có flag. | Gỡ project networks thuộc phạm vi down. | Mặc định giữ named volumes. |

**Rủi ro với profile/override:** Nếu service `worker` chỉ có trong `compose.worker.yaml`, chạy `down --remove-orphans` bằng duy nhất `compose.yaml` có thể xem `worker` là orphan **và xóa container**. Vì vậy việc “không có service trong file hiện tại” chưa đủ xác nhận dịch vụ không còn cần.

### 4.4. `down -v` có thể xóa dữ liệu

```bash
# CẢNH BÁO: không chạy trên project dữ liệu thật khi chưa có kế hoạch.
docker compose down -v
```

Theo Docker Compose CLI reference, `-v`/`--volumes` yêu cầu xóa:

- **Named volumes khai báo ở top-level `volumes:`** của model được áp dụng, khi chúng thuộc phạm vi Compose và không bị bảo vệ bằng `external: true`.
- **Anonymous volumes** được gắn vào các containers mà down xử lý.

Những gì cần hiểu:

- **External volumes không do Compose quản lý** nên `down -v` không xóa chúng theo semantics external; điều này **không** có nghĩa chúng an toàn trước lệnh Docker volume prune độc lập.
- Volume đang bị container khác sử dụng có thể khiến thao tác xóa thất bại thay vì xóa.
- Xóa named volume `db_data` có thể phá database dù image/Compose YAML vẫn còn.
- `down -v` không phải “đảm bảo cleanup hoàn toàn tất cả storage” nếu còn external volumes/bind mounts.
- Trên host nhiều projects, câu lệnh không biết bạn có cần restore data vào hôm sau hay không.

Chỉ chọn `-v` cho **dữ liệu disposable đã được xác nhận**, có owner phê duyệt, đúng Docker context/project và không có phương án khôi phục nào cần volume đó.

### 4.5. `down --rmi` và images

Compose hỗ trợ lựa chọn:

```bash
# Ví dụ cú pháp để biết, KHÔNG tự chạy trong project có rollback requirements.
docker compose down --rmi local
docker compose down --rmi all
```

- `--rmi local` nhằm xóa các images do services sử dụng mà **không có custom tag** theo mô tả CLI.
- `--rmi all` nhằm xóa images dùng bởi services trong project/model theo phạm vi lệnh.
- Một image đang được container khác tham chiếu có thể không được xóa và engine trả lỗi/conflict.
- Images có thể dùng chung với project khác và giữ cho rollback/khởi động offline, nên đừng dùng `--rmi all` như mặc định trong production.

Khác với xóa volume, dọn image thường **có thể pull/build lại**, nhưng vẫn có rủi ro mất artifact duy nhất, mất thời gian, registry unavailable, version tag đổi hoặc image đã bị gỡ khỏi registry.

### 4.6. `docker compose rm`

`docker compose rm` xóa containers **đã dừng** của Compose services theo phạm vi lệnh; có thể chọn services cụ thể, và có các flags như `--stop` (dừng nếu đang chạy) và `-v` (dọn anonymous volumes theo phạm vi).

Ví dụ minh họa sau khi đã kiểm tra container không cần giữ:

```bash
docker compose ps -a
docker compose rm --force old_job
```

`old_job` phải là **service còn được model định nghĩa** để Compose xử lý theo tên service. Nếu service đã bị xóa khỏi model và chỉ còn orphan, `docker compose rm old_job` có thể không khớp service đó; cần xác minh containers/labels rồi chọn quy trình orphan phù hợp. Đừng thêm `--stop`/`-v` tùy tiện vì làm tăng tác động.

### 4.7. `COMPOSE_IGNORE_ORPHANS` không phải giải pháp cleanup

Compose có biến `COMPOSE_IGNORE_ORPHANS` để bỏ việc phát hiện/cảnh báo orphan trong một số phiên bản/ngữ cảnh. Đây **không phải** cơ chế xác nhận orphan có thể xóa hoặc sửa project identity. Nó có thể khiến drift bị che khuất. Khi orphan xuất hiện, tìm nguyên nhân mô hình, file override và release lifecycle, thay vì chỉ tắt cảnh báo lâu dài.

## 5. Những lệnh Docker prune: từ scoped cleanup tới toàn daemon

**Khác biệt then chốt:** đa số lệnh `docker ... prune` thao tác trên **toàn Docker Engine đang được chọn**, không tự biết tên Compose project, dù bạn đang đứng trong thư mục chứa `compose.yaml`.

### 5.1. So sánh các lệnh chính

| Lệnh | Phạm vi mặc định | Rủi ro/caveat |
| --- | --- | --- |
| `docker container prune` | Các **stopped containers** của daemon đủ điều kiện. | Mất container writable layers và local metadata/logs, kể cả containers dự định giữ để điều tra. |
| `docker image prune` | Dangling images đủ điều kiện. | Mất layers/image phục vụ rollback/build cache; không nhất thiết chỉ thuộc project hiện tại. |
| `docker image prune -a` | Tất cả images không được container tham chiếu, theo semantics CLI. | Có thể xóa tagged release images của project khác; pull/build lại có thể không khả dụng. |
| `docker network prune` | Docker networks không còn được container sử dụng, thường không xóa default networks. | Có thể xóa custom network không attached tạm thời nhưng dự định tái sử dụng. |
| `docker volume prune` | Với CLI hiện hành thường mặc định là **unused anonymous volumes**. | Vẫn có thể chứa dữ liệu cần cứu; khác nhau theo phiên bản, xem `--help`. |
| `docker volume prune --all` | Mở rộng tới **unused named volumes** đủ điều kiện. | Rủi ro dữ liệu rất cao; có thể là database volume cố ý giữ sau `down`. |
| `docker builder prune` | Build cache không còn được giữ theo chính sách builder. | Build lần sau chậm hơn, có thể tải lại nhiều tài nguyên. |
| `docker system prune` | Phối hợp cleanup stopped containers, unused networks, dangling images và build cache. | Phạm vi toàn daemon; không phải lệnh chỉ cho project hiện tại. |
| `docker system prune -a` | Tăng phạm vi image cleanup sang images không được container tham chiếu. | Có thể mất rollback images, ảnh hưởng projects khác. |
| `docker system prune --volumes` | Bổ sung volume cleanup theo semantics phiên bản (thường anonymous volumes). | Có thể phá data không còn attached; xem chính xác CLI help/docs. |
| `docker system prune -a --volumes` | Kết hợp nhiều loại xóa trên daemon. | **Không sử dụng như lệnh bảo trì mặc định trên host chia sẻ hoặc production.** |

Semantics chi tiết của `docker volume prune`/`system prune` có thể thay đổi theo Docker CLI/Engine version. **Trước khi thực thi, đọc `docker ... prune --help` của đúng môi trường**; không dựa vào blog cũ hoặc ví dụ ở hệ khác để quyết định named volumes có bị ảnh hưởng hay không.

### 5.2. Prune có labels/time filters nhưng không tự an toàn

Một số lệnh prune hỗ trợ `--filter`, ví dụ `label=...` hoặc `until=24h` tùy loại object/phiên bản:

```bash
# CHỈ LÀ VÍ DỤ CÚ PHÁP: có thể tác động toàn daemon.
docker container prune --filter "until=24h"
docker image prune --filter "until=24h"
```

Bẫy:

- `until` thường xét **thời điểm tạo**, không nhất thiết “không được sử dụng trong 24 giờ”.
- Nhãn Compose trên containers/networks/volumes có thể giúp khoanh danh sách, nhưng **images không luôn có project label**.
- `label!=...` không phải một cơ chế bảo đảm giữ tài nguyên của mọi ứng dụng khác.
- Một object không có container references hôm nay vẫn có thể là backup retention từ hôm qua.
- Filters chỉ giúp **thu hẹp đối tượng kỹ thuật**, không thay business approval.

**Không đưa lệnh prune vào script CI chỉ với filter `until=24h` rồi tin rằng không bao giờ đụng project khác**. Trên shared runner, cần resource governance và sự phân chia Docker daemon/namespace hợp lý.

### 5.3. Dangling image và unused image không giống nhau

Ví dụ giả định:

```text
nginx:stable-alpine       tagged, container A đang dùng
myapp:v1.2                tagged, không container nào đang tham chiếu
<none>:<none>             dangling, không container tham chiếu
myapp:v1.3                tagged, container B đã dừng đang tham chiếu
```

- `docker image prune` có thể chọn dangling image không còn được container sử dụng.
- `docker image prune -a` có thể chọn `myapp:v1.2` nếu không được container tham chiếu, **dù đó là bản rollback đang được giữ có chủ đích**.
- `myapp:v1.3` có container B đã dừng còn tham chiếu: đừng suy luận “không running ⇒ image unused”.
- Image layers chia sẻ có thể khiến dung lượng giải phóng thấp hơn tổng sizes bạn cộng từ `docker image ls`.

### 5.4. Network “unused” vẫn có thể là cấu hình hạ tầng

Một network external do operator tạo để các project kết nối khi cần có thể **tạm không có container attached**. `docker network prune` có thể xem đó là unused nếu không còn references và network thuộc loại có thể prune.

Kiểm tra:

```bash
docker network ls
docker network inspect <TEN_NETWORK>
```

Sau khi xem `Containers`, labels, options và owner, bạn vẫn phải xem **config deployment dự kiến**. Một network rỗng không có nghĩa không còn mục đích.

### 5.5. Build cache không phải named volume ứng dụng

BuildKit cache (từ `docker build`/`docker compose build`) có thể chiếm dung lượng đáng kể. `docker builder prune`/`docker buildx prune` có policy/filter khác volume cleanup. Dọn cache có thể làm build lại chậm nhưng thường **không phải xóa DB data volume**.

Dù vậy, không nên dọn build cache trên host đang chạy build đồng thời mà không xét races/runner ownership. Khi disk đầy, đo `docker system df -v` để biết image/volume/container/cache proportions trước khi quyết định.

## 6. Phương pháp lập danh sách ứng viên dọn có bằng chứng

### 6.1. Container: đối chiếu label với service model

Bắt đầu bằng:

```bash
docker compose config --services
docker compose ps -a
```

Nếu project name chắc chắn là `cleanup-training`:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-training"
```

Với một ID cụ thể đã được duyệt:

```bash
docker inspect \
  --format 'Name={{.Name}} Status={{.State.Status}} Image={{.Image}}' \
  <CONTAINER_ID>
```

Trong câu trên `<CONTAINER_ID>` là placeholder; thay bằng ID thật. Đừng nhập nguyên dấu `< >` vì shell có thể hiểu là redirect. Khi cần xem labels/mounts:

```bash
docker inspect --format '{{json .Config.Labels}}' <CONTAINER_ID>
docker inspect --format '{{json .Mounts}}' <CONTAINER_ID>
```

Cần xác nhận **service nào không còn trong effective model**, thời gian chạy/trạng thái, data còn trong writable layer và người phê duyệt.

### 6.2. Image: tìm image do containers tham chiếu

Không tồn tại một nhãn “project sở hữu image” đáng tin cậy cho tất cả trường hợp. Có thể xem:

```bash
docker image ls -a
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker system df -v
```

Nếu một image candidate chưa có container hiện tham chiếu, vẫn cần xem release rollback manifests, registry availability, digest pinning, CI retention. Hạn chế `docker image rm -f` vì force không thay thế phân tích tham chiếu và có thể làm mất tag/khả năng rollback.

### 6.3. Network: inspect trước khi remove

```bash
docker network ls
docker network ls \
  --filter "label=com.docker.compose.project=cleanup-training"
```

Trên từng network candidate:

```bash
docker network inspect <TEN_NETWORK>
```

Kiểm tra `Driver`, `Labels`, `Containers`, `Internal`, IPAM và `Name`. Các network có `external: true` trong Compose hoặc được chia sẻ bởi nhiều projects cần owner riêng. Nếu network đang attached, remove thường fail; **không ép disconnect containers khác** để “dọn mạng”.

### 6.4. Volume: làm inventory data trước khi remove

```bash
docker compose volumes
docker volume ls
docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-training"
```

Trên mỗi volume:

```bash
docker volume inspect <TEN_VOLUME>
docker ps -a --filter "volume=<TEN_VOLUME>"
```

Metadata cho `Driver`, `Mountpoint`, `Labels` và options; **không** tự cho biết file gì ở trong hoặc chúng đã được backup chưa. Một volume không được container gắn vẫn có thể chứa backup, WAL, Redis AOF, uploads hoặc certificate private keys.

Nếu cần kiểm tra nội dung, dùng container helper read-only, có giới hạn quyền và theo chính sách tổ chức; không trực tiếp xóa file trong `/var/lib/docker/volumes`. Với remote volume driver, `Mountpoint` không nhất thiết nằm trên filesystem local có thể xem bằng shell.

### 6.5. Bảng quyết định xóa/giữ

| Candidate | Có owner? | Đang được tham chiếu? | Có backup/cách tái tạo? | Quyết định ví dụ |
| --- | --- | --- | --- | --- |
| Orphan `legacy_worker` trong lab và không có state | Dev lab đã xác nhận. | Không thuộc model hiện hành; job kết thúc. | Image/cấu hình còn. | Dùng `up --remove-orphans` trong đúng project. |
| Container `db` stopped sau sự cố production | DBA/ops. | Service vẫn trong model. | Chưa thu logs/core/backup. | **Giữ**, điều tra trước. |
| Image `myapp:release-previous` không còn container dùng | Release manager. | Không runtime reference. | Cần rollback offline. | **Giữ** theo retention. |
| Network `shared_gateway` không có container | Infra team. | Tạm không attached. | Có thể được job deploy lại dùng. | **Giữ** trừ khi owner phê duyệt. |
| Volume `db_data` sau `down` | DBA/owner dữ liệu. | Không mounted hiện tại. | Có data, chưa test restore. | **Không xóa**. |
| CI scratch volume được tạo riêng, test xong | CI job/policy. | Không còn attached. | Dữ liệu disposable, owner đã duyệt. | Có thể xóa **theo tên chính xác**, không prune toàn daemon. |
| Dangling image nhiều ngày | Platform team. | Không container nào tham chiếu. | Có thể build/pull lại. | Cân nhắc dọn theo retention, ưu tiên off-peak. |

**Quy tắc:** nếu thiếu bất kỳ thông tin owner, data criticality, backup hay reusability, **không kết luận được phép xóa** chỉ từ trạng thái kỹ thuật.

## 7. Lab tái hiện orphan và dọn đúng project mà không xóa dữ liệu

Lab được thiết kế để **không cần chạy prune toàn daemon**, không yêu cầu cổng host, Docker socket mount, database hay credential thật. Chỉ có hai Alpine containers và một named volume. Bạn sẽ tạo container `legacy` bằng một override, sau đó vận hành project chỉ với base file để quan sát orphan.

### 7.1. Điều kiện và phạm vi an toàn

- Docker Compose plugin và Docker Engine/Desktop chạy **Linux containers**.
- Có thể pull `alpine:3.20`.
- Chạy trong thư mục riêng, Docker context **dev/lab**, không dùng trên production.
- Không có project quan trọng nào đang dùng tên `orphan-scope-lab` trên daemon này.
- Không chạy các lệnh `docker system prune`, `docker volume prune` hay `down -v` trong các bước bắt buộc.
- Chỉ thao tác với **project `orphan-scope-lab`** đã xác minh, không dò/xóa tài nguyên của project khác.

Cấu trúc:

```text
orphan-scope-lab/
├── compose.yaml
└── compose.legacy.yaml
```

Nếu trước đó bạn đã từng chạy lab và còn named volume, dữ liệu cũ có thể được giữ theo đúng semantics; tránh gán kết quả cũ là do lần chạy mới. Đặt một tên project riêng theo chính sách của môi trường nếu cần isolation; khi đó điều chỉnh filter labels theo tên thực.

### 7.2. File `compose.yaml` — service còn dùng

```yaml
name: orphan-scope-lab

services:
  keeper:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "while :; do sleep 30; done"]
    volumes:
      - lab_state:/state

volumes:
  lab_state:
```

Ý nghĩa:

- `keeper` là service luôn có trong base Compose model.
- `lab_state:/state` là named volume thuộc project, không phải bind mount `./lab_state`.
- Shell loop giữ container chạy để `exec` kiểm tra dữ liệu.
- Không dùng `ports`/`privileged`, không kết nối Docker socket, không gắn bất kỳ host path nhạy cảm nào.

### 7.3. File `compose.legacy.yaml` — service sẽ thành orphan

```yaml
services:
  legacy:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "while :; do sleep 30; done"]
```

Override này **chỉ thêm service `legacy`** vào cùng project. Nó không tạo namespace/project mới, vì khi ghép `-f compose.yaml -f compose.legacy.yaml`, base vẫn có `name: orphan-scope-lab`.

### 7.4. Bước 1 — Xem Docker context, config và service list

Trong thư mục lab:

```bash
docker context show
docker compose version

docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  config --services
```

Kỳ vọng hai service:

```text
keeper
legacy
```

Thứ tự hiển thị có thể khác. Kiểm tra tên project hiệu lực bằng `docker compose ... config` nếu cần; đừng chỉ đoán theo tên thư mục.

### 7.5. Bước 2 — Tạo cả hai service trong đúng project

```bash
docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  up -d

docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  ps -a
```

Kỳ vọng có hai containers running tương ứng `keeper` và `legacy`. Không copy tên container cụ thể để viết script vì tên phụ thuộc Compose version/project configuration; dựa vào labels hoặc `docker compose ps -q SERVICE`.

Xem container labels của project:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

Đây là lệnh **chỉ xem**; không xóa gì.

### 7.6. Bước 3 — Ghi một file nhỏ trong named volume

```bash
docker compose \
  -f compose.yaml \
  -f compose.legacy.yaml \
  exec -T keeper sh -c '
    printf "keep-this-data\n" > /state/proof.txt
    cat /state/proof.txt
  '
```

Kỳ vọng:

```text
keep-this-data
```

File `proof.txt` được ghi vào `lab_state`, **không** phải writable layer của `keeper`. Bằng chứng này giúp tách sự kiện xóa orphan container khỏi sự kiện mất data volume.

### 7.7. Bước 4 — Giả lập release mới không còn `legacy`

**Không cần sửa/xóa bất kỳ file nào.** Chỉ dùng bộ Compose file khác:

```bash
docker compose -f compose.yaml config --services
docker compose -f compose.yaml ps -a
```

Với file base duy nhất, service list bây giờ chỉ có `keeper`. Container `legacy` vẫn còn trên daemon vì không có lệnh nào xóa nó. Compose có thể phát cảnh báo orphan tùy CLI version/config; dựa thêm vào label inventory:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

Ghi nhận:

- Container `keeper` thuộc service vẫn còn trong effective model.
- Container `legacy` thuộc **cùng project**, nhưng service `legacy` không còn trong model base.
- Vì vậy `legacy` là ứng viên orphan **đúng theo mục đích bài lab**.

**Ngoài lab, đừng lập tức xóa chỉ vì cùng pattern này.** Phải xem work-in-flight, logs, mounts, owner và khả năng một file/profile khác vẫn cố ý tạo service đó.

### 7.8. Bước 5 — Nếu CLI có dry-run, xem trước kế hoạch

Docker Compose có chế độ dry-run trên các CLI hỗ trợ, có thể xem help:

```bash
docker compose --help
```

Nếu `--dry-run` có mặt và áp dụng được cho command bạn cần:

```bash
docker compose \
  --dry-run \
  -f compose.yaml \
  up -d --remove-orphans
```

**Caveat:** dry-run mô phỏng/hiển thị kế hoạch theo khả năng CLI, không phải một giao dịch khóa trạng thái Docker Engine. Một container có thể thay đổi trạng thái giữa preview và thao tác thật; phải đọc lại trạng thái khi vận hành production. Nếu phiên bản không hỗ trợ dry-run, **không cần ép chạy**: dùng `config`, `ps -a` và kiểm tra labels như trên.

### 7.9. Bước 6 — Dọn orphan của đúng project

Chỉ khi `legacy` đúng là container lab, không có dữ liệu cần giữ và đang dùng Docker context lab:

```bash
docker compose -f compose.yaml up -d --remove-orphans
```

Đối chiếu:

```bash
docker compose -f compose.yaml ps -a

docker ps -a \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

Kỳ vọng còn container `keeper`, và container `legacy` đã bị remove. Nếu một container `legacy` vẫn xuất hiện, kiểm tra labels, project identity, effective model, CLI logs và các container IDs; không chuyển sang prune toàn daemon để “xóa sạch bằng mọi giá”.

### 7.10. Bước 7 — Chứng minh named volume không bị xóa

```bash
docker compose \
  -f compose.yaml \
  exec -T keeper cat /state/proof.txt
```

Kỳ vọng:

```text
keep-this-data
```

Đây là bằng chứng thực nghiệm rằng `up --remove-orphans` trong lab đã dọn **container orphan**, nhưng **không chủ đích xóa named volume** `lab_state`.

Xem volume:

```bash
docker compose -f compose.yaml volumes

docker volume ls \
  --filter "label=com.docker.compose.project=orphan-scope-lab"
```

Tên thực có thể là `orphan-scope-lab_lab_state` theo naming mặc định thông thường, nhưng phải đọc output; đừng hardcode nếu project/volume name đã thay bằng `-p`, `name` hay `external`.

### 7.11. Bước 8 — Dừng toàn stack và kiểm tra persistence

```bash
docker compose -f compose.yaml down

docker compose -f compose.yaml volumes

docker compose -f compose.yaml up -d

docker compose -f compose.yaml \
  exec -T keeper cat /state/proof.txt
```

Nếu vẫn ở đúng daemon/project và named volume còn, kết quả kỳ vọng:

```text
keep-this-data
```

`down` xóa service container/network được Compose quản lý nhưng **giữ named volume mặc định**. File nằm trong volume nên đọc lại sau `up` mới. Điều đó khác file chỉ ghi vào writable layer của container cũ.

### 7.12. Bước 9 — Đóng lab mà không tự xóa data

```bash
docker compose -f compose.yaml down
```

Dữ liệu `proof.txt` vẫn nằm trong `lab_state` trừ khi có thao tác khác xóa volume. Đây là **trạng thái phù hợp để chứng minh retention**.

Nếu mục đích của lab là xóa cả data disposable, chỉ sau khi đã xác nhận đúng context/project/owner và chấp nhận **mất dữ liệu**:

```bash
# TÙY CHỌN CÓ TÍNH PHÁ HỦY: chỉ cho project lab disposable.
docker compose -f compose.yaml down -v
```

**Không xem dòng trên là bước bắt buộc**, không copy sang production và không thay bằng `docker volume prune`. Nếu một volume được tham chiếu bởi container khác hoặc external, semantics có thể khác; phải điều tra cụ thể thay vì ép xóa.

### 7.13. Bài học rút ra từ lab

| Quan sát | Kết luận đúng |
| --- | --- |
| `legacy` running nhưng không trong model base. | Đó có thể là **orphan của project** dù container chưa `Exited`. |
| `keeper` vẫn chạy sau `up --remove-orphans`. | Lệnh reconcile services hiện tại, không phải dừng toàn stack. |
| `legacy` bị gỡ khi model chỉ có `keeper`. | Orphan cleanup phụ thuộc **service list hiện hành** và project identity. |
| File `proof.txt` còn sau orphan cleanup. | Xóa container orphan không mặc định xóa named volume. |
| File `proof.txt` còn sau `down` rồi `up`. | Named volume được giữ qua việc xóa/recreate container thông thường. |
| `down -v` có thể xóa `lab_state`. | Volume cleanup là **quyết định mất dữ liệu riêng**, không phải bước dọn orphan thông thường. |

## 8. Backup và rollback trước khi dọn dữ liệu bền vững

### 8.1. Dữ liệu cần backup khác nhau theo ứng dụng

| Loại dữ liệu | Nguồn có thể nằm ở đâu? | Yêu cầu backup |
| --- | --- | --- |
| PostgreSQL | Named volume gắn `PGDATA`. | Logical backup `pg_dump` hoặc backup/snapshot đúng quy trình DB, thử restore. |
| Redis | Named volume `/data` nếu bật RDB/AOF. | Backup nhất quán với chính sách persistence/replication, tránh copy file nóng tùy tiện. |
| User uploads | Named volume/bind mount hoặc writable layer viết sai path. | Quiesce/snapshot/copy có kiểm soát, xác nhận danh sách và checksums nếu cần. |
| TLS keys/certificates | Named volume proxy `/data`/secret store. | Bảo vệ confidentiality, retention, restore và CA trust. |
| CI scratch data | Named volume/tạm của từng job. | Có thể disposable nếu policy/job owner cho phép; không giả định mọi volume CI đều rác. |
| Docker image rollback | Local image/tag/digest hoặc registry. | Lưu digest/release manifests và verify có thể pull lại, không chỉ giữ một mutable tag. |
| Audit logs | Logging driver, external log system. | Retention/privacy/incident policy; không xóa bằng remove container trước khi lưu log cần thiết. |

**Quan trọng:** `docker cp` hoặc `tar` trực tiếp thư mục PostgreSQL **đang ghi** không tự tạo backup nhất quán. Với DB có write-ahead logging/transactions, cần logical/physical backup đúng cơ chế DB hoặc snapshot được phối hợp, kiểm chứng restore. Không bao giờ thử “dọn volume” để sửa lỗi schema hoặc permission.

### 8.2. Backup không đầy đủ nếu chưa thử restore

Một kế hoạch backup nên ghi:

1. Project, service, volume name/driver, mount target và timestamp.
2. Chủ sở hữu, độ nhạy cảm, encryption và nơi lưu backup.
3. Điểm nhất quán (dừng writer, snapshot có coordinated quiesce hoặc DB-native tool).
4. Kiểm tra artifact tồn tại, checksum/metadata nếu thích hợp.
5. **Thử restore** vào môi trường riêng, đo RPO/RTO thực tế.
6. Hướng dẫn phục hồi khi Docker context/project name thay đổi.
7. Retention và thời điểm được phép xóa bản backup cũ.

Một volume rỗng theo `docker volume inspect` không thể được kết luận chỉ từ metadata; inspect không liệt kê file content. Nếu owner không biết dữ liệu là gì, ưu tiên giữ và xác minh, không thử prune.

### 8.3. Rollback khác nhau theo loại tài nguyên

| Sau thao tác | Có thể rollback ra sao? | Mức khó |
| --- | --- | --- |
| Stop container | `docker compose start`/`up` theo model phù hợp nếu container vẫn tồn tại. | Thường thấp, nhưng vẫn có downtime/state. |
| Remove orphan container | Tạo lại từ image/config đã lưu; **writable layer cũ không tự phục hồi**. | Trung bình/cao nếu log hoặc file nằm trong layer. |
| Remove image | Pull/rebuild từ registry/artifact/digest đã kiểm tra. | Tùy registry/network, có thể không khôi phục được version cũ. |
| Remove network | Tạo lại theo cấu hình nếu không có dependencies bên ngoài. | Có thể đổi IP/alias/routing; cần xác minh. |
| Remove named volume | Restore từ backup/snapshot hợp lệ, app phải nhận đúng mount/owner. | **Cao**, có thể không thể nếu không có backup. |
| Remove build cache | Build lại. | Thường ảnh hưởng thời gian/chi phí, không phải data runtime. |

Không hứa “xóa rồi up lại sẽ tự phục hồi” cho database volumes, uploaded files, TLS private keys hoặc dữ liệu ở writable layer.

## 9. Một runbook bảo trì có kiểm soát

### 9.1. Giai đoạn 1 — Xác minh mục tiêu và rủi ro

Ghi:

```text
Change ticket: [ID theo tổ chức]
Operator: [người được quyền]
Docker context: [staging/prod/local]
Compose project: [tên chính xác]
Compose files: [-f base + overrides]
Profiles: [danh sách]
Release/commit: [ID]
Cleanup goal: [orphan drift / disk pressure / CI retention]
Candidates: [IDs/names/labels/owners]
Data criticality: [disposable / durable / unknown]
Backup and restore test: [nếu liên quan data]
Maintenance window: [nếu có downtime]
Approval: [chủ sở hữu]
Rollback: [phương án cụ thể]
```

**Không dùng placeholder trong báo cáo thật.** Ghi giá trị quan sát được và policy đã phê duyệt, không đoán.

### 9.2. Giai đoạn 2 — Xem trước phạm vi thực tế

```bash
docker context show
docker compose config --services
docker compose ps -a
docker compose volumes

docker ps -a
docker image ls -a
docker network ls
docker volume ls
docker system df -v
```

Ghi nhận những objects bị dự kiến tác động. Phân biệt **inventory project** với **inventory toàn daemon** và không trộn counts.

Nếu có dry-run và công cụ hỗ trợ đúng command, dùng nó làm một nguồn bằng chứng bổ sung, không thay manual review. Bất kỳ lệnh có xóa thực sự vẫn cần kiểm chứng thời điểm chạy vì Docker objects có thể thay đổi.

### 9.3. Giai đoạn 3 — Chọn hành động nhỏ nhất đủ giải quyết mục tiêu

- **Orphan từ release cũ:** sau khi xác định model/files đúng, dùng `up --remove-orphans` trong project phù hợp.
- **Dừng project dev nhưng giữ dữ liệu:** `docker compose down` không `-v`.
- **Stopped container thuộc một service cụ thể:** dùng `docker compose rm` theo service đã duyệt, không `container prune` global.
- **Network của project đã dừng:** `down` xử lý phần network do Compose quản lý; với external network, yêu cầu owner xác minh riêng.
- **Một image cụ thể không còn cần:** review refs/rollback rồi mới dùng `docker image rm <ID>` theo quy trình approved, không image prune `-a` toàn daemon.
- **Build cache lớn:** cân nhắc `docker builder prune` có policy/filters phù hợp trên builder được quản lý.
- **Một volume disposable xác định:** backup/confirm và chỉ remove **đúng tên thực** sau khi chắc không còn container refs, không volume prune global.
- **Chỉ thiếu disk:** phân loại images/containers/volumes/build cache/logs; không giả định named volume là thứ nên xóa đầu tiên.

### 9.4. Giai đoạn 4 — Thực thi, quan sát và kiểm tra hậu điều kiện

Sau thay đổi được phê duyệt:

1. Kiểm tra exit code và stdout/stderr của command.
2. Chụp lại `docker compose ps -a`, logs cần thiết và labels.
3. Kiểm tra service còn chạy/được khởi động lại theo yêu cầu.
4. Kiểm tra network DNS, volume mounts và app-level read/write.
5. Đo `docker system df -v` **trước và sau**, nhưng không gán mọi thay đổi toàn daemon cho cleanup của một project khi có các jobs khác chạy song song.
6. Xác minh backups và app dữ liệu còn nguyên; xem alerts/OOM/logs.
7. Ghi danh sách objects đã xóa, thời điểm và người duyệt.
8. Nếu không đạt, rollback config/image/network hoặc restore data theo playbook, không chạy prune thêm để chữa lỗi.

### 9.5. Giai đoạn 5 — Cải tiến để tránh tích tụ trở lại

- Mỗi môi trường dùng project name rõ ràng và ổn định.
- CI jobs dùng project names duy nhất, cleanup trong `finally/trap` theo **đúng project**.
- Không tự tạo anonymous volume cho data cần giữ lâu dài.
- Với named volumes có owner, gắn labels/metadata hỗ trợ inventory và retention nếu phù hợp.
- Log rotation/retention giảm nguy cơ disk đầy do stdout/stderr.
- Image pinning và rollback retention được định nghĩa trước khi xóa images.
- Giám sát disk free, inode free, Docker root filesystem/VM, alert trước khi hết chỗ.
- Tránh chạy nhiều release với cùng project name nhưng khác file/model mà không điều phối.

## 10. CI, dev workstation và shared host: mỗi nơi có chiến lược khác nhau

### 10.1. Development machine cá nhân

Trên máy dev cá nhân, bạn thường muốn:

- Dọn containers/project đã bị bỏ sau khi đổi branch.
- Giữ named volumes phục vụ database local nếu còn cần làm việc.
- Giữ ít nhất một số images để làm việc offline và rollback nhanh.
- Dọn build cache theo ngưỡng disk free thay vì mỗi lần build.
- Hiểu Docker Desktop dùng VM/disk image nên mức dung lượng host báo có thể khác `docker system df`.

**Workflow phù hợp:** từ repository đúng, `docker compose config` và `ps -a`, kiểm tra orphan bằng labels, rồi `up --remove-orphans` khi chắc service cũ không cần. Không dùng `system prune -a --volumes` hàng ngày chỉ vì Docker Desktop báo thiếu dung lượng.

### 10.2. CI shared runner

Khi nhiều jobs cùng dùng một Docker daemon:

```text
Docker Engine (shared runner)
├── project ci-101: test + cache
├── project ci-102: test + database
├── project ci-103: build helper
└── standalone builder/cache
```

Nếu job `ci-101` chạy `docker container prune` hoặc `docker image prune -a`, nó có thể tác động artifacts/containers **của job 102/103**, dù job đang chạy trong thư mục riêng. Docker Engine không tự tạo namespace isolation cho prune theo current working directory.

Nên:

1. Mỗi job có **project name duy nhất**.
2. Tạo network/containers/volumes trong project scope.
3. Dùng `docker compose -p "$project" ... down --remove-orphans` khi job kết thúc nếu phù hợp.
4. Chỉ dọn named volumes disposable của **đúng job** khi đã có policy rõ, không prune toàn daemon.
5. Thu log/test artifacts/DB snapshots cần thiết trước khi remove containers.
6. Cấp quyền Docker daemon cho CI theo least privilege; Docker API/socket có quyền host cao.
7. Giới hạn số jobs đồng thời và cấu hình retention ở cấp runner/daemon.
8. Không reuse project name chỉ là `test` hay `default` trên shared host.

### 10.3. Bash CI sample giữ exit code và không xóa volume

Ví dụ **chỉ dành cho job disposable**, chạy từ repo có `compose.yaml` và service `tests` đã được định nghĩa. Đây là khuôn mẫu workflow, không phải lab orphan ở mục 7:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_JOB_ID:?CI_JOB_ID must be unique}"
project="ci_${CI_JOB_ID}"

cleanup() {
  rc=$?
  docker compose -p "$project" -f compose.yaml \
    down --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT

docker context show

docker compose -p "$project" -f compose.yaml \
  config --quiet

docker compose -p "$project" -f compose.yaml \
  up -d

docker compose -p "$project" -f compose.yaml \
  run --rm -T tests
```

Giải thích:

- `CI_JOB_ID` bắt buộc, tránh fallback `local` gây đụng project trên shared runner.
- `-p` giữ tên project nhất quán ở `config`/`up`/`run`/`down`.
- `trap cleanup EXIT` chạy khi script exit, và lưu `rc` trước khi cleanup để không biến test failed thành success.
- `down --remove-orphans` chỉ xử lý containers/network của **project job đó** theo model/labels, không yêu cầu prune toàn daemon.
- **Named volumes không bị xóa** vì không có `-v`; điều này an toàn cho dữ liệu cần giữ nhưng có thể để lại CI volume có dữ liệu disposable. Nếu policy CI cần giải phóng data mỗi job, thiết kế quy trình **xóa đúng project volumes** sau khi thu backup/artifacts và xác minh owner, thay vì biến `prune` thành bước cuối của mọi job.
- `|| true` chỉ ở cleanup để không ghi đè lỗi test; dùng nó quanh lệnh kiểm thử chính sẽ che failure.
- Docker context phải được runner quản lý và khóa đúng môi trường; project name duy nhất **không** tự bảo vệ khỏi một daemon production bị kết nối nhầm.

**Giới hạn:** một script bị kill cứng hoặc runner host mất điện có thể không thực thi `trap`. Cần job janitor riêng có inventory/TTL/owner rõ ràng; không dùng prune global để “thu hồi toàn bộ” khi không biết dữ liệu của ai.

### 10.4. CI Windows PowerShell

PowerShell dùng `$LASTEXITCODE`, không dùng `$?` như một exit code số. Một skeleton:

```powershell
if ([string]::IsNullOrWhiteSpace($env:CI_JOB_ID)) {
    throw 'CI_JOB_ID must be unique'
}
$project = "ci_$($env:CI_JOB_ID)"

docker compose -p $project -f compose.yaml config --quiet
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose -p $project -f compose.yaml up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose -p $project -f compose.yaml run --rm -T tests
$testExitCode = $LASTEXITCODE

docker compose -p $project -f compose.yaml down --remove-orphans
exit $testExitCode
```

Đây là ví dụ minh họa exit code; nếu CI cần cleanup cả khi `up` thất bại, dùng `try`/`finally` theo PowerShell version, nhưng phải tránh che lỗi gốc hoặc chạy `down` ở project sai. PowerShell 5.1 không hỗ trợ `&&` giống Bash.

### 10.5. Production single host

Với single-host production:

- Maintenance window rõ, khả năng downtime và tác động network clients đã được đánh giá.
- Backup/restore DB, uploads, certs, config cùng retention policy.
- Orphan từ service rename có thể chứa work-in-flight; dừng graceful và drain trước.
- Images bản đang chạy + bản rollback được pin digest và có registry mirror/artifact khi cần.
- Không xóa external networks/volumes mà service khác hoặc deployment kỳ tới còn dùng.
- Log retention, disk/VM pressure, alerting và incident forensics được ưu tiên.
- `docker compose down` có thể dừng toàn stack; không dùng nó khi chỉ cần một cleanup phạm vi nhỏ có cách an toàn hơn.
- Sau cleanup kiểm tra app-level health, database query và network DNS/ports, không chỉ Docker exit code.

## 11. Khi host hết đĩa: đừng bắt đầu bằng `prune --volumes`

### 11.1. Đo đúng tài nguyên đang chiếm dung lượng

```bash
docker system df
docker system df -v
docker ps -a --size
docker volume ls
```

Các số đo có phạm vi khác nhau:

- `docker system df -v` báo Docker-managed images, containers, volumes, build cache **của toàn daemon**.
- `docker ps --size` cho writable layer size ước lượng; không thay việc đo named volumes, logs hay shared image layers.
- `docker volume inspect` cho metadata, **không phải** dung lượng logical/physical của file bên trong.
- Host filesystem, Docker Desktop VM disk, remote volume mounts và log driver có thể chiếm không gian không được phản ánh đầy đủ bởi một số `docker ... df`.
- Image layers có thể dùng chung; cộng image size theo từng container sẽ double-count.

Đối với database volume, kiểm tra dung lượng bằng công cụ ứng dụng/storage được phê duyệt; không xóa WAL/AOF/postgres files trực tiếp để “dọn nhanh”.

### 11.2. Thứ tự ưu tiên khi có disk pressure

Một trình tự tham khảo, **không** thay runbook tổ chức:

1. **Xác minh nơi hết đĩa**: Docker root filesystem, VM disk, app bind mount, remote volume hay inode quota?
2. **Ghi hiện trạng**: disk free, inode free, `docker system df -v`, services affected, logs/alerts.
3. **Ngăn mất dữ liệu**: xác định database/logging/backup có đang ghi và cần giữ không.
4. **Ưu tiên đối tượng tái tạo được có owner**: CI artifacts hết hạn, build cache theo policy, images cũ có digest/artifact, containers dev bỏ không.
5. **Giữ named volumes không rõ ownership**: có thể chứa database, uploads, certs dù Docker đánh dấu unused.
6. **Dọn từng bước nhỏ**, xem thay đổi disk sau mỗi bước; không thực thi nhiều prune rộng đồng thời.
7. **Nếu không đủ chỗ**, mở rộng disk/VM, chuyển data sang storage phù hợp hoặc dừng workload có kiểm soát; không xóa database volume để cứu host.
8. **Sau sự cố**, sửa log rotation/retention, cảnh báo disk/inode và quy trình CI cleanup để không tái diễn.

### 11.3. Lệnh nào không liên quan trực tiếp đến vấn đề?

| Triệu chứng thực | Một “cách sửa nhanh” sai | Hướng đúng |
| --- | --- | --- |
| PostgreSQL WAL làm volume tăng | `docker volume prune` hoặc xóa WAL bằng `rm`. | Kiểm tra DB retention, replication slots, backup/WAL archiving theo PostgreSQL. |
| Caddy cert volume lớn | `down -v`. | Kiểm tra cert lifecycle/storage, backup và sự cố issuance. |
| Container logs chiếm host disk | `image prune -a`. | Kiểm tra log driver, rotation/retention, tăng disk theo policy. |
| Build cache nhiều GB | `volume prune --all`. | Dùng build cache cleanup có scope/filters, không đụng database volumes. |
| CI jobs để lại containers | `system prune -a --volumes`. | Dùng unique project names và cleanup job/project có owner. |
| Một orphan app service | `network prune` toàn daemon. | Kiểm tra effective model và `up --remove-orphans` đúng project. |
| Docker Desktop disk image lớn dù data ít | Xóa volumes không phân loại. | Đối chiếu Docker Desktop VM disk usage, reclaim settings, host free space và retention. |

## 12. Tình huống thường gặp: tại sao một cleanup có thể sai?

### 12.1. Case A — Đổi branch làm worker bị coi orphan

**Bối cảnh:** Branch A dùng `-f compose.yaml -f compose.worker.yaml`, branch B chỉ dùng `-f compose.yaml` trên cùng project name.

**Triệu chứng:** `up --remove-orphans` ở branch B dừng/xóa worker từ A dù worker đang xử lý queue.

**Điều tra:** project labels, service names của cả hai effective models, release/CI ownership, trạng thái work-in-flight, logs.

**Hướng xử lý:** không dùng cùng project name cho hai nhánh nếu muốn chạy song song; hoặc duy trì file set/phối hợp rollout. Khi chủ động retire worker, drain và xác minh job ack/idempotency rồi mới remove. Không gắn `--remove-orphans` tự động vào mọi `up` nếu các developers/CI dùng chung project chưa được điều phối.

### 12.2. Case B — Volume bị xóa sau khi database đã down

**Bối cảnh:** Operator chạy `docker compose down` cho maintenance, sau đó `docker volume prune --all` vì Docker báo nhiều unused named volumes.

**Triệu chứng:** Database lên lại với cluster trống hoặc lỗi không có data.

**Nguyên nhân:** Container đã bị remove nên volume không còn runtime references; prune có thể xem volume đủ điều kiện dù nó vẫn là dữ liệu bền vững của project.

**Phòng tránh:** không prune named volumes trên daemon có dữ liệu chưa review. Dùng `docker compose volumes`/`docker volume inspect` trước, backup/restore test, và phân loại theo owner. Nếu dữ liệu đã bị xóa, khôi phục từ backup DB/volume, không kỳ vọng tạo lại volume tự phục hồi file.

### 12.3. Case C — Image rollback bị xóa

**Bối cảnh:** Deploy `myapp:v2`, image `myapp:v1` vẫn được giữ local để rollback nhưng không container nào tham chiếu. Operator chạy `docker image prune -a`.

**Triệu chứng:** Rollback cần pull `v1` nhưng registry không còn tag/host mất internet.

**Phòng tránh:** pin digest và giữ artifact/registry retention; kiểm tra unused images vs approved rollback images, không chọn `-a` chỉ vì “không có container chạy”.

### 12.4. Case D — Dọn nhầm Docker context

**Bối cảnh:** Laptop có `docker context` đang trỏ production server, nhưng operator đứng trong thư mục lab rồi chạy `docker system prune`.

**Triệu chứng:** Các projects khác trên production mất stopped containers/images/cache, có thể ảnh hưởng phục hồi.

**Nguyên nhân:** Docker prune tác động **daemon đang được kết nối**, không bị giới hạn bởi current working directory.

**Phòng tránh:** bắt buộc xác nhận context/server identity trước các thao tác phá hủy; dùng môi trường test biệt lập, yêu cầu phê duyệt và nhất quán project flags. Không dựa vào tên thư mục trên laptop.

### 12.5. Case E — Network không có container nhưng vẫn cần

**Bối cảnh:** Một external bridge network chỉ được gắn khi batch jobs chạy buổi tối; giờ trưa network rỗng.

**Triệu chứng:** Network bị `docker network prune` xóa, batch job tối thất bại vì external network không tồn tại.

**Phòng tránh:** network rỗng không bằng “không có owner”. Giữ theo metadata/retention; nếu thật sự retire, cập nhật Compose job phụ thuộc và owner phê duyệt.

### 12.6. Case F — Orphan chưa xóa nhưng thực ra sai project

**Bối cảnh:** Service rename từ `worker_old` sang `worker`, operator chạy `up --remove-orphans` nhưng container cũ còn.

**Khả năng:** container cũ thuộc `-p other-project`, Docker context khác, không có Compose project labels tương ứng, hoặc service đang được định nghĩa ở effective model khác.

**Điều tra:** `docker context show`, `docker compose config --services`, `docker ps -a` với project labels; kiểm tra container ID/labels thay vì lọc prefix name.

**Hướng xử lý:** xác định owner của container còn lại. Không dùng `docker rm -f` trên ID chưa được xác minh để “xóa sạch”.

### 12.7. Case G — File quan trọng nằm trong writable layer orphan

**Bối cảnh:** `legacy` ghi file `/app/uploads/file.jpg` nhưng Compose chỉ mount volume ở `/data`. Service bị rename rồi `--remove-orphans` xóa container.

**Hậu quả:** Container writable layer chứa file có thể bị mất khi container được remove, dù named volume `/data` còn nguyên.

**Phòng tránh:** trước khi remove orphan, xem `Mounts` và **đường dẫn thật ứng dụng ghi**; nếu có dữ liệu trong writable layer, backup/copy qua quy trình có kiểm soát khi container cũ còn tồn tại. Không coi việc không có named volume trong orphan là bằng chứng container vô giá trị.

### 12.8. Case H — System prune ít giải phóng disk hơn kỳ vọng

**Bối cảnh:** `docker image ls` cộng size tưởng 20 GiB, sau image prune chỉ giải phóng 2 GiB.

**Nguyên nhân:** image layers shared, images còn được containers tham chiếu, build cache khác và data nằm ở volumes/logs.

**Hướng xử lý:** dùng `docker system df -v` để phân biệt shared/unique, kiểm tra host filesystem. Không tiếp tục `volume prune --all` chỉ vì lần prune đầu ít tác dụng.

## 13. Sổ tay thao tác theo loại tài nguyên

Bảng dưới đây tách **lệnh quan sát** và **lệnh thực thi có nguy cơ**. Những lệnh có phá hủy chỉ nên thực hiện sau các bước phê duyệt ở mục 9; không phải tất cả đều cần chạy trong một đợt bảo trì.

| Mục tiêu | Quan sát trước | Hành động nhỏ nhất sau phê duyệt | Cấm suy luận |
| --- | --- | --- | --- |
| Xác nhận orphan của project | `config --services` + `ps -a` + project/service labels. | `docker compose up -d --remove-orphans` với bộ `-f`/profile đúng. | Orphan = mọi `Exited`. |
| Dừng stack nhưng giữ data | `config`, `ps`, volumes, downtime window. | `docker compose down`. | `down` không ảnh hưởng người dùng. |
| Xóa container service đã dừng | `compose ps -a`, logs và mounts. | `docker compose rm SERVICE` với service hiện trong model. | Stopped container không chứa chứng cứ. |
| Dọn image cụ thể | Image ID/digest, container refs, rollback manifest. | `docker image rm IMAGE` khi không còn dùng. | Không có running container = image không cần. |
| Gỡ custom network cụ thể | `network inspect`, external/shared references. | `docker network rm NETWORK` nếu owner phê duyệt. | `Containers={}` = không ai sẽ dùng ngày mai. |
| Xóa named volume cụ thể | `volume inspect`, mount refs, backup/restore. | `docker volume rm VOLUME` sau khi chắc không còn dùng. | “Dangling” = data vô giá trị. |
| Dọn build cache | `system df -v`, builder policy. | `docker builder prune` theo quota/retention. | Build cache là database volume. |
| Giải phóng dung lượng toàn daemon | Disk/VM metrics và inventory mọi project. | Dọn từng nhóm có owner, scope và policy. | `system prune -a --volumes` là phép bảo trì không rủi ro. |

### 13.1. Lệnh xóa chính xác vẫn có thể làm mất dữ liệu

`docker volume rm VOLUME` ít rộng hơn `volume prune --all`, **nhưng vẫn phá hủy chính volume VOLUME**. “Xóa đúng đối tượng” chỉ giải quyết **scope**, không giải quyết bài toán **có quyền xóa hay không**.

Tương tự, `docker rm CONTAINER` có thể xóa writable layer, `docker image rm IMAGE` có thể phá rollback offline, và `docker network rm NETWORK` có thể phá lần deploy kế tiếp. Lệnh nhỏ nhất chỉ là một phần của safety review.

### 13.2. Nhìn docker events khi cần điều tra sự cố

Nếu vừa có một thao tác xóa ngoài ý muốn, một số runtime events có thể còn quan sát được trong Docker daemon/session. Docker events **không** phải hệ thống audit bền vững bảo đảm lịch sử vô hạn. Tùy policy/permissions, có thể cần:

- System logs và audit trail từ CI/CD hoặc host.
- Command logs/ticket/approval của người vận hành.
- Docker events còn được daemon giữ/streaming monitoring đã triển khai.
- Registry, artifact retention, volume snapshot catalog và backup job logs.
- Kiểm tra service health, DB state và data integrity.

Không tiếp tục xóa các objects khác để “tái tạo trạng thái” khi chưa xác định phạm vi incident.

### 13.3. Tránh race giữa inventory và cleanup

Trong lúc bạn đang `inspect`, CI job khác có thể:

- Tạo container mới cùng project name do project isolation kém.
- Gắn một volume hoặc network vốn đang unused.
- Pull image và thay tag digest.
- Remove container cũ, làm volume mất runtime reference.
- Thực hiện backup hoặc deploy đang dùng resource đó.

Vì vậy cleanup trên shared host cần lock/maintenance coordination ở cấp vận hành hoặc CI runner, và **recheck ngay trước thao tác phá hủy**. Một bản chụp inventory từ sáng không đủ để thực hiện prune lúc chiều.

### 13.4. Dùng labels để điều tra, không dùng labels để thay owner approval

Compose tự gắn labels cho project/service objects; bạn có thể thêm labels tùy chỉnh theo policy để ghi owner/environment/retention. Nhưng:

- Labels có thể thiếu, sai hoặc được clone từ cấu hình cũ.
- External resource có thể không có labels Compose.
- Volume có thể không còn attached nhưng vẫn cần giữ.
- Image có thể dùng chung giữa nhiều projects và không có owner project rõ.
- Một label `env=dev` không chứng minh rằng dữ liệu có thể xóa.

Hãy kết hợp labels với source control, deployment manifests, ticket/owner và tài liệu backup.

## 14. Bài tập tự đánh giá

### Câu 1 — Orphan có nhất thiết `Exited` không?

Một container `old_worker` đang `Up` và mang project label `shop`; current Compose model của `shop` chỉ có `api`.

**Đáp án:** Có thể là **orphan đang chạy**, vì orphan được xác định từ quan hệ service label với effective Compose model, không phải từ state `Exited`. Phải xác minh file set/profiles và work-in-flight trước khi remove.

### Câu 2 — Stopped service có là orphan không?

Container `db` đã `Exited` nhưng `services.db` vẫn tồn tại trong model.

**Đáp án:** Không chỉ vì nó stopped. Nó là container của service trong model, có thể chứa logs/writable layer cần điều tra; không coi là orphan theo trạng thái.

### Câu 3 — Hai Compose file khác nhau

Release A dùng `-f compose.yaml -f compose.worker.yaml`; release B chỉ dùng `-f compose.yaml`, cùng project.

**Đáp án:** `worker` từ A có thể bị B coi là orphan và bị xóa nếu dùng `--remove-orphans`. Phải điều phối releases/profiles hoặc dùng project names riêng nếu muốn chạy song song.

### Câu 4 — Lệnh nào chỉ dọn orphan theo project?

Chọn giữa `docker compose up -d --remove-orphans` và `docker container prune`.

**Đáp án:** `up --remove-orphans` nhắm vào orphan containers do Compose nhận diện trong project/model của lệnh hiện tại, đồng thời reconcile services. `container prune` dọn stopped containers đủ điều kiện trên **toàn daemon**.

### Câu 5 — `down` rồi `up`, named volume có mất không?

Project có `db_data` top-level named volume, chạy `docker compose down` rồi `up` với cùng project/context.

**Đáp án:** `down` mặc định **giữ named volume**, nên data thường còn nếu mount đúng vào service. `down -v` có thể xóa data đó; project name và path mount phải nhất quán.

### Câu 6 — `down -v` có xóa external volume không?

Compose khai báo `volumes.db_data.external: true`.

**Đáp án:** Compose không quản lý lifecycle external volume và `down -v` **không xóa external volume** theo semantics Compose. Nhưng external volume vẫn có thể bị tác động bởi lệnh Docker volume cleanup khác nếu đạt điều kiện/không được bảo vệ; cần owner/policy.

### Câu 7 — Image rollback không có container dùng

Image `myapp:v1` không còn container tham chiếu, nhưng là bản rollback cần khi outage; operator muốn chạy `docker image prune -a`.

**Đáp án:** Không nên coi image đó là unused “không quan trọng”. `image prune -a` có thể xóa image không được container tham chiếu, ảnh hưởng rollback offline. Giữ theo release retention/artifact policy.

### Câu 8 — Dangling image là gì?

Một image có tag `<none>`; có thể xóa ngay không?

**Đáp án:** Dangling là thuộc tính image/tag/reference. Vẫn cần kiểm tra container refs, cache/rollback và owner; `docker image prune` chỉ chọn dangling images đủ điều kiện theo CLI chứ không tự chứng minh data owner chấp thuận.

### Câu 9 — Network có `Containers={}`

Network `shared_gateway` không attached vào container tại thời điểm điều tra; job khác dự kiến dùng tối nay.

**Đáp án:** Không xóa chỉ vì đang unused. `docker network prune` có thể dọn khi đủ điều kiện; external/shared network cần owner và lịch sử sử dụng.

### Câu 10 — Volume không attached sau `down`

`db_data` không còn container refs; `docker volume prune --all` có thể chọn nó.

**Đáp án:** Đúng về nguy cơ: volume chưa gắn không có nghĩa dữ liệu vô giá trị. Phải backup/restore, xác minh retention và không dùng prune named volumes trên shared host bừa bãi.

### Câu 11 — `docker system df -v` cho 20 GiB images

Có thể nói project đang điều tra có 20 GiB images không?

**Đáp án:** Không. `system df -v` là **daemon-wide**; image layers có thể được chia sẻ giữa nhiều projects/containers. Cần phân bổ unique/shared và ownership riêng.

### Câu 12 — `docker image prune` và `docker image prune -a`

Chúng khác nhau ở đâu?

**Đáp án:** Mặc định image prune chủ yếu nhắm **dangling images**; `-a` mở rộng tới images không được container tham chiếu, gồm cả tagged images. `-a` có thể xóa bản rollback.

### Câu 13 — Lab `legacy` và `keeper`

Trong lab, `legacy` chỉ tồn tại khi ghép `compose.legacy.yaml`. Vì sao lệnh `docker compose -f compose.yaml up -d --remove-orphans` có thể xóa `legacy` mà giữ `keeper`?

**Đáp án:** Cùng project nhưng effective model hiện chỉ có `keeper`; `legacy` trở thành orphan, còn `keeper` là service hợp lệ được reconcile. Named volume `lab_state` của `keeper` vẫn giữ data theo default.

### Câu 14 — Thay Docker context nhưng giữ project name

Trên laptop chạy `docker context use staging` rồi `docker compose -p shop down`. Có thể tác động project `shop` trên production không?

**Đáp án:** Nếu context thực đang trỏ tới production, có. Project name không khóa host; phải xác minh Docker context/daemon. Không copy lệnh có thể gây downtime từ lab lên server production.

### Câu 15 — Build cache chiếm đĩa

Host báo build cache lớn, operator muốn `docker volume prune --all`.

**Đáp án:** Sai nhóm tài nguyên. Đánh giá `docker builder prune`/BuildKit policy với quyền và filters thích hợp; đừng xóa named volumes chỉ vì disk pressure do build cache.

### Câu 16 — Writable layer của orphan

Ứng dụng `old_api` ghi file uploads vào `/app/uploads` mà không mount volume. Dùng `--remove-orphans` có thể mất file không?

**Đáp án:** Có. Xóa container orphan gỡ writable layer của container cũ; nếu file chỉ nằm đó, nó không tự chuyển sang image/volume. Trước khi remove phải xác định write paths và backup/migrate nếu cần.

### Câu 17 — Lỗi vì Docker context remote

Bạn đứng trong thư mục lab của laptop nhưng `docker system prune` chạy trên server.

**Đáp án:** Prune tác động Docker daemon được chọn bởi context, **không** giới hạn theo current working directory. Đây là lý do phải xác minh daemon trước bước xóa.

### Câu 18 — Filter theo thời gian có an toàn tuyệt đối?

CI job chạy `docker image prune --filter "until=24h"` trên shared daemon.

**Đáp án:** Không. `until` không phải “last used”; có thể chọn image đã tạo lâu nhưng cần rollback. Filters phải kết hợp owner/retention và không thay người phê duyệt.

### Câu 19 — Dọn sạch có cần `--remove-orphans` ở mọi `up`?

Một nhóm dev chạy nhiều profiles và overrides khác nhau nhưng dùng cùng project name.

**Đáp án:** Không. `--remove-orphans` ở model rút gọn có thể xóa service thuộc override khác. Cần project identity/file set ổn định hoặc tách projects theo developer/branch.

### Câu 20 — CI bị kill cứng, cleanup trap có chạy không?

Runner bị tắt nguồn khi job đang chạy; script có `trap cleanup EXIT`.

**Đáp án:** Không bảo đảm. Các signals/host crashes có thể bỏ qua trap; cần job janitor với inventory, project-specific ownership/TTL và policy thay vì prune global.

### Câu 21 — Image layers shared và disk reclaimed

Ba containers dùng cùng image; image size hiển thị lớn nhưng dọn một container gần như không giải phóng disk.

**Đáp án:** Shared image layers không bị copy toàn bộ cho mỗi container. Container removal chủ yếu gỡ writable layer; image layers được chia sẻ, nên disk reclaimed ít hơn cộng kích thước image theo container.

### Câu 22 — Có nên dùng `--force` để xóa volume đang referenced?

Một named volume báo “in use” khi `docker volume rm`.

**Đáp án:** Không nên ép gỡ refs/stop containers không xác định chỉ để “dọn được”. Xác minh container nào đang dùng và owner; nếu chứa DB thì cần quiesce/backup, không xóa bừa.

### Câu 23 — Vì sao `docker compose rm legacy` không xử lý được orphan?

Service `legacy` đã bị xóa khỏi current Compose model.

**Đáp án:** `docker compose rm` hoạt động theo services trong model và có thể không nhận `legacy` là service hợp lệ; cần xác minh labels/orphan và dùng `up/down --remove-orphans` với đúng project/model hoặc quy trình explicit ID được phê duyệt.

### Câu 24 — Phân biệt áp lực ổ đĩa

`docker system df -v` cho thấy build cache 8 GiB, volumes 200 GiB, nhưng service Postgres đang dùng 190 GiB data thật.

**Đáp án:** Cần đánh giá build cache cleanup trước theo retention, và mở rộng/giải quyết policy database theo chuyên môn; không prune volumes để giải phóng lớn nhất nếu đó là dữ liệu sản xuất.

## 15. Checklist bảo trì và nâng cấp

Trước cleanup:

- [ ] Docker context/server ID và quyền vận hành được xác minh.
- [ ] Project name, `-p`/`COMPOSE_PROJECT_NAME`/`name`, file `-f`, profiles, commit/release đã được ghi lại.
- [ ] `docker compose config --services` khớp dịch vụ đang được vận hành.
- [ ] Orphan candidates được đối chiếu project/service labels, không lọc chỉ theo prefix container name.
- [ ] Stopped containers được phân biệt với orphan và logs/writable layers đã được xem.
- [ ] Images được kiểm tra references, build/pull availability và rollback retention.
- [ ] Networks được kiểm tra containers/labels, external/share usage và owner.
- [ ] Volumes được kiểm tra tên thực, driver, mounts, owner, backup và restore test.
- [ ] Data criticality được xác định; object không rõ owner được giữ lại.
- [ ] Lệnh dọn được chọn có **scope nhỏ nhất**; không chọn `system prune -a --volumes` như mặc định.
- [ ] Nếu CLI hỗ trợ dry-run, đã xem kế hoạch nhưng không coi đó là đảm bảo tuyệt đối.
- [ ] Có maintenance window/approval nếu có thể gây downtime.
- [ ] CI và các project khác được điều phối để tránh race.
- [ ] Có rollback plan phù hợp loại tài nguyên và backup trước khi xóa data.

Sau cleanup:

- [ ] Ghi lại chính xác containers/images/networks/volumes đã thay đổi.
- [ ] `docker compose ps -a` và `docker ps -a` cho thấy service còn đúng.
- [ ] Volumes bền vững và mounts data được xác nhận không bị xóa/đổi nhầm.
- [ ] App-level health/read-back, DB query, network DNS và external reachability đạt.
- [ ] Log/errors/alerts được theo dõi, không chỉ xem exit code command.
- [ ] `docker system df -v` sau thay đổi được so với baseline, không double-count shared image layers.
- [ ] CI jobs/release pipelines không tiếp tục tạo orphan do sai project/file set.
- [ ] Ticket/sổ bảo trì có owner, thời điểm, approval, backup/restore status và lessons learned.

### 15.1. Bài học cốt lõi

```text
Orphan container?
  -> Kiểm tra project labels và effective model.
  -> Dùng up/down --remove-orphans đúng project khi được duyệt.

Unused image?
  -> Kiểm tra refs, digest, rollback retention.
  -> Chỉ xóa image đã xác nhận có thể pull/build lại.

Unused network?
  -> Inspect members, external/share ownership, lịch sử deploy.
  -> Không prune toàn daemon chỉ vì network tạm rỗng.

Unused volume?
  -> Xác định data/backup/owner trước.
  -> KHÔNG đồng nhất unused với disposable.

Host hết đĩa?
  -> Đo system df + host/VM filesystem + logs/data driver.
  -> Ưu tiên resources tái tạo được đã duyệt trước data bền vững.
```

**Mấu chốt:** cần một **bằng chứng chủ sở hữu và dữ liệu** mạnh hơn tín hiệu “unused/dangling/orphan” trước khi xóa. Với Docker Compose, cách an toàn thường là điều tra và dọn **theo một project cụ thể**, không thực hiện prune global chỉ vì terminal đang đứng trong repository của project đó.

## 16. Tài liệu tham khảo

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — `--remove-orphans`, recreate và lifecycle.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — `--remove-orphans`, `--volumes` và `--rmi`.
- [Docker Docs — docker compose rm](https://docs.docker.com/reference/cli/docker/compose/rm/) — xóa stopped service containers, `--stop` và `-v`.
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/) — liệt kê containers/replicas và trạng thái.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — effective model và services/volumes.
- [Docker Docs — docker compose volumes](https://docs.docker.com/reference/cli/docker/compose/volumes/) — danh sách volumes theo Compose project.
- [Docker Docs — docker compose ls](https://docs.docker.com/reference/cli/docker/compose/ls/) — các Compose projects trên daemon.
- [Docker Docs — Docker Compose project name](https://docs.docker.com/compose/how-tos/project-name/) — ưu tiên `-p`, `COMPOSE_PROJECT_NAME` và `name`.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — service model và file overrides.
- [Docker Docs — Pre-defined Compose env vars](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) — `COMPOSE_IGNORE_ORPHANS`, `COMPOSE_PROFILES`.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/) — container/image/network/volume prune semantics.
- [Docker Docs — docker container prune](https://docs.docker.com/reference/cli/docker/container/prune/) — stopped containers daemon-wide.
- [Docker Docs — docker image prune](https://docs.docker.com/reference/cli/docker/image/prune/) — dangling images, `--all` và filters.
- [Docker Docs — docker network prune](https://docs.docker.com/reference/cli/docker/network/prune/) — unused networks.
- [Docker Docs — docker volume prune](https://docs.docker.com/reference/cli/docker/volume/prune/) — unused anonymous/named volumes và `--all`.
- [Docker Docs — docker system prune](https://docs.docker.com/reference/cli/docker/system/prune/) — các đối tượng Docker daemon chịu tác động.
- [Docker Docs — docker builder prune](https://docs.docker.com/reference/cli/docker/builder/prune/) — build cache cleanup.
- [Docker Docs — docker system df](https://docs.docker.com/reference/cli/docker/system/df/) — disk usage daemon-wide, unique/shared image layers.
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/) — volume metadata.
- [Docker Docs — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/) — thông tin network và members.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/) — persistence, anonymous/named/external semantics.
- [Docker Docs — Top-level volumes](https://docs.docker.com/reference/compose-file/volumes/) — project volumes và `external`.
- [Docker Docs — Compose file labels](https://docs.docker.com/reference/compose-file/services/#labels) — container/project labels và custom labels.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/) — xác định Docker daemon host của mỗi lệnh.
