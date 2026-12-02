# Vai trò của BuildKit và cách đọc log các bước build

Quá trình build container image có thể gồm nhiều công việc: đọc Dockerfile, chuẩn bị build context, tải image nền, cài dependency, biên dịch ứng dụng, tạo filesystem layer và xuất image. Khi build chậm hoặc thất bại, log cho biết công cụ đang thực hiện bước nào, bước nào được lấy từ cache và lỗi xuất hiện ở đâu. BuildKit là build engine hiện đại của Docker, giúp tổ chức các bước build thành đồ thị, thực thi các công việc độc lập song song, tái sử dụng cache và hỗ trợ các tính năng bảo mật như secret mount.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào vai trò của BuildKit và kỹ năng đọc build log để hiểu tiến độ, cache, stage, lỗi và cách điều tra một lần build không thành công.

## 1. BuildKit là gì và nằm ở đâu trong quy trình build?

BuildKit là hệ thống thực thi việc build image. Docker CLI hoặc Buildx gửi yêu cầu build đến builder; BuildKit xử lý định nghĩa build, giải quyết dependency giữa các bước, thực thi tác vụ và xuất kết quả thành image hoặc một dạng artifact khác.

Có thể hình dung luồng cơ bản:

~~~text
Docker CLI / Buildx
        |
        | Dockerfile + build context + build options
        v
Dockerfile frontend
        |
        | chuyển Dockerfile thành build graph (LLB)
        v
BuildKit solver
        |
        +------> kiểm tra cache
        |
        +------> chạy các tác vụ cần thiết
        |          | tải base image
        |          | thực thi RUN
        |          | xử lý COPY / ADD
        |          | chạy các stage độc lập
        |
        v
Exporter
        |
        +------> container image / OCI image
        +------> local filesystem hoặc output khác
~~~

Các thành phần chính:

- **Client:** công cụ gửi yêu cầu build, ví dụ Docker CLI hoặc Docker Buildx.
- **Builder:** môi trường thực thi build. Builder có thể chạy trong Docker Engine, Docker Desktop, container hoặc một môi trường từ xa.
- **Dockerfile frontend:** đọc cú pháp Dockerfile và chuyển các chỉ thị thành mô hình build mà BuildKit hiểu.
- **LLB (Low-Level Build):** biểu diễn build dưới dạng đồ thị các thao tác và dependency.
- **Solver:** xác định thứ tự thực thi, tìm cache phù hợp và phối hợp các tác vụ.
- **Worker:** thực hiện các thao tác như chạy lệnh, truy cập snapshot filesystem và xử lý nội dung.
- **Exporter:** đóng gói kết quả thành image hoặc xuất theo định dạng/đích được cấu hình.

BuildKit là thành phần build image, không phải container runtime dùng để khởi chạy container sau khi image được tạo. Sau build, Docker Engine hoặc runtime tương ứng mới tạo và chạy container từ image.

## 2. Vì sao BuildKit được dùng thay cho cách build tuần tự cũ?

BuildKit cải thiện quy trình build ở một số điểm:

1. **Mô hình đồ thị dependency:** các thao tác được biểu diễn theo quan hệ phụ thuộc. Những bước độc lập có thể chạy song song thay vì luôn phải chờ một chuỗi tuần tự.
2. **Cache theo nội dung và đầu vào:** builder có thể tái sử dụng kết quả của bước trước nếu các đầu vào liên quan không thay đổi.
3. **Chỉ thực thi phần cần thiết:** các stage không được dùng làm đầu ra và không phải dependency của stage đích có thể được bỏ qua.
4. **Tối ưu truyền và xử lý dữ liệu:** build context, layer và cache có thể được xử lý hiệu quả hơn.
5. **Tính năng mount trong lúc build:** hỗ trợ cache mount, secret mount, SSH mount và bind mount để cung cấp dữ liệu cho bước build mà không nhất thiết đóng gói dữ liệu đó vào image.
6. **Build đa nền tảng và nhiều kiểu output:** phối hợp các builder và exporter để tạo image cho nhiều kiến trúc hoặc xuất artifact.

BuildKit không làm mọi lần build tự động nhanh hơn trong mọi trường hợp. Kết quả còn phụ thuộc cấu trúc Dockerfile, cache có sẵn, kích thước build context, tốc độ mạng, tài nguyên builder và dependency của dự án. Một Dockerfile có bước cài đặt lớn nhưng cache luôn bị vô hiệu hóa vẫn có thể build chậm.

## 3. Build graph, LLB và thực thi song song

Dockerfile thường được viết theo thứ tự từ trên xuống, nhưng BuildKit phân tích các chỉ thị và tạo đồ thị dependency. Một bước chỉ có thể chạy khi các đầu vào mà nó phụ thuộc đã sẵn sàng. Những nhánh độc lập có thể được thực thi song song.

Ví dụ Dockerfile multi-stage:

~~~dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
WORKDIR /app
COPY --from=build /out/service /app/service
ENTRYPOINT ["/app/service"]

FROM alpine:3.20 AS tools
RUN apk add --no-cache curl
~~~

Nếu build target là **runtime**, stage **tools** không được tham chiếu và không cần thiết cho kết quả. BuildKit có thể bỏ qua stage tools. Nếu hai nhánh stage độc lập cùng cần được giải quyết, builder có thể thực hiện các bước liên quan song song khi tài nguyên cho phép.

LLB biểu diễn các thao tác build và quan hệ phụ thuộc ở mức thấp hơn Dockerfile. Nhờ đồ thị này, BuildKit có thể phân tích phần nào cần thực thi, phần nào có thể lấy từ cache và phần nào có thể chạy đồng thời. Người dùng thường không cần viết LLB trực tiếp; Dockerfile frontend tạo ra nó từ Dockerfile.

Log có thể cho thấy nhiều bước cùng tiến triển hoặc hoàn tất theo thứ tự khác với thứ tự dòng Dockerfile. Điều này không nhất thiết là lỗi. Hãy đọc dependency và tên stage trong log để hiểu BuildKit đang thực hiện nhánh nào.

## 4. Bật và chọn BuildKit builder

Trên các phiên bản Docker hiện đại, BuildKit thường là backend build mặc định. Docker Buildx cung cấp giao diện để quản lý builder và thực hiện các kiểu build nâng cao.

Kiểm tra phiên bản:

~~~bash
docker version
docker buildx version
~~~

Liệt kê builder:

~~~bash
docker buildx ls
~~~

Xem thông tin builder đang được chọn:

~~~bash
docker buildx inspect
~~~

Nếu cần tạo builder riêng dùng driver docker-container:

~~~bash
docker buildx create --name lab-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Builder này sử dụng BuildKit chạy trong container do Buildx quản lý. Tùy cấu hình và nền tảng, builder có thể cần tải image BuildKit hoặc khởi tạo môi trường lần đầu.

Chuyển lại builder khác bằng:

~~~bash
docker buildx use default
~~~

Tên builder có sẵn tùy môi trường. Hãy xem kết quả **docker buildx ls** trước khi chọn. Một builder từ xa hoặc builder container có cache riêng; đổi builder có thể khiến cache cục bộ trước đó không còn được dùng.

## 5. Chạy build và chọn chế độ hiển thị tiến độ

Lệnh build cơ bản:

~~~bash
docker buildx build -t demo-app:1.0 .
~~~

Buildx hỗ trợ các kiểu hiển thị tiến độ:

| Chế độ | Cách hiển thị | Khi nên dùng |
|---|---|---|
| **auto** | Tự chọn kiểu phù hợp với terminal | Dùng thông thường |
| **tty** | Cập nhật tiến độ dạng giao diện terminal động | Theo dõi trực tiếp trong terminal tương tác |
| **plain** | In log dạng văn bản tuần tự, dễ lưu và tìm kiếm | Debug, CI log hoặc chia sẻ lỗi |
| **rawjson** | Xuất các sự kiện tiến độ dưới dạng JSON | Tích hợp với công cụ xử lý log |

Để đọc log rõ ràng trong CI hoặc khi cần lưu lại:

~~~bash
docker buildx build --progress=plain -t demo-app:1.0 .
~~~

Có thể đặt chế độ tiến độ qua biến môi trường **BUILDKIT_PROGRESS** trong những môi trường hỗ trợ. Tuy nhiên, với một lần chạy cần tái lập và dễ đọc, ghi trực tiếp **--progress=plain** trong câu lệnh thường rõ ràng hơn.

Chế độ TTY có thể cập nhật cùng một dòng hoặc vùng hiển thị liên tục. Khi log được thu vào CI, các ký tự điều khiển terminal có thể khiến output khó đọc. Chế độ plain in từng sự kiện thành dòng riêng, phù hợp để tìm step ID, thông báo CACHED và đoạn lỗi.

## 6. Đọc cấu trúc log BuildKit

Một đoạn log plain có thể trông như sau:

~~~text
#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 412B done
#2 [internal] load metadata for docker.io/library/alpine:3.20
#2 DONE 1.2s
#3 [internal] load .dockerignore
#3 transferring context: 88B done
#4 [1/4] FROM docker.io/library/alpine:3.20
#4 resolve docker.io/library/alpine:3.20 done
#5 [2/4] WORKDIR /app
#5 CACHED
#6 [3/4] COPY app.jar /app/app.jar
#6 DONE 0.1s
#7 [4/4] ENTRYPOINT ["java","-jar","/app/app.jar"]
#7 DONE 0.0s
#8 exporting to image
#8 naming to docker.io/library/demo-app:1.0 done
#8 DONE 0.2s
~~~

Các phần thường thấy:

- **#1, #2, ...:** ID của một vertex hoặc tác vụ trong build graph. Đây là nhãn để liên kết các dòng log của cùng một bước, không phải số dòng Dockerfile.
- **Tên trong ngoặc vuông:** mô tả stage hoặc loại thao tác, ví dụ [internal], [1/4], [build 3/6].
- **Mô tả tác vụ:** cho biết builder đang tải metadata, chuyển build context, chạy lệnh hoặc xuất image.
- **CACHED:** kết quả bước được lấy từ cache, lệnh không cần thực thi lại theo cách thông thường.
- **DONE:** tác vụ đã hoàn tất; thời gian sau DONE là thời lượng được báo cáo cho tác vụ.
- **transferring ...:** lượng dữ liệu được chuyển trong thao tác đó, chẳng hạn Dockerfile hoặc build context.
- **ERROR:** tác vụ thất bại; các dòng trước đó thường cho biết stage và command liên quan.

ID của step có thể được tham chiếu ở nhiều dòng. Khi log song song, các dòng của các step khác nhau có thể xen kẽ. Hãy nhóm theo ID để đọc trọn diễn biến của một tác vụ.

## 7. Nhận diện các bước nội bộ và các bước Dockerfile

Log không chỉ hiển thị các chỉ thị RUN, COPY hoặc WORKDIR. BuildKit còn có các bước nội bộ:

| Nhãn log thường gặp | Ý nghĩa |
|---|---|
| **load build definition** | Đọc Dockerfile hoặc build definition |
| **load .dockerignore** | Đọc quy tắc loại trừ khỏi build context |
| **load metadata for ...** | Lấy thông tin image nền từ registry hoặc cache |
| **load build context** | Chuẩn bị các tệp được gửi vào builder |
| **FROM ...** | Giải quyết image nền cho stage |
| **RUN ...** | Thực thi lệnh trong môi trường build |
| **COPY ...** / **ADD ...** | Đưa nội dung vào filesystem của stage |
| **exporting layers** | Chuẩn bị hoặc ghi các layer của image |
| **exporting manifest** | Xuất manifest của image |
| **naming to ...** | Gắn tên/tag cho kết quả xuất |
| **unpacking to ...** | Giải nén hoặc nạp image vào image store đích |

Một dòng [internal] không có nghĩa Dockerfile chứa chỉ thị tên internal. Đó là bước do builder thực hiện để chuẩn bị hoặc xuất kết quả.

Số thứ tự như [2/5] thường biểu thị vị trí một thao tác trong stage theo cách BuildKit trình bày, không phải số dòng tuyệt đối của Dockerfile. Khi Dockerfile có nhiều stage, tên stage như **build**, **runtime** hoặc **test** giúp phân biệt các nhánh.

## 8. Hiểu CACHED và cơ chế cache

Khi một bước được đánh dấu **CACHED**, BuildKit đã tìm thấy kết quả có thể tái sử dụng cho đầu vào của bước đó. Điều này tránh thực thi lại thao tác, chẳng hạn cài dependency hoặc biên dịch.

Ví dụ:

~~~text
#4 [build 2/6] WORKDIR /src
#4 CACHED
#5 [build 3/6] COPY go.mod go.sum ./
#5 CACHED
#6 [build 4/6] RUN go mod download
#6 CACHED
#7 [build 5/6] COPY . .
#7 DONE 0.2s
#8 [build 6/6] RUN go build -o /out/service ./cmd/service
#8 DONE 4.8s
~~~

Trong ví dụ, các bước chuẩn bị thư mục và dependency được lấy từ cache. Thay đổi trong source code làm bước COPY source và bước build binary cần chạy lại.

Cache của một bước phụ thuộc vào nội dung và metadata của các đầu vào liên quan, command, môi trường, mount và các yếu tố khác theo loại thao tác. Không nên chỉ dựa vào timestamp hoặc giả định mọi thay đổi trong project đều làm cache mất hiệu lực. Hãy đọc step đầu tiên không còn CACHED để xác định nơi cache bắt đầu bị vô hiệu hóa.

Các yếu tố thường khiến cache bị miss:

- Tệp được COPY hoặc ADD thay đổi.
- Nội dung build context liên quan đến bước thay đổi.
- Command RUN thay đổi.
- Image nền hoặc tham chiếu đầu vào thay đổi.
- Build argument được dùng trong bước thay đổi.
- Mount hoặc tùy chọn thực thi của bước thay đổi.
- Cache không có trong builder đang dùng hoặc đã bị dọn.

Cache miss không đồng nghĩa với lỗi. Nó chỉ có nghĩa builder cần thực hiện lại tác vụ. Nếu một bước tốn nhiều thời gian thường xuyên bị chạy lại, hãy xem lại thứ tự Dockerfile và cách tách dependency khỏi source code.

## 9. Đọc log khi build có nhiều stage

Với Dockerfile multi-stage, log có thể hiển thị tên stage trong dấu ngoặc vuông:

~~~dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist /usr/share/nginx/html
~~~

BuildKit có thể hiển thị các nhãn như [deps 1/3], [build 2/4] và [runtime 1/1]. Nhãn cho biết bước thuộc stage nào. Điều này hữu ích khi nhiều stage cùng thực thi hoặc có một stage thất bại.

Build target cụ thể:

~~~bash
docker buildx build --progress=plain --target build -t frontend-build .
~~~

Khi chỉ build target **build**, stage runtime không nhất thiết được thực hiện nếu nó không phải dependency của target. BuildKit có thể bỏ qua stage không liên quan. Vì vậy, việc không thấy một stage trong log không tự động có nghĩa Dockerfile bị bỏ sót.

## 10. Phân tích lỗi từ log

Khi build thất bại, tìm:

1. Step ID có thông báo ERROR hoặc exit code khác 0.
2. Tên stage và thao tác ngay trước lỗi.
3. Command đầy đủ được BuildKit thực thi.
4. Output từ tiến trình con, ví dụ compiler, package manager hoặc shell.
5. Những bước phụ thuộc bị hủy sau khi lỗi xuất hiện.

Ví dụ:

~~~text
#8 [build 5/6] RUN npm run build
#8 0.412 > frontend@1.0.0 build
#8 0.412 > tsc && vite build
#8 2.137 src/main.ts(18,7): error TS2322: Type 'string' is not assignable to type 'number'.
#8 ERROR: process "/bin/sh -c npm run build" did not complete successfully: exit code: 2
~~~

Ở đây:

- Step **#8** thuộc stage **build**.
- Thao tác lỗi là **RUN npm run build**.
- Lỗi cụ thể đến từ TypeScript compiler tại **src/main.ts**.
- Exit code 2 cho biết tiến trình build thất bại.

Không nên chỉ đọc dòng cuối cùng. Dòng cuối thường tóm tắt lỗi; thông tin nguyên nhân nằm trong output của command ở các dòng trước đó.

Một số nhóm lỗi và cách kiểm tra:

| Nhóm lỗi | Dấu hiệu trong log | Hướng xử lý |
|---|---|---|
| Build context | Không tìm thấy tệp khi COPY | Kiểm tra build context, đường dẫn tương đối và .dockerignore |
| Image nền/registry | Lỗi resolve hoặc tải metadata | Kiểm tra tên image, tag, xác thực và kết nối registry |
| Package manager | Không tải được package hoặc repository | Kiểm tra DNS, proxy, mirror và phiên bản dependency |
| Compiler/test | Lỗi cú pháp, type hoặc test fail | Đọc output của compiler/test và tái hiện command |
| Quyền filesystem | Permission denied | Kiểm tra USER, ownership và quyền thư mục |
| Thiếu tài nguyên | OOM, process bị kill hoặc timeout | Kiểm tra RAM, CPU, giới hạn builder và kích thước tác vụ |
| Export image | Lỗi ghi image hoặc không đủ dung lượng | Kiểm tra exporter, image store và dung lượng đĩa |

## 11. Dùng --no-cache và --pull đúng mục đích

Hai tùy chọn thường bị nhầm:

- **--no-cache:** không tái sử dụng cache cho các bước build thông thường. Hữu ích khi cần kiểm tra lại các thao tác build mà cache có thể che khuất, nhưng làm build chậm hơn.
- **--pull:** yêu cầu kiểm tra hoặc tải phiên bản mới hơn của image nền được tham chiếu. Nó không đồng nghĩa với bỏ toàn bộ build cache.

Ví dụ:

~~~bash
docker buildx build --progress=plain --no-cache -t demo-app:debug .
~~~

Build lại với pull:

~~~bash
docker buildx build --progress=plain --pull -t demo-app:latest .
~~~

Kết hợp cả hai:

~~~bash
docker buildx build --progress=plain --pull --no-cache -t demo-app:debug .
~~~

Nếu tag base image thay đổi, **--pull** có thể khiến đầu vào stage thay đổi và cache phụ thuộc vào base image đó không còn dùng được. Nếu cần build tái lập, cân nhắc pin image nền theo digest và quản lý việc cập nhật digest có chủ đích.

## 12. Cache mount, secret mount và SSH mount

BuildKit hỗ trợ mount tài nguyên trong lúc chạy một bước build. Những mount này giúp tăng tốc hoặc cung cấp thông tin nhạy cảm mà không phải đưa trực tiếp vào filesystem cuối của image.

### Cache mount

Ví dụ với npm:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
RUN npm run build
~~~

Cache mount lưu dữ liệu cache package manager trong vùng cache do builder quản lý. Nó có thể tồn tại qua nhiều lần build tùy builder và chính sách dọn cache, nhưng không trở thành nội dung filesystem của image theo cách COPY thông thường.

Log có thể cho thấy bước RUN được thực thi lại nhưng package manager tải ít dữ liệu hơn nhờ cache mount. Điều này khác với dòng **CACHED** của cả bước: cache mount giúp lệnh chạy nhanh hơn, còn CACHED nghĩa là toàn bộ kết quả bước có thể được tái sử dụng.

### Secret mount

Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=repo_token TOKEN="$(cat /run/secrets/repo_token)" && fetch-private-dependency "$TOKEN"
~~~

Cấp secret khi build:

~~~bash
docker buildx build --secret id=repo_token,src=./repo_token.txt --progress=plain -t private-app:1.0 .
~~~

Secret được mount tạm cho bước RUN. Không in giá trị secret ra log và không sao chép secret vào image. BuildKit giúp tránh việc secret trở thành một layer chỉ vì được truyền vào mount, nhưng ứng dụng build vẫn có thể vô tình ghi secret ra file hoặc log nếu command không được thiết kế cẩn thận.

### SSH mount

SSH mount có thể cấp SSH agent hoặc khóa phù hợp cho bước lấy dependency từ repository riêng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh git clone git@example.com:team/private-lib.git /src/private-lib
~~~

Build với SSH agent:

~~~bash
docker buildx build --ssh default --progress=plain -t app-with-private-lib .
~~~

SSH mount chỉ cung cấp khả năng truy cập trong bước được khai báo. Không đưa private key vào build context hoặc COPY vào image.

## 13. Đọc log khi build trong CI

Trong CI, log cần dễ lưu, tìm kiếm và liên kết với commit. Chế độ plain thường phù hợp:

~~~bash
docker buildx build --progress=plain --tag registry.example.com/team/app:$GIT_COMMIT --push .
~~~

Nên ghi lại:

- Commit hoặc revision của source code.
- Builder và phiên bản công cụ.
- Image reference, tag và digest đầu ra.
- Các build argument không nhạy cảm có ảnh hưởng đến kết quả.
- Step ID, stage và command thất bại nếu build lỗi.
- Thời gian build và các bước thường xuyên bị cache miss.

Không lưu token, mật khẩu hoặc nội dung secret vào log. Nếu log có thông tin nhạy cảm, điều chỉnh command để che giá trị trước khi in và cấu hình quyền truy cập log của CI.

Với Buildx, có thể dùng tùy chọn metadata file để lưu thông tin kết quả build theo định dạng JSON:

~~~bash
docker buildx build --progress=plain --metadata-file build-metadata.json --tag demo-app:1.0 .
~~~

Metadata file bổ sung thông tin kết quả build; nó không thay thế log chi tiết và cần được lưu như artifact nếu quy trình cần truy vết. Tùy exporter và cấu hình, image có thể được nạp vào local image store, đẩy lên registry hoặc chỉ tạo output ở một đích khác.

## 14. BuildKit cache ở builder và chia sẻ cache

Cache có thể nằm trong builder cục bộ, builder container hoặc builder từ xa. Nếu chuyển builder, đổi CI runner hoặc dọn builder, cache trước đó có thể không còn sẵn.

Buildx hỗ trợ nhập và xuất cache với các backend phù hợp. Ví dụ dùng registry cache:

~~~bash
docker buildx build --progress=plain --cache-from type=registry,ref=registry.example.com/team/app:buildcache --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max --tag registry.example.com/team/app:1.0 --push .
~~~

**--cache-from** khai báo nguồn cache có thể nhập. **--cache-to** chỉ định nơi xuất cache. Chế độ **mode=max** có thể lưu nhiều kết quả cache hơn, bao gồm cả intermediate stage, tùy backend. Cache registry là tài nguyên build, không phải image runtime mà người dùng triển khai.

Khi log đột nhiên mất nhiều dòng CACHED sau khi chuyển CI runner, hãy kiểm tra builder đang dùng, cache-from/cache-to, quyền truy cập registry cache và tính tương thích của cache. Đừng vội thay đổi Dockerfile nếu nguyên nhân chỉ là runner không có cache trước đó.

## 15. Quy trình thực hành đọc log

Tạo một Dockerfile nhỏ để quan sát:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
WORKDIR /app
COPY message.txt /app/message.txt
RUN cat /app/message.txt
CMD ["cat", "/app/message.txt"]
~~~

Tạo tệp **message.txt** trong build context với nội dung bất kỳ, rồi build:

~~~bash
docker buildx build --progress=plain --load -t buildkit-lab:1.0 .
~~~

Đọc log và xác định:

1. Step nào tải Dockerfile, .dockerignore và build context?
2. Step nào resolve image nền?
3. Step nào tương ứng với WORKDIR, COPY và RUN?
4. Step nào được đánh dấu CACHED khi build lại mà không thay đổi đầu vào?
5. Step nào chạy lại khi thay nội dung message.txt?
6. Có bước export image hoặc load image vào local store nào?

Build lần thứ hai:

~~~bash
docker buildx build --progress=plain --load -t buildkit-lab:1.0 .
~~~

Khi không thay đổi đầu vào, nhiều bước có thể được lấy từ cache. Sau đó sửa **message.txt** và build lại. Bước COPY có thể mất cache và bước RUN phụ thuộc vào nội dung file cũng cần thực thi lại. Những bước độc lập hoặc không bị ảnh hưởng vẫn có thể dùng cache.

Nếu muốn quan sát toàn bộ lệnh được thực hiện lại, thử:

~~~bash
docker buildx build --progress=plain --no-cache --load -t buildkit-lab:debug .
~~~

Sau khi thực hành, có thể xóa image lab:

~~~bash
docker image rm buildkit-lab:1.0 buildkit-lab:debug
~~~

## 16. Checklist khi đọc log và điều tra build

Khi build chậm hoặc lỗi, hãy kiểm tra:

- Builder đang dùng là builder nào và có hoạt động không.
- Build context và .dockerignore có đúng phạm vi không.
- Image nền có resolve và tải metadata thành công không.
- Step ID và tên stage của bước đang chạy hoặc thất bại.
- Bước nào được đánh dấu CACHED và bước đầu tiên bị cache miss.
- Các stage độc lập có thể chạy song song hay đang chờ dependency.
- Output của command ngay trước thông báo ERROR và exit code.
- Lỗi thuộc mạng, package manager, compiler, quyền, tài nguyên hay exporter.
- Có đang dùng cache từ builder khác hoặc cache registry không.
- Secret và SSH credential có được mount đúng cách và không bị in vào log.
- Image đầu ra được load, push hay export tới đích nào.
- Log CI có đủ commit, builder, image digest và thông tin tái lập nhưng không lộ secret.

## Kết luận

BuildKit là build engine phân tích định nghĩa build thành đồ thị LLB, giải quyết dependency, tái sử dụng cache và thực thi các bước cần thiết. Log của BuildKit mô tả tiến trình theo step ID và stage; **CACHED** cho biết kết quả được tái sử dụng, **DONE** cho biết tác vụ hoàn tất, còn **ERROR** cần được đọc cùng output của command và exit code. Dùng **--progress=plain** giúp log dễ tìm kiếm trong terminal và CI. Khi kết hợp việc đọc log với hiểu builder, cache, multi-stage và mount, người vận hành có thể xác định chính xác build đang chờ ở đâu, vì sao cache miss và bước nào gây lỗi.
