# Phân biệt dọn một project với lệnh prune ảnh hưởng toàn Docker host

Trong quá trình bảo trì một Docker Compose stack, câu lệnh `docker compose down` có thể là cách phù hợp để gỡ các container và network của **một project**. Nhưng việc chuyển từ đó sang `docker system prune` hay `docker volume prune --all` với ý nghĩ “dọn cho sạch hơn” là một bước đổi **phạm vi tác động** rất lớn: lệnh prune kiểm kê tài nguyên **trên cả Docker daemon**, không chỉ tài nguyên do Compose project bạn đang đứng trong thư mục tạo ra.

Ví dụ, một host CI chia sẻ có hai project `cleanup-a-001` và `cleanup-b-001`. Project A kết thúc lượt kiểm thử, container đã dừng nhưng named volume còn giữ dữ liệu cần đối chiếu. Nếu chạy `docker compose -p cleanup-a-001 down`, bạn chủ yếu dọn tài nguyên runtime của A và giữ volume được quản lý theo mặc định. Nhưng nếu tiếp tục chạy lệnh prune volume ở cấp daemon khi volume A không còn được container tham chiếu, dữ liệu trong volume có thể bị xóa; một lệnh prune rộng còn có thể đụng tài nguyên của project B hoặc các ứng dụng **không dùng Compose** trên cùng daemon.

Bài thuộc chương **Bảo trì và nâng cấp** của module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ hiểu rõ ranh giới **Compose project ↔ Docker host/daemon**, vòng đời container/network/image/volume/build cache, các cờ của `down` và từng họ lệnh `prune`; sau đó thực hành hai project cùng dùng một Compose file, có service, network, named volume, biến môi trường và healthcheck. Mục tiêu là biết bảo trì môi trường phát triển hoặc kiểm thử tích hợp mà vẫn bảo vệ dữ liệu bền vững, secrets, các project cùng host và khả năng tái tạo của stack.

> **Giới hạn an toàn:** Các lệnh prune trong bài là ví dụ **để nhận diện phạm vi và rủi ro**, không phải checklist cần chạy trên máy thật. Lab chỉ dùng project và volume có thể xóa trong một Docker Engine **riêng dành cho thử nghiệm**. Không dùng `prune`, `down --volumes`, `rm` hoặc `docker system df -v` trên host production/shared không được phép. Nội dung được soạn trong STEP 4, **chưa chạy Docker runtime** hoặc kiểm thử phá hủy tài nguyên thực tế.

## 1. Phạm vi tài nguyên: một project không đồng nghĩa một Docker host

Docker CLI/Compose plugin giao tiếp với **Docker daemon** được chọn bằng Docker context/endpoint. Docker Compose project là một nhóm logical resources trên daemon đó; còn lệnh Docker Engine cấp cao như `docker container prune` hoặc `docker system prune` hoạt động theo trạng thái **tất cả tài nguyên phù hợp điều kiện trên daemon**.

```text
                  Docker CLI / Compose
                          │
                   Docker context
                          ▼
                 Docker Engine: host X
       ┌─────────────────────────────────────┐
       │                                     │
       │ Project cleanup-a-001               │
       │   app-a ── network-a                │
       │      │                              │
       │   named volume-a                    │
       │                                     │
       │ Project cleanup-b-001               │
       │   app-b ── network-b                │
       │      │                              │
       │   named volume-b                    │
       │                                     │
       │ Không thuộc hai project             │
       │   other-container, other-image      │
       │   other-network, build cache        │
       └─────────────────────────────────────┘
             ▲                    ▲
             │                    │
     compose -p A down        docker system prune
     nhắm phạm vi A           xét cả daemon X
```

| Khái niệm | Dùng để xác định | Không bảo đảm |
| --- | --- | --- |
| Docker **context** | Docker daemon thực sự nhận lệnh | Context tên `qa` không tự chứng minh đó là máy test |
| Compose **project name** (`-p`) | Nhóm tài nguyên Compose cùng project trên daemon | Không cô lập dữ liệu nếu dùng external volume/network chung |
| Compose **service** | Vai trò workload như `web`, `db`, `worker` | Một service có thể có nhiều replica/one-off containers |
| Container | Đối tượng runtime có state `running`/`exited` | Container đã dừng vẫn có thể giữ tham chiếu đến volume và image |
| Named volume | Vùng lưu dữ liệu do Docker quản lý | Không phải backup, không tự nhân bản giữa host |
| Image | Artifact dùng để tạo container | Nhiều project có thể dùng chung image/tag/digest |
| Build cache | Dữ liệu tăng tốc việc build image | Không thuộc riêng một Compose project theo cách đơn giản |

**Điểm quan trọng:** `docker compose -p cleanup-a-001 down` không yêu cầu hệ thống quét mọi container `exited` trên daemon để xóa chúng. Ngược lại, `docker container prune` **không hỏi** bạn đang đứng trong thư mục Compose nào hoặc vừa sửa file nào; nó áp tiêu chí “stopped container” ở cấp Docker daemon.

### Vì sao cùng tên project trên hai daemon vẫn là hai stack khác nhau?

`cleanup-a-001` trên host X và `cleanup-a-001` trên host Y là hai nhóm tài nguyên độc lập nếu hai daemon thật sự khác nhau. Tuy nhiên, hai context tên `dev` và `qa` có thể **cùng trỏ tới một daemon**; khi đó `-p cleanup-a-001` nhắm cùng một project. Trước mọi lệnh làm thay đổi dữ liệu, cần xác minh **daemon thật + project + quyền sở hữu tài nguyên**, không chỉ tên thư mục hoặc prompt shell.

## 2. Các mức “dọn” từ ít phá hủy đến có thể xóa dữ liệu

Trong ngôn ngữ vận hành, “dọn container” có ít nhất năm nghĩa khác nhau. Không nên dùng một từ chung `clean` để che sự khác biệt này.

| Mục tiêu | Lệnh điển hình | Phạm vi | Dữ liệu/ảnh hưởng cần lưu ý |
| --- | --- | --- | --- |
| Tạm dừng service | `docker compose stop api` | Container của service trong project | Container, network và named volume vẫn còn |
| Khởi động lại container hiện có | `docker compose restart api` | Service trong project | Không tự áp dụng YAML/env mới; có thể gián đoạn request |
| Gỡ container service đã dừng | `docker compose rm api` | Service của project | Gỡ container, không đồng nghĩa xóa named volume |
| Gỡ stack runtime | `docker compose down` | Container/network Compose quản lý theo project | Named volume và images thường được giữ |
| Gỡ stack **kèm volumes** | `docker compose down --volumes` | Project + named/anonymous volumes đủ điều kiện | **Có thể xóa DB, upload, queue data** |
| Gỡ stack **kèm images** | `docker compose down --rmi all` | Project + image được chọn theo option | Ảnh hưởng cache/pull và có thể đụng image dùng chung |
| Prune stopped containers | `docker container prune` | **Cả daemon** | Container đã dừng của project khác có thể bị gỡ |
| Prune unused images | `docker image prune` hoặc `-a` | **Cả daemon** | Image không còn được container tham chiếu có thể bị xóa |
| Prune unused networks | `docker network prune` | **Cả daemon** | Network không có container dùng, kể cả không phải project hiện tại |
| Prune unused volumes | `docker volume prune`/`--all` | **Cả daemon** | Dữ liệu volume không được container tham chiếu có thể mất |
| Prune nhiều loại tài nguyên | `docker system prune` | **Cả daemon** | Có thể gỡ container/network/image/cache; thêm `--volumes` càng rủi ro |
| Prune build cache | `docker builder prune`, `docker buildx prune` | Builder/cache được chọn | Ảnh hưởng hiệu suất và khả năng build offline của job khác |

Với các tùy chọn `--all`/`-a` của từng lệnh, **ý nghĩa không giống nhau**. Ví dụ `docker image prune -a` mở rộng từ dangling images sang các images không được container dùng; `docker volume prune --all` (nếu phiên bản hỗ trợ) mở rộng đến cả **named volumes không được container dùng**. Đừng suy rằng cùng một cờ `-a` có chính sách xóa giống nhau giữa container/image/volume.

### Quy tắc chọn lệnh

Nếu mục tiêu của bạn là **“dừng và tháo project A, giữ dữ liệu để chạy lại”**, dùng Compose với đúng `-p`, đúng `-f` và **không** thêm `--volumes`. Nếu mục tiêu là **“giải phóng storage toàn Docker Engine vì đĩa sắp đầy”**, đó là một nhiệm vụ host-level: cần inventory, chủ sở hữu, backup/retention, chính sách dọn và phê duyệt riêng; **không** chỉ thay `down` bằng `prune`.

## 3. Hiểu chính xác `docker compose down` mặc định

Khi được chạy với đúng tập Compose files và project, `down` thông thường dừng và gỡ:

1. Các container của service thuộc project mà Compose quản lý theo mô hình/lệnh.
2. Các network mà Compose tạo cho project, bao gồm default network nếu tồn tại.
3. Không mặc định xóa named volumes đã khai báo và images của service.

Ví dụ:

```bash
docker compose -p cleanup-a-001 -f compose.yaml down
```

Nếu project A có database PostgreSQL lưu trong named volume `cleanup-a-001_db_data`, volume đó thường **vẫn tồn tại** sau lệnh. Lần `up` tiếp theo có thể dùng lại dữ liệu khi tên project, volume source và mount target không đổi. `down` cũng không phải một thao tác backup; volume còn trên cùng daemon vẫn có thể mất khi disk/host hỏng hoặc bị xóa bằng lệnh khác.

### Container nào bị xóa, container nào không?

Compose dùng metadata project/service trên Docker Engine để nhận diện những container do nó quản lý. Một container được tạo bằng `docker run` không mang metadata Compose project tương ứng **không tự là thành viên project** chỉ vì tên giống. Ngược lại, container service cũ bị tách khỏi Compose file hiện tại có thể trở thành **orphan** và cần xử lý có chủ đích.

Xem state trước:

```bash
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker ps -a --filter "label=com.docker.compose.project=cleanup-a-001"
```

Lệnh `docker ps -a --filter label=...` là kiểm kê theo label trên **toàn daemon**, nhưng chỉ hiện các container khớp nhãn project. Labels là dấu hiệu ownership hữu ích, **không phải cơ chế phân quyền hoặc bằng chứng không có resource chia sẻ**.

### `down` không làm mới volume hoặc image

Không có gì lạ khi sau `down`:

```bash
docker volume ls
docker image ls
```

vẫn còn volume/image từng được project sử dụng. Chúng có vòng đời riêng. Nếu một anonymous volume không bị gỡ khi `down` mặc định, nó có thể không được tự gắn lại ở lần `up` tiếp theo vì không có tên ổn định để tham chiếu. Với dữ liệu quan trọng, ưu tiên **named volume hoặc storage rõ định danh**, không dựa vào việc container cũ còn tồn tại.

## 4. Những cờ `down` làm phạm vi thay đổi mạnh

### `--volumes` / `-v`: tác động trực tiếp lên dữ liệu

```bash
# CHỈ minh họa cú pháp; không dùng trên stack có dữ liệu cần giữ.
docker compose -p cleanup-a-001 -f compose.yaml down --volumes
```

Theo ngữ nghĩa Compose, `--volumes` yêu cầu gỡ **named volumes được khai báo trong phần `volumes` của Compose project**, cùng **anonymous volumes** được gắn vào container đủ điều kiện. Nó **không gỡ volume khai báo `external: true` bằng cơ chế `down --volumes`**, nhưng đừng coi chữ `external` là bùa hộ mệnh: một lệnh host-level hoặc người có quyền Docker vẫn có thể xóa một external volume khi đủ điều kiện và chọn đúng lệnh.

**Nếu volume đang chứa PGDATA, uploads, message queue hoặc dữ liệu kiểm thử cần đối chiếu, `down --volumes` có thể khiến ứng dụng khởi động với dữ liệu trống sau đó.** Compose không hỏi từng bảng PostgreSQL xem có thể mất hay không.

### `--remove-orphans`: xóa container không còn trong model hiện tại

```bash
# Chỉ khi đã kiểm kê orphan của đúng project và tập file.
docker compose -p cleanup-a-001 -f compose.yaml \
  down --remove-orphans
```

An orphan là container mang nhãn cùng Compose project nhưng service tương ứng **không còn được định nghĩa trong Compose model hiện tại**. Nó có thể là service đã bị xóa/đổi tên, hoặc service được định nghĩa trong một file override mà bạn **quên truyền `-f`**. Vì vậy `--remove-orphans` vẫn nhắm project, nhưng có thể gỡ thứ bạn không hề định gỡ nếu dùng sai bộ file/profile hoặc project name.

**Trước khi dùng:** kiểm tra `docker compose ps -a`, `docker ps -a --filter label=com.docker.compose.project=...`, tập `-f` và ai đang sở hữu container orphan. Không tự động xóa orphan của project khác bằng cách cố gắng “đoán tên”.

### `--rmi local|all`: images có thể được chia sẻ

```bash
# CHỈ minh họa. Có thể làm lần deploy sau phải pull/build lại.
docker compose -p cleanup-a-001 -f compose.yaml down --rmi local
docker compose -p cleanup-a-001 -f compose.yaml down --rmi all
```

`--rmi local` yêu cầu Compose gỡ images thuộc project không có tag tùy chỉnh phù hợp tiêu chí Compose; `--rmi all` nhắm các images được service sử dụng. Việc gỡ image thực tế còn phụ thuộc Docker Engine: một image đang được container khác tham chiếu có thể không bị xóa. **Không giả định vì chỉ gọi project A mà image là tài sản độc quyền của A** — project B có thể dùng cùng digest/tag, và việc xóa image có thể khiến B hoặc CI phải pull lại sau này.

### Không kết hợp các cờ phá hủy để “reset cho chắc”

```bash
# PHẢN VÍ DỤ KHÔNG ĐƯỢC CHẠY TRÊN MÔI TRƯỜNG CHIA SẺ:
docker compose -p some-project -f compose.yaml \
  down --volumes --rmi all --remove-orphans
```

Lệnh này kết hợp gỡ container/network với dữ liệu volume, images và container orphan. Nó có thể hợp lệ cho một **project test disposable đã kiểm kê**, nhưng là lựa chọn nguy hiểm nếu dùng như bước bảo trì thường ngày. Đặc biệt, không dùng `down -v` để “chữa” container unhealthy, startup race hoặc image upgrade không tương thích với PGDATA.

## 5. Từng họ `prune` hoạt động ở cấp Docker daemon

`prune` có nghĩa là **thu gom những đối tượng thỏa trạng thái không còn được sử dụng/tham chiếu** theo quy tắc của lệnh và Docker version. “Không được sử dụng” ở đây là một tính chất kỹ thuật, **không** đồng nghĩa “không còn ai cần dữ liệu này”.

### 5.1. `docker container prune`

```bash
# THAM KHẢO, KHÔNG CHẠY TRÊN DAEMON CHIA SẺ:
docker container prune
```

Lệnh nhắm các **stopped containers** trên daemon, không phân biệt project A, B hay container tạo bằng `docker run`. Một job migration `Exited (0)` có thể là thành công và đang được giữ làm bằng chứng kiểm thử; nó vẫn thuộc nhóm container đã dừng mà prune có thể gỡ. Container còn chạy thường không nằm trong tập này.

Nếu container đã dừng vẫn gắn một named volume, nó còn là một **tham chiếu tới volume**. Sau khi gỡ container, volume có thể trở thành “unused” theo tiêu chí Engine, tăng rủi ro bị xóa bởi một lượt volume prune sau đó.

### 5.2. `docker image prune` và `docker image prune -a`

```bash
# THAM KHẢO, KHÔNG CHẠY VÔ ĐIỀU KIỆN:
docker image prune
docker image prune -a
```

Mặc định image prune thường nhắm **dangling images** — images không còn tag sử dụng theo tiêu chí Engine. Khi thêm `-a`, phạm vi mở rộng đến **images không được container nào tham chiếu**, kể cả images còn tag. Cùng image có thể là nền cho nhiều project; xóa một image không dùng hiện tại có thể gây tải mạng và downtime ở lần khởi động lại nếu registry đang không truy cập được.

**Image prune không đồng nghĩa xóa volume**, nhưng nó có thể phá khả năng tái tạo ngoại tuyến nếu image chỉ được cache local và registry/tag đã biến mất. Lưu image digest, registry và rollback artifacts theo chính sách trước đợt bảo trì.

### 5.3. `docker network prune`

```bash
# THAM KHẢO; lệnh chạy ở cấp daemon.
docker network prune
```

Lệnh xóa các **network không được container sử dụng** theo quy tắc Engine, ngoại trừ các network hệ thống được bảo vệ. Nếu team có một network bên ngoài Compose tạo sẵn để nối các project, network đó có thể đang không có container nào attach tại một thời điểm và bị coi là unused. Network `external: true` trong YAML không tự miễn trừ nó khỏi mọi lệnh host-level.

Sau khi gỡ network, một stack tham chiếu `external: true` có thể không start được cho tới khi network được tạo lại đúng cấu hình, subnet, labels và policy.

### 5.4. `docker volume prune` và `docker volume prune --all`

```bash
# CỰC KỲ NHẠY CẢM VỚI DỮ LIỆU. Chỉ dùng để đọc cú pháp trong bài:
docker volume prune
docker volume prune --all
```

Trên các Docker CLI/Engine có tùy chọn `--all`, prune volume mặc định nhắm các **anonymous volumes không được container dùng**, còn `--all` mở rộng tới cả **named volumes** không được container dùng. Chi tiết tùy chọn và hành vi theo Docker version phải kiểm tra bằng `docker volume prune --help` trên đúng daemon/CLI; không áp một giả định bất biến cho mọi bản cũ.

Điều kiện “unused” thường xoay quanh việc **có container nào còn tham chiếu volume hay không**. Named volume chứa database của một project vừa `down` có thể **không còn container nào tham chiếu**, dù dữ liệu vẫn là tài sản quan trọng. Nếu dùng prune bao gồm named volumes, đó là một cách gây mất dữ liệu rất thực tế.

Không dùng `docker volume prune --all` làm bước dọn CI mặc định trên shared daemon. Nếu phải loại bỏ một volume test, hãy xác nhận **chính xác tên, project ownership, backup và tình trạng sử dụng**, sau đó dùng thao tác giới hạn đúng đối tượng do team quản lý; vẫn phải chấp nhận rủi ro mất dữ liệu nếu nhầm mục tiêu.

### 5.5. `docker system prune`

```bash
# VÍ DỤ ĐỂ NHẬN DIỆN ĐỘ RỘNG, KHÔNG CHẠY TRÊN HOST THẬT:
docker system prune
docker system prune -a
docker system prune -a --volumes
```

`docker system prune` kết hợp nhiều lớp thu gom ở cấp daemon, thường gồm stopped containers, unused networks, dangling images và build cache không dùng. `-a` mở rộng phạm vi image unused; `--volumes` bổ sung việc prune volumes theo chính sách/phiên bản Engine, thường được mô tả với **anonymous volumes** trong các bản Docker hiện hành. Không đánh đồng `system prune --volumes` với `volume prune --all`: hãy đọc đúng `--help` của từng lệnh.

**Rủi ro dây chuyền:** System prune có thể gỡ stopped containers trước; khi đó tham chiếu volume từ các container vừa bị gỡ không còn nữa. Một lượt volume prune riêng sau đó có thể tìm thấy nhiều volume “unused” hơn trước, dù không ai thay đổi nhu cầu giữ dữ liệu.

### 5.6. Build cache cũng không thuộc riêng project

```bash
# CÁC LỆNH HOST/BUILDER-LEVEL; không thực hiện trong lab:
docker builder prune
docker buildx prune
```

BuildKit/buildx cache được chia sẻ theo builder/daemon đang sử dụng. Dọn cache có thể giải phóng disk nhưng làm build của các repo/job khác chậm hơn hoặc không thực hiện được khi registry/package mirror tạm mất. Một số driver/builder có phạm vi cache khác Docker Engine mặc định; phải xem **builder đang chọn** và policy retention trước khi dọn.

## 6. Nguy cơ xóa nhầm tăng theo chuỗi container → volume

Hãy theo dõi một named volume chứa database:

```text
   db container đang chạy
          │ gắn vào
          ▼
   named volume data
          │
       compose stop
          ▼
   stopped container vẫn tồn tại
          │ vẫn tham chiếu volume
          ▼
   compose down / container prune
          │ container bị gỡ
          ▼
   named volume vẫn chứa dữ liệu
          │ nhưng có thể không còn
          │ container tham chiếu
          ▼
   volume prune --all (host-level)
          │ nếu volume đủ tiêu chí unused
          ▼
   VOLUME BỊ XÓA → nguy cơ mất dữ liệu
```

Đây là lý do **“không có container đang chạy” không phải bằng chứng volume an toàn để xóa**. Khi ứng dụng bảo trì, database có thể được stop tạm thời; khi upgrade image, container cũ có thể được recreate; khi QA kết thúc, data volume vẫn cần giữ để đối chiếu kết quả.

| Trạng thái hiện tại | Container tham chiếu volume? | Có cần giữ data? | Có an toàn để prune? |
| --- | --- | --- | --- |
| `db` đang chạy | Có | Thường có | Không; prune cũng không được dùng để thay backup |
| `db` đã `stop` | Thường có, nếu container còn tồn tại | Có thể có | Không chỉ dựa trên việc container stopped |
| `down` đã gỡ container, volume vẫn còn | Có thể không | Rất có thể có | **Không**, phải dựa vào ownership/retention |
| CI one-off volume có marker test | Tùy container đã bị `--rm` chưa | Phụ thuộc quy trình bằng chứng | Không tự suy từ không có container |
| Disposable volume có quyết định xóa được duyệt | Có thể không | Không | Chỉ xóa trong phạm vi cụ thể và sau kiểm tra |

### Named volume, anonymous volume, bind mount và external volume

- **Named volume**: có tên ổn định, Compose project thường thêm prefix nếu không dùng `name:` cố định. Dễ tái sử dụng và dễ bị host-level volume prune ảnh hưởng khi unused.
- **Anonymous volume**: Docker cấp tên/ID tự động; có thể còn sau container removal theo tùy lệnh, nhưng khó gắn lại đúng trong lần `up` mới. Không dùng làm chiến lược dữ liệu quan trọng.
- **Bind mount**: dữ liệu ở một thư mục host. Các lệnh Docker volume prune **không quản lý nội dung thư mục host này**, nhưng `rm -rf` từ shell, app hoặc việc mount sai path vẫn có thể xóa dữ liệu. `down` không “backup” bind mount.
- **External volume**: Compose dùng tài nguyên đã tồn tại do một bên quản lý, `down -v` không xóa theo cơ chế Compose; **host-level prune, thao tác admin và retention của backend vẫn có thể ảnh hưởng** nếu không có rào chắn riêng.

Một file `compose.yaml` có trường `volumes: state: external: true` không khiến Engine kiểm tra “volume này là production, xin đừng bao giờ xóa”; với Docker, đó vẫn là một volume có metadata/lifecycle thật.

## 7. Preflight trước mọi lệnh làm sạch: đúng daemon, đúng project, đúng dữ liệu

Thứ tự kiểm tra nên là **daemon → project → containers → networks/volumes/images → dữ liệu → quyền xóa**.

### Bước A — Xác minh Docker context và daemon

```bash
docker context show
docker info --format 'name={{.Name}} id={{.ID}} os={{.OSType}}'
docker compose version
```

Nếu dùng remote Docker context, lệnh `docker compose down` hoặc `docker system prune` được thực hiện trên **daemon từ xa**, không phải ổ đĩa laptop chỉ vì lệnh chạy trên laptop. Docker context tên `qa` không bảo đảm đó là server QA; nên so endpoint/daemon ID với inventory được phê duyệt.

### Bước B — Kiểm kê đúng project

```bash
docker compose -p cleanup-a-001 -f compose.yaml config --quiet
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker ps -a \
  --filter "label=com.docker.compose.project=cleanup-a-001"

docker network ls \
  --filter "label=com.docker.compose.project=cleanup-a-001"

docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-a-001"
```

Compose thường gắn nhãn `com.docker.compose.project` và `com.docker.compose.service` cho container, cùng nhãn ownership tương ứng với network/volume được quản lý. **Tài nguyên external và tài nguyên tạo thủ công có thể không có nhãn Compose**, nên kết quả lọc theo project chưa chắc bao phủ mọi dependency cần bảo vệ.

### Bước C — Hiểu tài nguyên toàn host trước khi nghĩ tới prune

```bash
# Chỉ đọc/tổng hợp dung lượng Docker daemon.
docker system df
docker system df -v
docker ps -a
docker image ls
docker volume ls
docker network ls
```

`docker system df -v` là báo cáo dung lượng/số lượng tham chiếu theo thông tin Engine, **không phải dry-run của `docker system prune`** và không được dùng như một danh sách chính xác “những file sẽ mất”. Nếu disk gần đầy, còn có log files, filesystem host và dữ liệu ngoài Docker; đừng giả định mọi gigabyte dùng đều do dangling images.

### Bước D — Xác định chính sách giữ dữ liệu

Trước khi thay đổi:

1. Volume nào chứa database, migrations, uploads, cache tái tạo được hay artifact kiểm thử cần lưu?
2. Backup nào đã được xác minh restore, backup có nằm ngoài host không?
3. Có container đã stop nhưng vẫn là bản ghi/đối tượng đang được một job khác dùng không?
4. Có image tag/digest quan trọng cần giữ để rollback hoặc chạy offline không?
5. Project có external network/volume hoặc container orphan từ file override bị bỏ quên không?
6. Host có shared CI runner, project của team khác, Docker daemon rootless/remote hoặc buildx builder dùng chung không?
7. Có người/automation khác đang tạo container/volume trong khi bạn kiểm kê không?

**Không** thực hiện host prune chỉ vì một vài đối tượng trông `unused`. “Unused theo Engine” không phải “được phép xóa theo nghiệp vụ”.

## 8. Lab: hai project trên cùng daemon, volume hoàn toàn tách biệt

Ta sẽ dùng **cùng một file `compose.yaml`**, chạy hai lần bằng **hai tên project khác nhau**, không có published port, không bind mount dữ liệu, không có database thật:

```text
                        Docker Engine LAB
           ┌────────────────────────────────┐
           │  cleanup-a-001                 │
           │   app ── lab_net               │
           │     └── volume state (A)       │
           │                                │
           │  cleanup-b-001                 │
           │   app ── lab_net               │
           │     └── volume state (B)       │
           │                                │
           │  inspector one-off mỗi project │
           └────────────────────────────────┘

 Sau down A: app/network A được gỡ;
 volume A còn; app B và volume B không đổi.
```

**Điều kiện:** Docker Engine/Compose V2 ở một daemon dành riêng cho thực hành, có thể pull `alpine:3.20`, quyền chạy project test và dung lượng nhỏ. Tuyệt đối không dùng lệnh purge host trong lab. Hai project names trong bài chỉ an toàn nếu **chưa được ai khác sử dụng trên daemon đó**.

### 8.1. Tạo `compose.yaml`

Trong một thư mục mới, lưu:

```yaml
services:
  app:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        echo "APP_RUNNING"
        exec sleep 3600
    volumes:
      - state:/state
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "test -d /state"]
      interval: 5s
      timeout: 2s
      retries: 5

  inspector:
    image: alpine:3.20
    profiles: ["tools"]
    command: ["sh", "-ec", "cat /state/owner.txt"]
    depends_on:
      app:
        condition: service_healthy
    volumes:
      - type: volume
        source: state
        target: /state
        read_only: true
    networks:
      - lab_net

networks:
  lab_net: {}

volumes:
  state:
    labels:
      training.purpose: "docker-compose-cleanup-lab"
```

Thiết kế lab:

- `app` chạy lâu và được đánh dấu `healthy` sau khi thư mục mount `/state` đã tồn tại.
- `inspector` là service tùy chọn dùng profile `tools`; khi được target trực tiếp bằng `run --rm -T inspector`, nó đọc file marker từ **named volume của cùng project**, không ghi nội dung.
- Không có host port hoặc container name cố định, tránh xung đột giữa project A và B.
- Volume có label `training.purpose` để người học thực hành kiểm kê; label **không** là cơ chế chống xóa và không thay kiểm tra project ownership.
- Không có `external: true` hoặc tên volume cố định, vì mỗi project cần một volume riêng.
- Healthcheck chỉ kiểm tra mount path, **không chứng minh marker đã được ghi đúng**; bài sẽ có phép kiểm tra nội dung riêng.

### 8.2. Preflight trước khi khởi chạy

```bash
docker context show
docker compose version
docker compose -p cleanup-a-001 -f compose.yaml config --quiet
docker compose -p cleanup-b-001 -f compose.yaml config --quiet
docker compose ls --all
```

Phải xác minh daemon **thật sự là lab**, không phải Docker context production. Kiểm tra tên project A/B không thuộc người khác. `config --quiet` chỉ chứng minh Compose file hợp lệ, không chứng minh tài nguyên cùng tên trên daemon được phép ghi đè.

## 9. Lab: dựng A và B rồi ghi marker khác nhau

### Bước 1 — Khởi động hai project

```bash
docker compose -p cleanup-a-001 -f compose.yaml up -d app
docker compose -p cleanup-b-001 -f compose.yaml up -d app

docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker compose -p cleanup-b-001 -f compose.yaml ps -a
```

Sau vài chu kỳ healthcheck, `app` của mỗi project thường `Up (healthy)`. Chúng là **hai container khác nhau** với network và named volume riêng, dù cả hai dùng image `alpine:3.20`.

### Bước 2 — Ghi dữ liệu khác nhau vào từng volume

Các lệnh ví dụ dùng shell Bash/Zsh/WSL2:

```bash
docker compose -p cleanup-a-001 -f compose.yaml exec -T app \
  sh -c 'printf "%s\n" "DATA_OWNED_BY_A" > /state/owner.txt'

docker compose -p cleanup-b-001 -f compose.yaml exec -T app \
  sh -c 'printf "%s\n" "DATA_OWNED_BY_B" > /state/owner.txt'
```

Việc ghi qua `exec` cho thấy named volume gắn vào từng container **đang tồn tại trên daemon được chọn**. Nếu đang làm trong PowerShell và gặp vấn đề truyền dấu nháy cho native CLI, dùng WSL2/Bash hoặc điều chỉnh quoting có kiểm soát; không thay đường dẫn volume trên host bằng phỏng đoán.

### Bước 3 — Đọc marker bằng one-off inspector

```bash
docker compose -p cleanup-a-001 -f compose.yaml \
  run --rm -T inspector

docker compose -p cleanup-b-001 -f compose.yaml \
  run --rm -T inspector
```

Kỳ vọng:

```text
Project A → DATA_OWNED_BY_A
Project B → DATA_OWNED_BY_B
```

Hai dòng trên mô tả **kết quả kỳ vọng**, không phải output có prefix do Compose tự thêm. `run --rm` tạo một **container one-off** để đọc file rồi gỡ container đó sau khi hoàn tất. Nó **không xóa named volume**. Nếu inspector lỗi `No such file`, cần kiểm tra bước ghi và đúng `-p` trước khi nghĩ tới xóa/recreate.

### Bước 4 — Kiểm kê metadata và đặt tên volume thực

```bash
docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-a-001"

docker volume ls \
  --filter "label=com.docker.compose.project=cleanup-b-001"

docker volume inspect cleanup-a-001_state
docker volume inspect cleanup-b-001_state

docker compose ls --all
```

Theo quy tắc Compose mặc định, hai volume thường có tên:

```text
cleanup-a-001_state
cleanup-b-001_state
```

Nhãn project và tên resource phải được đọc từ daemon thật trước thao tác xóa. Không coi tên đã dự kiến ở đây là giá trị luôn đúng nếu YAML dùng `volumes.name`, `external: true` hoặc Compose platform khác.

### Bước 5 — Chứng minh hai project dùng chung image nhưng không chung volume

```bash
docker compose -p cleanup-a-001 -f compose.yaml ps -q app
docker compose -p cleanup-b-001 -f compose.yaml ps -q app
docker image inspect alpine:3.20 \
  --format 'image_id={{.Id}}'
```

Container ID của A và B khác nhau, còn chúng có thể tham chiếu **cùng image ID** `alpine:3.20` trên daemon. Như vậy có **nhóm tài nguyên riêng theo project** nhưng **image store và build cache vẫn là tài nguyên chung của daemon**. Đây là lý do image prune không có ranh giới owner đơn giản như `-p`.

## 10. Lab: `down` project A, xác minh volume A còn và B không bị ảnh hưởng

Chỉ thực hiện sau khi xác nhận hai project đều là **lab disposable thuộc quyền mình**.

### Bước 1 — Gỡ runtime A nhưng không dùng `--volumes`

```bash
docker compose -p cleanup-a-001 -f compose.yaml down
```

Sau lệnh này, container `app` và network managed của A thường không còn. Nhưng **named volume A vẫn được giữ**.

### Bước 2 — Đọc lại cả A và B

```bash
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker compose -p cleanup-b-001 -f compose.yaml ps -a

docker volume inspect cleanup-a-001_state
docker volume inspect cleanup-b-001_state

docker compose -p cleanup-b-001 -f compose.yaml \
  run --rm -T inspector
```

Kỳ vọng:

| Kiểm tra | Sau `down A` | Ý nghĩa |
| --- | --- | --- |
| `ps -a` của A | Không còn app/container runtime A | Project A đã được tháo runtime |
| `volume inspect cleanup-a-001_state` | Thành công | Named volume A được giữ |
| `ps -a` của B | `app` vẫn running/healthy | Project B không bị down |
| Inspector của B | `DATA_OWNED_BY_B` | Dữ liệu B vẫn đọc được |
| Volume B | Vẫn tồn tại | `down A` không nhắm B volume |
| Image `alpine:3.20` | Vẫn có thể được cả hai project dùng | `down` không mặc định xóa image |

**Bài học:** `down` scoped bằng project **khác** với `prune` quét toàn daemon. Song đây chỉ là chứng minh với **volume managed riêng**. Nếu hai project cùng trỏ tới `external volume` có tên cố định, dừng một project vẫn có thể ảnh hưởng nghiệp vụ đang dùng tài nguyên chia sẻ nếu ứng dụng/traffic phụ thuộc nhau, dù Compose không xóa volume.

### Bước 3 — Dựng A trở lại và kiểm tra marker bền vững

```bash
docker compose -p cleanup-a-001 -f compose.yaml up -d app
docker compose -p cleanup-a-001 -f compose.yaml \
  run --rm -T inspector
```

Kỳ vọng `DATA_OWNED_BY_A` vẫn được in dù container A cũ đã bị xóa rồi tạo lại. Đây là **persistence qua down/up trên cùng daemon**, không phải backup. Nếu marker mất, cần so context/project/volume mount; **không** dùng host prune để “khắc phục” mất data.

## 11. Lab tùy chọn: `down --volumes` đúng phạm vi có thể xóa A nhưng không xóa B

Đây là phần **có tác động xóa dữ liệu**. Chỉ thực hiện nếu hai marker/volume là **dữ liệu lab được phép mất**, và đã kiểm tra Docker daemon không có tài nguyên thật dùng chung.

### Bước 1 — Xác minh ownership trước khi xóa

```bash
docker context show
docker compose -p cleanup-a-001 -f compose.yaml ps -a
docker volume inspect cleanup-a-001_state
docker volume inspect cleanup-b-001_state
```

Vì A vừa được `up` lại, volume A đang attach vào container A. Đừng chạy lệnh xóa nếu tên A/B đang thuộc một người khác hoặc nếu volume A chứa dữ liệu cần giữ.

### Bước 2 — Chỉ hủy volume A

```bash
# CHỈ CHẠY CHO PROJECT LAB A DISPOSABLE.
docker compose -p cleanup-a-001 -f compose.yaml down --volumes
```

Với Compose-managed named volume `state` của A, lệnh dự kiến gỡ `cleanup-a-001_state` cùng runtime A. **Nó không nhắm volume `cleanup-b-001_state`** của project B trong lab này.

### Bước 3 — Kiểm chứng mất dữ liệu A và B còn nguyên

```bash
# Kỳ vọng lỗi "No such volume" cho A; đây là kết quả thử nghiệm.
docker volume inspect cleanup-a-001_state

# Kỳ vọng vẫn thành công cho B.
docker volume inspect cleanup-b-001_state
docker compose -p cleanup-b-001 -f compose.yaml \
  run --rm -T inspector
```

Lệnh `docker volume inspect` cho A sẽ có exit code khác 0 vì volume bị gỡ **có chủ đích**; không cần chạy nó trong script CI bật `set -e` nếu mục tiêu chỉ là quan sát output sau xóa. Với B, marker phải vẫn là `DATA_OWNED_BY_B`.

### Bước 4 — Dọn project B khi thực sự kết thúc lab

Nếu B cũng là project lab disposable đã được phép xóa:

```bash
docker compose -p cleanup-b-001 -f compose.yaml down
```

Lệnh giữ volume B. Nếu bạn muốn loại bỏ luôn **dữ liệu lab B**, phải thực hiện một quyết định riêng sau khi xác minh owner/retention, không suy từ việc bài học kết thúc rằng mọi volume đều nên xóa. Có thể dùng `down --volumes` khi project còn được xác định đúng và volume thật sự chỉ thuộc lab, hoặc xóa một volume có tên cụ thể theo thủ tục được phê duyệt. **Không dùng `docker volume prune --all` để xóa chỉ một volume B**.

## 12. Không có “dry-run prune” chung: phải tự lập danh sách ứng viên

Nhiều người kỳ vọng `docker system prune --dry-run` in chính xác danh sách sẽ xóa. **Không có một cờ dry-run thống nhất, đáng tin cậy cho toàn bộ họ prune Docker CLI phổ biến**. `docker system df -v`, `docker ps -a`, `docker volume ls` và `docker image ls` là công cụ kiểm kê, không phải bằng chứng lệnh prune chắc chắn xóa đúng các mục đang thấy.

### Read-only inventory trước khi đụng lệnh host-level

```bash
docker context show
docker info --format 'name={{.Name}} id={{.ID}}'

docker system df -v
docker ps -a
docker image ls
docker volume ls
docker network ls
docker buildx ls
```

`docker buildx ls` liệt kê builders nếu plugin buildx khả dụng; việc bạn thấy builder tên `default` không chứng minh mọi build cache của mọi team cùng một nơi. Những builder remote/driver riêng có vòng đời cache khác nhau.

### Docker prune có filter, nhưng filter không là hàng rào bảo mật

Nhiều lệnh prune hỗ trợ các tiêu chí như thời gian `until` hoặc `label`; chi tiết phụ thuộc **từng subcommand và phiên bản Docker**. Hãy đọc:

```bash
docker container prune --help
docker image prune --help
docker network prune --help
docker volume prune --help
docker system prune --help
docker builder prune --help
```

Không có bảo đảm rằng một filter `label=com.docker.compose.project=A` được áp dụng đồng nhất cho containers, images, networks, volumes và build cache. Nhiều image/build cache **không mang label project**. Một label cũng có thể được đặt sai hoặc trùng, và đối tượng “unused” có thể thay đổi **giữa lúc bạn kiểm kê và lúc lệnh prune chạy** khi CI jobs khác đang tạo/xóa container.

### Vì sao `--force` nguy hiểm trong tự động hóa?

`docker system prune -f` hay `docker volume prune -f` bỏ yêu cầu xác nhận tương tác. Chúng **không thu hẹp phạm vi**, không thực hiện backup, không xác minh owner và không bảo đảm “chỉ dọn job hiện tại”. Trong CI, script chạy với `-f` thường gây mất dữ liệu nhanh hơn vì không có điểm để con người phát hiện nhầm daemon/project.

**Khuyến nghị:** Nếu phải xử lý đầy disk trên shared daemon, hãy điều tra nguyên nhân, đặt maintenance window, phối hợp owner, ghi lại inventory/backup/đối tượng cụ thể và dùng quy trình dọn có kiểm soát. Tốt nhất dùng **runner/daemon test tạm thời** có thể hủy **toàn máy test** theo chính sách, thay vì chạy host prune mù quáng trên daemon có nhiều workload.

## 13. Những ngoại lệ khiến “scoped cleanup” cũng có thể gây hậu quả ngoài project

`docker compose down` hạn chế phạm vi **container/network được Compose quản lý theo project**, nhưng tác động nghiệp vụ có thể đi xa hơn nếu bạn thiết kế tài nguyên chia sẻ.

### External volumes và networks

```yaml
# ĐOẠN TRÍCH MINH HỌA: không phải lab đầy đủ.
services:
  app:
    image: alpine:3.20
    volumes:
      - shared_data:/data
    networks:
      - shared_net

volumes:
  shared_data:
    external: true

networks:
  shared_net:
    external: true
```

Khi hai project dùng cùng `shared_data` hoặc `shared_net`, chúng có dependency chung. `down -v` không tự xóa external volume theo ngữ nghĩa Compose, nhưng ứng dụng trong một project có thể **sửa/xóa file trong volume dùng chung**. Ngược lại, `docker volume prune --all` hoặc `network prune` ở cấp daemon có thể tác động tài nguyên external nếu nó đủ tiêu chí unused tại thời điểm prune.

### Tên cố định và project name bị ghi đè

`container_name` hoặc `volumes.name` cố định có thể tạo xung đột/đồng sở hữu khó nhận diện. Biến `COMPOSE_PROJECT_NAME`, top-level `name:`, cờ `-p` và thư mục làm việc ảnh hưởng tên project theo thứ tự ưu tiên của Compose. **Truyền `-p` tường minh** và đọc config/project labels là cách giảm nhầm lẫn, nhưng vẫn phải xác minh đúng Docker context.

### File override, profiles và orphan

Một stack thật có thể dùng:

```bash
docker compose \
  -p business-dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d
```

Nếu lúc dọn bạn **quên `-f compose.dev.yaml`**, model hiện tại khác model đã chạy. Một service chỉ có trong override có thể bị xem như orphan; `--remove-orphans` lúc đó có thể gỡ container của service mà một developer khác vẫn cần. Không dựa vào `COMPOSE_FILE` trong shell của đồng đội để quyết định xóa mà chưa đối chiếu config đang dùng.

### Docker daemon từ xa và quyền chia sẻ

Hai developer dùng context `qa-1` và `qa-2` có thể cùng trỏ tới một Docker daemon. Lệnh `docker system prune` của một người nhìn **cùng image/cache/volume** với người còn lại. Nếu access tới Docker daemon được chia sẻ, quyền đó thường rất mạnh; tổ chức nên cấp quyền/runner theo environment, audit thao tác và cô lập production khỏi CI test để tránh rủi ro từ lệnh cleanup vô tình.

## 14. CI: cleanup theo project, không prune toàn daemon

CI thường cần dọn tài nguyên sau test nhưng vẫn giữ logs và data artifacts khi lỗi. Một quy trình an toàn có thứ tự:

1. **Chọn daemon test riêng**, xác minh Docker context/endpoint/daemon ID từ inventory đã được phê duyệt; không dùng Docker context production.
2. **Đặt project name duy nhất theo job** và chỉ cho phép ký tự hợp lệ, không sử dụng input PR không tin cậy để dựng tên project/volume.
3. **Dựng đúng tập Compose files/profiles**, không đổi đột ngột tên project giữa các bước.
4. **Chạy test và lưu mã thoát** của từng job; `ps` trả exit code 0 không chứng minh mọi container healthy hoặc test pass.
5. **Thu bằng chứng trước cleanup:** `ps -a`, `logs --timestamps`, kết quả test/SQL và artifacts cần giữ; che password/secret.
6. **Quyết định giữ/xóa volumes:** dữ liệu migration/test cần điều tra được backup/export theo retention; không xóa trước khi artifact thu thành công.
7. **Dọn đúng project:** `docker compose -p ... -f ... down` theo chính sách; chỉ dùng `--volumes` khi toàn bộ data của job disposable và đã được phê duyệt.
8. **Không tự chạy prune host** sau mỗi job trên shared CI daemon. Khi cần capacity cleanup, xử lý bằng job bảo trì riêng có chính sách host-level và audit.

### Ví dụ guard chống vô tình chọn project/daemon sai

Trong một Bash CI runner đã được cấu hình đáng tin, giả sử `EXPECTED_DAEMON_ID` lấy từ inventory riêng và `CI_RUN_SLUG` do CI cấp cho job:

```bash
set -eu

: "${EXPECTED_DAEMON_ID:?missing expected daemon ID}"
: "${CI_RUN_SLUG:?missing CI run slug}"

case "$CI_RUN_SLUG" in
  ''|*[!a-z0-9-]*)
    echo "REFUSE: invalid CI_RUN_SLUG" >&2
    exit 21
    ;;
esac

actual_id="$(docker info --format '{{.ID}}')"
if [ -z "$actual_id" ] || [ "$actual_id" != "$EXPECTED_DAEMON_ID" ]; then
  echo "REFUSE: Docker daemon does not match approved test host" >&2
  exit 22
fi

project="ci-$CI_RUN_SLUG"
printf 'Verified daemon; project=%s\n' "$project"

docker compose -p "$project" -f compose.yaml config --quiet
docker compose -p "$project" -f compose.yaml ps -a
```

**Đây là guard kiểm tra/kiểm kê, không tự chạy `down`.** Script thật cần bảo vệ nguồn `EXPECTED_DAEMON_ID` và project ownership, tránh nhập ID kỳ vọng bằng cách đọc từ chính daemon đang bị nghi sai trong cùng job. Kiểm tra cũng cần hạn chế biến `DOCKER_HOST`/`DOCKER_CONTEXT` hoặc endpoint override không được phê duyệt; nếu policy yêu cầu, truyền `docker --context <approved-context>` tường minh ở mọi lệnh. Với một daemon không tin cậy, daemon ID chỉ là tín hiệu kỹ thuật chứ không phải chứng chỉ mật mã.

### Cleanup trong shell trap có thể mắc bẫy gì?

Trong Bash, `trap ... EXIT` có thể giúp dọn project khi job thất bại, nhưng:

- Không thu log/backup trước khi dọn thì bằng chứng sự cố biến mất.
- Nếu biến `project` rỗng/đổi giá trị, cleanup có thể nhắm sai project.
- Nếu lệnh dọn dùng `--volumes` trong khi kiểm thử database cần bảo toàn dữ liệu, bản ghi bị xóa ngay khi CI fail.
- Nếu dùng `docker system prune -af --volumes` trong trap, phạm vi là daemon, không phải riêng job.
- Nếu Docker daemon mất kết nối, trap không bảo đảm dọn thành công; cần TTL/reaper theo ownership của runner test riêng.

Vì vậy triển khai CI nên có **pha thu bằng chứng → xác minh đích → cleanup scoped**, đồng thời coi runner/daemon cô lập là rào chắn quan trọng hơn mọi câu lệnh Bash.

## 15. Giải phóng dung lượng an toàn: xem nguyên nhân trước khi xóa

Khi Docker host sắp hết disk, cách xử lý phải phụ thuộc **tài nguyên nào tăng dung lượng**:

| Triệu chứng | Kiểm tra phù hợp | Không nên làm ngay |
| --- | --- | --- |
| Image store tăng mạnh sau nhiều lần build | `docker system df -v`, image IDs/digests, registry/cache policy | `docker image prune -a` khi chưa biết image nào cần offline rollback |
| Build cache chiếm nhiều | `docker buildx ls`, builder đang dùng, cache policy | `docker builder prune -af` trên builder chung |
| Stopped containers tích lũy | `docker ps -a`, labels/owner, one-off jobs | `docker container prune -f` trên toàn host CI |
| Named volumes ngày càng nhiều | `docker volume ls`, inspect labels/mounts, backup inventory | `docker volume prune --all -f` |
| Networks không attach | `docker network ls`, inspect network và external dependencies | `docker network prune -f` |
| PostgreSQL volume tăng | DB size, WAL retention, backup policy, disk/inodes | Xóa data files trong volume hoặc `down --volumes` |
| Container logs chiếm chỗ | Logging driver, log rotation, log retention | Xóa ngẫu nhiên file trong Docker data-root |
| Host filesystem thiếu dung lượng ngoài Docker | Công cụ OS/disk/FS inventory theo quyền quản trị | Giả định `docker system prune` sẽ xử lý hết |

Các đối tượng được Docker báo “reclaimable” là ước lượng kỹ thuật theo tham chiếu và loại tài nguyên, **không phải cam kết có thể xóa mà không mất nghiệp vụ**. Nếu vừa nâng cấp PostgreSQL, named volume đang giữ dữ liệu cũ cho rollback có thể bị coi là unused sau khi container cũ được gỡ — chính lúc đó xóa nhầm sẽ làm mất đường lùi.

### Chính sách giữ tối thiểu nên có

- **Database/volumes quan trọng:** giữ theo backup/restore đã được kiểm chứng, retention và RPO/RTO; không dựa vào Compose down.
- **Images phục vụ rollback:** lưu digest và bảo đảm có registry/cache hợp lệ, không chỉ mong tag chưa đổi.
- **Artifacts kiểm thử:** xác định ai được xem/xóa, thời hạn giữ, dữ liệu nhạy cảm phải được bảo vệ.
- **Build cache:** quota và chính sách eviction/builder riêng thay vì host prune tùy hứng.
- **Shared resources:** có owner, lý do tồn tại và lịch dọn định kỳ được thông báo cho các team.

## 16. Ma trận xử lý sự cố sau khi cleanup hoặc prune

| Biểu hiện | Nguyên nhân có thể | Hướng điều tra/khắc phục |
| --- | --- | --- |
| `compose down` xong nhưng volume vẫn hiện | Named volume được giữ mặc định | Hành vi bình thường; kiểm tra volume ownership, không prune |
| `compose up` lại thấy database “trống” | Đổi project name, Docker context, source volume hoặc đã xóa volume | Dừng ghi, đối chiếu mounts/volume, tìm backup; không tự reset tiếp |
| Sau `down --volumes` mất bảng/PGDATA | Named volume project đã bị gỡ | Kích hoạt restore runbook, không cố phục hồi bằng `docker start` |
| Project B bị mất stopped test container sau khi dọn A | Đã chạy `container prune` hoặc `system prune` ở cấp host | Xem audit/labels và kết quả prune, phân biệt lệnh scoped với host-level |
| Docker image vừa dùng biến mất sau prune | Image không còn container tham chiếu; `image prune -a` | Pull/build lại từ digest/registry đáng tin, kiểm tra bản cần rollback |
| CI build rất chậm sau maintenance | Build cache bị prune | Xem builder policy, cache import/export, tránh dọn global |
| External network biến mất | Network unused bị host prune, dù YAML đánh dấu external | Tạo lại theo cấu hình quản trị, kiểm tra subnet/security, không đoán IP |
| Volume “unused” nhưng có dữ liệu cần giữ | Container tham chiếu đã bị `down`/rm, retention chưa hết | Bảo vệ volume theo inventory; không chạy volume prune --all |
| `volume prune` không xóa volume đang được container dùng | Reference còn tồn tại | Hành vi bình thường; không gỡ container chỉ để buộc volume unused |
| `down --remove-orphans` gỡ service bất ngờ | Thiếu file override hoặc project name không khớp kỳ vọng | Kiểm tra labels và tập Compose files đã chạy, restore theo quy trình |
| `down --rmi all` khiến pull lỗi ở lần deploy sau | Image đã bị gỡ, registry không sẵn | Dùng image digest/registry mirror được phê duyệt, chuẩn bị rollback |
| `docker system df -v` hiển thị reclaimable lớn nhưng xóa rất ít | Ước lượng/references/cache khác phạm vi prune | Kiểm kê theo từng loại, đừng lặp `prune -f` mù quáng |
| Volume và container A/B bị trộn | Cùng tên project/context hoặc volumes có `name` cố định | Xem daemon ID, project labels, mounts, external resources |
| Script cleanup vô tình nhắm production | Docker context/DOCKER_HOST override hoặc tên `qa` giả | Dừng thao tác, ghi nhận audit, kích hoạt incident response |
| `docker system prune` trả thành công nhưng app lỗi sau đó | Image/cache/network/container phụ trợ bị gỡ | Điều tra logs, network, missing artifact; không coi exit 0 là “không ảnh hưởng” |

### Quy trình khi nghi đã xóa nhầm dữ liệu

1. **Dừng các thao tác ghi/xóa tiếp theo**; không chạy thêm prune, không khởi tạo DB mới trên cùng tên volume để “thử”.
2. **Ghi nhận daemon/context, project, timestamp, lệnh đã chạy và output** mà không đưa secrets vào log công khai.
3. **Kiểm tra metadata còn lại** (container, volume, mounts, logs của backup service) theo quyền được cấp; không tự sửa Docker data-root.
4. **Thông báo owner/incident response** nếu có dữ liệu thật hoặc SLA bị tác động.
5. **Khôi phục từ backup được xác minh** hoặc quy trình storage chuyên dụng; kiểm tra schema/data và giao dịch trước khi mở traffic lại.
6. **Điều chỉnh guard/retention/quyền/runner isolation** sau sự cố. Việc một volume không được tham chiếu không bao giờ là lý do đủ để bỏ kiểm soát ownership.

## 17. Checklist và câu hỏi tự kiểm tra

- [ ] Biết `docker compose down` nhắm một project trên daemon đang chọn, còn `docker * prune` chủ yếu xét đối tượng ở cấp toàn daemon/builder.
- [ ] Đã xác minh **Docker context, daemon identity, project name và tập `-f`** trước khi dọn.
- [ ] Không nhầm `stop`, `restart`, `rm`, `down` và `down --volumes`.
- [ ] Hiểu `down` mặc định giữ **named volumes** và images; không phải backup.
- [ ] Hiểu `down --volumes` có thể xóa dữ liệu bền vững của project.
- [ ] Biết `down --remove-orphans` có rủi ro nếu thiếu một Compose override/service.
- [ ] Biết `down --rmi local|all` có thể ảnh hưởng image cache và quyền triển khai lại.
- [ ] Phân biệt `container prune`, `image prune [-a]`, `network prune`, `volume prune [--all]`, `system prune` và `builder/buildx prune`.
- [ ] Không coi `reclaimable`, `unused` hay `dangling` là phê duyệt xóa theo nghiệp vụ.
- [ ] Biết gỡ stopped container có thể làm volume trước đó được tham chiếu trở thành unused.
- [ ] Nhận diện named volume không còn container tham chiếu vẫn có thể giữ dữ liệu quan trọng.
- [ ] Biết `external: true` không tạo cơ chế miễn nhiễm đối với lệnh host-level.
- [ ] Không dùng host prune làm cleanup mặc định của shared CI runner.
- [ ] Dùng labels/inspect để kiểm kê, nhưng không xem labels là phân quyền hoặc dry-run.
- [ ] Có backup/restore test, retention và RPO/RTO trước khi xóa stateful volumes.
- [ ] Không xóa Docker data-root thủ công để chữa thiếu disk.
- [ ] Khi có sự cố, dừng tác động và giữ bằng chứng trước khi restore hoặc chạy lại Compose.

**Câu hỏi 1:** Project A đã `down`, volume PostgreSQL A vẫn tồn tại nhưng không có container attach. `docker volume prune --all` trên daemon chung có chắc an toàn không? **Không.** Volume A có thể đủ tiêu chí unused và bị xóa dù đang giữ dữ liệu cần khôi phục.

**Câu hỏi 2:** `docker compose -p A down` và `docker container prune` khác nhau ở đâu? **Lệnh đầu nhắm runtime của project A** theo model Compose; lệnh thứ hai nhắm các stopped containers trên **toàn daemon** đủ tiêu chí.

**Câu hỏi 3:** `docker compose down --volumes` có mặc định xóa external named volume không? **Không theo cơ chế Compose down**; nhưng external volume vẫn có thể bị xóa do lệnh/quyền khác ở cấp Docker daemon.

**Câu hỏi 4:** Một container job `migrate` đã `Exited (0)` và được giữ để điều tra. `docker container prune` có thể xóa nó không? **Có.** Exit code 0 không bảo vệ nó khỏi tiêu chí stopped container.

**Câu hỏi 5:** Sau `down` project A, project B vẫn đang chạy nhưng cả A và B dùng `alpine:3.20`. Có nên gọi `docker image prune -a` để “xóa image của A” không? **Không.** Image là artifact dùng chung; prune image dựa trên tham chiếu container toàn daemon, không dựa độc quyền vào project A.

**Câu hỏi 6:** Dùng `--remove-orphans` khi quên file `compose.dev.yaml` có thể gây gì? **Container từ service chỉ có trong file override có thể bị xem là orphan và bị gỡ** nếu nó cùng project.

**Câu hỏi 7:** `docker system df -v` có phải dry-run chính xác của `docker system prune -a --volumes`? **Không.** Đó là thống kê storage; phạm vi prune còn tùy lệnh, flags, version và trạng thái tham chiếu lúc thực thi.

**Câu hỏi 8:** Vì sao `docker volume prune --all` sau `container prune` có thể nguy hiểm hơn lúc trước? **Container đã dừng bị gỡ có thể là tham chiếu cuối cùng tới named volume**, làm volume trở thành unused theo Docker dù dữ liệu vẫn quan trọng.

**Câu hỏi 9:** Một project dùng `external: true` cho network dùng chung. `docker network prune` có tự hiểu network này cần giữ vĩnh viễn vì external không? **Không.** Host prune đánh giá network theo Engine; cần ownership và policy ở cấp daemon.

**Câu hỏi 10:** CI có nên đặt `docker system prune -af --volumes` trong `trap EXIT` để chắc chắn sạch máy không? **Không trên shared daemon.** Lệnh có phạm vi host-level; nên dùng project name duy nhất, thu logs/artifacts và cleanup scoped.

**Câu hỏi 11:** Lab có hai project chạy trên **cùng daemon**, tên volume logic đều là `state`. Chúng có mặc định chia sẻ cùng named volume không? **Không.** Compose thường tạo `cleanup-a-001_state` và `cleanup-b-001_state`. Nếu khai báo `name:` cố định hoặc external volume thì phải đánh giá khác.

**Câu hỏi 12:** Disk sắp đầy và `docker system df -v` báo cache lớn. Có nên xóa PGDATA để lấy dung lượng nhanh không? **Không.** Phải xác định nguồn chiếm disk, retention và phương án giải phóng phù hợp; backup và dữ liệu bền vững không phải cache có thể xóa tùy tiện.

**Kết luận:** Trong Docker Compose, **dọn một project** và **prune trên Docker host** là hai cấp thao tác khác nhau. `docker compose down` giúp tháo runtime của project và thường giữ named volume, trong khi các lệnh `container/image/network/volume/system/builder prune` có thể ảnh hưởng tài nguyên **của nhiều project và ứng dụng khác trên cùng daemon**. Đặc biệt, một volume có dữ liệu quan trọng vẫn có thể bị Engine coi là unused sau khi container bị gỡ. Muốn bảo trì an toàn, hãy xác minh daemon/project, kiểm kê labels và mounts, bảo vệ backup/retention, chọn lệnh nhỏ nhất đáp ứng mục tiêu và **không thay cleanup scoped bằng host prune chỉ vì muốn dọn nhanh hơn**.
