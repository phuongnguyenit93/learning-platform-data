# Thực thi lệnh build bằng RUN và ảnh hưởng đến layer

Trong Dockerfile, chỉ thị **RUN** thực thi lệnh trong quá trình build image. Kết quả thay đổi filesystem của lệnh được ghi vào layer của image, vì vậy cách tổ chức các lệnh RUN ảnh hưởng trực tiếp đến kích thước image, khả năng tái sử dụng cache, thời gian build và mức độ dễ bảo trì. Một lệnh cài package, biên dịch mã nguồn hoặc tạo file có thể để lại dữ liệu trong layer; nếu xóa dữ liệu đó ở một RUN tiếp theo, byte của layer trước vẫn có thể nằm trong image.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu đúng RUN và layer giúp tạo image nhỏ gọn, có thể build lặp lại và thuận tiện cập nhật.

## 1. RUN được thực thi ở giai đoạn build

Dockerfile mô tả các bước tạo image. Docker build đọc các chỉ thị theo thứ tự, chuẩn bị filesystem từ image nền và thực thi những bước build cần thiết. RUN là chỉ thị dùng để chạy lệnh trong môi trường build đó, ví dụ:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/
CMD ["python", "src/main.py"]
~~~

Trong ví dụ này, RUN cài dependency khi build image. Khi container khởi chạy, Docker thực thi CMD để chạy ứng dụng. RUN không phải lệnh khởi động ứng dụng mỗi lần tạo container.

### 1.1. Phân biệt RUN, CMD và ENTRYPOINT

Ba chỉ thị thường bị nhầm vì đều có thể chứa lệnh:

| Chỉ thị | Thời điểm | Mục đích |
|---|---|---|
| RUN | Trong lúc build image | Thực hiện công việc build và ghi kết quả vào image layer |
| CMD | Khi tạo container | Cung cấp lệnh hoặc đối số mặc định khi chạy container |
| ENTRYPOINT | Khi tạo container | Xác định chương trình chính được thực thi khi chạy container |

Một Dockerfile có thể có nhiều RUN, nhưng chỉ có một CMD có hiệu lực cuối cùng và một ENTRYPOINT có hiệu lực cuối cùng theo quy tắc Dockerfile. RUN không thay thế CMD hoặc ENTRYPOINT. Không nên đặt lệnh khởi động dịch vụ dài hạn trong RUN vì tiến trình build cần kết thúc để image được tạo.

## 2. Cú pháp shell form và exec form

RUN có hai dạng cú pháp chính.

### 2.1. Shell form

~~~dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends curl
~~~

Shell form được chạy qua shell mặc định của image, thường là /bin/sh -c trên Linux. Nhờ shell, lệnh có thể sử dụng:

- Toán tử nối lệnh như && và ||.
- Pipe như |.
- Redirect như > hoặc 2>.
- Biến môi trường và phép thay thế lệnh.
- Cú pháp điều khiển như if, for và command substitution.

Ví dụ:

~~~dockerfile
RUN export APP_BUILD_MODE=release && mkdir -p /opt/app && printf '%s\n' "$APP_BUILD_MODE" > /opt/app/build-mode
~~~

Các lệnh nối bằng && chỉ tiếp tục khi lệnh trước thành công. Cách này hữu ích khi các bước phụ thuộc nhau và cần build thất bại ngay nếu một bước lỗi.

### 2.2. Exec form

~~~dockerfile
RUN ["python", "-m", "compileall", "/app"]
~~~

Exec form khai báo executable và từng đối số dưới dạng mảng JSON. Docker gọi trực tiếp chương trình, không tự động chạy qua shell. Vì vậy, toán tử shell như &&, pipe hoặc biến môi trường không được diễn giải nếu không gọi shell rõ ràng.

Ví dụ cần shell để nối nhiều lệnh:

~~~dockerfile
RUN ["/bin/sh", "-c", "mkdir -p /opt/app && echo ready > /opt/app/status"]
~~~

Exec form hữu ích khi muốn chỉ định executable và đối số rõ ràng, tránh phụ thuộc vào shell mặc định. Nếu cần cú pháp shell, hãy chọn shell form hoặc gọi shell tường minh trong exec form. Image distroless có thể không chứa shell, nên các lệnh RUN cần được thiết kế phù hợp với môi trường build và stage đang dùng.

## 3. Mỗi RUN có thể tạo một layer filesystem

Với mô hình image layer truyền thống, kết quả thay đổi filesystem của mỗi chỉ thị RUN được đóng gói thành một layer mới ở phía trên các layer trước. Các layer thường là các thay đổi dạng archive; manifest image tham chiếu đến danh sách layer theo thứ tự. Nội dung layer được định danh bằng digest.

Ví dụ:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*
~~~

Ba RUN là ba bước build riêng. RUN đầu tiên có thể ghi metadata danh sách package vào layer thứ nhất. RUN thứ hai thêm package và dữ liệu cài đặt vào layer thứ hai. RUN thứ ba xóa file danh sách ở layer mới. Khi ghép filesystem, file đã bị xóa không còn xuất hiện ở trạng thái cuối, nhưng byte của nó vẫn có thể còn trong layer trước đó.

Đây là lý do image có thể lớn dù filesystem cuối cùng nhìn thấy ít file. Việc xóa file trong một layer mới tạo whiteout hoặc thay đổi tương ứng để che file ở layer dưới; nó không sửa lại blob layer đã phát hành.

### 3.1. Gộp các thao tác phụ thuộc vào cùng RUN

Có thể cài package và xóa danh sách package ngay trong một RUN:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
~~~

Các file danh sách package được tạo rồi xóa trong cùng bước. Kết quả cuối cùng của bước RUN không chứa các file đó, do vậy chúng không cần được giữ trong layer image của bước này. Đây là cách phổ biến để giảm dung lượng image với hệ Debian/Ubuntu.

Không nên tách thành:

~~~dockerfile
RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*
~~~

Trong cấu trúc này, việc xóa chỉ tác động lên layer mới nhất; dữ liệu đã được lưu ở layer trước vẫn thuộc image. Gộp các thao tác có quan hệ với nhau giúp kiểm soát kết quả filesystem và tránh lưu file tạm không cần thiết.

### 3.2. Không gộp mọi thứ thành một RUN khổng lồ

Gộp lệnh có thể giảm số layer và loại bỏ file tạm trong cùng bước, nhưng một RUN quá dài làm Dockerfile khó đọc, khó chẩn đoán và khó tái sử dụng cache. Hãy gộp các thao tác có quan hệ chặt chẽ, chẳng hạn update package index, cài package và dọn package index. Giữ các bước độc lập hoặc có vòng đời thay đổi khác nhau thành các chỉ thị riêng khi điều đó giúp bảo trì.

Mục tiêu là tổ chức layer theo nhóm thay đổi hợp lý, không phải đạt số lượng RUN ít nhất bằng mọi giá. Layer rõ ràng giúp người đọc hiểu image được tạo ra như thế nào và hỗ trợ cache khi chỉ một phần đầu vào thay đổi.

## 4. RUN ảnh hưởng đến build cache

Docker có thể lưu kết quả của các bước build và tái sử dụng khi build lại. Khi một bước có thể dùng cache, builder không cần thực thi lại lệnh nếu khóa cache và trạng thái đầu vào phù hợp.

Ví dụ:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Nếu chỉ file trong thư mục src thay đổi, bước COPY dependency và RUN npm ci có thể được tái sử dụng từ cache vì đầu vào của chúng không đổi. Nếu package.json hoặc package-lock.json thay đổi, cache của bước COPY và các bước phía sau có thể bị vô hiệu hóa, khiến npm ci chạy lại.

### 4.1. Thứ tự chỉ thị và phạm vi cache

Các chỉ thị trước một bước RUN tạo nên trạng thái đầu vào cho bước đó. Khi đầu vào thay đổi, cache của bước hiện tại và các bước sau có thể không còn dùng được. Vì thế:

- Đặt các bước ít thay đổi trước các bước thay đổi thường xuyên.
- Copy lockfile và manifest dependency trước source code.
- Chỉ cài dependency sau khi các file khai báo dependency đã được đưa vào build context.
- Đặt bước biên dịch ứng dụng sau các bước cài công cụ và dependency cần thiết.

Thứ tự này cho phép builder tái sử dụng các bước tốn thời gian khi thay đổi chỉ nằm ở source code.

### 4.2. Cache không tự phát hiện mọi thay đổi từ Internet

Một lệnh như RUN apt-get update có thể được dùng lại từ cache nếu khóa cache của bước không thay đổi. Builder không nhất thiết truy cập repository package từ xa để xác định nội dung repository đã thay đổi. Vì vậy, một Dockerfile có thể tiếp tục dùng kết quả cache cũ dù package repository đã cập nhật.

Để quản lý dependency có thể tái lập và cập nhật có chủ đích:

- Dùng lockfile hoặc pin phiên bản package khi phù hợp.
- Kết hợp cập nhật package index và cài package trong cùng RUN.
- Chủ động làm mới cache khi cần kiểm tra bản cập nhật mới.
- Ghi nhận image nền và dependency đã dùng trong mỗi bản phát hành.

Các tùy chọn build có phạm vi khác nhau:

~~~bash
docker build --no-cache -t example/app:dev .
docker build --pull -t example/app:dev .
~~~

Tùy chọn --no-cache buộc thực hiện lại các bước build thay vì dùng cache; --pull yêu cầu kiểm tra và lấy image nền mới theo tham chiếu đã chỉ định. Hai tùy chọn không giống nhau và có thể được dùng kết hợp khi quy trình cập nhật yêu cầu.

## 5. BuildKit RUN mounts: dùng dữ liệu tạm mà không đưa vào image layer

BuildKit mở rộng RUN bằng tùy chọn mount. Các mount này được gắn trong thời gian thực thi một bước RUN; nội dung của mount không tự động được commit vào layer image. Đây là cách hữu ích để dùng cache package, secret, SSH agent, source bind mount hoặc filesystem tạm.

Để dùng cú pháp Dockerfile mới, có thể khai báo frontend:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

Khả năng cụ thể phụ thuộc phiên bản Dockerfile frontend và builder đang sử dụng. Nếu build bằng builder cũ không hỗ trợ cú pháp tương ứng, bước RUN có thể thất bại.

### 5.1. Cache mount

Cache mount giữ dữ liệu cache giữa các lần build nhưng không đưa nội dung cache vào layer của image:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY src/ ./src/
CMD ["python", "src/main.py"]
~~~

Trong ví dụ, pip có thể dùng lại package đã tải ở cache giữa các lần build. Các package được cài vào môi trường Python của image vẫn được ghi vào layer; nội dung cache ở /root/.cache/pip được builder quản lý riêng và không được đóng gói vào image cuối.

Cache mount là dữ liệu tối ưu hiệu năng, không phải nguồn dữ liệu đáng tin cậy duy nhất. Build phải vẫn hoạt động đúng khi cache trống hoặc bị dọn. Không lưu kết quả cần thiết để ứng dụng chạy chỉ trong cache mount.

Với package manager cần khóa truy cập cache trong lúc cập nhật, có thể dùng thuộc tính sharing phù hợp. Ví dụ BuildKit cho phép cấu hình sharing=locked để tuần tự hóa truy cập cache giữa các build đồng thời khi công cụ cần điều đó.

### 5.2. Secret mount

Không truyền mật khẩu hoặc token bằng ARG, ENV hay lệnh echo trong RUN. Giá trị có thể bị lưu trong metadata, history, log hoặc layer. BuildKit hỗ trợ secret mount để cung cấp bí mật tạm thời cho một bước:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=pip_conf,target=/etc/pip.conf pip install -r requirements.txt
~~~

Build có thể truyền secret từ file cục bộ:

~~~bash
docker build --secret id=pip_conf,src=./pip.conf -t example/private-app:dev .
~~~

Secret chỉ được mount trong bước RUN tương ứng và không được tự động lưu vào layer image. Tuy nhiên, lệnh build vẫn có thể làm lộ secret nếu chủ động sao chép nó vào filesystem đích, in nội dung ra log hoặc ghi vào artifact. Cần bảo vệ file nguồn và quyền truy cập log build.

### 5.3. SSH mount

Khi build cần truy cập repository Git riêng qua SSH, có thể chuyển tiếp SSH agent vào một RUN thay vì copy private key vào image:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh git clone git@example.com:team/private-source.git /src
~~~

Build với SSH agent được chuyển tiếp:

~~~bash
docker build --ssh default -t example/private-source:build .
~~~

SSH mount cung cấp agent trong thời gian bước RUN chạy. Không nên ghi private key vào layer hoặc để lại credential trong thư mục build. Cần kiểm tra host key và chính sách truy cập repository như trong môi trường build thông thường.

### 5.4. Bind mount và tmpfs mount

BuildKit còn hỗ trợ bind mount để một bước RUN đọc dữ liệu từ build context hoặc stage khác mà không cần COPY toàn bộ dữ liệu đó vào image layer. Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24 AS build
WORKDIR /src
RUN --mount=type=bind,source=.,target=/src mkdir -p /out && go build -o /out/server ./cmd/server
~~~

Trong ví dụ, source được mount để lệnh build đọc; artifact ghi vào /out nằm ngoài mount nên có thể được giữ lại trong kết quả bước build. Bind mount của RUN mặc định chỉ đọc nếu không bật quyền ghi. Cần xác định chính xác file nào được ghi vào filesystem của stage và file nào chỉ tồn tại trong mount.

Tmpfs mount tạo filesystem tạm trong lúc RUN thực thi:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=tmpfs,target=/tmp mkdir -p /opt/app && generate-temporary-data --output /opt/app/generated
~~~

Dữ liệu nằm trong /tmp bị loại bỏ khi bước RUN kết thúc. File được ghi vào /opt/app/generated nằm ngoài mount có thể được commit vào layer. Tmpfs phù hợp với dữ liệu tạm cần biến mất sau bước build; không dùng nó cho artifact cần chuyển sang stage tiếp theo nếu chưa ghi artifact ra filesystem của stage.

### 5.5. So sánh các kiểu mount

| Kiểu mount | Mục đích | Có tự lưu vào image layer không? |
|---|---|---|
| cache | Tái sử dụng dữ liệu cache giữa các lần build | Nội dung mount không được commit vào layer |
| secret | Cung cấp credential tạm cho một RUN | Secret không được commit tự động |
| ssh | Cung cấp SSH agent cho bước build | Agent không được commit vào layer |
| bind | Đọc dữ liệu nguồn hoặc stage khác trong lúc RUN | Mount không được commit; file ghi ra ngoài mount có thể được lưu |
| tmpfs | Lưu dữ liệu tạm trong bộ nhớ của bước RUN | Nội dung tmpfs không được commit |

Điểm chung là mount cung cấp dữ liệu cho lệnh mà không đưa chính nội dung mount vào layer. Mọi file được lệnh tạo ở vị trí khác trong filesystem stage vẫn có thể trở thành nội dung của layer.

## 6. RUN và quản lý package để tránh layer phình to

Một lỗi phổ biến là cài package trong một RUN rồi dọn cache ở RUN tiếp theo:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
~~~

Các file tạm có thể đã được lưu ở layer trước khi lệnh dọn dẹp chạy. Filesystem hợp nhất không còn hiển thị file đó, nhưng image vẫn mang byte trong layer cũ.

Cách tổ chức tốt hơn:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
~~~

Với Alpine:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl ca-certificates
~~~

Tùy package manager, tùy chọn --no-cache hoặc cách dọn cache khác nhau. Hãy dùng cơ chế đúng của image nền. Việc cài package, dọn index và cache trong cùng RUN giúp layer cuối không giữ lại dữ liệu tạm không cần thiết.

### 6.1. Pin phiên bản và kiểm soát cập nhật

Một image nhỏ chưa chắc là image có thể tái lập. Nếu package manager luôn cài phiên bản mới nhất từ repository, cùng một Dockerfile có thể tạo ra kết quả khác nhau ở những thời điểm khác nhau. Để kiểm soát:

- Pin phiên bản package quan trọng hoặc dùng repository snapshot khi quy trình yêu cầu.
- Khóa dependency ứng dụng bằng lockfile.
- Cập nhật có chủ đích và build lại image khi có bản vá.
- Lưu digest image nền và image kết quả.
- Quét lỗ hổng trên image đã build, không chỉ trên Dockerfile.

Không nên pin phiên bản đến mức bỏ qua cập nhật bảo mật. Cần có quy trình định kỳ đánh giá, cập nhật và phát hành phiên bản mới.

## 7. RUN trong multi-stage build

Multi-stage build cho phép thực thi nhiều bước RUN trong stage build rồi chỉ chuyển artifact cần thiết sang stage runtime. Các công cụ biên dịch, package manager và dependency phục vụ build có thể không xuất hiện trong image cuối.

Ví dụ ứng dụng Go:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server

FROM scratch
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

RUN go mod download và RUN go build tạo kết quả trong stage build. Stage cuối chỉ nhận binary /out/server. Các package compiler, source và cache không được copy sang image runtime nếu không có chỉ thị đưa chúng vào.

Build cache của stage build vẫn có thể được builder giữ để tăng tốc lần build sau. Điều đó không có nghĩa cache trở thành một phần của image runtime. Khi phân tích dung lượng, hãy tách image cuối khỏi dữ liệu cache của builder.

### 7.1. Tạo artifact và dọn file trong cùng bước

Nếu một bước tạo file tạm chỉ phục vụ việc biên dịch, có thể dọn file đó trong cùng RUN sau khi artifact đã được tạo:

~~~dockerfile
RUN make build && install -D -m 0755 build/server /out/server && rm -rf build/tmp
~~~

Các file còn lại sau RUN được ghi vào layer. Nếu stage runtime chỉ cần server, cách rõ ràng hơn thường là dùng stage riêng và chỉ COPY artifact cần thiết sang stage cuối.

## 8. Đo và quan sát ảnh hưởng của RUN

Có thể dùng một số lệnh để quan sát image sau build:

~~~bash
docker build -t example/app:run-layer .
docker image ls example/app
docker image inspect example/app:run-layer
docker system df -v
~~~

Các công cụ như docker history có thể giúp xem lịch sử layer theo lệnh build:

~~~bash
docker history example/app:run-layer
docker history --no-trunc example/app:run-layer
~~~

Kết quả history hiển thị các bước tạo image, kích thước layer được báo cáo và lệnh liên quan. Một số bước có thể hiển thị kích thước 0 B vì chỉ thay đổi metadata hoặc không tạo filesystem diff đáng kể. History không phải bản sao đầy đủ của Dockerfile gốc và không thay thế việc kiểm tra manifest/layer.

### 8.1. Thử nghiệm hai cách viết Dockerfile

Tạo hai image thử nghiệm từ cùng một image nền. Bản thứ nhất cài package rồi xóa cache ở RUN riêng:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*
~~~

Bản thứ hai cài package và dọn danh sách trong cùng RUN:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
~~~

Build cả hai với tag khác nhau, sau đó dùng docker history và docker image ls để so sánh. Bản thứ hai thường có layer cài đặt nhỏ hơn vì file danh sách package được xóa trước khi layer được commit. Kết quả chính xác phụ thuộc package, phiên bản repository, image nền và builder.

Khi so sánh, cần dùng cùng image nền và điều kiện build tương đương. Nếu một build lấy package cache hoặc dùng phiên bản package khác, kết quả kích thước không còn phản ánh riêng cách tổ chức RUN.

## 9. Những sai lầm thường gặp

**“Xóa file ở RUN sau sẽ làm image nhỏ lại.”** File có thể bị che khỏi filesystem cuối nhưng byte ở layer trước vẫn tồn tại. Tạo và dọn file tạm trong cùng RUN hoặc dùng mount phù hợp.

**“RUN là lệnh khởi động ứng dụng.”** RUN chạy trong lúc build. CMD và ENTRYPOINT xác định lệnh khi tạo container.

**“Mọi RUN phải gộp thành một chỉ thị.”** Gộp thao tác phụ thuộc nhau giúp giảm dữ liệu tạm và layer thừa; giữ bước độc lập riêng giúp Dockerfile dễ đọc và tận dụng cache.

**“RUN luôn chạy lại khi repository package có cập nhật.”** Cache không tự kiểm tra mọi thay đổi từ nguồn bên ngoài. Cần làm mới cache hoặc thiết kế quy trình cập nhật dependency có chủ đích.

**“Dùng exec form thì shell operator vẫn hoạt động.”** Exec form gọi trực tiếp executable. Muốn dùng &&, pipe hoặc biến shell, cần gọi shell tường minh.

**“Cache mount được đóng gói vào image.”** Nội dung cache mount được builder quản lý riêng; file được lệnh ghi ra ngoài mount vẫn có thể nằm trong layer.

**“Secret mount bảo đảm bí mật không thể bị lộ.”** Secret không được commit tự động, nhưng lệnh build vẫn có thể in hoặc sao chép secret vào layer hay log. Cần bảo vệ cách sử dụng.

**“Build cache và layer image là cùng một vùng lưu trữ.”** Cache có thể chứa kết quả trung gian không nằm trong image cuối. Hãy đo riêng cache và image.

## 10. Quy trình thiết kế RUN trong Dockerfile

Khi viết Dockerfile, có thể áp dụng trình tự sau:

1. Chọn image nền và phiên bản phù hợp với môi trường build hoặc runtime.
2. Copy lockfile và file khai báo dependency trước source code để cache hiệu quả.
3. Dùng RUN để cài công cụ và dependency cần thiết; gộp thao tác cài đặt với dọn file tạm trong cùng bước khi phù hợp.
4. Dùng cache mount để tái sử dụng package cache mà không đưa cache vào image.
5. Dùng secret hoặc SSH mount cho credential cần thiết trong lúc build; không ghi bí mật vào layer.
6. Dùng multi-stage build để tách compiler và công cụ build khỏi image runtime.
7. Chỉ copy artifact và tài nguyên ứng dụng cần thiết sang stage cuối.
8. Build, xem history và dung lượng image; kiểm tra kết quả trong điều kiện build có thể tái lập.
9. Cập nhật dependency và image nền theo quy trình bảo mật, sau đó phát hành image mới có digest được ghi nhận.

Một Dockerfile được tổ chức tốt giúp mỗi RUN có mục đích rõ ràng, cache được tận dụng đúng chỗ và dữ liệu tạm không bị lưu vào image cuối. Kết hợp shell form hoặc exec form phù hợp, cache mount, secret mount và multi-stage build sẽ giúp kiểm soát tốt hơn cả thời gian build lẫn dung lượng phát hành.
