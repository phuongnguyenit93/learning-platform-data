# Data quality ownership

Trong chương **Accuracy và chất lượng** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **data quality ownership** là mô hình xác định **ai chịu trách nhiệm cuối cùng về ý nghĩa, mức chất lượng, quyết định sử dụng và xử lý sai lệch của từng tài sản dữ liệu**, đồng thời phân định ai thiết kế kiểm soát, ai vận hành, ai giám sát và ai sửa nguyên nhân gốc.

Một doanh nghiệp có thể có hàng trăm bảng, hàng nghìn trường và nhiều luồng sao chép giữa ứng dụng, data warehouse, báo cáo, dịch vụ AI, log, kho lưu trữ và đối tác. Khi số điện thoại giao hàng sai, tổng doanh thu bị đếm trùng, trạng thái đơn không nhất quán hoặc hồ sơ đã xóa vẫn hiện trong search index, một câu hỏi thường khó trả lời hơn cả việc viết câu SQL tìm bản ghi lỗi là: **ai có quyền quyết định giá trị đúng, ai chịu trách nhiệm sửa tại nguồn và ai bảo đảm các hệ thống nhận dữ liệu được cập nhật?**

**Data owner** không nhất thiết trực tiếp sửa từng giá trị, viết từng validator hay quản trị database. Trách nhiệm owner là **định nghĩa mục đích và mức chất lượng phù hợp nghiệp vụ; quyết định chấp nhận hoặc yêu cầu khắc phục rủi ro; phân công các vai trò thực thi và chứng minh dữ liệu đủ tin cậy để dùng đúng mục đích**. Data steward, producer, engineering team, custodian, consumer và các đầu mối Security/Privacy cùng tham gia nhưng không thay nhau một cách mơ hồ.

Trong lĩnh vực bảo vệ dữ liệu, ownership đặc biệt quan trọng vì **độ chính xác** không thể tách khỏi **minimization**. Thu thập thêm mười trường “đề phòng đối soát” có thể tăng rủi ro và không cải thiện chất lượng; trái lại, loại bỏ một trường chứng từ cần thiết không có phương án thay thế có thể làm dữ liệu không còn đúng cho mục đích bắt buộc. Chất lượng cần được đánh giá **fit-for-purpose** cùng với classification, C/I/A, phạm vi truy cập, chia sẻ, retention, xóa và các bản sao downstream.

> **Nguyên tắc cốt lõi:** Mọi tài sản và quy tắc chất lượng quan trọng phải có **người chịu trách nhiệm quyết định**, **đội thực thi**, **tiêu chí đo**, **ngưỡng xử lý**, **đường báo lỗi** và **bằng chứng đóng sai lệch**. Không thể gọi một dataset là “đã có owner” chỉ vì có tên một phòng ban trong catalog.

Bài viết cung cấp mô hình vai trò, trách nhiệm ở các cấp field/dataset/pipeline, ví dụ SQL và Java/Spring Boot, policy YAML, quy trình đo–phát hiện–khắc phục, trường hợp tranh chấp nguồn đúng, bài tập và checklist. Các ví dụ sử dụng dữ liệu giả lập, không phải quy định pháp lý hoặc chính sách cố định cho một doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **data quality ownership** và phân biệt ownership, stewardship, custody, production và consumption.
2. Xác định **đơn vị gắn trách nhiệm**: data domain, data product, dataset, field, rule, pipeline và bản sao dẫn xuất.
3. Mô tả những chiều chất lượng quan trọng như accuracy, completeness, validity, consistency, timeliness, uniqueness, integrity và provenance.
4. Phân định ai đặt quy tắc, ai chốt **source of truth**, ai sửa tại nguồn, ai phê duyệt ngoại lệ và ai thông báo downstream.
5. Xây **RACI** và tuyến escalation khi nhiều phòng ban cùng sử dụng một dataset.
6. Thiết kế **data quality SLI/SLO** có mẫu số, cửa sổ đo, tác động và owner rõ ràng.
7. Viết **data contract** chứa yêu cầu nghiệp vụ, schema, constraints, chất lượng, phân loại và quản trị vòng đời.
8. Phân biệt kỹ thuật validation với quyết định **giá trị nghiệp vụ nào là đúng**.
9. Tổ chức phát hiện, triage, quarantine, correction, reprocessing và kiểm chứng dữ liệu đã sửa.
10. Gắn data quality với quyền sửa, classification/C/I/A, purpose limitation, masking, log, test, backup, retention và deletion.
11. Kiểm thử chất lượng dữ liệu ở nguồn lẫn downstream mà không sao chép bản rõ không cần thiết.
12. Đo hiệu quả vận hành bằng bằng chứng thay vì chỉ số dashboard thiếu người chịu trách nhiệm.

## 2. Ownership không chỉ là có tên trên data catalog

Một catalog có thể ghi:

~~~text
Asset: orders.delivery_contact
Owner: Operations Department
Status: Active
~~~

Thông tin này chưa trả lời:

- Ai quyết định định dạng và ngữ nghĩa **recipient_phone** hợp lệ?
- Khi phone không gọi được, lỗi thuộc nguồn người dùng, hệ thống nhập liệu hay tích hợp đối tác?
- Khi **delivery_status** của ứng dụng khác với dữ liệu kho, bên nào là nguồn chuẩn?
- Ai duyệt mục tiêu freshness của bản báo cáo?
- Ai phê duyệt cách sửa dữ liệu lịch sử và thông báo người nhận?
- Có thể thay giá trị theo lời nói của người dùng hay phải có bằng chứng/xác minh?
- Ai xử lý ảnh hưởng tới dữ liệu đang bị legal hold hoặc yêu cầu xóa?
- Khi xảy ra sự cố ngoài giờ, ai có quyền quyết định tạm khóa một bản export?

Một ownership model tốt phải gắn **quyền ra quyết định + nghĩa vụ theo dõi + tuyến hành động + bằng chứng**.

### 2.1. Trách nhiệm cấp quản trị và cấp thực thi

| Loại trách nhiệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Accountability** | Ai chịu trách nhiệm cuối về mức chất lượng phù hợp mục đích? | Data owner của đơn hàng |
| **Definition** | Ai định nghĩa “đơn giao thành công” và ngưỡng hợp lệ? | Owner phối hợp chuyên gia nghiệp vụ/steward |
| **Implementation** | Ai viết validator/query/test và sửa pipeline? | Application/data engineering |
| **Operation** | Ai chạy job, kiểm tra lỗi, truy vết lineage? | Custodian, SRE/data operations |
| **Correction authority** | Ai được phép đổi giá trị nguồn và theo bằng chứng nào? | Workflow đã được nghiệp vụ phê duyệt |
| **Consumption responsibility** | Ai dùng dữ liệu và phản hồi dữ liệu không đủ tin cậy? | BI/finance/AI product owner |
| **Independent review** | Ai xem quyền, nhãn, nghĩa vụ, an toàn và privacy? | Security/Privacy/Legal theo phạm vi |

Một kỹ sư có thể phụ trách vận hành database nhưng **không có đủ thẩm quyền nghiệp vụ** để tự tuyên bố một số tiền phải là 0 hay một đơn đã giao.

## 3. Data owner, steward, custodian, producer và consumer

### 3.1. Data owner

Data owner thường là người hoặc vai trò được tổ chức giao **quyền quyết định về ý nghĩa, mục đích sử dụng, rủi ro và tiêu chuẩn chất lượng** của một data domain hoặc asset.

Owner cần:

- Xác định các dữ liệu nào có giá trị và mục đích nào được phê duyệt.
- Chọn những chiều chất lượng bắt buộc cho từng use case.
- Thông qua business definitions và rules, ví dụ thế nào là “giao thành công”.
- Định nghĩa chất lượng mục tiêu, ngưỡng cảnh báo và hành động khi vi phạm.
- Phân công steward, technical owners, escalation và ưu tiên khắc phục.
- Phê duyệt thay đổi semantics/nguồn chuẩn qua cơ chế phù hợp.
- Đánh giá tác động khi cho phép dùng dữ liệu chưa đạt chất lượng.
- Phối hợp xử lý quyền truy cập, chia sẻ và retention theo thẩm quyền.

Owner **không mặc nhiên là người có quyền SQL sửa mọi cột**; thẩm quyền quyết định và quyền thao tác kỹ thuật cần được phân biệt.

### 3.2. Data steward

Data steward duy trì ngữ nghĩa và chất lượng ở mức hoạt động:

- Data dictionary, glossary, schema và field descriptions.
- Mapping field giữa source và consumer.
- Chăm sóc business rules, kiểm tra chất lượng, test cases.
- Triage lỗi, xác minh source, chuẩn bị hồ sơ correction.
- Theo dõi lineage, dữ liệu dẫn xuất, ticket và quyết định.
- Cập nhật catalog, SLA/SLO, hướng dẫn sử dụng và quality status.

Steward có thể đề xuất thay rule, nhưng những quyết định ảnh hưởng lớn tới nghiệp vụ hoặc nghĩa vụ phải theo quyền của owner/approver.

### 3.3. Data custodian

Custodian là nhóm chịu trách nhiệm **quản trị kỹ thuật và bảo vệ nơi lưu/luồng xử lý**: database, ingestion, backup, access controls, availability, retention jobs, monitoring. Custodian thực thi quy tắc đã được duyệt và cung cấp bằng chứng rằng chúng chạy thật.

### 3.4. Data producer

Producer là hệ thống/đội tạo hoặc cung cấp giá trị, ví dụ Order API, CRM, hệ thống nhập liệu, đối tác vận chuyển. Producer chịu trách nhiệm áp schema, validate khi có thể, gắn event time, version, provenance và thông báo khi contract thay đổi.

### 3.5. Data consumer

Consumer là nhóm/sản phẩm sử dụng dữ liệu: báo cáo tài chính, BI, support, ML feature pipeline. Consumer cần xác định **mức chất lượng fit-for-purpose**, không tự làm dữ liệu “chuẩn” bằng cách sửa bản copy khi chưa phối hợp với source owner.

### 3.6. Security, Privacy và Compliance

Các nhóm này đánh giá bảo vệ, quyền, tác động và nghĩa vụ theo phạm vi áp dụng; họ **không tự trở thành owner của mọi giá trị nghiệp vụ** chỉ vì dữ liệu mang nhãn Confidential.

## 4. Mô hình RACI cho data quality ownership

RACI phân biệt **Responsible** (thực hiện), **Accountable** (chịu trách nhiệm cuối), **Consulted** (được tham vấn) và **Informed** (được thông báo). Nên có một đầu mối A rõ cho từng quyết định hoặc quy trình escalation khi quyết định có nhiều domain.

| Công việc | Business data owner | Steward | Producer engineer | Custodian/platform | Consumer owner | Security/Privacy |
|---|---|---|---|---|---|---|
| Định nghĩa “đơn giao thành công” | A | R | C | I | C | I |
| Xác định required fields theo use case | A | R | C | I | C | C |
| Đặt ngưỡng freshness cho BI | A | R | C | C | C | I |
| Triển khai validation ở API | C | C | A/R | C | I | C |
| Vận hành quality checks/pipeline | C | C | R | A/R | I | C |
| Duy trì glossary/data contract | A | R | C | C | C | C |
| Điều tra bản ghi sai | A | R | R | C | C | C khi rủi ro liên quan |
| Quyết định nghiệp vụ sửa giá trị | A | R | C | C | C | C nếu cần |
| Áp correction và replay an toàn | C | C | R | A/R | I | C |
| Đánh giá dữ liệu có đủ cho model/report | C | C | C | I | A/R | C |
| Thiết kế kiểm soát bảo mật dữ liệu | C | C | R | R | I | A/R theo chính sách |
| Định nghĩa nghĩa vụ privacy/legal | C | C | I | I | C | A/R theo thẩm quyền |
| Chấp nhận sai lệch có giới hạn | A theo loại tác động | R | C | C | C | C/đồng phê duyệt khi bắt buộc |

Bảng là **mẫu để thảo luận**, không phải phân quyền pháp lý cố định. Với hoạt động có A kỹ thuật và A nghiệp vụ khác nhau, phải định nghĩa rõ **quyết định nào thuộc mỗi bên**; không để hai người đều tưởng người kia chịu trách nhiệm.

### 4.1. Khi một người giữ nhiều vai trò

Đội nhỏ có thể để một người là steward và kỹ sư vận hành, nhưng vẫn cần **ghi rõ quyền phê duyệt**, kiểm soát thay đổi, bằng chứng và nguyên tắc tách nhiệm vụ ở quyết định rủi ro cao.

### 4.2. Data owner không phải một địa chỉ email chung

Một mailbox như data-team@example.test có thể dùng để tiếp nhận, nhưng phải có **người chịu trách nhiệm, người thay thế, thời gian phản hồi và quyền quyết định**. Nếu người owner chuyển việc, phải có quá trình bàn giao và review quyền.

## 5. Owner ở cấp nào: domain, dataset, field, pipeline hay data product?

Một quyết định cần lựa chọn độ hạt của ownership.

| Đơn vị | Khi phù hợp | Ví dụ |
|---|---|---|
| **Data domain** | Ngữ nghĩa chung nhiều asset | Order/Delivery domain |
| **Data product** | Cung cấp data contract cho consumers | Delivery performance dataset |
| **Dataset/table** | Một tập dữ liệu có lifecycle và người dùng rõ | orders, deliveries, support_tickets |
| **Field/attribute** | Trường có semantics, độ nhạy cảm hoặc nguồn chuẩn riêng | recipient_phone, delivered_at |
| **Rule/SLI** | Quy tắc do chuyên môn khác nhau xác nhận | delivery_status_transition_valid |
| **Pipeline/job** | Trách nhiệm triển khai, lỗi vận hành | order_to_warehouse_etl |
| **Derived asset** | Output được dùng cho quyết định độc lập | daily_on_time_rate |
| **Shared reference data** | Nhiều domain dùng cùng bảng chuẩn | shipping_region_codes |

### 5.1. Một data product có thể có nhiều technical owners

Ví dụ report giao hàng dùng dữ liệu từ order, delivery assignment và refund. Cần một owner chịu trách nhiệm **ngữ nghĩa của báo cáo đầu ra**, trong khi từng nguồn vẫn có owner quyết định giá trị tại domain mình. Khi quy tắc khác nhau, phải có đường đối soát và escalation liên domain.

### 5.2. Trường nhạy cảm có owner riêng không?

Không cần tạo vô số owner cho từng cột. Có thể gắn **field steward/specialist** và kế thừa accountable owner từ asset, ngoại trừ trường có nghiệp vụ rất khác hoặc nghĩa vụ chuyên biệt. Hệ thống phải thể hiện ai quyết định nếu field gặp lỗi.

### 5.3. Không nhầm technical lineage với accountability

Biết field có nguồn từ bảng X chưa chứng minh **ai chịu trách nhiệm về đúng/sai** nếu field bị transform qua pipeline. Nên lưu cả lineage kỹ thuật và business responsibility cho đầu ra.

## 6. Chất lượng là “fit-for-purpose”, không phải một điểm số chung

Một giá trị có thể đúng cho tác vụ A nhưng không đủ cho tác vụ B. Ví dụ, **delivery_region** mức quận có thể đủ để lập kế hoạch năng lực, nhưng không đủ cho giao hàng tới nhà cụ thể. Một bản ghi cập nhật mỗi giờ có thể đủ cho BI hằng ngày nhưng không phù hợp điều phối giao hàng thời gian thực.

### 6.1. Các chiều chất lượng phổ biến

| Chiều | Câu hỏi | Ví dụ rule |
|---|---|---|
| **Accuracy** | Dữ liệu phản ánh thực tế/nguồn đã xác minh đúng không? | delivered_at khớp chứng cứ giao hàng hợp lệ |
| **Completeness** | Có đủ thông tin bắt buộc cho mục đích không? | Mỗi vận đơn active có status hợp lệ |
| **Validity** | Giá trị thỏa miền/format/quy tắc không? | status thuộc enum đã phê duyệt |
| **Consistency** | Dữ liệu có mâu thuẫn giữa các hệ thống không? | Tổng đơn BI phù hợp ledger sau đối soát |
| **Timeliness/Freshness** | Có đủ mới để dùng không? | Sự kiện trạng thái tới downstream trong ngưỡng |
| **Uniqueness** | Có bản ghi lặp sai nghiệp vụ không? | Không có hai logical orders cùng idempotency key |
| **Integrity** | Quan hệ và ràng buộc còn đúng không? | Delivery event tham chiếu order tồn tại |
| **Provenance** | Biết nguồn, thời điểm và biến đổi không? | status có source system và event reference |
| **Representativeness** | Tập dữ liệu có phù hợp quần thể cần phân tích không? | Sample chỉ gồm một vùng không đại diện toàn quốc |
| **Interpretability** | Consumer hiểu trường và đơn vị đo không? | amount ở đơn vị tiền nào; time zone là gì? |

Một số chiều có các định nghĩa khác nhau theo framework; **owner phải ghi định nghĩa cụ thể** để tránh dashboard đo nhầm.

### 6.2. Accuracy không đồng nghĩa validity

Một phone có đúng định dạng vẫn có thể không còn thuộc người nhận. Một timestamp hợp lệ ISO 8601 vẫn có thể sai mốc nghiệp vụ. Một mã vùng tồn tại trong danh mục có thể không đúng địa chỉ thực.

### 6.3. Completeness không phải cứ trường trống là lỗi

Nếu khách không cung cấp “ghi chú giao hàng” vì không cần, null có thể hoàn toàn hợp lệ. **Không thu dữ liệu tùy chọn** có thể tốt hơn bắt người dùng điền thêm để cải thiện một tỷ lệ completeness giả.

### 6.4. Quality score không thay quyết định theo chiều

Một dataset có 99,9% valid formats nhưng 2% trường chuyển tiền sai vẫn có thể không thể dùng cho đối soát. Owner phải chọn chiều và ngưỡng theo **tác động tới quyết định**, không lấy trung bình vô điều kiện.

## 7. Nguồn chuẩn (source of truth) và quyền xác định sự thật

Không phải mọi bảng đều là nguồn chuẩn cho mọi trường. Thông tin được nhập ở CRM, cập nhật tại Order API, xác nhận bởi đối tác vận chuyển và tổng hợp ở BI có thể khác nhau vì độ trễ hoặc ngữ nghĩa.

### 7.1. Source of truth có thể ở cấp field

| Field | Nguồn chuẩn giả định | Bằng chứng quyết định |
|---|---|---|
| order_total | Transaction ledger/order pricing được duyệt | Quy tắc tính phí và đối soát |
| delivery_status | Delivery state machine/event source | Event transitions hợp lệ |
| recipient_phone | Customer contact được xác minh cho vận đơn | Workflow cập nhật liên hệ |
| shipping_address | Địa chỉ đã chốt cho lần giao đang thực hiện | Lịch sử thay đổi và xác nhận |
| refund_state | Payment/refund provider + ledger reconciliation | Bằng chứng xử lý/ref và trạng thái |
| delivery_region | Derived from approved address mapping | Version của mapping/reference data |
| report_day | Derived from delivered_at theo timezone policy | Định nghĩa ngày báo cáo |

Bảng mang tính ví dụ; owner phải phê duyệt nguồn thực tế và trường hợp override.

### 7.2. Dữ liệu đến muộn và source conflict

Một hệ thống trạng thái đơn có thể lưu “IN_DELIVERY” trong khi đối tác vừa gửi “DELIVERED”; đây có thể là **độ trễ hợp lệ**, không nhất thiết là lỗi sai tuyệt đối. Owner cần định nghĩa freshness window, event-time ordering, conflict resolution và khi nào ghi nhận discrepancy.

### 7.3. Không dùng “last write wins” vô điều kiện

Giá trị cập nhật gần nhất không mặc nhiên đáng tin nhất: dữ liệu có thể đến trễ, retry sai thứ tự, hoặc được ghi từ nguồn không có thẩm quyền. Cần **source priority, event ID, version, verified evidence và business transitions**.

### 7.4. Không tự sửa theo đa số

Nếu hai hệ thống ghi 250.000 và một hệ thống ledger ghi 275.000, không thể suy giá trị phổ biến hơn là đúng. Chốt sự thật cần quy tắc nghiệp vụ và chứng cứ, không chỉ phép vote.

## 8. Data glossary và semantic ownership

Một phần đáng kể lỗi chất lượng không xuất phát từ giá trị sai, mà do **hai bên hiểu field khác nhau**.

Ví dụ “delivery_date” có thể là:

- Ngày giao dự kiến.
- Ngày đối tác xác nhận đã giao.
- Ngày hệ thống nhận sự kiện.
- Ngày theo múi giờ kho dữ liệu.
- Ngày nghiệp vụ dùng trong báo cáo SLA.

Nếu không có business definition, một trường có kiểu DATE và không null vẫn có thể tạo báo cáo sai.

### 8.1. Mục glossary tối thiểu

~~~yaml
term_id: delivered_at
label: Thời điểm giao thành công
definition: >
  Thời điểm của sự kiện giao thành công được chấp nhận
  theo quy tắc trạng thái của nghiệp vụ vận chuyển.
data_type: timestamp_with_timezone
business_owner_role: delivery_data_owner
steward_role: delivery_data_steward
reference_source: approved_delivery_event_source
quality_rules:
  - valid_terminal_transition
  - consistent_with_delivery_event_time
  - not_before_order_creation_after_business_review
disallowed_interpretations:
  - event_ingested_at
  - promised_delivery_time
review_trigger:
  - change_in_delivery_event_semantics
  - new_carrier_integration
~~~

Đây là ví dụ minh họa. Quy tắc so với order creation cần xét các tình huống migration, backfill và timezone, không áp cứng nếu domain có ngoại lệ hợp lệ.

### 8.2. Business term khác physical column

Một business term có thể được hiện thực qua nhiều cột/bảng. Nếu thay tên cột mà ngữ nghĩa giữ nguyên, business owner vẫn chịu trách nhiệm; technical owner phải bảo đảm mappings và version được cập nhật.

### 8.3. Unit, locale và timezone

Các lỗi phổ biến: VND vs đồng/đơn vị nhỏ, UTC vs giờ địa phương, mã quốc gia, dấu phân cách số, ngày tháng, Unicode/tiếng Việt, số điện thoại quốc tế. Owner phải quyết định canonical representation và quy tắc chuyển đổi.

## 9. Data contracts: nơi owner chuyển kỳ vọng thành ràng buộc

Một **data contract** mô tả những gì producer cam kết với consumer: schema, semantics, validations, freshness, phạm vi, evolution và cách xử lý khi thay đổi.

Một contract tốt cần hai lớp:

1. **Business contract:** ý nghĩa, mục đích, tiêu chí đúng, acceptance và owner.
2. **Technical contract:** field, type, nullability, enum, event version, SLI/checks, nơi nhận và backward compatibility.

### 9.1. Contract nên có mục nào?

- Asset ID/version và producer/service ownership.
- Data owner/steward/custodian/consumer representatives.
- Purpose, consumer use cases và criticality.
- Classification labels/field tags và C/I/A.
- Field names, types, units, definitions, allowed nulls.
- Stable keys, idempotency, partition/window semantics.
- Quality rules và expected thresholds.
- Sample datasets hư cấu và expected test results.
- Freshness/delivery semantics (event time vs ingest time).
- Schema evolution, deprecation/notification.
- Failure mode: reject, quarantine, degrade, pause publication.
- Security/field access, sharing, retention và deletion.
- Escalation contact, remediation target, version và review trigger.

### 9.2. Contract không chỉ là OpenAPI/Avro/JSON Schema

Schema kiểm tra một số cấu trúc và format, nhưng không xác minh được mọi **accuracy**. Một timestamp đúng định dạng có thể là thời gian ingest chứ không phải giao hàng. Cần rule nghiệp vụ, nguồn chứng cứ và chủ trách nhiệm.

### 9.3. Khi consumer yêu cầu thêm dữ liệu

Không tự cho producer thêm toàn bộ customer profile vào event vì consumer “có thể cần”. Consumer nên nêu mục đích và field tối thiểu, data owner xem xét, Security/Privacy kiểm tra nghĩa vụ khi cần, rồi version contract.

## 10. SLI/SLO chất lượng dữ liệu: ai đặt mục tiêu và ai đo?

**Service Level Indicator (SLI)** ở đây là phép đo định lượng chất lượng data product. **Service Level Objective (SLO)** là ngưỡng mục tiêu cho một cửa sổ và tập dữ liệu đã xác định. Không lấy các ngưỡng ví dụ dưới đây làm SLA bắt buộc.

### 10.1. SLI phải có mẫu số rõ

Ví dụ completeness:

~~~text
mandatory_field_completeness =
    số record hợp lệ có đủ trường bắt buộc cho use case
    ---------------------------------------------------
    tổng số record hợp lệ thuộc scope đo
~~~

Nếu đưa record đã bị loại đúng theo policy vào mẫu số, kết quả có thể sai. Nếu chỉ đo bản ghi còn lại sau khi drop lỗi, tỷ lệ có thể **đẹp giả tạo**.

### 10.2. Accuracy cần nguồn kiểm chứng

~~~text
verified_accuracy =
    số giá trị phù hợp ground truth đã xác minh
    --------------------------------------------
    số giá trị được kiểm chứng trong mẫu hợp lệ
~~~

Mẫu phải mô tả phương pháp lấy mẫu, phạm vi đại diện, thời điểm, sai số và chất lượng của **ground truth**. Không dùng “khớp với database B” làm accuracy nếu B cũng sao dữ liệu sai từ A.

### 10.3. Freshness SLI

~~~text
data_freshness_lag =
    thời điểm dữ liệu sẵn sàng cho consumer
    - thời điểm sự kiện nghiệp vụ (theo định nghĩa)

on_time_delivery_ratio =
    số event tới trong ngưỡng freshness đã phê duyệt
    ------------------------------------------------
    số event thuộc phạm vi đã quan sát và xác minh
~~~

Cần phân biệt **event time**, **ingestion time**, **processing time** và tác động retry. Nếu không biết thời điểm nghiệp vụ, không được tự coi ingestion time là thời điểm đúng.

### 10.4. SLO theo độ quan trọng và use case

| Data use case | SLI minh họa | Nguyên tắc chọn SLO |
|---|---|---|
| Điều phối giao hàng | Event freshness | Đáp ứng khoảng trễ chấp nhận được cho vận hành |
| Báo cáo đối soát | Reconciliation discrepancy | Theo ngưỡng tài chính được duyệt |
| BI hằng ngày | Completion before reporting cut-off | Theo thời điểm chốt báo cáo |
| CRM liên hệ | Verified contact accuracy sample | Theo quy trình xác minh và độ cũ |
| ML feature pipeline | Feature completeness và distribution drift | Theo yêu cầu mô hình và nguy cơ quyết định sai |
| Audit/event evidence | Referential integrity và immutability | Theo yêu cầu bằng chứng thực tế |

Owner xác định ngưỡng phù hợp mục đích; engineering/custodian xác định phép đo và khả năng vận hành; consumers phải xác nhận **ngưỡng đủ để dùng**, không tự chuyển SLO kỹ thuật thành bảo đảm pháp lý.

## 11. Quality rule có người chịu trách nhiệm

Mỗi rule cần metadata:

~~~yaml
rule_id: DELIVERY-STATUS-TRANSITION-001
name: Trạng thái giao hàng có chuyển tiếp hợp lệ
owner_role: delivery_data_owner
steward_role: delivery_data_steward
technical_owner: delivery_api_team
scope: delivery_events
definition_version: "v2"
severity: high
inputs:
  - previous_status
  - next_status
  - event_type
  - event_time
assertion: approved_state_machine_transition
failure_handling:
  ingest_action: quarantine_or_reject_by_contract
  alert_route: delivery_data_quality_queue
  downstream_action: suppress_unverified_status_publication
evidence:
  raw_sensitive_payload_in_alert: false
  capture_rule_version: true
review_triggers:
  - new_carrier
  - new_delivery_state
  - state_machine_change
~~~

Một rule dù có tên và metric vẫn chưa có ownership nếu **không có người quyết định ngoại lệ và sửa khi không đạt**.

### 11.1. Quy tắc mức độ nghiêm trọng

Một record trống trường optional có thể chấp nhận; sai settlement amount hoặc delivery status có thể gây tổn thất nghiệp vụ. Xếp severity theo **tác động và khả năng khắc phục**, không chỉ theo tỷ lệ dòng lỗi.

### 11.2. Rule fail: reject hay quarantine?

- **Reject:** khi dữ liệu không đủ để xử lý an toàn và producer có thể sửa.
- **Quarantine:** khi cần giữ evidence theo mục đích hợp lệ trong vùng hạn chế để điều tra.
- **Warn + continue:** khi lỗi không ảnh hưởng quyết định nhạy cảm và có hạn xử lý.
- **Block publication:** khi dữ liệu có thể làm sai một báo cáo hoặc quyết định quan trọng.
- **Manual review:** khi không thể xác định sự thật tự động.

Mọi lựa chọn cần được owner/consumer chấp nhận theo loại tác động; không mặc định drop mọi record lỗi vì sẽ làm sai completeness.

## 12. Data quality lifecycle: theo dõi trách nhiệm từ nguồn tới sử dụng

Một luồng có thể có nhiều điểm tạo sai lệch.

~~~mermaid
flowchart LR
    A["Data collection / entry"] --> B["Producer validation"]
    B --> C["Source-of-truth store"]
    C --> D["ETL / event / APIs"]
    D --> E["Data product / serving"]
    E --> F["Consumer use and feedback"]
    F --> G["Quality incident / correction request"]
    G --> H["Business owner + steward triage"]
    H --> I["Authorized correction at source"]
    I --> J["Reprocess / reconcile downstream"]
    J --> K["Verify SLI, outputs and evidence"]
    K --> F
~~~

### 12.1. Dữ liệu được nhập từ người dùng

Không nên chuyển mọi lỗi sang user. Form, validation, hướng dẫn nhập liệu và tích hợp có thể tạo sai. Owner cùng product team phải cải thiện **design ở điểm thu**, không chỉ xây job làm sạch sau.

### 12.2. Data ingestion

Producer nên xác thực schema và business invariants trong phạm vi có thể, gắn source provenance, event ID, version, event time; consumer kiểm tra contract và xử lý unknown/malformed an toàn.

### 12.3. ETL và biến đổi

Transform có thể đổi đơn vị, timezone, join thiếu khóa, loại record không chủ ý hoặc làm mất field nhạy cảm cần chứng từ. Technical owner cần unit/integration tests và lineage; output owner cần chứng minh semantics đúng.

### 12.4. Consumption

Consumer không chỉ “đọc dashboard”; họ cần xác nhận tiêu chí đủ tin cậy trước khi ra quyết định, phản hồi lỗi và không tự sửa raw data bản copy làm khó đối soát.

## 13. Ai chịu trách nhiệm khi lỗi xảy ra ở downstream?

Một lỗi có thể bắt đầu ở nguồn hoặc trong pipeline:

| Nguồn lỗi | Ai điều tra đầu tiên? | Ai quyết định sửa? |
|---|---|---|
| Người nhập phone sai | Product/support và steward | Owner theo quy trình xác minh |
| API cho nhập trạng thái không hợp lệ | Producer team | Business owner quyết định state rule; engineering sửa code |
| ETL chuyển UTC sai | Data engineering | Owner đầu ra xác nhận semantics; engineering sửa |
| BI join nhân đôi order | Analytics engineering | Report owner chốt cách tính, engineering sửa |
| Partner gửi event trễ | Integration owner + đối tác | Domain owner chốt lateness/exception |
| Schema thay mà consumer chưa cập nhật | Producer/consumer technical owners | Data product owners thống nhất contract |
| Dữ liệu đã xóa còn ở index | Custodian/search owner | Privacy/Data owner xem phạm vi xóa; engineering xử lý |
| AI suy thông tin sai từ nguồn chuẩn | AI product owner | Chủ sản phẩm quyết định validation và mức sử dụng |

### 13.1. Không “đá ticket” qua nhiều đội

Tạo một **incident coordinator/triage owner** giữ trách nhiệm theo dõi đến khi có người chịu sửa gốc; các đội phối hợp theo linh kiện. Nếu chưa xác định nguyên nhân, vẫn có người chịu trách nhiệm **khôi phục an toàn và thông báo consumer**.

### 13.2. Mỗi bản sao có technical owner và lineage

Một field sai ở data warehouse không đương nhiên do producer; có thể do transformer. Catalog cần chỉ rõ **người sở hữu tầng output** và ai kiểm tra correlation với nguồn.

### 13.3. Không sửa bản copy để “đẹp dashboard” rồi quên nguồn

Một analyst sửa CSV cục bộ không phải correction có quản trị. Nếu cần manual adjustment cho báo cáo, phải ghi điều chỉnh, approver, nguồn chứng cứ, scope và cách reconcile lại với source of truth.

## 14. Quy trình phát hiện → triage → correction → xác minh

Một workflow quản trị chất lượng có thể gồm:

~~~mermaid
flowchart TD
    A["Quality rule / consumer reports issue"] --> B["Open issue with asset, field, scope, evidence ref"]
    B --> C["Triage: owner + steward + technical"]
    C --> D{"Rủi ro sử dụng sai dữ liệu?"}
    D -->|Có| E["Block or label output as not fit-for-use"]
    D -->|Không| F["Continue with monitored exception if approved"]
    E --> G["Identify source, transformations and affected copies"]
    F --> G
    G --> H["Determine authoritative correction"]
    H --> I["Approve and apply in controlled workflow"]
    I --> J["Replay / backfill / notify consumers"]
    J --> K["Re-check quality and business invariants"]
    K --> L{"Verified?"}
    L -->|No| G
    L -->|Yes| M["Close with root cause, evidence and preventive action"]
~~~

### 14.1. Triage tối thiểu phải trả lời

- Asset/field/rule/version và số record ảnh hưởng.
- Cửa sổ thời gian, môi trường và các consumers.
- Có dữ liệu cá nhân/Restricted không; có cần bảo vệ evidence không?
- Sai do input, nguồn, transform, merge, caching hay report semantics?
- Có nên tạm dừng publish, ẩn kết quả hoặc yêu cầu review thủ công?
- Ai được sửa và tiêu chí xác minh “đúng” là gì?
- Có bản copy nào đã phát hành, export hoặc gửi đối tác?
- SLA xử lý/notification và tình trạng hiện tại?

### 14.2. Correction phải có bằng chứng

Không tự sửa ngày sinh hoặc trạng thái thanh toán chỉ vì một user gửi tin nhắn. Tùy field cần quy trình xác minh, chứng từ hoặc source event có thẩm quyền. Một quyền UPDATE hợp lệ về kỹ thuật không đồng nghĩa quyết định sửa đã đúng nghiệp vụ.

### 14.3. Backfill có thể gây rủi ro mới

Reprocessing nhiều tháng dữ liệu cần kiểm soát tenant, purpose, quyền, load, duplicate, idempotency, logs và dữ liệu đã xóa. **Không replay bản ghi không còn được phép sử dụng** chỉ vì sửa lại pipeline.

## 15. Định nghĩa “đúng” khi có dữ liệu mâu thuẫn

### 15.1. Ví dụ trạng thái giao hàng

Source A: IN_DELIVERY lúc 09:15.
Source B: DELIVERED lúc 09:14 nhưng event đến kho lúc 09:30.
Source C: PENDING vì replica chậm.

Hệ thống không thể chọn “giá trị vừa đến cuối cùng” một cách cơ học. Owner cần state machine, event-time, source priority, nghiệp vụ hủy/trả hàng và quy tắc correction.

### 15.2. Quy tắc giải quyết xung đột

1. Xác định field và tình huống nghiệp vụ.
2. Tải source/provenance phù hợp **theo quyền**.
3. Kiểm tra chất lượng và thẩm quyền của từng nguồn.
4. Xét event ordering, version, timestamp semantics và idempotency.
5. Xác định quyết định dùng ngay hay cần manual review.
6. Ghi kết quả ở nguồn chuẩn với lý do và actor đã xác minh.
7. Phát thông báo correction tối thiểu tới consumers.
8. Verify lại các báo cáo, cache, index và nghĩa vụ lifecycle.

### 15.3. Không giữ quá nhiều dữ liệu “để chứng minh”

Chỉ giữ provenance, record reference và evidence cần thiết theo policy. Không mặc định sao toàn bộ hồ sơ khách vào một ticket không được bảo vệ để xử lý tranh chấp.

## 16. Các phép đo completeness, validity và uniqueness

Tổ chức cần quy tắc cụ thể và đúng mẫu số.

### 16.1. Completeness theo trường bắt buộc

~~~text
completeness(required_field, scope) =
    count(scope records meeting required-field presence condition)
    ---------------------------------------------------------------
    count(all eligible scope records)
~~~

Các trường optional không nên bị tính thiếu. Một field bị bỏ vì **purpose minimization** có thể là hành vi đúng, không phải thiếu chất lượng.

### 16.2. Validity

~~~text
validity_ratio =
    count(values passing approved validation rules)
    ------------------------------------------------
    count(values evaluated under those rules)
~~~

Rule có thể gồm enum, range, state transition, format, referential relationship; một format hợp lệ không chứng minh accuracy.

### 16.3. Uniqueness

~~~text
duplicate_rate =
    count(logical duplicate groups or affected records)
    ----------------------------------------------------
    defined population for that measure
~~~

Phải chỉ rõ **đếm nhóm hay đếm bản ghi**, key và trường hợp được phép trùng. Hai lần thanh toán khác nhau có thể có cùng amount/time nhưng không phải duplicate.

### 16.4. Không “làm đẹp” metric bằng cách drop lỗi

Nếu pipeline silently drops invalid records rồi chạy kiểm tra chỉ trên dữ liệu còn lại, completeness/validity có thể thành 100% giả tạo. Theo dõi cả **input count, rejected/quarantined count, published count và reasons**.

## 17. Độ chính xác, độ tin cậy và nguồn đối chiếu

Accuracy là chiều khó đo nhất khi không có ground truth trực tiếp.

### 17.1. Các loại nguồn đối chiếu

| Nguồn | Có ích cho | Giới hạn |
|---|---|---|
| Chứng cứ nghiệp vụ đã xác minh | Đối soát trạng thái/giao dịch | Có thể đến muộn hoặc thiếu |
| Xác minh từ người liên quan | Cập nhật liên hệ/địa chỉ | Cần xác thực người yêu cầu |
| Hệ thống ledger có thẩm quyền | Tiền, refund, settlement | Cần xử lý pending/reversal |
| Đối tác vận chuyển | Event giao hàng | Có độ trễ và chất lượng riêng |
| Tập mẫu kiểm tra thủ công | Đánh giá accuracy ước lượng | Có sampling bias |
| Quy tắc nhất quán nội bộ | Phát hiện mâu thuẫn | Hai hệ thống có thể cùng sai |
| Dữ liệu mô phỏng/synthetic | Kiểm thử rule và corner cases | Không chứng minh accuracy production |

### 17.2. Confidence không phải ground truth

Một model có confidence 0,99 cho một địa chỉ được trích từ ảnh vẫn có thể sai. Không biến điểm ML thành chứng cứ pháp lý/nghiệp vụ; áp review và dữ liệu xác minh theo mức tác động.

### 17.3. Sampling có người chịu trách nhiệm

Owner phải phê duyệt quần thể, tần suất, phương pháp lấy mẫu, kích thước phù hợp và tiêu chí xử lý khi tỷ lệ lỗi vượt ngưỡng. Đo chất lượng chỉ trên record dễ truy cập có thể làm bỏ sót các nhóm khác.

## 18. Ownership đối với duplicate, entity resolution và merge

Duplicate không chỉ là có hai row cùng email. Một người có thể thay email; hai người có thể dùng chung số điện thoại; một mã đơn có thể được dùng lại sai; hai giao dịch trùng thời gian chưa chắc là cùng một giao dịch.

### 18.1. Quy tắc merge phải do nghiệp vụ duyệt

- Thế nào là **cùng một thực thể**?
- Mức độ tự tin nào đủ để merge tự động?
- Field nào ưu tiên từ nguồn nào?
- Khi merge sai, có thể tách lại không?
- Dữ liệu cá nhân/nhạy cảm có bị liên kết rộng hơn trước không?
- Lịch sử consent/purpose/retention của các record có khác nhau không?
- Những consumers nào phải nhận correction/retraction?
- Ai phê duyệt merge số lượng lớn?

### 18.2. Thận trọng với false merge

Ghép nhầm hồ sơ hai người có thể gây lộ thông tin, sai quyết định, sai hóa đơn hoặc xóa nhầm. Một “cleaning job” không được tự merge chỉ vì tên và số cuối điện thoại giống nhau.

### 18.3. Thận trọng với false split

Hai record cùng một người nhưng không được hợp nhất có thể làm sai tổng số khách hoặc khả năng xử lý yêu cầu liên quan dữ liệu. Cần đánh đổi theo domain và kiểm soát linkability.

## 19. Timeliness, event ordering và data freshness ownership

Sự kiện có thể đúng về nội dung nhưng xuất hiện quá muộn để phục vụ nhiệm vụ.

### 19.1. Phân biệt các thời điểm

| Timestamp | Ý nghĩa |
|---|---|
| **Event time** | Khi sự kiện nghiệp vụ xảy ra |
| **Ingestion time** | Khi hệ thống nhận được dữ liệu |
| **Processing time** | Khi processor xử lý |
| **Availability time** | Khi consumer có thể đọc |
| **Correction time** | Khi giá trị được sửa sau xác minh |
| **Business effective time** | Khi quy tắc nghiệp vụ coi thay đổi có hiệu lực |

Một team BI có thể cần dữ liệu đầy đủ lúc 08:00 mỗi ngày, nhưng điều phối đơn cần trạng thái gần real-time. SLO khác nhau phải có owner use case tương ứng.

### 19.2. Sự kiện đến muộn không phải luôn là dữ liệu sai

Đối tác có thể gửi event trễ do mạng. Owner và technical owner cần cơ chế watermark/lateness, backfill và correction có kiểm chứng, không âm thầm bỏ event rồi ghi báo cáo “100% thành công”.

### 19.3. SLA với đối tác

Khi provider là producer, hợp đồng dữ liệu nên nêu field semantics, delivery window, schema changes, escalation và kênh correction. Tuy nhiên, không phải mọi lỗi đối tác đều do đội dữ liệu nội bộ sửa được; nội bộ vẫn cần người chịu trách nhiệm **quản lý tác động tới consumers**.

## 20. Tác động của classification và C/I/A tới chất lượng

Chất lượng và an ninh dữ liệu giao nhau tại nhiều điểm:

- **Confidentiality:** Để đo accuracy có cần xem raw contact không? Có thể dùng mẫu scope nhỏ và reviewer được quyền?
- **Integrity:** Nếu giá trị bị sửa sai thì báo cáo hoặc quyết định nào bị ảnh hưởng?
- **Availability:** Hệ thống quality check lỗi có khiến workflow cần thiết ngừng không?
- **Obligation tags:** Dữ liệu nào cần xác minh điều kiện xử lý, correction/retention riêng?
- **Label inheritance:** Bản sao kiểm thử, quarantine hoặc evidence có còn chứa dữ liệu nhạy cảm không?

### 20.1. Cấp quyền sửa không tự đi theo quyền đọc

Một analyst có thể phát hiện giá trị sai nhưng không được UPDATE dữ liệu giao dịch. Owner cần workflow correction có approval; custodian thực thi theo quyền và audit. Ngược lại, admin DB có quyền ghi kỹ thuật không tự có quyền quyết định giá trị tài chính đúng.

### 20.2. Quarantine có thể làm tăng rủi ro

Quarantine giữ raw invalid records để debug có thể tạo **bản sao Restricted** trong kho ít được giám sát. Cần giới hạn record/field, mã hóa khi phù hợp, quyền, TTL, audit, deletion và tránh ghi toàn payload trong ticket.

### 20.3. Dữ liệu đã mask vẫn có thể đủ hoặc không đủ

Nếu support cần xác minh bốn số cuối điện thoại, masked view là đủ. Nếu người giao vận phải gọi người nhận, cần bản rõ của **đúng vận đơn được phân công**. Sử dụng dữ liệu đúng nhưng ở mức chi tiết không đáp ứng nhiệm vụ có thể là lỗi thiết kế, không phải lý do mở quyền toàn kho.

## 21. Chất lượng dữ liệu và data minimization: xung đột tưởng tượng

Một câu nói phổ biến là: “Muốn dữ liệu chính xác, cần thu càng nhiều trường càng tốt”. Điều này không luôn đúng.

### 21.1. Thu ít nhưng đúng purpose

Để tính tỷ lệ giao đúng hạn, thường cần mốc hẹn, mốc hoàn thành và trạng thái hợp lệ; không cần toàn bộ hồ sơ khách, số điện thoại và ghi chú tự do. Dữ liệu thừa có thể làm tăng sai lệch do join, lỗi nhập và nguy cơ liên kết.

### 21.2. Không cắt mất chứng cứ hợp lệ

Một quy trình xác nhận giao dịch hoặc đối soát có thể cần evidence để kiểm tra sự đúng đắn. Giải pháp không phải xóa mù quáng tất cả chứng từ, mà là **lưu đúng dữ liệu cần trong vùng quyền chặt, đúng thời hạn**, trong khi analytics/portal chỉ thấy projection tối thiểu.

### 21.3. “Không có giá trị” đôi khi là thông tin đúng

Nếu một thông tin là optional theo purpose, null không tự là lỗi. Owner nên phân biệt:

- Không áp dụng (not applicable).
- Chưa được cung cấp (not provided).
- Chưa biết (unknown).
- Bị giới hạn hiển thị (withheld/masked).
- Thiếu dữ liệu bắt buộc (missing required).
- Không còn được giữ theo policy (deleted/expired).

Gộp mọi trường hợp thành chuỗi rỗng hoặc điền một giá trị giả để đạt completeness 100% có thể làm sai dữ liệu và privacy.

## 22. Accuracy, correction và quyền của người liên quan

Trong các hoạt động xử lý có liên quan dữ liệu cá nhân, review chất lượng cần tính tới khả năng **người liên quan phản hồi thông tin sai và có yêu cầu được xử lý theo điều kiện áp dụng**.

### 22.1. Correction request khác sửa tự phát

Một request nói “địa chỉ của tôi sai” cần:

1. Xác minh người yêu cầu phù hợp.
2. Xác định hồ sơ và field được yêu cầu sửa.
3. Kiểm tra source of truth, bằng chứng và tình trạng đơn.
4. Xác định việc sửa có áp cho đơn đang giao hay hồ sơ dùng tương lai.
5. Người có thẩm quyền chấp nhận hoặc giải thích quyết định theo quy trình.
6. Cập nhật source, audit tối thiểu và notify các consumers cần thiết.
7. Xem những bản copy đã xuất có thể sửa/thu hồi hay không.
8. Theo dõi ảnh hưởng tới retention/deletion và backup restore.

### 22.2. Lịch sử đúng đắn có thể cần giữ riêng

Một địa chỉ cũ đã được dùng trong vận đơn hoàn tất có thể là chứng từ về hoạt động trước đây, trong khi địa chỉ hiện tại đã đổi. Không nhất thiết overwrite mọi lịch sử thành giá trị mới. Owner cần định nghĩa **current vs historical truth**, quyền, thời hạn giữ và hiển thị cho từng mục đích.

### 22.3. Không dùng quyền correction để lộ hồ sơ

Một API sửa thông tin không được trả dữ liệu của bất kỳ người nào chỉ vì người dùng nhập email. Cần authorization theo identity/record và tách quyền READ/UPDATE/EXPORT.

## 23. Data quality ownership và retention/deletion

Dữ liệu sai không mặc nhiên phải bị xóa ngay; dữ liệu đúng không mặc nhiên được giữ mãi. **Chất lượng và vòng đời là hai quyết định khác nhau**.

| Tình huống | Câu hỏi thuộc quality ownership | Câu hỏi thuộc lifecycle governance |
|---|---|---|
| Số điện thoại khách lỗi thời | Số nào đang được xác minh cho tác vụ? | Có còn mục đích giữ lịch sử không? |
| Hóa đơn bị nhập sai | Có chứng cứ điều chỉnh và đối soát? | Phải giữ chứng từ gốc/điều chỉnh bao lâu? |
| Log chứa dữ liệu cá nhân | Có cần log payload để điều tra không? | TTL và bản sao downstream thế nào? |
| Khách được xử lý yêu cầu xóa | Có còn reference cần dùng hợp lệ? | Có ngoại lệ/hold nào, xóa tới đâu? |
| Backup cũ chứa record đã xóa | Làm thế nào tránh khôi phục dữ liệu lỗi thời? | Rotation, restore revalidation, trạng thái xóa |
| Dataset test đã mask | Có còn đúng tính chất cần kiểm thử? | Bảng mapping, snapshot, CI artifacts được xóa khi nào? |

### 23.1. Sửa và xóa không nên bị gộp

Một thao tác cập nhật có thể tạo phiên bản mới, giữ lịch sử hợp lệ. Một thao tác xóa có thể yêu cầu loại dữ liệu khỏi nguồn và downstream trong phạm vi áp dụng. **Không thay deletion bằng set field = "******"** rồi cho rằng dữ liệu gốc đã mất.

### 23.2. Sử dụng dữ liệu đã hết hạn làm ground truth là sai

Nếu contact record không còn mục đích giữ hoặc bị thay đổi/xóa hợp lệ, một job kiểm tra chất lượng không được tự mở lại dữ liệu cũ để “phục hồi giá trị đúng”. Owner cần phối hợp với privacy/retention decision; **quality improvement không phải giấy phép vượt deletion state**.

### 23.3. Quality status có thể được giữ tối thiểu

Có thể cần metadata như “đã nhận một correction request, xử lý xong lúc X” nhưng không cần giữ lại raw value đã xóa. Bằng chứng chất lượng cũng là dữ liệu có vòng đời, quyền và sensitivity.

## 24. Lineage và trách nhiệm đối với downstream corrections

Một giá trị có thể đi từ Order API qua event bus, ETL, data warehouse, BI, search index và file export. Khi phát hiện sai ở nguồn, **không đủ sửa một row rồi đóng ticket**.

~~~mermaid
flowchart LR
    A["Order source / owner"] --> B["Event stream"]
    A --> C["Support API cache"]
    B --> D["Warehouse / BI"]
    B --> E["Search index"]
    D --> F["Periodic reports"]
    D --> G["Approved exports"]
    A --> H["Backup / archive"]
    I["Correction decision"] --> A
    I --> J["Lineage-based impact and reconciliation"]
    J --> C
    J --> D
    J --> E
    J --> F
    J --> G
    J --> K["Verify retention / deletion state"]
~~~

### 24.1. Correction contract

Một correction event có thể gồm:

~~~json
{
  "event_type": "ORDER_STATUS_CORRECTED",
  "event_ref": "EVT-QUALITY-2048",
  "order_ref": "ORD-2048",
  "field": "delivery_status",
  "new_status": "DELIVERED",
  "business_effective_at": "2026-11-30T08:00:00Z",
  "correction_reason_code": "VERIFIED_CARRIER_EVENT",
  "source_version": 14,
  "policy_version": "quality-contract-v2"
}
~~~

Đây là payload giả lập; ngay cả order_ref vẫn có thể liên kết tới cá nhân, nên cần quyền, scope và retention. Không publish raw phone, address, full evidence hoặc “old/new” nhạy cảm chỉ để đồng bộ status.

### 24.2. Derived assets có owner riêng

Source owner quyết định giá trị nghiệp vụ đúng; output owner quyết định **cách recompute báo cáo**, mốc chốt lại, nơi nhận phải cập nhật và liệu báo cáo cũ có cần thông báo đã thay đổi. Với trường hợp đã công bố, cần xem khả năng sửa hoặc đính chính thay vì ghi đè âm thầm.

### 24.3. Replay và idempotency

Một correction event có thể đến nhiều lần; consumer phải chống cộng đôi hoặc áp stale version. Nếu có record đã bị xóa hoặc không còn được phép xử lý, replay phải kiểm tra **deletion/retention state hiện hành**.

### 24.4. Không hứa điều khiển tuyệt đối mọi bản sao

File đã tải và gửi ngoài có thể khó thu hồi. Quality owner cần ghi rõ những nơi có thể sửa tự động, những nơi cần thông báo người nhận và những giới hạn chưa được kiểm chứng.

## 25. Data quality incident: ai trực, ai quyết định và khi nào chặn dùng?

Một lỗi dữ liệu có thể trở thành incident nếu ảnh hưởng một quyết định quan trọng, quy mô lớn, dữ liệu nhạy cảm hoặc đã phát hành sai.

### 25.1. Quy trình tham khảo

1. **Detect:** quality monitor, consumer report, reconciliation hoặc incident tương quan.
2. **Record:** asset ID, rule, scope, timestamp, affected population và dấu hiệu tác động.
3. **Assign coordinator:** một người theo dõi issue tới khi giải quyết, tránh vô chủ.
4. **Contain:** cân nhắc tạm dừng publish/export, gắn trạng thái not-fit-for-use hoặc giới hạn workflow.
5. **Investigate:** producer, transformations, source of truth, version, error paths và lineage.
6. **Business decision:** owner xác nhận tiêu chí đúng và hướng correction hoặc chấp nhận ngoại lệ có điều kiện.
7. **Implement:** technical owner áp patch, backfill/replay trong phạm vi được duyệt.
8. **Verify:** re-run checks, reconcile downstream và kiểm tra không sinh dữ liệu thừa trong log/backup.
9. **Communicate:** thông báo consumers và người nhận cần thiết theo mức tác động.
10. **Prevent recurrence:** sửa quy trình thu, validation, contract, CI tests và SLO.

### 25.2. Severity dựa trên tác động, không chỉ số bản ghi

| Loại ảnh hưởng | Ví dụ | Phản ứng |
|---|---|---|
| Tác động Integrity cao | Sai tổng tiền, nhầm người nhận | Xem xét chặn tác vụ rủi ro, escalation ngay |
| Sai lệch số lượng lớn | Nhiều đơn bị double count | Block report/publication và reconcile |
| Lỗi freshness của dashboard ngày | Dữ liệu trễ nhưng không điều khiển thời gian thực | Cảnh báo, nhãn dữ liệu stale, khắc phục theo SLO |
| Metadata mô tả sai | Đơn vị đo chưa rõ | Sửa glossary và consumers theo mức độ |
| Privacy impact | Merge nhầm hai hồ sơ khách | Kết hợp privacy/security incident assessment |
| Đối tác gửi dữ liệu lỗi | Event không đạt contract | Quarantine, liên hệ producer và biện pháp giảm tác động |

### 25.3. Quality incident có thể là security/privacy incident

Nếu hồ sơ bị gộp nhầm và người dùng thấy dữ liệu của người khác, đó không chỉ là uniqueness issue. Cần kích hoạt quy trình bảo mật/quyền riêng tư phù hợp; **data quality owner không tự quyết định miễn thông báo hoặc loại trừ nghĩa vụ**.

### 25.4. Trạng thái “quarantine” phải hiển thị cho consumer

Nếu dữ liệu đang điều tra, dashboard không nên vẫn ghi “100% accurate” hoặc dùng kết quả như bình thường. Có thể công bố quality state cùng timestamp, phạm vi và hướng dẫn hạn chế sử dụng, nhưng không tiết lộ chi tiết nhạy cảm trong trạng thái công khai.

## 26. Quyền quyết định ngoại lệ và “fit-for-use”

Có trường hợp dữ liệu chưa đạt toàn bộ quality SLO nhưng vẫn đủ cho một mục đích hạn chế. Quyết định cần minh bạch:

~~~text
Exception decision:
  Asset: delivery_daily_summary
  Affected scope: approved reporting date
  Failed rule: freshness_slo
  Impact: latest status may be delayed by up to 60 minutes
  Permitted use: internal preliminary operational trend
  Prohibited use: final settlement and external publication
  Approver: accountable business/report owner
  Expiry: next successful reconciliation or fixed review date
  Notification: approved internal consumers
  Evidence: quality incident reference
~~~

### 26.1. Không cho một người “chấp nhận” nghĩa vụ bắt buộc

Nếu quality failure làm dữ liệu không đủ để đáp ứng yêu cầu pháp lý/hợp đồng hoặc gây rủi ro không được phép chấp nhận, owner phải chọn phương án thay đổi, tạm dừng hoặc escalation có thẩm quyền. “Accepted risk” chỉ có nghĩa trong **phạm vi owner được trao quyền**.

### 26.2. Decision rõ theo mục đích

Một báo cáo stale có thể đủ để xem xu hướng, không đủ để thực hiện thanh toán cuối kỳ. Cần ghi allowed/disallowed uses thay vì công bố trạng thái quality “GREEN” chung chung.

### 26.3. Ngoại lệ hết hạn phải được xử lý

Một ticket được phê duyệt tạm không tự trở thành quy tắc vĩnh viễn. Cần expiration, owner, cảnh báo quá hạn và kiểm tra tiêu chí hoàn tất.

## 27. Metadata catalog cho ownership và quality

Một data catalog có thể lưu metadata vừa cho business vừa cho engineering:

~~~yaml
asset_id: orders.delivery_contact
asset_version: "v3"
data_domain: order_delivery
description: Contact and status data for authorized delivery workflows

ownership:
  accountable_owner_role: order_data_owner
  steward_role: order_data_steward
  producer_team: order_api
  technical_custodian_team: order_platform
  consumer_groups:
    - support_portal
    - assigned_delivery_operations
    - approved_operations_reporting
  escalation_route: order_quality_review_queue
  owner_review_due: according_to_governance_policy

business_semantics:
  canonical_status_source: approved_delivery_event_state
  business_time_zone: specified_by_contract
  glossary_version: "delivery-glossary-v2"

classification:
  source_label: CONFIDENTIAL
  field_tags:
    recipient_phone:
      - contact_personal_data_candidate
    shipping_address:
      - location_personal_data_candidate
  cia_review_ref: approved_impact_assessment_ref
  obligation_review_ref: approved_scope_specific_review

quality:
  rules:
    - id: DELIVERY-STATUS-TRANSITION-001
      owner_role: order_data_owner
      technical_owner: delivery_api
      severity: high
    - id: CONTACT-FORMAT-002
      owner_role: order_data_owner
      technical_owner: order_api
      severity: moderate
  consumer_slo_policy_ref: approved_delivery_quality_slos
  metrics_dashboard_ref: controlled_quality_metrics
  exception_policy_ref: approved_quality_exception_flow

lineage:
  known_outputs:
    - support_order_masked_view
    - delivery_workflow_scoped_view
    - delivery_daily_summary
    - search_order_index

lifecycle:
  purpose_policy_ref: approved_order_processing_purposes
  retention_policy_ref: approved_order_retention
  deletion_workflow_ref: approved_order_deletion
  backup_restore_revalidation: required

change_triggers:
  - source_schema_change
  - business_definition_change
  - new_consumer_or_purpose
  - label_or_obligation_change
  - new_carrier_integration
  - retained_copy_or_restore_change
~~~

Không đưa mật khẩu, số điện thoại thực hoặc hồ sơ khách vào catalog. Field tags là tín hiệu cần đánh giá; không suy tự động mọi nghĩa vụ chỉ từ tên field.

### 27.1. Owner có thể là vai trò nhưng cần người trực thực

Catalog có thể trỏ tới role thay vì cá nhân để tránh phụ thuộc người nghỉ việc. Tuy nhiên phải có **cơ chế resolve sang người đang chịu trách nhiệm**, kế nhiệm, lịch trực và escalation.

### 27.2. Quality state phải gắn thời gian và version

Một trạng thái PASSED hôm qua không chứng minh dataset sau thay đổi schema hoặc backfill hôm nay vẫn đạt. Ghi measured_at, quality rule version, asset version, evaluation scope và kết quả.

## 28. SQL: kiểm tra chất lượng mà không sao chép payload không cần

Ví dụ SQL sau dùng dữ liệu giả định ở bảng đơn. Query thật phải phù hợp engine và schema cụ thể, kiểm tra quyền, cost và phạm vi tenant trước production.

### 28.1. Completeness theo field bắt buộc

~~~sql
SELECT
    COUNT(*) AS eligible_orders,
    SUM(
        CASE WHEN status IS NOT NULL THEN 1 ELSE 0 END
    ) AS present_status,
    SUM(
        CASE WHEN status IS NULL THEN 1 ELSE 0 END
    ) AS missing_status
FROM approved_orders_quality_view
WHERE merchant_id = :verified_merchant_id
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

View/query cần giới hạn đúng scope. Không đưa toàn bộ địa chỉ hoặc số điện thoại ra log chỉ để đếm null.

### 28.2. Phát hiện status ngoài danh mục

~~~sql
SELECT
    status,
    COUNT(*) AS affected_rows
FROM approved_orders_quality_view
WHERE merchant_id = :verified_merchant_id
  AND created_at >= :from_time
  AND created_at < :to_time
  AND (
      status IS NULL
      OR status NOT IN (
          'CREATED',
          'READY_FOR_DELIVERY',
          'IN_DELIVERY',
          'DELIVERED',
          'CANCELLED'
      )
  )
GROUP BY status;
~~~

Giá trị null và danh mục có thể khác tùy version; đối chiếu từ authoritative enum, không hard-code và quên update. Nếu status chứa free text nhạy cảm, query nên **chỉ trả error category** chứ không group raw values.

### 28.3. Duplicate theo key có ngữ nghĩa

~~~sql
SELECT
    tenant_id,
    external_order_ref,
    COUNT(*) AS row_count
FROM approved_orders_quality_view
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY
    tenant_id,
    external_order_ref
HAVING COUNT(*) > 1;
~~~

Ở đây giả định external_order_ref phải duy nhất trong tenant và cửa sổ phù hợp. Nếu key được reuse hợp lệ, truy vấn có thể cho false positive; owner phải định nghĩa **logical identity**.

### 28.4. Kiểm tra join nhân đôi dữ liệu

Một báo cáo tổng tiền có thể nhân đôi order_total khi JOIN orders với order_items. Cần xem grain:

~~~sql
-- Minh họa cách tránh cộng số tiền cấp order nhiều lần.
WITH eligible_orders AS (
    SELECT order_id, order_total
    FROM approved_orders_quality_view
    WHERE merchant_id = :verified_merchant_id
      AND created_at >= :from_time
      AND created_at < :to_time
)
SELECT
    COUNT(*) AS order_count,
    SUM(order_total) AS total_value
FROM eligible_orders;
~~~

Nếu nghiệp vụ yêu cầu đối soát item-level thì phải tính ở grain phù hợp; không dùng DISTINCT như cách chữa mọi duplicate vì có thể xóa giao dịch hợp lệ.

### 28.5. Lưu quality result, không lưu mọi row bị lỗi

Một SLI job nên phát:

~~~json
{
  "asset_ref": "orders.delivery_contact",
  "rule_ref": "DELIVERY-STATUS-VALIDITY-001",
  "window_ref": "2026-11-30",
  "eligible_count": 100000,
  "failed_count": 14,
  "evaluation_version": "v2",
  "quality_state": "REVIEW_REQUIRED"
}
~~~

Chỉ số ví dụ là hư cấu, không phải dữ liệu thực. Khi cần xem record cụ thể để sửa, cung cấp **workflow điều tra riêng** với quyền và evidence scope tối thiểu.

## 29. Java/Spring Boot: quality validation ở ranh giới nghiệp vụ

Một nguyên tắc tốt là **validate những gì có thể xác minh ngay khi thu nhận**, nhưng không giả định mọi quy tắc accuracy có thể quyết định bằng regex.

Ví dụ:

~~~java
import java.time.Instant;
import java.util.Set;

public final class DeliveryStatusQualityRule {
    private static final Set<String> KNOWN_STATUSES = Set.of(
        "CREATED",
        "READY_FOR_DELIVERY",
        "IN_DELIVERY",
        "DELIVERED",
        "CANCELLED"
    );

    public enum FailureCode {
        NONE,
        UNKNOWN_STATUS,
        MISSING_EVENT_TIME,
        INVALID_TRANSITION
    }

    public record EventInput(
        String orderRef,
        String previousStatus,
        String nextStatus,
        Instant businessEventTime
    ) {}

    public record ValidationResult(
        boolean valid,
        FailureCode failureCode
    ) {}

    public ValidationResult validate(EventInput event) {
        if (!KNOWN_STATUSES.contains(event.nextStatus())) {
            return new ValidationResult(
                false,
                FailureCode.UNKNOWN_STATUS
            );
        }

        if (event.businessEventTime() == null) {
            return new ValidationResult(
                false,
                FailureCode.MISSING_EVENT_TIME
            );
        }

        // Transitions must come from an approved versioned
        // business state machine in the real implementation.
        if (!isAllowedTransition(
                event.previousStatus(),
                event.nextStatus())) {
            return new ValidationResult(
                false,
                FailureCode.INVALID_TRANSITION
            );
        }

        return new ValidationResult(true, FailureCode.NONE);
    }

    private boolean isAllowedTransition(
            String from,
            String to) {
        if ("CREATED".equals(from)) {
            return "READY_FOR_DELIVERY".equals(to)
                || "CANCELLED".equals(to);
        }
        // Demo intentionally rejects transitions not modeled here.
        // Real rules need a complete domain-approved matrix.
        return false;
    }
}
~~~

### 29.1. Quy tắc code minh họa chưa phải business truth

State machine thực tế có thể có hoàn hàng, thất bại giao, chuyển đối tác, đặt lại đơn, migration. Owner phải phê duyệt đầy đủ transitions và version; **không lấy ví dụ học tập để chặn các nghiệp vụ hợp lệ**.

### 29.2. Vì sao ValidationResult trả enum?

Lỗi như UNKNOWN_STATUS hoặc INVALID_TRANSITION giúp diagnostic mà không cần log raw order, phone hoặc address. Nếu cần điều tra bản ghi, sử dụng event reference có quyền phù hợp.

### 29.3. Không tự sửa dữ liệu bằng setter

Một service có thể phát hiện phone sai format nhưng không có nghĩa được tự đổi số. Format normalization (ví dụ trim/chuẩn mã quốc gia) phải theo rule/version; thay đổi thông tin liên lạc cần nguồn xác minh và quyền cập nhật.

### 29.4. Tách validate input và verify business truth

Input validator có thể đảm bảo enum/type/range. Business reconciliation xác minh event có thật, trạng thái hợp lệ theo chứng cứ và kết quả downstream nhất quán. Hai tầng thuộc về cùng quality ownership nhưng không thay nhau.

## 30. Pseudocode orchestration: phát hiện, giao trách nhiệm và đóng issue

~~~text
function evaluateQuality(assetRef, ruleRef, window):
    asset = catalog.loadCurrentAsset(assetRef)
    rule = qualityRegistry.loadApprovedRule(ruleRef)

    if asset.ownerUnknown() or rule.ownerUnknown():
        return ESCALATE_GOVERNANCE_GAP

    authorizedScope = policy.resolveQualityEvaluationScope(
        asset, rule, window
    )

    result = qualityEngine.evaluateAggregatedMetrics(
        asset=asset,
        rule=rule,
        scope=authorizedScope,
        emitRawRows=false
    )

    recordMetricsOnly(
        assetRef, ruleRef, window, result,
        asset.version, rule.version
    )

    if result.meetsApprovedSlo():
        return QUALITY_PASSED

    issue = issueTracker.createOrUpdate({
        assetRef: assetRef,
        ruleRef: ruleRef,
        measurement: result.safeMetrics,
        ownerRole: asset.accountableOwner,
        stewardRole: asset.steward,
        technicalOwner: rule.technicalOwner,
        impactedConsumers: lineage.findAuthorizedConsumers(assetRef),
        state: TRIAGE_REQUIRED
    })

    if rule.requiresPublicationHold(result):
        publisher.holdApprovedOutputScope(assetRef, window)

    notifyAuthorizedOwners(issue.reference)
    return QUALITY_REVIEW_REQUIRED


function closeQualityIssue(issueRef, correctionRef):
    issue = issueTracker.load(issueRef)
    correction = correctionStore.loadApproved(correctionRef)

    assert correction.authorizedFor(issue.assetRef)
    assert correction.businessEvidenceVerified()
    assert correction.respectsDeletionAndRetentionState()

    applyCorrectionAtAuthoritativeSource(correction)
    downstream = lineage.reconcileAffectedOutputs(issue.scope)

    assert downstream.allRequiredRechecksPassed()
    assert noUnauthorizedRawDataCopiesCreated()

    issueTracker.closeWithEvidenceReferences(
        issueRef, correctionRef, downstream.safeSummary
    )
    return VERIFIED_CLOSED
~~~

Pseudocode là mô hình nghiệp vụ; triển khai thật cần transaction/consistency, idempotency, partial failure, async acknowledgments, retries, quyền, an toàn log, version conflicts và quy trình xử lý downstream không thể tự động sửa.

## 31. Quality monitoring và quyền truy cập observability

Chất lượng cần được giám sát liên tục, nhưng giám sát không nên trở thành một kênh sao chép dữ liệu nhạy cảm.

### 31.1. Quality telemetry nên ghi gì?

- Asset/rule reference, version và cửa sổ đo.
- Eligible count, failed count, rejected/quarantined count.
- Distribution summary đã đánh giá nguy cơ suy ngược.
- Freshness lag/p95/p99 theo use case phù hợp.
- Số lần rule fail, incident open/closed, exception expiry.
- Source/pipeline status, watermark, replay/reconciliation state.
- Escalation route, owner, consumer impact category.

Không mặc định ghi raw phone, address, customer notes, payment tokens hay toàn bộ failed records vào logs/traces/Slack ticket.

### 31.2. SLO dashboard không nên công bố raw evidence

Một lỗi 5 bản ghi Restricted không có nghĩa gửi nguyên 5 record vào email chung. Có thể hiển thị failure count và reference; reviewer có quyền sẽ mở case workspace để xem phần evidence cần thiết.

### 31.3. Alert fatigue và ownership

Nếu mọi alert được gửi tới group rộng nhưng không có runbook/owner, vấn đề vẫn vô chủ. Một cảnh báo cần **actionable severity, người trực, escalation, suppression rules đúng mức và liên kết tới rule**.

### 31.4. Metric cardinality

Không dùng customer ID, email hoặc order ID làm label của time-series metric nếu không cần; nó tạo bản sao dễ tìm kiếm, tăng cardinality và rủi ro liên kết. Dùng aggregate và opaque reference được quản trị.

## 32. Data quality và những điểm chia sẻ nội bộ/đối tác

Một sản phẩm dữ liệu được nhiều consumer dùng cần quality contract **theo từng mục đích**, không chỉ một nhãn “Certified”.

### 32.1. Cùng source nhưng SLO khác

Bản báo cáo dự báo tuần có thể chấp nhận cập nhật chậm; hệ thống ngăn gian lận giao dịch cần thông tin gần thời gian thực và mức accuracy cao cho những trường quan trọng. Owner nên xác định **SLI/SLO theo consumer class**; không bắt mọi consumer cùng một yêu cầu hoặc giảm tiêu chí chung để có dashboard đẹp.

### 32.2. Chia sẻ status chất lượng không cần chia sẻ raw data

Một producer có thể publish contract version, quality state, freshness timestamp, affected aggregate count và remediation ETA theo quy trình, không gửi toàn customer profiles chỉ để consumer biết dữ liệu stale.

### 32.3. Partner provenance

Đối tác có thể gửi dữ liệu qua API/file; cần nhận diện producer, cơ chế xác minh, contract, schema, độ tin cậy, retry, deduplication, các nghĩa vụ bảo vệ và cách báo lỗi. “Đã nhận file thành công” không đồng nghĩa **dữ liệu đúng về nghiệp vụ**.

### 32.4. Quyền chỉnh sửa khác quyền xem

Đối tác được phép cung cấp sự kiện giao hàng không tự được UPDATE nguồn dữ liệu đơn hàng tùy ý. Event phải qua validation, source priority và idempotency; corrections cần review khi mức tác động cao.

## 33. Test và dữ liệu test dưới góc nhìn quality owner

Kiểm thử chất lượng cần có bộ dữ liệu **đại diện cho quy tắc**, không nhất thiết có dữ liệu cá nhân production.

### 33.1. Test cases quan trọng

| Case | Kỳ vọng |
|---|---|
| Status thuộc enum hợp lệ | Pass validation |
| Status lạ | Reject/quarantine theo contract |
| Null ở field optional | Không tính là completeness fail |
| Null ở field bắt buộc cho mục đích | Quality failure được ghi |
| Hai events cùng event ID | Idempotent, không nhân đôi |
| Hai đơn cùng amount/time | Không tự xem là duplicate |
| Event đến muộn nhưng hợp lệ | Xử lý theo lateness/reconciliation |
| Event ngoài thứ tự | Không tự ghi last-write-wins trái rule |
| Source A và B mâu thuẫn | Escalate/source priority đúng |
| Chuyển timezone không thống nhất | Test ranh giới ngày báo cáo |
| JOIN làm tăng số dòng | Detect grain mismatch |
| Sửa dữ liệu nguồn | Downstream được reprocess/notify |
| Replay correction nhiều lần | Không tạo kết quả cộng đôi |
| Bản ghi đã bị xóa hợp lệ | Không bị hồi sinh qua replay |
| Label nguồn nâng mức | Quarantine/evidence/share được rà soát |
| Field mới thêm vào schema | Contract/test yêu cầu review |
| Consumer muốn dùng trường khác purpose | Không tự chia sẻ thêm |
| Test pipeline lỗi và log exception | Không dump raw dữ liệu thật |
| Quality service unavailable | Không mặc định mọi dữ liệu PASS |
| Role không có quyền sửa | Không UPDATE được dữ liệu |
| Repair tool cố sửa cross-tenant | Bị deny theo record scope |
| Data mart chỉ giữ aggregate | Không phát hành raw contact trái scope |
| Backup restore cũ | Tái áp deletion/retention và quality version |
| SLO đạt nhưng số giao dịch quan trọng sai | Severity theo impact vẫn kích hoạt xử lý |
| Bản raw gửi đối tác có lỗi | Lập kế hoạch correction/notification theo scope |

### 33.2. Sử dụng synthetic data

Tạo các mã đơn giả lập, timestamps ranh giới, JSON malformed, null, duplicate, ngoại lệ Unicode/locale, tenant khác nhau và dữ liệu free text mẫu. Không sao chép production customer dataset chỉ để test rule, đặc biệt vào CI artifacts.

### 33.3. Test oracle được phê duyệt

Một rule “delivered_at không trước created_at” có thể có ngoại lệ vì migration/timezone. Test oracle phải phản ánh **business semantics được duyệt**, không phải giả định tự đặt bởi lập trình viên.

### 33.4. Negative và positive tests

- Negative: record sai không được âm thầm dùng ở quyết định rủi ro.
- Positive: dữ liệu hợp lệ được xử lý đúng, không bị chặn vì validator quá chặt.
- Recovery: correction được áp và consumers thấy kết quả đúng.
- Privacy: dữ liệu nhạy cảm không rò qua issue/ticket/log.

## 34. Data quality ownership cho AI/ML và phân tích

Mô hình dự đoán và RAG tạo ra các tầng dữ liệu mới: features, embeddings, training snapshots, retrieved context, annotations và model outputs.

### 34.1. Ai sở hữu chất lượng dữ liệu cho model?

- **Source owner:** ý nghĩa, nguồn và chất lượng thuộc tính nguồn.
- **Feature/data product owner:** transform, version, completeness, freshness và quality gates.
- **ML product owner:** mức chất lượng cần cho nhiệm vụ, tác động sai quyết định, data representativeness.
- **Security/Privacy:** quyền, purpose, data sharing, log/provider/retention.
- **Human reviewer (nếu có):** kiểm tra output nhạy cảm theo quy trình.

### 34.2. Sai lệch do mapping và label leakage

Một feature có thể bị sai vì join nhầm người, dùng thông tin tương lai trong training, dữ liệu thiếu đại diện, timestamp không đúng hoặc nguồn bị stale. Không gán toàn bộ lỗi cho “model quality”; điều tra lineage và data contracts.

### 34.3. RAG có document-level quality

Dữ liệu retrieval có thể đúng về mặt index nhưng tài liệu đã hết hiệu lực hoặc có phiên bản mâu thuẫn. Cần metadata version, validity/expiration, owner tài liệu, ACL và khả năng xóa/reindex. **Không cho chatbot tự xác định sự thật từ tài liệu không có nguồn/owner được xác minh** trong các tác vụ rủi ro.

### 34.4. Dữ liệu huấn luyện không được giữ vô hạn “để nâng chất lượng”

Mục đích cải thiện model không tự cho phép lưu prompt, hội thoại, embeddings và bản sao mãi mãi. Cần xác định điều kiện xử lý, bên nhận, retention và deletion, kể cả khi dùng third-party provider.

### 34.5. Số đo model khác số đo data quality

Model accuracy tốt trên benchmark không chứng minh training data hoàn chỉnh, hợp lệ hay được phép sử dụng. Data quality SLI và model evaluation phải có **ownership độc lập nhưng liên kết**.

## 35. Những chỉ số đo hiệu quả của mô hình ownership

Đo chất lượng dữ liệu chưa đủ; cần đo liệu trách nhiệm được thực hiện hay không.

| Chỉ số | Diễn giải |
|---|---|
| % critical assets có accountable owner | Bao phủ quyết định |
| % critical fields có glossary và source of truth | Giảm tranh chấp ngữ nghĩa |
| % quality rules có steward và technical owner | Tránh rule vô chủ |
| % consumer SLO có owner và measurement window | Kiểm soát fit-for-purpose |
| Số quality incidents quá hạn | Tồn đọng khắc phục |
| MTTA/MTTR theo severity | Năng lực phát hiện và xử lý |
| % corrections có approval và evidence | Tính truy vết quyết định |
| % incidents có root cause preventive action | Đánh giá giảm tái diễn |
| % downstream assets có lineage | Khả năng reconcile |
| Số lần drift source–report bị bỏ sót | Chất lượng hợp đồng/monitor |
| Số rule fail bị silently dropped | Rủi ro đo lường “đẹp giả” |
| % schema changes được review | Kiểm soát thay đổi |
| % consumer notifications đúng scope | Trách nhiệm chia sẻ kết quả |
| % quarantine datasets có TTL và quyền | Chất lượng lifecycle và privacy |
| Số lần quality evidence chứa raw PII không cần | Rủi ro từ công cụ giám sát |
| % backup restores tái áp deletion và rule versions | Tránh hồi sinh dữ liệu sai/quá hạn |

### 35.1. Không tối ưu riêng tỷ lệ PASS

Một đội có thể nâng KPI bằng cách đổi rule lỏng hơn, loại record lỗi khỏi mẫu hoặc chỉ đo một nguồn sạch. Owner cần review **mẫu số, phạm vi, ngoại lệ, false negative và tính đại diện**.

### 35.2. Ownership có thể bị “đánh dấu cho xong”

100% dataset có tên owner trong catalog chưa chứng minh họ đã phê duyệt rule, trả lời incident hay xác minh correction. Kết hợp coverage với **decision records, thời gian phản hồi và bằng chứng xử lý thực tế**.

## 36. Quy trình thay đổi rules và data contracts

Một thay đổi có thể làm tiêu chí chất lượng khác trước dù data values không đổi.

Các trigger review:

- Thêm field, đổi type/nullable, enum hoặc đơn vị đo.
- Đổi định nghĩa status, payment, delivered_at hoặc customer identity.
- Thêm source/provider/đối tác.
- Đổi timezone, event time, watermark, late-event policy.
- Đổi aggregation grain, join key hoặc filters.
- Thêm consumer, use case hoặc mục đích chia sẻ mới.
- Chuyển từ batch sang real-time hoặc thay cửa sổ freshness.
- Thay classification/C/I/A/obligation tags.
- Đổi retention, deletion, legal hold hoặc backup restore.
- Thay SDK/APM, data test, AI index/feature store.
- Phát hiện sự cố và root cause cho thấy rule thiếu trường hợp.

### 36.1. Change governance

1. Người đề nghị mô tả hiện trạng, lý do, phạm vi và impacted consumers.
2. Steward xác định business definitions/rules bị ảnh hưởng.
3. Data owner quyết định semantics, severity và SLO theo thẩm quyền.
4. Technical owner đánh giá migration, compatibility và plan.
5. Security/Privacy review nếu mở dữ liệu, quyền hoặc nghĩa vụ.
6. Test trên synthetic và dữ liệu đã được cấp phép.
7. Version contract, rollout và thông báo consumers.
8. Quan sát metrics, rollback nếu sai, cập nhật catalog/lineage.

### 36.2. Backward compatibility không chỉ là schema

Consumer có thể chấp nhận cột mới về mặt parser nhưng vẫn hiểu sai giá trị (ví dụ status DELIVERED được định nghĩa lại). Chuyển đổi ngữ nghĩa cần version, thông báo và test nghiệp vụ.

## 37. Case study xuyên suốt: sai lệch tỷ lệ giao đúng hạn

Giả sử hệ thống vận chuyển có Order API, Carrier Integration, Delivery Warehouse và BI Dashboard. Nhóm vận hành phát hiện KPI “giao đúng hạn” giảm mạnh một ngày nhưng khách hàng không phản ánh tương ứng.

### 37.1. Bối cảnh

- Order API giữ promised_at và delivery_status.
- Carrier Integration nhận DELIVERED events từ các đối tác.
- ETL tạo delivered_at trong warehouse.
- BI tính on_time_rate theo ngày.
- Một đối tác mới gửi timestamps theo giờ địa phương nhưng integration mặc định UTC.

### 37.2. Những câu hỏi ownership

| Câu hỏi | Người chịu trách nhiệm đề xuất |
|---|---|
| Thế nào là ngày giao và đúng hạn? | Delivery business owner |
| Carrier payload đang dùng timezone nào? | Integration producer owner |
| Mapping sự kiện theo schema version ra sao? | Integration engineering + steward |
| Số liệu BI nào bị ảnh hưởng? | Reporting product owner |
| Có cần dừng KPI phát hành không? | Report owner và business owner |
| Có cần thông báo consumer không? | Incident coordinator |
| Ai sửa adapter và backfill? | Technical owner/custodian |
| Có cần xem bản ghi cá nhân không? | Chỉ reviewer đúng scope, theo policy |
| Bao lâu giữ evidence và bản copy? | Retention/Privacy review theo phạm vi |

### 37.3. Triage

Nhóm kiểm tra một mẫu dữ liệu giả lập/tập dữ liệu có quyền, phát hiện phần timestamps chưa có timezone offset. Không được lấy 1.000 số điện thoại khách bỏ vào ticket để so sánh vì nó **không phục vụ mục đích phát hiện lỗi timezone**.

### 37.4. Correction plan

1. Xác minh provider contract: trường delivered_at là thời điểm địa phương của vùng nào.
2. Owner phê duyệt canonical representation và business reporting day.
3. Kỹ sư sửa mapping, gắn version, validation rule và test các time zones.
4. Tính phạm vi batch bị ảnh hưởng, kiểm tra event đã xử lý và idempotency.
5. Quarantine/reprocess chỉ những record cần thiết, giữ provenance và deletion state.
6. BI recompute chỉ báo cáo bị ảnh hưởng; phát thông báo nội bộ đúng nhóm.
7. Đối soát lại với nguồn và confirm SLO theo cửa sổ đo.
8. Ghi root cause, review trigger và regression tests.

### 37.5. Bằng chứng đóng issue

- Owner đã xác nhận ngữ nghĩa delivered_at.
- Mapping version và change ticket được ghi.
- Test synthetic cho UTC, giờ địa phương, cuối ngày/đổi ngày đã đạt.
- Số input/reprocessed/rejected được đối soát.
- KPI đầu ra khớp mẫu nghiệp vụ đã kiểm tra.
- Không có raw PII xuất hiện trong log/ticket mới.
- Consumers nhận thông báo về thời điểm và phiên bản số liệu đã được sửa.
- Backups/replay tuân thủ retention và deletion state hiện hành.

### 37.6. Bài học rút ra

Lỗi không thể sửa hoàn toàn chỉ bằng cách đổi DATE() trong BI. Cần **một người quyết định ý nghĩa**, **một đội sửa nguồn/transform**, **một owner xác nhận report**, và quy trình cập nhật downstream có kiểm chứng. Đó là giá trị thực tế của data quality ownership.

## 38. Những anti-pattern phổ biến

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| “Database team là owner của mọi dữ liệu” | Người vận hành không quyết định được sự thật nghiệp vụ | Tách business owner và custodian |
| Catalog chỉ có tên phòng ban | Không ai nhận ticket/ra quyết định | Accountable person/role, escalation |
| Steward có quyền sửa mọi giá trị | Bỏ qua thẩm quyền và evidence | Controlled correction workflow |
| Producer tự đổi semantics không thông báo | Consumer hiểu sai, báo cáo hỏng | Versioned data contracts |
| Dùng format validation làm accuracy | Dữ liệu hợp format vẫn sai thực tế | Provenance/ground truth |
| Dùng một SLO cho mọi consumer | Không fit-for-purpose | SLO theo use case và criticality |
| Đo mỗi dữ liệu đã pass filter | Quality score đẹp giả | Track all eligible/rejected/quarantined |
| Dùng LIMIT hoặc drop null để “làm sạch” | Bỏ dữ liệu cần, sai mẫu số | Business rules và kiểm tra completeness |
| Merge khách vì phone giống nhau | Liên kết nhầm, privacy impact | Identity resolution có review |
| Chọn last-write-wins | Event đến muộn ghi đè sự thật | Source priority/version/event time |
| Chỉ sửa dashboard | Source và downstream vẫn sai | Correction tại authoritative source |
| Không có correction event/lineage | Copy khác không cập nhật | Reconcile/notify theo lineage |
| Sửa raw value trực tiếp qua SQL ad hoc | Thiếu phê duyệt/audit | Controlled write + evidence |
| Quarantine vô thời hạn | Bản sao nhạy cảm tích tụ | TTL, quyền và xóa |
| Log toàn record lỗi | Lộ dữ liệu sang SIEM/ticket | Metrics/reference tối thiểu |
| Mọi alert tới group không owner | Bị bỏ qua | On-call/triage/escalation |
| Để quality issue là “data problem” | Không có người xử lý | Owner/steward/technical RACI |
| Coi accuracy = thêm nhiều field | Over-collection và rủi ro | Purpose/minimization |
| Retention suy từ quality label | Giữ thừa hoặc xóa sai | Retention riêng theo mục đích |
| Replay không xem deletion state | Hồi sinh dữ liệu đã xóa | Restore/replay revalidation |
| Xem AI confidence là ground truth | Quyết định sai | Verification phù hợp use case |
| Test bằng raw production data | Lộ thông tin ở CI/dev | Synthetic hoặc transform có review |
| Thay rule để tăng tỷ lệ pass | Che giấu sự cố | Review rule và mẫu số |
| QA pass là release không cần privacy | Nghĩa vụ và quyền chưa được xem | Review theo data flow, purpose |
| Report “certified” nhưng không ghi thời điểm | Người dùng tin data stale | Quality version/state/measurement window |

## 39. Bài tập tình huống

### Tình huống A — Ai là owner của customer_phone?

CRM, Order API và support portal cùng lưu phone. Một khách yêu cầu sửa số; CRM đổi nhưng Order API vẫn dùng số cũ.

**Câu hỏi:** Ai chịu trách nhiệm quyết định giá trị chuẩn? Ai bảo đảm sửa ở downstream?

**Gợi ý:** Xác định field-level source of truth, business owner và steward; technical owners thực thi đồng bộ. Phân biệt phone hiện tại và phone gắn với vận đơn đã phát hành; kiểm tra authorization, chứng cứ và retention.

### Tình huống B — KPI completeness 100%

Pipeline bỏ mọi record thiếu status rồi tính tỷ lệ status không null trên tập còn lại, báo 100%.

**Câu hỏi:** Metric có đáng tin không?

**Gợi ý:** Không; mẫu số đã loại record lỗi. Cần eligible inputs, rejected count, quarantine count và definition của required field theo purpose.

### Tình huống C — Ledger khác BI

BI báo 20 tỷ doanh thu, ledger báo 19,8 tỷ. Data engineer muốn sửa bằng cách trừ tay một khoản.

**Câu hỏi:** Có nên sửa report ngay không?

**Gợi ý:** Chưa có business source decision. Xác minh grain, refunds, timezone, currency/unit, duplicates và authoritative ledger; owner xác nhận correction, ghi adjustments/version.

### Tình huống D — Event đến muộn

Đối tác gửi sự kiện DELIVERED sau 3 giờ. Pipeline hằng ngày chỉ đọc events có event_time trong 24 giờ gần nhất rồi không backfill.

**Câu hỏi:** Đây là lỗi accuracy hay timeliness?

**Gợi ý:** Có thể là cả hai trên những output khác nhau; cần tách event-time, ingest-time, lateness SLO và correction plan theo consumer.

### Tình huống E — Số điện thoại hợp format nhưng sai người

Mọi phone đều đạt regex và database có unique constraint, nhưng nhân viên phản ánh nhiều số không liên hệ được.

**Câu hỏi:** Tại sao validity/uniqueness chưa đủ?

**Gợi ý:** Format và uniqueness không chứng minh quyền sở hữu/current accuracy. Cần sampling/verification và quy trình cập nhật theo purpose, không tự thu thêm thông tin quá mức.

### Tình huống F — Merge nhầm hồ sơ

Một batch ghép người có cùng bốn số cuối điện thoại vào một profile, làm support thấy lịch sử của người khác.

**Câu hỏi:** Ai cần được tham gia xử lý?

**Gợi ý:** Data owner/steward, technical owner, Security/Privacy theo incident scope, consumers và người chịu trách nhiệm correction/deletion. Không chỉ gọi đây là duplicate issue.

### Tình huống G — Quarantine dữ liệu lỗi

Data team đưa các record sai validation vào bucket mở cho toàn bộ kỹ sư, giữ vô thời hạn để debug.

**Câu hỏi:** Có phù hợp data quality ownership không?

**Gợi ý:** Không. Cần technical custodian, nhãn, field minimization, quyền, TTL, review, evidence và cleanup; data owner quyết định xử lý lỗi.

### Tình huống H — Nhãn và quality bị nhập nhằng

Dataset được gắn Restricted và một đội khẳng định “vì bảo mật cao nên chất lượng cũng cao”.

**Câu hỏi:** Kết luận có đúng không?

**Gợi ý:** Không. Classification phản ánh bảo vệ/tác động; accuracy/completeness/freshness phải đo riêng. Cả hai cần liên kết qua quyền và quyết định.

### Tình huống I — Dữ liệu đã xóa quay lại sau backfill

Một data engineer replay sáu tháng events để sửa bug, vô tình khôi phục hồ sơ đã xử lý yêu cầu xóa hợp lệ.

**Câu hỏi:** Thiếu trách nhiệm ở bước nào?

**Gợi ý:** Reprocessing contract chưa kiểm tra deletion state/retention; cần owner + custodian và privacy workflow, kiểm chứng downstream và rollback khắc phục.

### Tình huống J — Quality issue không ai nhận

Báo cáo mỗi ngày alert sai lệch nhưng gửi chung vào một channel; không ai có quyền xác định nguồn đúng hoặc phê duyệt patch.

**Câu hỏi:** Cần thiết lập những gì?

**Gợi ý:** Accountable owner, steward, technical/on-call owner, SLA triage, escalation, correction authority và bằng chứng đóng.

### Tình huống K — AI model output sai nguồn

Model nội bộ suy luận địa chỉ từ dữ liệu cũ và ghi thẳng vào customer profile. Người dùng không có cách sửa.

**Câu hỏi:** Lỗ hổng thuộc ownership nào?

**Gợi ý:** Model/data product owner, source owner, quyền ghi và verification. Prediction không phải ground truth; cần kiểm soát correction và privacy review theo tác động.

### Tình huống L — Hai consumer cần freshness khác nhau

Nhóm vận hành cần trạng thái trong vài phút; BI chỉ cần bản chốt cuối ngày. Cả hai dùng chung pipeline, owner muốn một SLA duy nhất.

**Câu hỏi:** Thiết kế SLO tốt hơn là gì?

**Gợi ý:** SLO theo consumer class và mục đích; tách cửa sổ, nguồn, measurement method, mục tiêu và owner quyết định. Có thể chia output hoặc service nếu một pipeline không đáp ứng cả hai.

## 40. Checklist triển khai data quality ownership

### 40.1. Xác định trách nhiệm

- [ ] Mỗi critical data domain/product/asset có accountable business owner.
- [ ] Có steward, producer, technical custodian và consumers được liệt kê.
- [ ] Có quy trình thay owner, người thay thế và escalation.
- [ ] Field/rule critical có người quyết định business semantics.
- [ ] Quyền approve correction và quyền UPDATE kỹ thuật được tách rõ.
- [ ] RACI áp cho rule, pipeline, incident, exception và downstream reconciliation.
- [ ] Dữ liệu dùng nhiều domain có owner đầu ra và owner từng nguồn.

### 40.2. Ngữ nghĩa và quy tắc

- [ ] Có business glossary, unit, timezone, null semantics và grain.
- [ ] Source of truth được quyết định theo field khi cần.
- [ ] Định nghĩa accuracy, completeness, validity, consistency, freshness, uniqueness theo use case.
- [ ] Mỗi SLI có mẫu số, phạm vi, cửa sổ đo và rule version rõ.
- [ ] SLO dựa trên consumer impact, không chỉ theo kỹ thuật.
- [ ] Không coi format/regex pass là chứng minh accuracy.
- [ ] Có data contract với schema/semantics/version/failure handling.
- [ ] Có business approval cho rule hoặc state transition quan trọng.
- [ ] Có trường hợp ngoại lệ hợp lệ và cách review.

### 40.3. Triển khai và kiểm thử

- [ ] Producer validate tại nguồn theo khả năng và mục đích.
- [ ] Pipeline kiểm tra schema drift, counts, dedup và referential integrity.
- [ ] Có test timezone, late events, retries, joins, unit conversions và nulls.
- [ ] Không drop record lỗi âm thầm để làm đẹp dashboard.
- [ ] Correction/replay idempotent và có version.
- [ ] Test sử dụng synthetic data hoặc bản biến đổi được duyệt.
- [ ] Quality monitor chỉ ghi metrics/evidence tối thiểu, không log raw payload.
- [ ] Dataset quarantine có nhãn, quyền, TTL và owner.
- [ ] Query kiểm tra dữ liệu có tenant/row/field scope hợp lệ.
- [ ] Có positive, negative, regression và consumer contract tests.

### 40.4. Vận hành và vòng đời

- [ ] Quality incident có coordinator, severity, impact và owner quyết định.
- [ ] Tác vụ rủi ro có gate/block publication khi chất lượng không đủ.
- [ ] Exception có allowed uses, người duyệt, expiry và review.
- [ ] Correction tại authoritative source với evidence và audit phù hợp.
- [ ] Consumers được thông báo theo data lineage và hậu quả.
- [ ] Report/data product có measured_at, quality state và version.
- [ ] Data copies ở BI/search/export/cache/partner được tính tới khi sửa.
- [ ] Không dùng quality làm lý do thu thêm dữ liệu không cần.
- [ ] Retention và deletion được quản trị theo purpose và nghĩa vụ riêng.
- [ ] Backup/restore/replay tái áp xóa và quyền trước khi dùng.
- [ ] Có review khi schema, purpose, label, provider hoặc SLO thay đổi.
- [ ] Sự cố chất lượng có privacy/security impact được escalation tương ứng.
- [ ] Có metrics theo dõi ownership coverage **và** hiệu quả xử lý thật.

---

**Điểm cần ghi nhớ:** **Data quality ownership** là trách nhiệm **quyết định thế nào là dữ liệu đúng và đủ cho mục đích, ai phải làm gì khi dữ liệu sai, và cách chứng minh đã khắc phục đến nơi dữ liệu được sử dụng**. Data owner chịu trách nhiệm về quyết định nghiệp vụ và mức chất lượng; steward quản trị definitions/rules; producer và custodian triển khai; consumer xác nhận mức chất lượng phù hợp tác vụ. Một chương trình trưởng thành phải có **source of truth, data contracts, SLI/SLO, RACI, incident/correction workflow, lineage, test và audit**. Chất lượng không cho phép thu hoặc giữ dữ liệu vô hạn: mọi kiểm tra, quarantine, sửa sai, replay và backup vẫn phải tôn trọng **classification, field/record permissions, minimization, retention, deletion và phạm vi chia sẻ đã được phê duyệt**.

