# Build lỗi do context, đường dẫn COPY hoặc tệp bị dockerignore loại bỏ

> **Chương:** Chẩn đoán các lỗi container thường gặp

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Quá trình build image bắt đầu bằng việc gửi một build context cho Docker builder. Dockerfile mô tả cách dùng các tệp trong context để tạo image. Nếu chọn sai context, viết sai đường dẫn **COPY** hoặc vô tình loại tệp bằng **.dockerignore**, build có thể thất bại dù tệp vẫn tồn tại trên máy phát triển.

Các lỗi thường gặp gồm **COPY failed: file not found**, **failed to calculate checksum**, **not found** hoặc lỗi không tìm thấy tệp trong BuildKit. Cách chẩn đoán hiệu quả là xác định context root, kiểm tra đường dẫn nguồn được tính từ context, xem quy tắc ignore và xác minh lệnh build đang dùng đúng Dockerfile cùng thư mục dự án.

## 1. Build context là gì?

Build context là tập hợp tệp và thư mục mà Docker client hoặc builder được phép sử dụng làm đầu vào cho quá trình build. Với lệnh:

```bash
docker build -t orders-api:dev .
```

Dấu chấm cuối lệnh biểu thị thư mục hiện tại là build context. Docker áp dụng quy tắc .dockerignore rồi cung cấp những tệp còn lại cho builder.

Ví dụ cấu trúc dự án:

```text
orders-api/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
│   ├── index.js
│   └── routes/
└── config/
    └── default.json
```

Nếu chạy lệnh build tại thư mục orders-api:

```bash
cd orders-api
docker build -t orders-api:dev .
```

thì orders-api là context root. Dockerfile có thể sử dụng package.json, src/ và config/ thông qua lệnh COPY, miễn là các đường dẫn không bị ignore.

Context có thể là thư mục cục bộ, URL Git repository, archive, named context hoặc một nguồn đầu vào khác được builder hỗ trợ. Bài này tập trung vào local directory context vì đây là trường hợp phổ biến khi COPY không tìm thấy tệp.

### 1.1. Context root quyết định phạm vi COPY

Đường dẫn nguồn của COPY được phân giải tương đối với context root, không phải tương đối với vị trí Dockerfile và cũng không phải đơn giản là thư mục terminal đang đứng.

Giả sử:

```text
repository/
├── Dockerfile
├── docker/
│   └── production.Dockerfile
└── app/
    ├── package.json
    └── src/
```

Nếu chạy:

```bash
docker build -f docker/production.Dockerfile .
```

Dockerfile được lấy từ docker/production.Dockerfile, nhưng context vẫn là thư mục repository/ do dấu chấm ở cuối lệnh. Vì vậy, COPY app/package.json /app/ tìm tệp tại repository/app/package.json.

Ngược lại, nếu chuyển terminal vào repository/docker rồi chạy:

```bash
docker build -f production.Dockerfile .
```

context trở thành repository/docker. Khi đó COPY app/package.json /app/ tìm trong repository/docker/app/package.json và có thể thất bại.

Hãy đọc lệnh build từ cuối lên: đối số context cuối cùng cho biết builder nhận thư mục nào. Tùy chọn -f chỉ định Dockerfile; nó không tự thay đổi context.

## 2. Phân biệt vị trí Dockerfile và build context

Cú pháp cơ bản:

```bash
docker build [OPTIONS] PATH
```

- PATH là build context.
- -f hoặc --file chỉ định Dockerfile.
- Đường dẫn nguồn trong COPY được tính từ context root.
- Đường dẫn đích trong COPY được tính trong filesystem của image hoặc stage hiện tại.

Ví dụ Dockerfile nằm trong thư mục docker/, còn mã nguồn ở thư mục cha:

```text
project/
├── docker/
│   └── Dockerfile
├── src/
├── package.json
└── package-lock.json
```

Cách build đúng nếu Dockerfile cần truy cập src/ và package.json:

```bash
docker build -f docker/Dockerfile -t project-app:dev .
```

Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
CMD ["node", "src/index.js"]
```

Nếu chạy build với context là docker/:

```bash
docker build -f Dockerfile -t project-app:dev .
```

thì COPY package.json tìm tệp bên trong project/docker/. Nếu manifest nằm ở project/, builder không thể truy cập tệp đó qua context hiện tại.

Cách sửa là chạy lệnh từ thư mục project và dùng -f docker/Dockerfile, hoặc tổ chức lại context sao cho các tệp cần thiết nằm trong phạm vi build hợp lệ. Không dùng ../package.json với kỳ vọng truy cập ra ngoài context. Docker chuẩn hóa đường dẫn nguồn và không cho phép COPY đọc tùy ý tệp bên ngoài build context.

## 3. Cách đọc đường dẫn COPY

Cú pháp thường gặp:

```dockerfile
COPY [OPTIONS] <src>... <dest>
```

src là đường dẫn hoặc pattern nguồn trong build context, trừ khi dùng --from để lấy dữ liệu từ stage, image hoặc named context. dest là vị trí trong filesystem của stage hiện tại.

Ví dụ:

```dockerfile
WORKDIR /app
COPY package.json ./
COPY src/ ./src/
COPY config/default.json /etc/orders/default.json
```

Nếu context root là thư mục dự án, các nguồn tương ứng là package.json tại root, thư mục src/ tại root và tệp config/default.json tại root.

WORKDIR /app ảnh hưởng cách diễn giải đường dẫn đích tương đối, không làm thay đổi context root hoặc cách tìm nguồn.

### 3.1. Đường dẫn tương đối và dấu gạch chéo

Đường dẫn nguồn thường được viết tương đối từ context root:

```dockerfile
COPY ./src ./src
COPY config/default.json /app/config.json
```

Dùng dấu phân cách / trong Dockerfile để giữ cấu hình nhất quán giữa Windows, macOS và Linux. Không viết đường dẫn nguồn theo ổ đĩa Windows như C:\project\src trong Dockerfile.

Docker xử lý đường dẫn nguồn theo quy tắc của build context và chuẩn hóa một số thành phần đường dẫn. Không dựa vào ../ để đọc tệp bên ngoài context. Nếu tệp cần copy nằm ở thư mục cha, hãy chọn context root phù hợp.

### 3.2. COPY một tệp và COPY một thư mục

Copy một tệp:

```dockerfile
COPY package.json /app/package.json
```

Copy nội dung thư mục:

```dockerfile
COPY src/ /app/src/
```

Nếu nguồn là thư mục, nội dung của thư mục được copy vào đích theo semantics của COPY. Dùng đường dẫn đích rõ ràng để tránh nhầm giữa việc tạo thư mục đích và đặt nội dung vào một vị trí khác.

Nếu cần giữ cấu trúc:

```dockerfile
COPY config/ /app/config/
```

Nếu cần copy một tệp cụ thể, kiểm tra tên và chữ hoa/chữ thường:

```dockerfile
COPY src/index.js /app/index.js
```

Trên filesystem Linux trong builder, Index.js và index.js là hai tên khác nhau. Dự án build thành công trên filesystem không phân biệt hoa thường vẫn có thể thất bại trong Linux builder khi tên tệp không khớp chính xác.

### 3.3. COPY nhiều nguồn và wildcard

Có thể copy nhiều tệp vào một thư mục đích:

```dockerfile
COPY package.json package-lock.json /app/
```

Khi có nhiều nguồn, đích phải là thư mục. Nếu một nguồn bị thiếu hoặc bị ignore, toàn bộ instruction có thể thất bại.

Dùng wildcard:

```dockerfile
COPY *.json /app/
```

Pattern được áp dụng trong phạm vi context. Nếu cần copy nhiều tệp có tên cụ thể, cân nhắc liệt kê tường minh để dễ review và tránh vô tình đưa tệp không mong muốn vào image. Đừng giả định wildcard đơn giản tự đi sâu qua mọi cấp thư mục.

## 4. Các thông báo lỗi thường gặp

Thông báo chính xác phụ thuộc builder và phiên bản Docker, nhưng có thể nhóm theo nguyên nhân:

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| COPY failed: file not found | Sai context hoặc sai đường dẫn nguồn | Context argument và vị trí tệp |
| failed to calculate checksum | Builder không tìm thấy nguồn hoặc không thể lập checksum | Tên tệp, ignore rules, quyền truy cập |
| not found trong BuildKit | Nguồn không có trong context được gửi | Lệnh build, .dockerignore, tên tệp |
| Build không thấy thư mục mong đợi | Context root quá sâu hoặc quá hẹp | Đối số cuối của docker build |
| Chỉ thiếu một vài tệp | Pattern .dockerignore loại một phần đầu vào | Quy tắc ignore và ngoại lệ ! |
| Build local được nhưng CI lỗi | CI chạy từ working directory hoặc context khác | Script pipeline và working directory |
| Tệp có ở host nhưng không vào image | Tệp không thuộc context hoặc bị ignore | Context và danh sách tệp được gửi |
| COPY từ stage khác lỗi | Sai tên stage hoặc đường dẫn trong stage nguồn | FROM ... AS và COPY --from |

Không nên bắt đầu bằng cách xóa cache ngay lập tức. Build cache không thể làm một tệp nằm ngoài context xuất hiện trở lại, cũng không thể đưa một tệp bị .dockerignore loại bỏ vào context.

## 5. .dockerignore hoạt động như thế nào?

.dockerignore là tệp đặt ở context root để loại các tệp hoặc thư mục không cần gửi cho builder. Việc lọc này giúp giảm kích thước build context, giảm thời gian truyền, tránh đưa file tạm hoặc dependency cục bộ không cần thiết vào image, đồng thời giảm nguy cơ gửi secret hoặc dữ liệu nhạy cảm cho builder.

Ví dụ:

```text
project/
├── Dockerfile
├── .dockerignore
├── .env
├── node_modules/
├── .git/
├── package.json
├── package-lock.json
└── src/
```

Nội dung .dockerignore:

```gitignore
.git
node_modules
.env
*.log
dist
coverage
```

Khi build với context là project/, các đường dẫn khớp quy tắc sẽ bị loại khỏi context. Nếu Dockerfile có:

```dockerfile
COPY .env /app/.env
```

instruction sẽ không tìm thấy .env, dù tệp vẫn tồn tại trên máy host. Đây có thể là hành vi bảo vệ có chủ đích. Nếu ứng dụng cần cấu hình runtime, hãy truyền cấu hình bằng environment hoặc secret mount phù hợp khi chạy container thay vì copy file secret vào image.

### 5.1. Vị trí của .dockerignore

Với local directory context, .dockerignore mặc định nằm ở context root.

Ví dụ:

```text
project/
├── .dockerignore
├── Dockerfile
└── src/
```

Nếu build:

```bash
docker build -f Dockerfile .
```

thì Docker sử dụng project/.dockerignore.

Nếu Dockerfile ở thư mục con và dùng context root ở thư mục cha:

```text
project/
├── .dockerignore
├── docker/
│   └── production.Dockerfile
└── src/
```

lệnh:

```bash
docker build -f docker/production.Dockerfile .
```

vẫn dùng .dockerignore ở project/.

Docker hỗ trợ tệp ignore riêng theo Dockerfile, thường có tên dạng Dockerfile.dockerignore đặt cạnh Dockerfile tương ứng. Khi tồn tại, tệp ignore riêng đó được ưu tiên cho lần build dùng Dockerfile tương ứng. Ví dụ:

```text
project/
├── .dockerignore
├── Dockerfile
├── Dockerfile.dockerignore
└── docker/
    ├── production.Dockerfile
    └── production.Dockerfile.dockerignore
```

Khi build production.Dockerfile, builder có thể dùng production.Dockerfile.dockerignore để lọc context cho Dockerfile đó. Kiểm tra đúng tệp ignore đang có hiệu lực trước khi sửa quy tắc.

### 5.2. Pattern và ngoại lệ

Ví dụ quy tắc:

```gitignore
*.md
!README.md
docs/private/
!docs/private/guide.md
```

Dấu ! tạo ngoại lệ cho đường dẫn trước đó đã bị ignore, tùy theo thứ tự và cách pattern áp dụng. Quy tắc khớp sau cùng quyết định trạng thái ignore của một đường dẫn. Khi dùng ngoại lệ cho tệp nằm trong thư mục bị ignore, cần bảo đảm thư mục cha cũng được giữ lại để builder có thể truy cập tệp đó.

Ví dụ dễ kiểm soát:

```gitignore
docs/*
!docs/README.md
```

Mẫu ** có thể dùng để khớp nhiều cấp thư mục trong các pattern ignore được Docker hỗ trợ. Với quy tắc phức tạp, hãy kiểm tra tài liệu pattern matching của Docker. Tránh viết pattern quá rộng như * nếu chưa hiểu tác động tới toàn bộ context.

### 5.3. Không ignore Dockerfile hoặc ignore file

Docker cần đọc Dockerfile và tệp ignore để thực hiện build. Một số tệp điều khiển này được xử lý đặc biệt ngay cả khi pattern ignore khớp, nhưng không nên dựa vào hành vi đó để tổ chức context. Hãy giữ Dockerfile và ignore file ở vị trí rõ ràng, kiểm tra đúng đường dẫn -f và context root.

## 6. Quy trình chẩn đoán có hệ thống

Khi COPY thất bại, kiểm tra theo thứ tự:

1. Đọc nguyên văn lệnh docker build hoặc lệnh build trong pipeline.
2. Xác định đối số context ở cuối lệnh.
3. Xác định Dockerfile thực tế được chọn bởi -f.
4. Tính đường dẫn nguồn COPY tương đối từ context root.
5. Kiểm tra tệp có tồn tại và tên có đúng chữ hoa/chữ thường không.
6. Kiểm tra .dockerignore ở context root.
7. Kiểm tra Dockerfile-specific ignore file nếu có.
8. Kiểm tra pattern glob, thư mục cha và ngoại lệ !.
9. Xác minh builder đang dùng local context, Git context hay named context.
10. Chạy lại build với context và Dockerfile đã xác định rõ.

Không chỉnh COPY thành COPY ../... để vượt context. Hãy sửa context hoặc chuyển tệp cần thiết vào phạm vi build hợp lệ.

### 6.1. Xác minh context bằng cách liệt kê tệp

Trên Linux/macOS:

```bash
pwd
find . -maxdepth 3 -type f -print
cat .dockerignore
```

Trên PowerShell:

```powershell
Get-Location
Get-ChildItem -Force
Get-ChildItem -Recurse -File | Select-Object -ExpandProperty FullName
Get-Content .dockerignore
```

Các lệnh này giúp kiểm tra working directory và tệp hiện diện trên host. Nếu thư mục lớn, giới hạn độ sâu hoặc lọc theo tên cần tìm để tránh liệt kê toàn bộ dependency và build output.

Ví dụ tìm file manifest:

```powershell
Get-ChildItem -Path . -Filter package.json -Recurse -File
```

Kết quả trên host chưa chứng minh tệp có trong context. Cần đối chiếu đường dẫn tương đối từ context root và quy tắc ignore.

### 6.2. Kiểm tra chính xác đường dẫn COPY

Giả sử context root là project/ và Dockerfile có:

```dockerfile
COPY app/package.json /app/
COPY app/src/ /app/src/
```

Thì trên host phải có:

```text
project/
└── app/
    ├── package.json
    └── src/
```

Nếu cấu trúc thực tế là:

```text
project/
├── package.json
└── src/
```

thì sửa Dockerfile thành:

```dockerfile
COPY package.json /app/
COPY src/ /app/src/
```

Hoặc thay context root cho phù hợp với cấu trúc mong muốn. Chọn một cách nhất quán và ghi rõ trong tài liệu build để local và CI dùng cùng một lệnh.

### 6.3. Dùng build output để xác định giai đoạn lỗi

BuildKit thường hiển thị từng instruction và bước load context. Đọc các dòng gần lỗi:

- load build definition: builder đã tìm thấy Dockerfile chưa?
- load .dockerignore: ignore file nào được đọc?
- load build context: context nào đang được gửi và dung lượng bao nhiêu?
- COPY ...: instruction cụ thể nào thất bại?
- failed to calculate checksum: nguồn nào không thể được tìm hoặc đọc?

Có thể bật plain progress:

```bash
docker build --progress=plain -f Dockerfile -t app:debug .
```

Nếu dùng buildx:

```bash
docker buildx build --progress=plain \
  -f Dockerfile \
  -t app:debug .
```

Plain progress giúp lưu log CI dễ đọc và tìm instruction thất bại. Nó không tự hiển thị toàn bộ tệp đã được gửi nếu builder đã lọc theo ignore rules.

## 7. Các trường hợp COPY đặc biệt

### 7.1. COPY --from lấy dữ liệu từ stage khác

Không phải mọi COPY đều lấy nguồn từ build context. Với --from, nguồn được lấy từ filesystem của build stage, image hoặc named context đã khai báo.

Ví dụ multi-stage build:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /src/dist/ /usr/share/nginx/html/
```

Trong instruction cuối, /src/dist/ là đường dẫn bên trong stage build, không phải đường dẫn trên host. Nếu lỗi ở COPY --from=build, kiểm tra:

- Tên stage trong FROM ... AS build có khớp không.
- Build stage có thực sự tạo ra thư mục dist/ không.
- Output directory của công cụ build có đúng là /src/dist/ không.
- Lệnh build trước đó có thành công không.

Đừng tìm /src/dist/ trên máy host khi nguồn của COPY --from nằm trong stage.

### 7.2. COPY từ named context

BuildKit cho phép khai báo named context và tham chiếu bằng COPY --from=<name>. Khi đó phải bảo đảm tên context trong lệnh build khớp với tên trong Dockerfile.

Ví dụ:

```bash
docker buildx build \
  --build-context shared=../shared-assets \
  -f Dockerfile \
  .
```

Dockerfile:

```dockerfile
FROM alpine:3.20
COPY --from=shared /certs/ca.pem /etc/ssl/certs/ca.pem
```

Ở ví dụ này, shared là named context riêng. Đây là cơ chế có chủ đích để chia sẻ đầu vào ngoài context chính. Không dùng COPY ../shared-assets/... như một cách thay thế.

### 7.3. Tệp được tạo trong bước RUN không phải nguồn context

Ví dụ:

```dockerfile
RUN npm run build
COPY dist/ /usr/share/nginx/html/
```

Instruction COPY dist/ ... ở cùng stage tìm dist/ trong build context, không tự lấy thư mục được tạo bởi lệnh RUN trước đó. Nếu muốn copy output được tạo trong stage, dùng COPY --from=<stage> từ một stage đã tạo output.

Ví dụ đúng với multi-stage:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

## 8. Cách thiết kế .dockerignore an toàn

Một .dockerignore tốt nên loại bỏ dữ liệu không cần cho build, nhưng vẫn giữ đủ source và dependency manifest.

Ví dụ cho Node.js:

```gitignore
.git
.gitignore
node_modules
npm-debug.log*
.env
.env.*
!.env.example
coverage
dist
*.log
.DS_Store
```

Lưu ý:

- Không đưa .env chứa secret vào context nếu Dockerfile không cần nó.
- Giữ manifest và lockfile nếu build cần cài dependency.
- dist/ chỉ nên ignore nếu image build tạo lại thư mục này; nếu build cần copy artifact dist/ có sẵn, không được loại bỏ.
- node_modules/ thường nên ignore để tránh đưa dependency từ host vào Linux image.
- Không ignore src/, package.json hoặc lockfile khi Dockerfile cần chúng.
- .env.example có thể giữ lại nếu chỉ chứa giá trị mẫu không nhạy cảm.

Ví dụ cho dự án Python:

```gitignore
.git
.venv
__pycache__
*.py[cod]
.pytest_cache
.mypy_cache
.env
.env.*
!.env.example
dist
build
*.log
```

Ví dụ cho dự án Java:

```gitignore
.git
.gradle
.idea
*.iml
build
target
*.log
.env
```

Điều chỉnh danh sách theo cách build thực tế. Nếu pipeline copy artifact đã compile từ host, không ignore thư mục output đó. Nếu Dockerfile compile bên trong build stage, có thể ignore output cục bộ để tránh dùng nhầm artifact cũ.

## 9. Lỗi do đường dẫn và tên tệp

### 9.1. Sai chữ hoa/chữ thường

Ví dụ trên host:

```text
src/
└── Index.js
```

Dockerfile:

```dockerfile
COPY src/index.js /app/index.js
```

Builder Linux không tìm thấy src/index.js vì tệp thực tế tên Index.js. Đổi Dockerfile hoặc tên tệp để khớp chính xác. Không phụ thuộc filesystem của máy developer để xác định tính hợp lệ của tên.

### 9.2. Sai phần mở rộng hoặc tên file

Các trường hợp dễ gặp:

- package-lock.json bị ghi nhầm thành package.lock.json.
- requirements.txt được tạo ở thư mục con nhưng COPY tìm ở root.
- File có phần mở rộng kép như config.yaml.txt.
- Tên file chứa khoảng trắng nhưng được viết không đúng trong JSON form.
- Script CI tạo artifact sau bước build nhưng Docker build chạy trước bước đó.

Kiểm tra tên chính xác bằng lệnh liệt kê tệp thay vì chỉ nhìn tên hiển thị trong IDE.

### 9.3. Glob không khớp

Ví dụ:

```dockerfile
COPY config/*.yaml /app/config/
```

Nếu thư mục chỉ có tệp .yml, pattern *.yaml không khớp. Kiểm tra phần mở rộng và dùng pattern phù hợp. Khi cần copy các tệp ở nhiều cấp, chọn pattern được Docker hỗ trợ hoặc liệt kê thư mục rõ ràng.

### 9.4. Quyền đọc và symlink

Builder cần đọc được tệp thuộc context. Kiểm tra quyền truy cập, symlink hỏng hoặc đường dẫn symlink trỏ tới vị trí không nằm trong context. Không dùng symlink để cố truy cập tùy ý dữ liệu bên ngoài context. Với build trên Windows, WSL hoặc remote builder, quyền và cách xử lý symlink có thể khác môi trường local.

## 10. Phân biệt lỗi COPY với lỗi ADD

COPY và ADD đều đưa nội dung vào image nhưng có semantics khác nhau. ADD hỗ trợ một số hành vi bổ sung như giải nén local tar archive và lấy nguồn URL theo các quy tắc của builder. Đối với copy file hoặc thư mục thông thường từ context, ưu tiên COPY vì ý nghĩa rõ ràng.

Nếu lỗi do context hoặc .dockerignore, đổi COPY thành ADD thường không giải quyết được. Cả hai instruction khi lấy nguồn local đều bị giới hạn bởi context và ignore rules. Chẩn đoán nguồn trước khi thay instruction.

## 11. Ví dụ thực tế: sửa lỗi COPY trong dự án Node.js

Giả sử dự án:

```text
orders-api/
├── docker/
│   └── Dockerfile
├── package.json
├── package-lock.json
├── .dockerignore
└── src/
    └── index.js
```

Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
CMD ["node", "src/index.js"]
```

.dockerignore:

```gitignore
.git
node_modules
.env
*.log
```

Lệnh build đúng:

```bash
cd orders-api
docker build -f docker/Dockerfile -t orders-api:dev .
```

Context là orders-api/, do đó Dockerfile ở thư mục docker/ vẫn có thể copy package.json, package-lock.json và src/ từ root.

Nếu chạy:

```bash
cd orders-api/docker
docker build -f Dockerfile -t orders-api:wrong .
```

context trở thành orders-api/docker/. Hai manifest và thư mục src/ không nằm trong context này, nên COPY thất bại. Sửa bằng cách chạy lệnh từ orders-api và dùng -f docker/Dockerfile.

Một lỗi khác: nếu .dockerignore chứa:

```gitignore
*.json
```

thì package.json và package-lock.json bị loại khỏi context. Khi đó lệnh build vẫn chọn đúng context nhưng COPY package.json ./ không tìm thấy nguồn.

Sửa quy tắc ignore để giữ manifest cần thiết:

```gitignore
*.json
!package.json
!package-lock.json
```

Kiểm tra các quy tắc khác và thứ tự pattern để chắc chắn tệp không bị loại lại bởi quy tắc phía sau.

## 12. Thực hành tái hiện và khắc phục lỗi

Bài lab tạo một dự án nhỏ để quan sát ba nguyên nhân: context sai, đường dẫn COPY sai và .dockerignore loại tệp.

### Bước 1: Tạo cấu trúc thư mục

```text
copy-lab/
├── docker/
│   └── Dockerfile
├── package.json
├── src/
│   └── index.js
└── .dockerignore
```

package.json:

```json
{
  "name": "copy-lab",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "start": "node src/index.js"
  }
}
```

src/index.js:

```javascript
console.log("Build context lab is ready");
```

docker/Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json ./
COPY src/ ./src/
CMD ["node", "src/index.js"]
```

.dockerignore ban đầu:

```gitignore
.git
node_modules
.env
```

### Bước 2: Build với context đúng

Từ thư mục copy-lab:

```bash
docker build -f docker/Dockerfile -t copy-lab:ok .
```

Build thành công vì context root chứa package.json và src/, còn Dockerfile được chọn từ thư mục docker/.

### Bước 3: Tái hiện lỗi do context quá hẹp

Chuyển vào copy-lab/docker và chạy:

```bash
docker build -f Dockerfile -t copy-lab:wrong-context .
```

Build có thể thất bại vì context chỉ là copy-lab/docker. Dockerfile không thể đọc package.json và src/ ở thư mục cha.

Khắc phục bằng cách quay về copy-lab rồi chạy:

```bash
docker build -f docker/Dockerfile -t copy-lab:fixed .
```

### Bước 4: Tái hiện lỗi do .dockerignore

Thêm quy tắc:

```gitignore
*.json
```

Sau đó build lại:

```bash
docker build -f docker/Dockerfile -t copy-lab:ignored .
```

package.json bị loại khỏi context, nên instruction COPY package.json ./ không thể tìm thấy nguồn.

Sửa .dockerignore:

```gitignore
.git
node_modules
.env
*.json
!package.json
```

Nếu cần lockfile, thêm ngoại lệ !package-lock.json. Build lại và xác nhận các tệp cần thiết được giữ trong context.

### Bước 5: Kiểm tra image và chạy thử

```bash
docker image inspect copy-lab:fixed
docker run --rm copy-lab:fixed
```

Output mong đợi:

```text
Build context lab is ready
```

Nếu build thành công nhưng container không chạy, đó là lỗi runtime hoặc command, cần chẩn đoán ở bước khác. Trong bài này, trọng tâm là chứng minh tệp đã đi vào image qua context và COPY.

## 13. Chẩn đoán lỗi trong CI/CD

Build trên máy cá nhân có thể thành công nhưng CI thất bại do pipeline chạy từ working directory khác hoặc truyền context khác.

Ví dụ:

```yaml
steps:
  - name: Build image
    run: docker build -f docker/Dockerfile -t orders-api:ci .
```

Lệnh chỉ đúng nếu working directory của step là thư mục gốc repository. Nếu pipeline đã chuyển vào docker, dấu chấm cuối lệnh sẽ đổi context thành thư mục docker.

Trong CI, kiểm tra:

- Working directory của job/step.
- Đối số context trong lệnh build.
- Đường dẫn Dockerfile được truyền cho -f.
- Tệp được checkout hoặc tạo trước bước build.
- File ignore có trong workspace và đúng vị trí.
- Submodule hoặc generated artifact đã được tải/tạo chưa.
- Build chạy trên Linux runner có phân biệt hoa thường không.
- Local build và CI có dùng cùng Dockerfile, context và build arguments không.

Ghi lại lệnh build thực tế và các dòng load .dockerignore, load build context cùng instruction thất bại. Nếu dùng action/plugin build image, xem cấu hình context và file của action đó; hai giá trị này thường độc lập.

Không khắc phục bằng cách thêm toàn bộ repository vào context một cách vô điều kiện. Điều đó có thể làm build chậm và gửi cả secret hoặc dữ liệu không cần thiết. Chọn context nhỏ nhất nhưng đủ các đầu vào hợp lệ.

## 14. Bảo mật và hiệu năng của build context

Build context không chỉ ảnh hưởng việc tìm tệp mà còn là ranh giới dữ liệu được gửi tới builder. Nếu context chứa .env, private key, credential cloud, thư mục .git, dữ liệu khách hàng hoặc artifact nội bộ, các tệp đó có thể bị truyền đến builder và có nguy cơ bị đưa vào image nếu Dockerfile copy rộng.

Dùng .dockerignore để loại bỏ nội dung không cần thiết:

```gitignore
.git
.env
.env.*
!.env.example
*.pem
*.key
node_modules
coverage
tmp
```

Các pattern trên chỉ là ví dụ. Nếu ứng dụng cần chứng thư hoặc key trong runtime, hãy cung cấp qua secret manager hoặc mount an toàn lúc chạy theo nền tảng triển khai. Không copy private key vào image chỉ để tránh lỗi COPY.

Context quá lớn còn làm tăng thời gian truyền và xử lý. Đặc biệt với remote builder hoặc CI, gửi node_modules, .git, build output cũ và file log có thể làm build chậm đáng kể. Chỉ giữ các đầu vào cần thiết cho Dockerfile.

## 15. Checklist trước khi kết luận lỗi build

Khi gặp lỗi COPY, hãy xác nhận:

- [ ] Đã đọc đầy đủ lệnh docker build hoặc cấu hình build action.
- [ ] Đã xác định đối số context cuối cùng.
- [ ] Đã xác định đúng Dockerfile qua -f.
- [ ] Đã tính đường dẫn nguồn tương đối từ context root.
- [ ] Tệp hoặc thư mục tồn tại với đúng tên và chữ hoa/chữ thường.
- [ ] Không dùng ../ để truy cập tệp ngoài context.
- [ ] Đã kiểm tra .dockerignore tại context root.
- [ ] Đã kiểm tra Dockerfile-specific ignore file nếu có.
- [ ] Đã kiểm tra wildcard và ngoại lệ !.
- [ ] Đã phân biệt COPY thông thường với COPY --from.
- [ ] Đã xác minh working directory và context của CI giống môi trường local.
- [ ] Đã đọc build log để xác định chính xác instruction thất bại.
- [ ] Đã kiểm tra context không chứa secret hoặc dữ liệu không cần thiết.
- [ ] Đã chạy lại build bằng đúng lệnh đã sửa và xác minh image tạo thành công.

## 16. Kết luận

Build context xác định tập hợp tệp mà Docker builder có thể truy cập. -f chọn Dockerfile, còn đối số context cuối lệnh quyết định phạm vi các đường dẫn nguồn trong COPY. Vì vậy, Dockerfile nằm ở thư mục con vẫn có thể copy tệp từ context root nếu lệnh build truyền đúng context.

Khi build lỗi, hãy kiểm tra context trước, sau đó đối chiếu đường dẫn COPY và các quy tắc .dockerignore. Tệp tồn tại trên host vẫn có thể không có trong context vì nằm ngoài thư mục được chọn hoặc bị ignore. Sau khi sửa, chạy lại cùng lệnh build, xác minh đúng Dockerfile/context và giữ .dockerignore đủ chặt để không gửi secret hay dữ liệu thừa cho builder.

