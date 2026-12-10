# So sánh phân bố giữa nguồn, thời kỳ và nhóm nghiệp vụ

**Chương:** Phân bố và biến động  
**Module:** `DATA_QUALITY`

Một hệ thống báo cáo rằng tỷ lệ đơn hàng `PAID` giảm từ **60%** xuống **50%** sau lần nâng cấp pipeline. Đó có phải lỗi dữ liệu? Chưa chắc. Có thể số đơn ở trạng thái `PENDING` tăng do chính sách thanh toán thay đổi; một hệ thống nguồn mới có thời gian xử lý dài hơn; hoặc một phần đơn của kỳ mới **chưa kịp đồng bộ**. Nếu chỉ nhìn tỷ lệ tổng, chúng ta cũng có thể bỏ qua một lỗi nằm trong nhóm cửa hàng nhỏ nhưng có rủi ro cao.

Tương tự, hai nguồn có cùng số đơn trung bình **500.000 đồng** nhưng phân bố rất khác:

~~~text
Nguồn A: 100k, 100k, 100k, 700k, 1.500k
Nguồn B: 500k, 500k, 500k, 500k, 500k
Trung bình cả hai = 500k.
~~~

Trung bình bằng nhau **không chứng minh** dữ liệu có cùng phân bố. Khi phân tích chất lượng dữ liệu, phải xem cả **tỷ lệ từng nhóm giá trị, phân vị, vùng đuôi, giá trị thiếu, trạng thái bất hợp lệ và sự khác nhau về thành phần quần thể**.

**So sánh phân bố** (*distribution comparison*) là việc đối chiếu hình dạng và tỷ trọng của dữ liệu giữa **nguồn A/B**, **kỳ gốc/kỳ mới**, hoặc **nhóm nghiệp vụ** trên một định nghĩa đo thống nhất. **Distribution drift** là sự thay đổi đáng chú ý của phân bố theo thời gian hoặc ngữ cảnh. Drift có thể chỉ ra lỗi schema, mapping, missingness, duplication, clock/timezone, sự kiện kinh doanh thật hoặc thay đổi đối tượng người dùng; **drift không tự đồng nghĩa dữ liệu sai**.

Bài học thuộc `DATA_QUALITY`: ngoài định dạng, cần đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thực hành profiling, thiết lập chỉ số và ngưỡng, điều tra bất thường, quản lý bản ghi lỗi và giám sát pipeline bằng **PostgreSQL/Java**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chốt **đơn vị quan sát, tập so sánh, nguồn, thời kỳ, nhóm nghiệp vụ, snapshot và as-of** trước khi tính drift.
2. Phân biệt **dịch chuyển phân bố thật**, **thay đổi thành phần nhóm**, **sai lệch do lấy mẫu**, **thiếu dữ liệu**, **nạp muộn** và **thay đổi schema/mapping**.
3. So sánh phân bố biến **phân loại** bằng bảng tỷ trọng, chênh lệch điểm phần trăm, **total variation (TV)**, **PSI** và **Jensen–Shannon divergence (JS)**.
4. So sánh biến **số** bằng phân vị, khoảng giá trị, fixed bins và nhận diện thay đổi ở đuôi phân bố.
5. Không nhầm **tỷ lệ có mẫu số nhỏ**, cột NULL, nhóm không còn hoạt động hoặc một nguồn chưa chốt với kết luận drift.
6. Phát hiện hiện tượng **Simpson’s paradox**: mọi nhóm con đều cải thiện nhưng tỷ lệ tổng lại xấu đi vì cơ cấu nhóm đổi.
7. Viết PostgreSQL để tạo expected grid, phân bố aligned categories, quantiles, PSI, kiểm tra new categories và chuẩn hóa cơ cấu nhóm.
8. Viết Java 17+ để so sánh phân bố theo tập bucket thống nhất, xử lý bucket bằng 0 và trả trạng thái có thể kiểm toán.
9. Thiết kế ngưỡng, backtest, điều tra nguyên nhân, cảnh báo và tái xử lý idempotent dựa trên bằng chứng thay vì tự sửa dữ liệu theo score.

## 1. Trước khi đo phân bố: chúng ta đang so sánh điều gì?

### 1.1. Ba hướng so sánh và câu hỏi khác nhau

| Hướng | Ví dụ | Câu hỏi | Rủi ro ngộ nhận |
| --- | --- | --- | --- |
| **Giữa nguồn** | CRM và APP cùng phát đơn hàng. | Hai nguồn quan sát cùng quần thể, cùng field/semantics hay không? | Khác tỷ lệ vì phạm vi nguồn khác nhau, không phải dữ liệu hỏng. |
| **Giữa thời kỳ** | 01–14/11 so 15–28/11. | Phân bố thay đổi theo thời gian? | Kỳ mới chưa complete, có lễ/khuyến mãi hoặc đổi business timezone. |
| **Giữa nhóm nghiệp vụ** | Bán lẻ và bán sỉ; miền Bắc và miền Nam. | Khác biệt là đặc trưng hợp lệ của nhóm hay anomaly? | So nhóm khác quy mô/chính sách như thể phải có phân bố giống nhau. |

Cả ba hướng có thể kết hợp: so **APP trước/sau deploy**, tách theo **khu vực** và so thêm với **POS làm nguồn đối chứng**. Đó là cách tránh việc một số đo tổng hợp đẹp hoặc xấu che mất nguyên nhân.

### 1.2. Grain của dữ liệu quyết định ý nghĩa của mẫu số

| Đơn vị | Ví dụ | Mẫu số để tính phân bố |
| --- | --- | --- |
| **Physical receipt** | Một message được nhận nhiều lần do retry. | Số lần nhận; hữu ích cho lỗi ingestion, **không** đại diện số đơn. |
| **Logical order** | Một đơn theo khóa nghiệp vụ đã dedupe. | Số đơn logic trong cohort được xác định. |
| **Order-state event** | Một sự kiện chuyển trạng thái. | Số sự kiện trạng thái; một đơn có thể có nhiều. |
| **Customer** | Một người theo identity contract. | Số khách logic đã xác nhận; tránh false merge/split. |
| **Inspected record** | Một record thực sự được kiểm rule. | Số record đủ điều kiện đã kiểm; dùng cho tỷ lệ invalid. |
| **Active source-day** | Một nguồn được kỳ vọng hoạt động trong ngày. | Số source-days đủ điều kiện; dùng cho độ tin cậy pipeline. |

Không so phân bố `order_status` theo **số bản ghi vật lý** của APP với theo **số order logic** của CRM. Cần quy định mỗi order lấy trạng thái tại **cùng thời điểm as-of**, hoặc chuyển mục tiêu thành so phân bố **sự kiện** nếu đó là grain cần quan sát.

### 1.3. Hợp đồng so sánh (comparison contract)

Một bản cấu hình tối thiểu:

~~~text
comparison_id        = ORDER_STATUS-APP-v1
entity_type          = ORDER
metric_field         = order_status_canonical
metric_semantics     = status of logical order as known at snapshot
tenant_id            = A
source_system        = APP
business_group       = RETAIL
reference_window     = [2026-11-01, 2026-11-15)
current_window       = [2026-11-15, 2026-11-29)
business_timezone    = Asia/Ho_Chi_Minh
source_snapshot_id   = DQ-SNAP-20261201
mapping_version      = STATUS-MAP-v2
allowed_categories   = PAID | PENDING | CANCELLED | OTHER_VALID
missing_bucket       = __MISSING__
invalid_bucket       = __INVALID__
rule_version         = DIST-COMPARE-v1
baseline_version     = BASE-202611-v1
as_of                = 2026-12-01T00:00:00+07:00
~~~

Các giá trị là **minh họa**, không phải chính sách triển khai mặc định. Phải lưu cả hai biên cửa sổ **[bắt đầu, kết thúc)** để một bản ghi không bị đếm ở hai kỳ. Nếu dữ liệu được nạp muộn sau `as_of`, cần xuất **snapshot và kết quả đánh giá mới**, không âm thầm thay mẫu số của báo cáo cũ.

### 1.4. Sáu điều kiện để so sánh hợp lệ

1. **Cùng định nghĩa:** `PAID` từ hai nguồn có thể tương đương nghiệp vụ hoặc khác nhau nếu một nguồn ghi khi capture, nguồn khác khi settle. Cần mapping được phê duyệt.
2. **Cùng loại thực thể/grain:** order logic với order logic; không trộn người, giao dịch và lần nhận.
3. **Tập đối tượng có thể so:** cùng tenant, vùng, currency, sản phẩm, trạng thái hoạt động, quyền truy cập và quy tắc chọn cohort.
4. **Cùng mốc thời gian:** event/business date và giờ cắt sổ đã xác nhận, có xử lý late arrivals.
5. **Đủ dữ liệu:** kỳ reference/current đã COMPLETE theo manifest hoặc có trạng thái quan sát riêng; **NULL khác số 0**.
6. **Cùng cách biểu diễn:** canonical categories, đơn vị, bins, missing-value logic và precision policy có version.

Nếu một điều kiện quan trọng không đạt, trạng thái nên là `NOT_COMPARABLE`, `PENDING` hoặc `CHECK_ERROR`; **không dùng điểm drift bằng 0 để biểu diễn không so được**.

## 2. Phân bố là gì và đo theo cách nào?

### 2.1. Với biến phân loại

Cho nhóm \(g\), kỳ \(t\), bucket \(b\). Đặt \(n_{g,t,b}\) là số record thuộc bucket \(b\) và:

\[
N_{g,t}=\sum_{b\in B}n_{g,t,b}.
\]

Tỷ trọng:

\[
p_{g,t,b}=\frac{n_{g,t,b}}{N_{g,t}},
\qquad N_{g,t}>0.
\]

**Tập bucket \(B\) phải giống nhau** giữa hai kỳ. Nếu kỳ mới có giá trị `REFUNDED` mà kỳ cũ không có, phải giữ bucket mới với count reference = **0 đã xác nhận**, không xóa category ấy chỉ vì chưa tồn tại trước đây.

Với dữ liệu chất lượng, nên đưa **`__MISSING__` và `__INVALID__` thành những bucket minh bạch** khi phân tích toàn bộ record. Đồng thời có thể tính phân bố **chỉ trên tập VALID** để tách hai câu hỏi:

- **Phân bố toàn bộ đầu vào** thay đổi ra sao, kể cả sự gia tăng thiếu/hỏng?
- **Phân bố các giá trị hợp lệ** thay đổi ra sao nếu đã loại record không dùng được?

Hai phép đo có **mẫu số khác nhau**; báo cả hai khi có rủi ro. Nếu chỉ so VALID mà bỏ qua 30% record mới trở thành INVALID, biểu đồ có thể trông không đổi dù chất lượng dữ liệu giảm nghiêm trọng.

### 2.2. Với biến số

Thay vì chỉ trung bình, cần quan sát ít nhất:

| Chỉ số | Phản ánh | Điều cần lưu ý |
| --- | --- | --- |
| `count_valid, missing, invalid` | Độ bao phủ và khả năng dùng dữ liệu. | Tập VALID co lại có thể làm quantile đẹp giả. |
| Mean | Mức trung bình. | Nhạy với outlier và thay đổi tỷ lệ nhóm. |
| Median/p50 | Giá trị giữa phân bố. | Có thể giữ nguyên khi đuôi thay đổi mạnh. |
| p90/p95/p99 | Vùng đuôi, giá trị lớn. | Nhóm ít record có quantile không ổn định. |
| Min/max | Miền giá trị quan sát. | Một ngoại lệ có thể kéo rất mạnh. |
| IQR = p75 − p25 | Độ trải phần giữa. | Không mô tả hết cực trị. |
| Fixed-bin histogram | Tỷ trọng trong các khoảng đã quy định. | Biên bin phải giữ nguyên giữa nguồn/kỳ. |
| Unit/precision | VND, USD, giây/millisecond, decimal scale. | Sai đơn vị tạo “drift” cực lớn giả. |

Không lấy hai trường `amount_vnd` và `amount_usd` rồi so trực tiếp giá trị số. Nếu cần chuẩn hóa tiền tệ, phải có **đơn vị, tỷ giá/mốc chuyển, precision và nguồn tỷ giá được duyệt**. So tốc độ đáp ứng giây với millisecond cũng có thể tạo dịch chuyển hàng nghìn lần nếu không chuẩn hóa.

### 2.3. Với các metric dạng tỷ lệ

Tỷ lệ lỗi của nhóm \(g\):

\[
r_g=\frac{\text{invalid records}_g}{\text{inspected eligible records}_g}
\quad \text{khi inspected}_g>0.
\]

So **phân bố tỷ lệ lỗi theo nhóm** cần giữ **tử số, mẫu số, cỡ mẫu, định nghĩa rule và phạm vi**. Nhóm 1 lỗi/2 record có tỷ lệ 50% nhưng không cung cấp cùng độ tin cậy với 500 lỗi/1.000 record.

Trường hợp `inspected=0` không có tỷ lệ quan sát; **không** `COALESCE(0/0,0)` để đưa vào nhóm “0% lỗi”.

## 3. Trường hợp cụ thể: phân bố trạng thái đơn hàng đổi như thế nào?

Giả sử hai kỳ đã COMPLETE, mỗi kỳ có 1.000 **logical orders** cùng tenant, nguồn và cohort đủ điều kiện.

| Trạng thái sau canonical mapping | Reference count | Reference share | Current count | Current share | Chênh lệch |
| --- | ---: | ---: | ---: | ---: | ---: |
| `PAID` | 600 | 60% | 500 | 50% | **−10 điểm %** |
| `PENDING` | 300 | 30% | 360 | 36% | **+6 điểm %** |
| `CANCELLED` | 50 | 5% | 80 | 8% | **+3 điểm %** |
| `__MISSING__` | 30 | 3% | 40 | 4% | **+1 điểm %** |
| `__INVALID__` | 20 | 2% | 20 | 2% | 0 điểm % |
| **Tổng** | **1.000** | **100%** | **1.000** | **100%** | — |

**Bước 1 — kiểm tra mẫu số:** cả hai là 1.000 order logic, chứ không phải một kỳ đếm order còn một kỳ đếm event/replay. Cả hai đã chốt cùng quy tắc `as_of`/độ trễ tương đương.

**Bước 2 — xem bucket:** `PAID` giảm 10 điểm phần trăm, `PENDING` tăng 6 điểm, `CANCELLED` tăng 3 điểm, `__MISSING__` tăng 1 điểm.

**Bước 3 — đặt giả thuyết:** liệu có thay đổi bước thanh toán, nguồn mới bị chậm settle, schema gửi thiếu status, hoặc thay đổi hành vi khách hàng? Chỉ con số chưa đủ xác nhận nguyên nhân.

**Bước 4 — so nhóm con:** thử tách theo `business_segment` và `source_system`; một nhóm mới có thể là nguyên nhân của dịch chuyển tổng.

**Bước 5 — dùng bằng chứng DQ:** kiểm tra reconciliation trạng thái, source-to-target mapping, count theo webhook/manifest, trạng thái nguồn tại cùng `as_of` và các bản ghi không hợp lệ.

### 3.1. Total variation (TV): đo thay đổi tỷ trọng

Với hai phân bố \(p_b\) và \(q_b\) trên cùng bucket:

\[
\operatorname{TV}(p,q)
=\frac{1}{2}\sum_{b\in B}|p_b-q_b|,
\qquad 0\leq\operatorname{TV}\leq1.
\]

Ở bảng trên:

\[
\operatorname{TV}
=\frac{|0{,}60-0{,}50|
       +|0{,}30-0{,}36|
       +|0{,}05-0{,}08|
       +|0{,}03-0{,}04|
       +|0{,}02-0{,}02|}{2}
=0{,}10.
\]

TV = **0,10** là mức khác biệt của phân bố (10% khối xác suất theo diễn giải toán học), **không phải** “10% record chắc chắn bị sai”. Nếu nguồn có 10.000 record thay vì 1.000, TV tương tự vẫn có thể xảy ra; độ chắc chắn thống kê lại khác.

### 3.2. Đổi tỷ lệ có thể do business chứ không do DQ

Nếu chương trình cho phép khách chọn “thanh toán khi nhận hàng”, tỷ lệ `PENDING` tăng có thể đúng. Nếu API mới đổi nhãn `PAID` thành `DONE` mà mapping không cập nhật, `__INVALID__` sẽ tăng — một tín hiệu lỗi hợp lệ. Nếu ngày current chưa chốt, rất nhiều order còn `PENDING` vì late settlement; so với reference đã chốt **không công bằng**.

**Kết luận đúng:** TV và bảng tỷ lệ giúp **định vị thay đổi**, nhưng nguyên nhân và trạng thái `CONFIRMED_DQ_INCIDENT` phải dựa vào evidence độc lập.

## 4. Chỉ số cho categorical drift

### 4.1. Chênh lệch điểm phần trăm và tỉ số

Với bucket \(b\):

\[
\Delta_b=q_b-p_b,\qquad
\text{percentage-point change}=100\Delta_b.
\]

Một bucket tăng từ 2% lên 4% có:

- **+2 điểm phần trăm**.
- **+100% thay đổi tương đối** (tăng gấp đôi).

Không gọi “tăng 100 điểm phần trăm”. Tỷ lệ tương đối có thể rất lớn khi baseline gần 0; cần báo **count gốc, mẫu số và điểm phần trăm** trước khi diễn giải.

### 4.2. Population Stability Index (PSI)

Với các tỷ trọng \(p_b\) (reference) và \(q_b\) (current):

\[
\operatorname{PSI}(p,q)
=\sum_{b\in B}(p_b-q_b)\ln\!\left(\frac{p_b}{q_b}\right).
\]

PSI luôn không âm khi các xác suất đều **dương**, bằng 0 khi hai phân bố bằng nhau và tăng khi chúng khác biệt. Về mặt toán học, với các bucket dương, nó cũng bằng **tổng của hai KL divergence theo hai chiều**. Không coi PSI là xác suất có lỗi hay trực tiếp là p-value.

**Lưu ý zero bucket:** nếu reference có 0 và current có giá trị dương, log chứa phép chia 0. Cần công bố chính sách **smoothing** (ví dụ thêm \(\alpha=0{,}5\) vào count của từng bucket đã định nghĩa trước):

\[
\tilde p_b=\frac{n_{p,b}+\alpha}{N_p+\alpha K},
\qquad
\tilde q_b=\frac{n_{q,b}+\alpha}{N_q+\alpha K}.
\]

Ở đây \(K\) là số bucket cố định, gồm missing/invalid nếu đó là định nghĩa. **Smoothing thay đổi giá trị PSI**; với nhóm nhỏ tác động có thể rất lớn. Nếu \(N_p=0\) hoặc \(N_q=0\), không được đưa ra PSI “so sánh” chỉ từ pseudo-counts: trạng thái phải là `NO_OBSERVATIONS`.

Các ngưỡng hay được truyền miệng như PSI 0,1 hoặc 0,25 **không phải tiêu chuẩn phổ quát**. Ngưỡng và mức cảnh báo phải được **hiệu chuẩn theo field, sample size, số bins, chính sách smoothing và false-alert budget**.

### 4.3. Jensen–Shannon divergence (JS)

Đặt \(m_b=(p_b+q_b)/2\). Khi dùng log tự nhiên:

\[
\operatorname{JS}(p,q)
=\frac12\sum_{b\in B}p_b\ln\frac{p_b}{m_b}
 +\frac12\sum_{b\in B}q_b\ln\frac{q_b}{m_b},
\]

với quy ước \(0\ln(0/m)=0\). **JS có chặn trên \(\ln 2\approx0{,}6931\) nats**; nếu dùng log cơ số 2 thì cận trên là **1 bit**. Không so giá trị JS ở các đơn vị khác nhau mà không chuyển đổi.

Khác PSI, JS vẫn **hữu hạn** khi một bên có bucket xác suất 0. Nhưng không vì thế mà bỏ qua vấn đề cỡ mẫu: một bucket xuất hiện một lần trong 3 record vẫn có thể tạo thay đổi lớn do ngẫu nhiên.

### 4.4. So sánh các độ đo

| Độ đo | Ưu điểm | Hạn chế / lưu ý |
| --- | --- | --- |
| **Chênh lệch theo bucket** | Dễ giải thích cho nghiệp vụ. | Nhiều bucket, không tóm tắt toàn phân bố. |
| **TV** | Đơn giản, đối xứng, trong [0,1], xử lý bucket 0. | Không phản ánh khoảng cách số học giữa các numeric bins. |
| **PSI** | Dễ theo dõi phân bố dạng bins đã cố định. | Nhạy zero/smoothing, số bins, không là xác suất lỗi. |
| **JS** | Đối xứng, hữu hạn với zero, có cận rõ. | Cần ghi đơn vị log và hiệu chuẩn ngưỡng. |
| **Chi-square/G-test** | Kiểm định thống kê cho bảng tần suất khi điều kiện phù hợp. | Sample lớn khiến khác biệt nhỏ cũng có ý nghĩa thống kê; expected count quá thấp vi phạm giả định. |
| **Cramér’s V / effect size** | Đo độ lớn liên hệ trong bảng phân loại. | Cũng phụ thuộc thiết kế bảng và không tự giải thích hướng thay đổi. |

**Điểm drift khác xác suất lỗi.** Cần phân biệt **độ lớn dịch chuyển (effect size)**, **độ bất định do lấy mẫu (uncertainty)** và **tác động nghiệp vụ (severity)**.

## 5. So numeric distributions: phân vị và fixed bins

### 5.1. Vì sao chỉ so mean không đủ?

Hai nguồn đều có mean 500.000 đồng:

~~~text
A = [100000, 100000, 100000, 700000, 1500000]
B = [500000, 500000, 500000, 500000, 500000]
~~~

Với A: median = **100.000**, max = **1.500.000**. Với B: median = **500.000**, max = **500.000**. Nếu chỉ so mean sẽ bỏ sót thay đổi trong mức phổ biến và đuôi phân bố.

Trong DQ, một dịch chuyển ở p99 có thể làm lộ:

- Lỗi quy đổi cent ↔ đồng.
- Nhân giá trị 1.000 lần do đơn vị.
- Lỗi join **fanout** làm tổng tiền tăng.
- Nhóm khách sỉ xuất hiện trong current.
- Sự thay đổi sản phẩm hoặc mức giá thật.

Mỗi khả năng cần **đối soát nguồn/khoá/quy tắc**, không tự sửa khoản tiền chỉ vì là outlier.

### 5.2. Cố định biên bins theo hợp đồng

Giả sử metric `amount_vnd` đã được chuẩn hóa tiền tệ/precision. Dùng các bins:

| Bucket | Điều kiện |
| --- | --- |
| `B1_0_100K` | \(0\le x<100.000\) VND |
| `B2_100K_500K` | \(100.000\le x<500.000\) VND |
| `B3_500K_2M` | \(500.000\le x<2.000.000\) VND |
| `B4_2M_PLUS` | \(x\ge2.000.000\) VND |
| `__MISSING__` | Giá trị thiếu theo hợp đồng. |
| `__INVALID__` | Sai định dạng, đơn vị, âm ngoài policy hoặc parser lỗi dữ liệu được phân loại. |

Hai khoảng kề nhau dùng **[start,end)**, không chồng biên. Một quan sát 100.000 phải vào **B2**, không nằm ở cả B1 lẫn B2. Không tự chia bins theo **quantiles riêng của từng kỳ** rồi đem so bin số 1 với bin số 1: biên sẽ đổi và phép so mất ý nghĩa.

### 5.3. Các chỉ số numeric khác

- **KS statistic** đo khoảng cách lớn nhất giữa hai cumulative distribution functions (CDF); có thể hữu ích cho dữ liệu số có nhiều quan sát, nhưng p-value chịu ảnh hưởng cỡ mẫu, ties và giả định. Không dùng KS như bằng chứng một source sai.
- **Wasserstein-1 / earth mover’s distance** tính khác biệt có xét **khoảng cách giá trị**, mang đơn vị của metric và nhạy scale; chỉ so sau chuẩn hóa đơn vị.
- **Quantile shifts** (p50/p90/p99) trực quan nhưng không xác nhận hai phân bố bằng nhau khi các quantile này trùng.
- **Standardization theo exposure/quy mô** cần thiết trước khi so số lượng của nhóm lớn/nhỏ. Một cửa hàng có 100 giao dịch/ngày và một kho có 100.000 giao dịch/ngày không nhất thiết phải có count giống nhau.

**Không winsorize/cắt đuôi âm thầm** trước kiểm tra: một đuôi rất dài có thể chính là bằng chứng lỗi. Nếu báo cả phân bố thô và phân bố đã giới hạn để xem cấu trúc, phải ghi rõ tỷ lệ record bị cắt và rule version.

## 6. Tránh so “táo với cam” giữa các nguồn

### 6.1. Cùng tên trường có thể khác ý nghĩa

| Trường | Nguồn A | Nguồn B | Có thể so trực tiếp? |
| --- | --- | --- | --- |
| `order_status` | `PAID` khi capture thanh toán. | `SUCCESS` khi đơn đã settle. | **Không**, trừ khi định nghĩa event và mapping tương thích. |
| `amount` | VND ở độ chính xác đồng. | Đơn vị **cent** hoặc ngoại tệ. | Không, trước khi chuẩn hóa unit/currency. |
| `event_date` | Ngày UTC. | Ngày theo `Asia/Ho_Chi_Minh`. | Không nếu chưa xác định business date. |
| `customer_type` | Retail/Wholesale theo hợp đồng bán. | VIP/Normal theo số điểm. | Không có mapping trực tiếp. |
| `email` | Chỉ khách có email. | Toàn bộ khách. | So trên mẫu có email sẽ gây selection bias. |
| `country` | Theo nơi cư trú. | Theo IP của phiên đăng nhập. | Không tương đương theo ngữ nghĩa. |

Một nguồn có tỷ lệ `PENDING` cao hơn có thể do nó nhận **đơn mới trong ngày**, trong khi nguồn khác chỉ xuất **đơn đã thanh toán**. Đây là khác biệt **cohort** hơn là lỗi status.

### 6.2. Cross-source comparison và record-level reconciliation

Có hai phép đo cần tách:

1. **Distribution-level:** so tỷ lệ `PAID/PENDING` trên quần thể mỗi nguồn. Tín hiệu rộng, có thể phát hiện mapping bug.
2. **Record-level reconciliation:** nối các **order ID tương ứng** trong hai hệ thống tại cùng `as_of`, kiểm tra từng trạng thái, missing/extra records, lag và version.

Hai nguồn có **phân bố tổng giống hệt** vẫn có thể sai từng bản ghi: nguồn A gắn sai 100 đơn `PAID` thành `PENDING`, nguồn B mắc lỗi ngược lại ở 100 đơn khác, tỷ lệ tổng có thể giữ nguyên. Vì vậy **distribution equality không chứng minh consistency hoặc accuracy ở cấp bản ghi**.

Ngược lại, phân bố khác có thể đúng nếu quần thể không giống nhau. Khi có khóa nối, nên phân tách:

- **Matched cohort**: những order cả hai nguồn đều có, so trạng thái theo cùng as-of.
- **A-only/B-only cohorts**: khác biệt completeness/coverage, không đổ hết cho status drift.
- **Within matched cohort**: so phân bố và đối soát cặp để phát hiện mapping hoặc lag.

### 6.3. So theo thời kỳ phải có lịch tương đương

Ví dụ reference gồm 14 ngày thường, current gồm 14 ngày có khuyến mãi lớn hoặc Tết; biến động có thể là **mùa vụ/kết cấu hoạt động thật**. Nên:

- So cùng loại ngày trong tuần, cùng chu kỳ chốt, có thông tin lễ/Tết/khuyến mãi.
- Chốt điều kiện kỳ **COMPLETE** và watermark/lag SLA.
- Dùng expected calendar để nhìn ra **nguồn không gửi dòng nào**, tránh chỉ nhóm các dòng có thật.
- Xem cấu trúc traffic/product/region trước khi gán drift cho chất lượng.
- Không “điều chỉnh mùa vụ” bằng cách xóa mọi điểm bất thường chưa giải thích; điều đó có thể che lỗi thật.

## 7. Simpson's paradox: tổng xấu hơn dù từng nhóm cải thiện

### 7.1. Ví dụ tỷ lệ invalid trong hai phân khúc

Giả sử hai kỳ có 1.000 record đủ điều kiện kiểm, nhưng tỷ trọng **nhóm A/B đảo chiều**.

| Kỳ | Phân khúc | Invalid | Inspected | Tỷ lệ invalid |
| --- | --- | ---: | ---: | ---: |
| Reference | A — ít lỗi | 81 | 900 | **9%** |
| Reference | B — nhiều lỗi | 40 | 100 | **40%** |
| Current | A — ít lỗi | 8 | 100 | **8%** |
| Current | B — nhiều lỗi | 342 | 900 | **38%** |

Theo từng nhóm: A cải thiện **9% → 8%**; B cải thiện **40% → 38%**.

Nhưng tỷ lệ tổng:

\[
r_\text{ref}=\frac{81+40}{900+100}
=\frac{121}{1000}=12{,}1\%,
\]

\[
r_\text{current}=\frac{8+342}{100+900}
=\frac{350}{1000}=35{,}0\%.
\]

**Tỷ lệ tổng xấu đi** từ 12,1% lên 35% dù cả hai nhóm đều cải thiện. Lý do: current có **90% record thuộc nhóm B có nền lỗi cao**, trong khi reference chỉ có 10% thuộc B.

### 7.2. Chuẩn hóa về cơ cấu nhóm cố định

Đặt trọng số theo **tập reference**:

\[
w_A^\text{ref}=0{,}9,\qquad w_B^\text{ref}=0{,}1.
\]

Tỷ lệ current **giả định giữ nguyên cơ cấu nhóm reference**:

\[
r_\text{current, standardized}
=0{,}9\times0{,}08+0{,}1\times0{,}38
=0{,}11=11\%.
\]

Theo cơ cấu cố định, tỷ lệ đã cải thiện từ **12,1% xuống 11%**. Còn tỷ lệ thực tế current **35%** vẫn là số đúng cho tập current, chỉ khác mục đích đo.

**Không chọn một số rồi bỏ số còn lại.** Dashboard nên báo:

1. **Raw aggregate rate**: phản ánh trải nghiệm/quy mô lỗi thật của current.
2. **Within-group rates**: phản ánh thay đổi chất lượng bên trong từng nhóm.
3. **Standardized rate**: gợi ý phần thay đổi đến từ **within-group**, giữ cơ cấu reference.
4. **Group mix distribution**: cho thấy lượng record chuyển từ A sang B.

### 7.3. Cảnh báo khi chuẩn hóa cơ cấu

- Phải dùng **cùng định nghĩa phân khúc** giữa hai kỳ. Nếu B đổi định nghĩa, standardized rate có thể sai.
- Nếu một phân khúc có trọng số reference dương nhưng current **không có record**, không tự cho tỷ lệ 0; cần `LOW_SUPPORT/NOT_COMPARABLE` hoặc model có điều kiện.
- Trọng số cố định cần version và nguồn được duyệt; đừng âm thầm thay hàng tuần.
- Mix shift có thể là thay đổi thật, vẫn gây tác động vận hành dù within-group cải thiện.
- Với hàng trăm phân khúc, cần nhóm/hierarchy đủ ổn định, tránh rủi ro selection bias và sparse strata.

## 8. Cỡ mẫu, độ bất định và nhiều nhóm

### 8.1. Một tỷ lệ lệch lớn có thể chỉ vì ít mẫu

| Nhóm | Reference | Current | Quan sát |
| --- | --- | --- | --- |
| X — rất nhỏ | 1/2 invalid = 50% | 0/2 = 0% | Đổi 50 điểm phần trăm, chỉ có 2 record mỗi kỳ. |
| Y — lớn | 500/10.000 = 5% | 700/10.000 = 7% | Đổi 2 điểm phần trăm nhưng có nhiều bằng chứng hơn. |

Không so trực tiếp hai chênh lệch như chúng có cùng độ tin cậy. Nên dùng khoảng tin cậy phù hợp cho rate (ví dụ Wilson interval), mô hình binomial/beta-binomial hoặc phương pháp resampling phù hợp, kèm **ngưỡng hỗ trợ**.

Trong nhóm nhỏ, **không làm trơn để che giá trị thô**: hiển thị song song count, rate thô, support, ước lượng sau pooling và độ bất định; đưa `LOW_SUPPORT` thay vì bắt buộc PASS/FAIL.

### 8.2. Hai loại “không đủ dữ liệu”

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `NO_OBSERVATIONS` | Một hoặc cả hai kỳ có 0 record thật. | Không tính PSI/TV so được; kiểm tra lịch hoạt động. |
| `MISSING_PERIOD` | Không có manifest/kỳ dữ liệu chưa nạp. | Không coi 0 record; xử lý completeness/timeliness. |
| `PENDING` | Chưa đến hạn/đang chốt kỳ. | Đợi điều kiện sẵn sàng theo SLA, không tạo kết luận. |
| `LOW_SUPPORT` | Có dữ liệu nhưng ít mẫu theo policy. | Báo effect size và uncertainty, không auto-action. |
| `CHECK_ERROR` | Snapshot/query/registry lỗi. | Cách ly quyết định và điều tra hệ thống đo. |
| `NOT_COMPARABLE` | Khác semantics, currency, mapping version hoặc scope. | Chuẩn hóa/định nghĩa lại, không báo drift score. |
| `DRIFT_CANDIDATE` | Đủ dữ liệu, effect size vượt ngưỡng đã hiệu chuẩn. | Kiểm tra nguyên nhân và tác động. |
| `IN_RANGE` | Không vượt ngưỡng đã định nghĩa. | Tiếp tục giám sát; không chứng minh dữ liệu đúng. |

**Một không gian không có dữ liệu không phải một phân bố bằng toàn số 0**; mọi phân bố xác suất phải có tổng 1.

### 8.3. Hàng nghìn phép thử gây nhiều báo động giả

Khi so `100 nguồn × 30 ngày × 20 business groups × 50 field`, số bài kiểm tra có thể rất lớn. Một thay đổi nhỏ vẫn có thể bị phát hiện ở nhóm mẫu rất lớn, còn ở nhóm mẫu nhỏ drift lớn chỉ là dao động.

Chiến lược:

- Có **minimum support** và phân tầng severity theo tác động.
- Dùng **effect size** (TV/JS/PSI, chênh lệch bucket) kèm kiểm định/interval, không dùng p-value đơn độc.
- Hiệu chuẩn false-alert budget, xét **multiple testing** (ví dụ FDR) khi thích hợp.
- So theo nhóm nguồn, field và lịch hoạt động; nếu mỗi ngày đủ hàng nghìn record, sự thay đổi 0,1 điểm phần trăm có thể có ý nghĩa thống kê nhưng vô hại với nghiệp vụ.
- Không để “100% PASS” được tạo bằng cách loại mọi nhóm khó khỏi mẫu số; báo **coverage và LOW_SUPPORT** riêng.

## 9. Mô hình dữ liệu dùng trong các ví dụ PostgreSQL

Ví dụ bài học dùng một snapshot gồm **đơn hàng logic**, đã khử retry và chọn phiên bản theo quy tắc as-of. Các câu SQL là **minh họa**, không tự chạy vào production.

~~~sql
CREATE TABLE dq_order_observations (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_order_id TEXT NOT NULL,
    cohort_day DATE NOT NULL,
    business_segment TEXT NOT NULL,
    status_code TEXT,
    status_value_state TEXT NOT NULL CHECK (
        status_value_state IN ('VALID', 'MISSING', 'INVALID')
    ),
    amount_vnd NUMERIC(18, 2),
    amount_value_state TEXT NOT NULL CHECK (
        amount_value_state IN ('VALID', 'MISSING', 'INVALID')
    ),
    source_recorded_at TIMESTAMPTZ,
    PRIMARY KEY (
        snapshot_id, tenant_id, source_system, source_order_id
    )
);

CREATE TABLE dq_comparison_manifest (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_segment TEXT NOT NULL,
    window_code TEXT NOT NULL CHECK (
        window_code IN ('BASE', 'CURRENT')
    ),
    from_day DATE NOT NULL,
    to_day DATE NOT NULL,
    period_state TEXT NOT NULL CHECK (
        period_state IN (
            'COMPLETE', 'PENDING',
            'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    expected_active BOOLEAN NOT NULL,
    expected_orders BIGINT,
    PRIMARY KEY (
        snapshot_id, tenant_id, source_system,
        business_segment, window_code
    ),
    CONSTRAINT chk_window_bounds CHECK (from_day < to_day)
);
~~~

**Các giả định giới hạn của schema:**

1. `source_order_id` là ID **order logic trong namespace source/tenant**, không phải physical retry. Một order chỉ xuất hiện **một lần trong snapshot**, theo trạng thái ở mốc as-of đã chốt. Để so cùng đơn xuyên nguồn cần thêm **canonical order mapping** đáng tin; không giả định hai source ID bằng nhau.
2. `cohort_day` là ngày nghiệp vụ của **sự kiện đưa order vào cohort** (ví dụ ngày tạo đơn), không tự là ngày chuyển sang `PAID`. Phải giữ cùng định nghĩa khi so.
3. `status_code` đã được đưa về **canonical taxonomy** theo `mapping_version` trong metadata job; `VALID` chỉ khi giá trị thuộc tập được chấp thuận.
4. `amount_vnd` đã được chuẩn hóa **đơn vị, currency, precision**; `amount_value_state` phải tách thiếu, không hợp lệ, chính xác được xác minh khi cần.
5. `snapshot_id` cố định và có evidence của `as_of`. Nếu có cập nhật muộn, dùng snapshot/version mới, không ghi đè không truy vết.
6. `dq_comparison_manifest` đến từ **registry nguồn/nhóm được kỳ vọng**, có trạng thái hoàn tất theo SLA; không được tạo registry chỉ từ các dòng quan sát đã xuất hiện.
7. Mỗi `business_segment` trong ví dụ là một nhóm **loại trừ nhau** theo taxonomy đã version hóa. Nếu nhóm nhiều-nhãn, phải xác định trọng số/loại so khác.
8. Production cần bổ sung metadata `metric_version`, `mapping_version`, `calendar_version`, `rule_version`, `source_watermark`, `ingest_manifest` và quyền truy cập, dù DDL đào tạo giữ gọn.

**Các cửa sổ của ví dụ:**

~~~text
BASE     = [2026-11-01, 2026-11-15)
CURRENT  = [2026-11-15, 2026-11-29)
snapshot = DQ-SNAP-20261201
~~~

Không có quy tắc chung rằng hai khoảng dài bằng nhau luôn có cùng mùa vụ. Với dữ liệu tuần, nên kiểm tra **cùng số thứ Hai/Chủ nhật, ngày lễ và sự kiện kinh doanh** trước khi so.

## 10. SQL: kiểm tra expected windows và số bản ghi thực

### 10.1. Registry giúp nhận ra cả nguồn mất hoàn toàn

Giả sử registry xác nhận hai nhóm đáng lẽ được đánh giá ở cả hai kỳ. Truy vấn `LEFT JOIN` từ tập kỳ kỳ vọng, **không** bắt đầu từ `dq_order_observations`:

~~~sql
WITH expected AS (
    SELECT *
    FROM (VALUES
        ('A', 'APP', 'RETAIL', 'BASE'),
        ('A', 'APP', 'RETAIL', 'CURRENT'),
        ('A', 'POS', 'WHOLESALE', 'BASE'),
        ('A', 'POS', 'WHOLESALE', 'CURRENT')
    ) AS e(
        tenant_id, source_system,
        business_segment, window_code
    )
)
SELECT
    e.tenant_id,
    e.source_system,
    e.business_segment,
    e.window_code,
    m.from_day,
    m.to_day,
    m.period_state,
    CASE
        WHEN m.window_code IS NULL THEN 'MISSING_MANIFEST'
        WHEN m.period_state = 'CHECK_ERROR' THEN 'CHECK_ERROR'
        WHEN m.period_state = 'PENDING' THEN 'PENDING'
        WHEN m.period_state = 'NOT_EXPECTED'
          OR m.expected_active = FALSE THEN 'NOT_EXPECTED'
        WHEN m.period_state = 'COMPLETE' THEN 'COMPLETE'
        ELSE 'CHECK_ERROR'
    END AS observation_state,
    CASE
        WHEN m.window_code IS NOT NULL
        THEN COUNT(o.source_order_id)
        ELSE NULL
    END AS observed_order_count,
    MAX(m.expected_orders) AS expected_orders
FROM expected AS e
LEFT JOIN dq_comparison_manifest AS m
  ON m.snapshot_id = 'DQ-SNAP-20261201'
 AND m.tenant_id = e.tenant_id
 AND m.source_system = e.source_system
 AND m.business_segment = e.business_segment
 AND m.window_code = e.window_code
LEFT JOIN dq_order_observations AS o
  ON o.snapshot_id = m.snapshot_id
 AND o.tenant_id = m.tenant_id
 AND o.source_system = m.source_system
 AND o.business_segment = m.business_segment
 AND o.cohort_day >= m.from_day
 AND o.cohort_day < m.to_day
GROUP BY
    e.tenant_id, e.source_system,
    e.business_segment, e.window_code,
    m.window_code, m.from_day, m.to_day,
    m.period_state, m.expected_active
ORDER BY e.source_system, e.business_segment, e.window_code;
~~~

**Ý nghĩa của 0 và NULL:**

- `MISSING_MANIFEST` ⇒ `observed_order_count=NULL`; không được diễn giải là 0 order thật.
- `PENDING` có thể có count tạm thời nhưng **không được dùng làm phân bố cuối kỳ**.
- `NOT_EXPECTED` không phải lỗi thiếu dữ liệu; loại khỏi phép so nếu business calendar cho phép.
- `COMPLETE` và `observed_order_count=0` là **0 đã được xác nhận** theo manifest, nhưng vẫn không hình thành được **phân bố tỷ trọng** vì mẫu số 0.
- Nếu kỳ `COMPLETE` mà `expected_orders` khác số quan sát quá giới hạn hợp đồng, cần **completeness incident** trước khi so distribution.

Trong production, có thể phải so **source manifest count, ingestion count và distinct order ID** riêng; chỉ một cột count không chứng minh đã loại đúng duplicate.

### 10.2. Kiểm tra overlap/gap cửa sổ

~~~sql
SELECT
    tenant_id, source_system, business_segment,
    MAX(from_day) FILTER (WHERE window_code = 'BASE')
        AS base_start,
    MAX(to_day) FILTER (WHERE window_code = 'BASE')
        AS base_end,
    MAX(from_day) FILTER (WHERE window_code = 'CURRENT')
        AS current_start,
    MAX(to_day) FILTER (WHERE window_code = 'CURRENT')
        AS current_end
FROM dq_comparison_manifest
WHERE snapshot_id = 'DQ-SNAP-20261201'
GROUP BY tenant_id, source_system, business_segment
HAVING COUNT(*) FILTER (
    WHERE window_code IN ('BASE', 'CURRENT')
) <> 2
   OR MAX(to_day) FILTER (WHERE window_code = 'BASE')
      IS DISTINCT FROM
      MAX(from_day) FILTER (WHERE window_code = 'CURRENT');
~~~

Truy vấn cảnh báo khi cặp cửa sổ không có đúng hai kỳ hoặc không liền nhau **theo chính sách cửa sổ liền nhau trong ví dụ**. Hệ thống dùng **baseline lịch sử không liền** (ví dụ cùng tuần năm trước) phải có rule riêng; không coi một khoảng cách được chủ ý là lỗi.

## 11. SQL: phân bố categorical và total variation

Ta so `status_code` giữa hai kỳ trên cùng `tenant × source × segment`, và giữ bucket **`__MISSING__`, `__INVALID__`**. Mã không coi một giá trị status ngoài taxonomy là `OTHER_VALID` trừ khi bản thân nó đã được mapping hợp lệ thành `OTHER_VALID`.

### 11.1. Truy vấn phân bố theo bucket

~~~sql
WITH bucket_catalog(bucket_name) AS (
    VALUES
        ('PAID'),
        ('PENDING'),
        ('CANCELLED'),
        ('OTHER_VALID'),
        ('__MISSING__'),
        ('__INVALID__')
),
ready_scopes AS (
    SELECT
        tenant_id, source_system, business_segment
    FROM dq_comparison_manifest
    WHERE snapshot_id = 'DQ-SNAP-20261201'
      AND window_code IN ('BASE', 'CURRENT')
      AND period_state = 'COMPLETE'
      AND expected_active = TRUE
    GROUP BY tenant_id, source_system, business_segment
    HAVING COUNT(DISTINCT window_code) = 2
),
observed AS (
    SELECT
        m.tenant_id, m.source_system,
        m.business_segment, m.window_code,
        CASE
            WHEN o.status_value_state = 'MISSING'
                THEN '__MISSING__'
            WHEN o.status_value_state = 'VALID'
             AND o.status_code IN (
                 'PAID', 'PENDING', 'CANCELLED', 'OTHER_VALID'
             )
                THEN o.status_code
            ELSE '__INVALID__'
        END AS bucket_name
    FROM dq_comparison_manifest AS m
    JOIN ready_scopes AS r
      ON r.tenant_id = m.tenant_id
     AND r.source_system = m.source_system
     AND r.business_segment = m.business_segment
    JOIN dq_order_observations AS o
      ON o.snapshot_id = m.snapshot_id
     AND o.tenant_id = m.tenant_id
     AND o.source_system = m.source_system
     AND o.business_segment = m.business_segment
     AND o.cohort_day >= m.from_day
     AND o.cohort_day < m.to_day
    WHERE m.snapshot_id = 'DQ-SNAP-20261201'
      AND m.window_code IN ('BASE', 'CURRENT')
),
bucket_counts AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, bucket_name,
        COUNT(*) AS bucket_n
    FROM observed
    GROUP BY
        tenant_id, source_system, business_segment,
        window_code, bucket_name
),
totals AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, SUM(bucket_n) AS total_n
    FROM bucket_counts
    GROUP BY tenant_id, source_system,
             business_segment, window_code
),
aligned AS (
    SELECT
        r.tenant_id, r.source_system, r.business_segment,
        b.bucket_name,
        COALESCE(cb.bucket_n, 0) AS base_n,
        COALESCE(cc.bucket_n, 0) AS current_n,
        COALESCE(tb.total_n, 0) AS base_total,
        COALESCE(tc.total_n, 0) AS current_total
    FROM ready_scopes AS r
    CROSS JOIN bucket_catalog AS b
    LEFT JOIN bucket_counts AS cb
      ON cb.tenant_id = r.tenant_id
     AND cb.source_system = r.source_system
     AND cb.business_segment = r.business_segment
     AND cb.window_code = 'BASE'
     AND cb.bucket_name = b.bucket_name
    LEFT JOIN bucket_counts AS cc
      ON cc.tenant_id = r.tenant_id
     AND cc.source_system = r.source_system
     AND cc.business_segment = r.business_segment
     AND cc.window_code = 'CURRENT'
     AND cc.bucket_name = b.bucket_name
    LEFT JOIN totals AS tb
      ON tb.tenant_id = r.tenant_id
     AND tb.source_system = r.source_system
     AND tb.business_segment = r.business_segment
     AND tb.window_code = 'BASE'
    LEFT JOIN totals AS tc
      ON tc.tenant_id = r.tenant_id
     AND tc.source_system = r.source_system
     AND tc.business_segment = r.business_segment
     AND tc.window_code = 'CURRENT'
),
proportions AS (
    SELECT *,
        base_n::numeric / NULLIF(base_total, 0) AS p,
        current_n::numeric / NULLIF(current_total, 0) AS q
    FROM aligned
)
SELECT
    tenant_id, source_system, business_segment,
    bucket_name, base_n, base_total,
    current_n, current_total,
    ROUND(100 * p, 2) AS base_pct,
    ROUND(100 * q, 2) AS current_pct,
    ROUND(100 * (q - p), 2) AS change_pp,
    CASE
        WHEN base_total = 0 OR current_total = 0
            THEN 'NO_OBSERVATIONS'
        WHEN LEAST(base_total, current_total) < 100
            THEN 'LOW_SUPPORT'
        ELSE 'COMPARABLE'
    END AS comparison_state,
    CASE
        WHEN base_total >= 100 AND current_total >= 100
        THEN ROUND((
            SUM(ABS(p - q)) OVER (
                PARTITION BY
                    tenant_id, source_system, business_segment
            ) / 2
        )::numeric, 4)
        ELSE NULL
    END AS total_variation
FROM proportions
ORDER BY tenant_id, source_system,
         business_segment, bucket_name;
~~~

**Tại sao truy vấn này không tạo phân bố giả?**

1. `ready_scopes` chỉ lấy những nhóm có **cả BASE và CURRENT đã COMPLETE** trong manifest. Nhóm chưa đủ được báo bằng truy vấn **phần 10**, không lén cho điểm 0.
2. `bucket_catalog` cố định category universe. Với kỳ COMPLETE có số quan sát dương, một bucket không xuất hiện có count **0 hợp lệ**.
3. Nếu toàn kỳ không có record, `base_total` hoặc `current_total` là 0; tỷ lệ và TV trả **NULL**, trạng thái `NO_OBSERVATIONS`.
4. `100 record/kỳ` là **ngưỡng minh họa** để phân tầng `LOW_SUPPORT`, không phải chuẩn thống kê cho mọi field. Vẫn hiển thị count/tỷ trọng để điều tra, nhưng không dùng TV cho auto-action trong ví dụ.
5. `SUM(ABS(p-q))/2` đo TV trên **cùng bucket_catalog**. Không so một danh mục hiện tại chỉ có 4 loại với reference có 6 loại rồi âm thầm bỏ hai loại biến mất.
6. `INVALID` có thể bao gồm status code chưa được mapping, status_value_state lỗi hoặc giá trị ngoài taxonomy. Đây là tín hiệu **validity/mapping drift**, cần được báo riêng.

**Giới hạn:** truy vấn giả định registry đã xác nhận scope, taxonomy version và nhóm có bản chất so được. Nếu cần hiển thị status `NOT_COMPARABLE` cho các nhóm mapping khác phiên bản, tạo thêm bảng kiểm tra contract trước `ready_scopes`; đừng áp kết quả này vào chúng.

### 11.2. So conditional distribution trên VALID

Trong `observed` đã có `bucket_name`. Nếu câu hỏi là **“trong các trạng thái hợp lệ, tỷ lệ PAID đổi ra sao?”**, mẫu số cần loại `__MISSING__`/`__INVALID__` bằng một nhánh tổng hợp riêng:

~~~sql
-- Minh họa ý tưởng; chạy sau khi tạo CTE observed ở 11.1
SELECT
    tenant_id, source_system, business_segment,
    window_code, bucket_name,
    COUNT(*) AS valid_bucket_n,
    ROUND(
        100.0 * COUNT(*) / NULLIF(
            SUM(COUNT(*)) OVER (
                PARTITION BY tenant_id, source_system,
                             business_segment, window_code
            ), 0
        ), 2
    ) AS pct_among_valid
FROM observed
WHERE bucket_name NOT IN ('__MISSING__', '__INVALID__')
GROUP BY
    tenant_id, source_system, business_segment,
    window_code, bucket_name;
~~~

SQL này **phụ thuộc CTE `observed` của 11.1**, không chạy riêng nếu chưa giữ CTE đó. Trong dashboard cần đặt cạnh **missing_rate/invalid_rate của toàn bộ record**. Nếu một kỳ chỉ còn 10% record VALID, phân bố trên VALID có thể thay đổi do selection bias.

## 12. SQL: phân vị numeric và tỷ lệ thiếu

Truy vấn so numeric metric `amount_vnd` theo nhóm và kỳ. Khi amount invalid hoặc missing, giá trị không được đưa vào phân vị, nhưng phải đếm trong tổng để nhìn ra sai lệch coverage.

~~~sql
WITH eligible_windows AS (
    SELECT
        snapshot_id, tenant_id, source_system,
        business_segment, window_code, from_day, to_day
    FROM dq_comparison_manifest
    WHERE snapshot_id = 'DQ-SNAP-20261201'
      AND period_state = 'COMPLETE'
      AND expected_active = TRUE
      AND window_code IN ('BASE', 'CURRENT')
),
observed AS (
    SELECT
        m.tenant_id, m.source_system, m.business_segment,
        m.window_code,
        CASE
            WHEN o.amount_value_state = 'VALID'
             AND o.amount_vnd IS NOT NULL
             AND o.amount_vnd >= 0
                THEN o.amount_vnd::double precision
            ELSE NULL
        END AS valid_amount,
        o.amount_value_state,
        o.amount_vnd
    FROM eligible_windows AS m
    JOIN dq_order_observations AS o
      ON o.snapshot_id = m.snapshot_id
     AND o.tenant_id = m.tenant_id
     AND o.source_system = m.source_system
     AND o.business_segment = m.business_segment
     AND o.cohort_day >= m.from_day
     AND o.cohort_day < m.to_day
)
SELECT
    tenant_id, source_system, business_segment,
    window_code,
    COUNT(*) AS all_orders,
    COUNT(valid_amount) AS valid_amount_orders,
    COUNT(*) FILTER (
        WHERE amount_value_state = 'MISSING'
    ) AS amount_missing,
    COUNT(*) FILTER (
        WHERE amount_value_state = 'INVALID'
           OR (amount_value_state = 'VALID'
               AND (amount_vnd IS NULL OR amount_vnd < 0))
    ) AS amount_invalid,
    ROUND(AVG(valid_amount)::numeric, 2) AS mean_vnd,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY valid_amount
    ) AS p50_vnd,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY valid_amount
    ) AS p90_vnd,
    PERCENTILE_CONT(0.99) WITHIN GROUP (
        ORDER BY valid_amount
    ) AS p99_vnd,
    MAX(valid_amount) AS max_vnd
FROM observed
GROUP BY
    tenant_id, source_system, business_segment, window_code
ORDER BY source_system, business_segment, window_code;
~~~

**Không suy “không có dòng kết quả = 0 VND”.** Nếu một kỳ không có record, nhóm có thể không xuất hiện trong kết quả trên; phải nối với **manifest của phần 10** khi đánh giá tự động. Khi cỡ mẫu thấp, p99 có thể gần max và rất bất ổn; báo support và dùng interval/bootstrapping có kiểm định phù hợp.

PostgreSQL `PERCENTILE_CONT` trên biểu diễn `double precision` dùng trong ví dụ phục vụ phân tích. Với báo cáo tiền tệ cần tính toán accounting exact, lưu/đối soát bằng `NUMERIC` và kiểm tra quy tắc làm tròn; **quantile không thay thế đối soát số tiền nguồn**.

## 13. SQL: fixed-bin PSI có bảo vệ zero/support

Truy vấn sau phân phối `amount_vnd` theo **4 khoảng cố định + MISSING + INVALID**, cộng pseudo-count \(\alpha=0{,}5\) vào **mỗi** bucket trong **cả hai kỳ** trước khi tính PSI. Điểm chỉ được xuất khi có đủ hai kỳ `COMPLETE` với ít nhất **100 record/kỳ** theo policy minh họa.

~~~sql
WITH bucket_catalog(bucket_name) AS (
    VALUES
        ('B1_0_100K'),
        ('B2_100K_500K'),
        ('B3_500K_2M'),
        ('B4_2M_PLUS'),
        ('__MISSING__'),
        ('__INVALID__')
),
paired_groups AS (
    SELECT tenant_id, source_system, business_segment
    FROM dq_comparison_manifest
    WHERE snapshot_id = 'DQ-SNAP-20261201'
      AND window_code IN ('BASE', 'CURRENT')
      AND period_state = 'COMPLETE'
      AND expected_active = TRUE
    GROUP BY tenant_id, source_system, business_segment
    HAVING COUNT(DISTINCT window_code) = 2
),
observed AS (
    SELECT
        m.tenant_id, m.source_system,
        m.business_segment, m.window_code,
        CASE
            WHEN o.amount_value_state = 'MISSING'
                THEN '__MISSING__'
            WHEN o.amount_value_state <> 'VALID'
              OR o.amount_vnd IS NULL
              OR o.amount_vnd < 0
                THEN '__INVALID__'
            WHEN o.amount_vnd < 100000
                THEN 'B1_0_100K'
            WHEN o.amount_vnd < 500000
                THEN 'B2_100K_500K'
            WHEN o.amount_vnd < 2000000
                THEN 'B3_500K_2M'
            ELSE 'B4_2M_PLUS'
        END AS bucket_name
    FROM dq_comparison_manifest AS m
    JOIN paired_groups AS g
      ON g.tenant_id = m.tenant_id
     AND g.source_system = m.source_system
     AND g.business_segment = m.business_segment
    JOIN dq_order_observations AS o
      ON o.snapshot_id = m.snapshot_id
     AND o.tenant_id = m.tenant_id
     AND o.source_system = m.source_system
     AND o.business_segment = m.business_segment
     AND o.cohort_day >= m.from_day
     AND o.cohort_day < m.to_day
    WHERE m.snapshot_id = 'DQ-SNAP-20261201'
      AND m.window_code IN ('BASE', 'CURRENT')
),
counts AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, bucket_name, COUNT(*) AS bucket_n
    FROM observed
    GROUP BY
        tenant_id, source_system, business_segment,
        window_code, bucket_name
),
totals AS (
    SELECT
        tenant_id, source_system, business_segment,
        window_code, SUM(bucket_n) AS total_n
    FROM counts
    GROUP BY tenant_id, source_system,
             business_segment, window_code
),
aligned AS (
    SELECT
        g.tenant_id, g.source_system, g.business_segment,
        b.bucket_name,
        COALESCE(cb.bucket_n, 0)::numeric AS nb,
        COALESCE(cc.bucket_n, 0)::numeric AS nc,
        COALESCE(tb.total_n, 0)::numeric AS base_total,
        COALESCE(tc.total_n, 0)::numeric AS current_total
    FROM paired_groups AS g
    CROSS JOIN bucket_catalog AS b
    LEFT JOIN counts AS cb
      ON cb.tenant_id = g.tenant_id
     AND cb.source_system = g.source_system
     AND cb.business_segment = g.business_segment
     AND cb.window_code = 'BASE'
     AND cb.bucket_name = b.bucket_name
    LEFT JOIN counts AS cc
      ON cc.tenant_id = g.tenant_id
     AND cc.source_system = g.source_system
     AND cc.business_segment = g.business_segment
     AND cc.window_code = 'CURRENT'
     AND cc.bucket_name = b.bucket_name
    LEFT JOIN totals AS tb
      ON tb.tenant_id = g.tenant_id
     AND tb.source_system = g.source_system
     AND tb.business_segment = g.business_segment
     AND tb.window_code = 'BASE'
    LEFT JOIN totals AS tc
      ON tc.tenant_id = g.tenant_id
     AND tc.source_system = g.source_system
     AND tc.business_segment = g.business_segment
     AND tc.window_code = 'CURRENT'
),
smooth AS (
    SELECT
        *,
        (nb + 0.5) / (base_total + 0.5 * 6) AS p,
        (nc + 0.5) / (current_total + 0.5 * 6) AS q
    FROM aligned
)
SELECT
    tenant_id, source_system, business_segment,
    MAX(base_total) AS reference_n,
    MAX(current_total) AS current_n,
    CASE
        WHEN MAX(base_total) = 0 OR MAX(current_total) = 0
            THEN 'NO_OBSERVATIONS'
        WHEN LEAST(MAX(base_total), MAX(current_total)) < 100
            THEN 'LOW_SUPPORT'
        ELSE 'COMPARABLE'
    END AS comparison_state,
    CASE
        WHEN LEAST(MAX(base_total), MAX(current_total)) >= 100
        THEN ROUND(
            SUM((p - q) * LN(p / q)),
            5
        )
        ELSE NULL
    END AS psi_smoothed
FROM smooth
GROUP BY tenant_id, source_system, business_segment
ORDER BY tenant_id, source_system, business_segment;
~~~

**Các điểm phải hiểu:**

1. `0,5 × 6` là tổng pseudo-count do **6 buckets cố định**. Khi thêm hoặc xóa bucket hợp lệ, phải cập nhật cả catalogue và chính sách smoothing/version; trong production có thể tính \(K\) từ catalogue thay vì hard-code.
2. Pseudocount bảo đảm \(p_b,q_b>0\) để `LN(p/q)` xác định, **nhưng không tạo evidence thật**. Nhóm không có bất kỳ record vẫn là `NO_OBSERVATIONS`.
3. `LOW_SUPPORT` không tự kết luận drift. Nếu một nguồn rất nhỏ là hệ thống định danh nhạy cảm, **rule tuyệt đối** vẫn có thể báo lỗi từ một bản ghi; không dùng LOW_SUPPORT để che vi phạm nghiêm trọng.
4. `psi_smoothed` được tính từ **phân bố có missing/invalid**. Nếu muốn kiểm tra **valid-only drift**, làm một phiên bản riêng với mẫu số và báo missing-rate đồng thời.
5. Một bucket có tỷ trọng tăng mạnh không chứng minh lỗi. Bắt buộc kiểm tra **currency conversion, cohort, đơn vị và ngày business**, và đối chiếu nguồn khi có khả năng.
6. Không so PSI qua các lần deploy đã đổi **bin edges**, `alpha` hoặc source mapping mà không nêu version; các điểm có thể không so ngang nhau.

## 14. SQL: tách thay đổi bên trong nhóm và thay đổi cơ cấu nhóm

### 14.1. Tính tay và SQL cho Simpson's paradox

Với bảng ở phần 7, PostgreSQL có thể báo **raw rates, weights và standardized current rate** bằng một tập dữ liệu nhỏ, độc lập:

~~~sql
WITH counts(period_name, segment, invalid_n, inspected_n) AS (
    VALUES
        ('BASE',    'A',  81::numeric, 900::numeric),
        ('BASE',    'B',  40::numeric, 100::numeric),
        ('CURRENT', 'A',   8::numeric, 100::numeric),
        ('CURRENT', 'B', 342::numeric, 900::numeric)
),
rates AS (
    SELECT
        period_name, segment,
        invalid_n, inspected_n,
        invalid_n / NULLIF(inspected_n, 0) AS invalid_rate
    FROM counts
),
reference_weights AS (
    SELECT
        segment,
        inspected_n / NULLIF(
            SUM(inspected_n) OVER (), 0
        ) AS reference_weight
    FROM rates
    WHERE period_name = 'BASE'
),
standardized AS (
    SELECT
        SUM(w.reference_weight * c.invalid_rate)
            AS current_rate_at_reference_mix
    FROM reference_weights AS w
    JOIN rates AS c
      ON c.segment = w.segment
     AND c.period_name = 'CURRENT'
),
overall AS (
    SELECT
        period_name,
        SUM(invalid_n) / NULLIF(SUM(inspected_n), 0)
            AS observed_invalid_rate
    FROM counts
    GROUP BY period_name
)
SELECT
    o.period_name,
    ROUND(100 * o.observed_invalid_rate, 2)
        AS observed_invalid_rate_pct,
    CASE
        WHEN o.period_name = 'CURRENT'
        THEN ROUND(
            100 * s.current_rate_at_reference_mix, 2
        )
        ELSE NULL
    END AS standardized_current_pct
FROM overall AS o
CROSS JOIN standardized AS s
ORDER BY o.period_name;
~~~

Kỳ BASE: **12,10%**. Kỳ CURRENT: **35,00%** thực tế, nhưng **11,00%** khi dùng reference mix. Sự đối lập là dấu hiệu cần kiểm tra **mix shift**.

**Giới hạn trong sản xuất:** tập nhóm phải được kiểm tra **có mặt/đủ exposure ở cả hai kỳ**. `JOIN` ở CTE `standardized` có thể âm thầm mất một segment nếu current không có, làm tổng weight nhỏ hơn 1; hệ thống thật phải **báo NOT_COMPARABLE** hoặc có phương pháp ước lượng được duyệt, không dùng kết quả này khi mất nhóm.

### 14.2. Phân bố nhóm phải được báo song song

Từ dữ liệu phần 7:

| Segment | Reference share | Current share | Chênh lệch |
| --- | ---: | ---: | ---: |
| A | 90% | 10% | −80 điểm % |
| B | 10% | 90% | +80 điểm % |

TV của phân bố **segment** = 0,8, tức dịch chuyển cơ cấu rất lớn. Có thể là nguồn mới đưa vào nhiều order bán sỉ hoặc mapping phân khúc đổi. Nếu `business_segment` bị đổi thuật toán, hiện tượng có thể là **schema/mapping drift** chứ không phải mix shift thật.

**Phân rã theo nhóm chỉ hợp lệ khi group definitions ổn định.** Nếu A/B được tái định nghĩa giữa hai kỳ, phải tái mapping theo hợp đồng trước khi suy “chất lượng từng nhóm đã cải thiện”.

## 15. Java 17+: tính TV và JS có trạng thái kiểm soát

Đoạn mã dưới đây nhận hai bản đồ `category → count` **trên cùng universe nghiệp vụ**, đã được chuẩn hóa trước đó. Mã:

- Tạo **hợp các category** của hai phía, nên category mới xuất hiện vẫn được giữ.
- Phân biệt **NO_OBSERVATIONS**, **LOW_SUPPORT** với một phép so đủ dữ liệu.
- Tính **TV** và **JS bằng log tự nhiên (nats)**, không chia log cho 0.
- Không coi effect size là xác suất có lỗi; kết luận `DRIFT_CANDIDATE` cần rule và kiểm tra nguồn sau đó.

~~~java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

enum DistributionState {
    NO_OBSERVATIONS,
    LOW_SUPPORT,
    DRIFT_CANDIDATE,
    IN_RANGE
}

record DistributionComparison(
        DistributionState state,
        long baseCount,
        long currentCount,
        int categories,
        Double totalVariation,
        Double jsDivergenceNats,
        String reasonCode) {}

final class CategoricalDrift {
    // Chính sách demo, không phải ngưỡng chung của DATA_QUALITY.
    private static final long MIN_N = 100;
    private static final double TV_ALERT = 0.15;

    static DistributionComparison compare(
            Map<String, Long> base,
            Map<String, Long> current) {
        if (base == null || current == null) {
            throw new IllegalArgumentException(
                    "Both distributions must be provided");
        }

        Set<String> categories = new HashSet<>();
        categories.addAll(base.keySet());
        categories.addAll(current.keySet());
        // Upstream phải thêm __MISSING__ và __INVALID__ với count
        // thực tế theo taxonomy được version hóa.
        if (categories.isEmpty()) {
            return new DistributionComparison(
                    DistributionState.NO_OBSERVATIONS,
                    0, 0, 0, null, null, "EMPTY_CATEGORY_UNIVERSE");
        }
        for (String category : categories) {
            if (category == null || category.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing category label");
            }
        }

        long nb = total(base);
        long nc = total(current);
        if (nb == 0 || nc == 0) {
            return new DistributionComparison(
                    DistributionState.NO_OBSERVATIONS,
                    nb, nc, categories.size(),
                    null, null, "ZERO_TOTAL");
        }

        double absoluteDifferences = 0.0;
        double js = 0.0;
        for (String bucket : categories) {
            double p = base.getOrDefault(bucket, 0L)
                    / (double) nb;
            double q = current.getOrDefault(bucket, 0L)
                    / (double) nc;
            double midpoint = (p + q) / 2.0;

            absoluteDifferences += Math.abs(p - q);
            // Quy ước 0 * log(0 / m) = 0.
            if (p > 0.0) {
                js += 0.5 * p * Math.log(p / midpoint);
            }
            if (q > 0.0) {
                js += 0.5 * q * Math.log(q / midpoint);
            }
        }
        double tv = absoluteDifferences / 2.0;
        // Sai số dấu phẩy động rất nhỏ có thể tạo JS âm ~ 1e-17.
        js = Math.max(0.0, js);

        if (Math.min(nb, nc) < MIN_N) {
            return new DistributionComparison(
                    DistributionState.LOW_SUPPORT,
                    nb, nc, categories.size(),
                    tv, js, "UNDER_MIN_N_FOR_AUTO_ALERT");
        }
        boolean flag = tv >= TV_ALERT;
        return new DistributionComparison(
                flag
                    ? DistributionState.DRIFT_CANDIDATE
                    : DistributionState.IN_RANGE,
                nb, nc, categories.size(),
                tv, js,
                flag
                    ? "TV_EXCEEDS_CALIBRATED_EXAMPLE_THRESHOLD"
                    : "TV_WITHIN_EXAMPLE_THRESHOLD");
    }

    private static long total(Map<String, Long> counts) {
        long n = 0L;
        for (Map.Entry<String, Long> entry : counts.entrySet()) {
            Long c = entry.getValue();
            if (entry.getKey() == null
                    || entry.getKey().isBlank()
                    || c == null || c < 0) {
                throw new IllegalArgumentException(
                        "Invalid category or negative/missing count");
            }
            n = Math.addExact(n, c);
        }
        return n;
    }
}
~~~

### 15.1. Gọi thử với bảng trạng thái ở phần 3

~~~java
import java.util.Map;

Map<String, Long> reference = Map.of(
        "PAID", 600L,
        "PENDING", 300L,
        "CANCELLED", 50L,
        "__MISSING__", 30L,
        "__INVALID__", 20L);

Map<String, Long> current = Map.of(
        "PAID", 500L,
        "PENDING", 360L,
        "CANCELLED", 80L,
        "__MISSING__", 40L,
        "__INVALID__", 20L);

DistributionComparison r =
        CategoricalDrift.compare(reference, current);

// r.baseCount() = 1000
// r.currentCount() = 1000
// r.totalVariation() ~ 0.10
// r.jsDivergenceNats() hữu hạn, >= 0
// r.state() = IN_RANGE do TV_ALERT ví dụ là 0.15
~~~

**Lưu ý:** `IN_RANGE` ở đây chỉ là “TV không vượt ngưỡng **0,15 được chọn trong ví dụ**”. Giá trị missing tăng hoặc một ràng buộc DQ tuyệt đối bị vi phạm vẫn có thể kích hoạt **incident riêng**, ngay cả khi tổng TV chưa vượt ngưỡng.

### 15.2. Những điều Java không được tự suy

1. Hàm không biết **manifest COMPLETE**, snapshot, business timezone, source mapping hay identity grain. Tầng tích hợp phải **chặn** so sánh khi các điều kiện này chưa đạt.
2. Hàm cho phép category ở một phía có count 0, nhưng nếu một source **thiếu hẳn** và pipeline truyền `Map.of()` như thể kỳ COMPLETE, kết quả `NO_OBSERVATIONS` **không thay thế lỗi MISSING_MANIFEST/CHECK_ERROR**.
3. `TV_ALERT=0.15` và `MIN_N=100` chỉ minh họa; hệ thống thật phải có policy version và kết quả backtest.
4. TV và JS được tính trên **tập category truyền vào**. Nếu upstream xóa `__INVALID__` hoặc đổi `PAID` thành `SUCCESS` mà chưa mapping, hai phép đo có thể sai ngữ nghĩa.
5. Với rất nhiều category, bộ nhớ và số phép tính tăng theo distinct cardinality; cân nhắc taxonomy/`OTHER_VALID` được duyệt, báo số new categories, không âm thầm ép tất cả vào OTHER.
6. Không suy “JS = 0,02” là “2% giao dịch lỗi”; JS là độ đo dịch chuyển trên phân bố.
7. Nếu cần **PSI**, áp chính sách smoothing rõ và điều kiện positive-support như phần 13, không tự dùng `Math.log(p/q)` khi một phía có 0.

## 16. New categories, high cardinality và schema drift

### 16.1. Giá trị mới có thể là thay đổi hợp lệ hoặc mapping sai

Ví dụ nguồn bắt đầu gửi `REFUNDED`:

- Nếu hợp đồng mới đã duyệt `REFUNDED`, cần thêm category vào taxonomy/canonical mapping, **so lại với reference trên cùng universe** và version hóa.
- Nếu source tự đổi `CANCELLED` thành `REFUND` mà không báo contract, cần đánh giá `UNKNOWN_CODE/INVALID`; không tự nhét vào `OTHER_VALID` để giảm số lỗi.
- Nếu APP và POS cùng có `OTHER_VALID` nhưng chứa các mã khác nhau, phân bố nhìn “giống” có thể là do **gom nhóm quá mạnh**. Cần theo dõi phân bố **raw code** trong kho được phép truy cập.

### 16.2. Kiểm tra những mã bất ngờ bằng SQL

~~~sql
SELECT
    tenant_id, source_system, business_segment,
    status_code,
    COUNT(*) AS unexpected_count
FROM dq_order_observations
WHERE snapshot_id = 'DQ-SNAP-20261201'
  AND cohort_day >= DATE '2026-11-15'
  AND cohort_day < DATE '2026-11-29'
  AND status_value_state = 'VALID'
  AND (
      status_code IS NULL
      OR status_code NOT IN (
          'PAID', 'PENDING', 'CANCELLED', 'OTHER_VALID'
      )
  )
GROUP BY tenant_id, source_system,
         business_segment, status_code
ORDER BY unexpected_count DESC;
~~~

Truy vấn này kiểm **mâu thuẫn giữa cờ `VALID` và taxonomy được duyệt**, không tự kết luận raw code mới là sai. Mã chưa mapping cần chuyển `INVALID/UNKNOWN_CODE` có bằng chứng và cập nhật data contract nếu hợp lệ.

### 16.3. Trường có cardinality rất cao

User ID, mã sản phẩm, địa chỉ, URL, session ID có thể có hàng triệu giá trị:

- PSI theo từng ID thường **không có ý nghĩa ổn định**: rất nhiều bucket hiếm và new values tự nhiên.
- Tách **tỷ lệ new/unseen values, uniqueness, churn, entropy/cardinality** với phân bố các đặc trưng có ý nghĩa nghiệp vụ.
- Với sản phẩm, có thể so theo **category hierarchy** đã version hóa, rồi drill down vào mã SKU biến động.
- Không biến PII thành text hiển thị trong dashboard drift; dùng bucket/aggregate được phê duyệt và ngưỡng ẩn nhóm nhỏ nếu cần.
- Nếu dùng embedding hoặc hashing để giám sát phân bố, phải có quyền và hiểu tính chất mất thông tin/khả năng dò lại.

## 17. Quy trình phát hiện và điều tra drift

### 17.1. Luồng end-to-end

~~~mermaid
flowchart TD
    A[Chốt field, grain, nhóm, cửa sổ và snapshot/as-of] --> B[Registry nguồn, business calendar, hợp đồng mapping]
    B --> C{Hai kỳ đã COMPLETE và cùng semantics?}
    C -->|Không| D[MISSING/PENDING/NOT_COMPARABLE/CHECK_ERROR]
    C -->|Có| E[Profile NULL, INVALID, duplicate, numerator/denominator]
    E --> F[Chuẩn hóa units, taxonomy, time và fixed bins]
    F --> G{Đủ quan sát và support theo policy?}
    G -->|Không| H[LOW_SUPPORT / NO_OBSERVATIONS]
    G -->|Có| I[So bucket shares, quantiles, TV/JS/PSI]
    I --> J[Phân tích theo source, kỳ, business segment]
    J --> K[Kiểm tra mix shift, Simpson, calendar, late data]
    K --> L{Vượt ngưỡng và có rủi ro?}
    L -->|Không| M[IN_RANGE + theo dõi drift âm ỉ]
    L -->|Có| N[DRIFT_CANDIDATE + bằng chứng từng bucket]
    N --> O[Đối soát record-level, source, deploy, manifest]
    O --> P{Xác nhận lỗi DATA_QUALITY?}
    P -->|Không hoặc chưa rõ| Q[Business change / HUMAN_REVIEW]
    P -->|Có| R[CONFIRMED_DQ_INCIDENT]
    R --> S[Quarantine theo policy, sửa nguồn, backfill idempotent]
    S --> T[Đối chiếu trước/sau, lưu version và audit]
    Q --> T
    D --> T
    H --> T
~~~

### 17.2. Trạng thái quyết định

| `comparison_state` | Ý nghĩa | Hành động |
| --- | --- | --- |
| `MISSING_MANIFEST` | Nguồn/nhóm/kỳ được kỳ vọng nhưng thiếu bản ghi trạng thái. | Đối chiếu registry/heartbeat; không gán số 0. |
| `PENDING` | Kỳ chưa đạt deadline hoặc chờ watermark. | Không so với baseline đã chốt. |
| `NOT_EXPECTED` | Nguồn không cần gửi theo lịch được duyệt. | Loại khỏi cảnh báo completeness của kỳ. |
| `NOT_COMPARABLE` | Khác field semantics, unit, mapping/scope. | Sửa contract hoặc chọn cohort hợp lệ. |
| `NO_OBSERVATIONS` | Kỳ COMPLETE nhưng thực sự có 0 quan sát. | Kiểm tra hoạt động; không có phân bố xác suất. |
| `LOW_SUPPORT` | Có dữ liệu nhưng mẫu ít để auto-judgment. | Báo số mẫu, uncertainty, dùng nhóm cha nếu phù hợp. |
| `DRIFT_CANDIDATE` | Effect size vượt ngưỡng đã hiệu chuẩn. | Điều tra nguồn, calendar, mix shift và record reconciliation. |
| `IN_RANGE` | Không vượt ngưỡng ở scope hiện tại. | Giám sát tiếp; không suy dữ liệu chắc chắn chính xác. |
| `CONFIRMED_DQ_INCIDENT` | Có bằng chứng từ hệ thống/đối soát xác nhận lỗi. | Sửa nguồn, quarantine/backfill theo quy trình. |
| `CHECK_ERROR` | Lỗi đọc snapshot, registry, query hoặc model. | Retry có kiểm soát; giữ kết quả chưa xác minh. |

### 17.3. Thứ tự điều tra thực tế

1. **Xác minh comparability:** cùng định nghĩa metric, source/schema version, timezone, mapping, currency, grain, ngày đặc biệt.
2. **Kiểm tra completeness và timeliness:** đủ manifest? kỳ current đã chốt? có late events/replica lag?
3. **Phân tích bucket nào đổi:** chênh lệch điểm phần trăm, count gốc, missing/invalid/new categories.
4. **Tách nhóm con và mix shift:** thay đổi nằm trong từng segment hay chỉ do tỷ trọng segment đổi?
5. **Đối chiếu source và record:** mapping status, join fanout, duplicate raw, source-to-target mismatch, external authoritative totals.
6. **Kiểm tra thay đổi nghiệp vụ:** promotion, quy trình thanh toán, mở cửa hàng/nguồn mới, chính sách phân nhóm.
7. **Đánh giá hậu quả:** KPI, báo cáo tài chính, sai thông tin khách hàng, mô hình downstream, SLA và quyền dữ liệu.
8. **Phân loại kết quả:** biến động hợp lệ, chưa đủ chứng cứ, lỗi DQ được xác nhận, hoặc lỗi đo `CHECK_ERROR`.
9. **Sửa và kiểm chứng:** cập nhật contract/ETL, replay idempotent và so **cùng snapshot/quy tắc** trước/sau khi có thể.
10. **Lưu lesson learned:** thêm ca hồi quy, ngưỡng theo nguồn và cơ chế phát hiện sớm.

## 18. Giám sát và triển khai an toàn

### 18.1. Dashboard cần chỉ số nào?

| Metric | Định nghĩa/mẫu số | Mục đích |
| --- | --- | --- |
| `expected_comparison_count` | Số source × field × group × kỳ cần so theo registry. | Bảo đảm không mất các nhóm vắng mặt. |
| `comparable_pct` | Số cặp kỳ hợp lệ / số cặp kỳ được kỳ vọng. | Thấy coverage thực sự của detector. |
| `missing_manifest_count` | Số kỳ nguồn được kỳ vọng nhưng thiếu manifest. | Cảnh báo nguồn mất hoàn toàn. |
| `low_support_pct` | Số so sánh ít mẫu / số so sánh có dữ liệu. | Không để điểm drift vắng do ít dữ liệu. |
| `valid_coverage_pct` | Record có field valid / record thuộc scope. | Phát hiện missing/invalid trước khi phân tích. |
| `new_category_count` | Số canonical bucket/code mới theo taxonomy version. | Schema drift hoặc nhóm mới thật. |
| `tv / js / psi` | Effect size theo field/source/segment và rule version. | Theo dõi mức dịch chuyển. |
| `max_bucket_change_pp` | Chênh điểm % lớn nhất trong cùng bin universe. | Giải thích nguyên nhân theo category. |
| `p50/p90/p99_shift` | Chênh quantile ở cùng unit/precision. | Phát hiện thay đổi miền giá trị/đuôi. |
| `group_mix_tv` | TV trên phân bố business_segment. | Tách mix shift khỏi within-group drift. |
| `standardized_rate_delta` | Chênh rate khi giữ trọng số nhóm cố định. | Nhận biết Simpson's paradox. |
| `confirmed_incident_rate` | Incident được xác nhận / alert đã điều tra có nhãn. | Đánh giá chất lượng cảnh báo. |
| `unreviewed_alert_age` | Thời gian cảnh báo chưa xử lý. | Kiểm soát tồn đọng. |
| `recompute_lag_p95` | p95 thời gian từ correction đến cập nhật metric. | Đo sự kịp thời kiểm soát. |

**Mẫu số 0 trả NULL/NOT_APPLICABLE**, không trả 0% hoặc 100% không có căn cứ. Phải trình bày **count gốc** cạnh tỷ lệ, ít nhất với những nhóm ít dữ liệu hoặc alert quan trọng.

### 18.2. Drift có thể ảnh hưởng sáu chiều chất lượng

| Chiều | Bằng chứng từ distribution comparison | Giới hạn cần nhớ |
| --- | --- | --- |
| **Đầy đủ** | Thiếu cả source-day, tỷ lệ missing tăng, cohort giảm bất thường. | Tập đã nhận không thấy được record chưa từng tới; cần expected registry. |
| **Hợp lệ** | `__INVALID__`, enum/code mới, giá trị ngoài domain tăng. | Cần xác nhận domain/contract mới có được duyệt. |
| **Chính xác** | Numeric scale đột ngột ×100, amount distribution lệch nguồn. | Điểm drift không chứng minh giá trị nào sai; cần đối chiếu nguồn có thẩm quyền. |
| **Nhất quán** | Hai hệ thống cùng cohort có status distribution khác. | Có thể vẫn là khác phạm vi/lag; cần record-level reconciliation. |
| **Duy nhất** | Count/tỷ trọng tăng do retry/replay, phân bố ID/duplicates đổi. | Cần khóa business và grain, không chỉ histogram. |
| **Kịp thời** | Kỳ current thiếu vì batch chưa chốt, lag distribution biến động. | Không đánh giá dữ liệu chưa đến như giá trị 0. |

### 18.3. Baseline và version

Lưu cho mỗi kết quả:

~~~text
comparison_run_id
comparison_id / tenant / source / business_group
reference_window / current_window
business_timezone / calendar_version
snapshot_id / as_of / source_watermark
entity_grain / mapping_version / metric_version
fixed_bin_schema_version / smoothing_alpha
rule_version / threshold_version / minimum_support
reference_n / current_n / missing_n / invalid_n
bucket_counts / quantiles / effect_sizes
comparison_state / reason_codes / evidence_refs
reviewer / adjudicated_at / remediation_status
~~~

**Không so điểm PSI trên hai lần chạy nếu bin schema/smoothing thay đổi mà không có chuyển đổi.** Không huấn luyện baseline từ kỳ current đang nghi có lỗi rồi dùng chính baseline ấy để tuyên bố current bình thường.

### 18.4. Chọn ngưỡng bằng backtest thay vì đoán

Trên tập lịch sử có nhãn nghiệp vụ:

- Chốt **các kỳ as-of đúng lúc**, không dùng backfill tương lai làm baseline.
- Lấy dữ liệu **cả những kỳ detector không flag**, để đo false negatives.
- Chia theo thời gian và theo nguồn/nhóm; đảm bảo không rò rỉ tương lai.
- Hiệu chuẩn threshold theo **field, cỡ mẫu, số category, mức rủi ro** và false-alert budget.
- Báo **precision/recall ở cấp incident** và thời gian phát hiện, tách với TV/JS/PSI là score mô tả.
- Đánh giá lại sau source schema update, thay taxonomy, currency conversion hoặc thay calendar.
- Với nhóm ít mẫu, xem xét pooling đúng cấp cha hoặc trạng thái `LOW_SUPPORT`, không tự áp một ngưỡng chung.

## 19. Những sai lầm thường gặp

| Sai lầm | Tại sao sai? | Cách tránh |
| --- | --- | --- |
| So tổng đơn của nguồn nhận retry với nguồn đã dedupe. | Khác grain, tăng giả số đơn. | Chốt logical event key và đếm độc lập raw receipts. |
| So trạng thái có cùng tên nhưng khác nghiệp vụ. | `PAID` tại capture khác `SETTLED`. | Hợp đồng semantic mapping và as-of. |
| Chỉ so phân bố trên các record VALID. | Mất dấu drift do NULL/INVALID tăng. | Báo all-record và conditional-valid riêng. |
| Dùng `COALESCE(missing, 0)` cho ngày mất dữ liệu. | Tạo phân bố sai, cảnh báo sai. | Expected registry/manifest và `MISSING_PERIOD`. |
| So kỳ mới chưa chốt với kỳ cũ COMPLETE. | Late arrivals tạo `PENDING` giả. | Chốt watermark/SLA trước khi so. |
| Dùng bins do từng kỳ tự chia quantile. | Biên thay đổi; hai bucket không còn tương ứng. | Fixed bins có version. |
| Bỏ các bucket chỉ có ở một phía. | Che category mới hoặc category biến mất. | Hợp category universe, đếm zero khi được xác nhận. |
| Tính PSI với bucket 0 mà không xử lý. | Log 0 gây vô hạn/NaN. | Smoothing có version, đồng thời phát hiện bucket mới. |
| Cho PSI từ các pseudo-count khi kỳ không có record. | Dựng phân bố chỉ từ prior. | `NO_OBSERVATIONS` trước khi tính. |
| Gọi PSI/JS là “xác suất lỗi”. | Đây là độ đo khoảng cách phân bố. | Tách effect size, uncertainty và incident evidence. |
| Dùng ngưỡng PSI 0,1 như luật cho mọi field. | Nhạy support/bins/field. | Hiệu chuẩn threshold riêng. |
| So mean mà bỏ quantiles. | Cùng mean vẫn khác đuôi và median. | Profiling p50/p90/p99, bins, raw validity. |
| Đổi USD↔VND hoặc cent↔đồng nhưng không ghi unit. | Tạo numeric drift cực lớn giả. | Canonical unit/currency và rule version. |
| Coi hai nguồn có cùng histogram là record-level consistency. | Có thể sai nhiều record nhưng tổng giống nhau. | Reconciliation theo khóa và cùng cohort. |
| Bỏ qua thay đổi trọng số nhóm. | Simpson: aggregate xấu dù từng nhóm tốt hơn. | So within-group và mix; standardized rate. |
| Chuẩn hóa cơ cấu khi current thiếu hẳn segment. | Trọng số không còn tổng 1, estimate sai. | `NOT_COMPARABLE` hoặc phương pháp có phê duyệt. |
| Quên ngày lễ/Tết và weekday. | Drift mùa vụ giả. | Business calendar có version. |
| Dùng p-value đơn lẻ khi n rất lớn. | Thay đổi vô hại vẫn có ý nghĩa thống kê. | Effect size + business severity + uncertainty. |
| Dùng tỷ lệ 1/2 như chắc chắn 50%. | Nhóm ít mẫu rất bất định. | LOW_SUPPORT, interval, pooling đúng cấp cha. |
| Cho dashboard PASS khi query bị lỗi. | Mất khả năng đo bị che. | `CHECK_ERROR` là trạng thái riêng. |
| Tự xóa hoặc sửa outlier theo TV. | Biến động có thể đúng nghiệp vụ. | Điều tra/confirm trước remediation. |
| Không giữ baseline, snapshot, mapping version. | Không thể tái lập cảnh báo. | Lưu comparison contract và evidence. |
| Ghi raw PII vào log distribution. | Rủi ro lộ dữ liệu. | Tổng hợp an toàn, phân quyền, retention. |

## 20. Bộ ca kiểm thử ranh giới

| Ca | Dữ liệu/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Hai phân bố categorical cùng count/tỷ lệ | TV = 0, JS = 0; không tự kết luận accuracy. |
| T02 | Một category mới có count current dương, reference = 0 | Giữ bucket mới; TV/JS hữu hạn; PSI cần smoothing. |
| T03 | Một kỳ COMPLETE nhưng 0 order, kỳ kia 100 | `NO_OBSERVATIONS`, tỷ lệ/PSI không xác định. |
| T04 | Một kỳ thiếu manifest | `MISSING_MANIFEST`; không gán observed count = 0 thật. |
| T05 | Current PENDING, BASE COMPLETE | Không kết luận distribution drift. |
| T06 | Số physical receipts tăng đôi do broker retry | Không tính thành tăng order logic; điều tra uniqueness. |
| T07 | `PAID=60%→50%`, các bucket khác theo phần 3 | TV = **0,10**, chênh PAID = −10 điểm %. |
| T08 | Current thiếu 30% status, valid-only distribution không đổi | Tỷ lệ missing vẫn phải báo; không tuyên bố DQ ổn định. |
| T09 | One-sided new bucket có ratio 0 | PSI raw không hữu hạn; smoothed PSI có thể tính nếu cả hai có dữ liệu. |
| T10 | Same category count nhưng tổng mẫu số thay đổi | Share có thể đổi; phải hiển thị count và denominator. |
| T11 | Mean A và B đều 500k, median A 100k và B 500k | Numeric distributions khác dù mean giống. |
| T12 | Amount 100.000 VND | Vào B2 `[100K,500K)`, không vào B1. |
| T13 | Source gửi amount cents trong khi contract VND | `NOT_COMPARABLE/INVALID_UNIT` cho đến khi chuẩn hóa có bằng chứng. |
| T14 | Bins định nghĩa bằng phân vị riêng từng kỳ | Phải thay bằng **fixed-bin schema** trước khi so. |
| T15 | Thứ Hai so Chủ nhật mùa bán lẻ | So lại cùng weekday/seasonality; không báo lỗi ngay. |
| T16 | Ngày khuyến mãi current so ngày thường reference | `SPECIAL_CONTEXT_REVIEW` hoặc baseline tương ứng. |
| T17 | Segment A 9%→8%, B 40%→38%, mix đảo chiều | Aggregate 12,1%→35%; standardized current 11%. |
| T18 | Segment B có weight reference >0, current không có record | Không chia thành rate=0; chưa đủ cho standardization. |
| T19 | 1/2 invalid và 500/10.000 invalid | Support/uncertainty khác; không so rate bằng mỗi điểm ước lượng. |
| T20 | 5.000 phép so, ngưỡng quá thấp | Nhiều false alerts; hiệu chuẩn FDR/false-alert budget khi phù hợp. |
| T21 | Dữ liệu late vào một tháng sau | Restate snapshot, không đổi kết quả as-of cũ âm thầm. |
| T22 | Chỉ đếm nhóm đang có observation | Không phát hiện nhóm mất hẳn; cần expected grid. |
| T23 | Trong Java, reference có 0 ở một bucket, current dương | JS dùng quy ước 0 log 0, hữu hạn. |
| T24 | Trong Java, mẫu hai phía lần lượt 2 và 3 | `LOW_SUPPORT`, có thể báo TV/JS mô tả nhưng không tự alert. |
| T25 | Trong Java, map chứa count âm hoặc NULL | Từ chối input; không tạo score. |
| T26 | Một mã canonical mới chưa qua registry | `UNKNOWN_CODE/INVALID`, không tự thành OTHER hợp lệ. |
| T27 | Nguồn A/B cùng histogram nhưng mismatch từng order | Cần record reconciliation; phân bố không chứng minh一致. |
| T28 | Tỷ lệ theo nhóm cải thiện, tổng xấu vì mix | Báo cả raw, within-group và standardized metrics. |
| T29 | Đổi mapping version nhưng so score cũ và mới | `NOT_COMPARABLE` cho đến khi chuẩn hóa cùng taxonomy. |
| T30 | Query hoặc manifest registry lỗi | `CHECK_ERROR`; không coi cặp bị loại là PASS. |

## 21. Bài tập thực hành

### Tình huống A: so phân bố trạng thái

Hai kỳ `BASE` và `CURRENT`, mỗi kỳ 1.000 order logic:

| Bucket | BASE | CURRENT |
| --- | ---: | ---: |
| `PAID` | 600 | 500 |
| `PENDING` | 300 | 360 |
| `CANCELLED` | 50 | 80 |
| `__MISSING__` | 30 | 40 |
| `__INVALID__` | 20 | 20 |

**Câu hỏi:**

1. Tính tỷ trọng và chênh điểm phần trăm của từng bucket.
2. Tính TV. TV đó có nghĩa “10% đơn sai” không?
3. Nếu 30 đơn thiếu status ở BASE được thay bằng count 0 và loại khỏi tổng, điều gì sai?
4. Nếu CURRENT thêm `REFUNDED` với 10 order và tổng current tăng thành 1.010, phải xây dựng bucket universe thế nào?
5. Với PSI, điều gì xảy ra khi reference của `REFUNDED` bằng 0? Hãy mô tả smoothing và trạng thái cần ghi.
6. Đề xuất ba bằng chứng độc lập để xác nhận biến động là lỗi pipeline thay vì hành vi thanh toán hợp lệ.

### Tình huống B: Simpson's paradox

| Kỳ | Segment | Invalid | Inspected |
| --- | --- | ---: | ---: |
| BASE | A | 81 | 900 |
| BASE | B | 40 | 100 |
| CURRENT | A | 8 | 100 |
| CURRENT | B | 342 | 900 |

**Câu hỏi:**

1. Tính tỷ lệ invalid của A và B ở từng kỳ.
2. Tính tỷ lệ invalid tổng của từng kỳ.
3. Tính tỷ trọng A/B ở hai kỳ và TV của phân bố segment.
4. Chuẩn hóa current theo trọng số BASE 90%/10% để được tỷ lệ nào?
5. DQ của từng segment cải thiện hay xấu đi? Vì sao tỷ lệ tổng vẫn tăng?
6. Nếu CURRENT không có segment B, có được lấy rate B = 0 để nhân weight 10% không?
7. Vì sao cần kiểm tra group taxonomy version trước khi dùng kết luận trên?

### Tình huống C: manifest, NULL và phân vị

Một nguồn phải gửi một snapshot cho mỗi cửa sổ. Trạng thái:

| Source/segment | BASE | CURRENT |
| --- | --- | --- |
| APP/RETAIL | COMPLETE, 1.000 orders | COMPLETE, 1.100 orders |
| APP/WHOLESALE | COMPLETE, 100 orders | PENDING, 80 orders tạm |
| POS/RETAIL | COMPLETE, 300 orders | **Không có manifest** |
| POS/WHOLESALE | COMPLETE, **0 orders thật** | COMPLETE, 50 orders |

**Câu hỏi:**

1. Nhóm nào đủ điều kiện so distribution ngay? Nhóm nào cần PENDING/MISSING_MANIFEST/NO_OBSERVATIONS?
2. Có được `COALESCE` current missing manifest của POS/RETAIL thành 0 không?
3. Nếu p50 của APP/RETAIL bằng nhau nhưng p99 khác gấp 10, ta có kết luận phân bố bằng nhau không?
4. Nếu amount của CURRENT bị chuyển nhầm từ đồng sang nghìn đồng, rule DQ nên nhận diện bằng kiểm soát nào?
5. Cần lưu metadata nào để tính lại kết quả sau khi current APP/WHOLESALE trở thành COMPLETE?

### Tình huống D: thiết kế giám sát production

Một nền tảng có 100 connector, 20 khu vực, 30 phân khúc nghiệp vụ và 15 field. Mỗi ngày chạy drift detection; một số phân khúc chỉ có 1–3 bản ghi, các nguồn thường đến muộn vào ngày lễ.

**Câu hỏi:**

1. Nêu ít nhất tám thành phần của comparison contract.
2. Đề xuất cách ngăn **ngày chưa chốt** và **nhóm không có manifest** làm đẹp dashboard.
3. Chọn ba metric mô tả phân bố categorical và ba metric numeric.
4. Giải thích khi nào dùng TV, PSI, JS, quantile và record-level reconciliation.
5. Đề xuất cách xử lý ngưỡng cho **nhóm ít mẫu**, nhiều phép thử và trường hợp lỗi nghiêm trọng dù một record.
6. Nếu phát hiện spike `__INVALID__` sau deploy, hãy nêu luồng từ candidate alert tới sự cố xác nhận và backfill.
7. Nếu business vừa mở nhiều cửa hàng mới, vì sao cần tách mix shift, growth trend và schema drift?

### Gợi ý đáp án

**Tình huống A**

1. BASE → CURRENT: `PAID` 60%→50% (**−10 điểm %**), `PENDING` 30%→36% (**+6**), `CANCELLED` 5%→8% (**+3**), `MISSING` 3%→4% (**+1**), `INVALID` 2%→2% (**0**).
2. \(\operatorname{TV}=(0{,}10+0{,}06+0{,}03+0{,}01+0)/2=\mathbf{0{,}10}\). **Không**; TV đo chênh phân bố, không nhận diện từng record sai.
3. Mẫu số BASE bị giảm từ 1.000 xuống 970 trong khi current có thể giữ 1.000; phân bố có điều kiện trên VALID có thể bị dùng nhầm như phân bố toàn bộ. NULL không phải bucket “không tồn tại”.
4. Thêm `REFUNDED` vào **cùng catalogue bucket cho cả hai kỳ**, BASE count = 0 (nếu BASE COMPLETE) và CURRENT = 10; tổng CURRENT là 1.010 theo giả định mới. Cần xác minh contract/mapping version cho bucket mới.
5. Log của tỷ số có zero không xác định; dùng smoothing \((n+\alpha)/(N+\alpha K)\) có version nếu đủ support, đồng thời báo `new category` và không tính PSI nếu một kỳ không có record.
6. Ví dụ: manifest/record reconciliation, schema mapping diff trước–sau deploy, chứng từ/source event trạng thái theo đúng as-of, late-settlement lag và kiểm tra ngày khuyến mãi.

**Tình huống B**

1. A: 9%→8%, B: 40%→38% — **đều giảm**.
2. BASE \((81+40)/(900+100)=\mathbf{12{,}1\%}\). CURRENT \((8+342)/(100+900)=\mathbf{35\%}\).
3. BASE A/B = 90%/10%; CURRENT = 10%/90%; \(\operatorname{TV}=(|0{,}9-0{,}1|+|0{,}1-0{,}9|)/2=\mathbf{0{,}8}\).
4. \(0{,}9×8\%+0{,}1×38\%=\mathbf{11\%}\).
5. **Trong từng nhóm có cải thiện**; tỷ trọng chuyển mạnh sang B có nền lỗi cao khiến aggregate xấu. Báo cả raw rate, within-group, mix và standardized rate.
6. **Không**; thiếu exposure không phải 0% invalid. Cần `NOT_COMPARABLE` hoặc phương pháp ước lượng được phê duyệt.
7. Nếu ý nghĩa A/B đổi, “cải thiện từng nhóm” chỉ là so hai nhãn không đồng nhất; phải thống nhất taxonomy/version trước.

**Tình huống C**

1. APP/RETAIL đủ dữ liệu để so nếu contract, support và lịch tương đương. APP/WHOLESALE `PENDING`; POS/RETAIL `MISSING_MANIFEST`; POS/WHOLESALE `NO_OBSERVATIONS` vì BASE 0 thật, không có phân bố tỷ trọng reference.
2. **Không**. Mất manifest là mất khả năng xác minh source, không phải 0 đơn hàng được xác nhận.
3. **Không**. p99 có thể báo numeric tail shift hoặc lỗi scale dù median không đổi.
4. Kiểm tra currency/unit/precision contract, tỷ lệ giá trị ngoài miền, fixed-bin shift, p50/p99, đối soát mẫu order với source thẩm quyền và diff deploy.
5. Giữ `snapshot_id/as_of`, hai khoảng cửa sổ, period_state, watermark, mapping/metric/bin version, expected count và evidence nguồn. Khi complete, phát hành **snapshot/decision mới**, không âm thầm sửa kết luận cũ.

**Tình huống D**

1. Ví dụ `tenant/source/segment/field/grain`, `baseline/current windows`, `business timezone`, `snapshot/as_of`, `mapping_version`, `bin_version`, `threshold_version`, `source watermark`, `minimum support`, `calendar version`.
2. Dựng expected grid từ registry; LEFT JOIN với manifest/observations, phân biệt `MISSING_MANIFEST`, `PENDING`, `COMPLETE_ZERO`, `CHECK_ERROR` và báo comparable coverage.
3. Categorical: tỷ trọng theo bucket, TV và JS/PSI; numeric: p50, p90/p99 và fixed-bin/scale shift, kèm missing/invalid rates.
4. **TV** dễ giải thích tỷ trọng, **PSI** phù hợp bins cố định nhưng cần smoothing cho zero, **JS** hữu hạn và đối xứng; **quantile** mô tả numeric tail; **record-level reconciliation** xác minh cùng record giữa hai nguồn.
5. LOW_SUPPORT với numerator/denominator và uncertainty; ngưỡng đã backtest và false-alert budget/FDR khi thích hợp; rule DQ tuyệt đối vẫn kích hoạt cho lỗi nghiêm trọng dù một record.
6. Kiểm tra scope/manifest → `DRIFT_CANDIDATE` → xác minh raw/mapping/schema version/source → `CONFIRMED_DQ_INCIDENT` → sửa source/transform, cách ly theo policy, backfill idempotent và đối soát theo snapshot/version.
7. Nguồn/nhóm mới thay trọng số quần thể; tăng trưởng làm count tăng hợp lệ; schema drift làm giá trị không map được. Nếu gộp ba hiện tượng thành một score sẽ sửa sai chỗ hoặc bỏ qua incident thật.

## Ghi nhớ

- **Phân bố khác nhau chưa chắc dữ liệu sai; phân bố giống nhau cũng chưa chứng minh dữ liệu đúng.** Cần cả phân tích tổng và đối soát record khi có khóa.
- So sánh hợp lệ bắt đầu từ **grain, semantic contract, source/tenant, cohort, business time, snapshot/as-of và trạng thái COMPLETE**; thiếu nguồn khác count 0 thật.
- Categorical drift cần **cùng bucket universe**, hiển thị **missing/invalid**, count gốc, mẫu số và chênh điểm phần trăm. TV dễ giải thích; PSI cần chính sách zero/smoothing; JS hữu hạn với bucket 0.
- Numeric drift cần **đơn vị/precision ổn định, fixed bins, median và tail quantiles**; mean giống nhau không chứng minh phân bố giống nhau.
- **Mix shift có thể đảo ngược kết luận tổng**: trong ví dụ A/B đều cải thiện nhưng aggregate invalid rate tăng 12,1%→35%. Báo **within-group, composition và standardized rate** song song.
- Cỡ mẫu, nhiều phép thử, ngày lễ/mùa vụ, nhóm mới và dữ liệu đến muộn làm thay đổi ý nghĩa cảnh báo. `LOW_SUPPORT`/`NOT_COMPARABLE`/`CHECK_ERROR` không được ngầm biến thành PASS.
- SQL/Java phục vụ profiling, scoring và tạo **DRIFT_CANDIDATE**; xác nhận incident phải dựa trên **source evidence, reconciliation, change log và tác động nghiệp vụ**.
- Trong `DATA_QUALITY`, quản trị distribution/drift phải đi cùng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, có provenance, version, cảnh báo có thể giải thích và nạp lại idempotent.
