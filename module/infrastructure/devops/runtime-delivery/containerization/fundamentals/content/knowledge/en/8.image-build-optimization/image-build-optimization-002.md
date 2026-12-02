# Giới hạn build context bằng tệp dockerignore

Khi build image, Docker cần một build context: tập hợp dữ liệu mà builder được phép tham chiếu trong quá trình tạo image. Với build context là một thư mục cục bộ, Docker gửi nội dung cần thiết của thư mục đó đến builder; các chỉ thị như COPY, ADD và một số kiểu RUN mount có thể đọc dữ liệu từ context. Nếu thư mục chứa mã nguồn, dependency đã cài, file log, thư mục build cũ, dữ liệu cá nhân hoặc bí mật, việc gửi toàn bộ context sẽ làm tăng thời gian truyền, mở rộng phạm vi dữ liệu được cung cấp cho builder và có thể khiến cache kém ổn định.

Tệp **.dockerignore** xác định những đường dẫn cần loại khỏi build context. Một tệp ignore được tổ chức tốt giúp context nhỏ hơn, build nhanh hơn, giảm khả năng vô tình đưa dữ liệu không cần thiết vào quá trình build và làm cho các bước COPY có đầu vào rõ ràng hơn.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Giới hạn build context là một bước quan trọng trong tối ưu image, cache và chuỗi cung ứng phần mềm.

## 1. Build context là gì?

Build context là tập hợp file và thư mục mà lệnh build cung cấp cho builder. Với lệnh:

~~~bash
docker build -t example/orders:1.0 .
~~~

Dấu chấm cuối lệnh chỉ thư mục hiện tại làm build context. Dockerfile có thể tham chiếu các file trong context bằng COPY hoặc ADD, ví dụ:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong ví dụ, đường dẫn nguồn build/libs/orders.jar được tính tương đối từ gốc build context. Nếu file không nằm trong context hoặc đã bị loại bởi .dockerignore, bước COPY sẽ không tìm thấy file.

Build context không đồng nghĩa với thư mục chứa Dockerfile. Tham số cuối của lệnh build xác định context; tùy chọn -f chỉ định Dockerfile. Ví dụ:

~~~bash
docker build -f docker/production.Dockerfile -t example/orders:1.0 .
~~~

Lệnh trên dùng Dockerfile trong thư mục docker nhưng build context vẫn là thư mục hiện tại. Vì vậy, .dockerignore ở gốc context điều khiển các file được gửi từ thư mục hiện tại.

### 1.1. Builder cần context để làm gì?

Builder sử dụng context cho các thao tác cần đọc file đầu vào:

- COPY lấy file hoặc thư mục từ context vào filesystem của stage.
- ADD có thể lấy file từ context và có thêm một số hành vi riêng như giải nén archive cục bộ.
- RUN với bind mount của BuildKit có thể mount dữ liệu từ context vào môi trường chạy lệnh build.
- Các công cụ build trong Dockerfile có thể đọc source, manifest dependency, lockfile và tài nguyên được COPY vào stage.

Builder cũng cần nhận biết đầu vào để tính cache cho những bước phụ thuộc vào chúng. Context càng lớn thì việc chuẩn bị, truyền và xử lý dữ liệu càng có thể tốn thời gian và tài nguyên.

### 1.2. Context không phải nội dung cuối cùng của image

Không phải mọi file trong context đều tự động trở thành một phần của image. File chỉ được đưa vào filesystem của image khi Dockerfile hoặc quy trình build sử dụng nó, chẳng hạn qua COPY, ADD hoặc đầu ra của một lệnh RUN. Tuy nhiên, file vẫn có thể được gửi đến builder ngay cả khi cuối cùng không được copy vào image.

Do đó, giảm context có hai lợi ích khác nhau:

1. Giảm lượng dữ liệu builder cần tiếp nhận và xử lý.
2. Giảm nguy cơ một bước build vô tình đọc, copy hoặc ghi lại file không liên quan.

## 2. Tệp .dockerignore hoạt động như thế nào?

Tệp .dockerignore đặt tại gốc build context. Mỗi dòng khai báo một pattern dùng để loại một đường dẫn khỏi context. Docker đọc tệp này trước khi gửi context đến builder và áp dụng các quy tắc loại trừ cùng ngoại lệ.

Ví dụ một dự án Node.js:

~~~text
# Thư mục phụ thuộc được cài trên máy phát triển
node_modules
**/node_modules

# Kết quả build và kiểm thử
dist
coverage
.nyc_output

# Metadata Git và file tạm
.git
**/.git
*.log

# File môi trường và khóa riêng
.env
.env.*
*.pem
*.key
~~~

Trong ví dụ, builder không nhận các thư mục dependency đã cài cục bộ, kết quả build cũ, dữ liệu coverage, log, thư mục Git và các file môi trường nhạy cảm. Dockerfile vẫn có thể chạy npm ci trong quá trình build để cài dependency cần thiết từ lockfile được giữ lại trong context.

### 2.1. Vị trí và tên tệp

Với build context là thư mục cục bộ, tệp ignore mặc định có tên chính xác **.dockerignore** và nằm ở gốc thư mục context:

~~~text
orders-service/
├── .dockerignore
├── Dockerfile
├── package.json
├── package-lock.json
├── src/
└── test/
~~~

Không đặt .dockerignore trong thư mục con với kỳ vọng nó chỉ áp dụng cho thư mục con đó. Docker đọc tệp ignore tại gốc context. Các pattern trong tệp được diễn giải tương đối với gốc context.

Nếu dùng Git repository hoặc archive làm context, quy tắc vị trí được áp dụng theo gốc context mà builder nhận được. Hãy kiểm tra cấu trúc context thực tế thay vì giả định vị trí làm việc của terminal luôn là gốc.

### 2.2. Tệp ignore riêng cho từng Dockerfile

Khi dự án có nhiều Dockerfile với nhu cầu đầu vào khác nhau, có thể tạo tệp ignore riêng cho từng Dockerfile. Tên tệp được tạo bằng cách nối hậu tố .dockerignore vào tên Dockerfile và đặt cạnh Dockerfile đó.

Ví dụ:

~~~text
project/
├── .dockerignore
├── Dockerfile
├── Dockerfile.dockerignore
├── lint.Dockerfile
├── lint.Dockerfile.dockerignore
└── docker/
    ├── release.Dockerfile
    └── release.Dockerfile.dockerignore
~~~

Khi build bằng một Dockerfile có tệp ignore tương ứng, tệp ignore riêng đó được ưu tiên và dùng thay cho .dockerignore ở gốc context. Ví dụ, build với tùy chọn -f docker/release.Dockerfile sẽ dùng docker/release.Dockerfile.dockerignore nếu tệp này tồn tại. Nó không chỉ bổ sung các dòng vào tệp ignore gốc.

Điều này hữu ích khi:

- Build runtime image chỉ cần source và artifact sản xuất.
- Build lint hoặc test cần thêm thư mục test, fixture và cấu hình kiểm tra.
- Build tài liệu cần các file Markdown và công cụ sinh tài liệu nhưng không cần dependency runtime.

Vì tệp ignore riêng có thể thay thế quy tắc chung, hãy bảo đảm nó vẫn loại những dữ liệu nhạy cảm hoặc không cần thiết đối với Dockerfile đó.

## 3. Cú pháp pattern trong .dockerignore

Mỗi dòng không trống thường là một pattern. Docker chuẩn hóa đường dẫn, loại bỏ dấu chấm và dấu gạch chéo đầu/cuối theo quy tắc của nó, rồi so khớp đường dẫn tương đối với gốc context.

Một số dạng pattern thường dùng:

| Pattern | Ý nghĩa khái quát |
|---|---|
| node_modules | Loại đường dẫn khớp tên node_modules theo quy tắc pattern |
| *.log | Loại file có tên kết thúc bằng .log ở phạm vi khớp |
| temp/ | Dấu gạch chéo cuối không tạo ra một ngữ nghĩa riêng; pattern được chuẩn hóa |
| **/*.tmp | Loại file .tmp ở nhiều cấp thư mục |
| build | Loại đường dẫn có tên build theo quy tắc so khớp |
| !README.md | Ngoại lệ: giữ lại README.md nếu pattern này là quy tắc cuối cùng khớp với nó |

Docker dùng quy tắc so khớp dựa trên kiểu pattern của Go, cùng phần mở rộng ** để khớp qua nhiều cấp thư mục. Dấu ** có thể đại diện cho không hoặc nhiều thư mục. Dấu * khớp một phần tên trong một thành phần đường dẫn; ? khớp một ký tự; các lớp ký tự trong ngoặc vuông có thể được dùng theo cú pháp pattern tương ứng.

### 3.1. Pattern theo đường dẫn tương đối

Các pattern được xét từ gốc context, không phải từ thư mục chứa Dockerfile. Ví dụ:

~~~text
logs/
src/generated/
config/local.yaml
~~~

Các dòng trên loại thư mục logs, thư mục src/generated và file config/local.yaml trong context. Nếu dự án có nhiều thư mục con cùng tên cần loại, dùng pattern phù hợp như **/logs hoặc **/node_modules.

Dấu gạch chéo đầu hoặc cuối thường được chuẩn hóa và không tạo thêm ý nghĩa đặc biệt. Việc viết logs, /logs hoặc logs/ vì thế không phải ba phạm vi khác nhau theo cách hiểu của nhiều hệ thống ignore khác.

### 3.2. Dùng ** để khớp nhiều cấp thư mục

Pattern ** hữu ích khi tên thư mục hoặc file có thể xuất hiện ở nhiều vị trí:

~~~text
**/node_modules
**/.pytest_cache
**/__pycache__
**/*.pyc
**/target
~~~

Ví dụ, **/__pycache__ giúp loại thư mục cache Python ở gốc hoặc trong các package con. **/*.pyc loại file bytecode ở nhiều cấp thư mục.

### 3.3. Dòng chú thích và dòng trống

Dòng trống không tạo pattern. Dòng bắt đầu bằng dấu # ở cột đầu tiên được xem là chú thích:

~~~text
# Dependencies cài cục bộ
node_modules

# Kết quả kiểm thử
coverage
*.log
~~~

Nên nhóm pattern theo mục đích để người bảo trì hiểu vì sao một đường dẫn bị loại. Với pattern quan trọng, có thể ghi chú về việc build có phụ thuộc vào file đó hay không.

## 4. Ngoại lệ bằng dấu chấm than và thứ tự quy tắc

Dấu ! ở đầu pattern dùng để đưa một đường dẫn trở lại context sau khi đã bị loại bởi pattern trước đó. Quy tắc được xét theo thứ tự từ trên xuống; pattern cuối cùng khớp với một đường dẫn quyết định đường dẫn đó bị loại hay được giữ.

Ví dụ:

~~~text
*.md
!README.md
~~~

Hai dòng này loại các file Markdown nhưng giữ lại README.md. Nếu đảo thứ tự:

~~~text
!README.md
*.md
~~~

thì pattern cuối *.md lại loại README.md. Vì vậy, các ngoại lệ cần đặt sau pattern loại trừ mà chúng muốn ghi đè.

### 4.1. Giữ lại một số file trong thư mục bị loại

Giả sử muốn loại toàn bộ thư mục docs nhưng vẫn giữ hướng dẫn dành cho build:

~~~text
docs/**
!docs/
!docs/build-guide.md
~~~

Khi cần giữ một file nằm bên trong thư mục bị loại, có thể phải đưa cả thư mục cha trở lại trước khi đưa file con vào. Nếu thư mục cha vẫn bị loại, builder có thể không duyệt đến đường dẫn con để áp dụng ngoại lệ theo cách mong muốn. Hãy kiểm tra kết quả bằng một build thử nghiệm và quan sát các file mà Dockerfile có thể COPY.

### 4.2. Cẩn thận với pattern phủ rộng

Các pattern như *, ** hoặc *.json có thể loại nhầm Dockerfile, lockfile, manifest dependency, chứng thư công khai hoặc file cấu hình cần thiết cho build. Một context quá nhỏ khiến COPY thất bại hoặc build tạo ra image thiếu tài nguyên.

Nên bắt đầu từ các thư mục và file chắc chắn không cần thiết như .git, node_modules, thư mục output cũ, coverage, log và file tạm. Sau đó thêm pattern theo nhu cầu cụ thể. Không dùng pattern phủ rộng rồi cố gắng đưa lại từng file nếu danh sách ngoại lệ khó kiểm soát.

## 5. Xây dựng .dockerignore theo loại dự án

Không có một tệp ignore dùng tốt cho mọi dự án. Hãy xác định Dockerfile cần những đầu vào nào, sau đó loại phần còn lại một cách có chủ đích.

### 5.1. Dự án Java với Maven hoặc Gradle

Ví dụ:

~~~text
.git
**/.git
**/target
**/build
.gradle
*.log
.idea
.vscode
~~~

Các thư mục target và build thường chứa kết quả biên dịch cục bộ. Nếu Dockerfile thực hiện build bên trong image từ source code, có thể loại chúng để tránh gửi artifact cũ. Nếu Dockerfile dùng COPY target/app.jar, không được loại target chứa JAR cần copy. Khi đó, hãy giữ artifact cần thiết hoặc thiết kế Dockerfile để lấy artifact từ build stage hay context chuyên biệt.

### 5.2. Dự án Node.js

~~~text
.git
**/.git
node_modules
**/node_modules
dist
coverage
.nyc_output
*.log
.env
.env.*
!.env.example
~~~

Lockfile như package-lock.json, pnpm-lock.yaml hoặc yarn.lock thường cần được giữ để cài dependency có thể tái lập. Không loại lockfile nếu Dockerfile dùng nó trong bước cài package. Ví dụ trên giữ lại .env.example để mô tả tên biến cấu hình nhưng loại file môi trường thực tế.

### 5.3. Dự án Python

~~~text
.git
**/.git
**/__pycache__
**/*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
.venv
venv
dist
build
*.egg-info
*.log
.env
.env.*
~~~

Nếu Dockerfile cần cài package từ thư mục source hoặc file cấu hình build như pyproject.toml, requirements.txt và lockfile, hãy giữ chúng trong context. Không loại toàn bộ file ẩn một cách máy móc vì một số công cụ cần cấu hình nằm trong các file đó.

### 5.4. File nhạy cảm và dữ liệu cục bộ

Các file có thể chứa credential hoặc dữ liệu cá nhân cần được xem xét đặc biệt:

~~~text
.env
.env.*
!.env.example
*.pem
*.key
id_rsa
id_ed25519
credentials/
secrets/
*.p12
*.pfx
~~~

Chỉ giữ lại file mẫu không chứa bí mật nếu cần cho build hoặc tài liệu. Tên file không bảo đảm nội dung an toàn: một file JSON, YAML hoặc cấu hình tưởng như thông thường vẫn có thể chứa token, mật khẩu hay khóa riêng.

## 6. .dockerignore ảnh hưởng đến COPY, ADD và RUN mount

Dockerfile chỉ có thể truy cập file từ build context nếu file đó được cung cấp cho builder. Nếu .dockerignore loại một file, COPY hoặc ADD không thể dùng file đó từ context.

Ví dụ:

~~~text
# .dockerignore
build/
~~~

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
~~~

Build sẽ thất bại nếu JAR nằm trong thư mục build đã bị loại. Cần chọn một trong các cách:

- Không loại artifact cần thiết khỏi context.
- Tạo artifact trong một build stage từ source code đã được giữ lại.
- Dùng named context hoặc một context riêng chứa artifact.
- Thay đổi đường dẫn COPY để khớp với cấu trúc context thực tế.

BuildKit RUN bind mount cũng chỉ có thể đọc dữ liệu được cung cấp trong context hoặc stage tương ứng. Nếu pattern ignore loại file nguồn, mount sẽ không thể truy cập file đó.

### 6.1. Dockerfile và .dockerignore có được đưa vào image không?

Dockerfile và tệp .dockerignore được builder sử dụng cho quá trình build. Tuy nhiên, Docker không cho phép dùng COPY hoặc ADD để đưa chính các file điều khiển này từ context vào image theo cách thông thường. Chúng vẫn có thể được builder nhận để thực hiện build; điều đó không có nghĩa chúng tự động xuất hiện trong filesystem của image.

Nếu cần lưu lại thông tin build, hãy tạo metadata hoặc artifact có chủ đích, chẳng hạn label, provenance hoặc file phiên bản không chứa dữ liệu nhạy cảm.

### 6.2. .dockerignore không thay thế secret mount

Loại file .env hoặc private key khỏi context là một lớp phòng ngừa hữu ích. Nhưng khi build cần truy cập package registry riêng, Git server hoặc dịch vụ yêu cầu credential, không nên đưa secret vào context rồi COPY hoặc ARG để sử dụng.

Với BuildKit, dùng secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf pip install -r requirements.txt
~~~

Truyền secret khi build:

~~~bash
docker build --secret id=pip_conf,src=./pip.conf -t example/private-app:1.0 .
~~~

Secret được cung cấp tạm thời cho bước RUN thay vì được đóng gói vào layer. Tuy vậy, lệnh build vẫn có thể làm lộ secret nếu in nội dung ra log hoặc sao chép nó vào filesystem được commit. Cần kiểm soát cả cách sử dụng secret lẫn quyền truy cập builder và log.

## 7. .dockerignore và .gitignore khác nhau

.gitignore điều khiển những file Git không theo dõi trong working tree. .dockerignore điều khiển dữ liệu được loại khỏi build context. Hai tệp có mục đích gần nhau nhưng không phải cùng một định dạng và không tự động kế thừa quy tắc của nhau.

Một số khác biệt cần nhớ:

- Docker có quy tắc chuẩn hóa pattern và hỗ trợ ** theo đặc tả ignore của Docker.
- Docker hỗ trợ ngoại lệ bằng ! và áp dụng quy tắc cuối cùng khớp với đường dẫn.
- .gitignore có quy tắc riêng về pattern, thư mục và thứ tự xử lý.
- File bị Git bỏ qua vẫn có thể được gửi vào Docker context nếu .dockerignore không loại nó.
- File được Git theo dõi vẫn có thể bị loại khỏi Docker context bằng .dockerignore.

Không nên copy nguyên .gitignore sang .dockerignore mà không rà soát. Hãy xem Dockerfile cần những file nào và xây dựng danh sách ignore riêng.

## 8. Đo và kiểm tra hiệu quả của .dockerignore

Một tệp ignore tốt cần được xác minh bằng build thực tế. Có thể bật log tiến trình rõ hơn:

~~~bash
docker buildx build --progress=plain -t example/orders:dev .
~~~

Trong log BuildKit, quan sát bước truyền build context. Dung lượng được báo cáo có thể cho thấy context đã giảm sau khi thêm .dockerignore. Chi tiết log và cách hiển thị phụ thuộc builder cùng phiên bản công cụ.

Có thể so sánh hai lần build:

1. Build trước khi có .dockerignore và ghi nhận dung lượng context được truyền.
2. Thêm các pattern đã xác định là không cần thiết.
3. Build lại với cùng Dockerfile, cùng context và cùng builder.
4. So sánh dữ liệu truyền, thời gian build và các bước cache.
5. Xác nhận COPY, ADD và các bước RUN mount vẫn nhận đủ đầu vào cần thiết.

Không dùng riêng lệnh du -sh . để khẳng định dung lượng context Docker gửi. Lệnh du đo thư mục trên filesystem và không áp dụng quy tắc .dockerignore. Nó hữu ích để quan sát dung lượng thư mục tổng thể, nhưng không thay thế số liệu từ log build.

### 8.1. Kiểm tra khi COPY thất bại

Nếu build báo không tìm thấy file ở bước COPY:

- Kiểm tra tham số context ở cuối lệnh build.
- Kiểm tra đường dẫn nguồn COPY được tính từ gốc context.
- Kiểm tra pattern trong .dockerignore và thứ tự ngoại lệ.
- Kiểm tra có tệp ignore riêng cho Dockerfile đang được dùng hay không.
- Kiểm tra chữ hoa/chữ thường của tên file trên hệ thống phân biệt chữ hoa và chữ thường.
- Xác nhận file thực sự tồn tại trong context tại thời điểm build.

Không nên xóa toàn bộ .dockerignore như giải pháp đầu tiên. Hãy xác định đúng pattern đang loại file và điều chỉnh ngoại lệ nhỏ nhất cần thiết.

## 9. Ảnh hưởng đến cache và hiệu năng build

Context nhỏ giúp giảm lượng dữ liệu cần chuẩn bị và truyền, đặc biệt khi dùng remote builder hoặc CI runner ở máy khác. Nó cũng giúp giảm nhiễu trong quy trình build và làm rõ tập đầu vào mà Dockerfile có thể sử dụng.

Ví dụ, nếu Dockerfile dùng:

~~~dockerfile
COPY . .
RUN npm ci --omit=dev
~~~

thì mọi file không bị ignore có thể được đưa vào filesystem của stage. Khi log, coverage, thư mục IDE hoặc dependency cục bộ thay đổi, chúng có thể làm đầu vào COPY thay đổi và khiến các bước sau phải chạy lại. Loại các file không liên quan bằng .dockerignore giúp đầu vào COPY ổn định hơn.

Tuy nhiên, không phải mọi thay đổi ở bất kỳ file nào trong context đều luôn làm mất toàn bộ cache. Builder có thể tính cache dựa trên những file mà một bước sử dụng và các đặc tính của bước đó. Hiệu quả cụ thể phụ thuộc builder, chỉ thị Dockerfile và phạm vi file được tham chiếu. .dockerignore giúp giảm đầu vào và tránh các file không cần thiết tham gia vào build.

### 9.1. Giảm dữ liệu truyền đến remote builder

Khi build trên máy từ xa hoặc dịch vụ build, context cần được chuyển tới môi trường builder theo cơ chế của công cụ. Một thư mục node_modules lớn, thư mục .git hoặc artifact cũ có thể làm tăng dữ liệu truyền và thời gian chuẩn bị.

Loại các đường dẫn đó giúp:

- Giảm lượng dữ liệu phải truyền qua mạng.
- Giảm thời gian builder chuẩn bị đầu vào.
- Hạn chế dữ liệu cá nhân hoặc file cục bộ được cung cấp cho hệ thống build.
- Giảm khả năng một file ngoài phạm vi ứng dụng bị copy nhầm vào image.

### 9.2. Không loại file chỉ để giảm context nếu build cần chúng

Một pattern ignore quá rộng có thể khiến build không tái lập hoặc tạo image thiếu file. Ví dụ, loại toàn bộ thư mục config có thể làm ứng dụng thiếu schema, template hoặc tài nguyên cần thiết. Loại lockfile có thể làm dependency được cài không ổn định. Loại thư mục chứa artifact khi Dockerfile COPY artifact từ đó sẽ khiến build thất bại.

Hãy coi Dockerfile và .dockerignore là hai phần của cùng một hợp đồng build. Khi sửa một bên, cần xác minh các đầu vào bên kia vẫn phù hợp.

## 10. Quy trình tạo và duy trì .dockerignore

Có thể áp dụng quy trình sau cho mỗi dịch vụ:

1. Xác định build context và Dockerfile đang được dùng; ghi rõ đường dẫn context ở cuối lệnh build.
2. Liệt kê các file Dockerfile thực sự cần: source, manifest, lockfile, cấu hình build và artifact.
3. Xác định dữ liệu không cần cho build như .git, dependency cài cục bộ, output cũ, coverage, log, cache IDE và file tạm.
4. Xác định dữ liệu nhạy cảm như .env, private key, credential và file backup; loại chúng khỏi context.
5. Viết pattern trong .dockerignore ở gốc context; dùng ngoại lệ có thứ tự khi cần giữ một số file.
6. Nếu có nhiều Dockerfile, cân nhắc tệp ignore riêng cho từng Dockerfile và kiểm tra rằng nó vẫn loại các dữ liệu không được phép.
7. Build bằng log chi tiết, kiểm tra dung lượng context và xác nhận mọi bước COPY, ADD, RUN mount thành công.
8. Thử build từ môi trường sạch hoặc CI để phát hiện phụ thuộc vô tình vào file chỉ có trên máy phát triển.
9. Cập nhật .dockerignore khi cấu trúc source, Dockerfile hoặc quy trình build thay đổi.

Một ví dụ tệp ignore cơ sở cho dịch vụ ứng dụng:

~~~text
# Version control
.git
**/.git

# Local dependencies and generated output
node_modules
**/node_modules
dist
build
coverage
target

# Local tooling and temporary files
.idea
.vscode
*.swp
*.tmp
*.log

# Local configuration and secrets
.env
.env.*
!.env.example
*.pem
*.key
credentials/
~~~

Đây chỉ là điểm bắt đầu. Nếu Dockerfile cần một thư mục hoặc file đang bị loại, phải sửa pattern hoặc thiết kế lại build context để cung cấp đúng đầu vào. Không giữ nguyên danh sách mẫu mà không đối chiếu với dự án.

## 11. Những hiểu lầm thường gặp

**“.dockerignore giống .gitignore.”** Hai tệp có mục đích và quy tắc pattern riêng. Docker không tự áp dụng nội dung .gitignore.

**“Build context chính là thư mục chứa Dockerfile.”** Context được xác định bởi tham số cuối của lệnh build. Dockerfile có thể được chỉ định bằng tùy chọn -f ở vị trí khác.

**“File không được COPY vào image thì không cần ignore.”** File vẫn có thể được gửi đến builder và làm tăng context hoặc mở rộng dữ liệu được cung cấp cho build.

**“Thêm .dockerignore chỉ làm image nhỏ hơn.”** Nó chủ yếu giới hạn context; image chỉ nhỏ đi khi các file bị loại trước đó thực sự được đưa vào image hoặc ảnh hưởng đến đầu ra build.

**“Có thể loại toàn bộ thư mục build.”** Nếu Dockerfile cần artifact trong thư mục đó, COPY sẽ thất bại. Cần xác định artifact được tạo ở đâu và giữ đúng đầu vào.

**“Pattern ! luôn đưa file con trở lại.”** Ngoại lệ phụ thuộc thứ tự và thư mục cha. Khi cần, đưa thư mục cha trở lại trước rồi mới đưa file con vào.

**“.dockerignore là cơ chế bảo vệ secret đầy đủ.”** Nó giảm khả năng gửi nhầm file, nhưng secret cần cho build nên được cung cấp qua secret mount và được kiểm soát trong lệnh build, log và artifact.

## 12. Checklist trước khi đưa Dockerfile vào CI

- Context ở cuối lệnh build trỏ đến đúng thư mục và có phạm vi nhỏ nhất phù hợp.
- .dockerignore nằm ở gốc context và được quản lý cùng source code.
- Các thư mục lớn nhưng không cần thiết như .git, node_modules, output cũ, coverage và cache cục bộ đã được xem xét.
- File môi trường, credential, private key, backup và dữ liệu cá nhân không nằm trong context.
- Lockfile, manifest dependency, source, cấu hình build và artifact cần thiết vẫn được giữ.
- Pattern phủ rộng và ngoại lệ ! đã được kiểm tra theo thứ tự.
- Tệp ignore riêng cho Dockerfile, nếu có, không bỏ sót quy tắc bảo vệ cần thiết.
- Build thử thành công từ môi trường sạch và trên builder CI.
- Log build cho thấy context được truyền ở mức hợp lý.
- Secret cần cho build được cung cấp bằng cơ chế phù hợp, không đưa vào context hoặc layer.

.dockerignore là một phần của thiết kế build, không chỉ là danh sách file rác. Khi xác định đúng build context, loại dữ liệu không cần thiết và kiểm tra các ngoại lệ, nhóm phát triển giảm dữ liệu truyền, tăng tính ổn định của cache và hạn chế nguy cơ đưa file cục bộ hoặc bí mật vào quy trình build. Duy trì tệp này cùng Dockerfile giúp quy trình tạo image dễ hiểu, dễ tái lập và an toàn hơn.
