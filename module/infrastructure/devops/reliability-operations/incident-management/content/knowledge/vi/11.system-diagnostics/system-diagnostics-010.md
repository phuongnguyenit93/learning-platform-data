# Đánh giá giới hạn của telemetry, sampling và dữ liệu bị thiếu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích telemetry phản ánh **những sự kiện được đo, truyền và lưu thành công**, chứ không phải toàn bộ hoạt động hệ thống; phân biệt **không có lỗi**, **không quan sát được lỗi**, **không có dữ liệu** và **dữ liệu chưa kịp đến**.
- Kiểm tra các chiều chất lượng của metrics, logs, traces và business events: **độ phủ (coverage), độ đầy đủ, độ mới (freshness), tính đúng, khả năng đối chiếu, tính đại diện và độ tin cậy của định danh/timestamp**.
- Nhận diện sai lệch do **head/tail sampling, log sampling, mất spans, dropped records, counter resets, scrape gaps, metric staleness, missing labels, cardinality limits và instrumentation thay đổi**.
- Dùng bằng chứng độc lập, khoảng giới hạn và giả thuyết có phản chứng để quyết định mức ảnh hưởng người dùng khi telemetry bị thiếu, không gán độ chính xác giả tạo cho một tỷ lệ lỗi.
- Phối hợp Incident Command trong điều kiện quan sát suy giảm: bảo vệ người dùng, ưu tiên phép kiểm tra an toàn, truyền thông mức chắc chắn và xác nhận khôi phục cả **dịch vụ** lẫn **hệ thống observability**.
- Đề xuất cải tiến alert về mất dữ liệu, kiểm thử sampling, runbook khôi phục telemetry, postmortem không đổ lỗi và diễn tập khả năng ứng cứu khi “mù quan sát”.

## 1. Khi dashboard xanh nhưng người dùng vẫn lỗi

Hãy hình dung dịch vụ nhận đơn vẫn trả HTTP `202 Accepted`, biểu đồ gateway 5xx gần bằng 0, tracing không có span báo lỗi. Tuy vậy, nhiều người dùng không nhận xác nhận đơn sau thời hạn cam kết. Một phần logs từ worker đã bị collector từ chối vì hàng đợi xuất telemetry đầy; trace sampling còn bỏ qua phần lớn request.

Trong tình huống đó, những câu sau **không tương đương**:

- “Trong nguồn logs đã kiểm tra không tìm thấy lỗi.”
- “Không có logs của nhóm worker này trong 10 phút.”
- “Hệ thống không có lỗi trong 10 phút.”
- “Người dùng vẫn hoàn thành hành trình thành công.”

Chỉ câu đầu là mô tả trực tiếp kết quả tìm kiếm; câu thứ hai cần kiểm tra pipeline; hai câu cuối **không thể suy ra** nếu thiếu số liệu về kết quả nghiệp vụ.

Trong **DEVOPS_INCIDENT_MANAGEMENT**, chẩn đoán hệ thống phải phục vụ phát hiện, phân cấp mức ảnh hưởng, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục. Telemetry chất lượng kém có thể đồng thời là:

1. **Rào cản nhận diện tác động:** alert không bắn dù user SLI giảm.
2. **Rủi ro chẩn đoán:** lỗi mất log bị hiểu thành worker chưa chạy.
3. **Yếu tố kéo dài incident:** đội mất nhiều thời gian tìm đường đi của request.
4. **Một sự cố phụ của hạ tầng quan sát:** collector hoặc storage chịu quá tải trong lúc dịch vụ chính cũng suy giảm.

> **Nguyên tắc:** “Không nhìn thấy” không phải “không xảy ra”. Trước khi lấy một tín hiệu âm tính làm phản chứng, hãy chứng minh **nguồn đo có hoạt động, có bao phủ đúng nhóm và có khả năng ghi nhận chính hiện tượng cần tìm**.

## 2. Telemetry đo cái gì và có thể mất ở đâu?

### 2.1. Ba tín hiệu kỹ thuật và dữ liệu kết quả nghiệp vụ

| Nguồn | Điểm mạnh | Giới hạn cần hiểu |
| --- | --- | --- |
| **Metrics** | Đo xu hướng tổng thể, rate/count/saturation, alert có độ trễ nhỏ nếu pipeline khỏe | Tổng hợp theo thời gian/nhãn; mất chi tiết từng request; series thiếu không mặc nhiên bằng 0 |
| **Structured logs** | Chi tiết event, error class, config/version, kết quả từng bước | Có thể không được phát trên đường lỗi, bị sampling, drop, ingest trễ hoặc thiếu correlation ID |
| **Distributed traces** | Nối các span giữa dịch vụ, thấy critical path, retry, thời gian chờ | Có sampling, thiếu propagation, partial spans, spans không lưu được, callback/queue tạo trace khác |
| **Business events / state** | Đo checkout/order/payment thật sự hoàn tất hay chưa | Có thể eventual consistency, ingestion/reconciliation lag; đọc dữ liệu production cần giới hạn, quyền hạn |
| **Synthetic / external checks** | Cho góc nhìn độc lập từ ngoài dịch vụ, phát hiện lỗi ở ranh giới người dùng | Chỉ bao phủ những hành trình/region/credentials đã được kiểm thử; không đại diện mọi người dùng |
| **Phản ánh hỗ trợ / khách hàng** | Phát hiện triệu chứng mà instrumentation bỏ sót | Có độ trễ, thiên lệch nhóm người báo; không phải mẫu thống kê đại diện |

Không có nguồn nào là **nguồn sự thật tuyệt đối cho mọi câu hỏi**. HTTP 202 có thể đúng trong giai đoạn tiếp nhận nhưng thất bại nghiệp vụ xuất hiện sau đó. Business ledger có thể phản ánh trạng thái cuối tốt hơn, song cần xem thời gian cập nhật và độ tin cậy của dữ liệu nguồn.

### 2.2. Đường đi của một quan sát

```mermaid
flowchart LR
    A[Request / job / business event] --> B[Instrumentation SDK]
    B --> C[Agent / sidecar / exporter]
    C --> D[Collector / queue / processor]
    D --> E[Backend metrics logs traces]
    E --> F[Query / dashboard / alert]
    A --> G[Business state / audit]
    G --> H[Đối soát có kiểm soát]
    F --> I[Điều tra và ra quyết định]
    H --> I
```

Một lỗi có thể **xảy ra nhưng không trở thành điểm dữ liệu truy vấn được** vì:

- Code path chưa instrument, callback thất bại trước khi logger được khởi tạo.
- Agent bị kill, buffer chưa flush, tài nguyên CPU/memory không đủ.
- Exporter timeout, exporter queue đầy, collector drop hoặc sampling.
- Processor filter loại event theo route/level/attribute; dữ liệu thiếu trường khi chuyển schema.
- Backend ingest chậm, quota vượt, index lỗi hoặc retention hết.
- Query dùng sai service/region/version/tenant/timezone, thiếu nhãn hoặc cửa sổ chưa trưởng thành.
- Alert rule cần tối thiểu một chuỗi; **không có chuỗi** làm biểu thức trả “no data” thay vì điều kiện lỗi.

Một dashboard có thể cho thấy tất cả điểm **đã đến** đều bình thường trong khi những điểm lỗi nhất chưa đến. Vì vậy phải kiểm tra cả **chất lượng của kênh quan sát**, không chỉ nội dung dữ liệu.

### 2.3. Thuật ngữ thường dùng

| Thuật ngữ | Ý nghĩa thực tế | Ví dụ |
| --- | --- | --- |
| **Instrumentation coverage** | Bao nhiêu đường thực thi có phát tín hiệu phù hợp? | Worker có trace trong đường thành công nhưng không log ở nhánh decode lỗi |
| **Sampling fraction** | Tỷ lệ/phương thức chọn một phần sự kiện để lưu | Head-based trace sampling ở 5% |
| **Export / ingest lag** | Chênh giữa event time và thời điểm dữ liệu dùng được để truy vấn | Logs xuất hiện sau 3 phút |
| **Dropped / refused records** | Bản ghi bị pipeline từ chối hoặc bỏ trước backend | Collector exporter queue quá giới hạn |
| **Partial trace** | Một trace có thiếu span hoặc cạnh do instrumentation/drop | Có gateway span nhưng mất consumer span |
| **Missing series** | Không tồn tại chuỗi metric tương ứng với nhãn/cửa sổ | Không có series `status=500` khi chưa ghi nhận lỗi |
| **Staleness** | Dữ liệu cuối đã cũ, chuỗi không còn phản ánh trạng thái hiện tại | Collector ngừng scrape nhưng dashboard vẫn hiện điểm gần nhất |
| **Selection bias** | Sự kiện được ghi có xác suất khác nhau tùy loại hoặc kết quả | Log lỗi bị drop nhiều hơn trong lúc quá tải |
| **Correlation / joinability** | Có đủ khóa/timestamp để nối nguồn dữ liệu không? | Thiếu event ID ở consumer, không chứng minh đã nhận message nào |

## 3. Ma trận kiểm tra chất lượng một tín hiệu

### 3.1. Sáu chiều chất lượng cần đánh giá

| Chiều | Câu hỏi kiểm tra | Dấu hiệu suy giảm | Hành động thích hợp |
| --- | --- | --- | --- |
| **Coverage** | Tín hiệu bao phủ route, region, version và nhánh lỗi nào? | Một cohort biến mất khi canary mới phát hành | Kiểm tra nhãn, instrumentation và con đường lỗi |
| **Completeness** | Số event đã ghi có khớp nguồn kỳ vọng, có dropped records không? | Gateway 10.000 request nhưng log chỉ 2.000 không giải thích được | Kiểm tra policy sampling, drop, pipeline và source counters |
| **Freshness** | Điểm mới nhất cách hiện tại bao lâu, có ingest lag không? | Logs đến muộn 6 phút trong incident | So event time/ingest time, heartbeat và exporter queue |
| **Correctness / semantics** | Metric có đúng đơn vị, loại, cách tính tử/mẫu, business outcome không? | Metric `completed` đếm cả retry attempts | Kiểm tra định nghĩa và đối soát dữ liệu nghiệp vụ |
| **Representativeness** | Mẫu có đại diện lỗi, cohort và phân bố workload không? | Traces thành công được chọn nhiều hơn timeout | Kiểm tra sampling strategy và tỷ lệ lấy mẫu từng nhóm |
| **Comparability / joinability** | So với baseline được không; khóa và timestamp có tin cậy không? | Đổi tên nhãn version, clock skew, correlation ID mất qua queue | Chuẩn hóa cửa sổ, cohort và context propagation |

Có thể bổ sung **availability, tính toàn vẹn và quyền truy cập**: một nguồn có dữ liệu nhưng incident team không có quyền truy vấn cũng không hữu ích cho điều tra. Tuy nhiên, thiếu quyền không phải lý do để mở rộng quyền truy cập vô hạn; hãy sử dụng quy trình truy vấn an toàn do tổ chức cho phép.

### 3.2. Khai báo “mức tin cậy” của từng kết luận

Một bảng tình trạng nhanh trong incident:

| Khẳng định | Nguồn | Chất lượng nguồn | Điều có thể kết luận |
| --- | --- | --- | --- |
| Gateway vẫn nhận request đều | Counter ingress + access logs có coverage ổn định | Tương đối cao | Pha tiếp nhận chưa dừng hoàn toàn |
| “Worker không lỗi” | Log query trong lúc collector đang drop | **Thấp** | Không đủ bằng chứng để tuyên bố worker khỏe |
| Trace không có bước payment | Head sampling + thiếu propagation qua webhook | Thấp cho riêng luồng webhook | Không thể khẳng định payment không chạy |
| Order confirmation giảm | Business ledger có timestamp và cohort, dữ liệu đủ trưởng thành | Cao nếu đã đối soát ngữ nghĩa | Có tác động nghiệp vụ cần giảm thiểu |
| DLQ tăng | Broker native counter/queue depth | Cao khi metric exporter khỏe và định nghĩa rõ | Có event không xử lý bình thường; chưa biết mọi nguyên nhân |

Ghi **độ chắc chắn của phát biểu**, không chỉ chấm điểm dashboard “xanh/đỏ”. Một tín hiệu có thể rất tin cậy cho câu hỏi “có request đến gateway không?” nhưng vô dụng cho câu hỏi “người dùng đã thanh toán thành công chưa?”.

## 4. Sampling: khi mẫu không đại diện tổng thể

### 4.1. Head sampling, tail sampling và log sampling

**Head-based sampling** quyết định chọn trace từ đầu đường đi, thường trước khi biết request thành công hay lỗi. Khi dùng xác suất chọn nhỏ, các lỗi hiếm có thể vắng mặt hoàn toàn trong tập trace, ngay cả khi hệ thống thực sự có lỗi. Cơ chế liên tục/consistent sampling cũng phụ thuộc khả năng truyền context giữa service.

**Tail-based sampling** đưa ra quyết định khi có thêm spans và kết quả, có thể ưu tiên trace lỗi hoặc chậm. Nó hữu ích để điều tra lỗi, nhưng collector cần buffer, tài nguyên và thời gian ra quyết định. Nếu collector quá tải hoặc trace không hoàn chỉnh, những dữ liệu đáng quan tâm nhất vẫn có thể bị bỏ. Tỷ lệ trace lỗi cao trong tập tail-sampled **không đại diện** error rate của toàn hệ thống.

**Log sampling** có thể theo xác suất, mức độ nghiêm trọng, logger, tenant, version, route hoặc quota. Nếu log `INFO` được giữ 1/100 còn log `ERROR` giữ toàn bộ khi khỏe, tỷ trọng ERROR trong logs **không phải** tỷ lệ request thất bại. Trong incident, chính log ERROR có thể bị drop khi pipeline bão hòa, làm mẫu thiên lệch theo cách ngược lại.

### 4.2. Ví dụ: không thấy lỗi trong 100 traces

Giả sử tỷ lệ lỗi thực là **1%** và 100 traces được chọn **ngẫu nhiên độc lập**, với xác suất một trace là lỗi không bị thiên lệch. Xác suất **không thấy trace lỗi nào** là:

```text
P(0 trace lỗi | p = 1%, n = 100)
  = (1 - 0,01)^100
  ≈ 0,366 = 36,6%
```

Ngay cả khi thật sự có 1% lỗi, kết quả “0/100 sampled traces lỗi” hoàn toàn có thể xảy ra. Do đó:

- “Không có lỗi trong sample” **không chứng minh** error rate bằng 0.
- Ví dụ xác suất trên **chỉ đúng theo giả định độc lập và chọn mẫu đại diện**; với trace sampling có điều kiện, tail policy, retries liên quan hay mất dữ liệu phụ thuộc trạng thái quá tải, phép tính không còn trực tiếp áp dụng.
- Đơn vị đếm cũng quan trọng: **100 traces** không nhất thiết tương đương 100 người dùng hay 100 logical operations.

Trong ứng cứu, tính trọng tâm là **độ phủ và đường lỗi được quan sát**, không đưa ra “kết luận thống kê” chỉ từ một số lượng spans.

### 4.3. Sampling của metrics khác sampling của traces

Metrics như counters và histograms thường được cập nhật tại nguồn cho nhiều sự kiện rồi được **scrape theo chu kỳ**. Không nên hiểu `scrape_interval=30s` là “chỉ đo 1 trên 30 request”. Nếu instrumentation ghi tất cả request vào counter, một mẫu scrape có thể chứa tổng tích lũy của hàng nghìn request giữa hai lần scrape.

Tuy nhiên, scrape vẫn có giới hạn:

- Spike ngắn có thể bị **làm mượt** khi dùng `rate()[5m]`; điều này khác với việc bỏ qua mọi request trong khoảng.
- Khi target không được scrape hoặc exporter chết, counter update không đến backend.
- Counter reset khi process khởi động lại; **không trừ hai giá trị counter thô** rồi xem hiệu là số giao dịch.
- Histogram có bucket hữu hạn và tạo percentile **xấp xỉ**, không phải danh sách tất cả durations.
- Một số hệ thống phát **client-side sampled metrics**; phải biết chính sách thực tế trước khi giả định counter đại diện toàn bộ.

### 4.4. Dữ liệu thiếu ngẫu nhiên hay thiếu đúng lúc hệ thống lỗi?

Phân biệt ba kiểu tư duy về missingness:

| Kiểu | Giải thích đơn giản | Ví dụ observability | Hệ quả |
| --- | --- | --- | --- |
| **MCAR** – thiếu không phụ thuộc dữ liệu xét đến | Khả năng thiếu không liên hệ với outcome hay biến liên quan | Một bộ ghi chọn ngẫu nhiên độc lập rồi mất bản ghi | Có thể suy luận bằng phương pháp thống kê phù hợp nếu giả định thực sự đúng |
| **MAR** – thiếu phụ thuộc biến đã quan sát | Xác suất thiếu thay đổi theo thông tin đã biết | Region B có quota sampling thấp hơn A; region được ghi nhận | Có thể điều chỉnh theo region nếu biết xác suất và nguồn đủ |
| **MNAR** – thiếu phụ thuộc chính outcome/giá trị khó quan sát | Record lỗi bị drop nhiều hơn vì error burst làm collector bão hòa | Trace của request timeout ít được xuất nhất | Tỷ lệ từ bản ghi còn lại thường bị **thiên lệch không thể sửa chỉ bằng phép chia đơn giản** |

Đây là mô hình khái niệm, không phải nhãn tự suy ra từ một dashboard. Khi thiếu bản ghi đúng lúc lỗi nghiêm trọng, nên coi **representativeness là chưa được chứng minh**, không ngoại suy từ phần dữ liệu còn lại.

### 4.5. Khi nào được ước lượng từ mẫu?

Nếu mỗi logical operation được chọn với xác suất **đã biết**, phù hợp và không bị drop phụ thuộc outcome sau sampling, có thể dùng các phương pháp trọng số hoặc khoảng tin cậy. Ví dụ khi các request được chọn ngẫu nhiên đồng đều với xác suất 10%, **về kỳ vọng** có thể nhân tổng đếm mẫu với 10 để ước lượng tổng đếm, nhưng:

- Phải biết hệ thống chọn mẫu ở **đơn vị nào** (request/trace/operation/event).
- Sample fraction **không nhất thiết là tỷ lệ records thực sự ingest**.
- Nếu sampling khác theo cohort/loại lỗi, cần xem xác suất chọn **từng nhóm**, không nhân tất cả cùng một số.
- Nếu collector bỏ thêm records không đều, tính đại diện đã mất, việc “chia cho 10%” có thể sai nặng.
- Ước lượng vẫn có bất định; không dùng nó để đối soát payment hoặc trạng thái cuối của từng đơn.

Trong incident, số liệu kinh doanh đã được kiểm chứng ngữ nghĩa thường thích hợp hơn để xác định impact; traces được dùng chủ yếu để tìm **cơ chế**.

## 5. Dữ liệu thiếu: zero, absent, stale, delayed và dropped

### 5.1. Bốn câu hỏi để giải thích một khoảng trống

Nếu một biểu đồ lỗi chuyển về 0 sau T0, phải hỏi:

1. **Zero được đo thật không?** Có counter đầy đủ, request count, timestamps và nguồn không bị thiếu không?
2. **Series biến mất?** Không có metric có nhãn tương ứng, đặc biệt label error code/version có thể chỉ xuất hiện khi sự kiện tồn tại.
3. **Dữ liệu đến trễ?** Backend mới ingest sau vài phút; graph hiện tại chưa phản ánh event time gần đây.
4. **Dữ liệu bị drop?** Collector/exporter/processor/backend vượt giới hạn hoặc thay đổi sampling/filter đúng lúc có lỗi.

**Không được tự động chuyển mọi no-data thành 0** trong phép tính error rate. Nếu một nhóm có 5xx series vắng mặt trong khi denominator vẫn tồn tại, nguyên nhân có thể là chưa có 5xx **hoặc** pipeline bị lỗi theo nhãn; cần kiểm tra coverage. Nếu cả numerator và denominator mất, phép chia không có nghĩa.

### 5.2. Độ trễ hiển thị làm timeline lệch

Dùng chung múi giờ và phân biệt:

- **Event time:** lúc sự kiện thực tế xảy ra tại ứng dụng/broker.
- **Observed/export time:** lúc exporter hoặc collector nhận bản ghi.
- **Ingest/index time:** lúc backend truy vấn được bản ghi.
- **Alert evaluation time:** lúc rule được đánh giá và kích hoạt.

Một log lỗi có event time **14:02** nhưng ingest lúc **14:08** không chứng minh lỗi chỉ bắt đầu lúc 14:08. Khi lập timeline T0, nêu rõ timestamp nào được dùng, độ chính xác của đồng hồ và ingest lag; tránh gán quan hệ “A xảy ra trước B” khi clock skew lớn hơn khoảng cách giữa chúng.

Sử dụng **heartbeat hoặc một luồng kiểm tra định kỳ** có định nghĩa rõ để đo freshness. Một dịch vụ vốn ít traffic không có logs trong 10 phút có thể bình thường; nhưng mất heartbeat kỳ vọng mỗi phút lại là dấu hiệu đáng điều tra.

### 5.3. Các đường lỗi có thể không phát log

Một request có thể chết:

- Trước khi đi vào gateway (DNS/TLS/connect failure).
- Ở gateway trước khi truyền context cho ứng dụng.
- Trong process crash/OOM, trước khi flush log/traces.
- Khi async worker đã nhận message nhưng chết trước ack.
- Tại provider bên ngoài không truyền trace context.
- Trong transaction đã commit nhưng response bị mất.

Vì vậy, **không có log ở một service** chưa đủ để khẳng định service đó không nhận request; **có log “accepted”** chưa đủ để khẳng định business operation đã hoàn thành. Cần ít nhất một nguồn kiểm chứng độc lập nếu quyết định có hậu quả lớn.

## 6. Truy vấn và kiểm tra thực tế khi pipeline quan sát không đáng tin

Các truy vấn PromQL bên dưới **chỉ minh họa** và giả định có metric/label phù hợp. Trong hệ thống thật cần xác nhận exporter, kiểu counter/gauge, tên metric, reset behavior và quy tắc alert. Không thực thi trên hệ thống thực nếu chưa có quyền/phạm vi phù hợp.

### 6.1. Đếm tổng request, không chỉ error rate

```promql
# Tổng ingress requests/giây theo region
sum by (region) (
  rate(http_server_requests_total{
    service="orders-api", route="/orders"
  }[5m])
)
```

Đọc thêm counter errors cùng region, version và **denominator**. Tỷ lệ lỗi 0% với 0 request khác tỷ lệ lỗi 0% với 100.000 requests. Nếu hệ thống bị gián đoạn ở trước gateway, ingress counter có thể giảm: bổ sung client/synthetic or edge telemetry.

### 6.2. Phát hiện series biến mất

```promql
# 1 nếu KHÔNG có mẫu của metric này trong cửa sổ giả định
absent_over_time(
  http_server_requests_total{
    service="orders-api", region="region-A"
  }[10m]
)
```

Hàm `absent_over_time` trả tín hiệu khi **không có series phù hợp với bộ lọc và cửa sổ**; nó không tự xác định nguyên nhân. Nếu bộ lọc nhãn sai từ đầu, hàm cũng cảnh báo; nếu service hoàn toàn không có traffic và counter chưa được khởi tạo, cần kiểm tra chính sách instrumentation. Nên bổ sung heartbeat/target-health và danh sách target mong đợi.

```promql
# 0 nghĩa là target được scrape nhưng không phản hồi thành công
up{job="orders-api"} == 0
```

`up == 0` **khác** với việc series `up` vắng mặt hoàn toàn. Khi target không được khám phá hoặc không có label đúng, biểu thức có thể không trả chuỗi, do đó cần kết hợp monitoring sự hiện diện của target.

### 6.3. Kiểm tra exporter drops và ingest lag

Giả định collector có metrics tùy biến:

```promql
# Tốc độ bản ghi bị drop/refused theo tín hiệu và vùng
sum by (signal, region) (
  rate(telemetry_records_dropped_total[5m])
)
```

```promql
# Số giây từ lần export thành công gần nhất (gauge có timestamp Unix)
time() - max by (region, signal) (
  telemetry_last_successful_export_timestamp_seconds
)
```

Đây là **tên metric minh họa**, không khẳng định các collector mặc định có sẵn. Metric drops do cùng collector phát ra cũng có thể biến mất khi collector bị lỗi, nên **không có series drop không chứng minh drop bằng 0**. Kiểm tra từ collector, backend ingress, queue/buffer và synthetic heartbeat độc lập nếu có.

### 6.4. Business SLI và tính đúng ngữ nghĩa

```promql
# Ví dụ counter xác nhận đơn hoàn tất đúng hạn theo cohort
sum by (region) (
  increase(order_operations_completed_total{
    result="on_time"
  }[10m])
)
```

Không lấy ngay con số này làm tỷ lệ success nếu số operations bắt đầu và kết thúc lệch cửa sổ hoặc có nhiều attempts/operation. Đối với quy trình bất đồng bộ, tốt hơn là tính theo **cohort bắt đầu** đã đủ thời gian quan sát, rồi xác định outcome đúng hạn theo state/audit đã đối soát. Query này chỉ hữu ích khi metric `completed_total` phát một lần cho mỗi operation và đã xác minh semantics.

### 6.5. Histogram, quantile và số mẫu

```promql
# p95 thời gian xử lý worker (classic histogram, giây)
histogram_quantile(
  0.95,
  sum by (le, region) (
    rate(order_worker_duration_seconds_bucket[5m])
  )
)
```

Cần xem request/job count, bucket boundaries và coverage; p95 từ 10 samples biến động mạnh. Histogram quantile chỉ xấp xỉ giá trị dựa trên buckets; không lấy trung bình các p95 riêng lẻ để tạo “p95 toàn hệ thống”. Nếu metric chỉ đo handler, nó **bỏ qua thời gian đợi queue**, nên phải bổ sung end-to-end business latency.

## 7. Tính khoảng giới hạn khi kết quả một phần chưa xác định

Một kỹ thuật hữu ích khi telemetry thiếu là **đưa ra khoảng giới hạn thay vì một tỷ lệ chính xác giả**.

Giả sử trong một cohort **4.000 đơn hàng đã đủ hạn đánh giá**:

- **3.400** đơn đã xác minh hoàn thành đúng hạn;
- **400** đơn đã xác minh không hoàn thành đúng hạn;
- **200** đơn chưa xác định được kết quả vì dữ liệu/audit đang không đủ.

Nếu giả định ba nhóm **không trùng nhau** và tổng đủ 4.000, tỷ lệ hoàn tất đúng hạn thực nằm trong khoảng:

```text
Tỷ lệ tối thiểu = 3.400 / 4.000 = 85,0%
Tỷ lệ tối đa   = (3.400 + 200) / 4.000 = 90,0%

Vậy: success trong [85%, 90%]
```

Khoảng này **không phải khoảng tin cậy thống kê**. Nó là **giới hạn logic** với những outcome chưa biết: trong trường hợp bi quan mọi unknown không thành công; trong trường hợp lạc quan tất cả unknown đều thành công. Nếu mục tiêu phục vụ là 99%, cả mức tối đa 90% vẫn thấp hơn mục tiêu, nên **có đủ cơ sở xác định tác động nghiêm trọng dù 200 outcome còn thiếu**.

Cần thận trọng:

- Tổng số operations đủ điều kiện phải được xác minh độc lập và **không đếm retry thành operation mới**.
- Một “unknown” có thể chỉ là backend audit chậm, không phải user operation thất bại; đừng tự chuyển unknown thành fail hoặc success nếu định nghĩa SLI không quy định.
- Nếu số operations đầu vào cũng có thể thiếu, phải đánh giá **bất định của mẫu số** trước; khoảng trên không còn hợp lệ.
- Với những giao dịch tiền tệ, mỗi operation unknown có thể đòi hỏi đối soát riêng dù tỷ lệ tổng đã đủ để ra quyết định severity.

Đây là cách diễn đạt trung thực hơn câu “hệ thống thành công đúng 87,5%” khi không có căn cứ phân bổ 200 trường hợp thiếu.

## 8. Quy trình chẩn đoán khi telemetry bị thiếu hoặc sai lệch

### Bước 1. Xác định câu hỏi và mức ảnh hưởng người dùng

Bắt đầu từ hành trình nghiệp vụ, cohort bị ảnh hưởng, SLI liên quan, T0 ước lượng và severity theo quy định. Đừng chờ đủ traces rồi mới bảo vệ người dùng. Ví dụ câu hỏi: “Checkout đã được nhận nhưng xác nhận đơn bị chậm; liệu worker không xử lý hay chỉ trace của worker mất?”.

### Bước 2. Lập bản đồ nguồn tín hiệu và đường dữ liệu

Ghi rõ mỗi nguồn phát ở đâu, đi qua agent/collector/backend nào, retention và policy sampling nào. Đặc biệt đánh dấu những nguồn **cùng phụ thuộc một collector**: metrics, logs và traces tuy là ba loại dữ liệu, nhưng nếu tất cả đi qua cùng pipeline hỏng thì **không phải ba bằng chứng độc lập**.

### Bước 3. Kiểm tra health của công cụ đo

Đọc ingest lag, heartbeat, exporter drops, agent/collector restarts, quota, index lag, scrape health, target discovery, sampling config và cardinality limiting. So dữ liệu ở **nguồn** với dữ liệu ở **backend** khi có counters đáng tin.

Nêu ra ba khả năng khác nhau: dịch vụ ngừng làm việc, instrumentation ngừng phát, hoặc pipeline không nhận/lưu được. Không chốt kết luận dựa chỉ vào dashboard bị trống.

### Bước 4. Tìm nguồn đối chứng có ý nghĩa

Ưu tiên business state/audit, broker native metrics, API ingress, synthetic probes hoặc nguồn bên ngoài **có quyền truy cập và giới hạn tải**. Chọn cùng region, route, version, thời điểm và logical operation; kiểm tra sự khác biệt về ngữ nghĩa.

Một nguồn khác loại không mặc nhiên độc lập: broker exporter và application metrics có thể dùng cùng collector; business dashboard cũng có thể tính từ chính stream events đang mất.

### Bước 5. Ghi khoảng bất định và giả thuyết có phản chứng

Tách dữ kiện thành **đã xác minh**, **ước tính**, **chưa xác định**. Nếu biết numerator/denominator một phần, dùng giới hạn logic như phần 7. Ghi dự đoán cho hai giả thuyết cạnh tranh:

> **H1 – Worker thực sự không hoàn tất job:** nếu đúng, business completion giảm, pending/queue age tăng, broker delivery có lỗi hoặc consumer throughput giảm.
>
> **H2 – Chỉ observability bị mất:** nếu đúng, log/trace coverage giảm nhưng business completion, queue age, state transitions từ nguồn độc lập vẫn bình thường.

Hai giả thuyết **có thể cùng đúng**: worker gặp lỗi và pipeline cũng drop logs vì cùng đợt quá tải. Khi đó việc sửa telemetry không được coi là đã khôi phục nghiệp vụ.

### Bước 6. Chọn phép kiểm tra an toàn và giảm thiểu có owner

Ưu tiên dashboard hiện hữu, truy vấn index theo cửa sổ/định danh hẹp và config diff. Query DB production phải giới hạn phạm vi và không làm full scan; không bật debug logging cho toàn fleet hay nâng trace sampling lên 100% giữa overload nếu chưa đánh giá chi phí.

IC có thể cho rollback/cô lập phiên bản lỗi theo runbook **song song** với việc sửa collector, nhưng đội cần ghi rõ mốc thay đổi và guardrails. Việc khôi phục telemetry không thể thay thế các biện pháp đảm bảo giao dịch đúng.

### Bước 7. Xác nhận phục hồi theo hai trục

**Trục 1 – Dịch vụ:** completion SLI, lỗi nghiệp vụ, pending quá hạn, consumer lag, DLQ, trạng thái cuối và nhóm người dùng bị ảnh hưởng.

**Trục 2 – Khả năng quan sát:** target scrape/heartbeat, collector ingest/export, drop/refused, độ trễ index, coverage theo region/version, trace propagation và tính đại diện của sample.

Một trong hai trục còn bất thường thì báo trạng thái đúng mức: “dịch vụ đang phục hồi, dữ liệu quan sát chưa đầy đủ” hoặc “đã khôi phục telemetry nhưng tác động nghiệp vụ vẫn tồn tại”. Việc đóng incident phải theo tiêu chí phục hồi của tổ chức và còn kế hoạch xử lý các trạng thái chưa xác định.

```mermaid
flowchart TD
    A[User SLI hoặc phản ánh cho thấy bất thường] --> B[Định nghĩa impact, T0 và cohort]
    B --> C[Kiểm tra tính mới, độ phủ và nguồn telemetry]
    C --> D{Nguồn có đủ chất lượng cho câu hỏi?}
    D -- Có --> E[So metrics, logs, traces, business state]
    D -- Không --> F[Đánh dấu blind spot, tìm nguồn độc lập]
    F --> G[Ước lượng khoảng impact và giả thuyết]
    E --> G
    G --> H[IC chọn phép kiểm tra/giảm thiểu an toàn]
    H --> I[Đo phục hồi nghiệp vụ VÀ độ tin cậy observability]
    I --> J{Hai trục và trạng thái tồn đã đạt tiêu chí?}
    J -- Chưa --> C
    J -- Rồi --> K[Postmortem không đổ lỗi và cải tiến runbook]
```

## 9. Case study giả định: dịch vụ xử lý đơn lỗi khi collector cũng mất dữ liệu

> **Toàn bộ thời điểm, metric và số liệu sau đây là giả định để luyện chẩn đoán.** Chúng không đại diện cho một hệ thống thật hay ngưỡng SEV/SLO mặc định.

### 9.1. Kiến trúc và tình huống

Một hệ thống nhận đơn bất đồng bộ:

```mermaid
flowchart LR
    U[Người dùng] --> G[API gateway]
    G --> A[orders-api trả 202]
    A --> Q[[orders-events]]
    Q --> W[fulfillment-worker]
    W --> D[(order state database)]
    G -. logs/metrics .-> C[Telemetry collector]
    A -. traces/logs .-> C
    W -. traces/logs .-> C
    C --> O[(Observability backend)]
    D --> R[Business reconciliation có kiểm soát]
```

Chỉ số **HTTP 202** phản ánh tiếp nhận; chỉ số **đơn xác nhận đúng hạn** phản ánh kết quả người dùng. Phiên bản worker `v4.0` được rollout trong region A lúc **14:00**. Khoảng **14:01**, một số giao dịch bị chậm do worker chờ database lock lâu hơn trước. Lượng logs lỗi tăng khiến collector buffer đầy từ khoảng **14:05**; một phần traces/logs bị drop, còn dashboard gateway vẫn xanh.

### 9.2. Timeline và chất lượng bằng chứng

| Thời điểm giả định | Sự kiện/quan sát | Chú ý độ tin cậy |
| --- | --- | --- |
| 13:40–13:50 | Business completion gần baseline 99%; telemetry khỏe | Dữ liệu đã trưởng thành, đối chiếu được |
| 14:00 | Worker v4.0 rollout tại region A | Sự kiện thay đổi, chưa mặc định là nguyên nhân |
| 14:01–14:03 | Completion SLI giảm và queue age tăng | T0 ước lượng theo nguồn business/broker |
| 14:05 | Collector exporter queue đầy, dropped traces/logs tăng | Blind spot trùng giai đoạn incident |
| 14:08 | Support báo đơn chờ; gateway 202 vẫn bình thường | Cảnh báo tổng API bỏ sót tác động |
| 14:10 | IC mở điều phối, giao hai nhánh kiểm tra dịch vụ và observability | Không chờ sửa telemetry mới bảo vệ người dùng |
| 14:14 | Đối soát ledger và broker xác nhận còn đơn pending | Bằng chứng độc lập với log collector |
| 14:18 | DB lock wait và worker v4.0 processing time tăng ở nhóm có dữ liệu đáng tin | Ủng hộ giả thuyết về worker/transaction |
| 14:21 | Rollback worker theo runbook và đánh giá tương thích dữ liệu | Giảm thiểu, chưa phải root cause cuối |
| 14:24 | Thông lượng xử lý thành công tăng, queue age bắt đầu giảm | Đang phục hồi; backlog còn |
| 14:35–14:45 | Cohort sau rollback có completion gần baseline | Cần đủ thời gian quan sát outcome |
| 14:50 | Collector trở lại bình thường và dữ liệu tồn được kiểm tra/đối soát | Phục hồi cả hai trục theo giả định |

Một số traces lỗi không tồn tại trong backend **không chứng minh worker không nhận job**. Broker delivery, DB state và status từ nguồn đối soát cho thấy công việc có xảy ra và còn pending. Ngược lại, việc collector drop traces cũng **không tự giải thích** vì sao người dùng không nhận xác nhận đúng hạn.

### 9.3. Bảng đối soát tác động theo khoảng giới hạn

Mỗi hàng dưới đây là **4.000 logical orders bắt đầu trong cửa sổ 10 phút**, đã đủ thời gian để đánh giá tiêu chí hoàn tất. Các nhóm kết quả không trùng nhau, mẫu số được xác minh từ nguồn đầu vào có kiểm soát.

| Cohort bắt đầu | Hoàn tất đúng hạn đã xác minh | Không đúng hạn đã xác minh | Chưa xác định | Khoảng tỷ lệ hoàn tất đúng hạn |
| --- | ---: | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 3.970 | 20 | 10 | **99,25%–99,50%** |
| Incident 14:04–14:14 | 3.400 | 400 | 200 | **85,00%–90,00%** |
| Sau giảm thiểu 14:35–14:45 | 3.960 | 30 | 10 | **99,00%–99,25%** |

Mỗi khoảng được tính từ `confirmed/4000` đến `(confirmed+unknown)/4000`. Vì **mức tối đa trong incident chỉ 90%**, tác động rõ ràng dù không thể truy vấn 200 trạng thái. Khoảng sau giảm thiểu có mức tối thiểu 99%, nhưng vẫn cần kiểm tra 10 operation chưa rõ trạng thái, queue age, hành trình download/notification nếu thuộc SLI và độ ổn định trước khi tuyên bố khôi phục hoàn toàn.

**Không nhầm các khoảng trên với confidence interval.** Chúng giả định 4.000 operation đã được ghi nhận đầy đủ. Nếu đầu vào cũng mất, trước hết cần xác minh nguồn và mẫu số.

### 9.4. Vì sao dashboard có thể đánh lạc hướng?

Giả sử trong giai đoạn incident:

- Gateway báo hơn **99% HTTP 202**, vì chấp nhận order vẫn hoạt động.
- Traces dùng **head sampling 5%** ở ingress, không bao phủ trực tiếp kết quả xử lý bất đồng bộ về sau.
- Collector drop **nhiều records hơn ở lúc lỗi burst**; tỷ lệ thực tế phụ thuộc nguồn và thời điểm.
- Logs worker v4.0 gần như biến mất trong các phút có lỗi nặng.

Khi đó, việc thấy “không có trace lỗi ở backend” vừa có thể do **không được sample**, vừa do **không có propagation qua queue**, vừa do **collector drop**. Không lấy 5% nhân với một “tỷ lệ collector giữ được” chưa kiểm chứng rồi tuyên bố chính xác 2% operations đã được quan sát, vì việc mất dữ liệu có thể phụ thuộc outcome.

Nguồn đối chứng mạnh hơn trong ca này là: business ledger được truy vấn giới hạn, broker delivery/age từ nguồn đáng tin và các mốc thay đổi có hiệu lực. Chúng cho thấy tác động không phải ảo giác dashboard.

### 9.5. Kiểm định giả thuyết thay vì khẳng định quá sớm

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng làm yếu |
| --- | --- | --- |
| **H1 – Chỉ có lỗi observability** | Business completion/queue age thật không suy giảm; chỉ logs/traces vắng | Ledger cho thấy nhiều order không hoàn tất, queue age tăng |
| **H2 – Worker v4.0 kéo dài transaction/lock wait** | Processing time/lock wait tăng trong v4.0, worker cũ ít bị; rollback giúp throughput tăng | Cùng cơ chế/lỗi đã xảy ra trước rollout hoặc không đổi sau rollback |
| **H3 – Broker hoàn toàn mất message** | Không có delivery/ack hay consumer activity cho các event liên quan | Broker ghi có delivery; nhiều worker xử lý chậm chứ không mất mọi event |
| **H4 – Collector bão hòa làm thiếu bằng chứng** | Exporter queue/drops tăng, backend nhận không đủ; collector ổn lại khi tải giảm | Tất cả source/ingest counts và heartbeat đầy đủ, không có gap |

Các giả thuyết **H2 và H4 có thể cùng đúng**. Trong ví dụ, các bằng chứng từ trace còn lại, lock metrics, config diff và phục hồi sau rollback ủng hộ H2. Nhưng cần postmortem để xác nhận cơ chế transaction trong v4.0, tránh coi rollback như phép chứng minh nhân quả tuyệt đối.

### 9.6. Hành động và truyền thông của Incident Command

IC phân công người điều tra **ảnh hưởng nghiệp vụ** và người điều tra **telemetry pipeline**. Remediation lead rollback worker theo runbook có guardrails, đồng thời tránh tăng debug sampling vô hạn. Đội giữ một timeline chung, ghi nguồn đã xác minh và gắn “có thể bị thiếu dữ liệu” với các kết luận dựa vào log/trace.

**Cập nhật giả định 14:16:**

> Từ khoảng 14:01, một phần đơn hàng được tiếp nhận nhưng chưa xác nhận đúng hạn tại region A. Hệ thống log/trace đang mất một phần dữ liệu nên biểu đồ HTTP 202 không phản ánh đầy đủ tác động. Bằng chứng từ trạng thái đơn và hàng đợi xác nhận ảnh hưởng nghiệp vụ; đội đang điều tra khả năng worker xử lý chậm và chuẩn bị giảm thiểu an toàn. Chưa kết luận nguyên nhân gốc duy nhất.

**Cập nhật giả định 14:38:**

> Sau rollback worker, tốc độ hoàn tất và tuổi hàng đợi đang trở về phạm vi bình thường; dữ liệu đối soát cho thấy tỷ lệ hoàn tất đúng hạn của nhóm mới gần baseline. Một số giao dịch còn chưa xác định được trạng thái và hệ thống telemetry vẫn được theo dõi, nên đội tiếp tục xác nhận phục hồi trước khi kết thúc incident.

Vào 14:50, nếu business SLI đã ổn định, giao dịch tồn có chủ sở hữu và telemetry coverage/lag trở về ngưỡng theo quy định, IC mới có đủ bằng chứng xác nhận trạng thái phục hồi theo chính sách. Nếu dữ liệu quan sát vẫn thiếu, phải ghi rõ giới hạn trong thông báo và kế hoạch theo dõi, không công bố một tỷ lệ lỗi giả chính xác.

## 10. An toàn và khả năng vận hành của hệ thống observability

Trong một sự cố, telemetry không nên trở thành nguồn tạo thêm sự cố. Các nguyên tắc:

- **Giới hạn chi phí:** bounded buffers/queues, memory limiter, rate limits và tài nguyên riêng cho collector để không làm ứng dụng cạn CPU/memory.
- **Hành vi lúc quá tải:** chính sách drop/sampling rõ ràng, ưu tiên giữ tín hiệu cần thiết và **đếm được số dropped records** khi có thể; đo bằng nguồn độc lập nếu collector hỏng hoàn toàn.
- **Tránh high cardinality:** không đưa request ID, trace ID, order ID hoặc email làm nhãn metrics. Dùng logs/traces hoặc exemplars có kiểm soát để tra chi tiết.
- **Dữ liệu nhạy cảm:** không xuất payload thanh toán, token, thông tin định danh và trace baggage nhạy cảm vào nơi truy cập rộng.
- **Tính nhất quán:** contract instrumentation/version/labels, NTP hoặc đồng bộ đồng hồ, correlation ID qua queue/webhook và định nghĩa SLI theo kết quả nghiệp vụ.
- **Khả năng chịu lỗi của alert:** ngoài lỗi ứng dụng, cần alert riêng cho scrape target mất, heartbeat không đến, ingest lag, drop rate, collector restart và coverage theo region/version.
- **Ranh giới truy cập:** dùng tài khoản/quyền hạn incident, giới hạn truy vấn, không thu thập hoặc chia sẻ quá mức cần thiết.
- **Graceful degradation:** khi backend logs/traces ngừng, vẫn cần kênh business reconciliation hoặc synthetic checks đủ độc lập để biết người dùng có đang bị ảnh hưởng.

Không nên chuyển sang ghi log toàn bộ body hay tăng sampling lên 100% “cho chắc” khi pipeline đang quá tải. Nếu thực sự cần thay đổi sampling, phải có owner, phạm vi cohort/route giới hạn, thời hạn và rollback, theo dõi collector capacity và dữ liệu riêng tư.

## 11. Hành động sau sự cố: runbook, postmortem và diễn tập

### 11.1. Postmortem không đổ lỗi

Một postmortem tốt ghi **hai đường sự kiện song song**: tác động nghiệp vụ và khả năng quan sát nó.

```text
Hành trình người dùng và định nghĩa thành công:
T0 / T_detect / T_mitigate / T_recover:
Phạm vi cohort và các operation có outcome chưa rõ:
Nguồn đo tác động được coi là đáng tin và vì sao:
Các nguồn telemetry thiếu, độ phủ và khoảng thời gian:
Sampling policy tại T0; collector/backend version, quota:
Ingest/export lag, drops, sampling và nhãn bị đổi:
Giả thuyết dịch vụ vs giả thuyết pipeline; phản chứng:
Quyết định giảm thiểu, guardrails, ảnh hưởng phụ:
Kết quả nghiệp vụ trước/trong/sau và phương án đối soát:
Giới hạn vẫn tồn tại khi công bố phục hồi:
Cải tiến có owner, tiêu chí kiểm chứng và game day:
```

Không dừng ở “người trực không xem dashboard đúng” hoặc “kỹ sư quên cấu hình collector”. Hỏi **vì sao dashboard không biểu thị no-data, vì sao chỉ số thành công nghiệp vụ không alert, vì sao collector dễ rơi vào quá tải đúng khi logs lỗi tăng và vì sao runbook thiếu nguồn kiểm chứng dự phòng**.

### 11.2. Bảng cải tiến có thể đo được

| Lỗ hổng đã xác minh | Hành động | Cách kiểm định |
| --- | --- | --- |
| Collector drops khi lỗi burst | Giới hạn buffer/processor, capacity plan, error/drop metrics được quan sát độc lập | Diễn tập burst logs trên môi trường an toàn, đo dropped, ingest lag và overhead |
| Alert im lặng khi series mất | No-data/heartbeat alert, phân biệt 0 với absent | Ngắt thử telemetry source trong game day và đo phát hiện |
| Head sampling bỏ qua lỗi hiếm | Chiến lược sampling theo outcome khi phù hợp, có kiểm soát chi phí | So mẫu với tập outcome nghiệp vụ đã biết |
| Mất context qua worker/queue | Correlation/event IDs, tracing links, integration tests | Diễn tập retry, DLQ, callback và kiểm tra đường truy vết |
| Chỉ đo HTTP 202 | Business completion SLI và trạng thái cuối theo cohort | Tạo failure scenario ở worker và xác nhận alert đúng |
| Dashboard sai do nhãn phiên bản đổi | Contract test cho labels, service/version mapping, checklist rollout | Kiểm tra dashboards/alerts trên release canary |
| Chưa biết mức thiếu dữ liệu | Ingest/export counters, heartbeat, đối chiếu nguồn–đích | Game day collector unavailable với chỉ số coverage theo vùng |
| Reconciliation gây query tốn tài nguyên | Index/summary an toàn, quyền truy cập và rate limit | Diễn tập tra một cohort nhỏ, đo latency/tải truy vấn |

### 11.3. Diễn tập “mù observability” an toàn

Một game day hữu ích không chỉ gây lỗi dịch vụ mà còn giả lập **mất một phần telemetry** trong môi trường có guardrails:

1. Giả lập worker chậm/đơn pending trên dữ liệu test.
2. Cho một region mất logs hoặc traces có kiểm soát, nhưng vẫn giữ business state/metrics độc lập.
3. Yêu cầu đội xác định tác động **mà không dựa vào dashboard bị mất**.
4. Đo thời gian xác định T0, phân biệt zero/no-data và tìm được nguồn đối chứng.
5. Diễn tập quy trình giảm thiểu an toàn và đối soát những operation unknown.
6. Khôi phục pipeline; kiểm tra backfill, duplicates, timestamp ordering và độ phủ.
7. Cập nhật runbook, alert, dashboard và owner từ kết quả thực nghiệm.

Không chủ động cắt observability hoặc tạo giao dịch thật trên production nếu chưa được cho phép rõ, chưa có giới hạn phạm vi và kế hoạch rollback.

## 12. Checklist trực on-call khi dữ liệu chưa đầy đủ

- [ ] Đã xác định kết quả nghiệp vụ, cohort người dùng, phạm vi và T0 ước tính.
- [ ] Đã phân biệt “không thấy lỗi” với “đã đo và không có lỗi”.
- [ ] Đã kiểm tra nguồn metric/log/trace có bao phủ **đường lỗi** đang quan tâm.
- [ ] Đã xem **target health, heartbeat, freshness, scrape gaps, ingest lag, drops** và sampling config.
- [ ] Đã ghi rõ event time, ingest time, timezone, counter resets và thay đổi nhãn/phiên bản.
- [ ] Đã kiểm tra sampling theo request/trace/operation và nguy cơ bias theo cohort/outcome.
- [ ] Đã xem numerator/denominator/count, không tự đưa no-data về 0.
- [ ] Đã đối chiếu nguồn nghiệp vụ, broker hoặc synthetic độc lập và giới hạn truy vấn production.
- [ ] Đã đánh dấu bằng chứng nào được xác minh, ước lượng, chưa xác định và những giả định của khoảng giới hạn.
- [ ] Đã viết ít nhất hai giả thuyết cạnh tranh: lỗi nghiệp vụ thật và lỗi quan sát, có phản chứng.
- [ ] Đã ưu tiên giảm thiểu ảnh hưởng người dùng; không chờ toàn bộ telemetry trở lại nếu có biện pháp an toàn.
- [ ] Đã có owner/guardrails cho rollback, thay đổi collector/sampling và thao tác đối soát.
- [ ] Sau giảm thiểu, đã kiểm tra cả **business completion** lẫn **telemetry quality** và các operation pending/unknown.
- [ ] Đã ghi postmortem không đổ lỗi và cải tiến runbook/alert/game day.

## 13. Bài tập tự kiểm tra

**Bài 1 – Dashboard không có 5xx.** Từ 10:00, biểu đồ 5xx của region A trống; metric ingress cùng region cũng trống. Có thể kết luận region A không lỗi không?

**Gợi ý:** Không. Có thể target mất scrape, nhãn thay đổi hoặc toàn bộ dịch vụ/ngõ vào mất telemetry. Kiểm tra target discovery/up, heartbeat, API edge, synthetic và business outcome. Phân biệt chuỗi absent với zero thật.

**Bài 2 – Lấy mẫu 5%.** Có 2.000 request, head sampling 5%; tập traces lưu không có lỗi. Điều gì không được kết luận?

**Gợi ý:** Không được kết luận tỷ lệ lỗi tổng bằng 0. Sampling có thể bỏ sót lỗi hiếm; sample count và tính đại diện cần được kiểm chứng, chưa kể collector drop và các request không được trace.

**Bài 3 – 100 traces, tỷ lệ lỗi thật 1%.** Nếu mỗi trace là một phép lấy mẫu độc lập đại diện, xác suất không thấy lỗi trong 100 traces khoảng bao nhiêu?

**Gợi ý:** `0,99^100 ≈ 36,6%`. Kết quả 0 trace lỗi không phủ định khả năng tồn tại 1% lỗi. Công thức không dùng trực tiếp khi sample biased.

**Bài 4 – Khoảng giới hạn.** Trong 1.000 order đủ hạn, 820 hoàn tất đúng hạn, 100 đã xác minh không đúng hạn, 80 chưa biết. Hãy tính khoảng tỷ lệ hoàn tất.

**Gợi ý:** Thấp nhất `820/1000 = 82%`, cao nhất `(820+80)/1000 = 90%`. Đây là khoảng logic theo unknown, không phải confidence interval, và giả định mẫu số đúng.

**Bài 5 – Log xuất hiện trễ.** Event time của lỗi là 09:02, ingest time 09:09 và alert lúc 09:10. Có thể ghi T0 = 09:09 không?

**Gợi ý:** Không nên. T0 theo tác động người dùng và event time có chất lượng phù hợp, không mặc định ingest time. Kiểm tra clock skew, audit và SLI; ghi khoảng bất định nếu nguồn chưa đủ.

**Bài 6 – Collector báo không có drops.** Collector mất scrape từ 11:05 đến 11:10; trong dashboard dropped records ghi 0. Có thể tin không có mất logs?

**Gợi ý:** Không. Counter drop của chính collector có thể vắng hoặc stale. Cần kiểm tra target/heartbeat, queue/exporter, backend ingress và nguồn độc lập; không coi no-data là zero.

**Bài 7 – Telemetry đã phục hồi.** Sau sửa collector, traces xuất hiện lại nhưng tỷ lệ đơn hoàn tất đúng hạn vẫn 80%. Có thể đóng incident?

**Gợi ý:** Chưa. Khả năng quan sát được khôi phục không đồng nghĩa nghiệp vụ khôi phục. Tiếp tục điều tra nguyên nhân và giảm thiểu; xác nhận user SLI, queue, pending, DLQ, reconciliation.

**Bài 8 – Tăng sampling khi production quá tải.** Đội đề xuất bật trace 100% trên mọi region. Bạn cần đánh giá gì?

**Gợi ý:** Collector/backend headroom, buffer/drop, storage cost, dữ liệu nhạy cảm, tác động CPU/network và phạm vi quyền hạn. Ưu tiên sampling có giới hạn theo route/cohort và thời hạn rõ, hoặc dùng nguồn quan sát đã có để tránh làm tình hình tệ hơn.

**Bài 9 – Postmortem không đổ lỗi.** Một canary thay đổi tên metric, khiến dashboard trống mà không alert. Viết hai hành động cải tiến có thể đo được.

**Gợi ý:** Bổ sung contract test và kiểm tra dashboard theo canary/version; cấu hình no-data/heartbeat alert riêng với diễn tập ngắt series. Đặt owner, tiêu chí phát hiện và quy trình rollback instrumentation, không dừng ở quy kết người viết metric.

---

**Ghi nhớ:** **Telemetry cho biết phần đã được ghi nhận, không phải toàn bộ sự thật của hệ thống.** Sampling, thiếu propagation, collector drops, ingest lag, metric staleness và thay đổi labels có thể khiến dashboard “xanh” trong lúc người dùng bị lỗi. Chẩn đoán đáng tin cần kiểm tra **chất lượng nguồn đo**, dùng bằng chứng nghiệp vụ độc lập, trình bày bất định minh bạch và không suy “không lỗi” từ “không dữ liệu”. Khi Incident Command giảm thiểu sự cố, hãy phục hồi và xác minh đồng thời **trạng thái nghiệp vụ** lẫn **khả năng quan sát**, rồi cải tiến runbook, cảnh báo no-data và postmortem không đổ lỗi.

