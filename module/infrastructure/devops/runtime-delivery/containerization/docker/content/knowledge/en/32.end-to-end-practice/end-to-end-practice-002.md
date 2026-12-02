# Viết Dockerfile đầu tiên và đối chiếu RUN, CMD, ENTRYPOINT

## Mục tiêu học tập

Sau khi thực hành, bạn có thể:

- Tự viết một `Dockerfile` chạy được, dùng `FROM`, `WORKDIR`, `COPY`, `RUN`, `ENV`, `USER`, `ENTRYPOINT` và `CMD` ở đúng vai trò.
- Giải thích chính xác **`RUN` chạy trong quá trình build**, còn **`CMD` và `ENTRYPOINT` xác định hành vi khi tạo/chạy container**.
- Chứng minh bằng lệnh thực tế rằng thay arguments sau tên image trong `docker run` có thể **ghi đè `CMD`**, nhưng thường **không thay `ENTRYPOINT` dạng exec**.
- Dùng `docker run --entrypoint` để thay executable mặc định; biết rằng override này **xóa default `CMD`** của image.
- Phân biệt **exec form JSON array** và **shell form**, bao gồm shell expansion, command chaining, sự khác nhau về PID 1 và xử lý `SIGTERM`.
- Dùng `docker image inspect` và `docker container inspect` đối chiếu `.Config.Entrypoint`, `.Config.Cmd`, `.Path`, `.Args`, build history và runtime behavior.
- Hiểu tác động của image cha, Dockerfile chỉ định nhiều `CMD`/`ENTRYPOINT`, build cache, `ARG`/`ENV`, working directory và user permissions.
- Build/run một chương trình Python standard library nhỏ, quan sát file được tạo bởi `RUN`, chạy các mode khác nhau bằng `CMD`/`ENTRYPOINT` và kiểm tra stop signal.
- Thử một image **chỉ có CMD**, một image có **ENTRYPOINT + CMD**, một image dùng **shell-form CMD**, và Compose overrides mà không động đến workload thật.
- Tránh các lỗi khởi đầu phổ biến: `RUN cd ...` không duy trì working directory, chạy app trong `RUN`, `CMD ["echo", "$VAR"]` không expand variable, shell wrapper nuốt tín hiệu, nhầm `EXPOSE` với publish port và đưa secrets vào build args.
- Hoàn tất một checklist đánh giá Dockerfile, tái hiện kết quả và dọn đúng container/images của lab.

## 1. Bài toán thực tế: cùng một Dockerfile có ba thời điểm dễ nhầm

Một người mới thường viết:

~~~dockerfile
FROM alpine:3.21
RUN echo "Hello Docker"
CMD echo "Hello again"
~~~

rồi thắc mắc:

- Vì sao `RUN echo` hiện trong build logs nhưng **không in lại** mỗi lần `docker run`?
- Vì sao `CMD echo` không được thực thi khi build image?
- Nếu người dùng chạy `docker run IMAGE sh`, câu `CMD` có còn hiệu lực không?
- Tại sao có image `docker run IMAGE --help` truyền `--help` cho chương trình chính, còn image khác lại báo không tìm thấy executable?
- Vì sao một ứng dụng khó dừng sau khi viết `ENTRYPOINT sh -c "..."`?

Để trả lời, cần tách **ba khái niệm**: thao tác tạo filesystem của image, cấu hình command mặc định và tiến trình thực tế của container.

## 2. Sơ đồ build-time và run-time

~~~mermaid
flowchart TD
    D["Dockerfile + source context"] --> B["docker build / BuildKit"]
    B --> F["FROM, COPY, RUN, WORKDIR, ENV, USER"]
    F --> I["Image: filesystem layers + config metadata"]
    I --> R["docker run tạo container mới"]
    R --> C["ENTRYPOINT + CMD + runtime overrides"]
    C --> P["PID 1 process của container"]
    P --> O["stdout, stderr, exit status, stop signal"]
~~~

| Chỉ thị | Xảy ra lúc nào? | Mục đích chủ yếu | Tạo kết quả thấy ở đâu? |
| --- | --- | --- | --- |
| `RUN` | **Build time**. | Thực thi lệnh trong bước build, tạo/thay đổi filesystem state cho image. | Build output và image layer/cache. |
| `CMD` | **Ghi cấu hình lúc build, sử dụng lúc run**. | Đặt executable/arguments mặc định cho container. | Image `Config.Cmd` và lệnh process khi run. |
| `ENTRYPOINT` | **Ghi cấu hình lúc build, sử dụng lúc run**. | Đặt executable chính/wrapper cho container. | Image `Config.Entrypoint` và process khi run. |

**Câu nhớ nhanh:** `RUN = làm gì để tạo image`; `CMD = mặc định chạy gì/đưa args gì`; `ENTRYPOINT = chương trình chính là gì`.

Tuy nhiên, `CMD` và `ENTRYPOINT` có hai cú pháp khác nhau nên câu “cộng hai cái lại” phải được hiểu **đúng dạng exec/shell**, không áp máy móc.

## 3. Image, container và build context không phải một thứ

~~~text
Project trên máy học viên:
  Dockerfile
  app.py
  .dockerignore
       |
       | docker build -t df002-demo:exec .
       v
Image df002-demo:exec
  - filesystem: /app/app.py, /app/build-marker.txt
  - metadata: Entrypoint, Cmd, WorkingDir, Env, User
       |
       | docker run --rm df002-demo:exec
       v
Container instance
  - process được thực thi
  - stdout/stderr
  - writable layer tạm nếu có writes
~~~

Dấu chấm cuối lệnh `docker build ... .` là **build context**: thư mục mà BuildKit được phép dùng làm đầu vào, chịu sự kiểm soát của `.dockerignore`. Nó **không đồng nghĩa Dockerfile hiện tại sẽ tự có mặt bên trong image**.

`COPY app.py /app/app.py` mới là lệnh đưa source file từ context vào image. `RUN` làm việc với filesystem của giai đoạn build; `docker run` tạo process từ image đã có.

## 4. Chuẩn bị trước khi làm lab

### Yêu cầu

- Có Docker Engine hoặc Docker Desktop ở **Linux container mode**, có thể chạy `docker build` và `docker run`.
- Có quyền kéo image `python:3.12-alpine`, hoặc image đã tồn tại trong local cache.
- Thư mục lab mới nằm ở vị trí mà bạn sở hữu, không chứa source/secrets sản xuất.
- Có một ít dung lượng trống cho Python Alpine image và build cache.
- Không sử dụng Docker context production/remote shared Engine chưa được cấp phép.
- Không cần tài khoản registry, không cần publish image, không cần host port, volume, Docker socket hay quyền `--privileged`.
- Đã kiểm tra các tên/tag `df002-demo:*` và container `df002-signal` chưa thuộc tài nguyên của người khác.

### Preflight chỉ đọc

~~~bash
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker image ls df002-demo
docker ps -a --filter name=df002-
~~~

Nếu context không phải Engine lab mà bạn kiểm soát, **dừng thực hành thay đổi image/container**. Nếu tên đã bị dùng, hãy đổi prefix cho **toàn bộ** ví dụ; đừng xóa tài nguyên người khác để giải phóng tên.

Các lệnh nhiều dòng dùng **Bash/Zsh/WSL**; trên PowerShell Windows hãy viết Docker CLI thành một dòng hoặc dùng backtick PowerShell đúng cách.

## 5. Bố cục lab cuối cùng

Trong thư mục riêng `dockerfile-002-lab/`, người học sẽ tạo:

~~~text
dockerfile-002-lab/
├── app.py
├── Dockerfile
├── Dockerfile.cmd-only
├── Dockerfile.shell-cmd
├── Dockerfile.shell-entry
├── compose.yaml
└── .dockerignore
~~~

**Không cần tạo hết từ đầu.** Trước tiên chỉ cần `app.py`, `Dockerfile` và `.dockerignore`. Những files bổ sung ở các mục sau dùng để so sánh các biến thể.

Mọi file trong bài chỉ là **mẫu người học tạo trong lab riêng**, không phải các file được tạo trực tiếp trong dự án học liệu.

## 6. Chọn base image và hiểu `FROM`

~~~dockerfile
FROM python:3.12-alpine
~~~

`FROM` khởi đầu build stage bằng một base image, từ đó thừa hưởng filesystem, runtime binary và một số metadata. `python:3.12-alpine` chứa Python interpreter cùng Alpine Linux userspace nên có `/bin/sh` để dùng trong các minh họa shell form.

### Vì sao không dùng `FROM scratch` cho bài đầu?

`scratch` không chứa shell, Python hoặc tiện ích Unix. Muốn dùng nó phải tự đưa binary và runtime dependencies thích hợp. Tốt cho một số production minimal images, nhưng làm phức tạp bài giải thích `RUN` và shell.

### Tag của base image không bất biến

`python:3.12-alpine` có thể được cập nhật patch/security revisions tại registry. Nếu cần reproducible hoặc supply-chain assurance, nên pin/verify **base digest** phù hợp platform và ghi provenance. Bài lab chỉ giả định môi trường test có thể pull base; **không khẳng định cùng tag luôn cho cùng image digest ở mọi thời điểm**.

## 7. `WORKDIR`: chọn working directory có hiệu lực

~~~dockerfile
WORKDIR /app
~~~

`WORKDIR` đặt working directory cho các `RUN`, `CMD`, `ENTRYPOINT`, `COPY` và `ADD` theo các quy tắc Dockerfile. Path thiếu có thể được tạo. Một image cũng có thể đã định nghĩa `WORKDIR` từ trước, nên **dùng path tuyệt đối** để tránh phụ thuộc ngầm vào base.

### So sánh với `RUN cd`

~~~dockerfile
# Không tạo ra working directory lâu dài cho các RUN steps sau:
RUN cd /tmp
RUN pwd
~~~

Mỗi `RUN` tạo một build step/process riêng. Đổi **shell current directory** trong một `RUN` không tự đổi `WORKDIR` của bước sau.

~~~dockerfile
# Đúng: đổi WORKDIR hoặc cùng một RUN kết hợp các lệnh.
WORKDIR /tmp
RUN pwd
~~~

**Nguyên tắc:** File được tạo bởi `RUN` có thể tồn tại trong image; nhưng **shell session/process/environment biến tạm** của lệnh `RUN` không sống sang bước tiếp theo.

## 8. `COPY`: đưa code từ build context vào image

~~~dockerfile
COPY app.py /app/app.py
~~~

`COPY` lấy file từ build context đã lọc bởi `.dockerignore`; nó không thực hiện Python app. Nếu file không tồn tại hoặc bị ignore, build có thể thất bại trước khi tạo image.

### Vì sao không dùng `COPY . .` ngay từ đầu?

Copy toàn bộ project dễ vô tình đưa:

- `.env`/API keys, private keys.
- `.git` history và thông tin không cần thiết.
- Local database/cache/build outputs.
- Filesystem artifacts không ổn định giữa các lần build.

Bài dùng `COPY app.py /app/app.py` để tập trung vào command semantics và giảm rủi ro. Production có thể dùng `COPY` theo nhóm file để tối ưu caching, nhưng luôn review build context và `.dockerignore`.

## 9. `RUN`: lệnh thực thi trong lúc build

~~~dockerfile
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
~~~

Đây là một lệnh **shell form**. Builder chạy nó trong build environment, ghi file `/app/build-marker.txt` vào image filesystem snapshot/layer.

Khi tạo ba containers từ cùng image, **file marker đều đã có**; Docker không chạy lại lệnh `RUN printf` cho mỗi container.

### `RUN` không phải nơi khởi động server để phục vụ request

~~~dockerfile
# Sai mục đích: server cần tồn tại khi CONTAINER RUN, không phải trong image build.
RUN python /app/server.py
~~~

Nếu command là long-running server, build có thể treo/chờ vô hạn. Nếu nó tạo file tạm rồi exit, các file cần thiết có thể được giữ, nhưng **process server không còn tồn tại** ở container runtime.

`RUN` phù hợp hơn cho tạo directories, cài dependencies, compile code và chuẩn bị artifacts. **`CMD`/`ENTRYPOINT`** mới mô tả ứng dụng được gọi khi run.

## 10. `RUN` và layers/cache

BuildKit có thể tái dùng cache cho một `RUN` nếu các inputs/cache keys chưa đổi. Khi bạn build lại Dockerfile và thấy dòng `RUN` đã cached, không có nghĩa lệnh vừa chạy lại.

~~~bash
docker build --progress=plain -t df002-demo:exec .
docker build --progress=plain -t df002-demo:exec .
~~~

Quan sát logs để biết bước nào được build mới hay lấy từ cache. **Không phụ thuộc một chuỗi log cố định**: Docker/Buildx versions có thể hiển thị cách khác nhau.

### Ba điều cần nhớ

1. `RUN` tạo filesystem changes trong **build output**; image layers/snapshots có thể được cache.
2. `CMD` và `ENTRYPOINT` chủ yếu ghi **image config metadata**; chúng không chạy lệnh khi build.
3. Một `RUN` có tác động tới nguồn ngoài (ví dụ download URL/tag mutable) không bảo đảm luôn cập nhật chỉ vì bạn chạy `docker build` lần nữa.

Tùy workload, cần pin dependency versions, dùng lockfile, kiểm soát cache và security provenance. **Không lạm dụng `--no-cache` như giải pháp duy nhất** cho builds khó tái lập.

## 11. `CMD`: executable hoặc arguments mặc định

Với image **không định nghĩa `ENTRYPOINT`**:

~~~dockerfile
CMD ["python", "-u", "/app/app.py", "greet", "--name", "CmdOnly"]
~~~

Docker dùng giá trị này làm command mặc định khi `docker run IMAGE`.

Nếu chạy:

~~~bash
docker run --rm IMAGE python -u /app/app.py inspect
~~~

phần `python -u ... inspect` sau tên image sẽ **thay thế CMD mặc định**.

### Nếu có `ENTRYPOINT`

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

Khi đó `CMD` đóng vai trò **bộ arguments mặc định** cho executable `python -u /app/app.py`. Người dùng có thể thay args bằng `docker run IMAGE inspect` nhưng không tự thay executable chính.

### Nhiều `CMD` trong một Dockerfile?

~~~dockerfile
CMD ["echo", "first"]
CMD ["echo", "second"]
~~~

**Chỉ `CMD` cuối cùng có hiệu lực** trong image config của stage đó. Đây không phải hai lệnh chạy tuần tự. Nếu muốn chạy nhiều thao tác, tạo script/executable phù hợp, không xếp nhiều `CMD`.

## 12. `ENTRYPOINT`: executable chính của image

Mẫu thường dùng cho công cụ dòng lệnh:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

Khi người dùng chạy:

~~~bash
docker run --rm df002-demo:exec inspect
~~~

Docker giữ executable trong `ENTRYPOINT` và chuyển `inspect` làm argument thay cho toàn bộ `CMD` mặc định.

### So sánh ngắn

- `CMD`: **điều chỉnh dễ dàng qua positional args** sau image name.
- `ENTRYPOINT`: **xác định chương trình chính**; thay đổi bằng `docker run --entrypoint` hoặc orchestration overrides.
- `ENTRYPOINT + CMD`: **chương trình cố định + args mặc định có thể tùy chỉnh**.

“Cố định” ở đây nghĩa là **mặc định của image**, không phải cơ chế bảo mật ngăn người chạy container thay executable.

## 13. Công thức command thực thi (exec form)

Khi cả hai đều là exec form:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

Kết quả mặc định về mặt arguments:

~~~text
python -u /app/app.py greet --name Docker
~~~

Đổi command:

~~~bash
docker run --rm df002-demo:exec inspect
~~~

Kết quả:

~~~text
python -u /app/app.py inspect
~~~

Đây là **sự nối `ENTRYPOINT + CMD` khi cả hai dùng exec form**, không áp cho shell-form ENTRYPOINT trong mọi trường hợp.

### Bảng quyết định

| Image config | `docker run IMAGE` | `docker run IMAGE x y` |
| --- | --- | --- |
| Chỉ `CMD ["prog","a"]`, không ENTRYPOINT | `prog a` | Chạy executable `x` với arg `y`. |
| `ENTRYPOINT ["prog"]`, `CMD ["a"]` | `prog a` | `prog x y`. |
| `ENTRYPOINT ["prog","fixed"]`, `CMD ["a"]` | `prog fixed a` | `prog fixed x y`. |
| Shell-form `ENTRYPOINT prog fixed` | Shell chạy `prog fixed`. | Args `x y` **không tự được chuyển** tới chương trình `prog`. |

Nếu không có `ENTRYPOINT`, một `CMD` chứa **args không có executable** như `CMD ["--port","8080"]` không tự chạy được; pattern đó cần một `ENTRYPOINT` tương ứng. Base image có thể đã có `CMD`/`ENTRYPOINT`, nên inspect thay vì chỉ nhìn Dockerfile con.

## 14. Shell form và exec form

Cả `RUN`, `CMD` và `ENTRYPOINT` đều có hai dạng:

~~~dockerfile
# Shell form: thực thi qua shell theo image/OS/SHELL directive.
RUN echo hello && echo world
CMD echo hello
ENTRYPOINT echo hello

# Exec form: JSON array; không tự khởi động shell.
RUN ["sh", "-c", "echo hello && echo world"]
CMD ["echo", "hello"]
ENTRYPOINT ["echo", "hello"]
~~~

### Exec form chuẩn JSON

- Bắt buộc dùng **dấu nháy kép** trong JSON array, không dùng nháy đơn.
- Mỗi phần tử là executable hoặc argument.
- Không tự parse dấu `&&`, `|`, `>`, glob `*` hay biến `$VAR` như shell.
- Trên Windows containers, đường dẫn backslash trong JSON strings cần escape đúng; lab này chỉ dành cho Linux images.

### Shell form

- Hỗ trợ expansion, pipes, redirection, chains theo shell.
- Trên Linux thường chạy qua `/bin/sh -c` (trừ khi đã thay `SHELL`).
- Với `CMD`/`ENTRYPOINT` dài hạn, shell có thể trở thành PID 1 và **không forward stop signals** như mong đợi.

**Khuyến nghị:** Dùng exec form cho `CMD`/`ENTRYPOINT` của ứng dụng dài hạn. Dùng shell form cho `RUN` khi cần biến, pipes/chaining và một số thao tác build.

## 15. Vì sao `CMD ["echo", "$APP_NAME"]` không expand biến?

~~~dockerfile
ENV APP_NAME="Docker"

# Exec form, không gọi shell:
CMD ["echo", "$APP_NAME"]
~~~

Output là literal `$APP_NAME` (nếu executable `echo` chỉ in arguments). Nó không tự thay bằng `Docker`.

Nếu cần shell expansion:

~~~dockerfile
CMD ["sh", "-c", "echo \"$APP_NAME\""]
~~~

hoặc:

~~~dockerfile
CMD echo "$APP_NAME"
~~~

**Lưu ý:** Biến từ `ENV` vẫn có trong process environment khi dùng exec form; code Python/Node/Java có thể tự đọc chúng. Việc **shell expansion không diễn ra** không có nghĩa biến môi trường biến mất.

## 16. PID 1 và tín hiệu dừng container

Docker chạy process chính của container với vai trò PID 1 trong PID namespace của nó. Khi `docker stop`, Docker gửi stop signal đã cấu hình (mặc định thường `SIGTERM`), chờ một khoảng grace period rồi force stop nếu process chưa exit.

### Exec form

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
~~~

Python process trực tiếp là process chính; ứng dụng có thể nhận tín hiệu `SIGTERM` và graceful shutdown nếu code xử lý đúng.

### Shell form không `exec`

~~~dockerfile
ENTRYPOINT python -u /app/app.py serve
~~~

Process chính thường là `/bin/sh -c ...`. Shell không mặc định forward `SIGTERM` cho child theo cách nhiều người kỳ vọng; app có thể không nhận được stop signal và container bị kill sau timeout.

### Shell form có `exec`

~~~dockerfile
ENTRYPOINT exec python -u /app/app.py serve
~~~

Trên shell tương thích, `exec` thay thế shell bằng Python process, cải thiện xử lý tín hiệu. Nhưng trong Dockerfile thực hành và production, **exec-form trực tiếp** thường đơn giản, rõ ràng hơn.

### Không phải chỉ đổi syntax là đủ

Ứng dụng vẫn phải implement graceful shutdown, release locks, hoàn tất jobs và không bỏ qua signal. Nếu app có child processes, PID 1 phải reap zombies hoặc dùng init thích hợp (ví dụ Docker `--init` khi cần). **Exec form là điều kiện tốt, không phải một bảo đảm SLO.**

## 17. `ARG` và `ENV` khác thế nào với RUN/CMD?

~~~dockerfile
ARG BUILD_MODE=demo
ENV APP_NAME="Docker"
RUN printf 'build-mode=%s\n' "$BUILD_MODE" > /app/build-mode.txt
CMD ["greet"]
~~~

| Chỉ thị | Thời điểm/độ bền | Dùng để làm gì? |
| --- | --- | --- |
| `ARG` | Tham số build, không mặc định là runtime environment. | Chọn build options/version trong Dockerfile stage. |
| `ENV` | Có trong build environment của các bước sau và được giữ trong runtime image config. | Cấu hình mặc định cho app/process. |
| `RUN` | Thực thi tại build và lưu filesystem changes. | Build artifacts, install dependencies, chuẩn bị files. |
| `CMD` | Cấu hình command/default args runtime. | Entry command có thể override. |
| `ENTRYPOINT` | Cấu hình executable mặc định. | Program chính. |

`docker run -e APP_NAME=...` có thể override `ENV` của image khi chạy. `docker build --build-arg BUILD_MODE=...` chỉ cấp giá trị build arg khi Dockerfile khai báo/nhận nó.

**Không dùng `ARG`/`ENV` để truyền secrets**: giá trị có thể lộ qua image metadata, build history, build cache hoặc provenance. Dùng cơ chế BuildKit secrets/SSH mounts và runtime secret management phù hợp.

## 18. `USER` và quyền truy cập khi thực thi

~~~dockerfile
USER 10001:10001
~~~

Dockerfile `USER` chọn user/group cho các build `RUN` tiếp theo và runtime process (theo semantics của instruction). Trong image lab, đặt `USER` **sau `RUN` và `COPY`** để có thể tạo file bằng quyền build mặc định rồi chạy app bằng user không đặc quyền.

Nếu app cần ghi files:

- Đảm bảo user có quyền ghi vào directory cần thiết.
- Tách state ra volume/bind mount có ownership phù hợp.
- Đừng xử lý `Permission denied` bằng `chmod -R 777` hoặc đổi cả container sang `--privileged`.
- Khi dùng numeric UID không có entry trong `/etc/passwd`, một vài framework cần username/home directory có thể cần xử lý thêm; Python demo này không cần.

Image lab chỉ **đọc marker, in logs và ngủ chờ tín hiệu**; nó không cần root và không cần mount host resources.

## 19. Quan sát image config, runtime config và build history

Ba công cụ phục vụ ba câu hỏi:

~~~bash
# 1) Image nói mặc định chạy gì?
docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} Workdir={{.Config.WorkingDir}} User={{.Config.User}}' \
  df002-demo:exec

# 2) Một container cụ thể được cấu hình thực sự thế nào?
docker container inspect \
  --format 'Path={{.Path}} Args={{json .Args}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  CONTAINER_NAME

# 3) Image được xây qua các bước nào?
docker image history --no-trunc df002-demo:exec
~~~

`CONTAINER_NAME` là placeholder: chỉ dùng khi đã tạo container và biết đúng tên/ID. Một image chỉ chứa **defaults**; runtime có thể override config qua `docker run` hoặc Compose.

### Không suy diễn từ `docker history`

History hữu ích để xem build commands/metadata, nhưng không chứng minh một `RUN` đã chạy **ngay trong lần build hiện tại** nếu BuildKit dùng cache. Không in toàn bộ `history --no-trunc` trên CI logs công khai nếu image có metadata/env nhạy cảm.

## 20. Lab A — tạo chương trình Python dùng chung cho mọi biến thể

Trong thư mục `dockerfile-002-lab`, tạo `app.py`:

~~~python
import argparse
import json
import os
from pathlib import Path
import signal
import sys
import threading


parser = argparse.ArgumentParser(description="Dockerfile 002 CLI demo")
parser.add_argument(
    "action",
    nargs="?",
    choices=["greet", "inspect", "wait"],
    default="greet",
)
parser.add_argument("--name", default=os.environ.get("APP_NAME", "Learner"))
parser.add_argument("--repeat", type=int, default=1)
args = parser.parse_args()

marker_path = Path("/app/build-marker.txt")
marker = (
    marker_path.read_text(encoding="utf-8").strip()
    if marker_path.is_file()
    else "marker=missing"
)

if args.action == "greet":
    if not 1 <= args.repeat <= 5:
        parser.error("--repeat must be between 1 and 5")
    for index in range(args.repeat):
        print(
            f"greeting[{index + 1}]=Xin chao {args.name}; {marker}",
            flush=True,
        )

elif args.action == "inspect":
    print(
        json.dumps(
            {
                "pid": os.getpid(),
                "uid": os.getuid(),
                "cwd": os.getcwd(),
                "argv": sys.argv,
                "app_name": os.environ.get("APP_NAME"),
                "build_marker": marker,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )

elif args.action == "wait":
    stop_requested = threading.Event()

    def on_stop(signum, frame):
        print(f"received-signal={signum}", flush=True)
        stop_requested.set()

    signal.signal(signal.SIGTERM, on_stop)
    signal.signal(signal.SIGINT, on_stop)
    print(f"started-wait pid={os.getpid()}", flush=True)
    while not stop_requested.wait(timeout=0.2):
        pass
    print("stopped-cleanly", flush=True)
~~~

### Chương trình có ba chế độ

| Action | Chức năng | Thời gian chạy |
| --- | --- | --- |
| `greet` | In thông điệp, tên và nội dung marker từ build. | Kết thúc ngay. |
| `inspect` | In `PID`, `UID`, working directory, process arguments và env. | Kết thúc ngay. |
| `wait` | Chờ tín hiệu `SIGTERM`/`SIGINT`, in thông báo graceful stop. | Chạy đến khi được dừng. |

Không chạy HTTP server, không mở cổng, không cần secrets. `--repeat` được giới hạn tối đa 5 để tránh in log vô hạn do nhập sai.

### Tại sao cần file marker?

`RUN` sẽ tạo `build-marker.txt` **khi build**, còn Python chỉ **đọc file đó khi run**. Nhìn thấy cùng marker ở nhiều lần chạy **không chứng minh RUN chạy lại**.

## 21. Lab B — viết Dockerfile đầu tiên

Tạo `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app

# RUN thực thi tại build: tạo file được giữ trong image.
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt

# COPY đưa đúng chương trình cần chạy từ context vào image.
COPY app.py /app/app.py

# ENV được giữ cho runtime, không phải lệnh chạy ứng dụng.
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ImageDefault

# Demo chỉ cần quyền đọc source/marker, không cần root ở runtime.
USER 10001:10001

# Chương trình chính, exec form.
ENTRYPOINT ["python", "-u", "/app/app.py"]

# Arguments mặc định khi docker run IMAGE.
CMD ["greet", "--name", "Docker"]
~~~

### Giải thích theo trình tự

1. `FROM` lấy Python runtime có Alpine userspace.
2. `WORKDIR /app` tạo/chọn cwd.
3. `RUN printf` tạo marker **trong image**.
4. `COPY` đưa `app.py` vào `/app/app.py`.
5. `ENV` đặt biến mặc định; `PYTHONDONTWRITEBYTECODE=1` tránh Python ghi `__pycache__` không cần thiết.
6. `USER` khiến process runtime chạy bằng UID/GID 10001.
7. `ENTRYPOINT` chọn Python chạy script như chương trình chính.
8. `CMD` đặt action/args mặc định.

**Không có `RUN python /app/app.py`** vì mục tiêu là chạy app **khi container được tạo**, không phải trong build.

## 22. Lab C — giới hạn build context bằng `.dockerignore`

Tạo `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
*.log
*.db
*.db-*
secrets/
output/
~~~

**Không tạo file secrets thật để thử**. `.dockerignore` giảm nguy cơ vô tình gửi/copy nội dung nhạy cảm vào build context, nhưng không thay thế kiểm soát source, Dockerfile `COPY` và quyền truy cập builder.

### Kiểm tra thông thường

Tại `dockerfile-002-lab`:

~~~bash
docker build --progress=plain --tag df002-demo:exec .
~~~

Nếu bạn chạy ở thư mục cha, `.` sẽ không trỏ đúng context và `COPY app.py` có thể báo không tìm thấy file. **Luôn xác định context path và Dockerfile path** khi debug.

## 23. Lab D — build image và xác minh build-time marker

Sau khi build thành công:

~~~bash
docker image ls df002-demo

docker image inspect \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}}' \
  df002-demo:exec

docker image inspect \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  df002-demo:exec
~~~

### Output được kỳ vọng ở Config

~~~text
WorkingDir=/app User=10001:10001
Entrypoint=["python","-u","/app/app.py"] Cmd=["greet","--name","Docker"]
~~~

**Không cần exact whitespace** của output. Điều quan trọng là `ENTRYPOINT` chứa interpreter + script, còn `CMD` chỉ chứa arguments.

### Chạy kiểm tra file do RUN tạo

~~~bash
docker run --rm df002-demo:exec inspect
~~~

Ví dụ một phần JSON:

~~~json
{
  "pid": 1,
  "uid": 10001,
  "cwd": "/app",
  "argv": ["/app/app.py", "inspect"],
  "app_name": "ImageDefault",
  "build_marker": "marker=created-by-RUN"
}
~~~

Đây là **output mong đợi** của lab trên Linux, không phải output đã thực thi trong bài học. `pid=1` cho thấy process Python được chọn làm main process của container với exec-form ENTRYPOINT.

### Bằng chứng `RUN` không chạy lại

Chạy `inspect` hai lần: cả hai đều đọc được marker. Nhưng khi `docker run` không có build step, **lệnh tạo marker không chạy lại**; nó đã tạo file trong image. Người học nên xác nhận bằng:

~~~bash
docker image history df002-demo:exec
docker run --rm df002-demo:exec inspect
docker run --rm df002-demo:exec inspect
~~~

`history` cho biết bước build đã ghi vào image, còn hai container chỉ đọc artifact.

## 24. Lab E — chạy mặc định và override `CMD`

### Mặc định

~~~bash
docker run --rm df002-demo:exec
~~~

Kỳ vọng:

~~~text
greeting[1]=Xin chao Docker; marker=created-by-RUN
~~~

Lệnh logic:

~~~text
python -u /app/app.py greet --name Docker
~~~

### Override toàn bộ arguments từ CMD

~~~bash
docker run --rm df002-demo:exec greet --name Lan --repeat 2
~~~

Kỳ vọng:

~~~text
greeting[1]=Xin chao Lan; marker=created-by-RUN
greeting[2]=Xin chao Lan; marker=created-by-RUN
~~~

Docker **không thêm** `greet --name Lan --repeat 2` sau `greet --name Docker`. Phần sau tên image **thay thế toàn bộ CMD**, nhưng `ENTRYPOINT ["python","-u","/app/app.py"]` vẫn còn.

### Chạy action khác

~~~bash
docker run --rm df002-demo:exec inspect
docker run --rm df002-demo:exec --help
~~~

Vì entrypoint luôn chạy Python script, `inspect` và `--help` được truyền cho parser của `app.py`. Đây là ưu điểm của pattern “image hoạt động như một CLI executable”.

## 25. Lab F — thử `ENV` và tham số mặc định của chương trình

`Dockerfile` đặt:

~~~dockerfile
ENV APP_NAME=ImageDefault
CMD ["greet", "--name", "Docker"]
~~~

`CMD` đã truyền `--name Docker`, nên default parser lấy từ `APP_NAME` **không được sử dụng** ở chế độ mặc định.

### So sánh

~~~bash
# Dùng CMD: --name Docker thắng parser default từ ENV.
docker run --rm -e APP_NAME=FromRun df002-demo:exec

# Override CMD bằng action greet, không truyền --name.
docker run --rm -e APP_NAME=FromRun df002-demo:exec greet

# Override tên trực tiếp bằng flag --name của app.
docker run --rm -e APP_NAME=FromRun df002-demo:exec greet --name Explicit
~~~

| Cách chạy | Tên ứng dụng in ra | Vì sao? |
| --- | --- | --- |
| Default CMD, `APP_NAME=FromRun` | `Docker` | `--name Docker` đã có trong CMD. |
| `greet`, `APP_NAME=FromRun` | `FromRun` | Parser dùng default từ env. |
| `greet --name Explicit` | `Explicit` | Flag ứng dụng ưu tiên hơn parser default. |

**Lưu ý ranh giới:** Docker chỉ cấp env/arguments; thứ tự ưu tiên giữa `APP_NAME` và `--name` là **quy tắc do app.py lập trình**, không phải một luật cố định cho mọi ứng dụng.

## 26. Lab G — thay executable bằng `--entrypoint`

Nếu muốn chạy shell thay vì Python script:

~~~bash
docker run --rm \
  --entrypoint /bin/sh \
  df002-demo:exec \
  -c 'printf "override-entrypoint\n"; id; ls -la /app'
~~~

Kết quả:

- Executable là `/bin/sh`, không phải Python script từ Dockerfile.
- `-c ...` là arguments cho shell.
- `CMD ["greet","--name","Docker"]` **không được append** vào shell command: **`docker run --entrypoint` clears image default `CMD`**.
- User vẫn là UID 10001 theo image config, trừ khi thêm runtime `--user` override.
- Files từ `RUN` và `COPY` vẫn nằm trong filesystem image.

### Kiểm tra marker qua shell

~~~bash
docker run --rm --entrypoint /bin/sh df002-demo:exec \
  -c 'cat /app/build-marker.txt'
~~~

### Khi nào nên dùng?

- Chẩn đoán entrypoint/permissions trong **lab hoặc container được phép**.
- Chạy migration/one-shot command **đã được thiết kế và cấp quyền**.
- Thử chạy utility khác mà image đã chứa.

**Không dùng `--entrypoint /bin/sh` để vượt chính sách bảo mật của production** hoặc chạy lệnh xóa dữ liệu. EntryPoint của image **không phải security boundary**; cần policy/authorization độc lập.

## 27. Lab H — CMD-only image để thấy sự khác nhau

Tạo `Dockerfile.cmd-only`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ImageDefault
USER 10001:10001

# KHÔNG có ENTRYPOINT trong image này.
CMD ["python", "-u", "/app/app.py", "greet", "--name", "CmdOnly"]
~~~

Build:

~~~bash
docker build \
  --file Dockerfile.cmd-only \
  --tag df002-demo:cmd-only .
~~~

### Chạy mặc định

~~~bash
docker run --rm df002-demo:cmd-only
~~~

Kỳ vọng:

~~~text
greeting[1]=Xin chao CmdOnly; marker=created-by-RUN
~~~

### Muốn gọi action `inspect` phải đưa executable đầy đủ

~~~bash
docker run --rm df002-demo:cmd-only \
  python -u /app/app.py inspect
~~~

Vì **không có ENTRYPOINT**, phần sau tên image **thay toàn bộ CMD**. Nếu chỉ chạy:

~~~bash
docker run --rm df002-demo:cmd-only inspect
~~~

Docker sẽ cố thực thi một binary có tên `inspect` (theo PATH) và thường lỗi `executable file not found`. Nó **không tự biết `inspect` là action của `app.py`**.

### Kết luận của phép đối chiếu

| Image | `docker run IMAGE inspect` |
| --- | --- |
| `df002-demo:exec` có ENTRYPOINT Python | Chạy `app.py inspect`. |
| `df002-demo:cmd-only` chỉ có CMD | Tìm executable `inspect`, thường thất bại. |

Đây là khác biệt có giá trị nhất khi lựa chọn `CMD-only` và `ENTRYPOINT + CMD`.

## 28. Lab I — shell-form CMD và biến môi trường

Tạo `Dockerfile.shell-cmd`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ShellDefault
USER 10001:10001

# Shell form: /bin/sh -c thực hiện expansion của APP_NAME.
CMD python -u /app/app.py greet --name "$APP_NAME"
~~~

Build và chạy:

~~~bash
docker build -f Dockerfile.shell-cmd -t df002-demo:shell-cmd .
docker run --rm df002-demo:shell-cmd
docker run --rm -e APP_NAME=RuntimeOverride df002-demo:shell-cmd
~~~

Kỳ vọng tên lần lượt là `ShellDefault` và `RuntimeOverride`, vì shell **expand `$APP_NAME` khi container chạy**.

### Override shell-form CMD

~~~bash
docker run --rm df002-demo:shell-cmd \
  python -u /app/app.py inspect
~~~

Khi không có ENTRYPOINT, phần command sau image **thay thế toàn bộ shell-form CMD** bằng một executable/arguments mới.

### Lưu ý PID 1

Trong mặc định `CMD python ...`, shell process có thể là PID 1. Vì ví dụ chỉ in một dòng và exit, rủi ro nhỏ. Nhưng nếu thay bằng server lâu dài, **nên dùng exec form** hoặc wrapper shell có `exec` khi phù hợp.

## 29. Lab J — shell-form ENTRYPOINT và arguments bị bỏ qua

Tạo `Dockerfile.shell-entry`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
RUN printf 'marker=created-by-RUN\n' > /app/build-marker.txt
COPY app.py /app/app.py
ENV PYTHONDONTWRITEBYTECODE=1 APP_NAME=ShellEntry
USER 10001:10001

# Phản ví dụ có chủ đích; không dùng cho ứng dụng lâu dài.
ENTRYPOINT python -u /app/app.py greet --name "$APP_NAME"
CMD ["inspect"]
~~~

Build:

~~~bash
docker build -f Dockerfile.shell-entry -t df002-demo:shell-entry .
~~~

Chạy hai lệnh:

~~~bash
docker run --rm df002-demo:shell-entry
docker run --rm df002-demo:shell-entry inspect
~~~

Cả hai thường đều chạy **`app.py greet --name ShellEntry`**, không chạy action `inspect`. Theo Dockerfile reference, **shell-form ENTRYPOINT không tự nhận `CMD` hoặc `docker run` positional args làm arguments của chương trình**.

### Tại sao?

Docker đưa command qua shell, tương đương hình thức:

~~~text
/bin/sh -c 'python -u /app/app.py greet --name "$APP_NAME"'
~~~

Các args bổ sung ở container config không tự được shell script đó forward thành `argv` cho Python. Có thể viết shell wrapper chủ động xử lý `"$@"`, nhưng trong bài đầu tiên **hãy dùng exec-form ENTRYPOINT**.

**Đây là anti-pattern minh họa**, không phải pattern khuyến nghị. BuildKit/Docker có thể cảnh báo kết hợp shell ENTRYPOINT và CMD vì arguments không hoạt động như kỳ vọng.

## 30. Lab K — kiểm tra chính xác metadata của bốn images

~~~bash
docker image inspect \
  --format 'Exec EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:exec

docker image inspect \
  --format 'CmdOnly EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:cmd-only

docker image inspect \
  --format 'ShellCmd EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:shell-cmd

docker image inspect \
  --format 'ShellEP EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-demo:shell-entry
~~~

### Ghi vào bảng sau khi chạy

| Image | `Config.Entrypoint` | `Config.Cmd` | Khi đổi args sau image |
| --- | --- | --- | --- |
| `exec` | Python script array | `greet --name Docker` | Truyền cho Python script. |
| `cmd-only` | Không có ENTRYPOINT (nếu base không áp một entrypoint khác) | Python executable + args | Thay cả executable + args. |
| `shell-cmd` | Không có ENTRYPOINT | Shell command string đã chuẩn hóa | Thay toàn bộ default CMD. |
| `shell-entry` | Shell command qua `/bin/sh -c` | `inspect` trong config nhưng không được entrypoint dùng | Không tự truyền cho Python. |

**Đừng ghi đoán kết quả như một output thực.** `docker image inspect` là nguồn sự thật về metadata đã build; runtime process còn cần `docker container inspect`/`docker top`.

## 31. Lab L — quan sát PID 1 và graceful `docker stop`

Image `df002-demo:exec` có action `wait` được thiết kế **chỉ chờ signal và exit sạch**:

~~~bash
docker run -d --name df002-signal df002-demo:exec wait
docker logs --tail 10 df002-signal
docker top df002-signal
~~~

Lệnh `docker top` xem process chạy trong container. Trong log, kỳ vọng:

~~~text
started-wait pid=1
~~~

### Dừng container

~~~bash
docker stop --timeout 5 df002-signal
docker logs --tail 10 df002-signal
docker container inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  df002-signal
~~~

Với Python app.py hoạt động như dự kiến, log có:

~~~text
received-signal=15
stopped-cleanly
~~~

và container thường `Exited (0)`. Stop timeout 5s là giá trị dành cho lab; production cần đo shutdown deadlines theo workload thực.

### Dọn đúng container

~~~bash
docker rm df002-signal
~~~

Nếu container đã bị stop, `docker rm` là đủ. **Không dùng `docker rm -f`** hoặc xóa một container khác có tên trùng khi chưa xác minh ownership.

### Nếu vẫn thấy shell là PID 1

Kiểm tra bạn có thật sự dùng `df002-demo:exec` không, đã build Dockerfile đúng chưa, và có runtime `--entrypoint`/Compose override không. Đừng vội sửa Python signal handler trước khi đọc `.Config.Entrypoint`, `.Path`, `.Args` và `docker top`.

## 32. Lab M — chạy container theo tên để inspect cấu hình runtime

Khi container `--rm` thoát, `docker container inspect` không còn truy cập được container đó. Muốn đọc config, tạo **one-shot container với tên riêng, không dùng `--rm`**, rồi xóa:

~~~bash
docker run --name df002-one-shot df002-demo:exec inspect

docker container inspect \
  --format 'Path={{.Path}} Args={{json .Args}}' \
  df002-one-shot

docker container inspect \
  --format 'EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  df002-one-shot

docker container inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  df002-one-shot
~~~

Kỳ vọng:

- Container đã ở `exited` với exit code `0`.
- `Path` trỏ interpreter/entrypoint command.
- `Args` thể hiện các arguments mà Docker đưa tới executable.
- Runtime `Cmd` là `["inspect"]` vì command sau image **đã override default CMD**.

Sau khi xác nhận đây là container do lab vừa tạo:

~~~bash
docker rm df002-one-shot
~~~

**Phân biệt:** `docker image inspect` xem defaults được nhúng vào image; `docker container inspect` xem cấu hình sau runtime overrides.

## 33. Lab N — Compose có thể override `CMD` mà giữ `ENTRYPOINT`

Tạo `compose.yaml` trong **thư mục lab**:

~~~yaml
name: df002compose

services:
  demo:
    image: df002-demo:exec
    environment:
      APP_NAME: EnvFromCompose
    command: ["greet", "--name", "Compose"]
~~~

Không có port, volume, secret hoặc privileged mode. Service chỉ chạy action `greet` và thoát.

### Đọc Compose model

~~~bash
docker compose config
~~~

### Chạy one-shot

~~~bash
docker compose run --rm demo
docker compose run --rm demo inspect
docker compose run --rm demo greet --name ComposeOverride
~~~

Kết quả lần lượt:

- Mặc định Compose `command` → in `Compose`.
- `inspect` đặt sau service name trong `docker compose run` → app nhận action `inspect`.
- `greet --name ComposeOverride` → app nhận tên mới.

**Giải thích:** Image giữ exec-form `ENTRYPOINT` Python. Compose `command` thay **CMD**. `docker compose run SERVICE COMMAND...` lại có thể thay command cho một **one-off container**. Chạy `docker compose up` là một workflow khác; với app one-shot, container sẽ kết thúc sau khi in.

### Cleanup

~~~bash
docker compose ps -a
docker compose down
~~~

`docker compose down` ở đây không xóa dữ liệu quan trọng vì demo không dùng volumes. Dù vậy **chỉ chạy trong đúng project lab** và không thêm `-v` như phản xạ.

## 34. Compose `command`, `entrypoint` và giá trị `null`/rỗng

Docker Compose Specification cho phép override Dockerfile defaults:

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: ["inspect"]
~~~

Kết quả thông thường: entrypoint từ image + `inspect`.

### Khi dùng `null`

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: null
    entrypoint: null
~~~

`null` nghĩa là sử dụng **default của image** tại trường tương ứng.

### Khi dùng mảng rỗng

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: []
~~~

`[]` (hoặc empty string ở trường hợp được Compose hỗ trợ) nghĩa là **override thành empty command**, khác với `null`. Nếu image entrypoint cần arguments nhưng không có defaults, có thể lỗi application parser/usage.

### Override executable ở Compose

~~~yaml
services:
  demo:
    image: df002-demo:exec
    entrypoint: ["/bin/sh", "-c"]
    command: ["id; cat /app/build-marker.txt"]
~~~

Khi `entrypoint` được đặt **non-null**, Compose bỏ qua image default `CMD`; ở đây phải khai báo `command` rõ ràng. Đây là ví dụ chẩn đoán **trong lab**, không dùng cấu hình thay entrypoint để chạy shell trên production nếu không có authorization.

**Lưu ý:** Compose `command` dạng string **không tự dùng Dockerfile `SHELL`** giống shell-form `CMD`; muốn shell expansion/chaining thì gọi shell một cách tường minh, ví dụ `["/bin/sh","-c","echo ..."]` trong `command`.

## 35. Bảng lệnh `docker run` và Compose: thay đổi ở tầng nào?

| Tình huống | Thay đổi gì? | Còn giữ gì? |
| --- | --- | --- |
| `docker run IMAGE inspect` với exec ENTRYPOINT | Thay `CMD` bằng `inspect`. | `ENTRYPOINT` của image. |
| `docker run IMAGE python ...` không ENTRYPOINT | Thay toàn bộ CMD. | Filesystem và image env/user/workingdir defaults. |
| `docker run --entrypoint /bin/sh IMAGE -c ...` | Thay ENTRYPOINT và clear default CMD. | Image filesystem và những config khác nếu không override. |
| Compose `command: ["inspect"]` | Thay image CMD. | Image ENTRYPOINT nếu `entrypoint` không được override. |
| Compose `entrypoint: ["/bin/sh","-c"]` | Thay image ENTRYPOINT; image CMD không còn default theo Compose. | Image filesystem. |
| Compose `command: null` | Không override image CMD. | Defaults từ image. |
| Compose `command: []` | Override command thành empty. | Image ENTRYPOINT nếu không đổi. |

### Một bước tự kiểm tra quan trọng

**Khi thay ENTRYPOINT, đừng kỳ vọng CMD cũ tự đính kèm.** Đây là nơi nhiều debugging lệnh bỏ sót arguments. Hãy inspect runtime `.Config.Entrypoint`, `.Config.Cmd`, `.Path`, `.Args` và đối chiếu CLI/Compose config thực.

## 36. Kế thừa cấu hình từ base image có thể gây ngạc nhiên

Một image cha có thể đã đặt:

~~~dockerfile
ENTRYPOINT ["tool"]
CMD ["serve"]
~~~

Dockerfile con:

~~~dockerfile
FROM example/base:1.0
CMD ["--help"]
~~~

**Chỉ mang tính minh họa**: `example/base:1.0` không phải một image bắt buộc tồn tại. Nếu image con **không reset ENTRYPOINT**, `CMD ["--help"]` sẽ được đưa làm arguments cho executable `tool` đã kế thừa.

### Đổi ENTRYPOINT ở image con

Theo Dockerfile reference, nếu base image có `CMD`, việc **định nghĩa ENTRYPOINT mới** ở Dockerfile con sẽ **reset CMD inherited thành empty**; cần khai báo lại CMD nếu muốn có defaults:

~~~dockerfile
FROM example/base:1.0
ENTRYPOINT ["/usr/local/bin/newtool"]
CMD ["serve"]
~~~

**Không đoán dựa trên `FROM` hoặc Dockerfile con**. Image config cuối cùng mới là nguồn đáng tin:

~~~bash
docker image inspect \
  --format 'EP={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}' \
  IMAGE_NAME
~~~

Đây là một trong những lý do nhiều image chính thức có **entrypoint script** dù Dockerfile ứng dụng chỉ thấy `CMD`.

## 37. `SHELL` instruction đổi shell mặc định của các shell forms

Trên Linux, shell-form instructions thường chạy bằng `/bin/sh -c`. Có thể thay bằng:

~~~dockerfile
SHELL ["/bin/sh", "-c"]
RUN echo "running with sh"
~~~

Hoặc trên image có Bash:

~~~dockerfile
# Chỉ chạy nếu image thật sự chứa /bin/bash.
SHELL ["/bin/bash", "-c"]
RUN echo "running with bash"
~~~

`SHELL` chỉ ảnh hưởng **shell form** của `RUN`, `CMD`, `ENTRYPOINT` tương ứng, không khiến exec-form `CMD ["echo","$APP_NAME"]` tự thực hiện variable expansion.

**Đừng thêm `SHELL ["/bin/bash", "-c"]` vào Alpine image** nếu chưa cài Bash. Lab dùng `python:3.12-alpine`, mặc định có `/bin/sh` là đủ.

## 38. Shell script wrapper: luôn cân nhắc `exec "$@"`

Ứng dụng thực có thể cần init config trước khi chạy main process:

~~~sh
#!/bin/sh
set -eu

echo "Preparing application startup..."
# Các bước chuẩn bị an toàn, idempotent, đã kiểm chứng...
exec "$@"
~~~

Dockerfile pattern:

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py", "wait"]
~~~

Đây là **mẫu kiến trúc**, không phải file lab bắt buộc. `exec "$@"` thay shell bằng executable cùng arguments nhận được từ CMD hoặc `docker run`. Nếu shell không `exec`, Python có thể trở thành child process của PID 1 shell và stop signals không được chuyển tiếp đúng.

### Rủi ro từ wrapper

- Script quên shebang hoặc thiếu executable bit.
- Script có CRLF line endings làm interpreter path bị sai.
- Image distroless/scratch không có `/bin/sh`.
- Script thực thi migration phá dữ liệu ở mọi replica startup.
- `"$@"` bị bỏ quotes thành `$@` hoặc `$*`, làm split arguments sai.
- Script chạy một background process rồi exit, khiến container dừng dù server vẫn muốn phục vụ.

**Tránh để entrypoint script tự chạy migration nguy hiểm/không idempotent** khi nhiều replicas khởi động đồng thời. Điều phối migrations riêng theo runbook.

## 39. `EXPOSE` không phải `docker run -p`

Một Dockerfile cho HTTP service có thể có:

~~~dockerfile
EXPOSE 8080
CMD ["python", "-u", "/app/server.py"]
~~~

`EXPOSE` là **metadata khai báo cổng mà ứng dụng dự kiến lắng nghe**; bản thân nó không làm service chạy hoặc publish port ra host.

Khi chạy HTTP server thật:

~~~bash
docker run --publish 127.0.0.1:18002:8080 IMAGE_NAME
~~~

`--publish` tạo host port mapping. Nhưng image lab của bài **không có HTTP server**, nên **không cần `EXPOSE` hoặc `-p`**.

### Tránh một suy luận sai

Nếu container được xây:

~~~dockerfile
RUN echo "configured port 8080"
EXPOSE 8080
CMD ["sleep", "600"]
~~~

nó vẫn **không phục vụ HTTP requests**. `RUN` chỉ in build log, `EXPOSE` chỉ mô tả metadata, `sleep` chỉ làm process giữ container sống.

## 40. Build args không tự trở thành runtime CLI arguments

~~~dockerfile
ARG APP_VERSION=1.0
RUN printf '%s\n' "$APP_VERSION" > /app/version.txt
CMD ["greet"]
~~~

~~~bash
docker build --build-arg APP_VERSION=2.0 -t df002-demo:versioned .
~~~

Ở đây `--build-arg` ảnh hưởng quá trình build/file output nếu Dockerfile đã khai báo/đọc `APP_VERSION`, **không tự thêm `2.0` vào CMD hoặc truyền cho Python argparse**.

Nếu muốn app runtime biết version, có thể đưa version vào **file/OCI label/ENV** theo policy rồi cho app đọc, hoặc truyền `--env`/CLI args khi chạy. **Không dùng build arg chứa secrets hoặc thứ chỉ nên có tại runtime**.

### Lưu ý về ví dụ

Đoạn Dockerfile trên là snippet nên không build độc lập nếu không có các phần `FROM`, `WORKDIR`, `COPY`, `ENTRYPOINT` của một Dockerfile hoàn chỉnh. Các lệnh trong bài chỉ nên chạy theo lab có đầy đủ files, không chép một đoạn minh họa vào production.

## 41. Lúc nào chọn CMD-only, lúc nào chọn ENTRYPOINT + CMD?

| Kiểu image | Thiết kế khuyến nghị | Ví dụ use case |
| --- | --- | --- |
| Web/API service đơn giản | Thường `CMD ["python","-u","app.py"]` nếu không cần wrapper. | Server với startup command rõ. |
| Image làm công cụ CLI | `ENTRYPOINT ["tool"]` + `CMD ["default-subcommand"]` nếu phù hợp. | Linters, migrations, command tools. |
| Image có initialization script chuẩn | Exec-form `ENTRYPOINT ["/entrypoint.sh"]` với `exec "$@"`. | Tạo config/kiểm preflight rồi chạy server. |
| Image dành cho nhiều tasks | Một ENTRYPOINT CLI có subcommands, Compose/service command chọn args. | `api`, `worker`, `migrate` từ một artifact. |
| Image chỉ chạy một thao tác mặc định | `CMD ["executable","arg"]` có thể đủ. | Một one-shot batch đơn giản. |

**Đừng dùng ENTRYPOINT chỉ để ngăn người chạy image đổi command**: đó không phải security boundary. Runtime orchestrators vẫn có thể override.

### Một Dockerfile có thể thiếu cả CMD lẫn ENTRYPOINT không?

Nếu image cha có sẵn một trong hai, image con có thể kế thừa. Nếu **kết quả cuối không xác định executable/entrypoint/command hợp lệ** và người dùng không chỉ định command khi run, Docker không biết phải thực thi gì. Dùng `docker image inspect` để biết cấu hình thực, thay vì suy rằng Dockerfile nhất thiết tự ghi một CMD.

## 42. Những thao tác không thuộc trách nhiệm của `RUN`

| Mục tiêu | Cách nghĩ đúng |
| --- | --- |
| Tải dependency/cài compiler | `RUN` tại build (pin versions, cache hợp lý). |
| Biên dịch binary | `RUN` trong build stage; cân nhắc multi-stage. |
| Sao chép source code | `COPY`/`ADD` tùy mục đích, không dùng shell copy từ host ngoài context. |
| Chọn executable lúc container start | `ENTRYPOINT`/`CMD`. |
| Chọn env/secret lúc deploy | `docker run -e`, Compose environment/secrets hoặc orchestrator. |
| Chạy DB migrations production | Migration job/runbook riêng, không mặc định `RUN` hay mỗi entrypoint. |
| Ghi dữ liệu người dùng/runtime | Volume/database, không ghi cố định vào image build. |
| Dừng server sạch khi deploy | Exec-form PID 1 + signal handler + grace period. |

### Phản ví dụ thường thấy

~~~dockerfile
RUN echo "ready" && sleep 3600
~~~

Nếu image build xong, `sleep` đã kết thúc trong build. Container sau đó vẫn cần `CMD`/`ENTRYPOINT` riêng; `RUN` không duy trì process.

## 43. Multi-stage build: RUN của stage build khác runtime image

Khi dự án lớn hơn, bạn có thể:

~~~dockerfile
# Build stage
FROM alpine:3.21 AS builder
WORKDIR /src
RUN printf 'artifact-v1\n' > /src/artifact.txt

# Final runtime stage
FROM alpine:3.21
WORKDIR /app
COPY --from=builder /src/artifact.txt /app/artifact.txt
CMD ["cat", "/app/artifact.txt"]
~~~

**Lệnh `RUN` ở builder stage** tạo artifact, nhưng final image chỉ nhận file được `COPY --from`. Các build tools/temporary files không tự xuất hiện trong final stage.

### Điều cần hiểu

- Mỗi `FROM` bắt đầu stage có filesystem/config riêng.
- `RUN` thuộc stage hiện tại.
- `CMD`/`ENTRYPOINT` của **final image** quyết định runtime command.
- Nếu không đưa artifact sang final stage, runtime sẽ không nhìn thấy nó dù build stage có tạo thành công.

Đoạn này là ví dụ độc lập dùng Alpine, không thay Dockerfile Python lab. Nó minh họa cách tư duy build-time/runtime vẫn đúng khi BuildKit dùng multi-stage.

## 44. Security và supply chain: lệnh chạy lúc build cũng có quyền lực

Trong CI, `RUN` có thể thực thi code/scripts tải từ nguồn ngoài hoặc build dependencies. Điều đó mở ra supply-chain risks:

- `RUN curl URL | sh` có thể thực thi content không được pin/verify.
- Sử dụng `latest` cho base/dependency làm rebuild khó kiểm soát.
- Truyền token qua `ARG` có thể lộ trong build metadata/history.
- Chạy build với privileged Docker socket trên CI runner không tin cậy có thể cấp quyền điều khiển host.
- `COPY . .` dễ đưa secrets hoặc local configs vào image.
- ENTRYPOINT được thiết kế để chạy dưới root dù không cần quyền.

### Thực hành nhỏ nhưng hiệu quả

1. Chọn base image từ registry tin cậy, theo dõi patches và cân nhắc pin digest.
2. Có `.dockerignore` và `COPY` chọn lọc.
3. Không chạy scripts không rõ nguồn chỉ vì Dockerfile build thành công.
4. Dùng BuildKit secret mounts cho secrets cần trong build; runtime secrets từ công cụ orchestrator.
5. Chạy app bằng user không đặc quyền khi khả thi.
6. Gắn image provenance/version metadata theo CI và kiểm artifact digest.
7. Dùng healthchecks/readiness ngoài lệnh `CMD` khi ứng dụng phục vụ traffic.

**Image build success không đồng nghĩa image an toàn hoặc vận hành tốt.** Bài lab chỉ kiểm chứng command semantics với source nhỏ, không thay security audit.

## 45. Bảng troubleshooting RUN, CMD và ENTRYPOINT

| Triệu chứng | Nguyên nhân hay gặp | Cách xác minh/hướng xử lý |
| --- | --- | --- |
| `docker build` chạy mãi không xong | `RUN` khởi động server/sleep không kết thúc. | Xem Dockerfile step và build logs; server đặt ở CMD/ENTRYPOINT. |
| `RUN echo` xuất hiện lúc build nhưng không khi run | `RUN` chỉ được chạy trong build. | Đọc image marker/layer, phân biệt runtime logging. |
| `RUN cd /app` rồi `RUN pwd` không ở /app | Các RUN commands dùng shells khác nhau. | Dùng `WORKDIR /app` hoặc kết hợp trong cùng RUN. |
| Build lần 2 không in output của `RUN` | BuildKit cache hit. | `docker build --progress=plain`, kiểm cache inputs. |
| `COPY app.py` báo not found | Sai build context hoặc bị `.dockerignore` loại. | Kiểm thư mục chạy `docker build ... .` và ignore rules. |
| Image build OK nhưng `docker run` báo no command | Không có CMD/ENTRYPOINT hiệu lực và không đưa command ở CLI. | `docker image inspect .Config.Cmd/.Entrypoint`. |
| `docker run IMAGE inspect` báo executable not found | Image không có ENTRYPOINT script, CMD bị thay bởi `inspect`. | Dùng executable đầy đủ hoặc ENTRYPOINT phù hợp. |
| `docker run IMAGE inspect` vẫn chạy `greet` | Shell-form ENTRYPOINT không forward arguments. | Inspect entrypoint, chuyển sang exec form. |
| `docker run IMAGE --help` không hiển thị help của app | CMD-only image cố chạy `--help` như executable. | Có ENTRYPOINT CLI hoặc đưa executable trong command. |
| `CMD ["echo","$APP_NAME"]` in nguyên dấu `$` | Exec form không tự shell-expand. | Đọc env trong app hoặc gọi `sh -c` tường minh. |
| `ENTRYPOINT` và CMD kết hợp sai arguments | Shell/exec forms bị trộn, hoặc base có metadata inherited. | Inspect full image config, xem docs matrix. |
| `CMD` thứ nhất không hoạt động | Có nhiều CMD; chỉ cái cuối hiệu lực. | Chỉ giữ một CMD cuối trong stage. |
| Image con không dùng CMD từ base | Định nghĩa ENTRYPOINT mới reset CMD inherited. | Đặt lại CMD trong Dockerfile con. |
| `docker run --entrypoint sh` mất default args | Flag `--entrypoint` xóa image CMD. | Truyền arguments mới sau tên image. |
| Compose `command: null` khác `command: []` | `null` dùng image default; `[]` xóa default. | `docker compose config`, thử one-shot. |
| Compose `entrypoint` mới làm image CMD bị bỏ | Compose non-null entrypoint ignore image CMD. | Đặt `command` tường minh khi override. |
| Container restart/stop chậm | Shell PID 1 không forward `SIGTERM`, app không xử lý signal. | `docker top`, logs, entrypoint form, signal handler. |
| Container exit ngay dù dự kiến chạy lâu | App action one-shot, hoặc shell script background rồi exit. | `docker ps -a`, `docker logs`, exit code. |
| Runtime `Permission denied` khi chạy script | File mode/shebang/UID hoặc mount permission sai. | `docker image inspect .Config.User`, `ls -l`, file line endings. |
| `python: can't open file` | `COPY` sai path, `WORKDIR` khác, image file thiếu. | Inspect image via authorized `--entrypoint /bin/sh`. |
| Python vẫn thấy biến ENV cũ | CLI override chưa áp hoặc Compose environment override. | `docker image inspect .Config.Env`, runtime env/Compose config. |
| `EXPOSE` có rồi nhưng HTTP không vào được | Không có server hoặc thiếu port publish. | Kiểm process/listener, `docker run -p`, network policy. |
| Image từ remote registry khác local | Tag đã đổi, base image digest/platform khác. | Image digest, registry reference, `docker version`. |
| Build ARG có secret trong history | Truyền secret qua ARG/ENV không phù hợp. | Secret incident response, BuildKit secret mounts, rotation. |
| Dọn lab ảnh hưởng tài nguyên khác | Dùng prune/force remove hoặc tên trùng. | Kiểm ownership, xóa theo tên cụ thể. |

### Lệnh chẩn đoán ngắn, phần lớn chỉ đọc

~~~bash
docker context show
docker image inspect --format '{{json .Config.Entrypoint}}' df002-demo:exec
docker image inspect --format '{{json .Config.Cmd}}' df002-demo:exec
docker image inspect --format '{{.Config.User}}' df002-demo:exec
docker image history df002-demo:exec
docker ps -a --filter name=df002-
docker compose config
~~~

Với container đang chạy:

~~~bash
docker top CONTAINER_NAME
docker container inspect --format '{{json .Args}}' CONTAINER_NAME
docker logs --tail 30 CONTAINER_NAME
~~~

`CONTAINER_NAME` là placeholder. `docker compose config` chỉ có ý nghĩa khi đang ở đúng Compose project/`-f` inputs.

## 46. Case study: một `RUN` tưởng khởi động server nhưng container không phục vụ

### Tình huống

Dockerfile:

~~~dockerfile
FROM python:3.12-alpine
COPY server.py /app/server.py
RUN python /app/server.py
CMD ["echo", "image-ready"]
~~~

Nếu `server.py` chạy mãi, quá trình **build** có thể không kết thúc. Nếu nó chỉ chạy ngắn và exit, image vẫn chỉ có `CMD echo` làm startup default. Container không có server.

### Nguyên nhân gốc

`RUN` thực thi lệnh trong build environment; nó **không giữ một daemon từ build sống qua runtime**. Docker image chỉ giữ filesystem snapshots/config, không giữ live process.

### Sửa

~~~dockerfile
FROM python:3.12-alpine
COPY server.py /app/server.py
CMD ["python", "-u", "/app/server.py"]
~~~

Đây vẫn là snippet; production server cần port, healthcheck, non-root user, resource/security config và graceful signal handling phù hợp.

**Tiêu chí kiểm chứng:** `docker build` kết thúc, `docker run` tạo server process, endpoint/healthcheck có thể được kiểm tra, stop signal được xử lý. Không kết luận từ build output “server started” một mình.

## 47. Case study: ứng dụng không nhận `SIGTERM` vì shell-form ENTRYPOINT

### Tình huống

~~~dockerfile
ENTRYPOINT python -u /app/server.py
~~~

Container chạy, nhưng khi deployment dừng/recreate thì đợi hết timeout rồi bị `SIGKILL`. Các requests đang chạy bị ngắt và worker không flush state.

### Nguyên nhân có thể

- PID 1 là `/bin/sh -c`, Python là child.
- Shell không forward stop signal như chương trình mong đợi.
- Python app chưa có SIGTERM handler/graceful shutdown.
- Timeout ứng dụng cần lớn hơn grace period đã cấp.

### Sửa có kiểm chứng

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/server.py"]
~~~

Hoặc một script wrapper:

~~~sh
#!/bin/sh
set -eu
exec python -u /app/server.py
~~~

Sau đó **test bằng `docker stop`** với timeouts hữu hạn, đọc logs/exit status và thử request drain trong staging. **Không giả định chỉ đổi syntax đã xử lý hết mọi vấn đề gracefully shutdown**.

## 48. Case study: người vận hành nhập argument nhưng image khởi động sai tool

### Tình huống

Một CLI image định chạy:

~~~text
docker run my-cli --help
~~~

nhưng Dockerfile chỉ có:

~~~dockerfile
CMD ["/usr/local/bin/my-cli", "serve"]
~~~

Khi gọi `docker run my-cli --help`, Docker cố tìm executable tên `--help`. Lỗi có thể giống "executable file not found in $PATH".

### Giải pháp

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/my-cli"]
CMD ["serve"]
~~~

Giờ `docker run my-cli --help` truyền `--help` cho đúng program. Người dùng vẫn có thể dùng `docker run --entrypoint ...` nếu thật sự cần thay executable.

**Đừng chuyển mọi image server sang ENTRYPOINT theo phản xạ**; chọn pattern theo mục tiêu UX và deployment workflow.

## 49. Case study: Compose ghi đè command nhưng thiếu args quan trọng

### Tình huống

Image:

~~~dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["greet", "--name", "Docker"]
~~~

Compose:

~~~yaml
services:
  demo:
    image: df002-demo:exec
    command: ["--name", "Compose"]
~~~

Compose `command` **thay** CMD; nó không tự thêm phần `greet` từ CMD cũ. Process thực chạy gần như:

~~~text
python -u /app/app.py --name Compose
~~~

Với `app.py` của lab, vì action có default `greet`, lệnh này **vẫn có thể chạy thành công**, nhưng với một CLI khác yêu cầu positional subcommand thì có thể lỗi. Đó là ví dụ cho lý do cần xem **chính xác argv runtime**, không tự đoán.

### Thói quen tốt

- Viết toàn bộ list arguments cần thiết vào Compose `command`.
- Dùng `docker compose config` để xem model hiệu lực.
- Chạy one-shot test và inspect `Path/Args`.
- Không dùng một config override từng phần với giả định Docker sẽ “merge” mảng CMD từ image.

## 50. Case study: một Dockerfile build được nhưng bị copy secrets

### Tình huống

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
~~~

Trong build context tình cờ có:

~~~text
.env
id_rsa
private-config.json
~~~

Nếu không có `.dockerignore` hoặc rule `COPY` chọn lọc, các files có thể nằm trong image filesystem/layers và được phát tán khi push.

### Hướng xử lý

1. Không push image có khả năng chứa secrets.
2. Nếu đã publish, thực hiện incident response: revoke/rotate credentials, xác định phạm vi image/registry cache và phối hợp xóa artifact theo policy.
3. Dùng `.dockerignore`, `COPY` chọn lọc và checks kiểm build context.
4. Với secrets trong build, dùng BuildKit `RUN --mount=type=secret`, không `ARG TOKEN`.
5. Với runtime secrets, dùng secret manager/orchestrator, không bake token vào Dockerfile.

**Một image đã chứa secret trong layer cũ không trở nên an toàn chỉ nhờ thêm `RUN rm /app/.env` ở layer sau.** Layer history có thể vẫn chứa bytes. Cần build lại từ nguồn sạch và xử lý artifact cũ.

## 51. Lab checklist đánh giá kết quả thực hành

Trước khi kết luận đã hiểu ba chỉ thị, tự điền bằng chứng:

| Bằng chứng | Lệnh/phép thử | Đạt khi |
| --- | --- | --- |
| Image build được | `docker build -t df002-demo:exec .` | Build exit 0. |
| RUN tạo marker | `docker run --rm df002-demo:exec inspect` | `build_marker` có nội dung đúng. |
| User không root | `inspect` output | `uid=10001` trong Linux lab. |
| WORKDIR đúng | `inspect` output | `cwd=/app`. |
| Exec-form entrypoint | `docker image inspect` | Python + app.py ở `Entrypoint`. |
| CMD default | `docker run --rm df002-demo:exec` | In tên `Docker`. |
| CMD override | `docker run ... greet --name Lan` | In tên `Lan`, không chạy default thêm. |
| ENTRYPOINT giữ nguyên khi đổi args | `docker run ... inspect` | Chạy app.py inspect. |
| ENTRYPOINT override | `--entrypoint /bin/sh ... -c ...` | Shell được chạy, không thêm CMD cũ. |
| CMD-only không có EP | `docker image inspect df002-demo:cmd-only` | Defaults đúng pattern CMD-only. |
| CMD-only override executable | `docker run ... python ... inspect` | Chạy Python inspect. |
| Shell CMD expand env | `-e APP_NAME=RuntimeOverride` | Output có RuntimeOverride. |
| Shell ENTRYPOINT bỏ positional args | `docker run ...shell-entry inspect` | Không chuyển thành app inspect. |
| Stop signal tới PID 1 | `docker stop df002-signal` | Log `received-signal`/`stopped-cleanly`. |
| Compose command override | `docker compose run --rm demo` | In tên Compose. |
| Không còn container lab | `docker ps -a --filter name=df002-` | Không còn container ngoài dự kiến. |

**Lưu ý:** Output/ID/version phụ thuộc môi trường. Bảng là tiêu chí kỳ vọng, **không phải báo cáo đã chạy lab** trong quá trình biên soạn.

## 52. Bài tập biến thể

### Bài tập 1 — Đổi command mặc định

Trong `Dockerfile`, đổi:

~~~dockerfile
CMD ["inspect"]
~~~

Rebuild dưới tag **mới** `df002-demo:inspect-default`, chạy `docker run --rm ...` và giải thích vì sao `ENTRYPOINT` vẫn là Python script.

**Tiêu chí:** Không chỉnh `ENTRYPOINT`, chỉ đổi default arguments.

### Bài tập 2 — Thay biến môi trường

Giữ Dockerfile gốc, chạy:

~~~bash
docker run --rm -e APP_NAME=EnvTest df002-demo:exec greet
~~~

Giải thích vì sao tên là `EnvTest` nhưng:

~~~bash
docker run --rm -e APP_NAME=EnvTest df002-demo:exec
~~~

lại in tên `Docker`.

### Bài tập 3 — Shell expansion có chủ đích

So sánh:

~~~dockerfile
CMD ["echo", "$APP_NAME"]
~~~

và:

~~~dockerfile
CMD ["sh", "-c", "echo \"$APP_NAME\""]
~~~

Tự dự đoán output, rồi build một image **chỉ có CMD** để tránh ENTRYPOINT của image lab thêm args ngoài ý muốn.

### Bài tập 4 — PID 1/stop

Chạy `df002-demo:exec wait` với container name riêng, quan sát `docker top`, dừng bằng `docker stop` rồi đọc logs. Thử phiên bản shell form **chỉ trong lab** và so sánh process tree/stop behavior; đừng biến thử nghiệm thành vòng lặp liên tục.

### Bài tập 5 — Truy tìm lỗi trước khi sửa Dockerfile

Image build xong nhưng CLI báo `executable file not found`. Trước khi rebuild, thu:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}}' IMAGE
docker image inspect --format '{{json .Config.Cmd}}' IMAGE
~~~

Giải thích image có ENTRYPOINT không, lệnh `docker run IMAGE ARG` đang override gì và executable còn tồn tại ở đường dẫn nào.

## 53. Câu hỏi tự đánh giá

**Câu 1.** `RUN` có chạy lại mỗi lần `docker run` không?

*Gợi ý:* Không; nó là build-time instruction.

**Câu 2.** File do `RUN printf ... > /app/x` tạo có thể tồn tại trong image không?

*Gợi ý:* Có; thay đổi filesystem được snapshot vào image nếu không bị che/xóa ở step sau.

**Câu 3.** `RUN cd /app` có thay working directory vĩnh viễn không?

*Gợi ý:* Không; dùng `WORKDIR`.

**Câu 4.** `CMD` có thực thi khi builder gặp chỉ thị đó không?

*Gợi ý:* Không; nó định nghĩa runtime command/defaults.

**Câu 5.** Có thể có hai `CMD` cùng hiệu lực trong một Dockerfile stage không?

*Gợi ý:* Không; chỉ cái cuối có hiệu lực.

**Câu 6.** Với `ENTRYPOINT ["tool"]` và `CMD ["run"]`, `docker run IMAGE test` chạy gì?

*Gợi ý:* `tool test`, không phải `tool run test`.

**Câu 7.** Khi không có ENTRYPOINT, `docker run IMAGE test` có nghĩa gì?

*Gợi ý:* Dùng `test` làm executable/command override CMD.

**Câu 8.** `docker run --entrypoint /bin/sh IMAGE -c '...'` có giữ CMD mặc định không?

*Gợi ý:* Không; Docker clears default CMD.

**Câu 9.** Shell form `ENTRYPOINT tool run` có tự forward CMD args tới `tool` không?

*Gợi ý:* Không theo cách exec-form ENTRYPOINT làm.

**Câu 10.** JSON array `CMD ['echo','hi']` hợp lệ không?

*Gợi ý:* Không; exec form cần JSON double quotes.

**Câu 11.** `CMD ["echo", "$HOME"]` có shell expansion không?

*Gợi ý:* Không; trừ khi chủ động gọi shell.

**Câu 12.** `RUN echo "$HOME"` có thể expand `$HOME` không?

*Gợi ý:* Shell-form RUN trên Linux gọi shell.

**Câu 13.** Vì sao exec-form ENTRYPOINT thường tốt hơn shell form cho server dài hạn?

*Gợi ý:* Main process nhận signals trực tiếp và PID 1 behavior rõ hơn.

**Câu 14.** Dùng exec form có tự làm app graceful shutdown không?

*Gợi ý:* Không; app phải handle signals, child processes và deadlines.

**Câu 15.** `--build-arg` có tự trở thành env runtime không?

*Gợi ý:* Không; `ARG` và `ENV` khác nhau.

**Câu 16.** `ENV APP_NAME=Demo` có tự expand khi trong exec-form CMD chứa `"$APP_NAME"` không?

*Gợi ý:* Không; biến tồn tại trong environment nhưng không có shell expansion.

**Câu 17.** `COPY app.py` lấy file từ đâu?

*Gợi ý:* Build context, sau khi áp `.dockerignore`.

**Câu 18.** Tại sao `COPY . .` có rủi ro?

*Gợi ý:* Có thể đưa secrets/cache/local files vào image.

**Câu 19.** `EXPOSE 8080` có tự tạo host port 8080 không?

*Gợi ý:* Không; cần publish/mapping và thực sự có server listening.

**Câu 20.** `docker compose command: null` và `command: []` giống nhau không?

*Gợi ý:* Không; một cái dùng default image, cái còn lại override thành empty.

**Câu 21.** Compose `entrypoint` non-null có tự giữ image CMD không?

*Gợi ý:* Không; Compose ignores default CMD when overriding entrypoint.

**Câu 22.** Vì sao `docker build` lần thứ hai có thể không thực thi lại `RUN`?

*Gợi ý:* BuildKit cache.

**Câu 23.** Khi image cha có CMD và Dockerfile con đổi ENTRYPOINT, điều gì cần kiểm tra?

*Gợi ý:* CMD inherited có thể bị reset; đặt lại CMD ở image con.

**Câu 24.** `docker image inspect .Config.Cmd` và `docker container inspect .Args` trả cùng loại dữ liệu?

*Gợi ý:* Không; một cái là image defaults, cái kia là args của container được tạo.

## 54. Checklist đánh giá Dockerfile đầu tiên

- [ ] Đã chọn Docker context/Engine lab, không phải production.
- [ ] Có source `app.py`, `Dockerfile` và `.dockerignore` trong context đúng.
- [ ] `FROM` dùng base image tin cậy, nhận thức tag có thể mutable.
- [ ] `WORKDIR` là path rõ ràng, không phụ thuộc `RUN cd`.
- [ ] `COPY` chỉ đưa những files cần thiết vào image.
- [ ] `.dockerignore` loại secrets, repository metadata và local artifacts không cần.
- [ ] `RUN` chỉ làm build-time setup/artifact creation, không chạy server vô hạn.
- [ ] Đã xác minh file tạo bởi RUN còn trong image sau build.
- [ ] Hiểu BuildKit cache và không coi build success là RUN luôn thực thi lại.
- [ ] `CMD` chỉ có một định nghĩa hiệu lực cho final stage.
- [ ] `ENTRYPOINT`/`CMD` dùng exec form đúng JSON khi muốn rõ arguments/signals.
- [ ] Không dùng single quotes trong JSON array.
- [ ] Biết `docker run IMAGE args...` thay toàn bộ CMD, giữ exec ENTRYPOINT.
- [ ] Biết `docker run --entrypoint` thay executable và clear image default CMD.
- [ ] Phân biệt CMD-only image với ENTRYPOINT + CMD image.
- [ ] Shell-form CMD có shell expansion; exec-form không tự expand.
- [ ] Không dùng shell-form ENTRYPOINT khi cần pass positional arguments trực tiếp tới app.
- [ ] Nếu bắt buộc dùng shell wrapper, cân nhắc `exec "$@"` và signal handling.
- [ ] Process dài hạn có graceful shutdown/stop timeout phù hợp.
- [ ] Có thể đọc `docker image inspect` và `docker container inspect` để xác minh cấu hình.
- [ ] Hiểu `ENV` và `ARG` khác nhau về runtime persistence.
- [ ] Không chứa token/credentials trong `ARG`, `ENV`, build logs và image layers.
- [ ] App chạy non-root khi có thể, files/path có permissions đúng.
- [ ] Không nhầm `EXPOSE` với host port publishing.
- [ ] Compose `command`/`entrypoint` overrides được test và đọc qua `docker compose config`.
- [ ] Không nhầm `null` với `[]` trong Compose command/entrypoint.
- [ ] Đã thử ít nhất một mode default, một CMD override và một ENTRYPOINT override.
- [ ] Đã thử `docker stop` trên process demo và đọc logs/exit code.
- [ ] Không tạo named volumes, published ports hoặc Docker socket mounts không cần thiết cho lab.
- [ ] Đã kiểm tra image/user/working directory qua metadata.
- [ ] Những ví dụ anti-pattern không bị áp lên production.
- [ ] Cleanup theo chính xác tên containers/images lab, không dùng prune toàn cục.
- [ ] Nếu Dockerfile thay đổi sau build, đã rebuild image tag/version đúng trước khi test.
- [ ] Test output được ghi là kết quả **thực đã chạy** hoặc kỳ vọng; không trộn lẫn.

## 55. Dọn tất cả tài nguyên lab đúng phạm vi

### Bước 1 — xác nhận ownership trước khi xóa

~~~bash
docker ps -a --filter name=df002-
docker image ls df002-demo
~~~

Nếu `df002-signal` hoặc `df002-one-shot` chưa được dọn trong các lab trước, xác minh chúng thuộc bài rồi dùng `docker stop`/`docker rm` theo trạng thái, **không dùng `-f` hoặc xóa container không rõ owner**.

### Bước 2 — dọn Compose project thử nghiệm

Trong thư mục `dockerfile-002-lab`:

~~~bash
docker compose ps -a
docker compose down
~~~

Không chạy `docker compose down -v`; lab không cần volume, nhưng nên giữ thói quen tránh thao tác xóa dữ liệu nếu cấu hình đã được sửa.

### Bước 3 — dọn các image tags do lab tạo

Nếu chắc chắn đây là những tags do bạn vừa tạo và không container nào còn dùng:

~~~bash
docker image rm \
  df002-demo:exec \
  df002-demo:cmd-only \
  df002-demo:shell-cmd \
  df002-demo:shell-entry
~~~

Nếu bạn tự tạo thêm `df002-demo:inspect-default` hoặc `:versioned` cho bài biến thể, chỉ xóa tag đó **sau khi xác minh ownership**.

**Không dùng** `docker image prune -a`, `docker system prune --volumes` hay xóa Docker data-root trực tiếp. Image `python:3.12-alpine` có thể được project khác sử dụng; không tự xóa nó.

### Bước 4 — kiểm tra sau cleanup

~~~bash
docker ps -a --filter name=df002-
docker image ls df002-demo
~~~

Những file `app.py`, `Dockerfile*`, `compose.yaml` và `.dockerignore` là **file học viên tạo trong thư mục lab**; chỉ tự xóa thư mục này nếu nó còn đúng nội dung lab và không có files quan trọng.

## 56. Tổng kết

Một Dockerfile đầu tiên đáng tin cậy không chỉ là file “build được image”, mà phải khiến người học hiểu **thời điểm nào lệnh được thực thi** và **lệnh nào sẽ trở thành main process**.

**`RUN` thực thi trong build** và lưu filesystem changes, nên phù hợp chuẩn bị artifacts/cài dependencies. **`CMD` ghi default command hoặc args của image** và được override bằng command/arguments sau tên image trong `docker run`. **`ENTRYPOINT` ghi chương trình chính**; khi dùng exec form với CMD exec form, Docker kết hợp executable + default args, còn `--entrypoint` có thể thay executable và xóa default CMD.

**Exec form và shell form không chỉ là khác cách viết.** Shell form có expansion/pipes nhưng có thể gây hành vi bất ngờ với arguments và PID 1. Exec form rõ hơn cho ứng dụng dài hạn và thuận tiện để kiểm soát graceful shutdown; ứng dụng vẫn phải xử lý signals đúng.

Lab với Python và bốn biến thể image giúp tự kiểm chứng bằng `docker build`, `docker run`, `docker image inspect`, `docker container inspect` và `docker stop`. Những thao tác đó tạo nền tảng để tiến tới Docker Compose, BuildKit, multi-stage builds, bảo mật image và triển khai/khôi phục an toàn.

**Chuỗi thực hành cần nhớ:** **viết Dockerfile → build image → inspect defaults → run mặc định → override CMD → override ENTRYPOINT → quan sát PID 1/signals → so sánh shell/exec → thử Compose → cleanup**.

## Tài liệu tham khảo chính thức

- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `CMD`, `ENTRYPOINT`, shell/exec forms và bảng kết hợp.
- [Docker Docs — Dockerfile overview](https://docs.docker.com/build/concepts/dockerfile/): `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD` và build context.
- [Docker Learn — Write your first Dockerfile](https://docs.docker.com/learn/content/write-your-first-dockerfile/): quy trình Dockerfile đầu tiên, build/run và kiểm tra command defaults.
- [Docker Docs — Overriding container defaults](https://docs.docker.com/get-started/docker-concepts/running-containers/overriding-container-defaults/): thay `CMD`/`ENTRYPOINT` khi chạy container hoặc Compose.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `[COMMAND] [ARG...]`, `--entrypoint`, `--env`, `--rm`.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): default entrypoint và lưu ý `--entrypoint` clears image CMD.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): `Config.Entrypoint`, `Config.Cmd`, `Config.WorkingDir` và `Config.User`.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): runtime `Path`, `Args`, `State` và config.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/): build history và các layer metadata.
- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals, timeouts và container lifecycle.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): `ARG`/`ENV`, persistence và bảo mật.
- [Docker Docs — Docker build cache](https://docs.docker.com/build/cache/): cache behavior và quản lý build layers.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): build context, `.dockerignore` và nguồn của `COPY`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts thay vì `ARG`/`ENV`.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): phân biệt artifacts ở build stage và final runtime image.
- [Docker Build Check — JSON args recommended](https://docs.docker.com/reference/build-checks/json-args-recommended/): rủi ro signals từ shell-form CMD/ENTRYPOINT.
- [Docker Compose Specification — Container spec command and entrypoint](https://docs.docker.com/reference/compose-file/container-spec/): `command`, `entrypoint`, `null` và empty overrides.
- [Docker Compose Specification — Merge](https://docs.docker.com/reference/compose-file/merge/): `command`/`entrypoint` bị override khi merge Compose files.
- [Docker CLI — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off service run/command overrides.
- [Docker CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra Compose model sau merge và interpolation.
