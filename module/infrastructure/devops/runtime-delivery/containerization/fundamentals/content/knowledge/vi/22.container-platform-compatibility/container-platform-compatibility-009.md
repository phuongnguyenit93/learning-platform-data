# Hiệu năng bind mount và cơ chế thông báo thay đổi tệp qua máy ảo Desktop

Trong chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành**, bài học này giải thích vì sao bind mount từ filesystem của Windows hoặc macOS vào Linux container trên Docker Desktop có thể chậm hơn bind mount trên Linux native, đồng thời vì sao công cụ theo dõi tệp đôi khi không nhận được sự kiện thay đổi. Docker Desktop chạy Linux container bên trong một Linux VM; đường đi giữa filesystem host và filesystem trong VM cần một lớp chia sẻ tệp, nên thao tác đọc/ghi, tra cứu metadata và thông báo thay đổi có thể có chi phí khác nhau.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu đường đi của bind mount giúp chọn đúng vị trí source code, cache và dữ liệu; hiểu file notification giúp cấu hình hot reload và watcher ổn định trên từng nền tảng.

## 1. Bind mount qua Docker Desktop hoạt động như thế nào?

Trên Linux native, Docker Engine chạy trên cùng kernel với host. Một bind mount thường ánh xạ trực tiếp một đường dẫn của host vào mount namespace của container. Trên Docker Desktop, Linux container chạy trong một Linux VM. Đường dẫn thuộc filesystem của Windows/macOS cần được chia sẻ vào VM qua lớp file-sharing/virtualization do Docker Desktop quản lý.

```mermaid
flowchart LR
    HOST[Windows / macOS filesystem]
    SHARE[Desktop file-sharing layer]
    VM[Linux VM filesystem view]
    CONTAINER[Container mount namespace]
    APP[Application / file watcher]
    HOST <--> SHARE
    SHARE <--> VM
    VM <--> CONTAINER
    CONTAINER <--> APP
```

Khi container đọc hoặc ghi file trong bind mount:

1. Ứng dụng gọi syscall như `open`, `stat`, `read`, `write`, `rename` hoặc `fsync`.
2. Kernel Linux xử lý đường dẫn mount trong VM/container.
3. Nếu dữ liệu nằm trên filesystem được chia sẻ từ host, yêu cầu đi qua lớp file-sharing.
4. Docker Desktop chuyển thao tác đến filesystem host và trả kết quả về VM.

Chi tiết backend phụ thuộc hệ điều hành, phiên bản Docker Desktop và cấu hình virtualization. macOS từng sử dụng các cơ chế như osxfs, gRPC-FUSE và hiện có backend như VirtioFS tùy phiên bản/cấu hình. Windows với WSL2 có thể sử dụng filesystem Linux bên trong WSL VM hoặc chia sẻ đường dẫn Windows qua lớp tích hợp. Không nên giả định mọi máy đều dùng cùng một giao thức hoặc có cùng hiệu năng.

## 2. Vì sao bind mount có thể chậm?

Chi phí không chỉ nằm ở việc truyền byte file. Nhiều workload phát triển ứng dụng thực hiện số lượng lớn thao tác nhỏ trên filesystem.

### 2.1. Data I/O và metadata I/O

- **Data I/O:** đọc hoặc ghi nội dung file, ví dụ đọc một file log lớn hoặc ghi một archive.
- **Metadata I/O:** tra cứu tên file, thư mục, permission, owner, timestamp, kích thước, symlink và trạng thái tồn tại.

Một công cụ build có thể quét hàng chục nghìn file nhỏ, kiểm tra timestamp, đọc package metadata và resolve dependency. Dù tổng dung lượng dữ liệu nhỏ, số lần syscall và round trip qua lớp chia sẻ tệp có thể rất lớn.

Các workload nhạy với metadata thường gồm:

- Package manager cài dependency với nhiều file nhỏ.
- Compiler/build tool quét source tree và kiểm tra timestamp.
- IDE language server và indexer.
- Test runner tìm test file và đọc fixture.
- File watcher theo dõi thư mục sâu.
- Git status/diff trên repository có nhiều file.

Một file lớn đọc tuần tự có thể đạt throughput chấp nhận được trong khi thao tác `stat` hàng nghìn file vẫn chậm. Vì vậy, chỉ đo tốc độ copy một file lớn không đủ để đánh giá bind mount cho dự án phát triển.

### 2.2. Chi phí round trip qua VM

Thao tác filesystem trên host phải đi qua ranh giới VM và file-sharing layer. Mỗi thao tác nhỏ có thể tạo thêm độ trễ giao tiếp. Workload có nhiều syscall tuần tự, nhiều lần mở/đóng file hoặc nhiều lần truy vấn metadata thường chịu tác động rõ hơn.

### 2.3. Đồng bộ và cache

Lớp chia sẻ tệp có thể sử dụng cache để giảm truy cập host. Cache giúp tăng tốc đọc lặp lại nhưng cần bảo đảm tính nhất quán khi host và container cùng sửa file. Một số thao tác như atomic rename, permission change hoặc ghi file liên tục có thể có hành vi khác nhau tùy backend.

Không nên suy luận rằng cache luôn làm mọi thao tác nhanh hơn. Workload ghi nhiều, cần đồng bộ tức thời hoặc thường xuyên thay thế file có thể chịu overhead khác với workload đọc lặp lại.

### 2.4. Antivirus, indexer và công cụ đồng bộ trên host

Windows Defender/antivirus, Spotlight trên macOS, search indexer, backup client và cloud sync client có thể quét hoặc theo dõi cùng cây thư mục. Khi Docker Desktop cũng truy cập nhiều file trong cây đó, tổng số thao tác filesystem tăng lên. Chỉ loại trừ thư mục khỏi antivirus/indexer theo chính sách bảo mật của tổ chức; không tắt bảo vệ toàn máy chỉ để cải thiện benchmark.

## 3. Phân biệt các vị trí lưu trữ trong Docker Desktop

Không phải mọi mount đều có cùng đường đi hoặc mục đích.

| Loại dữ liệu | Cách lưu phù hợp thường gặp | Lý do |
|---|---|---|
| Source code cần sửa từ editor host | Bind mount từ thư mục dự án | Host và container cùng nhìn thấy nội dung source |
| Dependency tree lớn như `node_modules` | Named volume trong Linux VM | Tránh hàng chục nghìn file dependency đi qua host file-sharing |
| Build cache/package cache | Named volume hoặc cache mount của BuildKit | Giữ cache gần Linux build/runtime và tái sử dụng giữa lần chạy |
| Database data | Named volume hoặc storage phù hợp | Tránh I/O database qua shared host folder và giữ dữ liệu qua recreate |
| File output cần host truy cập | Bind mount thư mục output hẹp | Host có thể đọc artifact được tạo trong container |
| Dữ liệu tạm | Container filesystem hoặc tmpfs tùy nhu cầu | Không cần đồng bộ lâu dài với host |

Named volume do Docker quản lý và thường nằm trong storage của Docker Engine/VM. Khi container truy cập named volume, thao tác filesystem thường ở trong Linux VM, tránh nhiều round trip đến filesystem host. Đổi lại, host không nhìn thấy volume như một thư mục dự án bình thường nếu không dùng công cụ hoặc cơ chế export phù hợp.

## 4. Windows và WSL2: đặt source code ở đâu?

Với Docker Desktop dùng WSL2 backend, nên đặt source code Linux container thường xuyên truy cập trong filesystem Linux của WSL distribution, ví dụ:

```text
/home/dev/projects/orders-api
```

Sau đó chạy Docker CLI từ shell WSL và bind mount đường dẫn Linux đó. Cách này thường tránh việc mọi thao tác file phải đi qua lớp chia sẻ từ ổ đĩa Windows vào Linux VM.

Ngược lại, dự án nằm ở:

```text
/mnt/c/Users/dev/projects/orders-api
```

được lưu trên filesystem Windows và truy cập từ Linux qua DrvFS/WSL integration. Với workload nhiều file nhỏ, metadata-heavy, đường dẫn này thường chậm hơn filesystem Linux nội bộ của WSL.

### 4.1. Ví dụ chạy Compose từ WSL

```bash
cd ~/projects/orders-api
docker compose up -d
```

Compose file có thể bind mount thư mục hiện tại:

```yaml
services:
  api:
    build: .
    working_dir: /workspace
    volumes:
      - .:/workspace
```

Khi `.` nằm trong `/home/...` của WSL, source tree thuộc filesystem Linux. Dùng editor hỗ trợ WSL integration/remote development để mở trực tiếp thư mục trong distribution, thay vì chuyển source qua lại giữa hai filesystem.

### 4.2. Khi cần dùng ứng dụng Windows để chỉnh sửa source

Có thể mở source trong WSL bằng editor hỗ trợ WSL remote mode. Editor chạy giao diện trên Windows nhưng thao tác file và extension/tooling có thể chạy trong WSL. Cách này giữ source ở Linux filesystem và giảm việc truy cập source qua `/mnt/c`.

Nếu workflow bắt buộc source phải ở ổ Windows, hãy đo workload thực tế, thu hẹp bind mount và đặt dependency/build cache trong named volume. Không di chuyển dữ liệu quan trọng chỉ dựa vào một benchmark tổng quát.

### 4.3. Phân biệt đường dẫn Windows và đường dẫn WSL

- `C:\Users\dev\projects\app` là đường dẫn Windows.
- `/mnt/c/Users/dev/projects/app` là đường dẫn Linux truy cập ổ C qua WSL.
- `/home/dev/projects/app` là đường dẫn trên filesystem Linux của WSL.

Khi chạy Docker CLI từ PowerShell, Docker Desktop nhận đường dẫn Windows. Khi chạy từ WSL shell, Docker CLI thường nhận đường dẫn Linux. Tránh trộn hai loại đường dẫn trong cùng Compose override nếu không cần thiết.

## 5. macOS: shared filesystem và VirtioFS

Trên macOS, Docker Desktop chạy Linux VM và chia sẻ thư mục host vào VM. VirtioFS là một trong các backend file sharing hiện đại được Docker Desktop cung cấp trên các phiên bản/cấu hình hỗ trợ; các cơ chế cũ như gRPC-FUSE hoặc osxfs có thể xuất hiện trong môi trường legacy.

Hiệu năng phụ thuộc:

- Backend file sharing đang được chọn.
- Phiên bản Docker Desktop/macOS và loại filesystem host.
- Số lượng file, độ sâu cây thư mục và pattern metadata access.
- Cache, antivirus/endpoint security và công cụ đồng bộ.
- Số lượng watcher và tần suất file event.

Không có một con số hiệu năng áp dụng cho mọi dự án. Với source code, bind mount vẫn tiện vì editor host nhìn thấy thay đổi ngay. Với dependency tree, build cache và database data, named volume thường là lựa chọn tốt hơn.

### 5.1. Kiểm tra backend file sharing

Mở Docker Desktop Settings và xem phần Resources/File sharing hoặc Virtual Machine/Filesystem tùy phiên bản. Tên menu và backend có thể thay đổi theo release. Ghi lại backend đang dùng trước khi benchmark để có thể so sánh kết quả.

Nếu chuyển backend, cần dừng workload theo hướng dẫn Docker Desktop và kiểm tra lại mount, permission, symlink và file notification. Không đổi backend trong lúc container đang ghi dữ liệu quan trọng.

## 6. Cơ chế thông báo thay đổi tệp

Ứng dụng phát triển thường dùng file watcher để tự động build lại, reload trang hoặc chạy test khi source thay đổi. Trên Linux, nhiều thư viện dựa vào `inotify` để nhận sự kiện như:

- `IN_CREATE`: file/thư mục được tạo.
- `IN_MODIFY`: nội dung file thay đổi.
- `IN_CLOSE_WRITE`: file được đóng sau khi ghi.
- `IN_MOVED_FROM` và `IN_MOVED_TO`: file/thư mục được di chuyển/rename.
- `IN_DELETE`: file/thư mục bị xóa.
- `IN_ATTRIB`: metadata/permission thay đổi.

Khi source nằm trên filesystem host và được bind mount vào Linux VM, thay đổi do editor host tạo ra cần được lớp file-sharing truyền thành sự kiện mà kernel Linux trong VM/container có thể quan sát. Cơ chế ánh xạ event phụ thuộc backend và nền tảng; không phải mọi thao tác host đều được biểu diễn giống hệt như thao tác trên filesystem Linux native.

```mermaid
sequenceDiagram
    participant Editor as Editor trên host
    participant FS as Host filesystem
    participant Share as Desktop file-sharing
    participant VM as Linux VM / inotify
    participant App as Watcher trong container
    Editor->>FS: Ghi hoặc rename source file
    FS->>Share: Host filesystem event
    Share->>VM: Chuyển đổi/thông báo thay đổi
    VM->>App: inotify event (nếu được chuyển tiếp)
    App->>App: Rebuild / reload / test
```

Nếu event không được chuyển tiếp, bị trễ hoặc watcher không theo dõi đúng directory, ứng dụng có thể không reload dù nội dung file trong container đã thay đổi.

## 7. Vì sao file watcher có thể bỏ lỡ sự kiện?

### 7.1. Event không được chuyển tiếp như mong đợi

File-sharing backend có thể chuyển nội dung file đúng nhưng không chuyển mọi loại notification theo cách mà watcher trong container mong đợi. Kết quả là:

- File đã thay đổi khi đọc nhưng watcher không nhận event.
- Event đến chậm hơn thao tác lưu của editor.
- Atomic save (ghi file tạm rồi rename) tạo chuỗi event khác với ghi đè trực tiếp.
- Một số loại rename/delete hoặc thay đổi metadata không được ứng dụng xử lý như mong đợi.

### 7.2. Watcher chỉ theo dõi một số thư mục

Watcher có thể bị cấu hình ignore `node_modules`, `dist`, thư mục generated hoặc các path ngoài workspace. Nếu file được sửa trong thư mục bị ignore, không có event reload là hành vi dự kiến.

### 7.3. Giới hạn inotify

Linux có giới hạn số watch và số instance. Khi dự án lớn, watcher có thể gặp lỗi như `ENOSPC` dù disk còn dung lượng. Đây có thể là hết quota inotify, không phải hết ổ đĩa.

Kiểm tra trong môi trường Linux nơi watcher chạy:

```bash
cat /proc/sys/fs/inotify/max_user_watches
cat /proc/sys/fs/inotify/max_user_instances
```

Nếu cần thay đổi, điều chỉnh theo hướng dẫn của distribution và Docker Desktop/WSL2; không tăng vô hạn. Trước tiên, giảm số watcher, loại trừ thư mục generated và đóng các tiến trình dev không dùng.

### 7.4. Watcher không hỗ trợ filesystem/network semantics hiện tại

Một số watcher/library chọn backend native theo OS hoặc filesystem. Khi chạy trong Linux container, chúng chọn inotify, nhưng source có thể nằm trên filesystem chia sẻ từ Windows/macOS. Nếu event bridge không đáp ứng kỳ vọng, watcher có thể cần chế độ polling.

## 8. Polling: cách thay thế native file notifications

Polling là việc watcher kiểm tra định kỳ timestamp, metadata hoặc nội dung file thay vì chờ event từ filesystem.

Ví dụ về nguyên lý:

```text
Mỗi 500 ms:
  quét các path đang theo dõi
  so sánh metadata hoặc trạng thái file
  nếu có khác biệt thì phát change event cho ứng dụng
```

Polling thường phát hiện thay đổi host ngay cả khi native notification không được chuyển tiếp, nhưng phải trả chi phí quét lặp lại.

### 8.1. Ưu điểm và nhược điểm

| Tiêu chí | Native event watcher | Polling watcher |
|---|---|---|
| Phát hiện thay đổi | Dựa trên event filesystem | Kiểm tra theo chu kỳ |
| Độ trễ | Thường thấp khi event được chuyển đúng | Phụ thuộc poll interval |
| CPU/metadata I/O | Thường thấp hơn khi idle | Tăng theo số file và tần suất quét |
| Tương thích shared filesystem | Có thể bị giới hạn bởi event forwarding | Thường hoạt động nếu đọc metadata được |
| Nguy cơ bỏ lỡ event | Có thể xảy ra nếu backend không forward đúng | Có thể bỏ lỡ thay đổi rất ngắn nếu cách so sánh không nhận ra |

Polling không phải lúc nào cũng nhanh hơn hoặc chính xác tuyệt đối. Interval quá ngắn làm CPU và metadata I/O tăng; interval quá dài làm hot reload chậm. Chọn interval theo kích thước dự án và trải nghiệm mong muốn.

### 8.2. Bật polling theo framework

Tên biến môi trường phụ thuộc watcher/framework. Ví dụ với ứng dụng dùng Chokidar:

```yaml
services:
  frontend:
    image: example/frontend-dev:latest
    environment:
      CHOKIDAR_USEPOLLING: "true"
      CHOKIDAR_INTERVAL: "500"
    volumes:
      - .:/workspace
    working_dir: /workspace
    command: npm run dev
```

Ví dụ khác có thể dùng `WATCHPACK_POLLING=true` cho toolchain dựa trên Watchpack. Các biến này không phải cấu hình chung của Docker; cần kiểm tra tài liệu phiên bản framework/bundler đang dùng.

### 8.3. Giảm chi phí polling

- Chỉ theo dõi thư mục source cần thiết.
- Exclude `node_modules`, `.git`, `dist`, `build`, coverage và cache nếu watcher không cần chúng.
- Chọn interval đủ lớn để giảm metadata scan nhưng vẫn đáp ứng yêu cầu reload.
- Tránh nhiều dev server cùng scan một cây thư mục lớn.
- Đặt dependency tree trong named volume thay vì host bind mount.
- Dùng native event khi backend hoạt động ổn định; chỉ bật polling khi có bằng chứng event forwarding không đáp ứng.

Lưu ý: `.dockerignore` kiểm soát build context gửi cho Docker build; nó không tự động giới hạn file watcher hoặc nội dung của bind mount runtime. Muốn watcher bỏ qua thư mục, cần cấu hình ignore của chính watcher/tool.

## 9. Cấu hình Compose tối ưu cho source và dependency

Một pattern thường dùng cho Node.js dev container là bind mount source, nhưng đặt `node_modules` trong named volume:

```yaml
services:
  frontend:
    image: node:22-bookworm
    working_dir: /workspace
    command: npm run dev -- --host 0.0.0.0
    ports:
      - "127.0.0.1:5173:5173"
    volumes:
      - type: bind
        source: .
        target: /workspace
      - type: volume
        source: node-modules
        target: /workspace/node_modules

volumes:
  node-modules:
```

Bind mount source code giúp editor host cập nhật file để container nhìn thấy. Named volume lồng tại `/workspace/node_modules` che đường dẫn dependency bên trong bind mount và giữ dependency trong filesystem của Docker Engine/VM.

Khi `package-lock.json` thay đổi, cần cài lại dependency trong volume:

```bash
docker compose run --rm frontend npm ci
```

Nếu đổi Node major version hoặc architecture, cần xem xét tạo lại dependency volume vì native module có thể được build cho runtime/platform khác. Không dùng chung volume dependency giữa các dự án hoặc phiên bản runtime không tương thích.

## 10. Named volume cho database và build cache

### 10.1. Database data

Không nên đặt database data directory trên bind mount từ ổ Windows/macOS chỉ vì muốn nhìn thấy file dữ liệu trên host. Database thực hiện nhiều thao tác fsync, lock, metadata và random I/O; shared filesystem có thể có performance/consistency semantics khác filesystem Linux native.

Ví dụ:

```yaml
services:
  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Named volume thường phù hợp hơn cho database trong Docker Desktop. Dùng backup/restore bằng công cụ database để di chuyển dữ liệu; không copy trực tiếp thư mục database đang chạy giữa các backend filesystem.

### 10.2. Build cache

BuildKit cache mount có thể giữ package cache trong môi trường build:

```dockerfile
RUN --mount=type=cache,target=/root/.npm \
    npm ci
```

Cache mount được quản lý bởi builder và giúp tái sử dụng dữ liệu giữa các build phù hợp. Nó khác bind mount source code runtime. Cần hiểu scope và retention của cache builder đang dùng.

## 11. Các consistency options và giới hạn theo phiên bản

Trong các workflow Docker Desktop cũ, một số cú pháp như `:consistent`, `:cached` và `:delegated` từng được dùng để mô tả kỳ vọng consistency giữa host và container, đặc biệt trên macOS.

Ví dụ cú pháp lịch sử:

```yaml
volumes:
  - ./src:/workspace:cached
```

Không coi các suffix này là giải pháp tăng tốc phổ quát. Ý nghĩa và mức độ hỗ trợ phụ thuộc Docker Desktop version, file-sharing backend và nền tảng. Một số backend mới có thể bỏ qua hoặc xử lý khác với hành vi kỳ vọng cũ.

Trước khi dùng:

- Kiểm tra tài liệu Docker Desktop cho đúng phiên bản.
- Xác định liệu ứng dụng có chấp nhận eventual consistency hay không.
- Kiểm tra host và container cùng sửa file có thể nhìn thấy dữ liệu mới theo thời gian nào.
- Benchmark bằng workload thật và xác minh không mất dữ liệu.

Không áp dụng `:delegated` cho database hoặc dữ liệu cần consistency nghiêm ngặt chỉ vì thấy một bài viết cũ đề xuất.

## 12. Đồng bộ file thay cho bind mount liên tục

Trong một số workflow, có thể dùng cơ chế đồng bộ source vào container thay vì chia sẻ toàn bộ cây thư mục qua bind mount. Docker Compose Watch (trong các phiên bản Compose hỗ trợ) có thể theo dõi file trên host rồi sync hoặc rebuild/restart service theo rule.

Ví dụ khái niệm:

```yaml
services:
  web:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
          ignore:
            - node_modules/
        - action: rebuild
          path: package.json
```

Schema và hành vi Compose Watch phụ thuộc phiên bản Docker Compose. Cần kiểm tra `docker compose watch --help` và tài liệu tương ứng. Sync có thể giảm nhu cầu bind mount toàn bộ repository, nhưng cần xác định file nào sync, file nào trigger rebuild và cách xử lý delete/rename.

Các lựa chọn khác gồm công cụ đồng bộ source chuyên dụng hoặc remote development trong Linux VM/WSL. Mỗi cách có trade-off về latency, consistency, cấu hình và trải nghiệm editor.

## 13. Chẩn đoán hiệu năng bind mount

Không nên đổi backend hoặc bật polling trước khi xác định bottleneck. Một quy trình đo có thể gồm:

1. Ghi hệ điều hành, Docker Desktop version, backend file sharing và WSL2/VM mode.
2. Ghi rõ source path thuộc filesystem host hay filesystem Linux nội bộ.
3. Xác định workload chậm: build, package install, test discovery, Git status, watcher hay database I/O.
4. Đo cùng một workload trên bind mount hiện tại và named volume/native Linux filesystem khi có thể.
5. So sánh cold run và warm run để nhận diện tác động cache.
6. Quan sát CPU, memory, disk activity và số lượng file được truy cập.
7. Thử thu hẹp mount hoặc chuyển dependency/cache sang named volume.
8. Đo lại và ghi nhận thay đổi cùng điều kiện thử nghiệm.

### 13.1. Lệnh quan sát cơ bản

```bash
docker stats
docker inspect <container-name> --format '{{json .Mounts}}'
docker compose config
```

Kiểm tra số lượng file và metadata trong container:

```bash
time find /workspace -type f | wc -l
time find /workspace -type f -exec stat -c '%n %s' {} \; >/dev/null
```

Các lệnh này có thể tự tạo tải lớn trên cây thư mục lớn; chỉ chạy trong môi trường lab hoặc thời điểm được phép. Trên macOS, `stat` có option khác GNU `stat`; lệnh ví dụ là cho Linux container.

### 13.2. Benchmark có kiểm soát

So sánh hai vị trí bằng cùng một thao tác đại diện:

- Build một project với cùng dependency lockfile.
- Chạy test discovery với cùng test set.
- Đếm và đọc metadata của cùng số file.
- Cài dependency từ cùng lockfile, có phân biệt cache cold/warm.

Ghi lại thời gian, CPU, disk activity, số file và trạng thái cache. Không so sánh một lần chạy cold trên bind mount với một lần chạy warm trên named volume rồi kết luận volume nhanh hơn bao nhiêu phần trăm.

## 14. Chẩn đoán file notification và hot reload

### 14.1. Kiểm tra file có thực sự được cập nhật trong container

Trong container:

```bash
stat /workspace/src/App.tsx
cat /workspace/src/App.tsx
```

Sửa file từ editor host rồi đọc lại. Nếu nội dung không đổi, vấn đề nằm ở mount/path/sync hoặc cache, chưa phải watcher.

### 14.2. Kiểm tra inotify trực tiếp

Nếu image có `inotify-tools`, chạy:

```bash
inotifywait -m -r \
  -e create,modify,close_write,move,delete,attrib \
  /workspace/src
```

Sau đó sửa file trên host và xem event có xuất hiện không. Nếu file thay đổi nhưng không có event, thử tạo một file mới, ghi đè trực tiếp và lưu bằng atomic rename để phân biệt loại thao tác. Nếu event xuất hiện nhưng ứng dụng không reload, kiểm tra watcher ignore rules và logic của dev server.

Không phải mọi image đều có `inotifywait`; có thể cài công cụ trong image dev hoặc dùng một container chẩn đoán tạm có quyền mount chỉ đọc phù hợp.

### 14.3. Kiểm tra giới hạn inotify

```bash
cat /proc/sys/fs/inotify/max_user_watches
cat /proc/sys/fs/inotify/max_user_instances
```

Tìm lỗi `ENOSPC`, `too many open files` hoặc lỗi tạo watcher trong log. `ENOSPC` có thể là hết watch quota dù disk không đầy. Giảm số watcher hoặc tăng limit theo hướng dẫn hệ điều hành nếu thực sự cần.

### 14.4. Bật polling như phép thử chẩn đoán

Nếu native events không đến nhưng nội dung file đọc được, bật polling tạm thời. Nếu hot reload hoạt động, điều đó gợi ý vấn đề nằm ở event forwarding hoặc watcher backend. Polling có thể dùng làm giải pháp tạm/ổn định cho môi trường đó, nhưng cần đo CPU và chọn interval phù hợp.

## 15. Cấu hình watcher theo công cụ

Không có một biến polling áp dụng cho mọi framework. Một số ví dụ thường gặp:

| Công cụ/thư viện | Cấu hình thường gặp | Ghi chú |
|---|---|---|
| Chokidar | `CHOKIDAR_USEPOLLING=true` và `CHOKIDAR_INTERVAL` | Phụ thuộc phiên bản và cách app khởi tạo Chokidar |
| Watchpack | `WATCHPACK_POLLING=true` hoặc cấu hình polling của watcher | Dùng trong một số toolchain Webpack |
| Vite | `server.watch.usePolling` trong cấu hình | Kiểm tra API của phiên bản Vite đang dùng |
| nodemon | `--legacy-watch` hoặc tùy chọn polling tương ứng | Có thể tăng CPU; kiểm tra tài liệu nodemon |
| Jest/watch mode | Tùy watcher và option của runner | Test runner có thể có cơ chế watch riêng |

Ví dụ Vite config:

```javascript
import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    watch: {
      usePolling: true,
      interval: 500,
    },
  },
});
```

Đây là ví dụ cho toolchain hỗ trợ các option đó. Kiểm tra schema/config version thực tế trước khi áp dụng. Không bật polling cho toàn bộ repository nếu chỉ một thư mục cần theo dõi.

## 16. Phân biệt .dockerignore, bind mount và watcher ignore

Ba cơ chế có mục đích khác nhau:

- `.dockerignore` loại file khỏi build context khi chạy `docker build`/Compose build.
- Bind mount quyết định thư mục/file host nào được hiển thị trong container lúc runtime.
- Watcher ignore rules quyết định những path nào dev server theo dõi.

Ví dụ `.dockerignore`:

```text
node_modules
.git
dist
coverage
.cache
```

File này giảm dữ liệu gửi vào build context, nhưng nếu Compose vẫn mount `.:/workspace`, container vẫn nhìn thấy các thư mục đó qua bind mount. Muốn watcher không quét chúng, cấu hình ignore trong watcher; muốn tránh mount chúng, thay đổi mount layout hoặc dùng sync rules.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `npm install` hoặc package install rất chậm | Dependency tree có nhiều file nhỏ trên host bind mount | Đặt `node_modules`/package cache trong named volume |
| Build/test chậm khi source ở `C:` trong WSL2 | Source nằm trên filesystem Windows, phải đi qua lớp chia sẻ | Chuyển project vào `/home/...` trong WSL filesystem nếu workflow cho phép |
| Container đọc file mới nhưng hot reload không chạy | Host event không được chuyển tiếp hoặc watcher bỏ lỡ event | Kiểm tra inotify; thử polling và đo CPU |
| Polling làm CPU tăng cao | Interval quá ngắn hoặc watcher quét quá nhiều file | Tăng interval, ignore generated/dependency directories, giảm watcher |
| Watcher báo `ENOSPC` nhưng disk còn trống | Hết inotify watch/instance quota | Kiểm tra max_user_watches/instances và số watcher |
| Named volume không thấy file host vừa sửa | Named volume độc lập với host source path | Bind mount source hoặc dùng công cụ sync phù hợp |
| File permission khác giữa host và container | UID/GID mapping hoặc filesystem semantics khác nhau | Kiểm tra `id`, `stat`, mount options và user trong container |
| File save bằng rename không trigger reload | Watcher/backend xử lý rename khác expected | Theo dõi `move` events, watch parent directory hoặc dùng polling |
| Thay backend file sharing nhưng không cải thiện | Bottleneck nằm ở build tool, CPU, dependency network hoặc antivirus | Đo từng giai đoạn và profiling workload |
| Database chậm trên bind mount Desktop | Random I/O/fsync và metadata overhead qua shared filesystem | Dùng named volume hoặc database service phù hợp |
| `.dockerignore` không làm watcher bớt quét | `.dockerignore` chỉ tác động build context | Cấu hình watcher ignore hoặc thu hẹp runtime mount |

## 18. Thực hành: so sánh bind mount và named volume

Thực hiện trong project lab, không dùng dữ liệu production.

### 18.1. Chuẩn bị source tree

Tạo một thư mục source có số lượng file đại diện cho dự án, ví dụ vài nghìn file nhỏ. Ghi lại số file và tổng dung lượng. Tránh tạo hàng triệu file trên máy làm việc nếu chưa đánh giá dung lượng và thời gian dọn dẹp.

### 18.2. Chạy workload trên bind mount

```yaml
services:
  bench-bind:
    image: alpine:3.21
    working_dir: /workspace
    volumes:
      - ./sample-project:/workspace
    command: sh -c 'time find . -type f | wc -l'
```

Chạy:

```bash
docker compose run --rm bench-bind
```

Ghi lại thời gian và lặp lại để phân biệt cold/warm cache.

### 18.3. Chạy workload trên named volume

Tạo named volume và nạp cùng bộ file vào đó bằng một bước copy có kiểm soát. Sau đó chạy cùng lệnh `find` trong volume. Đảm bảo số lượng và nội dung file tương đương trước khi so sánh.

### 18.4. Thử file notification

Trong container có `inotifywait`, theo dõi `/workspace`. Tạo, sửa và rename file từ host. Ghi lại loại event có nhận được và độ trễ tương đối. Bật polling trong watcher dev server rồi so sánh tính ổn định, CPU và thời gian reload.

### 18.5. Thử vị trí source trên Windows/WSL2

Nếu dùng Windows với WSL2, so sánh cùng workload ở `/mnt/c/...` và `~/...` trong Linux filesystem của WSL. Giữ cùng image, CPU/memory allocation, số file và cache state. Không dùng kết quả một lần chạy để kết luận chung cho mọi dự án.

## 19. Checklist tối ưu cho môi trường phát triển

- Xác định Docker Desktop backend và đường dẫn source thực tế.
- Trên WSL2, ưu tiên source trong Linux filesystem nếu container thực hiện nhiều metadata I/O.
- Bind mount source code cần chỉnh sửa; tránh bind mount toàn bộ home hoặc ổ đĩa không cần thiết.
- Đặt dependency tree, build cache và database data trong named volume hoặc storage phù hợp.
- Đo workload đại diện gồm package install, build, test, Git và file watcher.
- Kiểm tra file content đã cập nhật trước khi điều tra watcher.
- Kiểm tra native event bằng công cụ như `inotifywait` khi có thể.
- Phân biệt lỗi event forwarding với inotify quota và watcher ignore rules.
- Bật polling theo framework khi cần; chọn interval và ignore rules để kiểm soát CPU.
- Không nhầm `.dockerignore` với bind mount hoặc watcher ignore.
- Chỉ dùng consistency suffix theo tài liệu đúng phiên bản/backend.
- Kiểm tra permission/UID/GID và giới hạn shared folder trong Docker Desktop.
- Đo lại sau mỗi thay đổi và giữ điều kiện benchmark nhất quán.

## 20. Kết luận

Bind mount từ filesystem host qua Docker Desktop VM phải đi qua lớp chia sẻ tệp, vì vậy workload nhiều file nhỏ và metadata operation có thể chậm hơn filesystem Linux native. Với Windows/WSL2, đặt source trong Linux filesystem của distribution thường giúp giảm chi phí so với `/mnt/c` cho các dự án metadata-heavy. Trên macOS, hiệu năng phụ thuộc backend file sharing và workload; source code có thể bind mount, còn dependency, build cache và database data thường phù hợp với named volume.

File watcher trong Linux container phụ thuộc việc host filesystem events được chuyển tiếp qua lớp chia sẻ vào VM. Khi event bị trễ hoặc mất, kiểm tra nội dung file, inotify, watcher ignore rules và quota trước; polling là phương án thay thế có thể cải thiện độ tin cậy nhưng tiêu thụ CPU và metadata I/O. Chọn vị trí lưu trữ và cơ chế watch theo workload thực tế, đo có kiểm soát và kiểm tra consistency giúp môi trường Docker Desktop vừa dễ phát triển vừa ổn định.
