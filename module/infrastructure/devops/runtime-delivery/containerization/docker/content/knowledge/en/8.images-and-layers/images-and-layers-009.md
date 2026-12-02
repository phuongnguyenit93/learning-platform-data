# Tạo image bằng Dockerfile so với ghi lại container bằng docker commit

Một Docker image có thể được tạo theo hai cách rất khác nhau: **mô tả các bước tạo image bằng Dockerfile rồi chạy `docker build`**, hoặc **thao tác trực tiếp trong một container rồi dùng `docker commit` ghi lại những thay đổi của container thành image mới**. Hai cách đều có thể tạo image chạy được, nhưng khác nhau rõ rệt về khả năng kiểm tra nguồn gốc, lặp lại kết quả, tận dụng cache và vận hành an toàn.

Bài thuộc chương **Image và layer** của module Docker. Nắm được sự khác nhau giúp xây dựng quy trình đóng gói bằng Dockerfile/BuildKit, giải thích writable layer, tối ưu cache, bảo vệ chuỗi cung ứng và xử lý tình huống phát sinh trong lúc triển khai hoặc chẩn đoán container.

> **Phạm vi:** Các ví dụ thực hành sử dụng Linux container `busybox:1.36`, Docker Engine hoặc Docker Desktop đã hoạt động và thư mục thử nghiệm riêng. Không dùng container production để tạo image phát hành. Nếu chưa có image BusyBox tại máy, Docker có thể tải nó từ registry.

## 1. Image, layer và writable layer

**Image** là một tập nội dung filesystem và metadata cấu hình để tạo container. Với Linux image thông thường, nội dung được tổ chức thành các **layer** có thể chia sẻ. Khi tạo container, Docker cung cấp một **lớp có thể ghi riêng** cho container trên những layer chỉ đọc của image, thông qua cơ chế filesystem/snapshotter phù hợp.

```mermaid
flowchart TB
    subgraph IMG["Image: các layer chỉ đọc"]
        L1["Base image layer"]
        L2["Layer thêm file / ứng dụng"]
        L3["Layer thay đổi filesystem"]
    end
    L1 --> L2 --> L3
    L3 --> C1["Container A: writable layer riêng"]
    L3 --> C2["Container B: writable layer riêng"]
    C1 --> P1["Tiến trình A"]
    C2 --> P2["Tiến trình B"]
```

Ví dụ, hai container được tạo từ cùng một image có thể đọc cùng các lớp nền nhưng việc sửa `/app/config.json` trong container A sẽ không tự sửa file của container B. Khi xóa A, các thay đổi chỉ có trong writable layer của A mất đi, trừ dữ liệu nằm ở storage bền vững như volume/bind mount.

Cần phân biệt:

| Khái niệm | Chức năng | Có phải layer filesystem? |
| --- | --- | --- |
| Image layer | Biểu diễn thay đổi filesystem; các image có thể chia sẻ layer giống nhau | Có |
| Image config/metadata | Chứa cấu hình như `CMD`, `ENTRYPOINT`, `ENV`, `WORKDIR`, `USER` | Không nhất thiết tạo layer filesystem mới |
| Container writable layer | Ghi nhận thay đổi filesystem riêng của container | Có, được quản lý dưới dạng writable snapshot/layer |
| Named volume/bind mount | Cung cấp đường dẫn lưu dữ liệu độc lập với writable layer | Không phải một phần layer của image |
| Image tag | Tên tham chiếu thân thiện như `app:1.0` | Không; tag có thể trỏ sang image khác |
| Image ID/digest | Định danh dựa trên nội dung, dùng để đối chiếu phiên bản cụ thể | Không phải tên một layer đơn lẻ |

Trong cách diễn giải Dockerfile thường nói “mỗi instruction tạo một layer”, nhưng cần chính xác: các lệnh như `RUN`, `COPY`, `ADD` tạo thay đổi filesystem; những lệnh chỉ đổi metadata như `CMD` hoặc `ENV` có thể tạo bản ghi lịch sử/cấu hình mà **không tạo lớp dữ liệu filesystem mới**. Backend BuildKit và image store có thể ảnh hưởng cách lưu, cache và trình bày kết quả.

## 2. Hai con đường tạo image

```mermaid
flowchart LR
    A["Source code + Dockerfile + build context"] --> B["BuildKit / docker build"]
    B --> I1["Image A: có công thức build"]
    P["Image nền"] --> C["docker run tạo container"]
    C --> D["Sửa file và cấu hình thủ công trong container"]
    D --> E["docker commit"]
    E --> I2["Image B: snapshot thay đổi"]
    I1 --> R["docker run: tạo container mới"]
    I2 --> R
```

| Tiêu chí | Dockerfile + `docker build` | `docker commit` |
| --- | --- | --- |
| Đầu vào | Dockerfile, build context, image nền, tham số build | Container đã tạo và thay đổi của nó |
| Cách mô tả thay đổi | Các bước khai báo minh bạch, có thể version control | Thao tác thủ công hoặc script đã thực hiện trong container; khó khôi phục đầy đủ từ image |
| Tái tạo | Có thể chạy lại từ mã nguồn; cần khóa dependency và nguồn bên ngoài để tăng tính lặp lại | Không có công thức tự động mô tả từng thay đổi |
| Cache | BuildKit có thể tái sử dụng các kết quả của bước build | Không có workflow cache theo từng instruction Dockerfile |
| Khả năng review | Diff Dockerfile, mã nguồn, tham số và CI | Chủ yếu inspect/diff trạng thái sau khi làm; khó chứng minh chính xác cách tạo |
| Metadata | Khai báo bằng `CMD`, `ENV`, `USER`, `LABEL`... | Kế thừa cấu hình container/image và có thể chỉnh một số trường qua `--change` |
| Dữ liệu nằm trong volume/bind mount | Không tự đưa vào image; chỉ `COPY`/`ADD` nguồn trong build context hoặc cơ chế được phép mới đưa file vào | **Không đưa dữ liệu trong mounted volume vào image commit** |
| Sử dụng điển hình | Build ứng dụng, CI/CD, image production | Snapshot tạm khi debug, lưu một thay đổi thử nghiệm để phân tích |

**Kết luận thực hành:** Ưu tiên **Dockerfile + build** để tạo image có thể phát hành và kiểm tra được. Dùng `docker commit` khi cần giữ nhanh trạng thái thử nghiệm; sau khi xác định thay đổi cần thiết, hãy chuyển nó thành bước Dockerfile hoặc cấu hình triển khai có thể review và lặp lại.

## 3. Tạo image bằng Dockerfile: mô tả quá trình tạo

Dockerfile là tệp văn bản mô tả cách xây dựng image. Nó giúp người khác biết **image được tạo từ đâu và đã thực hiện bước gì**, đặc biệt khi file được commit vào Git cùng ứng dụng.

### 3.1. Ví dụ nhỏ có thể chạy

Trong **một thư mục thực hành trống trên máy có Docker CLI**, tạo hai file:

`Dockerfile`

```dockerfile
FROM busybox:1.36
WORKDIR /app
COPY message.txt /app/message.txt
RUN printf 'build_source=Dockerfile\n' > /app/build-source.txt
CMD ["sh", "-c", "cat /app/message.txt && cat /app/build-source.txt"]
```

`message.txt`

```text
Hello from Dockerfile
```

Sau đó chạy từ thư mục chứa hai file:

```bash
docker build -t image-lab:dockerfile .
docker run --rm image-lab:dockerfile
```

Kết quả kỳ vọng:

```text
Hello from Dockerfile
build_source=Dockerfile
```

Ý nghĩa của từng dòng Dockerfile:

- `FROM` chọn image nền và những layer có sẵn.
- `WORKDIR` đặt working directory mặc định trong image.
- `COPY` đưa file `message.txt` từ **build context** vào image.
- `RUN` thực hiện lệnh **khi build**, tạo file trong filesystem image.
- `CMD` quy định chương trình mặc định **khi chạy container từ image**, không phải lệnh sẽ chạy ngay trong lúc build.

Dấu `.` cuối `docker build -t image-lab:dockerfile .` là **build context**, tức thư mục nguồn mà builder được phép sử dụng. File nằm ngoài context không thể được `COPY` truy cập trực tiếp theo một đường dẫn host tùy ý.

### 3.2. Quan sát image và các bước build

```bash
docker image ls image-lab
docker image history image-lab:dockerfile
docker image inspect --format '{{.Id}}' image-lab:dockerfile
docker image inspect --format '{{json .RootFS.Layers}}' image-lab:dockerfile
docker image inspect --format '{{json .Config.Cmd}}' image-lab:dockerfile
```

`docker image history` cho thấy các bản ghi lịch sử build, thường liên quan đến instruction đã dùng. `.RootFS.Layers` cho thấy các digest của layer filesystem theo image config. **Không nên đếm số dòng history rồi kết luận có bấy nhiêu layer filesystem:** chỉ thị metadata và công cụ build có thể tạo các mục history không có layer dữ liệu.

`docker image inspect` giúp đọc cấu hình và ID. Việc image có tag `image-lab:dockerfile` chỉ là một tham chiếu tên; để pin phiên bản khi triển khai, hệ thống có thể sử dụng digest từ registry theo quy trình kiểm soát phát hành.

### 3.3. Cache, thứ tự bước và tính lặp lại

BuildKit có thể tái sử dụng kết quả từ bước build trước nếu các đầu vào liên quan không thay đổi. Với Dockerfile ví dụ, khi sửa `message.txt`, bước `COPY` và những bước phụ thuộc phía sau có thể cần chạy lại. Điều này không có nghĩa mọi bước của mọi stage luôn được thực thi lại; cách tính cache phụ thuộc builder và dependency graph.

Với ứng dụng lớn, nên tách việc cài dependency và việc copy mã nguồn thường xuyên thay đổi:

```dockerfile
# Ví dụ minh họa ý tưởng tổ chức cache
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Khi sửa file ứng dụng nhưng `package-lock.json` không đổi, bước cài dependencies có cơ hội dùng cache thay vì chạy lại. Ví dụ Node này yêu cầu dự án thực tế có `server.js`, `package.json` và lockfile tương thích; nó chỉ dùng để minh họa thứ tự bước, không phải bài thực hành độc lập.

Nên tạo `.dockerignore` để loại thư mục build output, file tạm, `.git`, local dependencies hoặc các file chứa dữ liệu bí mật khỏi build context khi không cần. **Đừng dùng `ARG` hoặc `ENV` để nhúng mật khẩu vào image**; với BuildKit có thể dùng secret mounts trong bước build theo tài liệu chính thức.

Dockerfile **không tự bảo đảm build giống nhau tuyệt đối**: nếu image nền dùng tag có thể thay đổi, tải package không khóa phiên bản hoặc phụ thuộc API/network ngoài, hai lần build có thể nhận nội dung khác. Muốn tăng khả năng tái tạo, cần pin image nền theo digest khi phù hợp, khóa dependency, quản lý phiên bản công cụ và ghi lại provenance.

## 4. Ghi lại container bằng docker commit

`docker commit` tạo image mới từ những thay đổi filesystem của một container hiện có, cùng cấu hình image thích hợp. Hành vi này hữu ích khi đã **chỉnh sửa hoặc thí nghiệm trực tiếp** trong container và muốn lưu nhanh kết quả để thử ở một container mới.

### 4.1. Ví dụ có thể chạy trên BusyBox

Tạo container từ image nền và giữ nó chạy:

```bash
docker run -d --name image-lab-work busybox:1.36 sleep 3600
docker exec image-lab-work sh -c 'mkdir -p /app && echo "Hello from commit" > /app/message.txt'
docker exec image-lab-work cat /app/message.txt
```

Các thay đổi ở `/app/message.txt` chỉ nằm trong writable layer của container `image-lab-work`. Kiểm tra thay đổi so với filesystem image nền:

```bash
docker diff image-lab-work
```

Đầu ra có thể có mã `A` (*added*), `C` (*changed*) hoặc `D` (*deleted*), ví dụ `A /app` hoặc `A /app/message.txt`. `docker diff` giúp biết **file nào đã đổi trong lớp ghi của container**, nhưng không thay thế việc đọc Dockerfile hoặc nhật ký chính xác các thao tác đã thực hiện.

Ghi lại thành image và khai báo lệnh mặc định mới:

```bash
docker commit --message "Thử nghiệm thêm file message.txt" \
  --change 'WORKDIR /app' \
  --change 'CMD ["cat", "/app/message.txt"]' \
  image-lab-work image-lab:commit

docker image ls image-lab
docker run --rm image-lab:commit
```

Container mới tạo từ image `image-lab:commit` sẽ in:

```text
Hello from commit
```

Việc truyền `--change` là cần thiết trong ví dụ vì container gốc được tạo với lệnh `sleep 3600`. Nếu commit nhưng không thay đổi default command, image mới có thể tiếp tục dùng cấu hình lệnh `sleep 3600` hoặc các giá trị kế thừa, nên chạy image không nhất thiết in nội dung file.

Đọc metadata sau commit:

```bash
docker image history image-lab:commit
docker image inspect --format '{{json .Config.Cmd}}' image-lab:commit
docker image inspect --format '{{json .RootFS.Layers}}' image-lab:commit
```

Lịch sử image commit thường có thêm phần thay đổi filesystem so với image nền, nhưng **không mô tả lại từng lệnh `docker exec`** mà người dùng đã gõ. Bạn biết *ảnh chụp cuối* chứ không có công thức đầy đủ để lặp lại tất cả thay đổi.

### 4.2. Docker commit lưu gì và không lưu gì?

| Loại dữ liệu/thông tin | Kết quả khi commit |
| --- | --- |
| File được tạo/sửa/xóa trong writable layer của container | Được phản ánh trong filesystem của image mới |
| Các layer của image nền | Được dùng làm phần nền của image mới |
| Metadata image/container thích hợp | Được kế thừa hoặc được chỉnh có giới hạn bằng `--change` |
| Dữ liệu ở named volume, bind mount hoặc mounted volume | **Không được bao gồm trong image do `docker commit` tạo** |
| File ở các mount tạm như `tmpfs` | Không thuộc writable layer của image và không được snapshot như thay đổi file image |
| Tiến trình đang chạy, RAM, TCP connection và trạng thái hệ điều hành | Không được đóng băng vào image để khôi phục như một tiến trình đang chạy |
| Tham số host/runtime như `-p`, `--network`, giới hạn CPU/RAM | Không nên coi đây là thuộc tính có thể tái tạo bằng commit; phải đặt khi chạy container |
| Toàn bộ shell history và chuỗi thao tác từng làm | Không được lưu thành tài liệu build đáng tin cậy |

**Điểm dễ nhầm:** Nếu bạn mount volume vào `/data`, tạo file `/data/result.txt`, rồi commit, một container mới chạy từ image commit **không tự có dữ liệu volume đó**. Một số metadata về khai báo volume có thể hiện diện tùy cấu hình, nhưng **nội dung dữ liệu mount** không đi vào image. Không dùng `docker commit` để thay thế backup volume.

### 4.3. Container bị tạm pause khi commit

Theo hành vi mặc định của Docker, container và các tiến trình của nó được **tạm dừng trong lúc commit** nhằm giảm nguy cơ snapshot filesystem đúng lúc các tiến trình đang ghi dữ liệu. Điều này **không biến commit thành snapshot nhất quán ở cấp ứng dụng** nếu có giao dịch cơ sở dữ liệu, queue hay dữ liệu trên volume cần phối hợp.

Docker CLI có tùy chọn để không tạm dừng khi commit (tài liệu hiện hành thể hiện `--no-pause`; một số phiên bản có cú pháp `--pause=false`). Khi bỏ pause, các file có thể thay đổi ngay lúc đang sao chép, khiến kết quả khó nhất quán hơn. Hạn chế dùng commit cho ứng dụng đang phục vụ người dùng và có dữ liệu ghi liên tục.

### 4.4. Giới hạn của --change

Cú pháp `--change` chỉ áp dụng **một số** chỉ thị Dockerfile cho metadata image mới. Docker hỗ trợ các instruction như:

```text
CMD
ENTRYPOINT
ENV
EXPOSE
LABEL
ONBUILD
USER
VOLUME
WORKDIR
```

Ví dụ:

```bash
docker commit --change 'ENV APP_MODE=debug' \
  --change 'CMD ["cat", "/app/message.txt"]' \
  image-lab-work image-lab:debug
```

Không thể yêu cầu `docker commit --change 'RUN apk add ...'` hay `--change 'COPY ...'`: **`RUN` và `COPY` không nằm trong danh sách được hỗ trợ**. Muốn lặp lại những thao tác filesystem đó một cách rõ ràng và review được, hãy chuyển sang Dockerfile.

## 5. Thí nghiệm quan trọng: dữ liệu trong volume không vào image commit

Thử nghiệm ngắn này giúp tránh một sai lầm lớn khi sao lưu.

```bash
# Tạo volume riêng của bài thực hành
docker volume create image-lab-data

# Tạo container riêng, vừa có writable layer, vừa có mounted volume
docker run -d --name image-lab-volume \
  -v image-lab-data:/data \
  busybox:1.36 sleep 3600

docker exec image-lab-volume sh -c 'mkdir -p /app; echo layer-file > /app/inside-image.txt'
docker exec image-lab-volume sh -c 'echo volume-file > /data/only-on-volume.txt'

# Ghi image rồi tạo một container mới KHÔNG mount volume
docker commit image-lab-volume image-lab:volume-check
docker run --rm image-lab:volume-check sh -c \
  'cat /app/inside-image.txt; if test -e /data/only-on-volume.txt; then echo unexpected; else echo volume-not-in-image; fi'
```

Kết quả kỳ vọng:

```text
layer-file
volume-not-in-image
```

`/app/inside-image.txt` nằm trong writable layer nên có mặt trong image commit. `/data/only-on-volume.txt` nằm trong volume bên ngoài nên không được commit. Đây là tính chất **theo vị trí lưu trữ thực tế của file**, không phải theo tên thư mục hay việc container đang chạy/dừng.

Dọn tài nguyên tạo riêng cho thí nghiệm:

```bash
docker rm -f image-lab-volume
docker volume rm image-lab-data
```

**Cẩn trọng:** chỉ xóa đúng volume `image-lab-data` do bài tập tạo. Trong production, xóa nhầm volume có thể làm mất dữ liệu lâu dài.

## 6. So sánh kết quả: cùng chạy được nhưng khả năng kiểm soát khác nhau

Sau các thí nghiệm, cả `image-lab:dockerfile` và `image-lab:commit` đều có thể dùng với `docker run`. Dùng các lệnh dưới đây để nhìn rõ khác biệt:

```bash
docker image ls image-lab
docker image history --no-trunc image-lab:dockerfile
docker image history --no-trunc image-lab:commit
docker image inspect --format '{{json .Config.Cmd}}' image-lab:dockerfile
docker image inspect --format '{{json .Config.Cmd}}' image-lab:commit
```

**Cách đọc:**

- Image build từ Dockerfile có các instruction phản ánh những bước xây dựng được mô tả trong source. Dockerfile vẫn là **tài liệu có thể lưu trong Git**, cho phép review khi cần đổi image nền, thư viện hoặc cấu hình.
- Image commit chứa **kết quả cuối cùng** của các thay đổi trong writable layer. Lệnh `history` không khôi phục được dòng lệnh đã dùng để tạo từng file, thời điểm tải phụ thuộc, lý do sửa và kiểm thử đã thực hiện.
- Cả hai đều được định danh bằng image ID; tag có thể đổi, do đó nên ghi lại image ID hoặc digest thích hợp trong nhật ký kiểm chứng.

Trong thực tế, image commit có thể vẫn **khởi động được** ở máy khác nếu môi trường tương thích và image được chuyển đúng cách, nhưng việc tái tạo chính xác từ source chỉ dựa vào image commit rất khó, vì không có công thức build.

### Image commit không phải checkpoint tiến trình

`docker commit` ghi image filesystem/cấu hình; nó **không** ghi CPU register, RAM, socket hay task đang chạy để resume tại đúng dòng lệnh trước đó. Muốn khôi phục tiến trình theo kiểu checkpoint/restore cần một cơ chế khác và điều kiện runtime riêng; không nên gộp khái niệm đó với image.

### Image commit khác docker export

`docker export` xuất filesystem container ra **tar archive** (không gồm toàn bộ metadata image như `CMD`/`ENTRYPOINT`). `docker import` có thể tạo image từ tar nhưng thông tin image gốc có thể không được giữ như `docker commit`. Trong khi đó `docker save`/`docker load` phục vụ trao đổi image cùng metadata/layers. Những lệnh này giải quyết các nhu cầu khác nhau, không nên coi là đồng nghĩa với Dockerfile build hoặc backup volume.

## 7. Lựa chọn cách làm theo tình huống

| Tình huống | Nên dùng | Lý do |
| --- | --- | --- |
| Build và phát hành API, worker hoặc web app | Dockerfile + BuildKit | Có nguồn chuẩn, review, CI/CD, cache và kiểm soát dependency |
| Cần chạy test với thay đổi source sau mỗi commit Git | Dockerfile + build pipeline | Build từ commit nguồn đã biết, ghi nhận phiên bản artifact |
| Đang debug trong container và muốn lưu ngay file đã sửa | `docker commit` tạm thời | Nhanh, giúp giữ snapshot để kiểm tra tiếp |
| Đã sửa container thủ công, muốn đưa thay đổi vào production | Chuyển thay đổi thành Dockerfile/source rồi build | Có thể tái tạo, kiểm chứng và đánh giá bảo mật |
| Muốn backup cơ sở dữ liệu ở volume | Backup chuyên dụng của DB/storage | Commit không đưa dữ liệu mounted volume vào image |
| Muốn sửa một biến config khi chạy container | `docker run -e`, `--env-file`, Compose | Không cần build image mới chỉ vì đổi cấu hình runtime |
| Muốn lưu bằng chứng file từ container đã dừng | `docker cp` | Lấy đúng file cần điều tra mà không tạo image mới |

## 8. Hệ quả về bảo mật, kích thước và chuỗi cung ứng

**Rủi ro lưu bí mật.** Nếu bạn copy token vào writable layer rồi dùng `docker commit`, token có thể nằm trong layer của image mới. Nếu Dockerfile từng `COPY` secret rồi xóa ở `RUN` sau đó, secret có thể vẫn nằm trong layer thấp hơn. Do đó **không nhúng bí mật vào layer**; dùng BuildKit secrets để build và giải pháp cấp bí mật khi chạy container theo chính sách môi trường.

**Rủi ro “không biết ai đã sửa gì”.** Image commit làm việc rất nhanh nhưng không chỉ ra đầy đủ lệnh `apt`, `apk`, chỉnh config hay cài dependency nào đã chạy. Việc quét lỗ hổng, tạo SBOM, truy vết thư viện và phê duyệt thay đổi khó hơn so với quy trình build có nguồn và pipeline.

**Kích thước image.** Dockerfile dùng nhiều bước không có nghĩa image cuối luôn lớn hơn commit. Chất lượng image phụ thuộc file đưa vào image, package cache và layer chứa dữ liệu; một file lớn bị thêm rồi xóa ở bước sau vẫn có thể còn trong layer thấp hơn. Multi-stage build có thể chỉ đưa artifact cuối sang stage chạy, giảm dữ liệu không cần thiết. Commit cũng có thể mang theo cache, file tạm, logs hoặc dependency đã cài thủ công trong writable layer.

**Tính lặp lại và provenance.** Với image production, nên quản lý Dockerfile và source trong version control, pin dependency quan trọng, xây dựng từ pipeline có log, kiểm tra image, SBOM và chữ ký/chứng thực khi phù hợp. BuildKit/Buildx có các cơ chế hỗ trợ provenance và SBOM tùy cách cấu hình; `docker commit` không tự tạo bộ bằng chứng tương đương một pipeline build kiểm soát tốt.

**Runtime khác image.** Publish port với `-p`, cấp network, volume, memory/CPU limit, secret hoặc user namespace là quyết định runtime/triển khai. Chúng không tự biến thành cấu hình đầy đủ có thể vận hành lại chỉ vì image được commit; cần lưu Docker Compose/manifest và các file cấu hình liên quan cùng quy trình triển khai.

## 9. Các lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân hay gặp | Hướng kiểm tra |
| --- | --- | --- |
| `docker build` báo không tìm thấy file cho `COPY` | File không nằm trong build context hoặc bị loại bởi `.dockerignore` | Kiểm tra thư mục cuối lệnh build, đường dẫn Dockerfile, file nguồn và ignore rules |
| `docker build` chạy lại nhiều bước dù sửa ít file | Thứ tự `COPY`/`RUN` không tối ưu hoặc input cache thay đổi | Sắp xếp bước ít đổi trước, tách lockfile khỏi source, xem log BuildKit |
| Image chạy nhưng không in dòng mong muốn | `CMD`/`ENTRYPOINT` chưa phù hợp | Xem `docker image inspect` trường `.Config.Cmd` và `.Config.Entrypoint` |
| `docker commit` thành công nhưng file trong volume không có | File được tạo trong mount/volume, không trong writable layer | Xem `docker inspect` trường `Mounts`, phân biệt volume với filesystem image |
| Image commit quá lớn | Cache, file tạm, dữ liệu thừa tích tụ trong writable layer | Xem `docker diff`, `docker image history`, chuyển quy trình sang Dockerfile/multi-stage |
| Image commit bị thiếu thông tin cấu hình | Chưa khai báo `CMD` hoặc `--change` phù hợp | Xem image inspect, cấu hình lại metadata bằng Dockerfile hoặc `--change` hỗ trợ |
| `--change 'RUN ...'` thất bại | `RUN` không được hỗ trợ bởi `docker commit --change` | Thực hiện thay đổi trong Dockerfile để build lại |
| Đã xóa file secret trước khi commit nhưng vẫn lo lộ | Dữ liệu có thể từng nằm trong layer hoặc backup/log khác | Tạo image mới sạch từ Dockerfile, xoay vòng secret đã lộ và kiểm tra nguồn |
| Dùng tag `latest` nhưng image thay đổi giữa các máy | Tag có thể dịch chuyển theo thời gian hoặc registry khác nhau | Dùng tag phiên bản và digest khi cần pin đúng artifact |

### Những gì nên ghi lại khi điều tra

```bash
docker image inspect --format '{{.Id}}' image-lab:commit
docker image history --no-trunc image-lab:commit
docker inspect --format '{{json .Mounts}}' image-lab-work
docker diff image-lab-work
```

Các lệnh trên chỉ là **đọc trạng thái** của image/container trong môi trường bạn được quyền sử dụng. Với dữ liệu nhạy cảm, không dán toàn bộ `inspect` hoặc biến môi trường vào issue công khai vì metadata có thể làm lộ token, hostname, path hay cấu hình nội bộ.

## 10. Câu hỏi tự kiểm tra và bài thực hành

1. Vì sao hai container tạo từ cùng một image có thể có file khác nhau ở đường dẫn `/app/config.json`?
2. Những instruction nào trong Dockerfile thường tạo thay đổi filesystem, và vì sao số dòng `docker history` không nhất thiết bằng số layer dữ liệu?
3. `docker commit` ghi lại những gì trong writable layer? Vì sao nó không đủ để backup một named volume?
4. Vì sao `docker commit --change 'CMD [...]'` được phép, nhưng `--change 'RUN apt-get ...'` không được hỗ trợ?
5. Tại sao sửa trực tiếp container và commit không tạo ra một quy trình có thể tái tạo bằng `docker build`?
6. Nếu build lại Dockerfile cho cùng mã nguồn nhưng tag image nền và package manager trả dependency khác, image có chắc giống lần trước không?
7. Vì sao xóa secret ở lớp trên không đảm bảo secret biến mất khỏi layer thấp hơn?
8. Khi nào nên dùng `docker cp` thay vì tạo image commit chỉ để lấy một file debug?

**Bài tập tổng hợp:** Tạo `image-lab:dockerfile` từ Dockerfile ở mục 3 và `image-lab:commit` từ container ở mục 4. Chạy thử cả hai, xem `docker image history`, `docker image inspect` và giải thích có thể đọc lại công thức build từ image nào. Sau đó thực hiện thí nghiệm volume ở mục 5 và ghi lại vì sao `layer-file` có mặt còn `volume-file` thì không.

Kết thúc bài tập, sau khi chắc chắn chỉ đang làm việc với các đối tượng test mới tạo, dọn các container/image test:

```bash
docker rm -f image-lab-work
docker image rm image-lab:dockerfile image-lab:commit image-lab:volume-check
```

Nếu một image vẫn được container khác sử dụng, Docker có thể từ chối xóa; hãy xác nhận dependency trước khi quyết định xử lý. Không dùng lệnh prune toàn hệ thống cho bài tập.

## Tài liệu tham khảo

- [Docker Docs — Dockerfile overview](https://docs.docker.com/build/concepts/dockerfile/): Dockerfile, image và quy trình build.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): ngữ nghĩa `FROM`, `RUN`, `COPY`, `CMD` và metadata.
- [Docker Docs — docker image build](https://docs.docker.com/reference/cli/docker/image/build/): cú pháp build, build context và builder.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): phạm vi nguồn và quy tắc `.dockerignore`.
- [Docker Docs — Build cache](https://docs.docker.com/build/cache/): cơ chế và phương pháp tối ưu cache.
- [Docker Docs — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/): các trường lưu và không lưu, mặc định pause, `--change`.
- [Docker Docs — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/): xem thay đổi filesystem của container.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): giới hạn artifact trong image cuối.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): cấp secrets an toàn hơn cho bước build.
