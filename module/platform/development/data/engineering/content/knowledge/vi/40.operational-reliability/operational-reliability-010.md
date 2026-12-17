# Phân tích nguyên nhân gốc và thực hiện hành động phòng ngừa

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **triệu chứng**, **tác nhân kích hoạt**, **cơ chế gây lỗi**, **nguyên nhân hệ thống** và **điều kiện góp phần** trong sự cố Data Engineering.
2. Thu thập chứng cứ từ orchestrator, Spark, dbt, Kafka/CDC, warehouse/lakehouse, data quality, logs, metrics và lineage để lập dòng thời gian sự cố có thể kiểm chứng.
3. Dùng phân tích chuỗi nhân quả, **5 Whys**, sơ đồ xương cá và cây lỗi đúng giới hạn; kiểm tra giả thuyết thay vì mặc định lời giải thích xuất hiện đầu tiên là nguyên nhân.
4. Viết postmortem tập trung vào cải thiện hệ thống, phân biệt **khôi phục hiện tại** với **sửa lỗi lâu dài** và **ngăn tái diễn**.
5. Xây dựng và theo dõi kế hoạch **Corrective and Preventive Actions (CAPA)** có người chịu trách nhiệm, mức ưu tiên, thời hạn, điều kiện nghiệm thu và bằng chứng hiệu quả.
6. Phân tích ca retry không idempotent trong Spark/Airflow làm doanh thu bị nhân đôi, đề xuất quy trình sửa dữ liệu an toàn và kiểm thử hồi quy.

## 1. Độ tin cậy vận hành là khả năng phát hiện, phục hồi và học từ sự cố

Trong mô-đun **DATA_ENGINEERING**, pipeline có thể thu thập dữ liệu theo lô hoặc thời gian thực, biến đổi bằng Spark/dbt, lưu trong kho dữ liệu hay lakehouse, điều phối bằng Airflow và được quan sát bằng công cụ DataOps. Những pipeline này có thể chạy hàng nghìn lần mà không gặp lỗi, nhưng một lần retry sai cách vẫn làm dữ liệu kinh doanh bị trùng và báo cáo không đáng tin.

Giả sử dashboard báo doanh thu ngày tăng gấp đôi. Có nhiều khả năng:

- Hệ thống bán hàng thực sự có lượng đơn tăng mạnh.
- CDC phát lại những bản ghi đã được xử lý, trong khi bước hợp nhất không loại trùng.
- Spark ghi đích thành công nhưng tiến trình không nhận được xác nhận, Airflow retry và ghi thêm lần hai.
- dbt join với dimension có khóa không duy nhất, dẫn đến nhân bản dòng.
- Hệ thống BI đổi định nghĩa doanh thu hoặc đang hiển thị một bản cache sai.

**Một triệu chứng không chỉ ra duy nhất một nguyên nhân.** Việc thấy “doanh thu x2” rồi kết luận “Spark chạy hai lần” là một giả thuyết cần kiểm chứng, không phải phân tích nguyên nhân gốc.

Mục tiêu của **Root Cause Analysis (RCA)** là tìm ra những điều kiện/cơ chế có thể kiểm chứng và **có thể tác động để giảm khả năng tái diễn hoặc giảm hậu quả**, thay vì chỉ nêu tác vụ cuối cùng bị lỗi. Với hệ thống phân tán, sự cố thường có nhiều nguyên nhân góp phần; không cần ép mọi hiện tượng thành một “root cause” duy nhất.

### 1.1. Năm lớp của một sự cố

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Triệu chứng (symptom)** | Người dùng/hệ thống thấy điều gì sai? | Doanh thu mart cao gấp đôi nguồn |
| **Tác nhân kích hoạt (trigger)** | Sự kiện nào ngay trước lúc lỗi xuất hiện? | Timeout sau khi job ghi đích |
| **Cơ chế gây lỗi (failure mechanism)** | Trạng thái nào đã chuyển thành kết quả sai? | Retry dùng chế độ `append` cho cùng một lô |
| **Nguyên nhân hệ thống có thể xử lý** | Vì sao hệ thống để cơ chế ấy gây hại? | Sink không idempotent; không đối chiếu commit trước retry |
| **Điều kiện góp phần / lỗ hổng phát hiện** | Điều gì làm lỗi khó phát hiện hoặc hậu quả lớn? | Không có test unique, không có publication gate, alert đến từ BI trễ |

Ở ví dụ này, “có timeout” **không đủ** là câu trả lời RCA. Timeout là tình huống bình thường phải dự kiến trong hệ thống phân tán; sự cố nghiêm trọng vì pipeline không chịu được một lần chạy lại sau trạng thái commit chưa rõ.

### 1.2. Bốn loại hành động sau sự cố

| Loại hành động | Mục đích | Ví dụ |
| --- | --- | --- |
| **Containment – cô lập** | Giảm tác động đang diễn ra | Ngừng xuất snapshot nghi sai, gắn cảnh báo dashboard |
| **Recovery/correction – khôi phục và sửa dữ liệu** | Đưa dịch vụ/dữ liệu trở lại trạng thái chính xác | Tạo lại partition được xác minh, refresh mart |
| **Corrective action – sửa nguyên nhân đã phát hiện** | Loại bỏ cơ chế gây lỗi cụ thể | Thay append bằng upsert có version và kiểm soát commit |
| **Preventive/detective action – phòng ngừa và phát hiện sớm** | Giảm rủi ro tương tự hoặc giới hạn blast radius | Fault-injection test, uniqueness gate, reconciliation trước publish |

Các nhóm hành động có thể giao nhau. Một kiểm thử mới chỉ **phát hiện** lỗi tái diễn mà chưa ngăn lần ghi trùng; ngược lại, chỉ thay code xử lý commit mà không có cảnh báo có thể để một lỗi khác gây sai dữ liệu trong im lặng.

## 2. Chuyển từ xử lý sự cố sang RCA có cấu trúc

Trong ca production, trước tiên phải bảo vệ dữ liệu, người dùng và khả năng phục hồi. RCA chuyên sâu diễn ra khi đã ổn định hoặc song song nếu có đủ người tham gia.

~~~mermaid
flowchart TD
    A["Phát hiện alert hoặc khiếu nại số liệu"] --> B["Xác nhận tác động, cửa sổ, consumer"]
    B --> C["Containment + lưu chứng cứ"]
    C --> D["Khôi phục dữ liệu/dịch vụ có kiểm chứng"]
    D --> E["Dựng timeline, lineage, ranh giới sai"]
    E --> F["Đặt và bác bỏ giả thuyết"]
    F --> G["Xác nhận failure mechanism + contributing factors"]
    G --> H["Postmortem + CAPA có owner/điều kiện nghiệm thu"]
    H --> I["Triển khai, thử fault injection, giám sát"]
    I --> J["Đánh giá hiệu quả và đóng hành động"]
~~~

Một số bước có thể song song, nhưng **không nên sửa/xóa dữ liệu nghi sai trước khi lưu chứng cứ cần thiết** nếu điều đó khiến không thể biết vì sao lỗi xảy ra. Snapshot, run log, commit history và kết quả quality test giúp truy nguyên; cần thu thập có phân quyền, tránh sao chép PII không cần thiết.

### 2.1. Điều tra sơ bộ (triage) khác RCA ở đâu?

**Triage** trả lời: hệ thống đang hỏng ở đâu, tác động thế nào, có cách nào giảm hại ngay? Ví dụ: “Bảng `silver.orders_current` có 1.600 hàng, nguồn chỉ có 800 đơn; tạm dừng publish mart.”

**RCA** trả lời sâu hơn: vì sao bảng có 1.600 hàng, cơ chế bảo vệ nào không hoạt động, bằng chứng nào phân biệt retry với CDC replay hoặc join fanout, và thay đổi nào có thể ngăn sự cố tái diễn? Kết quả có thể là: “Lần ghi đầu đã commit; orchestrator nhận timeout và retry cùng batch; sink append lần hai; không có uniqueness gate trước khi BI dùng dữ liệu.”

Câu “cần đào tạo kỹ sư cẩn thận hơn” thường không đủ cụ thể và khó kiểm hiệu quả. Câu “bắt buộc kiểm thử replay sau commit cho mọi sink có retry, dùng key/version ổn định và gắn quality gate trước publish” có thể chuyển thành công việc kỹ thuật đo được.

### 2.2. Ưu tiên an toàn phục hồi và phạm vi ảnh hưởng

Trước khi chạy lại job hoặc rollback, ghi rõ:

- **Thời điểm bắt đầu và kết thúc tác động** theo chứng cứ: thời điểm output sai trở nên khả dụng, thời điểm đã kiểm chứng khắc phục.
- **Tài sản:** source, topic, partition, bảng bronze/silver/gold, mart, dashboard và các bản export có thể bị ảnh hưởng.
- **Consumer:** báo cáo, API, nhóm sử dụng, quyết định có thể đã dựa trên số liệu sai.
- **Trạng thái dữ liệu:** `verified`, `provisional`, `incorrect`, `unknown` theo định nghĩa nội bộ.
- **An toàn thao tác:** một lần replay có thể làm nhân đôi dữ liệu nếu lỗi idempotency chưa sửa; chỉ bấm “rerun” không phải phương pháp khôi phục mặc định.

Trong DataOps, có thể đánh dấu một data product chưa đáng tin và tạm ngừng phát hành phiên bản mới tới consumer. Điều này phải được thực hiện theo đúng quyền và quy trình vận hành, không tùy tiện xóa dữ liệu lịch sử.

## 3. Thu thập chứng cứ đủ mạnh trước khi khẳng định nguyên nhân

RCA tốt dựa vào **bằng chứng độc lập, có mốc thời gian và provenance**. Log chứa chữ “timeout” là manh mối, không chứng minh một transaction đã rollback hay chưa. Tương tự, `SUCCESS` ở Airflow không chứng minh mart đã đúng.

| Nguồn | Chứng cứ cần lấy | Cần kiểm tra |
| --- | --- | --- |
| Airflow/orchestrator | DAG run, task run, attempt, retry, thời điểm submit/ack, error | Job nào được kích hoạt lại, cùng input/window hay không? |
| Spark | Application/job ID, input/output, batch/checkpoint, metrics, error, version code | Cùng batch có ghi nhiều lần, driver đã nhận commit chưa? |
| Lakehouse/warehouse | Snapshot/transaction log, commit version, partition/file additions, table history | Lần ghi nào thực sự commit; append/overwrite/merge? |
| Kafka/CDC | Offset, checkpoint, source event key/version, replay, DLQ | Nguồn có phát hai bản ghi hợp lệ hay chỉ vận chuyển lại? |
| dbt | Manifest, run_results, SQL biên dịch, test result, model version | Mart dùng input nào và phép cộng/join nào? |
| Data quality | Uniqueness, completeness, reconciliation, schema và kết quả từng run | Điều kiện nào pass/fail; test có chạy không? |
| Catalog/lineage | Input/output, owner, downstream dashboard, thời điểm quan sát | Blast radius đến đâu, cạnh nào chưa có chứng cứ? |
| BI/query history | Refresh, cache, query dùng bảng, thời điểm số liệu xuất hiện | Người dùng thực tế có thấy phiên bản sai hay chưa? |
| Deployment/IaC | Commit SHA, package/connector version, cấu hình retry/sink, grant thay đổi | Thay đổi nào đi vào production trước sự cố? |

### 3.1. Dòng thời gian phải phân biệt các loại thời điểm

Khi điều tra, ít nhất cần phân biệt:

- **Event/business time:** giao dịch nghiệp vụ xảy ra khi nào.
- **Start/end của job và attempt:** tác vụ bắt đầu/kết thúc hoặc được retry lúc nào.
- **Commit time:** snapshot/batch được lưu bền vững ở đích khi nào.
- **Log/telemetry time:** producer ghi log hoặc phát event khi nào.
- **Observed/alert time:** hệ thống giám sát phát hiện khi nào.
- **Visible time:** consumer hoặc dashboard có thể đọc output sai từ lúc nào.
- **Recovered/verified time:** output đúng được kiểm chứng và công bố lại khi nào.

Đồng hồ các máy có thể lệch. Khi so nhiều nguồn, ghi rõ UTC/timezone, độ tin cậy timestamp, run/attempt ID và commit version. Nếu một sự kiện đến muộn, không xếp thứ tự nhân quả chỉ theo thời gian nhận log.

### 3.2. Xác minh ranh giới nơi dữ liệu bắt đầu sai

Một chiến lược mạnh là **so sánh từ nguồn đến các tầng** trên cùng tập khóa, cửa sổ và định nghĩa:

~~~mermaid
flowchart LR
    A["Nguồn giao dịch"] --> B["Bronze/CDC"]
    B --> C["Silver/Spark"]
    C --> D["Gold/dbt"]
    D --> E["BI/API"]
    A -. "reconcile" .-> B
    B -. "reconcile" .-> C
    C -. "reconcile" .-> D
    D -. "verify freshness/definition" .-> E
~~~

Nếu nguồn và Bronze khớp nhưng Silver có nhiều hàng hơn, khâu Spark/sink là nơi cần ưu tiên điều tra. Nếu Silver đúng mà mart gấp đôi, cần xem join/group/filter của dbt. Nếu mart đúng mà BI sai, cần xem semantic layer, cache, quyền lọc và timezone.

Cần so **đơn vị quan sát thích hợp**: Kafka offset, CDC events và số đơn hiện hành không nhất thiết có tỉ lệ 1:1. Với snapshot đơn hàng đã dedup, có thể đối chiếu `COUNT(DISTINCT order_id)` và tổng tiền theo trạng thái; với event log bất biến, phải tính đúng cập nhật/xóa.

### 3.3. Lưu độ tin cậy của kết luận

| Kết luận | Trạng thái phù hợp | Ví dụ |
| --- | --- | --- |
| Chỉ có một tín hiệu gợi ý | **Giả thuyết** | “Có timeout nên có thể bị ghi lặp” |
| Hai nguồn độc lập hỗ trợ, chưa có commit history | **Có khả năng** | Attempt retry và số hàng tăng ở Silver |
| Transaction log + key comparison + thử tái hiện đều khớp | **Đã xác nhận trong phạm vi chứng cứ** | Cùng batch được append hai lần sau commit và retry |
| Không truy cập được một hệ thống nguồn | **Chưa xác minh** | Chưa biết dashboard đã phục vụ bao nhiêu consumer |

Không biến “có khả năng” thành “đã xác nhận” chỉ vì câu chuyện hợp lý. Nếu không thể tái hiện một lỗi hiếm hoặc telemetry bị thiếu, tài liệu RCA phải ghi rõ giới hạn bằng chứng và hành động tăng quan sát.

## 4. Công cụ phân tích nguyên nhân: dùng đúng phạm vi

### 4.1. Phân tích chuỗi nhân quả và 5 Whys

Phương pháp “5 Whys” lặp lại câu hỏi **“Vì sao?”** để đi từ triệu chứng đến điều kiện hệ thống có thể khắc phục. Số lần hỏi không nhất thiết đúng năm; việc hỏi thêm phải dựa vào bằng chứng.

Ví dụ ngắn:

1. **Vì sao** doanh thu mart tăng gấp đôi? Vì Silver có hai dòng cho mỗi đơn, dbt cộng cả hai.
2. **Vì sao** Silver có hai dòng? Vì cùng batch được ghi append trong hai attempt.
3. **Vì sao** có hai attempt? Orchestrator không nhận được ack thành công của attempt đầu, kích hoạt retry.
4. **Vì sao** retry tạo kết quả sai? Sink không bảo đảm tính idempotent đối với cùng khóa/version và không đối soát trạng thái commit.
5. **Vì sao** lỗi đến tận dashboard? Chưa có uniqueness/reconciliation gate để ngừng công bố mart.

Chuỗi này có **ít nhất hai nhánh hành động**: ngăn ghi trùng và chặn dữ liệu sai khi cơ chế ngăn thất bại. Không nên dừng ở “vì task retry” rồi tắt retry: mất retry có thể làm giảm độ sẵn sàng của pipeline mà chưa giải quyết tính đúng.

### 4.2. Sơ đồ xương cá (Ishikawa)

Với sự cố phức tạp, lập các nhóm yếu tố để tránh chỉ nhìn vào code:

| Nhóm | Câu hỏi RCA | Ví dụ chứng cứ |
| --- | --- | --- |
| Logic & data model | Transform, join, dedup, schema có sai không? | SQL/dbt diff, test fixture, sample key đã ẩn PII |
| Orchestration & retry | Scheduler xử lý timeout, attempt và dependency thế nào? | DAG config, try_number, scheduler log |
| Storage & transaction | Append/upsert/commit có atomic, repeatable không? | Snapshot history, file additions, version |
| Input/source | CDC có replay, schema drift, out-of-order không? | Offset, key/version, source change log |
| Platform/resource | Network/quota/cluster có gây trigger? | Metrics, connection timeout, service status |
| Detection & controls | Test/alert/gate nào thiếu hoặc bỏ qua? | CI results, dbt tests, publication policy |
| People & process | Handoff, ownership, review và runbook có đủ rõ? | Change review, escalation record, decision log |

Đây là **bản đồ khả năng**, không phải danh sách kết tội. Nhánh nào không có chứng cứ phải giữ là giả thuyết.

### 4.3. Cây lỗi (fault tree) và nhiều điều kiện kết hợp

Có thể biểu diễn một điều kiện gây ra sự cố theo AND/OR:

~~~text
Mart công bố doanh thu sai do lặp đơn
  AND
    Silver có bản ghi trùng cho cùng logical order
    Mart cộng dữ liệu trùng mà không phát hiện
  Trong đó Silver trùng có thể đến từ
    OR
      Retry ghi lại cùng batch bằng append
      CDC replay thiếu dedup
      Join/transform tạo nhiều dòng cho một khóa
~~~

Cây lỗi giúp phát hiện **nhiều lớp phòng vệ độc lập**. Ví dụ ngay cả khi Spark phát sinh duplicate, một quality gate bắt uniqueness vẫn có thể ngăn mart sai được công bố. Nhưng nếu gate dùng chính bộ dữ liệu đã nhân bản làm baseline, nó có thể không phát hiện.

Trong hệ thống phân tán, một sự cố có thể do tương tác phi tuyến, không có một “nguyên nhân gốc” duy nhất. Nên ghi **trigger, failure mechanism, systemic causes, detection gaps** và mức tự tin cho từng phần.

## 5. Kiểm tra giả thuyết và tránh kết luận theo trực giác

Một giả thuyết nhân quả tốt phải chỉ ra **dự đoán có thể kiểm tra**. Ví dụ:

| Giả thuyết | Dự đoán nếu đúng | Chứng cứ bác bỏ/hỗ trợ |
| --- | --- | --- |
| Nguồn thực sự tạo hai lần số đơn | Source ledger có hai mã đơn khác nhau hoặc số đơn hợp lệ tăng | Source có 800 `order_id` duy nhất → không hỗ trợ |
| Kafka phát lại event | Bronze có duplicate/replay cùng key hoặc offset bất thường | Bronze đã dedup còn 800 đơn → không giải thích vì sao Silver có 1.600 |
| Spark append batch hai lần | Hai commit cùng logical window, mỗi commit tăng cùng 800 khóa | Transaction log và attempt ID xác nhận |
| dbt join fanout | Silver đúng, output dbt mới nhân dòng | Silver đã có duplicate; không phải điểm lệch đầu tiên |
| BI cache/query sai | Mart đúng nhưng dashboard khác mart | Mart và dashboard đều có tổng 112.000 USD → không phải nguyên nhân chính |

**Một giả thuyết có thể cùng tồn tại với giả thuyết khác.** Bằng chứng “Spark append hai lần” không tự chứng minh mọi phép join ở dbt đều đúng; nếu cần kết luận toàn bộ sai lệch do một cơ chế, phải đối soát đầy đủ các tầng liên quan.

### 5.1. Tái hiện phải được thiết kế an toàn

Một cách xác nhận failure mechanism là thử **fault injection** trên môi trường CI/staging được cô lập:

1. Nạp batch có khóa và version cố định.
2. Ghi batch lần đầu và xác nhận transaction đã commit.
3. Mô phỏng mất ack hoặc worker restart **sau commit nhưng trước khi orchestrator nhận thành công**.
4. Cho cơ chế retry chạy lại cùng batch.
5. Kiểm tra số hàng logic, khóa, checksum, tổng tiền và commit history.
6. Lặp với trạng thái chưa commit, event đến trễ và thay đổi version hợp lệ.

Không thử tắt mạng hoặc buộc timeout trên pipeline production nếu chưa có kế hoạch quản trị phù hợp; bài học tập trung vào cách tái hiện trong môi trường an toàn.

### 5.2. Phân biệt tương quan và nguyên nhân

Một deploy xảy ra lúc 09:55, KPI sai lúc 10:10. Mốc thời gian gần nhau là dấu hiệu cần xem xét, **chưa** chứng minh deploy gây lỗi. Muốn xác nhận, cần diff logic/config, version thực sự được thực thi, đường dữ liệu đã chịu tác động, kết quả so với baseline và thí nghiệm/đối soát nếu khả thi.

Tương tự, việc tăng tài nguyên Spark rồi job chạy nhanh hơn không nhất thiết xác nhận CPU là root cause; có thể cluster khác trạng thái, dữ liệu khác hoặc lỗi biến mất tạm thời.

## 6. Viết postmortem tập trung cải thiện hệ thống

Một postmortem chất lượng cần đủ thông tin để người không tham gia trực tiếp hiểu **điều gì xảy ra, bằng chứng nào hỗ trợ, tác động và cơ chế nào được xác nhận, và hệ thống đã được thay đổi như thế nào**.

### 6.1. Cấu trúc postmortem gợi ý

1. **Tiêu đề và mã incident:** asset, failure mode, severity, ngày/giờ UTC.
2. **Tóm tắt tác động:** consumer nào bị ảnh hưởng, số partition/bản ghi, độ lệch KPI và khoảng thời gian dữ liệu sai được phục vụ.
3. **Phạm vi và phát hiện:** cảnh báo đầu tiên, người phát hiện, phát hiện tự động hay thủ công, độ trễ phát hiện.
4. **Timeline khách quan:** theo run, attempt, commit và phiên bản code; ghi nguồn chứng cứ.
5. **Nguyên nhân và điều kiện góp phần:** phân biệt được xác nhận với giả thuyết, sơ đồ quan hệ nhân quả.
6. **Cách cô lập/khôi phục:** các thao tác đã thực hiện, rủi ro, kết quả đối soát sau sửa.
7. **Những điều hoạt động tốt/khó khăn:** monitoring, runbook, hỗ trợ giữa nhóm, lỗ hổng telemetry.
8. **CAPA:** hành động, owner, deadline, priority, kiểm chứng và trạng thái.
9. **Khoảng trống cần theo dõi:** hệ thống/consumer chưa xác minh, kế hoạch bổ sung chứng cứ.
10. **Liên kết liên quan:** incident timeline, sanitized logs, PR, tests, runbook, dashboard, tài liệu contract.

Nếu tài liệu chứa path, query text hay metadata nhạy cảm, phân quyền cho postmortem và chỉ đính kèm phiên bản log đã xử lý thông tin mật.

### 6.2. Văn hóa không quy lỗi cá nhân

Không đổ lỗi cho người trực vì “đã nhấn retry”, nhất là khi retry là một phần thiết kế vận hành được mong đợi. Câu hỏi hữu ích là: **vì sao hệ thống cho phép một thao tác hợp lệ dẫn đến dữ liệu sai, và làm gì để điều đó không thể tái diễn hoặc bị chặn trước công bố?**

“Không quy lỗi” không đồng nghĩa bỏ trách nhiệm. Mỗi hành động vẫn cần owner, người review, tiêu chí nghiệm thu và thời hạn. Nếu có vi phạm quy trình cố ý, tổ chức xử lý theo cơ chế phù hợp; postmortem kỹ thuật vẫn phải mô tả failure mode và kiểm soát thực tế.

## 7. Hành động sửa chữa và phòng ngừa: lập CAPA đủ cụ thể

**CAPA** là tập hành động nhằm sửa lỗi đã xảy ra và giảm rủi ro xảy ra lỗi tương tự. Một mục CAPA tốt trả lời:

- **Vấn đề cần thay đổi:** failure mode/control gap cụ thể là gì?
- **Hành động:** sửa code, policy, hạ tầng, kiểm thử, quan sát hoặc runbook như thế nào?
- **Owner:** cá nhân/nhóm chịu trách nhiệm bàn giao công việc đến khi được nghiệm thu.
- **Mức ưu tiên:** dựa trên tác động, xác suất tái diễn, khả năng phát hiện và blast radius.
- **Thời hạn:** mốc rõ ràng, có lý do nếu lùi.
- **Bằng chứng hoàn thành:** PR, test report, config diff, kết quả kiểm thử runtime.
- **Bằng chứng hiệu quả:** hành động có ngăn/giảm lỗi trong thử nghiệm và quan sát sau triển khai không?

### 7.1. Ma trận từ nguyên nhân đến hành động

| Phát hiện RCA | Corrective/Preventive action | Bằng chứng nghiệm thu |
| --- | --- | --- |
| Retry append cùng batch tạo duplicate | Thiết kế transactional upsert/idempotent write theo khóa và source version | Retry sau commit không tăng số bản ghi logic hoặc tổng tiền |
| Orchestrator không phân biệt đã commit/chưa commit | Gắn commit metadata với run/batch; kiểm trạng thái đích trước retry khi phù hợp | Fault injection ở hai điểm timeout pass |
| Không có kiểm tra uniqueness trên Silver | Data quality check `order_id` duy nhất với mô hình snapshot | Fixture trùng bị bắt và pipeline từ chối publish |
| Mart chỉ kiểm `not_null` | Reconciliation nguồn–đích theo cùng cohort, trạng thái và đơn vị | Chênh lệch giả lập x2 làm gate fail |
| BI thấy dữ liệu sai trước khi alert | Publication/canary gate, trạng thái tin cậy của dataset | Consumer không đọc snapshot mới khi gate fail |
| Alert thiếu ID và window | Chuẩn hóa `run_id`, `attempt_id`, `window`, `snapshot_id` | On-call truy từ alert tới commit sai |
| Không biết output nào bị ảnh hưởng | Thu thập lineage input/output và dashboard dependency | Impact analysis tìm đủ consumer đã kiểm kê |
| Runbook chỉ bảo “rerun lại” | Viết hướng dẫn khôi phục theo tính idempotent và điểm commit | Drill thực tế trong staging khôi phục mà không tạo duplicate |

### 7.2. Ưu tiên rủi ro và chọn hành động có tác dụng

Không chỉ xếp hạng theo số giờ coding. Một cách phân tích định tính:

- **Severity:** nếu lỗi lặp, số liệu/doanh nghiệp/đối tác nào bị ảnh hưởng?
- **Likelihood:** trigger tương tự xảy ra thường xuyên không, nhất là timeout/retry trong hệ thống phân tán?
- **Detectability:** lỗi có bị phát hiện trước BI hay chỉ sau khi người dùng phản ánh?
- **Blast radius:** một partition, nhiều vùng, mọi tenant hay toàn bộ mô hình downstream?
- **Recovery difficulty:** có thể xây lại từ nguồn đáng tin hay đã mất checkpoint/snapshot?

Các thang điểm số chỉ hỗ trợ so sánh khi đã thống nhất, không phải công thức tự động thay cho quyết định kỹ thuật. Với lỗi ảnh hưởng dữ liệu tài chính, **ngăn phát hành sai và duy trì khả năng khôi phục** thường là ưu tiên cao dù xác suất lặp hiếm.

### 7.3. Hành động yếu và hành động mạnh

| Hành động yếu | Vì sao chưa đủ | Hành động mạnh hơn |
| --- | --- | --- |
| “Cẩn thận hơn khi retry” | Không chịu được retry tự động | Idempotent sink + fault-injection tests |
| “Nhớ kiểm dashboard” | Chậm, phụ thuộc người trực | Quality/reconciliation gate trước publish |
| “Tăng timeout lên gấp đôi” | Timeout vẫn có thể xảy ra | Xử lý trạng thái commit mơ hồ một cách an toàn |
| “Đào tạo lại SQL” | Không có cơ chế phát hiện regression | Contract/invariant tests cho join, unit, timezone |
| “Tắt tất cả retry” | Giảm availability và mất tự phục hồi | Retry có giới hạn, backoff và thiết kế an toàn khi replay |
| “Đã sửa dữ liệu hôm nay” | Không ngăn ngày mai tái diễn | Sửa code/kiến trúc + giám sát hiệu quả |

Một buổi chia sẻ kiến thức có thể hữu ích như hành động phụ trợ, nhưng hiếm khi là biện pháp duy nhất đủ để giải quyết failure mode kỹ thuật.

## 8. Thiết kế phòng ngừa theo từng tầng Data Engineering

### 8.1. Ingestion, Kafka/CDC và streaming

- Ghi nhận **source key, event version, operation type, offset/checkpoint** với semantics rõ ràng.
- Chấp nhận delivery có thể lặp; consumer cần chống lặp ở mức **hiệu lực nghiệp vụ** theo định nghĩa của tài sản.
- Với CDC, INSERT/UPDATE/DELETE của cùng một order không được biến thành ba đơn mới nếu đích là bảng trạng thái hiện tại.
- Cần kiểm tra event đến trễ, out-of-order và tombstone; không chọn giá trị mới nhất chỉ theo processing time khi có version đáng tin.
- Giới hạn DLQ và replay bằng runbook, giữ bằng chứng đã xử lý và báo cáo số sự kiện bị reject.

“Exactly once” là một thuộc tính cần xác định **trong phạm vi cụ thể** của nguồn–engine–sink và transaction; không nên tuyên bố end-to-end exactly-once chỉ vì Kafka, Spark hoặc bảng lakehouse có một số cơ chế bảo đảm nội bộ.

### 8.2. Spark và ghi vào lakehouse

- Chọn **append, overwrite, merge/upsert** theo ngữ nghĩa của dataset. Bảng audit sự kiện bất biến có thể append; bảng snapshot trạng thái đơn hiện tại cần upsert hoặc xây lại partition có kiểm soát.
- Với retry, ghi/commit phải idempotent theo **logical batch/record identity**, không chỉ theo execution attempt ID có thể thay đổi.
- Tránh việc hai attempt đồng thời ghi cùng partition nếu không có concurrency control hoặc transactional conflict detection đã được kiểm chứng.
- Dùng snapshot/transaction history của Iceberg/Delta (khi áp dụng) để phục vụ rollback/recovery, nhưng kiểm đúng semantics engine/catalog và bản ghi đến sau.
- Kiểm schema, uniqueness, số dòng logic, tổng tiền, phân vùng và contract trước khi công bố output.

Ví dụ **SQL khái niệm** về upsert cho bảng trạng thái đơn theo `order_id` và `source_version`; cú pháp và concurrency cần điều chỉnh theo engine/format cụ thể:

~~~sql
MERGE INTO silver.orders_current AS target
USING staged_orders_deduplicated AS src
ON target.order_id = src.order_id
WHEN MATCHED AND src.source_version > target.source_version THEN
  UPDATE SET
    target.source_version = src.source_version,
    target.amount_usd = src.amount_usd,
    target.business_date = src.business_date
WHEN NOT MATCHED THEN
  INSERT (order_id, source_version, amount_usd, business_date)
  VALUES (src.order_id, src.source_version, src.amount_usd, src.business_date);
~~~

Để đoạn này an toàn cần **đảm bảo nguồn đã dedup** mỗi `order_id` theo version hợp lệ, `source_version` có thể so sánh ổn định, sink thực sự hỗ trợ MERGE/transaction và có chính sách xử lý delete/tombstone nếu nguồn dùng CDC. Retry cùng version sau commit sẽ không update/insert thêm theo ngữ nghĩa câu lệnh, với điều kiện các giả định trên được giữ. Nếu business key chỉ duy nhất theo tenant, khóa merge phải bao gồm `tenant_id`.

Không dùng `SELECT DISTINCT *` như giải pháp mặc định: hai event thay đổi trạng thái hợp lệ có thể giống một phần cột hoặc khác version. Cần dựa trên **khóa và business semantics**.

### 8.3. dbt, warehouse và chất lượng đầu ra

- Dùng schema/data contract cho cột, kiểu, ngữ nghĩa và chính sách.
- Kiểm `unique`, `not_null`, `relationships`, accepted values khi có ý nghĩa; thêm invariant về tổng tiền và reconciliation với nguồn độc lập.
- Kiểm `JOIN` với dimension không duy nhất, `SELECT *`, thay đổi timezone/đơn vị và các macro có tác động rộng.
- Cần để **quality test chạy đúng trên phiên bản output sắp phục vụ**. Test pass ở lần build cũ không bảo vệ snapshot mới.
- Với bảng phân vùng, so sánh theo cohort, status và effective time; không coi số lượng source events bằng số đơn hợp lệ.
- Cấu hình trạng thái “not ready” hoặc không chuyển pointer sang output mới nếu gate chưa pass theo khả năng nền tảng.

### 8.4. Điều phối, alert và DataOps

- Định nghĩa retry, backoff, timeout, max attempts và trạng thái commit mơ hồ; kiểm tra **tính an toàn khi chạy lại**.
- Gắn `run_id`, `attempt_id`, `batch_id`, `source_version`, `sink_snapshot_id` vào metadata/log có kiểm soát.
- Phân biệt health của job với health của data product: `SUCCESS` không chứng minh số liệu đúng.
- Alert khi nguồn–đích lệch, key duplicate, dữ liệu không mới, hoặc trạng thái publish chưa xác minh; nhóm theo incident để tránh trùng cảnh báo.
- Dùng lineage để đánh giá downstream và cảnh báo đúng chủ data product; lưu chứng cứ đối chiếu với BI cache/export.
- Theo dõi chính **hệ thống observability**: thiếu event/log/metric có thể khiến một pipeline hỏng mà không ai hay.

## 9. Xác minh hiệu quả hành động phòng ngừa

Một CAPA không nên đóng chỉ vì PR đã merge. Cần ít nhất hai loại chứng cứ:

1. **Chứng cứ thực hiện:** thay đổi đã được review, test pass, rollout có version, runbook cập nhật, quyền đúng và artifact có thể truy vết.
2. **Chứng cứ hiệu quả:** thử lại trigger cũ không tạo failure mode, quality gate bắt dữ liệu sai trước khi publish, chỉ số production được quan sát đủ kỳ và không có regression.

### 9.1. Tiêu chí nghiệm thu được đo

| Hành động | Kiểm tra trước merge | Kiểm tra sau triển khai |
| --- | --- | --- |
| Idempotent write | Replay cùng batch sau commit không thêm bản ghi logic | So key duplication và commit versions của các lần retry thật |
| Fault-tolerant retry | Tiêm lỗi trước/sau commit, timeout, restart driver | Không có unknown-state retry gây double publish |
| Data quality gate | Fixture duplicate làm gate fail | Gate thực sự chặn phiên bản mart không hợp lệ |
| Reconciliation | Fixture sai tổng 100% và lệch một nhóm bị phát hiện | Nguồn–Silver–mart khớp trong cửa sổ đã chốt |
| Alert cải thiện | Synthetic incident tạo alert chứa asset/window/run | Thời gian phát hiện giảm theo SLO, không tăng false positive quá mức |
| Runbook sửa dữ liệu | Staging drill chứng minh rebuild/rollback hợp lệ | On-call thực hiện drill định kỳ, cập nhật hướng dẫn |
| Lineage/impact | Graph liên kết output với consumer thử nghiệm | Incident tìm được dashboard/API đã kiểm kê |

Một kỳ giám sát không phát sinh retry **không chứng minh** idempotency: không có trigger để thử tính năng. Vì thế cần **fault injection chủ động** kết hợp production monitoring.

### 9.2. Các chỉ số độ tin cậy hữu ích

| Chỉ số | Diễn giải | Điều kiện tính |
| --- | --- | --- |
| Data correctness SLI | Cửa sổ dữ liệu đã xác minh chính xác / tổng cửa sổ trong phạm vi | Định nghĩa cửa sổ, đối soát và mức chấp nhận |
| Freshness/timeliness SLI | Cửa sổ xuất hiện trong hạn định / tổng cửa sổ kỳ vọng | Có nguồn thời gian và cửa sổ đủ trưởng thành |
| Duplicate logical key rate | Khóa logic bị lặp / tổng khóa logic được kiểm | Mô hình snapshot và khóa duy nhất đã thống nhất |
| Time to detect | Từ mốc ảnh hưởng đầu tiên đến phát hiện | Mốc ảnh hưởng và alert có chứng cứ |
| Time to restore | Từ mốc ảnh hưởng đến khi đầu ra đúng được xác minh | Không dùng thời điểm “job xanh” thay cho verified |
| CAPA effectiveness | Hành động đạt test hiệu quả / hành động đến hạn kiểm | Không đánh đồng “code merged” với “effective” |
| Repeat incident rate | Sự cố cùng failure mode trong kỳ / phạm vi được theo dõi | Phân loại nhất quán và giữ lịch sử |
| Audit/lineage coverage | Asset/run/consumer có chứng cứ / inventory kỳ vọng | Mẫu số đủ, không chỉ đếm event nhận được |

Nếu data product có SLO **99% cửa sổ giờ chính xác trong 30 ngày**, có 30 × 24 = **720 cửa sổ**; số cửa sổ lỗi tối đa để còn đạt SLO là **7** (vì `713/720 = 99,03%`, còn `712/720 = 98,89%`). Đây là ví dụ về **SLI theo số cửa sổ**, không tự áp dụng như SLO chung cho mọi pipeline. Một lỗi ảnh hưởng hai cửa sổ tiêu thụ hai trong số bảy cửa sổ lỗi có thể chấp nhận theo cách tính nguyên; đánh giá nghiêm trọng vẫn phải xét bản chất dữ liệu và consumer.

### 9.3. Đóng CAPA theo vòng đời

Trạng thái phù hợp có thể là:

~~~text
OPEN
  -> ASSIGNED
  -> IN_PROGRESS
  -> IMPLEMENTED
  -> VERIFIED (tests + rollout + effectiveness evidence)
  -> CLOSED
~~~

Nếu test hiệu quả thất bại, đưa hành động trở lại `IN_PROGRESS` hoặc mở mục bổ sung, giữ log lý do. Nếu thay đổi phát sinh rủi ro khác, phải xử lý regression, không đóng chỉ vì thời hạn đến gần.

## 10. Tình huống xuyên suốt: retry làm nhân đôi doanh thu

### 10.1. Kiến trúc và hợp đồng giả định

Một nền tảng có luồng:

~~~mermaid
flowchart LR
    A["Nguồn thanh toán / CDC"] --> B["Lakehouse bronze.orders_cdc"]
    B --> C["Spark silver.orders_current"]
    C --> D["dbt mart.daily_paid_revenue"]
    D --> E["Dashboard doanh thu"]
    F["Airflow orchestration"] --> C
    F --> D
    G["Source ledger độc lập"] -. "Reconcile" .-> D
~~~

Trong bài tập, `silver.orders_current` là **snapshot trạng thái hiện tại**, tối đa **một hàng cho mỗi `order_id`**. Mỗi đơn chỉ có một phiên bản `PAID` được tính trong cohort đang khảo sát; tất cả số tiền có đơn vị **USD**. Không có hoàn tiền, hủy hoặc đơn đến muộn trong cohort minh họa.

Tại **10:00 UTC ngày 16/12/2026**, nguồn đã chốt cohort:

- **800** `order_id` duy nhất, tất cả `PAID`.
- Tổng số tiền chuẩn theo source ledger: **56.000 USD**; trung bình **70 USD/đơn**.
- Bronze đã đối soát đủ **800** khóa logic, tổng **56.000 USD**.
- Phiên bản Spark mới đang dùng ghi `append` vào Silver, không dùng upsert hoặc guard theo logical batch.
- dbt model `daily_paid_revenue` cộng `amount_usd` từ Silver theo ngày; test hiện có chỉ kiểm `not_null` cho một số cột.
- Airflow retry khi không nhận được kết quả thành công của task; trong thực tế timeout/ack loss có thể xảy ra.

### 10.2. Timeline sự cố

| Thời điểm UTC | Sự kiện | Chứng cứ giả định |
| --- | --- | --- |
| 10:00 | Cohort được chốt ở nguồn và Bronze | Audit 800 khóa, 56.000 USD |
| 10:02 | Spark attempt 1 append 800 hàng; sink **commit thành công** thành snapshot `S101` | Transaction log `S101`, 800 hàng mới |
| 10:03 | Kết nối phản hồi/ack về orchestration timeout; task được đánh dấu thất bại | Airflow attempt 1 log và timeout |
| 10:05 | Airflow khởi động attempt 2 cho **cùng logical batch** | Task attempt ID khác, input checkpoint giống |
| 10:07 | Attempt 2 append lại 800 hàng; sink commit `S102` | Transaction log `S102`, thêm 800 hàng cùng khóa |
| 10:10 | dbt build mart thành công, doanh thu **112.000 USD** | dbt run result; output mart |
| 10:12 | Dashboard xuất hiện tổng **112.000 USD**, cảnh báo reconciliation được phát | Query history và alert |
| 10:18 | On-call gắn trạng thái dữ liệu chưa đáng tin và ngừng công bố bản mới | Incident/action log |
| 10:35 | Partition được xây lại từ nguồn đã xác minh, kiểm đủ 800 khóa và 56.000 USD | Rebuild run, quality/reconciliation |
| 10:42 | dbt build lại mart đúng 56.000 USD | Build + test result |
| 10:45 | Dashboard refresh, người trực xác nhận kết quả đúng | BI query + source reconciliation |

Các mốc và ID trong bảng là **dữ liệu học tập giả lập**. Khoảng thời gian số liệu sai có thể đọc được ở lớp báo cáo là **10:12–10:45 = 33 phút** theo bảng; nếu cần đo SLI từ lúc mart bị sai, mốc bắt đầu có thể là **10:10**. Khi lập báo cáo thật, phải công bố định nghĩa khoảng tác động đã chọn.

### 10.3. Đối chiếu từng tầng

| Tầng | Tổng hàng được ghi/đếm | Số order_id duy nhất | Tổng amount_usd |
| --- | ---: | ---: | ---: |
| Source ledger | 800 | 800 | 56.000 |
| Bronze đã dedup | 800 | 800 | 56.000 |
| Silver sau `S102` | 1.600 | 800 | 112.000 |
| dbt mart | 1 hàng tổng hợp/ngày | Không áp dụng trực tiếp | 112.000 |
| Silver sau sửa | 800 | 800 | 56.000 |
| Mart sau sửa | 1 hàng tổng hợp/ngày | Không áp dụng trực tiếp | 56.000 |

Số hàng mart là một hàng aggregate, nên không so `COUNT(*)` của mart trực tiếp với 800 đơn. Phải so theo **ngữ nghĩa**: tổng đơn/tổng tiền đầu ra so với nguồn và tính đúng của khóa logic Silver.

### 10.4. Truy vấn điều tra và kiểm chứng

Cú pháp SQL dưới đây minh họa cho một engine SQL có hỗ trợ các biểu thức tương ứng; cần chuyển đúng dialect và partition field thực tế:

~~~sql
-- Chỉ đo cohort đã chốt; đảm bảo cùng business date và cùng đơn vị.
SELECT
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS logical_orders,
    SUM(amount_usd) AS silver_amount_usd
FROM silver.orders_current
WHERE business_date = DATE '2026-12-16';

-- Xác định khóa lặp để nối về run/commit history.
SELECT
    order_id,
    COUNT(*) AS copies,
    MIN(amount_usd) AS min_amount_usd,
    MAX(amount_usd) AS max_amount_usd
FROM silver.orders_current
WHERE business_date = DATE '2026-12-16'
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY copies DESC, order_id;
~~~

Ở trạng thái lỗi, truy vấn đầu trả `physical_rows=1600`, `logical_orders=800`, `silver_amount_usd=112000`. Truy vấn thứ hai trả **800 khóa**, mỗi khóa có `copies=2`, với cùng giá trị tiền ở hai bản sao theo giả định bài tập.

Để xác minh là **hai lần append cùng batch**, còn phải xem **transaction/snapshot history**, metadata của files hoặc `ingestion_run_id` nếu có; chỉ thấy hai hàng giống nhau chưa đủ phân biệt retry, CDC replay và lỗi join.

Một truy vấn đối soát **theo định nghĩa** có thể tính:

~~~sql
SELECT
    s.business_date,
    s.logical_orders AS source_orders,
    t.logical_orders AS silver_orders,
    s.paid_amount_usd AS source_amount_usd,
    t.paid_amount_usd AS silver_amount_usd,
    t.paid_amount_usd - s.paid_amount_usd AS amount_diff_usd
FROM ops.source_reconciliation AS s
JOIN ops.silver_reconciliation AS t
  ON s.business_date = t.business_date
WHERE s.business_date = DATE '2026-12-16';
~~~

Hai bảng `ops.*_reconciliation` là **bảng kiểm soát giả định**, cần được tính với cùng điều kiện business, thời điểm chốt và đơn vị, tốt nhất có đường tính nguồn độc lập với logic Spark đang kiểm. Trong trạng thái lỗi, `amount_diff_usd = 56000`; sau sửa, `amount_diff_usd = 0`.

### 10.5. Kết luận RCA của tình huống

**Triệu chứng:** dashboard có doanh thu 112.000 USD thay vì 56.000 USD; KPI sai gấp **2 lần**.

**Trigger:** acknowledgement/response của attempt 1 bị timeout sau khi snapshot `S101` đã commit.

**Failure mechanism được chứng minh:** orchestration retry cùng batch; sink append thêm cùng 800 khóa, commit snapshot `S102`; dbt tính tổng trên 1.600 hàng thay vì 800 logical orders.

**Nguyên nhân hệ thống cần xử lý:** thiếu idempotency và kiểm soát trạng thái commit cho batch được retry; output mô hình snapshot trạng thái lại được ghi bằng append.

**Điều kiện góp phần:** không có uniqueness test trên `order_id`, thiếu source-to-target reconciliation gate trước publish, thông báo sai chỉ xuất hiện sau khi dashboard đã phục vụ output.

**Không nên kết luận:** “Airflow retry là lỗi”; retry sau timeout là hành vi dự kiến và nên an toàn. Cũng không thể xác định người dùng nào đã thực sự ra quyết định trên số liệu sai nếu chưa có truy vết access/query tương ứng.

### 10.6. Khôi phục đúng cách

1. **Cô lập output:** đánh dấu snapshot/mart sai; ngừng quảng bá trạng thái dữ liệu đáng tin trong phạm vi được phép.
2. **Chốt nguồn đáng tin:** xác minh 800 order IDs, version, tổng tiền 56.000 USD và trạng thái batch nguồn.
3. **Chọn phương án sửa:** tái tạo **đúng partition/cohort** từ nguồn đã xác minh vào vùng tạm, kiểm count/keys/sum rồi thay thế hoặc chuyển pointer theo cơ chế transaction của engine. Nếu rollback snapshot, phải xét các ghi hợp lệ phát sinh sau `S101` để không làm mất chúng.
4. **Kiểm chứng:** uniqueness, nullability, reconciliation, version, lineage và quyền trên bảng mới; bảo đảm retry/backfill không tự nhân đôi.
5. **Rebuild downstream:** chạy dbt với đầu vào đã sửa, kiểm 56.000 USD; làm mới cache/BI và xác minh consumer có thể thấy giá trị đúng.
6. **Thông tin tác động:** thông báo cho owner và người dùng liên quan về cửa sổ đã bị sai, phiên bản đã chỉnh và cách xử lý báo cáo/export đã phát hành.
7. **Giữ chứng cứ:** run/attempt IDs, snapshot diff, kết quả quality, bản ghi khôi phục; tránh lưu raw dữ liệu nhạy cảm không cần.

Không tự động `DELETE` các hàng “bản sao” bằng `ROW_NUMBER` rồi kết luận xong: một bảng trạng thái có thể nhận cập nhật mới hợp lệ hoặc tombstone, và việc xóa tùy tiện có thể loại nhầm bản đúng.

## 11. Thực hành: xây báo cáo RCA và kế hoạch CAPA

### 11.1. Đề bài

Dựa **duy nhất** trên bối cảnh, timeline và dữ kiện đã cung cấp ở mục 10, hãy giả định bạn là kỹ sư Data Engineering phụ trách postmortem. Không dùng dữ liệu ngoài và không cộng thêm giao dịch từ cửa sổ khác.

Yêu cầu:

1. Tính **hệ số nhân đôi doanh thu**, số hàng dư, số khóa duy nhất và độ lệch tiền của Silver so với source.
2. Nêu **ít nhất ba giả thuyết** dẫn đến doanh thu 112.000 USD; với mỗi giả thuyết, chỉ ra chứng cứ giúp xác nhận hoặc bác bỏ.
3. Vẽ hoặc mô tả chuỗi **trigger → failure mechanism → systemic cause → detection gap → business impact**. Chỉ ra tại sao timeout không đủ là nguyên nhân gốc.
4. Lập timeline ít nhất sáu mốc từ 10:00 đến 10:45; phân biệt thời điểm commit, cảnh báo và thời điểm dữ liệu được xác minh đúng.
5. Thiết kế **ba hành động bắt buộc**: một hành động ngăn duplicate, một hành động phát hiện/publish gate và một hành động cải thiện phục hồi. Ghi owner, ưu tiên, điều kiện nghiệm thu và phép test hiệu quả.
6. Nêu hai rủi ro nếu chỉ rollback snapshot `S102` mà không xem trạng thái dữ liệu đã được cập nhật sau đó.
7. Đề xuất cách tính **time to detect** và **time to restore**, ghi rõ mốc bắt đầu, tránh trộn “mart sai từ 10:10” với “BI xuất số liệu sai từ 10:12”.
8. Viết thông điệp ngắn cho nhóm sử dụng dashboard giải thích số liệu được sửa mà không khẳng định tác động chưa có chứng cứ.

### 11.2. Tự đối chiếu phép tính

- Silver có **1.600 hàng vật lý**, **800 đơn logic**, nên số hàng dư theo contract snapshot là **800**.
- Số tiền lệch = `112000 - 56000 = 56000 USD`.
- Hệ số = `112000 / 56000 = 2`, tức doanh thu mart **gấp đôi** nguồn; phần tăng so với nguồn là **100%**, không phải 200%.
- Tỷ lệ hàng vật lý trên đơn logic = `1600 / 800 = 2`. Nếu xét tỷ lệ hàng dư trên số hàng vật lý thì `800 / 1600 = 50%`, cần ghi rõ mẫu số để tránh nhầm.
- Từ lúc mart được tạo sai **10:10** đến lúc xác minh phục hồi **10:45** là **35 phút** theo cách định nghĩa tác động ở tầng mart.
- Từ lúc BI hiển thị số sai **10:12** đến lúc BI được xác minh đúng **10:45** là **33 phút** theo cách định nghĩa tác động cho người dùng dashboard.
- Nếu theo dõi `time to detect` tính từ thời điểm mart sai 10:10 đến cảnh báo 10:12 là **2 phút**; nếu đo từ lúc Silver ghi sai 10:07 là **5 phút**. Cả hai có thể hữu ích nhưng không phải một chỉ số nếu không ghi định nghĩa.

### 11.3. Tự đối chiếu RCA và hành động

| Hạng mục | Gợi ý đạt yêu cầu |
| --- | --- |
| Trigger | Timeout sau khi commit `S101`; dữ liệu vẫn đã ghi bền vững |
| Cơ chế | Retry cùng logical batch, append tạo `S102` với cùng 800 khóa |
| Nguyên nhân hệ thống | Sink không idempotent/không kiểm commit; mô hình snapshot ghi bằng append |
| Detection gap | Không uniqueness và reconciliation trước publish; dashboard đã thấy số sai |
| Bác bỏ giả thuyết nguồn tạo đơn gấp đôi | Source/Bronze đều có 800 đơn, 56.000 USD |
| Bác bỏ giả thuyết dbt là nơi nhân dòng đầu tiên | Silver đã có 1.600 rows trước khi dbt build |
| Khắc phục | Tái tạo partition/cohort đã kiểm, giữ cập nhật hợp lệ, rebuild mart, refresh BI |
| Hành động phòng ngừa | Upsert/idempotency, fault injection, DQ gate, improved runbook/lineage |

Mẫu CAPA có thể có ba hàng:

| Ưu tiên | Hành động | Owner minh họa | Tiêu chí hoàn thành và hiệu quả |
| --- | --- | --- | --- |
| P1 | Sửa sink Spark thành upsert theo `order_id/source_version` và xử lý retry sau commit | Spark pipeline owner | CI fault injection lặp cùng batch không tăng logical rows/tổng tiền; production retries tiếp tục đúng |
| P1 | Thêm uniqueness + reconciliation gate trước công bố mart | Data quality/dbt owner | Fixture có 800 khóa nhưng 1.600 hàng bị chặn trước BI; sau deploy có chứng cứ gate thực thi |
| P2 | Viết và diễn tập runbook rebuild/rollback partition có commit history | On-call/DataOps owner | Drill staging khôi phục đúng 800 khóa, 56.000 USD; giữ audit và xử lý cache BI |

**Owner và mức ưu tiên là gợi ý của bài tập**, không phải phân công thật. Một kế hoạch sản xuất còn cần thời hạn, người duyệt, ảnh hưởng rollout và trạng thái triển khai.

### 11.4. Ví dụ thông điệp incident

> **Cập nhật dữ liệu doanh thu:** Báo cáo ngày 16/12/2026 đã hiển thị mức 112.000 USD trong cửa sổ 10:12–10:45 UTC do ghi trùng một lô dữ liệu. Nguồn giao dịch đã xác minh là 56.000 USD cho cohort liên quan. Bảng nguồn phục vụ và dashboard đã được tái tạo, đối soát và xác minh vào 10:45 UTC. Nhóm dữ liệu đang xác định các bản export/consumer đã sử dụng phiên bản sai và triển khai các hành động phòng ngừa.

Thông điệp này nói **đúng điều có chứng cứ**; không khẳng định mọi người đã nhìn thấy số sai hoặc đã có thiệt hại tài chính nếu access audit và điều tra tác động chưa hoàn tất.

## 12. Mẫu kiểm thử hồi quy sau RCA

Một số test có thể chuyển thẳng từ failure mechanism sang test case:

### 12.1. Kiểm thử idempotency dưới retry

~~~text
Given: source có 800 order_id duy nhất, tổng 56.000 USD.
When:
  1. Xử lý batch B và xác minh commit của nó.
  2. Mô phỏng timeout trước khi orchestrator nhận ack.
  3. Orchestrator retry lại đúng batch B.
Then:
  - Silver có 800 logical orders, không tạo bản copy.
  - Tổng amount_usd vẫn 56.000.
  - Có trace liên kết cả hai attempts với cùng logical batch.
  - Output được đánh dấu ready chỉ sau khi quality gate đạt.
~~~

Test này trực tiếp mô phỏng failure mode, mạnh hơn việc chỉ kiểm `output.count() > 0`.

### 12.2. Kiểm thử chống sai dữ liệu trước publish

~~~sql
-- Test cho mô hình snapshot: trả dòng khi có khóa lặp.
SELECT business_date, order_id, COUNT(*) AS duplicate_count
FROM silver.orders_current
GROUP BY business_date, order_id
HAVING COUNT(*) > 1;

-- Nếu quy tắc là duy nhất toàn bảng (không theo ngày),
-- thay GROUP BY bằng khóa nghiệp vụ đúng của contract.
~~~

Cần bổ sung reconciliation tổng tiền với nguồn độc lập, vì một output có 800 khóa duy nhất **vẫn có thể sai tiền**. Đối với hàng đến muộn hoặc snapshot chưa chốt, chỉ đối soát khi cùng thời điểm/cửa sổ đã đủ điều kiện; không khiến pipeline bị chặn vĩnh viễn bởi một tập dữ liệu tạm thời còn cập nhật hợp lệ.

### 12.3. Kiểm thử phục hồi và rollback

Thử các trạng thái: lần ghi đầu chưa commit; đã commit nhưng mất ack; retry đồng thời; bản ghi đến muộn sau snapshot; CDC delete; BI cache chưa refresh. Mỗi test phải định nghĩa output kỳ vọng và tiêu chí “không làm mất cập nhật hợp lệ”.

Nếu hệ thống không thể tự động chứng minh một trạng thái do thiếu metadata, kết quả test nên là **chưa xác minh**, không coi là pass.

## 13. Sai lầm phổ biến khi RCA và CAPA

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Dừng ở “job timeout” | Không sửa cơ chế dữ liệu sai khi retry | Kiểm commit, idempotency và bảo vệ publication |
| Chọn một root cause rồi bỏ nguyên nhân góp phần | Chỉ sửa một điểm, sự cố tương tự vẫn xảy ra | Xem điều kiện kích hoạt, failure mechanism, detectability, blast radius |
| Dựa vào thời điểm deploy để kết luận | Nhầm tương quan với nguyên nhân | So code/version, commit, data diff và tái hiện |
| Xóa mọi dòng trùng bằng SQL ad hoc | Có thể xóa cập nhật hợp lệ, mất lịch sử | Rebuild theo business key/version và transaction phù hợp |
| “Đã rerun, job xanh” nên đóng incident | Dữ liệu còn sai, cache/export chưa sửa | Reconciliation và kiểm consumer với mốc verified |
| Chỉ thêm alert, không sửa cơ chế | Tái diễn và vẫn công bố sai trước alert | Kiểm soát idempotency + gate + alert |
| Tắt retry để tránh trùng | Giảm khả năng tự phục hồi, chưa giải quyết lỗi phân tán | Retry an toàn, có giới hạn, backoff và commit awareness |
| Viết postmortem quy trách cá nhân | Giấu dấu hiệu và không cải thiện hệ thống | Phân tích điều kiện kỹ thuật/quy trình và phân công CAPA |
| Giao action “cải thiện giám sát” | Không biết phải làm gì hoặc xác nhận đã xong chưa | Nêu metric, threshold, owner, test và kết quả mong đợi |
| Đóng CAPA khi merge PR | Thực tế chưa được thử dưới trigger cũ | Fault injection, rollout, giám sát và bằng chứng hiệu quả |
| Đếm mọi source event như đơn hàng | Sai với CDC update/delete và duplicate | Định nghĩa logical key, version và cohort |
| Dùng một log làm nguồn chân lý | Log có thể đến trễ hoặc phản ánh trạng thái mơ hồ | Đối soát với transaction history, nguồn, consumer và telemetry |
| Bỏ qua đối tác/BI/export downstream | Sửa nguồn nhưng báo cáo cũ còn lưu | Lineage, impact inventory, refresh và thông báo hiệu chỉnh |
| Bỏ qua khoảng trống chứng cứ | Kết luận thiếu căn cứ và CAPA sai mục tiêu | Ghi “unknown”, giao bổ sung telemetry và kiểm giả thuyết |

## 14. Câu hỏi ôn tập

1. Phân biệt symptom, trigger, failure mechanism, systemic cause và detection gap qua một ví dụ retry.
2. Vì sao không nên xem timeout hoặc thao tác retry của người trực là root cause duy nhất?
3. Đối với job Spark `COMPLETE`, cần nguồn nào để biết output đã commit và đúng contract?
4. Khi Bronze đúng nhưng Silver có số đơn gấp đôi, những giả thuyết nào nên ưu tiên và chứng cứ nào giúp bác bỏ?
5. 5 Whys và fault tree khác nhau thế nào? Khi nào một chuỗi “vì sao” duy nhất là quá đơn giản?
6. Vì sao một phép `MERGE` vẫn cần xác minh khóa/version, dedup nguồn, concurrency và ngữ nghĩa CDC?
7. Nêu một hành động containment, một corrective action và hai preventive/detective actions cho lỗi doanh thu gấp đôi.
8. Postmortem tốt cần ghi thời gian nào để tránh nhầm job end, commit, alert và mốc KPI được xác minh?
9. Có thể dùng `COUNT(*) = COUNT(DISTINCT order_id)` để chứng minh tổng tiền đúng không? Vì sao?
10. Trong ví dụ 800 đơn/56.000 USD bị ghi hai lần, tại sao doanh thu tăng 100% thay vì 200%?
11. Một PR sửa sink đã merge có đủ để đóng CAPA không? Cần kiểm chứng thêm bằng cách nào?
12. Khi khôi phục từ snapshot cũ, rủi ro với late events và cập nhật hợp lệ là gì?
13. Nếu telemetry thiếu hoặc các log mâu thuẫn, RCA nên ghi kết luận ở mức nào?
14. Kết quả incident và CAPA có thể được dùng thế nào để cải thiện CI, DataOps và SLO?

**Ghi nhớ:** RCA trong Data Engineering không dừng ở việc chỉ ra tác vụ thất bại; nó truy từ dữ liệu sai về **cơ chế có chứng cứ**, **điều kiện hệ thống làm lỗi gây hại** và **điểm kiểm soát đã thiếu**. Khôi phục có kiểm chứng giúp sửa tác động hiện tại, còn CAPA có owner, test và bằng chứng hiệu quả mới giúp bảo vệ các pipeline batch/streaming, Spark/dbt và data product trên warehouse/lakehouse trước sự cố tương tự.
