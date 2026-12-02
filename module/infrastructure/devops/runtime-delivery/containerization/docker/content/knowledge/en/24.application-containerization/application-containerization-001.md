# Chọn tiến trình chính và tách dịch vụ theo vòng đời vận hành

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn **tiến trình chính** mà Docker theo dõi cho một container và giải thích mối quan hệ giữa `PID 1`, trạng thái `running/exited`, exit code và cơ chế restart.
- Sử dụng đúng `CMD`, `ENTRYPOINT`, dạng **exec** và **shell** trong Dockerfile; hiểu ảnh hưởng tới truyền tín hiệu, override command và vòng đời tiến trình.
- Thiết kế cách dừng ứng dụng **graceful** khi Docker gửi `SIGTERM`, chọn thời gian chờ trước `SIGKILL` và xử lý request/job còn dang dở.
- Nhận diện khi cần `--init`/`init: true` để thu hồi zombie process, và phân biệt init tối giản với một supervisor quản lý nhiều dịch vụ.
- Giải thích vì sao “**mỗi container có một trách nhiệm vận hành chính**” hữu ích hơn quy tắc cứng “một container chỉ có một process”.
- Tách web/API, background worker, scheduler, migration/bootstrap job thành các **service có vòng đời, khả năng scale, tài nguyên, quyền và chính sách restart khác nhau**.
- Dùng **cùng một image** cho nhiều vai trò runtime qua `command` trong Docker Compose khi đó là lựa chọn hợp lý.
- Xây dựng và kiểm tra một lab Python/Compose tự chứa gồm web server, worker, job bootstrap và scheduler tùy chọn; xác nhận signal handling và trạng thái exit.
- Phân biệt healthcheck, startup dependency và restart policy với tính đúng đắn của xử lý công việc, tính bền vững của dữ liệu và khả năng phục hồi sau sự cố.

## 1. Tại sao chọn đúng tiến trình chính lại quan trọng?

Container không phải một máy ảo thu nhỏ buộc phải chạy đầy đủ init system, SSH daemon, cron daemon, web server và database trong cùng không gian. Trong một Docker container Linux thông thường, Docker khởi chạy một tiến trình chính được xác định bởi **`ENTRYPOINT` và/hoặc `CMD`**, rồi quan sát vòng đời của tiến trình đó.

Nếu process chính kết thúc, container sẽ chuyển sang trạng thái **`exited`**, dù trước đó còn child process hoặc socket thuộc cùng workload. Nếu process chính tồn tại nhưng ứng dụng quan trọng phía sau đã chết, Docker có thể vẫn báo **`running`**. Hai trường hợp đều cho thấy chọn sai process chính sẽ làm tín hiệu vận hành không phản ánh đúng dịch vụ.

~~~mermaid
flowchart TD
    A["Image: ENTRYPOINT/CMD"] --> B["Docker tạo container"]
    B --> C["Tiến trình chính trong container"]
    C --> D{"Process chính còn sống?"}
    D -->|"Có"| E["Container running"]
    D -->|"Không"| F["Container exited + exit code"]
    E --> G["Healthcheck có thể healthy/unhealthy"]
    F --> H["Restart policy/controller xét cách khôi phục"]
~~~

Ví dụ một script chạy web server bằng nền rồi thoát ngay:

~~~sh
#!/bin/sh
python /app/server.py &
echo "Started web server"
~~~

Shell script hoàn thành sau lệnh `echo`; tiến trình mà Docker xem là chính có thể kết thúc, làm container dừng theo vòng đời của nó. Dấu `&` không phải cách đúng để “daemon hóa” workload chạy trong container.

**Nguyên tắc:** Chọn process chính là process **đại diện cho công việc mà container phải tiếp tục thực hiện**. Với web container, đó thường là HTTP server; với worker, đó là job-consumer loop; với migration, đó là tác vụ thực hiện xong và kết thúc có exit code đáng tin cậy.

## 2. “Một dịch vụ trên mỗi container” không có nghĩa “đúng một process”

Docker Docs khuyến nghị phân tách **areas of concern**: một container nên đảm trách một dịch vụ/vai trò vận hành rõ ràng. Điều này **không cấm** dịch vụ khởi tạo nhiều process phụ.

Ví dụ hợp lý:

- Nginx hoặc Apache có **master + worker processes** nhưng cùng phục vụ một chức năng HTTP.
- Gunicorn chạy một master và nhiều Python workers để thực thi **cùng một API**.
- Một ứng dụng chạy subprocess để xử lý tác vụ cục bộ có vòng đời phụ thuộc process chính.
- Một process chính khởi chạy helper được quản lý chặt chẽ và dừng chúng cùng vòng đời.

Ví dụ đáng xem xét tách:

- Nginx phục vụ HTTP **và** một PostgreSQL database có dữ liệu lâu dài.
- API **và** background queue consumer cần scale/rollback riêng.
- Web server **và** cron daemon có thể khởi tạo job trùng khi scale replica.
- Migration schema **và** web server chạy chung bằng shell script để “tiện deploy”.

| Cách phân chia | Có hợp lý? | Lý do |
| --- | --- | --- |
| 1 HTTP server + nhiều worker process của chính server | Thường có. | Cùng trách nhiệm và vòng đời phục vụ HTTP. |
| 1 API + helper nhỏ được process chính quản lý | Có thể. | Khi helper cùng vòng đời và signal được chuyển đúng. |
| 1 API + PostgreSQL | Thường không. | Persistence, backup, upgrade và resource khác nhau. |
| 1 API + queue consumer | Thường nên tách. | Scale, retry, failure và độ ưu tiên tài nguyên khác nhau. |
| 1 ứng dụng + migration chạy một lần | Nên tách job. | Migration phải kết thúc thành công, API phải sống lâu. |
| 1 container chứa nhiều dịch vụ không thể tách vì ràng buộc legacy | Có ngoại lệ. | Cần supervisor, signal forwarding, child reaping và health policy rõ ràng. |

**Đơn vị thiết kế phù hợp là trách nhiệm và vòng đời**, không phải số lượng PID.

## 3. PID 1 là gì trong container Linux?

Trong PID namespace riêng, tiến trình đầu tiên thường được nhìn thấy với số **PID 1**. Với Dockerfile exec-form:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
CMD ["python", "-u", "server.py"]
~~~

Nếu không có init wrapper, Python thường là PID 1 trong container. Docker Engine gửi tín hiệu stop tới **tiến trình chính**, và Docker dựa vào exit status của process đó để kết luận container đã kết thúc.

### Hai trách nhiệm quan trọng của PID 1

1. **Xử lý tín hiệu:** PID 1 của Linux có một số quy tắc đặc biệt đối với tín hiệu có hành động mặc định. Ứng dụng nên chủ động xử lý `SIGTERM` để shutdown đúng; đừng giả định mọi runtime sẽ phản ứng giống process thường.
2. **Thu hồi child process:** Trong một số trường hợp PID 1 sẽ nhận/reap process con mồ côi. Nếu parent không `wait()` đúng, có thể tích lũy zombie process.

**Lưu ý:** Khi chạy container với `--init` hoặc Compose `init: true`, một tiny init có thể trở thành PID 1 và ứng dụng là child process. Mục tiêu vẫn là quản lý đúng vòng đời; không bắt buộc binary nghiệp vụ luôn trực tiếp mang số PID 1.

### PID namespace có thể thay đổi theo cấu hình

Các ví dụ của bài giả định Docker Engine chạy **Linux containers với PID namespace mặc định**. Nếu dùng `--pid=host`, chia sẻ PID namespace hoặc chạy Windows containers, các kết luận cụ thể về số PID và xử lý tín hiệu cần kiểm tra lại theo runtime.

## 4. Quy trình stop bình thường: SIGTERM, grace period, SIGKILL

Khi thực hiện `docker stop CONTAINER` trong Linux-container mode thông thường:

1. Docker gửi tín hiệu stop được cấu hình cho tiến trình chính; mặc định thường là **`SIGTERM`** nếu image không khai báo tín hiệu khác.
2. Docker đợi một **grace period** để ứng dụng đóng listener, xử lý hoặc trả lại công việc và giải phóng tài nguyên.
3. Nếu process chính không kết thúc trong thời gian chờ, Docker có thể buộc dừng bằng **`SIGKILL`**.

~~~mermaid
sequenceDiagram
    participant Operator as docker stop
    participant Engine as Docker Engine
    participant Process as Main process
    Operator->>Engine: stop container
    Engine->>Process: SIGTERM hoặc stop signal cấu hình
    Process->>Process: Ngừng nhận việc mới; drain
    alt Hoàn tất trước deadline
      Process-->>Engine: Exit 0 / exit code phù hợp
    else Quá thời gian chờ
      Engine->>Process: SIGKILL
    end
    Engine-->>Operator: Container stopped
~~~

Mặc định của thời gian chờ có thể phụ thuộc hệ điều hành/container runtime và phiên bản. Trong các ví dụ Linux Docker Engine, thời gian thường được biết tới là **10 giây**, nhưng **không nên hardcode** như một bảo đảm portable. Hãy đặt thời gian phù hợp workload.

~~~bash
# Cho phép tối đa 20 giây trước khi buộc dừng.
docker stop --time 20 TEN_CONTAINER
~~~

Trong Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_grace_period: 20s
~~~

**Không dùng `docker kill` như bước dừng mặc định.** `docker kill` thường gửi `SIGKILL` ngay, bỏ cơ hội drain, trừ khi chỉ định tín hiệu khác. Dừng cưỡng bức có thể khiến request bị cắt và job đang xử lý phải được phục hồi theo cơ chế ứng dụng.

## 5. ENTRYPOINT và CMD: ai quyết định process chính?

Dockerfile có hai nhóm chỉ thị:

- **`ENTRYPOINT`:** chương trình chính tương đối cố định mà image muốn chạy.
- **`CMD`:** command mặc định hoặc **tham số mặc định** bổ sung cho ENTRYPOINT.

Ví dụ image app có CLI:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["web"]
~~~

Mặc định:

~~~bash
docker run --rm IMAGE
# Chạy python -u /app/app.py web
~~~

Override tham số:

~~~bash
docker run --rm IMAGE worker
# Chạy python -u /app/app.py worker
~~~

Nếu cần thay hẳn executable, `--entrypoint` có thể override ENTRYPOINT:

~~~bash
docker run --rm --entrypoint python IMAGE -V
~~~

### Khi chỉ có CMD

~~~dockerfile
CMD ["python", "-u", "/app/app.py", "web"]
~~~

Lúc này tham số command cuối `docker run IMAGE ...` thường **thay thế toàn bộ CMD**. Với Compose, `command` override CMD của image; `entrypoint` override ENTRYPOINT và có thể thay đổi cách CMD được xử lý.

| Cấu hình image | `docker run IMAGE` | `docker run IMAGE worker` |
| --- | --- | --- |
| `ENTRYPOINT ["app"]` + `CMD ["web"]` | `app web` | `app worker` |
| Chỉ `CMD ["app", "web"]` | `app web` | Cố chạy `worker` làm executable, nếu không có ENTRYPOINT. |

**Vì vậy:** Nếu muốn cùng image chạy nhiều role qua một từ `web`/`worker`, một ENTRYPOINT dạng exec cố định có thể hữu ích. Nếu Compose quản lý **toàn bộ command**, dùng CMD mặc định và override bằng full argv cũng rõ ràng.

## 6. Exec form so với shell form: ảnh hưởng trực tiếp tới tín hiệu

Hai Dockerfile sau không tương đương:

~~~dockerfile
# Khuyến nghị phổ biến: exec form.
CMD ["python", "-u", "/app/app.py", "web"]
~~~

~~~dockerfile
# Shell form: Docker thường khởi chạy /bin/sh -c ...
CMD python -u /app/app.py web
~~~

Trong shell form, shell có thể giữ vai trò process chính và chạy Python như child. Một số shell **không truyền SIGTERM** đúng tới child, khiến Python không có cơ hội graceful shutdown.

~~~text
Exec form:
  Docker stop -> python (main process)

Shell form không exec:
  Docker stop -> /bin/sh (main process)
                  └── python (child; có thể không nhận signal)
~~~

Để sử dụng biến môi trường/logic shell có chủ đích, có thể viết wrapper **kết thúc bằng `exec`**:

~~~sh
#!/bin/sh
set -eu

# Bước cấu hình nhẹ, không chạy server nền.
echo "Starting role: ${APP_ROLE:-web}"
exec python -u /app/app.py "${APP_ROLE:-web}"
~~~

`exec` thay thế shell bằng process Python, giúp tín hiệu đi tới process chính. Không đặt logic cần chạy **sau** `exec` vì shell đã bị thay thế.

**Không dùng `exec` mù quáng** nếu wrapper phải quản lý nhiều child process hoặc chạy cleanup sau khi process chính kết thúc. Khi đó cần xử lý tín hiệu, chờ child và exit code bằng supervisor/wrapper có thiết kế đầy đủ.

## 7. Vì sao “daemonize” ứng dụng trong container là anti-pattern phổ biến?

Nhiều chương trình server có tùy chọn tự chuyển sang background:

~~~text
nginx mặc định có thể chạy ở chế độ daemon
gunicorn ... --daemon
node server.js &
python app.py & 
~~~

Nếu process được Docker theo dõi là một launcher kết thúc ngay sau khi fork, container có thể thoát. Trong Docker, hãy ưu tiên **foreground mode**:

~~~dockerfile
FROM nginx:alpine
# Official image Nginx đã có startup command phù hợp.
# Nếu tự xây image Nginx, cần cấu hình daemon off để chạy foreground.
~~~

Ví dụ nguyên lý:

~~~text
nginx -g "daemon off;"
gunicorn app:app --bind 0.0.0.0:8080
python -u app.py
~~~

Không sao chép nguyên các command này nếu image chưa cài ứng dụng và dependencies. Điểm chung là process đại diện cho service **tiếp tục chạy foreground** để Docker theo dõi đúng vòng đời.

### “Giữ container sống” bằng sleep là sai thiết kế

~~~dockerfile
# Không nên dùng để giữ một service đã chết ở trạng thái Up.
CMD ["sh", "-c", "python /app/server.py & tail -f /dev/null"]
~~~

Nếu Python chết, `tail` vẫn chạy và container có thể báo `Up` dù ứng dụng đã mất. Healthcheck có thể giúp phát hiện, nhưng không sửa được việc Docker đang theo dõi sai process chính.

## 8. Signal handling có trách nhiệm là như thế nào?

Với một HTTP server, nhận `SIGTERM` có thể cần:

1. Ngừng nhận request mới.
2. Cho các request đang chạy hoàn thành trong deadline hợp lý.
3. Đóng listener, connection pool, flush log/metrics.
4. Thông báo trạng thái không ready cho router khi có kiến trúc hỗ trợ.
5. Exit với mã phù hợp sau khi cleanup.

Với một queue worker:

1. Ngừng lấy job mới.
2. Kết thúc job hiện tại **hoặc** trả lại job cho queue đúng protocol.
3. Chỉ ACK sau khi side effect của job đã được commit thành công.
4. Đảm bảo idempotency khi job có thể bị giao lại.
5. Exit trước deadline hoặc để cơ chế retry có thể phục hồi.

### Graceful shutdown không chỉ là “bắt SIGTERM rồi exit 0”

Ví dụ lỗi:

~~~python
import signal
import sys

signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
~~~

Đoạn này khiến process exit ngay khi SIGTERM, **không tự chờ request/job đang làm**. Với workload có state hoặc thao tác ghi dữ liệu, cần thiết kế **drain/cleanup thực sự**, không chỉ thay đổi exit code.

### Exit code có ý nghĩa vận hành

| Exit status | Cách diễn giải |
| --- | --- |
| `0` | Process kết thúc thành công theo hợp đồng của nó. Hợp lý với one-shot job hoàn tất. |
| Nonzero | Process báo lỗi, có thể kích hoạt restart policy hoặc failure handling. |
| `137` thường gặp | Process bị kết thúc bằng `SIGKILL` hoặc lý do khác dẫn đến mã 128+9; cần xem OOM/state/logs để xác nhận. |
| `143` thường gặp | Process kết thúc do `SIGTERM` nếu không tự xử lý rồi trả mã khác; không tự kết luận đó là lỗi nghiệp vụ. |

Các giá trị **137/143 không phải nguồn chẩn đoán duy nhất**. Cần đối chiếu `State.OOMKilled`, Docker events, lịch sử deploy và application logs.

## 9. STOPSIGNAL và stop_grace_period: đừng đánh đồng

Trong Dockerfile:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

Chỉ thị này chọn **tín hiệu Docker gửi khi stop** nếu không bị runtime override. Trong Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 25s
~~~

Hai điều khiển độc lập:

- `stop_signal`/`STOPSIGNAL`: **gửi tín hiệu gì**.
- `stop_grace_period`/`docker stop --time`: **chờ bao lâu** trước bước buộc dừng.

Một số ứng dụng legacy có quy ước shutdown đặc biệt như `SIGQUIT`. Chỉ đổi signal sau khi đọc tài liệu framework/app; không đổi sang `SIGKILL` để “dừng nhanh” nếu cần tính nhất quán dữ liệu.

**Khác biệt nền tảng:** Các ví dụ này tập trung vào Linux containers. Windows container process shutdown có semantics và thời gian chờ riêng; không bê nguyên mọi quy tắc POSIX signal sang Windows.

## 10. Child process, zombie và `--init`

Một số ứng dụng tạo subprocess, ví dụ:

- Worker gọi `ffmpeg` để mã hóa video.
- API gọi công cụ tạo PDF.
- Test runner tạo nhiều browser processes.
- Server master tạo các worker con.

Nếu parent không thu hồi exit status của child bằng `wait()`, có thể còn **zombie process**. Số zombie lớn dẫn đến cạn PID/process table hoặc gây khó vận hành.

Docker có lựa chọn init tối giản:

~~~bash
docker run --rm --init IMAGE
~~~

Trong Compose:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    init: true
~~~

Init nhỏ (thường là `docker-init`/Tini theo Docker Engine) làm PID 1, giúp forward tín hiệu và reap child processes. Nó **không**:

- Thay thế code cần xử lý job an toàn.
- Biến ba service độc lập thành một deployment model dễ scale.
- Tự restart child process đã chết nếu ứng dụng không có supervisor.
- Tự thêm healthcheck hoặc bảo đảm readiness.

**Lưu ý:** `init: true` không có nghĩa mọi app đều phải bật. Chọn khi workload có nhu cầu reaping/subprocess hoặc đã chứng minh PID1 behavior đang gây vấn đề; xác minh khả năng của Engine/Compose thực.

## 11. Khi nào phải có supervisor hoặc wrapper nhiều process?

Đôi khi sản phẩm legacy cần hai binary cùng sống trong một container và có dependency nội bộ mạnh. Nếu không thể tách ngay, có thể dùng:

- **Wrapper script** chịu trách nhiệm spawn, forward tín hiệu, wait/reap và exit code.
- **Process supervisor** được thiết kế cho các child, restart và log của từng process.
- **Tiny init** kết hợp với một supervisor/wrapper khi phù hợp.

### Ví dụ wrapper minh họa, không phải supervisor production

~~~sh
#!/bin/sh
set -u

./metrics-helper &
helper_pid=$!

./main-server &
server_pid=$!

stop_all() {
    kill -TERM "$server_pid" "$helper_pid" 2>/dev/null || true
}

trap 'stop_all' TERM INT

wait "$server_pid"
server_status=$?

stop_all
wait "$helper_pid" 2>/dev/null || true
exit "$server_status"
~~~

Đây chỉ là **phác thảo** cho bài toán hai process. Trong production còn phải xem:

- Nếu helper chết sớm, script này có phát hiện/đưa ra trạng thái phù hợp không?
- `wait` khi bị signal ngắt có trả status như mong đợi không?
- Có child/grandchild chưa được reap và cần process-group signaling không?
- Nếu main server tự kết thúc nhưng helper vẫn đang xử lý, có đủ grace để dừng không?
- Có thể dùng một supervisor phù hợp với hợp đồng lỗi/khởi động của hai process không?

Nếu hai tiến trình cần **scale/restart/credential/deploy khác nhau**, tách container thường tốt hơn là xây supervisor phức tạp trong một image.

## 12. Dùng vòng đời để xác định ranh giới service

Trước khi thiết kế Dockerfile/Compose, lập bảng vai trò:

| Vai trò | Trạng thái bình thường | Cách scale | Khi dừng | Khác biệt quan trọng |
| --- | --- | --- | --- | --- |
| **Web/API** | Chạy lâu, nghe HTTP/gRPC. | Nhiều replica theo traffic. | Drain request/connection. | Port, readiness, ingress/TLS. |
| **Queue worker** | Chạy lâu, nhận job. | Theo backlog/throughput. | Ngừng lấy job; hoàn tất hoặc requeue. | Idempotency, retry, visibility timeout. |
| **Scheduler** | Chạy lâu, phát sinh job theo lịch. | Thường cần leader election hoặc exactly-one scheduler theo thiết kế. | Ngừng phát job mới. | Tránh duplicate schedule. |
| **Migration** | Chạy xong rồi exit. | Thường một job được điều phối/khóa. | Không cắt ngang transaction tùy ý. | Schema lock, backup, rollback. |
| **Seed/bootstrap** | Chạy một lần có kết quả. | Không scale vô tội vạ. | Exit code phải đáng tin cậy. | Idempotent khi chạy lại. |
| **Database** | Chạy lâu, quản lý dữ liệu. | Theo cơ chế replication/cluster riêng. | Flush/checkpoint theo engine. | Volume, backup, upgrade, credentials. |
| **Metrics/log agent** | Chạy lâu, quan sát workload. | Theo host/pod/ứng dụng tùy kiến trúc. | Flush logs/metrics. | Quyền, dữ liệu nhạy cảm, mức cô lập. |

**Hỏi bốn câu trước khi gộp hai vai trò:**

1. Chúng có cùng kiểu **start–run–stop** và cùng chính sách retry không?
2. Chúng có cần **scale** độc lập không?
3. Chúng có cần **quyền, mạng, dữ liệu, tài nguyên** khác nhau không?
4. Khi một vai trò lỗi, có nên buộc vai trò kia chết/restart theo không?

Nếu đa số câu trả lời là “khác”, tách service/container thường giúp giảm coupling.

## 13. Vì sao web và worker thường nên là hai service?

Giả sử API xử lý request HTTP nhẹ nhưng worker thực hiện encode video hoặc gửi email.

Nếu chạy chung:

- Tăng số web replica có thể vô tình tăng số worker, dù queue không cần thêm năng lực.
- Tăng số worker theo backlog cũng tạo thêm listener HTTP/port, memory và attack surface không cần thiết.
- Worker CPU cao có thể làm latency API tăng.
- Worker crash có thể làm cả web process bị ảnh hưởng hoặc ngược lại.
- Restart/deploy phiên bản cho web có thể cắt job giữa chừng.

Nếu tách:

~~~mermaid
flowchart LR
    CL["HTTP clients"] --> WEB["web service<br/>replicas theo RPS"]
    WEB --> Q["Queue / broker"]
    Q --> WORK["worker service<br/>replicas theo backlog"]
    SCHED["scheduler<br/>leader/lock"] --> Q
    MIG["migration job<br/>exit 0"] --> DB["Database + volume"]
    WEB --> DB
    WORK --> DB
~~~

Web và worker có thể cùng source code và image build, nhưng dùng **command**, config, tài nguyên và policy khác nhau. **Tách runtime role không bắt buộc tạo một repository hoặc image riêng cho từng role.**

## 14. Dùng cùng một image, đổi command theo vai trò

Ví dụ ứng dụng có một CLI:

~~~text
python -u app.py web
python -u app.py worker
python -u app.py scheduler
python -u app.py migrate
~~~

Dockerfile dùng:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
USER 10001:10001
CMD ["python", "-u", "/app/app.py", "web"]
~~~

Compose có thể override command:

~~~yaml
services:
  web:
    image: example/app:1.0
    command: ["python", "-u", "/app/app.py", "web"]

  worker:
    image: example/app:1.0
    command: ["python", "-u", "/app/app.py", "worker"]

  scheduler:
    image: example/app:1.0
    command: ["python", "-u", "/app/app.py", "scheduler"]
~~~

Đây là **mẫu kiến trúc**; `example/app:1.0` không phải image build được từ bài này nếu chưa chuẩn bị source thực. Lab hoàn chỉnh ở mục sau sử dụng image tạo được.

### Vì sao cách này hữu ích?

- **Một artifact** được build, test, scan và gắn digest một lần.
- Chạy nhiều role nhất quán về dependency version.
- Cho phép tách quyền, environment, resource constraints và restart policy ở **service runtime**.
- Rollback cả một release có thể dùng cùng image digest; role nào cần rollback có thể quyết định riêng trong triển khai.

Không bắt buộc mọi role dùng chung image: nếu worker có CUDA/FFmpeg khổng lồ còn API chỉ cần runtime nhỏ, tách image hoặc dùng multi-stage targets khác nhau có thể tốt hơn về attack surface và kích thước.

## 15. Lệnh COMMAND/ENTRYPOINT trong Compose và CLI

Khi chọn vai trò bằng Compose:

| Mục | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| `command: ["python", "-u", "app.py", "worker"]` | Override CMD mặc định của image. | Dùng full argv nếu image không có ENTRYPOINT. |
| `entrypoint: [...]` | Override ENTRYPOINT image. | Có thể thay đổi cách CMD được xử lý; phải review kỹ. |
| `init: true` | Yêu cầu init tối giản khi Engine hỗ trợ. | Main application có thể không phải PID 1. |
| `stop_signal: SIGTERM` | Chọn signal dừng. | Phải khớp process/framework xử lý. |
| `stop_grace_period: 30s` | Thời gian chờ graceful shutdown. | Phải phù hợp deadline công việc. |
| `restart: on-failure` | Runtime restart khi process dừng lỗi, theo policy. | Không phải automatic retry toàn bộ nghiệp vụ. |
| `healthcheck` | Tín hiệu health theo probe. | Không mặc định khiến Docker Engine restart container unhealthy. |

Một anti-pattern là override `entrypoint` chỉ để chạy shell script rồi quên `exec`. Hãy xem:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' IMAGE:TAG
docker container inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' TEN_CONTAINER
~~~

Hai câu lệnh giúp so sánh cấu hình mặc định image với command cuối được áp dụng cho container.

## 16. Restart policy phải khớp bản chất long-running hay one-shot

Các chế độ thường dùng:

| Policy | Ý nghĩa khái quát | Phù hợp |
| --- | --- | --- |
| `no` (mặc định Docker khi không đặt) | Không tự restart sau khi process kết thúc. | Lab, job one-shot cần thấy exit status. |
| `on-failure` | Restart khi process thoát nonzero, có thể giới hạn số lần. | Một số worker/server cần tự phục hồi lỗi process. |
| `always` | Runtime cố gắng duy trì container chạy theo policy. | Long-running service khi đã có kiểm soát stop/recovery. |
| `unless-stopped` | Tương tự always nhưng tôn trọng trạng thái dừng thủ công theo semantics runtime. | Long-running service được quản lý bởi Engine. |

**One-shot job** như migration phải kết thúc `exit 0` khi thành công. Đừng gắn `restart: always` lên migration: Docker có thể chạy đi chạy lại job sau khi nó đã hoàn tất, gây rủi ro thay đổi dữ liệu.

**Worker** có thể cần restart khi process crash, nhưng restart container **không bảo đảm job không được xử lý trùng**. Queue delivery/ACK/idempotency phải được xử lý bởi ứng dụng/broker.

**HTTP server** nên có startup health/readiness, resource limits, stop grace; không chỉ dựa vào `restart: always` để che crash-loop do cấu hình sai.

## 17. Healthcheck và trạng thái process là hai trục khác nhau

Docker có thể báo:

~~~text
Up 2 minutes (healthy)
Up 2 minutes (unhealthy)
Exited (1)
~~~

Một container còn chạy có thể `unhealthy` nếu probe thất bại. Ngược lại, container không có HEALTHCHECK có thể `Up` nhưng API không trả request hợp lệ.

**Quan trọng:** Docker Engine độc lập không mặc định restart container chỉ vì `unhealthy`; một orchestration/controller bên ngoài có thể có chính sách riêng.

Khi chọn healthcheck:

- **Web:** kiểm tra endpoint nhẹ, không thay đổi dữ liệu; có thể xét readiness với dependency thiết yếu.
- **Worker:** có thể kiểm tra heartbeat/event loop hoặc tín hiệu tiến độ thực, không coi “queue hiện rỗng” là lỗi.
- **Scheduler:** kiểm tra service loop và leadership/tình trạng hoạt động theo thiết kế.
- **Migration/one-shot job:** dùng **exit code** thay vì bắt job phải healthy lâu dài.

Một web healthcheck local không chứng minh public TLS/ingress hoạt động, và một worker heartbeat không chứng minh từng job đã commit đúng.

## 18. Tác vụ một lần: migration và bootstrap khác server

Migration có dạng:

~~~text
start -> connect database -> acquire lock -> apply schema -> exit 0
                                               \-> exit !=0 nếu lỗi
~~~

Không nên gộp:

~~~sh
#!/bin/sh
python manage.py migrate
python manage.py runserver 0.0.0.0:8080
~~~

nếu hệ thống có nhiều web replica: mỗi replica có thể chạy migration khi start, tạo lock contention, race, quyền DB quá rộng và phức tạp hóa rollback.

Một pattern Compose phù hợp:

~~~yaml
services:
  migrate:
    image: example/app:1.0
    command: ["python", "manage.py", "migrate"]
    restart: "no"

  web:
    image: example/app:1.0
    command: ["gunicorn", "app.wsgi:application", "--bind", "0.0.0.0:8080"]
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

Đoạn trên là **mẫu về vòng đời**, không phải stack production hoàn chỉnh: database, credentials, backup và image thật cần được khai báo. `service_completed_successfully` trong Compose phiên bản hỗ trợ đợi job hoàn thành exit 0 **ở giai đoạn điều phối khởi động**; nó không bảo đảm migration an toàn nếu nhiều pipeline đồng thời deploy hoặc job không idempotent.

**Khuyến nghị:** Job schema chạy một lần theo **quy trình triển khai**, quyền DB tối thiểu cần thiết, locking có kiểm soát và backup/rollback. Đừng đặt migration trong Docker HEALTHCHECK hoặc request handler.

## 19. Scheduler khác queue worker như thế nào?

Một **scheduler** tạo công việc theo lịch; một **worker** lấy công việc và thực thi.

Nếu bạn chạy scheduler bên trong web startup:

~~~text
web replica 1 -> 08:00 tạo báo cáo
web replica 2 -> 08:00 tạo báo cáo lần hai
web replica 3 -> 08:00 tạo báo cáo lần ba
~~~

Khi scale web lên ba replica, cùng một lịch có thể phát ba job. Việc “chỉ cần 1 cron” không tự được Docker đảm bảo.

### Các cách tổ chức an toàn hơn

- Chạy scheduler như một **service riêng** với một replica trong môi trường đơn giản, nhưng hiểu rằng scale/restart nhiều instance có thể trùng job.
- Dùng leader election/distributed lock hoặc **scheduler có cơ chế điều phối đáng tin cậy** khi cần HA.
- Thêm idempotency key cho scheduled job để loại trùng do retry/failover.
- Cân nhắc scheduler ngoài Compose (CI job, orchestrator CronJob, managed scheduler) nếu cần lịch cố định và giám sát riêng.

**Một replica không tự bảo đảm exactly-once.** Restart, network partition hoặc thao tác tay vẫn có thể khiến nhiệm vụ chạy lặp; phải thiết kế idempotency ở cấp nghiệp vụ.

## 20. Quyền, mạng, dữ liệu và tài nguyên cũng giúp quyết định ranh giới

| Tiêu chí | Web | Worker | Scheduler | Migration |
| --- | --- | --- | --- | --- |
| Inbound network | Có HTTP port/ingress. | Thường không publish. | Thường không publish. | Không cần publish. |
| Outbound network | DB/cache/API. | Queue/DB/object storage. | Queue/DB tùy lịch. | Database schema. |
| Credentials | Quyền nghiệp vụ tối thiểu. | Quyền job/queue phù hợp. | Quyền enqueue/job. | Quyền DDL được cấp riêng. |
| Dữ liệu bền vững | Volume/DB/object store theo thiết kế. | Không lưu job chỉ trong writable layer. | Lịch/lock nằm ở store phù hợp. | Schema/DDL với backup/rollback. |
| Giới hạn tài nguyên | CPU/RAM theo RPS/latency. | Theo batch/CPU/IO. | Nhẹ nhưng có burst theo lịch. | Theo transaction/schema size. |
| Restart | Long-running recovery. | Long-running + job recovery. | Leader/idempotency. | Không restart vô hạn. |

**Không đưa docker.sock vào web/worker theo mặc định** để chúng tự tạo container; quyền truy cập Docker daemon có thể tương đương quyền cao trên host. Không chạy tất cả role bằng root hoặc chia sẻ một credential admin DB chỉ vì chúng cùng image.

Log nên đi ra stdout/stderr để Docker thu thập; dữ liệu cần tồn tại sau recreate phải nằm ở storage bền vững, không phải filesystem tạm container. Các role khác nhau có thể có **network/volume/secrets** riêng ngay cả khi dùng chung image.

## 21. Lab tự chứa: mục tiêu và cấu trúc

Bài thực hành sử dụng **Python standard library** và Docker Compose để mô phỏng bốn vai trò:

- **`web`:** HTTP server sống lâu, có endpoint `/health` và xử lý `SIGTERM` để dừng sạch.
- **`worker`:** tiến trình background phát heartbeat định kỳ và ngừng nhận việc khi có signal.
- **`bootstrap`:** one-shot job giả lập chuẩn bị ứng dụng, hoàn thành rồi `exit 0`.
- **`scheduler`:** role tùy chọn, chỉ bật qua Compose profile để cho thấy không nên scale lịch theo web.

**Một image, nhiều command**, nhưng **mỗi service có vòng đời riêng**. Lab không dùng database, queue hay secret thật; output chỉ là log console.

**Điều kiện:** Docker Engine local/lab dùng Linux containers; Docker Compose plugin có hỗ trợ `depends_on.condition: service_completed_successfully` và `init: true`; có thể pull `python:3.12-alpine`; host port **18091/tcp** còn trống. Không chạy lệnh trên remote production context.

~~~text
lifecycle001-lab/
├── Dockerfile
├── compose.yaml
├── app.py
├── health.py
└── .dockerignore
~~~

Các file này là **đầu vào do người học tự tạo trong thư mục lab**; worker đang soạn Markdown bài học và không tạo thêm file trong workspace module.

## 22. File `app.py`: các vai trò có vòng đời khác nhau

~~~python
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


stopping = threading.Event()


def on_stop(signum, _frame):
    print(f"signal={signum} pid={os.getpid()} draining", flush=True)
    stopping.set()


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return
        body = b"web-ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if self.path == "/health":
            return
        super().log_message(fmt, *args)


def web():
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.timeout = 0.5
    server.daemon_threads = True
    print(f"web-ready pid={os.getpid()} ppid={os.getppid()}", flush=True)
    try:
        while not stopping.is_set():
            server.handle_request()
    finally:
        server.server_close()
        print("web-stopped", flush=True)


def worker():
    print(f"worker-ready pid={os.getpid()} ppid={os.getppid()}", flush=True)
    while not stopping.is_set():
        print("worker-idle-heartbeat", flush=True)
        stopping.wait(3)
    print("worker-stopped-gracefully", flush=True)


def scheduler():
    print(f"scheduler-start pid={os.getpid()}", flush=True)
    while not stopping.wait(7):
        print("scheduler-tick-demo-only", flush=True)
    print("scheduler-stopped", flush=True)


def bootstrap():
    print(f"bootstrap-start pid={os.getpid()}", flush=True)
    time.sleep(2)
    print("bootstrap-completed-successfully", flush=True)
    # Không có server loop; hoàn tất là một trạng thái tốt.


role = sys.argv[1] if len(sys.argv) > 1 else "web"
if role == "web":
    web()
elif role == "worker":
    worker()
elif role == "scheduler":
    scheduler()
elif role == "bootstrap":
    bootstrap()
else:
    print(f"unknown role: {role}", file=sys.stderr)
    sys.exit(2)
~~~

### Đọc hành vi script

1. `web` chạy HTTP server trong foreground; thay vì `serve_forever()` kèm gọi `shutdown()` trực tiếp trong signal handler (có thể deadlock), lab dùng `handle_request()` với timeout 0,5 giây để vòng lặp định kỳ kiểm tra cờ dừng.
2. `worker` dùng `Event.wait(3)` thay vì `time.sleep(3)` thuần túy, nên có thể kết thúc sớm khi nhận SIGTERM.
3. `scheduler` chỉ in tick mô phỏng, **không phát job thật**; không coi đoạn này là thiết kế HA/exactly-once.
4. `bootstrap` thực hiện xong rồi trả exit code 0; Compose có thể dùng kết quả để gate các role dài hạn.
5. Cả bốn role cùng file/executable, nhưng **vòng đời không giống nhau**.

**Giới hạn của code lab:** `server.daemon_threads=True` giúp demo dừng gọn, nhưng không chứng minh mọi request dài được drain hoàn chỉnh. Production HTTP framework cần **graceful shutdown/drain có deadline**, chờ in-flight requests và xử lý các tác vụ đã bắt đầu một cách an toàn.

## 23. File `health.py`: healthcheck nhẹ cho web

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


try:
    with urlopen("http://127.0.0.1:8080/health", timeout=1.0) as resp:
        ok = resp.status == 200 and resp.read(16) == b"web-ok\n"
except (URLError, TimeoutError, OSError):
    ok = False

sys.exit(0 if ok else 1)
~~~

Probe chỉ gọi **web listener trong cùng container** và trả exit code, không tạo dữ liệu hay gọi dependency. Đây là một kiểm tra liveness/HTTP local đơn giản, **không chứng minh** mọi API nghiệp vụ sẵn sàng hoặc host port publish được truy cập từ ngoài.

Với worker và bootstrap, không tái sử dụng một healthcheck HTTP vốn chỉ thích hợp với web. Worker cần tín hiệu tiến độ/heartbeat có freshness phù hợp; one-shot job dùng exit status.

## 24. Dockerfile: một image có command mặc định rõ ràng

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY app.py health.py ./
USER 10001:10001

EXPOSE 8080/tcp
STOPSIGNAL SIGTERM

CMD ["python", "-u", "app.py", "web"]
~~~

File `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

Điểm cần nhận ra:

- `CMD` dùng exec form để process Python được Docker theo dõi trực tiếp nếu không có init.
- `USER` không phải root; port 8080 không cần quyền bind cổng đặc quyền.
- `EXPOSE` là metadata, không tự publish port.
- `STOPSIGNAL` chỉ định SIGTERM cho demo Linux; khi image được dùng với init wrapper, init sẽ forward tín hiệu theo cơ chế của nó.
- Image chứa cả ba file cần chạy các role; **không cài cron daemon, supervisor hoặc toolchain bổ sung**.

## 25. File `compose.yaml`: một image, bốn service

~~~yaml
name: lifecycle001demo

services:
  bootstrap:
    build: .
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "bootstrap"]
    restart: "no"

  web:
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "web"]
    ports:
      - "127.0.0.1:18091:8080"
    healthcheck:
      test: ["CMD", "python", "/app/health.py"]
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s
    stop_signal: SIGTERM
    stop_grace_period: 12s
    restart: "no"
    depends_on:
      bootstrap:
        condition: service_completed_successfully

  worker:
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "worker"]
    init: true
    stop_grace_period: 12s
    restart: "no"
    depends_on:
      bootstrap:
        condition: service_completed_successfully

  scheduler:
    image: lifecycle001-lab:1.0
    command: ["python", "-u", "app.py", "scheduler"]
    profiles: ["scheduler"]
    stop_grace_period: 12s
    restart: "no"
    depends_on:
      bootstrap:
        condition: service_completed_successfully
~~~

### Vì sao thiết kế này khớp mục tiêu?

| Service | Tiến trình chính được quản lý | Vòng đời và exit | Ghi chú |
| --- | --- | --- | --- |
| `bootstrap` | Python chạy `app.py bootstrap`. | Ngủ hai giây, báo hoàn tất rồi exit 0. | Không có healthcheck và không restart. |
| `web` | Python web (PID 1 nếu không bật init). | Long-running, đợi SIGTERM để dừng. | Publish local port, có healthcheck. |
| `worker` | Tiny init PID 1, Python worker là child. | Long-running, stop được forward để drain. | Không publish port, không dùng HTTP healthcheck. |
| `scheduler` | Python scheduler khi bật profile. | Long-running và chỉ tick demo. | Không khởi động mặc định, tránh nhân bản theo web. |

`depends_on.service_completed_successfully` điều phối **lúc khởi động** để bootstrap job hoàn tất trước web/worker; nó không tự bảo đảm các dependency hoạt động mãi sau đó.

**Không có một restart policy mặc định thích hợp cho tất cả:** Lab dùng `restart: "no"` để quan sát stop/exit rõ ràng và tránh workload tự sống lại khi daemon restart. Production cần chọn policy theo vai trò, SLO và hệ thống điều phối.

## 26. Lab bước 1 — preflight trước khi tạo tài nguyên

Trong thư mục `lifecycle001-lab` vừa tạo:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker compose version
docker ps -a --filter label=com.docker.compose.project=lifecycle001demo
docker image ls lifecycle001-lab
~~~

**Điều kiện an toàn:**

- Chỉ dùng daemon local/lab mà bạn được phép tạo/dừng container.
- Nếu project name `lifecycle001demo` đã được ai khác dùng, đổi `name:` và sử dụng tên mới nhất quán trong mọi lệnh.
- Cổng **18091 TCP** ở host phải trống; nếu bị chiếm, đổi host port ở `ports`.
- Nếu context trỏ tới remote production, không chạy lab trước khi chuyển sang Engine an toàn.

Đoạn lệnh với dấu `\` xuống dòng trong các phần sau dành cho Bash/Zsh; Windows PowerShell có thể viết mỗi lệnh Docker thành một dòng.

## 27. Lab bước 2 — build image và xác minh cấu hình

~~~bash
docker compose config
docker compose build
docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  lifecycle001-lab:1.0
~~~

Với image được build từ Dockerfile trên, `Entrypoint` thông thường là `null` và `Cmd` là:

~~~json
["python","-u","app.py","web"]
~~~

**Cần hiểu:** Một image có thể được tạo từ Dockerfile chứa default CMD cho web, nhưng khi Compose tạo worker, `command` ở service worker **override CMD**. Không cần build lại image cho từng role.

Lệnh `docker compose config` kiểm tra và chuẩn hóa cấu hình; nó không chứng minh process có chạy đúng, Dockerfile đã build hay stop signal được xử lý an toàn.

## 28. Lab bước 3 — chạy và phân biệt job hoàn tất với service lâu dài

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --timestamps --tail=40 bootstrap web worker
~~~

Kết quả dự kiến:

- `bootstrap` ở trạng thái `Exited (0)`, **đây là kết quả tốt** cho one-shot job.
- `web` ở trạng thái `Up`; khi healthcheck hoàn tất có thể chuyển `healthy`.
- `worker` vẫn `Up` và phát log `worker-idle-heartbeat` mỗi vài giây.
- `scheduler` **không chạy** vì profile không được bật.

Log có thể chứa:

~~~text
bootstrap-start pid=1
bootstrap-completed-successfully
web-ready pid=1 ppid=0
worker-ready pid=... ppid=...
worker-idle-heartbeat
~~~

**Các PID/PPID ở đây chỉ là ví dụ**, phụ thuộc init, namespace và runtime; không ép phải khớp số trong minh họa.

Nếu `docker compose up` báo lỗi về dependency/job và các service không start, kiểm tra `bootstrap` exit code/log trước. `service_completed_successfully` không giống `service_healthy` và không dùng healthcheck để “giữ job sống”.

## 29. Lab bước 4 — xác minh web thật và PID process

Trên host Linux/macOS:

~~~bash
curl -i http://127.0.0.1:18091/
curl -i http://127.0.0.1:18091/health
~~~

Trên Windows PowerShell:

~~~powershell
curl.exe -i http://127.0.0.1:18091/
~~~

Response dự kiến:

~~~text
HTTP/1.0 200 OK
web-ok
~~~

HTTP status line có thể khác chi tiết tùy Python/runtime, nhưng body `web-ok` và HTTP success mới quan trọng.

### Kiểm tra process chính

~~~bash
docker compose ps -q web
docker compose ps -q worker
docker compose exec web cat /proc/1/comm
docker compose exec worker cat /proc/1/comm
~~~

Diễn giải:

- `web` không bật `init: true`, nên PID 1 thường là Python web.
- `worker` bật `init: true`, PID 1 có thể là tiny init; Python worker có PID khác.

Đối chiếu với Docker inspect:

~~~bash
docker compose ps -q worker
docker container inspect --format '{{json .HostConfig.Init}}' CONTAINER_ID
docker top CONTAINER_ID
~~~

Thay `CONTAINER_ID` bằng ID worker lấy từ `docker compose ps -q worker`. Không dùng nguyên chữ placeholder. `docker top` hiển thị các process mà daemon quan sát, không cần image cài `ps`.

**Không suy ra “ứng dụng sai” chỉ vì worker không phải PID 1.** Init wrapper được cấu hình có chủ đích để forward tín hiệu/reap child; cần đo **hành vi stop thực**.

## 30. Lab bước 5 — dừng hai service và quan sát graceful shutdown

~~~bash
docker compose stop --timeout 12 web worker
docker compose ps -a
docker compose logs --timestamps --tail=50 web worker
~~~

Trong logs dự kiến có các dòng tương tự:

~~~text
signal=15 pid=... draining
web-stopped
worker-stopped-gracefully
~~~

Tín hiệu 15 trên Linux là `SIGTERM`. Với worker có tiny init, tín hiệu được forward tới process con theo khả năng của runtime. Vì lab không có job thực, nó có thể kết thúc nhanh trong khoảng grace.

### Kiểm tra exit status

~~~bash
docker container inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  CONTAINER_ID
~~~

Docker Compose/daemon có thể giữ container ở trạng thái `exited` để inspect sau stop. Exit code có thể là 0 nếu process xử lý SIGTERM và thoát bình thường theo code; hãy lấy **kết quả thực** thay vì giả định mọi framework đều exit 0.

**Quan trọng:** Lab minh họa signal handling, không thay thế bài kiểm tra drain request/job dài. Production cần đo thời gian xử lý chậm nhất, timeout của load balancer/orchestrator và cơ chế job ACK.

## 31. Lab bước 6 — bật scheduler khi cần, không scale theo web

Scheduler demo nằm trong profile:

~~~bash
docker compose --profile scheduler config --services
docker compose --profile scheduler up -d scheduler
docker compose --profile scheduler logs --tail=20 scheduler
~~~

Sau vài chu kỳ, log có thể hiện:

~~~text
scheduler-start pid=1
scheduler-tick-demo-only
~~~

**Không chạy `docker compose up --scale scheduler=3` để “tăng hiệu năng” cho scheduler thật** nếu chưa có leader election/lock/idempotency. Nhiều instance có thể tạo duplicate job trên cùng một lịch.

Tại sao scheduler chỉ bật khi muốn?

- Đôi khi lịch được quản lý bởi platform bên ngoài (CronJob/managed scheduler).
- Có môi trường CI chỉ cần API/worker, không muốn phát job theo giờ.
- Một service nhận HTTP traffic có thể scale nhưng scheduler cần quy tắc leader riêng.

## 32. Lab bước 7 — thử one-shot job mà không tạo thêm service lâu dài

Bạn có thể chạy role bootstrap như một **one-off container** dựa trên image cùng phiên bản:

~~~bash
docker compose run --rm --no-deps \
  bootstrap python -u app.py bootstrap
~~~

Kết quả dự kiến:

~~~text
bootstrap-start pid=1
bootstrap-completed-successfully
~~~

Lệnh `docker compose run` tạo một container tạm cho tác vụ, không biến `web` hay `worker` thành job one-shot. `--no-deps` phù hợp vì demo bootstrap không cần dependency.

### Vì sao chạy lại migration thật không đơn giản như lab?

Lab bootstrap chỉ in log và ngủ hai giây. Migration production có thể thay schema/data; chạy lại phải có:

- Schema/version lock và tính idempotent.
- Backup/rollback strategy.
- Điều phối không tạo nhiều migration cạnh tranh.
- Quyền DB DDL được cấp riêng.
- Exit code và log đủ để CI xác định thành công/thất bại.

Không tự động chạy `docker compose run migrate` nhiều lần trên production chỉ để thử vòng đời.

## 33. Lab bước 8 — dọn sạch đúng project

Trước khi xóa, kiểm tra:

~~~bash
docker compose --profile scheduler ps -a
docker ps -a --filter label=com.docker.compose.project=lifecycle001demo
~~~

Nếu project đúng do bạn tạo:

~~~bash
docker compose --profile scheduler down
~~~

Lệnh này dừng/xóa các container và network thuộc project theo cấu hình, **không tự xóa named volume** trừ khi yêu cầu `-v`. Lab không dùng volume dữ liệu.

Không dùng `docker system prune -a --volumes` hoặc `docker rm -f` trên các ID không xác minh. Image `lifecycle001-lab:1.0` có thể giữ để chạy lại; nếu thật sự muốn gỡ, kiểm tra trước xem container khác có dùng hay không rồi gỡ đúng tag.

## 34. Scale đúng vai trò, tránh xung đột host port

Compose có thể tạo nhiều replica service trên Docker Engine local với các giới hạn nhất định:

~~~bash
# Chỉ là ví dụ cho worker demo idempotent, không có job thật.
docker compose up -d --scale worker=3
docker compose ps -a
~~~

Chạy ba worker tạo ba consumer loops độc lập. **Việc này hợp lý cho queue worker thật chỉ khi broker/queue hỗ trợ xử lý concurrent và ứng dụng có idempotency.**

Ngược lại, `web` của lab có mapping:

~~~yaml
ports:
  - "127.0.0.1:18091:8080"
~~~

Scale `web=3` trên cùng host với **cùng fixed host port** sẽ xung đột: một địa chỉ host/port/protocol không thể được ba container tự bind độc lập như nhau. Với web nhiều replica, dùng reverse proxy/load balancer, dynamic host port hoặc backend/orchestrator có cơ chế service discovery/ingress phù hợp.

Sau ví dụ worker, có thể giảm về một:

~~~bash
docker compose up -d --scale worker=1
~~~

**Không dùng `container_name` cố định** nếu định scale một service qua Compose: một tên container duy nhất cũng là ràng buộc cản scaling.

## 35. Failure model: khi một vai trò lỗi thì sao?

| Sự cố | Nếu gộp chung container | Nếu tách service |
| --- | --- | --- |
| Worker crash, web còn tốt | Supervisor phải phát hiện và quyết định cả container có lỗi không. | Worker có thể restart riêng, web tiếp tục xử lý request. |
| Web phải rollout phiên bản mới | Có thể gián đoạn worker/job cùng container. | Rollout web độc lập với worker theo kế hoạch. |
| Migration fail | Shell script có thể bỏ qua exit code và vẫn start web. | Job thất bại rõ ràng; gating theo exit 0 nếu triển khai đúng. |
| Scheduler phát job trùng | Khó scale web mà không nhân scheduler. | Lãnh đạo/lock/rule scheduler tách riêng. |
| Worker cần gấp đôi CPU | Tăng tài nguyên cho cả container/role. | Áp limits và scale worker độc lập. |
| Process phụ chết nhưng PID1 vẫn sống | Container có thể báo Up sai tín hiệu. | Nếu vai trò chính chết, container của nó có thể exited; healthcheck riêng. |

Tách container cải thiện **isolation theo vòng đời và trách nhiệm**, nhưng **không tự cung cấp HA**. Một database đơn instance vẫn là điểm lỗi; worker không có idempotency vẫn có thể duplicate job; scheduler chỉ một replica vẫn có downtime.

## 36. Case study: API và consumer cùng container gây mất job

Một hệ thống có startup script:

~~~sh
#!/bin/sh
python api.py &
python consumer.py &
wait
~~~

Khi rolling restart API, container bị stop, consumer đang xử lý job dài bị dừng cùng lúc. Broker có thể giao lại job, nhưng code không có idempotency, dẫn đến gửi email/thanh toán hai lần.

**Phân tích:**

1. Web và consumer có **lý do restart khác nhau**, nhưng bị gộp vòng đời.
2. Wrapper không làm rõ khi một child crash thì container nên sống hay chết.
3. `wait` không bảo đảm consumer ACK/cleanup đúng.
4. Restart policy của container không thay thế được job delivery semantics.

**Thiết kế lại:**

- Cùng image nhưng tách `web` và `worker` trong Compose.
- Web dùng readiness/drain HTTP.
- Worker xử lý SIGTERM: ngừng poll, commit job hoặc requeue.
- Broker có visibility timeout/ack rules, job có idempotency key.
- Đặt stop grace dựa trên duration job thực và có phương án cho job dài hơn deadline.

**Bằng chứng thành công:** Restart web không buộc worker dừng; scale worker không mở thêm HTTP listener; job retry không tạo side effect trùng.

## 37. Case study: cron nhúng vào web tạo ba báo cáo giống nhau

Một backend khởi tạo `cron.start()` trong code web khi server bắt đầu. Khi traffic tăng, Compose scale web lên ba container.

Đến 08:00:

~~~text
web-1 -> enqueue monthly-report
web-2 -> enqueue monthly-report
web-3 -> enqueue monthly-report
~~~

**Không thể sửa bằng healthcheck** vì cả ba web replica đều healthy và thực hiện đúng code. Vấn đề là **phạm vi sở hữu scheduler**.

**Giải pháp:**

- Di chuyển scheduler ra service/job riêng.
- Thiết kế leader/lock theo thời điểm và key công việc khi cần HA.
- Trên queue, thêm unique/idempotency key `report:YYYY-MM`.
- Đo số lịch đã phát và số job thực hiện; phát hiện duplicate qua metrics.

Không dùng `sleep`/delay ngẫu nhiên để làm các replica “lệch lịch” như giải pháp chống trùng tin cậy.

## 38. Case study: wrapper chạy shell làm mất SIGTERM

Một Dockerfile:

~~~dockerfile
CMD node server.js
~~~

Khi dừng bằng `docker stop`, Node.js không nhận đúng SIGTERM vì shell có thể trở thành tiến trình chính. Sau grace period Docker phải dừng cưỡng bức, khiến request đang xử lý bị cắt.

**Cải thiện:**

~~~dockerfile
CMD ["node", "server.js"]
~~~

Nếu cần wrapper:

~~~sh
#!/bin/sh
set -eu
exec node /app/server.js
~~~

Ứng dụng Node cũng cần listener cho SIGTERM và logic đóng HTTP server/connection pool phù hợp. **Exec form giúp signal delivery đúng hơn nhưng không tự tạo graceful shutdown logic.**

Kiểm chứng bằng `docker top`, logs khi stop, exit status và request chậm thực tế, không chỉ nhìn Dockerfile.

## 39. Case study: migration trong startup của mọi web replica

Một tổ chức thiết lập:

~~~text
entrypoint.sh:
  run database migrations
  start web server
~~~

Khi deployment scale 6 web replicas, cả 6 có thể cùng thử migration. Một số migration bị lock hoặc tranh chấp, một số container bị restart, thời gian khởi động khó dự đoán.

**Cần thay đổi:**

- Di chuyển migration thành job riêng trong pipeline.
- Chọn cơ chế lock/schema version để ngăn chạy đồng thời.
- Đợi exit 0 trước khi chuyển sang rollout web bằng điều phối phù hợp.
- Tách DB credentials cho migration khỏi web thông thường.
- Có kế hoạch rollback/forward-compatible schema khi triển khai nhiều version đồng thời.

`service_completed_successfully` có thể giúp điều phối trong Compose, nhưng **không giải quyết** race giữa hai pipeline hoặc hai project Compose khác nhau; ứng dụng migration vẫn cần kiểm soát concurrency ở cấp database/deploy.

## 40. Xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra/sửa |
| --- | --- | --- |
| Container `Exited (0)` ngay sau start, web không chạy | Script mở server bằng `&` rồi thoát hoặc dùng daemon mode. | Xem `Config.Cmd/Entrypoint`, logs; chạy foreground/`exec`. |
| Container `Up` nhưng API process đã chết | PID1 đang là `tail`/supervisor không giám sát đúng. | `docker top`, healthcheck, thiết kế lại main process. |
| `docker stop` mất đúng grace period rồi bị kill | Shell không truyền SIGTERM hoặc app không xử lý signal. | Dùng exec form/`exec`, signal handler, kiểm tra stop logs. |
| Exit 137 | Có thể bị SIGKILL/OOM. | `docker inspect .State.OOMKilled`, events, memory, logs. |
| Exit 143 | Có thể termination do SIGTERM. | Xác minh hành động stop/signal và application logs. |
| Nhiều zombie process | Parent không `wait()` child, PID1 reaping không phù hợp. | Đo process tree, sửa child handling, cân nhắc `--init`. |
| Worker không dừng sạch | Poll loop/blocking I/O không có timeout hoặc không xử lý SIGTERM. | Thêm deadline, stop flag, ACK/requeue và đủ grace. |
| Migration chạy lặp mỗi lần web start | Đặt migration trong entrypoint web. | Tách one-shot job và kiểm soát idempotency. |
| Scheduler phát job trùng khi scale web | Scheduler được nhúng trong mỗi web replica. | Tách scheduler, leader election/lock và idempotency. |
| Web và worker cùng image nhưng gọi sai role | Compose `command` override không đúng hoặc image có ENTRYPOINT. | Inspect image/container CMD/ENTRYPOINT, chạy trực tiếp role CLI. |
| Healthcheck web áp vào worker luôn unhealthy | Worker không chạy HTTP listener. | Probe theo vai trò, không sao chép healthcheck không phù hợp. |
| Compose startup bị chặn bởi bootstrap | Job exit nonzero hoặc dependency chưa hoàn tất. | `docker compose logs bootstrap`, `ps -a`, exit code. |
| `restart: always` làm migration chạy nhiều lần | Restart policy trái bản chất one-shot job. | Dùng `restart: "no"`, quản lý retry có kiểm soát ở deploy. |
| Worker bị duplicate processing sau crash | Queue at-least-once và ACK/idempotency chưa đúng. | Dùng transaction/idempotency key, retry-safe handler. |
| Scale web lỗi bind port | Nhiều replica cùng cố bind fixed host port. | Reverse proxy/ingress hoặc dynamic host ports. |
| Worker chứa nhiều child process ngẫu nhiên không được thu hồi | Parent không quản lý child. | Reaping, init/supervisor, kiểm tra process tree. |
| Không thấy logs | Ứng dụng ghi ra file nội bộ hoặc buffer stdout. | Log stdout/stderr, unbuffered mode, log driver. |
| Container healthy nhưng người dùng không vào được | Health local không kiểm tra host publish/ingress. | Test từ đúng client, DNS/TLS/ports/network. |
| Thay `stop_grace_period` nhưng vẫn thấy giá trị cũ | Container chưa được recreate. | `docker compose config`, `up -d`, inspect đúng container mới. |
| Một role cần quyền DDL rộng ảnh hưởng web | Dùng chung credentials vì chung image. | Cấp secret/identity riêng theo service. |

### Quy trình debug theo thứ tự

1. `docker context show` để tránh thao tác nhầm daemon.
2. `docker compose ps -a`: dịch vụ nào running/exited; exit code là gì?
3. `docker compose logs SERVICE`: chương trình có thật sự start đúng role không?
4. Inspect `Config.Entrypoint`/`Config.Cmd` và `docker top`: process chính là ai?
5. Kiểm tra `SIGTERM`, stop grace, init/supervisor và phản ứng shutdown.
6. Kiểm tra health/status **theo từng vai trò**, không áp health HTTP cho job/scheduler.
7. Xem restart policy, depends_on condition, resource limits và các trục vận hành độc lập.
8. Khi sửa, recreate service phù hợp và kiểm chứng lại với request/job thật.

## 41. Những anti-pattern cần tránh

- **Dùng `tail -f /dev/null` để che một process chính đã chết.**
- **Chạy API, database và worker cùng container** chỉ vì tất cả dùng cùng ngôn ngữ.
- **Chạy migration trong HEALTHCHECK** hoặc trong mỗi web replica startup.
- **Để cron/scheduler chạy trên từng replica web** khi lịch chỉ cần phát một job.
- **Áp `restart: always` cho tác vụ hoàn tất rồi exit 0** mà không xét lặp side effect.
- **Coi `--init` là bộ quản lý/khởi động lại mọi child process**.
- **Bật `--privileged` hoặc mount docker.sock để cứu process lỗi** thay vì xử lý lifecycle.
- **Scale role theo host port cố định** mà không thiết kế load balancing.
- **Giữ dữ liệu cần bền vững trong writable layer của container** và kỳ vọng sẽ còn sau recreate.
- **Đồng nhất `running`/`healthy` với mọi dependency và nghiệp vụ đã chính xác**.

### Khi nào không nên tách quá mức?

Tách process thành service riêng tạo chi phí network, deployment, versioning và observability. Một master/worker model của HTTP server hoặc helper có vòng đời phụ thuộc hoàn toàn có thể nằm trong một container nếu:

1. Chúng có **cùng trách nhiệm và chu kỳ release**.
2. Process chính quản lý child và tín hiệu đúng.
3. Không cần scale/quyền/tài nguyên riêng.
4. Khi child lỗi, cơ chế fail/restart rõ ràng và được test.

Mục tiêu là **ranh giới vận hành đơn giản, dễ dự đoán**, không phải nhiều container nhất có thể.

## 42. Bài tập tự kiểm tra

**Câu 1.** Docker container có được phép có nhiều hơn một process không?

*Gợi ý:* Có. Một service như Nginx/Gunicorn có thể có master và workers. Nguyên tắc là một trách nhiệm vận hành chính.

**Câu 2.** Script chạy `python server.py &` rồi kết thúc sẽ ảnh hưởng gì?

*Gợi ý:* Process chính có thể thoát, làm container exited; không nên daemonize service chính trong Docker.

**Câu 3.** Vì sao exec-form CMD thường giúp ứng dụng nhận SIGTERM tốt hơn shell-form?

*Gợi ý:* Tránh lớp `/bin/sh -c` không tự chuyển tín hiệu tới child.

**Câu 4.** `--init`/`init: true` có tự restart worker bị crash không?

*Gợi ý:* Không. Tiny init chủ yếu forward signal và reap child; restart là policy/controller hoặc supervisor riêng.

**Câu 5.** Nếu PID 1 chạy `tail -f /dev/null` còn web process đã chết, Docker `ps` có thể báo gì?

*Gợi ý:* Container vẫn `Up`, tín hiệu sai về health ứng dụng.

**Câu 6.** Điều gì khác nhau giữa web server và migration job thành công?

*Gợi ý:* Web phải chạy lâu; migration phải **kết thúc exit 0** khi hoàn tất.

**Câu 7.** Muốn web chỉ start sau migration exit 0 trong Compose, điều kiện nào phù hợp?

*Gợi ý:* `service_completed_successfully`, khi Compose hỗ trợ.

**Câu 8.** Có nên gắn `restart: always` cho one-shot migration job không?

*Gợi ý:* Thường không; có thể chạy lại side effects không mong muốn.

**Câu 9.** Vì sao web và worker dù dùng chung image vẫn nên có hai service?

*Gợi ý:* Vòng đời, scaling, restart, tài nguyên, quyền và failure domain khác nhau.

**Câu 10.** Nếu web scale ba replica và mỗi replica có scheduler nội bộ, rủi ro gì?

*Gợi ý:* Duplicate scheduled jobs; cần tách và có locking/idempotency.

**Câu 11.** Worker bị SIGTERM khi đang xử lý một job. Chỉ exit 0 ngay có đủ an toàn không?

*Gợi ý:* Không. Cần hoàn tất/rollback/requeue và ACK đúng thời điểm; job nên retry-safe.

**Câu 12.** `docker stop --time 20` và `stop_signal: SIGTERM` điều khiển cùng một thứ?

*Gợi ý:* Không. Một cái là thời gian chờ, một cái là loại tín hiệu.

**Câu 13.** Worker có `init: true` nhưng không phải PID 1. Có phải lỗi không?

*Gợi ý:* Không. Init được chủ động đặt làm PID 1, worker là child được quản lý.

**Câu 14.** Container có healthcheck là `healthy` có chứng minh host networking và ingress hoạt động không?

*Gợi ý:* Không. Healthcheck local không thay thế end-to-end monitoring.

**Câu 15.** Vì sao scale web cùng host port `18091:8080` không đơn giản chạy được ba replica?

*Gợi ý:* Các replica tranh chấp một host IP/port/protocol; cần cơ chế ingress phù hợp.

**Câu 16.** Mọi thành phần phụ có cần tách thành một container riêng không?

*Gợi ý:* Không. Nếu cùng trách nhiệm/vòng đời và được process chính quản lý tốt, multi-process trong một container vẫn hợp lý.

## 43. Checklist khi container hóa ứng dụng

- [ ] Đã mô tả rõ **vai trò chính** của mỗi container và trạng thái kết thúc bình thường.
- [ ] Process chính là workload thực, không phải shell giữ chỗ, `tail` hay launcher thoát sớm.
- [ ] `CMD`/`ENTRYPOINT` dùng exec form hoặc wrapper có `exec`/signal forwarding phù hợp.
- [ ] Không chạy dịch vụ chính ở background rồi để launcher kết thúc.
- [ ] SIGTERM được ứng dụng xử lý và stop grace có cơ sở dựa trên request/job deadline.
- [ ] Nếu có child process, parent reaps đúng; cân nhắc init tối giản khi cần.
- [ ] Hiểu `--init` không phải supervisor hay cơ chế auto-restart mọi child.
- [ ] Web, worker, scheduler, migration được phân tách nếu vòng đời/scale/quyền khác nhau.
- [ ] One-shot job báo **exit 0/khác 0** đúng và không bị restart vô hạn.
- [ ] Scheduler có cơ chế tránh duplicate khi có HA/scale/restart.
- [ ] Worker có retry/backoff/ACK/idempotency để xử lý crash và giao lại job.
- [ ] Mỗi role có CPU/RAM/secret/network/storage/healthcheck phù hợp, không cấp quyền thừa.
- [ ] Dữ liệu cần giữ qua recreate dùng volume, database hoặc object storage thích hợp.
- [ ] Log đi stdout/stderr, không giấu lỗi process phụ trong một process giữ chỗ.
- [ ] Hiểu sự khác nhau giữa `running`, `healthy`, `ready` và thành công nghiệp vụ.
- [ ] Đã test `docker stop`, crash, startup race, container recreate và rollout role độc lập.
- [ ] Nếu scale web, host port/service discovery/ingress hỗ trợ nhiều replicas.
- [ ] Image và command được kiểm chứng bằng `inspect`, process tree và log/runtime test.
- [ ] Docker context đã được kiểm tra trước mọi lệnh tạo/dừng/xóa.
- [ ] Không sử dụng `--privileged`, docker.sock hoặc secret admin để lách vấn đề lifecycle.

## 44. Tổng kết

**Container hóa ứng dụng không chỉ là “đưa mã vào Dockerfile” mà còn là thiết kế vòng đời vận hành có thể quan sát và kiểm soát.** Docker theo dõi process chính được xác định bởi ENTRYPOINT/CMD, dùng exit status để xác định container đã kết thúc và gửi stop signal cho process chính khi cần dừng.

Chọn đúng process foreground, dùng exec form hoặc wrapper truyền tín hiệu đúng, xử lý SIGTERM/graceful shutdown và thu hồi child processes sẽ giúp container hoạt động dễ dự đoán. **Một container có thể có nhiều process**, nhưng mỗi container nên có một **trách nhiệm vận hành chính**.

Web/API, worker, scheduler và migration thường cần **scale, quyền, tài nguyên, restart và stop semantics khác nhau**. Chúng có thể chia sẻ một image và codebase, nhưng nên được biểu diễn thành các service hoặc job riêng khi vòng đời khác nhau. Docker Compose giúp cấu hình các role, còn tính đúng đắn của dữ liệu, ACK/idempotency, HA và khả năng phục hồi sau dependency outage vẫn cần được thiết kế ở cấp ứng dụng/hạ tầng.

Quy trình đáng nhớ: **xác định vai trò → chọn main process → thiết kế startup/stop/exit → tách vòng đời độc lập → gán policies thích hợp → thử signal/crash/recreate → kiểm tra từ client và job thật**. Đây là nền tảng để vận hành Docker Engine, BuildKit và Compose một cách an toàn, rõ ràng và có thể mở rộng.

## Tài liệu tham khảo chính thức

- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/): areas of concern, một service/container, wrapper và `--init`.
- [Docker Docs — Dockerfile ENTRYPOINT và CMD](https://docs.docker.com/reference/dockerfile/): exec/shell form, signal handling, CMD/ENTRYPOINT override, `STOPSIGNAL`.
- [Docker Docs — JSONArgsRecommended build check](https://docs.docker.com/reference/build-checks/json-args-recommended/): vì sao exec form giảm lỗi signal forwarding.
- [Docker Docs — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): tín hiệu dừng, grace period và buộc kết thúc.
- [Docker Docs — docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/): gửi SIGKILL hoặc tín hiệu tùy chọn.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policy và semantics vòng đời container.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `command`, `entrypoint`, `init`, `restart`, `stop_grace_period`, `profiles`.
- [Docker Docs — Control startup order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.service_completed_successfully` và `service_healthy`.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service DNS/network và phạm vi host port.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): exit code, state và cấu hình process.
- [Docker Docs — docker container top](https://docs.docker.com/reference/cli/docker/container/top/): xem process đang chạy trong container.
- [Docker Docs — Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): bật service tùy chọn theo profile.
