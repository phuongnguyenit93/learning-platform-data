# Sao chép tệp bằng COPY và lựa chọn trường hợp cần ADD

> **Chương:** Viết Dockerfile và cấu hình khởi chạy ứng dụng

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành đóng gói ứng dụng thành image, quản lý các layer, cấu hình runtime, filesystem, mạng, lưu trữ, tài nguyên và vòng đời triển khai. Một Dockerfile tốt cần đưa đúng tệp vào image, giữ build context gọn, tận dụng cache và kiểm soát quyền sở hữu cũng như quyền truy cập của tệp.

Hai lệnh thường dùng để đưa dữ liệu vào image là `COPY` và `ADD`. Cả hai đều có thể sao chép dữ liệu từ nguồn vào filesystem của image. `COPY` phù hợp với phần lớn thao tác sao chép thông thường. `ADD` có thêm một số khả năng như tự giải nén archive cục bộ và lấy dữ liệu từ nguồn từ xa trong những trường hợp builder hỗ trợ. Chọn đúng lệnh giúp Dockerfile dễ hiểu, dễ kiểm tra và có thể tái tạo ổn định.

## 1. COPY và ADD làm gì trong quá trình build?

Dockerfile được builder đọc theo thứ tự để tạo các layer image. Khi gặp lệnh `COPY` hoặc `ADD`, builder lấy dữ liệu từ nguồn được phép truy cập, đưa vào đường dẫn đích trong filesystem của image và tạo layer tương ứng.

Luồng khái quát:

```mermaid
flowchart TD
    A["Build context và các nguồn được phép"] --> B["Dockerfile: COPY hoặc ADD"]
    B --> C["Builder kiểm tra nguồn và tùy chọn"]
    C --> D["Đưa tệp vào filesystem image"]
    D --> E["Tạo layer image"]
    E --> F["Image dùng để tạo container"]
```

Cần phân biệt ba khái niệm:

- **Build context:** tập tệp và thư mục mà client gửi cho builder để build. Với lệnh build dùng dấu chấm, context thường là thư mục hiện tại.
- **Nguồn của lệnh:** đường dẫn hoặc nguồn dữ liệu được chỉ định trong `COPY` hay `ADD`. Nguồn cục bộ thông thường phải nằm trong build context.
- **Đường dẫn đích:** vị trí tệp hoặc thư mục sẽ xuất hiện trong filesystem của image.

Ví dụ:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY config.yaml /app/config.yaml
COPY scripts/ /app/scripts/
```

Khi build từ thư mục có `Dockerfile`, `config.yaml` và `scripts/`, hai lệnh sao chép tệp cấu hình và nội dung thư mục script vào image. Khi container được tạo từ image, ứng dụng có thể đọc các tệp đó tại đường dẫn đích.

## 2. Cú pháp cơ bản của COPY

Dạng shell thông dụng:

```dockerfile
COPY <src> <dest>
```

Dạng JSON:

```dockerfile
COPY ["<src>", "<dest>"]
```

Dạng JSON hữu ích khi tên tệp hoặc đường dẫn có dấu cách, vì mỗi đối số được phân tách rõ ràng và không cần xử lý theo quy tắc tách từ của shell.

Ví dụ sao chép một tệp:

```dockerfile
WORKDIR /app
COPY application.jar /app/application.jar
```

Ví dụ sao chép nhiều tệp vào một thư mục:

```dockerfile
COPY application.jar config.yaml /app/
```

Khi có nhiều nguồn, đích phải là thư mục. Có thể dùng ký tự đại diện:

```dockerfile
COPY *.jar /app/
COPY config/*.yaml /app/config/
```

Tên có dấu cách nên dùng dạng JSON:

```dockerfile
COPY ["release notes.txt", "/app/docs/release notes.txt"]
```

Đường dẫn nguồn cục bộ được tính từ gốc build context. Ví dụ, nếu chạy `docker build -f docker/Dockerfile .` từ thư mục dự án, thì context là thư mục hiện tại; nguồn `src/main.jar` được tính từ gốc context, không phải từ thư mục chứa Dockerfile.

Đường dẫn đích là đường dẫn trong filesystem image. Đích bắt đầu bằng dấu gạch chéo là đường dẫn tuyệt đối. Đích tương đối được tính từ `WORKDIR` hiện tại; nếu chưa có `WORKDIR`, đường dẫn tương đối bắt đầu từ thư mục gốc theo quy tắc của Dockerfile.

Ví dụ:

```dockerfile
WORKDIR /opt/service
COPY app.jar .
COPY config.yaml config/
```

Kết quả là `/opt/service/app.jar` và `/opt/service/config/config.yaml`. Khi đọc Dockerfile, hãy theo dõi `WORKDIR` tại vị trí lệnh sao chép để xác định đúng đích.

## 3. Nguồn COPY được phép và phạm vi build context

### 3.1. Sao chép từ build context

Với nguồn cục bộ, `COPY` lấy dữ liệu từ build context. Ví dụ:

```text
project/
├── Dockerfile
├── .dockerignore
├── app/
│   └── service.jar
├── config/
│   └── application.yaml
└── scripts/
    └── start.sh
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app/service.jar /app/service.jar
COPY config/application.yaml /app/config/application.yaml
COPY scripts/start.sh /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

Build từ thư mục `project/`:

```bash
docker build -t service-demo:1.0 .
```

Dấu chấm ở cuối lệnh xác định thư mục hiện tại là build context. Nguồn `app/service.jar` được tìm trong context đó.

Nguồn như `../shared/config.yaml` không cho phép Docker truy cập tùy ý ra ngoài context. Builder chuẩn hóa đường dẫn và không cung cấp các tệp nằm ngoài phạm vi context theo cách này. Nếu cần dùng dữ liệu ở thư mục khác, hãy chọn một build context phù hợp, tổ chức lại workspace hoặc sử dụng named build context mà builder hỗ trợ.

### 3.2. Dùng .dockerignore để giới hạn dữ liệu gửi vào builder

Tệp `.dockerignore` ở gốc build context loại trừ các tệp không cần thiết khỏi context. Điều này giúp giảm dữ liệu truyền, tăng tốc build và hạn chế vô tình đưa secret hoặc tệp cá nhân vào image.

Ví dụ:

```text
.git
.env
.env.*
node_modules
target
build
dist
*.log
*.tmp
Dockerfile.dev
```

Các mẫu trong `.dockerignore` cần được thiết kế theo cấu trúc dự án. Nếu loại trừ thư mục chứa artifact mà Dockerfile cần sao chép, lệnh `COPY` sẽ không tìm thấy nguồn. Vì vậy, hãy kiểm tra cả quy tắc ignore và đường dẫn nguồn khi build báo lỗi không tìm thấy tệp.

Không nên đưa mật khẩu, token, khóa riêng hoặc tệp cấu hình nhạy cảm vào build context nếu không cần. Nếu ứng dụng cần secret trong lúc build, hãy dùng cơ chế secret mount của BuildKit; tránh sao chép secret vào image hoặc ghi nó vào layer bằng lệnh build thông thường.

## 4. Sao chép từ build stage hoặc image khác

`COPY` không chỉ lấy dữ liệu từ build context. Tùy chọn `--from` cho phép sao chép từ một build stage, image hoặc named context mà builder hỗ trợ.

Ví dụ multi-stage build cho ứng dụng Java:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
COPY src/ src/
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/service.jar /app/service.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Ở đây:

1. Stage `build` nhận mã nguồn và biên dịch ứng dụng.
2. Stage cuối chỉ nhận artifact `service.jar` từ stage build.
3. Image cuối không cần chứa Maven, mã nguồn hoặc các tệp build trung gian.

Đường dẫn nguồn sau `--from` được tính từ gốc filesystem của stage hoặc image nguồn. Nó không được tính từ build context. Ví dụ `/workspace/target/service.jar` là đường dẫn bên trong stage `build`.

Có thể sao chép từ một image đã có:

```dockerfile
COPY --from=nginx:stable /etc/nginx/nginx.conf /tmp/nginx.conf
```

Với named build context, cú pháp `COPY --from=<name>` cũng cho phép lấy tệp từ context được khai báo khi gọi build. Cách khai báo context phụ thuộc công cụ build và phiên bản builder.

Khi dùng `--from`, hãy ghi rõ nguồn là stage, image hay context nào. Đặt tên stage bằng `AS build` hoặc `AS assets` giúp Dockerfile dễ đọc hơn việc dùng chỉ số stage.

## 5. Quyền sở hữu và quyền truy cập khi sao chép

Tệp được sao chép vào image có owner và permission. Nếu không chỉ định, hành vi mặc định thường tạo tệp với quyền sở hữu root trong image Linux và giữ các mode liên quan theo quy tắc của builder. Điều này có thể khiến ứng dụng chạy bằng user không đặc quyền không đọc hoặc ghi được tệp cần thiết.

### 5.1. Dùng --chown

Tùy chọn `--chown` đặt user và group sở hữu cho tệp hoặc thư mục được sao chép:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
RUN mkdir -p /app/data
COPY --chown=10001:10001 application.jar /app/application.jar
COPY --chown=10001:10001 config/ /app/config/
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/application.jar"]
```

Có thể dùng tên user/group nếu các tên đó tồn tại trong image đích; nếu không, dùng UID/GID số để tránh phụ thuộc vào việc phân giải tên. Với user namespace hoặc rootless runtime, UID/GID trong image còn có thể được ánh xạ khi chạy trên host.

### 5.2. Dùng --chmod

Tùy chọn `--chmod` đặt permission cho tệp được sao chép trong các builder hỗ trợ:

```dockerfile
COPY --chmod=0555 start.sh /usr/local/bin/start.sh
```

Ví dụ đầy đủ:

```dockerfile
FROM alpine:3.20
COPY --chmod=0555 start.sh /usr/local/bin/start.sh
ENTRYPOINT ["/usr/local/bin/start.sh"]
```

Permission `0555` cho phép owner, group và người dùng khác đọc, thực thi nhưng không ghi. Chọn mode theo chức năng thực tế: script cần chạy phải có bit execute; tệp cấu hình thường chỉ cần quyền đọc cho user ứng dụng. Không cấp quyền ghi rộng nếu ứng dụng không cần.

`--chown` và `--chmod` có thể kết hợp:

```dockerfile
COPY --chown=10001:10001 --chmod=0444 application.yaml /app/config/application.yaml
```

Hỗ trợ chi tiết và cú pháp của các tùy chọn có thể phụ thuộc Dockerfile frontend và builder. Nếu dùng cú pháp mới, nên khai báo phiên bản frontend phù hợp ở đầu Dockerfile và xác nhận builder của môi trường triển khai hỗ trợ.

## 6. ADD có thêm khả năng gì?

Dạng cơ bản:

```dockerfile
ADD <src> <dest>
```

`ADD` có thể thực hiện các trường hợp sao chép sau:

- Sao chép tệp và thư mục cục bộ từ build context như `COPY`.
- Tự giải nén một số archive cục bộ được nhận diện là định dạng tar vào đích.
- Lấy dữ liệu từ URL từ xa.
- Với builder hỗ trợ, lấy nội dung từ Git repository từ xa.

Những khả năng bổ sung này có thể tiện dụng, nhưng cũng khiến hành vi của Dockerfile ít hiển nhiên hơn nếu người đọc không biết nguồn đang là tệp cục bộ, archive hay tài nguyên từ xa.

Vì vậy, quy tắc dễ duy trì là dùng `COPY` cho thao tác sao chép thông thường và chỉ dùng `ADD` khi thực sự cần một tính năng riêng của nó.

## 7. Trường hợp ADD tự giải nén archive cục bộ

Một điểm khác biệt quan trọng của `ADD` là tự giải nén archive dạng tar cục bộ được nhận diện theo nội dung, chẳng hạn tar không nén, gzip, bzip2 hoặc xz.

Ví dụ cấu trúc nguồn:

```text
project/
├── Dockerfile
└── vendor.tar.gz
```

Dockerfile:

```dockerfile
FROM alpine:3.20
ADD vendor.tar.gz /opt/vendor/
```

Khi build, nội dung archive được giải nén vào `/opt/vendor/`. Thư mục đích được tạo nếu cần. Kết quả là các tệp bên trong archive xuất hiện trong image, thay vì chỉ có một tệp `vendor.tar.gz`.

Nếu dùng `COPY` cho cùng nguồn:

```dockerfile
COPY vendor.tar.gz /opt/vendor/
```

Docker chỉ sao chép archive như một tệp; nó không tự giải nén. Đây là lý do hợp lý để chọn `ADD` trong một số Dockerfile cần unpack archive cục bộ.

Cần phân biệt archive cục bộ với archive tải qua URL. `ADD` tải một tệp từ URL không tự động giải nén archive đó. Nếu nguồn URL trả về một file tar.gz, kết quả là file được tải vào đích. Muốn giải nén, hãy dùng lệnh giải nén riêng hoặc tải artifact theo quy trình có kiểm tra checksum.

Archive chỉ được tự giải nén khi builder nhận diện đó là định dạng tar được hỗ trợ. Một tệp ZIP không tự động được giải nén theo cơ chế này. Nếu cần giải nén ZIP, hãy dùng công cụ phù hợp trong một build step có kiểm soát.

## 8. Trường hợp ADD lấy dữ liệu từ URL hoặc Git

### 8.1. Tải một tệp qua URL

Ví dụ:

```dockerfile
FROM alpine:3.20
ADD https://example.org/releases/tool-1.0.0.tar.gz /tmp/tool.tar.gz
```

Lệnh này lấy nội dung URL và đặt tệp vào đường dẫn đích. Dù tên tệp kết thúc bằng `.tar.gz`, URL source không được tự động giải nén như archive cục bộ. Cần kiểm tra checksum và nguồn phát hành nếu artifact được dùng trong image production.

Với BuildKit, có thể khai báo checksum cho nguồn URL bằng tùy chọn `--checksum` trong các phiên bản hỗ trợ:

```dockerfile
ADD --checksum=sha256:<expected-digest> https://example.org/releases/tool-1.0.0.tar.gz /tmp/tool.tar.gz
```

Thay `<expected-digest>` bằng SHA-256 thực tế của artifact. Nếu nội dung tải về không khớp checksum, build sẽ thất bại. Cú pháp này cần Dockerfile frontend/builder hỗ trợ; hãy kiểm tra phiên bản đang sử dụng.

### 8.2. Lấy mã nguồn từ Git

Builder hỗ trợ Git source có thể dùng `ADD` để lấy một repository từ xa:

```dockerfile
FROM alpine:3.20
ADD https://github.com/example/project.git /src/
```

Với nguồn Git, builder lấy repository và đưa nội dung vào đường dẫn đích theo cơ chế của nó. Hành vi cụ thể như checkout revision, submodule và xác thực phụ thuộc builder cùng cú pháp URL được hỗ trợ. Để build có thể tái tạo, hãy cố định nguồn vào một commit hoặc revision cụ thể thay vì phụ thuộc nhánh có thể thay đổi.

Không nên dùng một nhánh mặc định luôn thay đổi cho image production nếu yêu cầu kết quả build có thể lặp lại. Cũng cần cân nhắc kích thước repository, lịch sử Git và dữ liệu không cần thiết; nếu chỉ cần một artifact đã phát hành, tải artifact có version và kiểm tra checksum thường rõ ràng hơn.

### 8.3. Khi cần xác thực hoặc kiểm soát tải xuống

Không đưa token hoặc mật khẩu vào URL, Dockerfile hay đối số build thông thường. Những giá trị đó có thể lưu trong lịch sử lệnh, metadata hoặc layer. Với nguồn riêng tư cần xác thực, cân nhắc:

- Tải artifact trước build bằng một bước CI có xác thực và kiểm tra checksum, sau đó đưa artifact vào build context.
- Dùng BuildKit secret mount cho thông tin xác thực cần thiết trong một build step.
- Dùng SSH mount của BuildKit khi truy cập Git qua SSH và builder hỗ trợ.
- Cấp quyền truy cập registry hoặc artifact store qua cơ chế xác thực của pipeline.

Nếu dùng `RUN` để tải file, cần đảm bảo secret chỉ được mount trong đúng bước và không được ghi vào filesystem image. Không sao chép file chứa thông tin xác thực vào image rồi xóa ở layer sau, vì dữ liệu có thể vẫn tồn tại trong layer trước.

## 9. So sánh COPY và ADD

| Khả năng | COPY | ADD |
|---|---|---|
| Sao chép tệp/thư mục từ build context | Có | Có |
| Sao chép từ build stage qua `--from` | Có | Không phải lựa chọn thông thường cho việc này |
| Tự giải nén archive tar cục bộ | Không | Có |
| Tải tệp từ URL | Không | Có, với builder hỗ trợ |
| Lấy Git repository từ xa | Không | Có, với builder hỗ trợ |
| Chọn owner bằng `--chown` | Có | Có |
| Chọn permission bằng `--chmod` | Có trong builder hỗ trợ | Có trong builder hỗ trợ |
| Mục đích dễ đọc nhất | Sao chép tệp rõ ràng | Dùng tính năng bổ sung của ADD khi cần |

Bảng trên mô tả cách dùng phổ biến. Các tùy chọn nâng cao và nguồn từ xa có thể phụ thuộc phiên bản Dockerfile frontend, BuildKit và builder đang chạy. Kiểm tra khả năng hỗ trợ của môi trường trước khi dùng cú pháp mới.

## 10. Ảnh hưởng đến cache và khả năng tái tạo image

`COPY` và `ADD` tạo layer trong quá trình build. Khi nguồn đầu vào thay đổi, builder có thể phải thực hiện lại lệnh sao chép và các layer phía sau. Vì vậy, thứ tự sao chép ảnh hưởng đến thời gian build.

Ví dụ chưa tối ưu:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
```

Mỗi khi một tệp bất kỳ trong context thay đổi, layer `COPY . .` có thể bị invalidation, kéo theo các bước cài dependency chạy lại.

Có thể tổ chức lại:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
COPY public/ ./public/
RUN npm run build
```

Các tệp quản lý dependency được sao chép trước. Khi chỉ sửa mã nguồn, layer cài dependency có thể được dùng lại nếu các đầu vào của nó không thay đổi. Chỉ sao chép các thư mục ứng dụng cần thiết cũng làm build context rõ ràng hơn.

Để build có thể tái tạo:

- Cố định version hoặc digest của base image.
- Dùng artifact có version rõ ràng; với tải URL, kiểm tra checksum.
- Cố định Git revision khi lấy nguồn Git.
- Tránh phụ thuộc vào dữ liệu thay đổi theo thời gian hoặc nhánh mặc định.
- Loại trừ tệp không cần thiết bằng `.dockerignore`.
- Tổ chức lệnh sao chép theo nhóm dependency và mã nguồn.

Cache giúp build nhanh hơn nhưng không phải bằng chứng rằng artifact đầu vào là đáng tin cậy. Nguồn, checksum, version và quyền truy cập vẫn cần được quản lý riêng.

## 11. Lựa chọn COPY hay ADD trong tình huống thực tế

Có thể dùng các quy tắc sau để lựa chọn:

**Dùng COPY khi:**

- Đưa mã nguồn, tệp cấu hình, script, chứng thư công khai hoặc artifact từ build context vào image.
- Sao chép kết quả từ build stage sang image runtime.
- Muốn người đọc thấy rõ rằng thao tác chỉ là sao chép.
- Cần kiểm soát quyền sở hữu hoặc permission bằng tùy chọn tương ứng.

**Dùng ADD khi:**

- Cần tự giải nén archive tar cục bộ vào filesystem image.
- Có lý do cụ thể để lấy URL hoặc Git source bằng cơ chế ADD của builder.
- Dockerfile khai báo rõ nguồn từ xa và có kiểm tra tính toàn vẹn, revision hoặc version phù hợp.

Không nên chọn `ADD` chỉ vì nó có nhiều khả năng hơn. Mỗi lệnh nên thể hiện đúng ý định của Dockerfile. Nếu mục tiêu là tải và giải nén một artifact, có thể dùng một build step tường minh với checksum và công cụ giải nén để người đọc thấy rõ từng thao tác.

## 12. Ví dụ tổng hợp: multi-stage build và archive

Giả sử ứng dụng web có mã nguồn, file cấu hình Nginx và một archive chứa tài nguyên tĩnh. Dockerfile sau minh họa cách dùng từng lệnh:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build

FROM nginx:alpine
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist/ /usr/share/nginx/html/
ADD assets/vendor.tar.gz /usr/share/nginx/html/vendor/

EXPOSE 80
```

Trong ví dụ:

- `COPY package.json package-lock.json` đưa manifest dependency vào trước để tận dụng cache.
- `COPY src/` và `COPY public/` đưa mã nguồn cần thiết vào stage build.
- `COPY --from=build` chuyển artifact đã build sang image runtime, không cần mang Node.js và công cụ build sang stage cuối.
- `COPY nginx/default.conf` đưa cấu hình Nginx vào image.
- `ADD assets/vendor.tar.gz` giải nén archive tar cục bộ vào thư mục tài nguyên.

Build image từ gốc dự án:

```bash
docker build -t web-demo:1.0 .
```

Có thể xem các layer sau khi build:

```bash
docker image history web-demo:1.0
```

Để kiểm tra nội dung filesystem mà không cần chạy dịch vụ, có thể tạo container tạm hoặc dùng công cụ inspect image phù hợp. Ví dụ chạy container rồi kiểm tra:

```bash
docker run --rm --entrypoint sh web-demo:1.0 -c 'ls -la /usr/share/nginx/html && ls -la /usr/share/nginx/html/vendor'
```

Lệnh kiểm tra trên ghi đè entrypoint mặc định bằng shell trong lần chạy tạm thời. Nó giúp xác nhận artifact đã được sao chép và archive đã được giải nén ở vị trí dự kiến.

## 13. Lỗi thường gặp và cách xử lý

**COPY báo không tìm thấy nguồn.** Kiểm tra đường dẫn tính từ gốc build context, tên chữ hoa/chữ thường, `.dockerignore` và context được truyền vào lệnh build. Thư mục chứa Dockerfile không nhất thiết là build context.

**COPY không thể truy cập tệp ở thư mục cha.** Đường dẫn nguồn bị giới hạn bởi build context. Chọn context bao phủ dữ liệu cần dùng hoặc khai báo named context nếu builder hỗ trợ.

**Tệp xuất hiện sai vị trí trong image.** Kiểm tra đường dẫn đích tuyệt đối/tương đối và `WORKDIR` đang có hiệu lực. Khi sao chép nhiều nguồn, đích phải là thư mục.

**Ứng dụng không đọc được tệp sau khi copy.** Kiểm tra owner và permission. Dùng `--chown` hoặc `--chmod` nếu phù hợp, rồi xác nhận user chạy ứng dụng có quyền cần thiết.

**ADD archive nhưng không được giải nén.** Xác nhận nguồn là archive tar cục bộ được hỗ trợ. Tệp ZIP không tự giải nén; archive tải qua URL cũng không được tự động unpack theo cơ chế archive cục bộ.

**ADD URL trả về nội dung không mong đợi.** Kiểm tra URL, redirect, phiên bản artifact và checksum. URL có thể trả về trang HTML lỗi thay vì file dự kiến. Với nguồn riêng tư, dùng cơ chế xác thực an toàn của builder hoặc tải artifact trước build.

**Build luôn tải lại hoặc kết quả thay đổi.** Kiểm tra nguồn từ xa, Git branch, tag image và checksum. Cố định version hoặc revision để giảm phụ thuộc vào trạng thái bên ngoài.

**Image chứa tệp không cần thiết hoặc secret.** Rà soát build context và `.dockerignore`. Không đưa `.env`, khóa riêng, token hoặc thư mục build cục bộ vào image nếu không có yêu cầu rõ ràng.

## 14. Kết luận

`COPY` là lựa chọn mặc định cho việc đưa tệp và thư mục từ build context hoặc từ build stage vào image. Nó thể hiện rõ ý định sao chép, hỗ trợ multi-stage build và các tùy chọn quản lý owner, permission trong builder tương ứng.

`ADD` phù hợp khi cần tính năng bổ sung như giải nén archive tar cục bộ hoặc lấy nguồn URL/Git trong builder hỗ trợ. Hãy kiểm tra tính toàn vẹn của dữ liệu từ xa, cố định version và tránh đưa thông tin xác thực vào image. Kết hợp lựa chọn lệnh phù hợp với build context gọn, `.dockerignore` và thứ tự sao chép hợp lý sẽ giúp image dễ bảo trì, build nhanh và có thể tái tạo.


