# Phân tích độ nhạy với ngoại lệ và các quy tắc loại dữ liệu

## 1. Vì sao một kết luận A/B test có thể đổi khi bỏ vài dòng?

Trong **DATA_ANALYTICS**, mục tiêu của việc phân tích kết quả A/B test không chỉ là trả lời “nhánh B cao hơn A bao nhiêu?” mà còn phải trả lời **“kết luận đó có đứng vững khi kiểm tra chất lượng dữ liệu và những lựa chọn phân tích hợp lý hay không?”**

Hãy tưởng tượng một thử nghiệm giao diện đặt thuê. Doanh thu trung bình trên người dùng được gán B có vẻ tăng mạnh. Kiểm tra sâu hơn cho thấy một người trong B có đơn hàng rất lớn. Nếu đó là một giao dịch **hợp lệ**, loại người ấy chỉ vì làm kết quả “quá cao” có thể làm sai câu hỏi kinh doanh. Nhưng nếu con số lớn là do **ghi trùng sự kiện thanh toán hoặc sai đơn vị tiền**, giữ nguyên dữ liệu sai cũng có thể khiến doanh nghiệp đưa quyết định không có căn cứ.

**Phân tích độ nhạy (sensitivity analysis)** là việc lặp lại phép ước lượng với các **quy tắc xử lý dữ liệu và định nghĩa chỉ số được công bố rõ**, rồi xem độ lớn hiệu ứng, dấu hiệu ứng, độ bất định và khuyến nghị có thay đổi hay không.

Hai đối tượng cần xem riêng:

1. **Ngoại lệ/outlier:** giá trị bất thường ở biến kết quả (doanh thu, số giao dịch, thời gian xử lý) hoặc biến đầu vào. Ngoại lệ có thể là giao dịch thật, lỗi đo, hoặc dấu hiệu cơ chế riêng.
2. **Quy tắc loại dữ liệu/exclusion rule:** quyết định ai hoặc bản ghi nào đủ điều kiện vào **mẫu số và mẫu phân tích**. Một quy tắc tưởng như kỹ thuật có thể làm mất tính ngẫu nhiên nếu dựa trên hành vi xảy ra **sau khi treatment được gán**.

**Nguyên tắc trung tâm:** làm sạch **sự thật được đo sai** khác với **đổi estimand vì không thích giá trị lớn**. Không thể dùng kết quả của nhiều phương án rồi chỉ công bố phương án có p-value hoặc uplift thuận lợi nhất.

Sau bài học, bạn có thể:

- Chốt estimand, cohort, đơn vị randomization và cách đo outcome trước khi phân tích.
- Phân biệt outlier hợp lệ, lỗi đo đã xác minh và trường hợp còn nghi vấn.
- Kiểm tra tác động của **một điểm cực đoan**, các ngưỡng winsorization/capping, trimming và quy tắc loại user.
- Nhận ra **post-treatment selection**, mất outcome, event duplication và rủi ro làm thay đổi mẫu số.
- So sánh kết quả theo **assignment/ITT** với các phân tích nhạy cảm mà không gán nhầm ý nghĩa nhân quả.
- Viết mã Python hoặc R tự chứa để tái lập bảng kết quả và báo cáo quyết định kèm giới hạn.

Mọi số liệu dưới đây là **giả định phục vụ giảng dạy**, không phải dữ liệu nội bộ của một công ty.

## 2. Hợp đồng dữ liệu và estimand phải được khóa trước

Thử nghiệm giả định: nền tảng đặt thuê ngẫu nhiên hóa người dùng đủ điều kiện vào giao diện **A (hiện tại)** hoặc **B (có gợi ý sản phẩm)**. Mục tiêu chính là thay đổi **doanh thu ghi nhận trên mỗi người dùng được gán** trong vòng bảy ngày sau lần đủ điều kiện đầu tiên.

| Thành phần | Quy ước trong ví dụ |
| --- | --- |
| Đơn vị randomization | **canonical_user_id**, một lần gán/người |
| Nhánh | **A** hoặc **B**, tỷ lệ phân bổ mục tiêu 50/50 |
| Thời điểm t0 | Trước lần đầu người dùng có thể nhận giao diện mới |
| Đơn vị phân tích | **Một người dùng được gán**, không phải booking hay event |
| Outcome chính R | Tổng doanh thu từ các booking hợp lệ của user trong **7 ngày từ t0**, sau khi deduplicate, quy đổi cùng đơn vị tiền |
| Giá trị 0 | Người không có booking đủ điều kiện vẫn có **R=0**, không bị bỏ khỏi mẫu số |
| Quần thể đích | Người dùng đủ điều kiện theo quy tắc xác định **trước gán** |
| Estimand chính | **ITT difference in mean revenue per randomized eligible user**: \(E[R\mid Z=B]-E[R\mid Z=A]\) trong thiết kế phù hợp |
| Cửa sổ chốt | Chỉ đưa cohort đủ bảy ngày và nguồn tài chính đã đối soát theo chính sách chốt |
| Dữ liệu lớp học | **12 người/nhánh**, n=24; cố tình rất nhỏ để thấy ảnh hưởng của một giao dịch lớn |

Trong đời thực cần xác định thêm chính sách refund, hủy, thuế/phí, tỷ giá, ngày chốt kế toán và trường hợp **doanh thu ròng có thể âm**. Ví dụ này dùng **giá trị không âm** và không có refund để giữ phép tính dễ kiểm tra. **Không** mặc định R luôn không âm trong mọi doanh nghiệp.

Chốt câu hỏi: “B làm thay đổi **trung bình doanh thu trên mỗi người được gán** bao nhiêu đơn vị tiền?” Không lặng lẽ đổi thành “doanh thu **chỉ trên người đã mua**” khi thấy quá nhiều giá trị 0; đó là một quần thể đã chọn theo outcome hậu treatment.

## 3. Kết quả theo assignment và lý do giữ giá trị 0

Gọi \(Z_i\in\{A,B\}\) là nhánh được **gán ban đầu**, \(R_i\) là doanh thu đo đúng trong bảy ngày. Ước lượng trung bình:

\[
\bar R_z=\frac{1}{n_z}\sum_{i:Z_i=z}R_i.
\]

Chênh lệch trung bình của chính sách assignment:

\[
\boxed{\widehat\Delta_{\mathrm{ITT}}=\bar R_B-\bar R_A.}
\]

Nếu người dùng được randomize thật, follow-up đầy đủ, outcome đo đúng và không có interference đáng kể, đây là một ước lượng của tác động trung bình **chính sách được gán** trong quần thể phù hợp. Không được đổi assignment sang biến thể **thực tế được xem hoặc click** nếu chưa đổi cả thiết kế và estimand.

**Vì sao những người R=0 phải giữ lại?** Nếu tính năng khiến thêm người lần đầu có booking, người chưa booking là thành phần quan trọng của outcome. Loại R=0 làm biến đổi từ **revenue per user** sang **revenue conditional on purchasing**, điều kiện có thể bị treatment thay đổi.

Ví dụ một chính sách tăng số người booking nhưng đơn hàng mỗi người mua nhỏ hơn: trung bình doanh thu trên tất cả người được gán có thể tăng dù trung bình trên người có mua giảm. Hai số đo trả lời **hai câu hỏi khác nhau**; một số không tự phủ định số kia.

## 4. Dữ liệu lớp học: một ngoại lệ lớn trong nhánh B

Ta dựng bảng 12 người/nhánh với doanh thu cùng đơn vị tiền giả định:

| Thứ tự user | A: doanh thu 7 ngày | B: doanh thu 7 ngày |
| ---: | ---: | ---: |
| 01 | **0** | **0** |
| 02 | **0** | **0** |
| 03 | **0** | **10** |
| 04 | **10** | **10** |
| 05 | **10** | **20** |
| 06 | **20** | **20** |
| 07 | **20** | **30** |
| 08 | **30** | **30** |
| 09 | **40** | **40** |
| 10 | **50** | **50** |
| 11 | **60** | **60** |
| 12 | **100** | **500** |
| **Tổng** | **340** | **770** |
| **Số người** | **12** | **12** |

Người A12 có R=100; người B12 có R=500. Cả hai là những quan sát được gán đúng nhánh, nhưng **chưa có thông tin chứng minh 500 là lỗi**. Một điểm rất lớn so với phần còn lại cần **audit**, không tự động **xóa**.

Từ bảng:

\[
\bar R_A=\frac{340}{12}=\mathbf{28,33},
\qquad
\bar R_B=\frac{770}{12}=\mathbf{64,17},
\]

\[
\boxed{\widehat\Delta_{\mathrm{raw}}
=\frac{770-340}{12}
=\mathbf{+35,83\ đơn\ vị\ tiền/người}.}
\]

Uplift tương đối, nếu muốn dùng, lấy cùng mẫu số baseline A:

\[
\frac{64,1667-28,3333}{28,3333}
\times100\%\approx\mathbf{126,47\%}.
\]

**Đừng nhầm +35,83 đơn vị tiền/người với +35,83 điểm phần trăm.** Outcome ở đây là **doanh thu**, không phải tỷ lệ chuyển đổi. Uplift 126,47% cũng không chứng minh mọi người ở B tăng doanh thu 126,47%.

## 5. Cùng bộ dữ liệu, chỉ số nào ít nhạy với 500?

Hai ví dụ về thống kê khác:

**Median doanh thu:** A có hai giá trị giữa đều bằng 20 nên median A=20; B có hai giá trị giữa là 20 và 30 nên median B=25. Chênh median:

\[
\boxed{\Delta_{\mathrm{median}}=25-20=+5.}
\]

**Tỷ lệ có doanh thu dương:** A có **9/12 = 75%**, B có **10/12 = 83,33%**. Chênh lệch:

\[
\boxed{\Delta_{\mathrm{any\ booking}}=
83,33\%-75\%=\mathbf{+8,33\ đpt}.}
\]

Giá trị B12 từ 500 xuống 50 vẫn **dương**, nên không làm đổi tỷ lệ có booking, nhưng có thể làm đổi lớn **mean revenue**.

**Không được thay primary mean bằng median sau khi thấy mean nhạy.** Mean doanh thu trên mỗi người có ý nghĩa cho tổng doanh thu kỳ vọng, trong khi median và xác suất có booking là các **estimand khác nhau**. Chúng hữu ích như **metrics bổ sung** để hiểu cơ chế: tác động chủ yếu đến tỷ lệ có mua, kích thước đơn, hay phần đuôi doanh thu.

Nếu muốn đo doanh thu trên nhóm người đã có booking, phải ghi rõ đây là **post-treatment subgroup association**, không tự là tác động nhân quả trên những người “lẽ ra mua” ở cả hai trạng thái.

## 6. Outlier: bất thường thống kê không đồng nghĩa lỗi dữ liệu

Một doanh thu lớn có thể thuộc ba loại:

| Tình huống | Ví dụ | Hành động thích hợp |
| --- | --- | --- |
| **Hợp lệ nhưng hiếm** | Người dùng thuê sản phẩm cao cấp, hóa đơn 500 đã xác minh | **Giữ trong primary ITT** theo định nghĩa metric; thêm phân tích đuôi và độ nhạy |
| **Lỗi đo đã xác minh** | Cùng booking_id được cộng nhiều lần; sai tỷ giá, sai đơn vị tiền | **Sửa từ nguồn có chứng cứ**, kiểm tra lại toàn bộ pipeline và báo tác động sửa |
| **Chưa rõ thật hay lỗi** | R=500 nhưng thiếu invoice reconciliation; tracking có cảnh báo | **Giữ dấu vết, báo uncertainty**, điều tra trước khi quyết định, chạy các kịch bản có gắn nhãn |

Không nên dùng “cao hơn 99th percentile” làm **bằng chứng duy nhất** để xóa một user. Với phân phối doanh thu lệch phải, các giao dịch hiếm có thể **chính là phần giá trị kinh doanh** mà mean cần phản ánh.

Nếu nghi ngờ fraud, bot hoặc abuse, cần phân biệt:

- **Loại account theo thông tin tồn tại trước randomization/t0** với quy tắc eligibility đã chốt.
- **Loại vì bị phát hiện fraud sau treatment**: treatment có thể ảnh hưởng khả năng bị phát hiện/đánh dấu; loại theo cờ hậu treatment có thể gây selection bias.
- **Làm sạch giao dịch đã được xác minh không hợp lệ** theo chính sách ghi nhận doanh thu: khác với loại toàn bộ người dùng khỏi mẫu số.

Trách nhiệm của analyst là ghi **bằng chứng, timestamp của cờ, phiên bản quy tắc và tác động lên từng nhánh**, không chỉ tạo một DataFrame “đã làm sạch”.

## 7. Trước khi đánh giá ngoại lệ, phải audit grain và tính đúng của metric

Một lỗi phổ biến: hệ thống ghi nhiều event cho **cùng một booking**, khi join bảng order, payment và refund đã làm nhân bản dòng. Nếu tổng theo event thay vì theo **booking_id hợp lệ**, một người dùng có thể có doanh thu tăng “bất thường” chỉ vì **join fanout**.

Chuỗi kiểm tra nên theo thứ tự:

1. Một **canonical_user_id** có đúng một assignment hợp lệ cho experiment_id?
2. Revenue được tính từ **booking/order đã đối soát**, không đếm số lần event được gửi?
3. Booking nào bị **capture nhiều lần hợp lệ** và booking nào bị log trùng **cùng khoản tiền**?
4. Đồng tiền và đơn vị có đồng nhất? 500 có phải **500 nghìn** bị nhập như **500 đồng** hoặc ngược lại?
5. Refund, cancellation và chargeback được xử lý theo **cùng một quy tắc** giữa A/B?
6. Một người dùng có nhiều booking: có cộng đúng **doanh thu user-level trong cửa sổ**?
7. Có booking trước t0 hoặc sau ngày đóng cohort lẫn vào?
8. Những user chưa mua có R=0 thật, hay là **missing outcome** do nguồn không hoàn tất?

**Không loại người dùng chỉ vì có nhiều booking.** Nếu primary metric là tổng doanh thu trên người được gán, **nhiều booking hợp lệ phải được cộng** vào cùng một R_i. Ngược lại, **một event bị gửi lại** không phải một booking mới.

Để kiểm tra lỗi, dùng nguồn chuẩn và lineage, không lấy kết quả variant làm tiêu chí quyết định một khoản là “đáng nghi”.

## 8. Ba hướng thay đổi dữ liệu: correction, exclusion, transformation

| Cách xử lý | Điều thực sự đổi | Estimand có đổi? | Cần biện hộ bằng |
| --- | --- | --- | --- |
| **Sửa lỗi đo đã xác minh (correction)** | Ghi đúng R thật cho cùng user, giữ mẫu số | **Không chủ ý đổi** estimand ban đầu, sửa measurement | Invoice, booking_id, tỷ giá, dedup rule |
| **Loại user không đủ điều kiện trước gán** | Quần thể eligible và n được xác định lại | Có thể **đổi population/estimand** nếu ban đầu đã đưa sai | Tiêu chí pre-t0, cùng áp hai nhánh |
| **Loại user vì R quá lớn hoặc R=0** | Mẫu phụ thuộc outcome hậu treatment | **Có**, thường làm mất diễn giải ITT | Chỉ dùng chẩn đoán, không âm thầm thành primary |
| **Winsorize/cap R ở ngưỡng c** | Giá trị user quá cao được giới hạn ở c | **Có**: mean của \(\min(R,c)\), không còn mean R | Ngưỡng có lý do, định trước, báo cả raw |
| **Trim phần đuôi** | Loại phần nhỏ nhất/lớn nhất theo outcome mỗi nhánh | **Có**, trimmed-mean contrast không bằng raw ITT | Quy tắc định trước, báo tỷ lệ trim |
| **Log/sqrt R** | Thang outcome thay đổi | **Có**: effect trên thang biến đổi | Miền xác định, cách diễn giải phù hợp |
| **Đổi phương pháp SE/CI** | Cách đánh giá bất định, không đổi point estimate bắt buộc | Có thể giữ cùng estimand | Thiết kế gán, phân phối outcome, clustering |

Một báo cáo tốt gọi đúng tên. “Đã xử lý outlier nên uplift ổn định” là mô tả thiếu: **xử lý bằng cách gì, ở đơn vị nào, ai bị thay đổi, giá trị bao nhiêu và câu hỏi còn giữ nguyên không?**

## 9. Kịch bản giả định: nếu B12=500 thực ra là lỗi đo

Giả sử **chỉ sau một cuộc đối soát invoice có bằng chứng**, hệ thống xác nhận revenue đúng của B12 là **50**, còn 500 là do lỗi ghi nhận. Khi đó nên **sửa R của B12 từ 500 thành 50**, không xóa người B12 khỏi mẫu.

Phép tính trong **kịch bản correction độc lập**:

\[
R_{B,\mathrm{corrected}}=770-500+50=\mathbf{320},
\]

\[
\bar R_{B,\mathrm{corrected}}=\frac{320}{12}
=\mathbf{26,67},
\]

\[
\boxed{
\widehat\Delta_{\mathrm{corrected}}
=\frac{320}{12}-\frac{340}{12}
=\mathbf{-1,67\ đơn\ vị/người}.
}
\]

Kết luận **đảo dấu** so với raw +35,83. Điều này không chứng minh giao diện B thực sự giảm doanh thu: **B12=50 chỉ là một giả thuyết về lỗi đo**, chưa phải dữ kiện chính thức của bộ bảng gốc. Nếu có chứng cứ xác nhận lỗi thật, correction phải được áp dụng nhất quán theo rule và primary analysis tính lại.

**Điểm quan trọng:** sửa số liệu sai để khôi phục outcome đúng không giống **xóa toàn bộ B12**. Nếu xóa B12, mẫu số B còn 11 và population/ước lượng bị thay đổi. Trong kịch bản correction có căn cứ, **B12 vẫn là một người được gán B** và denominator vẫn là 12.

## 10. Leave-one-out influence: xóa một người cho biết điều gì?

Để đo **độ phụ thuộc của ước lượng vào từng quan sát**, ta có thể **tạm thời bỏ một user khỏi phép tính** và xem hiệu ứng thay đổi. Đây là **chẩn đoán influence**, **không phải quy tắc loại hợp lệ để báo primary**.

Với bảng gốc:

| Phương án chẩn đoán | Mean A | Mean B | Chênh B−A |
| --- | ---: | ---: | ---: |
| **Giữ đủ 24 người** | 340/12 = **28,33** | 770/12 = **64,17** | **+35,83** |
| **Tạm bỏ riêng B12 (R=500)** | 340/12 = **28,33** | 270/11 = **24,55** | **−3,79** |
| **Tạm bỏ riêng A12 (R=100)** | 240/11 = **21,82** | 770/12 = **64,17** | **+42,35** |

Tính chính xác khi bỏ B12:

\[
\widehat\Delta_{-B12}
=\frac{770-500}{11}-\frac{340}{12}
=\frac{270}{11}-\frac{340}{12}
\approx\boxed{-3,79}.
\]

Ảnh hưởng của việc tạm bỏ B12 lên ước lượng:

\[
\widehat\Delta_{-B12}-\widehat\Delta_{\mathrm{raw}}
\approx-3,79-35,83=\mathbf{-39,62}.
\]

Một điểm hợp lệ có thể ảnh hưởng rất lớn đến **mean**, đặc biệt khi n nhỏ. Bảng influence trả lời **“ước lượng phụ thuộc điểm này tới mức nào?”**, không trả lời **“điểm này có nên bị xóa không?”**.

**Đừng báo chênh −3,79 là ITT mới của cùng quần thể**: xóa một user theo outcome sau randomization không giữ nguyên thiết kế. Nếu cần một estimator ít nhạy hơn, phải chọn có kế hoạch và báo rõ estimand mới.

## 11. Winsorization/capping: giảm ảnh hưởng phần đuôi mà giữ mẫu số

Một phương pháp thường được dùng trong thử nghiệm revenue lệch phải là đặt **ngưỡng cap c** cho đóng góp của mỗi user:

\[
R_i^{(c)}=\min(R_i,c),
\]

trong ví dụ có R không âm. **Mọi user vẫn ở trong mẫu số**; chỉ giá trị quá c bị thay đổi. Đây thường là **one-sided cap**, khác với winsorization hai phía khi có cả đuôi âm.

Giả sử ngưỡng **100 đơn vị tiền/người trong bảy ngày** đã được lựa chọn có lý do từ chính sách đo lường hoặc dữ liệu lịch sử **không dùng kết quả thử nghiệm hiện tại**:

- Nhánh A: max=100, **không đổi**, tổng vẫn 340.
- Nhánh B: B12 từ 500 thành **100**, tổng \(770-500+100=\mathbf{370}\).

\[
\bar R_A^{(100)}=\frac{340}{12}=28,33,
\qquad
\bar R_B^{(100)}=\frac{370}{12}=30,83,
\]

\[
\boxed{\widehat\Delta_{\mathrm{cap100}}
=\frac{370-340}{12}
=\mathbf{+2,50\ đơn\ vị/người}.}
\]

Cap 100 cho kết quả **+2,50**, rất khác raw **+35,83**. Nó cho biết kết luận raw chịu ảnh hưởng lớn của **phần doanh thu vượt 100 của một user ở B**.

**Không được gọi +2,50 là estimate của mean revenue không giới hạn.** Nó ước lượng:

\[
E[\min(R(1),100)-\min(R(0),100)],
\]

được hiểu theo chính sách assignment và giả định tương ứng. Khác biệt +35,83 vs +2,50 là **khác estimand/metric**, không đơn thuần là “hai cách tính cùng một hiệu ứng”.

### Ngưỡng cap nên lấy từ đâu?

Các lựa chọn có thể biện hộ: mức giao dịch hợp lý theo business cap, percentile của **historical pre-experiment data**, hoặc quy tắc metric đã được thống nhất trước. Nếu dùng percentile từ **chính outcome của A/B hiện tại**, đặc biệt sau khi xem hiệu ứng, cần nói rõ đó là **phân tích khám phá**; việc ước lượng ngưỡng từ dữ liệu hiện tại làm thay đổi tính chất suy luận.

Không dùng cap để **che giấu rủi ro đuôi âm** của chi phí hoặc refunds. Nếu outcome có giá trị âm, cách capping một phía, hai phía và định nghĩa doanh thu ròng phải được thiết kế riêng.

## 12. Trimming: bỏ đuôi trên và đuôi dưới có cân xứng không?

Một cách khác là tính **trimmed mean**: bỏ một tỷ lệ nhỏ giá trị thấp nhất và cao nhất **trong từng nhánh**, rồi tính trung bình phần còn lại. Với 12 người/nhánh, nếu minh họa **bỏ đúng 1 giá trị nhỏ nhất và 1 lớn nhất** mỗi nhánh:

| Nhánh | Tổng gốc | Bỏ thấp nhất | Bỏ cao nhất | n còn | Trimmed mean |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 340 | 0 | 100 | 10 | **240/10 = 24** |
| B | 770 | 0 | 500 | 10 | **270/10 = 27** |

\[
\boxed{\widehat\Delta_{\mathrm{trim1}}
=27-24=\mathbf{+3,00\ đơn\ vị/người}.}
\]

Trimming **không tương đương** cap 100: cap giữ tất cả 12 user trong mẫu số và chỉ giới hạn một giá trị; trimming bỏ **hai quan sát mỗi nhánh** khỏi phép tính. Cả hai đều là phân tích với **estimand khác raw mean**.

### Ba lưu ý quan trọng

1. **Tính hai phía** không tự bảo đảm không bias. Nếu một nhánh có nhiều người mua thật với giá trị cao, trimming có thể bỏ đúng những người mà treatment tạo hiệu ứng lớn.
2. Nếu quy tắc chỉ là “xóa giao dịch cao nhất B”, đó là một quy tắc **không cân xứng theo nhánh/outcome**, đặc biệt không thích hợp làm primary sau khi biết kết quả.
3. Nếu số người quá ít, trimmed mean vẫn rất bất định. Bỏ 1/12 ở mỗi phía tương đương khoảng **8,33% mỗi đuôi**: một thao tác lớn với n=12.

Một rule như “trim 5% mỗi đuôi” cần định nghĩa **cách xử lý làm tròn số lượng quan sát** và tie; nếu n nhỏ có thể không bỏ quan sát nào. Phải dùng **cùng rule ở các nhánh** trước khi xem kết quả.

## 13. So sánh các phương án trên cùng bảng, không trộn nghĩa

| Phân tích | Mẫu số A/B | Outcome được đo | Chênh B−A | Vai trò |
| --- | --- | --- | ---: | --- |
| **Raw primary** | 12 / 12 | Revenue user-level đúng định nghĩa ban đầu | **+35,83** | ITT metric chính khi dữ liệu hợp lệ |
| **Cap 100** | 12 / 12 | Min(R,100) mỗi user | **+2,50** | Sensitivity; estimand capped revenue |
| **Trim 1 dưới + 1 trên mỗi arm** | 10 / 10 trong tính mean | Trimmed mean | **+3,00** | Sensitivity; estimand trimmed |
| **Median** | 12 / 12 | Trung vị revenue | **+5,00** | Metric phân phối bổ sung |
| **Tạm bỏ B12** | 12 / 11 | Raw mean trên mẫu đã chọn theo outcome | **−3,79** | **Influence diagnostic**, không phải ITT mới |
| **Giả định sửa lỗi B12 500→50** | 12 / 12 | Revenue đúng nếu lỗi được xác minh | **−1,67** | **Correction scenario**, không được áp nếu chưa có chứng cứ |

Kết luận không nên là “B chắc chắn tốt hơn vì 4/6 phương án dương”. Những phương án không có cùng estimand, một phương án là **kịch bản lỗi dữ liệu chưa được xác minh**, một phương án là **xóa hậu nghiệm theo outcome**, không thể bỏ phiếu đa số như các phép thử độc lập.

Kết luận có căn cứ hơn: **raw uplift rất nhạy với một user có R=500; các phương án giảm ảnh hưởng đuôi cho hiệu ứng dương nhỏ; nếu bản ghi lớn bị chứng minh sai, estimate raw cần sửa và có thể đảo dấu**. Cần kiểm chứng dữ liệu, xác định mục tiêu lợi ích và đánh giá độ bất định trước khi rollout.

## 14. Loại theo quy tắc trước t0 khác với loại sau khi thấy kết quả

Quy tắc exclusion có thể hợp lệ và cần thiết nếu được xác định **trước assignment**, ví dụ:

- Tài khoản nội bộ/test đã được đánh dấu trong hệ thống trước t0.
- User không thuộc thị trường/độ tuổi/điều kiện sản phẩm trong protocol.
- User đã tham gia một experiment không tương thích **trước thời điểm gán của bài hiện tại**, theo lớp mutual exclusion đã xác định.
- Bot đã được phân loại từ lịch sử **trước t0** bằng tiêu chí cố định và kiểm tra chéo.

Ngược lại, các điều kiện như **“chỉ giữ người mua hàng”, “chỉ giữ user active sau gán”, “loại ai có revenue quá cao”, “chỉ lấy người nhìn thấy biến thể B”** phụ thuộc treatment hoặc outcome hậu t0. Chúng có thể phá sự so sánh ngẫu nhiên.

### Ví dụ độc lập về cờ loại trước t0

Giả sử trong bộ 24 người **một audit bổ sung chỉ ra** hai account A01 và B01 đã được ghi là **internal_account=True trước randomization**. Nếu protocol đã xác định account nội bộ không đủ điều kiện, khi loại **cả hai account theo cùng quy tắc pre-t0**:

- A còn 11 user, tổng revenue vẫn 340: **340/11 = 30,91**.
- B còn 11 user, tổng revenue vẫn 770: **770/11 = 70,00**.
- Chênh = \(70-340/11=\boxed{+39,09}\).

Đây là **kịch bản eligibility giả định riêng**, không phải phát hiện thực từ bảng revenue. Nó cho thấy bỏ một user R=0 ở mỗi nhánh vẫn làm mean tăng do mẫu số thay đổi. Không cộng tiếp phương án này với cap/trimming hoặc giả định B12 là lỗi trừ khi thực sự **định nghĩa một universe kết hợp mới**, trình bày rõ trình tự và quần thể.

**Quan trọng:** cờ “internal trước t0” phải có **timestamp và nguồn xác thực**. Nếu tính năng ảnh hưởng người nào bị gán cờ sau t0, loại theo cờ đó có thể tạo selection bias.

## 15. Post-treatment selection và collider: lý do kết luận có thể sai

Giả sử \(Z\) là assignment, \(S\) là chỉ báo **đã tiếp tục tới trang sản phẩm sau assignment**, và \(Y\) là booking. Một yếu tố chưa đo \(U\) (ý định thuê) ảnh hưởng cả \(S\) và \(Y\). Tính năng B cũng ảnh hưởng \(S\):

~~~mermaid
flowchart LR
    Z["Gán giao diện B (Z)"] --> S["Tiếp tục tới trang sản phẩm (S)"]
    U["Ý định thuê trước phiên (U)"] --> S
    U --> Y["Booking confirmed (Y)"]
    Z --> Y
~~~

Nếu chỉ giữ \(S=1\), ta **condition lên collider** \(Z\rightarrow S\leftarrow U\), có thể tạo liên hệ giữa Z và U trong mẫu được lọc. Kết quả sau lọc **không còn tự có tính ngẫu nhiên**, dù assignment ban đầu hoàn toàn đúng.

Tương tự, lọc theo **revenue > 0** không chỉ đổi metric: doanh thu dương là **outcome hậu treatment**, và quần thể “người có mua” của A khác nhóm “người có mua” của B. Phân tích chỉ trên purchasers không ước lượng tự động “tác động tới người lẽ ra mua ở cả hai trạng thái” — nhóm **principal stratum** đó không được quan sát trực tiếp.

**Cần làm:** chốt cohort eligible ở t0, dùng assignment làm khóa chính, rồi theo dõi toàn bộ cohort đủ cửa sổ. Nếu có điều kiện trigger đặc biệt, định nghĩa bằng thông tin **không bị treatment thay đổi** và có lý do nhận diện.

## 16. SRM, attrition và những sự thật cần công bố về mẫu số

**Sample Ratio Mismatch (SRM)** kiểm tra số đơn vị được gán/đủ điều kiện có lệch khỏi tỷ lệ dự kiến nhiều hơn biến động ngẫu nhiên theo thiết kế hay không. Nó **khác** vấn đề outlier về giá trị R.

Trong bảng chính, **12 A / 12 B** đúng tỷ lệ 50/50. Nhưng:

- Nếu xóa riêng B12 vì 500, mẫu sau lọc thành **12 A / 11 B**, một khác biệt rất nhỏ trong ví dụ n=24; p-value SRM có thể không nhỏ **nhưng điều đó không làm quy tắc xóa hậu nghiệm trở nên hợp lệ**.
- Nếu thiếu outcome của nhiều người B, mẫu analyzed có thể lệch dù assignment ban đầu vẫn 50/50.
- Nếu biến thể B làm session ngắn hơn, lọc “session > 30 giây” có thể gây **attrition khác biệt** do chính can thiệp.

**Flow mẫu cần báo theo nhánh:**

| Tầng | Nên lưu |
| --- | --- |
| Assigned | Số canonical_user_id được gán, theo variant và timestamp |
| Eligible at t0 | Lý do loại **trước treatment**, được chốt theo protocol |
| Matured | User có đủ cửa sổ outcome 7 ngày |
| Data complete | Độ đầy đủ nguồn booking/refund |
| Valid measurement | Booking đã dedup, đúng đơn vị tiền và thời điểm |
| Analyzed | Quy tắc cuối cùng đã áp, n và % loại mỗi nhánh |
| Sensitivity | Capped/trimmed và các kịch bản lỗi, n và outcome mới |

**Đừng gán missing revenue = 0 nếu không biết user thực sự không mua.** Zero hợp lệ và missing measurement là hai trạng thái khác nhau. Nếu missing phụ thuộc Z hoặc Y, complete-case analysis có thể bias; cần sensitivity, bounds hoặc phương pháp quan sát thích hợp.

## 17. Định nghĩa một “sensitivity universe” trước khi xem tác động

Để hạn chế selective reporting, một kế hoạch nên chỉ rõ **phân tích chính** và **các biến thể độ nhạy**:

| Universe | Cohort | Revenue metric | Khi nào áp dụng | Vai trò |
| --- | --- | --- | --- | --- |
| **U0 – primary** | Eligible tại t0, một user/assignment | Raw 7-day revenue có đối soát | Luôn báo, nếu nguồn hợp lệ | ITT chính |
| **U1 – eligibility audit** | Loại account pre-t0 không đủ điều kiện | Raw revenue | Khi xác minh tiêu chí eligibility định trước | Đối soát population |
| **U2 – capped** | Giống U0 | Min(R, c) với c xác định trước | Sensitivity đuôi | Metric khác primary |
| **U3 – trimmed** | Giống U0 trước biến đổi | Trim mỗi đuôi một tỷ lệ cố định/arm | Sensitivity đuôi | Estimand trimmed |
| **U4 – leave-one-out** | Tạm bỏ lần lượt từng user | Raw revenue trên mẫu con | Influence diagnostic | Không thay primary |
| **U5 – verified correction** | Giữ cohort U0 | Revenue đã sửa đúng theo bằng chứng | Chỉ khi có lỗi đo thật | Khôi phục primary |
| **U6 – missing-outcome bounds** | Toàn bộ assigned cohort | Các giả định hợp lý về outcome thiếu | Nếu có missing | Sensitivity cho attrition |

Nên xác định trước **ngưỡng cap, tỷ lệ trim, điều kiện fraud, cách làm tròn, khoảng outcome, metric guardrail và cách đánh giá bất định**. Nếu quy tắc không thể pre-register vì lỗi mới được phát hiện sau đó, hãy nêu nó là **phân tích bổ sung phát sinh**, lý do, thời điểm phát hiện và cách chứng minh độc lập với hướng kết quả.

### Một thay đổi có thể tác động nhiều tầng

Ví dụ loại một account vì **sai assignment** có thể thay đổi denominator; sửa booking_id trùng chỉ đổi numerator; cap doanh thu làm thay đổi numerator của *metric mới*; lọc user đã mua làm thay đổi cả numerator lẫn denominator theo outcome.

Không tổng hợp tất cả vào một cột **cleaned=true** rồi không thể truy vết từng lý do.

## 18. Cách chọn ngưỡng từ dữ liệu mà không dùng kết quả theo ý muốn

Có những cách lựa chọn c hợp lý:

1. **Giới hạn nghiệp vụ xác định trước:** chẳng hạn policy báo cáo dùng capped GMV/user ở mức tiền được phê duyệt.
2. **Phân phối lịch sử độc lập trước thử nghiệm:** ví dụ cap theo 99th percentile của user revenue trong nhiều kỳ trước, cùng schema và quần thể.
3. **Mô hình dự báo/power trước triển khai:** mô phỏng tail assumptions khác nhau, rồi chọn metric tối ưu cho câu hỏi.
4. **Độ nhạy theo một lưới ngưỡng có căn cứ:** ví dụ c ở vài mức nghiệp vụ để báo sự dao động, không chọn một c có effect tốt nhất.

Nếu một ngưỡng được **ước lượng trên dữ liệu outcome của thử nghiệm** bằng pooled A+B và không dùng nhãn nhánh, thiết kế inference vẫn cần xem xét tính phụ thuộc giữa threshold và dữ liệu. “Không nhìn variant” giúp giảm lựa chọn có chủ ý, nhưng **không tự chứng minh bootstrap/CI chuẩn vẫn hợp lệ**.

Đặc biệt với A/B có outlier, nên phân tích **tỷ trọng đóng góp của top user** trong mỗi arm và kiểm tra xem ngưỡng c có bỏ đi một phần giá trị kinh doanh quan trọng hay không. Capping có thể ổn để đo “typical-user experience” nhưng yếu cho mục tiêu **tổng doanh thu thực tế**.

## 19. Phần đuôi và đóng góp của người dùng lớn nhất

Trong ví dụ:

- B12 đóng góp \(500/770\approx\mathbf{64,94\%}\) tổng doanh thu nhánh B.
- A12 đóng góp \(100/340\approx\mathbf{29,41\%}\) doanh thu nhánh A.
- Chênh tổng doanh thu 770−340 = **430**; riêng chênh B12−A12 tại thứ tự hàng 12 là 400, nhưng **thứ tự A12/B12 không tạo thành cặp người ngẫu nhiên hóa**.

**Không dùng “B12 lớn hơn A12 400” làm ước lượng hiệu ứng cá thể**: hai user khác nhau, số thứ tự hàng trong bảng chỉ dùng để trình bày.

Một thước đo mô tả tail-risk hữu ích:

\[
\text{Top1 share của arm}=
\frac{\max_i R_i}{\sum_i R_i},
\]

chỉ áp dụng thuận tiện cho tổng **dương** và outcome không âm như bảng. Với doanh thu ròng có thể âm, tỷ trọng max/tổng có thể mang ý nghĩa sai; khi đó nên dùng phân phối hoặc tỷ lệ đóng góp phù hợp hơn.

**Tỷ lệ đóng góp top-1 cao** không chứng minh lỗi và cũng không chứng minh B có tác động vào “whales”; nó cho biết mean dễ dao động theo người hiếm. Cần tập dữ liệu lớn hơn, outcome định nghĩa vững và theo dõi phân khúc pre-t0.

## 20. Python tự chứa: tái tạo user-level và các thống kê ban đầu

Đoạn code này tạo đúng **24 user giả định**, một dòng/user, không cần file bên ngoài. Dùng **NumPy, pandas và SciPy** cho các ví dụ sau. Đây là **mã để người học chạy**, không được thực thi trong bước biên soạn bài.

~~~python
import numpy as np
import pandas as pd

a_values = [0, 0, 0, 10, 10, 20, 20, 30, 40, 50, 60, 100]
b_values = [0, 0, 10, 10, 20, 20, 30, 30, 40, 50, 60, 500]

toy = pd.DataFrame({
    "user_id": (
        [f"A{i:02d}" for i in range(1, 13)]
        + [f"B{i:02d}" for i in range(1, 13)]
    ),
    "assigned_arm": ["A"] * 12 + ["B"] * 12,
    "revenue_7d": a_values + b_values,
})

assert toy["user_id"].is_unique
assert len(toy) == 24
assert toy.groupby("assigned_arm").size().to_dict() == {
    "A": 12, "B": 12
}
assert toy["revenue_7d"].ge(0).all()

def arm_summary(frame, value_col="revenue_7d"):
    out = frame.groupby("assigned_arm").agg(
        n_users=("user_id", "nunique"),
        total=(value_col, "sum"),
        mean=(value_col, "mean"),
        median=(value_col, "median"),
    )
    if set(out.index) != {"A", "B"}:
        raise ValueError("Phải có cả A và B.")
    diff = out.loc["B", "mean"] - out.loc["A", "mean"]
    return out, diff

raw_table, raw_diff = arm_summary(toy)

assert raw_table.loc["A", "total"] == 340
assert raw_table.loc["B", "total"] == 770
assert np.isclose(raw_diff, 430 / 12)
assert raw_table.loc["A", "median"] == 20
assert raw_table.loc["B", "median"] == 25

conversion = (
    toy.assign(any_booking=lambda d: d["revenue_7d"] > 0)
       .groupby("assigned_arm")["any_booking"]
       .mean()
)
assert np.isclose(conversion.loc["A"], 9 / 12)
assert np.isclose(conversion.loc["B"], 10 / 12)
print(raw_table)
print("Raw mean difference B-A:", raw_diff)
print("Difference in any-booking rate:",
      conversion.loc["B"] - conversion.loc["A"])
~~~

**Lưu ý:** trong hệ thống thật, không suy any_booking từ **doanh thu ròng >0** nếu refund/credit có thể đưa giá trị về 0 hoặc âm dù booking đã confirmed. Ví dụ giả định ở đây không có refund và mọi doanh thu dương ứng với booking hợp lệ; conversion production cần định nghĩa và bảng nhãn riêng.

## 21. Python: sensitivity grid với cap, trim và leave-one-out

Các phép tính sau tiếp nối **toy** và **arm_summary** ở mục 20. Nhìn kết quả cùng lúc, không giữ mỗi một con số thuận lợi.

~~~python
import numpy as np
import pandas as pd

records = [{"rule": "raw_primary", "difference": raw_diff,
            "n_a": 12, "n_b": 12}]

# Capping trên MỖI user, không phải trên từng booking event.
for cap in [60.0, 100.0]:
    capped = toy.copy()
    capped["revenue_capped"] = capped["revenue_7d"].clip(
        upper=cap
    )
    tab, effect = arm_summary(capped, "revenue_capped")
    records.append({
        "rule": f"cap_{int(cap)}",
        "difference": effect,
        "n_a": int(tab.loc["A", "n_users"]),
        "n_b": int(tab.loc["B", "n_users"]),
    })

# Trim chính xác 1 giá trị nhỏ nhất và lớn nhất trong mỗi arm.
trimmed = pd.concat([
    group.sort_values(["revenue_7d", "user_id"]).iloc[1:-1]
    for _, group in toy.groupby("assigned_arm")
], ignore_index=True)
trim_tab, trim_effect = arm_summary(trimmed)
records.append({
    "rule": "trim_1_each_tail_each_arm",
    "difference": trim_effect,
    "n_a": int(trim_tab.loc["A", "n_users"]),
    "n_b": int(trim_tab.loc["B", "n_users"]),
})

# Influence diagnostic: bỏ B12 nhưng KHÔNG dùng thành primary ITT.
without_b12 = toy.loc[toy["user_id"].ne("B12")].copy()
b12_table, b12_effect = arm_summary(without_b12)
records.append({
    "rule": "leave_B12_out_diagnostic",
    "difference": b12_effect,
    "n_a": 12, "n_b": 11,
})

# Một GIẢ THUYẾT correction, chỉ hợp lệ khi audit có chứng cứ.
corrected = toy.copy()
corrected.loc[
    corrected["user_id"].eq("B12"), "revenue_7d"
] = 50
corrected_table, corrected_effect = arm_summary(corrected)
records.append({
    "rule": "hypothetical_verified_B12_500_to_50",
    "difference": corrected_effect,
    "n_a": 12, "n_b": 12,
})

sensitivity = pd.DataFrame(records)
assert np.isclose(
    sensitivity.loc[
        sensitivity["rule"].eq("cap_100"), "difference"
    ].iloc[0], 2.5
)
assert np.isclose(trim_effect, 3.0)
assert np.isclose(b12_effect, 270 / 11 - 340 / 12)
assert np.isclose(corrected_effect, -20 / 12)
print(sensitivity.round(4).to_string(index=False))
~~~

**Cách đọc:** cap_100, trim_1_each_tail_each_arm là **sensitivity metrics**; leave_B12_out là **influence diagnostic**; hypothetical_verified_B12_500_to_50 là **một kịch bản kiểm chứng lỗi**, không phải chỉnh sửa tự động. Các hàng không phải nhiều ước lượng độc lập của cùng một tham số.

## 22. Python: phân tích ảnh hưởng từng user thay vì chỉ “bắt” người lớn nhất

Một kiểm tra tốt là tính **leave-one-user-out** cho **mọi người**, rồi sắp xếp theo mức thay đổi so raw. Nếu chỉ chọn trước người làm effect giảm mạnh nhất, kết quả được lựa chọn hậu nghiệm có thể đánh lừa người đọc.

~~~python
import numpy as np
import pandas as pd

leave_one_out = []
for user_id in toy["user_id"]:
    minus_one = toy.loc[toy["user_id"].ne(user_id)]
    table, estimate = arm_summary(minus_one)
    leave_one_out.append({
        "removed_user": user_id,
        "arm_removed": user_id[0],
        "effect_without_user": estimate,
        "shift_from_primary": estimate - raw_diff,
    })

influence = pd.DataFrame(leave_one_out)
influence = influence.sort_values(
    "shift_from_primary", key=lambda s: s.abs(),
    ascending=False
)
assert len(influence) == 24
assert influence["removed_user"].is_unique
assert influence.iloc[0]["removed_user"] == "B12"
assert np.isclose(
    influence.loc[
        influence["removed_user"].eq("B12"),
        "effect_without_user"
    ].iloc[0],
    270 / 11 - 340 / 12
)
print(influence.head(8).round(3))
~~~

Giữ bảng đầy đủ trong báo cáo kỹ thuật, không chỉ top-1. Với dữ liệu thật, có thể nhóm influence theo **user, merchant hoặc market** tùy đơn vị outcome và cơ chế phụ thuộc, vì “một người” không nhất thiết là đơn vị độc lập cuối cùng.

**Không xóa những người có influence lớn cho tới khi p-value đạt ngưỡng mong muốn.** Điều này làm selection phụ thuộc treatment effect và khiến độ bất định bị báo sai.

## 23. Python: interval và bootstrap có điều kiện, không “cứ bootstrap là đúng”

Với mean doanh thu lệch phải, một t-test/Welch CI có thể không xấp xỉ tốt khi mẫu rất nhỏ. **Bootstrap resampling ở đúng randomization/analysis unit** là một lựa chọn phân tích bổ sung khi điều kiện áp dụng phù hợp.

Ví dụ sau resample **12 user độc lập trong từng nhánh**, giữ nguyên n per arm. Nó cố tình chỉ báo khoảng **percentile bootstrap minh họa**, không khẳng định có độ phủ chuẩn khi có một người cực đoan.

~~~python
import numpy as np

rng = np.random.default_rng(2026)
a = toy.loc[toy["assigned_arm"].eq("A"), "revenue_7d"].to_numpy()
b = toy.loc[toy["assigned_arm"].eq("B"), "revenue_7d"].to_numpy()

def bootstrap_diff_mean(a_values, b_values, n_boot=20_000,
                        cap=None, seed=2026):
    g = np.random.default_rng(seed)
    a = np.asarray(a_values, dtype=float)
    b = np.asarray(b_values, dtype=float)
    if cap is not None:
        a = np.minimum(a, cap)
        b = np.minimum(b, cap)
    a_idx = g.integers(0, len(a), size=(n_boot, len(a)))
    b_idx = g.integers(0, len(b), size=(n_boot, len(b)))
    effects = b[b_idx].mean(axis=1) - a[a_idx].mean(axis=1)
    return {
        "point": float(b.mean() - a.mean()),
        "bootstrap_ci_percentile": np.quantile(
            effects, [0.025, 0.975]
        ),
        "boot_sd": float(effects.std(ddof=1)),
    }

raw_boot = bootstrap_diff_mean(a, b)
cap_boot = bootstrap_diff_mean(a, b, cap=100)
assert np.isclose(raw_boot["point"], 430 / 12)
assert np.isclose(cap_boot["point"], 2.5)
print("Raw revenue/user:", raw_boot)
print("Capped revenue/user:", cap_boot)
~~~

**Giới hạn đặc biệt của mẫu 12/arm:** nhiều bootstrap replicates có thể **không rút lại user B12**, tạo phân phối bootstrap rất không đều. Bootstrap thông thường **không thể mô phỏng các giá trị đuôi hiếm chưa từng xuất hiện** trong mẫu, và percentile interval có thể thiếu coverage. Không báo những khoảng bootstrap này như “chứng minh B thắng” nếu chưa kiểm tra thiết kế và tính phù hợp.

Nếu randomization theo **market, seller, store, network cluster**, phải resample/đánh giá phương sai theo **cluster và thiết kế**, không theo từng người như thể độc lập. Nếu thử nghiệm có paired randomization hoặc stratification, bootstrap cũng cần phản ánh cách chia nhóm ấy. Randomization inference là một hướng khác nhưng yêu cầu cơ chế gán và null được định nghĩa đúng; không tự dùng một phép permutation bất kỳ.

## 24. Python: trực quan hóa phần đuôi mà không che giá trị 0

Một hình nên cho thấy **giá trị thô ở từng user** cùng thang đo. Khi có một giá trị quá lớn, biểu đồ trên trục thô giúp nhận diện B12; biểu đồ **log1p để hiển thị** giúp nhìn phần còn lại.

~~~python
import numpy as np
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 2, figsize=(11, 4))
for i, arm in enumerate(["A", "B"]):
    vals = toy.loc[
        toy["assigned_arm"].eq(arm), "revenue_7d"
    ].to_numpy()
    axes[0].scatter(
        np.full(len(vals), i), vals, alpha=0.75
    )
    axes[1].scatter(
        np.full(len(vals), i), np.log1p(vals), alpha=0.75
    )

for ax in axes:
    ax.set_xticks([0, 1], labels=["A", "B"])
    ax.set_xlabel("Nhánh được gán")
    ax.grid(alpha=0.2)
axes[0].set_ylabel("Revenue per user (thang gốc)")
axes[0].set_title("Toàn bộ giá trị thô")
axes[1].set_ylabel("log(1 + revenue) – chỉ để hiển thị")
axes[1].set_title("Nhìn phần còn lại của phân phối")
fig.tight_layout()
plt.show()
~~~

**Lưu ý môi trường:** tham số ticks/labels của matplotlib yêu cầu phiên bản hỗ trợ API tương ứng; nếu phiên bản cũ, có thể dùng ax.set_xticks([0,1]) rồi ax.set_xticklabels(["A","B"]). Đoạn code không thay đổi outcome cho **phân tích ITT**; log1p chỉ dùng để vẽ, và áp dụng được vì R của ví dụ không âm.

Nếu revenue có thể **âm**, log1p không còn hợp lệ cho giá trị ≤−1; cần chọn hiển thị khác như **symlog với thang rõ ràng**, không âm thầm cộng hằng số rồi gọi số đó là revenue chuẩn.

## 25. Python: kiểm tra quy tắc loại người dùng theo thông tin pre-t0

Ta dùng lại bảng **toy** nhưng tạo một **kịch bản audit riêng**: cờ internal_account_at_t0 đã có **trước gán** với user A01 và B01. Đây không phải phát hiện từ các giá trị revenue; chỉ minh họa **lọc theo trạng thái pre-treatment**.

~~~python
import numpy as np

eligibility_audit = toy.copy()
eligibility_audit["internal_account_at_t0"] = (
    eligibility_audit["user_id"].isin(["A01", "B01"])
)

eligible_only = eligibility_audit.loc[
    ~eligibility_audit["internal_account_at_t0"]
].copy()
tab, effect = arm_summary(eligible_only)

assert tab.loc["A", "n_users"] == 11
assert tab.loc["B", "n_users"] == 11
assert np.isclose(tab.loc["A", "mean"], 340 / 11)
assert np.isclose(tab.loc["B", "mean"], 770 / 11)
assert np.isclose(effect, 430 / 11)

print("Pre-t0 eligibility scenario:", effect)
print(tab)
~~~

Giá trị \(430/11=\mathbf{39,09}\) khác raw \(430/12=35,83\) vì mẫu số thay đổi dù hai account đều có R=0. Chỉ áp dụng rule đó khi metadata và protocol **xác minh cả A01 và B01 thật sự không đủ điều kiện trước t0**.

Không dùng hàm **isin(["A01","B01"])** cho production; phải dùng cờ eligibility có timestamp/lineage thật. Việc minh họa bằng ID cụ thể không biến một rule chọn thủ công hậu nghiệm thành hợp lệ.

## 26. R base tự chứa: tính lại toàn bộ các kết quả chính

Đoạn R độc lập với session Python; không đọc file bên ngoài và dùng cùng bộ số giả định:

~~~r
a <- c(0, 0, 0, 10, 10, 20, 20, 30, 40, 50, 60, 100)
b <- c(0, 0, 10, 10, 20, 20, 30, 30, 40, 50, 60, 500)

stopifnot(
  length(a) == 12L, length(b) == 12L,
  sum(a) == 340, sum(b) == 770,
  all(a >= 0), all(b >= 0)
)

mean_diff <- function(a_values, b_values) {
  mean(b_values) - mean(a_values)
}
raw_diff <- mean_diff(a, b)

# Giữ denominator, chỉ giới hạn revenue per user ở 100.
cap_diff <- mean_diff(pmin(a, 100), pmin(b, 100))

# Bỏ một min và một max trong MỖI nhóm.
trim_1_each <- function(v) {
  sort(v)[2:(length(v) - 1)]
}
trim_diff <- mean_diff(trim_1_each(a), trim_1_each(b))

# Influence diagnostic, không phải primary ITT:
b_without_max <- b[-which.max(b)]
influence_diff <- mean_diff(a, b_without_max)

# Chỉ là kịch bản data correction có bằng chứng, KHÔNG
# tự động dùng nếu chưa xác minh lỗi:
b_if_corrected <- b
b_if_corrected[which.max(b_if_corrected)] <- 50
corrected_diff <- mean_diff(a, b_if_corrected)

stopifnot(
  isTRUE(all.equal(raw_diff, 430 / 12)),
  isTRUE(all.equal(cap_diff, 2.5)),
  isTRUE(all.equal(trim_diff, 3)),
  isTRUE(all.equal(
    influence_diff, 270 / 11 - 340 / 12
  )),
  isTRUE(all.equal(corrected_diff, -20 / 12))
)

print(c(
  raw = raw_diff,
  cap100 = cap_diff,
  trim_one_each_tail = trim_diff,
  leave_B12_out_diagnostic = influence_diff,
  hypothetical_corrected = corrected_diff
))
~~~

**Đối chiếu R/Python:** raw **+35,83**, cap100 **+2,50**, trimmed **+3,00**, bỏ B12 chẩn đoán **−3,79**, giả sử sửa B12 về 50 **−1,67**. Nếu R và Python không khớp, kiểm tra **giá trị vector, quy tắc cap/trim, n và đơn vị tiền**, trước khi hỏi về khác biệt thuật toán.

## 27. Các lựa chọn robust khác: phương pháp nào hợp mục tiêu?

| Phương pháp | Có thể hữu ích khi | Rủi ro diễn giải |
| --- | --- | --- |
| **Mean raw + phương sai phù hợp** | Mục tiêu là **tổng doanh thu kỳ vọng**, dữ liệu đáng tin | Heavy tail có thể làm SE lớn, đòi sample size/giả định |
| **Capped/winsorized mean** | Cần KPI ít bị một số user cực lớn chi phối | Đo **capped revenue**, không còn raw business revenue |
| **Trimmed mean** | Quan tâm phần “trung tâm” của phân phối | Bỏ những khách high-value có thể chính là hiệu ứng thật |
| **Median/quantile effect** | Quan tâm typical user hoặc phân phối | Không đo trực tiếp mean/tổng doanh thu |
| **log1p(R)** | Quan tâm biến động tương đối, R≥0 | Effect trên thang log, không tự bằng thay đổi mean R |
| **Huber/M-estimators** | Muốn giảm influence của giá trị lớn | Estimand/điều chỉnh và độ bất định cần mô tả rõ |
| **CUPED/ANCOVA với pre-t0 revenue** | Có biến dự báo mạnh **trước assignment** để tăng precision | Không thay thế data quality; điều chỉnh phải fit đúng design |
| **Bootstrap/randomization inference** | Cần đánh giá uncertainty phù hợp thiết kế | Không tự sửa lệch measurement, bias chọn mẫu hay interference |

**Khi doanh nghiệp quyết định theo doanh thu thực không giới hạn**, raw mean vẫn đáng quan tâm. Hướng xử lý có thể là **thu thập thêm dữ liệu/giảm phương sai bằng covariate trước treatment**, song song báo capped sensitivity — không mặc định cap là “phiên bản sạch” của raw.

CUPED thường điều chỉnh mean outcome bằng một biến trước thử nghiệm tương quan với outcome, ví dụ:

\[
R_i^{\mathrm{adj}}
=R_i-\theta(X_i-\bar X_{\mathrm{ref}}).
\]

Chọn và ước lượng \(\theta\) theo cách không gây leakage/hậu nghiệm không kiểm soát, giữ đúng randomization và có SE/CI tương ứng. CUPED **không cho phép xóa outlier thật** hoặc giải quyết fraud/duplicate events nếu measurement sai.

## 28. Quy tắc lựa chọn ngoại lệ có thể tự tạo false discovery

Giả sử nhóm thử hàng chục biến thể:

- Cap ở 50, 60, 75, 100, 150.
- Trim 1%, 5%, 10% mỗi phía.
- Bỏ top user, top 3 users, những người có R>200.
- Chỉ phân tích purchasers, người truy cập mobile, người chưa refund.
- Thử cả t-test, Mann–Whitney, bootstrap và hồi quy với vài tập covariate.

Nếu chỉ báo **phương án có p-value nhỏ nhất**, đây là **researcher degrees of freedom / multiple testing**. Những phương án này không độc lập, nhưng việc tìm kiếm rộng vẫn làm kết luận quá lạc quan nếu không có kế hoạch.

Thực hành tốt:

1. **Đăng ký primary estimand và data cleaning** trước khi xem outcome theo nhánh.
2. Chọn ít phương án sensitivity có **cơ chế cụ thể**: đo sai, heavy tail, missing, eligibility, interference.
3. Báo **toàn bộ lưới phương án đã thử**, bao gồm phương án làm hiệu ứng nhỏ hoặc đảo dấu.
4. Gắn nhãn **confirmatory** với phân tích pre-specified và **exploratory** với phân tích phát sinh sau.
5. Nếu muốn thay primary ở nghiên cứu sau, **đưa rule vào thiết kế A/B tiếp theo**, không viết lại lịch sử như đã định trước.

**Không kết luận “robust” chỉ vì mọi phương án đã chọn có cùng dấu**, nếu chúng đều bỏ vùng dữ liệu tạo tác động thật hoặc đều dùng cùng lỗi pipeline.

## 29. Một ma trận quyết định khi ước lượng không ổn định

| Tình huống | Diễn giải | Hành động phân tích |
| --- | --- | --- |
| Raw và cap gần nhau; data audit sạch | Ít lệ thuộc vào tail theo grid đã chọn | Báo cả hai cùng uncertainty và limitations |
| Raw lớn, cap/trim gần 0 | Kết quả tập trung ở tail | Audit giao dịch lớn, theo dõi top-user share, cần thêm dữ liệu |
| Raw dương, corrected measurement có chứng cứ đảo dấu | Lỗi nguồn làm sai primary | Sửa nguồn, rerun toàn bộ metrics và kiểm tra cohort |
| Chỉ loại user hậu t0 mới có ý nghĩa | Kết luận dễ chịu selection bias | Không dùng làm primary; giữ ITT và ghi analysis exploratory |
| Attrition khác nhau giữa nhánh | Outcome có thể MNAR và selection | Kiểm tra pipeline, bounds/sensitivity, design mới nếu cần |
| Chỉ có vài cluster độc lập | CI người dùng độc lập vô nghĩa | Dùng cluster-aware inference hoặc thừa nhận chưa đủ precision |
| Kết quả dương nhưng guardrail xấu | Có thể không đáng rollout | Đánh giá expected utility, tồn kho, hủy, dịch vụ |

### Có nên rollout vì raw +35,83?

Trong bộ **12 người/nhánh**, chưa nên khuyến nghị rollout chỉ từ raw mean: một user B chiếm khoảng 65% tổng doanh thu B, các estimand robust cho hiệu ứng nhỏ và còn khả năng lỗi dữ liệu cần xác minh. **Không biết dấu và độ bất định của tác động raw thật trong quần thể** từ bộ minh họa này.

Quyết định có thể là: **đối soát B12**, xác nhận rule và provenance, thu thêm dữ liệu theo thiết kế, chọn metric chính nhất quán với mục tiêu kinh doanh và báo uncertainty đúng đơn vị. Nếu doanh nghiệp quan tâm tổng doanh thu, đừng đơn giản tuyên bố capped uplift mới chính là uplift thật.

## 30. Kết luận theo ngưỡng kinh doanh: không chỉ dấu hiệu ứng

Giả sử trước khi chạy test, nhóm quản lý đặt ngưỡng **tăng ít nhất +10 đơn vị doanh thu/người** để bù chi phí triển khai và các rủi ro vận hành. Trong bảng:

- Raw uplift **+35,83** vượt ngưỡng 10 về **point estimate**.
- Cap100 uplift **+2,50** không vượt ngưỡng — **nhưng là capped metric khác**.
- Trimmed mean uplift **+3,00** không vượt ngưỡng — cũng là **estimand khác**.
- Kịch bản nếu B12 là lỗi đã xác minh cho kết quả **−1,67**.

Vì các chỉ số khác estimand, không được áp thẳng cùng ngưỡng lợi ích **+10 của raw revenue** lên capped/trimmed rồi kết luận về **lợi ích tài chính thật** mà không có cầu nối mô hình hóa.

Một báo cáo quyết định tốt cần:

1. Xác định **đại lượng quyết định** (raw incremental revenue, net profit, guardrail, rủi ro).
2. Nêu ước lượng chính và **CI/độ bất định theo thiết kế**.
3. Xác định dữ liệu còn **chưa kiểm chứng chất lượng**.
4. Báo cách kết luận thay đổi khi áp các rule, trong phạm vi từng estimand.
5. Nêu **chi phí sai quyết định**, không chỉ xác suất thắng theo thống kê.
6. Đề xuất **thu thêm mẫu hoặc chạy lại** nếu thiếu dữ liệu để phân biệt hiệu ứng thật và tail noise.

**Đừng biến sự thiếu ổn định thành việc âm thầm đổi KPI.** Nếu phải đổi metric chính vì tail rất lớn, cần một phiên bản protocol và một thí nghiệm/đánh giá kế tiếp được thiết kế rõ.

## 31. Quy trình kiểm tra độ nhạy có thể kiểm toán

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và estimand ITT"] --> B["Chốt randomization unit, cohort, 7-day outcome"]
    B --> C["Audit assignment, SRM, identity và maturity"]
    C --> D["Kiểm tra revenue event → booking → user"]
    D --> E{"Ngoại lệ là lỗi nguồn đã xác minh?"}
    E -->|"Có"| F["Sửa dữ liệu từ chứng cứ, giữ lineage"]
    E -->|"Không/chưa rõ"| G["Giữ raw và nêu trạng thái cần điều tra"]
    F --> H["Primary ITT với định nghĩa metric cố định"]
    G --> H
    H --> I["Sensitivity grid: cap, trim, leave-one-out, missing"]
    I --> J["Đánh giá uncertainty theo unit/cluster"]
    J --> K{"Kết luận có ổn định và data quality đủ tốt?"}
    K -->|"Có"| L["Báo hiệu quả, guardrail và quyết định có điều kiện"]
    K -->|"Không"| M["Điều tra tail/selection, thu thêm dữ liệu, sửa design"]
    M --> L
    L --> N["Lưu snapshot, rule version, exclusions, code và readout"]
~~~

**Dấu vết tái lập:** mỗi version phải có data snapshot, experiment id, date/as_of, danh sách rule, timestamp xác nhận lỗi, số user bị ảnh hưởng theo arm, các metric và CI, và người phê duyệt thay đổi. Nếu dùng dữ liệu tài chính, cần version của mapping tiền tệ/refund.

## 32. Bảng báo cáo mẫu cho nhóm sản phẩm và lãnh đạo

| Nội dung | Số liệu hoặc ghi chú cần công bố |
| --- | --- |
| Thử nghiệm | Giao diện gợi ý sản phẩm, assignment A/B |
| Đơn vị và cohort | 24 người giả định, 12/arm, outcome trưởng thành 7 ngày |
| Primary ITT mean revenue | A **28,33**, B **64,17**, B−A **+35,83 đơn vị/người** |
| Revenue top user | A max **100**, B max **500** |
| Top-user share | A **29,41%** tổng A, B **64,94%** tổng B |
| Capped sensitivity | Với cap100: **+2,50 đơn vị/người**, khác estimand |
| Trimmed sensitivity | Bỏ 1 nhỏ nhất và 1 lớn nhất/arm: **+3,00** |
| Median contrast | **+5,00** |
| Any-booking contrast | A **75%**, B **83,33%**, **+8,33 đpt** |
| Influence diagnostic | Nếu tạm bỏ B12: **−3,79**, không phải primary ITT |
| Lỗi đo đã xác minh? | **Chưa có bằng chứng**, không sửa 500 thành 50 ở bảng chính |
| Hypothetical correction scenario | Nếu B12 thật là 50: **−1,67**, cần source verification |
| Độ bất định | Không khẳng định CI chắc chắn với 12/arm heavy tail; cần đánh giá phù hợp |
| Khuyến nghị | Audit nguồn B12, bảo toàn protocol, mở rộng mẫu/validation trước rollout |

### Đoạn kết luận mẫu

> “Trong ví dụ A/B giả định với 12 người được gán mỗi nhánh, chênh lệch mean revenue/user theo assignment là **+35,83 đơn vị tiền/người**. Tuy nhiên **một user B đóng góp gần 65%** tổng doanh thu nhánh đó. Khi giới hạn revenue/user ở 100 theo một metric sensitivity, chênh lệch chỉ còn **+2,50**; trimmed mean cho **+3,00**. Những con số này không ước lượng cùng một tham số. Chưa có chứng cứ B12=500 là lỗi đo, nên không được xóa hoặc sửa giá trị chỉ vì bất thường. Nhóm cần đối soát giao dịch, đánh giá độ bất định và thu thêm dữ liệu trước khi sử dụng kết quả làm căn cứ rollout.”

## 33. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Loại mọi R lớn hơn một percentile chỉ vì “ngoại lệ” | Bỏ cả giá trị kinh doanh hợp lệ | Phân biệt lỗi đo với tail tự nhiên |
| Chỉ bỏ người R=500 ở B | Phá so sánh theo randomized cohort | Chỉ dùng leave-one-out làm influence diagnostic |
| Thấy dữ liệu sai nhưng xóa user thay vì sửa booking | Mẫu số/estimand bị đổi | Correct đúng transaction rồi reaggregate user |
| Cap ở event thay vì per user | Người nhiều booking vẫn có đóng góp lớn | Chốt metric unit và cap tại user-level nếu muốn |
| Dùng 500 nhưng không kiểm tra currency/duplicate | Measurement artifact biến thành uplift | Audit invoice, payment_id, booking_id, FX |
| Loại R=0 để “giảm noise” | Đổi revenue per randomized user thành revenue among purchasers | Giữ 0 hợp lệ trong ITT |
| Điền R=0 cho missing outcome | Tạo bias khi logging không đầy đủ | Phân biệt zero/NA và đánh giá missingness |
| Đổi primary từ mean sang median sau khi xem kết quả | Selective reporting | Chốt primary, báo median là bổ sung |
| Gọi capped mean là “mean thực sau cleaning” | Nhầm estimand | Đặt tên capped metric rõ ràng |
| Dùng post-treatment fraud flag để loại không kiểm tra | Selection do treatment/recording | Xem timestamp, cơ chế gắn cờ, sensitivity |
| Thử nhiều cap rồi chỉ chọn cap cho p-value nhỏ | Multiple testing/analyst degrees of freedom | Pre-specify hoặc báo toàn bộ lưới |
| Xem bootstrap là thuốc chữa heavy tail cỡ mẫu nhỏ | CI có thể thiếu coverage | Nêu giả định, sample size, tail influence |
| Resample session khi randomize user | SE bị đánh giá thấp | Resample/suy luận đúng unit và cụm |
| Không báo n theo arm sau mỗi rule | Không thấy population bị đổi | Audit flow, exclusions by arm |
| Chỉ nhìn uplift tương đối | Baseline nhỏ làm % dễ gây hiểu nhầm | Báo mức tuyệt đối và unit |
| Bỏ guardrail vì revenue tăng | Quyết định có thể gây hại | Báo hủy/hoàn tiền/tồn kho/CS và chi phí |
| Dùng data correction giả định như sự thật | Hợp thức hóa can thiệp dữ liệu | Gắn nhãn scenario, đòi chứng cứ nguồn |
| Áp cùng threshold tài chính cho capped/trimmed metric | Quyết định lẫn mục tiêu | Viết rõ target estimand/utility |

## 34. Bài tập thực hành độc lập

### Đề bài

Một thí nghiệm **giả định khác** phân ngẫu nhiên **8 người vào A** và **8 người vào B**, tất cả đã đủ cửa sổ quan sát. Doanh thu/người (đơn vị tiền giống nhau) được liệt kê **đúng thứ tự trong từng arm**:

| User trong arm | A | B |
| ---: | ---: | ---: |
| 1 | 0 | 0 |
| 2 | 0 | 10 |
| 3 | 20 | 20 |
| 4 | 20 | 30 |
| 5 | 40 | 40 |
| 6 | 40 | 50 |
| 7 | 60 | 60 |
| 8 | 100 | 300 |

Không có thông tin xác minh giá trị **300** là lỗi. Không cộng bộ dữ liệu này với ví dụ 24 người ở phần chính.

**Yêu cầu:**

1. Tính tổng R, mean mỗi nhánh và **raw ITT mean difference B−A**.
2. Nếu dùng capped metric tại **c=100**, tính mean và chênh mới.
3. Nếu trim **một giá trị thấp nhất và một cao nhất trong mỗi arm**, tính trimmed mean và chênh.
4. Nếu tạm bỏ **riêng user B8=300**, tính difference và giải thích vì sao không dùng nó làm primary.
5. Nếu invoice audit thực sự chứng minh **B8=300 là lỗi, doanh thu đúng phải là 30**, tính lại primary trên đủ 8 người mỗi arm. Giải thích khác với câu 4.
6. Tính **tỷ lệ user có R>0** trong mỗi arm và chênh bằng điểm phần trăm.
7. Nếu ngưỡng lợi ích trên **raw revenue thật** là +10 đơn vị/người, có thể lấy kết quả cap100 so trực tiếp như bằng chứng “raw treatment không đạt +10” không? Vì sao?
8. Nêu ít nhất **bốn trường dữ liệu** và **hai kiểm tra thiết kế** cần có trước khi kết luận revenue 300 là hợp lệ hay sai.

### Gợi ý tự kiểm

Trong bài này **đừng xóa user ngay** khi thấy 300. Hãy tính raw trước, sau đó tách rõ **chỉ số capped**, **trimmed metric**, **influence diagnostic** và **correction nếu có xác minh nguồn**. Các phương án có thể cho kết luận trái dấu mà vẫn đúng về số học vì chúng trả lời những câu hỏi khác nhau.

## 35. Tự đối chiếu bài tập

**Câu 1.** A tổng:

\[
0+0+20+20+40+40+60+100=\mathbf{280},
\qquad \bar R_A=280/8=\mathbf{35}.
\]

B tổng:

\[
0+10+20+30+40+50+60+300=\mathbf{510},
\qquad \bar R_B=510/8=\mathbf{63,75}.
\]

**Raw chênh:**

\[
\boxed{\widehat\Delta_{\mathrm{raw}}=63,75-35
=\mathbf{+28,75}.}
\]

**Câu 2.** Cap100: A giữ nguyên **280/8=35**; B đổi 300→100 nên tổng \(510-300+100=\mathbf{310}\), mean **38,75**. Chênh:

\[
\boxed{\widehat\Delta_{\mathrm{cap100}}=38,75-35
=\mathbf{+3,75}.}
\]

**Câu 3.** Trim một min và một max mỗi arm:

- A bỏ 0 và 100: tổng \(280-100=\mathbf{180}\), n=6, mean **30**.
- B bỏ 0 và 300: tổng \(510-300=\mathbf{210}\), n=6, mean **35**.
- Chênh trimmed **+5 đơn vị/người**.

**Câu 4.** Nếu tạm bỏ **chỉ B8=300**, B còn 7 user và tổng 210, mean **30**; A vẫn mean 35:

\[
\boxed{\widehat\Delta_{-B8}=30-35=\mathbf{-5}.}
\]

Đây là **influence diagnostic**; xóa một user vì outcome lớn sau assignment **không phải** quy tắc primary ITT hợp lệ.

**Câu 5.** Nếu có **chứng cứ xác nhận lỗi** và doanh thu B8 đúng là 30, B vẫn có **8 user**, tổng đúng \(510-300+30=\mathbf{240}\), mean **30**. Chênh primary đã sửa **−5**. Kết quả cùng số với câu 4 **chỉ là sự trùng hợp trong bộ số này**: một cách có denominator 7, một cách giữ denominator 8 nhưng giá trị đúng thay đổi; chúng có bản chất và quần thể khác nhau.

**Câu 6.** A có **6/8=75%** user R>0; B có **7/8=87,5%**, chênh **+12,5 điểm phần trăm**. Đây là metric nhị phân khác raw revenue; nếu revenue net có thể bằng 0 dù đã booking, cần định nghĩa conversion riêng.

**Câu 7.** Không. Cap100 đo **E[min(R,100)]**, còn ngưỡng kinh doanh +10 được đặt cho **raw revenue**, hai đại lượng khác nhau. Capped result nhỏ là bằng chứng raw mean nhạy phần đuôi; chưa tự chứng minh raw incremental business value nhỏ hơn +10.

**Câu 8.** Ví dụ trường cần có: canonical_user_id, assigned_variant/assigned_at, booking_id, invoice/payment_id, gross/net amount, currency, exchange rate, refund, event_ts, recorded_at, source_complete. Kiểm tra thiết kế: **assignment và eligibility có trước outcome**, **SRM theo assignment**, cùng cửa sổ đủ bảy ngày, join không nhân dòng, xử lý missing ổn định và không có interference đáng kể.

## 36. Checklist bàn giao kết quả A/B có ngoại lệ hoặc rule loại dữ liệu

- [ ] **Primary estimand** được chốt: revenue/user, booking conversion, net revenue hay metric khác.
- [ ] Randomization unit, analysis unit, canonical ID, t0 và phiên bản treatment rõ ràng.
- [ ] Mỗi user có đúng một assignment và outcome được gộp đúng grain.
- [ ] Cohort đủ cửa sổ theo dõi, nguồn tài chính/booking COMPLETE, không đếm event trùng.
- [ ] Không gán missing revenue thành zero khi chưa chứng minh thật sự không có booking.
- [ ] Có báo **raw distribution, percentiles, max, tail share và n theo arm**.
- [ ] Các giá trị cực đoan được phân loại **legitimate/verified error/unresolved** dựa trên nguồn có chứng cứ.
- [ ] Sửa lỗi đo ở **đúng transaction**, giữ lineage và denominator của user nếu còn đủ điều kiện.
- [ ] Không loại user chỉ vì tăng/giảm effect hoặc p-value.
- [ ] Exclusion rule theo **pre-treatment eligibility** có timestamp và áp nhất quán.
- [ ] Không dùng outcome/click/session length hậu treatment làm bộ lọc primary không có nhận diện.
- [ ] Đã kiểm tra SRM trên assignment và attrition qua từng tầng dữ liệu.
- [ ] Có bảng số user bị loại và nguyên nhân **riêng từng arm**.
- [ ] Sensitivity grid được định nghĩa trước hoặc ghi rõ phần khám phá sau.
- [ ] Capping/trimming có ngưỡng, đơn vị, cách làm tròn, hướng đuôi và estimand rõ.
- [ ] Báo raw, capped, trimmed, median và influence **không trộn ý nghĩa**.
- [ ] Có bảng leave-one-out toàn bộ user/đơn vị phù hợp, không chỉ người thuận kết luận.
- [ ] Các kịch bản data correction chưa xác minh được **gắn nhãn giả định**.
- [ ] Đã tính SE/CI/uncertainty phù hợp với user/cluster và phân phối heavy tail.
- [ ] Nếu bootstrap, đã kiểm tra khả năng một số outlier chi phối và giới hạn mẫu nhỏ.
- [ ] Không dùng nhiều phép thử để chọn kết quả thuận lợi nhất mà không công bố.
- [ ] Có guardrail và đánh giá **lợi ích thực tế**, không chỉ p-value/uplift.
- [ ] Có phân biệt kết luận theo **raw revenue** với kết luận theo **metric capped/trimmed**.
- [ ] Mọi rule, data snapshot, phiên bản metric/code và quyết định có thể tái lập.

**Ghi nhớ:** Một outlier có thể là lỗi cần sửa, nhưng cũng có thể là khách hàng có giá trị thật. Một exclusion rule có thể là bước xác định eligibility hợp lệ, nhưng cũng có thể vô tình chọn mẫu dựa trên hậu quả của treatment. Khi đọc kết quả A/B test, hãy hỏi **“ta đang đo đúng gì, ai còn trong mẫu, quy tắc có được chọn trước khi nhìn kết quả không, và quyết định thay đổi tới đâu?”**. Độ nhạy lớn không tự chứng minh không có tác động; nó cho biết bằng chứng còn phụ thuộc vào đuôi phân phối, chất lượng đo lường hoặc lựa chọn phân tích. Báo cáo đầy đủ các phương án, xác minh dữ liệu và đánh giá độ bất định là nền tảng cho khuyến nghị kinh doanh có căn cứ.
