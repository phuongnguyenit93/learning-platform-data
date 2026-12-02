# Cơ chế dùng chung layer và cách tính dung lượng lưu trữ

Khi chạy `docker image ls`, bạn có thể thấy ba image, mỗi image báo khoảng 300 MB, rồi kết luận chúng chiếm 900 MB ổ đĩa. Kết luận đó thường **không đúng**: nhiều image và container có thể dùng chung các **image layer** bất biến. Docker chỉ cần lưu trữ một bản phù hợp của nội dung đã được chia sẻ, còn mỗi container có lớp ghi riêng. Vì vậy, cần phân biệt **kích thước logic của image**, **dữ liệu dùng chung**, **dữ liệu riêng** và **dung lượng thực tế trên nơi lưu trữ**.

Bài thuộc chương **Image và layer** của module Docker, trong phạm vi kiến trúc Docker Engine, Dockerfile, BuildKit, container, network, volume và triển khai bằng Compose. Sau bài này, bạn có thể giải thích vì sao việc kéo thêm image không luôn tốn trọn kích thước hiển thị, vì sao sửa một file nhỏ trong container đôi khi làm tăng lớp ghi đáng kể, cách đọc số liệu của `docker system df`, và cách tối ưu build cũng như dọn dữ liệu an toàn khi vận hành.

## 1. Các khái niệm nền tảng

Một **Docker image** là tập hợp nội dung filesystem bất biến theo lớp, kèm cấu hình và metadata để tạo container. **Layer** là một thay đổi filesystem (thêm/sửa/xóa file) được biểu diễn và tham chiếu trong chuỗi layer của image. Một image thường có nhiều lớp kế thừa từ image nền và các bước build, nhưng **không phải mọi chỉ thị Dockerfile đều tạo filesystem layer có dữ liệu**.

Khi tạo container từ image, Docker cung cấp một góc nhìn filesystem thống nhất gồm các lớp image **chỉ đọc** và một **lớp có thể ghi** riêng của container. Những thay đổi lúc chạy không sửa các layer gốc của image.

| Khái niệm | Ý nghĩa | Đặc điểm lưu trữ |
|---|---|---|
| **Image ID** | Định danh image config theo nội dung | Hai tag có thể trỏ cùng image ID |
| **Repository:tag** | Tên tham chiếu như `web:1.2` hoặc `web:latest` | Có thể chuyển sang image ID khác; tag không chứng minh hai image khác dữ liệu |
| **Filesystem layer** | Nội dung thay đổi ở một bước của chuỗi filesystem | Có thể được dùng chung khi tham chiếu đến cùng nội dung/chuỗi lớp |
| **Read-only image layers** | Các lớp tạo nên filesystem gốc của container | Nhiều container có thể dùng chung; không bị sửa bởi một container |
| **Writable container layer** | Phần thay đổi chỉ thuộc container cụ thể | Tăng khi tạo/sửa/xóa dữ liệu theo cách overlay lưu trữ |
| **Named volume / bind mount** | Dữ liệu gắn vào container từ nơi lưu riêng | Không tính đơn giản là writable layer; có vòng đời/quy tắc lưu riêng |
| **Build cache** | Kết quả trung gian và dữ liệu hỗ trợ builder tái sử dụng build | Có thể tiêu thụ đĩa dù không còn image ứng dụng cần chạy |

### 1.1. Tag không phải là một bản sao filesystem

Giả sử:

~~~bash
docker pull alpine:3.21
docker tag alpine:3.21 alpine:for-lab
docker image ls alpine
~~~

`alpine:3.21` và `alpine:for-lab` ở ví dụ này cùng trỏ đến **một image ID**. Việc thêm tag mới không nhân đôi toàn bộ layer. Hai tên image khác nhau không đủ để kết luận có hai bộ dữ liệu trên đĩa.

Ngược lại, hai image ID khác nhau **có thể** dùng chung phần lớn lớp nền. Ví dụ, hai ứng dụng Java cùng dùng một image JRE chuẩn có thể chia sẻ các layer nền trong cùng Docker Engine; chỉ các lớp ứng dụng và những lớp khác biệt mới cần thêm lưu trữ tương ứng.

### 1.2. Layer được định danh như thế nào?

Docker và các định dạng image hiện đại sử dụng **định danh dựa trên nội dung (content-addressable)**. Có một số loại digest liên quan nhưng không được coi là thay thế hoàn toàn cho nhau:

- **Image ID** thường là digest của nội dung **image config**, không phải chuỗi tag.
- **DiffID** là digest của nội dung layer **chưa nén**, xuất hiện trong `RootFS.Layers` ở kết quả `docker image inspect`.
- **Digest của blob trong registry** nhận diện blob được truyền/lưu theo định dạng phân phối (thường là dữ liệu layer đã nén). Cùng filesystem layer có thể có số byte truyền tải khác số byte sau giải nén.
- **ChainID** là định danh kết hợp quan hệ các layer trong chuỗi; lớp thay đổi giống nhau về nội dung nhưng đặt trên cha khác có thể không có cùng định danh chuỗi.
- **Manifest digest** nhận diện manifest image trong registry; với image đa kiến trúc có thể còn có **image index/manifest list** và digest riêng cho từng nền tảng.

Không nên lấy một chuỗi `sha256:...` bất kỳ rồi coi nó là image ID, DiffID và manifest digest cùng một lúc. Khi chẩn đoán, cần ghi rõ **đó là digest của đối tượng nào**.

## 2. Vì sao Docker có thể dùng chung layer?

Một image được ghép từ chuỗi lớp filesystem. Nếu hai image tham chiếu những lớp nền giống nhau, Docker Engine hoặc hệ thống lưu trữ ảnh containerd phía sau có thể **tái sử dụng nội dung đã có**.

~~~mermaid
flowchart TB
    L1["Layer A<br/>Linux base: 55 MiB"] --> L2["Layer B<br/>Runtime chung: 25 MiB"]
    L2 --> LA["Layer C<br/>App A: 12 MiB"]
    L2 --> LB["Layer D<br/>App B: 15 MiB"]
    LA --> IA["Image app-a<br/>92 MiB logic"]
    LB --> IB["Image app-b<br/>95 MiB logic"]
    IA --> CA["Container A<br/>writable: 2 MiB"]
    IB --> CB["Container B<br/>writable: 5 MiB"]
    V["Named volume<br/>dữ liệu riêng"] --- CA
~~~

Giả sử các số trong sơ đồ là **kích thước chưa nén, đã làm tròn** và chúng dùng chung chính xác lớp A + B:

- Image A có kích thước logic: 55 + 25 + 12 = **92 MiB**.
- Image B có kích thước logic: 55 + 25 + 15 = **95 MiB**.
- Cộng hai kích thước image: 92 + 95 = **187 MiB**. Đây là tổng **đếm lặp** 80 MiB lớp chung.
- Tổng nội dung image **không trùng lặp theo giả định**: 55 + 25 + 12 + 15 = **107 MiB**.
- Hai writable layer giả định chiếm thêm 2 + 5 = **7 MiB**.
- Tổng nội dung image + writable layer trong mô hình giản lược: 107 + 7 = **114 MiB**.

Con số **114 MiB không phải số đo đĩa thật**: chưa tính filesystem metadata, lưu trữ của layer/ảnh đã nén, log, volume, cache build, runtime, phân bổ block, các bản sao/cơ chế snapshot và giới hạn của bộ đo. Nếu dữ liệu được nén mạnh hoặc backend lưu dữ liệu theo cách khác, số byte dùng trên filesystem có thể khác đáng kể.

### 2.1. Cùng layer nghĩa là tiết kiệm ở đâu?

Khi tải image B sau image A, Docker có thể đã sở hữu blob tương ứng với lớp A, B. Những blob có thể **không cần tải và lưu lại** như lần đầu. Cần thêm lớp D và các metadata thích hợp. Vì vậy, kết quả pull thường cho thấy một số lớp đã tồn tại hoặc được tái sử dụng.

Khi chạy thêm nhiều container **từ cùng một image**, các container không cần copy tất cả lớp image. Mỗi container nhận lớp ghi riêng. Nếu không có file thay đổi, kích thước lớp ghi có thể rất nhỏ dù `docker image ls` báo image lớn.

### 2.2. Điều kiện để có thể tái sử dụng layer

Không nên suy rằng “cùng image nền về mặt khái niệm” luôn có cùng mọi blob. Việc tái sử dụng phụ thuộc vào **nội dung thực tế và chuỗi layer**:

- Hai Dockerfile dùng cùng image nền **đã pin cùng digest và nền tảng**, với lịch sử lớp tương thích, dễ chia sẻ phần nền.
- Hai lần build có thể tái sử dụng cache khi chỉ thị, input và điều kiện cache tương đương; sửa một file được `COPY` vào trước bước cài dependency có thể khiến các bước sau phải build lại.
- Hai image cùng tên tag nhưng được pull ở thời điểm khác nhau có thể tham chiếu tới digest khác vì tag có thể thay đổi.
- Image `linux/amd64` và `linux/arm64` của cùng tag đa kiến trúc có thể chứa các layer khác nhau.
- Nếu dữ liệu byte khác nhau, chỉ cùng tên file hoặc cùng package version chưa đủ để chứng minh blob trùng nhau.

**Lợi ích dùng chung layer** gồm giảm dung lượng lưu, giảm dữ liệu tải qua mạng và tăng khả năng tái sử dụng cache; mức tiết kiệm chính xác phụ thuộc nội dung, image store, hệ điều hành và driver lưu trữ.

## 3. Union filesystem và cơ chế copy-on-write

Để container nhìn thấy một filesystem hoàn chỉnh, storage driver/snapshotter ghép các layer **chỉ đọc** của image với một lớp **có thể ghi**. Trên Linux, **OverlayFS/overlay2** là cơ chế phổ biến trong nhiều môi trường Docker, nhưng các phiên bản và cấu hình Docker có thể dùng snapshotter hoặc backend khác. Không được coi chi tiết đường dẫn của overlay2 là giao diện chung cho mọi Docker Engine.

~~~mermaid
flowchart TB
    U["Upperdir<br/>writable layer của container C1"] --> M["Merged filesystem<br/>container C1 nhìn thấy"]
    L3["Lower layer 3<br/>ứng dụng"] --> M
    L2["Lower layer 2<br/>runtime"] --> M
    L1["Lower layer 1<br/>base"] --> M
    U2["Upperdir riêng<br/>container C2"] --> M2["Merged filesystem<br/>container C2"]
    L3 --> M2
    L2 --> M2
    L1 --> M2
~~~

Một tiến trình trong container chỉ thấy **một cây thư mục**. Nhưng phía dưới, dữ liệu được tìm trong lớp trên cùng trước rồi đến các lớp thấp hơn.

### 3.1. Đọc file không làm nhân đôi layer

Nếu container A và B cùng đọc `/usr/lib/libexample.so` thuộc lớp image chung, không cần copy file sang lớp ghi của từng container chỉ vì thao tác đọc. Kernel và cơ chế cache trang bộ nhớ có thể hỗ trợ việc chia sẻ dữ liệu đọc, nhưng cách dùng RAM không đồng nhất với con số dung lượng image trên đĩa.

### 3.2. Sửa file chỉ đọc có thể gây copy-up

Giả sử image chứa file `/opt/data.bin` nặng 80 MiB. Container C1 sửa **một byte** trong file đó. Với hành vi copy-on-write thường gặp của OverlayFS, lần ghi đầu có thể cần **copy-up toàn bộ file** từ lower layer sang upper layer để thực hiện thay đổi.

Khi đó:

- Layer image chứa file cũ **vẫn tồn tại**, có thể được các container khác chia sẻ.
- Container C1 có bản thay đổi trong **writable layer riêng**.
- Container C2 chưa sửa file vẫn đọc nội dung gốc từ image.
- Writable layer C1 có thể tăng gần kích thước cả file, thay vì chỉ tăng một byte; kết quả thực tế tùy backend, tính năng filesystem và cách đo.

Đây là lý do **không nên ghi dữ liệu thay đổi liên tục vào những file lớn nằm sẵn trong image**. Với dữ liệu bền vững hoặc có tần suất ghi lớn, volume hoặc dịch vụ lưu trữ riêng thường phù hợp hơn.

### 3.3. Xóa file không nhất thiết giải phóng dung lượng image

Khi container “xóa” file nằm trong một lower layer, overlay có thể tạo **whiteout** để che file khỏi merged view. File ở layer gốc **vẫn tồn tại** để container khác và các image phụ thuộc có thể sử dụng.

Điều tương tự xảy ra trong Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN dd if=/dev/zero of=/big.bin bs=1M count=8
RUN rm /big.bin
~~~

Ở filesystem của image cuối, `/big.bin` không xuất hiện, nhưng nội dung được tạo ở layer trước **không bị xóa khỏi lịch sử layer** chỉ vì một chỉ thị `RUN rm` trong layer sau. Do đó, xóa một file lớn bằng **lệnh `RUN` riêng** thường không làm image gọn theo cách mong đợi.

Nếu file chỉ là dữ liệu tạm của quá trình build, tạo và xóa nó **trong cùng một chỉ thị `RUN`** có thể tránh việc giữ nội dung đó trong layer kết quả:

~~~dockerfile
FROM alpine:3.21
RUN dd if=/dev/zero of=/tmp/big.bin bs=1M count=8 \
    && test -f /tmp/big.bin \
    && rm /tmp/big.bin
~~~

Ví dụ chỉ nhằm giải thích mô hình layer; với build thực tế, hãy tránh tạo dữ liệu thừa ngay từ đầu và sử dụng **multi-stage build** để sao chép duy nhất artifact cần chạy vào stage cuối.

## 4. Đọc con số kích thước: phải biết đang đo cái gì

Docker có nhiều lệnh báo “size”. Chúng không nhất thiết đang đo cùng một đối tượng.

| Lệnh / cột | Đang thể hiện điều gì? | Không được suy ra điều gì? |
|---|---|---|
| `docker image ls`, cột **SIZE** | Kích thước logic/cộng dồn của image, thường theo nội dung filesystem chưa nén | Không phải dung lượng tăng thêm nếu image đã chia sẻ layer |
| `docker image history IMAGE`, cột **SIZE** | Dung lượng gắn với các bước trong lịch sử build | Không phải mỗi dòng tương ứng đúng một layer dữ liệu; có chỉ thị metadata tạo history entry rỗng |
| `docker system df` | Tổng quan image, container, local volume và build cache do Docker báo | Không bao phủ mọi loại dữ liệu hoặc mọi cơ chế chiếm đĩa của host |
| `docker system df -v` | Thông tin mở rộng về image như **SHARED SIZE**, **UNIQUE SIZE**, số container dùng image | Không được cộng tùy tiện mọi cột để suy ra số byte sẽ giải phóng khi xóa |
| `docker container ls -s` hoặc `docker ps -s` | **SIZE** của writable layer và **virtual size** gồm cả nội dung image | Virtual size không phải dung lượng mới tạo ra cho container đó |
| `docker volume ls` | Danh sách volume | Không trực tiếp cho biết dung lượng filesystem đầy đủ của mỗi volume |
| `docker buildx du` | Dung lượng cache của builder Buildx được chọn, nếu Buildx hỗ trợ | Không đồng nhất với tổng tất cả image và volume của Engine |
| `df -h` trên Linux host | Dung lượng và khả năng sử dụng của các filesystem được mount | Không tự tách được số byte thuộc từng image/container/volume |

### 4.1. Kích thước logic/virtual của image

Nếu hai image cùng có một lớp nền 100 MiB và mỗi image thêm 10 MiB riêng, `docker image ls` có thể báo **110 MiB cho từng image**. Cộng là 220 MiB, nhưng **nội dung image khác nhau** chỉ khoảng 120 MiB theo giả định giản lược.

Con số theo `docker image ls` hữu ích để biết **tập filesystem mà một image cần**, so sánh các bản build và theo dõi xu hướng tăng kích thước image. Nó không trả lời đầy đủ câu hỏi “pull image này sẽ tăng bao nhiêu byte trên host hiện tại”.

### 4.2. Shared size, unique size và reclaimable

`docker system df -v` giúp xem thêm thông tin chia sẻ layer. Có thể hiểu về mặt khái niệm:

- **SHARED SIZE:** phần kích thước image có thể dùng chung với các image khác theo cách Docker báo.
- **UNIQUE SIZE:** phần kích thước riêng được tính cho image đó, không chia sẻ với các image khác trong phép đo.
- **RECLAIMABLE:** lượng mà Docker xem là **có khả năng thu hồi** theo điều kiện sử dụng và tài nguyên tại thời điểm đo.

Có hai lưu ý quan trọng. Thứ nhất, **shared size hiển thị trên nhiều image có thể bị đếm lặp nếu tự cộng các hàng**. Thứ hai, image không gắn với container đang chạy chưa chắc đồng nghĩa xóa tag của nó sẽ giải phóng toàn bộ `SIZE`: các layer có thể vẫn được image khác, container đã dừng hoặc cache dùng.

Vì vậy, **reclaimable là chỉ báo phục vụ quyết định dọn dẹp, không phải cam kết số byte hệ điều hành sẽ trả lại chính xác**.

### 4.3. Writable size và virtual size của container

Khi chạy:

~~~bash
docker container ls -s
~~~

Docker thường hiển thị cột `SIZE` với dạng:

~~~text
4.2MB (virtual 106MB)
~~~

Số trong ngoặc là hình thức minh họa, không phải output bắt buộc. Ở đây:

- `4.2MB`: ước tính dung lượng **writable layer** của container.
- `106MB virtual`: writable layer cộng với kích thước image mà container dùng.
- Nếu có 10 container cùng sử dụng image 100 MB, không được cộng 10 lần 100 MB vào **dung lượng vật lý mới chiếm** trên host.

**Không nên dùng writable size để ước tính tất cả dữ liệu của container**. Dữ liệu trong named volume, bind mount, log do driver quản lý, một số file metadata và mức phân bổ thực tế của filesystem có thể nằm ngoài phép đo hoặc được thống kê theo cách khác.

### 4.4. Dung lượng tải từ registry khác dung lượng sau khi giải nén

Registry thường phân phối các **blob layer có thể được nén**. Đường truyền mạng và dung lượng lưu giữ blob nén không đồng nhất với lượng dữ liệu filesystem được giải nén hoặc snapshot ra để chạy. Ví dụ, một file chứa toàn số 0 nặng 100 MiB có thể nén rất tốt, còn một file đã nén sẵn có thể hầu như không giảm.

Vì vậy, ba giá trị sau có thể khác nhau rõ rệt cho cùng image:

1. **Compressed size** trên registry hoặc lượng dữ liệu truyền tải.
2. **Uncompressed / virtual image size** trong cách hiển thị của Docker.
3. **Actual allocated space** trong image store/snapshotter/filesystem của Engine.

Sự khác biệt còn phụ thuộc image store, filesystem, deduplication, metadata, filesystem block allocation và việc giữ cache để tăng tốc build.

## 5. Bài toán tính dung lượng theo layer dùng chung

Để lập ngân sách lưu trữ, có thể dùng mô hình **tập hợp các lớp khác nhau**. Cho \(I_1,\ldots,I_n\) là các image. Mỗi image tham chiếu một tập layer; gọi \(L\) là **hợp** các layer thực sự cần lưu và \(s(l)\) là kích thước của layer \(l\) theo **cùng một cách đo**.

Khi bỏ qua overhead, nén và sự khác biệt triển khai:

\[
S_{\text{images, unique}} \approx \sum_{l\in L} s(l)
\]

Nếu có các container \(C_1,\ldots,C_m\) với writable layer tương ứng \(w_j\), thì:

\[
S_{\text{images+containers}} \approx \sum_{l\in L}s(l) + \sum_{j=1}^{m}w_j
\]

Muốn ước tính tổng lưu trữ Docker trên host, phải cộng thêm dữ liệu **volume**, **logs**, **build cache**, metadata và các phần khác, đồng thời tránh đếm lặp dữ liệu được chia sẻ giữa các tập tài nguyên:

\[
S_{\text{Docker, estimate}} \approx
S_{\text{layers stored}}+
S_{\text{writable}}+
S_{\text{volumes}}+
S_{\text{logs}}+
S_{\text{build cache not already counted}}+
S_{\text{overhead}}
\]

Công thức này là **mô hình tư duy**, không phải công thức đủ chính xác cho mọi Docker storage backend. Một số cache/snapshot có thể tham chiếu cùng nội dung; nén hoặc cơ chế copy-on-write có thể khiến tổng byte vật lý khác phép cộng.

### 5.1. Một ví dụ gồm ba image và bốn container

Giả định các lớp của ba image có cấu trúc:

| Thành phần | Kích thước giả định | Ai sử dụng? |
|---|---:|---|
| Layer nền chung A | 60 MiB | Cả ba image |
| Layer runtime chung B | 40 MiB | Image Web và Worker |
| Layer Web | 10 MiB | Image Web |
| Layer Worker | 25 MiB | Image Worker |
| Layer Tool | 5 MiB | Image Tool |

Kích thước logic:

- Web = 60 + 40 + 10 = **110 MiB**.
- Worker = 60 + 40 + 25 = **125 MiB**.
- Tool = 60 + 5 = **65 MiB**.
- Cộng `docker image ls` theo ba hàng = **300 MiB**.

Nhưng hợp các layer khác nhau chỉ có **60 + 40 + 10 + 25 + 5 = 140 MiB** theo giả định. Nếu chạy hai container Web, một Worker và một Tool, mỗi container có writable layer 3, 4, 8 và 1 MiB tương ứng, phần writable thêm **16 MiB**. Tổng image + writable layer theo mô hình khoảng **156 MiB**, trước khi tính những phần khác.

Nếu dừng và xóa **một** container Web, chỉ phần writable tương ứng của container đó có khả năng được thu hồi; các layer image Web vẫn cần cho container Web còn lại. Nếu xóa tag image Tool, lớp nền 60 MiB vẫn được Web/Worker sử dụng; không thể cộng 65 MiB vào số byte chắc chắn sẽ giải phóng.

### 5.2. Bài toán “pull thêm một image” và “xóa một image”

Phải hỏi **đã có những lớp nào trên máy?** và **sau thao tác còn đối tượng nào tham chiếu chúng?**

- Pull image mới: chi phí tăng thêm gần với **những blob/layer chưa có**, cộng dữ liệu metadata/snapshot cần thiết; không bằng kích thước logic của toàn image.
- Xóa một image/tag: chi phí có thể giảm rất ít nếu image vẫn có tag khác, hoặc các layer vẫn được image/container/cache khác tham chiếu.
- Xóa một container: thường xóa writable layer của container; dữ liệu named volume **không tự bị xóa** nếu không có thao tác xóa volume phù hợp.
- Xóa build cache: có thể giải phóng các kết quả build cũ, nhưng lần build tiếp theo có thể phải tính toán/tải lại.

Đừng xây chính sách dọn đĩa dựa trên phép cộng các cột `SIZE` đơn giản mà bỏ qua quan hệ tham chiếu.

## 6. Thực hành A — Hai image dùng chung lớp nền

Mục tiêu: tạo hai image cùng dùng một base image tự xây, nhìn thấy phần chung qua `RootFS.Layers` và `docker system df -v`, rồi tạo container để kiểm tra writable layer. Những lệnh ví dụ được viết cho shell Linux/macOS/WSL; dòng `docker ...` cơ bản cũng dùng được trong PowerShell. Bạn chỉ cần tạo các file Dockerfile được chỉ định bằng editor.

**Điều kiện:** Docker Engine đang chạy ở chế độ Linux containers; các tên `layer-lab-...` chưa bị dự án khác sử dụng. Nếu đã có tài nguyên cùng tên, đổi tên lab trước khi chạy để tránh tác động dữ liệu cũ.

### 6.1. Tạo Dockerfile của image nền

Trong một thư mục mới tên `layer-lab`, tạo `Dockerfile.base`:

~~~dockerfile
FROM alpine:3.21
RUN mkdir -p /opt/lab \
    && dd if=/dev/zero of=/opt/lab/shared.bin bs=1M count=4
~~~

Dòng `dd` tạo file 4 MiB nằm trong lớp nền để có nội dung chung dễ quan sát. Vì file toàn số 0 có thể nén tốt, **kích thước lưu trữ thực tế không nhất thiết tăng 4 MiB**.

Build base:

~~~bash
docker build -f Dockerfile.base -t layer-lab-base:1 .
docker image inspect layer-lab-base:1 --format 'id={{.Id}}'
docker image history layer-lab-base:1
~~~

### 6.2. Tạo hai Dockerfile sử dụng cùng base

Tạo `Dockerfile.a`:

~~~dockerfile
FROM layer-lab-base:1
RUN printf 'alpha\n' > /opt/lab/variant.txt
CMD ["sh", "-c", "cat /opt/lab/variant.txt; exec sleep 3600"]
~~~

Tạo `Dockerfile.b`:

~~~dockerfile
FROM layer-lab-base:1
RUN printf 'beta\n' > /opt/lab/variant.txt
CMD ["sh", "-c", "cat /opt/lab/variant.txt; exec sleep 3600"]
~~~

Build hai image:

~~~bash
docker build -f Dockerfile.a -t layer-lab-a:1 .
docker build -f Dockerfile.b -t layer-lab-b:1 .
docker image ls layer-lab-base
docker image ls layer-lab-a
docker image ls layer-lab-b
~~~

Kích thước logic hiển thị của image A và B có thể đều chứa phần lớn kích thước base. Cộng hai kích thước image sẽ **đếm phần base ít nhất hai lần**.

### 6.3. So sánh layer và phần dùng chung

~~~bash
docker image inspect layer-lab-base:1 --format '{{json .RootFS.Layers}}'
docker image inspect layer-lab-a:1 --format '{{json .RootFS.Layers}}'
docker image inspect layer-lab-b:1 --format '{{json .RootFS.Layers}}'
docker system df -v
~~~

Bạn cần quan sát:

1. Chuỗi DiffID (`RootFS.Layers`) của hai image A và B có **tiền tố chung** tương ứng với các lớp của base.
2. Image A và B có layer khác nhau cho chỉ thị `RUN printf ...` vì dữ liệu `variant.txt` khác.
3. Dòng `CMD` có thể thay đổi metadata image mà không thêm một filesystem layer có dữ liệu.
4. Trong `docker system df -v`, Docker có thể báo phần **shared** và **unique** của image; không cộng thẳng `SHARED SIZE` của hai dòng để tính dung lượng vật lý.

Nếu Docker hiện dùng containerd image store hoặc snapshotter khác, các con số/cột có thể không khớp tuyệt đối với tổng kích thước của các DiffID; hãy đối chiếu theo **quan hệ layer chung và khác nhau**, thay vì đòi khớp số byte từng mục.

### 6.4. Tạo hai container từ hai image

~~~bash
docker run -d --name layer-lab-a-run layer-lab-a:1
docker run -d --name layer-lab-b-run layer-lab-b:1
docker logs layer-lab-a-run
docker logs layer-lab-b-run
docker container ls -s --filter name=layer-lab-
~~~

Kết quả log mong đợi lần lượt là `alpha` và `beta`. Cả hai container dùng chung lớp nền nhưng có container ID và writable layer **riêng**.

Ghi file mới chỉ trong container A:

~~~bash
docker exec layer-lab-a-run sh -c 'echo changed-by-a > /tmp/new-file.txt'
docker exec layer-lab-a-run cat /tmp/new-file.txt
docker exec layer-lab-b-run sh -c 'test -f /tmp/new-file.txt && cat /tmp/new-file.txt || echo not-found'
docker container ls -s --filter name=layer-lab-
~~~

Kết quả container B dự kiến là `not-found`. Lý do: file được tạo trong writable layer của A; image layer chung không bị thay đổi.

### 6.5. Kiểm tra copy-on-write khi sửa file nền

Trong container A, sửa file `shared.bin` vốn nằm ở lower layer:

~~~bash
docker exec layer-lab-a-run sh -c 'printf x >> /opt/lab/shared.bin'
docker container ls -s --filter name=layer-lab-
~~~

Với OverlayFS thông dụng, thao tác này **có thể tạo bản copy-up** của file 4 MiB vào writable layer của container A. Do đó, kích thước writable layer A có thể tăng đáng kể so với đúng một byte `x` được nối vào. Kết quả phụ thuộc backend, cách đếm byte, thời điểm thống kê và filesystem host; hãy xem đây là một phép **quan sát định tính**, không áp đặt số đo cố định.

Kiểm tra từ container B:

~~~bash
docker exec layer-lab-a-run wc -c /opt/lab/shared.bin
docker exec layer-lab-b-run wc -c /opt/lab/shared.bin
~~~

A dự kiến thấy **4.194.305 byte**, còn B **4.194.304 byte**. Mỗi container thấy trạng thái riêng; lower layer gốc không bị sửa bởi A.

### 6.6. Dọn đúng tài nguyên do lab tạo

~~~bash
docker rm -f layer-lab-a-run layer-lab-b-run
docker image rm layer-lab-a:1 layer-lab-b:1 layer-lab-base:1
docker system df
~~~

Đây là thao tác dọn **các đối tượng lab**. Nếu image khác vẫn tham chiếu những layer nền hoặc build cache còn giữ nội dung, số byte được trả lại cho filesystem có thể nhỏ hơn tổng `SIZE` đã thấy. Không dùng `docker system prune -a --volumes` để thử “dọn sạch” vì có thể xóa dữ liệu các dự án không liên quan.

## 7. Thực hành B — Named volume độc lập với writable layer

Tạo một volume và ghi dữ liệu từ một container tồn tại ngắn:

~~~bash
docker volume create layer-lab-data
docker run --rm -v layer-lab-data:/data alpine:3.21 sh -c 'echo persisted > /data/demo.txt'
~~~

Tạo một container **mới** rồi đọc lại:

~~~bash
docker run --rm -v layer-lab-data:/data alpine:3.21 cat /data/demo.txt
~~~

Kết quả dự kiến:

~~~text
persisted
~~~

Ở đây:

- Hai container đều đã bị xóa sau khi chạy vì dùng `--rm`.
- Named volume `layer-lab-data` được quản lý độc lập và giữ file.
- Dữ liệu của volume **không phải một layer mới trong image Alpine**.
- Phép đo writable size của container không đại diện cho toàn bộ byte của volume.

Muốn xem nơi Docker Engine quản lý volume:

~~~bash
docker volume inspect layer-lab-data
docker volume ls
~~~

Trường `Mountpoint` trong `docker volume inspect` là vị trí do **Engine host** quản lý, có thể nằm bên trong VM/WSL nếu dùng Docker Desktop; không nên tự thay đổi dữ liệu trong thư mục nội bộ bằng cách bypass Docker.

Khi chắc chắn không cần dữ liệu thực hành:

~~~bash
docker volume rm layer-lab-data
~~~

Dữ liệu production nên có backup, chính sách khôi phục và quyền truy cập riêng; volume giúp dữ liệu tồn tại qua việc thay container, **không phải bản sao dự phòng**.

## 8. Build cache cũng chiếm đĩa và không phải một image đang chạy

BuildKit có thể giữ cache để tái sử dụng các bước build, giảm thời gian và lượng dữ liệu cần xử lý khi build lại. Cache có thể gồm layer trung gian, dữ liệu snapshot hoặc cache mount. Nó hữu ích ngay cả khi image cuối không chứa tất cả dữ liệu trung gian.

Kiểm tra thông tin cache của Docker/Buildx:

~~~bash
docker system df
docker system df -v
docker buildx du
~~~

`docker buildx du` có thể cần một phiên bản Buildx hỗ trợ và chỉ phản ánh **builder đang được chọn**. Nếu máy có nhiều builder, cache của từng builder có thể khác nhau. Build cache không nhất thiết xuất hiện giống nhau trong image list, và số liệu cache có thể chia sẻ snapshot/blob với thành phần khác.

### 8.1. Vì sao thay đổi thứ tự Dockerfile ảnh hưởng cache?

Giả sử ứng dụng Python có thư viện được định nghĩa trong `requirements.txt`.

Dockerfile chưa tối ưu:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
CMD ["python", "app.py"]
~~~

Nếu chỉ sửa `app.py`, bước `COPY . .` thay đổi, có thể khiến bước cài thư viện phía sau mất khả năng reuse cache.

Dockerfile dễ tái sử dụng cache hơn:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
CMD ["python", "app.py"]
~~~

Giờ việc đổi `app.py` không bắt buộc làm thay input của lớp cài dependency, nên BuildKit **có thể** dùng cache của bước cài thư viện nếu điều kiện khác tương thích.

Một file `.dockerignore` cần loại bỏ những thứ không thuộc build context, ví dụ:

~~~text
.git
.venv
__pycache__/
*.pyc
.env
.env.*
node_modules/
logs/
~~~

`.dockerignore` giúp giảm dữ liệu context, tránh đưa file dư thừa hoặc nhạy cảm vào build và giảm nguy cơ làm invalid cache vì file không liên quan. Tuy nhiên, **không coi `.dockerignore` là cơ chế bảo vệ bí mật duy nhất**; quản lý secrets bằng cơ chế phù hợp, chẳng hạn BuildKit secret mounts.

### 8.2. Đừng để file nhạy cảm hoặc file lớn trong layer cũ

Nếu một bước Dockerfile `COPY` file chứa mật khẩu rồi bước sau `RUN rm`, nội dung nhạy cảm có thể **vẫn còn trong layer lịch sử** dù không xuất hiện trong filesystem cuối. Điều tương tự xảy ra với file tạm lớn và package cache khi xóa ở layer sau.

Để giảm rủi ro và kích thước:

1. Dùng **multi-stage build** cho ứng dụng có bước biên dịch: stage build chứa compiler, dependency và file tạm; stage cuối chỉ chứa artifact cần chạy.
2. Gộp thao tác **tạo rồi dọn file tạm** trong cùng bước thích hợp.
3. Không copy cả repository rồi mới xóa secret/file dư; lọc từ trước bằng `.dockerignore` và chọn `COPY` chính xác.
4. Dùng secret mount/SSH mount phù hợp của BuildKit để cấp dữ liệu tạm thời trong quá trình build mà không đưa nó vào layer image.
5. Pin image nền và dependency có chủ đích, kiểm tra SBOM/lỗ hổng và tái build khi có bản vá.

Layer sharing giúp tiết kiệm lưu trữ, nhưng còn liên quan đến **bảo mật chuỗi cung ứng**: image cuối có thể còn giữ nội dung của một layer cũ, kể cả khi người dùng không nhìn thấy file đó ở merged filesystem.

## 9. Khi nào xóa image, container, volume hoặc build cache?

Các lệnh có tên gần nhau nhưng phạm vi rất khác nhau:

| Thao tác | Đối tượng bị ảnh hưởng | Điều cần cân nhắc |
|---|---|---|
| `docker rm <container>` | Container đã dừng, cùng writable layer của nó | Không xóa image; named volume thường vẫn còn |
| `docker image rm <image>` | Tag/image và những layer không còn tham chiếu khi có thể dọn | Nếu còn image/container/cache tham chiếu layer, không giải phóng toàn bộ size |
| `docker builder prune` | Cache builder thuộc phạm vi lệnh | Có thể làm build lần sau chậm hơn |
| `docker buildx prune` | Buildx cache của builder được chọn | Có các tùy chọn lọc/giới hạn cần hiểu trước khi chạy |
| `docker image prune` | Image không dùng theo điều kiện prune | Phạm vi có thể rộng hơn một image do bạn chọn |
| `docker container prune` | Container đã dừng | Có thể xóa writable layer chứa dữ liệu chưa xuất ra |
| `docker volume prune` | Volume được Docker xem là không dùng theo điều kiện lệnh | **Có nguy cơ xóa dữ liệu bền vững** nếu dùng sai |
| `docker system prune` | Nhóm tài nguyên không được sử dụng theo các tiêu chí của Docker | Cần đọc trước phạm vi và tác động của từng tùy chọn |

Trong bài thực hành, ưu tiên **xóa theo tên những tài nguyên vừa tạo** sau khi đã kiểm tra. Không nên chạy `prune` trên máy chung để “xem liệu có giảm đĩa không”.

**Tại sao đã prune mà file đĩa ảo Docker Desktop chưa nhỏ lại?** Docker Desktop/WSL 2/VM có thể dùng đĩa ảo dạng mở rộng động. Xóa dữ liệu **bên trong** filesystem VM có thể giải phóng dung lượng logic cho Engine, nhưng file VHDX/đĩa ảo phía host không thu nhỏ ngay theo cùng tỷ lệ. Cần xem quy trình thu hồi đĩa được hỗ trợ bởi phiên bản Docker Desktop/WSL đang dùng, và bảo đảm có backup cần thiết trước khi thao tác với hệ thống lưu trữ.

## 10. Xử lý các hiểu lầm phổ biến

| Hiện tượng / nhận định | Giải thích đúng | Cách kiểm tra |
|---|---|---|
| “Hai image 500 MB và 600 MB chắc chiếm 1,1 GB” | Có thể dùng chung nhiều layer nền; tổng logic đếm lặp | `docker system df -v`, so sánh `RootFS.Layers` |
| “Thêm tag là nhân đôi image” | Tag mới có thể trỏ cùng image ID | `docker image ls`, `docker image inspect` |
| “Chạy thêm 10 container là copy lại image 10 lần” | Read-only layer dùng chung; mỗi container có writable layer riêng | `docker container ls -s` |
| “Sửa 1 byte thì writable layer tăng đúng 1 byte” | Overlay copy-up có thể tạo bản sao của cả file từ lower layer | So sánh writable size và trạng thái file trong lab |
| “Xóa file lớn ở Dockerfile layer cuối đã thu nhỏ image” | File có thể vẫn còn trong layer trước; layer mới tạo whiteout | `docker image history`, rebuild sau khi sửa Dockerfile |
| “`docker logs` nằm trong writable layer nên `docker ps -s` đủ tính toàn bộ đĩa” | Docker logging driver thường lưu/đếm riêng, không đơn giản nằm trong writable layer | `docker inspect` log config, quan sát đĩa host |
| “Volume được tính vào image size” | Volume có vòng đời và phép đo riêng | `docker volume inspect`, `docker system df -v` |
| “Build xong rồi xóa tag là lấy lại hết đĩa” | Cache và image khác có thể còn tham chiếu nội dung | `docker system df -v`, `docker buildx du` |
| “File đĩa ảo Windows còn lớn tức Docker không xóa gì” | VM disk file có thể chưa compact dù dữ liệu trong VM đã được dọn | So sánh số liệu Docker, filesystem VM và host |
| “Image trên registry nén 70 MB thì Docker host chỉ cần 70 MB” | Blob nén, dữ liệu giải nén và snapshot runtime là những phép đo khác nhau | Kiểm tra image size, storage backend và đĩa thực tế |
| “Hai image có cùng tên tag thì có cùng layer” | Tag có thể cập nhật theo thời gian/nền tảng | Ghi digest/ID cụ thể, so sánh các layer |
| “`docker system df` trả RECLAIMABLE bằng số byte chắc chắn giải phóng” | Thực tế phụ thuộc tham chiếu chung, cache, metadata và cơ chế lưu | Dọn theo phạm vi có kiểm soát rồi đo lại |

Một cách chẩn đoán theo thứ tự:

1. Xác định **Docker Engine/context** đang dùng để tránh nhìn nhầm máy.
2. Xem **image ID và danh sách layer** của các image liên quan.
3. Đọc **`docker system df -v`** để xác định phần shared/unique và build cache.
4. Đọc **`docker container ls -s`** để quan sát writable layer, rồi kiểm tra log/volume riêng.
5. Xác định **dữ liệu nào có thể xóa** sau khi kiểm tra tham chiếu và backup.
6. Dọn **đúng đối tượng**, đo lại từ Docker và filesystem host/VM để hiểu phần đã thu hồi.

## 11. Thực hành tổng hợp và câu hỏi tự đánh giá

**Tình huống:** hệ thống có ba service Compose: `api` và `worker` cùng kế thừa một runtime image, còn `db` dùng image cơ sở dữ liệu. Đội vận hành thấy tổng `SIZE` của các image lớn hơn dung lượng lưu trữ image ước tính theo `docker system df`. Đồng thời writable layer của `api` tăng sau mỗi lần cập nhật file cache.

Yêu cầu học viên giải quyết:

| Minh chứng | Giải thích cần đạt |
|---|---|
| Danh sách image ID, tag và `RootFS.Layers` của `api`/`worker` | Hai image có dùng chung những layer nào? Vì sao tag không đủ xác định nội dung? |
| `docker image ls` và `docker system df -v` | Tổng size ảo khác shared/unique storage như thế nào? |
| Sơ đồ image và container layer | Read-only layer nào được chia sẻ; writable layer nào thuộc từng container? |
| Kết quả lab sửa file trong lower layer | Copy-up làm writable layer tăng ra sao dù chỉ sửa ít byte? |
| Danh sách volume/log/cache của dự án | Những phần nào không được tính vào image size hay writable size? |
| Dockerfile điều chỉnh thứ tự `COPY` và bước cài dependency | Vì sao BuildKit có thể tái sử dụng cache và giảm build time? |
| Quy trình dọn dữ liệu đã kiểm tra | Dọn đối tượng nào, loại dữ liệu nào phải sao lưu, và đo lại ở đâu? |
| Chính sách lưu trữ và bảo mật image | Làm sao tránh dữ liệu nhạy cảm trong layer cũ, quản lý version/digest và quét lỗ hổng? |

**Câu hỏi tự kiểm tra:**

- **Hai image 92 MiB và 95 MiB chia sẻ 80 MiB thì nội dung image không trùng lặp ước tính bao nhiêu?** Khoảng **107 MiB**, chưa tính overhead và cách backend lưu trữ.
- **Vì sao `docker ps -s` có thể báo virtual size lớn dù writable size nhỏ?** Virtual size cộng cả kích thước logic của image đã dùng chung; writable size chỉ phần container ghi riêng.
- **Vì sao xóa một file lớn trong container không xóa layer image chứa file ấy?** Các layer image là bất biến; overlay thường dùng whiteout hoặc dữ liệu ghi đè ở lớp trên.
- **Khi nào ghi một byte có thể làm tăng nhiều megabyte?** Khi backend cần copy-up một file lớn từ lower layer vào writable layer.
- **Xóa image tag có luôn lấy lại dung lượng bằng cột SIZE không?** Không, vì layer có thể còn tham chiếu từ image/container/cache khác.
- **Muốn dữ liệu sống qua tái tạo container thì dùng cơ chế nào?** Volume hoặc dịch vụ lưu trữ ngoài container cùng với backup/khôi phục thích hợp.
- **Vì sao cần xem cả build cache khi đĩa đầy?** Cache có thể giữ kết quả build và snapshot dù image ứng dụng cuối không sử dụng chúng.
- **Tại sao `RUN rm secret.txt` ở layer sau không đủ bảo vệ secret?** Layer trước có thể còn chứa nội dung; phải ngăn secret vào image ngay từ đầu và dùng cơ chế secret build phù hợp.

Hiểu cơ chế dùng chung layer giúp bạn tránh cộng trùng kích thước image, ước tính tài nguyên chính xác hơn và xử lý sự cố đầy ổ đĩa có căn cứ. Quan trọng hơn, bạn biết **dữ liệu nào bất biến và dùng chung, dữ liệu nào thuộc riêng container, dữ liệu nào nằm ở volume/log/cache và thao tác nào có thể giải phóng nó**. Đó là nền tảng để tối ưu Dockerfile, sử dụng BuildKit, kiểm soát tài nguyên và bảo vệ image khi triển khai nhiều dịch vụ bằng Docker Compose.
