# Phối hợp với chủ sở hữu chính sách khi yêu cầu riêng tư thay đổi

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **ai có thẩm quyền diễn giải và phê duyệt** thay đổi yêu cầu riêng tư, ai thiết kế và vận hành biện pháp kỹ thuật trong hệ thống dữ liệu.
2. Chuyển một thông báo thay đổi chính sách thành **yêu cầu có phiên bản, phạm vi, điều kiện áp dụng, ngoại lệ và tiêu chí nghiệm thu**.
3. Kết hợp **data catalog, classification, lineage, data contract và run metadata** để tìm các bản sao bị ảnh hưởng trong kho dữ liệu, lakehouse và pipeline batch/streaming.
4. Thiết kế phối hợp giữa chủ sở hữu chính sách, data owner, Data Engineering, bảo mật, pháp chế/tuân thủ và các consumer trước khi thay đổi retention, quyền truy cập hoặc xử lý yêu cầu chủ thể dữ liệu.
5. Xây dựng kế hoạch triển khai, thử nghiệm, thu thập bằng chứng và kiểm soát ngoại lệ để tránh tuyên bố sai rằng dữ liệu đã được xóa hoặc chính sách đã được tuân thủ.

Bài thuộc chương **Vòng đời và riêng tư** của module **DATA_ENGINEERING**. Trong môi trường thiết kế kho dữ liệu và kiến trúc lakehouse, xây dựng luồng thu thập/biến đổi theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng, lineage và vận hành với dbt, Spark cùng các công cụ DataOps, yêu cầu riêng tư thường đi qua nhiều hệ thống. Vì vậy, quyết định của chủ sở hữu chính sách phải được chuyển thành **hành vi hệ thống có thể kiểm chứng**, đồng thời phải giữ nguyên vai trò phê duyệt của người có thẩm quyền.

## 1. Vì sao thay đổi riêng tư cần phối hợp liên chức năng?

Ví dụ, đội Data Engineering nhận được một tin nhắn: “Từ tháng sau, dữ liệu hành vi khách hàng chỉ được lưu 90 ngày; xử lý xóa dữ liệu theo yêu cầu nhanh hơn.”

Thông tin này **chưa đủ để viết câu lệnh xóa**. Nhóm kỹ thuật vẫn cần biết:

- “Dữ liệu hành vi” bao gồm bảng nào, trường nào, bản sao nào? Có gồm dữ liệu tổng hợp, log, bản xuất BI, feature store, checkpoint hoặc backup không?
- “90 ngày” tính từ **thời gian phát sinh sự kiện**, thời gian thu thập, thời điểm tài khoản đóng hay một mốc khác?
- Có phân biệt khu vực pháp lý, mục đích xử lý, nhóm người dùng, hợp đồng hoặc loại dữ liệu không?
- Có ngoại lệ lưu giữ được phê duyệt, chẳng hạn hồ sơ cần bảo toàn theo quy trình giải quyết tranh chấp? Ai có quyền quyết định ngoại lệ và khi nào ngoại lệ kết thúc?
- Có cần xử lý dữ liệu đã lưu từ trước ngày chính sách có hiệu lực? Bao gồm dữ liệu đến muộn hoặc được tái nhập?
- “Xóa” là không còn xuất hiện trong bảng truy vấn thông thường, không còn có thể truy cập, hay phải xử lý cả snapshot lịch sử và backup theo một vòng đời xác định?
- Ai xác nhận người gửi yêu cầu xóa, ánh xạ các định danh liên quan và cho phép xử lý? Ai chịu trách nhiệm về thông báo, SLA, bằng chứng hoàn tất?

Một thay đổi tưởng như đơn giản ở phần cấu hình retention có thể gây ra **mất dữ liệu phục vụ đối soát, lỗi mô hình dbt, stream không phục hồi được từ checkpoint**, hoặc ngược lại **để sót dữ liệu cá nhân trong bản sao hạ nguồn**.

### Hai lớp trách nhiệm cần phân biệt

**Chủ sở hữu chính sách (policy owner)** quyết định và phê duyệt *yêu cầu phải đáp ứng*: mục đích, phạm vi, hạn giữ, ngoại lệ, mức bằng chứng và thời điểm hiệu lực trong thẩm quyền được giao.

**Đội triển khai kỹ thuật** quyết định *cách hiện thực*: thay đổi pipeline, giới hạn quyền, xóa/ẩn danh dữ liệu, quản lý snapshot/checkpoint, thiết kế kiểm thử và cơ chế đo lường.

Data Engineering không được tự suy ra ngoại lệ pháp lý hoặc sửa ý nghĩa của yêu cầu riêng tư để tiện triển khai. Đồng thời, người sở hữu chính sách cần hiểu **giới hạn kỹ thuật và hậu quả vận hành** trước khi chấp thuận phương án cuối cùng.

> Trong bài, các mốc thời gian và yêu cầu cụ thể là **giả định đào tạo nội bộ**, không được xem là thời hạn bắt buộc theo pháp luật hay hướng dẫn pháp lý áp dụng cho mọi hệ thống.

## 2. Tình huống xuyên suốt: thay đổi thời hạn lưu giữ và xử lý yêu cầu xóa

Giả sử nền tảng bán hàng có pipeline `customer_activity` thu thập sự kiện xem sản phẩm, thêm giỏ hàng và đặt hàng để phục vụ phân tích hành vi. Tài sản dữ liệu gồm:

| Tài sản | Nội dung | Mục đích sử dụng | Nguy cơ khi yêu cầu riêng tư thay đổi |
| --- | --- | --- | --- |
| `landing.customer_events` | JSON sự kiện nhận từ ứng dụng, có định danh khách hàng | Phục vụ ingest và replay ngắn hạn | Payload cũ còn tồn tại ngoài ý muốn |
| `bronze.customer_events` | Bản ghi thô trong lakehouse | Làm nguồn xử lý batch/stream | Snapshot lịch sử, partition và time travel vẫn giữ bản cũ |
| `silver.customer_activity` | Sự kiện đã chuẩn hóa, có `customer_id` và thời điểm | Phân tích hành vi, dedup | Xóa ở bronze chưa tự xóa ở silver |
| `mart.daily_product_views` | Số lượt xem sản phẩm theo ngày | Báo cáo BI | Có thể là dữ liệu tổng hợp nhưng cần đánh giá rủi ro tái nhận diện |
| `features.customer_engagement` | Đặc trưng tương tác theo khách hàng | Tác vụ dữ liệu/ML hạ nguồn | Dữ liệu dẫn xuất theo cá nhân vẫn có thể cần xử lý |
| `export.partner_activity` | File export cho đối tác được phê duyệt | Tích hợp ngoài nền tảng | Bản sao đã chuyển ra ngoài phạm vi storage trực tiếp |
| `streaming_activity_checkpoint` | Offset, trạng thái tác vụ streaming | Phục hồi khi tác vụ bị gián đoạn | Có thể chứa dữ liệu trạng thái hoặc tham chiếu dữ liệu cũ |
| `ops.pipeline_logs` | Log vận hành, dead-letter/error samples | Theo dõi và sửa lỗi pipeline | Payload/định danh có thể lộ qua log hoặc DLQ |
| `dev.customer_activity_sample` | Mẫu cho phát triển và kiểm thử | Kiểm tra biến đổi | Có thể chứa dữ liệu production nếu làm mẫu không đúng |

### Thay đổi chính sách giả định

- **Phiên bản hiện tại P-1.3:** dữ liệu sự kiện hành vi thô và đã chuẩn hóa lưu tối đa **180 ngày** từ `event_time_utc`.
- **Đề xuất P-1.4:** rút thời gian lưu các dữ liệu trên còn **90 ngày**, có hiệu lực từ **2027-01-01 00:00 UTC**. Cần dọn dữ liệu hiện có đã quá hạn, bên cạnh kiểm soát dữ liệu phát sinh mới.
- **Quy trình yêu cầu xóa:** với một yêu cầu **đã xác thực, có quyết định xử lý và không thuộc ngoại lệ được phê duyệt**, các dataset trong phạm vi phải được xử lý trong **10 ngày lịch** tính từ thời điểm đội xử lý nhận phiếu hợp lệ. Đây là **SLO nội bộ giả định**.
- **Ngoại lệ giữ lại:** chỉ áp dụng đối với bản ghi và mục đích được chủ sở hữu chính sách/pháp chế quyết định; phải nêu phạm vi, căn cứ nội bộ, người phê duyệt và ngày xem xét lại. Một ngoại lệ không mặc nhiên cho phép dùng dữ liệu vào mọi mục đích khác.
- **Bằng chứng:** cần có mã yêu cầu, phiên bản chính sách, bản kê tài sản ảnh hưởng, kết quả xử lý từng tài sản, các ngoại lệ và trạng thái xác minh.

Cả hai chính sách P-1.3 và P-1.4 đều **được bịa để học cách tổ chức triển khai**. Trong thực tế, yêu cầu mới chỉ được xem là nguồn sự thật khi policy owner phê duyệt bằng kênh chính thức.

### Đường đi của dữ liệu

~~~mermaid
flowchart LR
    APP["App events"] --> L["landing.customer_events"]
    L --> B["bronze.customer_events"]
    B --> S["silver.customer_activity"]
    S --> M["mart.daily_product_views"]
    S --> F["features.customer_engagement"]
    S --> E["export.partner_activity"]
    B -. "retry và lỗi" .-> DLQ["DLQ / lỗi ingest"]
    S -. "trạng thái chạy" .-> CP["checkpoint streaming"]
    S -. "tài liệu mẫu" .-> DEV["dev sample"]
~~~

Đồ thị giúp hình dung đường phụ thuộc, nhưng **chưa chứng minh** mỗi bản sao còn tồn tại ở đâu hoặc đã chứa những bản ghi nào. Muốn xác nhận phải kết hợp inventory, chính sách lưu trữ, truy vấn/commit thực tế và log của hệ thống liên quan.

## 3. Làm rõ quyền quyết định và trách nhiệm của các bên

Không phải mọi tổ chức đều dùng cùng một chức danh. Điểm quan trọng là có **người chịu trách nhiệm thực sự**, biết thời điểm cần xác nhận và không để phê duyệt nằm trong một cuộc trò chuyện không lưu vết.

| Vai trò | Trách nhiệm chủ yếu khi thay đổi P-1.4 | Bằng chứng hoặc đầu ra |
| --- | --- | --- |
| **Chủ sở hữu chính sách riêng tư** | Xác định yêu cầu, đối tượng/phạm vi, hiệu lực, ngoại lệ, điều kiện hoàn tất; chấp thuận thay đổi | Quyết định chính sách có phiên bản và biên bản phê duyệt |
| **Pháp chế/tuân thủ** | Tư vấn yêu cầu áp dụng, hạn chế và xung đột về nghĩa vụ lưu giữ; xác định điều cần xin thêm quyết định | Ý kiến/đầu mục làm rõ theo thẩm quyền |
| **Data owner/domain owner** | Xác nhận ý nghĩa dữ liệu, các bản sao có mục đích xử lý, consumer và mức ảnh hưởng | Danh sách tài sản có owner, mục đích và độ nhạy cảm |
| **Data Engineering** | Truy lineage, thiết kế migration/retention/deletion, kiểm thử và thực hiện vận hành | Runbook, PR, job run, commit, đối soát xóa |
| **Security/IAM/platform** | Đánh giá quyền truy cập, log, khóa, backup, môi trường, tác động tới hạ tầng và bằng chứng | Kết quả kiểm tra quyền, cấu hình retention/encryption |
| **Consumer owner (BI/ML/API/đối tác)** | Xác nhận cần dùng dữ liệu nào, thay đổi downstream, test hồi quy, tuân thủ thời hạn | Xác nhận tác động, kết quả test, thông báo cho đối tác |
| **Đội tiếp nhận yêu cầu riêng tư** | Xác minh yêu cầu, xác thực danh tính theo quy trình, điều phối trạng thái và phản hồi | Ticket hợp lệ, quyết định xử lý, thời điểm/đầu mối |
| **Kiểm toán nội bộ/đầu mối giám sát** | Đánh giá dấu vết bằng chứng và tính hoàn chỉnh độc lập nếu được yêu cầu | Biên bản kiểm tra, danh sách tồn đọng |

Một cách phân công hữu ích là **RACI**: người trực tiếp thực hiện (Responsible), người chịu trách nhiệm phê duyệt cuối cùng (Accountable), người được tham vấn (Consulted), người cần được cập nhật (Informed). Trách nhiệm cụ thể phải được tổ chức xác nhận. Ví dụ minh họa:

| Hoạt động | Accountable | Responsible | Consulted |
| --- | --- | --- | --- |
| Chốt phạm vi P-1.4 và các ngoại lệ | Policy owner | Policy owner/đầu mối riêng tư | Pháp chế, data owner, security |
| Lập inventory và đánh giá tác động kỹ thuật | Data platform lead | Data Engineering + domain owner | Consumer, security |
| Phê duyệt phương án triển khai có tác động nghiệp vụ | Chủ sở hữu thay đổi theo quy trình nội bộ | Data Engineering | Policy owner, consumer, security |
| Xử lý từng yêu cầu xóa đã được quyết định | Owner quy trình yêu cầu riêng tư | Data Engineering và system owners liên quan | Policy owner, pháp chế nếu có ngoại lệ |
| Kết luận yêu cầu riêng tư đã được giải quyết đúng phạm vi | Owner quy trình yêu cầu riêng tư | Đầu mối xử lý tập hợp bằng chứng | Data Engineering, policy owner |

**Không để script tự quyết định ngoại lệ lưu giữ.** Script chỉ đọc và thực thi **quyết định ngoại lệ đã được phê duyệt** trong phạm vi dữ liệu cho phép.

## 4. Chuyển văn bản chính sách thành yêu cầu kỹ thuật có phiên bản

### 4.1. Gói thông tin cần thống nhất trước khi sửa pipeline

Một phiếu thay đổi nên có:

1. **Identity:** `policy_change_id`, phiên bản cũ/mới, ngày hiệu lực, người phê duyệt và liên kết quyết định nguồn.
2. **Data scope:** nhóm đối tượng, loại dữ liệu, nguồn và dẫn xuất, môi trường, khu vực áp dụng, mục đích xử lý.
3. **Retention clock:** mốc bắt đầu đếm tuổi, múi giờ, cách xử lý dữ liệu đến muộn/được backfill, mốc cắt khi chuyển phiên bản.
4. **Processing action:** xóa, ẩn danh hóa theo tiêu chí đã duyệt, hạn truy cập hay giới hạn mục đích; phân biệt các kết quả này.
5. **Exceptions:** điều kiện, người duyệt, phạm vi hẹp nhất, thời điểm xem xét lại và quy tắc khi hết ngoại lệ.
6. **Evidence/SLO:** thời hạn xử lý, mức bằng chứng, cách đo hoàn thành, cảnh báo và đầu mối xử lý khi quá hạn.
7. **Rollback và phục hồi:** với dữ liệu riêng tư, “rollback” có thể chỉ có nghĩa **khôi phục tính năng hoặc cấu hình**, không được khôi phục dữ liệu đã được xóa đúng yêu cầu vào hệ thống đang vận hành.

Ví dụ một **bản tóm tắt chính sách kỹ thuật giả định**, không đại diện cho schema chuẩn:

~~~yaml
policy_change_id: PRIV-2027-001
policy_version: P-1.4
effective_at_utc: "2027-01-01T00:00:00Z"
status: APPROVED_FOR_IMPLEMENTATION
approved_by_role: privacy-policy-owner

scope:
  data_category: customer_behavior_events
  datasets:
    - landing.customer_events
    - bronze.customer_events
    - silver.customer_activity
  reference_clock: event_time_utc
  retention_days: 90
  include_historical_expired_data: true
  subject_request_scope: "Approved data-subject requests only"

deletion_request:
  internal_slo_calendar_days: 10
  requires_identity_verification: true
  requires_scope_decision: true
  exception_registry: privacy_exception_registry

required_evidence:
  - asset_inventory
  - approved_exception_references
  - run_and_commit_ids
  - verification_results
  - unresolved_copies_and_owners
~~~

Giá trị `APPROVED_FOR_IMPLEMENTATION` là trạng thái của **tình huống minh họa**. Một file YAML tự tạo không có giá trị phê duyệt nếu thiếu bằng chứng từ quy trình có thẩm quyền. Với dữ liệu dẫn xuất, log, backup, bản xuất, danh sách `scope.datasets` chỉ là **điểm khởi đầu**; phải có đánh giá phạm vi riêng và không tự mặc định rằng ba bảng đủ để hoàn thành mọi yêu cầu.

### 4.2. Câu hỏi cần gửi lại policy owner

| Điều chưa rõ | Câu hỏi cụ thể | Nếu chưa có câu trả lời |
| --- | --- | --- |
| Phạm vi dữ liệu | Bản ghi event gốc và feature theo từng khách hàng có xử lý như nhau không? | Đánh dấu `PENDING_POLICY_DECISION`, chưa chọn cách xóa tùy tiện |
| Mốc tính tuổi | 90 ngày dựa trên `event_time_utc` hay `ingested_at`? | Chưa bật cleanup theo suy đoán |
| Tổng hợp | Bảng đếm lượt xem không chứa ID có được giữ không, mức nhóm tối thiểu bao nhiêu? | Đánh giá nguy cơ tái nhận diện, chờ quyết định về phạm vi |
| Ngoại lệ | Bản ghi nào phải giữ, giữ bao lâu, ai được truy cập trong thời gian ngoại lệ? | Không gắn `legal_hold=true` đại trà |
| Backup/snapshot | Chính sách yêu cầu hết khả năng truy cập ngay hay theo lịch xóa của backup? | Mô tả rõ giới hạn khả năng khôi phục và vòng đời |
| Quyền yêu cầu | Ai xác thực requester, ánh xạ các định danh và xác nhận yêu cầu hợp lệ? | Không thực thi chỉ từ ID do bên gọi tự cung cấp |
| Chỉ số hoàn tất | Có yêu cầu xác nhận của đối tác/processor hoặc kiểm toán riêng không? | Không đánh dấu hoàn thành khi mới chạy xong một job |

Một cuộc trao đổi có thể chốt nhiều điều, nhưng các quyết định quan trọng phải được **ghi lại và liên kết với phiên bản chính sách**, cùng với ảnh hưởng tới thiết kế kỹ thuật.

## 5. Đánh giá tác động bằng catalog, lineage và inventory bản sao

Thay đổi riêng tư ảnh hưởng cả **đường đi dữ liệu** lẫn **vòng đời bản sao**. Bắt đầu từ dataset nguồn, truy downstream ở cấp dataset/column, sau đó đối chiếu các nơi lưu ngoài đồ thị.

### 5.1. Duyệt phạm vi tác động theo ba lớp

**Lớp 1 — Dataset/column lineage.** Liệt kê nguồn, bảng chuyển đổi, cột trực tiếp và gián tiếp, mô hình dbt, job Spark, mart, feature store, dashboard, API và file export. Một cột `customer_id` có thể biến mất ở mart nhưng kết quả vẫn có nguy cơ tái nhận diện qua tổ hợp thuộc tính.

**Lớp 2 — Run lineage và hành vi thực thi.** Liên kết những run đã đọc/gửi dữ liệu tới bảng, snapshot, partition, checkpoint, DLQ hoặc endpoint; xác định job hiện vẫn chạy và có thể **tái tạo dữ liệu đã xóa** từ nguồn cũ. Đồ thị tĩnh không đủ để biết bản sao nào tồn tại trong một thời điểm cụ thể.

**Lớp 3 — Inventory ngoài pipeline.** Kiểm tra object storage, backup/replica, notebook, tệp dev, staging, artifact CI, query history, log, hệ thống quan sát, bản tải về và nơi đối tác lưu dữ liệu. Những nơi này có thể không xuất hiện trong lineage tự động.

~~~mermaid
flowchart TD
    PC["Chính sách P-1.4 được phê duyệt"] --> INV["Inventory + phân loại dữ liệu"]
    INV --> LIN["Dataset/column/run lineage"]
    LIN --> COP["Đối chiếu snapshot, log, backup,<br/>DLQ, dev, export, checkpoint"]
    COP --> OWN["Gắn owner và quyết định xử lý"]
    OWN --> WORK["Kế hoạch triển khai và thử nghiệm"]
    WORK --> VER["Bằng chứng thực thi và xác minh"]
    VER --> SIGN["Owner quy trình riêng tư đánh giá kết quả"]
~~~

### 5.2. Bảng tác động cho P-1.4

| Tài sản | Phương án cần đánh giá | Người xác nhận | Điều phải xác minh |
| --- | --- | --- | --- |
| `landing.customer_events` | TTL/cleanup 90 ngày và lịch backfill | Ingest owner + policy owner | Payload đến muộn, bản sao trong DLQ, log ingest |
| `bronze.customer_events` | Xóa record hết hạn, xử lý snapshot/time travel | Lakehouse owner | Commit mới, lịch sử và retention vật lý |
| `silver.customer_activity` | Xóa và ngăn tái nhập bản ghi hết hạn | Data Engineering | Kết quả dedup, incremental merge, replay |
| `mart.daily_product_views` | Đánh giá nhóm tổng hợp có được giữ hay phải biến đổi/xóa | Policy owner + BI owner | Mức tổng hợp, nhóm nhỏ, khả năng liên kết |
| `features.customer_engagement` | Cập nhật/xóa feature theo cá nhân trong phạm vi được duyệt | ML/feature owner | Online/offline store, cache và model dependencies |
| `export.partner_activity` | Áp dụng nghĩa vụ và yêu cầu phối hợp với đối tác | Owner quan hệ đối tác + policy owner | Hợp đồng, thông báo/acknowledgment và bằng chứng |
| `streaming_activity_checkpoint` | Kiểm tra dữ liệu trạng thái, retention và chiến lược phục hồi | Streaming owner | Không phá khả năng phục hồi hoặc phát lại trái chính sách |
| `ops.pipeline_logs` | Giảm dữ liệu nhạy cảm và xử lý log cũ theo quyết định | Security/observability owner | Log sink, trace, backup và quyền truy cập |
| `dev.customer_activity_sample` | Xóa/thay bằng dữ liệu giả hoặc mẫu tối thiểu | Dev workspace owner | Notebook output, object version, workspace shared |

**Quan trọng:** hành động trong bảng là **đề xuất để thẩm định**, không phải kết luận mọi tài sản phải xóa giống nhau. Chẳng hạn checkpoint có thể cần thời hạn khác để giữ khả năng phục hồi; điều đó phải được đánh giá và xử lý minh bạch. Các bản tổng hợp không tự động được coi là ẩn danh nếu còn khả năng suy ra hành vi cá nhân.

### 5.3. Ghi độ phủ bằng chứng

Với từng tài sản, nên ghi:

- `asset_id`, môi trường, phân loại và mục đích.
- `owner`, `source_run`, `upstream/downstream`, loại dữ liệu và consumer liên quan.
- Vị trí bản sao, chính sách retention hiện tại, cơ chế cleanup và thời gian giữ trong backup.
- `policy_decision`: xử lý, giữ theo ngoại lệ, không nằm trong phạm vi, hoặc chưa quyết định.
- `verification_state`: đã xác minh, thất bại, chưa thể xác minh, không áp dụng có lý do.
- Tham chiếu đến bằng chứng thật: job ID, commit/snapshot ID, test report, exception ID, xác nhận của đối tác.

**Không tìm thấy cạnh trong lineage không đồng nghĩa không có bản sao**, và cũng không tìm thấy bản ghi trong log truy vấn không chứng minh một dataset không còn được sử dụng. Những lỗ hổng phải đi vào danh sách rủi ro cần theo dõi.

## 6. Thiết kế thực thi kỹ thuật theo chính sách đã phê duyệt

### 6.1. Retention: đồng nhất cách tính và chặn dữ liệu xuất hiện lại

Giả sử P-1.4 đã được phê duyệt và áp dụng `event_time_utc` làm mốc. Với mỗi lần cleanup chạy tại `evaluation_time_utc`, dữ liệu có tuổi **lớn hơn hoặc bằng 90 ngày** được xem xét theo ranh giới đã quy định (cần thống nhất cách xử lý giờ/phút và số ngày chính xác).

Một truy vấn kiểm kê dữ liệu hết hạn **chỉ đọc**:

~~~sql
-- SQL minh họa. :cutoff_utc do orchestrator tính theo UTC,
-- không nhận giá trị từ một request không được kiểm soát.
SELECT
    COUNT(*) AS candidate_rows,
    MIN(event_time_utc) AS oldest_event_time,
    MAX(event_time_utc) AS newest_candidate_time
FROM silver.customer_activity
WHERE event_time_utc < :cutoff_utc;
~~~

Ví dụ, nếu dùng điều kiện “quá 90 ngày” và thời điểm đánh giá là `2027-04-02 00:00 UTC`, hãy tính cutoff bằng thư viện thời gian có quy tắc rõ ràng rồi kiểm thử đúng mốc biên, thay vì trộn `CURRENT_DATE` theo múi giờ máy chủ với `event_time_utc`. Giá trị cutoff phải được lưu vào metadata của run.

Trước khi xóa, kế hoạch cần xác định:

1. Có ngoại lệ giữ dữ liệu nào áp dụng cho bản ghi hết hạn không? Nguồn registry ngoại lệ có đáng tin và đang hiệu lực không?
2. Dữ liệu quá hạn được xử lý như thế nào khi xuất hiện lại trong nguồn streaming, late arrival, replay hoặc backfill?
3. Job incremental, materialized view, cache và feature store có cần cập nhật lại không?
4. Có bảng staging, phân vùng, snapshot, backup hoặc bản xuất nào phải được xử lý bằng vòng đời riêng?
5. Xử lý lỗi giữa chừng ra sao để tránh báo thành công khi mới xóa một phần?

Với lakehouse, một lệnh `DELETE` thường làm thay đổi **trạng thái logic được truy vấn** nhưng các tệp vật lý hoặc snapshot lịch sử có thể tiếp tục tồn tại theo chính sách của engine. Cơ chế thực sự loại bỏ file cũ, retention của snapshot/time travel, backup và object versioning phải được thẩm định; không coi xóa logic là bằng chứng xóa vật lý tức thì. Cũng không tự chạy cleanup phá vỡ time travel, recovery hoặc dữ liệu đang thuộc ngoại lệ giữ lại.

### 6.2. Xử lý yêu cầu riêng tư theo chủ thể

Một yêu cầu xóa cần đi qua **quy trình xác minh và quyết định** trước khi tới pipeline. Đội dữ liệu thường chỉ nhận **request ID và phạm vi đã được phê duyệt**, còn việc xác thực danh tính và xác định cơ sở/ngoại lệ xử lý do đơn vị có thẩm quyền quản lý.

~~~mermaid
flowchart TD
    IN["Tiếp nhận yêu cầu"] --> ID["Xác minh danh tính và thẩm quyền"]
    ID --> D{"Quyết định xử lý?"}
    D -- "Cần làm rõ" --> Q["Chuyển policy owner/đầu mối xử lý"]
    D -- "Đã duyệt" --> RES["Ánh xạ danh tính qua dịch vụ bảo vệ"]
    RES --> IMP["Tìm các tài sản trong phạm vi bằng lineage + inventory"]
    IMP --> EX["Áp quyết định ngoại lệ theo từng tài sản"]
    EX --> JOB["Thực thi job, ghi run/commit và kết quả"]
    JOB --> V["Xác minh kết quả từng tài sản"]
    V --> END["Đầu mối riêng tư đánh giá hồ sơ hoàn tất"]
~~~

Những yêu cầu tối thiểu đối với job xử lý:

- **Idempotent:** chạy lại không khiến dữ liệu bị nhân bản hoặc phát sinh trạng thái không nhất quán.
- **Có phạm vi rõ:** chỉ xử lý những subject và dataset nằm trong quyết định; không mở rộng ngầm sang bảng không được phê duyệt.
- **Có checkpoint tiến độ:** biết tài sản nào đã xử lý, tài sản nào thất bại; retry chỉ những công việc phù hợp.
- **Bảo vệ định danh:** không ghi email, số điện thoại, địa chỉ hoặc thông tin xác minh vào log; dùng `request_id` và tham chiếu hạn chế quyền.
- **Không tái sinh dữ liệu đã xử lý:** bảo đảm batch/backfill/CDC/streaming không tái tạo bản ghi từ một snapshot cũ, trừ trường hợp đã có quyết định và thiết kế xử lý hợp lệ.
- **Giới hạn lời khẳng định hoàn tất:** job của bảng chính hoàn thành không đồng nghĩa export cho đối tác hoặc backup đã được xử lý.

Ví dụ bản ghi theo dõi công việc, hoàn toàn giả định:

~~~json
{
  "request_id": "PRIVREQ-2027-0042",
  "policy_change_id": "PRIV-2027-001",
  "policy_version": "P-1.4",
  "decision_ref": "approved-scope-ref-0042",
  "execution": {
    "run_id": "delete-run-0042-a1",
    "status": "PARTIALLY_COMPLETED",
    "started_at_utc": "2027-01-05T08:00:00Z"
  },
  "assets": [
    {
      "dataset": "silver.customer_activity",
      "status": "VERIFIED",
      "commit_ref": "commit-activity-421"
    },
    {
      "dataset": "features.customer_engagement",
      "status": "PENDING_VERIFICATION",
      "commit_ref": "commit-feature-154"
    },
    {
      "dataset": "export.partner_activity",
      "status": "PENDING_EXTERNAL_ACK",
      "partner_request_ref": "partner-case-238"
    }
  ],
  "completion_decision": "OPEN"
}
~~~

Manifest này **không chứa định danh thật của chủ thể**. Bảng ánh xạ từ request ID sang định danh nội bộ cần được lưu riêng, hạn quyền và có chính sách vòng đời. Kết quả `PARTIALLY_COMPLETED` là trung thực: một bản export đối tác chưa xác nhận không thể được đánh dấu hoàn tất chỉ vì job xóa trong warehouse thành công.

### 6.3. Dữ liệu tổng hợp, pseudonymization và ẩn danh

- **Xóa trực tiếp:** loại bỏ bản ghi hoặc trường trong những nơi lưu đã xác định; phải kiểm tra các phiên bản và bản sao có liên quan.
- **Pseudonymization:** thay định danh bằng mã, nhưng vẫn có khả năng liên kết hoặc tái nhận diện; cần xem là dữ liệu được bảo vệ.
- **Ẩn danh hiệu quả:** phải đạt tiêu chí rủi ro tái nhận diện do policy owner/đơn vị chuyên môn chấp thuận; xóa cột `customer_id` đơn thuần có thể chưa đủ.
- **Tổng hợp:** bảng đếm theo ngày và sản phẩm có thể tiết lộ hành vi cá nhân khi nhóm chỉ có một khách hàng; kiểm soát ngưỡng nhóm, kết hợp với dữ liệu khác và mục đích sử dụng.

Không chuyển một yêu cầu **xóa** thành “hash email” chỉ vì cách đó ít tốn chi phí hơn. Một phương án khác chỉ hợp lệ khi **người có thẩm quyền chấp thuận đúng phạm vi**.

### 6.4. Streaming, checkpoint, DLQ và backup

Với streaming, dữ liệu có thể tồn tại trong topic, state store, checkpoint hoặc DLQ. Nếu áp quy tắc retention mới cho các nơi này:

- Xác định timestamp hoặc offset liên quan và thời gian có thể replay từ nguồn.
- Kiểm tra loại dữ liệu đang ở checkpoint/state, cơ chế snapshot và độ dài thời gian cần cho phục hồi.
- Xử lý cả các message đến muộn, retry và dead-letter payload trong phạm vi được quyết định.
- Duy trì tính nhất quán của downstream; tránh việc bản ghi đã xóa quay trở lại do một consumer dùng checkpoint cũ.
- Với backup/replica, đánh giá thời hạn, khả năng truy cập, cơ chế phục hồi và liệu dữ liệu đã xóa có tái xuất hiện sau restore. Lập cách **áp lại yêu cầu riêng tư sau phục hồi** khi phù hợp.

Một cơ chế xóa không nên gây sự cố phục hồi chỉ vì “không còn data trong bảng hiện tại”. Những căng thẳng giữa retention riêng tư và recovery objective phải được đưa ra cho policy owner, security và owner vận hành lựa chọn bằng quyết định có bằng chứng.

## 7. Kế hoạch phối hợp và triển khai thay đổi P-1.4

### Giai đoạn 1 — Tiếp nhận và chốt tiêu chí

Policy owner gửi bản quyết định chính thức. Đội kỹ thuật lập danh sách câu hỏi ở mục 4, ghi lại những điểm chưa rõ, nhắc đến các hệ thống có khả năng không xử lý được ngay và đề xuất phương án. Chỉ bắt đầu thiết kế chi tiết khi phạm vi và tiêu chí đã đủ rõ; các điểm mở tiếp tục được quản lý như rủi ro.

### Giai đoạn 2 — Đo hiện trạng

Data owner và Data Engineering kiểm kê dataset, consumer, lineage, bảng tạm, snapshot, export, cache, log, DLQ, môi trường dev và owner từng tài sản. Đo số lượng/độ tuổi dữ liệu bị ảnh hưởng, chi phí xử lý và khả năng ảnh hưởng đến đối soát hay ML. Khi một hệ thống thiếu metadata, ghi **UNKNOWN** và chỉ định người xác minh.

### Giai đoạn 3 — Thiết kế và phê duyệt phương án

Trình phương án: thời gian chuyển đổi, xử lý dữ liệu lịch sử, quy tắc ngoại lệ, cơ chế dừng/tiếp tục, lựa chọn xóa/ẩn danh đã được quyết định, chứng cứ dự kiến và ảnh hưởng đến consumer. Với tác động lớn, chia theo lô và đặt tiêu chí dừng dựa trên kết quả kiểm thử/monitoring. Policy owner quyết định những vấn đề chính sách; owner kỹ thuật quyết định phương thức thực hiện trong phạm vi đã duyệt.

### Giai đoạn 4 — Thử nghiệm

Dùng dữ liệu tổng hợp hoặc dữ liệu giả phù hợp. Kiểm thử ranh giới 90 ngày, dữ liệu đến muộn, bản ghi ngoại lệ, retry/backfill, subject mapping nhiều định danh, commit thất bại giữa chừng, stream replay, backup restore và consumer regression. Đối soát trước–sau cho những bảng **được phép giữ lại** để tránh làm sai chỉ tiêu nghiệp vụ.

### Giai đoạn 5 — Triển khai có quan sát

Triển khai theo runbook với run ID, snapshot/commit, cutoffs và audit log tối thiểu. Theo dõi số dòng đủ điều kiện, số dòng xử lý, lỗi, số asset hoàn tất/chưa hoàn tất, thời gian hoàn thành và backlog yêu cầu. Nếu bước xử lý ở đối tác phải chờ xác nhận, giữ trạng thái mở cho phần đó.

### Giai đoạn 6 — Xác minh và chốt yêu cầu

Đầu mối riêng tư nhận evidence bundle, so với chính sách P-1.4, danh sách asset và các ngoại lệ. Xác nhận lại kết quả với owner dữ liệu/consumer khi cần, xử lý các phần thiếu và đưa hồ sơ hoàn tất/không hoàn tất về đúng trạng thái. Một commit thành công chỉ là **một bằng chứng**, không phải kết luận bao trùm.

### Giai đoạn 7 — Kiểm tra liên tục

Tạo kiểm soát để ngăn regression: pipeline không được ghi dữ liệu quá hạn từ backfill, job mới phải được đưa vào inventory, dịch vụ mới phải tuân theo retention, và môi trường dev không chứa bản copy trái chính sách. Định kỳ kiểm tra snapshot, quyền và vòng đời log/backup phù hợp với thay đổi.

## 8. Tổ chức kiểm thử và bằng chứng nghiệm thu

### 8.1. Ma trận thử nghiệm cho thay đổi retention

| Trường hợp | Đầu vào minh họa | Kết quả kỳ vọng |
| --- | --- | --- |
| Sự kiện nằm trước cutoff | `event_time_utc` trước mốc 90 ngày, không có ngoại lệ | Được xử lý theo phương án xóa đã duyệt |
| Sự kiện đúng ranh giới | `event_time_utc` bằng cutoff | Kết quả đúng với quy tắc `<`/`<=` đã chốt; không lệch múi giờ |
| Sự kiện chưa hết hạn | `event_time_utc` sau cutoff | Được giữ trong phạm vi được phép |
| Sự kiện thuộc ngoại lệ hợp lệ | Có exception ID, hiệu lực và phạm vi rõ | Thực thi đúng quyết định; ghi nhận ngoại lệ tối thiểu |
| Retry sau lỗi commit | Một bước đã thành công, bước khác thất bại | Không nhân bản tác động; nhận diện phần còn mở |
| Backfill từ snapshot cũ | Dữ liệu đã quá hạn xuất hiện lại | Không tái tạo bản ghi trái chính sách |
| Tạo feature hoặc report | Upstream đã bị xử lý | Consumer không giữ dữ liệu theo cá nhân ngoài phạm vi được phép |
| Restore từ backup | Bản sao có thể chứa dữ liệu cũ | Kế hoạch phục hồi có bước đối soát và áp lại thay đổi riêng tư phù hợp |

Trong các test, cần kiểm tra **cả trạng thái logic và các bản sao vật lý trong phạm vi kiểm soát**, tùy năng lực nền tảng và mức bằng chứng đã được thống nhất. Đối với data lakehouse có time travel, việc dòng biến mất khỏi truy vấn mới nhất không chứng minh file lưu trữ cũ đã hết khả năng truy cập.

### 8.2. Metadata của một lần cleanup

Một record theo dõi có thể chứa:

~~~text
policy_change_id
policy_version
effective_at_utc
asset_id
cleanup_run_id
evaluation_time_utc
retention_clock
cutoff_utc
candidate_count
processed_count
exception_count
input_snapshot_id
output_commit_id
verification_status
exception_reference_ids
unresolved_copies
owner_acknowledgment
~~~

Các số lượng này có ý nghĩa khi được **định nghĩa nhất quán**. `processed_count` có thể chỉ đếm bản ghi bị xóa logic trong một bảng, không đại diện số bản sao đã bị xử lý trên toàn hệ thống. Tránh đưa định danh cá nhân nguyên gốc hoặc payload dữ liệu vào log chỉ để chứng minh đã xóa.

### 8.3. Các điều kiện để xác nhận hoàn tất

Một checklist nghiệm thu có thể bao gồm:

1. Có quyết định chính sách hiện hành và phạm vi đã được phê duyệt.
2. Tất cả asset trong inventory có owner và trạng thái xử lý rõ ràng; chưa biết hoặc còn tồn đọng được liệt kê.
3. Lineage/downstream đã được xét; các nguồn ngoài đồ thị như export, backup, log, notebook cũng được thẩm định.
4. Job đã ghi run ID/commit và test đối soát; kết quả quá hạn, ngoại lệ và thất bại đều minh bạch.
5. Các data contract, mô hình dbt, pipeline Spark, dịch vụ streaming, consumer, SLA và tài liệu vận hành cần đổi đã được cập nhật.
6. Có cơ chế phát hiện bản ghi quay lại do backfill/replay và cơ chế xử lý các tài sản được đăng ký mới.
7. Người có thẩm quyền xem xét và ghi nhận kết luận; **không đóng các yêu cầu còn phụ thuộc vào xác nhận ngoài hệ thống**.

Tùy tính chất chính sách, hoàn tất có thể được đánh giá theo từng lớp — ví dụ bảng hoạt động đã xóa, snapshot đang chờ hết thời gian giữ được phê duyệt, đối tác đang chờ xác nhận. **Trạng thái phải phản ánh đúng thực tế**, không gộp tất cả vào `SUCCEEDED` khi một phần chưa hoàn thành.

## 9. Xử lý mâu thuẫn và ngoại lệ trong phối hợp

| Vấn đề phát sinh | Hành động kỹ thuật | Quyết định cần phối hợp |
| --- | --- | --- |
| Chính sách mới yêu cầu lưu 90 ngày, đội tài chính cần hồ sơ đối soát lâu hơn | Liệt kê chính xác dataset, bản ghi, mục đích, cách tách dữ liệu và khả năng hạn quyền | Policy owner/pháp chế xác định phạm vi giữ lại hợp lệ, hạn giữ và người được tiếp cận |
| Job xử lý subject chạy xong ở lakehouse nhưng đối tác chưa trả kết quả | Lưu trạng thái `PENDING_EXTERNAL_ACK`, theo dõi case ID và SLO | Owner hợp đồng/đầu mối riêng tư đôn đốc, quyết định trạng thái yêu cầu |
| Backup có bản ghi đã xóa | Kiểm kê backup, retention và quy trình restore; đề xuất kiểm soát replay | Policy owner/security chốt cách đáp ứng yêu cầu trong giới hạn nền tảng |
| Xóa checkpoint làm stream không khởi động lại được | Dừng thay đổi checkpoint thiếu an toàn; lập phương án thay thế và đánh giá bản sao state | Streaming owner và policy owner thống nhất phương án phù hợp |
| Một bảng thiếu owner/lineage | Gắn trạng thái `UNVERIFIED`; dùng query history, catalog, chủ quản dịch vụ và kiểm kê thủ công | Người quản lý domain xác nhận owner và quyết định xử lý |
| Yêu cầu xóa có thông tin danh tính mâu thuẫn | Không xử lý theo ID suy đoán; giữ ticket trong trạng thái chờ | Đội xác minh danh tính và chủ sở hữu quy trình xử lý quyết định tiếp |

Không dùng “hạ ưu tiên” như cách xử lý một xung đột về phạm vi riêng tư. Nếu không thể đáp ứng, cần **ghi nhận blocker, tác động, phương án tạm được duyệt và thời điểm xem xét lại**. Đối với sự cố lộ dữ liệu hay quá hạn nghiêm trọng, thực hiện quy trình incident và thông báo phù hợp với yêu cầu áp dụng do bộ phận có thẩm quyền hướng dẫn.

### Một số sai lầm thường gặp

- **Nhầm người sở hữu hệ thống với người sở hữu chính sách:** data owner có thể biết bảng rất rõ nhưng không có quyền tự quyết ngoại lệ lưu giữ.
- **Tự thay mốc thời gian cho tiện làm sạch:** `ingested_at` khác `event_time_utc`, đặc biệt với dữ liệu đến muộn.
- **Xóa bảng nguồn rồi kết luận đã hoàn tất:** downstream, snapshot, DLQ, log, backup, dev hoặc đối tác còn bản sao.
- **Coi ẩn danh/pseudonymization giống xóa:** cần kiểm tra khả năng nhận diện và mức xử lý được chính sách chấp thuận.
- **Không tính đến replay:** một stream hoặc backfill có thể tái sinh dữ liệu cũ sau cleanup.
- **Ghi ID người yêu cầu trực tiếp trong log xử lý:** làm phát sinh một bản sao nhạy cảm mới trong chính quy trình bảo vệ riêng tư.
- **Không phân biệt thành công kỹ thuật với nghiệm thu chính sách:** run thành công nhưng chứng cứ thiếu hoặc ngoại lệ chưa được xác nhận.
- **Không thông báo consumer:** các bảng feature, dashboard, export bị thay đổi nhưng chủ sở hữu không biết và không kiểm thử tác động.

## 10. Bài thực hành tự đối chiếu

### Đề bài

Đội **Privacy Office** gửi một bản nháp đề nghị rút retention của hành vi khách hàng từ 180 xuống 90 ngày và xử lý yêu cầu xóa trong 10 ngày lịch. Dự kiến hiệu lực 2027-01-01. Bạn là kỹ sư Data Engineering phụ trách `silver.customer_activity` và một job Spark đẩy dữ liệu sang `features.customer_engagement`.

Kiểm kê ban đầu cho thấy:

- `bronze.customer_events` có snapshot lịch sử; bảng `silver.customer_activity` được upsert hằng ngày.
- Job Spark có thể replay dữ liệu 120 ngày từ nguồn.
- `mart.daily_product_views` không có `customer_id` nhưng có nhóm một người trong một số phân đoạn.
- Đối tác nhận file `export.partner_activity` mỗi tuần; bạn không có quyền vào storage của đối tác.
- Một notebook dev từng xuất mẫu sự kiện production; chưa rõ nơi lưu file CSV.
- Có một số dữ liệu chịu ngoại lệ giữ lại, nhưng chưa có danh sách đã được phê duyệt.
- Trong kênh chat, một người đề xuất chạy `DELETE` ngay để bảo đảm đúng hạn.

**Câu hỏi:**

1. Trước khi viết job xóa, cần lấy **ít nhất sáu quyết định/thông tin** nào và từ vai trò nào?
2. Vẽ hoặc liệt kê đường lineage liên quan tới `features.customer_engagement` và ít nhất ba nơi lưu ngoài bảng `silver.customer_activity` cần kiểm tra.
3. Vì sao việc xóa dữ liệu cũ khỏi `silver.customer_activity` có thể **không đủ** nếu Spark replay dữ liệu 120 ngày?
4. Vì sao một mart không có `customer_id` vẫn cần đánh giá riêng tư? Ai cần quyết định cách xử lý?
5. Một report run có trạng thái “Spark cleanup succeeded”, nhưng notebook CSV và đối tác chưa xác nhận. Hồ sơ yêu cầu riêng tư có nên được đánh dấu hoàn tất không?
6. Đề xuất ba điều kiện nghiệm thu kỹ thuật và hai loại bằng chứng cần gửi cho đầu mối chính sách.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Cần xác định **chính sách đã được phê duyệt hay chưa**, phạm vi/mục đích, mốc tính 90 ngày, xử lý dữ liệu lịch sử, ngày hiệu lực, định nghĩa hoàn tất/SLO, cơ chế xác thực yêu cầu, ngoại lệ có phê duyệt, backup/đối tác, cách ẩn danh hoặc xóa. Policy owner/Privacy Office và pháp chế chốt diễn giải; data owner xác nhận ý nghĩa và bản sao; security/engineering xác nhận khả năng triển khai.
2. Ví dụ: `bronze.customer_events → silver.customer_activity → features.customer_engagement`. Nơi cần kiểm tra: snapshot của bronze/silver, streaming checkpoint hoặc replay source, partner export, notebook CSV, log/DLQ, backup.
3. Replay từ snapshot còn giữ có thể **tái nhập bản ghi quá hạn** vào silver/feature. Cần quy tắc lọc hoặc xử lý ở luồng tái nhập, đồng bộ trạng thái xóa và kiểm thử backfill/retry; không chỉ dựa vào lịch cleanup hằng đêm.
4. Nhóm một người hoặc tổ hợp thuộc tính vẫn có thể bị suy ngược về cá nhân. Policy owner/đơn vị chuyên môn cùng BI/data owner đánh giá rủi ro và quyết định giữ, tổng hợp lại hoặc xóa.
5. **Không.** Phải ghi `PARTIALLY_COMPLETED` hoặc tương đương, phân công owner và theo dõi xác nhận còn thiếu. Không được gọi job thành công là đã hoàn tất toàn bộ phạm vi.
6. Ví dụ: test ranh giới 90 ngày; test ngoại lệ đã duyệt; test replay không tái sinh; test consumer regression; đối soát dataset/snapshot liên quan. Bằng chứng: policy/exception references, inventory có owner, Spark run ID, commit IDs, report kiểm thử, trạng thái bản sao và xác nhận của đối tác.

</details>

## 11. Checklist phối hợp trước khi đóng thay đổi

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Có policy owner và phiên bản chính sách đã được phê duyệt? | Có ID/quyết định và thời điểm hiệu lực |
| Yêu cầu phạm vi, retention clock, xử lý dữ liệu lịch sử rõ ràng? | Có tiêu chí thực thi và trường hợp biên |
| Ngoại lệ giữ lại do người có thẩm quyền xác định? | Có phạm vi và thời điểm xem xét lại |
| Đã tìm đủ downstream và bản sao ngoài lineage tự động? | Có inventory, owner và mức độ đầy đủ |
| Đã đánh giá tác động tới batch, Spark, dbt, streaming, lakehouse? | Có kế hoạch và kết quả kiểm thử |
| Có xét snapshot/time travel, backup, checkpoint, DLQ, log, dev, export? | Có trạng thái xử lý hoặc quyết định được ghi lại |
| Có cách ngăn dữ liệu bị tái tạo qua backfill/replay/restore? | Có cơ chế và ca thử |
| Log xử lý tránh chứa định danh riêng tư và payload? | Chỉ lưu request ID/tham chiếu an toàn |
| Có report từng asset, job, run, commit và bằng chứng xác minh? | Có, phân biệt done/pending/failed |
| Consumer owner và partner owner đã xác nhận khi cần? | Có bằng chứng/acknowledgment |
| Các phần chưa hoàn tất được theo dõi với owner và hạn xử lý? | Có danh sách tồn đọng rõ ràng |
| Owner quy trình riêng tư đã đánh giá điều kiện đóng thay đổi? | Có kết luận theo thẩm quyền |

**Ghi nhớ:** Khi yêu cầu riêng tư thay đổi, Data Engineering phải **biến quyết định chính sách thành hành động kỹ thuật có phạm vi và bằng chứng**, thông qua phối hợp giữa policy owner, data owner, security, pháp chế/tuân thủ và consumer. Lineage giúp tìm đường đi; inventory giúp tìm bản sao; run metadata và kiểm thử giúp xác minh thực thi. Một job chạy thành công không tự chứng minh yêu cầu riêng tư đã được đáp ứng trên toàn bộ vòng đời dữ liệu.

