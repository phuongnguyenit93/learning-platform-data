# Xuất, nhập và chia sẻ cache build trong môi trường làm việc nhóm

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, cache không chỉ giúp một máy phát triển build nhanh hơn. Khi nhiều thành viên hoặc nhiều runner CI cùng xây dựng một image, việc xuất cache ra nơi lưu trữ dùng chung rồi nhập lại ở lần build sau có thể giảm đáng kể thời gian cài dependency, biên dịch và tạo artifact.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nhóm phát triển cần hiểu image layers, build context, runtime và quy trình phân phối image. Cache build là dữ liệu hỗ trợ quá trình tạo image; nó giúp tái sử dụng kết quả của các bước đã chạy, nhưng không thay thế image phát hành, dependency lockfile, kiểm thử hay thông tin nguồn gốc artifact. Muốn chia sẻ cache an toàn, nhóm phải chọn backend phù hợp, phân quyền truy cập, tổ chức cache theo nhánh và kiểm soát việc cập nhật cache.

## 1. Vì sao cần chia sẻ build cache?

Docker builder có thể lưu kết quả các bước build trên máy cục bộ. Khi build lại với cùng đầu vào, builder có thể dùng kết quả cũ thay vì chạy lại lệnh. Tuy nhiên, cache cục bộ thường gắn với builder hoặc máy đã tạo ra nó.

Trong môi trường nhóm, có thể gặp các tình huống:

- Thành viên mới clone repository và phải tải, cài toàn bộ dependency.
- Runner CI được tạo mới cho mỗi pipeline nên không có cache từ lần chạy trước.
- Nhiều nhánh cùng build một image với phần lớn dependency giống nhau.
- Một nhóm có nhiều kiến trúc hoặc nhiều môi trường build.
- Build nhiều stage, trong đó các stage trung gian tốn thời gian nhưng không xuất hiện trong image cuối.

Nếu cache chỉ nằm trên một máy, những máy khác phải thực hiện lại các bước đó. Xuất cache sang registry, thư mục chia sẻ hoặc backend cache của CI giúp builder khác nhập kết quả đã có và tiếp tục build từ điểm phù hợp.

Ví dụ luồng làm việc:

~~~text
                 Repository và Dockerfile
                           |
             +-------------+-------------+
             |                           |
             v                           v
       Developer A                   CI runner
             |                           |
       BuildKit builder              BuildKit builder
             |                           |
       Import cache  <------------  Import cache
             |                           |
       Build image                    Build image
             |                           |
       Export cache  ------------>  Export cache
             |                           |
             +------ Registry/cache -----+
                           |
                    Các lần build sau
~~~

Cache được chia sẻ theo nội dung và phụ thuộc của từng bước. Một builder mới có thể nhập cache nhưng vẫn phải chạy lại những bước có đầu vào khác, không có bản cache phù hợp hoặc phụ thuộc vào trạng thái riêng của môi trường.

## 2. Phân biệt các loại cache

Trước khi chọn cách chia sẻ, cần phân biệt các loại cache thường gặp trong quá trình build.

### 2.1. Layer build cache

Layer build cache lưu kết quả của những bước Dockerfile như RUN, COPY hoặc ADD. Nếu đầu vào của một bước phù hợp với cache, builder có thể tái sử dụng kết quả đã tạo.

Ví dụ:

~~~dockerfile
FROM node:22-bookworm-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build
~~~

Khi source thay đổi nhưng manifest và lockfile giữ nguyên, builder có thể dùng lại cache của bước cài dependency. Layer cache là đối tượng chính thường được xuất và nhập bằng các cache exporter/importer của BuildKit.

### 2.2. Cache mount của BuildKit

Cache mount là thư mục cache được gắn tạm vào một bước RUN, ví dụ thư mục npm cache:

~~~dockerfile
RUN --mount=type=cache,target=/root/.npm npm ci
~~~

Cache mount giúp package manager tái sử dụng file tải xuống khi bước RUN phải chạy lại. Nó khác với layer cache: layer cache có thể bỏ qua cả bước RUN, còn cache mount hỗ trợ bước RUN thực thi nhanh hơn bằng dữ liệu tải xuống đã lưu.

Không nên mặc định nội dung cache mount đã được đưa vào cache export bên ngoài. Cache mount được quản lý riêng bởi builder và hành vi lưu giữ phụ thuộc loại builder/backend. Build phải vẫn thành công khi cache mount rỗng hoặc khi runner chuyển sang máy mới.

### 2.3. Cache cục bộ của builder

Builder thường giữ cache trên máy hoặc trong môi trường BuildKit mà nó quản lý. Cache cục bộ có tốc độ truy cập tốt, nhưng không tự động xuất hiện trên máy khác.

Cache cục bộ phù hợp cho build lặp lại trên cùng máy. Đối với CI runner dùng một lần hoặc nhóm nhiều máy, cần một backend chia sẻ hoặc quy trình xuất/nhập cache.

### 2.4. Cache bên ngoài

BuildKit hỗ trợ các kiểu cache exporter/importer phổ biến:

| Backend | Cách lưu | Trường hợp sử dụng |
|---|---|---|
| local | Thư mục theo định dạng OCI image layout trên filesystem | Chia sẻ qua ổ đĩa, artifact CI hoặc file archive |
| registry | Cache được lưu trong một tham chiếu registry riêng | Nhiều developer và runner CI cùng truy cập |
| inline | Metadata cache được nhúng vào image đã xuất | Cấu hình đơn giản, gắn cache với image |
| gha | Cache backend của GitHub Actions | Pipeline chạy trong GitHub Actions |

Không phải mọi builder đều hỗ trợ mọi exporter. Các exporter như registry và local thường được sử dụng với Buildx/BuildKit; backend GHA cần môi trường GitHub Actions cung cấp thông tin xác thực và runtime tương ứng.

## 3. Buildx và BuildKit là nền tảng chia sẻ cache

Docker Buildx là giao diện build mở rộng sử dụng BuildKit. Các tùy chọn --cache-from và --cache-to cho phép nhập cache từ backend và xuất cache sau khi build.

Trên máy phát triển hoặc runner CI, có thể tạo builder dùng driver docker-container:

~~~bash
docker buildx create --name team-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Driver docker-container chạy BuildKit trong một container riêng và hỗ trợ các tính năng cache exporter phổ biến. Có thể kiểm tra builder đang được chọn:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Một số cấu hình Docker mặc định có thể dùng driver docker. Khả năng exporter được hỗ trợ phụ thuộc driver, phiên bản Buildx và cấu hình image store. Nếu exporter báo không hỗ trợ, hãy kiểm tra driver và phiên bản thay vì cho rằng cú pháp cache đã sai.

Lệnh build dùng Buildx có thể chỉ rõ cache nguồn và cache đích:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  -t registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

Trong ví dụ:

- --cache-from yêu cầu builder nhập cache từ registry.
- --cache-to yêu cầu xuất cache sau build.
- mode=max cho phép xuất cache của các stage trung gian, hữu ích với multi-stage build.
- -t đặt tên cho image phát hành.
- --push đẩy image đầu ra lên registry.

Tham chiếu buildcache-main là nơi lưu cache, không phải tag image production. Nên tách rõ cache reference và image reference để tránh triển khai nhầm cache như ứng dụng.

## 4. Xuất và nhập cache qua registry

Registry là backend phù hợp khi nhiều máy cần truy cập cache qua mạng. Các thành viên có thể nhập cache trước khi build và xuất cache mới sau khi hoàn thành.

### 4.1. Chuẩn bị registry

Đăng nhập registry bằng tài khoản được cấp quyền:

~~~bash
docker login registry.example.com
~~~

Tài khoản cần có quyền đọc cache để nhập và quyền ghi cache để xuất. Không nên dùng chung một tài khoản quản trị cho toàn bộ nhóm. CI nên dùng credential riêng, giới hạn repository và quyền theo nhu cầu.

Chọn một cache reference riêng, ví dụ:

~~~text
registry.example.com/team/catalog-api:buildcache-main
~~~

Cache reference có thể là tag dễ quản lý theo nhánh hoặc luồng build. Không nên dùng chung tag image phát hành làm cache tag nếu chưa hiểu rõ cách exporter cập nhật manifest và metadata.

### 4.2. Xuất cache

Dùng --cache-to:

~~~bash
docker buildx build \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  --tag registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

Exporter ghi cache vào tham chiếu registry đã chọn. Với mode=max, cache có thể chứa kết quả của các stage trung gian, bao gồm stage build không có trong image cuối. Điều này hữu ích khi stage build có bước cài dependency hoặc biên dịch tốn thời gian.

Nếu chỉ cần cache các layer thuộc image cuối, có thể chọn mode=min. Cache nhỏ hơn nhưng có thể không bao gồm các bước trung gian cần tái sử dụng trong multi-stage build.

### 4.3. Nhập cache

Dùng --cache-from:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --tag registry.example.com/team/catalog-api:1.4.1 \
  --push .
~~~

Builder đọc metadata và nội dung cache từ registry. Nếu có bước với đầu vào phù hợp, nó có thể dùng lại kết quả.

Nhập cache không làm build tự động bỏ qua mọi bước. Khi source, manifest, build argument, base image hoặc cấu hình bước thay đổi, builder sẽ chạy lại những phần cần thiết.

### 4.4. Kết hợp nhiều cache nguồn

Có thể nhập cache từ nhiều tham chiếu. Ví dụ một nhánh tính năng có thể dùng cache của nhánh chính và cache đã tạo ở chính nhánh đó:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-feature-x \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-feature-x,mode=max \
  --tag registry.example.com/team/catalog-api:feature-x \
  --push .
~~~

Builder có thể tìm kết quả phù hợp trong các nguồn cache đã khai báo. Nếu không có bước nào phù hợp, bước đó vẫn được thực hiện bình thường.

Đây là cách hữu ích để nhánh mới bắt đầu từ cache gần nhất của main, sau đó tạo cache riêng cho các lần build tiếp theo. Không nên cho mọi nhánh ghi đè cùng một cache reference nếu các pipeline có thể chạy đồng thời.

## 5. mode=min và mode=max

Cache exporter của BuildKit có thể xuất ở hai mức phổ biến:

- **mode=min:** chỉ xuất các layer cần cho image kết quả cuối cùng.
- **mode=max:** xuất cả cache của các stage trung gian, kể cả stage không được đưa vào image cuối.

Ví dụ multi-stage:

~~~dockerfile
FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:stable
COPY --from=build /app/dist /usr/share/nginx/html
~~~

Image cuối chỉ chứa nội dung từ stage nginx và artifact được sao chép từ stage build. Nếu dùng mode=min, cache có thể không chứa đầy đủ các bước trong stage build. Nếu nhóm muốn tái sử dụng bước npm ci hoặc các bước trung gian, mode=max thường phù hợp hơn.

| Tiêu chí | mode=min | mode=max |
|---|---|---|
| Phạm vi cache | Layer cần cho image cuối | Bao gồm cache stage trung gian |
| Kích thước cache | Thường nhỏ hơn | Thường lớn hơn |
| Multi-stage build | Có thể thiếu cache build stage | Hữu ích khi cần cache toàn bộ stage |
| Thời gian xuất và lưu trữ | Thường thấp hơn | Có thể cao hơn |
| Phù hợp | Image đơn giản hoặc chỉ cần cache runtime output | Build nhiều stage, dependency và compile tốn thời gian |

Không nhất thiết luôn dùng mode=max. Hãy cân nhắc thời gian build tiết kiệm được, dung lượng registry, chi phí truyền dữ liệu và mức độ nhạy cảm của các layer trung gian.

## 6. Xuất và nhập cache bằng local backend

Local backend lưu cache trong một thư mục trên filesystem. Cách này phù hợp khi cần chuyển cache qua artifact CI, ổ đĩa chia sẻ hoặc archive để một builder khác nhập lại.

Xuất cache:

~~~bash
docker buildx build \
  --cache-to=type=local,dest=./build-cache,mode=max \
  --tag catalog-api:local \
  --load .
~~~

Nhập cache trong lần build sau:

~~~bash
docker buildx build \
  --cache-from=type=local,src=./build-cache \
  --tag catalog-api:local .
~~~

Thư mục đích được tạo theo định dạng OCI image layout của cache exporter. Đây không phải image archive thông thường để đưa trực tiếp vào docker load.

Nếu cần chuyển cache qua một file archive, có thể nén thư mục cache sau khi export rồi chuyển file đó qua artifact storage. Ở máy nhận, giải nén vào một thư mục và dùng đường dẫn đó làm src cho --cache-from.

Không đặt thư mục cache bên trong build context nếu Dockerfile có thể COPY toàn bộ context. Nếu buộc phải đặt ở đó, hãy loại trừ thư mục cache bằng .dockerignore; nếu không, mỗi lần cache thay đổi có thể làm build context thay đổi và gây cache miss không cần thiết.

Local exporter có thể cập nhật index của cache ở lần export tiếp theo và giữ lại các blob cũ theo cách quản lý của backend. Vì vậy, cần có chính sách dọn dẹp hoặc tạo thư mục cache mới theo vòng đời phù hợp để tránh tăng dung lượng không kiểm soát.

### 6.1. Không nhầm cache với image archive

Hai lệnh sau có mục đích khác nhau:

~~~bash
docker save -o catalog-api.tar catalog-api:1.4.0
docker load -i catalog-api.tar
~~~

docker save và docker load đóng gói, nhập image Docker. Chúng không phải cơ chế chuẩn để xuất và nhập BuildKit build cache.

Để chia sẻ cache build, dùng cache exporter/importer tương ứng như type=local, type=registry hoặc backend phù hợp. Để phân phối image có thể chạy, dùng registry hoặc image archive. Hai artifact có vòng đời và mục đích khác nhau.

## 7. Inline cache

Inline cache nhúng metadata cache vào image được xuất. Đây là lựa chọn đơn giản khi nhóm muốn phân phối image và cache metadata cùng một tham chiếu.

Ví dụ:

~~~bash
docker buildx build \
  --cache-to=type=inline \
  --tag registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

Khi nhập cache, tham chiếu image đó được dùng làm nguồn:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:1.4.0 \
  --tag registry.example.com/team/catalog-api:1.4.1 \
  --push .
~~~

Inline cache có một số giới hạn cần nhớ:

- Metadata cache được nhúng trong image, nên image phải được xuất.
- Inline exporter chỉ hỗ trợ phạm vi cache tương đương mode=min.
- Nếu cần cache đầy đủ các stage trung gian, registry cache exporter với mode=max thường phù hợp hơn.
- Quyền truy cập cache gắn với quyền đọc image chứa metadata.

Inline cache tiện cho quy trình đơn giản, nhưng không phải lúc nào cũng là lựa chọn tối ưu cho multi-stage build lớn.

## 8. Chia sẻ cache trong GitHub Actions

Khi pipeline chạy trên GitHub Actions, BuildKit có backend gha để lưu cache trong cache service của GitHub Actions.

Ví dụ với Buildx CLI trong môi trường workflow đã thiết lập quyền và biến môi trường cần thiết:

~~~bash
docker buildx build \
  --cache-from=type=gha,scope=catalog-api \
  --cache-to=type=gha,scope=catalog-api,mode=max \
  --tag catalog-api:ci \
  --load .
~~~

scope dùng để phân biệt cache của các image hoặc luồng build khác nhau. Nếu nhiều image cùng dùng scope mặc định, chúng có thể ghi đè cache của nhau. Nên đặt scope theo tên image và cân nhắc thêm nhánh hoặc mục đích build.

Backend GHA phụ thuộc môi trường GitHub Actions và token do workflow cung cấp. Lệnh trên không có nghĩa có thể chạy tùy ý trên laptop ngoài workflow mà vẫn truy cập được cache service.

Cache GHA có giới hạn dung lượng, chính sách lưu giữ và cơ chế loại bỏ cache. Pipeline cần chịu được trường hợp cache không còn hoặc đã hết hạn: build vẫn phải chạy thành công từ đầu.

## 9. Chiến lược cache cho nhóm và nhánh Git

Một chiến lược thực tế là duy trì cache chính cho nhánh mặc định và cache riêng cho từng nhánh hoặc loại pipeline.

Ví dụ quy ước:

| Luồng | Cache nhập | Cache xuất |
|---|---|---|
| Nhánh main | Cache main gần nhất | Cache main |
| Feature branch | Cache main và cache feature branch | Cache feature branch |
| Pull request từ fork | Cache công khai hoặc cache được phép đọc | Không ghi cache dùng chung |
| Release pipeline | Cache main hoặc cache release gần nhất | Cache release riêng hoặc cache main theo chính sách |
| CI cho nhiều image | Cache theo từng image | Cache reference riêng theo image |

Với feature branch, có thể nhập cache main để tái sử dụng các bước chung, rồi xuất cache riêng. Khi merge, pipeline main có thể cập nhật cache main từ source đã được review.

### 9.1. Tránh nhiều pipeline ghi cùng cache reference

Cache reference trên registry thường là một tham chiếu có thể được cập nhật. Nếu hai pipeline cùng ghi một tag cache tại một thời điểm, lần ghi sau có thể thay thế metadata mà lần ghi trước vừa xuất. Điều này có thể làm mất cache hữu ích hoặc tạo kết quả khó dự đoán trong các lần build kế tiếp.

Một số cách giảm xung đột:

- Mỗi nhánh dùng một cache tag riêng.
- Cache main chỉ được cập nhật bởi pipeline main đáng tin cậy.
- Pull request chỉ nhập cache được phép đọc và xuất cache riêng nếu cần.
- Dùng concurrency control hoặc tuần tự hóa bước publish cache main khi nhiều pipeline có thể chạy đồng thời.
- Đặt quy tắc dọn cache cho nhánh đã xóa hoặc nhánh không còn hoạt động.

Không cần giữ cache của mọi commit vô thời hạn. Cache chỉ là dữ liệu tối ưu hiệu năng; khi cache cũ bị xóa, builder phải có khả năng tạo lại từ Dockerfile và source.

### 9.2. Chia sẻ cache giữa các thành viên

Với nhóm phát triển nhỏ, có thể dùng registry nội bộ làm cache chung. Thành viên đăng nhập registry, nhập cache main rồi build và xuất cache theo nhánh riêng.

Ví dụ:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-alice,mode=max \
  --tag catalog-api:alice \
  --load .
~~~

Người khác có thể nhập cache main và cache của nhánh được phép chia sẻ. Không nên buộc mọi máy ghi vào cùng một tag. Với nhóm lớn, CI thường là nơi xuất cache chính thức sau khi pipeline hoàn tất các kiểm tra cần thiết.

## 10. Cache trong multi-stage và multi-platform build

Multi-stage build thường có nhiều bước trung gian như cài compiler, tải dependency, biên dịch và đóng gói. Nếu chỉ chia sẻ cache của image cuối, nhiều công việc tốn thời gian ở build stage có thể phải lặp lại.

Với registry exporter, cân nhắc mode=max để xuất cache của stage trung gian. Sau đó runner khác có thể nhập cache và tái sử dụng các bước phù hợp.

Với multi-platform build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  --tag registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

Cache của bước phụ thuộc kiến trúc có thể khác nhau giữa amd64 và arm64. Các bước độc lập kiến trúc có thể được chia sẻ trong một số trường hợp, nhưng không nên giả định một kết quả build cho một platform sẽ thay thế được kết quả của platform khác.

Cần kiểm tra output BuildKit theo từng platform, bảo đảm builder có khả năng build các kiến trúc đích và các stage chạy lệnh có hỗ trợ phù hợp, ví dụ QEMU hoặc native builder. Cache chỉ giúp tái sử dụng kết quả hợp lệ; nó không thay thế kiểm thử image trên kiến trúc đích.

## 11. Bảo mật và quyền truy cập cache dùng chung

Cache có thể chứa layer trung gian, file source đã COPY, package đã tải, artifact build và dữ liệu khác được tạo trong quá trình build. Nếu Dockerfile vô tình đưa secret vào layer, việc xuất cache có thể phát tán dữ liệu đó tới registry hoặc cache backend.

Áp dụng các nguyên tắc sau:

- Không COPY secret vào build context và không ghi token vào ARG hoặc ENV.
- Dùng BuildKit secret mount cho credential chỉ cần trong một bước RUN.
- Loại file .env, khóa riêng và credential khỏi build context bằng .dockerignore.
- Cấp quyền đọc cache cho đúng nhóm cần thiết; giới hạn quyền ghi cho pipeline đáng tin cậy.
- Không nhập cache từ nguồn không đáng tin nếu quy trình chưa xác minh nguồn gốc và quyền kiểm soát.
- Không dùng cache reference làm nơi phát hành image hoặc lưu trữ artifact nghiệp vụ.
- Áp dụng retention và dọn dẹp để giảm dữ liệu cũ và chi phí lưu trữ.
- Kiểm tra layer trung gian và build context khi điều tra nghi vấn lộ secret.

Đặc biệt, mode=max có thể xuất thêm layer từ build stage không nằm trong image cuối. Điều này tăng khả năng tái sử dụng cache nhưng cũng có thể làm lộ thêm source hoặc artifact trung gian nếu quy trình build đưa dữ liệu nhạy cảm vào layer.

Cache không phải bằng chứng rằng image đã được kiểm thử hoặc phê duyệt. Chỉ triển khai image artifact đã qua quy trình kiểm tra và được định danh bằng tag/digest phù hợp.

## 12. Cache không bảo đảm build tái tạo hoàn toàn

Cache giúp tái sử dụng kết quả của bước có đầu vào phù hợp. Nó không giải quyết mọi vấn đề về tính xác định của build.

Ví dụ, một RUN tải package từ URL thay đổi theo thời gian có thể được cache hit và giữ lại kết quả cũ. Khi cache bị bỏ qua hoặc không có trên runner mới, lệnh có thể tải nội dung khác. Điều này cho thấy build recipe vẫn phải kiểm soát nguồn đầu vào.

Để tăng khả năng tái tạo:

- Pin base image bằng digest khi cần cố định nội dung.
- Dùng lockfile và khóa phiên bản dependency.
- Kiểm tra checksum hoặc chữ ký của artifact tải về.
- Ghi nhận build arguments và platform.
- Tránh phụ thuộc vào thời gian hiện tại, file không khai báo hoặc trạng thái mạng không kiểm soát.
- Chạy build cả khi có cache và khi cache rỗng trong quy trình xác minh phù hợp.
- Gắn provenance và SBOM với image phát hành khi công cụ hỗ trợ.

Khi cần cập nhật package repository hoặc base image, hãy chủ động làm mới đầu vào hoặc cache theo chính sách. Không dựa vào việc xóa cache như cách duy nhất để cập nhật dependency.

## 13. Quan sát cache hit, cache miss và dung lượng

Dùng output chi tiết để biết builder có nhập và tái sử dụng cache hay không:

~~~bash
docker buildx build --progress=plain .
~~~

Quan sát các dấu hiệu:

- BuildKit đọc được cache source đã khai báo.
- Một số bước hiển thị trạng thái cache hit hoặc được lấy từ cache.
- Bước COPY bị chạy lại khi file đầu vào thay đổi.
- Bước RUN phía sau cache miss có thể phải thực hiện lại.
- Nếu không có cache phù hợp, build vẫn tiếp tục bằng cách chạy các bước bình thường.

Có thể kiểm tra dung lượng cache của builder:

~~~bash
docker buildx du
~~~

Dọn cache cục bộ không còn cần thiết:

~~~bash
docker buildx prune
~~~

Lệnh prune tác động tới cache của builder đang chọn. Cần hiểu builder và phạm vi cache trước khi dọn. Nó không phải lệnh xóa cache trên registry hoặc backend CI.

Với registry, theo dõi dung lượng repository, tag cache và chính sách retention của registry. Không xóa tag cache đang được pipeline khác sử dụng. Với local backend, theo dõi dung lượng thư mục cache và artifact archive. Với GHA, theo dõi giới hạn cache và chính sách loại bỏ cache cũ.

## 14. Quy trình triển khai cache dùng chung

Một quy trình thực tế cho nhóm có thể gồm:

1. **Chọn backend:** dùng registry nội bộ nếu nhiều máy cần chia sẻ; dùng local/artifact backend nếu cần chuyển cache theo pipeline; dùng GHA trong workflow GitHub Actions.
2. **Tạo builder:** chọn driver BuildKit hỗ trợ exporter đã định.
3. **Đặt naming convention:** tạo cache reference riêng cho image, nhánh và mục đích build.
4. **Thiết lập quyền:** cấp quyền đọc/ghi phù hợp cho developer và CI.
5. **Nhập cache:** khai báo một hoặc nhiều nguồn bằng --cache-from.
6. **Build:** giữ Dockerfile, build context, lockfile và platform đúng với đầu vào dự kiến.
7. **Xuất cache:** dùng --cache-to, chọn mode=min hoặc mode=max theo nhu cầu.
8. **Xuất image:** push image phát hành bằng tag và ghi nhận digest.
9. **Quan sát:** đọc build output, đo thời gian và kiểm tra dung lượng cache.
10. **Dọn dẹp:** đặt retention cho cache theo nhánh, image và lịch sử sử dụng.

Ví dụ một pipeline registry đơn giản:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  --tag registry.example.com/team/catalog-api:1.5.0 \
  --push \
  .
~~~

Với feature branch, thay cache đích thành tag riêng. Pipeline main có thể cập nhật cache main sau khi mã nguồn đã được review và kiểm thử.

## 15. Những lỗi thường gặp khi chia sẻ cache

**Builder mới không có cache dù máy khác đã build.** Cache chưa được export hoặc runner chưa khai báo --cache-from. Kiểm tra backend, quyền truy cập và tham chiếu cache.

**Export registry cache báo lỗi.** Kiểm tra builder driver, phiên bản Buildx/BuildKit, đăng nhập registry, quyền push và tên reference.

**Cache chỉ có các layer của image cuối.** Có thể exporter đang dùng mode=min. Nếu cần cache stage trung gian, cân nhắc registry/local exporter với mode=max.

**Hai image ghi đè cache của nhau.** Có thể nhiều pipeline dùng chung tag hoặc GHA scope. Tách cache reference/scope theo image và luồng build.

**Cache từ nhánh khác không được dùng.** Đầu vào bước build có thể khác, cache không còn tồn tại hoặc tham chiếu không đúng. Đọc output --progress=plain và kiểm tra Dockerfile/context.

**Build thành công trên máy có cache nhưng thất bại trên runner mới.** Có thể build phụ thuộc vào cache mount hoặc file không được khai báo. Kiểm tra build từ cache rỗng và bảo đảm mọi đầu vào bắt buộc được tạo trong quy trình.

**Thư mục local cache làm build context lớn.** Đặt cache ngoài context hoặc loại nó khỏi .dockerignore.

**Dùng docker save/load để chuyển BuildKit cache.** Hai lệnh đó xử lý image archive. Dùng cache exporter/importer tương ứng.

**Chia sẻ cache có chứa secret.** Xem xét build context và các layer, thu hồi credential đã lộ, loại secret khỏi quy trình rồi build lại.

**Dùng cache cũ khi muốn cập nhật dependency.** Cache có thể giữ kết quả RUN cũ. Chủ động thay đổi đầu vào, cập nhật digest/lockfile hoặc làm mới bước build theo chính sách.

## 16. Checklist cho nhóm phát triển

- [ ] Đã chọn backend cache phù hợp với developer và CI.
- [ ] Builder hỗ trợ exporter/importer đã chọn.
- [ ] Cache reference tách biệt với image phát hành.
- [ ] Cache được đặt tên theo image và nhánh hoặc luồng build.
- [ ] --cache-from trỏ tới cache mà builder có quyền đọc.
- [ ] --cache-to trỏ tới cache mà builder có quyền ghi.
- [ ] Đã chọn mode=min hoặc mode=max theo nhu cầu multi-stage.
- [ ] Các pipeline đồng thời không ghi đè cache dùng chung ngoài dự kiến.
- [ ] Cache GHA có scope riêng cho từng image hoặc workflow cần tách biệt.
- [ ] Local cache không nằm trong build context ngoài ý muốn.
- [ ] Secret và dữ liệu nhạy cảm không được đưa vào layer hoặc cache.
- [ ] Build vẫn chạy đúng khi cache rỗng hoặc đã hết hạn.
- [ ] Image phát hành được kiểm thử và định danh bằng digest.
- [ ] Có chính sách retention, quan sát dung lượng và dọn cache.

## 17. Kết luận

Xuất, nhập và chia sẻ cache giúp nhiều builder tái sử dụng kết quả build, đặc biệt khi CI runner được tạo mới hoặc nhóm có nhiều nhánh cùng xây dựng một image. BuildKit cung cấp các backend như local, registry, inline và GHA; mỗi backend có cách lưu trữ, giới hạn và mô hình quyền truy cập riêng.

Để chia sẻ hiệu quả, hãy dùng cache reference riêng, nhập cache phù hợp, chọn mức xuất min hoặc max, tổ chức cache theo nhánh và tránh nhiều pipeline ghi cùng một tham chiếu. Cache phải được xem là dữ liệu tối ưu hiệu năng có thể tạo lại. Dockerfile, source, lockfile và đầu vào được quản lý mới là nền tảng để build hoạt động đúng khi cache không tồn tại. Kết hợp phân quyền, kiểm soát secret, kiểm thử build lạnh và ghi nhận digest image giúp nhóm tăng tốc quy trình mà vẫn duy trì khả năng truy vết và triển khai đáng tin cậy.
