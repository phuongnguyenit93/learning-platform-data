# Phân biệt dữ liệu trong lớp ghi container với dữ liệu lưu bền vững

> **Chương:** Volume và dữ liệu  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container cùng service, network, volume, biến môi trường và healthcheck; xây dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo.

Một ứng dụng có thể ghi file thành công trong container, nhưng sau khi bạn chạy `docker compose up --force-recreate`, nâng cấp image hoặc thực hiện `docker compose down`, file đó bỗng biến mất. Ngược lại, xóa container PostgreSQL chưa chắc làm mất database vì dữ liệu có thể vẫn nằm trên **named volume**. Hai hiện tượng tưởng như trái ngược này chỉ là kết quả của việc dữ liệu được ghi vào **những lớp lưu trữ có vòng đời khác nhau**.

Docker Compose quản lý **container** và cách gắn **storage** vào container, nhưng không tự biến mọi đường dẫn trong filesystem thành nơi lưu dữ liệu bền vững. Để vận hành API, database, queue, worker, test runner và các job tích hợp một cách an toàn, cần phân biệt **writable layer** của container, **named volume**, **bind mount**, **anonymous volume** và **tmpfs**; đồng thời hiểu rõ hành vi của các lệnh `start`, `restart`, `up`, `down` và `down --volumes`.

Bài học sử dụng một stack nhỏ có thể tự chạy để quan sát sự khác nhau này, rồi liên hệ tới backup, nâng cấp image, quyền truy cập file và rủi ro xóa dữ liệu.

## 1. Mục tiêu và yêu cầu chuẩn bị

Sau khi học xong, bạn có thể:

1. Giải thích image có các lớp filesystem chỉ đọc còn container có **lớp ghi riêng** (container writable layer).
2. Dự đoán dữ liệu nào còn sau **stop/start**, **restart**, **recreate**, **down** và **down -v**.
3. Phân biệt named volume, anonymous volume, bind mount và tmpfs theo cách khai báo, phạm vi chia sẻ và vòng đời.
4. Dùng Compose để mount dữ liệu đúng đường dẫn, hiểu hành vi khi mount che khuất nội dung đã có và khi một volume rỗng được khởi tạo.
5. Kiểm tra container mount và volume bằng `docker inspect`, `docker volume inspect` mà không suy đoán nơi dữ liệu thật nằm.
6. Xây một bài lab kiểm chứng mất dữ liệu trong writable layer và tính bền vững của named volume/bind mount.
7. Lựa chọn phương án lưu trữ cho database, source code, cache, artifact và secret; biết lúc nào cần backup nhất quán.

**Yêu cầu:** Docker Engine hoặc Docker Desktop đang chạy, Docker Compose V2 có sẵn:

```bash
docker compose version
docker version
```

`docker version` phải hiển thị cả Client và Server. Bài lab dùng Linux container `alpine:3.20` và không cần dữ liệu thật. Nếu chưa có image, lần chạy đầu có thể cần kết nối Internet để tải image.

## 2. Mô hình filesystem: image, lớp ghi và điểm mount

### 2.1. Image thường bất biến; container có writable layer riêng

Một image được tạo từ Dockerfile và các bước build, mang các lớp filesystem cùng metadata về cách chạy. Khi Docker tạo một container từ image, Docker cung cấp một **lớp ghi riêng cho container** phía trên các lớp image chỉ đọc. Ứng dụng nhìn thấy một filesystem hợp nhất, nên có thể đọc file có trong image và tạo/sửa file ở những vị trí được phép.

```text
Image: các lớp chỉ đọc
  +-------------------------+
  | base OS, runtime        |
  | thư viện, source build  |
  +-------------------------+
              |
              v
Container A                            Container B
  +-------------------------+            +-------------------------+
  | writable layer A        |            | writable layer B        |
  | /tmp/a.txt              |            | /tmp/b.txt              |
  +-------------------------+            +-------------------------+
  | image layers (đọc)      |            | image layers (đọc)      |
  +-------------------------+            +-------------------------+

  /data ------> named volume X <------ /data
                   (tài nguyên riêng)
```

Hai container có thể dùng **cùng image** nhưng **không tự chia sẻ lớp ghi**. Nếu process trong Container A ghi `/tmp/a.txt` và không có mount ở `/tmp`, Container B sẽ không thấy file đó chỉ vì chúng dùng cùng image.

Trên Linux, Docker thường dùng các cơ chế filesystem theo lớp (chẳng hạn overlay/copy-on-write), nhưng chi tiết driver có thể thay đổi theo Docker Engine và nền tảng. Điều cần nhớ là: **lớp ghi thuộc về một container cụ thể**.

### 2.2. Mount thay đổi nơi dữ liệu thực sự được lưu

Giả sử service có:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
```

Nếu ứng dụng ghi `/var/lib/app/state.json`, dữ liệu nằm ở **volume `app_data`** thay vì writable layer của container, vì đường dẫn đó đã được mount. Cùng container có thể ghi `/tmp/request.log` vào writable layer nếu `/tmp` không có mount.

Không thể kết luận “đường dẫn trong container” là dữ liệu tạm hay bền chỉ từ tên đường dẫn. **Cần xem mount hiệu dụng của container.**

### 2.3. Lưu bền vững không đồng nghĩa an toàn tuyệt đối

Named volume và bind mount có vòng đời **tách khỏi container**, nên giúp dữ liệu tồn tại sau khi container bị thay thế. Nhưng chúng không bảo đảm:

- Dữ liệu được backup, mã hóa hoặc có thể phục hồi sau hỏng ổ đĩa.
- Dữ liệu nhất quán khi ứng dụng đang ghi liên tục.
- Quyền truy cập file đã đúng giữa host và container.
- Dữ liệu tự chuyển sang host khác khi bạn dùng một daemon khác.
- Dữ liệu không thể bị xóa; `docker compose down -v` và những lệnh xóa thủ công vẫn có thể phá hủy chúng.

**Persistence** trả lời “dữ liệu còn sau thay container không?”; **backup/restore** trả lời “có khôi phục được khi dữ liệu hoặc hạ tầng bị lỗi không?”. Đây là hai yêu cầu khác nhau.

## 3. Năm loại lưu trữ cần phân biệt

| Cách lưu | Vị trí/quyền quản lý | Khi container bị xóa | Trường hợp sử dụng |
|---|---|---|---|
| **Writable layer** | Thuộc một container, Docker quản lý cùng container | **Mất** khi xóa/recreate container | File tạm trong vòng đời container, thay đổi không cần giữ |
| **Named volume** | Docker quản lý, có tên logic ổn định | **Còn** trừ khi xóa volume tường minh | Dữ liệu DB, state ứng dụng, dữ liệu dùng chung |
| **Anonymous volume** | Docker quản lý, tự gán tên ngẫu nhiên/ID | Có thể vẫn tồn tại, nhưng khó tham chiếu lại; vòng đời cần xem thao tác cụ thể | Mount tạm không cần tên, tình huống image khai báo `VOLUME` |
| **Bind mount** | Đường dẫn trên máy chạy Docker/daemon hoặc cơ chế chia sẻ host tương ứng | **Còn** tại đường dẫn nguồn host | Source code phát triển, file cấu hình và artifact cần lấy ra host |
| **tmpfs** | Mount tạm trong bộ nhớ/kernel của runtime Linux được hỗ trợ | **Mất** khi mount/container dừng | Dữ liệu rất tạm, không cần ghi vào lớp ghi trên đĩa |

Các khái niệm này không tự quyết định **quyền truy cập**. Một volume có thể chỉ được một container mount, nhiều container cùng mount, hoặc được mount read-only. Bind mount có thể bị chỉnh sửa từ host lẫn container. tmpfs cũng không tự trở thành kho secret an toàn tuyệt đối; môi trường có swap hoặc chính sách kernel riêng cần được đánh giá.

### 3.1. Writable layer

Không cần thêm cấu hình Compose:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

Một lệnh `docker compose exec worker sh -c 'echo sample > /tmp/job.txt'` ghi vào filesystem thuộc container, miễn là `/tmp` không bị mount riêng. File đó **còn sau stop/start của cùng container**, nhưng **mất khi container bị xóa**.

Vì sao không lưu database trong writable layer?

- Thay image hoặc recreate service có thể làm mất mọi thay đổi không được mount.
- Dữ liệu bị gắn với danh tính container cụ thể, khó vận chuyển và khôi phục.
- Write-heavy workload ở writable layer có thể kém phù hợp về I/O hoặc quản trị so với volume, tùy storage driver.
- Việc backup từ một container cụ thể dễ bị bỏ sót khi container được thay thế.

### 3.2. Named volume

```yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: "chi-la-gia-tri-minh-hoa"
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

Đây là ví dụ về cú pháp volume của một image PostgreSQL cụ thể, **không phải cấu hình database production hoàn chỉnh**. Không sử dụng password minh họa trong môi trường thật; ưu tiên secret management phù hợp.

Compose tạo/định vị volume mang tên logic `db_data`. Trên project bình thường, tên tài nguyên thực tế thường được **ghép với project name** (ví dụ `myproject_db_data`) để tránh xung đột giữa các project. Container khác có thể được mount volume đó theo cấu hình phù hợp. Khi container database được recreate, dữ liệu trong volume vẫn có thể được gắn trở lại.

### 3.3. Bind mount

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - ./source:/workspace
```

`./source` là thư mục **nguồn trên host/bối cảnh daemon**, còn `/workspace` là đường dẫn trong container. Trên Docker Desktop, đường dẫn host được cung cấp qua cơ chế chia sẻ file với Linux VM; trên remote Docker context, bạn phải xem nơi Docker daemon chạy và các giới hạn truy cập đường dẫn.

Bind mount thường phù hợp khi muốn chỉnh source ở host và quan sát ngay trong container. Nhưng:

- Container có thể sửa hoặc xóa file host nếu mount có quyền ghi.
- Quyền sở hữu/UID/GID và cơ chế chia sẻ file trên macOS/Windows có thể khác Linux native.
- File thay đổi trên host không phải là “được đóng gói vào image”.
- Dùng bind mount dữ liệu database cần đánh giá rõ permissions, filesystem và hiệu năng của nền tảng; không mặc nhiên tốt hơn named volume.

### 3.4. Anonymous volume

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - /cache
```

Chỉ có đường dẫn **đích** `/cache`, không có tên nguồn: Docker tạo một **anonymous volume**. Volume không thuộc writable layer, nhưng vì không có tên logic ổn định trong Compose, việc quản lý/tái sử dụng khó hơn named volume.

Anonymous volume thường **còn sau stop/start** của container. Trong một số quy trình recreate do `docker compose up` điều phối, Compose có thể tái dùng anonymous volume của container trước; `docker compose up -V` hoặc `--renew-anon-volumes` yêu cầu tạo anonymous volume mới. Sau `docker compose down`, các anonymous volume cũ có thể còn trên host nhưng **không tự được gắn lại** khi bạn chạy `up` lần sau vì không có tên logic ổn định.

Một số image còn khai báo `VOLUME` trong Dockerfile, có thể khiến Docker tự tạo mount khi container được tạo. Vì vậy hãy xem `docker inspect` để biết mount thực tế, không chỉ xem file Compose.

### 3.5. tmpfs

Ví dụ trên môi trường hỗ trợ **Linux containers**:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    tmpfs:
      - /scratch
```

`tmpfs` là lưu trữ tạm, không thích hợp để giữ dữ liệu sau khi container dừng. Nó có thể hữu ích cho file tạm nhạy cảm hoặc dữ liệu ghi nhanh khi được cấu hình đúng, nhưng không phải giải pháp backup và không bảo đảm dữ liệu không bao giờ tới swap trên mọi hệ thống.

Tính năng và cú pháp tmpfs phụ thuộc nền tảng/container OS. Trên Windows containers hoặc môi trường đặc thù, hãy kiểm tra hỗ trợ trước khi dùng.

## 4. Ma trận vòng đời: cái gì còn sau lệnh nào?

Giả sử một container đang có ba file: `/tmp/layer.txt` trong writable layer, `/data/volume.txt` trên named volume, và `/host-data/bind.txt` trên bind mount.

| Hành động | Writable layer của container | Named volume | Bind mount |
|---|---|---|---|
| `docker compose stop` rồi `start` cùng container | **Còn** | **Còn** | **Còn** |
| `docker compose restart` cùng container | **Còn** | **Còn** | **Còn** |
| `docker compose up -d --force-recreate` | **Mất** lớp ghi container cũ | **Còn**, được mount lại | **Còn**, cùng host path |
| `docker compose down` rồi `up` | **Mất** vì container bị xóa | **Còn** theo mặc định | **Còn** |
| `docker compose down --volumes` / `down -v` | **Mất** | **Bị xóa** nếu là volume của project thuộc phạm vi lệnh; volume external không bị xóa | **Không xóa nội dung host path** |
| Host/ổ đĩa chứa dữ liệu bị hỏng hoặc người dùng xóa file | Không có bảo đảm phục hồi | Không có bảo đảm phục hồi | Không có bảo đảm phục hồi |

**Lưu ý về bảng:**

- `start`/`restart` dùng lại **container hiện có**; `recreate` tạo **container mới**, có writable layer mới.
- `up -d` không phải lúc nào cũng recreate. Compose thường giữ container hiện hữu nếu không phát hiện thay đổi cần tạo lại; khi sửa cấu hình/image, Compose có thể recreate.
- `down -v` có thể xóa **named volumes được khai báo trong phần `volumes` của project** và **anonymous volumes được gắn vào container mà Compose xóa**. Volume có `external: true` không bị Compose xóa theo cách này. Những dữ liệu này có thể không phục hồi được nếu không có backup.
- Một bind mount vẫn có thể thay đổi nội dung khi container đang chạy; `down` không phải cơ chế khôi phục file host.
- tmpfs không xuất hiện trong ba cột trên vì dữ liệu của nó **không bền khi container dừng**, ngay cả khi stop/start cùng container.

### 4.1. Tại sao dữ liệu trong lớp ghi vẫn còn sau `restart`?

`docker compose restart` dừng rồi khởi động lại **cùng container**; các thay đổi trên writable layer chưa bị xóa. Đây là lý do thử restart có thể làm bạn **tin nhầm** dữ liệu “đã bền vững”. Phải kiểm tra thêm trường hợp container bị **recreate**.

### 4.2. Tại sao đổi image có thể làm mất dữ liệu?

Khi một service được tạo lại từ image mới, container mới có các lớp image mới và writable layer mới. Nội dung ghi trong writable layer cũ **không tự được chuyển sang container mới**. Các mount được khai báo đúng (ví dụ named volume ở đường dẫn database thực sự dùng) mới giúp giữ dữ liệu qua lần tạo lại này.

### 4.3. `run --rm` cũng có cùng nguyên tắc

`docker compose run --rm SERVICE COMMAND` tạo container one-off, rồi xóa container khi command hoàn thành. File tạo trong writable layer one-off thường mất; file ghi lên named volume/bind mount dùng chung **vẫn còn**. Vì vậy `--rm` không có nghĩa “mọi thay đổi được rollback”.

Trong stack có PostgreSQL, một job migration chạy bằng `run --rm` vẫn có thể thay đổi schema/dữ liệu của DB thật, dù container migration được xóa sau đó.

## 5. Cú pháp mount trong Compose: short và long syntax

### 5.1. Short syntax

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - app_data:/data
      - ./config:/config:ro

volumes:
  app_data: {}
```

Diễn giải:

- `app_data:/data`: named volume với tên nguồn logic `app_data`, đích `/data`.
- `./config:/config:ro`: bind mount đường dẫn host tương đối, mount **read-only** trong container.
- `:ro` làm container không được sửa nội dung qua mount đó theo cơ chế filesystem thông thường, nhưng không phải cách mã hóa, xóa quyền đọc hay che secret.
- `/cache` đứng một mình trong danh sách `volumes` có thể chỉ anonymous volume.

Đối với bind mount, đường dẫn host tương đối như `./config` được giải quyết theo quy tắc Compose (thường từ thư mục chứa Compose file hoặc base file trong trường hợp nhiều `-f`), **khác với đường dẫn trong container**. Khi chạy Docker Compose từ nơi khác hoặc với remote daemon, cần xác minh đường dẫn được hỗ trợ.

### 5.2. Long syntax

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app_data
        target: /data
        read_only: false
      - type: bind
        source: ./config
        target: /config
        read_only: true
        bind:
          create_host_path: false

volumes:
  app_data: {}
```

Long syntax giúp chỉ rõ `type`, `source`, `target` và tùy chọn. `bind.create_host_path: false` yêu cầu nguồn bind mount phải tồn tại thay vì để Compose tạo thư mục mới do gõ sai đường dẫn. Đối với cấu hình production, đây là một biện pháp tốt để phát hiện sai host path sớm.

Nếu ứng dụng cần ghi vào một mount, `read_only: true` ở mount đó sẽ chặn ghi thông thường; phải thiết kế đường dẫn ghi riêng. Không gắn toàn bộ thư mục dữ liệu DB read-only khi database cần ghi.

### 5.3. Định danh volume và khả năng dùng chung

```yaml
volumes:
  app_data: {}
```

Tạo một volume do project quản lý. Nếu nhiều service có `- app_data:/data`, chúng có thể **đọc/ghi cùng dữ liệu**, nhưng chia sẻ file không đồng nghĩa ứng dụng an toàn khi nhiều process cùng sửa một database hoặc một file. Cần cơ chế khóa, transaction hoặc mô hình reader/writer phù hợp.

Nếu dùng volume đã tồn tại, được tạo và quản lý bên ngoài Compose:

```yaml
volumes:
  shared_backup:
    external: true
```

Compose kỳ vọng tài nguyên đó **đã tồn tại**, không tự tạo và không xóa nó khi `down -v`. Cần quản lý tên volume, quyền truy cập và vòng đời bên ngoài project. Không thêm `external: true` cho một volume chưa có rồi kỳ vọng Compose tự khởi tạo.

## 6. Mount có thể che khuất nội dung sẵn có trong image

### 6.1. Bind mount che nội dung dưới mount point

Giả sử image có file `/app/default.conf`, sau đó bạn mount một thư mục host rỗng vào `/app`:

```yaml
services:
  app:
    image: example/app:1.0
    volumes:
      - ./empty-dir:/app
```

File `/app/default.conf` trong image có thể **không còn nhìn thấy** từ container đang chạy, vì mount `/app` che thư mục đó. Nó không nhất thiết đã bị xóa khỏi image; bạn đang quan sát filesystem tại đường dẫn đã được mount chồng lên.

Đây là lỗi rất thường gặp khi mount `./source:/app` trong development: image đã cài dependency tại `/app/node_modules`, nhưng bind mount từ host che thư mục đó, khiến app báo thiếu package.

**Cách xử lý:** Chỉ mount đúng thư mục source cần live-edit, thay đổi đường dẫn cài dependency, hoặc dùng volume riêng cho dữ liệu cần giữ tùy cấu trúc ứng dụng. Không xóa dữ liệu trên host để “thử cho hết lỗi”.

### 6.2. Named volume rỗng có thể được khởi tạo từ image

Với một **volume mới, rỗng** được mount vào đường dẫn có dữ liệu trong image, Docker thường **sao chép nội dung sẵn có** từ đường dẫn trong image vào volume khi mount lần đầu (mặc định đối với volume). Sau đó, dữ liệu trong volume tồn tại độc lập và sẽ che nội dung cùng đường dẫn trong image.

Điều này có hai hệ quả:

1. Một số ứng dụng được thiết kế để seed dữ liệu mặc định vào volume trong lần chạy đầu.
2. Khi nâng cấp image, file mặc định mới ở đường dẫn đã mount **không tự thay thế** nội dung cũ của volume đã có dữ liệu.

Khi cần tắt hành vi copy-up cho một volume, Compose có tùy chọn:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - type: volume
        source: app_data
        target: /data
        volume:
          nocopy: true

volumes:
  app_data: {}
```

`nocopy: true` phù hợp khi muốn volume ban đầu rỗng và ứng dụng chủ động khởi tạo dữ liệu. Không bật/tắt `nocopy` tùy tiện trên database đã có dữ liệu mà chưa hiểu đường dẫn dữ liệu thực tế.

### 6.3. Đừng nhầm image update với database migration

Container mới từ image mới không tự di chuyển schema hoặc chuyển đổi dữ liệu của named volume. Với PostgreSQL, MySQL, Redis và các engine stateful khác, **nâng cấp phiên bản** có thể yêu cầu quy trình backup/migration riêng. Việc volume vẫn còn không đồng nghĩa phiên bản database mới sẽ đọc được dữ liệu cũ.

## 7. Bài thực hành: chứng minh lớp ghi mất sau recreate

Bài lab chỉ dùng file text minh họa, không có database, secrets hoặc dữ liệu cần giữ. Bạn sẽ thấy sự khác nhau giữa:

- `/tmp/layer.txt` — **writable layer** của container.
- `/data/named.txt` — **named volume** do Compose quản lý.
- `/host-data/bind.txt` — **bind mount** từ thư mục trên host.
- `/scratch/tmpfs.txt` — **tmpfs**, chỉ dùng trên Linux containers có hỗ trợ.

### 7.1. Chuẩn bị thư mục

Tạo thư mục riêng `compose-persistence-lab`, bên trong có `host-data`. Trên Bash:

```bash
mkdir -p compose-persistence-lab/host-data
cd compose-persistence-lab
```

Trên PowerShell có thể tạo thư mục tương đương bằng `New-Item -ItemType Directory -Force compose-persistence-lab/host-data`, rồi `Set-Location compose-persistence-lab`.

Kết quả:

```text
compose-persistence-lab/
  compose.yaml
  host-data/
```

Thư mục `host-data` ban đầu rỗng. Không tạo bài lab trong thư mục chứa dữ liệu production.

### 7.2. Tạo `compose.yaml`

```yaml
name: compose-persistence-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    volumes:
      - lab_data:/data
      - ./host-data:/host-data
    tmpfs:
      - /scratch

volumes:
  lab_data: {}
```

Trong cấu hình:

- `sleep 3600` giữ container hoạt động đủ lâu để thực thi các lệnh `exec`; sau khoảng một giờ process có thể thoát, hãy `up -d` lại nếu cần.
- `lab_data` là named volume **không phụ thuộc** vòng đời writable layer.
- `./host-data` là bind mount, dữ liệu có thể quan sát trực tiếp trên máy host.
- `/scratch` là tmpfs dành cho Linux containers có hỗ trợ. Nếu daemon báo chế độ tmpfs không được hỗ trợ, bỏ trường `tmpfs` và chỉ thực hiện phần ba đường dẫn còn lại.

### 7.3. Khởi động và xem container

```bash
docker compose config --quiet
docker compose up -d app
docker compose ps
docker compose ps -q app
```

Ghi lại container ID do `docker compose ps -q app` trả về. Khi recreate, ID sẽ đổi. Các lệnh sau dùng `sh`/`printf` có sẵn trong Alpine và được gọi bằng `docker compose exec -T` để chạy không cần TTY tương tác.

### 7.4. Ghi cùng một lúc vào bốn vị trí

```bash
docker compose exec -T app sh -c '
  printf "writable layer\n" > /tmp/layer.txt
  printf "named volume\n" > /data/named.txt
  printf "bind mount\n" > /host-data/bind.txt
  printf "tmpfs\n" > /scratch/tmpfs.txt
'
```

Đây là nội dung giả, không chứa password hay thông tin nhạy cảm. Kiểm tra file tồn tại:

```bash
docker compose exec -T app sh -c '
  for path in /tmp/layer.txt /data/named.txt /host-data/bind.txt /scratch/tmpfs.txt; do
    if test -f "$path"; then echo "$path: present"; else echo "$path: missing"; fi
  done
'
```

Kỳ vọng cả bốn hiện `present`. Trên host, mở `host-data/bind.txt` để xác nhận bind mount đã ghi file ra host; không cần chạy `docker cp`.

### 7.5. Dừng rồi khởi động **cùng container**

```bash
docker compose stop app
docker compose start app
docker compose ps -q app
docker compose exec -T app sh -c '
  for path in /tmp/layer.txt /data/named.txt /host-data/bind.txt /scratch/tmpfs.txt; do
    if test -f "$path"; then echo "$path: present"; else echo "$path: missing"; fi
  done
'
```

Kỳ vọng:

| Đường dẫn | Sau stop/start cùng container | Giải thích |
|---|---|---|
| `/tmp/layer.txt` | **present** | Writable layer thuộc container cũ còn nguyên |
| `/data/named.txt` | **present** | Named volume được gắn lại |
| `/host-data/bind.txt` | **present** | File vẫn nằm trên host |
| `/scratch/tmpfs.txt` | **missing** | Nội dung tmpfs không bền qua stop/start |

Container ID dự kiến vẫn là ID ở bước 7.3, vì không có recreate. Nếu đang dùng môi trường khác Linux containers hoặc tmpfs bị loại khỏi cấu hình, bỏ phép kiểm tra `/scratch`.

### 7.6. Cố ý **recreate** container, không xóa volume

```bash
docker compose up -d --force-recreate app
docker compose ps -q app
docker compose exec -T app sh -c '
  for path in /tmp/layer.txt /data/named.txt /host-data/bind.txt /scratch/tmpfs.txt; do
    if test -f "$path"; then echo "$path: present"; else echo "$path: missing"; fi
  done
'
```

Lần này container ID đổi. Kỳ vọng:

| Đường dẫn | Sau recreate | Vì sao |
|---|---|---|
| `/tmp/layer.txt` | **missing** | Container mới có writable layer mới |
| `/data/named.txt` | **present** | Named volume cũ được tái sử dụng |
| `/host-data/bind.txt` | **present** | Bind mount vẫn trỏ tới thư mục host |
| `/scratch/tmpfs.txt` | **missing** | tmpfs mới, không có file cũ |

Đây là **thí nghiệm cốt lõi** của bài: stop/start không làm mất lớp ghi, nhưng **recreate thì có**. Một phép thử chỉ restart container là chưa đủ để xác minh dữ liệu có lưu bền vững hay không.

### 7.7. `down` rồi `up` lại: volume vẫn còn

```bash
docker compose down
docker compose up -d app
docker compose exec -T app sh -c '
  test ! -e /tmp/layer.txt && echo "layer: absent"
  test -f /data/named.txt && echo "named: present"
  test -f /host-data/bind.txt && echo "bind: present"
'
```

Sau `down`, container cũ bị xóa; `up` tạo container mới. Named volume và bind mount vẫn giữ file. Không được nhầm `down` với `down -v`.

### 7.8. Dọn tài nguyên mà không xóa nhầm dữ liệu

```bash
docker compose down
```

Lệnh này dừng/xóa container và network do project quản lý; named volume của bài lab vẫn tồn tại. File `host-data/bind.txt` trên host cũng vẫn có. Image Alpine đã pull có thể vẫn được Docker cache.

**Không tự động chạy `docker compose down -v`** trong ví dụ nếu bạn muốn giữ volume để kiểm tra thêm. Nếu mục tiêu là dọn sạch volume bài lab, chỉ thực hiện khi đã xác minh đúng project, dữ liệu đã được sao lưu hoặc không cần giữ, và hiểu rõ tác dụng xóa của `-v`. Không áp dụng thói quen xóa volume này cho stack có database.

## 8. Kiểm tra mount và volume hiệu dụng

Tệp Compose thể hiện **ý định cấu hình**. Để biết container thực sự có mount nào, hãy kiểm tra container sau khi đã tạo. Khi thực hiện bài lab, chạy:

```bash
docker compose ps -q app
```

Thay `CONTAINER_ID` trong lệnh tiếp theo bằng ID có thật vừa nhận:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

Đầu ra JSON có thể dài; tập trung vào các thuộc tính:

| Thuộc tính mount | Ý nghĩa |
|---|---|
| `Type` | `volume`, `bind` hoặc `tmpfs` tùy loại mount |
| `Name` | Tên volume do Docker quản lý (nếu là volume) |
| `Source` | Vị trí nguồn mà daemon biết; với bind mount thường là host path |
| `Destination` | Đường dẫn mount trong container |
| `RW` | Mount có quyền ghi thông qua cơ chế mount hay không |

Để xem các volume:

```bash
docker volume ls
docker compose config --volumes
```

`docker compose config --volumes` liệt kê **tên logical volumes trong mô hình Compose**, còn `docker volume ls` liệt kê volume trên Docker Engine. Trong nhiều trường hợp, volume do Compose tạo có tên thực tế kèm tiền tố project như `compose-persistence-lab_lab_data`.

Có thể inspect volume bằng tên thực tế từ `docker volume ls`:

```bash
docker volume inspect VOLUME_NAME
```

`Mountpoint` là vị trí dữ liệu theo quan điểm Docker daemon. **Đừng tự chỉnh sửa trực tiếp thư mục Mountpoint** khi engine/database còn hoạt động. Trên Docker Desktop, Mountpoint có thể nằm trong Linux VM; đường dẫn đó **không nhất thiết** truy cập trực tiếp được từ file manager trên Windows/macOS.

### 8.1. Hỏi đúng câu: “Dữ liệu đang ở đâu?”

```text
File ứng dụng ghi: /var/lib/app/state.db
               |
               v
Có mount nào bao phủ đường dẫn đó?
   |
   +-- Không --> writable layer container (không bền khi recreate)
   |
   +-- Có
         |
         +-- Type=volume --> dữ liệu trên Docker-managed volume
         |
         +-- Type=bind   --> dữ liệu trên host path
         |
         +-- Type=tmpfs  --> dữ liệu tạm theo vòng đời mount
```

Một mount tại `/var/lib/app` cũng bao phủ các đường dẫn con như `/var/lib/app/data/file.db`. Khi chẩn đoán, xét **đường dẫn mount gần nhất bao phủ file cần kiểm tra**, không chỉ tìm mount có cùng chuỗi đường dẫn đầy đủ.

## 9. Dữ liệu của database và những hiểu lầm tai hại

### 9.1. “Container chạy lại bình thường, nên dữ liệu đã bền”

Không đúng. Restart **cùng container** giữ writable layer. Một API lưu upload vào `/app/uploads` mà không mount có thể hoạt động qua hàng trăm lần restart nhưng mất dữ liệu khi recreate từ image mới.

Giải pháp là xác định **đường dẫn ghi thật** của ứng dụng và mount volume/bind ở vị trí phù hợp, sau đó thử recreate. Không mount một đường dẫn ngẫu nhiên như `/data` nếu ứng dụng thực tế ghi vào `/var/lib/postgresql/data`.

### 9.2. “Có volume là database không cần backup”

Không đúng. Named volume giúp giữ data khi container thay đổi, nhưng database vẫn có thể bị hỏng, ứng dụng xóa nhầm bảng hoặc host mất ổ đĩa. Đối với PostgreSQL/MySQL hoặc hệ quản trị dữ liệu tương tự:

- Sử dụng cơ chế **backup logic/physical** được engine hỗ trợ và kiểm tra tính nhất quán.
- Không giả định việc copy sống nguyên thư mục database khi DB đang ghi liên tục sẽ tạo backup nhất quán.
- Định kỳ **thử restore** backup vào môi trường tách biệt, thay vì chỉ kiểm tra file backup có tồn tại.
- Đặt backup ở nơi có chính sách lưu giữ/quyền truy cập phù hợp, không chỉ giữ trong cùng một volume với dữ liệu gốc.

**Volume không thay thế tính nhất quán giao dịch, replication, backup hay disaster recovery.**

### 9.3. “Bind mount luôn tiện hơn volume”

Không hẳn. Bind mount rất tiện cho source code live-edit, nhưng có rủi ro quyền truy cập, phụ thuộc host path và khác biệt hiệu năng/file sharing giữa Linux với Docker Desktop. Named volume thường phù hợp hơn cho dữ liệu ứng dụng hoặc database do Docker quản lý trên một host, còn bind mount phù hợp khi cần tương tác rõ ràng với file host.

Đối với hệ thống triển khai trên nhiều host, cả named volume local lẫn bind mount host-local **không tự chia sẻ dữ liệu liên host**. Nếu cần di chuyển workload, phải thiết kế storage driver, volume backend, backup/restore hoặc giải pháp dữ liệu phân tán phù hợp.

### 9.4. “Mount read-only là không thể mất dữ liệu”

`:ro` ngăn container ghi qua mount đó bằng đường truy cập thông thường, nhưng user trên host hoặc container/service khác có quyền ghi vẫn có thể sửa dữ liệu. Thậm chí xóa volume vẫn có thể phá dữ liệu nếu có quyền quản trị Docker. Cần kết hợp permissions, phân quyền daemon, backup và giám sát.

### 9.5. “Anonymous volume là dữ liệu tạm nên down sẽ xóa sạch”

Không chắc. Anonymous volume có thể vẫn tồn tại sau `down` và chiếm dung lượng, dù container mới không tự tái gắn lại. `docker volume ls` có thể xuất hiện nhiều volume không rõ tên. Đừng chạy prune trên host dùng chung khi chưa kiểm tra volume nào đang được dự án khác sử dụng.

## 10. Dữ liệu, bảo mật và quyền truy cập file

### 10.1. UID/GID và mount permissions

Một container chạy với user không phải root có thể không ghi được vào bind mount hoặc named volume nếu chủ sở hữu/quyền file không phù hợp. Trong Linux container, số **UID/GID** thường quan trọng hơn tên user.

Ví dụ service chạy bằng UID/GID cụ thể:

```yaml
services:
  worker:
    image: alpine:3.20
    user: "1000:1000"
    command: ["sleep", "3600"]
    volumes:
      - worker_data:/data

volumes:
  worker_data: {}
```

Nếu mount có owner/quyền không cho UID 1000 ghi, app có thể báo `permission denied`. Không khắc phục bằng `chmod -R 777` hoặc chạy toàn bộ production container bằng root mà chưa đánh giá hậu quả. Xem owner, nhóm, user của process và cơ chế Docker Desktop/rootless tương ứng.

### 10.2. Volume và bind mount không mặc nhiên che secrets

Nếu bind mount một thư mục host chứa `.env`, SSH key hoặc credentials vào container, process có quyền đọc có thể truy cập chúng. Không mount toàn bộ home directory hoặc thư mục chứa secrets chỉ vì muốn đơn giản hóa development. Với thông tin nhạy cảm runtime, cân nhắc Compose secrets và cơ chế secret store phù hợp thay vì lưu trong source/bind mount rộng.

### 10.3. Nhiều container cùng dùng một volume

Ví dụ API và worker cùng mount `uploads:/uploads` có thể cùng thấy file. Nhưng nếu cả hai cùng cập nhật một file JSON hoặc SQLite database, cần hiểu khóa file, transaction và concurrency. **Volume chỉ chia sẻ bytes, không tự cung cấp đồng bộ hóa ở tầng ứng dụng.**

## 11. Phân loại nơi lưu theo loại dữ liệu

| Loại dữ liệu | Lựa chọn thường phù hợp | Lưu ý vận hành |
|---|---|---|
| Source code cần live-edit trong development | Bind mount từ host | Quản lý UID/GID và việc mount che dependency/image file |
| Dữ liệu PostgreSQL/MySQL trong Compose single-host | Named volume hoặc backend lưu trữ được thiết kế rõ | Đúng path, backup/restore nhất quán, khả năng nâng cấp engine |
| File upload phải tồn tại sau deploy | Named volume hoặc storage bên ngoài (object storage) | Không lưu vào writable layer của API |
| Log/trace gửi tới hệ thống quan sát | STDOUT/STDERR và log collector; volume khi có yêu cầu cụ thể | Không để log nhạy cảm hoặc log vô hạn |
| Cache có thể tính toán lại | Writable layer, tmpfs hoặc volume tùy độ lớn/vòng đời | Nếu mất cache không gây mất dữ liệu nghiệp vụ; tránh đầy disk |
| File tạm khi xử lý request | Writable layer hoặc tmpfs | Giới hạn kích thước; biết lúc nào file bị dọn |
| Artifact cần lấy về host/CI | Bind mount hoặc xuất artifact riêng | Quyền ghi và đường dẫn output rõ ràng |
| Secret runtime | Compose secrets/secret store nếu hỗ trợ | Tránh đóng vào image và mount rộng |
| Dữ liệu cần chia sẻ giữa nhiều host | Storage/data service được thiết kế cho đa host | Named volume local không tự chuyển host |

**Mô hình thực tế:** Một stack phát triển có thể dùng bind mount cho source của API, named volume cho database, tmpfs cho file tạm và network mặc định cho kết nối giữa service. Healthcheck và `depends_on` hỗ trợ sẵn sàng dịch vụ, nhưng không quyết định dữ liệu lưu ở đâu.

## 12. Xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
|---|---|---|
| File còn sau `restart` nhưng mất sau `up --force-recreate` | File trong writable layer, không có mount bao phủ | Xem `docker inspect .Mounts`, mount đúng đường dẫn dữ liệu |
| `down` rồi `up` mất DB | DB ghi vào lớp ghi hoặc anonymous volume không được gắn lại | Kiểm tra data path, `volumes` khai báo và volume thực |
| `down -v` làm mất dữ liệu | Volume thuộc project bị xóa có chủ đích | Dừng thao tác, thực hiện quy trình restore nếu có backup |
| File image biến mất sau khi mount `./source:/app` | Bind mount che directory trong image | Xem đường dẫn và nội dung mount, điều chỉnh path |
| Image mới nhưng file mặc định vẫn cũ | Named volume cũ che file của image mới | Lập kế hoạch migration/upgrade, không xóa volume tùy tiện |
| Container báo `permission denied` khi ghi `/data` | UID/GID/mount owner hoặc read-only | Xem user chạy app, `RW` và permissions |
| File từ container không thấy trên host | Đó là named volume/writable layer, hoặc bind host path khác | Xem `docker inspect` `Type`/`Source`/`Destination` |
| `docker volume ls` nhiều ID không rõ | Anonymous volumes tích lũy | Xem volume còn được mount không, quản lý dọn có kiểm soát |
| DB đã backup file nhưng restore lỗi | Backup sống không nhất quán, sai version hoặc thiếu thành phần | Dùng công cụ backup hỗ trợ DB và thử restore |
| I/O chậm khi bind mount source trên Desktop | Cơ chế chia sẻ host/VM hoặc số lượng file lớn | Thử named volume cho dependency/cache, tối ưu mount |
| Docker daemon khác không thấy data cũ | Named volume local thuộc daemon/host cũ | Kiểm tra Docker context, backup/restore hoặc backend storage |
| `tmpfs` không dùng được | Container OS/daemon không hỗ trợ cấu hình | Kiểm tra nền tảng, bỏ tmpfs hoặc chọn cơ chế thay thế |

### Quy trình điều tra nhanh

```text
Ứng dụng báo thiếu dữ liệu?
  |
  +-- Container có bị recreate/down/remove không?
  |      |
  |      +-- Có --> writable layer cũ có thể đã mất
  |      |
  |      +-- Không --> kiểm tra app path/quyền/logic ứng dụng
  |
  +-- File nằm dưới đường dẫn mount nào?
         |
         +-- Không có mount --> writable layer
         |
         +-- Volume --> xác định tên, daemon và việc mount lại
         |
         +-- Bind --> xác định host path, permissions và dữ liệu host
         |
         +-- tmpfs --> dữ liệu không tồn tại qua stop
  |
  +-- Dữ liệu là DB/state quan trọng?
         |
         +-- Kiểm tra backup và restore trước khi thử xóa/chuyển volume
```

## 13. Checklist trước khi dùng Compose với dữ liệu thật

- [ ] Tôi biết ứng dụng ghi **đúng đường dẫn nào** trong container, không chỉ biết tên volume.
- [ ] Tôi phân biệt writable layer, named volume, anonymous volume, bind mount và tmpfs.
- [ ] Tôi đã xem `docker compose config` và mount thực tế của container, không suy từ tên file.
- [ ] Tôi đã kiểm chứng dữ liệu còn sau **recreate**, không chỉ sau restart.
- [ ] Với named volume, tôi biết project name, volume name thực tế và daemon đang quản lý.
- [ ] Với bind mount, tôi biết host path nào và user/process nào có quyền ghi.
- [ ] Tôi hiểu volume rỗng có thể được populate từ image và mount có thể che file image.
- [ ] Tôi không xem `down` và `down -v` là một; chỉ chạy lệnh xóa volume sau khi xác nhận đúng project và có phương án phục hồi.
- [ ] Anonymous volumes có vòng đời và cách tái sử dụng khác named volumes; tôi không dựa vào chúng cho dữ liệu quan trọng.
- [ ] Database có **backup nhất quán và restore đã được thử**, không chỉ có volume.
- [ ] Tôi đã tính đến storage của Docker Desktop, Windows/Linux, rootless hoặc remote daemon khi triển khai.
- [ ] Việc chia sẻ volume giữa nhiều service được ứng dụng hỗ trợ về concurrency và permissions.
- [ ] Secrets không bị mount/commit rộng hơn cần thiết; phân quyền Docker daemon phù hợp.
- [ ] Tôi có kế hoạch nâng cấp image/database mà không xóa nhầm data volume.

**Câu hỏi tự kiểm tra**

1. Tại sao một file ghi vào `/tmp/file.txt` có thể còn sau `docker compose restart` nhưng mất sau `docker compose up -d --force-recreate`?
2. Một service có `volumes: ["db_data:/var/lib/postgresql/data"]`. Điều gì xảy ra với dữ liệu khi container bị xóa nhưng named volume vẫn còn?
3. Nếu `docker compose down` không xóa named volume, vì sao `down --volumes` lại nguy hiểm?
4. Vì sao mount `./source:/app` có thể khiến file hoặc dependency trong image tại `/app` bị “biến mất”?
5. Khi nào Docker có thể copy nội dung ban đầu từ image vào named volume rỗng và `nocopy` thay đổi điều gì?
6. Vì sao anonymous volume không nên được coi là nơi lưu bền ổn định qua mọi chu kỳ `down`/`up`?
7. Sự khác nhau giữa dữ liệu ở bind mount và dữ liệu trong writable layer khi container bị recreate là gì?
8. Vì sao named volume tồn tại không đồng nghĩa đã có backup an toàn cho PostgreSQL?
9. Điều gì cần kiểm tra khi một container chạy với UID 1000 không ghi được vào volume?
10. Khi chạy Compose trên remote Docker context, việc một bind mount dùng đường dẫn tương đối có thể gây ra vấn đề gì?

## Tài liệu tham khảo chính thức

- [Docker — Storage overview](https://docs.docker.com/engine/storage/)
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Compose file reference — volumes của service](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose file reference — top-level volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — volumes](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/)

**Ghi nhớ:** **Lớp ghi container gắn với vòng đời của một container**; named volume và bind mount tồn tại độc lập với container, còn tmpfs chỉ là dữ liệu tạm. Hãy kiểm tra chính xác đường dẫn dữ liệu được mount, thử **recreate** để xác minh persistence, và luôn có backup/restore phù hợp trước khi thay đổi hoặc xóa dữ liệu thật.
