# Chia sẻ layer giữa nhiều image và cách đọc dung lượng sử dụng

Nhiều container image có thể tham chiếu cùng một filesystem layer. Engine và registry tận dụng định danh nội dung của layer để lưu trữ và truyền dữ liệu dùng chung một lần trong phạm vi kho tương ứng. Vì vậy, tổng dung lượng hiển thị khi cộng kích thước từng image thường lớn hơn dung lượng thực tế mà các image đó chiếm riêng trên đĩa.

Để đọc đúng dung lượng, cần phân biệt kích thước logic của một image, phần layer được chia sẻ, phần layer chỉ thuộc image đó, lớp ghi của container, build cache, volume và dữ liệu log. Các con số này mô tả những vùng lưu trữ khác nhau; không nên cộng hoặc so sánh chúng mà chưa hiểu phạm vi đo.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers và runtime, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu cơ chế chia sẻ layer giúp tối ưu dung lượng tải, tốc độ triển khai và chi phí lưu trữ khi vận hành nhiều dịch vụ.

## 1. Vì sao nhiều image có thể dùng chung layer?

Một image thường được xây dựng từ image nền và các thay đổi filesystem được thêm qua các bước build. Manifest của image tham chiếu đến danh sách layer theo thứ tự. Mỗi layer có digest xác định nội dung byte của nó. Nếu hai image tham chiếu đến cùng một blob layer có cùng digest và media type tương thích, registry hoặc engine có thể nhận diện rằng đó là cùng một nội dung.

Ví dụ, hai dịch vụ Java dùng chung image nền Java runtime:

~~~dockerfile
# Dockerfile của service-orders
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY orders.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

~~~dockerfile
# Dockerfile của service-billing
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY billing.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Hai image có thể cùng tham chiếu các layer của image nền, trong khi mỗi image có layer ứng dụng riêng. Khi pull cả hai image về cùng một Docker Engine, các layer nền đã có có thể được tái sử dụng; engine chỉ cần tải các layer còn thiếu.

Sơ đồ khái quát:

~~~mermaid
flowchart TB
    subgraph Orders["Image service-orders"]
        O3[Layer orders.jar]
        O2[Layer metadata / app path]
        O1[Layer Java runtime]
    end
    subgraph Billing["Image service-billing"]
        B3[Layer billing.jar]
        B2[Layer metadata / app path]
        B1[Layer Java runtime]
    end
    O3 --> O2 --> O1
    B3 --> B2 --> B1
    O1 --- B1
~~~

Trong sơ đồ, hai image có thể dùng chung nội dung layer Java runtime. Các layer chứa artifact riêng vẫn được lưu độc lập. Hình vẽ chỉ minh họa quan hệ tham chiếu; số lượng layer thực tế phụ thuộc Dockerfile, image nền, builder và định dạng image.

### 1.1. Digest và kho lưu trữ theo nội dung

Digest được tính từ nội dung của đối tượng. Khi hai manifest tham chiếu đến layer có cùng digest, client có thể xác định chúng cần cùng một blob. Registry thường lưu blob theo digest trong phạm vi kho lưu trữ của nó, còn engine có thể dùng content store hoặc cơ chế snapshot để tránh lưu trùng nội dung đã có.

Việc chia sẻ có thể diễn ra ở nhiều nơi:

- **Registry:** nhiều tag hoặc image manifest có thể tham chiếu cùng blob layer. Registry có thể lưu blob một lần và phục vụ nhiều lần tải.
- **Docker Engine trên một host:** nhiều image cục bộ có thể dùng chung layer đã tải hoặc đã tạo.
- **Build cache:** builder có thể tái sử dụng kết quả của các bước build nếu đầu vào và khóa cache phù hợp. Đây là cơ chế cache có quan hệ với layer nhưng không đồng nhất với việc image cùng tham chiếu một layer.

Chia sẻ layer không có nghĩa mọi máy trong cụm tự động dùng chung một bản lưu vật lý. Mỗi host có content store và vùng lưu trữ riêng, trừ khi kiến trúc lưu trữ cụ thể cung cấp cơ chế dùng chung. Việc hai image ở hai host cùng digest không làm dung lượng trên host thứ nhất tự giảm vì host thứ hai đã có layer đó.

### 1.2. Khi nào layer không được chia sẻ?

Hai layer chỉ có thể được tái sử dụng như cùng một blob khi nội dung được định danh khớp. Nếu một layer bị thay đổi dù chỉ một byte, digest sẽ thay đổi và nó trở thành nội dung khác. Các tình huống thường khiến layer khác nhau:

- Hai image dùng phiên bản image nền khác nhau.
- Một Dockerfile thêm hoặc cập nhật file trong layer.
- Build tạo ra nội dung không xác định hoặc có timestamp/metadata thay đổi.
- Công cụ tạo layer với nội dung nén hoặc media type khác nhau, khiến blob được phân phối có digest khác.
- Image được build trên những đầu vào, dependency hoặc nền tảng khác nhau.

Một image mới không nhất thiết phải tải lại tất cả layer. Nếu phần nền không đổi, các layer có digest giống nhau vẫn có thể được tái sử dụng; chỉ phần thay đổi cần tải hoặc lưu thêm.

## 2. Quan hệ giữa image layer, container writable layer và volume

Image layer thường được quản lý như nội dung chỉ đọc. Khi tạo container, engine kết hợp các layer image với một lớp ghi riêng cho container. Trên các storage driver kiểu copy-on-write như OverlayFS, lớp ghi lưu thay đổi của container; các layer image ở dưới được dùng làm nền.

| Thành phần | Vai trò | Vòng đời điển hình |
|---|---|---|
| Image layers | Filesystem nền của image | Tồn tại khi image hoặc nội dung liên quan còn được tham chiếu |
| Container writable layer | Ghi các thay đổi phát sinh khi container chạy | Gắn với container; thường mất khi xóa container |
| Volume | Lưu dữ liệu cần tồn tại độc lập với container | Có vòng đời riêng; cần được quản lý và xóa riêng |
| Bind mount | Gắn đường dẫn từ host vào container | Dữ liệu thuộc filesystem host |
| Build cache | Lưu kết quả trung gian để tăng tốc build | Được builder quản lý, có thể dọn theo chính sách cache |
| Container logs | Lưu log theo logging driver và cấu hình | Phụ thuộc logging driver, chính sách rotation và nơi lưu log |

Sự phân biệt này rất quan trọng khi điều tra dung lượng. Image size không bao gồm toàn bộ dữ liệu mà ứng dụng ghi vào volume, bind mount hoặc hệ thống log bên ngoài. Tương tự, xóa một image không đồng nghĩa volume được xóa.

### 2.1. Copy-on-write và lớp ghi của container

Với OverlayFS, các thư mục layer chỉ đọc có thể được ghép thành các lower directories; mỗi container có một upper directory để ghi thay đổi. Khi tiến trình sửa file có sẵn từ layer chỉ đọc, storage driver có thể phải copy file đó lên lớp ghi trước khi cập nhật. Khi xóa file từ layer dưới, cơ chế whiteout có thể được dùng để che file khỏi filesystem hợp nhất.

Điều này có một hệ quả: kích thước writable layer không chỉ là tổng byte mà ứng dụng chủ động thêm. Việc sửa một file lớn có thể làm phát sinh copy-up; metadata và các thao tác filesystem cũng có thể ảnh hưởng đến dung lượng. Vì vậy, container size là chỉ số hữu ích nhưng không phải phép đo hoàn hảo về lượng dữ liệu nghiệp vụ mới tạo.

Nếu ứng dụng ghi dữ liệu cần giữ lại lâu dài, nên dùng volume hoặc dịch vụ lưu trữ phù hợp. Không nên dựa vào writable layer làm nơi lưu dữ liệu bền vững vì lớp này gắn với vòng đời container.

### 2.2. Layer image không phải build cache

Build cache lưu kết quả các bước build để có thể tái sử dụng khi build lại. Image layer là thành phần của image đã được đóng gói và tham chiếu trong manifest. Hai cơ chế có thể chia sẻ nội dung hoặc dựa trên cùng dữ liệu, nhưng vòng đời và cách tính dung lượng khác nhau.

Ví dụ, một bước build tải dependency có thể nằm trong build cache nhưng không xuất hiện trong image cuối cùng nếu multi-stage build loại bỏ các file trung gian. Ngược lại, layer runtime có trong image đã phát hành có thể được nhiều image khác dùng chung dù không còn phụ thuộc vào cache của bước build tạo ra nó.

Khi phân tích dung lượng, hãy xem build cache riêng với image và container. Dọn build cache có thể làm build sau chậm hơn; dọn image không nhất thiết dọn hết cache.

## 3. Dung lượng hiển thị của image có thể gây hiểu nhầm

Một image được mô tả bởi nhiều layer. Khi công cụ hiển thị kích thước image, con số thường phản ánh tổng kích thước logic của các layer trong image đó. Nếu một layer được nhiều image dùng chung, kích thước layer vẫn có thể xuất hiện trong tổng của từng image khi hiển thị riêng.

Ví dụ minh họa:

| Image | Layer nền dùng chung | Layer riêng | Kích thước logic hiển thị |
|---|---:|---:|---:|
| orders:1.0 | 300 MB | 80 MB | 380 MB |
| billing:1.0 | 300 MB | 60 MB | 360 MB |
| catalog:1.0 | 300 MB | 100 MB | 400 MB |

Nếu cộng kích thước logic của ba image, ta nhận được 1.140 MB. Nhưng nếu layer nền 300 MB chỉ được lưu một lần trên host, phần image content duy nhất có thể gần 540 MB (300 MB nền + 80 MB + 60 MB + 100 MB), chưa tính metadata, filesystem overhead và các thành phần lưu trữ khác.

Các số liệu trong bảng chỉ để minh họa cách tính. Kích thước thực tế phụ thuộc cách layer được nén, storage driver, filesystem và cách công cụ báo cáo.

### 3.1. Kích thước logic, kích thước dùng chung và kích thước duy nhất

Ba khái niệm cần phân biệt:

- **Kích thước logic của image:** tổng kích thước các layer mà image tham chiếu theo cách công cụ báo cáo.
- **Kích thước dùng chung (shared size):** phần nội dung layer mà image chia sẻ với image khác trong phạm vi engine hoặc công cụ đang thống kê.
- **Kích thước duy nhất (unique size):** phần nội dung chỉ thuộc image đó, không tính phần dùng chung theo cách thống kê.

Khi tính dung lượng thực tế của tập image, không cộng lặp phần shared size. Tuy nhiên, số liệu shared/unique là cách engine phân loại các layer mà nó quản lý; chúng không nhất thiết bằng chính xác số block vật lý trên thiết bị lưu trữ.

### 3.2. Dung lượng logic không luôn bằng block vật lý

Engine có thể báo kích thước layer theo byte logic hoặc kích thước blob. Filesystem và storage backend lại quản lý block, inode, metadata, sparse file, compression, reflink hoặc copy-on-write theo cách riêng. Vì vậy:

- Kích thước logic có thể lớn hơn hoặc nhỏ hơn dung lượng block được cấp phát.
- Nhiều layer dùng chung nội dung không nhất thiết tương ứng với cách tính đơn giản khi dùng công cụ du.
- OverlayFS có thể giữ nhiều thư mục layer và metadata khiến cách đo trực tiếp khác số liệu CLI.
- Dữ liệu log, volume, cache và file tạm có thể nằm ở các vị trí khác nhau.

Để hiểu mức sử dụng đĩa, hãy kết hợp số liệu Docker với dung lượng filesystem trên host và xác định Docker data root cùng logging/storage driver đang dùng.

## 4. Đọc dung lượng bằng các lệnh Docker

### 4.1. Xem danh sách image và kích thước logic

~~~bash
docker image ls
~~~

Lệnh liệt kê repository, tag, image ID, thời điểm tạo và kích thước. Kích thước hiển thị cho mỗi image thường là tổng kích thước logic của các layer thuộc image đó. Nếu nhiều image chia sẻ layer, cộng cột SIZE của tất cả image sẽ đếm lặp phần layer dùng chung.

Có thể lọc theo repository hoặc tag để so sánh các phiên bản:

~~~bash
docker image ls registry.example.com/team/orders
docker image ls --digests
~~~

Tag và digest giúp xác định image; kích thước trong danh sách giúp nhận diện image lớn bất thường. Không dùng riêng cột SIZE để kết luận tổng dung lượng image đang chiếm trên host.

### 4.2. Xem tổng quan và chi tiết bằng docker system df

Lệnh nên dùng đầu tiên khi muốn biết Docker Engine đang sử dụng bao nhiêu dung lượng:

~~~bash
docker system df
~~~

Kết quả tổng hợp dung lượng theo các nhóm như images, containers, local volumes và build cache. Cột reclaimable cho biết phần được Docker đánh giá là có thể thu hồi theo điều kiện hiện tại; đây là ước lượng theo đối tượng Docker quản lý, không phải lời khuyên tự động xóa.

Để xem chi tiết hơn:

~~~bash
docker system df -v
~~~

Ở chế độ verbose, Docker có thể trình bày các cột như SIZE, SHARED SIZE, UNIQUE SIZE và số container đang tham chiếu image. Các cột này giúp nhận biết layer dùng chung và phần riêng của image. Cấu trúc đầu ra có thể khác theo phiên bản Docker Engine/CLI và loại image store; hãy đọc header thực tế của môi trường đang kiểm tra.

Ví dụ minh họa cách diễn giải:

| Image | SIZE | SHARED SIZE | UNIQUE SIZE | Cách hiểu |
|---|---:|---:|---:|---|
| orders:1.0 | 380 MB | 300 MB | 80 MB | 300 MB dùng chung, 80 MB riêng |
| billing:1.0 | 360 MB | 300 MB | 60 MB | 300 MB dùng chung, 60 MB riêng |

Các giá trị chỉ mang tính minh họa. Nếu engine cho biết image đang được container sử dụng, phần đó thường không thể thu hồi bằng thao tác xóa image trong khi tham chiếu còn tồn tại.

### 4.3. Xem writable layer của container

Để xem kích thước writable layer của container:

~~~bash
docker ps --size
~~~

Lệnh này hiển thị container đang chạy và kích thước lớp ghi. Tùy phiên bản CLI, thông tin có thể được trình bày thêm dưới dạng virtual size. Writable layer phản ánh thay đổi trong filesystem container theo cách storage driver báo cáo; nó không bao gồm dữ liệu nằm trong volume hoặc bind mount.

Với một container cụ thể, có thể yêu cầu engine trả về số liệu kích thước:

~~~bash
docker inspect --size ten-container
~~~

Trong kết quả inspect, các trường SizeRw và SizeRootFs có thể xuất hiện:

- **SizeRw:** kích thước lớp ghi của container.
- **SizeRootFs:** kích thước root filesystem mà engine báo cáo, thường bao gồm image layers và writable layer.

Đây là số liệu do engine/storage backend cung cấp; không nên coi SizeRootFs là lượng block độc lập mà container chiếm trên đĩa khi có layer dùng chung.

### 4.4. Xem storage driver và Docker data root

Khi số liệu Docker khác với số liệu host, hãy xác định cách engine lưu trữ:

~~~bash
docker info
~~~

Trong kết quả, chú ý các trường Storage Driver và Docker Root Dir. Storage driver hoặc image store đang dùng ảnh hưởng đến cách layer và snapshot được lưu. Trên Linux, thư mục dữ liệu mặc định thường nằm dưới /var/lib/docker, nhưng có thể được đổi cấu hình; không nên giả định đường dẫn mặc định luôn đúng.

Để xem dung lượng filesystem chứa Docker data root:

~~~bash
df -h
~~~

Quản trị viên có thể dùng công cụ hệ thống như du để điều tra thư mục dữ liệu sau khi xác định đúng Docker Root Dir. Tuy nhiên, các thư mục nội bộ của engine có cấu trúc và vòng đời riêng. Không xóa, di chuyển hoặc sửa trực tiếp file trong data root để giải phóng dung lượng; hãy dùng lệnh Docker hoặc công cụ quản lý storage được hỗ trợ.

## 5. Các nguồn sử dụng dung lượng khác cần tính đến

Image không phải nguồn duy nhất làm đầy đĩa trên host. Một container nhỏ có thể tạo ra nhiều dữ liệu log; volume có thể chứa database lớn; build cache có thể tăng theo số lần build.

| Nguồn | Cách quan sát | Lưu ý |
|---|---|---|
| Image layers | docker image ls, docker system df -v | Có thể dùng chung giữa nhiều image |
| Container writable layer | docker ps --size, docker inspect --size | Không đại diện cho dữ liệu volume |
| Volume | docker volume ls, docker system df -v | Dữ liệu có vòng đời riêng, cần backup |
| Build cache | docker system df -v, công cụ builder tương ứng | Dọn cache có thể làm build sau chậm hơn |
| Container logs | Logging driver, cấu hình log rotation và vị trí log | Có thể tăng nhanh nếu không giới hạn |
| Bind mount | df, du trên filesystem host | Dữ liệu thuộc đường dẫn host |

Một số logging driver gửi log ra hệ thống bên ngoài; một số lưu cục bộ. Dung lượng log và khả năng xoay vòng phụ thuộc driver cùng cấu hình. Tương tự, dữ liệu volume có thể nằm trên filesystem, plugin storage hoặc hệ thống lưu trữ từ xa.

### 5.1. Volume và bind mount

Volume được Docker quản lý và có thể được gắn vào nhiều container. Xóa container không đồng nghĩa xóa volume. Điều này giúp dữ liệu bền vững qua việc thay container, nhưng cũng có nghĩa volume không được tính vào kích thước image.

~~~bash
docker volume ls
docker volume inspect ten-volume
~~~

Bind mount trỏ trực tiếp đến đường dẫn trên host. Dung lượng của nó được tính vào filesystem chứa đường dẫn đó, không nằm trong writable layer của container. Khi ứng dụng ghi nhiều file vào bind mount, số liệu docker ps --size có thể vẫn nhỏ dù đĩa host tăng đáng kể.

### 5.2. Build cache

Build cache lưu các kết quả trung gian nhằm tăng tốc build. BuildKit và Buildx có thể quản lý cache riêng theo builder. Với Buildx, có thể xem mức sử dụng cache bằng:

~~~bash
docker buildx du
~~~

Kết quả phụ thuộc builder đang chọn và loại cache. Cache có thể bao gồm dữ liệu không nằm trong image cuối cùng. Khi cần giải phóng dung lượng, hãy cân nhắc thời gian build lại và chính sách giữ cache của nhóm.

## 6. Tối ưu chia sẻ layer và giảm dung lượng

### 6.1. Dùng image nền thống nhất và có kiểm soát

Nếu nhiều dịch vụ dùng cùng runtime và nền tảng, dùng một image nền đã được chuẩn hóa có thể tăng khả năng chia sẻ layer. Nên chọn phiên bản có chủ đích, cập nhật theo lịch và pin digest khi cần tính tái lập. Không nên dùng tag trôi nổi như latest làm cơ sở duy nhất để bảo đảm các nhóm đang build cùng một nội dung.

Khi cập nhật image nền, nhiều image con có thể cần build lại. Nếu nội dung nền mới khác digest, engine sẽ lưu thêm layer mới; layer cũ có thể vẫn cần thiết cho các image cũ còn được giữ lại.

### 6.2. Sắp xếp Dockerfile để tận dụng cache

Các bước ít thay đổi nên được thực hiện trước các bước thường xuyên thay đổi. Ví dụ, copy file khai báo dependency và cài dependency trước khi copy toàn bộ source code. Khi source code thay đổi, builder có thể tái sử dụng kết quả cài dependency nếu đầu vào của bước đó không đổi.

~~~dockerfile
FROM node:22-alpine
WORKDIR /app

# Các file khai báo dependency thường thay đổi ít hơn source
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Source thay đổi thường xuyên được copy sau
COPY src ./src
CMD ["node", "src/server.js"]
~~~

Ví dụ này minh họa thứ tự cache. Tính đúng đắn vẫn cần phụ thuộc ứng dụng và cách build thực tế; nếu dependency thay đổi, bước cài dependency phải chạy lại.

### 6.3. Dùng multi-stage build

Multi-stage build tách môi trường biên dịch khỏi image chạy cuối cùng. Các compiler, SDK, package build và file trung gian có thể chỉ tồn tại ở stage build, không cần đưa vào image runtime.

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/target/app.jar app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Stage build và stage runtime có thể có các layer khác nhau. Image cuối cùng chỉ chứa những gì được copy vào stage cuối, nên thường nhỏ hơn image chứa cả SDK và công cụ build. Build cache của stage đầu vẫn có thể tồn tại riêng dù không nằm trong image phát hành.

### 6.4. Tránh tạo layer không cần thiết

Mỗi lệnh tạo layer có thể làm tăng số đối tượng và metadata. Quan trọng hơn, file tạm được tạo trong một layer rồi xóa ở layer sau vẫn có thể còn trong layer cũ của image. Nếu cần tải và giải nén package, hãy thực hiện cài đặt và dọn cache trong cùng bước build khi phù hợp.

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Ví dụ này dành cho image nền Debian/Ubuntu. Với Alpine hoặc hệ điều hành khác, dùng trình quản lý package tương ứng. Không gộp lệnh một cách máy móc nếu điều đó làm giảm khả năng đọc, kiểm thử hoặc bảo trì Dockerfile.

### 6.5. Phân biệt tối ưu image và tối ưu dữ liệu runtime

Giảm kích thước image không tự giải quyết dung lượng volume, log hoặc writable layer. Hãy tối ưu từng nguồn:

- Image: chọn runtime tối thiểu phù hợp, multi-stage build, loại bỏ công cụ và file tạm không cần thiết.
- Writable layer: tránh ghi dữ liệu bền vững vào container; quản lý file tạm và cache của ứng dụng.
- Volume: đặt retention, backup, quota và quy trình dọn dữ liệu.
- Logs: đặt rotation, giới hạn kích thước và retention; chuyển log đến hệ thống tập trung nếu phù hợp.
- Build cache: đặt chính sách giữ cache theo tần suất build và dung lượng đĩa.

## 7. Dọn dẹp dung lượng có kiểm soát

Trước khi dọn dẹp, hãy xem số liệu tổng thể và xác định nguồn đang tăng:

~~~bash
docker system df
docker system df -v
docker image ls
docker ps --size
docker volume ls
docker buildx du
~~~

Sau khi xác định đối tượng không còn được sử dụng và đáp ứng chính sách lưu giữ, có thể cân nhắc các lệnh prune phù hợp. Các lệnh prune có thể xóa dữ liệu mà nhóm vẫn cần cho rollback hoặc build nhanh; cần hiểu chính xác phạm vi của từng lệnh trước khi chạy.

Ví dụ các lệnh có phạm vi khác nhau:

~~~bash
# Xóa image dangling theo định nghĩa của Docker
docker image prune

# Xóa các image không được container nào tham chiếu
docker image prune -a

# Dọn build cache không còn được giữ theo chính sách mặc định
docker builder prune
~~~

Lệnh docker system prune có phạm vi rộng hơn, có thể dọn container đã dừng, network không dùng, image dangling và build cache; tùy tùy chọn, nó có thể bao gồm thêm image hoặc volume. Không chạy prune hàng loạt chỉ vì thấy một con số lớn. Hãy kiểm tra tham chiếu, chính sách backup, nhu cầu rollback và tác động đến pipeline trước khi xác nhận xóa.

Không xóa thủ công nội dung trong Docker data root hoặc thư mục layer. Engine quản lý metadata và tham chiếu giữa các đối tượng; xóa file trực tiếp có thể làm hỏng image store hoặc khiến engine mất đồng bộ.

## 8. Ví dụ phân tích một host nhiều image

Giả sử một host chạy ba dịch vụ orders, billing và catalog. Cả ba image dùng chung một nền Java runtime nhưng có artifact riêng. Kết quả docker image ls cho thấy tổng kích thước logic của từng image là 380 MB, 360 MB và 400 MB. Nếu cộng trực tiếp, tổng là 1.140 MB.

Khi chạy docker system df -v, engine báo 300 MB layer được chia sẻ và các phần riêng lần lượt là 80 MB, 60 MB và 100 MB. Phần image content được tính theo cách phân loại đó là 540 MB. Nếu host vẫn còn image cũ, build cache, writable layer, volume và log, dung lượng Docker sử dụng thực tế sẽ lớn hơn 540 MB.

Quy trình điều tra:

1. Chạy docker system df để xác định nhóm image, container, volume hoặc cache đang chiếm dung lượng.
2. Chạy docker system df -v để xác định image nào dùng chung layer và phần nào là unique.
3. Chạy docker ps --size để kiểm tra container có writable layer tăng bất thường.
4. Kiểm tra volume và bind mount nếu filesystem host tăng nhưng writable layer nhỏ.
5. Kiểm tra logging driver, log rotation và build cache nếu các nguồn khác chưa giải thích được mức tăng.
6. Đối chiếu với df -h trên filesystem chứa Docker data root và các đường dẫn mount.
7. Chỉ dọn những đối tượng đã xác định là không còn cần thiết, sau khi kiểm tra ảnh hưởng đến rollback, backup và build.

Ví dụ trên giúp tránh kết luận sai rằng tổng dung lượng image là tổng của các dòng SIZE trong docker image ls. Cũng tránh nhầm rằng image content là toàn bộ dung lượng mà Docker Engine đang dùng.

## 9. Những nhầm lẫn thường gặp

**“Cộng SIZE của mọi image sẽ ra dung lượng image trên đĩa.”** Kích thước từng image có thể tính cả layer được chia sẻ. Dùng docker system df -v để xem shared và unique size.

**“Xóa một image sẽ xóa layer mà nó tham chiếu.”** Layer có thể còn được image khác tham chiếu hoặc được engine giữ vì đối tượng liên quan. Engine quản lý việc thu hồi khi không còn tham chiếu phù hợp.

**“Writable layer là toàn bộ dữ liệu container.”** Writable layer không bao gồm dữ liệu volume và bind mount; log cũng có thể được lưu ở nơi khác tùy logging driver.

**“Build cache và image layer là một.”** Build cache lưu kết quả trung gian cho các lần build. Image layer là thành phần được manifest image tham chiếu. Chúng có quan hệ nhưng vòng đời và phép đo khác nhau.

**“Kích thước Docker báo cáo luôn bằng số block filesystem đã cấp.”** Số liệu engine có thể là kích thước logic hoặc phân loại nội dung; filesystem còn có metadata, block allocation, sparse file và cơ chế lưu trữ riêng.

**“Có thể xóa file trong /var/lib/docker để giải phóng đĩa.”** Thư mục này do engine quản lý. Xóa thủ công có thể làm hỏng kho image hoặc metadata; dùng lệnh quản lý Docker được hỗ trợ.

**“Layer dùng chung trên một host sẽ tự được chia sẻ giữa mọi host.”** Chia sẻ local chỉ áp dụng trong kho nội dung của engine tương ứng. Host khác vẫn cần tải hoặc có cơ chế phân phối/lưu trữ riêng.

## 10. Checklist vận hành dung lượng

Khi theo dõi dung lượng container engine, nên duy trì các thực hành sau:

- Định kỳ xem docker system df và theo dõi xu hướng theo thời gian.
- Dùng chế độ verbose để phân biệt shared size và unique size khi so sánh image.
- Theo dõi writable layer để phát hiện ứng dụng ghi dữ liệu ngoài dự kiến.
- Đo riêng volume, bind mount, log và build cache.
- Chuẩn hóa image nền và phiên bản dependency để tăng cơ hội tái sử dụng layer.
- Thiết kế Dockerfile tận dụng cache, dùng multi-stage build và loại bỏ file không cần trong image cuối.
- Quản lý retention cho image cũ để vẫn đáp ứng yêu cầu rollback mà không giữ vô hạn.
- Đặt chính sách backup, retention và quota cho volume cùng log.
- Dùng lệnh prune có chủ đích sau khi xác định đối tượng và kiểm tra tham chiếu.
- Không sửa hoặc xóa trực tiếp dữ liệu nội bộ trong Docker data root.

Chia sẻ layer giúp giảm lượng nội dung phải lưu và truyền khi nhiều image có chung nền tảng. Để quản lý dung lượng chính xác, cần tách kích thước logic của image khỏi shared/unique size, writable layer, volume, log và build cache. Khi kết hợp các phép đo Docker với số liệu filesystem host, người vận hành có thể tìm đúng nguồn tăng dung lượng, tối ưu image và dọn dẹp mà vẫn giữ được dữ liệu cùng các bản phát hành cần thiết.
