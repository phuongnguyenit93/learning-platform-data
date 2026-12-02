# Xử lý dữ liệu đến chậm, thiếu nhãn hoặc số mẫu quá nhỏ

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, quan sát và phân tích giúp nhóm quyết định một bản phát hành có an toàn để tiếp tục mở rộng hay cần tạm dừng, điều tra hoặc rollback. Quyết định này chỉ đáng tin khi dữ liệu telemetry đủ mới, có nhãn cần thiết để phân tách đúng phiên bản/region và có đủ mẫu để diễn giải tỷ lệ lỗi, latency hoặc chỉ số nghiệp vụ.

Ba vấn đề thường làm sai lệch kết luận là **dữ liệu đến chậm**, **thiếu nhãn (label/attribute)** và **số mẫu quá nhỏ**. Dữ liệu đến chậm có thể khiến dashboard tạm thời đánh giá thấp lỗi; thiếu nhãn có thể trộn stable với canary hoặc region này với region khác; số mẫu quá nhỏ khiến một vài request lỗi làm tỷ lệ biến động mạnh hoặc khiến p95/p99 không có ý nghĩa. Các vấn đề có thể xuất hiện cùng lúc: một region ít traffic vừa thiếu mẫu, vừa có log đến muộn, khiến nhóm tưởng canary khỏe hơn thực tế.

Bài học này trình bày cách nhận diện và xử lý ba loại vấn đề, bảo toàn ngữ nghĩa của dữ liệu, đánh giá độ đầy đủ trước khi ra quyết định và áp dụng vào rollout Recreate, Rolling Update, Blue-Green hoặc Canary.

## 1. Ba câu hỏi trước khi diễn giải dashboard

Trước khi kết luận phiên bản mới tốt hay xấu, hãy kiểm tra:

1. **Dữ liệu có đủ mới không?** Sự kiện xảy ra lúc nào, được thu thập lúc nào và đã đến hệ thống phân tích chưa?
2. **Dữ liệu có phân loại đúng không?** Có đủ `service`, `version`, `region`, `route` hoặc các chiều cần thiết để so sánh đúng nhóm không?
3. **Có đủ mẫu không?** Tử số, mẫu số và số quan sát có đủ để tỷ lệ hoặc percentile ổn định không?

Nếu một trong ba câu trả lời chưa đạt, kết quả nên được đánh dấu provisional/insufficient data và điều tra thêm. Không nên coi một biểu đồ trống hoặc một tỷ lệ bằng 0 là bằng chứng hệ thống không có lỗi.

## 2. Dữ liệu telemetry đến chậm

### 2.1. Phân biệt event time, ingestion time và processing time

Một sự kiện quan sát có thể có nhiều mốc thời gian:

- **Event time:** thời điểm sự kiện thực sự xảy ra ở ứng dụng hoặc nguồn phát.
- **Ingestion time:** thời điểm collector, broker hoặc hệ thống telemetry nhận được sự kiện.
- **Processing time:** thời điểm pipeline xử lý, tổng hợp hoặc ghi dữ liệu vào kho phân tích.
- **Query time:** thời điểm dashboard hoặc alert đọc dữ liệu.

Ví dụ, một request xảy ra lúc 10:00:03, ứng dụng ghi log tại chỗ nhưng collector bị mất kết nối; log đến backend lúc 10:02:30 và được đưa vào dashboard lúc 10:02:35. Nếu truy vấn chỉ nhìn dữ liệu đã ingest đến 10:01, lỗi của request đó chưa xuất hiện dù nó đã xảy ra.

| Trường thời gian | Ví dụ | Dùng để làm gì |
|---|---|---|
| `event_timestamp` | 10:00:03 | Xếp sự kiện vào cửa sổ thời gian đã xảy ra |
| `observed_timestamp` / `ingestion_timestamp` | 10:02:30 | Đo độ trễ thu thập và phát hiện pipeline chậm |
| `processed_timestamp` | 10:02:32 | Đo thời gian xử lý/đưa vào kho |
| `query_timestamp` | 10:02:35 | Xác định độ mới tại thời điểm dashboard được xem |

Tên field cụ thể phụ thuộc schema và nền tảng. Điều quan trọng là không ghi đè event time bằng thời điểm ingest nếu mục tiêu là phân tích theo thời điểm nghiệp vụ xảy ra.

### 2.2. Nguyên nhân dữ liệu đến muộn

- Agent hoặc collector bị mất kết nối rồi gửi bù dữ liệu đã buffer.
- Queue/broker có backlog, consumer bị chậm hoặc partition mất cân bằng.
- Retry và exponential backoff làm batch đến sau batch mới hơn.
- Ứng dụng gửi telemetry theo batch hoặc chỉ flush khi đóng tiến trình.
- Đồng hồ máy lệch, timezone không thống nhất hoặc timestamp bị tạo sai.
- Remote write, network hoặc storage bị throttling.
- Trace/log được xử lý qua nhiều pipeline có độ trễ khác nhau.
- Một region có đường truyền đến telemetry backend chậm hơn region khác.

Không phải mọi dữ liệu đến muộn đều là lỗi của ứng dụng được quan sát. Cần tách độ trễ telemetry khỏi latency của request và khỏi độ trễ nghiệp vụ.

## 3. Event-time window, watermark và allowed lateness

Với dữ liệu stream, hệ thống thường gom sự kiện vào các cửa sổ thời gian. Nếu dùng processing time, sự kiện được tính vào cửa sổ khi pipeline nhận nó; nếu dùng event time, sự kiện được tính theo lúc nó thực sự xảy ra.

**Watermark** là ước lượng của pipeline về mốc event time mà phần lớn sự kiện trước đó đã đến. Watermark không chứng minh rằng sẽ không còn sự kiện muộn; nó là cơ chế cân bằng giữa độ trễ kết quả và khả năng chờ dữ liệu.

**Allowed lateness** là khoảng thời gian bổ sung mà hệ thống chấp nhận sự kiện đến sau watermark để cập nhật kết quả cửa sổ. Hành vi sau khi hết allowed lateness phụ thuộc công cụ: có thể bỏ sự kiện, đưa vào side output/dead-letter, hoặc xử lý bằng một luồng cập nhật riêng.

Ví dụ, nhóm phân tích error rate theo cửa sổ event-time 5 phút và cho phép dữ liệu đến muộn thêm 2 phút:

1. Cửa sổ 10:00–10:05 được tạo từ event timestamp.
2. Watermark vượt 10:05 nhưng hệ thống vẫn giữ cửa sổ trong khoảng allowed lateness.
3. Log lỗi có event time 10:04:50 đến lúc 10:06:10; kết quả cửa sổ được cập nhật.
4. Sau khi hết thời gian chấp nhận muộn, sự kiện đến lúc 10:09 có thể không còn cập nhật kết quả chính; cần ghi nhận hoặc xử lý theo chính sách late-data.

Không nên chọn allowed lateness quá ngắn khiến nhiều sự kiện hợp lệ bị bỏ, cũng không nên kéo dài vô hạn làm kết quả không bao giờ ổn định. Hãy đo phân bố ingestion delay theo source/region và chọn cửa sổ dựa trên SLO phân tích.

```mermaid
flowchart LR
    A[Ứng dụng phát event lúc 10:04:50] --> B[Collector / Queue]
    B -->|Đến đúng hạn| C[Event-time window 10:00–10:05]
    B -->|Đến muộn lúc 10:06:10| D{Còn allowed lateness?}
    D -->|Có| E[Cập nhật kết quả cửa sổ]
    D -->|Không| F[Late-data side output / audit]
    C --> G[Dashboard provisional/final]
    E --> G
```

### 3.1. Dữ liệu đến muộn và out-of-order

Out-of-order xảy ra khi sự kiện sau đến trước sự kiện trước. Ví dụ, event version 12 đến backend trước version 11 do retry hoặc queue partition khác nhau. Nếu pipeline chỉ cộng dồn mà không kiểm tra event ID/version, kết quả có thể bị ghi lùi hoặc tính trùng.

Các biện pháp:

- Giữ event timestamp và ingestion timestamp riêng.
- Dùng event ID duy nhất để deduplicate.
- Dùng sequence/version hoặc commit offset khi thứ tự nghiệp vụ quan trọng.
- Cho phép cập nhật cửa sổ trong allowed lateness.
- Đánh dấu kết quả provisional cho đến khi watermark đạt điều kiện.
- Lưu late event để backfill/recompute khi có giá trị phân tích.

### 3.2. Deduplication và backfill

Khi collector retry, cùng một event có thể được gửi nhiều lần. Deduplicate theo event ID hoặc khóa tự nhiên phù hợp; không dùng timestamp đơn lẻ làm ID vì nhiều event có thể xảy ra cùng thời điểm.

Backfill cần idempotent. Chạy lại một khoảng thời gian không được cộng trùng số request hoặc số lỗi. Có thể ghi kết quả theo khóa `(window_start, dimensions, aggregation_version)` rồi thay thế/merge theo quy tắc xác định; cần lưu phiên bản pipeline để biết kết quả được tính bằng logic nào.

Với metric dạng counter, không cộng lại toàn bộ snapshot counter như thể đó là delta. Với histogram hoặc aggregate, phải hiểu dữ liệu là cumulative hay delta và semantics của backend trước khi replay.

## 4. Đo và hiển thị độ trễ dữ liệu

Một dashboard phân tích rollout nên có chỉ số freshness/completeness riêng, thay vì chỉ hiển thị error rate và latency.

Các chỉ số hữu ích:

| Chỉ số | Cách hiểu |
|---|---|
| Ingestion lag | `ingestion_timestamp - event_timestamp`; cho biết dữ liệu đến muộn bao lâu |
| Processing lag | `processed_timestamp - ingestion_timestamp`; cho biết pipeline xử lý chậm bao lâu |
| Data freshness | Thời điểm event mới nhất đã ingest so với thời gian hiện tại |
| Event completeness | Tỷ lệ nguồn/partition/batch dự kiến đã gửi dữ liệu |
| Late-event ratio | Tỷ lệ event đến sau watermark hoặc sau cửa sổ mục tiêu |
| Dropped event count | Số event bị loại do quá hạn, lỗi schema hoặc queue overflow |
| Queue lag / oldest message age | Mức tồn đọng ở broker/collector |
| Clock skew | Chênh lệch đồng hồ giữa nguồn và collector |

Ví dụ:

\[
IngestionLag = T_{ingestion} - T_{event}
\]

Theo dõi p50/p95/p99 của ingestion lag theo region, source và telemetry type. Một p95 toàn cầu tốt có thể che giấu một region đang gửi log muộn 10 phút.

### 4.1. Freshness gate trước khi ra quyết định

Trước khi promote Canary hoặc kết luận một bản phát hành khỏe, đặt điều kiện tối thiểu như:

- Dữ liệu đến mới nhất không cũ hơn một ngưỡng đã định.
- Tỷ lệ nguồn telemetry đang gửi dữ liệu đạt mức yêu cầu.
- Queue lag và late-event ratio nằm trong giới hạn.
- Không có partition hoặc region quan trọng bị mất dữ liệu.
- Cửa sổ phân tích đã qua watermark/allowed lateness cần thiết.

Nếu freshness gate không đạt, kết quả là **chưa đủ dữ liệu để quyết định**. Có thể giữ nguyên rollout hoặc tạm dừng mở rộng trong khi pipeline khôi phục. Không nên tự động promote vì dashboard chưa thấy lỗi, cũng không nên tự động rollback chỉ vì telemetry backend bị trễ nếu chưa có bằng chứng ứng dụng lỗi; hãy dùng health signal độc lập và quy tắc incident tương ứng.

## 5. Nhãn (labels/attributes) bị thiếu

### 5.1. Nhãn dùng để phân tách dữ liệu

Trong metric, label là chiều phân loại time series, ví dụ `service`, `version`, `region`, `environment`, `route` hoặc `status_code`. Trong log/trace, thông tin tương đương thường là field hoặc attribute.

Khi thiếu `version`, dashboard có thể trộn request stable và canary. Khi thiếu `region`, lỗi ở một vùng có thể bị trung bình hóa vào số liệu toàn cầu. Khi thiếu `route`, một endpoint lỗi nặng có thể bị che bởi các endpoint khỏe.

Không phải nhãn nào cũng cần có ở mọi telemetry type. Cần phân biệt:

- **Required:** bắt buộc để so sánh hoặc truy vết, ví dụ service và environment.
- **Optional:** có thể vắng mặt tùy loại event, ví dụ một attribute chỉ tồn tại với request HTTP.
- **Not applicable:** chiều đó không áp dụng cho sự kiện này.
- **Unknown/missing:** đáng lẽ có nhưng instrumentation hoặc pipeline không cung cấp được.

Không gộp `not applicable` và `unknown` thành cùng một ý nghĩa nếu việc phân tích cần phân biệt hai trường hợp.

### 5.2. Nguyên nhân thiếu label

- Phiên bản mới đổi tên hoặc quên gắn attribute.
- Middleware chỉ thêm `version` cho một số route.
- Collector/processor xóa label do allowlist hoặc relabeling.
- Resource attribute không được truyền từ process đến exporter.
- Schema log giữa các phiên bản không đồng nhất.
- Một số region/cluster dùng agent hoặc config cũ.
- Sampling hoặc tail-based trace sampling loại bỏ span chứa thông tin cần thiết.
- Cardinality policy loại bỏ chiều có giá trị không được phép.

### 5.3. Xử lý nhãn thiếu có chủ đích

Không nên tự động gán mọi giá trị thiếu thành `unknown` mà không kiểm tra nguyên nhân. Cách xử lý phụ thuộc mục đích:

1. Nếu label bắt buộc và thiếu do lỗi instrumentation, đánh dấu telemetry không đầy đủ, sửa nguồn phát hoặc collector và không dùng nhóm đó để so sánh release.
2. Nếu label thực sự không áp dụng, dùng giá trị chuẩn như `not_applicable` hoặc để vắng mặt theo schema đã thống nhất.
3. Nếu không thể xác định giá trị, dùng bucket `unknown` có giới hạn và theo dõi tỷ lệ missing.
4. Không suy đoán version hoặc region từ tên Pod nếu mapping có thể thay đổi hoặc không duy nhất.
5. Không loại bỏ tất cả record thiếu label khỏi dashboard mà không báo cáo số lượng bị loại; điều này có thể tạo selection bias.

### 5.4. Label contract và schema version

Định nghĩa một contract chung cho telemetry:

| Attribute/label | Quy định | Ví dụ giá trị hợp lệ |
|---|---|---|
| `service.name` | Required | `checkout-api` |
| `deployment.environment` | Required | `production`, `staging` |
| `service.version` | Required cho phân tích rollout | `v1.8.2`, `v1.9.0` |
| `cloud.region` | Required nếu service chạy đa vùng | `region-a`, `region-b` |
| `http.route` | Required cho HTTP request metric đã chuẩn hóa | `/orders/{id}` |
| `http.response.status_code` | Required cho request outcome | `200`, `404`, `500` |

Tên attribute cụ thể nên theo semantic convention mà hệ thống đã chọn và được áp dụng nhất quán giữa các service. Khi đổi schema, hỗ trợ song song tên cũ/mới trong thời gian chuyển tiếp hoặc có migration rõ ràng; không để dashboard âm thầm bỏ một chiều phân loại.

## 6. Kiểm soát cardinality khi bổ sung label

Thiếu nhãn không có nghĩa là nên thêm mọi thông tin vào metric. Label có cardinality cao như `user_id`, `request_id`, `session_id`, email hoặc URL đầy đủ có thể tạo số lượng time series rất lớn, tăng chi phí lưu trữ và làm query chậm.

Nguyên tắc:

- Chỉ dùng metric labels cho chiều có tập giá trị hữu hạn và có ích khi aggregate.
- Chuẩn hóa route thành template như `/orders/{id}`, không dùng path chứa ID thực.
- Không đưa token, PII, request ID hoặc session ID vào label.
- Đưa giá trị định danh chi tiết vào log/trace có kiểm soát, không biến thành metric dimension.
- Đặt cardinality budget cho từng metric và cảnh báo khi số series tăng bất thường.
- Dùng sampling hoặc exemplars để liên kết metric với trace nếu hệ thống hỗ trợ.

Nếu cần phân tích lỗi theo một user cụ thể, hãy dùng trace/log với quyền truy cập phù hợp. Metric nên trả lời câu hỏi tổng hợp như “tỷ lệ lỗi theo version/region/route là bao nhiêu?”.

## 7. Phân tích khi thiếu nhãn

Trước khi so sánh stable và canary, hãy đo mức độ thiếu nhãn theo version/region/source:

\[
MissingRate(label)=\frac{Records\ without\ label}{All\ eligible\ records}\times100\%
\]

Ví dụ, trong 100.000 request metric, 8.000 record thiếu `service.version`. Missing rate là 8%. Nếu phần lớn 8.000 record này đến từ canary, tỷ lệ lỗi canary có thể bị đánh giá thấp hoặc bị trộn vào nhóm không xác định.

Nên hiển thị:

- Tổng số record đủ điều kiện.
- Số record có label và không có label.
- Missing rate theo service, version, region, route và collector.
- Tỷ lệ record bị loại khỏi phép so sánh.
- Thời điểm bắt đầu thiếu nhãn và phiên bản instrumentation liên quan.

Không chỉ thêm filter `version != unknown` rồi xem kết quả còn lại. Nếu missing rate khác nhau giữa control và treatment, việc loại record có thể làm hai nhóm không còn so sánh công bằng.

## 8. Khi số mẫu quá nhỏ

### 8.1. Tỷ lệ dễ dao động khi mẫu số nhỏ

Một lỗi trong 10 request tạo error rate 10%; một lỗi trong 1.000 request chỉ tạo 0,1%. Tỷ lệ phần trăm mà không hiển thị số đếm có thể gây hiểu nhầm.

Luôn trình bày cả tử số và mẫu số:

\[
ErrorRate=\frac{FailedRequests}{TotalRequests}\times100\%
\]

Ví dụ, canary có 2 lỗi trên 20 request (10%), stable có 80 lỗi trên 10.000 request (0,8%). Canary có tỷ lệ quan sát cao hơn nhưng chỉ có 20 mẫu; cần xem khoảng tin cậy và tiếp tục thu thập dữ liệu nếu guardrail cứng chưa bị vi phạm.

### 8.2. Khoảng tin cậy cho tỷ lệ

Với tỷ lệ nhị phân như success/error, không nên chỉ báo cáo một con số point estimate. Khoảng tin cậy Wilson thường phù hợp hơn xấp xỉ chuẩn đơn giản khi mẫu nhỏ hoặc tỷ lệ gần 0/1.

Với `x` sự kiện thành công trong `n` quan sát, tỷ lệ ước lượng là `p = x/n`. Khoảng tin cậy cần được tính bằng phương pháp đã chọn và hiển thị cùng cỡ mẫu. Khi `n` nhỏ, khoảng này thường rộng; điều đó thể hiện dữ liệu chưa đủ chính xác.

Với khoảng tin cậy Wilson hai phía, có thể tính tâm và nửa độ rộng như sau:

\[
center=\frac{p+z^2/(2n)}{1+z^2/n}
\]

\[
halfwidth=\frac{z\sqrt{p(1-p)/n+z^2/(4n^2)}}{1+z^2/n}
\]

Khoảng tin cậy là `center ± halfwidth`, với `z` là phân vị chuẩn theo mức tin cậy (xấp xỉ 1,96 cho 95%). Khi số đếm rất nhỏ hoặc giả định xấp xỉ không phù hợp, dùng exact binomial interval hoặc phương pháp thống kê phù hợp với thiết kế. Không chọn phương pháp sau khi xem kết quả chỉ để tạo khoảng hẹp hơn.

Nếu quan sát 0 lỗi trong `n` request, không thể kết luận xác suất lỗi bằng 0. Quy tắc gần đúng “rule of three” cho giới hạn trên 95% là:

\[
p_{upper}\approx\frac{3}{n}
\]

Không có lỗi trong 100 request vẫn tương ứng với giới hạn trên xấp xỉ 3%; không có lỗi trong 1.000 request cho giới hạn trên xấp xỉ 0,3%. Vì vậy, một canary ít traffic không thể chứng minh tỷ lệ lỗi cực thấp chỉ bằng việc chưa quan sát thấy lỗi.

### 8.3. Percentile cần đủ số quan sát

Percentile ở đuôi phân phối cần nhiều mẫu hơn tỷ lệ trung bình. Với p99, khoảng 1% quan sát nằm ở phần đuôi. Nếu chỉ có 100 request, p99 gần như phụ thuộc vào một quan sát; nếu có 1.000 request, phần đuôi chỉ có khoảng 10 quan sát. Kết quả p99 trong mẫu nhỏ rất không ổn định.

Ước lượng số quan sát ở phần đuôi:

\[
TailSamples\approx n\times(1-q)
\]

Trong đó `q` là percentile dưới dạng tỷ lệ, ví dụ p99 thì `q = 0,99`. Muốn có khoảng 100 quan sát ở đuôi p99, cần xấp xỉ 10.000 request trong nhóm và cửa sổ đang phân tích. Đây là quy tắc trực quan, không thay thế tính khoảng tin cậy hoặc kiểm tra histogram.

Khi tổng hợp latency từ nhiều Pod, hãy cộng/merge histogram bucket rồi tính percentile trên phân phối đã gộp. Không lấy trung bình các giá trị p99 riêng của từng Pod vì percentile không phải đại lượng có thể cộng hoặc trung bình trực tiếp. Với metric summary chỉ xuất quantile đã tính tại từng instance, cần biết giới hạn merge của loại metric đó trước khi dùng để so sánh toàn nhóm.

Không nên promote Canary chỉ vì p99 hiển thị thấp hơn stable khi canary mới nhận vài chục request. Hãy hiển thị sample count, histogram bucket và khoảng thời gian quan sát.

## 9. Chọn cách xử lý khi mẫu nhỏ

Tùy mục tiêu, có thể:

- **Chờ thêm:** giữ tỷ lệ hiện tại để tích lũy thêm mẫu mà không tăng blast radius.
- **Tăng có kiểm soát:** tăng canary share nếu guardrail vận hành ổn và cần đạt sample size, nhưng phải tính rủi ro tăng exposure.
- **Gộp cửa sổ thời gian:** chỉ gộp nếu hành vi và traffic đủ đồng nhất; không trộn giờ cao điểm với thấp điểm khi khác biệt có ý nghĩa.
- **Gộp region:** chỉ khi cấu hình, population, dependency và traffic có thể so sánh; vẫn giữ phân tích riêng theo region.
- **Dùng metric sớm hơn:** xem error count, crash, saturation hoặc health signal để phát hiện vấn đề trước khi đủ mẫu nghiệp vụ.
- **Báo insufficient sample:** không kết luận thắng/thua nếu chưa đạt ngưỡng tối thiểu đã định.

Không tự động mở rộng canary chỉ để đạt đủ mẫu nếu đang có dấu hiệu lỗi hoặc guardrail gần chạm ngưỡng. An toàn vận hành có quyền ưu tiên cao hơn tốc độ hoàn thành phép đo.

## 10. Tránh gộp dữ liệu gây sai lệch

Gộp dữ liệu làm tăng sample count nhưng có thể tạo ra kết luận sai nếu nhóm khác nhau về đặc tính.

Ví dụ, canary chủ yếu chạy ở region có latency nền thấp, stable chủ yếu ở region có latency nền cao. Khi gộp toàn cầu, canary có thể trông nhanh hơn dù trong từng region nó chậm hơn. Đây là một dạng Simpson's paradox.

Khi so sánh:

- Ghép stable và canary trong cùng region và cùng khoảng thời gian.
- Giữ các chiều quan trọng như route, client type, region và workload class.
- Chuẩn hóa theo traffic mix nếu có thay đổi thành phần population.
- Hiển thị cả kết quả tổng hợp và kết quả phân tầng.
- Không gộp các phiên bản instrumentation khác schema khi chưa chuẩn hóa.
- Không trộn event-time window chưa hoàn chỉnh với cửa sổ đã final.

Nếu phải gộp để đủ mẫu, ghi rõ giả định và kiểm tra xem hiệu ứng có đồng nhất giữa các nhóm không.

## 11. Kết hợp freshness, label completeness và sample size thành quality gate

Một kết quả phân tích chỉ nên dùng cho quyết định rollout khi đạt các điều kiện dữ liệu tối thiểu. Có thể xây dựng gate gồm ba lớp:

| Lớp kiểm tra | Ví dụ điều kiện | Nếu không đạt |
|---|---|---|
| Freshness | p95 ingestion lag dưới ngưỡng; watermark đã qua cửa sổ cần phân tích | Đánh dấu provisional, chờ pipeline hoặc xử lý late data |
| Label completeness | Tỷ lệ thiếu `version`/`region` dưới ngưỡng và không lệch giữa stable/canary | Sửa instrumentation/schema; không so sánh nhóm bị thiếu nhãn |
| Sample adequacy | Đủ request/user hoặc đủ số quan sát ở tail percentile | Tiếp tục thu thập; báo insufficient sample |

Ngưỡng cụ thể phụ thuộc SLO và rủi ro. Ví dụ minh họa cho một đợt Canary:

- Dữ liệu event mới nhất không cũ quá 2 phút.
- Ít nhất 99% request có `service.version` và `cloud.region`.
- Mỗi nhóm có tối thiểu 1.000 request trước khi diễn giải error rate; muốn so sánh p99 ổn định hơn cần số mẫu lớn hơn đáng kể.
- Không có partition/region mất telemetry.

Các ngưỡng này chỉ là điểm bắt đầu. Với thanh toán hoặc bảo mật, yêu cầu dữ liệu có thể chặt hơn; với một API ít traffic, cần cửa sổ dài hơn hoặc metric khác.

```mermaid
flowchart TD
    A[Telemetry đến dashboard] --> B{Freshness đạt?}
    B -->|Không| C[Provisional / chờ late data]
    B -->|Có| D{Label completeness đạt?}
    D -->|Không| E[Sửa schema / loại nhóm không đủ tin cậy]
    D -->|Có| F{Sample size đạt?}
    F -->|Không| G[Insufficient sample / tiếp tục quan sát]
    F -->|Có| H[Phân tích stable vs canary]
    H --> I{Guardrail và metric đạt?}
    I -->|Có| J[Promote theo checkpoint]
    I -->|Không| K[Hold / Pause / Abort theo mức độ]
```

## 12. Ảnh hưởng đến alert và quyết định rollout

Alert phải tính đến độ trễ và cỡ mẫu. Một alert error rate có thể kích hoạt giả nếu chỉ có vài request; ngược lại, dữ liệu đến muộn có thể làm alert không kích hoạt dù lỗi đang xảy ra.

Nên tách:

- **Operational alert:** phát hiện lỗi trực tiếp như Pod crash, health check fail, queue lag, request timeout hoặc dependency saturation. Những tín hiệu này thường không cần chờ phân tích thống kê dài.
- **Analytical alert:** dựa trên tỷ lệ, percentile hoặc xu hướng trong cửa sổ; cần freshness, sample size và label completeness.
- **Data pipeline alert:** phát hiện telemetry stale, dropped event, missing label hoặc collector mất kết nối.

Với tỷ lệ lỗi, dùng cả error count và denominator; cân nhắc minimum request threshold trước khi đánh giá tỷ lệ. Với traffic thấp, có thể dùng cửa sổ dài hơn hoặc alert theo số lỗi tuyệt đối cho các lỗi nghiêm trọng. Không để minimum sample threshold trì hoãn cảnh báo hard failure như crash loop hoặc lỗi thanh toán đã được xác nhận.

Quyết định rollout có thể theo trạng thái:

- **Continue/Promote:** quality gate đạt, guardrail ổn định và metric đủ mẫu.
- **Hold:** dữ liệu còn đến muộn hoặc chưa đủ mẫu; giữ nguyên exposure trong lúc chờ.
- **Pause:** label thiếu hoặc pipeline bất thường khiến không thể so sánh đáng tin; dừng tăng traffic để sửa dữ liệu.
- **Abort/Rollback:** có bằng chứng lỗi nghiêm trọng hoặc hard guardrail bị vi phạm; không cần chờ đủ sample size để bảo vệ người dùng.

## 13. Ví dụ thực hành: phân tích Canary khi telemetry không hoàn chỉnh

Giả sử checkout API triển khai `v2` ở mức 5% traffic tại Region A. Sau 10 phút, dashboard hiển thị:

| Chỉ số | Stable | Canary |
|---|---:|---:|
| Request quan sát được | 20.000 | 120 |
| Request lỗi | 100 | 3 |
| Error rate | 0,5% | 2,5% |
| Record thiếu `service.version` | 0,2% | 12% |
| p95 ingestion lag | 20 giây | 4 phút |
| p99 latency | 420 ms | 390 ms |

Không thể kết luận canary nhanh hơn stable chỉ vì p99 đang hiển thị 390 ms: canary mới có 120 request, phần đuôi p99 gần như không có đủ mẫu; dữ liệu canary cũng đến chậm hơn và 12% record thiếu version.

Quy trình xử lý:

1. **Kiểm tra freshness:** phát hiện p95 ingestion lag canary là 4 phút; cửa sổ 10 phút chưa hoàn chỉnh. Đánh dấu kết quả provisional và kiểm tra queue/collector của Region A.
2. **Kiểm tra nhãn:** missing `service.version` ở canary là 12%, cao hơn stable. Điều tra instrumentation của `v2` hoặc collector; không gán toàn bộ record thiếu nhãn vào stable.
3. **Kiểm tra sample:** 120 request chưa đủ để diễn giải p99. Giữ canary ở 5% để thu thập thêm nếu operational guardrail vẫn ổn.
4. **Kiểm tra lỗi:** 3 lỗi trên 120 request là tín hiệu cần điều tra; xem error type, trace và ảnh hưởng nghiệp vụ. Nếu lỗi thuộc hard guardrail như thanh toán sai hoặc dữ liệu hỏng, abort ngay mà không chờ thêm mẫu.
5. **Tính lại sau khi dữ liệu hoàn chỉnh:** sau khi collector bắt kịp và nhãn được sửa, chạy lại cửa sổ theo event time, deduplicate và so sánh stable/canary cùng region, cùng route.
6. **Ra quyết định:** chỉ promote khi freshness, label completeness, sample size và guardrail đều đạt.

## 14. Checklist xử lý dữ liệu quan sát không hoàn chỉnh

### Dữ liệu đến chậm

- [ ] Phân biệt event time, ingestion time và processing time.
- [ ] Đo ingestion lag, processing lag, queue lag và late-event ratio theo source/region.
- [ ] Có watermark, allowed lateness và chính sách sự kiện quá hạn.
- [ ] Deduplicate event và backfill theo cách idempotent.
- [ ] Dashboard phân biệt dữ liệu provisional với dữ liệu đã hoàn chỉnh.

### Nhãn thiếu

- [ ] Có label/attribute contract cho service, version, environment, region và route.
- [ ] Đo missing rate theo version/region/source.
- [ ] Phân biệt unknown, missing và not applicable.
- [ ] Không loại record thiếu nhãn mà không hiển thị số lượng và tác động.
- [ ] Không dùng ID/PII/high-cardinality value làm metric label.

### Số mẫu nhỏ

- [ ] Hiển thị numerator, denominator và sample count cùng tỷ lệ.
- [ ] Dùng confidence interval phù hợp cho tỷ lệ và nêu rõ phương pháp.
- [ ] Không kết luận zero error đồng nghĩa risk bằng 0.
- [ ] Không diễn giải p95/p99 khi số mẫu phần đuôi quá nhỏ.
- [ ] Chỉ gộp cửa sổ/region khi population và điều kiện có thể so sánh.
- [ ] Có minimum sample rule nhưng không trì hoãn hard safety alert.

### Quyết định phát hành

- [ ] Freshness, label completeness và sample adequacy đều có quality gate.
- [ ] Operational alert tách khỏi analytical alert và pipeline alert.
- [ ] Có trạng thái Hold/Pause khi dữ liệu chưa đủ tin cậy.
- [ ] Có thể Abort/Rollback ngay khi hard guardrail bị vi phạm.
- [ ] Stable và canary được so sánh cùng region, route và cửa sổ event-time.

Dữ liệu quan sát chỉ hỗ trợ quyết định phát hành khi nhóm hiểu được nó xảy ra lúc nào, thuộc phiên bản/vùng nào và có đủ số lượng để diễn giải. Hãy đo freshness, kiểm soát label contract và hiển thị cỡ mẫu cùng khoảng tin cậy; khi một quality gate không đạt, giữ kết quả ở trạng thái chưa đủ tin cậy thay vì biến dữ liệu thiếu thành kết luận chắc chắn.
