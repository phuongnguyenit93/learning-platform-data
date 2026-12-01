# Che nội dung đã có trong image khi gắn thư mục bên ngoài

Giả sử Dockerfile đã đóng gói file `/app/config/default.conf` và `/app/public/index.html` vào image. Khi chạy container không có mount, ứng dụng đọc các file này bình thường. Nhưng sau khi gắn một thư mục host rỗng vào `/app/config`, ứng dụng lại báo **không tìm thấy `default.conf`**. Có phải Docker đã xóa file khỏi image?

**Không.** Bind mount, tmpfs hoặc một volume đã có dữ liệu có thể **che nội dung vốn có trong filesystem image tại đường dẫn được mount**. Tiến trình trong container nhìn thấy **nội dung nguồn mount**, thay vì nhìn thấy các file image phía dưới. Dữ liệu gốc vẫn thuộc image; không có cơ chế “trộn” hai thư mục như khi hợp nhất hai danh sách file. Để thấy lại nội dung image, thông thường cần **tạo container khác mà không gắn mount che đường dẫn đó**.

Bài thuộc chương **Bind mount và tmpfs** của module Docker. Nội dung làm rõ cách nhìn filesystem khi triển khai ứng dụng với Docker Engine, Dockerfile và Compose, cách tránh lỗi thiếu cấu hình/assets, kiểm tra mount và xử lý thay đổi môi trường mà không phá hủy dữ liệu.

> **Phạm vi:** Các ví dụ chạy bằng Linux container `busybox:1.36`, Docker Engine hoặc Docker Desktop, với shell Bash trên host. Chỉ thao tác trong **thư mục lab riêng** và với container/volume có tên tiền tố `shadow-lab-`. Nếu dùng PowerShell/Windows hoặc Docker context remote, cần điều chỉnh cú pháp đường dẫn và vị trí host phù hợp.

## 1. Hiện tượng: file tồn tại trong image nhưng “mất” khi chạy

Hình dung một image có sẵn:

```text
Filesystem của image
/
└── app/
    ├── config/
    │   ├── default.conf
    │   └── feature.flags
    └── public/
        └── index.html
```

Máy host có thư mục:

```text
./shadow-lab-host/config/
└── override.conf
```

Khi chạy:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config" \
  shadow-lab:1 sh -c 'ls -la /app/config'
```

Container nhìn thấy `override.conf` từ host, nhưng **không nhìn thấy** `default.conf` và `feature.flags` thuộc image. Chúng không bị xóa khỏi layer image: **mount đã che thư mục `/app/config`** trong góc nhìn của tiến trình container.

```mermaid
flowchart LR
    IMG["Image<br/>/app/config/default.conf<br/>/app/config/feature.flags"] --> ROOT["Filesystem của container"]
    HOST["Host directory<br/>override.conf"] -->|"Bind mount lên /app/config"| MOUNT["/app/config nhìn thấy<br/>override.conf"]
    ROOT -.->|"Nội dung ảnh bên dưới bị che"| MOUNT
    MOUNT --> APP["Ứng dụng đọc /app/config"]
```

Ví dụ này minh họa **nguyên tắc mount**; lệnh chỉ chạy được sau khi tạo image và thư mục host như hướng dẫn ở mục 3.

## 2. Cơ chế: mount phủ đường dẫn, không phải COPY hay xóa

Một container thường có root filesystem hợp thành từ các layer chỉ đọc của image và writable layer riêng. Docker áp dụng các mount do bạn khai báo tại **những đường dẫn đích** trong filesystem của container. Khi mount tồn tại, thao tác đọc path bên dưới được định tuyến tới filesystem **nguồn mount**.

| Lớp hoặc nguồn | Đường dẫn ví dụ | Khi mount đè lên |
| --- | --- | --- |
| Image layer | `/app/config/default.conf` | File vẫn ở image, nhưng bị che khỏi đường dẫn mount |
| Container writable layer | File được ghi ở path không bị mount che | Chỉ dữ liệu không nằm dưới mount được ghi vào writable layer theo cách thông thường |
| Bind mount | Host directory `./shadow-lab-host/config` | Nội dung host thay thế góc nhìn tại `/app/config` |
| tmpfs | Bộ nhớ tạm gắn vào `/var/cache/myapp` | Nội dung image ở target bị che bởi tmpfs mới, thường ban đầu rỗng |
| Volume không rỗng | Dữ liệu đã nằm trong volume | Nội dung volume che nội dung image tại target |
| Volume rỗng | Chưa có dữ liệu | **Khác bind/tmpfs:** Docker mặc định có thể sao chép dữ liệu đã có trong image vào volume rỗng lúc khởi tạo |

Đây là lý do ba thao tác sau **không đồng nghĩa**:

1. `COPY file /app/config/` khi **build**: đưa file vào filesystem của image.
2. `docker run --mount type=bind,...,target=/app/config` khi **tạo container**: gắn source bên ngoài lên thư mục.
3. `docker cp` khi cần sao chép file giữa container và máy gọi CLI: tạo **bản sao** dữ liệu, không thiết lập một mount liên tục.

Mount **không hợp nhất** nội dung theo kiểu “nếu host thiếu file thì lấy file trong image”. Nếu source có một file và image có hai file khác nhau, container nhìn thấy một file của source, không tự động thấy cả ba.

### 2.1. Vì sao không thể chỉ xóa mount trong container để nhìn lại file?

Mount là thành phần cấu hình khi Docker tạo container, thường tồn tại suốt vòng đời container. Với container thông thường, **không có thao tác Docker CLI đơn giản được hỗ trợ để bỏ riêng mount rồi hiện lại file cũ ngay trong cùng container**. Hướng thực tế là sửa cấu hình `docker run`/Compose rồi **tạo lại container** không có mount đó hoặc dùng target mount khác.

Không thử `umount` trong container production hoặc cấp `--privileged` chỉ để “hiện lại” file. Việc thao tác mount namespace ở cấp thấp có rủi ro và không thay thế cách quản lý cấu hình Docker đúng.

### 2.2. Đường dẫn trong mount có ý nghĩa tuyệt đối

Khi bind thư mục vào `/app/config`, **toàn bộ target directory** được phủ. Khi chỉ bind một file vào `/app/config/default.conf`, thông thường **chỉ target file đó** được phủ; các file khác trong cùng thư mục vẫn nhìn thấy nội dung image.

Khi mount tmpfs lên `/var/cache/myapp`, nội dung cũ dưới thư mục này bị che cho dù file trong image được tạo ở `RUN` hay `COPY`. Không có ưu tiên “file trong image luôn thắng”.

## 3. Chuẩn bị bài lab kiểm chứng độc lập

### 3.1. Tạo Dockerfile với các file gốc dễ nhận biết

Trong **một thư mục mới, trống** chỉ dành cho bài lab, tạo file `Dockerfile`:

```dockerfile
FROM busybox:1.36

RUN mkdir -p /app/config /app/public /var/cache/myapp \
    && printf 'mode=image\n' > /app/config/default.conf \
    && printf 'feature=image\n' > /app/config/feature.flags \
    && printf 'page=image\n' > /app/public/index.html \
    && printf 'bootstrap=image\n' > /var/cache/myapp/bootstrap.txt

CMD ["sh"]
```

Tạo image:

```bash
docker build -t shadow-lab:1 .
```

Kiểm tra **trước khi có bất kỳ mount nào**:

```bash
docker run --rm shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags; cat /app/public/index.html'
```

Kết quả kỳ vọng:

```text
mode=image
feature=image
page=image
```

Nếu chưa thấy ba dòng trên, kiểm tra Dockerfile, lệnh build và image tag trước khi làm tiếp. Tất cả thí nghiệm sau giả định `shadow-lab:1` thực sự chứa các file này.

### 3.2. Chuẩn bị hai thư mục host riêng

Trong **cùng thư mục chứa Dockerfile**, chạy:

```bash
mkdir -p ./shadow-lab-host/config
mkdir -p ./shadow-lab-host/empty
printf 'mode=host\n' > ./shadow-lab-host/config/override.conf

# Xem file trên host trước khi mount.
ls -la ./shadow-lab-host/config
ls -la ./shadow-lab-host/empty
```

Thư mục `config` có một file `override.conf`; thư mục `empty` rỗng. Ta cố ý đặt chúng **ngoài `/app` của image** để kiểm tra sự khác biệt giữa dữ liệu đóng gói và dữ liệu bên ngoài.

**Lưu ý vị trí host:** `$(pwd)` mở rộng thành đường dẫn tuyệt đối trong Bash. Bind mount thực tế lấy dữ liệu từ filesystem **của Docker daemon host**, không nhất thiết là máy chạy CLI nếu Docker context trỏ tới Engine từ xa. Docker Desktop dùng cơ chế chia sẻ file giữa host và Linux VM; phải có quyền chia sẻ thư mục tương ứng.

## 4. Thí nghiệm 1 — Bind mount thư mục có nội dung che cả thư mục image

Chạy container **không có mount**, xác nhận file gốc:

```bash
docker run --rm shadow-lab:1 sh -c \
  'ls -1 /app/config; cat /app/config/default.conf'
```

Kết quả dự kiến:

```text
default.conf
feature.flags
mode=image
```

Sau đó chạy container với bind mount từ host:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config,readonly" \
  shadow-lab:1 sh -c \
  'ls -1 /app/config; cat /app/config/override.conf; test ! -e /app/config/default.conf && echo image-default-hidden'
```

Kết quả dự kiến:

```text
override.conf
mode=host
image-default-hidden
```

Hãy chú ý:

- `/app/config/default.conf` không xuất hiện, **không phải vì file đã bị xóa khỏi image**.
- `/app/config/feature.flags` cũng bị che, dù tên nó khác `override.conf`; Docker không kết hợp danh sách file.
- `readonly` làm mount chỉ đọc từ góc nhìn container, **không làm file image hiện lại**.
- Không có bước `COPY` từ host vào image; container đang đọc trực tiếp source mount.

Chạy lại **không có mount**:

```bash
docker run --rm shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags'
```

Kết quả lại là `mode=image` và `feature=image`. Đây là bằng chứng image **không bị thay đổi** bởi việc tạo một container có bind mount.

### 4.1. Hậu quả thực tế: cấu hình trong image không còn hiệu lực

Giả sử ứng dụng đọc `/app/config/default.conf` khi khởi động. Đội vận hành gắn thư mục `/srv/config` vào `/app/config`, nhưng thư mục đó chỉ có `production.conf`. Ứng dụng vẫn có thể lỗi vì `default.conf` bị che. Không thể dựa vào `COPY default.conf /app/config/` trong Dockerfile để “chèn thêm” file này vào một thư mục host đã mount.

Các lựa chọn đúng tùy thiết kế: cung cấp đủ file cần thiết ở host, mount **đúng một file** thay vì cả thư mục, dùng một path cấu hình riêng hoặc để ứng dụng đọc các nguồn cấu hình tách biệt.

## 5. Thí nghiệm 2 — Bind mount thư mục rỗng và file riêng

### 5.1. Mount thư mục rỗng không có nghĩa “giữ nội dung mặc định”

Trong image, `/app/public/index.html` đã có sẵn. Thử gắn thư mục host rỗng:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/empty,target=/app/public,readonly" \
  shadow-lab:1 sh -c \
  'ls -la /app/public; test ! -e /app/public/index.html && echo html-hidden'
```

Kết quả quan trọng là `html-hidden`. Docker **không** copy `index.html` từ image ra thư mục host rỗng. Một web server dùng path này có thể trả HTTP 404 hoặc báo “file not found”, dù image đã build đủ assets.

Bạn có thể **sửa bằng cách thay đổi vị trí mount**, ví dụ chỉ bind các assets cần bổ sung vào một thư mục riêng khác, hoặc bỏ bind mount ở môi trường không cần override nội dung đã đóng gói.

### 5.2. Chỉ mount một file khi chỉ muốn thay một cấu hình

Nếu mục tiêu là thay **duy nhất** `/app/config/default.conf`, tránh mount cả thư mục `/app/config`. Dùng một bind mount nguồn là **file host đã tồn tại**:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config/override.conf,target=/app/config/default.conf,readonly" \
  shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags'
```

Kết quả:

```text
mode=host
feature=image
```

Trong trường hợp này, chỉ file `default.conf` được phủ bởi bind mount; **file cùng cấp** `feature.flags` từ image vẫn có mặt.

Việc mount file yêu cầu **source thực sự là file** trên host. Nếu bạn dùng dạng `-v /host/path/missing.conf:/app/config/default.conf` mà source không tồn tại, Docker có thể tự tạo **thư mục** ở source và sau đó báo lỗi sai kiểu file/thư mục. Với `--mount type=bind`, mặc định Docker thường báo lỗi khi source chưa tồn tại, giúp phát hiện cấu hình thiếu sớm.

### 5.3. Cẩn trọng với file trong thư mục có mount cha

Nếu đã bind cả `/app/config` từ host và cố mount thêm một file lên `/app/config/default.conf`, bạn đang thiết lập **các mount lồng nhau**. Khả năng áp dụng, quyền, tính di động và thứ tự mount cần được kiểm tra với runtime cụ thể. Cách thiết kế dễ hiểu hơn là **chọn một phương án override nhất quán**, tránh phụ thuộc vào các lớp mount chồng nhau khó chẩn đoán.

## 6. Thí nghiệm 3 — tmpfs cũng che nội dung image

`tmpfs` là filesystem tạm do kernel Linux cung cấp. Nó phù hợp cache hoặc file trung gian **không cần giữ sau khi container stop**. Khi gắn tmpfs lên đường dẫn đã chứa file trong image, những file cũ cũng bị che, tương tự bind mount; tmpfs **không tự nhận bản sao nội dung từ image**.

Image demo chứa `/var/cache/myapp/bootstrap.txt` với nội dung `bootstrap=image`. Kiểm tra:

```bash
docker run --rm shadow-lab:1 cat /var/cache/myapp/bootstrap.txt
```

Sau đó mount tmpfs lên đúng thư mục này:

```bash
docker run --rm \
  --mount type=tmpfs,target=/var/cache/myapp,tmpfs-size=16777216 \
  shadow-lab:1 sh -c \
  'test ! -e /var/cache/myapp/bootstrap.txt && echo bootstrap-hidden; printf "temporary\n" > /var/cache/myapp/session.txt; cat /var/cache/myapp/session.txt'
```

Kết quả:

```text
bootstrap-hidden
temporary
```

Sau khi container kết thúc, tmpfs đó không phải dữ liệu persistent. Nếu chạy lại image không có mount, `bootstrap.txt` lại xuất hiện; nếu chạy với tmpfs mới, `session.txt` cũ không tồn tại.

**Khác biệt cần nhớ:**

| Vấn đề | Bind mount | tmpfs |
| --- | --- | --- |
| Nguồn | File/thư mục trên Docker daemon host | Filesystem tạm trong bộ nhớ của host |
| Che file ở cùng target trong image? | Có | Có |
| Tự copy file trong image vào mount rỗng? | Không | Không |
| Sau xóa container | File host còn nếu không bị xóa riêng | Dữ liệu tmpfs mất |
| Tồn tại qua stop/start cùng container | File host thường còn | **Không**; tmpfs bị tạo lại rỗng |
| Dùng cho | Source, cấu hình, dữ liệu host | Cache tạm, scratch data, file ngắn hạn |
| Quyền và rủi ro | Có thể sửa/xóa file của host | Tiêu thụ memory/cgroup; có thể có swap tùy host |

Không dùng tmpfs cho **file cấu hình mặc định bắt buộc phải có** nếu không có bước khởi tạo lại được kiểm chứng. Nếu cần một thư mục tạm không chứa nội dung từ image, hãy chọn path riêng như `/run/myapp-cache` thay vì mount lên thư mục chứa seed/config đã đóng gói.

### 6.1. tmpfs không phải lời cam kết dữ liệu tuyệt đối không chạm đĩa

Docker dùng tmpfs của Linux; tùy cấu hình hệ thống, các trang bộ nhớ có thể được **swap** ra storage. Dữ liệu tmpfs tính vào bộ nhớ sử dụng của workload và chịu giới hạn size/memory phù hợp. Với credential nhạy cảm, phải quản lý quyền, vòng đời, swap policy và cơ chế secret thay vì chỉ dựa vào tên gọi “in-memory”.

## 7. Đối chiếu với volume: ngoại lệ copy-up khi volume còn rỗng

Điểm dễ nhầm là **volume** cũng có thể che dữ liệu image, nhưng Docker có một hành vi đặc biệt: khi gắn một **volume rỗng** vào thư mục đã có nội dung trong image, Docker mặc định có thể **sao chép nội dung ban đầu** từ thư mục trong image **vào volume**. Tính năng này gọi là *volume population* hoặc *copy-up* trong nhiều tài liệu.

**Bind mount và tmpfs không có cơ chế copy-up mặc định như thế.**

### 7.1. Volume mới, mặc định copy file image vào volume

```bash
docker volume create shadow-lab-vol-copy

docker run --rm \
  --mount type=volume,source=shadow-lab-vol-copy,target=/app/config \
  shadow-lab:1 sh -c \
  'cat /app/config/default.conf; cat /app/config/feature.flags'
```

Kết quả dự kiến:

```text
mode=image
feature=image
```

Điều này **không có nghĩa mount đã hợp nhất hai thư mục**. Docker đã **copy file từ image vào volume rỗng trước khi ứng dụng đọc**. Có thể xác minh volume sau khi container ban đầu đã bị xóa:

```bash
docker run --rm \
  --mount type=volume,source=shadow-lab-vol-copy,target=/data \
  busybox:1.36 cat /data/default.conf
```

Nếu thay đổi nội dung volume ở lần chạy tiếp theo, file trong volume **không tự đồng bộ** theo phiên bản file mới của image. Copy-up không phải hệ thống cập nhật cấu hình hai chiều.

### 7.2. Dùng volume-nocopy để không khởi tạo dữ liệu

Tạo **một volume rỗng khác**:

```bash
docker volume create shadow-lab-vol-nocopy

docker run --rm \
  --mount type=volume,source=shadow-lab-vol-nocopy,target=/app/config,volume-nocopy \
  shadow-lab:1 sh -c \
  'test ! -e /app/config/default.conf && echo no-initial-copy'
```

Kết quả là `no-initial-copy`. Lúc này volume rỗng che các file image và Docker đã được yêu cầu **không copy** dữ liệu vào volume. Điều này tương tự kết quả “không thấy file” khi bind một thư mục rỗng, nhưng bản chất lifecycle của volume khác bind mount.

### 7.3. Volume đã có nội dung sẽ che file image

Tạo volume thứ ba, **đổ dữ liệu vào volume trước khi gắn lên `/app/config`**:

```bash
docker volume create shadow-lab-vol-populated
docker run --rm \
  --mount type=volume,source=shadow-lab-vol-populated,target=/data \
  busybox:1.36 sh -c 'printf "from-volume\n" > /data/volume.conf'

docker run --rm \
  --mount type=volume,source=shadow-lab-vol-populated,target=/app/config \
  shadow-lab:1 sh -c \
  'cat /app/config/volume.conf; test ! -e /app/config/default.conf && echo image-hidden-by-volume'
```

Kết quả:

```text
from-volume
image-hidden-by-volume
```

Volume đã có nội dung nên Docker không lấy file image để đổ thêm vào. Đây là nguyên nhân phổ biến của hiện tượng **“nâng version image rồi nhưng file config trong volume vẫn là bản cũ”**: path mount đang dùng dữ liệu đã persistent, không phải nội dung mới của image.

**Dọn ba volume bài lab khi đã chắc chắn không còn cần dữ liệu:**

```bash
docker volume rm shadow-lab-vol-copy shadow-lab-vol-nocopy shadow-lab-vol-populated
```

Không chạy `docker volume prune` để dọn ví dụ này, vì nó có thể tác động những volume không liên quan trên một Docker host dùng chung.

## 8. Tại sao nâng cấp image không đổi nội dung đang bị mount che?

Xét hai lần phát hành:

```text
Image v1: /app/config/default.conf = mode=v1
Image v2: /app/config/default.conf = mode=v2

Runtime:
  Bind mount source ./config       -> /app/config
  HOẶC existing named volume data  -> /app/config

Ứng dụng nhìn thấy:
  Dữ liệu của bind mount / volume
  KHÔNG tự chuyển sang mode=v2
```

Thay `FROM`, `COPY` hoặc nội dung file trong Dockerfile rồi build lại chỉ thay **image**. Nếu runtime vẫn gắn dữ liệu từ host/volume vào cùng path, file mới trong image **tiếp tục bị che**. Các lệnh `docker restart` hoặc `docker compose restart` không tự giải quyết được vấn đề: chúng không thay nguồn mount.

Các cách triển khai an toàn hơn:

1. **Cấu hình host có vòng đời riêng:** cung cấp version file cấu hình phù hợp ở source bind mount, review trước khi deploy.
2. **Tách đường dẫn:** để default templates bất biến trong image ở `/opt/app/defaults`, mount override vào `/etc/app/overrides`, cho ứng dụng hợp nhất cấu hình theo thứ tự ưu tiên được thiết kế rõ ràng.
3. **Chỉ mount một file cụ thể** khi không muốn che cả thư mục.
4. **Migration/copy có kiểm soát:** nếu dữ liệu bắt buộc nằm trong volume, dùng quy trình khởi tạo/migration có version và backup; không xóa volume production để “lấy file mới từ image”.
5. **Dữ liệu tạm:** mount tmpfs tại một thư mục cache thực sự không yêu cầu seed, hoặc tạo lại seed bằng logic startup trước khi ứng dụng sử dụng.

Không đề xuất dùng `docker volume rm` hay `docker compose down -v` làm cách sửa mặc định. Chúng có thể làm mất dữ liệu persistent thực tế của ứng dụng.

## 9. Chẩn đoán: file bị che hay chưa bao giờ có trong image?

Trước khi thay Dockerfile hoặc xóa storage, cần trả lời **hai câu hỏi**:

1. File có thật trong image/build output trước khi container áp dụng mount không?
2. Có mount nào phủ đúng path file hoặc thư mục cha của nó không?

### 9.1. So sánh cùng image, có và không có mount

Đọc dữ liệu **không có mount**:

```bash
docker run --rm shadow-lab:1 sh -c \
  'ls -la /app/config; cat /app/config/default.conf'
```

Đọc dữ liệu **có mount**:

```bash
docker run --rm \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config" \
  shadow-lab:1 sh -c \
  'ls -la /app/config; test ! -e /app/config/default.conf && echo hidden'
```

Nếu file có ở lần thứ nhất, mất ở lần thứ hai, **mount là nguyên nhân cần điều tra trước**. Nếu file đều không có, cần kiểm tra Dockerfile, `.dockerignore`, build context, multi-stage copy và image tag có đúng bản dựng không.

### 9.2. Inspect container để thấy mount thực tế

Tạo một container chạy đủ lâu để inspect:

```bash
docker run -d --name shadow-lab-mounted \
  --mount "type=bind,source=$(pwd)/shadow-lab-host/config,target=/app/config,readonly" \
  shadow-lab:1 sleep 3600

docker inspect --format '{{json .Mounts}}' shadow-lab-mounted
docker exec shadow-lab-mounted ls -la /app/config
docker rm -f shadow-lab-mounted
```

Đọc các trường trong `.Mounts`:

| Trường | Cách hiểu |
| --- | --- |
| `Type` | `bind`, `volume` hoặc `tmpfs` |
| `Source` | Đường dẫn host hoặc vị trí/nguồn do Docker cung cấp tùy loại |
| `Destination` | Đường dẫn trong container bị mount phủ |
| `RW` | Mount có cho container ghi không |
| `Name` | Với volume, giúp biết nguồn là volume nào |

Ví dụ khi `Destination=/app/config`, bất kỳ path nào bên dưới như `/app/config/default.conf` đều chịu tác động. Một lệnh `docker inspect` có thể cho thấy **nhiều mount**; cần xem cả mount đè lên thư mục cha.

Không coi `docker diff` là công cụ khôi phục nội dung bị che: nó chủ yếu cho thấy thay đổi ở writable layer, **không đại diện đầy đủ cho dữ liệu của bind mount, volume hoặc tmpfs**.

### 9.3. Lấy lại file gốc từ image bằng container không gắn mount

Nếu cần tham khảo lại file mặc định trong image mà không chạm vào dữ liệu host/volume:

```bash
# Tạo container CHƯA chạy và KHÔNG gắn mount.
docker create --name shadow-lab-image-reader shadow-lab:1

# Lấy file trong filesystem của container đó ra thư mục lab ở host.
docker cp shadow-lab-image-reader:/app/config/default.conf \
  ./shadow-lab-original-default.conf

cat ./shadow-lab-original-default.conf
docker rm shadow-lab-image-reader
```

`docker cp` có thể đọc file từ container không chạy. Lưu ý cách này chỉ lấy **nội dung đang có trong image/container được tạo mới**, không tự lấy lại những thay đổi chỉ từng tồn tại trong writable layer của một container khác đã bị xóa.

**Không cố sửa dữ liệu đã mount che bằng cách `docker cp` vào chính target rồi cho rằng image đã đổi**; có thể bạn đang thay đổi nguồn mount hoặc gặp lỗi quyền. Để thay image, sửa Dockerfile/source và build lại; để sửa external configuration, sửa đúng nguồn host/volume theo quy trình được phép.

## 10. Docker Compose: mount che file xuất hiện lúc up service

Trong Compose, `volumes` và `tmpfs` cũng áp dụng những nguyên tắc trên. Một cấu hình minh họa dùng image lab đã build:

```yaml
services:
  app:
    image: shadow-lab:1
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./shadow-lab-host/config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /var/cache/myapp:size=16m
```

Khi chạy `docker compose up -d`, `/app/config` hiện nội dung thư mục host, còn `/var/cache/myapp` hiện một tmpfs mới. **File `/app/config/default.conf` và `/var/cache/myapp/bootstrap.txt` từ image bị che**.

Thực hành, trong cùng thư mục lab có `compose.yaml` và thư mục source đã tạo ở mục 3:

```bash
docker compose config
docker compose up -d

docker compose exec app sh -c \
  'ls -la /app/config; ls -la /var/cache/myapp'

docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q app)"

# Dừng và xóa container/network lab, không dùng -v.
docker compose down
```

**Vì sao dùng `create_host_path: false`?** Trong Compose, short syntax bind mount có thể tự tạo thư mục nguồn còn thiếu để tương thích với hành vi cũ. Nếu source vốn phải chứa cấu hình quan trọng mà lại bị tự tạo rỗng, service có thể khởi động với file gốc bị che và báo thiếu file. Long syntax với `create_host_path: false` khiến lỗi nguồn thiếu được nhận ra sớm hơn.

Khi sửa cấu hình `volumes` hoặc `tmpfs`, cần **tạo lại service container** để áp dụng mount configuration mới. `docker compose restart` không cập nhật cấu hình tạo container; dùng lệnh `docker compose up -d` thích hợp sau khi review thay đổi.

### 10.1. Thiết kế Compose giảm rủi ro che file

Thay vì phủ toàn bộ `/app/config`, có thể chỉ bind file cấu hình:

```yaml
services:
  app:
    image: shadow-lab:1
    command: ["sleep", "3600"]
    volumes:
      - type: bind
        source: ./shadow-lab-host/config/override.conf
        target: /app/config/default.conf
        read_only: true
        bind:
          create_host_path: false
```

Lúc này `/app/config/default.conf` là file từ host, còn `/app/config/feature.flags` trong image vẫn nhìn thấy. Đây thường là lựa chọn dễ kiểm soát hơn nếu bạn chỉ muốn override một file.

## 11. Các lỗi điển hình và hướng khắc phục

| Hiện tượng | Vì sao xảy ra | Cần kiểm tra/làm gì |
| --- | --- | --- |
| Dockerfile đã `COPY` file nhưng container báo `No such file or directory` | Mount che đường dẫn file | So sánh chạy có/không mount, xem `docker inspect .Mounts` |
| Web server trả 404 sau khi bind `./public:/usr/share/nginx/html` | Host directory rỗng che `index.html` trong image | Kiểm tra source host; bỏ mount hoặc cung cấp đúng assets |
| `node_modules` có trong image nhưng chạy Compose báo thiếu package | Bind toàn bộ source host lên `/app` che `/app/node_modules` | Tách dependency path, dùng stage dev/volume phù hợp hoặc cài deps đúng môi trường; không xóa image vội |
| File config khác nhau giữa local và production | Môi trường này mount thư mục khác môi trường kia | So sánh `volumes`, bind source, file ownership và config merge |
| Mount host chỉ có một file, các file image khác cũng biến mất | Bind **directory** thay vì một file | Thay bằng file-level bind nếu chỉ override một file |
| `-v` biến source file không tồn tại thành thư mục | `-v` có thể tạo source directory tự động | Tạo file host trước; dùng `--mount type=bind` hoặc Compose `create_host_path: false` |
| Tmpfs mount khiến ứng dụng không tìm thấy seed/cache ban đầu | Tmpfs mới che thư mục chứa file seed trong image | Chọn path tmpfs khác hoặc khởi tạo dữ liệu trong tmpfs lúc startup |
| Named volume có nội dung cũ sau image upgrade | Volume persistent không tự cập nhật từ image mới | Quản lý migration/version hóa dữ liệu, không xóa volume đột ngột |
| Empty volume nhìn thấy file image trong lần gắn đầu tiên | Docker thực hiện default volume copy-up | Phân biệt volume với bind/tmpfs; dùng `volume-nocopy` nếu muốn rỗng |
| App bị `permission denied` sau khi mount | Quyền source host, UID/GID, SELinux, read-only | Kiểm tra ownership/permission và `RW`; không tắt bảo mật một cách tùy tiện |
| `docker restart` không làm file image hiện lại | Container vẫn giữ cùng mount configuration | Recreate không có mount hoặc điều chỉnh target |
| File quan trọng xuất hiện trong image dù runtime đang che | Mount không xóa file khỏi layers image | Với secret bị đóng gói nhầm, tạo image mới sạch, rotate secret và kiểm tra registry/cache |

### 11.1. Checklist chẩn đoán nhanh

1. Đọc log/stack trace để biết **đường dẫn file bị thiếu chính xác**.
2. Kiểm tra file có ở image không bằng container mới **không có mount**.
3. Kiểm tra `Mounts` của container đang lỗi: mount có phủ file hoặc thư mục cha không?
4. Kiểm tra **source host/volume/tmpfs**: đúng đường dẫn, đúng loại (file hay directory), có dữ liệu không?
5. Kiểm tra quyền đọc/ghi, non-root UID/GID, SELinux/AppArmor và trạng thái `readonly`.
6. Với volume, xác định nó **rỗng và mới** hay đã chứa dữ liệu cũ; có `volume-nocopy` không?
7. Sửa cấu hình theo mục đích: tách đường dẫn, bind một file, khởi tạo volume/migration hoặc bỏ mount.
8. Tạo lại container theo quy trình, kiểm tra lại chức năng và lập kế hoạch rollback. Không xóa dữ liệu nếu chưa có backup được xác minh.

## 12. An toàn dữ liệu, bảo mật và vận hành

**Che dữ liệu không đồng nghĩa xóa dữ liệu hay bảo vệ bí mật.** Nếu Dockerfile từng `COPY` private key hoặc mật khẩu vào một image layer, bind mount một file khác lên đường dẫn đó **không làm secret biến mất khỏi image được phân phối**. Người có quyền pull và phân tích layers vẫn có thể tìm được secret. Cần loại secret khỏi source/build, xây image mới sạch và thay/thu hồi credentials đã lộ.

**Bind mount mặc định có thể ghi vào host.** Một tiến trình trong container có quyền phù hợp có thể sửa/xóa file host trong nguồn mount, không chỉ đọc. Với cấu hình và source chỉ cần đọc, ưu tiên `readonly` và quyền truy cập tối thiểu. Tránh bind `/`, `/etc`, thư mục credential hoặc Docker socket vào container không tin cậy.

**Tmpfs không tự an toàn chỉ vì tạm thời.** Cấu hình memory/size, swap và quyền truy cập vẫn cần được kiểm soát. Không đặt dữ liệu cần khôi phục, log audit hoặc file upload lâu dài vào tmpfs. Với secret, dùng hệ quản lý secrets được thiết kế cho môi trường triển khai thay vì chỉ phụ thuộc tmpfs.

**Tính lặp lại của môi trường:** Nếu runtime phụ thuộc file host, source mount và nội dung cấu hình phải được quản lý cùng deploy manifest/Compose. Image giống nhau trên hai host không bảo đảm hành vi giống nhau khi bind nguồn khác nhau.

**Read-only không có nghĩa image thay đổi được:** Bind mount `readonly` ngăn ghi vào mount từ container, nhưng file image dưới target vẫn bị che. Nếu ứng dụng cần ghi cache, mount tmpfs vào đúng **thư mục chuyên dụng không chứa dữ liệu seed bắt buộc** và đặt giới hạn tài nguyên.

## 13. Bài tập tổng hợp và câu hỏi tự đánh giá

### 13.1. Bài tập thực hành

1. Tạo image `shadow-lab:1` và ghi lại nội dung các file dưới `/app/config`, `/app/public` và `/var/cache/myapp`.
2. Bind thư mục host chỉ có `override.conf` lên `/app/config`. Giải thích vì sao `default.conf` và `feature.flags` không nhìn thấy.
3. Bind **thư mục rỗng** lên `/app/public`. Xác nhận `index.html` bị che nhưng vẫn có trong một container tạo từ cùng image mà không có mount.
4. Chỉ bind file `override.conf` lên `/app/config/default.conf`. So sánh kết quả với bước 2 và lý giải vì sao `feature.flags` vẫn hiện.
5. Gắn tmpfs lên `/var/cache/myapp`, ghi một file trong tmpfs, tạo lại container và kiểm tra dữ liệu có còn hay không.
6. Tạo ba volume ở mục 7: volume mới mặc định, volume mới với `volume-nocopy`, và volume đã có dữ liệu. Ghi một bảng giải thích tại sao kết quả khác nhau.
7. Sử dụng `docker inspect --format '{{json .Mounts}}'` để xác định nguồn mount thực tế cho một container đang chạy.
8. Tạo Compose service bind toàn thư mục; sau đó sửa thành chỉ bind một file. Xác nhận file image còn lại hiển thị đúng sau khi recreate.

### 13.2. Câu hỏi suy luận

1. Vì sao nội dung file ở image không tự hợp nhất với file host khi bind một directory vào cùng path?
2. Mount có xóa file khỏi image layer không? Bạn có thể chứng minh điều này bằng cách nào?
3. Vì sao `-v ./empty:/app/public` có thể khiến web server mất file index dù Dockerfile đã copy nó?
4. Bind một **file** khác bind một **directory** như thế nào khi chỉ muốn thay `default.conf` nhưng vẫn giữ `feature.flags`?
5. Tại sao tmpfs cũng che nội dung image, và tại sao các file ghi trong đó không phải dữ liệu persistent?
6. Khi nào empty named volume có thể xuất hiện file từ image? `volume-nocopy` thay đổi hành vi nào?
7. Vì sao dùng một named volume cũ với image v2 không có nghĩa file mới trong image v2 sẽ tự được copy vào volume?
8. Khi Docker daemon nằm trên máy khác, source path của bind mount nằm ở máy nào?
9. Nếu đã mount một thư mục và service đang chạy, vì sao cách khắc phục phổ biến là recreate container thay vì sửa image?
10. Một private key trong image được bind một file khác lên để “che đi”. Nó có còn là rủi ro bảo mật không? Vì sao?

### 13.3. Dọn tài nguyên đúng phạm vi lab

Sau khi đã dừng đúng Compose project và container bài thực hành, chỉ xóa các đối tượng **do bài lab tạo**:

```bash
docker rm -f shadow-lab-mounted shadow-lab-image-reader
docker volume rm shadow-lab-vol-copy shadow-lab-vol-nocopy shadow-lab-vol-populated
docker image rm shadow-lab:1
```

Nếu đã xóa chúng ở từng mục trước hoặc bỏ qua vài bài lab, Docker có thể trả “No such container/volume” hoặc “No such image”; đó không có nghĩa cần xóa thêm dữ liệu khác. Thư mục `./shadow-lab-host` và file `./shadow-lab-original-default.conf` được tạo trên host chỉ nên xóa thủ công khi chắc chắn không còn cần. **Không chạy `docker volume prune` hoặc `docker system prune` trên host dùng chung để dọn bài tập.**

## Tài liệu tham khảo

- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind-mounting over existing data, `--mount`/`-v`, nguồn host và `readonly`.
- [Docker Docs — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): mounting over existing data, tmpfs lifecycle, memory/swap và giới hạn.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): volume đã có dữ liệu che file image, volume rỗng được copy-up và `volume-nocopy`.
- [Docker Docs — Storage overview](https://docs.docker.com/engine/storage/): root filesystem và các loại mount được Docker hỗ trợ.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): trường `Mounts` và cấu hình container.
- [Docker CLI — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): lấy file từ container đang chạy hoặc đã dừng.
- [Docker Compose — Container specification](https://docs.docker.com/reference/compose-file/container-spec/): long syntax `volumes`, `bind.create_host_path` và `tmpfs`.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): các file được đưa vào image qua `COPY` và `RUN`.
