# Whiteout và lý do xóa tệp không loại bỏ dữ liệu khỏi layer trước

Trong chương **Cấu trúc image, layers và filesystem của container**, whiteout là cơ chế biểu diễn việc xóa một đường dẫn khỏi filesystem hợp nhất của image. Cơ chế này giải thích vì sao một tệp đã bị xóa khi build image vẫn có thể chiếm dung lượng và còn tồn tại trong dữ liệu của layer trước đó.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách các layer filesystem kết hợp với nhau, cách whiteout thể hiện thao tác xóa và cách tránh đưa dữ liệu thừa hoặc bí mật vào image.

Sau bài học, người học có thể:

- Giải thích cách image được ghép từ các layer filesystem.
- Mô tả whiteout file và opaque whiteout trong định dạng layer OCI.
- Giải thích vì sao lệnh xóa tệp ở layer mới không xóa byte đã lưu trong layer cũ.
- Phân biệt xóa tệp ở layer trước với tạo rồi xóa tệp trong cùng một bước build.
- Nhận biết rủi ro rò rỉ secret và dung lượng image tăng do lịch sử layer.
- Chọn cách tổ chức Dockerfile, multi-stage build và build secret để tạo image gọn và an toàn.

## 1. Vì sao image có nhiều layer?

Container image thường được cấu tạo từ nhiều lớp filesystem bất biến. Mỗi layer chứa phần thay đổi filesystem được tạo ra trong một bước build hoặc được kế thừa từ image nền. Khi runtime sử dụng image, các layer được xếp chồng theo thứ tự để tạo ra một filesystem hợp nhất mà tiến trình container nhìn thấy.

Ví dụ, một image có thể có cấu trúc khái quát:

1. Layer nền cung cấp các thư viện và tiện ích hệ thống.
2. Layer tiếp theo cài runtime hoặc package cần thiết.
3. Layer khác sao chép mã ứng dụng vào image.
4. Layer cuối bổ sung cấu hình hoặc tài nguyên triển khai.

Các layer phía dưới được giữ nguyên khi layer mới được thêm vào. Cách tổ chức này giúp tái sử dụng layer giữa các image, tận dụng cache khi build và chỉ phân phối những layer cần thiết khi push hoặc pull image.

~~~mermaid
flowchart TB
    L4["Layer 4: cấu hình ứng dụng"]
    L3["Layer 3: mã ứng dụng"]
    L2["Layer 2: thư viện và dependency"]
    L1["Layer 1: image nền"]
    FS["Filesystem hợp nhất nhìn thấy khi chạy"]
    L4 --> FS
    L3 --> FS
    L2 --> FS
    L1 --> FS
~~~

Filesystem hợp nhất thể hiện kết quả sau khi các layer được áp dụng theo thứ tự. Một tệp xuất hiện trong layer dưới có thể bị layer trên che khuất hoặc xóa khỏi góc nhìn hợp nhất. Điều đó không có nghĩa dữ liệu trong layer dưới bị sửa đổi.

## 2. Vấn đề khi xóa một tệp ở layer trước

Giả sử Dockerfile có hai bước:

~~~dockerfile
FROM alpine:3.20
RUN echo "credential=example" > /tmp/build-secret.txt
RUN rm /tmp/build-secret.txt
~~~

Sau bước build đầu tiên, layer mới chứa tệp **/tmp/build-secret.txt**. Bước thứ hai tạo một layer tiếp theo trong đó đường dẫn này đã bị xóa khỏi filesystem đang nhìn thấy.

Image được tạo bằng cách ghép layer đầu và layer thứ hai. Layer đầu vẫn là dữ liệu bất biến của image. Layer thứ hai phải ghi nhận rằng đường dẫn ở layer dưới không còn được hiển thị. Khi áp dụng các layer, runtime hoặc công cụ xử lý image sử dụng thông tin xóa để tạo ra filesystem hợp nhất không còn tệp đó.

Vì vậy, có hai kết quả khác nhau:

- **Filesystem hợp nhất:** tiến trình chạy container không nhìn thấy **/tmp/build-secret.txt**.
- **Dữ liệu image:** nội dung tệp vẫn có thể tồn tại trong blob của layer đầu và được phân phối cùng image.

Lệnh **rm** thay đổi trạng thái filesystem ở bước hiện tại. Nó không viết lại layer bất biến đã được tạo trước đó. Đây là nguyên nhân khiến image có thể lớn dù các tệp đã bị xóa khỏi filesystem cuối cùng.

## 3. Whiteout là gì?

**Whiteout** là dấu hiệu trong một layer dùng để chỉ rằng một đường dẫn ở layer thấp hơn phải bị ẩn hoặc xóa khỏi filesystem hợp nhất. Trong định dạng layer OCI dạng tar, whiteout được biểu diễn bằng một tệp đánh dấu có tên bắt đầu bằng tiền tố **.wh.**.

Nếu layer dưới có tệp:

~~~text
/etc/app/legacy.conf
~~~

Layer trên có thể chứa whiteout:

~~~text
/etc/app/.wh.legacy.conf
~~~

Khi layer trên được áp dụng, whiteout cho biết mục **legacy.conf** từ layer thấp hơn phải bị loại khỏi góc nhìn filesystem hợp nhất. Bản thân dấu whiteout không xuất hiện như một tệp thông thường trong filesystem cuối cùng của container.

Whiteout thường được biểu diễn như một tệp rỗng trong archive layer OCI. Đây là quy ước của định dạng layer; cơ chế lưu trữ bên dưới của một snapshotter hoặc filesystem driver có thể dùng cách biểu diễn nội bộ khác.

### Ví dụ trước và sau khi áp dụng whiteout

Giả sử layer 1 chứa:

~~~text
etc/
└── app/
    ├── default.conf
    └── legacy.conf
~~~

Layer 2 chứa:

~~~text
etc/
└── app/
    ├── .wh.legacy.conf
    └── override.conf
~~~

Sau khi áp dụng layer 2, filesystem hợp nhất nhìn thấy:

~~~text
etc/
└── app/
    ├── default.conf
    └── override.conf
~~~

Tệp **legacy.conf** không còn được nhìn thấy. Tuy nhiên, byte của **legacy.conf** vẫn có thể nằm trong blob layer 1. Whiteout chỉ điều khiển cách hợp nhất layer, không sửa nội dung layer đã được tạo.

## 4. Whiteout cho tệp và opaque whiteout cho thư mục

Có hai trường hợp cần phân biệt khi layer trên loại bỏ nội dung từ layer dưới.

### Whiteout cho một đường dẫn

Whiteout tên **.wh.<tên-tệp>** nằm trong cùng thư mục với đường dẫn cần ẩn. Ví dụ:

~~~text
Layer dưới:
opt/app/cache.db

Layer trên:
opt/app/.wh.cache.db
~~~

Khi áp dụng layer trên, **cache.db** từ layer dưới bị ẩn trong filesystem hợp nhất. Những tệp khác trong **opt/app** vẫn được giữ lại nếu không có dấu whiteout tương ứng.

### Opaque whiteout cho nội dung thư mục

Một thư mục có thể cần che toàn bộ các mục được kế thừa từ những layer thấp hơn. OCI dùng tên đặc biệt **.wh..wh..opq** bên trong thư mục đó để biểu thị thư mục opaque.

Ví dụ layer dưới có:

~~~text
var/cache/
├── index.bin
└── old/
    └── entry.dat
~~~

Layer trên có:

~~~text
var/cache/
├── .wh..wh..opq
└── fresh.bin
~~~

Sau khi áp dụng layer trên, nội dung từ layer thấp hơn trong **var/cache** bị che khuất; filesystem hợp nhất chỉ nhìn thấy **fresh.bin** trong thư mục đó. Các tệp khác ở những thư mục không bị đánh dấu opaque vẫn được hợp nhất bình thường.

| Dấu hiệu | Phạm vi tác động | Kết quả trong filesystem hợp nhất |
|---|---|---|
| **.wh.filename** | Một đường dẫn có tên filename trong cùng thư mục | Ẩn đường dẫn tương ứng từ layer thấp hơn |
| **.wh..wh..opq** | Các mục được kế thừa bên trong thư mục chứa dấu hiệu | Không đưa nội dung của thư mục đó từ layer thấp hơn vào kết quả |

Opaque whiteout không có nghĩa là xóa toàn bộ thư mục ở mọi layer. Nó làm cho thư mục ở layer hiện tại trở thành điểm bắt đầu nội dung, không kế thừa các mục từ thư mục cùng đường dẫn ở layer thấp hơn. Các mục mới trong layer hiện tại vẫn xuất hiện.

## 5. OCI whiteout và cách filesystem driver hiện thực

Định dạng image OCI mô tả whiteout ở mức layer archive. Khi áp dụng một layer, công cụ giải nén hoặc snapshotter phải nhận biết các dấu whiteout để xử lý thao tác xóa trước khi tạo filesystem hợp nhất.

Trên Linux, OverlayFS là một cơ chế thường được dùng để ghép các thư mục layer:

- **lowerdir** chứa các lớp chỉ đọc phía dưới.
- **upperdir** chứa thay đổi của lớp trên cùng.
- **merged** là góc nhìn filesystem hợp nhất mà tiến trình sử dụng.
- **workdir** là vùng làm việc mà OverlayFS sử dụng cho các thao tác nội bộ.

Trong OverlayFS, một whiteout có thể được biểu diễn bằng một character device có major/minor bằng 0/0 trong upper layer. Một thư mục opaque có thể được biểu diễn bằng extended attribute, thường là **trusted.overlay.opaque** hoặc thuộc tính tương ứng theo cấu hình. Công cụ chuyển đổi giữa layer OCI và OverlayFS xử lý khác biệt biểu diễn này.

~~~mermaid
flowchart TB
    subgraph STACK["Overlay filesystem"]
        U["upperdir: thay đổi mới và whiteout"]
        L2["lowerdir: layer 2"]
        L1["lowerdir: layer 1"]
        M["merged: filesystem hợp nhất"]
        U --> M
        L2 --> M
        L1 --> M
    end
    P["Tiến trình container"] --> M
~~~

Không nên giả định rằng mọi runtime, snapshotter hoặc filesystem driver đều lưu whiteout dưới dạng một tệp **.wh.** nhìn thấy trực tiếp trên host. Tên **.wh.** là quy ước trong layer tar của OCI; cơ chế lưu trữ đang hoạt động có thể chuyển nó thành metadata hoặc một kiểu whiteout khác.

Điểm nhất quán giữa các cách triển khai là ý nghĩa: một layer mới có thể làm cho đường dẫn ở layer dưới không còn xuất hiện trong filesystem hợp nhất, trong khi nội dung của layer dưới vẫn bất biến.

## 6. Tạo và xóa trong cùng layer khác với xóa ở layer sau

Điều quan trọng khi viết Dockerfile là ranh giới layer. Nếu một tệp được tạo trong một bước build rồi xóa trong một bước build kế tiếp, tệp đã tồn tại trong layer trước. Bước sau cần whiteout để che nó và dữ liệu cũ vẫn nằm trong image.

Ngược lại, nếu tệp được tạo rồi xóa trong cùng một bước **RUN**, snapshot cuối cùng của bước đó thường không chứa tệp. Không có tệp ở layer thấp hơn cần che, vì vậy layer kết quả không cần whiteout cho tệp đó.

Hai cách viết:

~~~dockerfile
# Cách A: tạo và xóa ở hai layer khác nhau
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16
RUN rm /payload.bin
~~~

~~~dockerfile
# Cách B: tạo và xóa trong cùng một layer
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16 && rm /payload.bin
~~~

Ở cách A, layer đầu chứa dữ liệu ngẫu nhiên 16 MiB. Layer thứ hai chứa thay đổi xóa tệp, nhưng layer đầu vẫn được giữ. Ở cách B, tệp không còn tồn tại tại thời điểm snapshot của bước RUN hoàn tất nên dữ liệu đó thường không được đưa vào layer kết quả của image cuối.

Ví dụ trên dùng **/dev/urandom** để tạo dữ liệu khó nén, giúp chênh lệch dung lượng dễ quan sát. Kết quả thực tế phụ thuộc builder, cache, định dạng image và cách báo cáo kích thước; hãy so sánh history và kích thước image thay vì dựa vào một con số cố định.

### Thực hành so sánh hai cách build

Trong thư mục thực hành, tạo hai Dockerfile:

**Dockerfile.split**

~~~dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16
RUN rm /payload.bin
~~~

**Dockerfile.single**

~~~dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/payload.bin bs=1M count=16 && rm /payload.bin
~~~

Build hai image:

~~~bash
docker build -f Dockerfile.split -t whiteout-demo:split .
docker build -f Dockerfile.single -t whiteout-demo:single .
~~~

Kiểm tra history và kích thước:

~~~bash
docker history whiteout-demo:split
docker history whiteout-demo:single
docker image inspect --format '{{.Size}}' whiteout-demo:split
docker image inspect --format '{{.Size}}' whiteout-demo:single
~~~

Kiểm tra filesystem cuối:

~~~bash
docker run --rm whiteout-demo:split sh -c 'test ! -e /payload.bin && echo "payload absent"'
docker run --rm whiteout-demo:single sh -c 'test ! -e /payload.bin && echo "payload absent"'
~~~

Cả hai container đều không nhìn thấy **/payload.bin**. Tuy nhiên, image **split** vẫn có layer chứa dữ liệu tệp trước khi xóa; image **single** thường không chứa dữ liệu đó trong layer kết quả. Đây là minh họa trực tiếp cho khác biệt giữa trạng thái filesystem cuối và dữ liệu được lưu trong lịch sử layer.

## 7. Whiteout không phải công cụ xóa an toàn dữ liệu nhạy cảm

Một sai lầm nguy hiểm là đưa secret vào image rồi xóa ở bước build sau:

~~~dockerfile
FROM alpine:3.20
COPY deploy-token.txt /run/secrets/deploy-token.txt
RUN rm /run/secrets/deploy-token.txt
~~~

Container tạo từ image cuối có thể không nhìn thấy tệp token. Tuy nhiên, layer được tạo từ lệnh COPY vẫn có thể chứa token. Người có image có thể trích xuất layer hoặc đọc blob của image để khôi phục dữ liệu đó.

Whiteout chỉ thay đổi góc nhìn filesystem hợp nhất. Nó không ghi đè byte cũ, không mã hóa dữ liệu và không bảo đảm xóa blob khỏi registry hoặc cache build.

Nếu secret đã bị đưa vào một image được phân phối, cần coi secret đó là đã lộ:

1. Thu hồi hoặc xoay vòng credential.
2. Xác định image tag, digest và các nơi đã nhận image.
3. Thay thế image bằng bản build không chứa secret.
4. Xử lý các tag, image và cache cũ theo chính sách lưu giữ của registry và hệ thống build.
5. Kiểm tra log build, artifact và những nguồn khác có thể đã lưu credential.

Việc xóa tag khỏi registry không nhất thiết xóa ngay blob layer. Registry có thể giữ blob để phục vụ tag khác, theo chính sách retention hoặc chờ quá trình garbage collection. Vì vậy, cần phối hợp quy trình xử lý sự cố secret với quản trị registry.

## 8. Cách tránh layer chứa dữ liệu không cần thiết

### Gộp thao tác tạo và dọn dẹp trong cùng bước

Nếu cần tải package hoặc tạo artifact tạm để build, hãy xóa dữ liệu tạm trong cùng bước RUN khi phù hợp:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Các file danh sách package được xóa trong cùng bước cài đặt, tránh để lại dữ liệu không cần thiết trong layer riêng phía dưới. Việc này cũng giúp image gọn hơn.

### Dùng multi-stage build

Multi-stage build tách môi trường biên dịch khỏi image runtime cuối. Các công cụ build và file trung gian có thể nằm trong stage builder, còn stage cuối chỉ nhận artifact cần chạy.

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/service ./cmd/service

FROM alpine:3.20
COPY --from=builder /out/service /usr/local/bin/service
ENTRYPOINT ["/usr/local/bin/service"]
~~~

Image cuối được tạo từ stage Alpine và artifact được sao chép từ builder. Các layer chỉ thuộc stage builder không được đưa vào manifest của image cuối, dù chúng có thể vẫn tồn tại trong cache build cục bộ. Cần phân biệt image được publish với dữ liệu cache mà builder lưu giữ.

### Dùng secret mount khi build

Với BuildKit, có thể mount secret tạm thời trong một bước RUN để công cụ build sử dụng mà không đưa secret vào layer kết quả:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=repo_token \
    TOKEN="$(cat /run/secrets/repo_token)" && \
    ./fetch-private-dependency.sh
~~~

Build với secret được cấp từ môi trường:

~~~bash
docker build --secret id=repo_token,src=./repo-token.txt -t service:1.0 .
~~~

Đường dẫn secret trong ví dụ chỉ dùng cho môi trường thực hành. Không commit file secret vào repository hoặc build context. BuildKit secret mount chỉ cấp secret trong thời gian chạy bước build; script vẫn cần tránh in secret ra log, ghi nó vào artifact hoặc sao chép nó sang đường dẫn khác trong layer.

Không nên dùng ARG hoặc ENV như nơi lưu secret lâu dài trong Dockerfile. Giá trị có thể xuất hiện trong metadata, lịch sử build hoặc môi trường của image tùy cách sử dụng.

### Giới hạn build context

Tạo file **.dockerignore** để loại những tệp không cần gửi vào build context:

~~~text
.git
.env
*.pem
*.key
repo-token.txt
node_modules
dist
~~~

Danh sách cần điều chỉnh theo dự án. Không đưa secret vào context nếu không cần thiết; ignore là một lớp phòng ngừa hữu ích nhưng không thay thế việc quản lý secret đúng cách.

## 9. Layer, image size, cache và registry

Whiteout có ảnh hưởng đến cách đọc kích thước image và cách image được phân phối:

- **Filesystem cuối nhỏ không đồng nghĩa image nhỏ.** Tệp bị whiteout vẫn có thể nằm trong layer trước.
- **Layer bất biến có thể được dùng chung.** Nếu nhiều image tham chiếu cùng layer, registry hoặc máy host có thể tái sử dụng blob đó.
- **Xóa tệp ở layer mới không thu nhỏ layer cũ.** Muốn loại bỏ dữ liệu khỏi image phát hành, cần build lại image sao cho dữ liệu không có trong các layer được giữ lại.
- **Tag mới không xóa dữ liệu lịch sử ngay lập tức.** Blob không còn được tham chiếu có thể vẫn tồn tại cho đến khi registry dọn dẹp theo chính sách.
- **Build cache có vòng đời riêng.** Xóa image không nhất thiết xóa cache của builder; cache có thể chứa đầu vào hoặc intermediate artifact cần được quản lý riêng.

Khi đánh giá image, nên xem đồng thời:

~~~bash
docker image ls
docker history --no-trunc service:1.0
docker image inspect service:1.0
~~~

**docker image ls** cho biết kích thước image theo cách Docker hiển thị. **docker history** giúp xác định bước build nào tạo layer lớn. **docker image inspect** cung cấp metadata và tổng kích thước image. Các số liệu có thể chịu ảnh hưởng của layer dùng chung, nén và builder; không nên cộng máy móc kích thước các dòng history để suy ra chính xác dung lượng tải xuống.

## 10. Quy trình xử lý khi phát hiện tệp bị xóa nhưng image vẫn lớn

Khi image có dung lượng bất thường dù filesystem cuối không còn tệp lớn, có thể điều tra theo trình tự:

1. Xác định đường dẫn và bước Dockerfile đã tạo tệp.
2. Kiểm tra bước xóa có nằm trong một layer khác hay cùng bước RUN với thao tác tạo tệp.
3. Dùng **docker history** để tìm layer tạo dữ liệu và layer xóa dữ liệu.
4. Kiểm tra nội dung image bằng công cụ phân tích layer nếu cần xác định tệp nào còn nằm trong blob.
5. Sửa Dockerfile để tạo và dọn dẹp dữ liệu tạm trong cùng layer, hoặc chuyển build artifact sang multi-stage build.
6. Build lại image mới và kiểm tra filesystem cuối, history cùng kích thước.
7. Nếu image cũ đã được push, xử lý tag, digest, cache và retention theo quy trình của registry.

Không nên cố sửa trực tiếp một layer đã phát hành. Image được thiết kế để bất biến; cách đáng tin cậy là tạo image mới từ Dockerfile và đầu vào đã được điều chỉnh.

## 11. Những nhầm lẫn thường gặp

**“Lệnh rm xóa byte khỏi toàn bộ image.”** Lệnh xóa cập nhật filesystem của bước hiện tại. Nếu tệp nằm trong layer trước, layer mới cần whiteout để ẩn đường dẫn; byte cũ vẫn nằm trong layer trước.

**“Whiteout là một tệp rỗng xuất hiện trong container.”** Tên whiteout trong archive OCI là metadata biểu diễn thao tác xóa. Khi áp dụng layer, công cụ xử lý nó và không đưa dấu whiteout thành tệp thông thường trong filesystem hợp nhất.

**“Xóa cả thư mục luôn giống xóa từng tệp.”** Xóa một đường dẫn và làm thư mục opaque là các thao tác có phạm vi khác nhau. Opaque whiteout che nội dung được kế thừa của thư mục từ layer dưới, trong khi whiteout thông thường nhắm đến một đường dẫn.

**“Tạo rồi xóa ở hai lệnh RUN tương đương một lệnh RUN.”** Mỗi bước RUN thường tạo một layer. Khi xóa ở bước sau, dữ liệu của bước trước vẫn nằm trong image. Tạo và xóa trong cùng bước giúp snapshot cuối của bước không giữ tệp đó.

**“Secret đã xóa khỏi container là an toàn.”** Secret có thể vẫn tồn tại trong layer cũ, build cache, registry blob, log hoặc artifact khác. Cần coi credential đã bị đưa vào image là có nguy cơ lộ và xoay vòng nó.

**“Xóa tag khỏi registry là xóa mọi layer.”** Blob có thể được tag khác tham chiếu hoặc còn được giữ theo chính sách retention. Garbage collection thường là một quy trình riêng.

## 12. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Layer A tạo **/opt/app/debug.log**, layer B chạy **rm /opt/app/debug.log**. Vì sao container không nhìn thấy tệp nhưng image vẫn có thể chứa dữ liệu log?
2. Layer trên có **/etc/app/.wh.old.conf**. Whiteout này có tác dụng gì khi ghép filesystem?
3. Thư mục **/var/cache** ở layer trên có marker **.wh..wh..opq**. Nội dung nào từ các layer thấp hơn bị ảnh hưởng và tệp mới trong layer trên có xuất hiện không?
4. Vì sao tạo và xóa tệp trong cùng một lệnh RUN thường tạo image nhỏ hơn so với tạo ở RUN đầu rồi xóa ở RUN tiếp theo?
5. Một developer sao chép token vào image rồi xóa token trong layer sau. Những nơi nào vẫn có thể lưu token và cần xử lý ra sao?
6. Vì sao multi-stage build giúp image runtime không chứa các layer builder, nhưng cache build vẫn cần được quản lý?
7. Hãy dùng **docker history** và **docker image inspect** để so sánh hai image được build từ ví dụ ở mục 6. Giải thích vì sao filesystem cuối có thể giống nhau trong khi kích thước image khác nhau.

## 13. Ghi nhớ

- Image được ghép từ các layer filesystem bất biến. Layer mới mô tả thay đổi so với những layer trước.
- Whiteout biểu diễn thao tác xóa đường dẫn ở layer thấp hơn. Trong layer tar OCI, whiteout thông thường dùng tên **.wh.<tên-tệp>**.
- **.wh..wh..opq** đánh dấu thư mục opaque, khiến nội dung của thư mục đó từ layer thấp hơn không được đưa vào filesystem hợp nhất.
- Whiteout làm tệp biến mất khỏi filesystem hợp nhất nhưng không xóa byte khỏi layer cũ. Vì vậy, image vẫn có thể lớn dù tệp không còn xuất hiện khi container chạy.
- Tạo và xóa dữ liệu tạm trong cùng bước build, dùng multi-stage build và BuildKit secret mount giúp giảm layer thừa và tránh đưa secret vào image.
- Khi secret đã xuất hiện trong image được phân phối, cần xoay vòng credential và xử lý image, cache, tag, blob cùng các artifact liên quan theo quy trình phù hợp.
