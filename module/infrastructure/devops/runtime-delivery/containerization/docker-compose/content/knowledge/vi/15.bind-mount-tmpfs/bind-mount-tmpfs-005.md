# Nhận diện nội dung image bị che khuất khi mount đè lên đường dẫn

## 1. Tình huống: Dockerfile có tệp nhưng container lại báo không tìm thấy

Một kỹ sư xây dựng image thành công. Trong Dockerfile, mã nguồn được `COPY` vào thư mục `/app` và các package được cài sẵn trong `/app/node_modules`. Tuy nhiên, khi chạy bằng Docker Compose, ứng dụng báo:

```text
Error: Cannot find module 'express'
sh: /app/bin/server: not found
FileNotFoundError: /app/config/default.yaml
```

Một người khác dùng Nginx, biết chắc image có `/usr/share/nginx/html/index.html`, nhưng container được Compose khởi động lại thấy thư mục đó **trống**. Họ nghi ngờ image build sai, cache bị hỏng hoặc Docker đã xóa file.

Nguyên nhân có thể đơn giản hơn: **Compose gắn một mount vào đúng đường dẫn đã có nội dung trong image**. Kết quả, filesystem của mount được nhìn thấy tại đường dẫn đó, còn nội dung image bên dưới **bị che khuất (obscured)** đối với container đang chạy.

Trong chương **Bind mount và tmpfs** của module **DEVOPS_DOCKER_COMPOSE**, bài này giải thích và hướng dẫn cách nhận diện hiện tượng đó. Đây là kỹ năng quan trọng khi dựng stack phát triển/kiểm thử tích hợp nhiều container, cần phối hợp service, network, volume bền vững, biến môi trường, healthcheck và secrets.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **file được đóng vào image** với **file đang nhìn thấy tại một mount point** trong container.
2. Giải thích vì sao bind mount và tmpfs che nội dung image; nhận ra ngoại lệ **copy-up** khi dùng named volume rỗng.
3. Đọc cú pháp ngắn/dài của `services.*.volumes` và xác định `source`, `target`, `read_only`, `volume.nocopy`.
4. Chẩn đoán lỗi “file có trong image nhưng biến mất khi chạy Compose” bằng kiểm tra **container không mount** và **metadata Mounts**.
5. Chọn cách sửa ít rủi ro hơn: thu hẹp điểm mount, sửa host source, giữ thư mục image chứa dependency, hoặc quản lý dữ liệu bằng volume thích hợp.
6. Tránh xóa nhầm dữ liệu khi thay mount và phân biệt lifecycle của bind mount, named volume và tmpfs.

> **Nguyên tắc nền tảng:** mount lên một đường dẫn **không trộn tự động** các file ở nguồn mount với file của image. Container thường nhìn thấy **nội dung của nguồn được mount** tại đường dẫn đích. File image bị che vẫn tồn tại trong image; muốn thấy lại, hãy tạo container mới **không gắn mount đó**.

## 2. Hiểu cơ chế che khuất thay vì nhầm với xóa file

### 2.1. Ba lớp cần tách bạch

Khi Docker Engine tạo container, ta có:

- **Image filesystem**: các lớp nội dung đã đóng gói từ Dockerfile và base image, ví dụ `COPY app.js /app/app.js`.
- **Writable layer của container**: lớp ghi tạm thuộc container, không phải nơi lý tưởng để lưu dữ liệu cần giữ sau khi container bị xóa.
- **Mount tại đường dẫn đích**: một filesystem hoặc nguồn khác được gắn lên một đường dẫn **bên trong container**, ví dụ `/app` hoặc `/usr/share/nginx/html`.

Khi mount phủ lên `/app`, đường dẫn `/app` mà tiến trình nhìn thấy lúc runtime là **mount source**, không phải một phép hợp nhất giữa source và các file sẵn có từ image. Việc file `/app/app.js` biến mất khỏi tầm nhìn không có nghĩa các lớp image bị sửa hoặc bị xóa.

### 2.2. Sơ đồ trực quan

```mermaid
flowchart TD
    I["Image nginx<br/>/usr/share/nginx/html/index.html"]
    E["Container không mount<br/>thấy index.html của image"]
    M["Container có bind mount<br/>./site -> /usr/share/nginx/html"]
    H["Host ./site rỗng<br/>không có index.html"]
    V["Đường dẫn trong container<br/>/usr/share/nginx/html trống"]
    I --> E
    I --> M
    H --> M
    M -->|"Bind mount che nội dung image"| V
```

Hãy tưởng tượng đặt một ổ đĩa vào cùng điểm gắn kết trên Linux. Khi ổ đĩa được mount, nội dung của ổ đĩa xuất hiện ở đường dẫn đó; nội dung cũ ở phía dưới **không được nhìn thấy qua đường dẫn**. Trong container, cách an toàn để kiểm tra lại nội dung image là khởi tạo một **container khác không có mount tương ứng**. Việc “gỡ mount trực tiếp” của container đang chạy không phải quy trình Compose thông thường.

### 2.3. Dấu hiệu nhận biết

| Dấu hiệu | Khả năng liên quan đến mount | Cách xác minh |
|---|---|---|
| Dockerfile `COPY` đúng nhưng `ls` trong container không thấy file | Bind mount/tmpfs/named volume che thư mục | So sánh với container mới dùng cùng image nhưng **không mount**. |
| Tệp có trong image, nhưng tại runtime lại thấy file của host | Bind mount đang thay nội dung quan sát | Kiểm tra `Mounts.Type=bind` và `Source`. |
| `node_modules` được cài trong image nhưng app báo thiếu package | Mount cả `.:/app` che `/app/node_modules` | Kiểm tra cây mount và phần source có/không có `node_modules`. |
| File config/script trong image biến mất sau khi thêm tmpfs | Tmpfs phủ lên thư mục chứa file | Kiểm tra `Mounts.Type=tmpfs` và đích mount. |
| Named volume mới dường như vẫn chứa file image | Docker có thể **sao chép lần đầu** vào volume rỗng | Xem mục **copy-up**, phân biệt với bind/tmpfs. |
| Đổi image rồi chạy lại nhưng dữ liệu ở mount vẫn cũ | Volume/bind source vẫn chứa dữ liệu cũ | Kiểm tra vòng đời nguồn mount; không kết luận rebuild thất bại. |

## 3. So sánh bind mount, named volume và tmpfs tại đường dẫn có sẵn file

Giả sử image chứa:

```text
/usr/share/nginx/html/
├── index.html
└── 50x.html
```

Ta gắn một nguồn vào **đúng** `/usr/share/nginx/html`. Kết quả phụ thuộc loại mount và trạng thái nguồn:

| Mount vào thư mục có file image | Container thấy gì ban đầu? | File image bên dưới có bị xóa? | Dữ liệu từ mount tồn tại bao lâu? |
|---|---|---|---|
| **Bind mount** từ thư mục host rỗng | Thường **trống**; file image bị che | Không | Theo dữ liệu trên host; có thể tồn tại sau container. |
| **Bind mount** từ thư mục host có file | Thấy các file host, không tự trộn thêm file image | Không | Theo vòng đời file host. |
| **Named volume rỗng**, copy mặc định | Docker thường **copy file image tại điểm mount vào volume** rồi mới dùng volume | Không | Named volume tiếp tục tồn tại khi container bị xóa, trừ khi bị xóa riêng. |
| **Named volume đã có dữ liệu** | Thấy dữ liệu đang có trong volume; file image khác bị che | Không | Theo vòng đời của named volume. |
| **Named volume rỗng + `nocopy: true`** | Thấy volume rỗng, **không có file image** | Không | Theo vòng đời named volume. |
| **Tmpfs** | Ban đầu là filesystem tạm **trống**, file image bị che | Không | Tạm thời; mất dữ liệu khi container dừng/unmount, theo giới hạn nền tảng. |

**Ngoại lệ quan trọng:** khi một **volume rỗng** được gắn vào một thư mục container đã có dữ liệu, Docker thường sao chép dữ liệu đó vào volume theo mặc định. Vì vậy người dùng có thể **không nhận ra hiệu ứng che khuất** trong lần chạy đầu. Điều này **không áp dụng tương tự cho bind mount hoặc tmpfs**. Với `volume.nocopy: true`, bước sao chép bị vô hiệu hóa.

### Vì sao có copy-up?

Mục tiêu của cơ chế copy-up là hỗ trợ khởi tạo một volume mới bằng nội dung chuẩn đã đóng gói trong image. Ví dụ image chứa các file mẫu trong `/var/lib/app`, còn volume mới lần đầu được mount vào đúng vị trí. Docker có thể chép dữ liệu image sang volume rỗng để ứng dụng thấy tệp mặc định.

Nhưng khi volume đã có dữ liệu, Docker **không tự đồng bộ** file mới từ image vào volume mỗi lần container khởi động. Thêm `index.html` mới vào image không bảo đảm file tương ứng trong volume đang tồn tại sẽ đổi theo.

## 4. Bind mount che khuất nội dung image như thế nào?

### 4.1. Cú pháp ngắn dễ gặp

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./site:/usr/share/nginx/html
```

Trong mapping này:

- `./site`: **đường dẫn nguồn trên host Docker**, được Compose resolve theo ngữ cảnh tệp cấu hình.
- `/usr/share/nginx/html`: **đường dẫn đích trong container**.
- Nội dung đang có ở thư mục `./site` là nội dung mà Nginx sẽ thấy tại đích mount.

Nếu `./site` rỗng, các file HTML mặc định của image Nginx bị **che khuất**. Nginx có thể trả 403/404 tùy yêu cầu và cấu hình vì không tìm được tệp phù hợp; không có nghĩa image Nginx bị hỏng.

Nếu `./site` chứa `index.html` của dự án, Nginx sẽ phục vụ tệp **từ host**, thay cho `index.html` đóng trong image.

### 4.2. Cú pháp dài giúp đọc chính xác source và target

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

Cách viết này làm rõ:

- `type: bind`: nguồn là đường dẫn filesystem host.
- `source`: thư mục nguồn cần tồn tại.
- `target`: điểm mount trong container, nơi nội dung image bị che.
- `read_only: true`: container không được ghi vào bind mount qua đường dẫn này.
- `bind.create_host_path: false`: **không tự tạo thư mục nguồn nếu nó chưa tồn tại**, thay vào đó báo lỗi để người vận hành sửa đường dẫn.

`read_only` **không làm lộ lại file image** bên dưới. Nó chỉ thay quyền ghi của mount.

### 4.3. Bẫy đường dẫn host không tồn tại

Với cú pháp ngắn `./site:/usr/share/nginx/html`, Compose giữ tương thích với cú pháp cũ và có thể **tạo thư mục nguồn host** nếu `./site` chưa tồn tại. Một lỗi gõ nhầm như `./siet` thay vì `./site` có thể khiến Docker tạo thư mục `siet` rỗng, mount nó vào container và che toàn bộ file ở đích.

Triệu chứng: “image chắc chắn có index.html, nhưng Compose chỉ thấy thư mục trống”. Đây là lý do nên:

1. Kiểm tra `source` đã được resolve thành đường dẫn nào.
2. Chủ động tạo thư mục dữ liệu khi thực sự cần.
3. Dùng long syntax với `create_host_path: false` khi muốn **phát hiện sai đường dẫn sớm**.
4. Hạn chế mount quá rộng khi chỉ cần một tệp hoặc một thư mục con.

Với nhiều file Compose ghép bằng `-f`, cách resolve path cần kiểm tra theo file cơ sở/quy tắc Compose tương ứng. Trên remote Engine, bind mount sử dụng filesystem phía **Docker daemon host**, không mặc định lấy file từ laptop; Docker Desktop có cơ chế chia sẻ host file riêng. Đừng suy rằng một đường dẫn tương đối trên máy người gọi luôn tồn tại ở daemon từ xa.

### 4.4. Mount thư mục và mount tệp riêng

Nếu chỉ cần thay một file config, tránh mount cả thư mục chứa các file thực thi khác:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx/site.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

Đây là **mẫu minh họa**: `./nginx/site.conf` phải là một **tệp cấu hình Nginx hợp lệ** đã được tạo trước, phù hợp các port/path của ứng dụng. Khi bind một **file** lên file đích, nội dung file image ở đích cũng bị che, nhưng không cần che toàn bộ thư mục `/etc/nginx/conf.d`.

Nếu nguồn là thư mục nhưng đích mong đợi file (hoặc ngược lại), Docker có thể báo lỗi kiểu `not a directory` hoặc `are you trying to mount a directory onto a file`. Không nên “sửa nhanh” bằng cách tạo thư mục trống cho một source lẽ ra là file.

## 5. Named volume: nhìn thấy dữ liệu image trong lần đầu nhưng không phải phép hợp nhất

### 5.1. Volume rỗng và copy-up mặc định

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: site_content
        target: /usr/share/nginx/html

volumes:
  site_content: {}
```

Nếu `site_content` là volume **mới, rỗng**, Docker Engine thường sao chép các file có sẵn của image từ `/usr/share/nginx/html` vào volume. Vì vậy `index.html` có thể xuất hiện, khiến bạn tưởng volume mount “không che nội dung”.

Sự thật là ứng dụng **đang đọc bản sao trong volume**. Sau khi ứng dụng sửa tệp trong volume, thay đổi thuộc volume. Khi build/pull một image mới, file trong volume **không tự được đồng bộ** với image mới.

### 5.2. Cú pháp nocopy

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: blank_content
        target: /usr/share/nginx/html
        volume:
          nocopy: true

volumes:
  blank_content: {}
```

Với `nocopy: true`, Docker không sao chép dữ liệu image vào volume rỗng. Container sẽ thấy thư mục volume rỗng tại đích mount. Đây là lựa chọn hợp lý nếu bạn muốn ứng dụng **tự tạo dữ liệu hoàn toàn mới**, nhưng có thể gây lỗi nếu ứng dụng cần một file mặc định đã được đóng vào image.

`nocopy` **không xóa dữ liệu cũ của volume đã có nội dung**. Nó điều khiển cơ chế sao chép từ image vào volume trong quá trình gắn mount.

### 5.3. Volume đã có dữ liệu luôn cần được coi là nguồn riêng

Giả sử volume `myapp_site_content` đã chứa:

```text
index.html  -> "Version A from persistent volume"
```

Bạn cập nhật image với `index.html` Version B. Container mới vẫn mount cùng volume, nên tại điểm mount vẫn có thể nhìn thấy Version A. Đó **không phải bằng chứng image chưa cập nhật**; đơn giản là mount đang che thư mục của image.

Để xác minh, dùng một container mới **không mount** cùng đường dẫn và đọc file ở image, rồi đối chiếu với container thực tế. Với dữ liệu bền vững, không xóa volume chỉ để nhìn thấy file mới; cần kế hoạch cập nhật dữ liệu hoặc migration riêng.

### 5.4. Vòng đời và tên volume

Named volume thuộc Docker Engine, thường có tên mặc định theo mẫu `<project>_<volume-key>`. Ví dụ project `mount-shadow-lab` với khóa `seeded_content` có thể tạo `mount-shadow-lab_seeded_content`.

- `docker compose down` thông thường **giữ named volume**.
- `docker compose down -v` có thể **xóa named volumes** được khai báo trong model, làm mất dữ liệu.
- `docker compose up` cùng project có thể gắn lại volume cũ, kể cả sau khi image đổi.
- Đổi project name hoặc volume key có thể làm Compose tìm một volume vật lý **khác**, rồi khởi tạo dữ liệu mới nếu volume đó rỗng.

Không nhầm “dữ liệu bị che” với “dữ liệu đã mất” và không dùng `down -v` như cách chữa lỗi mount.

## 6. Tmpfs: thư mục tạm có thể che hoàn toàn dữ liệu image

Tmpfs là filesystem tạm trong bộ nhớ do kernel Linux quản lý. Nó phù hợp cache ngắn hạn, file trung gian hoặc những dữ liệu không muốn giữ sau vòng đời container.

### 6.1. Ví dụ service tmpfs

```yaml
services:
  worker:
    image: alpine:3.21
    volumes:
      - type: tmpfs
        target: /tmp/work
        tmpfs:
          size: 16777216
    command: ["sleep", "3600"]
```

Ví dụ đặt tmpfs tại `/tmp/work` với giới hạn kích thước được khai báo **16 MiB**. Với tmpfs, không có `source` host hay tên Docker volume. Trên Linux, tmpfs được mount vào đường dẫn đích trong container; nếu image đã có file ở đích, file đó **bị che** trong lúc mount đang hoạt động.

Bạn cũng có thể khai báo đơn giản:

```yaml
services:
  worker:
    image: alpine:3.21
    tmpfs:
      - /tmp/work
    command: ["sleep", "3600"]
```

Không phải mọi tùy chọn tmpfs đều có mức hỗ trợ giống nhau trên mọi platform/version. Bài lab bên dưới dùng Linux containers với Docker Engine hỗ trợ tmpfs.

### 6.2. Không tự sao chép nội dung image

Khác với named volume mới, rỗng, tmpfs **không có cơ chế copy-up mặc định**. Nếu một image chứa `/opt/app/default.json` mà bạn gắn tmpfs đè lên **`/opt/app`**, ứng dụng sẽ không thấy file này qua đường dẫn đó.

Do đó, tmpfs nên được đặt vào các thư mục được thiết kế dành riêng cho dữ liệu **tạm thời**, ví dụ `/tmp/app-cache` hoặc `/run/app`, thay vì phủ toàn bộ thư mục chứa chương trình/config.

### 6.3. Giới hạn về vòng đời, memory và bảo mật

- Dữ liệu ghi vào tmpfs không bền vững: khi container dừng và mount bị tháo, dữ liệu đó không còn cho lần chạy tiếp theo.
- Tmpfs chỉ hỗ trợ phù hợp trên nền tảng Linux containers/Engine có chức năng này; không áp dụng nguyên xi cho Windows containers.
- Tmpfs tính vào mức sử dụng bộ nhớ của container; khai báo `size` lớn không cấp thêm RAM vượt giới hạn container. Ghi quá nhiều có thể gây lỗi hết bộ nhớ.
- Trên hệ thống có swap, kernel **có thể** đưa trang tmpfs ra swap. Vì vậy không thể khẳng định tmpfs tuyệt đối không bao giờ đi tới đĩa.
- Tmpfs không thay thế cơ chế quản lý **Docker Compose secrets**, phân quyền file hoặc secret manager.
- Quyền ghi vào tmpfs còn phụ thuộc UID/GID, mode và nền tảng; non-root service có thể gặp `Permission denied` dù mount tồn tại.

Bài này tập trung vào **che khuất nội dung image**; phần quan trọng là hiểu tmpfs không phải “bản sao file image trong RAM”.

## 7. Bài lab tự chứa: cùng image Nginx, năm kiểu nhìn vào cùng thư mục

Ta sử dụng **cùng một image Nginx** để so sánh:

1. Không mount: thấy file index mặc định của image.
2. Bind mount thư mục host rỗng: file image bị che.
3. Named volume rỗng với cơ chế mặc định: được seed bằng bản sao file image.
4. Named volume rỗng với `nocopy: true`: file image bị che.
5. Tmpfs mount: file image bị che và dữ liệu mới chỉ tồn tại tạm thời.

Các service trong lab **không publish cổng ra host**, vì mục tiêu là quan sát nội dung filesystem thay vì vận hành web server lâu dài. Ta dùng `docker compose run --rm` để chạy lệnh một lần, không cần mở terminal tương tác.

### 7.1. Chuẩn bị thư mục host và file Compose

Cấu trúc:

```text
mount-shadow-lab/
├── compose.yaml
└── host-site/              # Ban đầu để trống
```

Tạo thư mục `host-site` trống **trước khi chạy**. Trên Bash:

```bash
mkdir -p host-site
```

Trên PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path host-site
```

Nếu đã thực hành trước đó, hãy kiểm tra `host-site` có file `index.html` hay không, và xem project đã có named volumes cũ chưa. Bài lab giả định **`host-site` rỗng và hai named volumes chưa từng có dữ liệu**, hoặc bạn sử dụng một project name mới được kiểm soát. Không xóa volume khác chỉ để làm sạch kết quả.

Nội dung `compose.yaml`:

```yaml
name: mount-shadow-lab

services:
  image_baseline:
    image: nginx:stable-alpine

  bind_shadow:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./host-site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false

  volume_seed:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: seeded_content
        target: /usr/share/nginx/html

  volume_nocopy:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: blank_content
        target: /usr/share/nginx/html
        volume:
          nocopy: true

  tmpfs_shadow:
    image: nginx:stable-alpine
    volumes:
      - type: tmpfs
        target: /usr/share/nginx/html
        tmpfs:
          size: 16777216

volumes:
  seeded_content: {}
  blank_content: {}
```

**Lưu ý phiên bản:** các tùy chọn long syntax `bind.create_host_path`, `volume.nocopy` và `tmpfs.size` thuộc Compose Specification; kiểm tra phiên bản Docker Compose và `docker compose config --quiet` trước khi chạy. Trên hệ thống không hỗ trợ tmpfs, chỉ thực hiện các service còn lại và ghi nhận giới hạn môi trường.

### 7.2. Preflight không phá dữ liệu

Từ đúng thư mục `mount-shadow-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker volume ls --filter label=com.docker.compose.project=mount-shadow-lab
```

Hãy xác minh **đúng Docker Engine** và **đúng project**. Tên volume dự kiến khi lần đầu khởi tạo:

```text
mount-shadow-lab_seeded_content
mount-shadow-lab_blank_content
```

Nếu hai volume trên đã có dữ liệu từ một lần thực hành trước, kết quả **copy-up và empty** có thể khác. Có thể chọn project name lab riêng, chẳng hạn `docker compose -p mount-shadow-lab2 ...`, với điều kiện sử dụng nhất quán `-p` cho mọi lệnh sau. Không gọi `down -v` trên một project lạ.

### 7.3. Quan sát image gốc khi không mount

Chạy lệnh một lần trong container chỉ có image, **không mount đè thư mục HTML**:

```bash
docker compose run --rm image_baseline sh -c 'test -f /usr/share/nginx/html/index.html && echo IMAGE_HAS_INDEX'
```

Kết quả dự kiến:

```text
IMAGE_HAS_INDEX
```

Đây là **đường cơ sở** để đối chiếu. Image Nginx có sẵn file index tại `/usr/share/nginx/html/index.html`. Nếu bước này thất bại, cần kiểm tra tag image và nội dung image đang dùng trước khi suy luận về mount.

### 7.4. Bind mount: thư mục host rỗng che index trong image

```bash
docker compose run --rm bind_shadow sh -c 'if test -f /usr/share/nginx/html/index.html; then echo FOUND; else echo HIDDEN_BY_BIND; fi'
```

Nếu `host-site` rỗng, kết quả dự kiến:

```text
HIDDEN_BY_BIND
```

**Không có file index trong thư mục mount không chứng minh image thiếu index.** Bước `7.3` vừa chứng minh image chứa file; bước này cho thấy bind mount che file ở đường dẫn runtime.

Bây giờ tạo `host-site/index.html` trên host. Ví dụ Bash:

```bash
printf '%s\n' 'HOST_FILE_WINS' > host-site/index.html
```

Hoặc PowerShell:

```powershell
Set-Content -Path host-site/index.html -Value HOST_FILE_WINS -Encoding UTF8
```

Chạy lại:

```bash
docker compose run --rm bind_shadow sh -c 'head -n 1 /usr/share/nginx/html/index.html'
```

Kết quả dự kiến:

```text
HOST_FILE_WINS
```

Đây là **file của host** tại mount source, không phải file index của image. Khi tạo container baseline một lần nữa, nó vẫn thấy file image, vì các tệp trong image không bị xóa do bind mount:

```bash
docker compose run --rm image_baseline sh -c 'test -f /usr/share/nginx/html/index.html && echo IMAGE_STILL_INTACT'
```

### 7.5. Named volume mặc định: copy-up vào volume rỗng

Với `seeded_content` **mới/rỗng**:

```bash
docker compose run --rm volume_seed sh -c 'test -f /usr/share/nginx/html/index.html && echo COPIED_TO_VOLUME'
```

Kết quả dự kiến:

```text
COPIED_TO_VOLUME
```

Đây là **bản sao được seed vào volume**, không phải việc bind mount “trộn” nội dung image.

Để chứng minh volume có vòng đời riêng, ghi một dòng marker vào volume:

```bash
docker compose run --rm volume_seed sh -c 'printf "%s\n" "VOLUME_PERSISTED" > /usr/share/nginx/html/index.html'
docker compose run --rm volume_seed sh -c 'head -n 1 /usr/share/nginx/html/index.html'
```

Kết quả lần đọc thứ hai:

```text
VOLUME_PERSISTED
```

Hai container one-off đã được tự xóa nhờ `--rm`, nhưng named volume vẫn giữ tệp. Chạy container `image_baseline` không có mount vẫn đọc được nội dung mặc định của image; không có thay đổi nào được ghi vào image.

### 7.6. Named volume nocopy: file image bị che từ đầu

Với `blank_content` **mới/rỗng**:

```bash
docker compose run --rm volume_nocopy sh -c 'if test -f /usr/share/nginx/html/index.html; then echo FOUND; else echo HIDDEN_BY_NOCOPY; fi'
```

Kết quả dự kiến:

```text
HIDDEN_BY_NOCOPY
```

`volume.nocopy: true` đã ngăn Docker sao chép file index từ image vào volume. Volume vẫn là named volume, vẫn có thể chứa dữ liệu được ứng dụng ghi vào sau đó và vẫn tồn tại qua nhiều container.

Nếu lệnh in `FOUND`, có thể volume `blank_content` **đã có dữ liệu từ trước** hoặc lab đang chạy trên project/Engine khác dự kiến; không vội kết luận `nocopy` bị Docker bỏ qua.

### 7.7. Tmpfs: trống khi mount, mất dữ liệu sau khi dừng

```bash
docker compose run --rm tmpfs_shadow sh -c 'if test -f /usr/share/nginx/html/index.html; then echo FOUND; else echo HIDDEN_BY_TMPFS; fi'
```

Kết quả dự kiến:

```text
HIDDEN_BY_TMPFS
```

Thử tạo và đọc file **trong cùng lần chạy**:

```bash
docker compose run --rm tmpfs_shadow sh -c 'printf "%s\n" "TEMP_ONLY" > /usr/share/nginx/html/session.txt; cat /usr/share/nginx/html/session.txt'
```

Dự kiến:

```text
TEMP_ONLY
```

Khởi tạo **một container mới** rồi kiểm tra:

```bash
docker compose run --rm tmpfs_shadow sh -c 'if test -e /usr/share/nginx/html/session.txt; then echo FOUND; else echo GONE_AFTER_CONTAINER; fi'
```

Dự kiến:

```text
GONE_AFTER_CONTAINER
```

Điều này khác named volume ở `7.5`: file của tmpfs thuộc vòng đời mount/container, không phải dữ liệu bền vững để chạy lại lần sau.

### 7.8. Kiểm tra Mounts metadata thay vì đoán

Muốn nhìn metadata của một container **đang chạy**, có thể tạo service bind ở chế độ nền (không mở host port trong lab):

```bash
docker compose up -d bind_shadow
docker compose ps
```

Trên Bash/Zsh, kiểm tra kiểu mount, nguồn và đích:

```bash
docker inspect "$(docker compose ps -q bind_shadow)" \
  --format '{{range .Mounts}}{{println .Type .Source .Destination .RW}}{{end}}'
```

Đầu ra minh họa có dạng:

```text
bind /absolute/path/to/host-site /usr/share/nginx/html false
```

Đường dẫn source thực tế khác nhau theo host/Docker Desktop. Với named volume, `Type` sẽ là `volume` và `Source` là vị trí do Docker quản lý. Với tmpfs, `Type` là `tmpfs`, không có thư mục source host như bind.

Một số công cụ Docker CLI khác cũng dùng định dạng `docker inspect --format`; cần thay ID tương ứng. Với container one-off chạy `--rm` đã thoát, metadata container không còn để inspect; vì vậy ta tạo một container đang chạy để xem.

Cuối bước, dừng bằng:

```bash
docker compose down
```

Lệnh này không xóa named volumes theo mặc định. Nếu muốn xóa **chính** hai named volume của lab sau khi đã xác minh project/Engine và không cần dữ liệu demo nữa, có thể thực hiện `docker compose down -v` một cách có chủ đích. Đừng áp dụng `down -v` cho database hoặc dữ liệu quan trọng.

## 8. Chẩn đoán lỗi thực tế do mount che nội dung image

### 8.1. Node.js: mount cả project che node_modules đã cài trong image

Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
```

Compose trong dev:

```yaml
services:
  api:
    build: .
    working_dir: /app
    volumes:
      - .:/app
```

Giả sử `npm ci` trong image đã tạo `/app/node_modules`. Khi bind mount cả thư mục host `. ` lên `/app`, toàn bộ nội dung `/app` từ image **bị che**. Nếu thư mục host không có `node_modules`, Node.js có thể báo không tìm được package.

Đây **không nhất thiết là lỗi của npm ci**. Build vẫn có thể thành công và image vẫn có dependencies; vấn đề nằm ở **mount runtime**.

Các phương án:

- Chỉ mount thư mục cần sửa, ví dụ `./src:/app/src`; giữ `/app/node_modules` do image cung cấp.
- Nếu cần mount toàn bộ source, thiết kế riêng volume cho `/app/node_modules`, hiểu rõ copy-up, quyền sở hữu và vòng đời dữ liệu của nó.
- Trong môi trường chạy image đã đóng gói hoàn chỉnh (CI/deploy), cân nhắc **không bind mount cả `/app`**, để container chạy chính xác nội dung image đã được kiểm thử.
- Đảm bảo `.dockerignore` loại trừ các thư mục build/dependency không nên gửi vào build context; đây là bước quản lý build, không thay thế việc kiểm tra mount.

Ví dụ mount hẹp:

```yaml
services:
  api:
    build: .
    working_dir: /app
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false
```

Mẫu này giả định ứng dụng thực sự đọc mã nguồn ở `/app/src` và có cơ chế phát hiện thay đổi phù hợp. Một số ứng dụng cần ghi vào source/build output; khi đó phải thiết kế thư mục ghi riêng. Không áp dụng mù quáng cho mọi framework.

### 8.2. Nginx: thư mục web của image bị thay bằng source host rỗng

Image có `/usr/share/nginx/html/index.html`, nhưng Compose:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./public:/usr/share/nginx/html:ro
```

Nếu `./public` rỗng, Nginx có thể trả 403/404 thay vì trang mặc định. Để xác minh, so sánh:

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=50 web
```

Rồi đọc mount metadata của container (như `7.8`) và mở một container không mount cùng đường dẫn. Đừng xóa/pull lại image ngay khi chưa kiểm tra source bind.

### 8.3. File cấu hình và entrypoint script bị che

Giả sử image có:

```text
/app/bin/server
/app/config/default.yaml
/app/scripts/healthcheck.sh
```

Bind mount `./workspace:/app` có thể làm cả ba tệp không còn được nhìn thấy. Hệ quả:

- `command` hoặc `entrypoint` gọi `/app/bin/server` báo `not found`.
- Ứng dụng không tìm được default config.
- `healthcheck` gọi `/app/scripts/healthcheck.sh` thất bại, khiến service `unhealthy`.
- `depends_on: condition: service_healthy` làm service phụ thuộc không khởi động đúng kỳ vọng.

Cần xác định **đường dẫn thật sự của binary, config và healthcheck trong image** rồi so sánh với `target` của mount. Không nên tăng `retries` healthcheck hoặc bỏ `depends_on` để che một lỗi filesystem.

### 8.4. Mount vào /run hoặc /run/secrets có thể che secret/config runtime

Một service có thể sử dụng `/run/secrets/db_password` do cơ chế Compose secrets cấp khi container chạy. Nếu người vận hành thêm tmpfs hoặc bind mount quá rộng vào `/run` hay `/run/secrets`, có thể che các đường dẫn và file mà runtime cần mount/cung cấp, tùy thứ tự và cơ chế mount. Hệ quả có thể là startup lỗi, không đọc được secret hoặc không tạo được file.

Quy tắc an toàn: đặt tmpfs của ứng dụng trong một thư mục **riêng biệt**, chẳng hạn `/run/myapp/cache`, và không phủ lên những đường dẫn runtime dùng cho secrets/configs nếu chưa hiểu chính xác mount layout. Đừng dùng tmpfs như cơ chế quản lý secret thay cho `secrets` và quyền truy cập.

### 8.5. Database: thay đổi mount không tương đương di chuyển dữ liệu

Ví dụ một database dùng named volume:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Nếu sau đó đổi sang một bind mount rỗng ở cùng đích:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - ./empty-db-dir:/var/lib/postgresql/data
```

container database có thể thấy **một data directory mới/rỗng** và thực hiện khởi tạo lại, trong khi `db_data` cũ vẫn còn. **Đổi mount không tự chuyển file database**. Việc xóa named volume cũ ngay sau đó có thể phá hủy khả năng khôi phục dữ liệu.

Đối với PostgreSQL/MySQL, không dùng `cp -a` trên thư mục dữ liệu đang được DB ghi như một backup nhất quán. Cần backup/restore hoặc migration được DB hỗ trợ, đồng thời dừng ghi nếu quy trình yêu cầu. Không để hai database độc lập ghi cùng data directory.

## 9. Cách kiểm tra sự cố theo tầng

### 9.1. Quy trình từng bước

```mermaid
flowchart TD
    A["File có trong Dockerfile/image<br/>nhưng runtime không thấy"]
    B["Xác nhận đúng image/tag/digest<br/>và Docker Engine/context"]
    C["docker compose config:<br/>đọc services.*.volumes và tmpfs"]
    D["docker inspect container:<br/>Mounts Type, Source, Destination"]
    E{"Có mount phủ lên file<br/>hoặc thư mục cha không?"}
    F["So sánh bằng container mới<br/>cùng image nhưng không mount"]
    G["Kiểm tra nguồn mount:<br/>host path/volume/tmpfs"]
    H["Sửa mount, source, target,<br/>hoặc khởi tạo dữ liệu đúng cách"]
    I["Recreate container<br/>và kiểm tra lại app/healthcheck"]
    A --> B --> C --> D --> E
    E -->|"Có"| F --> G --> H --> I
    E -->|"Không"| F --> H --> I
```

**Điểm phân biệt:** lệnh `docker compose config --quiet` có thể xác nhận YAML hợp lệ nhưng **không phát hiện tệp quan trọng bị che**. Đây là lỗi về nội dung filesystem ở runtime, cần so sánh mount layout và hình ảnh gốc.

### 9.2. Lệnh chỉ đọc hữu ích

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 app
```

Nếu service đang chạy, xem mount:

```bash
docker compose ps -q app
```

Sau đó:

```bash
docker inspect <container-id> --format '{{json .Mounts}}'
```

`<container-id>` trong lệnh trên là placeholder, thay bằng ID thật. Trong metadata, quan sát:

- `Type`: `bind`, `volume` hay `tmpfs`.
- `Source`: nguồn mount; với bind là đường dẫn host, với volume là vị trí do Engine quản lý.
- `Destination`: điểm mount trong container.
- `RW`: cờ cho phép ghi; `false` vẫn **không làm nội dung image hiện lại**.

Muốn so sánh file image, tạo container mới dùng **chính xác image tham chiếu** nhưng không mount lên điểm tương ứng. Đừng dựa vào `docker image ls` một mình để kết luận nội dung image: dùng lệnh đọc file trong container baseline hoặc kiểm tra các lớp build ở môi trường an toàn.

### 9.3. Cách sửa theo triệu chứng

| Triệu chứng | Khả năng cao | Hành động phù hợp |
|---|---|---|
| Cả thư mục `/app` từ image biến mất | Bind mount `.:/app` phủ toàn bộ | Mount hẹp hơn hoặc bố trí dữ liệu phụ thuộc bên ngoài vùng bị che. |
| Source code trên host không xuất hiện đúng | Sai bind `source` hoặc context/host khác | Kiểm tra đường dẫn đã resolve và Docker Engine đích. |
| Thư mục host rỗng được tạo bất ngờ | Cú pháp ngắn tự tạo bind source thiếu | Dùng long syntax `create_host_path: false` và sửa path. |
| Named volume mới đã có file image | Copy-up mặc định | Đây là hành vi bình thường; kiểm tra nguồn volume và dữ liệu đã seed. |
| Named volume `nocopy` rỗng | Không sao chép image files | Bỏ `nocopy` nếu cần seeding, hoặc khởi tạo file bằng bước riêng; cân nhắc volume đã tồn tại. |
| Image được nâng phiên bản nhưng web vẫn thấy file cũ | Named volume giữ nội dung phiên bản cũ | Lên kế hoạch cập nhật/migrate nội dung volume, không giả định rebuild sẽ ghi đè. |
| File trong tmpfs mất sau restart | Tmpfs không bền vững | Chỉ lưu dữ liệu tạm; dùng named volume/bind nếu cần persistence. |
| `Permission denied` dù file hiện diện | UID/GID, mode hoặc read_only không phù hợp | Kiểm tra quyền và mount mode; không xóa volume hoặc chạy `chmod 777` vô tội vạ. |
| File config bị mất khi mount một thư mục lớn | Mount che file của image | Thu hẹp target hoặc mount một file config cụ thể. |
| Container `unhealthy` sau khi thêm volume | Healthcheck binary/config bị che | Kiểm tra đường dẫn của healthcheck, không chỉ tăng thời gian retry. |
| DB rỗng sau khi đổi đường dẫn dữ liệu | Mount sang source/volume mới | Kiểm tra volume cũ và backup trước khi khởi tạo lại hay cleanup. |

## 10. Đề xuất thiết kế mount an toàn theo nhu cầu

| Nhu cầu | Lựa chọn phù hợp | Vì sao |
|---|---|---|
| Dùng ứng dụng đúng nội dung đã build/test | **Không mount đè** thư mục chứa mã chương trình | Tránh làm thay đổi file so với image phát hành. |
| Hot reload source trong development | Bind mount **thư mục source nhỏ nhất cần thiết** | Giữ nguyên dependencies/artifacts cài trong image. |
| Thay một file config trên host | Bind **tệp cụ thể** vào đường dẫn file tương ứng, `read_only` | Không che toàn bộ thư mục config/scripts. |
| Dữ liệu database hoặc uploads cần giữ | Named volume, đường dẫn mount ổn định | Không phụ thuộc writable layer của container. |
| Seed dữ liệu mặc định từ image một lần | Named volume mới, cho phép copy-up | Có dữ liệu ban đầu từ image rồi quản lý độc lập. |
| Volume rỗng để app tự tạo nội dung | Named volume với `nocopy: true` | Không copy dữ liệu mẫu từ image. |
| Cache/file tạm không cần giữ | Tmpfs ở thư mục **dành riêng cho dữ liệu tạm** | Không che mã chương trình; tự mất sau vòng đời container. |
| Secret nhạy cảm | Compose `secrets`/secret manager, giới hạn quyền | Không nhét secret vào Dockerfile hoặc dùng tmpfs thay cơ chế quản trị secret. |

### Một thiết kế phát triển tránh che dependencies

Giả sử image ứng dụng Node.js đã chứa thư mục `/app/node_modules` sau `npm ci`. Nếu code ứng dụng nằm trong `/app/src`, có thể:

```yaml
services:
  api:
    build: .
    working_dir: /app
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        bind:
          create_host_path: false
      - type: volume
        source: runtime_data
        target: /var/lib/api
      - type: tmpfs
        target: /tmp/api-cache
        tmpfs:
          size: 16777216

volumes:
  runtime_data: {}
```

Ba đường dẫn có vai trò khác nhau:

- `/app/src`: source cần hot reload được thay bởi host.
- `/app/node_modules`: **không bị mount đè**, nên tiếp tục dùng package trong image.
- `/var/lib/api`: dữ liệu bền vững trong named volume.
- `/tmp/api-cache`: dữ liệu tạm trong tmpfs.

Cấu hình là **mẫu thiết kế**, yêu cầu Dockerfile/ứng dụng Node.js thật và quyền thư mục tương ứng. `working_dir`, `user` và `command` của ứng dụng vẫn phải phù hợp. Mô hình trên không tự triển khai hot reload; ứng dụng hoặc công cụ dev cần hỗ trợ theo dõi file.

## 11. An toàn dữ liệu và giới hạn của kết luận

### 11.1. Mount che dữ liệu không có nghĩa dữ liệu đã biến mất

Một file bị che bởi mount có thể vẫn nằm trong image. Một file bị che bởi **một volume khác** có thể vẫn nằm trong volume cũ. Nhưng nếu bạn **xóa volume vật lý** hoặc ghi đè dữ liệu trong bind source, dữ liệu có thể mất thật.

Hãy tách hai câu hỏi:

1. File có còn tồn tại trong **image/volume/source cũ** không?
2. Container hiện đang **nhìn vào filesystem nào** tại đường dẫn ứng dụng sử dụng?

Chỉ khi biết cả hai mới quyết định sửa mapping, copy file hay khôi phục từ backup.

### 11.2. Recreate container an toàn hơn cố gỡ mount tại runtime

Khi cần bỏ mount:

1. Chỉnh `compose.yaml` để loại bỏ hoặc thu hẹp mapping sai.
2. Chạy `docker compose config --quiet` để xác nhận cấu hình.
3. Áp dụng bằng `docker compose up -d`; nếu cần bắt buộc tạo lại để chắc chắn mount layout mới được dùng, cân nhắc `--force-recreate` sau khi đánh giá dữ liệu.
4. Kiểm tra mount và file thực tế trong container mới.

Với dữ liệu chỉ nằm ở **writable layer** của container cũ, recreate có thể làm mất dữ liệu đó. Trước khi recreate workload quan trọng, xác minh dữ liệu cần giữ đã nằm ở named volume/bind mount hoặc đã được sao lưu.

### 11.3. Không sử dụng down -v để “phục hồi” file trong image

Lệnh:

```bash
docker compose down -v
```

có thể xóa named volumes của project cùng dữ liệu trong chúng. Dù sau khi tạo volume mới file image có thể được copy-up lại, dữ liệu ứng dụng đã tích lũy trong volume cũ có thể **không thể phục hồi** nếu không có backup.

Đây là giải pháp sai đối với lỗi bind mount che source. Hãy kiểm tra `source`, `target` và cách ứng dụng được cấu hình trước.

### 11.4. Bảo mật nguồn bind mount

Bind mount mặc định có thể cho tiến trình container ghi vào filesystem host. Khi mount thư mục mã nguồn hoặc config, cân nhắc `read_only: true` nếu ứng dụng không cần sửa chúng. Không mount các thư mục host nhạy cảm như `/etc`, `/home` hoặc thư mục chứa credential vào container không tin cậy.

Bảo mật của Docker Engine, user namespace, quyền file và secret manager là các lớp riêng. Mount read-only giúp hạn chế ghi nhưng **không ngăn container đọc mọi file** có thể truy cập trong mount đó.

## 12. Bài tập tự kiểm tra

### Câu 1 — File Nginx trong image bị che?

Image có `/usr/share/nginx/html/index.html`. Compose:

```yaml
services:
  web:
    image: nginx:stable-alpine
    volumes:
      - ./empty-site:/usr/share/nginx/html
```

`./empty-site` rỗng. Container có nhìn thấy file index của image qua đường dẫn này không? File image có bị xóa không?

**Đáp án:** Container thường **không thấy** file index tại đường dẫn mount vì bind source rỗng che thư mục. File image **không bị xóa**; tạo container không mount để quan sát nội dung gốc.

### Câu 2 — Vì sao named volume mới không trống?

Image có `/opt/app/default.json`. Service mount một **named volume mới, rỗng** lên `/opt/app` mà không đặt `nocopy`. Tại sao container vẫn có thể nhìn thấy `default.json`?

**Đáp án:** Docker thường **copy-up** dữ liệu có sẵn ở điểm mount của image vào volume rỗng. Sau đó, file được đọc từ volume, không phải việc mount đang trộn hai filesystem. Volume có dữ liệu từ trước sẽ che file image.

### Câu 3 — Tác dụng của nocopy?

Khai báo:

```yaml
volumes:
  - type: volume
    source: cache_data
    target: /opt/app
    volume:
      nocopy: true
```

Với volume `cache_data` mới/rỗng, ứng dụng có được file mặc định của image tại `/opt/app` không?

**Đáp án:** Không. `nocopy: true` ngăn sao chép file image, nên ứng dụng nhìn thấy volume rỗng tại đích. Volume vẫn bền vững nếu ứng dụng ghi dữ liệu vào.

### Câu 4 — Tmpfs mất file?

Bạn chạy một container với tmpfs ở `/tmp/work`, tạo `/tmp/work/output.json`, rồi dừng container. Lần chạy tiếp theo có thấy file cũ không?

**Đáp án:** Không nên kỳ vọng thấy. Tmpfs là filesystem tạm và dữ liệu không bền vững sau khi mount bị tháo/container dừng.

### Câu 5 — Giải quyết module bị mất trong Node.js?

Dockerfile chạy `npm ci` trong `/app`. Compose dùng `.:/app`; host không có `node_modules`. Ứng dụng báo `Cannot find module`. Hãy nêu một phương án sửa **không phải xóa image**.

**Đáp án:** Thu hẹp bind mount sang thư mục source cần sửa (ví dụ `./src:/app/src`), giữ `/app/node_modules` từ image. Hoặc thiết kế mount riêng cho dependencies với quy trình build/init phù hợp.

### Câu 6 — read_only có làm lộ file image?

Nếu đổi `./site:/usr/share/nginx/html` thành `./site:/usr/share/nginx/html:ro`, các file HTML của image có xuất hiện trở lại không?

**Đáp án:** Không. `:ro` chỉ thay quyền ghi của mount; nó không thay cơ chế che nội dung image.

### Câu 7 — Mẫu lệnh nào hỗ trợ xác minh?

Bạn biết image chứa file, nhưng runtime không thấy. Lệnh nào nên ưu tiên: `docker compose down -v` hay kiểm tra `docker inspect <container-id> --format '{{json .Mounts}}'` và chạy một container baseline?

**Đáp án:** Kiểm tra mount metadata và so sánh container baseline. `down -v` có thể xóa dữ liệu mà không giải quyết nguyên nhân.

### Câu 8 — File config bị che trong một thư mục lớn

Image chứa `/app/config/default.yaml` và `/app/bin/server`. Compose mount `./config:/app` chỉ để thay config. Tại sao `/app/bin/server` có thể biến mất?

**Đáp án:** Bind mount lên **cả `/app`**, nên mọi file trong thư mục image dưới `/app` bị che. Hãy mount `./config` vào `/app/config` hoặc mount đúng file cần thay, sau khi xác minh cấu trúc ứng dụng.

---

## 13. Tài liệu tham khảo

- [Docker Docs — Bind mounts và hiện tượng obscured files](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Docs — Volumes: mounting over existing data và copy-up](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Tmpfs mounts và dữ liệu tạm](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Docs — Compose container specification: volumes long syntax](https://docs.docker.com/reference/compose-file/container-spec/#volumes)
- [Docker Docs — Compose top-level volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Docker storage overview](https://docs.docker.com/engine/storage/)

**Ghi nhớ:** **mount không xóa file image, nhưng có thể che file image ở đường dẫn runtime**. Bind mount cho thấy nội dung host; tmpfs cho thấy filesystem tạm; named volume cho thấy nội dung volume và có ngoại lệ **copy-up khi volume rỗng** nếu không bật `nocopy`. Khi thấy “file mất”, hãy kiểm tra image baseline, mount `Type/Source/Destination` và nguồn dữ liệu trước khi sửa Compose. Thu hẹp mount, đặt đúng đường dẫn và bảo vệ named volume giúp stack Docker Compose có thể tái tạo mà không làm mất dữ liệu quan trọng.
