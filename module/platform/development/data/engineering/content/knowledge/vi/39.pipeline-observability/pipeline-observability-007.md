# Phân biệt lỗi vận hành với bất thường nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **lỗi vận hành pipeline** và **bất thường ở chỉ số/nghiệp vụ**, kể cả trường hợp cả hai xuất hiện cùng lúc.
2. Thiết kế tập tín hiệu quan sát từ nguồn, ingest, Spark, dbt, kho dữ liệu/lakehouse đến dashboard: trạng thái chạy, độ trễ, tính đầy đủ, chất lượng, lineage và KPI.
3. Chẩn đoán KPI giảm/tăng đột ngột bằng cách kiểm chứng **dữ liệu có đầy đủ và đúng ngữ nghĩa hay không** trước khi kết luận hoạt động kinh doanh thay đổi.
4. Dùng baseline, so sánh theo mùa vụ, mẫu số và ngưỡng cảnh báo để phát hiện bất thường mà không nhầm độ trễ dữ liệu với biến động thật.
5. Xây dựng runbook điều tra, quy tắc chuyển giao trách nhiệm, biện pháp khôi phục và tiêu chí xác nhận sự cố đã xử lý.
6. Phân tích một tình huống nhiều cửa sổ thời gian để tính tỷ lệ mất dữ liệu, biến động conversion và tác động của lỗi đơn vị tiền tệ.

## 1. Vì sao “pipeline xanh” vẫn có thể cho báo cáo sai?

Trong Data Engineering, dữ liệu được thu thập từ hệ thống giao dịch hoặc sự kiện, xử lý theo lô/thời gian thực, lưu trong warehouse/lakehouse, biến đổi bằng Spark và dbt, rồi được tiêu thụ qua API hoặc BI. Bộ điều phối có thể báo job **SUCCESS**, nhưng dashboard doanh thu vẫn bất thường.

Ví dụ:

- Task Airflow thất bại do hết tài nguyên; dữ liệu của một giờ chưa vào bảng đích. Đây là **triệu chứng vận hành** rõ ràng.
- Task chạy thành công và bảng có đủ hàng, nhưng một phép chuyển đổi `amount_cents` sang `amount_usd` bị bỏ; doanh thu trên dashboard tăng 100 lần. Đây là **lỗi logic dữ liệu** trong pipeline dù trạng thái job xanh.
- Pipeline hoạt động đúng, số liệu đối soát khớp hệ thống giao dịch, nhưng tỷ lệ thanh toán thành công giảm do chương trình khuyến mãi kết thúc hoặc hành vi người mua thay đổi. Đây có thể là **bất thường nghiệp vụ thực**.
- Hệ thống thanh toán bên ngoài lỗi, làm tỷ lệ thanh toán thành công giảm; pipeline phản ánh trung thực sự cố đó. Đây là bất thường trong KPI và **sự cố vận hành của hệ thống sản phẩm**, dù không phải lỗi của pipeline dữ liệu.

Vì vậy, không nên phân loại sự cố chỉ dựa vào một cờ `SUCCESS/FAILED`, một biểu đồ doanh thu hay một ngưỡng thống kê.

### 1.1. Định nghĩa và ranh giới

**Lỗi vận hành pipeline** là tình trạng hạ tầng, điều phối hoặc cơ chế vận chuyển/xử lý dữ liệu không đáp ứng kỳ vọng kỹ thuật: job không chạy, thất bại, retry liên tục, lag tăng, dữ liệu bị trùng/thiếu do ingest, ghi bảng không hoàn tất, checkpoint không tiến, schema không tương thích hoặc quyền truy cập bị từ chối.

**Bất thường nghiệp vụ** là thay đổi đáng kể ở chỉ số mô tả hoạt động thực tế so với kỳ vọng đã chọn, ví dụ số đơn, doanh thu, tỷ lệ thanh toán, tỷ lệ hoàn tiền, tỷ lệ hủy, mức tồn kho hoặc số khách quay lại. “Bất thường” có nghĩa **cần giải thích**, chưa tự động có nghĩa “lỗi”. Thay đổi có thể hợp lệ do chiến dịch, mùa vụ, điều chỉnh giá, sự kiện thị trường hoặc sự cố ở một hệ thống nghiệp vụ nguồn.

**Lỗi ngữ nghĩa dữ liệu** là trường hợp pipeline chạy được nhưng số liệu đầu ra không phản ánh đúng hợp đồng biến đổi hoặc định nghĩa KPI: sai đơn vị, join nhân bản, filter thiếu tenant, diễn giải timezone sai, lặp CDC hoặc mất trạng thái hủy/hoàn tiền. Loại này thường tạo **triệu chứng trên KPI**, nhưng nguyên nhân nằm ở logic/quality của hệ thống dữ liệu.

Ba khái niệm không hoàn toàn loại trừ nhau. Một sự cố có thể là **đồng thời**: hệ thống thanh toán thật sự gặp lỗi trong lúc pipeline ingest cũng bị trễ. Khi đó cần đánh giá mức độ tin cậy của KPI trước khi định lượng tác động nghiệp vụ.

### 1.2. Bảng phân loại nhanh

| Quan sát | Có thể thuộc nhóm | Chưa đủ để kết luận |
| --- | --- | --- |
| Spark job `FAILED`, output partition chưa commit | Lỗi vận hành pipeline | Không biết doanh thu thực tế có giảm không |
| Kafka consumer lag tăng, watermark đứng yên | Lỗi ingest/streaming hoặc nghẽn downstream | Không chứng minh message bị mất vĩnh viễn |
| Job `COMPLETE`, số hàng đích thấp bất thường | Dữ liệu thiếu, upstream im lặng, filter sai hoặc thay đổi nguồn | Không chứng minh doanh nghiệp có ít giao dịch hơn |
| Job `COMPLETE`, doanh thu tăng 100 lần | Thay đổi nghiệp vụ hoặc lỗi biến đổi/đơn vị | Không chứng minh doanh thu thực tăng |
| Các lớp dữ liệu khớp nguồn, conversion giảm | Bất thường nghiệp vụ có khả năng thực | Chưa rõ nguyên nhân là hành vi khách hay hệ thống ứng dụng |
| Mọi check “not null/unique” pass | Một phần chất lượng cấu trúc đạt | Không chứng minh công thức, số tiền và ý nghĩa KPI đúng |
| Dashboard không cập nhật trong 30 phút | Freshness của lớp phục vụ có vấn đề | Chưa biết nguyên nhân nằm ở nguồn, ETL hay cache BI |

Cách gọi đúng hướng tới **chứng cứ và điểm lỗi**: “ingestion thiếu 400/1.200 sự kiện trong cửa sổ 10:00” hữu ích hơn “doanh thu giảm”; “conversion giảm sau khi pipeline đã đối soát nguồn” hữu ích hơn “job thành công nên dữ liệu chắc chắn đúng”.

## 2. Phải quan sát cả hệ thống kỹ thuật lẫn ý nghĩa nghiệp vụ

Một hệ thống quan sát tốt cần kết hợp **metrics, logs, traces, events, lineage, data quality và định nghĩa KPI**. Các loại telemetry bổ trợ nhau:

- **Metrics:** số lượng/độ trễ/tỷ lệ theo thời gian, dùng cho dashboard và alert.
- **Logs:** sự kiện có ngữ cảnh như lỗi đọc nguồn, exception, retry, query bị từ chối, số partition xử lý.
- **Traces/spans:** đường thực thi và thời lượng của các bước, hữu ích khi xác định khâu nào chậm; trace thông thường không tự chứa lineage dữ liệu.
- **Lineage:** dataset, job và consumer phụ thuộc nhau; hỗ trợ truy nguyên KPI và phân tích tác động, nhưng tính đầy đủ tùy nguồn chứng cứ.
- **Data quality/contract results:** số liệu kiểm tra schema, tính duy nhất, trường bắt buộc, quan hệ, độ đầy đủ và quy tắc giá trị.
- **Business measures:** chỉ số nghiệp vụ được định nghĩa, có mẫu số, cửa sổ thời gian, timezone, trạng thái giao dịch và đơn vị.

### 2.1. Sơ đồ các lớp quan sát

~~~mermaid
flowchart LR
    A["Nguồn giao dịch / Kafka"] --> B["Ingest / Bronze"]
    B --> C["Spark / Silver"]
    C --> D["dbt / Gold mart"]
    D --> E["BI / Business KPI"]
    A -. "source counts + offsets" .-> F["Telemetry + DQ + lineage"]
    B -. "lag + schema + completeness" .-> F
    C -. "run + commit + record metrics" .-> F
    D -. "build + tests + contract" .-> F
    E -. "freshness + KPI + usage" .-> F
    F --> G["Detector + incident triage"]
    G --> H["Data on-call / business owner"]
~~~

Các tín hiệu phải có khóa nối như `environment`, `dataset_id`, `pipeline_id`, `run_id`, `partition/window` và phiên bản logic. Nếu log ghi `orders` còn lineage ghi `sales.orders_prod` nhưng không có quy tắc định danh, một sự cố dễ bị chia thành hai đối tượng tưởng như không liên quan.

### 2.2. Tín hiệu kỹ thuật theo từng lớp

| Lớp | Tín hiệu nên thu | Câu hỏi giúp trả lời |
| --- | --- | --- |
| Nguồn/CDC | Số sự kiện nguồn được xác nhận, connector status, offset, schema version, thời điểm event mới nhất | Nguồn có thật sự phát dữ liệu? Contract thay đổi? |
| Queue/stream | Consumer lag theo partition, retry, DLQ, tốc độ consume, checkpoint/watermark | Có tồn backlog, sự kiện lỗi hay luồng bị đứng? |
| Ingest/bronze | Số bản ghi nhận/ghi hợp lệ, duplicate, reject, commit version, độ trễ đến sink | Đã nhận và ghi bao nhiêu bản ghi, có mất/đến trễ không? |
| Spark/silver | Application/job status, duration, input/output count, shuffle, memory, transformation errors | Khâu xử lý chậm/lỗi hay thay đổi logic làm rơi hàng? |
| dbt/warehouse | Model/test status, dữ liệu đầu vào/đầu ra, schema contract, query status, row count/aggregate kiểm soát | Mart có build đúng contract và chất lượng tối thiểu? |
| BI/serving | Thời điểm refresh, query error, cache age, semantic model version, quyền người xem | Lỗi nằm ở mart hay lớp báo cáo/cache? |
| Hạ tầng | CPU/memory/disk, network I/O, quota, storage error, permission changes | Có nghẽn tài nguyên hoặc lỗi phân quyền? |

**Lưu ý:** số hàng input/output không nhất thiết bằng nhau. Spark có thể lọc bản ghi không hợp lệ, deduplicate CDC hoặc join nhân bản có chủ đích. Muốn so sánh phải có **quy tắc reconciliation** cho từng bước, chứ không khẳng định mọi chênh lệch đều là lỗi.

### 2.3. Tín hiệu nghiệp vụ phải có định nghĩa

| Chỉ số | Ví dụ định nghĩa cần công bố | Sai lầm thường gặp |
| --- | --- | --- |
| Số đơn mới | Đếm `order_id` duy nhất với trạng thái/giờ tạo được xác định | Đếm CDC update như đơn mới |
| Doanh thu | `SUM(amount_usd)` của giao dịch đủ điều kiện, đã quy đổi đơn vị | Cộng giá trị ở cents như USD hoặc tính cả đơn hủy |
| Tỷ lệ thanh toán | `paid_orders / checkout_attempts` trong cùng cohort/window | Lấy mẫu số từ nguồn nhưng tử số từ mart thiếu dữ liệu |
| Tỷ lệ hoàn tiền | Số đơn hoặc giá trị hoàn / tập giao dịch đủ điều kiện | Trộn thời điểm đặt và thời điểm hoàn tiền |
| Conversion theo đối tác | Đơn trả tiền / lượt bắt đầu thanh toán của đúng đối tác | Đổi phân khúc hoặc lẫn tenant khi join |
| Giá trị đơn trung bình | Doanh thu hợp lệ / số đơn hợp lệ | Không kiểm tra mẫu số bằng 0, đơn vị hoặc trạng thái |
| Số khách hoạt động | Định nghĩa danh tính và khoảng thời gian thống nhất | Mã khách bị đổi hoặc bị nhân bản |

Mỗi KPI cần ghi **owner, nguồn dữ liệu chính, phép tính, timezone, cửa sổ thời gian, đơn vị, điều kiện lọc và lịch cập nhật**. Hai biểu đồ tên “revenue” có thể khác nhau vì một bên tính gross, bên còn lại tính net sau hoàn tiền.

## 3. Phân biệt bốn loại thời gian trước khi xem cảnh báo

Trong streaming và batch, khác biệt thời gian có thể tạo ra “bất thường giả”:

- **Event time:** thời điểm sự kiện nghiệp vụ xảy ra, ví dụ khách hoàn tất checkout lúc 10:58 UTC.
- **Ingestion time:** thời điểm hệ thống nhận hoặc ghi sự kiện vào tầng ingest.
- **Processing time:** thời điểm engine thực hiện xử lý, có thể cách event time nhiều phút.
- **Commit/visible time:** thời điểm output được xác nhận ghi hoàn tất và sẵn sàng qua API/catalog/BI; có thể còn trễ vì cache/refresh.

Một cửa sổ 10:00–11:00 UTC được xem lúc 11:01 có thể vẫn thiếu event đến muộn. So sánh ngay với một cửa sổ đã hoàn tất của ngày trước sẽ tạo ra “doanh thu giảm” không có ý nghĩa.

### 3.1. Freshness, lag và completeness là những phép đo khác nhau

**Freshness** trả lời “dữ liệu mới nhất có còn mới theo yêu cầu không?”. Ví dụ đối với mart, có thể đo thời gian hiện tại trừ thời điểm **commit thành công** gần nhất, hoặc trừ event time mới nhất đã có mặt khi mục tiêu là độ trễ so với thực tế. Cần nêu rõ dùng định nghĩa nào.

**Lag** trả lời “luồng xử lý chậm hơn nguồn bao nhiêu?”. Kafka consumer lag là **số offset chưa được consumer xử lý/commit theo định nghĩa sử dụng**, không phải số phút hay số giao dịch nghiệp vụ trực tiếp. Một partition có lag 1.000 message có thể chỉ mất vài giây hoặc lâu hơn, tùy throughput.

**Completeness** trả lời “bao nhiêu dữ liệu đáng ra có đã vào đúng lớp?”. Đo được khi có mẫu số đáng tin và một quy tắc chốt cửa sổ. Với CDC có update/delete, đếm record vật lý không tương đương số đơn hiện hành; cần so trạng thái sau hợp nhất, khóa và version.

**Timeliness SLO** cần nói rõ từ mốc nào tới mốc nào. Ví dụ `p95(visible_at - event_time) <= 5 phút` chỉ có nghĩa nếu event timestamps đáng tin, clock đồng bộ đủ và tập event đo được mô tả rõ.

### 3.2. Watermark, late data và cửa sổ “đủ trưởng thành”

Trong streaming, watermark thường biểu thị mức tiến của event time mà engine dùng để quản lý state và xử lý dữ liệu đến trễ theo cơ chế cụ thể. Nó **không** là cam kết mọi sự kiện nguồn đã đến hoặc mọi output đã được commit thành công.

Khi cảnh báo KPI theo cửa sổ:

1. Xác định cửa sổ theo event time và timezone thống nhất.
2. Xác định độ trễ cho phép và cơ chế chốt/cập nhật lại kết quả.
3. Kiểm tra nguồn hoặc hệ thống đối soát đã hoàn tất cửa sổ chưa.
4. Với cửa sổ chưa hoàn tất, đánh dấu **provisional**; không dùng cùng baseline như kết quả đã chốt.
5. Có cảnh báo độc lập cho **độ trễ/luồng bị đứng**; đừng trì hoãn mọi cảnh báo đến lúc cửa sổ chốt.

Ví dụ một giờ kết thúc 11:00, cho phép late data đến 11:10. Báo cáo lúc 11:02 có thể thấp một cách bình thường. Nếu đến 11:15 dữ liệu vẫn thiếu 30% và queue lag tăng, đó là tín hiệu vận hành cần điều tra, chưa phải bằng chứng nhu cầu kinh doanh giảm 30%.

## 4. Phân biệt lỗi và bất thường bằng chuỗi chứng cứ

Một quy trình triage hiệu quả bắt đầu bằng câu hỏi: **“Chỉ số đã đáng tin để diễn giải chưa?”**.

~~~mermaid
flowchart TD
    A["KPI vượt ngưỡng / cảnh báo"] --> B{"Cửa sổ đã chốt và dữ liệu đủ mới?"}
    B -->|Chưa| C["Điều tra ingest, lag, schedule, refresh"]
    B -->|Rồi| D{"Reconciliation, schema, chất lượng, quyền đạt?"}
    D -->|Không| E["Điều tra thiếu/trùng, transform, join, policy"]
    D -->|Đạt| F{"Nguồn nghiệp vụ độc lập xác nhận biến động?"}
    F -->|Chưa rõ| G["Đối chiếu nguồn + owner; giữ trạng thái chưa xác minh"]
    F -->|Có| H["Bất thường nghiệp vụ được xác nhận"]
    C --> I["Khôi phục dữ liệu + backfill + tái xác minh KPI"]
    E --> I
    H --> J["Phân tích nguyên nhân nghiệp vụ / hệ thống sản phẩm"]
~~~

Sơ đồ là hướng điều tra, **không phải bộ phân loại tự động tuyệt đối**. Một dataset có `not_null`/schema check pass vẫn có thể sai ngữ nghĩa; một upstream source có biến động thật có thể xảy ra cùng lúc với lag. Thứ tự điều tra có thể thay đổi theo độ nghiêm trọng và bằng chứng đã có.

### 4.1. Kiểm chứng theo từng ranh giới

Giả sử dashboard `paid_revenue` giảm:

1. **Dashboard:** đã refresh chưa, có cache hoặc filter/user permission đổi không?
2. **Gold/mart:** bảng có partition đúng không, schema/giá trị và version model có đổi không?
3. **Silver:** số đơn đủ điều kiện và tổng tiền có khớp mart theo công thức không?
4. **Bronze:** có đủ event và đúng ordering/version theo khóa không?
5. **Nguồn:** hệ thống giao dịch/checkout ghi nhận bao nhiêu sự kiện và bao nhiêu thanh toán thành công?
6. **Công cụ vận hành:** Airflow run, Spark application, dbt test, offset, DLQ, access log, commit version có chỉ ra điểm bắt đầu sai khác không?
7. **Ngữ cảnh nghiệp vụ:** giá, campaign, traffic, chính sách thanh toán, thay đổi UX hoặc hệ thống bên thứ ba có sự kiện nào khớp thời điểm không?

**Điểm bắt đầu lệch** giúp xác định owner: nếu Bronze ít hơn nguồn thì điều tra ingest; nếu Bronze đúng nhưng Silver sai, điều tra transform; nếu mọi lớp dữ liệu khớp nguồn mà behavior đổi, cần phối hợp với product/business hoặc đội vận hành hệ thống nguồn.

### 4.2. Nhìn vào trạng thái run nhưng không dừng ở đó

| Trạng thái kỹ thuật | Khả năng | Việc cần xác minh thêm |
| --- | --- | --- |
| `FAILED` | Output có thể thiếu, không commit, đã rollback hoặc có partial output tùy engine | Có partition cũ tồn tại? Retry/backfill có lặp dữ liệu? |
| `RUNNING` lâu bất thường | Resource/lock/network nghẽn, backlog hoặc nguồn không phản hồi | Input đang tăng? Checkpoint tiến? Có deadlock? |
| `COMPLETE` | Engine/orchestrator ghi nhận hoàn tất theo semantics của producer | Output thực đã commit, contract và metric correctness có đúng? |
| Không có run/event | Job không được kích hoạt hoặc telemetry bị mất, thiếu tích hợp | Đối soát scheduler, logs và output thực tế |
| Quality tests pass | Các điều kiện đã kiểm đạt ở thời điểm chạy | Điều kiện nào **chưa** kiểm, run có chọn đủ model không? |

Một job streaming có thể hoạt động liên tục và không có `COMPLETE` theo chu kỳ. Khi đó cần quan sát checkpoint, offset, watermark, latency và khả năng ghi sink; không dùng vắng mặt `COMPLETE` làm lỗi mặc định.

## 5. Thiết kế baseline phát hiện bất thường nghiệp vụ

Detector chỉ hữu ích khi baseline phản ánh kỳ vọng hợp lý. So sánh doanh thu giờ thấp điểm với giờ cao điểm hoặc ngày thường với đợt khuyến mãi có thể tạo cảnh báo giả.

### 5.1. Baseline theo mùa vụ và phân khúc

Các chiều cần cân nhắc:

- Giờ trong ngày, thứ trong tuần, ngày nghỉ, mùa vụ và lịch chiến dịch.
- Khu vực, đối tác, ngành hàng, kênh thanh toán và phiên bản sản phẩm.
- Định nghĩa metric và thay đổi giá, đơn vị, timezone, filter hoặc trạng thái giao dịch.
- Độ đầy đủ cửa sổ, số mẫu đủ lớn, late events, downtime và cách làm sạch dữ liệu lịch sử.
- Xu hướng dài hạn: hệ thống tăng trưởng hoặc thay đổi quy mô khiến ngưỡng tuyệt đối cũ lỗi thời.

**Ví dụ:** so sánh conversion của 10:00–11:00 thứ Ba với các cửa sổ tương đương những thứ Ba gần đây sau khi loại ngày có sự cố thu thập. Đây chỉ là một lựa chọn; dữ liệu có mùa vụ khác có thể cần mô hình phức tạp hơn và sự phê duyệt của chủ KPI.

### 5.2. Một số cách phát hiện

| Cách | Ý tưởng | Điểm cần thận trọng |
| --- | --- | --- |
| Ngưỡng cố định | `paid_rate < 0.30` hoặc freshness vượt 5 phút | Dễ giải thích nhưng không thích ứng mùa vụ, thay đổi quy mô |
| Thay đổi tương đối | So metric với kỳ tương đương: `(current-baseline)/baseline` | Không áp dụng trực tiếp khi baseline bằng 0 |
| Median + MAD | Đo khoảng cách so với trung vị, giảm ảnh hưởng ngoại lệ | MAD bằng 0 hoặc mẫu quá ít cần quy tắc dự phòng |
| Control chart / khoảng dự báo | Cảnh báo nếu vượt biên thống kê theo biến động lịch sử | Cần giả định/mô hình phù hợp và hiệu chỉnh false positives |
| So sánh phân khúc | Tổng giảm ở một đối tác nhưng toàn hệ thống ổn | Dễ bỏ sót nếu chỉ đo aggregate |
| Reconciliation với nguồn | So record, checksum, tổng tiền giữa các tầng | Cần chuẩn hóa phạm vi, khóa, trạng thái và thời điểm |
| Business rule | `refund_amount <= paid_amount` theo mô hình đã định nghĩa | Có ngoại lệ nghiệp vụ, phải kiểm soát ngữ nghĩa |

Một ví dụ về **robust score** của KPI khi có đủ lịch sử đã làm sạch:

~~~python
from statistics import median

def robust_score(current: float, history: list[float]) -> float | None:
    if len(history) < 8:
        return None  # Chưa đủ lịch sử theo quy ước minh họa.
    center = median(history)
    mad = median(abs(x - center) for x in history)
    if mad == 0:
        return None  # Cần fallback hoặc baseline khác, không chia cho 0.
    return (current - center) / (1.4826 * mad)
~~~

Đoạn mã dùng Python hiện đại (cú pháp type union phù hợp phiên bản Python có hỗ trợ); ngưỡng số mẫu 8 và hằng số 1.4826 là lựa chọn **minh họa** cho MAD đã scale theo giả định thường dùng. Không chọn một ngưỡng điểm số chung cho mọi KPI. Ngoài ra cần loại cửa sổ chưa hoàn tất, tách mẫu có chiến dịch/sự cố và hiệu chỉnh bằng dữ liệu thực tế.

### 5.3. Đừng quên mẫu số và ý nghĩa thống kê

Giả sử conversion giảm từ 50% xuống 25%:

- Nếu có **4** checkout attempts, biến động có thể đến từ một vài giao dịch.
- Nếu có **40.000** attempts, biến động cùng mức cần chú ý hơn nhiều, dù vẫn phải xác minh dữ liệu và bối cảnh.

Với KPI dạng tỷ lệ, detector nên lưu **tử số và mẫu số**; không chỉ lưu phần trăm. Có thể dùng khoảng tin cậy/thống kê phù hợp và đặt ngưỡng volume tối thiểu. Khi nhiều đối tác/region được giám sát, số lượng phép so sánh lớn sẽ tăng false positives nếu không kiểm soát.

**Bất thường thống kê chưa phải nguyên nhân.** Model có thể phát hiện một spike, nhưng không thể chứng minh đó là lỗi ứng dụng, gian lận hay khuyến mãi chỉ từ time series.

## 6. Kiểm tra chất lượng dữ liệu và lỗi ngữ nghĩa

Các bài kiểm tra thường có nhiều lớp:

| Lớp kiểm | Ví dụ | Phát hiện được | Thường bỏ sót |
| --- | --- | --- | --- |
| Schema/contract | Tên cột, kiểu, nullable | Cột biến mất, type không tương thích | Giá trị sai nhưng vẫn đúng kiểu |
| Row-level quality | `not_null`, `unique`, khóa ngoại, accepted values | Null, trùng, tham chiếu hỏng | Công thức doanh thu sai |
| Completeness | Đối soát số event/đơn theo partition & khóa | Mất dữ liệu, ingest partial | Phép tính tiền sai nếu số hàng đủ |
| Freshness | Thời điểm cập nhật/sink commit | Chậm, đứng, bảng stale | Tính đúng của record |
| Semantic invariant | `amount_usd = amount_cents/100` theo quy tắc | Sai đơn vị, logic chuyển đổi | Biến động hành vi thật nếu công thức vẫn đúng |
| Source-to-target reconciliation | Tổng/nhóm kiểm soát từ nguồn độc lập | Sai transform, bỏ/lặp group, lỗi join | Nếu cả hai nguồn kiểm sử dụng cùng logic lỗi |
| Security/access | Cột PII không ở mart, tenant A không đọc B | Rò dữ liệu qua đường đã kiểm | Đường truy cập chưa được đưa vào test |

Trong dbt, có thể kết hợp generic tests với custom/singular tests. Ví dụ test logic số tiền có thể đối chiếu tổng mart với một bảng audit độc lập của source, **cùng cửa sổ và cùng định nghĩa paid orders**. Nếu cả mart và bảng audit đều được sinh từ cùng một phép biến đổi sai, test vẫn có thể pass; nên kiểm soát tính độc lập của oracle.

Ví dụ SQL **khái niệm** kiểm độ đầy đủ; giả định bảng `ops.hourly_reconciliation` đã chứa số checkout attempts nguồn và số record Bronze đã chuẩn hóa theo cùng đơn vị cửa sổ:

~~~sql
SELECT
    window_start_utc,
    source_attempts,
    bronze_attempts,
    1.0 * bronze_attempts
      / NULLIF(source_attempts, 0) AS ingest_coverage
FROM ops.hourly_reconciliation
WHERE source_attempts > 0
  AND window_finalized = TRUE;
~~~

Khi `source_attempts = 0`, tỷ lệ coverage không có mẫu số. Không gán mặc định 100% hoặc 0% mà cần xem nguồn có thực sự không phát giao dịch hay pipeline mất telemetry.

### 6.1. Những lỗi ngữ nghĩa khó nhận ra nếu chỉ dựa vào job status

- **Sai đơn vị:** cents thành USD; kilogram thành gram; timezone UTC thành local mà không đổi đúng.
- **Join multiplication:** bảng dimension có nhiều dòng cho một khóa, tạo doanh thu gấp đôi trong mart.
- **CDC semantics:** đếm cả INSERT/UPDATE/DELETE như đơn mới, hoặc replay làm duplicate.
- **Late-event handling:** window trước bị cập nhật nhưng dashboard vẫn cache bản cũ.
- **Filter drift:** định nghĩa `paid` thay đổi, hoặc bỏ trạng thái hoàn tiền khi tính revenue.
- **Null handling:** `COALESCE` thành 0 làm thay đổi ý nghĩa “không biết” thành “không phát sinh”.
- **Tenant/region boundary:** truy vấn trộn dữ liệu đối tác, gây KPI bất thường và vấn đề bảo mật.
- **Model version mismatch:** dbt mart mới nhưng BI semantic model vẫn dùng field cũ.

Không chỉ hỏi “SQL chạy không lỗi?” mà còn hỏi “output có đúng giao diện, nguồn, ngữ nghĩa và thời gian cần đo không?”.

## 7. Thiết kế telemetry và lineage phục vụ điều tra

Khi có alert, đội trực cần đủ dữ liệu để đi từ dashboard về nguồn mà không truy vấn thủ công từng log rời rạc.

### 7.1. Bộ nhãn tối thiểu cho tín hiệu

Một số trường thực tế thường hữu ích:

| Trường | Ý nghĩa |
| --- | --- |
| `environment` | production/staging; không trộn cảnh báo |
| `dataset_id` | ID gồm platform, catalog, schema, table/topic hoặc alias được quản lý |
| `pipeline_id`, `job_id` | Định danh luồng và công việc |
| `run_id`, `attempt_id` | Một run và lần retry để nối log, trace, kết quả kiểm thử |
| `window_start_utc`, `window_end_utc` | Cửa sổ dữ liệu có định nghĩa rõ |
| `event_time_max`, `received_at`, `committed_at` | So event time, ingest và thời điểm output khả dụng |
| `source_checkpoint`, `sink_snapshot_id` | Offset/checkpoint và phiên bản bảng đã commit khi hệ thống hỗ trợ |
| `contract_version`, `schema_fingerprint` | Kiểm tương thích cấu trúc |
| `code_version` | Commit/release của Spark/dbt/ứng dụng nguồn |
| `quality_check_id`, `lineage_ref` | Liên kết đến test và quan hệ upstream/downstream |
| `business_metric_version` | Định nghĩa KPI dùng trong cửa sổ |

Không gắn `customer_email`, `order_id` với cardinality cao hoặc raw payload vào mọi time-series label. Điều này làm tăng chi phí metric và có thể làm lộ thông tin. Các ID chi tiết có thể lưu ở log/tracing được phân quyền, còn metric nên dùng nhãn có số lượng giá trị kiểm soát được.

### 7.2. OpenLineage và correlation

Tích hợp OpenLineage với Spark, Airflow hoặc hệ thống có hỗ trợ có thể ghi thông tin Job, Run, input/output Dataset và các facets. Đây là chứng cứ hữu ích để nối một run `silver_orders` với `bronze.orders` và những mart downstream.

Tuy nhiên:

- **Job dependency** ở orchestrator không đồng nghĩa **dataset lineage**; task chạy trước chưa chắc xuất dữ liệu cho task sau.
- Run event nói job đã đọc/ghi gì trong phạm vi emitter quan sát, không tự bảo đảm **lineage mức cột**.
- Không phát được event không chứng minh job chưa chạy; cần đối chiếu scheduler, query history hoặc output.
- BI dashboard có thể có dependency qua API/semantic layer riêng, nên graph cần kết hợp nhiều nguồn.
- Event đến trễ hoặc trùng cần được hợp nhất theo ID, time và quy tắc rõ ràng, không thay thế trạng thái terminal bằng `RUNNING` cũ.

Tốt nhất, alert gắn `run_id`, partition và link đến nguồn chứng cứ thay vì chỉ gửi “Revenue anomaly detected”.

## 8. Cảnh báo đúng người, đúng mức và đúng thời điểm

Một hệ thống alert thường có ba nhóm khác nhau:

1. **Operational alert:** pipeline `FAILED`, không có commit trong thời hạn, consumer lag lớn, DQ/schema break hoặc quyền truy cập lỗi. Owner đầu tiên thường là Data Engineering/platform team.
2. **Data correctness alert:** đối soát sai, sai đơn vị, duplicate, mất tenant/partition, thay đổi logic làm KPI không đáng tin. Owner đầu tiên thường là Data Engineering + data product owner.
3. **Business anomaly alert:** KPI bất thường **sau khi** độ mới, completeness và semantics được kiểm tra đủ để diễn giải; chủ KPI/business owner phụ trách phân tích cùng các đội liên quan.

Trong trường hợp thiếu chứng cứ, nên gửi **“KPI chưa đáng tin do dữ liệu chưa hoàn tất”** thay vì “doanh thu giảm 30%”, bởi thông báo thứ hai có thể khiến doanh nghiệp hành động dựa trên một số liệu sai.

### 8.1. Điều kiện alert và ngưỡng minh họa

| Cảnh báo | Điều kiện minh họa | Điều kiện tránh báo nhầm |
| --- | --- | --- |
| Ingest đứng | Không có commit hợp lệ quá 10 phút khi nguồn vẫn phát | Tách nguồn thực sự im lặng, lịch bảo trì và lỗi telemetry |
| Completeness thấp | `bronze/source < 0.99` với cửa sổ đã chốt và nguồn đủ lớn | Dùng đúng khóa/định nghĩa, có allowed lateness và ngoại lệ nghiệp vụ |
| Run thất bại | Job quan trọng `FAILED` và không có bản thay thế thành công | Hiểu semantics retry và output commit |
| Metric anomaly | `paid_rate` lệch baseline vượt ngưỡng theo mô hình | Dữ liệu phải hợp lệ, sample đủ, so cùng seasonality/metric version |
| Reconciliation mismatch | Tổng doanh thu nguồn và mart lệch hơn mức được duyệt | Cùng cohort, đơn vị, thời gian, chính sách hoàn/hủy |
| Dashboard stale | BI refresh/cached view quá SLO | Phân biệt mart đã commit và lịch refresh được thiết kế |
| Security anomaly | Dữ liệu tenant B lộ ở view A | Ưu tiên cảnh báo/bảo vệ theo chính sách bảo mật, không chờ baseline |

**Các con số 10 phút và 0.99 chỉ để minh họa**, phải được chọn dựa trên SLO, đặc điểm nguồn, chi phí false positive và mức độ quan trọng của data product.

### 8.2. Chống alert fatigue

- Nhóm những cảnh báo cùng một nguyên nhân vào một incident: một Kafka connector bị đứng có thể làm 20 dashboard stale.
- Deduplicate theo dataset/window/incident key, có thời hạn mute và escalation rõ ràng.
- Đặt cảnh báo theo **mức tác động consumer**, không chỉ số task: một bảng tính doanh thu quan trọng có thể cần ưu tiên hơn nhiều job phụ.
- Dùng nhiều cửa sổ hoặc `for` duration khi phù hợp để tránh spike ngắn, nhưng giữ cảnh báo tức thời cho vi phạm bảo mật/nghiêm trọng.
- Không tự động “sửa” số liệu nghiệp vụ đáng ngờ bằng cách chèn giá trị giả vào production. Việc rerun/backfill phải có cơ chế idempotent và kiểm chứng.

### 8.3. Tài liệu sự cố cần có

Một alert hữu ích nên hiển thị:

- **Tóm tắt chứng cứ:** KPI nào lệch, baseline nào, mẫu số bao nhiêu, cửa sổ nào, data state là `finalized` hay `provisional`.
- **Phạm vi:** source → ingest → transform → mart → dashboard, tenant/region nếu phù hợp.
- **Tín hiệu vận hành:** run/attempt, error, lag, latest checkpoint, commit, test fail.
- **Thời điểm:** event time, thời điểm phát hiện, lần dữ liệu cuối được xác minh.
- **Mức độ tin cậy:** nguyên nhân đã được xác nhận hay còn giả thuyết.
- **Owner và hành động tiếp:** liên hệ, runbook, khả năng tạm đóng băng KPI/cảnh báo consumer.

## 9. Runbook điều tra từ triệu chứng đến nguyên nhân

### Bước 1 — Xác nhận tín hiệu và tác động

Xác định thời gian cửa sổ, metric version, cohort, unit, số mẫu và consumer bị ảnh hưởng. Kiểm tra dashboard có đang hiển thị `provisional` hoặc cached data không. Nếu có nguy cơ báo cáo sai nghiêm trọng, thông báo trạng thái **đang xác minh** cho người sử dụng.

### Bước 2 — Kiểm tra health của pipeline

Xem Airflow scheduler/DAG/task run, Spark application, dbt build/test và lỗi của warehouse. Kiểm log có ngữ cảnh theo run/attempt; tránh đọc một dòng exception rồi kết luận khi task có retry hoặc output hoàn tất ở attempt khác.

### Bước 3 — Đối chiếu từng ranh giới dữ liệu

So số lượng, checksum hoặc tổng tiền giữa source, Bronze, Silver và mart trên **cùng cohort, trạng thái và window**. Với event CDC, phải xử lý update/delete và dedup trước khi đối soát số đơn hiện hành. Đếm mỗi message như một đơn dễ gây false mismatch.

### Bước 4 — Kiểm tra schema, code và policy changes

Xem schema version, changeset gần thời điểm bắt đầu lệch, logic join/filter/timezone, unit conversion, dbt model dependencies, feature flags, IAM/row filters. Đánh dấu rõ sự thay đổi nào **trùng thời điểm**; thời gian trùng không tự chứng minh là nguyên nhân.

### Bước 5 — So bằng chứng nghiệp vụ độc lập

Nếu dữ liệu đáng tin, đối chiếu transaction ledger, payment/checkout system, hệ thống bán hàng hoặc domain owner. Xác minh chiến dịch/giá, hệ thống thanh toán, nguồn traffic hoặc thay đổi sản phẩm. Nếu nguồn dữ liệu cũng sai, chuyển sang đội sở hữu nguồn thay vì mặc định “biến động khách hàng”.

### Bước 6 — Phân loại và điều phối xử lý

- **Data pipeline issue:** giao Data Engineering/SRE; khắc phục ingest, job, schema, logic, permission hoặc serving.
- **Business/product anomaly:** giao owner metric/business/product; kiểm nguồn giao dịch và tác động.
- **Mixed incident:** hai nhóm cùng xử lý; KPI đầu ra gắn trạng thái chưa tin cậy cho tới khi đối soát xong.
- **Insufficient evidence:** phân công người bổ sung nguồn/chứng cứ; tránh ép một nhãn nguyên nhân chưa được xác minh.

### Bước 7 — Khôi phục và xác nhận

Nếu là lỗi pipeline: khôi phục connector/job, sửa code/contract, chạy lại hoặc backfill đúng vùng/partition; kiểm idempotency, duplicate, lineage, dữ liệu cũ/đã công bố. Cần kiểm chứng **số liệu sau phục hồi** so với nguồn và đóng thông báo dữ liệu chưa đáng tin.

Nếu là bất thường nghiệp vụ thật: không chỉnh dữ liệu để “trở về baseline”; lưu phát hiện, root cause đã xác nhận hoặc các giả thuyết, người chịu trách nhiệm và hành động vận hành sản phẩm nếu cần.

### Bước 8 — Học từ incident

Cập nhật test/contract, coverage telemetry, runbook và routing của alert. Đo thời gian phát hiện (MTTD), thời gian khắc phục (MTTR) theo định nghĩa tổ chức, tỷ lệ cảnh báo giả và các cửa sổ dữ liệu cần backfill. Không dùng duy nhất số lần alert giảm để chứng minh quan sát tốt hơn: giảm có thể do nguồn giám sát bị tắt.

## 10. Thực hành: ba bất thường trông giống nhau trên dashboard

### 10.1. Bối cảnh và dữ kiện

Một nhóm Data Engineering xử lý sự kiện **checkout attempt** từ ứng dụng qua Kafka, Spark và dbt thành mart doanh thu giờ. Nguồn giao dịch cung cấp số checkout attempts và trạng thái `PAID`; cột tiền gốc có đơn vị **USD cent**, còn mart lưu `amount_usd` kiểu decimal sau khi chia 100. Mỗi `checkout_id` được tính tối đa một lần trong một cửa sổ và các cửa sổ trong bài là **độc lập**, không cộng dồn.

Luồng:

~~~mermaid
flowchart LR
    A["Checkout service / Kafka"] --> B["Bronze: checkout events"]
    B --> C["Spark: Silver normalized"]
    C --> D["dbt: mart.hourly_checkout"]
    D --> E["BI: paid_rate / GMV"]
    F["Source transaction audit"] -. "Đối soát" .-> D
~~~

Quy ước KPI:

- `attempts`: số checkout attempts duy nhất ở nguồn cho cửa sổ UTC.
- `landed`: số attempts nguồn đã vào Bronze và được dedup theo cùng khóa.
- `silver` và `mart`: số attempts đã xử lý ở các tầng tương ứng.
- `paid_orders`: số attempts có kết quả `PAID` ở mart.
- `paid_rate` đáng tin = số checkout `PAID` trên **tập attempts đầy đủ và đã chốt** trong cùng cửa sổ.
- `GMV`: tổng `amount_usd` của `PAID` orders; ví dụ không có hoàn tiền hoặc hủy sau thanh toán.

**Baseline minh họa** cho các cửa sổ giờ tương đương đã chốt của 4 tuần trước: mỗi giờ có **1.200 attempts nguồn**, 1.200 ở Bronze/Silver/mart, **600 paid orders**, GMV **60.000 USD** (trung bình 100 USD/đơn đã thanh toán), thời gian xuất hiện ở mart khoảng 2 phút. Baseline này chỉ phục vụ bài tập; khi làm thật cần đo phân phối thay vì cho rằng mỗi giờ giống hệt nhau.

Bốn cửa sổ ngày 16/12/2026, giờ UTC; cột `lag` là độ trễ quan sát được ở thời điểm kiểm tra:

| Window UTC | Source attempts | Bronze | Silver | Mart | Paid ở mart | GMV mart (USD) | Lag | Trạng thái xử lý |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 09:00–10:00 | 1.200 | 1.200 | 1.200 | 1.200 | 600 | 60.000 | 2 phút | Hoàn tất |
| 10:00–11:00 | 1.200 | 800 | 800 | 800 | 400 | 40.000 | 26 phút | Ingest retry, còn backlog 400 |
| 11:00–12:00 | 1.200 | 1.200 | 1.200 | 1.200 | 240 | 24.000 | 2 phút | Hoàn tất |
| 12:00–13:00 | 1.200 | 1.200 | 1.200 | 1.200 | 600 | 6.000.000 | 2 phút | Hoàn tất |

Thông tin bổ sung:

1. Ở cửa sổ **10:00**, Kafka xác nhận 1.200 attempts nhưng consumer mới commit 800 sự kiện tương ứng; broker còn backlog 400 và connector ghi nhận retry. Dữ liệu cửa sổ ở mart chưa hoàn tất.
2. Ở cửa sổ **11:00**, đối soát theo khóa giữa source, Bronze, Silver và mart khớp đầy đủ. Sổ giao dịch nguồn độc lập xác nhận chỉ 240 checkout `PAID`; nhóm kinh doanh cho biết chương trình ưu đãi kết thúc gần đầu cửa sổ. Việc ưu đãi kết thúc là một giả thuyết nguyên nhân, chưa đủ chứng minh quan hệ nhân quả.
3. Ở cửa sổ **12:00**, sổ giao dịch nguồn độc lập ghi nhận **60.000 USD**, nhưng mart ghi **6.000.000 USD**. Release Spark mới lúc 11:55 bỏ phép chia 100 khi chuyển `amount_cents` sang `amount_usd`; job vẫn `COMPLETE`, test `not_null` và `unique` đều pass.

### 10.2. Yêu cầu

1. Tính **ingest coverage** của 10:00 và số attempts thiếu. Giải thích vì sao không thể kết luận doanh thu thực giảm 33,3% chỉ từ GMV mart cửa sổ này.
2. Tính `paid_rate` của 11:00 và mức giảm **tương đối** so với baseline 50%.
3. Tính hệ số sai lệch GMV ở 12:00 và chỉ ra check nào sẽ bắt lỗi tốt hơn `not_null`/`unique`.
4. Với mỗi cửa sổ 10:00, 11:00, 12:00, phân loại: lỗi vận hành pipeline, bất thường nghiệp vụ đã được dữ liệu xác nhận, hay lỗi ngữ nghĩa biến đổi; nêu cả bằng chứng còn thiếu.
5. Viết một thông điệp cảnh báo cho 10:00 và một thông điệp cho 11:00; tránh diễn giải dữ liệu chưa hoàn tất thành thay đổi kinh doanh đã xác nhận.
6. Đề xuất ít nhất hai kiểm thử hồi quy và một cơ chế ngăn việc lỗi cents/USD tái xuất hiện trong CI/DataOps.
7. Xác định ai cần tham gia ứng cứu, cách khắc phục và chứng cứ để đánh dấu KPI đáng tin trở lại.

### 10.3. Tự đối chiếu số học

**Cửa sổ 10:00:**

- Coverage = `800 / 1.200 = 0,6667` ≈ **66,7%**.
- Số attempts chưa vào Bronze = `1.200 - 800 = 400`.
- GMV ở mart 40.000 USD thấp hơn baseline 60.000 USD **20.000 USD**, tương đương giảm **33,3% trong dữ liệu hiện có**. Nhưng vì thiếu 400 attempts và có backlog, chưa biết GMV cuối cùng của toàn cohort. Không thể suy rằng doanh nghiệp mất 20.000 USD doanh thu.
- `400 / 800 = 50%` là tỷ lệ paid của **tập đã đến**, không phải tỷ lệ chắc chắn của toàn bộ 1.200 attempts nếu phần đến muộn có phân bố khác.

**Cửa sổ 11:00:**

- Paid rate = `240 / 1.200 = 20%`.
- Baseline paid rate = `600 / 1.200 = 50%`.
- Giảm **30 điểm phần trăm**; mức giảm tương đối = `(20% - 50%) / 50% = -60%`.
- GMV 24.000 USD cũng thấp hơn baseline 60.000 USD 60%; dữ liệu các lớp khớp nguồn. Đây là biến động nghiệp vụ được nguồn độc lập xác nhận; nguyên nhân cụ thể vẫn cần điều tra (ví dụ ảnh hưởng ưu đãi, thanh toán, traffic mix).

**Cửa sổ 12:00:**

- Chênh lệch GMV = `6.000.000 / 60.000 = 100` lần.
- Giá trị trung bình của một paid order theo mart = `6.000.000 / 600 = 10.000 USD`, trong khi nguồn độc lập và baseline là **100 USD**.
- Lỗi `amount_usd = amount_cents` thay vì `amount_cents / 100` khớp sai lệch x100. `not_null`/`unique` không phát hiện vì các giá trị vẫn đủ và khác khóa. Cần unit test chuyển đổi, kiểm invariant đơn vị hoặc so tổng tiền nguồn–đích.

### 10.4. Tự đối chiếu phân loại và xử lý

| Cửa sổ | Phân loại ưu tiên | Chứng cứ | Hành động |
| --- | --- | --- | --- |
| 10:00 | **Lỗi vận hành ingest/chưa hoàn tất** | 400 attempts còn backlog, retry, lag 26 phút | Điều tra connector, khôi phục consume, xác minh idempotency/commit, backfill, đối soát lại trước khi công bố KPI |
| 11:00 | **Bất thường nghiệp vụ có thật ở nguồn** | Pipeline đủ 1.200, sổ nguồn xác nhận 240 paid | Mời product/business và chủ checkout xác minh tác nhân, không sửa KPI cho “đẹp” |
| 12:00 | **Lỗi ngữ nghĩa biến đổi** | Run xanh, số hàng đủ, tổng mart lệch nguồn 100 lần, code vừa bỏ chia 100 | Ngừng tin cậy mart, sửa/revert transform, tái tạo partition, kiểm khớp nguồn và thêm regression tests |

Một thông điệp phù hợp cho 10:00:

> **Data freshness/completeness incident:** Cửa sổ 10:00–11:00 UTC hiện mới ingest 800/1.200 attempts (66,7%), còn 400 trong backlog, lag 26 phút. KPI GMV tại mart là tạm thời và chưa dùng để kết luận doanh thu. Data Engineering đang xử lý ingest và sẽ xác minh lại sau khi bù dữ liệu.

Một thông điệp phù hợp cho 11:00:

> **Business KPI anomaly, dữ liệu đã đối soát:** Cửa sổ 11:00–12:00 UTC ghi nhận paid rate 20% so với baseline 50% (giảm 30 điểm phần trăm), đủ 1.200 attempts và khớp sổ giao dịch. Nhóm sản phẩm/kinh doanh cần điều tra thay đổi chính sách/checkout; nguyên nhân hiện chưa được xác nhận.

Sau xử lý 10:00, cần bằng chứng Bronze/Silver/mart bao phủ toàn bộ cohort và đúng logic trả tiền; sau xử lý 12:00 cần mart GMV khớp nguồn 60.000 USD cùng run/test/commit mới. Cả hai cần xét dashboard cache/refresh và thông báo hiệu chỉnh chỉ số đã xem trước đó.

## 11. Thực hành bổ sung: thiết kế runbook và ngưỡng cảnh báo

Dùng bốn cửa sổ ở mục 10, giả sử hệ thống cần dữ liệu trong vòng **5 phút sau khi cửa sổ kết thúc** cho báo cáo vận hành, và tập kiểm định hoàn tất phải có ít nhất 1.000 attempts để áp một số ngưỡng thống kê. Đây là **SLO và ngưỡng giả lập cho bài học**.

Hãy thiết kế ba lớp cảnh báo:

1. **Operational gate:** `lag > 5 phút`, run/commit thiếu hoặc đối soát source–Bronze không đạt sau thời gian cho phép.
2. **Semantic gate:** tổng tiền/đơn vị và số lượng đúng theo các bất biến đã công bố, bất kể job status.
3. **Business detector:** chỉ phân tích `paid_rate` của cửa sổ có chất lượng/độ đầy đủ đủ tin cậy; so baseline cùng thời điểm/segment và có mẫu số.

Gợi ý tự đối chiếu:

- 10:00 phải phát **ingest incident**; detector nghiệp vụ trên mart nên được gắn trạng thái dữ liệu **chưa hoàn tất**, không tự đẩy cảnh báo “mất doanh thu”.
- 11:00 có thể phát **business anomaly** vì các lớp dữ liệu đầy đủ, nguồn độc lập xác nhận giảm conversion; người sở hữu KPI phải tham gia xác minh nguyên nhân.
- 12:00 phải phát **semantic reconciliation failure** dù số hàng và độ trễ đều bình thường; cảnh báo KPI doanh thu sai được ưu tiên hơn việc phân tích “khách mua nhiều bất thường”.
- 09:00 là tình huống đối chứng: đầy đủ, độ trễ 2 phút, số liệu khớp baseline. Nếu detector vẫn báo lỗi ở đây, cần rà soát cửa sổ, timezone, truy vấn hoặc cấu hình ngưỡng.

Một runbook có ích phải nêu người trực, nguồn bằng chứng, bước khoanh vùng và tiêu chí mở lại dashboard/đóng cảnh báo. Chỉ kiểm tra biến alert đã trở về `0` là chưa đủ để khẳng định dữ liệu lịch sử đã được sửa.

## 12. Các lỗi tư duy phổ biến

| Nhận định sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Job SUCCESS nên KPI đúng” | Code có thể sai công thức, join, filter hay đơn vị | Kiểm semantic invariants và source–target reconciliation |
| “Doanh thu giảm thì chắc kinh doanh kém” | Ingest có thể lag hoặc thiếu partition | Kiểm freshness, completeness và đối soát theo cùng cửa sổ |
| “Kafka lag 400 nghĩa là mất 400 đơn” | Lag là trạng thái consumer, message chưa xử lý có thể đến sau | Xem checkpoint, replay và sink commit; đếm đơn sau CDC/dedup |
| “Test schema và not null pass là đủ” | Không bắt sai số tiền x100 hoặc loại nhầm trạng thái | Thêm unit, business rule và đối soát độc lập |
| “Biến động nghiệp vụ luôn là lỗi” | Có thể do mùa vụ hoặc chiến dịch hợp lệ | Kiểm context, owner KPI và nguồn độc lập |
| “Pipeline ổn thì hệ thống sản phẩm ổn” | Checkout/payment có thể lỗi nhưng pipeline phản ánh đúng | Phối hợp nguồn và team product/on-call của ứng dụng |
| “Cứ baseline hôm qua là đủ” | Giờ, thứ, chiến dịch và mùa vụ khác nhau | Baseline theo cohort và dữ liệu lịch sử hợp lệ |
| “Bản ghi ít hơn là mất dữ liệu” | Có filter/dedup/CDC delete hợp lệ | Xây quy tắc reconciliation theo nghĩa nghiệp vụ |
| “Thời điểm ingest là thời điểm khách mua” | Event time và processing time khác nhau | Định nghĩa window và độ trễ rõ ràng |
| “Có OpenLineage là có đủ chứng cứ” | Một số integration thiếu run/facet/BI mapping | Kiểm coverage, provenance và đối soát với nguồn khác |
| “Số lượng alert giảm nghĩa là observability tốt hơn” | Có thể do tắt kiểm tra hoặc telemetry bị mất | Theo dõi health/coverage của hệ thống quan sát |
| “Backfill thành công là sự cố đã xong” | KPI cũ vẫn ở cache hoặc output bị nhân đôi | Đối soát dữ liệu, idempotency và refresh consumer |

## 13. Câu hỏi ôn tập

1. Một pipeline hoàn tất thành công nhưng doanh thu tăng 100 lần: cần thu thập bằng chứng gì trước khi kết luận đó là biến động kinh doanh?
2. Vì sao conversion phải luôn đi kèm tử số, mẫu số, cửa sổ, trạng thái giao dịch và timezone?
3. Freshness, event-time lag, consumer lag và completeness khác nhau ở những điểm nào?
4. Khi nào một cửa sổ được xem là đủ trưởng thành để so với baseline đã chốt? Vì sao vẫn cần alert cho luồng bị đứng?
5. Khi Bronze khớp nguồn nhưng Silver thấp hơn 20%, bạn sẽ kiểm tra Spark code, dedup, filter và commit theo trình tự nào?
6. Vì sao `not_null` hoặc `unique` không phát hiện lỗi `amount_usd` bằng `amount_cents`?
7. Một chỉ số giảm thật ở nguồn nhưng phát sinh do payment gateway outage: nên phân công owner nào, và nó có phải lỗi pipeline dữ liệu không?
8. Khi một dashboard stale trong khi mart đã cập nhật, những lớp nào cần được kiểm tra?
9. Những thông tin nào phải có trên một alert để đội trực kết nối source, run, window, lineage và consumer?
10. Vì sao replay/backfill không được thực hiện mà thiếu kiểm soát idempotency và phiên bản dữ liệu?
11. Nếu MAD bằng 0 hoặc chỉ có ba điểm lịch sử, detector robust-score minh họa sẽ xử lý ra sao?
12. Sau khi xử lý lỗi, cần chứng cứ nào để công bố lại KPI và đóng incident?

**Ghi nhớ:** Phân biệt lỗi vận hành và bất thường nghiệp vụ cần đi từ **độ tin cậy của dữ liệu** đến **ý nghĩa của KPI**. Trạng thái Airflow/Spark/dbt, lag, freshness, completeness, schema, data quality, lineage và đối soát nguồn–đích giúp xác định pipeline có làm sai hoặc thiếu dữ liệu không. Chỉ sau khi dữ liệu được xác minh đủ đáng tin, thay đổi KPI mới có thể được phân tích như một biến động nghiệp vụ có thật, với sự tham gia của chủ chỉ số và đội sở hữu hệ thống nguồn.
