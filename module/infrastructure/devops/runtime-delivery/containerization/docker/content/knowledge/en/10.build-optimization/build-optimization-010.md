# Đọc kết quả bản dựng để tìm bước chậm và bước bị mất cache

## 1. Mục tiêu và tình huống thực tế

Một nhóm phát triển có Dockerfile chỉ vài chục dòng, nhưng trong CI mỗi lần build lại kéo dài nhiều phút. Lần chạy trên laptop chỉ mất vài giây, còn lần chạy trong pipeline mất vài phút. Đổi một dòng trong mã nguồn cũng khiến bước cài thư viện chạy lại, mặc dù tệp khai báo dependency không thay đổi. Những hiện tượng đó không thể xử lý hiệu quả chỉ bằng lời khuyên “dùng image nhỏ hơn” hoặc “bật cache”.

Để tối ưu có cơ sở, trước hết phải **đọc được bản ghi tiến trình build**, xác định bước nào tốn thời gian, bước nào được tái sử dụng và **vì sao lần build sau không đạt cache hit**. Với Docker hiện đại, BuildKit hiển thị các bước theo đồ thị công việc, thường có ID dạng `#7`, mô tả thao tác, trạng thái `CACHED`/`DONE` và thời gian chạy.

Bài thuộc chương **Tối ưu bản dựng** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, nối kiến thức Dockerfile, image/layer, Docker Engine, BuildKit và Buildx với thực hành tối ưu CI, kiểm soát dung lượng, nguồn gốc dependency, bảo mật chuỗi cung ứng và xử lý lỗi triển khai.

Sau bài học, bạn có thể:

- Bật đầu ra build **`--progress=plain`** để phân tích từng bước thay vì chỉ nhìn thanh tiến độ.
- Phân biệt thời gian xử lý **build context**, tải metadata/image, `RUN`, `COPY`, build đa kiến trúc và xuất image.
- Nhận diện **cache hit**, **cache miss**, **cache invalidation** và giới hạn của thông tin `CACHED`.
- Xác định nguyên nhân: thứ tự Dockerfile sai, build context lớn, `COPY . .` quá sớm, dependency thay đổi, base image đổi, builder mới hoặc cache ngoài không được import.
- Biết khác nhau giữa **layer/instruction cache** và **cache mount** của BuildKit.
- Thực hiện bài lab đo ba trường hợp: không thay đổi đầu vào, chỉ sửa mã ứng dụng và thay file dependency.
- Đề xuất tối ưu phù hợp và kiểm tra lại bằng số liệu, không hy sinh tính tái lập hay bí mật build.

## 2. Các giai đoạn cần đọc trong một lần Docker build

Khi dùng BuildKit, lệnh build không chỉ thực thi Dockerfile tuần tự như một shell script. Builder dựng một **đồ thị phụ thuộc** từ Dockerfile và build context, có thể xử lý song song những công việc không phụ thuộc nhau, kiểm tra cache, lấy nội dung từ registry và xuất các lớp image.

```mermaid
flowchart TD
    START["docker buildx build"] --> DEF["Đọc Dockerfile và frontend"]
    START --> CTX["Đọc .dockerignore và build context"]
    DEF --> META["Tra metadata/image base từ registry hoặc cache"]
    CTX --> COPY["COPY / ADD: tính checksum đầu vào"]
    META --> DAG["Đồ thị các build steps"]
    COPY --> DAG
    DAG --> HIT{"Cache key phù hợp?"}
    HIT -->|"Có"| CACHED["CACHED: tái sử dụng kết quả"]
    HIT -->|"Không"| RUN["Thực thi RUN/COPY/ADD liên quan"]
    RUN --> STORE["Lưu kết quả vào cache nếu hỗ trợ"]
    CACHED --> EXPORT["Export image / push / load"]
    STORE --> EXPORT
```

Các pha chính thường thấy:

| Nhóm dòng tiến trình | Ý nghĩa | Dấu hiệu bottleneck |
| --- | --- | --- |
| `load build definition from Dockerfile` | Nạp Dockerfile và cú pháp frontend | Tệp không truy cập được hoặc frontend khó tải |
| `resolve image config`, `load metadata for ...` | Phân giải image nền, manifest/tag/digest | DNS, registry, xác thực hoặc mạng chậm |
| `load .dockerignore` | Đọc quy tắc loại file khỏi context | File ignore sai dẫn đến context quá lớn |
| `load build context` | Đưa các file cần thiết cho builder | Nhiều file, dung lượng lớn, thay đổi liên tục |
| `[stage n/m] COPY ...` | Sao chép tập file vào một stage | File đổi khiến cache của bước COPY và các bước sau bị ảnh hưởng |
| `[stage n/m] RUN ...` | Chạy lệnh như cài package, compile, test | Package download, compiler, I/O hoặc CPU chậm |
| `CACHED` | Kết quả của vertex được tái sử dụng | Tốt cho tốc độ, nhưng phải kiểm tra có đủ tươi và đúng input không |
| `exporting layers`, `exporting manifest` | Xuất image/config/manifest | Ghi layer, nén, tải về hoặc push có thể chiếm nhiều thời gian |
| `importing cache manifest`, `exporting cache` | Đọc/ghi cache bên ngoài | Registry cache không truy cập được hoặc overhead truyền cache |

**Điểm cốt lõi:** thời gian `docker build` đo bằng đồng hồ có thể khác tổng thời gian của các bước trong log vì BuildKit làm một số việc song song. Không cộng mọi dòng thời gian rồi mặc định đó là thời gian thực thi tổng.

## 3. Cách mở output có thể phân tích

### 3.1 Dùng BuildKit plain progress

Tại thư mục có Dockerfile:

```bash
docker build --progress=plain -t build-analysis:demo .
```

Hoặc Buildx:

```bash
docker buildx build --progress=plain --load -t build-analysis:demo .
```

- `--progress=plain` in các dòng có thể đọc, lưu và so sánh; phù hợp CI logs hơn giao diện `auto` dạng thanh tiến độ.
- `--load` yêu cầu nạp kết quả image vào local Docker image store, thường dùng cho **bản dựng một nền tảng** và builder hỗ trợ; khi build đa nền tảng/driver khác, cách xuất kết quả có thể cần `--push` hoặc `--output` thích hợp.
- `-t` đặt tên image kết quả; `.` là build context.
- Các ví dụ trên yêu cầu Dockerfile và source hợp lệ; không phải lệnh phải chạy trong thư mục repository học liệu.

Có thể đặt biến môi trường trên shell dùng cú pháp phù hợp:

```bash
BUILDKIT_PROGRESS=plain docker buildx build -t build-analysis:demo .
```

Dạng gán biến trước lệnh ở trên thuộc shell kiểu POSIX; PowerShell dùng cú pháp môi trường riêng, chẳng hạn `$env:BUILDKIT_PROGRESS = "plain"` trước khi chạy lệnh. Khi đã có `--progress=plain` trên lệnh, không cần đặt thêm biến này.

### 3.2 Đầu ra mặc định và đầu ra JSON

Trong terminal tương tác, `--progress=auto`/`tty` có thể liên tục cập nhật một vị trí trên màn hình. Khi muốn tìm nguyên nhân build chậm từ **CI**, dùng `plain` thường dễ theo dõi hơn.

Trên phiên bản Buildx hỗ trợ, có thể xem dạng tiến trình máy đọc:

```bash
docker buildx build --progress=rawjson -t build-analysis:demo .
```

`rawjson` cung cấp sự kiện tiến trình để công cụ có thể phân tích, nhưng cấu trúc và phạm vi trường phụ thuộc Buildx/BuildKit. Không suy ra đây là hệ thống metric bền vững. Nếu chỉ cần đọc thủ công, `plain` là điểm khởi đầu đơn giản.

### 3.3 Giữ điều kiện đo có thể so sánh

Trước khi đo, ghi rõ:

1. **Builder và driver:** `docker buildx ls`, `docker buildx inspect` cho biết builder đang chọn, driver và nền tảng hỗ trợ.
2. **Docker context/Engine:** `docker context show` giúp biết builder/daemon có thể nằm ở máy nào.
3. **Build command:** `--platform`, `--target`, `--build-arg`, `--pull`, `--no-cache`, cache-from/to và output.
4. **Đầu vào:** commit, Dockerfile, `.dockerignore`, dependency lockfile, base image tag/digest.
5. **Trạng thái cache:** builder hiện có cache nào, dùng cache nội bộ hay remote.
6. **Môi trường:** CPU, RAM, storage, mạng tới registry và tải đồng thời của runner.

Một bản build “chậm hơn hôm qua” chưa chứng minh Dockerfile tệ hơn nếu hôm qua cache đã ấm, còn hôm nay CI tạo builder mới hoặc mạng registry đang chậm.

## 4. Đọc một đoạn BuildKit log điển hình

Ví dụ **đầu ra minh họa**, không phải kết quả chạy thực tế; ID và thời gian sẽ thay đổi giữa các builder:

```text
#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 618B done
#1 DONE 0.0s

#2 [internal] load metadata for docker.io/library/python:3.13-slim-bookworm
#2 DONE 1.7s

#3 [internal] load .dockerignore
#3 transferring context: 96B done
#3 DONE 0.0s

#4 [internal] load build context
#4 transferring context: 2.8kB done
#4 DONE 0.1s

#5 [1/5] FROM docker.io/library/python:3.13-slim-bookworm
#5 CACHED

#6 [2/5] WORKDIR /app
#6 CACHED

#7 [3/5] COPY requirements.txt ./
#7 CACHED

#8 [4/5] RUN pip install -r requirements.txt
#8 CACHED

#9 [5/5] COPY app.py ./
#9 DONE 0.1s

#10 exporting to image
#10 exporting layers 0.1s done
#10 DONE 0.3s
```

### 4.1 Đọc ID, mô tả và trạng thái

- `#8` là ID **vertex** BuildKit dùng để gắn các dòng liên quan. Nó không phải layer ID cố định hay số lệnh Dockerfile bất biến.
- `[4/5]` thể hiện vị trí công việc trong stage được trình bày, không có nghĩa toàn bộ quá trình build luôn chạy đúng thứ tự in.
- `RUN pip install ...` là thao tác logic. `CACHED` nghĩa builder **không phải thực thi lại thao tác đó trong lần build này** vì có kết quả được tái sử dụng.
- `DONE 0.1s` cho biết công việc hoàn thành, nhưng thời gian đó không chắc là CPU time của riêng chương trình; có thể gồm truyền dữ liệu, chờ I/O và overhead.
- `COPY app.py` chạy lại nhưng `RUN pip install` vẫn `CACHED` là trạng thái **mong muốn** khi chỉ thay mã ứng dụng.

### 4.2 Dòng `transferring context` quan trọng thế nào?

`transferring context: 2.8kB` cho thấy lượng dữ liệu builder nhận trong phần build context của lần đó. Với BuildKit, context có thể được truyền theo nhu cầu, do cache và loại source, nên không nên lấy một dòng duy nhất làm phép đo tuyệt đối tổng kích thước thư mục repository.

Nếu log báo chuyển hàng trăm MB hoặc mất lâu, cần kiểm tra `.dockerignore`, build context và các lệnh `COPY`. Repository có `node_modules`, `.git`, video, log hoặc artifact build cũ rất dễ gây overhead hoặc cache invalidation không mong muốn.

### 4.3 Một lần build nhanh có thể vẫn pull base image?

`CACHED` ở một bước Dockerfile không có nghĩa **mọi hoạt động** đều không dùng mạng. Builder có thể vẫn cần phân giải metadata tag từ registry hoặc import cache bên ngoài; những thao tác này xuất hiện ở các vertex `[internal]` riêng.

Ngược lại, một bước `RUN` không hiện `CACHED` chưa chắc vì Dockerfile “sai”: lần đầu builder chưa có kết quả phù hợp hoặc base image đã đổi là nguyên nhân hợp lệ.

### 4.4 Bảng đọc nhanh các dấu hiệu

| Dấu hiệu trong log | Diễn giải ban đầu | Việc kiểm tra tiếp |
| --- | --- | --- |
| `#N CACHED` | Có kết quả cache cho vertex | Cache có dựa trên đầu vào đúng và đã được cập nhật không? |
| `#N DONE 87.4s` ở `RUN pip install` | Cài phụ thuộc là bước chậm | Download, wheel build, DNS/proxy, platform, cache mount |
| `load build context ... 500MB` | Builder nhận lượng context đáng kể | `.dockerignore`, file cần COPY, tệp phát sinh không cần thiết |
| `load metadata ... DONE 40s` | Phân giải metadata base chậm | Registry, mạng, auth, DNS, proxy và khả năng cache |
| `COPY . .` không `CACHED` mỗi build | Đầu vào COPY thay đổi hoặc cache không tồn tại | Tệp nào đổi, build context, git metadata, file sinh ra |
| Nhiều bước sau một `RUN` chạy lại | Một step thượng nguồn làm mất cache | Tìm **bước đầu tiên** không được cache, không chỉ bước đắt nhất |
| `exporting layers` tốn nhiều thời gian | Export/compress/write image có chi phí lớn | Kích thước layer, output mode, disk/registry throughput |
| `importing cache manifest` lỗi | Cache ngoài không được lấy thành công | Ref, credentials, registry support, cache type, builder |
| Build AMD64 nhanh, ARM64 qua giả lập chậm | Compiler/tool chạy dưới emulation | Cross-compile hoặc builder native phù hợp |

## 5. Cách xác định bước chậm, không nhầm triệu chứng với nguyên nhân

### 5.1 Phân loại chi phí theo giai đoạn

Đọc log theo nhóm:

1. **Trước Dockerfile RUN:** thời gian tạo context, nạp Dockerfile, resolve image metadata, download image layers.
2. **Giữa Dockerfile:** dependency installation, compilation, asset build, test, file COPY.
3. **Sau khi stage xong:** export layers, write manifest, load vào Docker Engine, push tới registry hoặc xuất cache.
4. **Vượt ngoài builder:** runner khởi động, chờ CI resource, login registry và các bước deploy.

Nếu tổng pipeline mất 10 phút nhưng BuildKit log chỉ ghi vài chục giây, cần đo phần **ngoài** Docker build trước khi sửa Dockerfile.

### 5.2 Tìm bước đầu tiên làm mất cache

Khi so sánh hai lần build có cùng Dockerfile, hãy đi từ những bước sớm nhất:

- Base image tag/digest có đổi không?
- `COPY requirements.txt` có còn `CACHED`?
- `RUN pip install` có mất cache sau khi file dependency đổi không?
- `COPY app.py` có mất cache vì bạn thực sự sửa code không?
- Có bước `COPY . .` sao chép cả file phát sinh ở mỗi build và làm mọi bước sau đó chạy lại không?

**Bước chậm nhất** có thể là `RUN npm ci`, nhưng **nguyên nhân** khiến nó chạy lại có thể nằm ở `COPY . .` **trước** đó. Tối ưu thứ tự Dockerfile thường quan trọng hơn việc thay lệnh cài dependency.

### 5.3 Độ trễ không bằng tổng thời gian vertex

BuildKit có thể tải metadata và xử lý source song song. Một vertex ghi `DONE 20s` có thể chạy đồng thời với vertex khác ghi `DONE 15s`; tổng wall-clock không nhất thiết 35 giây.

Khi quyết định ưu tiên, hãy:

- Đo **wall-clock** toàn lệnh build.
- Xem các vertex dài nhất trong output plain.
- Tìm **đường phụ thuộc quan trọng** khiến stage cuối phải chờ.
- Chỉ sửa một yếu tố mỗi lần rồi chạy lại trong cùng điều kiện.

Nếu mạng tới registry chậm, việc tăng CPU cho Dockerfile compile có thể không cải thiện thời gian tổng. Nếu `exporting` chậm, thay thứ tự `RUN` cũng có thể không giải quyết.

## 6. Cache của BuildKit hoạt động ở mức nào?

Builder xây dựng cache key cho các bước từ nhiều yếu tố: chỉ thị Dockerfile, cấu hình stage, kết quả parent, đầu vào của `COPY`/`ADD`, build args và các thông số liên quan.

Khi một bước có cache key khớp với kết quả được lưu và có thể truy xuất, BuildKit sử dụng lại kết quả đó thay vì chạy lại thao tác. Khi **cache miss**, BuildKit phải thực hiện bước và có thể làm các bước phụ thuộc phía sau mất cache theo.

### 6.1 Điều gì thường làm cache miss?

| Thay đổi | Khả năng ảnh hưởng cache | Ghi chú |
| --- | --- | --- |
| Sửa `requirements.txt` rồi `COPY` file đó | `COPY` và `RUN pip install` kế tiếp mất cache | Hợp lý vì input dependency đã đổi |
| Sửa `app.py` nhưng `RUN pip install` nằm **trước** `COPY app.py` | Thường chỉ `COPY app.py` và các bước phụ thuộc sau đó miss | Mẫu mong muốn |
| `COPY . .` trước cài dependency | Thay mã nguồn có thể khiến `RUN pip install` miss | Cần tách COPY dependency manifest |
| Sửa Dockerfile `RUN` command | Vertex RUN và các bước phụ thuộc sau có thể miss | Cache key gồm mô tả thao tác |
| Thay `ARG` được sử dụng ở bước liên quan | Có thể làm các bước liên quan miss | Phụ thuộc phạm vi và cách ARG tham gia cache key |
| Đổi base image/digest | Các bước dựa trên base có thể phải tính lại | Không phải lúc nào tag cố định cũng đồng nghĩa digest cố định |
| Builder CI mới không import cache cũ | Hầu hết các bước sẽ chạy lại | Cache không tự xuất hiện trên máy mới |
| Sửa `.dockerignore` làm thay đổi file đầu vào COPY | Có thể thay đổi checksum bước COPY | Context rộng và thay đổi liên tục làm cache kém ổn định |
| Chạy `--no-cache` | Bỏ tái sử dụng cache kết quả build thích hợp | Là phép thử cold-ish, không phải tối ưu hiệu năng |
| Pull base mới với `--pull` | Có thể thay đổi parent image | Cần làm để cập nhật bản vá nhưng ảnh hưởng cache là hợp lý |

**Không đánh đồng mtime với nội dung.** Với `COPY`/`ADD`, BuildKit/Docker tính thông tin liên quan đến tập file để xác định cache; **chỉ thay thời gian sửa đổi của file, không đổi các thuộc tính/nội dung liên quan, thường không đủ để làm cache miss**. Ngược lại, chmod, thay nội dung hoặc thay các file nằm trong phạm vi COPY có thể làm cache miss.

### 6.2 Build cache không tự phát hiện dữ liệu từ Internet trong `RUN`

Ví dụ:

```dockerfile
RUN curl -fsSL https://example.invalid/script.sh -o /tmp/script.sh
```

Nếu Dockerfile và input cache key không đổi, builder có thể trả kết quả `CACHED` mà **không truy cập lại URL**. Điều này có lợi cho tốc độ nhưng nguy hiểm nếu bạn tưởng mỗi build luôn lấy bản cập nhật mới.

Đối với dependency, ưu tiên **khóa phiên bản và checksum**, giữ lockfile trong source control, quản lý nguồn tin cậy và chủ động cập nhật. Tránh lệnh tải script không kiểm soát từ mạng vào image. Không dùng `--no-cache` như giải pháp thay thế cho việc quản lý dependency an toàn.

### 6.3 Cache miss có thể là kết quả đúng

Một bản vá base image hoặc thay lockfile nên tạo ra các bước build mới. Mục tiêu tối ưu không phải đạt 100% `CACHED` trong mọi tình huống, mà là:

- Khi **input logic không đổi**, tận dụng cache phù hợp.
- Khi **input quan trọng đổi**, thực thi lại đúng bước cần cập nhật.
- Không làm các bước nặng mất cache chỉ vì thay file không liên quan.
- Không chấp nhận cache cũ che lấp yêu cầu vá lỗi hoặc nâng dependency.

## 7. Thứ tự Dockerfile quyết định phạm vi invalidation

### 7.1 Mẫu chưa tối ưu

Ví dụ Dockerfile dùng Python dependency:

```dockerfile
FROM python:3.13-slim-bookworm
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python", "app.py"]
```

Nhược điểm: khi sửa `app.py` hoặc file bất kỳ trong tập được `COPY . .` sao chép, kết quả bước COPY có thể đổi. Vì bước `RUN pip install` nằm sau COPY, nó có thể bị chạy lại dù `requirements.txt` không đổi.

Nếu source có nhiều file phát sinh như `.git`, `__pycache__`, test reports hoặc virtual environment, tình hình càng khó đoán.

### 7.2 Mẫu tách dependency và source

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm
WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY app.py ./
USER 65532:65532
CMD ["python", "app.py"]
```

Ưu điểm:

1. `COPY requirements.txt` chỉ phụ thuộc file khai báo dependency.
2. `RUN pip install` có thể **CACHED** khi manifest không thay đổi và builder có cache phù hợp.
3. `COPY app.py` đặt **sau** cài dependency, vì thế sửa app thường không làm lại bước cài thư viện.
4. BuildKit cache mount cho phép tái sử dụng các file download/cache của pip **khi RUN thật sự cần chạy lại**.
5. Chạy ứng dụng dưới UID/GID không phải root khi không cần quyền root.

**Lưu ý:** `pip install` trong ví dụ ghi package vào các vị trí site-packages của image, còn cache mount chỉ giữ cache tải về của pip; các package đã cài vẫn nằm trong image layer kết quả RUN. Với ứng dụng thật, cần có lockfile/phiên bản được kiểm soát, chọn base còn hỗ trợ và quét bảo mật.

### 7.3 Mẫu `.dockerignore`

Một file `.dockerignore` ở root build context có thể bắt đầu bằng:

```dockerignore
.git
.venv
__pycache__/
*.pyc
.pytest_cache/
.coverage
dist/
build/
node_modules/
*.log
```

Chỉ loại những gì **không cần** để build. Không copy nguyên danh sách ignore sang mọi dự án: có project cần các artifact được tạo từ trước hoặc metadata Git cho versioning; khi đó phải thiết kế cách đưa chúng vào build có kiểm soát.

`.dockerignore` giúp giảm dữ liệu được gửi, giảm nhiễu cache và tránh vô tình đưa file nhạy cảm vào context. Tuy nhiên **không coi .dockerignore là ranh giới bảo mật tuyệt đối**: không đưa secret vào source/build context, và dùng BuildKit secrets cho thao tác cần xác thực.

### 7.4 Khi có nhiều thư mục source

Nếu chỉ cần đưa `src/` và một số file cấu hình, `COPY src/ ./src/` thường có phạm vi thay đổi rõ hơn `COPY . .`. Tuy vậy, cần kiểm tra đủ file cho build/test để không tạo image thiếu runtime resources.

Ở dự án monorepo, cần chọn **build context** phù hợp thay vì luôn truyền toàn bộ repository. Không được bỏ file dependency/lockfile dùng chung hoặc dữ liệu cần thiết chỉ để đạt cache hit.

## 8. Cache mount và layer cache: hai cơ chế khác nhau

BuildKit hỗ trợ `RUN --mount=type=cache` để giữ thư mục cache phục vụ các lệnh như pip, npm, Go hoặc package manager.

```dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

Phân biệt:

| Cơ chế | Khi nào được dùng? | Ví dụ |
| --- | --- | --- |
| **Build step/layer result cache** | Khi cache key khớp và kết quả còn khả dụng, bước `RUN` được bỏ qua | Log hiện `CACHED`, không chạy pip |
| **Cache mount** | Khi lệnh `RUN` cần thực thi, tool bên trong có thể dùng nội dung cache của thư mục mount | Lockfile đổi, pip chạy lại nhưng tải package nhanh hơn vì còn wheel/download cache |
| **External cache import/export** | Đưa kết quả build/cache record giữa builder/runner nếu cấu hình và quyền cho phép | CI nhận `--cache-from` từ registry |
| **Registry/image store** | Lưu hoặc phân phối image/artifact | `--push`, `--load`, không đồng nhất với mọi dạng BuildKit cache nội bộ |

`RUN --mount=type=cache` **không tự đảm bảo** `RUN` hiện `CACHED`: đó là hai lớp tối ưu riêng. Cache mount không được cam kết tồn tại vĩnh viễn; BuildKit có thể dọn nó, hoặc runner mới không có dữ liệu mount. Công việc build phải **đúng ngay cả khi mount rỗng**.

Đối với cache mount dùng chung, việc truy cập đồng thời có thể gây xung đột với công cụ không an toàn khi ghi cùng thư mục; Dockerfile hỗ trợ cấu hình `sharing` thích hợp như `locked` khi cần. Không truyền secret vào cache mount rồi coi nó được bảo vệ như secret mount.

### 8.1 Không dùng `--no-cache-dir` của pip nếu muốn lưu pip cache

Ví dụ:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

Nếu thêm `pip install --no-cache-dir`, pip không dùng cache tải về theo cách mong đợi, khiến cache mount kém giá trị. Khi dùng BuildKit cache mount, nội dung cache tải về không nằm trong final image layer theo cách thông thường nên không cần `--no-cache-dir` chỉ để tránh phình image.

### 8.2 `--no-cache` và cache mount

Lệnh:

```bash
docker buildx build --no-cache --progress=plain -t build-analysis:nocache .
```

yêu cầu builder không tái sử dụng cache kết quả các bước build theo cơ chế liên quan. Tuy nhiên, cache mount có thể vẫn có dữ liệu được lưu từ những lần build trước tùy builder và cấu hình. Vì vậy “dùng `--no-cache`” không đồng nghĩa một phép đo **cold build tuyệt đối** từ môi trường hoàn toàn sạch.

Tránh dùng `--no-cache` cho mọi build CI: điều đó thường triệt tiêu ưu điểm của layer cache và có thể tăng tải mạng/package registry. Dùng có chủ đích để phân tích hoặc khi phải làm mới nội dung.

## 9. Thực hành: xác định cache miss qua ba lần build

**Mục tiêu:** đối chiếu BuildKit output khi (A) đầu vào không đổi, (B) chỉ mã ứng dụng đổi, (C) file dependency đổi. Thực hành trên **Docker Engine thử nghiệm** và thư mục lab riêng, không chạy lệnh dọn cache của builder chung.

**Điều kiện:** Docker CLI và Buildx hoạt động, Engine pull được `python:3.13-slim-bookworm` và có mạng tới package index khi cài Flask. Lệnh dùng shell kiểu POSIX; trên PowerShell có thể chạy từng dòng riêng thay vì nối bằng dấu gạch chéo ngược.

### 9.1 Tạo ba file

File `requirements.txt` (chỉ để học, tổ chức thực tế cần cập nhật phiên bản an toàn theo quy trình):

```text
Flask==3.1.0
```

File `app.py`:

```python
from flask import Flask

app = Flask(__name__)

@app.get("/")
def index():
    return "version-a\n"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm
WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY app.py ./
USER 65532:65532
EXPOSE 8080
CMD ["python", "app.py"]
```

Tùy chọn: thêm `.dockerignore` ở thư mục lab để loại `.git`, `__pycache__` và các file không cần. Flask development server chỉ phục vụ bài lab; không nên dùng làm production server.

### 9.2 Build A1: ghi nhận baseline

Trong thư mục chứa ba file:

```bash
docker context show
docker buildx ls
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

Ghi lại:

- Thời gian `load metadata`, `load build context`.
- Thời gian `COPY requirements.txt`.
- Thời gian `RUN ... pip install`.
- Thời gian `COPY app.py` và `exporting to image`.
- Vertex nào có `CACHED`.

**Chú ý:** lần A1 chưa chắc là “cold build” vì builder có thể đã cache cùng image và source từ lần trước. Không xóa cache toàn hệ thống để ép cold build; chỉ ghi rõ trạng thái cache quan sát được.

### 9.3 Build A2: không sửa file nào

```bash
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

Kỳ vọng khi builder/cache không đổi: nhiều bước Dockerfile có thể hiện `CACHED`, trong đó có `RUN pip install`. Vẫn có thể thấy thời gian resolve metadata và export, vì đó là công việc độc lập với việc thực thi lại pip.

Nếu A2 không có cache hit, kiểm tra: builder đã đổi chưa, flag build có khác A1 không, base image có đổi không, file trong build context có bị công cụ khác cập nhật không?

### 9.4 Build B: chỉ sửa nội dung `app.py`

Thay duy nhất chuỗi phản hồi từ `version-a` sang `version-b` trong `app.py`, không đổi `requirements.txt`.

```python
@app.get("/")
def index():
    return "version-b\n"
```

Đây là **đoạn thay thế trong file đang có**, không phải file app.py hoàn chỉnh cần ghi đè. Build lại:

```bash
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

Kết quả kỳ vọng:

| Step | Sau khi chỉ sửa app.py |
| --- | --- |
| `COPY requirements.txt ./` | Thường `CACHED` |
| `RUN ... pip install -r requirements.txt` | Thường `CACHED` |
| `COPY app.py ./` | Thực thi lại vì input đổi |
| `exporting to image` | Có thể tạo/export layer hoặc manifest mới |

Nếu `pip install` cũng chạy lại, hãy tìm biến khác đã đổi: base tag mới, builder/cache khác, Dockerfile khác, `requirements.txt` thay đổi, hoặc cache record bị dọn.

### 9.5 Build C: sửa dependency input

Thay đổi `requirements.txt` theo một phiên bản đã được xác minh và cho phép trong môi trường lab, hoặc bổ sung package được quản lý, rồi build:

```bash
docker buildx build --progress=plain --load -t build-inspect-010:demo .
```

`COPY requirements.txt` và `RUN pip install` sẽ cần kết quả mới nếu file thực sự thay đổi. **Cache mount** `/root/.cache/pip` vẫn có thể giúp pip tái sử dụng package đã tải; nhưng `RUN` **không còn `CACHED`** khi đầu vào dependency đổi.

Không thêm package tùy tiện từ nguồn không xác thực; trong pipeline thực tế nên khóa dependency transitive bằng công cụ/lockfile phù hợp và rà soát bản vá.

### 9.6 Bảng ghi chép khi thực hành

Điền theo **log thực tế**, không đoán số giây:

| Quan sát | Build A1 | Build A2 | Build B | Build C |
| --- | --- | --- | --- | --- |
| Builder/cache source có giữ nguyên không? | | | | |
| `load metadata` (thời gian) | | | | |
| `load build context` (thời gian/bytes) | | | | |
| `COPY requirements` (CACHED hay DONE) | | | | |
| `RUN pip install` (CACHED hay DONE, thời gian) | | | | |
| `COPY app.py` (CACHED hay DONE) | | | | |
| `exporting` (thời gian) | | | | |
| Tổng thời gian wall-clock | | | | |

**Kết luận mong đợi:** tối ưu tốt không có nghĩa mọi bước luôn `CACHED`; nó có nghĩa thay đổi mã không buộc cài lại dependency, còn thay đổi dependency phải được thực thi đúng. Số liệu đo giúp xác nhận điều này.

### 9.7 Kiểm tra image sau build

```bash
docker image inspect build-inspect-010:demo
docker image history build-inspect-010:demo
```

Lệnh `history` cho hình dung các lệnh/layer của image, nhưng **không phải** bộ đếm cache hit/miss hoặc thời gian BuildKit từng vertex. Một `RUN` hiện trong image history không chứng minh nó thực thi lại trong lần build gần nhất.

Có thể xóa riêng image **do lab tạo** khi không còn cần:

```bash
docker image rm build-inspect-010:demo
```

Không xóa `python:3.13-slim-bookworm` hoặc xóa toàn bộ builder cache chỉ để dọn bài lab khi Engine dùng chung.

## 10. CI dùng builder mới: vì sao local nhanh nhưng pipeline chậm?

Ở laptop, builder thường giữ cache qua nhiều lần chạy. Với CI dùng runner tạm thời, mỗi job có thể khởi động builder mới với cache trống. Dù Dockerfile có thứ tự tốt, `RUN pip install` vẫn phải chạy lại nếu không có nguồn cache được import.

### 10.1 Phân biệt các điểm mất cache trong CI

Khi A2 ở local có `CACHED` nhưng CI không, kiểm tra theo trình tự:

1. CI có sử dụng cùng Dockerfile/context/lockfile và target platform không?
2. Runner có tạo builder mới mỗi job không?
3. Có cấu hình `--cache-from` để import cache phù hợp không?
4. Cache reference ở registry đã được xuất trước đó và có đủ quyền đọc không?
5. Có thông báo `importing cache manifest` thành công hay lỗi authentication/network?
6. Cấu hình `--cache-to` có lưu kết quả cần dùng không, đúng stage và đúng scope/branch không?
7. Image base hoặc build args ở CI có khác laptop không?
8. CI có chủ động truyền `--no-cache` hoặc ép `--pull` trong lúc cần đánh giá warm cache không?

### 10.2 Ví dụ registry-backed cache của Buildx

Một ví dụ cú pháp cho môi trường **đã cấp quyền registry**:

```bash
docker buildx build \
  --progress=plain \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --push \
  -t registry.example.com/team/app:1.0 .
```

Đây là **ví dụ minh họa**, không chạy nguyên trạng: registry.example.com phải được thay bằng registry thực, credentials phù hợp và chính sách ghi đè cache riêng. Hình thức cache export/import được hỗ trợ tùy builder driver, cấu hình và registry; không được giả định mọi phiên bản/driver đều cho phép `type=registry`.

Ý nghĩa:

- `--cache-from` yêu cầu BuildKit tìm cache result đã được xuất ở reference chỉ định.
- `--cache-to` xuất metadata/nội dung cache để build sau có thể dùng lại.
- `mode=max` hướng tới xuất thêm cache cho các bước/stage phù hợp (khác mức mặc định tối thiểu), hữu ích với multi-stage build nhưng có thể tăng dung lượng và chi phí.
- `--push` phát hành image output đến registry; việc build cache và image output là **hai khái niệm khác nhau**.

Một reference cache dùng chung có thể bị ghi đè bởi pipeline khác. Cần thiết kế nhánh/cache scope, phân quyền và chính sách retention để tránh xung đột và cache poisoning.

### 10.3 Không mọi lần import cache đều là cache hit

Log có dòng `importing cache manifest` **không chứng minh** `RUN` sẽ `CACHED`. Input vẫn cần khớp: base image, lockfile, build args, platform, frontend và các yếu tố liên quan. Khi cache record phù hợp không có hoặc không truy cập được, builder phải chạy lại.

Ngược lại, cache remote còn có chi phí mạng. Với build rất nhỏ, thời gian tải/import cache có thể lớn hơn lợi ích thu được; phải đo trước khi mở rộng cấu hình.

## 11. Những bottleneck ngoài `RUN`: context, base, export, platform

### 11.1 Build context lớn

Dấu hiệu:

```text
#4 [internal] load build context
#4 transferring context: 462.3MB 18.6s
```

Các con số minh họa. Nguyên nhân thường là build context bao gồm file không cần thiết hoặc bị tạo lại mỗi lần. Hướng xử lý:

- Thêm `.dockerignore` và chỉ định đúng source cần COPY.
- Chọn build context hẹp nếu monorepo cho phép.
- Không dùng `COPY . .` khi chỉ cần vài thư mục.
- Tránh tạo artifact lớn trong context trước build nếu không thật sự cần.

### 11.2 Base image metadata hoặc pull chậm

Dấu hiệu `load metadata for ...` lâu hoặc lỗi `401`, `429`, DNS/proxy. Hướng kiểm tra:

- Registry endpoint, quyền pull, throttling/rate limit.
- Docker context và builder có mạng giống bạn nghĩ không.
- Tag/digest có thực sự tồn tại trên target platform không.
- Base image có đang được update hoặc repo đã ngừng hỗ trợ không.

Không khắc phục bằng cách tắt xác thực TLS hoặc chuyển sang image không rõ nguồn gốc. Hãy chọn registry được phê duyệt, cấu hình mirror/proxy theo quy trình quản trị và quản lý credentials đúng.

### 11.3 `RUN` compile/install chậm

Cần phân biệt:

- **Download chậm:** package registry/proxy/DNS, cache package manager.
- **Compile chậm:** CPU/RAM thấp, native extension, toolchain, QEMU emulation.
- **I/O chậm:** lưu trữ runner, số lượng file quá lớn, antivirus/indexer trên host.
- **Cache miss liên tục:** Dockerfile COPY không hợp lý hoặc builder không giữ cache.

Nếu `RUN` chậm **cả khi input không đổi nhưng log cho thấy CACHED**, thời gian thực tế có thể nằm ở vertex khác. Hãy theo log thay vì suy đoán từ tên lệnh.

### 11.4 Export/push chậm

`exporting layers` hoặc `pushing layers` có thể chiếm nhiều thời gian dù toàn bộ phần build trước đó `CACHED`. Khi đó xem:

- Image/layer nào lớn, có copy nhầm toolchain hoặc test artifacts không.
- Multi-stage runtime đã loại dependency build chưa.
- Output mode: local `--load`, registry `--push`, OCI/tar có thể khác.
- Network throughput và registry region.
- Có đang push lại nội dung đã tồn tại hay bị thay đổi digest mỗi lần không.

Không dùng `docker image history` làm phép đo thời gian export; nó phục vụ quan sát cấu trúc image. Chỉ số kích thước layer và output build log giúp định hướng tối ưu.

### 11.5 Multi-platform build và giả lập

Ví dụ:

```bash
docker buildx build --progress=plain \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/app:multi .
```

Lệnh minh họa cần registry và builder đã chuẩn bị; không chạy trên môi trường chung nếu chưa được cấp quyền.

Khi target ARM64 nhưng builder vật lý AMD64, một số lệnh `RUN` có thể thực thi qua QEMU emulation và chậm đáng kể. Với Go hoặc toolchain hỗ trợ cross-compile, có thể dùng pattern `FROM --platform=$BUILDPLATFORM` cho build stage và truyền `TARGETOS`/`TARGETARCH`, rồi cho runtime stage chọn target platform. Nhưng không áp dụng máy móc cho ứng dụng cần native compilation/cgo/ABI riêng.

Mỗi nền tảng có thể tạo cache key/result khác nhau. Không so build ARM64 với AMD64 như thể cache luôn dùng chung 100%.

## 12. Chọn công cụ kiểm tra cache và lịch sử build

| Công cụ | Dùng để xem | Không thay thế |
| --- | --- | --- |
| `docker buildx build --progress=plain` | Tiến trình từng vertex, `CACHED`, `DONE` và thời gian | Profiling CPU/IO chi tiết của hệ thống |
| `docker buildx ls` | Các builder và driver đã cấu hình | Danh sách cache record chi tiết |
| `docker buildx inspect` | Builder đang chọn, endpoint/driver và platform có hỗ trợ | Xác nhận toàn bộ input build là giống nhau |
| `docker buildx du` | Dung lượng/cache record của builder khi phiên bản và driver hỗ trợ | Thời gian của từng `RUN` hoặc nguyên nhân cache miss |
| `docker image history` | Lệnh/layer của image đầu ra | Bằng chứng `RUN` được thực thi lại trong build vừa rồi |
| `docker image inspect` | Config, kích thước, ID/digest/platform của image | Lịch sử chi tiết của build |
| `docker system df` | Dung lượng image/container/volume/build cache trên Engine tương ứng | Tiến trình build hay nguồn cache của builder ngoài |
| CI timing, metrics, traces | Wall-clock và tài nguyên runner/registry | Cache key của từng instruction |

Một số phiên bản Buildx có thêm tính năng lịch sử build/inspect record riêng; chỉ dùng nếu hệ thống thực tế hỗ trợ và theo hướng dẫn phiên bản đang cài.

**Dọn cache có tác động rộng.** Các lệnh như `docker builder prune`, `docker buildx prune` hoặc `docker system prune` có thể làm mất cache đang được pipeline/đồng nghiệp dùng; `docker system prune` còn tác động đến đối tượng Docker khác. Không sử dụng chúng như bước mặc định khi chẩn đoán build chậm. Muốn xóa cache phải xác định builder, phạm vi ảnh hưởng, quyền sở hữu và kế hoạch khôi phục hiệu năng.

## 13. Bảo mật và tính tái lập khi tối ưu cache

### 13.1 Không đánh đổi tính đúng đắn để có chữ `CACHED`

Nếu `RUN apt-get update` được cache nhưng việc cài package dựa trên trạng thái repository cập nhật, kết quả build có thể không nhận bản vá mong muốn. Mặt khác, ép build lại mọi thứ ở mọi commit sẽ tốn tài nguyên và tăng tải.

Hướng cân bằng:

- Pin dependency trực tiếp và dependency transitives theo cơ chế lockfile phù hợp.
- Xác minh và quản lý base image tag/digest, có quy trình cập nhật bản vá.
- Gộp thao tác update/install liên quan trong cùng `RUN` khi dùng package manager mà thao tác update phải đi kèm install; kiểm soát version và nguồn package.
- Chạy kiểm tra bảo mật và test sau khi cập nhật dependency/base.
- Đặt cache lifetime/refresh policy phù hợp mức chấp nhận rủi ro.

### 13.2 Cache và secret

Không dùng `ARG SECRET=...` hoặc `ENV TOKEN=...` trong Dockerfile để cấp credentials cho package index: giá trị có thể lộ qua metadata, build logs hoặc lịch sử tùy cách dùng. Với BuildKit, ưu tiên:

```dockerfile
# Ví dụ pattern: lệnh dùng /run/secrets/repo_token được ứng dụng tự xử lý.
RUN --mount=type=secret,id=repo_token \
    /usr/local/bin/install-private-deps --token-file /run/secrets/repo_token
```

Đây là **pattern minh họa**, chỉ hoạt động khi image thực sự có chương trình `install-private-deps` và công cụ build được cấp secret. Ví dụ CLI cấp secret từ biến môi trường:

```bash
docker buildx build --secret id=repo_token,env=REPO_TOKEN -t private-app:demo .
```

Secret mount chỉ tồn tại trong phiên chạy bước `RUN` theo cơ chế BuildKit, không được chủ động đưa vào layer kết quả. Tuy nhiên **thay giá trị secret không mặc nhiên đổi cache key** của bước RUN: nếu output phụ thuộc secret và cần làm mới có chủ đích, phải thiết kế cơ chế invalidation phù hợp mà không đưa nội dung secret vào ARG/log.

Không export cache chứa artifact proprietary hoặc dữ liệu nhạy cảm ra registry/public scope chưa được kiểm soát. Remote cache là một phần chuỗi cung ứng: cần bảo vệ quyền ghi, quyền đọc, nguồn của cache và quá trình xác thực.

### 13.3 Cache poisoning và quyền CI

Pipeline có thể dùng cache từ nhiều nhánh, fork hoặc môi trường không tin cậy. Nếu nhánh chưa được kiểm tra có quyền ghi đè reference cache chung mà production build import, bạn có nguy cơ sử dụng artifact không đáng tin.

Nên áp dụng:

- Scope cache theo nhánh/tính tin cậy, không cho workflow không đáng tin ghi vào cache production.
- Quyền registry tối thiểu, tránh đưa credentials write vào job public không cần thiết.
- Cơ chế xác minh artifact và builder/CI provenance theo chính sách.
- Không bỏ qua build/test/security scan chỉ vì layer được `CACHED`.

Tối ưu hiệu năng là **một phần** của mục tiêu phát hành image đúng, có thể truy vết và an toàn, không phải mục tiêu duy nhất.

## 14. Bảng xử lý sự cố khi đọc build output

| Biểu hiện | Nguyên nhân có thể | Cách xác minh và cải thiện |
| --- | --- | --- |
| Mỗi build đều chạy lại `pip install` | `COPY . .` đặt trước RUN, lockfile đổi hoặc builder không giữ cache | Tìm step đầu tiên miss, tách COPY dependency, so builder và input |
| Local `CACHED`, CI luôn `DONE 100s` | CI runner tạm thời/builder mới không import remote cache | Kiểm tra `buildx ls`, `--cache-from`, log import và quyền registry |
| `load build context` tốn hàng chục giây | Context lớn, artifact/build output bị include | Kiểm tra `.dockerignore`, phạm vi COPY/context, file sinh tự động |
| `load metadata` chậm | Registry/DNS/proxy/auth hoặc nền tảng không tồn tại | Kiểm tra nguồn image, network từ builder và credentials |
| Chỉ sửa README nhưng bước build tốn CPU chạy lại | README nằm trong `COPY . .` sớm | Giới hạn phạm vi COPY, đặt dependency và compile trước input không liên quan nếu logic cho phép |
| `RUN` không `CACHED` dù source không đổi | Base/tag cập nhật, args khác, thay builder, cache bị dọn | So digest, CLI flags, lockfile, cache state; không giả định lệnh giống là input giống |
| `RUN` đã miss nhưng package download nhanh | Cache mount hiệu quả | Đọc log: lệnh thực thi lại nhưng package manager dùng local cache |
| `RUN` đã `CACHED` nhưng pipeline vẫn chậm | Metadata, context, export/push hoặc CI overhead | Đo ngoài RUN, wall-clock, registry/network |
| `exporting layers` chậm | Image/layer quá lớn, I/O hoặc push yếu | Multi-stage, kiểm tra layer size, registry throughput |
| Build multi-platform rất chậm | Chạy compiler qua emulation, nền tảng khác cache | Kiểm tra `--platform`, native builder, cross-compile phù hợp |
| Dùng `--no-cache` mà vẫn nhanh hơn kỳ vọng | Cache mount/package proxy/layer base vẫn có ích | Phân biệt cold step cache với cache download/tooling |
| Đã thêm `--cache-from` nhưng không thấy hit | Ref không tồn tại, auth sai, import lỗi, cache key mismatch | Xem log import, cache ref, platform, base và build args |
| Thấy `CACHED` nhưng dependency đã có bản vá mới | Cache không tự nhận thay đổi upstream | Pin version, lên lịch update base/deps, kiểm thử và scan |
| Dung lượng BuildKit cache tăng quá cao | Nhiều output/platform, retention chưa được quản trị | Quan sát `buildx du`, lập chính sách GC theo builder thay vì prune bừa |
| Không biết bước nào chậm vì chỉ có thanh tiến độ | Build đang dùng TTY progress hoặc log bị rút gọn | Chạy lại với `--progress=plain`, giữ output đầy đủ trong CI |
| File source không vào image dù build nhanh | `.dockerignore` loại nhầm hoặc COPY thiếu | Xem nội dung context, Dockerfile COPY, test chạy image |
| Build khác nhau giữa máy dù cùng tag | Base tag thay, platform khác hoặc dependency không khóa | Ghi digest/lockfile/platform và kiểm tra provenance |

## 15. Quy trình tối ưu có thể áp dụng cho dự án thật

Có thể sử dụng quy trình điều tra 8 bước:

1. **Xác định mục tiêu:** giảm wall-clock CI, giảm network, giảm image size hay giảm tải builder. Các mục tiêu có thể khác nhau.
2. **Thu log có thể đọc:** bật `--progress=plain`; ghi build command và thời điểm.
3. **Ghi context:** builder/driver, Docker Engine, platform, Dockerfile, lockfile, base digest, cache source và runner.
4. **Phân loại thời gian:** metadata/context, build steps, export/cache export, overhead ngoài build.
5. **Xác định cache miss đầu tiên:** tìm input hoặc parent thay đổi trước khi đến bước đắt.
6. **Sửa ít nhất một nguyên nhân:** tách COPY, thêm `.dockerignore`, cache mount, cache import phù hợp hoặc tối ưu công cụ compile.
7. **Đo lặp lại:** cùng builder và input, so build ổn định và build với thay đổi source/dependency có chủ đích; so cả wall-clock lẫn các vertex.
8. **Giữ tính đúng và an toàn:** khóa dependency, scan/test image, bảo vệ secrets và cache, giám sát kết quả khi triển khai.

### Ví dụ phân tích nhanh

Một bản build có ba điểm đáng chú ý:

```text
#4 [internal] load build context
#4 transferring context: 850MB 22.0s
#9 [build 4/6] RUN npm ci
#9 DONE 95.0s
#15 exporting to image
#15 DONE 27.0s
```

Một người vận hành mới có thể vội chỉnh `npm ci` vì `95s` là dòng lớn nhất. Nhưng người có phương pháp sẽ kiểm tra:

- Vì sao context là **850 MB**? Có thể đã sao chép cả `node_modules` hoặc `.git`.
- `RUN npm ci` có `CACHED` ở lần build không đổi không? Nếu không, tìm bước COPY trước đó.
- `exporting` mất 27 giây do image runtime chứa quá nhiều artifact hay do I/O?
- Nếu đang có CI runner mới, build cache có được import hay không?

Đôi khi chỉ tách `COPY package*.json` trước `RUN npm ci`, đặt `COPY . .` sau và thêm `node_modules/` vào `.dockerignore` đã sửa phần lớn nguyên nhân. Nhưng cần **đo lại** thay vì mặc định kết quả đúng trong mọi dự án.

## 16. Câu hỏi tự kiểm tra

1. **Vì sao bật `--progress=plain`?** Để nhìn rõ từng vertex BuildKit, trạng thái `CACHED`/`DONE`, thời gian và các thao tác metadata/context/export.
2. **`#8 CACHED` nghĩa là gì?** BuildKit tái sử dụng kết quả của bước đó; không chạy lại lệnh của bước ấy trong build hiện tại.
3. **`RUN pip install` vẫn chạy lại sau khi đổi `app.py` có thể do đâu?** Một nguyên nhân phổ biến là `COPY . .` đứng trước RUN; cũng cần kiểm tra builder, base, args và dependency input.
4. **Vì sao `COPY requirements.txt` nên đứng trước `RUN pip install`, còn `COPY app.py` đứng sau?** Để thay mã app không vô hiệu hóa cache cài dependency nếu dependency manifest không đổi.
5. **Thay mtime file có nhất thiết làm `COPY` cache miss không?** Không. Docker/BuildKit không chỉ dựa vào mtime trong việc xác định checksum liên quan.
6. **`RUN --mount=type=cache` khác `CACHED` thế nào?** Cache mount giúp chương trình tái sử dụng file khi RUN thực thi; `CACHED` nghĩa là RUN được bỏ qua vì kết quả build được tái sử dụng.
7. **`--no-cache` có bảo đảm môi trường hoàn toàn không cache không?** Không. Package-manager cache mounts, base image và các hệ thống cache khác có thể vẫn tồn tại.
8. **CI dùng runner mới mỗi lần thì làm sao có cache hit?** Cần lưu/import cache phù hợp, ví dụ qua registry cache, khi driver và quyền hỗ trợ.
9. **Đo thời gian build bằng cách cộng mọi vertex có chính xác không?** Không hẳn, vì BuildKit có thể xử lý song song; cần đo wall-clock toàn lệnh.
10. **Vì sao `--pull` có thể khiến nhiều bước phải build lại?** Base image có thể được cập nhật nội dung, làm thay đổi parent của các bước phụ thuộc.
11. **Cache hit có chứng minh image an toàn và dependency mới nhất không?** Không; phải kiểm soát lockfile, cập nhật bản vá và scan/test.
12. **Nếu export mất nhiều thời gian dù tất cả RUN đều CACHED, nên làm gì?** Xem kích thước layer, output mode, registry/network và throughput, không chỉ sửa RUN.
13. **Build AMD64 nhanh còn ARM64 chậm thì xem gì?** Nền tảng builder/target, khả năng QEMU emulation, dependency native và chiến lược cross-compile.
14. **Vì sao không nên chạy `docker system prune` để kiểm tra cache?** Nó có phạm vi phá hủy rộng, có thể xóa dữ liệu/cache của workload khác và làm các lần build sau chậm hơn.
15. **Nếu đổi secret nhưng bước RUN vẫn CACHED thì sao?** Giá trị secret không tự làm cache key thay đổi; cần chiến lược invalidation đúng mà không lộ secret.
16. **Khi nào nên chấp nhận cache miss?** Khi đầu vào thực sự đổi, base được vá hoặc dependency cập nhật, vì tính đúng và an toàn quan trọng hơn tỷ lệ hit.

**Ghi nhớ:** Đọc build output theo **bốn vùng**: *metadata/context → các bước Dockerfile → kết quả cache → export*. Hãy tìm **bước cache miss đầu tiên** và **bước ngốn thời gian thực tế**, rồi đối chiếu với Dockerfile, builder, platform và nguồn cache. Tối ưu đúng nghĩa là **cùng đầu vào thì tái sử dụng hợp lý, đầu vào đổi thì xây dựng lại chính xác**, đồng thời giữ hiệu năng CI, khả năng bảo trì và an toàn chuỗi cung ứng.

