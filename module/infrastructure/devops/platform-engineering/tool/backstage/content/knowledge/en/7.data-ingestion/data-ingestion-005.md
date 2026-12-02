# Phân biệt ingestion, processing và stitching trong Backstage Software Catalog

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò riêng của **ingestion**, **processing** và **stitching** trong pipeline dữ liệu của Backstage Software Catalog.
2. Lần theo một entity từ nguồn ban đầu như **catalog-info.yaml**, repository Git hoặc hệ thống bên ngoài đến bản ghi có thể truy vấn trong Catalog.
3. Phân biệt **Location**, **Entity Provider**, **Entity Processor** và entity đã được Catalog xử lý.
4. Giải thích cách metadata như **spec.owner**, **spec.system**, **spec.dependsOn** tạo ngữ cảnh và quan hệ giữa các thành phần.
5. Chẩn đoán lỗi ở đúng giai đoạn: không phát hiện nguồn, xử lý descriptor thất bại, tham chiếu không hợp lệ hoặc entity chưa được stitch hoàn chỉnh.
6. Thiết kế luồng nạp dữ liệu có nguồn gốc rõ ràng, cập nhật được, an toàn và phù hợp với Software Catalog, metadata sở hữu, Software Templates, TechDocs và plugin DevOps.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Module hướng tới cổng thông tin lập trình viên kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Chất lượng các trải nghiệm này phụ thuộc vào việc dữ liệu được thu thập, xử lý và hợp nhất chính xác.

## 1. Bức tranh tổng thể: dữ liệu đi từ nguồn đến Catalog như thế nào?

Software Catalog không đơn giản là một danh sách file YAML. Nó là một hệ thống thu thập, chuẩn hóa, liên kết và lưu trữ thông tin về các thực thể phần mềm trong tổ chức, chẳng hạn:

- **Component:** service, website, library hoặc một thành phần phần mềm.
- **API:** API được cung cấp hoặc sử dụng bởi các component.
- **System:** nhóm các component có liên quan trong một hệ thống lớn hơn.
- **Domain:** miền nghiệp vụ hoặc kỹ thuật.
- **Group** và **User:** nhóm và người dùng chịu trách nhiệm.
- **Resource:** tài nguyên hạ tầng hoặc tài nguyên phụ trợ.

Một entity có thể được khai báo trong **catalog-info.yaml** của repository, được tìm thấy qua một **Location**, được đồng bộ bởi một **Entity Provider** hoặc được tạo ra từ một nguồn dữ liệu tích hợp. Sau khi được Catalog tiếp nhận, entity đi qua chuỗi xử lý để trở thành dữ liệu có cấu trúc, có thể liên kết với entity khác và được truy vấn từ portal.

Ở mức khái niệm, pipeline có ba giai đoạn chính:

1. **Ingestion — tiếp nhận:** tìm và đưa nguồn/entity vào phạm vi quản lý của Catalog.
2. **Processing — xử lý:** đọc, kiểm tra, chuẩn hóa, làm giàu và chuyển đổi entity thông qua các processor và chính sách.
3. **Stitching — hợp nhất:** kết hợp kết quả xử lý thành entity cuối cùng, tổng hợp các quan hệ và trạng thái cần thiết để lưu trữ, truy vấn.

```mermaid
flowchart LR
    SRC[Repository / Git / hệ thống bên ngoài] --> ING[Ingestion]
    LOC[Location / Entity Provider] --> ING
    ING --> RAW[Entity descriptor / dữ liệu đầu vào]
    RAW --> PROC[Processing pipeline]
    PROC --> VALID[Entity hợp lệ + dữ liệu được làm giàu]
    VALID --> STITCH[Stitching]
    STITCH --> FINAL[Final entity + relations]
    FINAL --> DB[(Catalog database)]
    DB --> UI[Catalog UI / API / plugins]
```

Ba giai đoạn liên quan chặt chẽ nhưng giải quyết ba câu hỏi khác nhau:

- **Ingestion:** Catalog biết cần lấy dữ liệu từ đâu?
- **Processing:** Dữ liệu lấy được có ý nghĩa gì, có hợp lệ và cần bổ sung thông tin gì?
- **Stitching:** Các kết quả đã xử lý được hợp nhất thành entity và quan hệ nhất quán như thế nào?

Không nên dùng từ “đã ingest” để kết luận entity đã sẵn sàng xuất hiện trong giao diện. Một nguồn được đăng ký thành công vẫn có thể thất bại ở bước đọc descriptor, validation, processor hoặc stitching.

## 2. Ingestion: tiếp nhận nguồn dữ liệu và khám phá entity

### 2.1. Mục đích của ingestion

Ingestion xác định **nguồn dữ liệu** mà Catalog sẽ theo dõi và cách các entity được đưa vào pipeline. Nguồn có thể là:

- Một file **catalog-info.yaml** được đăng ký trực tiếp.
- Một repository Git chứa descriptor của một hoặc nhiều entity.
- Một danh sách repository được khám phá từ GitHub, GitLab hoặc SCM khác.
- Một hệ thống quản lý nhân sự hoặc danh tính cung cấp User và Group.
- Một hệ thống hạ tầng cung cấp Resource, cluster hoặc workload.
- Một dịch vụ nội bộ cung cấp dữ liệu qua API.

Ingestion không có nhiệm vụ đảm bảo toàn bộ metadata đã chính xác. Nó tập trung vào việc **phát hiện và tiếp nhận dữ liệu đầu vào**, đồng thời xác định nguồn nào đang sở hữu hoặc cung cấp các entity đó.

### 2.2. Location là gì?

Trong Catalog, **Location** mô tả một vị trí hoặc nguồn có thể được đọc để tìm entity descriptor. Ví dụ một URL trỏ tới file YAML:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: payment-api-catalog
spec:
  type: url
  target: https://git.example.org/platform/payment-api/blob/main/catalog-info.yaml
```

**Location là entity điều khiển việc tìm dữ liệu. Nó không phải bản thân Component** đại diện cho service payment-api.

Một Location có thể trỏ tới một file descriptor hoặc một nguồn có khả năng phát hiện thêm entity. Việc URL có đọc được hay không còn phụ thuộc loại location, integration, URL reader và quyền truy cập tương ứng.

Có thể đăng ký location bằng API hoặc cấu hình **catalog.locations** trong **app-config.yaml**, tùy cách quản lý nguồn của tổ chức.

Ví dụ cấu hình minh họa:

```yaml
catalog:
  locations:
    - type: url
      target: https://git.example.org/platform/payment-api/blob/main/catalog-info.yaml
```

Khi sử dụng cấu hình tĩnh, cần xác định ai được quyền sửa danh sách location, cách review URL mới và quy trình xóa location cũ. Một danh sách URL được cấu hình không tự bảo đảm mọi file ở đó đều hợp lệ.

### 2.3. Entity Provider là gì?

**Entity Provider** là thành phần cung cấp entity vào Catalog từ một nguồn dữ liệu. Provider hữu ích khi nguồn có số lượng entity lớn, thay đổi thường xuyên hoặc cần được đồng bộ theo lịch/sự kiện.

Ví dụ:

| Provider hoặc nguồn dữ liệu | Dữ liệu có thể cung cấp | Cách sử dụng |
| --- | --- | --- |
| SCM organization provider | Repository và descriptor trong tổ chức Git | Khám phá service từ nhiều repository |
| LDAP/identity provider | User, Group, quan hệ thành viên | Đồng bộ danh tính và ownership |
| Cloud inventory provider | Cluster, database, bucket, resource | Hiển thị tài nguyên hạ tầng |
| Internal service registry | Danh sách service và owner | Đồng bộ danh mục từ hệ thống nội bộ |
| Kubernetes integration | Workload và metadata triển khai | Liên kết workload với component nếu có mapping phù hợp |

Provider chịu trách nhiệm lấy dữ liệu từ hệ thống nguồn và thông báo các entity mà nó quản lý. Với các provider hỗ trợ cập nhật tăng dần hoặc đầy đủ, provider cũng cần truyền đạt những thay đổi và việc entity không còn thuộc nguồn đó.

Một provider được thiết kế tốt cần có:

- Định danh ổn định cho từng entity.
- Quy tắc ánh xạ dữ liệu nguồn sang entity Backstage.
- Chu kỳ đồng bộ hoặc cơ chế nhận sự kiện rõ ràng.
- Cách xử lý lỗi nguồn, timeout, rate limit và dữ liệu thiếu.
- Quy tắc cập nhật/xóa entity khi dữ liệu nguồn thay đổi.
- Ranh giới ownership để không vô tình xóa entity do provider khác quản lý.

**Provider khác Location:** Location thường mô tả vị trí để đọc descriptor; provider chủ động tích hợp với hệ thống nguồn và cung cấp tập entity mà nó quản lý. Cả hai đều có thể đưa entity vào Catalog nhưng phù hợp với kiểu nguồn và cách vận hành khác nhau.

### 2.4. Chọn Location hay Entity Provider?

| Tình huống | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Một vài repository đã biết, ít thay đổi | Location khai báo tường minh | Đơn giản, dễ review và theo dõi |
| Hàng trăm repository, liên tục có repo mới | Provider khám phá SCM | Không phải đăng ký thủ công từng repository |
| User/Group đến từ IdP hoặc LDAP | Provider chuyên biệt | Có thể đồng bộ thành viên và thông tin tổ chức |
| Dữ liệu service đến từ registry nội bộ | Provider tùy chỉnh | Ánh xạ nguồn dữ liệu có sẵn vào entity Catalog |
| Một nhóm cần kiểm soát chặt các descriptor cụ thể | Location hoặc quy trình đăng ký được phê duyệt | Ranh giới nguồn rõ và có thể review |

Không nên dùng provider chỉ vì có nhiều entity. Cần xem nguồn có API ổn định, dữ liệu có thể ánh xạ, cách đồng bộ có kiểm soát và ai chịu trách nhiệm cho chất lượng nguồn.

## 3. Processing: đọc, kiểm tra và làm giàu entity

### 3.1. Processing giải quyết điều gì?

Sau khi Catalog tiếp nhận một entity descriptor hoặc dữ liệu từ provider, dữ liệu cần được chuyển thành entity theo mô hình Backstage. Processing pipeline thực hiện các công việc như:

1. Đọc descriptor và phân tích cú pháp YAML/JSON.
2. Kiểm tra cấu trúc entity và các trường theo schema.
3. Áp dụng entity policy để xác định entity có đáp ứng quy tắc của Catalog hay không.
4. Chạy các entity processor được cài đặt để chuẩn hóa hoặc bổ sung thông tin.
5. Xử lý các tham chiếu/annotation và có thể phát hiện entity liên quan hoặc nguồn cần tiếp tục đọc.
6. Ghi nhận lỗi xử lý để người vận hành có thể chẩn đoán.

Processor là các thành phần mở rộng pipeline. Một processor có thể kiểm tra, bổ sung hoặc chuyển đổi dữ liệu; processor khác có thể khám phá entity bổ sung từ nguồn được tham chiếu. Chi tiết hook/API và thứ tự chạy cụ thể phụ thuộc phiên bản Backstage và processor được cài đặt.

### 3.2. Entity Policy và Entity Processor khác nhau ra sao?

Hai khái niệm thường bị nhầm:

- **Entity Policy** áp dụng quy tắc chấp nhận/kiểm tra entity. Ví dụ, từ chối entity thiếu định danh hợp lệ hoặc không tuân theo quy ước bắt buộc của tổ chức.
- **Entity Processor** thực hiện công việc xử lý trên entity. Ví dụ, chuẩn hóa dữ liệu, đọc annotation, phân tích quan hệ hoặc tìm entity được tham chiếu.

| Thành phần | Trọng tâm | Ví dụ |
| --- | --- | --- |
| Entity Policy | Entity có được chấp nhận theo quy tắc không? | Không chấp nhận entity thiếu metadata.name hoặc dùng kind ngoài danh sách cho phép |
| Entity Processor | Cần xử lý/thêm thông tin gì? | Phân tích spec.owner, đọc location annotation hoặc phát hiện descriptor liên quan |
| Processing engine | Điều phối các policy/processor | Đưa entity qua chuỗi xử lý và ghi nhận kết quả |

Policy và processor có thể phối hợp nhưng không thay thế lẫn nhau. Việc thêm một processor không tự động có nghĩa là đã có chính sách quản trị dữ liệu đầy đủ.

### 3.3. Ví dụ một Component đi qua processing

Giả sử repository payment-api có descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý nghiệp vụ thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

Khi processing, Catalog có thể thực hiện các bước khái niệm sau:

- Parse YAML và xác định entity kind là Component.
- Chuẩn hóa entity reference, namespace và metadata theo quy tắc của Catalog.
- Kiểm tra các trường bắt buộc và policy của tổ chức.
- Phân tích annotation TechDocs để nhận biết vị trí tài liệu.
- Ghi nhận owner trỏ tới group:default/payments.
- Ghi nhận system trỏ tới system:default/checkout.
- Chuẩn bị dữ liệu và tham chiếu để bước stitching có thể tạo entity cuối cùng và quan hệ.

Nếu metadata.name không hợp lệ, YAML lỗi cú pháp hoặc policy từ chối entity, processing không thể tạo kết quả hợp lệ. Nếu Group hoặc System được tham chiếu chưa có trong Catalog, Component vẫn có thể được xử lý và relation có thể chứa entity reference tới đối tượng đó, nhưng chưa có entity đích để điều hướng hoặc hiển thị đầy đủ ngữ cảnh. Cần kiểm tra relation trên entity cuối và trạng thái của entity đích thay vì giả định mọi tham chiếu thiếu đều làm Component bị loại bỏ.

### 3.4. Processor có thể phát hiện entity khác

Một descriptor có thể tham chiếu đến file hoặc entity khác. Ví dụ, một Location có thể dẫn đến descriptor bổ sung, hoặc annotation cho biết vị trí tài liệu. Processor thích hợp có thể đọc nguồn được tham chiếu và đưa entity liên quan vào pipeline.

Điều này tạo thành một mạng nguồn dữ liệu:

```mermaid
flowchart TD
    ROOT[Location gốc] --> A[catalog-info.yaml của payment-api]
    A --> COMP[Component payment-api]
    A --> DOC[TechDocs source]
    ROOT --> B[Descriptor của Group]
    B --> GROUP[Group payments]
    ROOT --> C[Descriptor của System]
    C --> SYSTEM[System checkout]
    COMP --> REF[Tham chiếu owner/system]
    REF --> GROUP
    REF --> SYSTEM
```

Không phải mọi annotation hoặc URL đều tự động được đọc. Chỉ những loại tham chiếu mà processor hoặc integration tương ứng hỗ trợ mới được xử lý. Nguồn được tham chiếu cũng phải đáp ứng quyền truy cập, allowlist và chính sách bảo mật.

### 3.5. Processing errors và dữ liệu không hợp lệ

Một số lỗi phổ biến:

- YAML sai cú pháp hoặc encoding.
- Entity thiếu apiVersion, kind hoặc metadata.name.
- Kind hoặc spec không tuân theo schema.
- URL nguồn không truy cập được hoặc bị từ chối quyền.
- Annotation có format không được processor hỗ trợ.
- Processor không gọi được API bên ngoài hoặc bị rate limit.
- Entity policy từ chối dữ liệu.
- Processor tùy chỉnh ném exception hoặc trả kết quả không hợp lệ.

Cần phân biệt **entity processing error** với **entity không được tìm thấy trong nguồn**. Trường hợp đầu có thể đã có dữ liệu đầu vào nhưng xử lý thất bại; trường hợp sau có thể do ingestion/provider chưa phát hiện nguồn hoặc chưa phát hiện entity.

## 4. Stitching: hợp nhất entity và tạo quan hệ có thể truy vấn

### 4.1. Stitching là gì?

Stitching là giai đoạn Catalog kết hợp kết quả đã được xử lý thành **entity cuối cùng** để lưu trữ và phục vụ truy vấn. Ở mức khái niệm, nó tổng hợp các phần dữ liệu mà processing pipeline tạo ra, bao gồm metadata đã chuẩn hóa và các quan hệ được xác định từ entity hoặc processor.

Một entity đầu vào có thể được bổ sung thông tin bởi nhiều processor. Stitching giúp kết quả đó trở thành một representation nhất quán, đồng thời xây dựng/cập nhật quan hệ với các entity khác trong Catalog.

Stitching không phải là một lần “đọc file YAML” khác. Nó xử lý **kết quả của processing** và xây dựng hình dạng dữ liệu cuối cùng mà Catalog sử dụng.

### 4.2. Vì sao cần stitching?

Giả sử payment-api khai báo:

```yaml
spec:
  owner: group:default/payments
  system: checkout
  dependsOn:
    - component:default/payment-ledger
```

Các trường này thể hiện các tham chiếu. Người dùng portal cần truy vấn được:

- Nhóm payments sở hữu payment-api.
- payment-api thuộc hệ thống checkout.
- payment-api phụ thuộc payment-ledger.
- Từ trang Group có thể lần ngược ra các Component do nhóm quản lý.
- Từ trang System có thể khám phá các thành phần thuộc hệ thống.

Stitching góp phần biến các khai báo/tham chiếu thành tập quan hệ nhất quán trên entity cuối cùng, giúp UI và API truy vấn được cả hai chiều của mối quan hệ khi quan hệ đó được hỗ trợ.

### 4.3. Entity fields và relations

Cần phân biệt **field khai báo trong spec** với **relation được Catalog tạo ra**.

| Khai báo trong entity | Ý nghĩa | Quan hệ thường được biểu diễn |
| --- | --- | --- |
| spec.owner: group:default/payments | Nhóm chịu trách nhiệm cho Component | Component ownedBy Group; Group ownerOf Component |
| spec.system: checkout | Component thuộc System checkout | Component partOf System; System hasPart Component |
| spec.dependsOn: [component:default/payment-ledger] | Component phụ thuộc Component khác | dependsOn và quan hệ ngược tương ứng |
| spec.providesApis | Component cung cấp API | Quan hệ tới API entity |
| spec.consumesApis | Component sử dụng API | Quan hệ tới API entity |

Tên relation cụ thể và các quan hệ ngược phụ thuộc mô hình entity, processor và phiên bản Catalog. Hãy kiểm tra entity cuối cùng và relation thực tế trong API/UI của dự án khi triển khai.

Ví dụ một entity Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm phát triển nền tảng thanh toán
spec:
  type: team
  children: []
```

Và entity System:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  description: Hệ thống xử lý checkout
spec:
  owner: group:default/payments
```

Để quan hệ điều hướng tới Group hoặc System hoạt động đầy đủ, entity đích cần được ingest và có entity reference đúng. Việc Component có owner: group:default/payments không tự tạo ra Group payments nếu Group chưa được ingest từ một nguồn hợp lệ.

### 4.4. Stitching và trạng thái nhất quán

Kết quả hiển thị và điều hướng qua relation còn phụ thuộc vào việc entity đích có xuất hiện trong Catalog hay không. Khi entity đích được ingest hoặc cập nhật, Catalog có thể xử lý và stitch lại các entity liên quan theo chu kỳ refresh. Ví dụ:

1. payment-api được ingest trước.
2. Processing nhận ra owner là group:default/payments.
3. Group payments chưa có trong Catalog.
4. Component vẫn có thể được lưu và relation có thể mang reference tới Group, nhưng entity Group đích chưa tồn tại để điều hướng hoặc hiển thị đầy đủ ngữ cảnh.
5. Khi provider đưa Group vào Catalog và pipeline xử lý lại các entity liên quan, relation có thể được cập nhật.

Điều này cho thấy Catalog hoạt động theo cơ chế cập nhật bất đồng bộ. Trong khoảng thời gian giữa các lần refresh, dữ liệu UI có thể chưa phản ánh ngay thay đổi mới nhất từ hệ thống nguồn. Không nên thiết kế quy trình phụ thuộc vào giả định “đăng ký URL xong là mọi relation đã sẵn sàng ngay lập tức”.

## 5. So sánh ba giai đoạn trên cùng một ví dụ

Giả sử một repository mới payment-api được tạo trong Git và chứa catalog-info.yaml.

| Giai đoạn | Đầu vào | Công việc chính | Đầu ra kỳ vọng | Lỗi điển hình |
| --- | --- | --- | --- | --- |
| Ingestion | URL repository, Location hoặc dữ liệu từ provider | Phát hiện và tiếp nhận nguồn/entity | Entity descriptor được đưa vào Catalog pipeline | Provider chưa chạy, URL sai, quyền SCM thiếu |
| Processing | Descriptor YAML/JSON | Parse, validate, áp dụng policy, chạy processor và làm giàu dữ liệu | Entity đã qua xử lý, metadata và tham chiếu được chuẩn bị | YAML lỗi, schema/policy fail, processor lỗi |
| Stitching | Kết quả xử lý từ các processor | Hợp nhất dữ liệu, xử lý relation và tạo representation cuối | Final entity và relation được lưu để truy vấn | Tham chiếu không giải quyết được, dữ liệu liên quan chưa có hoặc pipeline cập nhật chưa hoàn tất |

Có thể mô tả kết quả theo câu hỏi:

- Ingestion trả lời: **“Catalog tìm thấy dữ liệu này từ đâu?”**
- Processing trả lời: **“Dữ liệu này có hợp lệ và mang ý nghĩa gì?”**
- Stitching trả lời: **“Dữ liệu cuối cùng liên kết với phần còn lại của Catalog ra sao?”**

## 6. Theo dõi nguồn gốc và quyền sở hữu dữ liệu

### 6.1. Entity source và ownership

Một entity có thể được cung cấp từ nhiều nguồn. Ví dụ, Component được mô tả trong repository, Group được đồng bộ từ identity provider và System đến từ service registry nội bộ.

Cần phân biệt hai khái niệm:

- **Business/technical ownership:** ai chịu trách nhiệm cho service, thường được biểu diễn qua spec.owner.
- **Ingestion/source ownership:** provider hoặc location nào chịu trách nhiệm cung cấp entity cho Catalog.

Hai loại ownership này không giống nhau. spec.owner không nói lên provider nào có quyền cập nhật/xóa entity; provider ownership phục vụ quản lý nguồn dữ liệu và vòng đời bản ghi trong Catalog.

Khi thiết kế nguồn, hãy ghi lại:

| Dữ liệu | Source of truth đề xuất | Nơi nạp | Người chịu trách nhiệm |
| --- | --- | --- | --- |
| Component metadata | catalog-info.yaml trong repository | Location hoặc SCM provider | Nhóm sở hữu service |
| Group và membership | IdP/LDAP hoặc directory nội bộ | Identity/Group provider | Nhóm IAM hoặc quản trị danh tính |
| System/Domain | Service registry hoặc repository được quản trị | Location/provider | Platform architecture |
| CI/CD status | Công cụ CI/CD | Backend plugin hoặc provider chuyên biệt | Platform/DevOps team |
| TechDocs content | Tài liệu trong repository | TechDocs pipeline | Nhóm sở hữu service |

Catalog thường đóng vai trò **chỉ mục hợp nhất** cho portal, còn source of truth của từng trường có thể nằm ở hệ thống khác. Tránh sửa tay một entity trong Catalog nếu dữ liệu gốc thuộc repository hoặc IdP, vì lần đồng bộ tiếp theo có thể ghi đè.

### 6.2. Cập nhật và xóa entity

Khi entity thay đổi ở nguồn, ingestion/provider phải phát hiện thay đổi để pipeline xử lý lại. Khi entity không còn được cung cấp từ một nguồn, Catalog cần biết nguồn đó đã ngừng sở hữu entity để quản lý việc loại bỏ hoặc giữ lại dữ liệu dựa trên các nguồn còn lại.

Ví dụ:

- Pull request thay đổi spec.owner từ group:default/payments sang group:default/commerce.
- SCM provider phát hiện commit mới và cập nhật entity descriptor.
- Catalog xử lý lại entity và cập nhật relation owner.
- Trang Component và Group phản ánh quan hệ mới sau khi pipeline hoàn tất.

Nếu một entity được nhiều nguồn cung cấp, cần hiểu rõ semantics ownership của provider/location trước khi xóa nguồn. Không nên giả định gỡ một URL sẽ luôn xóa entity khỏi Catalog ngay, hoặc xóa entity sẽ an toàn khi một provider khác vẫn đang cung cấp nó.

### 6.3. Tránh hai nguồn cùng ghi một dữ liệu

Nếu catalog-info.yaml khai báo owner là payments nhưng HR provider lại cập nhật owner theo mapping khác, tổ chức cần quy định nguồn nào có quyền quyết định trường đó.

Các cách kiểm soát có thể gồm:

- Chỉ định source of truth theo từng loại entity hoặc trường dữ liệu.
- Quy định provider nào tạo entity và provider nào chỉ bổ sung entity liên quan.
- Dùng policy/processor để kiểm tra dữ liệu xung đột.
- Đưa thay đổi metadata qua pull request và review của owner.
- Theo dõi lỗi duplicate entity reference và xung đột định danh.

Định danh entity phải ổn định. Thông thường entity được nhận diện bằng bộ ba kind, namespace, name; hai nguồn tạo cùng bộ ba này có thể cùng nói về một entity hoặc tạo xung đột tùy cách quản lý nguồn.

## 7. Ví dụ luồng dữ liệu hoàn chỉnh cho DEVOPS_BACKSTAGE

Giả sử nhóm nền tảng muốn đưa service thanh toán vào Catalog, đồng bộ owner từ directory và hiển thị tài liệu vận hành.

### 7.1. Nguồn Component từ repository

Repository payment-api chứa:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý nghiệp vụ thanh toán
  annotations:
    backstage.io/source-location: url:https://git.example.org/platform/payment-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

SCM provider hoặc Location tìm thấy descriptor. Ingestion đưa entity vào Catalog pipeline.

### 7.2. Nguồn Group từ directory

Một provider khác đồng bộ nhóm:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
```

Provider ánh xạ team từ directory sang entity Group. Cần xác định cách ánh xạ namespace, tên nhóm, thành viên và chu kỳ đồng bộ. Không nên dùng email hoặc tên hiển thị làm định danh nếu hệ thống nguồn có ID ổn định hơn.

### 7.3. Processing và stitching

- Component descriptor được parse và kiểm tra schema.
- Group descriptor được parse và kiểm tra schema.
- Entity policies xác định dữ liệu có đáp ứng quy ước tổ chức không.
- Processor xử lý các trường và tham chiếu được hỗ trợ.
- Stitching tạo entity cuối cùng và relation giữa Component, Group, System khi các entity tham chiếu đã có mặt.
- Catalog lưu entity để trang Component và Group có thể truy vấn.

### 7.4. TechDocs và plugin DevOps

TechDocs có pipeline tài liệu riêng để xây dựng và lưu trữ nội dung. Annotation trong Component giúp chỉ ra vị trí tài liệu, nhưng việc ingest Component không đồng nghĩa tài liệu đã build thành công.

Tương tự, plugin CI/CD có thể đọc pipeline status từ backend integration. Catalog cung cấp định danh và metadata Component để plugin biết service nào đang được xem; việc lấy trạng thái pipeline là một luồng tích hợp riêng. Không trộn CI status vào metadata tĩnh nếu dữ liệu đó thay đổi liên tục và có source of truth riêng.

```mermaid
flowchart TD
    REPO[Git repository<br/>catalog-info.yaml + docs] --> SCM[SCM provider / Location]
    DIR[Identity directory] --> IDP[Group provider]
    SCM --> ING[Ingestion]
    IDP --> ING
    ING --> PROC[Processing]
    PROC --> STITCH[Stitching]
    STITCH --> CAT[(Software Catalog)]
    CAT --> UI[Component / Group pages]
    REPO --> DOCBUILD[TechDocs build and publish]
    DOCBUILD --> DOCS[TechDocs storage]
    UI --> DOCS
    CI[CI/CD system] --> API[DevOps backend integration]
    UI --> API
```

Sơ đồ này thể hiện các luồng có liên quan nhưng độc lập: Catalog ingestion tạo entity index; TechDocs xây dựng tài liệu; plugin DevOps truy vấn hệ thống CI/CD. Portal liên kết chúng qua metadata và API.

## 8. Quan sát pipeline và chẩn đoán lỗi

### 8.1. Kiểm tra từ nguồn vào

Khi entity không xuất hiện trong Catalog, bắt đầu từ đầu vào:

1. URL/repository có tồn tại và truy cập được không?
2. Location đã được đăng ký chưa, hoặc provider có đang chạy không?
3. Provider có phát hiện đúng repository/entity không?
4. File descriptor có đúng tên và đúng vị trí mà integration mong đợi không?
5. Provider có lỗi xác thực, rate limit hoặc network không?

Nếu ingestion không phát hiện entity, processing và stitching không có dữ liệu để làm việc.

### 8.2. Kiểm tra processing

Nếu nguồn đã được phát hiện nhưng entity không hợp lệ:

- Kiểm tra YAML/JSON parse.
- Kiểm tra apiVersion, kind, metadata.name, namespace và spec.
- Xem lỗi policy/schema.
- Kiểm tra processor tùy chỉnh, annotation và URL được tham chiếu.
- Kiểm tra quyền đọc nguồn bên ngoài và log backend.

Backstage Catalog UI thường hiển thị thông tin entity và processing errors phù hợp. Khi cần điều tra sâu, xem log backend và trạng thái entity qua Catalog API theo quyền vận hành của dự án.

### 8.3. Kiểm tra stitching và relations

Nếu Component đã xuất hiện nhưng trang không hiển thị owner, System hoặc dependency như mong đợi:

- Kiểm tra entity reference có đúng kind:namespace/name không.
- Xác minh entity đích (Group/System/API/Component) đã được ingest và xử lý chưa.
- Kiểm tra các relation thực tế trên entity cuối cùng.
- Xem có processor/policy tùy chỉnh làm thay đổi hoặc loại bỏ dữ liệu không.
- Đợi chu kỳ refresh phù hợp hoặc kích hoạt refresh theo quy trình được hỗ trợ, sau đó kiểm tra lại.

Ví dụ spec.owner: payments có thể được hiểu theo namespace mặc định; viết rõ group:default/payments giúp người đọc nhận biết chính xác loại và namespace mà descriptor muốn tham chiếu.

### 8.4. Bảng lỗi theo giai đoạn

| Triệu chứng | Giai đoạn nghi ngờ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Repository mới không được khám phá | Ingestion | SCM provider, bộ lọc repository, quyền token, lịch đồng bộ |
| Location báo lỗi đọc URL | Ingestion | URL, loại Location, integration và quyền truy cập |
| Entity không xuất hiện dù file YAML tồn tại | Ingestion hoặc processing | Provider có phát hiện không; sau đó kiểm tra parse/policy |
| Entity báo lỗi YAML/schema | Processing | Nội dung descriptor, schema và entity policy |
| Processor timeout hoặc API 429 | Processing | Log processor, timeout, retry/backoff, rate limit |
| Component có nhưng owner không điều hướng/hiển thị đúng | Stitching hoặc tham chiếu | Group entity, owner ref và relation trên entity cuối |
| Owner đúng trong repo nhưng UI vẫn cũ | Ingestion/refresh/processing/stitching | Lần đồng bộ gần nhất, trạng thái xử lý và cache/UI |
| Xóa một Location nhưng entity vẫn tồn tại | Source ownership/lifecycle | Entity còn được provider/location khác cung cấp không |
| Entity trùng định danh | Ingestion/ownership | Nhiều nguồn tạo cùng kind/namespace/name |
| Component có nhưng TechDocs không có nội dung | TechDocs pipeline | Docs source, builder/publisher, storage và annotation |
| Plugin CI không tìm được service | Mapping/integration | Component ref, annotation/mapping và backend API |

## 9. Thiết kế ingestion pipeline đáng tin cậy

### 9.1. Xác định source of truth

Với mỗi trường dữ liệu, hãy chỉ ra hệ thống chịu trách nhiệm cuối cùng. Ví dụ owner có thể do repository quản lý, Group membership do IdP quản lý, còn deployment status do CI/CD quản lý.

Không để hai nguồn cùng ghi một trường mà không có quy tắc ưu tiên. Khi có xung đột, phải có cách xác định dữ liệu nào đúng và ai giải quyết.

### 9.2. Dùng định danh ổn định

Entity reference cần ổn định qua các lần đồng bộ. Tránh đổi metadata.name tùy tiện vì các Component khác, API hoặc plugin có thể tham chiếu tới entity đó. Nếu đổi tên, cần có kế hoạch cập nhật các tham chiếu và liên kết liên quan.

### 9.3. Thiết kế provider có thể phục hồi

Provider nên xử lý được:

- API tạm thời không khả dụng.
- Rate limit và retry có backoff.
- Một phần dữ liệu nguồn lỗi trong khi phần còn lại vẫn hợp lệ.
- Entity mới, entity thay đổi và entity bị loại khỏi nguồn.
- Đồng bộ lặp lại mà không tạo entity trùng.
- Quan sát được lần chạy cuối, số entity phát hiện và số lỗi.

Đồng bộ định kỳ cần có chu kỳ phù hợp với mức thay đổi và giới hạn API. Dữ liệu ít thay đổi không nhất thiết phải poll liên tục; dữ liệu quan trọng có thể cần sự kiện hoặc chu kỳ ngắn hơn.

### 9.4. Giữ processor có trách nhiệm rõ

Processor tùy chỉnh nên tập trung vào một loại công việc có thể kiểm tra. Tránh nhồi toàn bộ logic đồng bộ, gọi nhiều hệ thống, mapping ownership và kiểm tra quyền vào một processor duy nhất.

Nếu cần gọi API bên ngoài, phải tính đến timeout, retry, cache phù hợp, giới hạn concurrency và log có thể truy vết. Không để một API chậm làm nghẽn toàn bộ pipeline xử lý entity.

### 9.5. Bảo vệ nguồn và credential

- Chỉ cho phép nguồn được phê duyệt; hạn chế đăng ký URL tùy ý.
- Không đưa token/secret vào entity annotation hoặc catalog-info.yaml.
- Cấp credential đọc repository theo nguyên tắc đặc quyền tối thiểu.
- Không cho processor truy cập tùy ý các địa chỉ nội bộ nhạy cảm; kiểm soát URL reader và egress.
- Xem dữ liệu Catalog là metadata có thể được hiển thị cho nhiều người dùng; không ingest thông tin bí mật.
- Kiểm tra quyền của plugin/backend khi đọc nguồn bên ngoài và khi hiển thị dữ liệu.

## 10. Quan hệ với Software Templates, TechDocs và metadata sở hữu

Ingestion, processing và stitching là nền tảng dữ liệu cho nhiều tính năng khác nhau:

| Tính năng | Phụ thuộc vào Catalog ra sao? | Điều cần kiểm soát |
| --- | --- | --- |
| Software Catalog UI | Hiển thị entity cuối và relation | Entity có nguồn, metadata và relation đúng |
| Ownership | Dùng spec.owner và entity Group | Group được đồng bộ, owner reference hợp lệ |
| Software Templates | Có thể tạo repo/descriptor rồi đưa entity vào Catalog | Template sinh metadata đúng và nguồn được đăng ký/khám phá |
| TechDocs | Component metadata trỏ tới vị trí tài liệu | Annotation, repository docs và TechDocs build/publish |
| Plugin CI/CD | Dùng entity ref/annotation để ánh xạ service với pipeline | Mapping ổn định và backend integration có quyền |
| Search và discovery | Tìm entity theo metadata đã được xử lý | Metadata đầy đủ, tên và tag nhất quán |

Ví dụ khi Software Template tạo service mới:

1. Scaffolder tạo repository.
2. Template sinh catalog-info.yaml có kind, metadata.name, spec.owner và các metadata cần thiết.
3. Template đăng ký location hoặc provider khám phá repository theo cơ chế đã cấu hình.
4. Ingestion tiếp nhận descriptor.
5. Processing kiểm tra và làm giàu entity.
6. Stitching tạo final entity và relation.
7. Component xuất hiện trong Catalog; TechDocs và plugin khác có thể sử dụng metadata đó.

Việc template báo tác vụ thành công không đồng nghĩa entity đã xuất hiện trong Catalog. Cần theo dõi cả hai luồng: **tạo tài nguyên** và **nạp entity**.

## 11. Bài thực hành: truy vết một Component từ Git đến Catalog

**Bối cảnh:** Tổ chức có repository payment-api, nhóm payments, hệ thống checkout và một pipeline CI/CD. Developer portal cần hiển thị Component, owner, System, tài liệu và đường dẫn pipeline.

**Nhiệm vụ:**

1. Xác định nguồn của payment-api: Location tĩnh hay SCM provider? Ghi lại URL, quyền đọc và chu kỳ cập nhật.
2. Viết descriptor Component có owner, system, lifecycle, type và TechDocs annotation phù hợp.
3. Xác định nguồn cung cấp entity Group payments và System checkout. Ghi source of truth của từng entity.
4. Mô tả các bước processing cần thiết: parse, schema/policy, processor, tham chiếu và lỗi có thể xảy ra.
5. Vẽ quan hệ dự kiến giữa payment-api, payments, checkout và một dependency khác.
6. Nêu kết quả cần kiểm tra trên entity cuối cùng sau stitching: metadata, owner/system relation và dependency relation.
7. Giả lập ba lỗi: URL Git không truy cập được, owner Group chưa tồn tại, và YAML sai schema. Phân loại lỗi vào giai đoạn phù hợp.
8. Mô tả cách cập nhật owner và cách xóa repository khỏi Catalog mà không làm mất entity vẫn được nguồn khác quản lý.
9. Nêu cách xác nhận TechDocs đã build và plugin CI đã đọc đúng pipeline; giải thích vì sao hai việc này không đồng nghĩa với ingestion thành công.

Mẫu ghi chép:

```markdown
# Catalog ingestion trace

- Entity: component:default/payment-api
- Source of truth: ...
- Ingestion mechanism: Location / Entity Provider
- Source URL or system: ...
- Refresh/update strategy: ...

| Stage | Input | Operation | Expected output | Failure signal |
| --- | --- | --- | --- | --- |
| Ingestion | ... | ... | ... | ... |
| Processing | ... | ... | ... | ... |
| Stitching | ... | ... | ... | ... |

Expected relations:
- payment-api → owner → payments
- payment-api → part of → checkout
- payment-api → depends on → ...

Ownership and lifecycle:
- Component metadata owner: ...
- Provider/source owner: ...
- Update path: ...
- Removal behavior: ...

Verification:
- Entity visible: ...
- Processing errors: ...
- Relations: ...
- TechDocs: ...
- CI/CD mapping: ...
```

### Tiêu chí tự đánh giá

- Phân biệt được Location với Component và Entity Provider.
- Nêu được dữ liệu đầu vào và đầu ra của từng giai đoạn.
- Không đồng nhất spec.owner với ownership của nguồn ingestion.
- Giải thích được vì sao Component có thể tồn tại dù Group tham chiếu chưa được giải quyết.
- Kiểm tra relation trên entity cuối cùng, không chỉ nhìn YAML nguồn.
- Theo dõi riêng luồng Catalog, TechDocs và CI/CD.
- Có cách xử lý cập nhật/xóa và nguồn dữ liệu xung đột.

## 12. Kết nối với các chủ đề tiếp theo

Khi hiểu ingestion, processing và stitching, bạn có thể thiết kế nguồn dữ liệu và metadata đáng tin cậy cho **DEVOPS_BACKSTAGE**. Các bài tiếp theo có thể đi sâu vào entity providers, processors tùy chỉnh, policies, relation modeling, Catalog refresh và cách tích hợp dữ liệu từ Git/SCM, identity provider, cloud inventory hoặc hệ thống DevOps.

Hãy luôn truy ngược một entity từ trang portal về nguồn gốc, rồi đi xuôi qua các giai đoạn để giải thích vì sao dữ liệu cuối cùng có hình dạng hiện tại. Cách truy vết này giúp tìm đúng nguyên nhân khi Catalog thiếu entity, owner sai, relation chưa có hoặc dữ liệu chưa cập nhật.

## Tài liệu tham khảo

Các trang chính thức của Backstage sau mô tả mô hình Catalog, nguồn entity và các điểm mở rộng. API cụ thể cần đối chiếu theo phiên bản Backstage đang triển khai:

- [Backstage Software Catalog](https://backstage.io/docs/features/software-catalog/): mô hình entity, location, ingestion và Catalog.
- [Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc entity descriptor và các trường metadata/spec.
- [Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): vòng đời entity trong Catalog.
- [Catalog Backend](https://backstage.io/docs/features/software-catalog/configuration/): cấu hình Catalog và các nguồn dữ liệu.
- [External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/): các hướng tích hợp nguồn dữ liệu và mở rộng Catalog.
