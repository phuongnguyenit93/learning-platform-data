# Phân biệt lệnh dạng danh sách với lệnh cần shell xử lý trong Docker Compose

## Mục tiêu học tập

Trong phần **Khai báo service** của Docker Compose, trường `command` cho phép chỉ định lệnh được chạy khi container khởi động. Bạn có thể viết lệnh thành **danh sách đối số** hoặc thành **chuỗi**. Hai cách viết này dễ gây nhầm lẫn khi lệnh có ký tự `&&`, `|`, `>` hay biến môi trường `$VAR`.

Sau bài này, bạn có thể:

- Đọc đúng lệnh trong `services.<service>.command` và phân biệt **chương trình cần chạy** với **các đối số truyền cho chương trình**.
- Chọn dạng danh sách khi chạy trực tiếp một tiến trình; gọi rõ `/bin/sh -c` khi cần toán tử, nội suy biến hoặc cú pháp của shell.
- Giải thích vì sao `command: echo ready && sleep 10` không thực hiện chuỗi lệnh như bạn có thể tưởng.
- Phân biệt nội suy biến ở **Compose** với khai triển biến ở **shell trong container**.
- Biết `command` và `entrypoint` tương tác với mặc định của image như thế nào; hiểu tác động đến signal, mã thoát và kiểm thử.
- Nhận ra sự khác nhau giữa `healthcheck.test: ["CMD", ...]` và `["CMD-SHELL", ...]`.

Bối cảnh áp dụng là một stack phát triển hoặc kiểm thử tích hợp có nhiều service, network, volume và healthcheck. Chọn đúng kiểu lệnh giúp API, worker, database hoặc tiến trình khởi tạo chạy ổn định, dễ tái tạo và dễ đọc log khi có sự cố.

## 1. Container nhận một chương trình và danh sách đối số

Ở mức đơn giản hóa, container khởi động một tiến trình theo mô hình:

~~~text
program argv[1] argv[2] argv[3] ...
~~~

Ví dụ:

~~~text
python -m http.server 8000
~~~

Chương trình cần chạy là `python`. Các phần `-m`, `http.server` và `8000` là đối số. Với cách chạy trực tiếp, Docker không tự cần một shell đứng giữa để hiểu các đối số đó.

Trong Compose, hai cách khai báo phổ biến là:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
~~~

và:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: python -m http.server 8000
~~~

Cả hai đều mô tả ý định chạy lệnh Python trên. Dạng danh sách cho thấy ranh giới từng đối số rõ ràng hơn; dạng chuỗi dễ đọc khi lệnh đơn giản. Tuy nhiên **chuỗi trong trường `command` của Compose không tự có nghĩa là “chạy qua shell”**.

Đây là điểm khác với cách hiểu thường gặp từ Dockerfile: Dockerfile có cú pháp shell form `CMD echo hello`, nhưng Compose Specification nêu rằng chuỗi `command` **không ngầm chạy theo `SHELL` của image**. Nếu cần khả năng của shell, hãy gọi shell một cách tường minh.

### So sánh nhanh

| Cách khai báo | Chương trình và đối số | Tự xử lý `&&`, `|`, `>`, `$VAR`? |
|---|---|---|
| `command: ["echo", "ready"]` | Chạy `echo` với đối số `ready` | Không |
| `command: echo ready` | Chuỗi lệnh đơn giản được Compose diễn giải thành lệnh/đối số | Không tự mở shell |
| `command: ["sh", "-c", "echo ready && echo done"]` | Chạy `sh` với `-c` và một chuỗi script | Có, do `sh` xử lý |
| `command: ["python", "-m", "http.server", "8000"]` | Chạy trực tiếp Python và ba đối số | Không cần shell |

**Nguyên tắc:** Nếu chỉ cần thực thi một chương trình với các tham số xác định, ưu tiên **list form**. Nếu cần các phép toán của shell hoặc nhiều lệnh liên tiếp, dùng shell một cách chủ đích, đồng thời nhận thức rằng bạn đã thêm một tầng xử lý câu lệnh.

## 2. Dạng danh sách: rõ ràng từng đối số

Với YAML list:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
~~~

các phần tử tương ứng với `argv` mà tiến trình nhận:

~~~text
argv[0] = python
argv[1] = -m
argv[2] = http.server
argv[3] = 8000
~~~

Bạn cũng có thể viết cùng nội dung ở dạng list một dòng:

~~~yaml
command: ["python", "-m", "http.server", "8000"]
~~~

Với một đối số chứa khoảng trắng, list form tránh phải suy luận cách tách từ:

~~~yaml
command: ["python", "-c", "print('hello Compose')"]
~~~

Chuỗi `print('hello Compose')` được truyền như **một đối số** cho `python -c`. Dấu cách bên trong đối số không làm nó bị tách thành hai phần.

Dạng này phù hợp cho:

- Web server hoặc API có câu lệnh start cố định: `["node", "server.js"]`, `["python", "-m", "http.server", "8000"]`.
- Worker chạy đúng một chương trình: `["python", "worker.py", "--queue", "emails"]`.
- Lệnh có đường dẫn hoặc giá trị cấu hình chứa khoảng trắng.
- Những service cần giữ cách truyền đối số tường minh, thuận tiện khi review và bảo trì.

### Dạng list không thực thi cú pháp shell

Ví dụ:

~~~yaml
command: ["echo", "ready && echo done"]
~~~

tiến trình `echo` nhận chuỗi `ready && echo done` làm dữ liệu và in ra chuỗi ấy. Nó **không** hiểu `&&` là “chỉ chạy lệnh sau khi lệnh trước thành công”, vì chưa có shell xử lý toán tử.

Tương tự:

~~~yaml
command: ["echo", "$$APP_NAME"]
~~~

không tự dùng biến `APP_NAME` của container để tạo giá trị. Compose đổi `$$APP_NAME` thành ký tự `$APP_NAME` trong đối số, còn tiến trình `echo` nhận chuỗi đó theo nghĩa đen vì không có shell xử lý tiếp. Muốn mở rộng biến tại runtime cần shell hoặc chính ứng dụng phải đọc biến qua API môi trường của hệ điều hành.

## 3. Khi nào thực sự cần shell?

Một shell như `/bin/sh` là chương trình biết phân tích cú pháp lệnh. Khi chạy:

~~~text
/bin/sh -c 'echo ready && sleep 10'
~~~

`sh` nhận chuỗi sau `-c` như một script, thực thi `echo ready` rồi chỉ tiếp tục `sleep 10` nếu lệnh trước thành công.

Các đặc tính sau là của **shell**, không phải của Docker Compose:

| Cú pháp | Tác dụng của shell | Ví dụ |
|---|---|---|
| `&&` | Chỉ chạy vế sau nếu vế trước có mã thoát 0 | `check-config && start-server` |
| `||` | Chạy vế sau khi vế trước thất bại | `check || echo failed` |
| `;` hoặc xuống dòng | Phân tách nhiều câu lệnh | `echo begin; date` |
| `|` | Đưa stdout của lệnh trước sang stdin lệnh sau | `printf 'a\nb\n' \| grep b` |
| `>` và `>>` | Ghi hoặc nối tiếp stdout vào file | `echo ready > /tmp/state` |
| `$VAR`, `$(command)` | Khai triển biến và thực thi lệnh con | `echo "$$APP_NAME"` trong file Compose |
| `*.log` | Mở rộng pattern thành tên file phù hợp | `ls /var/log/*.log` |
| `for`, `if`, `while` | Điều khiển luồng ở mức shell | `while ...; do ...; done` |

Để shell thực sự xử lý các ký hiệu trên, khai báo rõ:

~~~yaml
services:
  task:
    image: alpine:3.20
    command:
      - /bin/sh
      - -c
      - |
        echo "ready"
        echo "done" > /tmp/result.txt
        cat /tmp/result.txt
~~~

Trong list trên có **ba** phần tử: đường dẫn shell, tùy chọn `-c` và một chuỗi script nhiều dòng. Dấu `|` ngay sau dấu `-` cuối trong YAML là **block scalar** của YAML (giữ xuống dòng), khác dấu `|` nằm trong script để tạo pipe.

> `/bin/sh` không có mặt trong mọi image. Các image tối giản như distroless có thể không chứa shell. Nếu image không có shell, hãy chạy binary trực tiếp hoặc tạo image có runtime phù hợp; đừng giả định luôn có `bash`. Alpine phổ biến dùng `/bin/sh` (BusyBox/ash), không hỗ trợ mọi tính năng riêng của Bash như `[[ ... ]]` hay mảng Bash.

### Lỗi dễ gặp: nghĩ chuỗi `command` có shell

Ví dụ sau **không phải cách đáng tin cậy** để chạy hai lệnh:

~~~yaml
services:
  worker:
    image: alpine:3.20
    command: echo ready && sleep 10
~~~

Compose không tự gọi `sh -c`; trong trường hợp này các ký hiệu có thể chỉ được chuyển thành đối số của `echo`. Container in văn bản rồi kết thúc nhanh thay vì đợi 10 giây.

Cách đúng nếu mục tiêu là dùng `&&`:

~~~yaml
services:
  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "echo ready && exec sleep 10"]
~~~

Ở đây `sh` hiểu `&&`, còn `exec sleep 10` thay thế shell bằng tiến trình `sleep` khi tới bước cuối. Tác dụng của `exec` đối với tiến trình chính sẽ được giải thích ở phần 6.

## 4. Hai nơi cùng có thể xử lý ký tự `$`

Một lỗi khó nhận biết khi viết Compose là **có hai thời điểm xử lý biến**:

1. **Trước lúc chạy container:** Compose nội suy `${NAME}` hoặc `$NAME` từ biến shell, `.env` hay nguồn môi trường mà Compose đọc.
2. **Khi container đã chạy:** Nếu dùng `sh -c`, shell trong container mới khai triển `$NAME` từ biến môi trường của **container**.

Hai môi trường biến này không nhất thiết giống nhau. Biến ở `services.<name>.environment` là biến truyền cho container, còn file `.env` chủ yếu cung cấp giá trị cho nội suy cấu hình Compose.

### Ví dụ yêu cầu khai triển tại runtime

~~~yaml
services:
  show-name:
    image: alpine:3.20
    environment:
      APP_NAME: "compose-runtime"
    command: ["/bin/sh", "-c", "printf 'APP_NAME=%s\n' \"$$APP_NAME\""]
~~~

Trong file Compose, `$$APP_NAME` làm Compose để lại một dấu `$` cho container thay vì nội suy nó trước. Shell thực thi `/bin/sh -c` mới thấy `$APP_NAME` và chuyển thành `compose-runtime`.

Nếu bỏ dấu dollar thứ hai:

~~~yaml
command: ["/bin/sh", "-c", "printf '%s\n' \"$APP_NAME\""]
~~~

Compose có thể nội suy `$APP_NAME` ngay **trên máy chạy Compose**. Nếu biến đó không được đặt ở phạm vi nội suy, kết quả có thể là chuỗi rỗng kèm cảnh báo, dù service đã khai báo `environment.APP_NAME`. Cách này không thể hiện đúng ý định “đọc biến khi container chạy”.

### Ví dụ yêu cầu nội suy tại thời điểm Compose đọc file

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

`${WEB_PORT:-8080}` là cú pháp **Compose**, dùng biến `WEB_PORT` nếu có hoặc mặc định 8080; không cần shell trong container. Phần này phù hợp để cấu hình port, image tag hoặc giá trị khai báo được quyết định trước khi khởi tạo service.

**Nhớ nhanh:**

| Ý định | Cách dùng đúng |
|---|---|
| Chọn cổng host từ `.env` khi dựng stack | `${WEB_PORT:-8080}` |
| Shell trong container đọc `APP_NAME` từ `environment` | `"$$APP_NAME"` trong script `sh -c` |
| Không cần biến, chỉ muốn truyền ký tự `$APP_NAME` cho ứng dụng | Dùng ký tự escape `$$` của Compose, không gọi shell để khai triển |
| Ứng dụng tự đọc `APP_NAME` qua API môi trường | Truyền `environment.APP_NAME`; lệnh chạy trực tiếp vẫn đọc được biến nếu chính ứng dụng hỗ trợ |

Chỉ sử dụng shell khi thật sự cần. Dùng shell để nối trực tiếp dữ liệu đầu vào không đáng tin cậy vào chuỗi script có thể làm phát sinh lỗi chèn lệnh. Ưu tiên truyền tham số thành các phần tử list riêng biệt, hoặc đọc dữ liệu qua biến môi trường trong ứng dụng thay vì tạo chuỗi lệnh động.

## 5. Thực hành một `compose.yaml` với cả hai kiểu lệnh

Ví dụ sau đủ nhỏ để chạy trên máy phát triển nhưng có các tình huống thường gặp của ứng dụng nhiều container: một web server chạy dài hạn, một lệnh trực tiếp và một lệnh cần shell. Đặt nội dung vào file `compose.yaml`:

~~~yaml
name: command-form-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  direct:
    image: alpine:3.20
    profiles: ["examples"]
    command: ["echo", "hello-from-direct-list"]

  scalar:
    image: alpine:3.20
    profiles: ["examples"]
    command: echo hello-from-simple-scalar

  shell:
    image: alpine:3.20
    profiles: ["examples"]
    environment:
      APP_NAME: "compose-shell"
    command:
      - /bin/sh
      - -c
      - |
        set -eu
        printf 'APP_NAME=%s\n' "$$APP_NAME"
        printf '%s\n' api db | grep db > /tmp/selected-service.txt
        cat /tmp/selected-service.txt
~~~

### Tại sao dùng `profiles` cho các service ví dụ?

`direct`, `scalar` và `shell` là **tác vụ ngắn**: in kết quả rồi thoát. Nếu khởi động tất cả bằng `up -d`, những service đó có thể chuyển sang `Exited (0)` rất nhanh; đó là hành vi đúng của tác vụ, không phải lỗi.

Đưa chúng vào profile `examples` giúp `docker compose up -d` mặc định chỉ chạy web lâu dài. Khi gọi trực tiếp `docker compose run --rm direct` (hoặc tên tác vụ khác), Compose có thể chạy service được chỉ định dù service thuộc profile chưa bật.

### 5.1. Kiểm tra mô hình trước

~~~bash
docker compose config
docker compose config -q
~~~

Trong kết quả, hãy quan sát:

- `web.command` có các đối số riêng của lệnh Python.
- `direct.command` là list có hai phần tử.
- `shell.command` là list ba phần tử, phần tử cuối là script nhiều dòng để shell xử lý.
- `web.healthcheck.test` bắt đầu bằng `CMD`, nghĩa là chạy lệnh kiểm tra trực tiếp, không cần shell.
- Port host của `web` được giải quyết từ `WEB_PORT` hoặc giá trị mặc định 8080.

`docker compose config -q` trả về mã thoát 0 nếu Compose chấp nhận mô hình cấu hình. Nó chưa chứng minh image có thể kéo về, port có rảnh hay service hoạt động đúng. Để xem đối số command trong JSON, nếu máy có `jq`:

~~~bash
docker compose config --format json | jq '.services.shell.command'
~~~

Nếu có giá trị nhạy cảm trong `environment`, cần cân nhắc trước khi đưa toàn bộ output của `config` lên issue hoặc log CI.

### 5.2. Chạy từng tác vụ

~~~bash
docker compose run --rm direct
docker compose run --rm scalar
docker compose run --rm shell
~~~

Kết quả kỳ vọng theo thứ tự:

~~~text
hello-from-direct-list
~~~

~~~text
hello-from-simple-scalar
~~~

~~~text
APP_NAME=compose-shell
db
~~~

Ở service `shell`, dòng `printf ... | grep db > /tmp/selected-service.txt` đi qua shell nên thực sự tạo pipe và redirect. File `/tmp/selected-service.txt` thuộc filesystem tạm của container tác vụ; với `run --rm`, container bị xóa khi lệnh kết thúc và file sẽ không được giữ lại. Nếu kết quả cần lưu bền vững, hãy mount volume/bind mount phù hợp hoặc ghi qua kho lưu trữ bên ngoài.

### 5.3. Chạy service web dài hạn

~~~bash
docker compose up -d web
docker compose ps
docker compose logs --tail=30 web
curl -i http://127.0.0.1:8080/
~~~

HTTP server Python phục vụ nội dung từ `/srv` trong container. Với thư mục trống, trang liệt kê thư mục vẫn có thể trả HTTP `200 OK`; mục đích là xác nhận server thực sự chạy và cổng host đã được publish. Trên Windows PowerShell, có thể dùng `curl.exe -i http://127.0.0.1:8080/`.

`web` có thể ở trạng thái `starting` trong vài chu kỳ healthcheck đầu tiên trước khi hiển thị `healthy`. Hãy đọc `docker compose ps` và log để đánh giá; kết quả `up -d` thành công không bảo đảm ngay lập tức endpoint HTTP đã sẵn sàng.

Nếu đã đặt `WEB_PORT=8081` trong shell hoặc `.env` trước khi chạy, hãy dùng `http://127.0.0.1:8081/` thay cho URL mẫu. Không cần thay lệnh Python chạy trong container, vì cổng bên trong vẫn là 8000.

### 5.4. Kết thúc thực hành

~~~bash
docker compose down
~~~

Lệnh này dừng và loại bỏ container/network của project. Bài mẫu không khai báo named volume; nếu mở rộng sang database có volume, `docker compose down` mặc định không xóa named volume, còn `down -v` có thể xóa dữ liệu của volume đó.

## 6. `command`, `entrypoint` và tiến trình chính

Image Docker có thể định nghĩa sẵn `ENTRYPOINT` và `CMD`. Compose cung cấp hai trường liên quan:

- `command` ghi đè **CMD mặc định** của image; nó không tự xóa ENTRYPOINT đã có.
- `entrypoint` ghi đè **ENTRYPOINT mặc định** của image. Khi bạn đặt `entrypoint` khác `null`, Compose không dùng lệnh `CMD` mặc định của image như trước; hãy khai báo các đối số cần thiết.
- Nếu không khai báo `command` (hoặc đặt `command: null`), Compose dùng lệnh mặc định của image khi phù hợp. `command: []` hoặc `command: ''` có ý nghĩa đặt command rỗng, khác với kế thừa giá trị mặc định.

Có thể hình dung khi chạy container:

~~~text
ENTRYPOINT (nếu có) + COMMAND (các đối số hoặc lệnh do Compose đặt)
                            |
                            v
                 tiến trình chính của container
~~~

Ví dụ xác định hẳn chương trình Python trong `entrypoint`:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    entrypoint: ["python"]
    command: ["-m", "http.server", "8000"]
~~~

Docker thực thi Python với các đối số `-m http.server 8000`. Khi review image có sẵn ENTRYPOINT, cần biết `command` có thể được truyền như **đối số cho ENTRYPOINT** của image; không nên mặc định mọi image đều chạy phần tử đầu của `command` như một executable hoàn toàn độc lập.

### Tín hiệu dừng và vai trò của `exec`

Trong container, tiến trình chính thường có PID 1. Docker gửi tín hiệu dừng (thường SIGTERM, sau đó có thể buộc dừng) tới tiến trình này khi chạy `docker compose stop` hoặc `down`.

Nếu service chạy trực tiếp:

~~~yaml
command: ["python", "-m", "http.server", "8000"]
~~~

Python là tiến trình chính và nhận tín hiệu của Docker. Nếu chạy qua shell:

~~~yaml
command: ["/bin/sh", "-c", "python -m http.server 8000"]
~~~

shell có thể giữ vai trò tiến trình chính và khởi tạo Python như tiến trình con; việc chuyển tiếp tín hiệu và xử lý tiến trình con phụ thuộc vào shell/script. Khi shell chỉ chuẩn bị môi trường rồi khởi động một chương trình dài hạn, nên chuyển quyền cho chương trình đó bằng `exec`:

~~~yaml
command: ["/bin/sh", "-c", "echo 'starting web'; exec python -m http.server 8000"]
~~~

`exec` thay thế tiến trình shell bằng Python nên Python nhận vai trò tiến trình chính, dễ dừng và quan sát hơn. Đối với lệnh một lần, shell có thể cần tự thực thi nhiều bước rồi trả về exit code phù hợp; không bắt buộc dùng `exec` cho mọi script.

### Mã thoát và ý nghĩa với kiểm thử tích hợp

Tác vụ `direct` hoặc `shell` ở phần 5 chạy xong và thoát với mã 0 khi thành công. Đó là trạng thái bình thường của job ngắn. Nếu một script cần chạy nhiều bước, nên để lỗi lan ra thay vì vô tình kết thúc bằng lệnh in log luôn thành công. Ví dụ:

~~~yaml
command:
  - /bin/sh
  - -c
  - |
    set -eu
    ./validate-config.sh
    exec ./start-service.sh
~~~

**Ví dụ minh họa:** Hai file `validate-config.sh` và `start-service.sh` phải thực sự có trong image và có quyền chạy. `set -e` thường khiến shell dừng khi một lệnh thất bại và `set -u` báo lỗi với biến chưa được khai báo, nhưng vẫn có những ngoại lệ cú pháp shell; nếu cần xử lý lỗi tinh vi, hãy viết script được kiểm thử riêng. Không nên sao chép câu lệnh này vào image không chứa hai script đó.

## 7. Phân biệt `command` của service với `healthcheck.test`

Healthcheck cũng chứa “lệnh”, nhưng nó không phải là lệnh chính khởi động ứng dụng.

~~~yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')"]
      interval: 10s
      timeout: 5s
      retries: 3
~~~

Trong `healthcheck.test`:

- `["CMD", "python", "-c", "..."]` thực thi chương trình kiểm tra **trực tiếp**.
- `["CMD-SHELL", "lệnh có && hoặc | hoặc >"]` thực thi chuỗi kiểm tra thông qua shell mặc định của container.
- Viết `test` dưới dạng một **chuỗi** (không phải list) cũng có ngữ nghĩa tương đương `CMD-SHELL` trong Compose healthcheck.
- `["NONE"]` dùng để vô hiệu hóa healthcheck do image khai báo (hoặc có thể dùng thuộc tính `disable: true` theo cấu trúc được Compose hỗ trợ).

Ví dụ chuyển healthcheck từ lệnh trực tiếp sang shell:

~~~yaml
healthcheck:
  test:
    - CMD-SHELL
    - >-
      python -c 'import urllib.request;
      urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3)'
      > /dev/null 2>&1
  interval: 10s
  timeout: 5s
  retries: 3
~~~

Ở đây `CMD-SHELL` là thứ làm cho phép chuyển hướng `> /dev/null 2>&1` có hiệu lực. Chuỗi Python đã được đặt trong dấu nháy để shell nhận nó như một đối số của `-c`. Nếu không cần chuyển hướng hoặc toán tử shell, dùng `CMD` thường dễ đọc và giảm một tầng diễn giải.

**Không lẫn hai quy tắc:** `services.web.command` dạng chuỗi **không tự gọi shell**, còn `healthcheck.test` dạng chuỗi **tương đương CMD-SHELL**. Hai trường có hợp đồng khác nhau.

Healthcheck nên kiểm tra tín hiệu thực sự thể hiện readiness của service, không chỉ kiểm tra tiến trình có tồn tại. Nếu database chưa sẵn sàng xử lý truy vấn, `depends_on: condition: service_healthy` chỉ phát huy tác dụng khi dependency có healthcheck phù hợp. Healthcheck cũng không thay thế retry trong ứng dụng khi kết nối bị mất sau khởi động.

## 8. Các lỗi thường gặp khi chọn kiểu lệnh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Container in ra `&& sleep 10` rồi thoát | Dùng `command: echo ready && sleep 10` nhưng không có shell phân tích `&&` | Chạy `/bin/sh -c` với chuỗi script, hoặc bỏ phép nối lệnh nếu không cần. |
| Log chỉ in chữ `$APP_NAME` | Dạng list truyền chuỗi biến như đối số; chương trình không mở rộng nó | Dùng biến trực tiếp qua API môi trường của ứng dụng, hoặc shell với `"$$APP_NAME"` trong Compose. |
| Biến thành rỗng dù có `environment.APP_NAME` | Compose đã nội suy `$APP_NAME` **trước** khi container nhận biến | Dùng `$$APP_NAME` nếu muốn shell runtime khai triển; kiểm tra `docker compose config`. |
| `exec: "...": executable file not found` | Tên executable sai, thiếu package hoặc cố chạy một chuỗi chứa nhiều từ như một executable | Dùng list đối số đúng; xác nhận executable tồn tại trong image; chỉ dùng shell nếu cần. |
| `/bin/sh: bash: not found` hoặc script lỗi `[[: not found` | Image không có Bash hoặc script dùng cú pháp chỉ Bash hỗ trợ | Dùng cú pháp POSIX `sh` hoặc cài/chọn image có Bash khi thật sự cần. |
| Container dừng chậm, cuối cùng bị buộc kill | Shell/script giữ vai trò PID 1 nhưng không chuyển tiếp tín hiệu hoặc không thay thế bằng tiến trình chính | Dùng dạng lệnh trực tiếp; nếu shell phải khởi tạo rồi chạy server, cân nhắc `exec` ở bước cuối. |
| Lệnh tạo file trong container nhưng chạy lại không thấy | Ghi vào filesystem tạm của container, sau đó xóa container với `run --rm` | Dùng named volume/bind mount cho dữ liệu cần lưu bền vững. |
| `docker compose config` hợp lệ nhưng service `Exited (1)` | Mô hình YAML hợp lệ nhưng lệnh runtime lỗi hoặc ứng dụng trả exit code khác 0 | Xem `docker compose ps -a`, `docker compose logs SERVICE` và kiểm tra lệnh trực tiếp trong image. |
| Pipeline báo thành công dù bước đầu lỗi | Shell không được cấu hình xử lý lỗi; exit code cuối có thể che giấu lỗi trước | Kiểm tra exit code từng bước, dùng `set -e` cẩn trọng hoặc script kiểm thử rõ ràng; với pipeline phức tạp cân nhắc shell hỗ trợ `pipefail` nếu đã cài. |

### Cách điều tra có hệ thống

Khi sửa trường `command` của một service, nên đi theo thứ tự:

~~~bash
docker compose config
docker compose up -d web
docker compose ps -a
docker compose logs --tail=100 web
~~~

Trong ví dụ, `web` là service chạy dài hạn; với các job thuộc profile `examples`, dùng `docker compose run --rm direct` hoặc `docker compose run --rm shell` như phần 5. Đừng chờ job ngắn luôn ở trạng thái `Up`.

Khi cần xem process hoặc biến trong container **đang chạy**, có thể sử dụng:

~~~bash
docker compose exec web ps
docker compose exec web python -c "import os; print(os.getenv('WEB_PORT', '<unset>'))"
~~~

Lệnh `ps` phụ thuộc image có tiện ích `ps` hay không; một số image tối giản không có. Ví dụ `WEB_PORT` minh họa sự khác biệt giữa biến nội suy cổng host và biến **được truyền vào môi trường container**: nếu chỉ có `WEB_PORT` trong `.env` để nội suy `ports`, Python trong container thường in `<unset>` vì biến đó chưa được cấp qua `environment` hoặc `env_file`.

## 9. Chọn kiểu lệnh cho từng service của stack nhiều container

| Service/tác vụ | Cách khai báo ưu tiên | Lý do |
|---|---|---|
| API Node.js hoặc Python chạy liên tục | `command: ["node", "server.js"]` hoặc list Python tương đương | Chạy trực tiếp một chương trình, giữ đối số và signal rõ ràng. |
| Worker đọc queue | `command: ["python", "worker.py", "--queue", "default"]` | Một chương trình chính; không cần shell nếu worker tự quản lý kết nối/retry. |
| Chạy migration rồi start server | Shell script đã được đóng gói trong image, gọi bằng `["/bin/sh", "-c", "... && exec ..."]` | Có phụ thuộc thứ tự và điều kiện mã thoát; cần xử lý lỗi và signal. |
| Tác vụ kết xuất báo cáo ra file | Shell khi cần pipe/redirect; volume khi cần giữ file | Toán tử `|`/`>` thuộc shell; file cần lưu ra ngoài container tạm. |
| Database từ image chính thức | Thường giữ `command`/`entrypoint` của image trừ khi có lý do cụ thể | Image đã có entrypoint xử lý khởi tạo và cấu hình. |
| Healthcheck của API/DB | `test: ["CMD", ...]` nếu công cụ chạy trực tiếp; `["CMD-SHELL", ...]` nếu cần toán tử shell | Healthcheck có ngữ nghĩa riêng; phải đo được readiness. |

Với database và secret, đặc biệt tránh viết password trực tiếp vào chuỗi `sh -c` rồi để nó xuất hiện trong cấu hình, lịch sử shell hoặc log. Dùng Compose `secrets` để gắn file và cơ chế `*_FILE` nếu image hỗ trợ; khi cần script, chỉ đọc dữ liệu bí mật theo đường dẫn được cấp quyền và không bật debug in lệnh chứa secret.

Khi nhiều service cần phối hợp, `depends_on` và `healthcheck` giúp điều phối khởi tạo, còn chính ứng dụng vẫn cần timeout và retry. Kiểu viết `command` quyết định **cách tiến trình khởi chạy**, không tự giải quyết mạng, dữ liệu bền vững hay khả năng phục hồi khi dependency mất kết nối.

## 10. Bài tập tự thực hành

**Bài 1 — Đoán kết quả.** Với mỗi lệnh dưới đây, cho biết shell có xử lý `&&` hay không, và container sẽ chạy chương trình nào:

~~~yaml
# A
command: ["echo", "one && echo two"]

# B
command: echo one && echo two

# C
command: ["/bin/sh", "-c", "echo one && echo two"]
~~~

Kỳ vọng: A in nguyên chuỗi chứa `&&`; B không ngầm tạo shell nên cũng không thực thi chuỗi lệnh như trong C; C thực sự in `one` rồi `two` theo điều kiện thành công.

**Bài 2 — Biến nội suy hay biến runtime?** Với service:

~~~yaml
environment:
  GREETING: "Xin chào"
command: ["/bin/sh", "-c", "printf '%s\n' \"$$GREETING\""]
~~~

Hãy giải thích hai ký tự `$$` trong YAML trở thành gì trước lúc container chạy và vì sao kết quả được in từ biến `GREETING` của container. Sau đó thử bỏ một dấu `$` và chạy `docker compose config` để quan sát sự khác nhau.

**Bài 3 — Viết lại cho rõ đối số.** Chuyển các lệnh sau sang list form, bảo đảm mỗi đối số tương ứng với một phần tử:

~~~text
python -m http.server 8000
node server.js --port 3000
~~~

**Bài 4 — Khi nào cần shell?** Hãy viết khai báo service dùng Alpine để thực hiện lần lượt: in dòng `begin`, tạo file `/tmp/status.txt` có nội dung `ok`, rồi đọc file. Sử dụng `/bin/sh -c` và YAML block scalar. Sau đó tự hỏi file có tồn tại sau khi `docker compose run --rm` kết thúc không; nếu cần giữ file qua các lần chạy, nên bổ sung gì?

**Bài 5 — Kiểm tra dừng service.** Trong lab, so sánh `command: ["python", "-m", "http.server", "8000"]` và `command: ["/bin/sh", "-c", "exec python -m http.server 8000"]`. Dùng `docker compose ps`, `logs` và `stop` để quan sát. Giải thích vai trò của `exec` thay vì chỉ kết luận hai lệnh “giống hệt nhau”.

### Câu hỏi ôn tập

1. Tại sao chuỗi `command: echo hello && sleep 5` trong Compose không tương đương với shell form `CMD echo hello && sleep 5` của Dockerfile?
2. Khi truyền một tham số chứa dấu cách cho chương trình, vì sao list form dễ kiểm tra hơn?
3. Dấu `$$` trong Compose giải quyết vấn đề gì khi shell bên trong container cần đọc biến môi trường?
4. Vì sao `healthcheck.test` dạng chuỗi lại có ngữ nghĩa shell khác với `services.web.command` dạng chuỗi?
5. Khi nào nên dùng `exec` trong một script khởi động service lâu dài?
6. `docker compose config -q` có thể phát hiện được những lỗi nào, và muốn biết command có thực sự chạy thành công phải dùng thêm lệnh gì?

**Ghi nhớ:** `command` dạng danh sách mô tả rõ chương trình và từng đối số. Một chuỗi `command` đơn giản không mặc nhiên có shell; khi cần `&&`, pipe, redirect, vòng lặp hoặc khai triển biến tại runtime, hãy gọi `/bin/sh -c` tường minh. Đồng thời phân biệt `$` mà Compose nội suy trước khi chạy với `$$` dùng để truyền ký tự dollar cho shell trong container, và ưu tiên `exec` khi shell kết thúc giai đoạn chuẩn bị rồi khởi chạy tiến trình chính.

