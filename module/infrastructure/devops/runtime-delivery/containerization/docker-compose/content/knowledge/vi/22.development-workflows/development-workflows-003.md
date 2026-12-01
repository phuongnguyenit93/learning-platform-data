# Sử dụng Compose Watch theo khả năng của phiên bản

## 1. Vấn đề: mỗi lần sửa mã lại phải build và khởi động lại?

Khi phát triển một stack Docker Compose có API, database và cache, bạn thường lặp đi lặp lại một chu kỳ:

1. Sửa vài dòng mã nguồn hoặc nội dung web trên máy phát triển.
2. Chạy `docker compose build` hoặc `docker compose up --build`.
3. Đợi image build và container khởi động lại.
4. Kiểm tra thay đổi bằng trình duyệt, HTTP client hoặc integration test.

Nếu chỉ thay một file giao diện, việc rebuild cả image có thể lãng phí thời gian. Ngược lại, nếu thêm package vào `requirements.txt`, chỉ chép mã nguồn vào container **không cài được dependency mới**. Với ứng dụng không có hot reload, file mới xuất hiện trong container cũng chưa chắc khiến tiến trình đọc lại mã.

**Docker Compose Watch** là chế độ theo dõi thay đổi tệp tại máy phát triển rồi áp dụng một hành động được khai báo trong `services.<service>.develop.watch`. Tùy phiên bản Docker Compose, hành động đó có thể là **đồng bộ file, build lại image và recreate container, đồng bộ rồi restart, restart đơn thuần hoặc đồng bộ rồi thực thi lệnh**.

Trong chương **Quy trình phát triển** của module **DEVOPS_DOCKER_COMPOSE**, bài này chỉ tập trung vào cách **sử dụng Compose Watch theo đúng khả năng của phiên bản đang cài**, thay vì sao chép cú pháp mới nhất rồi giả định nó chạy ở mọi máy. Bạn sẽ thực hành một vòng phát triển với Python API, Redis, Dockerfile, named volume, network, healthcheck và một fallback khi Compose không hỗ trợ Watch.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Kiểm tra **Docker Compose V2 plugin**, phân biệt phiên bản CLI với Docker Engine và biết cách xác minh hỗ trợ `watch`.
- Chọn đúng `action: sync`, `rebuild`, `sync+restart`, `restart`, `sync+exec` theo **phiên bản và loại thay đổi**.
- Viết `develop.watch` với `path`, `target`, `ignore` và khi phù hợp là `initial_sync` hoặc `exec`.
- Phân biệt **Watch với bind mount**, **đồng bộ file với hot reload**, và **restart với recreate**.
- Dựng lab tự chứa: sửa nội dung web để **sync không recreate**, sửa Dockerfile để **rebuild và recreate**, Redis vẫn giữ named volume.
- Chẩn đoán lỗi khi Watch không phát hiện tệp, không thể ghi target, không chạy được trong image hoặc làm thay đổi ứng dụng không đúng kỳ vọng.

> **Quy tắc nền tảng:** **Compose Watch không phải một action duy nhất**, và cấu hình hợp lệ ở máy dùng Compose mới có thể **không hợp lệ** ở máy dùng Compose cũ. Bắt đầu bằng `docker compose version` rồi chọn **tập tính năng thấp nhất được hỗ trợ** cho nhóm phát triển.

## 2. Compose Watch nằm ở đâu trong mô hình Compose?

Một service có thể khai báo:

```yaml
services:
  web:
    build: ./web
    develop:
      watch:
        - action: sync
          path: ./web/src
          target: /app/src

        - action: rebuild
          path: ./web/package.json
```

Giải nghĩa:

- `develop` là phần của **Compose Develop Specification** dành cho workflow phát triển; không phải một trường dùng để cấu hình deployment production theo mặc định.
- `watch` là **danh sách quy tắc** theo dõi một `path` cục bộ.
- Mỗi quy tắc có `action`; các hành động khác nhau yêu cầu/cho phép các thuộc tính khác nhau.
- `path` được hiểu theo **project directory** theo quy tắc Compose.
- Với hành động đồng bộ, `target` là đường dẫn **trong container**, không phải cổng, network hay đường dẫn host.
- Chỉ các service có quy tắc `develop.watch` thích hợp mới chịu ảnh hưởng từ Watch; database hoặc cache không tự rebuild chỉ vì bạn sửa mã của web.

Sơ đồ:

```mermaid
flowchart LR
    File["File tại host<br/>./web/src/app.js"]
    Watch["Docker Compose Watch<br/>quan sát thay đổi"]
    Sync["sync<br/>chép file vào container"]
    Build["rebuild<br/>build image + recreate"]
    Run["Ứng dụng runtime<br/>hot reload / restart tùy app"]
    File --> Watch
    Watch -->|"action: sync"| Sync --> Run
    Watch -->|"action: rebuild"| Build --> Run
```

**Lưu ý:** chỉ định `develop.watch` trong YAML **không đủ để bật quá trình theo dõi**. Bạn phải chạy lệnh Watch, chẳng hạn `docker compose up --watch` hoặc `docker compose watch`. Chạy `docker compose up -d` thông thường khởi động stack nhưng không tự trở thành một watcher liên tục chỉ vì có block `develop`.

## 3. Xác định phiên bản và khả năng Watch trước khi viết YAML

### 3.1. Kiểm tra đúng thành phần quyết định khả năng

Từ terminal của người phát triển:

```bash
docker compose version
docker version
docker context show
docker compose watch --help
docker compose up --help
```

Đọc kết quả theo thứ tự:

1. `docker compose version` cho biết phiên bản **Compose V2 CLI plugin**. Đây là thông tin quan trọng nhất đối với cú pháp `develop.watch` và tập action.
2. `docker version` cho biết client và Docker Engine; một Engine mới **không tự nâng** phiên bản Compose plugin cũ.
3. `docker context show` cho biết CLI có đang điều khiển **Engine ở đâu**; lệnh Watch còn cần đọc file nguồn ở môi trường chạy **Compose CLI**.
4. `docker compose watch --help` kiểm tra lệnh `watch` có thật sự được cung cấp trong bản Compose đó không.
5. `docker compose up --help` giúp xác định tùy chọn `--watch` có sẵn hay không.

Nếu bạn đang dùng `docker-compose` có dấu gạch nối (Compose V1/legacy), **đừng giả định** `develop.watch` hoạt động. Ưu tiên Docker Compose V2 plugin phù hợp với tài liệu đang dùng.

Không dùng trường YAML cổ `version: "3.8"` như cách nâng cấp tính năng Watch. Giá trị đó **không chọn phiên bản binary Compose**; khả năng thật sự phụ thuộc Docker Compose CLI được cài và hỗ trợ Compose Specification tương ứng.

### 3.2. Ma trận hành động theo mốc phiên bản

| Khả năng | Mốc phiên bản tối thiểu đáng chú ý | Hành vi |
|---|---|---|
| **Compose Watch cơ bản** | **Docker Compose 2.22.0+** | Có cơ chế `develop.watch` và các action cơ bản như `sync`, `rebuild` |
| `action: sync` | Nhóm Watch cơ bản, **2.22.0+** | Đồng bộ file host sang đường dẫn đích của container đang chạy; không chủ động restart |
| `action: rebuild` | Nhóm Watch cơ bản, **2.22.0+** | Build lại service image và recreate container |
| `action: sync+restart` | **2.23.0+** | Đồng bộ file rồi restart service container |
| `action: restart` | **2.32.0+** | Restart service khi có thay đổi; không sync file |
| `action: sync+exec` | **2.32.0+** | Đồng bộ file rồi thực thi một command trong container |
| `initial_sync` và `include` | Tùy mức hỗ trợ của bản Compose hiện hành | Kiểm tra bằng `docker compose config` và một phép thử thật trước khi dùng |
| `docker compose watch --no-up` | Khi lệnh `watch` hỗ trợ tùy chọn này | Chỉ watch stack/service đã tồn tại, không tự start/build trước khi watch |

Các mốc trên dựa vào tài liệu và lịch sử phát hành Docker Compose. **Đừng suy ra** mọi tính năng mới trong Compose Develop Specification đều đã có ở đúng bản tối thiểu 2.22.0. Với phiên bản trung gian, phải kiểm tra action cụ thể.

Nếu tài liệu hoặc máy đang dùng có mức hỗ trợ thấp hơn yêu cầu:

- Đừng viết `sync+exec` lên máy chỉ có Compose 2.23.
- Đừng dùng `restart` action trên Compose 2.22 rồi cố “sửa” bằng việc đổi healthcheck.
- Hãy chọn hành động cũ tương đương về mục tiêu, ví dụ `rebuild` thay cho `sync+restart` nếu cần ứng dụng nạp lại code, hoặc nâng Compose theo quy trình được phép.
- Nếu Compose **không hỗ trợ Watch**, dùng bind mount + hot reload của framework hoặc vòng build/up thủ công.

### 3.3. Một bài kiểm tra capability thực dụng

```bash
docker compose version --short
docker compose watch --help
docker compose config --quiet
```

`docker compose config --quiet` chỉ kiểm tra mô hình được Compose xử lý; nó **không chứng minh** filesystem watcher hoạt động hay app có hot reload. Sau khi viết một quy tắc, hãy sửa một tệp demo và quan sát:

- CLI Watch có ghi nhận thay đổi không?
- File trong container có đổi theo không?
- Container có bị recreate/restart đúng action không?
- Hành vi ứng dụng trả về có mới chưa?

Các bước đó quan trọng hơn việc chỉ nhìn dòng “Watch enabled”.

## 4. Chọn action phù hợp với loại thay đổi

### 4.1. sync — cập nhật file, giữ container đang chạy

```yaml
develop:
  watch:
    - action: sync
      path: ./src
      target: /app/src
```

`sync` chép thay đổi từ `./src` vào `/app/src` **trong container**; theo thiết kế, nó không chủ động restart/recreate container.

Nên dùng khi:

- Ứng dụng tự đọc file ở mỗi request, ví dụ server đọc template hoặc static asset động.
- Framework có hot reload thật, như một dev server theo dõi thư mục code.
- Bạn cần tránh tạo lại container cho những thay đổi nhỏ.

**Không nên kết luận “sync = hot reload”.** Nếu ứng dụng chỉ import Python module lúc khởi động mà không có reload mechanism, chép file `.py` mới vào container vẫn có thể khiến process dùng code cũ. Khi đó cần `sync+restart` (nếu được hỗ trợ), helper reload hoặc `rebuild`.

### 4.2. rebuild — thay image và recreate container

```yaml
develop:
  watch:
    - action: rebuild
      path: ./requirements.txt
    - action: rebuild
      path: ./Dockerfile
```

`rebuild` phù hợp khi thay đổi ảnh hưởng tới **nội dung image** hoặc dependency:

- `requirements.txt` của Python, `package.json`/lockfile của Node.js;
- Dockerfile, hệ điều hành base, package hệ thống;
- bước compile, code generation hoặc binary đóng vào image.

Điều kiện quan trọng: service phải có **build configuration/context** có thể tạo image mới; một service chỉ trỏ tới image public không phải cách tự nhiên để Watch build code local.

`rebuild` **tạo lại container**, nên có thể gây gián đoạn request và làm mất dữ liệu còn nằm trong writable layer. Named volume được mount đúng cách thường vẫn giữ dữ liệu; điều đó không thay thế backup hoặc migration database.

### 4.3. sync+restart — đồng bộ rồi restart, Compose 2.23.0+

```yaml
develop:
  watch:
    - action: sync+restart
      path: ./server.py
      target: /app/server.py
```

Đây là lựa chọn hữu ích khi ứng dụng **đọc mã/config lúc startup** nhưng không có hot reload: Watch chép file mới vào container rồi restart service.

Ưu điểm: thường nhanh hơn build toàn bộ image cho một thay đổi nhỏ. Giới hạn:

- Restart **không build lại dependency** hoặc thay image.
- Restart có thể làm rớt request đang xử lý nếu app không có graceful shutdown.
- Nếu đường dẫn đích không cho user của container ghi, sync có thể thất bại.
- Restart lại process chưa chắc cập nhật mọi external resource hoặc cache ngoài container.

Chỉ dùng nếu bản Compose hỗ trợ `sync+restart`. Với Compose 2.22, có thể dùng `rebuild` để có hành vi nạp lại code bằng container mới, dù tốn thời gian hơn.

### 4.4. restart — chỉ restart, Compose 2.32.0+

```yaml
develop:
  watch:
    - action: restart
      path: ./dev/restart.trigger
```

`restart` theo dõi tệp ở host để kích hoạt restart service; **không copy nội dung tệp đó vào container**. Điều này có thể hữu ích khi hệ thống của bạn đã dùng cách mount/delivery khác để đưa config vào runtime, và chỉ cần tiến trình đọc lại.

**Lưu ý:** nếu file mới chưa thực sự xuất hiện trong container thì restart không khiến nó tự đến. `restart` khác `sync+restart` về việc có bước đồng bộ.

### 4.5. sync+exec — sync rồi chạy lệnh, Compose 2.32.0+

```yaml
develop:
  watch:
    - action: sync+exec
      path: ./config
      target: /app/config
      exec:
        command: ["/app/bin/reload-config"]
```

Hành động này phù hợp khi ứng dụng cung cấp **lệnh reload riêng** mà không cần restart cả service. Sau khi sync, Compose chạy command trong container.

Trong ứng dụng thật, `/app/bin/reload-config` phải tồn tại, có quyền thực thi và thực sự reload cấu hình; đây là **mẫu minh họa**, không phải tệp lab có sẵn. Một số tùy chọn `exec` có thể điều khiển `user`, `working_dir` hoặc environment theo Compose Develop Specification.

Không dùng `sync+exec` để chạy migration hoặc một lệnh có tác dụng phụ lớn trên mỗi lần IDE ghi tệp; file watcher có thể phát nhiều sự kiện khi lưu.

### Bảng ra quyết định nhanh

| Thay đổi tại host | Hành động ưu tiên | Vì sao |
|---|---|---|
| HTML/CSS/template được server đọc trực tiếp | `sync` | File mới được dùng ngay mà không cần restart |
| Source có hot reload trong app | `sync` | Chính dev server theo dõi code và tự reload |
| Source không có hot reload, Compose ≥2.23 | `sync+restart` | Chép code rồi khởi động lại process |
| Source không có hot reload, Compose 2.22 | `rebuild` | Build lại image/recreate là fallback chắc chắn hơn |
| Dockerfile/dependency/lockfile đổi | `rebuild` | Thay đổi môi trường hoặc image cần build |
| File chỉ đóng vai trò trigger restart, Compose ≥2.32 | `restart` | Không cần copy trigger |
| Config có lệnh reload an toàn, Compose ≥2.32 | `sync+exec` | Chép config rồi yêu cầu ứng dụng nạp lại |
| Secrets/DB data/migration cần phối hợp | **Không tự watch bừa** | Cần kiểm soát quyền, tính nhất quán và thứ tự triển khai |

## 5. Path, target và ignore — những chỗ thường viết sai

### 5.1. path là nguồn trên máy phát triển

```yaml
develop:
  watch:
    - action: sync
      path: ./web
      target: /app/web
```

Khi tệp `./web/pages/index.html` đổi, file tương ứng được đồng bộ tới `/app/web/pages/index.html` trong container, giả định không bị ignore.

`path` có thể là thư mục hoặc file, nhưng theo tài liệu Watch, **không dùng glob trong chính `path`**, chẳng hạn `./web/**/*.js`. Nếu muốn chọn loại tệp, dùng `include` khi phiên bản hỗ trợ hoặc chọn thư mục phù hợp rồi dùng `ignore`.

### 5.2. target không phải một đường dẫn host

Đối với:

```yaml
- action: sync
  path: ./site
  target: /app/site
```

`/app/site` là đích **bên trong container**. Nó phải đúng với đường dẫn mà ứng dụng thực sự đọc. Nếu Dockerfile đặt file ở `/srv/site` nhưng Watch sync vào `/app/site`, file có thể được chép thành công mà người dùng vẫn thấy nội dung cũ, bởi ứng dụng không đọc đích đó.

Với `rebuild` không cần `target`: action này dựa vào build context/Dockerfile chứ không copy sang một đường dẫn runtime cụ thể.

### 5.3. ignore được tính tương đối so với path

```yaml
develop:
  watch:
    - action: sync
      path: ./web
      target: /app/web
      ignore:
        - node_modules/
        - "*.log"
```

Ở đây, `node_modules/` được hiểu trong cây `./web`, không phải mặc nhiên tại thư mục root của toàn repository.

Watch còn áp dụng các rule từ `.dockerignore` theo tài liệu và bỏ qua một số file tạm/editor phổ biến. Vì vậy, nếu một file không kích hoạt watch, cần xem **cả `ignore` và `.dockerignore`** trước khi nghi Docker hỏng.

**Không đồng bộ** `node_modules` từ host macOS/Windows vào Linux container nếu dependencies chứa native module biên dịch cho kiến trúc khác. Tương tự, tránh sync `.venv`, build artifacts của host, Git directory, cache lớn và file bí mật.

### 5.4. include là tùy chọn chọn file thay vì bỏ qua file

Nếu bản Compose đang dùng hỗ trợ `include`:

```yaml
develop:
  watch:
    - action: rebuild
      path: ./backend
      include:
        - "*.go"
```

Chỉ những file khớp pattern mới được xem xét theo quy tắc include. **Nhớ quote** `"*.go"` trong YAML: chuỗi bắt đầu bằng `*` không được quote có thể bị YAML hiểu là alias.

Với máy Compose cũ không nhận `include`, thay bằng `path` nhỏ hơn hoặc `ignore` theo những khả năng đã được kiểm chứng. Đừng đặt mốc phiên bản chỉ dựa vào tên Compose Specification hiện tại.

### 5.5. initial_sync giúp kiểm tra chênh lệch khi bắt đầu watch session

```yaml
develop:
  watch:
    - action: sync
      path: ./site
      target: /app/site
      initial_sync: true
```

`initial_sync` yêu cầu Compose kiểm tra/đồng bộ file khi **một watch session bắt đầu** trong hoàn cảnh container đã tồn tại, thay vì chỉ dựa vào sự kiện chỉnh sửa về sau. Phạm vi hỗ trợ và chi tiết thực thi có thể khác giữa các phiên bản.

Đừng coi đây là một cơ chế đảm bảo toàn bộ file mới đã sẵn sàng **trước khi process khởi động lần đầu**. Với yêu cầu startup nhất quán, nên đóng gói file mặc định trong image, dùng build đúng hoặc quy trình khởi tạo riêng; hãy kiểm tra tệp thực tế trong container trước khi chạy test.

## 6. Compose Watch và bind mount: giống mục tiêu nhưng khác cơ chế

### 6.1. Bind mount

```yaml
services:
  web:
    build: .
    volumes:
      - ./src:/app/src
```

Bind mount làm container nhìn thấy thư mục của host tại `/app/src`. Trong môi trường hỗ trợ, thay đổi file host có thể hiện ngay mà không phải chạy một watcher Compose; **nhưng** mount đè lên directory có thể che nội dung image đã có ở đó.

### 6.2. Watch sync

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
```

Watch sync yêu cầu Compose **theo dõi tệp và chép thay đổi** sang filesystem container. Vì vậy nó:

- Có thể chọn file theo `ignore` hoặc `include`.
- Hữu ích khi host và container khác hệ điều hành/kiến trúc.
- Không nhất thiết chịu cùng mô hình truyền thay đổi của bind mount trên Docker Desktop.
- Cần một **Watch session đang chạy**; nếu session không hoạt động, sửa file host không tự được Compose sync theo rule đó.
- Cần image có các công cụ và quyền target phù hợp.

### So sánh nhanh

| Tiêu chí | Bind mount | Compose Watch `sync` |
|---|---|---|
| Cơ chế | Mount trực tiếp thư mục/file host vào container | CLI theo dõi và đồng bộ file được chọn |
| Có cần `--watch`? | Không | **Có** |
| Có che nội dung image ở target? | **Có** khi mount đè | Không theo cơ chế mount đè; cập nhật file ở target |
| Kiểm soát ignore | Hạn chế theo phạm vi mount | Rule `ignore`/`include` tùy bản |
| Thay dependency mới trong image? | Không | `sync` không; cần `rebuild` |
| Có tự reload process? | Không; phụ thuộc framework | Không; phụ thuộc action và framework |
| Remote Engine | Nguồn mount ở phía daemon/host phù hợp | CLI Watch đọc source ở phía môi trường Compose rồi đồng bộ qua Engine; cần quyền kết nối |
| Bảo mật | Có thể cho container sửa filesystem host | Sync có thể ghi vào filesystem container; vẫn cần giới hạn path/permissions |

**Tránh cấu hình trùng đích:** không đồng thời bind mount `./src:/app/src` và watch `sync` đúng `./src → /app/src` rồi kỳ vọng cả hai cùng điều khiển nội dung. Các bản Compose có thể cảnh báo/bỏ qua đường watch trùng bind mount; thiết kế một cơ chế nhất quán cho mỗi cây file.

## 7. Tiền điều kiện về image, user và filesystem

Watch thực thi thao tác bên trong container nên phụ thuộc image.

### 7.1. Binary tối thiểu

Tài liệu Docker lưu ý image cần các tiện ích phổ biến:

- `stat`
- `mkdir`
- `rmdir`

Image distroless/scratch hoặc image custom tối giản có thể **không chứa** các binary đó. Khi watch báo lỗi thiếu công cụ, giải pháp đúng là thiết kế image dev có helper cần thiết hoặc chọn phương án phát triển khác; **không dùng `docker exec` để cài package thủ công** rồi quên đưa vào Dockerfile.

### 7.2. User của service phải ghi được vào target

Nếu Dockerfile có `USER 10001`, Watch thường phải sync vào directory mà user đó có quyền ghi. Ví dụ:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
RUN addgroup -S app && adduser -S -D -G app -u 10001 app
COPY --chown=app:app ./site/ /app/site/
USER app
```

`COPY --chown` là một cách cấp ownership phù hợp cho file được sync. Ở image khác, thư mục target có thể do root sở hữu hoặc được mount read-only; Watch có thể thất bại vì permission denied.

Đừng xử lý bằng `chmod -R 777` cho toàn bộ app hoặc chạy root trong production chỉ vì muốn hot reload. Thiết kế **image dev** và quyền target riêng, kiểm tra UID/GID thực tế.

### 7.3. Watch không thay đổi image đang chạy khi action là sync

Sau một `sync` thành công, file được thay ở **filesystem container**, nhưng **image build** chưa thay. Nếu bạn xóa container rồi tạo mới bằng image cũ mà không có bước sync, bạn có thể thấy file phiên bản cũ.

Với thay đổi cần được lưu thành artifact có thể triển khai hoặc dùng cho CI, cần **build image mới và chạy test trên image đó**, không coi container được Watch sync là release artifact.

## 8. Lab tự chứa: Python web + Redis, sync file và rebuild image

Bài lab sử dụng image Python dev được build bằng Dockerfile; Redis đóng vai trò service phụ thuộc không bị Watch đụng tới khi web source đổi. App dùng Python standard library và gửi lệnh Redis `PING` đơn giản qua TCP. Không cần package Python ngoài, không cần secret thật.

**Mục tiêu đo được:**

1. Sửa `site/message.txt` → `sync` file, container web **không recreate**.
2. Sửa biến `BUILD_MARK` trong Dockerfile → `rebuild` image, **recreate** web; endpoint version mới xuất hiện.
3. Redis duy trì named volume `cache_data`; rebuild web không phải lý do xóa volume/cache.
4. Thử một file `*.tmp` trong `site` → bị `ignore`, không sync theo rule.
5. Với Compose cũ không có Watch, dùng fallback trong mục sau.

Lab yêu cầu **Docker Compose 2.22.0+** với `sync`/`rebuild`, Docker Engine chạy Linux containers và khả năng pull các image `python:3.12-alpine`, `redis:7.4-alpine`.

### 8.1. Chuẩn bị thư mục

Tạo thư mục thực hành độc lập:

```text
compose-watch-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── server.py
└── site/
    └── message.txt
```

Nội dung `site/message.txt`:

```text
MESSAGE=v1-from-image
```

Nội dung `.dockerignore`:

```dockerignore
.git
__pycache__/
*.pyc
*.tmp
.env
secrets/
node_modules/
```

Đây là tệp dành cho **build context**. Trong lab, file tạm `*.tmp` cũng được thêm vào `ignore` của watch để thấy ranh giới rõ ràng. Không đưa secret thật vào Dockerfile, source code hoặc Docker build context.

### 8.2. Dockerfile

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

RUN addgroup -S app && adduser -S -D -G app -u 10001 app

COPY --chown=app:app server.py /app/server.py
COPY --chown=app:app site/ /app/site/

ENV BUILD_MARK=build-v1

USER app
EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
```

Ở đây:

- `COPY` đưa bản đầu của code và dữ liệu site vào image; Compose Watch sau đó cập nhật file tại target.
- `COPY --chown=app:app` cho phép user `app` chỉnh file đồng bộ tại `/app/site`.
- `ENV BUILD_MARK` tạo thông tin quan sát mỗi lần image được build/recreate.
- `EXPOSE 8000` chỉ là metadata image; host port thật do `ports` trong Compose quyết định.

**Không cần** `pip install` hay `curl`: Python đã có thư viện chuẩn, Alpine có các tiện ích cơ bản cho Watch.

### 8.3. server.py

```python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SITE = Path("/app/site")

class Handler(BaseHTTPRequestHandler):
    def respond(self, code: int, message: str):
        body = (message + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "OK")
            return

        if self.path == "/message":
            try:
                message = (SITE / "message.txt").read_text(encoding="utf-8").strip()
            except (OSError, UnicodeError) as exc:
                self.respond(500, "cannot read message: " + type(exc).__name__)
                return
            self.respond(200, message)
            return

        if self.path == "/version":
            self.respond(200, os.getenv("BUILD_MARK", "unknown"))
            return

        if self.path == "/cache":
            try:
                with socket.create_connection(("cache", 6379), timeout=2) as s:
                    s.settimeout(2)
                    s.sendall(b"*1\r\n$4\r\nPING\r\n")
                    reply = s.recv(64)
                    if not reply.startswith(b"+PONG"):
                        raise RuntimeError("unexpected Redis reply")
            except (OSError, RuntimeError):
                self.respond(503, "cache unavailable")
                return
            self.respond(200, "cache PONG")
            return

        self.respond(404, "not found")


print("web listening on :8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Ứng dụng **đọc lại `message.txt` mỗi request**. Vì vậy `action: sync` sẽ tạo ra thay đổi hiển thị ngay, không cần cơ chế Python auto-reload. Ngược lại, `BUILD_MARK` được đọc từ environment khi tạo container; để `/version` đổi theo Dockerfile cần **rebuild + recreate**, không phải chỉ sync file.

Endpoint `/cache` giúp kiểm tra DNS service `cache` và Redis `PING` qua default network. Đây chỉ là phép thử lab, không phải client Redis production hoặc kiểm tra dữ liệu/cache consistency.

### 8.4. compose.yaml

```yaml
name: compose-watch-lab

services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  web:
    build:
      context: .
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s
    develop:
      watch:
        - action: sync
          path: ./site
          target: /app/site
          ignore:
            - "*.tmp"
        - action: rebuild
          path: ./server.py
        - action: rebuild
          path: ./Dockerfile

volumes:
  cache_data: {}
```

**Đọc đúng quy tắc:**

- `web` có `build:` nên Watch có đầu vào hợp lệ để rebuild.
- `site` là thư mục dữ liệu được sync; không được khai báo bind mount đè lên `/app/site`.
- Thay `server.py` hoặc `Dockerfile` sẽ rebuild; đây là lựa chọn tương thích Compose 2.22+, dù sửa Python code nhỏ cũng phải chờ build.
- `cache` không có `develop.watch` nên không bị Watch rebuild chỉ vì `web` đổi.
- `depends_on: service_healthy` giúp web chờ Redis healthy lúc startup; app thật vẫn cần retry khi Redis mất kết nối về sau.
- `cache_data` là named volume; `docker compose down` thông thường vẫn giữ nó.
- `18080` là **host port**; app/healthcheck bên trong container dùng `8000`.

### 8.5. Preflight và khởi chạy Watch (Terminal A)

Đứng trong thư mục `compose-watch-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose watch --help
docker compose config --quiet
docker compose up --watch
```

Lệnh `docker compose up --watch` chạy **trong foreground**, đồng thời khởi động các service và theo dõi thay đổi. Giữ terminal này đang chạy trong lúc chỉnh sửa file ở Terminal B hoặc IDE.

Nếu máy không nhận `--watch`, quay lại kiểm tra Compose plugin/version; đừng thay bằng lệnh `docker-compose up` của Compose V1 rồi giả định tính năng tương đương.

Bạn cũng có thể dùng hai terminal:

```bash
# Terminal A: khởi động stack nền, không watch
docker compose up -d --build

# Terminal B: bắt đầu watch các service đang chạy (nếu bản Compose hỗ trợ)
docker compose watch --no-up web
```

`--no-up` yêu cầu `watch` **không tự build/start service** trước khi bắt đầu theo dõi. Nếu phiên bản có `watch` nhưng không có tùy chọn này, hãy xem `docker compose watch --help` rồi chọn cách khởi chạy tương ứng. Không khởi động hai watcher cùng theo dõi một service trên cùng project.

### 8.6. Kiểm tra baseline (Terminal B)

Khi web đã healthy:

```bash
docker compose ps
docker compose exec web python -c "from pathlib import Path; print(Path('/app/site/message.txt').read_text().strip())"
```

Với Docker Engine local, thử host port:

```bash
curl http://127.0.0.1:18080/message
curl http://127.0.0.1:18080/version
curl http://127.0.0.1:18080/cache
```

Kết quả mong đợi:

```text
MESSAGE=v1-from-image
build-v1
cache PONG
```

Trên Windows PowerShell có thể dùng:

```powershell
(Invoke-WebRequest -Uri "http://127.0.0.1:18080/message").Content
```

Nếu điều khiển Engine từ xa, cổng bind `127.0.0.1:18080` nằm trên **Docker host nhận yêu cầu**, không tự chuyển về loopback máy đặt CLI. Khi đó có thể thử URL nội bộ từ container:

```bash
docker compose exec web python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/message', timeout=3).read().decode().strip())"
```

### 8.7. Thử sync: chỉ sửa site/message.txt

Tại Terminal B, sửa **`site/message.txt` trên host** thành:

```text
MESSAGE=v2-synced
```

Ví dụ Bash/Zsh:

```bash
printf 'MESSAGE=v2-synced\n' > site/message.txt
```

PowerShell:

```powershell
Set-Content -Path site/message.txt -Value "MESSAGE=v2-synced" -Encoding Ascii
```

Trong Terminal A, Watch dự kiến ghi log có ý nghĩa **đã sync file của web**. Sau khi sự kiện được áp dụng, kiểm tra:

```bash
docker compose exec web python -c "from pathlib import Path; print(Path('/app/site/message.txt').read_text().strip())"
curl http://127.0.0.1:18080/message
```

Kết quả kỳ vọng:

```text
MESSAGE=v2-synced
```

Với `action: sync`, Compose không chủ động recreate web chỉ để chép file. Vì `server.py` đọc file mỗi request, response mới xuất hiện ngay. Nếu dùng một framework chỉ nạp template lúc startup, cần xem lại hành vi ứng dụng; **đồng bộ thành công không bảo đảm response đổi ngay**.

Để so sánh container ID trước và sau, có thể ghi nhận bằng:

```bash
docker compose ps -q web
```

Với sync thuần túy, ID thường **không đổi**; với rebuild, ID thường đổi do recreate.

### 8.8. Thử ignore: file tạm không kích hoạt sync

Tạo `site/debug.tmp` trong project lab:

```bash
printf 'temporary\n' > site/debug.tmp
```

Với rule `ignore: ["*.tmp"]` (và thêm `*.tmp` vào `.dockerignore`), file này **không nên** được đồng bộ theo Watch. Kiểm tra:

```bash
docker compose exec web sh -c 'if test -e /app/site/debug.tmp; then echo PRESENT; else echo IGNORED; fi'
```

Nếu đây là lab mới chưa có file đó trong image/volume cũ, dự kiến là:

```text
IGNORED
```

Nếu file vẫn xuất hiện, kiểm tra nó có nằm trong image từ lần build trước hay bị một rule khác đồng bộ không; đừng suy ngay rằng `ignore` bị lỗi.

### 8.9. Thử rebuild: sửa Dockerfile để thay environment

Mở `Dockerfile` trên host và đổi:

```dockerfile
ENV BUILD_MARK=build-v1
```

thành:

```dockerfile
ENV BUILD_MARK=build-v2
```

Không đổi các dòng khác. Watch đang hoạt động sẽ bắt sự kiện thay đổi của `Dockerfile`, **rebuild** image của web rồi **recreate** container web theo quy tắc.

Sau khi Watch báo hoàn tất, kiểm tra:

```bash
docker compose ps
curl http://127.0.0.1:18080/version
curl http://127.0.0.1:18080/cache
```

Dự kiến:

```text
build-v2
cache PONG
```

Điều quan trọng: `BUILD_MARK` là môi trường **trong image mới**; không thể cập nhật nó trong container hiện có chỉ bằng việc sync `site/message.txt`. Container web thường có ID mới sau rebuild, còn Redis container/volume vẫn phục vụ.

Tệp `site/message.txt` mới có thể được đóng vào image khi build vì thuộc build context. Đó là hành vi mong đợi: **rebuild sẽ đưa source tại thời điểm build vào image**. Không dựa vào sync như cách tạo artifact release; cần image đã build và test.

### 8.10. Dừng watcher và cleanup

Khi làm xong, kết thúc Watch từ terminal đang chạy bằng `Ctrl+C`. Hành vi dừng các container khi kết thúc chế độ attached có thể khác giữa `up --watch` và `watch` chuyên dụng, cũng như tùy phiên bản. **Luôn kiểm tra trạng thái thực tế**:

```bash
docker compose ps
```

Nếu cần dừng/dọn toàn bộ lab:

```bash
docker compose down
```

`down` thường giữ named volume `cache_data`. Không dùng:

```bash
docker compose down -v
```

trừ khi bạn thật sự muốn xóa dữ liệu Redis demo. Watch không yêu cầu xóa volume để cập nhật mã nguồn.

## 9. Mở rộng cho Compose 2.23+: sync+restart thay rebuild khi sửa code

Nếu môi trường đã xác minh **Compose 2.23.0+**, bạn có thể chuyển rule theo dõi `server.py` từ:

```yaml
- action: rebuild
  path: ./server.py
```

sang:

```yaml
- action: sync+restart
  path: ./server.py
  target: /app/server.py
```

**Đây là thao tác thay thế một rule trong `compose.yaml`, không thêm đồng thời hai rule cạnh tranh cho cùng `server.py`.** Giữ rule `rebuild` cho `Dockerfile` vì thay Dockerfile cần build lại image.

Sau khi sửa cấu hình Watch, khởi động lại Watch session theo hướng dẫn của CLI và xác minh `docker compose config --quiet`; đừng mặc định thay rule của watcher đang chạy được áp dụng nóng.

Khi sửa `server.py` sau đó:

- Watch sync file mới tới `/app/server.py`.
- Container được restart, nên Python process chạy lại code mới.
- Image **chưa được rebuild**; thay dependency hoặc Dockerfile vẫn cần `rebuild`.
- HTTP request đang xử lý có thể bị ảnh hưởng bởi restart; cân nhắc app graceful shutdown.

Nếu máy chỉ có Compose 2.22.0, **giữ `rebuild`** cho `server.py`. Đó là fallback có chi phí cao hơn nhưng phù hợp capability.

## 10. Mở rộng cho Compose 2.32+: restart và sync+exec

### 10.1. restart để nạp lại tài nguyên đã được cung cấp bằng cơ chế khác

Từ Compose 2.32.0, có thể dùng:

```yaml
develop:
  watch:
    - action: restart
      path: ./dev/restart.trigger
```

Giả sử app đã đọc config thông qua bind mount hoặc một cơ chế khác; khi `restart.trigger` thay đổi, Compose chỉ **restart service**, không copy trigger vào container.

Nếu bạn cần **chép** chính file config sang container, dùng `sync+restart`, hoặc `sync+exec` khi app hỗ trợ reload. `restart` không tự áp dụng thay đổi environment/Compose model đã được khai báo trên file YAML nếu container hiện tại chưa được recreate.

### 10.2. sync+exec để gọi lệnh reload ứng dụng

Ví dụ minh họa với ứng dụng có helper reload:

```yaml
develop:
  watch:
    - action: sync+exec
      path: ./config
      target: /app/config
      exec:
        command: ["/app/bin/reload-config"]
        working_dir: /app
```

Compose sync file rồi thực thi lệnh reload. Điều kiện:

1. File tại `target` thực sự thuộc chương trình cần reload.
2. Binary `/app/bin/reload-config` tồn tại và có quyền chạy.
3. Lệnh reload trả exit code đúng và không làm hệ thống hỏng nếu được gọi nhiều lần.
4. User của container được phép ghi vào `target`, còn `exec` có quyền tối thiểu để reload.
5. Không làm lộ secrets qua command, args hoặc log.

Trong môi trường dùng Nginx, một lệnh kiểu `nginx -t` rồi `nginx -s reload` có thể phù hợp, nhưng cần thiết kế phù hợp image/container user thật. Không sao chép command giả `/app/bin/reload-config` vào lab Python và kỳ vọng chạy được.

### 10.3. Không nhầm sync+exec với một migration runner

Một editor có thể lưu file nhiều lần. Nếu `sync+exec` chạy lệnh có tác dụng phụ như migration database, thay password hay tạo dữ liệu trên mỗi event, công việc có thể được thực hiện nhiều lần hoặc nửa chừng. Watch dành cho **development inner loop**, không phải công cụ điều phối nghiệp vụ và deployment migration.

Với thay đổi config/secret production, ưu tiên quy trình phát hành, kiểm tra quyền, versioning, validation và rollback riêng. Không tự động watch tệp chứa credential để có thể vô tình đẩy secrets đến container hoặc ghi chúng vào log.

## 11. Fallback khi Docker Compose không hỗ trợ Watch

### 11.1. Compose V2 cũ hoặc môi trường không có watch

Nếu `docker compose watch --help` không thành công, hoặc `develop.watch` bị từ chối, đừng cố dùng YAML với action mà CLI không hiểu. Có hai cách đơn giản:

**Cách A — Dùng bind mount cho file cần sửa và ứng dụng có cơ chế hot reload.**

Ví dụ với web lab, **bỏ block `develop.watch`** khỏi Compose và thay bằng:

```yaml
services:
  web:
    build: .
    volumes:
      - ./site:/app/site:ro
```

Đây là **mẫu đoạn cấu hình thay thế**, không phải tệp Compose hoàn chỉnh. Khi ứng dụng đọc lại `message.txt` mỗi request như trong lab, sửa file host có thể phản ánh ngay qua bind mount.

Nhược điểm: bind mount che nội dung image tại target; với source code/dependencies, việc mount sai phạm vi có thể làm mất `node_modules` hoặc file được đóng trong image khỏi tầm nhìn runtime. Với remote Engine, bind mount có thể cần nguồn hiện diện ở phía daemon, không phải laptop.

**Cách B — Build và apply có chủ đích.**

```bash
docker compose build web
docker compose up -d --no-deps web
```

Khi chỉ sửa mã đã `COPY` vào image, chuỗi này làm image mới và recreate web nếu cấu hình/image thay đổi. Để rõ ràng hơn trong lần đầu:

```bash
docker compose up -d --build
```

Đừng nghĩ `docker compose restart web` sẽ tự build lại image hoặc đưa source code host vào container. Restart chỉ chạy lại container theo cấu hình đã có.

### 11.2. Máy Compose có Watch nhưng thiếu action mới

| Phiên bản | Thay vì action không hỗ trợ | Cách làm |
|---|---|---|
| Trước 2.22 | Không có Watch ổn định theo tài liệu | Bind mount/hot reload hoặc build/up thủ công |
| 2.22.x | Không có `sync+restart` | `rebuild` khi app cần nạp lại code; `sync` chỉ khi app đọc động |
| 2.23.x–2.31.x | Không có `restart`/`sync+exec` như nhóm 2.32 | Dùng `sync+restart` hoặc tách sync và lệnh reload thủ công |
| 2.32+ | Có thể dùng nhóm action mới | Vẫn phải test hỗ trợ chính xác của CLI/image/target |

Bảng thể hiện **chiến lược tương thích**, không thay thế việc thử lệnh thực tế trên máy.

### 11.3. Với CI và môi trường release

CI cần build và test có thể tái tạo, không nên phụ thuộc vào watcher đang chạy thủ công ở laptop:

```bash
docker compose build
docker compose up -d
docker compose ps
# Chạy lệnh test/integration test thích hợp cho dự án.
docker compose down
```

Dùng image/tag/digest được xác định và secrets/volume test riêng; không dùng nội dung container đã được sync thủ công như release artifact. Nếu nhiều job chạy trên một Engine, đặt project name riêng, tránh host port conflict và không chia sẻ database volume ngoài ý muốn.

## 12. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra/khắc phục |
|---|---|---|
| `unknown flag: --watch` | Compose CLI cũ hoặc đang dùng lệnh khác | Kiểm tra `docker compose version` và `up --help`; nâng plugin hoặc fallback |
| `unknown action sync+restart` | Phiên bản thấp hơn 2.23.0 | Dùng `sync` nếu app hot reload, nếu không dùng `rebuild` |
| `unknown action restart/sync+exec` | Phiên bản thấp hơn 2.32.0 | Dùng action khả dụng hoặc nâng Compose |
| Không thấy sự kiện khi sửa code | Chưa chạy watcher, sai project/source `path`, file bị ignore | Kiểm tra Watch terminal, `path`, `ignore`, `.dockerignore` |
| Watch báo đã sync nhưng app vẫn cũ | App đã cache/compile file lúc startup | Bật hot reload của framework, dùng `sync+restart` hoặc `rebuild` |
| `permission denied` ở target | User container không được ghi, target read-only | Kiểm tra `USER`/ownership/mount; dùng `COPY --chown` |
| `stat/mkdir/rmdir not found` | Image quá tối giản | Dùng dev image có binary hỗ trợ Watch hoặc fallback |
| Sửa file `node_modules` trên host gây lỗi native module | Sync file từ host khác OS/arch | Ignore dependency directories; cài dependency trong image |
| Sửa Dockerfile nhưng không rebuild | Rule chưa theo dõi Dockerfile hoặc Watch chưa chạy | Thêm `action: rebuild` cho `./Dockerfile`, test log |
| Sửa `requirements.txt` nhưng chỉ sync | Dependency mới chưa được cài trong image | Thêm rule `rebuild` cho manifest/lockfile |
| File sync tới sai nơi | `target` khác đường dẫn app đang đọc | Kiểm tra `docker compose exec` và Dockerfile `WORKDIR` |
| Watch không theo dõi khi đã bind mount cùng path | Hai cơ chế chồng chéo hoặc rule bị bỏ qua | Loại trùng target/path, chọn một cơ chế |
| Thay file nhưng container chưa thấy do edit từ máy khác | CLI Watch đang theo dõi filesystem khác, context khác | Xác định máy chạy Compose CLI và Docker Engine thực tế |
| Rebuild thường xuyên, disk tăng | Quy tắc quá rộng/ nhiều file tạm | Thu hẹp `path`, `ignore`, xem prune dangling images |
| Redis mất dữ liệu sau “cleanup” | Dùng `down -v` thay vì `down` | Không xóa named volume vô cớ; phục hồi backup nếu có |
| Service healthy nhưng thay đổi chưa đúng | Healthcheck không kiểm tra response/version mới | Kiểm thử endpoint nghiệp vụ và file/container thực tế |

### 12.1. Lệnh quan sát hữu ích

```bash
docker compose version
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 web
docker compose exec web id
docker compose exec web sh -c 'command -v stat; command -v mkdir; command -v rmdir'
docker compose exec web ls -l /app/site
```

Chỉ dùng `sh`/`ls` nếu image thực sự có; image distroless có thể không có shell. Với lab Alpine, các lệnh BusyBox cơ bản có sẵn. `docker compose logs` ghi log của tiến trình chính; các thông báo Watch có thể nằm ở **terminal Watch** chứ không nằm trong log container.

### 12.2. Kiểm chứng theo ba tầng

```mermaid
flowchart TD
    H["Sửa file trên host"]
    W{"Watch CLI phát hiện không?"}
    C{"File trong container<br/>đã đổi chưa?"}
    A{"Ứng dụng đã phục vụ<br/>nội dung/code mới chưa?"}
    E1["Kiểm tra path/ignore/.dockerignore<br/>session, version"]
    E2["Kiểm tra target, user, binary<br/>quyền ghi và build"]
    E3["Kiểm tra hot reload,<br/>restart/rebuild và cache app"]
    OK["Thành công"]
    H --> W
    W -->|"Không"| E1
    W -->|"Có"| C
    C -->|"Không"| E2
    C -->|"Có"| A
    A -->|"Không"| E3
    A -->|"Có"| OK
```

Nếu Watch báo đã đồng bộ mà container chưa có file, đừng vội sửa app. Nếu container đã có file nhưng response vẫn cũ, đừng vội thay Docker Engine. Tách từng lớp giúp chẩn đoán nhanh và tránh thao tác phá dữ liệu.

## 13. Thiết kế workflow an toàn khi có database, secrets và volume

Compose Watch hoạt động tốt nhất với **đường code/config phát triển có thể thay đổi thường xuyên**. Không nên dùng cùng chiến lược cho mọi loại dữ liệu.

### 13.1. Database và dữ liệu bền vững

- Redis/PostgreSQL giữ dữ liệu trong named volume; thay web source không đòi xóa volume.
- `rebuild` web có thể recreate container web, nhưng không cần xóa PostgreSQL/Redis data.
- Không watch thư mục data của database như một source code directory rồi sync vào `PGDATA`.
- Thay schema cần **migration được thiết kế và kiểm thử**, không phải file watcher tự chép trực tiếp dữ liệu database.
- `docker compose down -v` có thể xóa named volumes; không dùng nó để “khắc phục” lỗi sync.

### 13.2. Secrets

- Không đặt secret thật trong thư mục Watch source hoặc build context.
- Dùng `secrets`/secret manager và cấp đúng service cần tiêu thụ.
- Đừng nghĩ sửa file secret rồi sync sẽ tự rotate token hoặc đổi password server-side.
- Không bật Watch trên môi trường dùng chung có bí mật production nếu không có chính sách rõ ràng về đường truyền, file permissions, logging và quyền Docker Engine.

### 13.3. Network và healthcheck

- Healthcheck chạy **bên trong container**, nên dùng cổng container, không dùng host published port.
- Khi `rebuild` recreate web, `depends_on: service_healthy` giúp điều phối startup, nhưng app vẫn cần retry nếu Redis mất kết nối sau đó.
- Watch không tự tạo zero-downtime rollout; restart/recreate web có thể làm rớt request đang chạy.
- Khi kiểm tra kết quả thay đổi, gọi **endpoint ứng dụng thật** như `/message` hoặc `/version`, không chỉ kiểm tra container đang `Up`.

### 13.4. Project và lifecycle

- Cùng project và volume key giúp giữ named volume giữa những lần recreate thông thường.
- Đổi `-p` hoặc project name có thể tạo volume khác, làm dữ liệu trông như mất.
- Hai project CI/dev trên cùng Engine vẫn dùng chung không gian host port; tránh cùng publish `18080`.
- Kết thúc Watch session không đồng nghĩa đã dọn mọi container, network và volume; luôn kiểm tra `docker compose ps` rồi cleanup có chủ đích.

## 14. Checklist áp dụng Compose Watch theo phiên bản

1. **Kiểm tra `docker compose version`** — không dựa vào Docker Engine version hoặc trường `version` trong YAML.
2. **Kiểm tra `docker compose watch --help` và `up --help`** để biết entrypoint/tùy chọn hiện có.
3. **Chọn action theo phiên bản:** 2.22+ sync/rebuild; 2.23+ sync+restart; 2.32+ restart/sync+exec.
4. **Dùng `build` cho service phát triển** khi cần rebuild từ nguồn cục bộ.
5. **Chọn `path` đúng project directory**; không đưa glob vào `path`.
6. **Đối chiếu `target` với Dockerfile và đường dẫn app thật**.
7. **Ignore cache, dependencies host, file tạm và secrets**; xem cả `.dockerignore`.
8. **Kiểm tra image có stat/mkdir/rmdir** và user runtime ghi được vào target; không dùng quyền rộng vô cớ.
9. **Không trộn bind mount và Watch sync chồng lên cùng cây tệp**.
10. **Phân biệt sync và hot reload:** process có thực sự đọc lại file không?
11. **Thay dependency/Dockerfile thì rebuild**, không cố giải quyết bằng sync.
12. **Kiểm tra cả file container và response ứng dụng** sau mỗi thay đổi.
13. **Bảo vệ named volume và secrets**, không dùng `down -v` để giải quyết Watch.
14. **Với Compose cũ, chọn fallback được kiểm thử** thay vì action chưa hỗ trợ.
15. **CI/release dùng build và test có thể tái tạo**, không phụ thuộc trạng thái container đã sync trên laptop.

## 15. Bài tập tự kiểm tra

### Câu 1 — Compose 2.22 và sync+restart

Máy có Docker Compose `2.22.x`. Cấu hình sau có phù hợp phiên bản không?

```yaml
develop:
  watch:
    - action: sync+restart
      path: ./server.py
      target: /app/server.py
```

**Đáp án:** Không nên dùng `sync+restart` nếu bản đó chưa hỗ trợ; action này được bổ sung từ **2.23.0**. Với 2.22, dùng `rebuild` cho code cần restart hoặc `sync` khi app có hot reload.

### Câu 2 — Sync có tự restart Python không?

`server.py` được import lúc process khởi động, không có reloader. Watch dùng `action: sync` cho file này. File trong container đã đổi. Request mới có chắc dùng code mới không?

**Đáp án:** Không. `sync` cập nhật file; ứng dụng không tự nạp lại code nếu không có hot reload. Dùng `sync+restart` khi hỗ trợ hoặc `rebuild`.

### Câu 3 — Sửa dependencies thì action nào?

Bạn thêm một thư viện vào `requirements.txt` nhưng chỉ khai báo rule `sync` cho thư mục source. Có đủ không?

**Đáp án:** Không. Dependency mới cần được cài vào image/runtime theo Dockerfile. Dùng rule `rebuild` cho `requirements.txt` và xác minh image mới.

### Câu 4 — Tại sao không thấy file node_modules trên container?

Watch khai báo:

```yaml
- action: sync
  path: ./web
  target: /app/web
  ignore:
    - node_modules/
```

File `./web/node_modules/x` có kích hoạt sync không?

**Đáp án:** Không, vì `ignore` được tính tương đối với `path: ./web` và loại thư mục `node_modules/`. Điều này giúp tránh sync dependencies từ host khác OS/arch.

### Câu 5 — Chạy up -d có tự Watch không?

`compose.yaml` chứa `develop.watch` nhưng bạn chỉ chạy `docker compose up -d`. Sau đó sửa source mà container không cập nhật. Vì sao?

**Đáp án:** Watch cần một watcher đang chạy, như `docker compose up --watch` hoặc `docker compose watch`. Chỉ khai báo YAML không đủ.

### Câu 6 — CMD mới trong Compose 2.32

Máy có Compose 2.32+; ứng dụng có helper `/app/bin/reload-config`. Bạn muốn chép config rồi chạy helper mà không restart toàn bộ service. Action nào phù hợp?

**Đáp án:** `sync+exec` với `path`, `target` và `exec.command`, sau khi kiểm tra quyền, binary và tác động phụ.

### Câu 7 — restart khác sync+restart thế nào?

`action: restart` nhìn thấy file `./dev/trigger` đổi. Container có tự nhận nội dung file trigger không?

**Đáp án:** Không. `restart` chỉ restart container. `sync+restart` mới có bước chép file theo `target` rồi restart.

### Câu 8 — Vì sao target permission denied?

Dockerfile đặt `USER app` nhưng thư mục `/app/site` do root sở hữu và chỉ root có quyền ghi. Watch báo permission denied. Cách sửa phù hợp?

**Đáp án:** Đảm bảo directory target thuộc user runtime hoặc có quyền ghi đúng mục đích, ví dụ `COPY --chown=app:app` trong Dockerfile. Không mặc định dùng `chmod -R 777`.

### Câu 9 — Bind mount và Watch trùng đường dẫn

Một service khai báo cả `./src:/app/src` và Watch `sync ./src → /app/src`. Có nên coi hai cơ chế bổ trợ mà không cần chỉnh sửa không?

**Đáp án:** Không. Chúng chồng chéo và có thể gây warning/bỏ qua watch rule; chọn một cơ chế cho cùng cây file.

### Câu 10 — Rebuild có phá named volume Redis không?

Lab chỉ rebuild service web. Redis đang dùng `cache_data:/data` và không có Watch rule. Dữ liệu Redis có bị xóa chỉ vì web rebuild không?

**Đáp án:** Thông thường **không**. Named volume có vòng đời riêng; không dùng `down -v` trong cleanup nếu muốn giữ dữ liệu.

### Câu 11 — Thay đổi có được đóng gói vào release image chưa?

Bạn dùng `sync` để cập nhật `message.txt` trong container dev rồi push image cũ lên registry. Image release có chắc chứa thông điệp mới không?

**Đáp án:** Không. Sync vào container đang chạy không thay image đã build. Cần rebuild/push image mới, kiểm thử trên artifact mới và dùng version/tag/digest phù hợp.

### Câu 12 — Máy cũ chưa có Watch

Bạn dùng Compose V2 cũ không nhận `develop.watch`. Hai fallback nào đáp ứng nhu cầu phát triển?

**Đáp án:** Dùng bind mount với reloader của app, hoặc build/up lại thủ công (`docker compose build web`, `docker compose up -d --no-deps web`). Không cố dùng action mới trên CLI chưa hỗ trợ.

---

## Tài liệu tham khảo

- [Docker Docs — Use Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Docs — Compose Develop Specification](https://docs.docker.com/reference/compose-file/develop/)
- [Docker Docs — docker compose watch](https://docs.docker.com/reference/cli/docker/compose/watch/)
- [Docker Docs — docker compose up và --watch](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Compose quickstart có ví dụ Watch](https://docs.docker.com/compose/gettingstarted/)
- [Docker Compose Release v2.23.0 — bổ sung sync+restart](https://github.com/docker/compose/releases/tag/v2.23.0)
- [Docker Compose Release v2.32.0 — bổ sung restart và sync+exec](https://github.com/docker/compose/releases/tag/v2.32.0)
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)

**Ghi nhớ:** Docker Compose Watch giúp rút ngắn vòng **sửa mã → quan sát kết quả**, nhưng phải dùng **đúng khả năng phiên bản Compose**. Với **2.22.0+**, bắt đầu từ `sync` và `rebuild`; **2.23.0+** có `sync+restart`; **2.32.0+** có thêm `restart` và `sync+exec`. Luôn phân biệt **file đã sync**, **process đã reload** và **image đã rebuild**. Chọn `path`/`target` đúng, kiểm tra quyền của user trong image, tránh sync dependency/secrets, giữ named volumes an toàn và dùng build/test xác định được khi đưa sản phẩm vào CI hoặc triển khai.
