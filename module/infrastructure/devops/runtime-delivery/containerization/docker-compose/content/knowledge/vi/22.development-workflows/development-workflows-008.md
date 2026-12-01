# Dùng exec, run và cp phục vụ công việc phát triển hằng ngày

Khi phát triển ứng dụng bằng Docker Compose, không phải thao tác nào cũng cần build lại image hay khởi động lại toàn bộ stack. Bạn có thể cần chạy lệnh kiểm tra trong container `api` đang hoạt động, mở một container tạm để chạy test, hoặc chuyển một file dữ liệu từ máy phát triển vào container để tái hiện lỗi. Ba công cụ quan trọng cho vòng lặp này là **`docker compose exec`**, **`docker compose run`** và **`docker compose cp`**.

Điểm dễ nhầm là cả ba đều “làm gì đó với service” nhưng có phạm vi khác nhau: `exec` tạo **tiến trình bổ sung trong container hiện có**; `run` tạo **container one-off mới** từ định nghĩa service; còn `cp` **sao chép dữ liệu giữa máy gọi Docker CLI và filesystem của container**. Không phân biệt rõ có thể dẫn đến chạy migration hai lần, ghi vào nhầm database, nhìn nhầm biến môi trường hoặc tưởng file đã được đóng gói vào image dù nó chỉ được chép thủ công.

Bài thuộc chương **Quy trình phát triển** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là dùng ba lệnh có chủ đích trong một stack đa container có service, network, volume, biến môi trường và healthcheck; hiểu vai trò của bind mount, named volume, profiles và secrets khi chạy tác vụ phát triển hoặc kiểm thử tích hợp có thể tái tạo; đồng thời biết xác minh kết quả và dọn dẹp an toàn.

## 1. Mô hình tư duy: chọn đúng đối tượng thao tác

```text
  compose.yaml / image / environment / volumes
                         │
             docker compose up -d
                         │
                         ▼
                  app container A
                  PID 1 đang chạy
                         │
       ┌─────────────────┼───────────────────┐
       │                 │                   │
       ▼                 ▼                   ▼
   exec app          run tool             cp
   (process mới)     (container B)        (truyền file)
       │                 │                   │
       ▼                 ▼                   ▼
  Vẫn container A    Container one-off   Host ↔ container A
  cùng filesystem    có filesystem riêng có thể đang chạy
  và mounts          nhưng có thể chung   hoặc đã dừng
                     named volume
```

| Tiêu chí | `docker compose exec` | `docker compose run` | `docker compose cp` |
| --- | --- | --- | --- |
| Đối tượng | Container service **đang chạy** | Container **mới** tạo từ cấu hình service | Đường dẫn host và container của service |
| Có tạo container mới? | Không | Có | Không |
| Có chạy lệnh/tiến trình? | Có, một tiến trình bổ sung | Có, command của container one-off | Không thực thi command ứng dụng |
| Thay PID 1 đang chạy? | Không | Không thay PID 1 của container service cũ | Không |
| Môi trường/volume/network | Dùng container đã được tạo, có thể ghi đè env cho tiến trình exec | Dùng cấu hình service hiệu lực tại lúc chạy, có thể ghi đè option cho one-off | Sao chép qua filesystem đích; mount có thể làm file tồn tại ngoài container |
| Tác động cổng host | Không publish thêm | Mặc định **không publish service ports**, trừ khi yêu cầu | Không publish cổng |
| Sau lệnh | Process exec kết thúc; container service vẫn chạy | Container one-off có thể dừng và được xóa bằng `--rm` | File đích tiếp tục tồn tại tùy nơi lưu |
| Trường hợp điển hình | Shell debug, xem file, chạy lệnh ngắn trong app đang hoạt động | Test, seed, migration, công cụ một lần | Đưa fixture vào, lấy artifact/log/file mẫu ra |

Không có lệnh nào trong ba lệnh tự biến thay đổi thủ công thành cấu hình **tái tạo được**. Nếu phải `exec` hoặc `cp` một bước sau mỗi lần `up`, nên cân nhắc đóng gói bước đó vào Dockerfile, Compose file, script khởi tạo hoặc quy trình CI có kiểm soát.

## 2. `exec`: chạy lệnh bên trong container đang hoạt động

Cú pháp tổng quát:

```bash
docker compose exec [OPTIONS] SERVICE COMMAND [ARGS...]
```

Ví dụ khi service `api` đang chạy:

```bash
docker compose exec api sh
docker compose exec api ls -la /app
docker compose exec -T api printenv APP_ENV
```

Lệnh thứ nhất mở một shell tương tác nếu image có `sh`; lệnh thứ hai liệt kê file; lệnh cuối đọc **một biến công khai cụ thể** trong tiến trình `printenv` được tạo bởi `exec`. `exec` không tạo container khác và không chạy lại entrypoint của service.

### TTY, stdin và CI

Theo cách hoạt động phổ biến của Compose V2, `docker compose exec` mặc định cấp pseudo-TTY và hỗ trợ tương tác. Trên terminal cá nhân, hành vi đó thuận tiện khi dùng shell hoặc công cụ hiển thị màu. Trong CI không có TTY, nên chỉ rõ:

```bash
docker compose exec -T api sh -c 'test -f /app/config.yaml'
```

`-T` / `--no-TTY` tắt phân bổ pseudo-TTY. Điều này giúp đầu ra/exit code dễ xử lý trong script; nếu image không có file `/app/config.yaml`, lệnh `test` trả mã khác 0 và CI có thể bắt được. **`-T` không phải một cách chặn mọi input**: quản lý stdin của pipeline tùy lệnh và môi trường chạy.

Một số thao tác tương tác thường gặp:

| Mục đích | Cú pháp | Lưu ý |
| --- | --- | --- |
| Mở shell trong container đang chạy | `docker compose exec api sh` | Image có thể không có `bash` hoặc thậm chí không có shell. |
| Chạy kiểm tra noninteractive | `docker compose exec -T api sh -c 'test -r /tmp/config'` | Phù hợp khi script quan tâm exit code. |
| Chạy lệnh dưới một user cụ thể | `docker compose exec -u 1000 api id` | UID phải phù hợp với image, quyền volume và file. |
| Đặt env **cho tiến trình exec** | `docker compose exec -e DEBUG_MODE=1 api printenv DEBUG_MODE` | Không đổi `Config.Env` hay môi trường của PID 1. |
| Nhắm replica cụ thể | `docker compose exec --index 2 api sh` | Chỉ dùng khi service có nhiều replica và CLI hỗ trợ chọn index. |

Trên môi trường nhiều replica, tên service không phải một container duy nhất theo mọi hoàn cảnh; xác định replica mà bạn thật sự cần điều tra. Đừng sửa file ở một replica rồi cho rằng tất cả replica cùng thấy thay đổi nếu chúng không dùng chung mount.

### Những điều `exec` không làm

`exec` **không** tự cập nhật Compose YAML, không nạp lại biến từ `.env` và không chạy `docker compose up`. Nếu bạn thay `LOG_LEVEL` trong `compose.yaml` nhưng service container chưa được recreate, `exec printenv LOG_LEVEL` thường vẫn cho giá trị của container hiện tại.

Tương tự:

```bash
docker compose exec -T api sh -c 'TEMP_FLAG=enabled; export TEMP_FLAG; printenv TEMP_FLAG'
```

Biến `TEMP_FLAG` chỉ tồn tại trong shell của lệnh `exec` và các tiến trình con của shell đó; nó **không** đổi environment của ứng dụng đang chạy ở PID 1. Với dữ liệu nhạy cảm, tránh gọi `printenv` không có tên biến vì output có thể chứa password hoặc token.

## 3. `run`: một container mới dành cho tác vụ tạm thời

Cú pháp tổng quát:

```bash
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Ví dụ:

```bash
docker compose run --rm -T api sh -c 'echo ONE_OFF_TASK'
```

Compose lấy định nghĩa service `api` (image/build, environment, network, volumes, user...) làm cơ sở để **tạo container khác** rồi chạy command bạn cung cấp. Container `api` đang chạy từ `up -d`, nếu có, **không bị thay thế**. Với `--rm`, container one-off được gỡ khi lệnh kết thúc, kể cả khi cấu hình service có restart policy.

### Phân biệt command và entrypoint

Với `run SERVICE COMMAND`, `COMMAND` được truyền để **ghi đè command mặc định** của service trong container one-off. Nhưng **ENTRYPOINT của image/service vẫn có thể được áp dụng**. Nếu entrypoint luôn khởi chạy server rồi bỏ qua tham số, lệnh tưởng là `run app pytest` có thể không chạy test như ý. Khi thật sự cần, Compose có tùy chọn `--entrypoint` để thay entrypoint cho container one-off; nên kiểm tra image và chính sách bảo mật trước khi sử dụng.

Ví dụ:

```bash
docker compose run --rm -T --entrypoint sh api -c 'echo entrypoint-overridden'
```

Đây là một ví dụ cú pháp trên service có image chứa `sh`. Với ứng dụng thật, kiểm tra command cuối cùng, working directory, user và environment bằng lệnh phù hợp thay vì giả định mọi image có shell.

### `run` có thể khởi động dependency

Khi chạy một one-off service, Compose thường xét các dependency khai báo bằng `depends_on` và có thể khởi động chúng nếu cần. Nếu bạn biết chắc các dependency đã được chuẩn bị và muốn tránh tác động đến chúng:

```bash
docker compose run --rm --no-deps -T api sh -c 'echo isolated-task'
```

`--no-deps` **không** tạo network/DB từ con số không cho ứng dụng. Một task cần database có thể thất bại nếu bỏ dependency mà DB chưa hoạt động; tùy chọn này không phải cách sửa cấu hình `depends_on` sai hoặc healthcheck chưa sẵn sàng.

### Mặc định `run` không publish service ports

Giả sử service có:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

Đây là **mẫu minh họa**, không phải image dùng trong lab bên dưới. Khi `docker compose up -d api`, port mapping có thể được publish như cấu hình. Khi `docker compose run --rm api ...`, Compose **không tự publish** các port của service theo mặc định để tránh xung đột với container `api` đã chạy.

Nếu thật sự muốn container one-off mở cổng, có thể dùng `--service-ports` hoặc khai báo `-p` riêng, nhưng chỉ làm vậy sau khi xác nhận host port còn trống, đúng phạm vi bind và không làm lộ công cụ test ra ngoài ý muốn. `docker compose run` không phải cách tối ưu để duy trì một HTTP server lâu dài; thường nên dùng `up` cho service daemon.

### `run` không luôn là “môi trường hoàn toàn sạch”

Container one-off có lớp ghi riêng, nhưng **có thể gắn cùng named volume hoặc bind mount** với service đang chạy. Vì vậy một lệnh `run --rm migrator ...` có thể sửa dữ liệu database, file upload hoặc cache bền vững mà app đang sử dụng. `--rm` chỉ xóa **container one-off**, không rollback giao dịch, không xóa/khôi phục dữ liệu volume mà lệnh đó đã ghi.

Đây là điểm bắt buộc phải cân nhắc khi dùng `run` cho migration, seed hoặc test phá hủy dữ liệu: chọn database test, project riêng, backup và cơ chế migration idempotent phù hợp.

## 4. `cp`: chuyển file giữa host và filesystem của container

Cú pháp của Docker Compose:

```bash
docker compose cp [OPTIONS] SOURCE_PATH DEST_PATH
```

Ít nhất một phía cần được chỉ rõ theo dạng `SERVICE:PATH` để Compose biết container thuộc service nào:

```bash
# Host → container của service app
docker compose cp ./sample.txt app:/tmp/sample.txt

# Container của service app → thư mục trên host
docker compose cp app:/tmp/sample.txt ./out/sample.txt
```

Không nhầm với `docker cp` dùng **container ID/tên container**, còn `docker compose cp` dùng **service name** trong project Compose. CLI Compose cần tìm container tương ứng với service; nếu service chưa từng được tạo hoặc bạn đang đứng ở project khác, lệnh có thể thất bại.

### File được copy nằm ở đâu?

Đường dẫn **bên trong container** quyết định dữ liệu có tồn tại qua recreate hay không:

| Đích copy trong container | Bản chất lưu trữ | Sau khi container bị recreate |
| --- | --- | --- |
| `/tmp/sample.txt` không nằm trên mount | Writable layer của container | Thường **mất** cùng container cũ. |
| `/workspace/sample.txt` có bind mount `./src:/workspace` | File thật trên host ở `./src/sample.txt` | Còn trên host nếu không xóa riêng. |
| `/data/sample.txt` có named volume `app_data:/data` | Docker-managed volume | Thường còn khi container mới gắn lại đúng volume. |
| `/run/volatile/sample.txt` có tmpfs | Dữ liệu tạm của container | Không dùng để lưu file cần giữ qua dừng/recreate. |

`cp` không chỉnh Dockerfile, không thêm file vào image và không chuyển nội dung đó sang các container/replica khác nếu chúng không chia sẻ cùng volume hoặc bind mount. Muốn một file có sẵn trong **mọi container tạo từ image**, nên cân nhắc `COPY` trong Dockerfile hoặc mount được khai báo tường minh.

### Quyền, symlink và thư mục đích

- Khi copy vào container, người dùng/ownership của file kết quả không mặc định giống user tiến trình ứng dụng; quyền có thể khác, khiến app không đọc/ghi được. Kiểm tra `ls -l` hoặc `stat` trong container.
- Copy vào mount `read_only: true` hoặc thư mục thiếu quyền ghi sẽ thất bại; đừng dùng `chmod 777` hoặc `privileged` như cách sửa mặc định.
- Thư mục đích phía nhận phải phù hợp và thường cần tồn tại; nên tạo `./out` ở host trước khi copy artifact. Việc copy một thư mục có thể tạo cấu trúc đích khác với copy các file bên trong thư mục; kiểm tra kết quả bằng `ls`.
- Các tùy chọn như `-a` (archive/preserve ownership theo hành vi công cụ) và `-L` (xử lý symlink) có thể hữu ích; xem `docker compose cp --help` ở phiên bản CLI đang dùng trước khi phụ thuộc vào chúng trong CI.
- Tránh copy symlink trỏ tới dữ liệu nhạy cảm ngoài phạm vi mong muốn; rà soát đường dẫn nguồn/đích, đặc biệt khi container hoặc host chứa secrets.

Trên Docker Desktop, filesystem của Docker Engine có thể nằm trong một VM. `docker compose cp` là cách sao chép qua API Docker, không yêu cầu bạn truy cập trực tiếp thư mục dữ liệu nội bộ của daemon. Tuy vậy, đường dẫn host `./out` là đường dẫn trên máy **chạy CLI**, trong khi nguồn bind mount Compose có thể được diễn giải theo Docker context và nền tảng; không coi hai bối cảnh filesystem luôn giống nhau khi làm việc với remote daemon.

## 5. Phòng lab hoàn chỉnh: `exec`, `run` và `cp` trên cùng một stack

Lab sử dụng image `alpine:3.20`, hai service `app` và `tool`, một bind mount để quan sát file trên host và một named volume để chia sẻ dữ liệu bền vững. `tool` thuộc profile `tools` và chỉ chạy khi được nhắm trực tiếp; không cần bật toàn bộ profile chỉ để dùng `run`.

**Yêu cầu:** Docker Engine/Desktop đang chạy, Docker Compose V2 tương thích, có thể pull image Alpine nếu chưa cache. Dùng Docker context không chứa dữ liệu production. Không cần publish cổng hoặc cấp secrets.

### Bước 1 — Chuẩn bị thư mục và file đầu vào trên host

Tạo thư mục riêng:

```text
compose-dev-actions/
├── compose.yaml
├── sample.txt
├── src/
│   └── input.txt
└── out/
```

Trong Bash/Zsh/WSL2, từ thư mục `compose-dev-actions`:

```bash
mkdir -p src out
printf 'revision=1\n' > src/input.txt
printf 'copied-from-host\n' > sample.txt
```

Trong Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\src', '.\out' | Out-Null
Set-Content -Path '.\src\input.txt' -Value 'revision=1'
Set-Content -Path '.\sample.txt' -Value 'copied-from-host'
```

Đừng tạo lab trong thư mục chứa database hay file quan trọng; các bước phía dưới cố tình ghi vào bind mount và named volume của project lab.

### Bước 2 — Khai báo `compose.yaml`

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "echo APP_STARTED; exec sleep 3600"]
    environment:
      APP_ENV: development
    volumes:
      - type: bind
        source: ./src
        target: /workspace
        bind:
          create_host_path: false
      - type: volume
        source: app_data
        target: /data
    networks:
      - dev_net
    healthcheck:
      test: ["CMD-SHELL", "test -r /workspace/input.txt"]
      interval: 5s
      timeout: 3s
      retries: 8

  tool:
    image: alpine:3.20
    profiles: ["tools"]
    command: ["sh", "-c", "echo TOOL_DEFAULT; exec sleep 3600"]
    environment:
      TOOL_MODE: development
    depends_on:
      app:
        condition: service_healthy
    volumes:
      - type: bind
        source: ./src
        target: /workspace
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app_data
        target: /data
    networks:
      - dev_net

networks:
  dev_net: {}

volumes:
  app_data:
```

Giải thích:

1. `app` là service mặc định; `tool` thuộc profile `tools`, nên `up -d` thông thường **không tạo container service tool**.
2. Hai service đều có thể thấy named volume `app_data` ở `/data`. Một tác vụ one-off `run tool` có thể ghi vào đó và `exec app` có thể đọc kết quả ngay trong container app đang chạy.
3. `app` có bind mount `./src:/workspace` cho phép ghi theo quyền filesystem; `tool` gắn cùng dữ liệu **read-only**. Nhờ đó tool không thể sửa nguồn code/fixture qua mount bằng quyền ghi thông thường.
4. `healthcheck` chỉ kiểm tra `input.txt` có thể đọc; nó là phép thử filesystem đơn giản, **không chứng minh một ứng dụng HTTP thật sự ready**. `tool` khai báo phụ thuộc `service_healthy` để minh họa tác động của `run` đối với dependency.
5. Không có `ports`; ta thao tác qua Docker CLI. Hai service cùng network cho phép liên lạc bằng tên nếu ứng dụng cần, nhưng lab không cần dùng cổng mạng.

### Bước 3 — Kiểm tra mô hình và khởi động `app`

```bash
docker context show
docker compose version
docker compose -p dev-actions-lab -f compose.yaml config --quiet
docker compose -p dev-actions-lab -f compose.yaml config --services
docker compose -p dev-actions-lab -f compose.yaml up -d
docker compose -p dev-actions-lab -f compose.yaml ps -a
```

Kỳ vọng `app` có container đang chạy và sau một vài chu kỳ healthcheck đạt `healthy`. `tool` chưa được tạo do profile `tools` không bật, dù service vẫn được định nghĩa trong YAML. Nếu Docker Compose báo `create_host_path` không được hỗ trợ, hãy dùng CLI tương thích hoặc kiểm tra phiên bản; không bỏ tùy chọn này rồi để Docker tạo đường dẫn nguồn sai loại trong dự án thật.

### Bước 4 — Dùng `exec` để xem môi trường và ghi file

```bash
docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  printenv APP_ENV

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /workspace/input.txt

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  sh -c 'printf "from-app\n" > /data/from-app.txt'
```

Kỳ vọng lần lượt thấy `development` và `revision=1`. File `/data/from-app.txt` được viết vào **named volume**, không phải lớp ghi tạm của container. `exec` tạo tiến trình tạm để ghi file, còn `APP_STARTED` của PID 1 vẫn có trong logs của `app`.

Trong môi trường có nhiều process, `exec` chạy dưới cấu hình user/working directory của container (hoặc option override) nhưng **không phải shell của PID 1**. Những biến PID 1 tự đặt trong bộ nhớ sau lúc khởi động không mặc định xuất hiện trong một tiến trình `exec` mới.

### Bước 5 — Dùng `run` để chạy một công cụ có profile

Không bật `--profile tools`, hãy gọi trực tiếp service `tool`:

```bash
docker compose -p dev-actions-lab -f compose.yaml run --rm -T tool \
  sh -c 'cat /workspace/input.txt; cat /data/from-app.txt; printf "from-tool\n" > /data/from-tool.txt; echo TOOL_FINISHED'
```

Kỳ vọng output:

```text
revision=1
from-app
TOOL_FINISHED
```

`run` tạo **container one-off** cho `tool`; `--rm` xóa container này sau khi command kết thúc. Tác vụ đọc source code từ bind mount read-only, đọc file `from-app.txt` trong named volume và ghi `from-tool.txt` vào cùng volume. Dù container one-off đã bị xóa, file `/data/from-tool.txt` vẫn còn vì thuộc volume.

Kiểm tra từ `app` đang chạy:

```bash
docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /data/from-tool.txt

docker compose -p dev-actions-lab -f compose.yaml ps -a
```

Kỳ vọng nhận `from-tool`; service `app` không bị thay thế. Không nên kỳ vọng `tool` xuất hiện như một **service container lâu dài** trong `ps -a` sau `run --rm`; nó là one-off container đã được dọn.

Một phép thử env chỉ tác động tới container one-off:

```bash
docker compose -p dev-actions-lab -f compose.yaml run --rm -T \
  -e TASK_MODE=preview tool printenv TASK_MODE
```

Kỳ vọng `preview`. Lệnh này không thêm `TASK_MODE` vào container `app` đang chạy và không sửa định nghĩa service `tool` trong Compose file.

### Bước 6 — Dùng `cp` đưa file vào và lấy file ra

Đưa file từ host vào **lớp ghi của container app**:

```bash
docker compose -p dev-actions-lab -f compose.yaml cp \
  ./sample.txt app:/tmp/sample.txt

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /tmp/sample.txt
```

Kỳ vọng thấy `copied-from-host`. Đây là file được thêm vào container hiện tại, **không** phải file được thêm vào image hoặc named volume. Nếu container bị recreate, file này thường mất.

Tiếp theo, đưa artifact của tool từ volume trong container ra host:

```bash
docker compose -p dev-actions-lab -f compose.yaml cp \
  app:/data/from-tool.txt ./out/from-tool.txt
```

Kiểm tra `out/from-tool.txt` trên máy phát triển; file này có nội dung `from-tool`. Cách lấy qua service `app` hoạt động vì `app` đang mount cùng named volume mà `tool` vừa ghi. `cp` không hề “lấy file từ container tool đã bị xóa”; nó đọc từ **container app đang tồn tại** và dữ liệu volume đã được giữ.

Thử thêm một file qua **bind mount** mà không cần `cp`:

```bash
docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  sh -c 'printf "written-into-bind\n" > /workspace/generated.txt'
```

File `src/generated.txt` sẽ xuất hiện ngay trên host, vì `/workspace` là bind mount. Thao tác này cho thấy khi cần chia sẻ source code/fixture thường xuyên, bind mount tiết kiệm thao tác copy lặp lại; `cp` phù hợp hơn cho file đơn lẻ/artifact ngắn hạn.

### Bước 7 — Recreate để thấy file nào còn

```bash
docker compose -p dev-actions-lab -f compose.yaml \
  up -d --force-recreate app

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  sh -c 'if test -e /tmp/sample.txt; then echo "unexpected tmp copy"; else echo "temporary copy gone"; fi'

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /data/from-tool.txt

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /workspace/generated.txt
```

Kỳ vọng:

```text
temporary copy gone
from-tool
written-into-bind
```

File được `cp` vào `/tmp` **chỉ nằm ở lớp ghi của container cũ**, nên mất khi container được recreate. File trong named volume và bind mount vẫn còn vì chúng có vòng đời độc lập. Không nhầm thao tác `--force-recreate` với `--build`: tạo lại container không tự thêm file thủ công vào image.

### Bước 8 — Dọn stack nhưng giữ dữ liệu nếu cần

```bash
docker compose -p dev-actions-lab -f compose.yaml down
docker volume inspect dev-actions-lab_app_data
```

Sau `down` thông thường, named volume `dev-actions-lab_app_data` vẫn tồn tại và file `src/generated.txt` vẫn có trên host. `out/from-tool.txt` là file host do `cp` tạo nên cũng không bị `down` xóa. **Không chạy `down --volumes` nếu còn dữ liệu cần giữ**; xóa volume chỉ thực hiện khi xác nhận đúng project, đúng volume và cho phép mất dữ liệu.

## 6. Quy trình làm việc hằng ngày: chọn công cụ nào?

| Tình huống thực tế | Nên bắt đầu bằng | Vì sao |
| --- | --- | --- |
| Kiểm tra file config trong API đang chạy | `docker compose exec -T api ...` | Xem đúng filesystem/mount của container service hiện tại. |
| Vào shell debug và chạy nhiều lệnh thủ công | `docker compose exec api sh` | Tiện tương tác; không tạo container mới. |
| Chạy bộ test một lần với image/app dependency của dự án | `docker compose run --rm -T tester ...` | Tạo container one-off, dễ thu exit code và dọn. |
| Chạy migration dữ liệu | `docker compose run --rm migrator ...` | Job riêng, nhưng **cần backup, quyền và kiểm soát idempotency**. |
| Chép fixture nhỏ từ laptop vào container | `docker compose cp ./fixture.json api:/tmp/fixture.json` | Không cần sửa Dockerfile cho một phép thử nhất thời. |
| Lấy artifact test từ container ra host | `docker compose cp tester:/results/report.xml ./out/report.xml` | Hữu ích nếu container tester còn tồn tại; lưu artifact vào đường dẫn host. |
| Chỉnh source code liên tục và cần hot reload | Bind mount code rồi dùng `exec` khi cần | Ít copy lặp, nhưng cần quyền file và file watcher. |
| Muốn thay environment hoặc mount của service đang chạy | Sửa Compose, chạy `up -d` để recreate khi cần | `exec`/`run`/`cp` không cập nhật cấu hình container service hiện tại. |
| Muốn mọi container có sẵn một dependency hoặc file cố định | Dockerfile `COPY`/`RUN`, rồi build image | Thao tác thủ công bằng `cp` không tái tạo được sau recreate. |

Trong một team, nên ưu tiên các thao tác **có thể ghi lại thành script** cho quy trình chung: `run --rm` cho test/migration có điều kiện; `exec -T` cho kiểm tra nhẹ trên service đang chạy; và `cp` cho artifact/fixture cần truyền. Shell tương tác phù hợp để điều tra, nhưng không nên biến thao tác thủ công trong container thành “kiến thức chỉ một người biết”.

## 7. Sự khác nhau của filesystem, environment và network khi chạy lệnh

### Filesystem và user

`exec` dùng **cùng filesystem và mounts của container hiện có**, nên đọc đúng file đang thấy ở service đó. `run` có writable layer mới, nhưng có thể dùng **cùng named volume/bind mount** với service được định nghĩa. `cp` sẽ ghi theo đường dẫn đích, vì thế tác động của nó phụ thuộc vào mount mà đường dẫn đi qua.

User chạy command có thể khác nhau nếu service khai báo `user:`, image có `USER` hoặc bạn truyền `-u`. Khi `cp` ghi file dưới ownership không phù hợp, app chạy non-root có thể không đọc được. Trước khi dùng `chmod` hay chạy root, cần kiểm tra `id`, `ls -l`, mount `read_only` và cơ chế permissions của host/volume.

### Environment và cấu hình hiệu lực

`docker compose run -e NAME=value` đặt biến trong **container one-off**; `docker compose exec -e NAME=value` đặt biến cho **tiến trình exec**; cả hai không sửa Compose file hoặc môi trường đã lưu của service container khác. `docker compose config` cho biết mô hình Compose **mới nhất từ file/env hiện tại**, còn container đang chạy có thể đã được tạo từ cấu hình cũ.

Với biến nhạy cảm, đừng in toàn bộ `env`, `inspect Config.Env` hay output `config` vào log CI không được bảo vệ. Cần quản lý secrets bằng secret store/Compose secrets phù hợp và cấp quyền theo service; một one-off container cũng có thể nhận secrets/volume mà service khai báo.

### Network và cổng

One-off container `run` thường được gắn vào các network của service, nên có thể gọi dependency bằng tên service và **container port**. Nhưng `run` mặc định không publish service ports lên host. `exec` không thay đổi network namespace của container; nó chỉ tạo một tiến trình mới trong network đã được container sử dụng.

Không dùng `localhost` trong container để chỉ service khác; `localhost` trỏ về chính container. Khi test lỗi mạng, hãy kiểm tra đúng nguồn gọi, DNS, container port và healthcheck, đừng cố publish thêm host port không cần thiết.

## 8. Profiles, phụ thuộc và trạng thái container

Ba lệnh liên quan đến service nhưng **không chọn service giống nhau**:

- `exec` yêu cầu **service container đã chạy**. Nếu `tool` chỉ được khai báo dưới profile và chưa có container, `exec tool sh` không tự tạo nó.
- `run` có thể **nhắm trực tiếp service có profile chưa kích hoạt**, như lab `run --rm tool`. Điều này không tự bật tất cả service cùng profile.
- `cp` cần một container được Compose xác định từ tên service. Nếu project chỉ có định nghĩa nhưng chưa tạo container tương ứng, hoặc nếu service một lần chạy đã bị xóa bởi `run --rm`, bạn không thể mặc định `cp` vào container đó.

`depends_on` cũng khác nhau theo thao tác: `run` có thể chuẩn bị dependencies trước khi tạo one-off; `exec` chỉ hoạt động trong container đã chạy và **không tự chuẩn bị dependency**. `--no-deps` trên `run` chỉ nên dùng khi bạn thật sự muốn tránh tạo/start dependency.

Khi một service scale thành nhiều replica, `exec`/`cp` cần nhắm đúng replica hoặc container tương ứng theo CLI được hỗ trợ; một bản sao file vào replica thứ nhất không có nghĩa các replica khác cùng thay đổi. Trong ứng dụng cần cấu hình đồng nhất, build image hoặc mount một nguồn dữ liệu quản lý tập trung thường tốt hơn việc copy tay.

## 9. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| `docker compose exec api sh` báo service không chạy | Chưa `up`, container exit hoặc nhầm project/profile | `docker compose ps -a`, logs; khởi động service đúng trước khi `exec`. |
| `exec: "bash": executable file not found` | Image tối giản chỉ có `sh` hoặc không có shell | Dùng công cụ tồn tại trong image, không mặc định có Bash/curl. |
| CI báo lỗi “input device is not a TTY” | `exec` cấp TTY mặc định nhưng runner không có terminal | Dùng `docker compose exec -T`, kiểm soát stdin/exit code. |
| `run --rm test` kết thúc rồi không thấy container | One-off container đã được xóa theo `--rm` | Thu output/exit code/artifact trước khi container bị xóa hoặc ghi artifact vào volume. |
| `run` không mở cổng host như `up` | `run` không publish service ports theo mặc định | Chỉ dùng `--service-ports`/`-p` khi thực sự cần và không xung đột port. |
| `run app command` vẫn chạy entrypoint cũ | Override command không override entrypoint | Kiểm tra Dockerfile/entrypoint; cân nhắc `--entrypoint` tường minh. |
| `run --no-deps` không kết nối được DB | Dependency chưa được start/ready | Khởi động dependency hoặc bỏ `--no-deps`; kiểm tra healthcheck. |
| `exec -e FOO=bar` rồi ứng dụng vẫn dùng giá trị cũ | Env chỉ áp dụng cho tiến trình exec | Sửa cấu hình runtime, dùng `up` recreate khi cần. |
| `cp` báo không có container | Service chưa được tạo, nhầm project/replica, one-off đã `--rm` | `ps -a` và đối chiếu project, service name. |
| `cp ./file app:/tmp/file` thành công, recreate xong mất | File ở writable layer container cũ | Dùng Dockerfile `COPY` hoặc volume/bind mount nếu cần tồn tại. |
| `cp` vào `/workspace` báo read-only | Đích thuộc bind mount read-only | Copy vào đường dẫn được phép hoặc sửa thiết kế mount theo nhu cầu. |
| File lấy từ container ra host khác quyền/owner | UID/GID, công cụ cp hoặc filesystem host | Xem quyền thực; dùng user/mode có kiểm soát. |
| Hai job CI ghi đè cùng file trong volume | `run` chia sẻ named volume hoặc bind mount | Cô lập project/job, tên volume và đường dẫn; quản lý transaction/locking. |
| `cp` từ container sai mà không nhận ra | Hai project cùng tên service trên daemon khác context | Kiểm tra `docker context show`, `-p` và `-f` trước thao tác. |
| Dump env/file debug làm lộ token | Dùng `printenv`/`cat` trên dữ liệu nhạy cảm | Giới hạn biến/file kiểm tra, che log và thu hồi credential lộ. |

Một chuỗi điều tra nhỏ:

```bash
docker context show
docker compose -p dev-actions-lab -f compose.yaml config --quiet
docker compose -p dev-actions-lab -f compose.yaml ps -a
docker compose -p dev-actions-lab -f compose.yaml logs --tail=50 app
docker compose -p dev-actions-lab -f compose.yaml exec -T app id
```

Nếu lỗi thuộc app/runtime, hãy xác minh từ **đúng container đang chạy**. Nếu lỗi thuộc task one-off, tập trung vào command/entrypoint/env/dependencies của `run`. Nếu lỗi thuộc copy, kiểm tra đường dẫn host, target mount, quyền và container tồn tại.

## 10. An toàn dữ liệu, secrets và thói quen vận hành

Một vài nguyên tắc giúp dùng ba lệnh mà không làm hại stack:

1. **Nhận diện Docker context và project:** `docker context show`, `-p`, `-f` phải đúng trước khi `exec` lệnh ghi/xóa dữ liệu hoặc `cp` vào container.
2. **Phân biệt read-only và write:** một lệnh `exec cat` khác xa `exec rm -rf`. Không thực hiện lệnh phá hủy trên service đang dùng dữ liệu production chỉ vì thấy tên container quen.
3. **Không dùng `run --rm` như bảo đảm “không để lại dấu vết”**: task có thể sửa database, external service, named volume, bind mount hoặc thông điệp trong queue.
4. **Không sử dụng `cp` làm cách phát hành phần mềm**: file chép tay vào writable layer sẽ biến mất khi recreate, khiến môi trường không tái tạo được.
5. **Giữ secrets ngoài output debug**: biến môi trường, file mount `/run/secrets` và log có thể chứa credential. Không in nguyên nội dung những nguồn này vào ticket/CI.
6. **Cô lập CI:** dùng project name riêng cho từng job, volume và workspace riêng, thu artifact ra host đúng thời điểm, dọn container sau khi đã lấy log cần thiết.
7. **Dùng healthcheck đúng nghĩa:** `ps running` không chứng minh backend ready; one-off task gọi DB cần điều kiện sẵn sàng và retry thích hợp.
8. **Dọn dẹp có phạm vi:** `docker compose down` trên đúng project; không dùng `down --volumes` hoặc prune toàn daemon khi còn dữ liệu bền vững.

Đối với migration, nên ghi rõ schema version, backup, khả năng rollback và người được phép chạy. Đối với test tích hợp, có thể dùng `run --rm -T tester ...` để nhận exit code nhưng phải lưu artifact vào bind mount/named volume hoặc `cp` ra host **trước khi container one-off bị xóa**.

## 11. Mẫu tác vụ CI và kiểm tra exit code

Một job CI đơn giản có thể dùng thứ tự:

```bash
docker compose -p ci-job-123 -f compose.yaml config --quiet
docker compose -p ci-job-123 -f compose.yaml up -d app
docker compose -p ci-job-123 -f compose.yaml ps

# Chạy lệnh kiểm tra trong container hiện có
docker compose -p ci-job-123 -f compose.yaml exec -T app \
  sh -c 'test -r /workspace/input.txt'

# Chạy one-off container, CI kiểm tra mã thoát của lệnh
docker compose -p ci-job-123 -f compose.yaml run --rm -T tool \
  sh -c 'test -r /workspace/input.txt; cat /workspace/input.txt'

# Thu artifact từ service app nếu đã tạo file/volume tương ứng
docker compose -p ci-job-123 -f compose.yaml cp \
  app:/data/from-app.txt ./out/from-app.txt

docker compose -p ci-job-123 -f compose.yaml down
```

Ví dụ trên giả định **đã có** tệp `./src/input.txt`, thư mục `./out` và `/data/from-app.txt` được tạo như trong lab. Nếu không có artifact, bước `cp` sẽ lỗi; trong pipeline thật hãy thu artifact ở bước đúng thời điểm. Các CI runner có cơ chế timeout và cleanup riêng; nên bảo đảm lệnh thất bại làm job thất bại (ví dụ cấu hình shell `set -e` khi phù hợp) thay vì tiếp tục và báo xanh giả.

Không dùng project name cố định `ci-job-123` cho mọi job chạy song song trên cùng daemon: chúng có thể chia sẻ container/volume/network ngoài ý muốn. Tên chỉ mang tính minh họa; pipeline nên tạo ID duy nhất theo job và bảo vệ thông tin bí mật trong biến môi trường.

### Một lưu ý về redirect và shell của host

Lệnh:

```bash
docker compose exec -T app sh -c 'echo data > /tmp/file'
```

thực hiện redirect **bên trong container** vì toàn bộ biểu thức nằm trong `sh -c`. Ngược lại:

```bash
docker compose exec -T app cat /tmp/file > ./out/file
```

dấu `>` do **shell của host** thực hiện; dữ liệu stdout đi từ container về rồi được ghi vào file trên host. Cả hai cách có ích, nhưng cần phân biệt quyền, encoding, newline và đường dẫn. Với file nhị phân hoặc cấu trúc thư mục, `docker compose cp` thường an toàn/dễ hiểu hơn redirect dòng văn bản.

## 12. Checklist và câu hỏi tự kiểm tra

- [ ] Phân biệt `exec` tạo tiến trình mới trong container đang chạy, `run` tạo container one-off và `cp` chuyển file.
- [ ] Biết `exec` không chạy lại entrypoint, không thay environment của PID 1 hoặc cập nhật Compose config.
- [ ] Dùng `exec -T` và `run -T` khi công việc noninteractive/CI không có TTY.
- [ ] Biết `run --rm` xóa container one-off nhưng không xóa dữ liệu mà task ghi vào volume, bind mount hoặc database.
- [ ] Hiểu `run` có thể khởi động dependency, và `--no-deps` chỉ nên dùng khi có chủ đích.
- [ ] Biết `run` không publish service ports mặc định; `--service-ports` cần cân nhắc xung đột/bảo mật.
- [ ] Không nhầm ghi đè `COMMAND` trong `run` với ghi đè `ENTRYPOINT`.
- [ ] Dùng `docker compose cp ./file app:/path` và `docker compose cp app:/path ./file` đúng chiều.
- [ ] Phân biệt writable layer, bind mount và named volume khi dự đoán file có còn sau recreate/down.
- [ ] Biết `exec`/`cp` cần đúng container/service/project và có thể khác nhau giữa các replica.
- [ ] Kiểm tra user/permission, profile, network, healthcheck và secrets trước khi chạy lệnh thao tác dữ liệu.
- [ ] Lưu artifact CI trước cleanup, dọn đúng project và tránh xóa named volume cần giữ.

**Câu hỏi 1:** Service `api` đang chạy. Muốn xem file cấu hình thực tế mà API container đang thấy nhưng không tạo container mới, nên dùng gì? **`docker compose exec -T api cat /path/to/config`**, với đường dẫn và quyền hợp lệ.

**Câu hỏi 2:** Muốn chạy bộ test một lần theo image/volume/network của service `tester` rồi tự dọn container, dùng gì? **`docker compose run --rm -T tester <test-command>`**. Hãy nhớ task có thể để lại dữ liệu trên shared volume.

**Câu hỏi 3:** Bạn dùng `docker compose cp ./settings.json api:/tmp/settings.json` rồi recreate API. File có còn không? **Thông thường không**, nếu `/tmp` không phải mount bền vững; file đã chép nằm trong writable layer container cũ.

**Câu hỏi 4:** `docker compose run --rm -e DEBUG=1 tester ...` có sửa biến môi trường của container `api` đang chạy không? **Không.** Nó chỉ đặt biến trong one-off container tương ứng.

**Câu hỏi 5:** `tester` và `api` mount cùng named volume `shared_data`; tester one-off ghi file rồi bị `--rm`. API còn thấy file không? **Có thể có**, nếu cả hai mount cùng volume và quyền đọc/ghi phù hợp. `--rm` không xóa dữ liệu volume.

**Câu hỏi 6:** Vì sao `docker compose run api ...` không cho client host truy cập cổng đã khai báo trong `services.api.ports`? **Vì `run` không publish service ports mặc định.** Chỉ mở cổng khi có nhu cầu rõ ràng và không xung đột host port.

**Câu hỏi 7:** Một job CI cần lấy `/results/report.xml` từ one-off container nhưng chạy `run --rm` rồi mới `cp`. Điều gì có thể xảy ra? **Container đã bị xóa**, nên không còn đích để `cp` từ nó. Hãy ghi artifact vào shared volume/bind mount hoặc giữ container đến khi copy xong.

**Kết luận:** Chọn `exec` khi cần thao tác trên **container đang hoạt động**, `run` khi cần một **container một lần chạy** dùng cấu hình service, và `cp` khi cần **chuyển file** giữa host và container. Muốn quy trình phát triển tái tạo được, hãy hiểu rõ biến môi trường, network, mount và vòng đời container; không coi tác vụ một lần là vô hại với dữ liệu bền vững; đồng thời chuyển các thao tác thủ công lặp lại thành cấu hình hoặc script được kiểm chứng trong CI.
