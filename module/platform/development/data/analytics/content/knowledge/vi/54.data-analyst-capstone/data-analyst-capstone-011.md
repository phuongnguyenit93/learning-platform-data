# Dùng Python hoặc R để tách tác động của cơ cấu đơn và độ trễ hoàn tiền

Doanh thu trung bình mỗi đơn tăng trong quý này. Dashboard cho thấy đơn combo chiếm tỷ trọng lớn hơn, trong khi số tiền hoàn đã chi trả trong tháng lại thấp hơn. Nhóm kinh doanh muốn biết phần tăng doanh thu đến từ **thay đổi cơ cấu đơn**, từ **giá trị đơn trong từng nhóm**, hay chỉ do **tiền hoàn được chi trả chậm hơn**.

Đây là capstone của chương **Dự án tổng hợp Data Analyst**, thuộc dịch vụ **DATA_ANALYTICS**. Người học sẽ kết hợp phân rã chỉ số, phân tích cohort, survival analysis và đối soát tài chính bằng Python hoặc R để đưa ra kết luận có thể kiểm tra lại.

**Toàn bộ doanh nghiệp, kỳ báo cáo, đơn hàng, khoản hoàn, thời gian và số liệu trong bài là dữ liệu tổng hợp hư cấu phục vụ học tập.** Không dùng chúng như số liệu thật hoặc chuẩn kế toán áp dụng cho mọi doanh nghiệp.

## 1. Mục tiêu học tập và sản phẩm bàn giao

Sau dự án, bạn có thể:

1. Xác định metric, đơn vị phân tích, cohort và thời điểm chốt dữ liệu.
2. Phân biệt order volume, order mix, average order value (AOV) và within-category order value.
3. Phân rã chính xác thay đổi AOV thành **mix effect** và **within-group effect**.
4. Phân biệt refund incidence, refund amount, refund approval và refund payout latency.
5. Xử lý các khoản hoàn chưa chi trả tại ngày trích xuất mà không xem chúng là không tồn tại.
6. Dùng Kaplan–Meier và Cox model để phân tích thời gian từ duyệt hoàn đến chi trả, có xét right censoring.
7. Đối soát doanh thu theo order cohort với dòng tiền hoàn theo payout date.
8. Dùng SQL để tạo dataset có grain đúng, Python/R để tính toán và kiểm tra độ nhạy.
9. Nêu rõ giả định, giới hạn và rủi ro khi diễn giải thay đổi theo thời gian.
10. Viết executive memo phân biệt tăng trưởng kinh doanh thật với thay đổi do cơ cấu hoặc thời điểm ghi nhận.

Sản phẩm bàn giao gồm: data dictionary, cohort definition, quality checks, bảng mix decomposition, bảng refund incidence/amount, survival curve, reconciliation theo ngày đặt đơn/ngày duyệt hoàn/ngày chi trả, sensitivity analysis và decision memo.

## 2. Bối cảnh và câu hỏi phân tích

Giả sử một nền tảng dịch vụ đặt chỗ theo dõi hai cohort đơn hàng:

- **Kỳ A:** cohort đơn hàng của quý trước.
- **Kỳ B:** cohort đơn hàng của quý hiện tại.
- Mỗi kỳ có 1.000 đơn hợp lệ trong ví dụ.
- Loại đơn gồm **đơn lẻ** và **đơn combo**.
- Giá trị đơn là net merchandise value sau discount, trước refund, không gồm thuế thu hộ.
- Refund được phân tích sau khi yêu cầu hoàn đã được duyệt hợp lệ.

Câu hỏi chính:

> Mức thay đổi AOV và doanh thu giữa hai kỳ đến từ việc tỷ trọng đơn lẻ/combo thay đổi hay do giá trị trong từng loại đơn thay đổi? Đồng thời, số refund payout thấp hơn trong kỳ B phản ánh tỷ lệ hoàn thấp hơn hay chỉ là thời gian xử lý/chi trả dài hơn?

### 2.1. Hai hiện tượng phải tách riêng

**Cơ cấu đơn** là thành phần của tập đơn: tỷ trọng đơn lẻ và đơn combo. Cơ cấu thay đổi có thể làm AOV toàn kỳ thay đổi ngay cả khi giá trị trung bình trong từng loại đơn không đổi.

**Độ trễ hoàn tiền** là thời gian từ mốc bắt đầu được định nghĩa (ở đây là thời điểm refund được duyệt) đến lúc tiền thực sự được chi trả. Payout chậm làm thay đổi cash flow và số refund đã chi ở một ngày chốt; nó không tự chứng minh khách yêu cầu hoàn ít hơn hoặc doanh thu kinh tế cao hơn.

Không gộp hai hiện tượng thành một “revenue uplift”. Cần tính riêng:

1. Order volume.
2. Order mix.
3. Order value trong từng loại.
4. Refund incidence và approved refund amount.
5. Refund payout latency.
6. Net revenue/contribution theo quy tắc ghi nhận đã được Finance xác nhận.

## 3. Data contract và đơn vị phân tích

Trước khi truy vấn, xác định grain:

| Dataset | Grain | Khóa chính/đơn vị |
| --- | --- | --- |
| Orders | Một dòng mỗi đơn hàng | `order_id` |
| Order lines | Một dòng mỗi dòng sản phẩm/dịch vụ | `order_line_id` |
| Refund requests | Một dòng mỗi yêu cầu hoàn | `refund_id` |
| Refund events | Một dòng mỗi sự kiện trạng thái | `refund_event_id` |
| Customer mapping | Một dòng mỗi identity mapping hợp lệ | `customer_id` / mapping version |

Không join trực tiếp orders với refund events nhiều dòng rồi `SUM(order_value)` nếu chưa aggregate về đúng grain; một đơn có nhiều refund event sẽ nhân bản doanh thu.

### 3.1. Data dictionary tối thiểu

| Field | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| `order_id` | Mã đơn | Duy nhất trong bảng orders |
| `customer_id` | Khách đặt đơn | Có thể pseudonymize |
| `order_date` | Ngày đặt đơn | Timezone nhất quán |
| `cohort_period` | Kỳ A hoặc B | Gán theo order_date |
| `order_type` | Đơn lẻ hoặc combo | Nhãn đầy đủ, không NULL |
| `order_value_pre_refund` | Giá trị đơn sau discount, trước refund | Currency thống nhất |
| `order_status` | Trạng thái đơn | Phân biệt hoàn tất/hủy |
| `refund_id` | Mã yêu cầu hoàn | Duy nhất |
| `refund_approved_at` | Thời điểm duyệt hoàn | Không trước thời điểm tạo yêu cầu |
| `refund_amount_approved` | Số tiền hoàn được duyệt | Không âm, cùng currency |
| `refund_paid_at` | Thời điểm tiền hoàn đã chi trả | Có thể NULL nếu chưa trả |
| `refund_reason` | Lý do hoàn | Nhóm mã ổn định |
| `snapshot_at` | Thời điểm trích xuất | Dùng xác định censoring |

Với dữ liệu có partial payout, cần thêm thời điểm khách gửi yêu cầu hoàn, tổng số tiền đã settled tại snapshot và timestamp khi tổng payout lần đầu đạt đủ approved amount. Trong các ví dụ survival Python/R, trường refund_paid_at được hiểu là **thời điểm đã trả đủ** sau khi aggregate payout events; query SQL dùng tên fully_paid_at cho cùng ý nghĩa. Không dùng timestamp của lần chuyển tiền đầu tiên nếu vẫn còn số dư phải hoàn.

### 3.2. Định nghĩa metric trước khi xem kết quả

- **Order count:** số `order_id` hợp lệ trong cohort.
- **Order mix:** số đơn trong từng `order_type` chia tổng số đơn cohort.
- **AOV:** tổng `order_value_pre_refund` chia số đơn hợp lệ.
- **Refund incidence:** số đơn có ít nhất một refund được duyệt chia số đơn đủ điều kiện.
- **Approved refund amount:** tổng số tiền hoàn đã duyệt, gắn với order/refund.
- **Payout latency:** số ngày từ `refund_approved_at` đến `refund_paid_at`.
- **Payout event:** 1 nếu đã trả; 0 nếu chưa trả tại snapshot (right-censored).
- **Outstanding approved refund:** số tiền đã duyệt nhưng chưa trả tại snapshot.

Refund incidence dùng **đơn hàng** làm denominator; payout latency dùng **refund đã duyệt** làm population. Hai metric có mẫu số khác nhau.

## 4. Dữ liệu tổng hợp về cơ cấu đơn

Hai kỳ đều có 1.000 đơn hợp lệ:

| Kỳ | Loại đơn | Số đơn | Tỷ trọng | Giá trị trung bình/đơn | Tổng giá trị |
| --- | --- | ---: | ---: | ---: | ---: |
| A | Đơn lẻ | 700 | 70% | 100 USD | 70.000 USD |
| A | Đơn combo | 300 | 30% | 200 USD | 60.000 USD |
| **A** | **Tổng** | **1.000** | **100%** | **130 USD AOV** | **130.000 USD** |
| B | Đơn lẻ | 400 | 40% | 110 USD | 44.000 USD |
| B | Đơn combo | 600 | 60% | 190 USD | 114.000 USD |
| **B** | **Tổng** | **1.000** | **100%** | **158 USD AOV** | **158.000 USD** |

Tổng doanh thu trước refund tăng 28.000 USD, tương ứng AOV tăng 28 USD. Nhưng giá trị đơn lẻ chỉ tăng 10 USD, còn giá trị đơn combo giảm 10 USD. Tỷ trọng combo tăng mạnh từ 30% lên 60%, vì vậy không thể nói toàn bộ AOV tăng là do mỗi khách chi nhiều hơn.

### 4.1. Phân rã AOV

Gọi \(w_{kt}\) là tỷ trọng loại đơn \(k\) trong kỳ \(t\), và \(\mu_{kt}\) là giá trị trung bình của loại đơn \(k\) trong kỳ \(t\).

\[
AOV_t=\sum_k w_{kt}\mu_{kt}
\]

Thay số:

\[
AOV_A=0.70(100)+0.30(200)=130
\]

\[
AOV_B=0.40(110)+0.60(190)=158
\]

\[
\Delta AOV=158-130=\boxed{+28\text{ USD/đơn}}
\]

### 4.2. Decomposition đối xứng (Kitagawa/Shapley)

Để kết quả không phụ thuộc vào việc chọn kỳ A hay kỳ B làm baseline, dùng phân rã đối xứng:

\[
\text{Mix effect}=
\sum_k(w_{kB}-w_{kA})
\frac{\mu_{kA}+\mu_{kB}}{2}
\]

\[
\text{Within effect}=
\sum_k(\mu_{kB}-\mu_{kA})
\frac{w_{kA}+w_{kB}}{2}
\]

Tổng hai thành phần bằng chính xác chênh lệch AOV:

\[
\Delta AOV=\text{Mix effect}+\text{Within effect}
\]

Tính theo từng loại:

| Loại đơn | Mix effect | Within effect |
| --- | ---: | ---: |
| Đơn lẻ | \((0.40-0.70)\times(100+110)/2=-31.5\) USD | \((110-100)\times(0.70+0.40)/2=+5.5\) USD |
| Đơn combo | \((0.60-0.30)\times(200+190)/2=+58.5\) USD | \((190-200)\times(0.30+0.60)/2=-4.5\) USD |
| **Tổng** | **+27.0 USD** | **+1.0 USD** |

Vậy AOV tăng 28 USD/đơn gồm:

- **+27 USD/đơn do mix:** tỷ trọng combo có giá trị cao hơn tăng lên.
- **+1 USD/đơn do within-type value:** hiệu ứng ròng của giá trị trung bình trong mỗi loại đơn.

Với 1.000 đơn ở mỗi kỳ, phần tăng tổng giá trị tương ứng **27.000 USD do mix** và **1.000 USD do within-type value**. Đây là decomposition mô tả thay đổi giữa hai kỳ, không tự chứng minh thay đổi mix là nguyên nhân nhân quả do một chiến dịch hay chính sách cụ thể.

## 5. Khi số lượng đơn giữa hai kỳ khác nhau

Case chính có cùng 1.000 đơn để cô lập tác động AOV. Trong dữ liệu thật, tổng doanh thu còn phụ thuộc order volume:

\[
Revenue_t=N_t\times AOV_t
\]

Một decomposition đối xứng giữa volume và AOV:

\[
\text{Volume effect}=
(N_B-N_A)\frac{AOV_A+AOV_B}{2}
\]

\[
\text{AOV effect}=
(AOV_B-AOV_A)\frac{N_A+N_B}{2}
\]

Tổng hai phần bằng \(N_BAOV_B-N_AAOV_A\). Sau đó có thể phân rã AOV effect thành mix và within effect theo mục 4.2, nhưng cần công bố quy tắc phân bổ tương tác giữa các yếu tố. Không gán toàn bộ revenue change cho order mix khi số đơn cũng thay đổi.

### 5.1. Tại sao dùng decomposition đối xứng?

Nếu thay đổi từ A sang B được tính bằng cách giữ giá trị A làm baseline, kết quả mix effect có thể khác nếu đảo chiều B sang A. Decomposition đối xứng lấy trung bình hai thứ tự, chia tương tác một cách nhất quán và đảm bảo:

\[
\text{Mix effect}+\text{Within effect}=\Delta AOV
\]

Đây là quy ước phân rã mô tả. Nó không tạo ra một causal effect của việc “ép” khách mua combo; để ước lượng nhân quả cần thử nghiệm hoặc thiết kế phù hợp.

### 5.2. Simpson's paradox và mix shift

Một metric tổng hợp có thể tăng/giảm dù metric trong từng phân nhóm thay đổi theo hướng ngược lại, vì tỷ trọng nhóm thay đổi. Ví dụ đơn combo có AOV cao hơn đơn lẻ; nếu tỷ trọng combo tăng, AOV tổng tăng ngay cả khi AOV trong combo giảm.

Vì vậy hãy báo đồng thời:

- AOV toàn bộ.
- AOV theo order type.
- Tỷ trọng từng order type.
- Mix effect và within effect.

Không dùng một con số AOV tổng để kết luận giá trị đơn của từng nhóm khách đã cải thiện.

## 6. Dữ liệu tổng hợp về hoàn tiền

Giả sử mỗi cohort có 1.000 đơn và **100 refund được duyệt**, trung bình 80 USD mỗi refund:

| Metric | Kỳ A | Kỳ B |
| --- | ---: | ---: |
| Số đơn đủ điều kiện | 1.000 | 1.000 |
| Refund được duyệt | 100 | 100 |
| Refund incidence | 10% | 10% |
| Approved amount | 8.000 USD | 8.000 USD |
| Approved amount / đơn | 8 USD | 8 USD |
| Refund đã chi trong 7 ngày từ duyệt | 80 (80%) | 35 (35%) |
| Refund đã chi trong 30 ngày từ duyệt | 95 (95%) | 60 (60%) |
| Số refund chưa chi ở ngày 30 | 5 | 40 |
| Approved amount chưa chi ở ngày 30 | 400 USD | 3.200 USD |
| Median thời gian duyệt → chi trả | 3 ngày | 12 ngày |

Tỷ lệ refund được duyệt và tổng approved amount giống nhau trong hai kỳ. Khác biệt nổi bật nằm ở **thời gian payout**:

- Kỳ A đã trả 7.600 USD trong 30 ngày, còn 400 USD chờ trả.
- Kỳ B đã trả 4.800 USD trong 30 ngày, còn 3.200 USD chờ trả.
- Kỳ B có 2.800 USD ít được chi ra hơn tại ngày chốt; số tiền này vẫn nằm trong approved-but-unpaid balance.

Đây là case được cố ý xây dựng để tách latency khỏi refund incidence/amount. Trong dữ liệu thật, tỷ lệ hoàn, giá trị hoàn, lý do hoàn và loại đơn có thể cùng thay đổi; phải kiểm tra từng thành phần.

### 6.1. Ba metric không được đánh đồng

| Metric | Đo lường | Không trả lời trực tiếp |
| --- | --- | --- |
| Refund incidence | Xác suất một đơn có refund được duyệt | Refund được trả nhanh hay chậm |
| Approved refund amount | Số tiền obligation/hoàn đã được duyệt | Tiền đã ra khỏi tài khoản chưa |
| Payout latency | Thời gian từ duyệt đến chi trả | Tỷ lệ khách yêu cầu hoàn |

Nếu số refund payout trong tháng giảm, chưa thể kết luận refund incidence giảm. Có thể refund đang ở trạng thái pending hoặc ngân hàng/payment provider xử lý chậm.

## 7. Đối soát order cohort với refund payout

Đây là điểm quan trọng nhất của capstone: **order date, refund approval date và refund paid date là ba mốc khác nhau**.

### 7.1. Bảng theo order cohort

Nếu gắn approved refunds trở lại order cohort và xét đủ toàn bộ số tiền được duyệt:

| Cohort | Order value trước refund | Approved refunds | Giá trị sau approved refunds |
| --- | ---: | ---: | ---: |
| A | 130.000 USD | 8.000 USD | 122.000 USD |
| B | 158.000 USD | 8.000 USD | 150.000 USD |
| **B−A** | **+28.000 USD** | **0 USD** | **+28.000 USD** |

Đây là phép đối soát phân tích theo cohort với giả định các approved refunds gắn vào đơn của cohort và toàn bộ obligation đã được xác định. Việc ghi nhận kế toán chính thức phải tuân thủ policy của Finance/Accounting, gồm thời điểm ghi nhận refund liability hoặc refund provision.

### 7.2. Bảng theo cash payout date tại ngày chốt 30 ngày

Một dashboard đơn giản trừ refund khi tiền thực sự chi trả có thể hiển thị:

| Cohort | Order value trước refund | Refund cash đã trả đến ngày 30 | Cash-adjusted amount hiển thị |
| --- | ---: | ---: | ---: |
| A | 130.000 USD | 7.600 USD | 122.400 USD |
| B | 158.000 USD | 4.800 USD | 153.200 USD |
| **B−A** | **+28.000 USD** | **−2.800 USD** | **+30.800 USD** |

Mức tăng 30.800 USD trong góc nhìn này lớn hơn mức tăng 28.000 USD khi trừ toàn bộ approved refunds. Chênh lệch **2.800 USD** chính là phần tiền refund của cohort B chưa được chi trả nhiều hơn cohort A tại cutoff.

Không gọi 2.800 USD này là doanh thu tăng thêm hoặc lợi nhuận tăng thêm. Đây là chênh lệch thời điểm dòng tiền hoàn tại ngày snapshot. Nếu dùng payout date để trừ vào revenue cohort mà không theo dõi outstanding obligation, dashboard sẽ tạo ảo giác hiệu quả tốt hơn.

### 7.3. Dòng tiền và ghi nhận doanh thu là hai góc nhìn

- **Cash view:** tiền hoàn thực tế rời khỏi tài khoản vào ngày payout.
- **Order/cohort view:** gắn refund với đơn gốc để hiểu economics của đơn hàng.
- **Accounting view:** thời điểm ghi nhận refund liability/contra-revenue theo policy áp dụng, không mặc định là ngày payout hoặc ngày duyệt trong mọi tình huống.

Analyst cần trình bày cả ba khi cần, nhưng phải để Finance owner xác nhận quy tắc accounting. Một khoản hoàn đã duyệt nhưng chưa chi có thể vẫn là nghĩa vụ phải trả; cash chưa ra khỏi tài khoản không có nghĩa doanh nghiệp được giữ khoản doanh thu đó.

### 7.4. Reconciliation identity

Để đối soát:

1. Mỗi refund có `refund_id` duy nhất.
2. Mỗi refund gắn đúng `order_id`.
3. Refund event được deduplicate theo trạng thái cuối hoặc event type cần phân tích.
4. Một refund chỉ được cộng một lần vào approved amount và paid amount.
5. Partial refunds và nhiều lần payout được tổng hợp theo refund/order trước khi join.
6. Outstanding amount = approved amount − paid amount (sau khi xử lý reversal/failed payout đúng cách).
7. Không gán refund vào cohort của ngày payout nếu câu hỏi là economics của order cohort.

## 8. Phân tích payout latency với right censoring

Nếu chỉ tính trung bình số ngày của các refund **đã được trả**, các refund chậm nhất chưa trả sẽ bị loại khỏi mẫu. Điều này thường làm thời gian payout có vẻ ngắn hơn thực tế, đặc biệt ở cohort mới.

Hãy định nghĩa:

- **Time origin:** `refund_approved_at`.
- **Event:** refund đã được chi trả đầy đủ thành công.
- **Duration:** số ngày từ duyệt đến khi chi trả đầy đủ, hoặc đến snapshot nếu chưa trả.
- **Event indicator:** 1 nếu event xảy ra trong thời gian quan sát; 0 nếu chưa xảy ra (right-censored).
- **Administrative horizon:** 30 ngày trong bảng tổng hợp minh họa.

Với refund chưa được trả tại ngày 30, ta biết thời gian hoàn tất **ít nhất là 30 ngày**, nhưng không biết chính xác sẽ là ngày 31, 45 hay không bao giờ. Không được gán duration bằng 0 hoặc bỏ các dòng này.

### 8.1. Kaplan–Meier estimator

Kaplan–Meier ước lượng xác suất một refund **chưa được trả** sau thời điểm \(t\):

\[
\widehat S(t)=
\prod_{t_i\le t}\left(1-\frac{d_i}{n_i}\right)
\]

Trong đó:

- \(t_i\): thời điểm có payout event.
- \(d_i\): số refund hoàn tất payout tại \(t_i\).
- \(n_i\): số refund còn đang được theo dõi ngay trước \(t_i\).

Xác suất payout tích lũy đến ngày \(t\):

\[
\widehat F(t)=1-\widehat S(t)
\]

Do đó, payout probability trong 30 ngày có thể đọc từ \(1-\widehat S(30)\). Với bảng tổng hợp minh họa và follow-up đủ 30 ngày, tỷ lệ payout quan sát là 95% ở A và 60% ở B.

### 8.2. Median time-to-payout

Median payout time là thời điểm \(\widehat S(t)\le0.5\), nếu đường survival đạt ngưỡng này. Bảng minh họa cho median 3 ngày ở A và 12 ngày ở B.

Nếu ít hơn một nửa refund được chi trả trong thời gian theo dõi, median có thể **chưa đạt được**. Không thay bằng mean của các refund đã trả; hãy báo “not reached” và theo dõi thêm.

### 8.3. Điều kiện của Kaplan–Meier

- Censoring phải không mang thông tin về thời điểm event, ít nhất có điều kiện trên các biến đã đưa vào mô hình.
- Các refund độc lập; nếu nhiều refund cùng khách/order/provider/merchant có phụ thuộc, cần phương pháp phù hợp với clustering.
- Event và censoring time được đo đúng.
- Cùng định nghĩa time origin và event giữa các cohort.
- Mỗi refund chỉ có một duration/event record sau khi aggregate partial payout đúng quy tắc.

Nếu refund pending lâu hơn vì nhóm lý do cụ thể (ví dụ xác minh bổ sung), censoring có thể không độc lập. Hãy đưa biến liên quan vào mô hình, phân tầng hoặc cân nhắc phương pháp competing risks/multi-state nếu trạng thái khác có thể kết thúc quy trình.

### 8.4. Log-rank test và Cox model

Log-rank test so sánh đường time-to-payout giữa các cohort, nhưng không điều chỉnh nhiều covariates. Cox proportional hazards model có thể ước lượng hazard ratio:

\[
h(t\mid X)=h_0(t)\exp(\beta_1\mathrm{PeriodB}+\beta_2X_2+\cdots)
\]

Nếu hazard ratio của Period B nhỏ hơn 1, tại mỗi thời điểm B có hazard hoàn tất payout thấp hơn A, có điều kiện trên covariates và giả định proportional hazards. Điều này thường tương ứng với payout chậm hơn; không diễn giải HR là tỷ lệ thời gian hay phần trăm refund incidence.

Kiểm tra proportional hazards (ví dụ Schoenfeld residuals). Nếu giả định không phù hợp, cân nhắc stratified Cox, time-varying effects hoặc accelerated failure time model; chọn theo câu hỏi và data-generating process.

## 9. Tách refund incidence, severity và latency

Trong dữ liệu thật, ba thành phần có thể cùng thay đổi. Nên phân tích theo cấu trúc nhiều bước:

### 9.1. Bước 1 — Refund incidence

Ở cấp đơn:

\[
P(\mathrm{approved\ refund}=1\mid order\ eligible)
\]

Có thể dùng tỷ lệ theo cohort/order type, logistic regression hoặc binomial model. Nếu một đơn có nhiều refund request, định nghĩa rõ đơn có **ít nhất một refund được duyệt** hay số yêu cầu hoàn; không đếm một đơn nhiều lần trong denominator order incidence.

### 9.2. Bước 2 — Refund severity

Trong các refund được duyệt, đo:

- Approved refund amount.
- Approved amount / original order value.
- Refund amount theo order type, reason, product và payment method.
- Tỷ lệ partial refund và full refund.

Số tiền hoàn có thể bị giới hạn bởi order value, lệch phải hoặc có nhiều zero nếu lấy toàn bộ đơn. Chọn mô hình phù hợp (ví dụ two-part model hoặc Gamma/lognormal cho positive amount) thay vì mặc định OLS trên mọi trường hợp.

### 9.3. Bước 3 — Payout latency

Chỉ trong population refund được duyệt, dùng survival analysis cho thời gian duyệt → chi trả. Đưa `order_type`, `refund_reason`, `refund_amount_approved`, `payment_method`, `provider` và thời điểm/ca vận hành vào diagnostics hoặc mô hình khi có lý do.

### 9.4. Vì sao phải tách?

Nếu số payout giảm, có ít nhất bốn giải thích khác nhau:

1. Ít đơn hơn hoặc denominator nhỏ hơn.
2. Tỷ lệ yêu cầu/duyệt hoàn thấp hơn.
3. Số tiền hoàn mỗi case nhỏ hơn.
4. Thời gian xử lý hoặc chi trả dài hơn, khiến nhiều khoản còn pending tại snapshot.

Chỉ phân tích số payout theo ngày không phân biệt được bốn trường hợp. Dùng order cohort và refund cohort cùng với event timeline để xác định thành phần nào thay đổi.

## 10. Python: decomposition cơ cấu đơn

Ví dụ dùng pandas. DataFrame tổng hợp theo `period` và `order_type`; giá trị là mean trước refund và số đơn trong mỗi nhóm.

~~~python
import numpy as np
import pandas as pd

summary = pd.DataFrame([
    {"period": "A", "order_type": "single", "orders": 700, "mean_value": 100.0},
    {"period": "A", "order_type": "bundle", "orders": 300, "mean_value": 200.0},
    {"period": "B", "order_type": "single", "orders": 400, "mean_value": 110.0},
    {"period": "B", "order_type": "bundle", "orders": 600, "mean_value": 190.0},
])

assert summary.groupby("period")["orders"].sum().to_dict() == {
    "A": 1000, "B": 1000
}
assert not summary.duplicated(["period", "order_type"]).any()

summary["weight"] = (
    summary["orders"]
    / summary.groupby("period")["orders"].transform("sum")
)

w = summary.pivot(index="order_type", columns="period", values="weight")
mu = summary.pivot(index="order_type", columns="period", values="mean_value")

mix_by_type = (w["B"] - w["A"]) * (mu["A"] + mu["B"]) / 2
within_by_type = (mu["B"] - mu["A"]) * (w["A"] + w["B"]) / 2

aov_a = (w["A"] * mu["A"]).sum()
aov_b = (w["B"] * mu["B"]).sum()
mix_effect = mix_by_type.sum()
within_effect = within_by_type.sum()

print("AOV A:", aov_a)
print("AOV B:", aov_b)
print("AOV change:", aov_b - aov_a)
print("Mix effect:", mix_effect)
print("Within effect:", within_effect)
print(pd.DataFrame({
    "mix_effect": mix_by_type,
    "within_effect": within_by_type,
}))

assert np.isclose(aov_a, 130.0)
assert np.isclose(aov_b, 158.0)
assert np.isclose(mix_effect, 27.0)
assert np.isclose(within_effect, 1.0)
assert np.isclose(
    mix_effect + within_effect,
    aov_b - aov_a,
)
~~~

Kết quả mong đợi: AOV A = 130 USD; AOV B = 158 USD; mix effect = +27 USD; within effect = +1 USD. Các giá trị này tái lập bảng decomposition ở mục 4.

### 10.1. Bootstrap để ước lượng độ bất định

Bảng tổng hợp chỉ đủ tính point estimate. Muốn CI, cần order-level records. Có thể bootstrap **đơn vị độc lập** trong từng cohort, tính lại weights, group means và hai effect mỗi lần lặp.

~~~python
def decompose_orders(orders):
    grouped = (
        orders.groupby(["period", "order_type"])
        .agg(
            n=("order_id", "nunique"),
            mean_value=("order_value_pre_refund", "mean"),
        )
        .reset_index()
    )
    grouped["weight"] = (
        grouped["n"]
        / grouped.groupby("period")["n"].transform("sum")
    )
    w = grouped.pivot(
        index="order_type", columns="period", values="weight"
    )
    mu = grouped.pivot(
        index="order_type", columns="period", values="mean_value"
    )
    mix = ((w["B"] - w["A"]) * (mu["A"] + mu["B"]) / 2).sum()
    within = ((mu["B"] - mu["A"]) * (w["A"] + w["B"]) / 2).sum()
    return mix, within

# Bootstrap outline: resample customer IDs within each period if a customer
# can place multiple orders; otherwise resample order IDs within each period.
# Recompute the full decomposition in every replicate.
~~~

Nếu một khách có nhiều đơn, không resample từng order như độc lập. Resample customer clusters (hoặc unit randomization thực tế), giữ mọi đơn của khách cùng nhau. Nếu order type nào vắng hoàn toàn trong một bootstrap replicate, cần thiết kế bootstrap/stratification phù hợp và báo giới hạn thay vì âm thầm bỏ replicate.

## 11. Python: Kaplan–Meier cho refund payout

Giả sử có một DataFrame `refunds` với một dòng mỗi refund đã được duyệt, gồm:

- `refund_id`, `period` (A/B), `order_type`.
- `refund_approved_at`, `refund_paid_at` (NULL nếu chưa trả).
- `snapshot_at` (thời điểm trích xuất chung).
- `refund_amount_approved`.

Nếu một refund được trả thành nhiều đợt, cần aggregate các payout events để tìm thời điểm **đã trả đủ approved amount** trước khi tạo survival dataset. Không xem payout đầu tiên là event hoàn tất nếu khách vẫn còn tiền được hoàn.

~~~python
import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter
from lifelines.statistics import logrank_test

refunds = refunds.copy()
for col in ["refund_approved_at", "refund_paid_at", "snapshot_at"]:
    refunds[col] = pd.to_datetime(refunds[col], utc=True)

assert refunds["refund_id"].is_unique
assert refunds["refund_approved_at"].notna().all()
assert refunds["snapshot_at"].notna().all()
assert (refunds["refund_amount_approved"] >= 0).all()
assert (
    refunds["snapshot_at"] >= refunds["refund_approved_at"]
).all()

followup_days = (
    refunds["snapshot_at"] - refunds["refund_approved_at"]
).dt.total_seconds() / 86400
paid_days = (
    refunds["refund_paid_at"] - refunds["refund_approved_at"]
).dt.total_seconds() / 86400
assert (paid_days.dropna() >= 0).all()

# Chỉ so sánh payout probability 30 ngày khi mỗi refund đã có
# ít nhất 30 ngày quan sát (mature follow-up).
refunds = refunds.loc[followup_days >= 30].copy()
followup_days = followup_days.loc[refunds.index]
paid_days = paid_days.loc[refunds.index]

event_30d = (
    refunds["refund_paid_at"].notna()
    & refunds["refund_paid_at"].le(refunds["snapshot_at"])
    & paid_days.le(30)
)
refunds["duration_days"] = np.where(event_30d, paid_days, 30.0)
refunds["paid_event"] = event_30d.astype(int)

km_by_period = {}
for period in ["A", "B"]:
    part = refunds.loc[refunds["period"] == period]
    kmf = KaplanMeierFitter()
    kmf.fit(
        durations=part["duration_days"],
        event_observed=part["paid_event"],
        label=f"Period {period}",
    )
    km_by_period[period] = kmf
    survival_30d = float(kmf.predict(30))
    print({
        "period": period,
        "n_refunds": len(part),
        "payout_probability_30d": 1 - survival_30d,
        "median_payout_days": kmf.median_survival_time_,
    })

a = refunds.loc[refunds["period"] == "A"]
b = refunds.loc[refunds["period"] == "B"]
lr = logrank_test(
    a["duration_days"],
    b["duration_days"],
    event_observed_A=a["paid_event"],
    event_observed_B=b["paid_event"],
)
print("Log-rank test:", lr.summary)
~~~

Đối với bảng tổng hợp, payout probability 30 ngày quan sát là 95% và 60%; median lần lượt là 3 và 12 ngày. Mã trên cần dữ liệu refund-level để tính đường KM và log-rank; không thể tái tạo toàn bộ đường survival chỉ từ hai tỷ lệ gộp.

### 11.1. Cox model điều chỉnh order mix

Nếu latency khác theo loại đơn, lý do hoàn hoặc payment provider, so sánh thô hai cohort có thể phản ánh thay đổi composition của refund population. Có thể điều chỉnh covariates đo trước hoặc tại thời điểm duyệt:

~~~python
from lifelines import CoxPHFitter

cox_data = refunds[
    [
        "duration_days",
        "paid_event",
        "period",
        "order_type",
        "refund_amount_approved",
    ]
].copy()
cox_data["period_B"] = (cox_data["period"] == "B").astype(int)
cox_data["order_type_bundle"] = (
    cox_data["order_type"] == "bundle"
).astype(int)
cox_data = cox_data.drop(
    columns=["period", "order_type"]
)

cox = CoxPHFitter()
cox.fit(
    cox_data,
    duration_col="duration_days",
    event_col="paid_event",
)
print(cox.summary)
cox.check_assumptions(cox_data, p_value_threshold=0.05)
~~~

Đọc hazard ratio của `period_B` cùng CI và proportional hazards diagnostics. HR < 1 gợi ý hazard payout thấp hơn ở B tại cùng thời điểm, có điều kiện trên covariates. Không đưa biến phát sinh sau khi payout hoàn tất vào mô hình như covariate nền.

## 12. R: Kaplan–Meier, log-rank và Cox model

Dùng package `survival`. DataFrame `refunds` đã có một dòng mỗi refund và các cột timestamp đã chuyển thành POSIXct:

- `refund_approved_at`
- `refund_paid_at`
- `snapshot_at`
- `period`, `order_type`, `refund_amount_approved`

~~~r
library(survival)

refunds$followup_days <- as.numeric(
  difftime(
    refunds$snapshot_at,
    refunds$refund_approved_at,
    units = "days"
  )
)
refunds$paid_days <- as.numeric(
  difftime(
    refunds$refund_paid_at,
    refunds$refund_approved_at,
    units = "days"
  )
)

stopifnot(
  !anyDuplicated(refunds$refund_id),
  all(refunds$followup_days >= 0),
  all(refunds$paid_days[!is.na(refunds$paid_days)] >= 0),
  all(refunds$refund_amount_approved >= 0)
)

# Chỉ giữ refund có ít nhất 30 ngày follow-up.
refunds30 <- subset(refunds, followup_days >= 30)
refunds30$paid_event <- as.integer(
  !is.na(refunds30$refund_paid_at) &
    refunds30$paid_days <= 30 &
    refunds30$refund_paid_at <= refunds30$snapshot_at
)
refunds30$duration_days <- ifelse(
  refunds30$paid_event == 1,
  refunds30$paid_days,
  30
)

km <- survfit(
  Surv(duration_days, paid_event) ~ period,
  data = refunds30
)
print(summary(km, times = 30))
plot(
  km,
  xlab = "Days since refund approval",
  ylab = "Probability refund is not yet fully paid",
  mark.time = TRUE
)

logrank <- survdiff(
  Surv(duration_days, paid_event) ~ period,
  data = refunds30
)
print(logrank)

cox <- coxph(
  Surv(duration_days, paid_event) ~
    period + order_type + refund_amount_approved,
  data = refunds30
)
print(summary(cox))
print(cox.zph(cox))
~~~

`Surv(duration_days, paid_event)` đánh dấu 1 là payout event và 0 là right-censored. Nếu refund chưa được trả, duration là số ngày đã theo dõi (tối đa 30 trong phân tích này), không phải số ngày bằng 0.

Nếu thời điểm snapshot không đủ 30 ngày cho tất cả refund, không lọc/đặt duration 30 một cách tùy tiện. Dùng đúng thời gian follow-up quan sát thực tế; Kaplan–Meier có thể xử lý right censoring khi giả định censoring phù hợp. Chỉ đọc survival probability tại ngày 30 nếu còn đủ risk set và follow-up hỗ trợ ước lượng đó.

## 13. SQL: tạo cohort summary và survival input

### 13.1. Order mix theo cohort

Query PostgreSQL giả định bảng `orders` có một dòng mỗi đơn hợp lệ:

~~~sql
SELECT
  cohort_period,
  order_type,
  COUNT(DISTINCT order_id) AS order_count,
  AVG(order_value_pre_refund) AS mean_order_value,
  SUM(order_value_pre_refund) AS total_order_value
FROM orders
WHERE order_status = 'completed'
  AND cohort_period IN ('A', 'B')
GROUP BY cohort_period, order_type
ORDER BY cohort_period, order_type;
~~~

Từ kết quả này tính weights và group means trong Python/R. Không join refund events trước khi tính AOV; nếu một order có nhiều refund events, phép join sẽ làm tăng số dòng và nhân bản order value.

### 13.2. Refund incidence theo order cohort

Aggregate refund về một dòng mỗi order trước khi join:

~~~sql
WITH approved_by_order AS (
  SELECT
    order_id,
    COUNT(DISTINCT refund_id) AS approved_refund_count,
    SUM(refund_amount_approved) AS approved_amount
  FROM refunds
  WHERE approved_at IS NOT NULL
    AND refund_status IN ('approved', 'paid', 'partially_paid')
  GROUP BY order_id
)
SELECT
  o.cohort_period,
  COUNT(*) AS eligible_orders,
  COUNT(*) FILTER (
    WHERE r.approved_refund_count > 0
  ) AS orders_with_approved_refund,
  COUNT(*) FILTER (
    WHERE r.approved_refund_count > 0
  )::numeric / NULLIF(COUNT(*), 0) AS refund_incidence,
  COALESCE(SUM(r.approved_amount), 0) AS approved_refund_amount
FROM orders AS o
LEFT JOIN approved_by_order AS r
  ON o.order_id = r.order_id
WHERE o.order_status = 'completed'
GROUP BY o.cohort_period
ORDER BY o.cohort_period;
~~~

Ví dụ status trong query phải được map theo state machine thật. Không tự giả định tên trạng thái trong production giống ví dụ; cần xác định refund approved, rejected, cancelled, reversed và paid bằng data contract.

### 13.3. Tạo duration và event cho survival

Giả sử bảng `refund_facts` đã được aggregate về một dòng mỗi refund, có `refund_approved_at` và `fully_paid_at` (thời điểm đã trả đủ số tiền duyệt). Truy vấn dưới đây chỉ giữ refund có đủ 30 ngày follow-up tính đến snapshot truyền vào tham số `$1`:

~~~sql
WITH params AS (
  SELECT $1::timestamptz AS snapshot_at
)
SELECT
  r.refund_id,
  r.order_id,
  r.cohort_period,
  r.order_type,
  r.refund_amount_approved,
  CASE
    WHEN r.fully_paid_at IS NOT NULL
      AND r.fully_paid_at <= p.snapshot_at
      AND r.fully_paid_at <=
          r.refund_approved_at + INTERVAL '30 days'
    THEN EXTRACT(
      EPOCH FROM (r.fully_paid_at - r.refund_approved_at)
    ) / 86400.0
    ELSE 30.0
  END AS duration_days,
  CASE
    WHEN r.fully_paid_at IS NOT NULL
      AND r.fully_paid_at <= p.snapshot_at
      AND r.fully_paid_at <=
          r.refund_approved_at + INTERVAL '30 days'
    THEN 1
    ELSE 0
  END AS paid_event
FROM refund_facts AS r
CROSS JOIN params AS p
WHERE r.refund_approved_at <=
      p.snapshot_at - INTERVAL '30 days';
~~~

Điều kiện matured follow-up giúp các refund có cùng cơ hội quan sát 30 ngày. Nếu muốn dùng toàn bộ refund với thời gian follow-up khác nhau, bỏ điều kiện maturity và tính duration đúng đến snapshot; khi đó phải đánh giá giả định censoring và risk set ở các mốc thời gian.

### 13.4. Reconcile approved, paid và outstanding

~~~sql
SELECT
  cohort_period,
  COUNT(DISTINCT refund_id) AS approved_refunds,
  SUM(refund_amount_approved) AS approved_amount,
  SUM(refund_amount_paid) AS paid_amount,
  SUM(refund_amount_approved - refund_amount_paid)
    AS outstanding_amount
FROM refund_facts
GROUP BY cohort_period
ORDER BY cohort_period;
~~~

Chỉ dùng công thức approved − paid khi reversal, failed payout, chargeback hoặc điều chỉnh đã được xử lý đúng. Nếu một refund có nhiều partial payout, `refund_amount_paid` phải là tổng tiền thực sự đã settled, không phải tổng mọi payment attempts.

## 14. R: phân rã AOV theo cơ cấu đơn

Base R có thể tính cùng decomposition:

~~~r
orders_summary <- data.frame(
  period = c("A", "A", "B", "B"),
  order_type = c("single", "bundle", "single", "bundle"),
  orders = c(700, 300, 400, 600),
  mean_value = c(100, 200, 110, 190)
)

orders_summary$weight <- ave(
  orders_summary$orders,
  orders_summary$period,
  FUN = function(x) x / sum(x)
)

w <- reshape(
  orders_summary[, c("order_type", "period", "weight")],
  idvar = "order_type",
  timevar = "period",
  direction = "wide"
)
mu <- reshape(
  orders_summary[, c("order_type", "period", "mean_value")],
  idvar = "order_type",
  timevar = "period",
  direction = "wide"
)

mix_by_type <- (
  (w$weight.B - w$weight.A)
  * (mu$mean_value.A + mu$mean_value.B) / 2
)
within_by_type <- (
  (mu$mean_value.B - mu$mean_value.A)
  * (w$weight.A + w$weight.B) / 2
)

aov_a <- sum(w$weight.A * mu$mean_value.A)
aov_b <- sum(w$weight.B * mu$mean_value.B)
mix_effect <- sum(mix_by_type)
within_effect <- sum(within_by_type)

print(data.frame(
  order_type = w$order_type,
  mix_effect = mix_by_type,
  within_effect = within_by_type
))
print(c(
  AOV_A = aov_a,
  AOV_B = aov_b,
  AOV_change = aov_b - aov_a,
  mix_effect = mix_effect,
  within_effect = within_effect
))

stopifnot(
  isTRUE(all.equal(aov_a, 130)),
  isTRUE(all.equal(aov_b, 158)),
  isTRUE(all.equal(mix_effect, 27)),
  isTRUE(all.equal(within_effect, 1)),
  isTRUE(all.equal(mix_effect + within_effect, aov_b - aov_a))
)
~~~

Khi triển khai, nên dùng `merge()` với kiểm tra cardinality hoặc `dplyr::left_join(..., relationship = "one-to-one")`/`"many-to-one"` phù hợp. `reshape()` ở đây chỉ dùng cho bảng tổng hợp nhỏ, không thay thế việc xác minh key và grain của dữ liệu nguồn.

## 15. Analysis plan cho capstone

Trước khi đọc kết quả, ghi lại kế hoạch:

| Thành phần | Kế hoạch |
| --- | --- |
| Population | Đơn hoàn tất, đủ điều kiện, đặt trong hai cohort A/B |
| Unit cho order mix | Một order duy nhất |
| Primary order metric | AOV trước refund, net discount, ex-tax |
| Order decomposition | Symmetric mix/within decomposition |
| Refund incidence unit | Một order; ít nhất một refund được duyệt |
| Refund severity unit | Refund được duyệt; amount và amount/order |
| Latency population | Refund đã duyệt, một dòng mỗi refund |
| Time origin/event | Approved timestamp → fully paid timestamp |
| Censoring | Chưa trả đủ tại snapshot; right-censored |
| Primary latency summary | Payout probability 30 ngày và KM median nếu đạt |
| Adjustments | Order type, refund reason, amount, payment provider/method |
| Reconciliation | Order cohort, approval date, payout date |
| Sensitivity | Censoring horizon, partial payouts, order-type standardization |
| Deliverable | Decomposition table, KM/Cox, financial reconciliation, decision memo |

### 15.1. Chuẩn hóa cơ cấu refund

Nếu cohort B có tỷ trọng refund combo nhiều hơn A và refund combo thường mất nhiều thời gian hơn, median latency toàn cohort có thể tăng dù thời gian xử lý trong từng order type không đổi. Đây là một dạng composition effect khác.

Có thể báo:

- KM curve theo order type.
- Cox model điều chỉnh order type và các biến phù hợp.
- Payout probability chuẩn hóa theo một bộ trọng số order type cố định.

Không điều chỉnh bằng biến hậu nghiệm phát sinh sau khi refund đã được duyệt/chi trả nếu biến đó nằm trên causal pathway hoặc bị outcome ảnh hưởng.

### 15.2. Tách request-to-approval và approval-to-payout

Tổng thời gian khách chờ hoàn:

\[
T_{total}=T_{request\to approval}+T_{approval\to payout}
\]

Nếu khách phàn nàn hoàn tiền chậm, chỉ đo approval-to-payout có thể bỏ sót thời gian đội hỗ trợ xác minh trước khi duyệt. Nên đo hai đoạn riêng và tổng thời gian request-to-paid; xác định event/competing status rõ cho mỗi đoạn.

## 16. Kiểm tra độ nhạy và các giới hạn suy luận

### 16.1. Độ nhạy của order mix decomposition

Thử các định nghĩa order type khác nhau chỉ khi chúng có ý nghĩa nghiệp vụ và được xác định độc lập với kết quả:

- Đơn lẻ / combo.
- Nhóm sản phẩm hoặc dịch vụ.
- Kích thước basket.
- Kênh bán hoặc vùng địa lý.

Nếu phân nhóm quá chi tiết, một số category có rất ít đơn hoặc chỉ xuất hiện trong một kỳ. Khi đó group means không ổn định hoặc không xác định ở kỳ còn lại. Có thể gộp theo taxonomy ổn định đã định trước hoặc báo riêng nhóm mới/biến mất; không điền mean bằng 0.

### 16.2. Customer/order dependence

Nếu một khách có nhiều đơn, các đơn không nhất thiết độc lập. Để bootstrap CI, hãy resample ở cấp customer nếu customer là cluster phù hợp. Nếu đơn được randomize theo household/merchant/region, dùng đúng unit đó.

Nếu cohort A và B là hai thời kỳ nối tiếp của cùng khách, có thể có repeated customers; hãy báo overlap và xem phân tích paired/repeated measures hoặc cluster-robust inference phù hợp. Không coi hai kỳ là hai mẫu độc lập nếu dữ liệu có cấu trúc lặp.

### 16.3. Censoring có thể mang thông tin

Kaplan–Meier giả định censoring không liên quan đến thời gian event, ít nhất sau khi điều kiện hóa trên covariates. Nếu các refund khó xử lý có xu hướng vừa chậm vừa bị mất theo dõi do hệ thống/provider, censoring có thể informative. Cần:

- Theo dõi lý do pending/censoring.
- So sánh follow-up và missingness theo period/provider/reason.
- Điều chỉnh covariates hợp lý hoặc dùng phương pháp sensitivity cho informative censoring.
- Báo số còn at risk ở mỗi mốc; không chỉ vẽ đường KM.

### 16.4. Competing events

Refund bị hủy, khách rút yêu cầu, ngân hàng từ chối payout hoặc refund bị đảo ngược có thể là competing event, không phải đơn thuần là “chưa trả”. Nếu các trạng thái này kết thúc khả năng payout theo quy trình, cân nhắc competing-risks analysis hoặc multi-state model. Định nghĩa event tùy câu hỏi: “được chi trả đầy đủ”, “bị từ chối” hay “yêu cầu đóng”.

### 16.5. Không biến mô tả thành causal claim

Phân rã AOV cho biết thay đổi đến từ mix hay within-type arithmetic. So sánh hai cohort theo thời gian không tự xác định điều gì đã gây ra mix shift. Có thể có thay đổi giá, campaign, assortment, mùa vụ, chính sách bundle hoặc traffic.

Tương tự, cohort B có payout latency dài hơn không tự chứng minh đội vận hành chậm đi do một thay đổi quy trình. Cần kiểm tra provider, refund reason, order type, staffing, ngày trong tuần, holiday và policy changes; thiết kế trước–sau có đối chứng nếu muốn ước lượng tác động của một can thiệp.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gọi toàn bộ AOV change là tăng giá trị trong từng đơn | Bỏ qua mix shift | Decompose mix/within |
| Bỏ qua order volume | Gán nhầm revenue change | Phân rã volume và AOV riêng |
| Dùng taxonomy khác nhau giữa hai kỳ | So sánh không cùng nhóm | Chuẩn hóa order type |
| Join orders với nhiều refund events trước khi tính AOV | Nhân bản order value | Aggregate đúng grain trước join |
| Dùng raw refund payout count làm refund rate | Bỏ qua denominator | Tính approved refund incidence trên eligible orders |
| Chỉ xem refund đã trả | Bỏ các case pending lâu | Dùng right-censored survival data |
| Gán pending refund thành 0 ngày | Sai duration | Censor tại snapshot/follow-up |
| Loại refund chưa trả khỏi latency analysis | Bias về phía payout nhanh | Kaplan–Meier/Cox |
| Dùng payout date để gán refund vào order cohort | Lệch kỳ economics | Giữ cả order date và payout date |
| Gọi cash paid ít hơn là revenue tăng | Nhầm timing với economics | Reconcile outstanding obligations |
| Mặc định refund approval date là ngày kế toán ghi nhận | Sai policy | Finance xác nhận accounting treatment |
| Coi payout đầu tiên là trả đủ | Đánh giá thấp latency/obligation | Dùng fully-paid event hoặc multi-state |
| Không phân biệt refund incidence, amount và latency | Không biết thành phần nào đổi | Phân tích ba bước |
| So median thô khi order type mix khác nhau | Composition bias | Stratify/adjust/standardize |
| Dùng Cox mà không kiểm tra PH | HR có thể gây hiểu lầm | Kiểm tra Schoenfeld; cân nhắc mô hình khác |
| Coi mọi refund là độc lập | SE quá nhỏ | Cluster theo customer/order/provider nếu cần |
| Coi phân rã là causal effect | Kết luận nguyên nhân không có căn cứ | Dùng design causal khi cần |
| Cộng LTV chưa kiểm chứng để giải thích doanh thu | Forecast bị trình bày như actual | Báo riêng actual và forecast |

## 18. Sensitivity analysis và kiểm tra đối soát

Một capstone tốt nên trình bày tối thiểu ba góc nhìn:

### 18.1. Cohort-aligned economics

Gắn approved refunds vào order cohort, dùng policy đã thống nhất để tính net order economics. Case tổng hợp:

| Kỳ | AOV trước refund | Approved refund / order | Giá trị sau approved refunds / order |
| --- | ---: | ---: | ---: |
| A | 130 USD | 8 USD | 122 USD |
| B | 158 USD | 8 USD | 150 USD |

Nếu chỉ xét cohort-aligned approved amount, chênh lệch vẫn +28 USD/order. Mix decomposition của AOV trước refund vẫn là +27 mix và +1 within. Muốn decomposition **sau refund**, phải có refund amount/order-level hoặc category-level; không áp cùng tỷ lệ 8 USD/order cho từng order type nếu dữ liệu không chứng minh phân bổ đồng đều.

### 18.2. Cash-flow view

| Kỳ | Approved amount | Paid by day 30 | Outstanding by day 30 |
| --- | ---: | ---: | ---: |
| A | 8.000 USD | 7.600 USD | 400 USD |
| B | 8.000 USD | 4.800 USD | 3.200 USD |

Kỳ B giữ lại nhiều hơn 2.800 USD tiền mặt tại cutoff do payout chậm hơn, nhưng đồng thời có outstanding approved refunds cao hơn 2.800 USD. Không trình bày phần này như lợi nhuận tăng thêm.

### 18.3. Phân tích theo order type và refund reason

Tách refund incidence, approved amount và payout latency theo:

- Đơn lẻ/combo.
- Refund reason.
- Payment provider/method.
- Region và day-of-week.
- Partial/full refund.
- Amount band.

Nếu cohort B có nhiều refund do provider X, median latency toàn cohort có thể tăng do provider X vốn xử lý chậm. Báo crude difference và adjusted/standardized result cùng lúc; nói rõ mục tiêu của adjustment.

### 18.4. Kiểm tra reconciliation identity

Với mỗi cohort và snapshot:

\[
Outstanding=Approved-Paid-ValidReversals
\]

Đẳng thức phải dùng cùng currency, cùng refund IDs và cùng trạng thái settled. Nếu không khớp, tìm:

- Payout event trùng.
- Refund bị sửa/đổi amount sau duyệt.
- Failed payout hoặc reversal.
- Partial payout.
- FX conversion.
- Refund không gắn được order.

Không ép phần chênh lệch vào một dòng “other” nếu chưa truy ra nguyên nhân.

## 19. Từ phân tích đến khuyến nghị

Từ case tổng hợp, có thể viết kết luận theo thứ tự:

1. AOV tăng 28 USD/order; 27 USD đến từ thay đổi tỷ trọng combo, 1 USD từ thay đổi giá trị trong từng order type.
2. Hai cohort có cùng số đơn trong ví dụ; vì vậy revenue trước refund tăng 28.000 USD cũng bằng 1.000 × 28 USD AOV difference.
3. Refund incidence đều 10% và approved amount đều 8.000 USD; số tiền hoàn được duyệt không giảm ở B.
4. Payout trong 30 ngày giảm từ 95% xuống 60%, median payout tăng từ 3 lên 12 ngày.
5. Outstanding approved amount tại cutoff tăng từ 400 lên 3.200 USD; chênh 2.800 USD giải thích khác biệt giữa cash-paid view và cohort-aligned view.
6. Không thể kết luận B có refund ít hơn hoặc doanh thu kế toán cao hơn chỉ từ số tiền đã chi trả.

### 19.1. Decision memo mẫu

> **Kết luận:** AOV tăng từ 130 USD ở cohort A lên 158 USD ở cohort B. Phân rã đối xứng cho thấy 27 USD/order đến từ việc tỷ trọng đơn combo tăng từ 30% lên 60%, trong khi thay đổi giá trị trong từng loại đơn đóng góp ròng 1 USD/order. Refund incidence và tổng approved refund amount đều giữ ở 10% và 8.000 USD mỗi cohort. Tuy nhiên, tỷ lệ payout trong 30 ngày giảm từ 95% xuống 60%, median thời gian từ duyệt đến chi trả tăng từ 3 lên 12 ngày. Vì vậy, số refund cash đã trả tại cutoff thấp hơn 2.800 USD ở B, nhưng outstanding approved refunds cao hơn đúng 2.800 USD. Không nên coi chênh lệch cash timing là doanh thu hay lợi nhuận tăng thêm; cần theo dõi liability và xác nhận thời điểm ghi nhận với Finance. Bước tiếp theo là kiểm tra latency theo order type, refund reason và payment provider, đồng thời đối soát từng refund ID với payout events.

### 19.2. Khuyến nghị hành động

- **Product/Commercial:** theo dõi tỷ trọng combo, margin theo loại đơn và khả năng khách mua thêm vì giá trị thật hay vì discount.
- **Operations:** theo dõi payout probability 7/30 ngày, median/percentile latency và số refund đang at risk.
- **Payments:** phân rã theo provider/method, failed payout và partial payout.
- **Finance:** thống nhất approved, paid, outstanding và accounting recognition policy.
- **Analytics:** duy trì cohort view, snapshot version, survival curves và decomposition theo taxonomy ổn định.

## 20. Cấu trúc bàn giao capstone

Thư mục dự án hoặc notebook nên có:

1. `README` nội bộ của dự án với câu hỏi, owner, thời gian và snapshot.
2. Data dictionary và grain của từng bảng.
3. Query trích order cohort và refund facts.
4. Data quality report: duplicate, missingness, currency, timestamp và reconciliation.
5. Order mix/AOV decomposition table.
6. Refund incidence và approved amount table.
7. Refund payout survival dataset, KM curve, risk table và model diagnostics.
8. Cash-flow và order-cohort reconciliation.
9. Sensitivity analysis và assumptions.
10. Executive memo với giới hạn và hành động.

Không đưa thông tin định danh khách hàng, số tài khoản hoặc dữ liệu thanh toán nhạy cảm vào notebook chia sẻ. Dùng ID giả/pseudonymous và chỉ giữ trường cần thiết.

## 21. Bài tập capstone

**Quy ước:** Bài 1–10 dùng dữ liệu tổng hợp ở mục 4 và 6–7. Bài 11–15 kiểm tra survival/censoring. Bài 16–18 là tình huống độc lập về data engineering và báo cáo. Không cộng dữ liệu giữa các câu hỏi nếu đề bài nói rõ là tình huống riêng.

### Bài 1 — Tính AOV

Tính AOV của kỳ A và kỳ B từ tổng order value và order count. Mức thay đổi AOV là bao nhiêu?

### Bài 2 — Tỷ trọng order type

Tính tỷ trọng đơn lẻ và đơn combo ở mỗi kỳ. Nhóm nào thay đổi nhiều nhất theo điểm phần trăm?

### Bài 3 — Mix effect

Tính mix effect của đơn lẻ và đơn combo theo công thức đối xứng. Tổng mix effect là bao nhiêu USD/order?

### Bài 4 — Within effect

Tính within effect theo từng loại đơn. Tổng within effect là bao nhiêu?

### Bài 5 — Đối soát decomposition

Chứng minh mix effect cộng within effect bằng chênh lệch AOV. Diễn giải phần nào đóng góp lớn hơn.

### Bài 6 — Tình huống độc lập: order volume khác nhau

Nếu kỳ A có 800 đơn, AOV 130 USD; kỳ B có 1.000 đơn, AOV 158 USD, hãy tính volume effect, AOV effect và tổng revenue change bằng decomposition đối xứng.

### Bài 7 — Refund incidence

Mỗi kỳ có 100 refund được duyệt trên 1.000 đơn. Tính refund incidence. Có thể kết luận payout trong 30 ngày giảm là do refund incidence giảm không?

### Bài 8 — Approved amount

Mỗi refund được duyệt trung bình 80 USD. Tính approved refund amount mỗi kỳ và approved amount trên mỗi đơn.

### Bài 9 — Payout cash và outstanding

Tính tiền đã trả và số tiền approved nhưng chưa trả tại ngày 30 cho mỗi kỳ. Chênh lệch outstanding là bao nhiêu?

### Bài 10 — Reconciliation

Tính cash-adjusted amount hiển thị ở ngày 30 và cohort-aligned amount sau toàn bộ approved refunds cho A/B. Vì sao hai cách nhìn cho chênh lệch khác nhau?

### Bài 11 — Survival data

Một refund được duyệt ngày 1/4, snapshot ngày 1/5, chưa trả. Xác định duration và event indicator trong phân tích 30 ngày.

### Bài 12 — Refund được trả sau cutoff

Refund được duyệt ngày 1/4 và trả đủ ngày 5/5; snapshot ngày 10/5. Trong phân tích payout 30 ngày, event và duration là gì?

### Bài 13 — Payout probability

Nếu Kaplan–Meier ước lượng \(\widehat S(30)=0.40\) cho cohort B, payout probability đến ngày 30 là bao nhiêu? Diễn giải.

### Bài 14 — Cox hazard ratio

Một Cox model cho HR của Period B bằng 0,70 so với A, giả định proportional hazards phù hợp. Diễn giải HR và nêu hai điều không thể kết luận từ nó.

### Bài 15 — Competing event

Một refund đã duyệt nhưng sau đó bị hủy theo yêu cầu khách, không còn khả năng payout. Có nên đánh dấu đơn giản là right-censored không? Nêu cách xem xét.

### Bài 16 — Tình huống độc lập: join làm nhân bản doanh thu

Một order trị giá 100 USD có ba refund event rows. Nếu join order với refund events rồi tính `SUM(order_value)` mà không aggregate, query sẽ báo bao nhiêu USD cho order đó? Cách sửa?

### Bài 17 — Bootstrap unit

Một khách có 5 đơn trong cùng kỳ. Vì sao resample 5 order rows độc lập có thể làm CI quá hẹp? Nên resample ở cấp nào?

### Bài 18 — Decision memo

Viết 6–9 câu cho lãnh đạo, giải thích AOV tăng do mix/within, refund incidence, payout latency, outstanding amount và bước tiếp theo. Không gọi cash timing là revenue/profit uplift.

## 22. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở lời giải đầy đủ 18 bài</summary>

**Bài 1:** Kỳ A: \(130{,}000/1{,}000=130\) USD/order. Kỳ B: \(158{,}000/1{,}000=158\) USD/order. AOV tăng \(\boxed{28\text{ USD/order}}\).

**Bài 2:** Kỳ A: single 70%, bundle 30%. Kỳ B: single 40%, bundle 60%. Tỷ trọng single giảm 30 pp; bundle tăng 30 pp.

**Bài 3:** Single: \((0.40-0.70)\times(100+110)/2=-31.5\) USD. Bundle: \((0.60-0.30)\times(200+190)/2=+58.5\) USD. Tổng mix effect \(=-31.5+58.5=\boxed{+27\text{ USD/order}}\).

**Bài 4:** Single: \((110-100)\times(0.70+0.40)/2=+5.5\) USD. Bundle: \((190-200)\times(0.30+0.60)/2=-4.5\) USD. Tổng within effect \(=+1.0\) USD/order.

**Bài 5:** \(27+1=28\) USD/order, bằng \(158-130\). Phần mix đóng góp 27 USD, lớn hơn nhiều phần within ròng 1 USD. Đây là phân rã mô tả, không phải bằng chứng nhân quả cho nguyên nhân khách mua combo.

**Bài 6:** Volume effect \(=(1{,}000-800)\times(130+158)/2=200\times144=28{,}800\) USD. AOV effect \(=(158-130)\times(800+1{,}000)/2=28\times900=25{,}200\) USD. Tổng \(=54{,}000\) USD; kiểm tra \(158{,}000-104{,}000=54{,}000\). Không gán toàn bộ thay đổi cho AOV hoặc mix.

**Bài 7:** Refund incidence \(100/1{,}000=\boxed{10\%}\) ở cả hai kỳ. Không thể kết luận incidence giảm; dữ liệu cho thấy số được duyệt và incidence bằng nhau, trong khi payout timing khác.

**Bài 8:** Approved amount \(100\times80=8{,}000\) USD mỗi kỳ. Approved amount/order \(8{,}000/1{,}000=\boxed{8\text{ USD}}\).

**Bài 9:** A trả \(95\times80=7{,}600\) USD; outstanding \(5\times80=400\) USD. B trả \(60\times80=4{,}800\) USD; outstanding \(40\times80=3{,}200\) USD. Outstanding B cao hơn \(3{,}200-400=\boxed{2{,}800\text{ USD}}\).

**Bài 10:** Cash-adjusted A \(130{,}000-7{,}600=122{,}400\) USD; B \(158{,}000-4{,}800=153{,}200\) USD; chênh \(+30{,}800\) USD. Cohort-aligned sau toàn bộ approved refunds: A \(130{,}000-8{,}000=122{,}000\), B \(158{,}000-8{,}000=150{,}000\), chênh \(+28{,}000\) USD. Khác biệt 2.800 USD do B chưa chi trả nhiều hơn tại cutoff; đây là cash timing/outstanding obligation, không phải lợi nhuận.

**Bài 11:** Duration = 30 ngày (đủ follow-up đến snapshot); event indicator = 0, right-censored vì chưa trả. Không gán duration 0.

**Bài 12:** Refund trả ngày 5/5, sau mốc 30 ngày kể từ 1/4. Với 30-day horizon, event = 0 và duration = 30 ngày (administratively censored tại ngày 30), dù tại snapshot ngày 10/5 đã trả sau horizon.

**Bài 13:** Payout probability \(=1-\widehat S(30)=1-0.40=\boxed{60\%}\). Tức KM ước lượng 60% refund đã hoàn tất payout đến ngày 30, theo giả định censoring phù hợp.

**Bài 14:** HR 0,70 nghĩa hazard hoàn tất payout tức thời ở B thấp hơn khoảng 30% so với A tại cùng thời điểm, có điều kiện trên covariates và PH assumption. Không kết luận thời gian payout dài hơn đúng 30%, cũng không kết luận refund incidence hoặc approved amount thấp hơn.

**Bài 15:** Nếu hủy là trạng thái hấp thụ khiến refund không còn có thể được trả, đây có thể là competing event chứ không phải censoring độc lập. Cần định nghĩa estimand (xác suất payout trước khi hủy hay time-to-payout trong số còn đủ điều kiện), rồi cân nhắc competing-risks/multi-state analysis.

**Bài 16:** Query sai báo \(3\times100=\boxed{300\text{ USD}}\) cho một order vì order value bị lặp trên ba refund event rows. Aggregate refund events về một dòng mỗi order/refund hoặc tính AOV từ bảng orders trước khi join.

**Bài 17:** Năm đơn của một khách có thể tương quan theo nhu cầu, giá trị chi tiêu và hành vi. Resample từng dòng giả định independence và thường đánh giá thấp uncertainty. Resample customer cluster (hoặc unit randomization phù hợp), giữ cả năm đơn cùng nhau.

**Bài 18:** Ví dụ memo: “AOV tăng từ 130 USD lên 158 USD mỗi đơn. Phân rã đối xứng cho thấy 27 USD/order đến từ tỷ trọng combo tăng, còn thay đổi giá trị trong từng loại đóng góp ròng 1 USD/order. Refund incidence vẫn 10% và approved amount vẫn 8.000 USD ở mỗi cohort. Tuy nhiên, payout trong 30 ngày giảm từ 95% xuống 60% và median payout tăng từ 3 lên 12 ngày. Outstanding approved refunds tăng từ 400 lên 3.200 USD ở B, tức tăng 2.800 USD tại cutoff. Vì vậy không thể xem số tiền hoàn chưa chi là doanh thu hoặc lợi nhuận tăng thêm. Cần đối soát refund ID, phân tích latency theo order type/provider và xác nhận accounting treatment với Finance. Báo cáo tiếp theo nên trình bày riêng cohort economics, cash flow và refund survival.”

</details>

## 23. Checklist trước khi bàn giao

- [ ] Business question và quyết định cần hỗ trợ được ghi rõ.
- [ ] Cohort A/B được xác định bằng order date và snapshot.
- [ ] Grain của orders, order lines, refunds và refund events được ghi rõ.
- [ ] Order IDs và refund IDs được kiểm tra duy nhất ở bảng đúng grain.
- [ ] Order type taxonomy nhất quán giữa hai kỳ.
- [ ] Order value được định nghĩa trước refund, net discount và currency.
- [ ] Order volume được tách khỏi AOV.
- [ ] Order mix và within-group value được phân rã.
- [ ] Mix effect + within effect khớp tổng AOV change.
- [ ] Phân rã được mô tả là descriptive, không tự gọi là causal.
- [ ] Refund incidence có denominator là eligible orders.
- [ ] Approved refund amount tách khỏi paid amount.
- [ ] Partial refunds và multiple payouts được aggregate đúng.
- [ ] Payout latency có time origin và event definition.
- [ ] Refund chưa trả được đánh dấu right-censored, không bị drop.
- [ ] Follow-up window/snapshot được ghi rõ.
- [ ] Kaplan–Meier có risk set và censoring assumptions.
- [ ] Median payout có thể “not reached”; không ép thành mean paid-only.
- [ ] Cox proportional hazards được kiểm tra nếu sử dụng.
- [ ] Competing events được xem xét.
- [ ] Refund latency được stratify/adjust theo order type/provider/reason khi phù hợp.
- [ ] Order date, approval date và payout date không bị trộn.
- [ ] Cash-flow view tách khỏi accounting view.
- [ ] Outstanding = approved − paid − valid reversals được đối soát.
- [ ] Không join one-to-many làm nhân bản order revenue.
- [ ] Currency, timezone, refund/discount/tax policy nhất quán.
- [ ] Bootstrap theo đúng customer/order/cluster unit.
- [ ] CI không được suy ra từ bảng summary thiếu variance.
- [ ] Python/R/SQL snippets có thể tái lập trên schema đã mô tả.
- [ ] Finance owner xác nhận policy ghi nhận refund.
- [ ] Báo cáo nêu giới hạn và bước tiếp theo.
- [ ] Không xuất PII hoặc dữ liệu thanh toán nhạy cảm.

## 24. Kết luận

Một capstone tốt không gộp cơ cấu đơn và độ trễ hoàn tiền thành một lời giải thích duy nhất cho biến động doanh thu. Hãy đi theo chuỗi:

~~~mermaid
flowchart TD
  A[Define cohort, metric and snapshot] --> B[Validate order and refund grain]
  B --> C[Decompose order volume, mix and within value]
  C --> D[Measure refund incidence and approved amount]
  D --> E[Build payout duration and censoring data]
  E --> F[Kaplan-Meier / Cox and latency diagnostics]
  F --> G[Reconcile cohort economics and cash payout]
  G --> H[Decision memo with assumptions and actions]
~~~

### 24.1. Các kết quả cần nhớ trong case tổng hợp

| Chỉ số | Kỳ A | Kỳ B | Kết quả |
| --- | ---: | ---: | --- |
| Order count | 1.000 | 1.000 | Không đổi |
| AOV trước refund | 130 USD | 158 USD | +28 USD/order |
| Mix effect trong thay đổi AOV | — | — | +27 USD/order |
| Within-type effect trong thay đổi AOV | — | — | +1 USD/order |
| Approved refunds | 100 | 100 | Không đổi |
| Refund incidence | 10% | 10% | Không đổi |
| Approved refund amount | 8.000 USD | 8.000 USD | Không đổi |
| Payout trong 30 ngày | 95% | 60% | −35 pp |
| Median approval-to-payout | 3 ngày | 12 ngày | +9 ngày |
| Outstanding approved amount tại ngày 30 | 400 USD | 3.200 USD | +2.800 USD |

### 24.2. Bốn nguyên tắc khi kết luận

**1. Tách volume, mix và within-group value.** AOV tổng có thể thay đổi chỉ vì thành phần order type thay đổi.

**2. Tách incidence, amount và latency của refund.** Số payout thấp hơn có thể chỉ do tiền đang chờ chi trả.

**3. Giữ đúng cohort và mốc thời gian.** Order date, approval date và payout date trả lời những câu hỏi khác nhau.

**4. Giữ uncertainty và policy trong báo cáo.** Censoring, clustering, accounting recognition và data grain đều ảnh hưởng đến cách diễn giải.

Với dịch vụ **DATA_ANALYTICS**, giá trị của capstone nằm ở việc giải thích rõ điều gì đã thay đổi, phần nào chỉ là cơ cấu hoặc thời điểm, phần nào là thay đổi kinh tế thực sự và dữ liệu nào còn cần thu thập trước khi ra quyết định.

