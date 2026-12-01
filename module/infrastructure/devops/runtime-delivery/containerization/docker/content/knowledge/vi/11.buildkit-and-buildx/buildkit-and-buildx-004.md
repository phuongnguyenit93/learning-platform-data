# Bản dựng song song và quan hệ phụ thuộc giữa các giai đoạn

## 1. Vì sao hiểu đồ thị phụ thuộc lại giúp build Docker nhanh và đúng?

Một ứng dụng có thể cần **biên dịch API**, **tạo tài liệu**, **chạy kiểm thử**, rồi **đóng gói image runtime**. Khi dùng Dockerfile nhiều giai đoạn (*multi-stage build*), mọi công việc không nhất thiết phải thực thi nối tiếp theo thứ tự các dòng `FROM`. **BuildKit** có thể biểu diễn công việc như **đồ thị phụ thuộc** và thực hiện những nhánh đã sẵn sàng **song song**, trong phạm vi tài nguyên và khả năng của builder.

Hai nhận định tưởng như mâu thuẫn đều có thể đúng:

- Các thao tác cùng phụ thuộc vào một kết quả chưa có thì **phải chờ kết quả đó**.
- Hai nhánh xây dựng không phụ thuộc lẫn nhau thì **có thể** thực hiện đồng thời, kể cả chúng được viết ở những vị trí khác nhau trong Dockerfile.

Việc phân biệt hai trường hợp này quan trọng khi tối ưu Dockerfile bằng BuildKit/Buildx. Một Dockerfile có nhiều stage **không tự động nhanh hơn**; thiết kế đúng quan hệ `FROM`, `COPY --from`, đầu vào và cache mới tạo điều kiện cho scheduler tối ưu.

Bài thuộc chương **BuildKit và Buildx** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức này liên kết với cách Docker Engine quản lý image/layer, Dockerfile, tối ưu build, CI/CD, Compose và bảo mật chuỗi cung ứng. Khi hiểu stage nào thực sự cần chạy, bạn có thể giảm thời gian build, tránh kiểm thử bị bỏ qua và xác định chính xác artifact được đóng gói.

**Mục tiêu học tập:**

1. Phân biệt stage, thao tác build và nút trong đồ thị phụ thuộc.
2. Giải thích BuildKit, Dockerfile frontend, LLB và vai trò của Docker Buildx.
3. Nhận diện cạnh phụ thuộc do `FROM`, `COPY --from` và `RUN --mount=...from=...` tạo ra.
4. Dự đoán stage nào được xây khi chọn `--target` hoặc build stage cuối.
5. Thiết kế hai nhánh độc lập để BuildKit có cơ hội chạy song song, tránh invalidation cache không cần thiết.
6. Phân biệt “stage kiểm thử tồn tại” với “stage kiểm thử là điều kiện bắt buộc của release”.
7. Quan sát build bằng `--progress=plain` và xử lý tình huống build chậm hoặc thiếu artifact.

> Ví dụ dành cho Linux containers và Docker CLI có Buildx/BuildKit. Thứ tự log có thể thay đổi giữa các lần build. Bài không giả định mọi máy có cùng số CPU, RAM, builder driver hoặc cache.

## 2. BuildKit và Buildx: ai thực sự thực hiện công việc?

**BuildKit** là công cụ build được Docker sử dụng để giải bài toán tạo image từ các đầu vào, có bộ giải (*solver*) điều phối thao tác, cache và thực thi. **Buildx** là giao diện dòng lệnh/plugin để điều khiển các khả năng build của BuildKit, chọn builder, target, platform và cách xuất kết quả.

Một luồng đơn giản:

```mermaid
flowchart LR
    CLI["docker buildx build\nhoặc docker build"] --> Frontend["Dockerfile frontend"]
    Frontend --> LLB["Đồ thị LLB\ncác phép toán và phụ thuộc"]
    LLB --> Solver["BuildKit solver\ncache + lập lịch"]
    Solver --> Workers["Workers\nthực thi thao tác"]
    Workers --> Output["Image/layers\nlocal, registry hoặc cache"]
```

Các khái niệm cần tách bạch:

| Khái niệm | Vai trò |
| --- | --- |
| Dockerfile stage | Khối bắt đầu bằng `FROM`, có thể đặt tên bằng `AS` |
| Dockerfile frontend | Chuyển các chỉ thị Dockerfile thành các thao tác build và phụ thuộc |
| LLB (*Low-Level Build*) | Biểu diễn mức thấp của đồ thị thao tác, đầu vào và quan hệ phụ thuộc |
| BuildKit solver | Xác định thao tác cần thiết cho kết quả mục tiêu, tận dụng cache, lập lịch thao tác đã sẵn sàng |
| BuildKit worker | Môi trường thực thi các phép toán tương ứng với builder/driver |
| Docker Buildx | CLI để tạo/chọn builder, gọi build đa mục tiêu/nền tảng, quản lý đầu ra |
| Build context | Tập file được cung cấp cho build, thường là thư mục cuối lệnh hoặc nguồn từ xa |

**Stage không đồng nhất với một tác vụ duy nhất.** Một stage có thể sinh nhiều nút LLB (lấy base image, copy source, chạy lệnh, v.v.). Hai stage có thể chạy một số thao tác đồng thời, nhưng các nút có phụ thuộc bên trong mỗi stage vẫn phải chờ nhau. Vì vậy, “BuildKit chạy các stage song song” là cách nói rút gọn; chính xác hơn, BuildKit **có thể thực thi đồng thời các nút đã đủ đầu vào của đồ thị**.

### 2.1. Dockerfile là mô tả kết quả, không chỉ là danh sách lệnh

Xét một Dockerfile tạo ứng dụng và tài liệu thành hai nhánh, rồi copy cả hai vào final image. Nếu thao tác tạo tài liệu không cần output biên dịch ứng dụng, ta không nên buộc nó chờ giai đoạn app-build chỉ vì hai stage xuất hiện theo thứ tự trong file.

BuildKit dùng quan hệ được thể hiện trong build graph để xác định **điều gì phải chạy trước**, thay vì giả định tất cả stage phải chạy xong tuần tự theo thứ tự xuất hiện.

### 2.2. Bản dựng song song không phải Buildx “tạo thêm CPU”

BuildKit **có khả năng** song song hóa nhánh độc lập, nhưng tốc độ phụ thuộc tài nguyên host/VM, worker, I/O, network, cache, số thao tác có thể chạy đồng thời và giới hạn của builder. Hai tác vụ dùng hết CPU hoặc tranh chấp cùng ổ đĩa có thể không nhanh hơn khi chạy đồng thời. Không nên xem một lệnh `docker buildx build` là cam kết tự động tăng tốc mọi Dockerfile.

## 3. Ba kiểu cạnh phụ thuộc quan trọng trong Dockerfile

### 3.1. `FROM stage-trước`: kế thừa filesystem và metadata

```dockerfile
FROM alpine:3.21 AS base
RUN mkdir -p /workspace && echo hello > /workspace/value.txt

FROM base AS package
RUN cat /workspace/value.txt > /result.txt
```

`package` **phụ thuộc** vào snapshot/config của `base`. Nó không thể thực thi thao tác dựa trên `/workspace/value.txt` khi đầu ra của `base` chưa sẵn sàng. Đây là cạnh phụ thuộc do `FROM base` tạo ra.

Khi dùng `FROM base`, stage sau bắt đầu từ **trạng thái filesystem/config** của stage trước (cùng những thay đổi tiếp theo), không phải chỉ lấy một file riêng lẻ. Cần cân nhắc việc kế thừa quá nhiều package hoặc metadata không cần thiết cho image cuối.

### 3.2. `COPY --from=stage`: phụ thuộc vào output stage khác

```dockerfile
FROM alpine:3.21 AS generator
RUN mkdir /out && echo result > /out/result.txt

FROM alpine:3.21 AS runtime
COPY --from=generator /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

`runtime` dùng base Alpine riêng, **không kế thừa toàn bộ filesystem của `generator`**. Tuy vậy, `COPY --from=generator` tạo cạnh phụ thuộc: trước khi copy, BuildKit cần có tệp từ đầu ra của `generator`.

Phân biệt:

- `FROM generator`: lấy stage đó làm **base**.
- `COPY --from=generator`: chuyển **file/thư mục được chỉ định** từ stage nguồn sang stage hiện tại.
- Stage khác xuất hiện trước trong Dockerfile **không mặc nhiên** trở thành dependency nếu không có cạnh liên quan.

### 3.3. `RUN --mount=type=bind,from=stage`: đọc đầu ra trong một bước build

BuildKit hỗ trợ mount một nguồn khác để lệnh `RUN` sử dụng trong lúc thực thi:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS files
RUN mkdir /out && echo checked > /out/status.txt

FROM alpine:3.21 AS validator
RUN --mount=type=bind,from=files,source=/out,target=/input,ro \
    test -s /input/status.txt
```

Ở đây, `validator` phụ thuộc vào `files` vì thao tác `RUN` cần đọc `/out/status.txt` từ stage đó. Bind mount là **đầu vào tạm trong bước RUN**; bản thân dữ liệu mount **không tự được đưa vào layer của stage đích**. Nếu muốn giữ artifact trong image đích, dùng `COPY --from` hoặc lệnh ghi vào đường dẫn nằm ngoài mount.

Cú pháp mount và tính năng cụ thể do Dockerfile frontend/BuildKit hỗ trợ; dòng `# syntax=docker/dockerfile:1` chỉ định frontend ổn định theo nhánh cú pháp được công bố, không tự biến mọi phiên bản Engine/Buildx thành giống nhau.

### 3.4. Đặt tên stage để thể hiện ý định

Nên viết `AS app-build`, `AS docs-build`, `AS runtime` thay vì dựa vào chỉ số `--from=0`, `--from=1`. Tên stage giúp đọc rõ quan hệ và ít bị sai khi thay đổi thứ tự các khối `FROM`.

`COPY --from=...` cũng có thể tham chiếu image hoặc named build context bên ngoài, không nhất thiết là một stage local. Phải kiểm tra nguồn đang được diễn giải là **stage đã định nghĩa**, **image bên ngoài** hay **build context được đặt tên**, vì mỗi loại có nguồn và yêu cầu khác nhau.

## 4. Khi nào các stage chạy song song và khi nào phải chờ?

Xét đồ thị sau:

```mermaid
flowchart TD
    Base["Base image"]
    Base --> AppSrc["app-source\nCOPY app.txt"]
    Base --> DocsSrc["docs-source\nCOPY docs.txt"]
    AppSrc --> AppBuild["app-build\nRUN tạo /out/app.txt"]
    AppSrc --> Test["verify\nRUN kiểm tra app"]
    DocsSrc --> DocsBuild["docs-build\nRUN tạo /out/docs.txt"]
    AppBuild --> Release["release\nCOPY từ app-build"]
    DocsBuild --> Release
    Test -. "Không có cạnh đến release" .-> Note["verify không bắt buộc\ncho build release"]
```

Các quan sát:

1. `app-build` cần hoàn thành phần phụ thuộc `app-source` trước khi chạy thao tác cần source.
2. `docs-build` cần `docs-source`, **không** cần `app-build`. BuildKit **có thể** chạy các nhánh app và docs đồng thời.
3. `release` phải có **cả artifact app và docs** trước khi hoàn tất các `COPY --from` tương ứng.
4. `verify` là nhánh riêng xuất phát từ `app-source`. Nếu `release` không sử dụng `verify`, việc stage kiểm thử xuất hiện trong Dockerfile **không buộc build release phải chạy kiểm thử**.
5. Thao tác cần đợi hai nhánh (ví dụ đóng gói final image) là **điểm hội tụ**; không thể hoàn thành trước các đầu vào của nó.

Ví dụ một stage gồm:

```dockerfile
RUN compile-app
RUN package-app
RUN sign-local-artifact
```

Ba lệnh này thường tạo chuỗi snapshot phụ thuộc nhau; BuildKit **không tự chia một stage thành ba quá trình song song** chỉ vì lệnh được đặt trên ba dòng. Nếu `package-app` đọc kết quả từ `compile-app` thì bắt buộc phải đợi.

**Quy tắc:** Chỉ thiết kế thành nhánh độc lập khi các tác vụ **thật sự không cần kết quả của nhau**. Cố ý bỏ cạnh phụ thuộc để tạo “song song” giả có thể khiến image thiếu artifact hoặc kết quả build không đúng.

## 5. Bài thực hành: hai nhánh build độc lập hội tụ ở release

Bài thực hành dưới đây có thể chạy trên Docker Engine/Buildx hỗ trợ Dockerfile frontend ổn định. Nó dùng Alpine và hai tệp văn bản, không cần trình biên dịch Java/Go hay quyền push image lên registry.

### 5.1. Chuẩn bị thư mục lab

Tạo một thư mục lab riêng **ngoài module nội dung học tập** (ví dụ `docker-dag-lab`). Trong shell POSIX như Bash:

```bash
mkdir docker-dag-lab
cd docker-dag-lab

printf 'PASS: example app\n' > app.txt
printf 'Documentation build example\n' > docs.txt
```

Nếu chạy PowerShell hoặc terminal Windows, có thể tạo hai tệp bằng công cụ tương đương; Dockerfile chỉ yêu cầu file `app.txt` chứa chuỗi `PASS` và `docs.txt` có nội dung văn bản. Không lưu secret thật trong thư mục lab/build context.

### 5.2. Dockerfile hoàn chỉnh

Tạo `Dockerfile` có nội dung:

```dockerfile
# syntax=docker/dockerfile:1

# Nhánh APP: chỉ đọc input app.txt.
FROM alpine:3.21 AS app-source
WORKDIR /src
COPY app.txt ./app.txt

FROM app-source AS app-build
RUN mkdir -p /out \
    && cp /src/app.txt /out/app.txt \
    && printf 'app artifact ready\n' >> /out/app.txt

# Nhánh DOCS: không kế thừa app-source/app-build.
FROM alpine:3.21 AS docs-source
WORKDIR /src
COPY docs.txt ./docs.txt

FROM docs-source AS docs-build
RUN mkdir -p /out \
    && cp /src/docs.txt /out/docs.txt \
    && printf 'docs artifact ready\n' >> /out/docs.txt

# Nhánh kiểm thử: KHÔNG được release tham chiếu.
FROM app-source AS verify
RUN grep -q 'PASS' /src/app.txt \
    && mkdir -p /proof \
    && printf 'verified\n' > /proof/status.txt

# Release dùng output từ hai nhánh app và docs.
FROM alpine:3.21 AS release
WORKDIR /srv
COPY --from=app-build /out/app.txt ./app.txt
COPY --from=docs-build /out/docs.txt ./docs.txt
CMD ["sh", "-c", "cat /srv/app.txt; cat /srv/docs.txt"]
```

**Các quan hệ phụ thuộc thật:**

| Stage | Cần stage nào trước? | Vì sao? |
| --- | --- | --- |
| `app-source` | Base image Alpine | `FROM alpine:3.21`, copy `app.txt` |
| `app-build` | `app-source` | `FROM app-source` |
| `docs-source` | Base image Alpine | `FROM alpine:3.21`, copy `docs.txt` |
| `docs-build` | `docs-source` | `FROM docs-source` |
| `verify` | `app-source` | `FROM app-source`, đọc `app.txt` |
| `release` | `app-build` và `docs-build` | Hai `COPY --from` tạo cạnh phụ thuộc |

Trong lần build `release`, **`verify` không phải prerequisite**, dù nó được viết ở trước `release`. Còn `app-build` và `docs-build` là những đầu vào của release nên không thể bị bỏ qua nếu chưa có kết quả tương ứng từ cache.

### 5.3. Build bằng Buildx và quan sát log

Đầu tiên xác nhận công cụ:

```bash
docker version
docker buildx version
docker buildx ls
```

Sau đó xây image theo target cuối:

```bash
docker buildx build \
  --progress=plain \
  --target release \
  --load \
  -t build-dag-lab:release .
```

`--progress=plain` giúp xem log các bước; `--target release` chọn stage đầu ra; `--load` xuất image **một platform** vào local Docker image store để có thể chạy bằng `docker run`. Với môi trường có nhiều builder driver, hành vi đầu ra phụ thuộc driver/option; lab này dùng build single-platform.

Chạy thử:

```bash
docker run --rm build-dag-lab:release
```

Kết quả mong đợi chứa nội dung `app.txt`, `docs.txt` và hai dòng `artifact ready`. Stage `verify` **không được yêu cầu** để tạo release trong Dockerfile hiện tại. Nếu log không có bước `RUN grep -q 'PASS'`, đó là hành vi đúng, không phải BuildKit bỏ sót một dependency đã khai báo.

**Đừng dùng thứ tự vài dòng log để kết luận chắc chắn có hoặc không có song song:** các thao tác rất ngắn, cache đã có hoặc công cụ gom log theo tiến trình có thể che khuất tính đồng thời. Mục tiêu đầu tiên là hiểu **đồ thị phụ thuộc**, không đo số mili giây.

### 5.4. Chạy riêng stage kiểm thử

```bash
docker buildx build \
  --progress=plain \
  --target verify \
  --load \
  -t build-dag-lab:verify .
```

Với `--target verify`, BuildKit chỉ cần những dependency của `verify`, chủ yếu `app-source` và base image; nhánh tài liệu không cần chạy.

Để chứng minh kiểm thử có ý nghĩa, có thể sửa `app.txt` để bỏ chữ `PASS` rồi chạy **lại** build target `verify`: lệnh `grep -q 'PASS'` sẽ trả mã khác 0, làm build thất bại. Trả `app.txt` về nội dung `PASS: example app` trước khi tiếp tục.

Một pipeline CI có thể:

```bash
# CI phải dừng nếu bước verify thất bại.
docker buildx build --progress=plain --target verify .

# Chỉ khi dòng trên thành công, build release.
docker buildx build --progress=plain --target release \
  --load -t build-dag-lab:release .
```

Đây là **quan hệ kiểm soát ở mức pipeline**: script CI quyết định chỉ build release nếu verify thành công. Trong Dockerfile hiện tại, `release` vẫn chưa có cạnh phụ thuộc trực tiếp đến `verify`. Nếu người dùng chạy riêng lệnh build release, kiểm thử **không tự động chạy**.

### 5.5. Tạo cạnh dependency để release bắt buộc chạy verify

Muốn kiểm thử trở thành **dependency trong chính Dockerfile**, thêm vào stage `release` một `COPY --from=verify`:

```dockerfile
FROM alpine:3.21 AS release
WORKDIR /srv
COPY --from=app-build /out/app.txt ./app.txt
COPY --from=docs-build /out/docs.txt ./docs.txt

# Cạnh mới buộc BuildKit tạo /proof/status.txt ở stage verify.
COPY --from=verify /proof/status.txt ./build-check.txt

CMD ["sh", "-c", "cat /srv/app.txt; cat /srv/docs.txt"]
```

Nếu stage `verify` thất bại, release cũng thất bại do không có đầu vào hợp lệ. Đổi lại, tệp `build-check.txt` được đưa vào final image: đó là một **lựa chọn thiết kế**, không phải bắt buộc trong production. Có thể thực hiện kiểm thử ở CI như mục 5.4, hoặc dùng một thao tác kiểm tra chỉ đọc output từ stage khác với BuildKit mount để tạo dependency mà không giữ file chứng cứ trong image cuối.

Không nên giả định chỉ cần đặt `FROM ... AS test` **trước** `FROM ... AS release` là test sẽ chạy. Phải có **cạnh thật** hoặc **pipeline gate**.

### 5.6. Dọn lab

Khi đã xong và không còn container nào dùng image thử nghiệm:

```bash
docker image rm build-dag-lab:release
docker image rm build-dag-lab:verify
```

Nếu bạn chưa build target `verify` thì lệnh thứ hai có thể báo image không tồn tại. Chỉ dọn các tag lab thực sự đã tạo. Không chạy `docker system prune -a` hoặc xóa cache/volume hàng loạt chỉ để hoàn tất bài này.

## 6. `--target`: BuildKit xây đúng phần cần thiết của đồ thị

Lệnh `docker buildx build --target TEN_STAGE .` yêu cầu tạo output tại stage được chỉ định, không phải nhất thiết đi qua mọi stage trước nó trong Dockerfile.

```bash
# Chỉ cần app-source + app-build và các dependency nền.
docker buildx build --progress=plain --target app-build .

# Chỉ cần docs-source + docs-build và các dependency nền.
docker buildx build --progress=plain --target docs-build .

# Cần app + docs (và những dependency trực tiếp/gián tiếp).
docker buildx build --progress=plain --target release .
```

Trong cách giải quyết **BuildKit hiện đại**, stage không được target tham chiếu trực tiếp hoặc gián tiếp thường có thể bị bỏ qua. Đây là điểm khác quan trọng so với hành vi của bộ builder legacy từng xử lý các stage đứng trước target theo trình tự.

Tuy nhiên, `--target` **không đồng nghĩa “chỉ thực thi duy nhất một stage”**. Nếu stage đó `FROM base` hoặc `COPY --from=artifact`, BuildKit vẫn phải có kết quả của các dependency liên quan. Cache có thể làm một dependency không cần thực thi lại, nhưng nó **vẫn là dependency trong đồ thị**.

### 6.1. Cần xác nhận target cuối nếu có nhiều stage

Không dùng `--target` thì build Dockerfile thường lấy **stage cuối cùng** làm target mặc định. Nếu thêm stage `debug` sau `release`, mặc định build có thể chuyển sang `debug` thay vì `release`. Do đó, CI/CD quan trọng nên chỉ định `--target release` rõ ràng khi Dockerfile chứa nhiều stage dành cho dev/test/package.

### 6.2. Kỹ thuật cố ý tạo đường kiểm thử bắt buộc

Có ba chiến lược:

- **CI gate riêng:** build `--target verify` rồi chỉ build `release` khi pass. Dễ tách test/release và không đưa file test vào image cuối.
- **Dependency trực tiếp:** `release` dùng output `verify` qua `COPY --from=verify` hoặc BuildKit mount. Kiểm thử thành prerequisite trong build graph.
- **Stage release kế thừa test:** `FROM verify AS release` nếu thật sự muốn kế thừa filesystem/config. Cần cân nhắc vì có thể đưa các dependency chỉ dùng test vào stage sau hoặc làm image lớn.

Chọn chiến lược dựa trên mục tiêu tối ưu cache, truy vết CI, tính an toàn của artifact và kích thước runtime image. Không coi việc “stage test xuất hiện trong Dockerfile” là bằng chứng release đã qua test.

## 7. Song song ở cấp stage khác song song ở cấp thao tác

Đồ thị phụ thuộc xuất hiện ở cả hai cấp độ:

- **Giữa các stage:** hai nhánh `app-build` và `docs-build` có thể chạy song song khi không phụ thuộc nhau.
- **Bên trong một stage:** các bước `RUN`, `COPY` thường hình thành chuỗi snapshot nối tiếp; bước sau cần đầu ra của bước trước, nên phần có phụ thuộc không thể chạy đồng thời.

```mermaid
flowchart LR
    Src["COPY source"] --> A["RUN compile"]
    A --> B["RUN package"]
    B --> C["RUN checksum"]
    OtherSrc["COPY docs"] --> D["RUN generate docs"]
    C --> Final["Final image"]
    D --> Final
```

Trong sơ đồ, `compile → package → checksum` là chuỗi bắt buộc; `generate docs` có thể xảy ra song song với phần của chuỗi app khi có đủ đầu vào. Không nên tách các bước thành nhiều stage chỉ để tạo tên mới nếu tất cả vẫn phụ thuộc tuần tự và làm phức tạp cache.

### 7.1. Các nguyên nhân khiến không thấy tác vụ chạy đồng thời

| Hiện tượng | Giải thích có thể xảy ra |
| --- | --- |
| Nhiều stage nhưng thực thi nối tiếp | Các stage có cạnh `FROM`/`COPY --from` hoặc cùng chờ đầu vào |
| Chỉ thấy `CACHED` | Cache đã tái sử dụng đầu ra, không cần thực thi lại |
| Thứ tự log trông tuần tự | Log được trình bày theo step; thao tác quá nhanh để quan sát |
| Tài nguyên host gần hết | CPU, RAM, disk I/O, network hoặc builder worker là nút thắt |
| Các branch có vẻ độc lập nhưng cùng bị invalidate | Stage chung hoặc `COPY . .` sớm khiến nhiều nhánh phụ thuộc cùng một snapshot |
| Buildx hoạt động nhưng không nhanh hơn | Buildx là CLI; khả năng tăng tốc phụ thuộc đồ thị công việc và bộ solver/worker |

**Không có bảo đảm** hai RUN độc lập sẽ luôn bắt đầu đúng cùng một thời điểm. BuildKit có thể ưu tiên cache, giới hạn số thao tác song song hoặc phải chờ tải base image. Điều có thể khẳng định là **đồ thị cho phép** scheduler thực hiện đồng thời khi các prerequisite đã sẵn sàng.

## 8. Tối ưu phụ thuộc và phạm vi cache

### 8.1. Nguyên tắc: một thay đổi chỉ nên làm invalid những gì thực sự cần

Một cách viết dễ gây invalidation rộng:

```dockerfile
FROM alpine:3.21 AS common
WORKDIR /src
COPY . .

FROM common AS app-build
RUN sh ./build-app.sh

FROM common AS docs-build
RUN sh ./build-docs.sh
```

Đây là mô hình **minh họa**; các script chưa được cung cấp trong bài lab. Vì cả hai nhánh cùng bắt đầu từ stage `common` đã `COPY . .`, chỉ thay `docs.md` cũng có thể đổi snapshot của `common` và khiến cache của `app-build` bị ảnh hưởng dù app không dùng file tài liệu.

Thiết kế cô lập hơn:

```dockerfile
FROM alpine:3.21 AS app-input
WORKDIR /app
COPY app.txt .

FROM app-input AS app-build
RUN mkdir /out && cp app.txt /out/

FROM alpine:3.21 AS docs-input
WORKDIR /docs
COPY docs.txt .

FROM docs-input AS docs-build
RUN mkdir /out && cp docs.txt /out/
```

Với hai nhánh này, thay `docs.txt` không trực tiếp thay snapshot `app-input`. BuildKit có thể tái sử dụng cache phía app nếu những đầu vào khác không đổi.

**Lưu ý:** dùng base image giống nhau trong hai stage **không nhất thiết nhân đôi dung lượng blob** trên disk; các nội dung giống nhau có thể được chia sẻ trong content store/cache. Cần đo thực tế thay vì tránh mọi stage riêng chỉ vì sợ “copy lại cả hệ điều hành”.

### 8.2. Cache hoạt động theo phụ thuộc và input, không theo tên stage đơn thuần

Khả năng cache hit phụ thuộc loại thao tác, nội dung nguồn, image base, lệnh, cấu hình, build args, mount và metadata liên quan. Khi một node thay đổi, các node phụ thuộc vào đầu ra của nó có thể cần giải lại. Nhưng nhánh không phụ thuộc vào node đó vẫn có cơ hội tái sử dụng kết quả.

Ví dụ:

- Sửa `app.txt`: nhánh app có thể rebuild; docs giữ cache.
- Sửa `docs.txt`: nhánh docs có thể rebuild; app giữ cache.
- Đổi digest base image Alpine: các stage bắt đầu từ base đó có thể cần build lại theo dependency.
- Sửa một bước `RUN` trong `app-build`: không có lý do tự động invalidate `docs-build` nếu chúng độc lập.

Đây là **cơ chế cache có điều kiện**; không phải bảo đảm cứng vì cache có thể đã bị xóa, driver khác, nền tảng khác hoặc có các đầu vào không tái lập được.

### 8.3. Tổ chức Dockerfile theo tầng thay đổi

Với project Java, Node.js hoặc Go, một lựa chọn thường hữu ích là:

1. Copy file mô tả dependency/version trước để tải/cài dependency.
2. Giữ bước này tách với việc copy toàn bộ source thường xuyên thay đổi.
3. Sau đó mới copy source và compile/test.
4. Với nhánh độc lập như docs, codegen hoặc assets, chỉ đưa các input nó cần.
5. Final stage chỉ copy runtime artifact cần thiết, không mang toàn bộ toolchain build.

Thứ tự hợp lý giúp giảm invalidation và tạo điều kiện cache; không có nghĩa mọi hệ thống có cùng Dockerfile tối ưu.

### 8.4. Cache mount khác filesystem layer

BuildKit có `RUN --mount=type=cache` để hỗ trợ cache package/build tools:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/app .
```

Đây là **mẫu cấu trúc** cho project Go có `go.mod`/`go.sum` và source hợp lệ, không phải project hoàn chỉnh của lab. Cache mount cho phép những lần build tiếp theo tận dụng dữ liệu bên ngoài kết quả layer thông thường; nội dung cache **không tự được đưa vào image cuối**. Công cụ nào không chịu được truy cập đồng thời đến cùng cache có thể cần cấu hình chia sẻ phù hợp, chẳng hạn `sharing=locked`.

Cache mount có thể giúp giảm tải mạng/build, nhưng **không biến một chuỗi phụ thuộc thành hai nhánh độc lập**. Đồng thời không cho secret vào cache có thể truy xuất ngoài phạm vi mong muốn; với secret lúc build, dùng `RUN --mount=type=secret` và phân quyền phù hợp thay vì ARG/ENV chứa token.

## 9. Quan sát BuildKit bằng Buildx và phân biệt cache với song song

### 9.1. Kiểm tra builder đang dùng

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

Các lệnh này giúp biết builder đang được chọn và driver liên quan. Thông tin cụ thể của `docker buildx inspect` tùy môi trường; nếu cần kiểm tra tính sẵn sàng của một builder trước khi build, Buildx có tùy chọn `--bootstrap`, nhưng lệnh đó có thể khởi tạo tài nguyên builder. Không tự tạo builder hoặc thay context host production chỉ để học phần quan hệ dependency.

Các driver thông dụng gồm `docker` và `docker-container`. Driver quyết định nơi BuildKit chạy, khả năng cấu hình riêng, cache/output và hỗ trợ multi-platform. Đối với demo sử dụng `--load` và một platform, hãy chọn builder tương thích với local image store.

### 9.2. `--progress=plain` để đọc thao tác

```bash
docker buildx build \
  --progress=plain \
  --target release \
  --load \
  -t build-dag-lab:release .
```

Quan sát các dòng có `[app-build ...]`, `[docs-build ...]` hoặc `CACHED`; mức chi tiết thay đổi giữa phiên bản frontend/BuildKit. Nếu cần quan sát thời gian thực thi, đo bằng một quy trình test có đầu vào cố định và cache phù hợp, không chỉ đọc thứ tự log bằng mắt.

Không dùng `--no-cache` để “chứng minh tăng tốc” rồi so sánh trực tiếp với lần build có cache: hai điều kiện đo khác nhau. `--no-cache` có thể giúp ép nhiều thao tác được thực thi lại trong môi trường lab, nhưng sẽ làm build lâu hơn và tăng tải tài nguyên.

### 9.3. Cache giữa local và CI là hai phạm vi khác

Builder local có cache trên máy của người học. CI runner mới tạo có thể không giữ cache lần trước, nên một DAG được thiết kế tốt vẫn phải tải và thực thi lại nhiều bước nếu không cấu hình cache phù hợp.

Buildx hỗ trợ các cơ chế xuất/nhập cache tùy driver và backend, ví dụ `--cache-to`/`--cache-from`. Việc này hữu ích cho CI/CD, nhưng **không tự thay đổi quan hệ phụ thuộc**: nó chỉ tăng cơ hội tái sử dụng node đã có kết quả trước đó. Chỉ đưa cache lên registry/bucket đã được quản trị quyền và dữ liệu an toàn theo chính sách tổ chức.

## 10. Multi-platform build: thêm một chiều cho đồ thị

Một Buildx build có thể yêu cầu nhiều platform:

```text
linux/amd64
linux/arm64
```

Với mỗi platform, BuildKit cần giải những dependency tương ứng. Một số công việc có thể độc lập hoặc dùng cache chung, một số phụ thuộc toolchain/architecture và phải xử lý riêng. BuildKit **có thể** lập lịch nhiều công việc đồng thời tùy builder nodes và tài nguyên, nhưng hiệu suất thay đổi theo việc dùng native worker, emulation hay cross-compilation.

Ví dụ cú pháp phát hành đa platform (**không chạy nếu chưa có quyền push lên registry**):

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --target release \
  --push \
  -t registry.example.com/team/app:1.0 .
```

`registry.example.com` chỉ là tên mẫu. Để thực thi cần registry thật, quyền push, Dockerfile hỗ trợ platform tương ứng và builder có khả năng build các kiến trúc được yêu cầu. `--push` sẽ gửi artifact ra registry; trong bài lab chỉ dùng `--load` một platform để tránh thay đổi hệ thống bên ngoài.

**Cần phân biệt:**

- *Song song giữa các stage:* hai nhánh tài liệu/app độc lập trong cùng một platform.
- *Song song giữa các platform:* BuildKit có thể thực hiện phép toán cho AMD64 và ARM64 cùng lúc.
- *Khả năng chạy một platform:* image phải có biến thể phù hợp hoặc môi trường builder phải hỗ trợ cross-build/emulation tương ứng.

`--load` cho build nhiều platform có hạn chế tùy driver và image store, nên không mặc định nó hoạt động giống `--push`. Khi xuất một image đa kiến trúc ra registry, artifact có thể là **image index** trỏ tới nhiều platform manifests, mỗi loại có image config/layers riêng.

## 11. Sai lầm phổ biến khi thiết kế dependency

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Stage xuất hiện trước chắc chắn được build” | BuildKit thường chỉ giải các stage reachable từ target | Chỉ định `--target` và kiểm tra cạnh từ `FROM`/`COPY --from` |
| “Có stage test trước release thì release đã được test” | Test không được tham chiếu có thể bị bỏ qua | CI gate hoặc tạo dependency kiểm thử thật |
| “Hai stage luôn chạy song song” | Có thể bị ràng buộc bởi base, artifact hoặc snapshot | Vẽ DAG, xác định predecessor của từng bước |
| “Các `RUN` liên tiếp cùng stage là song song” | Các snapshot thường phụ thuộc tuần tự | Chỉ tách nhánh khi không có dependency dữ liệu |
| “`FROM base AS docs` không liên quan `base`” | Stage docs kế thừa base | Xác nhận cạnh do `FROM` |
| “`COPY --from=build` không làm build đợi stage build” | COPY cần dữ liệu từ output build | Coi COPY là một cạnh dependency |
| “`COPY . .` luôn tối ưu” | Đưa quá nhiều file vào snapshot/cache key | Tách input theo nhu cầu từng stage và dùng .dockerignore |
| “CACHED có nghĩa stage không thuộc graph” | Dependency vẫn tồn tại, chỉ reuse output | Phân biệt skip unreachable với cache hit |
| “Thêm Buildx luôn nhanh” | Buildx là CLI; tốc độ phụ thuộc BuildKit solver, workload và tài nguyên | Tối ưu DAG, đo cache/network/CPU |
| “Cùng base image thì mỗi stage chiếm bản sao disk” | Content store có thể chia sẻ layer/blob giống nhau | Đo storage thay vì suy từ số stage |
| “Chạy release là tự chạy verify của CI” | CI gate và Dockerfile DAG là hai thứ riêng | Document/validate bước pipeline bắt buộc |
| “Dùng secret trong ARG giúp cache nhanh” | Secret có thể lộ trong metadata/log/cache | Dùng BuildKit secret mount, phân quyền registry |
| “Tăng concurrency chắc chắn giảm thời gian build” | CPU/memory/I/O contention có thể tăng | Theo dõi tài nguyên và giới hạn worker khi cần |

### 11.1. Quy trình điều tra một build “chậm bất thường”

1. **Xác minh target và builder:** `docker buildx ls`, `--target` đang là gì, build context có đúng không?
2. **Vẽ các cạnh dependency:** stage nào `FROM`, `COPY --from` hoặc `RUN --mount=...from=...` từ stage nào?
3. **Đọc log `--progress=plain`:** bước nào lâu, bước nào `CACHED`, phần tải base image có bị network chặn?
4. **Kiểm tra cache invalidation:** thay file nào, có `COPY . .` sớm hoặc ARG thay liên tục không?
5. **Kiểm tra tài nguyên:** CPU, RAM, đĩa, I/O và builder worker có đang thiếu/chờ không?
6. **Kiểm tra kết quả:** image có đúng artifact, target, platform không? Stage test có thực sự được yêu cầu không?

Thứ tự trên giúp phân biệt vấn đề **đồ thị**, **cache**, **mạng** và **tài nguyên** mà không thay đổi nhiều yếu tố cùng lúc.

## 12. Bài tập thiết kế: chọn đồ thị đúng cho CI/CD

### 12.1. Tình huống A — API Java, frontend và tài liệu

Một repository có ba nhiệm vụ: biên dịch Java API, build frontend và tạo docs. Image cuối chỉ cần JAR và static assets, docs được xuất thành artifact CI riêng.

Hãy vẽ DAG sao cho:

- Nhánh Java và frontend có thể chạy độc lập.
- Release cần **JAR + static assets**, không vô tình phụ thuộc docs nếu docs không phục vụ trong runtime.
- Test Java là một bước bắt buộc của pipeline (hoặc dependency được khai báo rõ), không được coi là đã chạy chỉ vì stage test đứng trước release.
- Khi chỉ sửa tài liệu, cache app và frontend vẫn có cơ hội được dùng.

Giải thích stage nào được build khi dùng `--target release` và khi dùng `--target docs`.

### 12.2. Tình huống B — Kiểm thử không chạy

Một Dockerfile có dạng:

```dockerfile
FROM alpine:3.21 AS test
RUN echo "test phase"

FROM alpine:3.21 AS release
RUN echo "release phase"
CMD ["true"]
```

Bạn chạy:

```bash
docker buildx build --progress=plain --target release .
```

Hỏi: Stage `test` có bắt buộc chạy không? **Không**. Dù `test` xuất hiện ở trước, `release` không có cạnh đến `test`. Hãy đề xuất hai cách đảm bảo test được thực thi trước khi release: một cách ở pipeline và một cách bằng dependency thật trong Dockerfile.

### 12.3. Tình huống C — Đổi một file làm build lại cả hai nhánh

Một Dockerfile có `FROM alpine AS common` rồi `COPY . .`, tiếp theo hai stage `FROM common AS api` và `FROM common AS docs`. Chỉ sửa `docs.md` nhưng cả hai nhánh bị invalid cache.

Hãy sửa thiết kế để phần API chỉ phụ thuộc đầu vào API; phần docs chỉ phụ thuộc tài liệu. Giải thích vì sao cache key của `common` là nguyên nhân làm invalidation lan rộng.

### 12.4. Câu hỏi ôn tập

1. BuildKit khác Buildx về vai trò gì?
2. LLB là gì và vì sao phù hợp để biểu diễn phụ thuộc?
3. Một Dockerfile có năm stage có chắc năm stage đều được build khi chọn target cuối không?
4. `FROM base AS app` tạo quan hệ dependency nào?
5. `COPY --from=builder` khác `FROM builder` ở dữ liệu và metadata được dùng thế nào?
6. `RUN --mount=type=bind,from=...` có thể tạo dependency giữa các stage không?
7. Vì sao hai RUN liên tiếp trong cùng stage thường không thể chạy song song?
8. Cache hit và stage bị loại khỏi đồ thị target khác nhau thế nào?
9. Vì sao một stage test được đặt trước release không bảo đảm test chạy?
10. Nếu muốn release bắt buộc pass test, có thể làm điều đó ở tầng nào?
11. Vì sao `COPY . .` ở stage chung dễ gây invalidation cho nhiều nhánh?
12. Khi chạy `--target docs-build`, BuildKit có cần chạy `app-build` không?
13. Vì sao nhiều nhánh độc lập không có nghĩa tốc độ build luôn nhanh hơn?
14. `--load` và `--push` khác nhau ở nơi xuất image và yêu cầu quyền thế nào?
15. Vì sao multi-platform build không đồng nghĩa với song song giữa stage?

**Ghi nhớ:** BuildKit tối ưu bản dựng theo **đồ thị phụ thuộc**, không đơn giản chạy toàn bộ Dockerfile theo thứ tự từ trên xuống. Các nhánh độc lập có thể được giải song song và dùng cache riêng; các nút có cạnh `FROM`, `COPY --from` hoặc `RUN --mount=...from=...` phải đợi đầu vào. Hãy chọn `--target` rõ ràng, cô lập source theo nhánh, xác minh các bước kiểm thử bắt buộc và kiểm tra artifact thực tế trước khi triển khai image.
