# Đo độ tươi, khối lượng, schema và thay đổi phân bố dữ liệu

Pipeline báo **SUCCESS** chưa chắc đã tạo dữ liệu đáng tin. Một job Spark có thể hoàn tất mà chỉ nhận được một nửa số sự kiện; một bảng dbt có thể được cập nhật đúng giờ nhưng chứa toàn dữ liệu cũ; schema vẫn hợp lệ trong khi đơn vị tiền tệ thay đổi âm thầm; số bản ghi không đổi nhưng nhóm khách hàng hoặc phân bố số tiền giao dịch đã khác thường. Để vận hành kho dữ liệu và lakehouse, cần quan sát **đặc tính của dữ liệu thực sự đi qua pipeline**, ngoài trạng thái CPU, bộ nhớ, lịch chạy và mã lỗi.

Bài học thuộc chương **Quan sát pipeline** của module **DATA_ENGINEERING**. Nội dung tập trung vào bốn tín hiệu có tác động trực tiếp đến niềm tin của consumer: **độ tươi (freshness), khối lượng (volume), schema và phân bố (distribution/drift)**. Các ví dụ áp dụng cho luồng batch/streaming, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và quy trình DataOps dùng dbt, Spark cùng các công cụ quan sát dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa metric có **cửa sổ thời gian, đơn vị, chiều phân nhóm và nguồn đo** rõ ràng cho từng tài sản dữ liệu.
2. Phân biệt job success, thời điểm cập nhật bảng, thời điểm nhận dữ liệu và thời điểm phát sinh sự kiện để đo freshness đúng ngữ nghĩa.
3. Đo volume theo bản ghi gốc, bản ghi phân biệt, bản ghi hợp lệ và các tầng bronze/silver/gold; so sánh với baseline theo lịch và mùa vụ.
4. Phát hiện thay đổi schema vật lý lẫn thay đổi hợp đồng/ngữ nghĩa, phân biệt thay đổi tương thích với breaking change.
5. Theo dõi phân bố của trường số và trường phân loại; diễn giải thay đổi theo segment, sai lệch thống kê và khả năng ảnh hưởng nghiệp vụ.
6. Tổ chức đo đạc, cảnh báo, triage, kiểm thử và khắc phục để chất lượng dữ liệu trở thành một phần của DataOps.

## 2. Quan sát pipeline khác quan sát hạ tầng ở đâu?

Một hệ thống observability có thể theo dõi nhiều lớp:

| Lớp quan sát | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| **Hạ tầng** | CPU, bộ nhớ, storage, network, OOM | Tài nguyên có đủ để chạy không? |
| **Thực thi** | Job status, run duration, retry, task failures | Pipeline có chạy đúng lịch và hoàn tất không? |
| **Di chuyển dữ liệu** | Records read/written, offset, processing latency | Dữ liệu có đi qua từng chặng không? |
| **Chất lượng và đặc tính dữ liệu** | Freshness, volume, schema, null rate, distribution | Dữ liệu đến nơi có còn phù hợp kỳ vọng không? |
| **Ảnh hưởng người dùng** | Dashboard thiếu ngày, API không có dữ liệu, mô hình dự đoán suy giảm | Consumer có bị ảnh hưởng không? |

Ví dụ: job sao chép thành công **0 bản ghi** có thể hợp lệ nếu ngày đó không phát sinh giao dịch, nhưng cũng có thể là lỗi connector. Trạng thái job không phân biệt được hai trường hợp; phải đặt số bản ghi cạnh **lịch phát sinh dự kiến, trạng thái nguồn, contract và downstream**.

### 2.1. Bốn chiều được kiểm tra riêng

| Chiều | Quan sát gì? | Lỗi thường phát hiện |
| --- | --- | --- |
| **Freshness** | Dữ liệu mới nhất cách thời điểm kỳ vọng bao lâu? | Dữ liệu không đến, job trễ, nguồn im lặng |
| **Volume** | Có bao nhiêu bản ghi/byte/định danh trong cùng phạm vi? | Thiếu dữ liệu, nhân đôi, mất partition, tăng lưu lượng bất thường |
| **Schema** | Cấu trúc và hợp đồng có còn tương thích? | Thiếu/đổi kiểu cột, đổi nullability, trường mới nhạy cảm |
| **Distribution** | Giá trị và tỷ trọng các nhóm có thay đổi? | Đơn vị tiền sai, thiên lệch nhóm, thay đổi hành vi/nguồn, lỗi mapping |

Không nên gom tất cả thành một chỉ số “data health 98%” mà không cho phép người vận hành xem từng tín hiệu, phạm vi và bằng chứng. Dữ liệu có volume bình thường vẫn có thể sai phân bố; schema ổn định vẫn có thể sai ý nghĩa.

## 3. Thiết kế phép đo: tài sản, thời gian và mức hạt

Trước khi viết query đo lường, xác định **monitor contract** cho mỗi data product:

1. **Asset:** bảng, view, partition, event topic, dataset BI hay file output nào được giám sát?
2. **Owner và consumer:** ai xử lý lỗi, ai bị ảnh hưởng và dùng dữ liệu khi nào?
3. **Kỳ vọng:** lịch phát sinh, cửa sổ nghiệp vụ, ngưỡng, chất lượng, schema/contract version.
4. **Clock:** timestamp phát sinh, timestamp gửi, timestamp ingestion, timestamp xử lý và thời điểm quan sát.
5. **Granularity:** toàn bảng, từng partition, tenant, region, currency, nguồn hay nhóm khách hàng?
6. **Điều kiện đóng cửa sổ:** sau khi kết thúc business interval bao lâu thì được coi dữ liệu đã đủ, có cho phép bản ghi đến muộn?
7. **Chính sách phản ứng:** cảnh báo ai, chặn publish hay chỉ ghi nhận xu hướng; cách điều chỉnh ngoại lệ/maintenance.

Một metric thiếu **đơn vị hoặc cửa sổ** rất dễ gây hiểu lầm. “Orders = 50.000” có thể nghĩa là 50.000 hàng trong bảng, 50.000 order_id phân biệt, 50.000 sự kiện của một ngày UTC hoặc 50.000 giao dịch của 15 phút. Bốn con số này không thể so sánh nếu không chuẩn hóa.

### 3.1. Event time và processing time

Với event streaming:

- **Event time (occurred_at):** thời điểm nghiệp vụ xảy ra ở nguồn.
- **Producer publish time:** thời điểm producer gửi sự kiện; có thể khác event time.
- **Ingestion time (ingested_at):** thời điểm hệ thống nhận hoặc ghi vào bronze.
- **Processing/publish time:** thời điểm xử lý/commit tại silver hoặc gold.
- **Observation time:** thời điểm collector lấy số liệu để đánh giá.

Với batch, có thêm **data interval** (khoảng dữ liệu được xử lý), **logical date**, **scheduled time**, **start/end run time** và **snapshot commit time**. Các timestamp nên có timezone rõ ràng, chuẩn hóa khi tính toán và xử lý đồng hồ sai lệch giữa hệ thống.

## 4. Đo độ tươi (freshness)

**Freshness** là khoảng cách từ thông tin mới nhất **mà một tài sản thực sự có thể phục vụ** tới mốc quan sát hoặc mốc nghiệp vụ yêu cầu. Cách đo cụ thể phụ thuộc loại luồng.

### 4.1. Một số công thức và ý nghĩa

Giả sử \(t_{obs}\) là thời điểm quan sát, \(t_{event,max}\) là event time mới nhất trong dữ liệu đã có:

\[
\operatorname{EventFreshnessLag} = t_{obs} - t_{event,max}
\]

Nếu \(t_{commit,max}\) là thời điểm commit gần nhất của tài sản:

\[
\operatorname{UpdateLag} = t_{obs} - t_{commit,max}
\]

Nếu \(t_{ingest}\) và \(t_{event}\) thuộc **cùng một bản ghi**:

\[
\operatorname{IngestionDelay} = t_{ingest} - t_{event}
\]

Các công thức đo **những hiện tượng khác nhau**:

| Metric | Phát hiện tốt | Không chứng minh được |
| --- | --- | --- |
| **Event freshness lag** | Có dữ liệu nghiệp vụ gần thời điểm hiện tại chưa? | Mọi sự kiện trong khoảng đều đã đến |
| **Last commit/update lag** | Bảng có được cập nhật gần đây không? | Nội dung bảng mới hay đúng |
| **Ingestion delay** | Mất bao lâu từ khi xảy ra đến khi được nhận? | Dữ liệu đã qua biến đổi và sẵn sàng ở gold |
| **Publish latency** | Mất bao lâu để dữ liệu từ nguồn tới sản phẩm tiêu thụ? | Dữ liệu có đầy đủ/không trùng |
| **Batch completion delay** | Job hoàn tất lệch bao lâu so với deadline? | Bảng chứa đủ partition đúng kỳ |

Nếu \(t_{event,max}\) nằm trong tương lai so với \(t_{obs}\), metric có thể âm. Điều này thường báo **clock skew**, giá trị timestamp sai hoặc event có thời điểm lập lịch tương lai. Không tự động đưa âm về 0 và tuyên bố dữ liệu rất tươi; cần kiểm tra đồng hồ và ngữ nghĩa trường.

### 4.2. Ví dụ có ba tầng dữ liệu

Tại **10:30 UTC**, hệ thống quan sát:

| Tài sản | Event time mới nhất nhìn thấy | Event freshness lag |
| --- | --- | --- |
| Nguồn ứng dụng | 10:22 UTC | 8 phút |
| Bronze | 10:05 UTC | 25 phút |
| Silver | 09:52 UTC | 38 phút |

Nếu SLA giả định yêu cầu độ trễ event freshness tại **silver không quá 15 phút**, silver đang **vi phạm 23 phút so với ngưỡng** (38 − 15), trong khi nguồn còn phát sinh dữ liệu mới. Chênh lệch này gợi ý phải kiểm tra đường ingestion và xử lý bronze → silver; chỉ nhìn lần commit gần nhất của silver sẽ không đủ để kết luận.

Không nên lấy **max timestamp của nguồn** trừ **max timestamp của đích** rồi gọi đó là thời gian xử lý chính xác của từng sự kiện. Đây là **khoảng chênh đầu mút** giữa hai tập bản ghi, không phải độ trễ trên các event đã khớp ID. Để tính latency thực, so timestamp của **cùng event hoặc cùng batch** qua các chặng.

### 4.3. Freshness cho batch

Một bảng **sales_daily** có thể có max order_time là 23:59 của ngày hôm trước và vẫn đạt SLA nếu được công bố trước 07:00 sáng hôm nay. Hãy ghi **kỳ dữ liệu kỳ vọng** và **deadline publish**, thay vì bắt mọi bảng có event time gần với đồng hồ hiện tại.

Ví dụ mô tả:

~~~yaml
freshness_expectation:
  asset: gold.sales_daily
  business_timezone: Asia/Ho_Chi_Minh
  expected_interval: previous_business_day
  publish_deadline_local: "07:00"
  required_status: validated_and_published
  on_miss: notify_data_product_owner
~~~

Đây là cấu hình **minh họa**, không phải cú pháp của bộ điều phối cụ thể. Nếu một ngày không có giao dịch, vẫn phải có tín hiệu **empty interval được xác nhận hợp lệ** hay **partition rỗng có chủ đích**, tránh nhầm “không dữ liệu” với “chưa chạy”.

### 4.4. Streaming: watermark và dữ liệu đến muộn

**Watermark** thường hỗ trợ giới hạn trạng thái và cách xử lý event trễ trong một phép tính streaming có trạng thái; nó **không tự bảo đảm** rằng mọi sự kiện đến trước watermark đều đã hiện diện đầy đủ trên từng sink. Khi tính metric, cần xác định dữ liệu muộn sẽ **cập nhật lại cửa sổ** hay bị loại/cách ly theo policy.

Đối với cửa sổ chưa đóng, volume và phân bố có thể thay đổi bình thường khi sự kiện tiếp tục đến. Vì vậy, đặt cảnh báo freshness theo trạng thái **open/closed window**, quy tắc late arrival, idle source và SLA đã thỏa thuận.

## 5. Đo khối lượng dữ liệu (volume)

Volume có thể là **số dòng**, **số sự kiện**, **số khóa nghiệp vụ phân biệt**, **byte**, **số file**, **số partition**, hoặc **số bản ghi hợp lệ**. Cần nói rõ metric đang dùng.

### 5.1. Phân rã số lượng qua pipeline

Giả sử hệ thống nhận sự kiện đơn hàng:

~~~text
Producer sent
    → Ingested vào bronze
    → Parsed / validated
        ├── Accepted → silver
        └── Rejected → quarantine / DLQ
    → Deduplicated / aggregated → gold
~~~

Các số nên quan sát độc lập:

| Metric | Ý nghĩa | Lỗi dễ phát hiện |
| --- | --- | --- |
| **source_emitted_events** | Số sự kiện được producer xác nhận phát | Nguồn im lặng, thay đổi lưu lượng |
| **bronze_ingested_events** | Số sự kiện nhận và ghi được ở landing | Mất/đọng ingestion, duplicate khi retry |
| **valid_events** | Số sự kiện đạt validator theo version chính sách | Tăng dữ liệu lỗi, dữ liệu không đủ điều kiện |
| **quarantined_events** | Số sự kiện bị tách theo rule | Vi phạm contract, tăng backlog |
| **distinct_event_ids** | Số định danh sự kiện phân biệt | Duplicate, retry không idempotent |
| **silver_published_rows** | Số bản ghi silver thực sự được commit | Publish thất bại, lọc sai |
| **gold_business_entities** | Số khóa đơn hoặc nhóm thống kê sau biến đổi | Sai mức hạt, JOIN nhân bản hoặc mất bản ghi |

Không áp đẳng thức số học tùy tiện giữa các tầng. Nếu silver hợp nhất nhiều sự kiện thành một trạng thái đơn hàng, số dòng silver **được thiết kế nhỏ hơn** số sự kiện nguồn. Cần có hợp đồng về phép biến đổi/mức hạt mới dùng số lượng để đối soát.

### 5.2. So với baseline tương đồng

Với \(V_{current}\) và \(V_{baseline} > 0\):

\[
\operatorname{VolumeChangeRate}
= \frac{V_{current} - V_{baseline}}{V_{baseline}} \times 100\%
\]

Ví dụ số đơn hàng trong một cửa sổ 09:00–10:00 của bốn tuần trước, cùng thứ và timezone, lần lượt là **96.000, 100.000, 104.000, 100.000**. Trung bình tham chiếu:

\[
\frac{96.000+100.000+104.000+100.000}{4}=100.000
\]

Nếu cửa sổ tương đương hiện tại có **72.000** bản ghi phân biệt đã xuất bản, chênh lệch:

\[
\frac{72.000-100.000}{100.000} \times 100\% = -28\%
\]

Nếu chính sách giả định chấp nhận độ lệch trong **±20%** khi cửa sổ đã đóng, 72.000 nằm ngoài dải **80.000–120.000**. Đây là **tín hiệu điều tra**, chưa chứng minh bị mất 28.000 bản ghi: có thể do giảm giao dịch thực, ingestion trễ, thay đổi lọc, sự kiện duplicate được loại khác kỳ, hoặc nguồn chưa hoàn tất.

### 5.3. Baseline không được bất biến theo mọi ngày

- **Giờ, ngày trong tuần, tháng, lễ/tết, chiến dịch:** dữ liệu giao dịch có mùa vụ; so thứ Hai với Chủ nhật có thể báo động giả.
- **Tăng trưởng dài hạn:** baseline cố định quá lâu có thể không còn phản ánh quy mô hiện tại.
- **Cold start:** dataset mới không đủ lịch sử; dùng contract tối thiểu, kỳ vọng producer hoặc ngưỡng thận trọng với trạng thái chưa đủ bằng chứng.
- **Low-volume:** nguồn ít sự kiện có biến động tương đối lớn dù thay đổi tuyệt đối nhỏ; kết hợp ngưỡng tuyệt đối và tương đối.
- **Segment:** tổng thể ổn định vẫn có thể che một region hoặc tenant bị mất hoàn toàn.
- **Phần dữ liệu chưa hoàn tất:** không so volume sau 10 phút của cửa sổ đang mở với volume cả một giờ đã đóng.

Phân biệt **baseline do người sở hữu xác nhận** và **baseline thống kê**. Có thể dùng median, phân vị, dải dự báo hoặc mô hình mùa vụ thay trung bình số học; lựa chọn phụ thuộc lượng dữ liệu và chi phí cảnh báo sai. Với cửa sổ lịch sử chứa sự cố, cần đánh dấu hoặc loại theo quy trình đã duyệt để tránh “học” lỗi thành bình thường.

### 5.4. Không bỏ qua số 0 và mẫu số

Nếu baseline = 0, phần trăm thay đổi không được xác định theo công thức trên. Cần rule cho **expected empty**, **unexpected nonzero** hoặc ngưỡng đếm tuyệt đối. Không hiển thị \(-100\%\) khi bộ monitor không thu được số liệu: **missing metric**, **zero records** và **metric query failed** là ba trạng thái khác nhau.

## 6. Quan sát thay đổi schema

**Schema monitoring** so cấu trúc thực tế hoặc cấu trúc sự kiện với **phiên bản hợp đồng đang có hiệu lực**. Một schema diff không tự động là vi phạm: cần xét quy tắc tương thích của nguồn, bộ mã hóa/giải mã, kho đích và consumer.

### 6.1. Những thuộc tính nên đo

| Thuộc tính | Tín hiệu | Hành động có thể cần |
| --- | --- | --- |
| **Column/field presence** | Thiếu hoặc xuất hiện trường mới | Review contract, kiểm tra downstream |
| **Data type** | long → string, timestamp → text | Xác minh parser, phép cast và tính toán |
| **Nullability/requiredness** | Trường bắt buộc chuyển NULL, hoặc ngược lại | Kiểm tra dữ liệu và khả năng đọc version cũ |
| **Nested schema/array shape** | Trường con đổi kiểu, mảng đổi đối tượng | Test serializer/decoder và transform |
| **Constraint/allowed values** | Enum xuất hiện giá trị chưa được hỗ trợ | Kiểm tra nghiệp vụ và consumer exhaustive match |
| **Column semantics** | Cùng tên/kiểu nhưng đổi đơn vị, timezone, ý nghĩa | Data contract review và test giá trị |
| **Classification** | Trường mới chứa dữ liệu cá nhân hoặc bí mật | Giới hạn quyền, chặn export, review owner |
| **Registry subject/version** | Producer phát schema ID ngoài dải hỗ trợ | Chặn/cách ly hoặc triển khai reader tương thích |

Thay đổi schema quan trọng trong cả **batch** lẫn **streaming**. Một CSV batch được thêm cột và đổi thứ tự có thể khiến parser theo vị trí đọc sai nhưng vẫn không lỗi. Một stream có schema ID mới có thể làm consumer cũ crash hoặc tệ hơn tự ép kiểu không chính xác.

### 6.2. Phân loại thay đổi theo tác động

| Thay đổi | Đánh giá sơ bộ | Cần kiểm thử |
| --- | --- | --- |
| Thêm trường tùy chọn **coupon_code** | Có thể tương thích | Reader cũ bỏ qua trường lạ và reader mới đọc được message cũ? |
| Xóa trường **order_id** bắt buộc | Nguy cơ breaking cao | JOIN, unique key, contract và consumer |
| **amount_minor: long → string** | Nguy cơ breaking cao | Parser, cast, dữ liệu cũ, phép cộng tiền |
| Giữ kiểu long nhưng đổi nghĩa đơn vị tiền | Breaking về ngữ nghĩa | Đối soát tổng tiền, contract nghiệp vụ, owner xác nhận |
| Thêm trường chứa số giấy tờ vào payload | Rủi ro riêng tư và chia sẻ | Phân loại PII, quyền, retention, output downstream |

**Backward/forward compatibility** phải được định nghĩa tương ứng với reader và writer của định dạng cụ thể. Với thay đổi lớn, kiểm tra bốn tổ hợp **reader cũ/mới × dữ liệu writer cũ/mới** khi hệ thống cần hỗ trợ cùng tồn tại. Không giả định “thêm trường optional luôn an toàn”.

### 6.3. Khi nào cảnh báo, khi nào chặn?

Một bộ kiểm soát minh họa:

1. **Critical:** trường khóa bị xóa, type không thể parse hoặc phát hiện dữ liệu nhạy cảm không được phép → cách ly/chặn publish và báo owner.
2. **High:** enum/semantics không tương thích với consumer quan trọng → giữ release hoặc định tuyến sang version phù hợp.
3. **Review:** trường tùy chọn mới, chưa biết mục đích → giữ vùng hạn chế cho đến khi xác minh; không tự mở quyền.
4. **Informational:** thay đổi được phê duyệt, tương thích và đã cập nhật registry → ghi dấu version, theo dõi rollout.

Giữ **schema fingerprint, contract version, registry ID, commit/deploy revision, first_seen, last_seen, danh sách consumer theo lineage**. Không cần đưa bản ghi khách hàng thô vào alert để chứng minh có trường mới.

## 7. Đo thay đổi phân bố (distribution drift)

**Distribution drift** là sự khác biệt giữa phân bố giá trị của một trường/nhóm trường ở cửa sổ hiện tại và tập tham chiếu. Drift **không đồng nghĩa lỗi**; nó có thể phản ánh biến động thị trường, chiến dịch hợp lệ, thay đổi sản phẩm hoặc thay đổi nhóm người dùng. Cần giải thích bằng bối cảnh và chỉ số nghiệp vụ.

### 7.1. Tín hiệu theo loại dữ liệu

| Kiểu dữ liệu | Metric hữu ích | Ví dụ |
| --- | --- | --- |
| **Số liên tục** | Mean, median, p50/p95/p99, min/max, standard deviation, histogram, outlier rate | Số tiền đơn hàng tăng gấp 100 lần do đổi đơn vị |
| **Phân loại** | Tỷ trọng từng giá trị, giá trị mới, entropy, cardinality | Tỷ lệ currency=USD từ 20% lên 60% |
| **Định danh** | Distinct count, duplicate rate, tần suất giá trị phổ biến | Một device ID chiếm phần lớn sự kiện |
| **Timestamp** | Khoảng cách event-ingest, tỷ lệ event đến muộn, phân bố theo giờ | Lệch timezone khiến đơn dồn sang giờ 0 |
| **Text/JSON** | Độ dài, null/blank, trường con, tỷ lệ parse, đặc trưng an toàn | Ghi chú trống hoặc payload đổi cấu trúc |
| **Dữ liệu nhiều chiều** | Phân bố theo region/channel/device, quan hệ giữa trường | Tổng số đơn ổn nhưng một region giảm mạnh |

**Null rate** và **validity rate** cần được theo dõi riêng. Nếu loại bỏ NULL trước khi tính histogram mà không báo tỷ lệ NULL tăng mạnh, biểu đồ có thể trông ổn trong khi nhiều dữ liệu bị mất.

### 7.2. Histogram và độ lệch tỷ trọng

Giả sử phân bố số tiền đơn hàng được chia theo ba khoảng cố định:

| Nhóm amount_minor | Baseline | Cửa sổ hiện tại | Chênh lệch |
| --- | ---: | ---: | ---: |
| Dưới 100.000 | 50% | 30% | −20 điểm phần trăm |
| Từ 100.000 đến dưới 500.000 | 30% | 30% | 0 |
| Từ 500.000 trở lên | 20% | 40% | +20 điểm phần trăm |

Tỷ trọng đơn lớn tăng gấp đôi từ 20% lên 40%. Có thể do chiến dịch bán hàng giá trị cao, thiếu đơn nhỏ, lỗi lọc, hoặc số tiền đã đổi đơn vị. Cần kiểm tra theo **currency, region, channel, producer version** trước khi kết luận nguyên nhân.

Một độ đo tổng quát đơn giản là **total variation distance (TVD)** của hai phân bố phân loại cùng các nhóm:

\[
\operatorname{TVD}(p,q)=\frac{1}{2}\sum_{i=1}^{k}|p_i-q_i|
\]

Với ba nhóm trên, TVD = \((0{,}20 + 0 + 0{,}20)/2 = 0{,}20\). Con số nghĩa là hai vector tỷ trọng khác nhau với TVD 0,20; **không có ngưỡng TVD phổ quát** để kết luận lỗi. Chọn ngưỡng sau khi xem lịch sử cùng kỳ và rủi ro nghiệp vụ.

### 7.3. PSI và kiểm định thống kê

**Population Stability Index (PSI)** là một chỉ số thường dùng cho phân bố sau khi chia nhóm. Với tỷ trọng baseline \(p_i\) và hiện tại \(q_i\) đều lớn hơn 0:

\[
\operatorname{PSI}(p,q)=\sum_{i=1}^{k}(q_i-p_i)\ln\left(\frac{q_i}{p_i}\right)
\]

Trong ví dụ ba nhóm, PSI xấp xỉ **0,241**. PSI phụ thuộc cách chia bin, dữ liệu khuyết và cỡ mẫu. Nếu một nhóm có tỷ trọng bằng 0, cần quy tắc smoothing hoặc cách xử lý riêng, không tính log(0) trực tiếp. Các mốc PSI lưu truyền trên Internet chỉ là **heuristic theo ngữ cảnh**; không nên coi một mốc cố định là luật chung cho mọi data product.

Các lựa chọn khác gồm **KS statistic** với phân bố số một chiều, **Jensen–Shannon divergence** với phân bố xác suất, khoảng cách giữa quantile, tỷ lệ outlier và kiểm định thay đổi categorical. Với tập rất lớn, một thay đổi rất nhỏ vẫn có thể “có ý nghĩa thống kê” nhưng không đáng báo động nghiệp vụ; với tập quá nhỏ, kiểm định có thể thiếu sức mạnh. Nên kết hợp **độ lớn thay đổi, số quan sát, tính ổn định theo thời gian và tác động consumer**.

### 7.4. Data drift khác concept drift

**Data drift** nói về phân bố dữ liệu đầu vào/thống kê quan sát được. **Concept drift** thường nói về thay đổi quan hệ giữa đầu vào và biến mục tiêu của mô hình dự đoán. Một histogram amount thay đổi không đủ để khẳng định mô hình ML đã bị concept drift; cần ground truth, metric hiệu năng theo thời gian và đánh giá riêng.

Phân tích drift cũng phải tránh nhầm **selection bias** do pipeline: nếu silver loại nhiều bản ghi hợp lệ hoặc để sót một nhóm, phân bố silver thay đổi dù phân bố nguồn vẫn ổn. Đối chiếu các tầng qua lineage giúp khoanh vùng.

## 8. Ghi metric thành dữ liệu có quản trị

Một hệ thống quan sát hữu ích cần lưu kết quả đo với đủ ngữ cảnh để **so sánh, tái hiện và kiểm toán**. Các trường gợi ý:

| Trường | Vai trò |
| --- | --- |
| **metric_name, metric_value, unit** | Tên/giá trị/đơn vị được định nghĩa rõ |
| **asset_id, environment, owner** | Tài sản và nhóm xử lý |
| **window_start, window_end, time_basis** | Cửa sổ và loại timestamp được dùng |
| **measured_at, data_as_of** | Khi nào đo và dữ liệu phản ánh đến thời điểm nào |
| **dimensions** | Segment như region, currency, tenant, producer |
| **contract_version, schema_fingerprint** | Định nghĩa dữ liệu đang áp dụng |
| **pipeline_run_id, artifact_digest** | Phiên chạy và mã đã tạo đầu ra |
| **baseline_ref, rule_version** | Tập tham chiếu và quy tắc đối chiếu |
| **status, evidence_ref** | PASS/WARN/FAIL/UNKNOWN và bằng chứng kiểm chứng |

Ví dụ **schema minh họa độc lập công cụ**:

~~~yaml
observation:
  metric_name: distinct_orders
  asset_id: lakehouse.silver.orders
  environment: prod
  unit: records
  window_start: "2026-12-16T09:00:00Z"
  window_end: "2026-12-16T10:00:00Z"
  time_basis: event_time_utc
  measured_at: "2026-12-16T10:30:00Z"
  window_state: closed_after_allowed_lateness
  dimensions:
    currency: ALL
  value: 72000
  baseline_ref: comparable-weekdays-same-hour-v3
  baseline_value: 100000
  lower_bound: 80000
  upper_bound: 120000
  contract_version: orders.created-1.4.0
  pipeline_run_id: orders-20261216-1000
  status: FAIL
  evidence_ref: "restricted-report://orders/volume-20261216-1000"
~~~

Đây là số liệu **giả định cho học tập**, không phải kết quả đo production. Không lưu giá trị PII, bí mật hoặc raw payload trong metric label. Với label có giá trị cardinality quá cao như **customer_id** hay **event_id**, có thể làm hệ quan sát tốn kém và vô tình công khai định danh. Lưu tham chiếu tại kho có kiểm soát quyền, còn nhãn chỉ dùng các chiều số lượng giới hạn.

## 9. Thu thập metric trong dbt, Spark và orchestration

### 9.1. Ví dụ SQL: đếm và đo phân bố theo cửa sổ

Giả sử bảng **bronze.orders** chứa **event_id, occurred_at, amount_minor, currency**. Truy vấn minh họa dưới dùng một cửa sổ UTC đã được thống nhất, đếm số hàng, số định danh phân biệt, bản ghi thiếu khóa và tỷ trọng nhóm số tiền:

~~~sql
WITH scoped AS (
    SELECT event_id, amount_minor, currency
    FROM bronze.orders
    WHERE occurred_at >= TIMESTAMP '2026-12-16 09:00:00'
      AND occurred_at <  TIMESTAMP '2026-12-16 10:00:00'
),
summary AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(DISTINCT event_id) AS distinct_event_ids,
        SUM(CASE WHEN event_id IS NULL THEN 1 ELSE 0 END) AS null_event_ids,
        SUM(CASE WHEN amount_minor IS NULL THEN 1 ELSE 0 END) AS null_amount,
        SUM(CASE WHEN amount_minor >= 500000 THEN 1 ELSE 0 END) AS high_amount_rows
    FROM scoped
)
SELECT
    rows_total,
    distinct_event_ids,
    null_event_ids,
    null_amount,
    high_amount_rows,
    CASE WHEN rows_total > 0
         THEN CAST(high_amount_rows AS DOUBLE) / rows_total
         ELSE NULL
    END AS high_amount_share
FROM summary;
~~~

**Lưu ý kỹ thuật:** ký pháp timestamp, phép cast, timezone và tên hàm khác nhau giữa các SQL engine; phải xác định session timezone là UTC hoặc dùng timestamp có timezone theo engine. **COUNT(DISTINCT event_id)** thường bỏ qua NULL và có thể tốn tài nguyên lớn. Mức **high_amount_share** ở đây có mẫu số gồm cả hàng có amount NULL; nếu tổ chức muốn tỷ lệ trên số hàng có amount hợp lệ, phải dùng mẫu số khác và công bố rõ.

Truy vấn trên chỉ đo theo **occurred_at**: nếu sự kiện đến muộn sau thời điểm đo, volume cửa sổ có thể thay đổi. Hệ thống nên ghi **measured_at, allowed_lateness và snapshot/version đã đọc** để tránh so những kết quả lấy ở hai thời điểm không tương đương.

### 9.2. Spark: tổng hợp metric theo data interval

Ví dụ PySpark dưới dùng DataFrame đã parse và kiểm tra sự tồn tại/kiểu của các cột. Đặt timezone của Spark session và khoảng thời gian UTC rõ ràng ở bước cấu hình:

~~~python
from pyspark.sql import functions as F

spark.conf.set("spark.sql.session.timeZone", "UTC")

orders = spark.table("bronze.orders")
window = orders.where(
    (F.col("occurred_at") >= F.lit("2026-12-16T09:00:00Z").cast("timestamp"))
    & (F.col("occurred_at") < F.lit("2026-12-16T10:00:00Z").cast("timestamp"))
)

metrics = window.agg(
    F.count("*").alias("rows_total"),
    F.countDistinct("event_id").alias("distinct_event_ids"),
    F.sum(F.col("event_id").isNull().cast("long")).alias("null_event_ids"),
    F.sum(F.col("amount_minor").isNull().cast("long")).alias("null_amount"),
    F.sum((F.col("amount_minor") >= 500000).cast("long")).alias("high_amount_rows"),
    F.max("occurred_at").alias("max_event_time"),
    F.expr("percentile_approx(amount_minor, 0.95)").alias("amount_p95_approx"),
)

# Ghi vào bảng quan sát có asset_id, interval, measured_at,
# run_id, contract_version và rule_version cùng kết quả.
~~~

Khi cột chỉ chứa NULL, kết quả **SUM** có thể là NULL tùy biểu thức và engine; nên chuẩn hóa trong bước lưu metric. **percentile_approx** là phân vị xấp xỉ, không nên trình bày là giá trị chính xác tuyệt đối. Với bảng lớn, **COUNT(DISTINCT)** có thể cần tài nguyên đáng kể; nếu dùng **approx_count_distinct**, phải đặt tên metric biểu thị ước lượng và không so như thể đếm chính xác.

Trong streaming, việc gọi **count** trên toàn bộ luồng vô hạn không phù hợp. Dùng micro-batch, window aggregation, metric từ input/output rate, state và sink phù hợp; liên kết với checkpoint và offset. Khi replay hoặc retry, phải chống đếm lặp cùng event và phân biệt metric **events observed** với **business events unique**.

### 9.3. dbt: source freshness và data tests

Ví dụ YAML cho một nguồn dbt, cần điều chỉnh theo **phiên bản dbt và adapter** đang dùng:

~~~yaml
version: 2

sources:
  - name: orders_ingest
    schema: bronze
    tables:
      - name: orders
        loaded_at_field: ingested_at
        freshness:
          warn_after: {count: 15, period: minute}
          error_after: {count: 30, period: minute}
        columns:
          - name: event_id
            data_tests:
              - not_null
~~~

Kiểm tra kiểu **dbt source freshness** có thể dựa vào timestamp nạp hoặc cơ chế metadata được hỗ trợ ở phiên bản sử dụng. Nó trả lời **nguồn có nhận dữ liệu mới không**, không tự chứng minh **event time còn tươi, volume đầy đủ hoặc distribution ổn định**. Các bài **data tests** kiểm tra ràng buộc đã định nghĩa, nhưng nếu không chạy đúng lịch và không chặn publish khi lỗi, consumer vẫn có thể đọc dữ liệu sai.

Đối với dbt model trong gold, nên kết hợp **schema/contract tests**, freshness của source, số lượng và kiểm tra business distribution trước khi promote dữ liệu đã xây dựng. Kết quả test cần gắn **model version, run ID, thời điểm và data interval**.

### 9.4. Orchestrator và đường dây metric

Orchestrator nên lưu mối liên hệ:

~~~text
Source / connector metrics
    → Ingestion lag và volume
    → Bronze profiling và schema check
    → Silver validation, distribution, duplicates
    → Gold quality gate và freshness SLA
    → Publish/BI/API và cảnh báo consumer
    → Incident, lineage, kết quả sửa/backfill
~~~

Mỗi task cần ghi **input/output asset, run ID, data interval, artifact/config version, status và metric reference**. **Task A chạy trước task B** chỉ chứng minh dependency điều phối; không chứng minh dữ liệu A thực sự là đầu vào của B. Phải có bằng chứng lineage/read-write để xác định tác động.

## 10. Cảnh báo hữu ích và hạn chế báo động giả

Một monitor hiệu quả phải phân biệt **đáng chú ý**, **cần hành động** và **cần chặn publish**. Quy tắc cảnh báo có thể xét ba chiều: mức nghiêm trọng, độ tin cậy của phép đo và ảnh hưởng consumer.

| Mức | Ví dụ tín hiệu | Hành động |
| --- | --- | --- |
| **Critical** | Schema phá khóa nghiệp vụ, PII xuất sai nơi, gold không đạt contract tài chính | Chặn publish/egress theo chính sách, page on-call, thông báo owner |
| **High** | Freshness vi phạm SLA phục vụ, volume thiếu lớn trên cửa sổ đã đóng | Mở incident và điều tra theo lineage; giữ dữ liệu candidate nếu cần |
| **Warning** | Drift mức vừa, tăng tỷ lệ NULL trong một nhóm chưa trọng yếu | Ghi nhận xu hướng, tạo ticket/đánh giá owner |
| **Informational** | Schema mở rộng đã phê duyệt, chiến dịch làm volume tăng dự kiến | Ghi annotation, cập nhật baseline có kiểm soát |

### 10.1. Những quy tắc giảm nhiễu

- **Chỉ đánh giá cửa sổ đủ điều kiện:** cửa sổ chưa đóng, đang backfill hoặc maintenance nên có trạng thái riêng.
- **Liên kết với SLO:** không báo critical cho mọi dao động nhỏ; ưu tiên metric ảnh hưởng sản phẩm dữ liệu quan trọng.
- **Nhóm theo nguyên nhân:** một nguồn ngừng phát có thể làm 20 bảng downstream hết tươi; cần một incident chính và danh sách tác động thay vì 20 trang cảnh báo độc lập.
- **Dùng hysteresis/persistence có kiểm soát:** với drift nhẹ có thể yêu cầu 2–3 cửa sổ liên tiếp; với lộ PII hoặc schema phá vỡ cần chặn ngay theo policy.
- **Gắn deploy annotation:** thay đổi code, schema, cấu hình hoặc campaign có thể giải thích điểm bất thường.
- **Theo dõi missing telemetry:** monitor không chạy/đẩy metric thất bại phải tạo trạng thái **UNKNOWN**, không mặc định dữ liệu đạt.
- **Có owner và runbook:** cảnh báo phải chỉ ra asset, rule, observed/expected, cửa sổ, mức ảnh hưởng, bằng chứng và người chịu trách nhiệm.

Không nên dùng số liệu thô chứa PII làm nhãn metric, mẫu alert hoặc nội dung ticket. Khi cần điều tra bản ghi, dùng tham chiếu tới vùng dữ liệu/quarantine có kiểm soát quyền.

### 10.2. Từ ngưỡng kỹ thuật tới mục tiêu dịch vụ dữ liệu

Một data product gold phục vụ báo cáo 07:00 có thể đặt:

~~~yaml
data_product_slo:
  asset: gold.sales_daily
  owner: finance-analytics
  business_timezone: Asia/Ho_Chi_Minh
  freshness:
    expected_data_interval: previous_business_day
    published_by_local: "07:00"
  volume:
    baseline: comparable_days_and_calendar_events
    alert_on_out_of_band: true
  schema:
    contract_ref: sales_daily_contract_v3
    reject_breaking_change: true
  distribution:
    dimensions: [currency, sales_channel]
    monitor: [null_rate, amount_p95, amount_bucket_share]
  on_critical_failure: hold_publish_and_notify
~~~

Đây là **cấu hình minh họa**, không có hiệu lực tự động trong hệ thống thật. Owner phải xác nhận độ trễ cho phép, điều kiện đủ dữ liệu, ngưỡng nghiệp vụ và thời điểm consumer cần báo cáo. Một báo cáo được xuất đúng 07:00 nhưng thiếu 30% đơn hàng không thể được coi là đáp ứng toàn bộ chất lượng dịch vụ.

## 11. Quy trình điều tra khi nhiều tín hiệu bất thường

Nếu đồng thời thấy freshness kém, volume giảm và distribution thay đổi, không nên sửa ngưỡng cho xanh dashboard. Một trình tự triage phù hợp:

1. **Xác minh phép đo:** monitor có chạy không, timestamp/timezone đúng không, cửa sổ đã đóng chưa, baseline có cùng segment/kỳ không?
2. **Khoanh vùng tác sản và đường đi:** xem source → ingestion → bronze → silver → gold → consumer, phân biệt bản ghi chưa đến với bản ghi bị loại.
3. **Đối soát số lượng qua từng chặng:** dùng cùng event ID, phiên bản, cửa sổ, điều kiện dedup và quy tắc lọc. Tìm chặng bắt đầu lệch.
4. **Kiểm tra thay đổi gần đây:** source schema, contract, code, config, checkpoint, cluster, workflow, external API, chiến dịch.
5. **Kiểm tra phân bố trước và sau transform:** drift đã xuất hiện ở nguồn hay chỉ xuất hiện ở silver do parser/filter?
6. **Ước lượng ảnh hưởng:** partition, báo cáo, ML feature, API, export, vùng dữ liệu nhạy cảm và những consumer đã nhận dữ liệu.
7. **Contain:** tùy mức độ, giữ publish, phục vụ snapshot đã kiểm chứng gần nhất với nhãn độ cũ, cách ly dữ liệu hoặc báo consumer.
8. **Khắc phục có kiểm chứng:** sửa nguồn/pipeline, replay/backfill idempotent, đối soát số lượng và phân bố, chạy test rồi mở lại publish.

### 11.1. Sơ đồ quyết định chẩn đoán

~~~mermaid
flowchart TD
    A[Monitor phát hiện bất thường] --> B{Metric hợp lệ, cửa sổ đóng?}
    B -- Không --> C[Sửa phép đo / chờ cửa sổ đủ điều kiện]
    B -- Có --> D[So nguồn, bronze, silver, gold]
    D --> E{Nguồn cũng thay đổi?}
    E -- Có --> F[Kiểm tra nghiệp vụ, producer, contract]
    E -- Không --> G[Kiểm tra ingestion, parser, transform, config]
    F --> H{Consumer có thể bị ảnh hưởng?}
    G --> H
    H -- Có --> I[Giữ publish / thông báo owner]
    H -- Chưa rõ --> J[Tiếp tục điều tra và đánh dấu UNKNOWN]
    I --> K[Sửa, replay/backfill, kiểm tra lại]
    J --> K
    K --> L[Đối soát và đóng incident]
~~~

**Mối quan hệ gợi ý, không phải kết luận tự động:** nếu bronze còn tươi mà silver trễ, hãy kiểm tra biến đổi/commit silver. Nếu tất cả tầng cùng trễ và nguồn cũng trễ, hãy kiểm tra producer và lịch phát sinh. Nếu số dòng ổn nhưng phân bố đổi mạnh chỉ sau một phép join, hãy xem điều kiện join, tính duy nhất và kiểu dữ liệu.

## 12. Bài thực hành: chẩn đoán một pipeline đơn hàng

**Bối cảnh giả định:** Hệ thống thương mại điện tử sử dụng pipeline **source → bronze → silver → gold** cho dữ liệu đơn hàng. Mọi phép đo dưới đây dùng **UTC**. Nhóm vận hành đánh giá một cửa sổ **09:00–10:00 ngày 16/12/2026**, đã qua thời gian chờ dữ liệu trễ theo hợp đồng và được coi là **đã đóng** tại 10:30. Trong ví dụ, số lượng đều là **event_id phân biệt sau quy tắc dedup đã thống nhất**, có thể đối soát trên cùng phạm vi. Producer có báo cáo số sự kiện độc lập với collector.

Mức yêu cầu minh họa:

- Freshness của tài sản **silver.orders** phải có **event time mới nhất không cũ hơn 15 phút** so với thời điểm quan sát.
- Volume của **silver** trong cửa sổ đã đóng cần nằm trong **±20%** của baseline tương đồng.
- Trường **amount_minor** phải giữ kiểu **long**, không NULL và đơn vị là **đơn vị nhỏ nhất của tiền tệ**.
- Nếu schema phá vỡ hoặc volume không đạt, **giữ publish gold** cho cửa sổ liên quan trong khi triage.

### Dữ kiện A: freshness lúc 10:30 UTC

| Tài sản | Event time mới nhất đang có | Lần cập nhật/commit |
| --- | --- | --- |
| Producer | 10:22 | 10:23 |
| Bronze | 10:05 | 10:28 |
| Silver | 09:52 | 10:27 |

### Dữ kiện B: volume của cửa sổ 09:00–10:00 UTC

| Chặng | Số event_id phân biệt |
| --- | ---: |
| Producer xác nhận phát | 90.000 |
| Bronze đã nhận | 88.000 |
| Silver đã nhận hợp lệ | 72.000 |
| Quarantine từ bronze | 16.000 |

Giả sử mọi bản ghi bronze được validator đưa vào **đúng một** trong hai nhóm silver hợp lệ hoặc quarantine: **72.000 + 16.000 = 88.000**. Mức baseline của silver ở cùng thứ và cùng giờ của bốn tuần đối chiếu là **96.000, 100.000, 104.000, 100.000** event_id phân biệt. Chưa có bằng chứng 2.000 sự kiện chưa thấy ở bronze đã mất vĩnh viễn; chúng có thể đang trễ hoặc chưa được commit.

### Dữ kiện C: schema và phân bố

Trong cùng cửa sổ, producer triển khai một phiên bản mới có trường **coupon_code** tùy chọn; đồng thời một nhóm sự kiện có **amount_minor** được gửi dạng **string** thay vì long. Collector báo schema ID mới và các lỗi parse amount. Nhóm vận hành chưa có phê duyệt đổi kiểu hoặc đổi đơn vị.

Phân bố các bản ghi **có amount parse hợp lệ** ở silver được chia theo ba khoảng **được cố định giữa baseline và hiện tại**:

| Khoảng amount_minor | Baseline | Hiện tại |
| --- | ---: | ---: |
| Dưới 100.000 | 50% | 30% |
| 100.000 đến dưới 500.000 | 30% | 30% |
| Từ 500.000 trở lên | 20% | 40% |

Các tỷ trọng tổng cộng 100% trong từng nhóm đã parse hợp lệ. **Tỷ lệ không parse được không nằm trong mẫu số histogram** và phải được giám sát riêng.

### Nhiệm vụ

1. Tính **event freshness lag** của producer, bronze và silver tại 10:30. Silver có đạt ngưỡng 15 phút không? Giải thích vì sao lần commit 10:27 không chứng minh silver còn tươi.
2. Tính baseline volume trung bình, phần trăm thay đổi và ngưỡng volume được chấp nhận cho silver. Cửa sổ hiện tại có đạt không?
3. Đối soát 90.000 → 88.000 → 72.000 + 16.000. Có thể kết luận ngay “mất 18.000 bản ghi do Spark” không? Hãy chỉ ra những phần đã giải thích và những phần phải điều tra.
4. Phân loại hai thay đổi schema **coupon_code** và **amount_minor**. Cần kiểm thử gì trước khi cho consumer tiếp tục đọc?
5. Tính **TVD** cho phân bố amount. Nêu ít nhất ba giả thuyết giải thích drift và phép đo bổ sung để xác định nguyên nhân.
6. Theo chính sách giả định, gold có được publish không? Viết một alert ngắn gồm observed, expected, thời gian, owner và hành động.
7. Đề xuất một kiểm tra ngăn cảnh báo sai do cửa sổ chưa đóng, và một kiểm thử hồi quy phát hiện thiếu dữ liệu khi schema mới đến.

### Gợi ý tự đối chiếu

**Câu 1.** Producer: **8 phút**; bronze: **25 phút**; silver: **38 phút**. Silver vượt ngưỡng 15 phút **23 phút**. Commit gần đây có thể chỉ cập nhật bảng bằng dữ liệu cũ; cần dựa vào event time hoặc hợp đồng freshness đúng ngữ nghĩa.

**Câu 2.** Trung bình = \((96.000+100.000+104.000+100.000)/4=100.000\); ngưỡng **80.000–120.000**; silver **72.000**, giảm **28%**, **FAIL** khi cửa sổ đã đóng. Baseline chỉ áp dụng theo giả định cùng thứ, giờ, timezone và mức hạt.

**Câu 3.** Từ producer đến bronze chênh **2.000** event chưa được quan sát; phải kiểm tra ingestion backlog, offset, late arrivals hoặc đối soát nguồn. Bronze được tách chính xác **72.000 hợp lệ + 16.000 quarantine** theo giả định. Không được coi **16.000** bị quarantine là “mất dữ liệu” hoặc tự xác nhận toàn bộ **18.000** do Spark; cần kiểm tra lý do quarantine, policy và ảnh hưởng downstream.

**Câu 4.** **coupon_code** tùy chọn có thể tương thích nếu reader/registry cho phép và các consumer kiểm thử phiên bản cũ/mới. **amount_minor: long → string** là rủi ro phá contract và parser, cần cách ly/chặn và xác nhận kiểu, đơn vị, tính toán cùng chủ sở hữu nguồn.

**Câu 5.** TVD = \((|0{,}30-0{,}50| + |0{,}30-0{,}30| + |0{,}40-0{,}20|)/2 = 0{,}20\). Các giả thuyết: chiến dịch làm tăng đơn lớn, mất/loại nhiều đơn nhỏ, đổi đơn vị hoặc cast amount, khác biệt currency/segment. So histogram **bronze vs silver**, null/parse failure rate, tỷ trọng theo currency/channel và thay đổi producer/schema.

**Câu 6.** **Giữ publish gold** do cả freshness/volume không đạt và schema amount không tương thích theo hợp đồng. Alert cần ghi tên asset, 09:00–10:00 UTC, quan sát 10:30 UTC, freshness 38m so với 15m, volume 72k so với 80k–120k, schema long→string, owner của producer và data product, bằng chứng an toàn và quyết định hold publish.

**Câu 7.** Chỉ tính volume khi **window_state=closed** sau allowed lateness; nếu monitor chưa chạy thì đánh dấu UNKNOWN. Regression test đưa payload schema mới có amount dạng string vào validator, xác nhận bản lỗi vào quarantine và quality gate chặn gold, đồng thời kiểm tra số bản ghi được đối soát không mất/nhân đôi.

## 13. Những sai lầm dễ gặp

1. **Chỉ giám sát job SUCCESS:** job vẫn có thể ghi dữ liệu thiếu, trùng hoặc cũ. Đo cả data freshness, volume, schema và distribution.
2. **Dùng thời điểm commit thay event time:** bảng mới cập nhật không có nghĩa dữ liệu nghiệp vụ mới. Chọn timestamp theo SLA sản phẩm.
3. **So cửa sổ chưa đóng với lịch sử đã đóng:** tạo cảnh báo volume thấp giả. Cần allowed lateness và trạng thái cửa sổ.
4. **Không phân biệt raw/unique/valid/served records:** số lượng giữa các tầng có khác biệt hợp lệ. Ghi rõ grain và phép lọc.
5. **Dùng baseline không cùng ngày/giờ/segment:** mùa vụ dễ che hoặc giả tạo bất thường. Xây baseline phù hợp và ghi version.
6. **Xem thêm cột mới luôn là lỗi hoặc luôn là an toàn:** phải kiểm tra compatibility, classification và consumer.
7. **Chỉ theo dõi schema kiểu dữ liệu:** đổi đơn vị hoặc nghĩa trường mà không đổi kiểu vẫn làm báo cáo sai. Kết hợp contract ngữ nghĩa và kiểm thử nghiệp vụ.
8. **Chỉ đo mean:** outlier, nhóm nhỏ hoặc phân bố lệch hai phía có thể bị che. Kết hợp quantile, histogram và segment.
9. **Diễn giải drift là lỗi chắc chắn:** có thể là thay đổi nghiệp vụ hợp lệ. Đánh giá cùng deploy/campaign/nguồn và mức ảnh hưởng.
10. **Tính PSI trên bin khác nhau hoặc có tỷ trọng 0 mà không xử lý:** kết quả không so sánh được hoặc lỗi toán học. Cố định bin, có chính sách smoothing và ghi phương pháp.
11. **Coi mất metric là 0 sự kiện:** hệ thống quan sát có thể đang lỗi. Có trạng thái UNKNOWN và kiểm tra heartbeat.
12. **Bắn cảnh báo cho từng bảng downstream:** tạo storm thay vì tìm nguyên nhân gốc. Gộp theo sự cố nguồn và dùng lineage xác định tác động.
13. **Đưa PII vào nhãn metric:** tăng cardinality và lộ thông tin. Chỉ lưu dimension đã được duyệt và bằng chứng ở vùng hạn chế.
14. **Tự động mở publish sau khi lag giảm:** freshness đạt không chứng minh volume, schema và phân bố đã phục hồi. Chạy lại các kiểm tra bắt buộc của data product.

## 14. Câu hỏi ôn tập

1. Tại sao một bảng được cập nhật 1 phút trước vẫn có thể vi phạm freshness SLA?
2. Khi nào **max(event_time)** chưa phản ánh đủ tình trạng đầy đủ của một batch?
3. Vì sao nên lưu cả số sự kiện nhận, số khóa phân biệt, số bản ghi quarantine và số bản ghi được publish?
4. Nếu baseline bằng 0 nhưng hiện tại có 30 sự kiện, bạn có thể dùng công thức phần trăm thay đổi như thông thường không?
5. Một schema thêm trường tùy chọn nhưng consumer cũ dùng parser strict. Có thể kết luận tương thích không?
6. Phân biệt distribution drift do thay đổi nghiệp vụ với drift do lỗi transform bằng những tín hiệu nào?
7. Một monitor báo không còn lỗi sau khi job quan sát bị tắt. Cần metric hoặc kiểm tra nào để phát hiện?
8. Khi metric volume và freshness cùng không đạt ở gold nhưng đạt ở bronze, bạn sẽ điều tra bước nào trước và vì sao?
9. Vì sao một ngưỡng PSI cố định không phù hợp cho mọi trường, mọi data product và mọi cỡ mẫu?
10. Những thông tin nào phải có trong alert để owner có thể xác định đúng cửa sổ, phiên bản, nguồn và tác động consumer?

**Ghi nhớ:** Quan sát pipeline đáng tin cậy nghĩa là biết dữ liệu **đến có kịp, có đủ, có còn đúng cấu trúc và có giữ được đặc tính kỳ vọng** tại mỗi bước trong vòng đời. Freshness, volume, schema và distribution chỉ có ý nghĩa khi gắn với thời gian, mức hạt, baseline, contract, lineage và người chịu trách nhiệm. Kết hợp các phép đo với quality gate, cảnh báo có ngữ cảnh và quy trình DataOps giúp phát hiện sớm, khoanh vùng và phục hồi dữ liệu trước khi consumer phải tự phát hiện lỗi.
