# Công bố điểm cùng độ bao phủ và bằng chứng lỗi

## 1. Điểm chất lượng cao nhưng phần lớn dữ liệu chưa được kiểm tra

Một dashboard của hệ thống **DATA_QUALITY** hiển thị:

> **Điểm chất lượng dữ liệu: 97% — trạng thái TỐT.**

Người vận hành tưởng rằng gần như toàn bộ bản ghi đều đáng tin. Nhưng khi kiểm tra, chỉ có **400 trong 1.000** bản ghi kỳ vọng được đánh giá; 600 bản ghi chưa đến hoặc chưa có kết quả. Trong 400 bản được kiểm tra, có 388 PASS và 12 FAIL:

\[
\mathrm{PassRateAmongEvaluated}=\frac{388}{400}=97\%.
\]

\[
\mathrm{EvaluationCoverage}=\frac{400}{1000}=40\%.
\]

Chỉ số 97% **không sai phép tính**, nhưng thông điệp “toàn bộ dữ liệu có chất lượng tốt” là **không được hỗ trợ**. Chưa biết tình trạng của 600 bản ghi còn lại. Nếu tất cả đều FAIL, mức PASS xác nhận trên expected population là `388/1000=38,8%`; nếu tất cả đều PASS, tỷ lệ cuối có thể đạt `988/1000=98,8%`. Khoảng này không phải khoảng tin cậy thống kê mà là **hai giới hạn logic** khi các kết quả cuối chỉ có PASS/FAIL.

Bài học trong chương **Chấm điểm chất lượng** là: **điểm số phải được công bố cùng độ bao phủ, mẫu số, các lỗi đã phát hiện, phần chưa đánh giá và bằng chứng có thể kiểm toán**. Một điểm duy nhất không thay thế các chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**. Các phép đo profiling, các quy tắc SQL/Java, kết quả xử lý bản ghi lỗi và giám sát pipeline phải giữ được khả năng truy ngược.

**Mục tiêu cốt lõi:** giúp người học biết **một điểm có nghĩa gì, những dữ liệu nào đóng góp vào điểm, những dữ liệu nào chưa đóng góp, quy tắc nào thất bại và bằng chứng ở đâu**. Không chỉ tối ưu cho một con số đẹp.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **rule score**, **weighted quality score**, **evaluation coverage**, **confirmed pass on expected** và **tỷ lệ dữ liệu chưa đánh giá**.
2. Chốt grain và expected population; xử lý `PASS`, `FAIL`, `NOT_EVALUATED`, `NOT_APPLICABLE` và **missing result** không nhập nhằng.
3. Thiết kế trọng số, phiên bản chấm điểm, các **critical rules**, phương pháp tính và điều kiện không được công bố điểm chính thức.
4. Tính điểm và khoảng giới hạn logic từ một bộ dữ liệu tự chứa, đối chiếu bằng **PostgreSQL** và **Java 17**.
5. Liên kết kết quả `FAIL` với **reason code, evidence reference, nguồn, snapshot, timestamp, owner và trạng thái xử lý**, tránh lộ dữ liệu nhạy cảm.
6. Xây dashboard và quality gate kết hợp điểm, coverage, lỗi nghiêm trọng, độ mới dữ liệu, lineage và review backlog.

## 2. Chốt contract của việc chấm điểm trước khi tính

Một mô hình điểm phải trả lời ít nhất các câu hỏi dưới đây.

| Thành phần | Câu hỏi cần chốt |
|---|---|
| **Đối tượng chấm** | Dataset, partition, source, tenant, customer, record hay data product? |
| **Grain kết quả** | Một `(run,logical_record,rule)` hay một metric cấp batch? |
| **Tập kỳ vọng** | Bao nhiêu logical records/rule evaluations phải tồn tại theo manifest? |
| **Điều kiện áp dụng** | Rule áp dụng cho record nào? Có `NOT_APPLICABLE` hợp lệ không? |
| **Bộ quy tắc** | Rule ID, dimension, version, severity, dependency và chủ sở hữu? |
| **Trọng số** | Ai phê duyệt, có tổng bằng 1, có thời gian hiệu lực không? |
| **Thành công** | `PASS` dựa trên bằng chứng/rule nào? Có đối soát nguồn có thẩm quyền không? |
| **Thất bại** | `FAIL` có lý do và chứng cứ đủ để điều tra không? |
| **Chưa kết luận** | Lỗi kết nối, snapshot chưa chốt, chưa có kết quả hoặc thiếu record được ghi thế nào? |
| **Độ bao phủ** | Mẫu số theo expected population và rule applicability ở đâu? |
| **Thời gian** | `as_of`, `knowledge_cutoff`, SLA và allowed lateness đã được chốt chưa? |
| **Mục đích công bố** | Điểm mô tả, điểm provisional, điều kiện cho phép publish hay chứng nhận chất lượng? |

Trong ví dụ xuyên suốt, **một logical order** ở snapshot `run-2026-12-10-A` là đơn vị dữ liệu. Mỗi đơn được kỳ vọng đi qua **ba rule**. Một rule evaluation được định danh bằng:

```text
(run_id, source_system, tenant_id, logical_order_id,
 rule_id, rule_version)
```

**Không** dùng một dòng nhận message làm một order nếu source có retry. **Không** dùng `COUNT(*)` từ kết quả JOIN orders–items mà chưa kiểm soát fanout. Nếu cùng một order có hai kết quả cuối cho cùng rule/version, đầu vào chấm điểm phải FAIL preflight thay vì lấy `MAX(score)`.

### 2.1. Bốn loại population cần phân biệt

| Population | Ý nghĩa | Ví dụ ở rule cấp order |
|---|---|---|
| **Expected source records** | Các order mà manifest/hệ nguồn có thẩm quyền xác nhận phải đến. | `O01–O10`, tổng 10. |
| **Applicable evaluations** | Những cặp `(order,rule)` mà rule phải kiểm tra. | `10 × 3 = 30` trong ví dụ. |
| **Observed final results** | Kết quả cuối đã thực sự ghi, không phải attempts/retries. | 27 cặp có kết quả, 3 cặp vắng do O10. |
| **Evaluated** | Applicable evaluations có kết luận `PASS` hoặc `FAIL`. | 9+8+7 = **24**. |

Số applicable có thể khác số expected records nhân số rules nếu có quy tắc chỉ áp cho một loại giao dịch. Khi đó, nguồn tạo **applicability manifest** phải được chốt và version hóa; không tự lọc `FAIL` hay `NOT_EVALUATED` để thu nhỏ mẫu số.

### 2.2. Trạng thái không được đánh đồng

| Trạng thái | Có kết luận chất lượng chưa? | Tính vào mẫu số applicable? | Tính vào số evaluated? |
|---|---|---|---|
| `PASS` | Có, đạt rule đã công bố. | Có | Có |
| `FAIL` | Có, vi phạm rule đã công bố. | Có | Có |
| `NOT_EVALUATED` | Chưa, do thiếu phụ thuộc, chưa qua cutoff, review… | Có | **Không** |
| **Không có final result** | Chưa biết; có thể source/worker/pipeline thiếu. | Có, nếu manifest kỳ vọng | **Không** |
| `NOT_APPLICABLE` | Rule không thuộc phạm vi record theo contract. | **Không** sau xác minh applicability | Không |

`NOT_EVALUATED` **không phải** `FAIL` của chính rule dữ liệu. Một order chưa đến có thể đồng thời làm **source presence rule FAIL** sau SLA, nhưng không có bằng chứng để kết luận `amount validity FAIL`. Phải phân biệt hai rule, không lẫn nhãn.

`NOT_APPLICABLE` chỉ dùng khi **business contract định nghĩa rõ không áp dụng**, ví dụ rule `SALE_AMOUNT_NONNEGATIVE` không áp cho một loại `REFUND` có rule khác. Một kết quả không parse được, thiếu khóa, không có snapshot hay bị lỗi truy vấn **không** được tự gắn `NOT_APPLICABLE` để nâng điểm.

### 2.3. Score, coverage và evidence là ba trục độc lập

- **Score:** kết quả pass/fail **của phần đã đánh giá** theo công thức đã nêu.
- **Coverage:** tỷ trọng **phần phải đánh giá** thực sự đã có kết luận.
- **Evidence:** chứng cứ của kết luận, nhất là FAIL/override/review, giúp kiểm tra correctness và remediation.

Một hệ thống có thể có **score cao, coverage thấp**; **score thấp, coverage cao**; hoặc có **score và coverage cao nhưng evidence thiếu**. Do đó không gắn badge `CERTIFIED` chỉ vì vượt một threshold score.

## 3. Bộ dữ liệu thực hành: 10 order, 3 rule và 30 kỳ vọng đánh giá

Hệ thống có `O01–O10` trong **expected manifest**. Quy định giả lập:

| Rule ID | Chiều chất lượng | Câu hỏi | Trọng số | Critical? |
|---|---|---|---:|---|
| `R_CUSTOMER_KEY` | Đầy đủ | Order có mã khách hàng bắt buộc không? | **40%** | Không |
| `R_AMOUNT_VALID` | Hợp lệ | Amount kiểu số và trong miền `[0,5000]` dành cho SALE? | **35%** | **Có** |
| `R_LEDGER_MATCH` | Nhất quán | Amount order khớp amount ledger đúng snapshot/currency, trong tolerance đã duyệt? | **25%** | **Có** |
| **Tổng** | | | **100%** | |

**Giới hạn:** đây là mô hình điểm **được đặt ra để học**, không phải chuẩn ngành. Trọng số 40/35/25 và rule severity cần được data owner, data consumer và bộ phận rủi ro phê duyệt trong triển khai thật. Chúng không đo hết mọi chiều chất lượng: uniqueness, timeliness, accuracy có thể cần rule riêng **và** quality gate riêng dù không nằm trong weighted score này.

### 3.1. Ma trận kết quả cuối

| Order kỳ vọng | `R_CUSTOMER_KEY` | `R_AMOUNT_VALID` | `R_LEDGER_MATCH` | Bằng chứng/sự kiện |
|---|---|---|---|---|
| `O01` | PASS | PASS | PASS | Bộ chứng từ đối chiếu đạt. |
| `O02` | PASS | PASS | PASS | Bộ chứng từ đối chiếu đạt. |
| `O03` | PASS | PASS | PASS | Bộ chứng từ đối chiếu đạt. |
| `O04` | PASS | PASS | PASS | Bộ chứng từ đối chiếu đạt. |
| `O05` | PASS | PASS | PASS | Bộ chứng từ đối chiếu đạt. |
| `O06` | PASS | PASS | PASS | Bộ chứng từ đối chiếu đạt. |
| `O07` | PASS | PASS | **FAIL** | Amount order ≠ amount ledger theo tolerance. |
| `O08` | PASS | **FAIL** | NOT_EVALUATED | SALE amount âm; đối soát ledger chưa sẵn sàng. |
| `O09` | **FAIL** | NOT_EVALUATED | NOT_EVALUATED | Thiếu customer key; amount parse bị chặn; ledger chưa đủ watermark. |
| `O10` | **Không có final result** | **Không có final result** | **Không có final result** | Order có trong manifest nhưng chưa đến tại cutoff. |

Ví dụ trên cố ý có **3 FAIL rõ ràng**, **3 NOT_EVALUATED đã ghi** và **3 final results hoàn toàn thiếu**. Khi nói “6 evaluations chưa được đánh giá”, phải nhớ gồm **cả 3 chưa đánh giá có reason lẫn 3 hoàn toàn vắng**; không được xem những bản ghi vắng như `PASS`.

### 3.2. Bảng tổng hợp theo rule

| Rule | Expected | PASS | FAIL | NOT_EVALUATED/thiếu | Evaluated |
|---|---:|---:|---:|---:|---:|
| `R_CUSTOMER_KEY` | 10 | 8 | 1 | 1 | 9 |
| `R_AMOUNT_VALID` | 10 | 7 | 1 | 2 | 8 |
| `R_LEDGER_MATCH` | 10 | 6 | 1 | 3 | 7 |
| **Tổng lượt kiểm tra** | **30** | **21** | **3** | **6** | **24** |

Đây là **số lượt rule evaluations**, không phải số logical orders. Một order có thể góp vào nhiều rule; vì vậy `21 PASS` **không có nghĩa có 21 đơn đạt**, vì expected chỉ 10 đơn. Muốn tính tỷ lệ đơn đạt **tất cả** rule, cần một metric **record-level conjunction** với điều kiện đủ coverage từng rule; không suy bằng `SUM(PASS)`.

### 3.3. Những sự thật có thể công bố ngay

1. Có **10 orders expected** và **9 orders có ít nhất một final result**; `O10` chưa có.
2. Có **24/30** rule evaluations được kết luận PASS/FAIL.
3. Có **3 FAIL** độc lập ở O07, O08, O09, mỗi FAIL có rule và reason code cụ thể.
4. Có **6 rule evaluations chưa kết luận**, trong đó 3 là missing final results của O10.
5. Các lỗi amount/ledger có severity critical; một composite score cao không được phép xóa hoặc bỏ qua những FAIL ấy.

## 4. Tính điểm cùng độ bao phủ và giới hạn logic

Ký hiệu theo rule `r`:

- `N_r`: số applicable evaluations kỳ vọng;
- `P_r`: số PASS đã xác nhận;
- `F_r`: số FAIL đã xác nhận;
- `E_r=P_r+F_r`: số evaluated;
- `U_r=N_r-E_r`: chưa đánh giá hoặc thiếu final result;
- `w_r`: trọng số đã phê duyệt, `w_r>0` và `Σw_r=1`.

### 4.1. Rule pass rate trên các trường hợp đã đánh giá

\[
s_r=\frac{P_r}{E_r}\quad(E_r>0).
\]

| Rule | `s_r` | Kết quả |
|---|---|---:|
| CUSTOMER_KEY | `8/9` | **88,89%** |
| AMOUNT_VALID | `7/8` | **87,50%** |
| LEDGER_MATCH | `6/7` | **85,71%** |

Nếu một rule có `E_r=0`, `s_r` **không xác định**. Không được tự gán 0% hoặc 100% để giữ phép tính, và không được loại rule khỏi weighted average mà **âm thầm tái chuẩn hóa** trọng số sang các rule còn lại. Phải ghi `SCORE_NOT_EVALUATED` cho mô hình điểm này hoặc áp policy fallback đã được duyệt, công bố rõ rule bị loại và cách tính mới.

### 4.2. Weighted quality score trên phần đã đánh giá

\[
S_{\mathrm{evaluated}}=
\sum_r w_r s_r.
\]

\[
S_{\mathrm{evaluated}}=
0{,}40\frac89
+0{,}35\frac78
+0{,}25\frac67
\approx\boxed{87{,}61\%}.
\]

Đây là **trung bình trọng số theo rule của tỷ lệ PASS trong phần đã đánh giá**, không phải “87,61% toàn bộ dữ liệu đã đúng”. Mỗi rule có một mẫu số `E_r` khác nhau. Nếu dữ liệu chưa đánh giá không xuất hiện ngẫu nhiên, điểm này có thể lệch so với chất lượng sau khi kiểm đủ.

### 4.3. Coverage theo từng rule và coverage có trọng số

\[
c_r=\frac{E_r}{N_r}.
\]

| Rule | Coverage | Kết quả |
|---|---|---:|
| CUSTOMER_KEY | `9/10` | **90%** |
| AMOUNT_VALID | `8/10` | **80%** |
| LEDGER_MATCH | `7/10` | **70%** |

\[
C_{\mathrm{weighted}}=\sum_rw_rc_r
=0{,}40(0{,}9)+0{,}35(0{,}8)+0{,}25(0{,}7)
=\boxed{81{,}50\%}.
\]

Coverage **không** được tính bằng `PASS/N` vì FAIL đã được đánh giá rồi. `C=81,50%` trong ví dụ là *weighted rule-evaluation coverage*, không có nghĩa “81,5% orders hoàn chỉnh”. Cũng nên công bố **24/30=80% lượt đánh giá không trọng số**; hai tỷ lệ khác nhau do mô hình trọng số.

### 4.4. Confirmed pass và khoảng giới hạn nếu phần còn lại là PASS/FAIL

Để tránh một điểm có coverage thấp bị diễn giải quá mạnh, báo thêm:

\[
L=\sum_r w_r\frac{P_r}{N_r}
=0{,}40\frac8{10}
+0{,}35\frac7{10}
+0{,}25\frac6{10}
=\boxed{71{,}50\%}.
\]

`L` là **weighted confirmed-pass fraction trên expected**, không phải kết luận rằng phần chưa đánh giá đều FAIL.

Nếu **mọi applicable evaluation chưa đánh giá về sau chỉ nhận PASS hoặc FAIL**, và **không thay đổi population, rule, weight hay các kết quả đã xác nhận**, điểm cuối theo expected được chặn trong khoảng:

\[
L\le S_{\mathrm{final}}\le
H=\sum_rw_r\frac{P_r+U_r}{N_r}.
\]

\[
H=0{,}40\frac9{10}
+0{,}35\frac9{10}
+0{,}25\frac9{10}
=\boxed{90{,}00\%}.
\]

Như vậy, dưới các giả định trên:

\[
\boxed{S_{\mathrm{final}}\in[71{,}50\%,\,90{,}00\%]}.
\]

Đây là **khoảng giới hạn đại số**, **không phải confidence interval 95%** hay dự báo xác suất. Nếu sau này discovered records làm đổi expected population, rule applicability hoặc sửa các kết quả trước, khoảng phải được **tính lại bằng một run/version mới**.

### 4.5. Những metric không được gộp chung

| Metric | Phép tính | Giá trị trong ví dụ | Tuyên bố đúng |
|---|---|---:|---|
| Evaluated score | `Σ w(P/E)` | **87,61%** | Tỷ lệ pass đã đánh giá, tổng hợp có trọng số theo rule. |
| Weighted evaluation coverage | `Σ w(E/N)` | **81,50%** | Mức thực hiện đánh giá theo trọng số. |
| Unweighted evaluation coverage | `ΣE/ΣN` | **80,00%** | 24/30 lượt đánh giá đã có kết luận. |
| Weighted confirmed-pass fraction | `Σ w(P/N)` | **71,50%** | Phần tối thiểu đã chứng nhận PASS trên expected. |
| Upper logical bound | `Σw((P+U)/N)` | **90,00%** | Giá trị cao nhất nếu toàn bộ chưa đánh giá cuối cùng PASS. |
| Critical FAIL count | `Σ F_r` trên critical rules | **2** | Hai vi phạm critical đã phát hiện ở hai rule. |
| Order presence in result set | Order có ít nhất một final result / expected orders | **9/10 = 90%** | Không đồng nghĩa mỗi order đã được đánh giá đủ 3 rule. |

**Không so một dataset có score 92%, coverage 50% với dataset score 90%, coverage 99% và tuyên bố dataset đầu “tốt hơn” nếu chưa biết chính sách, bộ rule, severity, expected population và tác động của các kết quả bị thiếu.**

## 5. Khi nào điểm được xem là chính thức?

Điểm phải có **trạng thái đánh giá** và **trạng thái công bố** riêng:

| Loại | Ý nghĩa |
|---|---|
| `CALCULABLE_PROVISIONAL` | Có thể tính score trên phần evaluated, nhưng chưa đạt điều kiện công bố như chất lượng toàn tập. |
| `SCORE_NOT_EVALUATED` | Có rule bắt buộc chưa có mẫu đánh giá hoặc model/expected scope không hợp lệ. |
| `EVALUATED_COMPLETE` | Toàn bộ applicable evaluations có kết luận PASS/FAIL theo contract. |
| `HOLD_FOR_REVIEW` | Có coverage thiếu, lỗi critical hoặc evidence chưa đủ. |
| `BLOCK_PUBLISH` | Quality gate rủi ro cao không cho xuất bản dữ liệu tiêu thụ. |
| `PUBLISHED_WITH_LIMITATIONS` | Business cho phép bản provisional với nhãn coverage và điều kiện rõ. |
| `CERTIFIED` | Chỉ khi đáp ứng **tất cả** chính sách chứng nhận đã phê duyệt, không chỉ threshold score. |

**Chính sách gate minh họa** (không phải chuẩn bắt buộc cho mọi tổ chức):

- `score_observed >= 90%`.
- `weighted_coverage >= 95%`.
- `coverage >= 95%` cho **từng** critical rule.
- Không có `FAIL` critical chưa được xử lý/quyết định theo policy.
- Không có thiếu batch quá SLA, snapshot chưa chốt hoặc rule version không đồng nhất.
- Toàn bộ `FAIL` critical và waiver có evidence, reason, owner và audit log.

Với dataset:

- Score **87,61%**, thấp hơn 90%.
- Weighted coverage **81,50%**, thấp hơn 95%.
- Coverage của hai critical rules lần lượt **80%** và **70%**.
- Có **2 critical FAIL** với bằng chứng cần xử lý.

Do đó **không đủ điều kiện CERTIFIED**; phù hợp nhất là **`BLOCK_PUBLISH` hoặc `HOLD_FOR_REVIEW` theo tác động consumer**. Vẫn có thể công bố bảng số liệu **nội bộ** dạng provisional kèm mẫu số, coverage và lý do; không được hiển thị điểm 87,61% như chứng nhận tất cả order đạt.

### 5.1. Bỏ qua điểm tổng khi rule trọng yếu thất bại

Một ví dụ khác: 99% bản ghi qua các rule định dạng, nhưng một bản ghi chuyển tiền có sai tài khoản người nhận. Weighted score có thể cao; tuy nhiên **critical accuracy/reference integrity rule** cần chặn record hay partition ảnh hưởng, không để trọng số nhỏ của rule ấy làm mờ rủi ro.

Điểm là **cơ chế tổng hợp tín hiệu**, không thay thế kiểm soát bắt buộc, quy định an toàn/độ chính xác hoặc phê duyệt phát hành.

## 6. Công bố bằng chứng lỗi: đi từ tổng số FAIL đến bản ghi có thể xử lý

Một số `failed_count = 3` chỉ là tín hiệu thống kê. Để sửa lỗi và chứng minh hệ thống đáng tin, mỗi `FAIL` cần **reason code, rule version, phạm vi đánh giá và tham chiếu bằng chứng**. Khi dữ liệu chưa được đánh giá, cũng phải giải thích **vì sao và ai chịu trách nhiệm**.

### 6.1. Reason codes của bộ dữ liệu mẫu

| Order | Rule | Outcome | Reason code | Evidence reference minh họa | Hành động |
|---|---|---|---|---|---|
| O07 | `R_LEDGER_MATCH` | FAIL | `AMOUNT_LEDGER_MISMATCH` | `ev-ledger-o07` | Đối soát amount, currency, snapshot và tolerance. |
| O08 | `R_AMOUNT_VALID` | FAIL | `NEGATIVE_SALE_AMOUNT` | `ev-amount-o08` | Xác minh giao dịch SALE hay REFUND, sửa nguồn nếu sai. |
| O09 | `R_CUSTOMER_KEY` | FAIL | `MISSING_CUSTOMER_KEY` | `ev-key-o09` | Truy vết producer/mapping, không tạo ID giả. |
| O08 | `R_LEDGER_MATCH` | NOT_EVALUATED | `LEDGER_WATERMARK_PENDING` | `audit-ledger-o08` | Đợi watermark/cutoff theo SLA; theo dõi nguồn. |
| O09 | `R_AMOUNT_VALID` | NOT_EVALUATED | `AMOUNT_PARSE_BLOCKED` | `audit-parse-o09` | Điều tra encoding/schema, ghi rule khác nếu có input validity FAIL. |
| O09 | `R_LEDGER_MATCH` | NOT_EVALUATED | `LEDGER_WATERMARK_PENDING` | `audit-ledger-o09` | Đợi ledger snapshot, không kết luận khớp/không khớp. |
| O10 | *Cả ba rule* | **Không có kết quả** | `MISSING_FINAL_RESULT` (suy từ đối soát manifest) | `manifest-o10` | Tìm thiếu receipt, partition hoặc job; không ghi PASS tự động. |

Các mã `ev-...` là **ID minh họa**, không phải đường dẫn file thật. Bằng chứng production phải được lưu tại kho được phân quyền, có checksum/reference và retention policy.

**Nguyên tắc phân biệt:** `FAIL` cần đủ chứng cứ rằng **điều kiện của rule bị vi phạm**. `NOT_EVALUATED` cần bằng chứng rằng **quá trình đánh giá bị ngăn/hoãn**, không phải chứng cứ dữ liệu đúng hoặc sai. Một event thiếu receipt có thể kích hoạt `DQ-SOURCE-PRESENCE = FAIL` sau SLA, nhưng từng rule của amount/ledger vẫn `NOT_EVALUATED`.

### 6.2. Schema kết quả và bằng chứng

```text
dq_rule_results_final(
  run_id,
  source_system,
  tenant_id,
  logical_order_id,
  rule_id,
  rule_version,
  outcome,               -- PASS / FAIL / NOT_EVALUATED
  reason_code,
  evidence_ref,
  evaluator_version,
  checked_at,
  input_snapshot_id,
  reference_snapshot_id,
  source_event_version,
  owner
)

dq_evidence_registry(
  evidence_ref,
  evidence_type,
  rule_id,
  record_scope_ref,
  secure_uri,
  checksum,
  captured_at,
  retention_class,
  access_policy_id
)
```

Các trường cần có ý nghĩa chính xác:

- `logical_order_id` là **khóa truy vết** phù hợp grain, không phải bằng chứng danh tính khách hàng.
- `outcome=FAIL` phải có `reason_code`; `evidence_ref` cần trỏ tới bằng chứng thật hoặc có ngoại lệ evidence policy có ký duyệt. Dùng null không có giải trình là **lỗi audit**.
- `rule_version` mô tả chính xác điều kiện; `score_model_version` mô tả trọng số và cách tổng hợp; hai version này **khác nhau**.
- `checked_at` là lúc evaluator chạy; `source_event_time`, `ingested_at` và `knowledge_cutoff` có thể khác nhau.
- `input_snapshot_id` và `reference_snapshot_id` quan trọng với consistency/referential checks: không so đơn 10:00 với ledger 09:00 rồi kết luận sai nếu watermark chưa đạt.
- `evidence_ref` không thay thế việc kiểm tra nguồn có thẩm quyền; nó giúp tìm và xác minh chứng cứ đúng lúc.

### 6.3. Bằng chứng nên đủ để tái hiện, không chứa quá nhiều dữ liệu nhạy cảm

Với `AMOUNT_LEDGER_MISMATCH`, evidence có thể lưu:

```json
{
  "evidence_ref": "ev-ledger-o07",
  "rule_id": "R_LEDGER_MATCH",
  "rule_version": "2026-12-v1",
  "logical_order_id": "O07",
  "input_snapshot_id": "order-snapshot-A",
  "reference_snapshot_id": "ledger-snapshot-A",
  "observed_order_amount": "200.00",
  "observed_ledger_amount": "205.00",
  "currency": "VND",
  "absolute_difference": "5.00",
  "allowed_tolerance": "0.00",
  "reason_code": "AMOUNT_LEDGER_MISMATCH",
  "checked_at": "2026-12-10T03:00:00Z",
  "source_trace_ref": "trace-o07"
}
```

Đây là **mẫu minh họa**; trong thực tế có thể không nên nhúng trực tiếp amount hay ID nhạy cảm vào một dashboard công khai. Lưu raw và bằng chứng tại kho có ACL, masking/tokenization và audit log truy cập; bảng summary chỉ lưu reason, số đếm và `evidence_ref` có phân quyền.

Một chứng cứ tốt cần cho phép reviewer hỏi: **nguồn nào nói gì, ở thời điểm nào, theo rule/tolerance nào, dựa vào snapshot nào, và vì sao được kết luận FAIL?** Không cần lưu vô thời hạn PII chỉ để chứng minh điểm.

### 6.4. Top lỗi và nguyên nhân không đồng nghĩa

| Lỗi được ghi | Có thể là lỗi nghiệp vụ gốc? | Cần kiểm chứng |
|---|---|---|
| `MISSING_CUSTOMER_KEY` | Có thể producer bỏ trường hoặc mapping nhầm. | Schema, contract, source event và ETL lineage. |
| `NEGATIVE_SALE_AMOUNT` | Có thể SALE sai dấu hoặc event lẽ ra là REFUND. | `event_type`, hóa đơn/correction, tài liệu nguồn. |
| `AMOUNT_LEDGER_MISMATCH` | Có thể amount sai, ledger chậm hoặc currency/tax khác nghĩa. | Cùng snapshot, rounding, tax, refund và cutoff. |
| `LEDGER_WATERMARK_PENDING` | Chưa phải lỗi dữ liệu xác định. | Availability, allowed lateness, SLA của tham chiếu. |
| `MISSING_FINAL_RESULT` | Có thể job dừng, batch thiếu, filter sai. | Expected manifest, worker logs, retry/timeout. |

Một reason code giúp **ưu tiên kiểm tra**, nhưng không đủ để kết luận nguyên nhân gốc. Phân biệt `rule_failure_reason` và `root_cause_classification`; loại thứ hai cần owner phê duyệt sau điều tra.

### 6.5. Waiver và ngoại lệ không được làm biến mất lỗi

Nếu business chấp thuận tạm một `FAIL` do ngoại lệ có hiệu lực:

1. Giữ kết quả `FAIL` và evidence gốc.
2. Lưu `waiver_id, approved_by, reason, affected_scope, valid_from/valid_to`.
3. Công bố riêng `raw_score` và, nếu chính sách cho phép, một `decision-adjusted_status`.
4. Không tự chuyển PASS chỉ vì có waiver, không thay lịch sử result.
5. Hết hạn waiver phải được theo dõi và có kết luận mới.

**Đừng định nghĩa score là `100% − số ticket còn mở`**: ticket có thể đã đóng vì chấp nhận rủi ro, không phải vì dữ liệu được sửa đúng.

## 7. PostgreSQL: bài tính điểm tự chứa, có cả missing results

Truy vấn chạy độc lập dưới đây mô phỏng đúng 10 expected orders và ba rule. Nó tạo **population kỳ vọng 30 cặp** bằng `CROSS JOIN`, rồi **LEFT JOIN** vào 27 kết quả cuối đã quan sát. Vì vậy `O10` vẫn xuất hiện như ba trường hợp không có final result.

### 7.1. Một câu SQL tính rule-level và overall metrics

```sql
WITH
expected_orders(order_id) AS (
    VALUES
        ('O01'::text), ('O02'), ('O03'), ('O04'), ('O05'),
        ('O06'), ('O07'), ('O08'), ('O09'), ('O10')
),
rule_catalog(rule_id, dimension, weight, is_critical) AS (
    VALUES
        ('R_CUSTOMER_KEY'::text, 'COMPLETENESS'::text,
         0.40::numeric, false),
        ('R_AMOUNT_VALID', 'VALIDITY', 0.35::numeric, true),
        ('R_LEDGER_MATCH', 'CONSISTENCY', 0.25::numeric, true)
),
input_status(
    order_id, customer_result, amount_result, ledger_result
) AS (
    VALUES
        ('O01'::text, 'PASS'::text, 'PASS'::text, 'PASS'::text),
        ('O02', 'PASS', 'PASS', 'PASS'),
        ('O03', 'PASS', 'PASS', 'PASS'),
        ('O04', 'PASS', 'PASS', 'PASS'),
        ('O05', 'PASS', 'PASS', 'PASS'),
        ('O06', 'PASS', 'PASS', 'PASS'),
        ('O07', 'PASS', 'PASS', 'FAIL'),
        ('O08', 'PASS', 'FAIL', 'NOT_EVALUATED'),
        ('O09', 'FAIL', 'NOT_EVALUATED', 'NOT_EVALUATED')
    -- O10 không có dòng final result.
),
observed_results AS (
    SELECT
        i.order_id, v.rule_id, v.outcome,
        CASE
            WHEN i.order_id = 'O07'
             AND v.rule_id = 'R_LEDGER_MATCH'
                THEN 'AMOUNT_LEDGER_MISMATCH'
            WHEN i.order_id = 'O08'
             AND v.rule_id = 'R_AMOUNT_VALID'
                THEN 'NEGATIVE_SALE_AMOUNT'
            WHEN i.order_id = 'O09'
             AND v.rule_id = 'R_CUSTOMER_KEY'
                THEN 'MISSING_CUSTOMER_KEY'
            WHEN v.outcome = 'NOT_EVALUATED'
             AND v.rule_id = 'R_AMOUNT_VALID'
                THEN 'AMOUNT_PARSE_BLOCKED'
            WHEN v.outcome = 'NOT_EVALUATED'
             AND v.rule_id = 'R_LEDGER_MATCH'
                THEN 'LEDGER_WATERMARK_PENDING'
            ELSE 'OK'
        END AS reason_code,
        CASE
            WHEN i.order_id = 'O07'
             AND v.rule_id = 'R_LEDGER_MATCH'
                THEN 'ev-ledger-o07'
            WHEN i.order_id = 'O08'
             AND v.rule_id = 'R_AMOUNT_VALID'
                THEN 'ev-amount-o08'
            WHEN i.order_id = 'O09'
             AND v.rule_id = 'R_CUSTOMER_KEY'
                THEN 'ev-key-o09'
            ELSE NULL
        END AS evidence_ref
    FROM input_status AS i
    CROSS JOIN LATERAL (
        VALUES
            ('R_CUSTOMER_KEY'::text, i.customer_result),
            ('R_AMOUNT_VALID', i.amount_result),
            ('R_LEDGER_MATCH', i.ledger_result)
    ) AS v(rule_id, outcome)
),
applicable AS (
    SELECT e.order_id, r.rule_id, r.dimension,
           r.weight, r.is_critical
    FROM expected_orders AS e
    CROSS JOIN rule_catalog AS r
),
evaluations AS (
    SELECT
        a.order_id, a.rule_id, a.dimension,
        a.weight, a.is_critical,
        o.outcome, o.reason_code, o.evidence_ref
    FROM applicable AS a
    LEFT JOIN observed_results AS o
      ON o.order_id = a.order_id
     AND o.rule_id = a.rule_id
),
by_rule AS (
    SELECT
        rule_id, dimension, weight, is_critical,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_n,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_n,
        COUNT(*) FILTER (
            WHERE outcome IN ('PASS', 'FAIL')
        ) AS evaluated_n,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED' OR outcome IS NULL
        ) AS not_evaluated_n,
        COUNT(*) FILTER (
            WHERE outcome IS NULL
        ) AS missing_result_n,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
              AND (reason_code IS NULL OR evidence_ref IS NULL)
        ) AS fail_without_evidence_n
    FROM evaluations
    GROUP BY rule_id, dimension, weight, is_critical
),
overall AS (
    SELECT
        SUM(expected_n) AS expected_evaluations,
        SUM(evaluated_n) AS evaluated_evaluations,
        SUM(pass_n) AS pass_evaluations,
        SUM(fail_n) AS fail_evaluations,
        SUM(not_evaluated_n) AS not_evaluated_evaluations,
        SUM(missing_result_n) AS missing_final_evaluations,
        SUM(weight) AS sum_of_weights,
        CASE
            WHEN BOOL_AND(evaluated_n > 0)
            THEN SUM(
                weight * pass_n::numeric / NULLIF(evaluated_n, 0)
            )
            ELSE NULL::numeric
        END AS evaluated_weighted_score,
        SUM(
            weight * evaluated_n::numeric / NULLIF(expected_n, 0)
        ) AS weighted_coverage,
        SUM(
            weight * pass_n::numeric / NULLIF(expected_n, 0)
        ) AS confirmed_pass_lower,
        SUM(
            weight * (pass_n + not_evaluated_n)::numeric /
                NULLIF(expected_n, 0)
        ) AS optimistic_upper,
        SUM(fail_n) FILTER (
            WHERE is_critical
        ) AS critical_fail_n,
        SUM(fail_without_evidence_n) AS fail_missing_evidence_n
    FROM by_rule
)
SELECT
    r.rule_id, r.dimension, r.weight, r.is_critical,
    r.expected_n, r.pass_n, r.fail_n,
    r.evaluated_n, r.not_evaluated_n,
    r.missing_result_n, r.fail_without_evidence_n,
    ROUND(
        100 * r.pass_n::numeric / NULLIF(r.evaluated_n, 0), 2
    ) AS rule_pass_pct,
    ROUND(
        100 * r.evaluated_n::numeric / NULLIF(r.expected_n, 0), 2
    ) AS rule_coverage_pct,
    ROUND(100 * o.evaluated_weighted_score, 2)
        AS provisional_score_pct,
    ROUND(100 * o.weighted_coverage, 2)
        AS weighted_coverage_pct,
    ROUND(100 * o.confirmed_pass_lower, 2)
        AS confirmed_lower_pct,
    ROUND(100 * o.optimistic_upper, 2)
        AS possible_upper_pct,
    o.expected_evaluations,
    o.evaluated_evaluations,
    o.missing_final_evaluations,
    o.critical_fail_n,
    o.fail_missing_evidence_n,
    CASE
        WHEN o.sum_of_weights <> 1
            THEN 'INVALID_SCORE_MODEL'
        WHEN o.critical_fail_n > 0
            THEN 'BLOCK_CRITICAL_FAILURE'
        WHEN o.fail_missing_evidence_n > 0
            THEN 'HOLD_MISSING_EVIDENCE'
        WHEN o.evaluated_weighted_score IS NULL
            THEN 'SCORE_NOT_EVALUATED'
        WHEN o.weighted_coverage < 0.95
            THEN 'HOLD_LOW_COVERAGE'
        WHEN EXISTS (
            SELECT 1 FROM by_rule AS cr
            WHERE cr.is_critical
              AND cr.evaluated_n::numeric /
                  NULLIF(cr.expected_n, 0) < 0.95
        ) THEN 'HOLD_CRITICAL_COVERAGE'
        WHEN o.evaluated_weighted_score < 0.90
            THEN 'HOLD_LOW_SCORE'
        ELSE 'ELIGIBLE_FOR_FURTHER_APPROVAL'
    END AS gate_decision
FROM by_rule AS r
CROSS JOIN overall AS o
ORDER BY r.rule_id;
```

### 7.2. Đọc đúng kết quả

Truy vấn trả ba hàng rule-level. Các trường overall **lặp lại trên ba hàng** vì `CROSS JOIN overall`; dashboard không được SUM các giá trị overall lặp ấy lần nữa.

| Rule | PASS / FAIL / Unassessed | Rule pass | Coverage |
|---|---|---:|---:|
| R_CUSTOMER_KEY | 8 / 1 / 1 | **88,89%** | **90%** |
| R_AMOUNT_VALID | 7 / 1 / 2 | **87,50%** | **80%** |
| R_LEDGER_MATCH | 6 / 1 / 3 | **85,71%** | **70%** |

Các trường overall:

| Metric | Giá trị |
|---|---:|
| `expected_evaluations` | 30 |
| `evaluated_evaluations` | 24 |
| `missing_final_evaluations` | 3 |
| `critical_fail_n` | 2 |
| `fail_missing_evidence_n` | 0 |
| `provisional_score_pct` | **87,61** |
| `weighted_coverage_pct` | **81,50** |
| `confirmed_lower_pct` | **71,50** |
| `possible_upper_pct` | **90,00** |
| `gate_decision` | **BLOCK_CRITICAL_FAILURE** |

### 7.3. Những giả định SQL phải nói rõ

1. `rule_catalog` có tổng trọng số **1,00** và không có rule trùng ID; thực tế phải có **preflight cấu hình** trước khi dùng, không để một catalog rỗng được suy là đạt.
2. `observed_results` có tối đa **một final outcome** trên mỗi `(order,rule)`. Nếu có retries/attempts, phải lọc tới bảng final có uniqueness trước khi JOIN.
3. `CROSS JOIN` giữa **expected** và **rules** chỉ đúng vì cả ba rules áp cho cả 10 orders. Với rule có applicability riêng, dùng **applicability manifest** đúng key.
4. `LEFT JOIN` giữ `O10`. Nếu dùng `INNER JOIN`, expected evaluations giảm từ 30 còn 27 và coverage có thể bị báo cao giả.
5. `FAIL` được kiểm tra reason/evidence; production còn phải kiểm tra **evidence reference tồn tại và accessible**, không chỉ khác NULL.
6. `BLOCK_CRITICAL_FAILURE` ưu tiên hơn thiếu coverage; gate vẫn nên trả **đầy đủ danh sách lý do** (critical FAIL, coverage thấp, score dưới ngưỡng), không chỉ một chuỗi lý do đầu tiên.
7. Những số `71,50–90,00%` chỉ là bounds theo mô hình PASS/FAIL và expected cố định, không phải khoảng tin cậy 95%.

## 8. PostgreSQL: tạo điểm từ dữ liệu production có manifest

Khi dữ liệu đến từ nhiều nguồn, tránh xây score bằng cách `AVG(CASE WHEN outcome='PASS' THEN 1 ELSE 0 END)` trên bảng results rồi coi đó là tỷ lệ expected. Lệnh ấy **không biết các evaluations chưa có dòng kết quả**.

Giả sử có ba bảng đã được quản trị:

```text
dq_expected_applicability(
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, applicability_version
)

dq_rule_results_final(
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, outcome,
    reason_code, evidence_ref, checked_at
)

dq_score_model_rules(
    score_model_version, rule_id, rule_version,
    weight, critical, valid_from, valid_to
)
```

**Grain và uniqueness bắt buộc**:

- Expected applicability là một dòng trên `(run_id, source_system, tenant_id, logical_order_id, rule_id, rule_version)`.
- Final result có tối đa một dòng trên **cùng khóa đó**.
- Score model version xác định một tập `(rule_id,rule_version)` duy nhất, tổng trọng số bằng 1.
- Run phải chọn một score model version có hiệu lực và các rule versions tương thích; không join tất cả lịch sử cấu hình.
- Nếu một rule không áp cho một order, applicability manifest **không có cặp ấy**; phải có logic tạo manifest độc lập với success/failure của evaluator.

### 8.1. Preflight source presence, duplicates và rule results ngoài phạm vi

```sql
-- 1. Duplicate expected applicable keys: phải bằng 0 hàng.
SELECT
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, COUNT(*) AS duplicate_keys
FROM dq_expected_applicability
WHERE run_id = :run_id
GROUP BY
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version
HAVING COUNT(*) > 1;

-- 2. Duplicate final result keys: phải bằng 0 hàng.
SELECT
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, COUNT(*) AS duplicate_results
FROM dq_rule_results_final
WHERE run_id = :run_id
GROUP BY
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version
HAVING COUNT(*) > 1;

-- 3. Kết quả final ngoài applicability: không tự bỏ qua.
SELECT
    f.source_system, f.tenant_id, f.logical_order_id,
    f.rule_id, f.rule_version, f.outcome
FROM dq_rule_results_final AS f
LEFT JOIN dq_expected_applicability AS e
  ON e.run_id = f.run_id
 AND e.source_system = f.source_system
 AND e.tenant_id = f.tenant_id
 AND e.logical_order_id = f.logical_order_id
 AND e.rule_id = f.rule_id
 AND e.rule_version = f.rule_version
WHERE f.run_id = :run_id
  AND e.logical_order_id IS NULL;
```

Đồng thời kiểm tra **null/blank keys**, nguồn mới, expected batch IDs, watermark và số record cần đến từ **manifest độc lập**. Nếu bảng applicability được sinh **chỉ từ các record đã nhận**, những record thiếu cả nguồn không thể đi vào mẫu số — coverage 100% là một ảo giác. Applicability cần xuất phát từ expected manifest và rule contract, không chỉ từ bảng results.

### 8.2. Score theo từng rule, vẫn giữ missing

```sql
WITH model AS (
    SELECT
        rule_id, rule_version, weight, critical
    FROM dq_score_model_rules
    WHERE score_model_version = :score_model_version
      AND valid_from <= :as_of
      AND (valid_to IS NULL OR :as_of < valid_to)
),
eligible AS (
    SELECT e.*
    FROM dq_expected_applicability AS e
    JOIN model AS m
      ON e.rule_id = m.rule_id
     AND e.rule_version = m.rule_version
    WHERE e.run_id = :run_id
),
joined AS (
    SELECT
        e.rule_id, e.rule_version,
        f.outcome, f.reason_code, f.evidence_ref
    FROM eligible AS e
    LEFT JOIN dq_rule_results_final AS f
      ON f.run_id = e.run_id
     AND f.source_system = e.source_system
     AND f.tenant_id = e.tenant_id
     AND f.logical_order_id = e.logical_order_id
     AND f.rule_id = e.rule_id
     AND f.rule_version = e.rule_version
),
counts AS (
    SELECT
        m.rule_id, m.rule_version, m.weight, m.critical,
        COUNT(j.rule_id) AS expected_n,
        COUNT(*) FILTER (WHERE j.outcome = 'PASS') AS pass_n,
        COUNT(*) FILTER (WHERE j.outcome = 'FAIL') AS fail_n,
        COUNT(*) FILTER (
            WHERE j.rule_id IS NOT NULL
              AND (j.outcome = 'NOT_EVALUATED' OR j.outcome IS NULL)
        ) AS not_evaluated_n
    FROM model AS m
    LEFT JOIN joined AS j
      ON j.rule_id = m.rule_id
     AND j.rule_version = m.rule_version
    GROUP BY m.rule_id, m.rule_version, m.weight, m.critical
)
SELECT
    rule_id, rule_version, weight, critical,
    expected_n, pass_n, fail_n,
    not_evaluated_n,
    pass_n + fail_n AS evaluated_n,
    ROUND(
        100 * pass_n::numeric /
        NULLIF(pass_n + fail_n, 0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100 * (pass_n + fail_n)::numeric /
        NULLIF(expected_n, 0), 2
    ) AS evaluation_coverage_pct
FROM counts
ORDER BY rule_id;
```

**Chú ý đúng phạm vi:** nếu một rule trong model **không có applicable records** thì `expected_n=0`; không tự cho 100% coverage. Score model phải xác định cách xử lý `NOT_APPLICABLE_ALL`/rule rỗng trước khi cho điểm tổng. Hãy dùng bảng `counts` để tính weighted score khi mỗi `expected_n>0`, mỗi `evaluated_n>0`, model hợp lệ và input preflight PASS.

### 8.3. Tổng hợp điểm từ bảng counts đã kiểm tra

Đây là **công thức SQL tổng hợp minh họa** khi `validated_rule_counts` là quan hệ có một dòng mỗi rule:

```sql
SELECT
    ROUND(
        100 * SUM(weight * pass_n::numeric /
            NULLIF(pass_n + fail_n, 0)), 2
    ) AS weighted_evaluated_score_pct,
    ROUND(
        100 * SUM(weight * (pass_n + fail_n)::numeric /
            NULLIF(expected_n, 0)), 2
    ) AS weighted_evaluation_coverage_pct,
    ROUND(
        100 * SUM(weight * pass_n::numeric /
            NULLIF(expected_n, 0)), 2
    ) AS weighted_confirmed_lower_pct
FROM validated_rule_counts;
```

**Không chạy độc lập lệnh này trên model chưa kiểm tra.** Nếu một denominator=0, `NULLIF` trả NULL và `SUM` có thể âm thầm bỏ rule, vô tình đổi trọng số hiệu dụng. Phải có preflight **tổng weights = 1, trọng số >0, rule duy nhất, expected>0, evaluated>0**, rồi mới tính score; nếu không đủ thì `SCORE_NOT_EVALUATED` và không công bố một số “tổng” dễ gây hiểu nhầm.

Nếu kết quả rule thay đổi khi source correction đến muộn, lưu **run/version mới**, không cập nhật trực tiếp snapshot đã được công bố mà không có audit. `score_model_version` có thể giữ nguyên trong khi `source_snapshot_id`/`rule_results_version` đổi; hoặc model đổi khiến hai kỳ không thể so trực tiếp.

## 9. Java 17: score engine không bỏ qua kết quả thiếu

Ở cấp service, người học có thể dùng một hàm thuần nhận **expected logical IDs**, **catalog rules có trọng số** và **final results** đã chuẩn hóa. Hàm này không đọc database hay chạy network; nó từ chối duplicate key, thiếu evidence của FAIL và mô hình điểm sai tổng trọng số.

Ví dụ dưới đây dành cho **mọi rule áp cho mọi order**, đúng dataset 10×3 ở mục 3. Với applicability thay đổi theo order type, API production nên nhận một tập `ExpectedEvaluation(recordId,ruleId)` thay vì nhân toàn bộ orders × rules.

### 9.1. Mô hình trạng thái và phép tính

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QualityScorePublisher {
    private static final MathContext MC = MathContext.DECIMAL128;
    private static final BigDecimal ONE = BigDecimal.ONE;
    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal MIN_SCORE = new BigDecimal("0.90");
    private static final BigDecimal MIN_COVERAGE = new BigDecimal("0.95");

    public enum Outcome { PASS, FAIL, NOT_EVALUATED }

    public record Rule(
        String ruleId, BigDecimal weight, boolean critical
    ) {}

    public record FinalEvaluation(
        String recordId, String ruleId,
        Outcome outcome, String reasonCode, String evidenceRef
    ) {}

    private record EvalKey(String recordId, String ruleId) {}

    public record RuleMetrics(
        String ruleId, BigDecimal weight, boolean critical,
        long expected, long passed, long failed,
        long notEvaluatedExplicit, long missingFinal,
        long evaluated,
        BigDecimal passAmongEvaluated,
        BigDecimal coverage,
        BigDecimal confirmedPass,
        BigDecimal optimisticUpper
    ) {}

    public record ScoreReport(
        List<RuleMetrics> rules,
        long expectedEvaluations,
        long evaluatedEvaluations,
        long criticalFailures,
        BigDecimal observedWeightedScore,
        BigDecimal weightedCoverage,
        BigDecimal confirmedLower,
        BigDecimal optimisticUpper,
        String gateDecision
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        if (denominator <= 0) {
            throw new IllegalArgumentException("Invalid denominator");
        }
        return BigDecimal.valueOf(numerator)
            .divide(BigDecimal.valueOf(denominator), MC);
    }

    public static ScoreReport calculate(
        List<String> expectedRecordIds,
        List<Rule> rules,
        List<FinalEvaluation> finalResults
    ) {
        Objects.requireNonNull(expectedRecordIds);
        Objects.requireNonNull(rules);
        Objects.requireNonNull(finalResults);
        if (expectedRecordIds.isEmpty() || rules.isEmpty()) {
            throw new IllegalArgumentException(
                "Missing expected population or rule model");
        }

        Set<String> expected = new HashSet<>();
        for (String recordId : expectedRecordIds) {
            if (!present(recordId) || !expected.add(recordId)) {
                throw new IllegalArgumentException(
                    "Duplicate/blank expected record ID");
            }
        }

        Map<String, Rule> catalog = new HashMap<>();
        BigDecimal totalWeight = BigDecimal.ZERO;
        for (Rule r : rules) {
            Objects.requireNonNull(r);
            if (!present(r.ruleId()) || r.weight() == null
                    || r.weight().signum() <= 0
                    || catalog.putIfAbsent(r.ruleId(), r) != null) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate score rule");
            }
            totalWeight = totalWeight.add(r.weight());
        }
        if (totalWeight.compareTo(ONE) != 0) {
            throw new IllegalArgumentException(
                "Score weights must sum to exactly 1");
        }

        Map<EvalKey, FinalEvaluation> finalByKey = new HashMap<>();
        for (FinalEvaluation result : finalResults) {
            Objects.requireNonNull(result);
            if (!expected.contains(result.recordId())
                    || !catalog.containsKey(result.ruleId())
                    || result.outcome() == null) {
                throw new IllegalArgumentException(
                    "Unexpected scope or invalid outcome");
            }
            if (result.outcome() == Outcome.FAIL
                    && (!present(result.reasonCode())
                        || !present(result.evidenceRef()))) {
                throw new IllegalArgumentException(
                    "FAIL without reason/evidence");
            }
            if (result.outcome() == Outcome.NOT_EVALUATED
                    && !present(result.reasonCode())) {
                throw new IllegalArgumentException(
                    "NOT_EVALUATED without reason");
            }
            EvalKey key = new EvalKey(
                result.recordId(), result.ruleId());
            if (finalByKey.putIfAbsent(key, result) != null) {
                throw new IllegalArgumentException(
                    "Duplicate final result: " + key);
            }
        }

        List<Rule> sortedRules = rules.stream()
            .sorted(Comparator.comparing(Rule::ruleId))
            .toList();
        List<RuleMetrics> output = new ArrayList<>();

        BigDecimal observedScore = BigDecimal.ZERO;
        BigDecimal weightedCoverage = BigDecimal.ZERO;
        BigDecimal lower = BigDecimal.ZERO;
        BigDecimal upper = BigDecimal.ZERO;
        boolean scoreCalculable = true;
        boolean criticalCoverageLow = false;
        long criticalFailures = 0;
        long evaluatedTotal = 0;

        for (Rule rule : sortedRules) {
            long passed = 0;
            long failed = 0;
            long explicitPending = 0;
            long missingFinal = 0;

            for (String recordId : expected) {
                FinalEvaluation result = finalByKey.get(
                    new EvalKey(recordId, rule.ruleId()));
                if (result == null) {
                    missingFinal++;
                } else {
                    switch (result.outcome()) {
                        case PASS -> passed++;
                        case FAIL -> failed++;
                        case NOT_EVALUATED -> explicitPending++;
                    }
                }
            }

            long evaluated = passed + failed;
            long expectedN = expected.size();
            long notEvaluatedN = explicitPending + missingFinal;
            if (evaluated + notEvaluatedN != expectedN) {
                throw new IllegalStateException(
                    "Unaccounted expected evaluations");
            }

            BigDecimal coverage = ratio(evaluated, expectedN);
            BigDecimal confirmed = ratio(passed, expectedN);
            BigDecimal possibleUpper = ratio(
                passed + notEvaluatedN, expectedN);
            BigDecimal passRate = evaluated > 0
                ? ratio(passed, evaluated) : null;

            if (passRate == null) {
                scoreCalculable = false;
            } else {
                observedScore = observedScore.add(
                    rule.weight().multiply(passRate, MC));
            }
            weightedCoverage = weightedCoverage.add(
                rule.weight().multiply(coverage, MC));
            lower = lower.add(
                rule.weight().multiply(confirmed, MC));
            upper = upper.add(
                rule.weight().multiply(possibleUpper, MC));
            evaluatedTotal += evaluated;

            if (rule.critical()) {
                criticalFailures += failed;
                if (coverage.compareTo(MIN_COVERAGE) < 0) {
                    criticalCoverageLow = true;
                }
            }
            output.add(new RuleMetrics(
                rule.ruleId(), rule.weight(), rule.critical(),
                expectedN, passed, failed,
                explicitPending, missingFinal, evaluated,
                passRate, coverage, confirmed, possibleUpper));
        }

        BigDecimal displayScore = scoreCalculable
            ? observedScore : null;
        String gate;
        if (criticalFailures > 0) {
            gate = "BLOCK_CRITICAL_FAILURE";
        } else if (!scoreCalculable) {
            gate = "SCORE_NOT_EVALUATED";
        } else if (weightedCoverage.compareTo(MIN_COVERAGE) < 0
                || criticalCoverageLow) {
            gate = "HOLD_LOW_COVERAGE";
        } else if (displayScore.compareTo(MIN_SCORE) < 0) {
            gate = "HOLD_LOW_SCORE";
        } else {
            gate = "ELIGIBLE_FOR_FURTHER_APPROVAL";
        }

        return new ScoreReport(
            List.copyOf(output),
            (long) expected.size() * rules.size(),
            evaluatedTotal,
            criticalFailures, displayScore,
            weightedCoverage, lower, upper, gate);
    }

    public static String percent(BigDecimal fraction) {
        if (fraction == null) return "N/A";
        return fraction.multiply(HUNDRED)
            .setScale(2, RoundingMode.HALF_UP)
            .toPlainString() + "%";
    }
}
```

### 9.2. Chạy ví dụ 10 orders và 3 rule

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

class QualityScoreDemo {
    static final String CUSTOMER = "R_CUSTOMER_KEY";
    static final String AMOUNT = "R_AMOUNT_VALID";
    static final String LEDGER = "R_LEDGER_MATCH";

    static QualityScorePublisher.FinalEvaluation result(
        String orderId, String ruleId,
        QualityScorePublisher.Outcome outcome,
        String reason, String evidence
    ) {
        return new QualityScorePublisher.FinalEvaluation(
            orderId, ruleId, outcome, reason, evidence);
    }

    public static void main(String[] args) {
        var PASS = QualityScorePublisher.Outcome.PASS;
        var FAIL = QualityScorePublisher.Outcome.FAIL;
        var PENDING = QualityScorePublisher.Outcome.NOT_EVALUATED;

        var rules = List.of(
            new QualityScorePublisher.Rule(
                CUSTOMER, new BigDecimal("0.40"), false),
            new QualityScorePublisher.Rule(
                AMOUNT, new BigDecimal("0.35"), true),
            new QualityScorePublisher.Rule(
                LEDGER, new BigDecimal("0.25"), true)
        );
        List<String> expected = new ArrayList<>();
        List<QualityScorePublisher.FinalEvaluation> results =
            new ArrayList<>();

        for (int i = 1; i <= 10; i++) {
            expected.add(String.format(Locale.ROOT, "O%02d", i));
        }
        for (int i = 1; i <= 6; i++) {
            String id = expected.get(i - 1);
            for (var rule : rules) {
                results.add(result(
                    id, rule.ruleId(), PASS, "OK", null));
            }
        }

        results.add(result("O07", CUSTOMER, PASS, "OK", null));
        results.add(result("O07", AMOUNT, PASS, "OK", null));
        results.add(result("O07", LEDGER, FAIL,
            "AMOUNT_LEDGER_MISMATCH", "ev-ledger-o07"));

        results.add(result("O08", CUSTOMER, PASS, "OK", null));
        results.add(result("O08", AMOUNT, FAIL,
            "NEGATIVE_SALE_AMOUNT", "ev-amount-o08"));
        results.add(result("O08", LEDGER, PENDING,
            "LEDGER_WATERMARK_PENDING", "audit-ledger-o08"));

        results.add(result("O09", CUSTOMER, FAIL,
            "MISSING_CUSTOMER_KEY", "ev-key-o09"));
        results.add(result("O09", AMOUNT, PENDING,
            "AMOUNT_PARSE_BLOCKED", "audit-parse-o09"));
        results.add(result("O09", LEDGER, PENDING,
            "LEDGER_WATERMARK_PENDING", "audit-ledger-o09"));

        // O10 có trong expected, nhưng không có final result.
        var report = QualityScorePublisher.calculate(
            expected, rules, results);

        System.out.println("expected=" + report.expectedEvaluations());
        // 30
        System.out.println("evaluated=" + report.evaluatedEvaluations());
        // 24
        System.out.println(
            QualityScorePublisher.percent(
                report.observedWeightedScore()));
        // 87.61%
        System.out.println(
            QualityScorePublisher.percent(report.weightedCoverage()));
        // 81.50%
        System.out.println(
            QualityScorePublisher.percent(report.confirmedLower()));
        // 71.50%
        System.out.println(
            QualityScorePublisher.percent(report.optimisticUpper()));
        // 90.00%
        System.out.println(report.gateDecision());
        // BLOCK_CRITICAL_FAILURE
        report.rules().forEach(System.out::println);
    }
}
```

### 9.3. Đọc cách Java bảo vệ quality score

1. **Expected records độc lập:** O10 vẫn được tính ba lượt kỳ vọng dù không có một `FinalEvaluation` nào.
2. **Unique final results:** hai kết quả cuối cho cùng `(recordId,ruleId)` sẽ bị từ chối; không tùy tiện lấy bản mới nhất khi hai kết quả mâu thuẫn.
3. **FAIL bắt buộc có reason/evidence:** thiếu bằng chứng là lỗi đầu vào điểm, không được âm thầm công bố.
4. **NOT_EVALUATED có reason:** giúp phân biệt parse blocked và ledger chưa đủ watermark.
5. **Rule score có thể NULL:** khi chưa có trường hợp PASS/FAIL nào, không tái trọng số mà trả `SCORE_NOT_EVALUATED` nếu không có critical failure ưu tiên.
6. **Score không tự chứng nhận:** `ELIGIBLE_FOR_FURTHER_APPROVAL` còn cần kiểm tra manifest, source snapshot, rule severity, reviewer và quyền công bố.
7. **Các rule không chỉ có dimension:** một dimension có thể có nhiều rule; score catalog phải quy định cách phân bổ trọng số giữa rules và dimensions, tránh nhân trọng số khi thêm rule mới.
8. **Phân biệt số với văn bản:** `BigDecimal` thích hợp cho weights và ratios; format `87.61%` là presentation, không dùng chuỗi đã làm tròn để tính gate.

### 9.4. Golden tests cho score engine

| Test | Kết quả kỳ vọng |
|---|---|
| Trộn thứ tự các results/rules/orders. | Vẫn cùng score, coverage, bounds và gate. |
| Xóa result của O09/CUSTOMER nhưng giữ expected. | Coverage CUSTOMER giảm; FAIL giảm theo observed, nhưng missing tăng; không coi missing là PASS. |
| Thêm result FAIL thiếu evidence. | Reject `FAIL without reason/evidence`. |
| Thêm hai final results cho O07/LEDGER. | Reject duplicate final key. |
| Thêm rule weight khiến tổng = 1,10. | Reject score model. |
| Rule chỉ có NOT_EVALUATED trên toàn bộ 10 orders. | Rule pass rate N/A, overall score không thể chứng nhận. |
| Đổi O08/AMOUNT từ FAIL thành PASS với audit correction. | Score/coverage thay đổi trong **run/version mới**, không overwrite lịch sử. |
| Thêm O11 vào expected mà không có result. | Coverage thấp hơn; không tăng điểm chỉ vì expected mới chưa có FAIL. |
| Critical FAIL vẫn tồn tại nhưng weighted score > 95%. | Gate không thể `CERTIFIED` chỉ vì score cao. |
| Đặt `NOT_APPLICABLE` vào final results mà không đổi manifest. | Phải xử lý applicability trước, không đưa nhãn này vào enum kết luận của rule. |

### 9.5. Hạn chế của ví dụ Java

Hàm giả định rules áp cho **mọi order** và mọi IDs đã được chốt đúng grain. Nó **không thể tự biết** manifest có thiếu một order ở cả hai nguồn, snapshot ledger đã hoàn tất hay evidence reference còn truy cập được hay không. Production cần các quality gates ngoài hàm:

- Xác minh source/tenant, business event types, snapshot, watermark và applicability manifest trước khi gọi.
- Kiểm tra evidence registry và quyền đọc evidence khi thẩm định FAIL/waiver.
- Có final-result transaction/idempotency để không đọc bản ghi đang được cập nhật dở.
- Ghi `run_id, model_version, rule_versions, time cutoff` với kết quả.
- Kiểm tra dimension score và thay đổi model trước khi so sánh hai kỳ.
- Không log ID khách hàng/tài liệu nhạy cảm và raw payload vào báo cáo công khai.

Một score engine chạy đúng toán mà nhận dữ liệu đầu vào mất 40% bản ghi **vẫn không tạo được chứng nhận đầy đủ**. Đó là lý do độ bao phủ và bằng chứng nằm trong hợp đồng công bố.

## 10. Thiết kế bản công bố điểm: người đọc phải thấy được giới hạn

Một dashboard hoặc API công bố điểm nên chia ít nhất ba lớp: **tóm tắt ở cấp run**, **chi tiết theo rule/segment** và **bằng chứng lỗi có phân quyền**.

### 10.1. Mẫu bảng summary dễ kiểm toán

| Trường | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Dataset / run | `sales_orders / run-2026-12-10-A` | Định danh snapshot đang nói tới. |
| As-of / cutoff | `2026-12-10 10:00 UTC` | Mốc dữ liệu đã biết trong lần đánh giá. |
| Score model | `model-sales-001 v1` | Chốt tập rules, trọng số và logic tính. |
| Expected records | **10** | Theo manifest, không chỉ kết quả evaluator. |
| Applicable evaluations | **30** | 10 orders × 3 rules. |
| Evaluated evaluations | **24** | `PASS+FAIL`. |
| Missing/not evaluated | **6** | 3 explicit pending + 3 final missing. |
| Weighted evaluated score | **87,61%** | **Provisional**, chỉ trên phần evaluated. |
| Weighted coverage | **81,50%** | Không đủ gate minh họa 95%. |
| Confirmed-pass lower bound | **71,50%** | Không giả định pending đều FAIL. |
| Logical optimistic upper | **90,00%** | Nếu mọi pending cuối cùng PASS, các điều kiện khác giữ nguyên. |
| Critical FAIL | **2** | O07/ledger, O08/amount. |
| FAIL có evidence thiếu | **0** trong ví dụ | Đếm evidence references cần kiểm tra registry. |
| Score status | `CALCULABLE_PROVISIONAL` | Tính được, chưa đủ điều kiện chứng nhận. |
| Publish gate | `BLOCK_CRITICAL_FAILURE` | Hai critical FAIL chưa xử lý. |
| Owner / review | `Data Quality Owner / REVIEW_PENDING` | Có người chịu trách nhiệm và SLA. |

**Không dùng một số `87,61%` đơn độc trong tiêu đề dashboard nếu phần chú thích chỉ ở trang khác.** Ở ngay cạnh số điểm phải có coverage, mức độ provisional/certified, số FAIL trọng yếu, phiên bản mô hình điểm và thời gian đánh giá.

### 10.2. Mẫu API response (minh họa, không chứa dữ liệu nhạy cảm)

```json
{
  "runId": "run-2026-12-10-A",
  "dataset": "sales_orders",
  "asOf": "2026-12-10T10:00:00Z",
  "scoreModelVersion": "model-sales-001-v1",
  "scoreStatus": "CALCULABLE_PROVISIONAL",
  "publishDecision": "BLOCK_CRITICAL_FAILURE",
  "metrics": {
    "expectedRecords": 10,
    "expectedRuleEvaluations": 30,
    "evaluatedRuleEvaluations": 24,
    "explicitNotEvaluated": 3,
    "missingFinalResults": 3,
    "weightedScoreAmongEvaluatedPct": "87.61",
    "weightedEvaluationCoveragePct": "81.50",
    "unweightedEvaluationCoveragePct": "80.00",
    "confirmedPassLowerPct": "71.50",
    "possibleFinalUpperPct": "90.00",
    "criticalFailureCount": 2
  },
  "rules": [
    {
      "id": "R_CUSTOMER_KEY",
      "weight": "0.40",
      "expected": 10,
      "passed": 8,
      "failed": 1,
      "notEvaluatedOrMissing": 1,
      "passAmongEvaluatedPct": "88.89",
      "coveragePct": "90.00"
    },
    {
      "id": "R_AMOUNT_VALID",
      "weight": "0.35",
      "expected": 10,
      "passed": 7,
      "failed": 1,
      "notEvaluatedOrMissing": 2,
      "passAmongEvaluatedPct": "87.50",
      "coveragePct": "80.00"
    },
    {
      "id": "R_LEDGER_MATCH",
      "weight": "0.25",
      "expected": 10,
      "passed": 6,
      "failed": 1,
      "notEvaluatedOrMissing": 3,
      "passAmongEvaluatedPct": "85.71",
      "coveragePct": "70.00"
    }
  ],
  "failureEvidenceSummary": {
    "R_CUSTOMER_KEY": ["ev-key-o09"],
    "R_AMOUNT_VALID": ["ev-amount-o08"],
    "R_LEDGER_MATCH": ["ev-ledger-o07"]
  },
  "gateReasons": [
    "CRITICAL_AMOUNT_FAILURE",
    "CRITICAL_LEDGER_FAILURE",
    "LOW_WEIGHTED_COVERAGE",
    "LOW_CRITICAL_RULE_COVERAGE",
    "LOW_EVALUATED_SCORE"
  ]
}
```

Các số trong API là **giá trị mẫu**. `gateReasons` nên là **danh sách đầy đủ nguyên nhân**; `publishDecision` có thể chỉ là quyết định ưu tiên cao nhất. Evidence refs phải có ACL khi mở chi tiết, không tự nhúng raw customer name, mã ngân hàng hoặc thông tin nhạy cảm vào phản hồi dành cho mọi người xem.

### 10.3. Điểm theo dimension và điểm theo source cần minh bạch

Khi có nhiều rules trong một dimension:

\[
S_d=\sum_{r\in d}\alpha_{r|d}s_r,
\qquad
\sum_{r\in d}\alpha_{r|d}=1.
\]

Sau đó mới tính:

\[
S=\sum_dW_dS_d,
\qquad \sum_dW_d=1.
\]

`W_d` là trọng số dimension, `\alpha_{r|d}` là trọng số **bên trong dimension**. Khi thêm một rule mới, cần version lại `\alpha` và xác định liệu `W_d` có đổi không. Không tự cộng thêm một rule bằng trọng số cũ khiến tổng trọng số vượt 1 hoặc làm score hai kỳ không so được.

Tương tự với source/segment:

- `score_by_source` dùng population, rule applicability và coverage của **từng source**.
- `global_score` theo mô hình chấm điểm chung có phương pháp aggregation công bố.
- `score_by_tenant` không tự cộng các tỉ lệ source như thể mỗi source có cùng số bản ghi.

**Score thay đổi vì cơ cấu nguồn khác** có thể xảy ra dù chất lượng từng source cải thiện (nghịch lý Simpson). Vì vậy khi so hai run, phải kèm **population mix**, điểm theo segment và, nếu mục tiêu là so công bằng, phiên bản **fixed-mix standardized comparison**.

### 10.4. “Điểm đạt 90%” chưa phải câu hoàn chỉnh

Muốn diễn giải một điểm, cần nói:

1. **Điểm nào:** weighted rule pass, record-level all-rules-pass, hoặc dimension score?
2. **Đánh giá đến đâu:** coverage và số records/rule evaluations thiếu?
3. **Tập nào:** dataset, tenant, batch, partition, source và time window?
4. **Theo model nào:** rule IDs/versions, weights, applicability, tolerance và cutoff?
5. **Lỗi nào còn tồn tại:** critical FAIL, pending, waiver và evidence?
6. **Được làm gì:** phép đo provisional, publishing được phép, hoặc certification sau phê duyệt?

Một score không có sáu nội dung này thường chỉ là **con số trình bày**, chưa phải kết quả quản trị chất lượng có thể đưa ra quyết định.

## 11. Không so điểm khi rule, population hay cơ cấu nhóm thay đổi

### 11.1. Thêm rule có thể làm score đổi dù dữ liệu không đổi

BASE tính từ 2 rules, CURRENT thêm `R_LEDGER_MATCH` với trọng số mới. Việc CURRENT score giảm **có thể chỉ do thay mô hình chấm**, không phải dữ liệu đột nhiên xấu hơn.

Để so sánh qua thời gian:

- Giữ một `score_model_version` chung cho cả hai kỳ; hoặc
- Chạy lại cả hai snapshot bằng **cùng model mới** (*backcast*) và đánh dấu đây là so sánh mới; hoặc
- Công bố **không so trực tiếp được**, với bảng giải thích khác biệt do model change.

Không lấy điểm tính dưới hai bộ trọng số khác nhau rồi trừ để gọi là “mức suy giảm chất lượng”.

### 11.2. Nguồn dữ liệu đến muộn làm score thay đổi theo coverage

Giả sử một rule có 4 PASS, 1 FAIL và 5 missing. Điểm among evaluated là `4/5=80%`, coverage 50%. Khi năm bản missing đến:

- Nếu cả năm PASS: score cuối `9/10=90%`.
- Nếu cả năm FAIL: score cuối `4/10=40%`.

**Điểm observed lúc trước không dự báo chắc điểm cuối**. Không thể kết luận “chất lượng cải thiện” chỉ vì các bản mới làm điểm tăng; có thể là **selection bias trong phần dữ liệu đến trước**. Đánh giá cần có watermark, source arrival pattern và lịch sử cutoff.

### 11.3. Mỗi rule có một mẫu số và mức độ ưu tiên khác nhau

Trong mô hình có hai nguồn, có thể mỗi rule:

- Áp cho tất cả orders (`CUSTOMER_KEY`).
- Chỉ áp cho `SALE` (`SALE_AMOUNT_VALID`).
- Chỉ đánh giá được khi ledger snapshot đúng cutoff (`LEDGER_MATCH`).

Nếu report source-level tách theo channel và refund, mỗi nhóm có `N_r` khác nhau. Tính `coverage_r=E_r/N_r` theo **đúng rule applicability**, không dùng `COUNT(all orders)` khi một nhóm không thuộc rule.

Điểm có trọng số theo rule chỉ so được nếu các rule semantics và cách chọn population nhất quán. Nhiều khi nên công bố **một bộ chỉ số** thay vì ép sáu chiều chất lượng vào một điểm duy nhất.

### 11.4. Một rule có nhiều FAIL trên một record

Rule-level score đo lượt đánh giá. Record-level metric có thể được định nghĩa riêng:

\[
\mathrm{RecordAllRulesPassRate}
=\frac{
\#\text{records có tất cả applicable rules PASS}
}{
\#\text{expected records có tất cả rules được đánh giá}
}.
\]

Trong dataset mẫu, các order O01–O06 đều PASS ba rules (**6 records**); O07, O08, O09 có FAIL hoặc NOT_EVALUATED; O10 thiếu. Nếu định nghĩa **record hoàn tất** là cả ba rules đều PASS/FAIL, có **7 records hoàn tất** (O01–O07), trong đó 6 đều PASS:

\[
\mathrm{RecordAllRulesPassRateAmongComplete}
=6/7\approx85{,}71\%.
\]

Record-level complete evaluation coverage là `7/10 = 70%`. Đây là một KPI khác với **87,61% weighted rule score**, và cũng không phải 6/10 nếu hỏi “among complete”. Khi người dùng muốn “bao nhiêu đơn hoàn toàn sạch”, phải báo đúng record-level metric, không suy từ weighted score.

### 11.5. Missingness có thể thiên lệch theo nguồn

Nếu toàn bộ `NOT_EVALUATED` dồn vào một nguồn legacy, điểm trên các rule đã chấm thường phản ánh quá nhiều nguồn dễ kiểm tra. Do đó nên có:

| Lát cắt | Số cần xem | Câu hỏi |
|---|---|---|
| `source_system` | Expected, evaluated, PASS, FAIL, pending. | Nguồn nào thiếu coverage? |
| `tenant_id` | Cỡ mẫu và severity. | Có khách hàng/tenant nào bị ảnh hưởng không đều? |
| `event_type` | Applicability, pending, rule version. | Có áp rule SALE lên REFUND không? |
| `event_date/partition` | Watermark, tuổi dữ liệu. | Chưa chấm do nguồn đến muộn? |
| `schema_version` | Parse failure, mapping changes. | Coverage giảm sau release? |
| `error_reason` | FAIL count và affected record IDs. | Nguyên nhân nào cần ưu tiên khắc phục? |

**Không phân đoạn vô hạn rồi chọn những nhóm đẹp nhất để báo.** Chốt các segment phục vụ quản trị, kèm min sample, privacy threshold và giải thích về population.

## 12. Quality gate và vòng đời xử lý bản ghi lỗi

```mermaid
flowchart TD
    A["Expected manifest + rule applicability + snapshots"] --> B["Preflight keys, version, duplicate, cutoff"]
    B --> C{"Population và model hợp lệ?"}
    C -->|Không| D["SCORE_NOT_EVALUATED / BLOCK_CONFIG"]
    C -->|Có| E["Đối chiếu final results với expected evaluations"]
    E --> F["PASS / FAIL / NOT_EVALUATED / missing"]
    F --> G["Tính rule score + coverage + lower/upper bounds"]
    F --> H["FAIL evidence registry + reason + owner"]
    G --> I["Gate: score, coverage, critical, freshness"]
    H --> I
    I --> J{"Quyết định publish?"}
    J -->|ALLOW| K["Publish kèm score, coverage, evidence summary"]
    J -->|HOLD/REVIEW| L["Triage / remediation / waiver audit"]
    J -->|BLOCK| M["Quarantine affected data + notify owner"]
    D --> N["Observability và lịch sử run"]
    K --> N
    L --> O["Correction/retry có kiểm soát"]
    M --> O
    O --> P["Re-evaluate snapshot/version mới"]
    P --> N
```

### 12.1. Quy tắc phát hành theo mức tác động

| Dataset/consumer | Chính sách có thể phù hợp | Lưu ý |
|---|---|---|
| Dashboard exploratory nội bộ | Cho phép provisional nếu có nhãn coverage và limitation. | Không trình bày provisional như certified. |
| Bảng thống kê kinh doanh định kỳ | Có ngưỡng coverage và snapshot completeness. | Cần ghi rủi ro sai lệch do missing theo nguồn. |
| Pipeline hạch toán tiền | Critical amount/ledger FAIL có thể chặn đúng partition hoặc record. | Trọng số tổng không được bỏ qua sai tiền. |
| Kho dữ liệu khách hàng | Bảo vệ PII, evidence/truy cập có kiểm soát. | Không xuất raw customer ID thiếu hoặc sai ra báo cáo công khai. |
| Dataset dùng làm đầu vào ML | Giám sát score, coverage, drift và source mix. | Score cao không bảo đảm model không bị concept drift. |

### 12.2. Triage theo thứ tự ưu tiên

1. **Snapshot chưa hoàn tất?** Đối chiếu manifest, watermark, batch presence, CDC current và allowed lateness.
2. **Thiếu kết quả final?** Điều tra scheduler, timeout, retry, worker failure, duplicate attempts và transaction boundaries.
3. **FAIL critical?** Cách ly bản ghi/partition ảnh hưởng theo policy, bảo toàn evidence và xác định consumer impact.
4. **Rule dependencies bị chặn?** Kiểm tra reference snapshot, schema/currency/time zone, một rule không được đánh giá có thể là hậu quả của upstream failure.
5. **Lỗi tăng ở một source?** So reason codes, source release, tỷ trọng nguồn và data profiling.
6. **Có waiver?** Xác thực phạm vi, thẩm quyền, hiệu lực và quy tắc đưa vào quyết định publish.
7. **Đã khắc phục?** Re-run đúng scope, giữ before/after counts, score, coverage và error evidence.

### 12.3. Các cảnh báo cần tách riêng

| Alert | Ví dụ trigger mang tính minh họa | Giải thích |
|---|---|---|
| `LOW_RULE_COVERAGE` | Critical rule coverage dưới 95%. | Không đủ đánh giá; không tự gọi lỗi chính rule. |
| `CRITICAL_FAILURE_PRESENT` | Ít nhất một FAIL critical chưa giải quyết. | Có chứng cứ rule trọng yếu vi phạm. |
| `FAIL_EVIDENCE_MISSING` | Có FAIL nhưng evidence không truy được. | Không bảo đảm audit/triage. |
| `MISSING_FINAL_RESULTS` | Final result vắng sau cutoff/SLA. | Có thể job fail hoặc nguồn thiếu. |
| `PASS_RATE_DROP` | Pass among evaluated giảm theo ngưỡng có version. | Điều tra data/score-model/segment mix. |
| `SCORE_MODEL_CHANGED` | Trọng số/rule applicability thay đổi giữa hai kỳ. | Không trừ hai score trực tiếp. |
| `SOURCE_MIX_SHIFT` | Tỷ trọng nguồn thay đổi mạnh. | Có thể tạo Simpson’s paradox. |
| `OLD_REVIEW_BACKLOG` | Pending/waiver quá SLA. | Cần owner và quyền quyết định. |
| `ZERO_EXPECTED_POPULATION` | Manifest rỗng dù theo lịch phải có batch. | Không cho hệ thống báo 100% quality. |

Không dùng một màu xanh “đạt” cho toàn dashboard nếu có **critical FAIL**, snapshot stale hoặc evidence đang thiếu. Nhưng cũng không nên dùng một màu đỏ chung cho `NOT_EVALUATED` và `FAIL`: trạng thái cần hành động khác nhau.

### 12.4. Audit và replay có thể tái hiện

Một bản công bố nên giữ:

```text
run_id / dataset_id / source_system / tenant_id
as_of / knowledge_cutoff / evaluated_at / source_watermark
expected_manifest_id / expected_manifest_version
applicability_version / score_model_version
rule_ids / rule_versions / rule_weights / critical_flags
expected_n / evaluated_n / pass_n / fail_n / pending_n
missing_final_n / score / coverage / lower / upper
score_status / publish_gate / gate_reason_codes
input_snapshot_id / reference_snapshot_id / source_release
evidence_refs / root_cause / waiver_id / owner / reviewer
remediation_ticket / replay_parent_run / decision_timestamp
```

**Reproduce**: lấy lại cùng raw snapshots, expected applicability, rule/score versions, tolerance, evidence state tại cutoff và aggregation policy để cho ra chính xác số liệu đã báo.

**Re-evaluate**: khi O10 đến muộn, ledger được đồng bộ, order O08 được correction hoặc rule được phê duyệt thay đổi, tạo **run mới**. So các chênh lệch:

- Expected/evaluated counts thay đổi bao nhiêu?
- FAIL chuyển PASS do **sửa dữ liệu thật** hay do **đổi rule/waiver**?
- Coverage tăng do nhận thêm dữ liệu hay do loại bớt applicability?
- Score tăng có cùng model/segment mix không?
- Có downstream consumer cần backfill/retract bản provisional trước?

Không overwrite run cũ rồi trình bày như chưa từng thiếu coverage hoặc critical FAIL. Log và evidence phải có phân quyền, retention và khả năng thu hồi/ẩn dữ liệu theo chính sách.

## 13. Những lỗi thiết kế làm điểm chất lượng “đẹp giả”

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| `COUNT(PASS)/COUNT(results)` và bỏ record chưa có result. | Coverage thực có thể rất thấp. | Expected manifest LEFT JOIN final results. |
| Coi `NOT_EVALUATED` như PASS. | Thổi phồng score mà không có bằng chứng. | Tách outcome và coverage. |
| Coi `NOT_EVALUATED` như FAIL của amount. | Bôi xấu rule thiếu bằng chứng, khó tìm nguyên nhân. | Rule phụ thuộc/presence FAIL độc lập; amount N/A đánh giá. |
| Dùng `AVG(rule_pass_rate)` khi có weights khác nhau. | Sai score model. | Dùng rule weights đã phê duyệt, tổng 1. |
| Rule denominator = 0 nhưng `SUM` bỏ NULL. | Ngầm loại rule và tái trọng số. | `SCORE_NOT_EVALUATED` hoặc approved fallback riêng. |
| Join expected vào history attempts, không chọn final. | Nhân bản lượt đánh giá. | Uniqueness theo run/record/rule/version. |
| Không giữ FAIL evidence/lineage. | Không điều tra, kiểm toán hay tái hiện được. | Evidence ref, reason, snapshot, owner, trace. |
| Chỉ hiển thị score, không hiển thị coverage. | Người dùng nghĩ điểm đại diện toàn tập. | Score + coverage + unassessed + limitations cạnh nhau. |
| Coi 99% score đủ để bỏ qua critical FAIL. | Sai lệch nghiêm trọng có thể bị trọng số nhỏ che. | Critical gate độc lập với score. |
| Thêm rule hoặc đổi weights rồi trừ score hai kỳ. | Đo đổi công thức thay vì đổi dữ liệu. | Score model version, backcast trên cùng model. |
| Đổi source taxonomy nhưng không version. | Tỷ lệ tổng đổi do cơ cấu, không được giải thích. | Slice source, mix monitoring, common taxonomy. |
| Dùng reason_code như root cause đã xác minh. | Chẩn đoán sai và sửa nhầm pipeline. | Root-cause investigation có evidence/owner. |
| Tự thay các giá trị FAIL cho đến khi score đạt. | Mất độ chính xác và lineage. | Correction có nguồn, review, replay, audit. |
| Có waiver thì tự biến FAIL thành PASS. | Lịch sử vi phạm biến mất. | Giữ raw result, ghi adjusted decision riêng. |
| Báo 100% khi expected=0. | Không chứng nhận được điều gì. | `N/A` + presence/timeliness check. |

### 13.1. “Điểm chất lượng” không phải xác suất bản ghi đúng

Score 87,61% là **chỉ số thiết kế từ ba rule, weights và population**. Nó không phải xác suất 87,61% rằng một bản ghi ngẫu nhiên là đúng trên mọi thuộc tính, càng không phải bằng chứng 87,61% khách hàng/đơn hàng thực sự chính xác.

Một rule PASS chỉ xác nhận điều kiện rule ấy. Ví dụ:

- Customer key có mặt nhưng **có thể trỏ nhầm khách**; cần referential/accuracy rule.
- Amount nằm trong `[0,5000]` nhưng **có thể sai vài đơn vị**; cần đối soát nguồn độc lập.
- Ledger amount khớp nhưng **cả hai hệ thống cùng chứa một lỗi nguồn**; cần kiểm tra provenance và independent reference nếu mức rủi ro yêu cầu.

Do đó model phải có **coverage về dimensions**, không chỉ coverage về rule executions. Với bài này, scoring chưa bao phủ duy nhất và tính kịp thời như một kết quả định lượng đầy đủ; chúng cần rule/gate riêng hoặc model mở rộng có version.

## 14. Bài thực hành: điểm, bao phủ và bằng chứng phải đi cùng nhau

Sử dụng mô hình ba rule `R_CUSTOMER_KEY (0,40)`, `R_AMOUNT_VALID (0,35)`, `R_LEDGER_MATCH (0,25)` và 10 expected orders `O01–O10`. Trong bài, cả ba rules đều áp cho mọi order. Kết quả `O01–O09` như ma trận mục 3; `O10` chưa có một final result nào.

### Bài 1 — Tính từng chỉ số

1. Tính `N,P,F,E,U` cho cả ba rule.
2. Tính rule pass rate trên evaluated population, với hai chữ số thập phân.
3. Tính coverage của từng rule và weighted evaluation coverage.
4. Tính `S_evaluated` theo trọng số của ba rule.
5. Tính confirmed-pass fraction và upper logical bound trên expected.
6. Tính unweighted evaluation coverage `ΣE/ΣN`.
7. Tính số **orders có kết quả PASS/FAIL ở tất cả ba rule** và tỷ lệ orders **đạt tất cả applicable rules** trên tập hoàn tất.
8. Vì sao các chỉ số `87,61%`, `81,50%`, `80,00%` và `71,50%` không thể dùng chung một nhãn “tỷ lệ tốt”?

### Bài 2 — Ba kịch bản cập nhật dữ liệu

Giữ nguyên 10 expected orders, ba rules và trọng số. Xem các tình huống độc lập:

1. **Kịch bản A:** O10 đến và có **PASS ở cả ba rule**. Tính lại `S_evaluated`, coverage, critical FAIL count và gate.
2. **Kịch bản B:** O10 đến và có **FAIL ở cả ba rule**, mỗi FAIL có reason/evidence. Tính lại score và coverage.
3. **Kịch bản C:** O08/LEDGER chuyển từ `NOT_EVALUATED` sang `PASS` sau khi ledger watermark hoàn tất; O09/O10 giữ nguyên. Tính lại weighted coverage và `R_LEDGER_MATCH` pass rate.
4. Trong mỗi kịch bản, có được phép sửa trực tiếp final results của run cũ mà không để audit lịch sử không?
5. Vì sao điểm của kịch bản A có thể cao hơn trong khi **critical FAIL của O07 và O08 vẫn còn**?

### Bài 3 — Chẩn đoán dashboard có vấn đề

Một dashboard khác viết:

```text
Score: 96%
Quality: PASSED
Source: All
Time: Today
```

Nhưng ở backend:

```text
Expected evaluations:        5.000
PASS:                         1.920
FAIL:                            80
NOT_EVALUATED / missing:      3.000
```

1. Score 96% có thể là kết quả của công thức nào?
2. Coverage thực là bao nhiêu?
3. Confirmed-pass trên expected là bao nhiêu?
4. Khoảng giới hạn logic khi pending cuối cùng PASS/FAIL là gì?
5. Từ bốn dòng dashboard, bạn thiếu những trường nào để chấp nhận kết luận PASSED?
6. Viết lại một thông báo cho người đọc không chuyên mà không biến pending thành lỗi hay thành PASS.

### Bài 4 — SQL và Java 17

1. Chạy truy vấn tự chứa mục 7.1 và kiểm tra kết quả ba rules, `expected_evaluations=30`, `evaluated_evaluations=24`.
2. Bỏ dòng O09 ở `input_status` nhưng giữ O09 trong `expected_orders`. Nhóm nào biến từ explicit NOT_EVALUATED/FAIL thành missing final? Score và coverage biến đổi theo hướng nào?
3. Bỏ `O10` khỏi expected list **mà không sửa manifest nguồn**. Vì sao điểm/coverage tăng là một **lỗi phương pháp**, không phải cải thiện dữ liệu?
4. Chạy `QualityScoreDemo` Java, so score, bounds, coverage với SQL.
5. Thử cho weight R_CUSTOMER_KEY tăng thành 0,50 nhưng không đổi hai weight còn lại. Java phản ứng ra sao?
6. Ghi hai final results cho cùng `O07/R_LEDGER_MATCH`, một PASS và một FAIL. Tại sao code từ chối thay vì chọn `MAX(outcome)`?
7. Thử một rule có expected=10 nhưng toàn bộ final results là NOT_EVALUATED: score toàn model có hợp lệ để công bố không?
8. Thử FAIL của O08/AMOUNT nhưng `evidenceRef=null`. Điều gì bị chặn?

### Bài 5 — Bằng chứng và quy trình review

1. Với `O07/R_LEDGER_MATCH`, nêu ít nhất **sáu** trường chứng cứ cần lưu để tái hiện kết luận FAIL.
2. Với `O08/R_AMOUNT_VALID`, có được thay amount âm thành 0 để nâng score ngay không? Cần bằng chứng sửa gì?
3. Với `O09/R_CUSTOMER_KEY`, vì sao một ID ngẫu nhiên tự sinh để không null không đủ chứng minh correctness?
4. Khi `O08/R_LEDGER_MATCH` chưa qua watermark, outcome nào phù hợp và reason code nào có thể dùng?
5. Khi một reviewer cho waiver ở O07, nên ghi thêm những trường nào? Có được tự ghi `PASS` lên kết quả rule cũ không?
6. Vì sao evidence references cần ACL, checksum và retention? Dashboard nên công bố bằng chứng theo cấp độ nào?
7. Phân biệt `reason_code=NEGATIVE_SALE_AMOUNT` với `root_cause=REFUND_EVENT_MAPPED_AS_SALE`. Khi nào có quyền ghi kết luận nguyên nhân gốc?

### Bài 6 — Thiết kế model điểm và quality gate

Một team đề xuất:

```text
Rule A: schema_format                weight 0.80
Rule B: valid_amount                weight 0.10
Rule C: ledger_matches              weight 0.10
CERTIFIED khi weighted_score >= 95%
```

1. Một critical ledger mismatch có thể bị che thế nào nếu các rule còn lại PASS?
2. Cần thêm điều kiện nào về **critical failures, coverage, evidence, snapshot và source presence**?
3. Nếu RULE C chỉ áp cho các order đã được thanh toán, expected applicability nên được tạo từ đâu?
4. Nếu team muốn thay weights thành 0,50/0,25/0,25, cần metadata và cách so sánh hai kỳ ra sao?
5. Một source mới có 2 records đạt 100%, source cũ có 950/1000 đạt 95%. Có thể kết luận source mới đáng tin hơn không?
6. Đề xuất một bảng summary tối thiểu phục vụ audit giữa hai run.
7. Khi điểm tăng vì **rule ít quan trọng bị loại khỏi catalog**, tại sao không được viết “chất lượng dữ liệu đã tăng”?

### Bài 7 — Score theo nhóm, coverage lệch và Simpson’s paradox

Hai nguồn có kết quả của cùng một rule trong hai kỳ:

| Kỳ | Source | PASS | Evaluated | Tỷ lệ PASS |
|---|---|---:|---:|---:|
| BASE | DIRECT | 810 | 900 | 90% |
| BASE | LEGACY | 50 | 100 | 50% |
| CURRENT | DIRECT | 95 | 100 | 95% |
| CURRENT | LEGACY | 540 | 900 | 60% |

1. Tính pooled pass BASE/CURRENT và thay đổi theo điểm phần trăm.
2. Vì sao tỷ lệ pooled giảm dù từng source cải thiện?
3. Với mix BASE được cố định `(DIRECT=0,90, LEGACY=0,10)`, CURRENT standardized pass rate bằng bao nhiêu?
4. Nếu CURRENT còn có 200 expected LEGACY **chưa evaluated**, việc dùng `635/1000` như tỷ lệ của toàn bộ expected hiện tại có đúng không? Cần báo những đại lượng nào?
5. Khi so **dataset quality score tổng hợp** giữa hai kỳ, có nên chỉ so một con số hay cần thêm phân bố nguồn và rule model version?

### Bài 8 — Thiết kế một báo cáo có thể publish

Bạn chịu trách nhiệm cho bảng `sales_orders`. Hãy soạn một thông báo ngắn và một schema đáp ứng đủ các yêu cầu:

- Có `score_model_version, as_of, cutoff` và người sở hữu.
- Nêu score **87,61%** là provisional.
- Nêu weighted coverage **81,50%**, unweighted coverage **80%**.
- Nêu hai critical FAIL và ba final results vắng của O10.
- Có liên kết an toàn tới evidence, reason codes và phương án xử lý.
- Nêu điều kiện nào phải hoàn tất trước khi được xem xét `CERTIFIED`.
- Không khẳng định “87,61% dữ liệu đúng” hoặc “18,50% dữ liệu sai”.

## 15. Đáp án và hướng dẫn giải

### 15.1. Bài 1 — Phân loại và tính toán

| Rule | N | P | F | E | U | Pass among E | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| Customer key | 10 | 8 | 1 | 9 | 1 | 88,89% | 90% |
| Amount valid | 10 | 7 | 1 | 8 | 2 | 87,50% | 80% |
| Ledger match | 10 | 6 | 1 | 7 | 3 | 85,71% | 70% |

\[
S_{\mathrm{evaluated}}
=0{,}40(8/9)+0{,}35(7/8)+0{,}25(6/7)
\approx87{,}61\%.
\]

\[
C_{\mathrm{weighted}}=81{,}50\%,
\qquad
C_{\mathrm{unweighted}}=\frac{24}{30}=80\%.
\]

\[
L=0{,}40(8/10)+0{,}35(7/10)+0{,}25(6/10)
=71{,}50\%.
\]

\[
H=0{,}40(9/10)+0{,}35(9/10)+0{,}25(9/10)
=90{,}00\%.
\]

O01–O07 có **đủ ba kết luận PASS/FAIL**, 7/10 orders hoàn tất; O01–O06 có **tất cả rule PASS**, do đó `6/7≈85,71%` among complete. O08/O09/O10 chưa đủ kết quả, không được tự tính là record PASS toàn bộ.

**Bốn tỷ lệ chính khác nhau về câu hỏi và mẫu số:** score đo weighted pass among evaluated; weighted coverage đo mức thực thi; unweighted coverage đo tổng lượt đã kiểm tra; lower bound đo confirmed PASS over expected khi chưa biết pending. Không gộp chúng thành một tỷ lệ “tốt”.

### 15.2. Bài 2 — Ba kịch bản cập nhật

**Kịch bản A, O10 PASS cả ba:**

- CUSTOMER: `9 PASS / 10 evaluated` ⇒ 90%.
- AMOUNT: `8 PASS / 9 evaluated` ⇒ 88,89%, vẫn còn O09 pending.
- LEDGER: `7 PASS / 8 evaluated` ⇒ 87,50%, vẫn còn O08/O09 pending.
- Weighted score `=0,40(9/10)+0,35(8/9)+0,25(7/8)≈88,99%`.
- Weighted coverage `=0,40(1)+0,35(0,9)+0,25(0,8)=91,50%`.
- Critical FAIL count vẫn **2**; gate **không CERTIFIED**.

**Kịch bản B, O10 FAIL cả ba:**

- CUSTOMER: `8 PASS / 10 evaluated` ⇒ 80%.
- AMOUNT: `7 PASS / 9 evaluated` ⇒ 77,78%.
- LEDGER: `6 PASS / 8 evaluated` ⇒ 75%.
- Weighted score `=0,40(8/10)+0,35(7/9)+0,25(6/8)≈77,97%`.
- Weighted coverage vẫn **91,50%** (PASS hay FAIL đều được đánh giá).
- Critical FAIL count tăng thành **4**; gate vẫn BLOCK.

**Kịch bản C, O08/LEDGER nhận PASS:**

- LEDGER `P=7,F=1,E=8,U=2` ⇒ `pass=7/8=87,50%`, coverage 80%.
- Weighted coverage tăng từ `81,50%` lên `84,00%` vì phần LEDGER tăng 10 điểm % và weight là 0,25.
- Những pending khác không đổi; critical FAIL O07/LEDGER và O08/AMOUNT vẫn tồn tại.

Mọi cập nhật sau khi đã công bố một run cần có **new result version/re-evaluation run hoặc audit trail có transaction semantics**; không sửa đè và làm mất kết quả thời điểm trước.

### 15.3. Bài 3 — Chỉ có 40% coverage

`96%=1920/(1920+80)=1920/2000` là pass rate **among evaluated**.

\[
\mathrm{Coverage}=2000/5000=40\%.
\]

\[
\mathrm{ConfirmedPassOnExpected}=1920/5000=38{,}4\%.
\]

\[
\mathrm{UpperLogicalBound}=(1920+3000)/5000=98{,}4\%.
\]

Khoảng cuối nếu mọi pending trở thành PASS/FAIL, expected và rule giữ nguyên là **[38,4%, 98,4%]**. Không thể chứng nhận “96% dữ liệu chất lượng tốt”; chưa có thông tin rule/score model, critical failures, snapshot, source, cutoff, evidence, reviewed status và 3.000 evaluations chưa kết luận.

Một thông báo phù hợp:

> “Tỷ lệ PASS hiện tại trong phần đã đánh giá là 96% (1.920/2.000). Hệ thống mới đánh giá 40% số trường hợp kỳ vọng (2.000/5.000); 3.000 trường hợp chưa có kết luận. Đây là kết quả sơ bộ, chưa chứng nhận chất lượng toàn tập. Cần bổ sung kết quả và kiểm tra lỗi trọng yếu, bằng chứng và snapshot trước khi publish.”

### 15.4. Bài 4 — SQL, Java và preflight

- Truy vấn PostgreSQL mục 7.1 trả **3 rows** tương ứng ba rules, expected **30**, evaluated **24**, thiếu final **3**, critical FAIL **2**; score **87,61%**, coverage **81,50%**.
- Nếu xóa O09 khỏi input status, vẫn còn O09 trong expected nên các cặp thiếu phải được giữ. CUSTOMER `FAIL` của O09 chuyển sang **missing** ⇒ customer evaluated giảm từ 9 xuống 8, pass among evaluated tăng thành 100% **nhưng coverage giảm còn 80%**. Đây là minh họa nguy cơ “score đẹp vì kết quả xấu biến mất”.
- Bỏ O10 khỏi expected không có thay đổi thực ở dữ liệu đã tới; đó là **thay đổi mẫu số không có thẩm quyền**. Không được dùng nó để nói chất lượng tốt lên.
- Java và SQL phải dùng cùng model/expected/logic, kết quả score, coverage và bounds tương đương sau làm tròn.
- Weight tổng `0,50+0,35+0,25=1,10` ⇒ Java từ chối catalog.
- Hai final results cùng key phải báo duplicate/conflict. `MAX(outcome)` phụ thuộc cách sắp chuỗi, không có ý nghĩa DQ.
- Một rule có `E=0` không có pass rate; không được tái trọng số rule khác để tự sinh official score.
- FAIL thiếu `evidenceRef` bị từ chối bởi policy Java của ví dụ; production cần tìm chứng cứ trong evidence registry hoặc hold.

### 15.5. Bài 5 — Evidence và xử lý

Với O07/LEDGER, tối thiểu lưu: `rule_id/rule_version`, logical order ID, input snapshot và ledger snapshot, amount/currency đã so, tolerance, reason code, event/cutoff timestamps, evidence ref/trace, owner và checked time. Nếu dữ liệu tài chính nhạy cảm, chỉ mở chi tiết evidence qua quyền hạn phù hợp.

Với amount âm ở O08, không tự thay bằng 0 chỉ để qua rule; phải đối chiếu event type, chứng từ nguồn, refund/correction, logic dấu và có bản sửa có provenance. Với O09, một customer ID tự sinh chỉ làm trường **có dữ liệu**, không chứng minh ID đó đúng khách hàng hoặc tồn tại trong registry.

`O08/R_LEDGER_MATCH` trong lúc ledger chưa đủ watermark nên là `NOT_EVALUATED/LEDGER_WATERMARK_PENDING`, không phải PASS. Waiver phải có người phê duyệt, thời hạn, phạm vi, lý do và evidence; giữ kết quả FAIL gốc. Reason code mô tả **hiện tượng đã kiểm tra**, còn root cause như “refund bị map sang SALE” chỉ được ghi khi đối chiếu nghiệp vụ/nguồn có thẩm quyền.

### 15.6. Bài 6 — Model scoring và gate

Một `R_LEDGER_MATCH` chỉ có 10% trọng số có thể bị “làm loãng” bởi 80% điểm của rule format; score cao vẫn có thể đi kèm sai lệch tiền nguy hiểm. Gate tối thiểu cần:

- **Critical rule FAIL** được xử lý đúng tác động, không bị score trung bình bỏ qua;
- Critical rule coverage, weighted coverage và source presence theo manifest;
- Consistency với ledger snapshot đã chốt/watermark;
- Evidence/reason đủ, waiver/approval đúng scope;
- Rule/weight/version đồng nhất và baseline/source mix đủ tin cậy.

Rule C chỉ áp cho paid orders phải có **applicability manifest từ business events/contract độc lập**, không sinh scope dựa trên những dòng đã PASS. Đổi trọng số từ 0,80/0,10/0,10 sang 0,50/0,25/0,25 là đổi **score model version**; muốn so lịch sử cần chấm lại hai kỳ trên cùng model hoặc công bố không so trực tiếp.

Source có 2/2 PASS chưa chắc đáng tin hơn source có 950/1000 PASS: cỡ mẫu, variance, coverage, mức độ khó của đơn và lỗi critical có thể khác. Summary audit cần expected/applicable/evaluated counts, pass/fail, score, coverage, critical, evidence, snapshot, model/rule versions, cutoff và owner.

### 15.7. Bài 7 — Mix shift và nhóm

BASE pooled `(810+50)/1000=86%`; CURRENT pooled `(95+540)/1000=63,5%`, giảm **22,5 điểm phần trăm**. Mặc dù DIRECT tăng `90→95%` và LEGACY tăng `50→60%`, trọng số chuyển từ 90% DIRECT/10% LEGACY sang 10% DIRECT/90% LEGACY.

Nếu giữ cơ cấu BASE:

\[
S_{\mathrm{CURRENT}\mid w_{\mathrm{BASE}}}
=0{,}90(0{,}95)+0{,}10(0{,}60)
=91{,}5\%.
\]

Đây là **giá trị chuẩn hóa giả định**, không phải pooled rate current thực tế. Nếu còn thêm 200 expected LEGACY chưa được đánh giá (ngoài 1.000 evaluated của bảng), expected current = 1.200 và evaluated coverage = `1000/1200≈83,33%`. Pooled rate **among evaluated** vẫn `635/1000=63,5%`, nhưng confirmed PASS trên expected chỉ `635/1200≈52,92%`; không được nói “63,5% của toàn bộ 1.200 expected đã PASS”. Các con số này phụ thuộc giả định 200 là những expected records **bổ sung**, không trùng bảng cũ.

Để so tổng điểm DQ giữa các kỳ cần cả **source mix, rule score, rule/model version, coverage và critical failures**; một số tổng có thể đảo chiều vì đổi cơ cấu, không chứng minh toàn bộ rule/source cùng suy giảm.

### 15.8. Bài 8 — Bản công bố phù hợp

Một thông báo mẫu:

> “Đối với `sales_orders` tại cutoff 10:00 UTC ngày 10/12/2026, score model v1 cho kết quả **87,61% trên phần đã đánh giá**, với **weighted evaluation coverage 81,50%** (24/30 lượt đánh giá, coverage không trọng số 80%). Có **2 critical FAIL** cần xử lý và ba kết quả cuối của O10 chưa có. Kết quả đang ở trạng thái **provisional / BLOCK_CRITICAL_FAILURE**, chưa được chứng nhận chất lượng toàn tập. Reviewer có thể truy cập bằng chứng theo phân quyền tại `ev-ledger-o07`, `ev-amount-o08`, `ev-key-o09`. Cần hoàn tất đánh giá, xử lý lỗi trọng yếu, xác minh evidence và kiểm tra lại gate trước khi xem xét phát hành.”

Một schema phù hợp gồm `run_id`, `snapshot_id`, `as_of`, `knowledge_cutoff`, `score_model_version`, `rule_versions`, `weights`, `expected_n`, `evaluated_n`, `pass_n`, `fail_n`, `pending_n`, `score`, `coverage`, `logical_bounds`, `critical_fail_n`, `gate_status`, `gate_reasons`, `evidence_refs`, `owner` và `replay_parent_run`.

## 16. Checklist công bố điểm chất lượng đáng tin cậy

1. **Chốt đúng đối tượng:** dataset, partition, source, tenant và grain logical record.
2. **Chốt expected population:** từ manifest/contract độc lập, không chỉ từ bảng results.
3. **Chốt rule applicability:** rule áp cho ai, phiên bản nào, và `NOT_APPLICABLE` được xác minh ra sao.
4. **Quản lý rule và model version:** danh sách rules, trọng số, severity, dependencies, thời gian hiệu lực.
5. **Kiểm soát uniqueness:** một final result cho mỗi `(run,record,rule,version)`; attempts và retries tách riêng.
6. **Không trộn trạng thái:** `PASS`, `FAIL`, `NOT_EVALUATED`, missing result và `NOT_APPLICABLE` có nghĩa khác nhau.
7. **Tính rule scores đúng mẫu số:** `P/(P+F)` và N/A khi chưa có evaluated.
8. **Tính coverage riêng:** `(P+F)/N` cho mỗi rule, có trọng số và không trọng số.
9. **Công bố limitations:** score provisional, số chưa đánh giá, cutoff, missing segments và population scope.
10. **Có bounds khi phù hợp:** confirmed-pass lower và optimistic upper phải nêu rõ giả định, không gọi là confidence interval.
11. **Giữ bằng chứng FAIL:** rule ID/version, reason, evidence ref, source/referential snapshot, tolerance và owner.
12. **Không để waiver xóa lỗi gốc:** tách outcome thô với quyết định phát hành đã được phê duyệt.
13. **Kiểm tra critical rules độc lập:** không để score cao làm mờ rủi ro tài chính hoặc sai danh tính.
14. **Không công bố khi score model sai:** weights không cộng 1, rule rỗng, population rỗng hoặc missing quá ngưỡng phải trả trạng thái thích hợp.
15. **Kiểm soát chất lượng theo segment:** source/tenant/event type/taxonomy; đề phòng selection bias và Simpson’s paradox.
16. **Theo dõi timeliness và pipeline:** watermark, expected batches, missing final results, review SLA và source presence.
17. **Quality gate minh bạch:** tách score, coverage, evidence completeness, critical severity, publish decision và gate reasons.
18. **Bảo vệ dữ liệu nhạy cảm:** lưu evidence ở kho có ACL, checksum/lineage, retention và audit truy cập.
19. **So sánh đúng qua thời gian:** cùng score model, rule semantics, population/taxonomy hoặc thực hiện backcast có version.
20. **Reproduce và re-evaluate:** lưu dữ liệu và quyết định trước–sau khi backfill/correction, không âm thầm ghi đè lịch sử.

**Ghi nhớ:** **Điểm chất lượng dữ liệu chỉ đáng tin khi biết rõ nó được tính trên bao nhiêu trường hợp, còn bao nhiêu trường hợp chưa được kiểm tra và các kết luận lỗi dựa trên bằng chứng nào.** Công bố một con số 87,61% mà không nói đến coverage 81,50%, hai lỗi critical và O10 thiếu kết quả sẽ khiến người sử dụng hiểu sai. Với hợp đồng điểm minh bạch, expected manifest, SQL/Java kiểm soát mẫu số, evidence truy vết được và quality gate độc lập, **DATA_QUALITY** có thể biến hoạt động chấm điểm thành quy trình giám sát và cải thiện dữ liệu có trách nhiệm, thay vì chỉ tạo một dashboard đẹp.
