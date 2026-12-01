# Quy tắc khớp đường dẫn và loại tệp nhạy cảm khỏi ngữ cảnh

Khi chạy `docker build`, Docker cần một **build context**: tập hợp tệp mà builder được phép sử dụng làm đầu vào, ví dụ để thực hiện `COPY` hoặc `ADD`. Nếu đưa toàn bộ thư mục dự án vào context mà không kiểm soát, bạn có thể làm build chậm hơn, cache dễ bị vô hiệu hóa và vô tình cung cấp cho builder những dữ liệu không cần thiết như `.env`, khóa riêng, lịch sử Git hoặc thư mục chứa credential.

Tệp **`.dockerignore`** cho phép định nghĩa các quy tắc loại trừ tệp/thư mục khỏi build context. Nó sử dụng cú pháp glob theo quy tắc của Docker, có hỗ trợ `*`, `?`, ký tự lớp `[...]`, mẫu đặc biệt `**` và ngoại lệ bắt đầu bằng `!`. Hiểu đúng **đường dẫn nào được so khớp, mẫu nào áp dụng và thứ tự mẫu nào thắng** rất quan trọng: một dấu `*` đặt sai hoặc ngoại lệ quá rộng có thể khiến tệp nhạy cảm tiếp tục đi vào quá trình build.

Bài thuộc chương **Tối ưu bản dựng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức này kết nối Dockerfile, BuildKit, cơ chế cache, hiệu năng build, bảo mật chuỗi cung ứng và quy trình CI/CD. Trọng tâm là kiểm soát **dữ liệu đầu vào cho build**, không phải quản lý tệp trong một container đang chạy.

## 1. Build context là gì và vì sao phải loại trừ?

Ví dụ chạy:

```bash
docker build -t demo-app:1.0 .
```

Dấu `.` cuối câu lệnh là **đường dẫn build context**, thường là thư mục hiện tại của terminal. Với context cục bộ, Docker tìm tệp ignore ở **gốc context**, áp dụng các quy tắc, rồi cung cấp tập tệp còn lại cho builder theo cơ chế phù hợp với backend.

```mermaid
flowchart LR
    A["Thư mục dự án trên host<br/>source, cache, log, secret"] --> B[".dockerignore<br/>lọc theo mẫu"]
    B --> C["Build context hợp lệ"]
    C --> D["Docker/BuildKit builder"]
    D --> E["COPY / ADD / RUN mount"]
    E --> F["Các layer và image cuối"]
    G["Build secrets/SSH mounts<br/>kênh riêng có chủ đích"] --> D
```

Ba vấn đề dễ gặp nếu không kiểm soát context:

- **Hiệu năng:** một thư mục `node_modules`, `target`, `dist`, `coverage` hoặc hàng nghìn file log có thể làm tăng dữ liệu context và công việc kiểm tra thay đổi. BuildKit có tối ưu truyền dữ liệu theo nhu cầu/cache, nên dung lượng truyền thực tế còn phụ thuộc phiên bản, backend và nội dung Dockerfile; việc bỏ tệp không cần thiết vẫn là thói quen tốt.
- **Cache:** nếu `COPY . .` phụ thuộc nhiều tệp, một file không liên quan thay đổi có thể khiến bước COPY và các bước tiếp theo phải tính lại cache. Thu hẹp context và copy có chọn lọc giúp giảm tác động không cần thiết.
- **Bảo mật:** tệp có bí mật trong context có nguy cơ bị cung cấp cho builder hoặc vô tình đóng gói vào image bằng một câu `COPY . .`. Đặc biệt quan trọng khi builder nằm trên máy từ xa hoặc chạy trong CI.

**Phân biệt các lớp kiểm soát:**

| Cơ chế | Kiểm soát điều gì? | Điều nó không bảo đảm |
| --- | --- | --- |
| `.gitignore` | Tệp không nên được Git tự động đưa vào theo dõi khi thêm file | Không tự chặn Docker đọc tệp từ build context |
| `.dockerignore` | Tệp/thư mục bị loại khỏi **build context** tương ứng | Không tự che secret đã lộ ở nguồn khác, hoặc secret được truyền qua cơ chế khác |
| `COPY` chọn lọc | Tệp từ context nào được thêm vào image tại bước đó | Không tự loại tệp khỏi context nếu chúng chưa bị ignore |
| Multi-stage build | Chọn artifact từ stage build vào image runtime cuối | Không tự xóa secret từng bị ghi vào stage/cache/log |
| BuildKit secret/SSH mount | Cấp secret cho bước build theo kênh riêng, tạm thời | Không ngăn ứng dụng cố tình in/chụp secret vào log hoặc layer |
| Scan/SBOM/policy | Phát hiện và quản lý một phần rủi ro artifact | Không thay thế việc loại dữ liệu không cần thiết khỏi context |

## 2. Vị trí của .dockerignore và cách chọn đúng build context

Giả sử cấu trúc:

```text
repository/
├── Dockerfile
├── .dockerignore
├── src/
│   └── main.js
├── node_modules/
├── .env
└── docs/
    └── README.md
```

Khi chạy từ `repository`:

```bash
docker build -t demo:local .
```

Docker sử dụng `repository` làm gốc context; `repository/.dockerignore` áp dụng cho context đó. Tất cả đường dẫn của những quy tắc trong file được xét **tương đối với gốc context**.

### 2.1. Đường dẫn Dockerfile không phải đường dẫn context

Nếu đứng ở thư mục cha và chạy:

```bash
docker build -f repository/Dockerfile -t demo:local .
```

thì context là **thư mục cha**, không phải `repository`. Docker sử dụng ignore file theo context đã chọn (trừ khi có file ignore riêng cho Dockerfile như phần sau). Do đó, nhiều tệp ở thư mục cha có thể vô tình nằm trong phạm vi build.

Muốn giữ context là `repository`:

```bash
docker build -f repository/Dockerfile -t demo:local repository
```

**Quy tắc:** tham số `-f` chọn Dockerfile; **tham số context ở cuối** quyết định tập tệp nguồn. `WORKDIR` trong Dockerfile **không liên quan** đến việc tìm `.dockerignore` hoặc xác định nguồn của `COPY` từ local context.

### 2.2. Tác dụng của .dockerignore lên COPY

```dockerfile
FROM alpine:3.21
WORKDIR /app
COPY . .
```

Với `COPY . .`, dấu chấm thứ nhất là toàn bộ nội dung còn được phép dùng từ **build context**, còn dấu chấm thứ hai là đích tương đối với `WORKDIR /app` **trong image**.

Nếu `.env` bị loại bởi `.dockerignore`, `COPY . .` không được dùng file đó. Ngược lại, nếu tệp không bị loại, nó có thể được đưa vào image dù ứng dụng không dùng đến. Đây là lý do `.dockerignore` và cách viết `COPY` cần được xem **cùng nhau**, không thay thế cho nhau.

## 3. Các quy tắc so khớp cơ bản

Tệp `.dockerignore` gồm **mỗi mẫu trên một dòng**. Docker xử lý mẫu theo cú pháp tương tự glob, dựa trên quy tắc matching của Go và có phần mở rộng riêng.

Ví dụ:

```dockerignore
# Thư mục cache và file tạm ở gốc context
node_modules
dist
*.log
```

Theo ngữ nghĩa path-based của Docker:

| Mẫu | Khớp điển hình | Không nên mặc định khớp |
| --- | --- | --- |
| `node_modules` | `node_modules/` ngay **gốc context** và nội dung của nó | `services/api/node_modules/` |
| `dist` | `dist/` ở gốc context | `packages/web/dist/` |
| `*.log` | `build.log` ở gốc context | `logs/build.log` ở thư mục con |
| `logs/*.log` | File `.log` trực tiếp trong `logs/` | `logs/archive/old.log` ở sâu hơn |
| `temp?` | `temp1`, `tempA` tại gốc context | `temp12` hoặc thư mục con nếu không có thành phần đường dẫn tương ứng |
| `foo/bar` | Đường dẫn `foo/bar` dưới gốc context | `x/foo/bar` nếu không có mẫu phù hợp |

Nếu cần loại thư mục/tệp ở **mọi cấp**, hãy dùng `**` rõ ràng. Không sao chép trực giác từ `.gitignore` một cách máy móc, vì cú pháp và phạm vi matching khác nhau.

### 3.1. Các ký tự đặc biệt

| Ký hiệu | Ý nghĩa tổng quát | Ví dụ |
| --- | --- | --- |
| `*` | Khớp chuỗi ký tự trong một thành phần đường dẫn, không vượt qua dấu phân cách thư mục | `*.tmp` |
| `?` | Khớp đúng một ký tự trong một thành phần | `trace?.log` |
| `[abc]` hoặc `[0-9]` | Khớp một ký tự thuộc tập hoặc khoảng | `report[0-9].txt` |
| `**` | **Phần mở rộng của Docker**, khớp không hoặc nhiều cấp thư mục | `**/*.log` |
| `!` đầu mẫu | Đảo kết quả, đưa đối tượng khớp trở lại context nếu quy tắc này thắng | `!docs/README.md` |
| `#` ở cột đầu tiên | Dòng chú thích, bị bỏ qua | `# comment` |

Cách trực quan:

```dockerignore
# Chỉ ở gốc
*.log

# Ở gốc và các cấp sâu hơn
**/*.pem

# Một cấp bên trong docs/
docs/*.md

# Nhiều cấp thư mục
**/node_modules
```

Ở đây `**/*.pem` khớp các tệp `.pem` tại bất kỳ độ sâu nào, gồm cả gốc context; `**/node_modules` nhắm thư mục `node_modules` ở mọi cấp và loại cả cây nội dung của nó.

### 3.2. Dấu gạch chéo và chuẩn hóa mẫu

Docker làm sạch/chuẩn hóa các mẫu trước khi áp dụng. Đối với nhiều mẫu, dấu `/` ở đầu hoặc cuối được **bỏ qua**; các cách ghi sau tương đương trong ví dụ chính thức:

```dockerignore
/foo/bar/
foo/bar/
foo/bar
/foo/bar
```

Các dòng đó đều nhắm đường dẫn `foo/bar` **tính từ gốc context**. Dấu `/` ở đầu không làm mẫu thành đường dẫn tuyệt đối trên host; dấu `/` cuối cũng không tự tạo ra một loại “quy tắc thư mục” như người dùng có thể kỳ vọng khi so với công cụ ignore khác.

Một vài chi tiết cần nhớ:

- Dòng trống sau khi Docker tiền xử lý được bỏ qua.
- Mẫu `.` được Docker **bỏ qua vì lý do tương thích lịch sử**; không dùng nó để loại toàn bộ context.
- Ký tự `#` là comment khi xuất hiện **ở cột đầu tiên** theo cú pháp được mô tả; không mặc định mọi `#` trong giữa một mẫu đều bắt đầu comment.
- Docker dùng quy tắc chuẩn hóa đường dẫn theo hệ điều hành của quá trình xử lý; đường dẫn, dấu phân cách và pattern có thể khác biệt ở nền tảng Windows. Các ví dụ trong bài tập trung vào Linux containers với context thông thường.

**Khuyến nghị:** dùng mẫu ngắn, tường minh, ưu tiên `**/tên` khi muốn khớp mọi cấp; không dựa vào pattern khó đọc hay hành vi xử lý dấu cách không được kiểm chứng.

## 4. Thứ tự mẫu và ngoại lệ bắt đầu bằng !

Mẫu thường **loại** tệp/thư mục khỏi context. Mẫu có tiền tố `!` sẽ **cho phép lại** những đường dẫn khớp với nó. Khi nhiều dòng khớp **cùng một đường dẫn**, **dòng khớp cuối cùng quyết định kết quả**.

Ví dụ:

```dockerignore
**/*.md
!docs/*.md
docs/private-*.md
```

Giải thích:

1. `**/*.md` loại các Markdown file ở bất kỳ cấp nào.
2. `!docs/*.md` cho phép lại các file Markdown trực tiếp dưới `docs/`.
3. `docs/private-*.md` loại lại những file Markdown riêng tư trong `docs/` vì mẫu này xuất hiện **sau ngoại lệ**.

| Đường dẫn | Kết quả |
| --- | --- |
| `README.md` | Loại vì mẫu đầu |
| `docs/README.md` | Giữ lại vì ngoại lệ thứ hai |
| `docs/private-notes.md` | Loại vì mẫu thứ ba thắng |
| `docs/nested/guide.md` | Loại; ngoại lệ `docs/*.md` chỉ khớp một cấp |

Đổi thứ tự hai mẫu cuối có thể tạo kết quả khác. Ví dụ:

```dockerignore
**/*.md
docs/private-*.md
!docs/*.md
```

Bây giờ `docs/private-notes.md` **có thể được cho phép lại** vì ngoại lệ cuối khớp nó. Đây là lỗi đặc biệt nguy hiểm nếu bạn dùng mẫu `!` để “cứu” một phần thư mục docs nhưng vô tình khôi phục cả file chứa thông tin nội bộ.

### 4.1. Ngoại lệ cần được kiểm soát chặt

Một ví dụ thường gặp:

```dockerignore
**/.env
**/.env.*
!examples/.env.example
```

Ngoại lệ cuối **chỉ phù hợp nếu** `examples/.env.example` thực sự là file mẫu không có bí mật. Không mặc định mọi tệp có hậu tố `.example` đều an toàn; hãy review nội dung.

Tránh các ngoại lệ quá rộng như cho phép lại toàn bộ `secrets/` hoặc một cây thư mục lớn mà không kiểm tra từng tệp. Nếu định loại toàn bộ thư mục cha nhưng chỉ giữ một file con, phải kiểm chứng cả **đường dẫn thư mục cha và mẫu ngoại lệ** bằng build thử, vì matching và việc duyệt cây thư mục có thể ảnh hưởng kết quả.

## 5. Bộ mẫu .dockerignore dùng cho dự án thực tế

Ví dụ cơ sở cho một dự án web có Node.js và nhiều thư mục con:

```dockerignore
# Git và thông tin máy phát triển
**/.git
**/.DS_Store
**/Thumbs.db

# Dependency/cache và output có thể tái tạo
**/node_modules
**/.cache
**/dist
**/build
**/coverage
**/tmp
**/*.log

# File môi trường và credential
**/.env
**/.env.*
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/.aws
**/.ssh
**/.kube

# File không cần đưa vào image với mẫu Dockerfile này
Dockerfile
.dockerignore
```

**Không có bộ ignore “đúng cho mọi ứng dụng”.** Hãy điều chỉnh danh sách theo đầu vào thực tế:

- Nếu ứng dụng cần `dist/` tạo ở host để đóng gói mà không tự build trong Dockerfile, ignore `dist` sẽ khiến `COPY dist/` lỗi. Tốt hơn là build artifact trong stage BuildKit khi khả thi, nhưng phải chọn chiến lược nhất quán.
- Nếu certificate **công khai** cần được copy vào image, mẫu `**/*.pem` có thể loại quá mức. Nên phân chia rõ file public/private, chỉ cho phép những file đã review và không nhét private key vào image.
- Nếu một file `.env.example` hoàn toàn không chứa dữ liệu nhạy cảm và cần dùng cho tài liệu, có thể tạo ngoại lệ **cụ thể** cho đường dẫn đó.
- Các tệp `Dockerfile` và `.dockerignore` có thể được đưa vào ignore; Docker **vẫn cung cấp chúng cho builder khi cần để build**, nhưng khi bị ignore theo cách này bạn **không thể sao chép chúng bằng `COPY`, `ADD` hoặc bind mount từ context**.
- Nếu dự án có nhiều Dockerfile tên khác nhau, cần xem xét cách đặt file ignore tương ứng; hai dòng cuối ví dụ chỉ xử lý tên ở gốc, không thay thế rà soát file Dockerfile ở các vị trí khác.

**Phòng thủ theo lớp:** `.dockerignore` làm giảm phạm vi dữ liệu builder nhìn thấy; `COPY` chọn lọc làm giảm dữ liệu đi vào image; kiểm tra artifact và chính sách secret giúp phát hiện những trường hợp lọt qua một lớp bảo vệ.

## 6. Thực hành: chứng minh tệp bị loại khỏi context

Phần này dùng toàn bộ **tệp giả lập không có secret thật**. Không bao giờ tạo file chứa token production chỉ để thử `.dockerignore`.

Điều kiện: Docker Engine hoạt động, build context là một thư mục mới dành cho bài tập và có quyền build image. Các lệnh shell minh họa theo Linux/macOS/WSL.

### 6.1. Chuẩn bị thư mục

Tạo cấu trúc:

```text
context-lab/
├── Dockerfile
├── .dockerignore
├── .env                         # giả lập, nội dung vô hại
├── app/
│   ├── main.sh
│   └── .env                     # giả lập
├── docs/
│   └── README.md
├── secrets/
│   └── demo.pem                 # giả lập, KHÔNG dùng private key thật
├── tmp/
│   └── trace.log
└── nested/
    └── node_modules/
        └── dummy.txt
```

Tệp `app/main.sh` có thể chứa:

```sh
#!/bin/sh
echo "hello from context-lab"
```

Tệp `docs/README.md` có thể chỉ chứa `Example documentation`; các file giả lập khác có thể ghi chữ `NOT_A_REAL_SECRET`. Giá trị này chỉ là chuỗi đánh dấu để thử nghiệm, không phải credential.

### 6.2. Viết .dockerignore

```dockerignore
# Không để thông tin môi trường và khóa giả lập vào context
**/.env
**/.env.*
**/*.pem
**/*.key

# Bỏ file cache/output
**/node_modules
**/*.log
**/dist
**/coverage
**/.git

# Không đưa Dockerfile/ignore vào image minh họa
Dockerfile
.dockerignore
```

Thứ tự ở đây không có ngoại lệ `!`, nên không có mẫu nào cho phép lại tệp đã bị loại.

### 6.3. Viết Dockerfile kiểm tra

```dockerfile
FROM alpine:3.21
WORKDIR /demo
COPY . .

RUN test -f app/main.sh \
    && test -f docs/README.md \
    && test ! -e .env \
    && test ! -e app/.env \
    && test ! -e secrets/demo.pem \
    && test ! -e tmp/trace.log \
    && test ! -e nested/node_modules

CMD ["sh", "-c", "find /demo -maxdepth 3 -type f -print | sort"]
```

`COPY . .` trong bài tập được dùng **có chủ đích để quan sát nội dung sau lọc**; không phải mẫu mặc định nên áp dụng trên mọi Dockerfile production. Vì đã dùng tệp giả lập không nhạy cảm, ta có thể kiểm chứng cả đường dẫn được giữ và bị loại.

### 6.4. Build và đọc kết quả

Đứng **trong `context-lab/`**, chạy:

```bash
docker build --progress=plain -t context-lab:1.0 .
docker run --rm context-lab:1.0
```

Mong đợi image có `/demo/app/main.sh` và `/demo/docs/README.md`, không có các đường dẫn giả lập được liệt kê trong các kiểm tra `test ! -e`. Nếu một tệp đáng lẽ bị loại vẫn lọt vào `COPY . .`, bước `RUN` sẽ thất bại. Điều này giúp kiểm tra trực tiếp cấu hình ignore **trong ngữ cảnh cụ thể đang build**.

Khi cần dọn dẹp:

```bash
docker image rm context-lab:1.0
```

Chỉ xóa image của bài thực hành, không dùng các lệnh dọn tất cả image/cache/volume trên máy chia sẻ. Nếu `--progress=plain` không được CLI/builder đang dùng hỗ trợ, có thể bỏ tùy chọn này; kết quả lọc tệp vẫn được kiểm tra bởi `RUN`.

### 6.5. Đọc số byte build context với thái độ đúng

Đầu ra BuildKit có thể ghi bước `load .dockerignore` và `load build context`, cùng dữ liệu context được truyền trong phiên build. Con số này **không phải bằng chứng bảo mật đầy đủ**:

- Backend BuildKit có thể tối ưu chỉ truyền phần cần thiết, sử dụng cache hoặc chuyển dữ liệu tăng dần.
- Một context nhỏ vẫn có thể chứa một token nhạy cảm rất ngắn.
- Một tệp có thể không nằm trong image cuối nhưng đã được cung cấp cho stage build hay cache trung gian.

Vì vậy, nên kết hợp **kiểm tra nội dung được phép/không được phép**, rà soát Dockerfile, chính sách secret và quét artifact thay vì chỉ nhìn kích thước context.

## 7. File ignore riêng cho từng Dockerfile

Một repository có thể dùng nhiều Dockerfile cho build production, test và lint:

```text
repository/
├── .dockerignore
├── app/
│   └── ...
├── docs/
│   └── ...
└── docker/
    ├── build.Dockerfile
    ├── build.Dockerfile.dockerignore
    ├── lint.Dockerfile
    └── lint.Dockerfile.dockerignore
```

File có tên `<Dockerfile-name>.dockerignore` đặt **cùng thư mục với Dockerfile tương ứng** cho phép áp dụng bộ quy tắc riêng:

```bash
docker build -f docker/build.Dockerfile -t app:build .
docker build -f docker/lint.Dockerfile -t app:lint .
```

Trong cả hai lệnh, build context vẫn là thư mục `repository` vì tham số cuối là `.`. Mẫu trong các file ignore tương ứng vẫn được tính **từ gốc context**, không tự lấy thư mục `docker/` làm gốc.

**Quy tắc cực kỳ quan trọng:** Khi tồn tại cả `.dockerignore` gốc và file ignore riêng cho Dockerfile, **file riêng được ưu tiên**. Đừng giả định hai danh sách được cộng gộp tự động. Nếu file riêng chỉ có:

```dockerignore
**/node_modules
```

thì các mẫu bảo vệ secret ở file gốc **có nguy cơ không còn được áp dụng cho build đó**. Hãy đưa các quy tắc loại credential bắt buộc vào **mọi file ignore riêng** hoặc dùng cách quản trị chung có kiểm tra tự động cho từng build target.

Ví dụ file `docker/lint.Dockerfile.dockerignore` cần được kiểm tra có cả:

```dockerignore
**/.env
**/.env.*
**/*.pem
**/*.key
**/node_modules
**/dist
```

Cấu hình trong ví dụ chỉ minh họa, chưa phải bộ quy tắc hoàn chỉnh cho repo thực tế. Mỗi target phải được build thử và xác minh không nhìn thấy tệp nhạy cảm.

## 8. Loại khỏi context không đồng nghĩa xử lý toàn bộ rủi ro secret

### 8.1. Vì sao không nên đưa secret vào image rồi xóa?

Docker image là tập hợp các layer và metadata. Nếu ở một bước build bạn đưa secret vào layer rồi xóa ở bước sau, dữ liệu vẫn **có thể nằm trong layer đã tạo**:

```dockerfile
# Ví dụ KHÔNG AN TOÀN — KHÔNG thực hành với secret thật
FROM alpine:3.21
COPY secrets/private.key /tmp/private.key
RUN rm /tmp/private.key
```

Lệnh `rm` làm tệp biến mất khỏi góc nhìn filesystem hợp nhất ở layer mới, **không bảo đảm xóa byte dữ liệu ở layer trước**. Việc lưu token qua `ARG` hoặc `ENV` trong Dockerfile cũng không phù hợp: secret có thể lộ qua metadata, history, attestation hoặc môi trường runtime.

`.dockerignore` giúp ngăn các đường dẫn nhạy cảm rơi vào context ngay từ đầu; tuy nhiên khi **build cần sử dụng một secret thật**, cần cấp secret bằng cách khác thay vì nới lỏng ignore để `COPY` nó.

### 8.2. Dùng BuildKit secret mount

BuildKit hỗ trợ cấp secret trong thời gian chạy một `RUN` mà không cần ghi vào image layer theo cách thông thường:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
```

Ví dụ cách truyền file token **nằm ngoài build context**:

```bash
docker build \
  --secret id=build_token,src=/path/outside/project/build-token.txt \
  -t secret-check:1.0 .
```

Đường dẫn `/path/outside/project/build-token.txt` là **chỗ điền ví dụ**, không phải file có sẵn; trước khi chạy phải chọn nguồn secret thật do bộ phận quản trị cho phép. Bản thực hành ở trên chỉ xác nhận có secret khác rỗng, không in giá trị.

Một secret mount:

- Chỉ xuất hiện khi thực thi bước `RUN` yêu cầu nó; không cần nằm trong context.
- Không tự trở thành file trong image cuối.
- Cần được tiêu thụ qua đường dẫn/biến thích hợp trong command của bước build.
- **Không thể chống lại việc script độc hại cố tình in, upload hoặc sao chép secret vào layer**. Chỉ chạy code build đáng tin cậy và kiểm soát log/cache/artifact.

Với truy cập Git repository riêng tư bằng SSH, có thể dùng BuildKit SSH mount hoặc cơ chế xác thực Git context phù hợp, tránh `COPY` private key vào image. Giới hạn quyền token, thời gian sống, phạm vi repo và quyền truy cập builder vẫn quan trọng.

### 8.3. Các biện pháp phòng thủ cần đi cùng .dockerignore

1. **Không đặt secret thật trong thư mục dự án nếu không bắt buộc**; dùng secret manager hoặc kênh truyền secret riêng.
2. **Loại secret khỏi Git** bằng quy trình quản trị repo, tránh commit token hoặc private key. `.gitignore` là một phần nhỏ của biện pháp này, không tự thu hồi bí mật đã commit.
3. **Không lưu secret trong `ARG`/`ENV` Dockerfile** hay in giá trị ra output build.
4. **Dùng `COPY` chọn lọc và multi-stage**, không mặc định đóng gói tất cả tệp.
5. **Kiểm tra tất cả Dockerfile và file ignore tương ứng** trong CI, đặc biệt khi thay đổi build context hoặc thêm exception `!`.
6. **Review image đã build, image history và cấu hình phát hành**; áp dụng quét secret/SBOM theo chính sách tổ chức.
7. Nếu secret đã lộ trong image, log hoặc artifact, **thu hồi và xoay vòng secret**, kiểm tra nơi image/cache đã được đẩy, thay vì chỉ sửa `.dockerignore` rồi xem như sự cố đã kết thúc.

## 9. Nguyên tắc tổ chức Dockerfile để hỗ trợ cache và hạn chế context

`.dockerignore` là bước đầu; thứ tự `COPY` và cách xây dựng image vẫn quyết định mức cache bị ảnh hưởng.

Ví dụ một ứng dụng Node.js có `package-lock.json`:

```dockerfile
FROM node:22-alpine
WORKDIR /app

# Phụ thuộc ít thay đổi: tối ưu khả năng tái sử dụng cache
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Chỉ copy nguồn chạy, tránh kéo cả thư mục dự án
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Với Dockerfile này, các bước cài dependency có thể tái sử dụng cache khi manifest và những yếu tố ảnh hưởng không thay đổi; sửa mã nguồn trong `src/` không nhất thiết khiến `npm ci` chạy lại. Cần đảm bảo `src/server.js` thực sự tồn tại và ứng dụng không phụ thuộc các file bị bỏ qua.

Kết hợp file ignore hợp lý:

```dockerignore
**/node_modules
**/dist
**/coverage
**/.git
**/.env
**/.env.*
**/*.pem
**/*.key
**/*.log
```

**Những yếu tố khác ảnh hưởng cache:** base image, build arguments, nội dung các file `COPY`, Dockerfile instruction, phiên bản builder và cache từ CI. Việc `.dockerignore` loại một file chỉ có ích nếu file đó **không phải đầu vào cần thiết** cho build. Nếu ignore quá rộng khiến `COPY` hoặc compile thất bại, đây là lỗi cấu hình chứ không phải tối ưu.

Đối với một monorepo, cân nhắc context theo service, nhiều Dockerfile-specific ignore file và named contexts nếu cần phân vùng nguồn; phải xác định lại ranh giới và quyền của **từng context**, không áp dụng máy móc một file ignore duy nhất cho mọi builder.

## 10. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `COPY config.json .` báo không tìm thấy | Tệp nằm ngoài context hoặc khớp rule ignore | Kiểm tra tham số context, cây thư mục và mẫu `.dockerignore` |
| Build nhắm sai thư mục dù `-f` đúng | Context không phải thư mục Dockerfile | Xem tham số cuối của `docker build` |
| `node_modules` lồng sâu vẫn vào context | Chỉ có mẫu `node_modules` ở gốc | Dùng `**/node_modules`, kiểm chứng build |
| `dist/` bị thiếu lúc đóng gói | Mẫu `**/dist` loại artifact thật sự cần | Build artifact trong stage hoặc thay mẫu phù hợp |
| File `.env.example` không xuất hiện | `**/.env.*` cũng loại file mẫu | Nếu an toàn, thêm ngoại lệ chính xác và kiểm tra nội dung |
| File `private-notes.md` được đưa vào | Ngoại lệ `!` ở cuối khớp rộng hơn dự kiến | Soát thứ tự; đặt mẫu loại trừ cuối và kiểm thử |
| Build bằng Dockerfile khác xuất hiện tệp bí mật | Dockerfile-specific ignore có ưu tiên khác file gốc | Kiểm tra file `*.Dockerfile.dockerignore`, sao chép chính sách bắt buộc |
| `.gitignore` đã bỏ token nhưng Docker vẫn thấy | Git ignore không quyết định Docker build context | Bổ sung `.dockerignore`, chọn lọc `COPY`, quản lý secret |
| `RUN rm secret` mà image vẫn có rủi ro | Secret từng nằm trong layer trước | Không copy secret; dùng BuildKit secret mount; thu hồi nếu đã lộ |
| Không đọc được `Dockerfile` sau `COPY . .` | Tệp Dockerfile bị loại khỏi context bằng ignore | Docker vẫn dùng nó để build nhưng không cho COPY vào image |
| Build context trong log nhỏ hơn tổng thư mục host | Builder đã ignore, cache hoặc truyền dữ liệu theo nhu cầu | Không dùng số byte đơn lẻ để chứng minh an toàn |
| Một số mẫu glob hoạt động khác kỳ vọng | Khác biệt `*` với `**`, path root hoặc thứ tự `!` | Đọc mẫu theo từng đường dẫn cụ thể và build test với file giả lập |

### 10.1. Quy trình kiểm tra khi nghi ngờ ignore sai

1. **Xác định đúng build context và Dockerfile**: đọc nguyên lệnh `docker build -f ... CONTEXT`, không suy từ vị trí file Dockerfile.
2. **Xác định file ignore thực sự có hiệu lực**: file `.dockerignore` ở gốc context hay file riêng `<Dockerfile-name>.dockerignore`?
3. **Liệt kê các mẫu theo thứ tự**; với tệp nghi vấn, xem từng dòng có khớp không; dòng khớp **cuối cùng** là quan trọng.
4. **Phân biệt root và nested paths**: `*.pem` khác `**/*.pem`; `node_modules` khác `**/node_modules`.
5. **Thử bằng tệp giả lập không chứa bí mật** và Dockerfile test có `COPY . .` kèm các lệnh `test -e`/ `test ! -e`.
6. **Review Dockerfile production**: có `COPY . .`, `ARG` chứa secret, mount hoặc stage nào đưa dữ liệu ngoài ý muốn vào image không?
7. **Kiểm tra artifact và CI** bằng chính build target/context đang phát hành. Nếu phát hiện lộ secret thật, thực hiện ứng phó sự cố và xoay vòng secret.

## 11. Câu hỏi tự kiểm tra

1. **`.dockerignore` nằm ở đâu với `docker build -f docker/Dockerfile .`?** File mặc định ở gốc context `.`; nếu có ignore riêng cùng thư mục với Dockerfile, nó có thể được ưu tiên.
2. **`node_modules` có loại mọi thư mục cùng tên ở mọi độ sâu không?** Không nên giả định; dùng `**/node_modules` để diễn đạt tất cả độ sâu.
3. **`**/*.pem` khác `*.pem` như thế nào?** Mẫu có `**/` khớp file `.pem` tại gốc và các thư mục con; mẫu còn lại nhắm ở gốc theo ví dụ.
4. **Nếu cùng tệp khớp ba dòng, dòng nào quyết định?** Dòng matching cuối cùng, gồm cả ngoại lệ `!`.
5. **Tại sao `.gitignore` không đủ bảo vệ secret khỏi Docker build?** Nó điều khiển Git, không tự lọc build context.
6. **`COPY . .` có thể đưa `.env` vào image khi `.dockerignore` thiếu quy tắc phù hợp không?** Có, nếu file nằm trong context và không bị loại.
7. **Vì sao `COPY private.key` rồi `RUN rm private.key` nguy hiểm?** Byte secret có thể vẫn tồn tại trong layer image cũ.
8. **Khi build cần credential, nên dùng gì thay `ARG TOKEN`?** BuildKit secret mount/SSH mount phù hợp, kiểm soát mã build và quyền truy cập builder.
9. **Một Dockerfile-specific ignore file có tự cộng gộp tất cả rule từ file gốc không?** Không được mặc định như vậy; file riêng được ưu tiên.
10. **Build context nhỏ có chứng minh không có secret không?** Không. Cần kiểm tra rule, tệp thực tế, Dockerfile, artifact và các kênh cấp secret.

## Tài liệu tham khảo

- [Docker Docs – Build context và .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files): vị trí file, glob, `**`, `!`, thứ tự mẫu và ignore riêng cho Dockerfile.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `ADD`, build context và các chỉ thị build.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mount, SSH mount và credential cho Git context.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): vì sao `ARG`/`ENV` không thích hợp cho secret.
- [Docker Docs – Optimize cache usage](https://docs.docker.com/build/cache/optimize/): tổ chức context và các lớp build để giảm invalidation.
- [moby/patternmatcher](https://github.com/moby/patternmatcher): mã nguồn xử lý mẫu ignore của Docker, hữu ích khi cần xác minh trường hợp biên.

**Mô hình ghi nhớ:** **Context quyết định builder được nhìn thấy những tệp nào**, `.dockerignore` quyết định **tệp nào bị loại trước khi cung cấp context**, `COPY` quyết định **tệp nào được đưa vào image**, còn **BuildKit secret mount** cung cấp credential theo kênh riêng khi thực sự cần. Hãy luôn xác định đúng gốc context, hiểu `*` và `**`, kiểm tra thứ tự `!`, rà soát cả ignore file riêng từng Dockerfile và kiểm chứng bằng **tệp giả lập không nhạy cảm** trước khi sử dụng trong CI/CD.
