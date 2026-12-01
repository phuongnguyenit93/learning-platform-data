# Sử dụng init khi cần xử lý tiến trình con phù hợp

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích **PID 1** trong Linux container, cách nhận tín hiệu khi Docker dừng container và nhiệm vụ **thu hồi (reap) tiến trình zombie**.
- Phân biệt **tiến trình con đang chạy**, **tiến trình mồ côi (orphan)** và **zombie**, biết khi nào ứng dụng phải tự gọi `wait()`/`waitpid()` và khi nào cần một init tối giản.
- Khai báo `init: true` cho đúng service trong Docker Compose, hiểu hành vi tương đương tùy chọn `docker run --init` và cách kiểm tra process tree thực tế.
- Giải thích mối liên hệ giữa `init`, `ENTRYPOINT`/`CMD` dạng exec, shell wrapper, `stop_signal` và `stop_grace_period`.
- Hiểu giới hạn: init **không** tự dừng toàn bộ cây tiến trình theo đúng nghiệp vụ, không tự hoàn tất job, không thay healthcheck/restart policy và không phải trình quản lý nhiều dịch vụ đầy đủ.
- Thực hành so sánh container **có** và **không có** init bằng Python tạo các tiến trình con/mồ côi, quan sát PID, trạng thái zombie và hành vi dừng.
- Áp dụng quy trình xử lý graceful shutdown cho worker, web server, database hoặc tiến trình tự fork, phù hợp môi trường development/CI mà không mất dữ liệu.

Bài thuộc chương **Tiến trình và dừng an toàn** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển/kiểm thử tích hợp có thể tái tạo, quản lý phụ thuộc, secrets, dữ liệu bền vững và sự cố lúc chạy. **Một container chạy được** chưa có nghĩa nó **dừng đúng cách**: nếu tín hiệu không đến ứng dụng hoặc các tiến trình con không được quản lý, thao tác `docker compose stop`/`up --force-recreate` có thể dẫn tới tác vụ bị ngắt đột ngột, log thiếu, giao dịch dang dở hoặc zombie tích lũy.

## 1. Tại sao lại có vấn đề PID 1 trong container?

Trên Linux, mỗi container thường có **PID namespace** riêng. Trong namespace đó, tiến trình đầu tiên mang số **PID 1**. Docker quản lý vòng đời container chủ yếu dựa vào tiến trình chính này.

Trong một container không có init được chèn vào, cấu trúc có thể là:

```text
Container PID namespace
└── PID 1: ứng dụng (python, node, nginx, ...)
    ├── PID 7: worker con
    └── PID 8: shell/script con
        └── PID 9: tác vụ nền
```

Nếu ứng dụng chính biết quản lý signal và con, cách bố trí này **có thể hoàn toàn phù hợp**. Nhiều dịch vụ chạy tốt mà không cần bật `init`.

Khó khăn bắt đầu khi:

- Chương trình PID 1 **không có handler phù hợp** cho tín hiệu dừng hoặc xử lý tín hiệu khác với người viết mong đợi.
- Ứng dụng sinh nhiều child process nhưng **không gọi wait** để thu hồi trạng thái exit của chúng.
- Shell wrapper khởi chạy app rồi giữ vai trò PID 1, nhưng **không chuyển tiếp SIGTERM** tới app.
- Một tiến trình con tạo thêm cháu, tự kết thúc, làm tiến trình cháu trở thành **mồ côi** và cần được một tiến trình tổ tiên phù hợp tiếp nhận.
- Có yêu cầu dừng worker, hoàn tất transaction, flush dữ liệu và thoát trong khoảng thời gian grace, nhưng chương trình chưa có thiết kế shutdown.

**Khuyến nghị:** xem xét process tree và thực tế signal handling trước, sau đó dùng `init: true` nếu cần một PID 1 tối giản để xử lý các trách nhiệm đặc biệt của init. Đừng mặc định “bật init là mọi vấn đề dừng container đều biến mất”.

## 2. Phân biệt child process, orphan và zombie

Ba khái niệm liên quan nhưng không đồng nhất:

| Trạng thái | Diễn giải | Trách nhiệm chính |
| --- | --- | --- |
| **Child đang chạy** | Tiến trình do một tiến trình cha tạo, vẫn đang thực thi. | Cha giám sát, gửi tín hiệu/dừng nếu cần và gọi wait sau khi child kết thúc. |
| **Orphan** | Tiến trình còn sống nhưng cha của nó đã thoát. | Kernel giao nó cho PID 1 hoặc một **subreaper** phù hợp trong PID namespace. |
| **Zombie** | Tiến trình **đã kết thúc** nhưng trạng thái exit chưa được cha thu hồi bằng `wait()`/`waitpid()`. | Cha hiện tại của zombie phải reap; init có thể reap các tiến trình được nhận nuôi. |

Zombie thường hiển thị trạng thái `Z` hoặc `<defunct>` trong một số công cụ `ps`. Đây **không phải** tiến trình đang tiếp tục chạy và tiêu thụ CPU như một worker thông thường; nó là bản ghi tiến trình chờ được thu hồi exit status. Nhiều zombie có thể làm cạn tài nguyên quản lý tiến trình/PID.

### 2.1. Vòng đời bình thường khi cha quản lý con đúng

```text
Ứng dụng cha (P)
   |
   +--- fork/exec ---> Child (C) thực thi công việc
                          |
                          +--- exit(code)
   |
   +--- wait(C) ------> Cha nhận exit status
                       Kernel loại bỏ entry zombie
```

Nếu `P` là cha trực tiếp của `C` và vẫn sống, **P phải có trách nhiệm wait C**. Một init đứng cao hơn trong process tree **không thể tự thay** thao tác wait cho child vẫn thuộc quyền của P.

### 2.2. Khi child tạo cháu rồi kết thúc

```text
Có init:
PID 1: init tối giản
└── PID 2: app
    └── PID 10: child
        └── PID 11: grandchild
          (child PID 10 thoát)
          grandchild được nhận nuôi bởi PID 1 init
          grandchild thoát -> init wait/reap

Không init:
PID 1: app
└── PID 10: child
    └── PID 11: grandchild
      (child PID 10 thoát)
      grandchild được nhận nuôi bởi PID 1 app
      grandchild thoát -> app phải wait/reap, nếu không có thể là zombie
```

Ở kịch bản trên, **app vẫn cần wait PID 10**, vì đó là child trực tiếp. Init giúp thu hồi các tiến trình **được nhận nuôi** sau khi cha khác thoát; nó không xóa nghĩa vụ quản lý child trực tiếp của app.

### 2.3. Không nhầm zombie với tiến trình treo

Một process `D`/`S`/`R` vẫn có thể đang chờ I/O, ngủ hoặc chạy; zombie `Z` thì **đã exit**. Khi chẩn đoán, cần phân biệt:

- Nhiều zombie: kiểm tra logic wait/reap.
- Child vẫn đang chạy sau khi app định dừng: kiểm tra signal forwarding, shutdown logic và process groups.
- Một request xử lý lâu nhưng không có child mới: kiểm tra timeout, thread pool hoặc network/database, không tự kết luận thiếu init.

## 3. `init: true` trong Docker Compose thực hiện điều gì?

Cú pháp:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["python", "-u", "/app/worker.py"]
```

Đây là ví dụ **cấu trúc**; nếu chưa có file `/app/worker.py` trong image hoặc chưa mount file, service sẽ không chạy được. Nhưng thuộc tính `init: true` là cốt lõi.

Theo Compose Specification và Docker Docs, `init: true` yêu cầu một **tiến trình init nhỏ làm PID 1** trong container, chịu trách nhiệm chủ yếu:

1. **Chuyển tiếp các tín hiệu** tới tiến trình ứng dụng trực tiếp mà init khởi chạy.
2. **Reap** các child/orphaned processes được nhận nuôi, tránh zombie tích lũy khi ứng dụng không thể quản lý chúng.
3. Giám sát tiến trình ứng dụng chính, trả exit status phù hợp và kết thúc khi ứng dụng chính kết thúc.

Với Docker Engine thông thường, cơ chế `--init` sử dụng một `docker-init` dựa trên **Tini**; daemon có thể được cấu hình dùng init binary khác. Vì vậy, chỉ nên giả định **vai trò và hành vi được đặc tả**, không hardcode tên executable `tini` hoặc đường dẫn binary của nó trong image.

### 3.1. Process tree có và không có init

```text
init: false (mặc định ở nhiều môi trường)
┌───────────────────────────┐
│ PID 1 = app               │
│  └── các child của app    │
└───────────────────────────┘

init: true
┌───────────────────────────┐
│ PID 1 = docker-init/Tini  │
│  └── PID 2 = app          │
│      └── các child       │
└───────────────────────────┘
```

**Lưu ý:** PID ứng dụng có thể không đúng `2` nếu runtime/entrypoint tạo thêm tiến trình, nên đó là sơ đồ minh họa. Điều cần kiểm tra là **PID 1 là init** và chương trình ứng dụng là child của init, chứ không phải một con số PID cụ thể.

### 3.2. Dùng `init: true` thay vì tự sửa image

Để dùng init mặc định do Docker Engine cung cấp, bạn **không cần** thêm `RUN apk add tini` vào Dockerfile, không cần sửa `ENTRYPOINT` và không cần thêm service Compose tên `init`:

```yaml
name: example-stack

services:
  api:
    image: example/api:1.2.3
    init: true
    stop_grace_period: 20s
```

Nếu ứng dụng được đóng gói tốt và runtime hỗ trợ `init: true`, đây là cách thử **ít xâm lấn**. Image `example/api:1.2.3` chỉ là placeholder.

Ngược lại, nếu image **đã** có một init/supervisor làm entrypoint, bật thêm `init: true` có thể dẫn đến **hai lớp wrapper**. Không chắc điều đó luôn sai, nhưng cần xác định lý do thật sự, tuyến chuyển tiếp tín hiệu và process tree; tránh chèn init lặp không cần thiết.

### 3.3. Init không làm được những gì?

| Quan niệm sai | Thực tế |
| --- | --- |
| “Init sẽ gửi SIGTERM cho mọi process con/cháu theo thứ tự đúng.” | Init Docker thông thường **chuyển tiếp tín hiệu đến tiến trình ứng dụng trực tiếp**; nếu app hoặc shell không quản lý con, các cháu không chắc được dừng nhẹ nhàng. |
| “Init sẽ đợi tất cả HTTP request/queue job chạy xong.” | Ứng dụng phải tự ngừng nhận việc mới, đợi job đang chạy, commit/rollback, flush và exit. |
| “Init sẽ tự sửa deadlock, DB connection mất hoặc app unhealthy.” | Cần logic ứng dụng, healthchecks và giám sát riêng. |
| “Init tự restart container sau crash.” | Restart policy như `restart: on-failure` hoặc `unless-stopped` là cơ chế khác. |
| “Init thay thế connection pool, thread management và `waitpid`.” | App vẫn phải quản lý **child trực tiếp**, threads, pool và dừng dịch vụ. |
| “Bật init làm container có thêm đặc quyền.” | `init: true` tự nó không phải `privileged: true`, không cấp quyền root hoặc mount Docker socket. |

Một số init như Tini có tùy chọn gửi signal tới **process group**, nhưng việc bật `init: true` trong Compose **không đồng nghĩa** đã bật mọi tùy chọn đó. Đừng dựa vào tác dụng chuyển tiếp toàn cây nếu không kiểm tra phiên bản/runtime và mô hình process thực tế.

Nguồn: [Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/), [Docker container run --init](https://docs.docker.com/reference/cli/docker/container/run/) và [Tini project](https://github.com/krallin/tini).

## 4. Dòng tín hiệu khi dừng container

Với service có `init: true` và ứng dụng nhận SIGTERM:

```text
Người vận hành:
docker compose stop worker
          |
          v
Docker Engine gửi tín hiệu dừng tới PID 1
          |
          v
PID 1 (init) chuyển tiếp tín hiệu đến app trực tiếp
          |
          v
Ứng dụng nhận tín hiệu:
- ngừng nhận request hoặc job mới
- báo cho các child/worker dừng
- chờ tiến trình con exit / wait()
- hoàn tất hoặc rollback công việc đang xử lý
- flush logs / dữ liệu cần thiết
- đóng connection, giải phóng resource
          |
          v
Ứng dụng exit -> init reap -> container stopped
```

Nếu ứng dụng không thoát trong thời gian cho phép, Docker sẽ **cưỡng bức kết thúc** tiến trình/container bằng `SIGKILL` sau khoảng grace.

### 4.1. `stop_signal` và `stop_grace_period`

Ví dụ:

```yaml
services:
  worker:
    image: example/worker:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

- `stop_signal` chỉ định tín hiệu dừng, thường là `SIGTERM` nếu không ghi đè; image có thể khai báo `STOPSIGNAL` riêng.
- `stop_grace_period` quy định thời gian Compose/Docker chờ ứng dụng dừng trước khi buộc dừng. Compose Specification nêu mặc định thường **10 giây**.
- `SIGKILL` **không thể được ứng dụng bắt để cleanup**, nên khi hết grace bạn có nguy cơ mất công việc đang xử lý dở hoặc bỏ qua bước flush.
- Tăng grace không tự giúp ích nếu app **không xử lý SIGTERM** hoặc đang deadlock.
- Grace cần được chọn theo workload: web server có request dài, worker có job đang chạy, database cần thời gian checkpoint/flush có nhu cầu khác nhau.

**Không dùng `stop_signal: SIGKILL` để “dừng nhanh cho ổn”** với dịch vụ ghi dữ liệu quan trọng, trừ khi đang thực hiện một thao tác cứu hộ có đánh giá hậu quả.

### 4.2. Phân biệt `stop`, `down`, `restart` và `kill`

| Lệnh | Mục đích | Ý nghĩa với init/graceful shutdown |
| --- | --- | --- |
| `docker compose stop worker` | Yêu cầu dừng container, giữ cấu trúc để có thể start lại. | Gửi stop signal, chờ grace, có thể cưỡng bức nếu quá hạn. |
| `docker compose down` | Dừng rồi xóa containers/network của project. | Vẫn cần app dừng an toàn; mặc định không xóa named volumes. |
| `docker compose restart worker` | Dừng rồi chạy lại container hiện có. | Ứng dụng vẫn cần xử lý giai đoạn dừng; không phải cơ chế áp dụng mọi thay đổi Compose YAML. |
| `docker compose up -d --force-recreate worker` | Tái tạo container theo cấu hình. | Cần dừng container cũ đúng cách trước khi tạo container mới. |
| `docker compose kill worker` | Gửi `SIGKILL` mặc định (có thể tùy chọn signal). | **Không** cho tiến trình chạy cleanup với `SIGKILL`; tránh dùng để thử graceful shutdown. |

Khi kiểm thử dừng an toàn, dùng **`stop`** hoặc **`down`**, không dùng `kill` mặc định rồi kết luận ứng dụng không xử lý SIGTERM.

### 4.3. Có init vẫn phải viết handler cho SIGTERM

Ứng dụng nên tự xử lý:

- Không nhận job mới sau khi bắt đầu shutdown.
- Đợi worker con hoặc async task đang chạy trong một **deadline có giới hạn**.
- Hoàn tất/rollback transaction đúng nghiệp vụ, lưu checkpoint nếu cần.
- Đóng server socket, message consumer, DB pool và file handles.
- Ghi log trạng thái **không chứa secret**.
- Trả exit code phù hợp để hệ thống phân biệt kết thúc thành công và lỗi.

Init không biết một message đã được ack chưa, transaction đã commit chưa, hoặc file trong named volume đã flush xong chưa. Đây là trách nhiệm của ứng dụng/broker/database.

## 5. `ENTRYPOINT`, `CMD` và shell wrapper: tránh chặn tín hiệu

### 5.1. Ưu tiên exec form trong Dockerfile

Cách khai báo tiến trình chính rõ ràng:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

Với **exec form**, chương trình Python được Docker chạy trực tiếp, không phải shell tự động làm PID 1 phía trước. Nếu bật `init: true`, init đứng trước Python; nếu không bật, Python có thể làm PID 1.

Đối chiếu shell form:

```dockerfile
# Dễ tạo lớp shell đứng trước ứng dụng:
ENTRYPOINT python -u /app/app.py
```

Shell form thường chạy qua `/bin/sh -c`. Shell này có thể **không chuyển tiếp tín hiệu** hoặc có hành vi xử lý child khác người viết mong muốn.

### 5.2. Cần shell thì dùng `exec` khi phù hợp

Ví dụ shell entrypoint:

```sh
#!/bin/sh
set -eu

# Chuẩn bị dữ liệu/biến không nhạy cảm.
echo "starting worker"

# Thay chính shell bằng app; không giữ shell là cha không cần thiết.
exec python -u /app/app.py
```

`exec` làm shell **biến mất và được thay bởi ứng dụng trong cùng PID**, giảm một lớp trung gian không quản lý tín hiệu.

Nếu script thực sự cần giữ vai trò parent để quản lý **nhiều worker**, không thể chỉ `exec` một child rồi mong shell quản lý các child khác. Trường hợp đó cần script/supervisor xử lý `trap`, `wait` và dừng toàn bộ các child theo đúng thứ tự.

### 5.3. Compose `command` không giống hoàn toàn shell form của Dockerfile

Cú pháp Compose ưu tiên dùng dạng danh sách:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["python", "-u", "/app/app.py"]
```

Nếu cần pipe, biến shell hoặc lệnh điều kiện, hãy gọi shell **tường minh** và cân nhắc `exec`:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["/bin/sh", "-c", "exec python -u /app/app.py"]
```

Compose `command` chuỗi **không tự áp dụng ngữ cảnh shell của Dockerfile `CMD`** như một số người vẫn tưởng. Nếu chuỗi cần cú pháp shell (ví dụ `&&`, pipe, `$VARIABLE`), hãy chỉ rõ `/bin/sh -c`, rồi quyết định shell có nên `exec` app hay thực sự làm supervisor.

### 5.4. Ví dụ xấu: shell giữ child nhưng không forward

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["/bin/sh", "-c", "python -u /app/app.py & wait"]
```

Đây **không phải** mẫu shutdown nên dùng. Init chỉ chuyển tiếp tín hiệu tới **shell trực tiếp**; nếu shell không trap/forward tới Python hoặc không dừng đúng child, Python có thể không kịp cleanup. Có `init: true` **không tự sửa** vấn đề process tree này.

Để chạy một chương trình duy nhất, dùng `exec python ...`. Để chạy nhiều tiến trình có quan hệ vòng đời phức tạp, sử dụng **supervisor phù hợp** hoặc tách chúng thành **nhiều Compose services**.

## 6. Khi nào nên bật init, khi nào không cần?

| Tình huống | Có nên cân nhắc `init: true`? | Lý do |
| --- | --- | --- |
| Ứng dụng spawn child/grandchild hoặc dùng thư viện có thể fork subprocess | **Có** | PID 1 tối giản giúp reap các orphan được nhận nuôi và forward signal tới tiến trình chính. |
| Node.js `child_process`/Python multiprocessing hoặc worker pool có child lifecycle phức tạp | **Có**, kèm xử lý app | Giảm rủi ro zombie mồ côi, nhưng app vẫn phải join/wait child trực tiếp. |
| Shell entrypoint khó loại bỏ nhưng đã forward signal đúng | **Có thể** | Init hữu ích ở lớp PID 1; vẫn phải kiểm tra shell/script. |
| Một process đơn giản, có SIGTERM handler đúng và không tạo child | **Không bắt buộc** | Không cần thêm wrapper nếu không có vấn đề signal/reap. |
| Image đã dùng Tini/dumb-init/supervisor đúng cấu hình | **Xem xét trước** | Có thể trùng vai trò, làm process tree và exit status khó theo dõi. |
| Cần quản lý nhiều daemon trong một container | **Init tối giản chưa đủ** | Cần supervisor có chính sách restart/ordering, hoặc tách thành nhiều services. |
| Muốn tự restart khi app crash | **Không giải quyết bằng init** | Dùng restart policy/orchestrator và xử lý lỗi ứng dụng. |
| Muốn DB/cache luôn sẵn sàng | **Không giải quyết bằng init** | Dùng healthcheck, retry/reconnect và thiết kế dependency phù hợp. |

**Thiết kế Compose thông thường:** mỗi service chạy một ứng dụng chính, ứng dụng có thể tạo child/worker của chính mình. Không bắt buộc “một process duy nhất trong mỗi container”; điều quan trọng là **một trách nhiệm vận hành rõ ràng và một vòng đời được quản lý**.

Docker Docs cũng khuyến nghị tách những chức năng độc lập thành các container/service riêng, trong khi cho phép một tiến trình chính fork các worker khi đó là kiến trúc tự nhiên của ứng dụng.

## 7. Bài thực hành: so sánh PID 1 và việc reap zombie

Bài lab dùng cùng một Python script ở hai service Compose. Script tạo một số **tiến trình cháu tồn tại rất ngắn**, cố ý cho chúng trở thành orphan; sau đó tiếp tục sống để ta quan sát. Nó **đã wait các child trực tiếp**, nên khác biệt còn lại nằm ở việc ai sẽ reap **grandchildren orphaned**.

> **Giới hạn lab:** ví dụ dùng `os.fork()` và `/proc` của **Linux**, vì thế cần Docker Engine/Desktop chạy Linux containers. Không áp dụng nguyên xi cho Windows containers. Các child chỉ sinh trong container test, số lượng giới hạn, không tạo tác vụ nền trên host.

### 7.1. Tại sao lab không dùng một worker chạy mãi?

Để quan sát zombie, tiến trình phải **đã kết thúc nhưng chưa được wait**. Nếu một worker còn chạy, nó không phải zombie; việc thấy nhiều child còn hoạt động không chứng minh init thiếu hoặc thừa.

Lab tạo **6 grandchildren**, mỗi grandchild ngủ rất ngắn rồi thoát. Child trung gian thoát sớm, parent ứng dụng gọi `waitpid` cho child trung gian. Grandchildren được PID 1 (hoặc subreaper) nhận nuôi. Trong container **không có init**, ứng dụng PID 1 cố ý **không wait các grandchildren được nhận nuôi**, nên có thể quan sát zombie. Trong container có `init: true`, init PID 1 sẽ reap chúng.

**Mục đích chỉ là giáo dục.** Đừng triển khai code cố ý tạo orphan/zombie vào image production.

### 7.2. Chuẩn bị cấu trúc

```text
compose-init-lab/
├── compose.yaml
└── demo.py
```

Điều kiện:

- Docker Compose plugin và Linux Docker Engine/Desktop đang hoạt động.
- Có thể tải image `python:3.13-alpine`.
- Lab chạy trên Docker context có quyền thử nghiệm.
- Không có database, secret hoặc named volume cần giữ; chỉ mount file Python từ host ở chế độ read-only.

### 7.3. File `compose.yaml`

```yaml
name: compose-init-lab

services:
  no_init:
    image: python:3.13-alpine
    init: false
    command: ["python", "-u", "/app/demo.py"]
    stop_signal: SIGTERM
    stop_grace_period: 8s
    volumes:
      - type: bind
        source: ./demo.py
        target: /app/demo.py
        read_only: true
        bind:
          create_host_path: false

  with_init:
    image: python:3.13-alpine
    init: true
    command: ["python", "-u", "/app/demo.py"]
    stop_signal: SIGTERM
    stop_grace_period: 8s
    volumes:
      - type: bind
        source: ./demo.py
        target: /app/demo.py
        read_only: true
        bind:
          create_host_path: false
```

Hai service giống nhau ở image, script và stop policy; khác **duy nhất hành vi `init`**. `read_only: true` đảm bảo container không sửa file Python trong repo; `create_host_path: false` giúp phát hiện source file chưa được tạo trước khi `up`.

Không cần `ports` vì không có HTTP server hoặc dependency mạng. Cả hai chạy trong cùng project Compose nhưng **không giao tiếp với nhau**.

### 7.4. File `demo.py`

```python
import os
import signal
import time

stopping = False


def on_stop(signum, frame):
    global stopping
    stopping = True
    print(f"STOP_SIGNAL received={signum}, app_pid={os.getpid()}", flush=True)


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)


def spawn_orphaned_grandchild():
    # 1. Ứng dụng tạo một child trực tiếp.
    child_pid = os.fork()

    if child_pid == 0:
        # 2. Child tạo grandchild, rồi tự thoát.
        grandchild_pid = os.fork()

        if grandchild_pid == 0:
            # 3. Grandchild tồn tại ngắn, rồi thoát.
            time.sleep(0.15)
            os._exit(0)

        os._exit(0)

    # 4. Parent ứng dụng reap child trực tiếp cho đúng.
    os.waitpid(child_pid, 0)
    # 5. Grandchild orphaned được PID 1/subreaper nhận nuôi.
    #    Ứng dụng cố ý không gọi wait(-1) cho grandchild này.


print(f"APP_STARTED pid={os.getpid()} ppid={os.getppid()}", flush=True)

for index in range(6):
    if stopping:
        break
    spawn_orphaned_grandchild()
    print(f"SPAWNED orphaned grandchild batch={index + 1}", flush=True)
    time.sleep(0.5)

print("SPAWN_PHASE_DONE; waiting for stop signal", flush=True)

while not stopping:
    time.sleep(0.2)

print("APP_SHUTDOWN_COMPLETE", flush=True)
```

**Điểm cần hiểu trong code:**

1. `os.fork()` là cơ chế Linux/POSIX, không áp dụng cho Windows containers.
2. Cha ứng dụng gọi `os.waitpid(child_pid, 0)` để thu hồi **child trực tiếp**, tránh hiểu nhầm rằng init phải làm hộ cha mọi việc.
3. Grandchild được tạo trong child rồi child thoát sớm; grandchild sống thêm ngắn trước khi thoát và có thể được PID 1 nhận nuôi.
4. Trong **`no_init`**, Python là PID 1; script không có logic reap grandchild được nhận nuôi, nên có thể để lại zombie.
5. Trong **`with_init`**, tiny init là PID 1 và reaps các orphan đã thoát; Python là tiến trình con của init.
6. `signal.signal(SIGTERM, ...)` giúp app tự xử lý tín hiệu dừng, nên **cả hai** service dự kiến đều có thể shutdown sạch khi nhận SIGTERM. Lab cho thấy `init` không phải điều kiện duy nhất để bắt SIGTERM.
7. Vòng lặp sinh orphan dừng ở số lượng nhỏ rồi chờ; đây không phải chương trình tải cao hoặc bài stress test PID exhaustion.

### 7.5. Bước 1 — Kiểm tra cấu hình

Đứng trong thư mục `compose-init-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config
```

Kỳ vọng:

- Mô hình có `no_init` và `with_init`.
- `no_init` có `init: false`; `with_init` có `init: true`.
- Cả hai đều có `stop_grace_period: 8s` và bind file `demo.py`.

**Lưu ý:** `docker compose config` kiểm tra cấu hình tĩnh, không kiểm tra script Python đã chạy đúng hoặc zombie được reap. Nếu source `demo.py` chưa có, `config --quiet` vẫn có thể qua validation, nhưng khi tạo container sẽ gặp lỗi mount.

### 7.6. Bước 2 — Chạy hai service

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 no_init
docker compose logs --tail=30 with_init
```

Kỳ vọng cả hai service ở trạng thái running. Trong log có:

```text
APP_STARTED pid=...
SPAWNED orphaned grandchild batch=1
...
SPAWNED orphaned grandchild batch=6
SPAWN_PHASE_DONE; waiting for stop signal
```

Cả hai tạo cùng số lượng grandchild. Chờ đến khi thấy `SPAWN_PHASE_DONE` trước khi quan sát process tree; không cần đoán một thời gian ngủ cố định.

### 7.7. Bước 3 — Quan sát PID 1

Từ terminal host:

```bash
docker compose exec no_init cat /proc/1/comm
docker compose exec with_init cat /proc/1/comm
```

Thông thường:

- `no_init`: tên tiến trình Python.
- `with_init`: tên init nhỏ do Docker Engine dùng, thường chứa `docker-init` hoặc `tini` tùy backend.

Có thể kiểm tra bằng công cụ process:

```bash
docker compose exec no_init ps -o pid,ppid,stat,args
docker compose exec with_init ps -o pid,ppid,stat,args
```

BusyBox `ps` trên Alpine có thể có bộ tùy chọn khác `procps`. Nếu `ps -o ...` trên một image cụ thể không hỗ trợ cột `stat`/`args`, dùng `docker top <container-id>` trên host hoặc một image debug thích hợp; đừng kết luận thiếu process chỉ vì công cụ `ps` không hỗ trợ cờ.

**Tiêu chí:** một service có PID 1 là Python, service còn lại có PID 1 là init và Python là child. Đây là bằng chứng **kiến trúc tiến trình**, không chỉ là dòng YAML.

### 7.8. Bước 4 — Tìm zombie sau khi grandchildren đã thoát

Lệnh ở bước trước có thể hiển thị nhiều dòng `Z` hoặc `<defunct>` trong `no_init`, nhưng ít hoặc không còn trong `with_init`.

Để quan sát **không phụ thuộc định dạng output của BusyBox `ps`**, dùng Python đọc `/proc` và **chỉ in PID/trạng thái**, không đụng dữ liệu ứng dụng:

```bash
docker compose exec no_init python -c 'from pathlib import Path; xs=[]; [(xs.append((p.parent.name, p.read_text().split(") ",1)[1].split()[0]))) for p in Path("/proc").glob("[0-9]*/stat") if p.is_file()]; print("zombie-pids:", [pid for pid,state in xs if state=="Z"])'

docker compose exec with_init python -c 'from pathlib import Path; xs=[]; [(xs.append((p.parent.name, p.read_text().split(") ",1)[1].split()[0]))) for p in Path("/proc").glob("[0-9]*/stat") if p.is_file()]; print("zombie-pids:", [pid for pid,state in xs if state=="Z"])'
```

Đây là một dòng Python minh họa cho **Linux `/proc/<pid>/stat`**, không nên dùng nó như tool giám sát production; tiến trình có thể biến mất trong khi đọc `/proc` làm phép thử báo lỗi race condition. Nếu gặp lỗi do tiến trình biến mất, chạy lại `ps` hoặc thử script ngắn riêng, không dùng sự cố này để suy luận init hỏng.

**Kỳ vọng mang tính chất kiểm chứng, không phải một số cố định tuyệt đối:**

- `no_init`: xuất hiện một số PID zombie được nhận nuôi bởi app PID 1.
- `with_init`: init thu hồi orphan đã thoát, nên ít hoặc không còn các zombie do lab tạo.

Nếu bạn không thấy khác biệt, cần kiểm tra script đã chạy đủ 6 batch, process tree thực tế, runtime backend và việc tiến trình con có thực sự mồ côi trong môi trường đó hay không. Đừng khẳng định chỉ dựa vào một snapshot `ps` mà mọi ứng dụng thực tế sẽ có hoặc không có zombie.

### 7.9. Bước 5 — Thử graceful shutdown

Trước khi stop, xác nhận log có `SPAWN_PHASE_DONE`. Chạy:

```bash
docker compose stop with_init
docker compose logs --tail=20 with_init

docker compose stop no_init
docker compose logs --tail=20 no_init

docker compose ps -a
```

Kỳ vọng cả hai log có:

```text
STOP_SIGNAL received=15, app_pid=...
APP_SHUTDOWN_COMPLETE
```

Lý do **cả hai** có thể dừng an toàn là Python đã **đăng ký SIGTERM handler**. Với `with_init`, init chuyển tiếp signal; với `no_init`, app PID 1 tự nhận và xử lý. Điều này minh họa đúng giới hạn: init giúp nhiệm vụ PID 1 và orphan reaping, còn **logic graceful shutdown thuộc ứng dụng**.

Nếu không thấy log, kiểm tra process tree và xem Docker có phải dùng `SIGKILL` sau grace hay không. Không tự kết luận `init: true` sẽ tự hoàn tất mọi child cleanup.

### 7.10. Dọn lab

```bash
docker compose down
```

Lab không tạo named volume hay secret, vì vậy `down` dọn containers/network mà không liên quan dữ liệu bền vững. Không dùng `down -v` như thói quen khi chuyển sang stack có PostgreSQL/Redis thật.

## 8. Giới hạn nâng cao: init không phải process supervisor

Một init nhỏ thường cung cấp **signal forwarding + child reaping**; process supervisor đầy đủ có thể thêm:

- Khởi động/giám sát nhiều dịch vụ nền khác nhau.
- Restart riêng từng worker, quản lý thứ tự start/stop.
- Xây dựng dependency graph hoặc policy nếu một child chết.
- Thu thập exit status của mọi child và trả trạng thái theo quy tắc ứng dụng.
- Tích hợp log hoặc health management cho nhiều daemon.

Tuy nhiên, trong Compose, hướng đơn giản và rõ ràng hơn thường là **tách chức năng độc lập thành các service**:

```yaml
services:
  api:
    image: example/api:1.0
    init: true

  worker:
    image: example/worker:1.0
    init: true

  db:
    image: postgres:16-alpine
```

Ba image trên chỉ là mô hình khái quát, chưa đủ dữ liệu để chạy. Mỗi service có lifecycle riêng, Compose có thể quản lý restart/log/health/volume theo từng chức năng. Worker process nội bộ do một ứng dụng tạo ra vẫn có thể nằm trong một service, miễn ứng dụng **biết stop/join/wait worker**.

### 8.1. Trường hợp cần Supervisor, s6, dumb-init hoặc Tini trong image

Nếu phải chạy nhiều process trong một container, cân nhắc:

1. Một chương trình supervisor có khả năng quản lý **từng process** theo yêu cầu.
2. Một entrypoint script viết đúng `trap`, `kill` và `wait` cho các child của nó.
3. Một lightweight init làm PID 1 để reap orphan và forward signal.

Không nhầm **bộ ba trách nhiệm** này là một. Dùng Tini đơn lẻ không tự cấp restart policy độc lập cho mọi worker. Nếu bạn tùy biến Tini với option process-group signaling, cần đọc tài liệu của version được sử dụng; `init: true` của Docker Engine không cho phép giả định tùy chọn đó đã được bật.

### 8.2. Một init chỉ chuyển tiếp tín hiệu cho immediate child

Tini mặc định forward signal tới **immediate child**, không tự broadcast tới tất cả descendants. Ví dụ process tree:

```text
PID 1: init
└── PID 2: /bin/sh
    └── PID 7: app
        └── PID 12: background worker
```

Khi Docker gửi SIGTERM tới init:

- Init forward tới `/bin/sh`.
- Shell phải được thiết kế để forward cho `app`, hoặc dùng `exec` để tránh lớp shell.
- `app` phải xử lý `SIGTERM` và báo cho `background worker` thoát rồi chờ nó.
- Nếu app/worker không thoát trước grace, Docker có thể buộc dừng.

Đây là lý do **kiểm tra process tree** quan trọng hơn việc chỉ hỏi YAML có `init: true` hay không.

Nguồn: [Tini README — process group signaling](https://github.com/krallin/tini/blob/master/README.md) và [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/).

## 9. Ứng dụng thực tế: worker queue, web server và dữ liệu bền vững

### 9.1. Worker xử lý message

Một worker nhận message từ broker thường có các bước dừng:

1. Nhận SIGTERM.
2. Đánh dấu trạng thái “đang dừng”, ngừng lấy message mới.
3. Cho các handler đang chạy có cơ hội kết thúc hoặc checkpoint.
4. Ack message **chỉ khi** điểm xử lý bền vững đạt yêu cầu; nếu chưa hoàn tất, áp dụng cơ chế retry/redelivery theo broker.
5. Đóng consumer channel/connection và chờ child workers kết thúc.
6. Exit trước grace hoặc ghi trạng thái không hoàn tất có kiểm soát.

`init: true` không biết message nào đã ack và không tự ngăn việc xử lý trùng. Cần idempotency/deduplication nếu broker cho phép redelivery theo kiểu at-least-once.

### 9.2. Web server có nhiều worker

Một HTTP server có process master và nhiều worker có thể **đã quản lý tốt signal và waitpid**. Trước khi thêm init, kiểm tra tài liệu process model của server (ví dụ gunicorn/nginx) và image entrypoint. Bật init có thể vẫn hữu ích, nhưng không phải cứ nhìn thấy nhiều process là cần một init khác.

Quy trình dừng web server nên:

- Ngừng nhận kết nối/request mới ở thời điểm phù hợp.
- Chờ request đang xử lý tới một giới hạn.
- Đóng HTTP listeners và database connections.
- Ghi flush log/metric thiết yếu.
- Thoát với exit code rõ ràng trước `stop_grace_period`.

### 9.3. Database và named volumes

PostgreSQL/Redis dùng named volume để giữ dữ liệu qua `up`/recreate. Tuy nhiên:

- Việc Docker giữ named volume **không thay thế** cơ chế commit/checkpoint/fsync của database.
- Nếu process bị SIGKILL, ứng dụng có thể phải recovery dựa vào WAL/AOF khi khởi động lại.
- Một grace period phù hợp giúp database dừng có kiểm soát, nhưng phải dựa trên tài liệu và tải thực tế.
- Không dùng `docker compose down -v` để thử graceful shutdown, vì nó có thể **xóa named volume** và dữ liệu.
- Secrets cấp cho database qua `/run/secrets/...` và logging không được in credential khi shutdown.

Mục tiêu của init và graceful stop là **giảm rủi ro dừng đột ngột**, không thể bảo đảm “không bao giờ mất dữ liệu” chỉ bằng một dòng YAML.

## 10. Chẩn đoán khi container dừng chậm hoặc có zombie

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `docker compose stop` thường mất gần đúng grace rồi force kill | Ứng dụng không xử lý stop signal, shell wrapper không forward hoặc tác vụ đang treo. | Xem `docker compose logs`, process tree, `stop_signal`, handler và timeout. |
| Process `python`/`node` là PID 1 dù mong có init | Service chưa có `init: true` hoặc Compose không dùng đúng file/project. | `docker compose config` và `docker compose exec <service> cat /proc/1/comm`. |
| PID 1 là init nhưng app không nhận SIGTERM | Immediate child là shell không forward; app bị treo; signal được chọn khác với handler. | Xem `ps`, chỉnh shell `exec`/traps, test handler ứng dụng. |
| Nhiều `<defunct>` trong `ps` | Cha không wait child, hoặc PID 1 không reap orphan. | Xác định PPID của zombie, sửa quản lý child trực tiếp; cân nhắc init cho orphan. |
| Bật `init: true` nhưng zombie con của app vẫn còn | App còn sống là **cha trực tiếp** của zombie, nên init không thể reap thay. | App phải gọi `wait()`/`waitpid()` hay join child; thêm SIGCHLD handling nếu phù hợp. |
| Tất cả child đều là process `S`/`R`, không có `Z` | Chúng vẫn đang sống, không phải zombie. | Kiểm tra app stop/forward và child shutdown thay vì chỉ thêm init. |
| Container restart sau crash dù có init | Chính sách `restart` hoặc orchestrator tác động. | Xem `docker inspect`, restart policy/exit code và lỗi của app. |
| Init đang chạy nhưng container vẫn unhealthy | Healthcheck/app/dependency có vấn đề. | `docker compose ps`, logs và kết nối DB/Redis/API; init không chữa health. |
| Có SIGTERM trong log nhưng mất message chưa ack | Grace quá ngắn, handler chưa drain job hoặc broker có re-delivery. | Thay shutdown handler, timeout và ack/idempotency policy. |
| Container stop ngay không có cleanup | Process không có handler, exit do signal hoặc image có stop signal riêng. | Kiểm tra Dockerfile `STOPSIGNAL` và handler; nếu cần đổi `stop_signal`. |
| Shell script chạy app bằng `& wait` | Shell có thể giữ vai trò parent mà không forward signal. | Chuyển sang `exec` nếu một app; nếu nhiều child, dùng trap/wait supervisor phù hợp. |
| Không thấy zombie trong lab | Tiến trình con đã được reap, công cụ không hỗ trợ cột trạng thái hoặc chưa chạy đủ vòng fork. | Kiểm tra PPID/PID, logs, dùng `/proc` và runtime Linux phù hợp. |
| Lỗi permission khi đọc `/proc` | Image/security profile/host khác so với Linux Engine thông thường. | Dùng `docker top` hoặc công cụ được cho phép, không tự bật `privileged`. |
| Sau `down`/`up` dữ liệu database trống | Có thể mount sai volume/project name/context hoặc đã dùng `down -v`. | Kiểm tra named volume và dữ liệu ứng dụng riêng; init không quyết định data path. |

### 10.1. Chẩn đoán theo thứ tự

1. Chọn **đúng Docker context, Compose project và file `-f`** để tránh quan sát nhầm container.
2. Xem `docker compose config` có `init: true` và stop policy mong muốn.
3. Xem **PID 1** và child tree (`/proc/1/comm`, `ps`, `docker top`).
4. Kiểm tra **signal delivery**: handler ứng dụng có ghi log nhận SIGTERM không?
5. Kiểm tra **child cleanup**: app có gửi signal và wait con trực tiếp trước khi exit không?
6. Kiểm tra **zombie**: xác định PID/PPID và người cha phải reap, không nhầm với process ngủ.
7. Kiểm tra **timeout/grace**: dừng có hoàn tất trước khi Engine force kill không?
8. Kiểm tra **nghiệp vụ/data**: tác vụ đang xử lý, transaction, message ack và volume còn nguyên sau khi recreate.
9. Sau khi sửa, lặp lại fault-injection trong lab/CI và ghi kết quả, không thử trực tiếp trên production.

## 11. Tổ chức CI và quy trình triển khai

### 11.1. Kiểm tra tĩnh và runtime đều cần thiết

Trong CI, chỉ chạy:

```bash
docker compose config --quiet
```

là chưa đủ để khẳng định tín hiệu tới app hoặc process được reap. Cần các bài test thật:

- Service lên healthy/running theo cấu hình.
- PID 1 đúng như dự kiến với `init: true`.
- App log nhận SIGTERM khi `stop`.
- App có cleanup thành công trong **thời gian grace được định nghĩa**.
- Các worker con không còn hoạt động trái phép sau khi service kết thúc.
- Dữ liệu/queue state đúng theo semantics ứng dụng.
- Nếu có test zombie, chỉ dùng số lượng fork hữu hạn như lab, không tạo PID exhaustion.

### 11.2. Mẫu cấu hình worker đã được cân nhắc

```yaml
services:
  worker:
    image: example/worker:2.0
    init: true
    command: ["/app/worker", "--config", "/etc/worker/config.yaml"]
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/worker", "health"]
      interval: 10s
      timeout: 3s
      retries: 3
```

**Đây là cấu hình khái niệm**: image, CLI `--config` và lệnh `health` phải thực sự được ứng dụng hỗ trợ. Ý nghĩa:

- `init: true` cho PID 1 nhỏ.
- Lệnh chính chạy theo dạng exec, không tạo lớp shell không cần thiết.
- `stop_grace_period` cần được chọn theo thời gian xử lý job/commit được thiết kế, không mặc định 45 giây phù hợp mọi hệ thống.
- `restart: unless-stopped` xử lý vòng đời process/container; không sửa bug shutdown.
- Healthcheck phản ánh chức năng do ứng dụng cung cấp; trạng thái unhealthy không tự làm Docker Compose restart container.

### 11.3. Không đặt lifecycle hook và init cùng một khái niệm

Một số phiên bản Compose mới có các tính năng liên quan **lifecycle hooks** hoặc bước chạy trước/sau service. Dù tên có chữ “init”, chúng không phải **PID 1 init** mà `init: true` cấu hình. Bài này chỉ nói về init làm PID 1 để xử lý signal/reaping, không phải migration job, init SQL hoặc dịch vụ chạy một lần trước khi app start.

Tránh viết một service tên `init` và nghĩ đó là cách bật process reaper cho container khác. Mỗi service/container có namespace/process tree của riêng nó.

## 12. Bài tập tự đánh giá

### Tình huống 1 — Zombie của child trực tiếp

Ứng dụng Python PID 2 có parent là init PID 1. Python spawn child rồi child exit; Python không bao giờ gọi `waitpid(child)`. Zombies xuất hiện với PPID của Python.

**Hỏi:** Có phải `init: true` không hoạt động?

**Đáp án:** Không. Khi Python **vẫn là cha trực tiếp** của child zombie, trách nhiệm reap thuộc Python. Init chỉ có thể reap khi child được nhận nuôi hoặc là child trực tiếp của init. Sửa ứng dụng dùng `waitpid`/`subprocess.wait`/`join` phù hợp, không kỳ vọng init thu hồi thay.

### Tình huống 2 — Init có nhưng shell chặn signal

Service có:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["/bin/sh", "-c", "python /app/worker.py & wait"]
```

Khi `stop`, app không log nhận SIGTERM.

**Đáp án:** Init forward signal tới immediate child là shell, nhưng shell chưa được thiết kế forward phù hợp tới Python. Nếu chỉ chạy một app, dùng `command: ["python", "/app/worker.py"]` hoặc `sh -c "exec python ..."`. Nếu nhiều child, script/supervisor phải xử lý signal và wait từng child.

### Tình huống 3 — Dừng bị force kill sau 10 giây

Một worker có thể cần tối đa 25 giây để hoàn tất một job. Compose không cấu hình `stop_grace_period` và worker vẫn đang xử lý khi Docker force kill.

**Đáp án:** Thiết kế worker phải nhận SIGTERM, ngừng nhận việc mới và có deadline để drain job; điều chỉnh `stop_grace_period` phù hợp (ví dụ lớn hơn 25 giây với khoảng đệm), nhưng cũng phải xử lý job không hoàn thành đúng cách. Chỉ tăng grace mà không có handler không giúp ích.

### Tình huống 4 — PID 1 là gì?

Không có init, app thường là PID 1. Có `init: true`, PID 1 thường là tiến trình init nhỏ và app là child. **Hỏi:** kiểm tra thực tế thế nào?

**Đáp án:** Xem `docker compose config`, dùng `docker compose exec <service> cat /proc/1/comm` và `ps`/`docker top` để xem process tree. Không khẳng định mọi image dùng đúng một tên executable init.

### Tình huống 5 — Dữ liệu PostgreSQL có an toàn vì đã bật init?

Một PostgreSQL service có `init: true` nhưng không gắn named volume đúng data path, rồi bị recreate.

**Đáp án:** Init không giải quyết persistence. Dữ liệu bền vững cần named volume/bind storage phù hợp với image và quy trình backup; init chỉ xử lý signal/reaping. Không dùng `down -v` khi cần giữ dữ liệu.

### Tình huống 6 — App fork nhiều worker nhưng hoạt động tốt

Một server đã có master process, tự xử lý SIGTERM và thu hồi child đúng, không có zombie; shutdown hoàn tất trong thời hạn.

**Đáp án:** Không bắt buộc bật `init: true` chỉ vì có nhiều process. Có thể vẫn bật như một lớp bảo vệ tối giản, nhưng cần xác minh process tree và lợi ích cụ thể; tránh thêm wrapper mà không có nhu cầu.

### Tình huống 7 — Zombie khác lỗi kết nối

API còn sống và không có zombie nhưng vẫn trả 503 vì Redis không truy cập được.

**Đáp án:** Đây là lỗi dependency/runtime networking hoặc ứng dụng, không phải vấn đề init. Dùng retry/reconnect, timeout, healthcheck và cơ chế degrade phù hợp. Bật init không tự phục hồi Redis.

### Checklist hoàn thành

- Tôi phân biệt được **child đang chạy**, **orphan** và **zombie**, biết ai chịu trách nhiệm `wait()`.
- Tôi hiểu `init: true` chèn PID 1 nhỏ để **forward signal và reap orphan**, không phải một process supervisor toàn diện.
- Tôi dùng exec-form `ENTRYPOINT`/`CMD` và `exec` trong shell wrapper khi thích hợp.
- Tôi biết init mặc định thường chỉ gửi signal tới **immediate child**, nên app/script vẫn phải forward và dừng worker của nó.
- Tôi cấu hình `stop_signal` và `stop_grace_period` theo thời gian shutdown có thể kiểm chứng.
- Tôi biết `restart`/`healthcheck`/`depends_on` giải quyết vấn đề khác, không thay thế graceful shutdown.
- Tôi có thể chạy lab so sánh `no_init` và `with_init`, đọc `/proc`/`ps`, quan sát zombie và thử SIGTERM.
- Tôi kiểm tra tiến trình dừng an toàn cùng với database volumes, message acknowledgment và secrets, không chỉ nhìn container stopped.
- Tôi không chạy các lệnh force kill hoặc dọn volume thật khi chỉ muốn kiểm tra init.

## Tài liệu tham khảo

- [Docker Docs — Compose container specification: init, stop_signal, stop_grace_period](https://docs.docker.com/reference/compose-file/container-spec/) — khai báo `init: true`, stop signal và thời gian chờ dừng.
- [Docker Docs — docker container run: Specify an init process](https://docs.docker.com/reference/cli/docker/container/run/) — cơ chế `--init` và `docker-init` dựa trên Tini.
- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/) — tiến trình chính, các worker và khuyến nghị dùng init khi cần reap child.
- [Docker Docs — Compose FAQ: Why does stop take 10 seconds?](https://docs.docker.com/compose/support-and-feedback/faq/) — exec-form, SIGTERM và nguyên nhân stop chậm.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `ENTRYPOINT`/`CMD` dạng exec và shell, `STOPSIGNAL`.
- [Docker Docs — Docker Compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/) và [down](https://docs.docker.com/reference/cli/docker/compose/down/) — các thao tác dừng/dọn container.
- [Docker Docs — Container restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/) — khác biệt giữa restart container và child reaping.
- [Tini — README](https://github.com/krallin/tini) — reaping orphan/zombie, signal forwarding, process group và giới hạn của init tối giản.
