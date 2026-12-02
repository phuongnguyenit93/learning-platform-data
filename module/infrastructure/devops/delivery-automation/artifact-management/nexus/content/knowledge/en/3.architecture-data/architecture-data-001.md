# Nhận diện ứng dụng Nexus, cơ sở dữ liệu và blob store

## 1. Ba thành phần cốt lõi trong kiến trúc lưu trữ artifact

**Sonatype Nexus Repository** là dịch vụ quản lý, phân phối và kiểm soát các gói phần mềm trong quá trình build và phát hành. Khi vận hành Nexus, cần phân biệt ba khái niệm thường được gọi chung là “Nexus”:

1. **Ứng dụng Nexus Repository (application/service):** tiến trình dịch vụ cung cấp giao diện web, REST API và các endpoint theo định dạng Maven, npm, Docker/OCI...; xác thực, phân quyền, điều phối yêu cầu, quản lý repository và thực thi tác vụ nền.
2. **Cơ sở dữ liệu (database, DB):** lưu trạng thái và **metadata** để ứng dụng biết repository nào tồn tại, artifact nào được ghi nhận, vị trí logic của asset, mối quan hệ và các cấu hình liên quan.
3. **Blob store:** lưu **nội dung nhị phân** của artifact/asset, chẳng hạn tệp JAR, gói npm, manifest và layer của container image. Blob store có thể dựa trên hệ thống tệp hoặc kiểu lưu trữ đối tượng nếu sản phẩm, phiên bản và gói tính năng hỗ trợ.

Ba thành phần này **phối hợp để phục vụ một artifact**, nhưng không thay thế chức năng cho nhau. Cài lại chương trình Nexus mà không khôi phục dữ liệu không làm xuất hiện các artifact cũ. Ngược lại, có đủ tệp nhị phân trong blob store nhưng thiếu metadata hoặc cấu hình tương ứng thì ứng dụng chưa chắc có thể tìm thấy hay phục vụ chúng đúng cách.

> Cách nhớ: **Application xử lý yêu cầu; Database giúp biết artifact là gì và nằm ở đâu; Blob store giữ byte dữ liệu của artifact.**

Mục tiêu của bài thuộc chương **Kiến trúc và dữ liệu** là nhận diện từng thành phần khi thiết kế, giám sát, sao lưu hoặc điều tra sự cố Nexus, đặc biệt trong quy trình hosted/proxy/group repository, CI/CD, Maven, npm và Docker registry.

## 2. Sơ đồ kiến trúc logic

~~~mermaid
flowchart TB
    CI["CI / Maven / npm / Docker client"] --> NX
    CD["CD / Developer / Runtime"] --> NX

    subgraph Nexus["Nexus Repository"]
        NX["Ứng dụng Nexus: API, giao thức repository, quyền truy cập, tác vụ nền"]
        META[("Database: metadata và trạng thái")]
        BLOB[("Blob store: byte nội dung asset")]
        NX <--> META
        NX <--> BLOB
    end

    NX <-. "Proxy: lấy package khi cần" .-> UP["Upstream registry / repository"]
~~~

Đây là **sơ đồ thành phần logic**, không khẳng định rằng chúng luôn nằm trên ba máy chủ riêng. Trong môi trường nhỏ, một Nexus instance và dữ liệu có thể nằm trên cùng máy chủ với lưu trữ bền vững. Trong triển khai khác, dịch vụ có thể truy cập database hoặc object storage bên ngoài theo cấu hình được hỗ trợ. Chế độ nhiều node/high availability phải dựa trên kiến trúc và tính năng được hỗ trợ cho phiên bản/edition cụ thể; không thể chỉ chạy nhiều container Nexus cùng dùng một thư mục dữ liệu rồi coi là HA.

**Repository** là khái niệm người dùng tương tác; **blob store** là nơi backend lưu dữ liệu. Một hệ thống có thể có nhiều repository dùng chung một blob store; không nên mặc định mỗi repository tương ứng một thư mục hay một ổ đĩa riêng.

## 3. Ứng dụng Nexus chịu trách nhiệm gì?

Ứng dụng Nexus nhận yêu cầu HTTP(S), kiểm tra chính sách và phối hợp các hệ thống dữ liệu:

| Trách nhiệm | Ví dụ trong vận hành |
|---|---|
| Cung cấp giao thức và API | Maven tải POM/JAR; npm tải tarball; Docker pull manifest và layer |
| Xác thực và phân quyền | Tài khoản CI được phép upload vào hosted; tài khoản CD có quyền đọc |
| Định tuyến repository | URL Maven group truy vấn các repository thành viên theo cấu hình |
| Xử lý metadata và lưu nội dung | Khi upload, cập nhật trạng thái asset và ghi byte vào blob store |
| Đọc, cache và phân phối | Proxy truy cập upstream, cache kết quả theo chính sách rồi trả về client |
| Vận hành nền | Cleanup, compact blob store, kiểm tra/sửa chữa metadata hoặc tác vụ bảo trì tùy phiên bản và cấu hình |

Ứng dụng không phải công cụ biên dịch thay Maven, npm hay Docker. CI **tạo artifact**, Nexus **lưu và phục vụ artifact**. Một yêu cầu upload thường chạm đến cả database và blob store qua logic của ứng dụng, vì thế **không nên thao tác trực tiếp** với các tệp DB hoặc blob để “đăng ký nhanh” một artifact.

Khi khởi động hoặc phục hồi dịch vụ, còn có **cấu hình runtime** (ví dụ cổng, reverse proxy, tài nguyên JVM, vị trí thư mục dữ liệu, tham số kết nối DB và secret). Không phải mọi phần cấu hình đều nhất thiết nằm trong DB: chúng có thể nằm ở file cấu hình, biến môi trường hoặc secret manager. Sao lưu hệ thống do đó phải xét cả phần cấu hình nằm ngoài database.

## 4. Database lưu metadata gì?

Database cho Nexus biết **đối tượng logic** nào đang tồn tại và quan hệ giữa chúng. Tùy phiên bản, định dạng package và cách triển khai, các nhóm dữ liệu có thể bao gồm:

- **Cấu hình và trạng thái repository:** hosted, proxy, group, định dạng, endpoint, chính sách.
- **Thông tin component và asset:** tọa độ gói, phiên bản, đường dẫn, thuộc tính và cách truy xuất dữ liệu.
- **Tham chiếu đến blob:** liên kết giữa asset được nhận diện bởi client và payload vật lý trong blob store.
- **Trạng thái quản trị:** quyền truy cập, tác vụ, cấu hình liên quan và các metadata hệ thống khác.

Không nên xem DB như một “bảng danh sách đơn giản”: Nexus duy trì cấu trúc dữ liệu, quan hệ, chỉ mục và trạng thái phù hợp với phiên bản đang chạy. Tìm file trong blob store rồi tự tạo một bản ghi DB bằng câu lệnh SQL là cách làm rủi ro, có thể phá hỏng tính nhất quán.

### Hệ quản trị cơ sở dữ liệu không cố định cho mọi bản Nexus

Các thế hệ Nexus Repository 3 từng sử dụng **OrientDB**. Những bản triển khai khác sử dụng **H2** nhúng hoặc **PostgreSQL** bên ngoài theo khả năng được hỗ trợ của phiên bản và edition. Đây là các lựa chọn có **giới hạn tương thích và quy trình chuyển đổi riêng**.

Vì vậy, khi kiểm tra một hệ thống thực tế phải xác nhận:

1. Phiên bản và edition Nexus đang vận hành.
2. Loại database thực tế, vị trí dữ liệu hoặc endpoint kết nối.
3. Hướng dẫn backup, migrate, restore và hỗ trợ tương ứng với phiên bản đó.

**Không** tự suy ra rằng mọi Nexus 3 dùng OrientDB, rằng có thể kết nối PostgreSQL chỉ bằng đổi URL, hoặc rằng sao chép thư mục DB giữa các phiên bản là một phương án migration hợp lệ.

## 5. Blob store giữ dữ liệu gì?

**Blob** là nội dung được lưu trữ để ứng dụng phục vụ lại. Trong ngữ cảnh Nexus, blob store là lớp lưu payload cho asset. Tùy định dạng repository, đó có thể là:

| Loại artifact | Ví dụ nội dung cần lưu |
|---|---|
| Maven | Tệp <code>.jar</code>, <code>.pom</code>, các tệp metadata/checksum tương ứng |
| npm | Package tarball <code>.tgz</code> và dữ liệu phân phối cần phục vụ |
| Docker/OCI | Manifest và các layer/config blob của image |
| Raw repository | Tệp nhị phân, gói phát hành hoặc tài liệu mà nhóm tải lên |

Hai kiểu backend thường được gặp:

- **File blob store:** dữ liệu đặt trên filesystem bền vững, có thể dùng volume/PVC được mount vào máy hoặc container Nexus. Dung lượng, inode, I/O và khả năng khôi phục của filesystem ảnh hưởng đến dịch vụ.
- **Object storage blob store:** dùng đối tượng trong dịch vụ kiểu S3 nếu được phiên bản/edition Nexus hỗ trợ và cấu hình đúng. Cần giám sát quyền truy cập, độ trễ, tính sẵn sàng, dung lượng và chi phí lưu trữ/trao đổi dữ liệu.

Một **blob ID/key nội bộ** có thể không giống đường dẫn package client nhìn thấy. Không được giả định rằng file JAR ở một tọa độ Maven cụ thể nằm tại một đường dẫn filesystem được ghép trực tiếp từ <code>groupId/artifactId/version</code>. Tổ chức key và metadata nội bộ là chi tiết triển khai của Nexus.

Đặc biệt, **blob store không thay thế database**. Danh sách các file/bucket object không đủ để tái dựng toàn bộ repository, quyền truy cập, metadata và trạng thái hệ thống theo cách đáng tin cậy.

## 6. Phân biệt repository, component, asset và blob

Bốn khái niệm dưới đây rất quan trọng khi đọc giao diện quản trị hoặc phân tích dung lượng:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Repository** | Endpoint logic phục vụ một định dạng package và chính sách lưu trữ/phân phối | <code>maven-releases</code>, <code>npm-hosted</code>, <code>docker-proxy</code> |
| **Component** | Đối tượng gói/phiên bản theo semantics của định dạng | <code>com.example:catalog-api:1.8.0</code> |
| **Asset** | Tệp hoặc tài nguyên mà client yêu cầu qua một đường dẫn/định danh | <code>catalog-api-1.8.0.jar</code> hoặc <code>catalog-api-1.8.0.pom</code> |
| **Blob** | Nội dung payload do Nexus quản lý trong blob store | Byte của JAR, POM, container layer |

Quan hệ khái niệm đối với Maven:

~~~text
Repository: maven-releases (hosted)
  └─ Component: com.example:catalog-api:1.8.0
       ├─ Asset: catalog-api-1.8.0.pom ──> Blob: nội dung POM
       └─ Asset: catalog-api-1.8.0.jar ──> Blob: nội dung JAR

Database: thông tin component, asset, repository và blob reference
Blob store: byte payload thực tế của các asset
~~~

Với Docker, model gồm manifest, cấu hình image và nhiều layer, có thể liên quan đến nhiều reference/asset. Không áp dụng máy móc giả định **một Docker tag = một file = một blob**. Tương tự, số lượng component hoặc asset **không quy đổi trực tiếp** thành số file vật lý hoặc số byte chiếm dụng vì mỗi định dạng và chiến lược lưu trữ có đặc điểm riêng.

### Hosted, proxy và group liên quan thế nào đến blob store?

| Loại repository | Nexus làm gì? | Quan hệ với dữ liệu |
|---|---|---|
| **Hosted** | Nhận và phục vụ artifact do tổ chức xuất bản | Cần nơi lưu payload và metadata của nội dung đã được upload |
| **Proxy** | Chuyển tiếp truy vấn đến upstream và cache theo chính sách | Nội dung được cache có thể chiếm blob store; metadata về trạng thái cache cũng cần được quản lý |
| **Group** | Cung cấp một endpoint đọc tổng hợp từ các repository thành viên | Là lớp tổng hợp/định tuyến; không nên hình dung group như một kho byte độc lập chứa bản sao mọi artifact của thành viên |

Ví dụ, <code>maven-public</code> (group) có thể gồm <code>maven-releases</code> (hosted) và <code>maven-central</code> (proxy). Khi Maven tải một JAR qua group, byte thực tế được phục vụ từ hosted hoặc proxy thích hợp. **Group không nhất thiết có một blob store riêng**.

## 7. Luồng ghi: từ CI đến database và blob store

Giả sử một pipeline Maven đã build và kiểm thử <code>catalog-api</code> phiên bản <code>1.8.0</code>, sau đó upload lên Nexus hosted repository:

~~~mermaid
sequenceDiagram
    participant CI as CI / Maven
    participant NX as Nexus application
    participant DB as Database
    participant BS as Blob store
    CI->>NX: Upload JAR/POM đến hosted endpoint
    NX->>NX: Xác thực, phân quyền, kiểm tra repository và chính sách
    NX->>BS: Ghi payload asset
    BS-->>NX: Xác nhận lưu payload
    NX->>DB: Ghi/cập nhật metadata và blob reference
    DB-->>NX: Xác nhận trạng thái metadata
    NX-->>CI: Kết quả upload
~~~

Sơ đồ mô tả **trách nhiệm logic**, không phải thứ tự commit nội bộ hay cơ chế transaction chính xác của mọi phiên bản Nexus. Việc ghi nội dung và cập nhật metadata có thể gồm nhiều bước; không thể coi database và blob store là một transaction ACID duy nhất chỉ nhờ chúng nằm trên cùng ổ đĩa.

Để xác minh một lần publish có thể dùng được, CI nên:

1. Kiểm tra response của lệnh upload/deploy.
2. Truy vấn đúng artifact qua **endpoint repository**, bằng account có quyền đọc.
3. So sánh checksum hoặc digest với kết quả build; không chỉ kiểm tra rằng tên version xuất hiện trong UI.
4. Ghi lại tọa độ/version, CI run, commit và checksum/digest vào thông tin release.

Với Nexus, **đường truy cập qua HTTP API hoặc client của hệ sinh thái** là giao diện tích hợp chính. Không copy tệp build thẳng vào cấu trúc thư mục blob store rồi mong Nexus tự nhận thành asset.

## 8. Luồng đọc: hosted, proxy và group

### Khi client đọc từ hosted

1. Client gửi request theo URL/path hoặc tọa độ package.
2. Ứng dụng Nexus kiểm tra quyền và metadata để tìm asset phù hợp.
3. Nexus lấy payload tương ứng từ blob store.
4. Nexus trả nội dung cho client kèm HTTP status và metadata phù hợp.

Nếu DB nhận diện asset nhưng blob tương ứng đã bị xóa ngoài quy trình, client có thể gặp lỗi khi tải dù thông tin vẫn xuất hiện trong giao diện tìm kiếm. Ngược lại, nếu chỉ còn payload vật lý nhưng metadata đã mất, file đó không tự động trở thành một asset có thể phân giải bằng Maven hoặc npm.

### Khi client đọc qua proxy

~~~mermaid
flowchart TD
    A["Client yêu cầu dependency"] --> G["Nexus group / proxy endpoint"]
    G --> M{"Có nội dung/cache hợp lệ?"}
    M -- "Có" --> B["Trả nội dung được lưu"]
    M -- "Chưa có / cần revalidate" --> U["Truy vấn upstream theo chính sách"]
    U --> C{"Upstream trả kết quả?"}
    C -- "Có nội dung" --> W["Ghi/cập nhật cache qua Nexus"]
    W --> R["Trả cho client"]
    C -- "Lỗi / không tồn tại" --> E["Trả trạng thái phù hợp, có thể áp dụng negative cache"]
~~~

Việc proxy kiểm tra upstream khi nào, thời gian giữ cache hoặc phản hồi khi upstream lỗi phụ thuộc chính sách cấu hình. **Đã proxy không có nghĩa chắc chắn mọi dependency đã được cache**. Cache làm tăng yêu cầu lưu trữ blob store và có thể ảnh hưởng hành vi build khi upstream thay đổi.

### Khi client đọc qua group

Ứng dụng xét các repository thành viên theo thứ tự, quyền truy cập và khả năng tìm thấy nội dung. Đường tải có thể đi đến hosted nội bộ hoặc proxy upstream tùy cấu hình. Thứ tự thành viên và trùng tên gói cần được quản lý để tránh lấy dependency ngoài ý muốn; đặc biệt cần cân nhắc rủi ro **dependency confusion**.

## 9. Nhận diện ba thành phần trên hệ thống thực tế

Một quy trình nhận diện an toàn nên bắt đầu từ **thông tin triển khai và giao diện quản trị**, sau đó mới kiểm tra lưu trữ bên dưới nếu có quyền:

| Cần biết | Nguồn quan sát thích hợp | Ý nghĩa |
|---|---|---|
| Nexus đang chạy phiên bản nào? | UI quản trị, thông tin phiên bản dịch vụ hoặc công cụ quản lý triển khai | Xác định tài liệu vận hành và khả năng hỗ trợ |
| Những repository nào tồn tại? | Administration → Repositories hoặc REST API tương ứng | Thấy format, type hosted/proxy/group, endpoint và chính sách |
| Repository liên kết với blob store nào? | Cấu hình repository/Blob Stores trong UI | Truy ra backend lưu nội dung và phạm vi dung lượng |
| Database dùng loại nào? | Cấu hình triển khai, hướng dẫn của phiên bản đang chạy | Xác định cách backup/migration và điểm giám sát |
| Blob store đang dùng backend nào? | Administration → Blob Stores và cấu hình triển khai | Phân biệt filesystem, object storage và vị trí liên quan |
| Dữ liệu có thực sự tải được không? | Client Maven/npm/Docker hoặc API repository | Xác nhận cả metadata, blob payload và quyền truy cập |
| Có tác vụ dọn dẹp hoặc compact nào? | Scheduled tasks, log, lịch bảo trì | Giải thích chênh lệch giữa xóa logic và dung lượng đã giải phóng |

Tên menu, API và bố trí màn hình có thể thay đổi theo phiên bản và quyền người dùng. **Có thể nhìn thấy repo trong UI chưa chứng minh blob store còn khả dụng**. Kiểm tra thực tế phải có cả đường đọc artifact.

### Ví dụ truy vấn API ở chế độ đọc

Trong môi trường có quyền, có thể xem danh sách blob store qua REST API. Ví dụ sau minh họa một endpoint thường dùng trong Nexus Repository 3; thay địa chỉ và account bằng cấu hình thực tế:

~~~bash
# Nexus base URL ví dụ: https://nexus.example.internal
# curl sẽ yêu cầu nhập mật khẩu/token tương ứng; không ghi secret vào lệnh.
curl -fsS -u "$NEXUS_USER" \
  "https://nexus.example.internal/service/rest/v1/blobstores"
~~~

Endpoint này chỉ dùng để **liệt kê cấu hình blob store** khi account có quyền phù hợp; nó không phải API lấy raw blob. Khi tích hợp production, tránh in token ra log và kiểm tra REST API documentation của đúng phiên bản đang vận hành.

### Ví dụ nhận diện dữ liệu khi chạy bằng container

Ở nhiều triển khai Nexus Repository 3 bằng Docker, thư mục dữ liệu bền vững thường được mount đến <code>/nexus-data</code>. Nhưng đường dẫn và cách phân chia storage phải kiểm tra từ cấu hình thực tế; object storage có thể không nằm dưới thư mục blob local.

~~~text
Nexus container (minh họa)
  /opt/sonatype/nexus/     phần cài đặt ứng dụng
  /nexus-data/             dữ liệu runtime được mount bền vững
     blobs/                dữ liệu file blob store nếu cấu hình như vậy
     db/                   dữ liệu DB nhúng ở những bản triển khai tương ứng
     log/                  log vận hành
     ...                   cấu hình, cache và dữ liệu runtime khác
~~~

Không sử dụng cấu trúc thư mục minh họa này như một bản đồ chính xác cho mọi phiên bản. Nếu muốn kiểm tra dung lượng với quyền hệ điều hành, ưu tiên các lệnh **chỉ đọc** như <code>df</code> và <code>du</code> trên đường dẫn đã xác nhận. Không di chuyển, sửa tên hoặc xóa thủ công tệp trong <code>blobs</code>/<code>db</code>.

## 10. Dung lượng lưu trữ và vòng đời của dữ liệu

Nexus tiêu thụ dung lượng không chỉ bởi artifact do nhóm phát triển upload. Proxy cache, Docker layer, metadata, chỉ mục, log và dữ liệu tạm cũng có thể tăng theo thời gian.

### Vì sao xóa component chưa chắc giải phóng ngay dung lượng?

Trên các backend và quy trình được hỗ trợ, thao tác xóa asset/component có thể cập nhật trạng thái logic trước, trong khi byte blob cần được thu hồi qua tác vụ **compact** hoặc quy trình dọn dẹp tiếp theo. Chính sách cleanup, task bảo trì, loại blob store và phiên bản quyết định thời điểm dung lượng vật lý được hoàn trả.

Không nên kết luận rằng xóa một gói 1 GB sẽ khiến filesystem trống thêm đúng 1 GB ngay lập tức. Cũng không nên chạy thao tác compact liên tiếp một cách thiếu kiểm soát: tác vụ này có thể tốn I/O và cần được bố trí theo giờ bảo trì phù hợp.

Phân biệt:

| Thao tác | Đối tượng chính | Hệ quả cần kiểm tra |
|---|---|---|
| Cleanup policy | Component/asset đáp ứng điều kiện vòng đời | Có xóa nhầm bản vẫn cần triển khai/rollback không? |
| Delete asset/component | Metadata và tham chiếu dữ liệu của nội dung đã chọn | Request tải artifact có còn hợp lệ không? |
| Compact blob store | Dữ liệu blob được đánh dấu có thể thu hồi | Dung lượng vật lý có được giải phóng theo dự kiến không? |
| Backup và retention | Bản sao phục hồi và thời gian giữ dữ liệu | Có thể khôi phục release còn hiệu lực không? |

Với Docker, tag, manifest và layer có quan hệ tham chiếu riêng; chính sách cleanup phải xét ảnh hưởng đến image còn đang chạy hoặc cần rollback. Với npm và Maven, cũng cần bảo vệ những phiên bản đã phát hành, được lock trong dependency hoặc được các môi trường sử dụng.

### Các chỉ số nên giám sát

- **Application:** HTTP error rate, độ trễ upload/download, JVM heap, CPU, thread, log và tình trạng các tác vụ nền.
- **Database:** tính sẵn sàng kết nối, dung lượng, hiệu năng, lỗi transaction, backlog và trạng thái backup theo loại DB đang dùng.
- **Blob store:** dung lượng còn trống, I/O, latency, lỗi đọc/ghi, quyền truy cập object store/bucket và tốc độ tăng dữ liệu.
- **Theo repository:** dung lượng và số lượng artifact/cache, tốc độ tăng trưởng, cleanup, các nhóm dữ liệu cần lưu dài hạn.
- **Theo chuỗi CI/CD:** tỷ lệ lỗi resolve dependency, publish artifact, pull image; thời điểm xuất hiện lỗi và repository đích.

Các nhóm chỉ số không hoàn toàn tương đương. Một dashboard chỉ theo dõi dung lượng đĩa có thể bỏ qua tình trạng DB không phản hồi hoặc object store bị từ chối truy cập.

## 11. Sao lưu và khôi phục: DB và blob store phải nhất quán

Một bản backup Nexus đầy đủ cần tính đến **metadata/trạng thái DB, payload blob store và các cấu hình/secret liên quan**. Khi Nexus dùng DB ngoài hoặc object storage, các phần này có thể nằm trên những hệ thống khác nhau; chỉ snapshot đĩa chạy container sẽ không bao phủ được tất cả.

### Tình huống sai lệch thời điểm backup

Giả sử lúc 10:00 Nexus đã ghi metadata cho <code>catalog-api:1.8.0</code> nhưng backup blob store được chụp từ 09:55. Khi khôi phục cặp snapshot này, DB có thể tham chiếu đến JAR chưa tồn tại trong bản blob đã sao lưu. Ngược lại, một backup blob mới hơn DB có thể chứa payload mà DB không nhận diện.

Vì vậy, mục tiêu không chỉ là “có bản sao DB và thư mục blobs”, mà là **khôi phục trạng thái thống nhất về mặt logic**.

~~~mermaid
flowchart LR
    A["Nexus service / config"] --> P["Kế hoạch backup nhất quán"]
    B[("DB metadata")] --> P
    C[("Blob payload")] --> P
    P --> K["Bản sao có phiên bản và lưu giữ phù hợp"]
    K --> V["Restore thử ở môi trường biệt lập"]
    V --> T["Truy vấn repository, tải artifact, đối chiếu checksum/digest"]
~~~

Phương án cụ thể phải theo hướng dẫn **được nhà cung cấp hỗ trợ cho loại DB, blob store và phiên bản Nexus**: có thể cần dừng/ổn định ghi, dùng snapshot có phối hợp, công cụ backup database hoặc cơ chế sao lưu tương ứng. Không coi việc copy nóng ngẫu nhiên các thư mục DB và blob store trong lúc có upload là một backup nhất quán.

Một bài kiểm tra restore có ý nghĩa gồm:

1. Khôi phục cấu hình cần thiết, metadata DB và blob payload đúng cặp phiên bản.
2. Khởi động Nexus trong môi trường thử nghiệm có endpoint và secret đã kiểm soát.
3. Xác minh hosted, proxy, group và quyền truy cập dự kiến.
4. Download một số Maven artifact, npm package và Docker image quan trọng.
5. Kiểm tra checksum/digest đối chiếu với release manifest, đồng thời theo dõi log ứng dụng.
6. Ghi nhận RPO/RTO thực tế từ bài diễn tập; kiểm tra khả năng rollback các bản còn trong thời hạn lưu giữ.

Nếu toàn bộ cơ sở dữ liệu hoặc blob store mất mà không có bản sao tương thích, **phục hồi chỉ từ cấu hình repository** thường không đủ để tái dựng nội dung artifact nội bộ.

## 12. Ma trận chẩn đoán sự cố theo thành phần

| Triệu chứng | Giả thuyết ban đầu | Kiểm tra có định hướng |
|---|---|---|
| UI Nexus không mở, API trả lỗi hàng loạt | Ứng dụng, reverse proxy, network, JVM hoặc DB | Health/log, tiến trình, cấu hình kết nối DB, tài nguyên |
| UI mở nhưng nhiều repository gặp lỗi đọc asset | Blob store hoặc liên kết DB ↔ blob | Trạng thái storage, lỗi truy cập, log truy vấn blob, test tải asset cụ thể |
| Có asset trong UI nhưng tải về lỗi | Metadata còn, payload không đọc được hoặc quyền đọc thiếu | Kiểm tra account, HTTP status, blob store, log và checksum |
| Có file/object trong blob store nhưng tìm kiếm không thấy | Payload không có metadata hợp lệ hoặc chỉ mục có vấn đề | Truy vấn qua API, đối chiếu state, dùng công cụ sửa chữa chính thức nếu phù hợp |
| Maven tải dependency qua proxy bị lỗi, hosted vẫn chạy | Upstream, proxy cache, routing, quyền hoặc DNS | Network upstream, cấu hình proxy, cache/negative cache, log truy cập |
| Docker push thành công nhưng pull một số layer bị lỗi | Blob payload, quyền, storage hoặc đường đi reverse proxy | Kiểm tra manifest/digest, layer download, cấu hình Docker connector và log |
| Dung lượng không giảm nhiều sau cleanup | Chưa thu hồi vật lý hoặc còn tham chiếu dữ liệu | Chính sách cleanup, compact task, số liệu blob store và kế hoạch retention |
| Nexus khởi động lỗi sau nâng cấp | Phiên bản/cấu trúc DB, quyền file hoặc cấu hình | Đọc log migration, matrix hỗ trợ, hướng dẫn nâng cấp; không tự sửa schema |

Đây là **giả thuyết để khoanh vùng**, không phải chẩn đoán chắc chắn từ một dấu hiệu. Chẳng hạn HTTP 403 thường gợi ý quyền, còn lỗi 5xx có thể xuất phát từ application, DB, blob store hoặc proxy; phải đọc response, log và quan sát cùng thời điểm mới kết luận.

### Trình tự điều tra một lỗi upload CI

1. **Xác định request:** pipeline nào, repository nào, định dạng gì, artifact/version, timestamp và HTTP status.
2. **Ứng dụng:** Nexus có nhận request không, credential có quyền upload không, hosted repository có cho phép ghi không?
3. **Database:** có lỗi kết nối, ghi metadata, khoá hoặc quá tải trong log không?
4. **Blob store:** có đủ dung lượng và quyền ghi? Filesystem/object storage có lỗi, timeout hoặc đầy quota?
5. **Xác minh hậu quả:** nếu upload báo thành công, có thể tải lại artifact và đối chiếu checksum/digest không?
6. **Khôi phục có kiểm soát:** dùng API, tác vụ và quy trình được hỗ trợ; ghi nhận kết quả trước khi thay đổi dữ liệu.

Tương tự với lỗi pull, bắt đầu từ URL, quyền, HTTP status, rồi truy theo **repository → metadata asset → blob payload**. Tránh xóa cache hoặc compact như phản xạ đầu tiên khi chưa khoanh vùng nguyên nhân.

## 13. Những hiểu lầm cần tránh khi vận hành

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Nexus lưu tất cả vào database.” | DB chủ yếu lưu trạng thái/metadata; payload artifact thường nằm trong blob store. |
| “Có file trong blobs là package tự xuất hiện trong Nexus.” | Client tìm artifact qua metadata, repository và giao thức do Nexus quản lý. |
| “Mỗi repository là một thư mục riêng.” | Repository là cấu hình logic; nhiều repository có thể dùng chung blob store. |
| “Group là bản sao toàn bộ hosted và proxy.” | Group là endpoint tổng hợp, không mặc nhiên nhân đôi mọi payload. |
| “Sao lưu DB là đủ để khôi phục Nexus.” | Cần blob payload và cấu hình liên quan, đồng thời tính nhất quán giữa các phần. |
| “Đã xóa package thì ổ đĩa sẽ trống ngay.” | Có thể cần quy trình cleanup/compact phù hợp để thu hồi không gian vật lý. |
| “Có thể dùng chung volume để chạy nhiều Nexus node.” | Mô hình HA phải tuân thủ các yêu cầu được hỗ trợ về cluster, DB và storage. |
| “Object storage thì không cần backup.” | Độ bền storage không thay thế versioning, backup và khả năng phục hồi nhất quán với metadata. |

## 14. Bài thực hành nhận diện không làm thay đổi dữ liệu

Trong một Nexus thử nghiệm hoặc môi trường được cấp quyền xem, hãy tự trả lời:

1. Service đang chạy phiên bản nào? Dùng DB nhúng hay DB ngoài? Xác định thông tin đó ở đâu?
2. Có bao nhiêu repository **hosted**, **proxy** và **group**? Repository nào phục vụ Maven, npm và Docker?
3. Mỗi hosted/proxy repository đang tham chiếu blob store nào? Có những repository nào dùng chung storage backend?
4. Chọn một JAR hoặc npm tarball đã tồn tại. Phân biệt **component**, **asset**, đường download và **byte nội dung** trong blob store.
5. Với một Docker image, xác định registry/repository, tag và manifest digest. Vì sao không thể coi image là một file đơn?
6. Trong lịch bảo trì, cleanup và compact hoạt động khác nhau ra sao? Artifact nào phải giữ để rollback?
7. Nếu mất database nhưng filesystem blob vẫn còn, điều gì sẽ hỏng? Nếu chỉ mất blob store thì sao? Phương án restore đã được diễn tập chưa?

Không cần xem hoặc sửa trực tiếp cấu trúc DB để hoàn thành bài thực hành. Các câu hỏi có thể được trả lời từ cấu hình deployment, UI quản trị, REST API, log và các thao tác tải artifact được cấp quyền.

## 15. Tổng kết kiến trúc

Hãy lần theo một lượt Maven tải JAR, npm cài package hay Docker pull image: **ứng dụng Nexus** nhận yêu cầu và kiểm tra chính sách; **database** cung cấp nhận diện và tham chiếu metadata; **blob store** cung cấp byte payload được yêu cầu. Đối với proxy, ứng dụng còn có thể truy cập upstream và cache; đối với group, ứng dụng định tuyến sang repository thành viên.

Khi hiểu ba ranh giới đó, người vận hành có thể thiết kế quyền cho CI/CD, dự báo dung lượng, bảo vệ dữ liệu và điều tra lỗi có hệ thống. Nguyên tắc then chốt là **không tách rời metadata khỏi payload**: artifact thực sự sử dụng được khi Nexus vừa nhận diện đúng nó, vừa truy xuất được nội dung và phục vụ theo chính sách quyền truy cập.
