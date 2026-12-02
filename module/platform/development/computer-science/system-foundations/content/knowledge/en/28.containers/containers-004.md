# Image, các lớp chỉ đọc và lớp ghi của container

## 1. Image và container khác nhau như thế nào?

Container image (ảnh container) là gói bất biến mô tả filesystem và cấu hình cần thiết để khởi chạy một ứng dụng. Image thường được tạo từ nhiều lớp filesystem xếp chồng lên nhau. Khi tạo container từ image, runtime cung cấp một góc nhìn filesystem hợp nhất và một vùng ghi riêng cho container đó.

Cần phân biệt ba khái niệm:

- **Image:** mẫu filesystem và metadata được dùng để tạo container. Image được chia sẻ giữa nhiều lần chạy và các container.
- **Image layer:** một lớp thay đổi filesystem, thường được lưu dưới dạng nội dung bất biến và chỉ đọc.
- **Container writable layer:** lớp ghi riêng gắn với một container được tạo từ image. Các thay đổi trong filesystem hợp nhất được lưu tại đây theo cơ chế copy-on-write hoặc snapshot của storage driver.

Ví dụ, hai container có thể được tạo từ cùng một image Ubuntu. Chúng dùng chung các lớp image chỉ đọc, nhưng mỗi container có lớp ghi riêng. Nếu container A sửa tệp cấu hình của ứng dụng, thay đổi đó không làm thay đổi image hoặc filesystem của container B.

Trong môn **Computer Science System Foundations**, mô hình này kết nối hệ thống tệp, lưu trữ phân lớp, copy-on-write, container runtime và quản lý vòng đời dữ liệu. Nó giải thích cách container khởi động nhanh, chia sẻ dung lượng image và vẫn có vùng filesystem riêng cho từng instance.

## 2. Mô hình các lớp filesystem

Một image thường gồm nhiều lớp chỉ đọc. Runtime ghép chúng theo thứ tự để tạo thành filesystem của container. Trên cùng là lớp ghi riêng của container.

~~~mermaid
flowchart TD
    U["Filesystem hợp nhất mà ứng dụng nhìn thấy"]
    W["Writable layer của container A"]
    L3["Image layer 3: ứng dụng và cấu hình"]
    L2["Image layer 2: thư viện"]
    L1["Image layer 1: base filesystem"]
    U --> W --> L3 --> L2 --> L1
~~~

Sơ đồ minh họa thứ tự lớp; cách triển khai thực tế phụ thuộc storage driver hoặc snapshotter. Các lớp image là dữ liệu nền dùng chung. Lớp ghi thuộc về một container cụ thể.

Khi ứng dụng đọc một đường dẫn, filesystem hợp nhất tìm đối tượng phù hợp từ lớp trên xuống lớp dưới theo quy tắc của driver. Nếu tệp đã được tạo hoặc thay đổi trong writable layer, phiên bản ở lớp trên sẽ được nhìn thấy. Nếu chưa có thay đổi, runtime có thể đọc trực tiếp nội dung từ một image layer.

Khi ứng dụng tạo tệp mới, tệp được đặt vào lớp ghi. Khi ứng dụng sửa tệp nằm trong lớp image chỉ đọc, cơ chế copy-on-write thường tạo một bản sao ở lớp ghi rồi áp dụng thay đổi lên bản sao đó. Các lớp image ban đầu vẫn giữ nguyên.

## 3. Image layer được lưu và chia sẻ ra sao?

Các định dạng image hiện đại như OCI Image Format biểu diễn image bằng metadata và các blob nội dung. Một manifest tham chiếu đến image config và danh sách layer. Mỗi layer mô tả một changeset filesystem, thường được đóng gói dưới dạng archive.

Một layer có thể chứa:

- Tệp mới được thêm.
- Nội dung hoặc metadata của tệp đã thay đổi.
- Thông tin về thư mục và quyền truy cập.
- Dấu hiệu xóa đối tượng ở lớp dưới (whiteout) theo quy ước của định dạng layer.

Các layer thường được nhận diện bằng digest nội dung. Nhờ cách định danh theo nội dung, runtime có thể biết một blob đã có trong máy hay chưa và tránh tải lại dữ liệu giống hệt. Nhiều image có thể dùng chung các layer nền.

Ví dụ, hai image khác nhau có thể cùng sử dụng base layer chứa hệ điều hành và thư viện cơ bản, sau đó mỗi image thêm ứng dụng riêng. Khi tải image thứ hai, runtime chỉ cần tải các blob còn thiếu.

Trong OCI, manifest chứa descriptor tham chiếu blob theo digest; image config cũng lưu thông tin root filesystem, bao gồm các DiffID của layer theo nội dung không nén. Cách tổ chức này giúp xác định nội dung và kiểm tra tính toàn vẹn. Người dùng thường thao tác qua lệnh **pull**, **inspect** hoặc công cụ quản lý image thay vì tự chỉnh sửa blob.

## 4. Image layer là bất biến và chỉ đọc

Sau khi image được tạo, các layer của image được xem là bất biến. Khi container chạy, ứng dụng không ghi ngược vào layer image. Các thay đổi được lưu vào vùng ghi riêng của container hoặc một mount bên ngoài.

Tính bất biến mang lại một số lợi ích:

- Nhiều container có thể dùng chung cùng một layer mà không ghi đè dữ liệu của nhau.
- Image có thể được cache và phân phối theo digest.
- Việc triển khai cùng một image giúp môi trường filesystem nền nhất quán hơn.
- Runtime có thể tránh sao chép toàn bộ filesystem khi tạo mỗi container.
- Image có thể được kiểm tra, ký, quét lỗ hổng và quản lý phiên bản như một artifact.

Tuy nhiên, bất biến không có nghĩa image luôn an toàn hoặc luôn giống nhau giữa các lần build. Image có thể chứa thư viện lỗi thời, cấu hình không phù hợp hoặc bí mật bị đóng gói nhầm. Cần quản lý nguồn gốc, phiên bản, digest và quy trình build.

## 5. Writable layer của container

Khi tạo container từ image, runtime tạo một vùng ghi riêng cho container. Vùng này còn được gọi là container layer hoặc upper layer trong một số cách triển khai OverlayFS.

Writable layer lưu các thay đổi phát sinh trong vòng đời container, chẳng hạn:

- Tệp log được ứng dụng ghi vào filesystem.
- Tệp cấu hình được sửa khi container chạy.
- Tệp tạm và cache do ứng dụng tạo.
- Tệp mới được tạo trong thư mục của image.
- Bản sao copy-up của tệp nằm ở lớp chỉ đọc nhưng bị sửa.

Nếu hai container cùng dùng một image, mỗi container có writable layer riêng:

~~~mermaid
flowchart TD
    I["Các image layer chỉ đọc dùng chung"]
    A["Writable layer A"]
    B["Writable layer B"]
    CA["Container A"]
    CB["Container B"]
    I --> A --> CA
    I --> B --> CB
~~~

Thay đổi của A nằm trong lớp ghi A. Container B tiếp tục thấy filesystem của chính nó, dựa trên image layer chung và writable layer B.

Writable layer thường tồn tại khi container dừng và khởi động lại cùng container object. Khi xóa container, runtime thường xóa vùng ghi này. Vì vậy, không nên xem writable layer là nơi lưu dữ liệu cần giữ lâu dài sau khi container bị xóa.

## 6. Copy-on-write và copy-up

**Copy-on-write (CoW)** là kỹ thuật trì hoãn việc sao chép dữ liệu cho đến khi có thao tác ghi. Khi chỉ đọc, hệ thống có thể dùng trực tiếp dữ liệu ở lớp nền. Khi cần thay đổi một đối tượng thuộc lớp chỉ đọc, storage driver tạo phiên bản có thể ghi ở lớp trên.

Với một tệp nằm trong image layer, quy trình khái quát có thể là:

1. Ứng dụng mở tệp để đọc: nội dung được lấy từ lớp image.
2. Ứng dụng mở tệp để ghi hoặc thay đổi nội dung.
3. Driver tạo bản sao của tệp ở writable layer (copy-up).
4. Thao tác ghi được thực hiện trên bản sao ở lớp ghi.
5. Từ đó, filesystem hợp nhất trả về phiên bản ở lớp ghi.

~~~mermaid
flowchart TD
    R["Đọc tệp cấu hình"]
    LOWER["Tệp trong image layer chỉ đọc"]
    W["Yêu cầu sửa tệp"]
    COPY["Copy-up sang writable layer"]
    UPPER["Cập nhật bản sao ở lớp ghi"]
    VIEW["Filesystem hợp nhất hiển thị phiên bản mới"]
    R --> LOWER --> W --> COPY --> UPPER --> VIEW
~~~

Copy-up thường xảy ra khi đối tượng ở lớp dưới cần được sửa. Nếu tệp đã nằm trong writable layer, các lần ghi tiếp theo không cần copy-up từ image nữa. Chi tiết copy-up có thể phụ thuộc filesystem, kernel, storage driver và loại thao tác; không nên giả định mọi trường hợp đều sao chép chính xác cùng một lượng byte.

### 6.1. Tác động đến hiệu năng

Copy-up có thể làm lần ghi đầu tiên vào một tệp lớn tốn thời gian và I/O hơn dự kiến. Ví dụ, ứng dụng chỉ sửa vài byte trong một tệp cấu hình rất lớn, nhưng driver có thể cần tạo bản sao ở upper layer trước khi sửa.

Vì vậy:

- Đọc nhiều từ image layer thường tận dụng được dữ liệu nền dùng chung.
- Ghi lần đầu vào tệp ở lớp dưới có thể phát sinh chi phí copy-up.
- Tạo tệp mới trong writable layer không cần sao chép tệp nền.
- Ghi lặp lại vào tệp đã được copy-up thường tác động đến phiên bản ở upper layer.
- Workload ghi nhiều hoặc ghi tệp lớn nên được đánh giá bằng benchmark thực tế của storage driver.

Copy-on-write tiết kiệm việc sao chép toàn bộ filesystem khi khởi tạo container, nhưng không làm cho mọi thao tác ghi trở nên miễn phí.

## 7. OverlayFS: cách Linux ghép các lớp

Trên Linux, OverlayFS là một filesystem dạng union mount, cho phép kết hợp một hoặc nhiều cây thư mục nền chỉ đọc với một cây thư mục ghi.

Các thành phần thường gặp:

- **lowerdir:** một hoặc nhiều cây thư mục nền, thường chỉ đọc.
- **upperdir:** cây thư mục ghi, lưu các tệp mới và thay đổi.
- **workdir:** thư mục làm việc mà OverlayFS cần cho một số thao tác nội bộ.
- **merged:** điểm mount mà tiến trình nhìn thấy filesystem hợp nhất.

~~~mermaid
flowchart TD
    LOWER["lowerdir: image layers"]
    UPPER["upperdir: container changes"]
    WORK["workdir: metadata nội bộ"]
    OFS["OverlayFS"]
    MERGED["merged: filesystem container nhìn thấy"]
    LOWER --> OFS
    UPPER --> OFS
    WORK --> OFS
    OFS --> MERGED
~~~

Một runtime có thể dùng OverlayFS hoặc storage driver/snapshotter khác. Docker trước đây có storage driver **overlay2** trên Linux; các phiên bản mới có thể dùng snapshotter hoặc cơ chế lưu trữ khác tùy cấu hình. OCI image format không bắt buộc runtime phải dùng OverlayFS.

### 7.1. Tra cứu đối tượng

Khi đọc đường dẫn trong merged view, OverlayFS xét các lớp theo thứ tự ưu tiên. Nếu một đối tượng tồn tại ở upperdir, phiên bản đó thường che khuất đối tượng cùng đường dẫn ở lowerdir. Nếu upper không có đối tượng, hệ thống có thể tìm ở các lower layer.

Các thư mục cùng tên ở nhiều lớp được hợp nhất theo quy tắc OverlayFS, trừ trường hợp có metadata như opaque directory khiến nội dung ở lower bị ẩn.

### 7.2. Xóa tệp và whiteout

Nếu một tệp chỉ tồn tại ở lowerdir mà ứng dụng yêu cầu xóa, filesystem không thể xóa trực tiếp dữ liệu của image layer chỉ đọc. Thay vào đó, OverlayFS dùng một đối tượng đánh dấu gọi là **whiteout** trong upperdir để che tệp ở lớp dưới khỏi merged view.

Nếu xóa một tệp vốn đã nằm trong upperdir, driver có thể xóa trực tiếp phiên bản đó. Với thư mục, các quy tắc opaque directory và whiteout giúp biểu diễn việc ẩn một phần hoặc toàn bộ nội dung từ lớp dưới.

Whiteout là metadata điều khiển cách áp dụng layer, không phải nội dung ứng dụng thông thường. Khi image được đóng gói thành layer mới, các dấu hiệu xóa cần được biểu diễn để khi áp dụng layer, tệp cũ không xuất hiện lại.

## 8. Các lớp image trong quá trình build

Dockerfile hoặc công cụ build tương tự thường tạo image bằng một chuỗi bước. Một số bước tạo thay đổi filesystem; một số bước chủ yếu thay đổi metadata cấu hình image.

Ví dụ:

~~~dockerfile
FROM alpine:3.21

RUN apk add --no-cache ca-certificates
WORKDIR /app
COPY app ./app
ENV APP_MODE=production
USER 10001
ENTRYPOINT ["/app/app"]
~~~

Có thể hiểu khái quát:

- **FROM** chọn image nền.
- **RUN** thực thi lệnh trong môi trường build và thường tạo changeset filesystem.
- **COPY** thêm nội dung vào filesystem image.
- **WORKDIR**, **ENV**, **USER** và **ENTRYPOINT** chủ yếu thiết lập metadata/cấu hình cho container, không nhất thiết tạo layer filesystem mới.
- **ENTRYPOINT** và **CMD** quyết định chương trình mặc định khi container khởi chạy.

Số lượng layer thực tế và cách cache build phụ thuộc builder, định dạng image và các lệnh sử dụng. Không nên hiểu rằng mỗi dòng Dockerfile luôn tạo một layer filesystem riêng.

### 8.1. Vì sao thứ tự lệnh ảnh hưởng cache?

Builder có thể tái sử dụng kết quả của các bước trước nếu đầu vào và lệnh của bước đó không thay đổi. Nếu một bước sớm bị thay đổi, các bước phía sau có thể phải chạy lại.

Ví dụ, dependency ít thay đổi được copy trước mã nguồn để tận dụng cache:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
~~~

Nếu copy toàn bộ mã nguồn trước khi cài dependency, thay đổi một tệp ứng dụng có thể làm mất cache của bước cài đặt. Tối ưu cache build giảm thời gian build và truyền image, nhưng cần bảo đảm dependency lockfile và nội dung đầu vào được quản lý đúng.

### 8.2. Không xóa bí mật bằng một layer sau

Giả sử một layer thêm tệp chứa mật khẩu, rồi layer sau xóa tệp đó. Tệp bị xóa có thể không xuất hiện trong merged filesystem cuối, nhưng byte nhạy cảm vẫn còn trong layer trước đó của image.

Do image gồm nhiều layer bất biến, một layer mới chỉ có thể che hoặc đánh dấu xóa nội dung cũ; nó không sửa lại blob của layer trước. Vì vậy:

- Không đưa token, private key hoặc mật khẩu vào layer build.
- Dùng secret mount hoặc cơ chế secret riêng của builder/runtime.
- Dùng **.dockerignore** để loại tệp không cần thiết khỏi build context.
- Nếu bí mật đã bị đưa vào image, cần thu hồi bí mật và build lại image sạch; xóa tệp trong Dockerfile ở bước sau là chưa đủ.

## 9. Writable layer và volume khác nhau như thế nào?

Writable layer thuận tiện cho các thay đổi tạm thời của container. Dữ liệu cần tồn tại độc lập với vòng đời container nên được đặt trong volume hoặc bind mount.

| Đặc điểm | Writable layer | Volume | Bind mount |
|---|---|---|---|
| Vị trí | Vùng ghi do runtime quản lý cho container | Vùng lưu trữ do runtime hoặc plugin quản lý | Đường dẫn được chỉ định trên host |
| Vòng đời | Gắn với container; thường bị xóa khi xóa container | Có thể tồn tại sau khi xóa container | Dữ liệu nằm trên host, độc lập với container |
| Chia sẻ | Riêng cho container đó | Có thể gắn vào nhiều container | Có thể mount cùng đường dẫn vào nhiều container |
| Hiệu năng | Có thể chịu chi phí copy-up và storage driver | Phụ thuộc loại volume và driver | Phụ thuộc filesystem và đường dẫn host |
| Trường hợp dùng | Tệp tạm, thay đổi runtime không cần giữ | Database, uploads, dữ liệu ứng dụng cần giữ | Mã nguồn, cấu hình hoặc thư mục host cần truy cập trực tiếp |

Ví dụ dùng named volume:

~~~sh
docker volume create app-data
docker run -d --name app \
  -v app-data:/var/lib/app \
  my-app:1.0
~~~

Dữ liệu ghi vào **/var/lib/app** được lưu trong volume. Khi container bị xóa, volume vẫn có thể tồn tại cho đến khi được xóa riêng.

Ví dụ bind mount:

~~~sh
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  my-app:1.0
~~~

Đường dẫn **/srv/app-config** trên host được gắn vào **/etc/app** trong container ở chế độ chỉ đọc. Bind mount có thể làm lộ dữ liệu host hoặc cho phép container sửa dữ liệu host nếu cấu hình quyền ghi; cần giới hạn đường dẫn và quyền.

## 10. Điều gì xảy ra khi container dừng, khởi động lại hoặc bị xóa?

Vòng đời writable layer khác vòng đời image:

- **Tạo container:** runtime tạo container metadata và writable layer/snapshot dựa trên image.
- **Chạy container:** tiến trình đọc filesystem hợp nhất; các thay đổi được ghi vào writable layer hoặc mount ngoài.
- **Dừng container:** tiến trình kết thúc, writable layer thường vẫn được giữ cùng container object.
- **Khởi động lại cùng container:** các thay đổi trong writable layer thường vẫn còn.
- **Xóa container:** writable layer gắn với container thường được thu hồi; dữ liệu trong volume hoặc bind mount không tự động bị xóa theo container.

~~~mermaid
stateDiagram-v2
    [*] --> Created: tạo từ image
    Created --> Running: start
    Running --> Stopped: stop
    Stopped --> Running: start lại
    Stopped --> Removed: xóa container
    Created --> Removed: xóa container
    Removed --> [*]
~~~

Một container mới được tạo từ cùng image sẽ có writable layer mới. Nó không tự nhận thay đổi runtime từ writable layer của container cũ.

Một số công cụ cho phép tạo image mới từ trạng thái container, ví dụ **docker commit**. Đây là thao tác snapshot thay đổi vào image mới, nhưng không thay thế quy trình build có thể tái lập. Dữ liệu quan trọng vẫn nên nằm trong volume hoặc hệ thống lưu trữ được quản lý riêng.

## 11. Quan sát layer và thay đổi của container

Một số lệnh Docker hữu ích:

Xem danh sách image:

~~~sh
docker image ls
~~~

Xem lịch sử các bước/layer của image:

~~~sh
docker history my-app:1.0
~~~

Xem metadata image:

~~~sh
docker image inspect my-app:1.0
~~~

Tạo container thử nghiệm:

~~~sh
docker run -d --name layer-demo alpine:3.21 sleep 600
~~~

Ghi một tệp vào filesystem của container:

~~~sh
docker exec layer-demo sh -c 'echo hello > /tmp/demo.txt'
~~~

Xem thay đổi filesystem so với image:

~~~sh
docker diff layer-demo
~~~

**docker diff** thường liệt kê các đường dẫn được thêm (A), thay đổi (C) hoặc xóa (D) trong writable layer. Kết quả là góc nhìn thay đổi ở cấp filesystem; nó không phải phép đo byte NAND hoặc tổng write amplification của thiết bị.

Dọn container thử nghiệm:

~~~sh
docker rm -f layer-demo
~~~

Khi xóa container, writable layer của ví dụ được thu hồi. Image **alpine:3.21** vẫn còn nếu không được xóa riêng.

Các lệnh và output có thể khác giữa phiên bản Docker, runtime và storage driver. Với containerd hoặc runtime khác, dùng công cụ tương ứng để xem image, snapshot và thay đổi filesystem.

## 12. Chế độ root filesystem chỉ đọc

Một container có thể được chạy với root filesystem ở chế độ chỉ đọc. Điều này giúp giảm nơi ứng dụng có thể ghi dữ liệu ngoài dự kiến.

Ví dụ:

~~~sh
docker run --read-only \
  --tmpfs /tmp \
  --mount type=volume,src=app-data,dst=/var/lib/app \
  my-app:1.0
~~~

Trong ví dụ:

- Root filesystem của container được yêu cầu ở chế độ chỉ đọc.
- **/tmp** là vùng tmpfs trong RAM, phù hợp cho tệp tạm.
- **/var/lib/app** là volume có thể ghi để lưu dữ liệu cần giữ.

Ứng dụng cần được thiết kế để ghi vào đúng các đường dẫn được cấp. Một số chương trình cần ghi PID file, cache, socket hoặc log trong các thư mục khác; cần cấu hình các đường dẫn đó rõ ràng trước khi bật read-only root filesystem.

Chế độ chỉ đọc của root filesystem không tự làm volume hoặc bind mount chỉ đọc. Mỗi mount có quyền riêng và phải được cấu hình tương ứng.

## 13. Tác động của lớp ghi đến hiệu năng và dung lượng

Writable layer có thể thuận tiện nhưng có chi phí:

- Copy-up làm tăng I/O và độ trễ ở lần sửa đầu tiên một tệp thuộc lớp dưới.
- Nhiều tệp nhỏ và thao tác metadata có thể tạo overhead cho storage driver.
- Ghi dữ liệu lớn vào lớp ghi làm tăng dung lượng của container snapshot.
- Xóa tệp ở lớp dưới có thể tạo whiteout thay vì thu hồi ngay byte ở layer image.
- Container ghi nhiều có thể làm filesystem host đầy dù image ban đầu nhỏ.

Đặc biệt, ứng dụng cơ sở dữ liệu thường ghi nhiều, cập nhật ngẫu nhiên và cần kiểm soát durability. Đặt data directory của database trong writable layer có thể gây thêm chi phí copy-up hoặc storage driver và làm dữ liệu phụ thuộc vòng đời container. Nên dùng volume hoặc storage chuyên dụng, sau đó kiểm tra hiệu năng và độ bền theo yêu cầu của ứng dụng.

Cũng cần phân biệt dung lượng image đã tải với dung lượng container đang sử dụng. Một image có thể được nhiều container chia sẻ; mỗi container lại có phần writable riêng. Dung lượng hiển thị ở công cụ quản lý có thể tính các layer dùng chung theo cách khác với tổng kích thước từng image, nên không cộng đơn giản các con số hiển thị nếu chưa hiểu cách báo cáo.

## 14. Quản lý image layer hiệu quả

Một số thực hành giúp image gọn, build nhanh và dễ bảo trì:

- **Dùng base image phù hợp:** chỉ chọn môi trường và thư viện thật sự cần.
- **Sắp xếp bước build hợp lý:** đặt các dependency ít thay đổi trước các tệp mã nguồn thường xuyên thay đổi để tận dụng cache.
- **Gộp thao tác liên quan khi phù hợp:** tránh để tệp tạm hoặc package cache không cần thiết tồn tại trong layer cuối.
- **Dùng multi-stage build:** build trong stage đầy đủ công cụ, sau đó chỉ copy artifact cần thiết sang runtime stage nhỏ hơn.
- **Dùng .dockerignore:** tránh đưa thư mục build, log, tệp bí mật và dữ liệu cục bộ vào build context.
- **Pin phiên bản hoặc digest:** giúp xác định chính xác nội dung base image được dùng.
- **Quét image:** kiểm tra thư viện dễ tổn thương và cấu hình không an toàn.
- **Tránh ghi dữ liệu bền vững vào writable layer:** chuyển sang volume hoặc storage phù hợp.

Ví dụ multi-stage build:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server
USER 10001
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Image runtime chỉ chứa binary và thành phần cần thiết để chạy, không phải toàn bộ compiler và source tree ở build stage. Builder có thể tái sử dụng layer theo cache nếu các đầu vào không đổi.

## 15. Bảo mật và tính toàn vẹn của image

Image layer là artifact có thể phân phối qua registry. Vì vậy, tính toàn vẹn và nguồn gốc của image ảnh hưởng trực tiếp đến môi trường chạy.

Một số nguyên tắc:

- Chỉ lấy image từ registry và nguồn đáng tin cậy.
- Kiểm tra digest hoặc chữ ký nếu quy trình triển khai yêu cầu.
- Dùng image đã được cập nhật và quét lỗ hổng.
- Không đóng gói secret vào layer, kể cả khi có bước xóa ở layer sau.
- Giới hạn quyền ghi của container và ưu tiên root filesystem chỉ đọc khi ứng dụng hỗ trợ.
- Chỉ mount volume hoặc bind mount cần thiết; tránh cấp quyền truy cập rộng vào host.
- Theo dõi dung lượng writable layer để phát hiện ứng dụng ghi ngoài dự kiến.

Container không tự trở nên an toàn chỉ vì image layer chỉ đọc. Một ứng dụng có quyền ghi vào writable layer vẫn có thể làm đầy filesystem, ghi dữ liệu nhạy cảm hoặc sửa tệp cấu hình runtime. Cần kết hợp quyền người dùng, capabilities, seccomp, LSM, mount policy và giới hạn tài nguyên.

## 16. Các hiểu lầm thường gặp

- **“Sửa tệp trong container sẽ sửa image.”** Thay đổi thông thường nằm trong writable layer của container; image layer gốc vẫn bất biến.
- **“Mọi container từ cùng image có chung vùng ghi.”** Chúng dùng chung các layer nền chỉ đọc nhưng có writable layer riêng.
- **“Xóa container thì dữ liệu trong volume cũng mất.”** Writable layer thường bị xóa; volume và bind mount có vòng đời riêng.
- **“Mỗi dòng Dockerfile tạo đúng một layer.”** Một số lệnh tạo filesystem changeset; nhiều lệnh khác chỉ thiết lập metadata cấu hình.
- **“Xóa secret ở layer cuối là đủ.”** Nội dung có thể còn trong layer trước; cần thu hồi secret và build image sạch.
- **“Copy-on-write chỉ sao chép đúng vài byte thay đổi.”** Copy-up có thể cần sao chép cả tệp hoặc metadata tùy implementation.
- **“Image layer luôn dùng OverlayFS.”** OverlayFS là một cách triển khai phổ biến trên Linux; runtime có thể dùng storage driver hoặc snapshotter khác.
- **“Read-only root filesystem làm mọi đường dẫn đều chỉ đọc.”** Volume, tmpfs và bind mount có quyền riêng.

## 17. Ghi nhớ

- Image gồm metadata và các layer filesystem bất biến; nhiều image hoặc container có thể dùng chung layer nền.
- Container được tạo từ image có filesystem hợp nhất và vùng ghi riêng.
- Writable layer lưu tệp mới, thay đổi và whiteout; nó thường bị thu hồi khi container bị xóa.
- Copy-on-write trì hoãn copy-up đến khi cần sửa đối tượng ở lớp chỉ đọc.
- OverlayFS thường dùng lowerdir, upperdir, workdir và merged view để ghép các lớp.
- Xóa tệp thuộc lower layer cần metadata whiteout để tệp không xuất hiện trong filesystem hợp nhất.
- Volume và bind mount phù hợp với dữ liệu cần tồn tại độc lập với vòng đời container.
- Read-only root filesystem có thể giảm thao tác ghi ngoài dự kiến; các mount riêng vẫn có quyền độc lập.
- Cần quản lý layer, build cache, secret, digest và nguồn image để kiểm soát hiệu năng, dung lượng và bảo mật.

