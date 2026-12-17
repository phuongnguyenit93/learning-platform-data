# Thiết kế quy trình replay, backfill và sửa dữ liệu có kiểm soát

Một pipeline dữ liệu có thể gặp lỗi lọc sai bản ghi, mất kết nối lúc ingestion, đọc nhầm schema hoặc tính toán sai trong vài ngày trước khi được phát hiện. Sau khi sửa mã, chạy thành công các batch mới **không tự động sửa những bảng, báo cáo và bản xuất đã bị ảnh hưởng trong quá khứ**. Cũng không thể tùy ý chạy lại toàn bộ sự kiện: nếu hệ thống đã ghi một phần đầu ra, thao tác phát lại có thể nhân đôi giao dịch, đảo thứ tự cập nhật, gửi lại thông báo hoặc làm lệch trạng thái downstream.

Trong chương **Độ tin cậy vận hành** của module **DATA_ENGINEERING**, chúng ta thiết kế một quy trình phục hồi có thể chứng minh được: biết cần xử lý **dữ liệu nào**, sử dụng **nguồn và phiên bản mã nào**, tác động đến **đầu ra/consumer nào**, và **làm sao chứng minh không mất, không trùng, không làm hỏng dữ liệu hợp lệ khác**. Bối cảnh gồm kho dữ liệu/lakehouse, ingestion batch/streaming, điều phối tác vụ, chất lượng dữ liệu, lineage, dbt, Spark cùng các thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **replay**, **backfill**, **data correction**, **reprocess**, **restore snapshot** và **rollback mã**; lựa chọn thao tác theo nguyên nhân và trạng thái dữ liệu.
2. Khoanh vùng ảnh hưởng bằng partition, event ID, business key, cửa sổ **event time**, lần chạy và lineage thay vì chạy lại một phạm vi mơ hồ.
3. Lập kế hoạch xử lý an toàn với **nguồn bất biến, version đã ghim, idempotency, thứ tự sự kiện, checkpoint, quyền và thời hạn lưu giữ**.
4. Thiết kế luồng **candidate → kiểm tra → promote/publish** và cách cách ly những bản ghi không đạt.
5. Thực hiện đối soát theo số khóa phân biệt, tập ID, checksum, tổng theo đơn vị nghiệp vụ, tính đầy đủ, schema và downstream.
6. Xây runbook gồm phê duyệt, dry run, canary, theo dõi, dừng khẩn cấp, kế hoạch quay lui và bằng chứng nghiệm thu.

## 2. Phân biệt các hoạt động phục hồi

Các thuật ngữ thường cùng được gọi là “chạy lại dữ liệu”, nhưng có mục tiêu và rủi ro khác nhau.

| Hoạt động | Ý nghĩa chính | Ví dụ | Điểm phải kiểm soát |
| --- | --- | --- | --- |
| **Replay** | Đọc và xử lý lại những sự kiện/đầu vào đã có theo phạm vi chỉ định | Phát lại offset của một topic vào vùng xử lý riêng | Trùng lặp, thứ tự, checkpoint, tác dụng phụ |
| **Backfill** | Bổ sung hoặc tính lại dữ liệu cho những khoảng thời gian/partition lịch sử bị thiếu hoặc sai | Tính lại doanh thu 3 ngày do pipeline bỏ sót | Phạm vi thời gian, version logic, partition và đối soát |
| **Data correction** | Sửa giá trị, trạng thái hoặc quan hệ sai trong dữ liệu đã tồn tại | Cập nhật số tiền của 600 đơn | Audit, nguồn chân lý, ảnh hưởng downstream |
| **Reprocessing** | Chạy lại phép biến đổi từ đầu vào đã lưu, có thể là replay hoặc backfill | Dựng lại bảng silver từ snapshot bronze | Tính tái lập, mã/nguồn đã ghim |
| **Snapshot restore** | Quay bảng/dataset về trạng thái đã lưu tại một mốc | Khôi phục bảng Delta/Iceberg về snapshot trước sự cố | Mất thay đổi hợp lệ phát sinh sau mốc |
| **Code rollback** | Triển khai lại phiên bản code/artifact trước | Đưa Spark job từ release 2.3 về 2.2 | Không tự hoàn nguyên dữ liệu đã ghi |

**Replay là thao tác trên đầu vào hoặc lịch sử sự kiện; backfill là mục tiêu lấp khoảng trống lịch sử; correction là mục tiêu sửa giá trị sai.** Một kế hoạch có thể kết hợp cả ba: phát lại sự kiện nguồn, tính lại partition lịch sử và hiệu chỉnh những record downstream đã được xuất.

Nếu nguồn còn giữ **toàn bộ dữ liệu đúng**, xây lại đầu ra từ nguồn đó thường dễ kiểm chứng hơn chỉnh tay hàng nghìn dòng. Ngược lại, nếu sự cố chỉ là một số bản ghi có giá trị sửa được bằng nguồn đáng tin, correction có thể nhỏ và an toàn hơn rebuild toàn bảng.

### 2.1. Phục hồi mã và phục hồi dữ liệu là hai vấn đề

Ví dụ, một lỗi SQL khiến bảng gold tính doanh thu gấp đôi. Sửa SQL và chạy lại các ngày mới giúp **ngăn lỗi tái diễn**, nhưng các ngày cũ vẫn sai. Nếu đã gửi file báo cáo cho đối tác, ngay cả khi bảng được sửa, bản file đã xuất **không tự thay đổi**. Kế hoạch phục hồi cần xét riêng:

1. **Nguyên nhân gốc**: code, cấu hình, contract/schema, nguồn hay trạng thái runtime.
2. **Trạng thái đã bị ảnh hưởng**: bronze, silver, gold, materialized view, cache, feature store, API, file, báo cáo.
3. **Người đã nhận hoặc sử dụng dữ liệu**: dashboard, đội tài chính, ML, đối tác, ứng dụng vận hành.
4. **Thao tác sửa phù hợp** tại từng điểm và bằng chứng cho biết sửa xong.

## 3. Khi nào cần replay, backfill hoặc correction?

| Tình huống | Phương án thường cân nhắc | Lưu ý |
| --- | --- | --- |
| Connector ngừng trong 2 giờ, raw event còn giữ | Replay từ offset/snapshot nguồn, sau đó backfill đích | Xác minh offset đầu/cuối và event đã xử lý một phần |
| Spark filter sai trên 3 partition cũ | Backfill các partition từ raw snapshot bằng code đã sửa | Không chạy lại cả năm nếu không có lý do |
| 600 dòng bị sai currency mapping, có nguồn chân lý | Correction hoặc rebuild phần bị ảnh hưởng | Đối soát theo currency và số tiền, không chỉ số dòng |
| dbt incremental model bỏ sót records do watermark | Reprocess dữ liệu nguồn theo khoảng mở rộng rồi MERGE idempotent | Watermark hiệu lực phải xét late arrival và cập nhật |
| Schema mới làm job parse thành NULL | Quarantine, sửa parser/contract, replay raw nếu còn | Tránh mất dữ liệu do parser silently drop |
| Snapshot gold bị ghi sai sau khi đã có giao dịch hợp lệ mới | Correction chọn lọc hoặc restore rồi tái áp dụng bản ghi hợp lệ | Restore mốc cũ có thể xóa cập nhật tốt |
| Kafka retention đã hết, raw lưu trữ độc lập còn đủ | Backfill/replay từ raw archive được phê duyệt | Không thể reset offset đến dữ liệu đã bị xóa khỏi broker |
| Sự kiện có side effect gửi email/charge payment | Reprocess vào nhánh analytics biệt lập | Không phát lại nghiệp vụ ra toàn bộ consumer |

Lựa chọn còn phụ thuộc vào **SLA, khối lượng, quyền truy cập, thời hạn giữ dữ liệu, khả năng rollback và ngữ nghĩa dữ liệu**. Không có một lệnh “replay everything” an toàn cho mọi pipeline.

## 4. Thiết kế một ca phục hồi như một thay đổi có kiểm soát

Trước khi đụng vào production, cần một hồ sơ **recovery request** có đầy đủ thông tin.

| Mục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| **Sự cố và owner** | Lỗi gì, ai chịu trách nhiệm? | Incident ID, mức ưu tiên, người phê duyệt |
| **Phạm vi** | Những nguồn, bảng, partition, thời gian và ID nào? | Lineage, snapshot, tập affected IDs |
| **Nguồn chân lý** | Đầu vào nào đủ tin cậy để tái tạo? | Raw archive, transaction log, source reconciliation |
| **Mốc phiên bản** | Dùng code, schema, config và dữ liệu version nào? | Git commit, artifact digest, contract version |
| **Phương thức** | Replay, backfill, correction hay restore? | Kế hoạch thao tác và giải thích lựa chọn |
| **Idempotency** | Chạy lần thứ hai có làm khác kết quả không? | Business key, event ID, quy tắc upsert/dedup |
| **Ảnh hưởng** | Consumer hoặc hệ thống nào có thể thấy kết quả? | Catalog/lineage và danh sách owner xác nhận |
| **Gate** | Những test nào phải đạt trước publish? | Expectation, reconciliation, quality thresholds |
| **Dừng/khôi phục** | Nếu gặp lỗi giữa chừng sẽ dừng và quay lui ra sao? | Snapshot trước sửa, runbook, điểm kiểm soát |
| **Bằng chứng đóng** | Ai xác nhận đã sửa xong? | Run results, output snapshot, owner approval |

Một bản **recovery manifest** minh họa, không phải schema cố định của một công cụ:

~~~yaml
recovery:
  recovery_id: REC-2026-014
  incident_ref: INC-2026-082
  requestor: data-platform-oncall
  approvers: [orders-domain-owner, data-product-owner]
  operation: historical_backfill
  environment: prod
  scope:
    source_asset: lakehouse.bronze.orders
    target_asset: lakehouse.silver.orders_final
    business_dates: ["2026-12-14", "2026-12-15"]
    timezone: Asia/Ho_Chi_Minh
    input_snapshot_ref: "snapshot://bronze.orders/817"
  execution:
    git_commit: "c0ffee123"           # giá trị minh họa
    artifact_digest_ref: "registry://orders-transform/release-approved"
    config_revision: "prod-config-45"
    contract_version: "orders.created:1.4.0"
    output_mode: staging_then_promote
    idempotency_key: order_id
    run_namespace: recovery_REC_2026_014
  validation:
    require_unique_business_keys: true
    require_currency_reconciliation: true
    require_no_unapproved_schema_change: true
    consumer_approval_required: true
  rollback:
    target_pre_change_snapshot_ref: "snapshot://silver.orders_final/803"
  status: DRAFT
~~~

Giá trị **artifact_digest_ref** trong ví dụ là một đường tham chiếu mô tả; khi áp dụng thật phải ghim và xác minh **digest nội dung cụ thể**, không chỉ tên release có thể được cập nhật. Tham chiếu snapshot cần được giữ còn truy cập được trong suốt thời gian chạy và khả năng phục hồi dự kiến.

### 4.1. Một yêu cầu phục hồi phải có giới hạn

Tránh mô tả “chạy lại từ tháng trước đến nay” mà không nêu timezone, mốc bắt đầu/kết thúc, điều kiện chọn dữ liệu và trạng thái late arrival. Ví dụ:

- Chỉ các business date **14–15/12/2026 theo Asia/Ho_Chi_Minh**.
- Chỉ nguồn **orders** và các transform downstream đã được xác nhận.
- Chỉ phiên bản schema và source snapshot được ghim, hoặc một tập phiên bản tương thích được chỉ định.
- Chỉ quyền ghi **candidate/staging** cho đến khi quality gate đạt.
- Không phát lại event nghiệp vụ ra những topic, API hay webhook có tác dụng phụ.

Nếu nguồn đang biến động trong lúc backfill, dùng **snapshot bất biến** hoặc cơ chế cô lập đọc phù hợp. Nếu không, chạy lại cùng tham số có thể thu được các đầu vào khác nhau và không thể so kết quả đáng tin.

## 5. Khoanh vùng bằng lineage, cửa sổ thời gian và ID

Trước khi sửa, dựng đường phụ thuộc:

~~~mermaid
flowchart LR
    A[App / CDC / API] --> B[Raw event / archive]
    B --> C[Bronze]
    C --> D[Spark / dbt transform]
    D --> E[Silver]
    E --> F[Gold]
    F --> G[BI / API / ML]
    F --> H[Export / partner]
    C -. bằng chứng .-> I[Recovery inventory]
    E -. bằng chứng .-> I
    F -. bằng chứng .-> I
~~~

Một bảng gold bị sai không có nghĩa chỉ bảng gold phải sửa. Ngược lại, nếu bronze và silver đúng, sửa từ bronze có thể tốn tài nguyên không cần thiết và thêm rủi ro. Tìm **điểm đầu tiên dữ liệu lệch khỏi kỳ vọng** và **mọi consumer đã nhìn thấy sai lệch**.

### 5.1. Event time không đồng nghĩa ingestion time

Với đơn hàng, có thể tồn tại:

- **occurred_at**: thời điểm đặt hàng theo nghiệp vụ;
- **source_updated_at**: thời điểm đối tượng được cập nhật trong hệ nguồn;
- **ingested_at**: thời điểm sự kiện vào lakehouse;
- **processed_at**: thời điểm transform xử lý;
- **published_at**: thời điểm bản ghi ra data product.

Backfill cho **ngày đơn hàng** thường lọc theo business date của **occurred_at**, nhưng cũng phải xét những cập nhật hoặc sự kiện đến muộn với **ingested_at** nằm ngoài khoảng ngày. Chỉ quét input của ngày cần tính theo ingestion time có thể bỏ sót những sự kiện đúng ngày nghiệp vụ nhưng đến sau.

### 5.2. Lưu tập ID ảnh hưởng thay vì chỉ lưu số đếm

Hai bảng cùng có 100.000 dòng chưa chắc chứa cùng 100.000 đơn. Nên có các phép đối chiếu:

\[
\text{MissingIDs} = \text{ExpectedIDs} \setminus \text{ActualIDs}
\]

\[
\text{UnexpectedIDs} = \text{ActualIDs} \setminus \text{ExpectedIDs}
\]

So cả **khóa phân biệt**, **giá trị tương ứng với khóa**, **phiên bản cập nhật** và **trạng thái nghiệp vụ**. Nếu chỉ biết chênh 4.000 dòng, không thể phân biệt 4.000 đơn thiếu với 2.000 đơn thiếu cộng 2.000 đơn trùng.

Nếu pipeline có nhiều hàng cho một order_id (ví dụ ledger sự kiện hoặc SCD Type 2), phải dùng **khóa theo đúng grain**: event_id, order_id+version hoặc order_id+valid_from, thay vì mặc định order_id luôn duy nhất.

### 5.3. Tình huống quyền riêng tư và thời hạn lưu giữ

Replay từ raw archive có thể vô tình **khôi phục dữ liệu đã xóa hoặc được hạn chế xử lý** theo chính sách. Trước khi backfill, kiểm tra **tombstone, yêu cầu xóa, retention, danh sách loại trừ và purpose/permission** đang có hiệu lực. Phục hồi độ tin cậy không được vô hiệu hóa kiểm soát bảo vệ dữ liệu.

## 6. Idempotency: nền tảng để chạy lại an toàn

Một phép ghi **idempotent** tạo cùng trạng thái đích nếu được áp dụng lại với **cùng một input, cùng quy tắc và cùng phiên bản tham chiếu**. Trong xử lý phân tán, retry và crash là việc có thể xảy ra; vì thế thiết kế không được phụ thuộc vào giả định task chỉ chạy đúng một lần.

### 6.1. Những pattern thường dùng

| Pattern | Tác dụng | Điều kiện cẩn thận |
| --- | --- | --- |
| **Insert-if-not-exists theo event_id** | Ngăn thêm trùng sự kiện vào kho append-only | Event ID phải ổn định; không được nuốt bản sửa hợp lệ |
| **MERGE/UPSERT theo business key + version** | Cập nhật trạng thái mới nhất, thêm record còn thiếu | Tránh bản cũ ghi đè bản mới; source cần một hàng quyết định cho mỗi key |
| **Replace partition bằng candidate đã kiểm chứng** | Tính lại partition lịch sử một cách dứt khoát | Ranh giới partition chính xác; publish nguyên tử nếu công nghệ hỗ trợ |
| **Deterministic transform từ snapshot** | Tái tạo kết quả có thể so sánh | Ghim đầu vào và những phụ thuộc ngoài |
| **Processed-event ledger** | Ghi nhận sự kiện đã áp dụng | Ledger và side effect phải có cơ chế nhất quán |

Ví dụ **không idempotent**: mỗi lần chạy lại cộng **amount = amount + 100.000** vào bảng đích. Nếu task retry hai lần, số tiền tăng hai lần. Ví dụ **có thể idempotent**: tính **amount_correct = normalize(raw_amount, version)** rồi ghi đè giá trị chuẩn theo khóa và version, với điều kiện các bước chọn nguồn và quy tắc là xác định.

### 6.2. Sự kiện có thứ tự và cập nhật muộn

Với CDC, một customer có thể trải qua:

~~~text
order 842, version 3: CREATED
order 842, version 4: PAID
order 842, version 5: CANCELLED
~~~

Nếu phát lại version 3 sau version 5 rồi UPSERT chỉ theo order_id mà không xét version, trạng thái có thể bị kéo ngược từ **CANCELLED** về **CREATED**.

Chọn quy tắc ordering dựa trên **source sequence/LSN, transaction position hoặc version đáng tin**, không mặc định dùng ingestion timestamp làm thứ tự nghiệp vụ. Khi thiếu thứ tự chắc chắn, cần chính sách conflict resolution và đánh dấu trường hợp không thể tự quyết định.

### 6.3. Exactly-once: xác định phạm vi bảo đảm

Một engine có thể hỗ trợ bảo đảm xử lý hoặc commit trong phạm vi cụ thể, nhưng **exactly-once end-to-end** còn phụ thuộc sink, transaction, checkpoint, idempotent writes và side effects ngoài hệ. Hai sink độc lập như warehouse và API email **không tự nhiên commit nguyên tử cùng nhau**.

Khi replay:

- Giữ **event_id**, **source partition/offset** hoặc CDC sequence.
- Tách **analytics replay** khỏi publish trở lại topic nghiệp vụ nếu không được phép.
- Dùng MERGE/unique constraint hoặc cơ chế chống trùng tương ứng.
- Đánh giá giao dịch nhiều đích, retry sau timeout và tình huống “đã ghi thành công nhưng client chưa nhận ACK”.

## 7. Replay streaming có trạng thái: offset, checkpoint và watermark

Trong streaming, phát lại không chỉ là thay offset đầu vào. Một job có thể dùng **checkpoint** để lưu vị trí đã tiêu thụ, watermark, state của phép JOIN/aggregation, thông tin commit và tiến độ sink.

### 7.1. Câu hỏi bắt buộc trước khi phát lại

1. **Nguồn còn giữ sự kiện không?** Broker retention, raw archive, snapshot hoặc log CDC có phủ đủ offset/time range?
2. **Checkpoint hiện có chứa gì?** Nếu thay code hoặc query stateful, checkpoint cũ còn tương thích không?
3. **Có consumer nào sẽ bị ảnh hưởng?** Reset consumer group chung có thể khiến các ứng dụng khác nhận lại event.
4. **Sink có idempotent không?** Replay sẽ ghi thêm dòng hay cập nhật bản đã có theo khóa?
5. **Late event và watermark** được xử lý thế nào? Cửa sổ cũ có còn được phép sửa?
6. **Có side effect không?** Webhook, billing, email, alert hay external API có được gọi lại?
7. **Dữ liệu nhạy cảm hoặc tombstone** cần loại khỏi kết quả phục hồi theo policy nào?

### 7.2. Pattern nhánh khôi phục biệt lập

~~~mermaid
flowchart TD
    A[Input event / raw archive] --> B[Live consumer]
    A --> C[Recovery consumer biệt lập]
    B --> D[Live silver / serving]
    C --> E[Recovery checkpoint riêng]
    E --> F[Candidate silver / gold]
    F --> G{Reconciliation + quality gate}
    G -- Chưa đạt --> H[Giữ candidate và điều tra]
    G -- Đạt --> I[Promote / merge có kiểm soát]
    I --> J[Thông báo downstream và audit]
~~~

Nhánh khôi phục cần:

- **Consumer group hoặc trạng thái đọc riêng** khi cơ chế nguồn cho phép;
- **Checkpoint/state directory riêng** do orchestrator quản lý;
- **Đích staging/candidate riêng**, không ghi trực tiếp vào bảng live trong giai đoạn thử nghiệm;
- **Phạm vi offset/time window đã ghim**, metadata version và số đếm được ghi lại;
- **Danh tính dịch vụ có quyền hạn chế**, tránh cho nhánh phục hồi gửi lại tác vụ nghiệp vụ.

Không tự ý **xóa checkpoint** để bắt đầu lại: nếu sink đã có dữ liệu, thao tác này có thể tạo trùng; nếu job stateful, logic cửa sổ và thứ tự xử lý còn có thể thay đổi kết quả. Trong Spark Structured Streaming, khả năng tái sử dụng checkpoint phụ thuộc kiểu nguồn, phép biến đổi và thay đổi cấu trúc state; kế hoạch thay đổi phải được kiểm thử trên môi trường cô lập.

### 7.3. Vấn đề event time và replay tốc độ cao

Khi replay sự kiện lịch sử vào một job đang dùng thời điểm xử lý để chia cửa sổ, việc đẩy dữ liệu vài ngày vào một phút có thể thay đổi logic. Với nghiệp vụ yêu cầu tính theo ngày đặt hàng, dùng **event time** và quy tắc watermark/late arrival được thiết kế tương ứng. Đối với cửa sổ đã “chốt”, có thể phải chạy **batch backfill có chủ đích** thay vì ép stream live tiếp nhận lại event cũ.

## 8. Backfill batch cho lakehouse và warehouse

Backfill nên được xem như một **đợt phát hành dữ liệu**, không phải một lệnh SQL chạy tay rồi kết thúc.

### 8.1. Quy trình theo lô/partition

1. **Khóa nguồn tham chiếu:** source snapshot ID, schema/contract version, code artifact, cấu hình.
2. **Chọn phạm vi nhỏ nhất đủ khắc phục:** các business date, region hoặc tập ID bị ảnh hưởng.
3. **Chụp trạng thái đích trước sửa:** snapshot, row counts, checksum/histogram, quyền và lịch publish.
4. **Chạy vào staging:** giữ các partition/ID chưa liên quan ở trạng thái không thay đổi.
5. **Validate candidate:** schema, unique keys, source-to-target reconciliation, tổng tiền theo currency, null/invalid rate.
6. **Canary hoặc xử lý theo đợt:** kiểm tra một partition đại diện, mở rộng phạm vi khi đạt.
7. **Promote có kiểm soát:** dùng transaction hoặc atomic table/snapshot swap nếu engine hỗ trợ; nếu không, có cơ chế bảo vệ người đọc giữa lúc cập nhật.
8. **Đối soát sau publish và thông báo consumer:** kiểm tra view/dashboard/cache/export đã cập nhật và công bố thời điểm có dữ liệu đúng.

Không phải engine lakehouse nào cũng hỗ trợ **giao dịch nguyên tử xuyên nhiều bảng và hệ ngoài**. Ví dụ, cập nhật bảng silver và refresh dashboard downstream có thể xảy ra ở hai thời điểm. Cần thiết kế versioned release và gate để tránh consumer đọc trạng thái nửa cũ nửa mới.

### 8.2. Cửa sổ backfill và watermark

Với mô hình incremental, một lỗi phổ biến là dùng điều kiện **source.updated_at > max(target.updated_at)** rồi cho rằng mọi dữ liệu cũ đã đủ. Sự kiện đến muộn có updated_at không lớn hơn watermark, hoặc chỉnh sửa dữ liệu lịch sử có thể không được đọc.

Các chiến lược:

- **Sliding lookback:** đọc lại một khoảng gần nhất rồi MERGE theo khóa; phải biết thời gian trễ lớn nhất được hỗ trợ.
- **Explicit historical interval:** đọc đúng cửa sổ bị ảnh hưởng và toàn bộ cập nhật đến mốc chụp nguồn.
- **Change table/CDC sequence:** nhận diện bản ghi cần sửa theo vị trí thay đổi đáng tin cậy.
- **Full partition recompute:** xây lại partition từ dữ liệu nguồn đủ và promote nguyên partition.

Chọn phương án theo **grain, quy tắc cập nhật và độ phủ của nguồn**. Một bản ghi có business date 14/12 được sửa vào 17/12 có thể phải xuất hiện trong kết quả backfill của 14/12 dù event update nằm ngoài khoảng ngày đó.

### 8.3. SCD và dữ liệu lịch sử có hiệu lực

Nếu bảng sử dụng **SCD Type 2**, không thể MERGE mọi thay đổi chỉ theo customer_id vì sẽ làm mất lịch sử. Cần quản lý **valid_from, valid_to, version/sequence**, quy tắc đóng/mở phiên bản, không chồng lấn và xử lý sự kiện đến lệch thứ tự.

Với reporting theo snapshot lịch sử, một correction có thể yêu cầu cập nhật **các bản ghi dẫn xuất cho nhiều ngày** do thay đổi mốc hiệu lực. Vì vậy phải phân biệt:

- **Transaction time:** hệ thống biết thay đổi vào lúc nào;
- **Valid/effective time:** thay đổi có hiệu lực trong nghiệp vụ từ thời điểm nào.

## 9. Ví dụ SQL: MERGE dữ liệu sửa một cách có kiểm soát

Giả sử bảng **gold.fct_orders** có một hàng **cuối cùng** cho mỗi order_id, không phải ledger nhiều sự kiện. Candidate được xây từ source snapshot đã chốt và đã chạy rule chất lượng.

**Bước A: chuẩn hóa một hàng nguồn cho mỗi khóa.** Ví dụ SQL mang tính **minh họa theo dialect**, cần điều chỉnh cách MERGE, transaction và kiểu dữ liệu cho warehouse thực tế:

~~~sql
CREATE OR REPLACE TABLE recovery.candidate_orders AS
WITH ranked AS (
    SELECT
        order_id,
        amount_minor,
        currency,
        source_version,
        source_updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY source_version DESC,
                     source_updated_at DESC
        ) AS rn
    FROM recovery.raw_orders_snapshot
    WHERE business_date >= DATE '2026-12-14'
      AND business_date <  DATE '2026-12-16'
)
SELECT order_id, amount_minor, currency,
       source_version, source_updated_at
FROM ranked
WHERE rn = 1;
~~~

**Điều kiện bắt buộc:** thứ tự ở cửa sổ ROW_NUMBER phải **xác định được một bản ghi thắng duy nhất**. Nếu source_version và source_updated_at có thể bằng nhau, bổ sung **source sequence/LSN** hoặc quy tắc xử lý xung đột; không để engine tùy ý chọn row. Trong production, candidate cần được gắn **recovery_id**, business date và input snapshot metadata; quản lý truy cập vùng recovery.

**Bước B: kiểm tra candidate trước khi ghi.**

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS null_keys,
    SUM(CASE WHEN amount_minor < 0 OR amount_minor IS NULL
             THEN 1 ELSE 0 END) AS invalid_amount_rows
FROM recovery.candidate_orders;

SELECT currency,
       COUNT(*) AS orders,
       SUM(amount_minor) AS total_amount_minor
FROM recovery.candidate_orders
GROUP BY currency;
~~~

Chỉ khi xác nhận đủ phạm vi, không có khóa trùng/NULL và số tiền đúng mới chuyển sang publish. **COUNT(DISTINCT)** không đếm NULL; cần nhìn **null_keys** riêng. Nếu dữ liệu có nhiều currency, không cộng tất cả amount_minor thành một số tiền “doanh thu” duy nhất.

**Bước C: MERGE ở đích sau phê duyệt.**

~~~sql
MERGE INTO gold.fct_orders AS target
USING recovery.candidate_orders AS source
ON target.order_id = source.order_id
WHEN MATCHED
     AND source.source_version >= target.source_version
THEN UPDATE SET
    amount_minor = source.amount_minor,
    currency = source.currency,
    source_version = source.source_version,
    source_updated_at = source.source_updated_at
WHEN NOT MATCHED
THEN INSERT (
    order_id, amount_minor, currency,
    source_version, source_updated_at
)
VALUES (
    source.order_id, source.amount_minor, source.currency,
    source.source_version, source.source_updated_at
);
~~~

**Các giới hạn cần nhớ:**

- Đây là **mẫu logic**, không phải script production sẵn chạy. Cú pháp MERGE, ràng buộc và transaction khác giữa Delta, Iceberg, BigQuery, Snowflake và các engine khác.
- Khi **source_version bằng nhau** nhưng giá trị đích/nguồn mâu thuẫn, không được mặc định ghi đè im lặng; cần quy tắc conflict hoặc hash/sequence rõ ràng.
- Một candidate **chỉ gồm các record cần sửa** sẽ không tự xóa những record sai đã xuất ở đích mà không có trong candidate. Cần lập kế hoạch delete/tombstone có phạm vi và quyền phê duyệt riêng.
- Nếu cùng order_id xuất hiện trong nhiều business date do điều chỉnh, chỉ MERGE theo order_id phải được xác nhận phù hợp với grain và quy tắc chuyển partition.
- Không cập nhật trực tiếp production khi chưa có snapshot trước sửa và khả năng đối soát, trừ phương án xử lý khẩn cấp đã được phê duyệt.

### 9.1. Sửa đúng bản ghi chưa đủ để sửa báo cáo tổng hợp

Sau MERGE vào **fct_orders**, bảng **gold.sales_daily** đã tính tổng có thể vẫn chứa kết quả sai. Cần xác định các partition aggregate cần rebuild và áp dụng **candidate → test → promote** tiếp. Một correction đúng tại silver/gold chi tiết nhưng quên mart hoặc cache downstream vẫn là phục hồi chưa hoàn tất.

## 10. Ví dụ Spark: xây candidate từ snapshot

Ví dụ PySpark sau minh họa cách tạo bản ghi cuối cùng theo **order_id** trong phạm vi đã xác định. Giả sử source có **source_sequence** ổn định và duy nhất trong mỗi chuỗi cập nhật của order; nếu không, cần quy tắc xử lý xung đột riêng.

~~~python
from pyspark.sql import functions as F
from pyspark.sql.window import Window

spark.conf.set("spark.sql.session.timeZone", "UTC")

# Trong production, dùng snapshot/version nguồn đã ghim khi đọc.
raw = spark.table("recovery.raw_orders_snapshot")

affected = raw.where(
    (F.col("business_date") >= F.lit("2026-12-14"))
    & (F.col("business_date") < F.lit("2026-12-16"))
)

order_window = (
    Window.partitionBy("order_id")
    .orderBy(
        F.col("source_sequence").desc(),
        F.col("source_updated_at").desc(),
    )
)

candidate = (
    affected
    .withColumn("_rn", F.row_number().over(order_window))
    .where(F.col("_rn") == 1)
    .drop("_rn")
)

quality = candidate.agg(
    F.count("*").alias("rows_total"),
    F.countDistinct("order_id").alias("distinct_order_ids"),
    F.sum(F.col("order_id").isNull().cast("long")).alias("null_order_ids"),
    F.sum(
        (
            F.col("amount_minor").isNull()
            | (F.col("amount_minor") < 0)
        ).cast("long")
    ).alias("invalid_amount_rows"),
)

# Chỉ ghi vào vùng candidate/recovery có quyền hạn chế.
# Đọc và kiểm tra quality trước khi thực hiện publish/MERGE.
~~~

Trong code thực, trước khi chạy cần kiểm tra **schema, timezone và dữ liệu hợp lệ**. Điều kiện trên chỉ chọn các row có business_date trong hai ngày; **nếu một cập nhật đến muộn có business_date khác hoặc phải điều chỉnh partition cũ, phải mở rộng/định nghĩa lại tập affected**. Đừng trình bày đoạn mã như giải pháp đầy đủ cho mọi CDC stream.

### 10.1. Vì sao phải ghim snapshot?

DataFrame của Spark thường **lazy**: nhiều action đọc dữ liệu vào những thời điểm khác nhau. Nếu nguồn thay đổi hoặc retry trong lúc đo quality và ghi candidate, kết quả có thể không giống nhau. Dùng snapshot/version bất biến (nếu source hỗ trợ) hoặc materialize một input cố định với metadata rõ ràng trước khi tính.

Phép COUNT, checksum và MERGE phải so **cùng phiên bản candidate**, không gọi lại một query động khác để “chứng minh” kết quả đã xuất.

## 11. dbt incremental và backfill dữ liệu lịch sử

dbt thường dùng incremental model để chỉ xử lý phần nguồn mới hoặc thay đổi. Lợi ích là tiết kiệm tài nguyên, nhưng khi logic cũ sai, chỉ chạy **dbt build** thông thường có thể bỏ qua toàn bộ hàng lịch sử.

Các lựa chọn về mặt thiết kế:

- **Incremental selective backfill:** cho phép chạy một phạm vi ngày/ID đã duyệt, sau đó MERGE vào bảng đích với unique_key/strategy phù hợp.
- **Rebuild candidate:** tạo một bảng staging theo code đã sửa, chạy test, rồi thay thế/publish bằng phương thức phù hợp của adapter.
- **Full refresh có kiểm soát:** chỉ khi phạm vi, kích thước, SLA, consumer và rollback cho phép; không dùng như phản xạ mặc định với bảng lớn hoặc đang phục vụ.

Ví dụ model dbt **minh họa**, cần điều chỉnh cú pháp/cơ chế theo phiên bản dbt và adapter thực tế:

~~~sql
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='merge'
) }}

WITH source_orders AS (
    SELECT order_id, business_date, amount_minor, currency,
           source_version, source_updated_at
    FROM {{ ref('stg_orders_canonical') }}
    WHERE 1 = 1
    {% if var('recovery_start', none) is not none
          and var('recovery_end', none) is not none %}
      AND business_date >= CAST('{{ var("recovery_start") }}' AS DATE)
      AND business_date <  CAST('{{ var("recovery_end") }}' AS DATE)
    {% elif is_incremental() %}
      AND source_updated_at >= (
          SELECT COALESCE(MAX(source_updated_at),
                          CAST('1900-01-01' AS TIMESTAMP))
          FROM {{ this }}
      )
    {% endif %}
)
SELECT * FROM source_orders
~~~

**Đây không phải bản production hoàn chỉnh**: logic chọn latest version theo order_id, cách chống bản ghi cũ ghi đè mới, đảm bảo unique_key và cập nhật/xóa bản ghi đã thay partition cần được cài đặt/thử nghiệm riêng. dbt **unique_key không tự bảo đảm dữ liệu nguồn không trùng**; phải có tests và quy tắc dedup. Nếu tham số recovery không được cấp đủ cặp, cần fail validation thay vì ngầm chạy incremental thông thường.

Đối với lệnh chạy trên production, nên tạo một **orchestrated recovery job** có scope và approval, không cho người vận hành truyền tùy ý khoảng ngày hoặc bật full-refresh trên data product đang phục vụ mà không qua gate.

## 12. Thiết kế workflow vận hành: dry run → canary → promote

Một recovery DAG minh họa:

~~~mermaid
flowchart TD
    A[Incident + approved recovery manifest] --> B[Đóng băng scope và phiên bản]
    B --> C[Preflight: nguồn, quyền, retention, snapshot]
    C --> D[Dry run + ước lượng cost/ảnh hưởng]
    D --> E{Điều kiện an toàn đạt?}
    E -- Không --> F[Dừng, sửa kế hoạch]
    E -- Có --> G[Canary nhỏ vào candidate]
    G --> H[Reconcile source/candidate]
    H --> I{Canary đạt?}
    I -- Không --> F
    I -- Có --> J[Backfill theo từng wave]
    J --> K[Quality + row-level diff]
    K --> L{Gate đạt và được duyệt?}
    L -- Không --> M[Giữ candidate / rollback wave]
    L -- Có --> N[Promote được kiểm soát]
    N --> O[Kiểm tra downstream, thông báo consumer]
    O --> P[Đóng với bằng chứng + test hồi quy]
~~~

### 12.1. Preflight

Trước khi chạy:

1. Xác minh owner và người phê duyệt của data product.
2. Kiểm tra phạm vi không vượt quá sự cố; không xâm phạm ngoài tenant/region/partition được duyệt.
3. Kiểm tra nguồn đủ dữ liệu, schema/contract và retention/tombstone.
4. Ghim artifact digest, config revision, input snapshot/offset và expected output.
5. Chụp trạng thái trước sửa hoặc chuẩn bị đường đảo ngược có thể áp dụng.
6. Xác nhận quota, tải hệ thống, cửa sổ chạy, cạnh tranh với ingestion live và giới hạn truy cập.
7. Thiết lập metric/alert cho quá trình recovery, kế hoạch dừng và người trực sự cố.

### 12.2. Dry run và canary

**Dry run** không nên ghi vào bảng phục vụ consumer. Nó có thể kiểm tra syntax, source existence, partition count, quyền, kế hoạch thực thi, dung lượng và một phần kết quả mẫu. Nếu “dry run” chỉ là print SQL mà không có đối soát, nó chưa đủ để bảo đảm an toàn.

**Canary** xử lý một partition hoặc nhóm ID đại diện, bao gồm các ca biên (NULL, duplicate, bản cập nhật muộn). Kiểm tra input/output trên chính phần nhỏ này. Chỉ khi canary đạt mới mở rộng sang wave tiếp theo.

### 12.3. Phân wave và resume

Chạy toàn bộ một năm dữ liệu trong một transaction khổng lồ có thể tạo khóa lâu, chi phí cao và tăng vùng rủi ro. Chia thành **wave** có:

- Wave ID, khoảng ngày hoặc tập ID riêng, trạng thái **PENDING/RUNNING/VALIDATED/PROMOTED/FAILED**.
- Input snapshot và code/config version ổn định qua các wave.
- Phép kiểm tra sau từng wave; giới hạn concurrency và tài nguyên.
- Checkpoint **của workflow recovery** lưu wave đã commit (khác checkpoint streaming live).
- Khả năng resume từ wave chưa xong, không lặp side effects và không đánh dấu thành công trước khi output commit.

Nếu dữ liệu của nhiều wave liên quan nhau (aggregate xuyên ngày, SCD, join tham chiếu thay đổi), phải xác định **ranh giới phụ thuộc**. Không tự giả định mọi partition độc lập.

## 13. Cổng kiểm tra trước và sau publish

Để chứng minh sửa đúng, nên có cả **kiểm tra ở mức bản ghi** và **kiểm tra ảnh hưởng nghiệp vụ**.

| Loại gate | Phép đo | Lỗi muốn bắt |
| --- | --- | --- |
| **Input coverage** | Số ID/source sequence được lấy đủ, snapshot đúng | Backfill bỏ sót dữ liệu nguồn |
| **Schema/contract** | Tên/kiểu/NULL/giá trị và version đúng | Parser/cast sai hoặc breaking change |
| **Grain & uniqueness** | Một hàng cho mỗi key ở bảng final | Retry và JOIN gây trùng |
| **Row-level difference** | Missing/unexpected IDs, giá trị thay đổi, version | Sửa nhầm hoặc bỏ sót record |
| **Business reconciliation** | Tổng tiền theo currency, ngày, trạng thái và region | Sai đơn vị hoặc phép tính |
| **Completeness/freshness** | Partition/interval đã đủ và đúng SLA | Publish dữ liệu chưa kết thúc |
| **Downstream correctness** | Mart, dashboard, API, ML hoặc file liên quan | Chỉ sửa bảng trung gian |
| **Policy/privacy** | Không khôi phục bản ghi đã bị xóa hoặc hạn chế | Replay làm tái xuất dữ liệu nhạy cảm |
| **Operational impact** | Error rate, lock time, tài nguyên, lag, DLQ | Recovery làm gián đoạn pipeline live |

### 13.1. Cẩn thận với tổng số và hash

**Tổng số dòng khớp không bảo đảm cùng tập dữ liệu.** Tương tự, tổng tiền khớp có thể che hai lỗi đối ứng nhau. Nên so cả tập ID, tuple theo key, tổng theo segment và sample diff có bảo vệ dữ liệu. Hash/checksum giúp khoanh vùng nhưng phải dùng canonical serialization (kiểu dữ liệu, thứ tự trường, null, timezone, precision và chuẩn hóa chuỗi), tránh kết luận sai vì serialize khác nhau.

Khi có dữ liệu đa tiền tệ, không cộng các giá trị **amount_minor** từ VND và USD trực tiếp; cần nhóm theo currency hoặc dùng quy tắc quy đổi đã được duyệt với version tỷ giá.

### 13.2. Đối soát nguồn đích bằng SQL

Ví dụ tìm ID thiếu hoặc thừa, giả định **recovery.expected_orders** đã là nguồn chân lý được duyệt và **recovery.candidate_orders** là bản ứng viên:

~~~sql
SELECT 'MISSING_IN_CANDIDATE' AS difference_type, e.order_id
FROM recovery.expected_orders e
WHERE NOT EXISTS (
    SELECT 1
    FROM recovery.candidate_orders c
    WHERE c.order_id = e.order_id
)
UNION ALL
SELECT 'UNEXPECTED_IN_CANDIDATE' AS difference_type, c.order_id
FROM recovery.candidate_orders c
WHERE NOT EXISTS (
    SELECT 1
    FROM recovery.expected_orders e
    WHERE e.order_id = c.order_id
);
~~~

Truy vấn trên không bắt được **giá trị khác nhau ở cùng order_id**; phải thêm so sánh field/hash và version. Trước đó cần kiểm tra mỗi bảng có **unique business key** theo grain, nếu không EXISTS có thể che duplicate.

## 14. Kiểm soát quyền, audit và thông báo consumer

Recovery thường cần quyền ghi vào dữ liệu lịch sử và truy cập nguồn thô, nên có rủi ro cao hơn job hàng ngày.

- Dùng **service identity riêng hoặc quyền giới hạn theo phạm vi**, tránh tài khoản admin chung.
- Approval và thay đổi cấu hình phải được ghi nhận; người đề nghị, người phê duyệt và người chạy có thể khác nhau tùy chính sách.
- Bằng chứng chứa **run ID, code/config/snapshot version, affected assets, quality results, trạng thái từng wave, thời điểm publish và owner ký nhận**.
- Không gửi payload PII hay dữ liệu thô vào alert, ticket, log hoặc báo cáo công khai; dùng tham chiếu có kiểm soát quyền.
- Sau phục hồi, rà soát snapshot/recovery staging, file tạm và quyền đặc biệt; thực hiện retention/cleanup theo chính sách.

Nếu consumer đã nhìn thấy dữ liệu sai, thông báo cần nêu **khoảng ảnh hưởng, phiên bản đã sửa, mức độ tin cậy, hành động cần thực hiện** (refresh cache, tải lại báo cáo, thay file export) và thời điểm có thể sử dụng lại. Không đánh dấu sự cố **CLOSED** chỉ vì job recovery báo SUCCESS.

### 14.1. Trạng thái vận hành đề xuất

~~~text
DETECTED → SCOPED → APPROVED → CANDIDATE_BUILT
         → RECONCILED → PROMOTED → DOWNSTREAM_VERIFIED → CLOSED
~~~

Nếu thất bại:

~~~text
FAILED / PAUSED → INVESTIGATING → REVISED_PLAN → REAPPROVED
~~~

Tránh chuyển trạng thái từ **RUNNING** thẳng sang **CLOSED** mà bỏ bước xác minh dữ liệu, nhất là khi có consumer bên ngoài.

## 15. Bài thực hành: khôi phục bảng đơn hàng lịch sử

**Bối cảnh giả định:** Hệ thống xử lý đơn hàng dùng một bảng **gold.fct_orders** với **một hàng cho mỗi order_id**, giá trị tiền tệ ở đơn vị **VND** sau khi đã áp quy tắc nghiệp vụ. Ngày nghiệp vụ **14/12/2026** có dữ liệu bị sai. Nguồn chân lý là một **snapshot bronze bất biến** đã được kiểm chứng, từ đó xây được tập canonical chứa **100.000 order_id phân biệt**.

Dữ kiện:

- Raw snapshot có **103.200 dòng** do có **3.200 lần giao nhận lặp**; sau dedup theo khóa/version đúng, canonical có **100.000 đơn**.
- Gold hiện có **96.000 order_id phân biệt** và không có duplicate ở bảng gold.
- So tập ID với canonical cho thấy **4.000 đơn thiếu**, trong đó **3.000** bị bỏ do filter sai trong Spark và **1.000** đến muộn nhưng giờ đã có đủ trong snapshot.
- Trong **96.000 đơn đã tồn tại**, có **600 đơn** có số tiền sai; tổng tiền các đơn này đang **cao hơn giá trị canonical đúng 20.000.000 VND**.
- Tổng số tiền đang ghi ở gold là **11.540.000.000 VND**.
- Tổng số tiền canonical của **4.000 đơn thiếu** là **480.000.000 VND**.
- Tổng tiền canonical kỳ vọng của 100.000 đơn là **12.000.000.000 VND**.
- Nhóm muốn xây candidate từ snapshot, thử trên một tập canary, rồi MERGE idempotent vào bảng cuối sau khi đã duyệt. Bảng **gold.sales_daily** tổng hợp từ fct_orders và một **file đối tác** đã được xuất trước khi phát hiện sự cố.

**Giả định bổ sung:** mọi đơn đều cùng đơn vị tiền được mô tả ở trên; 600 đơn sai có cùng khóa trong canonical; canonical xác định một trạng thái cuối cho mỗi order_id; không có lệnh xóa hợp lệ hoặc thay đổi ngoài phạm vi phải áp dụng. Tất cả số liệu chỉ phục vụ bài tập.

### Nhiệm vụ

1. Tính tỷ lệ thiếu order_id của gold so với canonical và tỷ lệ bản ghi raw lặp trên tổng raw; phân biệt raw rows và business keys.
2. Nếu chỉ **INSERT** 4.000 đơn thiếu mà không sửa 600 đơn sai, gold có bao nhiêu đơn và tổng tiền bao nhiêu? Giá trị này sai so với canonical bao nhiêu?
3. Sau khi vừa INSERT đơn thiếu vừa sửa đúng 600 đơn sai bằng MERGE idempotent, dự kiến số đơn và tổng tiền bằng bao nhiêu?
4. Vì sao chạy lại MERGE với **cùng input snapshot và cùng logic** không được làm tăng số dòng hay tổng tiền? Nêu điều kiện bảo đảm.
5. Thiết kế **recovery manifest** tối thiểu cho ngày 14/12/2026: phạm vi, nguồn, phiên bản, đích candidate, phép kiểm tra và cơ chế quay lui.
6. Lập thứ tự xử lý **gold.fct_orders**, **gold.sales_daily** và **file đối tác**; nêu khi nào được thông báo dữ liệu đã phục hồi cho consumer.
7. Nếu Kafka chỉ còn giữ 7 ngày sự kiện nhưng ngày cần phục hồi đã qua 10 ngày, bạn có được reset offset để replay từ Kafka không? Phương án nào khả thi hơn?
8. Giả sử canary phát hiện 20 đơn có source_version bằng nhau nhưng **amount_minor** khác nhau. Bạn nên làm gì trước khi merge?

### Gợi ý tự đối chiếu

**Câu 1.** Tỷ lệ thiếu = **4.000 / 100.000 = 4%**. Có **3.200 / 103.200 ≈ 3,10%** raw rows là giao nhận lặp theo giả định; không trộn metric “raw record duplicate share” với “missing business key rate”. Canonical sau dedup có 100.000 khóa phân biệt.

**Câu 2.** Chỉ chèn 4.000 đơn thiếu: số đơn = **96.000 + 4.000 = 100.000**. Tổng tiền = **11.540.000.000 + 480.000.000 = 12.020.000.000 VND**, tức **cao hơn 20.000.000 VND** so với canonical.

**Câu 3.** Sửa 600 đơn hiện đang cao hơn nguồn đúng 20.000.000 VND sẽ giảm tổng tiền xuống **12.000.000.000 VND**, số đơn giữ **100.000**. Kiểm tra tổng theo đơn vị và tập ID, không chỉ so tổng toàn bảng.

**Câu 4.** Sau lần chạy đầu, mọi khóa đã tồn tại; MERGE lần hai phải **UPDATE theo giá trị canonical** hoặc bỏ qua record cùng version/value, không tiếp tục cộng tiền hoặc INSERT bản sao. Điều kiện gồm nguồn đã dedup xác định, khóa đích unique, version/order hợp lệ, cùng snapshot và logic, giao dịch/commit cùng cơ chế retry an toàn.

**Câu 5.** Manifest cần **business_date 2026-12-14**, timezone, canonical snapshot ID, code artifact digest, contract/schema version, recovery_id, target staging, 100.000 khóa và tổng tiền canonical dự kiến, quality gates, snapshot đích trước sửa, approvals, quyền và trạng thái từng wave.

**Câu 6.** Kiểm tra và promote **fct_orders** đã sửa, sau đó tính lại **sales_daily** cho phạm vi phụ thuộc và đối soát; cuối cùng tạo file thay thế/đính chính cho đối tác và thông báo người nhận. Nếu tạm giữ publish, phải diễn giải rõ data product nào chưa sẵn sàng. Chỉ đánh dấu phục hồi hoàn tất sau khi downstream đã được xác minh và chủ sở hữu chấp thuận.

**Câu 7.** **Không thể dựa vào offset đã quá retention** để lấy dữ liệu không còn trên Kafka. Dùng **raw snapshot/archive** đầy đủ và được phép truy cập, sau đó backfill cô lập với idempotent writes. Nếu không có nguồn còn tồn tại, phải báo giới hạn khôi phục thay vì tự tuyên bố đủ dữ liệu.

**Câu 8.** **Dừng canary/giữ candidate**, xác minh source sequence hoặc quy tắc conflict resolution với producer; không để ROW_NUMBER chọn ngẫu nhiên khi hai bản ghi có cùng thứ tự nhưng khác giá trị. Chỉ chạy MERGE sau khi có quy tắc được duyệt và kiểm thử.

## 16. Những sai lầm cần tránh

1. **Reset checkpoint live khi chưa phân tích state:** có thể tạo trùng, bỏ sót hoặc làm hỏng aggregation theo event time. Dùng nhánh phục hồi biệt lập.
2. **Chạy lại toàn lịch sử không giới hạn:** tốn tài nguyên, gây tranh chấp với live job và mở rộng vùng ảnh hưởng. Khoanh vùng bằng lineage và affected IDs.
3. **Xóa/overwrite bảng trực tiếp trước khi kiểm tra:** nếu tính lại lỗi, không còn trạng thái phục hồi. Dùng candidate và snapshot trước sửa.
4. **Nhầm code rollback với data rollback:** code cũ không tự sửa dữ liệu đã xuất. Lập kế hoạch correction và thông báo consumer.
5. **Thêm bản ghi để “bù số lượng”:** count có thể đúng nhưng có duplicate hoặc dữ liệu sai. Đối soát set ID và giá trị.
6. **MERGE source có nhiều hàng cho cùng key:** dễ gây lỗi hoặc kết quả không xác định. Dedup theo quy tắc nghiệp vụ và kiểm tra uniqueness.
7. **Dùng ingestion time thay business time:** sự kiện đến muộn bị bỏ khỏi partition đúng kỳ. Phân biệt timestamp và quy định lookback.
8. **Reprocess ngoài hợp đồng/phiên bản:** schema/semantics thay đổi có thể biến dữ liệu cũ thành sai. Pin contract và test chuyển tiếp.
9. **Xem exactly-once của engine là bảo đảm cho email/webhook/API:** tác dụng phụ ngoài sink cần bảo vệ riêng; tránh phát lại topic nghiệp vụ.
10. **Bỏ qua SCD, tombstone và yêu cầu xóa:** phục hồi có thể làm sống lại dữ liệu không còn được phép giữ hoặc phá lịch sử hiệu lực.
11. **Chỉ kiểm tra số dòng:** không bắt được sai số tiền, khóa bị đổi, record thừa và thiếu bù trừ. Dùng tập ID, row diff và tổng theo segment.
12. **Đóng incident ngay khi job SUCCESS:** consumer và bản export cũ có thể vẫn sai. Đối soát downstream và xác nhận owner.
13. **Không version input/code/config:** lần chạy lại không thể giải thích vì sao kết quả đổi. Ghi snapshot, digest, schema, run và quality report.
14. **Không chặn replay đồng thời:** hai recovery job đè cùng partition với logic khác nhau tạo race condition. Dùng lock/coordination, phạm vi không chồng lấn và state machine.
15. **Cho rằng rollback snapshot luôn an toàn:** restore toàn bảng có thể xóa thay đổi hợp lệ sau mốc. Cần diff và phương án tái áp dụng thay đổi tốt.

## 17. Câu hỏi ôn tập

1. Replay khác backfill và correction như thế nào? Cho ví dụ một sự cố cần kết hợp cả ba.
2. Vì sao backfill theo business date không thể luôn chỉ lọc theo ingestion date?
3. Sự khác biệt giữa event_id, order_id và source sequence là gì khi thiết kế idempotency?
4. Một job streaming có checkpoint và stateful join. Vì sao không thể reset offset rồi coi dữ liệu sẽ tự đúng?
5. Khi nào dùng MERGE theo business key, khi nào cần version/history key hoặc thay partition?
6. Có thể chứng minh dữ liệu đã phục hồi bằng cách so số dòng và tổng tiền duy nhất không? Cần kiểm tra gì thêm?
7. Vì sao release mới chạy thành công không đồng nghĩa các bản export cũ đã được sửa?
8. Muốn phục hồi bảng có SCD Type 2, cần thêm các điều kiện nào về valid time và transaction time?
9. Nếu nguồn raw đã bị xóa hợp lệ theo retention hoặc yêu cầu chủ thể dữ liệu, có được phục hồi nó từ bản backup bất kỳ không?
10. Một kế hoạch recovery an toàn phải ghi những phiên bản, người phê duyệt và kết quả kiểm tra nào để có thể kiểm toán?

**Ghi nhớ:** Replay, backfill và correction đáng tin cậy không phải là “chạy lại cho đến khi job xanh”, mà là **một đợt phát hành dữ liệu có phạm vi, nguồn và phiên bản xác định, idempotency, kiểm soát trạng thái, đối soát và người chịu trách nhiệm**. Hãy dựng candidate từ đầu vào đáng tin, kiểm chứng trước khi promote, xử lý đầy đủ downstream và lưu bằng chứng để sự cố tương tự có thể được phát hiện và phòng ngừa trong DataOps.
