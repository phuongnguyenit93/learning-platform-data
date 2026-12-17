# Phối hợp phát triển giữa đội nguồn, nền tảng và phân tích

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trách nhiệm của **đội nguồn (source/producer)**, **đội nền tảng dữ liệu (data platform)** và **đội phân tích (analytics/consumer)** khi cùng xây dựng một sản phẩm dữ liệu.
2. Thiết lập **data contract**, thỏa thuận vận hành và định nghĩa chỉ số dùng chung để chuyển yêu cầu nghiệp vụ thành giao diện kỹ thuật có thể kiểm thử.
3. Tổ chức vòng đời thay đổi từ đề xuất, đánh giá tác động, phát triển, kiểm thử, phát hành đến theo dõi sau phát hành bằng tư duy **DataOps**.
4. Thiết kế cơ chế phối hợp khi schema, ý nghĩa dữ liệu, lịch chạy, SLA/SLO hoặc logic biến đổi thay đổi.
5. Phân định ownership, trách nhiệm ứng cứu sự cố và quy trình khôi phục khi nguồn, pipeline hoặc chỉ số bị lỗi.
6. Xây dựng bộ bằng chứng phát hành gồm kiểm thử hợp đồng, kiểm tra chất lượng, lineage, phiên bản mã và xác nhận của những bên liên quan.

Trong module **DATA_ENGINEERING**, dữ liệu đi từ nguồn vận hành vào kho dữ liệu hoặc lakehouse, được xử lý theo lô hoặc thời gian thực bằng Spark, dbt, công cụ điều phối và các cơ chế DataOps. Một pipeline chỉ đáng tin khi **người tạo dữ liệu, người vận hành hạ tầng và người sử dụng kết quả cùng thống nhất giao diện, ý nghĩa, chất lượng và trách nhiệm**. DataOps cung cấp cách biến sự thống nhất đó thành các thay đổi nhỏ, có kiểm thử tự động, có thể triển khai và theo dõi được.

## 1. Ba nhóm cùng xây dựng một sản phẩm dữ liệu

Giả sử nền tảng đặt thuê cần dashboard theo dõi tỷ lệ yêu cầu được xác nhận trong bảy ngày. Hành trình dữ liệu có thể là:

~~~mermaid
flowchart LR
    subgraph SRC["Đội nguồn / Booking"]
      S["Ứng dụng và sự kiện đặt thuê"]
      K["Schema + ý nghĩa trạng thái"]
    end
    subgraph PLAT["Đội nền tảng dữ liệu"]
      I["CDC / Kafka / Ingestion"]
      B[("Bronze và Silver")]
      O["Điều phối + observability"]
    end
    subgraph ANA["Đội phân tích"]
      M["dbt models / Gold"]
      T["Định nghĩa metric"]
      D["Dashboard"]
    end
    S --> I --> B --> M --> D
    K -. "data contract" .-> I
    K -. "định nghĩa nghiệp vụ" .-> T
    T --> M
    O -. "giám sát" .-> I
    O -. "giám sát" .-> M
    M -. "phản hồi chất lượng" .-> K
~~~

**Đội nguồn** hiểu và kiểm soát hệ thống tạo sự kiện. **Đội nền tảng** làm cho dữ liệu có thể được thu thập, lưu, biến đổi và phục vụ an toàn, ổn định. **Đội phân tích** chuyển dữ liệu thành mô hình, chỉ số và thông tin ra quyết định. Cách phân chia thực tế có thể khác: có tổ chức đặt dbt trong đội platform, có nơi đặt ingestion trong domain. Dù mô hình tổ chức thế nào, phải xác định rõ **ai chịu trách nhiệm đối với từng hợp đồng và đầu ra**.

| Chủ đề | Đội nguồn | Đội nền tảng | Đội phân tích |
| --- | --- | --- | --- |
| **Ngữ nghĩa sự kiện** | Quy định thế nào là tạo, xác nhận, hủy hoặc sửa yêu cầu | Đảm bảo không làm biến dạng ý nghĩa khi nạp/chuẩn hóa | Chuyển sự kiện thành định nghĩa chỉ số được phê duyệt |
| **Schema dữ liệu nguồn** | Công bố và quản lý thay đổi field/enum, khóa, thời gian | Kiểm tra contract tại ingestion, lưu schema và phiên bản | Xác định phụ thuộc cột và phản hồi tác động |
| **Ingestion** | Cung cấp endpoint/CDC/event và đảm bảo hành vi nguồn | Vận hành connector, offset, retry, DLQ, freshness | Theo dõi đầy đủ dữ liệu cần cho báo cáo |
| **Chất lượng dữ liệu** | Đảm bảo quy tắc nghiệp vụ tại nguồn | Kiểm tra độ đầy đủ, trùng lặp, định dạng, tính kịp thời | Kiểm tra tính nhất quán mô hình, mẫu số/tử số, đối chiếu chỉ số |
| **Biến đổi dữ liệu** | Giải thích các trạng thái/sự kiện | Bảo đảm compute, storage, quyền, orchestration, lineage | Phát triển logic Gold, semantic model, metric và kiểm thử tương ứng |
| **Vận hành** | Xử lý lỗi sản sinh hoặc phát sự kiện | Xử lý lỗi hạ tầng/connector, backlog, tài nguyên, runbook | Xử lý lỗi mô hình, dashboard và tác động tới người dùng |
| **Thay đổi/phát hành** | Công bố thay đổi có phiên bản và thời gian hiệu lực | Kiểm soát pipeline, CI/CD, triển khai và rollback | Chứng minh các chỉ số không đổi ngoài chủ đích, chấp nhận kết quả |
| **Thông tin đến người dùng** | Giải thích thay đổi nghiệp vụ | Cung cấp tình trạng dữ liệu/SLO | Thông báo thay đổi ý nghĩa báo cáo, tính lại lịch sử nếu cần |

Khi một chỉ số bị sai, câu hỏi “lỗi của đội nào?” không nên là hành động đầu tiên. Hãy **xác định data product bị ảnh hưởng, phiên bản dữ liệu/mã, điểm vi phạm hợp đồng** rồi chuyển cho chủ sở hữu thích hợp. Có thể cần phối hợp nhiều đội trước khi xác định nguyên nhân gốc.

### 1.1. Ranh giới của trách nhiệm không phải ranh giới của trao đổi

Không nên tổ chức theo mô hình: nguồn phát sự kiện rồi “bàn giao xong”, platform chỉ chạy job, analytics tự đoán ý nghĩa. Ví dụ, nếu nguồn thêm trạng thái mới nhưng không thông báo, pipeline vẫn có thể xử lý thành công mà metric trở nên sai. Tình huống đó đòi hỏi **hợp đồng và phản hồi hai chiều**, ngay cả khi không có lỗi mạng hay lỗi cú pháp.

DataOps khuyến khích:

- **Thay đổi nhỏ và có phiên bản**, thay vì sửa một loạt hệ thống không có kế hoạch tương thích.
- **Hợp đồng minh bạch**, mô tả được máy kiểm thử và được con người hiểu.
- **Trách nhiệm xuyên chuỗi giá trị**, có owner của nguồn, ingestion, model và data product.
- **Kiểm thử liên tục** từ producer đến consumer, không chỉ test một job riêng lẻ.
- **Quan sát chung** về độ tươi, chất lượng, lineage, version và sự cố.
- **Vòng phản hồi ngắn** giữa người dùng chỉ số và người tạo dữ liệu.

## 2. Bộ thỏa thuận chung giữa ba đội

Một bảng “schema” chỉ đủ mô tả tên cột và kiểu dữ liệu. Để phối hợp hiệu quả, nên phân biệt ít nhất bốn loại thỏa thuận.

| Thỏa thuận | Trả lời câu hỏi | Người chịu trách nhiệm chính |
| --- | --- | --- |
| **Data contract tại biên nguồn** | Dữ liệu có cấu trúc, ý nghĩa và tính đảm bảo nào khi được phát? | Producer cùng platform/consumer duyệt |
| **Data product contract** | Dataset Gold phục vụ ai, grain, owner, mục đích, quyền, chất lượng là gì? | Data product owner cùng analytics/platform |
| **Metric contract** | Chỉ số tính thế nào, theo thời điểm nào, mẫu số/tử số và ngoại lệ gì? | Business/analytics owner và domain owner |
| **Operational agreement** | Dữ liệu đến khi nào, sự cố báo ai, khôi phục ra sao, SLO và escalation thế nào? | Platform operations với producer/consumer |

**Một hợp đồng chưa chắc là tệp duy nhất.** Có thể giữ schema trong registry, mô tả trong catalog, kiểm thử trong repository và SLO trong hệ thống giám sát. Điều quan trọng là cùng trỏ tới **ID ổn định và phiên bản được duyệt**, không để các tài liệu diễn giải mâu thuẫn.

### 2.1. Các trường cần thống nhất trong data contract

| Nhóm | Nội dung |
| --- | --- |
| **Identity** | Dataset/event ID, namespace, môi trường, owner, consumer liên quan |
| **Schema** | Field, type, nullable, khóa định danh, enum, quy tắc evolution |
| **Semantics** | Mỗi giá trị có nghĩa gì; sự kiện thể hiện hành động hay trạng thái hiện tại |
| **Time** | Event time, processing/ingestion time, timezone, event ordering, correction |
| **Delivery** | Nguồn CDC/API/topic, tần suất, duplicate, late event, checkpoint, retention |
| **Quality** | Invariant, ngưỡng error/reject, uniqueness, completeness, độ trễ |
| **Governance** | Data classification, quyền, retention, mục đích, trường PII |
| **Change** | Tương thích ngược, thời gian báo trước, người review, migration plan |
| **Operations** | SLO, cảnh báo, owner, đường dẫn runbook và chính sách replay/backfill |

### 2.2. Ví dụ hợp đồng sự kiện Booking

Hệ thống nguồn phát sự kiện trạng thái yêu cầu đặt thuê. Hợp đồng dưới đây là **mô hình minh họa dùng trong bài học**, không phải schema mặc định của Kafka, Schema Registry, OpenMetadata hay công cụ nào.

~~~yaml
contract_id: booking.request_status_changed
version: 1.2.0
environment: production
owner:
  domain: booking
  role: Booking Producer Owner
consumers:
  - role: Data Platform Ingestion Owner
  - role: Booking Analytics Owner
transport:
  kind: kafka
  topic: prod.booking.request-status
  delivery_semantics: at_least_once
  expected_p99_delivery_lag_seconds: 300
record:
  grain: one_business_status_transition
  unique_key: event_id
  entity_key: booking_request_id
  timestamp: occurred_at_utc
  required_fields:
    event_id: string
    booking_request_id: string
    status: string
    occurred_at_utc: timestamp_utc
    source_revision: integer
  status_values:
    - REQUESTED
    - CONFIRMED
    - CANCELLED
    - PARTIALLY_CONFIRMED
quality:
  event_id_unique_within_source: true
  booking_request_id_not_null: true
  source_revision_monotonic_per_request: true
  unknown_status_policy: quarantine_and_alert
classification:
  sensitivity: internal
change_policy:
  notification_before_producer_rollout: required
  consumer_compatibility_review: required
~~~

Contract này cần được bổ sung bằng tài liệu nghiệp vụ: **CONFIRMED** là xác nhận hoàn toàn, **PARTIALLY_CONFIRMED** là chỉ một phần được xác nhận; hai trạng thái không mặc nhiên đồng nghĩa. Ví dụ cũng giả định thứ tự source_revision tăng theo **mỗi booking_request_id**. Nếu nguồn không bảo đảm điều đó, không được điền trường trên như một cam kết có thật.

Tính **at least once** nghĩa là sự kiện có thể được gửi lại; consumer cần deduplicate bằng event_id và/hoặc kiểm tra revision. Việc có trường occurred_at_utc không chứng minh mọi sự kiện sẽ được gửi đúng thời gian; cần đo độ trễ và xác định chính sách sự kiện đến muộn.

### 2.3. Người dùng chỉ số cần một hợp đồng bổ sung

Một metric như **tỷ lệ yêu cầu được xác nhận đầy đủ trong 7 ngày** cần ghi rõ:

- Cohort dựa theo **ngày tạo yêu cầu** ở múi giờ nào.
- **Mẫu số** gồm những yêu cầu hợp lệ nào.
- **Tử số** là yêu cầu có lần đầu đạt trạng thái CONFIRMED trong cửa sổ 7 × 24 giờ; PARTIALLY_CONFIRMED có được tính không.
- Hủy sau xác nhận có làm thay đổi việc đã xác nhận trong hạn không.
- Có cần đủ thời gian 7 ngày để chốt cohort hay được phát hành số tạm.
- Dữ liệu đến muộn trong bao lâu có thể sửa lại số đã công bố.
- Dashboard nào phải thay đổi khi phiên bản metric thay đổi.

Kỹ thuật biến đổi có thể thực hiện công thức, nhưng **analytics và domain owner phải chốt ý nghĩa trước khi mã hóa**. Chỉ tiêu nghiệp vụ không được xác định bằng việc tình cờ có bao nhiêu dòng ở Silver.

## 3. Ownership và RACI: ai quyết định, ai thực hiện?

**RACI** dùng để làm rõ: Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn), Informed (được thông báo). Nên có **một Accountable cho mỗi quyết định**; nhiều Responsible có thể cùng thực hiện.

Ví dụ một tổ chức giả định có Product/Business Owner làm đầu mối định nghĩa metric:

| Công việc | Nguồn (Booking) | Platform | Analytics | Business/Data Product Owner |
| --- | --- | --- | --- | --- |
| Định nghĩa ngữ nghĩa status nguồn | **A/R** | C | C | C |
| Thay schema/event contract | **A/R** | C | C | I |
| Ingestion, offset, DLQ, Bronze | C | **A/R** | I | I |
| ACL, compute, job orchestration | I | **A/R** | C | I |
| Logic Gold/dbt và kiểm thử mô hình | C | C | **A/R** | C |
| Định nghĩa và thay công thức metric | C | C | R | **A** |
| Xác nhận số liệu trên dashboard | C | C | R | **A** |
| Ứng cứu lỗi connector/compute | C | **A/R** | I | I |
| Ứng cứu lỗi nghiệp vụ từ nguồn | **A/R** | C | C | I |
| Thông báo tác động tới người dùng | I | C | R | **A** |

Bảng này chỉ là **mẫu khởi đầu**, cần sửa theo cơ cấu thực tế. Ví dụ nếu analytics sở hữu cả pipeline Gold thì analytics trực tiếp chịu runbook của Gold; nếu platform vận hành scheduler chung, platform xử lý lỗi hạ tầng nhưng không tự quyết định thay đổi định nghĩa chỉ số.

### 3.1. Ba vai trò thường bị quên

1. **Data steward / catalog owner:** giữ glossary, phân loại dữ liệu, asset owner và lineage rõ ràng; hỗ trợ tìm người khi cần đánh giá thay đổi.
2. **On-call / incident commander:** điều phối sự cố theo mức ảnh hưởng, cập nhật tình trạng, chủ trì phân việc; không nhất thiết là đội có nguyên nhân gốc.
3. **Đội bảo mật/riêng tư:** phê duyệt quyền, mục đích sử dụng, cách xử lý dữ liệu nhạy cảm khi thay đổi nguồn/đường xuất dữ liệu.

RACI phải gắn được với **nhóm hoặc lịch trực đang hoạt động**, không chỉ một tên cá nhân có thể đổi vai trò.

## 4. Vòng đời thay đổi theo DataOps

Một yêu cầu “thêm trạng thái PARTIALLY_CONFIRMED” có thể xem đơn giản ở nguồn nhưng ảnh hưởng event schema, schema registry, Spark parser, kiểm thử dbt và tỷ lệ xác nhận. Quy trình phối hợp nên được thiết kế như một chuỗi có điểm kiểm chứng.

~~~mermaid
flowchart TD
    A["Yêu cầu / RFC"] --> B["Xác định owner và contract"]
    B --> C["Impact analysis: lineage + consumers"]
    C --> D["Cùng duyệt ngữ nghĩa, khả năng tương thích và kế hoạch rollout"]
    D --> E["Implement producer + ingestion + model"]
    E --> F["CI: schema, tests, bảo mật, chất lượng"]
    F --> G{"Đạt acceptance?"}
    G -- "Chưa" --> E
    G -- "Đạt" --> H["Staging: dữ liệu mẫu, shadow run, đối chiếu"]
    H --> I{"Consumer sign-off?"}
    I -- "Chưa" --> D
    I -- "Có" --> J["Canary / production rollout"]
    J --> K["Theo dõi SLO, data quality, metric diff"]
    K --> L["Ghi version, lineage, runbook và kết thúc thay đổi"]
~~~

### 4.1. Bước 1: yêu cầu thay đổi và đánh giá tác động

Một **change request/RFC** có các thông tin:

- Thay đổi nào, lý do nghiệp vụ, thời điểm dự kiến có hiệu lực.
- Cột/event/giá trị/mối quan hệ nào thay đổi; có thay đổi **ngữ nghĩa** không.
- Producer contract version trước/sau và loại tương thích.
- Dataset và người dùng downstream dự kiến bị ảnh hưởng qua lineage/catalog.
- Phương án triển khai song song, thời gian tương thích, migration và rollback.
- Bộ kiểm thử, tiêu chí nghiệm thu, owner, liên hệ on-call, điều kiện dừng phát hành.
- Nếu có **backfill lịch sử**, ghi rõ input, code version, phạm vi partition và quy tắc chốt số liệu.

Đánh giá tác động phải đi **từ producer tới consumer**. Schema registry có thể cho biết field mới tương thích kiểu, nhưng không biết một metric đã từng coi trạng thái chưa biết là CANCELLED. Với dữ liệu phân tích, **semantic compatibility** quan trọng ngang cú pháp.

### 4.2. Bước 2: thống nhất giao diện trước khi code

Mỗi đội cần xác nhận:

| Quyết định | Owner trao đổi chính | Câu hỏi nghiệm thu |
| --- | --- | --- |
| Status mới có nghĩa gì? | Source + business | PARTIALLY_CONFIRMED có thể chuyển sang CONFIRMED không? |
| Event được sinh ra thế nào? | Source | Phát transition, snapshot hay cả hai? Có event_id và source_revision không? |
| Khi consumer chưa biết enum mới? | Source + platform | Quarantine/alert hay giữ unknown có kiểm soát, có mất dữ liệu không? |
| Silver có thay schema không? | Platform + analytics | Giữ raw status và model trạng thái hiện hành thế nào? |
| Metric hiện hành tính ra sao? | Analytics + business | Partial có thuộc tử số không? |
| Số liệu lịch sử xử lý thế nào? | Analytics + data owner | Sửa toàn lịch sử hay áp định nghĩa mới từ ngày hiệu lực? |
| Khi nào kết thúc phát hành? | Cả ba | Dữ liệu mới tới, kiểm thử đạt và dashboard được xác nhận chưa? |

Quyết định cần được ghi trong contract hoặc ADR (Architecture Decision Record) có phiên bản. Biên bản họp trong chat không đủ làm nguồn chân lý lâu dài nếu các đội không thể tìm, kiểm tra và áp dụng.

### 4.3. Bước 3: triển khai theo khả năng tương thích

Một chiến lược phổ biến là **expand → migrate → contract**:

1. **Expand:** consumer được cập nhật để hiểu schema/giá trị mới trước khi producer bắt đầu phát. Có thể bổ sung field tùy chọn, enum mới, mapping an toàn và kiểm thử.
2. **Migrate:** producer phát song song hoặc chuyển dần sang định dạng mới; đo tỷ lệ bản ghi đúng contract, so sánh model cũ/mới, đưa người dùng sang metric đã duyệt.
3. **Contract:** bỏ compatibility path hoặc field cũ sau khi biết không còn consumer phụ thuộc và đã hết thời gian hỗ trợ.

Không phải trường hợp nào cũng cần ba bước kéo dài. Tuy nhiên, **bỏ cột, đổi đơn vị hoặc đổi nghĩa field trong cùng tên** thường cần phiên bản mới và migration rõ ràng. Tạo field mới tên khác nhưng cùng nghĩa cũng có thể gây sai nếu consumer dùng song song cả hai.

### 4.4. Bước 4: kiểm thử tự động trước phát hành

Chạy kiểm thử ở các lớp để giảm vòng phản hồi:

| Lớp | Ví dụ kiểm thử | Chủ trì |
| --- | --- | --- |
| **Source** | Sự kiện đúng schema, status hợp lệ, revision tăng, event_id không rỗng | Source |
| **Contract integration** | Consumer giải mã/đọc được sample của mọi enum; sai schema bị xử lý theo chính sách | Source + platform |
| **Ingestion/CDC** | Duplicate, out-of-order, late event, DLQ, checkpoint, khôi phục sau lỗi | Platform |
| **Silver** | Một trạng thái hiện tại đúng trên mỗi request, giữ lịch sử transition cần thiết | Platform/analytics theo ownership |
| **Gold/dbt** | Uniqueness, not-null, relationships, logic phân loại, hồi quy chỉ số | Analytics |
| **End-to-end** | Từ event được phát tới dashboard xuất hiện kết quả kỳ vọng và có lineage | Cả ba |
| **Ops/security** | IAM, secret, resource quota, job retries, alert, rollback | Platform + security |

Kiểm thử đơn vị không thay được kiểm thử tích hợp: status mới có thể qua producer schema test nhưng làm lỗi mapping trong Spark hoặc tạo nhãn “unknown” âm thầm ở dashboard. Bài kiểm thử phải chạy với **mẫu biên**: unknown enum, duplicate, timestamp không đúng, arrival muộn, event bị hủy/đảo trạng thái.

### 4.5. Bước 5: rollout, theo dõi và đóng thay đổi

Sau khi staging đạt:

- Có thể phát hành consumer trước, sau đó producer; dùng feature flag hoặc canary để mở status mới dần.
- Giữ bản Gold hoặc metric cũ/mới song song nếu đổi ý nghĩa, so sánh theo cùng input snapshot và thời điểm tính.
- Giám sát data freshness, schema rejects, DLQ, backlog, metric null-rate, phân phối status và khác biệt dashboard.
- Khi có vấn đề, **dừng phát status mới**, rollback artifact phù hợp hoặc chuyển sang chế độ an toàn. Không rollback mù nếu dữ liệu đã ghi có schema/semantics không tương thích với code cũ.
- Ghi commit, artifact digest, run ID, input/output dataset version và kết quả các bước kiểm thử/duyệt.
- Sau cửa sổ theo dõi, cập nhật catalog, contract, runbook và thông báo cho consumers.

## 5. Công cụ hỗ trợ cộng tác và những giới hạn cần hiểu

### 5.1. Một repository hay nhiều repository?

Hai cách đều có thể phù hợp:

- **Monorepo:** contract, ingestion, dbt models và infra gần nhau; dễ nhìn PR impact, nhưng quyền và lịch phát hành cần được tách rõ.
- **Multi-repo:** producer, platform, analytics phát triển độc lập; cần versioned contract package/registry, integration CI và cơ chế thông báo thay đổi.

Điều quyết định hiệu quả không phải số repository mà là **hợp đồng có thể tìm thấy, test tự động từ cả hai phía, người review hợp lệ và thông tin phiên bản đã chạy**.

### 5.2. Trách nhiệm của những công cụ thường gặp

| Công cụ/cơ chế | Giá trị trong hợp tác | Điều không nên kỳ vọng |
| --- | --- | --- |
| **Schema Registry / contract repo** | Quản lý schema, compatibility, version, sample | Không chứng minh ngữ nghĩa metric đúng |
| **dbt** | Model SQL, documentation, data tests, exposure/lineage và build dependency | Không tự định nghĩa đúng nghiệp vụ nếu owner chưa duyệt |
| **Spark** | Xử lý batch/stream, kiểm soát dữ liệu lớn, kiểm thử chuyển đổi | Không đảm bảo event-order/at-least-once tự trở thành exactly-once end-to-end |
| **Orchestrator** | Lịch chạy, dependency, retry, task status, run ID và alert | DAG success không chứng minh chất lượng số liệu |
| **Catalog/lineage** | Tra cứu asset, owner, đường phụ thuộc, impact analysis | Không tự biết mọi consumer ngoài hệ thống đã được instrument |
| **CI/CD** | Review, build, kiểm thử, phát hành artifact versioned | Passing tests không thay consumer sign-off |
| **Data observability** | Freshness, schema drift, volume, phân phối và alert | Spike có thể do nghiệp vụ thật, không tự kết luận dữ liệu sai |
| **Ticket/incident tracking** | Trạng thái, owner, quyết định, hậu kiểm và giao tiếp | Không thay run-level evidence hoặc hợp đồng máy kiểm chứng |

**Một nguồn metadata đáng tin** nên chứa asset ID, domain owner, technical owner, phiên bản schema, lineage, phân loại, consumer và đường tới contract. Không nhất thiết mọi thông tin cùng nằm trong một sản phẩm.

## 6. Cùng xây dựng tiêu chí chất lượng, SLO và cách báo động

Ba đội thường dùng các từ “dữ liệu đúng”, “đúng giờ” với nghĩa khác nhau. Hãy chuyển thành tiêu chí **đo được**, gắn với chủ sở hữu và đường xử lý.

### 6.1. Phân biệt expectation, SLI, SLO và SLA

- **Expectation/contract rule:** điều kiện dữ liệu phải thỏa, ví dụ event_id không null hoặc booking_request_id là khóa hợp lệ.
- **SLI (Service Level Indicator):** phép đo, ví dụ tỷ lệ sự kiện tới Silver trong 5 phút.
- **SLO (Service Level Objective):** mục tiêu cho SLI, ví dụ ≥99% sự kiện tới Silver trong 5 phút trong cửa sổ đo phù hợp.
- **SLA (Service Level Agreement):** thỏa thuận cam kết chính thức giữa các bên, có thể bao gồm cách phản hồi/hậu quả khi không đạt. Không phải mọi SLO nội bộ đều là SLA.

Mọi con số dưới đây **chỉ là ví dụ giả định** để luyện phối hợp, không phải mức chuẩn chung.

| Tín hiệu | Cách đo và mục tiêu minh họa | Chủ trì xử lý đầu tiên |
| --- | --- | --- |
| **Source event delivery** | 99% event hợp lệ được publish trong 60 giây sau khi nghiệp vụ phát sinh | Source |
| **Ingestion freshness** | 99% event đã phát có mặt ở Silver trong 5 phút | Platform |
| **Schema reject rate** | Không quá 0,1% record nằm ngoài contract trong ngày | Source + platform |
| **Gold publish** | Mart ngày D sẵn sàng trước 08:00 ngày D+1, Asia/Ho_Chi_Minh, ít nhất 99% ngày đo | Analytics + platform |
| **Metric consistency** | Kết quả Gold khớp recompute trên cùng input snapshot trong dung sai đã định | Analytics |
| **Traceability** | 100% lần phát hành Gold production quan trọng có run ID, code revision và input/output version | Platform + analytics |

Đối với SLI freshness, xác định rõ **mốc bắt đầu**, mốc kết thúc, cách lấy mẫu, dữ liệu có được loại sự kiện ngoài contract hay không và khoảng đo; nếu không hai đội có thể công bố các kết quả khác nhau nhưng đều cho rằng mình đạt mục tiêu.

### 6.2. Ranh giới đo thời gian

Một sự kiện đặt thuê:

~~~text
12:00:00  nghiệp vụ xác nhận (event_time)
12:00:03  nguồn publish sự kiện (published_at)
12:00:12  ingestion nhận (ingested_at)
12:00:45  Silver commit (available_in_silver_at)
12:05:00  Gold cập nhật (available_in_gold_at)
~~~

Trong ví dụ:

- Source publishing lag = **3 giây**.
- Ingestion-to-Silver lag tính từ publish = **42 giây**.
- End-to-end event-to-Gold lag = **5 phút**.

Ba giá trị **đo ba phần khác nhau**; phải thống nhất phép đo trước khi đặt cảnh báo. Tất cả timestamp nên có múi giờ chuẩn (thường UTC) và định nghĩa rõ event time so với processing time.

### 6.3. Alert routing theo dữ kiện thay vì theo cảm tính

| Tình huống | Tín hiệu ban đầu | Owner điều tra đầu tiên | Khi cần liên hệ đội khác |
| --- | --- | --- | --- |
| Nguồn không phát sự kiện | Số event publish giảm, application audit có giao dịch | Source | Platform xác minh connector còn sống |
| Kafka có event nhưng Silver thiếu | Consumer lag, failed checkpoint, DLQ tăng | Platform | Source giải thích payload mới hoặc schema |
| Silver đầy đủ nhưng Gold sai số | Data tests/metric diff thất bại | Analytics | Source xác nhận ý nghĩa, platform kiểm tra transformation run |
| Dashboard cũ hơn Gold | Cache hoặc semantic refresh trễ | Analytics/BI | Platform nếu service/query engine lỗi |
| Mất dữ liệu ở nhiều layer | Source CDC gap hoặc backfill sai | Incident commander phối hợp | Cả ba cung cấp evidence và kế hoạch khôi phục |

Runbook cần chứa **chẩn đoán tối thiểu**, chủ thể được gọi đầu tiên, ranh giới escalation và cách thông báo tình trạng cho người dùng. “Có Slack channel” chưa đủ nếu không ai chịu trách nhiệm trả lời.

## 7. Ví dụ xuyên suốt: thêm trạng thái PARTIALLY_CONFIRMED

### 7.1. Trước thay đổi

Đội nguồn phát các trạng thái REQUESTED, CONFIRMED và CANCELLED. Đội phân tích định nghĩa:

> Một yêu cầu được xác nhận trong 7 ngày nếu có sự kiện chuyển sang **CONFIRMED** hợp lệ, lần đầu, trong khoảng từ thời điểm tạo đến trước thời điểm tạo cộng 7 × 24 giờ. Yêu cầu partial chưa đủ điều kiện để nằm trong tử số.

Giả sử Silver ghi lịch sử event có event_id, booking_request_id, occurred_at_utc và source_revision; một bảng request dimension có created_at_utc và cờ đủ điều kiện. Pipeline Gold đếm theo **grain một yêu cầu**, không đếm số event.

### 7.2. Sau thay đổi tại nguồn

Nguồn cần bổ sung **PARTIALLY_CONFIRMED** khi người cho thuê xác nhận một phần nhu cầu. Nếu một request sau đó được xác nhận đầy đủ, nguồn phát event **CONFIRMED** khác với revision tiếp theo. Nếu analytics tự gộp hai enum thành “đã xác nhận” mà chưa được duyệt, chỉ số có thể tăng giả tạo.

Kế hoạch phối hợp:

| Bước | Source | Platform | Analytics |
| --- | --- | --- | --- |
| **Định nghĩa** | Chốt state transition và ví dụ partial → full | Kiểm tra kỹ thuật transport và schema | Chốt partial không vào tử số phiên bản v1 |
| **Contract** | Công bố v1.2.0 kèm sample và ngày bật cờ | Cập nhật validator, decoder và kiểm thử | Cập nhật mapping, data tests, tài liệu metric |
| **Tương thích** | Chưa phát enum mới trước consumer readiness | Có thể tiếp nhận enum mới vào raw/Silver, alert nếu unknown | Metric v1 vẫn dựa vào sự kiện CONFIRMED |
| **Staging** | Phát sample REQUESTED → PARTIALLY_CONFIRMED → CONFIRMED | Chứng minh thứ tự, dedup, late event | Đối chiếu metric, số lượng theo trạng thái |
| **Production** | Bật feature flag theo phạm vi nhỏ | Theo dõi DLQ, lag, version, run ID | Theo dõi tỷ lệ partial, metric diff, dashboard |
| **Hoàn tất** | Xác nhận producer stable | Chốt SLO và lineage | Business owner sign-off metric v1 |

### 7.3. Một phép đối chiếu rõ ràng

Giả sử cohort ngày 25/11/2026 (đã đủ thời gian 7 ngày quan sát) có **8 yêu cầu hợp lệ**, mỗi yêu cầu có một trạng thái kết quả được phân loại theo các sự kiện trong 7 ngày:

| Nhóm | Số yêu cầu | Được tính vào tử số metric v1? |
| --- | ---: | --- |
| Có sự kiện CONFIRMED trong hạn | 4 | Có |
| Chỉ có PARTIALLY_CONFIRMED trong hạn | 2 | Không |
| Hủy mà chưa CONFIRMED | 1 | Không |
| Chưa được xác nhận | 1 | Không |
| **Tổng** | **8** | **4** |

Metric v1 = **4/8 × 100 = 50%**. Nếu nhầm partial là confirmed, kết quả trở thành **6/8 × 100 = 75%**, lệch **25 điểm phần trăm** dù mọi job đều có thể kết thúc ở trạng thái SUCCESS.

Từ đây có hai bài học vận hành:

1. **Schema compatible không đồng nghĩa semantic compatible.** Ingestion có thể chấp nhận enum mới nhưng metric cần quyết định nghiệp vụ.
2. **Kiểm thử tính toán phải dựa trên event history.** Nếu chỉ đọc status hiện tại, request từng được xác nhận rồi hủy có thể bị loại sai, và không biết lần xác nhận có nằm trong hạn hay không.

### 7.4. Ví dụ kiểm thử data contract và mô hình

Một phần khai báo kiểm thử dbt trên bảng Gold, theo cú pháp cấu hình của những bản dbt hỗ trợ data_tests:

~~~yaml
version: 2
models:
  - name: booking_confirmation_7d_daily
    description: Cohort đã đủ thời gian quan sát, một dòng theo ngày tạo.
    columns:
      - name: cohort_date
        data_tests:
          - not_null
          - unique
      - name: eligible_requests
        data_tests:
          - not_null
      - name: confirmed_within_7d
        data_tests:
          - not_null
~~~

Các data test ở trên chỉ kiểm tra tính hiện diện/duy nhất, chưa kiểm tra logic business. Nên thêm một **singular test** trả về các dòng lỗi:

~~~sql
-- Ví dụ singular data test: trả 0 dòng nếu không có vi phạm.
SELECT
    cohort_date,
    eligible_requests,
    confirmed_within_7d
FROM {{ ref('booking_confirmation_7d_daily') }}
WHERE eligible_requests < 0
   OR confirmed_within_7d < 0
   OR confirmed_within_7d > eligible_requests;
~~~

Thêm kiểm thử trên dữ liệu fixture: một request chỉ PARTIALLY_CONFIRMED trong 7 ngày **không** vào tử số; nếu sau đó có CONFIRMED trong hạn thì vào tử số đúng **một lần**; nếu CONFIRMED đến sau cửa sổ 7 ngày thì không vào. Cần có thêm source-side producer tests để bảo đảm status, revision và event identity tuân hợp đồng. **dbt test không thay thế consumer-driven contract test tại ingestion**.

### 7.5. Nêu rõ kịch bản rollback

Giả sử nguồn đã phát 1.000 event partial và Silver đã lưu. Rollback code nguồn về phiên bản cũ có thể ngăn phát thêm, nhưng **không xóa những event đã tồn tại**. Platform cần xác nhận decoder, historical data và output vẫn xử lý được trạng thái này. Analytics có thể giữ metric v1 ổn định vì đã chủ động không coi partial là confirmed; nếu một bản metric mới sai đã được publish, cần versioned hotfix và backfill có biên bản chứ không chỉ revert PR.

## 8. Phối hợp khi có sự cố dữ liệu

Một incident DataOps có thể bắt đầu từ dashboard hiển thị thiếu số nhưng nguyên nhân nằm ở nguồn, connector, schema mapping hoặc cách tính. Cần phân biệt **ngăn tác động ngay** với **sửa nguyên nhân gốc**.

### 8.1. Quy trình ứng cứu chung

1. **Detect:** cảnh báo freshness, chất lượng, schema drift, metric diff hoặc phản ánh của người dùng.
2. **Triage:** xác định data product, phạm vi ngày/tenant, mức độ ảnh hưởng, các dataset version đang được phục vụ.
3. **Contain:** tạm dừng publish, quarantine dữ liệu lỗi, gắn nhãn dashboard stale hoặc chuyển sang snapshot tốt đã biết theo quy trình.
4. **Trace:** truy vết source event/offset → ingestion run → Silver snapshot → Gold model → dashboard, cùng code revision và contract version.
5. **Assign:** đưa owner nguồn xử lý lỗi phát event; platform xử lý ingestion/compute; analytics xử lý logic model/metric. Cần incident commander điều phối xuyên nhóm.
6. **Recover:** sửa nguyên nhân, replay/backfill trong phạm vi được duyệt, kiểm tra chất lượng và so sánh với kết quả kỳ vọng.
7. **Communicate:** thông báo phạm vi, độ tin cậy và mốc cập nhật kết quả đã được xác nhận cho người dùng liên quan.
8. **Learn:** ghi postmortem, cải tiến contract test/alert/runbook và owner, theo dõi action item đến khi xác minh.

### 8.2. Ví dụ truy vết sự cố từ số liệu

Tình huống: dashboard giảm 20% số yêu cầu xác nhận từ 08:00; query vẫn trả kết quả và task orchestrator báo thành công.

| Câu hỏi | Bằng chứng cần kiểm tra | Đội liên quan |
| --- | --- | --- |
| Nguồn có phát đủ event không? | Audit giao dịch, số event publish, schema version | Source |
| Connector có bỏ event không? | Offset, consumer lag, DLQ, ingestion run ID | Platform |
| Silver có event nhưng Gold không? | Input snapshot, code revision, mapping status, dbt tests | Analytics/platform |
| Metric có đổi ý nghĩa? | Metric contract version, PR review, ngày hiệu lực | Business/analytics |
| Dashboard dùng output nào? | Gold dataset version, cache/refresh time, exposure lineage | Analytics/BI |

Không nên kết luận ngay “đội nguồn sai” nếu chưa đối chiếu số event đã publish và số event Silver nhận. Tương tự, không nên chạy backfill tự động làm thay đổi số quá khứ khi chưa biết lỗi là **thiếu dữ liệu**, **sai công thức** hay **cache chưa refresh**.

### 8.3. Một mẫu báo cáo incident ngắn

~~~text
Incident: INC-2026-029
Data product: booking_confirmation_7d
Observed: metric thiếu so với nguồn ở cohort ngày 25/11/2026
Impact: dashboard Analytics và báo cáo vận hành Booking
Owner điều phối: Data Platform On-call
Producer owner: Booking Engineering
Metric owner: Booking Analytics
Evidence:
  source event window: 2026-11-25T00:00:00Z..2026-12-02T00:00:00Z
  ingestion run: ingest-20261202-01
  silver snapshot: delta:310
  gold snapshot: delta:85
  transform commit: 4ab9c2e
Containment: tạm dừng publish bản Gold mới
Next action: đối chiếu event mới và logic metric; chạy lại kiểm thử sau sửa
Status: INVESTIGATING
~~~

Đây là **bản ghi minh họa**. Khoảng thời gian UTC phải được tính chính xác từ cửa sổ nghiệp vụ địa phương và mốc sự kiện thực tế khi triển khai; không suy ra rằng một đoạn UTC cố định ở ví dụ là toàn bộ dữ liệu cần dùng để tính metric.

## 9. Cải tiến cách làm việc giữa các đội

Nhiều lỗi không bắt nguồn từ công nghệ mà từ quyết định bị bỏ qua giữa các nhóm. Những thực hành sau giúp giảm việc “ném ticket qua hàng rào”:

### 9.1. Nhịp phối hợp theo thay đổi và vận hành

| Điểm phối hợp | Thành phần tham gia | Đầu ra bắt buộc |
| --- | --- | --- |
| **Thiết kế contract ban đầu** | Source, platform, analytics, data owner | Contract ID/version, owner, ví dụ và tiêu chí kiểm thử |
| **Thay đổi có ảnh hưởng consumer** | Tác giả PR + reviewers liên quan | Impact map, acceptance, migration và lịch phát hành |
| **Trước phát hành production** | Người triển khai và người chịu trách nhiệm metric/nguồn | Bằng chứng test, rollout/rollback plan, sign-off |
| **Theo dõi vận hành** | On-call và người sở hữu data product | SLO, chất lượng, freshness, cảnh báo, sự cố |
| **Đánh giá sự cố** | Những đội có liên quan | Postmortem, cải tiến contract/test/alert, hành động có owner |
| **Định kỳ rà soát data product** | Domain + analytics + platform | Tài sản còn được dùng, định nghĩa có đúng, SLO có phù hợp |

Một buổi họp không phải điều kiện bắt buộc cho mọi thay đổi nhỏ; review bất đồng bộ và CI là đủ nếu **quyền quyết định, bằng chứng và thông báo** được ghi lại. Những thay đổi breaking hoặc đổi chỉ số kinh doanh cần mức duyệt cao hơn so với thêm một trường tùy chọn không được consumer sử dụng.

### 9.2. Definition of Done chung

Một thay đổi chỉ “Done” khi thỏa điều kiện theo phạm vi:

- Có **contract/metric definition được duyệt**, owner và phiên bản; catalog/lineage cập nhật.
- Producer có sample, test schema/semantics và lịch phát chính xác.
- Platform nhận được dữ liệu mới, kiểm tra CDC/streaming/batch, ingestion errors, offset, freshness và retry.
- Analytics xác minh Gold/metric trên tập dữ liệu tình huống và lịch sử phù hợp; không có sai lệch ngoài ý định.
- Đã chạy CI, integration tests, kiểm tra quyền và kiểm thử end-to-end quan trọng.
- Có artifact/code revision, run ID và input/output dataset version để truy vết kết quả.
- Có rollout, điều kiện dừng, kế hoạch rollback/forward-fix và các alert cần thiết.
- Consumer/data owner xác nhận những thay đổi ảnh hưởng nghiệp vụ; user-facing change notice đã gửi khi cần.

**Definition of Done không đồng nghĩa với việc mọi team cùng sửa một file**. Nó là cam kết chung rằng thay đổi đã được kiểm tra trên toàn chuỗi và người sử dụng biết kết quả nào đáng tin.

### 9.3. Các dấu hiệu phối hợp kém

| Dấu hiệu | Vấn đề ẩn sau | Cải tiến |
| --- | --- | --- |
| Nguồn sửa enum, BI chỉ phát hiện vài ngày sau | Không có compatibility review/consumer notification | Versioned contract, review của consumer, CI fixture |
| Mỗi dashboard có cách tính khác nhau | Thiếu metric owner và semantic layer | Metric contract dùng chung và hồi quy |
| Ticket lỗi chuyển vòng quanh ba đội | Không có trace/run ID, quyền vận hành chưa rõ | Run-level lineage, runbook, incident commander |
| Hệ thống báo DAG xanh nhưng số sai | Chỉ đo task success, không đo data quality | Data tests và monitor metric diff |
| Thay đổi nguồn khiến Gold trễ nhưng không ai báo | SLO đo ở từng silo, thiếu end-to-end view | SLI nguồn → Silver → Gold, routing theo boundary |
| Mỗi đội phát hành vào lúc khác, code không tương thích | Thiếu expand/migrate/contract và release calendar | Contract version, readiness gate, canary/dual run |
| Backfill âm thầm đổi số lịch sử | Không có policy restatement, lineage hay thông báo | Backfill request, snapshot/code pin, audit và consumer sign-off |
| Không ai biết ai sở hữu một bảng | Metadata không có owner hoặc stale | Asset registry và phân công owner có kiểm tra định kỳ |

## 10. Bài thực hành: xây kế hoạch phối hợp cho thay đổi trạng thái

### 10.1. Dữ kiện tình huống

Một hệ thống booking giả định có ba đội:

- **Source Team:** sở hữu app Booking và topic event.
- **Platform Team:** sở hữu Kafka consumer, pipeline Spark, bảng Silver và orchestrator.
- **Analytics Team:** sở hữu dbt Gold, metric và dashboard.

Đội nguồn chuẩn bị bổ sung enum **PARTIALLY_CONFIRMED**. Contract hiện tại v1.1 chỉ có REQUESTED, CONFIRMED, CANCELLED; phiên bản dự kiến v1.2 thêm PARTIALLY_CONFIRMED, **không đổi field hay kiểu dữ liệu**. Producer bảo đảm event_id, booking_request_id, source_revision, occurred_at_utc; at-least-once delivery và source_revision tăng trên mỗi booking_request_id. Ngày dự định bật enum mới là **10/12/2026**.

Metric **confirmation_rate_7d_v1** chỉ đếm những yêu cầu hợp lệ có event CONFIRMED trong 7 × 24 giờ kể từ khi tạo; **partial không được tính**. Contract metric và số liệu đã có được phê duyệt, không đổi trong đợt phát hành này.

Dữ liệu fixture cho một cohort đã đủ 7 ngày quan sát:

| Nhóm yêu cầu | Số lượng | Ghi chú |
| --- | ---: | --- |
| Có CONFIRMED hợp lệ trong hạn | 5 | Một yêu cầu có hai sự kiện CONFIRMED trùng event_id do retry; chỉ đếm một yêu cầu |
| Chỉ có PARTIALLY_CONFIRMED trong hạn | 2 | Không có CONFIRMED trong hạn |
| Có CONFIRMED lần đầu sau mốc 7 ngày | 1 | Không vào tử số v1 |
| CANCELLED trước khi được xác nhận | 1 | Không vào tử số |
| Chưa có sự kiện xác nhận | 1 | Không vào tử số |
| **Tổng yêu cầu hợp lệ** | **10** | Cùng cohort, một hàng trên mỗi booking_request_id |

Các giả định khác:

1. Gold cập nhật theo batch vào **07:30 giờ Asia/Ho_Chi_Minh** mỗi ngày; dashboard phải sẵn sàng trước **08:00**.
2. Source có thể phát lại event, platform dùng event_id để deduplicate và source_revision để xác định thứ tự.
3. Không có yêu cầu tính lại số lịch sử trong đợt phát hành; dữ liệu fixture đã đầy đủ thời gian quan sát và không có bản ghi test/fraud.
4. Kiểm thử staging có thể dùng các sự kiện mô phỏng và kiểm tra cả trường hợp partial → confirmed.
5. Một dashboard khác chỉ đếm số partial theo ngày; nó **cần bổ sung hiển thị trạng thái mới** nhưng không thay định nghĩa metric v1.

**Yêu cầu người học:**

1. Tính confirmation_rate_7d_v1 cho cohort và giải thích tại sao không được đếm partial, event duplicate và confirmed muộn.
2. Lập bảng trách nhiệm của ba đội cho ít nhất sáu việc: cập nhật contract, parser, test, dbt mapping, staging, rollout, monitoring hoặc thông báo.
3. Nêu bộ **minimum consumer-driven contract tests** cho v1.2, bao gồm trường hợp partial → confirmed và một unknown enum.
4. Đề xuất thứ tự rollout bảo đảm dữ liệu không bị rơi hoặc tính sai khi producer bật enum mới.
5. Viết tiêu chí phát hiện và xử lý khi 07:50 dashboard chưa có dữ liệu do Silver trễ.
6. Giả sử source đã phát 200 event partial nhưng phát hiện sai mapping Gold. Mô tả cách dừng ảnh hưởng, sửa và kiểm chứng trước khi xuất bản lại.

### 10.2. Đáp án tự đối chiếu

**Câu 1.** Tử số = **5**, mẫu số = **10**, tỷ lệ = **50%**. Hai yêu cầu chỉ partial không đáp ứng định nghĩa full confirmation; event duplicate không tạo thêm request; event CONFIRMED sau hạn không thuộc cửa sổ 7 ngày. Nếu analytics đếm partial thành confirmed, kết quả sai là **7/10 = 70%**, lệch **20 điểm phần trăm**.

**Câu 2.** Phân vai mẫu:

| Việc | Owner chính | Bên cùng xác nhận |
| --- | --- | --- |
| Contract v1.2, state semantics, sample event | Source | Platform + analytics |
| Parser, Kafka offset, DLQ, unknown status policy | Platform | Source |
| Producer sample và schema checks | Source | Platform |
| dbt mapping, Gold tests, metric v1 | Analytics | Source + business owner |
| Staging end-to-end, duplicate/late event | Platform điều phối | Source + analytics |
| Bật enum production | Source | Platform xác nhận readiness, analytics sign-off |
| SLO, backlog, freshness alert | Platform | Source + analytics |
| Dashboard partial và thông báo người dùng | Analytics | Domain/data product owner |

**Câu 3.** Tối thiểu cần kiểm thử: (a) event đầy đủ field bắt buộc; (b) tất cả enum cũ và mới giải mã đúng; (c) PARTIALLY_CONFIRMED được giữ ở Silver nhưng không tính metric v1; (d) partial → confirmed trong hạn tính **một** request; (e) retry event_id không làm tăng số; (f) event out-of-order dùng source_revision đúng; (g) unknown enum đi quarantine/alert theo contract, không bị âm thầm đếm; (h) xác nhận quá hạn không vào metric. Có thể bổ sung kiểm tra schema registry compatibility và đo SLO.

**Câu 4.** Cập nhật contract và consumer tests → triển khai parser/platform có thể xử lý v1.2 → cập nhật dbt mapping và dashboard ở trạng thái tương thích → chạy staging/shadow, sign-off → nguồn bật feature flag trên tập nhỏ → theo dõi DLQ, Silver freshness, metric diff, partial count → mở rộng rollout → cập nhật catalog/runbook. Không phát dữ liệu mới trước khi downstream sẵn sàng, trừ khi có vùng raw/quarantine giữ an toàn và kế hoạch xử lý lại.

**Câu 5.** Ở 07:50, xác định dashboard đang đọc Gold version nào; kiểm tra job Gold hoàn tất chưa, Silver watermark/lag và dữ liệu nguồn đã publish chưa. Nếu lỗi do connector/lag, **Platform** on-call là chủ trì; liên hệ Source nếu topic thiếu event và Analytics nếu Gold cần gắn nhãn stale hoặc dừng publish. Không trình bày số hôm trước như số mới. Dù mục tiêu là trước 08:00, nên alert đủ sớm theo runbook để có thời gian chẩn đoán; nếu không thể đạt, thông báo trạng thái và giờ cập nhật **khi đã được xác minh**, không tự suy đoán.

**Câu 6.** Tạm dừng Gold publish/đánh dấu dashboard có thể sai; giữ nguyên event raw và phiên bản đầu vào, xác định commit mapping lỗi. Analytics sửa logic và test fixture; Platform giữ ingestion ổn định, có thể hỗ trợ snapshot pin/backfill. Chạy lại trên cùng input hoặc tập input đã xác định, so số partial/full, metric v1 và data quality; chỉ xuất bản version mới sau sign-off. Nếu Gold đã phát hành sai, lưu lineage, phạm vi ảnh hưởng và quyết định điều chỉnh số liệu cùng thông báo tới người dùng liên quan. Dừng producer chỉ khi cần thiết để ngăn tác động và đã thống nhất phương án an toàn.

## 11. Checklist phát triển liên nhóm theo DataOps

Trước khi đưa thay đổi của sản phẩm dữ liệu vào production, hãy hỏi:

- [ ] **Có owner:** biết rõ source owner, platform owner, analytics/data product owner và kênh on-call?
- [ ] **Có hợp đồng:** schema, semantics, time, delivery, quality, data classification, version và change policy đã được duyệt?
- [ ] **Có impact map:** các bảng, pipeline, metric, dashboard và consumer ngoài hệ thống đã được xem xét?
- [ ] **Có kế hoạch tương thích:** đã chọn thứ tự phát hành producer/consumer, canary, khả năng xử lý enum/field cũ và mới?
- [ ] **Có kiểm thử đủ lớp:** producer, contract integration, CDC/Spark, dbt/Gold, metric, dashboard và negative paths?
- [ ] **Có tiêu chí vận hành:** SLI/SLO có định nghĩa đo rõ ràng, alert có owner và runbook?
- [ ] **Có bằng chứng lineage:** code revision, artifact, contract version, run ID và input/output dataset version của lần phát hành?
- [ ] **Có an toàn khi lỗi:** rollback/forward-fix, quarantine, backfill và quyết định về số lịch sử đã sẵn sàng?
- [ ] **Có nghiệm thu:** người sở hữu metric và consumer chịu ảnh hưởng đã kiểm tra kết quả, mọi cảnh báo quan trọng được xử lý?
- [ ] **Có vòng phản hồi:** sau phát hành, thay đổi được theo dõi, tài liệu được cập nhật và action items có người chịu trách nhiệm?

Phối hợp hiệu quả giữa đội nguồn, đội nền tảng và đội phân tích không phải là việc mỗi nhóm hoàn thành ticket của mình. Đó là việc **cùng duy trì một chuỗi hợp đồng và bằng chứng đáng tin từ sự kiện nghiệp vụ đến chỉ số cuối cùng**. Khi trách nhiệm, kiểm thử, version và tín hiệu vận hành được kết nối, DataOps giúp nền tảng dữ liệu thay đổi thường xuyên mà vẫn giữ được độ chính xác, tính kịp thời và khả năng giải thích kết quả.
