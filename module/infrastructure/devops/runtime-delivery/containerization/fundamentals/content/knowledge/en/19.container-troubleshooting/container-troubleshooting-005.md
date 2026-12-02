# Container thoát ngay do lệnh khởi chạy, đối số hoặc thiếu dependency

Trong chương **Chẩn đoán các lỗi container thường gặp**, một container vừa được tạo đã chuyển sang trạng thái Exited thường khiến người vận hành nghĩ rằng Docker Engine gặp lỗi. Trên thực tế, container có thể đã khởi chạy đúng như thiết kế: runtime tạo môi trường, chạy tiến trình chính, rồi tiến trình đó kết thúc. Container sống theo vòng đời của tiến trình chính; khi tiến trình kết thúc, container chuyển sang trạng thái dừng và ghi nhận exit code.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, cần lần theo chuỗi từ image, cấu hình ENTRYPOINT/CMD, command và arguments lúc tạo container, đến executable, interpreter, thư viện, biến môi trường, filesystem và dependency mà ứng dụng cần. Một sai khác nhỏ như tên file, đường dẫn, dấu nháy, quyền thực thi, kiến trúc CPU hoặc một shared library bị thiếu đều có thể khiến tiến trình thoát ngay. Cách chẩn đoán hiệu quả bắt đầu từ trạng thái và log của container, sau đó kiểm tra lệnh thực tế và môi trường chạy theo từng lớp.

## 1. Hiểu đúng hiện tượng container thoát ngay

Container không phải một máy ảo luôn chạy nền. Container là một nhóm tiến trình được runtime khởi chạy trong các namespace và cgroup. Khi tiến trình được chỉ định làm tiến trình chính kết thúc, runtime ghi nhận trạng thái và exit code của container.

Ví dụ:

~~~bash
docker run --name short-job alpine:3.20 echo "finished"
docker ps -a --filter name=short-job
~~~

Lệnh echo in thông điệp rồi kết thúc thành công. Container ở trạng thái Exited với exit code 0. Đây là hành vi bình thường đối với một tác vụ chạy một lần.

Ngược lại, một web server thường phải tiếp tục chạy để nhận request. Nếu tiến trình server thoát sau khi khởi động, container sẽ dừng dù image đã build thành công và container đã được tạo thành công.

### 1.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Hướng kiểm tra |
|---|---|---|
| Created | Container đã được tạo nhưng chưa chạy | Kiểm tra cấu hình và lệnh trước khi start |
| Running | Tiến trình chính đang chạy | Kiểm tra logs, health và metrics |
| Exited (0) | Tiến trình kết thúc với mã thành công | Xác định ứng dụng có phải job chạy một lần hay không |
| Exited (khác 0) | Tiến trình báo lỗi hoặc bị kết thúc bất thường | Đọc exit code, logs và trạng thái |
| Restarting | Runtime đang thử khởi động lại theo restart policy | Kiểm tra lỗi gốc và số lần restart |
| Dead | Runtime không thể quản lý container theo trạng thái bình thường | Kiểm tra daemon và runtime events |

Một container Exited không nhất thiết là lỗi. Job migration, batch processing hoặc command kiểm tra có thể chạy xong rồi thoát với mã 0. Điều quan trọng là trạng thái có phù hợp với vai trò của container hay không.

### 1.2. Container được giữ sống bởi tiến trình chính

Một image server cần chạy tiến trình ở foreground. Ví dụ:

~~~dockerfile
FROM nginx:alpine
CMD ["nginx", "-g", "daemon off;"]
~~~

Nginx được yêu cầu không daemonize để tiến trình chính tiếp tục chạy ở foreground. Nếu một script khởi chạy server rồi đưa server xuống background và tự kết thúc, container có thể thoát khi script kết thúc.

Không dùng lệnh như sleep vô hạn để che lỗi của tiến trình ứng dụng. Hãy để đúng server hoặc worker làm tiến trình chính, hoặc dùng process supervisor có chủ đích khi container thực sự quản lý nhiều tiến trình.

### 1.3. Phân biệt Exited, unhealthy và restart

Health check và process state là hai thông tin khác nhau:

- Exited cho biết tiến trình chính đã kết thúc.
- Running cho biết tiến trình chính vẫn tồn tại.
- Unhealthy cho biết health check thất bại theo ngưỡng đã cấu hình.
- Restarting cho biết runtime đang khởi động lại container theo chính sách.

Container ở trạng thái unhealthy vẫn có thể đang Running. Docker Engine không tự động restart container chỉ vì health check chuyển sang unhealthy; restart policy chủ yếu phản ứng khi tiến trình container kết thúc. Orchestrator có thể có hành vi xử lý health khác.

Vì vậy, không dùng health status thay cho việc kiểm tra exit code và process state.

## 2. Quy trình chẩn đoán ban đầu

Khi container thoát ngay, thu thập bằng chứng trước khi xóa hoặc tạo lại container. Thứ tự cơ bản:

1. Xác định đúng container và image.
2. Xem trạng thái, exit code, thời điểm kết thúc và OOMKilled.
3. Đọc stdout/stderr của tiến trình.
4. Xem command, entrypoint và arguments thực tế.
5. Kiểm tra executable, file script, interpreter và quyền.
6. Kiểm tra dependency, thư viện và kiến trúc.
7. Kiểm tra environment, working directory, mount và user.
8. Thử chạy có kiểm soát trong môi trường debug.
9. Sửa cấu hình hoặc image tại nguồn rồi tái tạo container.
10. Xác minh tiến trình ở trạng thái mong muốn và ghi nhận nguyên nhân.

### 2.1. Liệt kê container đã dừng

~~~bash
docker ps -a
~~~

Để tránh ID bị rút gọn và xem đầy đủ command:

~~~bash
docker ps -a --no-trunc
~~~

Có thể lọc theo tên:

~~~bash
docker ps -a --filter name=api
~~~

Nếu dùng Compose:

~~~bash
docker compose ps --all
~~~

Không vội chạy docker rm hoặc docker compose down trước khi lưu thông tin cần thiết. Xóa container có thể làm mất trạng thái, metadata và một phần bằng chứng cần cho điều tra.

### 2.2. Xem trạng thái chi tiết bằng inspect

~~~bash
docker inspect api
~~~

Một output gọn hơn:

~~~bash
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} Error={{.State.Error}} OOMKilled={{.State.OOMKilled}} StartedAt={{.State.StartedAt}} FinishedAt={{.State.FinishedAt}} RestartCount={{.RestartCount}}' api
~~~

Các trường đáng chú ý:

- State.Status: trạng thái hiện tại.
- State.ExitCode: mã thoát của tiến trình chính.
- State.Error: lỗi runtime được ghi nhận nếu có.
- State.OOMKilled: container có bị đánh dấu kết thúc do OOM hay không.
- State.StartedAt và FinishedAt: thời điểm bắt đầu và kết thúc.
- RestartCount: số lần container đã được restart.

Exit code cần được diễn giải cùng log và State.Error. Không thể kết luận nguyên nhân chỉ từ một mã thoát.

### 2.3. Đọc logs

~~~bash
docker logs api
~~~

Giới hạn số dòng và thêm timestamp:

~~~bash
docker logs --timestamps --tail 200 api
~~~

Lấy log trong một khoảng thời gian:

~~~bash
docker logs --since 10m api
~~~

Nếu container restart liên tục, xem cả log của các lần khởi chạy gần nhất. Dùng tùy chọn phù hợp của Docker CLI và logging driver đang dùng.

Docker logs đọc stdout và stderr mà logging driver lưu lại. Nếu ứng dụng chỉ ghi log vào file bên trong container, lệnh này có thể không có thông tin hữu ích. Trong trường hợp đó cần kiểm tra đường dẫn log, mount và cấu hình logger.

### 2.4. Giữ lại container để điều tra

Tránh dùng --rm trong lần chạy chẩn đoán đầu tiên nếu cần xem container sau khi nó thoát:

~~~bash
docker run --name api-debug example/api:1.0
~~~

Khi tiến trình kết thúc, container vẫn còn để inspect và đọc logs. Nếu dùng --rm, Docker tự xóa container sau khi kết thúc; điều đó tiện cho tác vụ ngắn nhưng làm mất đối tượng để kiểm tra sau đó.

Không xóa container production trước khi thu thập logs, exit code, inspect metadata và thông tin liên quan.

## 3. Đọc và diễn giải exit code

Exit code là số nguyên mà tiến trình chính trả về cho hệ điều hành. Quy ước chung là 0 biểu thị thành công, còn giá trị khác 0 biểu thị một dạng lỗi hoặc trạng thái đặc biệt do chương trình định nghĩa.

| Exit code thường gặp | Cách hiểu phổ biến | Điều cần xác minh |
|---:|---|---|
| 0 | Tiến trình kết thúc thành công | Job có phải chạy một lần hay server đáng lẽ phải tiếp tục? |
| 1 | Lỗi tổng quát do ứng dụng hoặc shell báo | Đọc log và thông báo ứng dụng |
| 2 | Lỗi cú pháp hoặc cách dùng trong một số command | Kiểm tra arguments và usage |
| 126 | Command được tìm thấy nhưng không thể thực thi trong shell | Kiểm tra quyền, filesystem mount và format |
| 127 | Command không tìm thấy trong shell | Kiểm tra tên, PATH và image |
| 128+n | Tiến trình kết thúc do signal n theo quy ước shell phổ biến | Xác minh signal và cách runtime ghi nhận |
| 137 | Thường tương ứng SIGKILL (128+9) | Kiểm tra OOMKilled, thao tác kill và host events |
| 139 | Thường tương ứng SIGSEGV (128+11) | Kiểm tra crash, native library và core dump |
| 143 | Thường tương ứng SIGTERM (128+15) | Kiểm tra ai gửi signal và shutdown behavior |

Đây là quy ước thường gặp, không phải bảng ánh xạ nguyên nhân tuyệt đối cho mọi ứng dụng. Một chương trình có thể tự chọn exit code; runtime, shell hoặc wrapper cũng có thể biến đổi mã thoát.

### 3.1. Exit code 0 nhưng container vẫn thoát

Ví dụ:

~~~bash
docker run --name report-job alpine:3.20 sh -c 'echo report generated'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' report-job
~~~

Tiến trình echo kết thúc bình thường nên container chuyển sang Exited (0). Nếu mục tiêu là chạy batch job, đây có thể là kết quả mong muốn.

Nếu mục tiêu là chạy API server, hãy kiểm tra vì sao command chỉ thực hiện một thao tác ngắn rồi kết thúc. Có thể Dockerfile đang dùng sai CMD, script không gọi server, hoặc server bị đưa xuống background.

### 3.2. Exit code 1 hoặc 2

Exit code 1 thường quá chung để suy ra nguyên nhân. Ứng dụng có thể trả 1 khi thiếu config, không kết nối được database hoặc gặp exception.

Exit code 2 có thể xuất hiện khi command nhận sai arguments hoặc in usage. Hãy đọc stderr và chạy command với help/usage trong môi trường tương thích nếu có thể.

Ví dụ:

~~~bash
docker logs --tail 100 api
~~~

Nếu logs cho thấy "unknown option", "missing argument" hoặc usage message, so sánh command thực tế với command mà ứng dụng hỗ trợ.

### 3.3. Exit code 126 và 127

126 thường cho biết shell tìm thấy command nhưng không thể thực thi. Nguyên nhân có thể gồm:

- File không có quyền execute.
- Filesystem được mount với tùy chọn noexec.
- Interpreter trong shebang không tồn tại.
- Định dạng executable không hợp lệ.
- User hiện tại không có quyền truy cập file hoặc thư mục cha.

127 thường cho biết shell không tìm thấy command. Có thể tên executable sai, package chưa được cài, PATH không chứa thư mục binary hoặc command chỉ tồn tại trong build stage.

Hai mã này là gợi ý tốt để kiểm tra command và filesystem, nhưng vẫn cần đọc thông báo lỗi cụ thể.

### 3.4. Exit code 137 và OOM

137 thường được hiểu là tiến trình nhận SIGKILL. OOM killer có thể gửi SIGKILL khi cgroup hoặc host thiếu memory, nhưng cũng có thể người vận hành hoặc hệ thống khác gửi kill -9.

Kiểm tra:

~~~bash
docker inspect --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' api
~~~

Trên Linux, có thể cần xem kernel log hoặc cgroup memory events. Exit 137 một mình không chứng minh OOM. Nếu OOMKilled là true, điều tra memory usage, memory limit, parent cgroup và workload tại thời điểm xảy ra.

### 3.5. Exit code 143

143 thường tương ứng SIGTERM. Container có thể kết thúc với mã này khi người vận hành chạy docker stop, Compose dừng project, orchestrator thay thế instance hoặc host shutdown.

Nếu tiến trình nhận SIGTERM rồi kết thúc có kiểm soát, đây không phải lỗi khởi động. Nếu container thoát ngay sau khi deploy, xem deployment events và thời điểm nhận signal để phân biệt ứng dụng tự thoát với hệ thống đang thay thế container.

## 4. ENTRYPOINT và CMD quyết định lệnh khởi chạy

Docker image có thể định nghĩa ENTRYPOINT và CMD. Hai chỉ thị kết hợp để tạo command mặc định khi container bắt đầu.

### 4.1. CMD cung cấp command hoặc arguments mặc định

Ví dụ:

~~~dockerfile
FROM alpine:3.20
CMD ["echo", "hello"]
~~~

Chạy image không truyền command sẽ thực thi echo hello. Nếu chạy:

~~~bash
docker run --rm example/hello:1.0 echo "custom command"
~~~

command được truyền vào thay thế CMD mặc định.

### 4.2. ENTRYPOINT xác định executable chính

Ví dụ:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["echo"]
CMD ["hello"]
~~~

Lệnh mặc định là echo hello. Khi truyền arguments:

~~~bash
docker run --rm example/echo:1.0 "container started"
~~~

arguments mới được đưa cho ENTRYPOINT, tạo thành echo "container started".

Điều này hữu ích khi image được thiết kế như một executable chuyên dụng. Tuy nhiên, cần hiểu rõ cách arguments được ghép để tránh vô tình truyền sai tham số.

### 4.3. Bảng kết hợp ENTRYPOINT và CMD

| Dockerfile | Lệnh hiệu lực mặc định |
|---|---|
| Chỉ CMD ["app", "--serve"] | app --serve |
| ENTRYPOINT ["app"], CMD ["--serve"] | app --serve |
| ENTRYPOINT ["app", "--mode"], CMD ["prod"] | app --mode prod |
| Chỉ ENTRYPOINT ["app"] | app |

Khi cần thay đổi command trong lúc chạy, phải phân biệt override CMD với override ENTRYPOINT. Truyền command sau tên image thường thay CMD hoặc trở thành arguments cho ENTRYPOINT đã cấu hình.

### 4.4. Override ENTRYPOINT khi debug

Docker CLI có tùy chọn --entrypoint:

~~~bash
docker run --rm --entrypoint /bin/sh example/app:1.0
~~~

Lệnh này thay executable mặc định bằng shell. Chỉ dùng nếu image thực sự có /bin/sh và môi trường cho phép.

Với image distroless hoặc scratch, shell có thể không tồn tại. Khi đó cần dùng image debug riêng hoặc công cụ kiểm tra filesystem từ host; không nên kết luận image bị lỗi chỉ vì không có shell.

### 4.5. Kiểm tra cấu hình command trong image và container

Xem cấu hình image:

~~~bash
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} Workdir={{.Config.WorkingDir}} User={{.Config.User}}' example/app:1.0
~~~

Xem cấu hình container:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' api
~~~

Path và Args giúp xác định executable cùng arguments mà Docker ghi nhận cho container. Đối chiếu với Dockerfile, Compose và command override lúc tạo container.

## 5. Shell form và exec form

Dockerfile hỗ trợ hai cách viết phổ biến cho CMD và ENTRYPOINT.

### 5.1. Exec form

Exec form dùng JSON array:

~~~dockerfile
CMD ["node", "server.js"]
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Ưu điểm:

- Chạy executable trực tiếp, không tự thêm shell.
- Arguments được truyền rõ ràng.
- Không phụ thuộc shell có trong image.
- Tiến trình ứng dụng thường trở thành PID 1 trong container nếu không có wrapper.
- Signal từ runtime có thể được gửi trực tiếp tới tiến trình chính.

Exec form không tự mở rộng biến môi trường shell. Ví dụ:

~~~dockerfile
CMD ["sh", "-c", "echo $APP_MODE"]
~~~

Ở đây shell được gọi tường minh nên shell mới mở rộng APP_MODE. Nếu viết CMD ["echo", "$APP_MODE"], chuỗi $APP_MODE được truyền nguyên văn cho echo, không tự được shell thay bằng giá trị biến.

### 5.2. Shell form

Shell form dùng chuỗi:

~~~dockerfile
CMD node server.js
~~~

Trên Linux, Docker thường thực thi qua shell mặc định tương ứng, thường là /bin/sh -c. Điều này cho phép shell expansion, pipeline và các toán tử shell, nhưng có thể làm shell trở thành PID 1 hoặc làm signal không tới tiến trình ứng dụng như mong muốn nếu không dùng exec.

Ví dụ:

~~~dockerfile
CMD echo "mode=$APP_MODE" && node server.js
~~~

Shell sẽ mở rộng biến môi trường và chạy các command nối tiếp. Nếu node server.js kết thúc hoặc không được khởi chạy, container cũng có thể thoát.

### 5.3. Lỗi dùng biến trong exec form

Sai:

~~~dockerfile
CMD ["node", "$APP_SCRIPT"]
~~~

Docker không tự mở rộng $APP_SCRIPT vì không có shell. Node nhận chuỗi đó như tên script.

Có thể dùng shell một cách tường minh:

~~~dockerfile
CMD ["sh", "-c", "exec node \"$APP_SCRIPT\""]
~~~

Hoặc tốt hơn, nếu script cố định:

~~~dockerfile
CMD ["node", "server.js"]
~~~

Chỉ dùng shell khi cần expansion hoặc logic shell. Nếu command có thể biểu diễn bằng exec form, cách đó thường rõ ràng hơn.

### 5.4. Signal và PID 1

Tiến trình PID 1 trong container có trách nhiệm xử lý signal và thu hồi process con theo đặc điểm của init process. Nếu shell giữ vai trò PID 1 và chạy ứng dụng như process con mà không chuyển tiếp signal đúng cách, docker stop có thể khiến ứng dụng không shutdown như mong đợi.

Dùng exec trong shell wrapper:

~~~sh
#!/bin/sh
set -eu
exec /app/server --config /etc/app/config.yml
~~~

exec thay shell bằng ứng dụng. Điều này giúp ứng dụng nhận signal trực tiếp hơn và exit code của ứng dụng được phản ánh rõ hơn.

Nếu container cần quản lý nhiều tiến trình con, cân nhắc init nhỏ hoặc supervisor phù hợp. Không khởi chạy nhiều daemon bằng cách nối lệnh nền rồi để shell kết thúc.

## 6. Arguments sai hoặc thiếu

Command có thể tồn tại nhưng arguments không hợp lệ. Một số ứng dụng thoát ngay khi:

- Thiếu tham số bắt buộc.
- Nhận flag không được hỗ trợ.
- Giá trị của flag sai định dạng.
- Đường dẫn cấu hình không tồn tại.
- Hai tùy chọn mâu thuẫn.
- Biến môi trường dùng để tạo arguments rỗng hoặc sai.
- Script parse arguments khác với cách Docker truyền chuỗi.

Ví dụ:

~~~bash
docker run --name api example/api:1.0 --port
~~~

Nếu ứng dụng yêu cầu giá trị sau --port, command có thể in usage rồi thoát. Cần đọc logs để biết cách gọi đúng.

### 6.1. Phân biệt một chuỗi và nhiều arguments

Với exec form:

~~~dockerfile
CMD ["app", "--port", "8080", "--mode", "production"]
~~~

Mỗi phần tử JSON là một argument riêng.

Không viết:

~~~dockerfile
CMD ["app --port 8080"]
~~~

Trong trường hợp này, Docker cố tìm executable có tên nguyên chuỗi app --port 8080, thay vì chạy app với các arguments. Kết quả thường là command not found hoặc executable không thể khởi chạy.

### 6.2. Quoting và khoảng trắng

Khi gọi docker run qua shell, có nhiều lớp parsing:

1. Shell trên host phân tích command người dùng nhập.
2. Docker CLI nhận các argument đã được host shell tách.
3. Docker truyền command và arguments vào container.
4. Nếu dùng shell form hoặc gọi sh -c, shell bên trong container phân tích thêm một lần.

Dấu nháy cần được đặt đúng lớp. Một chuỗi có khoảng trắng phải được quote để host shell không tách thành nhiều argument ngoài ý muốn.

Ví dụ:

~~~bash
docker run --rm alpine:3.20 sh -c 'printf "%s\n" "hello container"'
~~~

Không dùng chuỗi command shell như một argument duy nhất nếu executable bên trong container không phải shell.

### 6.3. Shell script parse arguments

Script nên kiểm tra tham số bắt buộc và báo lỗi rõ ràng:

~~~sh
#!/bin/sh
set -eu

if [ "$#" -lt 1 ]; then
  echo "Usage: start.sh CONFIG_PATH" >&2
  exit 2
fi

CONFIG_PATH="$1"

if [ ! -r "$CONFIG_PATH" ]; then
  echo "Cannot read config: $CONFIG_PATH" >&2
  exit 1
fi

exec /app/server --config "$CONFIG_PATH"
~~~

Kiểm tra đầu vào sớm giúp log nêu nguyên nhân cụ thể thay vì để ứng dụng thất bại sâu hơn với một thông báo khó hiểu.

## 7. Executable không tồn tại hoặc không nằm trong PATH

Một lỗi phổ biến là Dockerfile gọi executable chưa được cài trong runtime image.

Ví dụ:

~~~dockerfile
FROM alpine:3.20
CMD ["bash", "start.sh"]
~~~

Alpine mặc định không nhất thiết có bash. Nếu chỉ có /bin/sh, command bash có thể thoát với lỗi not found và exit code 127.

Có ba hướng xử lý:

- Đổi script để tương thích POSIX sh và gọi /bin/sh.
- Cài bash trong runtime nếu ứng dụng thực sự cần bash.
- Chọn base image có shell và dependency phù hợp.

Không cài thêm package chỉ để né một lỗi có thể giải quyết bằng cách dùng shell sẵn có và tương thích.

### 7.1. Kiểm tra PATH

Executable có thể tồn tại nhưng không nằm trong PATH của container.

Dockerfile có thể khai báo:

~~~dockerfile
ENV PATH="/opt/app/bin:/usr/local/bin:/usr/bin:/bin"
~~~

Nếu gọi command bằng tên ngắn, shell hoặc runtime tìm executable qua PATH. Dùng đường dẫn tuyệt đối có thể giúp loại trừ lỗi PATH:

~~~dockerfile
ENTRYPOINT ["/opt/app/bin/server"]
~~~

Kiểm tra PATH hiệu lực qua inspect hoặc một command debug tương thích. Không giả định PATH của host giống PATH trong image.

### 7.2. Working directory không đúng

Nếu command dùng đường dẫn tương đối, kết quả phụ thuộc WorkingDir:

~~~dockerfile
WORKDIR /app
CMD ["node", "server.js"]
~~~

Nếu server.js không nằm trong /app, Node có thể báo không tìm thấy module. Kiểm tra:

~~~bash
docker image inspect --format '{{.Config.WorkingDir}}' example/app:1.0
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' api
~~~

Đường dẫn tương đối trong script cũng được giải quyết từ working directory hiện tại, không nhất thiết từ vị trí file script.

### 7.3. Mount che khuất file trong image

Một bind mount hoặc volume gắn vào thư mục có sẵn trong image có thể che nội dung ban đầu của thư mục đó.

Ví dụ image có /app/server, nhưng Compose mount thư mục host rỗng vào /app. Khi container chạy, file server trong image không còn nhìn thấy tại đường dẫn đó; command có thể báo not found.

Kiểm tra mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

So sánh source và destination với đường dẫn executable, config và thư mục làm việc. Một mount đặt sai đích có thể che toàn bộ artifact của ứng dụng.

## 8. Script không có quyền thực thi hoặc sai shebang

Một file script tồn tại vẫn có thể không chạy được.

### 8.1. Quyền execute

Nếu Dockerfile dùng:

~~~dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

file cần có quyền thực thi phù hợp. Có thể đặt quyền khi build:

~~~dockerfile
COPY --chmod=0555 entrypoint.sh /app/entrypoint.sh
~~~

Hoặc:

~~~dockerfile
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod 0555 /app/entrypoint.sh
~~~

Nếu user runtime không có quyền traverse thư mục cha hoặc đọc file, command cũng có thể thất bại. Kiểm tra owner, group và mode của cả file lẫn các thư mục trong đường dẫn.

### 8.2. Shebang chỉ tới interpreter không tồn tại

Dòng đầu script xác định interpreter:

~~~sh
#!/bin/sh
~~~

Nếu image không có /bin/sh, kernel không thể khởi chạy script theo shebang. Tương tự, script có:

~~~sh
#!/usr/bin/env bash
~~~

thì cần cả /usr/bin/env và bash trong PATH.

Một số image tối giản không có shell, env hoặc package manager. Nếu runtime image là distroless, nên dùng binary làm ENTRYPOINT trực tiếp hoặc thiết kế image có interpreter cần thiết.

### 8.3. CRLF trong script

Script được tạo trên Windows có thể dùng line ending CRLF. Trong một số trường hợp, ký tự carriage return cuối dòng shebang khiến kernel tìm interpreter với đường dẫn không hợp lệ, tạo lỗi dạng /bin/sh^M: not found hoặc bad interpreter.

Có thể chuẩn hóa line ending thành LF trong repository hoặc lúc build. Ví dụ với Git:

~~~gitattributes
*.sh text eol=lf
~~~

Nếu dùng PowerShell hoặc editor, kiểm tra định dạng line ending của file. Không nhầm lỗi CRLF với thiếu package shell.

### 8.4. Script không có shebang

Nếu gọi trực tiếp một file script không có shebang, hành vi có thể khác giữa shell và cách runtime khởi chạy. Hãy thêm shebang đúng với interpreter có trong image hoặc gọi interpreter tường minh:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
~~~

Cách gọi tường minh vẫn cần /bin/sh có mặt và file script đọc được.

## 9. Thiếu shared library hoặc dynamic loader

Executable có thể tồn tại và có quyền chạy nhưng vẫn thất bại vì thiếu thư viện runtime.

Ví dụ binary được build trên một distro nhưng chạy trong image Alpine có thể yêu cầu glibc trong khi Alpine sử dụng musl libc. Một binary liên kết động cần dynamic loader và các shared library mà image runtime phải cung cấp.

### 9.1. Dấu hiệu thường gặp

Thông báo lỗi có thể giống:

- error while loading shared libraries: libxyz.so: cannot open shared object file
- No such file or directory dù file executable nhìn thấy rõ
- symbol lookup error
- version GLIBC_x.y not found
- failed to load shared library hoặc native module

Thông báo "No such file or directory" không phải lúc nào cũng có nghĩa executable chính không tồn tại. Kernel có thể không tìm thấy dynamic loader được ghi trong ELF interpreter hoặc interpreter của script.

### 9.2. Kiểm tra dependency của binary

Trong môi trường Linux debug tương thích, có thể dùng:

~~~bash
ldd /app/server
~~~

Kết quả hiển thị shared library được phân giải hoặc mục not found. Chỉ dùng ldd với binary đáng tin cậy; với binary không tin cậy, ưu tiên công cụ phân tích ELF tĩnh phù hợp như readelf.

Kiểm tra ELF interpreter:

~~~bash
readelf -l /app/server
~~~

Tìm mục INTERP để biết dynamic loader mà binary yêu cầu. Nếu loader không tồn tại trong runtime image, binary không thể khởi chạy dù mọi shared library khác đã có.

### 9.3. Build và runtime phải tương thích

Một số nguyên tắc:

- Build và runtime nên dùng cùng họ distro/libc khi có native dependency.
- Nếu build trên glibc, đừng mặc định binary chạy được trên musl.
- Copy shared library runtime cần thiết nếu không có trong base image.
- Dùng cùng kiến trúc CPU giữa artifact và runtime.
- Test native addon trong image cuối cùng, không chỉ trong build stage.

Không copy tùy tiện thư viện từ host vào image. Library có thể phụ thuộc ABI, loader, symbol version và các thư viện khác. Chọn base image tương thích hoặc build artifact theo môi trường runtime dự kiến.

## 10. Sai kiến trúc hoặc định dạng executable

Container image có thể được build cho một kiến trúc khác với host/runtime. Ví dụ image chứa binary linux/amd64 nhưng môi trường chạy yêu cầu linux/arm64.

Dấu hiệu thường gặp là exec format error hoặc ứng dụng thoát bất thường khi khởi chạy.

Kiểm tra nền tảng image:

~~~bash
docker image inspect --format 'OS={{.Os}} Architecture={{.Architecture}} Variant={{.Variant}}' example/app:1.0
~~~

Kiểm tra nền tảng host:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Với image đa kiến trúc, Docker thường chọn manifest phù hợp với platform khi pull. Nếu build image riêng, cần xác định target platform và cấu hình build phù hợp.

Ví dụ build cho Linux ARM64:

~~~bash
docker buildx build --platform linux/arm64 -t example/app:arm64 .
~~~

Nếu cần nhiều kiến trúc:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 -t example/app:latest .
~~~

Việc chạy binary kiến trúc khác có thể cần emulation như QEMU và cấu hình Buildx phù hợp. Emulation có thể làm chậm và không phải lúc nào cũng tương đương native. Hãy kiểm thử trên nền tảng đích nếu hiệu năng hoặc native dependency quan trọng.

## 11. Thiếu dependency lúc runtime

Build thành công không chứng minh runtime image có đủ dependency. Một ứng dụng có thể được compile hoặc bundle ở build stage nhưng khi khởi chạy vẫn cần:

- Shared library.
- Runtime interpreter như Java, Node.js hoặc Python.
- Native module hoặc plugin.
- CA certificates để xác minh TLS.
- Timezone database hoặc locale data.
- File cấu hình mặc định.
- Executable bên ngoài được gọi bằng subprocess.
- DNS/NSS configuration.
- Thư mục temp hoặc data có quyền ghi.

### 11.1. Runtime không có Java, Node hoặc Python

Ví dụ Dockerfile:

~~~dockerfile
FROM alpine:3.20
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Image không cài Java runtime nên command java không tồn tại. Cần chọn base image có JRE tương thích hoặc copy runtime theo cách được hỗ trợ.

Tương tự, ứng dụng Node cần node executable và production dependencies; Python cần interpreter, package và shared library mà extension phụ thuộc.

### 11.2. Thiếu executable được gọi từ script

Một entrypoint có thể chạy được nhưng gọi một tiện ích không có trong image:

~~~sh
#!/bin/sh
set -eu
envsubst < /etc/app/template.conf > /etc/app/app.conf
exec /app/server
~~~

Nếu envsubst không tồn tại, script sẽ dừng ở bước đó và không chạy server. Cần xác định tiện ích đó có thực sự cần hay có thể chuyển logic vào ứng dụng hoặc build stage.

### 11.3. Thiếu CA certificates

Nếu ứng dụng kết nối HTTPS và trust store không có CA cần thiết, startup có thể thất bại khi kiểm tra endpoint hoặc tải cấu hình từ dịch vụ bên ngoài.

Thông báo thường liên quan certificate verify failed hoặc unknown authority. Kiểm tra trust store và CA nội bộ. Không tắt TLS verification như một cách sửa nhanh.

### 11.4. Dependency ngoài chưa sẵn sàng

Ứng dụng có thể thoát ngay nếu kết nối database, message broker hoặc API ngoài thất bại trong lần thử đầu tiên. Đây không phải lỗi command hoặc thiếu binary, nhưng thường xuất hiện như container thoát ngay khi startup.

Kiểm tra:

- Hostname và port dependency.
- DNS trong network container.
- Credential và secret được inject.
- TLS certificate.
- Startup order và readiness.
- Timeout và retry policy của ứng dụng.

Ứng dụng server thường nên có retry có giới hạn hoặc cơ chế readiness phù hợp khi dependency tạm thời chưa sẵn sàng. Không để tiến trình crash loop vô hạn mà không có log đủ rõ.

## 12. Biến môi trường và cấu hình bắt buộc

Ứng dụng có thể đọc biến môi trường để lấy port, config path, database URL hoặc secret. Nếu biến không được truyền, ứng dụng có thể thoát ngay khi validate cấu hình.

Ví dụ ứng dụng yêu cầu APP_MODE:

~~~bash
docker run --name api example/api:1.0
~~~

Nếu APP_MODE không có giá trị mặc định và ứng dụng coi đây là biến bắt buộc, startup có thể thất bại.

Truyền biến:

~~~bash
docker run --name api -e APP_MODE=production example/api:1.0
~~~

Hoặc dùng file môi trường:

~~~bash
docker run --name api --env-file ./api.env example/api:1.0
~~~

Không đưa secret thật vào lệnh shell hoặc log khi chia sẻ output. Dùng secret mechanism phù hợp và che giá trị nhạy cảm trong báo cáo chẩn đoán.

### 12.1. Biến có giá trị rỗng khác biến không tồn tại

Một ứng dụng có thể phân biệt:

- Biến không được khai báo.
- Biến được khai báo với chuỗi rỗng.
- Biến có giá trị nhưng sai định dạng.

Kiểm tra sự hiện diện và giá trị theo cách không làm lộ secret. Với credential, chỉ ghi nhận "đã được inject" hoặc "thiếu", không in giá trị ra terminal/log.

### 12.2. File cấu hình bị thiếu hoặc bị che bởi mount

Ứng dụng có thể tìm file ở đường dẫn tuyệt đối hoặc tương đối. Nếu Dockerfile COPY file vào image nhưng Compose mount volume lên cùng thư mục, file có thể bị che khuất.

Kiểm tra Mounts trong inspect và so sánh source/destination. Xác minh file có tồn tại và đọc được bởi user runtime. Nếu image không có shell, dùng container debug tương thích hoặc kiểm tra filesystem từ host.

## 13. Working directory, user và permission

Command có thể đúng nhưng không thể đọc file hoặc ghi thư mục cần thiết.

### 13.1. Working directory

Dockerfile:

~~~dockerfile
WORKDIR /app
CMD ["node", "server.js"]
~~~

Nếu server.js không nằm trong /app, command có thể kết thúc với lỗi module not found. Kiểm tra file được copy vào đúng stage và đúng đường dẫn.

### 13.2. User không đủ quyền

Image chạy non-root nhưng thư mục log hoặc data vẫn thuộc root và không cho user ứng dụng ghi. Ứng dụng có thể thoát khi tạo file pid, cache hoặc log.

Kiểm tra Config.User, UID/GID hiệu lực và quyền file. Chỉ cấp quyền cho thư mục cần ghi; không dùng chmod 777 cho toàn bộ image.

### 13.3. Read-only root filesystem

Nếu container được chạy với read-only root filesystem, ứng dụng ghi vào /tmp, /run hoặc thư mục làm việc có thể thất bại. Cần mount writable riêng cho đường dẫn cần thiết, chẳng hạn tmpfs hoặc volume.

Không bỏ read-only ngay lập tức nếu chỉ một thư mục cần ghi. Xác định đường dẫn chính xác và cấp mount phù hợp.

## 14. Docker Compose có thể thay đổi command của image

Trong Compose, các trường command và entrypoint có thể ghi đè cấu hình image.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    command: ["--port", "8080", "--mode", "production"]
~~~

Nếu image có ENTRYPOINT là executable ứng dụng, command này trở thành arguments được truyền cho ENTRYPOINT.

Compose có thể khai báo entrypoint riêng:

~~~yaml
services:
  api:
    image: example/api:1.0
    entrypoint: ["/app/start.sh"]
    command: ["--port", "8080"]
~~~

Khi điều tra, phải xem cấu hình Compose đã được resolve và container thực tế đã được tạo từ cấu hình nào.

### 14.1. command không tự động chạy qua shell

Trong Compose, command không được tự động chạy trong shell mặc định của image theo cùng cách shell form trong Dockerfile. Nếu cần shell expansion hoặc pipeline, chỉ định shell rõ ràng:

~~~yaml
services:
  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "echo starting; exec sleep 3600"]
~~~

Nếu viết một chuỗi có biến shell nhưng không gọi shell, biến có thể không được mở rộng. Hãy ưu tiên list form để phân tách arguments rõ ràng.

### 14.2. Kiểm tra cấu hình Compose đã resolve

~~~bash
docker compose config
~~~

Lệnh này giúp thấy cấu hình sau nội suy biến và merge file Compose. Tuy nhiên, output có thể chứa giá trị nhạy cảm được nội suy. Không chia sẻ nguyên output chưa được rà soát; tránh in hoặc lưu credential thật trong ticket và log.

Xem trạng thái và logs:

~~~bash
docker compose ps --all
docker compose logs --timestamps --tail 200 api
~~~

Nếu service được scale, cần xác định đúng container instance gặp lỗi.

### 14.3. Compose depends_on không bảo đảm dependency sẵn sàng

depends_on dạng ngắn chủ yếu sắp xếp thứ tự khởi động. Database container có thể đã Running nhưng chưa sẵn sàng nhận kết nối. API có thể thử kết nối quá sớm rồi thoát.

Có thể khai báo healthcheck và điều kiện service_healthy:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Ngay cả khi Compose chờ health check lúc startup, ứng dụng vẫn cần xử lý dependency mất kết nối trong suốt vòng đời. Health check không thay thế retry và timeout bên trong ứng dụng.

## 15. Restart policy có thể che khuất lỗi gốc

Restart policy như always hoặc on-failure có thể khiến container tự khởi động lại sau khi tiến trình kết thúc. Nếu command sai hoặc dependency thiếu, container có thể liên tục chuyển qua Running rồi Exited/Restarting.

Ví dụ:

~~~bash
docker run -d --restart=on-failure:5 --name api example/api:1.0
~~~

Khi container restart, kiểm tra:

~~~bash
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}' api
docker logs --timestamps --tail 200 api
~~~

Restart policy không sửa được lỗi. Nó chỉ quyết định runtime có thử khởi động lại hay không. Nếu ứng dụng thất bại nhanh, restart có thể làm tăng tải, spam log và gây khó khăn cho điều tra.

### 15.1. Backoff và restart loop

Docker có cơ chế delay tăng dần giữa một số lần restart liên tiếp. Dù vậy, container vẫn có thể lặp lại lỗi cho đến khi đạt điều kiện dừng hoặc được can thiệp.

Đừng chỉ nhìn trạng thái Restarting rồi chạy docker restart liên tục. Hãy tìm lỗi đầu tiên trong logs, inspect và cấu hình image.

### 15.2. Khi nào restart là phù hợp?

Restart phù hợp với lỗi tạm thời mà ứng dụng có thể phục hồi sau lần khởi động mới. Với lỗi cấu hình cố định, command sai, thiếu binary hoặc thiếu file, restart sẽ lặp lại cùng lỗi.

Sửa image, command, environment hoặc dependency rồi tạo lại container từ cấu hình đã sửa. Không coi restart là biện pháp chữa lỗi gốc.

## 16. Các nguyên nhân đặc biệt khác

### 16.1. Ứng dụng tự daemonize

Một server có thể khởi chạy daemon ở background rồi tiến trình wrapper kết thúc. Docker thấy PID 1 kết thúc và dừng container. Cấu hình server chạy foreground hoặc dùng entrypoint gọi exec để tiến trình chính không kết thúc sớm.

### 16.2. Script kết thúc sau lệnh setup

Ví dụ:

~~~sh
#!/bin/sh
mkdir -p /var/lib/app
echo "initialized"
~~~

Script hoàn tất và thoát. Nếu script là ENTRYPOINT của container server, container cũng thoát. Thêm lệnh khởi chạy server ở foreground hoặc dùng script init chỉ cho job một lần.

### 16.3. Lỗi bind port

Ứng dụng có thể thoát khi port đã được sử dụng trong network namespace của container hoặc cấu hình bind không hợp lệ. Đọc logs để xem lỗi address already in use hoặc permission denied.

Không nhầm cổng host đã được publish với cổng nội bộ ứng dụng lắng nghe. Nếu hai container cùng network, mỗi container có network namespace riêng; cùng dùng cổng 8080 trong các container khác nhau thường không xung đột với nhau.

### 16.4. File bị mount đè hoặc thiếu volume

Volume rỗng gắn vào thư mục chứa artifact có thể che file đã được copy trong image. Mount sai đường dẫn cũng có thể làm ứng dụng không tìm thấy config hoặc executable.

Dùng inspect để xem Mounts và xác định file nào bị che. Tách thư mục binary bất biến khỏi data directory được mount để giảm nhầm lẫn.

### 16.5. Resource limit và OOM

Memory limit quá thấp có thể khiến tiến trình bị OOM kill ngay khi khởi động, nhất là runtime cần heap hoặc native memory ban đầu. Kiểm tra OOMKilled, memory limit, cgroup events và host memory pressure.

CPU limit thấp thường làm ứng dụng khởi động chậm hơn, không nhất thiết làm container thoát ngay. Tuy nhiên, timeout startup hoặc health check quá ngắn có thể tạo ra chuỗi lỗi phụ. Xác định lỗi gốc trong logs và event.

### 16.6. Runtime hoặc host dừng container

Docker stop gửi SIGTERM rồi sau thời gian grace period có thể gửi SIGKILL nếu tiến trình không dừng. Host shutdown, daemon restart hoặc orchestrator thay thế container cũng có thể dẫn tới kết thúc.

Kiểm tra timestamps, events và log hệ thống để biết ai hoặc thành phần nào yêu cầu dừng. Exit code 143 hoặc 137 không đủ để kết luận ứng dụng tự lỗi.

## 17. Debug image không có shell

Image tối giản hoặc distroless có thể không có sh, bash, ls, cat hay package manager. Khi đó:

~~~bash
docker exec -it api sh
~~~

sẽ thất bại vì shell không tồn tại. Đây không phải bằng chứng rằng container bị lỗi.

Các lựa chọn:

- Đọc docker logs và docker inspect từ host.
- Dùng docker image inspect và docker history để xem metadata.
- Dùng docker create rồi docker cp để lấy file từ container đã tạo nhưng chưa chạy.
- Dùng image debug tương thích với cùng network hoặc volume.
- Dùng công cụ phân tích image/layer từ pipeline.
- Dùng ephemeral debug container nếu nền tảng hỗ trợ.

Ví dụ tạo container mà không khởi chạy:

~~~bash
docker create --name inspect-files example/app:1.0
docker cp inspect-files:/app/server ./server-copy
docker rm inspect-files
~~~

docker create tạo container ở trạng thái Created. docker cp có thể lấy file từ container đó mà không cần ứng dụng khởi chạy. Cần cân nhắc dữ liệu nhạy cảm trong file được copy và dọn container sau khi hoàn thành.

Không thêm shell hoặc debugger vào production image chỉ để xử lý một lần điều tra. Có thể duy trì image debug riêng được build từ cùng source và runtime nền.

## 18. Phân biệt lỗi build với lỗi runtime

Build image thành công chỉ chứng minh Dockerfile đã hoàn thành các bước build. Nó không chứng minh command runtime hợp lệ hoặc ứng dụng có đủ dependency khi chạy.

| Giai đoạn | Dấu hiệu | Nơi kiểm tra |
|---|---|---|
| Build | docker build thất bại | Build output, RUN command, context và dependency build |
| Create | docker create thất bại | Image metadata, cấu hình container và daemon error |
| Start | Container thoát ngay sau start | ENTRYPOINT/CMD, arguments, executable và runtime dependency |
| Application startup | App khởi chạy rồi tự thoát | Logs, config, dependency và application exception |
| Runtime operation | App chạy một lúc rồi thoát | Logs, signals, OOM, health, host và dependency |
| Health check | Container Running nhưng unhealthy | Healthcheck command, endpoint và thời gian sẵn sàng |

Một image có thể chứa artifact đúng nhưng thiếu shared library. Build stage có compiler và package, trong khi runtime stage chỉ copy binary. Nếu quên copy một thư viện cần thiết, build vẫn thành công nhưng executable không chạy được.

## 19. Ví dụ điều tra theo tình huống

### 19.1. Container thoát với exit code 0

Lệnh:

~~~bash
docker run --name web alpine:3.20 echo ready
~~~

Quan sát:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' web
docker logs web
~~~

Nguyên nhân: command echo kết thúc thành công. Nếu mục tiêu là kiểm tra image, kết quả này đúng. Nếu mục tiêu là chạy web server, Dockerfile hoặc command đang chỉ chạy một tác vụ ngắn.

Cách xử lý: dùng command server chạy foreground, ví dụ một HTTP server phù hợp với image.

### 19.2. Container thoát với exit code 127

Lệnh:

~~~dockerfile
FROM alpine:3.20
CMD ["bash", "start.sh"]
~~~

Logs có thể cho biết bash không tồn tại. Alpine base image chưa chắc cài bash.

Cách xử lý: dùng /bin/sh nếu script tương thích POSIX, hoặc cài bash trong runtime nếu có yêu cầu thực tế. Sau đó build image mới và kiểm tra command.

### 19.3. Container thoát với exit code 126

Giả sử entrypoint tồn tại nhưng không có execute bit:

~~~dockerfile
COPY entrypoint.sh /app/entrypoint.sh
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

Nếu mode file không cho phép user chạy, runtime có thể báo permission denied.

Cách xử lý:

~~~dockerfile
COPY --chmod=0555 entrypoint.sh /app/entrypoint.sh
~~~

Kiểm tra thêm user, quyền thư mục cha và filesystem mount.

### 19.4. Container thoát do thiếu shared library

Binary được build trên distro glibc nhưng chạy trên Alpine/musl. Logs báo không tìm thấy loader hoặc library.

Cách xử lý: dùng runtime image tương thích, build binary theo libc của runtime hoặc đóng gói shared library đúng cách. Kiểm tra bằng readelf/ldd trong môi trường phù hợp và test image cuối.

### 19.5. Container thoát do thiếu environment

Ứng dụng yêu cầu DATABASE_URL nhưng không được inject. Logs báo cấu hình bắt buộc không tồn tại.

Cách xử lý: kiểm tra cấu hình Compose và môi trường runtime; xác nhận biến được truyền mà không in credential ra logs. Đảm bảo secret được cung cấp qua cơ chế an toàn.

### 19.6. Container thoát khi database chưa sẵn sàng

API khởi chạy trước database, kết nối lần đầu thất bại rồi ứng dụng thoát.

Cách xử lý: thêm healthcheck và dependency condition phù hợp, đồng thời bổ sung retry/backoff trong ứng dụng. Kiểm tra DNS, port, credential và database logs.

### 19.7. Container thoát sau khi server chạy nền

Entrypoint khởi chạy server với tùy chọn daemonize, sau đó script kết thúc. Docker thấy tiến trình chính kết thúc và dừng container.

Cách xử lý: chạy server ở foreground hoặc dùng exec để chuyển PID 1 sang server. Không thêm sleep vô hạn để giữ container sống.

## 20. Bài thực hành: tìm lỗi command và dependency

Bài lab tạo một số image/container có lỗi có chủ đích để thực hành đọc trạng thái, exit code và logs. Chạy trong môi trường local, không dùng image lab làm dịch vụ thật.

### 20.1. Lỗi command không tồn tại

~~~bash
docker run --name lab-command alpine:3.20 bash -c 'echo hello'
~~~

Alpine có thể không cài bash mặc định. Kiểm tra:

~~~bash
docker ps -a --filter name=lab-command
docker inspect --format 'Exit={{.State.ExitCode}} Error={{.State.Error}}' lab-command
docker logs lab-command
~~~

Thử lại bằng shell có sẵn:

~~~bash
docker run --rm alpine:3.20 /bin/sh -c 'echo hello'
~~~

So sánh kết quả và giải thích vì sao command đầu thất bại còn command sau thành công.

### 20.2. Lỗi arguments thiếu

~~~bash
docker run --name lab-args alpine:3.20 /bin/sh -c 'test -n "$1" || exit 2' sh
~~~

Command cố ý không truyền giá trị cho tham số cần kiểm tra nên trả exit code 2. Đọc logs và inspect để xác nhận.

Thử lại với tham số:

~~~bash
docker run --rm alpine:3.20 /bin/sh -c 'test -n "$1" || exit 2; echo "$1"' sh config.yml
~~~

### 20.3. Lỗi permission của script

Tạo file script không có quyền execute, sau đó gọi trực tiếp bằng ENTRYPOINT trong một Dockerfile lab. Build và chạy để quan sát thông báo permission denied. Sửa bằng COPY --chmod hoặc chmod trong build stage.

Không thay đổi file hoặc quyền của source production trong quá trình thực hành.

### 20.4. Lỗi thiếu file runtime

Tạo một Dockerfile lab copy script vào /app nhưng cấu hình command trỏ tới /missing/start.sh. Build thành công nhưng container thoát khi start.

Dùng logs và inspect để nhận diện đường dẫn sai. Sửa command hoặc COPY path, build lại và chạy lại.

### 20.5. Lỗi mount che khuất file

Tạo image có file /app/config.yml, sau đó mount thư mục host rỗng vào /app. Quan sát ứng dụng không tìm thấy file cấu hình. Kiểm tra Mounts bằng inspect.

Thử mount chỉ vào thư mục dữ liệu riêng thay vì che thư mục chứa artifact và config.

### 20.6. Dọn lab

~~~bash
docker rm -f lab-command lab-args
~~~

Xóa các container lab khác theo đúng tên đã tạo. Không xóa volume hoặc container không thuộc bài thực hành.

## 21. Quy trình khắc phục an toàn

Khi gặp container thoát ngay trong môi trường thật, hãy:

1. Ghi lại container ID, image tag/digest, host và thời điểm xảy ra.
2. Thu thập State, ExitCode, Error, OOMKilled, RestartCount và timestamps.
3. Lưu logs trước khi xóa container.
4. Xác định command, Path, Args, Entrypoint, Cmd và WorkingDir thực tế.
5. So sánh cấu hình container với Dockerfile và Compose đã dùng.
6. Kiểm tra file executable, interpreter, PATH, mode và architecture.
7. Kiểm tra shared library và runtime dependency.
8. Kiểm tra environment, secret presence và file cấu hình.
9. Kiểm tra mount có che file hoặc thay đổi quyền không.
10. Kiểm tra UID/GID và quyền filesystem.
11. Kiểm tra OOM, signal, restart policy và dependency readiness.
12. Tạo một bản debug có kiểm soát nếu cần, giữ nguyên image production để đối chiếu.
13. Sửa nguyên nhân ở Dockerfile, Compose hoặc cấu hình ứng dụng.
14. Build/publish image mới theo quy trình, sau đó recreate container.
15. Xác minh trạng thái, logs, health và chức năng ứng dụng.

### 21.1. Ưu tiên thay đổi có thể truy vết

Không sửa trực tiếp filesystem của container đang chạy để biến lỗi thành trạng thái tạm thời khó tái lập. Thay đổi Dockerfile, source, Compose hoặc deployment manifest tại nguồn. Ghi nhận image digest và cấu hình đã dùng để có thể tái tạo sự cố.

### 21.2. Bảo vệ dữ liệu và secret

Logs, inspect output, environment và file cấu hình có thể chứa credential hoặc thông tin nhạy cảm. Trước khi chia sẻ kết quả:

- Che password, token, connection string và private key.
- Không gửi toàn bộ environment nếu chỉ cần xác nhận một biến có tồn tại.
- Không copy volume dữ liệu production vào môi trường debug tùy tiện.
- Giới hạn quyền truy cập vào file dump và log.
- Dọn container debug và artifact nhạy cảm theo quy trình.

### 21.3. Không restart vô hạn

Nếu container liên tục thoát, dừng vòng lặp điều tra bằng cách giảm hoặc tạm dừng restart theo quy trình vận hành phù hợp. Thu thập logs và trạng thái của một lần chạy có thể tái hiện, sửa lỗi rồi khởi chạy lại. Với production, cân nhắc tác động tới availability trước khi thay đổi restart policy.

## 22. Checklist chẩn đoán container thoát ngay

- [ ] Đã xác định container đúng bằng ID và tên.
- [ ] Đã kiểm tra trạng thái, exit code, State.Error và timestamps.
- [ ] Đã kiểm tra OOMKilled và RestartCount.
- [ ] Đã đọc stdout/stderr bằng docker logs.
- [ ] Đã giữ lại container để điều tra, không xóa trước khi thu thập bằng chứng.
- [ ] Đã kiểm tra ENTRYPOINT, CMD, Path và Args thực tế.
- [ ] Đã phân biệt exec form, shell form và command override.
- [ ] Đã kiểm tra arguments, quoting và biến môi trường.
- [ ] Đã xác minh executable, PATH, WorkingDir và file mount.
- [ ] Đã kiểm tra execute bit, shebang, interpreter và line ending.
- [ ] Đã kiểm tra dynamic loader, shared library và libc compatibility.
- [ ] Đã kiểm tra kiến trúc image và host.
- [ ] Đã xác minh runtime dependency, CA certificate và file cấu hình.
- [ ] Đã kiểm tra UID/GID, permission và read-only filesystem.
- [ ] Đã kiểm tra Compose command/entrypoint và dependency readiness.
- [ ] Đã phân biệt Exited, unhealthy và Restarting.
- [ ] Đã kiểm tra signal, OOM và restart policy.
- [ ] Đã sửa lỗi tại Dockerfile/Compose/config nguồn và build lại.
- [ ] Đã xác minh container mới chạy đúng vai trò và không lộ secret trong logs.

## 23. Kết luận

Container thoát ngay thường là kết quả của tiến trình chính kết thúc, dù nguyên nhân có thể nằm ở command, arguments, executable, interpreter, shared library, environment, mount, permission hoặc dependency bên ngoài. Exit code cung cấp manh mối nhưng phải được đọc cùng State, logs, OOMKilled, timestamps và cấu hình thực tế. Đặc biệt, exit code 0 có thể là kết quả đúng của job chạy một lần; 126/127 thường hướng tới vấn đề thực thi hoặc command; 137/143 cần kiểm tra signal và OOM thay vì suy luận vội.

Quy trình đáng tin cậy là giữ lại container, thu thập inspect và logs, xác định Path/Args cùng ENTRYPOINT/CMD hiệu lực, rồi kiểm tra lần lượt executable, dependency và môi trường. Sau khi sửa Dockerfile, Compose hoặc cấu hình ứng dụng tại nguồn, hãy build và tạo lại container, xác minh process state, logs và chức năng thực tế. Điều đó giúp lỗi được khắc phục có thể tái lập và không bị che bởi những lần restart liên tục.
