# Sử dụng phép tính gần đúng và công bố giới hạn sai số

## 1. Vì sao kiểm tra chất lượng dữ liệu ở quy mô lớn cần ước lượng, nhưng không được mất kiểm soát?

Trong hệ thống **DATA_QUALITY**, các quy tắc đánh giá độ đầy đủ (*completeness*), hợp lệ (*validity*), chính xác (*accuracy*), nhất quán (*consistency*), duy nhất (*uniqueness*) và kịp thời (*timeliness*). Khi dữ liệu lên tới hàng trăm triệu hoặc hàng tỷ bản ghi, việc chạy mọi phép `COUNT(DISTINCT)`, phân vị, so sánh phân phối, profiling và cross-source reconciliation ở độ chính xác tuyệt đối có thể tiêu tốn nhiều CPU, RAM, network, I/O và kéo dài thời gian kiểm soát pipeline.

Một số bài toán **giám sát xu hướng** hoặc **phát hiện bất thường sơ bộ** có thể chấp nhận phép tính gần đúng:

- Ước lượng số lượng khách hàng/thiết bị duy nhất bằng **HyperLogLog** hoặc một sketch thích hợp.
- Ước lượng tỷ lệ bản ghi không hợp lệ qua **lấy mẫu có thiết kế**.
- Theo dõi phân vị độ trễ bằng **quantile sketch** thay vì sắp xếp toàn bộ số liệu.
- Dùng **Bloom filter** để loại các phép lookup chắc chắn không match theo đúng snapshot, nhưng vẫn xác minh các match có thể.
- Làm tròn hoặc lượng tử hóa số đo để giảm chi phí lưu/truyền khi sai số tuyệt đối có bound rõ.

Tuy nhiên một con số như “tỷ lệ lỗi khoảng 3%” **không có nghĩa** người dùng được phép diễn giải rằng toàn bộ dữ liệu đạt chuẩn. Nếu policy đòi không có bản ghi sai trong một luồng giao dịch quan trọng, phép lấy mẫu hoặc ước lượng cardinality không tự chứng minh điều đó.

### 1.1. Ba câu hỏi cần tách biệt

| Câu hỏi | Ví dụ | Điều cần chứng minh |
|---|---|---|
| **Đúng đến mức nào?** | Ước lượng tỷ lệ missing customer. | Sai số định nghĩa ra sao, căn cứ nào cho bounds, coverage và mức tin cậy? |
| **Nhanh/nhẹ hơn bao nhiêu?** | Dùng sketch và sample thay full scan. | Số bytes, thời gian, bộ nhớ, throughput giảm theo benchmark nào? |
| **Có được ra quyết định không?** | Mở release gate khi estimated invalid rate nhỏ hơn ngưỡng. | Policy có cho phép approximation? Bound có đủ để quyết định an toàn? |

Một thuật toán trả kết quả nhanh với **bound không phù hợp mục tiêu nghiệp vụ** có thể hữu ích cho dashboard cảnh báo, nhưng không thích hợp cho ngăn phát hành dữ liệu quan trọng. Một ước lượng có confidence interval hẹp cũng không cứu được kết quả khi **source manifest thiếu**, mẫu bị lệch hoặc rule đang `NOT_EVALUATED`.

### 1.2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **giá trị chính xác**, **ước lượng**, **sai số quan sát được**, **sai số tuyệt đối/tương đối** và **giới hạn sai số**.
2. Phân loại **deterministic guarantee**, **statistical confidence interval**, **probabilistic algorithmic guarantee**, **empirical RSE** và trường hợp **unknown/unbounded**.
3. Hiểu khi nào lấy mẫu, HyperLogLog, quantile sketch, Bloom filter hoặc làm tròn có thể dùng cho data profiling/monitoring.
4. Công bố đúng **population, denominator, sample design, seed/manifest, confidence level, epsilon/delta, sketch parameters, version, completeness và bias caveats**.
5. Thực hành bộ dữ liệu **24 logical events, 28 physical receipts, 4 exact retries, 4 strata**, so sánh tỷ lệ missing thật **6/24=25%** với ước lượng mẫu **4/12≈33,33%**.
6. Tính **bound tất định** cho phép làm tròn tiền theo từng record và **bound không cần giả định phân phối** cho các records chưa được kiểm.
7. Dựng PostgreSQL và Java 17 để tính full-scan oracle, sample estimator, rounding error, exact global distinct và source coverage.
8. Thiết kế quality gate **không biến “không chắc” thành PASS**, kể cả khi confidence interval giao cắt ngưỡng.
9. Xây quy trình benchmark, theo dõi drift/bias, xác minh sketch version và kiểm soát tối ưu hiệu năng ở quy mô lớn.

### 1.3. Giữ hai luồng kết quả tách nhau

```mermaid
flowchart LR
    A["Expected manifest + fixed snapshot"]
    A --> B["Exact / full validation if required"]
    A --> C["Approximate profiling / sampled checks"]
    B --> D["Exact rule results + evidence"]
    C --> E["Estimate + assumptions + error disclosure"]
    D --> F{"Risk-based publication gate"}
    E --> F
    F --> G["PASS / FAIL / HOLD / NOT_EVALUATED"]
    C --> H["Monitoring, trends, candidate investigations"]
```

**Ước lượng là một sản phẩm dữ liệu có metadata và trách nhiệm giải thích**, không chỉ là một số `double` trên dashboard. Từng nguồn sai số phải được công bố và phải biết đường quay lại **exact validation** khi cần.

## 2. Từ vựng sai số: tuyệt đối, tương đối, tỷ lệ và khoảng

### 2.1. Giá trị thật, ước lượng và sai lệch

Gọi \(\theta\) là số đo chính xác cho **population và thời điểm đã được xác định**, \(\hat\theta\) là ước lượng.

\[
e=\hat\theta-\theta,\qquad
\operatorname{AbsoluteError}=|\hat\theta-\theta|.
\]

Nếu \(\theta\ne0\):

\[
\operatorname{RelativeError}
=\frac{|\hat\theta-\theta|}{|\theta|}.
\]

Nếu \(\theta=0\), tỷ lệ sai số tương đối **không xác định**, không được tự chia0 rồi ghi 0%.

Ví dụ thật có tỷ lệ missing **25%**, ước lượng **33,33%**:

- **Sai lệch có dấu:** \(+8,33\) **điểm phần trăm (percentage points, pp)**.
- **Sai số tuyệt đối trên rate:** \(0,08333\ldots\), tức \(8,33\) pp.
- **Sai số tương đối so với tỷ lệ thật:** \((33,33-25)/25≈33,33\%\).

**Đừng viết “sai số 8,33%” nếu ý là 8,33 điểm phần trăm.** Một ngưỡng dữ liệu `10% invalid` thường phải so trên **rate**, không trên sai số tương đối của một ước lượng.

### 2.2. Giới hạn tất định (*deterministic bound*)

Nếu phép làm tròn mỗi lượng tiền đến bội số gần nhất của **10 đơn vị**, và các giá trị có thể biểu diễn hợp lệ, sai số tuyệt đối mỗi record tối đa **5 đơn vị**:

\[
|\tilde x_i-x_i|\le5.
\]

Với \(N\) records:

\[
\left|\sum_{i=1}^{N}\tilde x_i-\sum_{i=1}^{N}x_i\right|
\le\sum_{i=1}^{N}|\tilde x_i-x_i|
\le5N.
\]

Đây là bound **tất định** dựa trên quy tắc lượng tử hóa và số records, không phải khoảng 95%; không được gắn nhãn “95% confidence”. Bound này **vô hiệu** nếu có overflow, giá trị vô hạn/NaN, rounding rule khác hoặc một số input bị bỏ qua.

### 2.3. Khoảng tin cậy thống kê (*confidence interval, CI*)

Một khoảng tin cậy **95%** được xây theo một **quy trình lấy mẫu và mô hình thống kê có giả định** sao cho, khi lặp lại quá trình sinh mẫu, khoảng bao phủ tham số thật với tần suất mục tiêu khoảng95% nếu điều kiện phương pháp đúng. Nó **không** có nghĩa “sau khi đã thấy mẫu, xác suất tham số thật nằm trong khoảng này là chính xác95%” theo cách diễn giải tần suất.

Khoảng thống kê có thể sai hoặc vô nghĩa khi:

- Mẫu không được chọn xác suất (convenience/first-N/only-valid).
- Phân tầng và trọng số được bỏ qua.
- Nguồn kỳ vọng chưa đầy đủ, source snapshot khác hoặc events đã bị dedup sai.
- Chọn ngưỡng/rule sau khi đã xem kết quả mà không điều chỉnh.
- Sample size nhỏ, events có cụm phụ thuộc, hoặc giả định phân phối không phù hợp.

**CI không phải một bảo đảm worst-case cho từng sample.**

### 2.4. Bảo đảm xác suất của thuật toán

Một sketch có thể công bố:

\[
\Pr\left(|\hat\theta-\theta|\le\varepsilon\right)\ge1-\delta
\]

**chỉ khi tài liệu thuật toán và cách cài đặt thực sự chứng minh quan hệ này** dưới điều kiện về hashing/randomness và tham số đã chọn. Hệ thống phải chỉ rõ \(\varepsilon\) là **absolute rate, relative cardinality hay rank error**, cùng version, scope và giả định.

Không được suy:

- “RSE 3,25%” ⇒ “mọi kết quả sai không quá3,25%”.
- “Confidence95%” ⇒ “có guarantee tất định”.
- “Bloom false positive rate1%” ⇒ “1% records chắc chắn bị sai”.

### 2.5. Empirical error và calibration

Nếu có **exact oracle** cho dữ liệu kiểm chuẩn, ta đo được observed error. Điều này rất hữu ích để đánh giá estimator:

```text
actual_exact_rate = 25.00%
estimated_rate    = 33.33%
observed_error    = +8.33 percentage points
```

Nhưng một observed error trên một fixture **không** là upper bound cho future data hoặc SLA. Cần test qua nhiều populations, cardinalities, null/duplicate skew, time windows, tenants, version/drift, và lưu phân phối observed error theo thời gian.

### 2.6. Bảng kiểm các từ dễ gây hiểu lầm

| Cụm từ | Nên hiểu | Không nên hiểu |
|---|---|---|
| “±5 đơn vị mỗi record” | Bound làm tròn nếu quy tắc/giá trị hợp lệ. | Khoảng thống kê 95%. |
| “Ước lượng 33,33%” | Một estimator trên đúng scope/sample. | Tỷ lệ thật chắc chắn là33,33%. |
| “95% Wilson CI” | Khoảng có repeated-sampling interpretation theo giả định. | Tỷ lệ thật ngẫu nhiên với xác suất95% sau khi đã quan sát. |
| “HLL RSE 3,25%” | Độ lệch chuẩn tương đối xấp xỉ theo thiết kế/hash/regime. | Bound worst-case tuyệt đối3,25%. |
| “KLL rank error ε” | Sai số theo thứ hạng, theo điều kiện thuật toán. | Sai số giá trị tiền/thời gian ≤ε đơn vị. |
| “No Bloom false negatives” | Tính chất filter xây đúng, nguyên vẹn, trên set/snapshot phù hợp. | Đảm bảo mọi source event ngoài filter không tồn tại trong thế giới thật. |

## 3. Phân loại bài toán: ở đâu có thể gần đúng, ở đâu phải exact?

### 3.1. Gợi ý theo chiều DATA_QUALITY

| Chiều chất lượng | Phép gần đúng hữu ích | Khi nào phải exact hoặc có guardrail mạnh |
|---|---|---|
| **Completeness** | Sample missing field rate; ước lượng xu hướng NULL theo tenant. | Expected source IDs/partitions và critical required fields trước publish. |
| **Validity** | Sample phân phối lỗi, sketch drift của numeric domains. | Bản ghi đang bị dùng cho giao dịch/đầu ra có rule bắt buộc. |
| **Accuracy** | Sample manual adjudication, approximate distributions. | Đối soát ledger/authoritative amount hoặc yêu cầu legal/audit. |
| **Consistency** | Bounded rounding cho dashboard tổng hợp; quantile anomaly. | Cross-system reconciliation cần chứng minh zero mismatch. |
| **Uniqueness** | HLL ước lượng số distinct, KMV theo dõi thay đổi. | Xác định duplicate business key để dedup/quarantine. |
| **Timeliness** | Quantile sketch p95/p99 latency để theo dõi SLA trends. | Kiểm từng sự kiện quá hạn trong critical flow hoặc deadline breach. |

Đây là **gợi ý thiết kế**, không thay policy ngành/hệ thống. Một rule WARN phục vụ cảnh báo có thể chấp nhận approximation có metadata, còn một rule CRITICAL chặn phát hành cần exact evaluation hoặc một cơ chế chứng minh risk-bound có thẩm quyền.

### 3.2. Ba mức sử dụng phổ biến

1. **Exploratory profiling:** gần đúng chấp nhận được để xác định vùng nghi vấn; dashboard ghi rõ estimator và sự không chắc chắn.
2. **Operational monitoring:** gần đúng có thể kích hoạt cảnh báo hoặc yêu cầu full scan; cần định nghĩa false-alarm/miss rates, SLA và fallback.
3. **Publication / compliance gate:** kiểm tra policy cụ thể; nếu approximation không chứng minh được quyết định an toàn, trả **INCONCLUSIVE/HOLD**, kích hoạt exact verification hoặc owner review, **không mặc định PASS**.

### 3.3. Cấu trúc một metric result nên có

```json
{
  "metric_id": "dq.customer_missing_rate",
  "quality_dimension": "COMPLETENESS",
  "measurement_kind": "ESTIMATE",
  "value": 0.3333333333333333,
  "unit": "fraction",
  "population": {
    "expected_n": 24,
    "observed_canonical_n": 24,
    "assessed_n": 12,
    "source_manifest": "SYN-24-FINAL",
    "source_snapshot": "SYN-SNAPSHOT-1"
  },
  "estimator": {
    "name": "SYSTEMATIC_FIXED_SAMPLE_DEMO",
    "selection_manifest": "SYN-ODD-POSITIONS",
    "sampling_probability_documented": false
  },
  "uncertainty": {
    "type": "DETERMINISTIC_PARTIAL_IDENTIFICATION",
    "lower": 0.16666666666666666,
    "upper": 0.6666666666666666,
    "confidence_level": null
  },
  "rule_version": "DQ-MISSING-CUSTOMER-v1",
  "decision": "INCONCLUSIVE_EXACT_REQUIRED",
  "is_final_critical_gate": false
}
```

Ví dụ này là **JSON minh họa trong bài học**, không tạo file thật. Chỉ có 12 bản ghi được kiểm ở sample, nên `assessed_n=12`, trong khi `observed_canonical_n=24`; không được thay cả hai bằng24. Khoảng `[4/24,16/24]` là bound **tất định** cho 12 records chưa biết (sẽ tính chi tiết ở mục 5), **không phải CI**.

Trường `sampling_probability_documented=false` cố ý nói rõ fixture chọn mẫu theo vị trí cố định, không chứng minh nó là một probability sample. Nếu sản xuất muốn công bố CI, phải bổ sung sampling plan/selection probabilities đã được phê duyệt và một phương pháp ước lượng phù hợp.

## 4. Golden dataset: 24 logical events, 28 receipts và bốn nhóm phân tầng

Để có kết quả có thể đối chiếu độc lập, dùng bộ dữ liệu **hoàn toàn giả lập**:

- Nguồn `SYN_ORDER_API`, một source snapshot `SYN-SNAPSHOT-1`, expected manifest `SYN-24-FINAL` khẳng định đủ **24 logical event IDs**.
- Hai tenant **A** và **B**, hai business days **2026-12-08** và **2026-12-09**.
- Mỗi tenant/day có **6 logical events**, tổng **4 strata ×6=24**.
- Có **24 original receipts** và **4 verified redeliveries** cùng event ID/version/payload; tổng **28 physical receipts**.
- Amount `10×i+1` với event ordinal \(i=1,\ldots,24\); dữ liệu đơn vị tiền mô phỏng, không phải giá trị tài chính thật.
- Device key được lặp có chủ đích để dạy exact/approx distinct; missing customer là một rule **khác**, không dùng device key thay customer ID.

### 4.1. Quy tắc sinh records

| Thuộc tính | Quy tắc |
|---|---|
| `event_id` | `E01,E02,...,E24`, event version `v1`. |
| `tenant_id` | A cho E01–E12; B cho E13–E24. |
| `business_day` | Ngày08 cho E01–E06 và E13–E18; ngày09 cho E07–E12 và E19–E24. |
| `position_in_stratum` | 1–6 trong mỗi nhóm sáu events. |
| `amount` | `10×i+1`: 11,21,...,241. |
| `device_id` | `D01..D18` cho i1..18; E19..E24 lặp `D01..D06`. |
| `customer_id` | NULL tại `E01,E09,E12,E19,E23,E24`; các events khác là `C-<ordinal 2 chữ số>`, ví dụ E02 → C-02. |
| `transport retry` | Thêm một receipt của `E03,E09,E19,E24`, byte/payload tương đương. |

### 4.2. Bảng bốn strata

| Stratum | Events | Missing customer IDs | Population N | Missing exact |
|---|---|---|---:|---:|
| A / 08-12 | E01–E06 | E01 | 6 | **1** |
| A / 09-12 | E07–E12 | E09,E12 | 6 | **2** |
| B / 08-12 | E13–E18 | Không | 6 | **0** |
| B / 09-12 | E19–E24 | E19,E23,E24 | 6 | **3** |
| **Tổng** | **E01–E24** | **6 events** | **24** | **6** |

Exact truth:

\[
\mathrm{MissingCustomerRate}
=\frac{1+2+0+3}{24}
=\frac{6}{24}
=\boxed{25\%}.
\]

Các kiểm soát khác:

```text
original_physical_receipts = 24
verified_redeliveries      = 4  (E03,E09,E19,E24)
all_physical_receipts      = 28
canonical_logical_events   = 24
identity_conflicts         = 0
full_source_presence       = 24/24=100% (manifest giả đã xác nhận đủ)

exact_distinct_device_ids  = 18
distinct_device_ids_A     = 12
distinct_device_ids_B     = 12
exact_distinct_tenant_device_pairs = 24

exact_amount_total        = 3024
```

Đừng cộng `distinct_device_ids_A+distinct_device_ids_B=12+12=24` rồi báo số device duy nhất toàn nguồn là24. Sáu devices `D01..D06` xuất hiện ở cả hai tenants; **global distinct device IDs=18**. Nếu metric muốn distinct theo `(tenant,device)` thì24 là đúng **cho một grain khác**.

### 4.3. Sample manifest cố định

Chọn **các vị trí 1,3,5** trong mỗi stratum, tức:

```text
A/day08: E01,E03,E05    missing=1
A/day09: E07,E09,E11    missing=1
B/day08: E13,E15,E17    missing=0
B/day09: E19,E21,E23    missing=2

TOTAL sample: n=12 of N=24, missing=4
```

Đây là **mẫu vị trí cố định cho unit test và minh họa sai số**, **không được tự gọi là simple random sample (SRS)** hoặc suy một CI 95% từ nó. Việc đặt `seed=42` trong code cũng không tự biến một cách chọn deterministic theo vị trí thành một thiết kế ngẫu nhiên hợp lệ. Nếu một quy trình chọn điểm bắt đầu ngẫu nhiên từng stratum, cần lưu cách randomize, xác suất chọn và phương pháp variance ước lượng tương ứng; không được dùng nhầm công thức SRS cho systematic selection.

Nếu nhân ngược sample fraction `24/12=2`:

\[
\hat M=2\times4=8,\qquad
\hat p=\frac{8}{24}=\frac4{12}
=\boxed{33{,}33\ldots\%}.
\]

So với exact oracle:

\[
\hat M-M=8-6=+2,\qquad
\hat p-p=\frac2{24}
=\boxed{+8{,}33\ldots\text{ điểm phần trăm}}.
\]

**Sai lệch +8,33 pp đo được vì ta biết toàn bộ truth của fixture**. Nó không phải uncertainty bound áp cho một production sample chưa biết truth.

### 4.4. Amount trong sample và toàn bộ population

Với \(x_i=10i+1\), \(i=1,\ldots,24\):

\[
\sum_{i=1}^{24}x_i
=10\cdot\frac{24\cdot25}{2}+24
=\boxed{3024}.
\]

Sample indices `1,3,5,7,9,11,13,15,17,19,21,23` có tổng \(\sum i=144\), nên:

\[
\mathrm{SampleAmount}
=10\cdot144+12=1452.
\]

Ước lượng mở rộng theo hệ số2:

\[
\widehat{\mathrm{TotalAmount}}
=2\cdot1452
=2904;
\qquad
\mathrm{ObservedError}
=2904-3024
=\boxed{-120\text{ đơn vị}}.
\]

Đây là **ước lượng từ mẫu vị trí cố định**, có thể bị lệch hệ thống vì amounts tăng đều theo ordinal. Không gọi nó là một estimator có coverage95% nếu không có probability design được chứng minh.

### 4.5. Tổng tiền sau lượng tử hóa

Làm tròn **từng amount** đến bội số10 gần nhất:

```text
E01 amount=11  → rounded=10
E02 amount=21  → rounded=20
...
E24 amount=241 → rounded=240

exact sum of 24 amounts       = 3024
sum of per-record rounded    = 3000
actual signed rounding error = -24
per-record maximum error     = 5
sum worst-case absolute bound= 24 * 5 = 120
```

Chú ý **không trộn**:

- **Sample-based total estimate** `2904`, observed error `−120` (không có worst-case guarantee từ lấy mẫu cố định).
- **Per-record rounding approximation** `3000`, observed error `−24`, **deterministic bound ±120**.
- **Rounding after exact SUM** `3024→3020`, observed error `−4`, deterministic bound ±5 cho **một lần làm tròn tổng**, nhưng phải tính SUM chính xác trước.

Kết quả `−120` của sample estimate **tình cờ bằng** độ lớn bound làm tròn per-record trong ví dụ; hai con số có **nguồn gốc và ý nghĩa khác nhau**, tuyệt đối không đánh đồng.

## 5. Công bố bound tất định cho phần dữ liệu chưa được kiểm và cho làm tròn

### 5.1. Chưa có giả định ngẫu nhiên: biết được gì?

Giả sử đã có **manifest xác nhận đủ 24 logical events**, đánh giá chính xác **12 sampled events**, thấy **4 events missing customer**, và biết 12 events còn lại **chưa được đánh giá**. Nếu mỗi event chỉ có outcome nhị phân missing/nonmissing, không đặt bất kỳ giả định phân phối nào:

\[
\underbrace{4}_{\text{đã thấy lỗi}}
\le M_{\mathrm{population}}
\le\underbrace{4+12}_{\text{mọi unassessed đều lỗi}}
=16.
\]

Do đó:

\[
\frac{4}{24}
\le p_{\mathrm{population}}
\le\frac{16}{24},
\qquad
\boxed{16{,}67\%\le p\le66{,}67\%}.
\]

Đây là **bound tất định có điều kiện trên**: source manifest đúng, 24 identities duy nhất, 12 observations đáng tin và 12 còn lại có outcome nhị phân; không cần distributional assumption hay random sample. Khoảng khá rộng, nhưng **không hứa độ chắc chắn không thể có**.

Giá trị thật của fixture là25%, nằm trong khoảng này. Điểm ước lượng33,33% cũng nằm trong khoảng. **Điểm ước lượng không được dùng để tự thu hẹp bound tất định.**

### 5.2. Bound “partial identification” khác interval 95%

| Thành phần | Trong fixture | Đọc đúng |
|---|---|---|
| Sample observed | 4/12 missing | Mười hai records được xem xét. |
| Expansion estimate | 8/24 ≈ 33,33% | Phương pháp nhân hệ số2, không tự được bảo đảm. |
| Deterministic lower bound | 4/24 ≈ 16,67% | Ít nhất bốn record lỗi đã được nhìn thấy. |
| Deterministic upper bound | 16/24 ≈ 66,67% | Tối đa tất cả 12 record còn lại đều lỗi. |
| Exact oracle (chỉ có trong bài) | 6/24 = 25% | Full evaluation, không thể biết ở production chỉ dùng sample. |

Giới hạn này có thể dùng trong kiểm soát khi **decision threshold đủ xa**:

- Với quy tắc “invalid rate phải **≤10%**”, chỉ cần **lower bound16,67% >10%** để kết luận **FAIL đã được chứng minh**. Không phải chờ kiểm hết mới biết vượt ngưỡng.
- Với quy tắc “invalid rate phải **≤30%**”, interval `[16,67%;66,67%]` **cắt qua ngưỡng30%**. Không có bằng chứng để khẳng định PASS hay FAIL; **HOLD/INCONCLUSIVE, đánh giá thêm**. Điểm estimate33,33% **không đủ** để ra một kết luận exact.
- Với quy tắc “ít nhất một record missing là không chấp nhận”, bốn lỗi đã quan sát **đủ chứng minh FAIL** theo rule đó.

**Không** biến các trường hợp này thành “rate FAIL với confidence100%”. Nhãn chính xác là **đã quan sát một lower bound vượt policy threshold**, dưới điều kiện source/identity và kiểm mẫu đáng tin. Câu hỏi còn bao nhiêu record lỗi trong phần chưa đọc vẫn chưa được trả lời.

### 5.3. Nếu không biết số expected records, bound có thể không còn hiệu lực

Giả sử `expected_n=24` là số đếm từ **bảng observed hiện có**, trong khi nguồn thật phải có30 events, nhưng sáu events mất hoàn toàn. Khi đó mẫu số đúng là30, không phải24; bound `[4/24,16/24]` không áp cho population mong đợi.

Phân biệt:

```text
source_expected_n           = 24 (from independent final manifest)
observed_canonical_n       = 24
sample_assessed_n          = 12
not_assessed_n             = 12
missing_field_in_sample_n  = 4
source_presence_coverage   = 24/24=100%
rule_evaluation_coverage   = 12/24=50%
```

**Source presence 100% không đồng nghĩa rule evaluation 100%.** Nếu source manifest chưa final hoặc authoritative reference không có, metric phải ghi `SOURCE_COVERAGE_UNKNOWN` / `NOT_EVALUATED_REFERENCE` và bound tính từ24 chỉ có giá trị trong **population đã xác nhận**, không tự mở rộng sang những records chưa biết.

### 5.4. Lượng tử hóa: bound và sai số quan sát được

Khi làm tròn từng amount đến bội số10 theo *round to nearest*, với mỗi record:

\[
|\tilde x_i-x_i|\le5.
\]

Trong golden:

\[
\tilde T=\sum_{i=1}^{24}\tilde x_i=3000,\qquad
T=\sum_{i=1}^{24}x_i=3024.
\]

Ta biết:

\[
|\tilde T-T|=24\le5\cdot24=120.
\]

Nếu chỉ biết \(\tilde T=3000\) và count24, không biết exact \(T\), ta có **khoảng bảo đảm tất định**:

\[
\boxed{2880\le T\le3120}.
\]

Không gọi khoảng `[2880,3120]` là “CI95%”. Nó dựa trên **quy tắc rounding áp dụng đúng, không mất/nhân records và N=24 chính xác**.

### 5.5. Bound của tổng sau làm tròn khác tổng các giá trị đã làm tròn

| Phương án | Tính trước | Kết quả | Bound trên sai số của tổng |
|---|---|---:|---|
| A | Làm tròn từng `x_i` rồi SUM. | **3000** | `≤24×5=120`. |
| B | SUM exact24 records rồi làm tròn một lần. | **3020** | `≤5`. |
| C | Dùng sample12 records và nhân2. | **2904** | Không có bound ±120 chỉ nhờ cùng số. |

B được kiểm soát sai số tốt hơn **nhưng vẫn phải tính SUM exact trước khi làm tròn**, nên không nhất thiết tiết kiệm compute bằng A. Nếu B dùng một SUM approximate khác rồi làm tròn, bound ±5 chỉ bao phủ **khâu rounding cuối**, phải cộng thêm bound của **khâu SUM approximate** theo quy tắc phù hợp, không giả exact.

### 5.6. Ghép nhiều giới hạn

Nếu \(A\) là phép gần đúng thứ nhất với error bound \(\varepsilon_1\) tất định và \(B\) là khâu thứ hai với bound \(\varepsilon_2\):

\[
|\hat T-T|\le\varepsilon_1+\varepsilon_2
\]

có thể suy từ bất đẳng thức tam giác **khi hai error bounds nói về cùng quantity/scale và áp dụng đúng**. Nhưng không được cộng một khoảng 95% với một khoảng 95% rồi tuyên bố coverage95% mà không xử lý joint coverage. Với nhiều sự kiện xác suất, union bound:

\[
\Pr(\text{ít nhất một bound fail})
\le\sum_i\delta_i.
\]

Muốn xác suất mọi bound cùng đúng ít nhất95%, có thể phân bổ tổng \(\sum_i\delta_i\le0,05\) cho các bước (với giả định từng guarantee hợp lệ); **không** cần giả định độc lập cho union bound, nhưng cần rõ mỗi bound và điều kiện hiệu lực.

### 5.7. Rủi ro làm tròn có hướng và bias

Golden amounts đều có chữ số cuối1, nên làm tròn nearest10 đều giảm1; tổng sai **−24**, không triệt tiêu theo ngẫu nhiên. Nếu dashboard lấy tổng từng record đã rounded, bias có thể tích lũy cùng hướng. Để giảm:

- Không mặc định rounding errors độc lập, đối xứng hoặc kỳ vọng0.
- Ghi `rounding_mode,scale,applied_before_or_after_aggregation`.
- Kiểm values ở biên `x.5`, số âm, overflow và loại currency.
- Đặt bound cho tổng số records thực đã bao phủ; không dùng `N=24` nếu query đã bỏ12 records.
- Với critical ledger reconciliation, dùng **decimal exact** và audit snapshot, không tự thay bằng per-record rounding.

## 6. Sai số lấy mẫu: thiết kế xác suất, Wilson interval và các bẫy

### 6.1. Khi nào mới có quyền diễn giải một CI?

Muốn dùng sampling để đánh giá một **population fixed** theo frequentist inference, cần:

1. **Sampling frame đầy đủ:** các canonical IDs đáng lẽ thuộc population phải được xác định.
2. **Selection design rõ:** simple random sampling without replacement (SRSWOR), stratified random, cluster sampling, PPS hoặc thiết kế khác.
3. **Inclusion probabilities \(\pi_i>0\) đã biết/ước định đúng**, weights và nonresponse xử lý.
4. **Outcome measurement đúng và ổn định** theo rule/input/reference version.
5. **Variance/interval method phù hợp** với sampling design; tính finite population correction khi có ý nghĩa.
6. **Confidence level và multiple-testing policy** được công bố trước khi chọn threshold.

Chỉ nói “lấy 10% rows”, “lấy 1000 rows đầu tiên”, “chọn mỗi record thứ hai” hoặc “dùng cùng seed” **chưa đủ**. Lấy mẫu không xác suất có thể lệch hệ thống ở những điểm có tính thời gian, tenant, source, region hoặc error pattern.

### 6.2. Ví dụ Wilson score interval cho một tỷ lệ

Để minh họa cách diễn giải CI, xét **một tình huống khác, độc lập với golden 24 events**: có **100 quan sát Bernoulli độc lập/được xem là phù hợp mô hình**, 5 quan sát FAIL. Khi dùng khoảng Wilson hai phía 95% với \(z≈1,96\):

\[
\hat p=\frac{x}{n}=\frac5{100}=0,05.
\]

\[
\begin{aligned}
D&=1+\frac{z^2}{n},\\
C&=\frac{\hat p+\frac{z^2}{2n}}{D},\\
H&=\frac{z}{D}
\sqrt{\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}},\\
\mathrm{WilsonCI}&=[C-H,\ C+H].
\end{aligned}
\]

Với \(n=100,x=5,z=1,96\):

\[
\boxed{\mathrm{WilsonCI}_{95\%}\approx[2{,}15\%,\ 11{,}18\%]}.
\]

**Đây là khoảng theo mô hình tỷ lệ cho 100 quan sát phù hợp**, không áp trực tiếp cho fixture chọn vị trí cố định 12/24, không tính source coverage và không bao gồm systematic measurement bias. Nếu lấy mẫu không hoàn lại từ population hữu hạn với sampling fraction lớn, cần phương pháp thiết kế mẫu và **finite-population correction** phù hợp, thay vì lấy Wilson binomial mặc định.

### 6.3. Không có lỗi trong sample ≠ lỗi bằng không

Với một sample SRS có \(n=100\) và \(x=0\) FAIL, điểm ước lượng0 nhưng vẫn có uncertainty. Dưới mô hình các phép thử Bernoulli độc lập, upper confidence bound một phía95% dùng phép đảo xác suất \((1-p)^{100}=0,05\):

\[
p_{\mathrm{upper}}
=1-0,05^{1/100}
\approx2{,}95\%.
\]

Đây **không** phải bound tất định; nếu source có cluster correlation, selection bias, drift hoặc manifest missing, con số có thể không áp dụng. Nó minh họa vì sao **0 observed FAIL** không tự đủ để xác nhận **0 population FAIL**.

### 6.4. Stratified estimator và trọng số

Với \(H\) strata, tổng population \(N=\sum_hN_h\), sample size \(n_h\), sample invalid rate \(\hat p_h\), estimator tỷ lệ stratified:

\[
\hat p_{\mathrm{strat}}
=\sum_{h=1}^{H}\frac{N_h}{N}\hat p_h.
\]

Nếu mỗi nhóm có population6 và lấy3 như golden:

```text
A/day08: sampled_missing=1/3
A/day09: sampled_missing=1/3
B/day08: sampled_missing=0/3
B/day09: sampled_missing=2/3
```

\[
\hat p_{\mathrm{strat}}
=\frac14\left(\frac13+\frac13+0+\frac23\right)
=\frac13.
\]

Vì các strata cùng kích thước6 và sample cùng kích thước3, estimator bằng \(4/12\). Nếu population sizes khác nhau, **không** lấy trung bình đơn giản của bốn rates mà không cân theo \(N_h/N\).

**Nhắc lại:** bảng sample được cố định theo positions, **không có bằng chứng random selection**. Công thức trên diễn tả phép weighted expansion, **không cho nó một CI hợp lệ**. Muốn suy phương sai dưới **SRSWOR trong từng stratum**, một estimator phương sai thường có dạng:

\[
\widehat{\operatorname{Var}}(\hat p_{\mathrm{strat}})
=\sum_h\left(\frac{N_h}{N}\right)^2
\left(1-\frac{n_h}{N_h}\right)
\frac{s_h^2}{n_h},
\]

trong đó \(s_h^2\) là sample variance của các chỉ báo lỗi trong stratum h; công thức cần **random selection đúng thiết kế**, đo outcome không sai và sample size đủ để ước lượng variance. Không được dùng nó để gắn một CI 95% cho bộ manifest cố định theo vị trí của bài.

### 6.5. Sampling có cụm và skew

Nếu chọn 100 records nhưng tất cả thuộc **một source partition**, outcome có thể tương quan mạnh. Xem chúng như 100 Bernoulli độc lập sẽ đánh giá thấp variance. Tương tự:

- Chỉ đọc newest partitions bỏ qua dữ liệu cũ.
- Chỉ chọn records parse được nên bỏ toàn bộ parse failures.
- Chọn một tenant lớn rồi suy cho các tenants nhỏ.
- Chọn sau filter `customer_id IS NOT NULL` rồi ước lượng missing rate.
- Source event retry được coi thành observations độc lập.
- Lấy mẫu theo ingest time mà rule quan tâm event time.

Hãy định nghĩa **strata, cluster IDs, sample frame, nonresponse, weights và correction logic**. Với nhiều chiều nguồn/tenant/ngày, dùng stratified monitoring nhưng cần kiểm effective sample size và phần còn thiếu.

### 6.6. Multiple testing và “peeking” theo thời gian

Nếu mỗi ngày kiểm 100 rules với mỗi CI hai phía 95%, xác suất **ít nhất một** interval không bao phủ đúng có thể lớn hơn5% trên tập checks. Một giới hạn dùng union bound:

\[
\Pr(\text{any false coverage across 100 intervals})
\le100\cdot0,05
\]

chỉ cho một upper bound vô dụng là5 (sau khi chặn theo xác suất≤1). Muốn **family-wise noncoverage≤5%** trong phương pháp đơn giản, có thể dành mỗi interval \(\delta=0,05/100=0,0005\) theo Bonferroni nếu assumptions của từng interval được đáp ứng. Điều này làm intervals rộng hơn. Có thể dùng phương pháp thích hợp hơn tùy dependence/mục tiêu.

Lặp lại việc nhìn sample mỗi phút rồi dừng ngay khi thấy kết quả tốt **phá repeated fixed-sample coverage thông thường** nếu không có sequential-valid inference/alpha spending. Nếu hệ thống muốn monitoring liên tục với error-control được chứng minh, cần thiết kế **anytime-valid confidence sequences** hoặc quy trình riêng; không gọi mọi rolling CI95% là bảo đảm 95% trong mọi thời điểm.

### 6.7. Wilson interval không bảo vệ khỏi measurement bias

Một sample ngẫu nhiên thật có thể vẫn bị bias nếu:

- Rule Java/SQL áp khác nhau với cùng record.
- Reference snapshot chưa complete và missing lookup bị gán FAIL.
- Source data thiếu toàn bộ một partition.
- Một nhóm consent/PII không được phép truy cập và bị im lặng bỏ khỏi frame.
- Duplicate deliveries được xem là mẫu độc lập.

Khi ấy **n tăng** và CI hẹp hơn chỉ làm một kết luận **sai** có vẻ tự tin hơn. Chất lượng frame, data lineage, sample design và measurement semantics quan trọng không kém kích thước sample.

## 7. Sketches: cái nào là ước lượng, cái nào là bộ lọc không mất match?

### 7.1. HyperLogLog (HLL) cho `COUNT(DISTINCT)`

HLL dùng hash của mỗi khóa, các registers và phép hợp sketches để ước lượng cardinality. Với phiên bản HLL tiêu chuẩn trong vùng hoạt động xấp xỉ phù hợp và hashing lý tưởng, thường gặp **relative standard error**:

\[
\operatorname{RSE}\approx\frac{1,04}{\sqrt m},
\]

trong đó \(m\) là số registers. Ví dụ \(m=1024\):

\[
\operatorname{RSE}\approx\frac{1,04}{32}
=\boxed{3,25\%}.
\]

**RSE không là bound worst-case và không có nghĩa mỗi estimate sai≤3,25%.** Nhân RSE với1,96 có thể tạo một **khoảng normal-approx heuristic** trong một số regime, nhưng không được gắn nhãn 95% guarantee nếu chưa xác nhận bias/variance, cardinality regime, hash properties và implementation.

Trong golden:

```text
COUNT(DISTINCT device_id) globally = 18 (exact)
COUNT(DISTINCT device_id) tenant A = 12
COUNT(DISTINCT device_id) tenant B = 12
12 + 12 = 24 is NOT global distinct
```

Với cardinality18 rất nhỏ, một HLL implementation có thể dùng sparse representation/linear counting corrections; công thức RSE asymptotic **không mô tả đầy đủ** small-cardinality behavior. Bài sử dụng exact count18 làm oracle; **không bịa ra một kết quả HLL cụ thể** nếu chưa chạy đúng extension/config/version.

### 7.2. Gộp sketches và khả năng phục hồi CDC

Nhiều implementation HLL hỗ trợ **merge** khi cùng:

- Hash function + canonicalization version.
- Register precision/representation và implementation compatibility.
- Scope/identity semantics và inclusion policy.

Nếu cùng device xuất hiện trên hai partitions, hợp HLL sketches xử lý trùng key theo sketch semantics tốt hơn cộng local distinct counts. Tuy nhiên HLL chuẩn **không có phép xóa một hash đơn giản** tương đương undo update; với CDC/retractions cần rebuild từ corrected state hoặc chọn cấu trúc hỗ trợ update/deletion theo contract. Không giả `HLL_after_delete=HLL_before−1`.

### 7.3. KLL, t-digest và lỗi nhầm rank với value

Quantile sketches ước lượng các phân vị của độ trễ, kích thước hoặc amount. Ví dụ:

```text
exact p99 latency         = 840 ms (nếu đã full scan)
sketch estimate p99       = 810 ms (ví dụ riêng giả định)
observed value error      = -30 ms (chỉ biết nếu có exact oracle)
```

Một guarantee dạng **rank error** \(\varepsilon n\) nói estimate có **thứ hạng** gần quantile mục tiêu trong tập đã quan sát, **không nói sai số giá trị ≤ε ms**. Nếu phân phối có bước nhảy lớn gần p99, rank error nhỏ vẫn có thể dẫn đến value error lớn. Một số KLL implementations có probabilistic rank guarantees với tham số cụ thể; một số t-digest implementations dùng empirical compression/tail heuristics. Phải đọc **contract của thư viện/version thực**, không áp chung \(\varepsilon,\delta\) cho mọi sketch.

Nếu SLA quy định “không có event nào trễ hơn 1 giây”, p99 estimate dưới1 giây **không** chứng minh không có các event >1 giây ở phần đuôi còn lại. Cần exact max/breach count hoặc một control phù hợp.

### 7.4. Bloom filter là phép lọc membership có false positives

Bloom filter có thể giúp tránh các phép join/reference lookup đắt tiền. Nếu một Bloom filter **được xây đúng, không bị stale, không mất dữ liệu và không bị xóa không an toàn** trên set \(S\):

- `not present` ⇒ khóa **không thuộc S** (tính chất không false negative trong mô hình đúng).
- `maybe present` ⇒ phải kiểm nguồn authoritative vì có thể **false positive**.

Xấp xỉ false-positive rate với \(m\) bits, \(n\) keys, \(k\) hash functions:

\[
p_{\mathrm{FP}}\approx(1-e^{-kn/m})^k.
\]

Ví dụ \(m=128,n=20,k=4\), cho xấp xỉ \(p_{\mathrm{FP}}\approx4,66\%\) dưới giả định lý tưởng. Đây là xác suất **một truy vấn về khóa không thuộc set cho “maybe”**, không phải tỉ lệ data-quality records sai và không phải bound tuyệt đối nếu filter cũ/không nhất quán.

Với reference completeness rule, nếu Bloom filter của customer snapshot chưa final, câu trả lời `not present` có thể bị sai do **bỏ key khi xây filter**, không phải false negative theo mô hình toán học. Cần snapshot/version, filter build manifest, reference coverage và fallback.

### 7.5. Count-Min Sketch và tần suất bất thường

Count-Min Sketch có thể ước lượng tần suất key trong dòng dữ liệu. Trong mô hình chuẩn nonnegative inserts và hashing thích hợp, estimate thường **không nhỏ hơn tần suất thật**, vì các collisions làm đếm **thừa**. Một dạng guarantee thường là:

\[
\hat f_x\le f_x+\varepsilon\|f\|_1
\quad\text{với xác suất ít nhất }1-\delta,
\]

theo cách cấu hình width/depth/hash phù hợp. Điều này **không** chứng minh `\hat f_x=f_x`, cũng không áp nguyên trạng khi dùng negative updates, floating counts hoặc hash implementation không thỏa giả định.

Đối với DATA_QUALITY, sketch có thể phát hiện hot keys/duplicate spikes để **ưu tiên điều tra**, nhưng không nên thay bảng exact key→event IDs để kết luận một order thật sự được nhân bản.

### 7.6. Bảng chọn phương pháp và báo cáo đúng loại sai số

| Kỹ thuật | Mục tiêu | Sai số/uncertainty phải công bố | Điều không được tuyên bố |
|---|---|---|---|
| Per-record rounding | Giảm precision/storage | Bound tuyệt đối theo unit × count, rounding mode. | Là CI thống kê hoặc tự bảo toàn SUM exact. |
| Probability sample | Ước lượng tỷ lệ hoặc totals | Design, weights, SE/CI, n, N, nonresponse/bias. | 0 sample errors ⇒ 0 population errors. |
| Fixed positional subset | Fast deterministic profiling | Observed estimate và bound partial-identification nếu N biết. | Có CI95% nếu không có probability design. |
| HLL | Approx global distinct | Register precision, hash/version, RSE/bias/regime. | RSE là worst-case guarantee. |
| Quantile sketch | Approx p95/p99 | Rank/value error definition, algorithm/version, confidence nếu có. | Rank ε ⇒ giá trị cách đúng ε ms. |
| Bloom filter | Giảm lookup, negative membership test | FP model, set snapshot completeness/version. | “Maybe present” là match đã xác nhận. |
| Count-Min | Approx frequency/hot keys | ε/δ conditions, positive update and hash assumptions. | Đếm chính xác business duplicates. |

Khi đổi algorithm/library version, phải lưu `sketch_version/hash_seed/precision/compression` và chạy calibration trên data distributions/tenants có thật. Không ghép sketches khác incompatibility rồi chỉ dùng output estimate để kết luận PASS.

## 8. PostgreSQL: full-scan oracle, sample estimator và bound tất định

### 8.1. Truy vấn tự chứa, không tạo bảng

Đoạn SQL sau chỉ dùng PostgreSQL `generate_series` và các CTE `VALUES`. Nó dựng đúng 24 logical events, 4 receipts gửi lại, identity check, một bảng mẫu 12 IDs được khai báo độc lập, rồi trả các phép tính có thể so sánh. **Không** chạy trực tiếp trên dữ liệu production.

```sql
WITH
source_rows AS (
    SELECT generate_series(1,24)::integer AS i
),
events AS (
    SELECT
        i,
        'E'||LPAD(i::text,2,'0') AS event_id,
        'v1'::text AS event_version,
        CASE WHEN i<=12 THEN 'A'::text
             ELSE 'B'::text END AS tenant_id,
        CASE WHEN (i-1)%12<6
             THEN DATE '2026-12-08'
             ELSE DATE '2026-12-09' END AS business_day,
        ((i-1)%6)+1 AS position_in_stratum,
        CASE WHEN i IN (1,9,12,19,23,24)
             THEN NULL::text
             ELSE 'C-'||LPAD(i::text,2,'0')
        END AS customer_id,
        'D'||LPAD((((i-1)%18)+1)::text,2,'0')
            AS device_id,
        (10*i+1)::numeric AS amount
    FROM source_rows
),
receipts AS (
    SELECT
        'original-'||event_id AS receipt_id,
        e.*
    FROM events AS e

    UNION ALL

    SELECT
        'redelivery-'||event_id AS receipt_id,
        e.*
    FROM events AS e
    WHERE i IN (3,9,19,24)
),
identity_profile AS (
    SELECT
      event_id,
      COUNT(*) AS physical_n,
      COUNT(DISTINCT ROW(
        event_version,tenant_id,business_day,
        customer_id,device_id,amount
      )) AS payload_variant_n
    FROM receipts
    GROUP BY event_id
),
canonical AS (
    SELECT DISTINCT ON (r.event_id) r.*
    FROM receipts AS r
    JOIN identity_profile AS p USING(event_id)
    WHERE p.payload_variant_n=1
    ORDER BY r.event_id,r.receipt_id
),
sample_manifest(event_id) AS (
    VALUES
      ('E01'::text),('E03'),('E05'),
      ('E07'),('E09'),('E11'),
      ('E13'),('E15'),('E17'),
      ('E19'),('E21'),('E23')
),
sampled AS (
    SELECT c.*
    FROM canonical AS c
    JOIN sample_manifest AS s USING(event_id)
),
expected_source(event_id) AS (
    SELECT 'E'||LPAD(i::text,2,'0')
    FROM generate_series(1,24) AS gs(i)
),
presence AS (
    SELECT
      COUNT(*)::bigint AS expected_n,
      COUNT(c.event_id)::bigint AS observed_n,
      COUNT(*) FILTER (
        WHERE c.event_id IS NULL
      )::bigint AS source_missing_n
    FROM expected_source AS x
    LEFT JOIN canonical AS c USING(event_id)
),
exact AS (
    SELECT
      COUNT(*)::bigint AS exact_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS exact_missing,
      COUNT(DISTINCT device_id)::bigint
        AS exact_distinct_devices,
      COUNT(DISTINCT (tenant_id,device_id))::bigint
        AS exact_distinct_tenant_device_pairs,
      COALESCE(SUM(amount),0::numeric)
        AS exact_amount_sum,
      COALESCE(
        SUM(ROUND(amount/10::numeric)*10),
        0::numeric
      ) AS rounded_per_record_sum
    FROM canonical
),
sample_stats AS (
    SELECT
      COUNT(*)::bigint AS sample_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS sample_missing,
      COALESCE(SUM(amount),0::numeric)
        AS sample_amount_sum,
      STRING_AGG(event_id,',' ORDER BY event_id)
        AS sample_ids
    FROM sampled
),
raw_stats AS (
    SELECT
      COUNT(*)::bigint AS raw_receipts_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS raw_missing_receipts,
      COALESCE(SUM(amount),0::numeric)
        AS raw_amount_sum
    FROM receipts
),
delivery_stats AS (
    SELECT
      COALESCE(
        SUM(physical_n-1)
          FILTER (WHERE payload_variant_n=1),
        0::numeric
      ) AS verified_retry_surplus,
      COUNT(*) FILTER (
        WHERE payload_variant_n>1
      )::bigint AS identity_conflicts
    FROM identity_profile
)
SELECT
    r.raw_receipts_n,
    p.expected_n,p.observed_n,p.source_missing_n,
    d.verified_retry_surplus,d.identity_conflicts,
    e.exact_n,e.exact_missing,
    e.exact_distinct_devices,
    e.exact_distinct_tenant_device_pairs,
    e.exact_amount_sum,e.rounded_per_record_sum,
    e.rounded_per_record_sum-e.exact_amount_sum
        AS observed_rounding_delta,
    5*e.exact_n AS deterministic_rounding_bound,
    r.raw_missing_receipts,r.raw_amount_sum,
    s.sample_n,s.sample_missing,s.sample_amount_sum,
    s.sample_ids,
    2*s.sample_missing AS estimated_missing_count,
    2*s.sample_amount_sum AS estimated_amount_total,
    2*s.sample_amount_sum-e.exact_amount_sum
        AS sample_total_observed_delta,
    CASE WHEN e.exact_n=0 THEN NULL::numeric
         ELSE e.exact_missing::numeric/e.exact_n
    END AS exact_missing_rate,
    CASE WHEN s.sample_n=0 THEN NULL::numeric
         ELSE s.sample_missing::numeric/s.sample_n
    END AS sample_missing_rate,
    CASE WHEN e.exact_n=0 OR s.sample_n=0
         THEN NULL::numeric
         ELSE
           s.sample_missing::numeric/s.sample_n
           -e.exact_missing::numeric/e.exact_n
    END AS observed_rate_error,
    s.sample_missing AS guaranteed_min_missing,
    s.sample_missing+(e.exact_n-s.sample_n)
        AS guaranteed_max_missing
FROM exact AS e
CROSS JOIN sample_stats AS s
CROSS JOIN raw_stats AS r
CROSS JOIN delivery_stats AS d
CROSS JOIN presence AS p;
```

### 8.2. Kết quả kỳ vọng của SQL

Các fields chính của **một result row**:

```text
raw_receipts_n                       = 28
expected_n                          = 24
observed_n                          = 24
source_missing_n                    = 0
verified_retry_surplus              = 4
identity_conflicts                  = 0

exact_n                             = 24
exact_missing                       = 6
exact_missing_rate                  = 0.25
exact_distinct_devices              = 18
exact_distinct_tenant_device_pairs  = 24
exact_amount_sum                    = 3024

rounded_per_record_sum              = 3000
observed_rounding_delta             = -24
deterministic_rounding_bound        = 120

raw_missing_receipts                = 9
raw_amount_sum                      = 3578

sample_n                            = 12
sample_missing                      = 4
sample_amount_sum                   = 1452
estimated_missing_count             = 8
estimated_amount_total              = 2904
sample_total_observed_delta         = -120
sample_missing_rate                 = 0.333333333333...
observed_rate_error                 = +0.083333333333...
guaranteed_min_missing              = 4
guaranteed_max_missing              = 16
```

**Vì sao raw missing=9?** Sáu original events missing customer, thêm redeliveries của ba missing events E09, E19, E24 ⇒ chín physical receipts mang NULL. Redelivery thứ tư E03 không missing. **Vì sao raw SUM=3578?** Source exact3024 cộng các retry amounts \(31+91+191+241=554\), tổng3578. Raw receipt rate `9/28≈32,14%` **không** là logical event missing rate `6/24=25%`.

Trong `expected_source`, danh sách ID cũng được sinh bằng `generate_series` **để ví dụ tự chứa**. Production phải lấy source manifest từ **nguồn có thẩm quyền độc lập**, không tự tạo “expected events” từ những rows quan sát được rồi tuyên bố source completeness100%.

### 8.3. SQL kiểm đúng mỗi stratum và sample selection

Đoạn độc lập sau sinh cùng 24 events và đánh dấu sample positions, trả mỗi stratum một dòng; nó không phụ thuộc CTE của truy vấn trước:

```sql
WITH events AS (
    SELECT
      i,
      CASE WHEN i<=12 THEN 'A' ELSE 'B' END
        AS tenant_id,
      CASE WHEN (i-1)%12<6
           THEN DATE '2026-12-08'
           ELSE DATE '2026-12-09'
      END AS business_day,
      ((i-1)%6)+1 AS position_in_stratum,
      (i IN (1,9,12,19,23,24)) AS is_missing,
      (((i-1)%6)+1 IN (1,3,5)) AS in_sample
    FROM generate_series(1,24) AS gs(i)
)
SELECT
  tenant_id,business_day,
  COUNT(*) AS population_n,
  COUNT(*) FILTER (WHERE is_missing) AS exact_missing,
  COUNT(*) FILTER (WHERE in_sample) AS sample_n,
  COUNT(*) FILTER (WHERE in_sample AND is_missing)
    AS sample_missing,
  STRING_AGG(
    'E'||LPAD(i::text,2,'0'),','
    ORDER BY i
  ) FILTER (WHERE in_sample) AS sample_ids
FROM events
GROUP BY tenant_id,business_day
ORDER BY tenant_id,business_day;
```

| Tenant/day | Population | Exact missing | Sample | Sample missing |
|---|---:|---:|---:|---:|
| A/08 | 6 | 1 | 3 | 1 |
| A/09 | 6 | 2 | 3 | 1 |
| B/08 | 6 | 0 | 3 | 0 |
| B/09 | 6 | 3 | 3 | 2 |

### 8.4. SQL để công bố tỷ lệ và bounds rõ nhãn

Đừng xuất một cột đơn tên `accuracy=0.95`. Với giá trị `sample_missing=4,sample_n=12,expected_n=24` có thể ghi:

```sql
WITH input AS (
    SELECT
      24::numeric AS expected_n,
      12::numeric AS assessed_n,
      4::numeric AS observed_missing_n
)
SELECT
  'FIXED_POSITION_SAMPLE_DEMO'::text AS method,
  'DETERMINISTIC_PARTIAL_IDENTIFICATION'::text
    AS uncertainty_kind,
  observed_missing_n/NULLIF(assessed_n,0)
    AS descriptive_sample_rate,
  observed_missing_n/NULLIF(expected_n,0)
    AS lower_missing_rate,
  (observed_missing_n+expected_n-assessed_n)
    /NULLIF(expected_n,0)
    AS upper_missing_rate,
  'NONE'::text AS confidence_level,
  CASE
    WHEN observed_missing_n/NULLIF(expected_n,0)>0.10
      THEN 'PROVEN_FAIL_THRESHOLD_10_PERCENT'
    WHEN (observed_missing_n+expected_n-assessed_n)
         /NULLIF(expected_n,0)<=0.10
      THEN 'PROVEN_PASS_THRESHOLD_10_PERCENT'
    ELSE 'INCONCLUSIVE_EXACT_REQUIRED'
  END AS gate_for_max_10pct
FROM input;
```

Với fixture, **gate max10%** có kết quả `PROVEN_FAIL_THRESHOLD_10_PERCENT` vì lower bound16,67% đã vượt10%. **Không** gọi quyết định này “approximate FAIL 95%” vì lập luận dùng bằng chứng lỗi đã thấy và bound tất định, không dùng một CI.

Để kiểm max30%, thay `0.10` bằng `0.30` trong hai điều kiện; interval cắt30% nên `INCONCLUSIVE_EXACT_REQUIRED`, ngay cả khi exact truth của fixture là25% và một full scan sau đó có thể quyết định PASS.

### 8.5. SQL cho sketch cần extension tương thích

PostgreSQL **không mặc định có một chuẩn universal tên `APPROX_COUNT_DISTINCT`** trên mọi installation/version. Một engine khác hoặc một extension được cài đặt có thể cung cấp HLL/KLL, nhưng API, precision, merge semantics và error contract khác nhau. Trước khi dùng cần xác minh:

```text
database/engine version
installed sketch library/extension
hash/canonicalization version
precision/register_count or compression parameter
small-cardinality correction
merge compatibility
delete/update/replay support
calibration evidence and actual error on exact test sets
```

Trong bài này, `COUNT(DISTINCT device_id)=18` là **oracle chính xác** và HLL được giải thích bằng công thức/phương pháp. Không cài extension hoặc tạo sketch giả rồi tuyên bố đã kiểm mức sai số thực tế.

### 8.6. Sự thật chính xác không phải lúc nào cũng sẵn trong production

`exact_missing=6` và `exact_sum=3024` chỉ biết vì fixture nhỏ nên ta có thể full-scan. Với production:

- Chạy exact oracle trên **canary subset/periodic audit windows** để calibration.
- Nếu không có exact truth, báo **estimate + uncertainty** chứ không tính observed error.
- Cần source coverage/manifest để xác định population trước khi ước lượng.
- Nếu estimator không có guarantee trên workload (nonprobability sample, sketch incompatible, source bias), ghi `UNCERTAINTY_NOT_QUANTIFIABLE` và không bịa upper/lower confidence.

**Một câu SQL hoàn tất không có nghĩa data-quality evaluation đủ bao phủ**, và việc SQL trả exact count trên **những rows còn tồn tại** không có nghĩa nó kiểm được các events mất khỏi nguồn.

## 9. Java 17: mô phỏng exact oracle, ước lượng, error bounds và phép kiểm độc lập

### 9.1. Mô hình Java giữ grain đúng

Một ứng dụng Java 17 có thể chạy hai luồng:

- **Exact path:** canonicalize 28 receipts →24 logical events → đếm NULL, distinct, amount, per-record quantization.
- **Approx path:** chọn 12 IDs theo sample manifest cố định → tính sample missing/amount → expansion factor2 và deterministic partial bounds.

Java không giả “sample ngẫu nhiên” từ một `Set.of`. Muốn interval thống kê, ứng dụng phải sử dụng **sampling design được phê duyệt** và metadata xác suất chọn; ở đây chỉ bổ sung hàm **Wilson cho ví dụ độc lập n100,x5** để người học phân biệt loại kết quả.

### 9.2. Một file `ApproximationDisclosureDemo.java`

Mã sau chạy bằng **JDK 17 thuần**, không cần database, JSON library, network hay dữ liệu thật. Nó không ghi kết quả chất lượng ra ngoài và không phát hành dữ liệu.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ApproximationDisclosureDemo {
    private static final Set<Integer> MISSING_ORDINALS =
        Set.of(1,9,12,19,23,24);
    private static final Set<Integer> SAMPLE_ORDINALS =
        Set.of(1,3,5,7,9,11,13,15,17,19,21,23);

    record Event(
        int ordinal,
        String eventId,
        String eventVersion,
        String tenant,
        LocalDate businessDay,
        String customerId,
        String deviceId,
        BigDecimal amount
    ) {}

    record Receipt(String receiptId, Event payload) {}

    record Canonical(
        Map<String,Event> events,
        int verifiedRedeliveries
    ) {}

    record Metrics(
        int assessed,
        int missing,
        BigDecimal amountSum,
        BigDecimal roundedAmountSum,
        Set<String> distinctDevices,
        Set<String> distinctTenantDevicePairs,
        Set<String> eventIds
    ) {}

    record WilsonInterval(double lower, double upper) {}

    private ApproximationDisclosureDemo() {}

    static List<Receipt> goldenReceipts() {
        List<Receipt> result=new ArrayList<>();
        Map<Integer,Event> byOrdinal=new HashMap<>();
        for (int i=1;i<=24;i++) {
            String eventId=String.format(
                Locale.ROOT,"E%02d",i);
            String deviceId=String.format(
                Locale.ROOT,"D%02d",((i-1)%18)+1);
            String tenant=(i<=12) ? "A" : "B";
            LocalDate day=LocalDate.parse(
                ((i-1)%12<6)
                    ? "2026-12-08"
                    : "2026-12-09");
            String customer=MISSING_ORDINALS.contains(i)
                ? null : String.format(
                    Locale.ROOT,"C-%02d",i);
            Event event=new Event(
                i,eventId,"v1",tenant,day,customer,
                deviceId,BigDecimal.valueOf(10L*i+1));
            byOrdinal.put(i,event);
            result.add(new Receipt(
                "original-"+eventId,event));
        }
        for (int i : List.of(3,9,19,24)) {
            Event e=byOrdinal.get(i);
            result.add(new Receipt(
                "redelivery-"+e.eventId(),e));
        }
        return List.copyOf(result);
    }

    static Canonical canonicalize(List<Receipt> receipts) {
        Map<String,Event> byLogicalId=new LinkedHashMap<>();
        Set<String> physicalReceiptIds=new HashSet<>();
        int exactRetries=0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!physicalReceiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_PHYSICAL_RECEIPT_ID");
            }
            Event e=Objects.requireNonNull(receipt.payload());
            Objects.requireNonNull(e.eventId());
            Objects.requireNonNull(e.eventVersion());
            Objects.requireNonNull(e.tenant());
            Objects.requireNonNull(e.businessDay());
            Objects.requireNonNull(e.amount());

            // Chỉ hợp lệ vì fixture đảm bảo global eventId.
            // Production: source + tenant + eventId + version.
            String key=e.eventId()+"|"+e.eventVersion();
            Event previous=byLogicalId.putIfAbsent(key,e);
            if (previous!=null) {
                if (!previous.equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: "+key);
                }
                exactRetries++;
            }
        }
        return new Canonical(
            Map.copyOf(byLogicalId),exactRetries);
    }

    static String stratum(Event e) {
        return e.tenant()+"/"+e.businessDay();
    }

    static Metrics summarize(Collection<Event> events) {
        int n=0,missing=0;
        BigDecimal total=BigDecimal.ZERO;
        BigDecimal rounded=BigDecimal.ZERO;
        Set<String> devices=new HashSet<>();
        Set<String> scopedDevices=new HashSet<>();
        Set<String> eventIds=new HashSet<>();
        for (Event e : events) {
            n++;
            if (e.customerId()==null) missing++;
            total=total.add(e.amount());
            rounded=rounded.add(
                e.amount().setScale(-1,RoundingMode.HALF_UP));
            devices.add(e.deviceId());
            scopedDevices.add(e.tenant()+"|"+e.deviceId());
            if (!eventIds.add(e.eventId())) {
                throw new IllegalStateException(
                    "DUPLICATE_CANONICAL_EVENT");
            }
        }
        return new Metrics(
            n,missing,total,rounded,
            Set.copyOf(devices),
            Set.copyOf(scopedDevices),
            Set.copyOf(eventIds));
    }

    static WilsonInterval wilson(
        int successes,int n,double z
    ) {
        if (n<=0 || successes<0 || successes>n
            || !Double.isFinite(z) || z<=0) {
            throw new IllegalArgumentException(
                "BAD_WILSON_PARAMETERS");
        }
        double phat=(double)successes/n;
        double z2=z*z;
        double denominator=1.0+z2/n;
        double center=(phat+z2/(2.0*n))/denominator;
        double halfWidth=(z/denominator)*Math.sqrt(
            phat*(1.0-phat)/n
            +z2/(4.0*n*n));
        return new WilsonInterval(
            Math.max(0.0,center-halfWidth),
            Math.min(1.0,center+halfWidth));
    }

    static void require(boolean ok,String label) {
        if (!ok) throw new IllegalStateException(label);
    }

    static void sameAmount(
        BigDecimal amount,String expected
    ) {
        require(amount.compareTo(
            new BigDecimal(expected))==0,
            "AMOUNT_MISMATCH_EXPECTED_"+expected);
    }

    static void conflictNegativeTest(
        List<Receipt> receipts,Collection<Event> canonical
    ) {
        Event original=canonical.stream()
            .filter(e -> e.eventId().equals("E03"))
            .findFirst().orElseThrow();
        Event conflicting=new Event(
            original.ordinal(),original.eventId(),
            original.eventVersion(),original.tenant(),
            original.businessDay(),original.customerId(),
            original.deviceId(),BigDecimal.valueOf(999));
        List<Receipt> withConflict=new ArrayList<>(receipts);
        withConflict.add(new Receipt(
            "tampered-E03",conflicting));
        boolean caught=false;
        try {
            canonicalize(withConflict);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "IDENTITY_PAYLOAD_CONFLICT");
        }
        require(caught,"CONFLICT_MUST_NOT_BE_DEDUPED");
    }

    public static void main(String[] args) {
        List<Receipt> receipts=goldenReceipts();
        Canonical canonical=canonicalize(receipts);
        Collection<Event> current=canonical.events().values();

        // "Manifest" giả độc lập về mặt kiểm soát ID set.
        Set<String> expectedIds=new HashSet<>();
        for (int i=1;i<=24;i++) {
            expectedIds.add(String.format(
                Locale.ROOT,"E%02d",i));
        }

        Metrics exact=summarize(current);
        require(receipts.size()==28,"PHYSICAL_COUNT");
        require(canonical.verifiedRedeliveries()==4,
            "RETRY_COUNT");
        require(exact.assessed()==24,"CANONICAL_COUNT");
        require(exact.eventIds().equals(expectedIds),
            "SOURCE_MANIFEST_MISMATCH");
        require(exact.missing()==6,"EXACT_MISSING");
        require(exact.distinctDevices().size()==18,
            "GLOBAL_DISTINCT");
        require(exact.distinctTenantDevicePairs().size()==24,
            "TENANT_DEVICE_DISTINCT");
        sameAmount(exact.amountSum(),"3024");
        sameAmount(exact.roundedAmountSum(),"3000");

        List<Event> sample=new ArrayList<>();
        Map<String,Integer> populationPerStratum=new HashMap<>();
        Map<String,Integer> sampledPerStratum=new HashMap<>();
        Map<String,Integer> missingSamplePerStratum=new HashMap<>();
        for (Event e : current) {
            String group=stratum(e);
            populationPerStratum.merge(
                group,1,Integer::sum);
            if (SAMPLE_ORDINALS.contains(e.ordinal())) {
                sample.add(e);
                sampledPerStratum.merge(
                    group,1,Integer::sum);
                if (e.customerId()==null) {
                    missingSamplePerStratum.merge(
                        group,1,Integer::sum);
                }
            }
        }
        require(populationPerStratum.equals(Map.of(
            "A/2026-12-08",6,"A/2026-12-09",6,
            "B/2026-12-08",6,"B/2026-12-09",6)),
            "STRATUM_COUNTS");
        require(sampledPerStratum.equals(Map.of(
            "A/2026-12-08",3,"A/2026-12-09",3,
            "B/2026-12-08",3,"B/2026-12-09",3)),
            "SAMPLE_STRATUM_COUNTS");
        require(missingSamplePerStratum.equals(Map.of(
            "A/2026-12-08",1,
            "A/2026-12-09",1,
            "B/2026-12-09",2)),
            "SAMPLE_MISSING_BY_STRATUM");

        Metrics sampled=summarize(sample);
        require(sampled.assessed()==12,"SAMPLE_COUNT");
        require(sampled.missing()==4,"SAMPLE_MISSING");
        sameAmount(sampled.amountSum(),"1452");

        int expansionFactor=exact.assessed()/sampled.assessed();
        int estimatedMissing=expansionFactor*sampled.missing();
        BigDecimal estimatedTotal=sampled.amountSum()
            .multiply(BigDecimal.valueOf(expansionFactor));
        require(expansionFactor==2,"EXPANSION_FACTOR");
        require(estimatedMissing==8,"ESTIMATED_MISSING");
        sameAmount(estimatedTotal,"2904");

        int notAssessed=exact.assessed()-sampled.assessed();
        int minMissing=sampled.missing();
        int maxMissing=sampled.missing()+notAssessed;
        require(minMissing==4 && maxMissing==16,
            "DETERMINISTIC_PARTIAL_BOUNDS");
        require(minMissing>0.10*exact.assessed(),
            "MAX_10PCT_PROVEN_FAIL");
        require(
            minMissing<=0.30*exact.assessed()
            && maxMissing>0.30*exact.assessed(),
            "MAX_30PCT_INCONCLUSIVE");

        BigDecimal roundingBound=BigDecimal.valueOf(
            5L*exact.assessed());
        BigDecimal observedRoundingError=
            exact.roundedAmountSum().subtract(
                exact.amountSum()).abs();
        require(roundingBound.compareTo(
            BigDecimal.valueOf(120))==0,
            "ROUNDING_BOUND");
        require(observedRoundingError.compareTo(
            roundingBound)<=0,
            "ROUNDING_BOUND_BREACH");
        sameAmount(observedRoundingError,"24");

        int rawMissing=0;
        BigDecimal rawAmount=BigDecimal.ZERO;
        for (Receipt receipt : receipts) {
            if (receipt.payload().customerId()==null) {
                rawMissing++;
            }
            rawAmount=rawAmount.add(receipt.payload().amount());
        }
        require(rawMissing==9,"RAW_MISSING");
        sameAmount(rawAmount,"3578");

        WilsonInterval ci=wilson(5,100,1.96);
        require(ci.lower()>0.021 && ci.lower()<0.022,
            "WILSON_LOWER");
        require(ci.upper()>0.111 && ci.upper()<0.113,
            "WILSON_UPPER");

        conflictNegativeTest(receipts,current);

        System.out.println(
            "EXACT receipts=28, canonical=24, retries=4,"
            +" missing=6, distinct_devices=18,"
            +" distinct_tenant_devices=24, amount=3024");
        System.out.println(
            "SAMPLE n=12 missing=4 amount=1452,"
            +" expanded_missing=8 expanded_amount=2904");
        System.out.println(
            "PARTIAL_BOUND missing_count=[4,16],"
            +" missing_rate=[16.67%,66.67%]");
        System.out.println(
            "ROUNDING sum_per_record=3000,"
            +" actual_abs_error=24, guaranteed_abs_bound=120");
        System.out.println(
            "RAW receipt_missing=9 receipt_amount=3578");
        System.out.printf(
            Locale.ROOT,
            "WILSON_EXAMPLE n=100 x=5 interval95=[%.2f%%,%.2f%%]%n",
            100.0*ci.lower(),100.0*ci.upper());
        System.out.println(
            "PASS: exact oracle, sample manifest,"
            +" bound disclosure, identity conflict negative test");
    }
}
```

### 9.3. Expected output của Java

Khi có JDK 17, lưu thành `ApproximationDisclosureDemo.java` rồi chạy:

```text
javac ApproximationDisclosureDemo.java
java ApproximationDisclosureDemo
```

Kết quả **dự kiến suy từ code và fixture**, không phải xác nhận đã compile/run trong lúc biên soạn:

```text
EXACT receipts=28, canonical=24, retries=4, missing=6, distinct_devices=18, distinct_tenant_devices=24, amount=3024
SAMPLE n=12 missing=4 amount=1452, expanded_missing=8 expanded_amount=2904
PARTIAL_BOUND missing_count=[4,16], missing_rate=[16.67%,66.67%]
ROUNDING sum_per_record=3000, actual_abs_error=24, guaranteed_abs_bound=120
RAW receipt_missing=9 receipt_amount=3578
WILSON_EXAMPLE n=100 x=5 interval95=[2.15%,11.18%]
PASS: exact oracle, sample manifest, bound disclosure, identity conflict negative test
```

Hàm `wilson` chỉ chạy **minh họa mô hình thống kê n100,x5**. Nó **không** được gọi trên sample positions 1/3/5 của fixture 24 records để công bố CI95%. Các numbers `raw_missing9` và `raw_amount3578` cho thấy physical deliveries không thay được canonical event population.

### 9.4. Các giả định và giới hạn Java example

| Chủ đề | Trong demo | Sản xuất cần bổ sung |
|---|---|---|
| Identity | Global eventId/v1 của fixture. | Source/tenant/eventId/version, CDC LSN, revision semantics. |
| Payload equality | Java `record.equals` trên typed values. | Raw/canonical digest, schema, byte-level/semantic versioning. |
| Sample selection | Hardcoded 12 ordinal IDs. | Probability design nếu muốn statistical CI, seed/selection log/inclusion weights. |
| Quantization | BigDecimal HALF_UP to nearest10. | Currency scale/units, numeric overflow checks, algorithm version. |
| Distinct | Exact Set trên 24 events. | Sketch compatibility, calibration, memory budget và corrections. |
| Manifest | E01..E24 sinh trong fixture. | Source-authoritative manifest độc lập, cutoffs/partition completion. |
| CI | Wilson n100,x5 ví dụ riêng. | Sample-design variance, FPC, clustering, multiple testing. |
| Release gate | Hai so sánh bound với ngưỡng. | Signed policy, permission/risk, fallback full scan, audit runtime. |

**Khi đổi sample selection, expected oracle cũng phải được duyệt lại theo test design**; không sửa expected để khớp bug. Ở production, không in raw customer IDs hoặc sensitive records lên console chỉ để debug approximate metrics.

### 9.5. Negative tests bắt buộc

1. Thêm cùng `E03/v1` nhưng amount999: canonicalizer phải báo **IDENTITY_PAYLOAD_CONFLICT**, không tính là một duplicate hợp lệ.
2. Bỏ E24 khỏi source nhưng manifest vẫn mong E24: **source presence=23/24**, không được tự báo full coverage.
3. Thêm exact retry của E01: physical receipt tăng, canonical missing count và total không đổi.
4. Thay sample positions thành `2,4,6` nhưng giữ expected estimate cũ: regression oracle phải phát hiện khác.
5. Dùng raw receipts để tính missing rate: ra `9/28≈32,14%`, không bằng6/24.
6. Gộp exact distinct từng tenant bằng SUM: ra24 thay vì global18.
7. Thay `amount` bằng giá trị có phần thập phân/biên rounding hoặc số âm: phải kiểm bound, scale, units và rounding mode.
8. Tính Wilson trên một sample không xác suất: **không công bố** là có coverage95%, dù hàm trả ra hai số.
9. Làm cho reference/source manifest unavailable: chuyển metric sang `NOT_EVALUATED/UNKNOWN`, không gán PASS vì sketch nhỏ.
10. Thử production event revisions/deletes: current canonical state và sketch state phải version-aware, không tính cả old/new records.

### 9.6. Parity giữa SQL và Java cần so theo exact identity

Hai implementation phải có:

```text
canonical_event_ids             = exactly E01..E24
source_expected_ids             = exactly E01..E24
physical_receipts              = 28
verified_retries               = 4
identity_conflicts             = 0
exact_missing_n                = 6
sample_event_ids               = exactly 12 listed IDs
sample_missing_n               = 4
sample_amount_sum              = 1452
exact_amount_sum               = 3024
per_record_rounded_sum         = 3000
deterministic_partial_bounds   = [4,16] / 24
rounding_absolute_bound        = 120
global_device_distinct         = 18
tenant_device_pair_distinct    = 24
```

**Đừng chỉ so “24 events, 6 NULL”**: một implementation có thể bỏ lỗi E01 rồi tạo lỗi E02 mà vẫn đếm6. Quality parity cần **record IDs, reasons, amounts, versions, sample manifest và evidence** nếu dùng để quyết định release.

## 10. Công bố bất định và thiết kế quality gate theo ngưỡng

### 10.1. Không để một “estimated value” trông giống exact result

Một dashboard tốt không nên chỉ hiện:

```text
Customer completeness: 66.67%  [GREEN?]
```

Nếu 66,67% là \(1-\hat p\) từ sample vị trí cố định, con số ấy **không phải completeness exact**. Người nhận cần biết:

- Population grain: **logical event**, không phải physical receipt.
- Snapshot và expected manifest: đủ24 events, cutoff nào.
- Đã kiểm bao nhiêu: 12/24, **rule evaluation coverage=50%**.
- Phương pháp: fixed positions 1,3,5 mỗi stratum (không random trong fixture).
- Ước lượng missing rate: **33,33%**, không tự có CI.
- Bound tất định cho missing rate: **16,67%–66,67%**.
- Rule policy threshold và quyết định: dưới30% ⇒ **INCONCLUSIVE/HOLD**.
- Ngày, tenant, rule version, owner và lý do cần full evaluation.

**Không** gắn màu xanh cho điểm ước lượng chỉ vì thuật toán trả về số.

### 10.2. Bốn trạng thái ra quyết định có ý nghĩa khác nhau

| Trạng thái | Điều kiện | Tác động |
|---|---|---|
| **PROVEN_FAIL** | Bound lower vượt ngưỡng trên (hoặc có ít nhất một FAIL với zero-tolerance rule), dữ liệu/identity được xác minh. | Báo FAIL có chứng cứ; không cần giả CI. |
| **PROVEN_PASS_BY_BOUND** | Bound upper nằm hoàn toàn trong vùng được phép, **và policy cho phép bound-based proof** cho rule đó. | Có thể chấp thuận theo mức độ đảm bảo đã công bố; không tự gọi full evaluation. |
| **STATISTICAL_DECISION_WITH_RISK** | Khoảng thống kê hợp lệ và nằm trong/ngoài ngưỡng theo chính sách alpha, mẫu đủ chất lượng. | Quyết định có xác suất rủi ro đã công bố; không dùng nếu CRITICAL yêu cầu exact. |
| **INCONCLUSIVE / HOLD** | Bounds cắt ngưỡng, giả định bị phá, source incomplete, sketch chưa hiệu chuẩn hoặc thiếu evidence. | Kiểm thêm, full scan hoặc owner review. |

**NOT_EVALUATED** là trạng thái **không đủ dữ liệu để đánh giá** (ví dụ source/reference không sẵn), không nên lẫn với **INCONCLUSIVE do uncertainty** sau khi đã đánh giá một sample hợp lệ. Một rule có thể có `assessed_n=12` cùng `unassessed_n=12` và decision HOLD; một source snapshot hoàn toàn chưa tới có thể `assessed_n=0,source_presence=UNKNOWN`.

### 10.3. Minh họa quyết định với threshold chính xác

Giả sử rule định nghĩa `missing_customer_rate <= τ` (dấu bằng có ý nghĩa). Với interval tất định `[16,67%;66,67%]` của fixture:

| Ngưỡng tối đa τ | So bounds | Quyết định trong logic bound |
|---|---|---|
| **10%** | Lower16,67% >10%. | **PROVEN_FAIL**. |
| **30%** | Lower≤30% nhưng upper>30%. | **INCONCLUSIVE_EXACT_REQUIRED**. |
| **70%** | Upper66,67% ≤70%. | **PROVEN_PASS_BY_BOUND**, *chỉ nếu policy cho phép khi coverage50%*. |

Với rule **CRITICAL yêu cầu mọi logical record phải được đánh giá**, ngay cả bound upper≤70% chưa đủ mở gate vì **evaluation coverage chỉ50%**. Decision cuối vẫn **HOLD_EVALUATION_INCOMPLETE**. Đây là hai điều kiện riêng: **logical predicate được chứng minh** và **evaluation obligation đã hoàn thành**.

### 10.4. Minh họa quyết định thống kê từ Wilson

Trong ví dụ **khác** có \(n=100,x=5\) SRS/binomial model, Wilson95%≈`[2,15%;11,18%]`. Với threshold maximum10%:

- Điểm estimate5% có vẻ PASS.
- Upper11,18% vượt10%.
- Lower2,15% nhỏ hơn10%.
- **Không thể đưa quyết định một phía “an toàn dưới10%” ở mức bảo đảm yêu cầu chỉ từ khoảng hai phía đó**; ghi `INCONCLUSIVE_STATISTICAL` và tăng sample hoặc full evaluation.

Với τ=12%, upper11,18%≤12%, có thể đưa **statistical PASS với rủi ro/điều kiện đã chấp thuận**, nhưng **không được ghi exact PASS**. Với τ=1%, lower2,15%>1%, có thể đưa **statistical FAIL** theo confidence/test policy, không gọi nó bound tất định.

Phải công bố **sidedness** và test procedure: dùng hai phía95% trong ví dụ là một lựa chọn thận trọng; một khoảng một phía95% có endpoints khác. Không trộn confidence95% với business SLA “phải không bao giờ có lỗi”.

### 10.5. Một phép kiểm zero-tolerance khác phép kiểm rate

Nếu rule `missing_customer_id` yêu cầu **không có một record nào thiếu**, kiểm được **một record NULL** đã đủ để đánh giá violation tồn tại trên population có identity đã xác minh. Trong golden có bốn NULL trong sample, nên **FAIL được chứng minh** dù chưa biết toàn bộ sáu NULL.

Ngược lại, nếu cần chứng minh **zero violations** trong toàn population thì không thể xác nhận từ sample thiếu lỗi. Với sample không lỗi và12 events chưa kiểm, deterministic bound trên total invalid count là `[0,12]`. Không gọi “zero trong sample” là “zero trong population”.

### 10.6. Một JSON contract công bố kết quả

Mẫu JSON cho **threshold max30% trong fixture**, không phải response từ hệ thống production:

```json
{
  "evaluation_id": "SYN-EVAL-008",
  "quality_dimension": "COMPLETENESS",
  "rule_id": "DQ-CUSTOMER-NONNULL",
  "rule_version": "v1",
  "population_grain": "canonical_logical_event",
  "source_snapshot_id": "SYN-SNAPSHOT-1",
  "manifest_id": "SYN-24-FINAL",
  "source_expected_n": 24,
  "source_observed_n": 24,
  "source_presence": 1.0,
  "sample_assessed_n": 12,
  "sample_invalid_n": 4,
  "evaluation_coverage": 0.5,
  "measurement_kind": "APPROXIMATE",
  "estimator": {
    "method": "FIXED_POSITION_EXPANSION_DEMO",
    "sample_manifest_ref": "SYN-ODD-POSITIONS",
    "probability_sampling": false,
    "estimated_invalid_n": 8,
    "estimated_invalid_rate": 0.3333333333333333
  },
  "uncertainty": {
    "kind": "DETERMINISTIC_PARTIAL_IDENTIFICATION",
    "lower_invalid_rate": 0.16666666666666666,
    "upper_invalid_rate": 0.6666666666666666,
    "confidence_level": null,
    "not_a_confidence_interval": true
  },
  "gate": {
    "rule": "invalid_rate <= 0.30",
    "decision": "INCONCLUSIVE_EXACT_REQUIRED",
    "allow_publication": false,
    "reason_code": "BOUND_CROSSES_THRESHOLD"
  },
  "method_version": "SYN-ESTIMATOR-v1",
  "evidence_ref": "restricted://synthetic-evidence/SYN-EVAL-008"
}
```

Trên dashboard, nên hiện **estimate và bound cạnh nhau** với nhãn loại sai số. Không biến `confidence_level:null` thành “95% theo mặc định”. `evidence_ref` ở đây là chuỗi giả lập, không phải đường dẫn được tạo hoặc được phép truy cập; trong production áp ACL/tenant isolation và retention.

### 10.7. Khi có nhiều thuật toán, đừng lấy “bound đẹp nhất”

Nếu có:

```text
fixed-position sample estimate=33.33%, no valid CI
HLL distinct estimate=N_hat, RSE model only
quantile sketch rank guarantee on latency
exact source manifest coverage=100%
```

không thể gộp thành “completeness uncertainty±3,25%” chỉ vì HLL có RSE3,25% cho **cardinality**. Các số đo khác **quantity, units, population, error definitions**; muốn kết hợp phải có một model/tính toán chứng minh liên hệ. RSE của distinct device count không phải CI của missing customer rate.

### 10.8. Approval và release notes cần những gì?

Khi đổi rule từ exact sang approximate, change proposal nên có:

1. Rule/metric ID, version, owner, tenant/source scopes và **mục đích sử dụng**.
2. Baseline exact SQL/Java hoặc audit reference.
3. Algorithm/library/hash/version/precision và resource-saving rationale.
4. Kích thước mẫu, frame, selection method, weights, randomness/seed nếu có.
5. Error contract: absolute/relative/rank; deterministic/probabilistic/empirical; confidence/δ.
6. Source presence/evaluation coverage, missing/ref unavailable statuses.
7. Calibration trên nhiều cardinalities, tenants, days, null skews và cardinality shifts.
8. Threshold logic và yêu cầu escalation đến exact/full scan.
9. Monitoring false-pass/false-fail, rollbacks, alert dedupe và consumer notices.
10. Phê duyệt cho CRITICAL controls; **không** chỉ thay function name và giữ rule outcome `PASS` như cũ.

## 11. Hiệu năng, bộ nhớ và trade-off khi triển khai gần đúng

### 11.1. Sketch giảm memory, nhưng không tự giảm bytes phải đọc

Ví dụ tính exact distinct trên 100 triệu rows:

- HashSet exact phải giữ thông tin các keys duy nhất, bộ nhớ tăng theo cardinality \(D\).
- HLL có fixed register budget xấp xỉ theo \(m\), merge được trong distributed execution.
- **Cả hai vẫn phải đọc/nhận từng distinct-eligible key từ source**, trừ khi có persistent incremental sketch, storage metadata được chứng minh hợp lệ hoặc dữ liệu đã được tiền tổng hợp. HLL tự nó không phải **partition pruning** hay predicate pushdown.

Vì thế một HLL query có thể giảm memory/shuffle/network rất nhiều nhưng physical source scan vẫn gần như không đổi. Cần đo **bytes read, CPU hashes, memory peak, network/shuffle, build/merge costs**, không chỉ kích thước sketch.

### 11.2. Memory–error trade-off của HLL

Trong regime đáp ứng giả định \(RSE≈1,04/\sqrt m\):

| Registers \(m\) | RSE lý thuyết xấp xỉ | Ý nghĩa |
|---:|---:|---|
| 256 | 6,50% | Cần ít registers, noise lớn hơn. |
| 1.024 | 3,25% | Baseline example. |
| 4.096 | 1,625% | RSE giảm một nửa, số registers tăng bốn lần. |
| 16.384 | 0,8125% | RSE giảm tiếp một nửa, registers lại tăng bốn lần. |

Đây là **model asymptotic**, không phải observed errors hoặc guarantee trên các giá trị cardinality nhỏ như18. Byte size thực còn có packing, metadata, sparse/dense representation và serialization overhead; không nói `m` registers luôn chiếm đúng `m` bytes trong mọi implementation.

### 11.3. Sampling giảm số observations nhưng có thể không giảm scan

| Sampling technique | Có thể giảm storage I/O? | Lưu ý |
|---|---|---|
| Reservoir sampling trên streaming source | Thường đọc **mọi** events để quyết định giữ n mẫu. | Memory giảm, source read không tự giảm. |
| Hash/partition sampling được storage/index hỗ trợ | Có thể bỏ qua một số blocks/partitions. | Hash identity, randomness assumptions, source coverage. |
| Random page/row sample của engine | Có thể giảm pages đọc theo implementation. | Sampling unit có thể là page/cluster, variance khác SRS rows. |
| Deterministic first-N | Có thể nhanh. | **Không** là sample xác suất đại diện nếu ordering/skew. |
| Stratified sample với manifest | Có thể phân phối resource theo tenant/day. | Đảm bảo mọi nhóm có inclusion probability/weights nếu muốn inference. |

**Không** gọi việc chỉ xem 1.000 records đầu tiên là random sample. Một source đã sort theo event time/country/customer có thể làm estimate lệch nặng dù số observations lớn.

### 11.4. Approximate quantiles, precision và latency

Một phép exact median/percentile thường cần xử lý/sắp thứ tự hoặc một selection algorithm trên dữ liệu tương ứng. Một sketch streaming lưu summary nhỏ và merge được trong nhiều trường hợp, nhưng:

- p50 có thể chính xác dễ hơn p99.99 tùy distribution/algorithm.
- Sample/sketch error theo **rank** không bảo đảm exact breach counts.
- Với latency SLO theo percentile, cần định nghĩa **convention của p99**, business window, late events, time zone và expected population.
- Nếu consumer có SLA hard cutoff per event, dùng **exact breach records** hoặc conservative bound; sketch chỉ giúp monitoring/triage.
- A/B benchmark phải so quantile sketch với exact rank/value trên controlled windows để phát hiện bias/tail regressions.

### 11.5. Khi các cập nhật làm sketch sai

| Nguồn thay đổi | Rủi ro | Biện pháp |
|---|---|---|
| Same-event retry | Count-Min frequency bị tăng nếu không dedup. | Canonical identity trước update sketch. |
| CDC UPDATE | HLL cũ có key không còn là current. | Rebuild/recompute theo version hoặc sketch hỗ trợ delete. |
| DELETE/tombstone | Summary incremental không tự trừ chính xác. | Retract contributions/rebuild state. |
| Event chuyển tenant/day | Old/new partition sketches sai. | Versioned retraction và recompute cả hai scopes. |
| Schema/canonicalization đổi | Hash cùng key có thể khác. | Không merge incompatible versions, dual-run calibration. |
| Source partition chưa tới | Estimate trên subset nhưng được công bố “final”. | Independent expected manifest/watermark/coverage checks. |
| Hash seed/config không khớp | Sketch merge sai âm thầm. | Immutable sketch method metadata và validation. |

Một sketch nhỏ trong memory **không** tự được coi là nguồn sự thật mới; mất provenance, source snapshot hoặc delete semantics sẽ làm dữ liệu quality metric sai.

### 11.6. Benchmark bốn kế hoạch

| Plan | Đầu vào và phép tính | Correctness kiểm gì? |
|---|---|---|
| **P0 Exact** | Full canonical scan, exact distinct/rates/quantiles. | Oracle theo rule và manifest. |
| **P1 Approx sketch** | Full canonical stream, HLL/KLL/... | Error theo dimension, memory, merge/version. |
| **P2 Probabilistic sampling** | Sample có thiết kế và weights, có thể đọc ít hơn nếu connector hỗ trợ. | Bias/coverage/CI design, sampled IDs, error calibration. |
| **P3 Hybrid** | Sketch monitor + exact when risky/near threshold. | Escalation correctness, missed critical cases, end-to-end SLA. |

Phải đo **same snapshot**, input/reference versions, output semantics, source coverage, cache/concurrency và engine/library versions. Với P2/P3, lưu số lần **trigger exact fallback**, chi phí của fallback và **false accept/false reject**; một plan chạy cực nhanh nhưng escalate toàn bộ hoặc bỏ sót critical failures chưa chắc tốt.

### 11.7. Chọn precision theo error budget, không theo thói quen

Một yêu cầu thực tế có thể nói:

```text
metric=global_distinct_active_devices
use=dashboard trend only
target RSE <=2% under validated HLL regime
dataset=canonical device events
allowed use=monitoring, not uniqueness release gate
exact calibration=weekly on sampled finalized windows
sketch version / hash seed / precision=immutable
source_manifest_and_tenant_coverage=mandatory
```

Trong model HLL \(1,04/\sqrt m\le0,02\):

\[
\sqrt m\ge52,\qquad m\ge2704.
\]

Nếu implementation chỉ hỗ trợ \(m=2^p\), chọn **một precision hợp lệ không nhỏ hơn2704**, ví dụ **4096 registers**, rồi **calibrate thực tế**. Đây chỉ là đáp ứng **RSE model** cho một metric; không phải chứng nhận worst-case error≤2%.

### 11.8. Chi phí của full-scan fallback

Giả sử:

```text
approximate scan latency = 2 seconds
exact scan latency = 40 seconds
fraction of windows requiring exact fallback = 20%
```

Nếu phải chạy approx cho **mọi window**, rồi exact cho20% windows, chi phí thời gian xử lý trung bình tuần tự theo mô hình đơn giản:

\[
E[T]=2+0,2\cdot40
=10\ \text{seconds/window}.
\]

Không gọi mô hình này là measured end-to-end latency: query queueing, parallelism, preemption, resource contention và distribution of windows có thể khác. Nếu exact fallback quá thường xuyên khi metric gần ngưỡng, lợi ích approximation có thể giảm nhiều. Cần đo **fallback rate, time-to-final-decision, error budget** và consumer SLA.

## 12. Runbook: vận hành phép tính gần đúng mà không che lỗi dữ liệu

### 12.1. Khi đề xuất thay một rule exact bằng phép gần đúng

1. **Xác định business question:** metric phục vụ dashboard, triage, SLA percentile hay final release decision? Có zero-tolerance/critical control không?
2. **Đóng băng scope:** source/tenant/day/window, logical entity grain, event versions, rule semantics và expected manifest.
3. **Chọn kỹ thuật:** sample/sketch/rounding/metadata skipping đúng với phép đo; không dùng HLL để ước lượng NULL rate nếu thiếu định nghĩa thích hợp.
4. **Định nghĩa sai số:** absolute rate pp, relative cardinality, rank, value units; deterministic, statistical hoặc empirical.
5. **Chốt design assumptions:** sampling frame/inclusion weights, hash/sketch merge, reference snapshot, numeric precision, confidence/δ.
6. **Thiết kế exact oracle:** full-scan trên canary snapshots có thể kiểm đúng per-record outcomes/IDs.
7. **Benchmark chất lượng:** positive/negative/boundary tests, skew, duplicate, missing partitions, late/revised events và drift.
8. **Benchmark hiệu năng:** memory, bytes/I/O, latency p50/p95/p99, CPU, merge cost, fallback frequency, concurrency.
9. **Governance approval:** data owner/steward/engineering/consumer review; policy xác định các mục đích **không được** dùng approximation.
10. **Shadow/canary và rollback:** monitor observed error khi oracle khả dụng, report bound violations, auto-escalation near gate.
11. **Xuất metric contract đầy đủ:** estimate, uncertainty type, population/coverage, methodology/version, evidence và decision.
12. **Hậu kiểm:** drift, systematic bias, false-accepts, partial manifests, sketch incompatibility và runtime failures.

**Không** thay một rule CRITICAL bằng phép ước lượng chỉ vì query exact chạy chậm. Có thể trước tiên tối ưu **exact evaluation** bằng partition pushdown, indexing, incremental state đúng CDC hoặc lọc scope hợp lệ, rồi mới cân nhắc approximation cho các mục tiêu được phép.

### 12.2. Khi dashboard ghi 0% lỗi từ sample

Các câu hỏi:

- Mẫu có record nào không? `assessed_n=0` hay sample n>0?
- Source expected manifest có final chưa?
- Đã lọc `invalid rows` trước khi sample chưa?
- Có đang đếm physical retries thay canonical events không?
- Có inclusion probability0 cho một tenant/source group không?
- Có sample selection bias theo time, sorted keys, null density không?
- Error bound/CI nào thật sự có căn cứ? 0 observed lỗi có upper uncertainty gì?
- Có cần exact full scan khi release gate CRITICAL không?

Nếu sample100 có0 lỗi, khoảng một phía theo mô hình Bernoulli ở mục6 vẫn có upper≈2,95%. **Không** ghi “population quality100%” nếu chưa chứng minh.

### 12.3. Khi HLL estimate thấp bất thường

Quy trình:

1. Check actual cardinality regime, register precision và hash version.
2. Check input coverage, canonical dedup, tenant/year/source partition selection.
3. Check cách merge sketches và source snapshot consistency.
4. Check events có bị filter bỏ (NULL IDs, invalid parse) mà không ghi reason không.
5. Check updates/deletes/corrections đã rebuild sketch theo current state chưa.
6. Compare với exact `COUNT(DISTINCT)` trên small/approved audit windows.
7. Ghi observed bias/RSE by segment, không chỉ aggregate global.
8. Nếu bound không được xác nhận hoặc source missing, **mark estimate unreliable** và fallback.

HLL **có thể** cho kết quả gần exact18 trên fixture, nhưng một khoảng nhỏ ở n=18 không chứng minh hash/algorithm hoạt động tốt cho hàng triệu keys; cần nhiều regimes và tests.

### 12.4. Khi quantile sketch báo p99 dưới SLA nhưng có breach thực

Một p99 theo rank có thể bỏ qua tối đa khoảng1% đuôi cao nhất **ngay cả khi exact**, tùy định nghĩa percentile. Nếu SLA yêu cầu **không có record nào trễ hơn deadline**, p99 không là metric tương đương. Cần:

- Kiểm SLO contract: percentile threshold hay per-event max?
- Giữ exact breach count, max latency và IDs bằng chứng khi cần.
- Check window finality/event-time late records.
- Check sketch rank error vs observed value error trong tail.
- Check algorithm compaction, hash/seed, merge và window revisions.
- Nếu có breach CRITICAL, dùng exact event evidence cho incident không chờ percentile estimate.

### 12.5. Khi một CI bỗng hẹp sau khi source mất partition

Ví dụ estimator báo 2%±0,1pp nhưng expected tenantB partition chưa tới:

1. Xác định frame: CI chỉ mô tả **population đã lấy mẫu được**, không tự bao phủ missing partition.
2. Manifest expected count/source coverage phải được báo riêng.
3. Nếu inclusion probabilities của tenantB=0, không được dùng estimator suy toàn nguồn mà không có model bổ sung.
4. Mark `SOURCE_COVERAGE_INCOMPLETE` và release gate HOLD khi cần.
5. Khi source hồi phục, chốt snapshot mới, đánh giá/reweight/rebuild với đúng population.

Tăng sample size từ những partitions đã có **không thể khắc phục** việc một phần population hoàn toàn không xuất hiện trong frame.

### 12.6. Khi observed error vượt error budget

Giả sử approximation phục vụ monitoring có **contract empirical observed absolute rate error≤3pp trên finalized calibration windows**, nhưng nhiều audit windows mới có sai lệch 7–10pp:

- Phân biệt **contract đo empirical error** với **algorithmic guarantee**; không tự gọi việc vượt budget là bằng chứng toán học sketch sai.
- Khóa snapshot/canonical IDs, exact result và approximate output để tái lập.
- Kiểm sample bias, data drift, source mix, hash collisions/precision, late CDC, reference changes.
- Tạm đánh dấu metric **DEGRADED/ESTIMATE_UNRELIABLE**.
- Chuyển high-risk consumers sang exact fallback/HOLD theo policy.
- Mở change review để điều chỉnh algorithm, sample design/size, calibration và dashboard/error labels.
- Không tự **nới epsilon từ3pp lên10pp** chỉ để hết alert mà không có business risk approval.

### 12.7. Khi error interval giao với threshold

Nếu metric được dùng để quyết định `invalid_rate≤30%` nhưng bound sample đang `[16,67%;66,67%]`:

1. **Không** chọn PASS chỉ vì exact truth sau này có thể thấp hơn30%.
2. **Không** chọn FAIL dựa duy nhất estimate33,33% nếu policy đòi exact/evidentiary proof.
3. Mark `INCONCLUSIVE_BOUND_CROSSES_THRESHOLD` và giữ HOLD.
4. Có thể tăng sample có thiết kế được phê duyệt hoặc full scan.
5. Khi đánh giá thêm, cập nhật `assessed_n,invalid_n,unassessed_n` và bounds; không ghi đè historical estimate.
6. Nếu full scan cho6/24=25%, lưu **new exact evaluation run** với linkage tới preliminary estimate.

Ngược lại, với τ10%, lower bound16,67% đủ chứng minh FAIL; không phải luôn full-scan mới được kết luận bất lợi cho dữ liệu.

### 12.8. Khi numeric rounding làm ledger total sai

Với per-record rounded sum3000, exact total3024, observed error−24:

- Check rounding **trước hay sau SUM**, unit và decimal scale.
- Check data count24 và source coverage/duplication.
- Check rounding bias (tất cả các amount kết thúc bằng1).
- Áp worst-case error bound120 đúng với **24 input amounts**, không lấy bound5 của post-sum rounding áp cho per-record pipeline.
- Nếu reconciliation tolerance10 units, **không** dùng rounded sum để xác nhận total khớp; actual difference24 còn bound120, nên cần exact sum.
- Ghi `precision_loss` trên metric, không sửa raw source amounts.

### 12.9. Khi CDC update khiến HLL/metrics không thể “trừ một”

Một record E19 của device D01 bị DELETE hợp lệ sau khi sketch đã cập nhật. Nếu HLL chỉ hỗ trợ inserts/union, không tự thực hiện `registers−1`. Lựa chọn:

1. Rebuild sketch từ canonical snapshot mới.
2. Dùng state/algorithm có hỗ trợ deletes đúng semantics, version/config được kiểm.
3. Nếu chỉ báo snapshot cũ, giữ **stale/previous snapshot label**, không gọi đó là current.
4. Theo dõi rebuild lag và invalidation của downstream merged sketches.

Nếu nguồn dùng CDC retract/replace, cần history theo event ID/version để không đếm cả old/new khi compute current metrics. Điều này áp dụng cả approximate rate và exact aggregate.

### 12.10. Báo cáo RCA của một sai lệch ước lượng

Một incident report nên có:

```text
incident_id
metric_id,dimension,rule_version
source_snapshot_id,reference_snapshot_id,cutoff
expected_n,canonical_observed_n,assessed_n
algorithm_name/version/hash_seed/parameters
sample_manifest/selection_probabilities
approximate_value + uncertainty_kind + bounds
exact_oracle_value_if_available
observed_error_if_truth_available
assumption_breaches + data/temporal drift evidence
affected consumers / false-pass-or-false-fail risk
decision_status,owner,rollback_or_fallback
reviewer_approval + archival/evidence refs
```

Không ghi `exact_oracle_value=0` khi chưa chạy exact validation; dùng **NULL/UNAVAILABLE** và nói lý do. Không tự chuyển empirical error thành một guaranteed interval cho production future periods.

### 12.11. Một mô hình kiểm soát phát hành

```mermaid
flowchart TD
    A["Input manifest + canonical source snapshot"]
    A --> B{"Source presence / reference ready?"}
    B -->|"No/unknown"| H["NOT_EVALUATED / HOLD + incident"]
    B -->|"Yes"| C["Assess sample/sketch + publish uncertainty"]
    C --> D{"Policy permits approximation?"}
    D -->|"No: critical exact required"| E["Exact evaluation"]
    D -->|"Yes"| F{"Bound / CI vs threshold"}
    F -->|"Proven fail"| I["FAIL + evidence"]
    F -->|"Proven pass by approved bound"| J["PASS_BY_BOUND + coverage label"]
    F -->|"Inconclusive"| E
    E --> G{"Exact assessed population sufficient?"}
    G -->|"No"| H
    G -->|"Yes"| K["PASS / FAIL per exact rule"]
```

**Điều kiện tiên quyết:** `source presence/reference ready` là kết quả kiểm từ bằng chứng nguồn đáng tin. Nếu approximation itself là nguồn duy nhất để biết snapshot hoàn tất, diagram không còn bảo đảm fail-safe.

## 13. Bài thực hành

Tất cả bài tập dùng **golden dataset ở mục 4** (24 canonical events, 28 physical receipts, 4 exact retries, 4 strata) trừ khi câu hỏi ghi rõ một **tình huống riêng**. Khi trả lời cần nêu **grain, phương pháp ước lượng, loại sai số, mẫu số, điều kiện đảm bảo và quyết định quality gate**. Những mutations ở các câu là độc lập; không cộng dồn thay đổi.

### Bài 1 — Phân biệt các loại sai số

1. Phân biệt `exact truth`, `point estimate` và `observed error`. Có thể biết observed error khi chưa có exact oracle không?
2. Với true rate25% và estimate33,33%, tính signed error bằng **điểm phần trăm**.
3. Tính relative error của estimate với true rate25%; vì sao không được gọi nó là8,33%?
4. Phân biệt deterministic bound ±120 của rounding với CI95%.
5. Vì sao HLL RSE3,25% không chứng minh mọi kết quả sai≤3,25%?
6. Rank error trong quantile sketch có bảo đảm value error≤một số millisecond không?
7. Giá trị exact truth bằng0: có thể chia để tính relative error không?
8. Một empirical calibration run có error1% có đủ chứng minh mọi production window error≤1% không?
9. Phân biệt risk of false PASS với risk of false FAIL ở ngưỡng quality gate.

### Bài 2 — Golden dataset và source identity

1. Có bao nhiêu physical receipts, original receipts, verified retries và logical events?
2. Liệt kê bốn stratum, mỗi stratum có bao nhiêu records và missing customer?
3. Liệt kê sáu event IDs có missing customer.
4. Tính exact missing rate và source presence theo manifest.
5. Tại sao raw missing physical receipts bằng9 nhưng canonical missing events bằng6?
6. Tính raw amount sum và giải thích bốn khoản retry tạo chênh lệch.
7. Có bao nhiêu global distinct device IDs? Có bao nhiêu tenant-device pairs?
8. Tại sao cộng exact distinct của tenant A và B lại sai cho global device distinct?
9. Nếu cùng `E03/v1` xuất hiện amount999 ở một receipt thứ hai, có được coi là retry hợp lệ không?

### Bài 3 — Mẫu cố định và ước lượng

1. Liệt kê sample IDs ở vị trí1,3,5 của mỗi stratum.
2. Tính sample size và missing count của từng stratum.
3. Tính sample missing rate, expansion factor, estimated missing count và estimated population rate.
4. Tính observed error của missing-rate estimate so full-scan oracle, đơn vị điểm phần trăm.
5. Tính sample amount sum, estimated total amount và observed amount error.
6. Vì sao sample manifest này **không** tự có confidence interval95%?
7. Nếu sample đổi thành vị trí2,4,6 của mỗi stratum, có thể giữ expected result4/12 không? Tính sample missing count mới.
8. Nếu một stratum có population size lớn gấp10 nhóm khác, có được lấy trung bình không trọng số bốn sample rates không?
9. Việc dùng seed cố định có tự chứng minh SRS không?

### Bài 4 — Deterministic partial-identification và quality gates

1. Với 24 expected, 12 assessed và bốn missing được thấy, tính min/max missing count toàn population.
2. Chuyển hai bounds sang rate và giải thích vì sao chúng không là CI95%.
3. Nếu ngưỡng max missing rate10%, có thể quyết định gì mà không full-scan?
4. Nếu threshold30%, có thể quyết định PASS hoặc FAIL exact từ bound này không?
5. Nếu threshold70%, bound cho phép khẳng định gì? Rule CRITICAL đòi đánh giá100% thì sao?
6. Nếu sample12 không có lỗi, deterministic max missing count là bao nhiêu?
7. Nếu source expected count chưa xác nhận hoặc manifest chỉ là observed count, bound có giá trị cho source population không?
8. Nếu được kiểm thêm sáu records không missing, giữ bốn missing đã thấy, bound mới là bao nhiêu?
9. Một bound lower cho tỷ lệ lỗi lớn hơn threshold có thể gọi là “95% statistical FAIL” không?

### Bài 5 — Rounding và error propagation

1. Tính exact sum của amount \(10i+1\) cho i1..24.
2. Làm tròn từng amount tới nearest10 rồi SUM ra bao nhiêu?
3. Tính signed/absolute observed error của per-record rounded sum.
4. Tính worst-case absolute bound cho tổng với N24 và max per-record error5.
5. Nếu chỉ có rounded sum3000, cho khoảng khả dĩ của true total.
6. Nếu SUM exact trước rồi làm tròn một lần tới nearest10, output và bound là gì?
7. Vì sao việc tình cờ sample estimated amount error−120 bằng worst-case rounding bound120 không cho hai thuật toán cùng guarantee?
8. Nếu cần đối soát ledger tolerance ±10, rounded sum có đủ chứng minh exact control total khớp không?
9. Nếu đã quantize trong source rồi một khâu khác round lần nữa, gộp error bounds như thế nào?
10. Khi các amount có cùng chữ số cuối1, tại sao không giả rounding errors triệt tiêu nhau?

### Bài 6 — Statistical confidence, Wilson và sampling design

1. Với ví dụ **riêng** n100,x5, tính point estimate.
2. Viết công thức Wilson hai phía95% và cho lower/upper xấp xỉ.
3. So Wilson interval với max invalid rate10%; decision?
4. Nếu threshold12% và policy cho phép statistical guarantee, decision có thể là gì?
5. Nếu n100,x0, vì sao không được ghi population invalid rate=0 với certainty?
6. Khi lấy mẫu không hoàn lại50% population, tại sao mô hình Bernoulli độc lập có thể không phù hợp?
7. Phân biệt stratified SRS, systematic random-start và fixed positional sample.
8. Nêu ba nguồn selection/measurement bias mà tăng sample size không sửa được.
9. Khi có 100 rules cùng được kiểm và muốn family-wise noncoverage≤5%, một cách điều chỉnh đơn giản là gì?
10. Nhìn CI sau mỗi phút và dừng khi “đẹp” có giữ nguyên coverage của fixed-sample CI không?

### Bài 7 — Sketches và giới hạn của thuật toán

1. Tính RSE HLL lý thuyết khi m=1024 và4096.
2. Muốn RSE model≤2%, cần m tối thiểu xấp xỉ bao nhiêu? Nếu m phải là power of2, chọn số nào?
3. Có thể dựa RSE HLL để xây guaranteed interval của missing customer rate không?
4. Tại sao HLL small cardinality18 cần kiểm correction/regime?
5. Nếu device D01 xuất hiện ở A và B, cộng HLL estimates của từng tenant có cho exact global unique không?
6. Nếu một device bị DELETE khỏi current snapshot, có thể trừ1 khỏi HLL registers không?
7. Phân biệt rank-error guarantee và value-error guarantee của quantile sketch.
8. Bloom filter trả `maybe present`: có thể coi customer reference đã match không?
9. Tính Bloom false-positive approximation với m128 bits, n20, k4.
10. Vì sao Count-Min Sketch có thể đếm tần suất cao hơn truth trong mô hình positive inserts?

### Bài 8 — PostgreSQL và Java parity

1. Truy vấn PostgreSQL `WITH source_rows/events/receipts` tạo bao nhiêu receipts và canonical records?
2. Phân biệt `COUNT(DISTINCT device_id)` với `COUNT(DISTINCT (tenant_id,device_id))` trong fixture.
3. Vì sao `COUNT(DISTINCT ROW(...))` ở `identity_profile` chưa tương đương với raw-payload digest của production?
4. Truy vấn SQL trả những số nào cho missing, amount, rounded sum, sample count?
5. Java sử dụng `BigDecimal.setScale(-1,HALF_UP)` để làm gì? Khác `double` ở điểm nào?
6. Vì sao Java tách sample manifest và exact oracle?
7. Nếu canonicalizer nhận conflict cùng event ID/version, kết quả mong đợi là gì?
8. Vì sao `wilson(5,100,1.96)` không được dùng làm CI cho sample cố định12/24?
9. Nếu cả SQL và Java đều báo missing6 nhưng sai record IDs, parity có đạt không?
10. Việc dùng CTE `generate_series` cho `expected_source` có chứng minh production source completeness không?

### Bài 9 — Publication, performance và monitoring

1. Thiết kế một metric card chứa estimate, lower/upper, method, confidence, source coverage và evaluation coverage.
2. Khi uncertainty type là RSE thì trường `confidence_level` nên ghi thế nào nếu chưa có guaranteed CI?
3. HLL có nhất thiết giảm physical source bytes so exact distinct không?
4. Reservoir sampling có tự giảm source scan I/O không?
5. Nếu exact fallback chạy cho20% windows, approximate2s và exact40s, tính latency trung bình tuần tự theo mô hình.
6. Một canary thấy observed error vượt empirical budget3pp nhiều lần cần xử lý ra sao?
7. Một metric p99 latency sketch dưới1 giây có chứng minh không event nào vượt1 giây không?
8. Khi source manifest incomplete, CI sample hẹp có được mở critical gate không?
9. Cần lưu những phiên bản/metadata nào để merge sketches từ nhiều shards an toàn?
10. Làm sao tránh vô tình lộ raw customer IDs trong error evidence/dashboard?

### Bài 10 — Thiết kế production và review

Giả sử dữ liệu giao dịch từ nhiều tenants và nguồn có CDC updates, compliance control amount reconciliation CRITICAL, distinct-user dashboard WARN và timeliness p99 monitor WARN. Hãy:

1. Phân loại ba metrics nào phải exact, metrics nào có thể approximate và vì sao.
2. Thiết kế source/canonical manifest và snapshot contract.
3. Chọn một sample design có xác suất chọn rõ, tính weights và nonresponse controls.
4. Chọn sketch/library cho distinct/quantiles và error metadata cần lưu.
5. Xử lý retry, CDC UPDATE và DELETE mà không làm sketch current lệch.
6. Định nghĩa decision algorithm khi interval nằm hoàn toàn dưới/trên/cắt threshold.
7. Thiết kế hai loại fallback: exact full evaluation và manual/owner review.
8. Đặt benchmark/canary gates về observed error, coverage, resources, privacy và SLA.
9. Đề xuất tối thiểu 20 fields cho audit record của một approximate DQ metric.
10. Mô tả post-deployment monitoring và quy trình tắt/revert approximation nếu assumptions hỏng.

## 14. Đáp án và lời giải chi tiết

### 14.1. Bài 1 — Sai số và từ vựng

1. **Exact truth** là giá trị trên population và snapshot được xác định (trong fixture true missing rate6/24). **Point estimate** là kết quả phương pháp gần đúng (sample rate4/12). **Observed error** là hiệu estimate−exact; trong production không thể biết observed error cho một window chưa có exact truth.
2. \(\hat p-p=33,333\ldots\%-25\%=+8,333\ldots\) **điểm phần trăm** (signed overestimate).
3. Relative error \(=0,08333/0,25=0,33333≈33,33\%\). Con số8,33 là **điểm phần trăm của rate**, không phải tỷ lệ tương đối của sai số so với true rate.
4. Bound ±120 áp cho **tổng các giá trị đã được làm tròn** khi biết mỗi record sai tối đa5 và N24. CI95% là một tính chất của **quy trình lấy mẫu/mô hình ngẫu nhiên** có noncoverage risk khoảng5% theo điều kiện, không phải worst-case bound.
5. HLL RSE3,25% là **ước lượng độ phân tán tương đối (standard deviation)** trong regime/hash model tương ứng. Một lần chạy có thể lệch nhiều hơn3,25%; không có worst-case error≤RSE.
6. Không. Rank error nhỏ nói về **thứ hạng** trong ordered population, một thay đổi nhỏ về thứ hạng có thể nhảy qua một khoảng giá trị rất lớn.
7. Khi exact truth0, \(|\hat\theta-\theta|/|\theta|\) chia0, **không xác định**. Dùng absolute error/scale khác có nghĩa, không đặt relative error0%.
8. Một observed error1% trên một run chỉ là **empirical evidence** của run ấy; future populations khác distribution/cardinality/source coverage có thể tạo error lớn. Cần calibration nhiều windows và guarantee đúng loại.
9. **False PASS/false accept:** rule thực sự FAIL nhưng approximation cho phép phát hành. **False FAIL/false reject:** rule thực sự PASS nhưng approximation block/alert. Risk policy cho critical control thường ưu tiên tránh false PASS, nhưng cũng cần kiểm consumer disruption và sample bias.

### 14.2. Bài 2 — Fixture exact results

```text
original receipts            = 24
verified exact redeliveries  = 4 (E03,E09,E19,E24)
physical receipts total      = 28
canonical logical events     = 24
identity conflicts           = 0
source expected IDs          = E01..E24
observed source IDs          = E01..E24
source presence              = 24/24=100%
```

Các strata và missing:

| Stratum | Events | Missing IDs | Missing / total |
|---|---|---|---|
| A/2026-12-08 | E01..E06 | E01 | **1/6** |
| A/2026-12-09 | E07..E12 | E09,E12 | **2/6** |
| B/2026-12-08 | E13..E18 | Không | **0/6** |
| B/2026-12-09 | E19..E24 | E19,E23,E24 | **3/6** |
| **Total** | **24** | **6 IDs** | **6/24=25%** |

Raw physical missing receipts **9**, do ba retries E09,E19,E24 đều là missing customer, còn E03 retry không missing. `COUNT(NULL receipts)` trên physical deliveries **không là missing rate theo logical event**.

Raw amount:

\[
3024+
\underbrace{(31+91+191+241)}_{\text{4 retry amounts}=554}
=\boxed{3578}.
\]

Toàn nguồn có **18 distinct device IDs** `D01..D18`. Tenant A có12, tenant B có12, nhưng D01..D06 được dùng ở cả hai nên global distinct là \(12+12-6=18\). Nếu key là cặp `(tenant_id,device_id)` thì **24 distinct pairs**.

Cùng `E03/v1` nhưng payload khác không phải verified retry: cần **identity conflict/quarantine**, trừ khi source có một cơ chế revision được xác nhận khiến event version phải đổi. Không chọn last arrival làm “truth” khi chưa có sequence/authority.

### 14.3. Bài 3 — Sample cố định và estimators

Sample IDs:

```text
A/08: E01,E03,E05 → n=3,missing=1
A/09: E07,E09,E11 → n=3,missing=1
B/08: E13,E15,E17 → n=3,missing=0
B/09: E19,E21,E23 → n=3,missing=2
TOTAL: n=12,missing=4
```

\[
\hat p=\frac4{12}
=33{,}33\ldots\%,\quad
\hat M=\frac{24}{12}\cdot4=8.
\]

\[
\mathrm{ObservedRateError}
=\frac4{12}-\frac6{24}
=\frac1{12}
=+8{,}33\ldots\text{ pp}.
\]

Sample ordinal sum \(1+3+\cdots+23=144\), amount sum \(10\cdot144+12=\boxed{1452}\). Expansion estimate \(1452\cdot2=\boxed{2904}\), observed amount error \(2904-3024=\boxed{-120}\) đơn vị.

**Không có CI95%** vì sample chọn positions cố định, chưa có bằng chứng probability selection. Một sample deterministically chosen bằng seed/ID không tự có inclusion probabilities theo SRS. Nếu random-start systematic sampling được dùng thật, phải lưu start selection mechanism và estimator variance tương ứng, không áp SRS CI mù.

Nếu chọn **vị trí 2,4,6**, IDs là `E02,E04,E06,E08,E10,E12,E14,E16,E18,E20,E22,E24`. Missing chỉ **E12,E24** ⇒ **2/12** (khác4/12); expansion estimate missing4, rate16,67%, observed error **−8,33pp**. Đây là ví dụ sensitivity mạnh với cách chọn mẫu; **không được giữ oracle cũ**.

Nếu các strata có kích thước khác nhau, weighted estimator dùng `N_h/N`. Trung bình đơn giản bốn tỷ lệ sample sẽ bias cho full population khi tỷ trọng strata khác nhau và selection không cân.

**Seed cố định giúp tái lập kết quả của một phương pháp đã định nghĩa**, không tự bảo đảm randomness, unbiasedness hay inference hợp lệ.

### 14.4. Bài 4 — Bound tất định và quality gate

Biết sample n12 có4 errors, chưa đánh giá12:

\[
M_{\min}=4,\quad M_{\max}=4+12=16.
\]

\[
p_{\min}=\frac4{24}=16{,}67\%,\qquad
p_{\max}=\frac{16}{24}=66{,}67\%.
\]

Đây là **partial-identification deterministic bound** với giả định source expected24 đã xác minh và sample outcomes đáng tin. Nó không là CI95% vì không dùng xác suất chọn mẫu.

| Threshold max missing | Kết luận |
|---|---|
| 10% | **PROVEN_FAIL**: lower16,67% vượt10%. |
| 30% | **INCONCLUSIVE/HOLD**: interval cắt30%. |
| 70% | Logic bound **PROVEN_PASS_BY_BOUND** nếu policy cho phép; nếu CRITICAL đòi kiểm100% thì **HOLD_EVALUATION_INCOMPLETE**. |

Nếu sample12 không phát hiện lỗi, max errors trong unassessed12 là12; rate có thể nằm trong **[0%,50%]**. Đó là lý do zero observed không chứng minh zero population failures.

Nếu source expected không tin cậy/manifest thiếu, denominator24 và khoảng này chỉ áp cho **24 rows đã xác định**, không được công bố là bound của toàn expected source population.

Nếu kiểm thêm **sáu events không missing**, assessed tăng từ12→18, sample observed missing vẫn4, unknown còn6:

\[
M\in[4,4+6]=[4,10],
\quad p\in[16{,}67\%,41{,}67\%].
\]

Kết luận ngưỡng10% vẫn PROVEN_FAIL; ngưỡng30% vẫn inconclusive. Bound lower vượt threshold là **chứng cứ tất định có điều kiện**, không phải một “95% statistical FAIL”.

### 14.5. Bài 5 — Làm tròn và error budget

Với \(x_i=10i+1\), \(i=1,\ldots,24\):

\[
\sum x_i=10\cdot300+24
=\boxed{3024}.
\]

Làm tròn từng record nearest10: \(\tilde x_i=10i\), \(\sum\tilde x_i=10\cdot300=\boxed{3000}\).

```text
signed observed error = 3000 - 3024 = -24
absolute observed error = 24
maximum absolute error per record = 5
worst-case bound on total absolute error = 24*5=120
conservative true total interval given rounded3000 = [2880,3120]
```

SUM exact3024 rồi **round một lần** nearest10 = **3020**; observed error−4, bound≤5. Khác biệt vì không đổi thứ tự giữa phép SUM và rounding tùy tiện.

Sample extrapolation2904 có observed error−120 nhưng **không có guaranteed±120**; con số120 của quantization xuất phát từ điều kiện từng record sai≤5 ×24, không áp cho sampling estimation.

Nếu ledger tolerance±10, per-record rounded sum **không đủ**: observed difference24 (khi đã biết exact) vượt10, và nếu chưa biết exact thì bound120 cũng rộng hơn tolerance. Cần exact decimal reconciliation hoặc cơ chế bound chặt hơn được thẩm quyền chấp nhận.

Nếu hai phép biến đổi đều có bounds tất định trên cùng unit/quantity, có thể cộng \(\varepsilon_1+\varepsilon_2\) theo bất đẳng thức tam giác. Nếu có thành phần xác suất, phải quản lý joint coverage/δ thay vì cộng hai “95%” như deterministic.

Rounding errors có thể **cùng hướng**: golden mọi amount kết thúc bằng1, mỗi amount bị làm tròn xuống1. Không giả errors triệt tiêu hoặc độc lập.

### 14.6. Bài 6 — Inference thống kê và Wilson

Với **ví dụ riêng** \(n=100,x=5\):

\[
\hat p=5/100=5\%.
\]

Wilson hai phía95% dùng \(z=1,96\):

\[
\left[
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}}
\ \pm\
\frac{z\sqrt{\frac{\hat p(1-\hat p)}n+
\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}
\right].
\]

Kết quả xấp xỉ **[2,15%;11,18%]**, có confidence interpretation **chỉ dưới sampling/model assumptions**.

Nếu max invalid10%, interval cắt threshold ⇒ **INCONCLUSIVE_STATISTICAL** cho rule cần bằng chứng dưới10. Nếu max12%, upper11,18% nằm trong threshold nên có thể chọn **STATISTICAL_PASS_WITH_RISK** khi policy cho phép, **không gọi exact PASS**. Nếu max1%, lower2,15% vượt1% ⇒ statistical FAIL theo test/CI policy phù hợp.

Khi n100,x0 dưới mô hình Bernoulli độc lập, upper bound một phía95% \(1-0,05^{1/100}≈2,95\%\), khác0. Zero sample failures **không** chứng minh zero population failures.

SRSWOR có sampling dependence và hữu hạn population cần finite population correction/method; Bernoulli model với replacement không mặc định đúng. Stratified SRS có random draw trong từng nhóm và weights; systematic random-start có inclusion design khác; fixed positional selection không chứng minh randomization.

Ba bias examples: **missing tenant partition**, **lọc record parse-fail/NULL trước khi chọn sample**, **sample toàn records mới trong khi rule bao gồm lịch sử**. Tăng n trong biased frame không sửa selection/coverage bias.

Với 100 khoảng cùng muốn family-wise noncoverage≤5%, cách đơn giản là phân bổ mỗi interval \(\delta=0,05/100=0,0005\) theo **Bonferroni** (nếu từng interval đáp ứng coverage). Không liên tục “peeking”/dừng theo kết quả của một fixed-n CI mà vẫn khẳng định same coverage; cần sequential-valid inference hoặc alpha-spending nếu dùng stopping rules.

### 14.7. Bài 7 — Sketches

Với HLL model \(RSE≈1,04/\sqrt m\):

```text
m=1024, sqrt(m)=32  → RSE≈1.04/32   = 3.25%
m=4096, sqrt(m)=64  → RSE≈1.04/64   = 1.625%
```

Muốn RSE model≤2%, cần:

\[
m\ge\left(\frac{1,04}{0,02}\right)^2
=52^2=2704.
\]

Nếu implementation yêu cầu power-of-two registers, chọn **4096** (rồi calibration). Không lấy **RSE của NDV** làm uncertainty cho **missing-customer rate**, vì hai metrics khác dimension/error model.

Khi cardinality chỉ18, sparse/HLL corrections và hash quality có thể chi phối; phải kiểm implementation/version. Tenant A có12 device IDs, B có12 nhưng overlap6 keys, nên global exact distinct18. **Cộng HLL estimates của hai tenants không phải union distinct**, cần merge sketches cùng hash/precision/scope nếu library hỗ trợ và calibration đủ.

HLL tiêu chuẩn không hỗ trợ trừ một register/unique key theo logic `DELETE` đơn giản; rebuild từ canonical snapshot hoặc dùng data structure có delete/retraction contract. Quantile rank-error nói thứ hạng, không phải ±milliseconds trên giá trị; p99 có thể không cho biết các giá trị cực đoan.

Bloom `maybe present` chỉ là **candidate match**. Phải verify reference authoritative; false positive có thể đưa nhầm một key vào expensive verification, **không xác nhận match**. Với \(m=128,n=20,k=4\):

\[
p_{\mathrm{FP}}
\approx(1-e^{-80/128})^4
=(1-e^{-0,625})^4
\approx\boxed{4,66\%}.
\]

Đó là probability model cho nonmember query dưới giả định hợp lệ; không là tỷ lệ quality errors của source. Count-Min với nonnegative increments có hash collisions làm counters tăng ⇒ ước lượng frequency có thể **overestimate**; guarantee ε/δ cần hash functions/depth/width phù hợp, không mặc định cho CDC negative updates.

### 14.8. Bài 8 — SQL/Java exact parity

PostgreSQL fixture tạo **28 physical receipts**, identity validation giữ **24 canonical events**, verified retries4. SQL:

```text
exact_missing=6
exact_missing_rate=0.25
exact_distinct_devices=18
exact_distinct_tenant_device_pairs=24
exact_amount_sum=3024
per_record_rounded_sum=3000
sample_n=12
sample_missing=4
sample_amount_sum=1452
expanded_missing=8
expanded_amount=2904
partial bounds missing=[4,16]
```

`COUNT(DISTINCT device_id)` tính global device key,18. `COUNT(DISTINCT (tenant_id,device_id))` tính cặp business grain,24. Một người dùng chung device ID ở hai tenants không làm cặp tenant/device trùng.

`COUNT(DISTINCT ROW(...))` trên typed SQL columns giúp phát hiện **payload variants đã parse** nhưng không chứng minh raw byte identity: JSON duplicate keys, encoding, dropped unknown fields, whitespace/canonicalization và schema version có thể khác mà parse thành cùng record. Production cần raw digest/semantic version/authority theo contract.

Java `BigDecimal.setScale(-1,RoundingMode.HALF_UP)` làm tròn đến bội số10 theo mode đã nêu; BigDecimal thập phân tránh sai số biểu diễn nhị phân của `double` khi xử lý amount. Không đồng nghĩa BigDecimal tự biết currency/scale hoặc round đúng policy nếu không cấu hình.

Sample manifest và oracle exact tách ra để:

- Khóa sample IDs và test expectation.
- So estimated vs actual khi exact truth sẵn ở fixture.
- Bắt lỗi khi thay sample/algorithm.
- Không tự sinh expected từ chính output bị lỗi.

Same ID/version payload conflict phải **REJECT/QUARANTINE, identity conflict incident**, không im lặng chọn một record. `wilson(5,100,1.96)` là ví dụ model khác; gọi trên sample vị trí cố định12/24 sẽ tạo ra hai số nhưng **không cấp quyền diễn giải CI95%**.

Hai implementations đều đếm6 missing nhưng target IDs khác nhau **không đạt parity**; cần exact `event_id,source version,reason code,amount` cùng sample/source manifests. `generate_series` làm expected set trong SQL chỉ là **bộ sinh oracle giả lập**, không chứng minh producer thật đã tạo/commit đủ events.

### 14.9. Bài 9 — Publishing, resources và monitoring

Một metric card nên công bố:

```text
Metric: Customer missing rate (COMPLETENESS)
Scope: SYN_ORDER_API, A+B, 2026-12-08..09
Source: expected24, observed24, source presence100%
Rule evaluated: 12/24 (50% coverage)
Estimate: 33.33%
Method: fixed positional subset, NOT probability sample
Deterministic bound: [16.67%,66.67%], confidence=N/A
Threshold: <=30%, decision=INCONCLUSIVE/HOLD
Rule/algorithm/source snapshot/evidence: versioned refs
```

Với HLL chỉ có RSE model, `confidence_level` là **NOT_APPLICABLE/UNSPECIFIED**, không tự 95%. Nếu library có probabilistic guarantee đủ điều kiện, công bố ε/δ/interpretation riêng.

HLL **không nhất thiết giảm source bytes**, vì vẫn phải hash các eligible canonical keys; lợi ích có thể là fixed memory, merge nhỏ hơn exact key sets. Reservoir sampling **đọc stream để chọn** nên thông thường không tự giảm source scan I/O; storage sampling có thể khác nhưng selection design/counters phải kiểm.

Nếu approx2s mọi window và exact fallback40s cho20%:

\[
E[T]=2+0,2\times40=\boxed{10\text{ s/window}}.
\]

Đây chỉ là **mô hình tuần tự, giả định**; không là p95 measured.

Nếu empirical error budget3pp bị vi phạm qua audit windows, chuyển metric sang **DEGRADED/ESTIMATE_UNRELIABLE**, kiểm data/source drift, hash/versions/bias/coverage, mở RCA, tăng calibration hoặc exact fallback; **không tự nâng allowed error**.

p99 dưới1s không chứng minh **mọi event** dưới1s; theo định nghĩa percentile vẫn có tail. Source manifest incomplete làm frame thiếu, nên một CI dù hẹp cũng không cho phép critical gate tự PASS.

Sketch merge metadata tối thiểu: `algorithm_name,implementation_version,precision,hash_function,hash_seed,canonicalization_version,source_snapshot,scope,window,CDC_revision,merge_compatibility`. Không merge không tương thích hoặc dùng output từ stale reference.

Privacy: trả aggregate và opaque evidence refs, hạn chế raw customer IDs trong logs/dashboards, dùng tenant-specific ACL, retention, masking, audit access và synthetic tests. Một sketch digest cũng có thể mang metadata nhạy cảm về population/tenant, cần governance.

### 14.10. Bài 10 — Thiết kế production

**(1) Mức exact/approx:**

| Metric | Mức kiểm | Lý do |
|---|---|---|
| PAYMENT_LEDGER amount reconciliation CRITICAL | **Exact** hoặc bound chứng minh hợp đồng rất chặt có approval, thường exact money. | False PASS có thể làm sai báo cáo/đối soát tài chính. |
| Distinct-user trend dashboard WARN | HLL/approx nếu error metadata và source coverage đạt. | Phục vụ trend, không dùng trực tiếp chống duplicate chính thức. |
| Timeliness p99 monitor WARN | KLL/t-digest với versioned rank/value caveat và calibration. | Theo dõi latency distribution; giữ exact breach count nếu SLA yêu cầu per-event. |

**(2) Source/canonical contract:**

```text
source_system,tenant_id,event_id,event_version
payload_digest,source_partition/offset_or_LSN
business_day,event_time,received_at
source_snapshot_id,finality_marker,source_manifest
expected_ids_or_count,reference_snapshot_id
canonicalization_version,current_revision
rule_id/rule_version,evaluation_run_id
```

Expected source manifest đến từ producer/object inventory **độc lập** với observed query; source presence và rule assessed coverage tách riêng.

**(3) Probability sample:** với population chia source/tenant/day, lập sampling frame canonical IDs đủ, chọn SRSWOR trong từng stratum bằng một quy trình random được ghi lại, lưu `N_h,n_h,selected_ids,selection_probability_i,weight_i=1/π_i,nonresponse`, cutoff và variance method. Nếu sampling unit là batch/partition thay vì row, tính cluster design effects; không áp Wilson binomial máy móc.

**(4) Sketch:** HLL cho cardinality (register precision/hash/merge), KLL hoặc một quantile algorithm phù hợp với tail/rank needs; giữ exact calibration jobs và declare approximation prohibited uses. Bảo vệ small-cardinality/collision cases, schema version và CDC deletes.

**(5) CDC/retry:** verified retry dedupe theo identity/version/payload, conflict quarantine, source revisions supersede current values. Exact materialized summaries retract/replace; sketches không hỗ trợ delete phải rebuild hoặc dùng supported updateable structures, không cộng old/new snapshots.

**(6) Decision:**

```text
source/reference coverage incomplete -> NOT_EVALUATED/HOLD
policy requires exact -> exact evaluation
deterministic lower > max threshold -> PROVEN_FAIL
deterministic upper <= max threshold + approved use -> PASS_BY_BOUND
bounds straddle threshold -> INCONCLUSIVE -> exact/escalate
statistical CI entirely below/above + approved alpha -> decision with risk label
statistical CI straddles -> INCONCLUSIVE
algorithm guarantee invalid / unknown -> UNRELIABLE -> fallback
```

**(7) Hai fallback modes:** **exact full evaluation** trên snapshot/canonical population có quyền; hoặc **manual/owner-reviewed risk decision** với scoped exception, expiry, signature và consumer notification. Manual approval **không được sửa metric estimate thành exact truth**.

**(8) Canary gates:** exact-vs-approx per-scope error calibration, probability assumption checks, source/evaluation coverage, false accept/false reject observations, memory/CPU/I/O/p95 latency, sketch merge compatibility, privacy, no missing late CDC corrections. Nếu observed error vượt budget hoặc result không còn reproducible, stop/rollback.

**(9) Audit fields (hơn20):**

```text
metric_id,metric_version,quality_dimension,rule_id,rule_version
source_system,environment,tenant_id,dataset_id
window_start,window_end,business_day,time_zone
source_snapshot_id,source_manifest_ref,source_expected_n
source_observed_n,source_presence_state
canonicalization_version,event_identity_contract_version
sample_frame_ref,sample_manifest_ref,selection_design,random_seed
inclusion_probabilities_ref,stratum_sizes,weights_ref
sample_assessed_n,sample_invalid_n,not_evaluated_n
estimator_name,estimator_version,method_kind
algorithm_hash_seed,register_precision,sketch_compatibility_version
point_estimate,estimate_unit,lower_bound,upper_bound
bound_kind,confidence_level,epsilon,delta,rank_or_value_error
rounding_mode,rounding_unit,applied_before_or_after_aggregation
exact_oracle_ref_if_any,observed_error_if_known
quality_threshold,decision_code,escalation_status
query_plan_digest,physical_bytes,CPU_ms,latency_ms
reference_snapshot_id,reference_as_of
evidence_ref,owner,policy_version,evaluated_at,committed_at
```

Không bắt buộc tất cả fields có giá trị trong mọi method: dùng explicit **NOT_APPLICABLE** hoặc NULL có ý nghĩa, **không** thay epsilon/CI missing bằng0 để UI nhìn đẹp.

**(10) Monitoring và rollback:** theo dõi approximation drift/bias qua exact audit, incomplete manifests, source/tenant selection bias, stale sketch versions, underestimated error, false decisions, missing evidence, expensive fallback frequency và privacy. Dùng versioned release/canary với on-call owner. Khi assumptions hỏng, mark `ESTIMATE_UNRELIABLE`, giữ audit, rollback sang exact/hybrid hoặc HOLD; không âm thầm xóa historical approximate outputs.

## 15. Checklist trước khi dùng phép tính gần đúng cho DATA_QUALITY

### 15.1. Định nghĩa population, identity và source coverage

1. **Metric là gì?** Completeness, validity, accuracy, consistency, uniqueness hay timeliness; grain và business meaning rõ.
2. **Mục đích nào?** Profiling, monitoring hay release gate; criticality và consumer obligations được phê duyệt.
3. **Source snapshot cố định:** source system, tenant, dataset, time window, event/canonical versions và cutoff.
4. **Expected manifest độc lập:** expected IDs/count/partitions đến từ nguồn đáng tin, không lấy observed count tự làm expected.
5. **Source presence công bố:** `expected_n,observed_canonical_n`, missing/excluded events và finality.
6. **Physical/logical distinct:** receipts/retries/revisions không bị đếm như logical records mới.
7. **Population eligibility:** rule applicability, grain, included/quarantined/deferred và denominator rõ.
8. **Reference authority:** as-of snapshot, lookup cardinality/completeness và `NOT_EVALUATED` khi unavailable.
9. **Time/tenant boundaries:** event time, business day, timezone, access policy và late corrections.
10. **Bảo mật:** IDs/raw payloads, sketches và error evidence có ACL/tenant segregation, không in PII ra dashboard.

### 15.2. Phương pháp, định nghĩa sai số và quyền diễn giải

11. **Nêu tên phương pháp:** exact, fixed subset, probability sample, HLL, KLL, Bloom, Count-Min hoặc quantization.
12. **Phiên bản và tham số:** algorithm/library/hash seed/registers/compression/rounding mode/unit bất biến theo run.
13. **Loại sai số đúng:** absolute, relative, percentage points, cardinality, rank, value hoặc membership FP.
14. **Chỉ ghi confidence/δ khi có căn cứ:** không biến RSE hoặc fixed-position selection thành 95% guarantee.
15. **Sample frame/selection design:** SRSWOR, stratified/cluster/PPS hoặc loại khác có documented inclusion probabilities.
16. **Weights và nonresponse:** tránh suy all-tenants từ một sample chỉ có một nhóm; tính effective sample size nếu cần.
17. **Bound tất định:** số chưa chấm, N và per-record quantization error được tính theo worst-case hợp lệ.
18. **Probabilistic guarantee:** ε,δ, scope, sampling/independence/algorithm assumptions và sidedness rõ.
19. **Tách estimate khỏi exact:** không thay `true_value` bằng `estimated_value` trong schema không có nhãn.
20. **Khác biệt về population:** source presence100% không có nghĩa rule assessment100%; lưu cả hai.

### 15.3. Kiểm thử, benchmarking và fallback

21. **Có exact oracle** trên controlled test/audit windows, per-record IDs/reasons và data versions đúng.
22. **Test skew và cardinality nhỏ/lớn:** null bursts, tenant mix, empty groups, heavy hitters và tails.
23. **Test retries/CDC:** duplicate receipt, revised event, DELETE/tombstone, cross-partition move.
24. **Test algorithm merge:** incompatible sketch versions/precision/hash phải bị chặn, không âm thầm gộp.
25. **Test numeric boundaries:** money precision, negative values, rounding ties, overflow và NULL/NaN.
26. **Test sampling negative:** first-N, fixed positions, missing strata và sample selection bias bị nhận diện.
27. **Test near-threshold:** bounds dưới/trên/cắt ngưỡng dẫn đến decision phù hợp.
28. **Performance counters thực:** memory, bytes scanned, CPU, network, latency p50/p95/p99, query plan.
29. **Lợi ích tính toàn pipeline:** sample/hash build, merge, source read, exact fallback và audit overhead.
30. **Rollback/canary:** stop criteria, owner, approved change version và ability to resume exact verification.

### 15.4. Công bố và vận hành

31. **Metric publication gồm point + uncertainty:** value/units, lower/upper, kind và confidence/N/A.
32. **Không false-green:** 0 observed FAIL không tự là 0 population FAIL; expected zero không suy từ missing source.
33. **HOLD khi thông tin không đủ:** source incomplete, reference unavailable, unknown precision hoặc interval cắt ngưỡng.
34. **Bound-based decisions đúng ngưỡng:** lower>τ ⇒ FAIL; upper≤τ ⇒ PASS_BY_BOUND **nếu policy cho phép**.
35. **Critical exact obligation giữ nguyên:** proof bằng bound không tự thay yêu cầu đánh giá 100% khi policy quy định.
36. **Observed error chỉ khi có truth:** không bịa error=0 hoặc 95% coverage từ một sample chưa đối soát.
37. **Theo dõi calibration/drift:** empirical bias, tails, source mix, cardinality, changes in hash/version.
38. **Sketch staleness rõ:** CDC updates/deletes/replay và invalidation có owner/SLA.
39. **Audit được truy lại:** sample IDs/weights, rule/source snapshots, estimator/config/digest và error evidence.
40. **Consumer hiểu kết quả:** release notes giải thích probabilistic risk, confidence/limits và con đường exact fallback.

## 16. Tổng kết và bảng nhắc nhanh

### 16.1. Bảng tổng hợp golden fixture

| Phép đo | Kết quả đúng | Loại chứng cứ |
|---|---|---|
| Physical receipts | **28** | 24 originals + 4 exact retries. |
| Canonical logical events | **24** | Exact identity after verified dedupe. |
| Source presence | **24/24=100%** | Manifest giả đã xác nhận đủ trong bài. |
| Customer missing exact | **6/24=25%** | Full-scan oracle. |
| Customer missing sample | **4/12≈33,33%** | Mẫu vị trí cố định; không phải CI. |
| Sai lệch rate được quan sát | **+8,33 điểm phần trăm** | Biết exact truth của fixture. |
| Deterministic missing bounds | **4/24 đến16/24** = **16,67%–66,67%** | 12 records chưa được kiểm. |
| Exact distinct global devices | **18** | `D01..D18`, exact cardinality. |
| Exact distinct tenant/device pairs | **24** | Grain `(tenant,device)`, khác global distinct. |
| Exact amount SUM | **3024** | Full exact numeric sum. |
| Sample amount SUM | **1452** | 12 selected records. |
| Sample expanded amount | **2904** | Estimate, observed error−120; **không guarantee**. |
| Per-record rounded amount SUM | **3000** | Approximation bằng lượng tử hóa. |
| Observed rounding error | **−24** signed; absolute24 | So với exact total3024. |
| Deterministic rounding bound | **≤120** absolute | Mỗi record≤5×24. |
| Physical missing receipts | **9** | 6 originals + 3 missing retries; grain khác. |
| Raw receipts amount SUM | **3578** | Có bốn retry amounts bị cộng thêm. |

Đây là các **số cố định do bộ dữ liệu giả tạo ra**, không đại diện doanh số hoặc tỷ lệ lỗi của bất kỳ hệ thống thật nào.

### 16.2. So sánh bốn loại kết luận

| Dạng phát biểu | Đúng khi nào? |
|---|---|
| “Exact invalid rate =25%” | Đã đánh giá đủ24 canonical events đúng snapshot/rule. |
| “Sample estimate≈33,33%” | 12 selected events có4 errors, method expansion được ghi rõ. |
| “True rate∈[16,67%;66,67%] tất định” | Expected24 tin cậy; 12 assessed outcomes đúng; 12 còn lại nhị phân chưa biết. |
| “95% confidence interval...” | Có probability sampling/statistical model hợp lệ, variance/interval method và assumptions được công bố. |

Một kết quả có thể có **cả estimate và deterministic bounds**, nhưng không được đổi nhãn để đáp ứng stakeholder. Nếu không có cơ sở cho CI, viết **“CI: N/A — selection is fixed/nonprobability”** thay vì để người đọc tưởng khoảng lower/upper là 95%.

### 16.3. Năm câu hỏi cuối bài

**Câu 1.** Mẫu 12 events phát hiện bốn missing. Có thể ghi “tỷ lệ lỗi33,33%±5% với confidence95%” không?

**Đáp án:** **Không.** Mẫu chọn vị trí1,3,5 cố định, không có probability design làm căn cứ cho CI95%. Có thể báo sample estimate33,33% và bound tất định **[16,67%;66,67%]** trên population24 nếu các điều kiện được xác minh.

**Câu 2.** HLL m1024 có RSE3,25%; có thể tuyên bố “global distinct devices có sai số không quá3,25%” không?

**Đáp án:** **Không.** RSE là mô tả độ phân tán theo model/regime, không là bound worst-case. Với fixture cardinality18, dùng exact `COUNT(DISTINCT)=18` làm oracle và kiểm implementation trong sparse regime.

**Câu 3.** Rule cho phép missing rate tối đa10%, còn sample cho deterministic lower bound16,67%. Có phải cần kiểm tất cả24 trước mới biết rule FAIL không?

**Đáp án:** **Không bắt buộc.** Đã thấy ít nhất bốn missing trong24 expected, tức lower16,67% vượt10%, nên **PROVEN_FAIL** theo logic rule/bound và source identity đã xác minh. Vẫn có thể cần full assessment để biết **toàn bộ records bị lỗi**, nhưng không cần để chứng minh threshold violation.

**Câu 4.** SUM từng amount sau làm tròn cho3000, exact total3024. Có thể ghi “tổng3000±120, CI95%” không?

**Đáp án:** Có thể ghi **“tổng gần đúng3000; deterministic absolute error bound≤120 đơn vị”** dưới giả định rounding chính xác trên24 values, nhưng **không** ghi CI95%. Sai số observed trên fixture là−24; bound ±120 là worst-case, không phải xác suất.

**Câu 5.** Một dashboard p99 dùng sketch không vượt SLA, nhưng một record rất trễ được phát hiện. Có được bỏ qua record đó vì p99 vẫn xanh?

**Đáp án:** **Không.** p99 và per-event deadline có semantics khác nhau; rank error của sketch không chứng minh không có extreme values. Nếu policy yêu cầu zero critical late events, phải xử lý record trễ bằng exact event-level evidence và quality gate thích hợp.

### 16.4. Một quy trình ra quyết định ngắn gọn

```text
1. Is expected source population complete and canonical?
   No/unknown → NOT_EVALUATED / HOLD.

2. Does policy require exact checks?
   Yes → exact validation, no approximate PASS.

3. Is approximation method and error contract valid?
   No/unknown → ESTIMATE_UNRELIABLE / exact fallback.

4. Is there a deterministic bound from assessed/unknown records?
   lower > maximum threshold → PROVEN_FAIL.
   upper <= maximum threshold → PASS_BY_BOUND only if authorized.
   otherwise → INCONCLUSIVE.

5. Is a statistical decision authorized?
   Check sampling frame/weights/model/confidence/multiple tests.
   Interval crosses threshold → INCONCLUSIVE / exact fallback.
   Interval permits decision → label STATISTICAL_WITH_RISK.

6. Publish value, unit, source/evaluation coverage, method,
   uncertainty kind, bounds/confidence, snapshot and owner.
```

**Ghi nhớ:** **Phép tính gần đúng không làm dữ liệu tự tốt hơn; nó đổi lượng tài nguyên cần dùng để tạo ra một số đo và đổi mức chắc chắn có thể tuyên bố về số đo ấy.** Với **DATA_QUALITY**, hãy bảo toàn source manifest, canonical identity, mẫu số, quy tắc và bằng chứng lỗi; phân biệt **sai số tất định**, **độ bất định thống kê**, **RSE của sketch** và **sai lệch đã quan sát**. Bộ dữ liệu minh họa có **28 receipts nhưng chỉ24 logical events**; giá trị missing thật **25%**, estimate từ12 events **33,33%**, và lượng tử hóa từng amount đưa SUM từ **3024 xuống3000** với bound **±120**. Khi uncertainty không đủ để ra quyết định, **HOLD và kiểm chính xác thêm** là hành vi đúng của một hệ thống kiểm soát chất lượng ở quy mô lớn.
