# Xử lý đường dẫn, ký tự phân cách và cú pháp shell theo hệ điều hành

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt rõ **đường dẫn trên máy chạy Docker CLI**, **đường dẫn trên host chạy Docker Engine**, **đường dẫn trong container** và **đường dẫn tương đối khi Compose xử lý file YAML**.
- Viết cấu hình bind mount, build context, Dockerfile, `env_file`, `configs` và `secrets` ít phụ thuộc Linux, macOS, Windows PowerShell, `cmd.exe`, Git Bash hay WSL 2.
- Tránh bẫy của dấu `/`, `\\`, dấu `:` trong ổ đĩa Windows, khoảng trắng trong đường dẫn, ký tự `#`, dấu nháy YAML và cú pháp `source:target[:mode]`.
- Hiểu đường dẫn tương đối trong nhiều file Compose `-f` được resolve theo **base Compose file**, không mặc định theo thư mục chứa file override.
- Dùng đúng dấu phân cách danh sách trong `COMPOSE_FILE`: thông thường `:` trên Linux/macOS, `;` trên Windows; biết `COMPOSE_PATH_SEPARATOR` và tại sao gọi `-f` nhiều lần thường rõ ràng hơn.
- Phân biệt **shell của host** nơi gõ lệnh với **shell bên trong container**, cũng như Bash, PowerShell 5.1/7, `cmd.exe` và Git Bash/MSYS2.
- Biết khác biệt ở biến môi trường, dấu nháy, ký tự nối dòng, cách lấy exit code và chuyển hướng output giữa các shell; không copy nguyên cú pháp Bash vào PowerShell hoặc ngược lại.
- Sử dụng Compose interpolation `${VAR}`, mặc định `${VAR:-value}` và cách escape `$$` khi muốn shell trong container tự xử lý biến, tránh thay nhầm bởi Compose ở phía host.
- Nhận biết các lỗi do line ending CRLF, UTF-8 BOM, executable bit, case-sensitive filenames, quyền truy cập bind mounts và WSL 2/Docker Desktop file-sharing.
- Thực hành một stack Docker Compose **portable** dùng `alpine:3.20`, bind mount đường dẫn tương đối cùng named volume; kiểm tra trên Bash, PowerShell hoặc cmd mà không đổi YAML.
- Chẩn đoán lỗi mount nhầm, đường dẫn sai base, biến nội suy rỗng, shell command không chạy, exit code CI sai và Docker daemon từ xa.

Bài thuộc chương **Khác biệt nền tảng** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng dẫn sử dụng Docker Compose để khai báo/vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; tái tạo stack phát triển hoặc kiểm thử tích hợp, xử lý phụ thuộc, secrets, dữ liệu bền vững và các sự cố runtime. Phạm vi bài là **ứng dụng Linux containers bằng Docker Compose V2** được điều khiển từ nhiều hệ điều hành/shell. Windows containers có quy tắc filesystem/shell/volume riêng và được đề cập để phân biệt, không mặc định dùng các lệnh Linux cho Windows containers.

**Nguyên tắc:** một chuỗi như `./data` hay `$HOME` không có cùng nghĩa ở mọi **lớp xử lý**. Cần hỏi *ai đang diễn giải chuỗi này, ở máy nào, trước hay sau khi tạo container?*

## 1. Bốn lớp xử lý đường dẫn và câu lệnh

Một workflow Compose có ít nhất bốn môi trường:

```text
[1] Host shell (Bash / zsh / PowerShell / cmd / Git Bash)
     |
     |  Parse quotes, expand host env, nối dòng và arguments
     v
[2] Docker Compose CLI
     |
     |  Đọc -f, .env, nội suy ${...}, resolve relative paths,
     |  tạo cấu hình service, bind mounts, networks, volumes
     v
[3] Docker Engine daemon / Docker Desktop VM / remote host
     |
     |  Mount host paths, quản lý named volumes, tạo container
     v
[4] Container OS + process/shell
     |
     |  Linux: /bin/sh, /bin/bash nếu image có; Windows container:
     |  cmd hoặc PowerShell tùy image/entrypoint
     v
Ứng dụng chạy trong container, đọc /data hoặc /app/config
```

Khi nhìn thấy lỗi `no such file or directory`, câu hỏi đầu tiên không phải “Linux hay Windows sai?” mà là:

1. Lỗi xuất hiện **trước khi Compose tạo container** (shell quoting, file `-f` không tìm thấy)?
2. Compose đọc file được nhưng **bind source trên Docker daemon host** không tồn tại?
3. Container chạy, nhưng **file ở container path** không tồn tại hoặc bị mount che?
4. Container có file, nhưng **shell interpreter** không hiểu cú pháp hoặc file không có quyền thực thi?

### 1.1. Bảng đối chiếu các kiểu đường dẫn

| Ngữ cảnh | Ví dụ | Ai diễn giải? | Chú ý |
| --- | --- | --- | --- |
| Đường dẫn Linux host | `/home/dev/app/data` | Linux shell/Engine nếu daemon local. | Dấu `/`, case-sensitive theo filesystem thông thường. |
| Đường dẫn macOS host | `/Users/dev/app/data` | Shell macOS; Docker Desktop quản lý chia sẻ sang VM. | Host macOS không phải Linux container filesystem; file sharing/permissions có thể khác. |
| Đường dẫn Windows host | `C:\\Users\\dev\\app\\data` | PowerShell/cmd, Compose CLI Windows, Desktop backend. | Có **colon ổ đĩa**, backslash và dấu cách; dễ nhầm với mount short syntax. |
| Đường dẫn WSL Linux | `/home/dev/app/data` | Linux CLI trong distro WSL; backend/volume sharing phụ thuộc cấu hình. | Không phải `C:\\...`; cơ chế Docker Desktop WSL integration khác Docker VMM. |
| Windows drive trong WSL | `/mnt/c/Users/dev/app` | WSL Linux; truy cập filesystem Windows được mount. | Bind mount có thể chậm hơn Linux ext4, file watchers/permission khác. |
| Bind mount relative | `./data` | Compose resolve theo base/project directory phù hợp. | **Không** phải container path; tùy vị trí file Compose và các cờ CLI. |
| Named volume | `db_data` | Docker Engine tạo/quản lý storage. | Không phải thư mục `./db_data` trên host. |
| Container Linux path | `/var/lib/postgresql/data` | Linux container runtime/app. | Không dùng `C:\\...` làm target trong Linux container. |
| Container Windows path | `C:\\app\\data` | Windows container. | Không áp dụng nguyên cấu hình Linux image/mount target. |

### 1.2. Sơ đồ bind mount

```text
Máy dev (Windows/macOS/Linux)           Docker daemon host / VM
            |                                     |
  docker compose -f compose.yaml                  |
            |                                     |
  source: ./data --------------------------------> | host source được daemon hiểu
                                                  |
                                                  +-- bind mount -->
                                                       Linux container /app/data
```

Trường `target: /app/data` luôn là **đường dẫn trong Linux container** trong ví dụ này, bất kể lệnh `docker compose` được gọi từ Windows hay Linux. Nếu Docker CLI kết nối **remote daemon**, bind source phải truy cập được ở **máy Docker daemon**, không tự upload thư mục `./data` từ laptop.

## 2. Đường dẫn host khác đường dẫn container

### 2.1. Bind mount, named volume và thư mục ứng dụng

Đặt cạnh nhau:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      # Thư mục trên Docker host/desktop shared filesystem:
      - type: bind
        source: ./source
        target: /app/source
        read_only: true
        bind:
          create_host_path: false

      # Storage do Docker Engine quản lý:
      - type: volume
        source: app_data
        target: /app/data

volumes:
  app_data:
```

- `./source` là **relative bind path**; Compose tìm source với quy tắc project/base file.
- `/app/source` và `/app/data` là **container paths**, không đổi thành `C:\\app\\...` khi chạy Docker Desktop với Linux containers.
- `app_data` là logical **named volume**, không phải `./app_data` hay `C:\\app_data`.
- `create_host_path: false` làm Compose fail nếu bind source thiếu, tránh auto-create directory sai tên.
- `read_only: true` hạn chế container ghi lại thư mục source trên host.
- Source file/folder cần có sẵn **đúng kiểu** file hoặc directory khi dùng `create_host_path: false`.

### 2.2. Vì sao nên dùng relative path với slash `/`?

Khi repository được clone vào những vị trí khác nhau:

```text
Linux:   /home/alice/repos/demo/compose.yaml
macOS:   /Users/alice/dev/demo/compose.yaml
Windows: C:\Users\Alice\Projects\demo\compose.yaml
WSL:     /home/alice/demo/compose.yaml
```

Một dòng `source: ./source` có thể được Compose resolve tương ứng theo platform và directory chứa base Compose file. Không cần hardcode ổ đĩa hoặc home directory của developer khác vào repo.

Tuy nhiên, **portable syntax không đồng nghĩa portable file permissions/performance**: trên Windows NTFS, Docker Desktop và WSL, mode bits/file watcher có thể khác native Linux. Phải kiểm tra thực nghiệm trên môi trường sẽ chạy.

### 2.3. Cách phân biệt hai chuỗi dễ nhầm

```yaml
volumes:
  # Named volume:
  - app_data:/data

  # Bind mount tương đối:
  - ./app_data:/data
```

Hai dòng trên **không thể dùng cùng một lúc cho cùng mount target** theo mục đích thông thường; chúng đặt ra để so sánh. Chỉ thêm `./` đã thay đổi loại nguồn. Khi người học thấy `./app_data` trên host rỗng nhưng container có file trong `/data`, cần kiểm tra Docker đã gắn **named volume hay bind mount** qua `docker inspect .Mounts`, không tự kết luận bị mất dữ liệu.

### 2.4. Docker host không nhất thiết là máy gõ lệnh

```bash
docker context show
docker info
```

Nếu context trỏ remote Docker Engine, relative host bind mount có thể fail vì đường dẫn của máy CLI không tồn tại trên remote host. `docker compose config` có thể hiển thị source path đã resolve nhưng **không đảm bảo remote daemon có file đó**.

Với remote daemon, nên dùng container image chứa source/config cần thiết, named volume từ volume driver được quản trị, hoặc đồng bộ/tạo file đúng remote host qua quy trình deployment có kiểm soát. Đừng tự mở Docker socket hoặc chia sẻ filesystem nhạy cảm chỉ để “sửa nhanh” bind mount.

## 3. YAML, dấu nháy và đường dẫn có khoảng trắng

### 3.1. Vì sao long syntax rõ hơn short syntax trên Windows?

Short syntax dùng dấu hai chấm để tách `source:target[:mode]`:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - "./my data:/app/data:ro"
```

Cú pháp này ngắn gọn nhưng có thể khó đọc khi source chứa drive letter (`C:\\`), UNC path, dấu `:` hoặc nhiều dấu phân cách. Docker Compose có logic nhận biết Windows paths trong những trường hợp hỗ trợ, **không có nghĩa mọi chuỗi đều portable**.

Long syntax:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ./my data
        target: /app/data
        read_only: true
        bind:
          create_host_path: false
```

Long syntax tách rõ `source`, `target`, quyền và mount type, giảm nhầm lẫn với colon ổ đĩa. Cả hai ví dụ yêu cầu thư mục `my data` tồn tại trong thư mục base Compose tương ứng.

### 3.2. Dấu `:`, `#`, `[`, `{` và dấu cách trong YAML

Một số quy tắc an toàn:

- Chuỗi YAML có `: ` (colon + space), hoặc bắt đầu bằng `#`, `[`, `{` hay nhiều dấu cú pháp đặc biệt nên được **quote** đúng cách.
- Host path có khoảng trắng: dùng YAML scalar quote, ví dụ `source: "./Project Files/data"`. Không thể thay bằng cách thêm dấu `\\` trước space giống Bash tùy tiện.
- Trong YAML **double quotes**, backslash là escape introducer. Ví dụ `"C:\\temp\\data"` có thể bị YAML hiểu `\\t` là tab; với Windows path literal, dùng single quotes `'C:\\temp\\data'` hoặc biểu diễn forward slashes `C:/temp/data` khi backend hỗ trợ.
- Dấu `#` trong quoted string là ký tự dữ liệu, còn `#` ngoài quote trong ngữ cảnh comment phù hợp sẽ bắt đầu comment.
- Trong YAML, `"true"` là string; `true` có thể là boolean, quan trọng cho `environment` và port strings.

Ví dụ an toàn cho path tuyệt đối **Windows-only** khi gọi Windows Docker CLI:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: 'C:\Projects\Compose Lab\data'
        target: /app/data
        read_only: true
```

**Đây không phải cấu hình portable** cho Linux/macOS hoặc remote Linux daemon. Ưu tiên `source: ./data` trong repo dùng đa hệ điều hành.

### 3.3. Không nhầm escape trong YAML với escape trong shell host

Bảng ba lớp:

| Nơi viết | Dấu nháy có tác dụng ở đâu? | Ví dụ |
| --- | --- | --- |
| YAML `compose.yaml` | YAML parser của Compose. | `source: './my data'`. |
| Lệnh Bash trên host | Bash parse arguments. | `docker compose -f "./configs/compose dev.yaml" config`. |
| Lệnh PowerShell trên host | PowerShell parse arguments. | `docker compose -f '.\configs\compose dev.yaml' config`. |
| Lệnh `/bin/sh -c` trong Linux container | Shell bên trong container. | `command: ["/bin/sh","-c","echo hello"]`. |

Một dấu nháy dùng trong YAML **không tự trở thành dấu nháy của shell**, vì Compose đã parse file rồi truyền dữ liệu dưới dạng container args/mount config. Tương tự, dấu nháy PowerShell không được truyền nguyên vẹn như một phần tên file (trừ khi bạn cố ý escape để nó thành ký tự dữ liệu).

## 4. Đường dẫn tương đối khi dùng `-f` và file override

### 4.1. Quy tắc base Compose file

Ví dụ repository:

```text
repo/
├── compose.yaml
├── src/
│   └── app.py
├── config/
│   └── app.env
└── deployment/
    └── compose.ci.yaml
```

`compose.yaml`:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
    volumes:
      - ./src:/app/src:ro
```

`deployment/compose.ci.yaml`:

```yaml
services:
  app:
    env_file:
      - ./config/app.env
    volumes:
      - ./src:/app/src:ro
```

Khi chạy từ `repo/`:

```bash
docker compose -f compose.yaml -f deployment/compose.ci.yaml config
```

Docker Docs quy định **các relative paths trong các file ghép qua `-f` được resolve theo base Compose file**, tức **file được chỉ định đầu tiên**. Vì vậy `./config/app.env` trong override nói trên được tìm ở `repo/config/app.env`, **không phải** `repo/deployment/config/app.env`.

`build.dockerfile` lại có quy tắc riêng: đường dẫn Dockerfile thường được diễn giải **tương đối với build context**, ví dụ `context: .` và `dockerfile: Dockerfile` chọn `repo/Dockerfile`. Đừng đồng nhất cách resolve mọi trường path thành một quy tắc mù quáng.

### 4.2. Đảo thứ tự `-f` có thể đổi ý nghĩa

Hai lệnh **không tương đương**:

```bash
docker compose -f compose.yaml -f deployment/compose.ci.yaml config

docker compose -f deployment/compose.ci.yaml -f compose.yaml config
```

Ở lệnh thứ hai, file đầu là `deployment/compose.ci.yaml`, nên relative paths có thể resolve theo `deployment/`; đồng thời **thứ tự merge/override cũng thay đổi**. Nếu service build context hoặc bind source bị đổi, Compose có thể đọc nhầm thư mục hoặc tạo project khác ngoài ý muốn.

**Quy ước:** luôn dùng một base `compose.yaml` ổn định làm file `-f` đầu, sau đó mới các override environment. Chạy `docker compose ... config` để review kết quả trước `up`.

### 4.3. `--project-directory` và working directory

`--project-directory` cho phép chỉ định project working directory theo CLI; nó có thể ảnh hưởng cách Compose tìm `.env`, tên project và xử lý đường dẫn. Đừng cho rằng `cd` ở một thư mục bất kỳ luôn đủ để xác định project khi đã dùng `-f` với path khác.

Ví dụ:

```bash
docker compose \
  --project-directory ./repo \
  -f ./repo/compose.yaml \
  config
```

Cú pháp này chỉ có ý nghĩa nếu bạn đang ở **thư mục cha** chứa `repo`. Lựa chọn đơn giản hơn khi viết tài liệu cho nhiều hệ điều hành là chạy lệnh **từ repository root** và giữ một bộ `-f` rõ ràng, sau đó đối chiếu `config`.

### 4.4. Khi nào dùng `include` thay vì `-f`?

Theo Docker Docs, tính năng `include` cho phép đưa các Compose files/modules vào project với project directory riêng theo file included, giúp xử lý một số monorepo có paths theo từng thành phần. Nhưng semantics `include` **khác merge `-f`**, và cần phiên bản Compose hỗ trợ. Đừng thay hàng loạt `-f` bằng `include` chỉ để chữa một relative path khi chưa đọc cách scope, dependency và network merge.

Nguồn: [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) và [Compose include](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/).

## 5. `COMPOSE_FILE` và dấu phân cách theo platform

`COMPOSE_FILE` là biến môi trường của Compose CLI dùng để chỉ định một hay nhiều Compose files. Nó **khác** dấu colon `:` trong `source:target[:mode]` của mount và khác dấu phân cách câu lệnh của shell.

| Nơi chạy Compose CLI | Dấu phân cách `COMPOSE_FILE` mặc định | Ví dụ |
| --- | --- | --- |
| Linux/macOS | `:` | `compose.yaml:compose.dev.yaml` |
| Windows | `;` | `compose.yaml;compose.dev.yaml` |

**Platform của binary Compose mới quyết định default.** Git Bash trên Windows có thể gọi `docker.exe` của Windows, còn WSL Linux-native có thể gọi Linux CLI; đừng chỉ nhìn tên terminal để suy đoán.

Bash/zsh (Linux, macOS):

```bash
export COMPOSE_FILE='compose.yaml:compose.dev.yaml'
docker compose config --quiet
unset COMPOSE_FILE
```

PowerShell:

```powershell
$env:COMPOSE_FILE = 'compose.yaml;compose.dev.yaml'
docker compose config --quiet
Remove-Item Env:COMPOSE_FILE
```

`cmd.exe`:

```bat
set "COMPOSE_FILE=compose.yaml;compose.dev.yaml"
docker compose config --quiet
set COMPOSE_FILE=
```

`COMPOSE_PATH_SEPARATOR` cho phép tùy chỉnh dấu phân cách nhiều file, **không** thay syntax của volume. Trên Windows, dùng dấu `;` còn tránh nhầm với colon trong drive letter `C:\\...`.

**Cách dễ portable nhất** là bỏ hẳn `COMPOSE_FILE` cho workflow quan trọng và lặp global flag `-f`:

```text
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Dùng cùng câu lệnh trên cả Bash, PowerShell và cmd khi đứng tại repository root. Nó thể hiện thứ tự merge và tránh khác biệt separator. `-f` đặt trước subcommand `config`/`up`/`run`. Nếu file path có khoảng trắng, quote theo host shell.

Nguồn: [Docker Compose pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/).

## 6. Bash, PowerShell, cmd.exe và Git Bash: không trộn cú pháp

### 6.1. Bảng nhanh

| Thao tác | Bash/zsh | PowerShell 5.1/7 | cmd.exe |
| --- | --- | --- | --- |
| Thư mục hiện tại | `pwd` | `Get-Location` | `cd` |
| Chuyển vào path có space | `cd "/home/me/Compose Lab"` | `Set-Location 'C:\\Work\\Compose Lab'` | `cd /d "C:\\Work\\Compose Lab"` |
| Tạo thư mục | `mkdir -p input` | `New-Item -ItemType Directory -Force input` | `mkdir input` |
| Gán env trong phiên | `export TAG=dev` | `$env:TAG = 'dev'` | `set "TAG=dev"` |
| Xem env | `echo "$TAG"` | `$env:TAG` | `echo %TAG%` |
| Bỏ env | `unset TAG` | `Remove-Item Env:TAG` | `set TAG=` |
| Mã thoát lệnh Docker ngay trước | `$?` | `$LASTEXITCODE` | `%ERRORLEVEL%` |
| Không cấp TTY cho Compose run | `docker compose run --rm -T tests` | Lệnh giống nhau | Lệnh giống nhau |

PowerShell 5.1 **không** hỗ trợ toán tử `&&` như Bash/cmd; PowerShell 7 có pipeline chain operators, nhưng nếu đang viết script portable hãy kiểm tra `$LASTEXITCODE`. Trong PowerShell, `$?` là Boolean thành công của thao tác gần nhất, **không phải** mã thoát số nguyên của Docker CLI.

### 6.2. Nối dòng khác nhau

Bash:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
```

PowerShell: dùng **dấu backtick** (grave accent), biểu diễn bởi ký tự ở cuối mỗi dòng sau đây:

```powershell
docker compose `
  -f compose.yaml `
  -f compose.dev.yaml `
  config --quiet
```

Windows cmd.exe: dùng **caret**:

```bat
docker compose ^
  -f compose.yaml ^
  -f compose.dev.yaml ^
  config --quiet
```

Dấu nối dòng phải nằm ở cuối dòng, không có whitespace sau nó. Với PowerShell, backtick là ký tự escape và rất dễ bị hỏng khi copy/paste. Một dòng `docker compose -f compose.yaml -f compose.dev.yaml config --quiet` thường dễ dùng nhất.

### 6.3. Quoting file paths trong câu lệnh

Bash:

```bash
docker compose -f "./ops config/compose.yaml" config
```

PowerShell:

```powershell
docker compose -f '.\ops config\compose.yaml' config
```

cmd:

```bat
docker compose -f ".\ops config\compose.yaml" config
```

Trong cmd, dấu nháy đơn `'` không group argument giống Bash/PowerShell; dùng double quotes. Trong Bash/PowerShell, single quotes tạo literal string, còn double quotes có thể mở rộng biến; không trộn host shell quoting với YAML quoting.

### 6.4. Exit code đúng trong CI

Bash:

```bash
docker compose -f compose.yaml config --quiet
rc=$?
printf 'exit=%s\n' "$rc"
exit "$rc"
```

PowerShell:

```powershell
docker compose -f compose.yaml config --quiet
$rc = $LASTEXITCODE
Write-Host "exit=$rc"
exit $rc
```

Batch file cmd:

```bat
@echo off
docker compose -f compose.yaml config --quiet
set "RC=%ERRORLEVEL%"
echo exit=%RC%
exit /b %RC%
```

**Đọc mã thoát ngay sau lệnh muốn kiểm tra**. Đừng chạy lệnh khác rồi mới đọc `$?`, `$LASTEXITCODE` hoặc `%ERRORLEVEL%`. Trong cmd, `%ERRORLEVEL%` trong một block ngoặc được expand theo lúc parse, nên scripts phức tạp cần lưu ý delayed expansion.

### 6.5. Git Bash/MSYS2 có thể tự chuyển path arguments

Git Bash trên Windows có thể chạy shell POSIX nhưng gọi native `docker.exe` Windows. Khi đó MSYS path conversion có thể sửa một argument `/app/data` vốn là **Linux container path**:

```bash
docker compose exec -T app ls /app/data
```

Nếu xác nhận lỗi do path conversion trong phiên Git Bash tương ứng, thử **chỉ cho invocation cần thiết**:

```bash
MSYS_NO_PATHCONV=1 docker compose exec -T app ls /app/data
```

Không bật `MSYS_NO_PATHCONV` toàn cục một cách mù quáng vì chương trình Windows khác có thể cần chuyển đổi paths. Chuyển sang WSL Linux-native có thể giảm bẫy này, nhưng phải kiểm tra runtime/backend Docker đang được dùng.

### 6.6. Windows path ở PowerShell

```powershell
Set-Location 'C:\Work\Compose Lab'
docker compose -f compose.yaml config
```

Khi dùng Docker Desktop Linux mode, Compose/Docker Desktop có cơ chế chia sẻ Windows host files vào VM. Với remote Linux Docker Engine, path `C:\\Work\\...` trên laptop **không tự tồn tại** trên server. Ưu tiên relative paths, test image chứa artifacts hoặc quy trình đồng bộ/volume driver thích hợp.

## 7. Host shell khác shell bên trong container

### 7.1. `command` không tự hiểu `&&`, pipe hay `$VAR`

Theo Compose Specification, `services.<service>.command` **không tự chạy trong ngữ cảnh shell Dockerfile**. Ví dụ dễ sai:

```yaml
services:
  app:
    image: alpine:3.20
    command: "echo first && echo second"
```

Không nên kỳ vọng `&&` chạy như Bash. Nếu muốn các toán tử shell, hãy gọi shell **bên trong container**:

```yaml
services:
  app:
    image: alpine:3.20
    command:
      - /bin/sh
      - -ec
      - |
          echo first
          echo second
```

`-c` thực thi chuỗi lệnh; `-e` giúp fail on error trong các trường hợp phù hợp nhưng không thay thế kiểm soát exit status của script phức tạp. Với server lâu dài, cân nhắc `exec app-binary` cuối shell script để PID 1 nhận signals đúng.

Dạng exec-list ít phụ thuộc shell:

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
```

Mỗi phần tử là một argument; không tự có shell expansion, pipes hoặc glob. Nếu cần nội suy từ container environment, phải gọi shell phù hợp hoặc để binary tự nhận biến.

### 7.2. Host PowerShell không biến Linux container thành PowerShell

`alpine:3.20` có BusyBox `/bin/sh`, không nhất thiết có Bash hoặc PowerShell. Script POSIX:

```sh
#!/bin/sh
set -eu
test -f /workspace/input/message.txt
printf '%s\n' "ok"
```

có thể chạy **trong Linux container** dù Compose được gọi từ PowerShell. Cú pháp Bash riêng như `[[ ]]`, arrays, process substitution, `source` không portable đến mọi `/bin/sh`.

Windows containers là môi trường khác:

| Tiêu chí | Linux container | Windows container |
| --- | --- | --- |
| Path target | `/app/data` | Ví dụ `C:\\app\\data`. |
| Shell | `/bin/sh`, Bash nếu image có. | cmd/PowerShell theo image. |
| Script | `.sh`, LF, executable bit/shebang. | `.cmd`, `.ps1` hoặc executable Windows. |
| Filesystem | Linux mode/UID/GID, case-sensitive thường gặp. | NTFS/ACL và path semantics khác. |
| Image | `alpine:3.20`, `nginx:stable-alpine`. | Windows image phù hợp host/runtime. |

Một image `alpine` đòi Linux containers mode; không chạy được chỉ vì host là Windows đang ở **Windows containers mode**.

### 7.3. Healthcheck dùng shell của container nếu chọn `CMD-SHELL`

```yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
```

`CMD` gọi binary trực tiếp, ít phụ thuộc shell. Nếu dùng:

```yaml
healthcheck:
  test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
```

thì shell **trong container** phải hỗ trợ pipe và image phải có `grep`. Nó không chạy bằng PowerShell host.

## 8. Compose interpolation `${VAR}` và escaping `$$`

### 8.1. Hai pha mở rộng biến

```yaml
services:
  inspector:
    image: alpine:3.20
    environment:
      MESSAGE: ${MESSAGE:-hello-from-compose}
    command:
      - /bin/sh
      - -ec
      - |
          printf 'MESSAGE=%s\n' "$$MESSAGE"
```

- Trước khi tạo container, Compose nội suy `${MESSAGE:-hello-from-compose}` theo host shell/`.env`/`--env-file`.
- Container nhận `MESSAGE` trong environment.
- `$$MESSAGE` trong Compose value được biến thành literal `$MESSAGE`, tránh nội suy giá trị host lần nữa.
- `/bin/sh` bên trong container thực thi, expand `$MESSAGE` theo **environment container**.

Nếu viết một dấu `$MESSAGE` ở YAML value thay vì `$$MESSAGE`, Compose có thể xử lý ở phía host trước khi lệnh đến container. Khi debug hãy xem `docker compose config`, nhưng tránh in secrets thật lên console.

### 8.2. Các dạng cần nhớ

| Compose expression | Nghĩa |
| --- | --- |
| `${VAR}` | Nội suy giá trị VAR. |
| `${VAR:-fallback}` | Fallback nếu unset hoặc empty. |
| `${VAR-fallback}` | Fallback khi unset, giữ empty. |
| `${VAR:?message}` | Fail nếu unset hoặc empty. |
| `${VAR?message}` | Fail nếu unset, cho phép empty. |
| `$$VAR` | Giữ dấu `$` literal cho tầng sau. |

Với bind source bắt buộc khai báo:

```yaml
services:
  app:
    image: alpine:3.20
    volumes:
      - type: bind
        source: ${HOST_DATA_DIR:?Set HOST_DATA_DIR}
        target: /data
        bind:
          create_host_path: false
```

Biến `HOST_DATA_DIR` phải đến từ môi trường **Compose CLI** hoặc env interpolation source, không phải chỉ từ environment trong container sau khi container đã tạo.

### 8.3. Ba loại env file không được đánh đồng

- `.env` mặc định và `--env-file`: nguồn để **Compose CLI nội suy** model.
- `services.app.env_file`: đưa biến vào **environment container**.
- `services.app.environment`: xác định/override biến container, có thể dùng Compose interpolation.

Ví dụ:

```yaml
services:
  app:
    image: alpine:3.20
    env_file:
      - ./config/app.env
    environment:
      APP_MODE: ${APP_MODE:-development}
```

Không kỳ vọng đặt `HOST_DATA_DIR` chỉ trong `services.app.env_file` làm Compose sẵn biến để resolve `volumes.source` ở pha trước. Dùng host shell, default `.env`, hoặc `--env-file` và kiểm tra `config`/`config --environment`.

Các lệnh gán biến:

```bash
# Bash / zsh:
export MESSAGE='hello'
docker compose config --environment
unset MESSAGE
```

```powershell
# PowerShell:
$env:MESSAGE = 'hello'
docker compose config --environment
Remove-Item Env:MESSAGE
```

```bat
REM cmd.exe:
set "MESSAGE=hello"
docker compose config --environment
set MESSAGE=
```

`config --environment` có thể in interpolation values; không sử dụng với secrets thật hoặc trong public CI logs.

### 8.4. `.env` không phải Bash script

Theo Docker Docs:

- Blank lines và comment lines được bỏ qua.
- Unquoted/double-quoted values có interpolation; single-quoted values giữ literal.
- Dấu `#` trong unquoted value có thể là comment khi sau khoảng trắng; trong quoted string là ký tự dữ liệu.
- Double quotes có thể có escape `\\n`, `\\t`.
- `.env` thường dùng `KEY=value`, không mặc định hỗ trợ mọi cú pháp như Bash `export`/loop/function.
- `.env` không phải secret vault.

Ví dụ:

```dotenv
APP_MODE=development
HOST_DATA_DIR=./input
WELCOME="Hello world"
PATTERN='${LITERAL_TEXT}'
```

Nếu biến chứa Windows absolute path hoặc space, phải kiểm tra output `docker compose config` để chắc chắn đường dẫn/giá trị cuối đúng. Tránh hardcode password vào `.env.example`.

Nguồn: [Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) và [Environment variables](https://docs.docker.com/compose/how-tos/environment-variables/).

## 9. Line endings, BOM, execute bit và case sensitivity

### 9.1. CRLF và shebang Linux

Linux scripts thường dùng LF (`\\n`), còn nhiều Windows editors tạo CRLF (`\\r\\n`). Một file `start.sh` chứa:

```sh
#!/bin/sh
echo hello
```

nếu bị lưu CRLF, ký tự `\\r` có thể lọt vào shebang khiến Linux báo lỗi `/bin/sh^M: bad interpreter` hoặc `no such file or directory`. Compose YAML có thể parse CRLF bình thường nhưng **không chứng minh script mount vào container sẽ chạy tốt**.

Chỉ chuyển đổi **text scripts đã xác minh**; không chạy lệnh đổi CRLF hàng loạt trên binary, database dumps hay secrets.

### 9.2. Git attributes cho nguồn Linux containers

Ví dụ đề xuất:

```gitattributes
*.yaml text eol=lf
*.yml text eol=lf
*.sh text eol=lf
Dockerfile text eol=lf
*.env.example text eol=lf

*.bat text eol=crlf
*.cmd text eol=crlf

*.png binary
*.jpg binary
```

Cấu hình này cần được review theo repository và ngôn ngữ thực tế; không tự normalize toàn bộ project khi đang có file khác được team quản lý.

### 9.3. UTF-8 BOM

PowerShell 5.1 với `Set-Content -Encoding UTF8` có thể tạo UTF-8 BOM; PowerShell 7 có UTF-8 no-BOM behavior/options khác. BOM có thể làm parser/interpreter cũ xử lý sai token đầu tiên, nhất là `#!` hoặc tên biến env. Chọn **UTF-8 không BOM** cho YAML, `.env`, shell scripts khi có thể và kiểm tra encoding trong editor/CI.

Lab sau đây chỉ dùng ASCII trong file `message.txt` nên PowerShell 5.1 có thể dùng `-Encoding ascii` khi tạo file mà không gặp BOM.

### 9.4. Executable bit và Windows bind mount

Một script `entrypoint.sh` dù có LF vẫn có thể fail `Permission denied` nếu thiếu quyền execute trên Linux. Những phương án đúng:

- Set executable bit trong Git và xây image từ source đã chuẩn hóa.
- Dockerfile `COPY --chmod=0755 entrypoint.sh /usr/local/bin/entrypoint.sh` khi builder hỗ trợ.
- Chạy tường minh `sh /path/entrypoint.sh` nếu file readable và không cần execute trực tiếp.

Không giải quyết bằng `chmod 777`. Bind mount trên NTFS/WSL/macOS có quyền file mapping khác native Linux, nên với CI/prod nên đóng gói script vào image và định nghĩa permission khi build.

### 9.5. Tên file phân biệt hoa/thường và symlinks

`Config.yaml` khác `config.yaml` trên Linux filesystem thường gặp; trên Windows/macOS default filesystems có thể không phân biệt, tùy cấu hình và path. Vì thế tên trong `-f`, `env_file`, build `COPY` và code nên **khớp chính xác case**.

Symlink host có thể trỏ ra ngoài repository hoặc tới path không được Docker Desktop chia sẻ/remote daemon không có; luôn xác minh resolved target và security policy trước khi mount.

## 10. Docker Desktop, WSL 2, Docker VMM và daemon từ xa

### 10.1. Cùng Windows host nhưng có nhiều tổ hợp thực thi

Không thể viết “Trên Windows luôn đổi `C:\\` thành `/mnt/c`” rồi coi như đúng trong mọi tình huống.

| Cách chạy | Shell/CLI thường gặp | Nguồn bind mount | Điểm cần quan sát |
| --- | --- | --- | --- |
| Docker Desktop, PowerShell Windows | `docker.exe` Windows | `C:\\Projects\\...` hoặc relative path Windows do Desktop chuyển qua VM. | Desktop file sharing, NTFS permissions, line endings. |
| Docker Desktop WSL 2 backend + WSL integration | Docker CLI trong Linux distro | `/home/user/project` hoặc `/mnt/c/...`. | Linux filesystem thường nhanh hơn, hỗ trợ inotify tốt hơn. |
| Docker Desktop dùng Docker VMM qua WSL interop | Có thể chạy Windows `docker.exe` từ WSL distro. | Theo tài liệu Docker VMM, bind mounts từ WSL có thể bị giới hạn vào Windows drives `/mnt/c/...`; `/home/...` trong distro có thể bị từ chối. | Phân biệt Docker VMM với backend WSL 2 integration. |
| Linux Engine native | Docker CLI Linux | `/home/...`, `/srv/...` trên chính host Engine. | UID/GID, Linux permissions, SELinux/AppArmor. |
| Mac Docker Desktop | Docker CLI macOS | `/Users/...`, Desktop chia sẻ sang Linux VM. | File sharing, case sensitivity, performance. |
| Remote Docker context | CLI bất kỳ platform | **Path trên daemon host đích**. | Không tự đồng bộ source từ máy client. |

Vì backend Docker Desktop có thể đổi theo phiên bản/cấu hình, **hãy xác nhận Docker Desktop engine mode, CLI binary, Docker context và nơi source thực sự nằm** trước khi áp dụng mẹo từ một môi trường khác.

### 10.2. WSL 2 integration: source đặt ở Linux filesystem

Trong cấu hình Docker Desktop WSL 2 backend hỗ trợ WSL integration, Docker Docs khuyên để source code cần bind-mount nằm trong **Linux filesystem của distro**, chẳng hạn:

```text
/home/developer/projects/demo
```

thay vì:

```text
/mnt/c/Users/Developer/projects/demo
```

Lý do chính:

- File access thường nhanh hơn từ Linux filesystem.
- Linux file-change events/inotify thường hoạt động tốt hơn; ứng dụng hot reload dựa vào watcher có thể không nhận đúng thay đổi trên Windows mounted drives.
- Linux file permissions dễ dự đoán hơn khi build/run Linux containers.

Đây là **khuyến nghị có điều kiện theo backend**. Nếu Docker Desktop đang dùng Docker VMM và gọi Windows `docker.exe` qua WSL interop, theo tài liệu Docker VMM hiện hành, bind mount một path `/home/...` trong distro có thể bị từ chối và yêu cầu source ở Windows drive; trong trường hợp đó không ép theo quy tắc “luôn dùng /home”, mà đọc log/Docs chính xác cho backend đã chọn.

### 10.3. Giới hạn từ Docker VMM qua WSL interop

Một lỗi ví dụ khi dùng Docker VMM có thể nói rằng source `/home/user/app` nằm trong WSL distro và Docker VMM hiện chỉ cho bind mount từ Windows drives (ví dụ `/mnt/c`).

Điều này **không chứng minh Docker Compose không hỗ trợ WSL**. Nó là giới hạn của backend/đường gọi CLI cụ thể. Giải pháp tùy môi trường có thể là:

- Dùng source trên Windows drive khi Docker VMM yêu cầu và gọi Docker CLI tương thích.
- Nếu cần Linux filesystem/inotify performance, xem lại khả năng sử dụng Docker Desktop WSL 2 backend có integration phù hợp theo chính sách.
- Với CI/prod, **đóng gói source vào image** thay vì bind mount working tree workstation.
- Không tạo symlink/giải pháp mount host path vượt giới hạn backend hoặc thay Docker system paths không được hỗ trợ.

Nguồn: [Docker Docs — WSL 2 best practices](https://docs.docker.com/desktop/features/wsl/best-practices/) và [Docker Desktop WSL/Docker VMM](https://docs.docker.com/desktop/features/wsl/).

### 10.4. Linux Engine native: quyền file là một vấn đề khác

Trên Linux native, một bind source có thể tồn tại đúng nhưng container `uid=10001` không ghi được vì owner/mode/ACL hoặc SELinux. Đây không phải lỗi `C:\\` hay `/mnt/c`.

Nếu cần kiểm tra:

```bash
docker context show
docker compose config
docker compose ps -a
docker compose exec -T app id
docker compose exec -T app ls -ldn /data
```

Chỉ chạy `exec` khi service `app` có container đang running và image có các công cụ cần thiết. Không dùng `chmod -R 777` hoặc `privileged: true` như cách sửa chung cho “lỗi Windows/Linux”.

### 10.5. Docker Desktop file sharing không giống path của remote daemon

Khi Docker Desktop chạy local, nó quản lý cách chia sẻ host directories vào Linux VM. Với **remote Docker Engine**, Docker CLI gửi yêu cầu tạo bind mount; daemon cần nhìn thấy source path **trên chính remote host**.

Ví dụ PowerShell laptop có:

```text
C:\Projects\demo\input\message.txt
```

nhưng Docker daemon ở Linux server:

```text
/srv/app/demo/...
```

Một Compose model chạy từ laptop và tham chiếu `./input` có thể không tạo được bind mount tương ứng trên server vì file không ở đó. Đừng coi `docker compose config --quiet` pass là chứng minh source đã tới server.

### 10.6. Hiệu năng file sharing và data bền vững

- Source code/edit-hot-reload dev: bind mounts có ích, nhưng file watcher/performance khác OS.
- Database production: thường ưu tiên named volumes hoặc managed storage phù hợp, không bind mount vào thư mục source code trên Windows desktop chỉ vì tiện.
- Secrets/configuration: tránh mount cả home directory/credentials host vào container; dùng `secrets`/`configs` hoặc image build pipeline phù hợp.
- Logs/test artifacts: nếu cần đưa ra host, mount đúng thư mục artifact và xác nhận quyền/EOL, không ghi file nhạy cảm sang workspace không được bảo vệ.
- CI đa nền tảng: build image/test container độc lập host filesystem khi có thể; pin dependencies và cho output artifacts qua cơ chế runner.

## 11. Lab portable: một Compose YAML, chạy được từ Bash hoặc PowerShell

Mục tiêu: dùng **một file `compose.yaml`** duy nhất, không hardcode `C:\\`/`/home`, cho Linux container đọc file host và ghi vào named volume. Các lệnh tạo input là phần **duy nhất khác nhau giữa shells**.

### 11.1. Điều kiện và cấu trúc

Yêu cầu:

- Docker Engine/Desktop có Linux containers, Compose V2.
- Có thể pull `alpine:3.20`.
- Docker context local phù hợp với source bind mount (không dùng remote daemon chưa có dữ liệu).
- Có quyền tạo thư mục `input` trong workspace và Docker file sharing cho đường dẫn đó.
- Không dùng password, dữ liệu thật hoặc volume chung production.

```text
portable-path-lab/
├── compose.yaml
└── input/
    └── message.txt
```

### 11.2. File `compose.yaml`

```yaml
name: portable-path-lab

services:
  inspector:
    image: alpine:3.20
    working_dir: /workspace
    environment:
      LAB_TEXT: ${LAB_TEXT:-hello-from-compose}
    volumes:
      - type: bind
        source: ./input
        target: /workspace/input
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: results
        target: /workspace/output
    command:
      - /bin/sh
      - -ec
      - |
          printf 'working_dir=%s\n' "$$PWD"
          printf 'LAB_TEXT=%s\n' "$$LAB_TEXT"
          cat /workspace/input/message.txt
          printf 'value=%s\n' "$$LAB_TEXT" > /workspace/output/result.txt
          cat /workspace/output/result.txt

volumes:
  results:
```

**Phân tích từng lựa chọn:**

1. `source: ./input` là relative bind path, Compose tự resolve theo base Compose file trên mỗi platform phù hợp.
2. `target: /workspace/input` là **Linux container path**; luôn có slash `/`, kể cả khi chạy từ Windows PowerShell.
3. `create_host_path: false` giúp báo lỗi rõ ràng khi source thiếu, tránh tự tạo sai thư mục.
4. `read_only: true` tránh container sửa dữ liệu input trên host.
5. `results:/workspace/output` là named volume Docker-managed, không trỏ tới thư mục `./results`.
6. `LAB_TEXT` được Compose nội suy từ host shell hoặc default.
7. `$$LAB_TEXT` và `$$PWD` cần được Compose giữ lại literal `$LAB_TEXT`/`$PWD` để `/bin/sh` **bên trong container** expand.
8. `/bin/sh -ec` chạy các câu lệnh trong shell Linux, độc lập host PowerShell/Bash.
9. `printf`/`cat` là công cụ chuẩn có trong Alpine image dùng ở lab.
10. Không có `ports` và `privileged`; lab không public bất kỳ service nào.

### 11.3. Tạo `input/message.txt` trên Bash

Trên Linux/macOS/WSL shell (nếu backend tương ứng hỗ trợ bind path):

```bash
mkdir -p input
printf 'portable hello\n' > input/message.txt
```

Nếu hiện đang ở repository con hoặc thư mục khác, phải `cd` vào `portable-path-lab` **trước** khi tạo file. Không cần `sudo` để tạo file trong workspace cá nhân.

### 11.4. Tạo input trên PowerShell

Trên Windows PowerShell 5.1/7:

```powershell
New-Item -ItemType Directory -Path input -Force | Out-Null
Set-Content -Path input/message.txt -Value 'portable hello' -Encoding ascii
```

Sử dụng `-Encoding ascii` ở đây vì sample chỉ có ký tự ASCII, giúp tránh khác biệt UTF-8 BOM của PowerShell 5.1. Nếu dự án thật cần tiếng Việt, hãy dùng UTF-8 **không BOM** qua công cụ/editor hỗ trợ; không chuyển text Unicode thành ASCII vì sẽ mất ký tự.

### 11.5. Tạo input trên cmd.exe

```bat
if not exist input mkdir input
echo portable hello>input\message.txt
```

Dùng đường dẫn Windows `input\\message.txt` ở lệnh **host cmd**, nhưng YAML vẫn giữ `source: ./input` và Linux container vẫn đọc `/workspace/input/message.txt`. Không copy dấu `\\` host vào target container.

### 11.6. Kiểm tra Compose trước khi chạy

Lệnh chung cho mọi shell:

```text
docker compose version
docker context show
docker compose config --quiet
docker compose config
```

Xác nhận trong resolved model:

- `inspector.volumes` có `type: bind` với source là thư mục `input` thực tế và target `/workspace/input`.
- Mount thứ hai là `type: volume`, target `/workspace/output`.
- `LAB_TEXT` có giá trị default hoặc env override bạn đã chọn.
- Command sau Compose interpolation chứa dấu `$LAB_TEXT` literal mà shell container sẽ expand.
- Không có host-published ports, không có secret thật.

**Nếu `config --quiet` pass nhưng `up`/`run` vẫn lỗi mount**, đó có thể là backend file-sharing, host source không tồn tại ở daemon, quyền truy cập hoặc cài đặt Docker Desktop. Validation tĩnh không thể xác nhận mọi runtime điều kiện.

### 11.7. Chạy test một lần qua one-off container

Lệnh chung:

```text
docker compose run --rm -T inspector
```

Kỳ vọng output có các dòng tương tự:

```text
working_dir=/workspace
LAB_TEXT=hello-from-compose
portable hello
value=hello-from-compose
```

Nếu đã đặt `LAB_TEXT` ở host, output sẽ là giá trị đó. `--rm` xóa **one-off container**, nhưng **không xóa named volume** `results`. Vì thế file `/workspace/output/result.txt` vẫn có thể được đọc trong lượt `run` tiếp theo.

### 11.8. Kiểm tra kết quả còn trong named volume

```text
docker compose run --rm -T inspector cat /workspace/output/result.txt
```

Lệnh sau tên service `inspector` override `command` của service cho một lượt run; nó không gọi shell, chỉ chạy `cat` trực tiếp. File result phải còn trong volume `results` nếu cùng Docker project/context và volume chưa bị xóa.

Nếu chuyển sang một project name khác, có thể thấy **một named volume khác** (project-scoped) và file không còn xuất hiện. Đó không có nghĩa Compose làm mất file; hãy kiểm tra project name và `docker compose volumes`.

### 11.9. Chạy với biến môi trường khác nhau

Bash:

```bash
export LAB_TEXT='from-bash'
docker compose run --rm -T inspector
unset LAB_TEXT
```

PowerShell:

```powershell
$env:LAB_TEXT = 'from-powershell'
docker compose run --rm -T inspector
Remove-Item Env:LAB_TEXT
```

cmd.exe:

```bat
set "LAB_TEXT=from-cmd"
docker compose run --rm -T inspector
set LAB_TEXT=
```

Cả ba cách chỉ thay **host env source của Compose interpolation**, YAML và Linux container command **không đổi**. Sau một lượt run, mở `docker compose config` để biết value đã nội suy, và nhớ bỏ biến host nếu tiếp tục làm project khác.

### 11.10. Thử đổi directory để tự thấy lỗi path

**Chỉ trên project lab**, sau khi chạy thành công:

1. Đổi tên folder `input` sang `input-old` trên host.
2. Chạy lại `docker compose run --rm -T inspector`.
3. Với `create_host_path: false`, kỳ vọng Compose/daemon báo source không tồn tại hoặc mount fail thay vì tạo thư mục rỗng.
4. Đổi tên `input-old` trở lại `input`.
5. Chạy lại để xác nhận hoạt động.

Không áp dụng thao tác đổi tên source vào project có database hoặc dữ liệu quan trọng. Nếu chạy remote Docker Engine, kiểm tra source ở daemon host thay vì chỉ trên workstation.

### 11.11. Kết thúc và dọn lab

```text
docker compose down
```

`down` mặc định giữ named volume `results`. Nếu **chủ động muốn xóa dữ liệu thử của đúng lab disposable** và đã xác minh context/project, có thể dùng:

```text
docker compose down -v
```

**Cảnh báo:** `-v` có thể xóa named volumes của project. Không dùng `down -v` hoặc `docker volume prune` trên project giữ database hoặc secrets thật chỉ để thử khác biệt path.

## 12. Runbook chẩn đoán lỗi đa hệ điều hành

### 12.1. Kiểm tra từ ngoài vào trong

```text
Host shell parse arguments đúng?
            |
            v
Compose chọn đúng -f, project, .env, profile?
            |
            v
Compose resolve source/target/build context đúng?
            |
            v
Docker Engine thấy host path và có quyền mount?
            |
            v
Container có shell, file và permissions thích hợp?
            |
            v
Ứng dụng đọc/ghi đúng đường dẫn, trả exit code đúng?
```

Trước khi thử sửa, ghi lại `docker context show`, `docker compose version`, working directory và bộ `-f` thực tế. Sau đó dùng `docker compose config --quiet`, `docker compose config` và logs/runtime error. Không xóa volumes hoặc đổi quyền toàn thư mục chỉ vì một thông điệp “file not found”.

### 12.2. Bảng nguyên nhân — bằng chứng — cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Compose không tìm thấy YAML | Sai thư mục hoặc tên file/case, quote path sai. | `pwd`/`Get-Location`/`cd`, dùng `-f` tường minh. |
| `COMPOSE_FILE` chỉ nạp một file | Dùng colon trên Windows hoặc semicolon trên Linux/macOS. | Chọn dấu theo platform Compose CLI, hoặc lặp `-f`. |
| Đường dẫn sai khi đổi thứ tự hai `-f` | Base file đầu thay đổi, đồng thời thứ tự merge khác. | Cố định base `compose.yaml` đầu; đọc `config`. |
| Windows bind source `C:\\...` bị parse lỗi | Drive colon, quote hoặc backend khác dự kiến. | Dùng long syntax `type: bind` và `source: ./dir` khi có thể. |
| YAML báo invalid escape | Double quote path Windows chứa `\\t` hoặc `\\n`. | YAML single quotes/relative path với slash; xem resolved config. |
| Host folder tên `app.conf` nhưng muốn mount file | Short bind tự tạo directory vì file nguồn thiếu. | Tạo file thật, long syntax `create_host_path: false`. |
| Bind mount thiếu source dù laptop có file | Docker context đang trỏ remote daemon. | Source phải tồn tại ở daemon host hoặc build vào image. |
| WSL2 `/home` không bind được | Docker VMM qua WSL interop có giới hạn khác WSL2 backend. | Xác định backend; dùng Windows drive hoặc backend phù hợp. |
| Hot reload không thấy file change trên WSL | Source ở `/mnt/c`/Windows filesystem, inotify/performance khác. | Với WSL2 integration phù hợp, ưu tiên Linux filesystem; kiểm tra backend. |
| Git Bash làm hỏng path `/app/data` | MSYS path conversion sang Windows executable. | Thử `MSYS_NO_PATHCONV=1` cho một lệnh hoặc WSL. |
| `/bin/bash: not found` | Linux image không cài Bash (Alpine mặc định có sh). | Dùng `/bin/sh` POSIX hoặc image có Bash. |
| `command` với `&&` không chạy như mong đợi | Compose command không tự chạy qua shell. | `["/bin/sh","-c","cmd1 && cmd2"]`. |
| `/bin/sh^M: bad interpreter` | Shell script được lưu CRLF. | Chuyển đúng text script sang LF, dùng `.gitattributes`. |
| `entrypoint.sh: Permission denied` | Thiếu bit execute hoặc host mount permission. | Đặt executable bit khi build/Git, hoặc gọi `sh script` nếu đúng. |
| PowerShell 5.1 không hiểu `&&` | Cú pháp từ Bash/PowerShell 7. | Dùng `if ($LASTEXITCODE -eq 0)`. |
| cmd không hiểu `$env:TAG` | Đó là cú pháp PowerShell. | Dùng `set "TAG=value"` và `%TAG%`. |
| Container thấy `HOME` của host sai ý | Compose đã nội suy một dấu `$` trước khi container chạy. | Dùng `$$HOME` để giữ literal dollar cho container shell. |
| Biến trong `services.app.env_file` không đổi bind source | Nhầm container environment với Compose interpolation. | Dùng host env/`.env`/`--env-file` cho source interpolation. |
| `config --quiet` pass, `run` fail | Runtime mount, image, permission, filesystem hoặc source daemon host lỗi. | `docker context show`, runtime error/log, kiểm tra mounts. |
| `Config.yaml` chạy Windows nhưng fail Linux | Case sensitivity khác nhau. | Sửa chính xác case trong Git/file refs. |
| File output không xuất hiện ở `./results` | Đang dùng named volume `results`, không phải bind mount. | Kiểm tra `docker compose volumes`, đọc target trong container. |
| Cùng data nhưng chạy hai project thấy khác | Project-scoped named volume khác tên. | Xem `-p`, `COMPOSE_PROJECT_NAME` và Docker context. |
| PowerShell set UTF8 file nhưng script bị lỗi token đầu | UTF-8 BOM có thể gây lỗi với parser/interpreter. | Chọn UTF-8 no-BOM, kiểm tra bytes/EOL. |
| Docker image Windows không chạy trên Linux mode | Image/OS container không tương thích Engine. | Chọn đúng image/runtime, không sửa shell path để né lỗi OS. |

### 12.3. Kiểm tra resolved model có mục tiêu

```text
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
```

Quan sát `volumes.type/source/target`, `build.context/dockerfile`, `env_file`, `environment`, `command/entrypoint`, `ports` và project name. `config --quiet` chỉ validate **tĩnh**; không chứng minh bind path tồn tại trên daemon hoặc process có quyền đọc/ghi.

`docker compose config --environment` hữu ích để xem biến interpolation đang dùng, **nhưng không được để secrets thật bị in ra console/CI logs**.

## 13. CI portable: để wrapper shell chịu trách nhiệm hệ điều hành

### 13.1. Tách Compose model với script host

Nên giữ `compose.yaml` trung lập:

- Bind source tương đối, target Linux container tường minh.
- `command` exec-list hoặc shell container explicit, không dùng cú pháp PowerShell host.
- `-f` lặp thay vì `COMPOSE_FILE` có delimiter phụ thuộc OS.
- Biến cần nội suy được cung cấp từ CI host shell hoặc env file chuẩn.
- Tên project riêng khi nhiều jobs chia sẻ Docker daemon.
- Mã thoát test được bảo toàn, cleanup có kiểm soát.

### 13.2. Bash CI sample

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# CI thật phải cấp ID duy nhất nếu jobs chạy song song.
project="ci_paths_${CI_JOB_ID:-local}"

cleanup() {
  rc=$?
  docker compose -p "$project" -f compose.yaml down --remove-orphans || true
  exit "$rc"
}
trap cleanup EXIT

docker compose -p "$project" -f compose.yaml config --quiet
docker compose -p "$project" -f compose.yaml run --rm -T inspector
```

Đoạn trên giữ mã lỗi test vì `EXIT` trap lưu `rc=$?` trước khi cleanup. `|| true` chỉ dùng trong cleanup, **không** che lệnh kiểm thử chính. Không để hai CI jobs cùng fallback `ci_paths_local` trên một daemon shared.

### 13.3. PowerShell CI sample

```powershell
if ([string]::IsNullOrWhiteSpace($env:CI_JOB_ID)) {
    throw 'CI_JOB_ID is required for parallel CI jobs'
}

$project = 'ci_paths_' + $env:CI_JOB_ID

docker compose -p $project -f compose.yaml config --quiet
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

docker compose -p $project -f compose.yaml run --rm -T inspector
$testExitCode = $LASTEXITCODE

docker compose -p $project -f compose.yaml down --remove-orphans
exit $testExitCode
```

Mẫu giữ exit code từ `run` thay vì dùng exit code `down`. Trong pipeline thực có nhiều bước/phải cleanup khi `config` fail, dùng `try`/`finally` và biến trạng thái theo chính sách CI nhưng phải chắc chắn không xóa project của job khác.

### 13.4. Lưu logs và exit code

Bash:

```bash
set -o pipefail
docker compose run --rm -T inspector 2>&1 | tee test.log
```

Không có `pipefail`, mã thoát pipeline có thể là của `tee`. Với PowerShell, behavior native-command pipelines khác nhau giữa phiên bản; cách dễ audit là lưu `$LASTEXITCODE` **ngay sau invocation Docker** trước khi chạy công cụ logs/artifacts khác.

Không dùng `down -v` như cleanup mặc định trên host chứa dữ liệu thật. Named volumes thường được giữ bởi `down`; chỉ xóa theo đúng policy/project test disposable đã xác minh.

## 14. Bài tập tự đánh giá

### Câu 1 — Target Linux có đổi khi chạy PowerShell không?

`source: ./input`, `target: /workspace/input` và image Alpine chạy từ Windows PowerShell.

**Đáp án:** Không đổi target. Compose resolve source theo platform/backend, còn target là đường dẫn **trong Linux container**.

### Câu 2 — Chọn dấu trong `COMPOSE_FILE`

Trên Windows Compose CLI, bạn ghi `compose.yaml:compose.dev.yaml`.

**Đáp án:** Mặc định Windows dùng semicolon `;`. Linux/macOS dùng colon `:`. Dùng `-f` lặp là cách tránh khác biệt delimiter rõ ràng hơn.

### Câu 3 — File override nằm ở thư mục con

`repo/compose.yaml` đứng đầu, override `repo/deploy/compose.dev.yaml` chứa `env_file: ./config/app.env`.

**Đáp án:** Relative path trong override được resolve theo **base Compose file đầu**, tức `repo/config/app.env` theo quy tắc merge `-f`.

### Câu 4 — Vì sao `C:\\...` trong short syntax dễ lỗi?

**Đáp án:** Colon ổ đĩa và path separator có thể làm short bind syntax khó parse/cross-platform. Dùng long syntax với `source` riêng, hoặc `./data` và Docker context phù hợp.

### Câu 5 — Host shell Bash, container shell Alpine

Có thể dùng `source ./script.sh` trong `/bin/sh` của Alpine vì host chạy Bash không?

**Đáp án:** Không. Shell bên trong container là BusyBox `sh`; cú pháp Bash riêng không tự xuất hiện. Viết POSIX sh hoặc build image chứa Bash.

### Câu 6 — `command` có `&&`

Bạn viết `command: "echo a && echo b"` rồi kỳ vọng chạy hai lệnh.

**Đáp án:** Compose không tự gọi shell. Dùng `["/bin/sh","-c","echo a && echo b"]` nếu image có sh.

### Câu 7 — Biến Compose và biến shell container

Bạn muốn `/bin/sh` trong container expand `$HOME`, nhưng Compose lấy từ host.

**Đáp án:** Trong Compose value viết `$$HOME` để giữ literal dollar đến lúc container shell thực thi.

### Câu 8 — Cú pháp env trên Windows

Trong PowerShell muốn set `TAG=dev`, có dùng `export TAG=dev` không?

**Đáp án:** Không. PowerShell dùng `$env:TAG = 'dev'`; cmd dùng `set "TAG=dev"`; Bash dùng `export TAG=dev`.

### Câu 9 — PowerShell exit code

Vì sao `$?` chưa đủ để trả test status chính xác?

**Đáp án:** `$?` là Boolean. Dùng `$LASTEXITCODE` ngay sau native Docker command để lấy exit code số nguyên.

### Câu 10 — CRLF trong shell script

Linux container báo `/bin/sh^M: bad interpreter`.

**Đáp án:** File có CRLF ở shebang. Dùng LF cho `.sh` và policy Git `text eol=lf`; không chỉnh binary tùy tiện.

### Câu 11 — Execute permission

File `entrypoint.sh` có LF nhưng báo `Permission denied`.

**Đáp án:** Kiểm tra executable bit/UID/GID/mount permissions. Dùng `COPY --chmod` lúc build hoặc sửa Git mode phù hợp, không `chmod 777`.

### Câu 12 — WSL 2 source đặt ở đâu?

Một developer luôn yêu cầu source trong `/home` vì inotify nhanh, nhưng người khác dùng Docker VMM qua WSL interop và bị mount denied.

**Đáp án:** Khác backend. WSL 2 integration thường ưu tiên Linux filesystem, còn Docker VMM qua WSL interop hiện có thể giới hạn bind source vào Windows drives. Phải xác định backend và đường gọi CLI.

### Câu 13 — Git Bash đổi `/app/data`

`docker compose exec app ls /app/data` bị nhận path Windows khi chạy `docker.exe`.

**Đáp án:** Nghi MSYS path conversion, thử `MSYS_NO_PATHCONV=1` cho invocation đó hoặc WSL Linux-native, không đổi container path sang Windows path.

### Câu 14 — Remote Docker daemon

Client Windows có `C:\\Projects\\demo\\input` nhưng daemon là Linux server.

**Đáp án:** Bind source phải có trên **host daemon đích**; Compose không tự upload thư mục local. Build artifacts vào image hoặc provision dữ liệu đúng remote host.

### Câu 15 — `config --quiet` pass mà `run` fail

**Đáp án:** Static Compose model hợp lệ không chứng minh backend có file source, file sharing/UID/GID cho phép mount, image có shell hoặc file đúng case. Cần kiểm tra runtime.

### Câu 16 — Dữ liệu không thấy ở `./results`

Compose dùng `results:/workspace/output`.

**Đáp án:** `results` là named volume, không phải bind mount `./results`. Dùng `docker compose volumes` và đọc file trong container; `down -v` có thể xóa nó.

## 15. Checklist kiểm tra tính portable

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| **Docker context rõ?** | Biết Docker daemon local, Desktop VM hay remote server. |
| **OS container đúng?** | Linux image chạy trên Linux containers runtime; không dùng shell Windows trong Linux container. |
| **Base Compose ổn định?** | `-f compose.yaml` đầu, overrides sau; hiểu merge/path rules. |
| **Path portable?** | Dùng relative `./input` khi có thể, long bind syntax, target Linux container tường minh. |
| **Volume đúng loại?** | Named volume không bị nhầm với bind path `./name`; dữ liệu có policy backup. |
| **Shell host đúng?** | Không trộn Bash `export`/`\\` với PowerShell `$env:`/backtick hoặc cmd `set`/`^`. |
| **Env delimiters đúng?** | `COMPOSE_FILE` colon trên Linux/macOS, semicolon trên Windows hoặc dùng `-f` lặp. |
| **Quoting đúng?** | File có khoảng trắng được quote đúng host shell và YAML parser. |
| **Interpolation đúng?** | Phân biệt `${VAR}` của Compose với `$$VAR` để shell container expand. |
| **Config đã resolve?** | `docker compose config --quiet` + `config` được review trước `up`. |
| **Encoding/EOL đúng?** | Shell scripts LF, YAML/.env UTF-8 no BOM khi cần, đúng case. |
| **Permission đúng?** | Executable bit/UID/GID/ACL/SELinux và Desktop sharing không bị bỏ qua. |
| **WSL backend đã xác minh?** | Phân biệt WSL2 integration và Docker VMM interop; không áp dụng mẹo sai backend. |
| **CI exit code đúng?** | Dùng `$?`, `$LASTEXITCODE`, `%ERRORLEVEL%` đúng shell và giữ trước cleanup. |
| **Không phá dữ liệu?** | Không `down -v`, chmod/chown/prune tùy tiện trên project production. |

## 16. Tài liệu tham khảo

- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — base Compose file, merge order, relative paths và `-f`.
- [Docker Docs — Include other Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/) — trường hợp mỗi included file có project directory riêng.
- [Docker Docs — Pre-defined Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) — `COMPOSE_FILE`, `COMPOSE_PATH_SEPARATOR` và `COMPOSE_CONVERT_WINDOWS_PATHS`.
- [Docker Docs — Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/) — `${VAR}`, default/required và `$$`.
- [Docker Docs — Variable interpolation and .env syntax](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — source precedence, quote/comment và `config --environment`.
- [Docker Docs — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/) — `environment` và `env_file`.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/) — `command`, `volumes`, `working_dir`, `healthcheck` và paths.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) — named volume vs bind mount.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — source/target, host filesystem, type và read-only.
- [Docker Docs — Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/) — flags, project/environment và Compose commands.
- [Docker Docs — Compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — resolved model và validation.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — shell/exec forms, `COPY --chmod` và path semantics.
- [Docker Docs — WSL 2 best practices](https://docs.docker.com/desktop/features/wsl/best-practices/) — Linux filesystem/inotify/performance.
- [Docker Docs — Docker Desktop WSL integration and Docker VMM](https://docs.docker.com/desktop/features/wsl/) — backend-specific bind mount limitations.
- [Docker Docs — Compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — named volume retention và `down -v`.
- [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_environment_variables) — PowerShell `$env:NAME`.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/powershell/module/microsoft.powershell.core/about/about_parsing) — PowerShell quotes, native arguments và escape.
- [Microsoft Learn — cmd set command](https://learn.microsoft.com/windows-server/administration/windows-commands/set_1) — cú pháp biến môi trường cmd.
- [Git — gitattributes](https://git-scm.com/docs/gitattributes) — text normalization, `eol=lf` và `eol=crlf`.
