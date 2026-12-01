# Xử lý metadata lỗi, entity trùng và xung đột nguồn cung cấp

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả vòng đời một entity trong Software Catalog từ lúc được lấy từ nguồn dữ liệu đến khi xuất hiện qua Catalog API.
- Phân biệt lỗi cú pháp/định dạng metadata, lỗi validation, lỗi xử lý và lỗi liên kết giữa các entity.
- Nhận diện entity trùng bằng bộ ba định danh **kind**, **metadata.namespace** và **metadata.name**.
- Giải thích vì sao hai Entity Provider không được cùng sở hữu một entity và cách xử lý khi nhiều hệ thống cùng mô tả một dịch vụ.
- Chọn đúng nơi để sửa lỗi: nguồn dữ liệu, Entity Provider, Processor, catalog rule hay quy trình vận hành.
- Xử lý orphan, cập nhật/xóa entity đúng nguồn gốc và thiết lập quan sát để phát hiện lỗi nạp dữ liệu sớm.

## 1. Vì sao dữ liệu Catalog có thể sai hoặc xung đột?

Software Catalog của Backstage tập hợp thông tin về Component, API, System, Domain, Resource, User, Group và các loại entity khác. Thông tin có thể đến từ tệp catalog-info.yaml trong Git, cấu hình location tĩnh, hệ thống quản lý mã nguồn, LDAP/IdP, CMDB, nền tảng cloud hoặc một dịch vụ nội bộ.

Mỗi nguồn có thể dùng cách đặt tên, cấu trúc, chu kỳ cập nhật và quy tắc sở hữu riêng. Khi các dữ liệu ấy đi vào Catalog, một số tình huống dễ xảy ra:

- Tệp YAML không parse được, thiếu kind hoặc metadata.name, hoặc trường có kiểu sai.
- Một entity có tên giống entity đã được nạp từ location khác.
- Một provider phát cùng một entity nhiều lần trong một batch hoặc nhiều trang dữ liệu.
- Hai provider khác nhau cùng muốn quản lý một entity ref.
- spec.owner trỏ tới Group không tồn tại, hoặc quan hệ dependsOn trỏ tới entity đã bị xóa.
- Nguồn từ xa tạm thời không truy cập được, khiến lần đồng bộ mới phát sinh lỗi dù bản ghi trước đó vẫn hợp lệ.
- Entity con không còn được parent/provider phát ra, dẫn đến trạng thái orphan.

Các tình huống này không cùng một loại lỗi và không nên xử lý bằng một thao tác xóa hoặc sửa YAML duy nhất. Cần xác định **entity được tạo từ nguồn nào, đang lỗi ở giai đoạn nào và ai có quyền thay đổi nguồn đó**.

## 2. Catalog xử lý dữ liệu theo nhiều giai đoạn

Một entity không lập tức xuất hiện trong Catalog API ngay khi một tệp được đăng ký. Luồng tổng quát gồm ba giai đoạn:

~~~mermaid
flowchart TD
    S[Git, CMDB, LDAP, app-config, API ngoài] --> P[Entity Provider / Location]
    P --> I[Ingestion: nhận raw entity]
    I --> Q[Processing queue]
    Q --> V[Policy và Processors]
    V -->|Entity, relation, error, child entity| T[Stitching]
    T --> DB[(Final Catalog entities)]
    DB --> API[Catalog API và UI]
    V -->|Lỗi xử lý| ERR[Processing status / Events / Logs]
~~~

### 2.1. Ingestion — tiếp nhận dữ liệu thô

Entity Provider hoặc cơ chế Location lấy dữ liệu từ nguồn bên ngoài và đưa entity thô vào Catalog. Ở bước này, hệ thống kiểm tra sơ bộ hình dạng entity, chẳng hạn có kind, metadata.name và những trường cơ bản cần thiết.

Việc qua được ingestion **không có nghĩa entity đã hợp lệ hoàn toàn**. Entity vẫn cần qua policy và các processor để được kiểm tra, biến đổi và bổ sung thông tin.

### 2.2. Processing — kiểm tra, biến đổi và tạo quan hệ

Catalog chạy các policy và processor trên raw entity. Các processor có thể:

- Phân tích hoặc chuẩn hóa nội dung entity.
- Bổ sung annotation, label hoặc dữ liệu dẫn xuất.
- Phát ra quan hệ như ownedBy, dependsOn, partOf.
- Phát ra entity con, ví dụ một API hoặc Component được suy ra từ một nguồn mô tả.
- Phát ra lỗi nếu entity sai hình dạng hoặc vi phạm hợp đồng mà processor có trách nhiệm kiểm tra.

Nếu xử lý phát sinh lỗi, bản entity lỗi không thay thế phiên bản cuối cùng trước đó đã xử lý thành công. Điều này giúp một lần đồng bộ lỗi không lập tức xóa dữ liệu tốt mà người dùng đang xem.

### 2.3. Stitching — ghép kết quả cuối cùng

Stitching kết hợp entity đã xử lý với quan hệ và dữ liệu phụ trợ để tạo entity cuối cùng. Chỉ khi hoàn thành giai đoạn này, entity mới được cung cấp qua Catalog API.

Do đó, khi một entity không xuất hiện, cần xác định nó:

1. Chưa được provider/location phát ra.
2. Đã vào ingestion nhưng chưa xử lý xong.
3. Bị policy/processor từ chối hoặc gặp lỗi.
4. Đã xử lý nhưng chưa hoàn thành stitching.
5. Đã tồn tại nhưng bị xóa, orphan hoặc không còn được nguồn sở hữu phát ra.

Không nên kết luận “Catalog không nhận file” chỉ từ việc không thấy entity ở giao diện.

## 3. Phân biệt Location, Entity Provider và Processor

Ba cơ chế này tham gia vào quá trình nạp dữ liệu nhưng đảm nhiệm vai trò khác nhau.

| Cơ chế | Vai trò | Khi nên dùng |
| --- | --- | --- |
| **Location** | Đăng ký một vị trí có chứa entity descriptor, thường là URL tới catalog-info.yaml | Khi nhóm phát triển quản lý metadata cùng repository |
| **Entity Provider** | Đồng bộ một tập entity từ nguồn có thẩm quyền; theo dõi entity nào thuộc provider | Khi dữ liệu nằm trong CMDB, LDAP, SCM discovery, cloud API hoặc hệ thống nội bộ |
| **Processor** | Chạy trong processing loop để kiểm tra, biến đổi, bổ sung quan hệ hoặc phát entity con | Khi cần xử lý raw entity đã được đưa vào Catalog |

Một quy tắc thiết kế quan trọng: nếu mục tiêu là **đọc một hệ thống bên ngoài và đồng bộ entity từ đó**, Entity Provider thường là lựa chọn phù hợp. Processor được gọi lặp lại trong processing loop cho các entity đã ingest; không nên biến processor thành một crawler tùy ý gọi nhiều API ngoài.

Processor không phải nơi tốt để truy vấn Catalog nhằm xác minh từng relation. Việc gọi mạng hoặc truy vấn Catalog trong processing loop có thể làm chậm toàn bộ pipeline, tạo tải lớn và sinh race condition. Nếu cần đối chiếu dữ liệu từ hệ thống ngoài, hãy đồng bộ dữ liệu bằng provider hoặc một tác vụ riêng rồi thực hiện kiểm tra phù hợp.

## 4. Định danh entity: thế nào mới là trùng?

Catalog nhận diện một entity bằng bộ ba:

~~~text
kind + namespace + name
~~~

Ví dụ:

| Entity ref | Ý nghĩa |
| --- | --- |
| component:default/checkout-api | Component tên checkout-api trong namespace default |
| api:default/checkout-api | API cùng tên nhưng khác kind, vì vậy là entity khác |
| component:payments/checkout-api | Component cùng tên nhưng thuộc namespace payments |
| component:default/order-api | Một Component khác |

Tên entity có tính duy nhất trong phạm vi kind và namespace. Quy tắc so sánh tên mặc định không phân biệt chữ hoa/chữ thường. Khi entity ref được trao đổi giữa hệ thống, nên chuẩn hóa về chữ thường và dùng đầy đủ cả ba thành phần.

Ví dụ hai tệp cùng khai báo:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  namespace: default
  description: API xử lý thanh toán của đơn hàng
  annotations:
    github.com/project-slug: acme/checkout-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
~~~

Chúng cùng đại diện cho component:default/checkout-api, dù nằm ở hai repository khác nhau hoặc khác URL.

Ngược lại, hai entity có metadata.name giống nhau nhưng khác kind hoặc namespace không có cùng entity ref. Chúng vẫn có thể gây nhầm lẫn cho người dùng, vì vậy tổ chức nên quy định namespace và naming convention rõ ràng.

## 5. Những dạng trùng và xung đột nguồn thường gặp

### 5.1. Nhiều file khai báo cùng entity

Một Component có thể được khai báo trong catalog-info.yaml của repository chính, đồng thời xuất hiện trong một file tổng hợp do nhóm nền tảng duy trì. Nếu các file cùng khai báo một metadata.name, cơ chế xử lý static location của Catalog ghi nhận trùng lặp, xử lý một bản và bỏ qua các bản còn lại; tình huống này được ghi log để điều tra.

Không nên dựa vào việc “bản nào được chọn trước” như một chính sách ưu tiên. Hãy giữ một descriptor có thẩm quyền cho mỗi entity ref và xóa hoặc điều chỉnh bản sao còn lại.

### 5.2. Một provider phát entity trùng trong cùng batch/page

Một provider có thể vô tình đọc một bản ghi hai lần do phân trang, dữ liệu nguồn trùng hoặc logic retry. Đặc biệt với incremental entity provider, mỗi page hoặc event nên chứa một entity ref tối đa một lần.

Ở các phiên bản hiện hành có xử lý trường hợp duplicate trong page, bản cuối cùng được giữ và warning được ghi. Nếu thứ tự các bản ghi không ổn định, nội dung entity có thể thay đổi qua mỗi lần ingest. Đây không phải cơ chế chọn nguồn dữ liệu đáng tin cậy; provider vẫn phải deduplicate trước khi gửi dữ liệu.

### 5.3. Hai provider cùng claim một entity ref

Mỗi Entity Provider có định danh ổn định và quản lý tập entity của riêng nó. Catalog theo dõi entity nào thuộc provider nào; hai provider không được cùng phát một entity. Ví dụ:

- GitHubDiscoveryProvider phát component:default/checkout-api.
- CMDBProvider cũng phát component:default/checkout-api.

Đây là xung đột ownership. Catalog không có quy tắc “provider nào mới hơn thì thắng” để hợp nhất hai bản ghi thành một entity. Cần thiết kế lại ranh giới nguồn sở hữu.

### 5.4. Trùng nghiệp vụ nhưng khác entity ref

Hai hệ thống có thể phát:

- component:default/checkout-api
- component:default/checkout-service

Catalog coi đây là hai entity khác nhau. Tuy nhiên, về nghiệp vụ chúng có thể là cùng một dịch vụ. Loại trùng này khó phát hiện bằng uniqueness constraint; cần đối chiếu business identifier, repository URL, cloud resource ID hoặc mã dịch vụ chuẩn.

## 6. Chọn một nguồn có thẩm quyền cho mỗi entity

Trước khi viết provider, hãy thống nhất ai sở hữu dữ liệu nào. Một mô hình có thể là:

| Loại thông tin | Nguồn có thẩm quyền | Ví dụ |
| --- | --- | --- |
| Tên, mô tả và vòng đời dịch vụ | Repository metadata hoặc service registry | metadata.name, description, lifecycle |
| Nhóm owner | Hệ thống quản lý tổ chức/IdP | Group, User, membership |
| Trạng thái triển khai | CI/CD | Build, deployment, environment |
| Tài nguyên hạ tầng | CMDB hoặc cloud inventory | Database, cluster, queue |
| API contract | Repository OpenAPI/AsyncAPI | API definition và version |

Nếu nhiều nguồn có thông tin bổ sung cho cùng một dịch vụ, có ba cách thiết kế:

1. **Chọn một nguồn làm chủ sở hữu entity.** Provider hoặc location đó phát entity chính; dữ liệu còn lại được dùng trong một bước enrich có kiểm soát hoặc hiển thị qua tích hợp khác.
2. **Hợp nhất dữ liệu trước khi phát entity.** Một provider gọi các nguồn cần thiết, áp dụng quy tắc precedence theo từng trường, rồi phát đúng một entity chuẩn hóa.
3. **Tạo entity riêng khi thực thể thực sự khác nhau.** Chỉ dùng namespace hoặc kind khác nếu chúng biểu diễn hai đối tượng khác nhau, không dùng namespace để che giấu bản sao.

Ví dụ, repository có thể là nguồn chuẩn cho tên, mô tả và owner; CMDB bổ sung cloud resource ID; CI/CD cung cấp trạng thái triển khai động. Không nên để cả ba hệ thống độc lập cùng phát một Component ref.

### 6.1. Quy tắc precedence phải rõ theo từng trường

Nếu buộc phải hợp nhất nhiều nguồn, hãy ghi rõ:

- Nguồn nào quyết định metadata.name, namespace và kind.
- Nguồn nào có quyền cập nhật spec.owner.
- Nguồn nào quản lý lifecycle, system, domain và tags.
- Trường nào do Catalog processor suy ra, trường nào do provider khai báo.
- Điều gì xảy ra khi một nguồn thiếu dữ liệu hoặc ngừng hoạt động.

Không dùng quy tắc “giá trị khác rỗng thì ghi đè” một cách chung chung. Ví dụ owner từ CMDB có thể cũ hơn owner trong repository; nếu ghi đè mù quáng, dữ liệu hiển thị sẽ sai dù cả hai nguồn đều hoạt động bình thường.

### 6.2. Định danh provider phải ổn định

Provider cần một tên định danh ổn định, duy nhất trong Catalog runtime. Tên provider không nên thay đổi mỗi lần deploy hoặc theo thời gian chạy, vì Catalog dùng nó để theo dõi tập entity mà provider quản lý.

Nếu một provider quản lý nhiều tenant hoặc vùng dữ liệu, hãy xác định rõ mỗi provider instance tương ứng với tập nào. Không tạo nhiều instance có định danh giống nhau nhưng phạm vi dữ liệu chồng lấn.

## 7. Xử lý metadata lỗi theo mức độ nghiêm trọng

Không phải lỗi metadata nào cũng nên khiến entity bị loại bỏ ngay. Hãy phân loại:

| Loại lỗi | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| Lỗi cú pháp | YAML thụt lề sai, thiếu dấu hai chấm | Sửa tại repository/nguồn; theo dõi lỗi parse |
| Thiếu định danh bắt buộc | Thiếu kind hoặc metadata.name | Không thể tạo entity hợp lệ; sửa descriptor |
| Sai hình dạng/type | metadata.tags là string thay vì array | Sửa schema nguồn hoặc mapping trong provider |
| Kind không được phép | Provider phát Group nhưng Catalog rules không cho phép | Điều chỉnh rules theo chính sách hoặc sửa loại entity |
| Entity ref không hợp lệ | Owner reference sai định dạng hoặc tên không hợp lệ | Chuẩn hóa dữ liệu và kiểm tra trước khi phát |
| Quan hệ không tìm thấy đích | spec.owner trỏ tới Group chưa được đồng bộ | Xử lý như lỗi liên kết mềm; đồng bộ owner hoặc cảnh báo |
| Nguồn tạm thời không khả dụng | Git/CMDB timeout | Retry có backoff, giữ dữ liệu tốt trước đó và phát cảnh báo |

### 7.1. Lỗi cứng và lỗi mềm

**Lỗi cứng** là trường hợp dữ liệu không đáp ứng hình dạng/hợp đồng mà hệ thống cần để đọc an toàn. Ví dụ metadata.name sai kiểu hoặc cấu trúc bắt buộc không parse được. Những lỗi này có thể khiến quá trình xử lý entity thất bại.

**Lỗi mềm** là vấn đề phụ thuộc vào dữ liệu hoặc quan hệ thay đổi theo thời gian. Ví dụ spec.owner tham chiếu Group hiện chưa có trong Catalog, hoặc một quan hệ dependsOn trỏ tới dịch vụ đang được chuyển đổi. Processor không nên ném lỗi cứng chỉ vì entity đích chưa xuất hiện.

Catalog là hệ thống eventually consistent: dữ liệu từ các nguồn được đồng bộ và xử lý dần. Nếu một processor từ chối entity chỉ vì một relation tạm thời chưa có đích, entity có thể bị lỗi ingest dù descriptor của nó không thay đổi và vẫn hợp lệ về cấu trúc. Thay vào đó, hãy cho entity đi qua pipeline, phát hiện quan hệ thiếu bằng kiểm tra bên ngoài hoặc hiển thị cảnh báo để owner sửa.

### 7.2. Đặt validation ở đúng lớp

- **Nguồn dữ liệu:** kiểm tra trường bắt buộc, mapping và định danh trước khi phát entity.
- **Entity Provider:** chuẩn hóa dữ liệu ngoài, loại trùng, áp dụng quy tắc nguồn sở hữu và quản lý retry.
- **Catalog policy:** kiểm tra quy tắc hình dạng và loại entity được phép.
- **Processor:** làm giàu, tạo relation, phát child entity hoặc báo lỗi cứng khi hợp đồng dữ liệu thực sự bị vi phạm.
- **Job kiểm tra chất lượng riêng:** phát hiện owner không tồn tại, relation đứt, tag không theo chuẩn, duplicate nghiệp vụ hoặc metadata cũ.
- **UI/notification:** thông báo cho nhóm sở hữu và hướng dẫn sửa nguồn.

Không gọi Catalog API hoặc hệ thống ngoài cho từng entity bên trong processor chỉ để xác minh quan hệ. Việc đó làm chậm processing loop và tạo phụ thuộc ẩn giữa các entity.

### 7.3. Kiểm tra Catalog rules khi một kind bị từ chối

Catalog có danh sách kind được phép nạp. Cấu hình mặc định cho phép Component, API và Location. Nếu tổ chức khai báo catalog.rules, danh sách mới sẽ thay thế danh sách mặc định; vì vậy cần thêm lại những kind mặc định vẫn muốn sử dụng.

Ví dụ cho phép thêm Template và Group:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, Location, Template, Group]
~~~

Nếu catalog.rules là mảng rỗng, không có kind nào được phép nạp qua các rule đó. Một entity có descriptor đúng cấu trúc vẫn có thể bị từ chối nếu kind không nằm trong policy. Hãy kiểm tra rule toàn cục và rule riêng của location trước khi thay đổi processor.

## 8. Ví dụ: hai nguồn cùng cung cấp checkout-api

Giả sử Git và CMDB đều có dữ liệu về dịch vụ Checkout.

Nguồn Git:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  namespace: default
  description: API xử lý thanh toán của đơn hàng
  annotations:
    github.com/project-slug: acme/checkout-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
~~~

Nguồn CMDB cũng muốn phát:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  namespace: default
  annotations:
    inventory.example.com/resource-id: svc-00421
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-operations
~~~

Hai descriptor có cùng entity ref component:default/checkout-api, nhưng bất đồng về owner. Nếu cả hai provider đều phát entity này, Catalog gặp xung đột quyền sở hữu.

Một cách giải quyết:

1. Git là nguồn có thẩm quyền cho entity Component và spec.owner.
2. CMDB không phát thêm Component trùng ref.
3. Provider tích hợp CMDB cung cấp dữ liệu bổ sung theo một thiết kế hợp nhất có kiểm soát, hoặc phát một Resource riêng nếu bản ghi CMDB thực sự đại diện cho một tài nguyên khác.
4. Nếu cần lưu resource-id trên Component, chỉ một pipeline được chọn làm nơi cập nhật trường đó; quy tắc precedence và trách nhiệm cập nhật phải được ghi rõ.

Không có một lựa chọn tự động an toàn giữa hai owner. Cần chủ dữ liệu xác nhận ai chịu trách nhiệm thực tế rồi mới sửa mapping.

## 9. Provider mutation: cập nhật và xóa đúng tập entity

Entity Provider giao tiếp với Catalog qua EntityProviderConnection. Provider thường gửi hai loại mutation:

| Mutation | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| full | Thay thế toàn bộ tập entity do provider đó quản lý bằng tập mới | Nguồn nhỏ, dễ lấy toàn bộ dữ liệu trong một lần đồng bộ |
| delta | Thêm/cập nhật một số entity và loại bỏ một số entity cụ thể | Webhook hoặc nguồn có sự kiện thay đổi |

Ví dụ mutation dạng delta:

~~~ts
await connection.applyMutation({
  type: 'delta',
  added: [updatedCheckoutEntity],
  removed: [],
});
~~~

Khi một entity bị xóa khỏi nguồn:

~~~ts
await connection.applyMutation({
  type: 'delta',
  added: [],
  removed: [removedCheckoutEntity],
});
~~~

Các đoạn code trên minh họa hình thức mutation; implementation thực tế cần cung cấp đúng kiểu DeferredEntity/entity reference và location key theo phiên bản API đang dùng.

### 9.1. Khi nào dùng full và delta?

- full phù hợp khi provider có thể lấy toàn bộ snapshot, chuẩn hóa và gửi lại tập entity hiện tại.
- delta phù hợp khi nguồn phát event đáng tin cậy và provider có thể xác định chính xác entity được thêm, cập nhật hoặc xóa.
- Nếu dùng delta nhưng backend ngừng hoạt động đúng lúc event DELETE đến, có thể bỏ lỡ sự kiện và Catalog giữ dữ liệu cũ. Cần có cơ chế reconcile định kỳ hoặc nguồn sự thật để đối soát.
- Với nguồn rất lớn có phân trang, cân nhắc incremental entity provider để đọc theo từng burst và quản lý việc đánh dấu/xóa theo chu kỳ.

Không phát một batch khổng lồ chỉ để đơn giản hóa code nếu nó làm nghẽn processing queue. Cũng không chọn delta nếu nguồn không có cách khôi phục các event bị bỏ lỡ.

### 9.2. Deduplicate trước khi gọi mutation

Trước khi phát dữ liệu, provider nên:

1. Chuẩn hóa kind, namespace và name.
2. Tạo entity ref chuẩn cho từng bản ghi.
3. Gom các bản ghi cùng ref.
4. Áp dụng quy tắc chọn bản ghi hoặc hợp nhất trường đã được thống nhất.
5. Ghi log các trường hợp trùng kèm nguồn và định danh bản ghi.
6. Chỉ phát một entity cho mỗi ref trong batch/page/event.

Không dùng “bản cuối cùng trong mảng” làm quy tắc precedence nếu thứ tự API nguồn không ổn định. Khi hai bản khác nhau, hãy phát hiện xung đột và giải quyết theo nguồn có thẩm quyền.

## 10. Orphan, provider bị gỡ và thao tác xóa

Orphan là entity từng được tạo ra trong quan hệ cha-con của processing graph nhưng không còn được parent nào phát ra hoặc tham chiếu trong graph nội bộ.

Ví dụ, một Location trỏ tới file chứa Component. Khi sửa Location và bỏ dòng target của file đó, Component có thể trở thành orphan nếu không còn parent nào khác giữ nó.

### 10.1. Orphan khác với lỗi parse

- Nếu parent ngừng phát child, child có thể trở thành orphan.
- Nếu một file bị xóa hoặc không thể đọc do lỗi, đây là lỗi ingestion/processing của nguồn; không nên mặc định coi là orphan.
- Nếu Entity Provider xóa một entity khỏi tập của mình, Catalog áp dụng cơ chế xóa theo ownership của provider; entity và dữ liệu dẫn xuất có thể bị xóa nếu không còn parent khác giữ chúng.

### 10.2. Chiến lược orphan

Mặc định, Catalog tự động dọn entity orphan. Có thể giữ orphan để điều tra bằng cấu hình:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

Đây là lựa chọn vận hành có chủ đích: giữ orphan giúp kiểm tra và phục hồi, nhưng cũng có thể làm Catalog lưu lại nhiều entity đã lỗi thời. Cần có quy trình rà soát và xóa sau khi xác minh.

Một trường hợp khác là provider từng được cài nhưng sau đó bị gỡ khỏi backend. Mặc định, entity do provider đó cung cấp sẽ được xóa. Nếu cần giữ dữ liệu khi provider không còn chạy, có thể cấu hình:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

Không dùng hai tùy chọn này thay thế cho quy trình ownership. Nếu provider bị gỡ do migration, nên có kế hoạch chuyển dữ liệu và xác nhận provider mới đã nhận trách nhiệm trước khi loại bỏ provider cũ.

### 10.3. Xóa entity đang được cập nhật từ nguồn

Xóa entity trực tiếp bằng UID trong Catalog API phù hợp với orphan entity. Nếu entity vẫn đang được Location hoặc Provider quản lý, nó có thể xuất hiện trở lại ở lần đồng bộ tiếp theo.

Để xóa một entity đang được quản lý, cần loại bỏ nó khỏi nguồn có thẩm quyền hoặc unregister Location sở hữu nó. Với static location khai báo trong app-config.yaml, phải xóa location khỏi cấu hình. Xóa bản ghi trong database không sửa được nguồn gốc và thường không giải quyết vấn đề lâu dài.

## 11. Phát hiện và điều tra lỗi

### 11.1. Trên trang entity

Khi đặt EntityProcessingErrorsPanel trên trang entity, người dùng có thể xem thông tin lỗi xử lý được gắn với entity. Đây là cách giúp owner thấy lỗi metadata ngay trong ngữ cảnh dịch vụ.

Một thông báo hữu ích cần cho biết:

- Entity ref bị ảnh hưởng.
- Location hoặc nguồn tạo ra entity.
- Trường/đường dẫn dữ liệu gặp vấn đề.
- Lý do validation hoặc processing thất bại.
- Cách sửa tại nguồn và nhóm chịu trách nhiệm.

### 11.2. Log và Catalog error events

Catalog phát error events qua Events backend plugin. Có thể dùng module logging của Catalog để ghi các lỗi này hoặc đăng ký subscriber riêng để tạo cảnh báo/ticket.

Ví dụ khởi tạo module log:

~~~ts
const backend = createBackend();
backend.add(import('@backstage/plugin-events-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-logs'));
backend.start();
~~~

Đây là ví dụ cho backend system hiện hành. Với ứng dụng legacy, cách đăng ký plugin/module có thể khác theo phiên bản.

Subscriber riêng có thể nhận topic lỗi Catalog và xử lý theo chính sách tổ chức, chẳng hạn ghi log có cấu trúc hoặc gửi cảnh báo đến hệ thống quản lý sự cố. Không nên gửi nội dung bí mật của descriptor hoặc credential trong event/notification.

### 11.3. Các câu hỏi điều tra theo thứ tự

| Câu hỏi | Nơi kiểm tra |
| --- | --- |
| Entity ref là gì? | kind, metadata.namespace, metadata.name |
| Nguồn gốc entity ở đâu? | Location annotation, origin location và provider ID |
| Có bản sao nào khác không? | Tìm ref trong các location/provider và hệ thống nguồn |
| Lỗi ở ingestion hay processing? | Provider log, Catalog processing errors, event logs |
| Có bị policy từ chối không? | Catalog rules và loại entity được phép |
| Owner có tồn tại không? | Entity Group/User và relation được tạo |
| Entity có orphan không? | Annotation backstage.io/orphan và parent/source graph |
| Vì sao entity xuất hiện lại sau khi xóa? | Nguồn Location hoặc Provider vẫn đang phát entity |

Để xác định nguồn, không chỉ nhìn metadata.name. Hãy kết hợp entity ref với location/origin và provider ownership.

## 12. Bảo vệ chất lượng dữ liệu khi mở rộng nguồn

Khi Catalog kết nối thêm Git, LDAP, CMDB, cloud inventory và các hệ thống DevOps, nên thiết lập các kiểm soát sau:

### 12.1. Chuẩn hóa hợp đồng dữ liệu

- Quy định namespace mặc định và naming convention.
- Thống nhất format entity ref và cách chuẩn hóa chữ thường.
- Quy định các trường bắt buộc theo từng kind.
- Chuẩn hóa owner reference, lifecycle, system và domain.
- Gắn annotation nguồn gốc ổn định để có thể truy vết.

### 12.2. Quản lý quyền sở hữu nguồn

- Mỗi entity ref chỉ có một provider/location có trách nhiệm phát dữ liệu gốc.
- Ghi rõ nguồn có thẩm quyền cho từng trường.
- Có quy trình chuyển giao ownership giữa các provider.
- Không cho hai integration độc lập cùng cập nhật một ref nếu chưa có cơ chế hợp nhất được kiểm soát.

### 12.3. Kiểm tra trước và sau ingestion

- Kiểm tra YAML/schema trước khi merge vào repository.
- Deduplicate theo entity ref trước khi gửi batch.
- Theo dõi lỗi parse, policy và processor.
- Kiểm tra relation đứt và owner không tồn tại bằng job riêng.
- Theo dõi entity orphan và các provider không còn phát dữ liệu.
- Đối soát snapshot nguồn với Catalog theo chu kỳ.

### 12.4. Vận hành an toàn

Provider thường cần token để đọc SCM, CMDB hoặc IdP. Cấp quyền chỉ đọc nếu không cần ghi; giới hạn repository/organization; quản lý token bằng secret manager; đặt timeout, retry và backoff; không log token hoặc toàn bộ payload nhạy cảm.

Nếu cho phép người dùng đăng ký URL location, cần giới hạn loại URL và phạm vi backend được phép đọc. Catalog URL reader và location analysis có thể truy cập tài nguyên bên ngoài trong ngữ cảnh backend; cấu hình backend.reading.allow và quyền catalog.location.analyze cần được giới hạn theo threat model của hệ thống.

## 13. Checklist xử lý sự cố

Khi entity bị lỗi, trùng hoặc không còn cập nhật, có thể dùng checklist:

- [ ] Xác định entity ref đầy đủ: kind, namespace và name.
- [ ] Xác định Location/provider đang sở hữu entity.
- [ ] Kiểm tra lỗi cú pháp, schema, kind rules và kiểu dữ liệu.
- [ ] Tìm bản sao có cùng entity ref ở các location và provider khác.
- [ ] Kiểm tra provider có phát trùng trong cùng page/batch/event không.
- [ ] Kiểm tra có nhiều provider cùng claim một entity ref không.
- [ ] Xác định nguồn có thẩm quyền và quy tắc precedence theo trường.
- [ ] Phân loại lỗi cứng hay lỗi quan hệ mềm.
- [ ] Kiểm tra entity processing errors, event logs và orphan annotation.
- [ ] Sửa tại nguồn sở hữu; chỉ xóa entity sau khi xác minh không còn nguồn phát lại.
- [ ] Chạy lại đồng bộ hoặc chờ processing/stitching hoàn tất rồi xác nhận trên Catalog API/UI.

## 14. Bài tập thực hành

### Bài tập A — Phân biệt entity trùng

Catalog nhận bốn descriptor:

| Bản ghi | kind | namespace | name |
| --- | --- | --- | --- |
| A | Component | default | checkout-api |
| B | Component | default | Checkout-API |
| C | API | default | checkout-api |
| D | Component | payments | checkout-api |

Yêu cầu:

1. Bản ghi nào có cùng entity ref theo quy tắc mặc định?
2. Bản ghi nào là entity khác nhưng có thể gây nhầm lẫn?
3. Nếu A và B đến từ hai location, bạn sẽ điều tra nguồn nào có thẩm quyền ra sao?

**Gợi ý:** A và B trùng ref vì tên so sánh không phân biệt hoa thường. C khác kind; D khác namespace. Hãy xác định location/origin của A và B trước khi quyết định bản nào cần sửa.

### Bài tập B — Hai provider cùng phát một Component

Provider Git phát:

~~~yaml
kind: Component
metadata:
  name: orders-api
  namespace: default
spec:
  owner: group:default/team-orders
~~~

Provider CMDB phát:

~~~yaml
kind: Component
metadata:
  name: orders-api
  namespace: default
spec:
  owner: group:default/platform
~~~

Yêu cầu:

1. Xác định entity ref và vấn đề ownership.
2. Chọn nguồn nào là authoritative source cho owner và giải thích.
3. Thiết kế cách lấy resource ID từ CMDB mà không tạo thêm một Component trùng.
4. Nêu cách phát hiện provider đang phát entity trùng trong cùng một page.

### Bài tập C — Xử lý lỗi owner chưa tồn tại

Một Component hợp lệ về cú pháp khai báo:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: report-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-analytics
~~~

Nhưng Group team-analytics chưa được đồng bộ vào Catalog.

Yêu cầu:

1. Vì sao đây có thể là lỗi quan hệ mềm?
2. Vì sao processor không nên truy vấn Catalog cho từng entity để ném lỗi cứng khi Group chưa tồn tại?
3. Đề xuất một job hoặc UI warning để thông báo owner reference chưa được giải quyết.
4. Nếu Group được nạp sau đó, quan hệ có thể được hoàn thiện như thế nào trong các vòng processing tiếp theo?

### Bài tập D — Entity biến mất sau khi provider bị gỡ

Một provider cmdb-services được loại khỏi backend sau khi nhóm nền tảng chuyển sang tích hợp mới. Một số Component do provider cũ tạo ra cũng biến mất.

Yêu cầu:

1. Giải thích vì sao entity có thể bị xóa khi provider không còn được cấu hình.
2. Phân biệt orphanProviderStrategy với orphanStrategy.
3. Đề xuất trình tự chuyển ownership sang provider mới mà không để Catalog mất dữ liệu ngoài ý muốn.
4. Giải thích vì sao xóa entity bằng UID khi nguồn vẫn phát nó sẽ không giải quyết vấn đề.

## 15. Ghi nhớ

Catalog là hệ thống đồng bộ dữ liệu có nhiều giai đoạn: **ingestion, processing và stitching**. Entity được định danh bằng bộ ba **kind**, namespace và name; trùng tên hiển thị chưa chắc trùng entity ref, nhưng cùng ref phải có một nguồn sở hữu rõ ràng. Entity Provider quản lý tập dữ liệu từ nguồn; Processor biến đổi và làm giàu entity trong processing loop.

Khi xử lý metadata lỗi, hãy phân biệt lỗi cấu trúc với lỗi quan hệ mềm. Khi xử lý entity trùng, hãy deduplicate theo ref và xác định nguồn có thẩm quyền. Khi xử lý xóa hoặc orphan, hãy sửa ở đúng Location/Provider để dữ liệu không xuất hiện trở lại. Một Catalog đáng tin cậy cần có hợp đồng metadata, ownership nguồn, quan sát lỗi và quy trình chuyển giao dữ liệu rõ ràng.

## Tài liệu chính thức để đối chiếu

- [The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/)
- [Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
