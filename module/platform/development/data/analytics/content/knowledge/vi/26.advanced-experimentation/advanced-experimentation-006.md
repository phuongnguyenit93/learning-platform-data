# Phân biệt thiết kế có thời hạn cố định với kiểm định tuần tự

> **Nguyên tắc:** Với **thiết kế có thời hạn cố định** (*fixed-horizon*), nhóm nghiên cứu xác định trước cỡ mẫu/điểm kết thúc và thực hiện phép kiểm định xác nhận theo kế hoạch tại thời điểm đó. Với **kiểm định tuần tự** (*sequential testing*), dữ liệu được đánh giá ở nhiều thời điểm và có thể dừng sớm hoặc tiếp tục **theo ranh giới quyết định đã thiết kế để kiểm soát sai lầm**. Điểm khác biệt không phải “mở dashboard bao nhiêu lần”, mà là **quy tắc sử dụng kết quả để quyết định và phân phối tham chiếu của phép suy luận**. Lấy p-value thông thường, xem liên tục rồi dừng ngay khi `p<0{,}05` thường **không còn bảo đảm mức sai lầm 5%** mà người phân tích tưởng mình đang áp dụng.

Bài thuộc chương **Thử nghiệm nâng cao** của module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở đây ta tập trung vào quyết định **khi nào được xem kết quả, khi nào được phép dừng và điều gì còn có thể suy ra sau khi dừng**.

**Kết quả học tập:** Sau bài này, bạn có thể:

1. Phân biệt chính xác **fixed horizon**, **group-sequential** và **anytime-valid / always-valid** inference.
2. Giải thích vì sao **nhìn nhiều lần rồi chọn lần đạt p nhỏ** làm tăng rủi ro dương tính giả của **quy trình quyết định**.
3. Tính bốn lần xem trên cùng dữ liệu A/B giả định, đối chiếu kiểm định cố định 5% với hai lịch phân bổ ngân sách lỗi `\alpha` khác nhau.
4. Phân biệt **chia `\alpha` bằng Bonferroni**, **alpha-spending/group-sequential boundaries**, **confidence sequences** và **e-processes**.
5. Thiết kế lịch xem dựa trên **information fraction** và outcome đã đủ thời gian theo dõi, thay vì xem theo số sự kiện chưa trưởng thành.
6. Nhận ra những giới hạn từ **đơn vị ngẫu nhiên**, phân tầng/cụm, thời gian, thiếu dữ liệu, multiplicity, futility và guardrails.
7. Viết mã Python/R tái hiện ví dụ và một **experiment contract** nêu rõ quy tắc dừng, suy luận và tiêu chí kinh doanh.

> Tất cả số liệu trong bài là **giả định phục vụ học tập**, không phải kết quả thí nghiệm thực tế. Các ví dụ A/B hai nhóm và e-process một nhóm được nêu riêng biệt, **không cộng dồn và không dùng kết quả của ví dụ này để kết luận về ví dụ kia**.

## 1. Vấn đề thực tế: có nên dừng khi dashboard vừa “xanh”?

Giả sử một ứng dụng cho thuê thử thêm khung tóm tắt phí trong bước xác nhận đặt chỗ.

- **Control (C):** luồng xác nhận hiện hành.
- **Treatment (T):** cùng luồng, bổ sung khung tóm tắt phí.
- **Eligibility:** người dùng đủ điều kiện tại mốc trước khi bị can thiệp, có `user_id` ổn định.
- **Đơn vị ngẫu nhiên hóa:** **người dùng**, không phải phiên hay booking.
- **Primary metric:** `converted_7d` bằng 1 nếu người dùng có ≥1 booking hợp lệ trong **bảy ngày sau gán**, ngược lại bằng 0 nếu outcome được quan sát đầy đủ.
- **Estimand:** chênh lệch xác suất chuyển đổi **theo assignment** (ITT), treatment trừ control, trên quần thể eligible đã định.
- **Guardrails:** hủy, lỗi thanh toán, số yêu cầu hỗ trợ và độ trễ màn hình.
- **Ngưỡng kinh doanh giả định:** tăng ít nhất **3 điểm phần trăm** tuyệt đối để đáng cân nhắc rollout sau khi tính chi phí và rủi ro.

Nhóm sản phẩm muốn kiểm tra dữ liệu mỗi tuần. Trong một tuần sớm, dashboard hiển thị `p=0{,}036`. Câu hỏi là:

> “Vì p nhỏ hơn 0,05, có thể dừng và tuyên bố thắng không?”

**Không thể trả lời chỉ từ p.** Phải biết từ trước:

1. Nhóm có định dùng **một kiểm định tại thời điểm kết thúc cố định** không?
2. Có **nhiều lần kiểm định xác nhận** và được phép dừng sớm không?
3. Ranh giới nào đã được thiết kế cho mỗi lần xem?
4. Các quan sát đã đủ bảy ngày, có độc lập theo đơn vị gán, và outcome được ghi đầy đủ chưa?
5. Quyết định dự kiến kiểm soát **xác suất tuyên bố cải thiện sai**, hay còn các ràng buộc rủi ro khác?

Không được chọn câu trả lời (và phương pháp) **sau khi đã thấy giá trị p thuận lợi**.

## 2. Hai thiết kế: cùng giả thuyết, khác quy tắc quan sát và dừng

### 2.1. Fixed-horizon design

Với kế hoạch có thời hạn/cỡ mẫu cố định, ta chốt trước:

- `H_0`, `H_1`, phía kiểm định, `\alpha`, power và MDE;
- đơn vị được ngẫu nhiên hóa, phân bổ, quần thể đủ điều kiện;
- **cỡ mẫu hoặc tiêu chí kết thúc không phụ thuộc vào ước lượng treatment effect đang quan sát**;
- thời điểm **mở kết quả xác nhận** và cửa sổ outcome cần hoàn thành;
- metric chính, phương pháp test và CI, guardrails và multiplicity.

Ví dụ kế hoạch: **400 người đủ điều kiện mỗi nhánh**, outcome bảy ngày đầy đủ; một phép kiểm định xác nhận hai phía ở `\alpha=0{,}05` sau khi tất cả 800 người được gán và theo dõi đủ kỳ.

Nếu nhóm chỉ theo dõi **chất lượng dữ liệu và an toàn** trong quá trình thu thập, không được quyền dừng vì tín hiệu hiệu quả và không thay đổi quy tắc kết thúc theo p, phép kiểm định cuối vẫn có thể giữ ý nghĩa fixed-horizon dưới các giả định của nó. **Việc có thể xem số liệu không tự động làm test vô hiệu; việc dùng kết quả trung gian để dừng, kéo dài, đổi metric hay chọn thời điểm báo cáo mới là vấn đề cốt lõi.**

### 2.2. Sequential design

Trong một thiết kế tuần tự đúng nghĩa, ta **lập kế hoạch trước** cho phép xem và có thể ra quyết định tại một số thời điểm, ví dụ:

- Sau khi đã có 100, 200, 300 và tối đa 400 người **matured** mỗi nhánh.
- Tại mỗi lần xem, áp dụng **ranh giới hiệu quả (efficacy boundary)** và có thể cả **ranh giới vô ích (futility boundary)**.
- Có điều kiện dừng khẩn cấp vì guardrail.
- Toàn bộ quy tắc phải duy trì operating characteristics mong muốn, chẳng hạn `P(\text{báo thắng sai}\mid H_0)\leq0{,}05`.

Một thiết kế tuần tự có thể dừng **sớm hơn** nếu tín hiệu mạnh; ngược lại có thể yêu cầu **tối đa nhiều người hơn** fixed horizon để đạt power/độ chính xác mục tiêu, tùy cách chia ngân sách `\alpha`, ranh giới và phân phối hiệu ứng giả định.

### 2.3. So sánh nhanh

| Tiêu chí | Fixed-horizon | Group-sequential | Anytime-valid / always-valid |
|---|---|---|---|
| **Số lần xem hiệu quả để quyết định** | Thường **một lần** theo kế hoạch | **Một số lần** được định trước hoặc quản trị bằng lịch thông tin | Có thể theo dõi liên tục trong miền điều kiện bảo đảm |
| **Quy tắc dừng** | Tại điểm kết thúc đã chốt, ngoài các ngoại lệ an toàn | Dừng khi vượt ranh giới efficacy/futility đã thiết kế | Dừng ở thời điểm hợp lệ theo ranh giới của **e-process/CS/anytime-valid p** |
| **Mức lỗi `\alpha`** | Gắn với kiểm định cuối theo giả định | Gắn với **toàn bộ tập các lần xem** | Có bảo đảm **đồng thời theo thời gian** dưới null/giả định |
| **Ranh giới p/z** | Ví dụ p hai phía ≤0,05 tại cuối | **Phụ thuộc lần xem, số lần xem và thiết kế** | Không nhất thiết dùng một p fixed-horizon tại từng thời điểm |
| **Suy luận sau dừng sớm** | Không áp dụng cho dừng vì p không dự kiến | Cần p/CI **được điều chỉnh theo thiết kế/dừng** | Dùng khoảng/xác suất đã có tính hợp lệ tại stopping time |
| **Chi phí cơ hội** | Đơn giản, dễ vận hành | Linh hoạt, có thể tiết kiệm traffic | Linh hoạt cao nhưng khoảng/ranh giới có thể bảo thủ hoặc phức tạp |
| **Điều không tự chữa được** | Bias, logging, spillover, sai unit | **Cùng những vấn đề đó** | **Cùng những vấn đề đó** |

**“Sequential” không phải tên gọi cho quy trình liên tục chạy kiểm định fixed-horizon rồi tùy ý chọn lúc dừng.** Một thủ tục tuần tự phải được định nghĩa từ đầu hoặc thỏa một bảo đảm anytime-valid thích hợp.

## 3. Vì sao xem p-value cố định nhiều lần làm tăng sai lầm?

### 3.1. Sai lầm loại I là thuộc tính của *toàn quy trình*

Đặt null:

\[
H_0:p_T=p_C,
\]

với `p_T,p_C` là xác suất chuyển đổi của các đơn vị trong thiết kế giả định.

Một phép kiểm định tại một thời điểm với mức `\alpha=0{,}05` nhắm kiểm soát:

\[
P_{H_0}(\text{bác bỏ }H_0)\leq0{,}05
\]

trong các điều kiện áp dụng.

Nhưng nếu ta xem **K lần** và tuyên bố thắng **chỉ cần một lần** `p_k<0{,}05`, sự kiện bác bỏ là:

\[
\{\exists k\in\{1,\ldots,K\}:p_k<0{,}05\}.
\]

Đây là một **quy trình kiểm định khác** với “chỉ xem p ở lần cuối”.

### 3.2. Ví dụ về nhiều p độc lập — chỉ để thấy cơ chế

Nếu giả định có **bốn p-value độc lập, phân phối đều trên [0,1] dưới null**, thì:

\[
P(\min_{1\leq k\leq4}p_k<0{,}05)
=1-(1-0{,}05)^4
=1-0{,}95^4
=\boxed{0{,}18549375\approx18{,}55\%}.
\]

**Quan trọng:** Bốn p-value trong **thí nghiệm theo dõi tích lũy** không độc lập, vì các lần xem chia sẻ người dùng từ những đợt trước. Do đó **không** lấy 18,55% làm tỷ lệ dương tính giả chính xác cho thử nghiệm A/B tích lũy. Mức tăng lỗi thực tế phụ thuộc mốc xem, phụ thuộc theo thời gian, thống kê và quy tắc dừng; phải tính hoặc mô phỏng theo **đúng thiết kế**.

Điều đáng nhớ là: **bảo đảm 5% cho từng lần test không tự động thành bảo đảm 5% cho sự kiện “một trong nhiều lần test vượt ngưỡng”.**

### 3.3. “Peeking” nào là vấn đề?

- **Chỉ giám sát lỗi thanh toán, crash, SRM, lưu lượng, độ đầy đủ tracking** để bảo vệ hệ thống, không ra tuyên bố hiệu quả theo p: **khác** với một kế hoạch efficacy peeking.
- **Xem tác động ước lượng nhưng không cho phép bất kỳ quyết định nào dựa trên tác động đó, cũng không đổi quy trình**, rồi luôn test đúng một lần cuối: có thể vẫn giữ fixed-horizon inference nếu tuân thủ thực sự.
- **Dừng khi p vừa nhỏ; kéo dài khi p chưa nhỏ; chọn subgroup có p nhỏ; đổi metric hay loại người theo p**: đây là **data-dependent selection/stopping** và cần phương pháp khác hoặc công bố là khám phá.

Để tránh vô tình thay đổi, nhóm có thể **ẩn kết quả efficacy chưa đến lần xem được phép**, chỉ hiện dashboard chất lượng/guardrail cho người vận hành.

## 4. Ví dụ chính: bốn lần xem cùng một A/B theo người dùng

Giả sử chúng ta có **một thí nghiệm giả định**, hai nhánh ngẫu nhiên hóa theo user, kết quả nhị phân `converted_7d` được đo đầy đủ và mỗi user đóng góp đúng một quan sát. Dữ liệu được tích lũy qua bốn mốc.

| Lần xem `k` | User/nhánh đã đủ 7 ngày `n_k` | Control chuyển đổi `x_{C,k}` | Treatment chuyển đổi `x_{T,k}` | Chênh lệch tuyệt đối |
|---|---:|---:|---:|---:|
| **1** | 100 | 20 | 25 | **+5,00 điểm phần trăm** |
| **2** | 200 | 40 | 58 | **+9,00 điểm phần trăm** |
| **3** | 300 | 60 | 83 | **+7,67 điểm phần trăm** |
| **4** | 400 | 80 | 109 | **+7,25 điểm phần trăm** |

**Đây là số đếm tích lũy**, không phải bốn mẫu độc lập. Ví dụ:

- Từ lần xem 1 đến lần 2, mỗi nhánh có **100 user mới**; control tăng **20** converted, treatment tăng **33** converted.
- Từ lần 2 tới lần 3, control tăng **20**, treatment tăng **25**.
- Từ lần 3 tới lần 4, control tăng **20**, treatment tăng **26**.

Mọi mốc đã giả định người dùng có **đủ thời gian quan sát**. Nếu ngoài thực tế một số user mới được gán chưa đủ bảy ngày, không được tự dùng bảng tích lũy kiểu này mà không áp dụng quy tắc maturity nhất quán theo assignment.

### 4.1. Thống kê z hai tỷ lệ dưới null tại mỗi mốc

Với từng lần xem `k`, đặt:

\[
\hat p_{C,k}=\frac{x_{C,k}}{n_k},\qquad
\hat p_{T,k}=\frac{x_{T,k}}{n_k},\qquad
\hat\Delta_k=\hat p_{T,k}-\hat p_{C,k}.
\]

Nếu dùng **kiểm định hai tỷ lệ xấp xỉ theo hai nhóm user độc lập**, dưới `H_0:p_T=p_C`:

\[
\hat p_{\mathrm{pool},k}
=\frac{x_{T,k}+x_{C,k}}{2n_k},
\]

\[
SE_{0,k}
=\sqrt{
\hat p_{\mathrm{pool},k}
(1-\hat p_{\mathrm{pool},k})\frac{2}{n_k}
},
\quad
z_k=\frac{\hat\Delta_k}{SE_{0,k}}.
\]

P-value hai phía xấp xỉ là:

\[
p_k=2\bigl(1-\Phi(|z_k|)\bigr).
\]

### 4.2. Tính cụ thể ở mốc cuối

Tại `n_4=400` mỗi nhánh:

\[
\hat p_{C,4}=80/400=0{,}20,\qquad
\hat p_{T,4}=109/400=0{,}2725,
\]

\[
\boxed{\hat\Delta_4=0{,}2725-0{,}20=0{,}0725
=+7{,}25\text{ điểm phần trăm}}.
\]

Tỷ lệ gộp:

\[
\hat p_{\mathrm{pool},4}
=\frac{80+109}{800}
=\frac{189}{800}=0{,}23625.
\]

Sai số chuẩn dưới null:

\[
SE_{0,4}
=\sqrt{0{,}23625(0{,}76375)
\left(\frac1{400}+\frac1{400}\right)}
\approx0{,}03004.
\]

\[
z_4\approx\frac{0{,}0725}{0{,}03004}
\approx2{,}414,\qquad
p_4\approx\boxed{0{,}0158}.
\]

### 4.3. Cùng dữ liệu, những p-value khác nhau theo lần xem

| Mốc | `n` mỗi nhánh | Hiệu ứng điểm phần trăm | `z` hai phía (dấu dương) | `p` xấp xỉ |
|---|---:|---:|---:|---:|
| **1** | 100 | +5,00 | **0,847** | **0,397** |
| **2** | 200 | +9,00 | **2,093** | **0,0364** |
| **3** | 300 | +7,67 | **2,204** | **0,0275** |
| **4** | 400 | +7,25 | **2,414** | **0,0158** |

Ở mốc 2, 3 và 4, p nhỏ hơn 0,05. **Điều này không tự cho phép dừng ở mốc 2** nếu kế hoạch chỉ công nhận mốc 4, hoặc nếu quy trình bốn lần xem có ranh giới nghiêm hơn.

**Không biết treatment có tác động thật hay không chỉ từ bảng số dựng**; chúng ta chỉ đang so cách dùng cùng một chuỗi dữ liệu dưới những thiết kế suy luận khác nhau.

## 5. Cách đọc 1: fixed-horizon có một lần kiểm định xác nhận

Giả sử **trước thí nghiệm** đã chọn:

- **400 user mỗi nhánh**, có đủ outcome bảy ngày.
- **Một lần** phân tích xác nhận tại mốc 4.
- Kiểm định hai phía, `\alpha=0{,}05`.
- Không có điều chỉnh cỡ mẫu/thời điểm dừng do p hay effect trung gian.
- Thiết kế user-level, không có phụ thuộc/interference chưa xử lý.

Khi đó, với kết quả `p_4\approx0{,}0158<0{,}05`, ta **bác bỏ null** theo phép kiểm định fixed-horizon **xấp xỉ** đã định.

Một **Wald confidence interval** minh họa cho hiệu số ở mốc cuối (dùng SE không gộp, khác với SE dưới null ở z-test) là:

\[
SE_{\Delta,4}
=\sqrt{
\frac{0{,}20(0{,}80)}{400}
+\frac{0{,}2725(0{,}7275)}{400}
}
\approx0{,}02993.
\]

\[
CI_{\mathrm{Wald},95\%}
\approx0{,}0725\pm1{,}96(0{,}02993)
\approx\boxed{[0{,}0138;\ 0{,}1312]}.
\]

Tức xấp xỉ **+1,38 đến +13,12 điểm phần trăm**. Đây là **CI fixed-horizon xấp xỉ**, không phải confidence sequence và không tự bảo đảm coverage nếu sau đó ta chọn thời điểm báo cáo linh hoạt theo dữ liệu.

Đáng chú ý, CI chứa những giá trị **nhỏ hơn ngưỡng kinh doanh +3 điểm phần trăm**. Có bằng chứng thống kê cho hiệu ứng khác 0 theo mô hình kiểm định không đồng nghĩa đã chứng minh đủ lợi ích kinh tế.

**Không được lựa chọn fixed-horizon sau khi đã có kế hoạch hoặc hành vi dừng sớm theo p:** nếu nhóm ra quyết định tại bất kỳ mốc nào có p nhỏ, phải đánh giá **toàn bộ chính sách dừng**. Không thể hồi tố nói “lần trước chỉ xem cho vui” nếu thực sự đã có quyền hành động theo kết quả đó.

## 6. Cách đọc 2: bốn lần kiểm định có điều chỉnh Bonferroni

Giả sử **trước khi thu dữ liệu**, nhóm chốt **bốn lần xem xác nhận**, mỗi lần có thể dừng và báo thành công. Để bảo đảm xác suất **có bất kỳ bác bỏ sai nào** không quá 5%, một cách **đơn giản và bảo thủ** là chia:

\[
\alpha_{\mathrm{total}}=0{,}05,\qquad K=4,
\]

\[
\boxed{\alpha_k=\frac{0{,}05}{4}=0{,}0125
\quad\text{cho mỗi lần }k}.
\]

Quy tắc: Chỉ tuyên bố hiệu quả tại một lần xem nếu `p_k\leq0{,}0125` (giả sử mỗi p-value riêng lẻ là p hợp lệ/super-uniform dưới null cho đúng thiết kế). Xác suất mắc lỗi loại I trong **bất kỳ** lần nào được chặn bằng **union bound**:

\[
\begin{aligned}
P_{H_0}\left(\exists k:p_k\leq\alpha_k\right)
&\leq\sum_{k=1}^{4}P_{H_0}(p_k\leq\alpha_k)\\
&\leq\sum_{k=1}^{4}\alpha_k
=\boxed{0{,}05}.
\end{aligned}
\]

**Quan trọng:** Bất đẳng thức union bound **không cần các p-value độc lập**. Vì các lần xem tích lũy chia sẻ dữ liệu, quy tắc này có thể **bảo thủ**, nhưng là ví dụ dễ kiểm toán về cách kiểm soát mức lỗi của cả lịch xem.

### 6.1. So kết quả với ranh giới bốn lần xem

| Mốc | P-value xấp xỉ | Ngưỡng Bonferroni `0,0125` | Đạt ranh giới? |
|---|---:|---:|---|
| 1 | 0,397 | 0,0125 | **Không** |
| 2 | 0,0364 | 0,0125 | **Không** |
| 3 | 0,0275 | 0,0125 | **Không** |
| 4 | 0,0158 | 0,0125 | **Không** |

Vậy **không có lần xem nào đủ để tuyên bố thắng** theo **thiết kế bốn lần kiểm định bằng Bonferroni**.

So với fixed-horizon một lần có `p_4<0,05`, kết luận thống kê khác nhau. **Đây không phải mâu thuẫn**: mỗi thiết kế đặt **một quy tắc quyết định khác nhau** và kiểm soát xác suất mắc lỗi trên những sự kiện khác nhau.

Đối với kiểm định hai phía dùng xấp xỉ chuẩn, `p_k\leq0{,}0125` tương đương khoảng:

\[
|z_k|\geq \Phi^{-1}(1-0{,}0125/2)
\approx\boxed{2{,}498}.
\]

Mốc cuối `z_4\approx2{,}414` chưa vượt qua ranh giới này.

**Giới hạn:** Với p z-test xấp xỉ, bảo đảm union-bound là **xấp xỉ** theo điều kiện mà từng p hợp lệ. Nếu cần mức kiểm soát nghiêm ngặt khi mẫu ít/sự kiện hiếm, phải dùng thủ tục p hợp lệ tương ứng (ví dụ kiểm định exact phù hợp thiết kế) hoặc thiết kế suy luận khác.

### 6.2. Vì sao không cứ chia đều `\alpha` là tối ưu?

Bốn ranh giới giống nhau không tận dụng sự tương quan mạnh giữa các lần xem tích lũy và có thể tốn power. Nhiều phương pháp group-sequential dùng **phân phối chung của các thống kê theo thông tin tích lũy** để thiết kế ranh giới hiệu quả hơn, nhưng cần cài đặt đúng phương pháp và giả định.

**Bonferroni bốn lần xem là một thiết kế tuần tự hợp lệ nhưng thường bảo thủ**, không đại diện cho mọi phương pháp tuần tự.

## 7. Cách đọc 3: phân bổ `\alpha` không đều theo thời điểm — minh họa alpha budget

Giả sử nhóm muốn **hạn chế tuyên bố thắng quá sớm** nhưng dành nhiều ngân sách lỗi cho mốc cuối. Xác định trước bốn tỷ phần thông tin:

\[
t=(0{,}25;\ 0{,}50;\ 0{,}75;\ 1).
\]

Chọn **đường ngân sách tích lũy minh họa**:

\[
A(t)=0{,}05t^2.
\]

Khi đó:

| Mốc | `t_k` | Ngân sách tích lũy `A(t_k)` | Phần tăng `a_k=A(t_k)-A(t_{k-1})` |
|---|---:|---:|---:|
| 1 | 0,25 | 0,003125 | **0,003125** |
| 2 | 0,50 | 0,012500 | **0,009375** |
| 3 | 0,75 | 0,028125 | **0,015625** |
| 4 | 1,00 | 0,050000 | **0,021875** |
| **Tổng các `a_k`** | | | **0,050000** |

Để có một quy tắc **dễ kiểm chứng** từ các ngân sách trên, ta có thể định trước:

\[
\text{Dừng báo thắng ở lần }k
\quad\text{nếu}\quad p_k\leq a_k.
\]

Đây là **weighted Bonferroni theo thời điểm**: union bound cho `P(\text{bất kỳ bác bỏ sai})\leq\sum_ka_k=0{,}05`, nếu mỗi p riêng hợp lệ. **Không được nhầm phép so p với `a_k` này là cách tính ranh giới Lan–DeMets / O'Brien–Fleming tiêu chuẩn.** Trong một thiết kế group-sequential alpha-spending hiện đại, các mức alpha tích lũy được dùng để giải **ranh giới qua phân phối chung của các thống kê tương quan**, không nhất thiết bằng ngưỡng p của từng bước chi tiêu riêng.

### 7.1. Áp dụng lịch `a_k` vừa định vào chuỗi số liệu

| Mốc | `p_k` xấp xỉ | `a_k` được dành | Đạt ranh giới `p_k\leq a_k`? |
|---|---:|---:|---|
| 1 | 0,397 | 0,003125 | Không |
| 2 | 0,0364 | 0,009375 | Không |
| 3 | 0,0275 | 0,015625 | Không |
| 4 | **0,0158** | **0,021875** | **Có** |

Lịch chia đều `0{,}0125` **không** dừng ở mốc 4; lịch dành phần `\alpha` lớn hơn cho mốc cuối **có** dừng ở mốc 4. Cả hai đều có thể kiểm soát tổng lỗi ≤5% bằng union bound theo các giả định đã nêu.

**Không được sau khi nhìn p ở mốc 4 mới “chọn đường `t^2` vì nó cho kết luận mong muốn”.** Khi đó lập luận bảo đảm lỗi theo kế hoạch **không còn áp dụng** cho chính quy trình đã chọn kết quả thuận lợi. Muốn so các lịch thiết kế, phải làm **trước dữ liệu chính** hoặc coi phân tích sau là khám phá và kiểm chứng bằng thử nghiệm mới.

### 7.2. Alpha spending chuẩn khác phép chia ngân sách ở ví dụ

Trong group-sequential theory, một hàm chi tiêu `A(t)` mô tả xác suất lỗi loại I **tích lũy cho tới tỷ phần thông tin `t`**. Ranh giới `b_k` thường được giải sao cho:

\[
P_{H_0}(\text{vượt ranh giới lần đầu trước/tại }k)
=A(t_k),
\]

dưới phân phối chung phù hợp của các thống kê đã chuẩn hóa. Đây không phải `P(p_k\leq A(t_k)-A(t_{k-1}))` đơn giản, vì một đường có thể đã vượt ranh giới ở lần trước.

**Quy tắc union-bound ở trên là một minh họa chính xác về phân bổ ngân sách lỗi theo thời điểm**, còn ranh giới group-sequential **tối ưu hơn** cần được tính theo joint distribution, lịch thông tin, hướng kiểm định, số nhánh và phương pháp cụ thể.

## 8. Group-sequential thực tế: các dạng ranh giới hay gặp

### 8.1. Pocock-style

Đặc trưng thường thấy của ranh giới kiểu **Pocock**:

- Có các ranh giới chuẩn hóa tương đối **gần nhau qua các lần xem**.
- Cho cơ hội dừng sớm tương đối đều, đổi lại ranh giới mốc cuối thường nghiêm hơn kiểm định cố định thông thường.
- Hệ số tới hạn **không đơn giản bằng 1,96** cho từng lần xem nếu muốn kiểm soát familywise `\alpha=0,05`.

### 8.2. O'Brien–Fleming-style

Ranh giới kiểu **O'Brien–Fleming**:

- **Rất nghiêm ở các lần xem sớm**, đòi tín hiệu mạnh mới dừng vì efficacy.
- **Tiến gần ranh giới thông thường ở mốc cuối**, thường giữ power ở cuối tốt hơn so với việc dành nhiều alpha cho mốc sớm.
- Thích hợp khi muốn tránh rollout quá sớm dựa vào ít thông tin.

Các ranh giới cụ thể phụ thuộc `\alpha`, một/hai phía, số lần xem, thời điểm thông tin và tương quan giữa thống kê. **Không tự bịa một dãy p-value threshold theo tên phương pháp**; hãy dùng công cụ tính group-sequential chuyên dụng được xác minh, chốt tham số trước khi mở kết quả và lưu tài liệu thiết kế.

### 8.3. Futility boundary

Một thiết kế có thể dừng sớm vì **khả năng đạt mục tiêu ở cuối quá thấp**. Các thước đo thường gặp gồm:

- **Conditional power:** xác suất đạt ranh giới cuối, điều kiện theo hiệu ứng/giả thuyết và dữ liệu đã quan sát.
- **Predictive power / predictive probability:** tích hợp bất định về hiệu ứng theo mô hình đã chọn.

**Không nhầm** điều kiện dừng vì thiếu hiệu quả với bác bỏ null hay chứng minh equivalence.

Phân biệt hai cách xử lý futility:

- **Nonbinding futility:** nếu không dừng theo ranh giới futility trong một số trường hợp, mức lỗi hiệu quả được thiết kế vẫn có thể giữ được theo quy tắc xác định; thường đơn giản hơn để quản trị alpha.
- **Binding futility:** tính cả quy tắc dừng futility vào không gian đường đi của thiết kế; nếu thực tế bỏ qua quy tắc mà vẫn phân tích như thiết kế, operating characteristics có thể không còn như kế hoạch.

Không đưa ra kết luận “futility thì không thể gây sai lầm thống kê” nếu chưa xác định chính sách và tính lại ranh giới.

### 8.4. Lựa chọn theo rủi ro kinh doanh

Với một thay đổi UI có rủi ro thấp nhưng lưu lượng lớn, nhóm có thể muốn dừng sớm nếu hiệu ứng rất rõ. Với một thay đổi ảnh hưởng thanh toán, tiền hoặc quyền lợi khách hàng, cần cân nhắc:

- Guardrail và ngưỡng dừng khẩn cấp riêng;
- ranh giới hiệu quả **nghiêm hơn ở giai đoạn đầu**;
- đánh giá ổn định theo phân khúc, phiên bản và ngày trong tuần;
- đòi hỏi bằng chứng effect **vượt MDE thực tế**, không chỉ khác 0.

**Chiến lược quyết định cần nhất quán giữa giá trị hiệu ứng, độ bất định và chi phí sai lầm.** Một phương pháp thống kê đúng không thể tự chọn ngưỡng rollout thay cho nhóm kinh doanh.

## 9. Information fraction, thời điểm xem và độ trễ outcome

Trong thử nghiệm tuần tự, các lần xem thường được xác định bằng **tỷ phần thông tin**:

\[
t_k=\frac{\mathcal I_k}{\mathcal I_{\max}},
\]

với `\mathcal I_k` là lượng thông tin tại lần xem (thường có quan hệ với nghịch đảo phương sai ước lượng; công thức thực phụ thuộc mô hình).

Trong ví dụ đơn giản hai nhánh cân bằng, outcome nhị phân ổn định và thiết kế đồng nhất, số user **đã đủ cửa sổ theo dõi** có thể là một đại diện gần cho thông tin; do đó 100/200/300/400 người mỗi nhánh tương ứng gần các mức 25%/50%/75%/100%.

**Nhưng thông tin không luôn tỷ lệ tuyến tính với tổng số event**:

- Tỷ lệ chuyển đổi nền thay đổi mạnh theo mùa vụ hoặc thị trường.
- Randomization theo cụm nhưng số cụm chưa tăng cùng số người.
- Outcome có thời gian trễ, censoring hoặc missingness khác nhau giữa nhánh.
- Phương sai thay đổi theo phân khúc; có stratification, weighting hoặc CUPED.
- Metric là tỷ số với mẫu số thay đổi theo treatment.

### 9.1. Dùng cohort đã đủ “maturity”

Nếu `converted_7d` là primary metric, user được gán hôm qua **không có outcome bảy ngày đầy đủ**. Khi có interim look vào thời điểm `D`, chỉ nên bao gồm những assignment có đủ bảy ngày theo quy tắc đã định trước, hoặc dùng phương pháp cho outcome chưa hoàn tất được thiết kế đúng.

**Không** giữ user đã chuyển đổi sớm nhưng loại user chưa đủ bảy ngày mà chưa chuyển đổi. Đây là chọn theo outcome sau assignment, có thể tạo bias.

Một chính sách minh bạch:

\[
\text{eligible for look at }D
\iff
assigned\_at\leq D-7\text{ ngày},
\]

kèm điều kiện đo đầy đủ và cutoff thống nhất theo thời gian, không dựa vào kết quả T/C. Nếu một nhóm có lỗi tracking gây thiếu outcome, đó là vấn đề **missingness**, không tự giải bằng cutoff.

### 9.2. Những gì phải được đóng băng trước khi thu dữ liệu

- Lịch lần xem theo **information fraction** và các tolerance cho sự lệch lịch.
- Quy tắc tính eligibility, cohort maturity và user-level outcome.
- Công thức thống kê, variance, covariate adjustment/strata, một hay hai phía.
- Cách thay ranh giới khi số user/thông tin thực đến nhanh/chậm hơn dự kiến.
- Quy tắc xử lý log đến muộn, sửa dữ liệu và kết quả đã được báo.
- Người có quyền mở dashboard efficacy hoặc kích hoạt stop.

Nếu dữ liệu quan sát không khớp giả định ban đầu, nhóm phải cân nhắc **đánh giá lại thiết kế một cách minh bạch** thay vì tự tái tính mốc xem để tạo thuận lợi.

## 10. Always-valid inference: xem nhiều lần mà vẫn có bảo đảm

Group-sequential có các mốc xem được quản trị từ trước. Trong một số trường hợp, nhóm cần **giám sát liên tục** và muốn chứng minh một ranh giới còn hợp lệ **tại mọi thời điểm dừng dựa trên dữ liệu**.

Các khái niệm quan trọng:

- **Anytime-valid p-value:** một p-value hoặc quy trình p mà với mọi stopping time được phép theo giả định, xác suất báo nhỏ hơn `\alpha` dưới null không vượt quá `\alpha`.
- **Confidence sequence (CS):** một chuỗi khoảng `C_t` có tính bao phủ **đồng thời qua các thời điểm**:

\[
P_\theta(\forall t\geq1:\theta\in C_t)\geq1-\alpha.
\]

  Vì vậy, lấy khoảng tại một stopping time dựa trên dữ liệu có thể vẫn có bảo đảm thích hợp. Một **CI fixed-n 95%** tại từng mốc **không tự là** confidence sequence 95%.

- **E-value / e-process:** một đại lượng không âm hoặc một quá trình không âm được hiệu chuẩn dưới null; với điều kiện thích hợp, ngưỡng `1/\alpha` cho phép dừng dựa trên dữ liệu mà vẫn kiểm soát loại I thông qua bất đẳng thức như **Ville's inequality**.

**Không phải thuật toán nào tạo một p-value liên tục cũng có tính anytime-valid.** Tính hợp lệ phụ thuộc mô hình, filtrations, thiết kế gán và việc có dùng thông tin tương lai hay không.

## 11. Ví dụ độc lập về e-process: theo dõi một tỷ lệ Bernoulli đã biết dưới null

**Đây là bài toán khác, không phải kiểm định A/B hai tỷ lệ của mục 4.** Ta giả định có một dòng kết quả nhị phân độc lập và cùng phân phối:

\[
X_1,X_2,\ldots\overset{iid}{\sim}\operatorname{Bernoulli}(p).
\]

Mục tiêu minh họa một **simple null** `H_0:p=p_0=0{,}20` so với `H_1:p=p_1=0{,}40`, với `p_0,p_1` cố định **trước dữ liệu**.

### 11.1. Likelihood-ratio e-process

Với `S_t=\sum_{i=1}^tX_i`:

\[
E_t
=\frac{L_t(p_1)}{L_t(p_0)}
=\left(\frac{p_1}{p_0}\right)^{S_t}
\left(\frac{1-p_1}{1-p_0}\right)^{t-S_t}.
\]

Vì `p_1/p_0=2` và `(1-p_1)/(1-p_0)=0{,}6/0{,}8=0{,}75`:

\[
\boxed{E_t=2^{S_t}\times0{,}75^{t-S_t}}.
\]

Dưới `H_0` với quan sát Bernoulli độc lập, mỗi nhân tử likelihood ratio có kỳ vọng có điều kiện bằng 1:

\[
E_{p_0}
\left[
\frac{p_1^{X_t}(1-p_1)^{1-X_t}}
{p_0^{X_t}(1-p_0)^{1-X_t}}
\middle|\mathcal F_{t-1}
\right]=1.
\]

Do đó `E_t` là một **nonnegative martingale** bắt đầu ở 1 theo simple null đã nêu. Bất đẳng thức Ville cho:

\[
P_{p_0}\left(\sup_{t\geq1}E_t\geq\frac1{\alpha}\right)
\leq\alpha.
\]

Với `\alpha=0{,}05`, ranh giới là:

\[
\boxed{E_t\geq20}.
\]

### 11.2. Chuỗi dữ liệu giả định có thể theo dõi từng bước

Lấy 12 kết quả theo thứ tự:

```text
1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 1, 1
```

Có **8 thành công và 4 thất bại**. Ở mốc cuối:

\[
E_{12}
=2^8\times0{,}75^4
=256\times0{,}31640625
=\boxed{81}.
\]

Tại thời điểm thứ 9, số thành công = 5, thất bại = 4:

\[
E_9=2^5\times0{,}75^4=\boxed{10{,}125}<20.
\]

Tại thời điểm thứ 10, thành công = 6, thất bại = 4:

\[
E_{10}=2^6\times0{,}75^4
=\boxed{20{,}25}\geq20.
\]

Vì vậy một chính sách **theo dõi e-process** có thể lần đầu vượt ngưỡng 20 ở **quan sát thứ 10** đối với chuỗi này. Đây là minh họa về **quy trình dừng hợp lệ dưới simple null đã chỉ rõ**, không phải bằng chứng `p_T>p_C` trong A/B.

**Giới hạn quan trọng:**

- `p_0=0,20` là **simple null**, không phải null A/B dạng `p_T=p_C` với tỷ lệ chung **chưa biết**.
- Nếu chọn `p_1=0,40` **sau khi thấy dữ liệu**, công thức martingale có thể **mất bảo đảm**, trừ khi dùng chiến lược adaptivity/mixing được chứng minh hợp lệ.
- Nếu quan sát phụ thuộc theo người/chủ nhà/thời gian hoặc outcome bị chọn lọc, điều kiện likelihood ratio có thể không đúng.
- Muốn kiểm định A/B anytime-valid cho **hai nhánh và null phức hợp**, phải dùng **e-process/sequential test được xây riêng cho thiết kế đó**, không bê nguyên phép thử một tỷ lệ sang.

### 11.3. “e-value = 81” không đồng nghĩa “81% xác suất”

E-value không phải xác suất posterior hay p-value theo cùng thang đo. Không diễn giải `E=81` thành “81% treatment tốt”, “p=1/81” một cách mặc định cho mọi bài toán, hoặc bằng chứng đã đủ triển khai sản phẩm. Ý nghĩa của nó gắn với **cấu trúc hiệu chuẩn dưới null và quy tắc ngưỡng**.

## 12. Confidence sequence khác CI fixed horizon ra sao?

Với ước lượng tỷ lệ chuyển đổi `p` qua thời gian:

- **CI 95% fixed-n** nhắm bao phủ 95% **tại một thời điểm n đã định**, theo quy trình lặp lại mẫu ở cỡ `n`.
- **Confidence sequence 95%** nhắm bao phủ **đồng thời tại mọi thời điểm được phép**, nên chống được việc chọn thời điểm dừng sau khi thấy kết quả.

Ví dụ về một cách **bảo thủ** xây CS cho các `X_i\in[0,1]` độc lập, cùng kỳ vọng `p`, theo Hoeffding + union bound:

Chọn ngân sách lỗi:

\[
\alpha_n=\frac{6\alpha}{\pi^2 n^2},
\qquad\sum_{n=1}^{\infty}\alpha_n=\alpha.
\]

Tại `n`, Hoeffding cho ranh giới:

\[
b_n=\sqrt{
\frac{\log(2/\alpha_n)}{2n}
}
=\sqrt{
\frac{\log(\pi^2n^2/(3\alpha))}{2n}
}.
\]

Khi đó một confidence sequence minh họa là:

\[
C_n=
[\max(0,\bar X_n-b_n),\ \min(1,\bar X_n+b_n)].
\]

Vì:

\[
P\left(\exists n\geq1:\ |\bar X_n-p|>b_n\right)
\leq\sum_{n=1}^{\infty}\alpha_n
=\alpha,
\]

ta có bảo đảm bao phủ đồng thời **theo các điều kiện Hoeffding đã nêu**.

**Không nên xem khoảng Hoeffding minh họa này là lựa chọn tốt nhất cho A/B thực tế**: nó có thể rất rộng, chỉ nhắm **một tỷ lệ Bernoulli**, không phải trực tiếp chênh lệch hai nhóm. Có thể dựng CS cho A/B với phương pháp phù hợp hai nhánh, covariate/assignment và cấu trúc dữ liệu, nhưng phải kiểm tra tính hợp lệ theo thí nghiệm thực.

### 12.1. Giá của việc “được xem liên tục”

Một CS thường **rộng hơn** CI fixed-n tại một mốc vì nó trả giá cho yêu cầu bảo đảm **đồng thời trong thời gian**. Nhưng tính bảo thủ cụ thể phụ thuộc phương pháp (mixture boundary, stitching, empirical Bernstein, thiết kế gán...).

Không so bề rộng hai khoảng mà kết luận phương pháp “kém chính xác hơn” nếu bỏ qua việc **một phương pháp bảo đảm chỉ tại n cố định, còn phương pháp kia bảo đảm trên cả quá trình**.

## 13. Lưu ý về Bayesian khi có dừng linh hoạt

Trong Bayesian analysis, nếu prior và likelihood được xác định đúng, và cơ chế dừng là **ignorable** theo mô hình/quan sát đã điều kiện hóa, posterior cho tham số thường có thể được tính từ likelihood của dữ liệu đã quan sát **không cần sửa công thức chỉ vì dừng dựa trên dữ liệu**.

Tuy nhiên, điều đó **không** có nghĩa:

- Mọi posterior probability có **frequentist false-positive rate 5%** trong mọi chính sách triển khai.
- Có thể đổi prior, metric, phân khúc, quần thể hay rule dừng **sau khi thấy kết quả** mà không ảnh hưởng diễn giải.
- Có thể bỏ qua missingness, selection, interference hoặc informative stopping chưa được mô hình hóa.
- Một credible interval 95% tự là confidence sequence hoặc CI có bao phủ 95% tại mọi stopping time.

Nếu quyết định rollout muốn giới hạn tỷ lệ triển khai sai trong nhiều chiến dịch, hãy **mô phỏng operating characteristics của toàn bộ Bayesian decision policy**, kể cả thời điểm xem, prior, loss function, điều kiện dừng và các kịch bản null/alternative.

**Chọn frequentist hay Bayesian phải xuất phát từ câu hỏi và quy tắc rủi ro**, không từ mong muốn “được peek mà không phải tính lại”.

## 14. Đơn vị gán, cluster, strata và switchback vẫn là nền tảng

Một phép kiểm định tuần tự **không làm sai thiết kế ngẫu nhiên hóa trở thành đúng**. Ngay cả khi đã có p-value anytime-valid trên một mẫu IID lý tưởng, dữ liệu sản phẩm vẫn có thể vi phạm IID.

### 14.1. Randomize theo user, nhiều event cùng user

Nếu một user có 10 phiên, 3 booking, 20 click, và được gán một nhánh, đơn vị randomize vẫn là **một user**. Để kiểm định tỷ lệ chuyển đổi/user theo thời gian, cần **một outcome/user sau maturity**, không dùng 20 click làm 20 quan sát độc lập.

Khi một user vào thí nghiệm sau ngày mở thử nghiệm, xác định quy tắc gán/lần xem và các risk set theo thời gian. Không âm thầm tái randomize khi user trở lại.

### 14.2. Randomize theo host hoặc thành phố

Nếu tính năng thay đổi công cụ cho **chủ nhà**, mỗi chủ được gán một phiên bản; nhiều booking cùng host chia sẻ treatment và yếu tố nền. Lịch xem tuần tự cần phản ánh **số cụm độc lập**, sự phân bổ cụm, phương pháp uncertainty theo cụm và hiệu ứng cụm có thể thay đổi theo thời gian.

**Không** dùng e-process Bernoulli IID trên từng booking rồi gọi là kiểm định tuần tự hợp lệ cho thiết kế cluster randomization. Rất ít cụm khiến cả kiểm định thường và tuần tự khó đạt power/độ bao phủ mục tiêu.

### 14.3. Phân tầng cố định theo thị trường

Nếu cố định quota treatment/control trong mỗi thị trường, thống kê và randomization inference phải giữ **ràng buộc phân tầng**. Khi thông tin theo tầng đến không đều theo thời gian, lịch xem và trọng số quần thể cần xác định trước; không tự chuyển sang trọng số thuận lợi cho treatment.

### 14.4. Switchback và carryover

Trong thử nghiệm gán cả một thị trường vào treatment/control theo **khung thời gian**, một ngày có nhiều người dùng **không tạo nhiều đơn vị gán độc lập**. Phải tính phụ thuộc thời gian, hiệu ứng ngày trong tuần, tồn kho, trễ truyền hiệu ứng giữa khung và lịch randomize.

Một kiểm định kiểu “mỗi giờ thêm 100 sự kiện nên đủ thông tin” có thể sai cả về **đơn vị** lẫn **mức độ độc lập**, dù ranh giới tuần tự được thiết kế tinh vi.

## 15. Guardrails, stopping for safety và báo cáo không thiên lệch

### 15.1. Dừng an toàn có được không?

Nếu tính năng tạo **lỗi thanh toán nghiêm trọng**, người vận hành có thể cần dừng ngay theo chính sách an toàn. Đó là quyết định bảo vệ người dùng, **không phải tuyên bố rằng primary metric đã có tác động thống kê**.

Nên tách:

- **Safety monitoring:** crash, lỗi thanh toán, dữ liệu nhạy cảm, hủy/hoàn tiền, chỉ số hệ thống.
- **Efficacy monitoring:** tác động lên KPI chính theo lịch và ranh giới đã định.
- **Futility monitoring:** khả năng đạt mục tiêu ở cuối theo quy trình thiết kế.

Dừng vì sự cố còn có thể **cắt ngắn outcome**, làm thay đổi quần thể thực nhận treatment hoặc khiến dữ liệu missing; phân tích sau dừng phải nêu rõ điều đó. Các guardrail cũng có thể có **multiple testing / sequential monitoring** riêng, không mặc nhiên “miễn phí alpha” nếu đưa ra tuyên bố thống kê xác nhận từ chúng.

### 15.2. Khi có nhiều metric, nhiều arm và nhiều subgroup

Giả sử chạy 4 lần xem × 5 metrics × 10 phân khúc. Nếu công bố bất kỳ nơi nào đạt p<0,05 như một phát hiện xác nhận, tổng khả năng dương tính giả có thể tăng mạnh.

**Các trục multiplicity khác nhau:**

1. **Repeated looks** theo thời gian.
2. **Multiple outcomes/metrics**.
3. **Multiple treatment arms hoặc contrasts**.
4. **Subgroup exploration** và lựa chọn sau khi xem dữ liệu.
5. **Adaptive design** thay sample size, randomization probabilities hay metric.

Một ranh giới tuần tự cho **một metric và một contrast** không tự kiểm soát toàn bộ các tuyên bố ở những chiều còn lại. Phải xác định **family of hypotheses**, cấu trúc ưu tiên, gatekeeping hoặc cách điều chỉnh phù hợp.

### 15.3. Báo cáo sau một lần dừng sớm

Một bản báo cáo có kiểm toán cần ghi:

- Chính xác **thời điểm và nguyên nhân** dừng: efficacy/futility/safety/hết `n_{\max}`.
- Số user/cluster đủ điều kiện, được gán, có outcome đủ cửa sổ ở mỗi mốc.
- Ước lượng effect với **đơn vị**, CI/CS hoặc khoảng **đã điều chỉnh theo stopping** phù hợp.
- P-value thuộc **fixed-horizon** hay **sequential-adjusted**, và ranh giới đã áp dụng.
- Kết quả theo thị trường, phiên bản và guardrails được định trước; số lần xem đã thực hiện.
- Những thay đổi giữa kỳ, mức độ lệch kế hoạch, missingness và ảnh hưởng khả dĩ tới ước lượng.
- Ngưỡng kinh doanh, chi phí triển khai, lợi ích ròng và giới hạn nhân quả.

**Không chỉ in p cố định tại đúng thời điểm dừng sớm rồi gọi nó là p hợp lệ của chính sách dừng.** Sau dừng sớm, điểm ước lượng cũng có thể chịu **selection/stopping bias** (ví dụ hiệu ứng quan sát ở lần dừng đầu thường lớn hơn trung bình nếu điều kiện dừng đòi hiệu ứng vượt ngưỡng). Cần thận trọng khi báo effect size và CI.

## 16. Python: tính các lần xem, hai lịch ngân sách lỗi và CI minh họa

Đoạn code **tự chứa** dùng Python 3, NumPy, pandas và SciPy. Nó tái tạo **cùng một bộ số tích lũy** ở mục 4; các con số p là **xấp xỉ chuẩn**, không phải kiểm định exact hoặc ranh giới Lan–DeMets.

```python
import numpy as np
import pandas as pd
from scipy.stats import norm

looks = pd.DataFrame({
    "look": [1, 2, 3, 4],
    "n_per_arm": [100, 200, 300, 400],
    "control_converted": [20, 40, 60, 80],
    "treatment_converted": [25, 58, 83, 109],
})

# Đối soát các mốc tích lũy:
assert looks["look"].tolist() == [1, 2, 3, 4]
assert looks["n_per_arm"].is_monotonic_increasing
assert looks["control_converted"].is_monotonic_increasing
assert looks["treatment_converted"].is_monotonic_increasing
assert (looks["control_converted"] <= looks["n_per_arm"]).all()
assert (looks["treatment_converted"] <= looks["n_per_arm"]).all()

# Mỗi nhánh có 100 user mới ở mỗi mốc.
delta_n = looks["n_per_arm"].diff().fillna(looks["n_per_arm"])
delta_c = looks["control_converted"].diff().fillna(
    looks["control_converted"]
)
delta_t = looks["treatment_converted"].diff().fillna(
    looks["treatment_converted"]
)
assert (delta_n == 100).all()
assert ((delta_c >= 0) & (delta_c <= delta_n)).all()
assert ((delta_t >= 0) & (delta_t <= delta_n)).all()

n = looks["n_per_arm"].to_numpy(dtype=float)
xc = looks["control_converted"].to_numpy(dtype=float)
xt = looks["treatment_converted"].to_numpy(dtype=float)

p_c = xc / n
p_t = xt / n
lift = p_t - p_c

p_pool = (xc + xt) / (2 * n)
se_null = np.sqrt(p_pool * (1 - p_pool) * (2 / n))
z = lift / se_null
p_two_sided = 2 * norm.sf(np.abs(z))

looks["lift"] = lift
looks["z"] = z
looks["p_two_sided"] = p_two_sided

alpha = 0.05
K = len(looks)

# Thiết kế 1: bốn lần xem, chia alpha đều (Bonferroni).
alpha_equal = np.full(K, alpha / K)
looks["alpha_equal"] = alpha_equal
looks["reject_equal"] = p_two_sided <= alpha_equal

# Thiết kế 2: ngân sách tăng dần A(t)=alpha*t^2
# và weighted Bonferroni theo phần tăng.
t = n / n[-1]
cumulative_budget = alpha * t**2
alpha_increment = np.diff(
    np.concatenate(([0.0], cumulative_budget))
)
looks["alpha_weighted"] = alpha_increment
looks["reject_weighted"] = p_two_sided <= alpha_increment

assert np.isclose(alpha_equal.sum(), alpha)
assert np.isclose(alpha_increment.sum(), alpha)
assert np.allclose(
    alpha_increment,
    [0.003125, 0.009375, 0.015625, 0.021875],
)
assert np.all(~looks["reject_equal"].to_numpy())
assert looks["reject_weighted"].tolist() == [
    False, False, False, True
]

# Fixed horizon chỉ dùng mốc cuối nếu đó là thiết kế ban đầu.
p_fixed_final = float(p_two_sided[-1])
fixed_reject = p_fixed_final <= alpha

# Wald CI fixed-n, SE không gộp (khác SE_null của z-test).
se_final = np.sqrt(
    p_c[-1] * (1 - p_c[-1]) / n[-1]
    + p_t[-1] * (1 - p_t[-1]) / n[-1]
)
ci_fixed_wald = (
    lift[-1] - norm.ppf(0.975) * se_final,
    lift[-1] + norm.ppf(0.975) * se_final,
)

assert np.isclose(lift[-1], 0.0725)
assert 0.015 < p_fixed_final < 0.0165
assert fixed_reject is True or bool(fixed_reject)
assert 0.013 < ci_fixed_wald[0] < 0.015
assert 0.130 < ci_fixed_wald[1] < 0.132

print(looks.round(6))
print("Fixed-n cuối: p =", p_fixed_final, "reject =", fixed_reject)
print("Fixed-n Wald CI (không phải sequential CI):", ci_fixed_wald)
```

**Cách đọc đầu ra:** Các cột `reject_equal` và `reject_weighted` là kết luận của **hai thiết kế tuần tự khác nhau đã phải chốt trước dữ liệu**, không phải hai cách “sửa p” sau khi xem kết quả. `ci_fixed_wald` chỉ là CI của phương pháp fixed-horizon, **không dùng như sequential-adjusted CI sau khi dừng sớm**.

### 16.1. Không được báo “đã kiểm định group-sequential O'Brien–Fleming” từ code trên

Code trên tính **weighted Bonferroni theo bốn mốc**, dùng union bound. Nó không giải được ranh giới từ **phân phối chung của z-statistics** và không cho CI tương thích với stopping theo một thiết kế group-sequential tối ưu.

Một phân tích group-sequential thực sự cần **kế hoạch ranh giới**, công cụ thích hợp có xác minh, lịch thông tin, quy tắc futility, số mốc, phương pháp p-value điều chỉnh và khoảng ước lượng tương ứng.

## 17. Python: ví dụ e-process một tỷ lệ, tách riêng khỏi A/B

```python
import numpy as np

# Thử nghiệm độc lập: H0: p=0.20, H1: p=0.40
# Các X_i giả định IID Bernoulli(p) theo simple null.
observations = np.array(
    [1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 1, 1],
    dtype=int,
)
p0, p1 = 0.20, 0.40
alpha = 0.05

# L_t(p1)/L_t(p0), cập nhật tuần tự.
lr_factors = np.where(
    observations == 1,
    p1 / p0,
    (1 - p1) / (1 - p0),
)
e_process = np.cumprod(lr_factors)
threshold = 1.0 / alpha

crossing_times = np.flatnonzero(e_process >= threshold)
first_crossing = (
    int(crossing_times[0] + 1)
    if crossing_times.size > 0
    else None
)

assert int(observations.sum()) == 8
assert np.isclose(e_process[8], 10.125)
assert np.isclose(e_process[9], 20.25)
assert np.isclose(e_process[-1], 81.0)
assert first_crossing == 10

print("E-values theo thời gian:", e_process)
print("First crossing E>=20:", first_crossing)
```

**Không đưa trực tiếp `e_process` này vào A/B two-proportion test**: null, nguồn ngẫu nhiên và cách xử lý xác suất nền chưa biết khác nhau. Không gọi e-value là posterior probability.

## 18. R: các mốc xem và lịch chi tiêu `\alpha`

Đoạn R cơ bản tái hiện ví dụ 4 lần xem mà **không dùng dữ liệu bên ngoài**.

```r
looks <- data.frame(
  look = 1:4,
  n_per_arm = c(100, 200, 300, 400),
  control_converted = c(20, 40, 60, 80),
  treatment_converted = c(25, 58, 83, 109)
)

n <- looks$n_per_arm
p_c <- looks$control_converted / n
p_t <- looks$treatment_converted / n
lift <- p_t - p_c

p_pool <- (
  looks$control_converted + looks$treatment_converted
) / (2 * n)

se_null <- sqrt(p_pool * (1 - p_pool) * 2 / n)
z <- lift / se_null
p_two <- 2 * pnorm(-abs(z))

alpha <- 0.05
K <- nrow(looks)

alpha_equal <- rep(alpha / K, K)
t <- n / tail(n, 1)
budget <- alpha * t^2
alpha_weighted <- diff(c(0, budget))

looks$lift <- lift
looks$z <- z
looks$p_two_sided <- p_two
looks$alpha_equal <- alpha_equal
looks$alpha_weighted <- alpha_weighted
looks$reject_equal <- p_two <= alpha_equal
looks$reject_weighted <- p_two <= alpha_weighted

se_final <- sqrt(
  p_c[4] * (1 - p_c[4]) / n[4] +
    p_t[4] * (1 - p_t[4]) / n[4]
)
ci_fixed_wald <- lift[4] + c(-1, 1) * qnorm(0.975) *
  se_final

stopifnot(
  isTRUE(all.equal(lift[4], 0.0725)),
  p_two[4] > 0.015, p_two[4] < 0.0165,
  isTRUE(all.equal(sum(alpha_equal), alpha)),
  isTRUE(all.equal(sum(alpha_weighted), alpha)),
  isTRUE(all.equal(
    alpha_weighted,
    c(0.003125, 0.009375, 0.015625, 0.021875)
  )),
  !any(looks$reject_equal),
  identical(looks$reject_weighted, c(FALSE, FALSE, FALSE, TRUE))
)

print(looks)
print(ci_fixed_wald)
```

### 18.1. R: e-process Bernoulli, một ví dụ độc lập

```r
# Không trộn ví dụ này với A/B ở trên.
observations <- c(1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 1, 1)
p0 <- 0.20
p1 <- 0.40
alpha <- 0.05

lr_factors <- ifelse(
  observations == 1,
  p1 / p0,
  (1 - p1) / (1 - p0)
)
e_process <- cumprod(lr_factors)

crossing <- which(e_process >= 1 / alpha)
first_crossing <- if (length(crossing) > 0) {
  crossing[1]
} else {
  NA_integer_
}

stopifnot(
  sum(observations) == 8,
  isTRUE(all.equal(e_process[9], 10.125)),
  isTRUE(all.equal(e_process[10], 20.25)),
  isTRUE(all.equal(tail(e_process, 1), 81)),
  first_crossing == 10L
)

print(e_process)
print(first_crossing)
```

**Đối soát Python/R:** các phép tính trong hai môi trường phải khớp **định nghĩa và con số**; không cần dùng seed vì đây là số liệu cố định. Trong thí nghiệm thật, trước khi chạy các đoạn thống kê này cần xác minh `assignment`, `user_id` duy nhất, maturity, missingness và thời điểm gán.

## 19. Mô phỏng chính sách xem nhiều lần — cách làm trước thí nghiệm

Để chọn thiết kế, ta cần biết:

- **Type I error** của **toàn bộ quy tắc** khi treatment không có hiệu ứng.
- **Power** và xác suất dừng sớm khi hiệu ứng thực ở MDE và các mức khác.
- **Expected sample size** theo từng kịch bản hiệu ứng.
- Xác suất dừng vì futility/safety (nếu có).
- Bias, CI coverage, độ rộng khoảng và rủi ro quyết định sau dừng.

Một mô phỏng tốt phải mô phỏng **các lô dữ liệu mới**, **cơ chế randomize**, **maturity** và **quy tắc xem/dừng**; không chỉ sinh bốn p-value độc lập nếu các lần xem dùng mẫu tích lũy.

### 19.1. Python: minh họa false positive rate dưới null

Đoạn này **chỉ là mã minh họa**, không được dùng như kết quả thực nghiệm đã chạy trong bài. Nó mô phỏng **20.000 thí nghiệm** với hai nhánh Bernoulli có cùng xác suất chuyển đổi `p=0,20`, bốn lô `100` user/nhánh, gộp tích lũy sau mỗi lô.

```python
import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(2026)
repetitions = 20_000
looks = 4
new_users_per_arm_per_look = 100
null_rate = 0.20

# Shape: (số thí nghiệm, số đợt).
# Mỗi đợt là kết quả của 100 user mới/nhánh.
batch_control = rng.binomial(
    new_users_per_arm_per_look, null_rate,
    size=(repetitions, looks)
)
batch_treatment = rng.binomial(
    new_users_per_arm_per_look, null_rate,
    size=(repetitions, looks)
)

cum_control = np.cumsum(batch_control, axis=1)
cum_treatment = np.cumsum(batch_treatment, axis=1)
n_per_arm = (
    np.arange(1, looks + 1)
    * new_users_per_arm_per_look
)

rate_c = cum_control / n_per_arm
rate_t = cum_treatment / n_per_arm

pool = (cum_control + cum_treatment) / (2 * n_per_arm)
se = np.sqrt(pool * (1 - pool) * (2 / n_per_arm))
# Tránh chia 0 trong trường hợp hiếm gặp khi pool=0 hoặc 1.
safe_se = np.where(se > 0, se, np.inf)
z = (rate_t - rate_c) / safe_se
p_values = 2 * norm.sf(np.abs(z))

# Ba QUY TRÌNH quyết định khác nhau:
fixed_last = p_values[:, -1] < 0.05
naive_peek = np.any(p_values < 0.05, axis=1)
equal_budget = np.any(p_values < (0.05 / looks), axis=1)

print("Fixed-horizon false positive estimate:",
      fixed_last.mean())
print("Naive stop at ANY unadjusted p<0.05:",
      naive_peek.mean())
print("4-look Bonferroni false positive estimate:",
      equal_budget.mean())

# Vì sự kiện bác bỏ ở mốc cuối cũng thuộc "bất kỳ mốc":
assert naive_peek.mean() >= fixed_last.mean()
assert equal_budget.mean() <= naive_peek.mean()
```

**Đọc đúng kết quả mô phỏng:**

- Không điền số FPR thực nghiệm cụ thể khi chưa **chạy và kiểm tra mã**.
- Mô phỏng dùng **normal approximation** và outcome IID Bernoulli; kết quả không tự áp dụng cho host clusters, switchback, tỷ lệ chuyển đổi có chậm trễ hoặc dữ liệu bị chọn lọc.
- Con số 18,55% ở mục 3 là cho **bốn p độc lập**, **không** phải giá trị kỳ vọng của `naive_peek.mean()` ở mô phỏng tích lũy này.
- Kiểm thử thiết kế thực tế cần mô phỏng các kịch bản alternative, thực hiện kiểm tra mẫu số, cỡ mẫu, exposure, data delay và guardrail.

## 20. Quy trình ra quyết định và tài liệu thiết kế có thể kiểm toán

### 20.1. Chọn thiết kế theo nhu cầu vận hành

| Điều kiện thực tế | Lựa chọn nên cân nhắc | Cảnh báo |
|---|---|---|
| Lưu lượng vừa phải, rủi ro thấp, có thể chờ đủ `n` | **Fixed horizon** có một thời điểm xác nhận | Chốt cỡ mẫu/maturity; không chọn thời điểm theo p. |
| Muốn dừng sớm khi bằng chứng rất mạnh tại vài mốc rõ ràng | **Group-sequential** với ranh giới được tính trước | Cần bảo đảm lỗi trên **toàn bộ lịch** và CI/p sau dừng phù hợp. |
| Cần monitoring rất thường xuyên hoặc thời điểm xem khó cố định | **Anytime-valid** test/e-process/CS phù hợp A/B | Phải đúng loại null, cơ chế assignment và phụ thuộc dữ liệu. |
| Treatment rủi ro cho thanh toán/an toàn | Theo dõi **guardrail liên tục** và chính sách stop riêng, kết hợp thiết kế efficacy rõ | Dừng an toàn không phải phát hiện hiệu quả. |
| Gán theo host/market hoặc switchback | Thiết kế tuần tự **theo cụm/thời gian** hoặc mô phỏng thiết kế riêng | Không dùng phép thử Bernoulli IID theo booking. |
| Muốn kiểm tra nhiều metric/subgroup | Kế hoạch **multiplicity + sequential** chung | Một ranh giới của primary metric không giải quyết mọi tuyên bố phụ. |

### 20.2. Experiment contract mẫu

```text
EXPERIMENT_ID: checkout-summary-sequential-demo

CÂU HỎI:
  Khung tóm tắt phí có cải thiện conversion 7 ngày đủ
  giá trị kinh doanh và không vi phạm guardrail không?

ĐỐI TƯỢNG / RANDOMIZATION:
  Eligible users trước treatment; randomization unit=user_id;
  assignment sticky, control/treatment được xác định trước.

PRIMARY ESTIMAND:
  ITT risk difference = P(converted_7d=1 | assigned T)
                        - P(converted_7d=1 | assigned C)
  trên quần thể và cửa sổ đã quy định.

PRIMARY NULL / HƯỚNG:
  H0: pT=pC; kiểm định hai phía, familywise alpha=0.05.

THIẾT KẾ: CHỌN ĐÚNG MỘT TRƯỚC KHI BẮT ĐẦU
  A. Fixed horizon: chỉ xác nhận tại n=400/arm.
  B. 4 looks: n=100/200/300/400 matured user/arm;
     efficacy theo alpha_i = 0.05/4 = 0.0125 mỗi lần.
  C. Weighted Bonferroni 4 looks:
     alpha_i = [0.003125, 0.009375, 0.015625, 0.021875].
  D. Group-sequential/anytime-valid khác:
     ghi phiên bản, ranh giới và cách tính riêng.

DỪNG / BÁO CÁO:
  Chỉ xem efficacy tại các look cho phép;
  dừng khi vượt ranh giới đã xác định;
  safety stop riêng, lưu reason, timestamp, phiên bản.

DATA QA:
  eligibility, assignment, SRM, dữ liệu đủ 7 ngày;
  missingness và trùng user; thị trường, app version;
  kiểm tra đủ thời gian trước mỗi look.

BUSINESS / GUARDRAILS:
  Ngưỡng tối thiểu +3 điểm phần trăm;
  thanh toán/hủy/complaint/latency; chi phí rollout.

REPORT:
  effect, đơn vị, số mẫu, ranh giới và số lần xem;
  CI/CS phù hợp thiết kế, loại test và giả định,
  missingness, sensitivity, quyết định và giới hạn.
```

Trong hợp đồng vận hành thật, chỉ lưu **một phương án đã được phê duyệt trước dữ liệu**, với ranh giới, phiên bản và cách tính chính xác. Không lấy nhiều phương án trong mẫu trên làm các cách phân tích có thể tùy ý chọn sau khi xem kết quả.

### 20.3. Điều gì phải được lưu sau mỗi look?

Tối thiểu:

- `experiment_id`, phiên bản treatment/control, kế hoạch thống kê đã duyệt.
- `look_id`, thời gian bắt đầu/kết thúc, `information_fraction` theo công thức đã chốt.
- Số eligible, assigned, matured, missing outcome **theo từng nhánh** và tầng/cụm.
- Event/logging checksum hoặc version pipeline để tái lập.
- Ước lượng effect, SE, thống kê kiểm định, ranh giới và kết luận đúng **thủ tục**.
- Tình trạng SRM, guardrail, dữ liệu đến muộn, contamination và quyết định stop/continue.
- Mọi thay đổi so với kế hoạch: **ai phê duyệt, khi nào, vì sao**, và có ảnh hưởng inference hay không.

**Không đổi một fixed-horizon test thành sequential test sau khi xem các hiệu ứng chỉ bằng cách thêm một nhãn vào dashboard.** Quy tắc thống kê cần đi trước quyết định.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Vấn đề | Cách diễn giải/cách làm đúng |
|---|---|---|
| “Tuần tự nghĩa là chạy z-test mỗi giờ rồi dừng khi p<0,05.” | Không kiểm soát loại I cho toàn quy trình. | Ranh giới group-sequential hoặc thủ tục anytime-valid đã xác minh. |
| “Xem dashboard một lần trước cuối đã làm mọi fixed-n test sai.” | Việc xem không tự là hành động chọn thời điểm; vấn đề là **quyết định thích ứng** dựa theo outcome. | Phân biệt giám sát không quyết định và efficacy peeking có dừng. |
| “Bốn lần xem tích lũy độc lập, nên lỗi đúng 18,55%.” | Các p-value chia sẻ dữ liệu; phụ thuộc. | Mô phỏng/đánh giá theo đúng quá trình tích lũy. |
| “Pocock nghĩa là cứ dùng p<0,05 ở mọi look.” | Ranh giới phải điều chỉnh theo `K`, thông tin và joint distribution. | Tính các critical values đúng phương pháp. |
| “O'Brien–Fleming luôn có các ngưỡng p cố định áp dụng mọi nghiên cứu.” | Ranh giới phụ thuộc thiết kế. | Lưu lịch và ranh giới đã được tính/kiểm định. |
| “Chia alpha đều không cần biết các p phụ thuộc.” | Union bound vẫn hợp lệ, nhưng chỉ nếu **mỗi p riêng được hiệu chuẩn đúng dưới null** và tổng ngưỡng ≤α. | Kiểm tra test theo cấp gán/mô hình; đừng biến phân tích sai thành đúng bằng Bonferroni. |
| “Đường chi tiêu `A(t)` có nghĩa so p với `A(t_k)`.” | Ngân sách **tích lũy** không phải p threshold ở mốc k. | Tính **ranh giới joint** hoặc dùng quy tắc ngân sách từng look được chứng minh. |
| “Tại mốc cuối sau dừng sớm có thể báo CI fixed-n như không hề dừng.” | Lựa chọn stopping time có thể làm hỏng coverage danh nghĩa. | Dùng CI đã điều chỉnh theo thiết kế hoặc confidence sequence. |
| “p<0,05 nghĩa hiệu ứng vượt MDE kinh doanh.” | Significance vs 0 khác bằng chứng vượt ngưỡng cần triển khai. | So CI với ngưỡng, cost và guardrails. |
| “Dừng vì futility chứng minh hai nhóm tương đương.” | Không đủ bằng chứng để đạt efficacy khác equivalence. | Equivalence/noninferiority cần biên và thiết kế riêng. |
| “Nhiều draws/kiểm định hơn làm dữ liệu khách hàng nhiều lên.” | Tăng tính toán không tăng số đơn vị gán. | Theo dõi true information và phụ thuộc. |
| “Bayesian cho phép đổi prior/metric sau kết quả mà vẫn đúng.” | Prior/data selection và policy có thể sai. | Tiền định nghĩa prior/quy tắc; đánh giá operating characteristics. |
| “E-process Bernoulli một nhóm dùng được cho A/B với p nền chưa biết.” | Null và phân phối khác. | Chọn e-process thiết kế riêng cho A/B phức hợp. |
| “Tám host ×20 booking =160 đơn vị gán cho sequential test.” | Pseudoreplication; không phản ánh cluster assignment. | Theo dõi thông tin ở cấp host và thiết kế cụm. |
| “Vượt ranh giới khi chỉ các user đã chuyển đổi sớm có mặt là hợp lệ.” | Outcome 7 ngày bị censoring/selection do maturity. | Cohort theo assigned_at, outcome đủ kỳ và missingness rõ. |
| “Một test tuần tự kiểm soát mọi metric, mọi subgroup.” | Multiplicity theo metric/arm/subgroup vẫn tồn tại. | Chốt family, gatekeeping/điều chỉnh phù hợp. |
| “Có thể chọn lịch alpha đều hoặc alpha dồn cuối sau khi thấy p.” | Selection after the fact phá bảo đảm. | Chốt một lịch trước dữ liệu hoặc xác nhận trên thử nghiệm mới. |
| “Dừng khi có tín hiệu thắng luôn tiết kiệm mà không đánh đổi.” | Power, max sample, bias và rủi ro dừng nhầm có đánh đổi. | So operating characteristics bằng mô phỏng thiết kế. |

## 22. Bài tập tự kiểm tra

Các bài dưới đây dùng **bộ A/B tích lũy bốn lần xem** ở mục 4, trừ khi đề ghi **kịch bản khác**. Không nhập nhằng với e-process Bernoulli một nhóm ở mục 11. Hãy tự làm trước khi mở đáp án.

**Bài 1 — Khái niệm.** Viết hai câu phân biệt fixed-horizon và group-sequential về **thời điểm được phép đưa ra kết luận xác nhận** và **cách kiểm soát lỗi loại I**.

**Bài 2 — Nhìn không quyết định.** Một nhóm cố định 400 user/arm, vẫn luôn phân tích ở mốc cuối, nhưng theo dõi crash và SRM hằng ngày. Có mặc nhiên phải dùng sequential efficacy test không? Nêu điều kiện.

**Bài 3 — Sai lầm peeking.** Vì sao “dừng ở lần đầu p<0,05” khác với kiểm định chỉ tại n cố định? Nếu có bốn p độc lập dưới null, xác suất thấy ít nhất một p<0,05 là bao nhiêu? Tại sao không dùng con số ấy làm FPR chính xác cho p tích lũy?

**Bài 4 — Đối soát dữ liệu.** Ở mốc 2 của ví dụ chính, có 200 user/arm, control 40 converted và treatment 58 converted. Tính hai tỷ lệ và hiệu tuyệt đối.

**Bài 5 — SE dưới null.** Ở mốc 4, tính `\hat p_{\mathrm{pool}}`, `SE_0`, `z` và p hai phía xấp xỉ.

**Bài 6 — Fixed-horizon.** Với `n_{\max}=400`/arm và chỉ kiểm định xác nhận một lần cuối tại `\alpha=0,05`, `p_4≈0,0158` cho kết luận thống kê nào? Có chứng minh hiệu ứng vượt ngưỡng kinh doanh +3pp không?

**Bài 7 — Bonferroni bốn lần xem.** Tính alpha dành cho mỗi mốc nếu chia đều tổng `0,05`. Có mốc nào `p_k` vượt ranh giới theo lịch đó không?

**Bài 8 — Union bound.** Vì sao Bonferroni vẫn kiểm soát lỗi khi các p tích lũy có tương quan? Điều kiện hiệu chuẩn tối thiểu của p tại từng mốc là gì?

**Bài 9 — Ngân sách dồn cuối.** Với `A(t)=0,05t^2` và `t=(0,25;0,50;0,75;1)`, tính bốn phần `a_k`. Ở mốc 4, `p_4≈0,0158` có thỏa `p_4\leq a_4` không?

**Bài 10 — Không chọn phương pháp sau dữ liệu.** Vì sao không được xem cả lịch Bonferroni đều và lịch dồn cuối rồi chỉ báo kết quả lịch cho phép rollout?

**Bài 11 — Alpha-spending chuẩn.** Vì sao ranh giới Lan–DeMets có thể **không bằng** các mức `a_k` từ đường chi tiêu alpha? Nó cần thêm thông tin gì?

**Bài 12 — Pocock vs O'Brien–Fleming.** Loại ranh giới nào thường nghiêm hơn ở các mốc rất sớm? Mục tiêu đánh đổi của hai phong cách là gì?

**Bài 13 — Futility.** Một nhóm dừng vì conditional power thấp. Việc đó có chứng minh equivalence hay bác bỏ mọi khả năng lợi ích không? Thế nào là binding vs nonbinding futility ở mức quy trình?

**Bài 14 — Maturity.** Outcome là chuyển đổi bảy ngày, nhưng ở interim look có người mới được gán hai ngày. Có được xem họ chưa chuyển đổi bằng 0 cho đủ cỡ mẫu không? Cần xác định `n_k` như thế nào?

**Bài 15 — Confidence sequence.** Nêu khác biệt giữa CI 95% tại n cố định và confidence sequence 95%. Vì sao CI fixed-n không tự có coverage 95% sau dừng theo p?

**Bài 16 — E-process.** Với null `p_0=0,20` và alt `p_1=0,40` trong bài toán **một tỷ lệ**, tính `E_{10}` khi có 6 thành công/4 thất bại. Ranh giới alpha=0,05 là bao nhiêu?

**Bài 17 — Không bê e-process một nhóm sang A/B.** Vì sao likelihood ratio ở bài 16 không tự áp dụng cho `H_0:p_T=p_C` với p nền chưa biết?

**Bài 18 — Đơn vị gán.** Nếu randomize 10 host, mỗi host có 100 booking, có được chạy sequential z-test xem 1.000 booking như IID không? Nêu một hướng suy luận đúng hơn.

**Bài 19 — Multiplicity.** Nhóm theo dõi 4 lần × 8 metric × 5 subgroup và chọn kết quả p nhỏ nhất. Một ranh giới tuần tự cho primary metric có kiểm soát mọi tuyên bố đó không?

**Bài 20 — Ra quyết định.** Fixed-n CI ở mốc cuối là khoảng +1,38 đến +13,12 điểm phần trăm, còn ngưỡng rollout là +3pp. Viết một câu đúng về điều gì đã/chưa được loại trừ.

**Bài 21 — Phân loại dữ liệu.** Xác định ba log/kiểm tra phải xem **trước** p-value để tránh kết luận dựa trên dữ liệu A/B sai.

**Bài 22 — Thiết kế chính sách.** Viết một kế hoạch 6–8 dòng nêu đơn vị ngẫu nhiên, outcome, 4 lần xem, lịch lỗi alpha (chọn đúng một), guardrails, quy tắc dừng, loại khoảng sẽ báo và cách xử lý thiếu dữ liệu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Fixed-horizon có **một lần kết luận theo cỡ mẫu/thời điểm đã định**; group-sequential có **nhiều lần được phép dừng** nhưng phải kiểm soát tổng xác suất báo thắng sai theo **toàn lịch**.
- **Bài 2:** Không mặc nhiên. Nếu chỉ theo dõi data quality/safety và không thay stop/metric theo efficacy, fixed-horizon cuối vẫn có thể phù hợp; quy tắc an toàn phải được báo minh bạch.
- **Bài 3:** Sự kiện bác bỏ là “một trong nhiều p nhỏ”, không còn một test cuối. Bốn p **độc lập**: `1-0,95^4≈18,55\%`. P tích lũy **không độc lập** nên không có FPR chính xác 18,55% trong ví dụ chính.
- **Bài 4:** `p_C=40/200=20\%`, `p_T=58/200=29\%`, hiệu **+9 điểm phần trăm**.
- **Bài 5:** `\hat p_{pool}=189/800=0,23625`, `SE_0≈0,03004`, `z≈2,414`, `p≈0,0158` (xấp xỉ z hai phía).
- **Bài 6:** Nếu kế hoạch cố định thực sự được tuân thủ, bác bỏ `H_0` theo z-test 5%. **Không** tự chứng minh hiệu ứng vượt +3pp hoặc guardrail an toàn; CI minh họa còn chứa mức dưới +3pp.
- **Bài 7:** `\alpha_k=0,05/4=0,0125`. Không mốc nào có p≤0,0125.
- **Bài 8:** Dùng `P(\cup_kA_k)\leq\sum_kP(A_k)\leq\sum_k\alpha_k`; không cần độc lập nhưng mỗi p/test phải **hợp lệ tại mốc theo thiết kế**.
- **Bài 9:** `a=(0,003125;0,009375;0,015625;0,021875)`, tổng 0,05. Mốc 4 `0,0158≤0,021875` nên đạt lịch weighted Bonferroni **nếu đã chốt trước**.
- **Bài 10:** Chọn lịch sau khi thấy dữ liệu là một dạng selection/multiple procedures; giới hạn sai lầm đã công bố không còn bảo đảm cho toàn chính sách chọn thuận lợi.
- **Bài 11:** Alpha spending chuẩn tính ranh giới theo **phân phối chung/correlation giữa các thống kê tích lũy**, lịch information fraction và điều kiện đã dừng trước đó; không tự đặt `p_k\leq A(t_k)-A(t_{k-1})` rồi gọi OBF.
- **Bài 12:** O'Brien–Fleming thường **nghiêm hơn lúc rất sớm**, cho ranh giới cuối gần mức thông thường; Pocock dành tương đối nhiều cơ hội dừng ở các lần xem, thường cần ranh giới cuối nghiêm hơn.
- **Bài 13:** Futility không chứng minh tương đương hay hiệu ứng bằng 0. Binding/nonbinding liên quan cách quy tắc futility được tích hợp vào kiểm soát lỗi/operating characteristics.
- **Bài 14:** Không. `n_k` phải đo theo user đã đủ bảy ngày hoặc mô hình xử lý outcome chưa trưởng thành đã định, không chọn theo việc đã chuyển đổi sớm.
- **Bài 15:** CI fixed-n có coverage danh nghĩa **ở một n đã định**; CS có coverage đồng thời **trên các n/điểm dừng hợp lệ**. Chọn n theo p có thể làm coverage của CI fixed-n sai.
- **Bài 16:** `E_{10}=2^6(0,75)^4=64\times0,31640625=20,25`; ngưỡng `1/0,05=20`. Đây là null **một tỷ lệ p=0,20**, không phải A/B.
- **Bài 17:** A/B có hai nhánh và tỷ lệ nền chung chưa biết; cần kiểm soát nuisance parameter và cơ chế assignment, phụ thuộc dữ liệu/đơn vị gán bằng một thủ tục được xây riêng.
- **Bài 18:** Không. Đơn vị gán là **10 host**, cần suy luận tuần tự theo host/cluster với đủ cụm, thiết kế hoán vị cụm hoặc phương pháp có bảo đảm phù hợp; 1.000 booking không phải 1.000 lần gán.
- **Bài 19:** Không. Repeated looks chỉ một chiều multiplicity; thêm outcomes/contrasts/subgroups phải xác định family và điều chỉnh/gatekeeping nếu muốn tuyên bố xác nhận.
- **Bài 20:** Khoảng loại trừ 0 theo xấp xỉ fixed-n nhưng **không loại trừ các mức cải thiện dưới +3pp**; chưa chứng minh lợi ích tối thiểu để rollout.
- **Bài 21:** Ví dụ assignment một lần theo user và SRM; cohort đủ 7 ngày/outcome missingness; tính nhất quán logging, event duplicate hoặc phiên bản treatment. Kiểm tra theo nhánh và thời điểm.
- **Bài 22:** Nêu user-level unit, converted_7d ITT, 4 looks theo matured information, **một** lịch alpha đã chốt, điều kiện efficacy/futility/safety, uncertainty phù hợp stopping, missingness và guardrails.

</details>

## Ghi nhớ

- **Fixed horizon** có kế hoạch một lần kiểm định xác nhận tại điểm kết thúc; **sequential** cho phép nhiều lần quyết định khi ranh giới đã được thiết kế để kiểm soát sai lầm của **toàn quy trình**.
- **Dừng khi lần đầu p fixed-n <0,05** sau nhiều lần xem không tự có type I error ≤5%. Các lần xem tích lũy **có tương quan**, nên không thay chúng bằng bốn p độc lập khi tính rủi ro.
- Với bộ A/B giả định bốn lần xem, `p_4≈0,0158`: **fixed horizon** một lần có thể bác bỏ null ở 5%; **bốn lần Bonferroni đều** không có mốc vượt ngưỡng 0,0125; **lịch weighted Bonferroni dồn cuối** có thể vượt ở mốc 4 nếu **đã chốt trước dữ liệu**. Đây là **những thiết kế khác nhau**, không phải quyền chọn lịch thuận lợi sau khi biết p.
- **Alpha-spending/group-sequential chuẩn**, **Bonferroni theo lần xem** và **anytime-valid e-process/CS** khác nhau về cách tạo ranh giới và bảo đảm. Không gọi một CI fixed-n tại thời điểm dừng là confidence sequence.
- **Đơn vị gán, thông tin đã đủ cửa sổ, missingness, SRM, interference và guardrails** phải được kiểm tra trước thống kê. Thủ tục tuần tự không tự chữa lỗi thiết kế.
- Kết luận cần kết hợp **effect size, uncertainty đúng chính sách dừng, ngưỡng kinh doanh, chi phí và giới hạn dữ liệu**; p-value nhỏ không tự chứng minh nên triển khai.

