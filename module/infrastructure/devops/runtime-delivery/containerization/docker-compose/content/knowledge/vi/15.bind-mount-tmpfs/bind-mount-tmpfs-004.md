# Phân biệt gắn một tệp với gắn cả thư mục

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

- Phân biệt **bind mount một tệp** và **bind mount một thư mục** theo hai tiêu chí: kiểu đối tượng ở nguồn (host) và kiểu đối tượng tại đích (container).
- Viết được Docker Compose YAML để thay **một file cấu hình** hoặc cung cấp **cả thư mục mã nguồn/static content** cho container.
- Giải thích cơ chế **che khuất nội dung có sẵn trong image** khi gắn bind mount vào một đường dẫn.
- Nhận diện lỗi do source không tồn tại, Docker tạo nhầm thư mục, lệch kiểu **file ↔ directory**, đường dẫn tương đối sai và quyền truy cập.
- Dùng cú pháp dài với `type: bind`, `read_only: true` và `bind.create_host_path: false` để giảm lỗi và kiểm soát cách mount.
- Xác minh bằng `docker compose config`, `docker compose ps`, `docker inspect`, `docker compose exec` và thử HTTP.
- Biết khi nào dùng bind mount, khi nào nên dùng **named volume**, **Compose configs/secrets** hoặc **tmpfs** cho dữ liệu tạm, thay vì dùng một kiểu mount cho mọi mục đích.

Bài thuộc chương **Bind mount và tmpfs**, trong module **DEVOPS_DOCKER_COMPOSE**. Module giúp bạn khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển/kiểm thử tích hợp có thể tái tạo; quản lý phụ thuộc, secrets, dữ liệu bền vững và sự cố. Ở đó, bind mount thường dùng để đưa file cấu hình hoặc mã nguồn từ máy phát triển vào container, nhưng cần nắm chính xác **mount một file** khác gì **mount một thư mục**.

## 1. Bind mount là gì?

**Bind mount** làm cho một đường dẫn đã có trên filesystem của **máy chạy Docker daemon** xuất hiện tại một đường dẫn trong container. Nguồn (*source*) có thể là một tệp hoặc một thư mục. Đích (*target*) là đường dẫn tương ứng trong filesystem của container.

Ví dụ trong Compose:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
```

Ở đây:

- `./config/default.conf` là **source**: một **file** trên host.
- `/etc/nginx/conf.d/default.conf` là **target**: vị trí file cấu hình Nginx ở container.
- `:ro` là tùy chọn **read-only**: tiến trình trong container không thể dùng mount này để ghi vào file host.
- Đây là **bind mount** vì source bắt đầu bằng đường dẫn host `./`, không phải tên named volume.

**Không được nhầm mount với copy file.** Bind mount không tạo một bản sao độc lập của source vào image. Container nhìn thấy đối tượng filesystem được gắn; những thay đổi phù hợp ở host có thể được nhìn thấy trong container, nhưng ứng dụng có tự đọc lại nội dung hay không là chuyện khác.

### 1.1. Hai hình minh họa

**Mount một tệp:**

```text
HOST                                    CONTAINER nginx
project/
└── config/
    └── default.conf  ────────────────> /etc/nginx/conf.d/default.conf
                                         ^
                                         Chỉ file này bị che/thay bởi mount
```

**Mount cả thư mục:**

```text
HOST                                    CONTAINER nginx
project/
└── site/  ───────────────────────────> /usr/share/nginx/html/
    ├── index.html                      ├── index.html
    └── assets/                         └── assets/
        └── app.css                         └── app.css

Toàn bộ cây thư mục bên dưới target được nhìn qua bind mount.
```

Trong trường hợp mount thư mục, nội dung vốn có tại target trong image sẽ bị che trong lúc mount hoạt động. Nó **không được trộn** với những file trong source host.

## 2. So sánh trực tiếp: file-to-file và directory-to-directory

| Tiêu chí | Bind mount **một file** | Bind mount **cả thư mục** |
| --- | --- | --- |
| Source trên host | Đường dẫn tới **file** đã tồn tại. | Đường dẫn tới **directory** đã tồn tại. |
| Target trong container | Một đường dẫn **file**, thường là file cấu hình. | Một đường dẫn **directory**, thường là thư mục nội dung hoặc mã nguồn. |
| Cú pháp ngắn | `./nginx.conf:/etc/nginx/nginx.conf:ro` | `./site:/usr/share/nginx/html:ro` |
| Phạm vi dữ liệu được gắn | Một file duy nhất. | Nội dung của cả cây thư mục tại source. |
| Nội dung image bị che | File ở đúng vị trí target. | Mọi file/thư mục vốn hiển thị bên dưới target. |
| Trường hợp sử dụng | Cấu hình Nginx, cấu hình ứng dụng, một file chứng chỉ công khai. | Source code dev, static site, fixtures test, thư mục chia sẻ với host. |
| Độ ổn định đường dẫn | Dễ lỗi nếu host file chưa được tạo hoặc bị đổi tên/đổi kiểu. | Dễ che nhầm các file image nếu mount quá rộng. |
| Dữ liệu phát sinh từ container | Không nên ghi nếu `:ro`; source vẫn do host quản lý. | Khi không có `:ro`, ghi ở target có thể ghi vào thư mục host. |
| Khi app cập nhật file | App thường cần reload/restart để nhận cấu hình mới. | File mới/sửa thường có thể xuất hiện qua mount; hot reload phụ thuộc framework. |

**Nguyên tắc ngắn gọn:** tệp gắn vào **vị trí tệp**, thư mục gắn vào **vị trí thư mục**. Đặt file vào đường dẫn directory hoặc ngược lại thường dẫn đến lỗi lúc tạo container, hoặc dẫn tới một layout filesystem khác với ý định.

### 2.1. Cấu trúc YAML của hai trường hợp

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      # File -> file:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro

      # Directory -> directory:
      - ./site:/usr/share/nginx/html:ro
```

Hai mount này có thể cùng tồn tại vì target không chồng nhau. File cấu hình quyết định Nginx phục vụ gì, thư mục site chứa nội dung được phục vụ.

Khi service có nhiều mount, hãy xác định **đường dẫn tương tác** giữa chúng. Mount một thư mục cha rồi lại mount một file con vào bên trong có thể hợp lệ trong một số cấu hình, nhưng khó dự đoán thứ tự/ảnh hưởng với nội dung của mount cha; trong bài học cơ bản, ưu tiên những mount độc lập và rõ ràng.

## 3. Mount một file: thay cấu hình mà không thay cả thư mục

Giả sử image `nginx:alpine` có thư mục `/etc/nginx/conf.d/` chứa nhiều file cấu hình. Bạn chỉ muốn thay `default.conf` bằng cấu hình của project.

Cấu trúc host:

```text
my-app/
├── compose.yaml
└── config/
    └── default.conf
```

Cấu hình:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
```

Với cách này:

- File host `config/default.conf` xuất hiện tại `/etc/nginx/conf.d/default.conf`.
- Các file **khác** trong `/etc/nginx/conf.d/` của image không bị cả thư mục mount che đi.
- Bạn có thể version-control file `default.conf` nếu nó **không chứa secret**.
- Nếu source là file thông thường và ứng dụng cần ghi đè nó, nên xem lại thiết kế: cấu hình triển khai thường được mount **read-only**.

**Lưu ý đặc biệt:** nếu target file vốn đã tồn tại trong image, nội dung file đó bị mount che. Nếu file host bị sửa, Nginx **không tự nhận lại cấu hình** chỉ vì bytes thay đổi; cần kiểm tra và reload/restart tiến trình theo cơ chế của Nginx.

Ví dụ sau khi chỉnh file host:

```bash
docker compose exec web nginx -t
docker compose exec web nginx -s reload
```

`nginx -t` kiểm tra cấu hình Nginx bên trong container; `nginx -s reload` yêu cầu tiến trình Nginx đọc lại cấu hình. Chỉ dùng những lệnh này khi service `web` thật sự chạy Nginx và file mới là cấu hình hợp lệ.

### 3.1. Vì sao mount cả `/etc/nginx` có thể quá rộng?

Cấu hình sau có vẻ tiện nhưng dễ phá cấu trúc image:

```yaml
# KHÔNG khuyến nghị nếu chỉ muốn thay một file default.conf
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config:/etc/nginx:ro
```

Nếu `./config` chỉ chứa `default.conf` thì bạn đã **che toàn bộ `/etc/nginx`** của image, bao gồm file chính `nginx.conf` và nhiều tài nguyên Nginx cần để khởi động. Nginx có thể không tìm thấy cấu hình nền và thoát lỗi.

Ngay cả mount:

```yaml
volumes:
  - ./config:/etc/nginx/conf.d:ro
```

cũng thay thế **cả thư mục `conf.d`**, không chỉ file `default.conf`. Nó phù hợp khi chủ đích của bạn là quản lý **toàn bộ** tập file cấu hình trong `conf.d`, nhưng khác với yêu cầu chỉ thay một file.

### 3.2. Một file host có thể bị editor thay thế thay vì sửa tại chỗ

Trên một số host/filesystem/editor, “lưu file” thực hiện bằng cách ghi một file tạm rồi **rename/replace** file cũ. Với single-file bind mount, container có thể vẫn nhìn thấy đối tượng mount cũ trong một số trường hợp vì mount tham chiếu đối tượng filesystem trước khi nó bị thay thế. Do đó:

- Đừng mặc định mọi cách lưu file trên host được phản ánh tức thì trong container.
- Nếu file host đã đổi nhưng trong container vẫn cũ, so sánh nội dung từ cả hai phía.
- Sau khi kiểm tra đúng đường dẫn, có thể **tạo lại container** để thiết lập mount mới; thao tác `restart` của cùng container không nhất thiết làm mới đối tượng bind đã được gắn.
- Với cấu hình cần hot reload liên tục, cân nhắc bind cả **thư mục chứa file**, nếu làm vậy không che cấu hình quan trọng khác của image.

Đây là một trong những khác biệt thực tế giữa **single-file bind** và **directory bind** mà việc đọc YAML đơn thuần không thể hiện.

## 4. Mount cả thư mục: chia sẻ cây tệp và hiểu cơ chế che khuất

Khi cần đưa toàn bộ mã nguồn hoặc static assets từ host vào container, dùng source là thư mục:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

Nếu host có:

```text
site/
├── index.html
├── about.html
└── assets/
    └── style.css
```

thì container nhìn thấy các đường dẫn:

```text
/usr/share/nginx/html/index.html
/usr/share/nginx/html/about.html
/usr/share/nginx/html/assets/style.css
```

**Điều quan trọng:** file mặc định `index.html` và `50x.html` vốn nằm trong `/usr/share/nginx/html` của image Nginx có thể **bị che** bởi directory bind. Bạn chỉ thấy file của `./site` dưới target đó trong lúc mount còn hiệu lực; Docker không tự hợp nhất nội dung host và image.

### 4.1. Sai lầm: mount thư mục source code đè lên thư mục chứa ứng dụng đã build

Giả sử image production được build với code và dependency đầy đủ ở `/app`. Sau đó Compose dùng:

```yaml
services:
  api:
    image: my-team/api:prod
    volumes:
      - ./src:/app
```

Bạn chỉ muốn cho code trong `./src` vào container, nhưng đã mount **cả thư mục `/app`**. Tệp thực thi, cấu hình, dependency hoặc thư mục build vốn nằm dưới `/app` trong image có thể bị che. Ứng dụng không khởi động dù image tự chạy bình thường.

Hướng sửa:

- Chọn target **hẹp**, đúng nơi ứng dụng hỗ trợ đọc source, ví dụ `./src:/app/src` nếu điều đó phù hợp với image.
- Chỉ dùng bind mount code cho **dev/test** khi mục tiêu là hot reload; production nên ưu tiên image bất biến nếu không có nhu cầu mount source.
- Nếu image yêu cầu thư mục đã build, không mount đè nó bằng một thư mục host chỉ chứa một phần cấu trúc cần thiết.

### 4.2. Directory bind có thể ghi trực tiếp ra host

Nếu không đặt `:ro`, đường dẫn bind mặc định thường có quyền ghi theo khả năng và quyền filesystem:

```yaml
services:
  dev:
    image: alpine:3.20
    command: ["sh", "-c", "echo new-file > /workspace/generated.txt"]
    volumes:
      - ./workspace:/workspace
```

Sau khi container thực thi, file `./workspace/generated.txt` có thể xuất hiện trên host. Kiểu thao tác này hữu ích khi build tài sản hoặc chạy test, nhưng có thể làm:

- File trên host mang ownership/permission khó chỉnh (Linux UID/GID).
- Ghi đè file của người phát triển.
- Làm lộ nội dung runtime ra repository.
- Làm script trong container thay đổi dữ liệu host ngoài ý muốn.

Khi chỉ cần đọc, hãy chỉ rõ `read_only: true` hoặc `:ro`. Read-only cho mount **không** làm toàn bộ container trở thành read-only và **không** thay thế biện pháp cô lập host/daemon.

## 5. Cú pháp ngắn, cú pháp dài và `create_host_path: false`

### 5.1. Dạng ngắn quen thuộc

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site:/usr/share/nginx/html:ro
```

Trong dạng `SOURCE:TARGET:MODE`:

- `SOURCE` là file/thư mục ở phía host.
- `TARGET` là file/thư mục trong container.
- `MODE` có thể là `ro` hoặc `rw` theo nhu cầu.
- `./` hoặc `../` giúp Compose hiểu source là **host path tương đối**, thay vì tên named volume.

### 5.2. Dạng dài nói rõ kiểu bind

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./config/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false

      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

Cấu hình này nói rõ rằng Docker **không nên tự tạo** một host path còn thiếu khi thiết lập bind mount. Nó có ích cả với file và directory:

- Nếu file `./config/default.conf` chưa tồn tại, đừng vô tình cho Docker tạo một **thư mục** mang tên `default.conf`.
- Nếu thư mục `./site` bị thiếu hoặc sai đường dẫn, cần **báo lỗi sớm**, thay vì chạy Nginx với một thư mục site trống do Docker tạo ngầm.

### 5.3. Vì sao source không tồn tại dễ gây lỗi “not a directory”?

Cú pháp ngắn `volumes` mang tính tương thích lịch sử với `docker run -v`. Khi source bind không tồn tại, việc **tự tạo host path như một thư mục** có thể xảy ra theo hành vi mặc định; Docker không thể suy từ phần mở rộng `.conf` rằng bạn muốn tạo file.

Ví dụ sai:

```yaml
services:
  web:
    image: nginx:alpine
    volumes:
      - ./config/missing.conf:/etc/nginx/conf.d/default.conf:ro
```

Nếu `./config/missing.conf` chưa tồn tại:

1. Docker/Compose có thể tạo **directory** tên `missing.conf` trên host.
2. Khi mount directory đó lên target vốn là **file** `default.conf`, runtime báo lỗi kiểu `not a directory`, `Are you trying to mount a directory onto a file?`, hoặc lỗi mount khác.
3. Người học tưởng Nginx lỗi, nhưng nguyên nhân nằm ở **kiểu source được tạo sai**.

Quy trình tốt hơn:

```bash
# Kiểm tra file thật đã tồn tại và có nội dung đúng.
# Tạo file bằng editor hoặc quy trình cấp config của project trước khi up.
docker compose config --quiet
docker compose up -d
```

Và ưu tiên dạng dài `bind.create_host_path: false` cho các bind mount quan trọng. **Lưu ý:** `config --quiet` kiểm tra mô hình Compose, không phải bài kiểm tra đầy đủ rằng mọi đường dẫn file host đều tồn tại, đúng kiểu hoặc daemon đích đã cho phép mount. Lỗi thực tế có thể chỉ xuất hiện ở bước tạo container.

### 5.4. Không dùng extension để kết luận loại source

Một file có tên `config` không có extension vẫn có thể là file. Một directory hoàn toàn có thể mang tên `settings.json`. Docker dựa vào **kiểu đối tượng filesystem thực**, không dựa vào dấu chấm trong tên.

Trước khi chạy, kiểm tra:

- `./config/default.conf` là **file**, không phải directory.
- `./site` là **directory**, không phải file.
- Đường dẫn có nằm trong đúng project và được Compose resolve như dự tính không.
- Source có tồn tại **trên host của Docker daemon** và có quyền truy cập phù hợp không.

## 6. Đường dẫn tương đối, remote daemon và khác biệt nền tảng

### 6.1. Đường dẫn tương đối của Compose

Ví dụ:

```text
repository/
├── compose.yaml
├── config/
│   └── default.conf
└── site/
    └── index.html
```

Với `compose.yaml` tại gốc repository:

```yaml
volumes:
  - ./config/default.conf:/etc/nginx/conf.d/default.conf:ro
  - ./site:/usr/share/nginx/html:ro
```

Hai source tương đối được hiểu theo thư mục cơ sở của Compose project. Nếu bạn dùng nhiều file bằng `-f`, các đường dẫn tương đối trong mô hình được giải quyết theo **file Compose cơ sở đầu tiên**, trừ khi chủ động cấu hình project directory theo cơ chế hỗ trợ.

Ví dụ:

```bash
docker compose -f compose.yaml -f deploy/compose.dev.yaml config
```

Đừng mặc định `./config` trong override được hiểu từ `deploy/`. Hãy kiểm tra `docker compose ... config` và đúng bộ `-f` sẽ dùng khi chạy. Để tăng tính tái tạo, ưu tiên chạy từ thư mục dự án được quy ước, chỉ định file tường minh và không hardcode absolute path gắn với home directory của một cá nhân.

### 6.2. Source nằm về phía Docker daemon, không phải lúc nào là laptop

Trên Docker Engine Linux local, host path thường là đường dẫn filesystem Linux. Trên Docker Desktop macOS/Windows, Desktop quản lý cơ chế chia sẻ đường dẫn từ hệ điều hành host vào Linux VM dùng để chạy container. Trên Docker context remote, một bind path phải có ý nghĩa **với daemon/server đích**; file chỉ tồn tại trên laptop chạy CLI không tự được chuyển qua mạng đến remote daemon.

Đặc biệt:

- Nếu `docker context show` trỏ tới remote Engine, `./config/default.conf` ở laptop có thể không sẵn có trên server Docker.
- Trên Windows/WSL 2, đường dẫn được chia sẻ và quyền file phụ thuộc backend, distro và cấu hình Docker Desktop.
- Trên Linux có SELinux, nhãn filesystem có thể ảnh hưởng quyền container đọc bind mount; Docker có cơ chế `z`/`Z` ở một số hình thức mount, nhưng phải hiểu giới hạn hỗ trợ của Compose và tác động gắn lại nhãn trước khi sử dụng.
- Trên hệ điều hành khác nhau, chữ hoa/thường trong tên file và cách editor lưu file có thể khác. Giữ đường dẫn nhất quán trong repo.

**Không chữa lỗi quyền bằng `chmod 777` hoặc mở cả filesystem host cho container** nếu chưa xác định nguyên nhân. Kiểm tra user trong container, permission, security labels và môi trường daemon.

## 7. Bind mount khác named volume và tmpfs như thế nào?

Chương này nói về bind mount và tmpfs, nhưng chọn mount còn phụ thuộc **vòng đời dữ liệu**.

| Loại mount | Source | Có phù hợp để giữ lâu dài? | Trường hợp thường dùng |
| --- | --- | --- | --- |
| **Bind mount file** | Một file cụ thể trên host | File tồn tại theo vòng đời host; không tự có backup. | Config file, chứng chỉ public, tệp chính sách cấu hình. |
| **Bind mount directory** | Một thư mục trên host | Nội dung tồn tại theo filesystem host; chịu ảnh hưởng người dùng host. | Source code dev, static site, test fixtures. |
| **Named volume** | Volume Docker quản lý, ví dụ `db_data` | **Có**, nếu ứng dụng ghi đúng target và không xóa volume. | PostgreSQL/Redis persistence, dữ liệu ứng dụng. |
| **Tmpfs mount** | Dữ liệu tạm trong filesystem dựa trên bộ nhớ của môi trường container | **Không**; không dành cho persistence qua vòng đời container. | Cache tạm, file trung gian không cần giữ sau khi container dừng. |
| **Compose configs/secrets** | File/giá trị cấu hình hoặc bí mật được cấp qua cơ chế Compose | Dùng để cấp dữ liệu cấu hình, không thay storage database. | Config không nhạy cảm; credentials runtime với quyền phù hợp. |

Một ví dụ dùng tmpfs:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "echo temp > /scratch/example.txt && cat /scratch/example.txt"]
    tmpfs:
      - /scratch
```

`/scratch` là vùng mount tạm, **không lấy source file hay source directory từ host** như bind mount. Nội dung không phải dữ liệu bền vững và sẽ không còn như dữ liệu volume sau khi container bị xóa. Hỗ trợ và cách xử lý tmpfs phụ thuộc nền tảng/runtime; không mặc định hỗ trợ giống nhau cho Linux containers và Windows containers.

Ví dụ named volume:

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Ở đây `cache_data` là **named volume** chứ không phải host path, còn `/data` phải là thư mục Redis thực sự ghi persistence. Không dùng `./cache_data:/data` nếu mục tiêu là để Docker quản lý storage dưới tên volume của project.

### 7.1. Có nên bind mount một file chứa secret không?

Có thể đọc một file host qua bind mount, nhưng điều đó **không tự trở thành hệ thống quản lý secret**. Khi ứng dụng cần password/token runtime:

- Ưu tiên `secrets` của Compose hoặc hệ thống secret manager được tổ chức quy định.
- Tránh commit secret, tránh in nội dung secret qua `docker compose config`/logs.
- Giới hạn quyền đọc và đường dẫn được cấp cho container.
- Phân biệt secret cần **trong runtime** với credential registry cần **trước khi pull image**.

Nếu cấu hình trong file mang thông tin nhạy cảm, không dùng đơn giản `./config:/etc/nginx` với cả thư mục chứa thêm file không cần thiết; hạn chế phạm vi dữ liệu container nhìn thấy.

## 8. Bài thực hành: một file cấu hình và một thư mục static site

Lab này dùng hai service Nginx khác nhau, mỗi service có **một kiểu bind mount** để bạn dễ quan sát. Chúng không dùng volume chứa dữ liệu quan trọng và chỉ publish port lên `127.0.0.1` của host cho mục đích local.

### 8.1. Chuẩn bị

Yêu cầu:

- Docker CLI có Compose plugin và Docker Engine đang chạy.
- Có thể pull image `nginx:alpine` (nếu chưa có image local).
- Port host `8081` và `8082` chưa bị ứng dụng khác sử dụng.
- Chạy trên Docker context thử nghiệm; không sử dụng dữ liệu/secret thực.

Tạo thư mục `bind-file-dir-lab`:

```text
bind-file-dir-lab/
├── compose.yaml
├── file-case/
│   └── default.conf
└── dir-case/
    └── site/
        ├── index.html
        └── note.txt
```

Tệp `file-case/default.conf`:

```nginx
server {
    listen 80;
    server_name _;

    default_type text/plain;

    location / {
        return 200 "mounted-file-ok\n";
    }
}
```

Tệp `dir-case/site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Directory bind</title></head>
<body><h1>mounted-directory-ok</h1></body>
</html>
```

Tệp `dir-case/site/note.txt`:

```text
File nay cung nam trong thu muc duoc bind mount.
```

### 8.2. Soạn Compose file

Tệp `compose.yaml`:

```yaml
name: bind-file-dir-lab

services:
  file_case:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8081:80"
    volumes:
      - type: bind
        source: ./file-case/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false

  dir_case:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8082:80"
    volumes:
      - type: bind
        source: ./dir-case/site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
```

Phân tích:

- `file_case`: chỉ thay **một file** Nginx config của image bằng file host. Những file còn lại trong `/etc/nginx/conf.d` và `/etc/nginx` không bị che bởi một directory bind.
- `dir_case`: thay **cả thư mục** chứa HTML tĩnh của Nginx bằng thư mục host, nên trang mặc định của image bị che.
- Cả hai mount đều chỉ đọc; Nginx đọc được nội dung nhưng không được dùng hai mount để ghi ra host.
- `create_host_path: false` khiến việc thiếu source được phát hiện thay vì âm thầm tạo một directory không mong đợi.
- `ports` chỉ dùng để máy host truy cập hai service; không ảnh hưởng cơ chế chọn source file/directory.

### 8.3. Kiểm tra đầu vào và mô hình

Chạy trong đúng thư mục `bind-file-dir-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config
```

Kỳ vọng `config --services` có hai tên `file_case` và `dir_case`, cấu hình file mount có target `/etc/nginx/conf.d/default.conf`, còn directory mount có target `/usr/share/nginx/html`. Một số phiên bản Compose chuẩn hóa đường dẫn source thành absolute path.

**Giới hạn:** `config --quiet` chỉ kiểm tra mô hình. Docker Engine vẫn cần có thể truy cập đúng file/directory, đúng kiểu, đúng quyền lúc tạo container.

### 8.4. Chạy và kiểm tra nội dung qua HTTP

```bash
docker compose up -d
docker compose ps
```

Trên Linux/macOS/WSL với `curl`:

```bash
curl --fail http://127.0.0.1:8081/
curl --fail http://127.0.0.1:8082/
```

Trên PowerShell, có thể dùng `curl.exe` để gọi đúng chương trình curl thay vì alias:

```powershell
curl.exe --fail http://127.0.0.1:8081/
curl.exe --fail http://127.0.0.1:8082/
```

Kỳ vọng:

- Port `8081` trả `mounted-file-ok` từ chỉ dẫn trong **file cấu hình** `file-case/default.conf`.
- Port `8082` trả HTML chứa `mounted-directory-ok` từ **thư mục static site** `dir-case/site`.

Đây là bằng chứng ở cấp HTTP rằng mount đã được ứng dụng sử dụng, chứ không chỉ là YAML hợp lệ.

### 8.5. Kiểm tra loại target từ bên trong container

```bash
docker compose exec -T file_case sh -c 'test -f /etc/nginx/conf.d/default.conf && echo source-is-file'
docker compose exec -T dir_case sh -c 'test -d /usr/share/nginx/html && echo source-is-directory'
```

Kỳ vọng:

```text
source-is-file
source-is-directory
```

Các phép thử `test -f` và `test -d` xác minh **kiểu filesystem được container nhìn thấy** ở target. Muốn xác minh mount source thật, dùng thêm metadata của Docker Engine ở bước tiếp theo.

### 8.6. Đối chiếu mount qua `docker inspect`

Lấy container ID:

```bash
docker compose ps -q file_case
docker compose ps -q dir_case
```

Sau đó chạy `docker inspect <container-id>` với đúng ID trả về. Trong trường `Mounts`:

| Service | `Type` | `Source` | `Destination` | `RW` |
| --- | --- | --- | --- | --- |
| `file_case` | `bind` | Host path kết thúc bằng `file-case/default.conf` | `/etc/nginx/conf.d/default.conf` | `false` |
| `dir_case` | `bind` | Host path kết thúc bằng `dir-case/site` | `/usr/share/nginx/html` | `false` |

**Lưu ý:** `Source` có thể hiển thị đường dẫn do Docker Engine/VM hiểu, nhất là trên Docker Desktop. Đừng yêu cầu đường dẫn đó giống nguyên văn path bạn gõ trong CLI nếu môi trường có cơ chế chia sẻ filesystem.

### 8.7. Thay đổi nội dung host, quan sát điều gì xảy ra?

**Thí nghiệm A — file cấu hình Nginx:**

Sửa dòng:

```nginx
return 200 "mounted-file-updated\n";
```

trong file `file-case/default.conf`. Xác minh file bên trong container đã phản ánh thay đổi:

```bash
docker compose exec file_case cat /etc/nginx/conf.d/default.conf
docker compose exec file_case nginx -t
docker compose exec file_case nginx -s reload
```

Sau đó thử:

```bash
curl --fail http://127.0.0.1:8081/
```

Nếu thấy `mounted-file-updated`, Nginx đã nạp cấu hình mới. Nếu nội dung **bên trong container vẫn là bản cũ**, kiểm tra editor có dùng atomic replace hay không; có thể cần tạo lại container để lấy mount source hiện tại. **Không** mặc định `docker compose restart` tự gắn lại single-file bind.

**Thí nghiệm B — thư mục HTML:**

Sửa nội dung `dir-case/site/index.html`, rồi truy cập:

```bash
curl --fail http://127.0.0.1:8082/
```

Thông thường Nginx đọc file HTML mới mà không cần reload cấu hình, dù ứng dụng khác có thể dùng cache hoặc dev server watcher riêng. Thêm một file `dir-case/site/new.txt`, bạn có thể thấy nó ở `/usr/share/nginx/html/new.txt` trong container qua:

```bash
docker compose exec dir_case ls -l /usr/share/nginx/html
```

Đây là khác biệt thực tế: directory bind cho phép cả những file mới trong cây thư mục host xuất hiện ở target, còn file bind chỉ nhắm vào đúng một đối tượng.

### 8.8. Thử lỗi thiếu source bằng cách an toàn

**Không cố ý thay đổi source đang chạy khi chưa hoàn thành bước quan sát.** Hãy tạo một YAML thử nghiệm **trong suy nghĩ** hoặc trên project lab tách biệt:

```yaml
services:
  bad:
    image: nginx:alpine
    volumes:
      - ./missing/nginx.conf:/etc/nginx/conf.d/default.conf:ro
```

Nếu `./missing/nginx.conf` chưa tồn tại, source có thể bị tạo thành **thư mục** trong chế độ tương thích của short syntax. Khi gắn directory lên file đích, container có thể không khởi động.

Phiên bản rõ ràng hơn:

```yaml
services:
  bad:
    image: nginx:alpine
    volumes:
      - type: bind
        source: ./missing/nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

Với source không tồn tại, Compose/Engine có thể báo lỗi ngay về source path thay vì âm thầm tạo thư mục. Đó là hành vi **mong đợi** để phát hiện vấn đề sớm.

### 8.9. Dọn lab

```bash
docker compose down
```

Lệnh này dừng/xóa container và network của project lab. **Hai đường dẫn source trên host không bị xóa** chỉ vì `down`; chúng là file/directory bình thường trên host. Lab không dùng named volumes, nên không cần `down -v`. Đừng dùng các lệnh xóa file host trong bài thử khi không biết nội dung chúng đang chứa.

## 9. Những tình huống khó: mount sai kiểu, quyền và cập nhật file

### 9.1. File source nhưng target là thư mục

Ví dụ:

```yaml
volumes:
  - ./config/nginx.conf:/etc/nginx:ro
```

Nếu `./config/nginx.conf` là file còn `/etc/nginx` là directory, đây là **file-to-directory mismatch**; thường lỗi khi tạo container. Cách đúng nếu chỉ thay file chính là:

```yaml
volumes:
  - ./config/nginx.conf:/etc/nginx/nginx.conf:ro
```

Đảm bảo cấu hình Nginx đầy đủ và hợp lệ trước khi đổi file chính.

### 9.2. Directory source nhưng target là file

Ví dụ:

```yaml
volumes:
  - ./config:/etc/nginx/nginx.conf:ro
```

Nếu `./config` là directory còn `/etc/nginx/nginx.conf` là file trong image, đây là **directory-to-file mismatch**. Đổi source thành file cụ thể hoặc đổi target thành directory đúng nếu mục tiêu thực sự là mount cả thư mục.

### 9.3. File có tồn tại nhưng Nginx không đọc được

Có thể do:

- File host không có quyền đọc phù hợp với tiến trình/daemon.
- Docker Desktop chưa chia sẻ đường dẫn theo chính sách máy.
- SELinux/AppArmor/security policy cản trở việc đọc.
- File chính xác là config nhưng Nginx báo syntax error.
- File có line ending/encoding không phù hợp với phần mềm đọc config.

Cách xử lý: kiểm tra `docker compose logs` và `docker compose exec ... nginx -t`, đối chiếu host path với `docker inspect .Mounts`. **Không** chuyển sang `privileged: true`, mount toàn bộ host hoặc mở rộng quyền tùy tiện để khắc phục một file config chưa đúng.

### 9.4. File thay đổi trên host nhưng container không nhận

Phân biệt:

1. **File trong container có đổi không?** Dùng `cat`/checksum ở đường dẫn container (không áp dụng với file chứa secret khi log có thể bị lộ).
2. **Nếu file đã đổi**, ứng dụng có cần reload, restart tiến trình hay xóa cache?
3. **Nếu file chưa đổi**, editor có ghi bằng atomic rename không? Bind mount file có còn trỏ vào đối tượng cũ không? Docker daemon có đang dùng host/context khác?
4. **Nếu service bị recreate**, container mới có đúng bộ file/volume và quyền không?

Không đồng nhất “Docker thấy file mới” với “ứng dụng đã nạp file mới”. Hai điều kiện cần được kiểm tra riêng.

### 9.5. Mount che thư mục trong image làm lệnh không chạy

Nếu source directory trên host rỗng nhưng target directory trong image chứa executable, configs hoặc dependency, việc mount vào target **che hết** các file đó. Ứng dụng có thể báo `file not found` hoặc `permission denied` khi khởi động.

Hướng xử lý thường là mount vào một thư mục con riêng cho dữ liệu thực sự cần thay, không mount cả root ứng dụng. Khi nghi ngờ, chạy image **không mount** trên project test để so sánh với service có bind mount.

## 10. Quy trình lựa chọn mount trong dự án nhiều service

Trước khi viết mỗi dòng `volumes`, hãy tự trả lời các câu hỏi sau:

1. **Dữ liệu ở đâu?** Source là file, directory, named volume hay cần dữ liệu tạm?
2. **Ứng dụng đọc/ghi ở đâu?** Target file hoặc directory có được tài liệu image xác nhận không?
3. **Dữ liệu có cần ghi?** Nếu chỉ đọc, mount `read_only: true`.
4. **Host path có thật không?** Nếu bắt buộc có từ trước, dùng long syntax `create_host_path: false`.
5. **Mount có che file image quan trọng không?** Đặc biệt với directory bind vào `/app`, `/etc`, `/usr/share/nginx/html`.
6. **Môi trường chạy ở đâu?** Docker Desktop, Linux Engine, WSL 2, CI hay remote daemon? Source có khả dụng với daemon không?
7. **Có bí mật hoặc dữ liệu bền vững không?** Dùng Compose secrets/named volumes hoặc hệ thống phù hợp thay vì chọn bind mount tùy tiện.
8. **Cách kiểm tra và hoàn tác là gì?** `docker compose config --quiet` → `up` trên môi trường thử nghiệm → `inspect`/test ứng dụng → `down` đúng project.

Một layout phân tách phát triển và production có thể trông như sau:

```yaml
services:
  api:
    image: my-team/api:dev
    volumes:
      - type: bind
        source: ./src
        target: /app/src
        read_only: true
        bind:
          create_host_path: false

  database:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Đây là **sơ đồ cấu hình minh họa**, không phải stack chạy ngay: `my-team/api:dev` chỉ hợp lệ nếu image có thật, file secret phải được cấp an toàn ngoài Git, và ứng dụng API phải thực sự đọc `/app/src`. Điểm cần quan sát là **source code dev dùng directory bind**, **database dùng named volume bền vững**, còn **password dùng secret** — ba loại dữ liệu không nên gộp cùng một giải pháp mount.

## 11. Chẩn đoán lỗi nhanh

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `not a directory` khi mount `default.conf` | Source file không tồn tại nên Docker tạo thành directory; hoặc source/target khác kiểu. | Kiểm tra kiểu source host, target, dùng `create_host_path: false`. |
| Bind source có trong repo nhưng container báo không tồn tại | Đường dẫn tương đối được resolve từ nơi khác; Docker daemon remote không thấy file; file chưa được chia sẻ. | `docker compose config`, `docker context show`, quyền/path của daemon. |
| Nginx báo thiếu `nginx.conf` sau khi mount `./config:/etc/nginx` | Directory bind che file cấu hình image. | Chỉ mount file cần thay; đối chiếu container không có mount. |
| `index.html` mặc định của image biến mất | Directory bind `./site:/usr/share/nginx/html` che nội dung image. | Kiểm tra `./site`, đây có thể là hành vi mong muốn. |
| Sửa file host mà Nginx vẫn dùng config cũ | Chưa reload Nginx hoặc single-file bind còn tham chiếu đối tượng cũ sau atomic replace. | So sánh file trong container; `nginx -t`, reload/recreate có kiểm soát. |
| Thêm file mới vào host directory nhưng container không thấy | Sai target/source, context khác, mount có chồng lấn hoặc vấn đề filesystem sync. | `docker inspect .Mounts`, `docker compose exec ... ls`. |
| File trong container bị ghi ra host ngoài ý muốn | Bind mount đang có quyền ghi, container ghi trực tiếp vào source host. | Dùng `:ro`/`read_only: true` nếu chỉ cần đọc. |
| `permission denied` dù path đúng | UID/GID, SELinux/host policy, Docker Desktop file sharing. | Kiểm tra permission và security policy; không cấp đặc quyền bừa bãi. |
| `docker compose config --quiet` pass nhưng `up` lỗi mount | Validation Compose không thay thế kiểm tra filesystem/daemon runtime. | Xem error từ Engine, source type, đường dẫn và rights. |
| Mount được nhưng app ghi dữ liệu biến mất sau recreate | Bind target không phải dữ liệu thực; app ghi vào nơi khác; hoặc dùng tmpfs. | Kiểm tra đường dẫn ứng dụng, loại mount và dữ liệu thật. |
| Mount source từ laptop không được trên CI remote | Host của Docker daemon là máy CI, không phải laptop. | Sử dụng file có sẵn ở runner, image, configs hoặc cơ chế phân phối dữ liệu phù hợp. |
| Đưa config vào container làm lộ secret trong log | File chứa token/password và có lệnh debug in `cat`/`env` hoặc commit vào Git. | Chuyển secret sang cơ chế an toàn, giới hạn quyền, thu hồi token nếu đã lộ. |

## 12. Bài tập tự đánh giá

### Tình huống 1 — Chọn kiểu bind mount

Bạn có file `./nginx/default.conf` và muốn thay đúng `/etc/nginx/conf.d/default.conf`, giữ nguyên các file cấu hình khác trong image.

**Đáp án gợi ý:**

```yaml
volumes:
  - type: bind
    source: ./nginx/default.conf
    target: /etc/nginx/conf.d/default.conf
    read_only: true
    bind:
      create_host_path: false
```

Đây là **file-to-file**, không phải mount cả thư mục `/etc/nginx`.

### Tình huống 2 — Container thiếu file sau mount

Image production có thư mục `/app` chứa executable và dependencies. Developer mount `./src:/app`, rồi container báo không có executable.

**Đáp án:** Directory bind che **toàn bộ nội dung `/app`** của image. Nếu cấu trúc ứng dụng cho phép, chỉ mount `./src:/app/src`; hoặc loại bỏ source bind trong production và sử dụng image đã build.

### Tình huống 3 — Lỗi `not a directory`

Compose khai báo `./config/server.conf:/etc/app/server.conf:ro`. Host path `./config/server.conf` chưa tồn tại.

**Đáp án:** Với short syntax, Docker có thể tạo nhầm một **directory** tên `server.conf`. Khi directory này được mount lên target file, runtime báo lỗi không tương thích kiểu. Tạo file thật trước và dùng long syntax `bind.create_host_path: false` để fail sớm.

### Tình huống 4 — Một file mới xuất hiện trong thư mục

Service mount `./site:/usr/share/nginx/html:ro`, sau đó người học thêm `./site/help.html`. Có cần khai báo mount mới cho file này không?

**Đáp án:** Không. Đây là **directory bind**; file mới nằm trong cây source được mount và thường xuất hiện bên trong container. Ứng dụng có thể cần xử lý cache riêng, nhưng Compose không cần thêm một dòng bind mount cho từng file.

### Tình huống 5 — Chọn tmpfs hay bind mount?

Một công cụ tạo file tạm không cần giữ qua lần tạo lại container; một ứng dụng khác phải giữ dữ liệu PostgreSQL lâu dài; một Nginx cần một file cấu hình được version control.

**Đáp án:** File tạm → **tmpfs** trong môi trường hỗ trợ; PostgreSQL → **named volume** tại đúng data dir của version image; Nginx config → **single-file read-only bind** hoặc Compose config phù hợp.

### Tình huống 6 — Sửa file, ứng dụng không nhận

Host file `default.conf` đã thay đổi nhưng Nginx trả HTTP response cũ.

**Đáp án:** Trước tiên kiểm tra nội dung `/etc/nginx/conf.d/default.conf` ở container có đổi không. Nếu có, kiểm tra Nginx syntax rồi reload. Nếu chưa, kiểm tra source path, editor atomic replace hoặc daemon khác; cân nhắc recreate container để thiết lập mount mới. Không mặc định sửa file host là Nginx tự reload.

### Checklist hoàn thành

- Tôi phân biệt được **source file** và **source directory**, và chọn target cùng kiểu.
- Tôi hiểu một **file bind** chỉ che target file, còn **directory bind** che toàn bộ cây thư mục tại target.
- Tôi biết thiếu source trong short syntax có thể tạo nhầm directory, dẫn đến `not a directory`.
- Tôi dùng `read_only` khi chỉ cần đọc và biết `bind.create_host_path: false` giảm lỗi do source chưa tồn tại.
- Tôi hiểu `docker compose config` chỉ kiểm tra mô hình, còn mount thật phải được kiểm tra qua container và Docker Engine.
- Tôi phân biệt bind mount với named volume, tmpfs, Compose configs/secrets theo vòng đời và mức độ nhạy cảm của dữ liệu.
- Tôi có thể chạy lab Nginx, kiểm tra HTTP, đối chiếu `Mounts` và giải thích khi nào phải reload hoặc recreate.

## Tài liệu tham khảo

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/) — khái niệm host source/container target, che khuất nội dung và các lưu ý về quyền/daemon.
- [Docker Docs — Compose services, volumes](https://docs.docker.com/reference/compose-file/services/#volumes) — cú pháp short/long, `type: bind`, `source`, `target`, `read_only`, `bind.create_host_path`.
- [Docker Docs — Bind mounts trong Compose](https://docs.docker.com/compose/how-tos/mount-bind-mounts/) — sử dụng bind mounts trong ứng dụng nhiều container.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/) — khi nào nên dùng named volume thay cho bind source host.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) — dữ liệu tạm không cần giữ khi container kết thúc.
- [Docker Docs — Compose configs](https://docs.docker.com/reference/compose-file/configs/) và [secrets](https://docs.docker.com/reference/compose-file/secrets/) — phương án cấp file cấu hình/bí mật cho service.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — xem cấu hình sau khi được Compose resolve.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/) — kiểm tra các mount thực tế của container.
