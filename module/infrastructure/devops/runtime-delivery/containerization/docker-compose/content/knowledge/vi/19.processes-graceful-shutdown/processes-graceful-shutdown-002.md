# Phối hợp entrypoint, command và ứng dụng để chuyển tiếp tín hiệu đúng trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Tiến trình và dừng an toàn  
> **Bài học:** Phối hợp entrypoint, command và ứng dụng để chuyển tiếp tín hiệu đúng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `ENTRYPOINT` và `CMD` trong Dockerfile, `entrypoint` và `command` trong Docker Compose, cùng mối quan hệ giữa chúng khi tạo tiến trình.
2. Phân biệt **exec form**, **shell wrapper** và trường hợp bắt buộc dùng shell; biết vì sao `exec "$@"` quan trọng khi viết entrypoint script.
3. Vẽ đúng cây tiến trình trong container và xác định **PID 1 nhận tín hiệu từ Docker** là ứng dụng, shell hay một init process.
4. Mô tả chuỗi `docker compose stop`: gửi stop signal, chờ trong grace period, rồi có thể buộc kết thúc bằng `SIGKILL`.
5. Thiết kế ứng dụng **ngừng nhận việc mới, hoàn thành việc đang xử lý, đóng kết nối và thoát đúng hạn** sau `SIGTERM`/`SIGINT`.
6. Phân biệt việc `init: true` hỗ trợ chuyển tiếp tín hiệu và thu hồi zombie với trách nhiệm chuyển tiếp tín hiệu của một shell wrapper tự viết.
7. Dựng stack có Python API, PostgreSQL, network, volume, secret và healthcheck để **kiểm chứng một HTTP request đang chạy được hoàn thành khi container dừng**.
8. Chẩn đoán hiện tượng chờ hết timeout, request bị cắt, container thoát mã 137, hoặc một tiến trình con bị bỏ lại; điều chỉnh `stop_signal`/`stop_grace_period` dựa trên bằng chứng thay vì tăng thời gian chờ mù quáng.

## 1. Tại sao một container nhận lệnh dừng nhưng ứng dụng không dừng an toàn?

Giả sử một API đang nhận request ghi dữ liệu, một worker đang xử lý queue message hoặc PostgreSQL đang flush WAL. Khi deploy một phiên bản mới, Compose cần dừng container cũ để cập nhật hệ thống.

Đôi khi ứng dụng không nhận được `SIGTERM`, tiếp tục làm việc cho đến hết hạn rồi bị buộc kết thúc. Hậu quả có thể là:

- HTTP request đang chạy bị ngắt; client thấy connection reset hoặc timeout.
- Worker thực hiện dở tác vụ nhưng chưa ghi acknowledgement, dẫn tới tác vụ bị xử lý lại.
- Tệp được ghi một phần hoặc quá trình xuất kết quả chưa hoàn tất.
- Database/queue còn sống nhưng phía client giữ kết nối cũ và chưa reconnect.
- Cả quá trình dừng luôn mất gần đúng `stop_grace_period` dù công việc thực tế chỉ cần vài giây.

Một nguyên nhân phổ biến không nằm ở Docker Compose mà ở **cây tiến trình**: Docker gửi tín hiệu cho tiến trình chính/PID 1, nhưng tiến trình này là shell wrapper không chuyển tiếp tín hiệu cho ứng dụng.

### Ví dụ về hai cây tiến trình

~~~text
Thiết kế tốt (exec):
PID 1  python -u /app/app.py
       └─ các luồng xử lý request trong tiến trình Python

Thiết kế có nguy cơ (wrapper không forward):
PID 1  /bin/sh /app/entrypoint.sh
       └─ PID 7  python -u /app/app.py
~~~

Trong cây thứ hai, shell có thể nhận tín hiệu mà Python **không nhận được** nếu wrapper không chuyển tiếp. `docker compose stop` không tự đảm bảo mọi tiến trình con đã hoàn thành việc đang chạy.

**Câu nhớ nhanh:** Compose cấu hình lệnh và tín hiệu; entrypoint tạo cây tiến trình; **ứng dụng quyết định có graceful shutdown thật hay không**.

## 2. Dockerfile `ENTRYPOINT` và `CMD` có nhiệm vụ khác nhau

Dockerfile có thể khai báo:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py entrypoint.sh ./
RUN chmod 0755 /app/entrypoint.sh

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
~~~

Ở đây:

- `ENTRYPOINT` xác định chương trình **được gọi đầu tiên** khi container chạy.
- `CMD` cung cấp **command hoặc các tham số mặc định** được sử dụng cùng entrypoint theo hình thức khai báo.
- Khi `entrypoint.sh` gọi `exec "$@"`, nó chạy các đối số từ `CMD`; shell **được thay thế** bằng tiến trình Python.
- `python -u` chạy Python với stdout/stderr không bị block-buffer theo cách thường mong muốn khi thu log container.

### 2.1. Bảng kết hợp image và Compose

| Cấu hình image | Cấu hình Compose | Điều được dùng khi tạo container |
| --- | --- | --- |
| `ENTRYPOINT ["/app/entrypoint.sh"]` | Không ghi `entrypoint` | Dùng entrypoint của image |
| `CMD ["python","-u","/app/app.py"]` | Không ghi `command` và không override entrypoint | Dùng CMD mặc định của image |
| Image có CMD mặc định | `command: ["python","-u","/app/other.py"]` | Compose **override CMD** thành command mới |
| Image có ENTRYPOINT | `entrypoint: ["/app/alternate.sh"]` | Compose **override ENTRYPOINT** |
| Compose đặt `entrypoint` giá trị khác `null` | Không chỉ định `command` | Không nên kỳ vọng CMD mặc định từ image vẫn tự được áp dụng; hãy chỉ định command cần chạy |
| Image có ENTRYPOINT và CMD | `entrypoint: ["/app/entrypoint.sh"]`, `command: ["python","-u","/app/app.py"]` | Hai phần được Compose cung cấp rõ, không phụ thuộc CMD bị bỏ qua |

Việc viết cả `entrypoint` và `command` trong Compose đôi khi hơi dư thừa nếu image đã khai báo giống hệt. Trong **bài lab**, cách này có ích để quan sát rõ phần nào là executable và phần nào là đối số.

### 2.2. Phân biệt `null` với rỗng

Trong Compose:

~~~yaml
services:
  app:
    image: example/app:tested
    entrypoint: null
    command: null
~~~

`null` có nghĩa là dùng mặc định tương ứng từ image. Ngược lại:

~~~yaml
services:
  app:
    image: example/app:tested
    entrypoint: []
    command: []
~~~

dùng danh sách rỗng để **xóa** giá trị mặc định tương ứng. Tương tự, chuỗi rỗng có thể biểu diễn việc override thành rỗng. Container có thể không khởi động được nếu sau khi override không còn chương trình hợp lệ để chạy.

Không sửa `entrypoint: []`/`command: []` để “tắt wrapper” nếu chưa xác định chương trình thay thế và các tham số cần thiết.

### 2.3. Xem cấu hình hiệu lực

~~~bash
docker compose config
docker compose config --quiet
~~~

`config` cho biết YAML đã được Compose chuẩn hóa và nội suy như thế nào. Nó **không xác nhận** ứng dụng đã bắt tín hiệu đúng hoặc đã drain request. Để kiểm chứng runtime, cần xem process tree, logs và thử dừng thật.

## 3. Exec form, shell form và shell do bạn tự gọi

### 3.1. Exec form trong Dockerfile

Nên ưu tiên:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
~~~

Ở đây executable Python được chạy trực tiếp; không có lớp shell không cần thiết ở trước ứng dụng.

Đối với trường hợp cần setup trước khi chạy ứng dụng:

~~~dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
~~~

Khi đó **entrypoint script phải được viết đúng**, nhất là dòng cuối `exec "$@"`.

### 3.2. Shell form trong Dockerfile

Ví dụ:

~~~dockerfile
ENTRYPOINT python -u /app/app.py
~~~

Shell form thường được thực thi qua một shell như `/bin/sh -c` theo ngữ nghĩa của Dockerfile. Khi shell trở thành PID 1, việc nhận/chuyển tín hiệu cho chương trình phía sau có thể không như mong đợi.

Đây là lý do exec form thường được ưu tiên cho các service chạy lâu dài, đặc biệt khi cần shutdown an toàn.

### 3.3. `command` dạng chuỗi trong Compose không tự ngụ ý shell như Dockerfile `CMD` shell form

Ví dụ:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/app.py"]
~~~

Dạng danh sách nói rõ executable và đối số. Nếu cần mở rộng biến bởi shell, pipeline hoặc cú pháp `&&`, hãy **gọi shell tường minh**:

~~~yaml
services:
  app:
    image: alpine:3.21
    command:
      - /bin/sh
      - -c
      - 'echo "preparing"; exec sleep 3600'
~~~

Phần `exec sleep 3600` làm shell bị thay bằng `sleep` khi hoàn tất bước setup. Nếu thiếu `exec`, tùy cách shell thực hiện lệnh mà có thể xuất hiện thêm process trung gian.

Không dựa vào giả định “shell sẽ tự tối ưu lệnh cuối thành exec” vì hành vi này không phải một hợp đồng đáng tin cậy giữa các shell/image.

### 3.4. Cẩn thận với ký tự `$` trong Compose

Compose nội suy biểu thức `${VAR}` và `$VAR` ở phía CLI nếu chúng nằm trong những trường YAML có hỗ trợ interpolation. Nếu bạn muốn **shell bên trong container** mở rộng biến, dùng `$$` để giữ lại một dấu `$`:

~~~yaml
services:
  app:
    image: alpine:3.21
    environment:
      APP_MODE: development
    command:
      - /bin/sh
      - -c
      - 'echo "APP_MODE=$$APP_MODE"; exec sleep 3600'
~~~

Sau nội suy của Compose, shell container nhận `$APP_MODE`. Điều này liên quan chính xác đến việc **ai thực hiện thay biến** và liệu có shell wrapper tồn tại ở runtime.

## 4. Viết entrypoint script để ứng dụng thay thế shell

Mẫu tốt nhất cho **một tiến trình chính**:

~~~sh
#!/bin/sh
set -eu

echo "entrypoint: validate configuration" >&2
test -n "${APP_CONFIG_READY:-ok}"

exec "$@"
~~~

Ý nghĩa:

1. `#!/bin/sh` chỉ rõ interpreter.
2. `set -e` giúp script thoát khi một lệnh lỗi theo quy tắc shell; `-u` phát hiện biến shell chưa được đặt ở những ngữ cảnh có áp dụng.
3. Các bước chuẩn bị/kiểm tra nên ngắn, có khả năng báo lỗi rõ và không in secret.
4. `exec "$@"` thay thế tiến trình shell bằng executable và danh sách đối số đã nhận, giữ đúng ranh giới argument, kể cả khi đối số có khoảng trắng.

Kết quả sau dòng `exec` là **không còn một shell PID 1 ở giữa**. Python hoặc tiến trình ứng dụng khác sẽ nhận stop signal trực tiếp (trừ khi bạn cố ý bật init process trước nó).

### Vì sao phải có dấu nháy kép quanh `"$@"`?

Trong shell POSIX, `"$@"` giữ từng đối số riêng. Nếu sử dụng `exec $*` hoặc `exec $@` không quote, các đối số chứa khoảng trắng có thể bị tách sai; những tham số động có thể bị mở rộng hoặc làm thay đổi cách gọi chương trình.

### Entry point không nên làm gì?

- Bỏ dấu `exec` rồi khởi động ứng dụng như một process con mà không forward signal.
- Chạy nhiều daemon nền bằng `&` mà không có chiến lược giám sát/reaping.
- In toàn bộ environment, token hoặc nội dung secret ra stdout.
- Chown toàn bộ bind mount của host mỗi lần container chạy.
- Chờ dependency vô hạn trong startup script rồi không cho ứng dụng kiểm soát retry.
- Dùng `tail -f /dev/null` chỉ để giữ container sống khi service thực sự đã chết.

## 5. Tín hiệu đi qua những đâu?

Trên Linux, Docker dừng một container bằng cách gửi **stop signal được cấu hình** cho tiến trình chính của container. Mặc định thường là `SIGTERM`, trừ khi image hoặc cấu hình service chỉ định khác.

### 5.1. Chuỗi dừng cơ bản

~~~text
docker compose stop api
        │
        ▼
Docker Engine gửi stop signal tới PID 1
        │
        ▼
Ứng dụng được thông báo ngừng nhận việc mới
        │
        ▼
Ứng dụng chờ công việc đang chạy + đóng tài nguyên
        │
        ├─ Thoát trước deadline → container dừng bình thường
        │
        └─ Không thoát kịp → Engine có thể gửi SIGKILL
~~~

Với Linux containers, `SIGKILL` không thể bị ứng dụng bắt, bỏ qua hay xử lý bằng shutdown hook. Vì vậy sau khi hết grace period không thể dựa vào một đoạn `finally` hoặc handler để hoàn tất công việc.

### 5.2. Các tín hiệu thường gặp

| Tín hiệu | Mục đích thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| `SIGTERM` | Yêu cầu tiến trình kết thúc có trật tự | Ứng dụng cần đăng ký handler/để runtime xử lý phù hợp |
| `SIGINT` | Ngắt kiểu Ctrl+C | Có thể dùng làm stop signal nếu ứng dụng được thiết kế cho nó |
| `SIGQUIT` | Một số runtime dùng cho ngừng hoặc dump chẩn đoán | Ý nghĩa cụ thể phụ thuộc ứng dụng |
| `SIGHUP` | Một số daemon dùng reload cấu hình | Không mặc định là graceful stop |
| `SIGKILL` | Buộc kết thúc tiến trình | **Không bắt được, không drain được** |
| `SIGCHLD` | Báo tiến trình con đã kết thúc | PID 1/supervisor cần thu hồi zombie khi có child processes |

Không áp dụng nguyên bảng tín hiệu này cho Windows containers như một hợp đồng tương đương; hành vi signal/shutdown trên Windows runtime khác Linux.

### 5.3. Đặc thù PID 1 trong Linux

PID 1 trong một PID namespace có trách nhiệm đặc biệt với việc thu hồi tiến trình con, và một số signal có **default disposition** không kết thúc PID 1 như với tiến trình bình thường nếu ứng dụng không đăng ký handler. Vì vậy chạy một ứng dụng làm PID 1 mà **không xử lý SIGTERM** cũng có thể gây dừng chậm hoặc bị kill sau timeout.

Hãy làm cả hai:

1. Đảm bảo signal đến đúng ứng dụng bằng exec form, `exec "$@"` hoặc supervisor có forwarding đúng.
2. Đảm bảo ứng dụng thực sự **xử lý tín hiệu**, dừng công việc và thoát.

Một cây tiến trình “đẹp” là điều kiện cần nhưng **không đủ** để có graceful shutdown.

## 6. `stop_signal` và `stop_grace_period` trong Docker Compose

~~~yaml
services:
  api:
    image: example/api:tested
    stop_signal: SIGTERM
    stop_grace_period: 20s
~~~

- `stop_signal`: loại signal Compose chỉ định để yêu cầu container dừng, nếu runtime hỗ trợ.
- `stop_grace_period`: thời gian cho phép container xử lý yêu cầu dừng trước khi bị buộc kết thúc.
- `20s` là ví dụ cần được chọn theo **thời gian xử lý request và mục tiêu vận hành**, không phải con số tối ưu mặc định.
- Nếu không khai báo, Compose thường dùng grace period mặc định khoảng **10 giây** trong môi trường Linux thông dụng; hành vi và default chính xác cần kiểm tra phiên bản CLI/Engine.

Trong Dockerfile có thể có chỉ thị `STOPSIGNAL`; Compose `stop_signal` là cách cấu hình ở cấp service khi cần override. Không nên chuyển sang `SIGKILL` để “dừng nhanh”, vì đó chính là cách bỏ qua graceful shutdown.

### 6.1. Lệnh dừng và timeout

~~~bash
docker compose stop api
docker compose stop -t 20 api
~~~

`-t`/`--timeout` cung cấp thời gian chờ cho thao tác dừng theo cách Compose CLI hỗ trợ. Dùng để kiểm thử với giới hạn rõ, nhưng không xem việc tăng timeout là biện pháp chữa lỗi signal forwarding.

### 6.2. Các lệnh dễ nhầm

| Lệnh | Hành vi cốt lõi | Liên quan graceful shutdown |
| --- | --- | --- |
| `docker compose stop api` | Yêu cầu dừng service container, không xóa container | Gửi stop signal và chờ grace period |
| `docker compose start api` | Chạy lại container đã dừng | Không thay thế việc áp dụng cấu hình image mới |
| `docker compose restart api` | Dừng rồi khởi động lại container hiện có | Có pha dừng; không bảo đảm áp dụng chỉnh sửa YAML |
| `docker compose up -d` | Tạo/chạy/recreate khi cấu hình hoặc image thay đổi | Có thể dừng container cũ trước khi tạo lại |
| `docker compose up -d --force-recreate` | Ép thay container | Cần graceful shutdown để giảm gián đoạn |
| `docker compose down` | Dừng rồi xóa container/network do project quản lý | Có pha dừng; named volume thường được giữ |
| `docker compose kill api` | Gửi tín hiệu cưỡng bức (thường mặc định SIGKILL) | **Không dùng để kỳ vọng ứng dụng drain** |

`docker compose kill` phù hợp một số tình huống khẩn cấp/chẩn đoán có chủ đích, không nên thay `stop` trong quy trình deploy an toàn.

### 6.3. `restart` không sửa được đường tín hiệu sai

~~~yaml
restart: unless-stopped
~~~

Restart policy giúp Docker quyết định có chạy lại container sau khi tiến trình thoát hay không. Nó **không tự làm shell wrapper chuyển tiếp SIGTERM**, không đảm bảo in-flight request hoàn thành và không sửa được shutdown handler bị treo.

Tương tự, `healthcheck.retries` và `depends_on.condition: service_healthy` giải quyết vấn đề sức khỏe/thứ tự startup, **không phải** đường đi của SIGTERM khi dừng.

## 7. Ứng dụng cần làm gì để dừng an toàn?

Một shutdown đúng thường gồm các pha:

~~~text
RUNNING (nhận request/job mới)
       │ nhận SIGTERM
       ▼
DRAINING (không nhận việc mới; tiếp tục việc đã nhận)
       │
       ▼
CLEANUP (flush/commit, release lease, close connection)
       │
       ▼
EXIT (trước stop_grace_period)
~~~

### 7.1. HTTP API

- Đánh dấu service **không còn sẵn sàng nhận request mới** theo cơ chế ứng dụng/proxy.
- Ngừng nhận kết nối hoặc từ chối tác vụ mới với thông báo phù hợp.
- Đợi những request đang xử lý xong đến một **deadline**.
- Flush log/trace và đóng connection pool khi phù hợp.
- Thoát với mã phản ánh kết quả và không phụ thuộc vào SIGKILL.

Một yêu cầu đang chạy quá lâu cần chính sách riêng: hủy có kiểm soát, trả kết quả retryable hoặc chuyển việc sang job idempotent. Không thể đảm bảo hoàn thành mọi request vô hạn trong một cửa sổ dừng hữu hạn.

### 7.2. Queue worker

- Dừng việc **fetch/claim** message mới.
- Hoàn thành hoặc checkpoint tác vụ đã nhận nếu còn thời gian.
- Ack message **sau khi** nghiệp vụ đã commit thành công theo ngữ nghĩa queue.
- Nếu không hoàn thành được, để cơ chế lease/visibility timeout hoặc retry đảm trách; xử lý idempotency để tránh side effects trùng.
- Đóng consumer/connection sau khi đã xử lý nghĩa vụ hiện tại.

Nếu worker bị kill giữa lúc xử lý, tác vụ có thể được giao lại. Vì vậy **graceful shutdown giảm nguy cơ, nhưng idempotency vẫn là yêu cầu bắt buộc** với hệ thống at-least-once delivery.

### 7.3. Database

PostgreSQL có quy trình shutdown và data consistency riêng. Đừng kết thúc database bằng cách gửi SIGKILL chỉ vì muốn deploy nhanh. Trong môi trường có dữ liệu quan trọng:

- Dùng image/chương trình được hỗ trợ, mount đúng data directory.
- Cấp thời gian dừng đủ theo nhu cầu và quan sát log.
- Đảm bảo backup/restore và migration trước khi nâng cấp phiên bản.
- Đừng xóa named volume bằng `down -v` khi chỉ có ý định restart service.

### 7.4. Chờ dependency ở thời điểm shutdown

Một API có thể cần ghi trạng thái cuối vào DB. Trong Compose, quan hệ `depends_on` hỗ trợ thứ tự tạo và gỡ theo đồ thị dependency, nhưng **không thay thế** phối hợp application-level giữa các service, đặc biệt khi DB đã mất kết nối hoặc một project khác đang quản lý dependency.

Thiết kế tốt cần chịu được việc downstream/upstream ngắt bất kỳ lúc nào, không chỉ trong một lần `docker compose down` được điều phối cẩn thận.

## 8. Shell wrapper phức tạp và vai trò của `init: true`

### 8.1. Anti-pattern: shell chạy child rồi chờ mà không forward

~~~sh
#!/bin/sh
python -u /app/app.py &
wait
~~~

Cây tiến trình có thể là:

~~~text
PID 1 /bin/sh /app/bad-entrypoint.sh
  └─ PID 7 python -u /app/app.py
~~~

Khi Docker gửi SIGTERM tới PID 1, shell không có handler chủ động gửi tín hiệu đó cho Python. Tùy shell/runtime, Python có thể tiếp tục chạy cho đến khi Docker buộc kết thúc nhóm tiến trình.

**Không có dấu `exec` là một tín hiệu cần kiểm tra**, nhưng không được kết luận mọi wrapper không dùng exec đều sai: wrapper có thể được viết đúng với signal traps, forwarding, waiting và reaping.

### 8.2. Khi bắt buộc quản lý một tiến trình con

Một minh họa tối giản về cách chủ động forward tín hiệu:

~~~sh
#!/bin/sh

python -u /app/app.py &
child=$!

forward_term() {
    trap - TERM INT
    kill -TERM "$child" 2>/dev/null || true
}

trap forward_term TERM INT

wait "$child"
status=$?

# Nếu wait bị ngắt bởi signal, đợi child dừng trước khi shell thoát.
wait "$child" 2>/dev/null || true
exit "$status"
~~~

Mẫu trên nhằm cho thấy **wrapper có trách nhiệm rõ ràng với child**, không phải một supervisor production hoàn chỉnh. Nó không xử lý toàn bộ tình huống nhiều grandchildren, process groups, timeout/drain deadline, races hay nhu cầu chuyển tín hiệu khác. Nếu chỉ có một tiến trình chính, `exec "$@"` thường **đơn giản và an toàn hơn**.

Khi thực sự có nhiều process, dùng một init/supervisor đã được thiết kế cho signal forwarding và zombie reaping; không tự ghép nhiều background jobs với `&` và hy vọng `wait` đủ cho mọi tình huống.

### 8.3. `init: true` trong Compose

~~~yaml
services:
  app:
    image: example/app:tested
    init: true
~~~

Với Docker Engine/Compose hỗ trợ, `init: true` đưa một init process tối giản vào trước chương trình chính để **chuyển tín hiệu và thu hồi child processes**. Điều này có ích khi ứng dụng tạo nhiều tiến trình con hoặc chạy công cụ sinh subprocess.

Nhưng:

- Init process chỉ có thể chuyển tín hiệu theo những tiến trình/cơ chế mà nó quản lý.
- Nếu chương trình ngay dưới init lại là một shell wrapper cố ý **không forward** SIGTERM cho Python con, thêm init không tự bảo đảm Python được thông báo.
- Init không tự implement drain HTTP, ack queue hoặc đóng connection pool; ứng dụng vẫn phải xử lý.
- Không nhầm `init: true` với tùy chọn bảo mật hay network segmentation.

**Thứ tự khuyến nghị:** tránh wrapper không cần thiết → dùng exec form/`exec "$@"` → cài signal handler trong ứng dụng → chỉ thêm `init: true` khi thực sự có nhu cầu reaping/process tree.

## 9. Thực hành: Stack có Python API xử lý tín hiệu và PostgreSQL

Bài lab được thiết kế để có thể kiểm chứng bằng **request HTTP đang chạy** thay vì chỉ quan sát container exit code.

- `api`: HTTP server Python dùng thư viện chuẩn, có `/live`, `/ready` và `/work`.
- `db`: PostgreSQL với healthcheck, named volume, network nội bộ và mật khẩu từ secret file.
- `api/entrypoint.sh`: kiểm tra cơ bản rồi `exec "$@"`.
- `stop_grace_period: 20s`: cho phép request demo dài 8 giây hoàn thành khi nhận `SIGTERM`.

Môi trường: Docker Engine chạy Linux containers, Docker Compose plugin. Các lệnh shell cần điều chỉnh cú pháp theo Bash/Zsh hoặc PowerShell; không dùng nguyên bộ demo trên Windows containers.

### 9.1. Cấu trúc thư mục

~~~text
graceful-shutdown-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── entrypoint.sh
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Tạo thư mục trên Bash/Zsh:

~~~bash
mkdir -p graceful-shutdown-lab/api graceful-shutdown-lab/secrets
cd graceful-shutdown-lab
printf '%s' 'local-demo-password-change-me' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force graceful-shutdown-lab\api | Out-Null
New-Item -ItemType Directory -Force graceful-shutdown-lab\secrets | Out-Null
Set-Location graceful-shutdown-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-password-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore`:

~~~gitignore
secrets/
.env
~~~

Mật khẩu chỉ dùng cho lab trên máy cá nhân. Không đưa secret thật vào repo, log hoặc image build context.

### 9.2. `api/entrypoint.sh`

~~~sh
#!/bin/sh
set -eu

echo "entrypoint: starting application" >&2
exec "$@"
~~~

Lưu file bằng **LF line endings**. Trên Windows editor, tệp shell lưu CRLF có thể gây lỗi `/bin/sh^M: bad interpreter` hoặc hành vi chạy sai nếu shebang bị ảnh hưởng. Dockerfile ở bước kế tiếp sẽ cấp executable bit.

### 9.3. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py entrypoint.sh ./
RUN chmod 0755 /app/entrypoint.sh

USER 10001:10001
EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
~~~

Điểm cần kiểm tra:

- `ENTRYPOINT` ở exec form.
- `CMD` truyền chương trình/đối số mặc định; không đặt shell vô tình ở giữa.
- `entrypoint.sh` gọi `exec "$@"` nên khi khởi động xong, Python thay thế shell và trở thành tiến trình chính của container.
- `USER 10001:10001` chạy không cần root. Lab không ghi vào thư mục code, nên user số không cần chown bind mount.

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

### 9.4. `api/app.py` — nhận SIGTERM, ngừng nhận việc và đợi request đang chạy

~~~python
import os
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
WORK_SECONDS = float(os.getenv("WORK_SECONDS", "8"))

stopping = threading.Event()
received = {"signal": None}


def on_signal(signum, _frame):
    received["signal"] = signal.Signals(signum).name
    stopping.set()


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.0):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/live":
            self.reply(200 if not stopping.is_set() else 503, "live")
        elif self.path == "/ready":
            ready = not stopping.is_set() and db_tcp_ready()
            self.reply(200 if ready else 503, f"ready={ready}")
        elif self.path == "/work":
            if stopping.is_set():
                self.reply(503, "shutting down: no new work")
                return
            print("work: started", flush=True)
            time.sleep(WORK_SECONDS)
            self.reply(200, "work: finished")
            print("work: completed", flush=True)
        else:
            self.reply(404, "not found")


class GracefulServer(ThreadingHTTPServer):
    # Theo dõi và chờ các request threads khi server_close() được gọi.
    daemon_threads = False
    block_on_close = True


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    server = GracefulServer(("0.0.0.0", 8000), Handler)
    serving = threading.Thread(
        target=server.serve_forever,
        name="http-serving",
        daemon=True,
    )
    serving.start()
    print(f"api: ready pid={os.getpid()}", flush=True)

    stopping.wait()
    print(f"api: received {received['signal']}; draining", flush=True)

    # shutdown() được gọi từ thread khác thread đang serve_forever().
    server.shutdown()
    # Đợi các request thread không-daemon đang chạy kết thúc.
    server.server_close()
    serving.join(timeout=2)
    print("api: graceful shutdown complete", flush=True)
~~~

**Cách hoạt động:**

1. Python đăng ký handler `SIGTERM` và `SIGINT` ở main thread.
2. HTTP server chạy `serve_forever` trong một thread riêng.
3. Khi tín hiệu đến, handler chỉ đặt một cờ; main thread bắt đầu shutdown.
4. `/work` từ chối công việc mới nếu cờ dừng đã bật, nhưng request đang chạy tiếp tục xử lý trong request thread.
5. `server.shutdown()` dừng vòng nhận request; `server.server_close()` đợi các request thread không-daemon kết thúc theo cấu hình `ThreadingMixIn`.
6. Sau khi các request kết thúc, tiến trình in `graceful shutdown complete` và thoát.

**Điểm kỹ thuật quan trọng:** gọi `server.shutdown()` ngay từ **cùng thread đang chạy `serve_forever()`** có thể deadlock. Ví dụ tách hai thread để tránh tình huống đó.

**Giới hạn của demo:** request `/work` chỉ sleep để mô phỏng việc đang xử lý, chưa ghi database. Demo chứng minh đường signal và chờ in-flight HTTP request, không phải xác nhận transaction SQL, giao dịch phân tán hay độ bền của queue.

### 9.5. `compose.yaml`

~~~yaml
name: graceful_shutdown_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    stop_grace_period: 30s
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: graceful-shutdown-api:dev
    entrypoint: ["/app/entrypoint.sh"]
    command: ["python", "-u", "/app/app.py"]
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      WORK_SECONDS: "8"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    ports:
      - "127.0.0.1:${API_PORT:-8086}:8000"
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

networks:
  backend: {}

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Tại sao file này dùng cả `entrypoint` lẫn `command`?** Dockerfile đã có mặc định tương ứng, nhưng ở đây ta cố ý ghi rõ trong Compose để học cách phối hợp và cách Compose override. Với sản phẩm thực tế, có thể bỏ hai dòng đó và dùng image defaults nếu không cần thay.

### 9.6. Đọc cấu hình và khởi động

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
~~~

Đợi DB/API healthy. Nếu CLI hỗ trợ `--wait`:

~~~bash
docker compose up -d --wait
~~~

Nếu không, kiểm tra `docker compose ps` và logs cho đến khi probe đạt. `up -d` đơn thuần không bảo đảm tất cả đã ready ngay lúc lệnh trả về.

Từ máy host:

~~~bash
curl -fsS http://127.0.0.1:8086/live
curl -fsS http://127.0.0.1:8086/ready
~~~

Trong PowerShell có thể dùng:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8086/live
Invoke-RestMethod http://127.0.0.1:8086/ready
~~~

Nếu dùng `API_PORT` khác 8086, thay cổng tương ứng. `/ready` chỉ kiểm tra TCP đến PostgreSQL; nó không thử xác thực DB hoặc SQL.

### 9.7. Kiểm tra PID 1 thực tế

~~~bash
docker compose top api
docker compose ps -q api
~~~

Tùy Engine và cách trình bày của `top`, bạn sẽ thấy tiến trình Python của API. Nếu muốn đọc command của PID 1 ngay trong container Linux:

~~~bash
docker compose exec api sh -c 'tr "\000" " " < /proc/1/cmdline; echo'
~~~

Kết quả kỳ vọng có dạng `python -u /app/app.py` chứ không phải một shell `/bin/sh /app/entrypoint.sh` còn đứng trước ứng dụng. Đối chiếu cấu hình tạo container:

~~~bash
docker compose ps -q api
~~~

Thay `API_CID` bằng ID thực tế:

~~~bash
docker inspect API_CID --format '{{json .Config.Entrypoint}}'
docker inspect API_CID --format '{{json .Config.Cmd}}'
docker inspect API_CID --format '{{.State.Pid}}'
~~~

`.State.Pid` là PID được Docker Engine quan sát ở namespace host/runtime, không phải nhất thiết là PID hiển thị **bên trong container**.

## 10. Phép thử chính: Dừng container trong lúc có HTTP request đang chạy

Mục tiêu: tạo request `/work` khoảng **8 giây**, yêu cầu Compose dừng API sau **2 giây**, và chứng minh:

- API nhận `SIGTERM`.
- API không bắt đầu xử lý công việc mới sau khi bắt đầu draining.
- Request đang chạy vẫn trả kết quả.
- API hoàn thành shutdown **trước hạn 20 giây**.

### 10.1. Bash/Zsh — mở request ở nền rồi gọi stop

Mở terminal tại thư mục lab, bảo đảm API đang chạy. Chạy:

~~~bash
curl -fsS http://127.0.0.1:8086/work > /tmp/graceful-response.txt &
curl_pid=$!

sleep 2
docker compose stop -t 20 api

wait "$curl_pid"
curl_rc=$?
printf "curl exit=%s\n" "$curl_rc"
cat /tmp/graceful-response.txt

docker compose logs --timestamps --tail=60 api
~~~

Giải thích:

1. `curl` gửi request vào API và đợi kết quả ở background.
2. `sleep 2` cho request có thời gian bắt đầu; trong lab cục bộ thường đủ nhưng không phải cơ chế đồng bộ tuyệt đối.
3. `docker compose stop -t 20 api` yêu cầu dừng trong khi request vẫn đang xử lý.
4. `wait` đọc exit status của `curl`; nếu nhận được response hoàn chỉnh thì kỳ vọng exit 0.
5. Log API sẽ giúp xác nhận trình tự `work: started` → nhận signal → `work: completed` → `graceful shutdown complete`.

Nếu `curl` chưa kịp kết nối trước `stop` hoặc mạng đang trễ, phép thử có thể sai thời điểm. Khi đó lặp lại và dùng logs `work: started` để xác nhận request đã thật sự vào ứng dụng trước lúc dừng.

### 10.2. PowerShell — hai terminal để quan sát

Trong **Terminal 1**:

~~~powershell
Invoke-WebRequest http://127.0.0.1:8086/work
~~~

Ngay khi request đã bắt đầu, tại **Terminal 2** (đang ở thư mục lab):

~~~powershell
docker compose stop -t 20 api
docker compose logs --timestamps --tail=60 api
~~~

Nếu thao tác đủ sớm, Terminal 1 nhận response `work: finished` dù API đã nhận yêu cầu dừng. Cách hai terminal tránh phụ thuộc vào cú pháp background job và đường dẫn output khác nhau giữa shell.

### 10.3. Log kỳ vọng

Ví dụ trình tự (thời điểm cụ thể tùy máy):

~~~text
api: ready pid=1
work: started
api: received SIGTERM; draining
work: completed
api: graceful shutdown complete
~~~

Không phải mọi dòng sẽ sát nhau về thời gian. Dấu mốc có giá trị là **tín hiệu đến trước khi request hoàn thành, nhưng request hoàn thành trước khi ứng dụng thoát**.

### 10.4. Kiểm tra container đã dừng

~~~bash
docker compose ps -a api
docker compose logs --timestamps --tail=100 api
~~~

Lưu ý không chỉ nhìn exit code. `docker compose stop` có thể hiển thị container đã dừng dù ứng dụng **bị SIGKILL sau grace period**. Muốn kết luận graceful, cần có log hoàn tất, request thành công và thời gian dừng phù hợp.

Để chạy lại API sau phép thử:

~~~bash
docker compose start api
docker compose ps
~~~

`start` dùng container đang có; nếu bạn **đã sửa YAML/Dockerfile**, phải dùng `up -d --build` hoặc quy trình cập nhật phù hợp để áp dụng cấu hình/image mới.

## 11. Cố ý tạo wrapper sai và quan sát biểu hiện

Phép thử này chỉ nên thực hiện trong lab, không áp dụng trên môi trường đang có request hoặc dữ liệu thật.

### 11.1. File override `compose.bad.yaml`

Tạo thêm file riêng trong thư mục lab:

~~~yaml
services:
  api:
    entrypoint:
      - /bin/sh
      - -c
      - "python -u /app/app.py & wait"
    command: []
~~~

Ở đây PID 1 là shell chạy Python nền và chờ, **không có logic chuyển tiếp SIGTERM tới child**. Việc đặt `command: []` tránh việc command mặc định của service làm thay đổi đối số dự kiến trong thí nghiệm.

Khởi động container bằng đúng hai file:

~~~bash
docker compose -f compose.yaml -f compose.bad.yaml config --quiet
docker compose -f compose.yaml -f compose.bad.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad.yaml top api
~~~

### 11.2. Thử dừng với timeout ngắn

Khi API đang chạy, gọi:

~~~bash
docker compose -f compose.yaml -f compose.bad.yaml stop -t 5 api
docker compose -f compose.yaml -f compose.bad.yaml logs --timestamps --tail=60 api
~~~

Một kết quả thường gặp là ứng dụng Python **không in dòng `api: received SIGTERM`**, shell còn tồn tại hoặc không chuyển tiếp và Docker phải kết thúc khi hết timeout. Cụ thể có thể thay đổi tùy shell/Engine; **đừng dùng thời gian dừng một mình** làm bằng chứng, hãy so sánh PID/process tree và logs.

### 11.3. Khôi phục entrypoint đúng

Dùng file Compose chính, không dùng override:

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml top api
docker compose -f compose.yaml stop -t 20 api
docker compose -f compose.yaml logs --timestamps --tail=60 api
~~~

Cấu hình hiệu lực khôi phục `/app/entrypoint.sh` và `exec "$@"`. Kỳ vọng Python nhận SIGTERM và báo hoàn tất shutdown.

**Không kết luận “Compose lỗi”** khi demo wrapper sai: Compose đã gọi đúng entrypoint mà bạn cấu hình; chính wrapper không đảm bảo tín hiệu đến child.

## 12. Khi grace period ngắn hơn công việc đang xử lý

Giả sử `/work` mất 8 giây, nhưng bạn dừng với:

~~~bash
docker compose stop -t 2 api
~~~

Nếu request đang chạy, API có thể bị buộc dừng trước khi hoàn thành; `curl` có thể lỗi hoặc không nhận body đầy đủ, và log `graceful shutdown complete` có thể không xuất hiện.

Điều này chứng minh một nguyên tắc khác: **chuyển tín hiệu đúng chưa đủ, ứng dụng còn cần một deadline khả thi**.

### 12.1. Chọn thời gian dừng dựa trên dữ liệu

Ví dụ ứng dụng web có:

- Request p99 xử lý trong khoảng 3 giây.
- Một số job dài 8–12 giây.
- Thời gian đóng kết nối khoảng 1 giây.
- Độ trễ nhận signal/drain trên môi trường thật dao động.

Một grace period 20 giây **có thể** hợp lý cho demo, nhưng với production cần dữ liệu đo trên tải thật, chiến lược ngừng nhận request mới và mức an toàn phù hợp. Không nên tăng thành 300 giây chỉ vì gặp lỗi không forward signal.

Nếu công việc có thể kéo dài hàng giờ, container không nên chờ vô hạn: chuyển sang queue/job có checkpoint và idempotency, thiết lập cơ chế pause/drain và orchestration phù hợp.

### 12.2. Vì sao exit code 137 không luôn chứng minh OOM?

Trên Linux, exit code 137 thường được liên hệ với tiến trình bị SIGKILL. Nhưng SIGKILL có thể đến từ **quá hạn stop**, thao tác kill chủ động hoặc OOM killer.

Khi gặp mã 137, xem thêm:

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api
~~~

Và inspect container theo ID:

~~~bash
docker inspect API_CID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} status={{.State.Status}}'
~~~

`OOMKilled=true` là một dấu hiệu cần điều tra memory pressure. `ExitCode=137` **một mình** không đủ để quy lỗi cho OOM.

### 12.3. Không dùng `SIGKILL` để đo graceful shutdown

`docker compose kill api` và `docker compose stop api` không tương đương. Nếu bạn cố ý gửi `SIGKILL`, ứng dụng không có cơ hội chạy signal handler. Một phép thử “app không in shutdown log khi tôi gửi SIGKILL” **không chứng minh entrypoint sai**.

## 13. Healthcheck và readiness trong cửa sổ dừng

Healthcheck trả lời câu hỏi service còn đáp ứng probe không, **không tự biến container thành một reverse proxy biết ngừng nhận kết nối mới**.

Trong lab:

- `/live` trả 200 khi ứng dụng đang hoạt động; sau khi nhận signal, trả 503 nếu một request mới vẫn đến được trước khi server ngừng nhận.
- `/ready` trả 200 khi chưa shutting down và mở được TCP connection tới PostgreSQL; nếu đang draining hoặc DB tạm mất thì trả 503.
- `healthcheck` của API dùng `/live`. Trong quá trình shutdown, health status có thể đổi hoặc chưa kịp đổi tùy thời điểm; Docker không dùng nó thay cho logic forwarding.

### 13.1. `depends_on` giúp khởi động, không thay signal handler

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

Khai báo này giúp Compose chờ DB đạt healthcheck khi khởi tạo API. Nếu PostgreSQL ngừng ở runtime, API phải tự chịu trách nhiệm xử lý kết nối bị mất.

Tương tự, khi shutdown, không nên giả định `depends_on` sẽ tự drain request HTTP hoặc ack queue. Một service có thể phụ thuộc vào DB để hoàn tất một request, nên shutdown planning cần xét **cả sự sẵn sàng của dependency** và khả năng hoàn thành công việc của ứng dụng.

### 13.2. Khi triển khai sau proxy/load balancer

Trong hệ thống có proxy hoặc orchestrator khác, một quy trình an toàn thường gồm:

1. Đánh dấu instance không còn ready.
2. Ngừng gửi request mới tới instance.
3. Cho request đang chạy hoàn thành trong grace window.
4. Gửi/tận dụng stop signal và chờ process thoát.
5. Buộc kết thúc nếu vượt deadline, đồng thời ghi nhận tác vụ phải phục hồi.

Docker Compose local không tự cung cấp mọi cơ chế traffic draining của một load balancer. Không lấy healthcheck làm thay thế cho việc cấu hình proxy/ingress đúng.

## 14. Tìm lỗi theo triệu chứng: command, PID 1 hay handler?

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| API không nhận `SIGTERM` | Shell wrapper không `exec`/không forward | `docker compose top`, `/proc/1/cmdline`, entrypoint script |
| Stop luôn mất gần đúng grace period | PID 1 bỏ qua signal hoặc handler bị treo | Timeline logs và thử signal trong lab |
| Request bị cắt khi dừng | Grace period ngắn, app không drain hoặc proxy còn gửi request | Log request start/finish, HTTP result, timeout |
| `entrypoint: [...]` chạy khác image mặc định | Compose override ENTRYPOINT; image CMD mặc định có thể bị bỏ qua | `docker compose config`, `docker inspect .Config.Entrypoint/.Config.Cmd` |
| `command` chứa `&&` mà không chạy như kỳ vọng | Không gọi shell tường minh trong Compose | Dùng `["/bin/sh","-c","..."]`, `exec` ở lệnh cuối khi phù hợp |
| `exec: not found` hoặc `permission denied` | Script không executable, shebang/CRLF sai | Dockerfile `chmod`, dòng LF, path và interpreter |
| Python in SIGTERM nhưng không thoát | Shutdown code deadlock, child threads hoặc I/O đang chờ | Thread dumps/log, timeout, `server.shutdown` ở thread khác |
| Shutdown log có nhưng exit code khác kỳ vọng | Unhandled exception trong cleanup hoặc process con lỗi | Logs và `ExitCode` |
| PID 1 đúng mà vẫn mất request | Ứng dụng không ngừng nhận việc mới hoặc không chờ in-flight | Phân tích request lifecycle |
| Có zombie processes | PID 1 không reap child hoặc process tree phức tạp | `docker compose top`, cân nhắc `init: true`/supervisor |
| Thêm `init: true` vẫn không nhận signal ở Python | Init forward tới shell nhưng shell không forward tới child | Kiểm tra chain và sửa wrapper |
| Container bị kill, exit 137 | Hết grace window, kill chủ động hoặc OOM | Timeline stop, `OOMKilled`, memory metrics |
| Healthcheck healthy nhưng graceful stop thất bại | Healthcheck không kiểm tra signal/drain behavior | Phép thử in-flight + stop thực tế |
| `docker compose restart` không áp dụng sửa YAML | Restart container cũ chứ không phải recreate theo config mới | Dùng `up -d` hoặc `up --force-recreate` có chủ đích |
| Dữ liệu DB biến mất sau cleanup | Đã dùng `down -v` hoặc thay volume/project | `docker volume ls/inspect`, project name |
| Signal hoạt động local nhưng CI không | Khác base image/shell, PID1, platform hoặc timeout của CI | Ghi Compose/Engine version, inspect process tree, logs |

### Thứ tự chẩn đoán gợi ý

~~~text
1. Xác nhận Docker context và service/container cần điều tra
                         │
                         ▼
2. docker compose config + inspect ENTRYPOINT/CMD
                         │
                         ▼
3. docker compose top + /proc/1/cmdline
                         │
                         ▼
4. Gửi stop bằng Compose, quan sát log có timestamp
                         │
                         ▼
5. Nếu không nhận signal: kiểm tra shell/exec/init chain
                         │
                         ▼
6. Nếu có nhận: kiểm tra drain, child threads, timeout và cleanup
                         │
                         ▼
7. Nếu bị SIGKILL: đối chiếu grace period, exit code, OOM
                         │
                         ▼
8. Sửa nguyên nhân, thử lại với request đang chạy và deadline rõ
~~~

Thay từng biến một. Nếu cùng lúc đổi entrypoint, command, grace period và phiên bản runtime, rất khó biết điều gì thực sự sửa lỗi.

## 15. Những lỗi kiến trúc thường làm graceful shutdown không đủ

### 15.1. Một container chạy nhiều daemon

Ví dụ một shell khởi động web server, scheduler và queue consumer bằng `&`. Khi dừng, ai sẽ:

- Forward SIGTERM tới cả ba?
- Đợi đúng thứ tự?
- Chống tạo job mới khi scheduler vẫn chạy?
- Reap child và thu thập exit code?
- Đảm bảo không có process con sống lâu hơn container?

Nếu có thể, chia thành các **service Compose riêng** cho API, worker và scheduler; mỗi service có một tiến trình chính rõ, policy/healthcheck/stop grace riêng. Nếu bắt buộc nhiều tiến trình trong một container, dùng supervisor phù hợp.

### 15.2. Dừng nhận request nhưng không dừng nhận việc

Một worker có thể nhận SIGTERM, ngừng HTTP nhưng vẫn tiếp tục lấy message từ queue. Khi deadline đến, tác vụ mới bị kill giữa chừng. Shutdown phải **ngăn đầu vào công việc mới ở đúng nguồn** (consumer, polling, scheduler), không chỉ set một cờ chung rồi bỏ qua.

### 15.3. Gọi API bên ngoài trong shutdown mà không có timeout

Một cleanup handler gọi mạng để gửi trạng thái cuối nhưng không có deadline có thể treo. Khi hết grace period, Docker gửi SIGKILL, làm toàn bộ cleanup không hoàn tất. Cần timeout riêng cho từng I/O và tổng deadline.

### 15.4. Ghi dữ liệu không idempotent

Khi client mất kết nối trong lúc shutdown, nó có thể gửi lại request. Nếu server đã commit nhưng response chưa đến client, retry có thể tạo dữ liệu trùng. Ngoài graceful stop, ứng dụng cần transaction, idempotency key và cơ chế đối soát phù hợp.

### 15.5. Chỉnh timeout thay vì sửa signal chain

Một app chỉ cần 3 giây để đóng tài nguyên nhưng `docker compose stop` luôn đợi 20 giây. Tăng `stop_grace_period` lên 120 giây chỉ khiến deployment chậm hơn. Trước tiên kiểm tra **Python/Node/Java có thật sự nhận SIGTERM không**, wrapper có `exec` không và handler có đang deadlock không.

## 16. Tái tạo trong CI và kiểm thử tích hợp

Một pipeline có thể kiểm thử graceful shutdown như một **contract** của ứng dụng, không chỉ kiểm tra `docker compose up` thành công.

### 16.1. Bộ kiểm thử đề xuất

1. Build đúng image/architecture và xác minh Compose config.
2. Khởi động PostgreSQL và API, chờ healthcheck.
3. Gọi `/work` ở background, xác nhận request đã bắt đầu.
4. Gửi `docker compose stop -t ... api`.
5. Xác nhận request nhận kết quả thành công và log `graceful shutdown complete` xuất hiện.
6. Xác nhận container dừng trước deadline và không bị kill ngoài dự kiến.
7. Bật lại API, kiểm tra `/ready` và khả năng phục vụ.
8. Nếu thử anti-pattern, chạy trong project/job riêng, bảo đảm không ảnh hưởng test khác.
9. Thu logs và cấu hình đã khử bí mật nếu thất bại.
10. Dọn container/network theo project, **không xóa named volume dữ liệu quan trọng**.

### 16.2. Không dùng chung host port giữa các job

Nếu nhiều jobs chạy trên cùng Docker Engine, mỗi project nên có tên riêng (ví dụ `-p graceful_ci_42`) và cổng host không trùng. Tên project khác nhau **không làm cổng host 8086 tự tách riêng**.

Lựa chọn khác là chạy client kiểm thử trong cùng Compose network, gọi `http://api:8000` qua Docker DNS, không publish cổng host khi không cần. Điều này giúp môi trường CI dễ cô lập và ít phụ thuộc firewall/host networking hơn.

### 16.3. Các giới hạn của test demo

- `curl` chạy từ host có thể bị ảnh hưởng bởi load/network của runner; nên ghi log `work: started` để chắc chắn request vào app.
- Test 8 giây với grace 20 giây chỉ xác nhận kịch bản đó; không chứng minh mọi request production đều drain.
- Kết quả healthcheck và `depends_on` chỉ thể hiện trạng thái theo phép thử; không thay integration test thực.
- Nếu CI có timeout tổng nhỏ hơn khoảng thời gian stop test, job có thể bị CI kill trước Docker; cần xét **deadline ở nhiều tầng**.
- Với Windows containers hoặc runtime khác Linux, phải thiết kế test signal/shutdown theo cơ chế nền tảng.

## 17. Checklist review trước khi triển khai

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| ENTRYPOINT là gì? | Dockerfile và `docker inspect .Config.Entrypoint` |
| CMD/command cung cấp đối số gì? | Compose `command`, inspect `.Config.Cmd` |
| Có shell wrapper không? | `docker compose top`, `/proc/1/cmdline` |
| Nếu có wrapper, nó dùng `exec "$@"` hay forward đúng? | Nội dung script, test nhận signal |
| PID 1 có reap child không? | Process tree, init/supervisor nếu cần |
| Ứng dụng bắt tín hiệu nào? | Signal handler trong code/runtime |
| `stop_signal` có khớp không? | Compose config và logs |
| `stop_grace_period` có đủ theo workload? | Thời gian request/job p95/p99 + cleanup |
| Khi SIGTERM đến, app có ngừng nhận việc mới? | Test request/queue trong cửa sổ draining |
| App có đợi in-flight và đóng tài nguyên? | Log request finish và shutdown complete |
| Khi quá deadline, điều gì xảy ra? | Test có giới hạn và kịch bản phục hồi |
| Healthcheck có phản ánh readiness phù hợp? | Endpoint health và test dependency |
| Retry của client/worker có an toàn? | Timeout, backoff, idempotency |
| Named volume/secret có được giữ đúng? | Mount, volume ownership, không dùng `down -v` tùy tiện |
| Có tài liệu thao tác khi cần dừng khẩn cấp? | Khác biệt `stop` và `kill` |
| CI có test việc dừng thật? | Logs/timestamps, kết quả request, deadline |
| Có thể truy vết thất bại mà không lộ bí mật? | Log có chọn lọc, secret masking |

## 18. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Đọc Dockerfile.** Với `ENTRYPOINT ["/app/entrypoint.sh"]` và `CMD ["python","-u","/app/app.py"]`, entrypoint script nhận những đối số nào? Dòng nào biến Python thành tiến trình chính?

**Bài 2 — Override Compose.** Image có CMD mặc định nhưng Compose khai báo `entrypoint: ["/app/other.sh"]` và không ghi `command`. Tại sao không nên giả định CMD mặc định của image vẫn được dùng? Viết cách khai báo command tường minh.

**Bài 3 — Exec hay shell.** So sánh `ENTRYPOINT ["python", "app.py"]` với `ENTRYPOINT python app.py`. Trong trường hợp nào có thêm shell và nó ảnh hưởng thế nào tới signal forwarding?

**Bài 4 — PID 1.** Một container có PID 1 là `/bin/sh`, child là Python. `docker compose stop` gửi tín hiệu cho ai trước? Shell cần thực hiện điều gì để Python biết phải dừng?

**Bài 5 — Phân biệt lệnh.** So sánh `stop`, `restart`, `down` và `kill`. Lệnh nào phù hợp để kiểm tra graceful shutdown? Lệnh nào không cho ứng dụng cơ hội bắt SIGKILL?

**Bài 6 — Time budget.** API có một request đang chạy 8 giây, nhận SIGTERM sau 2 giây. Nếu stop grace 20 giây, điều gì có cơ sở kỳ vọng? Nếu chỉ 2 giây, tình huống gì có thể xảy ra?

**Bài 7 — Thực hành chính.** Tạo stack ở mục 9, quan sát PID 1, khởi tạo `/work`, chạy `docker compose stop -t 20 api` và đối chiếu log theo thứ tự nhận SIGTERM/hoàn thành request/hoàn tất shutdown.

**Bài 8 — Broken wrapper.** Dùng override `compose.bad.yaml` trong mục 11. So sánh process tree và log shutdown với entrypoint sử dụng `exec "$@"`. Vì sao tăng grace period không khắc phục triệt để?

**Bài 9 — `init: true`.** Tại sao init process có ích khi container tạo nhiều child processes? Vì sao chỉ bật `init: true` không đảm bảo một shell wrapper không forward sẽ tự forward tới Python?

**Bài 10 — Graceful HTTP.** Hãy phác thảo bốn bước ứng dụng cần làm khi nhận SIGTERM: ngừng nhận request mới, đợi in-flight, giải phóng tài nguyên và thoát. Mục nào không thể được Compose tự viết thay ứng dụng?

**Bài 11 — Queue consumer.** Worker bị dừng khi đang xử lý message. Tại sao không nên ack trước khi commit? Vì sao kể cả đã graceful shutdown vẫn cần idempotency?

**Bài 12 — SQL và secrets.** DB dùng `POSTGRES_PASSWORD_FILE` và named volume. Việc API dừng an toàn có tự bảo đảm một transaction phân tán luôn hoàn thành không? Những cơ chế nào cần ở tầng dữ liệu?

**Bài 13 — Exit 137.** Một container có `ExitCode=137` sau deploy. Nêu ít nhất ba giả thuyết và các bằng chứng cần đọc để phân biệt hết stop grace, kill chủ động và OOM.

**Bài 14 — Shell variables.** Trong Compose, tại sao phải dùng `$$APP_MODE` nếu muốn shell trong container mới mở rộng biến? Viết ví dụ `command` dùng `/bin/sh -c` và `exec` đúng vị trí.

**Bài 15 — Deadlock.** Trong Python HTTP server, vì sao không nên gọi `server.shutdown()` từ cùng thread đang chạy `serve_forever()`? Bài lab tách các thread ra sao?

**Bài 16 — Tối ưu deployment.** Một API cần tối đa 30 giây để drain, còn CI có timeout dừng 10 giây. Hãy xác định các tầng timeout cần điều chỉnh và cách kiểm chứng trên request thật thay vì chỉ đổi một con số.

**Bài 17 — Review process tree.** Một container chạy web, scheduler và queue worker bằng ba lệnh có `&` trong entrypoint. Hãy đề xuất cách chia service hoặc dùng supervisor; nêu rủi ro zombie, signal forwarding và thứ tự dừng.

**Bài 18 — Chẩn đoán.** Khi `docker compose stop` mất toàn bộ 20 giây và không có log “received SIGTERM”, hãy lập kế hoạch điều tra từ `config`, `inspect Entrypoint/Cmd`, `top`, `/proc/1/cmdline` tới wrapper và ứng dụng.

**Tiêu chí hoàn thành:** Bạn giải thích đúng ENTRYPOINT/CMD và override trong Compose, xác định tiến trình nhận signal, viết entrypoint bằng `exec "$@"`, thiết kế handler/drain trong ứng dụng, và **chứng minh bằng log cùng request thật** rằng `stop` có thể hoàn thành trong grace period mà không cần SIGKILL.

## Kết luận

Để Docker Compose dừng service an toàn, cần phối hợp ba lớp: **Compose chọn `entrypoint`/`command` và phát stop signal**, **entrypoint/script tổ chức cây tiến trình và chuyển tín hiệu đúng**, còn **ứng dụng thực hiện draining, cleanup và thoát trước deadline**. Với một tiến trình chính, exec form cùng `exec "$@"` giảm rủi ro shell giữ PID 1 mà không forward. `stop_signal` và `stop_grace_period` cho ứng dụng cơ hội dừng, nhưng không thể sửa một handler bị treo hoặc đảm bảo in-flight request hoàn tất nếu thời gian quá ngắn. Trong stack nhiều container có database, volume, secret, network và healthcheck, hãy **kiểm tra PID 1, logs có timestamp, tình trạng request đang chạy và mã thoát**, rồi mới điều chỉnh timeout hoặc restart policy. Nhờ vậy quá trình deploy, kiểm thử tích hợp và xử lý sự cố trở nên có thể quan sát, có giới hạn và tái tạo được.
