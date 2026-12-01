# Chọn giai đoạn đích bằng --target

## 1. Tại sao phải chọn giai đoạn đích khi build nhiều giai đoạn?

Một Dockerfile có thể vừa **biên dịch ứng dụng**, vừa **chạy kiểm thử**, vừa tạo **image runtime gọn nhẹ**. Mỗi phần có thể được đặt trong một *stage* riêng, bắt đầu bởi chỉ thị `FROM`. Khi muốn thử riêng bước biên dịch, người phát triển không cần đóng gói đến image production. Ngược lại, khi phát hành production, ta không muốn vô tình xuất một image chứa compiler, debugger và công cụ kiểm thử.

Tùy chọn **`--target`** giải quyết nhu cầu này: nó yêu cầu Docker builder tạo **kết quả của một stage được chỉ định** trong Dockerfile nhiều giai đoạn, thay vì mặc nhiên xuất stage cuối. Đây là một lựa chọn tại **thời điểm build image**, không phải tham số khởi chạy container.

Bài nằm trong chương **Build đa giai đoạn** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Việc chọn đúng target kết nối các kiến thức về Dockerfile, BuildKit/Buildx, image và layer, tối ưu cache, kiểm thử CI/CD, triển khai qua Compose và bảo mật chuỗi cung ứng.

Sau bài học, người học có thể:

1. Chỉ định stage đích bằng `docker build --target` hoặc `docker buildx build --target`.
2. Giải thích mối quan hệ giữa **stage cuối mặc định**, **stage được chọn** và **các dependency** mà builder phải thực hiện.
3. Tạo Dockerfile có `builder`, `test`, `debug`, `runtime` và kiểm chứng sự khác nhau của các kết quả build.
4. Dùng `build.target` trong Docker Compose và chọn đúng image khi CI/CD chạy nhiều target.
5. Tránh sai lầm “stage test đứng trước runtime thì test chắc chắn chạy”, “chọn target không cần build dependency” hoặc “build target test là đã chạy container test”.
6. Quan sát quá trình giải dependency/cache bằng BuildKit và hạn chế xuất nhầm image debug ra production.

> **Điều kiện thực hành:** Docker Engine chạy Linux containers, Docker CLI có Buildx khi dùng các lệnh `docker buildx`, và quyền pull image base. Các ví dụ dùng Alpine và thư mục lab riêng. Không chạy lệnh build/push vào Docker host hoặc registry production ngoài ý muốn.

## 2. Multi-stage build và quy tắc mặc định chọn stage cuối

Mỗi chỉ thị `FROM` bắt đầu một stage mới. Ta có thể đặt tên bằng `AS`:

```dockerfile
FROM alpine:3.21 AS builder
RUN mkdir -p /out && echo artifact > /out/result.txt

FROM builder AS test
RUN test -s /out/result.txt

FROM alpine:3.21 AS runtime
COPY --from=builder /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

Dockerfile trên có ba stage:

| Stage | Nhiệm vụ | Nội dung có thể xuất thành image |
| --- | --- | --- |
| `builder` | Tạo `/out/result.txt` | Base image và các artifact/build dependency của stage builder |
| `test` | Kiểm tra artifact | Trạng thái filesystem/config sau bước kiểm tra |
| `runtime` | Copy artifact cần chạy vào base image riêng | Runtime image gọn, không cần mang toàn bộ môi trường build |

Nếu không có `--target`, lệnh sau chọn **stage cuối của Dockerfile** — ở đây là `runtime`:

```bash
docker build -t myapp:default .
```

Dùng `--target` sẽ thay đổi **điểm đầu ra** của bản dựng:

```bash
docker build --target builder -t myapp:builder .
docker build --target test -t myapp:test .
docker build --target runtime -t myapp:runtime .
```

Khi target là `builder`, image được xuất từ trạng thái cuối stage `builder`; khi target `test`, image được xuất từ trạng thái cuối stage `test`, và tương tự với `runtime`. Các tag ở đây là tên local do người dùng đặt để dễ so sánh. `--target` không tự gán tag theo tên stage.

### 2.1. Cú pháp các lệnh liên quan

```text
docker build [OPTIONS] PATH | URL | -

docker build --target TEN_STAGE -t ten-image:tag CONTEXT

docker buildx build --target TEN_STAGE \
  --load -t ten-image:tag CONTEXT
```

Trong đó:

- `--target TEN_STAGE` hoặc `--target=TEN_STAGE`: tên stage cần lấy kết quả.
- `-f Dockerfile`: dùng Dockerfile khác tên mặc định, khi cần.
- `-t repository:tag`: gắn tag cho **image kết quả**; khác hoàn toàn với tên target.
- `.` cuối lệnh: **build context** là thư mục hiện tại, từ đó `COPY`/`ADD` lấy file.
- `--load` của Buildx: yêu cầu xuất kết quả build **một platform** vào local Docker image store để có thể kiểm tra bằng `docker run` (khả năng output phụ thuộc driver và cấu hình).
- `--progress=plain`: trình bày log theo từng thao tác để quan sát stage nào cần build/cache.

Trong bản dựng dùng BuildKit thông thường, `docker build` cũng chấp nhận `--target`. `docker buildx build` cho phép dùng Buildx chọn/điều khiển builder và các chế độ output phong phú hơn. Đừng nhầm `--target` với `--platform`: **target chọn stage**, còn **platform chọn OS/CPU architecture của image**.

### 2.2. Đặt tên stage thay vì dựa vào số thứ tự

Dockerfile có thể tham chiếu stage theo số thứ tự trong một số ngữ cảnh, nhưng nên đặt tên mô tả như `builder`, `test`, `runtime`:

```dockerfile
FROM alpine:3.21 AS builder
RUN echo ready > /out.txt

FROM alpine:3.21 AS runtime
COPY --from=builder /out.txt /out.txt
```

Tên stage giúp thay đổi thứ tự hoặc thêm stage mới mà ít gây nhầm lẫn. Trong CI, `--target runtime` cũng thể hiện ý định rõ hơn tham chiếu bằng chỉ số.

**Chú ý:** Nếu bạn vô tình thêm stage mới phía sau `runtime`, lệnh build **không dùng `--target`** sẽ chuyển mặc định sang stage mới đó. Pipeline phát hành nên nêu target release một cách tường minh để tránh xuất nhầm stage debug/test.

## 3. Khi chọn target, những stage nào thực sự được build?

Lệnh `--target` **không có nghĩa chỉ chạy một stage duy nhất**. Stage đích có thể cần kết quả từ các stage khác qua `FROM`, `COPY --from`, hoặc thao tác BuildKit như `RUN --mount=...from=...`. Builder vẫn phải giải các dependency đó.

Ví dụ:

```mermaid
flowchart TD
    Base["Base image Alpine"] --> Builder["builder\nTạo artifact"]
    Builder --> Test["test\nRUN kiểm tra"]
    Builder --> Debug["debug\nThêm công cụ/log"]
    Builder --> Runtime["runtime\nCOPY --from=builder"]
    RBase["Base runtime Alpine"] --> Runtime
```

Giả sử `runtime` chỉ có cạnh đến `builder`, **không có cạnh đến `test` hay `debug`**:

| Lệnh chọn target | Những stage cần đến theo dependency | Stage độc lập có thể bị bỏ qua |
| --- | --- | --- |
| `--target builder` | `builder` và base image/input của nó | `test`, `debug`, `runtime` |
| `--target test` | `builder → test` | `debug`, `runtime` |
| `--target debug` | `builder → debug` | `test`, `runtime` |
| `--target runtime` | `builder → runtime` (và base runtime) | `test`, `debug` |
| Không có `--target`, nếu `runtime` nằm cuối | Như `--target runtime` | `test`, `debug` |

**Từ khóa là _reachable dependencies_**, tức những thao tác có đường phụ thuộc dẫn đến kết quả cần xuất. Với BuildKit, một stage tồn tại trong Dockerfile nhưng **không được target tham chiếu trực tiếp hoặc gián tiếp** thường không cần thực thi.

```mermaid
flowchart LR
    Input["Input app.txt"] --> Build["builder\nCOPY + RUN"]
    Build --> Tests["test\nRUN assertions"]
    Build --> Debug["debug\nRUN inspection"]
    Build --> Runtime["runtime\nCOPY artifact"]
    Tests -. "Không có cạnh dependency" .-> Note["Chọn runtime không tự chạy test"]
    Debug -. "Không có cạnh dependency" .-> Note
```

Với **legacy builder**, lịch sử từng có hành vi xử lý các stage đứng trước target nhiều hơn mức BuildKit cần. Bài này nói về BuildKit/Buildx hiện đại: giải dependency thay vì mặc định chạy tuần tự mọi stage theo thứ tự trong file.

### 3.1. Cạnh từ `FROM`

```dockerfile
FROM alpine:3.21 AS prepare
RUN echo prepared > /prepared.txt

FROM prepare AS test
RUN test -s /prepared.txt
```

`test` **kế thừa** filesystem/config của `prepare`. Nếu muốn build target `test`, phải có output từ `prepare`.

### 3.2. Cạnh từ `COPY --from`

```dockerfile
FROM alpine:3.21 AS compile
RUN echo binary > /binary.txt

FROM alpine:3.21 AS runtime
COPY --from=compile /binary.txt /app/binary.txt
```

`runtime` **không kế thừa toàn bộ môi trường `compile`**, nhưng vẫn cần file trong output stage `compile`. Vì vậy, `compile` thuộc đồ thị cần giải khi build target `runtime`.

### 3.3. Cạnh từ BuildKit mount

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN echo evidence > /status.txt

FROM alpine:3.21 AS checker
RUN --mount=type=bind,from=source,source=/status.txt,target=/tmp/status.txt,ro \
    test -s /tmp/status.txt
```

Stage `checker` phụ thuộc vào `source` vì thao tác `RUN` đọc tệp từ stage đó. Tệp được bind mount ở đây chỉ là **đầu vào tạm cho bước RUN**; nó không tự được giữ trong filesystem layer đầu ra của checker. Cách viết này có ích khi muốn tạo một dependency kiểm chứng mà không copy nguyên output vào image cuối.

### 3.4. Cache hit khác với stage không được chọn

Khi log hiển thị `CACHED`, nghĩa là BuildKit **có dependency đó nhưng có thể dùng lại kết quả đã lưu** thay vì thực thi bước lần nữa. Một stage không reachable từ target có thể không được giải; đây là tình huống khác với việc nó reachable nhưng mọi bước đã có cache hit.

Không nên khẳng định “test đã chạy” chỉ từ việc thấy các stage khác `CACHED`. Cần biết target nào đang được build và log/chứng cứ xác nhận test target.

## 4. Thực hành: Dockerfile có builder, test, debug và runtime

Đây là một lab tự chứa để **trực tiếp quan sát `--target`**. Nó sử dụng một tệp văn bản thay cho mã ứng dụng thật, nhưng các nguyên tắc áp dụng tương tự cho JAR, Go binary, frontend static assets và service Docker.

### 4.1. Chuẩn bị build context

Mở terminal POSIX (Bash, zsh hoặc shell Linux) trong một thư mục thử nghiệm **riêng**, không ghi thêm file vào module học tập:

```bash
mkdir target-selection-lab
cd target-selection-lab

printf 'PASS: Docker multi-stage target\n' > app.txt
```

Tệp `app.txt` đóng vai trò một input. Dấu `PASS:` cho phép test stage chứng minh đã nhận đúng dữ liệu. Nếu dùng PowerShell, bạn có thể tạo `app.txt` bằng lệnh ghi tệp tương ứng, lưu ý encoding và dấu xuống dòng.

### 4.2. Dockerfile đầy đủ

Trong cùng thư mục, tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: tạo artifact từ dữ liệu nguồn.
FROM alpine:3.21 AS builder
WORKDIR /src
COPY app.txt ./app.txt
RUN mkdir -p /out \
    && cp /src/app.txt /out/result.txt

# Stage 2: kiểm thử artifact; fail nếu input không có PASS:.
FROM builder AS test
RUN grep -q '^PASS:' /out/result.txt \
    && printf 'verified\n' > /out/test-result.txt
CMD ["cat", "/out/test-result.txt"]

# Stage 3: môi trường hỗ trợ phân tích, không dành cho production.
FROM builder AS debug
RUN printf 'debug stage enabled\n' > /out/debug-info.txt
CMD ["sh", "-c", "cat /out/result.txt /out/debug-info.txt"]

# Stage 4: runtime gọn; chỉ cần artifact, không cần công cụ test.
FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=builder /out/result.txt ./result.txt
USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Các điểm kỹ thuật:

- `builder` tạo `/out/result.txt`.
- `test` kế thừa builder, chạy `grep` và tạo `/out/test-result.txt` khi điều kiện thỏa mãn.
- `debug` kế thừa builder và thêm tệp debug; nó không cần hoàn thành `test`.
- `runtime` bắt đầu từ **base Alpine riêng**, chỉ `COPY` một artifact từ builder, rồi chạy bằng UID/GID số không phải root. Trình biên dịch và công cụ test không phải dependency của runtime stage.
- `runtime` nằm **cuối Dockerfile**, nên lệnh build không có target cũng xuất runtime trong ví dụ này.
- `CMD` là lệnh chạy khi container start; `RUN` là lệnh thực hiện lúc build. Vì vậy `RUN grep ...` ở target test có thể thất bại **trong lúc build**, trước khi chạy container.
- Container trong lab chỉ `cat` một tệp rồi thoát; đây là hành vi đúng cho ví dụ về build, không phải một web service cần chạy liên tục.

### 4.3. Kiểm tra Docker/Buildx

```bash
docker version
docker buildx version
docker buildx ls
```

Phải kết nối đến đúng Docker daemon/context dự định dùng. Nếu `docker buildx` chưa có, kiểm tra cách cài plugin tương thích hoặc dùng `docker build --target` với Docker Engine có BuildKit. Không tự cài plugin hoặc cấu hình Docker trên máy khác chỉ để thực hiện bài tập.

### 4.4. Xuất image từ target `builder`

```bash
docker buildx build \
  --progress=plain \
  --target builder \
  --load \
  -t target-lab:builder .
```

Builder image có filesystem chứa `/out/result.txt` và cấu hình kế thừa từ base, **không phải runtime image đã tối ưu**. Có thể inspect:

```bash
docker image inspect \
  --format 'id={{.Id}} cmd={{json .Config.Cmd}}' \
  target-lab:builder
```

`--load` cho phép lưu image vào local store sau build single-platform. Nếu chỉ muốn kiểm tra build thành công mà không cần `docker run`, có thể chọn chiến lược output phù hợp cho builder, nhưng không mặc định mỗi driver/exporter có cùng hành vi.

### 4.5. Xuất image từ target `test` và chạy nó

```bash
docker buildx build \
  --progress=plain \
  --target test \
  --load \
  -t target-lab:test .

docker run --rm target-lab:test
```

Build target `test` buộc BuildKit giải `builder → test`. Kết quả chạy container in `verified` do `CMD` đã được định nghĩa ở test stage.

**Quan trọng:** Kiểm thử `grep -q '^PASS:' ...` đã chạy **khi build image test**, không phải vì lệnh `docker run target-lab:test` thực thi `RUN` lần nữa. Container chạy chỉ thực thi `CMD ["cat", ...]`. Nếu thay app.txt để test fail, build target test có thể lỗi trước khi có image mới.

### 4.6. Xuất image từ target `debug`

```bash
docker buildx build \
  --progress=plain \
  --target debug \
  --load \
  -t target-lab:debug .

docker run --rm target-lab:debug
```

Kết quả chứa artifact và dòng `debug stage enabled`. Image debug có thêm file/cấu hình phân tích mà runtime không cần. Với ứng dụng thật, stage debug có thể chứa trình gỡ lỗi, symbol hoặc tool chẩn đoán; **không phát hành stage này làm image production** nếu chỉ intended cho nội bộ.

### 4.7. Xuất image production từ `runtime`

```bash
docker buildx build \
  --progress=plain \
  --target runtime \
  --load \
  -t target-lab:runtime .

docker run --rm target-lab:runtime
```

Kết quả chạy hiển thị `PASS: Docker multi-stage target` từ tệp được copy. Output của build runtime không yêu cầu stage `test` hoặc `debug` vì không có cạnh phụ thuộc tới chúng.

Để so sánh hành vi mặc định:

```bash
docker buildx build \
  --progress=plain \
  --load \
  -t target-lab:default .
```

Trong Dockerfile này, lệnh không có `--target` xuất **runtime** vì đó là stage cuối. Nếu đảo vị trí, đưa `debug` xuống cuối và không nêu `--target`, build mặc định có thể xuất **debug** — một rủi ro trong pipeline phát hành.

### 4.8. Dọn các image thử nghiệm

Sau khi kết thúc, nếu không còn container nào sử dụng:

```bash
docker image rm target-lab:builder
docker image rm target-lab:test
docker image rm target-lab:debug
docker image rm target-lab:runtime
docker image rm target-lab:default
```

Chỉ xóa các tag bạn thực sự đã tạo. Nếu một tag chưa tồn tại hoặc đang được container sử dụng, kiểm tra trước khi thao tác; không dùng `docker system prune -a` để dọn một bài lab đơn lẻ.

## 5. `--target` có chạy hết mọi stage đứng trước không?

**Không**, đối với BuildKit thông thường. Hãy xét stage `test` và `debug` đứng trước `runtime` trong ví dụ trên. Khi gọi `--target runtime`:

- `runtime` phải được xuất làm kết quả.
- `builder` được yêu cầu vì `COPY --from=builder` cung cấp artifact cho runtime.
- `test` và `debug` có thể **không được thực thi**, dù chúng nằm ở giữa Dockerfile.
- Nếu `builder` đã có cache phù hợp, các bước trong builder cũng có thể hiển thị `CACHED` thay vì chạy lại.

```mermaid
flowchart TD
    S["app.txt"] --> B["builder\nCOPY + RUN"]
    B --> T["test\nRUN grep"]
    B --> D["debug\nRUN tạo marker"]
    B --> R["runtime\nCOPY --from=builder"]
    R --> O["Image target runtime"]
```

Đồ thị cho thấy đường dẫn từ `builder` tới `runtime`, không có đường nối từ `test` tới `runtime`. Vì vậy:

**Một stage tồn tại trong Dockerfile không chứng minh stage đó được thực thi trong mọi bản dựng.** Nếu chính sách phát hành yêu cầu test thành công, cần tạo **dependency thực** hoặc **cổng kiểm thử ở pipeline**.

### 5.1. Thử lỗi test nhưng runtime vẫn build được

Trong lab, sửa nội dung `app.txt` thành dòng không bắt đầu bằng `PASS:`, chẳng hạn:

```bash
printf 'FAIL: missing approval marker\n' > app.txt
```

Sau đó thử:

```bash
# Target test phải thất bại vì grep không tìm thấy ^PASS:.
docker buildx build --progress=plain \
  --target test --load -t target-lab:test .

# Target runtime vẫn có thể build, vì nó không phụ thuộc test.
docker buildx build --progress=plain \
  --target runtime --load -t target-lab:runtime .
```

Bước đầu có thể trả exit code khác 0; đây là lỗi **có chủ đích** để minh họa. Nếu lệnh được đặt trong một script CI bật `set -e`, script sẽ dừng sau lệnh test lỗi — đó là cơ chế gate của pipeline, không phải cạnh trong Dockerfile. Khi thử thủ công, chạy lệnh runtime riêng mới thấy sự khác biệt.

Khôi phục input trước khi tiếp tục:

```bash
printf 'PASS: Docker multi-stage target\n' > app.txt
```

Khi đã build runtime mới với input FAIL, tag local `target-lab:runtime` có thể trỏ sang image có nội dung FAIL. Phải build lại từ đầu vào PASS và kiểm tra output trước khi coi đó là bản thành công.

### 5.2. Chọn test làm target không tự chạy CMD

`--target test` chỉ **build** stage test. Nó không tự thực thi `CMD` của test stage khi kết thúc build. Chỉ các chỉ thị build như `RUN` của stage test được thực thi trong build; nếu muốn kiểm tra hành vi runtime của image test, cần `docker run` với image đã load, hoặc một lệnh kiểm thử ở pipeline phù hợp.

Đây là khác biệt giữa “**build target test đã pass**” và “**test container đã chạy**”. Cần hiểu test được đặt ở `RUN` hay `CMD` để xây dựng gate CI đúng.

## 6. Làm sao bảo đảm test là điều kiện bắt buộc trước khi build runtime?

Có hai chiến lược phổ biến, mỗi cách tạo quan hệ kiểm soát ở tầng khác nhau.

### 6.1. Cách A — CI chạy target test trước target runtime

Một pipeline ở shell POSIX có thể thực hiện:

```bash
set -eu

# Nếu stage test có RUN thất bại, script sẽ dừng.
docker buildx build \
  --progress=plain \
  --target test \
  --load \
  -t target-lab:test .

# Chỉ đến đây khi lệnh phía trên thành công.
docker buildx build \
  --progress=plain \
  --target runtime \
  --load \
  -t target-lab:runtime .

# Smoke test kết quả runtime image.
docker run --rm target-lab:runtime
```

`set -e` làm shell dừng nếu một lệnh đơn thất bại theo quy tắc của shell; `set -u` giúp phát hiện biến shell chưa định nghĩa. Trong PowerShell, cần cơ chế kiểm tra mã thoát của lệnh native tương ứng, không dùng nguyên xi `set -eu`.

Ở cách này:

- Dockerfile **không có dependency edge từ runtime đến test**.
- Pipeline CI tạo **workflow gate**: không cho qua bước phát hành nếu build target test trả lỗi.
- Có thể publish image runtime theo digest sau khi kiểm thử và các yêu cầu bảo mật khác thành công.
- Người dùng chạy riêng `docker build --target runtime` ở laptop vẫn có thể bỏ qua test. Vì vậy, chính sách phát hành phải được kiểm soát trong pipeline.

Ví dụ test stage chỉ chứa `RUN grep` là phép kiểm tra **build-time**. Nếu unit test của ứng dụng chỉ được gọi qua `CMD`, pipeline còn phải **chạy test container** và xác nhận exit code; build thành công tự nó chưa xác nhận test command của `CMD` đã chạy.

### 6.2. Cách B — Tạo dependency thật từ runtime đến test

Trong Dockerfile lab, có thể sửa stage runtime:

```dockerfile
FROM alpine:3.21 AS runtime
WORKDIR /app

COPY --from=builder /out/result.txt ./result.txt

# Đầu ra từ stage test biến test thành dependency của runtime.
COPY --from=test /out/test-result.txt ./verification.txt

USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Lúc này, build target `runtime` yêu cầu cả `builder` lẫn `test`. Nếu `grep` trong test không pass, không tạo được artifact test để copy và build runtime sẽ thất bại.

Đổi lại, file `verification.txt` có mặt trong image runtime. Nếu đó là chứng cứ build có chủ đích và không nhạy cảm, có thể chấp nhận; nhưng không nên copy log, dữ liệu kiểm thử hoặc secret vào image chỉ để tạo dependency.

Một lựa chọn nâng cao của BuildKit là bind mount kết quả test **chỉ trong thao tác kiểm tra**:

```dockerfile
# syntax=docker/dockerfile:1

# Giữ các stage builder/test như ví dụ lab.
FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=builder /out/result.txt ./result.txt

# Tạo dependency từ runtime đến test nhưng không giữ file mount.
RUN --mount=type=bind,from=test,source=/out/test-result.txt,target=/tmp/verification.txt,ro \
    test -s /tmp/verification.txt

USER 10001:10001
CMD ["cat", "/app/result.txt"]
```

Mẫu trên có cú pháp BuildKit và dựa vào việc stage `test` thật sự tạo `/out/test-result.txt`. Dữ liệu bind mount có mặt tạm thời khi lệnh `RUN` thực thi; nó không tự trở thành một file cố định trong filesystem image. Tuy vậy, đây vẫn là một build step và cần được kiểm tra trên phiên bản Dockerfile frontend/BuildKit sử dụng.

### 6.3. Tại sao không dùng `FROM test AS runtime` cho mọi trường hợp?

Có thể viết `FROM test AS runtime`, khiến runtime kế thừa **toàn bộ filesystem và config** của stage test. Nhưng mục tiêu của multi-stage thường là tách toolchain/test dependencies khỏi image chạy thật. Kế thừa test có thể vô tình mang compiler, source code hoặc những cấu hình không cần thiết vào runtime.

| Chiến lược | Test bắt buộc khi build runtime? | Ảnh hưởng image cuối |
| --- | --- | --- |
| Chỉ có stage `test` không được runtime tham chiếu | Không | Runtime gọn, nhưng build runtime riêng có thể bỏ qua test |
| CI gate chạy `--target test` trước `runtime` | Có trong **workflow CI** | Không cần thêm file test vào runtime |
| Runtime dùng `COPY --from=test` | Có trong **DAG Dockerfile** | File được copy có mặt trong runtime |
| Runtime dùng `RUN --mount=...from=test` | Có trong **DAG BuildKit** | Có dependency kiểm tra nhưng không giữ nội dung mount |
| `FROM test AS runtime` | Có | Kế thừa filesystem/config của test, có thể làm image lớn hoặc kém an toàn |

**Không có cách “tối ưu nhất” cho mọi repo.** Một pipeline có kiểm tra quyền phát hành, test và scan riêng thường dễ audit. Một Dockerfile có dependency kiểm thử thật giúp giảm rủi ro khi có người build release ngoài pipeline. Hai cơ chế có thể bổ sung nhau.

## 7. Sử dụng `build.target` trong Docker Compose

Docker Compose cho phép đặt stage đích trong phần `build` của service. Đây là cách dùng `--target` **theo cấu hình khai báo** thay vì viết lệnh CLI khác nhau cho mỗi người.

Ví dụ `compose.yaml` của lab:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      target: runtime
    image: target-lab:compose-runtime

  diagnostics:
    profiles: ["debug"]
    build:
      context: .
      dockerfile: Dockerfile
      target: debug
    image: target-lab:compose-debug
```

Ở đây:

- `app.build.target: runtime` yêu cầu Compose build stage `runtime` của Dockerfile.
- `diagnostics.build.target: debug` yêu cầu image của service diagnostics từ stage `debug`.
- `profiles: ["debug"]` giúp service chẩn đoán không tự động tham gia workflow Compose mặc định.
- `image` là tên tag cho kết quả; nó **không thay thế** lựa chọn stage ở `build.target`.
- Stage `test` chưa được chọn tự động bởi cấu hình này. Nếu test là gate CI, cần pipeline riêng hoặc thêm dependency thật trong Dockerfile.

Kiểm tra cấu hình:

```bash
docker compose config
docker compose build app

# Build service debug khi chủ động cần.
docker compose --profile debug build diagnostics
```

Vì ví dụ lab dùng `CMD cat` rồi thoát ngay, có thể chạy từng container như một job ngắn:

```bash
docker compose run --rm app
docker compose --profile debug run --rm diagnostics
```

**Đây không phải một dịch vụ web cần chạy dài hạn.** Việc container thoát với code 0 sau khi in nội dung là bình thường. Nếu dùng Compose cho API thực, `CMD`/`ENTRYPOINT` cần chạy tiến trình service, và cần cấu hình network, volume, environment, secrets, healthcheck và restart policy phù hợp.

### 7.1. Compose target khác với Buildx target nào?

Đừng nhầm hai ngữ cảnh:

- `docker buildx build --target debug ...`: chọn **Dockerfile stage** đích cho lệnh Buildx đó.
- `services.app.build.target: debug`: Compose khai báo **Dockerfile stage** cho image của service `app`.
- `docker compose build app`: `app` là **tên service Compose**, không phải stage.
- `-t target-lab:debug` hoặc `image: target-lab:compose-debug`: đây là **image tag**, không phải stage.

Compose có thể tạo lại container từ image mới sau build trong các workflow thích hợp. Tuy nhiên, chỉ `docker compose restart` container đang tồn tại không tự biến image của nó thành stage khác; cần build image mới và tạo lại container để thay đổi nội dung/image.

### 7.2. Đừng để config debug lọt vào production

Một project Compose dùng chung file cho dev và production nên đặt target rõ ràng hoặc dùng file override/profiles có kiểm soát. Khi tạo release, CI nên xác minh image thật có cấu hình và filesystem đúng, không chỉ tin vào tag `:prod`.

Nếu môi trường production dùng image đã build/push từ CI, nên triển khai bằng **tham chiếu image đã phê duyệt** (ví dụ repository@digest) thay vì cho mỗi host build lại source với target có thể khác. Stage target là quyết định của pipeline build; digest xác định artifact cuối được triển khai.

## 8. Chọn target để tối ưu cache và thời gian build

`--target` giúp tránh yêu cầu những nhánh không cần thiết, nhưng hiệu năng thực tế còn phụ thuộc **BuildKit cache**, cấu trúc Dockerfile, số lượng CPU/RAM, tốc độ I/O và registry.

### 8.1. Cache được chia sẻ giữa các target có dependency chung

Trong lab:

- Build `--target test` yêu cầu `builder`.
- Build `--target runtime` cũng yêu cầu `builder`.
- Nếu đầu vào không đổi và BuildKit cache còn hiệu lực, lần build runtime có thể **tái sử dụng** kết quả `builder` từ lần build test.

Lợi ích này giảm công việc lặp mà không cần gộp cả test và runtime vào một image. Nhưng cache không phải bảo đảm: builder khác, cache đã bị xóa, platform khác hoặc input thay đổi có thể khiến bước chạy lại.

### 8.2. Thứ tự COPY/ARG quyết định phạm vi invalidation

Mẫu cho một ứng dụng Go (minh họa cấu trúc, **không phải lab chạy độc lập nếu chưa có source/module**):

```dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM build AS unit-test
RUN go test ./...

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
```

Mục tiêu ở đây:

1. Copy file mô tả dependency trước để tận dụng cache tải module nếu source code thay đổi nhưng dependencies không đổi.
2. Compile thành artifact `/out/server` trong stage build.
3. Cung cấp target `unit-test` cho CI.
4. Tạo runtime từ base khác và chỉ copy executable.

Lưu ý riêng cho Go: image runtime phải có những thư viện/certificates mà binary thực sự cần; sử dụng `CGO_ENABLED=0` không tự chứng minh ứng dụng đủ root CAs hoặc timezone data. Nếu test đòi dịch vụ ngoài, build stage phải có dependency/môi trường thử phù hợp.

**Điểm dễ bỏ sót:** runtime ở ví dụ Go không tham chiếu `unit-test`, nên chỉ build runtime không bảo đảm test chạy. Phải dùng CI gate hoặc thêm dependency kiểm thử.

### 8.3. Nhánh độc lập có thể được BuildKit giải song song

Nếu có hai nhánh `frontend-build` và `backend-build` không phụ thuộc nhau, BuildKit có thể giải các thao tác đã sẵn sàng đồng thời. Khi target runtime dùng `COPY --from` ở cả hai, builder cần cả hai kết quả trước khi xuất image cuối.

Trong ví dụ lab hiện tại, `test` và `debug` đều phụ thuộc `builder` nhưng runtime **không phụ thuộc chúng**. Chọn runtime không làm BuildKit “tận dụng song song” bằng cách chạy cả test/debug. Nó chủ động tránh công việc không cần thiết trong DAG.

### 8.4. Quan sát chứ không suy đoán

```bash
docker buildx build \
  --progress=plain \
  --target runtime \
  --load \
  -t target-lab:runtime .
```

Trong log có thể thấy `CACHED` cho các bước `builder` đã giải trước đó; nếu cần phân biệt cache với việc thực thi lại, đọc log theo từng step. Không đánh đồng:

- **Stage bị bỏ qua vì không reachable**: không thuộc output cần xây.
- **Step được cache**: vẫn thuộc dependency nhưng tái sử dụng kết quả.
- **Step thực thi lại**: cần chạy vì cache miss hoặc có thay đổi đầu vào.

`--no-cache` có thể hữu ích khi **cố ý** đo lại một số bước trong lab, nhưng không nên là phương án “chữa build chậm” mặc định; nó bỏ lợi ích cache và có thể làm tăng thời gian, mạng, điện năng.

## 9. Build target trên một hoặc nhiều platform

Tùy chọn `--target` và `--platform` giải quyết **hai trục khác nhau** của bản dựng.

```bash
# Runtime cho Linux/AMD64, xuất vào local image store.
docker buildx build \
  --platform linux/amd64 \
  --target runtime \
  --load \
  -t target-lab:amd64 .
```

Cần builder có khả năng build platform được yêu cầu (native execution, cross-compile hoặc emulation phù hợp). Nếu chạy image AMD64 trên host ARM64, cần kiểm tra khả năng chạy/giả lập; build thành công không đồng nghĩa runtime native.

Một pipeline thực tế có thể build đa nền tảng:

```bash
# Ví dụ cú pháp; KHÔNG chạy nếu chưa có registry và quyền push.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --target runtime \
  --push \
  -t registry.example.com/team/app:1.0 .
```

Lệnh `--push` **đưa image lên registry**, không phải chỉ lưu local. Tên registry trong ví dụ là giả định. Builder phải hỗ trợ các platform và repository phải cho phép push. Artifact multi-platform có thể được xuất dạng image index trỏ tới những manifest riêng cho từng platform.

`--load` thông thường phù hợp với output **một platform** của lab; build multi-platform vào local image store phụ thuộc khả năng driver/image store. Đừng tự coi `--load` và `--push` là hai cách hoàn toàn tương đương.

### 9.1. Target không tự bảo đảm kiến trúc image cuối

Một stage có thể dùng biến platform và cross-compilation:

```dockerfile
# Cấu trúc minh họa, cần toolchain và source tương ứng.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
```

`BUILDPLATFORM` xác định platform chạy builder stage; `TARGETOS`/`TARGETARCH` nhận giá trị target do BuildKit cung cấp khi được khai báo trong stage để dùng trong `RUN`. Mẫu này cần project Go thực, kiểm tra binary/toolchain và phụ thuộc runtime phù hợp. Chọn `--target runtime` không tự sửa lỗi cross-compilation hay đảm bảo image có thể chạy trên mọi platform.

## 10. Xác minh đúng artifact khi đưa target vào CI/CD

Một quy trình phát hành đáng tin cậy có thể gồm:

```mermaid
flowchart LR
    Src["Source commit"] --> Test["Build target test\nChạy test cần thiết"]
    Test --> Gate{"Pass?"}
    Gate -->|Không| Fail["Ngừng pipeline"]
    Gate -->|Có| Build["Build target runtime"]
    Build --> Scan["Scan / policy / smoke test"]
    Scan --> Publish["Push release image"]
    Publish --> Pin["Lưu manifest/index digest"]
    Pin --> Deploy["Triển khai theo digest"]
```

Để kiểm soát rủi ro “nhầm target”, pipeline nên lưu và xác minh:

| Thông tin cần ghi | Vì sao quan trọng? |
| --- | --- |
| Source commit và Dockerfile path | Biết code và Dockerfile nào được build |
| Target `test`/`runtime` được gọi | Biết gate kiểm thử và stage phát hành |
| Builder/BuildKit version và platform | Hỗ trợ tái lập và phân tích khác biệt |
| Kết quả test và scan | Không nhầm “build thành công” với “đã qua kiểm thử” |
| Repository/tag và registry digest sau push | Gắn artifact cụ thể với release |
| Thông tin cấu hình, thời điểm deploy và kết quả smoke test | Biết artifact thực sự vận hành ra sao |

**Đừng phát hành vì thấy tag `:prod` đã có** nếu chưa biết nó được tạo từ target nào. Tag là tham chiếu mutable; digest cho phép pin image đã xuất bản. Kết quả `docker image inspect` của image local cho thấy `Config.Cmd`, `Config.Entrypoint`, `Config.User`, `RootFS` và metadata hỗ trợ xác minh; nhưng không thay thế kiểm thử chương trình thật.

### 10.1. Kiểm tra image local sau build

```bash
docker image inspect \
  --format 'id={{.Id}} user={{.Config.User}} cmd={{json .Config.Cmd}}' \
  target-lab:runtime

docker image inspect \
  --format 'id={{.Id}} user={{.Config.User}} cmd={{json .Config.Cmd}}' \
  target-lab:debug

docker image ls target-lab
```

So sánh `CMD`, `USER` và filesystem/behavior. Không nhất thiết image debug/test lớn hơn nhiều trong lab vì mỗi stage chỉ có một file nhỏ; với ứng dụng thật, dependency/compiler/debugger tạo chênh lệch lớn hơn.

Nếu cần so sánh image size, có thể dùng `docker image ls`, nhưng **dung lượng image không đủ chứng minh mức an toàn**. Phải xem user, exposed ports, các binary/package có mặt, secret có bị copy vào image hay không và kết quả scanner.

### 10.2. Khi một Dockerfile có nhiều mục đích dùng

Những tên stage rõ nghĩa giúp CI thống nhất:

- `deps`: tải/cài dependency với cache có chủ đích.
- `builder`: compile/bundle.
- `test`: chạy lint/unit test.
- `debug`: hỗ trợ chẩn đoán.
- `runtime` hoặc `release`: chỉ chứa artifact cần vận hành.

Đây là **quy ước gợi ý**, không phải danh sách stage bắt buộc của Docker. Đặt tên thống nhất với chính sách release của nhóm; trong pipeline nên gọi stage đích bằng tên thay vì dựa vào vị trí cuối cùng.

## 11. Lỗi thường gặp khi dùng `--target`

| Triệu chứng hoặc giả định sai | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| `target stage "..." could not be found` | Viết sai tên stage hoặc Dockerfile không có `AS ten-stage` | Kiểm tra lệnh `FROM ... AS ...` và Dockerfile `-f` thực sự dùng |
| Build target `runtime` mà không thấy bước test | Runtime không phụ thuộc test | Tạo CI gate hoặc cạnh `COPY --from=test`/mount |
| Chọn `--target test` nhưng không thấy output của `CMD` | `CMD` chỉ chạy khi container start | Viết test vào `RUN` hoặc chạy image test bằng `docker run` |
| Chọn `--target builder` nhưng image quá lớn | Builder giữ toolchain/source và dependencies | Chỉ phát hành target runtime từ base gọn |
| Không dùng `--target` và nhận image debug | Debug nằm ở stage cuối | Chỉ định `--target runtime` trong CI |
| `COPY --from=builder` báo không tìm thấy file | Artifact chưa được tạo/đặt sai đường dẫn | Kiểm tra đường dẫn, logic `RUN` và output của stage nguồn |
| `COPY --from=stage` cố pull image từ registry | Tên stage bị sai, bị diễn giải thành nguồn ngoài | Kiểm tra tên stage và named contexts, tránh typo |
| Image build xong nhưng `docker run` không thấy trong local store | Buildx driver/output không load image | Dùng `--load` cho single-platform lab hoặc kiểm tra exporter |
| `docker compose build` tạo image sai stage | `build.target` sai hoặc Compose file override khác | Chạy `docker compose config`, kiểm tra service và Dockerfile path |
| Thay app.txt nhưng test target vẫn nhận output cũ | Cache, build context hoặc thao tác chưa như dự kiến | Kiểm tra đúng thư mục context, lệnh, `--progress=plain` và cache |
| Test báo pass nhưng release vẫn thiếu artifact | Test không bao quát đường dẫn runtime hoặc sai platform | Smoke test image runtime, xác minh file/entrypoint |
| Build multi-platform lỗi khi chọn runtime | Builder/target platform hoặc binary không tương thích | Kiểm tra `--platform`, toolchain, native/emulation và base image |
| Stage test/scan chứa secret nhưng image release vẫn lộ | Có thể copy nhầm file, ENV/ARG vào image hoặc lưu cache/log | Tách stage, dùng BuildKit secrets, inspect và scan artifact cuối |

### 11.1. Quy trình điều tra cụ thể

1. **Đọc lệnh đang dùng:** `docker build` hay `docker buildx build`? Có `-f`, `--target`, `--platform`, `--load` không?
2. **Xác định stage đúng:** mở đúng Dockerfile của project lab, tìm `FROM ... AS TEN` và xác định stage cuối.
3. **Vẽ dependency:** đích `FROM` stage nào, `COPY --from` đâu và `RUN --mount` có đọc stage khác không?
4. **Đọc log build:** `--progress=plain` giúp phân biệt step `CACHED`, step bị skip và step lỗi.
5. **Kiểm tra output:** image đã được load/push chưa, `docker image inspect` có config dự kiến không?
6. **Chạy image thử:** test CLI/HTTP, exit code, file, quyền hoặc healthcheck ở môi trường phù hợp.
7. **Kiểm tra chính sách CI:** test có thật sự là gate; stage runtime đã được phê duyệt và pin digest chưa?

Không cần xóa toàn bộ cache hay đổi nhiều cờ đồng thời để tìm nguyên nhân; cách đó vừa làm build chậm vừa khó xác định vấn đề gốc.

## 12. Bài tập tình huống và tự kiểm tra

### 12.1. Tình huống A — Test nằm trước runtime

Bạn có Dockerfile:

```dockerfile
FROM alpine:3.21 AS build
RUN echo hello > /out.txt

FROM build AS test
RUN grep -q hello /out.txt

FROM alpine:3.21 AS runtime
COPY --from=build /out.txt /out.txt
CMD ["cat", "/out.txt"]
```

Câu hỏi: Khi chạy `docker buildx build --target runtime .`, stage `test` có bắt buộc chạy không? **Không**, vì runtime không có cạnh tới test. Đề xuất hai cách để CI đảm bảo test thành công trước release mà không vô tình mang toàn bộ environment test vào image cuối.

### 12.2. Tình huống B — Đưa debug xuống cuối Dockerfile

Một đồng nghiệp thêm:

```dockerfile
FROM runtime AS debug
RUN echo "debug mode enabled" > /debug.txt
```

vào cuối Dockerfile. Pipeline trước đó chỉ chạy `docker build -t myapp:prod .`. Hỏi stage nào trở thành target mặc định? Làm sao dùng `--target runtime` để tránh phát hành nhầm stage debug? Vì sao chỉ đổi tag `:prod` không giải quyết vấn đề lựa chọn stage?

### 12.3. Tình huống C — Cache dùng chung giữa test và runtime

Một pipeline chạy `--target test` rồi `--target runtime`. Cả hai phụ thuộc `builder`. Tại sao BuildKit có thể reuse các bước builder, nhưng khi builder cache bị xóa hoặc code thay đổi, có thể phải build lại? Vì sao cache hit không đủ để chứng minh test command đã được chạy trên source commit vừa thay đổi nếu stage test không thuộc workflow thực sự?

### 12.4. Tình huống D — Compose có hai target

Trong `compose.yaml`, service `api` dùng `build.target: runtime`, service `diagnostics` dùng `build.target: debug`. Hãy giải thích sự khác biệt giữa:

```bash
docker compose build api
docker compose --profile debug build diagnostics
docker compose run --rm api
```

Lệnh nào tạo image, lệnh nào chạy container, target được chọn ở đâu? Vì sao `docker compose restart api` không tự chuyển một container đang tồn tại từ image debug sang runtime?

### 12.5. Câu hỏi tự kiểm tra

1. `--target` chọn **stage** hay chọn **platform**?
2. Khi không dùng `--target`, Dockerfile nhiều stage mặc định xuất stage nào?
3. Tại sao đặt tên stage bằng `AS` giúp CI/CD an toàn hơn dùng thứ tự?
4. `--target runtime` có cần build `builder` khi runtime dùng `COPY --from=builder` không?
5. Stage test đứng trước runtime nhưng không được tham chiếu thì BuildKit có cần chạy nó không?
6. Cạnh phụ thuộc do `FROM` và `COPY --from` khác nhau ở việc kế thừa filesystem/config như thế nào?
7. `RUN --mount=type=bind,from=...` giúp tạo dependency mà không giữ file mount ra sao?
8. Vì sao build target test có `RUN` pass nhưng không có nghĩa container test đã chạy `CMD`?
9. Làm sao tạo gate kiểm thử ở pipeline trước khi build release?
10. Vì sao `FROM test AS runtime` có thể khiến image cuối mang công cụ không cần thiết?
11. `docker compose build api` và `build.target: runtime` mỗi cái chọn đối tượng nào?
12. `--load` và `--push` khác gì trong Buildx? Khi nào không nên dùng `--push`?
13. Vì sao một stage được cache khác với stage không reachable từ target?
14. Chọn `--target runtime` có tự bảo đảm artifact an toàn và phù hợp production không?
15. Khi muốn phát hành image cho AMD64 và ARM64, phải nghĩ thêm đến tham số nào ngoài `--target`?

**Bài vận dụng:** Chọn một ứng dụng nhỏ (Java, Go hoặc Node.js) và thiết kế Dockerfile có tối thiểu `builder`, `test`, `runtime`, tùy chọn thêm `debug`. Viết lệnh Buildx cho từng target, dự đoán các dependency được giải, chọn cách buộc kiểm thử trước release và cách xác minh image runtime không chứa công cụ build/secret. Sau đó khai báo `build.target: runtime` trong Compose và mô tả quy trình xuất image theo digest để triển khai.

**Ghi nhớ:** `--target` chọn **kết quả stage cần xuất khi build image**. BuildKit vẫn giải các dependency `FROM`, `COPY --from` hoặc `RUN --mount=...from=...` mà target cần, nhưng có thể bỏ qua các stage không liên quan, kể cả khi chúng xuất hiện trước trong Dockerfile. Chọn target rõ ràng, đặt gate test có chủ đích, tận dụng cache và chỉ phát hành runtime artifact đã được kiểm chứng.

