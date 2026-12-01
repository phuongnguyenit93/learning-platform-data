# Tìm kiếm, phân loại và lọc dịch vụ theo ngữ cảnh sử dụng

Service catalog là nơi developer khám phá các dịch vụ, thành phần, template và năng lực đã được tổ chức ghi nhận. Catalog chỉ hữu ích khi người dùng tìm được đúng thông tin cho công việc đang làm. Một danh sách dài các service với tên kỹ thuật, nhãn tùy ý và bộ lọc khó hiểu có thể chứa đầy đủ dữ liệu nhưng vẫn không giúp developer trả lời những câu hỏi thực tế: “Tôi nên dùng dịch vụ nào để phát sự kiện?”, “Ai sở hữu API này?”, “Thành phần nào đã được hỗ trợ cho production?” hoặc “Có template nào phù hợp với workload Java của team tôi?”.

Vì vậy, tìm kiếm và phân loại trong Internal Developer Platform (IDP) cần bắt đầu từ ngữ cảnh sử dụng. Developer có thể tìm theo tên, capability, công việc, loại workload, owner, môi trường, mức độ hỗ trợ hoặc quan hệ phụ thuộc. Hệ thống cần kết hợp metadata có cấu trúc, taxonomy ổn định, tìm kiếm văn bản, bộ lọc và cách xếp hạng phù hợp. Mục tiêu là giúp người dùng tìm thấy lựa chọn có thể sử dụng, hiểu vì sao lựa chọn đó phù hợp và biết bước tiếp theo để sử dụng nó.

Bài viết trình bày cách tổ chức metadata, thiết kế taxonomy và facets, xây dựng luồng tìm kiếm, áp dụng ngữ cảnh vào ranking, xử lý trường hợp không có kết quả, bảo vệ dữ liệu và đo chất lượng discovery trong service catalog.

## Bắt đầu từ nhiệm vụ của developer

Người dùng hiếm khi nghĩ về catalog theo cấu trúc dữ liệu nội bộ. Họ thường bắt đầu từ một nhiệm vụ hoặc một câu hỏi. Ví dụ:

- “Tôi cần một message broker để xử lý sự kiện bất đồng bộ.”
- “Dịch vụ nào đang sở hữu endpoint `/v1/payments`?”
- “Có database nào được phê duyệt cho dữ liệu production không?”
- “Tôi muốn tạo một worker Python có logging và deployment chuẩn.”
- “Những service nào thuộc team `payments` và đang chạy ở production?”
- “Dịch vụ nào cung cấp identity hoặc secrets cho ứng dụng?”
- “Một service đang phụ thuộc vào những hệ thống nào?”

Các câu hỏi này thể hiện nhiều kiểu ý định khác nhau. Có câu tìm một thực thể đã biết; có câu khám phá theo capability; có câu lọc theo thuộc tính; có câu truy tìm quan hệ hoặc người chịu trách nhiệm. Một ô tìm kiếm chỉ khớp chuỗi tên service sẽ không giải quyết đủ các trường hợp đó.

### Nhận diện ý định tìm kiếm

Có thể nhóm các nhiệm vụ discovery như sau:

| Ý định | Ví dụ câu hỏi | Kết quả cần ưu tiên |
| --- | --- | --- |
| Tìm thực thể đã biết | “ledger-api”, “Kafka cluster dev” | Kết quả khớp tên, alias, ID hoặc endpoint |
| Tìm theo capability | “event streaming”, “feature flag”, “secret management” | Service hoặc platform capability cung cấp chức năng đó |
| Tìm theo loại workload | “HTTP service”, “scheduled job”, “data pipeline” | Template và service phù hợp với dạng workload |
| Tìm theo owner | “service của team payments” | Các thực thể do team đó sở hữu |
| Tìm theo trạng thái hỗ trợ | “database được hỗ trợ production” | Resource có lifecycle, support tier và environment phù hợp |
| Tìm theo quan hệ | “service gọi customer-profile” | Dependency, consumer, provider và resource liên quan |
| Tìm theo hướng dẫn | “cách rotate secret” | Tài liệu, runbook hoặc workflow liên quan |

Ý định có thể được suy ra từ truy vấn, bộ lọc được chọn, trang hiện tại hoặc ngữ cảnh repository. Tuy nhiên, suy luận chỉ nên hỗ trợ xếp hạng và gợi ý. Các điều kiện quan trọng như quyền truy cập, environment được phép hoặc trạng thái hỗ trợ phải được thể hiện rõ và kiểm tra bằng dữ liệu chuẩn.

## Mô hình dữ liệu cho discovery

Chất lượng tìm kiếm phụ thuộc trực tiếp vào chất lượng metadata. Trước khi thiết kế ranking, cần xác định catalog lưu những loại thực thể nào, mỗi loại có thuộc tính gì, thuộc tính nào là chuẩn và quan hệ giữa chúng ra sao.

### Phân biệt thực thể, thuộc tính và quan hệ

Một catalog có thể chứa nhiều loại thực thể:

| Loại thực thể | Ví dụ | Mục đích discovery |
| --- | --- | --- |
| Service | `ledger-api`, `customer-profile` | Tìm dịch vụ đang được phát triển hoặc vận hành |
| API | `Payments API`, `Customer API` | Tìm hợp đồng giao tiếp và endpoint |
| Component | `payment-worker`, `fraud-detector` | Tìm thành phần trong một hệ thống |
| Resource | Database, queue, bucket, namespace | Tìm tài nguyên hạ tầng và chủ sở hữu |
| Template | `http-service`, `batch-worker` | Tìm điểm bắt đầu để tạo workload |
| Capability | Event streaming, secrets, observability | Tìm năng lực nền tảng theo nhu cầu |
| Team | `payments-platform`, `identity` | Tìm owner và nhóm hỗ trợ |
| Documentation | Runbook, onboarding guide, architecture decision | Tìm hướng dẫn liên quan |

Thuộc tính mô tả một thực thể, ví dụ tên, mô tả, owner, lifecycle, runtime, criticality hoặc môi trường. Quan hệ mô tả cách các thực thể liên kết, ví dụ service gọi API, service sử dụng database, component thuộc system hoặc team sở hữu service. Không nên biến quan hệ thành chuỗi tag vì catalog sẽ khó truy vấn tác động và khó duy trì tính nhất quán.

### Chọn metadata có giá trị cho tìm kiếm

Metadata nên trả lời câu hỏi người dùng thực sự đặt ra. Một service record có thể gồm:

| Nhóm metadata | Trường gợi ý | Ví dụ |
| --- | --- | --- |
| Nhận diện | `name`, `display_name`, `description`, `aliases`, `entity_type` | `ledger-api`, “Ledger API”, “ghi sổ giao dịch” |
| Phân loại | `domain`, `capability`, `system`, `tags` được kiểm soát | `payments`, `ledger`, `transaction-processing` |
| Ownership | `owner_team`, `support_channel`, `on_call` hoặc tham chiếu tới lịch trực | `payments-platform` |
| Công nghệ | `runtime`, `language`, `framework`, `protocol`, `data_store` | `java`, `spring`, `http`, `postgresql` |
| Vận hành | `lifecycle`, `criticality`, `support_tier`, `environment` | `production`, `tier-1` |
| Tuân thủ | `data_classification`, `policy_profile`, `certification` | `internal`, `production-approved` |
| Khám phá | `search_keywords`, `documentation_url`, `repository_url` | Từ đồng nghĩa, hướng dẫn, mã nguồn |
| Thời gian | `created_at`, `updated_at`, `last_verified_at` | Thời điểm metadata được xác nhận gần nhất |

Không phải mọi trường đều cần xuất hiện trong kết quả tìm kiếm. Một số trường phục vụ lọc; một số chỉ dùng để xếp hạng; một số chỉ hiển thị trong trang chi tiết; một số có thể nhạy cảm và không được đưa vào index công khai.

Ví dụ record minh họa:

```yaml
apiVersion: catalog.platform.example/v1
kind: Service
metadata:
  name: ledger-api
  displayName: Ledger API
  description: API ghi nhận và truy vấn bút toán thanh toán
  aliases:
    - ledger service
    - transaction ledger
  domain: payments
  capabilities:
    - transaction-processing
    - ledger-query
  ownerTeam: payments-platform
  lifecycle: active
  criticality: high
  supportTier: tier-1
spec:
  runtime: java
  framework: spring-boot
  protocols:
    - http
  environments:
    - development
    - staging
    - production
  documentation:
    - title: API reference
      url: https://docs.example.invalid/ledger-api
  repository: https://git.example.invalid/payments/ledger-api
```

Đây là cấu trúc minh họa. Tên trường, schema và URL thực tế cần theo hợp đồng catalog của tổ chức. Các giá trị phân loại như `domain`, `lifecycle`, `criticality` và `supportTier` nên được kiểm tra bằng schema hoặc registry để tránh mỗi team tự đặt một cách.

### Metadata phải có owner và nguồn chuẩn

Metadata không tự duy trì. Một trường như `ownerTeam` có thể lấy từ cấu hình repository hoặc hệ thống quản lý team; `runtime` có thể lấy từ manifest; `lifecycle` và `criticality` có thể cần owner xác nhận; `last_verified_at` do quy trình đồng bộ cập nhật.

Với mỗi trường quan trọng, hãy xác định:

- nguồn dữ liệu có thẩm quyền;
- nhóm hoặc service chịu trách nhiệm;
- quy tắc cập nhật và đồng bộ;
- cách xác thực giá trị;
- thời hạn được coi là còn mới;
- hành vi khi thiếu, sai hoặc quá hạn.

Không nên cho phép nhiều nguồn cùng ghi một trường mà không có quy tắc ưu tiên. Ví dụ, owner team được khai báo trong repository có thể không còn đúng sau khi tái cơ cấu. Catalog cần có quy trình xác minh và xử lý xung đột, không chỉ chọn giá trị cập nhật gần nhất.

## Taxonomy: phân loại bằng ngôn ngữ chung

Taxonomy là hệ thống phân loại có cấu trúc, giúp các nhóm mô tả service và capability theo cùng một cách. Nó khác với một tập tag tự do. Tag có thể hữu ích cho nhãn linh hoạt, nhưng nếu mọi team tự tạo từ đồng nghĩa như `messaging`, `message-bus`, `event-queue` và `streaming-platform` thì người dùng không biết nên lọc theo giá trị nào.

Một taxonomy hợp lý cần:

- phản ánh cách developer tìm và phân biệt năng lực;
- có định nghĩa rõ cho từng category và giá trị;
- tránh trộn lẫn các chiều phân loại khác nhau;
- cho phép mở rộng mà không phá vỡ giá trị hiện có;
- có owner quản trị, quy trình đề xuất và loại bỏ giá trị;
- hỗ trợ alias hoặc synonym khi nhiều thuật ngữ có cùng ý nghĩa.

### Phân loại theo nhiều chiều

Không nên cố gắng tạo một cây thư mục duy nhất cho mọi loại thông tin. Một service có thể đồng thời thuộc domain `payments`, cung cấp capability `transaction-processing`, chạy runtime `java`, có lifecycle `production` và support tier `tier-1`. Đây là các chiều độc lập và nên được biểu diễn thành thuộc tính hoặc facets riêng.

Ví dụ taxonomy:

| Chiều phân loại | Giá trị minh họa | Câu hỏi được hỗ trợ |
| --- | --- | --- |
| Domain | `payments`, `identity`, `commerce`, `data` | Service phục vụ miền nghiệp vụ nào? |
| Capability | `event-streaming`, `secret-management`, `feature-flags` | Service cung cấp khả năng gì? |
| Entity type | `service`, `api`, `database`, `template`, `documentation` | Tôi đang tìm loại thực thể nào? |
| Workload type | `http-api`, `worker`, `batch`, `frontend`, `data-pipeline` | Tôi đang xây loại workload nào? |
| Runtime | `java`, `nodejs`, `python`, `go` | Nền tảng hỗ trợ công nghệ nào? |
| Lifecycle | `experimental`, `active`, `deprecated`, `retired` | Có nên bắt đầu dùng hoặc tiếp tục dùng không? |
| Support tier | `community`, `standard`, `tier-1` | Mức hỗ trợ và cam kết ra sao? |
| Environment | `development`, `staging`, `production` | Năng lực có sẵn ở môi trường nào? |

Các chiều cần có ý nghĩa rõ. `lifecycle=production` mô tả trạng thái vòng đời của service; `environment=production` mô tả nơi một instance đang chạy hoặc nơi service được hỗ trợ. Hai khái niệm này không thể thay thế nhau. Một service có thể ở lifecycle `active` nhưng chỉ triển khai trong development; một service production có thể đang trong giai đoạn `deprecated` và cần kế hoạch chuyển đổi.

### Quản lý synonym và thuật ngữ

Developer có thể tìm bằng từ viết tắt, tên cũ, tên thương mại hoặc ngôn ngữ nghiệp vụ. Catalog nên hỗ trợ synonym có kiểm soát:

| Thuật ngữ chuẩn | Synonym hoặc cách gọi khác | Lưu ý |
| --- | --- | --- |
| `event-streaming` | event bus, streaming, event platform | Có thể cần phân biệt queue với stream nếu semantics khác nhau |
| `secret-management` | secrets, credential vault, key store | Không đưa tên secret thật vào index |
| `http-api` | REST API, web API | Không coi mọi HTTP endpoint đều là RESTful |
| `scheduled-job` | cron job, batch schedule | Phân biệt lịch chạy với workload batch tổng quát |
| `service-owner` | owner team, responsible team | Dùng một trường chuẩn cho dữ liệu owner |

Synonym nên được quản lý theo ngữ cảnh và loại thực thể. Từ “queue” có thể chỉ message queue hoặc hàng đợi công việc; việc mở rộng truy vấn cần tránh trả kết quả sai chủ đề. Nếu một synonym quá rộng, có thể dùng để gợi ý chứ không tự động thay thế truy vấn.

## Thiết kế facets và bộ lọc theo ngữ cảnh

Facet là một chiều dữ liệu có thể dùng để thu hẹp tập kết quả. Bộ lọc tốt giúp developer biến một truy vấn rộng thành danh sách lựa chọn phù hợp mà không cần biết chính xác tên service.

### Chọn bộ lọc theo quyết định của người dùng

Các bộ lọc phổ biến trong service catalog:

| Facet | Ví dụ giá trị | Khi nào hữu ích |
| --- | --- | --- |
| Loại thực thể | Service, API, Database, Template, Documentation | Khi kết quả có nhiều loại khác nhau |
| Capability | Event streaming, authentication, secrets, observability | Khi bắt đầu từ nhu cầu chức năng |
| Domain hoặc system | Payments, Identity, Commerce | Khi biết miền nghiệp vụ |
| Owner team | Payments Platform, Identity Team | Khi tìm người chịu trách nhiệm hoặc tài sản của team |
| Runtime hoặc framework | Java, Go, Python, Node.js, Spring | Khi có ràng buộc công nghệ |
| Workload type | API, Worker, Batch, Frontend, Data pipeline | Khi chọn template hoặc mô hình triển khai |
| Lifecycle | Experimental, Active, Deprecated, Retired | Khi đánh giá khả năng tiếp tục sử dụng |
| Support tier | Tier 1, Standard, Community | Khi cần biết mức hỗ trợ |
| Environment | Development, Staging, Production | Khi cần xác định nơi có thể triển khai |
| Criticality | Low, Medium, High, Critical | Khi lựa chọn theo mức độ quan trọng |

Không nên hiển thị tất cả facets cùng lúc. Hãy ưu tiên những chiều thường giúp ra quyết định, đặt bộ lọc nâng cao ở vị trí dễ mở và giữ lại các bộ lọc đã chọn để người dùng hiểu vì sao kết quả thay đổi.

### Phân biệt filter bắt buộc và tín hiệu xếp hạng

Một số điều kiện cần được áp dụng như filter cứng. Ví dụ, người dùng chỉ được xem service mà họ có quyền đọc; template đã retired không nên được đề xuất để tạo mới; một thao tác production phải tuân thủ policy production. Các điều kiện khác phù hợp hơn với ranking, chẳng hạn service được team sử dụng thường xuyên hoặc template được cập nhật gần đây.

| Loại điều kiện | Cách áp dụng | Ví dụ |
| --- | --- | --- |
| Access control | Filter trước khi trả kết quả | Chỉ hiển thị resource mà principal được phép xem metadata |
| Policy constraint | Filter hoặc chặn action theo policy | Template không được phép dùng cho production |
| User-selected facet | Filter chính xác theo lựa chọn | `runtime=java` |
| Context signal | Tăng hoặc giảm điểm phù hợp | Team hiện tại thuộc domain `payments` |
| Popularity/freshness | Ranking phụ, có giới hạn | Service được cập nhật gần đây hoặc được dùng nhiều |

Không dùng ranking để thay thế điều kiện bắt buộc. Nếu người dùng lọc `lifecycle=active`, kết quả retired không được xuất hiện chỉ vì nó phổ biến. Nếu người dùng không có quyền xem một service, không nên trả metadata nhạy cảm của service đó rồi chỉ ẩn liên kết chi tiết.

### Bộ lọc phải giải thích được

Một facet tốt có nhãn dễ hiểu, giá trị có định nghĩa, số lượng kết quả và hành vi rõ khi kết hợp với facet khác. Ví dụ, khi chọn `runtime=java` và `environment=production`, người dùng cần hiểu kết quả là những service Java có triển khai hoặc được hỗ trợ ở production theo semantics đã công bố.

Các thực hành hữu ích:

- Hiển thị số lượng kết quả cho từng giá trị khi chi phí tính toán cho phép.
- Cho phép xóa từng filter hoặc xóa toàn bộ filter.
- Giữ filter trong URL để có thể chia sẻ hoặc quay lại trạng thái trước.
- Không thay đổi giá trị facet âm thầm sau khi metadata được cập nhật.
- Phân biệt “không có dữ liệu” với “không có quyền xem dữ liệu”.
- Với facet có nhiều giá trị, hỗ trợ tìm trong danh sách thay vì buộc cuộn dài.
- Dùng nhãn và mô tả giải thích các giá trị khó hiểu như lifecycle hoặc support tier.

## Kiến trúc luồng tìm kiếm

Một luồng tìm kiếm thường gồm các bước chuẩn hóa truy vấn, xác định phạm vi, truy xuất ứng viên, áp dụng quyền và filter, xếp hạng, sau đó trả kết quả cùng metadata giải thích.

```mermaid
flowchart TD
    Q[Truy vấn và filter từ developer] --> N[Chuẩn hóa từ khóa và synonym]
    N --> C[Phân tích intent và context]
    C --> R[Truy xuất ứng viên: text và metadata]
    R --> A[Áp dụng quyền truy cập và policy]
    A --> F[Áp dụng filter đã chọn]
    F --> S[Xếp hạng theo mức phù hợp]
    S --> H[Hiển thị kết quả và facets]
    H --> E[Click, chọn, sửa truy vấn hoặc không có kết quả]
    E --> M[Telemetry và cải thiện catalog]
```

### Chuẩn hóa truy vấn

Chuẩn hóa có thể gồm chuyển chữ hoa/thường, xử lý dấu câu, khoảng trắng, tokenization, alias và synonym. Với tiếng Việt, cần cân nhắc dấu, cách viết không dấu, từ ghép và thuật ngữ kỹ thuật tiếng Anh. Một developer có thể tìm `quan ly secret`, `secret management` hoặc `vault`; hệ thống nên có cách ánh xạ phù hợp nhưng không được mở rộng truy vấn tới những chủ đề không liên quan.

Không nên loại bỏ toàn bộ ký tự đặc biệt. Tên service, package, API path và resource ID có thể chứa dấu gạch nối, dấu chấm hoặc dấu gạch dưới. Search cần nhận diện khi truy vấn có vẻ là định danh chính xác để ưu tiên exact match.

### Truy xuất ứng viên

Có thể kết hợp nhiều chiến lược:

- **Exact match:** khớp chính xác tên, alias, resource ID hoặc endpoint.
- **Prefix match:** tìm theo phần đầu tên hoặc từ khóa.
- **Full-text search:** tìm trong display name, description, documentation và capability.
- **Structured search:** tìm theo owner, domain, runtime, lifecycle hoặc các thuộc tính chuẩn.
- **Relationship search:** tìm theo dependency, consumer, provider hoặc thành phần thuộc một system.
- **Semantic retrieval:** tìm theo ý nghĩa khi câu truy vấn diễn đạt nhu cầu thay vì dùng đúng thuật ngữ metadata.

Exact match thường nên có trọng số cao khi người dùng nhập một định danh cụ thể. Semantic retrieval hữu ích cho câu hỏi như “nơi lưu credential cho workload”, nhưng cần kết hợp filter và kiểm tra để tránh trả về nội dung gần nghĩa nhưng không đáp ứng yêu cầu kỹ thuật.

### Xếp hạng theo mức phù hợp

Ranking quyết định thứ tự kết quả khi có nhiều ứng viên. Một mô hình ban đầu có thể tính điểm từ:

- độ khớp tên và alias;
- độ khớp capability và mô tả;
- loại thực thể phù hợp với intent;
- mức phù hợp với domain hoặc project hiện tại;
- lifecycle và support tier;
- độ mới và chất lượng metadata;
- mức độ phổ biến hoặc sử dụng gần đây.

Ví dụ công thức minh họa:

```text
score(result, query, context)
  = 5.0 * exact_name_match
  + 3.0 * alias_match
  + 2.5 * capability_match
  + 1.5 * description_match
  + 1.0 * context_domain_match
  + 0.5 * metadata_freshness
```

Các trọng số chỉ là điểm bắt đầu để thử nghiệm. Chúng cần được điều chỉnh dựa trên truy vấn thực tế và đánh giá của người dùng. Lifecycle hoặc policy constraint thường nên là filter hoặc guardrail, không chỉ là điểm cộng/trừ nhỏ. Không để popularity đẩy một service phổ biến nhưng đã deprecated lên trên lựa chọn được hỗ trợ.

Ranking phải có khả năng giải thích. Một kết quả có thể hiển thị “Khớp capability event streaming”, “Thuộc domain payments” hoặc “Được hỗ trợ cho production”. Giải thích giúp developer đánh giá kết quả và giúp nhóm platform tìm lỗi trong ranking.

## Sử dụng ngữ cảnh mà không làm mất quyền kiểm soát

Ngữ cảnh giúp catalog giảm số thao tác lọc. Một portal có thể biết developer đang ở project nào, repository thuộc team nào hoặc đang xem một service cụ thể. Từ đó, nó có thể gợi ý template phù hợp hoặc ưu tiên service cùng domain.

Các nguồn context có thể gồm:

- project hoặc team đang hoạt động;
- repository hiện tại và metadata đã xác minh;
- loại workload mà developer đang tạo;
- environment mục tiêu;
- role và quyền được cấp;
- trang hoặc resource đang được xem;
- các filter mà người dùng đã chọn trong phiên hiện tại.

Context cần được áp dụng theo nguyên tắc:

1. **Minh bạch:** cho biết khi kết quả được ưu tiên theo project hoặc team hiện tại.
2. **Có thể điều chỉnh:** người dùng có thể đổi project, environment hoặc bỏ context không còn phù hợp.
3. **Có thể tắt:** tìm kiếm tổng quát vẫn phải khả dụng khi người dùng muốn khám phá ngoài team của mình.
4. **Được xác minh:** project, team và quyền lấy từ danh tính hoặc metadata đáng tin cậy, không chỉ từ chuỗi người dùng nhập.
5. **Tối thiểu hóa dữ liệu:** chỉ dùng context cần thiết, tránh thu thập lịch sử hoạt động cá nhân không phục vụ discovery.

Ngữ cảnh không nên biến thành bộ lọc ẩn. Nếu portal tự giới hạn kết quả vào team hiện tại mà không thông báo, developer có thể tưởng rằng các service dùng chung không tồn tại. Hãy hiển thị chip như “Trong project payments” và cho phép chuyển sang “Tất cả catalog” khi quyền cho phép.

### Ví dụ: tìm năng lực xử lý sự kiện

Developer đang làm việc trong project `payments` và cần một nền tảng event streaming cho môi trường development. Họ nhập “event streaming”, chọn `Environment = development` và `Support tier = Standard or Tier 1`.

Hệ thống có thể thực hiện:

1. Mở rộng truy vấn bằng synonym đã duyệt như `event bus` và `streaming platform`.
2. Tìm capability `event-streaming` trong metadata và mô tả.
3. Chỉ giữ các kết quả mà developer có quyền xem.
4. Lọc theo environment và support tier đã chọn.
5. Ưu tiên service có tài liệu onboarding, owner rõ và phù hợp với domain `payments`.
6. Hiển thị lý do xếp hạng, trạng thái hỗ trợ, owner và liên kết tạo resource.

Ví dụ kết quả:

| Kết quả | Capability | Environment | Support | Vì sao phù hợp |
| --- | --- | --- | --- | --- |
| Event Hub | Event streaming | Development, Staging, Production | Tier 1 | Có tài liệu onboarding và được hỗ trợ cho project hiện tại |
| Message Queue | Message queue | Development, Staging | Standard | Phù hợp cho xử lý hàng đợi; không thay thế stream nếu cần replay dài hạn |
| Stream Sandbox Template | Tạo môi trường thử nghiệm streaming | Development | Standard | Phù hợp để thử nghiệm, không phải lựa chọn production |

Người dùng có thể xem chi tiết để hiểu retention, throughput, delivery semantics, quota, chi phí và owner trước khi chọn. Search result không nên chỉ hiện tên và một nút “Use”; nó cần đủ thông tin để phân biệt những lựa chọn có semantics khác nhau.

## Thiết kế trang kết quả và trang chi tiết

Kết quả tìm kiếm cần giúp người dùng quyết định nhanh nhưng vẫn đủ thông tin để tránh chọn nhầm. Một result card có thể gồm:

- tên và loại thực thể;
- mô tả ngắn về capability;
- owner team;
- lifecycle và support tier;
- environment hoặc runtime được hỗ trợ;
- dấu hiệu metadata đã được xác minh gần đây;
- lý do kết quả khớp truy vấn;
- hành động tiếp theo như xem chi tiết, mở tài liệu hoặc bắt đầu workflow.

Không nên đưa quá nhiều metadata vào card. Các thuộc tính nâng cao như dependency graph, policy profile, criticality hoặc lịch sử thay đổi có thể nằm trong trang chi tiết. Tuy nhiên, thông tin có ảnh hưởng tới quyết định sử dụng — ví dụ trạng thái deprecated hoặc chỉ hỗ trợ development — cần xuất hiện đủ sớm để tránh lựa chọn sai.

Trang chi tiết nên trả lời:

1. Đây là service, resource hay template gì?
2. Nó cung cấp capability nào và không phù hợp với trường hợp nào?
3. Ai sở hữu và ai hỗ trợ?
4. Có thể sử dụng ở môi trường và với loại workload nào?
5. Có policy, quota, chi phí hoặc giới hạn nào?
6. Nó phụ thuộc vào hoặc được sử dụng bởi những thành phần nào?
7. Tài liệu, runbook, repository và workflow liên quan ở đâu?
8. Metadata được cập nhật hoặc xác minh lần cuối khi nào?

## Xử lý không có kết quả và truy vấn mơ hồ

Không có kết quả là một trạng thái sản phẩm quan trọng. Nếu chỉ hiển thị “No results found”, người dùng không biết cần sửa từ khóa, đổi filter hay đề xuất năng lực mới.

Một empty state hữu ích nên:

- giữ lại truy vấn và các filter đã chọn;
- chỉ ra filter nào đang làm tập kết quả rỗng;
- gợi ý bỏ một filter hoặc thử synonym gần nghĩa;
- hiển thị các truy vấn phổ biến liên quan nếu có căn cứ;
- cung cấp đường dẫn tới taxonomy hoặc yêu cầu bổ sung catalog;
- cho phép báo metadata sai hoặc thiếu owner;
- không đề xuất kết quả người dùng không có quyền xem.

Ví dụ, khi truy vấn `python worker` không có kết quả vì filter `environment=production` đang bật, có thể gợi ý “Có 4 template Python worker cho development; bỏ filter production để xem”. Nếu không có template nào, có thể hướng dẫn tạo request cho platform team kèm loại workload, runtime và mục đích sử dụng.

Truy vấn mơ hồ cũng cần xử lý cẩn trọng. “Queue” có thể chỉ message queue hoặc hàng đợi xử lý công việc. Hệ thống có thể hiển thị nhóm kết quả theo capability hoặc hỏi người dùng chọn ngữ cảnh thay vì âm thầm quyết định.

## API và cách biểu diễn filter

Một API search nên cho phép truy vấn văn bản, filter có cấu trúc, sort, pagination và context rõ ràng. Ví dụ:

```http
GET /v1/catalog/search?q=event%20streaming
  &entityType=service
  &capability=event-streaming
  &environment=development
  &supportTier=tier-1
  &sort=relevance
```

Một response có thể chứa:

```json
{
  "query": "event streaming",
  "appliedFilters": {
    "entityType": ["service"],
    "capability": ["event-streaming"],
    "environment": ["development"],
    "supportTier": ["tier-1"]
  },
  "total": 1,
  "items": [
    {
      "id": "service:event-hub",
      "name": "event-hub",
      "displayName": "Event Hub",
      "entityType": "service",
      "ownerTeam": "platform-messaging",
      "lifecycle": "active",
      "supportTier": "tier-1",
      "matchedOn": ["capability", "description"]
    }
  ],
  "facets": {
    "environment": [
      {"value": "development", "count": 1},
      {"value": "staging", "count": 1}
    ]
  }
}
```

API thực tế cần định nghĩa pagination, sort ổn định, giới hạn truy vấn, cách mã hóa giá trị filter và semantics của `total`/facet count. Nếu có quyền khác nhau giữa các user, count và facet cũng phải được tính trên tập kết quả mà principal được phép xem để tránh rò rỉ sự tồn tại của resource.

Không nên cho client truyền một biểu thức query tùy ý có thể truy cập trường nội bộ hoặc làm truy vấn quá tốn kém. Dùng allowlist các trường có thể lọc và giới hạn độ phức tạp. Query parser cần validate giá trị và áp dụng timeout, rate limit phù hợp.

## Chất lượng metadata và quản trị catalog

Search tốt không thể bù cho metadata sai. Một service có owner lỗi thời, lifecycle không cập nhật hoặc support tier thiếu sẽ xuất hiện trong kết quả nhưng không giúp developer ra quyết định đúng.

### Đo độ đầy đủ và độ mới

Những kiểm tra cơ bản:

- tỷ lệ service có owner hợp lệ;
- tỷ lệ record có description đủ ý nghĩa;
- tỷ lệ service có lifecycle và support tier;
- tỷ lệ record có link tài liệu và repository còn hoạt động;
- tuổi của metadata theo từng trường;
- số record có giá trị taxonomy không còn được hỗ trợ;
- số quan hệ dependency không hợp lệ hoặc trỏ tới resource đã retired.

Không nên dùng một điểm chất lượng tổng hợp để che mất trường quan trọng bị thiếu. Owner, lifecycle và trạng thái hỗ trợ thường quan trọng hơn một tag mô tả phụ. Hãy đặt quality gate theo loại entity và mức độ quan trọng.

### Quản lý thay đổi taxonomy

Khi thêm hoặc đổi giá trị taxonomy:

1. Xác định nhu cầu mới và lý do taxonomy hiện tại chưa biểu diễn được.
2. Kiểm tra xem giá trị hiện có hoặc synonym có đáp ứng được không.
3. Định nghĩa tên chuẩn, mô tả, owner và phạm vi áp dụng.
4. Đánh giá ảnh hưởng tới API, filter, dashboard và automation.
5. Công bố thay đổi và hướng dẫn migration nếu đổi hoặc loại bỏ giá trị.
6. Theo dõi giá trị cũ còn được dùng ở đâu trước khi ngừng hỗ trợ.

Không đổi nghĩa một giá trị đang được dùng âm thầm. Ví dụ, nếu `active` trước đây nghĩa là “được phép tạo mới” nhưng sau này đổi thành “đang có instance chạy”, filter và báo cáo có thể thay đổi mà người dùng không nhận ra. Khi semantics khác, tạo trường hoặc giá trị mới và có kế hoạch chuyển đổi.

## Bảo mật và quyền riêng tư trong discovery

Catalog có thể chứa thông tin về kiến trúc nội bộ, owner, endpoint, dependency và mức độ quan trọng của service. Đây là dữ liệu hữu ích cho developer nhưng cũng có thể nhạy cảm. Tìm kiếm không được trở thành cách vượt qua quyền truy cập.

Các nguyên tắc:

- Kiểm tra authorization trước khi trả entity và metadata nhạy cảm.
- Áp dụng cùng quyền cho search, direct lookup, autocomplete, facet count và export.
- Không tiết lộ tên resource, owner hoặc dependency qua suggestion nếu principal không được phép xem.
- Phân loại trường công khai nội bộ, hạn chế và nhạy cảm; chỉ index trường được phép.
- Không index secret, token, credential hoặc dữ liệu khách hàng.
- Ghi audit cho truy cập hoặc export có rủi ro cao theo chính sách tổ chức.
- Giới hạn lưu query log; loại bỏ hoặc giả danh dữ liệu nhận diện cá nhân khi có thể.
- Chống truy vấn enumeration bằng rate limit, pagination limit và kiểm soát kết quả.

Autocomplete và facet count thường bị bỏ sót trong threat model. Nếu trang chi tiết đã bảo vệ nhưng autocomplete gợi ý tên database nhạy cảm, người dùng vẫn có thể suy ra sự tồn tại của tài nguyên. Mọi đường trả metadata đều cần áp dụng authorization nhất quán.

## Đo lường chất lượng tìm kiếm

Không nên chỉ đo số lượt tìm kiếm. Một tìm kiếm tốt giúp người dùng tìm được đúng thực thể và hoàn thành nhiệm vụ. Một truy vấn nhiều lần có thể cho thấy người dùng đang khám phá, nhưng cũng có thể là dấu hiệu search không hiểu ý định.

Các chỉ số hữu ích:

| Nhóm | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Khả năng tìm thấy | Search success rate | Tỷ lệ phiên tìm kiếm dẫn tới mở hoặc chọn kết quả có liên quan |
| Không có kết quả | Zero-result rate | Tỷ lệ truy vấn không trả kết quả sau khi áp dụng quyền và filter |
| Mức phù hợp | Click-through hoặc selection rate theo vị trí | Kết quả có khớp ý định và ranking có hữu ích không? |
| Hiệu quả | Time to selected result | Người dùng mất bao lâu để chọn được kết quả phù hợp? |
| Truy vấn lại | Query reformulation rate | Người dùng có phải sửa truy vấn nhiều lần không? |
| Bộ lọc | Facet usage và filter removal rate | Facet có hữu ích hay tạo rào cản? |
| Hoàn thành nhiệm vụ | Tỷ lệ đi từ catalog tới workflow thành công | Discovery có dẫn tới kết quả self-service không? |
| Chất lượng dữ liệu | Metadata completeness/freshness | Kết quả có đáng tin cậy không? |

Metric cần định nghĩa rõ phiên tìm kiếm, cửa sổ thời gian, click có được tính là thành công hay không và cách xử lý người dùng mở nhiều kết quả. Click-through cao không luôn có nghĩa ranking tốt; người dùng có thể mở nhiều kết quả vì card thiếu thông tin. Kết hợp telemetry với phỏng vấn và usability test để hiểu nguyên nhân.

### Bộ truy vấn đánh giá (search relevance set)

Nhóm catalog có thể duy trì một tập truy vấn đại diện, kèm kết quả được chuyên gia hoặc developer đánh giá là phù hợp. Tập này nên bao gồm:

- exact name và alias;
- capability theo ngôn ngữ kỹ thuật và ngôn ngữ nghiệp vụ;
- truy vấn tiếng Việt có dấu và không dấu;
- từ viết tắt và synonym;
- truy vấn có nhiều điều kiện filter;
- truy vấn mơ hồ;
- truy vấn theo owner, lifecycle và dependency;
- truy vấn không có kết quả hợp lệ.

Với mỗi truy vấn, đánh giá kết quả top-k theo độ liên quan, mức độ hỗ trợ và khả năng hành động. Có thể dùng precision@k hoặc NDCG khi có nhãn relevance, nhưng cần đọc cùng phản hồi của người dùng và tỷ lệ hoàn thành nhiệm vụ.

## Ví dụ: cải thiện một truy vấn khó tìm

Giả sử developer tìm `database cho service java` nhưng catalog chỉ trả về các database theo tên sản phẩm. Người dùng không biết database nào được hỗ trợ cho workload Java hoặc môi trường production.

Quá trình cải thiện có thể là:

1. Quan sát truy vấn và các lần sửa từ khóa; phỏng vấn developer về quyết định cần đưa ra.
2. Kiểm tra metadata hiện có: loại database, protocol, runtime compatibility, environment, lifecycle, support tier và owner.
3. Bổ sung capability và synonym có kiểm soát như `relational-database`, `SQL`, `database service`.
4. Thêm facets `Environment`, `Support tier`, `Data classification` và `Database type`.
5. Đưa điều kiện production approval thành filter bắt buộc theo policy; dùng runtime compatibility làm tín hiệu xếp hạng nếu phù hợp.
6. Hiển thị owner, support tier, giới hạn, tài liệu và lý do kết quả khớp.
7. Đo zero-result rate, thời gian tới khi chọn, tỷ lệ mở tài liệu và tỷ lệ workflow tạo database thành công.

Nếu sau cải thiện developer tìm được database nhanh hơn nhưng vẫn gửi yêu cầu sai cấu hình, vấn đề có thể nằm ở form hoặc schema của workflow tiếp theo. Discovery và self-service phải được đánh giá trên toàn hành trình, không chỉ trên trang kết quả.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ tìm theo tên service | Không hỗ trợ khám phá theo capability hoặc nhiệm vụ | Kết hợp text search với metadata có cấu trúc |
| Dùng tag tự do cho mọi thứ | Trùng nghĩa, khó lọc và khó thống kê | Dùng taxonomy có owner, schema và synonym |
| Trộn lifecycle với environment | Kết quả khiến người dùng hiểu sai trạng thái hỗ trợ | Tách trường và định nghĩa semantics |
| Hiển thị quá nhiều facets | Người dùng khó biết bắt đầu từ đâu | Ưu tiên filter theo nhiệm vụ và dùng progressive disclosure |
| Dùng popularity làm ranking chính | Service phổ biến nhưng lỗi thời có thể đứng đầu | Ưu tiên exact/capability match và áp dụng guardrail |
| Áp dụng context như filter ẩn | Developer tưởng catalog không có lựa chọn khác | Hiển thị context, cho phép đổi hoặc bỏ |
| Không xử lý zero-result | Người dùng phải tự đoán cách sửa truy vấn | Gợi ý bỏ filter, synonym và đường gửi yêu cầu |
| Không kiểm soát autocomplete/facet | Rò rỉ sự tồn tại của resource | Áp dụng authorization trên mọi đường truy xuất |
| Metadata không có owner | Catalog nhanh lỗi thời | Gắn nguồn chuẩn, owner và freshness policy |
| Đo lượt search thay cho outcome | Không biết developer có tìm thấy và dùng được service không | Theo dõi selection, task completion và thời gian |

## Checklist trước khi phát hành discovery

Trước khi mở rộng search và filter cho service catalog, nhóm nền tảng nên xác nhận:

- loại entity, schema, thuộc tính và quan hệ được định nghĩa;
- metadata quan trọng có nguồn chuẩn, owner và freshness policy;
- taxonomy có định nghĩa, synonym và quy trình thay đổi;
- facets phản ánh quyết định của developer và có semantics rõ;
- filter bắt buộc được tách khỏi tín hiệu ranking;
- search hỗ trợ exact, alias, full-text và structured query phù hợp;
- context được xác minh, hiển thị và có thể điều chỉnh;
- kết quả nêu owner, lifecycle, support tier và lý do phù hợp;
- zero-result và truy vấn mơ hồ có hướng xử lý;
- authorization áp dụng cho search, autocomplete, facet count và export;
- telemetry đo được relevance, zero-result, thời gian chọn và task completion;
- có bộ truy vấn đại diện để đánh giá chất lượng sau mỗi thay đổi.

Service catalog trở thành công cụ khám phá đáng tin cậy khi developer có thể tìm theo cách họ suy nghĩ về công việc, thu hẹp kết quả bằng những thuộc tính có ý nghĩa và hiểu lựa chọn nào phù hợp với ngữ cảnh của mình. Metadata có cấu trúc, taxonomy được quản trị, filter minh bạch và ranking có thể giải thích giúp IDP kết nối nhu cầu của developer với service, template và năng lực nền tảng có thể sử dụng an toàn.
