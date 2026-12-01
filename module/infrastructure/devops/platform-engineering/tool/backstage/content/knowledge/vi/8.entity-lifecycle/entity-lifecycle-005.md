# Phân biệt hủy đăng ký location với xóa dữ liệu entity

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Vòng đời entity  
> **Mục tiêu:** Hiểu cách Software Catalog tiếp nhận và duy trì entity từ nguồn dữ liệu có thẩm quyền; lựa chọn đúng thao tác khi cần ngừng theo dõi một location, loại bỏ entity khỏi Catalog hoặc xóa định nghĩa khỏi repository trong hệ sinh thái Backstage.

## 1. Vì sao cần phân biệt hai thao tác?

Trong Backstage, entity hiển thị ở Software Catalog thường được tạo từ một nguồn dữ liệu bên ngoài: file YAML trong Git, một Location đã đăng ký, cấu hình tĩnh trong app-config.yaml, hoặc một entity provider tích hợp với GitHub, LDAP và hệ thống khác. Catalog liên tục đồng bộ dữ liệu từ những nguồn này để tạo ra biểu diễn entity đã được xử lý và có thể truy vấn.

Khi một component không còn cần xuất hiện trong Catalog, cần xác định mục tiêu thực sự:

1. Có cần ngừng theo dõi **location** đang đưa dữ liệu vào Catalog không?
2. Có cần loại bỏ một **entity record** khỏi dữ liệu Catalog không?
3. Có cần xóa **định nghĩa nguồn** như catalog-info.yaml, repository hoặc tài nguyên thật ở hệ thống khác không?

Ba hành động này tác động đến các lớp khác nhau. Hủy đăng ký location thay đổi đăng ký nguồn dữ liệu trong Catalog. Xóa entity loại bỏ một entity record khỏi Catalog. Xóa file định nghĩa tác động tới source of truth trong Git. Xóa repository, database hoặc workload là một thay đổi ở hệ thống ngoài Catalog và cần quy trình riêng.

Một thao tác xóa trực tiếp trên entity đang được nguồn khác duy trì thường không bền vững: vòng xử lý tiếp theo có thể đưa entity trở lại. Ngược lại, hủy đăng ký một location gốc có thể loại bỏ nhiều entity con hơn dự kiến nếu tất cả chúng chỉ được sinh ra từ location đó.

## 2. Mô hình vòng đời entity trong Software Catalog

Catalog có thể được hiểu là một **bản chiếu được cập nhật liên tục** từ các nguồn dữ liệu có thẩm quyền. Nó không phải nơi lưu bản gốc duy nhất của mọi metadata.

Luồng xử lý khái quát:

~~~mermaid
flowchart TD
  Source["Nguồn có thẩm quyền<br/>Git / app-config / hệ thống ngoài"]
  Location["Location hoặc Entity Provider"]
  Ingest["Ingestion<br/>tiếp nhận dữ liệu thô"]
  Process["Processing<br/>validate, transform,<br/>emit entity và relation"]
  Stitch["Stitching<br/>ghép entity cuối cùng"]
  Catalog[("Catalog database")]
  API["Catalog REST API"]
  UI["Catalog UI / Plugin"]

  Source --> Location
  Location --> Ingest
  Ingest --> Process
  Process --> Stitch
  Stitch --> Catalog
  Catalog --> API
  API --> UI
~~~

Ba giai đoạn chính:

- **Ingestion:** entity provider đưa dữ liệu thô vào Catalog. Provider quản lý tập entity mà chính provider đã phát ra.
- **Processing:** policy và processor kiểm tra, chuẩn hóa, biến đổi entity, phát sinh relation hoặc entity con, đồng thời ghi nhận lỗi xử lý.
- **Stitching:** kết hợp entity đã xử lý với relation và trạng thái lỗi để tạo entity cuối cùng mà Catalog API trả về.

Một entity chỉ xuất hiện trong API sau khi đã đi qua các giai đoạn xử lý và stitching. Khi file nguồn thay đổi, Catalog xử lý lại để cập nhật bản ghi. Khi nguồn bị gỡ, provider hoặc graph xử lý entity quyết định dữ liệu nào còn được giữ.

### 2.1. Location, Location entity và entity được mô tả

Các khái niệm này có liên hệ nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Location registration | Đăng ký một địa chỉ nguồn để Catalog tiếp nhận | URL tới catalog-info.yaml trong Git |
| Location entity | Entity kind Location mô tả một hoặc nhiều target | File Location có spec.targets |
| Component/API/Resource entity | Entity phần mềm hoặc tài nguyên được mô tả | component:default/payments-api |
| Source of truth | Nơi định nghĩa gốc được duy trì | File YAML trong repository hoặc hệ thống nguồn |
| Catalog record | Bản ghi đã được Catalog ingest, xử lý và stitch | Entity trả về từ Catalog API |

Một URL được đăng ký có thể tạo một Location gốc, sau đó Location entity có thể trỏ tới nhiều file chứa Component, API hoặc Resource. Mỗi entity lại có thể dẫn tới entity khác thông qua processor hoặc graph xử lý.

~~~mermaid
flowchart TD
  Registered["Location registration<br/>URL gốc"]
  Root["Location entity"]
  A["Component<br/>payments-api"]
  B["Component<br/>identity-service"]
  C["API<br/>payments-api"]
  Registered --> Root
  Root --> A
  Root --> B
  A --> C
~~~

Các mũi tên trên mô tả quan hệ nguồn phát sinh entity trong pipeline, không phải quan hệ nghiệp vụ dependsOn giữa các component. Graph nguồn này được Catalog dùng để nhận biết entity nào còn được một parent duy trì.

## 3. Hủy đăng ký location (unregister location)

Hủy đăng ký location là loại bỏ một location registration khỏi Catalog. Thao tác này thường phù hợp khi tổ chức không còn muốn Catalog theo dõi một URL hoặc một cây dữ liệu được đưa vào từ location đó.

Ví dụ: một nhóm đã đăng ký URL tới file catalog-info.yaml trong repository legacy-checkout. Sau khi chuyển ownership sang một hệ thống Catalog provider khác, nhóm muốn ngừng đăng ký URL cũ. Họ có thể unregister location khỏi Catalog.

Điều xảy ra:

- Location registration bị loại bỏ khỏi Catalog.
- Các entity được provider đưa vào từ location đó được xem xét để xóa.
- Entity con chỉ bị xóa nếu sau khi gỡ root, chúng không còn parent/source khác duy trì.
- File catalog-info.yaml trong Git vẫn còn nguyên nếu người dùng không xóa file riêng.
- Repository, source code, TechDocs source và tài nguyên hạ tầng không bị xóa bởi thao tác unregister.

### 3.1. Một location có thể tạo nhiều entity

Ví dụ repository có cấu trúc:

~~~text
commerce-platform/
├── catalog-info.yaml
├── payments/
│   └── catalog-info.yaml
├── identity/
│   └── catalog-info.yaml
└── apis/
    ├── payments-api.yaml
    └── identity-api.yaml
~~~

File gốc có thể khai báo một Location trỏ tới các file con:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: commerce-platform-catalog
spec:
  type: url
  targets:
    - ./payments/catalog-info.yaml
    - ./identity/catalog-info.yaml
    - ./apis/payments-api.yaml
    - ./apis/identity-api.yaml
~~~

Khi đăng ký location gốc, Catalog có thể ingest Location entity và các entity được tham chiếu. Nếu người vận hành unregister root location, cả nhóm entity do root đó phát sinh có thể bị xóa khỏi Catalog nếu không còn root khác giữ chúng.

Đây là lý do cần xem location như một **điểm vào của cây dữ liệu**, không chỉ là một URL đơn lẻ.

### 3.2. Một entity có thể được nhiều nguồn cùng tham chiếu

Graph nguồn của Catalog có thể có nhiều parent trỏ tới cùng một entity. Ví dụ identity-api được tham chiếu từ hai location khác nhau.

~~~mermaid
flowchart TD
  L1["Location A"] --> A["Component payments-api"]
  L1 --> API["API identity-api"]
  L2["Location B"] --> B["Component identity-service"]
  L2 --> API
~~~

Nếu chỉ unregister Location A, entity identity-api vẫn có thể được giữ lại vì Location B còn duy trì nó. Catalog chỉ xóa entity khi không còn parent/source khác giữ entity đó.

Trước khi unregister một location, hãy xác định các entity con, các location liên quan và khả năng chia sẻ entity giữa nhiều nguồn. Đừng suy luận phạm vi xóa chỉ từ một trang entity.

### 3.3. Location khai báo tĩnh trong app-config

Không phải location nào cũng được quản lý qua Locations API. Ví dụ:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://git.example.com/platform/payments/blob/main/catalog-info.yaml
~~~

Các location được khai báo tĩnh trong app-config.yaml không thể bị xóa bằng Locations API. Muốn ngừng theo dõi chúng, cần sửa cấu hình nguồn, bỏ entry tương ứng rồi triển khai lại Backstage theo quy trình cấu hình của tổ chức.

Điều này khác với location do người dùng đăng ký qua Catalog UI hoặc API. Hãy xác định nguồn quản lý location trước khi tìm cách unregister.

## 4. Xóa entity trực tiếp khỏi Catalog

Catalog REST API có endpoint xóa entity theo metadata.uid:

~~~http
DELETE /api/catalog/entities/by-uid/{uid}
~~~

Endpoint này xóa một entity record theo UID nội bộ của Catalog. Tài liệu Backstage khuyến nghị thao tác này cho entity đã orphan, tức không còn được parent/source duy trì.

**Không nên dùng explicit delete để loại bỏ entity đang được một location hoặc provider cập nhật liên tục.** Nếu nguồn vẫn còn và tiếp tục phát entity đó, Catalog có thể ingest và xử lý lại; entity sẽ xuất hiện trở lại.

Ví dụ:

1. payments-api vẫn được đăng ký từ URL tới catalog-info.yaml trong Git.
2. Người vận hành gọi DELETE /entities/by-uid/{uid}.
3. Entity bị xóa khỏi Catalog ở thời điểm đó.
4. Location vẫn tồn tại và tiếp tục cung cấp file.
5. Vòng xử lý tiếp theo có thể tạo lại payments-api.

Đây là hành vi dễ gây nhầm lẫn khi người vận hành mong rằng xóa một record sẽ khiến entity biến mất vĩnh viễn.

### 4.1. UID khác entity reference

Hai định danh thường gặp:

| Định danh | Ví dụ | Dùng để |
| --- | --- | --- |
| Entity reference | component:default/payments-api | Xác định entity theo kind, namespace và name |
| metadata.uid | UUID do Catalog gán | Nhận diện entity record trong Catalog API, gồm thao tác DELETE by UID |

Không lấy metadata.name hoặc entity reference thay cho UID trong endpoint DELETE /entities/by-uid/{uid}. Trước khi gọi endpoint, đọc entity qua Catalog API để lấy chính xác metadata.uid.

API trả 204 No Content cho thao tác delete theo UID, kể cả khi UID đó không tồn tại. Vì vậy, status 204 chỉ cho biết request được xử lý theo hợp đồng endpoint; muốn xác nhận entity đã biến mất, hãy query lại Catalog sau khi thao tác.

### 4.2. Khi nào explicit delete phù hợp?

Explicit delete thường phù hợp với:

- Entity đã orphan và cần dọn khỏi Catalog.
- Entity do processor tạo ra nhưng nguồn phát sinh đã ngừng phát entity.
- Entity không còn parent nào tham chiếu và cần được loại bỏ sau khi đã xác minh.
- Một record tồn dư cần được dọn theo quy trình quản trị Catalog.

Nếu entity vẫn có parent, hãy sửa nguồn hoặc gỡ parent/reference trước. Sau đó đợi Catalog xử lý để entity chuyển sang trạng thái orphan hoặc bị loại bỏ theo policy, rồi mới explicit delete nếu cần.

## 5. Orphan entity là gì?

Một entity trở thành orphan khi Catalog không còn thấy quan hệ nguồn từ parent đã phát sinh nó và không còn parent nào khác duy trì entity.

Ví dụ:

- Location A trỏ tới payments-api.
- Người quản lý xóa dòng target của payments-api khỏi Location A.
- Sau khi Catalog xử lý lại Location A, cạnh nguồn tới payments-api bị loại bỏ.
- Nếu không có location/provider khác tham chiếu payments-api, entity trở thành orphan.

Catalog gắn annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
~~~

Orphan entity không nhất thiết bị xóa ngay tại thời điểm mất parent. Catalog có thể giữ entity cho tới khi explicit delete, tự động cleanup theo cấu hình, hoặc entity được một parent khác tham chiếu trở lại.

### 5.1. Chính sách orphanStrategy

Cấu hình mặc định của Catalog tự động xóa entity orphan. Nếu muốn giữ chúng để điều tra hoặc xử lý thủ công, có thể cấu hình:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

Với cấu hình keep, entity orphan vẫn tồn tại và có thể được hiển thị với dấu hiệu orphan để người vận hành xử lý. Chính sách này có thể hữu ích trong giai đoạn chuyển đổi nguồn hoặc khi cần điều tra metadata mất liên kết.

Không nên giữ orphan vô thời hạn mà không có quy trình review. Entity cũ có thể làm Catalog hiển thị thông tin không còn đúng, gây nhầm lẫn về owner hoặc dependency.

### 5.2. Orphan và lỗi đọc nguồn là hai trạng thái khác nhau

Nếu file nguồn bị xóa, URL không truy cập được hoặc YAML bị lỗi cú pháp, Catalog có thể ghi nhận lỗi xử lý. Đây không nhất thiết là orphaning.

| Tình huống | Ý nghĩa | Hành động |
| --- | --- | --- |
| Parent không còn emit entity con | Quan hệ nguồn bị cắt; entity có thể orphan | Kiểm tra parent và policy orphan |
| File nguồn không đọc được | Lỗi ingestion/processing; Catalog có thể giữ trạng thái entity trước đó và báo lỗi | Kiểm tra URL, quyền truy cập, Git integration và cú pháp |
| Entity được provider phát rồi provider báo xóa | Provider phát sự kiện xóa entity khỏi bucket của nó | Xác định provider và phạm vi entity con bị ảnh hưởng |
| Entity bị xóa trực tiếp nhưng nguồn còn tồn tại | Catalog có thể tái tạo entity ở vòng xử lý tiếp theo | Xử lý location/source trước |

Không dùng thao tác xóa entity để che một lỗi truy cập Git hoặc lỗi parse YAML. Sửa lỗi nguồn để Catalog có thể đồng bộ lại dữ liệu đúng.

## 6. Entity provider và processor ảnh hưởng đến xóa như thế nào?

Backstage phân biệt hai cơ chế mở rộng quan trọng:

- **Entity provider** tiếp nhận entity từ nguồn ngoài và quản lý một tập entity riêng. Khi provider phát sự kiện loại bỏ entity khỏi tập của nó, Catalog thực hiện eager deletion đối với entity đó và dữ liệu phụ trợ do quá trình xử lý phát sinh, nếu không còn parent khác giữ chúng.
- **Processor** xử lý entity đã ingest, có thể biến đổi entity, phát relation hoặc phát entity con. Processor không trực tiếp chịu trách nhiệm xóa/unregister entity; khi parent không còn phát entity con, Catalog có thể đánh dấu entity con orphan.

Một số nguồn thường gặp:

| Nguồn | Cơ chế phổ biến | Điều cần kiểm tra khi gỡ |
| --- | --- | --- |
| URL đăng ký thủ công | Location provider | Location ID, cây entity con và nguồn khác cùng tham chiếu |
| catalog.locations trong app-config | Static location provider | Xóa entry trong config và triển khai lại |
| GitHub/GitLab discovery | Entity provider của integration | Provider identity, cấu hình discovery và phạm vi bucket |
| LDAP/SCIM hoặc org discovery | Provider/processor tùy tích hợp | Nguồn danh tính, membership và chính sách orphan |
| Custom processor | Processing pipeline | Parent/child edges, entity được emit và orphan strategy |

Nếu một entity provider trước đây đã cung cấp entity nhưng sau đó bị bỏ khỏi cấu hình, Catalog có chính sách tự động loại bỏ entity do provider đó quản lý. Có thể cấu hình orphanProviderStrategy: keep nếu cần giữ các entity đó trong Catalog trong thời gian chuyển đổi:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

orphanProviderStrategy áp dụng cho entity thuộc provider không còn được cấu hình. Nó khác orphanStrategy, vốn áp dụng cho entity orphan do mất quan hệ parent trong processing graph. Hai cấu hình này không thay thế lẫn nhau.

## 7. So sánh các thao tác và chọn đúng cách

| Mục tiêu | Thao tác phù hợp | Kết quả trong Catalog | Nguồn bên ngoài |
| --- | --- | --- | --- |
| Ngừng theo dõi một URL đã đăng ký thủ công | Unregister location | Location registration bị gỡ; entity chỉ có root này duy trì có thể bị xóa | File Git vẫn còn |
| Ngừng theo dõi URL tĩnh trong app-config | Sửa catalog.locations, triển khai lại | Static location không còn được cung cấp | File Git vẫn còn |
| Xóa một entity orphan | Explicit delete theo UID | Entity record bị xóa khỏi Catalog | File nguồn đã được xử lý riêng |
| Xóa một component khỏi source of truth | Xóa/sửa descriptor trong Git, cập nhật Location nếu cần | Catalog xử lý lại; entity có thể orphan hoặc bị xóa tùy nguồn/policy | File định nghĩa bị xóa hoặc thay đổi |
| Xóa repository Git | Dùng Git provider hoặc quy trình quản lý repository | Catalog sẽ nhận thay đổi nguồn theo cơ chế ingest/provider | Repository và nội dung bị xóa theo quyền Git |
| Xóa database hoặc workload thật | Quy trình của cloud/Kubernetes/database | Catalog không tự xóa tài nguyên runtime | Tài nguyên thật bị xóa ở hệ thống tương ứng |
| Làm mới entity sau khi nguồn thay đổi | Refresh entity | Catalog được yêu cầu xử lý lại entity | Không xóa location hay file |

Cần ghi nhớ rằng "xóa khỏi Catalog" không đồng nghĩa "xóa khỏi Git", và "xóa khỏi Git" cũng không đồng nghĩa "xóa tài nguyên đang chạy". Catalog quản lý metadata và quan hệ; vòng đời hạ tầng vẫn thuộc hệ thống triển khai và vận hành tương ứng.

## 8. Kiểm tra location và entity trước khi thao tác

Trước khi unregister hoặc delete, hãy thu thập tối thiểu các thông tin sau:

1. Entity reference: kind:namespace/name.
2. metadata.uid của entity nếu cần explicit delete.
3. Location registration đang cung cấp entity.
4. Loại location: URL, file hoặc nguồn do provider quản lý.
5. Parent entity và các entity con được phát sinh từ location.
6. Các location/provider khác có thể cùng cung cấp hoặc tham chiếu entity.
7. Source of truth của file descriptor và owner chịu trách nhiệm.
8. Tác động tới Catalog UI, plugin, TechDocs và workflow liên quan.

### 8.1. Liệt kê location

Catalog API hỗ trợ:

~~~http
GET /api/catalog/locations
~~~

Response chứa thông tin location như id, target và type. id là định danh dùng khi gọi DELETE /locations/{id}.

Để tìm location liên quan tới một entity cụ thể, API có endpoint theo entity reference:

~~~http
GET /api/catalog/locations/by-entity/{kind}/{namespace}/{name}
~~~

Ví dụ:

~~~http
GET /api/catalog/locations/by-entity/component/default/payments-api
~~~

Đường dẫn thực tế có thể khác theo backend.baseUrl và cấu hình triển khai. Các endpoint cần quyền truy cập phù hợp; trong môi trường có permission framework, caller phải được cấp quyền cho hành động tương ứng.

### 8.2. Đọc entity và UID

Có thể lấy entity theo UID:

~~~http
GET /api/catalog/entities/by-uid/{uid}
~~~

Hoặc theo entity reference:

~~~http
GET /api/catalog/entities/by-name/component/default/payments-api
~~~

Đọc response để kiểm tra:

- metadata.uid;
- metadata.name, metadata.namespace, kind;
- metadata.annotations, đặc biệt backstage.io/orphan;
- relations;
- thông tin nguồn/processing status nếu có trong entity response hoặc UI.

Nếu đang xác định một entity có orphan hay không, có thể truy vấn:

~~~http
GET /api/catalog/entities/by-query?filter=metadata.annotations.backstage.io/orphan=true
~~~

Không dựa riêng vào việc entity còn hiển thị trong UI để kết luận nó vẫn được nguồn duy trì. Hãy kiểm tra annotation, ancestry/location và trạng thái xử lý.

## 9. Quy trình unregister location an toàn

Tình huống: nhóm Platform ngừng quản lý một URL Catalog cũ. Các file định nghĩa trong Git vẫn cần được giữ để nhóm có thể đăng ký lại hoặc chuyển sang provider mới.

Quy trình:

1. Xác định location registration cần gỡ bằng GET /locations.
2. Xem target, type và location ID.
3. Tra cứu các entity được location cung cấp.
4. Xem entity ancestry và các parent/source khác.
5. Xác nhận owner của từng entity con đã biết việc ngừng theo dõi.
6. Kiểm tra location có phải static config trong app-config.yaml không.
7. Nếu là location đăng ký qua API/UI, unregister location theo quy trình quản trị.
8. Nếu là static location, sửa config và triển khai lại.
9. Query lại Catalog để xác nhận các entity không còn được nguồn khác duy trì đã biến mất hoặc chuyển sang trạng thái dự kiến.
10. Kiểm tra các file Git vẫn còn nếu mục tiêu chỉ là ngừng đăng ký.

### 9.1. Ví dụ API xóa location

Sau khi xác nhận đúng location ID, API dùng:

~~~http
DELETE /api/catalog/locations/{id}
~~~

Endpoint trả 204 No Content khi xử lý thành công. Đây là thao tác thay đổi Catalog; chỉ thực hiện sau khi đã xác minh location và phạm vi entity liên quan. Không dùng UID entity thay cho location ID.

Nếu location có nhiều entity con, hãy dự kiến việc gỡ root có thể loại bỏ nhiều entity. Nếu entity còn được một root khác duy trì, nó có thể tiếp tục tồn tại.

### 9.2. Unregister từ giao diện

Trong Catalog UI, thao tác thường bắt đầu từ menu hành động của entity và lựa chọn unregister. Giao diện có thể cho biết entity được cung cấp từ một location gốc và cảnh báo phạm vi tác động. Tên nút và luồng xác nhận có thể thay đổi theo phiên bản Backstage.

Trước khi xác nhận, đọc thông tin location/root được hiển thị. Nếu mục tiêu chỉ là xóa một entity con, hãy xem xét sửa target trong Location và source descriptor trước khi gỡ cả location gốc.

## 10. Quy trình xóa một entity orphan

Tình huống: repository đã loại bỏ một component khỏi Location, Catalog xử lý lại và entity không còn parent nào tham chiếu. Entity được đánh dấu orphan và cần được dọn.

Quy trình:

1. Query entity theo reference và đọc metadata.uid.
2. Xác nhận annotation backstage.io/orphan: 'true'.
3. Kiểm tra parent/location không còn duy trì entity.
4. Kiểm tra entity không được một provider hoặc location khác cung cấp.
5. Xác nhận source descriptor đã được xử lý theo quy trình Git.
6. Kiểm tra policy catalog.orphanStrategy.
7. Nếu policy giữ orphan (keep), explicit delete sau khi owner xác nhận.
8. Gọi DELETE /entities/by-uid/{uid} với UID chính xác.
9. Query lại entity theo reference; xác nhận không còn kết quả.
10. Kiểm tra log/audit event và thông báo cho owner nếu quy trình tổ chức yêu cầu.

Ví dụ:

~~~http
DELETE /api/catalog/entities/by-uid/11111111-2222-3333-4444-555555555555
~~~

UID trên chỉ là giá trị minh họa, không dùng trong môi trường thật. API trả 204 No Content ngay cả khi entity không tồn tại, nên bước query sau xóa rất quan trọng.

Nếu entity không orphan và vẫn có parent/source cập nhật, hãy xử lý nguồn trước. Gọi explicit delete lặp lại không giải quyết được nguyên nhân khiến entity được tái tạo.

## 11. Xóa định nghĩa nguồn và tác động tới TechDocs, Software Templates

### 11.1. Xóa file catalog-info.yaml

Nếu mục tiêu là loại bỏ component khỏi hệ thống metadata, cần thay đổi source of truth:

- Xóa descriptor trong Git hoặc cập nhật descriptor để loại bỏ entity.
- Nếu descriptor được tham chiếu bởi Location entity, cập nhật spec.targets tương ứng.
- Nếu file được provider discovery tự động tìm thấy, kiểm tra quy tắc discovery và chu kỳ đồng bộ.
- Đợi Catalog ingest/process lại và xác nhận entity đã được gỡ hoặc orphan theo chính sách.

Xóa file mà không kiểm tra Location/provider có thể tạo lỗi đọc nguồn thay vì kết quả xóa như mong muốn. Đặc biệt, nếu file không đọc được do quyền Git hoặc lỗi mạng, Catalog có thể hiển thị processing error; đừng nhầm đó với thao tác unregister thành công.

### 11.2. TechDocs không bị xóa cùng Catalog entity

Nếu entity có liên kết TechDocs, unregister location hoặc delete entity chỉ tác động tới Catalog. Tài liệu Markdown trong Git, artifact đã xuất bản và object lưu trong storage của TechDocs không mặc nhiên bị xóa cùng entity.

Nếu muốn loại bỏ tài liệu khỏi hệ thống tài liệu, cần kiểm tra riêng:

- nguồn tài liệu trong repository;
- pipeline TechDocs build/publish;
- nơi lưu artifact (ví dụ object storage);
- liên kết và cache tài liệu;
- quy trình lưu trữ hoặc xóa tài liệu của tổ chức.

Một entity biến mất khỏi Catalog có thể khiến đường dẫn điều hướng đến TechDocs không còn xuất hiện, nhưng artifact tài liệu vẫn tồn tại.

### 11.3. Software Templates không xóa sản phẩm đã tạo

Software Template có thể tạo repository, component descriptor, pipeline và các tài nguyên khác. Xóa Template entity khỏi Catalog không tự xóa những repository hoặc tài nguyên đã được tạo từ các lần chạy trước.

Tương tự, unregister entity của một component không tự động dừng Kubernetes Deployment, xóa database hoặc thu hồi credential. Các hành động đó thuộc workflow teardown/retirement riêng, có kiểm tra owner và chính sách bảo vệ dữ liệu.

## 12. Xử lý lỗi và tình huống dễ nhầm

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Xóa entity nhưng entity xuất hiện lại | Location/provider vẫn phát entity | Kiểm tra location, provider và ancestry |
| Unregister một location nhưng entity vẫn còn | Có parent/source khác cùng duy trì entity hoặc là static location | Tra cứu location khác, provider và app-config |
| Entity biến mất nhưng file Git vẫn còn | Location registration đã bị gỡ | Đăng ký lại location nếu cần |
| Entity có annotation orphan | Parent không còn emit entity và không có parent khác | Kiểm tra orphanStrategy và source |
| Entity báo processing error | File không đọc được, YAML sai hoặc tích hợp lỗi | Kiểm tra URL, quyền Git, parser và log |
| DELETE trả 204 nhưng entity vẫn còn | Entity được source khác duy trì hoặc đã được ingest lại | Query lại, kiểm tra ancestry và provider |
| Không xóa được static location qua API | Location đến từ catalog.locations | Sửa app-config và triển khai lại |
| Gỡ root location làm nhiều component biến mất | Các entity con chỉ được root đó cung cấp | Đăng ký lại location hoặc sửa root theo kế hoạch |
| TechDocs vẫn truy cập được sau khi entity biến mất | Artifact tài liệu có vòng đời riêng | Kiểm tra pipeline và storage TechDocs |
| Component biến mất nhưng workload vẫn chạy | Catalog chỉ quản lý metadata | Thực hiện quy trình retirement ở Kubernetes/cloud |

### 12.1. Checklist chẩn đoán entity xuất hiện trở lại

Khi entity đã bị xóa nhưng sau đó xuất hiện lại:

1. Tìm location theo entity reference.
2. Kiểm tra catalog.locations trong cấu hình triển khai.
3. Kiểm tra entity provider nào đang quản lý entity.
4. Kiểm tra parent entity có còn emit entity đó không.
5. Kiểm tra processor/discovery có phát hiện lại entity không.
6. Đối chiếu thời điểm delete với processing/refresh.
7. Chọn đúng hành động ở nguồn duy trì, không lặp lại explicit delete.

## 13. Bài thực hành: gỡ một Location nhưng giữ nguyên source repository

### Mục tiêu

Tạo một Location gốc trỏ đến hai component trong repository thử nghiệm, sau đó unregister location và quan sát thay đổi ở Catalog. Bài thực hành không xóa repository hoặc workload.

### Bước 1 — Tạo dữ liệu mẫu

Tạo catalog-info.yaml gốc:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: training-platform
spec:
  type: url
  targets:
    - ./payments/catalog-info.yaml
    - ./identity/catalog-info.yaml
~~~

Tạo file component payments/catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: training-payments
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform
~~~

Tạo file component identity/catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: training-identity
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform
~~~

Các đường dẫn tương đối cần phù hợp với loại location và cách Backstage đọc file của repository. Dùng URL tới repository thật trong lab nếu môi trường không hỗ trợ local file location.

### Bước 2 — Đăng ký location

- Mở Catalog Import hoặc dùng endpoint POST /locations theo quyền của lab.
- Chọn location URL trỏ tới file Location gốc.
- Có thể dùng ?dryRun=true để phân tích và kiểm tra entity mà location sẽ cung cấp trước khi ghi đăng ký.
- Xác nhận training-payments và training-identity xuất hiện trong Catalog.

### Bước 3 — Ghi nhận quan hệ nguồn

- Query GET /locations và lưu lại location ID, target, type.
- Dùng GET /locations/by-entity/component/default/training-payments để xác định location liên quan.
- Mở trang entity và kiểm tra ancestry/orphan status nếu giao diện cung cấp.
- Ghi lại các entity con của Location gốc.

### Bước 4 — Unregister location

- Xác nhận location ID và các entity sẽ bị ảnh hưởng.
- Gỡ location qua giao diện hoặc DELETE /locations/{id} trong môi trường lab.
- Query lại Catalog.
- Kiểm tra các entity chỉ do location này cung cấp đã biến mất.
- Kiểm tra file YAML trong Git vẫn còn nguyên.

### Bước 5 — Đăng ký lại và thử orphan

- Đăng ký lại location để các component xuất hiện.
- Sửa file Location, bỏ target training-identity.
- Chờ Catalog xử lý lại.
- Quan sát entity training-identity có trở thành orphan hoặc được cleanup theo policy.
- Nếu lab đặt orphanStrategy: keep, dùng explicit delete theo UID sau khi xác nhận entity đã orphan.
- Đăng ký lại target để kiểm tra entity có thể được reclaim hay không.

### Kết quả mong đợi

| Quan sát | Kết quả |
| --- | --- |
| Sau khi đăng ký location | Location và hai Component xuất hiện trong Catalog |
| Sau khi unregister root | Các entity chỉ được root đó duy trì bị loại khỏi Catalog |
| Repository sau unregister | Các file descriptor vẫn tồn tại |
| Sau khi bỏ một target | Entity con có thể chuyển thành orphan |
| Sau explicit delete entity orphan | Entity record bị loại khỏi Catalog |
| Sau khi source phát entity trở lại | Entity có thể được ingest và xuất hiện lại |

## 14. Checklist trước khi unregister hoặc delete trong môi trường thật

- [ ] Xác định mục tiêu là ngừng theo dõi location, xóa entity Catalog hay xóa source/resource.
- [ ] Xác định loại nguồn: user-registered location, static config, entity provider hay processor.
- [ ] Ghi nhận location ID, target và entity reference.
- [ ] Lấy metadata.uid chính xác nếu explicit delete.
- [ ] Kiểm tra ancestry và tất cả parent/source đang duy trì entity.
- [ ] Đánh giá phạm vi các entity con có thể bị xóa khi gỡ root.
- [ ] Kiểm tra entity có được nhiều location/provider cùng tham chiếu hay không.
- [ ] Xác định owner và thông báo cho đội chịu trách nhiệm.
- [ ] Kiểm tra orphanStrategy và orphanProviderStrategy.
- [ ] Phân biệt orphan với lỗi truy cập hoặc parse nguồn.
- [ ] Không dùng explicit delete cho entity vẫn đang được nguồn cập nhật.
- [ ] Query lại Catalog sau thao tác để xác minh kết quả.
- [ ] Kiểm tra riêng TechDocs, repository, Software Template output và tài nguyên runtime nếu mục tiêu retirement bao gồm chúng.
- [ ] Ghi lại thao tác theo audit/change-management policy của tổ chức.

## Tài liệu tham khảo

- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, stitching, orphaning, implicit deletion và explicit deletion.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): endpoint truy vấn entity, refresh, Locations API và xóa entity theo UID.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): static locations, readonly mode, orphanStrategy và orphanProviderStrategy.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): nguồn metadata và cách đăng ký component.
- [Backstage — Unregistering and deleting a component](https://backstage.io/docs/next/getting-started/unregister-delete-component/): quy trình UI minh họa unregister và delete.

> **Lưu ý phiên bản:** Giao diện Catalog, permission và hành vi cụ thể của entity provider/processor có thể thay đổi theo phiên bản Backstage. Các endpoint và cấu hình trong bài dựa trên tài liệu Software Catalog hiện hành; hãy kiểm tra tài liệu của phiên bản mà repository đang khóa trước khi áp dụng vào production.
