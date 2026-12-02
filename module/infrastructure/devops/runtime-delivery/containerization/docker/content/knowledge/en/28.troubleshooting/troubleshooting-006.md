# Container thoát ngay do lệnh chạy, cấu hình hoặc thiếu phụ thuộc

Bạn chạy `docker run -d ...` hoặc `docker compose up -d`, Docker trả về container ID và trạng thái thoáng qua là `Started`, nhưng vài giây sau container xuất hiện ở trạng thái `Exited`. Thử `docker start` lại cũng chỉ khiến nó thoát ngay. Có phải Docker Engine hỏng, image lỗi hay ứng dụng chết?

**Không thể kết luận chỉ từ chữ “Exited”.** Container chạy một tác vụ một lần rồi kết thúc thành công cũng sẽ thoát. Một HTTP server chạy lâu dài có thể thoát vì thiếu biến cấu hình, sai `CMD`/`ENTRYPOINT`, không tìm thấy executable, thiếu thư viện runtime, bị từ chối quyền truy cập volume, kết nối database quá sớm hoặc bị kernel kill do hết bộ nhớ. Mỗi nguyên nhân cần **bằng chứng và cách khắc phục khác nhau**.

Trong chương **Sự cố và chẩn đoán** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài học tập trung vào việc **chẩn đoán container thoát ngay do lệnh chạy, cấu hình hoặc thiếu phụ thuộc**, trên nền tảng Docker Engine, image, Dockerfile, mạng, volume, BuildKit và Compose. Mục tiêu là tìm **điểm gây thoát đầu tiên** bằng logs, exit code và cấu hình hiệu lực; không che lỗi bằng restart loop, `sleep infinity` hoặc cấp quyền `--privileged`.

**Nguyên tắc:** xác định *container có được thiết kế để chạy lâu dài hay không* trước, sau đó kiểm tra *đã chạy được process chính chưa*, *ứng dụng đã parse cấu hình chưa* và *các phụ thuộc có sẵn sàng tại thời điểm khởi động hay chưa*.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt container **thoát bình thường (exit 0)** và container **thoát bất thường**; biết `Exited` là một trạng thái vòng đời, không tự là lỗi.
2. Thu thập đúng chứng cứ bằng `docker ps -a`, `docker logs`, `docker inspect`, `docker events` và các lệnh tương ứng của Docker Compose.
3. Phân tích ảnh hưởng của `ENTRYPOINT`, `CMD`, `command:`, `entrypoint:`, shell form, exec form, working directory và vai trò PID 1.
4. Nhận diện lỗi `executable file not found`, `permission denied`, `exec format error`, shebang/CRLF và dynamic linker/shared libraries.
5. Chẩn đoán lỗi environment/secrets, cấu hình không hợp lệ, quyền đọc/ghi và lỗi xác thực từ dependency bên ngoài.
6. Phân biệt **dependency đã start** với **dependency đã ready**, hiểu service DNS, healthcheck, `depends_on` và startup retries.
7. Nhận diện các tín hiệu của OOM kill, exit code do signals, disk/volume permissions và các lỗi xảy ra **trước khi process chạy**.
8. Dùng restart policy đúng mục đích mà không che nguyên nhân crash hoặc gây retry storm.
9. Thực hành một lab tự chứa có cả ca thoát hợp lệ, thiếu cấu hình và sai thời điểm kết nối dependency.
10. Viết runbook gồm hiện tượng, bằng chứng, giả thuyết, phép thử, sửa lỗi và bước xác minh sau sửa.

## 1. Container chạy gì thì kết thúc theo vòng đời của tiến trình chính

Docker quản lý một container xoay quanh **tiến trình chính** của nó. Khi tiến trình đó kết thúc, container chuyển sang trạng thái kết thúc; Docker không tự giữ nó running chỉ vì có cổng được `EXPOSE`, có network hay có image đẹp.

~~~mermaid
flowchart TD
    A["docker run / compose up"] --> B["Engine tạo và start container"]
    B --> C{"Tiến trình chính có chạy được?"}
    C -->|Không| D["Lỗi tạo process / exec / mount / runtime"]
    C -->|Có| E{"Lệnh có thiết kế kết thúc?"}
    E -->|Có| F["Exit code 0 hoặc kết quả one-off"]
    E -->|Không| G{"Ứng dụng khởi tạo thành công?"}
    G -->|Không| H["Config / dependency / permission / runtime error"]
    G -->|Có| I["Running: phục vụ hoặc tiêu thụ jobs"]
    I --> J{"Nhận stop / crash / OOM?"}
    J -->|Có| K["Exit / restarting / killed"]
~~~

### 1.1. Exited (0) là thành công trong nhiều trường hợp

Ví dụ:

~~~bash
docker run --name exit-lab-once alpine:3.21 sh -c 'echo task-complete'
docker ps -a --filter name=exit-lab-once
docker logs exit-lab-once
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exit-lab-once
~~~

Kỳ vọng:

~~~text
task-complete
exited 0
~~~

Image Alpine chỉ thực thi `echo` rồi shell thoát; đây là **hành vi đúng** của một one-off command. Nếu bạn muốn HTTP server chạy liên tục, `CMD` phải khởi động server ở foreground. Nếu bạn muốn migration job hoàn thành rồi thoát với exit code 0, **không cần** giữ container chạy vô hạn.

Sau lab:

~~~bash
docker rm exit-lab-once
~~~

**Chú ý:** ví dụ sử dụng tên container cố định, nên chỉ chạy nếu tên chưa bị sử dụng. Nếu đã có container cùng tên, **không xóa container hiện có** để chạy thử; chọn tên lab khác.

### 1.2. Exited khác Restarting, Created và Unhealthy

| Trạng thái/hiện tượng | Ý nghĩa | Hướng xem tiếp |
| --- | --- | --- |
| `Exited (0)` | Process chính kết thúc với mã 0 | Kiểm tra đây có phải batch/one-off không |
| `Exited (1)` hoặc mã khác 0 | Process có thể báo lỗi ứng dụng | Logs, config, traceback, `State.Error` |
| `Restarting` | Restart policy đang khởi động lại process/container | Restart count, logs theo timestamp |
| `Created` | Container được tạo nhưng chưa chạy thành công | Engine/runtime error, mount, exec |
| `Running` | Process chính đang tồn tại | Chưa chứng minh ứng dụng có phục vụ/ready |
| `Unhealthy` | Healthcheck liên tục thất bại theo điều kiện | Health log, endpoint, phụ thuộc |
| `OOMKilled=true` | Engine ghi nhận container bị OOM kill | Memory events/limits, workload, host |

Container vẫn `running` nhưng ứng dụng chính bị kẹt cũng là lỗi cần chẩn đoán, song không giống ca `Exited`. **HEALTHCHECK thất bại không mặc nhiên làm Docker Engine restart container**; việc restart khi unhealthy cần giải pháp giám sát/điều phối riêng theo môi trường.

### 1.3. Ba câu hỏi phân loại nhanh

1. **Process đó có nên chạy liên tục không?** HTTP server/queue consumer thường có; migration/batch/`echo` thì không.
2. **Có log từ process chính không?** Nếu không, khả năng lỗi xảy ra trước khi ứng dụng chạy (executable/mount/entrypoint/runtime) cần được xem xét.
3. **Exit code, OOMKilled và State.Error thực tế là gì?** Chúng giúp phân nhóm nguyên nhân nhưng không tự chứng minh root cause.

## 2. Bộ lệnh chẩn đoán ban đầu: đọc trước, sửa sau

Đừng xóa container ngay khi nó thoát. Giữ lại metadata, logs và thời điểm chạy để xác định lỗi:

~~~bash
docker context show
docker ps -a
docker logs --timestamps --tail 200 CONTAINER_NAME
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' CONTAINER_NAME
docker inspect --format '{{.State.Error}}' CONTAINER_NAME
docker inspect --format '{{.State.StartedAt}} {{.State.FinishedAt}}' CONTAINER_NAME
~~~

Thay `CONTAINER_NAME` bằng container **bạn sở hữu và đã xác định**. Trên Docker Desktop hoặc remote context, phải xác định đúng Docker Engine trước; `docker ps` chỉ có thể hiện containers đang chạy, nên muốn tìm container đã thoát phải dùng `-a`.

### 2.1. Lấy lệnh thực tế mà container nhận

~~~bash
docker inspect --format '{{json .Config.Entrypoint}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Cmd}}' CONTAINER_NAME
docker inspect --format '{{.Config.WorkingDir}} {{.Config.User}}' CONTAINER_NAME
docker inspect --format '{{.Image}}' CONTAINER_NAME
~~~

Các trường này cho biết container có cố chạy shell, binary hay script không, cwd và user gì. Chúng phản ánh cấu hình của **container đã tạo**, có thể **khác** Dockerfile hiện đang nằm trong repository nếu image được rebuild hoặc Compose command override.

Nếu cần đối chiếu image:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}}' IMAGE_REF
docker image inspect --format '{{json .Config.Cmd}}' IMAGE_REF
~~~

Khi kiểm tra, đừng chỉ nhìn Dockerfile trên laptop; dữ liệu thực cần là **image ID/digest và config của container đang lỗi**.

### 2.2. Logs có thể rỗng dù container khởi động thất bại

`docker logs` đọc stdout/stderr được Docker logging driver giữ lại theo cấu hình. Nếu lỗi xảy ra **trước khi PID 1 được exec**, chẳng hạn binary không tồn tại, entrypoint không có quyền thực thi, mount không tạo được hoặc runtime thất bại, ứng dụng có thể **chưa bao giờ in log**.

Khi đó cần xem:

- Thông báo **ngay lúc chạy `docker run`/`docker compose up`**.
- `docker inspect` → `.State.Error` và thời điểm.
- `docker events` trong khoảng tái hiện, Docker daemon logs nếu được phép.
- Cấu hình command/entrypoint, mount và image/platform.

`docker logs` rỗng **không** có nghĩa ứng dụng chạy thành công hoặc không có lỗi.

### 2.3. Cần phân biệt mã lỗi Docker CLI và exit code của ứng dụng

Ví dụ theo tài liệu `docker run`, CLI có các mã:

| Mã trả về | Trong trường hợp CLI `docker run` | Điều cần phân biệt |
| --- | --- | --- |
| `125` | Lỗi từ Docker daemon/CLI khi không thể chạy container | Có thể không có process chính để lấy application logs |
| `126` | Lệnh container được chỉ định nhưng không thể invoke | Có thể thiếu quyền hoặc sai executable format |
| `127` | Lệnh container được chỉ định không tìm thấy | Có thể sai path hoặc không tồn tại trong image |
| Khác (ví dụ 1, 2, 23) | Thường là exit code của process được chạy | Đọc logs/contract của ứng dụng |

**Lưu ý:** mã trả về của **lệnh `docker run` trong terminal** không phải lúc nào cũng đồng nghĩa `.State.ExitCode` của một container đã được tạo và khởi động. Lỗi từ OCI runtime trước khi exec có thể được báo ở tầng Engine/CLI; phải xem cả output khi chạy và metadata nếu container tồn tại.

### 2.4. Exit codes thường gặp nhưng không đủ kết luận

| Exit code / tín hiệu | Gợi ý thường gặp | Đừng suy diễn |
| --- | --- | --- |
| `0` | Process hoàn tất theo logic của nó | Chưa chắc đúng nếu service **đáng ra chạy lâu dài** |
| `1` | Ứng dụng báo lỗi tổng quát | Không chỉ ra thiếu env hay DB |
| `2` | App/CLI báo sai tham số ở một số chương trình | Mỗi chương trình định nghĩa khác nhau |
| `126`/`127` | Không invoke/tìm thấy command | Kiểm tra cả Docker CLI và process/shell |
| `137` | Thường là process bị `SIGKILL` (128+9) | **Không** luôn là OOM; có thể manual kill/stop timeout |
| `143` | Thường là process nhận `SIGTERM` (128+15) | Không nhất thiết là crash; có thể do `docker stop` |
| `139` | Thường biểu hiện `SIGSEGV` (128+11) | Cần crash report/native traces |

Mã `128 + signal` là một quy ước thường gặp ở shell và tooling, **không phải phép chứng minh phổ quát**. Hãy kiểm tra `.State.OOMKilled`, sự kiện stop/kill, logs và exit behavior của ứng dụng trước khi khẳng định nguyên nhân.

### 2.5. Docker Compose: xem cả config đã được nội suy

~~~bash
docker compose -p PROJECT config
docker compose -p PROJECT ps -a
docker compose -p PROJECT logs --timestamps --tail 200 SERVICE
~~~

`PROJECT` và `SERVICE` là placeholders. Chạy từ **đúng thư mục Compose** hoặc dùng `-f`/`--project-directory` xác định; `-p` **không thay thế** việc chọn đúng Compose YAML.

Với dự án thật, `docker compose config` có thể in giá trị **secrets/environment**. Chỉ chạy ở terminal/artifact có kiểm soát; khi báo cáo lỗi hãy che mật khẩu, token, URL chứa credential.

Trong một số phiên bản Compose, có thể dùng:

~~~bash
docker compose -p PROJECT config --quiet
~~~

để xác thực cấu hình mà không in toàn bộ mô hình. Tuy nhiên validation YAML thành công **không** bảo đảm executable trong image tồn tại hay database đang ready.

### 2.6. Quan sát sự kiện khi container thoát quá nhanh

Nếu cần điều tra lỗi chớp nhoáng, mở một terminal để theo dõi:

~~~bash
docker events --filter type=container
~~~

Ở terminal khác, tái hiện **chỉ trên container lab**. Dùng khoảng thời gian và `--filter container=...` nếu cần giảm nhiễu, hoặc lệnh có `--since`/`--until` để tra một cửa sổ sự kiện lịch sử nếu daemon còn giữ. `docker events` là stream sự kiện Engine, không phải kho log bền hoặc audit trail vĩnh viễn.

**Không tái hiện bằng cách liên tục restart service production** khi có nguy cơ nhân side effects, migrations hoặc gây outage.

## 3. Nguyên nhân từ lệnh khởi động: CMD, ENTRYPOINT và Compose

Trong Dockerfile, `CMD` mô tả lệnh/đối số mặc định, còn `ENTRYPOINT` mô tả executable chính của image. Các tham số trong `docker run IMAGE ...`, `command:` hoặc `entrypoint:` của Compose có thể thay đổi lệnh thực tế.

### 3.1. Hiểu exec form và shell form

| Dockerfile | Cách chạy về cơ bản | Hệ quả |
| --- | --- | --- |
| `CMD ["python", "-u", "app.py"]` | Chạy Python trực tiếp, ở foreground | Tín hiệu tới process chính rõ ràng |
| `CMD python -u app.py` | Shell form, thường qua `/bin/sh -c` trên Linux | PID 1/signal/biến shell cần lưu ý |
| `ENTRYPOINT ["/app/server"]` | Chọn executable chính | `CMD` thường bổ sung args trong exec form |
| `ENTRYPOINT ["/app/entrypoint.sh"]` | Chạy script entrypoint | Script cần tồn tại, đúng shebang/quyền |
| `CMD ["sh", "-c", "python app.py &"]` | Chạy ứng dụng nền rồi shell kết thúc | Container có thể thoát ngay |
| `CMD ["sleep", "infinity"]` | Giữ process sleep sống | **Không** chứng minh ứng dụng đúng đã chạy |

Trong exec form, Docker không tự thực hiện mở rộng shell như `$VAR`, wildcard, pipe hoặc redirection. Muốn dùng shell features, phải gọi shell có chủ đích và kiểm tra nó thực sự có trong image.

Ví dụ:

~~~dockerfile
# Có thể hoạt động nếu app.py tồn tại và Python có trong image.
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "-u", "/app/app.py"]
~~~

**Không** mặc định `CMD ["python", "-u", "$APP_FILE"]` sẽ mở rộng biến `APP_FILE`; nếu bạn thực sự cần lựa chọn lệnh theo environment, hãy dùng entrypoint/script được validate, không ghép command tùy tiện từ input người dùng.

### 3.2. CMD trả về ngay: hành vi đúng nhưng không đúng mục tiêu service

~~~dockerfile
FROM alpine:3.21
CMD ["sh", "-c", "echo 'startup done'"]
~~~

Nếu image này được dùng làm backend HTTP, container sẽ thoát ngay **với mã 0** vì command chỉ in một dòng. Không có process server nào chạy; `EXPOSE 8080` hoặc thêm `ports:` vào Compose cũng **không giữ container sống**.

Cách sửa là xác định **lệnh đúng để chạy server ở foreground**. Ví dụ với Nginx:

~~~dockerfile
FROM nginx:alpine
CMD ["nginx", "-g", "daemon off;"]
~~~

Lệnh `daemon off;` ngăn Nginx daemonize rồi làm foreground process thoát. Với ứng dụng Node/Python/Java, chạy process chính trực tiếp thay vì gọi script build/test rồi kết thúc.

### 3.3. Chạy background bằng &: container thoát theo shell

Ví dụ dễ sai:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py .
CMD ["sh", "-c", "python /app/app.py &"]
~~~

Shell khởi động Python ở background, sau đó **không còn lệnh foreground** nên thoát. Container có thể chuyển sang `Exited (0)` dù tiến trình con vừa được tạo. Thêm `sleep infinity` để giữ container chạy chỉ **che** việc process chính không được giám sát và tín hiệu/log/exit code không phản ánh ứng dụng.

Hướng sửa:

~~~dockerfile
CMD ["python", "-u", "/app/app.py"]
~~~

Nếu bắt buộc dùng shell script để chuẩn bị môi trường:

~~~sh
#!/bin/sh
set -eu
# Kiểm tra quyền và cấu hình cần thiết tại đây.
exec python -u /app/app.py
~~~

`exec` thay process shell bằng Python, giúp tín hiệu dừng được gửi tới ứng dụng thay vì shell wrapper trung gian.

### 3.4. Compose command có thể ghi đè CMD của image

Ví dụ image đã có:

~~~dockerfile
CMD ["python", "-u", "/app/app.py"]
~~~

Nhưng Compose khai báo:

~~~yaml
services:
  api:
    image: example/api:1
    command: ["python", "-m", "compileall", "/app"]
~~~

Thì service sẽ chạy compile task rồi **thoát khi hoàn tất**, không khởi chạy API server. Đây là một nguyên nhân rất thường gặp sau khi copy nhầm lệnh kiểm tra/migration vào `command:`.

Kiểm tra:

~~~bash
docker compose -p PROJECT config
docker inspect --format '{{json .Config.Cmd}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Entrypoint}}' CONTAINER_NAME
~~~

Compose `command: null` dùng lại CMD của image; chuỗi rỗng hoặc danh sách rỗng có thể **ghi đè CMD thành rỗng**. Quyết định phải dựa trên Compose config hiệu lực, không chỉ xem bản Dockerfile.

### 3.5. Compose command không tự mở shell

Một cấu hình:

~~~yaml
services:
  api:
    image: example/api:1
    command: "echo hello && python /app/app.py"
~~~

**Không được giả định** Compose tự chạy toàn bộ chuỗi qua `/bin/sh -c`. Với image có executable entrypoint, phần sau có thể được truyền làm **đối số** cho entrypoint, chứ không phải hai shell commands.

Khi thực sự muốn dùng shell:

~~~yaml
services:
  api:
    image: example/api:1
    command: ["/bin/sh", "-c", "echo hello && exec python /app/app.py"]
~~~

Đây chỉ là **mẫu**, không đảm bảo image có `/bin/sh` hoặc Python ở đường dẫn ấy. Với `scratch`/distroless, shell có thể hoàn toàn không tồn tại. Ưu tiên gọi executable trực tiếp và thực hiện kiểm tra init trong application hoặc entrypoint được thiết kế rõ.

### 3.6. ENTRYPOINT và CMD kết hợp như thế nào?

Ví dụ:

~~~dockerfile
ENTRYPOINT ["/app/server"]
CMD ["--port", "8080"]
~~~

Docker thường kết hợp thành:

~~~text
/app/server --port 8080
~~~

Nếu bạn chạy:

~~~bash
docker run IMAGE_REF --help
~~~

với exec-form ENTRYPOINT như trên, `--help` trở thành **đối số của server** và server có thể in help rồi thoát 0. Điều này khác với image chỉ có CMD.

Muốn thay **ENTRYPOINT**, có thể dùng `docker run --entrypoint` hoặc `entrypoint:` trong Compose; nhưng dùng override để debug cần bảo đảm không vô tình bỏ qua các bước setup cần cho ứng dụng. Khi quay lại production, kiểm tra image/Compose command gốc.

### 3.7. WORKDIR và đường dẫn tương đối

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "app.py"]
~~~

`app.py` là relative path, nên phụ thuộc vào `WORKDIR` và `working_dir:` do Compose có thể override. Nếu image build ở `.` nhưng runtime cwd khác, Python có thể báo:

~~~text
python: can't open file '/wrong-dir/app.py': [Errno 2] No such file or directory
~~~

**Cách khắc phục:** dùng đường dẫn tuyệt đối cho executable/script quan trọng, xác nhận file trong final image và xem `.Config.WorkingDir`. Không sửa bằng cách mount toàn bộ source host vào production container nếu chỉ thiếu một file cần `COPY` vào image.

## 4. Executable không chạy được: path, quyền, kiến trúc và loader

Không phải lỗi nào cũng tạo traceback từ ứng dụng. Nhiều lỗi xuất hiện ở **lúc OCI runtime cố exec process chính**. Các nhóm dưới đây có dấu hiệu tương tự nhưng nguyên nhân khác nhau.

### 4.1. Executable file not found in $PATH

Thông báo ví dụ:

~~~text
exec: "server": executable file not found in $PATH
~~~

Kiểm tra:

- `ENTRYPOINT`/`CMD`/Compose `command` có đúng tên binary không?
- Executable được copy vào **final image stage** chưa?
- `PATH` có chứa thư mục binary không?
- File có đúng chữ hoa/thường theo filesystem Linux không?
- Một bind mount/volume có **che khuất** đường dẫn executable đã có trong image không?

Nếu image có shell:

~~~bash
docker run --rm --entrypoint /bin/sh IMAGE_REF -c 'pwd; command -v server; ls -l /app'
~~~

Đây là **lệnh chẩn đoán có điều kiện**, không phải lệnh chạy với mọi image. `scratch`/distroless có thể không có shell, `command -v` hay `ls`. Khi đó kiểm tra Dockerfile/stage, metadata, build artifact hoặc dùng công cụ debug phù hợp và được cấp quyền; **không copy shell vào production image chỉ để debug một lần**.

### 4.2. Permission denied khi exec

~~~text
exec /app/start.sh: permission denied
~~~

Giả thuyết:

1. Script/binary không có executable bit.
2. Runtime user không được phép truy cập file hoặc một thư mục cha.
3. Filesystem/mount có `noexec` hoặc chính sách security chặn thực thi.
4. Image/script bị copy với owner/mode khác dự kiến.

Với BuildKit Dockerfile syntax phù hợp, có thể đặt mode rõ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
COPY --chmod=0755 start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
~~~

Nếu script không cần được exec trực tiếp, có thể chạy thông qua interpreter phù hợp:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/app/start.sh"]
~~~

**Chỉ áp dụng nếu image thực sự có `/bin/sh`.** Chạy qua interpreter có thể bỏ qua yêu cầu executable bit của script, nhưng **không** khắc phục mọi permission/mount/security policy; cũng cần kiểm tra shebang và encoding.

Không dùng `chmod -R 777` hoặc `--privileged` như cách sửa mặc định. Hãy cấp quyền tối thiểu cho đúng file/UID/GID.

### 4.3. Exec format error: sai kiến trúc hoặc định dạng script

~~~text
exec /app/server: exec format error
~~~

Điều tra:

- Binary biên dịch cho `linux/arm64` nhưng host/container runtime đang chạy `linux/amd64`, hoặc ngược lại.
- Binary có định dạng không phù hợp OS/ABI.
- Script được exec trực tiếp nhưng thiếu shebang đúng, hoặc file bị mã hóa sai.
- Build multi-platform chọn sai `TARGETARCH`, copy artifact từ sai stage hoặc cross-compile sai.

Quan sát platform:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE_REF
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx imagetools inspect REGISTRY_IMAGE_REF
~~~

Lệnh `imagetools inspect` cần registry image reference phù hợp; `REGISTRY_IMAGE_REF` là placeholder. Image có manifest index đa nền tảng không có nghĩa local image đã nạp đúng binary bên trong. Phải kiểm tra target platform và build artifacts thực tế.

**Không coi chạy qua emulation là phương án production mặc định.** Một số hệ thống hỗ trợ QEMU/binfmt để chạy binary kiến trúc khác, nhưng hiệu năng, syscall support và tooling khác nhau. Với production, ưu tiên build native/cross-compile đúng platform và test final image trên target architecture.

### 4.4. File tồn tại nhưng báo “no such file or directory”

Lỗi này rất dễ gây nhầm. Ví dụ `/app/server` thực sự tồn tại nhưng khi exec báo:

~~~text
exec /app/server: no such file or directory
~~~

Có thể binary là ELF **dynamic-linked** và đang yêu cầu một **dynamic loader** không tồn tại trong final image, ví dụ một executable build với glibc nhưng chạy trong Alpine/musl hoặc `scratch` thiếu loader/shared libraries.

Tương tự, script có shebang:

~~~sh
#!/usr/bin/env bash
~~~

nhưng image không có `env` hoặc `bash`; kernel không thể tìm interpreter, dù script itself tồn tại.

**Cách điều tra:** xem binary interpreter/dependencies bằng `file`, `readelf -l` hoặc công cụ inspection **ngoài final image** khi được phép, đối chiếu libc/ABI. Không buộc cài glibc vào Alpine chỉ bằng mẹo không kiểm thử; chọn runtime base tương thích, build static đúng hoặc đem đủ runtime shared libs.

### 4.5. Script CRLF trên Linux

Một script được tạo trên Windows có thể bắt đầu bằng:

~~~text
#!/bin/sh\r\n
~~~

Trong Linux, ký tự carriage return `\r` có thể khiến interpreter path bị hiểu thành `/bin/sh\r` và báo không tìm thấy file.

**Khắc phục:** bảo đảm line endings **LF** khi build/commit script dùng làm entrypoint, kiểm tra shebang đúng và executable mode. Không vì lỗi CRLF mà chuyển chạy container sang privileged.

### 4.6. Multi-stage build copy thiếu artifact

~~~dockerfile
FROM golang:1.25 AS build
WORKDIR /src
# Giả định project Go đã được copy và biên dịch đúng.
RUN go build -o /out/server .

FROM alpine:3.21
COPY --from=build /out/server /app/server
ENTRYPOINT ["/app/server"]
~~~

Ví dụ là **cấu trúc minh họa**, chưa tự chứa mã Go và không bảo đảm binary tương thích Alpine nếu `CGO_ENABLED`/libc không phù hợp. Một số nguyên nhân gây exit:

- COPY sai path và image build thất bại.
- Copy đúng binary nhưng binary phụ thuộc loader không có.
- Copy artifact đúng tên nhưng kiến trúc khác.
- Startup script/config ở builder stage **không được copy sang final**.

Hãy tách **build failure** khỏi **container start failure** và xác minh trên **final image**, không chỉ kiểm tra builder stage.

## 5. Thiếu cấu hình runtime: environment, secrets, args và files

Một ứng dụng được thiết kế “fail fast” có thể đọc configuration ngay lúc startup; nếu thiếu biến bắt buộc, nó cố ý trả exit code khác 0. Đây thường là **hành vi bảo vệ đúng**, giúp không nhận request với cấu hình thiếu hoặc nguy hiểm.

### 5.1. Một ví dụ validate environment có chủ đích

Với shell POSIX có trong image:

~~~bash
docker run --name exit-lab-env alpine:3.21 \
  sh -c ': "${REQUIRED_MODE:?REQUIRED_MODE must be set}"; exec sleep 60'
~~~

Khi không có `REQUIRED_MODE`, shell thường in lỗi và thoát khác 0. Docker không hỏng: lỗi được tạo **cố ý** bởi kiểm tra cấu hình. Nếu chạy với:

~~~bash
docker run -d --name exit-lab-env-ok --env REQUIRED_MODE=lab alpine:3.21 \
  sh -c ': "${REQUIRED_MODE:?REQUIRED_MODE must be set}"; exec sleep 600'
~~~

container sẽ chạy nền với process `sleep` trong khoảng thời gian nhất định, trừ khi bị dừng trước. Có thể kiểm tra `docker ps`, rồi:

~~~bash
docker stop exit-lab-env-ok
docker rm exit-lab-env-ok
docker rm exit-lab-env
~~~

**Không** coi `sleep 60` là cách sửa HTTP server thật: đây chỉ là **mẫu chẩn đoán validation** không có ứng dụng. Nếu shell/terminal trên Windows diễn giải quotes khác, nhập đúng cú pháp của shell đang dùng; các ví dụ command ở đây dành cho shell POSIX khi không ghi rõ.

### 5.2. .env không tự xuất hiện trong container

Với Compose, có hai tầng dễ nhầm:

- File `.env` (hoặc cờ CLI `docker compose --env-file`) cung cấp giá trị **để Compose nội suy YAML**.
- Trường `environment:` hoặc `env_file:` của **service** mới quyết định environment được cấp cho process container.

Ví dụ:

~~~dotenv
# .env dùng nội suy Compose
APP_MODE=production
API_PORT=8080
~~~

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE is required}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8080"
~~~

Nếu bỏ `environment: APP_MODE: ...`, app **không** tự nhận `APP_MODE` chỉ vì `.env` có dòng đó. Các giá trị environment của image (`ENV`), service `env_file` và `environment` còn có quy tắc ưu tiên riêng; phải kiểm tra **cấu hình hiệu lực**.

### 5.3. Compose --env-file khác service env_file

~~~bash
docker compose --env-file ./ci.env -p PROJECT config
~~~

`--env-file` trước subcommand `config` là nguồn **nội suy Compose**. Còn:

~~~yaml
services:
  api:
    env_file:
      - ./runtime.env
~~~

`env_file` bên trong service là nguồn **các biến cấp cho container**. Nếu image thoát vì thiếu biến, cần kiểm tra **đúng tầng**. Không sửa nhầm bằng cách chỉ thêm một biến vào file mà YAML không tham chiếu.

**Bảo mật:** `docker compose config` và `docker inspect` có thể hiển thị giá trị secret. Không copy toàn bộ output vào ticket công khai, shell history hoặc CI logs. Chỉ xác minh sự tồn tại và nguồn biến bằng phương pháp che giá trị.

### 5.4. Biến rỗng khác biến không tồn tại

Một số ứng dụng coi `"DATABASE_URL"` rỗng là lỗi cấu hình khác với biến unset. Trong Compose:

~~~yaml
environment:
  DATABASE_URL: ""
~~~

có thể **ghi đè** một giá trị đến từ `env_file` hoặc Dockerfile `ENV` thành chuỗi rỗng. Vì vậy nhìn thấy key hiện diện không có nghĩa ứng dụng nhận được kết nối hợp lệ.

Nên validate tên/kiểu/format của các biến quan trọng (URL, port, boolean, timeout), trả thông báo lỗi rõ **không in credential**, và fail fast khi sai.

### 5.5. Secrets và file cấu hình không mount đúng

Một app có thể báo:

~~~text
FileNotFoundError: /run/secrets/db_password
~~~

Vấn đề không được giải quyết bằng cách đặt `DB_PASSWORD` vào Dockerfile. Kiểm tra service có khai báo `secrets:` đúng, secret source có tồn tại, quyền đọc file của runtime UID và đường dẫn app dùng có đúng. Với bind mount config, kiểm tra **host path** thực và loại file/thư mục.

Một bind mount trỏ sai đường dẫn có thể che khuất tệp cấu hình/executable vốn có trong image. Một volume mới gắn vào thư mục chứa tệp ứng dụng cũng có thể khiến các tệp trong image không còn được nhìn thấy tại mount path, tùy loại mount và trạng thái volume. **Không tự copy secrets ra stdout** để debug.

### 5.6. USER và quyền filesystem

Nếu final image chạy:

~~~dockerfile
USER 10001:10001
~~~

nhưng application cần tạo file ở `/data` do root sở hữu, startup có thể báo:

~~~text
PermissionError: [Errno 13] Permission denied: '/data/cache'
~~~

Xem runtime UID/GID, `docker inspect` mounts, filesystem permissions, mount modes/read-only, SELinux/AppArmor policy và rootless/user namespaces nếu áp dụng. Hướng khắc phục là **cấp quyền tối thiểu đúng cho UID và đường dẫn cần ghi**, không mặc định chuyển toàn bộ container thành root hay `--privileged`.

## 6. Thiếu phụ thuộc hoặc phụ thuộc chưa sẵn sàng

Một lỗi startup rất phổ biến:

~~~text
could not connect to database: connection refused
~~~

Ứng dụng có thể **cố kết nối database ngay một lần** lúc startup, gặp lỗi rồi thoát. Docker Engine không biết ứng dụng đang đợi PostgreSQL, Redis, Kafka hay HTTP service nào trừ khi bạn mô tả dependency ở Compose hoặc xây logic trong ứng dụng.

### 6.1. Phân biệt các loại lỗi kết nối

| Triệu chứng ứng dụng | Giả thuyết cần kiểm tra | Không nên kết luận ngay |
| --- | --- | --- |
| `Name or service not known` / DNS lookup failed | Sai hostname, network không chung, DNS tạm lỗi | Database chắc chắn đã down |
| `Connection refused` | Có IP nhưng chưa có listener tại port, app bind sai interface | Firewall luôn là nguyên nhân |
| `Connection timed out` | Bị drop packets, route/network policy sai, endpoint treo | Password sai |
| `Authentication failed` | Credentials/DB role sai, secret rỗng/expired | Docker network hỏng |
| `TLS handshake failed` | CA/certificate/SNI/time skew/protocol sai | Port không thể truy cập |
| `Database does not exist` | DB/schema chưa được tạo/migration chưa hoàn tất | Container DB chưa khởi động |
| `Permission denied` | Volume/file/sandbox hoặc quyền tài nguyên | Chỉ thiếu root |
| `HTTP 503` từ dependency | Dependency nhận kết nối nhưng chưa phục vụ được | DNS luôn là nguyên nhân |

Đọc **thông báo lỗi đầy đủ** và phân tách các tầng: tên host → DNS → TCP → TLS → authentication → protocol → schema/readiness. “Không kết nối được DB” là một **triệu chứng**, không phải root cause.

### 6.2. localhost trong container là localhost của chính container

Một service Compose:

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      DATABASE_HOST: localhost

  db:
    image: postgres:17
~~~

Nếu `api` và `db` chạy trong **hai containers**, `localhost` bên trong `api` là loopback của **api**, không phải container `db`. Với hai services cùng user-defined Compose network, hostname thường nên là **tên service `db`**:

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"

  db:
    image: postgres:17
    # Các biến authentication/data/init được cấp riêng theo quy trình.
~~~

Đây là **mẫu để giải thích DNS**, không phải Compose file triển khai PostgreSQL hoàn chỉnh. Trong môi trường thực tế, DB cần đúng credentials, volume, initialization và healthcheck.

**Không cần publish `5432:5432` ra Docker host** để `api` gọi `db:5432` trong cùng Compose network. Publish sai địa chỉ ra host có thể tăng bề mặt tấn công mà không chữa lỗi startup.

### 6.3. Container start ≠ service ready

Giả sử database process khởi động sau 5 giây nhưng mất thêm 20 giây để replay WAL, khởi tạo tables hoặc đợi quorum. Nếu API cố connect ở giây thứ 1 và exit, việc Compose start database trước API **chưa đủ**.

~~~mermaid
sequenceDiagram
    participant C as Compose
    participant DB as Database container
    participant API as API container
    C->>DB: Start
    DB-->>C: Process running
    C->>API: Start
    API->>DB: TCP connect
    DB-->>API: Refused / not ready
    API-->>C: Exit 1
    DB->>DB: Complete init / becomes ready later
~~~

Sửa lỗi nên bao gồm:

- Khai báo dependency readiness bằng `healthcheck` và `depends_on: condition: service_healthy` khi dùng Compose version hỗ trợ.
- Application có bounded retry/backoff khi dependency tạm chưa sẵn sàng.
- Lỗi cấu hình vĩnh viễn (sai hostname/credentials) cần **fail rõ** thay vì retry vô hạn.
- Chia tách **migrations/init jobs** nếu schema cần sẵn sàng trước API.

### 6.4. Startup retry phải có giới hạn và phân loại lỗi

Một thuật toán phù hợp:

~~~text
validate configuration
for attempts = 1..N:
    try to connect to dependency
    if ready:
        continue startup
    if permanent error (invalid credential/schema):
        fail with explicit diagnostic
    sleep with capped exponential backoff and jitter
if deadline exceeded:
    exit nonzero, log sanitized reason
~~~

Không nên:

- Đặt `sleep 30` cố định rồi mặc định database luôn ready, vì máy chậm/nhanh khác nhau.
- Retry vô hạn khi password sai làm container `running` nhưng không phục vụ.
- Restart cả fleet liên tục mỗi giây khi dependency tạm outage, gây **thundering herd**.
- Mỗi replica tự chạy schema migrations đồng thời lúc startup.

### 6.5. Kiểm tra dependency từ **đúng network**

Trên Compose project, kiểm tra:

~~~bash
docker compose -p PROJECT ps -a
docker compose -p PROJECT logs --tail 100 db
docker compose -p PROJECT logs --tail 100 api
docker network ls
~~~

Khi có một container **chạy được và có công cụ phù hợp**, kiểm tra DNS/TCP từ **bên trong Compose network**. Ví dụ đối với image có `getent` hoặc `nslookup`:

~~~bash
docker compose -p PROJECT exec -T api getent hosts db
~~~

Nếu `api` đã thoát, `exec` sẽ thất bại vì nó chỉ hoạt động với container đang running. Có thể dùng một **one-off debug container** ở đúng network, nếu policy cho phép, hoặc một command override cho image có tools; không bắt buộc làm runtime image production phình ra chỉ để có `curl`/`nslookup`.

**Lưu ý:** `getent`, `curl`, `nc` không có sẵn trong mọi image (đặc biệt distroless, scratch); “command not found” của công cụ debug **không chứng minh** network bị lỗi.

## 7. Compose depends_on và healthchecks: đúng kỳ vọng, đúng giới hạn

### 7.1. Short syntax chỉ điều phối thứ tự startup

~~~yaml
services:
  api:
    image: example/api:1
    depends_on:
      - db

  db:
    image: postgres:17
~~~

Theo Compose semantics, dependency được start trước dependent service, nhưng điều này **không mặc nhiên đợi DB thực sự ready để nhận kết nối**. Vì vậy API có thể thoát nếu cố connect ngay và không retry.

### 7.2. Long syntax với service_healthy

~~~yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: "demo-only-not-production"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy
~~~

Đây là **cấu trúc minh họa**, image `example/api:1` không được đảm bảo tồn tại. Giá trị password trong ví dụ là **giả và không được dùng trong production**. Với DB thật, secrets phải được cấp qua cơ chế an toàn và healthcheck cần phù hợp trạng thái database/user/data thực tế.

Compose hỗ trợ chờ healthcheck của `db` đạt healthy **trước khi tạo/start dependent service** trong quy trình triển khai, theo phiên bản Compose và mô hình. Nhưng:

- Healthcheck chỉ đúng khi **test có ý nghĩa** với chức năng ứng dụng cần.
- Một DB có thể healthy rồi lại gặp outage **sau khi API start**; `depends_on` không thay thế reconnect logic.
- `pg_isready` kiểm tra trạng thái server chấp nhận kết nối, **không** tự chứng minh schema app đã migrate hay credential của user app hợp lệ.
- Docker Engine thông thường không tự restart container chỉ vì status `unhealthy`.

### 7.3. service_completed_successfully cho init/migration job

Với init job one-off đã được thiết kế an toàn:

~~~yaml
services:
  migrate:
    image: example/app:1
    command: ["/app", "migrate"]
    restart: "no"

  api:
    image: example/app:1
    command: ["/app", "serve"]
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

Trong Compose version hỗ trợ, API chờ migration job hoàn thành với exit code 0. Điều này **không bảo đảm migration an toàn nếu pipeline chạy lặp**, không tự tạo transaction/lock/rollback và không bảo đảm schema tương thích với ứng dụng cũ.

### 7.4. Một healthcheck có thể sai và gây “khởi động không được”

Ví dụ:

~~~yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://127.0.0.1:8080/healthz"]
~~~

Nếu image tối giản **không có `curl`**, healthcheck có thể luôn fail dù HTTP server hoạt động. Nếu ứng dụng chỉ listen `127.0.0.1` trong container, probe nội bộ có thể pass nhưng client **ở container khác** vẫn không kết nối được.

**Sửa:** chọn healthcheck tool đã có trong image hoặc cung cấp probe riêng phù hợp, kiểm tra cổng/bind address đúng; không tắt mọi healthcheck để tránh lỗi startup.

### 7.5. Health/ready và host ports là hai tầng khác nhau

Một container có thể chạy tốt nhưng host mapping thất bại vì `0.0.0.0:8080` đã được sử dụng. Trường hợp đó Docker có thể báo lỗi ở bước tạo/start networking, không nhất thiết tạo ra application stderr trong `docker logs`.

Trước khi chỉnh ứng dụng, đọc:

~~~bash
docker compose -p PROJECT ps -a
docker compose -p PROJECT config
docker ps --format '{{.Names}} {{.Ports}}'
~~~

Kiểm tra host binding, nhưng **đừng kill process khác** hoặc chuyển `ports` từ `127.0.0.1` sang wildcard chỉ để làm lỗi biến mất; thay đổi đó có thể mở dịch vụ ra LAN/Internet.

## 8. Thiếu tài nguyên, OOM, filesystem và image thực tế không đúng

### 8.1. OOM kill khác exception do thiếu RAM

Nếu process vượt giới hạn memory cgroup/container hoặc host chịu memory pressure, kernel có thể kill nó. Dấu hiệu:

~~~bash
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' CONTAINER_NAME
docker stats --no-stream
~~~

Một exit `137` thường được liên hệ với SIGKILL, nhưng **không đủ** để khẳng định OOM. Khi `.State.OOMKilled=true`, khả năng OOM kill cụ thể cao hơn; kết hợp host kernel logs/memory events và timeline để xác nhận. `docker stats` chỉ phản ánh **thời điểm bạn đo**, có thể bỏ lỡ peak ngay trước khi container chết.

Một số ứng dụng như JVM hoặc Node có thể **tự thoát với out-of-memory exception** trước khi kernel kill; khi đó `OOMKilled` có thể false. Cần đọc application logs và runtime heap settings.

### 8.2. Docker memory limit không giống Java/Python heap

Một container:

~~~yaml
services:
  api:
    image: example/api:1
    mem_limit: 256m
~~~

có thể hết memory vì runtime heap, native allocations, threads, filesystem buffers hoặc dependency libraries. Nếu JVM cấu hình heap quá gần toàn bộ cgroup limit, native memory vẫn có thể khiến OOM. Không chữa bằng cách tăng vô hạn `mem_limit` mà chưa đo; đặt budget và concurrency phù hợp, giảm memory leak hoặc đổi cách xử lý dữ liệu.

### 8.3. Disk full / inode full / read-only filesystem

Các lỗi:

~~~text
OSError: [Errno 28] No space left on device
OSError: [Errno 30] Read-only file system
~~~

có thể xuất hiện khi ứng dụng cần tạo cache/temp/log/file lock hoặc SQLite files ngay lúc startup. Kiểm tra:

- Docker Engine disk/data root và quota.
- Container writable layer, named volumes hoặc bind mounts thực sự dùng.
- Filesystem `read_only: true`/`--read-only` và ứng dụng có yêu cầu writable `/tmp` không.
- UID/GID/mount permissions; thiếu quyền khác với hết dung lượng.
- Inode exhaustion trên Linux, dù vẫn còn nhiều bytes.

**Không chạy `docker system prune -a --volumes` theo phản xạ**: lệnh có thể xóa dữ liệu chưa backup và không giải quyết nguyên nhân (ví dụ DB volume full).

### 8.4. Sai image tag/digest hoặc cache khiến bạn đang debug bản cũ

Một developer sửa Dockerfile rồi chạy:

~~~bash
docker compose up -d
~~~

nhưng service vẫn dựa trên image cũ nếu chưa build/pull/recreate đúng. Khi đó bạn có thể điều tra một lỗi đã sửa trong source nhưng **chưa được áp vào runtime image**.

Trong môi trường được phép thao tác:

~~~bash
docker compose -p PROJECT images
docker compose -p PROJECT ps -a
docker inspect --format '{{.Image}}' CONTAINER_NAME
docker image inspect --format '{{.Id}}' IMAGE_REF
~~~

So sánh image ID của container với artifact dự kiến. Khi cần rebuild/redeploy có thể dùng:

~~~bash
docker compose -p PROJECT up -d --build SERVICE
~~~

**Không chạy trực tiếp trên production chưa có plan**: build/recreate có thể gián đoạn traffic, thay image/config và có side effects ở startup. Trong CI/registry, nên dùng digest/commit/build provenance để xác nhận đúng artifact.

### 8.5. Lỗi image/registry pull thường xảy ra trước khi có process

Nếu image không pull được vì registry authentication, tag không tồn tại, rate limit hoặc platform manifest thiếu, container có thể **không hề được tạo hay khởi động**. Không coi đây là ca application “Exited” đúng nghĩa.

Phân loại:

- `manifest unknown` / image not found: tag/digest sai.
- `unauthorized`: thiếu registry credentials/quyền.
- `no matching manifest for ...`: image không hỗ trợ platform được yêu cầu.
- `failed to solve`/build error: Dockerfile/build context/BuildKit, không phải runtime crash.

Đọc output `docker compose up`, `docker pull` hoặc build logs ở đúng giai đoạn. Không tự thay tag bằng `latest` khi chưa biết nó có tương thích và được phê duyệt hay không.

## 9. Restart policies: hỗ trợ phục hồi, không thay nguyên nhân

Khi một service thoát ngay, nhiều người thêm:

~~~yaml
services:
  api:
    image: example/api:1
    restart: always
~~~

và thấy Compose liên tục báo `Restarting`. Điều đó **không sửa** thiếu env, sai binary, DB credentials hay migration conflict; nó chỉ tạo vòng lặp lỗi, logs nhiễu và tăng tải lên phụ thuộc.

### 9.1. So sánh các policy thường gặp

| Policy | Ý nghĩa khái quát | Phù hợp khi |
| --- | --- | --- |
| `no` | Không tự restart theo policy | One-off jobs/migration hoặc lab chẩn đoán |
| `on-failure` | Restart khi exit code khác 0 theo policy | Worker/server được thiết kế retry sau crash tạm thời |
| `always` | Restart theo policy, có quy tắc riêng với manual stop/daemon restart | Service lâu dài cần phục hồi |
| `unless-stopped` | Tương tự always nhưng tôn trọng trạng thái dừng do người dùng theo semantics | Service lâu dài trên Engine |

Các policy có điều kiện về thời điểm container khởi chạy và việc manual stop; hãy xem tài liệu chính thức cho đúng Engine version. **Đừng dùng `restart: always` cho batch job có nhiệm vụ kết thúc thành công**, vì nó có thể chạy lại tác vụ vốn chỉ nên chạy một lần.

### 9.2. Restart loop gây mất khả năng chẩn đoán

Nếu ứng dụng khởi tạo DB mỗi lần process chạy, restart loop có thể:

- Đăng nhập thất bại và làm khóa tài khoản.
- Tạo nhiều requests/DB connections cùng một lúc.
- Chạy lại migration/cron/email có side effects.
- Làm đầy disk do logs.
- Che bản chất exit code/stacktrace đầu tiên dưới hàng trăm lần retry.

Đối với lab/sự cố, có thể tạm vô hiệu restart policy **trong môi trường an toàn** để bắt một lần lỗi và giữ container ở trạng thái exited. Trong production phải có phương án maintenance/traffic failover trước khi thay policy.

### 9.3. Không sửa bằng sleep infinity hoặc tty: true

Thêm:

~~~yaml
command: ["sleep", "infinity"]
tty: true
~~~

có thể khiến container “running” trên dashboard, nhưng **API/worker thật không được chạy**. `tty: true` hoặc `stdin_open: true` là tùy chọn tương tác terminal, không sửa sai executable, config, permission hay dependency.

Một process lắng nghe cần được **khởi động đúng ở foreground**; một one-off job cần exit code đúng; một worker cần loop nhận job + ACK và graceful termination.

### 9.4. Dùng exit code và thời gian khởi động để phân loại

Nếu service restart liên tục, hãy thu thập:

~~~bash
docker inspect --format '{{.RestartCount}} {{.State.ExitCode}} {{.State.StartedAt}} {{.State.FinishedAt}}' CONTAINER_NAME
docker logs --timestamps --tail 200 CONTAINER_NAME
~~~

Log về config validation xuất hiện trong vài mili giây thường dẫn tới giả thuyết sai cấu hình; lỗi DB xuất hiện sau connect timeout dẫn tới giả thuyết dependency/network; process bị kill trong lúc memory tăng cần điều tra OOM. Nhưng **thời gian chỉ là tín hiệu**, không phải bằng chứng đủ để kết luận root cause.

## 10. Lab tự chứa: API, dependency giả và lỗi startup có thể tái hiện

Lab này dùng **Python standard library**, Dockerfile và Compose V2. Không cài database thật, không dùng secret thật, không publish cổng mặc định. Một service `dependency` mở TCP port 9000 sau khoảng trễ cấu hình; một service `api` cần environment `APP_MODE` hợp lệ và kết nối thành công tới `dependency` **trước khi** bắt đầu HTTP server.

**Tại sao dùng dependency giả?** Để học đúng nguyên lý *process started vs service ready* mà không bị nhiễu bởi init volume, password hoặc SQL migrations của một database thật. Kết luận sẽ áp dụng tương tự về mặt vòng đời, nhưng probe thực tế của PostgreSQL/Redis/Kafka có semantics riêng.

**Yêu cầu:** Docker Engine + Compose V2 đã sẵn sàng, có thể pull image `python:3.13-alpine`. Chỉ tạo file trong **thư mục lab riêng** (không phải workspace nội dung học này); không cần Docker socket mount, `--privileged`, credential hay host port.

### 10.1. Cấu trúc thư mục lab

~~~text
startup-troubleshooting-lab/
├── Dockerfile
├── .dockerignore
├── app.py
├── dependency.py
└── compose.yaml
~~~

Không thay đổi Compose file của dự án thật chỉ để tái hiện lỗi; chọn project name `startup-lab` riêng và kiểm tra không có project đó đang hoạt động trước khi bắt đầu.

### 10.2. Viết app.py: fail fast theo từng giai đoạn

~~~python
import os
import signal
import socket
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


def require_config():
    mode = os.getenv("APP_MODE", "")
    if mode not in {"lab", "test"}:
        print(
            "CONFIG_ERROR: APP_MODE must be lab or test",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(2)
    host = os.getenv("DEP_HOST", "dependency")
    port_text = os.getenv("DEP_PORT", "9000")
    try:
        port = int(port_text)
    except ValueError:
        print("CONFIG_ERROR: DEP_PORT must be an integer", file=sys.stderr)
        raise SystemExit(2)
    if not 1 <= port <= 65535:
        print("CONFIG_ERROR: invalid DEP_PORT range", file=sys.stderr)
        raise SystemExit(2)
    return host, port


def check_dependency(host, port):
    print(f"checking dependency at {host}:{port}", flush=True)
    try:
        with socket.create_connection((host, port), timeout=2):
            pass
    except OSError as exc:
        print(
            f"DEPENDENCY_ERROR: cannot connect to {host}:{port}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(3)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, body = 200, b"ok\n"
        else:
            status, body = 404, b"not found\n"
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    host, port = require_config()
    check_dependency(host, port)
    server = HTTPServer(("0.0.0.0", 8080), Handler)

    def on_term(signum, frame):
        print("received SIGTERM; exiting", flush=True)
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, on_term)
    print("API_READY: listening on 0.0.0.0:8080", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
~~~

Mã cố tình **không retry** dependency để thấy ngay startup failure. Trong production, một app thường cần bounded retry/backoff ở bước `check_dependency` và reconnect khi dependency mất sau startup. Phần lab chỉ chứng minh lỗi khi kiểm tra lần đầu và vai trò `service_healthy`.

**Exit codes do chính app đặt:** thiếu/không hợp lệ cấu hình → `2`; không kết nối dependency → `3`; startup thành công thì HTTP server chạy lâu dài; khi nhận SIGTERM ở ví dụ này → `0`. Các mã này thuộc **hợp đồng của ứng dụng lab**, không phải quy tắc Docker áp lên mọi app.

### 10.3. Viết dependency.py: mô phỏng thời gian ready

~~~python
import os
import signal
import socket
import sys
import time


def main():
    delay = float(os.getenv("START_DELAY", "6"))
    print(f"dependency process started; ready after {delay}s", flush=True)
    time.sleep(delay)

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", 9000))
    listener.listen(16)
    print("DEPENDENCY_READY: listening on 9000", flush=True)

    def on_term(signum, frame):
        print("dependency got SIGTERM", flush=True)
        listener.close()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, on_term)
    try:
        while True:
            conn, addr = listener.accept()
            conn.close()
    finally:
        listener.close()


if __name__ == "__main__":
    main()
~~~

Tại giây đầu, process `dependency` đã chạy nhưng **chưa listen TCP port 9000**. Sau `START_DELAY`, nó mở socket và healthcheck TCP mới có thể thành công. Đây là mô phỏng một DB đang khởi tạo, không phải DB thực; healthcheck chỉ chứng minh TCP listener hoạt động, không kiểm tra SQL/schema hay transaction.

### 10.4. Dockerfile chạy foreground, không root

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=10001:10001 app.py dependency.py /app/
USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
~~~

Image dùng Python stdlib, không cần `pip install`, không đưa secrets vào layer, không cần publish port ở Dockerfile. Hai services có thể dùng **cùng image** nhưng `dependency` sẽ override `command` để chạy `dependency.py`.

`.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.key
*.pem
__pycache__/
*.pyc
*.log
reports/
~~~

Việc đặt `USER 10001:10001` giúp minh họa quyền runtime tối thiểu. Lab không ghi file và không cần sửa mount ownership. Trong app thực, nếu cần ghi volume phải provision quyền đúng thay vì thêm `--privileged`.

### 10.5. compose.yaml: đợi dependency healthy

~~~yaml
services:
  dependency:
    build: .
    image: startup-lab:1
    command: ["python", "-u", "/app/dependency.py"]
    restart: "no"
    environment:
      START_DELAY: "6"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import socket; s = socket.create_connection(('127.0.0.1', 9000), timeout=1); s.close()"
      interval: 2s
      timeout: 2s
      retries: 10
      start_period: 10s

  api:
    image: startup-lab:1
    build: .
    command: ["python", "-u", "/app/app.py"]
    restart: "no"
    depends_on:
      dependency:
        condition: service_healthy
    environment:
      APP_MODE: "lab"
      DEP_HOST: "dependency"
      DEP_PORT: "9000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=1).close()"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 5s
~~~

**Không có `ports:`**. API và dependency trao đổi qua mạng mặc định do Compose tạo cho project, nhưng không mở API ra host. Vì cả hai services dùng image chung `startup-lab:1`, bạn có thể build một lần rồi Compose dùng cùng local image; nếu dùng `docker compose up --build` thì Compose có thể quản lý build tasks theo hai services, tùy phiên bản.

**Các chú ý khi đọc file:**

- `dependency` được start trước, healthcheck chờ listener.
- `api` được start **sau khi** dependency healthy theo condition.
- Nếu `api` đã chạy rồi thì `depends_on` không phải cơ chế tự động pause/restart nó mỗi khi dependency đổi trạng thái.
- `restart: "no"` giữ lỗi trong lab dễ quan sát, không restart loop.
- Probe TCP dùng Python có sẵn trong image, không phụ thuộc `curl`/`nc`.

### 10.6. Chạy bản đúng và kiểm tra evidence

Trong thư mục lab:

~~~bash
docker context show
docker compose -p startup-lab config
docker compose -p startup-lab up --build -d
docker compose -p startup-lab ps -a
docker compose -p startup-lab logs --timestamps --tail 100
~~~

Kỳ vọng thường gặp:

~~~text
dependency process started; ready after 6.0s
DEPENDENCY_READY: listening on 9000
checking dependency at dependency:9000
API_READY: listening on 0.0.0.0:8080
~~~

Kết quả và thứ tự dòng log thực tế phụ thuộc runtime/scheduling; không tuyên bố log đó đã được ghi nhận nếu chưa chạy lab. API có thể `running` rồi `healthy` sau khi probe thành công. Nếu build hoặc image pull thất bại, đây là vấn đề **trước bước chạy ứng dụng**; sửa đúng giai đoạn.

Test endpoint từ chính container `api` bằng Python stdlib:

~~~bash
docker compose -p startup-lab exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/healthz').read().decode())"
~~~

Kỳ vọng in `ok`. Nếu muốn browser/host truy cập API, phải thiết kế host port **rõ và an toàn**; lab cố ý chỉ test nội bộ.

### 10.7. Tái hiện thiếu cấu hình APP_MODE

Không sửa Compose file của production. Dùng **one-off container** thuộc service lab, override một biến:

~~~bash
docker compose -p startup-lab run \
  --name startup-lab-badconfig \
  --no-deps \
  -e APP_MODE=invalid \
  api
~~~

Container mới được tạo để chạy `app.py`. Nó phát hiện `APP_MODE` không hợp lệ, ghi `CONFIG_ERROR` rồi thoát `2`. **Không dùng `--rm` ở ví dụ này** để có thể inspect container sau khi thoát.

~~~bash
docker logs startup-lab-badconfig
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' startup-lab-badconfig
docker inspect --format '{{json .Config.Cmd}}' startup-lab-badconfig
docker rm startup-lab-badconfig
~~~

Kỳ vọng `exited 2`. Nếu container không tạo được do tên đã tồn tại, chọn tên lab khác; không xóa container không thuộc lab. Không dùng `docker compose exec api` để mô phỏng *một startup mới* vì `exec` chạy trong container API đang running.

### 10.8. Tái hiện dependency hostname sai

~~~bash
docker compose -p startup-lab run \
  --name startup-lab-baddep \
  --no-deps \
  -e DEP_HOST=does-not-exist \
  api
~~~

`APP_MODE=lab` vẫn hợp lệ; bước `check_dependency` cố resolve tên không tồn tại và trả lỗi trong log. Mã exit do app đặt là `3`:

~~~bash
docker logs startup-lab-baddep
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' startup-lab-baddep
docker rm startup-lab-baddep
~~~

Ngữ cảnh thật có thể có DNS domain search khác. Nếu hostname nào đó vô tình resolve được, lỗi có thể chuyển từ DNS sang `connection refused`/timeout; bản chất vẫn là **không kết nối được dependency**.

### 10.9. Tái hiện dependency chưa ready bằng depends_on dạng ngắn

**Chỉ trong lab** và **sau khi dừng project**, sửa `compose.yaml`:

~~~yaml
services:
  # Giữ block dependency như trước nhưng đổi START_DELAY thành "20".
  # ...
  api:
    # Giữ image/build/command/environment/healthcheck như trước.
    depends_on:
      - dependency
~~~

Đoạn trên là **phần thay đổi minh họa**, không phải Compose file độc lập. Hãy giữ nguyên các trường còn lại và thay:

1. `START_DELAY: "6"` thành `START_DELAY: "20"`.
2. `depends_on: dependency: condition: service_healthy` thành `depends_on: [dependency]`.

Sau đó:

~~~bash
docker compose -p startup-lab down
docker compose -p startup-lab up -d --build
docker compose -p startup-lab ps -a
docker compose -p startup-lab logs --timestamps --tail 100
~~~

Do `dependency` được start nhưng **chưa listen port 9000** trong khoảng 20 giây, `api` có thể chạy `check_dependency` trước và **exit 3**. Đây là race có chủ ý; mức độ tái hiện phụ thuộc scheduling/health/startup. Nếu API tình cờ thành công, tăng delay lab và thử lại trong môi trường an toàn; **không** áp cách làm đó lên production.

**Khôi phục:** thay `START_DELAY` về `6` và khôi phục long-form `depends_on: dependency: condition: service_healthy`, sau đó `docker compose -p startup-lab up -d --build`. Đảm bảo `api` được recreate khi config thay đổi để kiểm tra lại từ startup.

**Giải pháp production không chỉ là thêm `depends_on`:** một khi API đã chạy, dependency vẫn có thể chết hoặc bị network partition. Ứng dụng cần bounded retries/reconnect, timeout, circuit breaker/backpressure phù hợp với nhu cầu.

### 10.10. Cleanup chỉ project lab

~~~bash
docker compose -p startup-lab ps -a
docker compose -p startup-lab down
~~~

Không có named volume trong lab này. Không thêm `docker system prune`, không xóa images của project khác, không dừng các containers production. Image `startup-lab:1` có thể còn local sau `down`; đó là hành vi bình thường.

Nếu bạn muốn gỡ đúng **image tag lab** sau khi chắc chắn không container nào còn sử dụng, có thể thực hiện riêng:

~~~bash
docker image rm startup-lab:1
~~~

**Không dọn toàn Engine** chỉ vì bài test đã kết thúc. Ngoài ra, không thêm `down -v` như thói quen trên ứng dụng thật có DB volumes.

## 11. Sơ đồ chẩn đoán từ triệu chứng đến giả thuyết

Thay vì thử sửa ngẫu nhiên nhiều thứ cùng lúc, hãy đi theo những câu hỏi có thể kiểm chứng:

~~~mermaid
flowchart TD
    A["Container thoát ngay hoặc không start"] --> B["ps -a, logs, inspect, output run/up"]
    B --> C{"Container có thực sự được tạo và exec?"}
    C -->|Không| D["Pull/build/runtime/mount/port/exec errors"]
    C -->|Có| E{"Exit code 0?"}
    E -->|Có| F{"Là one-off job?"}
    F -->|Có| G["Bình thường: kiểm tra job result"]
    F -->|Không| H["CMD/ENTRYPOINT chạy xong quá sớm, background process"]
    E -->|Không| I{"Logs có CONFIG_ERROR?"}
    I -->|Có| J["env_file/environment/secrets/files/working_dir"]
    I -->|Không| K{"Lỗi executable/path/permission?"}
    K -->|Có| L["COPY, chmod, shebang, CRLF, platform/loader"]
    K -->|Không| M{"Dependency/network error?"}
    M -->|Có| N["DNS, port, readiness, auth, TLS, retry"]
    M -->|Không| O["OOM/disk/signal/ABI/app crash"]
    D --> P["Sửa nguyên nhân ở đúng tầng, không đoán"]
    H --> P
    J --> P
    L --> P
    N --> P
    O --> P
    P --> Q["Rebuild/recreate đúng artifact và xác minh"]
~~~

### 11.1. Không phụ thuộc vào một tín hiệu đơn lẻ

Ví dụ container có exit code `137`. Một số người kết luận chắc chắn là OOM và tăng memory limit. Nhưng nếu container bị `docker kill` hay `docker stop` quá hạn, SIGKILL cũng có thể đưa ra mã tương tự. Hãy lấy `.State.OOMKilled`, events và memory timeline trước.

Ví dụ khác: `docker logs` rỗng, `docker compose up` lại báo `exec format error`. Lỗi nằm ở runtime exec, không phải ứng dụng “không log đủ”. Phải kiểm tra image platform/binary format.

### 11.2. Bảng ánh xạ thông báo lỗi sang phép thử đầu tiên

| Thông báo/symptom | Hướng điều tra đầu tiên | Phép thử xác minh |
| --- | --- | --- |
| `exited 0` sau một giây | `CMD`/`ENTRYPOINT` kết thúc hợp lệ | Inspect command, logs và thiết kế role |
| `command not found` trong shell | Executable/script path sai | Kiểm tra PATH, shell, file location |
| `executable file not found in $PATH` | Lệnh entrypoint không tồn tại trong final image | Inspect image config, file/build stage |
| `permission denied` lúc exec | Mode, UID, mount `noexec` | File permissions, user, mount |
| `exec format error` | Sai architecture/format/shebang | Image platform và binary build target |
| `no such file or directory` dù binary tồn tại | Missing ELF loader/interpreter | Readelf/ldd **ở môi trường debug phù hợp** |
| `/bin/sh^M: bad interpreter` | Script CRLF | Kiểm tra line endings và shebang |
| `ModuleNotFoundError` | Thiếu Python module trong runtime image | Requirements, virtualenv, multi-stage copy |
| `Cannot find module` | Thiếu Node module hoặc sai working directory | npm install stage, package lock, cwd |
| `ClassNotFoundException` | JAR/classpath/main class sai | Java launch command, artifact path |
| `APP_MODE is required` | Thiếu/rỗng environment | Compose model, service env sources |
| `FileNotFoundError: /run/secrets/...` | Secret file chưa mount hoặc path sai | Secrets config và runtime UID |
| `connection refused` | Listener chưa ready, sai port/bind | DNS/TCP từ đúng network, health logs |
| `host not found` | DNS/service name/network sai | Network membership, service names |
| `authentication failed` | Sai credential/role | Secret source, DB logs; không in secret |
| `TLS certificate verify failed` | CA/SNI/time/hostname mismatch | Trust chain và target hostname |
| `bind: address already in use` | Trùng host/container port | Host mapping, app listener, `docker ps` |
| `OOMKilled=true` | Kernel OOM kill được ghi nhận | Memory limit, host pressure, cgroup events |
| `no space left on device` | Storage/quota/inodes | Docker volume/disk/host metrics |
| `Read-only file system` | App cần ghi vào mount/image filesystem read-only | Temporary path, volume/tmpfs |
| `service is unhealthy` | Probe sai hoặc dependency chưa ready | Health log, probe binary, app readiness |
| `Restarting (1)` liên tục | Crash loop, không phải một lỗi mới riêng | Đọc **lần lỗi đầu tiên** và restart policy |

Những dòng ở bảng là **mẫu thông báo**, không phải output chuẩn hóa giữa mọi phiên bản Engine/OS và programming language. Một lỗi cùng tên có thể xuất hiện ở tầng khác; xác minh bằng dấu thời gian và logs liên quan.

### 11.3. Khi lỗi xảy ra trước khi app chạy, cần quan sát nơi nào?

~~~bash
docker ps -a --filter name=CONTAINER_NAME
docker inspect --format '{{json .State}}' CONTAINER_NAME
docker inspect --format '{{json .HostConfig.Binds}}' CONTAINER_NAME
docker inspect --format '{{json .HostConfig.PortBindings}}' CONTAINER_NAME
~~~

Nếu container chưa được tạo, `docker inspect` sẽ báo không tìm thấy; tập trung output của `docker compose up`, `docker run`, `docker build` hoặc `docker pull`. Trên Linux host, Docker daemon logs có thể xem qua `journalctl -u docker` **khi có quyền**, nhưng Docker Desktop/remote Engine có nơi lưu logs khác. Không yêu cầu user cấp root chỉ vì command `docker logs` rỗng nếu còn cách quan sát phù hợp hơn.

## 12. Khắc phục theo từng tầng, không phá hủy bằng chứng

### 12.1. Nhóm 1 — Sai lệnh, process tự kết thúc

**Triệu chứng:** `Exited (0)`, logs chỉ có một dòng “done”, image không có process server.

**Chứng cứ:** `docker inspect` cho thấy `Cmd` là `echo`, `npm run build`, `python -m compileall` hoặc shell `&` chạy background.

**Sửa:**

1. Xác định role của container: long-running server/worker hay one-off job.
2. Nếu long-running: đổi `CMD`/Compose `command` thành process chính chạy ở foreground.
3. Nếu one-off: giữ hành vi exit và kiểm tra exit code, output, kết quả bền ở DB/volume.
4. Nếu dùng entrypoint shell: kết thúc bằng `exec` để forward signals đúng.
5. Rebuild/recreate đúng image và thử `docker stop` để xác minh graceful termination.

Không chuyển batch task thành long-running chỉ để dashboard luôn hiển thị màu xanh.

### 12.2. Nhóm 2 — Lỗi image, executable hoặc runtime ABI

**Triệu chứng:** `OCI runtime create failed`, `not found`, `exec format error`, thiếu shared library.

**Chứng cứ:** ENTRYPOINT path, final image filesystem, shebang, permissions, target platform, libc/loader.

**Sửa:** kiểm tra Dockerfile cuối và artifacts, đưa executable/config cần thiết vào final stage, dùng base runtime tương thích hoặc biên dịch static đúng, đặt execute bit/line endings, chọn platform phù hợp và thử final image **đúng môi trường triển khai**.

Không chỉ test `go build`/`npm build` ở builder stage rồi mặc định runtime stage chắc chắn khởi động được.

### 12.3. Nhóm 3 — Config/secret không hợp lệ

**Triệu chứng:** app in `missing required environment`, `invalid URL` hoặc `permission denied` khi đọc file.

**Chứng cứ:** danh sách **tên biến cần thiết** (không giá trị nhạy cảm), Compose env precedence, secret mount, UID/GID, config format/validation.

**Sửa:** dùng nguồn config đúng, biến bắt buộc fail fast với thông báo không lộ mật khẩu, đảm bảo secret được cấp đúng service, sửa quyền/file path, recreate container để nhận config mới.

Không bake production password vào image hoặc đặt secret trong command `--password=...` chỉ để vượt qua startup validation.

### 12.4. Nhóm 4 — Dependency chưa ready hoặc unreachable

**Triệu chứng:** `connection refused`/timeout/host lookup fail ngay khi startup.

**Chứng cứ:** network membership, service DNS, địa chỉ/port, dependency process/health state, authentication và thời điểm log.

**Sửa:** kết nối qua đúng service name và container port, định nghĩa healthcheck meaningful, dùng `depends_on: condition: service_healthy` cho startup order và **bounded retry/reconnect trong app** cho outage về sau.

Không publish database port ra host hoặc chuyển `network_mode: host` chỉ vì ứng dụng container không kết nối được tới `localhost`.

### 12.5. Nhóm 5 — Resource, filesystem hoặc app crash

**Triệu chứng:** OOMKilled, traceback memory, `permission denied`, `read-only filesystem`, crash native, host port bind fail.

**Chứng cứ:** memory metrics/events, resource limits, volume/mount permissions, stacktrace, OS/kernel diagnostics, port mapping.

**Sửa:** điều chỉnh budget và code để tránh memory leak, cấp quyền và writable mounts tối thiểu, sửa cổng/entrypoint đúng, kiểm tra health tests. Khi cần tăng tài nguyên, phải xác nhận host capacity còn đủ và downstream không bị bão hòa.

**Không** dùng `--privileged`, `chmod -R 777` hoặc tăng memory vô hạn theo kiểu thử-và-sai trên production.

### 12.6. Một thay đổi, một phép thử, một kết quả

Nếu bạn sửa **cùng lúc** Dockerfile, Compose env, port, restart policy và DB setup thì khi container chạy lại, bạn sẽ **không biết sửa nào giải quyết root cause**.

Quy trình tốt:

1. Ghi nhận config/image/exit code và timestamp ban đầu.
2. Đặt giả thuyết **có thể kiểm chứng**.
3. Thay đổi một lớp hợp lý hoặc dựng một lab tối thiểu.
4. Rebuild/recreate khi cần (không chỉ restart container cũ nếu image/config thay đổi).
5. Chạy lại phép thử trong cùng điều kiện.
6. So sánh logs, exit code, readiness và hành vi ứng dụng.

## 13. Quan sát và lưu bằng chứng khi container thoát quá nhanh

### 13.1. Không cần “docker exec trước khi container chết”

`docker exec` cần container **đang chạy**. Một container thoát trong 100 ms không có cửa sổ thực tế để người vận hành exec. Đừng thêm `sleep 10000` vào production entrypoint để tạo thời gian debug nếu điều đó làm thay đổi tính đúng đắn của ứng dụng.

Các cách phù hợp:

- Inspect logs/exit state của **container đã dừng**.
- Đọc Dockerfile/OCI config và Compose effective command.
- Chạy one-off **diagnostic command** trên image ở môi trường lab/staging, với tool có sẵn.
- Debug artifact ngoài image bằng binary inspection; hoặc dùng môi trường debug đặc biệt đã được phê duyệt.
- Tái hiện startup có logging bổ sung, không ghi secrets.

### 13.2. Có thể override entrypoint để kiểm tra, nhưng cần thận trọng

Với image có shell:

~~~bash
docker run --rm --entrypoint /bin/sh IMAGE_REF -c 'pwd; id; ls -la /app'
~~~

Lệnh này **bỏ qua entrypoint gốc**. Nó hữu ích nếu image có `/bin/sh`, `id` và `ls`, nhưng không chứng minh startup path thật đã đúng. Trên `scratch`/distroless image, shell thường không tồn tại. Với image production có permissions/network/secrets nhạy cảm, chỉ chạy trong môi trường được cấp quyền.

Nếu app phụ thuộc entrypoint làm việc setup, hãy xem startup script và xác minh từng bước, sau đó chạy thử lại **entrypoint gốc**.

### 13.3. Quan sát exit code bằng docker wait trong lab

Nếu cần chờ container đã được tạo kết thúc:

~~~bash
docker container wait CONTAINER_NAME
~~~

Lệnh trả về **exit code của container** khi nó kết thúc. Nếu bạn dùng với một container chạy lâu dài, lệnh có thể đợi cho tới khi nó dừng; không dùng như một lệnh kiểm tra không-blocking. Với CI, đặt timeout theo runner/shell nếu cần.

### 13.4. Logging có cấu trúc giúp tìm root cause

Thay vì:

~~~text
something went wrong
~~~

ứng dụng có thể log:

~~~text
event=startup phase=config status=ok
event=startup phase=dependency name=database host=db port=5432 status=retry
event=startup phase=dependency name=database status=failed reason=connection_refused
event=process_exit code=3
~~~

**Không đưa password/connection URL có credentials vào log.** Nên gắn container/service, image version, correlation ID (nếu phù hợp), startup phase và thời gian để so sánh giữa replicas. Khi dependency outage, logs nên rate-limited, tránh mỗi millisecond in lỗi giống nhau.

### 13.5. Không thể lấy lại mọi logs sau khi xóa container

`docker rm`/`docker compose down` có thể làm logs gắn với container biến mất theo logging driver và retention setup. Nếu cần postmortem, hãy thu thập logs/metadata có kiểm soát **trước khi xóa**, hoặc gửi stdout/stderr vào central logging được quản trị.

**Đừng dùng `docker system prune` khi sự cố còn đang điều tra**, vì nó có thể xóa stopped containers đang chứa bằng chứng.

## 14. Các ca sự cố điển hình và cách lập luận

### Ca 1 — Compose “Started” nhưng API Exited (0)

**Tình huống:**

~~~yaml
services:
  api:
    build: .
    command: ["npm", "run", "build"]
    restart: "no"
~~~

**Quan sát:** Compose báo container đã được start; vài giây sau `ps -a` cho thấy `Exited (0)`. Logs chỉ có output build bundle.

**Nguyên nhân:** `command:` chạy **build task một lần**, không chạy server. Đây không phải lỗi dependency hoặc Docker Engine.

**Sửa:** tách build khỏi runtime, chọn `CMD`/`command` khởi chạy application server ở foreground (ví dụ `node dist/server.js` nếu artifact thực tồn tại), rồi xác minh ứng dụng listen đúng port và health endpoint.

### Ca 2 — Node app không tìm thấy package sau multi-stage

**Tình huống:** trong builder stage `npm run build` thành công. Final image chỉ copy `dist/`, nhưng ứng dụng runtime vẫn cần `node_modules` production.

~~~text
Error: Cannot find module 'example-runtime-lib'
~~~

**Nguyên nhân:** final runtime image thiếu dependency. Điều này khác với lỗi copy sai source ở build stage; compile có thể thành công trong builder nhưng runtime vẫn cần packages.

**Sửa:** xác định production dependencies, copy/install chính xác vào runtime stage bằng workflow lockfile như `npm ci --omit=dev` khi phù hợp, hoặc bundle ứng dụng nếu toolchain hỗ trợ. Không copy toàn bộ dev dependencies/secrets theo kiểu bù thiếu mà chưa review.

### Ca 3 — Entrypoint script có mặt nhưng permission denied

**Tình huống:**

~~~dockerfile
FROM alpine:3.21
COPY start.sh /start.sh
ENTRYPOINT ["/start.sh"]
~~~

Container báo permission denied trước khi in bất kỳ application log nào.

**Nguyên nhân có thể:** file không có executable bit, parent path permissions hoặc mount policy. Không kết luận chỉ vì `start.sh` đã được `COPY`.

**Sửa:** kiểm tra mode/shebang/line endings; dùng `COPY --chmod=0755` khi phù hợp và bảo đảm user có quyền. Nếu script dùng Bash, image phải có interpreter tương thích; Alpine thường chỉ có BusyBox `/bin/sh` mặc định.

### Ca 4 — Container start trên laptop Arm nhưng lỗi trên x86 server

**Tình huống:** Dockerfile dùng builder tải một binary `linux/arm64` rồi copy sang final image dự kiến chạy `linux/amd64`.

~~~text
exec /app/server: exec format error
~~~

**Nguyên nhân có thể:** binary sai architecture hoặc format. Đây không phải lỗi quyền execute trong mọi trường hợp.

**Sửa:** xác minh `docker image inspect`, Buildx `--platform`, `TARGETARCH`/`TARGETOS` và artifact runtime; rebuild/test trên nền tảng mục tiêu. Nếu dùng OCI multi-platform image, đảm bảo manifest có đúng variants.

### Ca 5 — API chết trước database; restart tạm “có vẻ” chữa được

**Tình huống:** API thử connect DB một lần lúc start; DB chưa kịp initialize, API exit 1. Bật `restart: always` thì một lúc sau API tình cờ connect thành công.

**Phân tích:** restart loop đang vô tình làm cơ chế retry thay cho ứng dụng. Khi production DB mất 5 phút, có thể tạo hàng nghìn lần kết nối thất bại và spam logs; sai password sẽ **không tự đúng** sau nhiều retries.

**Sửa:** healthcheck có ý nghĩa cho DB, `depends_on: condition: service_healthy` trong startup Compose, bounded retries/backoff trong API, phân biệt authentication error là lỗi vĩnh viễn. Đảm bảo reconnect sau khi app đã chạy.

### Ca 6 — DATABASE_HOST=localhost trong Compose

**Tình huống:** API và DB là hai services, API log `connection refused to 127.0.0.1:5432`.

**Phân tích:** `localhost` là API container, không phải DB container. Publish DB port ra host là thay đổi **không cần thiết** cho container-to-container communication.

**Sửa:** dùng service DNS `db` và container port `5432` trên cùng network; kiểm tra DB listen, readiness, TLS, credentials và network membership. Không để lộ database host port ra toàn mạng chỉ để thử.

### Ca 7 — Container bị kill với exit 137

**Tình huống:** `docker inspect` cho `ExitCode=137`; log dừng giữa lúc xử lý file lớn.

**Phân tích:** exit code thường liên quan SIGKILL; có thể do cgroup OOM kill hoặc một thao tác kill/stop timeout. **Cần xem `.State.OOMKilled` và sự kiện/host metrics**, không khẳng định chỉ từ số 137.

**Sửa:** nếu OOM được xác minh, xem memory limit/peak, kích thước lô xử lý, concurrency, runtime heap và leak. Nếu do stop timeout, thiết kế graceful shutdown và giới hạn công việc đang xử lý.

### Ca 8 — Container healthy local nhưng ingress trả 502

**Tình huống:** ứng dụng listen `127.0.0.1:8080` bên trong container; healthcheck gọi cùng loopback nên trả 200; Nginx proxy container khác gọi qua `http://api:8080` thì connection refused.

**Phân tích:** listener chỉ bind loopback **của container API**. External network endpoints không thể dùng listener đó.

**Sửa:** với dịch vụ cần được containers khác truy cập, bind `0.0.0.0` hoặc interface phù hợp **bên trong container**; vẫn hạn chế host exposure ở `ports`/proxy/network policies. Không nhầm bind container `0.0.0.0` với bắt buộc mở cổng host cho Internet.

### Ca 9 — File cấu hình biến mất sau khi mount volume

**Tình huống:** image có `/app/config.yaml`. Compose lại mount một empty bind directory vào `/app`; runtime không còn thấy `config.yaml`.

**Phân tích:** mount có thể **che** nội dung có sẵn tại mountpoint trong image. Dockerfile `COPY` không đủ để đảm bảo file vẫn xuất hiện sau khi mounts được áp dụng.

**Sửa:** inspect `.Mounts`, xác nhận host path, chỉ mount đúng đường dẫn dữ liệu cần chia sẻ, không đè lên thư mục chứa binary/config trừ khi cố ý. Với database volume, không xóa volume chỉ vì app không tìm thấy file.

### Ca 10 — Read-only filesystem ngăn tạo file tạm

**Tình huống:**

~~~yaml
services:
  api:
    image: example/api:1
    read_only: true
~~~

Application muốn ghi `/tmp/cachefile` ngay lúc startup và báo read-only filesystem.

**Sửa:** nếu ghi file tạm là hợp lệ, có thể cung cấp `tmpfs`/volume được cấp quyền tối thiểu:

~~~yaml
services:
  api:
    image: example/api:1
    read_only: true
    tmpfs:
      - /tmp
~~~

**Đây là ví dụ kiến trúc**, có thể cần điều chỉnh mode/UID/quota theo container user; dữ liệu tmpfs không bền qua lifecycle. Không gỡ mọi hardening rồi cho rằng lỗi startup đã được xử lý an toàn.

## 15. Runbook điều tra an toàn ở môi trường thật

### 15.1. Giai đoạn 1 — Giữ bằng chứng trước khi thao tác

1. Xác nhận **Docker context**, host/cluster và service owner.
2. Ghi nhận **thời gian sự cố**, deployment commit/image digest và thao tác gần nhất.
3. Xác định chính xác container IDs (bao gồm các bản đã thoát).
4. Lưu logs/traces có giới hạn và che giá trị nhạy cảm.
5. Lấy `State.Status`, `ExitCode`, `OOMKilled`, `State.Error`, `RestartCount`, image ID, command và mounts.
6. Nếu sự cố liên quan production traffic, cân nhắc rollback hoặc chuyển traffic theo runbook để giảm tác động.

Không xóa container bằng `docker rm` hoặc dùng prune trước khi thu thập đủ chứng cứ. Không mở rộng quyền Docker socket/API cho tài khoản điều tra không có thẩm quyền.

### 15.2. Giai đoạn 2 — Tách lỗi trước và sau khi process chạy

| Giai đoạn | Dấu hiệu | Nguồn bằng chứng |
| --- | --- | --- |
| Pull/build | Manifest/auth/build errors | Registry/build output |
| OCI/container create | Invalid mount, port bind, executable errors | `docker compose up`/`docker run` stderr, `State.Error` |
| Application config | Fatal validation, missing secret | Startup logs, effective environment sources |
| Dependency init | DNS/TCP/TLS/auth/schema lỗi | App logs + dependency logs/health |
| Runtime | OOM, crash, SIGTERM, disk | Exit state, events, memory/filesystem metrics |
| Readiness | Process running nhưng chưa sẵn sàng | Health/readiness probe, request từ đúng network |

Tầng nào lỗi, tìm **owner của tầng đó**: build engineer, service developer, database owner, network/platform team hoặc security. Việc phân công dựa trên bằng chứng tránh đẩy mọi lỗi “container thoát” sang một đội vận hành duy nhất.

### 15.3. Giai đoạn 3 — Phép thử có kiểm soát

Trong staging/lab, tạo phép thử nhỏ nhất:

- Với `Exited (0)`: chạy lệnh thực để xem nó có phải one-off không.
- Với `127`: kiểm tra executable và PATH trên **final image**.
- Với config lỗi: truyền **giá trị giả an toàn** của đúng key và xác minh phân loại log đổi.
- Với DB race: đo health timeline và thử `service_healthy`/bounded retry.
- Với OOM: so sánh memory metrics và workload size, không dùng kết quả `docker stats` sau khi process đã chết làm kết luận duy nhất.

Không đưa credential thật vào lệnh CLI để thử nhanh. CLI arguments, shell history, Compose logs hoặc container metadata có thể làm lộ chúng.

### 15.4. Giai đoạn 4 — Sửa và phát hành đúng artifact

Khi nguyên nhân đã rõ:

1. Sửa source/Dockerfile/Compose/secret store theo owner.
2. Build image mới, kiểm tra final runtime stage và target platform.
3. Chạy unit/integration/startup tests, healthcheck và shutdown test.
4. Triển khai theo quy trình kiểm soát downtime/rolling/rollback.
5. Xác nhận **container mới đang chạy đúng image ID/digest và config**.
6. Quan sát ít nhất một chu kỳ health/readiness và traffic/worker job thực tế.
7. Đóng sự cố bằng **bằng chứng root cause và kết quả thử lại**, không chỉ ghi “restart xong”.

### 15.5. Mẫu báo cáo sự cố

~~~text
Incident ID:
Service / project / environment:
Docker context / host:
Container ID / image digest / platform:
Observed state and timestamps:
ExitCode / OOMKilled / State.Error:
Entrypoint + Cmd + WorkingDir + runtime UID:
Relevant sanitized log excerpt:
Dependency / network / mount status:
Hypothesis and evidence:
Minimal reproduction:
Confirmed root cause:
Change made:
Verification: process running, health, request/job test, restart/stop:
Rollback and follow-up owner:
~~~

Các trường `Entrypoint`/`Cmd` có thể chứa thông tin nhạy cảm nếu ứng dụng truyền secrets sai cách qua arguments. **Phải che dữ liệu trước khi chia sẻ báo cáo**.

## 16. Bài tập củng cố và tiêu chí đánh giá

### Bài A — Phân biệt kết thúc hợp lệ và lỗi

Xét các trường hợp:

| Container | Command | Trạng thái sau vài giây |
| --- | --- | --- |
| A | `echo report-done` | Exited (0) |
| B | `python app.py`, app crash vì thiếu config | Exited (2) |
| C | `npm run build`, trong service dự kiến chạy API | Exited (0) |
| D | `java -jar service.jar`, app chạy ổn | Running |
| E | `python worker.py` có `restart: always`, luôn crash | Restarting |

Hãy trả lời:

1. Trường hợp nào **thực sự là lỗi** xét theo nhiệm vụ của service?
2. Vì sao C đáng xem là lỗi triển khai dù exit code 0?
3. Vì sao E không có nghĩa lỗi đã được khắc phục?
4. Ở mỗi trường hợp, cần xem `Cmd`/`Entrypoint`, logs hay business job result?
5. Trong trường hợp A là một one-off job, cần giữ container running sau khi xong không?

### Bài B — Đọc đúng mã thoát và State

Một output minh họa:

~~~text
State.Status=exited
State.ExitCode=137
State.OOMKilled=false
State.StartedAt=...
State.FinishedAt=...
~~~

Trả lời:

- Có đủ bằng chứng để tuyên bố container bị OOM không?
- Tín hiệu nào có thể khiến code 137 xuất hiện?
- Bạn cần đọc thêm gì trong `docker events`, Docker daemon/host logs và lịch triển khai?
- Vì sao chỉ tăng `mem_limit` có thể là hành động sai?
- Nếu `.State.OOMKilled=true`, kế hoạch điều tra memory leak/workload/quota thay đổi thế nào?

### Bài C — Sửa CMD/ENTRYPOINT và xử lý background

Dockerfile:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py .
CMD ["sh", "-c", "python app.py &"]
~~~

Hãy giải thích:

1. Process nào là PID 1?
2. Vì sao shell có thể thoát ngay và Docker cho container Exited?
3. Cách sửa theo exec form nào chạy Python foreground?
4. Nếu cần entrypoint script kiểm tra env trước khi chạy app, vì sao nên dùng `exec`?
5. Nếu app.py thực ra là batch one-off, cách xử lý có khác không?

### Bài D — Chẩn đoán lỗi “file tồn tại nhưng không chạy”

Một container có `/app/server` nhưng startup báo `no such file or directory`. Hãy lập ít nhất bốn giả thuyết:

- File bị mount che khuất.
- Executable phụ thuộc ELF interpreter không có trong image.
- Script shebang trỏ tới interpreter không tồn tại.
- Binary là artifact sai platform/ABI.
- Working directory/entrypoint path sai.

Hãy phân biệt những giả thuyết trên với `permission denied` và `exec format error`. Nêu công cụ inspection phù hợp và vì sao image `scratch` có thể không cho chạy `/bin/sh` để debug.

### Bài E — Tìm lỗi biến môi trường

File `.env` chứa:

~~~dotenv
APP_MODE=production
~~~

Compose file:

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      LOG_LEVEL: "info"
~~~

App báo `APP_MODE is required`. Hãy giải thích vì sao `.env` không tự làm biến xuất hiện trong container và sửa Compose theo hai cách phù hợp:

1. Nội suy `APP_MODE` từ `.env` vào `environment:`.
2. Dùng một service-level `env_file:` khi thích hợp.

Đối với API key, vì sao không nên in `docker compose config` chứa toàn bộ values vào CI log? Cần dùng secret manager/Compose secrets thế nào để tránh đưa credential vào Dockerfile?

### Bài F — Phân biệt sai DNS với dependency chưa ready

Cho services `api` và `db` trong cùng project Compose:

1. Nếu API dùng host `localhost`, nó đang connect tới đâu?
2. Nếu dùng host `db` nhưng báo `connection refused`, bạn kiểm tra gì tiếp?
3. Vì sao `depends_on: [db]` không bảo đảm database đã tiếp nhận kết nối?
4. `depends_on: condition: service_healthy` giải quyết được điều gì ở thời điểm khởi động?
5. Điều gì xảy ra nếu database mất kết nối **sau khi** API đã ready?
6. Vì sao database TCP ready chưa chắc schema và user authentication đã sẵn sàng?
7. Thiết kế bounded retry/backoff và phân loại lỗi không retry được.

### Bài G — Thực hành lab có ba kết quả khác nhau

Theo lab phần 10:

1. Build và chạy Compose đúng, xác minh `api` chỉ khởi động sau khi `dependency` healthy.
2. Dùng one-off `run --no-deps -e APP_MODE=invalid` để tạo `CONFIG_ERROR` và exit 2.
3. Dùng `DEP_HOST=does-not-exist` để tạo `DEPENDENCY_ERROR` và exit 3.
4. Chuyển `depends_on` về short syntax, tăng delay và đo timeline logs khi API cố connect sớm.
5. Khôi phục `service_healthy` và chứng minh API ready trong lab.
6. Ghi từng lần: command, container ID, logs, exit code, giả thuyết, thay đổi và kết quả.
7. Dọn project lab, không chạy prune toàn Docker Engine.

**Tiêu chí:** không chỉ ghi “container đã chạy”, mà phải phân biệt success của **Docker process**, **application readiness** và **connectivity**.

### Bài H — Lỗi tài nguyên và filesystem

Một service Python cần ghi file tạm lúc startup, image chạy với:

~~~yaml
services:
  api:
    image: example/api:1
    user: "10001:10001"
    read_only: true
~~~

Hãy đề xuất:

- Làm sao xác định lỗi do `read_only`, volume ownership hay disk full?
- Nếu chỉ cần tệp tạm, `tmpfs` có thể giúp thế nào?
- Nếu cần dữ liệu bền, phải chọn volume/storage ra sao?
- Tại sao `--privileged` hoặc `chmod 777` không phải remediation phù hợp?
- Giữ nguyên user không phải root, bạn sẽ chứng minh lại startup thành công thế nào?

### Bài I — Viết runbook cho một ca production

Trong đợt deploy mới, ba replicas API đều `Restarting (1)`. Image digest mới vừa thay đổi, container logs chỉ có:

~~~text
CONFIG_ERROR: DATABASE_URL missing
~~~

Hãy viết ghi chú sự cố có:

1. Docker context, project, service, digest/platform, deployment timestamp.
2. Exit code, restart count, application logs và nhãn từng replica.
3. Nguồn config nào không cấp `DATABASE_URL` đúng cho container.
4. Cách kiểm tra không làm lộ password trong logs/ticket.
5. Phương án rollback nếu API đang gián đoạn.
6. Cách sửa/recreate các replicas có kiểm soát và kiểm tra readiness.
7. Bài test CI cần thêm để ngăn lỗi lặp lại.

**Không đưa mật khẩu thật vào đề bài hoặc câu trả lời.**

## 17. Checklist chẩn đoán và xác minh sau sửa

| Hạng mục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Context | Docker CLI đang nói với Engine nào? | `docker context show` |
| Project | Có dùng đúng Compose YAML và project name? | `docker compose config`, `-f`/`-p` |
| Role | Container có nên chạy lâu dài? | Service contract, Dockerfile `CMD` |
| State | `Exited`, `Created`, `Restarting` hay `Unhealthy`? | `docker ps -a`/`compose ps -a` |
| Exit code | 0, 1, 2, 126, 127, 137… có nghĩa gì trong ngữ cảnh? | `docker inspect`, CLI stderr |
| OOM | Có `.State.OOMKilled` và memory evidence không? | Inspect, host metrics |
| Timestamps | Process thoát trước hay sau dependency startup? | `StartedAt`/`FinishedAt` và logs |
| Entrypoint/CMD | Process chính có chạy đúng executable? | `Config.Entrypoint`/`Config.Cmd` |
| Shell/PID1 | Có shell chạy background hoặc nuốt signal không? | Dockerfile/entrypoint script |
| Working directory | Script/artifact có trong đúng path? | `WORKDIR`/`working_dir`, final image |
| Permissions | UID có quyền execute/read/write nơi cần thiết? | `Config.User`, mounts/mode |
| Platform | Binary và image có đúng architecture/ABI? | Buildx/image inspect |
| Runtime libs | ELF loader/shared libraries có đủ? | Package/binary inspection |
| Config | Env/secret/file có được cấp cho **container** không? | Compose model, secret mounts |
| DNS/network | App dùng đúng service hostname/container port? | DNS/TCP từ đúng network |
| Readiness | Dependency đã ready hay chỉ process running? | Healthcheck và dependency logs |
| Retry | App phân biệt lỗi transient/permanent? | Retry logs, timeout/backoff settings |
| Storage | Có disk full, quota, readonly mount, volume ownership? | Host/container metrics |
| Restart policy | Có che một crash loop không? | Restart count, policy, first failure |
| Artifact | Container mới có thực sự dùng image đã sửa? | Image ID/digest và deploy record |
| Exposure | Fix có vô tình publish port hoặc cấp privileged không? | `ports`/`HostConfig`, security review |
| Recovery | Có rollback và không xóa dữ liệu bằng prune? | Backup/change plan |
| Application test | HTTP endpoint/worker job có hoạt động thực? | Smoke/integration test |
| Graceful stop | Container có xử lý stop signal đúng? | Stop test, signal logs |
| Closure | Root cause và bằng chứng sau sửa đã được lưu? | Incident ticket/runbook |

## 18. Tóm tắt những điểm không nên nhầm

| Nhận định | Đúng hay sai? | Vì sao |
| --- | --- | --- |
| Container `Exited (0)` luôn bị lỗi | **Sai** | One-off command có thể hoàn thành đúng |
| Docker trả về ID là API đã ready | **Sai** | ID/start chỉ phản ánh vòng đời container |
| `EXPOSE 8080` giữ server sống | **Sai** | Chỉ là metadata cổng |
| Chạy server với `&` để nền giúp Docker vận hành tốt | **Sai** | Shell PID1 có thể thoát và tín hiệu bị sai |
| Compose `command` có thể ghi đè Dockerfile `CMD` | **Đúng** | Cần xem effective container config |
| Logs rỗng chứng minh không có lỗi | **Sai** | Exec/runtime có thể lỗi trước process |
| Exit 137 luôn là OOM | **Sai** | Có thể SIGKILL do nguyên nhân khác |
| Lỗi `no such file` luôn nghĩa binary không tồn tại | **Sai** | Interpreter/ELF loader có thể thiếu |
| `localhost` trong API container là DB container | **Sai** | Loopback thuộc API container |
| `depends_on` dạng ngắn đợi DB ready | **Sai** | Chủ yếu điều phối thứ tự start |
| `service_healthy` loại bỏ nhu cầu retry trong ứng dụng | **Sai** | Dependency có thể lỗi sau startup |
| HEALTHCHECK unhealthy tự restart container theo Engine mặc định | **Sai** | Health và restart là cơ chế riêng |
| `restart: always` sửa sai credential | **Sai** | Chỉ lặp lại lỗi |
| `docker exec` vào container đã exited để đọc file | **Sai** | Exec cần container đang chạy |
| Sửa Dockerfile nghĩa container cũ đã cập nhật | **Sai** | Cần build/recreate/deploy artifact mới |
| Xóa container/prune là bước tốt trước khi giữ evidence | **Sai** | Có thể mất logs/metadata/writable layer |

**Kết luận:** container thoát ngay chỉ là **triệu chứng**. Chẩn đoán đúng bắt đầu từ **vai trò của lệnh chạy**, tiếp theo là **ENTRYPOINT/CMD/PID 1**, **cấu hình môi trường và file**, **tính sẵn sàng của phụ thuộc**, rồi mới đến **resource và runtime events**. Hãy đọc `ps -a`, `logs`, `inspect`, Compose config, dependency health và **exit state**; tái hiện trên lab, sửa đúng nguyên nhân, triển khai đúng image rồi xác minh **readiness và chức năng**. Không che sự cố bằng restart loop, container sleep vô hạn, quyền đặc biệt hoặc xóa dữ liệu chẩn đoán.

### Tài liệu tham khảo chính thức

- [Docker CLI: docker container ls (docker ps)](https://docs.docker.com/reference/cli/docker/container/ls/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker container run và các mã trả về](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker container wait](https://docs.docker.com/reference/cli/docker/container/wait/)
- [Docker CLI: docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker CLI: docker events](https://docs.docker.com/reference/cli/docker/system/events/)
- [Docker CLI: docker stats](https://docs.docker.com/reference/cli/docker/container/stats/)
- [Dockerfile reference: CMD, ENTRYPOINT, WORKDIR, COPY, STOPSIGNAL](https://docs.docker.com/reference/dockerfile/)
- [Docker Engine: Start containers automatically / restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Compose: Startup order và service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose Specification: services, command, entrypoint, healthcheck, depends_on](https://docs.docker.com/reference/compose-file/services/)
- [Docker CLI: docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI: docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker CLI: docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker CLI: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose: Networking and service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose: Environment variables in containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Engine: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker Engine: Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)






