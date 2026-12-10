# Phát hiện bất thường bằng phân vị và khoảng tứ phân vị

Trong một ngày, phần lớn đơn hàng trên website có giá trị khoảng **90–170 nghìn VND**, nhưng xuất hiện một đơn **550 nghìn VND**. Ở kênh cửa hàng, phần lớn đơn có giá trị **950–1.200 nghìn VND**, nhưng xuất hiện đơn **1.900 nghìn VND**. Hai giao dịch lớn có đáng điều tra không? Nếu gộp tất cả kênh rồi dùng một ngưỡng chung, câu trả lời có thể khác hoàn toàn so với khi so từng giao dịch với nhóm tương đồng của nó.

**Phân vị (quantile)** và **khoảng tứ phân vị (interquartile range – IQR)** là các công cụ data profiling hữu ích để **phát hiện giá trị khác thường** mà không phụ thuộc trực tiếp vào trung bình và độ lệch chuẩn. Phương pháp này dễ giải thích, triển khai bằng SQL/Java và phù hợp để xây rule chất lượng dữ liệu. Tuy nhiên, **một giá trị vượt ngưỡng IQR không tự động là dữ liệu sai**: có thể đó là giao dịch VIP hợp lệ, đợt khuyến mại, lỗi nhập đơn vị, trùng doanh thu hoặc một thay đổi thật trong phân phối.

Bài thuộc chương **Dữ liệu bất thường** trong module **DATA_QUALITY**. Người học thực hành từ việc chọn tập quan sát, tính Q1–Q2–Q3, dựng ngưỡng Tukey, phát hiện giá trị nằm ngoài khoảng, phân nhóm hợp lý, xử lý dữ liệu không hợp lệ, đến đo độ phủ và thiết kế quy trình điều tra bằng **PostgreSQL và Java 17**. Mục tiêu của toàn module là đánh giá **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, chứ không chỉ phát hiện một con số lớn hoặc sai định dạng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **phân vị 25%, trung vị 50%, phân vị 75%**, cách phân vị phụ thuộc phương pháp nội suy và tập dữ liệu.
2. Tính \(\mathrm{IQR}=Q_3-Q_1\), **lower/upper fence** theo hệ số \(k\), phân biệt outlier với invalid value.
3. Dùng **`PERCENTILE_CONT`** và **`PERCENTILE_DISC`** của PostgreSQL, biết vì sao hai hàm có thể cho kết quả khác nhau.
4. Tính ngưỡng và chấm bất thường theo **nhóm nghiệp vụ, ngày/cửa sổ thời gian, cohort và phiên bản dữ liệu**, tránh trộn phân phối không tương đồng.
5. Phân loại `IN_RANGE`, `IQR_OUTLIER`, `MISSING_VALUE`, `INVALID_VALUE`, `UNKNOWN_INSUFFICIENT_BASELINE` và `REVIEW_ZERO_IQR`.
6. Thực hành một ví dụ có **24 dòng đầu vào, 22 dòng đủ điều kiện, 2 outlier**, kiểm chứng bằng PostgreSQL và Java 17.
7. Đo **anomaly rate, evaluation coverage, alert precision** và hậu quả của việc bỏ sót, không nhầm tỷ lệ flagged với tỷ lệ dữ liệu thực sự sai.
8. Thiết kế luồng phát hiện → giữ bằng chứng → xác minh → sửa/backfill → tái đánh giá có phiên bản, tránh tự động xóa hoặc thay giá trị lạ.

## 2. Bất thường thống kê khác lỗi chất lượng dữ liệu

Giả sử trường `amount_vnd` trong đơn hàng có giá trị 5.000.000 VND trong khi phần lớn đơn chỉ khoảng 100.000 VND.

| Câu hỏi | Phép kiểm tra | Có thể kết luận gì? |
|---|---|---|
| Giá trị có phải số không? | Schema/type, parse | **Validity** của biểu diễn |
| Giá trị có âm, rỗng, vượt giới hạn cứng không? | Domain rule, `CHECK` | **Validity** của miền |
| Giá trị có khác phân phối thông thường không? | IQR, phân vị, MAD, thống kê lịch sử | **Anomaly candidate** cần điều tra |
| Giá trị có đúng chứng từ/nguồn có thẩm quyền không? | Đối soát hóa đơn, sổ cái, nguồn giao dịch | **Accuracy** sau xác minh |
| Có bị ghi hai lần không? | Business key, idempotency | **Uniqueness** |
| Có xảy ra do pipeline đến muộn/hồi tố không? | Event time, ingestion time, CDC | **Timeliness/consistency** |

**Không đồng nhất `IQR_OUTLIER` với `INVALID_VALUE` hay `ACCURACY_FAIL`.** IQR trả lời rằng một quan sát nằm xa vùng giữa của **phân phối dùng làm baseline**, không biết sự thật nghiệp vụ của quan sát.

Ví dụ: một đơn có `amount_vnd=-25.000` trong tập đơn bán hàng mà hợp đồng bắt buộc `amount_vnd>0` là **lỗi miền giá trị**, cần xử lý trước khi dùng để tính phân vị. Ngược lại, `amount_vnd=1.900.000` có thể **hợp lệ** dù hiếm. Cần kiểm tra chứng từ và ngữ cảnh trước khi sửa.

## 3. Phân vị Q1, trung vị Q2, Q3

Với dãy đã sắp xếp tăng dần, phân vị \(Q_p\) mô tả mốc chia phân phối theo tỷ lệ \(p\).

- **Q1 / P25:** phân vị 25%.
- **Q2 / P50 / median:** phân vị 50%.
- **Q3 / P75:** phân vị 75%.

Khi phân vị không trùng đúng một phần tử, kết quả phụ thuộc **quy ước tính**. Trong bài, ta dùng **nội suy tuyến tính kiểu `PERCENTILE_CONT` của PostgreSQL**. Với \(n\) giá trị hợp lệ tăng dần \(x_1\le \ldots\le x_n\), đặt:

\[
h=1+(n-1)p,\qquad i=\lfloor h\rfloor,\qquad \alpha=h-i.
\]

Khi \(h\) không nguyên:

\[
Q_p = x_i+\alpha(x_{i+1}-x_i).
\]

Nếu \(h\) nguyên thì \(Q_p=x_h\). Công thức này áp dụng cho \(n\ge1\); với \(n=1\), mọi phân vị bằng giá trị duy nhất nhưng **không đủ dữ liệu để suy một ngưỡng bất thường đáng tin**.

### 3.1. Ví dụ có nội suy

Dãy \([10,20,30,100]\), \(n=4\).

- \(Q_1\): \(h=1+3(0{,}25)=1{,}75\) nên \(10+0{,}75(20-10)=17{,}5\).
- \(Q_2\): \(h=2{,}5\) nên \(20+0{,}5(30-20)=25\).
- \(Q_3\): \(h=3{,}25\) nên \(30+0{,}25(100-30)=47{,}5\).
- \(\mathrm{IQR}=47{,}5-17{,}5=30\).

Các phân vị trên **không nhất thiết là giá trị đã quan sát**. Đây là đặc điểm của `PERCENTILE_CONT`, không phải lỗi SQL. Dãy bốn phần tử minh họa nội suy, **không nên dùng để thiết lập ngưỡng production ngay vì mẫu quá nhỏ**.

### 3.2. PERCENTILE_CONT và PERCENTILE_DISC

| Hàm PostgreSQL | Cách xác định | Hệ quả |
|---|---|---|
| `PERCENTILE_CONT(p) WITHIN GROUP (ORDER BY x)` | Nội suy giữa các quan sát khi cần | Phân vị có thể **không có trong dữ liệu** |
| `PERCENTILE_DISC(p) WITHIN GROUP (ORDER BY x)` | Chọn quan sát đầu tiên có tỷ lệ tích lũy đạt ít nhất \(p\) | Kết quả **là một giá trị đã quan sát** |
| `APPROX_PERCENTILE` hay thuật toán sketch (tùy engine) | Ước lượng để tiết kiệm tài nguyên | Có sai số; phải ghi phương pháp và ngưỡng chấp nhận |

Ví dụ dãy \([10,20,30,100]\), tại \(p=0{,}25\): `PERCENTILE_CONT` cho **17,5**, còn `PERCENTILE_DISC` cho **10**. Hai kết quả có thể làm ngưỡng IQR khác nhau trên dữ liệu nhỏ hoặc có nhiều giá trị lặp. **Chọn phương pháp một lần trong contract và lưu phiên bản**, không thay giữa các pipeline rồi đem KPI so trực tiếp.

## 4. Khoảng tứ phân vị IQR và ngưỡng Tukey

Khoảng tứ phân vị:

\[
\boxed{\mathrm{IQR}=Q_3-Q_1}
\]

Nó đo độ rộng của **50% phần dữ liệu ở giữa** theo định nghĩa phân vị, nên ít nhạy với một vài giá trị cực đoan hơn **range = max−min**. Một quy tắc phổ biến, thường gọi **Tukey fences**, là:

\[
L_k=Q_1-k\cdot\mathrm{IQR},\qquad
U_k=Q_3+k\cdot\mathrm{IQR}.
\]

Phân loại một giá trị hợp lệ \(x\):

\[
\mathrm{IQR\_OUTLIER}(x)
\iff x<L_k\ \lor\ x>U_k.
\]

**Tại đúng biên** \(x=L_k\) hoặc \(x=U_k\), giá trị được coi là **nằm trong khoảng** theo quy tắc so sánh nghiêm ngặt trên. Phải ghi rõ điều này vì dùng `<=` hoặc `>=` sẽ thay số lượng flagged.

| Hệ số \(k\) | Cách dùng thường gặp | Lưu ý |
|---|---|---|
| **1,5** | Sàng lọc giá trị khác thường, tạo candidate điều tra | Không phải ngưỡng sai dữ liệu mặc định |
| **3** | Đánh dấu mức lệch xa hơn theo cùng IQR baseline | Không đảm bảo “nghiêm trọng” nếu thiếu ảnh hưởng nghiệp vụ |
| **Hệ số nghiệp vụ riêng** | Điều chỉnh theo rủi ro, mùa vụ, sản phẩm, nguồn | Phải được phê duyệt và kiểm thử bằng nhãn/holdout |

Hệ số 1,5 hoặc 3 là **quy ước thống kê hữu ích**, không phải chân lý. Với phân phối lệch phải mạnh, nhiều giá trị cao có thể là đúng nghiệp vụ; với giá trị gần như cố định, IQR có thể bằng 0. Cần **baseline đúng nhóm** và quy trình xử lý ngoại lệ.

### 4.1. IQR mạnh hơn trung bình theo khía cạnh nào?

Giả sử 12 đơn có giá trị bình thường và một đơn rất lớn. Giá trị lớn kéo **trung bình** và **độ lệch chuẩn** lên đáng kể; phân vị Q1/Q3 thường thay đổi ít hơn khi số lượng giá trị cực đoan nhỏ. Nhưng IQR **không miễn nhiễm** với:

- Mẫu quá nhỏ.
- Phần lớn bản ghi đã sai hoặc bị trộn sai đơn vị.
- Phân phối đa đỉnh/multi-modal.
- Dữ liệu có nhiều giá trị bằng nhau (\(\mathrm{IQR}=0\)).
- Cả quần thể đồng loạt đổi mức (distribution drift).

Vì vậy, “robust” nghĩa là **ít nhạy hơn trong những điều kiện nhất định**, không phải luôn đúng.

## 5. Hợp đồng kiểm tra trước khi tính IQR

Một rule sử dụng được trong DATA_QUALITY phải trả lời **đang so ai với ai**:

| Thành phần | Quy định minh họa |
|---|---|
| `rule_id/version` | `dq.orders.amount_iqr.v1` |
| **Grain** | Một đơn hợp lệ có khóa `order_id` duy nhất trong nguồn |
| **Thuộc tính** | `amount_kvnd`: giá trị đơn vị **nghìn VND** |
| **Thời gian** | `business_date=2026-12-09`, timezone `Asia/Ho_Chi_Minh` |
| **Snapshot** | Dữ liệu đã nhận trước `evaluated_at=2026-12-10T12:00:00+07:00` |
| **Nhóm so sánh** | `channel`: WEB và STORE |
| **Eligibility** | Chỉ các amount **không NULL và >0**, cùng định nghĩa doanh thu |
| **Phương pháp** | `PERCENTILE_CONT` 0,25 và 0,75 |
| **Ngưỡng** | \(k=1{,}5\), so sánh `x<L` hoặc `x>U` |
| **Kích thước tối thiểu** | \(n\ge8\) **chỉ cho ví dụ này** |
| **IQR bằng 0** | `REVIEW_ZERO_IQR` thay vì tự cho PASS |
| **Outcomes** | IN_RANGE, IQR_OUTLIER, MISSING_VALUE, INVALID_VALUE, UNKNOWN_INSUFFICIENT_BASELINE, REVIEW_ZERO_IQR |
| **Quy trình** | Flag → đối soát chứng từ/nguồn → xác nhận → correction có bằng chứng |
| **Owner** | Đơn vị chịu trách nhiệm dữ liệu đơn hàng và data quality |

**Số lượng mẫu tối thiểu 8 không phải chuẩn thống kê phổ quát.** Nó chỉ cho phép ví dụ hoạt động có kiểm soát. Khi vận hành, cần quyết định kích thước tối thiểu dựa vào **tính ổn định của phân vị, tỷ lệ false alarm, tính mùa vụ và quy mô từng phân nhóm**, đồng thời có fallback hợp lệ.

### 5.1. Cửa sổ và “as-of” quan trọng như ngưỡng

Một phát hiện ở 10:00 hôm nay phải dựa trên **những dữ liệu hệ thống được phép biết tại 10:00**, không vô tình dùng một correction chỉ nhận lúc 16:00 để đánh giá ngược kết quả ban đầu. Vì thế cần lưu:

- `event_at` hoặc `business_date`: kỳ nghiệp vụ của quan sát.
- `ingested_at`/`loaded_at`: thời điểm quan sát xuất hiện trong pipeline.
- `evaluated_at`: thời điểm chạy rule.
- `baseline_window_start/end` và `baseline_snapshot_id`.
- `normalization_version`, `rule_version`, `result_version`.

Nếu dữ liệu của kỳ chưa chốt vì còn late arrivals, đánh dấu kết quả **PROVISIONAL**; khi đủ điều kiện theo manifest/SLA có thể phát hành bản **FINAL**. Sau backfill hoặc thay rule, cần **tính lại có phiên bản**.

## 6. Ví dụ chính: 24 dòng, hai kênh bán

Mọi số tiền trong ví dụ được biểu diễn bằng **nghìn VND** (`amount_kvnd`). Chẳng hạn `550` nghĩa là **550.000 VND**, không phải 550 VND. Cả hai kênh đều tính cùng loại đơn và cùng ngày nghiệp vụ.

### 6.1. Kênh WEB

| ID | amount_kvnd | Ghi chú |
|---|---:|---|
| W01 | 90 | Hợp lệ về miền |
| W02 | 100 | Hợp lệ |
| W03 | 100 | Hợp lệ |
| W04 | 110 | Hợp lệ |
| W05 | 120 | Hợp lệ |
| W06 | 120 | Hợp lệ |
| W07 | 130 | Hợp lệ |
| W08 | 140 | Hợp lệ |
| W09 | 150 | Hợp lệ |
| W10 | 150 | Hợp lệ |
| W11 | 160 | Hợp lệ |
| W12 | 170 | Hợp lệ |
| **W13** | **550** | Nghi vấn IQR |
| **W14** | **NULL** | Thiếu giá trị, không dùng cho phân vị |

Có **13 giá trị đủ điều kiện** tính phân vị của WEB. Không được đưa NULL vào như 0, vì việc đó làm sai phân phối và che lỗi completeness.

### 6.2. Kênh STORE

| ID | amount_kvnd | Ghi chú |
|---|---:|---|
| S01 | 950 | Hợp lệ về miền |
| S02 | 1000 | Hợp lệ |
| S03 | 1020 | Hợp lệ |
| S04 | 1050 | Hợp lệ |
| S05 | 1100 | Hợp lệ |
| S06 | 1120 | Hợp lệ |
| S07 | 1150 | Hợp lệ |
| S08 | 1200 | Hợp lệ |
| **S09** | **1900** | Nghi vấn IQR |
| **S10** | **−25** | Vi phạm quy tắc amount > 0 |

Có **9 giá trị đủ điều kiện** tính phân vị của STORE. Giá trị âm **S10 phải được phân loại INVALID_VALUE trước**, chứ không ghi là một “outlier thấp” thuần túy. Nếu nghiệp vụ có **refund** biểu diễn âm, cần **tách loại giao dịch** và đổi rule hợp đồng; bài này giả định chỉ xét đơn bán có `amount_kvnd>0`.

Tổng đầu vào **24 dòng** = 14 WEB + 10 STORE. Có **22 dòng đủ điều kiện** = 13 WEB + 9 STORE; **1 dòng thiếu** và **1 dòng vi phạm miền**.

## 7. Tính thủ công Q1, Q2, Q3 và IQR theo từng kênh

### 7.1. WEB có 13 giá trị đủ điều kiện

Dãy tăng dần:

\[
90,\ 100,\ 100,\ 110,\ 120,\ 120,\ 130,\
140,\ 150,\ 150,\ 160,\ 170,\ 550.
\]

Với \(n=13\), theo `PERCENTILE_CONT`:

- \(Q_1\): vị trí \(1+(13-1)\times0{,}25=4\), nên **110**.
- \(Q_2\): vị trí \(1+12\times0{,}5=7\), nên **130**.
- \(Q_3\): vị trí \(1+12\times0{,}75=10\), nên **150**.

Do đó:

\[
\mathrm{IQR}_{WEB}=150-110=\boxed{40}.
\]

Với \(k=1{,}5\):

\[
L=110-1{,}5\times40=\boxed{50},\quad
U=150+1{,}5\times40=\boxed{210}.
\]

**W13 = 550 > 210** → `IQR_OUTLIER`. Mười hai giá trị còn lại trong WEB đều thuộc \([50,210]\). **W14=NULL** không được so với ngưỡng vì **thiếu dữ liệu đầu vào**.

### 7.2. STORE có chín giá trị đủ điều kiện

Dãy tăng dần:

\[
950,\ 1000,\ 1020,\ 1050,\ 1100,\
1120,\ 1150,\ 1200,\ 1900.
\]

Với \(n=9\):

- \(Q_1\): vị trí \(1+8\times0{,}25=3\) → **1020**.
- \(Q_2\): vị trí \(5\) → **1100**.
- \(Q_3\): vị trí \(7\) → **1150**.
- \(\mathrm{IQR}_{STORE}=1150-1020=\boxed{130}\).

Ngưỡng \(k=1{,}5\):

\[
L=1020-1{,}5\times130=\boxed{825},
\quad U=1150+1{,}5\times130=\boxed{1345}.
\]

**S09 = 1900 > 1345** → `IQR_OUTLIER`; tám giá trị dương còn lại trong STORE đều trong khoảng. **S10 = −25** không đi vào baseline vì đã được phân loại `INVALID_VALUE`.

### 7.3. Kết quả từng nhóm

| Nhóm | n hợp lệ | Q1 | Q2 (median) | Q3 | IQR | Lower fence | Upper fence | Outlier |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **WEB** | 13 | 110 | 130 | 150 | 40 | 50 | 210 | W13 = 550 |
| **STORE** | 9 | 1020 | 1100 | 1150 | 130 | 825 | 1345 | S09 = 1900 |

*Đơn vị mọi giá trị trong bảng: nghìn VND.*

Nếu dùng **\(k=3\)** với cùng các phân vị:

- WEB: lower **−10**, upper **270**.
- STORE: lower **630**, upper **1540**.

W13 = 550 và S09 = 1900 vẫn vượt upper fence, nhưng hệ số \(k=3\) nhìn chung **ít nhạy hơn** so với \(k=1{,}5\). Dùng ngưỡng nào phải tùy mục tiêu và mức chi phí điều tra.

## 8. Sai lầm lớn: gộp phân phối WEB và STORE

Nếu tính Q1/Q3 **trên cả 22 giá trị dương** mà không tách kênh, dãy đã sắp xếp là:

\[
90,100,100,110,120,120,130,140,150,150,160,170,550,
950,1000,1020,1050,1100,1120,1150,1200,1900.
\]

Theo `PERCENTILE_CONT`, \(n=22\):

- \(Q_1\) ở vị trí \(1+21(0{,}25)=6{,}25\), nằm giữa **120** và **130**, nên \(Q_1=\boxed{122{,}5}\).
- \(Q_2\) ở vị trí \(11{,}5\), giữa **160** và **170**, nên \(Q_2=\boxed{165}\).
- \(Q_3\) ở vị trí \(16{,}75\), giữa **1020** và **1050**, nên \(Q_3=\boxed{1042{,}5}\).

Vì vậy:

\[
\mathrm{IQR}_{GLOBAL}=1042{,}5-122{,}5=\boxed{920}.
\]

Ngưỡng \(1{,}5\times\mathrm{IQR}\):

\[
L=\boxed{-1257{,}5},\qquad
U=\boxed{2422{,}5}.
\]

**Không giá trị dương nào của 22 dòng đủ điều kiện vượt ngưỡng toàn cục này.** W13 = 550 và S09 = 1900 đều bị xem là **IN_RANGE**, trong khi cả hai nổi bật trong **phân phối kênh tương ứng**.

| Cách tính baseline | Số outlier được gắn cờ | Đánh đổi |
|---|---:|---|
| **Gộp WEB và STORE** | **0/22** | Bỏ sót bất thường trong từng nhóm vì phân phối hai kênh khác thang đo |
| **Tách WEB và STORE** | **2/22** | Phát hiện W13, S09; cần bảo đảm n đủ lớn và nhóm đúng ngữ nghĩa |

Đây là một tình huống **trộn quần thể (mixed populations)**: nếu dữ liệu có nhiều phân phối con, IQR của cả tập không đại diện tốt cho quần thể con nào. **Không tự động tách càng nhiều nhóm càng tốt**: nếu chia đến từng SKU/ngày/cửa hàng chỉ còn 1–3 dòng, Q1/Q3 sẽ không ổn định. Phải cân bằng **tính tương đồng của cohort** với **độ lớn mẫu**.

## 9. Đo đúng tỷ lệ và độ phủ trên bộ dữ liệu mẫu

Có thể phân loại toàn bộ 24 quan sát:

| Outcome | Số dòng | ID |
|---|---:|---|
| **IN_RANGE** | **20** | 12 WEB, 8 STORE |
| **IQR_OUTLIER** | **2** | W13, S09 |
| **MISSING_VALUE** | **1** | W14 |
| **INVALID_VALUE** | **1** | S10 |
| **UNKNOWN_INSUFFICIENT_BASELINE** | **0** | Cả hai nhóm đủ n |
| **REVIEW_ZERO_IQR** | **0** | Cả hai nhóm có IQR > 0 |
| **Tổng** | **24** | Không bỏ dòng nào |

Ba tỷ lệ **khác nhau**:

\[
\text{Input eligibility coverage}=\frac{22}{24}
=\boxed{91{,}67\%}
\]

\[
\text{IQR anomaly rate | eligible}=\frac{2}{22}
=\boxed{9{,}09\%}
\]

\[
\text{In-range rate | eligible}=\frac{20}{22}
=\boxed{90{,}91\%}
\]

Nếu định nghĩa **evaluation coverage** là số dòng đủ điều kiện **và có baseline đáng tin** trên tất cả dòng đầu vào, ở ví dụ này nó cũng bằng **22/24 = 91,67%**. Nhưng **input availability** và **baseline availability** nên đo riêng khi production có nhóm quá nhỏ hoặc IQR bằng 0.

**9,09% là tỷ lệ bị gắn cờ bất thường, không phải tỷ lệ lỗi accuracy đã được xác minh.** Muốn biết bao nhiêu outlier thực sự sai, cần đối soát nhãn/chứng từ và tính **precision của cảnh báo** trên tập được kiểm tra.

## 10. PostgreSQL: tạo dữ liệu thử nghiệm

Ví dụ SQL sử dụng **PostgreSQL** và `TEMP TABLE` trong một session. Không chạy DDL thử nghiệm lên bảng production. Cột `amount_kvnd` là số nguyên **nghìn VND** để việc tính tay và đối chiếu dễ đọc. Khi dùng tiền thật, nên lưu **đơn vị chuẩn rõ ràng**, thường là số nguyên VND hoặc `NUMERIC` theo loại tiền, tránh trộn VND với nghìn VND.

~~~sql
CREATE TEMP TABLE dq_demo_order_amounts (
    order_id TEXT PRIMARY KEY,
    channel TEXT NOT NULL CHECK (channel IN ('WEB', 'STORE')),
    amount_kvnd NUMERIC(12,0),
    business_date DATE NOT NULL,
    loaded_at TIMESTAMPTZ NOT NULL
        DEFAULT TIMESTAMPTZ '2026-12-10 08:00+07'
);

INSERT INTO dq_demo_order_amounts
    (order_id, channel, amount_kvnd, business_date)
VALUES
('W01','WEB',90,'2026-12-09'),
('W02','WEB',100,'2026-12-09'),
('W03','WEB',100,'2026-12-09'),
('W04','WEB',110,'2026-12-09'),
('W05','WEB',120,'2026-12-09'),
('W06','WEB',120,'2026-12-09'),
('W07','WEB',130,'2026-12-09'),
('W08','WEB',140,'2026-12-09'),
('W09','WEB',150,'2026-12-09'),
('W10','WEB',150,'2026-12-09'),
('W11','WEB',160,'2026-12-09'),
('W12','WEB',170,'2026-12-09'),
('W13','WEB',550,'2026-12-09'),
('W14','WEB',NULL,'2026-12-09'),

('S01','STORE',950,'2026-12-09'),
('S02','STORE',1000,'2026-12-09'),
('S03','STORE',1020,'2026-12-09'),
('S04','STORE',1050,'2026-12-09'),
('S05','STORE',1100,'2026-12-09'),
('S06','STORE',1120,'2026-12-09'),
('S07','STORE',1150,'2026-12-09'),
('S08','STORE',1200,'2026-12-09'),
('S09','STORE',1900,'2026-12-09'),
('S10','STORE',-25,'2026-12-09');
~~~

`TEMP TABLE` tồn tại trong session PostgreSQL hiện tại. Chạy các truy vấn tiếp theo **trong cùng session**. Vì `loaded_at` đặt một giá trị cố định, kết quả của bài có thể tái lập bất kể ngày chạy.

### 10.1. Data profiling và eligibility gate trước IQR

~~~sql
SELECT
    channel,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE amount_kvnd IS NULL
    ) AS missing_amount,
    COUNT(*) FILTER (
        WHERE amount_kvnd <= 0
    ) AS invalid_amount,
    COUNT(*) FILTER (
        WHERE amount_kvnd > 0
    ) AS eligible_amount,
    MIN(amount_kvnd) AS raw_min,
    MAX(amount_kvnd) AS raw_max
FROM dq_demo_order_amounts
WHERE business_date = DATE '2026-12-09'
  AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
GROUP BY channel
ORDER BY channel;
~~~

Kết quả:

| channel | total_rows | missing_amount | invalid_amount | eligible_amount | raw_min | raw_max |
|---|---:|---:|---:|---:|---:|---:|
| STORE | 10 | 0 | 1 | 9 | −25 | 1900 |
| WEB | 14 | 1 | 0 | 13 | 90 | 550 |

`raw_min` là giá trị nhỏ nhất trong toàn bộ input, kể cả bản ghi invalid; nó **khác** `MIN` trong tập đủ điều kiện dùng làm baseline. Nếu trộn những giá trị vi phạm miền hoặc đổi đơn vị vào phép đo, ngưỡng IQR không còn phản ánh tập cần đánh giá.

## 11. PostgreSQL: tính phân vị và ngưỡng theo nhóm

Lệnh sau lọc **chỉ các giá trị dương hợp lệ theo hợp đồng**, sau đó tính phân vị bằng `PERCENTILE_CONT`. PostgreSQL hỗ trợ ordered-set aggregate này theo cú pháp `WITHIN GROUP (ORDER BY ...)`.

~~~sql
WITH eligible AS (
    SELECT channel, amount_kvnd
    FROM dq_demo_order_amounts
    WHERE business_date = DATE '2026-12-09'
      AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
      AND amount_kvnd > 0
),
quartiles AS (
    SELECT
        channel,
        COUNT(*) AS sample_n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.50) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q3
    FROM eligible
    GROUP BY channel
)
SELECT
    channel, sample_n,
    ROUND(q1::NUMERIC, 2) AS q1,
    ROUND(median::NUMERIC, 2) AS median,
    ROUND(q3::NUMERIC, 2) AS q3,
    ROUND((q3-q1)::NUMERIC, 2) AS iqr,
    ROUND((q1-1.5*(q3-q1))::NUMERIC, 2) AS lower_fence,
    ROUND((q3+1.5*(q3-q1))::NUMERIC, 2) AS upper_fence
FROM quartiles
ORDER BY channel;
~~~

Kết quả:

| channel | sample_n | q1 | median | q3 | iqr | lower_fence | upper_fence |
|---|---:|---:|---:|---:|---:|---:|---:|
| STORE | 9 | 1020,00 | 1100,00 | 1150,00 | 130,00 | 825,00 | 1345,00 |
| WEB | 13 | 110,00 | 130,00 | 150,00 | 40,00 | 50,00 | 210,00 |

**`ROUND` ở SELECT cuối chỉ để hiển thị**. Trong câu chấm từng dòng, nên so với **ngưỡng chưa làm tròn**. Nếu làm tròn fence trước khi so, một quan sát ngay gần biên có thể đổi trạng thái.

**Lưu ý kiểu số:** ví dụ cast sang `DOUBLE PRECISION` vì `PERCENTILE_CONT` của PostgreSQL nhận kiểu sắp xếp này hoặc interval. Dữ liệu tiền thật có yêu cầu tuyệt đối về số thập phân và ngưỡng sát biên cần có **chính sách precision/rounding được kiểm chứng**, không mặc nhiên coi số thực nhị phân là đại diện chính xác vô hạn. Có thể lưu kết quả đã được duyệt bằng `NUMERIC` với độ chính xác và cách làm tròn nhất quán.

## 12. PostgreSQL: chấm tất cả 24 dòng, không làm rơi NULL/invalid

Muốn giám sát đúng độ phủ, **không chỉ SELECT các dòng vượt fence**. Nên lưu kết quả cho **tất cả dòng đầu vào**, kể cả các dòng không thể tính IQR.

Ví dụ tạo view của một lần đánh giá:

~~~sql
CREATE TEMP VIEW dq_demo_iqr_scored AS
WITH input AS (
    SELECT
        order_id, channel, amount_kvnd,
        business_date, loaded_at,
        CASE
            WHEN amount_kvnd IS NULL THEN 'MISSING_VALUE'
            WHEN amount_kvnd <= 0 THEN 'INVALID_VALUE'
            ELSE 'ELIGIBLE'
        END AS input_gate
    FROM dq_demo_order_amounts
    WHERE business_date = DATE '2026-12-09'
      AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
),
quartiles AS (
    SELECT
        channel,
        COUNT(*) AS sample_n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.50) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS median,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_kvnd::DOUBLE PRECISION
        ) AS q3
    FROM input
    WHERE input_gate = 'ELIGIBLE'
    GROUP BY channel
),
fences AS (
    SELECT
        channel, sample_n, q1, median, q3,
        (q3-q1) AS iqr,
        (q1-1.5*(q3-q1)) AS lower_fence,
        (q3+1.5*(q3-q1)) AS upper_fence
    FROM quartiles
)
SELECT
    i.order_id, i.channel, i.amount_kvnd,
    i.business_date, i.loaded_at, i.input_gate,
    f.sample_n, f.q1, f.median, f.q3,
    f.iqr, f.lower_fence, f.upper_fence,
    CASE
        WHEN i.input_gate = 'MISSING_VALUE'
            THEN 'MISSING_VALUE'
        WHEN i.input_gate = 'INVALID_VALUE'
            THEN 'INVALID_VALUE'
        WHEN f.sample_n IS NULL OR f.sample_n < 8
            THEN 'UNKNOWN_INSUFFICIENT_BASELINE'
        WHEN f.iqr = 0
            THEN 'REVIEW_ZERO_IQR'
        WHEN i.amount_kvnd < f.lower_fence
          OR i.amount_kvnd > f.upper_fence
            THEN 'IQR_OUTLIER'
        ELSE 'IN_RANGE'
    END AS result_code
FROM input AS i
LEFT JOIN fences AS f USING (channel);
~~~

Vì `LEFT JOIN` với baseline, những dòng có raw NULL/invalid **vẫn ở lại** trong output. Nếu một channel không có giá trị dương nào, `sample_n IS NULL`, các dòng hợp lệ về input gate khác (nếu có) sẽ được chấm `UNKNOWN_INSUFFICIENT_BASELINE`; không bị đánh PASS chỉ vì không có fence.

Để đọc các dòng cần xử lý:

~~~sql
SELECT
    order_id, channel, amount_kvnd,
    ROUND(q1::NUMERIC,2) AS q1,
    ROUND(q3::NUMERIC,2) AS q3,
    ROUND(lower_fence::NUMERIC,2) AS lower_fence,
    ROUND(upper_fence::NUMERIC,2) AS upper_fence,
    result_code
FROM dq_demo_iqr_scored
WHERE result_code <> 'IN_RANGE'
ORDER BY channel, order_id;
~~~

Kết quả:

| order_id | channel | amount_kvnd | q1 | q3 | lower | upper | result_code |
|---|---|---:|---:|---:|---:|---:|---|
| S09 | STORE | 1900 | 1020 | 1150 | 825 | 1345 | IQR_OUTLIER |
| S10 | STORE | −25 | 1020 | 1150 | 825 | 1345 | INVALID_VALUE |
| W13 | WEB | 550 | 110 | 150 | 50 | 210 | IQR_OUTLIER |
| W14 | WEB | NULL | 110 | 150 | 50 | 210 | MISSING_VALUE |

**Phải kiểm tra dữ liệu trước khi sửa tự động:** W13/S09 là **ứng viên điều tra**, S10 vi phạm hợp đồng amount dương, W14 thiếu dữ liệu. Bốn finding thuộc những loại lỗi/không chắc chắn khác nhau; không nên nạp vào một danh sách “bad rows” rồi xóa toàn bộ.

### 12.1. Tổng hợp KPI không bỏ sót mẫu số

~~~sql
SELECT
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE input_gate = 'ELIGIBLE'
    ) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'IN_RANGE'
    ) AS in_range_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'IQR_OUTLIER'
    ) AS outlier_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'MISSING_VALUE'
    ) AS missing_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'INVALID_VALUE'
    ) AS invalid_rows,
    COUNT(*) FILTER (
        WHERE result_code = 'UNKNOWN_INSUFFICIENT_BASELINE'
           OR result_code = 'REVIEW_ZERO_IQR'
    ) AS baseline_unknown_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_gate = 'ELIGIBLE'
        ) / NULLIF(COUNT(*),0), 2
    ) AS eligibility_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result_code = 'IQR_OUTLIER'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE result_code IN ('IN_RANGE','IQR_OUTLIER')
        ),0), 2
    ) AS outlier_rate_among_scored_pct
FROM dq_demo_iqr_scored;
~~~

Kết quả: **input_rows=24**, **eligible_rows=22**, **in_range_rows=20**, **outlier_rows=2**, **missing_rows=1**, **invalid_rows=1**, **baseline_unknown_rows=0**, **eligibility_coverage_pct=91.67** và **outlier_rate_among_scored_pct=9.09**.

Khi có nhóm chưa đủ baseline hoặc IQR bằng 0, `eligible_rows` có thể lớn hơn `IN_RANGE+IQR_OUTLIER`. Khi đó còn phải báo:

\[
\text{Baseline evaluation coverage}
=\frac{\text{IN\_RANGE}+\text{IQR\_OUTLIER}}
{\text{ELIGIBLE}}
\]

Nếu không có dòng eligible, mẫu số bằng 0; phải báo **N/A/UNKNOWN**, không tự trả 100%.

### 12.2. Nếu muốn ngưỡng toàn cục để so sánh

Dùng cùng tập eligible nhưng **bỏ `GROUP BY channel`**:

~~~sql
WITH eligible AS (
    SELECT amount_kvnd::DOUBLE PRECISION AS amount
    FROM dq_demo_order_amounts
    WHERE business_date = DATE '2026-12-09'
      AND loaded_at <= TIMESTAMPTZ '2026-12-10 12:00+07'
      AND amount_kvnd > 0
),
q AS (
    SELECT
        COUNT(*) AS n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount
        ) AS q3
    FROM eligible
)
SELECT
    n,
    ROUND(q1::NUMERIC,2) AS q1,
    ROUND(q3::NUMERIC,2) AS q3,
    ROUND((q3-q1)::NUMERIC,2) AS iqr,
    ROUND((q1-1.5*(q3-q1))::NUMERIC,2) AS lower_fence,
    ROUND((q3+1.5*(q3-q1))::NUMERIC,2) AS upper_fence
FROM q;
~~~

Kết quả: **n=22, Q1=122,50, Q3=1042,50, IQR=920,00, lower=−1257,50, upper=2422,50**. Đây là đối chứng cho ví dụ mục 8: nếu trộn các kênh khác thang đo, hai bất thường theo kênh không còn vượt ngưỡng chung.

## 13. Java 17: triển khai đúng nội suy và phân nhóm

Đoạn Java 17 sau tái lập tập dữ liệu mẫu. Nó:

1. Tách **NULL và lượng tiền không dương** trước khi tính baseline.
2. Nhóm giá trị theo `channel`.
3. Sắp xếp giá trị trong từng nhóm.
4. Tính phân vị bằng công thức nội suy tuyến tính **giống `PERCENTILE_CONT`** đối với bộ số hữu hạn của bài.
5. Chỉ gắn cờ outlier khi baseline đủ mẫu và IQR lớn hơn 0.
6. Đếm cả dòng `MISSING_VALUE` và `INVALID_VALUE`.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class IqrAnomalyDetection {
    record Order(String id, String channel, Long amountKvnd) {}

    record Bounds(
        int n,
        double q1,
        double median,
        double q3,
        double iqr,
        double lower,
        double upper
    ) {}

    static double percentileCont(List<Long> sorted, double p) {
        if (sorted.isEmpty()) {
            throw new IllegalArgumentException("No observations");
        }
        if (p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException("Invalid percentile");
        }
        double index = (sorted.size() - 1) * p; // 0-based
        int lo = (int) Math.floor(index);
        int hi = (int) Math.ceil(index);
        double alpha = index - lo;
        return sorted.get(lo)
            + alpha * (sorted.get(hi) - sorted.get(lo));
    }

    static Bounds fit(List<Long> eligible) {
        List<Long> values = new ArrayList<>(eligible);
        Collections.sort(values);

        double q1 = percentileCont(values, 0.25);
        double median = percentileCont(values, 0.50);
        double q3 = percentileCont(values, 0.75);
        double iqr = q3 - q1;
        return new Bounds(
            values.size(), q1, median, q3, iqr,
            q1 - 1.5 * iqr, q3 + 1.5 * iqr);
    }

    static String classify(Order o, Bounds b) {
        Long amount = o.amountKvnd();
        if (amount == null) {
            return "MISSING_VALUE";
        }
        if (amount <= 0) {
            return "INVALID_VALUE";
        }
        if (b == null || b.n() < 8) {
            return "UNKNOWN_INSUFFICIENT_BASELINE";
        }
        if (b.iqr() == 0.0) {
            return "REVIEW_ZERO_IQR";
        }
        if (amount < b.lower() || amount > b.upper()) {
            return "IQR_OUTLIER";
        }
        return "IN_RANGE";
    }

    public static void main(String[] args) {
        List<Order> input = List.of(
            new Order("W01","WEB",90L),
            new Order("W02","WEB",100L),
            new Order("W03","WEB",100L),
            new Order("W04","WEB",110L),
            new Order("W05","WEB",120L),
            new Order("W06","WEB",120L),
            new Order("W07","WEB",130L),
            new Order("W08","WEB",140L),
            new Order("W09","WEB",150L),
            new Order("W10","WEB",150L),
            new Order("W11","WEB",160L),
            new Order("W12","WEB",170L),
            new Order("W13","WEB",550L),
            new Order("W14","WEB",null),

            new Order("S01","STORE",950L),
            new Order("S02","STORE",1000L),
            new Order("S03","STORE",1020L),
            new Order("S04","STORE",1050L),
            new Order("S05","STORE",1100L),
            new Order("S06","STORE",1120L),
            new Order("S07","STORE",1150L),
            new Order("S08","STORE",1200L),
            new Order("S09","STORE",1900L),
            new Order("S10","STORE",-25L)
        );

        Map<String, List<Long>> eligibleByChannel =
            new TreeMap<>();
        for (Order o : input) {
            Long amount = o.amountKvnd();
            if (amount != null && amount > 0) {
                eligibleByChannel.computeIfAbsent(
                    o.channel(), ignored -> new ArrayList<>()
                ).add(amount);
            }
        }

        Map<String, Bounds> baselines = new HashMap<>();
        for (var group : eligibleByChannel.entrySet()) {
            Bounds b = fit(group.getValue());
            baselines.put(group.getKey(), b);
            System.out.printf(Locale.ROOT,
                "%s n=%d Q1=%.2f median=%.2f Q3=%.2f "
                + "IQR=%.2f low=%.2f high=%.2f%n",
                group.getKey(), b.n(), b.q1(), b.median(),
                b.q3(), b.iqr(), b.lower(), b.upper());
        }

        Map<String, Integer> outcomes = new TreeMap<>();
        int eligibleCount = 0;
        for (Order o : input) {
            if (o.amountKvnd() != null && o.amountKvnd() > 0) {
                eligibleCount++;
            }
            String outcome = classify(
                o, baselines.get(o.channel()));
            outcomes.merge(outcome, 1, Integer::sum);
            if (!outcome.equals("IN_RANGE")) {
                System.out.printf(Locale.ROOT,
                    "%s channel=%s amount=%s result=%s%n",
                    o.id(), o.channel(),
                    o.amountKvnd(), outcome);
            }
        }

        int outliers = outcomes.getOrDefault("IQR_OUTLIER", 0);
        int inRange = outcomes.getOrDefault("IN_RANGE", 0);
        int missing = outcomes.getOrDefault("MISSING_VALUE", 0);
        int invalid = outcomes.getOrDefault("INVALID_VALUE", 0);

        System.out.printf(Locale.ROOT,
            "input=%d eligible=%d in_range=%d "
            + "outlier=%d missing=%d invalid=%d%n",
            input.size(), eligibleCount, inRange,
            outliers, missing, invalid);
        System.out.printf(Locale.ROOT,
            "eligibility=%.2f%% anomaly_rate=%.2f%%%n",
            100.0 * eligibleCount / input.size(),
            100.0 * outliers / (inRange + outliers));
    }
}
~~~

Kết quả quan trọng (Java in baseline theo thứ tự tên kênh):

~~~text
STORE n=9 Q1=1020.00 median=1100.00 Q3=1150.00 IQR=130.00 low=825.00 high=1345.00
WEB n=13 Q1=110.00 median=130.00 Q3=150.00 IQR=40.00 low=50.00 high=210.00
W13 channel=WEB amount=550 result=IQR_OUTLIER
W14 channel=WEB amount=null result=MISSING_VALUE
S09 channel=STORE amount=1900 result=IQR_OUTLIER
S10 channel=STORE amount=-25 result=INVALID_VALUE
input=24 eligible=22 in_range=20 outlier=2 missing=1 invalid=1
eligibility=91.67% anomaly_rate=9.09%
~~~

**Giới hạn của ví dụ Java:** dùng `long` cho số nghìn VND và `double` để nội suy; không nên tự dùng mã này để tính số tiền quyết toán đòi hỏi decimal tuyệt đối. Trong ứng dụng thật có thể dùng `BigDecimal` để lưu tiền và quyết định precision của fence, hoặc dùng kết quả baseline `NUMERIC` đã được tính/kiểm duyệt nhất quán. Cần thêm validation của `channel`, phiên bản ngưỡng, snapshot, và kiểm thử dữ liệu lớn.

### 13.1. Hai phép kiểm thử nên có

**Biên nghiêm ngặt:** nếu \(U=210\), quan sát `210` là `IN_RANGE`, còn `210{,}01` (nếu schema cho phép) mới là `IQR_OUTLIER`. Không sử dụng `>=` vô tình gắn cờ ngay ở biên.

**Thay đổi nhóm:** nếu chuyển một đơn từ WEB sang STORE vì sửa `channel` có chứng cứ, cùng số tiền có thể nhận kết luận khác. Phải lưu **channel/segment tại thời điểm đánh giá** và tính lại có phiên bản, không sửa ngầm finding cũ.

## 14. Mẫu quá nhỏ, IQR bằng 0 và các trường hợp đặc biệt

### 14.1. Kích thước mẫu nhỏ

Ví dụ một nhóm chỉ có 3 giao dịch \([100,110,900]\). Theo phương pháp phân vị, có thể tính Q1 và Q3, nhưng **một giao dịch lớn chiếm 1/3 tập** và ảnh hưởng mạnh tới ngưỡng. Hệ thống không nên gắn PASS chỉ vì không vượt fence trên baseline rất nhỏ.

Các phương án:

- **UNKNOWN_INSUFFICIENT_BASELINE** và chờ thêm dữ liệu.
- Gộp về **cohort cha** đã được chứng minh có phân phối tương đồng.
- Dùng **baseline lịch sử** đủ mẫu, đã chốt.
- Dùng **ngưỡng domain** được phê duyệt trong thời gian cold start.
- Yêu cầu **review** nếu dòng có hậu quả tài chính lớn.

Không “cứu” mẫu nhỏ bằng cách trộn hai nhóm có đơn vị hay quy trình khác nhau chỉ để đủ \(n\).

### 14.2. IQR bằng 0

Dữ liệu \([100,100,100,100,100,100,100,100,100]\) có \(Q_1=Q_3=100\), do đó **IQR=0**. Nếu áp máy móc \(L=U=100\), mọi giá trị khác 100 bị gắn outlier, có thể hợp lý với mã lượng cố định nhưng không nhất thiết phù hợp một lượng có dao động hợp lệ.

Cách xử lý tùy hợp đồng:

1. Xác minh trường có **thật sự cần bằng nhau** không. Nếu có, dùng **rule kỳ vọng giá trị cố định** thay vì IQR.
2. Nếu dữ liệu rời rạc/làm tròn mạnh, có thể thiết kế **ngưỡng chênh tuyệt đối** theo nghiệp vụ.
3. Nếu baseline thiếu đa dạng, ghi `REVIEW_ZERO_IQR`/UNKNOWN, không tự báo đạt.
4. Thử MAD, các quantile khác hoặc baseline lịch sử **chỉ khi có cơ sở**; MAD cũng có thể bằng 0 khi nhiều quan sát giống nhau.

**Không cộng một epsilon tùy ý vào IQR rồi coi đó là phương pháp thống kê chuẩn.** Nếu chọn khoảng dung sai tối thiểu, phải ghi nó là **business floor** có phiên bản.

### 14.3. Giá trị NULL, không phải số, vô hạn, sentinel

Với nguồn CSV, chuỗi `"N/A"`, `"99999999"`, `"-"` hoặc số vượt giới hạn kiểu dữ liệu có thể là sentinel/parse error. Phải phân loại trước khi tính phân vị:

| Dữ liệu nguồn | Bước xử lý |
|---|---|
| `NULL`, chuỗi rỗng | MISSING_VALUE hoặc UNKNOWN theo contract |
| Chuỗi không parse được | INVALID_FORMAT/INVALID_VALUE |
| Giá trị âm ở nghiệp vụ chỉ bán hàng dương | INVALID_VALUE |
| Refund âm được phép | Cohort giao dịch khác, rule riêng |
| Giá trị cực lớn nhưng trong miền | Candidate IQR, không tự kết luận sai |
| `NaN`, `Infinity` từ engine hỗ trợ số thực | Cách ly/chuẩn hóa theo policy, không đưa vào baseline |
| Cùng khoản tiền nhưng một nguồn dùng VND, nguồn khác dùng nghìn VND | Chuẩn hóa **đơn vị** trước, kiểm tra mapping và accuracy |

Sai đơn vị có thể tạo outlier gấp 1.000, nhưng cũng có trường hợp làm **toàn bộ nhóm lệch** mà IQR nội bộ không gắn cờ một dòng nào. Vì vậy cần kiểm soát unit và đối soát cross-source, không chỉ dựa vào IQR.

### 14.4. Phân phối lệch phải, nhiều đỉnh và giá trị theo mùa

Giá đơn hàng thường lệch phải: nhiều đơn nhỏ, ít đơn rất lớn. Với phân phối như vậy, ngưỡng \(Q_3+1{,}5\,IQR\) có thể cho nhiều **false positive** nếu các đơn VIP hợp lệ là một phần thường xuyên của hoạt động.

Có thể:

- Phân nhóm theo **kênh/loại đơn/SKU/loại khách hàng** có ý nghĩa.
- So với **cửa sổ lịch sử** cùng giờ/ngày trong tuần/campaign.
- Dùng \(\log(1+x)\) hoặc transform phù hợp với dữ liệu không âm để giảm lệch trước khi tính IQR; phải lưu **thang đo** và chuyển ngưỡng đúng.
- Dùng ngưỡng một phía nếu chỉ quan tâm giá trị **cao bất thường** hoặc **thấp bất thường**.
- Kết hợp các rule khác như thay đổi số lượng, tỷ lệ chiết khấu, sai đơn vị, duplicate và reference checks.

Không dùng transform như một cách tự làm kết quả “bình thường”; phải đối chiếu với câu hỏi nghiệp vụ và kiểm thử false positives/false negatives.

## 15. Baseline trong ngày và baseline lịch sử

Trong ví dụ, mỗi quan sát góp vào Q1/Q3 của **chính ngày và nhóm nó**. Cách này tốt cho bài data profiling theo lô, nhưng có một giới hạn vận hành:

Nếu **cả kênh WEB đồng loạt tăng gấp mười** do một lỗi chuyển đổi đơn vị, Q1 và Q3 của ngày đó cũng có thể tăng gấp mười; phần lớn dòng vẫn nằm trong fence nội bộ. Hệ thống có thể **không phát hiện một dịch chuyển toàn nhóm**.

Do đó cần phân biệt:

| Loại baseline | Dùng khi | Rủi ro |
|---|---|---|
| **Cùng batch hiện tại** | Khám phá outlier *tương đối trong batch* | Có thể không thấy phân phối cả batch dịch chuyển |
| **Baseline lịch sử đã chốt** | Giám sát record mới so với mức kỳ vọng trước đó | Mùa vụ, chiến dịch, thay đổi chính sách có thể tạo nhiều cảnh báo |
| **Baseline rolling theo cohort** | Mức bình thường biến đổi dần | Có thể học theo sự cố kéo dài |
| **Baseline cố định theo hợp đồng** | Miền/giới hạn rõ ràng như amount không âm | Không mô tả đầy đủ tính khác thường thống kê |

Một thiết kế production có thể lưu bảng `iqr_baseline`:

~~~text
baseline_id
metric_id
channel
baseline_window_start
baseline_window_end
business_timezone
sample_n
q1
median
q3
iqr
lower_fence
upper_fence
k
percentile_method
eligibility_rule_version
baseline_snapshot_id
trained_at
valid_from
valid_to
approved_by
~~~

Khi chấm dữ liệu mới:

1. Chọn **baseline đã được phê duyệt và có hiệu lực tại thời điểm đánh giá**.
2. Dùng baseline của đúng **channel, loại đơn, đơn vị và mùa vụ**.
3. Chấm giá trị với fence **không làm tròn để quyết định**.
4. Đồng thời theo dõi **drift của median, Q1, Q3 và tỷ lệ flagged**, vì baseline có thể lỗi thời.
5. Không đưa nhãn/điều chỉnh của tương lai vào baseline dùng để tái lập kết luận quá khứ.

### 15.1. Những kiểm tra drift bổ sung

Ví dụ theo dõi:

\[
\Delta\mathrm{median}
=\mathrm{median}_{current}-\mathrm{median}_{baseline}
\]

và tỷ lệ tương đối khi median baseline khác 0. Có thể phát cảnh báo nếu:

- Q1/Q3/median của cả phân nhóm thay đổi mạnh.
- Số record thiếu hoặc invalid tăng đột biến.
- Phần lớn dữ liệu vượt ngưỡng **baseline lịch sử** dù không vượt ngưỡng **cùng ngày**.
- Số lượng giao dịch hoặc cấu trúc nhóm thay đổi vì source pipeline bị mất partition.

Một cảnh báo về drift chỉ là **đầu mối điều tra**, không tự chỉ ra giao dịch nào sai.

## 16. Chọn cohort và xử lý mùa vụ

Chọn nhóm chuẩn để so sánh là quyết định **nghiệp vụ**:

| Phân nhóm hợp lý | Ví dụ | Khi nào có ích |
|---|---|---|
| `channel` | WEB vs STORE | Giá trị đơn khác thang đo |
| `currency/unit` | VND vs USD, VND vs nghìn VND | Không trộn đại lượng khác đơn vị |
| `order_type` | PURCHASE vs REFUND | Hai dấu và quy tắc khác nhau |
| `merchant_category` | Siêu thị vs bán thiết bị | Phân phối đơn khác nhau |
| `region` | Vùng có sức mua/quy trình khác | Nếu được chứng minh bằng dữ liệu |
| `weekday/hour` | Ngày thường vs cuối tuần | Mùa vụ ngắn hạn |
| `campaign_period` | Trong/ngoài chương trình giảm giá | Mức chi tiêu khác quy luật |
| `source_system` | POS A vs POS B | Khác chuẩn nhập liệu hoặc khả năng lỗi |

**Không phân nhóm chỉ vì tìm được kết quả ít flagged hơn.** Một cohort có thể có ít bất thường đơn giản vì ngưỡng quá rộng hoặc cỡ mẫu quá nhỏ. Nên chốt segment policy trước khi xem nhãn holdout; giám sát **n và coverage theo nhóm**, tránh tạo group trống hoặc cực nhỏ.

### 16.1. Kế hoạch khi group nhỏ

Một cơ chế fallback có kiểm soát:

1. Nếu `n >= n_min` và IQR > 0 → dùng baseline của group.
2. Nếu thiếu mẫu → thử baseline lịch sử **đúng cùng group** có đủ mẫu.
3. Nếu vẫn thiếu → cân nhắc parent cohort đã được data steward chấp thuận.
4. Nếu parent cohort khác phân phối quá nhiều → UNKNOWN/REVIEW, không ép PASS.
5. Lưu `baseline_level`, `fallback_reason`, `sample_n`, `rule_version`.

Không âm thầm bỏ những group nhỏ khỏi dashboard; phải báo rõ tỷ lệ **not evaluated**.

## 17. Quy trình điều tra từ IQR_OUTLIER tới kết luận chất lượng

~~~mermaid
flowchart TD
    A["Bản ghi + đơn vị + event time"] --> B["Kiểm tra NULL, parse, miền giá trị"]
    B -- "Thiếu / invalid" --> C["MISSING/INVALID; quarantine/owner"]
    B -- "Đủ điều kiện" --> D["Chọn cohort + baseline + as-of"]
    D --> E{"Baseline đủ điều kiện?"}
    E -- "Không" --> F["UNKNOWN/REVIEW; mở rộng baseline có kiểm soát"]
    E -- "Có" --> G["Tính IQR fences và chấm"]
    G -- "Trong ngưỡng" --> H["IN_RANGE; vẫn cần rule chất lượng khác"]
    G -- "Vượt ngưỡng" --> I["IQR_OUTLIER; mở finding"]
    I --> J["Đối soát chứng từ, source, item, unit, duplicate"]
    J --> K{"Có chứng cứ sai dữ liệu?"}
    K -- "Có" --> L["Correction có lineage + retest"]
    K -- "Không / là nghiệp vụ thật" --> M["ACCEPTED_ANOMALY + reason"]
    K -- "Chưa đủ" --> N["PENDING_REVIEW / UNKNOWN_ACCURACY"]
    C --> O["Metrics + audit + owner"]
    F --> O
    H --> O
    L --> O
    M --> O
    N --> O
~~~

Ví dụ W13 = 550 nghìn VND:

1. Kiểm tra hóa đơn, số lượng sản phẩm và currency/unit.
2. Kiểm tra có đơn bị **gộp nhầm** hoặc cộng hai lần không.
3. Kiểm tra giá bán tại thời điểm giao dịch và chính sách khuyến mại.
4. Nếu **hóa đơn thật trị giá 550 nghìn**, có thể ghi `ACCEPTED_ANOMALY`; không đổi giá trị thật xuống 210 nghìn.
5. Nếu lỗi nạp dữ liệu biến **55 nghìn thành 550 nghìn** do nhân nhầm 10, tạo **bản sửa có nguồn và người duyệt**, sau đó tái chạy rule có version.
6. Nếu chưa có chứng cứ, giữ `PENDING_REVIEW`; không tự kết luận accuracy FAIL hay PASS.

**Không winsorize/cap giá trị dữ liệu gốc ở upper fence để “sửa outlier”.** Đó là một biến đổi phân tích có thể được dùng trong mô hình riêng nếu được duyệt, nhưng **không thay thế giá trị nghiệp vụ thực**. Nếu cần dữ liệu đã cắt ngọn cho báo cáo thống kê, phải lưu **raw value + transformed value + transformation version** riêng.

## 18. Giám sát và cảnh báo trong pipeline

Các chỉ số nên được phát hành có **mẫu số, thời gian, nhóm và phiên bản**:

| KPI | Công thức hoặc đơn vị | Cần hiểu |
|---|---|---|
| **Input rows** | Số dòng thuộc kỳ/snapshot áp dụng | Mẫu số gốc |
| **Raw amount availability** | Số dòng có amount / tổng input | Completeness |
| **Domain valid rate** | Số amount hợp lệ / dòng có amount | Validity |
| **Baseline eligibility coverage** | Dòng hợp lệ đủ điều kiện / tổng input | Có thể không bằng evaluation coverage |
| **Baseline evaluation coverage** | Dòng được IN_RANGE hoặc IQR_OUTLIER / dòng eligible | Đo thiếu mẫu/IQR=0 |
| **IQR anomaly rate** | Số IQR_OUTLIER / (IN_RANGE + IQR_OUTLIER) | Tỷ lệ flagged trong nhóm chấm được |
| **Alert precision sau review** | Số flagged được xác minh là sai / số flagged đã review | Không được suy từ thống kê |
| **Missed-error estimate** | Các lỗi thật không bị flag trong mẫu kiểm định / lỗi thật đã xác minh | Cần kiểm tra cả một số non-flagged |
| **Median/Q1/Q3 drift** | Chênh phân vị so với baseline lịch sử | Dịch chuyển phân phối toàn nhóm |
| **Outlier review latency** | Thời gian phát hiện → có kết luận | Timeliness của xử lý |
| **Group sample n** | Số eligible mỗi cohort | Độ tin cậy của baseline |
| **No-baseline/zero-IQR rate** | Dòng thuộc nhóm không thể chấm / dòng eligible | Tránh tỷ lệ PASS ảo |
| **Repeat incident rate** | Số lần cùng nguyên nhân tái diễn trong window | Ưu tiên phòng ngừa |

**Precision và recall của việc phát hiện lỗi thật** chỉ được ước lượng khi có **ground truth hoặc mẫu được kiểm định**. IQR không biết tự thân một khoản tiền lớn có đúng hay không, nên **anomaly rate 9,09% không phải accuracy error rate 9,09%**.

### 18.1. Thiết kế cảnh báo

Ví dụ các mức độ:

- **CRITICAL:** giá trị bất thường được đối soát là sai số tiền và đã tác động hạch toán hoặc thanh toán.
- **HIGH:** số outlier của một nguồn/cohort tăng mạnh kèm drift và số đơn giá trị lớn; cần điều tra trước chốt báo cáo.
- **WARNING:** tỷ lệ IQR_OUTLIER tăng nhẹ trong một campaign mới, chưa rõ có phải hành vi hợp lệ.
- **UNKNOWN:** một cohort thiếu mẫu, IQR=0 hoặc dữ liệu chưa đủ điều kiện theo watermark.

Không nên lấy `k=1.5` đồng nghĩa với severity HIGH. **Hệ số của fence là tham số thống kê**, còn severity phụ thuộc **tác động nghiệp vụ và chứng cứ**.

## 19. Giữ bằng chứng và phiên bản của finding

Một bản ghi finding nên chứa tối thiểu:

| Nhóm | Metadata |
|---|---|
| **Định danh** | `finding_id`, `run_id`, `order_id`, `source_system`, `channel` |
| **Giá trị và đơn vị** | `raw_amount`, `normalized_amount`, `currency`, `unit` |
| **Thời gian** | `event_at`, `business_date`, `loaded_at`, `evaluated_at` |
| **Baseline** | `baseline_id`, `snapshot_id`, `window_start/end`, `sample_n`, `cohort` |
| **Phép đo** | `q1`, `median`, `q3`, `iqr`, `k`, `lower_fence`, `upper_fence` |
| **Quy tắc** | `percentile_method`, `eligibility_version`, `rule_version`, `normalization_version` |
| **Kết quả** | `outcome`, `reason_code`, `direction` (HIGH/LOW), `distance_from_fence` |
| **Xử lý** | `evidence_ref`, `owner`, `review_status`, `reviewed_at`, `resolution_ref`, `result_version` |

Có thể dùng `distance_from_fence = x-U` cho outlier phía trên hoặc `L-x` cho phía dưới, với đơn vị nguyên bản. Nhưng khoảng cách lớn **không tự bằng mức thiệt hại**; một khoản lớn có thể đúng.

Nếu có thông tin khách hàng nhạy cảm, chỉ lưu **ID/tham chiếu** và dùng quyền truy cập phù hợp; không in nguyên văn dữ liệu cá nhân lên log cảnh báo.

### 19.1. Kết quả khi correction đến muộn

Nếu một đơn bị xác nhận sai và nguồn tạo correction sau khi kỳ đã chốt:

1. Giữ **kết quả kiểm tra cũ** cùng baseline và snapshot đã dùng.
2. Ghi correction event có lineage, bản gốc và bản sửa.
3. Chạy lại kiểm tra trên **snapshot mới**, hoặc baseline lịch sử có policy được duyệt.
4. Lưu **result_version** mới, liên kết `supersedes_result_id`.
5. Nếu ảnh hưởng báo cáo đã công bố, dùng quy trình **restatement** riêng, không sửa ngầm dữ liệu lịch sử.

Nếu đưa dữ liệu correction vào baseline rồi so kết quả mới với kết quả cũ, phải giải thích rằng **baseline cũng đã thay**; không thể quy toàn bộ chênh lệch flag cho riêng thay đổi của record.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Coi IQR_OUTLIER là dữ liệu sai chắc chắn | Xóa/sửa giao dịch VIP hợp lệ | Flag + điều tra với nguồn có thẩm quyền |
| Tính IQR chung cho mọi kênh | Trộn hai thang đo, bỏ sót W13/S09 | Phân nhóm theo contract |
| Chia quá nhiều nhóm nhỏ | Quantile dao động, thiếu baseline | n tối thiểu, fallback và UNKNOWN |
| Đưa NULL thành 0 | Thay phân phối và che completeness | Giữ NULL, phân loại MISSING_VALUE |
| Đưa giá trị âm invalid vào phân vị của đơn bán | Baseline sai nghĩa | Domain gate trước statistical check |
| Dùng `PERCENTILE_DISC` ở một job, `CONT` ở job khác | Ngưỡng và số flagged không tương thích | Phiên bản hóa phương pháp |
| Làm tròn fence trước khi phân loại | Sai các quan sát sát biên | So ngưỡng đầy đủ độ chính xác |
| Dùng `>=` thay `>` mà không ghi contract | Tăng false flag tại biên | Chốt quy tắc strict/non-strict |
| Không đo baseline coverage | Các nhóm UNKNOWN bị ẩn, tỷ lệ đẹp giả | Báo eligible/evaluated riêng |
| Không lưu `sample_n` và cohort | Không giải thích được threshold | Lưu metadata đầy đủ |
| IQR=0 thì đánh PASS mọi dòng | Bỏ sót trường hợp khác giá trị cố định | REVIEW_ZERO_IQR hoặc rule khác |
| Hard cap dữ liệu gốc tại upper fence | Làm mất accuracy và provenance | Giữ raw, transform riêng nếu cần |
| Chỉ nhìn tỷ lệ flagged chung | Lỗi nguồn nhỏ bị che bởi nguồn lớn | Breakdown theo source/cohort |
| Tính baseline cùng ngày rồi bỏ qua drift | Không phát hiện cả nhóm đổi đơn vị | Baseline lịch sử + monitoring drift |
| Dùng dữ liệu đến sau as-of để tái lập cảnh báo cũ | Look-ahead bias | Snapshot, commit/version |
| Tự tin rằng flagged rate = error rate | Không có ground truth | Review và đo alert precision |

## 21. Bài tập thực hành

Một hệ thống kiểm tra số lượng hàng trong đơn theo hai cohort khác nhau. Giá trị đã được làm sạch theo quy tắc \(\text{quantity}>0\), cùng đơn vị hàng, mỗi dòng đại diện **một đơn**. Dùng `PERCENTILE_CONT` và hệ số \(k=1{,}5\).

**Cohort A** gồm 11 giá trị đã sắp xếp:

\[
10,\ 12,\ 13,\ 14,\ 15,\ 16,\ 17,\ 18,\ 19,\ 20,\ 80.
\]

**Cohort B** gồm 9 giá trị:

\[
80,\ 85,\ 90,\ 95,\ 100,\ 105,\ 110,\ 115,\ 140.
\]

Câu hỏi:

1. Tính Q1, median, Q3 và IQR cho cohort A.
2. Tính lower/upper fence của A; giá trị 80 có bị gắn outlier không?
3. Tính Q1, median, Q3 và IQR cho cohort B.
4. Tính lower/upper fence của B; quan sát **140 đúng upper fence** có bị gắn outlier không?
5. Nếu thay 140 của B bằng **145**, các phân vị/nội suy có đổi không? Trạng thái của quan sát cuối là gì?
6. Vì sao không nên lấy tổng \([A\cup B]\) rồi dùng một fence duy nhất khi hai cohort khác quy mô nghiệp vụ?
7. Nếu thêm bản ghi thứ 12 của A có `quantity=NULL`, numerator và denominator của **eligibility coverage** là bao nhiêu?
8. Nếu cohort C chỉ có ba giá trị \([100,110,900]\), nên làm gì theo `n_{\min}=8` của ví dụ?
9. Nếu cohort D gồm mười giá trị đều bằng 100, IQR bằng bao nhiêu? Có nên tự kết luận không có bất thường không?
10. Nêu ba tình huống một giá trị vượt IQR nhưng vẫn **đúng nghiệp vụ**.
11. Một dashboard công bố 5% outlier, nhưng 30% các record không có baseline đủ mẫu. Vì sao cần thêm **evaluation coverage**?
12. Viết phác thảo truy vấn PostgreSQL chấm IQR theo `(channel,business_date)` và nêu tối thiểu tám metadata cần lưu để audit.

### 21.1. Đáp án gợi ý

**Câu 1–2: cohort A.** Với \(n=11\), vị trí Q1 là \(1+10(0{,}25)=3{,}5\), nội suy giữa 13 và 14 → **Q1=13,5**. Median ở vị trí 6 → **16**. Q3 ở vị trí \(8{,}5\), giữa 18 và 19 → **18,5**. IQR = **5**. Lower = \(13{,}5-1{,}5(5)=\boxed{6}\); upper = \(18{,}5+7{,}5=\boxed{26}\). **80 > 26**, nên là `IQR_OUTLIER`.

**Câu 3–4: cohort B.** \(n=9\): Q1=giá trị thứ 3 = **90**, median=giá trị thứ 5 = **100**, Q3=giá trị thứ 7 = **110**, IQR=**20**. Lower = **60**, upper = **140**. Theo quy tắc \(x>U\), **140 đúng upper fence không bị gắn cờ**.

**Câu 5.** Thay 140 bằng **145** không đổi các giá trị ở vị trí 3, 5, 7 của dãy 9 phần tử, nên Q1=90, median=100, Q3=110 và upper=140 **giữ nguyên**. Vì **145 > 140**, quan sát cuối trở thành `IQR_OUTLIER`.

**Câu 6.** Hai cohort có thể có thang giá/số lượng khác nhau; IQR chung mở rộng khoảng và che điểm lạ trong từng nhóm, như tình huống WEB/STORE ở bài chính.

**Câu 7.** Cohort A vẫn có **11 giá trị hợp lệ** trên **12 dòng đầu vào**, eligibility coverage = **11/12 ≈ 91,67%**. NULL không được thay bằng 0 để tính phân vị.

**Câu 8.** Cohort C có \(n=3<8\), nên outcome `UNKNOWN_INSUFFICIENT_BASELINE` theo contract ví dụ; cân nhắc baseline lịch sử cùng cohort, parent cohort có chứng cứ hoặc review. Không cố đánh PASS.

**Câu 9.** Cohort D có Q1=Q3=100 nên **IQR=0**. Cần `REVIEW_ZERO_IQR` hoặc business rule cố định có phê duyệt; không tự cho PASS tất cả hoặc tự cộng epsilon.

**Câu 10.** Ví dụ: khách hàng mua số lượng rất lớn hợp lệ; đơn có bộ sản phẩm cao cấp; đợt đặt hàng theo hợp đồng doanh nghiệp có giá trị vượt nhóm retail. Cần phân nhóm/thông tin nghiệp vụ để chứng minh.

**Câu 11.** 5% chỉ trên những dòng có thể chấm có thể che việc **30% record chưa được đánh giá**. Cần báo eligible và baseline evaluation coverage, nguyên nhân thiếu mẫu và phân phối theo source/cohort.

**Câu 12.** Ý tưởng:

~~~sql
WITH valid AS (
    SELECT channel, business_date, amount_vnd
    FROM orders
    WHERE amount_vnd IS NOT NULL AND amount_vnd > 0
),
q AS (
    SELECT channel, business_date, COUNT(*) AS n,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_vnd::DOUBLE PRECISION
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_vnd::DOUBLE PRECISION
        ) AS q3
    FROM valid
    GROUP BY channel, business_date
)
SELECT
    v.channel, v.business_date, v.amount_vnd,
    q.q1, q.q3,
    CASE
        WHEN q.n < 8 THEN 'UNKNOWN_INSUFFICIENT_BASELINE'
        WHEN q.q3 = q.q1 THEN 'REVIEW_ZERO_IQR'
        WHEN v.amount_vnd < q.q1 - 1.5*(q.q3-q.q1)
          OR v.amount_vnd > q.q3 + 1.5*(q.q3-q.q1)
            THEN 'IQR_OUTLIER'
        ELSE 'IN_RANGE'
    END AS result_code
FROM valid AS v
JOIN q USING (channel, business_date);
~~~

Đây là **phác thảo chỉ dành cho dòng hợp lệ**: để giám sát production, phải **LEFT JOIN lại toàn bộ input**, phân loại NULL/invalid, kiểm tra thời gian/snapshot và lưu đầy đủ outcome như mục 12, tránh làm biến mất các dòng chưa thể chấm.

Các metadata tối thiểu: `run_id`, `order_id`, `source_system`, `channel`, `business_date`, `amount_vnd`, `unit`, `sample_n`, `q1`, `median`, `q3`, `iqr`, `lower_fence`, `upper_fence`, `k`, `percentile_method`, `baseline_snapshot_id`, `rule_version`, `evaluated_at`, `result_code`, `review_status`, `evidence_ref`.

## 22. Checklist triển khai

- [ ] Đã xác định đúng **grain, đơn vị, cohort, business date và snapshot/as-of**.
- [ ] Đã lọc/ghi nhận **missing, invalid, sentinel, sai đơn vị** trước khi tính phân vị.
- [ ] Đã chốt phương pháp **PERCENTILE_CONT hay PERCENTILE_DISC** và kiểm thử nội suy.
- [ ] Đã công bố **Q1, median, Q3, IQR, k, lower/upper fence và so sánh biên**.
- [ ] Đã có chính sách **n tối thiểu, IQR=0, baseline fallback và UNKNOWN**.
- [ ] Đã kiểm tra **ngưỡng theo nhóm** thay vì tùy tiện trộn phân phối.
- [ ] Đã giám sát **anomaly rate lẫn evaluation coverage**.
- [ ] Đã có baseline lịch sử và kiểm soát **drift của median/phân vị** nếu giám sát online.
- [ ] Đã lưu **raw, baseline snapshot, rule version, as-of, finding và chứng cứ**.
- [ ] Đã kiểm thử **đơn sát biên, NULL, invalid, giá trị cực đoan, nhóm nhỏ, dữ liệu lệch mạnh**.
- [ ] Đã có quy trình **review, correction, backfill và kết quả có phiên bản**, không tự xóa/cap raw.
- [ ] Đã có owner, severity và hành động cụ thể cho **giá trị đáng nghi nhưng chưa xác minh**.

## 23. Ghi nhớ

- **Q1/P25 và Q3/P75** mô tả vùng giữa; **IQR = Q3 − Q1**.
- **Tukey fences** phổ biến là \([Q_1-1{,}5IQR,\ Q_3+1{,}5IQR]\); quan sát nằm **ngoài** khoảng mới bị gắn cờ theo rule này.
- Phải chốt **phương pháp phân vị**: `PERCENTILE_CONT` nội suy, `PERCENTILE_DISC` chọn giá trị đã quan sát.
- **Tách phân phối theo cohort phù hợp**: gộp WEB và STORE trong ví dụ làm mất cả hai outlier theo kênh.
- **NULL/invalid** không phải outlier thống kê; phải có **eligibility gate** và lưu outcome riêng.
- **IQR=0, ít mẫu, dữ liệu lệch/multi-modal và drift** cần cơ chế REVIEW/UNKNOWN hoặc baseline có chứng cứ.
- **Outlier là ứng viên điều tra, không phải kết luận sai dữ liệu**. Chỉ có ground truth hoặc chứng từ mới giúp xác minh accuracy.
- SQL/Java phải lưu **mẫu số, baseline, ngưỡng, thời điểm và phiên bản**, giữ nguyên giá trị gốc khi cần correction.

Trong **DATA_QUALITY**, phát hiện bất thường bằng phân vị và khoảng tứ phân vị giúp chuyển câu hỏi “giá trị này có lớn không?” thành câu hỏi có thể kiểm chứng: **“so với nhóm, cửa sổ và baseline nào, nó vượt ngưỡng nào và chứng cứ nghiệp vụ nói gì?”** Khi kiểm soát đúng phạm vi, độ phủ và vòng đời của finding, phương pháp IQR góp phần giám sát bất thường mà không đánh đổi **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của dữ liệu.
