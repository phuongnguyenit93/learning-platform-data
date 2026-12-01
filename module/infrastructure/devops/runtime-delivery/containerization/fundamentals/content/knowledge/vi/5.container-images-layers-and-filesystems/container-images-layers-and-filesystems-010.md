# Phân biệt kích thước image truyền qua registry với dung lượng trên đĩa

## 1. Mục tiêu và phạm vi

Khi build và triển khai container, một image thường được nhắc đến bằng một con số kích thước. Tuy nhiên, con số hiển thị trên registry, lượng dữ liệu phải truyền qua mạng và dung lượng mà image chiếm trên máy chạy có thể khác nhau đáng kể. Nếu không phân biệt các cách đo này, nhóm vận hành dễ ước lượng sai thời gian pull, dung lượng đĩa cần cấp hoặc chi phí lưu trữ.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, tập trung vào cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; người học cũng thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Vì vậy, việc hiểu kích thước image cần nối được ba giai đoạn: image được đóng gói và nén để phân phối, các layer được lưu và giải nén trên host, rồi container tạo thêm dữ liệu trong writable layer hoặc volume.

Bài học này phân biệt các đại lượng sau:

- **Kích thước blob truyền qua registry:** số byte của nội dung layer được phân phối, thường là dữ liệu đã nén.
- **Kích thước nội dung filesystem sau giải nén:** tổng kích thước logic của các tệp trong các layer.
- **Dung lượng lưu trữ trên host:** phần dung lượng thực tế mà content store, snapshotter, writable layer, volume, log và cache chiếm trên thiết bị.
- **Dung lượng tải thực tế:** số byte phải tải trong một lần pull, phụ thuộc vào layer đã có, manifest nền tảng được chọn và cơ chế phân phối.

Các số liệu này có liên quan nhưng không thể thay thế cho nhau.

## 2. Image gồm manifest, config và các layer

OCI image được mô tả bằng các đối tượng có liên kết qua descriptor và digest. Với một image manifest, những thành phần quan trọng gồm:

- **Manifest:** chứa descriptor trỏ đến image config và các layer.
- **Image config:** mô tả cấu hình mặc định của image, lịch sử build và danh sách DiffID của các layer filesystem ở dạng không nén.
- **Layer blob:** dữ liệu filesystem được đóng gói, thường là tar archive và có thể được nén bằng gzip hoặc zstd.
- **Image index:** có thể trỏ đến nhiều manifest cho các nền tảng khác nhau, chẳng hạn Linux AMD64 và Linux ARM64.

Một descriptor của layer có trường size và digest xác định blob được phân phối. Với layer nén, size và digest của descriptor tương ứng với blob nén được lưu trong registry. Trong image config, rootfs.diff_ids ghi digest của nội dung layer không nén theo định dạng tar stream. Vì thế, digest của blob phân phối và DiffID trong config không nhất thiết giống nhau.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    I["OCI image index (nếu đa nền tảng)"] --> M["Image manifest cho nền tảng"]
    M --> C["Image config"]
    M --> L1["Layer blob 1: tar + compression"]
    M --> L2["Layer blob 2: tar + compression"]
    M --> L3["Layer blob 3: tar + compression"]
    C --> D["rootfs.diff_ids: digest layer không nén"]
~~~

Các layer thường được xếp chồng theo thứ tự để tạo filesystem cuối cùng. Một layer có thể thêm, sửa hoặc xóa đường dẫn so với lớp trước. Image là cấu trúc logic của các lớp và metadata, không phải một bản sao đầy đủ của máy chủ.

## 3. Kích thước truyền qua registry là gì?

### 3.1. Blob nén và số byte truyền

Registry phân phối các blob được tham chiếu trong manifest. Với layer nén, kích thước blob là kích thước dữ liệu đã nén. Đây thường là đại lượng gần với lượng dữ liệu cần tải cho layer khi máy đích chưa có blob tương ứng.

Ví dụ, một layer có filesystem logic 100 MB có thể được nén thành blob 35 MB. Nếu máy đích chưa có layer đó, registry gửi khoảng 35 MB dữ liệu blob (chưa tính giao thức, header, TLS, retry và các thành phần phụ trợ khác). Sau khi giải nén, layer có thể tạo ra 100 MB nội dung filesystem.

Tỷ lệ nén phụ thuộc vào dữ liệu:

- Tệp văn bản, JSON, log mẫu và thư viện có nhiều cấu trúc lặp thường nén tốt.
- Tệp đã nén như JPEG, MP4, ZIP hoặc một số artifact nhị phân có thể giảm ít khi nén thêm.
- Một image có nhiều tệp trùng lặp hoặc tương tự có thể được hưởng lợi từ layer dùng chung và cache.
- Thuật toán và mức nén được chọn khi build ảnh hưởng đến kích thước blob, thời gian CPU để nén/giải nén và khả năng tương thích runtime.

### 3.2. Không phải lần pull nào cũng tải toàn bộ image

Một lần pull chỉ cần tải những blob chưa có trong content store của host hoặc chưa được cung cấp bởi snapshotter phù hợp. Nếu nhiều image dùng chung một layer có cùng digest, layer đó có thể được tái sử dụng. Khi cập nhật một image, máy thường chỉ cần tải các layer mới hoặc khác so với nội dung đã lưu.

Lượng dữ liệu tải thực tế vì vậy phụ thuộc vào:

- Manifest được chọn theo kiến trúc và hệ điều hành của máy đích.
- Những layer có trong content store cục bộ.
- Digest của blob và khả năng tái sử dụng nội dung giữa các image.
- Cơ chế lazy-pull hoặc tải theo nhu cầu nếu snapshotter/runtime hỗ trợ.
- Số lần retry, cách chia luồng tải và overhead giao thức.

Không nên lấy tổng kích thước logic của image làm dự báo trực tiếp cho lưu lượng mạng của mỗi lần pull.

### 3.3. Image đa nền tảng

Một tag có thể trỏ đến image index chứa manifest cho nhiều nền tảng. Khi pull, client thường chọn manifest phù hợp với hệ điều hành và kiến trúc máy đích. Vì thế, lượng blob tải cho Linux AMD64 có thể khác Linux ARM64.

Khi so sánh kích thước image, cần xác định đang so sánh một manifest cụ thể hay toàn bộ image index. Công cụ hoặc giao diện registry có thể trình bày kích thước theo cách khác nhau: một nền tảng, tổng các nền tảng hoặc từng manifest. Hãy đọc chi tiết manifest thay vì giả định một con số luôn đại diện cho mọi kiến trúc.

## 4. Kích thước nội dung sau giải nén

Khi layer blob được tải về, image service hoặc snapshotter cần chuẩn bị filesystem để container sử dụng. Trong cách triển khai phổ biến, dữ liệu layer được giải nén thành các tệp và thư mục, sau đó các lớp được ghép theo thứ tự.

Kích thước filesystem logic sau giải nén thường lớn hơn blob nén. Sự khác biệt này có thể lớn với các lớp chứa văn bản, package hoặc thư viện có khả năng nén cao. Ngược lại, với dữ liệu đã nén, hai đại lượng có thể gần nhau.

Kích thước logic của layer cũng không đồng nhất với số block thực sự được cấp phát trên thiết bị. Ví dụ:

- Filesystem có thể dùng block size và metadata riêng.
- Tệp sparse có kích thước logic lớn nhưng chỉ chiếm một phần block vật lý.
- Filesystem compression, deduplication hoặc reflink có thể làm thay đổi dung lượng thực tế.
- Snapshotter có thể dùng copy-on-write hoặc cơ chế lưu trữ riêng thay vì sao chép toàn bộ dữ liệu.

Do đó, cần phân biệt **uncompressed layer size**, **filesystem apparent size** và **allocated disk blocks** khi đọc số liệu.

## 5. Dung lượng image trên host

### 5.1. Content store và snapshotter

Host có thể lưu các blob nén trong content store và đồng thời có bản filesystem đã giải nén để snapshotter tạo root filesystem cho container. Cách lưu chính xác phụ thuộc container runtime, snapshotter và cấu hình lưu trữ.

Với một số cách triển khai, host giữ cả blob gốc và dữ liệu đã giải nén. Điều đó có nghĩa dung lượng trên đĩa có thể lớn hơn tổng blob nén tải về. Một số snapshotter hoặc cơ chế lazy-pull có thể lưu trữ và tải dữ liệu theo cách khác, nên không thể áp dụng một hệ số cố định cho mọi runtime.

Snapshotter quản lý các snapshot filesystem. Các snapshot có thể dùng chung dữ liệu nền và chỉ ghi phần thay đổi nhờ copy-on-write. Cơ chế này giúp tránh sao chép toàn bộ filesystem cho từng container, nhưng dung lượng thực tế còn phụ thuộc số lượng tệp bị thay đổi, cách filesystem cấp phát block và số snapshot còn tồn tại.

### 5.2. Writable layer của container

Image layers thường được coi là nội dung chỉ đọc. Khi tạo container, runtime có thể thêm writable layer để lưu các thay đổi phát sinh trong vòng đời container, chẳng hạn:

- Tệp log được ứng dụng ghi vào filesystem container.
- File cache hoặc tệp tạm.
- File cấu hình được tạo hoặc sửa lúc chạy.
- Các bản sao tệp được ghi đè theo cơ chế copy-up của snapshotter.

Với OverlayFS, khi một tiến trình sửa một tệp nằm ở lower layer, filesystem có thể copy-up tệp đó vào upper layer trước khi sửa. Vì vậy, một thay đổi nhỏ về nội dung có thể làm phát sinh dung lượng bằng cả tệp được copy-up, tùy thao tác và cơ chế filesystem.

Writable layer thuộc vòng đời container. Xóa container có thể làm mất dữ liệu trong lớp ghi này. Dữ liệu cần tồn tại lâu dài nên được lưu trên volume hoặc hệ thống lưu trữ bên ngoài.

### 5.3. Volume và dữ liệu bên ngoài image

Volume thường có vòng đời độc lập với image và container. Khi gắn volume vào container, dữ liệu volume được lưu ở vùng lưu trữ do runtime hoặc plugin quản lý. Dung lượng volume không nên cộng nhầm vào kích thước image.

Một host chạy container còn cần dung lượng cho:

- Volume và bind mount.
- Log container và log hệ thống.
- Build cache và cache tải image.
- Metadata của runtime và snapshotter.
- Tệp tạm, dữ liệu ứng dụng và các artifact vận hành.

Khi máy chủ đầy đĩa, nguyên nhân có thể là log hoặc volume tăng liên tục dù image không thay đổi. Việc quản lý dung lượng cần xem toàn bộ các nhóm này.

## 6. Ví dụ tính kích thước qua từng giai đoạn

Giả sử một image có ba layer. Bảng sau dùng số liệu giả định để minh họa sự khác nhau giữa blob nén và nội dung filesystem sau giải nén:

| Layer | Nội dung ví dụ | Kích thước logic sau giải nén | Blob nén truyền qua registry |
|---|---|---:|---:|
| Layer 1 | Base runtime và thư viện hệ thống | 100 MB | 38 MB |
| Layer 2 | Dependency của ứng dụng | 50 MB | 18 MB |
| Layer 3 | Artifact ứng dụng và cấu hình mặc định | 20 MB | 9 MB |
| **Tổng** | | **170 MB** | **65 MB** |

Nếu host chưa có layer nào và pull đầy đủ manifest này, lượng blob cần tải xấp xỉ 65 MB, chưa tính overhead giao thức. Nội dung filesystem logic sau giải nén là 170 MB.

Nếu runtime lưu cả blob nén và filesystem đã giải nén, phần lưu trữ liên quan đến image có thể xấp xỉ 235 MB trước metadata, snapshot và các chi phí filesystem khác. Nếu runtime chỉ giữ một dạng dữ liệu, dùng lazy-pull hoặc snapshotter có cơ chế chia sẻ, con số sẽ khác.

Giả sử một container tiếp tục ghi thêm 12 MB vào writable layer và volume ứng dụng tăng thêm 40 MB. Khi đó, tổng dung lượng host dành cho workload có thể tăng thêm các phần này, nhưng 12 MB và 40 MB không phải là kích thước của image đã push lên registry.

Ví dụ cho thấy bốn con số có thể đồng thời đúng:

- 65 MB blob nén được tải từ registry.
- 170 MB filesystem logic sau giải nén.
- Khoảng 235 MB cho blob và filesystem nếu host giữ cả hai dạng.
- 287 MB cho các thành phần vừa nêu nếu cộng thêm 12 MB writable layer và 40 MB volume, chưa tính metadata hoặc overhead khác.

Các số liệu chỉ mang tính minh họa. Để ước lượng production, phải đo trên runtime, snapshotter, filesystem và dữ liệu thực tế.

## 7. Layer dùng chung ảnh hưởng đến dung lượng như thế nào?

### 7.1. Tái sử dụng theo digest

Image A và image B có thể cùng tham chiếu một base layer. Nếu nội dung blob giống hệt nhau, digest của chúng giống nhau. Registry có thể lưu một blob dùng chung, còn host có thể tải và lưu blob một lần rồi tái sử dụng cho cả hai image.

Ví dụ:

~~~mermaid
flowchart TD
    R["Registry"] --> B["Base layer: digest X"]
    B --> A["Image A"]
    B --> C["Image B"]
    A --> A1["Layer ứng dụng A"]
    C --> C1["Layer ứng dụng B"]
~~~

Nếu hai image có chung base layer 38 MB đã được tải về host, khi pull image thứ hai, host chỉ cần tải những layer mới còn thiếu. Tuy nhiên, nếu layer được tạo lại với nội dung khác, dù các tệp bên trong có vẻ giống nhau, digest có thể khác và không còn tái sử dụng chính xác blob đó.

### 7.2. Không cộng kích thước từng image để suy ra dung lượng đĩa

Giả sử image A có base layer 38 MB và layer riêng 18 MB; image B cũng dùng base layer 38 MB nhưng có layer riêng 12 MB. Tổng kích thước riêng từng image nếu cộng theo danh sách là 56 + 50 = 106 MB. Nhưng phần blob duy nhất có thể chỉ là 38 + 18 + 12 = 68 MB nếu base layer được chia sẻ và chỉ lưu một lần.

Cần phân biệt:

- **Per-image virtual/cumulative size:** tổng kích thước các layer mà image tham chiếu.
- **Unique size:** phần dữ liệu chỉ được image đó sử dụng và chưa được chia sẻ với image khác.
- **Shared size:** phần dữ liệu được nhiều image cùng tham chiếu.
- **Physical disk usage:** block thực tế được cấp phát sau khi tính snapshotter, filesystem, cache và metadata.

Các công cụ có thể dùng thuật ngữ hơi khác nhau. Đọc chú thích của công cụ trước khi so sánh số liệu.

## 8. Đọc các lệnh Docker để đo đúng đại lượng

### 8.1. Liệt kê image và kích thước hiển thị

~~~bash
docker image ls
~~~

Cột SIZE của Docker hiển thị kích thước tích lũy của các layer trong image theo cách Docker báo cáo. Đây là kích thước logic của các layer mà image tham chiếu, không phải số byte chắc chắn sẽ tải trong lần pull tiếp theo và cũng không phải phép đo chính xác dung lượng block duy nhất trên host.

Nếu nhiều image dùng chung layer, cộng SIZE của từng dòng có thể đếm lặp phần dữ liệu dùng chung.

### 8.2. Xem shared size và unique size

~~~bash
docker system df
docker system df -v
~~~

Lệnh đầu cung cấp tổng quan dung lượng Docker sử dụng cho image, container, volume và build cache. Tùy chọn chi tiết hiển thị thông tin từng image, gồm phần dung lượng dùng chung và phần riêng theo cách Docker tính toán. Đây là điểm bắt đầu hữu ích để xác định image nào có nhiều dữ liệu riêng và image nào dùng chung nhiều layer.

Các số liệu của Docker phản ánh cách Docker quản lý tài nguyên. Chúng không nhất thiết bằng dung lượng vật lý đo từ filesystem, nhất là khi có snapshotter, filesystem compression hoặc cơ chế lưu trữ khác.

### 8.3. Xem kích thước container

~~~bash
docker ps --size
~~~

Cột SIZE hiển thị kích thước writable layer của container; phần virtual size có thể bao gồm dữ liệu image chỉ đọc cộng với writable layer. Các container từ cùng image có thể cùng tham chiếu image layers nhưng có writable layer khác nhau.

Đừng nhầm dung lượng writable layer với dung lượng volume. Dữ liệu được ghi vào volume hoặc bind mount thường không được tính như dữ liệu writable layer của container.

### 8.4. Xem metadata và layer DiffID

~~~bash
docker image inspect orders-api:1.0
~~~

Kết quả inspect có thể cung cấp thông tin RootFS và danh sách layer DiffID. Các DiffID này đại diện digest của layer filesystem không nén. Để kiểm tra descriptor và kích thước blob nén trong manifest, cần đọc manifest từ registry bằng công cụ phù hợp, ví dụ:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.0
~~~

Công cụ hiển thị thông tin image trên registry và các manifest nền tảng. Để xem trường size của từng descriptor ở dạng raw, có thể dùng công cụ OCI/registry chuyên dụng hoặc truy vấn manifest theo Distribution API. Hãy bảo đảm đang đọc đúng manifest platform khi so sánh.

## 9. Ước lượng dung lượng và băng thông khi triển khai

### 9.1. Ước lượng băng thông pull

Để dự báo lưu lượng pull, xác định manifest mà node sẽ chọn và tổng kích thước các blob mà node chưa có. Không cộng layer đã có trong content store. Nếu node mới hoàn toàn, tổng blob nén của manifest là điểm ước lượng ban đầu.

Thời gian tải lý tưởng có thể ước lượng bằng:

\[
T \approx \frac{S_{\text{transfer}}}{B_{\text{effective}}}
\]

Trong đó:

- \(S_{\text{transfer}}\) là tổng byte cần truyền cho các blob còn thiếu.
- \(B_{\text{effective}}\) là thông lượng mạng thực tế mà node dành được cho quá trình pull.

Thời gian thực tế còn chịu ảnh hưởng bởi độ trễ registry, số request, giới hạn băng thông, tải đồng thời, retry, giải nén và ghi dữ liệu xuống đĩa. Với nhiều node mới cùng pull một image lớn, cần xem xét cache cấp node, registry mirror hoặc cơ chế phân phối image của nền tảng.

### 9.2. Ước lượng dung lượng đĩa

Dung lượng host cần cấp không chỉ dựa trên blob tải về. Có thể lập ngân sách theo nhóm:

| Nhóm dung lượng | Cách ước lượng |
|---|---|
| Blob image | Tổng blob nén cần giữ trong content store, sau khi loại phần dùng chung |
| Snapshot/filesystem image | Dữ liệu layer đã giải nén hoặc snapshot mà runtime cần |
| Writable layer | Mức ghi tối đa hoặc mức ghi dự kiến trong vòng đời container |
| Volume và bind mount | Dữ liệu ứng dụng cần giữ, tăng trưởng và bản sao lưu cục bộ nếu có |
| Log và dữ liệu tạm | Chính sách retention, tốc độ phát sinh và giới hạn log |
| Build cache | Số lượng build, cache retention và dung lượng cache được phép giữ |
| Metadata và dự phòng | Metadata runtime/filesystem, cập nhật image và phần dung lượng trống vận hành |

Không nên cấp đĩa bằng đúng kích thước image hiển thị. Cần có khoảng trống cho pull image mới trong lúc rollout, giữ lại phiên bản cũ để rollback và tăng trưởng của volume/log.

### 9.3. Pull mới và cập nhật phiên bản

Trong rollout, node có thể phải giữ image cũ trong khi tải image mới. Nếu các layer nền dùng chung, phần dung lượng tăng thêm có thể nhỏ hơn kích thước đầy đủ của image mới. Nếu base image thay đổi lớn, phần layer mới cần lưu có thể tăng đáng kể.

Sau khi triển khai, việc xóa tag hoặc container không nhất thiết xóa ngay mọi blob. Một blob có thể còn được image khác tham chiếu, hoặc còn được giữ bởi cache, snapshot hay chính sách garbage collection. Runtime thường chỉ thu hồi nội dung không còn được tham chiếu khi chạy quy trình dọn dẹp phù hợp.

## 10. Những yếu tố làm số đo khác nhau

Khi hai công cụ đưa ra kích thước khác nhau, hãy kiểm tra những yếu tố sau:

1. **Nén:** một công cụ báo blob nén, công cụ khác báo layer không nén.
2. **Manifest nền tảng:** mỗi kiến trúc có thể dùng các layer khác nhau.
3. **Layer dùng chung:** một công cụ tính tổng cho từng image, công cụ khác tính unique/shared.
4. **Snapshotter:** dữ liệu có thể được lưu dưới dạng blob, thư mục giải nén, snapshot copy-on-write hoặc lazy-pull.
5. **Writable layer:** thay đổi runtime có thể làm container tăng dung lượng dù image không đổi.
6. **Volume và bind mount:** dữ liệu ứng dụng nằm ngoài image nhưng vẫn chiếm đĩa host.
7. **Build cache:** các layer hoặc artifact chưa được gắn với image hiện tại có thể vẫn chiếm đĩa.
8. **Filesystem:** metadata, block allocation, sparse file, compression và deduplication ảnh hưởng số block thực tế.
9. **Garbage collection:** blob không còn được tham chiếu có thể chưa được thu hồi ngay.
10. **Công cụ đo:** một số công cụ báo apparent size, một số báo allocated size, một số báo dung lượng do runtime quản lý.

Ví dụ, registry báo 65 MB nhưng Docker image ls báo 170 MB không nhất thiết là lỗi. Một bên có thể báo blob nén, bên kia báo tổng layer logic sau giải nén. Nếu host dùng cả blob content store và snapshot đã giải nén, dung lượng đĩa có thể còn cao hơn hai con số đó cộng lại.

## 11. Thực hành đo một image từ registry đến host

Bài thực hành sau giúp so sánh số liệu trước và sau khi pull. Cần có Docker Engine, quyền truy cập registry và một image mà người học có quyền tải. Thay giá trị image tham chiếu bằng repository và tag phù hợp.

### Bước 1: kiểm tra trạng thái trước khi pull

~~~bash
docker image ls
docker system df -v
~~~

Ghi lại image đã có, shared size, unique size và tổng dung lượng Docker đang sử dụng. Nếu image đã tồn tại, chọn một image/tag chưa có hoặc dùng node thử nghiệm sạch để quan sát lượng tải ban đầu.

### Bước 2: pull image

~~~bash
docker pull registry.example.com/team/orders-api:1.0
~~~

Ghi lại các layer được tải hoặc báo đã có sẵn. Layer đã có thường không cần truyền lại. Kết quả pull giúp quan sát số liệu theo từng layer nhưng chưa phải phép đo block vật lý chính xác.

### Bước 3: xem image và metadata

~~~bash
docker image ls registry.example.com/team/orders-api
docker image inspect registry.example.com/team/orders-api:1.0
docker system df -v
~~~

Đối chiếu SIZE của image, RootFS DiffID và phần shared/unique do Docker báo cáo. Nếu cần so sánh với registry, kiểm tra manifest và descriptor size của đúng platform.

### Bước 4: chạy container và tạo dữ liệu ghi thử

~~~bash
docker run -d --name image-size-lab registry.example.com/team/orders-api:1.0
docker ps --size
docker stats image-size-lab
~~~

Nếu image không có tiến trình mặc định phù hợp hoặc ứng dụng thoát ngay, hãy dùng image thử nghiệm có tiến trình chạy lâu và công cụ ghi tệp. Quan sát writable layer tăng khi ứng dụng ghi dữ liệu vào filesystem container. Không dùng volume nếu mục tiêu là đo writable layer; sau đó thực hiện một lượt riêng với volume để phân biệt dung lượng hai nơi.

### Bước 5: dọn dẹp

~~~bash
docker stop image-size-lab
docker rm image-size-lab
~~~

Chỉ xóa image hoặc cache thử nghiệm khi đã xác nhận không còn workload khác sử dụng. Việc xóa container không tự động đồng nghĩa toàn bộ blob image dùng chung đã bị xóa.

## 12. Thực hành tốt khi tối ưu kích thước và dung lượng

Một số lựa chọn build và vận hành có thể giảm dữ liệu truyền hoặc lưu trữ:

- **Dùng multi-stage build:** giữ compiler và công cụ build ở stage riêng, chỉ chép artifact runtime cần thiết sang stage cuối.
- **Chọn base image phù hợp:** tránh đưa package, shell hoặc công cụ không cần thiết vào image production; cân nhắc khả năng vá lỗi và chẩn đoán.
- **Tối ưu thứ tự layer:** đặt các bước ít thay đổi trước để tăng khả năng tái sử dụng cache; gộp thao tác cài và dọn package cache trong cùng bước khi phù hợp.
- **Không ghi secret vào layer:** xóa secret ở layer sau không xóa nội dung đã được lưu trong layer trước. Dùng secret mount hoặc cơ chế cấp secret trong build/runtime.
- **Giảm build context:** dùng .dockerignore để loại thư mục build thừa, repository metadata, log và tệp cục bộ không cần thiết.
- **Dùng digest và quản lý phiên bản:** triển khai đúng nội dung image đã kiểm thử, giúp truy vết và tái sử dụng layer rõ ràng.
- **Giữ registry cache hợp lý:** dùng registry mirror hoặc cache theo chính sách khi nhiều node thường xuyên pull chung image.
- **Quản lý log, volume và writable layer:** đặt retention, quota và quy trình dọn dẹp; tránh ghi dữ liệu bền vững vào writable layer.
- **Theo dõi garbage collection:** thu hồi image và blob không còn tham chiếu theo công cụ runtime, tránh xóa thủ công dữ liệu mà runtime đang quản lý.
- **Đo trên host thật:** so sánh cả thời gian pull, CPU giải nén, dung lượng filesystem và mức tăng writable/volume thay vì chỉ tối ưu một con số.

Image nhỏ hơn thường giúp truyền nhanh và giảm dung lượng lưu trữ, nhưng không nên loại bỏ các công cụ hoặc thư viện cần thiết cho bảo mật, chứng thư, khả năng vận hành và vá lỗi. Mục tiêu là loại bỏ nội dung thừa trong khi giữ nguyên khả năng chạy và bảo trì ứng dụng.

## 13. Kết luận

Kích thước image truyền qua registry thường phản ánh các blob layer đã nén. Kích thước filesystem sau giải nén lớn hơn hoặc khác tùy nội dung và thuật toán nén. Dung lượng trên host còn phụ thuộc content store, snapshotter, layer dùng chung, writable layer, volume, log, cache, metadata và cách filesystem cấp phát block.

Khi đánh giá một image, hãy xác định rõ đang đo blob nén, nội dung layer không nén, dung lượng riêng của image, phần layer dùng chung hay block thực tế trên đĩa. Dùng manifest để hiểu kích thước blob, công cụ runtime để xem shared/unique và writable layer, cùng công cụ filesystem để kiểm tra dung lượng thực tế. Phân biệt đúng các đại lượng này giúp dự báo băng thông pull, cấp dung lượng cho node, quản lý rollout và tránh dọn nhầm dữ liệu còn được workload sử dụng.
