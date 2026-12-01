# COPY, ADD và khác biệt khi đưa tệp vào image

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích `COPY` và `ADD` đưa dữ liệu vào filesystem của **image đang build** như thế nào, phân biệt với bind mount và volume khi **chạy container**.
- Viết đúng cú pháp nguồn/đích, xử lý file, thư mục, đường dẫn tuyệt đối/tương đối và tên file có khoảng trắng.
- Phân biệt rõ ba khả năng đặc biệt của `ADD`: **giải nén tar cục bộ**, **tải URL** và **lấy nội dung Git repository**, cũng như giới hạn của từng khả năng.
- Dùng `COPY --from` để chuyển artifact giữa các stage khi xây dựng multi-stage image; đặt UID/GID và permission bằng các tùy chọn thích hợp.
- Kết hợp **build context**, `.dockerignore`, BuildKit, cache và các biện pháp bảo vệ secret để xây image nhỏ, tái lập và an toàn hơn.
- Đọc thông báo lỗi build thường gặp, chọn đúng hướng xử lý và tự kiểm chứng sự khác biệt qua một bài thực hành.

## 1. Bài toán: đưa mã nguồn, cấu hình và artifact vào image

Một Dockerfile mô tả cách tạo image: chọn base image, khai báo các bước build và đặt cấu hình mặc định khi khởi chạy. Một nhiệm vụ phổ biến là **đưa file vào image**. Ví dụ với ứng dụng web:

- Mã nguồn cần được copy để biên dịch.
- File cấu hình không nhạy cảm cần có sẵn ở đường dẫn cố định.
- Artifact sau build cần được đưa vào image runtime.
- Một tập tài nguyên tĩnh có thể đang ở dạng file `.tar.gz`.

Docker có hai chỉ thị rất gần nhau về hình thức nhưng không hoàn toàn tương đương:

~~~dockerfile
COPY ./app /opt/app
ADD  ./assets.tar.gz /opt/assets/
~~~

Trong ví dụ, `COPY` đưa file/thư mục nguồn vào image; còn `ADD` có thể **tự động giải nén** file tar cục bộ được Docker nhận diện là archive. Cả hai thao tác diễn ra **trong lúc build image**, không phải lúc container đang xử lý request.

### Mô hình luồng dữ liệu

~~~mermaid
flowchart LR
    A["Build context<br/>file được phép gửi cho builder"] --> C["COPY / ADD"]
    B["Stage trước / image khác<br/>qua COPY --from"] --> C
    D["HTTP(S) / Git source<br/>qua ADD"] --> C
    C --> E["Filesystem và metadata<br/>image đang build"]
    E --> F["docker run: container<br/>image layers + writable layer"]
    G["Bind mount / volume<br/>gắn khi chạy container"] -. "Không phải COPY/ADD" .-> F
~~~

Điểm quan trọng: **`COPY` và `ADD` không phải lệnh copy vào một container đang chạy**. Nếu muốn chuyển file tới container đã tồn tại, Docker CLI có lệnh `docker cp`; nếu muốn dữ liệu được cập nhật độc lập với image, thường dùng bind mount hoặc volume, tùy nhu cầu.

## 2. So sánh nhanh COPY và ADD

| Tiêu chí | `COPY` | `ADD` |
| --- | --- | --- |
| File/thư mục từ build context | **Có** | **Có** |
| File/thư mục từ stage, image hoặc named context khác | **Có**, bằng `--from` | Không phải chức năng tương đương của `ADD` |
| Tự giải nén **archive tar cục bộ** được nhận diện | **Không** | **Có**, khi nguồn là tar cục bộ phù hợp |
| Tải file qua URL HTTP(S) | **Không** | **Có** |
| Lấy nội dung từ Git repository theo cú pháp hỗ trợ | **Không trực tiếp** | **Có**, với builder và cú pháp phù hợp |
| Điều chỉnh ownership và mode | `--chown`, `--chmod` khi hỗ trợ | `--chown`, `--chmod` khi hỗ trợ |
| Dễ dự đoán đối với file thông thường | Rất rõ ràng: copy đúng file/thư mục | Cần xét liệu nguồn là tar, URL hay Git |
| Lựa chọn mặc định khi chỉ cần copy file | **Ưu tiên** | Chỉ chọn khi thật sự dùng một tính năng đặc thù |

**Quy tắc thực hành:** Nếu nhu cầu là “lấy file/thư mục sẵn có trong context hoặc từ một stage khác”, hãy bắt đầu bằng **`COPY`**. Chọn **`ADD`** nếu bạn chủ động muốn dùng tính năng riêng, chẳng hạn tự giải nén archive tar cục bộ; với remote source, còn cần đánh giá tính tái lập, checksum và độ tin cậy.

Đây là **khuyến nghị để thiết kế**, không phải một quy định rằng `ADD` luôn sai. Hai chỉ thị đều hợp lệ, miễn là bạn hiểu hành vi của nguồn và kiểm soát được dữ liệu đi vào image.

## 3. Cú pháp COPY và ADD

Hai chỉ thị có dạng shell-like và JSON array:

~~~dockerfile
# Dạng thường
COPY [--chown=<user>:<group>] <src> ... <dest>
ADD  [--chown=<user>:<group>] <src> ... <dest>

# Dạng JSON
COPY ["<src>", "...", "<dest>"]
ADD  ["<src>", "...", "<dest>"]
~~~

Các dòng có ký hiệu `<...>` trong khối trên là **mẫu cú pháp**, không phải Dockerfile chạy trực tiếp. Với đường dẫn có khoảng trắng hoặc cách quote phức tạp, dạng JSON dễ kiểm soát hơn:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY ["my config.json", "/app/my config.json"]
~~~

Ví dụ này chỉ build thành công khi build context có file `my config.json`.

### 3.1. Nguồn (source) được đọc từ đâu?

Trong trường hợp thông thường, source là **đường dẫn trong build context**, không phải đường dẫn tùy ý trên máy người chạy `docker build`.

~~~text
project/
├── Dockerfile
├── src/
│   └── app.js
├── public/
│   └── logo.svg
└── .dockerignore
~~~

Nếu chạy:

~~~bash
cd project
docker build -t demo-copy:1.0 .
~~~

Dấu `.` cuối lệnh là **build context**. Builder có thể truy cập `src/app.js` và `public/logo.svg` nếu không bị `.dockerignore` loại trừ.

Trong Dockerfile:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY src/ ./src/
COPY public/logo.svg ./public/logo.svg
~~~

**`COPY src/ ...` không tìm từ thư mục chứa Dockerfile theo một quy tắc độc lập; nó tìm trong build context.** Khi dùng `docker build -f path/to/Dockerfile CONTEXT`, Dockerfile và context có thể nằm ở những nơi khác nhau.

### 3.2. Đích (destination) là đường dẫn trong filesystem image

~~~dockerfile
FROM alpine:3.21
WORKDIR /srv/app
COPY hello.txt ./hello.txt
COPY config.json /etc/myapp/config.json
~~~

Trong đó:

- `./hello.txt` là đích tương đối theo `WORKDIR` đang có, tức `/srv/app/hello.txt`.
- `/etc/myapp/config.json` là đường dẫn tuyệt đối trong filesystem image.
- Các thư mục đích cần thiết có thể được builder tạo ra theo ngữ nghĩa của chỉ thị, với quyền mặc định phù hợp.

**Dấu `/` ở cuối đích có ý nghĩa**:

~~~dockerfile
COPY notes.txt /opt/notes
COPY notes.txt /opt/notes-dir/
~~~

Lệnh đầu đặt nội dung file vào **`/opt/notes`**; lệnh sau đặt file có tên **`notes.txt`** trong thư mục **`/opt/notes-dir/`**.

Nếu có **nhiều source**, đích phải là một thư mục, thường được viết với dấu `/` ở cuối:

~~~dockerfile
COPY app.js package.json /app/
~~~

### 3.3. Khi source là thư mục

~~~dockerfile
COPY ./static/ /usr/share/app/static/
~~~

Docker copy **nội dung trong thư mục nguồn** vào thư mục đích tương ứng, bao gồm các file/thư mục con không bị loại trừ. Một thư mục rỗng hoặc các đường dẫn đích khác nhau có thể dẫn đến cách tổ chức filesystem khác kỳ vọng; hãy quan sát kết quả bằng một lệnh `RUN ls -la ...` hoặc chạy container thử.

Nếu ở đích đã có file cùng tên, quá trình copy có thể ghi đè/merge theo quy tắc tương ứng; nếu hai loại đối tượng file và thư mục xung đột, build có thể báo lỗi. Đừng dựa vào suy đoán rằng mọi trường hợp sẽ tự ghép “thêm một thư mục cấp trên”.

## 4. Build context và .dockerignore: điều kiện quyết định file nào đi vào image

Builder chỉ có thể sử dụng source nằm trong context (hoặc những nguồn đặc biệt được chỉ định). Điều này giúp cô lập thao tác build khỏi các đường dẫn bên ngoài không có trong context.

Ví dụ không nên kỳ vọng có quyền đọc file nằm bên ngoài:

~~~dockerfile
# Nếu ../private.env nằm ngoài build context, COPY không thể lấy nó theo ý định này
COPY ../private.env /app/private.env
~~~

Builder hiện đại có thể **chuẩn hóa hoặc loại bỏ các thành phần đi ngược thư mục** trong đường dẫn; kết quả không cho phép tùy ý đi ra ngoài context. Cách đúng là thiết kế context chứa **đúng những file hợp lệ cần build**, không cố dùng `../` để mở rộng quyền đọc.

### 4.1. Dùng .dockerignore để giảm context và tránh đóng gói nhầm

File `.dockerignore` đặt tại root của build context có thể chứa:

~~~dockerignore
.git
node_modules
dist
*.log
.env
.env.*
secrets/
~~~

Các pattern chỉ mang tính ví dụ; nếu bạn định **COPY thư mục `dist` đã build sẵn**, không thể bỏ qua nó rồi vẫn kỳ vọng builder đọc được. Phải điều chỉnh cho đúng chiến lược build.

Lợi ích của `.dockerignore`:

- Giảm dữ liệu đưa vào context và chi phí truyền cho builder.
- Hạn chế file phát triển, log, credential bị đưa vào build ngoài ý muốn.
- Giảm khả năng thay đổi file không liên quan làm ảnh hưởng cache.

Nhưng **`.dockerignore` không phải một kho chứa bí mật an toàn** và không thay thế review nội dung image. Không đặt secret trong image thông qua `COPY`, `ADD`, `ARG` hoặc giá trị môi trường build rồi hy vọng lệnh `RUN rm` xóa sạch lịch sử layer.

Nếu source bị ignore, một lệnh `COPY` hoặc `ADD` tham chiếu đến nó có thể thất bại vì builder **không nhìn thấy file đó**. Các trường hợp đặc biệt như Dockerfile và file ignore còn có quy tắc chuyển cho builder để xử lý cấu hình build; việc có mặt trong quá trình xử lý không đồng nghĩa chúng được phép copy tùy ý vào image.

### 4.2. Context có thể không phải thư mục local

Docker/BuildKit còn hỗ trợ context từ Git URL, tarball URL hoặc named context trong một số workflow. Nguyên tắc của `COPY` vẫn là **đọc từ context mà builder được cấp**, còn `COPY --from` cho phép chọn một stage/image/context khác. Với Git context, việc xử lý metadata `.git` và permissions có thể khác thư mục local; không nên suy diễn rằng mọi file ẩn trong repository đều sẵn có.

## 5. COPY: cách đưa file/thư mục vào image một cách rõ ràng

Ví dụ một ứng dụng Node.js có cấu trúc:

~~~text
node-app/
├── Dockerfile
├── package.json
├── package-lock.json
└── src/
    └── server.js
~~~

Một Dockerfile minh họa cách tách dependency khỏi mã nguồn:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

# Chỉ copy manifest trước để cache bước cài dependency hiệu quả hơn
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Sau đó mới copy mã nguồn ứng dụng
COPY src/ ./src/

CMD ["node", "src/server.js"]
~~~

Ví dụ này giả định `package-lock.json` hợp lệ và `src/server.js` là chương trình chạy được. Bạn cần điều chỉnh phiên bản base image, thời hạn hỗ trợ và chính sách pin digest theo quy trình của tổ chức.

**Vì sao tách hai bước COPY?**

Khi chỉ sửa `src/server.js`, các file manifest không thay đổi; BuildKit có thể tái sử dụng cache của bước `npm ci` nếu các yếu tố đầu vào liên quan vẫn giữ nguyên. Khi sửa lockfile, bước cài dependency phải được xem xét lại.

Không có một công thức tối ưu cache duy nhất: với dự án có workspace, package manager khác, build secrets hoặc native dependencies, các tệp đầu vào và thứ tự build sẽ khác.

### COPY không thay thế package manager

`COPY package.json ...` chỉ đặt file trong image; nó không cài dependency. Cài đặt xảy ra ở `RUN npm ci` (hoặc công cụ tương ứng). Phân biệt:

- `COPY`, `ADD`: cung cấp file cho build stage.
- `RUN`: thực hiện chương trình trong môi trường build.
- `CMD`, `ENTRYPOINT`: thiết lập lệnh mặc định khi container chạy.

## 6. ADD đặc biệt thứ nhất: tự giải nén archive tar cục bộ

Đây là điểm khác biệt dễ gặp nhất.

Giả sử trong context có `assets.tar.gz` là archive tar hợp lệ, chứa:

~~~text
assets/
└── readme.txt
~~~

So sánh:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app

COPY assets.tar.gz /app/assets.tar.gz
ADD assets.tar.gz /opt/unpacked/
~~~

Kết quả dự kiến:

- `COPY` giữ nguyên file nén ở **`/app/assets.tar.gz`**.
- `ADD` nhận diện một **archive tar cục bộ** phù hợp rồi giải nén các thành phần bên trong vào **`/opt/unpacked/`**, nên có thể thấy `/opt/unpacked/assets/readme.txt`.

Docker hỗ trợ nhận diện nhiều dạng tar archive cục bộ, chẳng hạn tar không nén hoặc tar nén bằng gzip, bzip2, xz. Quyết định giải nén dựa trên **định dạng nội dung**, không chỉ đuôi file. Một file `.zip` thông thường **không được `ADD` tự giải nén như tar**.

> **Đặc biệt quan trọng:** Archive tar được tải từ một **HTTP(S) URL** bằng `ADD` **không được tự giải nén** theo quy tắc dành cho tar cục bộ. Với URL, `ADD` tải nội dung file; nếu cần giải nén, bạn phải có bước thích hợp và kiểm tra nguồn.

### Nên dùng COPY + giải nén ở RUN khi nào?

Bạn có thể cần kiểm soát rõ hơn quyền file, đường dẫn, thứ tự giải nén và kiểm tra checksum:

~~~dockerfile
FROM alpine:3.21
COPY assets.tar.gz /tmp/assets.tar.gz
RUN mkdir -p /opt/assets \
    && tar -xzf /tmp/assets.tar.gz -C /opt/assets \
    && rm /tmp/assets.tar.gz
~~~

Ví dụ trên cho phép bạn thêm bước kiểm tra nội dung archive trước khi extract. Tuy nhiên, vì archive đã được `COPY` vào một layer trước `RUN`, thao tác xóa file ở layer sau **không nhất thiết thu hồi byte từ layer trước**. Nếu tối ưu kích thước là ưu tiên, nên cân nhắc tự động giải nén tar cục bộ với `ADD`, sắp xếp lại quy trình build, hoặc dùng multi-stage để chỉ chuyển artifact cuối cùng.

Ngoài ra, **archive không đáng tin cậy có thể chứa đường dẫn, symlink, permission bất thường hoặc file không mong muốn**. Đừng tự giải nén dữ liệu chưa được kiểm tra vào thư mục hệ thống nhạy cảm.

## 7. ADD đặc biệt thứ hai: tải file từ HTTP(S) URL

`ADD` có thể dùng một URL làm nguồn:

~~~dockerfile
# Cú pháp minh họa; URL phải có thật và nội dung được phê duyệt
FROM alpine:3.21
ADD https://downloads.example.org/tool/release.bin /opt/tool/release.bin
~~~

Khác với `COPY`, `ADD` sẽ yêu cầu builder tải nội dung từ URL rồi ghi vào image. Đây là tính năng thuận tiện nhưng đem lại những biến số:

1. URL có thể thay đổi nội dung theo thời gian.
2. Server có thể không còn phục vụ file hoặc trả mã lỗi.
3. Đường mạng và chính sách proxy/TLS của môi trường build ảnh hưởng kết quả.
4. File tải về không tự được kiểm chứng chữ ký chỉ vì kết nối sử dụng HTTPS.
5. Archive tar lấy bằng URL không tự giải nén như tar từ context.

### 7.1. Dùng checksum khi lấy URL

Dockerfile frontend hỗ trợ `ADD --checksum` cho nguồn HTTP(S) ở các phiên bản phù hợp. Ý tưởng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
# Thay toàn bộ placeholder bằng giá trị SHA-256 đã xác minh từ nguồn đáng tin cậy.
ADD --checksum=sha256:<sha256-hex-thuc-te> \
    https://downloads.example.org/tool/release.bin \
    /opt/tool/release.bin
~~~

Đây là **mẫu minh họa, không thể chạy nguyên xi**. Checksum phải là giá trị SHA-256 có thật; nếu nội dung tải về khác checksum, build phải thất bại thay vì âm thầm dùng byte mới.

**`--checksum` không dùng để kiểm tra archive tar cục bộ hoặc Git source bằng cùng cơ chế trên.** Nó dành cho nguồn HTTP(S) theo cú pháp hỗ trợ của Dockerfile frontend.

### 7.2. Tải trong RUN khi cần xác minh phức tạp

Nếu quy trình cần xác minh chữ ký, kiểm tra SBOM, giải nén có lựa chọn hoặc dùng proxy/credential đặc biệt, có thể chủ động tải trong `RUN`. Với BuildKit, một số trường hợp nên dùng cache mount và secret mount thay vì đưa token vào Dockerfile.

Lưu ý: dùng `RUN curl ...` **không tự an toàn hoặc tối ưu hơn `ADD URL`**. Bạn vẫn phải khóa phiên bản/checksum, quản lý CA/TLS, kiểm tra lỗi HTTP, và dọn file trung gian trong **cùng một bước build** khi thích hợp.

## 8. ADD đặc biệt thứ ba: nội dung từ Git repository

BuildKit/Dockerfile hỗ trợ dùng Git repository làm nguồn của `ADD` trên những builder tương thích. Ví dụ cú pháp mang tính minh họa:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ADD https://github.com/example-org/example-repo.git#main /opt/source/
~~~

Đường dẫn trên là placeholder cho repository được phép sử dụng; **không phải ví dụ khuyến nghị lấy một nhánh di động cho production**.

Với Git source, builder lấy nội dung repository/đường dẫn theo ref được chỉ định. Các ref như tên branch hoặc tag có thể bị thay đổi theo thời gian; nếu muốn tái lập, ưu tiên ref/commit đã được xác minh và chính sách pin phù hợp. Các tùy chọn nâng cao như `ADD --keep-git-dir=true` điều khiển việc giữ metadata Git khi frontend hỗ trợ; mặc định không nên giả định thư mục `.git` sẽ hiện diện trong image.

### ADD từ Git khác COPY --from

- `ADD <git-url> /dest/`: builder **truy xuất mã nguồn Git từ remote source** theo cú pháp ADD hỗ trợ.
- `COPY --from=build /out/app /usr/local/bin/app`: builder **sao chép file từ filesystem của một build stage hoặc image khác**, không tự clone một repository.

Đối với source code của ứng dụng chính, workflow dễ kiểm soát thường là checkout mã bằng CI với commit cố định rồi build từ context đã được xác minh. Khi có private Git repository, cần dùng cơ chế SSH/secret phù hợp của builder, tránh đưa token hay private key vào Dockerfile, layer và build logs.

## 9. COPY --from: đưa artifact giữa các build stage

Multi-stage build giúp tách môi trường **biên dịch** khỏi môi trường **chạy ứng dụng**. Bạn có thể cài compiler/dependency ở stage đầu, sau đó chỉ chuyển file kết quả sang stage cuối bằng `COPY --from`.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder
RUN mkdir -p /out \
    && printf '#!/bin/sh\necho hello-from-artifact\n' > /out/hello \
    && chmod 0755 /out/hello

FROM alpine:3.21 AS runtime
COPY --from=builder /out/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
~~~

Đây là ví dụ tự chứa: `builder` tạo một shell script nhỏ, `runtime` copy file script đó và đặt làm entrypoint. Nó minh họa cơ chế giữa stage mà không cần compiler bên ngoài.

Build và chạy:

~~~bash
docker build -t multistage-copy-lab:1.0 .
docker run --rm multistage-copy-lab:1.0
~~~

Kết quả mong đợi là dòng `hello-from-artifact`.

**Đặc điểm quan trọng của `COPY --from`:**

- Source được đọc từ **filesystem của stage được chỉ định** (`builder` trong ví dụ), không từ build context ban đầu.
- Đường dẫn source đối với stage được hiểu từ **root filesystem của stage**, không phụ thuộc `WORKDIR` của stage cuối.
- Có thể chỉ định nguồn là **tên stage**, **tên image** hoặc **named build context** theo khả năng Dockerfile/BuildKit.
- Một stage khác có thể dựa trên image/architecture khác; bạn vẫn phải bảo đảm artifact cuối cùng có thể chạy trên nền tảng đích.
- `COPY --from` không copy tự động tất cả runtime dependency của ứng dụng. Nếu binary cần shared libraries hoặc các tệp cấu hình ngoài artifact, phải đưa chúng vào hoặc dùng base image phù hợp.

Ví dụ hướng từ một image có sẵn:

~~~dockerfile
FROM alpine:3.21
# Chỉ mang tính minh họa: path phải tồn tại trong image nguồn
COPY --from=some-image:tag /some/path /usr/local/share/data/
~~~

Khi cần đảm bảo tính tái lập, image ngoài cũng cần được pin phiên bản/digest, tương tự `FROM`.

## 10. Quyền sở hữu và permission: --chown, --chmod

Trên Linux, file được copy vào image có UID/GID và quyền truy cập. Nếu ứng dụng chạy bằng non-root nhưng file thuộc root và thư mục cần ghi không được chuẩn bị, có thể gặp `Permission denied`.

### 10.1. Đặt ownership bằng --chown

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app
COPY --chown=10001:10001 ./app/ /app/
USER 10001:10001
CMD ["sh"]
~~~

`--chown` hỗ trợ nguồn từ context với `COPY` và với `ADD` khi phù hợp trên Linux. Dùng UID/GID dạng số giúp tránh phụ thuộc vào việc image có khai báo username/groupname trong `/etc/passwd` và `/etc/group`. Nếu dùng `--chown=appuser:appgroup`, tên phải phân giải được trong filesystem của image/stage.

Việc **đặt ownership không đồng nghĩa cấp quyền ghi mọi nơi**: permission bits, mount read-only, user namespace, AppArmor/SELinux và chính sách runtime còn có thể áp dụng.

### 10.2. Đặt mode bằng --chmod

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
COPY --chmod=0755 ./scripts/start.sh /usr/local/bin/start.sh
COPY --chmod=0644 ./config/app.conf /etc/myapp/app.conf
ENTRYPOINT ["/usr/local/bin/start.sh"]
~~~

Ví dụ giả định source tương ứng có mặt trong build context. Khi dùng `--chmod`, hãy xác định frontend Dockerfile và backend hỗ trợ cờ này. Mode theo cú pháp thông thường là **octal**; ví dụ `0755` cho file thực thi, `0644` cho file cấu hình chỉ đọc đối với người không phải chủ sở hữu.

**Đừng mặc định `chmod 777` là cách sửa lỗi build.** Quyền mở rộng có thể cho tiến trình khác chỉnh sửa executable hoặc file cấu hình. Nếu mục đích chỉ là cho một user ghi dữ liệu, hãy chuẩn bị đúng ownership và thư mục dữ liệu, hoặc dùng volume phù hợp khi chạy container.

### 10.3. COPY --link và tính chất cache

Với BuildKit/frontend hỗ trợ, `COPY --link` cho phép tách nội dung được copy vào một layer độc lập theo cơ chế giúp tái sử dụng khi các layer trước thay đổi trong những tình huống nhất định:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
COPY --link ./static/ /opt/static/
~~~

Đây là tùy chọn nâng cao, không phải lý do phải thêm `--link` vào mọi lệnh COPY. Một số tình huống liên quan đường dẫn đích có symlink hoặc yêu cầu đọc trạng thái từ các layer trước sẽ có khác biệt ngữ nghĩa. Chỉ dùng khi đã đo hiệu quả cache và bảo đảm image đúng chức năng.

## 11. Layer, cache và kích thước image

Các bước `COPY`/`ADD` làm thay đổi nội dung filesystem của stage; builder ghi nhận chúng trong đồ thị build/cache và các lớp filesystem tương ứng. Nhưng **không thể kết luận “mỗi dòng Dockerfile luôn là một filesystem layer độc lập”**: những chỉ thị metadata không tạo nội dung filesystem, BuildKit có cơ chế tối ưu, và cách hiển thị lịch sử có thể khác.

### 11.1. Vì sao COPY . . dễ làm cache kém hiệu quả?

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
~~~

Với thứ tự này, thay đổi file mã nguồn hoặc tài liệu không liên quan có thể làm thay đổi đầu vào của bước COPY và khiến build không tái sử dụng được cache mong đợi của bước cài dependency.

Một cách bố trí thường tốt hơn:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
~~~

Ví dụ này cần cấu trúc source và lockfile đúng như chỉ định. Ngoài thứ tự Dockerfile, dùng `.dockerignore` và cache mount cho công cụ build (khi thích hợp) cũng góp phần tăng hiệu quả.

### 11.2. Kiểm tra image sau build

~~~bash
docker image ls
docker image inspect --format 'Size={{.Size}} Layers={{json .RootFS.Layers}}' ten-image:tag
docker image history ten-image:tag
docker system df
~~~

`ten-image:tag` là placeholder. Các chỉ số có thể thay đổi theo Docker Engine và image store. Nhiều image có thể dùng chung layer, nên **không cộng SIZE của từng image** để suy ra mức sử dụng đĩa thật.

### 11.3. Một file bí mật đã xóa khỏi image có thật sự biến mất?

Giả sử:

~~~dockerfile
FROM alpine:3.21
COPY secret.txt /tmp/secret.txt
RUN rm /tmp/secret.txt
~~~

File không còn thấy ở filesystem hợp nhất cuối cùng, nhưng **dữ liệu từ layer chứa file có thể vẫn nằm trong image**, bị lộ khi phân tích layer hoặc lịch sử build. Đây là lý do tuyệt đối không dùng `COPY`/`ADD` để đưa mật khẩu, API token, private key hoặc dữ liệu cá nhân nhạy cảm vào image.

Nếu build cần credential tạm thời, sử dụng **BuildKit secret mount** hoặc SSH mount phù hợp:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
# Mẫu cú pháp: secret được builder cấp lúc build, không copy vào layer
RUN --mount=type=secret,id=build_token \
    test -f /run/secrets/build_token
~~~

Dockerfile này chỉ build thành công khi client cung cấp secret đúng ID bằng tùy chọn build thích hợp; đây là minh họa cấu trúc, không phải lý do để đọc một secret bất kỳ rồi in ra log. Secret mount giúp tránh ghi secret vào layer như cách `COPY`, nhưng script build vẫn cần bảo đảm **không cố ý ghi giá trị secret ra artifact, stdout hoặc file cuối cùng**.

## 12. Tự thực hành: cùng một file tar, COPY khác ADD thế nào?

Bài thực hành này tạo một context nhỏ, build image và kiểm tra kết quả, phù hợp trên **Linux/macOS với shell Bash** có `tar`, hoặc WSL/Linux terminal trên Windows. Trên PowerShell, cần chuyển cú pháp tạo file cho phù hợp hoặc chuẩn bị thủ công theo cây thư mục.

### Bước 1 — Chuẩn bị dữ liệu thực hành

Chạy ở một thư mục bạn được phép tạo file:

~~~bash
mkdir -p copy-add-lab/assets
printf 'xin chao tu COPY\n' > copy-add-lab/message.txt
printf 'asset trong archive\n' > copy-add-lab/assets/readme.txt
tar -czf copy-add-lab/assets.tgz -C copy-add-lab assets
~~~

Sau bước này:

~~~text
copy-add-lab/
├── assets/
│   └── readme.txt
├── assets.tgz
└── message.txt
~~~

### Bước 2 — Tạo Dockerfile trong copy-add-lab

Nội dung của file `copy-add-lab/Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app

# COPY không tự giải nén archive
COPY message.txt ./message.txt
COPY assets.tgz ./archive-still-compressed.tgz

# ADD nhận diện tar cục bộ và giải nén vào /demo/
ADD assets.tgz /demo/

# Kiểm chứng kết quả ngay lúc build
RUN test -f /app/message.txt \
    && test -f /app/archive-still-compressed.tgz \
    && test -f /demo/assets/readme.txt

CMD ["sh", "-c", "echo '--- COPY ---'; cat /app/message.txt; ls -l /app/*.tgz; echo '--- ADD ---'; cat /demo/assets/readme.txt"]
~~~

### Bước 3 — Build và chạy

Ở thư mục chứa `copy-add-lab/`:

~~~bash
docker build -t copy-add-lab:1.0 ./copy-add-lab
docker run --rm copy-add-lab:1.0
~~~

Kết quả kỳ vọng gồm dòng `xin chao tu COPY`, tên file `archive-still-compressed.tgz` và nội dung `asset trong archive`. Bài thực hành chứng minh:

- `COPY` giữ nguyên file archive.
- `ADD` giải nén tar cục bộ.
- Một image có thể chứa cả dạng nén và dạng đã giải nén nếu Dockerfile yêu cầu cả hai; cấu hình đó không phải lựa chọn tối ưu kích thước trong ứng dụng thực.

### Bước 4 — Xem layer và dọn dữ liệu lab

~~~bash
docker image history copy-add-lab:1.0
docker image inspect --format '{{json .RootFS.Layers}}' copy-add-lab:1.0

# Chỉ xóa image lab sau khi đã kiểm tra xong
docker image rm copy-add-lab:1.0
~~~

Không cần `docker system prune`. Thư mục `copy-add-lab/` bạn đã tạo trên máy **không tự bị xóa** khi xóa image; chỉ xóa thủ công khi không còn cần cho bài thực hành.

### Thử biến thể

Thay:

~~~dockerfile
ADD assets.tgz /demo/
~~~

bằng:

~~~dockerfile
COPY assets.tgz /demo/assets.tgz
~~~

Sau đó thay điều kiện kiểm tra trong `RUN` và `CMD` tương ứng nếu muốn build tiếp. Bạn sẽ không còn `/demo/assets/readme.txt`: đây là cách xác nhận tự giải nén là **hành vi của ADD đối với tar cục bộ**, không phải một tác vụ ngầm của builder với mọi file có đuôi `.tgz`.

## 13. Dùng COPY/ADD trong Docker Compose và BuildKit

Docker Compose có thể khai báo build context và Dockerfile; việc `COPY`/`ADD` sử dụng được source nào vẫn phụ thuộc context của **mỗi build**:

~~~yaml
services:
  app:
    build:
      context: ./app
      dockerfile: Dockerfile
    image: example/app:local
~~~

Với cấu hình này, `COPY src/ /app/src/` trong `./app/Dockerfile` tìm `src/` **bên trong `./app`**. Nếu Dockerfile được đặt ở vị trí khác với context, việc đọc source vẫn theo context đã chỉ định.

Chạy khi đã có file và thư mục tương ứng:

~~~bash
docker compose config
docker compose build app
docker image inspect example/app:local
~~~

`docker compose config` chỉ xác minh cấu hình Compose sau xử lý; nó không chứng minh mọi `COPY` source tồn tại. Lỗi nguồn chỉ lộ khi builder thực sự thực hiện build hoặc khi các công cụ kiểm tra build phù hợp được dùng.

### BuildKit ảnh hưởng gì?

BuildKit là backend build hiện đại, quản lý context, cache, snapshot và đồ thị bước build. Với source từ Git/URL, cache và tính tái lập phụ thuộc chính sách kiểm tra nội dung, metadata và cách nguồn được truy xuất. Tùy phiên bản Dockerfile frontend, một số flag như `--checksum`, `--link`, `--chmod` chỉ có khi backend hỗ trợ.

Để quan sát log build chi tiết trong môi trường phù hợp:

~~~bash
docker build --progress=plain -t copy-add-lab:1.0 ./copy-add-lab
~~~

Không kết luận “nó dùng cache” hay “nó tải lại file” chỉ từ một lần build không có log; hãy theo dõi output BuildKit và thay đổi một loại input tại một thời điểm.

## 14. Các lỗi thường gặp và cách xử lý

| Lỗi/triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `COPY failed`, `not found`, `failed to calculate checksum` | Source không nằm trong context, sai tên hoặc bị `.dockerignore` loại trừ. | Kiểm tra context cuối lệnh `docker build`, đường dẫn tương đối và ignore patterns. |
| Copy từ `../config` không lấy file bên ngoài | Builder không cho phép đọc tùy ý ra ngoài context. | Thiết kế lại context, named context hoặc stage phù hợp; không cố né giới hạn đường dẫn. |
| `COPY foo.txt /app/foo` làm tên file khác mong đợi | Đích không có dấu `/` cuối, được hiểu như file đích. | Phân biệt `/app/foo` và `/app/foo/`. |
| Nhiều source nhưng đích không kết thúc bằng dấu `/` | Build yêu cầu đích là thư mục khi có nhiều source. | Viết `COPY a b /dest/`. |
| `ADD archive.zip /data/` không giải nén | `ADD` tự giải nén các dạng tar cục bộ phù hợp, không tự giải nén zip thông thường. | Dùng công cụ unzip có kiểm tra đầu vào hoặc chuẩn bị tar. |
| `ADD https://.../file.tar.gz /data/` chỉ tải file | Tar lấy từ HTTP(S) không tự được giải nén như tar cục bộ. | Thêm bước giải nén sau khi xác minh checksum/nội dung. |
| File ở image có UID/GID không phù hợp | Ownership mặc định hoặc user runtime khác mong đợi. | Dùng `--chown`, chỉnh quyền đúng mục đích và kiểm tra `USER`. |
| `Permission denied` khi chạy script vừa COPY | Không có execute bit, shebang sai, hoặc file format/architecture không đúng. | Dùng `--chmod=0755` khi phù hợp; kiểm tra nội dung và runtime. |
| `COPY --from=builder` báo không thấy file | Stage không tạo artifact ở đường dẫn được dùng, hoặc đặt sai stage name. | Xác minh thứ tự stage, đường dẫn tuyệt đối và lệnh tạo artifact. |
| Rebuild lại dependency khi chỉ sửa code | `COPY . .` quá sớm hoặc context chứa file thay đổi thường xuyên. | Tách COPY manifest và source, tối ưu `.dockerignore`. |
| Image lớn dù đã `RUN rm` | File tồn tại ở layer trước và chỉ bị che ở lớp sau. | Không đưa file tạm/secret vào layer ngay từ đầu; dùng multi-stage và xử lý trong cùng bước. |
| ADD remote cho ra nội dung khác hôm trước | URL, Git branch/tag thay đổi hoặc build phụ thuộc remote. | Pin commit/digest/checksum và lưu provenance theo quy trình. |
| `ADD --checksum`/`COPY --link` báo unknown flag | Dockerfile frontend hoặc builder quá cũ/không hỗ trợ. | Kiểm tra phiên bản Docker/BuildKit và syntax directive; dùng phương án tương thích khi cần. |
| Chạy Compose nhưng build không thấy source | `build.context` không trỏ đúng thư mục dữ liệu. | Xem `docker compose config` và đường dẫn trong project. |

### Quy trình chẩn đoán ngắn

1. **Xác định Docker Engine và builder đích**: đúng context, đúng máy, đúng build backend.
2. **Xác định build context**: thư mục/URL nào được chỉ định, `.dockerignore` lọc gì.
3. **Đọc instruction lỗi**: `COPY`, `ADD` hay `RUN`; nguồn cục bộ, URL hay Git.
4. **Kiểm tra source thực tế**: có tồn tại trong context/stage, đúng tên và permission không.
5. **Kiểm tra đích/loại dữ liệu**: file, thư mục, local tar, remote tar hay repository Git.
6. **Sửa một thay đổi có chủ đích**, build lại với `--progress=plain` và quan sát cache/log.

Không sửa vấn đề thiếu file bằng cách `COPY . /` hoặc mở rộng context tới cả home directory: cách này có thể kéo nhiều dữ liệu nhạy cảm vào quá trình build mà vẫn không giải quyết đúng nguyên nhân.

## 15. Bảo mật và tính tái lập khi đưa file vào image

Một Dockerfile được thiết kế tốt phải giải thích được **nguồn dữ liệu**, **phiên bản**, **đường dẫn**, **quyền** và **cơ chế kiểm tra**:

| Rủi ro | Biện pháp ưu tiên |
| --- | --- |
| File bí mật bị copy vào layer | Không đặt secret trong context/image; dùng BuildKit secrets/SSH mount, review `.dockerignore` và nội dung artifact. |
| URL/Git branch thay đổi | Pin phiên bản/commit/checksum phù hợp và lưu bằng chứng nguồn. |
| Builder tải nguồn không tin cậy | Dùng nguồn đã phê duyệt, HTTPS với xác minh CA, checksum/chữ ký khi có, scan artifact. |
| Script/nhị phân có quyền quá rộng | Dùng `--chown`, `--chmod` theo nhu cầu và chạy container bằng non-root. |
| Base image hoặc artifact không tương thích | Pin base image/platform, kiểm tra runtime dependencies, test trên kiến trúc đích. |
| Image chứa file thừa, nặng | Dùng multi-stage, `.dockerignore`, chọn artifact tối thiểu, xem image history và size. |
| Build không tái lập | Quản lý Dockerfile frontend, lockfile, nguồn remote, timestamp/metadata và pipeline build. |

Một số nguyên tắc bảo mật cần ghi nhớ:

- **`COPY` không tự an toàn tuyệt đối**, nếu dùng để đưa secret, file host không phù hợp hoặc toàn bộ thư mục không được kiểm soát vào image.
- **`ADD` không tự nguy hiểm trong mọi trường hợp**; đặc biệt với local tar đã được kiểm tra, nó có thể cho quy trình rõ ràng và ít bước.
- **Checksum không thay thế chữ ký và đánh giá nguồn gốc**: checksum xác nhận byte tương ứng với giá trị đã tin cậy, không chứng minh publisher.
- **Image bất biến theo layer không có nghĩa file đã xóa không thể bị phục hồi**. Đừng đưa secret vào layer ngay từ đầu.
- **Quyền filesystem lúc build không phải toàn bộ quyền runtime**: khi chạy container, còn có `--user`, read-only mount, volume, capabilities, seccomp và namespace.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `COPY file.zip /data/` không giải nén, còn `ADD file.tar.gz /data/` có thể giải nén?

*Gợi ý:* `COPY` chỉ copy file; `ADD` có cơ chế nhận diện **tar archive cục bộ**. `.zip` không thuộc nhóm tự giải nén đó.

**Câu 2.** Bạn chạy `docker build -f docker/Dockerfile .`. Dockerfile có `COPY config.json /app/config.json`. `config.json` được tìm ở thư mục `docker/` hay ở context `.`?

*Gợi ý:* Source được tìm trong build context `.`, không mặc nhiên tương đối theo vị trí Dockerfile.

**Câu 3.** `ADD https://example.org/releases/data.tar.gz /opt/data/` có bảo đảm sinh ra các file bên trong tar ở `/opt/data/` không?

*Gợi ý:* Không. Tar từ URL được tải như file, khác tar cục bộ mà ADD tự giải nén.

**Câu 4.** Một image có chứa secret ở layer thứ nhất, layer thứ hai xóa secret. Vì sao không thể xem image đã an toàn?

*Gợi ý:* Byte của layer trước có thể vẫn tồn tại và bị truy xuất qua image/layer; phải ngăn secret vào image ngay từ đầu.

**Câu 5.** Tại sao dùng `COPY --from=builder /out/app /usr/local/bin/app` có thể giảm kích thước image cuối?

*Gợi ý:* Chỉ chuyển artifact cần thiết, không phải mang toàn bộ compiler, source và dependency dùng cho build vào runtime stage.

**Câu 6.** File đã có trong context nhưng `COPY` vẫn báo không thấy. Bạn kiểm tra gì?

*Gợi ý:* `.dockerignore`, build context thực tế, chữ hoa/thường, đường dẫn theo context và tên file.

**Câu 7.** Trong một Dockerfile, nên chọn `ADD` hay `COPY` để đưa `src/server.js` từ context vào image, nếu không cần xử lý đặc biệt?

*Gợi ý:* `COPY` là lựa chọn rõ ràng hơn vì chỉ cần sao chép file.

**Câu 8.** Dockerfile dùng `ADD --checksum=sha256:...` với một file HTTP(S). Điều đó đảm bảo artifact không có CVE hoặc mã độc không?

*Gợi ý:* Không. Checksum kiểm tra tính toàn vẹn so với hash đã chọn; cần thêm kiểm tra nguồn, chữ ký và quét bảo mật.

## 17. Tổng kết

**`COPY` là lựa chọn mặc định để đưa file/thư mục từ build context hoặc từ stage khác vào image.** **`ADD` mở rộng khả năng với tar cục bộ, URL HTTP(S) và Git source**, nhưng những tính năng đó cần được chọn có chủ đích. Source chịu giới hạn của build context, đích thuộc filesystem image, và quyền file cùng cache đều ảnh hưởng đến kết quả cuối cùng.

Khi xây dựng Dockerfile cho hệ thống thực tế, hãy áp dụng chuỗi suy nghĩ: **file đến từ đâu → có được builder truy cập không → cần copy hay giải nén/tải từ xa → cần UID/GID và mode nào → ảnh hưởng layer/cache ra sao → có rò rỉ dữ liệu hoặc mất tính tái lập không**. Kết hợp `COPY --from`, `.dockerignore`, BuildKit và kiểm chứng image sau build sẽ giúp ứng dụng được đóng gói gọn, dễ chẩn đoán và an toàn hơn khi triển khai bằng Docker Engine hoặc Compose.

## Tài liệu tham khảo chính thức

- [Docker Docs — Dockerfile reference: COPY](https://docs.docker.com/reference/dockerfile/#copy): nguồn, đích và cờ của COPY.
- [Docker Docs — Dockerfile reference: ADD](https://docs.docker.com/reference/dockerfile/#add): local tar, URL, Git repository và checksum.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): phạm vi file builder được phép thấy và `.dockerignore`.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): `COPY --from` và chia tách build/runtime.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): thứ tự COPY, cache và cách giảm rebuild không cần thiết.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mount và SSH mount trong BuildKit.
- [Docker Docs — Docker Compose build specification](https://docs.docker.com/reference/compose-file/build/): cách khai báo `build.context` và Dockerfile.
