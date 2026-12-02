# Phân biệt repository, component, asset và blob trong Sonatype Nexus Repository

## 1. Vì sao bốn khái niệm này dễ bị nhầm?

Trong **Sonatype Nexus Repository**, người vận hành thường gặp bốn từ: **repository**, **component**, **asset** và **blob**. Chúng mô tả các tầng khác nhau của cùng một hệ thống quản lý gói: từ nơi client truy cập, cách Nexus nhóm nội dung theo định dạng, đến từng tệp được phục vụ và phần dữ liệu được lưu ở tầng storage.

Giả sử một pipeline CI/CD xây dựng dịch vụ Java `order-api` phiên bản `2.4.0` rồi publish lên Nexus. Trên giao diện bạn thấy repository `maven-releases`, component `com.example:order-api:2.4.0`, các asset như `order-api-2.4.0.jar` và `order-api-2.4.0.pom`. Nội dung nhị phân của những asset này được Nexus lưu dưới dạng **blob** trong một **blob store**. Các mức này liên kết với nhau nhưng không đồng nghĩa với nhau.

Một cách đặt câu hỏi giúp nhận diện nhanh:

- **Repository:** Client đọc/publish từ *kho logic nào*, với định dạng, URL và chính sách nào?
- **Component:** *Gói hoặc phiên bản logic nào* đang được Nexus quản lý?
- **Asset:** *Tệp/đối tượng có đường dẫn nào* được tải lên hoặc tải xuống?
- **Blob:** *Nội dung thực của đối tượng đó* được Nexus lưu ở tầng storage như thế nào?

Đây là bài thuộc phần **Kiến trúc và dữ liệu** của nội dung vận hành Nexus: phân biệt đúng các tầng là tiền đề để cấu hình hosted/proxy/group, tích hợp Maven, npm, Docker, áp dụng quyền truy cập, cleanup, backup và điều tra sự cố CI/CD.

## 2. Mô hình bốn tầng

| Khái niệm | Cấp độ | Đại diện cho điều gì? | Nhìn thấy/tra cứu qua đâu? |
| --- | --- | --- | --- |
| **Repository** | Không gian logic và endpoint phục vụ gói | Một kho có format, type, URL, cấu hình, quyền và chính sách | Danh sách repositories, URL registry/repository, REST API |
| **Component** | Thực thể gói theo mô hình của từng format | Một package hoặc một phiên bản artifact logic, có thể gồm nhiều asset | Danh sách components, tọa độ gói, REST API |
| **Asset** | Đối tượng nội dung trong repository | Một tệp hoặc đối tượng tải được, kèm path, kích thước, checksum và metadata | Danh sách assets, download URL, REST API |
| **Blob** | Nội dung lưu trữ vật lý/nền tảng | Các byte dữ liệu mà Nexus lưu trong blob store và liên kết với asset | Hệ thống storage/blob store, thông tin chẩn đoán của Nexus |

```mermaid
flowchart TD
    C[Client: Maven / npm / Docker / CI]
    C --> R[Repository: hosted hoặc proxy]
    R --> P[Component: một gói logic / phiên bản]
    P --> A1[Asset: .jar]
    P --> A2[Asset: .pom]
    P --> A3[Asset: -sources.jar]
    A1 --> B1[Blob: nội dung JAR]
    A2 --> B2[Blob: nội dung POM]
    A3 --> B3[Blob: nội dung source JAR]
    B1 --> S[(Blob store)]
    B2 --> S
    B3 --> S
    G[Group repository: endpoint đọc tổng hợp] -.->|Truy vấn thành viên| R
```

Sơ đồ diễn tả **quan hệ phổ biến**, không phải cam kết mọi format đều có đúng một cấu trúc cây như vậy. Có những asset không gắn với một component cụ thể, chẳng hạn một số tệp metadata ở cấp repository; cách Nexus biểu diễn component và asset thay đổi theo format. Group là lớp định tuyến/ghép nguồn đọc từ các member, không tự biến thành một bản sao vật lý của mọi asset trong các member.

**Blob** là đơn vị nội dung; **blob store** là nơi tập hợp và quản lý nhiều blob. Hai thuật ngữ này cần được phân biệt khi xem dung lượng, thao tác cleanup hoặc lập kế hoạch sao lưu.

## 3. Repository: ranh giới truy cập và chính sách

Repository là đối tượng cấu hình cấp cao mà client tương tác. Mỗi repository có **format** (chẳng hạn Maven 2, npm, Docker, raw) và **type** (hosted, proxy hoặc group). Những lựa chọn đó quyết định đường dẫn truy cập, hành vi đọc/ghi và cách gói được tổ chức.

### 3.1. Hosted, proxy và group

| Type | Chức năng | Có lưu nội dung tại Nexus? | Ví dụ sử dụng |
| --- | --- | --- | --- |
| **Hosted** | Nhận nội dung do tổ chức chủ động publish/upload và phục vụ nội dung đó | Có, trong blob store được cấu hình | CI publish JAR vào `maven-releases`; push image vào `docker-hosted` |
| **Proxy** | Truy cập upstream registry và cache nội dung/metadata phù hợp | Có thể có, đối với dữ liệu được proxy lưu cache | Maven resolve package từ Maven Central qua `maven-central-proxy` |
| **Group** | Cung cấp một endpoint đọc tổng hợp từ nhiều hosted/proxy member | Không phải kho lưu một bản sao độc lập của mọi member | Developer cấu hình `maven-public` để dùng cả gói nội bộ và công khai |

Không được suy ra rằng **một repository luôn chứa vật lý tất cả dữ liệu mà client đọc được từ URL của nó**. Chẳng hạn client đọc từ `maven-public` (group) nhưng nội dung được phục vụ bởi một hosted hoặc proxy member. Ngược lại, một proxy có thể đã lưu các blob được truy xuất từ upstream, trong khi một số package khác chưa được tải/cache.

Nexus cũng có thể cho **nhiều repository cùng sử dụng một blob store**. Vì thế, tên repository không phải tên thư mục trên đĩa, và xóa một repository không đồng nghĩa với việc ngay lập tức giải phóng lượng byte tương ứng trên thiết bị lưu trữ.

### 3.2. Repository quyết định quyền và vòng đời

Các câu hỏi vận hành thường đặt ở cấp repository:

- Repository nào nhận release và repository nào nhận snapshot?
- Tài khoản CI được publish vào hosted nào; developer và runtime có quyền đọc repository nào?
- Proxy lấy gói từ upstream nào, xử lý metadata và thời hạn cache ra sao?
- Cleanup policy, cấu hình lưu trữ và các giới hạn thành phần nào áp dụng cho từng kho?
- Client Maven, npm hoặc Docker phải dùng endpoint nào để resolve hoặc publish?

Trong thiết kế thông thường, **publish vào hosted thích hợp**, còn group chủ yếu giúp đơn giản hóa endpoint **đọc**. Quyền truy cập repository không thay thế cho kiểm soát danh tính và tính toàn vẹn của từng artifact.

## 4. Component: danh tính logic của một gói

**Component** là mô hình Nexus sử dụng để nhóm các asset có liên quan theo quy tắc của một package format. Với Maven, component thường tương ứng một bộ tọa độ `groupId:artifactId:version`. Nó không đơn thuần là một tệp hoặc một thư mục.

Ví dụ với một bản phát hành Maven:

```text
Repository: maven-releases (hosted, Maven 2)
  Component: com.example:order-api:2.4.0
    Asset: com/example/order-api/2.4.0/order-api-2.4.0.pom
    Asset: com/example/order-api/2.4.0/order-api-2.4.0.jar
    Asset: com/example/order-api/2.4.0/order-api-2.4.0-sources.jar  (nếu publish)
```

Các asset nêu trên có đường dẫn riêng và có thể được tải riêng, nhưng cùng biểu diễn các phần của một phiên bản logic `order-api:2.4.0`. Nếu tìm **component**, người vận hành thường muốn biết *phiên bản gói nào hiện có*; nếu tìm **asset**, họ thường cần biết *tệp nào đang hiện diện*.

Mô hình component **phụ thuộc format**:

- **Maven:** dựa trên tọa độ gói; JAR, POM, classifier như `sources` hoặc `javadoc` có thể là những asset của cùng component. Các tệp metadata Maven ở cấp khác không nhất thiết thuộc component đó.
- **npm:** package có tên (có thể có scope) và version; tarball cùng metadata liên quan được Nexus quản lý theo mô hình npm. Không được áp sơ đồ JAR/POM của Maven sang npm.
- **Docker/OCI:** tag, manifest, digest, layer và index có quan hệ riêng của registry. Cách Nexus tổ chức hoặc hiển thị chúng thành component/asset phụ thuộc format và phiên bản triển khai; **không đồng nhất mỗi layer với một component**.
- **Raw hoặc format khác:** cách nhóm asset có thể khác Maven/npm, thậm chí một số asset không có component đi kèm; hãy quan sát thông tin thực tế của repository và REST API.

**Lưu ý về phiên bản:** một component biểu diễn danh tính package theo format, còn nội dung asset có thể bị ảnh hưởng nếu hệ thống cho phép redeploy/overwrite. Với artifact release, cần policy và quy trình ngăn ghi đè ngoài ý muốn.

## 5. Asset: tệp hoặc đối tượng được Nexus phục vụ

**Asset** là đơn vị nội dung có đường dẫn trong một repository. Với Maven, `order-api-2.4.0.jar` và `order-api-2.4.0.pom` là **hai asset riêng** dù thuộc cùng component. Mỗi asset có metadata phục vụ tìm kiếm, tải xuống và kiểm chứng, chẳng hạn:

- **Repository và path:** vị trí logic của asset trong namespace của repository.
- **Download URL:** URL mà client hoặc người dùng có quyền có thể lấy nội dung.
- **Content type và kích thước:** nhận diện kiểu dữ liệu, hỗ trợ kiểm tra và tính toán dung lượng.
- **Checksum/hash:** ví dụ SHA-256 khi được Nexus cung cấp, giúp so sánh nội dung tải về.
- **Thời điểm tạo/cập nhật hoặc thông tin truy cập:** tùy format, phiên bản và API hiển thị.
- **Liên hệ với component:** tồn tại khi mô hình format có quan hệ tương ứng.

Vì **component là đơn vị logic** còn **asset là đối tượng cụ thể**, hai yêu cầu sau khác nhau:

1. “Có `com.example:order-api:2.4.0` trong Nexus chưa?” → kiểm tra **component** và các thuộc tính gói.
2. “Tệp `order-api-2.4.0-sources.jar` có được publish không?” → kiểm tra danh sách **asset** thuộc phiên bản đó.

Một file metadata, manifest hoặc checksum có thể được phục vụ như một asset tùy format và cách Nexus quản lý nội dung. Không nên mặc định mọi asset đều có đuôi `.jar`, `.tgz`, hoặc `.tar`, cũng không nên mặc định mỗi asset xuất hiện thành một component riêng.

## 6. Blob và blob store: dữ liệu thực được lưu ở đâu?

### 6.1. Blob là nội dung, blob store là nơi chứa

Khi Nexus tiếp nhận một asset, dữ liệu của asset được lưu ở tầng blob storage. Nexus quản lý **metadata** về repository, component, asset và các tham chiếu nội bộ bằng cơ chế lưu trữ metadata của hệ thống; phần **byte nội dung** nằm trong blob store được cấu hình cho repository lưu dữ liệu.

Blob store có thể dùng backend lưu trữ phù hợp với phiên bản/phiên bản cấp phép và cấu hình Nexus, ví dụ **file-based** hoặc object storage được hỗ trợ. Không nên suy rằng asset path trong URL chính là đường dẫn vật lý đến blob trên filesystem hay object key của bucket.

Ví dụ:

```text
URL logic của asset:
  https://nexus.example.org/repository/maven-releases/
      com/example/order-api/2.4.0/order-api-2.4.0.jar

Metadata Nexus:
  repository = maven-releases
  component  = com.example:order-api:2.4.0
  asset path = com/example/order-api/2.4.0/order-api-2.4.0.jar
  blob ref   = <tham chiếu nội bộ do Nexus quản lý>

Blob store:
  <nội dung nhị phân của JAR và dữ liệu quản lý lưu trữ tương ứng>
```

`blob ref` trong ví dụ chỉ mô tả quan hệ; đó không phải giá trị để người vận hành tự tạo. Cách tổ chức file/object và metadata nội bộ có thể thay đổi theo phiên bản và storage backend.

### 6.2. Vì sao không truy cập blob trực tiếp?

Client phải **đọc hoặc ghi qua endpoint và API được Nexus hỗ trợ**. Không tự đổi tên, di chuyển, sửa nội dung hay xóa blob trên đĩa/bucket theo cảm nhận từ tên artifact. Các hành động đó có thể làm mất đồng bộ giữa metadata và nội dung, dẫn đến asset xuất hiện trên giao diện nhưng không còn tải được, hoặc tạo dữ liệu khó phục hồi.

Blob còn có thể mang trạng thái được đánh dấu xóa hoặc nằm trong tiến trình bảo trì. Vì thế, số byte của blob store không nhất thiết giảm ngay khi xóa một component hoặc asset. Cơ chế cleanup, xóa logic, thu hồi/compact và giải phóng dung lượng phụ thuộc loại blob store cùng tác vụ bảo trì của phiên bản Nexus đang vận hành.

### 6.3. Không đồng nhất checksum, component ID và blob ID

Ba loại định danh phục vụ mục đích khác nhau:

| Dữ liệu | Dùng để làm gì? | Điều không nên suy ra |
| --- | --- | --- |
| Tọa độ component (`group:name:version`, v.v.) | Xác định gói logic | Không khẳng định duy nhất một file nội dung |
| Asset path và checksum | Tìm/tải tệp và kiểm chứng byte | Không phải đường dẫn vật lý của blob store |
| Blob reference/ID nội bộ | Giúp Nexus liên kết metadata với nội dung lưu trữ | Không phải định danh công khai bền vững để CI/CD tham chiếu |

Khi triển khai ứng dụng, hãy dùng định danh artifact được hỗ trợ như Maven coordinates, npm package/version hoặc Docker image digest; khi điều tra lỗi ở tầng storage, dùng công cụ chẩn đoán và quy trình vận hành của Nexus.

## 7. Hai luồng xử lý dữ liệu điển hình

### 7.1. CI publish một artifact nội bộ

```mermaid
sequenceDiagram
    participant CI as CI/CD pipeline
    participant NX as Nexus hosted repository
    participant MD as Metadata Nexus
    participant BS as Blob store
    CI->>NX: Upload order-api-2.4.0.jar / POM
    NX->>BS: Lưu nội dung byte
    NX->>MD: Ghi/đối soát component, asset, tham chiếu blob
    NX-->>CI: Kết quả publish theo giao thức định dạng
    Note over CI,BS: Minh họa logic, không mô tả thứ tự transaction nội bộ
```

Pipeline publish qua Maven Deploy Plugin, npm publish hoặc Docker push tùy format. Nexus xác thực và kiểm tra quyền theo repository, thực thi các chính sách áp dụng rồi lưu nội dung và metadata. Một component có thể được hình thành từ nhiều asset. Trình tự ghi chính xác là chi tiết triển khai của Nexus; sơ đồ chỉ biểu diễn trách nhiệm các tầng.

Sau đó client đọc lại artifact qua repository URL. CI nên lưu **commit SHA, build ID, version và checksum/digest** để truy vết đúng bản phát hành, nhưng các thông tin đó có vai trò riêng, không thay thế metadata nội bộ của Nexus.

### 7.2. Client tải dependency thông qua proxy và group

```mermaid
flowchart LR
    M[Maven client] --> G[maven-public: group]
    G --> H[maven-releases: hosted]
    G --> P[maven-central-proxy: proxy]
    P -->|Chỉ khi cần| U[Maven Central: upstream]
    H --> A[(Blob store nội bộ)]
    P --> A
```

Khi client yêu cầu dependency từ `maven-public`, Nexus tìm nội dung qua các member theo quy tắc group. Hosted có thể phục vụ gói nội bộ; proxy có thể phục vụ bản đã cache hoặc liên hệ upstream theo cấu hình, sau đó lưu dữ liệu cần thiết để phục vụ các yêu cầu tiếp theo.

**Điểm quan trọng:** client nhìn thấy **endpoint group**, trong khi asset thực tế được quản lý bởi **repository thành viên** và dữ liệu cache có thể nằm trong blob store của proxy. Mũi tên cùng trỏ vào một blob store trong hình chỉ là ví dụ cấu hình dùng chung; hosted và proxy có thể dùng blob store khác nhau.

## 8. Ví dụ đối chiếu Maven, npm và Docker

| Nội dung cần xác định | Maven | npm | Docker/OCI |
| --- | --- | --- | --- |
| Repository | `maven-releases` hoặc `maven-public` | `npm-hosted` hoặc `npm-group` | `docker-hosted` hoặc `docker-group` |
| Component ở mức logic | `com.example:order-api:2.4.0` | `@example/ui-kit@1.8.0` | Image/manifest được Nexus biểu diễn theo quy tắc Docker của phiên bản tương ứng |
| Asset tiêu biểu | `.jar`, `.pom`, `-sources.jar` | Tarball package, dữ liệu metadata được phục vụ qua registry | Manifest, layer và các đối tượng registry liên quan |
| Blob | Byte nội dung của từng asset được lưu | Byte nội dung package/metadata được lưu | Byte nội dung manifest/layer được lưu |
| Cách client truy cập | Maven repository URL | npm registry URL | Docker registry endpoint và image reference |

Với Docker, image **tag** như `checkout-api:2.4.0` là tham chiếu tiện dùng nhưng có thể thay đổi; **digest** nhận diện nội dung manifest. Một manifest có thể liên hệ nhiều layer, và các layer có thể được dùng chung giữa image. Không diễn giải số lượng component hoặc asset trên giao diện thành số lượng image/layer thực tế nếu chưa kiểm tra cách Nexus phiên bản đó biểu diễn Docker registry.

Với Maven, sự hiện diện của component **không tự bảo đảm đủ mọi asset kỳ vọng**. Một bản publish có thể thiếu `-sources.jar` hoặc POM phù hợp. Vì vậy kiểm tra release thường phải xác minh cả component và asset thực tế.

## 9. Quan sát bằng giao diện và REST API

Với tài khoản có quyền thích hợp, người vận hành có thể kiểm tra danh sách repository và duyệt nội dung trên giao diện quản trị Nexus. Để tự động kiểm tra, REST API của Nexus Repository 3 cung cấp các endpoint ở mức component và asset; ví dụ minh họa:

```http
GET /service/rest/v1/components?repository=maven-releases
GET /service/rest/v1/assets?repository=maven-releases
```

Phản hồi thường có danh sách `items` và có thể có `continuationToken` để lấy trang tiếp theo. Tùy endpoint và định dạng, một component có thể có các thuộc tính như `group`, `name`, `version` và danh sách asset; asset có thể cung cấp `path`, `downloadUrl`, `checksum`, `fileSize`, `contentType` hoặc trường bổ sung. Không nên giả định mọi trường luôn tồn tại hoặc JSON được giữ nguyên giữa các bản Nexus.

Ví dụ giả lập rút gọn, **không phải dữ liệu từ hệ thống thật**:

```json
{
  "items": [
    {
      "repository": "maven-releases",
      "group": "com.example",
      "name": "order-api",
      "version": "2.4.0",
      "assets": [
        {
          "path": "com/example/order-api/2.4.0/order-api-2.4.0.jar",
          "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/example/order-api/2.4.0/order-api-2.4.0.jar"
        },
        {
          "path": "com/example/order-api/2.4.0/order-api-2.4.0.pom",
          "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/example/order-api/2.4.0/order-api-2.4.0.pom"
        }
      ]
    }
  ],
  "continuationToken": null
}
```

Không nên coi `id` trả về trong REST API là ID blob hay tự ghép URL đến blob store từ `path`. Chỉ dùng các trường và API đúng mục đích được hệ thống hỗ trợ. Danh sách blob store và các tác vụ bảo trì thường đòi hỏi quyền quản trị cao hơn quyền đọc component/asset.

## 10. Tác động tới quyền truy cập, cleanup và backup

### 10.1. Quyền và endpoint

Một tài khoản CI được quyền **publish** vào hosted có thể tạo các asset/component mới. Một tài khoản deploy chỉ cần **read** đúng repository có artifact đã được phê duyệt. Quyền đọc group có thể cho phép truy cập nội dung từ các member mà group cung cấp theo cơ chế quyền hiệu lực của Nexus; không nên suy ra nhóm quyền từ mỗi đường dẫn blob nội bộ.

Tổ chức nên phân biệt quyền xem metadata, tải asset, upload/push, xóa component/asset và quản trị repository/blob store. Việc cấp quyền tối thiểu giảm nguy cơ xóa nhầm artifact hoặc thay đổi cấu hình lưu trữ.

### 10.2. Cleanup, retention và không gian đĩa

Trong quá trình bảo trì, các thao tác có ý nghĩa khác nhau:

1. **Xác định nội dung cần giữ** theo phiên bản release, snapshot, yêu cầu rollback và tính pháp lý/vận hành.
2. **Áp dụng cleanup policy** phù hợp ở cấp repository, dựa vào các tiêu chí được phiên bản Nexus hỗ trợ.
3. **Xóa component/asset theo cơ chế Nexus hỗ trợ**, để metadata và nội dung được cập nhật nhất quán.
4. **Theo dõi tác vụ thu hồi dung lượng/compact blob store** nếu phù hợp backend và phiên bản; dung lượng vật lý có thể chưa giảm ngay sau khi xóa logic.

Lưu ý: xóa component có thể ảnh hưởng **nhiều asset**, không chỉ một file. Nếu chỉ muốn điều tra sự hiện diện của một tệp, hãy tra asset trước khi thực hiện thao tác xóa. Với proxy, cache có thể được tái tạo từ upstream khi khả dụng; với hosted release nội bộ, artifact đã xóa có thể **không thể tái tạo đúng byte** nếu pipeline, dependency hoặc môi trường cũ không còn.

### 10.3. Backup và khôi phục

Một bản sao của thư mục hoặc bucket blob store **không đủ** để bảo đảm khôi phục Nexus, vì component/asset và quan hệ tham chiếu tới blob còn được quản lý trong metadata/database. Kế hoạch backup phải bảo đảm **tính nhất quán giữa metadata của Nexus và blob store**, đồng thời bao gồm cấu hình và dữ liệu cần thiết theo tài liệu của đúng phiên bản và deployment backend đang sử dụng.

Quy trình khôi phục nên được thử trên môi trường kiểm tra: xác nhận repository hiển thị đúng, tìm thấy component, tải được asset và kiểm chứng checksum/digest. Không kiểm thử việc khôi phục chỉ bằng cách quan sát tổng số byte của blob store.

## 11. Chẩn đoán sự cố theo đúng tầng

| Hiện tượng | Tầng cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| Client báo sai endpoint, 401/403 hoặc không truy cập được kho | Repository và quyền | Kiểm tra URL, format, group member, auth, permission, cấu hình connector |
| Không thấy package/version mong đợi | Component | Kiểm tra tên, version, scope/group, repository đích publish và kết quả CI |
| Thấy version nhưng thiếu file cần tải | Asset | Duyệt danh sách assets; kiểm tra file đã được publish và path chính xác chưa |
| Download asset lỗi trong khi metadata vẫn hiển thị | Asset ↔ blob/storage | Kiểm tra log Nexus, trạng thái blob store, quyền storage và tính toàn vẹn; không sửa file thủ công |
| Proxy không thấy dependency mới hoặc trả metadata cũ | Proxy repository/cache | Kiểm tra upstream, TTL/cache policy, kết nối mạng, cấu hình group và log |
| Xóa gói nhưng dung lượng blob store chưa giảm | Blob store/bảo trì | Kiểm tra cơ chế logical deletion, compaction và lịch tác vụ phù hợp |
| Cần rollback một release | Repository hosted, component, asset | Xác minh phiên bản và đủ asset, quyền đọc, checksum/digest, retention/backup |

Một quy trình điều tra hiệu quả nên đi theo thứ tự: **URL và quyền repository → danh tính component → asset cụ thể → tình trạng blob/storage**. Tránh bắt đầu bằng thao tác xóa cache hoặc blob vì các bước đó có thể làm mất dữ liệu chẩn đoán hoặc phá vỡ dữ liệu vẫn còn được tham chiếu.

## 12. Tình huống thực hành

### Tình huống 1: Một phiên bản có ba tệp

`maven-releases` chứa `order-api-2.4.0.jar`, `order-api-2.4.0.pom` và `order-api-2.4.0-sources.jar`, cùng tọa độ `com.example:order-api:2.4.0`.

**Câu hỏi:** Có mấy repository, component, asset và blob?

**Gợi ý đáp án:** Trong phạm vi ví dụ, **một repository**, **một component** và **ba asset**. Mỗi asset có nội dung được Nexus lưu ở tầng blob store, nhưng không thể suy luận cứng số blob vật lý hay đối tượng backend chỉ từ ba đường dẫn nếu chưa biết triển khai và trạng thái lưu trữ thực tế. Điều cần nhớ là ba tệp không trở thành ba component chỉ vì có ba file.

### Tình huống 2: Một group phục vụ Maven Central

Client cấu hình `maven-public` và tải `org.slf4j:slf4j-api` qua một proxy member chưa từng cache gói này.

**Câu hỏi:** Group có tạo một bản sao của asset trong blob store riêng của group không?

**Đáp án:** Group tổng hợp nguồn đọc; proxy member có thể truy xuất upstream và lưu cache theo cấu hình của nó. Không mặc định group có thêm một bản sao vật lý riêng.

### Tình huống 3: Xóa bản snapshot nhưng đĩa vẫn đầy

Người vận hành xóa một số snapshot trên giao diện nhưng dung lượng thiết bị chưa giảm tương ứng.

**Câu hỏi:** Có nên mở thư mục blob store và xóa trực tiếp các file lớn?

**Đáp án:** Không. Cần kiểm tra trạng thái cleanup, xóa logic và cơ chế thu hồi dung lượng của blob store trong phiên bản Nexus đang chạy. Thao tác ở tầng filesystem hoặc bucket mà bỏ qua metadata có thể làm hỏng kho.

### Tình huống 4: API trả component nhưng thiếu classifier

CI công bố component `com.example:order-api:2.4.0`, nhưng quy trình tiêu thụ yêu cầu thêm `order-api-2.4.0-sources.jar`.

**Câu hỏi:** Kiểm tra component có tồn tại đã đủ chưa?

**Đáp án:** Chưa. Cần tra danh sách asset của component/version và xác minh đúng đường dẫn classifier, checksum và quyền tải. Sự tồn tại của component không chứng minh đủ mọi file mà consumer cần.

## 13. Ghi nhớ

**Repository** xác định nơi truy cập và chính sách; **component** xác định gói logic theo format; **asset** là tệp/đối tượng cụ thể được Nexus phục vụ; **blob** là nội dung được lưu trong **blob store**. Trong Nexus, metadata và nội dung cùng phối hợp để client tải đúng artifact, nhưng chúng không phải cùng một loại dữ liệu.

Khi vận hành chuỗi build và phát hành, dùng repository để thiết kế endpoint/quyền/retention, component để truy vấn package-version, asset để kiểm tra tệp và checksum, và blob store để quản lý dung lượng, sao lưu, phục hồi. Hiểu rõ ranh giới này giúp tránh nhầm lẫn giữa cấu trúc gói, nội dung file, cache của proxy và lưu trữ vật lý của Nexus.
