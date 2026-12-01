# Đọc lịch sử lớp bằng `docker history`

## 1. Vì sao cần đọc lịch sử của Docker image?

Một Docker image không chỉ là thư mục chứa chương trình. Image còn chứa các **lớp filesystem** và **metadata** mô tả cách chạy ứng dụng: chương trình mặc định, biến môi trường, thư mục làm việc, người dùng và những thông tin cấu hình khác. Khi build image từ Dockerfile, builder ghi lại một phần lịch sử các thao tác đã tạo nên image.

Lệnh **`docker history`** giúp đọc lịch sử này để trả lời những câu hỏi thực tế:

- Image được tạo từ những bước nào và bước nào thêm nhiều dữ liệu?
- Có lệnh `RUN` nào tạo file rồi bị xóa ở bước sau, khiến image vẫn giữ dung lượng không cần thiết?
- Image có các bản ghi cấu hình như `ENV`, `CMD` hay `ENTRYPOINT` không?
- Bản image hiện tại có những dấu vết build nào cần kiểm tra khi debug hoặc rà soát bảo mật?
- Vì sao số dòng trong history không bằng số filesystem layer mà image thực sự chứa?

Đây là một kỹ năng nền tảng khi tối ưu Dockerfile, phân tích BuildKit, đánh giá image trước khi push lên registry và điều tra lỗi vận hành. Tuy nhiên, **`docker history` không phải nhật ký build đầy đủ, không cho biết mọi file trong layer và không thay thế công cụ quét bảo mật**.

```mermaid
flowchart TD
    A["Dockerfile + build context"] --> B["Docker builder (thường là BuildKit)"]
    B --> C["Image: cấu hình + filesystem layers"]
    C --> D["docker history IMAGE"]
    C --> E["docker image inspect IMAGE"]
    C --> F["docker run IMAGE"]
    D --> G["Lịch sử các bước / created by / size"]
    E --> H["Metadata, RootFS diff IDs, cấu hình"]
    F --> I["Container có tiến trình và writable layer"]
```

## 2. Phân biệt bản ghi lịch sử và filesystem layer

Trước khi đọc kết quả, cần hiểu hai khái niệm có liên quan nhưng không đồng nhất.

**Filesystem layer** là một tập thay đổi filesystem của image: tệp được thêm, thay thế hoặc đánh dấu xóa so với các lớp trước. Các lớp thường được sử dụng theo mô hình chỉ đọc khi tạo container. Container có thể có thêm một lớp ghi riêng; lớp ghi này **không trở thành lịch sử của image gốc**.

**History entry** là một bản ghi về thao tác hoặc chỉ thị khi tạo image. Một số chỉ thị làm thay đổi filesystem; một số chỉ ghi metadata. Ví dụ:

| Chỉ thị Dockerfile | Tác động điển hình | Có thể xuất hiện trong history? |
|---|---|---|
| `RUN apk add ...` | Cài package, thay đổi filesystem | Có, thường tạo filesystem layer có dữ liệu |
| `COPY app /app` | Thêm tệp vào image | Có, thường tạo filesystem layer |
| `ENV APP_MODE=prod` | Thay đổi cấu hình môi trường mặc định | Có, thường có `SIZE=0B` |
| `CMD ["app"]` | Thay đổi lệnh mặc định | Có, thường có `SIZE=0B` |
| `ENTRYPOINT ["app"]` | Thay đổi executable khởi động mặc định | Có, thường có `SIZE=0B` |
| `WORKDIR /app` | Thiết lập thư mục làm việc; có thể cần tạo thư mục | Có; kích thước phụ thuộc hiệu ứng filesystem |

**Không áp dụng quy tắc “mỗi dòng Dockerfile = một filesystem layer có dữ liệu”.** BuildKit, Dockerfile frontend, cách xuất image và nội dung từng bước có thể khiến nhiều history entry có kích thước bằng 0 hoặc không tương ứng với một filesystem diff độc lập. Một `RUN` cũng có thể báo kích thước rất nhỏ nếu cuối bước không để lại thay đổi đáng kể.

Lịch sử image OCI/Docker còn có thể chứa các bản ghi từ **base image**. Vì thế khi xem history của image ứng dụng, ta sẽ gặp các bước xây dựng image nền mà mình không viết trong Dockerfile hiện tại.

## 3. Cú pháp và các tùy chọn quan trọng

```text
docker history [OPTIONS] IMAGE
```

Lệnh đầy đủ thường gặp:

```bash
docker history alpine:3.20
docker image history alpine:3.20
```

`docker image history` là cách gọi qua nhóm lệnh quản lý image. `IMAGE` có thể là tên/tag, image ID hoặc tham chiếu image phù hợp mà daemon Docker hiện tại nhận diện được. Nếu image chưa có trong image store của daemon đang kết nối, cần pull hoặc build image trước.

| Tùy chọn | Tác dụng | Khi nào hữu ích? |
|---|---|---|
| `--no-trunc` | Không cắt ngắn các giá trị dài được hiển thị, đặc biệt `CREATED BY` | Đọc lệnh build đầy đủ để điều tra |
| `--human=false` | Hiển thị các giá trị kích thước theo định dạng máy thay vì đơn vị dễ đọc | Đối chiếu hoặc xử lý kích thước có cấu trúc |
| `--format` | Tự chọn cột và định dạng kết quả bằng Go template | Lọc thông tin cần đọc trong báo cáo |
| `--quiet` hoặc `-q` | Chỉ in các giá trị ID của history ở dạng rút gọn | Tác vụ lọc/scripting; lưu ý ID có thể là `<missing>` |
| `--help` | Hiển thị các tham số Docker CLI hiện hỗ trợ | Kiểm tra trên phiên bản đang dùng |

Ví dụ:

```bash
docker history --no-trunc alpine:3.20
docker history --human=false alpine:3.20
docker history --format '{{.ID}} | {{.CreatedBy}} | {{.Size}}' alpine:3.20
```

Kết quả của `--format` chịu ảnh hưởng bởi các trường template được Docker CLI hỗ trợ trên phiên bản đang dùng. Những trường thường dùng là `.ID`, `.CreatedBy`, `.CreatedSince`, `.CreatedAt`, `.Size` và `.Comment`.

**Lưu ý:** Đừng sao chép giá trị `IMAGE` ở cột kết quả `docker history` và mặc định coi đó là **digest của từng filesystem layer**. Lệnh history được thiết kế để đọc các bản ghi lịch sử; cấu trúc RootFS diff IDs cần xem từ metadata image.

## 4. Đọc từng cột trong kết quả `docker history`

Ví dụ một kết quả **minh họa**, không phải output đã thực thi:

```text
IMAGE          CREATED         CREATED BY                         SIZE      COMMENT
ab12cd34ef56   2 minutes ago   CMD ["cat" "/demo/message.txt"]      0B        buildkit.dockerfile.v0
<missing>      2 minutes ago   ENV APP_NAME=history-lab            0B        buildkit.dockerfile.v0
<missing>      2 minutes ago   RUN /bin/sh -c rm /demo/temp.dat    120B      buildkit.dockerfile.v0
<missing>      2 minutes ago   RUN /bin/sh -c dd if=...            1.05MB    buildkit.dockerfile.v0
<missing>      2 minutes ago   COPY message.txt /demo/...         31B       buildkit.dockerfile.v0
...
```

Không phải mọi Docker Engine/BuildKit sẽ in đúng văn bản, kích thước, thứ tự các bước trung gian hoặc `COMMENT` như ví dụ. Ý nghĩa các cột là:

### 4.1. `IMAGE`

Hiển thị ID liên quan tới bản ghi lịch sử. Nhiều dòng có thể là `<missing>` vì image format và cơ chế build hiện đại không nhất thiết lưu một **image trung gian có thể tham chiếu được** cho từng bước. `<missing>` **không tự nó có nghĩa image hỏng, thiếu layer hoặc lỗi build**.

ID xuất hiện ở cột này **không phải** là danh sách `sha256` của các filesystem diff layer. Để xem danh sách diff IDs, sử dụng `docker image inspect` ở phần sau.

### 4.2. `CREATED`

Mốc tạo bản ghi, thường in tương đối như `2 minutes ago` hoặc `3 weeks ago`. Đây là metadata về quá trình xây dựng image hoặc image nền; nó không chứng minh mã nguồn được commit hoặc release đúng vào thời điểm đó. Với image tái lập hoặc có metadata thời gian cố định, không nên dùng cột này làm nguồn thời gian audit duy nhất.

### 4.3. `CREATED BY`

Cột có giá trị chẩn đoán lớn nhất: cho biết một dạng biểu diễn lệnh/chỉ thị dẫn tới bản ghi lịch sử.

Ví dụ có thể thấy:

```text
RUN /bin/sh -c apk add --no-cache ca-certificates # buildkit
COPY ./app /app # buildkit
CMD ["/app/server"]
ENV APP_ENV=production
```

Chuỗi hiển thị là thông tin builder lưu vào history, **không phải bản sao bảo đảm nguyên văn của Dockerfile**. Legacy builder có thể dùng tiền tố `/bin/sh -c #(nop) ...`, còn BuildKit có thể hiển thị hậu tố hoặc comment khác. Các lệnh bị rút gọn ở mặc định, nên khi điều tra hãy dùng `--no-trunc` trước khi kết luận.

### 4.4. `SIZE`

Ước lượng lượng dữ liệu filesystem gắn với bước history như Docker hiển thị. Chỉ thị metadata như `ENV` và `CMD` thường có kích thước 0B. Một `RUN` tạo hoặc sao chép dữ liệu có thể có kích thước lớn hơn.

Không nên **cộng `SIZE` của tất cả dòng rồi coi đó là số byte thực tế mà image chiếm trên đĩa hoặc dung lượng tải từ registry**, bởi dữ liệu có thể được nén khi phân phối, được chia sẻ giữa image và được Docker lưu theo cấu trúc riêng. Để xem phần dung lượng chia sẻ và có thể thu hồi, dùng `docker system df -v`.

### 4.5. `COMMENT`

Đây là thông tin bổ sung do cơ chế build hoặc tác giả image cung cấp, nếu có. Các giá trị như `buildkit.dockerfile.v0` chỉ phản ánh metadata của builder/frontend; không khẳng định mọi quy trình build hoặc nguồn gốc của image là an toàn.

## 5. Thực hành xây image để đọc lịch sử

Bài thực hành cố tình tạo rồi xóa một file lớn để quan sát tác động của **nhiều lớp filesystem**. Chỉ dùng file dữ liệu minh họa; không đưa token, mật khẩu hoặc dữ liệu bí mật vào build context.

Chuẩn bị Docker Engine/CLI đang hoạt động và khả năng tải image `alpine:3.20` nếu chưa có sẵn. Tạo thư mục `history-lab` với hai file:

```text
history-lab/
├── Dockerfile
└── message.txt
```

Nội dung `message.txt`:

```text
Hello from Docker image layers
```

Nội dung `Dockerfile`:

```dockerfile
FROM alpine:3.20

WORKDIR /demo
COPY message.txt /demo/message.txt

# Tạo khoảng 1 MiB dữ liệu tạm trong một lớp.
RUN dd if=/dev/urandom of=/demo/temp.dat bs=1M count=1

# Xóa file đó ở lớp filesystem tiếp theo.
RUN rm /demo/temp.dat

ENV APP_NAME=history-lab
CMD ["cat", "/demo/message.txt"]
```

Các lệnh được chạy tại thư mục chứa Dockerfile:

```bash
docker build -t demo/history-lab:1 .
docker run --rm demo/history-lab:1
docker history demo/history-lab:1
```

Kết quả lệnh `docker run` dự kiến:

```text
Hello from Docker image layers
```

Sau khi build, kiểm tra trong history theo hướng **trên xuống dưới**, thường là từ bản ghi mới nhất tới các bản ghi cũ hơn của image nền:

1. Dòng `CMD` và `ENV` gần phía trên, chủ yếu là metadata, thường `SIZE=0B`.
2. Dòng `RUN rm /demo/temp.dat`, có thể có thay đổi filesystem nhỏ do đánh dấu xóa.
3. Dòng `RUN dd ...`, có thay đổi filesystem khoảng 1 MiB vì đã tạo file.
4. Dòng `COPY message.txt ...`, thêm nội dung message với kích thước nhỏ.
5. Dòng `WORKDIR` và các bước còn lại từ `alpine:3.20` nằm thấp hơn; việc tạo thư mục có thể ảnh hưởng filesystem.

Vị trí và câu chữ cụ thể có thể khác nhau theo Dockerfile frontend, BuildKit và base image. Hãy tìm thông tin **có ý nghĩa**, không cố đối chiếu từng ký tự với output minh họa.

### 5.1. Dùng `--no-trunc` để thấy đầy đủ lệnh

```bash
docker history --no-trunc demo/history-lab:1
```

Mặc định bảng history có thể rút gọn `CREATED BY` thành chuỗi kết thúc bằng `...`. `--no-trunc` giúp xem lệnh thực tế rõ hơn, đặc biệt với `RUN` dài hoặc có nhiều thao tác nối bằng `&&`.

Điều này **không khôi phục** đoạn Dockerfile đã bị builder chuẩn hóa hoặc bị mất trong quá trình tạo image. Nếu cần kiểm toán đầy đủ, phải kết hợp source Dockerfile, bản ghi CI và provenance build được lưu độc lập.

### 5.2. Chỉ hiển thị các trường cần thiết

```bash
docker history \
  --format '{{.CreatedSince}} | {{.Size}} | {{.CreatedBy}}' \
  demo/history-lab:1
```

Cách format này thuận tiện khi muốn xem nhanh thao tác nào có `SIZE` lớn. Nếu cần phân tích bằng script, có thể chọn output ổn định hơn cho mục đích của mình, nhưng đừng phụ thuộc vào ký tự đặc biệt trong `CREATED BY` để suy ra loại layer.

Với PowerShell, có thể chạy trên **một dòng**:

```powershell
docker history --format '{{.CreatedSince}} | {{.Size}} | {{.CreatedBy}}' demo/history-lab:1
```

Các ví dụ xuống dòng bằng `\` là cú pháp tiếp dòng của shell POSIX; PowerShell không sử dụng dấu này theo cách tương đương.

### 5.3. Quan sát kích thước theo hai cách

```bash
docker image ls demo/history-lab
docker image inspect demo/history-lab:1 \
  --format 'ImageID={{.Id}} Size={{.Size}}'
docker system df -v
```

Đọc `docker image ls`/`image inspect` để biết thông tin image tổng thể; đọc `docker system df -v` khi cần xem dữ liệu **shared**, **unique** hoặc khả năng thu hồi theo cách Docker báo cáo. Kích thước ở `docker history` giúp truy nguyên từng bước, nhưng không phải công cụ đo độc lập mức sử dụng đĩa của tất cả layer.

## 6. Tạo file rồi xóa ở lớp sau: điều gì thực sự xảy ra?

Trong ví dụ, `RUN dd ...` thêm một file dữ liệu vào một layer. `RUN rm ...` ở bước tiếp theo tạo dấu hiệu rằng file không còn hiển thị trong kết quả filesystem cuối cùng. Tuy nhiên, **dữ liệu đã được ghi trong layer trước vẫn thuộc image**.

```mermaid
flowchart TB
    B["Base image"]
    C["Layer COPY: message.txt"]
    A["Layer RUN dd: temp.dat (~1 MiB)"]
    D["Layer RUN rm: đánh dấu xóa temp.dat"]
    F["Filesystem hợp nhất: không thấy temp.dat"]
    B --> C --> A --> D --> F
```

Ở góc nhìn container, file `/demo/temp.dat` đã biến mất:

```bash
docker run --rm demo/history-lab:1 sh -c \
  'test ! -e /demo/temp.dat && echo "temp.dat da duoc an"'
```

Nhưng vì image chứa layer đã tạo file trước đó, thao tác xóa ở layer sau **không thu hồi các byte của layer cũ**. Overlay/union filesystem tạo ra góc nhìn hợp nhất bằng cách áp dụng thêm một dấu xóa (whiteout) hoặc metadata tương ứng. Trong image đã xuất, nội dung của lớp trước vẫn có thể được phân tích bởi công cụ có quyền truy cập vào các lớp image.

Hệ quả quan trọng:

- **Tối ưu dung lượng:** Tệp tải về hoặc tạo tạm phải được xóa **trong cùng bước `RUN` mà nó được tạo**, nếu không cần xuất hiện trong image cuối.
- **Bảo mật:** Đưa secret vào image rồi `RUN rm` ở lớp sau **không bảo đảm secret được loại khỏi image**. Không sao chép secret vào build context/layer; nếu build cần secret, dùng cơ chế secret mount của BuildKit cùng quản lý khóa phù hợp.
- **Đọc history:** Kích thước của dòng xóa có thể rất nhỏ trong khi kích thước của dòng tạo file vẫn lớn. Đây là dấu hiệu cần điều tra khi image có dung lượng tăng bất thường.

### 6.1. Thử thiết kế lại bước build

Có thể trình bày lại Dockerfile với việc tạo/xóa file tạm trong **cùng một lệnh `RUN`**:

```dockerfile
FROM alpine:3.20

WORKDIR /demo
COPY message.txt /demo/message.txt

# Tạo rồi xóa trong cùng một bước, không để file tạm trong kết quả của bước.
RUN dd if=/dev/urandom of=/demo/temp.dat bs=1M count=1 \
    && rm /demo/temp.dat

ENV APP_NAME=history-lab
CMD ["cat", "/demo/message.txt"]
```

Lưu nội dung trên thành `Dockerfile.small` trong thư mục thực hành rồi build:

```bash
docker build -f Dockerfile.small -t demo/history-lab:small .
docker history demo/history-lab:small
docker image ls demo/history-lab
```

Ở bước `RUN` này, filesystem cuối bước không còn `temp.dat`, nên builder thường không tạo layer mang 1 MiB dữ liệu đã phát sinh tạm thời. Image cuối có thể nhỏ hơn rõ rệt so với phiên bản `:1`, dù tổng kích thước còn phụ thuộc base image, metadata và kết quả builder.

Đối với dự án thật, gộp mọi bước `RUN` thành một dòng khổng lồ không phải chiến lược tối ưu mặc định: còn phải cân nhắc **cache**, khả năng debug và cách phân tách dependency. Quy tắc quan trọng ở đây chỉ là **đừng tạo dữ liệu không cần thiết ở một layer rồi mới xóa trong layer sau**.

## 7. Vì sao history nhiều dòng nhưng RootFS có ít layer?

Lệnh `docker history` liệt kê các **bản ghi lịch sử**, bao gồm cả chỉ thị metadata. Trong khi đó, cấu hình image có thể cung cấp **danh sách diff IDs của filesystem layer** ở `RootFS.Layers`.

Thử:

```bash
docker image inspect demo/history-lab:1 \
  --format 'ImageID={{.Id}}'

docker image inspect demo/history-lab:1 \
  --format 'RootFS layers={{len .RootFS.Layers}}'

docker image inspect demo/history-lab:1 \
  --format '{{json .RootFS.Layers}}'
```

Mỗi giá trị `sha256:...` trong `RootFS.Layers` là **diff ID của nội dung layer chưa nén** theo metadata image, không phải `IMAGE` ID trong từng dòng `docker history` và cũng không nhất thiết trùng với digest của blob đã nén tải từ registry.

Ví dụ về cơ chế (không phải kết quả máy đang chạy):

```text
History entries:  CMD, ENV, RUN rm, RUN dd, COPY, WORKDIR, base...
RootFS diff IDs:  sha256:AAA..., sha256:BBB..., sha256:CCC..., ...
```

Không có quan hệ một-một bắt buộc giữa mọi dòng `history` và `RootFS.Layers`. Trong metadata OCI/Docker, một history entry có thể được đánh dấu **empty layer** (không tạo filesystem diff), vì vậy nó không đóng góp một mục mới vào RootFS layers. Các chỉ thị `ENV`, `CMD` là ví dụ thường gặp.

### 7.1. Những loại ID/digest cần phân biệt

| Giá trị | Ý nghĩa | Dùng cho việc gì? |
|---|---|---|
| Tag `demo/history-lab:1` | Tên tham chiếu cục bộ có thể được gắn lại cho image khác | Chạy/build/test thuận tiện |
| Image ID từ `docker image inspect` | ID định danh cấu hình image hiện tại | Nhận diện image cụ thể ở local daemon |
| `RootFS.Layers` / diff IDs | Digest của các filesystem layer **chưa nén** | Phân tích nội dung filesystem theo layer |
| Registry digest `repo@sha256:...` | Digest tham chiếu manifest hoặc image index, tùy tham chiếu | Pin bản phân phối từ registry |
| `IMAGE` trong `docker history` | Giá trị mà Docker hiển thị cho bản ghi lịch sử; có thể `<missing>` | Nhận diện/đọc history, không dùng thay diff IDs |

Với image nhiều nền tảng, tag có thể trỏ tới một image index gồm các manifest theo kiến trúc. History bạn đọc phụ thuộc **image/biến thể đã được daemon chọn hoặc lưu**. Vì vậy khi so sánh kết quả trên Linux amd64 và arm64, hãy xác nhận platform và digest trước khi kết luận hai bản dựng khác nhau.

## 8. Đọc history để điều tra build và cache

Giả sử một Dockerfile cài dependency trước khi sao chép phần còn lại của ứng dụng:

```dockerfile
FROM python:3.13-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "app.py"]
```

`docker history --no-trunc IMAGE` có thể cho thấy các bước `COPY` và `RUN` trong image cuối. Từ đó bạn nhận diện được bước nào khiến image lớn hơn hoặc có cài package chưa mong muốn.

Tuy nhiên, **history không chứng minh một bước đã được cache hay chạy lại ở một lần build cụ thể**. Nó mô tả quá trình tạo image đã xuất; muốn kiểm tra cache hit/miss, cần xem log build (ví dụ BuildKit có thể hiển thị `CACHED` trong output).

```bash
docker build --progress=plain -t demo/history-lab:again .
docker history --no-trunc demo/history-lab:again
```

Nếu sửa `message.txt`, bước `COPY` liên quan có thể đổi và các bước phụ thuộc sau đó cần được builder đánh giá lại. Tùy cache hiện có, nội dung, metadata và BuildKit, lịch sử mới có thể khác hoặc có cùng lệnh `CREATED BY` nhưng dữ liệu layer khác nhau. Đừng dùng một mình `CREATED BY` để xác nhận hai image giống nội dung.

### 8.1. Đối chiếu hai phiên bản image

```bash
docker history --no-trunc demo/history-lab:1
docker history --no-trunc demo/history-lab:small
docker image inspect --format '{{.Id}}' demo/history-lab:1
docker image inspect --format '{{.Id}}' demo/history-lab:small
```

So sánh các bước liên quan tới file tạm và `SIZE` để tìm nguồn khác biệt. Nếu cần xem sự khác biệt file cụ thể giữa các layer, phải dùng công cụ phân tích filesystem image hoặc kiểm tra artifact có cấu trúc; `docker history` không liệt kê tên mọi file trong diff layer.

## 9. Giới hạn bảo mật của `docker history`

Trong kiểm soát chuỗi cung ứng, history giúp phát hiện **dấu hiệu cần kiểm tra**, ví dụ các lệnh tải script trực tiếp, tải package không khóa phiên bản hoặc thiết lập biến môi trường có tên nhạy cảm.

Ví dụ, việc ghi:

```dockerfile
# Mẫu cần tránh: đưa giá trị nhạy cảm vào metadata của image.
ENV API_TOKEN=example-do-not-use
```

có thể khiến tên và giá trị biến xuất hiện trong cấu hình image và các công cụ như `docker image inspect`, đồng thời dấu vết liên quan có thể xuất hiện trong `docker history --no-trunc`. Đây là lý do **không đặt secrets vào `ENV`/`ARG` theo cách làm lộ giá trị hoặc vào nội dung các bước build**.

Với build cần secret, nên dùng cơ chế secret mount của BuildKit và không ghi nội dung secret vào lớp image, stdout hay log. Một ví dụ mang tính cú pháp:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

Trong trường hợp này, secret phải được cung cấp cho builder bằng cách phù hợp với chính sách CI/CD, và ứng dụng chỉ kiểm tra file secret có tồn tại. Cơ chế secret mount được thiết kế để **không lưu nội dung secret như một layer của image**, nhưng builder command, nguồn secret hoặc những log do ứng dụng cố ý in ra vẫn cần được kiểm soát.

Không suy ra quá nhiều từ một lệnh history:

- Không thấy lệnh nguy hiểm **không chứng minh** image an toàn.
- Không thấy secret trong `docker history` **không chứng minh** mọi layer không chứa secret.
- Không thấy package manager **không chứng minh** image không có dependency dễ bị tấn công; dependency có thể được sao chép vào image.
- Chuỗi `CREATED BY` không phải bằng chứng đủ để xác minh ai đã build, từ commit nào, tại CI runner nào hoặc với những artifact nào.

Đánh giá phát hành cần kết hợp kiểm tra source Dockerfile, dependency/SBOM, quét lỗ hổng, provenance/attestation khi có, chính sách ký và pin digest, rồi kiểm tra runtime của container.

## 10. Trường hợp multi-stage build

Multi-stage build giúp tách môi trường **build** và môi trường **chạy**. Ví dụ:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server .

FROM alpine:3.20
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Khi xem `docker history` của **final image**, bạn thường thấy history của stage cuối cùng và base image của stage cuối, gồm bước `COPY --from=build`; không thấy đầy đủ từng bước từ stage `build` trong history final image. Các intermediate stage/cache có thể vẫn tồn tại trong môi trường builder tùy cấu hình, nên không được hiểu việc stage build không xuất hiện trong final history là bằng chứng mọi dữ liệu tạm đã bị xóa khỏi máy build.

Ví dụ này chỉ minh họa mối liên hệ giữa lịch sử và stage cuối. Với môi trường thật, cần chọn image nền phù hợp, khóa phiên bản và kiểm tra khả năng thực thi binary trong final image (dynamic linking, thư viện hệ thống và kiến trúc CPU).

## 11. Xử lý những kết quả history khó hiểu

| Dấu hiệu | Giải thích có thể | Bước kiểm tra kế tiếp |
|---|---|---|
| Nhiều dòng `IMAGE=<missing>` | Builder/image format không lưu intermediate image ID có thể tham chiếu | Đọc `CREATED BY`, đối chiếu `RootFS.Layers`; không kết luận image lỗi |
| Nhiều dòng `SIZE=0B` | Metadata-only step hoặc diff filesystem rỗng/nhỏ | Xác định loại chỉ thị; đối chiếu image inspect |
| Dòng `RUN` rất lớn | Cài dependency, tải dữ liệu hoặc tạo artifact trong filesystem layer | Dùng `--no-trunc`, xem Dockerfile và nội dung sản phẩm build |
| Có `RUN rm` nhưng dung lượng vẫn lớn | Tệp đã tồn tại trong layer trước, bị xóa ở layer sau | Xem lịch sử bước tạo tệp; đưa tạo/xóa vào cùng RUN hoặc dùng multi-stage |
| `CREATED BY` bị cắt `...` | Chế độ hiển thị mặc định rút gọn | Chạy `docker history --no-trunc IMAGE` |
| Có các dòng không nằm trong Dockerfile ứng dụng | Kế thừa history của base image | Xác định `FROM` và image nền được chọn |
| Build lại nhưng số liệu gần như không đổi | Cấu hình/lệnh build tương đương hoặc cache được tái sử dụng | Xem build log, image ID/digest và kết quả artifact |
| `docker history` không tìm thấy image | Sai tên/tag, dùng nhầm Docker context/daemon hoặc chưa pull image | `docker image ls`, `docker context show`, pull/build đúng endpoint |
| Hai máy thấy lịch sử khác nhau cho cùng tên tag | Tag đã cập nhật hoặc hai máy chọn biến thể platform khác | Đối chiếu digest, platform, base image và thời điểm pull |
| Lệnh history không hiện mọi bước CI | CI build và xuất final image theo cơ chế không lưu toàn bộ thông tin này | Xem log CI/provenance và source build; history chỉ là một nguồn bằng chứng |

### 11.1. Bộ lệnh chẩn đoán thường dùng

```bash
docker context show
docker image ls
docker history --no-trunc demo/history-lab:1
docker image inspect demo/history-lab:1 \
  --format 'ImageID={{.Id}} Size={{.Size}}'
docker image inspect demo/history-lab:1 \
  --format '{{json .RootFS.Layers}}'
docker system df -v
```

Nếu dùng Docker Desktop, các lệnh trên truy vấn image store của **Docker Engine/context đang được chọn**, không nhất thiết trùng với một daemon Docker khác trên máy. Đọc đúng endpoint là điều kiện trước khi so sánh kết quả và đề xuất xóa image/cache.

## 12. Câu hỏi tự kiểm tra

1. `docker history IMAGE` cung cấp những thông tin nào? Vì sao không nên xem nó là bản sao đầy đủ của Dockerfile hoặc CI build log?
2. Vì sao một lệnh `ENV` hoặc `CMD` có thể có `SIZE=0B` nhưng vẫn xuất hiện trong history?
3. `IMAGE=<missing>` trong một bản ghi history có khẳng định layer bị mất hoặc image lỗi không?
4. Cần dùng tham số nào để thấy đầy đủ một dòng `CREATED BY` bị rút ngắn?
5. Nếu một `RUN` tải file 100 MiB và `RUN` sau xóa file đó, vì sao image có thể vẫn giữ lượng dữ liệu đó?
6. Khi quan sát `RootFS.Layers` trong `docker image inspect`, các giá trị `sha256` này khác gì với ID của image và digest của manifest từ registry?
7. Tại sao cộng các giá trị `SIZE` trong history không nhất thiết bằng dung lượng đĩa unique của image trên Docker host?
8. Dùng `docker history` có đủ để xác nhận không có secrets hay dependency có lỗ hổng trong image không?
9. Với multi-stage Dockerfile, vì sao `docker history` của final image có thể không hiển thị các `RUN` trong build stage?
10. Muốn biết một bước BuildKit có cache hit hay không, nên xem loại thông tin nào ngoài history?

### Gợi ý đối chiếu

- **Câu 1–2:** History phản ánh các thao tác/metadata được builder lưu; một số dòng chỉ thay cấu hình và không tạo diff filesystem.
- **Câu 3–4:** `<missing>` có thể bình thường trong image hiện đại. `--no-trunc` hiển thị lệnh dài không bị rút gọn.
- **Câu 5–6:** Xóa ở lớp sau không thu hồi nội dung lớp trước. Diff IDs nhận diện nội dung filesystem layer chưa nén; image ID và registry digest có phạm vi khác.
- **Câu 7–8:** Dữ liệu layer có thể được chia sẻ và nén theo từng ngữ cảnh; history không thay công cụ quét, kiểm tra source và provenance.
- **Câu 9–10:** Final image giữ lịch sử của stage cuối và base liên quan; build log/BuildKit progress là nguồn để xác định các bước cache.

Biết đọc `docker history` giúp người học giải thích cấu trúc và kích thước Docker image, nhận diện những bước build không hiệu quả và đặt đúng câu hỏi khi kiểm tra chuỗi cung ứng. Kết hợp history với `docker image inspect`, log build và `docker system df -v` sẽ đưa ra kết luận đáng tin cậy hơn về layer, cache và dung lượng.
