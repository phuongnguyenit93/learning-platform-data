# Thứ tự COPY và RUN để tận dụng cache phụ thuộc

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, thứ tự các chỉ thị COPY và RUN quyết định phần nào của Dockerfile có thể được tái sử dụng khi build lại image. Một Dockerfile được sắp xếp hợp lý giúp builder giữ lại những bước tốn thời gian như cài dependency, đồng thời chỉ chạy lại các bước thực sự bị ảnh hưởng bởi thay đổi mã nguồn.

Đây là kỹ năng quan trọng trong **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Khi xây dựng và phân phối image, nhóm phát triển cần hiểu image layers, build context, cache và các đầu vào của từng bước. Cache giúp rút ngắn thời gian build, giảm tải registry và package repository, nhưng chỉ đáng tin cậy khi quy trình khai báo dependency rõ ràng và không dựa vào trạng thái ngẫu nhiên bên ngoài.

## 1. Docker build cache hoạt động theo chuỗi phụ thuộc

Dockerfile được xử lý tuần tự. Mỗi chỉ thị tạo ra một bước build; những bước tạo thay đổi filesystem có thể tạo layer mới. Builder lưu kết quả và có thể dùng lại kết quả đó trong lần build sau nếu đầu vào của bước vẫn phù hợp với cache.

Ví dụ:

~~~dockerfile
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
~~~

Có thể hình dung chuỗi phụ thuộc:

~~~text
Base image
    |
    v
WORKDIR
    |
    v
COPY package.json + package-lock.json
    |
    v
RUN npm ci
    |
    v
COPY source code
    |
    v
RUN npm run build
~~~

Nếu chỉ file source thay đổi, builder có thể tái sử dụng các bước trước COPY source, bao gồm bước RUN npm ci. Bước sao chép source và những bước phía sau nó cần được đánh giá lại.

Ngược lại, nếu Dockerfile sao chép toàn bộ source trước khi cài dependency, mọi thay đổi thuộc build context có thể làm bước COPY bị cache miss. Khi đó các bước RUN phía sau cũng mất cơ hội tái sử dụng cache, dù lockfile và dependency thực tế không đổi.

### 1.1. Cache key phụ thuộc vào điều gì?

Builder cần xác định một bước có thể dùng lại kết quả cũ hay không. Những yếu tố thường ảnh hưởng gồm:

- Nội dung và metadata liên quan của file được đưa vào qua COPY hoặc ADD.
- Chỉ thị Dockerfile và các đối số của chỉ thị.
- Kết quả của các bước trước, vì bước hiện tại phụ thuộc trạng thái filesystem do bước trước tạo ra.
- Giá trị build argument được sử dụng trong một bước.
- Base image và các đầu vào được khai báo của bước build.

Với COPY, builder kiểm tra checksum của nội dung file và một số metadata để quyết định có thể dùng lại cache. Thời gian sửa đổi (mtime) của file không được tính vào checksum cache của COPY. Vì vậy, chỉ chạm timestamp của file mà không thay đổi nội dung thường không làm COPY bị cache miss.

Với RUN, builder không chạy lại lệnh để kiểm tra xem package repository, URL bên ngoài hoặc dịch vụ mạng có thay đổi hay chưa. Cache được quyết định từ chỉ thị và trạng thái đầu vào đã biết. Nếu lệnh RUN không thay đổi và các bước trước vẫn được cache, builder có thể dùng lại kết quả cũ dù trạng thái bên ngoài đã khác.

Khi một bước không thể dùng cache, các bước phía sau thường phải được thực hiện lại vì đầu vào của chúng có thể đã thay đổi. Do đó, vị trí của một COPY có phạm vi rộng ảnh hưởng trực tiếp tới số bước bị build lại.

### 1.2. Cache không tự hiểu quan hệ logic của ứng dụng

Builder không biết rằng một file JavaScript chỉ ảnh hưởng tới frontend, hoặc một file README không ảnh hưởng tới dependency. Nó dựa vào các đầu vào được khai báo cho bước build.

Nếu COPY toàn bộ repository vào một bước, thay đổi README, test fixture hoặc file tài liệu cũng có thể làm bước đó bị cache miss. Nếu bước cài dependency nằm sau COPY này, toàn bộ bước cài dependency có thể phải chạy lại.

Nhiệm vụ của người viết Dockerfile là làm cho các đầu vào của từng bước gần với phụ thuộc thực tế nhất có thể: file khai báo dependency đi vào bước cài dependency; source code đi vào bước biên dịch hoặc đóng gói; tài liệu và file không cần thiết được loại khỏi build context.

## 2. Vì sao nên COPY file khai báo dependency trước?

Các bước tải và cài dependency thường tốn thời gian hơn việc sao chép một vài file manifest. Dependency thường chỉ thay đổi khi package manifest, lockfile, file cấu hình build hoặc nguồn package thay đổi.

Vì vậy, một mẫu hiệu quả là:

1. Sao chép các file khai báo dependency.
2. Chạy lệnh cài hoặc tải dependency.
3. Sao chép source code.
4. Chạy build hoặc đóng gói ứng dụng.

Cách sắp xếp này tạo một ranh giới cache rõ ràng. Khi source thay đổi nhưng manifest và lockfile giữ nguyên, builder có thể tái sử dụng bước cài dependency.

Ví dụ với Node.js:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

CMD ["npm", "start"]
~~~

Giả sử dự án có package.json và package-lock.json:

- Nếu hai file này không đổi, COPY manifest có thể dùng lại cache.
- Khi bước COPY đó được dùng lại, RUN npm ci cũng có thể dùng lại cache.
- Khi source code thay đổi, COPY source bị cache miss và RUN npm run build chạy lại.
- Nếu lockfile thay đổi, bước COPY manifest bị cache miss, kéo theo npm ci và các bước phía sau phải thực hiện lại.

Điều này phù hợp với quan hệ thực tế: source code có thể đổi thường xuyên, còn dependency chỉ cần cài lại khi khai báo dependency thay đổi.

### 2.1. Vì sao dùng npm ci?

npm ci cài dependency theo lockfile và phù hợp với build tự động. Nó giúp build sử dụng tập dependency đã khóa thay vì giải quyết phiên bản mới theo các khoảng phiên bản trong manifest.

Nếu chỉ sao chép package.json mà bỏ package-lock.json, cache và kết quả cài đặt có thể không phản ánh đầy đủ dependency đã được khóa. Hãy đưa tất cả file có ảnh hưởng tới việc giải quyết dependency vào bước COPY trước lệnh cài đặt, ví dụ package-lock.json, .npmrc nếu nó chứa cấu hình cần thiết và các workspace manifest có liên quan.

Không đưa secret registry vào image. Nếu cần token để tải package private, hãy dùng secret mount của BuildKit trong bước cài dependency thay vì ghi token vào ENV, ARG hoặc file được COPY vào layer.

## 3. Thứ tự COPY và RUN không hợp lý làm mất cache ra sao?

Xét Dockerfile sau:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY . .
RUN npm ci
RUN npm run build

CMD ["npm", "start"]
~~~

Ở đây, COPY toàn bộ source sao chép source, tài liệu, file test và những file khác trong build context vào image. Khi một file trong phạm vi COPY thay đổi, bước COPY có thể bị cache miss. Tất cả bước sau đó như RUN npm ci và RUN npm run build phải được đánh giá lại và thường cần chạy lại.

Nếu lập trình viên chỉ sửa một dòng trong src/server.js, việc tải và cài dependency vẫn có thể bị lặp lại. Thời gian build tăng lên dù lockfile không đổi.

Sắp xếp lại:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

CMD ["npm", "start"]
~~~

Bây giờ source thay đổi chỉ ảnh hưởng tới phần sau COPY source. Bước cài dependency nằm trước điểm thay đổi nên có thể dùng lại cache.

| Thay đổi đầu vào | Dockerfile COPY toàn bộ source trước | Dockerfile COPY manifest trước |
|---|---|---|
| Sửa file source | Có thể chạy lại npm ci và build | Giữ cache npm ci, chạy lại phần source/build |
| Sửa README nằm trong context | Có thể làm cài dependency chạy lại | Không ảnh hưởng bước cài dependency |
| Sửa package-lock.json | Cài dependency chạy lại | Cài dependency chạy lại |
| Sửa Dockerfile trước bước cài | Các bước sau vị trí thay đổi được đánh giá lại | Các bước sau vị trí thay đổi được đánh giá lại |
| Sửa file bị loại khỏi context bằng .dockerignore | Không làm COPY bị ảnh hưởng | Không làm COPY bị ảnh hưởng |

Cache hit không được bảo đảm chỉ bằng cách sắp xếp lại COPY. Các đầu vào của bước phải thực sự giữ nguyên, cache phải còn sẵn và builder phải hỗ trợ sử dụng cache tương ứng.

## 4. Chọn đúng file để COPY trước RUN

Không phải mọi dự án chỉ có một file manifest. Cần xác định tất cả file ảnh hưởng đến việc cài dependency hoặc chuẩn bị môi trường.

### 4.1. Node.js và npm

Một dự án npm đơn giản thường cần:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
~~~

Nếu dự án dùng .npmrc để cấu hình registry, workspace hoặc tùy chọn cài đặt, hãy đưa file đó vào bước dependency nếu nội dung của nó ảnh hưởng đến kết quả. Với monorepo npm workspaces, cần sao chép các package manifest của workspace trước khi chạy cài đặt.

Ví dụ khái quát:

~~~dockerfile
COPY package.json package-lock.json ./
COPY packages/api/package.json packages/api/package.json
COPY packages/shared/package.json packages/shared/package.json
RUN npm ci
COPY . .
RUN npm run build
~~~

Đường dẫn và số lượng manifest phụ thuộc cấu trúc repository. Nếu workspace thay đổi dependency, manifest tương ứng phải nằm trong tập đầu vào của bước cài.

### 4.2. Java với Maven

Với Maven, dependency được xác định chủ yếu từ pom.xml, parent POM, module POM và cấu hình liên quan. Một Dockerfile minh họa:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /workspace

COPY pom.xml ./
RUN mvn -B dependency:go-offline

COPY src ./src
RUN mvn -B package -DskipTests
~~~

Đây là ví dụ cho dự án Maven một module có cấu trúc đơn giản. Nếu dùng multi-module, cần sao chép parent POM và các POM con liên quan trước khi tải dependency. Nếu dùng Maven Wrapper, file mvnw, thư mục .mvn và cấu hình wrapper cũng là đầu vào cần thiết.

dependency:go-offline cố gắng tải trước dependency và plugin cần thiết, nhưng không phải mọi plugin hoặc profile tùy chỉnh đều được giải quyết đầy đủ trong mọi dự án. Bước package vẫn có thể cần tải thêm artifact nếu cấu hình build sử dụng thành phần chưa được tải.

Đối với dự án có test, không nên mặc định bỏ qua toàn bộ test chỉ để tăng tốc build. Có thể tách build và test theo mục tiêu pipeline, nhưng cần bảo đảm kiểm thử bắt buộc vẫn chạy ở một bước được kiểm soát.

### 4.3. Java với Gradle

Với Gradle, các file thường ảnh hưởng tới dependency resolution gồm:

- settings.gradle hoặc settings.gradle.kts.
- build.gradle hoặc build.gradle.kts.
- gradle.properties.
- gradle/libs.versions.toml nếu dùng version catalog.
- Các file dependency lock và cấu hình plugin.
- Gradle Wrapper trong gradlew và gradle/wrapper.

Ví dụ đơn giản:

~~~dockerfile
FROM gradle:8.10-jdk21 AS build

WORKDIR /workspace

COPY gradlew ./
COPY gradle ./gradle
COPY settings.gradle.kts build.gradle.kts gradle.properties ./
RUN ./gradlew dependencies --no-daemon

COPY src ./src
RUN ./gradlew build --no-daemon
~~~

Tên và tập file phải điều chỉnh theo dự án. Nếu dự án dùng Groovy DSL, thay các file .kts bằng file .gradle tương ứng. Với multi-project build, cần sao chép các file build của module và file cấu hình cần thiết trước khi resolve dependency.

Lệnh dependencies hữu ích để làm nóng cache trong một số dự án, nhưng không bảo đảm mọi dependency và plugin của tất cả task đã được tải. Kiểm tra build thực tế để xác định tác vụ nào có thể dùng cache và có cần thêm bước chuẩn bị hay không.

### 4.4. Python

Với Python, file requirements.txt, pyproject.toml, lockfile hoặc file cấu hình công cụ quản lý dependency là đầu vào phù hợp để COPY trước:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "-m", "my_service"]
~~~

Nếu dự án dùng Poetry, uv hoặc công cụ khác, cần sao chép lockfile và file cấu hình tương ứng trước lệnh cài. Ví dụ với uv, tập file có thể gồm pyproject.toml và uv.lock; lệnh cài phải được cấu hình để sử dụng đúng lockfile.

Không nên sao chép toàn bộ source trước khi cài dependency nếu source thay đổi thường xuyên và không ảnh hưởng tới dependency resolution.

## 5. Tách các bước RUN để kiểm soát cache và layer

Thứ tự RUN cũng ảnh hưởng đến cache. Khi một RUN thay đổi hoặc đầu vào của nó thay đổi, các bước sau đó có thể cần chạy lại. Vì vậy, nên đặt các bước ổn định trước các bước thường xuyên thay đổi.

Ví dụ:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
RUN ./build.sh
~~~

Các package hệ thống được cài trước khi sao chép source. Khi source thay đổi, bước cài package có thể dùng lại cache.

Tuy nhiên, không nên tách apt-get update và apt-get install thành hai RUN độc lập:

~~~dockerfile
RUN apt-get update
RUN apt-get install -y curl
~~~

Nếu bước update được cache dùng lại, package index cũ có thể tiếp tục được dùng trong lần build sau. Kết hợp update và install trong cùng một RUN giúp chúng được thực hiện như một đơn vị cache:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Khi bước RUN này được cache hit, builder vẫn có thể dùng lại layer cũ dù repository package đã cập nhật từ xa. Nếu cần cập nhật package, phải chủ động làm mới cache hoặc sử dụng nguồn package được pin/snapshot theo chính sách build. Cache không tự kiểm tra trạng thái repository từ xa.

### 5.1. Đặt bước thay đổi thường xuyên về sau

Một Dockerfile có thể được tổ chức theo mức độ ổn định:

~~~text
Ít thay đổi
  |
  +-- FROM: base image đã chọn
  +-- Cài package hệ thống
  +-- COPY dependency manifests
  +-- RUN cài dependency
  |
  +-- COPY source code
  +-- RUN compile/build
  +-- COPY artifact hoặc cấu hình phát hành
  |
Nhiều thay đổi
~~~

Đây là nguyên tắc sắp xếp tổng quát, không phải thứ tự bắt buộc cho mọi dự án. Một số ứng dụng cần file cấu hình build hoặc script trước khi cài dependency; khi đó phải đưa đúng file cần thiết vào bước sớm, không sao chép toàn bộ repository chỉ vì thuận tiện.

### 5.2. Không chia RUN thành quá nhiều bước chỉ để có vẻ tối ưu

Mỗi bước build có thể tạo thêm layer hoặc cache record. Tách RUN giúp tái sử dụng từng bước độc lập, nhưng cũng có thể làm image có thêm layer và tăng độ phức tạp.

Với các lệnh cần dùng cùng nhau như apt-get update, apt-get install và dọn package index, nên ghép trong cùng RUN để tránh cache package index lỗi thời và giảm dữ liệu thừa trong layer. Với các nhóm công việc độc lập, có thể tách để dễ cache và bảo trì.

Mục tiêu là xác định ranh giới cache theo quan hệ phụ thuộc, không phải tối đa hóa số lượng RUN hoặc giảm số lượng RUN bằng mọi giá.

## 6. Build context và .dockerignore

Ngay cả khi Dockerfile sắp xếp đúng, build context quá rộng vẫn có thể làm cache thường xuyên bị vô hiệu hóa. Build context là tập hợp file builder có thể truy cập trong quá trình build. Khi dùng:

~~~bash
docker build -t catalog-api .
~~~

dấu chấm biểu thị thư mục hiện tại là build context.

Nếu context chứa .git, node_modules, thư mục build cũ, log, file môi trường và tài liệu không cần thiết, chúng có thể làm COPY rộng trở nên nhạy cảm với nhiều thay đổi và khiến dữ liệu không cần thiết được gửi tới builder.

Dùng .dockerignore để loại trừ:

~~~text
.git
.gitignore
node_modules
dist
build
target
coverage
*.log
.env
.env.*
!.env.example
.DS_Store
~~~

Điều chỉnh danh sách theo công nghệ và yêu cầu dự án. Ví dụ, nếu Dockerfile cần COPY một file trong thư mục build, không được loại trừ thư mục đó khỏi context. Nếu .env.example chỉ chứa cấu hình mẫu không bí mật, có thể giữ lại; file .env thật thường cần loại trừ.

### 6.1. COPY có phạm vi rõ ràng

Thay vì:

~~~dockerfile
COPY . .
~~~

có thể sao chép các thư mục và file cụ thể:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci

COPY src ./src
COPY public ./public
COPY tsconfig.json ./
RUN npm run build
~~~

Cách này giúp mỗi bước chỉ phụ thuộc vào những file cần thiết. Tuy nhiên, cần cập nhật Dockerfile khi dự án thêm file đầu vào mới. Nếu build script cần vite.config.js, tsconfig.json hoặc file khác, phải đưa chúng vào context và COPY đúng vị trí trước bước build.

Một lựa chọn là dùng nhiều COPY có phạm vi rõ ràng: COPY manifest trước dependency install, sau đó COPY phần source và cấu hình build trước bước compile.

## 7. Các trường hợp làm cache bị vô hiệu hóa

Một số thay đổi thường khiến cache miss:

- Sửa nội dung file được COPY hoặc ADD.
- Thay đổi lệnh RUN hoặc các tham số của lệnh.
- Thay đổi base image hoặc digest.
- Thay đổi build argument được sử dụng trong bước liên quan.
- Thay đổi file cấu hình hoặc manifest đã được đưa vào đầu vào của bước.
- Thay đổi một bước trước đó, khiến trạng thái đầu vào của các bước sau không còn giống.

Các thay đổi sau thường không làm cache của một bước COPY bị vô hiệu hóa nếu không ảnh hưởng checksum của file:

- Chỉ thay đổi mtime của file.
- Thay đổi file đã bị .dockerignore loại khỏi build context.
- Thay đổi source nằm ngoài phạm vi COPY của bước đó.

Đừng suy luận rằng mọi thay đổi trong repository đều làm build cache mất hiệu lực. Phạm vi của build context và từng COPY xác định những file nào ảnh hưởng đến bước tương ứng.

### 7.1. Build arguments và cache

ARG có thể được dùng để truyền giá trị vào build:

~~~dockerfile
ARG APP_VERSION
RUN echo "Building version $APP_VERSION"
~~~

Khi giá trị ARG được sử dụng trong một bước RUN thay đổi, cache của bước liên quan có thể bị vô hiệu hóa. Hãy chỉ dùng build argument ở những bước thực sự cần giá trị đó.

Nếu khai báo một ARG chỉ để gắn metadata ở cuối Dockerfile, không nên đưa nó vào bước cài dependency phía trước nếu giá trị đó không ảnh hưởng tới dependency. Điều này giúp thay đổi version metadata không làm chạy lại bước tải dependency.

Không dùng ARG hoặc ENV để truyền secret vào build. Giá trị có thể xuất hiện trong metadata hoặc được lưu trong layer tùy cách sử dụng. Dùng secret mount dành cho build.

### 7.2. Thay đổi base image

Khi FROM trỏ tới một tag thay đổi, ví dụ tag base image được cập nhật, builder có thể tiếp tục dùng image đã có trong cache tùy lệnh build và cách quản lý pull. Dùng --pull để yêu cầu kiểm tra và lấy base image mới hơn từ registry khi cần:

~~~bash
docker build --pull -t catalog-api .
~~~

Khi muốn build lại mà không dùng cache:

~~~bash
docker build --no-cache -t catalog-api .
~~~

Hai tùy chọn có mục đích khác nhau: --pull kiểm tra base image từ registry, còn --no-cache bỏ qua cache cho các bước build. Có thể kết hợp khi cần build lại từ base image mới và chạy lại toàn bộ bước.

Với image phát hành cần tính ổn định, pin base image bằng digest giúp cố định nội dung đầu vào. Khi chủ động cập nhật base image, thay digest trong một thay đổi được review và build lại.

## 8. BuildKit cache mount cho package manager

Build cache của một layer và cache tải package là hai loại cache khác nhau. Nếu một bước RUN bị thực hiện lại, package manager có thể phải tải lại dữ liệu dù Docker đã có cache layer ở lần build trước.

BuildKit hỗ trợ cache mount để giữ thư mục cache của công cụ giữa các lần build. Ví dụ với npm:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build

CMD ["npm", "start"]
~~~

type=cache gắn một thư mục cache do builder quản lý vào trong bước RUN. Dữ liệu tải xuống của npm có thể được tái sử dụng khi bước cài dependency phải chạy lại. Thư mục cache mount không được đóng gói vào image cuối cùng.

Một số lưu ý:

- Cache mount giúp giảm tải dữ liệu tải xuống; nó không thay thế layer cache.
- Nếu lockfile không đổi và bước RUN được cache hit, cả bước cài dependency có thể được bỏ qua.
- Nếu lockfile đổi, RUN chạy lại nhưng có thể dùng lại package archive trong cache mount.
- Cache mount thuộc builder và có thể bị xóa theo chính sách dọn dẹp; build phải vẫn hoạt động khi cache rỗng.
- Nếu build chạy với user khác root, hãy chọn target và quyền phù hợp.
- Không lưu credential lâu dài trong cache mount nếu cache có thể được chia sẻ giữa các build hoặc người dùng khác nhau.

Với pip, Maven hoặc Gradle, có thể chọn thư mục cache tương ứng. Đường dẫn và quyền cần phù hợp với user trong image và cấu hình của package manager.

## 9. Kết hợp cache với multi-stage build

Multi-stage build chia quy trình thành nhiều stage. Mỗi stage có thể có các bước COPY và RUN riêng, vì vậy nguyên tắc cache phụ thuộc vẫn áp dụng trong từng stage.

Ví dụ Node.js:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY . .
RUN npm run build

FROM nginx:stable
COPY --from=build /app/dist /usr/share/nginx/html
~~~

Trong stage build:

- Manifest được COPY trước.
- Dependency được cài khi manifest thay đổi.
- Source được COPY sau dependency.
- Lệnh build chạy lại khi source hoặc đầu vào build thay đổi.

Trong stage runtime, chỉ artifact đã build được COPY từ stage trước. Image cuối không cần chứa Node.js, npm cache hoặc toàn bộ source nếu ứng dụng chỉ cần static assets.

Nếu source thay đổi, stage build có thể cần chạy lại từ bước COPY source, nhưng các bước cài dependency vẫn có thể được tái sử dụng. Stage runtime cần cập nhật artifact được sao chép từ stage build.

Multi-stage không tự động làm cache hiệu quả. Nếu đặt COPY source trước bước cài dependency trong stage build, vấn đề cache vẫn tồn tại.

## 10. Quan sát cache trong quá trình build

Để hiểu bước nào được tái sử dụng, hãy đọc output của Docker build.

~~~bash
docker build -t catalog-api .
~~~

Với builder truyền thống hoặc output tương ứng, có thể thấy trạng thái CACHED hoặc thông báo dùng cache cho một bước. Với BuildKit, output thường hiển thị từng bước và trạng thái cache theo dạng tiến trình.

Có thể chọn kiểu output rõ hơn:

~~~bash
docker build --progress=plain -t catalog-api .
~~~

Khi kiểm tra cache, nên thử các tình huống:

1. Build lần đầu để tạo cache.
2. Build lại mà không thay đổi file để quan sát cache hit.
3. Chỉ sửa một file source để xem bước nào chạy lại.
4. Chỉ thay lockfile để xem bước cài dependency có chạy lại không.
5. Thay file bị .dockerignore loại trừ để xác nhận nó không ảnh hưởng build context.
6. Dùng --no-cache để so sánh quy trình khi không sử dụng layer cache.

Không cần dùng --no-cache trong mọi lần build. Tùy chọn này hữu ích khi kiểm tra hoặc chủ động làm mới bước build, nhưng sẽ bỏ lợi ích cache và làm tăng thời gian cũng như tải cho package repository.

### 10.1. Build cache từ registry hoặc CI

Trong môi trường CI, builder mới có thể chưa có cache cục bộ. Có thể xuất và nhập cache qua registry hoặc backend cache mà BuildKit hỗ trợ.

Một ví dụ khái quát với buildx:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache,mode=max \
  -t registry.example.com/team/catalog-api:1.2.0 \
  --push .
~~~

Registry, quyền truy cập và builder cần được cấu hình phù hợp. mode=max có thể xuất thêm cache của các stage trung gian, hữu ích với multi-stage build nhưng cũng có thể làm cache lớn hơn. Cần có chính sách quản lý tag cache, quyền ghi và dọn dẹp.

Cache từ registry là đầu vào tối ưu hiệu năng. Image phát hành vẫn cần được kiểm thử, quét và định danh bằng digest như các artifact khác.

## 11. Những lỗi tổ chức COPY và RUN thường gặp

**COPY toàn bộ source trước khi cài dependency.** Mỗi thay đổi source có thể làm bước cài package chạy lại. Hãy COPY manifest và lockfile trước.

**Bỏ sót manifest hoặc lockfile.** Builder có thể dùng cache sai phạm vi hoặc bước cài dependency không phản ánh đầy đủ đầu vào. Hãy xác định tất cả file có ảnh hưởng tới dependency resolution.

**COPY file cấu hình build quá muộn.** Nếu lệnh cài hoặc biên dịch cần file cấu hình mà file đó chưa có trong image, bước build sẽ thất bại hoặc phải sắp xếp lại. Hãy đưa đúng file vào bước phù hợp.

**Chia apt-get update và apt-get install thành hai RUN.** Bước update cũ có thể được dùng lại từ cache. Hãy kết hợp update, install và dọn package index trong cùng RUN.

**Đưa secret vào COPY, ARG hoặc ENV.** Secret có thể bị lưu trong image hoặc metadata. Dùng BuildKit secret mount và secret manager ở runtime.

**Không dùng .dockerignore.** Build context lớn làm tăng dữ liệu gửi tới builder và khiến COPY rộng dễ bị cache miss. Loại file không cần thiết khỏi context.

**Dùng cache mount như một nguồn dữ liệu bắt buộc.** Cache mount có thể bị dọn sạch. Build phải cài dependency thành công ngay cả khi cache mount rỗng.

**Cho rằng RUN luôn chạy lại khi package repository thay đổi.** Builder không kiểm tra trạng thái Internet để quyết định cache của RUN. Cần chủ động làm mới cache hoặc dùng nguồn package được quản lý.

**Đặt một bước thay đổi thường xuyên quá sớm.** Nếu một ARG hoặc COPY biến động nằm trước bước cài dependency, mọi bước sau đó có thể mất cache. Đặt đầu vào ít thay đổi trước, đầu vào thường thay đổi sau.

## 12. Quy trình thiết kế thứ tự COPY và RUN

Khi viết hoặc tối ưu Dockerfile, có thể thực hiện theo trình tự sau:

1. Xác định đầu vào của từng bước: base image, package manifest, lockfile, source, cấu hình build và artifact.
2. Nhóm các file theo quan hệ phụ thuộc. File cần cho dependency resolution phải được đưa vào trước lệnh cài dependency.
3. Đặt bước ổn định như cài package hệ thống và dependency trước các bước sao chép source thường xuyên thay đổi.
4. Dùng COPY có phạm vi rõ ràng hoặc .dockerignore để loại file không cần thiết.
5. Ghép các lệnh cần tính nhất quán như cập nhật và cài package hệ thống trong cùng RUN.
6. Dùng cache mount nếu package manager tải nhiều dữ liệu và bước cài thường phải chạy lại.
7. Đặt bước compile, test hoặc build artifact sau khi source và cấu hình tương ứng đã được COPY.
8. Với multi-stage build, áp dụng cùng nguyên tắc ở từng stage và chỉ COPY artifact cần thiết sang runtime stage.
9. Build lại theo các kịch bản thay đổi khác nhau, đọc output để xác nhận bước nào được cache.
10. Ghi nhận base image, dependency và nguồn tải để cache không che giấu đầu vào không xác định.

Một Dockerfile tốt không chỉ build nhanh trong lần thứ hai. Nó còn phải hoạt động đúng khi cache bị xóa, khi CI chạy trên builder mới và khi dependency thay đổi có chủ đích.

## 13. Checklist tối ưu cache

- [ ] Base image được chọn và quản lý phiên bản phù hợp.
- [ ] File manifest và lockfile được COPY trước lệnh cài dependency.
- [ ] Lệnh cài dependency chỉ phụ thuộc vào những file thực sự cần thiết.
- [ ] Source code được COPY sau khi dependency đã được chuẩn bị.
- [ ] Cấu hình build cần thiết được COPY trước bước compile.
- [ ] .dockerignore loại bỏ cache, output, file môi trường và dữ liệu không cần gửi.
- [ ] Các bước package update và install được tổ chức trong cùng RUN khi phù hợp.
- [ ] Không đưa secret vào image, build argument hoặc build context.
- [ ] Cache mount chỉ được dùng như tối ưu hiệu năng, không phải dữ liệu bắt buộc.
- [ ] Multi-stage build giữ được cache ở stage build và chỉ chuyển artifact cần thiết.
- [ ] Đã thử build lại không đổi, đổi source và đổi lockfile để quan sát cache.
- [ ] Build vẫn thành công khi chạy với cache rỗng hoặc builder mới.

## 14. Kết luận

Thứ tự COPY và RUN nên phản ánh mức độ ổn định và quan hệ phụ thuộc của các đầu vào. Sao chép manifest và lockfile trước, cài dependency sau đó mới sao chép source giúp giữ cache cho bước cài đặt khi chỉ mã nguồn thay đổi. COPY có phạm vi rõ ràng, .dockerignore, cache mount và multi-stage build tiếp tục cải thiện tốc độ và kích thước image.

Cache là cơ chế tái sử dụng kết quả dựa trên các đầu vào mà builder biết. Nó không tự phát hiện package repository hoặc nội dung URL bên ngoài đã thay đổi. Vì vậy, hãy kiểm soát phiên bản dependency, chủ động làm mới cache khi cần và xác minh build ở cả trạng thái cache hit lẫn cache rỗng. Khi Dockerfile thể hiện đúng phụ thuộc, image được tạo nhanh hơn mà vẫn có thể kiểm soát và tái tạo trong CI cũng như môi trường triển khai.
