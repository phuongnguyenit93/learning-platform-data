# Phân biệt COPY, ADD và rủi ro lấy nội dung từ xa

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Dockerfile an toàn.  
> **Trọng tâm:** Chọn đúng `COPY` hoặc `ADD`; xác định nguồn dữ liệu được đưa vào build; quản lý tar archive, URL, Git repository, checksum, build context và quyền filesystem; ngăn rủi ro supply chain khi lấy nội dung từ xa.

## 1. Tình huống mở đầu: một dòng Dockerfile làm thay đổi ranh giới tin cậy

Một nhóm xây image cho `invoice-api`. Trong Dockerfile, có dòng:

```dockerfile
ADD https://downloads.vendor.example.com/client-latest.tar.gz /opt/client.tar.gz
```

Ứng dụng chỉ cần một client binary từ nhà cung cấp. Người review nhìn thấy URL sử dụng HTTPS và cho rằng an toàn. Nhưng hãy thử trả lời:

- File tải về **chính xác là phiên bản nào**?
- Ai có thể thay đổi nội dung được trả về từ URL đó?
- Build lần sau có chắc dùng đúng bytes như build lần trước không?
- Có checksum được xác minh độc lập với server cung cấp file không?
- File có tự giải nén không và nếu giải nén, nội dung ghi vào đâu?
- Có nguồn gốc, giấy phép, lỗ hổng và SBOM tương ứng với client binary không?
- Nếu nhà cung cấp bị xâm nhập, artifact mới có thể ảnh hưởng image runtime thế nào?
- Nếu build dùng cache, nội dung URL thay đổi có được tải lại ngay không?

Vấn đề không nằm ở việc `ADD` luôn sai hoặc HTTPS luôn yếu. Vấn đề là **một Dockerfile instruction có thể vượt qua ranh giới nguồn code đã review để lấy bytes từ hệ thống bên ngoài**. Bài học hướng tới cách biến hành động đó thành quy trình có phiên bản, kiểm chứng integrity và khả năng truy vết.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt ngữ nghĩa `COPY` và `ADD` với file, thư mục, tar archive, URL và Git.
2. Giải thích build context, local source, named context, multi-stage `COPY --from` và nguồn ảnh hưởng tới image.
3. Chọn `COPY` làm mặc định cho dữ liệu local khi không cần chức năng đặc thù của `ADD`.
4. Phân biệt auto-extract của **local tar archive** với tar tải bằng **remote URL**.
5. Phân tích các rủi ro mutable remote content, checksum không được pin, Git branch/tag trôi, redirect và build cache.
6. Sử dụng `ADD --checksum`, Git commit pinning và quy trình fetch/verify trong CI khi phù hợp.
7. Ngăn secret hoặc file nhạy cảm lọt qua build context và Docker layers.
8. Áp dụng `COPY --from`, `--chown` và `--chmod` trong Dockerfile multi-stage.
9. Thiết kế kiểm thử bảo mật, SBOM, quét lỗ hổng, provenance và registry policy cho nguồn được thêm vào.
10. Đọc một Dockerfile và báo cáo rõ ràng nguồn nào đáng tin, nguồn nào chưa kiểm chứng.

## 2. Bức tranh tổng quan: Dockerfile không tự biến nguồn thành đáng tin

Một image được tạo từ các nguồn khác nhau:

```mermaid
flowchart TB
    SRC["Source repository đã review"]
    CTX["Build context / .dockerignore"]
    BUILD["Dockerfile + builder"]
    BASE["Base image theo tag/digest"]
    REM["Remote URL / Git / package repository"]
    STAGE["Other build stages / external images"]
    ART["Final image layers"]
    SBOM["SBOM, scan, provenance"]
    REG["Registry và Kubernetes"]
    SRC --> CTX --> BUILD
    BASE --> BUILD
    REM -->|"ADD hoặc bước download"| BUILD
    STAGE -->|"COPY --from"| BUILD
    BUILD --> ART --> SBOM --> REG
```

Mỗi mũi tên là một **đường đưa nội dung vào artifact**. Một image được scan sau build vẫn cần nguồn base, dependency và binary được kiểm soát; ngược lại, chỉ kiểm tra Dockerfile mà không xem image digest cuối cũng chưa đủ.

### 2.1. Năm câu hỏi cốt lõi khi review một lệnh copy/add

1. **Nguồn:** dữ liệu đến từ đâu — local context, stage, image, URL hay Git?
2. **Danh tính artifact:** có digest/commit/checksum cụ thể hay dùng tag/URL có thể đổi?
3. **Biến đổi:** file được copy nguyên trạng, tự giải nén hay được script thực thi/giải nén?
4. **Đích và quyền:** file được đặt ở path nào, owner/mode ra sao, có thể bị process ghi đè không?
5. **Vòng đời và bằng chứng:** bytes cuối có mặt trong image không, đã scan/SBOM và kiểm thử chưa?

Nếu trả lời được năm câu hỏi cho mỗi nguồn quan trọng, nhóm đã có nền tảng để đánh giá tính tái lập và rủi ro chuỗi cung ứng.

## 3. So sánh `COPY` và `ADD`: giống gì, khác gì?

Cả hai instruction đều có thể đưa nội dung vào filesystem của **build stage hiện tại**, nhưng chúng có khả năng khác nhau.

| Tình huống | `COPY` | `ADD` | Khuyến nghị |
|---|---|---|---|
| File từ local build context | Có | Có | Ưu tiên `COPY` vì thể hiện ý định rõ |
| Thư mục từ local build context | Có | Có | Ưu tiên `COPY` |
| Local tar archive | Copy như file archive thông thường | Theo mặc định nhận diện và giải nén tar hợp lệ | Chọn có chủ đích: cần file nguyên hay nội dung đã giải nén |
| URL HTTP(S) làm nguồn trực tiếp | Không | Có | Chỉ dùng `ADD` khi kiểm chứng nguồn, checksum và build policy |
| Git repository làm nguồn trực tiếp | Không | Có trong builder hỗ trợ | Ưu tiên commit/checkout đã pin và provenance |
| Sao chép từ build stage trước | Có với `COPY --from` | Không phải cơ chế chính của `ADD` | Dùng `COPY --from` |
| Sao chép từ named context/image | Có với `COPY --from` | Không phải cơ chế tương đương | Xác minh nguồn bên ngoài và pin digest |
| Chọn owner/mode Linux | Hỗ trợ `--chown`/`--chmod` | Hỗ trợ tùy phiên bản syntax | Chỉ cấp quyền cần thiết |

### 3.1. Cú pháp cơ bản

```dockerfile
COPY [OPTIONS] <src> ... <dest>
ADD  [OPTIONS] <src> ... <dest>
```

Hai dạng JSON array cũng được hỗ trợ, đặc biệt hữu ích khi path có khoảng trắng:

```dockerfile
COPY ["config file.json", "/app/config.json"]
ADD ["vendor bundle.tar.gz", "/opt/vendor/"]
```

Dấu `/` cuối ở destination có ý nghĩa: với một source file, đích `/app/config.json` chỉ tên file, còn `/app/` là thư mục đặt file dưới tên gốc. Cần xem chính xác `WORKDIR` và cách path tương đối được diễn giải.

### 3.2. Quy tắc chọn mặc định

- **Muốn copy file/thư mục local:** dùng `COPY`.
- **Muốn copy artifact từ builder:** dùng `COPY --from=builder`.
- **Muốn giải nén local tar bằng tính năng Dockerfile:** cân nhắc `ADD`, sau khi kiểm soát tar và nội dung.
- **Muốn tải URL/Git trực tiếp:** `ADD` có tính năng, nhưng cần kiểm chứng nguồn, phiên bản và khả năng tái lập; đôi khi fetch/verify ở CI phù hợp hơn.

Đừng thay `COPY` bằng `ADD` chỉ vì tên “add” nghe bao quát hơn.

## 4. Build context: `COPY` không thể lấy bất kỳ file nào trên máy build

**Build context** là tập file mà builder được cấp quyền xem thông qua tham số context của lệnh build và các context được khai báo.

Ví dụ:

```bash
docker build -t invoice-api:review .
```

Dấu `.` cuối đại diện cho context thư mục hiện tại. Với build từ local context, các source paths thông thường của `COPY`/`ADD` được xác định trong context chứ không phải từ bất kỳ đường dẫn tuyệt đối nào trên host.

### 4.1. Cơ chế này bảo vệ điều gì?

- Giới hạn tập file mà Dockerfile có thể lấy từ một local context theo thiết kế.
- Giúp pipeline xác định nguồn code và build inputs.
- Làm rõ trách nhiệm của `.dockerignore`.

Nhưng build context **không phải sandbox an toàn tuyệt đối**: nếu trong context có secret, một Dockerfile xấu hoặc lệnh `COPY . .` vô tình có thể đưa secret đó vào image. Các nguồn bên ngoài như `ADD URL`, `ADD Git` hoặc `COPY --from` vẫn là ranh giới tin cậy riêng.

### 4.2. Dùng path hẹp thay vì copy tất cả

Ví dụ kém rõ ràng:

```dockerfile
WORKDIR /app
COPY . .
```

Nó có thể copy cả file không phục vụ ứng dụng nếu các file đó thuộc context và không bị loại. Ví dụ tốt hơn:

```dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
COPY src/ ./src/
COPY config/public.json ./config/public.json
```

Các đường dẫn chỉ là minh họa; phải thay theo cấu trúc dự án thực. `COPY` hẹp giúp review nguồn rõ ràng và thường hỗ trợ cache build tốt hơn.

## 5. `.dockerignore`: giảm nội dung lạc vào build context

File `.dockerignore` tại root context được Docker dùng để loại những path khớp pattern ra khỏi context theo quy tắc được hỗ trợ.

Ví dụ mẫu:

```dockerignore
.git
**/node_modules
**/.env
**/.env.*
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/coverage
**/dist
**/tmp
**/*.log
```

Mẫu này có tính minh họa, **không dùng nguyên xi** nếu `dist` là artifact đã build và bạn thực sự cần gửi trong context. Kiểm tra pattern/path và thứ tự exception theo semantics Docker; không suy chúng hoàn toàn giống `.gitignore`.

### 5.1. Các rủi ro cần tránh

- Key và secret trong `.env`, `config/prod.json` hoặc thư mục `.ssh`.
- Git history và metadata không cần nằm trong image.
- Workspace artifacts, logs, test coverage và cache.
- Dependency thư viện từ máy developer không nhất thiết tái lập.
- File chứa thông tin khách hàng bị đưa vào build context.

### 5.2. `.dockerignore` không phải secret manager

Nó giảm khả năng file được gửi vào context, nhưng không ngăn:

- Một người cố ý đổi ignore rules.
- Secret được truyền qua `ARG` hoặc `ENV`.
- Secret đến từ một URL/Git source hoặc build stage khác.
- Tool trong builder ghi secret vào image layers/logs.
- File nhạy cảm bị đặt ở path không có trong patterns.

Để build cần credential, ưu tiên **BuildKit secret mounts** hoặc cơ chế CI secret injection được quản lý. Kiểm tra artifact cuối và build cache theo policy.

### 5.3. Dockerfile-specific ignore

Một số workflow hỗ trợ ignore file dành riêng cho Dockerfile tương ứng. Nếu có nhiều Dockerfile/context, phải kiểm tra **chính xác bộ ignore có hiệu lực cho lệnh build đó**, thay vì chỉ review một file `.dockerignore` bất kỳ.

## 6. `COPY` với local file và thư mục: những điểm dễ hiểu sai

Ví dụ:

```dockerfile
WORKDIR /app
COPY config/app.yaml ./config/app.yaml
COPY public/ ./public/
```

- File `app.yaml` được đặt ở path đích được nêu.
- Nội dung thư mục `public/` được copy vào thư mục đích tương ứng.
- Quyền file/metadata từ source có thể ảnh hưởng file đích theo semantics builder.
- Nếu source không có trong context, build thường thất bại.
- Khi copy nhiều sources, destination phải là thư mục có dấu `/` cuối theo cú pháp hỗ trợ.

### 6.1. Không giả định `COPY ../secret` là cách lấy file ngoài context

Một source nằm ngoài build context không phải nguồn local hợp lệ theo cách người viết có thể tùy tiện chỉ định. Trước khi bàn đến hành vi chuẩn hóa đường dẫn của từng phiên bản builder, nguyên tắc thiết kế là **mọi source local phải được cấp rõ qua context**.

Nếu cần artifact ở repository khác, cân nhắc named contexts hoặc stage phù hợp thay vì mở rộng context tới toàn bộ thư mục chứa secrets trên build agent.

### 6.2. Sao chép đường dẫn tuyệt đối và tương đối

`COPY settings.json /etc/app/settings.json` dùng đích tuyệt đối, trong khi `COPY settings.json settings.json` đặt tương đối theo `WORKDIR` hiện tại. Việc đặt file config vào `/etc` có thể đòi quyền phù hợp ở runtime; cân nhắc tạo thư mục và `--chown`/`--chmod`.

## 7. `ADD` với local tar archive: tự giải nén là khác biệt quan trọng

Khi source là **tar archive local** với định dạng được hỗ trợ, `ADD` mặc định nhận diện nội dung archive và giải nén vào destination.

```dockerfile
# Giả định vendor-data.tar.gz đã ở local build context.
ADD vendor-data.tar.gz /opt/vendor/
```

Ở ví dụ này, kết quả có thể là **các file bên trong tar** nằm dưới `/opt/vendor/`, không chỉ một file `vendor-data.tar.gz`.

Nếu chỉ muốn **giữ nguyên archive**:

```dockerfile
COPY vendor-data.tar.gz /opt/vendor/vendor-data.tar.gz
```

**Khác biệt này quan trọng với bảo mật và chức năng.** Tự giải nén có thể tạo những file/path/permission mà người review không dự kiến.

### 7.1. Archive được nhận diện theo nội dung

Builder nhận diện local tar archive qua định dạng nội dung được hỗ trợ, không chỉ dựa trên đuôi `.tar.gz`. Một file bị đặt tên `.tar.gz` nhưng không hợp lệ có thể không được tự giải nén như bạn tưởng.

### 7.2. Kiểm soát archive trước khi dùng `ADD`

- Lấy archive từ nguồn đã phê duyệt, có checksum/digest.
- Liệt kê entry, path, file type và symlink trước khi đưa vào build.
- Không tin archive do người dùng tùy ý upload làm nguồn build production.
- Hạn đích giải nén vào thư mục riêng.
- Kiểm tra owner/mode và executable bits sau giải nén.
- Không copy toàn bộ cây archive sang final image nếu chỉ cần một binary.
- Scan nội dung sau giải nén, không chỉ scan tên file tar.

### 7.3. Archive path traversal và symlink

Archive độc hại có thể chứa tên entry bất thường, symlinks hoặc metadata khiến quá trình giải nén trở nên nguy hiểm trong một số công cụ/ngữ cảnh. Không dựa vào giả định mọi extractor xử lý giống nhau; kiểm tra archive bằng quy trình sandbox/build tool đã được cập nhật và tránh giải nén nội dung không tin cậy với quyền rộng.

Các biện pháp trên là **đánh giá nguy cơ của input**, không phải tuyên bố một triển khai `ADD` cụ thể luôn có lỗi traversal.

## 8. `ADD` từ HTTP(S) URL: tải file từ xa, không mặc định giải nén tar

Đây là điểm dễ gây hiểu sai nhất:

```dockerfile
ADD https://downloads.vendor.example.com/tool.tar.gz /tmp/tool.tar.gz
```

Với **remote URL**, Dockerfile `ADD` tải file và đặt ở destination. Theo semantics mặc định, tar được tải bằng URL **không tự giải nén** như tar local.

So sánh:

| Source | Câu lệnh | Kết quả mặc định |
|---|---|---|
| Local tar trong context | `ADD tool.tar.gz /opt/tool/` | Có thể giải nén archive hợp lệ |
| Local tar trong context | `COPY tool.tar.gz /opt/tool/tool.tar.gz` | Giữ nguyên file archive |
| Remote HTTPS tar | `ADD https://example.com/tool.tar.gz /opt/tool.tar.gz` | Tải file archive, không giải nén mặc định |
| Remote HTTPS file | `ADD https://example.com/config.txt /app/config.txt` | Tải file và ghi đích |
| Remote Git repo | `ADD https://git.example.com/team/repo.git /src/` | Builder hỗ trợ có thể clone repository |

### 8.1. Tính năng `ADD --unpack` trong builder mới

Một số Dockerfile frontend phiên bản mới hỗ trợ `ADD --unpack=true` để **chủ động** giải nén cả remote tar. Tính năng có yêu cầu phiên bản Dockerfile syntax/frontend (ví dụ frontend phiên bản 1.17 trở lên theo Dockerfile reference tại thời điểm tài liệu được soạn).

```dockerfile
# syntax=docker/dockerfile:1.17
# Ví dụ cấu trúc: URL và digest phải thay bằng artifact đã xác minh.
FROM alpine:3.21
ADD --unpack=true --checksum=sha256:<verified-64-hex> \
    https://downloads.vendor.example.com/tool.tar.gz /opt/tool/
```

Đoạn trên **không chạy nguyên xi** do checksum placeholder. Cần pin frontend được hỗ trợ, kiểm chứng checksum, kiểm tra archive và test hành vi giải nén. Nếu pipeline dùng builder cũ, không giả định flag này luôn khả dụng.

### 8.2. URL destination và tên file

Với file tải từ URL:

- Destination kết thúc bằng `/` thường lấy tên file từ đường dẫn URL.
- Destination không có `/` cuối thường được hiểu là path tên file đích.
- Nên chỉ rõ filename để giảm nhầm khi URL có path phức tạp.

Theo Dockerfile reference, file được tải bằng `ADD` từ remote URL có mode mặc định `0600`. Nếu image chạy non-root, cần thiết lập owner/mode rõ ràng và kiểm tra quyền đọc/thực thi trong final stage, thay vì mặc định nghĩ file đã có quyền như một file được `COPY` từ context. Khi dùng `--chmod`/`--chown`, xác minh builder hỗ trợ các tùy chọn và chỉ cấp quyền tối thiểu.

Không dựng logic bảo mật dựa vào việc thay tên file khi tải; **bytes và nguồn dữ liệu** mới là điều cần xác minh.

## 9. Các rủi ro riêng của remote URL

### 9.1. Mutable URL

`https://vendor.example.com/releases/latest/client.bin` có thể trả nội dung khác nhau theo thời gian. Dù Dockerfile không đổi, build sau có thể nhận binary khác.

Rủi ro:

- **Không tái lập:** không chứng minh artifact hai lần build giống nhau.
- **Compromise upstream:** server hoặc CDN phân phối binary bị thay thế.
- **Rollback khó:** không biết bản cũ đã dùng bytes nào.
- **Scan lệch:** scan một version nhưng deploy version khác.
- **Phụ thuộc mạng và thời điểm:** build có thể thất bại khi upstream outage.

### 9.2. HTTPS cần nhưng chưa đủ

HTTPS giúp bảo vệ kênh truyền tới endpoint được xác thực theo trust store của builder, nhưng **không chứng minh nội dung là bản đã được phê duyệt**. Nếu publisher/CDN bị chiếm hoặc chính publisher thay file, HTTPS vẫn có thể tải bytes mới hợp lệ về mặt TLS.

### 9.3. Redirect và phụ thuộc môi trường mạng

URL có thể redirect qua CDN/mirror. Chính sách build cần hiểu endpoint nào được phép truy cập, SSL/TLS trust, proxy và network egress. Đừng cho builder truy cập Internet không giới hạn chỉ để giải quyết một dependency không rõ nguồn.

### 9.4. “Gắn version vào tên file” chưa phải integrity pin

`tool-v2.4.0.tar.gz` vẫn có thể bị server ghi đè. Version string giúp truy vết, nhưng digest/checksum là cơ chế ràng buộc nội dung; signature/provenance có thể xác thực publisher khi được kiểm tra đúng.

## 10. `ADD --checksum`: xác minh nội dung được tải

Dockerfile hỗ trợ `ADD --checksum` cho các remote sources tương ứng, với semantics khác nhau giữa HTTP và Git.

### 10.1. HTTP(S) source

Với HTTP, Dockerfile reference sử dụng SHA-256 ở dạng:

```dockerfile
# Placeholder: thay đúng digest SHA-256 64 ký tự hex của artifact đã xác minh.
ADD --checksum=sha256:<verified-64-hex> \
    https://downloads.vendor.example.com/client-v2.4.0.tar.gz \
    /tmp/client.tar.gz
```

Nếu bytes tải về không khớp checksum đã pin, build phải thất bại thay vì âm thầm chấp nhận artifact mới. Đây là điểm mạnh quan trọng so với dùng URL không kiểm chứng.

### 10.2. Checksum lấy từ đâu mới đáng tin?

Không đủ nếu bạn **tải file và checksum từ chính cùng một nguồn vừa bị chiếm** rồi xem chúng là hai bằng chứng độc lập.

Ưu tiên:

- Digest đã được phê duyệt trong dependency lockfile hoặc release inventory.
- Checksum được xác thực qua kênh tin cậy hoặc chữ ký nhà phát hành.
- Provenance và publisher identity được kiểm chứng.
- Quy trình cập nhật digest có reviewer/change record.
- So khớp SBOM, scan và artifact được lưu trong kho nội bộ.

**SHA-256 chứng minh bytes khớp giá trị kỳ vọng, không tự chứng minh nguồn đã sạch** nếu giá trị kỳ vọng do đối phương kiểm soát.

### 10.3. Vì sao không nên pin theo URL rồi tự đổi digest khi lỗi?

Nếu build báo checksum mismatch, điều tra sự thay đổi upstream, redirect, artifact hoặc repo. Tự copy checksum mới từ trang download để build xanh có thể vô hiệu hóa toàn bộ mục tiêu pinning.

## 11. `ADD` từ Git repository: source code cũng là remote dependency

Dockerfile `ADD` có thể dùng địa chỉ Git HTTP(S) hoặc SSH khi builder hỗ trợ. Ví dụ khái niệm:

```dockerfile
ADD https://github.com/example/approved-library.git /src/approved-library/
```

Đây là **nguồn remote**, khác với `COPY src/ /src/` lấy từ local context. Người review cần biết:

- Repository thuộc tổ chức/publisher nào?
- Branch, tag hoặc commit cụ thể được chọn là gì?
- Build có phụ thuộc default branch đang thay đổi không?
- Có submodules, scripts hoặc dữ liệu độc hại được đưa vào không?
- Repo có private credentials hoặc lịch sử không nên xuất hiện trong image không?
- Có cần source ở **final runtime image** hay chỉ trong builder?

### 11.1. Đừng dựa vào nhánh trôi

Nếu ADD tham chiếu default branch, build lần sau có thể nhận commit khác dù Dockerfile không đổi. Tham chiếu tag cũng có thể bị thay đổi trên một số hệ thống nếu quy trình release không cấm.

Ưu tiên commit SHA cụ thể và chứng cứ publisher/provenance. Khi dùng `ADD --checksum` với Git, giá trị checksum tương ứng với commit SHA theo Dockerfile reference; dùng **commit SHA đầy đủ** để giảm mơ hồ trong policy thực tế.

### 11.2. Cấu trúc minh họa pin Git

```dockerfile
# Pseudocode: <full-commit-sha> phải thay bằng commit thật đã xác minh.
ADD --checksum=<full-commit-sha> \
    https://github.com/example/approved-library.git#v2.4.0 \
    /src/approved-library/
```

Ví dụ dùng tag để mô tả release và checksum commit để kiểm chứng điểm tham chiếu. Kiểm tra builder version vì các tùy chọn ADD của Git phụ thuộc frontend. Đừng triển khai đoạn placeholder như một Dockerfile chạy ngay.

### 11.3. `.git` có được copy vào image?

Theo BuildKit/Dockerfile reference, khi `ADD` từ remote Git, thư mục `.git` thường **không được giữ** theo mặc định; có option `--keep-git-dir=true` để giữ trong những trường hợp cần thiết.

Không nên giữ toàn bộ Git metadata trong final runtime image chỉ để biết version. Ghi commit/digest theo labels/provenance có kiểm soát thường phù hợp hơn, đồng thời tránh đưa history/remote metadata và thông tin nội bộ vào image.

### 11.4. Khi nào nên checkout ở CI thay vì `ADD Git`?

Khi tổ chức cần:

- Chữ ký commit/tag và review code.
- Kiểm thử license/secret scanning trước build.
- Pin source version trong lockfile.
- Dùng mirror/private repository nội bộ.
- Tách quyền network/credentials khỏi image builder.
- Tạo provenance gắn với source repo và commit.

Trong các trường hợp đó, CI có thể checkout nội dung đã kiểm chứng thành build context hẹp rồi dùng `COPY`. Điều này không tự bảo đảm an toàn; CI checkout và credential cũng phải được bảo vệ.

## 12. `COPY --from`: nguồn có thể là stage, context hoặc image khác

`COPY --from` không giống `COPY` từ local directory thông thường. Nó có thể lấy file từ **build stage**, **named context** hoặc **external image** theo semantics builder.

Ví dụ multi-stage:

```dockerfile
FROM golang:1.26-bookworm AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=builder --chown=65532:65532 /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
```

**Ý nghĩa:** final stage chỉ nhận executable từ builder, không tự nhận toolchain, module cache, source và package manager của builder.

### 12.1. `COPY --from` có thể là một ranh giới tin cậy khác

Nếu nguồn `--from` trỏ tới một external image hoặc named context, phải review nguồn như một dependency khác. Ví dụ:

```dockerfile
# Minh họa cú pháp: image/digest là placeholder, chưa chạy được.
COPY --from=registry.example.com/team/tool@sha256:<verified-digest> \
     /usr/local/bin/tool /usr/local/bin/tool
```

Một binary từ image ngoài vẫn cần scan, kiểm tra publisher, provenance và tương thích. `COPY --from` không làm bytes trở nên đáng tin hơn vì chúng “đã đi qua một stage”.

### 12.2. Không dùng `COPY --from=builder / /`

Copy toàn bộ filesystem builder vào final có thể mang:

- Compiler và package managers.
- Build caches và module registry metadata.
- Source code/test fixtures.
- Credentials hoặc file tạo ra khi build.
- Những binary không phục vụ runtime.

Chỉ copy **đúng artifact** và data files bắt buộc.

## 13. `COPY --chown` và `--chmod`: giảm quyền file ngay ở build

Với Linux images, một số tùy chọn Dockerfile giúp đặt owner và mode cho file đích:

```dockerfile
COPY --chown=10001:10001 --chmod=0555 \
     build/server /usr/local/bin/server
COPY --chown=10001:10001 --chmod=0444 \
     config/public.json /etc/app/public.json
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

Đây là đoạn minh họa; phải tồn tại file `build/server`, `config/public.json` và đường đích phù hợp.

### 13.1. Vì sao thích dùng numeric IDs?

Khi image tối giản không có user/group database đầy đủ, `--chown=10001:10001` không cần giải tên `appuser` thành UID/GID tại build stage. Tuy nhiên, ứng dụng cần lookup user name/home directory có thể vẫn đòi record phù hợp ở runtime.

### 13.2. Owner/mode không thay thế runtime restrictions

File mode `0444` không đồng nghĩa mọi nơi đều chỉ đọc nếu process có quyền đặc biệt hoặc filesystem/mount khác. Dockerfile `USER` có thể bị runtime override tùy cấu hình; Kubernetes `runAsUser`, `capabilities`, seccomp và rootfs read-only cần được kiểm chứng riêng.

### 13.3. Tại sao không `chmod 777` cho “chắc ăn”?

Nới quyền ghi toàn file/directory có thể cho process ngoài dự kiến sửa code/config hoặc dữ liệu. Thay vào đó xác định đường cần ghi (ví dụ `/tmp` hoặc volume riêng), set owner/group và mode hẹp, rồi test với UID thực.

## 14. Build cache: lý do khác khiến URL trôi nguy hiểm

Build cache tăng tốc nhưng tạo bẫy khi remote input không được pin. Một pipeline có thể tái sử dụng kết quả từ lần build trước tùy cache key, frontend và hành vi của source. Không được giả định `ADD https://.../latest` **luôn tải lại** file khi upstream thay đổi.

Đối với một remote URL không được xác định nội dung:

- Build với cache có thể giữ artifact cũ.
- Build không cache có thể kéo artifact mới không mong muốn.
- Hai builder hoặc hai thời điểm có thể cho kết quả khác.
- Debug một sự cố sẽ khó nếu không có manifest nguồn và checksum.

### 14.1. Cách thiết kế đúng

- Pin remote artifact bằng checksum/digest hoặc commit.
- Ghi chính xác artifact đã chọn trong release metadata.
- Có cơ chế chủ động cập nhật khi nhà phát hành ra phiên bản mới.
- Scan/test artifact **sau build**, gắn với image digest.
- Khi cần điều tra cache, so sánh builder config, cache provenance và effective inputs.

`--no-cache` không phải thay thế checksum: nó có thể khiến bạn tải bytes mới mà không kiểm chứng.

### 14.2. Build reproducibility có giới hạn

Ngay cả khi source pin đầy đủ, timestamps, compiler, build flags, package repository và môi trường build có thể ảnh hưởng output. Nên đặt mục tiêu có **inputs xác định, provenance và kiểm chứng artifact**; byte-for-byte reproducibility là mục tiêu bổ sung khi pipeline hỗ trợ.

## 15. `ADD` so với `RUN curl/wget`: cái nào an toàn hơn?

Một quan niệm phổ biến là “không dùng `ADD`, thay bằng `RUN curl` là an toàn”. Điều này **không đúng một cách tự động**.

| Tiêu chí | `ADD URL` | `RUN curl/wget` |
|---|---|---|
| Network fetch | Builder xử lý source | Lệnh trong build stage |
| Xác minh checksum | Có `--checksum` cho HTTP/Git theo syntax hỗ trợ | Phải triển khai `sha256sum`/signature verification riêng |
| Authentication | Phụ thuộc builder và cơ chế build secrets hỗ trợ | Có thể dùng secrets mount, tránh token trong command/history |
| Redirect/TLS behavior | Phụ thuộc builder | Phụ thuộc curl/wget/config |
| Cache semantics | Theo builder và source | Theo `RUN`/build cache, không tự biết nội dung remote |
| Tooling trong stage | Không cần thêm curl để fetch đơn giản | Cần curl/wget và shell trong stage |
| Linh hoạt xử lý | Tính năng ADD được hỗ trợ | Có thể kết hợp verify, giải nén, parse, biến đổi |
| Rủi ro chính | URL mutable hoặc checksum không tin cậy | Tải và dùng remote content không xác minh |

### 15.1. Ví dụ `RUN` có checksum trong build stage

```dockerfile
# Chỉ là cấu trúc, không chạy nguyên xi: thay digest/URL trước.
FROM debian:bookworm-slim AS fetch
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Giả sử EXPECTED_SHA256 được cấp từ input đã review.
ARG EXPECTED_SHA256
RUN set -eu; \
    curl -fL --proto '=https' \
      https://downloads.vendor.example.com/client-v2.4.0.tar.gz \
      -o /tmp/client.tar.gz; \
    echo "$EXPECTED_SHA256  /tmp/client.tar.gz" | sha256sum -c -
```

**Quan trọng:** `ARG` ở ví dụ chỉ dành cho **checksum công khai**, không dành cho token/password. Ghi checksum cố định qua source/lockfile đã review tốt hơn việc cho caller tự đưa bất kỳ hash nào mà không có phê duyệt.

Nếu phải lấy private package, dùng BuildKit secret/SSH mounts hoặc cơ chế CI có hạn quyền và kiểm soát logs. Không đặt token trong URL như `https://token@host/...` vì nó có thể lộ trong history, logs hoặc telemetry.

### 15.2. Lúc nào chọn `ADD`?

Một URL tĩnh có checksum được phê duyệt là trường hợp `ADD --checksum` có thể đơn giản, dễ đọc và dễ audit. Một workflow cần verify chữ ký, lọc entry, unpack có kiểm soát hoặc authenticating private registry phức tạp có thể cần bước fetch/verify ở CI hoặc build stage riêng.

Điểm quyết định là **khả năng kiểm chứng nguồn**, không phải tên instruction.

## 16. Git và URL: phòng chống trôi phiên bản

Đối với remote input, cần phân biệt:

- **Human version:** `v2.4.0`, dễ đọc nhưng có thể không gắn chặt với bytes.
- **Git commit SHA:** định danh commit cụ thể trong repository.
- **Archive checksum:** gắn bytes với SHA-256 cụ thể.
- **Image digest:** định danh image artifact cụ thể.
- **Signature/provenance:** chứng cứ publisher, nguồn hoặc quy trình build theo công cụ/chính sách hỗ trợ.

### 16.1. Ví dụ ma trận kiểm soát

| Nguồn | Cấu hình yếu | Cấu hình có kiểm chứng |
|---|---|---|
| HTTP binary | `/latest/tool.bin` | Version cố định + SHA-256 được phê duyệt |
| HTTP tar | URL tag đổi được, không scan archive | Digest + kiểm tra archive + scan sau unpack |
| Git repo | Default branch hoặc tag không pin | Full commit SHA + signed release/commit khi chính sách yêu cầu |
| External image | `tool:latest` | Image digest + registry/provenance |
| Build context | `COPY . .` toàn repo | Context hẹp + `.dockerignore` + copy allowlist |
| Dependency install | Không lockfile, tải khi startup | Lockfile/verified packages + build có kiểm soát |

### 16.2. Không tự coi ký artifact là đủ

Chữ ký kiểm chứng danh tính publisher theo trust policy, còn vulnerability scan và kiểm tra chức năng xử lý các khía cạnh khác. Một artifact được ký hợp lệ vẫn có thể chứa bug, lỗ hổng hoặc dependency không mong muốn.

## 17. Quy trình đề xuất: fetch và verify ngoài final image

Với vendor binary nhạy cảm, quy trình rõ ràng có thể là:

1. CI đọc một dependency manifest có version, URL, expected checksum hoặc commit và owner.
2. CI tải artifact từ network egress được kiểm soát.
3. Xác minh SHA-256/signature/provenance theo policy.
4. Kiểm tra license, nội dung archive, executable, CVE và malware policy khi có.
5. Chuyển artifact đã kiểm chứng vào một build context riêng.
6. Dockerfile dùng `COPY` để đưa file đã kiểm chứng vào builder stage.
7. Final stage dùng `COPY --from` lấy đúng binary cần chạy.
8. Tạo SBOM/scan/test image final; ký, đẩy registry và deploy theo digest.

```mermaid
flowchart LR
    MAN["Dependency manifest đã review"]
    FETCH["CI fetch với egress kiểm soát"]
    VERIFY["Checksum/signature + archive scan"]
    CONTEXT["Verified build context"]
    COPY["COPY vào builder"]
    FINAL["COPY --from → runtime"]
    QA["SBOM, CVE, test"]
    REG["Registry → Kubernetes digest"]
    MAN --> FETCH --> VERIFY --> CONTEXT --> COPY --> FINAL --> QA --> REG
```

Đây là **một phương án ưu tiên** cho dependency quan trọng, không phải bắt buộc mọi project đều phải tải ngoài Dockerfile. `ADD --checksum` cũng có thể đáp ứng mục tiêu nếu kiểm soát nguồn/phiên bản và hệ thống ghi provenance đầy đủ.

### 17.1. Vì sao tạo kho nội bộ có thể hữu ích?

Một artifact registry/mirror được kiểm soát giúp:

- Lưu bản đã phê duyệt ngay cả khi upstream outage.
- Giảm quyền Internet của builder.
- Có policy và audit cho việc thay artifact.
- Gắn SBOM/scan/signature theo version.
- Tái hiện build cũ bằng bytes đã lưu.

Kho nội bộ vẫn cần phân quyền, bất biến artifact theo policy và quy trình cập nhật; nếu mirror bị thay thế, rủi ro supply chain vẫn tồn tại.

## 18. Điều cần biết về tar, giải nén và thực thi file mới

Rủi ro không dừng ở tải đúng bytes. Một archive hoặc binary đáng tin tại nguồn có thể vẫn chứa:

- Executable mà ứng dụng không cần.
- File permissions quá rộng, có setuid bit hoặc không phù hợp UID runtime.
- Symlink và đường dẫn khó review.
- Tài nguyên thừa được copy vào final stage.
- File runtime khởi tạo script/command không mong muốn.
- Dependency có CVE hoặc license không phù hợp.

### 18.1. Kiểm tra file trước khi copy vào runtime

Trong builder/staging được phép, sau khi đã xác minh archive:

```bash
# Chỉ đọc metadata của archive đáng tin trong môi trường thử nghiệm.
tar -tf vendor-bundle.tar.gz

# Sau khi artifact được unpack có kiểm soát:
find /opt/vendor -maxdepth 3 -type f -print
```

Không thực thi binary từ URL chỉ để “xem có chạy không” trước khi xác minh publisher và integrity. Khi cần test hành vi, chạy trong sandbox/CI stage với hạn quyền và network scope phù hợp.

### 18.2. File mode và thực thi

Với artifact executable, mode cần cho phép chạy nhưng không nên cho process ứng dụng quyền sửa code trong runtime. Có thể thiết lập bằng `COPY --chmod` hoặc bước build được review. Cần kiểm tra file owner và capabilities nếu upstream đóng gói binary có metadata nhạy cảm.

### 18.3. Không dùng quyền root container làm cách sửa lỗi copy

Nếu process không đọc được file vừa copy, đánh giá owner/group, permissions và `USER`. Đừng bật `privileged` hoặc dùng root host/hostPath để vượt một lỗi permission có thể sửa trong Dockerfile.

## 19. Secrets: `COPY` và `ADD` đều có thể làm lộ thông tin

Ví dụ nguy hiểm:

```dockerfile
COPY .env /app/.env
COPY secrets/private-key.pem /app/private-key.pem
```

Nếu file có trong context và được copy, nó trở thành dữ liệu trong image layer, có thể bị người có quyền pull/đọc image truy cập. **Xóa ở layer sau không bảo đảm secret đã biến mất khỏi layer cũ**.

### 19.1. Những nguồn lộ bí mật khác

- `COPY . .` mang theo local configuration.
- Source Git không được kiểm tra có chứa token.
- Dockerfile `ARG TOKEN`/`ENV TOKEN` ghi secret vào metadata/layer/history.
- `RUN curl https://user:pass@...` lộ URL trong logs/history.
- Build tool in credential vào stdout/stderr.
- Remote archive chứa file secret ngoài ý muốn.
- Build cache hoặc intermediate image được chia sẻ sai phạm vi.

### 19.2. Sử dụng build secret khi thật sự cần

BuildKit hỗ trợ cơ chế secret mount tại build step. Ví dụ cấu trúc:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder
RUN --mount=type=secret,id=repo_token \
    /usr/local/bin/fetch-private-artifact
```

Đây là snippet minh họa, `fetch-private-artifact` không có sẵn và cần được hiện thực/đánh giá. Secret mount không tự ngăn chương trình ghi lại secret vào image output hoặc log; pipeline vẫn phải kiểm tra behavior và đảm bảo token có phạm vi/thời hạn tối thiểu.

### 19.3. Khi phát hiện đã lộ secret

- Đánh giá ai có thể truy cập registry/artifact/cache.
- Thu hồi hoặc rotate credential.
- Xóa quyền truy cập không cần và xác định phạm vi lộ.
- Rebuild image sạch từ input đã review, thay digest.
- Kiểm tra scan/history và cache retention theo chính sách.
- Ghi incident và khắc phục cơ chế injection.

**Không chỉ xóa file trong một layer mới rồi kết luận sự cố đã xử lý.**

## 20. Sao chép nguồn từ image ngoài: chú ý quyền tin cậy `--from`

Một mẫu thường thấy là lấy một executable từ external image:

```dockerfile
# Pseudocode minh họa, image digest phải thay bằng giá trị thật.
COPY --from=registry.example.com/tools/helper@sha256:<verified-digest> \
     /bin/helper /usr/local/bin/helper
```

Người review cần hỏi:

- Image đó thuộc publisher/registry nào?
- Digest đã được xác minh/cho phép chưa?
- Binary được copy là version nào, có SBOM/provenance không?
- Có cùng CPU architecture, libc và runtime dependencies với final base không?
- Có license và security patch policy không?
- File được đặt ở path/mode/owner nào?
- Binary có thực sự cần trong runtime không?

**Multi-stage là công cụ tách thành phần, không là cơ chế chứng thực nguồn.** Cả external image và stage nội bộ vẫn cần kiểm chứng tương ứng.

## 21. Quy trình chọn `COPY` hay `ADD`

```mermaid
flowchart TD
    S["Cần đưa nội dung vào image"]
    T{"Nguồn thuộc đâu?"}
    L["Local build context"]
    B["Build stage / named context / image"]
    R["URL/Git remote"]
    A{"Có cần unpack local tar mặc định?"}
    C["COPY với nguồn hẹp"]
    U["ADD local tar sau khi kiểm tra archive"]
    F{"Có checksum/commit và trust policy?"}
    V["ADD --checksum, pin source và kiểm chứng"]
    Q["Fetch/verify qua CI rồi COPY"]
    E["Scan + SBOM + test final digest"]
    S --> T
    T -->|"Local"| L --> A
    T -->|"Stage/image"| B --> C
    T -->|"Remote"| R --> F
    A -->|"Không"| C
    A -->|"Có"| U
    F -->|"Có, phù hợp builder"| V
    F -->|"Chưa hoặc cần kiểm soát sâu"| Q
    C --> E
    U --> E
    V --> E
    Q --> E
```

### 21.1. Kết luận ngắn theo use case

| Bạn cần... | Chọn trước |
|---|---|
| Đưa source/code local vào builder | `COPY` paths cụ thể |
| Đưa binary từ builder vào final | `COPY --from=builder` |
| Copy file tar intact | `COPY archive.tar.gz /path/archive.tar.gz` |
| Unpack local tar có kiểm soát | `ADD local.tar.gz /dir/` hoặc bước unpack đã review |
| Lấy một artifact HTTPS immutable + checksum | `ADD --checksum` nếu builder và policy phù hợp |
| Fetch private/complex artifact với signature checks | CI fetch/verify hoặc build stage có secret mount |
| Lấy Git source đã review | Checkout/pin commit trong CI hoặc `ADD Git` có commit/checksum |
| Chuyển tool từ external image | `COPY --from` với image digest/provenance đã duyệt |

## 22. Thực hành A — So sánh `COPY` với `ADD` trên local tar

> **Môi trường:** lab/staging được phép build. Không dùng dữ liệu thật nhạy cảm. Bài mô tả cấu trúc Dockerfile; tạo archive kiểm thử chứa file vô hại bằng quy trình lab riêng.

Giả sử context có `assets-bundle.tar.gz` chứa `hello.txt`.

Dockerfile A:

```dockerfile
FROM alpine:3.21
COPY assets-bundle.tar.gz /tmp/assets-bundle.tar.gz
```

Dockerfile B:

```dockerfile
FROM alpine:3.21
ADD assets-bundle.tar.gz /opt/assets/
```

**Câu hỏi:**

1. Image A có file archive hay nội dung đã giải nén?
2. Image B có thể tạo file `/opt/assets/hello.txt` không?
3. Thay tên file archive có quyết định chắc chắn hành vi unpack không?
4. Nếu archive chưa được xác minh nguồn, cách nào an toàn hơn?

**Đáp án định hướng:**

1. A copy nguyên file archive.
2. B có thể giải nén local tar hợp lệ và tạo nội dung tương ứng.
3. Không; builder nhận diện local tar theo content format được hỗ trợ.
4. Phải xác minh nguồn, archive entries, checksum và quyền file trước; `COPY` giúp tránh auto-unpack nhưng **không tự biến archive độc hại thành an toàn**.

## 23. Thực hành B — Phát hiện và sửa URL mutable

Đọc đoạn Dockerfile:

```dockerfile
FROM alpine:3.21
ADD https://downloads.vendor.example.com/releases/latest/client.bin \
    /usr/local/bin/client
```

### 23.1. Vấn đề

- `latest` không xác định bytes.
- Không có checksum.
- Không có thông tin publisher/provenance.
- Không biết binary có cần và có quyền thực thi phù hợp hay không.
- Không có test/scan artifact cuối.
- Build cache có thể khiến kết quả không nhất quán theo môi trường.

### 23.2. Phiên bản được kiểm soát hơn

```dockerfile
# Placeholder: SHA-256 phải lấy từ release evidence đã được duyệt.
FROM alpine:3.21
ADD --checksum=sha256:<approved-64-hex> \
    https://downloads.vendor.example.com/releases/v2.4.0/client.bin \
    /usr/local/bin/client
RUN chmod 0555 /usr/local/bin/client
```

Cần kiểm tra digest, publisher, binary format, architecture, license, CVE và base version. Nếu final stage không cần shell/package manager, có thể fetch/verify ở builder rồi chỉ copy binary sang base runtime tối thiểu.

### 23.3. Khi checksum mismatch

Không tự cập nhật checksum để build PASS. Ghi nhận bytes/hash mới ở môi trường phân tích, đối chiếu thông báo release và chữ ký, xác minh đúng URL/redirect, mở change review nếu upstream thay artifact.

## 24. Thực hành C — Git source và commit pin

Một Dockerfile lấy source không xác định version:

```dockerfile
ADD https://github.com/example/approved-library.git /src/library/
```

**Nhận diện:**

- Repo có thể thay default branch.
- Không có commit đã review.
- Build lại có thể dùng source khác.
- Chưa rõ liệu source cần ở builder hay final stage.

Phiên bản khái niệm:

```dockerfile
# Chưa chạy nguyên xi: thay full-commit-sha bằng commit được kiểm chứng.
ADD --checksum=<full-commit-sha> \
    https://github.com/example/approved-library.git#v2.4.0 \
    /src/library/
```

**Yêu cầu nghiệm thu:**

- Pin full commit SHA hoặc phương pháp tương đương, phù hợp builder.
- Xác minh publisher/signature theo policy.
- Kiểm tra code/dependencies/secret scanning.
- Build trong builder stage, không giữ Git repo/history trong runtime nếu không cần.
- Tạo provenance và SBOM cho artifact cuối.

Nếu tổ chức đã checkout source trong CI theo commit đã ký, `COPY` từ context được kiểm soát có thể còn rõ ràng hơn.

## 25. Thực hành D — Xây image multi-stage có `COPY` hẹp

Giả sử dự án Go có `go.mod`, `go.sum`, `cmd/api` và `internal`.

```dockerfile
# Mẫu học tập, pin digest và kiểm tra version trước khi dùng production.
FROM golang:1.26-bookworm AS build
WORKDIR /src

# Dependency inputs riêng cho cache và provenance.
COPY go.mod go.sum ./
RUN go mod download

# Chỉ copy source cần biên dịch.
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build --chown=65532:65532 /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
```

### 25.1. Vì sao đây là mẫu tốt hơn `ADD . /src`?

- `COPY` nói rõ các nguồn local cần thiết.
- Không auto-unpack các local tar không mong muốn.
- Build tools và cache nằm ở builder.
- Final stage chỉ chứa executable và base runtime.
- User non-root và entrypoint exec form phù hợp ứng dụng không cần shell.

### 25.2. Phải test trước khi phát hành

- Binary khởi chạy trong final stage ở kiến trúc đích.
- DNS và TLS outbound hoạt động nếu app cần; CA trust store phải phù hợp.
- Graceful shutdown và health endpoint.
- Không thiếu data files/config/libs.
- UID/GID và quyền ghi/volume.
- SBOM/scan và provenance final image.

`CGO_ENABLED=0` chỉ là lựa chọn ví dụ, không thích hợp cho mọi dự án Go. Không dùng `scratch`/distroless nếu app cần runtime files chưa được cung cấp.

## 26. Build secrets và remote private repositories

Một tình huống thực tế: build cần tải private source hoặc package. Sai lầm thường gặp là nhúng token trong Dockerfile:

```dockerfile
# KHÔNG DÙNG: ví dụ sai về lộ credential.
ARG PRIVATE_TOKEN
RUN curl "https://$PRIVATE_TOKEN@repo.example.com/package" -o /tmp/package
```

Token có thể xuất hiện trong build metadata, logs, command history hoặc hệ thống giám sát tùy cách cấu hình.

### 26.1. Hướng thiết kế an toàn hơn

- Ưu tiên CI identity với short-lived credential.
- BuildKit secret/SSH mounts theo phạm vi cần, không ghi token vào image.
- Giới hạn egress đến repository được phép.
- Verify hash/signature của artifact sau tải.
- Không kéo secrets sang final stage.
- Scan image history/layers và giám sát logs phù hợp.
- Rotate credential nếu pipeline xuất token.

### 26.2. Dùng secret không thay integrity

Một private repository có thể bị thay thế package hoặc tag. Credential hợp lệ chỉ chứng minh build được phép truy cập server; vẫn cần version/digest/commit pinning và provenance.

## 27. Dockerfile linting và policy as code

Tổ chức có thể tự động kiểm tra Dockerfile/CI:

| Rule kiểm tra | Mục tiêu | Lưu ý ngoại lệ |
|---|---|---|
| Cảnh báo `ADD https://...` không có `--checksum` | Ngăn mutable remote fetch không được xác minh | Không mọi frontend hỗ trợ flag như nhau |
| Cảnh báo `ADD Git` theo default branch | Yêu cầu commit pin | Có thể có nguồn được checkout trong CI |
| Ưu tiên `COPY` local | Làm rõ intent, tránh auto-unpack ngoài ý muốn | `ADD` local tar có thể hợp lệ |
| Cảnh báo `COPY . .` | Hạn context/file không cần | Có dự án vẫn phù hợp nếu ignore/test chặt |
| Cấm copy secret files | Ngăn lộ dữ liệu | Phải kiểm cả context/layers/logs |
| Cảnh báo `--from=...:latest` | Tránh mutable external image | Dùng digest/allowlist |
| Cảnh báo root user | Hạn quyền runtime | Một số workload hệ thống có ngoại lệ được duyệt |
| Bắt buộc SBOM + scan final digest | Gắn kết quả với artifact | Scan coverage cần được review |
| Yêu cầu approved registries/base | Giảm dependency ngoài kiểm soát | Có quy trình onboard supplier |

Không nên tạo linter chỉ đơn thuần **cấm mọi `ADD`**, vì use case tar local hoặc checksum-pinned remote source có thể hợp lý. Policy tốt phải xem bối cảnh và lý do ngoại lệ.

### 27.1. Chặn qua admission hay CI?

- **CI/build policy:** kiểm tra Dockerfile, remote source, checksum, dependency lock, secrets và build provenance.
- **Registry policy:** hạn push/pull, scan/sign, artifact immutability.
- **Kubernetes admission:** kiểm soát image source/digest/signature và Pod security context.
- **Runtime monitoring:** phát hiện hành vi/credential/file/network bất thường.

Kubernetes admission không tự biết mọi URL được Dockerfile `ADD` tải nếu provenance/SBOM không ghi. Nguồn đó phải được kiểm tra **trước khi image được publish**.

## 28. Khi nguồn remote bị thay thế: điều tra và ứng phó

Giả sử CI phát hiện checksum mismatch trên `ADD` một binary vendor. Có hai trường hợp chính: upstream phát hành bản mới hợp lệ hoặc artifact đã bị thay thế ngoài dự kiến.

Quy trình:

1. **Dừng publish** artifact mới chưa được kiểm chứng.
2. Ghi lại URL, expected checksum, observed hash, thời điểm, builder và provenance mà không công bố secrets.
3. Kiểm tra vendor release channel, signature/commit, incident advisory hoặc change record.
4. Xác định những build đã lấy cùng nguồn và image digests nào đã phát hành.
5. Nếu có dấu hiệu compromise, rà soát registry, builder cache, CI credentials, SBOM và các deployment đã sử dụng artifact liên quan.
6. Thu hồi/rotate credential nếu có nguy cơ bị lộ.
7. Rebuild với nguồn được xác minh và test functionality/security.
8. Đẩy image mới với signature/provenance và triển khai theo digest; có rollback và giám sát.
9. Lưu timeline và cập nhật policy để mismatch luôn mở review thay vì tự cập nhật checksum.

**Không xóa cache hoặc thay checksum để làm cảnh báo biến mất trước khi bảo toàn bằng chứng**. Với container đang chạy, điều tra cần nối image digest với Pod UID, container ID, node và thời điểm deploy.

## 29. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “`COPY` luôn an toàn.” | Nó vẫn có thể copy secret/mã độc từ context hoặc image ngoài. |
| “`ADD` luôn không an toàn.” | Có use case hợp lệ: local tar hoặc remote source có checksum/provenance. |
| “`ADD` luôn tự giải nén .tar.gz.” | Local tar thường được unpack; remote URL tar không mặc định unpack. |
| “HTTPS đảm bảo artifact đáng tin.” | HTTPS bảo vệ kênh, không bảo đảm nội dung đã được phê duyệt. |
| “Tag v2.4.0 chắc chắn immutable.” | Tag/URL có thể bị thay ở một số nguồn; cần checksum/commit. |
| “Có SHA-256 là tự chứng minh publisher.” | Hash chỉ kiểm tra bytes so với giá trị kỳ vọng; nguồn hash phải đáng tin. |
| “`RUN curl` an toàn hơn `ADD`.” | Cả hai đều cần verify provenance và integrity. |
| “`COPY --from` lấy từ stage nào cũng tin được.” | External image/named context cần kiểm tra nguồn/digest riêng. |
| “Không gửi secret qua `COPY` thì không thể lộ secret.” | `ARG`/`ENV`, logs, remote sources, intermediate layers cũng có thể lộ. |
| “Xóa file ở layer sau làm image sạch.” | Layer trước có thể vẫn chứa bytes. |
| “Cache tự bảo đảm remote file mới nhất.” | Cache và remote input có thể khiến kết quả thay đổi theo builder/thời điểm. |
| “`.dockerignore` đủ để ngăn mọi data leak.” | Nó chỉ kiểm soát paths theo context/rules, không thay secret management. |
| “Image được ký không thể có CVE.” | Chữ ký/provenance và vulnerability scanning là các kiểm soát khác nhau. |

## 30. Bài tập phân tích Dockerfile có đáp án

### Bài 1 — Một file local thông thường

```dockerfile
COPY config.json /app/config.json
```

**Hỏi:** Có cần thay bằng `ADD` không?  
**Đáp án:** Không. `COPY` rõ ràng cho một file local, trừ khi có yêu cầu đặc thù khác được chứng minh.

### Bài 2 — Local tar

```dockerfile
ADD vendor.tar.gz /opt/vendor/
```

**Hỏi:** Rủi ro chính khi archive chưa được review?  
**Đáp án:** Tự unpack vào image và tạo path/file/permission ngoài dự kiến. Cần inventory/checksum/scan, xác minh entries và đích.

### Bài 3 — Remote tar

```dockerfile
ADD https://downloads.example.com/tool.tar.gz /tmp/tool.tar.gz
```

**Hỏi:** Có tự giải nén không?  
**Đáp án:** Không theo mặc định với remote URL; builder mới có `--unpack` được kiểm soát theo phiên bản frontend.

### Bài 4 — URL latest

```dockerfile
ADD https://downloads.example.com/latest/tool /usr/local/bin/tool
```

**Hỏi:** Điều gì thiếu?  
**Đáp án:** Version/digest pinning, provenance/owner, kiểm tra bytes, scan và test. HTTPS không thay các kiểm soát đó.

### Bài 5 — Git source

```dockerfile
ADD https://github.com/example/repo.git /src/
```

**Hỏi:** Có tính tái lập theo commit không?  
**Đáp án:** Không có bằng chứng pin trong dòng này; default branch có thể đổi. Chọn commit SHA và review nguồn.

### Bài 6 — Build stage

```dockerfile
COPY --from=builder /out/api /api
```

**Hỏi:** Điểm mạnh so với `COPY --from=builder / /`?  
**Đáp án:** Chỉ copy artifact cần, tránh mang toolchain/source/cache của builder sang final.

### Bài 7 — Build secret

```dockerfile
COPY .env /app/.env
```

**Hỏi:** Xóa file trong `RUN` sau có đủ không?  
**Đáp án:** Không. File có thể vẫn ở layer cũ; phải xóa khỏi nguồn image, rotate credential nếu đã lộ và rebuild.

### Bài 8 — Checksum mismatch

```text
expected sha256 != downloaded sha256
```

**Hỏi:** Nên cập nhật checksum theo bytes vừa tải?  
**Đáp án:** Không tự động. Điều tra release/source/redirect/provenance, phê duyệt artifact mới rồi mới cập nhật.

### Bài 9 — Runtime UID

```dockerfile
COPY --chown=10001:10001 app /app
USER 10001:10001
```

**Hỏi:** Đã đảm bảo Pod không có đặc quyền host?  
**Đáp án:** Chưa. Cần kiểm tra runtime overrides, capabilities, mounts, seccomp, Kubernetes service account, network và node.

### Bài 10 — Lấy tool từ image ngoài

```dockerfile
COPY --from=vendor/tool:latest /bin/tool /bin/tool
```

**Hỏi:** Rủi ro?  
**Đáp án:** Tag mutable, provenance/image digest chưa pin; cần xác minh external image và binary đã copy.

## 31. Mẫu đánh giá rủi ro cho một remote source

```text
SOURCE-ID:
Dockerfile / build stage / line:
Instruction: ADD / COPY --from / RUN download / other
Source kind: HTTP(S) / Git / external image / local archive
Upstream publisher / owner:
URL / repo / registry:
Version / branch / tag:
Immutable pin: SHA-256 / Git commit / image digest:
How pin was verified:
Signature / provenance evidence:
Redirects / mirrors:
Build context and network boundary:
Authentication / secret delivery:
Archive entries, file owner and mode:
Destination path and runtime need:
SBOM and vulnerability scan reference:
Artifact final image digest:
Functional and security test result:
Update / rollback owner:
Exception and expiry (if any):
```

Một audit tốt không chỉ có “OK” cho dòng Dockerfile, mà còn có chứng cứ về **bytes thực sự được chọn và lý do sử dụng chúng**.

## 32. Checklist review trước khi merge và publish

### Nguồn và ranh giới tin cậy

- [ ] Mỗi `COPY` có source cụ thể, nằm trong context/stage/image được phép.
- [ ] `.dockerignore` hoặc context hẹp loại file nhạy cảm và dữ liệu dư.
- [ ] Không có `COPY . .` ngoài ý muốn hoặc đã được review kỹ.
- [ ] `ADD` local tar có lý do rõ, archive đã kiểm tra nội dung/đường dẫn.
- [ ] `ADD` remote URL có checksum/phiên bản và trust policy phù hợp.
- [ ] `ADD` Git pin commit đã review; không dựa mù vào default branch.
- [ ] `COPY --from` external image/named context có nguồn và digest được duyệt.
- [ ] Không có dependency chỉ dựa trên `latest` hoặc tag có thể đổi mà thiếu kiểm soát.
- [ ] Không có arbitrary remote execution/script không được review ở build.

### Secrets và filesystem

- [ ] Không `COPY` private key/token/config secret vào image.
- [ ] Không dùng `ARG`/`ENV` chứa bí mật dài hạn.
- [ ] Build credentials dùng secret mounts hoặc cơ chế được phê duyệt.
- [ ] Không ghi secret vào logs, history, artifact hoặc cache.
- [ ] Source archive/unpack path, symlinks và file modes đã được review.
- [ ] `--chown`/`--chmod` cấp quyền hẹp phù hợp runtime UID.
- [ ] Không copy compiler/source/cache dư sang final image.

### Artifact cuối và vận hành

- [ ] Image final digest đã được tạo SBOM, quét CVE và test.
- [ ] Có provenance/signature theo chính sách tổ chức.
- [ ] Registry permissions hạn quyền push/pull và quản lý immutable artifacts.
- [ ] Có kế hoạch cập nhật checksum/commit khi upstream phát hành bản mới.
- [ ] Đã test TLS, DNS, startup, dynamic libs, filesystem và health probes.
- [ ] Kubernetes Pod securityContext, RBAC/IAM, network, secrets và node protections được kiểm tra riêng.
- [ ] Có rollback và telemetry để điều tra artifact đã deploy.
- [ ] Có owner và lý do cho mọi ngoại lệ dùng remote source trực tiếp.

## 33. Tài liệu tham khảo chính thức

Những tính năng của Dockerfile phụ thuộc phiên bản Dockerfile frontend và BuildKit. Khi áp dụng ngoài ví dụ, xem tài liệu phù hợp với phiên bản builder đang dùng:

- **Dockerfile reference (COPY, ADD, --checksum, --unpack, --from):** https://docs.docker.com/reference/dockerfile/
- **Build context và ignore files:** https://docs.docker.com/build/concepts/context/
- **Build secrets:** https://docs.docker.com/build/building/secrets/
- **Build best practices:** https://docs.docker.com/build/building/best-practices/

Các ví dụ dùng URL và checksum placeholder để tránh vô tình khuyên tải/thi hành một artifact không được phê duyệt. Hãy thay bằng nguồn/digest thật, test trên builder của tổ chức và review trước khi dùng trong sản xuất.

## 34. Tổng kết: `COPY` là mặc định, `ADD` là lựa chọn có mục đích

Trong Dockerfile an toàn, **nguồn của mỗi byte quan trọng không kém chỉ thị dùng để copy byte đó**.

Ghi nhớ sáu điểm:

1. **`COPY` cho local files và build stages:** dễ thể hiện ý định, không tự giải nén local tar.
2. **`ADD` có năng lực bổ sung:** local tar auto-extract, URL/Git remote, và các cờ như checksum/unpack tùy frontend.
3. **Remote content là supply-chain dependency:** cần pin digest/commit, xác thực publisher, kiểm soát network và ghi provenance.
4. **Build context và secrets phải được bảo vệ:** `.dockerignore`, source allowlist, secret mounts và không copy private credentials vào layers.
5. **Stage khác không có nghĩa source đáng tin:** `COPY --from` vẫn cần xem stage/image/named context, file mode và runtime dependency.
6. **Kiểm chứng artifact cuối:** SBOM, scan, functional tests, image digest, registry policy và Kubernetes runtime restrictions.

**Thông điệp cốt lõi:** Không nên hỏi “`ADD` hay `COPY` an toàn hơn?” như một câu hỏi tuyệt đối. Hãy hỏi **“Nguồn dữ liệu này được lấy từ đâu, đã pin và xác minh bằng chứng nào, được chuyển đổi ra sao, rồi sẽ chạy với quyền gì?”** Khi trả lời được chuỗi câu hỏi đó, đội DevSecOps có thể thiết kế Dockerfile dễ kiểm toán, xây image tái lập hơn và hạn rủi ro lấy nội dung từ xa trước khi artifact được phân phối và vận hành.

