# Phân biệt bind mount, đồng bộ tệp và build lại image

> **Chương:** Quy trình phát triển  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Bạn sửa một dòng HTML, Python hoặc JavaScript trên laptop. Bao lâu sau container nhìn thấy dòng mới? Có phải khởi động lại service không? Image đã thay đổi chưa? Điều gì xảy ra khi xóa container và tạo lại trên máy CI?

Trong quy trình phát triển với Docker Compose, ba cơ chế thường bị lẫn với nhau:

1. **Bind mount:** gắn một file/thư mục host vào filesystem của container; không sao chép source vào image.
2. **Đồng bộ tệp:** một công cụ theo dõi thay đổi (đặc biệt là **Docker Compose Watch**, cấu hình `develop.watch`) chuyển những file thay đổi từ workspace vào container; không nhất thiết thay image.
3. **Build lại image:** chạy Docker build để tạo image mới từ Dockerfile/build context; sau đó cần tạo/cập nhật container dùng image mới.

Ba cách giải quyết những nhu cầu khác nhau. Một thay đổi được nhìn thấy trong container nhờ bind mount hoặc sync **không có nghĩa nó tồn tại trong image để người khác triển khai**. Ngược lại, việc rebuild image **không bảo đảm** ứng dụng đang chạy nhìn thấy nội dung mới nếu có bind mount che khuất thư mục trong image.

Bài học trình bày cơ chế, ưu nhược điểm, vòng đời, bảo mật, tình huống lựa chọn và một bài thực hành **ba service cùng phục vụ tệp HTML** để thấy sự khác biệt một cách trực tiếp.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài này, bạn có thể:

1. Xác định nội dung một file trong container đến từ **image layer**, **bind mount** hay **đồng bộ vào writable layer** của container.
2. Phân biệt tốc độ phản ánh thay đổi, nhu cầu restart process, tác động lên image/container và tính tái tạo của ba cơ chế.
3. Dùng `volumes: type: bind` cho thao tác phát triển tức thời nhưng biết rủi ro mount che nội dung image, quyền file và hiệu năng.
4. Cấu hình `develop.watch` với `action: sync`, `sync+restart` và `rebuild` phù hợp loại thay đổi.
5. Biết khi nào phải chạy `docker compose build`, `docker compose up -d --build` hoặc tái tạo container, thay vì chờ file tự cập nhật.
6. Thiết kế quy trình phát triển có live reload, đồng thời tách khỏi quy trình CI/production dùng image đã build, kiểm thử và định danh rõ ràng.
7. Kiểm chứng bằng `docker compose config`, `exec`, `ps`, ID container, logs và nguồn mount thực tế.
8. Tránh đồng bộ secrets, thư mục dependency/cache và dữ liệu database ngoài ý muốn.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop đang chạy; Docker Compose V2 có hỗ trợ **Compose Watch** nếu muốn làm phần sync/rebuild tự động:

```bash
docker compose version
docker compose watch --help
docker version
```

Các ví dụ dùng image `python:3.12-alpine`, không cần cài Python trên host. Lần build đầu cần tải image từ registry nếu máy chưa có. Những bản Compose V2 cũ hoặc triển khai Compose khác có thể thiếu một số tính năng `develop.watch`; hãy kiểm tra phiên bản thực tế trước khi làm lab.

## 2. Ba cơ chế, ba nguồn sự thật khác nhau

### 2.1. Sơ đồ đường đi của thay đổi

```text
                      Developer sửa ./src/index.html
                                   |
                   +---------------+---------------+
                   |               |               |
                   v               v               v
              BIND MOUNT       FILE SYNC       IMAGE REBUILD
                   |          (Compose Watch)       |
                   |               |                |
        Host directory được  Watch phát hiện   Docker build đọc
        gắn vào container    thay đổi và copy  build context
                   |          vào container         |
                   v               v                v
         /app là mount       /app được cập      Image mới chứa
         của host source     nhật file bản sao  file từ COPY
                   |               |                |
                   |               |         Tạo lại/cập nhật
                   |               |         container chạy image
                   v               v                v
             Process đọc file ở /app tại runtime
```

| Câu hỏi | Bind mount | Đồng bộ tệp (sync) | Build lại image |
|---|---|---|---|
| **Nguồn thay đổi ban đầu** | File/thư mục host | File/thư mục host do watcher quan sát | Dockerfile, build context, dependencies |
| **Cơ chế đưa nội dung vào container** | Filesystem mount | Chép file theo sự kiện/thao tác sync | Image mới, rồi container được cập nhật |
| **Có sửa image hiện có?** | **Không** | **Không** với sync thuần | **Có tạo image build mới** nếu nội dung/layer thay đổi |
| **Cần tiến trình theo dõi chạy?** | Không | **Có** với Compose Watch | Không nếu build thủ công; **có** nếu auto-rebuild qua Watch |
| **Có tự restart app?** | Không | `sync`: không; `sync+restart`: có restart container | Rebuild/redeploy thường dẫn tới container mới |
| **File còn trong image sau khi publish?** | Không do bind mount | Không do sync thuần | Có nếu được đưa vào image đúng cách |
| **Sau xóa/recreate container** | Có nếu host source vẫn tồn tại và mount lại | Bản sync trước có thể mất; cần build/initial sync/sync lại | Image chứa artifact đã build; có thể tạo lại container từ image |
| **Tình huống thường dùng** | Local hot reload, edit source trực tiếp | Dev sync qua Desktop/remote khi bind không phù hợp | Đổi dependencies, OS packages, Dockerfile, runtime/build artifacts |

**Phân biệt nơi dữ liệu thật sự nằm:** Bind mount dùng dữ liệu host; Compose Watch sync cập nhật file trong filesystem container (thường lớp ghi của container nếu không có mount khác); Docker build tạo artifact trong **image**. Nếu dùng named volume trên cùng target, nó có thể che nội dung từ image hoặc nhận dữ liệu theo quy tắc mount riêng; hãy xem mount thực tế.

### 2.2. Sửa file và làm process nhận thay đổi là hai việc

Một HTTP server phục vụ file HTML tĩnh thường đọc file khi có request mới. Nếu file đổi, request kế tiếp có thể thấy nội dung mới mà không restart process. Nhưng ứng dụng Node/Python/Java đã **import module và giữ code trong bộ nhớ** có thể vẫn chạy phiên bản cũ dù file trên disk đã đổi.

Vì vậy khi nói “hot reload”, cần hỏi hai tầng:

1. **Filesystem:** container đã thấy file mới chưa?
2. **Application:** process đã nạp lại code/config mới chưa?

Bind mount và `sync` giải quyết tầng một. Tầng hai cần framework watch/reload, lệnh restart hoặc cơ chế hỗ trợ riêng. `sync+restart` xử lý bằng cách restart container sau khi sync, còn `rebuild` thường tạo lại container từ image mới.

## 3. Bind mount: container nhìn trực tiếp filesystem host

### 3.1. Cú pháp Compose

Short syntax:

```yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--directory", "/app"]
    volumes:
      - ./src:/app:ro
```

Long syntax rõ ràng hơn:

```yaml
services:
  web:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--directory", "/app"]
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
        bind:
          create_host_path: false
```

`source: ./src` là đường dẫn **host**, được Compose phân giải tương đối theo thư mục gốc của cấu hình Compose (thông thường là thư mục của Compose file đầu khi dùng `-f` nhiều file). `target: /app` là đường dẫn **trong container**. `read_only: true` cho phép ứng dụng đọc code/config nhưng không ghi ngược qua mount đó. `create_host_path: false` tránh tự tạo thư mục host rỗng khi gõ sai source.

Đối với các file phát triển cần ghi từ container, có thể dùng bind read-write có chủ đích. Không mở quyền ghi rộng chỉ để tránh xử lý lỗi UID/GID.

### 3.2. Dòng thời gian khi sửa source

```text
T0: docker compose up -d web
    Image chứa /app/index.html phiên bản A.

T1: Bind mount ./src -> /app đã hoạt động.
    Nội dung ở /app đến từ ./src, che nội dung /app trong image.

T2: Developer sửa ./src/index.html thành B.
    Đường dẫn /app/index.html trong container đọc được B.

T3: Docker image vẫn giữ phiên bản A (nếu build trước lúc sửa).
    Không có build mới chỉ vì host file đã đổi.

T4: Xóa và tạo lại container vẫn mount ./src -> /app.
    Container lại nhìn thấy bản hiện có trên host, miễn mount còn đúng.
```

**Ưu điểm:** đơn giản, không cần tiến trình sync, phản ánh thay đổi file nhanh theo khả năng filesystem; phù hợp local source code và cấu hình thử nghiệm.

**Hạn chế:** phụ thuộc đường dẫn host/daemon, file sharing trên Docker Desktop, quyền truy cập và hiệu năng; dữ liệu cập nhật không nằm trong image. Có thể không dùng được theo cùng cách với daemon từ xa vì bind source nằm trên filesystem daemon.

### 3.3. Mount che khuất nội dung image

Giả sử Dockerfile đã `COPY . /app` hoặc tạo `/app/node_modules`, rồi Compose mount `./src:/app`. Tại runtime, mount host lên `/app` sẽ **che** những file đã có tại đó trong image. Lỗi thường thấy:

- Source host không có `node_modules`, nhưng image đã cài dependencies trong `/app/node_modules`; sau bind mount, ứng dụng báo thiếu package.
- Image có cấu hình mặc định `/app/config.yaml`, nhưng thư mục source host không có file đó; ứng dụng báo không tìm thấy config.
- Mount nhầm thư mục trống do viết sai source; app tưởng image không có file.

Giải pháp: mount **phạm vi hẹp** (`./src:/app/src` thay vì toàn `/app`), đặt dependencies ở thư mục không bị mount che, hoặc dùng cơ chế sync chọn lọc. Không mặc định tạo named volume ở mọi đường dẫn chỉ để che vấn đề mount.

### 3.4. Container ghi file sẽ tác động tới host

Nếu mount ở chế độ read-write, thay đổi trong container đối với file mount có thể sửa/xóa **file host**. Điều này có thể phù hợp với code generator hoặc formatter, nhưng là rủi ro với secrets và source quan trọng.

- Với source đọc thuần: chọn read-only khi khả thi.
- Với output build: chỉ mount một thư mục output được quản lý, tránh mount cả home directory.
- Với DB: dùng named volume hoặc storage phù hợp, không lẫn source code mount với data directory.

## 4. Đồng bộ tệp: Compose Watch chuyển file từ workspace vào container

### 4.1. Khái niệm đồng bộ khác với mount

**File synchronization** trong bài này chủ yếu nói đến **Docker Compose Watch**, cấu hình `develop.watch`. Watch theo dõi file trong workspace của **máy chạy Compose CLI**, sau đó thực hiện hành động theo rule: sync file vào container, sync rồi restart, hoặc rebuild.

Với `action: sync`, container có **bản sao file riêng**, không phải một bind mount trực tiếp tới host path. Khi Watch **không chạy**, sửa file host sẽ **không tự cập nhật** bản sao đã sync. Điều này khác bind mount, nơi mount vẫn tồn tại dù terminal đóng.

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
          initial_sync: true
          ignore:
            - __pycache__/
```

Các trường:

| Trường | Vai trò |
|---|---|
| `develop.watch` | Danh sách luật theo dõi thay đổi khi chế độ Watch hoạt động |
| `action: sync` | Sao chép thay đổi phù hợp từ host vào target trong container; không rebuild image |
| `path: ./src` | File/thư mục nguồn theo dõi tại workspace/project |
| `target: /app` | Đích **trong container**, cần tồn tại/cho phép ghi theo cơ chế sync |
| `initial_sync: true` | Với phiên bản hỗ trợ, kiểm tra và đồng bộ ban đầu khi Watch khởi động/khôi phục để tránh lệch file |
| `ignore` | Loại file/thư mục không muốn Watch theo dõi trong rule đó |

Watch là chức năng của Docker Compose V2 hiện đại. Các action và trường như `initial_sync`/`sync+restart` được bổ sung theo từng phiên bản; không giả định mọi CLI cài từ trước đều hỗ trợ.

### 4.2. Cách khởi động Watch

Phương án chạy Compose cùng Watch trong terminal:

```bash
docker compose up --watch
```

Hoặc khởi động các service ở chế độ nền trước, sau đó chạy Watch trong terminal riêng:

```bash
docker compose up -d --build
docker compose watch
```

Đây là **hai workflow thay thế**; không cần chạy cả hai đồng thời trên cùng project. Khi dùng cách thứ hai, để terminal `docker compose watch` tiếp tục chạy và quan sát sự kiện. Thoát Watch bằng tổ hợp dừng của terminal (thường Ctrl+C). Các container vốn chạy ở chế độ nền có thể vẫn tiếp tục hoạt động, nhưng đồng bộ tự động dừng.

Không gộp `-d` với `--watch` rồi mặc định tin chúng có hành vi như khởi chạy một service daemon riêng; dùng cách tách `up -d` và `watch` khi muốn dễ kiểm soát.

### 4.3. Đồng bộ không nhất thiết khiến ứng dụng reload

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
```

Khi file `./src/main.py` thay đổi, Compose Watch có thể cập nhật `/app/src/main.py`. Nhưng nếu Python process đã import code và không có auto-reload, logic đang chạy có thể vẫn là phiên bản cũ. Tương tự, JVM đã nạp class và Node process đã import module có thể cần restart/hot reload ở tầng ứng dụng.

**Lựa chọn:**

- Chỉ cần file mới trên disk (HTML/static asset, file mà app đọc lại khi cần): `sync`.
- Cần nạp lại code mà framework có reloader: `sync` + lệnh dev server có `--reload` hoặc tương đương.
- Cần restart process sau thay đổi và Compose hỗ trợ: `sync+restart`.
- Cần thay dependencies/runtime/build artifact: `rebuild`.

### 4.4. `sync+restart`: sync file và restart container

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync+restart
          path: ./config
          target: /app/config
          initial_sync: true
```

Rule này phù hợp với ứng dụng **đọc config một lần khi startup**, không có cơ chế reload. File thay đổi được đồng bộ, sau đó container được restart để ứng dụng nạp lại. Không có yêu cầu build image mới chỉ vì đổi config.

**Cảnh báo:** Restart có thể ngắt request, connection và công việc đang chạy. Với worker, phải có graceful shutdown và idempotency; với database, không sử dụng cơ chế file sync/restart cho data directory PostgreSQL.

### 4.5. Watch cần công cụ và quyền trong container

Để sync, runtime/container phải đáp ứng các yêu cầu từ Compose Watch và Docker Engine đang sử dụng. Theo hướng dẫn của Docker, image thường cần các utility hệ thống như `stat`, `mkdir`, `rmdir` để xử lý file sync; process/container target phải có quyền ghi phù hợp.

Nếu Dockerfile có `USER app` nhưng `/app` thuộc root và user `app` không được ghi, Watch có thể báo `permission denied` dù rule `path/target` đúng. Giải quyết bằng owner/permission phù hợp ngay trong image, ví dụ `COPY --chown=app:app ...` sau khi tạo user, thay vì chạy container root hoặc mở `chmod -R 777` vô điều kiện.

### 4.6. Không đồng bộ mọi thứ theo `path: .` nếu không cần

Đừng để Watch sao chép cả repository chứa:

- `.git/`, cache, build output, thư mục dependency lớn như `node_modules/`.
- Virtualenv, log, file tạm do app ghi ngược vào source.
- `.env` thật, private keys, token, `secrets/` hoặc database files.

Chọn `path` hẹp và `ignore` đúng với layout. Những file nhạy cảm vẫn cần được bảo vệ từ nguồn — `ignore` chỉ ngăn sync theo rule, không phải mã hóa hay phân quyền.

## 5. Build lại image: thay đổi artifact dùng để tạo container

### 5.1. Image khác với container đang chạy

Một Dockerfile có thể khai báo:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY src/ /app/
CMD ["python", "-m", "http.server", "8000", "--directory", "/app"]
```

Lệnh build sẽ tạo image chứa bản sao file `src/` tại thời điểm build:

```bash
docker compose build web
```

**Build image không tự bảo đảm container `web` đang chạy được thay thế ngay.** Với workflow Compose thông thường, dùng:

```bash
docker compose up -d --build web
```

Lệnh `up --build` có thể build rồi tạo/recreate container nếu image/config thay đổi; sau đó service sẽ dùng image phù hợp. Khi cần buộc recreate vì mục đích kiểm thử, có tùy chọn `--force-recreate`, nhưng dùng thận trọng vì nó làm mất writable layer của container cũ và có thể gián đoạn service.

### 5.2. Build cache không phải dấu hiệu “không dùng file mới”

Docker Build có cache theo các bước Dockerfile và context. Nếu file của `COPY src/ /app/` đổi, layer tương ứng có thể phải rebuild; các layer độc lập trước đó vẫn được tái sử dụng. Không cần `--no-cache` cho mọi lần sửa file.

Một build có log `CACHED` ở những layer không liên quan **không có nghĩa image cuối vẫn cũ**. Hãy xác minh:

- File đúng nằm trong **build context**?
- `.dockerignore` có loại nó ra không?
- Dockerfile có `COPY` đúng source/target không?
- Có đang chạy container từ image tag khác hoặc file `-f` khác không?
- Có bind mount/named volume che nội dung vừa build tại runtime không?

Chỉ dùng `docker compose build --no-cache` có chủ đích khi chẩn đoán cache hoặc cần buộc một quá trình build lại hoàn toàn; nó tốn thời gian, bandwidth và không chữa được mount path sai.

### 5.3. Khi nào bắt buộc cân nhắc rebuild?

| Thay đổi | Thường cần làm gì? | Vì sao |
|---|---|---|
| Sửa HTML/CSS/JS được server đọc mỗi request | Bind hoặc `sync` thường đủ | Không đổi runtime/dependency |
| Sửa code Python/Node khi dev server có hot reload | Bind hoặc `sync` + reloader | File mới được nạp lại ở tầng ứng dụng |
| Đổi config app chỉ đọc lúc startup | `sync+restart` hoặc restart sau bind/sync | Process cần nạp lại config |
| Đổi `requirements.txt`, `package-lock.json` | **Rebuild image** (nếu dependencies cài trong Dockerfile) | Cần chạy lại bước cài dependencies |
| Đổi `Dockerfile`, base image, OS packages | **Rebuild image** | Thay filesystem/runtime/cấu hình image |
| Đổi build argument/compile-time setting | Build lại với input mới | Có thể làm thay artifact/layer |
| Đổi `compose.yaml` về port, env, mount | `docker compose up -d` để áp model/recreate khi cần | Không tự xảy ra chỉ nhờ Watch sync code |
| Đổi secret runtime | Quy trình cấp lại secret/reload riêng | Không nhúng secret vào image; không sync secret bừa bãi |
| Đổi schema PostgreSQL | Migration có kiểm soát, backup | Không sửa schema chỉ bằng sync source hay rebuild image |

### 5.4. Watch có thể tự kích hoạt rebuild

```yaml
services:
  web:
    build:
      context: .
    develop:
      watch:
        - action: rebuild
          path: ./src
        - action: rebuild
          path: ./Dockerfile
```

Khi `docker compose watch` đang chạy và file khớp rule thay đổi, Compose thực hiện rebuild và cập nhật service theo cơ chế hỗ trợ. **Watch không phải một trigger build vĩnh viễn khi terminal đã dừng**; đóng Watch rồi sửa file sẽ không tự build lại image.

Trường `action: rebuild` **không cần `target`** vì nó không sync file vào một đường dẫn trong container; nó kích hoạt build từ Dockerfile/build context. File thay đổi phải thực sự được dùng trong build để image đổi như mong đợi.

## 6. Chọn chiến lược theo mục tiêu của phiên phát triển

| Mục tiêu cụ thể | Chiến lược thường hợp lý | Điều cần thiết kế thêm |
|---|---|---|
| Sửa code local thường xuyên, môi trường Linux bind nhanh | Bind mount source cần thiết | Dev server tự reload, quyền file, mount hẹp |
| Có nhiều file nhỏ, bind mount Desktop chậm | Compose Watch `sync` | Event watcher, ignore, initial sync, quyền target |
| Không muốn container có quyền ghi ngược lên source host | `sync` hoặc bind read-only | Không sync file nhạy cảm; target có quyền đúng |
| File config thay nhưng app chỉ đọc khi start | `sync+restart` hoặc bind + restart | Graceful shutdown, tránh state mất trong writable layer |
| Dependencies/OS runtime thay | Rebuild | Dockerfile cache hợp lý, lockfile, kiểm thử sau build |
| Cần artifact tái tạo và phát hành cho CI/production | Build image, test, tag/digest/push | Không phụ thuộc vào file chỉ tồn tại trên laptop |
| Cần cập nhật frontend tĩnh nhưng không đụng backend process | Bind hoặc sync chỉ static subtree | Cache trình duyệt/HTTP và hành vi serve file |
| Thay file generated ra host | Bind mount output hẹp (RW khi cần) | UID/GID, xung đột ghi đồng thời, cleanup |
| Một monorepo nhiều service độc lập | Watch rules hẹp theo service/path | Tránh rebuild mọi service trên mỗi lần gõ phím |
| Database data và upload cần persistence | Named volume hoặc bind có quản trị riêng | Backup/restore, quyền, consistency; không dùng sync code thay storage |

**Không cần chọn độc nhất một cơ chế cho cả stack.** API có thể dùng bind mount để live reload, worker dùng Watch sync+restart và image database giữ nguyên với named volume. Cách chọn nên dựa vào **loại file**, **vòng đời ứng dụng** và **môi trường runtime**.

## 7. Bài lab: so sánh ba service đọc cùng source HTML

Lab dùng một nguồn `src/index.html` và ba service:

- `bind_web`: bind mount `./src` vào `/app`.
- `sync_web`: không bind mount; Compose Watch đồng bộ `./src` vào `/app`.
- `rebuild_web`: không bind mount; Compose Watch tự rebuild image khi `./src` thay đổi.

Tất cả dùng Dockerfile Python static HTTP server. Vì Python `http.server` đọc file tĩnh cho từng request, sự khác biệt quan sát chủ yếu đến từ **file trong container đã cập nhật hay chưa**, không phụ thuộc framework hot reload.

### 7.1. Tạo cấu trúc lab

```text
compose-dev-workflows-lab/
  compose.yaml
  Dockerfile
  .dockerignore
  src/
    index.html
```

Trên Bash:

```bash
mkdir -p compose-dev-workflows-lab/src
cd compose-dev-workflows-lab
```

Trên PowerShell, tạo thư mục tương đương bằng `New-Item -ItemType Directory -Force compose-dev-workflows-lab/src` rồi `Set-Location compose-dev-workflows-lab`.

File `src/index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Compose Dev Workflows</title></head>
  <body><h1>Phiên bản A</h1><p>training-only</p></body>
</html>
```

Trong bài lab, chỉ thay chữ **`Phiên bản A`** thành **`Phiên bản B`** ở một bước sau. Không sử dụng file thật có dữ liệu nhạy cảm.

### 7.2. Dockerfile và .dockerignore

`Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY src/ /app/

EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0", "--directory", "/app"]
```

`.dockerignore`:

```gitignore
.git/
.env
.env.*
secrets/
**/__pycache__/
**/*.pyc
```

Dockerfile copy source tại **thời điểm build**; `.dockerignore` giảm context và hạn chế đưa một số file không liên quan/nhạy cảm vào build. Tuy nhiên, việc ignore không mã hóa hay tự xóa secret đã bị lộ; phải giữ secrets ngoài source và quản lý chúng theo cơ chế phù hợp.

### 7.3. File compose.yaml đầy đủ

```yaml
name: compose-dev-workflows-lab

services:
  bind_web:
    build:
      context: .
    ports:
      - "127.0.0.1:18081:8000"
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
        bind:
          create_host_path: false

  sync_web:
    build:
      context: .
    ports:
      - "127.0.0.1:18082:8000"
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app
          initial_sync: true
          ignore:
            - __pycache__/

  rebuild_web:
    build:
      context: .
    ports:
      - "127.0.0.1:18083:8000"
    develop:
      watch:
        - action: rebuild
          path: ./src
        - action: rebuild
          path: ./Dockerfile
```

**Phân tích:**

| Service | File `/app/index.html` khi container chạy | Tác động khi sửa `./src/index.html` và Watch đang chạy |
|---|---|---|
| `bind_web` | File trên **bind mount** (host) | Nội dung host thay đổi được nhìn thấy qua mount, không rebuild |
| `sync_web` | Bản file trong filesystem container, ban đầu từ image rồi được **sync** | Watch chép file mới; image không thay đổi chỉ vì sync |
| `rebuild_web` | File `COPY` từ image | Watch rebuild rồi cập nhật service; container có thể được recreate |

**Giới hạn:** Đây là lab Linux containers. Cổng host `18081`–`18083` chỉ bind loopback để không vô tình publish HTTP demo ra toàn mạng. Nếu các cổng bị dùng, đổi chúng sang ba cổng loopback còn trống. Trên Docker Desktop, port mapping đi qua cơ chế VM/network riêng; người học cần kiểm tra cổng thực tế trên máy mình.

**Vì sao không đặt `volumes: ./src:/app` ở `sync_web` hoặc `rebuild_web`?** Vì bind mount sẽ che file tại `/app` và làm thí nghiệm về sync/image trở nên sai lệch: một file host có thể hiển thị dù Watch chưa chạy hoặc image chưa rebuild.

### 7.4. Build và chạy lần đầu

Trong thư mục lab:

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
```

Kỳ vọng ba service đều running. Kiểm tra nội dung **trong từng container**, không phụ thuộc HTTP client host:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

Ban đầu cả ba đều chứa **`Phiên bản A`**. Cùng một nội dung không có nghĩa source data đến từ cùng một nơi.

Có thể kiểm thử qua HTTP từ Bash/terminal có `curl`:

```bash
curl http://127.0.0.1:18081/
curl http://127.0.0.1:18082/
curl http://127.0.0.1:18083/
```

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Có thể dùng `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:18081/` và xem thuộc tính `Content`, hoặc chỉ kiểm tra bằng `docker compose exec -T` như trên.

### 7.5. Thử khi CHƯA chạy watcher

Đầu tiên **chưa** gọi `docker compose watch`. Sửa `src/index.html` trên host: đổi `Phiên bản A` thành `Phiên bản B`, lưu file, rồi chạy:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

**Kỳ vọng trong lab mới:**

- `bind_web` thấy **B**: bind mount đang nối trực tiếp host path tới container.
- `sync_web` vẫn thấy **A**: chưa có tiến trình Watch đồng bộ; không có bind mount.
- `rebuild_web` vẫn thấy **A**: chưa build lại image và chưa thay container.

Đây là minh chứng quan trọng nhất: **sửa source trên host không tự làm image mới; đồng bộ chỉ diễn ra khi cơ chế theo dõi đang chạy**.

### 7.6. Khởi động Watch và kiểm tra đồng bộ ban đầu

Giữ ba service đang chạy và mở **terminal thứ hai tại cùng thư mục dự án**:

```bash
docker compose watch
```

Để cửa sổ Watch hoạt động. Vì `sync_web` dùng `initial_sync: true`, phiên bản Compose hỗ trợ sẽ kiểm tra/đồng bộ lại nội dung theo rule khi bắt đầu Watch. Để phép thử rõ ràng, sau khi Watch đã khởi động, sửa `src/index.html` từ **B** thành **C**:

```html
<h1>Phiên bản C</h1>
```

Chỉ thay dòng `h1` đang có bằng dòng này; giữ cấu trúc HTML hợp lệ. Sau khi Watch báo đã xử lý sự kiện, kiểm tra tại **terminal đầu tiên**:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

**Kỳ vọng:**

- `bind_web` thấy C do bind mount.
- `sync_web` thấy C do Watch `sync` đã chuyển file; không cần build image.
- `rebuild_web` thấy C sau khi Watch **rebuild và cập nhật** container. Quá trình này có thể lâu hơn sync, và service có thể tạm unavailable trong lúc recreate.

**Không kiểm tra quá sớm:** Watch xử lý sự kiện, rebuild/image update và khởi động container là các bước bất đồng bộ với thao tác lưu file. Quan sát log ở terminal Watch; khi rebuild hoàn tất và container running, thực hiện lại lệnh `exec`. Nếu dùng browser, cache trình duyệt cũng có thể khiến kết quả hiển thị chưa đổi; `exec cat` loại bỏ nhiễu này.

### 7.7. Kiểm chứng container nào bị thay thế

Ghi ID container trước khi đổi từ B sang C (hoặc làm lại một vòng thay đổi D sau khi đã quan sát lần đầu):

```bash
docker compose ps -q bind_web
docker compose ps -q sync_web
docker compose ps -q rebuild_web
```

Sau khi Watch xử lý một thay đổi tiếp theo, so sánh:

- `bind_web`: thường **cùng container ID**; file thay đổi nhờ host mount.
- `sync_web`: thường **cùng container ID**; bản file trong container được cập nhật.
- `rebuild_web`: container **thường được thay thế/recreate** khi Watch rebuild đưa image mới vào chạy, nên ID có thể đổi.

Không dựa vào ID như chỉ báo duy nhất về nội dung: có trường hợp build cache cho kết quả image không thay đổi, hoặc bạn đã tạo lại service do thao tác khác. Kết hợp **Watch log, ID, file trong container và hình thức mount**.

### 7.8. Kiểm tra bind mount thực tế

Lấy ID container `bind_web`:

```bash
docker compose ps -q bind_web
```

Thay `CONTAINER_ID` bằng ID đã lấy:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Đối với `bind_web` bạn sẽ thấy mount `Type=bind` với `Destination=/app`. Đối với `sync_web` hoặc `rebuild_web`, không có bind mount `./src` vào `/app` theo cấu hình lab. Đó là cách chứng minh nguồn tệp thực tế, thay vì chỉ thấy ba file giống nhau rồi cho rằng cách triển khai giống nhau.

Nếu inspect toàn bộ container, chú ý metadata có thể chứa environment/config nhạy cảm ở dự án thật. Chỉ truy xuất trường cần kiểm chứng.

### 7.9. Tắt Watch: cơ chế nào còn cập nhật?

Ở terminal Watch, dừng bằng Ctrl+C. Các container được khởi động bằng `up -d` thường vẫn chạy.

Sửa `src/index.html` từ C thành **D**, rồi:

```bash
docker compose exec -T bind_web cat /app/index.html
docker compose exec -T sync_web cat /app/index.html
docker compose exec -T rebuild_web cat /app/index.html
```

Kỳ vọng `bind_web` nhìn thấy D; `sync_web` và `rebuild_web` vẫn ở phiên bản đã được sync/rebuild gần nhất (thường C) cho đến khi bạn chạy lại Watch hoặc chủ động build/redeploy. Điều này nhấn mạnh rằng **Watch là một tiến trình điều phối thay đổi, không phải mount thường trực**.

Nếu muốn đồng bộ lại sau khi Watch đã tắt, có thể khởi động lại Watch với `initial_sync`, hoặc chạy một bước build/redeploy có chủ đích. Không giả định mọi phiên bản Compose đều có cùng cơ chế reconcile file đã bỏ lỡ; hãy kiểm tra hỗ trợ `initial_sync` của bản đang dùng.

### 7.10. Tự build lại để kiểm chứng không cần Watch

Khi Watch đã dừng, từ terminal đầu tiên:

```bash
docker compose build rebuild_web
docker compose up -d rebuild_web
docker compose exec -T rebuild_web cat /app/index.html
```

Nếu Dockerfile `COPY src/ /app/` và source chứa D tại thời điểm build, kỳ vọng container mới/cập nhật của `rebuild_web` nhìn thấy D. Nếu lệnh `up` không recreate do tình huống cache/metadata đặc thù và mục tiêu là buộc recreate trong **lab cô lập**, bạn có thể dùng:

```bash
docker compose up -d --force-recreate rebuild_web
```

**Không** dùng `--force-recreate` thiếu kiểm soát ở stack có dữ liệu chỉ nằm trong writable layer; nó có thể làm mất dữ liệu đó.

### 7.11. Dọn lab

```bash
docker compose down
```

Đây là project học tập không có named volume dữ liệu. `down` xóa container và network project; thư mục source `./src` trên host vẫn còn. Các image được build có thể vẫn ở Docker image cache — không cần chạy `docker system prune` trên daemon dùng chung.

## 8. Ví dụ workflow ứng dụng thực: code, dependency và config

### 8.1. Một Python API với dependency được cài khi build

Giả sử Dockerfile:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
CMD ["python", "-m", "my_app"]
```

Compose Watch:

```yaml
services:
  api:
    build:
      context: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - __pycache__/
        - action: rebuild
          path: ./requirements.txt
        - action: rebuild
          path: ./Dockerfile
```

**Nguyên tắc phân loại:**

- Sửa `src/`: sync file (và ứng dụng cần cơ chế reload phù hợp nếu code đã được nạp).
- Sửa `requirements.txt`: rebuild để thực hiện lại bước `pip install`.
- Sửa `Dockerfile`: rebuild theo thay đổi runtime/OS/config.

Đây là cấu hình **minh họa về phân loại rule**, không phải project runnable riêng vì `my_app` và `requirements.txt` chưa được cung cấp trong bài. Mục tiêu là so sánh quyết định, không yêu cầu người học tự invent package.

### 8.2. Node.js: tránh bind mount đè lên node_modules

Một dự án Node có:

```text
project/
  Dockerfile
  package.json
  package-lock.json
  src/
```

Nếu image cài dependencies trong `/app/node_modules`, cấu hình `./:/app` có thể che chúng bằng workspace host. Một hướng khác:

```yaml
services:
  node_api:
    build: .
    volumes:
      - ./src:/app/src
```

Hoặc dùng Watch `sync` cho `./src` và `rebuild` cho `package.json`/`package-lock.json`/Dockerfile. Khi lockfile đổi, phải cập nhật dependencies trong image (ví dụ `npm ci` trong Dockerfile) chứ không nghĩ file sync lockfile đã cài package.

### 8.3. Config thay đổi có thể cần restart

Một chương trình đọc `/app/config/config.yaml` chỉ lúc startup. Khi file host đổi:

1. Bind mount giúp filesystem container thấy file mới, nhưng process vẫn giữ config cũ cho đến khi reload.
2. Watch `sync` chép file mới, nhưng **không** restart process theo mặc định.
3. Watch `sync+restart` (nếu được hỗ trợ) chép file rồi restart container.
4. Rebuild image cũng có thể đưa config mới vào image nếu được `COPY`, nhưng việc bake config môi trường hoặc secret vào image thường không phù hợp.

**Đừng dùng sync để đưa secret thật vào file/image build.** Secret runtime cần cơ chế cấp phát và rotation riêng; không đồng bộ tùy tiện `.env` hoặc private key cùng source code.

## 9. Quan hệ với healthcheck, depends_on và vòng đời service

### 9.1. Chế độ phát triển không thay readiness

`docker compose watch` không biến một API vừa rebuild thành “healthy” ngay lập tức. Nếu service có healthcheck, trạng thái có thể quay lại `starting` sau recreate. Dependency cần điều kiện readiness có thể dùng:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

Nhưng `depends_on` chủ yếu điều phối startup theo đồ thị; việc API rebuild/restart không tự bảo đảm kết nối với DB luôn khỏe. Ứng dụng vẫn cần retry, timeout và shutdown handler.

### 9.2. Rebuild/recreate khác với restart process

| Sự kiện | Đổi file trong filesystem runtime? | Đổi image? | Thay container? |
|---|---|---|---|
| Bind host file edit | Có qua mount | Không | Không |
| Watch `sync` | Có qua copy | Không | Thường không |
| Watch `sync+restart` | Có qua copy | Không | Restart container hiện có (không cần image mới) |
| `docker compose restart` | Không tự đưa code mới từ host vào image | Không | Không, stop/start cùng container |
| `docker compose build` | Không tự cập nhật container đang chạy | Có thể có | Không tự |
| `docker compose up -d --build` | Có nếu image mới được sử dụng | Có thể có | Có thể recreate |
| Watch `rebuild` | Có sau khi deploy image chứa code mới | Có thể có | Thường recreate/cập nhật |

Nếu file chỉ nằm trong writable layer do sync, recreate container có thể làm mất bản copy đó. Nếu file đã được build vào image, tạo lại container dùng image mới có thể tái tạo nội dung. Nếu dùng named volume/bind trên target, dữ liệu thực theo mount riêng.

### 9.3. Tại sao không dùng Compose Watch để quản lý database files?

Đồng bộ file database như `/var/lib/postgresql/data` bằng event watcher không thể bảo đảm transaction consistency, WAL, lock hay backup chính xác. Các file này có thể được ghi đồng thời và cần quy trình storage/backup của database engine. Dùng named volume/bind mount phù hợp, backup/restore được xác minh và migration có kiểm soát.

## 10. Docker Desktop, remote daemon và tính di động

### 10.1. Bind mount phụ thuộc filesystem của daemon

Trong Docker Engine chạy native trên Linux, bind source thường là đường dẫn trên host nơi daemon chạy. Với Docker Desktop macOS/Windows, source có thể đi qua cơ chế chia sẻ filesystem từ host vào Linux VM. Hiệu năng và file notification có thể khác nhau theo OS, vị trí workspace, WSL và số lượng file.

Với một Docker context trỏ tới daemon **từ xa**, không được giả định daemon tự thấy directory `~/project/src` trên laptop. Bind mount đòi source khả dụng theo filesystem/quy tắc runtime của daemon hoặc cơ chế file sharing được hỗ trợ.

### 10.2. Watch sync có thể hữu ích khi bind chậm hoặc khó chia sẻ

Compose Watch đọc event/file từ workspace của tiến trình Compose CLI rồi đồng bộ tới container theo cơ chế hỗ trợ. Nhờ vậy, trong một số môi trường Desktop hoặc remote, nó có thể tránh một phần overhead hoặc hạn chế của bind mount trực tiếp.

Tuy nhiên:

- Hỗ trợ thực tế phụ thuộc Compose/Engine/context/version và quyền truy cập.
- Sync rất nhiều file nhỏ có thể gây tải CPU/I/O/network.
- Event từ editor, rename tạm, symlink hoặc filesystem mount đặc thù có thể được xử lý khác nhau.
- Tốc độ cập nhật còn phụ thuộc network khi runtime ở xa.
- Watch không phải giải pháp phân phối source/bảo mật tự động cho mọi môi trường.

**Nên thử với đúng workspace và daemon đang sử dụng**, đo thời gian từ “save file” tới “file trong container đổi”, thay vì khẳng định Watch luôn nhanh hơn bind mount.

### 10.3. Trên Windows/WSL: nhất quán workspace path

Đường dẫn `C:\work\project` và `/home/user/project` thuộc hai ngữ cảnh filesystem khác nhau. Khi làm việc với Docker Desktop và WSL, nên đặt source ở vị trí mà quy trình dev/watch được tối ưu và dùng Docker context tương ứng. Không trộn ngẫu nhiên Windows path vào Compose YAML dùng trên native Linux rồi mong bind source có cùng nghĩa.

## 11. Quyền truy cập, bảo mật và xung đột ghi

### 11.1. Bind mount: container có thể sửa source host

Một bind mount read-write trao cho process trong container khả năng ghi vào thư mục host đã mount theo quyền/namespace thực tế. Hãy áp nguyên tắc tối thiểu:

- Mount đúng subtree cần thiết, không mount `/`, toàn bộ home hay Docker socket để tiện chạy dev server.
- Chọn read-only khi ứng dụng chỉ đọc source.
- Kiểm tra UID/GID/ACL khi gặp `permission denied`; không mặc định `chmod -R 777`.
- Không mount thư mục chứa SSH keys, password hoặc secret store vào container không cần chúng.

### 11.2. Watch sync: đích phải writable và có thể lệch nguồn

Watch chuyển file vào container; quyền ghi ở `target` cần hợp lệ. Nếu process trong container **cũng sửa** cùng subtree trong lúc Watch ghi, có thể có xung đột hoặc bản chỉnh sửa trong container bị thay thế bởi lần đồng bộ tiếp theo. Hãy xem **workspace host** là nguồn chuẩn của code trong workflow một chiều này; không dùng sync làm cơ chế đồng bộ hai chiều có giải quyết conflict như hệ quản lý phiên bản.

Nếu code generator cần trả artifact về host, dùng bind mount output rõ ràng hoặc cơ chế copy/export riêng. Đừng kỳ vọng `action: sync` tự đồng bộ file **từ container về host**.

### 11.3. Rebuild: image có thể giữ file nhạy cảm

Docker build đưa file trong build context vào các layer theo Dockerfile. Nếu vô tình `COPY . .` và đưa `.env`/private key vào image, secret có thể tồn tại trong image/layer/registry dù sau đó container không sử dụng nó.

- Dùng `.dockerignore` để loại file không nên vào context.
- Không truyền password qua `ARG`/`ENV` với kỳ vọng bí mật; dùng BuildKit secrets cho bước build khi thật sự cần.
- Không dùng Watch `rebuild` như một cơ chế cấp phát runtime secrets.
- Dùng image định danh rõ ràng cho CI/production (tag hoặc digest theo quy trình) và kiểm tra artifact.

## 12. Quy trình đề xuất cho development, CI và production

### 12.1. Local development

Một luồng thường hiệu quả:

```text
1. Chọn đúng compose.yaml và source path
          |
          v
2. docker compose config --quiet
          |
          v
3. docker compose up -d --build
          |
          +--> Service dùng bind mount: sửa source trực tiếp
          |
          +--> Service dùng Compose Watch: chạy docker compose watch
          |
          v
4. Sửa file, quan sát logs/healthcheck và thử chức năng
          |
          +--> Thay dependencies/Dockerfile?
          |        -> watch rebuild hoặc build/up --build
          |
          v
5. docker compose down (không -v nếu có dữ liệu cần giữ)
```

Điều quan trọng là không làm developer phải rebuild toàn bộ stack mỗi khi sửa một dấu chấm trong CSS, nhưng cũng không dùng live bind/sync để che thực tế rằng image deploy chưa hề cập nhật.

### 12.2. CI/integration test

CI thường cần **môi trường tái tạo được**, không phụ thuộc file từ laptop hoặc tiến trình Watch chạy trong một terminal cá nhân:

1. Checkout đúng commit/source + lockfile.
2. Xác minh Compose model và các nguồn bí mật được quản lý.
3. Build image từ Dockerfile/build context hoặc pull image đã build theo pipeline.
4. Tạo stack test riêng bằng `docker compose up -d`, chờ readiness/migration theo cấu hình.
5. Chạy test, kiểm tra exit code, thu logs đã loại secret.
6. Cleanup container/network/volume **theo chính sách** mà không xóa dữ liệu dùng chung.

Không coi việc một dev server thấy code mới nhờ bind mount là bằng chứng image do CI build cũng chứa code đó.

### 12.3. Production

Thông thường production nên chạy **image đã được build, kiểm thử, scan và phân phối**, thay vì chạy `docker compose watch` như một cơ chế deploy. Bind mount có thể vẫn hợp lý cho **config hoặc dữ liệu** được quản lý theo quy trình, nhưng không nên biến source code cá nhân thành nguồn triển khai production.

Khi nâng phiên bản, cập nhật image/tag/digest, chạy migration được kiểm soát, có chiến lược rolling/restart phù hợp với hạ tầng, healthcheck, backup và rollback. Compose local không tự cung cấp điều phối zero-downtime đa host.

## 13. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| Sửa file host nhưng container không đổi | Không có bind mount hoặc Watch chưa chạy | Xem `docker inspect .Mounts`, `develop.watch` và terminal Watch |
| Bind service nhìn code mới, sync service vẫn cũ | Watch đã tắt/không bắt event hoặc sai path | Khởi động Watch, kiểm tra `path`/`target` và `initial_sync` |
| Watch báo sync thành công nhưng app logic không đổi | Process đã load module/config cũ | Dùng dev reloader hoặc `sync+restart` nếu phù hợp |
| Watch `sync` báo `permission denied` | User/container target không writable | Kiểm tra owner/mode `/app`, Dockerfile `USER` và target |
| Rebuild xong nhưng nội dung app vẫn cũ | Container cũ chưa được cập nhật, bind mount che file hoặc context sai | `up -d --build`, kiểm tra container ID, `COPY`, `.dockerignore`, mount |
| Sửa `requirements.txt` nhưng package chưa có | Chỉ sync file, chưa chạy lại `pip install` trong image | Rule `rebuild` cho dependency file, kiểm tra Dockerfile |
| Sửa Dockerfile nhưng Watch không rebuild | Chưa cấu hình rule theo dõi Dockerfile | Thêm `action: rebuild, path: ./Dockerfile` |
| `develop.watch` báo unknown field/action | Compose V2 quá cũ hoặc triển khai không hỗ trợ | Xác minh `docker compose version` và tài liệu bản đang dùng |
| Bind mount làm mất `node_modules` có sẵn | Mount đè toàn bộ `/app` | Mount hẹp `./src:/app/src` hoặc tổ chức dependency riêng |
| File do container ghi lại không có trên host | File thuộc image/writable layer hoặc sync một chiều | Dùng bind mount output hoặc copy/export có chủ đích |
| Image mới nhưng container vẫn có file cũ | Named volume/bind mount che image | Kiểm tra `.Mounts`, quyết định xử lý volume phù hợp, không xóa bừa |
| Watch chậm/CPU cao | Theo dõi quá nhiều file/`node_modules`/cache, Desktop hoặc remote overhead | Thu hẹp `path`, thêm `ignore`, đo tốc độ và tránh loop file |
| Docker Desktop/WSL path không được cập nhật | Workspace nằm trên filesystem khác, chia sẻ file/event khác | Thống nhất ngữ cảnh WSL/Desktop và kiểm tra cơ chế file sharing |
| CI pass local nhưng image deploy thiếu code | Local chạy bind/sync, image không chứa code | Build trong CI từ commit sạch và test image thực sự |
| Watch gây restart liên tục khi app ghi log | Log/output nằm trong subtree đang watch | Chuyển output ra ngoài watch path, ignore file generated |
| Sync hoặc rebuild làm lộ secret | Rule quét source nhạy cảm hoặc Dockerfile COPY rộng | Thu hẹp path, .dockerignore, secret manager, rotate nếu đã lộ |

### 13.1. Trình tự chẩn đoán ngắn

```text
Ứng dụng không thấy phiên bản file mới?
    |
    +-- File trong container đã đổi chưa?
    |       |
    |       +-- Có -> vấn đề reload process/cache/app logic
    |       |
    |       +-- Không -> file /app nằm trên loại storage nào?
    |                   |
    |                   +-- Bind -> source host đúng chưa?
    |                   |           quyền/file sharing/path?
    |                   |
    |                   +-- Writable layer -> Watch sync có chạy?
    |                   |                      path/target/ignore/quyền?
    |                   |
    |                   +-- Image -> có rebuild và recreate chưa?
    |                               COPY/context/.dockerignore/mount?
    |
    +-- Kiểm tra logs, healthcheck và container ID
    +-- Không xóa volume hoặc vô hiệu hóa bảo mật để "thử"
```

### 13.2. Bộ lệnh quan sát an toàn

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=80
docker compose ps -q SERVICE
```

Sau khi thay `SERVICE` bằng tên service thật, dùng ID vừa trả về:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Nếu cần xem image ID, có thể dùng `docker compose images` theo khả năng phiên bản hiện tại. Không chia sẻ nguyên toàn bộ `docker inspect` hay `docker compose config --environment` nếu project chứa credential; chỉ trích trường cần thiết.

## 14. Checklist trước khi chọn và dùng workflow

- [ ] Tôi biết file/container đang đọc từ **bind mount**, **bản sync** hay **image**.
- [ ] Tôi không coi sửa file host là đã thay image.
- [ ] Tôi hiểu `docker compose build` chỉ build image; muốn chạy phiên bản mới cần cập nhật container bằng `up` hoặc quy trình deploy.
- [ ] Tôi dùng bind mount khi cần file host trực tiếp và quyền/hiệu năng phù hợp.
- [ ] Tôi dùng Watch `sync` khi muốn đồng bộ file một chiều và không cần rebuild image.
- [ ] Tôi dùng `sync+restart` hoặc dev reloader khi ứng dụng không tự nạp lại config/code.
- [ ] Tôi dùng `rebuild` khi đổi lockfile/dependencies/Dockerfile hoặc input build quan trọng.
- [ ] Tôi biết Watch chỉ hoạt động khi `docker compose watch` hoặc `up --watch` đang chạy.
- [ ] Tôi đã kiểm tra phiên bản Compose có hỗ trợ `develop.watch` và action/field tôi sử dụng.
- [ ] Tôi hiểu `initial_sync` và không giả định mọi thay đổi khi Watch tắt đã được chuyển vào container.
- [ ] Tôi không cấu hình bind mount **chồng lên** target mà Watch sync cần dùng.
- [ ] Tôi không mount một thư mục host rỗng che code/dependency trong image.
- [ ] Tôi thu hẹp `path`/`target`, bỏ `node_modules`, `.git`, cache, log và secrets khỏi sync.
- [ ] Tôi kiểm tra UID/GID, ownership và write permission của target khi sync báo lỗi.
- [ ] Tôi dùng healthcheck/retry phù hợp sau rebuild/restart, không nhầm Watch với readiness.
- [ ] Tôi không sync/copy database data directory như một cách backup; có volume và quy trình backup/restore riêng.
- [ ] Tôi đã xác minh Compose project, Docker context và nền tảng Desktop/WSL/remote để tránh trỏ nhầm host path.
- [ ] Tôi thử image được build **không có bind mount source code** trước khi coi artifact sẵn sàng cho CI/production.
- [ ] Tôi không đưa secret vào Dockerfile, build context, logs hoặc shared source mounts.
- [ ] Tôi cleanup bằng `docker compose down` phù hợp, không tự thêm `-v` khi dữ liệu cần giữ.

**Câu hỏi tự kiểm tra**

1. Vì sao sửa `./src/index.html` có thể lập tức xuất hiện trong container dùng bind mount nhưng chưa xuất hiện trong image?
2. Compose Watch `action: sync` khác bind mount ở việc nào xảy ra khi bạn đóng terminal Watch?
3. Khi file mới đã có ở `/app/main.py` nhưng API vẫn chạy logic cũ, cần kiểm tra vấn đề gì ngoài filesystem?
4. Sự khác nhau giữa `action: sync`, `sync+restart` và `rebuild` là gì?
5. Vì sao thay `package-lock.json` thường phải rebuild image thay vì chỉ sync file đó?
6. `docker compose build` có tự làm container đang chạy sử dụng image mới không? Lệnh nào thường giúp áp image mới?
7. Một image có `/app/node_modules`, nhưng container lại thiếu package sau khi bind mount `./:/app`. Lý do là gì?
8. Khi Compose Watch sync không hoạt động do permission, giải pháp tốt hơn `chmod -R 777` là gì?
9. Vì sao Watch không thể thay thế cơ chế backup nhất quán cho PostgreSQL data directory?
10. Trong bài lab, vì sao `bind_web` thấy phiên bản B khi Watch chưa chạy, còn `sync_web` và `rebuild_web` vẫn thấy A?
11. Nếu file `src/index.html` thay khi Watch đang chạy, vì sao `rebuild_web` có thể đổi container ID còn `sync_web` không?
12. Vì sao CI/production không nên dựa vào bind mount từ laptop hoặc một phiên `docker compose watch`?
13. Nếu Watch không rebuild khi sửa Dockerfile, cần kiểm tra rule nào?
14. Vì sao `read_only: true` của bind mount không ngăn người dùng trên host thay file nguồn?

## Tài liệu tham khảo chính thức

- [Docker Compose — Use Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Compose file reference — Develop Specification](https://docs.docker.com/reference/compose-file/develop/)
- [Docker Compose CLI — watch](https://docs.docker.com/reference/cli/docker/compose/watch/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Build — Build context](https://docs.docker.com/build/concepts/context/)
- [Docker Build — Build cache](https://docs.docker.com/build/cache/)
- [Docker Build — .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files)
- [Docker Compose — Startup order and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)

**Ghi nhớ:** **Bind mount** cho container đọc **trực tiếp** file host; **Compose Watch sync** chuyển **bản sao file** vào container khi watcher hoạt động; **image rebuild** tạo artifact Docker mới để cập nhật container. Mỗi cách có vị trí thích hợp trong vòng lặp phát triển. Muốn sửa code nhanh, hãy chọn mount/sync và cơ chế reload phù hợp; muốn đổi dependency/runtime hoặc tạo bản phát hành tái tạo được, phải **build và chạy image mới**. Luôn kiểm chứng nguồn file, mount, image và trạng thái ứng dụng — đừng đánh đồng “đã sửa file”, “đã sync” và “đã deploy”.
