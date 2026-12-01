# Xử lý khác biệt quyền tệp và hiệu năng chia sẻ thư mục giữa các nền tảng trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Bind mount và tmpfs  
> **Bài học:** Xử lý khác biệt quyền tệp và hiệu năng chia sẻ thư mục giữa các nền tảng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **bind mount**, **named volume**, **tmpfs mount** và lớp ghi tạm của filesystem container.
2. Đọc quyền `UID:GID`, `mode` và mount ở Linux; xác định vì sao container không đọc/ghi được tệp dù đã khai báo `volumes`.
3. Phân tích khác biệt của **Docker Engine trên Linux**, **Docker Desktop trên macOS**, **Docker Desktop trên Windows với WSL 2** và Docker Engine từ xa.
4. Chọn vị trí phù hợp cho source code, dependency cache, dữ liệu database và tệp tạm để tránh I/O chậm hoặc mất dữ liệu không mong muốn.
5. Sử dụng `user`, `group_add`, `read_only`, `bind.create_host_path: false` và `tmpfs` một cách có chủ đích, không giải quyết mọi lỗi bằng `chmod -R 777` hay `privileged: true`.
6. Đo thời gian của các thao tác đọc/ghi nhiều tệp nhỏ trên bind mount, named volume và tmpfs trong **cùng môi trường**, rồi diễn giải kết quả đúng giới hạn.
7. Thực hành thay container, kiểm tra file nào tồn tại sau recreate; biết cách chẩn đoán các lỗi watcher, đường dẫn mount, quyền truy cập và khác biệt giữa laptop với CI.

## 1. Vì sao cùng một Compose file nhưng kết quả khác nhau giữa các máy?

Một nhóm có thể dùng cùng cấu hình:

~~~yaml
services:
  app:
    image: python:3.12-alpine
    volumes:
      - ./workspace:/workspace
~~~

Trên Linux, chương trình trong container có thể tạo tệp trong `/workspace` nhưng file xuất hiện trên host với **chủ sở hữu root**, khiến editor của lập trình viên không sửa hoặc xóa được. Trên macOS với Docker Desktop, file được đồng bộ qua lớp chia sẻ host ↔ Linux VM, nên thao tác trên hàng nghìn file nhỏ có thể chậm hơn nhiều so với ghi vào named volume nằm trong VM. Trên Windows với WSL 2, source nằm dưới `/mnt/c/...` có thể có hiệu năng và ngữ nghĩa metadata khác với source nằm trong filesystem Linux của distro WSL.

Không phải bản thân `compose.yaml` luôn sai. Nguồn khác biệt có thể nằm ở **filesystem, user namespace, file-sharing layer, container user, đường dẫn và cơ chế mount**.

### Bốn câu hỏi phải trả lời riêng

1. **File nằm ở đâu?** Trên filesystem host, named volume của Engine, tmpfs hay lớp ghi container?
2. **Ai truy cập file?** UID/GID nào đang chạy trong container; quyền nào được filesystem/daemon áp dụng?
3. **Đường I/O đi qua đâu?** Bind mount native Linux, lớp chia sẻ Docker Desktop, hay đường dẫn WSL 2 tới Windows filesystem?
4. **Dữ liệu cần sống bao lâu?** Cần giữ sau recreate, cần người dùng chỉnh từ host hay chỉ là file tạm cho một vòng đời container?

Trả lời đúng bốn câu này trước khi thay quyền hoặc đổi mount mode.

## 2. So sánh các loại nơi lưu trữ

| Loại | Ví dụ trong Compose | Vị trí/đặc tính | Vòng đời dữ liệu | Dùng cho |
| --- | --- | --- | --- | --- |
| **Bind mount** | `./src:/app/src` | Thư mục hoặc file ở host phía Docker Engine; có thể đi qua lớp chia sẻ Desktop | Còn trên host khi container bị thay, miễn là cùng đường dẫn nguồn | Mã nguồn, cấu hình cần sửa từ host |
| **Named volume** | `deps:/app/node_modules` | Tài nguyên do Docker volume driver quản lý | Thường còn sau recreate và `docker compose down`, trừ khi chủ động xóa | Dependency, database, cache cần giữ |
| **tmpfs mount** | `tmpfs: ["/scratch"]` | Mount tạm trên bộ nhớ của host Linux theo cơ chế tmpfs; có thể chịu ảnh hưởng swap/chính sách bộ nhớ | Không dùng để giữ dữ liệu qua vòng đời container | File tạm, dữ liệu trung gian không cần bền vững |
| **Lớp ghi container** | Không khai báo mount | Writable layer của container | Không bền vững khi container bị xóa/tạo lại | Trạng thái phát sinh không cần lưu |
| **Anonymous volume** | `- /data` | Volume do Engine tạo không có tên nguồn ổn định do bạn đặt | Có thể còn nhưng khó tái gắn sau `down` | Trường hợp dùng một lần; không ưu tiên cho state quan trọng |

**Hai phép phân biệt quan trọng:**

- Một **bind mount có thể bền vững** qua việc tạo lại container, nhưng vẫn chịu rủi ro khi đổi host path hoặc chuyển sang Engine khác.
- Một **tmpfs nhanh trong phép thử** không có nghĩa nó phù hợp cho database, user uploads hay file cần backup. Hiệu năng và thời gian tồn tại là hai tiêu chí khác nhau.

### `volumes` khác `tmpfs` ở đâu?

Compose cho phép khai báo bind/named volume bằng `services.<name>.volumes`; tmpfs có thể khai báo bằng trường `tmpfs` của service hoặc bằng long syntax của `volumes` với `type: tmpfs`. Hãy chọn một cách rõ ràng, tránh mount đè nhiều nguồn lên cùng một target.

## 3. Quyền truy cập trên Linux: UID/GID là số, không phải tên tài khoản

### 3.1. Tại sao tên user giống nhau vẫn có thể lỗi?

Trên Linux, file có owner UID, group GID và permission bits. Ví dụ:

~~~text
drwxr-xr-x  3 1001 1001 4096 ... workspace
-rw-r--r--  1 1001 1001   42 ... config.json
~~~

Một tiến trình trong container chạy với `uid=1000`, `gid=1000` không tự trở thành chủ file chỉ vì trong container cũng có tên user `developer`. Kernel kiểm tra **các ID số** cùng quyền và chính sách liên quan.

Để xem trên host Linux:

~~~bash
id
id -u
id -g
ls -ldn ./workspace
~~~

Để xem trong container:

~~~bash
docker compose exec app id
docker compose exec app ls -ldn /workspace
~~~

Trong output của `ls -ln`, cột owner/group là số; điều này hữu ích khi trong image không có entry tên user tương ứng với UID/GID của host.

### 3.2. Ví dụ permission denied

Giả sử thư mục trên host là `drwxr-xr-x` thuộc UID 1001, còn tiến trình container chạy UID 1000:

- Owner có quyền ghi; group/others chỉ đọc và đi qua thư mục.
- UID 1000 không phải owner. Nếu không thuộc group được cấp quyền ghi và không có ACL khác, lệnh tạo file trong thư mục sẽ bị từ chối.
- Khai báo `volumes: ["./workspace:/workspace"]` **không tự sửa quyền** trên host.

Ngược lại, nếu container chạy root và ghi vào Linux bind mount, những file mới có thể mang owner UID 0 trên host, gây khó chịu cho editor và lệnh build trên máy phát triển.

### 3.3. Giải pháp thường phù hợp: Chạy bằng UID/GID của người dùng

~~~yaml
services:
  app:
    image: alpine:3.21
    user: "${LOCAL_UID:-1000}:${LOCAL_GID:-1000}"
    command: ["sleep", "3600"]
    volumes:
      - ./workspace:/workspace
~~~

Trên Linux dùng Bash/Zsh:

~~~bash
export LOCAL_UID="$(id -u)"
export LOCAL_GID="$(id -g)"
docker compose config --quiet
docker compose up -d
~~~

Compose thay biến từ shell hoặc `.env` trước khi tạo container. Khi UID/GID bên trong trùng owner/group trên host, thao tác ghi vào bind mount **thường** thuận lợi hơn, miễn quyền/ACL của file thật sự cho phép.

**Không coi việc khớp UID/GID là giải pháp tuyệt đối:**

- Named volume hoặc tmpfs vẫn có owner/mode riêng.
- Process có thể cần truy cập thư mục khác thuộc root trong image.
- Docker daemon chạy ở chế độ rootless hoặc có `userns-remap` làm thay đổi ánh xạ ID.
- Docker Desktop có lớp chuyển đổi quyền/ownership khác Linux native.
- SELinux/AppArmor hoặc mount read-only vẫn có thể từ chối truy cập.

### 3.4. Dùng `group_add` khi quyền nằm ở group

Nếu một thư mục chia sẻ có group được cấp quyền ghi, bạn có thể cân nhắc:

~~~yaml
services:
  app:
    image: alpine:3.21
    user: "1000:1000"
    group_add:
      - "2000"
    volumes:
      - ./workspace:/workspace
~~~

Ví dụ này giả định group ID `2000` trên filesystem nguồn được cấp quyền cần thiết. `group_add` thêm nhóm phụ cho tiến trình container, không tự thay group owner của file, cũng không mở rộng quyền khi ACL/SELinux từ chối.

Với thư mục được nhiều người sử dụng, nên quản lý group owner, setgid bit và ACL bằng quy trình host phù hợp thay vì chỉnh toàn bộ repository bằng root.

## 4. Không dùng `chmod 777` hoặc `privileged` để che lỗi

Khi thấy `Permission denied`, một phản ứng vội là:

~~~bash
chmod -R 777 ./workspace
~~~

Điều này mở quyền đọc, ghi và thực thi quá rộng cho nhiều user trên host, làm mất các ranh giới cần thiết và có thể thay đổi mode của tệp không nên executable.

Tương tự, cấu hình:

~~~yaml
services:
  app:
    privileged: true
~~~

**không phải** cách chuẩn để xử lý UID/GID hoặc file sharing. Chế độ đặc quyền mở rộng quyền truy cập của container và làm tăng rủi ro nếu tiến trình bị khai thác. Nó không khắc phục gốc rễ của lỗi đường dẫn, quyền source hoặc cơ chế chia sẻ Desktop.

### Quy trình sửa quyền có kiểm soát

1. Xác nhận `.Mounts` để biết source và destination thật.
2. Kiểm tra `id` trong container và owner/group/mode của đường dẫn host.
3. Kiểm tra `read_only`, permission bits, ACL và chính sách bảo mật có liên quan.
4. Chọn user/group phù hợp; chỉ điều chỉnh quyền trên **đúng thư mục ứng dụng sở hữu**.
5. Nếu named volume mới thuộc root, cấp quyền ở bước init thích hợp thay vì mở toàn bộ host.
6. Thử đọc, tạo, sửa, xóa một file thử nghiệm dưới đúng user runtime.

Với thư mục dữ liệu production, mọi `chown`/`chmod` phải có phạm vi và kế hoạch rõ ràng, có backup. Không sửa đệ quy dữ liệu của database đang chạy chỉ để “thử”.

## 5. Khác biệt giữa Linux native, macOS và Windows/WSL 2

### 5.1. Docker Engine trên Linux

Trên Linux native, bind mount một đường dẫn local thường đi qua kernel/filesystem host tương đối trực tiếp. UID/GID, permission bits, ACL và nhãn LSM của host có ảnh hưởng lớn.

Trong tình huống đơn giản:

~~~yaml
volumes:
  - ./workspace:/workspace
~~~

source `./workspace` tương ứng với thư mục thực của host/Engine. Thời gian I/O còn phụ thuộc filesystem, ổ đĩa, số tệp, antivirus/security agent, network filesystem và workload, chứ không chỉ việc có dùng Docker hay không.

Nếu Engine có SELinux enforcing, quyền UNIX trông đúng **vẫn có thể** bị từ chối vì label. Nếu Engine chạy rootless, user namespace mapping có thể làm owner hiển thị khác dự kiến.

### 5.2. Docker Desktop trên macOS

Container Linux chạy trong Linux VM do Docker Desktop quản lý. Bind mount source từ macOS cần cơ chế chia sẻ tệp giữa macOS và VM. Các cơ chế như **VirtioFS** hoặc công nghệ file sharing khác tùy phiên bản/cấu hình có thể tạo ra:

- Độ trễ metadata cao hơn đối với `stat`, `readdir` và thao tác nhiều file nhỏ.
- Ngữ nghĩa `chmod`/`chown` hoặc owner hiển thị khác với Linux native.
- Khác biệt về thay đổi file và sự kiện file watcher.
- Ràng buộc về đường dẫn được phép chia sẻ từ host.

**Không khẳng định một tỷ lệ chậm cố định** như “bind mount luôn chậm hơn 10 lần”. Hãy đo đúng workload trên đúng phiên bản Docker Desktop và máy thực tế.

Ở macOS, filesystem thường có quy tắc không phân biệt chữ hoa/chữ thường theo cấu hình mặc định, trong khi Linux filesystem trong VM thường phân biệt. Hai file `Config.yaml` và `config.yaml` có thể dẫn tới xung đột khi source được chia sẻ từ filesystem không phân biệt chữ hoa/chữ thường.

### 5.3. Docker Desktop trên Windows với WSL 2

Có hai nơi để source code thường được đặt:

- **Filesystem Linux của distro WSL**, ví dụ `/home/dev/project`.
- **Filesystem Windows được truy cập từ WSL**, ví dụ `/mnt/c/Users/.../project`.

Đối với workload Linux containers gồm nhiều file nhỏ, đặt source trong **filesystem Linux của WSL** thường giúp giảm overhead chia sẻ so với làm việc trực tiếp qua `/mnt/c`. Đây là hướng tối ưu phổ biến, không phải cam kết tốc độ cho mọi máy và mọi workload.

Chạy Compose từ terminal WSL cùng thư mục project Linux khi áp dụng cách này. Kiểm tra integration của Docker Desktop với distro WSL và Docker context đang sử dụng; không giả định chạy lệnh từ PowerShell trên Windows path sẽ có cùng hiệu năng và ngữ nghĩa mount.

Các vấn đề khác cần để ý:

- Windows filesystem có ACL và cơ chế metadata khác permission bits Linux; `chmod` trong WSL trên `/mnt/c` có thể không cư xử như trên ext4.
- Tool Windows, antivirus hoặc indexer có thể làm tăng I/O latency khi project có rất nhiều file.
- Đường dẫn chứa khoảng trắng, dấu `\`, chữ hoa/chữ thường và symlink cần được kiểm tra khi chuyển giữa Windows shell và WSL.
- Kết thúc dòng CRLF/LF có thể ảnh hưởng shebang hoặc script thực thi trong Linux container; kiểm soát thông qua Git attributes và editor, không quy lỗi này cho Compose `volumes`.

### 5.4. Docker context trỏ tới Engine từ xa

Bind mount gắn **filesystem của máy nơi Docker daemon chạy**, không tự gắn thư mục local của laptop vào máy remote chỉ vì bạn gọi `docker compose` ở laptop.

Ví dụ source `./workspace` trên máy phát triển không bảo đảm sẽ có nội dung đó ở cùng đường dẫn trên remote Engine. Nếu Compose không thể cung cấp source path hợp lệ trên Engine, bạn có thể gặp lỗi không tìm thấy đường dẫn hoặc mount nhầm dữ liệu.

Với CI/remote Engine, cân nhắc **build image từ source** để chạy, named volumes cho state, hoặc quy trình đồng bộ source được quản trị. Không coi bind mount là kênh truyền dữ liệu tùy ý giữa hai máy.

### Bảng tóm tắt

| Môi trường | Rủi ro nổi bật | Hướng kiểm tra/tối ưu |
| --- | --- | --- |
| Linux native | UID/GID, ACL, SELinux, root-owned files | `id`, `ls -ln`, user mapping, nhãn bảo mật |
| Docker Desktop macOS | File sharing qua VM, nhiều file nhỏ, watcher | Đo latency, giảm bind phần dependency/cache |
| Docker Desktop + WSL 2 | Source trên `/mnt/c`, metadata Windows, watcher | Ưu tiên source ở Linux filesystem của WSL khi phù hợp |
| Windows containers | Ngữ nghĩa mount/tmpfs và đường dẫn khác Linux | Thiết kế theo Windows runtime; không chạy nguyên lab Linux |
| Remote Engine | Source path trên daemon host khác CLI host | Kiểm tra Docker context và file tồn tại phía Engine |
| CI ephemeral runner | UID/GID runner, thư mục job, volume không bền qua job | Khởi tạo permission rõ, build lại state test, không giả định volume qua runner |

## 6. SELinux, rootless Docker và user namespace: vì sao `ls -l` chưa đủ?

### 6.1. SELinux trên một số Linux hosts

SELinux có thể chặn container truy cập bind mount dù file cho phép theo UID/GID. Docker có các tùy chọn relabel bind mount theo môi trường, chẳng hạn suffix `:z` cho trường hợp dùng chung và `:Z` cho trường hợp gán nhãn riêng.

Ví dụ minh họa trên host Linux có SELinux và dùng Docker Engine hỗ trợ:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - ./workspace:/workspace:Z
~~~

**Cảnh báo:** tùy chọn relabel có thể thay đổi nhãn SELinux trên thư mục host. Không áp dụng trên thư mục hệ thống, home dùng chung hoặc dữ liệu nhạy cảm khi chưa hiểu hậu quả. `:Z` không phù hợp để tùy tiện chia sẻ một nguồn cho nhiều container ở những bối cảnh cần nhãn chung. Hành vi còn phụ thuộc Engine, runtime, driver và phiên bản Compose; các nền tảng không dùng SELinux có thể bỏ qua các tùy chọn này.

Hãy xem audit log/SELinux denial nếu nghi ngờ, thay vì mở toàn bộ quyền file hoặc tắt SELinux.

### 6.2. Rootless và `userns-remap`

Ở Docker rootless hoặc daemon cấu hình user namespace remapping, UID/GID trong container được ánh xạ tới các ID khác ở host. Vì vậy:

- Container hiển thị `uid=0` không nhất thiết có quyền root tương đương trên host.
- File owner trên host có thể là một subuid/subgid được ánh xạ.
- Chỉ thêm `user: "1000:1000"` có thể không đủ để giải quyết quyền của bind mount.
- Cần xem cách Engine triển khai user namespaces và quyền đường dẫn nguồn; không tự ý chown cả repository sang một subuid vì suy đoán.

Điều này càng quan trọng khi tái sử dụng cùng Compose YAML trên workstation, remote dev host và CI.

### 6.3. Read-only bind mount để giảm rủi ro ghi ngoài ý muốn

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
~~~

Đây là lựa chọn phù hợp khi service chỉ cần **đọc** file cấu hình từ host.

- `read_only: true` bảo vệ **mount này** khỏi thao tác ghi từ container theo cách mount read-only.
- `create_host_path: false` yêu cầu không tự tạo source path khi đường dẫn chưa tồn tại; hỗ trợ giảm lỗi “nhập nhầm đường dẫn nhưng thấy thư mục rỗng”.
- `read_only` không bảo vệ các mount khác, không thay authentication và không ngăn tiến trình khác trên host chỉnh file.
- Tính năng `create_host_path` ở long syntax yêu cầu Compose plugin có hỗ trợ; kiểm tra phiên bản thực tế nếu file không được chấp nhận.

Đối với cấu hình production hoặc CI, nhiều nhóm chọn **COPY cấu hình không nhạy cảm vào image** hoặc cấp qua config/secret mechanism, thay vì bind mount file từ host vào runtime tùy ý.

## 7. Tối ưu I/O: file source, dependency và thư mục phát sinh không nhất thiết cùng nơi

### 7.1. Workload nhiều file nhỏ thường nhạy với bind mount

Một chương trình có thể đọc/ghi:

- Hàng nghìn file trong `node_modules` hoặc `vendor`.
- Cache của package manager, bytecode, build artifacts, compiled classes.
- File metadata phục vụ hot reload hoặc file watcher.
- File database nhỏ, lockfile, temporary sockets.

Trên Docker Desktop, mỗi thao tác qua ranh giới host–VM có thể tăng chi phí so với làm việc trong filesystem Linux VM. Vì vậy đặt **mọi thứ** vào một bind mount source lớn có thể làm vòng lặp phát triển chậm.

### 7.2. Mẫu thường dùng: bind source, named volume cho dependency

~~~yaml
services:
  web:
    image: node:22-alpine
    working_dir: /app
    command: ["sh", "-c", "npm install && npm run dev"]
    volumes:
      - type: bind
        source: ./web
        target: /app
      - type: volume
        source: web_node_modules
        target: /app/node_modules
    ports:
      - "127.0.0.1:3000:3000"

volumes:
  web_node_modules: {}
~~~

Đây là **mẫu kiến trúc**, không phải stack chạy ngay: thư mục `./web` phải có `package.json` và script `dev` thực tế, đồng thời ứng dụng phải lắng nghe trên interface phù hợp.

Ý nghĩa:

- Mã nguồn trong `./web` được cập nhật từ editor host và hiển thị cho container.
- Dependency bên trong `/app/node_modules` nằm trên named volume do Docker quản lý, giảm số thao tác I/O nhỏ qua bind mount host.
- Khi Docker mount nguồn thứ hai lên `/app/node_modules`, nội dung tại target này **che** nội dung đến từ bind mount `/app` ở cùng đường dẫn.
- Vì dependency không nằm ở host source, người dùng cần quy trình cài đặt và cập nhật chúng phù hợp với image/architecture của container.

Nếu image đã có dependency được cài tại target và bạn mount volume trống lên đó, Docker có thể sao chép nội dung ban đầu vào volume theo cơ chế volume population; không nên dựa vào hành vi ngầm này như cách quản lý dependencies duy nhất. Dùng install step rõ ràng và lockfile.

### 7.3. Khi nào không nên để cache bền vững?

- Cache test cần sạch giữa các lần chạy để tránh false positive.
- Dependency của hai kiến trúc khác nhau có native binary không tương thích.
- Package manager hoặc build tool đã thay version nhưng cache không được phân tách.
- CI chạy đồng thời và cùng ghi một volume có tên cố định.

Trong những trường hợp này, đặt tên volume theo project/job, dùng cache key có tính đến platform/lockfile, hoặc tái tạo cache có chủ đích.

### 7.4. Named volume không phải tối ưu phù hợp cho mọi thứ

Nếu bạn cần trực tiếp xem/sửa user upload từ host, bind mount có thể tiện hơn. Nếu dữ liệu nghiệp vụ cần backup và migration, named volume là lựa chọn Docker-native nhưng vẫn cần kế hoạch backup. Nếu file chỉ tồn tại trong vài giây cho một request, tmpfs có thể hợp lý nếu hạn mức memory và security policy cho phép.

Tiêu chí là **đặc tính truy cập và vòng đời dữ liệu**, không đơn thuần cứ dùng volume vì “nhanh hơn”.

## 8. tmpfs: nhanh ở đâu, mất dữ liệu khi nào và có giới hạn gì?

### 8.1. Khai báo tmpfs trong service

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    tmpfs:
      - /scratch
~~~

Trên Linux container runtime hỗ trợ, `/scratch` là vùng mount tmpfs dùng cho dữ liệu tạm, không dùng named volume hoặc bind source. Khi container dừng và mount bị tháo, các file ở đó không được giữ lại theo cơ chế persistence.

Ví dụ nghiệp vụ: file tạm xử lý ảnh, file trung gian của compiler hoặc dữ liệu request cần xóa sau khi kết thúc container.

### 8.2. Long syntax để kiểm soát dung lượng và quyền

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    volumes:
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 67108864
          mode: 1777
~~~

Ở đây `size` đặt hạn mức **64 MiB** theo byte; `mode` chỉ định permission mode theo quy ước mount tmpfs (thường biểu diễn với các chữ số bát phân). Các tùy chọn được hỗ trợ phụ thuộc Docker Engine/Compose plugin và nền tảng; kiểm tra `docker compose config` cùng `docker container inspect`.

- tmpfs vẫn tiêu thụ tài nguyên bộ nhớ, có thể chịu áp lực memory và tác động của swap.
- Không nên mặc định tmpfs “không bao giờ ghi xuống đĩa”: hệ điều hành có thể sử dụng swap tùy cấu hình.
- tmpfs không phải backup, không tự mã hóa dữ liệu, không phải secret manager.
- Không dùng tmpfs cho PostgreSQL data directory hoặc tệp cần giữ sau recreate.
- Trên Windows containers và một số môi trường không hỗ trợ tmpfs như Linux, cấu hình cần được thiết kế riêng hoặc có thể không chạy.

### 8.3. Tại sao tmpfs đôi khi khắc phục cả lỗi quyền?

Một ứng dụng chạy non-root có thể cần ghi `/tmp` hoặc `/run`, trong khi filesystem image được đặt `read_only: true`. Mount tmpfs với owner/mode phù hợp cung cấp vùng ghi tạm mà không cần mở quyền ghi cho toàn bộ root filesystem.

Ví dụ **minh họa**:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "echo ok > /scratch/ready; sleep 3600"]
    read_only: true
    tmpfs:
      - /scratch
~~~

Khi ứng dụng thực tế cần user khác root, phải kiểm tra mode/UID/GID của tmpfs. Không sửa bằng cách bật `privileged`; hãy cấp đúng vùng ghi cần thiết.

## 9. Thực hành: một service với bind mount, named volume và tmpfs

Bài lab dùng image Python và một file benchmark nhỏ. Mục đích là **so sánh ba nơi ghi trong cùng container**, kiểm tra quyền và xem dữ liệu nào tồn tại sau recreate.

**Môi trường khuyến nghị:** Docker Engine chạy Linux containers hoặc Docker Desktop Linux containers có Compose plugin hiện đại. Nếu đang dùng Windows containers, cần thay đổi bài lab theo nền tảng tương ứng.

### 9.1. Cấu trúc thư mục

~~~text
mount-platform-lab/
├── compose.yaml
├── .env.example
├── .env
├── .gitignore
└── workspace/
    └── bench.py
~~~

Tạo các thư mục, đặt terminal ở `mount-platform-lab`. Bash/Zsh:

~~~bash
mkdir -p mount-platform-lab/workspace
cd mount-platform-lab
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force mount-platform-lab\workspace | Out-Null
Set-Location mount-platform-lab
~~~

Tạo trước `workspace/` là quan trọng vì ví dụ dùng `create_host_path: false`, nhằm không tự tạo thư mục rỗng khi đánh nhầm source.

### 9.2. `.env.example` và `.gitignore`

Nội dung `.env.example`:

~~~dotenv
# UID/GID là giá trị mẫu; trên Linux hãy thay bằng kết quả id -u/id -g.
LAB_UID=1000
LAB_GID=1000
~~~

Bash/Zsh:

~~~bash
cp .env.example .env
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

Trên Linux native, sửa `.env` để khớp UID/GID của user sở hữu `workspace`. Có thể lấy thông tin bằng:

~~~bash
id -u
id -g
ls -ldn ./workspace
~~~

Đừng dùng kết quả này để suy ra quyền tương đương trên Windows/macOS Docker Desktop: hãy kiểm tra bằng phép thử ghi thật.

Tệp `.gitignore`:

~~~gitignore
.env
workspace/host-marker.txt
workspace/bench-output/
~~~

### 9.3. `compose.yaml`

~~~yaml
name: mount_platform_lab

services:
  init-cache:
    image: alpine:3.21
    user: "0:0"
    command:
      - sh
      - -c
      - "chown -R ${LAB_UID:-1000}:${LAB_GID:-1000} /cache"
    volumes:
      - dep_cache:/cache

  dev:
    image: python:3.12-alpine
    user: "${LAB_UID:-1000}:${LAB_GID:-1000}"
    working_dir: /workspace
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    volumes:
      - type: bind
        source: ./workspace
        target: /workspace
        bind:
          create_host_path: false
      - type: volume
        source: dep_cache
        target: /cache
      - type: tmpfs
        target: /scratch
        tmpfs:
          size: 67108864
          mode: 1777
    depends_on:
      init-cache:
        condition: service_completed_successfully
    networks:
      - devnet

networks:
  devnet: {}

volumes:
  dep_cache: {}
~~~

**Cách đọc cấu hình:**

- `init-cache` chạy một lần bằng root **chỉ trên named volume `dep_cache`** để đặt owner UID/GID, rồi kết thúc. Nó không bind mount thư mục source nên không chown repository.
- `dev.user` dùng UID/GID chỉ định bởi `.env`. Container không cần người dùng có tên tương ứng bên trong `/etc/passwd` để kernel áp dụng ID số.
- `/workspace` là bind mount có nguồn ở host; editor có thể sửa `bench.py` và container đọc phiên bản mới.
- `/cache` là named volume Docker quản lý; init step giúp tiến trình non-root ghi được.
- `/scratch` là tmpfs 64 MiB có mode cho phép ghi file tạm, nhưng **không lưu dữ liệu qua recreate**.
- `depends_on: service_completed_successfully` yêu cầu init-cache kết thúc thành công trước khi khởi tạo dev. Cần Compose plugin đủ mới để hỗ trợ điều kiện này.
- `devnet` cho biết service có network riêng, thuận tiện mở rộng thành ứng dụng nhiều container. Bài lab hiện không cần publish host port.

**Phạm vi an toàn:** ví dụ root init chỉ thay ownership của **named volume riêng của lab**. Không chuyển cách làm này thành lệnh `chown -R` trên thư mục host dùng chung hay database production.

### 9.4. `workspace/bench.py`

Chương trình sau tạo 300 file nhỏ, đọc/kiểm tra chúng rồi xóa thư mục test. Nó đo thời gian riêng cho bind mount, named volume và tmpfs.

~~~python
from pathlib import Path
from time import perf_counter
import shutil
import tempfile

COUNT = 300
TARGETS = [
    ("bind", Path("/workspace")),
    ("volume", Path("/cache")),
    ("tmpfs", Path("/scratch")),
]

def benchmark(label: str, root: Path) -> None:
    directory = Path(tempfile.mkdtemp(prefix="mount-bench-", dir=root))
    try:
        start = perf_counter()
        for index in range(COUNT):
            (directory / f"part-{index:04d}.txt").write_text(
                f"sample-{index}\n",
                encoding="utf-8",
            )
        write_ms = (perf_counter() - start) * 1000

        start = perf_counter()
        total = 0
        for index in range(COUNT):
            total += len(
                (directory / f"part-{index:04d}.txt").read_text(
                    encoding="utf-8"
                )
            )
        read_ms = (perf_counter() - start) * 1000

        print(
            f"{label:>6}: "
            f"write={write_ms:8.1f} ms; "
            f"read={read_ms:8.1f} ms; "
            f"chars={total}"
        )
    finally:
        shutil.rmtree(directory)

for label, root in TARGETS:
    benchmark(label, root)
~~~

Đây là **microbenchmark minh họa**, không phải benchmark chính thức của Docker:

- Kết quả phụ thuộc CPU, cache filesystem, tốc độ disk, VM, antivirus, tải hệ thống và thứ tự thử.
- Các lần chạy sau có thể hưởng OS cache.
- Dung lượng và số thao tác nhỏ, không đo được toàn bộ đặc tính ứng dụng thật.
- Thời gian thấp hơn trong một lần chạy **không chứng minh** lớp lưu trữ ấy phù hợp cho dữ liệu nghiệp vụ.

Nếu muốn so sánh nghiêm túc, chạy nhiều vòng, thay đổi thứ tự test, ghi thông tin host/Engine/Compose/version và đo workload thực (package install, file watcher, test suite).

### 9.5. Kiểm tra cấu hình, khởi động và thông tin quyền

~~~bash
docker context show
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec dev id
docker compose exec dev ls -ldn /workspace /cache /scratch
~~~

Nếu `dev` chưa lên, kiểm tra:

~~~bash
docker compose logs init-cache
docker compose logs dev
~~~

Khi UID/GID trong `.env` không có quyền ghi vào `./workspace`, bạn có thể thấy `Permission denied`. Hãy ghi nhận kết quả và sửa theo quy trình ở mục 3–6; không vội thêm `privileged` hoặc chạy `chmod -R 777`.

### 9.6. Chứng minh quyền ghi ở từng nơi

~~~bash
docker compose exec dev sh -c 'printf "%s\n" "from-container" > /workspace/host-marker.txt'
docker compose exec dev sh -c 'printf "%s\n" "persist" > /cache/cache-marker.txt'
docker compose exec dev sh -c 'printf "%s\n" "temporary" > /scratch/tmp-marker.txt'
~~~

Đọc lại ngay:

~~~bash
docker compose exec dev cat /workspace/host-marker.txt
docker compose exec dev cat /cache/cache-marker.txt
docker compose exec dev cat /scratch/tmp-marker.txt
~~~

Trên host, bạn cũng có thể đọc `workspace/host-marker.txt` bằng editor/terminal. File đó xuất hiện trên host vì **`/workspace` là bind mount**.

Với `/cache`, kiểm tra tên volume qua:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=mount_platform_lab"
~~~

Dữ liệu trong named volume không mặc định hiển thị như một thư mục `./cache` dưới project trên host.

### 9.7. Đo thao tác file nhỏ

~~~bash
docker compose exec dev python bench.py
~~~

Ví dụ format output:

~~~text
  bind: write=  310.2 ms; read=  145.1 ms; chars=3190
volume: write=   60.5 ms; read=   22.4 ms; chars=3190
 tmpfs: write=   18.9 ms; read=    8.1 ms; chars=3190
~~~

**Số thời gian trên chỉ là minh họa, không phải số đo đã chạy ở môi trường của bạn.** Thứ tự nhanh/chậm có thể khác, đặc biệt trên Linux native, filesystem nhanh hoặc hệ thống đang chịu áp lực tài nguyên.

Khi thấy bind mount chậm đáng kể trên Docker Desktop, hãy xem việc đặt dependency/build artifacts trên named volume và giữ source code trên bind mount. Khi workload thực chủ yếu là streaming I/O hoặc ít file lớn, sự khác biệt có thể nhỏ hơn nhiều.

### 9.8. Inspect mount thật của container

Lấy container ID:

~~~bash
docker compose ps -q dev
~~~

Thay `DEV_ID` bằng ID trả về:

~~~bash
docker container inspect DEV_ID --format '{{json .Mounts}}'
~~~

Tìm:

| Target trong container | `Type` kỳ vọng | Source/Name kỳ vọng |
| --- | --- | --- |
| `/workspace` | `bind` | Đường dẫn nguồn `./workspace` trên Engine |
| `/cache` | `volume` | Named volume tương ứng `dep_cache` |
| `/scratch` | `tmpfs` | Mount tạm; không có named volume bền vững |

Một số phiên bản Docker báo tmpfs trong những phần khác nhau của dữ liệu inspect, chẳng hạn cấu hình `HostConfig.Tmpfs`. Vì vậy nếu `.Mounts` không liệt kê tmpfs theo cách bạn chờ đợi, hãy kiểm tra thêm:

~~~bash
docker container inspect DEV_ID --format '{{json .HostConfig.Tmpfs}}'
docker compose exec dev sh -c 'mount | grep /scratch'
~~~

Cách hiển thị của lệnh `mount` và `inspect` phụ thuộc runtime; không nên lấy thiếu một trường hiển thị làm bằng chứng tmpfs không tồn tại nếu phép thử đọc/ghi hoặc mount table vẫn xác nhận được.

### 9.9. Tạo lại container và so sánh vòng đời dữ liệu

Ghi ID trước recreate:

~~~bash
docker compose ps -q dev
~~~

Sau đó:

~~~bash
docker compose up -d --force-recreate dev
docker compose ps -q dev
~~~

ID container `dev` kỳ vọng thay đổi. Kiểm tra lại:

~~~bash
docker compose exec dev cat /workspace/host-marker.txt
docker compose exec dev cat /cache/cache-marker.txt
docker compose exec dev sh -c 'if test -e /scratch/tmp-marker.txt; then echo "tmpfs unexpectedly retained"; else echo "tmpfs marker absent after recreate"; fi'
~~~

Kết luận kỳ vọng:

- `host-marker.txt` **còn**: cùng bind source được mount trở lại.
- `cache-marker.txt` **còn**: cùng named volume được dùng lại.
- `tmp-marker.txt` **không còn**: tmpfs mới không phải vùng lưu bền vững.

Nếu file mất ngoài dự kiến, kiểm tra lại project name, Docker context, mount source/target và liệu init-cache hay script nào đã dọn nội dung không. Không nên vội kết luận Docker đã tự xóa named volume.

### 9.10. Dọn lab

~~~bash
docker compose down
~~~

Lệnh này xóa container và network do Compose tạo nhưng **mặc định giữ named volume** `dep_cache`. Đồng thời thư mục `workspace` và `host-marker.txt` vẫn ở host.

Nếu cần reset named volume của **lab dùng một lần**, `docker compose down -v` có thể xóa volume project, nhưng đây là thao tác xóa dữ liệu. Chỉ làm khi đã xác nhận đúng Docker context/project và không còn dữ liệu cần giữ. Việc xóa volume không tự xóa source bind mount phía host.

## 10. File watcher, symlink, case sensitivity và line endings

Hiệu năng file sharing không chỉ biểu hiện ở thời gian đọc/ghi. Một số sự cố khiến developer tưởng ứng dụng không nhận source mới.

### 10.1. File watcher hoặc hot reload chậm phản hồi

Ứng dụng Node.js, Python, Java, Vite hay framework khác có thể theo dõi thay đổi file bằng sự kiện filesystem. Trên Docker Desktop hoặc share qua WSL/Windows filesystem, những sự kiện này có thể bị trễ, được gộp hoặc không giống Linux native.

**Cách điều tra:**

1. Xác nhận file được sửa trên host đã **thực sự thay đổi trong container** bằng `cat` hoặc checksum.
2. Xác nhận tiến trình ứng dụng đang watch đúng đường dẫn container.
3. Kiểm tra cơ chế watcher và phiên bản framework.
4. Nếu thật sự cần, bật **polling** theo tùy chọn được framework hỗ trợ; chấp nhận rằng polling có thể tốn CPU và I/O hơn.
5. Trên Windows/WSL, thử chuyển source vào Linux filesystem của WSL và so sánh.

Không bật polling như một mặc định cho mọi dự án trước khi có phép thử. Và không dùng `expose`, `ports` hay `depends_on` để giải quyết lỗi watcher, vì chúng thuộc lớp khác.

### 10.2. Symlink và đường dẫn ngoài mount

Symlink trong source có thể trỏ đến vị trí **ngoài thư mục bind mount**. Đường dẫn đích có thể không tồn tại trong container, hoặc được giải quyết khác khi host là Windows/macOS.

Kiểm tra từ trong container:

~~~bash
docker compose exec dev ls -la /workspace
~~~

Nếu source chứa symlink tới thư mục khác, hãy thiết kế mount đúng những nguồn cần thiết hoặc đóng gói dependency vào image/volume; không mở nguyên thư mục home của host chỉ để làm symlink hoạt động.

### 10.3. Chữ hoa/chữ thường

Trên Linux thường phân biệt `Config.yaml` và `config.yaml`. Trên nhiều filesystem macOS/Windows mặc định, hai tên có thể bị coi là tương đương. Một build chạy trên Linux CI có thể phát hiện import path sai mà laptop không nhận ra.

Khắc phục bằng cách chuẩn hóa quy tắc đặt tên, dùng Git kiểm tra rename khác case và chạy test trên môi trường Linux giống CI. Không coi đó là lỗi quyền `chmod`.

### 10.4. CRLF/LF và executable bit

Nếu script trong bind mount báo `/bin/sh^M: bad interpreter`, thường là do dòng CRLF thay vì LF. Nếu script báo `Permission denied` khi chạy trực tiếp, có thể do executable bit hoặc mount policy. Cần phân biệt:

- `Permission denied` khi **mở file để ghi**: owner/group/mode/ACL/LSM/read-only.
- `Permission denied` khi **thực thi**: executable bit, interpreter, mount `noexec` hoặc policy.
- `bad interpreter`: shebang/line ending/interpreter.
- `File not found`: path, case sensitivity hoặc symlink.

Giải pháp phải nhắm đúng nguyên nhân; không biến mọi lỗi thành yêu cầu chạy container root.

## 11. Kết hợp bind mount, tmpfs và named volume trong stack nhiều service

Một ứng dụng thực tế có thể gồm API, worker và PostgreSQL:

~~~mermaid
flowchart TD
    H["Editor / source trên host"] -->|"bind mount"| A["API dev container"]
    H -->|"bind mount"| W["Worker dev container"]
    V[("Named volume: deps/cache")] --- A
    V --- W
    T1[("tmpfs: /scratch API")] --- A
    T2[("tmpfs: /scratch worker")] --- W
    DB[("Named volume: pg_data")] --- PG["PostgreSQL"]
    A -->|"backend network: db:5432"| PG
    W -->|"backend network: db:5432"| PG
~~~

Sơ đồ mang tính kiến trúc. Khi API và worker chạy đồng thời, **không mặc định** cho cả hai ghi cùng một cache hoặc dependency volume nếu công cụ không hỗ trợ concurrency, hoặc nếu chúng cần dependency theo kiến trúc/phiên bản khác nhau.

Một hướng tổ chức:

| Loại dữ liệu | Mount phù hợp | Lý do |
| --- | --- | --- |
| Source đang sửa bằng editor | Bind mount, thường tại project source | Cập nhật hai chiều host/container |
| Dependency build của một service | Named volume hoặc image layer | Tránh metadata-heavy operations trên Desktop bind |
| File tạm không cần giữ | tmpfs có giới hạn phù hợp | Giảm I/O và không tạo state bền vững |
| PostgreSQL data | Named volume đúng `PGDATA` của image | Bền vững qua recreate |
| Config không cần ghi | Read-only bind hoặc image/config mechanism | Giới hạn việc sửa ngoài ý muốn |
| Mật khẩu/token | Compose secrets hoặc secret manager | Không nhúng vào image hoặc file public |
| Log cần lưu lâu | Logging driver/collector hay lưu trữ chuyên dụng | Không mặc định gom mọi log vào tmpfs |
| Test artifacts cần mang ra khỏi CI | Bind source riêng hoặc upload artifacts | Kết quả còn sau khi test container kết thúc |

### 11.1. Đừng gắn dữ liệu database vào tmpfs cho hệ thống thật

Có thể một benchmark ghi dữ liệu PostgreSQL vào tmpfs rất nhanh, nhưng đó là **thử nghiệm mất dữ liệu có chủ đích**: khi container dừng hoặc mount bị tháo, dữ liệu không được giữ. Database thật cần durability, backup/restore, vận hành đúng fsync và khả năng phục hồi.

Nếu chỉ dùng PostgreSQL ephemeral cho test tích hợp, vẫn phải ghi rõ đó là môi trường dùng một lần, có seed/reset và không dùng dữ liệu quan trọng. Độ nhanh của tmpfs không phải chỉ dấu một mình của độ đúng dữ liệu.

### 11.2. Tmpfs không tự bảo đảm dữ liệu nhạy cảm an toàn

Ngay cả khi file không nằm trên named volume, dữ liệu vẫn có thể bị đọc bởi tiến trình có quyền trong container, người quản trị host hoặc qua memory/swap tùy cấu hình. Hãy kết hợp secrets, permissions, chính sách runtime và vòng đời file; không coi tmpfs là lớp mã hóa.

### 11.3. Phân biệt runtime storage và build context

Bind mount source lúc `docker compose up` là cơ chế **runtime**. `build.context` của Dockerfile là cơ chế **build-time**. Khi CI không có bind source tại cùng path, vẫn có thể build image từ source rồi chạy image mà không cần bind source runtime.

Với môi trường production, thường ưu tiên image đã build/test có version xác định, chỉ mount dữ liệu hoặc config thật sự cần thiết, thay vì gắn toàn bộ repository vào container đang chạy.

## 12. Đọc và phân tích lỗi mount theo từng lớp

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `Permission denied` khi tạo file trong `/workspace` | UID/GID, permission bits, ACL, SELinux, read-only | `id`, `ls -ldn`, inspect `RW`, user/group phù hợp |
| File host bị root sở hữu sau khi chạy container | Tiến trình container chạy root trên Linux bind mount | Chọn `user` phù hợp; sửa ownership có phạm vi nếu cần |
| `/cache` không cho user 1000 ghi | Named volume mới thuộc root | Init container/entrypoint cấp ownership có kiểm soát |
| `/scratch` không cho non-root ghi | Tmpfs mode/ownership không phù hợp | Kiểm tra mount mode; khai báo tmpfs mode phù hợp |
| File nguồn không xuất hiện trong container | Bind source sai, Docker context remote, mount che path | `docker compose config` và container `.Mounts` |
| Tệp cấu hình biến thành thư mục rỗng | Short syntax bind có thể tự tạo source path nếu không có | Tạo đúng file, dùng long syntax `create_host_path: false` |
| Source code cập nhật nhưng app không reload | Watcher events qua file sharing bị trễ hoặc sai watch path | Kiểm tra nội dung trong container, watcher và polling |
| `npm install`/test suite quá chậm trên Desktop | Rất nhiều thao tác file nhỏ qua bind mount | Đưa dependencies/cache vào named volume, đo trước/sau |
| Windows/WSL `/mnt/c` chậm | I/O qua Windows filesystem/file sharing layer | Thử source trong Linux filesystem của WSL |
| `chmod` trong container không hiệu quả như Linux native | Host ACL, Desktop sharing hoặc mount policy | Kiểm tra host filesystem và cách Docker Desktop ánh xạ quyền |
| Cùng Compose nhưng CI lỗi owner | UID/GID của runner khác developer hoặc rootless daemon | Truyền user/group theo môi trường, init volume có kiểm soát |
| File biến mất sau recreate | Đã lưu vào tmpfs/lớp ghi container hoặc đổi nguồn bind | Kiểm tra `.Mounts`, nguồn/đích và vòng đời |
| Named volume còn nhưng cache trống | Khác project name, nguồn volume, init đã xóa data | `docker volume ls/inspect`, project name, logs |
| Có `:Z` vẫn bị chặn | SELinux labeling/policy, ownership hoặc Engine khác | Kiểm tra audit log và ngữ nghĩa SELinux đúng môi trường |
| Tăng RAM bất thường | Tmpfs hoặc application cache không được giới hạn | Giới hạn tmpfs, quan sát memory, điều chỉnh workload |
| Database chậm hoặc lỗi khi bind mount qua Desktop | Độ trễ và ngữ nghĩa file sharing có thể không phù hợp | Dùng named volume cho database, kiểm thử backup và restore |
| “Sửa” lỗi bằng `privileged` | Quyền hệ thống bị mở rộng quá mức | Bỏ `privileged`, tìm lỗi cụ thể của mount/UID/GID/LSM |

### Chuỗi chẩn đoán gọn

~~~text
Xác định file/path nào lỗi và loại thao tác (đọc/ghi/thực thi)
                         │
                         ▼
docker context show + docker compose config
                         │
                         ▼
docker compose ps -q dev → docker container inspect .Mounts
                         │
                         ▼
docker compose exec dev id + ls -ldn TARGET
                         │
                         ▼
Kiểm tra host owner/ACL/SELinux, Docker Desktop hoặc WSL path
                         │
                         ▼
Thử đọc/ghi một file nhỏ và kiểm tra runtime watcher
                         │
                         ▼
Nếu vấn đề là hiệu năng: đo I/O rồi đổi chiến lược mount
~~~

Không thay đồng thời mount, user, network và Dockerfile rồi đánh giá “đã sửa được”: cần thay từng biến để biết nguyên nhân thật.

## 13. CI và khả năng tái tạo: thiết kế tách môi trường chạy

### 13.1. Những gì cần đồng nhất

Một pipeline chạy cùng source code nên ghi nhận:

- Docker context/Engine và hệ điều hành/container runtime.
- Compose plugin version.
- Image tag/digest và platform của container.
- Tên project/volume, đường dẫn mount và kiểu `bind`/`volume`/`tmpfs`.
- UID/GID mà tiến trình container dùng.
- Cách provision thư mục/volume, cùng chính sách cleanup.
- Những biến môi trường nào được nội suy trong Compose.
- Những bài test đọc/ghi/healthcheck được chạy.

**Không ép CI giống laptop ở mọi đường dẫn vật lý.** Điều quan trọng là kết quả chức năng và quyền truy cập được kiểm chứng, còn cách chia sẻ filesystem có thể khác.

### 13.2. Hạn chế bind source trong CI nếu không cần

Trong CI, có thể build image từ source checkout rồi chạy image; dependencies ở build layers hoặc cache chuẩn hóa, test artifacts được upload riêng. Điều này tránh phụ thuộc vào tốc độ bind mount của Windows/macOS và khác biệt về quyền host.

Nếu test thật sự cần bind source:

- Dùng project path xác định trên runner/Engine.
- Bảo đảm đường dẫn tồn tại trước khi gọi Compose.
- Không giả định UID/GID trong shell tương ứng với quyền host khi dùng rootless hoặc Desktop.
- Kiểm tra đường dẫn, mount và quyền bằng một thao tác ghi/đọc ngắn trước test dài.
- Tách tên Compose project/volume theo job để tránh xung đột state.
- Không xóa volume hoặc bind path do job khác sở hữu.

### 13.3. Tách cache với dữ liệu quan trọng

Khi xóa cache để debug CI, không đồng thời xóa named volume database có dữ liệu cần giữ. Khi dùng `docker compose down -v`, Compose có thể xóa named volumes thuộc project; lệnh này không phải giải pháp mặc định cho lỗi permission hoặc watcher.

Đối với production/QA có state, backup/restore phải được kiểm thử độc lập. Việc một named volume tồn tại qua recreate không đảm bảo dữ liệu không hỏng, không bị xóa hay có thể di chuyển giữa các Docker Engines.

## 14. Checklist quyết định mount và xử lý quyền

| Câu hỏi | Quyết định hoặc phép kiểm tra |
| --- | --- |
| Cần sửa file ngay từ host editor? | Cân nhắc bind mount |
| Dữ liệu có phải dependency/build cache nhiều file nhỏ? | Cân nhắc named volume hoặc image layer |
| File chỉ cần trong vòng đời container? | Cân nhắc tmpfs với giới hạn và mode phù hợp |
| Dữ liệu cần giữ khi recreate? | Không dùng tmpfs; dùng named volume/bind có nguồn ổn định |
| Nguồn bind có thật chưa? | `create_host_path: false` và kiểm tra path |
| Ứng dụng chạy UID/GID nào? | `docker compose exec ... id` |
| Source có owner/group/mode gì? | `ls -ldn`, ACL/SELinux khi có |
| Rootless/user namespace có ảnh hưởng? | Kiểm tra cấu hình Engine và ID mapping |
| Có dữ liệu file cần bảo mật? | Hạn chế mount, dùng read-only/secret manager |
| Có đang dùng macOS/WSL/remote Engine? | Kiểm tra file sharing và source path thật |
| File watcher có phản hồi đúng? | Đổi file, đọc từ container, kiểm tra watcher |
| I/O chậm đã được đo chưa? | Đo workload thật trước khi thay kiến trúc lưu trữ |
| Tmpfs có giới hạn phù hợp? | Size, mode, memory pressure và vòng đời |
| CI chạy song song được không? | Tách project/volumes/caches theo job |
| Có backup/restore với dữ liệu quan trọng? | Thử restore định kỳ, không xem volume là backup |

Checklist này giúp tránh ba quyết định cực đoan: **mount cả repository vào mọi container**, **chạy root/privileged để hết lỗi quyền**, hoặc **đưa mọi thứ vào tmpfs chỉ vì benchmark nhanh**.

## 15. Câu hỏi tự kiểm tra và bài tập

**Bài 1 — Nơi lưu và vòng đời.** So sánh file ở `/workspace` (bind), `/cache` (named volume) và `/scratch` (tmpfs). Khi recreate container, nơi nào có cơ sở để giữ dữ liệu? Nơi nào chỉ thích hợp với dữ liệu tạm?

**Bài 2 — UID/GID.** Trên Linux, thư mục host thuộc UID 1001, group 1001, mode `0755`. Container chạy UID 1000, GID 1000. Vì sao không tạo được file? Đề xuất hai phương án an toàn hơn `chmod -R 777`.

**Bài 3 — Root-owned files.** Vì sao một container chạy root có thể tạo file root-owned trong source bind mount trên Linux native? Làm thế nào để kiểm tra và tránh trong quy trình phát triển?

**Bài 4 — WSL 2.** Khi chạy Linux container với source ở `/mnt/c/Users/...`, test suite mở hàng nghìn file nhỏ chậm. Bạn sẽ thử chuyển source tới đâu và đo lại những gì?

**Bài 5 — Desktop file sharing.** Vì sao việc `chmod` hoặc `chown` hiển thị khác trên macOS Docker Desktop không nhất thiết là Compose YAML sai? Bạn sẽ kiểm tra những lớp nào trước khi thay Dockerfile?

**Bài 6 — Named volume cho dependencies.** Giải thích vì sao mount `/app` từ host rồi mount riêng `/app/node_modules` bằng named volume có thể giảm chi phí I/O trên Docker Desktop. Cần lưu ý gì với native binaries và việc cập nhật lockfile?

**Bài 7 — Tmpfs quyền ghi.** Worker chạy non-root cần ghi file tạm trong `/scratch`. Hãy viết long syntax tmpfs size 64 MiB, mode phù hợp; nêu rủi ro khi không giới hạn dung lượng.

**Bài 8 — Thực hành lab.** Tạo các file ở mục 9, chạy `id`/`ls -ldn`, viết ba marker và thực hiện benchmark. Ghi lại khác biệt giữa kết quả trên máy của bạn và ví dụ minh họa; không dùng ví dụ thời gian làm số đo thực tế.

**Bài 9 — Recreate.** Sau `up --force-recreate dev`, kiểm tra ba marker. Vì sao bind và named volume thường giữ dữ liệu còn tmpfs không? Cách xác minh container thật sự đã đổi ID là gì?

**Bài 10 — SELinux.** UID/GID và mode đúng nhưng bind mount vẫn báo permission denied trên một host SELinux. Nêu cách xác minh và vì sao `:Z` hoặc `:z` phải được dùng có hiểu biết, không áp dụng bừa cho thư mục host dùng chung.

**Bài 11 — Remote Engine.** Tệp `./workspace/bench.py` tồn tại trên laptop nhưng Compose dùng remote Docker context. Tại sao không chắc file xuất hiện trong container? Đề xuất phương án thay bind source runtime khi triển khai.

**Bài 12 — Watcher.** File trên host đã đổi và `cat` trong container hiển thị nội dung mới nhưng ứng dụng chưa reload. Vấn đề có thể nằm ở đâu? Khi nào polling là một giải pháp và chi phí của nó là gì?

**Bài 13 — Bảo mật.** Một người đề xuất mount `/var/run/docker.sock` vào container rồi bật `privileged` để sửa lỗi permission trong source. Tại sao cách này làm tăng rủi ro nghiêm trọng và không giải quyết đúng nguyên nhân?

**Bài 14 — Database storage.** Một nhóm muốn chuyển PostgreSQL data directory từ named volume sang tmpfs vì benchmark nhanh. Hãy phản biện theo yêu cầu durability, recreate, backup/restore và quyền truy cập.

**Bài 15 — Chiến lược CI.** Thiết kế một workflow gồm checkout, build, kiểm tra mount, chạy test, thu artifacts và cleanup sao cho không phụ thuộc vào source path và UID/GID ngẫu nhiên của laptop developer.

**Tiêu chí hoàn thành:** Bạn biết đọc `id`, `ls -ldn` và container `.Mounts`; phân biệt được lỗi quyền với chậm file sharing; thiết kế được source bind + dependency volume + tmpfs tạm; kiểm chứng được marker qua recreate; và giải thích được khác biệt Linux/macOS/Windows-WSL/remote Engine mà không dựa vào `chmod 777` hay `privileged`.

## Kết luận

Bind mount giúp container làm việc trực tiếp với source code từ host, nhưng **quyền UID/GID, ACL, SELinux và lớp chia sẻ filesystem** có thể khiến cùng một Compose file có hành vi khác nhau trên Linux, macOS Docker Desktop, Windows/WSL 2 và CI. Named volume thường phù hợp với dependencies hoặc dữ liệu bền vững; tmpfs hợp với dữ liệu tạm có giới hạn bộ nhớ; lớp ghi container không phải kho lưu trữ lâu dài. Thay vì mở rộng quyền vô điều kiện, hãy **inspect mount, kiểm tra user và owner, thử đọc/ghi thực tế, đo workload**, rồi chọn đúng giải pháp: user/group phù hợp, bind source vừa đủ, named volume cho cache, tmpfs cho scratch, read-only config và network/secrets/healthcheck theo nhu cầu. Cách tiếp cận này giúp môi trường phát triển và kiểm thử tích hợp Docker Compose vừa có thể tái tạo, vừa hiệu quả và dễ xử lý sự cố.
