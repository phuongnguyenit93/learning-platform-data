# Khác biệt xử lý đường dẫn không tồn tại giữa --mount và -v

Giả sử một ứng dụng Docker đọc cấu hình từ thư mục `/srv/api/config` trên máy host. Người vận hành gõ nhầm `/srv/api/confg`, rồi dùng `-v` gắn vào container. Container có thể vẫn được tạo vì Docker **tự tạo một thư mục host rỗng** tại đường dẫn bị gõ sai. Ứng dụng sau đó báo thiếu cấu hình, tự tạo database mới hoặc ghi dữ liệu vào nơi không mong muốn.

Nếu thay bằng cú pháp **`--mount type=bind`** thông thường, Docker **báo lỗi khi đường dẫn nguồn bind không tồn tại**. Đây là khác biệt rất đáng quan tâm: một cách có thể che giấu typo bằng việc tạo thư mục; cách còn lại giúp phát hiện lỗi sớm.

Bài thuộc chương **Bind mount và tmpfs** của module Docker, gắn với kiến trúc Docker Engine, container, volume, Dockerfile, BuildKit, Compose và vận hành. Trọng tâm là phân biệt chính xác **bind source ở host** với **mount target trong container**, hiểu vì sao `--mount` và `-v` có hành vi khác nhau đối với path thiếu, thực hành được trên Engine Linux, tránh mất dấu dữ liệu khi triển khai và nhận biết các ngoại lệ dành cho named volume hoặc tmpfs.

## 1. Quy tắc cốt lõi: phải xác định loại mount

Với Docker CLI và cách dùng mặc định khi chạy Linux containers:

| Lệnh / cú pháp | Khi nguồn chưa tồn tại | Kết quả điển hình |
|---|---|---|
| `--mount type=bind,source=/host/missing,target=/app/data` | Đường dẫn **host bind** thiếu | **Báo lỗi**; không tự tạo directory nguồn |
| `-v /host/missing:/app/data` | Đường dẫn **host bind** thiếu | **Tự tạo directory** nguồn trên host, rồi thử gắn vào container |
| `-v /host/missing:/app/data:ro` | Đường dẫn **host bind** thiếu | Vẫn có thể **tạo directory nguồn**; `ro` chỉ áp dụng cho mount |
| `--mount type=volume,source=my-data,target=/data` | **Tên Docker volume** chưa có | Docker thường **tự tạo named volume** |
| `-v my-data:/data` | **Tên Docker volume** chưa có | Docker thường **tự tạo named volume** |
| `-v /data` | Chỉ có target, không có source đặt tên | Docker tạo một **anonymous volume** |
| `--mount type=tmpfs,target=/scratch` | Không yêu cầu host source | Docker tạo **tmpfs tạm** tại target, không dùng quy tắc bind source |

Do đó:

- **Đúng:** `--mount type=bind` mặc định từ chối host path không tồn tại.
- **Đúng:** `-v` với source là đường dẫn bind host có thể tự tạo **thư mục**, không phải một file trống.
- **Sai:** “Mọi `--mount` đều báo lỗi khi source không tồn tại.” `type=volume` có hành vi tạo volume riêng.
- **Sai:** “Mọi `-v` đều tạo thư mục host.” `-v my-data:/data` tạo Docker volume, còn `-v /data` tạo anonymous volume.
- **Sai:** “Thêm `:ro` chắc chắn không làm thay đổi host.” `:ro` không bảo đảm Docker tránh tạo source host trước khi mount.

Những kết luận này xét **hành vi mặc định, không sử dụng các tùy chọn đặc biệt để chủ động tạo bind source**. Cách hỗ trợ tùy chọn có thể khác nhau theo Docker Engine, Docker CLI và Docker Compose; cần kiểm tra phiên bản thực tế trước khi dựa vào hành vi mở rộng.

## 2. Source và target: hai đường dẫn, hai vai trò

Một bind mount có hai đầu:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/config,target=/etc/api,readonly \
  alpine:3.21 ls -la /etc/api
~~~

- **`source=/srv/api/config`** là đường dẫn bên **filesystem mà Docker Engine nhìn thấy**. Trên Linux Docker Engine trực tiếp, thường là filesystem host. Trên Docker Desktop, có thể qua cơ chế ánh xạ host vào Linux VM/WSL. Với remote context, nó thuộc **remote Engine host**, không tự động thuộc laptop gọi Docker CLI.
- **`target=/etc/api`** là nơi mount xuất hiện **bên trong container**. Docker có thể chuẩn bị mount point theo loại file/directory, nhưng yêu cầu về source host vẫn độc lập.

~~~mermaid
flowchart TD
    CLI["docker run từ Docker CLI"] --> ENG["Docker Engine<br/>host hoặc VM/remote"]
    SRC["Host source<br/>/srv/api/config"] --> ENG
    ENG --> CHECK{"Source của bind mount<br/>có tồn tại?"}
    CHECK -->|"Có"| BIND["Gắn vào container<br/>target=/etc/api"]
    CHECK -->|"Không, --mount type=bind"| ERR["Lỗi sớm:<br/>bind source path does not exist"]
    CHECK -->|"Không, -v bind"| MKDIR["Tạo directory ở source host"]
    MKDIR --> BIND
~~~

**Thiếu source** khác **thiếu target**. Nếu target chưa có trong image, Docker có thể tạo mount point khi cấu hình hợp lệ. Nếu source là file nhưng target là thư mục đã tồn tại, hoặc ngược lại, có thể gặp lỗi kiểu `not a directory`. Không suy từ việc target được tạo rằng source host sẽ được tạo bằng `--mount`.

### 2.1. Mount có thể che dữ liệu trong image

Ví dụ Dockerfile đã đưa file `/etc/api/default.yml` vào image. Khi bạn gắn một thư mục host rỗng tại `/etc/api`, tiến trình container thấy **nội dung của mount**, khiến `default.yml` từ image bị che ở vị trí đó.

Đó là lý do một lỗi gõ path có thể chuyển thành lỗi “ứng dụng không đọc được file dù Dockerfile đã COPY”. Trước khi rebuild image, phải xem **container thực sự được mount những gì**.

### 2.2. Dockerfile không tạo host bind source

Một lệnh `RUN mkdir -p /etc/api` trong Dockerfile tạo **đường dẫn của image**, không tạo `/srv/api/config` trên máy host. Bind mount là cấu hình **lúc tạo container**, không phải thao tác copy thư mục host vào image.

Cũng đừng nhầm với `RUN --mount=type=bind` trong BuildKit: cú pháp mount thuộc quá trình **build** có quy tắc input riêng, không phải đối tượng của bài này. Chúng ta đang xét `docker run --mount` và `docker run -v`.

## 3. Cú pháp `--mount type=bind` và lỗi nguồn thiếu

Dạng tường minh:

~~~text
docker run [DOCKER_OPTIONS] \
  --mount type=bind,source=HOST_PATH,target=CONTAINER_PATH[,readonly] \
  IMAGE [COMMAND] [ARG...]
~~~

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
| `type=bind` | Chỉ rõ nguồn là một host file/directory | `type=bind` |
| `source` hoặc `src` | Đường dẫn host nguồn | `source=/srv/api/config` |
| `target` hoặc `dst` | Mount point trong container | `target=/etc/api` |
| `readonly` hoặc `ro` | Gắn chỉ đọc trong container | `readonly` |
| `bind-propagation` | Điều khiển cách mount lồng nhau lan truyền, dành cho trường hợp nâng cao | Chỉ dùng khi hiểu yêu cầu |

Nếu `/srv/api/config` không tồn tại:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/config,target=/etc/api \
  alpine:3.21 ls -la /etc/api
~~~

Docker thường trả một lỗi gần như:

~~~text
invalid mount config for type "bind": bind source path does not exist: /srv/api/config
~~~

Thông điệp chỉ là ví dụ; câu chữ cụ thể có thể thay đổi theo daemon/phiên bản. Quan trọng nhất là **container không được tạo theo cấu hình mount lỗi** và Docker không âm thầm tạo path nguồn ở hành vi mặc định.

### 3.1. Lợi ích fail-fast

Với các thư mục **phải tồn tại từ trước** như cấu hình ứng dụng, certificate, file dữ liệu được cấp phát hoặc database directory, lỗi sớm là một lớp bảo vệ vận hành:

1. Phát hiện path bị gõ sai trước khi ứng dụng bắt đầu.
2. Tránh tạo directory rỗng ở nơi không mong muốn.
3. Tránh ứng dụng tạo một tập dữ liệu “mới” tại đường dẫn sai.
4. Giúp hệ thống deployment báo lỗi rõ ràng để điều tra.

**Nhưng fail-fast chỉ kiểm tra path không tồn tại.** Nếu path sai đã có sẵn — chẳng hạn nó vừa được `-v` tạo ra hôm qua — `--mount` cũng có thể gắn vào path đó thành công. Vẫn cần kiểm tra **đúng source, đúng loại file và đúng nội dung**.

### 3.2. Read-only không thay đổi yêu cầu tồn tại

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/not-here,target=/etc/api,readonly \
  alpine:3.21 ls -la /etc/api
~~~

Nếu source thiếu, lệnh này vẫn được kỳ vọng **thất bại**, không tự tạo source. `readonly` chỉ giới hạn quyền ghi qua mount sau khi mount được tạo hợp lệ.

## 4. Cú pháp `-v`: vì sao đường dẫn host thiếu thành directory?

Dạng ngắn:

~~~text
docker run -v SOURCE:TARGET[:OPTIONS] IMAGE
~~~

Khi `SOURCE` là **đường dẫn tuyệt đối trên host Linux**:

~~~bash
docker run --rm -v /srv/api/confg:/etc/api alpine:3.21 ls -la /etc/api
~~~

Nếu `/srv/api/confg` chưa tồn tại, Docker có thể **tạo nó thành một directory** rồi mount vào `/etc/api`. Vì thế lệnh có thể không báo thiếu source, nhưng thư mục target trống và ứng dụng phát hiện không có cấu hình.

### 4.1. Thêm `:ro` vẫn có thể tạo source

~~~bash
docker run --rm \
  -v /srv/api/confg:/etc/api:ro \
  alpine:3.21 ls -la /etc/api
~~~

Dù mount được đánh dấu chỉ đọc, bước **tạo directory host source** vẫn có thể xảy ra trước khi Docker gắn mount. `:ro` ngăn ghi qua mount trong container, không phải chế độ “không tạo đường dẫn host”.

### 4.2. Nếu nguồn định là file nhưng bị gõ sai

Giả sử đúng là file `/srv/api/config.yml` nhưng bạn dùng:

~~~bash
docker run --rm \
  -v /srv/api/confg.yml:/etc/api/config.yml:ro \
  alpine:3.21 cat /etc/api/config.yml
~~~

Docker có thể tạo `/srv/api/confg.yml` thành **directory**, mặc dù tên kết thúc bằng `.yml`. Kết quả tiếp theo tùy trạng thái target:

- Có thể thất bại vì cố mount một directory lên file có sẵn trong image.
- Có thể tạo mount point directory rồi lệnh `cat` báo `Is a directory`.
- Có thể khiến ứng dụng báo cấu hình không đọc được.

Nếu lệnh lỗi, **directory nguồn bị tạo nhầm có thể vẫn còn trên host**. Đuôi `.yml` không biến directory thành file. Luôn xác minh nguồn là regular file nếu ứng dụng yêu cầu file.

### 4.3. Vì sao không nên sử dụng path tương đối một cách mơ hồ?

Với `docker run -v`, nên dùng **đường dẫn host tuyệt đối** khi muốn bind. Chuỗi:

~~~bash
docker run --rm -v data:/app/data alpine:3.21 ls /app/data
~~~

thường được hiểu là **named volume `data`**, không phải thư mục tương đối `./data` trên host. Tùy môi trường và cú pháp, path tương đối có thể bị từ chối hoặc được xử lý khác kỳ vọng. Không sao chép quy tắc xử lý `./data` của Compose sang Docker CLI mà không kiểm tra.

## 5. Lab A — Chứng minh hai hành vi trên cùng source thiếu

Lab này dùng duy nhất một thư mục tạm do người học tạo và image Alpine. Không sử dụng dữ liệu production, không thay đổi daemon config và không cần Docker socket mount.

**Yêu cầu:** Docker Engine chạy Linux containers, shell Bash/macOS/WSL có `mktemp`, image `alpine:3.21` có sẵn hoặc có thể pull. Nếu dùng Windows PowerShell trực tiếp, xem mục 7.

### 5.1. Chuẩn bị source đúng và source cố ý thiếu

~~~bash
LAB_ROOT="$(mktemp -d)"
EXISTING="$LAB_ROOT/existing"
MISSING="$LAB_ROOT/missing-by-typo"

mkdir -p "$EXISTING"
printf 'setting=expected\n' > "$EXISTING/app.conf"

printf 'Lab path: %s\n' "$LAB_ROOT"
test -f "$EXISTING/app.conf"
test ! -e "$MISSING"
~~~

Các biến này chỉ tồn tại trong phiên shell đang chạy. Ghi nhận đường dẫn hiển thị để tránh thao tác nhầm nơi khi dọn.

### 5.2. Khi source có thật, hai cú pháp đều đọc được

~~~bash
docker run --rm \
  --mount "type=bind,source=$EXISTING,target=/config,readonly" \
  alpine:3.21 cat /config/app.conf

docker run --rm \
  -v "$EXISTING:/config:ro" \
  alpine:3.21 cat /config/app.conf
~~~

Kết quả dự kiến từ mỗi lệnh:

~~~text
setting=expected
~~~

### 5.3. Khi source thiếu, `--mount` thất bại

~~~bash
test ! -e "$MISSING"

docker run --rm \
  --mount "type=bind,source=$MISSING,target=/config" \
  alpine:3.21 ls -la /config

printf 'Exit code from previous docker run: %s\n' "$?"
test ! -e "$MISSING" && echo "host-source-still-missing"
~~~

**Lệnh `docker run` được kỳ vọng trả exit code khác 0** và thông báo nguồn bind không tồn tại. Trên shell bật `set -e`, lệnh thất bại có thể làm script dừng; hãy chạy trong phiên tương tác hoặc xử lý exit code theo cách test phù hợp.

Kết quả cuối nên có:

~~~text
host-source-still-missing
~~~

Điều đó cho thấy `--mount type=bind` chưa tạo source.

### 5.4. Khi source thiếu, `-v` tạo directory và file bên trong

~~~bash
test ! -e "$MISSING"

docker run --rm \
  -v "$MISSING:/config" \
  alpine:3.21 \
  sh -c 'echo written-via-v > /config/result.txt'

test -d "$MISSING" && echo "new-host-directory-created"
cat "$MISSING/result.txt"
~~~

Kết quả dự kiến:

~~~text
new-host-directory-created
written-via-v
~~~

Giải thích: `-v` đã tạo source host directory, rồi container ghi `result.txt` vào mount. Dù container bị xóa bằng `--rm`, file đó vẫn tồn tại **trên filesystem nguồn của host**.

### 5.5. Bây giờ `--mount` lại thành công với source sai ấy

~~~bash
docker run --rm \
  --mount "type=bind,source=$MISSING,target=/config,readonly" \
  alpine:3.21 cat /config/result.txt
~~~

Kết quả là `written-via-v`, vì source **đã tồn tại từ bước `-v` trước**. Đây là giới hạn của việc chỉ kiểm tra `-e`/tồn tại: đường dẫn sai có thể đã trở thành đường dẫn hợp lệ về mặt filesystem.

### 5.6. Dọn dữ liệu lab có kiểm soát

Kiểm tra lại **đúng thư mục tạm** trước khi dọn:

~~~bash
printf 'Review lab directory before deletion: %s\n' "$LAB_ROOT"
ls -la "$LAB_ROOT"
ls -la "$MISSING"
~~~

Sau khi xác nhận không có dữ liệu ngoài lab, xóa các file/thư mục thực hành bằng công cụ quản lý file phù hợp. Không dùng `rm -rf` với biến môi trường chưa được kiểm tra và không dọn bằng `docker system prune`: dữ liệu thực hành này nằm trên **host source**, không phải đối tượng image/volume do Docker tự quản lý.

## 6. Lab B — Nguồn là file cấu hình nhưng Docker tạo directory

Lab này cố ý dùng một tên file sai, để chứng minh `-v` không tạo file trống.

### 6.1. Tạo một file thật và một source bị gõ thiếu chữ

~~~bash
FILE_LAB="$(mktemp -d)"
mkdir -p "$FILE_LAB/config"

printf 'mode=demo\n' > "$FILE_LAB/config/app.conf"

RIGHT_FILE="$FILE_LAB/config/app.conf"
WRONG_FILE="$FILE_LAB/config/ap.conf"

test -f "$RIGHT_FILE"
test ! -e "$WRONG_FILE"
~~~

### 6.2. Thử với `--mount type=bind`

~~~bash
docker run --rm \
  --mount "type=bind,source=$WRONG_FILE,target=/etc/lab.conf,readonly" \
  alpine:3.21 cat /etc/lab.conf
~~~

Lệnh **được kỳ vọng thất bại do bind source thiếu**. Không nên tạo `ap.conf` thành file hay directory.

### 6.3. Thử với `-v`

~~~bash
docker run --rm \
  -v "$WRONG_FILE:/etc/lab.conf:ro" \
  alpine:3.21 cat /etc/lab.conf

test -d "$WRONG_FILE" && echo "mistyped-file-became-directory"
~~~

Bước `docker run` có thể trả lỗi type mismatch hoặc thực thi `cat` rồi báo target là directory. Điểm cần quan sát là **source trên host `ap.conf` đã được tạo thành directory** trong hành vi mặc định.

Nếu gặp thông báo tương tự:

~~~text
Are you trying to mount a directory onto a file (or vice-versa)?
~~~

hãy kiểm tra **loại thực tế của nguồn** thay vì chỉ sửa đường dẫn đích trong container hoặc thêm quyền `:ro`.

### 6.4. Gắn file đúng

~~~bash
docker run --rm \
  --mount "type=bind,source=$RIGHT_FILE,target=/etc/lab.conf,readonly" \
  alpine:3.21 cat /etc/lab.conf
~~~

Kết quả dự kiến:

~~~text
mode=demo
~~~

Trong thực tế, file nguồn có thể là certificate hoặc ứng dụng config chứa secrets. Khi đó **không in nội dung file nhạy cảm** ra log để thử mount. Hãy dùng một marker không nhạy cảm, test quyền đọc và validation thích hợp của ứng dụng.

## 7. PowerShell và Docker Desktop trên Windows

Trong PowerShell, dùng cú pháp riêng để tạo thư mục host và truyền đường dẫn Windows. Ví dụ này dùng **Docker Desktop Linux containers**, không áp dụng nguyên xi cho Windows containers hoặc remote Engine.

### 7.1. Tạo thư mục lab mới

~~~powershell
$lab = Join-Path $PWD.Path "docker-bind-path-lab"
New-Item -ItemType Directory -Path $lab -Force | Out-Null

$existing = Join-Path $lab "existing"
$missing = Join-Path $lab "missing-by-typo"
New-Item -ItemType Directory -Path $existing -Force | Out-Null
Set-Content -LiteralPath (Join-Path $existing "app.conf") -Value "mode=demo" -Encoding ascii

Test-Path -LiteralPath $existing -PathType Container
Test-Path -LiteralPath $missing
~~~

Nếu `$missing` đã tồn tại từ một lần chạy trước, **chọn tên mới** thay vì xóa thư mục có thể chứa dữ liệu.

### 7.2. Thử `--mount` với source thiếu

~~~powershell
docker run --rm --mount "type=bind,source=$missing,target=/config" alpine:3.21 ls -la /config
Test-Path -LiteralPath $missing
~~~

Lệnh Docker được kỳ vọng thất bại; `Test-Path` vẫn là `False` khi Docker Engine/đường dẫn được hỗ trợ như ví dụ.

### 7.3. Thử `-v` với source thiếu

~~~powershell
docker run --rm -v "$($missing):/config" alpine:3.21 sh -c 'echo created-on-host > /config/result.txt'
Test-Path -LiteralPath $missing -PathType Container
Get-Content -LiteralPath (Join-Path $missing "result.txt")
~~~

Cách dùng `$($missing)` giúp PowerShell tách biến khỏi dấu hai chấm trong cú pháp `-v`.

**Giới hạn nền tảng:**

- Docker Desktop có cơ chế chuyển đổi đường dẫn host Windows sang đường dẫn được Linux Engine nhìn thấy. Thư mục không được chia sẻ hoặc permission không phù hợp có thể gây lỗi riêng.
- Chế độ tích hợp WSL 2, mount đường dẫn Linux `/home/...` và thư mục `C:\...` không đồng nhất về hiệu năng và cách cấp quyền.
- Docker context trỏ tới remote Engine **không tự chuyển file local Windows sang remote filesystem**. Khi đó các lệnh lab có thể không phù hợp.
- Không sao chép nguyên phép kiểm tra `test -d` và cú pháp biến môi trường của Bash sang PowerShell.

Trước khi dọn, xem giá trị `$lab` và kiểm tra thư mục. Không dùng `Remove-Item -Recurse -Force` trên path chưa xác nhận.

## 8. Docker context: ai tạo directory trên máy nào?

`docker run` hoạt động với **Docker Engine trong context hiện tại**:

~~~bash
docker context show
docker context ls
docker info --format '{{.Name}}'
~~~

Với remote context tên giả định `remote-host`:

~~~bash
docker --context remote-host run --rm \
  --mount type=bind,source=/srv/api/config,target=/config \
  alpine:3.21 ls /config
~~~

`remote-host` phải được thay bằng context thật. Source `/srv/api/config` được kiểm tra tại **host của remote Docker Engine**, không phải laptop đang gọi CLI.

Nếu dùng:

~~~bash
docker --context remote-host run --rm \
  -v /srv/api/confg:/config \
  alpine:3.21 ls /config
~~~

và đường dẫn sai chưa có ở remote host, Docker có thể tạo directory **trên remote host**. Người vận hành nhìn trong laptop rồi không thấy đường dẫn mới, dẫn đến chẩn đoán sai.

### 8.1. Bind mount không phải cơ chế upload file

Khác với việc gửi build context trong `docker build`, bind mount không tự sao chép source file từ Docker CLI machine đến Docker daemon machine. Source phải có trên filesystem mà Engine có thể tiếp cận.

Để chạy image trên nhiều node và sử dụng cùng dữ liệu, cần storage được chia sẻ theo kiến trúc, volume driver tương thích, backup/migration hoặc dịch vụ dữ liệu riêng. Bind mount một host path bất kỳ không tạo ra shared storage giữa các node.

## 9. Named volume: ngoại lệ quan trọng đối với `--mount`

Ví dụ:

~~~bash
docker run --rm \
  --mount type=volume,source=bind-path-lesson-data,target=/data \
  alpine:3.21 \
  sh -c 'echo persisted > /data/file.txt'

docker run --rm \
  -v bind-path-lesson-data:/data \
  alpine:3.21 cat /data/file.txt
~~~

Đây là **named volume**, không phải bind source. Khi tên `bind-path-lesson-data` chưa tồn tại, Docker thường **tự tạo volume**, bất kể bạn dùng `--mount type=volume` hay `-v name:target`.

Vì vậy, tên volume bị gõ sai có thể tạo **volume mới rỗng** với **cả hai cú pháp**. Không nên dùng quy tắc fail-fast của bind source để tin rằng `--mount type=volume` sẽ ngăn typo volume name.

### 9.1. Làm sao bảo đảm volume bắt buộc phải tồn tại?

Kiểm tra trước:

~~~bash
docker volume ls
docker volume inspect bind-path-lesson-data
~~~

Trong Docker Compose, nếu volume được quản lý riêng với dự án và bắt buộc phải có, có thể khai báo **external volume**, để Compose báo lỗi khi không tìm được:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["ls", "-la", "/data"]
    volumes:
      - app_data:/data

volumes:
  app_data:
    external: true
    name: organization-existing-data
~~~

Tên `organization-existing-data` chỉ là ví dụ, phải được cấp phát trước bởi quản trị viên. Nó không tự cung cấp dữ liệu giữa các Engine độc lập nếu đang dùng local volume driver.

### 9.2. Anonymous volume lại là kiểu khác

~~~bash
docker run --rm -v /data alpine:3.21 ls -la /data
~~~

Ở đây `/data` là **target** và Docker tạo anonymous volume. Nó không phải bind mount host directory `/data`. Anonymous volume có thể khó gắn lại nếu không ghi nhận tên, và có quy tắc xóa riêng.

### 9.3. Dọn volume đúng tên

Sau khi xác nhận chỉ lab sử dụng volume trên:

~~~bash
docker volume rm bind-path-lesson-data
~~~

Đừng chạy lệnh xóa trước khi kiểm tra volume có dữ liệu cần giữ hay không. Volume bền vững **không đồng nghĩa có backup**; cần quy trình backup/khôi phục nếu sử dụng cho dữ liệu thật.

## 10. Tmpfs: không tồn tại khái niệm host bind source

Đối với tmpfs mount trên Linux:

~~~bash
docker run --rm \
  --mount type=tmpfs,target=/scratch,tmpfs-size=16m \
  alpine:3.21 \
  sh -c 'echo temporary > /scratch/example.txt; cat /scratch/example.txt'
~~~

Hoặc:

~~~bash
docker run --rm --tmpfs /scratch:rw,size=16m alpine:3.21 \
  sh -c 'echo temporary > /scratch/example.txt'
~~~

Tmpfs có những đặc điểm:

- **Không có source là host path** cần tồn tại trước. Vì vậy sự khác biệt `--mount type=bind` vs `-v host-path:target` **không áp dụng**.
- Dữ liệu tmpfs là dữ liệu **tạm**; không dùng làm nơi lưu database cần tồn tại qua việc dừng và thay container.
- Tmpfs tiêu thụ tài nguyên bộ nhớ và có thể chịu ảnh hưởng của chính sách swap/kernel; không nên tuyên bố rằng nội dung chắc chắn không bao giờ được ghi ra đĩa ở mọi môi trường.
- Tùy chọn `tmpfs-size` giới hạn kích thước mount, không nhất thiết cấp phát sẵn toàn bộ số byte đó.
- `-v` **không phải cú pháp khai báo tmpfs**; dùng `--mount type=tmpfs` hoặc `--tmpfs` trên môi trường hỗ trợ.

Đây là phần mở rộng để người học không suy ra quy tắc kiểm tra host source cho mọi loại mount.

## 11. Docker Compose: cú pháp ngắn và long syntax với `create_host_path`

Compose hỗ trợ short syntax:

~~~yaml
services:
  reader:
    image: alpine:3.21
    command: ["ls", "-la", "/config"]
    volumes:
      - ./config:/config:ro
~~~

Với local Docker Compose, `./config` là đường dẫn tương đối của cấu hình Compose theo quy tắc phân giải path của Compose. Short syntax được giữ để tương thích với cách dùng cũ, nên Compose **có thể tạo thư mục host nguồn nếu nó chưa tồn tại**, tương tự cách dễ gây bất ngờ khi dùng `-v`.

### 11.1. Cấu hình từ chối tự tạo source

Dùng long syntax:

~~~yaml
services:
  reader:
    image: alpine:3.21
    command: ["sh", "-c", "cat /config/app.conf"]
    volumes:
      - type: bind
        source: ./config
        target: /config
        read_only: true
        bind:
          create_host_path: false
~~~

Điểm quan trọng:

- `type: bind`: source là host directory.
- `source: ./config`: đường dẫn host theo quy tắc Compose; không phải tên volume.
- `read_only: true`: hạn chế ghi qua mount.
- **`bind.create_host_path: false`**: yêu cầu Compose **không tự tạo host source khi thiếu**, phù hợp với mong muốn fail-fast khi file/thư mục cấu hình bắt buộc tồn tại.

Trường `bind.create_host_path` là tùy chọn **Compose**, không phải trường `--mount` của Docker CLI để sao chép nguyên xi. Kiểm tra phiên bản Compose hỗ trợ và kết quả cấu hình đã chuẩn hóa trước khi triển khai.

### 11.2. Lab Compose nhỏ

Trong một thư mục lab **mới**, tạo `compose.yaml` như trên, chưa tạo `./config`. Chạy:

~~~bash
docker compose config
docker compose run --rm reader
~~~

Lệnh run được kỳ vọng thất bại vì source chưa có. Sau đó tạo **đúng source**:

~~~bash
mkdir -p config
printf 'setting=ready\n' > config/app.conf

docker compose run --rm reader
~~~

Kết quả dự kiến:

~~~text
setting=ready
~~~

Không dùng một Compose project đang vận hành để thử nghiệm này. Nếu context của Compose trỏ đến backend khác hoặc đường dẫn tương đối không được hỗ trợ, cần kiểm tra chính sách path cho môi trường cụ thể.

### 11.3. Cùng Compose nhưng volume và tmpfs không có quy tắc ấy

Ví dụ phân biệt:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "ls -la /data /scratch /config"]
    volumes:
      - type: volume
        source: app_data
        target: /data
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 16777216
      - type: bind
        source: ./config
        target: /config
        read_only: true
        bind:
          create_host_path: false

volumes:
  app_data:
~~~

- `app_data` là **named volume**, được Compose quản lý và có thể tự tạo.
- `/scratch` là **tmpfs**, không cần host source.
- `./config` là **bind source**, cần tồn tại trước theo cấu hình `create_host_path: false`.

Đừng áp dụng `bind.create_host_path` lên volume hoặc tmpfs: nó dành cho bind mount.

## 12. Quy trình triển khai an toàn khi source phải có sẵn

Dùng `--mount` fail-fast là tốt, nhưng **preflight đúng loại nguồn** còn tốt hơn. Trên Linux host, trong một script triển khai đã được quản lý:

~~~bash
SOURCE_DIR="/srv/api/config"

if [ ! -d "$SOURCE_DIR" ]; then
  printf 'ERROR: required config directory missing: %s\n' "$SOURCE_DIR" >&2
  exit 1
fi

if [ ! -f "$SOURCE_DIR/app.conf" ]; then
  echo "ERROR: required app.conf missing" >&2
  exit 1
fi
~~~

Đây là **đoạn script**, không phải lệnh nên paste trực tiếp vào terminal cá nhân nếu `exit 1` có thể đóng shell. Kiểm tra `-d` cho directory, `-f` cho file. Với dữ liệu quan trọng, còn kiểm tra schema, marker file, quyền truy cập, filesystem mount, expected owner và cấu hình deployment.

Trong PowerShell có thể dùng:

~~~powershell
$sourceDir = "C:\deploy\api\config"
if (-not (Test-Path -LiteralPath $sourceDir -PathType Container)) {
    throw "Required directory not found: $sourceDir"
}
if (-not (Test-Path -LiteralPath (Join-Path $sourceDir "app.conf") -PathType Leaf)) {
    throw "Required file app.conf not found"
}
~~~

**Nếu đã chọn sai Docker context**, kiểm tra source local chưa đủ; phải chạy preflight đúng phía Engine host hoặc dùng cơ chế provisioning của node.

### 12.1. Quyền của path tự tạo có thể gây lỗi tiếp theo

Trên Docker Engine Linux rootful, daemon có thể tạo directory bind source bằng quyền owner khác user đang phát triển. Sau đó container chạy bằng user không phải root có thể gặp `Permission denied` khi ghi.

Đừng giải quyết mọi lỗi bằng `chmod -R 777` hoặc `--privileged`. Hãy:

1. Cấp phát source đúng địa điểm bằng quy trình quản trị.
2. Đặt UID/GID, mode hoặc ACL phù hợp với user bên trong container.
3. Giới hạn phạm vi mount chỉ tới thư mục/file cần thiết.
4. Kiểm tra SELinux/AppArmor hoặc user namespaces nếu hệ thống đang sử dụng.
5. Giữ quyền đọc/ghi ở mức tối thiểu theo yêu cầu.

### 12.2. Không xóa vội directory được tạo do typo

Nếu `-v` từng tạo directory sai và ứng dụng đã ghi dữ liệu vào đó, cần:

- Xác định container nào đã sử dụng path qua `docker inspect`.
- Tạm ngừng ghi hoặc phối hợp với ứng dụng để có điểm dữ liệu nhất quán.
- Backup directory nhầm trước khi di chuyển.
- Đánh giá migration/merge theo định dạng ứng dụng hoặc database.
- Chỉ xóa directory khi đã xác minh dữ liệu cần giữ và phương án rollback.

Sửa lại path đúng **không tự hợp nhất dữ liệu** đã ghi ở path sai. Đây có thể là sự cố tính toàn vẹn dữ liệu, không chỉ là lỗi Docker CLI.

## 13. Chẩn đoán khi mount bất ngờ thành thư mục rỗng

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `--mount type=bind` báo `bind source path does not exist` | Source thiếu, nhầm Docker context, source thuộc remote Engine | Xác minh path trên đúng daemon host; cấp phát đúng directory/file |
| `-v` mount thành công nhưng target rỗng | Path gõ sai được Docker tạo mới, hoặc đang gắn đúng một directory rỗng | Xem `.Mounts` rồi kiểm tra source và dữ liệu kỳ vọng |
| File `app.yml` biến thành directory | `-v` tạo nguồn host thiếu thành directory | Kiểm tra loại path; sao lưu trước khi dọn, tạo file đúng |
| Thêm `:ro` vẫn có directory mới | Read-only áp dụng cho mount, không ngăn tạo source | Dùng preflight và `--mount type=bind` |
| `-v data:/data` không dùng thư mục host | `data` được Docker hiểu là named volume | `docker volume ls`/`inspect` và `.Mounts.Type` |
| `--mount type=volume` tự tạo volume sai tên | Tên Docker volume chưa tồn tại và được tự tạo | Kiểm tra volume name, dùng external volume trong Compose nếu bắt buộc đã có |
| `--mount` vẫn chạy với path typo | Directory typo đã tồn tại từ trước | Kiểm tra marker file, type, owner, expected content |
| `not a directory` khi mount file | Nguồn/đích không cùng loại file/directory | Xác minh `-f`/`-d`, cấu trúc image target |
| Config trong image bỗng mất | Mount directory rỗng che file ở target | So sánh chạy có/không có mount, kiểm tra `Source` |
| Docker Desktop báo path không được chia sẻ | File sharing, path translation, WSL backend | Chọn path được hỗ trợ, kiểm tra context và quyền |
| Remote Engine tạo folder không thấy trên laptop | `-v` tác động lên host của daemon từ xa | Kiểm tra source trên remote host |
| Compose long syntax vẫn tạo path | Chưa dùng `bind.create_host_path: false` hoặc tool version khác | `docker compose config`, xác nhận tính năng hỗ trợ |
| `Permission denied` sau khi source được tạo | Owner/mode/UID/GID/host policy không khớp | Điều chỉnh quyền có kiểm soát, không mở quyền toàn cục |
| Dùng tmpfs nhưng dữ liệu mất sau khi dừng | Tmpfs không bền vững | Dùng volume hoặc storage bền vững nếu cần lưu dữ liệu |
| Dữ liệu cũ không xuất hiện khi tạo container mới | Đổi source, volume, Engine hoặc Compose project | So sánh `Mounts` của container cũ/mới và đường dẫn thực |

### 13.1. Các lệnh quan sát không thay đổi dữ liệu

~~~bash
docker context show
docker info --format '{{.Name}}'
docker ps -a
docker volume ls
docker inspect CONTAINER_NAME --format '{{json .Mounts}}'
~~~

Thay `CONTAINER_NAME` bằng container có thật. Kết quả `.Mounts` của container có thể cho biết:

| Trường | Ý nghĩa |
|---|---|
| `Type` | `bind`, `volume`, `tmpfs` hoặc loại mount khác |
| `Source` | Source thực mà Docker Engine đã sử dụng, nếu có |
| `Destination` | Target bên trong container |
| `RW` | Docker báo mount đang có quyền ghi hay chỉ đọc |
| `Name` | Tên volume nếu là Docker-managed volume |
| `Driver` | Volume driver, khi có |

Lệnh `docker inspect` **không chứng minh** file ở source đúng nội dung mong muốn. Hãy đối chiếu thêm với đường dẫn đã cấp phát, quyền và các marker file cần thiết.

### 13.2. Trình tự điều tra để tránh mất dữ liệu

1. Xác định Docker context/Engine đang chạy.
2. Xác định mount type: bind, volume hay tmpfs.
3. Đọc source thực từ `docker inspect` và xác minh đường dẫn trên host Engine.
4. Kiểm tra source **tồn tại, đúng loại file/directory, đúng nội dung**.
5. Xác định target có che file từ image hay không.
6. Kiểm tra permission, readonly, UID/GID, SELinux và file sharing khi cần.
7. Nếu directory được tạo nhầm đã có dữ liệu, **backup/migration** trước khi chỉnh/xóa.
8. Sửa cấu hình triển khai, tạo container mới, theo dõi log, healthcheck và đường dẫn lưu trữ thực.

Không chạy `docker system prune -a --volumes` để sửa lỗi bind source: lệnh này có thể tác động nhiều image/volume dự án khác và không thay thế việc xác định path host.

## 14. Bài tập tổng hợp và tự đánh giá

**Tình huống:** một API Java có file cấu hình ở `/srv/java-api/config/application.yml` trên host. Script deploy dùng `-v /srv/java-api/confg:/app/config:ro`, vô tình thiếu chữ `i`. Container tạo được nhưng ứng dụng không thấy cấu hình. Trong khi đó, một service Compose khác dùng `./uploads` để lưu file người dùng và không được phép tạo một thư mục rỗng khi triển khai sai path.

Hãy thực hiện trong thư mục lab độc lập và trả lời:

| Bước | Minh chứng | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Phân tích `source` và `target` trong lệnh deploy | Path nào thuộc host Engine, path nào thuộc container? |
| 2 | Dự đoán hậu quả khi dùng `-v` với `confg` còn thiếu | Vì sao Docker có thể tạo directory rỗng? |
| 3 | Thay bằng `--mount type=bind` với path thiếu | Vì sao lệnh báo lỗi sớm? |
| 4 | Chạy Lab A, đọc output các lần tạo container | Vì sao cùng một source thiếu cho hai kết quả khác nhau? |
| 5 | Chạy Lab B với nguồn được kỳ vọng là file | `-v` tạo file hay directory khi source thiếu? |
| 6 | Dùng `docker inspect ... .Mounts` | Cột `Source` và `Type` có đủ để biết mount đúng nội dung không? |
| 7 | Phân biệt `type=volume`, `type=tmpfs` | Vì sao không áp dụng máy móc quy tắc bind source? |
| 8 | Viết Compose `bind.create_host_path: false` | Làm sao bắt lỗi thư mục chưa được cấp phát? |
| 9 | Kiểm tra quyền và file cấu hình | Tại sao source tồn tại vẫn có thể khiến ứng dụng lỗi? |
| 10 | Thiết kế quy trình backup khi app đã ghi vào path sai | Tại sao không được xóa directory lạ ngay lập tức? |

**Câu hỏi tự kiểm tra:**

- **`--mount type=bind` với source host thiếu mặc định làm gì?** Báo lỗi, không tự tạo source.
- **`-v /abs/missing:/data` với source host thiếu có thể làm gì?** Tạo **directory** tại nguồn rồi gắn vào container.
- **`:ro` có ngăn việc tạo directory host bị thiếu không?** Không, vì nó hạn chế ghi qua mount chứ không thay đổi bước chuẩn bị source.
- **Nếu source được kỳ vọng là file `.yml` nhưng thiếu thì sao?** Với `-v` nó có thể được tạo như directory và gây lỗi file/directory mismatch.
- **`-v data:/data` có phải bind mount thư mục `./data` không?** Không; `data` thường là tên Docker volume.
- **`--mount type=volume` với tên chưa có có báo lỗi như bind không?** Không; named volume có thể được tạo tự động.
- **Tmpfs có kiểm tra source host tồn tại không?** Không vì tmpfs không có host bind source.
- **Nếu path sai đã được `-v` tạo từ trước, đổi sang `--mount` có phát hiện không?** Không chắc; phải kiểm tra đúng source và nội dung.
- **Đường dẫn bind với remote Engine thuộc máy nào?** Host của Docker Engine, không tự lấy từ máy gọi CLI.
- **Cách Compose từ chối tự tạo bind host source là gì?** Long syntax `type: bind` với `bind.create_host_path: false` khi môi trường hỗ trợ.

**Kết luận:** Với **bind mount**, `--mount type=bind` mặc định phát hiện **host source không tồn tại**, còn `-v` có thể âm thầm **tạo một directory mới**; với **named volume và tmpfs**, quy tắc khác. Hiểu đúng type/source/target, kết hợp preflight kiểm tra file, Compose long syntax và quan sát `docker inspect` sẽ giúp bạn tránh che mất cấu hình trong image, ghi dữ liệu nhầm vị trí và gây sự cố khó khôi phục khi vận hành Docker.
