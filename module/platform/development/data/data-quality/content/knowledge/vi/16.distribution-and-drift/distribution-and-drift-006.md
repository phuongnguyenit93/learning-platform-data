# Phát hiện dịch chuyển dữ liệu (data drift) so với đường cơ sở

Một pipeline đơn hàng vẫn chạy đúng lịch, cột `amount` vẫn là số, bản ghi không bị trùng và tỷ lệ `NULL` có vẻ chấp nhận được. Nhưng trong mười ngày gần đây, **tỷ lệ đơn giá trị cao tăng gấp đôi** so với giai đoạn tham chiếu. Đó có thể là chiến dịch bán hàng thành công, thay đổi cơ cấu khách hàng, lỗi chuyển đơn vị tiền, thiếu giao dịch giá trị thấp hoặc thay đổi cách hệ thống nguồn gửi dữ liệu.

Câu hỏi của **data drift monitoring** không phải ngay lập tức là **“dữ liệu đang sai hay đúng?”**, mà là:

> **“Phân bố dữ liệu hiện tại khác phân bố đã được chọn làm đường cơ sở bao nhiêu, ở thuộc tính và nhóm nào, sự thay đổi có đáng tin và có cần hành động không?”**

Bài **“Phát hiện dịch chuyển dữ liệu (data drift) so với đường cơ sở”** thuộc chương **Phân bố và biến động**, module **DATA_QUALITY**. Người học sẽ xây một đường cơ sở có phạm vi và phiên bản, so sánh tỷ lệ các khoảng giá trị, phân vị, tỷ lệ thiếu, tính **Population Stability Index (PSI)**, nhận diện những sai lệch do trộn nhóm và do dữ liệu đến muộn, thực hành **PostgreSQL/Java 17**, rồi thiết kế cảnh báo và quy trình điều tra.

Trong **DATA_QUALITY**, giám sát drift bổ sung cho data profiling và các phép kiểm tra về **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Drift là **tín hiệu thay đổi phân phối**, không tự đồng nghĩa với lỗi ở bất kỳ chiều chất lượng nào.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **data drift**, **concept drift**, **label/target drift**, **schema drift** và biến động **chỉ số chất lượng dữ liệu**.
2. Xây **baseline contract** ghi rõ thuộc tính, grain, population, nguồn, nhóm, đơn vị, cửa sổ thời gian, timezone, snapshot và thời điểm chốt.
3. So sánh phân phối **numeric, categorical, missing/invalid** bằng các chỉ số phù hợp thay vì chỉ so trung bình.
4. Thiết kế các **bin/khoảng cố định** từ baseline, tính xác suất mỗi bin và **PSI**, xử lý bin có tần suất bằng 0.
5. Giải thích **PSI, Jensen–Shannon divergence, KS statistic, thay đổi phân vị** và giới hạn của ngưỡng/p-value.
6. Tính được ví dụ có **100 giá trị hợp lệ ở mỗi kỳ**, tỷ lệ bin dịch chuyển `50/30/20 → 30/30/40`, **PSI ≈ 0,240795** và tỷ lệ thiếu tăng.
7. Viết **SQL PostgreSQL** tạo dữ liệu, tính histograms, phân vị, PSI và mức thay đổi completeness với mẫu số đúng.
8. Viết **Java 17** tính phân phối và PSI theo đúng hợp đồng, không che nhóm thiếu dữ liệu.
9. Nhận diện thay đổi do **cohort mix**, seasonality, sample size, reference window lỗi thời, late arrivals, sửa hồi tố và drift toàn batch.
10. Đề xuất quy trình **phát hiện → xác minh → phân loại → hành động → giám sát lại** có evidence, owner, version và khả năng tái lập.

## 2. Data drift là gì, và không phải là gì?

**Data drift** là sự thay đổi của phân phối các đặc trưng/thuộc tính đầu vào theo thời gian hoặc giữa hai tập dữ liệu. Nếu \(X\) là thuộc tính đang theo dõi, ta so:

\[
P_{\mathrm{base}}(X)\quad\text{với}\quad
P_{\mathrm{current}}(X).
\]

Đường cơ sở (*baseline*) là phân phối tham chiếu được chọn theo một **hợp đồng đánh giá**; current là tập cần kiểm tra tại thời điểm hiện tại.

Ví dụ: trong baseline, **20%** đơn hợp lệ có giá trị ít nhất 500 nghìn VND; current là **40%**. Chênh lệch **+20 điểm phần trăm (pp)** là một dạng drift của phân phối giá trị đơn. Tuy nhiên, nó **không tự chứng minh** 20% đơn hiện tại bị sai.

### 2.1. Phân biệt các hiện tượng dễ nhầm

| Hiện tượng | Bản chất | Ví dụ | Có thể kết luận gì? |
|---|---|---|---|
| **Data drift / covariate drift** | \(P(X)\) thay đổi | Tỷ trọng đơn giá trị cao tăng | Cần điều tra khác biệt, chưa đủ để gán lỗi |
| **Concept drift** | Quan hệ \(P(Y\mid X)\) thay đổi | Cùng hành vi mua sắm nhưng khả năng gian lận khác trước | Cần nhãn và đánh giá hành vi mô hình |
| **Label/target drift** | Phân phối \(P(Y)\) thay đổi | Tỷ lệ đơn hoàn tiền tăng | Cần nhãn/target đáng tin và phạm vi phù hợp |
| **Schema drift** | Cấu trúc/kiểu/cách mã hóa dữ liệu thay đổi | `amount_vnd` đổi thành `amount_kvnd`; enum có mã mới | Trước hết là thay đổi contract/biểu diễn |
| **Quality-metric drift** | Chỉ số chất lượng như NULL, duplicate, freshness thay đổi | Tỷ lệ NULL từ 5% lên 17% | Có thể là vấn đề completeness cần xác minh |
| **Operational drift** | Dòng dữ liệu/cơ cấu nguồn/thời gian nạp thay đổi | Một pipeline ngừng gửi phân vùng WEB | Có thể dẫn tới data drift giả do mất nguồn |

Một thay đổi schema có thể **gây** data drift nếu đơn vị hoặc tập mã được đọc sai. Một lỗi completeness có thể làm phân phối current lệch do thiếu một nhóm giao dịch. Nhưng data drift cũng có thể **hoàn toàn hợp lệ**, ví dụ lượng đơn tăng trong kỳ khuyến mại.

Đặc biệt, **concept drift không thể được chứng minh chỉ từ phân phối một trường X**. Nếu \(P(X)\) giữ nguyên nhưng \(P(Y\mid X)\) đổi, một detector chỉ nhìn \(X\) có thể không phát hiện gì. Ngược lại, thay đổi \(P(X)\) không tự khẳng định model accuracy đã giảm.

### 2.2. Drift khác outlier

- **Outlier**: một hoặc vài quan sát khác thường so với nhóm/baseline.
- **Drift**: **toàn bộ hình dạng hoặc tỷ trọng của phân phối** đang khác tham chiếu.

Ví dụ cả một nguồn nhân giá lên 1.000 do sai đơn vị: nếu chỉ tính IQR trong **batch current**, nhiều dòng vẫn nằm trong fence vì cả phân phối đã dịch chuyển. So với **baseline trước khi sự cố**, sự thay đổi phân phối có thể rất lớn.

Ngược lại, một đơn duy nhất trị giá hàng tỷ VND có thể là outlier nhưng không làm thay đổi đáng kể histogram của hàng triệu đơn.

## 3. Hợp đồng baseline: yếu tố quyết định chất lượng kết luận

Không có baseline “đúng” cho mọi câu hỏi. Trước khi chạy phép so sánh, phải định nghĩa **đường cơ sở được đại diện cho cái gì**.

| Trường hợp đồng | Ví dụ của bài | Vì sao cần |
|---|---|---|
| `metric_id/rule_version` | `dq.order_amount_drift.v1` | Bảo đảm cách so nhất quán |
| **Grain** | Một đơn bán hàng duy nhất | Tránh nhân đôi vì join dòng sản phẩm |
| **Thuộc tính và đơn vị** | `amount_kvnd`, **nghìn VND** | Không trộn VND và nghìn VND |
| **Population** | Đơn hợp lệ, kênh **WEB** | Không so hai tập có định nghĩa khác |
| **Khoảng baseline** | `[2026-11-01 00:00+07, 2026-11-11 00:00+07)` | Mốc tham chiếu rõ ràng |
| **Khoảng current** | `[2026-12-01 00:00+07, 2026-12-11 00:00+07)` | Cửa sổ kiểm tra rõ ràng |
| **Business timezone** | `Asia/Ho_Chi_Minh` (UTC+07) | Biết kỳ nghiệp vụ và biên ngày |
| **As-of** | `2026-12-11 12:00+07` | Không dùng sự kiện đến sau snapshot |
| **Eligibility** | `amount_kvnd > 0`; NULL/invalid đo riêng | Không làm lệch histogram |
| **Bins cố định** | `[0,100)`, `[100,500)`, `[500,+∞)` | Hai kỳ phải dùng đúng cùng ranh giới |
| **Phương pháp** | PSI dùng log tự nhiên; không smoothing khi mọi xác suất > 0 | Tái lập số đo |
| **Mẫu tối thiểu** | `n_valid >= 30` mỗi kỳ **trong ví dụ** | Tránh kết luận từ vài quan sát |
| **KPI kèm theo** | Missing rate, sample size, median/Q3, số dòng mỗi nhóm | Giải thích drift |
| **Trạng thái** | PROVISIONAL/FINAL/UNKNOWN, review status | Không đóng vội khi nguồn chưa đủ |
| **Owner và hành động** | Data steward + owner kênh WEB | Có người xác minh lý do thay đổi |

**Ngưỡng tối thiểu 30 chỉ là quy ước giảng dạy của bộ dữ liệu này**, không phải tiêu chuẩn thống kê phổ quát. Độ ổn định thực tế phụ thuộc số bin, tỷ lệ bin hiếm, ngưỡng cảnh báo và chi phí sai quyết định.

### 3.1. Vì sao chọn baseline là một quyết định nghiệp vụ?

Một baseline hợp lý phải:

1. Cùng định nghĩa **loại giao dịch**, **kênh**, **tiền tệ**, **đơn vị**.
2. Có **mức dữ liệu đầy đủ** và phiên bản schema đáng tin.
3. Không được lấy từ giai đoạn đã biết có lỗi nghiêm trọng.
4. Có đủ mẫu đại diện, không chỉ gồm ngày rất ít đơn.
5. Xét **mùa vụ, ngày trong tuần, chiến dịch, kỳ thanh toán** nếu chúng ảnh hưởng phân phối.
6. Có thể dựng lại bằng **snapshot, as-of, watermark/manifest và phiên bản rule**.

Nếu chọn một baseline “đang khỏe” nhưng không cùng population, cảnh báo có thể phản ánh **khác đối tượng** chứ không phải nguồn phát sinh bất thường.

## 4. Những kiểu đường cơ sở thường dùng

| Kiểu baseline | Cách chọn | Điểm mạnh | Rủi ro |
|---|---|---|---|
| **Fixed/approved reference** | Một snapshot đã phê duyệt, giữ nguyên qua nhiều lần so | Dễ đối chiếu và audit; không trôi theo sự cố | Có thể lỗi thời khi nghiệp vụ thay đổi hợp lệ |
| **Rolling window** | Cửa sổ lịch sử gần nhất đủ điều kiện | Phản ứng với sự thay đổi dần dần | Có thể “học theo” sự cố kéo dài |
| **Seasonally matched** | Cùng thứ/giờ/mùa vụ năm trước hoặc các tuần tương đồng | Giảm báo sai do chu kỳ | Cần đủ dữ liệu và định nghĩa mùa vụ |
| **Segment-specific** | Baseline riêng cho source, kênh, vùng, loại đơn | So các quần thể tương đồng | Nhóm nhỏ dẫn tới baseline thiếu ổn định |
| **Versioned challenger** | Baseline mới để so song song với baseline chính | Kiểm chứng migration/policy | Hai metric phải ghi rõ phiên bản |
| **Policy/reference distribution** | Phân phối mục tiêu được nghiệp vụ xác nhận | Hữu ích khi mới xây hệ thống | Có thể không phản ánh hành vi thực ban đầu |

Với rolling window, không nên **mỗi ngày thay baseline mà không giữ phiên bản**: một lỗi tăng chậm có thể được hấp thụ vào ngưỡng “bình thường” sau vài tuần. Có thể duy trì **fixed baseline làm điểm neo**, thêm rolling/seasonal để giải thích thay đổi.

### 4.1. Tránh “look-ahead” và sai thời điểm

- **Event time** là thời điểm nghiệp vụ của bản ghi, dùng để chọn cửa sổ.
- **Ingestion time** là lúc pipeline nhận được bản ghi.
- **Evaluated at** là lúc tiến hành so sánh.
- **Baseline snapshot version** là ảnh dữ liệu thực sự được dùng.

Không chọn “baseline tốt nhất” sau khi đã nhìn thấy current rồi tuyên bố kết quả kiểm định độc lập. Đừng dùng correction **được biết vào ngày mai** để giả lập báo cáo được tính hôm nay, trừ khi công bố rõ đó là **retrospective restatement**.

Nếu còn dữ liệu đến muộn, nên gắn **PROVISIONAL**; chỉ **FINAL** khi đã đạt điều kiện hoàn tất của nguồn, ví dụ manifest/checkpoint và thời gian trễ được cho phép.

## 5. Các thành phần của phân phối phải giám sát

Data drift có thể xảy ra mà **trung bình không đổi**. Do đó không chỉ so mean hoặc max.

| Loại dữ liệu | Đại lượng nên kiểm tra | Vấn đề có thể phát hiện |
|---|---|---|
| **Numeric** | Count, min/max, mean, median, Q1/Q3, histogram, PSI, KS, quantile changes | Dịch chuyển trung tâm, đuôi, phương sai, hình dạng |
| **Categorical** | Tỷ trọng từng mã, mã mới/mất, PSI/JS divergence, entropy | Thay đổi cơ cấu trạng thái, loại đơn, nguồn |
| **Boolean** | Tỷ lệ true/false, missing | Tỷ lệ hoạt động thay đổi |
| **Date/time** | Phân phối giờ/ngày/độ trễ, event vs ingestion | Ca xử lý thay đổi, lateness hoặc mất phân vùng |
| **Text** | Độ dài, ngôn ngữ, tỷ lệ trống, token, embedding theo policy | Input mới, lỗi encoding, template đổi |
| **Join/reference** | Tỷ lệ khóa có tham chiếu, orphan rate | Drift của referential integrity |
| **Data quality** | NULL, invalid, duplicate, accepted/rejected, freshness | Drift do pipeline/nguồn lỗi |

**Lưu riêng** ít nhất ba lớp:

1. **Volume/population:** tổng dòng và tỷ trọng nhóm nguồn.
2. **Quality eligibility:** missing, invalid, sentinel, parse error.
3. **Phân phối trong nhóm đủ điều kiện:** các tỷ trọng bin/quantile.

Nếu tỷ lệ NULL tăng, việc chỉ tính histogram trên giá trị **không NULL** có thể che sự suy giảm completeness. Nhưng nếu gộp NULL vào một bin của giá trị số, người sử dụng lại khó phân biệt **drift nghiệp vụ** với **sự cố chất lượng dữ liệu**. Trong bài này, **tính PSI trên 100 giá trị hợp lệ mỗi kỳ** và **đo missing rate riêng**.

## 6. Ví dụ chính: hai kỳ có cùng 100 giá trị hợp lệ

Một nhóm đơn **WEB** có giá trị `amount_kvnd` (đơn vị **nghìn VND**) trong hai kỳ tham chiếu/current. Các bin cố định theo hợp đồng:

- **LOW**: \([0,100)\).
- **MID**: \([100,500)\).
- **HIGH**: \([500,+\infty)\).

Giả sử các giá trị hợp lệ trong ví dụ chỉ nhận các mức `75`, `250`, `650` để dễ tính tay. Đây là **bộ dữ liệu tổng hợp để học công thức**, không phải mô hình đầy đủ của phân phối đơn hàng thực tế.

| Bin | Giá trị mẫu dùng để sinh dữ liệu | Baseline: count | Baseline: tỷ trọng | Current: count | Current: tỷ trọng | Chênh (pp) |
|---|---:|---:|---:|---:|---:|---:|
| LOW | 75 | **50** | **50%** | **30** | **30%** | **−20 pp** |
| MID | 250 | **30** | **30%** | **30** | **30%** | 0 pp |
| HIGH | 650 | **20** | **20%** | **40** | **40%** | **+20 pp** |
| **Tổng hợp lệ** | | **100** | **100%** | **100** | **100%** | 0 pp |

Có thể hình dung:

~~~text
                 BASELINE                          CURRENT
LOW   50%   █████████████████████████     30%   ███████████████
MID   30%   ███████████████               30%   ███████████████
HIGH  20%   ██████████                    40%   ████████████████████
~~~

Ở current, tỷ trọng HIGH đã **tăng từ 20% lên 40%**, tức **+20 điểm phần trăm** hay **gấp đôi về tỷ trọng**. Không có nghĩa là **40% bản ghi sai**.

### 6.1. Có thêm NULL nằm ngoài tập histogram

Đồng thời, nguồn có bản ghi thiếu `amount_kvnd`:

| Chỉ số | Baseline | Current |
|---|---:|---:|
| Dòng có amount dương/đủ điều kiện | 100 | 100 |
| Dòng amount NULL | **5** | **20** |
| Tổng input | **105** | **120** |
| Tỷ lệ missing | **5/105 ≈ 4,76%** | **20/120 ≈ 16,67%** |
| Chênh missing rate | | **+11,90 điểm phần trăm** |

Hai thông điệp khác nhau:

1. **Phân phối của các amount đủ điều kiện đã dịch chuyển.**
2. **Tính đầy đủ của amount cũng xấu đi.**

Không được chỉ báo PSI mà bỏ số NULL, cũng không được trộn NULL thành 0 để artificially tăng bin LOW. Nếu amount âm hoặc sai định dạng cũng xuất hiện, chúng phải có **`INVALID_VALUE` riêng**, không dùng để fit histogram số tiền bán hàng hợp lệ.

## 7. Tính PSI bằng tay trên ba bin

**Population Stability Index (PSI)** so hai phân phối đã được rời rạc hóa trên **cùng tập bin**. Với bin \(i\):

- \(p_i\): tỷ trọng baseline.
- \(q_i\): tỷ trọng current.

\[
\boxed{\mathrm{PSI}
=\sum_{i=1}^{K}(q_i-p_i)
\ln\left(\frac{q_i}{p_i}\right)}
\]

Dùng **log tự nhiên \(\ln\)**. Mỗi thành phần không âm khi \(p_i,q_i>0\), vì \(q_i-p_i\) và \(\ln(q_i/p_i)\) cùng dấu. Tổng PSI **không âm** và bằng 0 khi các tỷ trọng bằng nhau.

### 7.1. Tính từng bin

**LOW:** \(p=0{,}50\), \(q=0{,}30\).

\[
(0{,}30-0{,}50)\ln(0{,}30/0{,}50)
=(-0{,}20)\ln(0{,}6)
\approx\boxed{0{,}102165}.
\]

**MID:** \(p=q=0{,}30\).

\[
(0{,}30-0{,}30)\ln(1)=\boxed{0}.
\]

**HIGH:** \(p=0{,}20\), \(q=0{,}40\).

\[
(0{,}40-0{,}20)\ln(0{,}40/0{,}20)
=0{,}20\ln(2)
\approx\boxed{0{,}138629}.
\]

\[
\boxed{\mathrm{PSI}
=0{,}102165+0+0{,}138629
\approx0{,}240795}.
\]

| Bin | \(p_i\) | \(q_i\) | PSI contribution |
|---|---:|---:|---:|
| LOW | 0,500000 | 0,300000 | **0,102165** |
| MID | 0,300000 | 0,300000 | **0,000000** |
| HIGH | 0,200000 | 0,400000 | **0,138629** |
| **Tổng** | 1,000000 | 1,000000 | **0,240795** |

**PSI = 0,240795 không có nghĩa “24,0795% dữ liệu bị drift”**, cũng không phải xác suất lỗi hay tỷ lệ dữ liệu sai. Nó là **một chỉ số độ khác biệt không đơn vị** dựa trên tỷ trọng bin và logarithm.

### 7.2. Diễn giải các mức PSI

Một số tài liệu hoặc đội vận hành dùng **mốc tham khảo** như:

| PSI | Cách diễn giải gợi ý, không phải chuẩn bắt buộc |
|---|---|
| \(\mathrm{PSI}<0{,}1\) | Chưa có bằng chứng thay đổi lớn theo quy ước thông dụng |
| \(0{,}1\le\mathrm{PSI}<0{,}25\) | Đáng chú ý, cần kiểm tra ngữ cảnh |
| \(\mathrm{PSI}\ge0{,}25\) | Cần ưu tiên điều tra theo policy thông dụng |

Các mốc **0,1 / 0,25 chỉ là heuristic**, không phải mức ý nghĩa thống kê, không có sự bảo đảm universal theo kích thước mẫu, số bin hoặc hậu quả nghiệp vụ. Với **PSI ≈ 0,240795**, bộ ví dụ ở gần ranh giới 0,25 nhưng kết luận hợp lý là **có dịch chuyển tương đối rõ, cần đối chiếu nguyên nhân và mức ảnh hưởng** chứ không phải “chắc chắn sai”.

**Không dùng cùng threshold cho mọi dữ liệu.** Một mức PSI nhỏ có thể nghiêm trọng ở thuộc tính tuân thủ hoặc nhóm ít người; một mức lớn có thể hợp lệ trong đợt thay đổi chiến lược bán hàng.

## 8. Không chỉ PSI: mean, median và các phân vị thay đổi ra sao?

Vì các giá trị hợp lệ chỉ là 75, 250 và 650 nghìn VND, ta tính được thêm những đại lượng sau.

### 8.1. Trung bình

Baseline:

\[
\mu_B
=\frac{50(75)+30(250)+20(650)}{100}
=\boxed{242{,}5\text{ nghìn VND}}.
\]

Current:

\[
\mu_C
=\frac{30(75)+30(250)+40(650)}{100}
=\boxed{357{,}5\text{ nghìn VND}}.
\]

Chênh **+115 nghìn VND** trên mỗi đơn hợp lệ trong dữ liệu mô phỏng. Đây là thay đổi giá trị trung bình, **không tự chỉ ra nguyên nhân**.

### 8.2. Phân vị theo PERCENTILE_CONT

Với \(n=100\) và `PERCENTILE_CONT`:

- Q1 là nội suy giữa vị trí 25 và 26.
- Median là nội suy giữa vị trí 50 và 51.
- Q3 là nội suy giữa vị trí 75 và 76.

| Đại lượng | Baseline | Current | Thay đổi |
|---|---:|---:|---:|
| Q1 / P25 | 75 | 75 | 0 |
| **Median / P50** | **162,5** | **250** | **+87,5** |
| **Q3 / P75** | **250** | **650** | **+400** |
| Mean | 242,5 | 357,5 | +115 |
| HIGH share | 20% | 40% | +20 pp |

*Đơn vị của mean và quantiles: nghìn VND.*

Vì baseline có **50 dòng bằng 75**, median theo `PERCENTILE_CONT` nằm giữa giá trị thứ 50 bằng 75 và thứ 51 bằng 250, cho **162,5**. Current có 30 dòng 75 và 30 dòng 250, nên median ở vị trí 50 và 51 đều bằng 250.

**Nhiều quan sát có cùng một giá trị** khiến các phân vị thay đổi theo bước nhảy. Đây là đặc điểm dữ liệu, không phải lỗi nội suy. Một hệ thống giám sát nên lưu **phương pháp percentile, độ chính xác và sample_n**.

### 8.3. PSI và các phân vị bổ sung cho nhau

- **PSI theo bin** dễ giải thích về tỷ lệ rời các vùng giá trị.
- **Median/Q3** cho biết trung tâm và phần trên phân phối đổi bao nhiêu theo đơn vị tiền.
- **Missing rate** cho biết khả năng quan sát amount có suy giảm hay không.
- **Count/volume** phát hiện thay đổi số dòng dù tỷ trọng bin không đổi.
- **Outlier rate** đo tỷ lệ cực đoan theo một ngưỡng; không thay thế drift.
- **Source/cohort mix** cho thấy thay đổi là do hành vi trong một nhóm hay do cơ cấu nhóm.

Một dashboard tốt cần **nhiều góc nhìn liên kết được**, không gom mọi hiện tượng vào một con số “drift score” thiếu diễn giải.

## 9. Chọn bin và xử lý xác suất bằng 0

### 9.1. Bin phải có cùng ranh giới giữa hai kỳ

Với numeric, ví dụ chia:

\[
[0,100),\ [100,500),\ [500,+\infty).
\]

Các biên phải **không chồng lấn** và **bao phủ toàn bộ miền eligible**. Tại đúng **100** thuộc MID; tại đúng **500** thuộc HIGH. Không dùng `BETWEEN` hai biên đóng để một điểm rơi vào hai bin.

**Cần giữ bin cố định trong một lần so sánh.** Nếu baseline chọn Q1/Q2/Q3 để chia bin còn current lại **tự tính Q1/Q2/Q3 mới** cho mỗi kỳ, hai histogram không còn so các khoảng tương đương. Một phương án là tính quantile/bin edges **từ baseline được chốt**, rồi áp dụng **cùng edges** cho current.

Nếu các bin quá rộng, drift trong cùng một bin có thể **không nhìn thấy**; nếu quá hẹp, nhiều bin có số lượng nhỏ và chỉ số dễ dao động.

### 9.2. Zero bins và hạng logarithm

Với \(p_i=0\) hoặc \(q_i=0\), \(\ln(q_i/p_i)\) không hữu hạn; không thể áp công thức PSI nguyên thủy rồi tự gán vô cực thành 0.

Các cách xử lý phải được định nghĩa trước:

1. **New-category alert riêng:** nếu có mã mới chưa từng xuất hiện trong baseline, báo `NEW_CATEGORY` và mức tỷ trọng; không che nó trong PSI.
2. **Smoothing trên số đếm** với pseudo-count \(\alpha>0\):

\[
\widetilde p_i
=\frac{n_{B,i}+\alpha}{N_B+K\alpha},
\qquad
\widetilde q_i
=\frac{n_{C,i}+\alpha}{N_C+K\alpha}.
\]

Sau đó dùng \(\widetilde p_i,\widetilde q_i\) trong PSI. **Cùng tập K bin** và cùng quy tắc \(\alpha\) phải áp cho hai kỳ.
3. **Gộp bin hiếm** theo chính sách được duyệt từ trước; tránh gộp sau khi thấy kết quả chỉ để PSI nhỏ hơn.
4. **UNKNOWN/NOT_COMPARABLE** nếu thiếu sample, taxonomy thay đổi hoặc không có một tập bin chung hợp lệ.

**Không dùng `COALESCE(p,0)` hoặc `GREATEST(p,0.001)` vô điều kiện** rồi coi kết quả còn là phân phối xác suất chuẩn: các tỷ trọng có thể không cộng về 1 và metric phụ thuộc vào epsilon tùy tiện.

### 9.3. Categorical, mã mới và sentinel

Với trạng thái đơn hàng `NEW,PAID,SHIPPED,CANCELLED`, sử dụng **canonical code catalog đã chuẩn hóa và có version**. Nếu current có mã `RETURNED` mới:

- Phân biệt **đổi nghiệp vụ được phép** với **mã nguồn chưa ánh xạ**.
- Ghi `new_category_count/share`.
- Nếu có policy grouping `OTHER`, phải kiểm tra liệu nó có che một mã mới quan trọng.
- Không dùng thứ tự chữ cái của category để suy tính “khoảng cách” giữa các mã.
- Theo dõi thêm **schema/code-set version**; taxonomy mới có thể khiến PSI giữa hai kỳ không còn so trực tiếp được.

## 10. Cùng phân phối trong cohort nhưng tổng thể vẫn dịch chuyển

Giả sử có hai kênh:

- WEB: mỗi đơn **100 nghìn VND**, hoàn toàn không đổi.
- STORE: mỗi đơn **1.000 nghìn VND**, hoàn toàn không đổi.

Trong baseline có **80% WEB, 20% STORE**; current đổi thành **20% WEB, 80% STORE**.

| Thành phần | Baseline | Current |
|---|---:|---:|
| Giá trị trung bình trong WEB | 100 | 100 |
| Giá trị trung bình trong STORE | 1.000 | 1.000 |
| Tỷ trọng WEB | 80% | 20% |
| Tỷ trọng STORE | 20% | 80% |
| **Mean toàn bộ** | \(0{,}8(100)+0{,}2(1000)=280\) | \(0{,}2(100)+0{,}8(1000)=820\) |

Mean toàn bộ **tăng gần ba lần**, nhưng **mỗi cohort không đổi**. Đây là **thay đổi cơ cấu population**, không nhất thiết là drift của phân phối có điều kiện trong kênh.

Do đó một hệ thống cần đo:

1. **Population-mix drift**: tỷ trọng các channel/tenant/loại khách hàng có đổi không?
2. **Within-cohort drift**: phân phối amount **trong cùng kênh** có đổi không?
3. **Overall drift**: phân phối chung thực sự khác bao nhiêu?
4. **Cohort coverage**: có nhóm nào mới hoặc đã biến mất?

**Không gộp mọi nguyên nhân thành một cảnh báo.** Đổi cơ cấu kênh có thể là thay đổi kinh doanh hợp lệ, còn đổi đơn vị tiền bên trong kênh là tín hiệu kỹ thuật đáng nghi.

Đồng thời, không nên chia cohort thành những nhóm quá nhỏ chỉ để làm biến mất drift: mỗi nhóm cần **sample_n và khả năng giải thích**, cùng một chính sách fallback nếu quá ít dữ liệu.

## 11. Các thước đo drift khác PSI

### 11.1. Jensen–Shannon divergence (JSD)

JSD so hai phân phối rời rạc \(P,Q\) qua trung điểm:

\[
M=\frac{P+Q}{2},
\qquad
JSD(P,Q)=\tfrac12 KL(P\Vert M)+\tfrac12 KL(Q\Vert M).
\]

Với log tự nhiên, JSD có giá trị từ **0 đến \(\ln2\)**. Nếu dùng log cơ số 2, JSD thuộc **[0,1]**. Không được so JSD dùng natural log với threshold đặt cho \(\log_2\) mà không chuyển đổi.

Bộ ví dụ \((0{,}5,0{,}3,0{,}2)\) và \((0{,}3,0{,}3,0{,}4)\) có:

\[
JSD\approx\boxed{0{,}029623\text{ nats}}
\]

khi dùng log tự nhiên. Khác PSI, JSD trên tập bin chung được định nghĩa hữu hạn khi một bin có tỷ trọng 0 theo quy ước \(0\ln0=0\). Tuy nhiên, **binning, sample size và ngữ nghĩa dữ liệu** vẫn phải được quản trị.

### 11.2. Kolmogorov–Smirnov statistic (KS)

Với đặc trưng numeric, KS đo:

\[
D=\sup_x
\left|F_{\mathrm{base}}(x)-F_{\mathrm{current}}(x)\right|,
\]

tức khoảng cách lớn nhất giữa hai **hàm phân phối tích lũy thực nghiệm**. Trong ví dụ rời rạc ở bài, sau mức 75:

\[
F_B(75)=0{,}50,\qquad F_C(75)=0{,}30,
\]

nên **\(D=0{,}20\)**. Ở các khoảng khác, độ chênh không vượt 0,20 trong bộ ví dụ.

KS hữu ích với numeric nhưng:

- Một KS statistic lớn không có nghĩa tỷ lệ lỗi lớn.
- **p-value** phải tính theo giả định/phương pháp test phù hợp. Dữ liệu ví dụ có nhiều giá trị **trùng nhau (ties)**; cách tính p-value KS liên tục cổ điển có thể không phù hợp nếu bỏ qua tính rời rạc.
- Nếu test hàng nghìn thuộc tính mỗi ngày, cần kiểm soát **multiple testing**.
- Khi n rất lớn, khác biệt rất nhỏ vẫn có thể có ý nghĩa thống kê nhưng không quan trọng về nghiệp vụ.
- Khi n nhỏ, test thiếu power, không thể kết luận “không drift” chỉ vì p-value lớn.

### 11.3. Wasserstein distance / Earth Mover’s Distance

Với giá trị numeric trên **cùng đơn vị**, Wasserstein distance bậc 1 đo lượng “dịch chuyển” cần để biến phân phối này thành phân phối kia theo khoảng cách trục số. Nó có thể diễn giải theo **đơn vị amount**, nhưng cần kiểm soát outlier, scale và distribution tails.

Không nên dùng trực tiếp Wasserstein trên mã category **không có thứ tự/khoảng cách ý nghĩa** như `NEW,PAID,CANCELLED`.

### 11.4. So sánh các metric theo mục đích

| Metric | Phù hợp | Ưu điểm | Giới hạn |
|---|---|---|---|
| **PSI** | Numeric đã bin, categorical cùng code set | Đơn giản, giải thích đóng góp từng bin | Nhạy với binning, zero, sample size |
| **JSD** | Phân phối rời rạc cùng miền | Hữu hạn và đối xứng, hỗ trợ zero | Không thay chứng cứ nguyên nhân |
| **KS statistic** | Numeric có thứ tự | Không cần bin cố định để tính D | p-value cần giả định, ties/serial dependence |
| **Wasserstein** | Numeric có đơn vị/khoảng cách hợp lệ | Nhìn được độ dịch chuyển theo đại lượng | Nhạy scale/tails, khó dùng cho category |
| **Quantile delta** | Numeric | Dễ giải thích trung tâm/đuôi | Có thể bỏ thay đổi giữa các quantiles |
| **Missing/invalid-rate delta** | Chất lượng dữ liệu | Trực tiếp phát hiện completeness/validity shift | Không đại diện hình dạng valid distribution |

**Không có metric nào thay được điều tra nguồn.** Có thể dùng **PSI làm detector**, quantiles và missing rates làm **bằng chứng hỗ trợ**, kiểm tra phân nhóm để tìm nguyên nhân, sau đó mới phán định có phải vấn đề chất lượng dữ liệu không.

## 12. Cỡ mẫu, độ bất định và kiểm thử hồi quy

Trước khi tạo alert, phải bảo vệ những điều kiện sau:

- **Sample minimum:** cả hai cửa sổ đủ số lượng theo contract; không có 1–2 dòng rồi cho rằng histogram ổn định.
- **Cỡ bin:** mỗi bin quá ít dòng làm PSI dao động; cân nhắc bin chung, smoothing hoặc trạng thái UNKNOWN.
- **Độ phụ thuộc:** dữ liệu theo ngày từ cùng khách hàng có thể không độc lập; thống kê test cần xét cluster/serial correlation khi cần.
- **Nhiều phép thử:** mỗi ngày giám sát 5.000 cột sẽ có nhiều cảnh báo tình cờ nếu cứ dùng ngưỡng ý nghĩa không kiểm soát.
- **Mức khác biệt thực tế:** tăng missing rate từ 4% lên 5% có thể đáng quan tâm ở dữ liệu tuân thủ dù PSI của amount gần 0.
- **Độ ổn định qua cửa sổ:** một đột biến trong ngày khác với xu hướng ba tuần liên tiếp.
- **Độ phủ nguồn:** nếu một partition bị mất, histogram có thể drift dù giao dịch còn lại bình thường.

Có thể dùng **bootstrap có thiết kế phù hợp** để ước lượng khoảng tin cậy cho phân vị/metric, hoặc giả lập dữ liệu dưới baseline để hiệu chỉnh mức false alarm. Nhưng phương pháp lấy mẫu phải tôn trọng **đơn vị độc lập và nhóm nguồn**; bootstrap từng dòng khi dữ liệu lặp theo khách hàng có thể cho khoảng tin cậy quá hẹp.

**Đặt trạng thái UNKNOWN/INSUFFICIENT_SAMPLE** khi không thể so sánh đáng tin, không tự đánh PASS chỉ vì code không tính được một chỉ số.

## 13. PostgreSQL: tạo bộ dữ liệu chạy được

Các ví dụ dưới đây chạy trong **một session PostgreSQL** với **TEMP TABLE**; không thay đổi bảng sản xuất. Bộ dữ liệu được sinh **theo số đếm cố định**, không dùng random để mọi người nhận cùng kết quả.

Mỗi bản ghi có:

- `window_name` = `baseline` hoặc `current`.
- `cohort` = `WEB`.
- `amount_kvnd` = 75, 250, 650 hoặc NULL.
- `event_at` rơi trong **10 ngày của cửa sổ** tương ứng.
- `ingested_at` = event time + 1 giờ.

~~~sql
CREATE TEMP TABLE dq_demo_drift_orders (
    event_id TEXT PRIMARY KEY,
    window_name TEXT NOT NULL
        CHECK (window_name IN ('baseline','current')),
    cohort TEXT NOT NULL,
    amount_kvnd NUMERIC(12,0),
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL
);

WITH spec(window_name, bin_name, n_rows, amount_kvnd) AS (
    VALUES
      ('baseline','LOW',50,75::NUMERIC),
      ('baseline','MID',30,250::NUMERIC),
      ('baseline','HIGH',20,650::NUMERIC),
      ('baseline','MISSING',5,NULL::NUMERIC),
      ('current','LOW',30,75::NUMERIC),
      ('current','MID',30,250::NUMERIC),
      ('current','HIGH',40,650::NUMERIC),
      ('current','MISSING',20,NULL::NUMERIC)
),
expanded AS (
    SELECT
        format(
            '%s-%s-%s',
            s.window_name, s.bin_name, g.i
        ) AS event_id,
        s.window_name,
        'WEB'::TEXT AS cohort,
        s.amount_kvnd,
        (
            CASE
                WHEN s.window_name = 'baseline'
                    THEN TIMESTAMPTZ '2026-11-01 12:00+07'
                ELSE TIMESTAMPTZ '2026-12-01 12:00+07'
            END
            + ((g.i - 1) % 10) * INTERVAL '1 day'
        ) AS event_at
    FROM spec AS s
    CROSS JOIN LATERAL
        GENERATE_SERIES(1, s.n_rows) AS g(i)
)
INSERT INTO dq_demo_drift_orders
    (event_id, window_name, cohort,
     amount_kvnd, event_at, ingested_at)
SELECT
    event_id, window_name, cohort, amount_kvnd,
    event_at, event_at + INTERVAL '1 hour'
FROM expanded;

-- Phạm vi as-of cố định cho bài. Ở production,
-- lấy nguồn xác nhận completeness của từng kỳ.
CREATE TEMP VIEW dq_demo_drift_scoped AS
SELECT *
FROM dq_demo_drift_orders
WHERE cohort = 'WEB'
  AND ingested_at <=
      TIMESTAMPTZ '2026-12-11 12:00+07'
  AND (
    (
      window_name = 'baseline'
      AND event_at >= TIMESTAMPTZ '2026-11-01 00:00+07'
      AND event_at < TIMESTAMPTZ '2026-11-11 00:00+07'
    )
    OR
    (
      window_name = 'current'
      AND event_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
      AND event_at < TIMESTAMPTZ '2026-12-11 00:00+07'
    )
  );
~~~

**Vì sao dùng cả event time và ingestion time?** Bản ghi phải thuộc kỳ nghiệp vụ đúng và đã **có mặt trong snapshot as-of** của lần đánh giá. Nếu chỉ xét `ingested_at`, một event tháng 11 đến muộn trong tháng 12 có thể bị gán sai là dữ liệu nghiệp vụ tháng 12.

Ở thực tế, `window_name` nên được tính từ lịch và hợp đồng cửa sổ, không tin hoàn toàn nhãn do nguồn gửi. Bài sử dụng trường này để tạo dataset minh họa dễ đọc, nhưng view vẫn xác minh **mốc event_at** nằm trong cửa sổ tương ứng.

## 14. PostgreSQL: profiling trước khi tính drift

Trước hết, kiểm tra **count, NULL, điều kiện hợp lệ và mẫu số**:

~~~sql
SELECT
    window_name,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NULL
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd <= 0
    ) AS invalid_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd > 0
    ) AS valid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) / NULLIF(COUNT(*),0), 2
    ) AS missing_rate_pct
FROM dq_demo_drift_scoped
GROUP BY window_name
ORDER BY window_name;
~~~

Kết quả:

| window_name | input_rows | missing_rows | invalid_rows | valid_rows | missing_rate_pct |
|---|---:|---:|---:|---:|---:|
| baseline | **105** | **5** | 0 | **100** | **4,76** |
| current | **120** | **20** | 0 | **100** | **16,67** |

**Không chia số NULL cho số dòng hợp lệ.** Tỷ lệ missing của current đúng là **20/120**, không phải **20/100**. Khi source mất bản ghi ở ngoài tập đã nhận, tỷ lệ NULL có thể vẫn tốt; vì vậy nếu có expected volume/manifest, hãy đo thêm **completeness của bản ghi/partition**.

### 14.1. SQL phân vị và trung bình

~~~sql
WITH eligible AS (
    SELECT window_name,
           amount_kvnd::DOUBLE PRECISION AS amount
    FROM dq_demo_drift_scoped
    WHERE amount_kvnd > 0
)
SELECT
    window_name,
    COUNT(*) AS valid_n,
    ROUND(AVG(amount)::NUMERIC, 2) AS mean_kvnd,
    ROUND(
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount
        )::NUMERIC, 2
    ) AS q1_kvnd,
    ROUND(
        PERCENTILE_CONT(0.50) WITHIN GROUP (
            ORDER BY amount
        )::NUMERIC, 2
    ) AS median_kvnd,
    ROUND(
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount
        )::NUMERIC, 2
    ) AS q3_kvnd
FROM eligible
GROUP BY window_name
ORDER BY window_name;
~~~

Kết quả:

| window_name | valid_n | mean_kvnd | q1_kvnd | median_kvnd | q3_kvnd |
|---|---:|---:|---:|---:|---:|
| baseline | **100** | **242,50** | **75,00** | **162,50** | **250,00** |
| current | **100** | **357,50** | **75,00** | **250,00** | **650,00** |

**Lưu ý PostgreSQL:** `PERCENTILE_CONT` là ordered-set aggregate, dùng `WITHIN GROUP`. Ví dụ ép `DOUBLE PRECISION` phù hợp với dữ liệu nguyên nhỏ; với tiền tệ thực có ngưỡng sát biên, cần chính sách **precision/rounding** và thử nghiệm `NUMERIC` ở phần lưu trữ/báo cáo.

Đây là phép so **batch-level statistics**; chưa thể chỉ ra giao dịch nào sai.

## 15. PostgreSQL: histogram cố định và PSI

Dùng ba bin đã chốt. Lưu ý **không so giá trị NULL hoặc invalid** trong histogram số tiền hợp lệ.

~~~sql
WITH bins(bin_name, bin_order) AS (
    VALUES
        ('LOW'::TEXT, 1),
        ('MID'::TEXT, 2),
        ('HIGH'::TEXT, 3)
),
classified AS (
    SELECT
        window_name,
        CASE
            WHEN amount_kvnd < 100 THEN 'LOW'
            WHEN amount_kvnd < 500 THEN 'MID'
            ELSE 'HIGH'
        END AS bin_name
    FROM dq_demo_drift_scoped
    WHERE amount_kvnd > 0
),
counts AS (
    SELECT
        window_name, bin_name,
        COUNT(*)::NUMERIC AS n
    FROM classified
    GROUP BY window_name, bin_name
),
totals AS (
    SELECT
        window_name,
        COUNT(*)::NUMERIC AS total_n
    FROM classified
    GROUP BY window_name
),
probabilities AS (
    SELECT
        b.bin_name, b.bin_order,
        COALESCE(cb.n, 0) AS baseline_count,
        COALESCE(cc.n, 0) AS current_count,
        COALESCE(cb.n, 0)
            / NULLIF(tb.total_n, 0) AS p_base,
        COALESCE(cc.n, 0)
            / NULLIF(tc.total_n, 0) AS p_current
    FROM bins AS b
    LEFT JOIN counts AS cb
      ON cb.bin_name = b.bin_name
     AND cb.window_name = 'baseline'
    LEFT JOIN counts AS cc
      ON cc.bin_name = b.bin_name
     AND cc.window_name = 'current'
    LEFT JOIN totals AS tb
      ON tb.window_name = 'baseline'
    LEFT JOIN totals AS tc
      ON tc.window_name = 'current'
),
contributions AS (
    SELECT
        *,
        CASE
            WHEN p_base > 0 AND p_current > 0
                THEN (p_current-p_base)
                     * LN(p_current/p_base)
            ELSE NULL
        END AS psi_part
    FROM probabilities
)
SELECT
    bin_name,
    baseline_count, current_count,
    ROUND(p_base, 6) AS p_base,
    ROUND(p_current, 6) AS p_current,
    ROUND(psi_part, 6) AS psi_part,
    CASE
      WHEN COUNT(*) FILTER (
          WHERE p_base IS NULL OR p_current IS NULL
             OR p_base = 0 OR p_current = 0
      ) OVER () > 0
        THEN NULL
      ELSE ROUND(SUM(psi_part) OVER (), 6)
    END AS psi_total
FROM contributions
ORDER BY bin_order;
~~~

Kết quả:

| bin_name | baseline_count | current_count | p_base | p_current | psi_part | psi_total |
|---|---:|---:|---:|---:|---:|---:|
| LOW | 50 | 30 | 0,500000 | 0,300000 | 0,102165 | **0,240795** |
| MID | 30 | 30 | 0,300000 | 0,300000 | 0,000000 | **0,240795** |
| HIGH | 20 | 40 | 0,200000 | 0,400000 | 0,138629 | **0,240795** |

**Vì sao câu SQL không dùng `COALESCE(psi_part,0)` để tính total?** Nếu một bin có xác suất 0 ở một phía, công thức log chưa xác định. Coi contribution là 0 sẽ **che drift**, đặc biệt khi có category mới. Truy vấn trả **PSI NULL** nếu thiếu tổng hợp lệ hoặc có bin bằng 0; production có thể dùng **pseudo-count smoothing** theo hợp đồng rồi tính lại.

**Vì sao có `LEFT JOIN` với danh mục bin?** Để bin không có giá trị ở một cửa sổ **không biến mất khỏi báo cáo**. Nếu chỉ `INNER JOIN` giữa các bin quan sát được, ta có thể bỏ mất chính category/bin xuất hiện mới hoặc biến mất.

### 15.1. Lưu histogram làm artifact của mỗi lần chạy

Một bảng kết quả có thể có:

~~~text
run_id
dataset_id
baseline_snapshot_id
current_snapshot_id
cohort_key
feature_name
unit
bin_version
bin_id
bin_lower_inclusive
bin_upper_exclusive
baseline_count
current_count
baseline_valid_n
current_valid_n
baseline_share
current_share
psi_contribution
psi_total
smoothing_alpha
rule_version
evaluated_at
evaluation_status
~~~

Nếu lưu kết quả chỉ là `PSI=0.2408` mà không có **các bin, số đếm, phạm vi và phiên bản**, reviewer không biết loại drift nào đã xảy ra và không thể tái lập.

## 16. SQL giám sát hai chiều: drift và completeness

Một pipeline báo một con số drift nên đi kèm **change in missing rate**, sample size và trạng thái đánh giá. SQL dưới đây tính chênh lệch missing **theo điểm phần trăm**:

~~~sql
WITH rates AS (
    SELECT
        window_name,
        COUNT(*) AS all_n,
        COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) AS missing_n,
        100.0 * COUNT(*) FILTER (
            WHERE amount_kvnd IS NULL
        ) / NULLIF(COUNT(*),0) AS missing_pct
    FROM dq_demo_drift_scoped
    GROUP BY window_name
),
joined AS (
    SELECT
        b.all_n AS baseline_n,
        c.all_n AS current_n,
        b.missing_n AS baseline_missing_n,
        c.missing_n AS current_missing_n,
        b.missing_pct AS baseline_missing_pct,
        c.missing_pct AS current_missing_pct
    FROM rates AS b
    CROSS JOIN rates AS c
    WHERE b.window_name = 'baseline'
      AND c.window_name = 'current'
)
SELECT
    baseline_n, current_n,
    baseline_missing_n, current_missing_n,
    ROUND(baseline_missing_pct::NUMERIC, 2)
        AS baseline_missing_pct,
    ROUND(current_missing_pct::NUMERIC, 2)
        AS current_missing_pct,
    ROUND(
        (current_missing_pct-baseline_missing_pct)::NUMERIC,
        2
    ) AS missing_delta_pp
FROM joined;
~~~

Kết quả:

| baseline_n | current_n | baseline_missing_n | current_missing_n | baseline_missing_pct | current_missing_pct | missing_delta_pp |
|---:|---:|---:|---:|---:|---:|---:|
| 105 | 120 | 5 | 20 | **4,76** | **16,67** | **+11,90** |

Chênh `+11,90` là **điểm phần trăm**, không phải “tỷ lệ tăng 11,90%”. Nếu muốn phần trăm tăng tương đối, phải dùng phép chia theo rate cũ và xử lý trường hợp rate cũ bằng 0.

### 16.1. Chấm cảnh báo có trạng thái, không tự gán lỗi dữ liệu

Ví dụ một chính sách **chỉ để minh họa**:

- Chỉ chấm PSI khi mỗi kỳ có ít nhất **30 dòng eligible** và bin set hợp lệ.
- Có thể ghi **REVIEW_DRIFT** nếu PSI \(\ge0{,}2\).
- Có thể ghi **REVIEW_COMPLETENESS** nếu missing tăng ít nhất **5 điểm phần trăm**.
- Nếu thiếu baseline, snapshot hoặc sample → **UNKNOWN_INSUFFICIENT_EVIDENCE**.
- Chưa có bằng chứng nghiệp vụ → **không gán `ACCURACY_FAIL`**.

Với bộ dữ liệu này, **PSI≈0,240795** và **missing_delta≈+11,90pp**, nên cả hai đều tạo **finding để điều tra** theo policy minh họa. Điều đó không chứng minh phần giá trị HIGH tăng là lỗi và cũng không tự nói nguyên nhân missing tăng.

**Không chọn ngưỡng 0,2 / 5pp vì bài học có số 0,240795 và 11,90pp.** Trong production, ngưỡng phải được **chọn/kiểm định trên lịch sử, false alert budget, tác động và sự thay đổi hợp lệ**, sau đó lưu version và dùng holdout hoặc kỳ tương lai để đánh giá.

## 17. Java 17: tính phân phối, phân vị và PSI

Ví dụ Java 17 sau tự tạo **cùng bộ dữ liệu 225 dòng**:

- Baseline: 50 LOW + 30 MID + 20 HIGH + 5 MISSING = 105.
- Current: 30 LOW + 30 MID + 40 HIGH + 20 MISSING = 120.

Nó tính **tỷ lệ missing**, phân vị nội suy tuyến tính giống `PERCENTILE_CONT` cho các giá trị nguyên nhỏ của ví dụ, và PSI dùng **log tự nhiên**. Nếu một bin có xác suất 0, chương trình không tính bừa mà báo cần smoothing hoặc xử lý đặc biệt.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public final class DriftBaselineComparison {
    record Observation(String windowName, Long amountKvnd) {}

    record Profile(
        int allCount,
        int eligibleCount,
        int missingCount,
        int invalidCount,
        int[] binCounts,
        List<Long> sortedEligible
    ) {}

    static final String[] BINS = {"LOW", "MID", "HIGH"};

    static void add(
            List<Observation> observations,
            String window, Long amount, int times) {
        for (int i = 0; i < times; i++) {
            observations.add(new Observation(window, amount));
        }
    }

    static int binOf(long amountKvnd) {
        if (amountKvnd < 100) return 0;
        if (amountKvnd < 500) return 1;
        return 2;
    }

    static Profile profile(
            List<Observation> observations,
            String window) {
        int all = 0, missing = 0, invalid = 0;
        int[] counts = new int[3];
        List<Long> eligible = new ArrayList<>();

        for (Observation o : observations) {
            if (!window.equals(o.windowName())) {
                continue;
            }
            all++;
            Long amount = o.amountKvnd();
            if (amount == null) {
                missing++;
            } else if (amount <= 0) {
                invalid++;
            } else {
                counts[binOf(amount)]++;
                eligible.add(amount);
            }
        }
        Collections.sort(eligible);
        return new Profile(
            all, eligible.size(), missing, invalid,
            counts, eligible);
    }

    // PERCENTILE_CONT theo nội suy tuyến tính kiểu 0-based
    // index=(n-1)*p. Dữ liệu ví dụ dùng các số nhỏ hữu hạn.
    static double percentileCont(List<Long> sorted, double p) {
        if (sorted.isEmpty() || p < 0 || p > 1) {
            throw new IllegalArgumentException(
                "Insufficient data or invalid percentile");
        }
        double pos = (sorted.size()-1) * p;
        int lo = (int) Math.floor(pos);
        int hi = (int) Math.ceil(pos);
        double weight = pos - lo;
        return sorted.get(lo)
            + weight * (sorted.get(hi)-sorted.get(lo));
    }

    static void report(String name, Profile p) {
        double missingPct =
            100.0 * p.missingCount() / p.allCount();
        System.out.printf(Locale.ROOT,
            "%s total=%d valid=%d missing=%d "
            + "missing_rate=%.2f%% Q1=%.2f median=%.2f Q3=%.2f%n",
            name, p.allCount(), p.eligibleCount(),
            p.missingCount(), missingPct,
            percentileCont(p.sortedEligible(), 0.25),
            percentileCont(p.sortedEligible(), 0.50),
            percentileCont(p.sortedEligible(), 0.75));
    }

    static double psi(Profile base, Profile current) {
        if (base.eligibleCount() < 30
                || current.eligibleCount() < 30) {
            throw new IllegalStateException(
                "UNKNOWN_INSUFFICIENT_SAMPLE");
        }

        double total = 0.0;
        for (int i = 0; i < BINS.length; i++) {
            double p =
                base.binCounts()[i] / (double) base.eligibleCount();
            double q =
                current.binCounts()[i]
                / (double) current.eligibleCount();

            if (p <= 0 || q <= 0) {
                throw new IllegalStateException(
                    "ZERO_BIN: choose approved smoothing policy");
            }
            double part = (q-p) * Math.log(q/p);
            total += part;
            System.out.printf(Locale.ROOT,
                "%s base=%d/100 p=%.6f current=%d/100 "
                + "q=%.6f psi_part=%.6f%n",
                BINS[i], base.binCounts()[i], p,
                current.binCounts()[i], q, part);
        }
        return total;
    }

    public static void main(String[] args) {
        List<Observation> observations = new ArrayList<>();
        add(observations, "baseline", 75L, 50);
        add(observations, "baseline", 250L, 30);
        add(observations, "baseline", 650L, 20);
        add(observations, "baseline", null, 5);

        add(observations, "current", 75L, 30);
        add(observations, "current", 250L, 30);
        add(observations, "current", 650L, 40);
        add(observations, "current", null, 20);

        Profile baseline = profile(observations, "baseline");
        Profile current = profile(observations, "current");

        report("baseline", baseline);
        report("current", current);
        double score = psi(baseline, current);
        double deltaMissingPp =
            100.0 * current.missingCount() / current.allCount()
            - 100.0 * baseline.missingCount() / baseline.allCount();

        System.out.printf(Locale.ROOT,
            "PSI=%.6f missing_delta=%.2fpp%n",
            score, deltaMissingPp);
    }
}
~~~

Kết quả mong đợi:

~~~text
baseline total=105 valid=100 missing=5 missing_rate=4.76% Q1=75.00 median=162.50 Q3=250.00
current total=120 valid=100 missing=20 missing_rate=16.67% Q1=75.00 median=250.00 Q3=650.00
LOW base=50/100 p=0.500000 current=30/100 q=0.300000 psi_part=0.102165
MID base=30/100 p=0.300000 current=30/100 q=0.300000 psi_part=0.000000
HIGH base=20/100 p=0.200000 current=40/100 q=0.400000 psi_part=0.138629
PSI=0.240795 missing_delta=11.90pp
~~~

### 17.1. Giới hạn của mã mẫu

- Java dùng `long` cho số tiền nghìn VND **nguyên** và `double` cho phân vị/PSI; đây không phải logic quyết toán tiền. Với dữ liệu tiền thực có độ chính xác cao, cần kiểm thử kiểu số và chính sách rounding.
- Chương trình gom cả dữ liệu vào RAM và sắp xếp; production có thể cần **distributed aggregation**, histogram sketch hoặc baseline đã materialize.
- `psi()` ném lỗi khi có bin xác suất 0; production nên có **reason/status** và smoothing có version thay vì để job chết mà không có output.
- Mẫu tối thiểu 30, ba bin và ngưỡng khác chỉ là **contract minh họa**, không phải quy định áp dụng mọi nguồn.
- Java trong bài tính từ dữ liệu tĩnh; bản chạy thật cần **event_at, ingested_at, snapshot/as-of, source, cohort, baseline_version** giống SQL.
- Phương pháp `PERCENTILE_CONT` của Java dùng nội suy, nên **không thay trực tiếp cho `PERCENTILE_DISC`** hoặc một sketch xấp xỉ mà không ghi phương pháp.
- Khi thêm group, tạo một `Profile` cho **mỗi (source, cohort, feature, time window)**; không trộn các đơn vị hay ngữ nghĩa khác nhau.

## 18. Phân loại kết quả và hành động của data-quality pipeline

Một bộ trạng thái hữu ích:

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| **STABLE** | Metric nằm trong ngưỡng giám sát đã duyệt, đủ chứng cứ | Tiếp tục monitoring; không đồng nghĩa mọi record đều đúng |
| **REVIEW_DRIFT** | PSI/quantile/JS/KS vượt ngưỡng đáng chú ý | Mở finding theo feature/cohort/window |
| **REVIEW_COMPLETENESS** | Missing, invalid hoặc expected-volume drift | Điều tra nguồn và eligibility |
| **NEW_CATEGORY** | Mã mới xuất hiện ngoài baseline/catalog | Xác minh source contract, mapping, taxonomy |
| **UNKNOWN_INSUFFICIENT_SAMPLE** | Ít quan sát, window chưa hoàn tất | Chờ đủ data hoặc baseline fallback có phê duyệt |
| **UNKNOWN_NOT_COMPARABLE** | Khác unit, schema, definition, cohort hoặc bin set | Không tính chỉ số so trực tiếp |
| **PROVISIONAL** | Chưa chốt nguồn/watermark, có khả năng late arrivals | Theo dõi và phát hành lại khi hoàn tất |
| **CONFIRMED_INCIDENT** | Drift có chứng cứ do lỗi nguồn/pipeline | Correction, backfill, downstream impact review |
| **ACCEPTED_BUSINESS_CHANGE** | Drift được xác minh do thay đổi nghiệp vụ hợp lệ | Ghi nhận và xem xét baseline mới có phê duyệt |

**STABLE không bảo đảm accuracy tốt.** Một pipeline có thể lưu sai đơn vị từ đầu cả baseline lẫn current; PSI gần 0 nhưng hai kỳ đều sai. **REVIEW_DRIFT cũng không bảo đảm có lỗi** vì chiến dịch bán hàng có thể thay đổi phân phối một cách hợp lệ.

### 18.1. Phân loại nguồn gốc drift sau cảnh báo

Có thể kiểm tra theo thứ tự:

1. **Data contract:** cột, enum, đơn vị, timezone có đổi không?
2. **Data volume:** có mất partition hoặc một nguồn ngừng gửi không?
3. **Completeness/validity:** NULL, parse, sentinel, duplicate, orphan thay đổi?
4. **Population composition:** có mix của WEB/STORE, tenant hoặc category thay đổi?
5. **Business events:** chiến dịch, mùa vụ, chính sách giá, khai trương cửa hàng?
6. **Temporal issues:** late arrivals, CDC replay, correction hồi tố, as-of không đồng nhất?
7. **Reference truth:** đối soát với nguồn gốc/manifest/chứng từ để xác minh lỗi thật.
8. **Downstream impact:** bảng phân tích, BI, ML, SLA, báo cáo tài chính có bị ảnh hưởng?

Không đi thẳng tới việc **cap dữ liệu** hoặc **đổi baseline để tắt cảnh báo** nếu chưa có chứng cứ. Đó là cách làm ẩn lỗi thay vì cải thiện chất lượng.

## 19. Vì sao drift có thể do pipeline chứ không phải người dùng thay đổi?

Một số kịch bản:

### 19.1. Mất phân vùng hoặc thiếu nguồn

Giả sử hệ thống có hai nguồn WEB/STORE. Một ingestion job ngừng nhận WEB, khiến current chỉ có STORE. Phân phối amount toàn hệ thống dịch chuyển lên, dù hành vi của mỗi nguồn không đổi.

**Kiểm tra:** expected partitions/manifest, counts theo source, giao dịch theo event time, ingestion lag. Không mặc định drift là thay đổi chi tiêu của khách hàng.

### 19.2. Đổi đơn vị tiền

Nguồn chuyển từ VND sang nghìn VND nhưng pipeline vẫn đọc trường là VND. Các phân vị có thể giảm khoảng **1.000 lần**. Nếu chỉ dùng IQR **nội bộ batch current**, nhiều dòng vẫn nằm trong khoảng bình thường; so với baseline là tín hiệu mạnh.

**Kiểm tra:** schema version, tên/định nghĩa cột, unit contract, tỷ lệ scale, đối chiếu hóa đơn. Sửa **mapping đơn vị** có lineage; không tự nhân tất cả current lên 1.000 khi chưa xác nhận.

### 19.3. Mã chuẩn đổi mà chưa được ánh xạ

Nguồn thêm trạng thái `RETURNED`; pipeline gộp vào `OTHER`. PSI trên `OTHER` tăng, hoặc phân phối các mã cũ giảm. Tùy business, đó có thể là **mã mới hợp lệ** hoặc lỗi ánh xạ.

**Kiểm tra:** catalog canonical, source code-set version, số lượng unknown/unmapped, thời gian hiệu lực và approval.

### 19.4. Dữ liệu đến muộn

Current mới được nạp 70%, còn phần đã nạp chủ yếu là đơn giá trị cao xử lý nhanh. Histogram current tạm thời lệch mạnh. Khi những đơn khác đến sau, PSI giảm.

**Kiểm tra:** watermark/grace, manifest, completeness của partition, event-vs-ingestion time. Không phát hành `FINAL` chỉ vì đã có một số bản ghi.

### 19.5. Chỉnh sửa hồi tố

Một correction phát hành sau khi kỳ cũ đã đóng làm thay đổi phân phối baseline. Nếu baseline bị UPDATE tại chỗ mà không giữ snapshot, lần chạy PSI hôm nay không thể tái lập PSI hôm qua.

**Kiểm tra:** bitemporal metadata, CDC log, snapshot version, `evaluated_at`, `valid_from/to`, `published_at`. Giữ cả phiên bản trước và bản `RESTATED` khi cần.

## 20. Thiết kế pipeline giám sát drift có thể giải thích

~~~mermaid
flowchart TD
    A["Source snapshots + manifest + data contract"] --> B["Validate schema, grain, unit, time, eligibility"]
    B --> C{"Có thể so sánh baseline/current?"}
    C -- "Không" --> U["UNKNOWN_NOT_COMPARABLE + owner"]
    C -- "Có" --> D["Chọn baseline đã chốt theo source/cohort/season"]
    D --> E["Profile: volume, NULL, invalid, phân vị"]
    E --> F["Histogram cùng bin + count + PSI/JS/KS"]
    F --> G{"Sample và completeness đã đủ?"}
    G -- "Không" --> P["PROVISIONAL/UNKNOWN + chờ manifest"]
    G -- "Có" --> H["So metric với policy threshold"]
    H -- "Ổn" --> I["STABLE + tiếp tục monitor"]
    H -- "Vượt" --> J["REVIEW_DRIFT / REVIEW_COMPLETENESS"]
    J --> K["Đối chiếu nguồn, chiến dịch, cohort, CDC, lineage"]
    K --> L{"Có lỗi dữ liệu thật?"}
    L -- "Có" --> M["CONFIRMED_INCIDENT + correction/backfill"]
    L -- "Không" --> N["ACCEPTED_BUSINESS_CHANGE + baseline review"]
    L -- "Chưa rõ" --> O["PENDING_REVIEW + evidence request"]
    M --> Q["Versioned result, impact, downstream retest"]
    N --> Q
    O --> Q
    I --> Q
    P --> Q
    U --> Q
~~~

### 20.1. Một lần đánh giá nên lưu gì?

| Nhóm | Metadata nên giữ |
|---|---|
| **Định danh** | `run_id`, `dataset_id`, `feature_name`, `cohort_key` |
| **Population** | `grain`, `source_system`, `business_key`, `channel`, `unit` |
| **Cửa sổ** | `baseline_start/end`, `current_start/end`, `business_timezone` |
| **Snapshot** | `baseline_snapshot_id`, `current_snapshot_id`, `evaluated_at` |
| **Quy tắc** | `rule_version`, `baseline_version`, `bin_version`, `normalization_version` |
| **Method** | `metric_name`, `log_base`, `smoothing_alpha`, `percentile_method`, `min_n` |
| **Dữ liệu đo** | `baseline_n`, `current_n`, `bin_counts/shares`, `NULL/invalid`, `median/Q3` |
| **Kết quả** | `PSI`, `JSD`, `KS_D`, `missing_delta_pp`, `status`, `reason_code` |
| **Đánh giá** | `owner`, `severity`, `review_status`, `evidence_ref`, `resolution_ref` |
| **Vòng đời** | `result_version`, `published_at`, `supersedes_result_id`, `backfill_ref` |

Không cần log toàn bộ dữ liệu cá nhân chỉ để đánh giá phân phối: thường có thể lưu **aggregate theo bin và ID snapshot**. Nếu một phân nhóm rất nhỏ có nguy cơ lộ thông tin nhạy cảm, phải giới hạn quyền xem và mức chi tiết công bố.

### 20.2. Cảnh báo theo hai trục

Một cảnh báo có thể kèm cả:

- **Độ khác biệt thống kê:** PSI, quantile delta, mức drift của cohort.
- **Rủi ro nghiệp vụ:** ảnh hưởng số tiền, tính trọng yếu của trường, số downstream, SLA, tính khôi phục.
- **Chất lượng chứng cứ:** số lượng mẫu, completeness, snapshot đã chốt hay chưa.

Một PSI cao trên một field ít quan trọng không nhất thiết cần severity cao. Ngược lại, một thay đổi nhỏ ở **tỷ lệ record không tìm được khóa cha** của dữ liệu thanh toán có thể đáng chặn pipeline.

## 21. Kiểm thử chất lượng rule và đo false alert

Một detector drift cũng có thể **báo sai hoặc bỏ sót**. Cần kiểm định bằng lịch sử và nhãn điều tra, không chỉ kiểm chứng công thức.

### 21.1. Tập test nên có

| Kịch bản | Kỳ vọng |
|---|---|
| Hai kỳ giống phân phối và đủ mẫu | PSI gần 0, không cần review nếu các điều kiện khác đạt |
| Tỷ trọng HIGH tăng mạnh | PSI và HIGH contribution tăng |
| Tăng NULL nhưng phân phối valid giữ nguyên | Missing-rate alert; PSI valid có thể gần 0 |
| Mất toàn bộ nguồn WEB | Volume/source-mix finding; không coi population unchanged |
| Có category mới | NEW_CATEGORY hoặc smoothing theo version, không bỏ category |
| Baseline chỉ có vài dòng | UNKNOWN_INSUFFICIENT_SAMPLE |
| Hai kỳ khác tiền tệ/đơn vị | UNKNOWN_NOT_COMPARABLE |
| Mã canonical được đổi định nghĩa | Yêu cầu mapping/contract version trước khi so |
| Ngày hiện tại chưa đầy đủ vì late arrivals | PROVISIONAL |
| Đổi bin width khi current khác baseline | Chặn so PSI trực tiếp |
| Thay baseline sau khi hồi tố | Phát hành result version mới, giữ kết quả cũ |
| Tỷ trọng channel đổi, từng channel không đổi | Mix drift, không tự khẳng định within-cohort drift |

### 21.2. Precision và recall của drift alert

Một drift detector có thể có:

- **False alert:** báo drift đáng lo nhưng review xác nhận khác biệt hợp lệ/không đáng hành động theo mục tiêu.
- **Missed incident:** sự cố nguồn làm sai dữ liệu nhưng detector không gắn cờ; ví dụ lỗi trong cùng bin hoặc lỗi phủ đều toàn bộ baseline lẫn current.
- **Unknown:** chưa đủ chứng cứ để biết drift có thuộc loại cần hành động hay không.

Nếu muốn đo **precision/recall của cảnh báo sự cố**, phải có **bộ nhãn độc lập**, lấy mẫu cả những cửa sổ **không cảnh báo**, và ghi `label_snapshot`. Không coi mọi cửa sổ “không mở incident ticket” là negative đáng tin.

Điều chỉnh threshold cần đánh giá trên **holdout window/source**, cùng một hợp đồng baseline/metric, không chọn ngưỡng dựa trên dữ liệu test rồi công bố điểm test như kiểm định khách quan.

## 22. Bài tập thực hành

Một đội vận hành muốn kiểm tra phân phối `order_amount` theo **ba bin cố định** trong hai cửa sổ. Cùng đơn vị, cùng kênh, cùng định nghĩa đơn hợp lệ và cả hai cửa sổ đã được chốt.

| Bin | Baseline count | Current count |
|---|---:|---:|
| LOW | **60** | **40** |
| MID | **30** | **40** |
| HIGH | **10** | **20** |
| **Tổng giá trị hợp lệ** | **100** | **100** |

Ngoài các dòng hợp lệ trên, baseline có **2 dòng amount NULL**, current có **8 dòng amount NULL**. Không có invalid value khác.

**Yêu cầu**

1. Tính tỷ trọng \(p_i\) và \(q_i\) của từng bin.
2. Tính **PSI contribution** của từng bin và tổng PSI bằng \(\ln\) tự nhiên; làm tròn 6 chữ số thập phân.
3. Cho biết bin nào đóng góp PSI lớn nhất và tỷ trọng HIGH thay đổi bao nhiêu điểm phần trăm.
4. Tính missing rate của mỗi kỳ và chênh lệch theo **điểm phần trăm**.
5. Nếu một rule ghi `REVIEW_DRIFT` khi PSI \(\ge0{,}15\), bộ dữ liệu này có tạo finding không? Có được kết luận amount sai không?
6. Nếu baseline có 0 dòng ở HIGH còn current có 10 dòng ở HIGH, PSI theo công thức nguyên thủy sẽ gặp vấn đề gì?
7. Nêu cách smoothing pseudo-count với \(\alpha=0{,}5\) trong trường hợp có K=3 bin và baseline/current đều 100 dòng eligible.
8. Nếu current chủ yếu đến từ STORE trong khi baseline chủ yếu đến từ WEB, có thể khẳng định cùng phân phối trong từng kênh đã drift không?
9. Nếu cả phân phối current tăng 1.000 lần do đổi đơn vị nhưng người vận hành không sửa contract, bước kiểm tra nào phải báo trước khi tính PSI?
10. Nếu các event của current chưa nạp đủ và vẫn còn trong grace period, kết quả nên mang trạng thái gì?
11. Viết phác thảo SQL tính histogram và PSI với `LEFT JOIN` trên danh mục bin.
12. Nêu **ít nhất tám metadata** cần giữ để tái lập kết quả khi baseline được cập nhật.
13. Trong trường hợp histogram vẫn bằng nhau nhưng giá trị **bên trong mỗi bin** thay đổi đáng kể, cần kiểm tra metric nào thêm?
14. Nếu thêm dữ liệu vào baseline sau chốt do correction hồi tố, có nên ghi đè PSI cũ không? Giải thích.

### 22.1. Đáp án gợi ý

**Câu 1.** Tỷ trọng:

| Bin | \(p_i\) baseline | \(q_i\) current | Chênh |
|---|---:|---:|---:|
| LOW | 0,60 | 0,40 | −0,20 |
| MID | 0,30 | 0,40 | +0,10 |
| HIGH | 0,10 | 0,20 | +0,10 |

**Câu 2.** Tính bằng log tự nhiên:

\[
\begin{aligned}
PSI_{LOW}
&=(-0{,}20)\ln(0{,}40/0{,}60)
\approx\boxed{0{,}081093},\\
PSI_{MID}
&=(0{,}10)\ln(0{,}40/0{,}30)
\approx\boxed{0{,}028768},\\
PSI_{HIGH}
&=(0{,}10)\ln(0{,}20/0{,}10)
\approx\boxed{0{,}069315}.
\end{aligned}
\]

Tổng PSI \(\approx0{,}081093+0{,}028768+0{,}069315=\boxed{0{,}179176}\).

**Câu 3.** Đóng góp lớn nhất là **LOW** (\(\approx0{,}081093\)). Tỷ trọng HIGH tăng **10 điểm phần trăm** từ 10% lên 20%.

**Câu 4.** Baseline có \(\,100+2=102\) dòng, missing rate \(2/102\approx\boxed{1{,}96\%}\). Current có \(100+8=108\) dòng, missing rate \(8/108\approx\boxed{7{,}41\%}\). Chênh \(\approx\boxed{+5{,}45\text{ pp}}\).

**Câu 5.** Có, vì \(\mathrm{PSI}\approx0{,}179176\ge0{,}15\). Kết luận là **REVIEW_DRIFT** theo policy minh họa, **không phải xác nhận lỗi dữ liệu**. Phải điều tra nguồn và nghiệp vụ.

**Câu 6.** Vì \(p_{HIGH}=0\), biểu thức \(\ln(q/p)\) không xác định hữu hạn. Cần policy xử lý **new-bin/zero-bin**, có thể báo `NEW_CATEGORY` và/hoặc smoothing trên số đếm.

**Câu 7.** Với \(\alpha=0{,}5\), K=3 và N=100:

\[
\widetilde p_i=\frac{n_{B,i}+0{,}5}{101{,}5},
\quad
\widetilde q_i=\frac{n_{C,i}+0{,}5}{101{,}5}.
\]

Dùng cùng danh mục ba bin, cùng \(\alpha\) và version. Đây không phải tự sửa dữ liệu gốc; chỉ là quy ước tính metric.

**Câu 8.** Không. Có thể chỉ là **population mix drift**. Phải so **tỷ trọng kênh** và **phân phối có điều kiện trong từng kênh**.

**Câu 9.** Kiểm tra **schema/unit/currency contract** và chuẩn hóa đơn vị có chứng cứ. Hai tập khác unit là **NOT_COMPARABLE**, không được so PSI như đang cùng đại lượng.

**Câu 10.** **PROVISIONAL**, hoặc UNKNOWN nếu chưa đủ sample/coverage. Chỉ chốt FINAL khi manifest/watermark và grace đạt yêu cầu.

**Câu 11.** Ý tưởng SQL: phân loại `amount` vào ba bin cố định; group by `window_name,bin` để đếm; LEFT JOIN tất cả bin với counts của hai kỳ; chia theo **valid count** mỗi kỳ; tính \((q-p)\ln(q/p)\) sau khi kiểm tra sample và zero-bin; lưu count, share, version. Ví dụ:

~~~sql
WITH bins(bin_name) AS (
    VALUES ('LOW'::TEXT), ('MID'::TEXT), ('HIGH'::TEXT)
),
counts AS (
    SELECT
        window_name, bin_name,
        COUNT(*)::NUMERIC AS n
    FROM preclassified_valid_amounts
    GROUP BY window_name, bin_name
)
SELECT
    b.bin_name,
    COALESCE(cb.n,0) AS baseline_count,
    COALESCE(cc.n,0) AS current_count
FROM bins AS b
LEFT JOIN counts AS cb
  ON cb.bin_name=b.bin_name AND cb.window_name='baseline'
LEFT JOIN counts AS cc
  ON cc.bin_name=b.bin_name AND cc.window_name='current';
~~~

Đây là **phác thảo** giả định có bảng `preclassified_valid_amounts`; câu SQL chạy đầy đủ và xử lý tỷ lệ/PSI đã có ở mục 15.

**Câu 12.** Ví dụ: `run_id`, `feature_name`, `source_system`, `cohort_key`, `baseline_window_start/end`, `current_window_start/end`, `baseline_snapshot_id`, `current_snapshot_id`, `evaluated_at`, `bin_version`, `rule_version`, `unit`, `baseline_n`, `current_n`, `missing_count`, `PSI`, `smoothing_alpha`, `result_version`, `evidence_ref`.

**Câu 13.** Bổ sung **quantiles, mean/median, KS statistic, Wasserstein distance hoặc các bin mịn hơn đã phê duyệt**, đồng thời kiểm tra cỡ mẫu và drift trong cohort.

**Câu 14.** **Không ghi đè PSI cũ.** Giữ baseline snapshot và result version cũ; tái tính với snapshot mới, lưu `result_version`, thời điểm/as-of, correction reference và trạng thái `RESTATED` khi có phê duyệt.

## 23. Checklist triển khai

- [ ] Đã định nghĩa **data drift** khác concept/target/schema/quality drift.
- [ ] Đã chốt **grain, source, cohort, unit/currency, business timezone và cửa sổ**.
- [ ] Đã quản trị **baseline snapshot và baseline version**, không chọn baseline sau khi nhìn current.
- [ ] Đã thống nhất **điều kiện đủ mẫu**, watermark/manifest và PROVISIONAL/FINAL.
- [ ] Đã tách **input volume, NULL/invalid, valid distribution** với mẫu số riêng.
- [ ] Đã dùng **cùng bin edges** và cùng canonical code domain ở hai kỳ.
- [ ] Đã xử lý **zero-bin/new-category** theo policy có phiên bản, không thay 0 tùy ý.
- [ ] Đã tính **PSI và đóng góp từng bin**, kèm count/share và ngưỡng được duyệt.
- [ ] Đã giám sát **median/Q1/Q3, missing rate và population-mix drift**.
- [ ] Đã kiểm tra **mùa vụ, cohort size, sample uncertainty và multiple comparisons** khi phù hợp.
- [ ] Đã xây quy trình **review nguồn, hợp đồng, đơn vị, volume, late arrival và business changes**.
- [ ] Đã lưu **snapshot/as-of, rule/bin/normalizer versions, evidence, owner và result version**.
- [ ] Đã có kiểm thử hồi quy cho **drift thật, dữ liệu thiếu, schema đổi, không đủ mẫu, cùng cohort và nhóm mới**.
- [ ] Đã phân biệt **REVIEW_DRIFT** với **CONFIRMED_INCIDENT**, không tự sửa raw hay cap outlier.

## 24. Ghi nhớ

- **Data drift** nói rằng phân phối \(P_{\mathrm{current}}(X)\) **khác** \(P_{\mathrm{baseline}}(X)\); nó **không tự chứng minh** lỗi dữ liệu hoặc concept drift.
- Baseline phải có **population, time window, timezone, unit, snapshot và version** rõ ràng.
- **PSI** so tỷ trọng trên cùng tập bin: \(\sum_i(q_i-p_i)\ln(q_i/p_i)\). Nó là một **chỉ số không đơn vị**, không phải phần trăm dữ liệu lỗi.
- Bộ ví dụ có **100 valid mỗi kỳ**, `LOW/MID/HIGH = 50/30/20 → 30/30/40`, **PSI ≈ 0,240795**.
- **Missing rate** cũng đổi từ **4,76% lên 16,67%**; cần báo riêng vì PSI trên tập valid không thấy hết vấn đề completeness.
- **Binning, new categories, zero bins, cohort mix, sample size, seasonality và late arrivals** có thể thay đổi kết quả đo.
- Kết hợp **PSI với phân vị, KS/JSD hoặc các metric thích hợp, volume và quality metrics** để giải thích, không dựa vào một ngưỡng bất biến.
- **Drift detection là mở đầu điều tra.** Muốn xác nhận lỗi cần nguồn có thẩm quyền, chứng cứ, owner và đánh giá tác động.
- SQL/Java và dashboard phải lưu **cùng bin, cùng snapshot/as-of và rule version** để dữ liệu được kiểm soát, có thể so sánh và tái lập.

Trong **DATA_QUALITY**, phát hiện dịch chuyển dữ liệu so với đường cơ sở giúp người vận hành nhận ra **sự thay đổi của phân phối** trước khi nó lan tới báo cáo, cảnh báo, mô hình hay quyết định nghiệp vụ. Khi đo đúng population, thời gian và đơn vị; công bố số đếm/độ phủ; phân tách thay đổi hợp lệ với sự cố nguồn; và bảo toàn bằng chứng cùng phiên bản, hệ thống giám sát sẽ bảo vệ **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu một cách có thể kiểm chứng.
