# Tổng hợp kết quả khác đơn vị mà vẫn giữ đúng ý nghĩa của từng loại

Một đợt xác nhận phát hành có thể chạy nhiều bộ kiểm thử chuyên biệt: functional regression trả về pass/fail, performance đo latency và throughput, security phát hiện vulnerability, accessibility đếm vi phạm theo rule, compatibility kiểm tra ma trận browser/device, còn reliability đo thời gian phục hồi và tỷ lệ lỗi. Các kết quả này cùng góp phần đánh giá chất lượng sản phẩm nhưng không cùng đơn vị và không cùng ý nghĩa.

Nếu cộng tất cả thành một con số “tổng lỗi”, lấy trung bình các tỷ lệ hoặc quy đổi mọi kết quả thành một điểm chung, báo cáo có thể che giấu vấn đề nghiêm trọng. Một vulnerability critical không thể được bù bằng hàng trăm test functional pass; p95 latency của hai worker không thể được lấy trung bình đơn giản; tỷ lệ lỗi của suite nhỏ không thể có trọng số ngang suite có hàng triệu request. Cần tổng hợp theo kiểu metric và quy tắc riêng, sau đó mới tạo một kết luận phát hành dựa trên các quality gate đã công bố.

## 1. Vì sao kết quả bộ kiểm thử chuyên biệt không thể gộp thẳng?

Mỗi loại suite quan sát một khía cạnh khác nhau của sản phẩm và sinh ra loại bằng chứng riêng:

| Bộ kiểm thử | Kết quả điển hình | Đơn vị/ngữ nghĩa | Câu hỏi cần trả lời |
|---|---|---|---|
| Functional regression | Passed, failed, skipped | Số test invocation và trạng thái | Hành vi nghiệp vụ có đúng không? |
| Performance/load | p50/p95/p99 latency, throughput, error rate | ms, req/s, tỷ lệ trên số request | Hệ thống đáp ứng tải và SLO không? |
| Security | Finding, severity, affected asset | Finding theo fingerprint, mức độ rủi ro | Có lỗ hổng nào vượt policy không? |
| Accessibility | Vi phạm theo rule/impact/page | Số occurrence hoặc unique issue | Người dùng có thể tiếp cận chức năng không? |
| Compatibility | Pass/fail theo browser/OS/device/version | Ma trận cấu hình | Tổ hợp môi trường được hỗ trợ có hoạt động không? |
| Reliability/chaos | Recovery time, failed operation, availability | giây, số lỗi, tỷ lệ và khoảng đo | Hệ thống phục hồi và duy trì dịch vụ thế nào? |
| Coverage/mutation | Covered item, mutation killed/survived | Tỷ lệ trên tập phần tử hoặc mutation | Mức kiểm tra mã có đủ sức phát hiện lỗi không? |
| API/contract | Consumer/provider contract result | Contract hoặc interaction | Các bên tích hợp có tương thích không? |

Các con số trong bảng không thể thay thế cho nhau. “12 lỗi accessibility”, “12 vulnerability” và “12 functional failures” có cùng giá trị số nhưng ý nghĩa và mức độ ảnh hưởng hoàn toàn khác nhau.

Mục tiêu của aggregation là kết hợp bằng chứng để ra quyết định, không phải xóa bỏ khác biệt giữa các loại bằng chứng.

## 2. Nguyên tắc: chuẩn hóa cách biểu diễn, giữ nguyên ngữ nghĩa

Một hệ thống tổng hợp tốt nên dùng một envelope chung cho metadata và trạng thái, đồng thời giữ payload metric chuyên biệt.

**Có thể chuẩn hóa:**

- Định danh run, suite, test, environment, build và evidence.
- Timestamp, duration, schema version và nguồn phát kết quả.
- Tên metric, loại dữ liệu, đơn vị, scope và quy tắc aggregation.
- Trạng thái kiểm tra quality gate và lý do pass/fail/incomplete.
- Cách biểu diễn lỗi, cảnh báo và provenance.

**Phải giữ theo từng loại:**

- Đơn vị đo và chiều tốt/xấu của metric.
- Mẫu số, sample count, population và khoảng thời gian đo.
- Phân phối dữ liệu hoặc histogram khi metric là percentile.
- Severity, fingerprint, asset và trạng thái xử lý đối với finding.
- Browser/OS/device/version đối với compatibility.
- Tập phần tử được đo đối với coverage.
- Baseline và điều kiện tải đối với performance.

Không biến mọi kết quả thành một số điểm không có đơn vị. Nếu dashboard cần một trạng thái tổng thể, hãy tạo trạng thái gate riêng và giữ nguyên số liệu gốc ở các phần chuyên biệt.

## 3. Phân loại metric trước khi chọn phép gộp

Trước khi viết aggregator, xác định metric thuộc loại nào. Phép gộp phải tuân theo kiểu dữ liệu và ý nghĩa thống kê.

| Loại metric | Ví dụ | Phép tổng hợp phù hợp | Lưu ý |
|---|---|---|---|
| Count | Số assertion fail, số finding | Cộng sau khi deduplicate theo identity | Cần phân biệt occurrence với unique issue. |
| Rate/proportion | Error rate, pass rate | Cộng numerator và denominator rồi chia | Không lấy trung bình phần trăm con nếu mẫu số khác nhau. |
| Duration/scalar | Thời gian recovery, thời gian setup | Giữ sample hoặc tổng hợp theo mục tiêu (mean/median/max) | Phải cùng định nghĩa và cùng đơn vị. |
| Distribution | Latency, response size | Gộp raw sample, histogram hoặc sketch tương thích | Không lấy trung bình percentile. |
| Throughput | Requests/second | Tổng operation chia cho cùng loại time window | Không cộng req/s từ các khoảng thời gian không đồng bộ. |
| Gauge | Memory đang dùng, queue depth | Lưu theo thời điểm; dùng max/mean/time-weighted mean tùy mục tiêu | Giá trị tức thời không phải counter. |
| Set | Danh sách vulnerability, unique accessibility issue | Hợp nhất theo fingerprint/identity | Cần quy tắc deduplication. |
| Matrix | Browser × OS × version | Giữ kết quả theo từng cell | Không che cell fail bằng trung bình toàn ma trận. |
| Coverage | Covered lines/branches/contracts | Hợp nhất tập covered và applicable item | Tránh đếm trùng phần tử giữa shard. |
| Ordinal/category | Severity, risk level, status | Giữ category và áp dụng policy/ranking được định nghĩa | Không tính trung bình category như số liên tục. |

Một field tên `value` không đủ để mô tả metric. Aggregator cần biết đó là count, ratio, percentile, gauge hay category trước khi áp dụng bất kỳ phép tính nào.

## 4. Thiết kế metric envelope có kiểu dữ liệu

Một envelope chung có thể mang thông tin định danh và metadata; phần `measurement` giữ kiểu metric cụ thể.

Ví dụ metric hiệu năng:

```json
{
  "schema_version": 1,
  "run_id": "run-1842",
  "suite_id": "performance-checkout",
  "suite_type": "performance",
  "subject": {
    "service": "checkout-api",
    "build": "8f1a2d7",
    "environment": "staging-a"
  },
  "measurement": {
    "metric": "http.server.request.duration",
    "kind": "distribution",
    "unit": "ms",
    "statistic": "histogram",
    "sample_count": 12000,
    "histogram": {
      "cumulative_buckets": [
        {"le": 50, "count": 1200},
        {"le": 100, "count": 6000},
        {"le": 200, "count": 9900},
        {"le": 500, "count": 11700},
        {"le": 1000, "count": 12000},
        {"le": "+Inf", "count": 12000}
      ]
    },
    "direction": "lower_is_better"
  },
  "conditions": {
    "window_seconds": 300,
    "concurrency": 100,
    "request_mix": "checkout-v3"
  },
  "evidence": ["artifacts/run-1842/perf/histogram.json"]
}
```

Ví dụ metric tỷ lệ lỗi:

```json
{
  "metric": "http.request.error_rate",
  "kind": "rate",
  "unit": "ratio",
  "numerator": 120,
  "denominator": 12000,
  "value": 0.01,
  "direction": "lower_is_better"
}
```

Ví dụ finding bảo mật:

```json
{
  "suite_type": "security",
  "finding": {
    "fingerprint": "sha256:<64-hex-character-digest>",
    "rule_id": "CWE-89-check-01",
    "severity": "HIGH",
    "asset": "checkout-api",
    "location": "src/payment/QueryBuilder.java",
    "status": "OPEN"
  }
}
```

Các ví dụ chỉ minh họa cấu trúc. Trong triển khai thật, fingerprint cần ổn định theo rule, asset và vị trí/đối tượng phát hiện; không đưa secret hoặc dữ liệu nhạy cảm vào payload.

### 4.1. Field bắt buộc của metric

Tối thiểu nên có:

- `metric`: tên có namespace và định nghĩa ổn định.
- `kind`: `count`, `rate`, `distribution`, `gauge`, `set`, `matrix`, `coverage` hoặc loại đã quy ước.
- `unit`: đơn vị rõ ràng, ví dụ `ms`, `bytes`, `req/s`, `ratio`, `count`.
- `scope`: test, endpoint, service, build, environment hoặc population được đo.
- `sample_count` hoặc numerator/denominator nếu áp dụng.
- `direction`: `lower_is_better`, `higher_is_better`, `target_range` hoặc `informational`.
- `conditions`: tải, cấu hình, thời gian, browser, OS và điều kiện liên quan.
- `evidence_ref`: nơi lưu raw data/report.

Không dùng `unit: "percent"` khi dữ liệu thực tế là ratio 0–1 mà không ghi rõ scale. Ví dụ `0.025 ratio` tương đương `2.5%`; nếu một worker phát `0.025` và worker khác phát `2.5`, aggregator phải phát hiện khác scale thay vì cộng chúng.

### 4.2. Định nghĩa metric là một contract

Tên metric không đủ. `request.duration` có thể là thời gian client end-to-end, thời gian server xử lý hoặc thời gian một span. Những metric này không thể gộp nếu không cùng định nghĩa.

Mỗi metric cần có contract ghi rõ:

- Điểm bắt đầu/kết thúc của phép đo.
- Đơn vị và độ chính xác.
- Population hoặc loại request được tính.
- Điều kiện tải và môi trường.
- Quy tắc lọc lỗi, warm-up và outlier.
- Phép gộp hợp lệ.
- Baseline và ngưỡng gate nếu có.

Khi thay đổi contract, version hóa metric hoặc ghi measurement definition version để tránh so sánh số liệu không tương đương.

## 5. Chuyển đổi đơn vị an toàn

Chỉ chuyển đổi đơn vị khi hai giá trị đo cùng một đại lượng vật lý và cùng semantics.

Ví dụ chuyển đổi hợp lệ:

- `1 s = 1000 ms` cho cùng loại latency.
- `1 MiB = 1,048,576 bytes` nếu metric dùng đơn vị nhị phân.
- Ratio `0.02` có thể hiển thị thành `2%` nếu scale được khai báo.
- `req/min` có thể đổi sang `req/s` bằng cách chia cho 60.

Không chuyển đổi hoặc cộng:

- Severity `HIGH` thành một số tùy ý rồi cộng với `CRITICAL`.
- Số vulnerability với số functional failure.
- p95 latency với mean latency.
- Browser pass count với request success rate.
- Line coverage với branch coverage nếu không giữ riêng loại coverage.

### 5.1. Kiểm tra dimension và scale

Trước khi gộp, xác nhận metric có cùng:

- Đại lượng và unit dimension.
- Scale (ratio 0–1 hay percent 0–100).
- Metric definition/version.
- Scope/population và điều kiện đo tương thích.
- Khoảng thời gian và loại sample phù hợp.

Nếu không tương thích, giữ thành nhóm riêng hoặc đánh dấu `NOT_COMPARABLE`. Không tự đoán conversion.

### 5.2. Độ chính xác và rounding

Lưu giá trị gốc với precision phù hợp; chỉ làm tròn khi hiển thị. Không làm tròn từng worker trước khi cộng vì sai số có thể tích lũy. Ví dụ tỷ lệ 0.0049 và 0.0051 nếu làm tròn một chữ số phần trăm sớm có thể cùng hiển thị `0.5%`, che giấu khác biệt quanh ngưỡng.

## 6. Tổng hợp count và finding

Count có vẻ dễ cộng nhưng cần phân biệt số occurrence và số đối tượng duy nhất.

Ví dụ accessibility scanner chạy trên ba worker:

| Worker | Occurrences | Unique fingerprints |
|---|---:|---:|
| A | 12 | 9 |
| B | 15 | 10 |
| C | 8 | 7 |

Tổng occurrence là 35. Nhưng nếu có issue cùng fingerprint xuất hiện ở nhiều worker/page snapshot, số unique issue có thể thấp hơn 26. Cần định nghĩa báo cáo đang đếm:

- Tổng lần xuất hiện trên page/component.
- Số issue duy nhất theo fingerprint.
- Số rule bị vi phạm.
- Số asset bị ảnh hưởng.

### 6.1. Deduplicate theo fingerprint có ngữ nghĩa

Fingerprint nên dựa trên identity của finding, ví dụ rule ID, asset, endpoint/component và vị trí đã chuẩn hóa. Nếu fingerprint chỉ dựa trên message text, thay đổi wording có thể tạo finding mới; nếu quá rộng, hai lỗi khác nhau có thể bị gộp.

Giữ occurrence riêng để biết issue xuất hiện ở bao nhiêu nơi. Finding duy nhất nên có danh sách location/occurrence, không xóa mất phạm vi ảnh hưởng.

### 6.2. Security findings

Security report nên giữ severity, confidence, exploitability/context, affected asset, trạng thái open/accepted/fixed và evidence. Có thể tổng hợp số finding theo severity sau khi deduplicate, nhưng không tính trung bình severity để tạo “độ an toàn”.

Một finding Critical vẫn là gate fail dù số finding Low giảm nhiều. Finding được accepted risk cần có người phê duyệt, lý do và expiry; không xóa khỏi lịch sử hoặc đổi severity để làm báo cáo xanh.

### 6.3. Accessibility findings

Accessibility issue nên phân nhóm theo impact/standard/rule, page hoặc component và trạng thái. Một rule có thể tạo nhiều occurrence; một component dùng lại trên 20 trang có thể tạo nhiều lần xuất hiện nhưng cùng root cause. Báo cáo nên thể hiện cả unique issue, occurrence và page coverage.

Không gộp số violation từ scanner khác nhau nếu rule set, standard version hoặc mức độ nghiêm trọng không tương đương.

## 7. Tổng hợp tỷ lệ: cộng tử số và mẫu số

Với rate/proportion, công thức tổng hợp thường là:

\[
R_{combined} = \frac{\sum_i numerator_i}{\sum_i denominator_i}
\]

Không lấy trung bình số học các tỷ lệ con nếu denominator khác nhau.

Ví dụ:

| Worker | Failed requests | Total requests | Error rate |
|---|---:|---:|---:|
| A | 10 | 100 | 10% |
| B | 10 | 10,000 | 0.1% |

Trung bình đơn giản của hai tỷ lệ là 5.05%, nhưng tỷ lệ chung đúng theo request là:

\[
\frac{10+10}{100+10,000} = 0.198\%
\]

Kết quả khác nhau rất lớn. Aggregator cần nhận numerator và denominator, không chỉ nhận phần trăm đã tính.

### 7.1. Pass rate của functional suite

Nếu các worker chạy các tập invocation không trùng nhau, có thể tính pass rate bằng số invocation pass chia số invocation có kết quả theo policy. Nhưng phải xử lý retry ở cấp invocation trước, tránh tính attempt thành test riêng.

Không tính `SKIPPED`, `NOT_RUN` hoặc `MISSING_RESULT` là pass. Báo cáo nên hiển thị mẫu số và các nhóm trạng thái riêng.

### 7.2. Availability và error rate

Availability thường cần khoảng thời gian đo và định nghĩa downtime; error rate thường dựa trên số request. Không tự thay thế một metric bằng metric kia. Nếu nhiều worker gửi kết quả, xác định chúng đo cùng service population và cùng cửa sổ thời gian hay chỉ là các tải độc lập.

### 7.3. Trọng số phải đến từ mẫu số thật

Không gán trọng số theo worker count, thời gian chạy hoặc số shard nếu chúng không đại diện cho population được đo. Với rate, denominator tự nhiên là trọng số. Với các loại metric khác, cần xác định estimator phù hợp.

### 7.4. Gộp mean và duration scalar

Nếu mỗi worker phát mean của cùng một đại lượng, cần có sample count để tính weighted mean:

\[
\bar{x}_{combined} = \frac{\sum_i n_i\bar{x}_i}{\sum_i n_i}
\]

Trong đó `n_i` là số sample của worker và `x̄_i` là mean tại worker đó. Không lấy trung bình đơn giản các mean khi sample count khác nhau. Nếu mục tiêu là median hoặc percentile, cần raw samples hoặc distribution summary có thể merge; không thể khôi phục median chung từ median của từng worker.

Với `min`/`max`, có thể lấy min của các local minimum hoặc max của các local maximum nếu chúng đo cùng metric, cùng population và không thiếu shard. Với gauge như memory usage, cần xác định muốn peak, average theo sample hay time-weighted average; nếu sample cách nhau không đều, trung bình số học có thể không phản ánh mức sử dụng theo thời gian.

## 8. Tổng hợp latency và phân phối: không lấy trung bình percentile

Latency là phân phối, không phải một scalar duy nhất. p50, p90, p95 và p99 mô tả các điểm quantile của distribution. Không thể lấy trung bình p95 từ các worker để tạo p95 toàn bộ.

Ví dụ:

| Worker | Samples | p95 latency |
|---|---:|---:|
| A | 100 | 100 ms |
| B | 10,000 | 500 ms |

Trung bình p95 là 300 ms nhưng không đại diện cho p95 của 10,100 sample. Worker B có số sample lớn hơn nhiều và distribution khác. Cần gộp raw samples, histogram tương thích hoặc sketch có thể merge.

### 8.1. Gộp raw samples

Nếu lưu được mọi sample, ghép tất cả sample từ các worker, sort theo giá trị và tính quantile theo một định nghĩa thống nhất. Đây là cách trực tiếp nhưng tốn storage và truyền dữ liệu.

### 8.2. Gộp histogram

Histogram có thể merge nếu các worker dùng cùng bucket boundaries, unit và semantics. Với cumulative histogram như ví dụ ở trên, cộng count tại từng bound tương ứng; với histogram không cumulative, cộng count từng bin tương ứng. Sau đó tính quantile xấp xỉ từ histogram đã gộp.

Nếu bucket boundaries khác nhau, không cộng trực tiếp index bucket. Có thể chuyển về schema chung từ raw data nếu có, hoặc đánh dấu không thể gộp chính xác. Chuyển histogram đã mất thông tin sang bucket khác chỉ cho kết quả xấp xỉ và phải ghi rõ sai số.

### 8.3. Gộp sketch như HDR Histogram hoặc t-digest

Các cấu trúc sketch hỗ trợ merge có thể giảm storage. Tuy nhiên, phải dùng cùng cấu hình/precision và hiểu sai số của thuật toán. Không phải mọi percentile summary đều merge được chỉ bằng cách lấy trung bình.

### 8.4. Giữ cả quantile và sample count

Report performance nên lưu `sample_count`, quantile, min/max, histogram/sketch reference, warm-up policy và test conditions. Quantile không có sample count hoặc distribution context khó đánh giá độ tin cậy.

## 9. Tổng hợp throughput và thời gian đo

Throughput là số operation trên đơn vị thời gian. Cần xác định thời gian đo có cùng cửa sổ hay không.

Nếu worker A và B chạy đồng thời trên cùng service trong cùng 60 giây, có thể tính aggregate throughput bằng tổng số operation thành công chia cho 60 giây, với điều kiện cả hai đo cùng population và không đếm trùng. Không cộng hai giá trị req/s nếu mỗi worker đo khoảng thời gian khác nhau mà không quy đổi về số operation và window tương ứng.

Ví dụ:

| Worker | Successful requests | Window |
|---|---:|---:|
| A | 6,000 | 60 s |
| B | 4,000 | 60 s |

Nếu hai worker đo đồng thời cùng cửa sổ, throughput tổng là `10,000 / 60 = 166.7 req/s`. Nếu B chỉ chạy 30 giây trong cửa sổ, cần làm rõ mục tiêu: throughput trong thời gian B hoạt động hay throughput toàn cửa sổ; không cộng rate thiếu ngữ cảnh.

### 9.1. Throughput thành công và offered load

Phân biệt offered load (request được gửi) với achieved throughput (request được xử lý thành công). Khi hệ thống bão hòa, offered load có thể cao trong khi successful throughput giảm. Báo cáo cả request count, success count, error rate và latency để thấy saturation.

### 9.2. Concurrent workers có thể gây nhiễu

Nếu worker cùng tải một environment, kết quả phản ánh tải tổng hợp chứ không phải mỗi worker độc lập. Ghi concurrency, arrival rate, request mix, data set và thời gian ramp-up. Không so sánh với baseline chạy tải khác.

## 10. Coverage và mutation score

Coverage là tỷ lệ trên một tập phần tử có thể được đo: line, branch, statement, method hoặc requirement. Hai shard có thể cùng cover một line; cộng số covered lines từ từng shard sẽ đếm trùng.

### 10.1. Hợp nhất tập phần tử, không cộng tỷ lệ

Nếu shard A cover lines `{1,2,3}` và shard B cover `{3,4}`, tổng covered line là `{1,2,3,4}` với 4 phần tử unique, không phải 3 + 2 = 5.

Coverage chung:

\[
Coverage = \frac{|Covered\ elements\ across\ suite|}{|Applicable\ elements|}
\]

Tập denominator phải cùng source revision, filter, module và loại coverage. Nếu các shard đo build khác nhau hoặc exclusion rules khác nhau, không gộp.

### 10.2. Mutation score

Mutation score thường dựa trên số mutant bị kill chia số mutant có thể đánh giá, với quy tắc loại equivalent/invalid mutant được công bố. Gộp nhiều shard bằng tổng số mutant killed và denominator tương ứng sau khi deduplicate mutant ID; không lấy trung bình score của shard có số mutant khác nhau.

### 10.3. Không dùng coverage làm chất lượng duy nhất

Coverage cao không chứng minh assertion có ý nghĩa. Báo cáo nên giữ loại coverage, denominator, exclusions, source revision và mutation data nếu có. Không gộp line coverage và branch coverage thành một phần trăm chung.

## 11. Compatibility là ma trận, không phải một tỷ lệ đơn

Compatibility test thường chạy trên nhiều tổ hợp:

- Browser và browser version.
- OS và version.
- Device, viewport, pixel density.
- Runtime, driver hoặc database version.
- Locale, timezone và feature configuration.

Mỗi cell của ma trận là một kết quả riêng. Báo cáo nên cho biết tổ hợp nào pass/fail/unsupported/skipped và tại sao.

| Browser | OS | Version | Kết quả | Ghi chú |
|---|---|---|---|---|
| Chromium | Windows | 128 | PASS | Baseline supported. |
| Firefox | Windows | 129 | FAIL | Download flow regression. |
| WebKit | macOS | 18 | PASS | Supported configuration. |
| Legacy browser | Windows | 109 | UNSUPPORTED | Ngoài support matrix. |

Không lấy 3/4 = 75% rồi tuyên bố compatibility đạt nếu cell fail là browser bắt buộc. Cần quality gate theo support matrix và mức ưu tiên từng tổ hợp.

### 11.1. Phân biệt unsupported và not run

`UNSUPPORTED` là quyết định sản phẩm có chủ đích đối với tổ hợp ngoài support matrix. `NOT_RUN` là test chưa thực thi; `SKIPPED` là được bỏ qua theo điều kiện. Không dùng chung các trạng thái này.

### 11.2. Trọng số theo mức hỗ trợ phải được công bố

Nếu sản phẩm có tier support (primary, secondary, best-effort), gate có thể áp dụng mức khác nhau. Nhưng trọng số không được che một lỗi nghiêm trọng ở tổ hợp bắt buộc. Giữ kết quả từng cell để người đọc có thể kiểm tra.

## 12. Reliability, chaos và recovery metric

Reliability suite có thể đo:

- Thời gian phát hiện lỗi (MTTD).
- Thời gian phục hồi (MTTR hoặc recovery time theo định nghĩa nội bộ).
- Số operation thất bại trong fault window.
- Tỷ lệ request thành công trong và sau sự cố.
- Số lần failover thành công.
- Mức dữ liệu mất hoặc event bị xử lý trùng.
- Thời gian queue backlog trở về mức bình thường.

Các metric này cần ghi fault scenario, thời điểm bắt đầu/kết thúc, service topology, recovery criterion và traffic level. Không gộp recovery time của hai scenario khác nhau nếu một scenario đo từ lúc fault injection, scenario kia đo từ lúc alert được phát.

### 12.1. MTTR có nhiều định nghĩa

MTTR có thể được hiểu là mean time to repair, restore hoặc recover tùy tổ chức. Định nghĩa cần được ghi trong metric contract. Không so sánh hai report có cùng nhãn MTTR nhưng khác start/end event.

### 12.2. Tổng hợp lỗi trong fault window

Error rate trong fault window cần numerator/denominator và window cụ thể. Gộp bằng tổng số request lỗi chia tổng request trong cùng loại window; không lấy trung bình phần trăm của worker nếu sample size khác nhau.

### 12.3. Giữ kết quả từng fault scenario

Một chaos run có thể thử node loss, network partition, dependency latency và pod restart. Mỗi scenario có pass criteria riêng. Summary nên cho biết scenario nào đạt recovery objective, không chỉ một tổng số scenario pass.

## 13. Contract và integration suite

Contract suite thường kiểm tra consumer expectation với provider implementation. Kết quả nên gắn với consumer, provider, contract version, operation và interaction.

Khi tổng hợp nhiều consumer:

- Giữ kết quả theo từng consumer/provider pair.
- Phân biệt contract verification với provider deployment smoke test.
- Không gộp một consumer không chạy thành pass chỉ vì consumer khác pass.
- Ghi contract revision và provider build đã xác minh.
- Deduplicate interaction theo contract identity, không chỉ theo tên endpoint.

Nếu nhiều consumer dùng cùng provider, một provider change có thể làm một số contract fail và một số pass. Dashboard cần hiển thị consumer bị ảnh hưởng để xác định blast radius.

## 14. Quality gate riêng cho từng suite

Mỗi loại suite cần ngưỡng và quy tắc riêng. Một policy có thể định nghĩa:

| Suite | Ví dụ gate | Kết quả khi vi phạm |
|---|---|---|
| Functional regression | Không có failed test thuộc scope bắt buộc; missing result bằng 0. | FAIL/INCOMPLETE |
| Performance | p95 dưới SLO, error rate dưới ngưỡng, sample count đủ. | FAIL hoặc INCONCLUSIVE |
| Security | Không có finding Critical/High chưa được xử lý theo policy. | FAIL hoặc RISK_ACCEPTED có phê duyệt |
| Accessibility | Không có blocker/critical issue; mức còn lại theo chuẩn áp dụng. | FAIL/WARN |
| Compatibility | Tất cả tổ hợp bắt buộc pass. | FAIL/INCOMPLETE |
| Reliability | Recovery time và error budget nằm trong mục tiêu. | FAIL |
| Coverage | Đạt threshold cho đúng loại coverage và scope. | WARN/FAIL theo policy |
| Contract | Tất cả consumer/provider pair bắt buộc tương thích. | FAIL/INCOMPLETE |

Các ngưỡng trong bảng là ví dụ về cấu trúc policy, không phải tiêu chuẩn chung. Product, QA, security và SRE cần phê duyệt threshold theo risk và yêu cầu sản phẩm.

### 14.1. Phân biệt FAIL, WARN và INCONCLUSIVE

- `FAIL`: có bằng chứng xác định gate không đạt.
- `WARN`: có vấn đề nhưng policy cho phép tiếp tục với cảnh báo/ngoại lệ.
- `INCONCLUSIVE`: dữ liệu không đủ, sample quá nhỏ, môi trường lỗi hoặc kết quả không so sánh được.
- `INCOMPLETE`: một phần suite bắt buộc chưa chạy hoặc thiếu report.
- `PASS`: dữ liệu đủ và mọi gate bắt buộc đạt.
- `NOT_APPLICABLE`: suite không thuộc scope của release, có lý do được ghi nhận.

Không chuyển `INCONCLUSIVE` hoặc `INCOMPLETE` thành `PASS`. Thiếu dữ liệu không phải bằng chứng chất lượng tốt.

### 14.2. Gate theo severity không được bù trừ

Một security finding critical không thể được bù bằng performance vượt SLO; một browser bắt buộc fail không thể được bù bằng nhiều browser khác pass. Với gate quan trọng, dùng điều kiện hard gate hoặc risk acceptance có người phê duyệt, không dùng weighted average.

### 14.3. Baseline phải cùng điều kiện

Performance baseline cần cùng workload, environment class, data shape và metric definition. Coverage baseline cần cùng source scope/filter. Security baseline cần cùng scanner/rule pack hoặc mapping version. Nếu điều kiện khác, báo `NOT_COMPARABLE` hoặc tạo baseline mới thay vì so sánh số trực tiếp.

## 15. Tạo release roll-up mà không làm mất chi tiết

Một release summary có thể trình bày trạng thái tổng hợp ở đầu, sau đó nhóm theo suite type và hiển thị native metric.

Ví dụ:

```text
Release validation: BLOCKED

Functional regression
  1,240 invocations | 1,238 passed | 2 failed
  Gate: FAIL

Performance
  p95: 420 ms | target: <= 350 ms
  Error rate: 0.12% | target: <= 0.20%
  Gate: FAIL (latency)

Security
  Critical: 0 | High: 1 | Medium: 4
  Gate: FAIL (unaccepted High finding)

Accessibility
  Blocker: 0 | Serious: 2 | Moderate: 8
  Gate: WARN

Compatibility
  Required cells: 12 | Passed: 11 | Failed: 1
  Gate: FAIL
```

Roll-up `BLOCKED` xuất phát từ các hard gate không đạt. Summary vẫn giữ count, unit, threshold, sample và trạng thái riêng để người ra quyết định hiểu nguyên nhân.

### 15.1. Trạng thái tổng thể theo policy

Một quy tắc đơn giản:

1. Nếu có hard gate `FAIL`, release validation là `BLOCKED`.
2. Nếu không có hard fail nhưng còn suite bắt buộc `INCOMPLETE` hoặc `INCONCLUSIVE`, trạng thái là `PENDING` hoặc `INCOMPLETE`.
3. Nếu tất cả gate bắt buộc `PASS`, nhưng có warning/approved exception, trạng thái là `PASS_WITH_WARNINGS`.
4. Chỉ khi mọi gate bắt buộc pass và không còn exception cần xử lý, trạng thái là `PASS`.

Thứ tự ưu tiên và tên trạng thái phải được thống nhất với release policy. Không để aggregator tự suy ra từ tổng số lỗi.

### 15.2. Weighted score chỉ dùng khi có mô hình được phê duyệt

Một tổ chức có thể cần score tổng hợp để theo dõi xu hướng. Khi đó:

- Chọn metric có thể chuẩn hóa về thang chung theo phương pháp công bố.
- Công bố trọng số, ngưỡng, missing-data behavior và version của scoring model.
- Giữ hard gate riêng cho rủi ro không được bù trừ.
- Hiển thị thành phần score để có thể giải thích kết quả.
- Không thay thế native metric bằng score tổng hợp.

Không gán điểm tùy ý cho severity hoặc trạng thái rồi cộng vào score như thể chúng là đại lượng liên tục.

## 16. Ví dụ cấu hình aggregation policy

Ví dụ YAML mô tả metric và gate:

```yaml
policy_version: 3
release_gate:
  mode: all_required_gates
  required_suites:
    - functional-regression
    - performance-checkout
    - security-scan
    - compatibility-web

metrics:
  - suite: performance-checkout
    metric: http.server.request.duration
    kind: distribution
    unit: ms
    statistic: p95
    operator: less_than_or_equal
    threshold: 350
    min_samples: 10000
    aggregation: merge_histogram

  - suite: performance-checkout
    metric: http.request.error_rate
    kind: rate
    unit: ratio
    operator: less_than_or_equal
    threshold: 0.002
    aggregation: sum_numerator_over_sum_denominator

  - suite: security-scan
    metric: open_findings
    kind: finding_set
    hard_gate:
      disallowed_severity: [CRITICAL, HIGH]
      allow_exception_with_approval: true
      exception_expiry_required: true
```

Đây là ví dụ minh họa. Aggregator cần kiểm tra schema, đơn vị, histogram compatibility và `min_samples` trước khi đánh giá threshold. Không áp dụng `merge_histogram` nếu bucket layout hoặc metric definition khác nhau.

## 17. Chất lượng dữ liệu và tính so sánh được

Aggregation chỉ đáng tin khi dữ liệu đầu vào đủ và tương thích. Trước khi gộp, kiểm tra:

- Schema version được hỗ trợ.
- Metric definition/version giống nhau.
- Unit và scale hợp lệ.
- Scope, build và environment được xác định.
- Sample count hoặc denominator lớn hơn 0.
- Không có sample bị duplicate do worker retry.
- Khoảng thời gian đo không bị lệch ngoài policy.
- Histogram/sketch có thể merge.
- Finding fingerprint và severity mapping có version.
- Evidence tồn tại, checksum đúng và không bị ghi đè.

Nếu một worker gửi `sample_count = 0`, không tính metric là 0 latency hoặc 0 error. Đó là dữ liệu không có sample. Nếu một suite không gửi report, trạng thái là missing/incomplete chứ không phải pass.

### 17.1. Xử lý outlier và warm-up

Không loại bỏ outlier chỉ vì nó làm xấu kết quả. Performance suite phải định nghĩa warm-up, outlier policy, timeout sample và failed request treatment trước khi chạy. Lưu raw data hoặc evidence đủ để tái tính metric.

### 17.2. Dữ liệu không đồng bộ

Khi worker đo ở các time window khác nhau, không gộp như một sample đồng thời nếu workload/service state đã thay đổi. Ghi window start/end, timezone/clock source và workload phase. Nếu cần tổng hợp theo run, định nghĩa rõ cửa sổ chung.

### 17.3. Missing data không phải zero

Không có số liệu, chưa chạy, không áp dụng và giá trị đo bằng zero là bốn trạng thái khác nhau. Schema phải giữ distinction này để dashboard và release gate không diễn giải sai.

## 18. Chẩn đoán lỗi aggregation

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Error rate tổng khác xa từng worker | Lấy trung bình rate thay vì gộp numerator/denominator. | Kiểm tra sample count và công thức. |
| p95 tổng thấp bất thường | Lấy trung bình percentile hoặc histogram không tương thích. | Kiểm tra raw sample/histogram bounds và sample count. |
| Finding count tăng sau mỗi retry | Không deduplicate fingerprint/event. | So sánh finding identity và run/attempt ID. |
| Security gate pass dù còn Critical | Severity bị quy đổi thành score hoặc hard gate thiếu. | Kiểm tra severity mapping và policy version. |
| Compatibility pass dù browser bắt buộc fail | Lấy trung bình pass rate ma trận. | Kiểm tra required support cells. |
| Coverage cao hơn mong đợi | Cộng covered item từ shard, đếm trùng. | Hợp nhất unique element IDs và denominator. |
| Throughput bị nhân đôi | Cộng req/s của worker đo cùng traffic hoặc window sai. | Kiểm tra operation ID, time window và load topology. |
| Release summary không ổn định | Arrival order, missing data hoặc schema khác nhau. | Rebuild từ raw results và policy version. |
| Metric không so sánh được vẫn bị gộp | Thiếu unit/definition/environment validation. | Kiểm tra metric contract và `NOT_COMPARABLE`. |

Giữ raw results và policy version để có thể tái tính báo cáo. Chỉ lưu một score cuối khiến khó phát hiện lỗi trong công thức aggregation.

## 19. Checklist review aggregation của bộ kiểm thử chuyên biệt

### Metric và đơn vị

- [ ] Mỗi metric có name, kind, unit, direction và definition version.
- [ ] Có scope/population, environment và test conditions.
- [ ] Có sample count hoặc numerator/denominator khi cần.
- [ ] Unit conversion chỉ áp dụng cho cùng đại lượng và semantics.
- [ ] Missing, zero, not-run và not-applicable được phân biệt.

### Phép gộp

- [ ] Count được deduplicate theo identity phù hợp.
- [ ] Rate được tính từ tổng numerator/denominator.
- [ ] Percentile được tính từ raw samples hoặc mergeable distribution.
- [ ] Throughput dùng cùng định nghĩa và time window.
- [ ] Coverage hợp nhất tập phần tử unique.
- [ ] Security/accessibility finding giữ fingerprint, severity và occurrence.
- [ ] Compatibility giữ từng cell trong support matrix.
- [ ] Reliability giữ fault scenario và recovery criterion.

### Quality gate và báo cáo

- [ ] Mỗi suite có threshold và hard gate riêng.
- [ ] Hard failure không bị bù bằng metric khác.
- [ ] `INCOMPLETE`/`INCONCLUSIVE` không được xem là pass.
- [ ] Baseline có cùng điều kiện và metric definition.
- [ ] Weighted score có model, weight và version được phê duyệt nếu sử dụng.
- [ ] Summary có thể tái tạo từ raw result và policy version.
- [ ] Evidence và provenance được lưu, bảo vệ và truy vết.

## 20. Duy trì aggregation trong CI/CD

Định nghĩa metric contract và aggregation policy trong repository hoặc cấu hình có version. Mỗi suite chuyên biệt cần phát report có schema ổn định, native unit, sample/denominator, conditions và evidence reference. Aggregator xác thực dữ liệu, áp dụng phép gộp phù hợp, đánh giá gate và phát hành roll-up có thể giải thích.

Khi nâng scanner, load generator, browser matrix hoặc coverage tool, kiểm tra xem metric definition, rule pack, histogram layout và denominator có thay đổi không. Không so sánh trực tiếp số liệu trước/sau khi tool thay đổi mà không có migration hoặc baseline mới.

Theo dõi cả chất lượng sản phẩm và chất lượng phép đo: số report thiếu, metric không tương thích, sample không đủ, finding duplicate, histogram merge failure và policy evaluation error. Nếu aggregation không thể đưa ra kết luận đáng tin, trả `INCONCLUSIVE` hoặc `INCOMPLETE` để yêu cầu chạy lại/điều tra.

Tổng hợp đúng nghĩa không phải là ép mọi suite về cùng một đơn vị. Đó là giữ nguyên metric và bằng chứng đặc thù, áp dụng phép gộp có cơ sở cho từng loại, rồi kết hợp các quality gate thành một kết luận phát hành minh bạch. Cách làm này giúp báo cáo vừa dễ đọc, vừa không che giấu rủi ro và có thể truy vết tới dữ liệu gốc.
