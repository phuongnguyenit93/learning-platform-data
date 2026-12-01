# Xử lý container mồ côi sau khi đổi cấu hình

## 1. Bài toán vận hành: vì sao container cũ vẫn còn sau khi sửa Compose?

Trong quá trình phát triển và triển khai, một dự án Docker Compose có thể đổi tên service, loại bỏ một thành phần, chuyển service sang tệp override khác hoặc thay tập profiles được bật. Sau khi sửa `compose.yaml` rồi chạy `docker compose up -d`, người vận hành có thể thấy cảnh báo kiểu:

```text
Found orphan containers ([myproject-oldservice-1]) for this project.
If you removed or renamed this service in your compose file,
you can run this command with the --remove-orphans flag to clean it up.
```

Đây là **thông điệp minh họa**; cách hiển thị, tên container và câu chữ tùy phiên bản Compose. Nó cho biết Docker Compose phát hiện một hoặc nhiều **container thuộc cùng project nhưng không còn được mô hình Compose hiện tại nhận diện như service đang khai báo**.

Ví dụ bạn đổi tên service `api` thành `backend` trong YAML. Khi áp dụng cấu hình mới, Compose có thể tạo container cho `backend` nhưng **container cũ của `api` vẫn tồn tại** nếu bạn không thực hiện bước dọn thích hợp. Container cũ có thể vẫn đang chạy, chiếm cổng host, dùng CPU/RAM, giữ kết nối tới database hoặc xử lý công việc ngoài dự kiến.

Hành động đúng không phải lúc nào cũng là **“thấy orphan thì xóa ngay”**. Một số container được xem là orphan chỉ vì người chạy lệnh đang dùng sai project, thiếu tệp Compose override, chưa bật profile hoặc đang trong giai đoạn chuyển đổi dịch vụ có kế hoạch. Xóa nhầm có thể gây downtime hoặc mất dữ liệu nằm trong writable layer/anonymous volume.

Bài thuộc chương **Vận hành Compose** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Phạm vi kiến thức liên hệ Docker Engine, image, container, network, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý lỗi triển khai/vận hành.

Sau bài học, bạn có thể:

1. Định nghĩa **orphan container của Docker Compose** và phân biệt với container dừng, orphan process, dangling image/volume.
2. Hiểu mối liên hệ giữa **project name**, danh sách services trong mô hình đang áp dụng và **nhãn (labels)** trên container.
3. Nhận diện các nguyên nhân phổ biến: đổi tên/xóa service, dùng thiếu `-f`, đổi profiles, thay project name hoặc chạy lệnh từ sai ngữ cảnh.
4. Quan sát các container liên quan bằng `docker compose ps`, `docker ps -a`, `docker inspect` và `docker compose config --services`.
5. Đánh giá tác động tới **cổng mạng, dữ liệu, queue consumers, credentials, traffic và tài nguyên** trước khi dọn.
6. Phân biệt `docker compose up -d --remove-orphans` với `docker compose down --remove-orphans` và các lệnh có phạm vi xóa rộng hơn.
7. Thực hành tạo orphan có chủ đích trong một project **stateless**, xác minh labels và loại bỏ có kiểm soát.
8. Thiết kế quy trình đổi tên service/migration an toàn, giữ khả năng rollback và phòng tránh orphan trên CI/CD.
9. Xây runbook cleanup gồm kiểm tra owner, backup, drain traffic, nghiệm thu và ghi nhận bằng chứng.

## 2. Docker Compose gọi container nào là “mồ côi”?

### 2.1 Không phải container nào nằm ngoài file YAML cũng là orphan

Để quản lý tài nguyên, Compose nhóm các đối tượng như container, network và volume theo một **project**. Container do Compose tạo thường có các labels metadata, trong đó có:

- `com.docker.compose.project`: định danh project sở hữu container.
- `com.docker.compose.service`: tên service Compose khi container được tạo.
- Một số labels bổ sung về version/config/container number hoặc loại container có thể có tùy phiên bản.

**Orphan container** trong ngữ cảnh Compose là container được nhận diện thuộc **cùng project** nhưng có quan hệ service **không còn trong mô hình hiệu lực** của lệnh Compose đang chạy, hoặc không được Compose hiện tại quản lý như một service hợp lệ theo logic của phiên bản đó.

Điểm quan trọng là **mô hình hiệu lực**: không nhất thiết chỉ có nội dung của một file `compose.yaml`. Tập service còn bị ảnh hưởng bởi nhiều file `-f`, profiles, biến môi trường, cách gọi lệnh và cách Compose xây model.

### 2.2 Sơ đồ nhận diện

```mermaid
flowchart TD
    YAML["Compose files + profiles + variables"] --> MODEL["Mô hình service hiệu lực"]
    PROJECT["Project name của lệnh hiện tại"] --> MATCH["Tìm containers cùng project labels"]
    ENGINE["Docker Engine có các containers"] --> MATCH
    MODEL --> COMPARE{"Service label của container có còn trong model?"}
    MATCH --> COMPARE
    COMPARE -->|"Có"| MANAGED["Container service thuộc model hiện tại"]
    COMPARE -->|"Không"| ORPHAN["Ứng viên orphan: cần xác minh trước cleanup"]
    ORPHAN --> SAFETY["Kiểm tra owner / dữ liệu / port / traffic / rollback"]
```

Việc nhìn thấy một container có tên giống project **chưa đủ kết luận**. Tên có thể được cấu hình tùy ý bằng `container_name` hoặc do người dùng đặt thủ công. **Nhãn project/service và tập cấu hình dùng thực tế** đáng tin hơn suy đoán từ tên.

### 2.3 Một ví dụ đổi tên service

**Trước thay đổi:**

```yaml
name: orders-demo

services:
  api:
    image: example/orders-api:1.0
  cache:
    image: redis:7.4-alpine
```

**Sau thay đổi:**

```yaml
name: orders-demo

services:
  backend:
    image: example/orders-api:2.0
  cache:
    image: redis:7.4-alpine
```

Nếu ở lần chạy trước Compose đã tạo container có label `com.docker.compose.service=api`, lần mới không còn service `api` mà thay bằng `backend`. Tùy trạng thái và lệnh áp dụng, Compose có thể cảnh báo container `api` là orphan; `backend` được tạo như **service mới**, không phải chỉ “đổi tên nhãn” của container đang chạy.

**Hệ quả:** service rename là một thay đổi **định danh runtime**. Nó có thể kéo theo DNS tên service, dependency graph, monitoring, route từ reverse proxy, volume mapping, cấu hình alerts và kế hoạch dọn container cũ.

## 3. Phân biệt orphan với các đối tượng dễ nhầm

| Đối tượng | Ý nghĩa | Có phải orphan của Compose? | Cách xem |
| --- | --- | --- | --- |
| **Orphan container** | Container cùng Compose project nhưng service không thuộc model hiệu lực | **Có**, theo logic Compose | `docker ps -a` lọc project label + `config --services` |
| Container **Exited** | Container đã dừng, có thể vẫn là service hợp lệ | **Không nhất thiết** | `docker compose ps -a` / `docker ps -a` |
| Container **Unhealthy** | Healthcheck không đạt, process có thể vẫn chạy | **Không nhất thiết** | `docker inspect .State.Health` |
| Container tạo bằng `docker run` độc lập | Không do project Compose hiện tại quản lý | **Thông thường không** | `docker inspect` labels/network |
| **One-off container** từ `docker compose run` | Container tạo cho tác vụ tạm của service | Không suy luận chỉ từ tên; cách Compose xử lý phụ thuộc metadata/version | `docker ps -a`, labels và mục đích tác vụ |
| **Dangling image** | Image không còn tag tham chiếu phù hợp | **Không** | `docker image ls` theo bộ lọc |
| **Dangling/unused volume** | Volume không còn được container tham chiếu theo điều kiện cụ thể | **Không** | `docker volume ls` và inspect |
| **Orphan process** trong Linux | Process mất parent rồi được init/subreaper nhận | **Không**; khác hoàn toàn | Process tools / PID namespace |
| **Stale network** | Network còn tồn tại dù workload thay đổi | **Không đồng nghĩa** container orphan | `docker network ls/inspect` |

**Không dùng `docker system prune` chỉ vì Compose cảnh báo orphan.** Lệnh prune có phạm vi rộng và có thể đụng các đối tượng không liên quan đến một service vừa đổi tên.

### 3.1 Không phải tất cả container cũ đều sẽ được Compose phát hiện

Một container được tạo ở **project khác** hoặc trên **Docker Engine khác** sẽ không xuất hiện như orphan của project đang xét chỉ vì có tên service giống nhau. Nó vẫn có thể chiếm cổng hoặc tài nguyên host, nhưng phải điều tra theo container ID/owner thực tế.

Tương tự, một container cũ không có metadata Compose đáng tin có thể không thuộc phạm vi phát hiện orphan của lệnh hiện hành.

### 3.2 Thế nào là “mồ côi” khi nhiều bản triển khai cùng tồn tại?

Một máy có thể chạy `orders-dev`, `orders-staging` và `orders-prod`. Cả ba có service `api` nhưng phải là **ba project tách biệt**. Nếu cấu hình project name thay đổi không chủ đích, Compose có thể tạo một nhóm containers mới trong khi nhóm cũ vẫn tồn tại ở **project khác**. Chúng không nhất thiết được báo orphan trong lần `up` mới.

Vì vậy quá trình kiểm tra phải xác nhận **Engine context + project name + service label**, không chỉ dựa trên một cảnh báo đơn lẻ.

## 4. Những thay đổi thường dẫn tới orphan container

### 4.1 Đổi tên service

Trường hợp phổ biến nhất: đổi khóa bên dưới `services` từ `web` sang `frontend`, `api` sang `backend` hoặc `worker` sang `consumer`. Compose nhận diện service bằng **tên service**, không biết rằng hai khóa khác nhau là cùng một vai trò nghiệp vụ nếu bạn không quản lý chuyển đổi.

Các hậu quả có thể xảy ra:

- Tạo container mới cho tên mới.
- Container tên cũ vẫn hoạt động hoặc tồn tại.
- DNS `http://api:8080` có thể còn phân giải về container cũ trên network chung cho tới khi cleanup.
- External monitoring vẫn nhận logs/metrics của cả hai.
- Nếu service mới publish cùng host port, có thể xuất hiện lỗi cổng đang được sử dụng.

### 4.2 Xóa một service khỏi cấu hình

Một dự án từng có `debugger`, `metrics` và `api`. Khi xóa `debugger` khỏi YAML nhưng không dọn container cũ, debugger có thể tiếp tục chạy, dùng mounts hoặc giữ quyền truy cập không còn được phê duyệt.

Cần phân biệt **xóa định nghĩa khỏi Git** với **thực sự gỡ runtime resources**. YAML là ý định cấu hình mới; tài nguyên cũ vẫn phải được kiểm soát trong lúc chuyển đổi.

### 4.3 Chạy thiếu tệp override

Ví dụ ở một lần triển khai:

```bash
docker compose \
  -f compose.yaml \
  -f compose.observability.yaml \
  up -d
```

Lần sau, ai đó chỉ chạy:

```bash
docker compose -f compose.yaml up -d
```

Service chỉ nằm trong `compose.observability.yaml` **không còn thuộc tập service của lệnh mới** và có thể bị nhận diện là orphan. Điều đó chưa chứng minh service ấy đã được quyết định ngừng hoạt động.

**Nguy cơ:** nếu chạy thêm `--remove-orphans` mà không kiểm tra, bạn có thể vô tình xóa containers của một phần stack vẫn được đội vận hành duy trì.

### 4.4 Profiles thay đổi

Compose có cơ chế `profiles` để bật hoặc tắt một nhóm service tùy chọn:

```yaml
services:
  api:
    image: example/api:dev

  debugger:
    image: busybox:1.36
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

Nếu từng chạy với profile `debug` rồi lần sau chạy không bật profile, **tập service đang hoạt động trong model có thể khác**. Tùy phiên bản Compose và thao tác, container thuộc profile không còn kích hoạt có thể xuất hiện trong cảnh báo/logic orphan.

Không kích hoạt profile trong một lệnh **không mặc nhiên là quyết định xóa hẳn service đó**. Phải xác minh owner và chiến lược vận hành trước khi cleanup.

### 4.5 Project name hoặc thư mục làm việc thay đổi

Project name có thể đến từ `-p`, biến `COMPOSE_PROJECT_NAME`, top-level `name:` hoặc tên thư mục theo quy tắc của CLI. Hai lệnh:

```bash
docker compose -p orders-staging up -d
docker compose -p orders-prod up -d
```

đại diện cho **hai project khác nhau** dù dùng cùng file. Container project cũ thường không là orphan mà project mới tự nhận diện. Nếu vô tình bỏ `-p` ở lần sau, bạn có thể tạo stack thứ ba với tên project khác.

**Đổi project name không phải cách dọn orphan.** Nó thay phạm vi sở hữu của các đối tượng mới và có thể tạo song song nhiều bộ tài nguyên.

### 4.6 Đổi file path, biến chọn file và CI context

Bộ file Compose có thể được chọn bằng `-f`, biến `COMPOSE_FILE` hoặc quy tắc tìm file mặc định. Khi CI chạy ở directory khác hoặc một người chỉ định nhầm file, tập service hiệu lực có thể thiếu các thành phần vốn vẫn cần.

Docker context cũng rất quan trọng: lệnh Compose có thể gửi tới **Engine từ xa**. Bản cảnh báo orphan thuộc **Docker Engine và project đang được chọn**, không phải mặc nhiên là tất cả containers trên laptop.

## 5. Vì sao orphan container có thể nguy hiểm?

### 5.1 Cổng host tiếp tục bị chiếm

Giả sử container cũ `web` publish `127.0.0.1:18080:80`. Sau khi đổi service thành `frontend` nhưng vẫn publish port 18080, container mới có thể báo:

```text
bind: address already in use
port is already allocated
```

Đây là lỗi **xung đột cổng host**, không phải lỗi Compose YAML về cú pháp. Container cũ vẫn có thể phục vụ người dùng ở cổng ấy. Nếu người vận hành chỉ nhìn `docker compose ps` của model mới, có thể bỏ sót container cũ đang chiếm cổng.

### 5.2 Phiên bản ứng dụng cũ có thể tiếp tục nhận traffic

Một reverse proxy hoặc client nội bộ có thể vẫn truy cập container cũ bằng network alias/tên service cũ. Nếu upstream chưa được chuyển sang service mới, việc **xóa orphan ngay** có thể ngắt traffic hiện tại. Ngược lại, **giữ orphan vô thời hạn** khiến hệ thống phục vụ code lỗi thời hoặc cấu hình chưa được patch.

Do đó, xử lý đúng cần biết: **ai đang truy cập container cũ, có cần drain hay cutover không, và service mới đã healthy chưa?**

### 5.3 Hai worker có thể xử lý cùng một queue

Đối với queue consumer, cron job hoặc scheduler, container cũ và mới có thể đồng thời lấy message, chạy job định kỳ hoặc ghi vào cùng database. Hệ quả có thể là:

- Gửi thông báo/email hai lần.
- Chạy migration trùng.
- Tăng tải database và gây race.
- Tranh chấp lock hoặc sai idempotency.
- Xử lý message bằng hai phiên bản schema khác nhau.

Một orphan không có published port vẫn có thể gây tác động nghiệp vụ lớn. Trước khi dọn, cần kiểm tra hành vi worker và cơ chế **ack, lease, lock, idempotency**.

### 5.4 Resource và bảo mật

Container orphan đang chạy vẫn có thể:

- Tiêu thụ CPU, RAM, PIDs, disk I/O và network.
- Giữ volume mounts, file handles hoặc port.
- Dùng image cũ có lỗ hổng chưa cập nhật.
- Giữ environment/credentials cũ chưa được rotate.
- Có quyền truy cập nội bộ mà chính sách hiện tại không còn cho phép.
- Làm rối logging, billing, metric hoặc audit.

**Kể cả container Exited**, metadata, writable layer, logs và một số tài nguyên liên quan vẫn có thể tồn tại cho tới khi được dọn đúng cách. Đừng đánh giá rủi ro chỉ dựa vào trạng thái `running`.

### 5.5 Xóa sai có thể mất dữ liệu

Dữ liệu có thể nằm trong:

- **Writable layer** của container cũ: thường mất khi container bị xóa.
- **Named volume:** thường tồn tại tách khỏi vòng đời container, nhưng còn phụ thuộc thao tác xóa volume/driver và quyền quản trị.
- **Anonymous volume:** có thể mất khả năng tìm/khôi phục dễ dàng khi container bị gỡ, và một số thao tác dọn có thể ảnh hưởng.
- **Bind mount:** dữ liệu nằm trên host, nhưng tiến trình mới có thể cần đúng path/permissions.
- **Dịch vụ ngoài Docker:** DB, queue, object storage; cần xác nhận state đã được ghi, không có work còn dang dở.

**Không coi `--remove-orphans` là một lệnh “chỉ ẩn cảnh báo”**. Nó có thể dừng và xóa container; hãy xác minh dữ liệu và khả năng phục hồi trước.

## 6. Quy trình nhận diện an toàn trước mọi lệnh xóa

### 6.1 Đầu tiên: đúng Docker Engine và project

Trong thư mục dự án và quyền được phê duyệt, thực hiện **các lệnh đọc thông tin**:

```bash
docker context show
docker compose version
docker compose ls
docker compose config --services
docker compose ps -a
```

Giải thích:

- `docker context show` xác nhận Engine đích: local, Desktop hay remote.
- `docker compose version` cho biết CLI đang dùng; hành vi thông báo/cờ có thể khác phiên bản.
- `docker compose ls` giúp quan sát các Compose projects có thể được CLI nhận diện trên Engine.
- `docker compose config --services` liệt kê **service names trong model hiệu lực** của lệnh hiện tại.
- `docker compose ps -a` xem các containers Compose liên quan theo cách CLI hỗ trợ; không nên chỉ dựa vào một lệnh này để kết luận danh sách orphan ở mọi phiên bản.

**Lưu ý bảo mật:** `docker compose config` không có tùy chọn lọc có thể in environment values hoặc thông tin nhạy cảm. Khi chỉ cần kiểm tra tính hợp lệ, ưu tiên `docker compose config --quiet`; khi cần tên service, `--services` giảm dữ liệu được in nhưng tên dịch vụ/topology cũng có thể nhạy cảm.

### 6.2 Liệt kê tất cả container theo project label

Nếu đã xác minh project có tên `orphan-lab-009` (ví dụ lab ở phần sau):

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

Lệnh trên xem container cùng project theo nhãn, **bao gồm container đã dừng**. Đừng chỉ dùng `docker ps` (thiếu `-a`) vì có thể bỏ qua orphan đã Exited.

Trong thực tế, thay project name bằng giá trị **đã được xác minh**, không đoán từ tên file hay tên container.

### 6.3 Inspect labels của từng ứng viên

Với một container ID đã có được từ `docker ps -a`:

```bash
docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <container-id>

docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.service"}}' \
  <container-id>
```

Ký hiệu `<container-id>` là placeholder cần thay bằng ID thực; không copy dấu ngoặc góc vào shell. Kết quả mong muốn để đánh giá một **ứng viên orphan**:

1. Project label trùng project đang quản lý.
2. Service label không thuộc tập service hiệu lực của **đúng các file/profiles** đang được phê duyệt.
3. Có bằng chứng dịch vụ cũ đã được thay thế hoặc không còn chủ sở hữu.
4. Đã rà soát cổng, mounts, dữ liệu, jobs và traffic của container ấy.

Một container cùng project nhưng service còn trong model và chỉ đang ở trạng thái Exited **không mặc nhiên là orphan**.

### 6.4 Kiểm tra mounts, ports và thời điểm tạo

Không cần in toàn bộ `docker inspect` lên CI/chat vì config có thể chứa environment hoặc metadata nhạy cảm. Khi chỉ cần những trường xác định:

```bash
docker inspect \
  --format '{{json .Mounts}}' \
  <container-id>

docker inspect \
  --format '{{json .NetworkSettings.Ports}}' \
  <container-id>

docker inspect \
  --format '{{.Created}} {{.State.Status}}' \
  <container-id>
```

`Mounts` cho thấy nguồn volume/bind, target và thuộc tính liên quan. `Ports` hỗ trợ nhận diện published host ports. `Created` và `State.Status` giúp xếp timeline đổi cấu hình.

Các output này vẫn có thể chứa **host paths, network details hoặc tên volume nhạy cảm**; chỉ xem/lưu theo phạm vi quyền phù hợp. Với container có nhiều mounts, cần lập danh sách dữ liệu nào đang được lưu và ai đang sử dụng nó.

### 6.5 So sánh model với runtime

Một báo cáo điều tra nhỏ có thể ghi:

| Trường | Mô hình hiện tại | Container ứng viên | Cần xác minh |
| --- | --- | --- | --- |
| Engine context | `local-lab` | Cùng Engine? | Tránh xóa nhầm remote |
| Project label | `orders-prod` | `orders-prod` | Trùng phạm vi sở hữu |
| Service | `backend` | `api` | Rename hay service chỉ ở override? |
| Image/digest | Bản release mới | Bản release cũ | Có kế hoạch cutover? |
| Host port | 18080 | Có chiếm 18080 không? | Tránh đứt traffic |
| Mounts | Volume/bind mới | Volume/bind cũ | Backup, data migration |
| State | Backend healthy | API cũ running | Ai đang dùng? |
| Owner/change | Ticket release mới | Container tạo từ release trước | Đã có phê duyệt cleanup? |

Việc so sánh này đặc biệt quan trọng với production, nơi một cảnh báo orphan đôi khi là tín hiệu sai ngữ cảnh chứ không phải “rác có thể dọn”.

## 7. Ra quyết định: xóa, giữ tạm, hay sửa cách gọi Compose?

### 7.1 Cây quyết định

```mermaid
flowchart TD
    WARN["Compose phát hiện orphan"] --> CTX{"Đúng Engine / project / file / profile?"}
    CTX -->|"Không"| FIX["Sửa context và tập Compose files; kiểm tra lại"]
    CTX -->|"Có"| OWNER{"Service cũ đã chính thức ngừng?"}
    OWNER -->|"Không hoặc chưa rõ"| KEEP["Giữ và hỏi owner; không --remove-orphans"]
    OWNER -->|"Có"| DATA{"Có dữ liệu / traffic / jobs / quyền cần xử lý?"}
    DATA -->|"Có"| MIG["Backup, drain, cutover, smoke test, ghi bằng chứng"]
    DATA -->|"Không"| REVIEW["Review danh sách container IDs và phạm vi xóa"]
    MIG --> REVIEW
    REVIEW --> ACTION["Dọn có kiểm soát: --remove-orphans hoặc container ID cụ thể"]
    ACTION --> VERIFY["Xác minh service mới, ports, volumes, logs và audit"]
```

**Không nên thực hiện bước xóa trước khi trả lời được câu hỏi “container này có thật sự không còn cần thiết không?”**

### 7.2 Khi nào có thể dọn ngay?

Thường phù hợp hơn khi:

- Đây là **project lab riêng** chỉ do bạn sở hữu.
- Container cũ là stateless và không còn traffic hoặc job.
- Service rename/remove đã được phê duyệt và service thay thế hoạt động.
- Không có anonymous volume/writable-layer data cần giữ.
- Bản backup và rollback cần thiết đã sẵn sàng.
- Danh sách ứng viên orphan đã được đọc lại từ đúng Engine/project.

Ngay cả trường hợp đơn giản, hãy dùng lệnh **có phạm vi project rõ ràng**, không dùng prune toàn Engine.

### 7.3 Khi nào nên giữ tạm?

Nên giữ và điều tra thêm nếu:

- Tập Compose files hiện tại có thể thiếu một tệp override còn đang dùng.
- Service thuộc một profile bảo trì hoặc observability đang bị tắt trong lần chạy này.
- Có nhiều đội dùng chung Docker Engine/project.
- Container cũ còn giữ port phục vụ traffic chưa chuyển đi.
- Container gắn volume có dữ liệu cần migration/backup.
- Worker cũ còn processing/ack message hoặc giữ distributed lock.
- Việc dọn có thể phá vỡ kế hoạch rollback.

“Orphan” là nhãn **theo góc nhìn của một lần áp model**, không tự là quyết định nghiệp vụ rằng tài nguyên đã hết giá trị.

## 8. Những lệnh dọn orphan và phạm vi tác động

### 8.1 `docker compose up -d --remove-orphans`

Khi **model hiện tại đã được kiểm tra và được phép áp dụng**, có thể dùng:

```bash
docker compose up -d --remove-orphans
```

Lệnh yêu cầu Compose áp dụng/tạo/chạy các services trong model hiệu lực, đồng thời **dừng/xóa những container cùng project mà Compose xem là orphan** theo phạm vi hỗ trợ.

Các lưu ý:

- Có thể khởi tạo hoặc recreate containers theo thay đổi cấu hình/image.
- Có thể dừng và xóa container cũ **vẫn đang chạy**.
- Không phải thao tác “dry-run” chỉ xem danh sách.
- Nếu đang dùng thiếu `-f` hoặc profiles, Compose có thể xem service thật là orphan.
- Không xem nó như chiến lược zero-downtime; cần cutover, healthchecks và rollback riêng.
- Không tự suy ra mọi dữ liệu an toàn: writable layer và anonymous volumes cần được kiểm tra trước.

**Chỉ thêm flag sau khi đã xác nhận rõ phạm vi xóa.** Với lab stateless, đây là cách minh họa dễ hiểu nhất về hành động cleanup.

### 8.2 `docker compose down --remove-orphans`

Khi muốn **gỡ cả project trong một môi trường đã kết thúc**, có thể dùng:

```bash
docker compose down --remove-orphans
```

Khác `up`, `down` dừng/gỡ **các container và networks thuộc project theo mô hình và những orphan được nhận diện**, nên ảnh hưởng **rộng hơn cleanup một service cũ**. Không dùng lệnh này trên production để dọn một orphan trong khi toàn stack vẫn cần chạy.

Không kết hợp tùy tiện với:

```bash
# CẢNH BÁO: có thể xóa named volumes chứa dữ liệu.
docker compose down --remove-orphans --volumes
```

Trên stack stateful, `--volumes` có thể xóa named volumes khai báo bởi Compose và anonymous volumes liên quan. **Volume không phải backup.** Việc gỡ nhầm dữ liệu database có thể không phục hồi được nếu không có bản sao hợp lệ.

### 8.3 Xóa đúng container ID cụ thể

Trong trường hợp production cần giữ nguyên model hiện tại và chỉ xử lý **một orphan đã xác minh**, có thể lựa chọn quy trình thao tác theo ID đã được phê duyệt:

```bash
docker stop <verified-container-id>
docker rm <verified-container-id>
```

Đây là **cú pháp tham khảo**, không được chạy với placeholder hoặc ID chưa xác minh. `docker stop` thường cho ứng dụng cơ hội xử lý tín hiệu dừng; sau khi container dừng, `docker rm` gỡ container. Nếu có worker hoặc database stateful, vẫn cần drain/backup trước khi stop.

Không xóa tất cả containers lọc theo tên chung hoặc một pattern mơ hồ. Trong Docker Engine dùng chung, **ID và project/service labels** là căn cứ để review hành động.

### 8.4 Các thao tác không nên dùng để “dọn orphan”

| Thao tác | Vì sao không phù hợp làm lựa chọn mặc định? |
| --- | --- |
| `docker system prune -a` | Xử lý nhiều đối tượng toàn Engine, không chỉ orphan của project |
| `docker container prune` | Xóa các container đã dừng trên Engine theo phạm vi rộng, có thể thuộc dự án khác |
| `docker volume prune` | Có nguy cơ xóa volumes không được container tham chiếu nhưng vẫn cần phục hồi |
| `docker compose down --volumes` | Có thể xóa dữ liệu bền vững của project |
| `docker rm -f` theo pattern tên | Có thể giết workload đang chạy và chọn nhầm container |
| `docker network prune` | Không giải quyết chính xác bài toán sở hữu service và có thể ảnh hưởng môi trường khác |
| Chỉ sửa `container_name` | Không xử lý bản chất model/project labels, có thể tạo xung đột mới |

Một orphan vẫn running **không bị `docker container prune` xóa** vì lệnh đó tập trung container đã dừng; do đó dùng prune vừa không chính xác vừa nguy hiểm.

### 8.5 Các biến môi trường liên quan

Một số phiên bản Docker Compose hỗ trợ:

- **`COMPOSE_REMOVE_ORPHANS=1`:** yêu cầu Compose tự động loại bỏ orphan trong những thao tác cập nhật thích hợp.
- **`COMPOSE_IGNORE_ORPHANS=1`:** bỏ qua cơ chế phát hiện/cảnh báo orphan của project theo ngữ nghĩa hỗ trợ.

Các biến này **không phải thiết lập bảo mật mặc định nên bật bừa**.

Với môi trường chia sẻ hoặc có overrides/profiles, việc bật auto-remove ở phạm vi shell/CI có thể khiến lệnh `up` **xóa nhầm service không thuộc model đang chọn**. Ngược lại, bật ignore che mất một cảnh báo vận hành có giá trị nhưng **không dọn** container cũ.

**Ưu tiên thao tác rõ ràng có kiểm tra và phê duyệt** hơn là đặt biến auto-remove/ignore toàn cục. Kiểm tra `docker compose help` và tài liệu Compose CLI thực tế trước khi dựa vào các biến cho automation.

## 9. Dữ liệu, volume và rollback sau khi xóa orphan

### 9.1 Container có thể đã giữ dữ liệu gì?

Trước khi xóa, phân loại:

| Vị trí dữ liệu | Điều gì có thể xảy ra khi gỡ container? | Hành động trước cleanup |
| --- | --- | --- |
| Writable layer | Dữ liệu gắn riêng với container thường biến mất | Export/backup nếu cần giữ, xác minh nội dung |
| Named volume | Thường có vòng đời tách khỏi container, nhưng có thể bị xóa bởi các cờ/lệnh khác | `docker volume inspect`, backup, xác định service mới gắn đúng volume |
| Anonymous volume | Có thể tồn tại nhưng dễ mất tham chiếu; hành vi phụ thuộc thao tác gỡ | Ghi ID, backup/migrate trước cleanup |
| Bind mount | File còn trên host nếu path còn, nhưng quyền/mount logic cần đúng | Xác minh source path, UID/GID và quyền |
| Database ngoài container | Không tự xóa khi container gỡ, nhưng transaction có thể dở dang | Quiesce/transaction consistency, backup, kiểm tra dữ liệu |
| Queue/object storage | Công việc/file có thể còn bên ngoài | Drain workers, ack/lease và idempotency |

Không coi `docker compose up --remove-orphans` là phép kiểm tra dữ liệu an toàn. Nó có thể thay vòng đời process trước khi bạn có bằng chứng về nội dung đã lưu.

### 9.2 Khi đổi tên service, named volume có tự đổi theo không?

Không nên giả định. Một volume được khai báo tường minh với key/name có thể tiếp tục được dùng khi service mới mount **cùng named volume**. Nhưng nếu service mới có cấu hình mounts khác, dữ liệu sẽ không tự được di chuyển.

Ví dụ chủ đích dùng volume chung qua rename:

```yaml
name: orders-demo

services:
  backend:
    image: example/orders-api:2.0
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
```

Nếu trước đó `api` cũng dùng chính `app_data` thuộc cùng project, có thể service mới nhìn thấy dữ liệu. **Nhưng đồng thời chạy hai process ghi vào một volume có thể gây corruption** nếu ứng dụng không hỗ trợ concurrency. Phải có quiesce/lock/cutover trước khi gắn lại volume cho writer mới.

### 9.3 Rollback cần container cũ hay cần artifact đã biết tốt?

Giữ orphan cũ như “rollback plan” là một giải pháp mong manh vì:

- Nó có thể dùng schema/database state đã thay đổi.
- Nó có thể dùng credentials hết hạn hoặc image cũ không còn được phê duyệt.
- Nó có thể bị xóa vô tình trong lần `up --remove-orphans` tiếp theo.
- Đường mạng/host port có thể không còn phù hợp.
- Nó có thể có state trong writable layer chưa sao lưu.

Một rollback đáng tin nên có **image digest, Compose/deployment config version, database migration strategy, backup/restore và smoke tests**. Nếu cần giữ container cũ để chuyển đổi, phải ghi rõ lý do, thời điểm hết hạn và người chịu trách nhiệm.

### 9.4 Dữ liệu trong logs và metadata

Sau khi container bị xóa, một số logs hay metadata cục bộ có thể không còn dễ truy cập. Nếu đang điều tra sự cố, hãy thu bằng chứng được phép **trước cleanup**, nhưng không đưa raw `docker inspect`/environment hoặc logs chứa secret vào kênh công khai.

## 10. Thực hành A: tạo và xử lý orphan trong project stateless

**Mục tiêu:** tạo hai containers không lưu dữ liệu, đổi tên một service, quan sát container cũ được xem là orphan và dọn bằng `--remove-orphans`.

**An toàn:** chỉ chạy trên Docker Engine lab được phép. Ví dụ dùng POSIX shell (Linux/macOS). Không chạy trên Engine production hoặc shared Engine chưa xác định tài nguyên; không sử dụng `-v`/`--volumes` hoặc lệnh prune. Các image có thể cần tải từ registry nếu chưa có ở local cache.

### 10.1 Chuẩn bị project riêng

Tạo một thư mục mới, ví dụ:

```text
orphan-lab-009/
└── compose.yaml
```

Trong thư mục này, tạo `compose.yaml`:

```yaml
name: orphan-lab-009

services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]

  metrics:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

**Giải thích:** cả hai service chỉ chạy lệnh `sleep` để giữ container sống trong thời gian thực hành; không có network port public, database, volume, secret hay job thực sự. Đây là mô hình tối giản **có thể quan sát** mà không cần tạo dữ liệu.

Nếu project tên `orphan-lab-009` đã tồn tại, **dừng bài lab và đổi sang tên riêng chưa bị sử dụng**; không xóa tài nguyên trùng tên của người khác.

### 10.2 Xác minh đúng Engine và cấu hình

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose ps -a
```

Kỳ vọng service names trong model: `worker` và `metrics`. Với project mới chưa chạy, `ps -a` thường chưa có containers.

### 10.3 Khởi động model ban đầu

```bash
docker compose up -d
docker compose ps -a
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Trong Engine lab hoạt động, bạn sẽ thấy containers của hai service `worker` và `metrics`. Tên container thực tế phụ thuộc Compose/version và project naming; **không hardcode** tên container sinh ra.

### 10.4 Đổi tên service, không thay project

Chỉ trong **file lab vừa tạo**, đổi key `worker` thành `processor`:

```yaml
name: orphan-lab-009

services:
  processor:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]

  metrics:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

Đây là cách mô phỏng việc đổi tên service mà không liên quan đến dữ liệu thật. Không thay `name:` và không đổi Docker context giữa hai lần chạy.

### 10.5 Áp dụng cấu hình mới nhưng chưa xóa orphan

```bash
docker compose config --services
docker compose up -d
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Kết quả thường gặp:

- `config --services` chỉ liệt kê `processor` và `metrics`.
- Compose tạo `processor` container mới (nếu cần).
- `metrics` tiếp tục thuộc model hiện tại.
- Container thuộc service cũ `worker` vẫn có thể hiện trong `docker ps -a` cùng project label.
- Compose có thể in cảnh báo “Found orphan containers ...”.

Điều quan trọng là **so sánh labels và model**. Không dựa vào tên container hay kỳ vọng một câu warning giống hệt ở mọi phiên bản.

### 10.6 Xác nhận service label của ứng viên

Từ danh sách `docker ps -a`, lấy **ID đúng của container `worker`** rồi kiểm tra:

```bash
docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <worker-container-id>

docker inspect \
  --format '{{index .Config.Labels "com.docker.compose.service"}}' \
  <worker-container-id>
```

Kỳ vọng project label là `orphan-lab-009` và service label là `worker`. Trong khi `docker compose config --services` hiện tại **không có `worker`**. Kết hợp hai điều kiện này, bạn có bằng chứng rõ ràng về một orphan candidate.

### 10.7 Dọn orphan có chủ đích

Khi chắc chắn toàn bộ project thuộc lab, không có data thật và đã kiểm tra danh sách ứng viên:

```bash
docker compose up -d --remove-orphans
```

Sau đó kiểm tra lại:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'

docker compose ps -a
```

Kết quả mong đợi: containers của `processor` và `metrics` còn ở model, còn container service cũ `worker` đã được gỡ theo thao tác dọn orphan.

**Lưu ý:** nếu không thấy orphan trong lab, kiểm tra `docker context show`, project name, tên service trước/sau và việc container `worker` có được tạo hay không. Đừng tạo hàng trăm containers để ép xuất hiện cảnh báo.

### 10.8 Dọn hết project sau thực hành

Trong **đúng thư mục lab** với file đã đổi tên và project đã xác minh:

```bash
docker compose down --remove-orphans
```

Lệnh này dừng/gỡ các containers/network thuộc project lab và những orphan còn tồn tại theo phạm vi thao tác. Ví dụ này **không khai báo volumes chứa dữ liệu**, nên không cần `--volumes`. Không chạy lệnh tương tự trên một project có database production.

### 10.9 Tự rút kết luận

1. Chỉ sửa `compose.yaml` có tự xóa container service cũ không?
2. Vì sao cần `docker ps -a` theo label thay vì chỉ xem service `processor`?
3. Điều gì khiến `worker` trở thành orphan candidate?
4. Nếu `worker` là một queue consumer thật, bước nào phải làm trước cleanup?
5. Vì sao `--remove-orphans` trong một project stateless lab không đồng nghĩa an toàn trong production?

## 11. Thực hành B: vì sao phải giữ đúng tập file Compose?

**Mục tiêu:** mô phỏng một service chỉ xuất hiện trong **tệp override**, quan sát rủi ro khi chạy thiếu `-f`. Thực hành vẫn dùng các containers `sleep` không tạo dữ liệu.

### 11.1 Cấu trúc thư mục

```text
orphan-override-lab-009/
├── compose.yaml
└── compose.debug.yaml
```

File `compose.yaml`:

```yaml
name: orphan-override-lab-009

services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

File `compose.debug.yaml`:

```yaml
services:
  debug:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 1800"]
```

Không khai báo project name khác trong override. Chỉ dùng project tên riêng chưa tồn tại trên Engine lab.

### 11.2 Khởi động với cả hai file

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  config --services

docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  up -d
```

Kỳ vọng trong model gồm `api` và `debug`. Cả hai container có project label giống nhau.

### 11.3 Lần sau chỉ chọn file chính

```bash
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d

docker ps -a \
  --filter "label=com.docker.compose.project=orphan-override-lab-009" \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Model mới chỉ có `api`. Container `debug` từ lần trước có thể vẫn còn và được xem là orphan theo logic Compose hiện hành. Nhưng **đó là một service mà người dùng có thể còn muốn giữ** chứ chưa chắc đã bị bỏ khỏi kiến trúc.

Không vội thêm `--remove-orphans`. Hãy **sửa cách gọi để dùng cùng tập file** nếu `debug` vẫn được phê duyệt.

### 11.4 Dọn lab có kiểm soát

Nếu cả hai service đều thuộc project lab và đã hoàn thành thí nghiệm:

```bash
docker compose \
  -f compose.yaml \
  -f compose.debug.yaml \
  down --remove-orphans
```

Đây là lệnh gỡ toàn project lab sau khi xác minh owner. Trong production, việc sửa lại file list thường tốt hơn **xóa containers vô tình bị bỏ khỏi model**.

### 11.5 Mở rộng sang profiles

Thử biến `debug` thành service có `profiles: ["debug"]` trong một bản lab khác. So sánh tập cấu hình khi bật/tắt profile bằng:

```bash
docker compose config --services
docker compose --profile debug config --services
```

Kết quả phụ thuộc tính năng và phiên bản CLI; điểm học là **phải nêu rõ tập profiles khi điều tra**, không mặc định mọi containers đã tạo bởi một profile vắng khỏi model đều nên bị xóa.

## 12. Quy trình đổi tên service an toàn trong một release

### 12.1 Đừng rename đột ngột nếu service đang giữ traffic

Giả sử hệ thống có:

```text
client -> reverse proxy -> service api -> database
```

Release mới đổi tên `api` thành `backend`. Nếu reverse proxy vẫn gọi `api`, bạn có thể gặp hai trạng thái nguy hiểm:

- Container cũ còn sống nên hệ thống có vẻ hoạt động, nhưng vẫn dùng code cũ.
- Khi chạy `--remove-orphans`, proxy mất upstream `api` và request bắt đầu lỗi.

**Vì vậy, service rename phải đi cùng cập nhật upstream/service discovery và kế hoạch cutover.**

### 12.2 Một runbook có thể review

1. **Ghi nhận hiện trạng:** Engine context, project, service graph, image digests, published ports, networks, mounts và logs/metrics.
2. **Xác định chủ sở hữu:** ai được phép đổi service name và ai chịu trách nhiệm chuyển traffic/jobs.
3. **Chuẩn bị artifact mới:** image đã build/test/scan, registry và deployment manifest được phê duyệt.
4. **Sửa mọi tham chiếu:** `depends_on`, network aliases, reverse proxy, healthchecks, secrets, monitoring dashboards và job scheduler.
5. **Bảo vệ dữ liệu:** xác định shared volumes, writer ownership, backup/restore và migration schema nếu cần.
6. **Triển khai có kiểm soát:** đưa service mới lên môi trường thử nghiệm và kiểm tra readiness.
7. **Cutover:** chuyển traffic/queue routing sang service mới, bảo đảm request mới không còn vào service cũ.
8. **Drain:** cho service cũ hoàn tất công việc đang xử lý, giải phóng locks/connections.
9. **Xác nhận orphan:** đối chiếu labels, model và owner, bảo đảm service cũ thật sự không còn cần.
10. **Dọn:** dùng `--remove-orphans` ở phạm vi được phê duyệt hoặc thao tác ID cụ thể.
11. **Nghiệm thu:** API/worker và database hoạt động, cổng cũ không còn bị chiếm, không có duplicate processing.
12. **Ghi bằng chứng:** thời điểm, người thực hiện, container IDs đã xóa, image digests và hướng rollback.

### 12.3 Vì sao không thể bảo đảm zero downtime chỉ bằng Compose?

`docker compose up -d --remove-orphans` có thể tạo, dừng, xóa hoặc recreate containers theo kế hoạch Compose và trạng thái Engine. Nó **không tự đảm bảo** ứng dụng đã drain request, database transaction hoàn tất, reverse proxy switch upstream atomically hay clients retry đúng cách.

Nếu yêu cầu không gián đoạn, cần thiết kế load balancer, network routing, readiness, session handling, connection draining và khả năng deploy song song theo platform. Với nhiều host, có thể cần orchestrator hay hệ thống release điều phối phù hợp.

### 12.4 Nếu không thể dừng writer cũ ngay

Đôi khi service cũ phải tiếp tục chạy tới lúc xử lý hết queue. Thay vì xóa ngay:

- Không publish thêm host port gây xung đột.
- Định tuyến request mới sang service mới.
- Hạn chế producer cấp thêm việc cho worker cũ.
- Theo dõi số công việc còn in-flight và tiến độ drain.
- Đặt thời hạn dừng, người phê duyệt và cơ chế rollback.
- Chỉ cleanup khi đã có bằng chứng không còn công việc cần hoàn tất.

Giữ orphan trong giai đoạn chuyển đổi **phải là trạng thái có quản lý**, không phải hậu quả bị bỏ quên.

## 13. CI/CD: phòng orphan do cấu hình thay đổi theo job

### 13.1 Nguyên nhân trong pipeline

- Job build/test dùng project name cố định trên runner dùng chung.
- Job A tạo service `debug` với override, job B chỉ áp file chính và dọn orphan.
- Hai branch cùng dùng `COMPOSE_PROJECT_NAME=app`, dẫn đến nhầm owner.
- Pipeline đổi service name nhưng không có bước cleanup được review.
- Pipeline dùng profile khác với production hoặc thiếu file `-f`.
- Một job thất bại trước cleanup, để lại containers/network/volume.
- Deployment remote context vô tình trỏ sang Engine khác.

**Chìa khóa là tính nhất quán của project identity và model**, không phải đặt `--remove-orphans` trong mọi lệnh.

### 13.2 Chọn project name riêng cho từng job

Ví dụ **minh họa** với biến CI đã được chuẩn hóa và kiểm tra:

```bash
docker compose -p "test-job-009" -f compose.yaml up -d
docker compose -p "test-job-009" -f compose.yaml ps -a
docker compose -p "test-job-009" -f compose.yaml down
```

Trong CI thực tế, project name nên được sinh **duy nhất** theo job/run với ký tự hợp lệ, tránh xung đột giữa các job và không dùng dữ liệu không tin cậy làm tên shell command mà thiếu xử lý. Cần kiểm soát cleanup và retention của volumes/artifacts.

### 13.3 Kiểm tra cấu hình đúng trước deploy

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
```

Lệnh thứ nhất xác minh model, lệnh thứ hai cho service list. **Không in full `docker compose config` lên CI log khi environment có secret**, vì output đã nội suy có thể chứa credentials.

Nếu production dùng override/profiles, phải validate **tổ hợp file/profile đó**. Một file đơn lẻ PASS không chứng minh deployment model hoàn chỉnh đúng.

### 13.4 Không bật tự động xóa trên shared runner một cách mù quáng

Dùng `COMPOSE_REMOVE_ORPHANS=1` trên toàn runner có thể làm job A xóa container mà job B đang dùng nếu cả hai vô tình trùng project. Dùng `COMPOSE_IGNORE_ORPHANS=1` toàn cục lại có thể che mất drift.

Với môi trường shared, cần:

- Dùng namespace/project name riêng.
- Chọn Engine/context có kiểm soát.
- Áp quyền Docker API tối thiểu và tách workload tin cậy/không tin cậy.
- Quản lý cleanup trên đúng project do job tạo.
- Giữ log/audit về containers đã dừng/xóa.
- Không cho untrusted PR tự chạy Compose file có mounts/privileges production.

### 13.5 Báo cáo drift thay vì xóa tự động

Một pipeline có thể thu **tên service trong model** và **service labels của containers cùng project** để tạo báo cáo drift, nhưng không nhất thiết tự thực hiện remove. Nếu production cần phê duyệt, tạo danh sách:

```text
Project: orders-prod
Model services: backend, cache, web
Existing service labels: api, backend, cache, web
Candidate orphan: api
Action: REVIEW_REQUIRED
```

Báo cáo này dùng **dữ liệu minh họa**, không lấy từ Engine thật. Nó giúp reviewer nhận ra service cũ còn hiện diện và có thời gian kiểm tra mounts/traffic trước cleanup.

## 14. Bảo mật và quan sát khi phát hiện orphan

### 14.1 Orphan là một dạng configuration drift

Một container được tạo từ cấu hình cũ nhưng vẫn running có thể mang:

- Image tag/digest chứa lỗ hổng đã được vá ở bản mới.
- Cấu hình network hoặc published ports không còn mong muốn.
- Secret cũ hoặc token chưa rotate.
- Privileged mounts, capabilities và Docker socket access.
- Policy resource limits khác chuẩn hiện tại.
- Sidecar/debug tooling đáng lẽ chỉ chạy ở staging.

Do đó, **đánh giá orphan là kiểm soát bảo mật và vận hành**, không chỉ là dọn tài nguyên.

### 14.2 Nhưng tự động xóa cũng tạo rủi ro

Xóa nhầm một service logging/monitoring có thể làm mất khả năng quan sát; xóa nhầm một worker có thể bỏ dở giao dịch; xóa nhầm database có thể mất writable-layer data.

Một chính sách production nên tách:

- **Phát hiện:** lấy danh sách ứng viên dựa trên labels và model.
- **Đánh giá:** kiểm tra owner, data, traffic, risk và rollback.
- **Phê duyệt:** xác nhận resource nào có thể dừng/xóa.
- **Thực thi:** thao tác theo scope nhỏ nhất được phép.
- **Xác minh:** không còn lưu lượng cũ, service mới vẫn healthy.
- **Audit:** lưu bằng chứng thay đổi và quyết định.

### 14.3 Theo dõi các tín hiệu nào?

| Tín hiệu | Nơi quan sát | Ý nghĩa |
| --- | --- | --- |
| Số containers cùng project | `docker ps -a` theo label | Xác định thay đổi số lượng sau deploy |
| Service labels không còn trong model | So runtime labels với `config --services` | Danh sách orphan candidates |
| Published port cũ còn lắng nghe | `docker inspect` / host network observability | Rủi ro traffic tới phiên bản cũ |
| CPU/RAM/PIDs của container cũ | `docker stats` khi container chạy | Lãng phí tài nguyên hoặc background work |
| Connections/requests tới service cũ | Reverse proxy, tracing, service metrics | Cutover đã hoàn tất chưa |
| Queue depth và active consumers | Queue/broker metrics | Có duplicate processing hoặc work chưa drain? |
| Volume mounts và trạng thái backup | `docker inspect` / backup system | Dữ liệu cần bảo vệ trước cleanup |
| Image version/digest và CVEs | Inventory/image scanning | Rủi ro chạy phiên bản đã cũ |
| Thời điểm tạo container | `docker inspect` | Timeline đổi cấu hình và release |
| Sự kiện stop/die/destroy | `docker events` / audit logs | Bằng chứng cleanup hoặc hành vi bất thường |

`docker events` chỉ thể hiện sự kiện Engine; **không tự kết luận lệnh xóa orphan là đúng về nghiệp vụ**. Cần gắn với ticket/release và phép thử ứng dụng.

### 14.4 Kiểm soát thông tin nhạy cảm khi điều tra

Không paste nguyên `docker inspect` ra issue/chat công khai: nó có thể chứa environment values, command arguments, mount paths, network addresses hoặc labels nhạy cảm. Chỉ xuất **những trường được phép**, hoặc dùng bản báo cáo đã được biên soạn cho reviewer.

Khi điều tra image cũ/credentials, không khởi động container debug có quyền cao hoặc mount Docker socket vào ứng dụng để “tiện cleanup”.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý có kiểm soát |
| --- | --- | --- |
| Cảnh báo `Found orphan containers` sau khi rename | Service key cũ không còn trong model | So sánh labels/model, kiểm tra traffic/data rồi dọn đúng scope |
| Orphan vẫn còn sau `docker compose down` | Container không thuộc model hiện tại và down không dùng tùy chọn remove-orphans | Xác minh project và cân nhắc `down --remove-orphans` nếu muốn gỡ cả lab |
| `up` tạo thêm service mới nhưng service cũ vẫn chạy | Compose không tự đổi tên container theo service key mới | Cutover/đánh giá rồi cleanup; đừng tưởng chỉ là update image |
| Container mới báo `port is already allocated` | Orphan cũ hoặc service khác chiếm host port | Xem port bindings và owner, chuyển traffic rồi gỡ đúng container |
| `docker compose ps` không thấy orphan nhưng `docker ps -a` có | CLI/model/phiên bản hiển thị khác hoặc thiếu file/profile | Lọc project labels, inspect service label |
| Không tìm thấy orphan như đã dự đoán | Lệnh đang dùng project/context khác | `docker context show`, project name, labels và file selection |
| Cùng tên service nhưng có hai bộ containers | Hai project khác nhau hoặc nhiều Engine | Xác nhận `-p`, `COMPOSE_PROJECT_NAME` và Docker context |
| Chạy `--remove-orphans` xóa debug service vẫn cần | Lần chạy mới thiếu override/profile | Cố định tập `-f`/profiles, khôi phục service theo config đúng |
| Cấu hình đổi nhưng YAML PASS, container cũ vẫn chạy | `config` chỉ kiểm tra model, không dọn runtime | Quan sát Docker Engine và thực hiện quy trình reconcile |
| `docker compose restart` không dọn orphan | Restart chỉ làm việc với containers thuộc thao tác tương ứng | Sử dụng lệnh dọn orphan có kiểm soát nếu đã xác minh |
| `docker compose pull` không dọn orphan | Pull chỉ lấy images, không quản lý container cũ | Phân biệt image lifecycle với container lifecycle |
| Orphan có state `Exited` nhưng vẫn hiện trong `ps -a` | Container đã dừng nhưng chưa bị xóa | Kiểm tra mounts/logs trước khi xóa |
| Service cũ giữ volume có dữ liệu | Tồn tại named/anonymous volume hoặc writable-layer data | Backup/di chuyển dữ liệu; không dùng `down -v` |
| Xóa orphan xong API mất kết nối | Reverse proxy/app vẫn dùng DNS/service name cũ | Cập nhật dependencies/upstreams, smoke test và rollback |
| Hai worker xử lý job trùng | Service mới và orphan cũ cùng consume queue | Drain, lock/idempotency, ngừng consumer cũ có kiểm soát |
| Orphan tiếp tục dùng image lỗi thời | Không cleanup hoặc không cập nhật inventory | Đánh giá CVE/permissions, ưu tiên migration và remove đúng lúc |
| `COMPOSE_IGNORE_ORPHANS` làm mất cảnh báo | Bỏ qua phát hiện nhưng không xóa | Tắt biến khi cần audit và xem containers theo labels |
| `COMPOSE_REMOVE_ORPHANS` gây xóa ngoài ý định | Tự động remove trong ngữ cảnh chọn thiếu files/profiles | Không bật toàn cục; dùng project names rõ ràng và review |
| Cleanup thất bại vì container đang busy/race | Workload còn chạy, có thao tác Compose khác đồng thời | Dừng automation cạnh tranh, xem owner/logs, thao tác tuần tự |
| `docker rm -f` làm ứng dụng mất giao dịch | Dừng process đột ngột khi còn in-flight work | Graceful drain/stop, backup và data consistency checks |
| CI job làm hỏng môi trường khác | Trùng project name trên shared Docker Engine | Unique project name, scope credentials và isolate jobs |
| Đã xóa container nhưng host disk không giảm nhiều | Images/volumes/logs còn giữ dữ liệu hoặc driver đặc thù | Đo đúng đối tượng, không prune bừa |
| Container name khác trước khi đổi Compose version | Quy ước đặt tên có thể khác | Dùng project/service labels thay vì hardcode tên |

### 15.1 Tình huống “cảnh báo orphan nhưng service đó vẫn cần”

Hãy hỏi:

1. Project name có bị đổi từ `-p` hoặc environment không?
2. Lần triển khai trước có dùng thêm `-f compose.observability.yaml` không?
3. Lần này có thiếu `--profile debug` hoặc một profile tùy chọn khác không?
4. Có thay file do CI checkout branch khác hoặc build một partial stack không?
5. Service còn owner và traffic/jobs không?

Nếu **có**, ưu tiên sửa cách gọi/cấu hình thay vì thêm `--remove-orphans` để “cho sạch log”.

### 15.2 Tình huống “không có cảnh báo nhưng vẫn có containers cũ”

Có thể vì:

- Containers cũ ở **project khác**.
- Engine context đã thay đổi.
- Labels không đủ để Compose nhận diện như project hiện tại.
- Orphan detection bị tắt hoặc kết quả bị ảnh hưởng phiên bản/cách gọi.
- Containers cũ được tạo thủ công không thuộc project.

Khi đó cần **inventory và kiểm tra owner** dựa trên Engine thực tế; không tạo project mới hoặc thay tên để cố kích hoạt warning.

### 15.3 Tình huống “xóa orphan rồi vẫn lỗi cổng”

Host port có thể đang bị một ứng dụng host khác hoặc một container khác project chiếm. Đừng tiếp tục xóa thêm containers ngẫu nhiên. Kiểm tra host port/listener, published ports và project labels, sau đó xác định owner phù hợp.

## 16. Phân biệt các lệnh Compose trong quy trình đổi cấu hình

| Lệnh | Tác động chính | Có tự giải quyết orphan không? |
| --- | --- | --- |
| `docker compose config --quiet` | Kiểm tra model, không chạy container | **Không** |
| `docker compose config --services` | Liệt kê service names trong model | **Không**, chỉ hỗ trợ đối chiếu |
| `docker compose ps -a` | Quan sát containers theo phạm vi CLI/model | **Không** |
| `docker compose up -d` | Tạo/cập nhật và chạy model hiện tại | **Không mặc nhiên xóa tất cả orphan** |
| `docker compose up -d --remove-orphans` | Áp model và loại bỏ orphan được nhận diện | **Có**, cần review phạm vi |
| `docker compose stop` | Dừng các containers theo thao tác Compose | Không phải lệnh cleanup orphan |
| `docker compose restart` | Restart containers hiện có | Không phải lệnh reconcile service rename |
| `docker compose down` | Gỡ containers/network thuộc model/project theo cơ chế CLI | Không nên giả định dọn hết orphan |
| `docker compose down --remove-orphans` | Gỡ project và orphan | **Có**, nhưng dừng/gỡ cả project |
| `docker compose down --remove-orphans --volumes` | Gỡ project/orphan và volumes thuộc phạm vi | **Rất rủi ro với dữ liệu** |
| `docker compose pull` | Lấy images | **Không** |
| `docker compose build` | Build images | **Không** |
| `docker container prune` | Dọn stopped containers toàn Engine | Không đúng phạm vi và không an toàn thay cho cleanup Compose |

Nhắc lại: trong production, hãy chọn **thao tác nhỏ nhất** giải quyết được mục tiêu đã xác minh. Nếu chỉ cần ngăn một worker cũ nhận thêm jobs, có thể phải **drain và stop worker ấy** trước, chứ không nhất thiết chạy `down --remove-orphans` cho toàn hệ thống.

## 17. Checklist xử lý orphan trước và sau triển khai

### Trước khi triển khai cấu hình mới

- [ ] Đã xác minh đúng Docker Engine context và Compose plugin version.
- [ ] Đã cố định project name qua chiến lược rõ ràng (`-p`, `name` hoặc environment theo quản trị).
- [ ] Đã xác minh **đầy đủ các file `-f` và profiles** dùng cho môi trường.
- [ ] Đã chạy `docker compose config --quiet` và xem service list mà không lộ secret.
- [ ] Đã ghi nhận current service labels, container IDs, images, ports và mounts.
- [ ] Đã phân loại service đổi tên, bị xóa hoặc tách sang override mới.
- [ ] Đã kiểm tra dependency DNS, reverse proxy, worker queue và monitoring khi rename.
- [ ] Đã có backup/restore và data-migration plan cho stateful services.
- [ ] Đã xác định ai phê duyệt cleanup và mốc dừng service cũ.
- [ ] Không bật auto-remove orphan toàn cục trên Engine dùng chung.

### Trước khi thực hiện cleanup

- [ ] Danh sách ứng viên dựa trên **project/service labels**, không chỉ tên container.
- [ ] Xác nhận service không bị “ẩn” vì thiếu file/profile.
- [ ] Xác nhận không có traffic, jobs in-flight hoặc active writer cần giữ.
- [ ] Xác nhận cổng, network, volume và dữ liệu quan trọng đã được xử lý.
- [ ] Đã chốt image/config version và hướng rollback.
- [ ] Chọn `up --remove-orphans`, `down --remove-orphans` hoặc xóa theo ID đúng bối cảnh.
- [ ] Không dùng prune hay `down --volumes` chỉ để xóa cảnh báo.
- [ ] Có logs/metrics cần thiết trước khi xóa nếu phục vụ incident review.

### Sau cleanup

- [ ] Lọc lại `docker ps -a` theo project label để xác nhận container cũ không còn.
- [ ] Service mới vẫn running và **ready**, không chỉ container đã tạo.
- [ ] Published port và reverse proxy trỏ đúng service mới.
- [ ] Không có duplicate queue processing hoặc cron chạy hai bản.
- [ ] Named volumes/mounts và dữ liệu cần thiết vẫn tồn tại.
- [ ] CPU/RAM/PIDs và số containers trở về baseline mong muốn.
- [ ] Không có error rate bất thường trong logs/monitoring.
- [ ] Ticket/release record có container IDs đã xử lý, thời điểm và người phê duyệt.
- [ ] CI/CD được sửa để lần sau dùng đúng project/files/profiles, không lặp drift.

## 18. Câu hỏi tự kiểm tra

1. **Orphan container trong Docker Compose là gì?** Container cùng project nhưng không còn thuộc tập service hiệu lực mà Compose đang quản lý trong ngữ cảnh lệnh.
2. **Container Exited có luôn là orphan không?** Không. Nó có thể vẫn là service hợp lệ chỉ đang dừng.
3. **Orphan process trong Linux có giống orphan container không?** Không. Đó là hai khái niệm khác nhau.
4. **Vì sao đổi `api` thành `backend` có thể tạo orphan?** Compose coi tên service mới là một service khác, còn container mang label cũ có thể vẫn tồn tại.
5. **Hai containers cùng tên gần giống có đủ chứng minh cùng Compose project không?** Không; phải xem labels/project identity.
6. **Label nào giúp xác nhận project?** `com.docker.compose.project`.
7. **Label nào giúp xác định service của một container Compose?** `com.docker.compose.service`.
8. **Tại sao phải dùng `docker ps -a` thay vì chỉ `docker ps`?** Để thấy cả containers đã Exited.
9. **`docker compose config --services` có liệt kê tất cả containers trên Engine không?** Không. Nó liệt kê service names trong model hiệu lực.
10. **`docker compose config --quiet` có tự dọn orphan không?** Không. Nó chủ yếu kiểm tra model.
11. **Vì sao chạy thiếu file override có thể dẫn đến cảnh báo?** Service nằm trong file bị bỏ khỏi model hiện tại dù container cũ vẫn có.
12. **Tắt profile debug có chắc đồng nghĩa muốn xóa debugger không?** Không. Phải xem owner và mục đích profile.
13. **Đổi project name có xóa containers của project cũ không?** Không. Nó có thể tạo bộ tài nguyên mới dưới định danh khác.
14. **`docker compose up -d --remove-orphans` làm gì?** Áp model hiện tại và dừng/xóa các orphan được nhận diện theo phạm vi lệnh.
15. **`docker compose down --remove-orphans` có chỉ xóa orphan không?** Không. Nó còn gỡ containers/network của cả project theo phạm vi thao tác.
16. **Tại sao tránh thêm `--volumes`?** Vì có thể xóa named/anonymous volumes chứa dữ liệu.
17. **Orphan không có published port có thể vẫn nguy hiểm không?** Có. Nó có thể xử lý queue/jobs hoặc giữ quyền truy cập và tiêu thụ tài nguyên.
18. **Nếu old web giữ host port thì service mới có thể gặp lỗi gì?** Port binding conflict hoặc “port is already allocated”.
19. **Có nên xóa orphan đang phục vụ traffic để làm sạch log ngay không?** Không. Cần cutover, drain, smoke test và phê duyệt.
20. **Named volume còn sau xóa container có nghĩa dữ liệu đã an toàn tuyệt đối không?** Không. Vẫn cần backup/restore và kiểm tra đúng mount.
21. **`COMPOSE_IGNORE_ORPHANS=1` có xóa orphan không?** Không. Nó bỏ qua cơ chế phát hiện/cảnh báo theo hỗ trợ.
22. **`COMPOSE_REMOVE_ORPHANS=1` có nên bật toàn CI runner dùng chung?** Không nên mặc định; có nguy cơ xóa service của model khác nếu trùng project.
23. **Vì sao cần ghi Docker context khi điều tra?** Vì containers thuộc Engine đích, có thể khác laptop đang chạy CLI.
24. **Có thể dùng `docker container prune` để dọn chính xác orphan đang running không?** Không; đây là lệnh toàn Engine cho stopped containers và sai phạm vi.
25. **Nếu container cũ và mới cùng consume queue, rủi ro là gì?** Duplicate processing, locks và dữ liệu sai nếu thiếu idempotency.
26. **Điều gì cho thấy một service rename thật sự hoàn tất?** Service mới ready, traffic/jobs đã chuyển, dữ liệu được bảo vệ và service cũ không còn cần.
27. **CI có thể tránh xung đột project bằng cách nào?** Sử dụng project name riêng theo job và giữ nhất quán tập `-f`/profiles.
28. **Lệnh nào phù hợp để đọc service label mà không in toàn bộ environment?** `docker inspect --format` chọn label cụ thể.
29. **Nếu xóa orphan rồi API lỗi, cần kiểm tra gì?** Upstream DNS, proxy config, image/version, network, data mounts và rollback.
30. **Nguyên tắc trọng tâm là gì?** Phân biệt **cảnh báo dựa trên model** với **quyết định xóa dựa trên quyền sở hữu, dữ liệu và tác động thực tế**.

**Ghi nhớ:** Orphan container trong Docker Compose không phải “container không có process cha” mà là **container thuộc cùng Compose project nhưng không còn khớp với tập service đang khai báo hiệu lực**. Khi đổi tên/xóa service hoặc thay overrides/profiles, hãy **xác minh Docker Engine, project name, service labels, port/mounts và traffic** trước khi dọn. `docker compose up -d --remove-orphans` hoặc `down --remove-orphans` có thể giải quyết đúng trường hợp, nhưng **chúng là thao tác thật lên container, không phải lệnh chỉ ẩn cảnh báo**. Với hệ thống stateful hoặc production, ưu tiên **backup, cutover, drain, phê duyệt, cleanup có phạm vi và smoke test** để vừa hết orphan vừa không mất dữ liệu hay gián đoạn dịch vụ.

