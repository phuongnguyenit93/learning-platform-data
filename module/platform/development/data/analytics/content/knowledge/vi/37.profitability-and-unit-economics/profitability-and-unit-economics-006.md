# Ước lượng sản lượng hòa vốn khi giá bán và cơ cấu sản phẩm thay đổi

Một đơn vị kinh doanh dự định tăng giá gói dịch vụ phổ thông để cải thiện lợi nhuận. Báo cáo nhanh cho rằng “giá tăng thì cần bán ít đơn hơn để hòa vốn”. Nhưng điều gì xảy ra nếu khách chuyển sang gói cao cấp, chuyển sang gói giá thấp hoặc ngừng mua? Nếu sản phẩm có **biên đóng góp khác nhau**, chỉ một thay đổi nhỏ trong **cơ cấu sản phẩm** (*sales mix*) cũng khiến sản lượng hòa vốn thay đổi — ngay cả khi tổng chi phí cố định không đổi.

Trong chương **Lợi nhuận và hiệu quả đơn vị** của **DATA_ANALYTICS**, bài này giải quyết câu hỏi thực hành:

> **Với một mức chi phí cố định xác định, doanh nghiệp phải bán tối thiểu bao nhiêu đơn vị để lợi nhuận hoạt động bằng 0 khi giá bán, biến phí hoặc tỷ trọng các gói dịch vụ thay đổi?**

Để trả lời đúng, cần tính **biên đóng góp trên từng đơn vị** (*unit contribution margin*), **biên đóng góp bình quân có trọng số** (*weighted-average contribution margin, WACM*), hòa vốn theo **tổng đơn vị** hoặc **khối cơ cấu sản phẩm**, sau đó kiểm tra sản lượng thực tế, công suất, cầu và phạm vi giả định. Chúng ta cũng sẽ phân biệt **sản lượng hòa vốn** với **sản lượng có khả năng bán được**: một kịch bản làm giảm số đơn cần bán chưa chắc tăng lợi nhuận nếu giá cao khiến tổng nhu cầu giảm mạnh.

Tất cả tên sản phẩm, số liệu và hoạt động bán hàng dưới đây thuộc **một tình huống kinh doanh giả định**, không mô tả chính sách, sản phẩm hay dữ liệu thực tế của một doanh nghiệp cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết công thức **lợi nhuận hoạt động** dưới dạng doanh thu trừ biến phí và định phí trong phạm vi liên quan.
2. Xác định **đơn vị sản lượng** rõ ràng; không trộn số đơn, số dòng hàng, lượt dịch vụ hay doanh thu.
3. Tính **contribution margin** của từng sản phẩm và tỷ suất đóng góp trên doanh thu.
4. Phân biệt **tỷ trọng theo số lượng** với **tỷ trọng theo doanh thu** khi tính sales mix.
5. Ước lượng tổng **break-even units** bằng WACM khi mix được giả định cố định.
6. Tính hòa vốn bằng **khối mix nguyên** khi cần giữ chính xác tỷ lệ sản phẩm 5:3:2.
7. Giải thích khác biệt giữa nghiệm liên tục, làm tròn đơn vị và nghiệm nguyên có ràng buộc.
8. Tính **break-even revenue** theo tỷ suất đóng góp bình quân có trọng số đúng cách.
9. Phân tích thay đổi khi **tăng giá A**, **giảm giá B**, **chuyển mix về C** hoặc kết hợp.
10. Kiểm tra phản ứng cầu: **hòa vốn giảm** không tự nghĩa là **lợi nhuận dự kiến tăng**.
11. Kiểm tra giới hạn công suất, định phí **bậc thang**, biến phí không tuyến tính và sản phẩm có contribution âm.
12. Xây bảng **sensitivity/scenario** và phân biệt ước lượng với dự báo có dữ liệu.
13. Tái tạo số liệu bằng Python, base R và SQL theo đúng grain và cùng đơn vị tiền.
14. Đề xuất kiểm chứng giá/mix bằng dữ liệu bán hàng, thử nghiệm hoặc thiết kế nhân quả phù hợp.

## 2. Câu hỏi kinh doanh, quyết định và biến số

Giả sử một đội kinh doanh dịch vụ chuyển chỗ ở cung cấp **ba loại gói**: gói A phổ thông, gói B tiêu chuẩn, gói C cao cấp. **Mỗi gói hoàn tất được phân loại đúng một lần là A, B hoặc C**; một đơn hàng của khách có thể chứa nhiều gói. Cơ cấu A/B/C thể hiện **tỷ trọng số gói**, không phải tỷ trọng đơn hàng hoặc người mua. Đội quản lý cần biết:

- Với chi phí vận hành cố định theo tháng, **số gói tối thiểu** để bù chi phí là bao nhiêu?
- Nếu tăng giá A thêm 10%, đơn vị hòa vốn giảm bao nhiêu trong giả định cầu/mix không đổi?
- Nếu giảm giá B 10%, phải bán thêm bao nhiêu để bù phần biên bị mất?
- Nếu cơ cấu dịch từ **A50%/B30%/C20%** sang **A20%/B30%/C50%**, số đơn hòa vốn thay đổi ra sao?
- Khi tăng giá và mix cùng đổi, cần một mô hình giá–cầu–mix kết hợp hay có thể cộng các “hiệu ứng riêng”?
- Nếu kế hoạch vượt công suất và cần thuê thêm nguồn lực cố định, lời giải hòa vốn có còn hợp lệ?

**Đầu ra phân tích** nên gồm **metric contract**, bảng contribution, bảng kịch bản, hai loại sản lượng hòa vốn, lợi nhuận ở sản lượng dự báo, kiểm tra tính khả thi và khuyến nghị cần xác minh.

## 3. Xác định unit, kỳ và phạm vi chi phí

Quy ước xuyên suốt:

| Thuộc tính | Quy ước tình huống giả định | Tại sao quan trọng |
| --- | --- | --- |
| **Đơn vị sản lượng** | **Một gói dịch vụ hoàn tất**, thuộc đúng A hoặc B hoặc C | Đếm 1 lần/gói, không đếm số sự kiện hay số dòng chi phí |
| **Kỳ kế hoạch** | **Một tháng** có 30 ngày theo lịch vận hành giả định | Giá, biến phí, định phí phải cùng kỳ |
| **Currency** | **VND**, giá và chi phí chưa VAT | Không cộng các loại tiền hoặc thuế thu hộ |
| **Doanh thu** | Doanh thu thuần được hưởng từ một gói, đã loại trừ khoản giảm giá liên quan | Không dùng GMV hay giá niêm yết nếu không thực thu |
| **Biến phí** | Chi phí tăng thêm trên **mỗi gói hoàn tất**: đối tác phục vụ, xử lý thanh toán, hỗ trợ biến đổi | Đã bao gồm các khoản biến phí theo mô hình |
| **Định phí** | Chi phí **120.000.000 VND/tháng** trong mức công suất cơ sở | Chỉ đúng trong khoảng hoạt động liên quan |
| **Sales mix** | Tỷ trọng **đơn vị gói bán** A/B/C, tổng 100% | Không tự thay bằng tỷ trọng doanh thu |
| **Phạm vi** | Không có hàng tồn kho, hoàn trả sau kỳ hay khoản chi biến động bất thường trong **bảng chính** | Ngoài phạm vi cần điều chỉnh hoặc mô hình khác |

Đây là mô hình **cost–volume–profit (CVP)** ngắn hạn. Nếu kỳ có hợp đồng dài hạn, doanh thu ghi nhận dần, hoàn tiền, phí đầu tư một lần, thuế hoặc chi phí ngoài tuyến tính thì cần bổ sung trước khi ra quyết định thực tế.

### 3.1. “Một gói hoàn tất” không nhất thiết bằng một đơn đặt

Một đơn mua có thể chứa nhiều dịch vụ hoặc nhiều gói; mô hình giả định mỗi gói được đếm riêng theo nhóm A/B/C. Nếu dữ liệu thật có `order_id` và nhiều `order_line_id`, grain phù hợp có thể là **một fulfilled package line** sau khi trừ trả/hủy. Khi cần chuyển sang “số đơn hòa vốn”, phải ước lượng **số gói/đơn**, không gọi ngay tổng số package units là số order.

### 3.2. Cùng kỳ kinh tế

Không lấy giá bán năm 2026, biến phí ở tháng 11/2025 và định phí theo quý rồi đưa thẳng vào một công thức “VND/tháng”. Các phần phải cùng **mặt bằng giá, currency, kỳ chi phí và phạm vi doanh thu**. Nếu có phí xử lý phụ thuộc % doanh thu, biến phí phải cập nhật khi giá đổi thay vì giữ cứng mọi thành phần.

## 4. Dữ liệu đầu vào: ba gói A, B, C

| Gói | Mô tả giả định | Giá bán thuần `p_i` | Biến phí `v_i` | Biên đóng góp `m_i=p_i-v_i` | CM ratio `m_i/p_i` |
| --- | --- | ---: | ---: | ---: | ---: |
| **A** | Đóng gói phổ thông | **1.000.000** | **700.000** | **300.000** | **30%** |
| **B** | Vận chuyển tiêu chuẩn | **1.500.000** | **900.000** | **600.000** | **40%** |
| **C** | Chuyển nhà cao cấp | **2.000.000** | **1.000.000** | **1.000.000** | **50%** |

Các giá trị theo **VND trên một gói hoàn tất**. Quy tắc cơ bản:

\[
\boxed{m_i=p_i-v_i.}
\]

**Biên đóng góp** là phần doanh thu còn lại sau khi trừ **biến phí trực tiếp/liên quan**, dùng để bù **định phí** và tạo lợi nhuận trong mô hình. Nó **không tự là lãi ròng kế toán**, vì định phí còn chưa được trừ.

### 4.1. Định phí và mix cơ sở

\[
\boxed{F=120.000.000\ \mathrm{VND/tháng}.}
\]

Sales mix theo **số gói**:

\[
\boxed{w_A=0{,}50,\quad w_B=0{,}30,\quad w_C=0{,}20.}
\]

Tổng `w_A+w_B+w_C=1`. Nếu tổng khác 1 do lỗi rounding hoặc thiếu sản phẩm, cần làm rõ phạm vi trước khi tính. Với mix này, **mỗi khối 10 gói** có đúng **5 gói A, 3 gói B, 2 gói C**.

## 5. Một sản phẩm: công thức hòa vốn đơn giản

Nếu chỉ bán **một loại gói** có giá `p`, biến phí `v` và định phí `F`:

\[
\Pi(Q)=Qp-Qv-F=Q(p-v)-F=Qm-F.
\]

Điểm hòa vốn liên tục thỏa `\Pi(Q^*)=0`:

\[
\boxed{Q^*=\frac{F}{p-v}=\frac{F}{m}.}
\]

Nếu `Q` phải là **số gói nguyên**, làm tròn **lên**:

\[
\boxed{Q_{\mathrm{BE,unit}}=\left\lceil\frac{F}{m}\right\rceil,\qquad m>0.}
\]

Ví dụ **độc lập chỉ bán A** với `m_A=300.000`:

\[
Q^*=\frac{120.000.000}{300.000}=\boxed{400\text{ gói A}}.
\]

Kết quả này **không dùng** để nói mix nhiều sản phẩm cũng cần 400 gói: với nhiều gói, phải dùng **biên đóng góp bình quân theo cơ cấu**.

### 5.1. Khi không thể tính hòa vốn bằng cách chia

Nếu `m\le0` và `F>0`, tăng sản lượng không tạo đủ contribution để bù F trong mô hình tuyến tính. Công thức cho `m=0` chia cho 0, còn `m<0` cho số âm vô nghĩa là số lượng hòa vốn. Phải thay giá, biến phí, mix hoặc cấu trúc kinh tế trước khi tìm một `Q_{\mathrm{BE}}>0`.

## 6. Nhiều sản phẩm: dùng biên đóng góp bình quân có trọng số

Gọi `Q` là **tổng số gói hoàn tất** trong tháng. Nếu mix đơn vị cố định:

\[
q_A=w_AQ,\quad q_B=w_BQ,\quad q_C=w_CQ.
\]

Tổng doanh thu, biến phí và lợi nhuận:

\[
R(Q)=\sum_{i\in\{A,B,C\}}q_ip_i,
\]
\[
VC(Q)=\sum_iq_iv_i,
\]
\[
\Pi(Q)=\sum_iq_i(p_i-v_i)-F.
\]

Đặt `\overline m=\sum_i w_im_i` là **weighted-average contribution margin (WACM)**, khi ấy:

\[
\boxed{
\Pi(Q)=Q\overline m-F,\qquad
Q^*=\frac{F}{\overline m}\quad(\overline m>0).
}
\]

### 6.1. Tính WACM cơ sở từng thành phần

\[
\begin{aligned}
\overline m_0
&=0{,}50(300.000)+0{,}30(600.000)+0{,}20(1.000.000)\\
&=150.000+180.000+200.000\\
&=\boxed{530.000\ \mathrm{VND/gói}}.
\end{aligned}
\]

Do đó:

\[
Q_0^*=\frac{120.000.000}{530.000}
\approx\boxed{226{,}4151\text{ gói (nghiệm liên tục)}}.
\]

Nếu **chỉ lấy trần số đơn vị lý thuyết**:

\[
\boxed{\lceil226{,}4151\rceil=227\text{ gói}}.
\]

**Cảnh báo:** số 227 áp dụng cho **ước lượng hỗn hợp theo tỷ trọng liên tục**. Không thể bán `113{,}2075` gói A hay `45{,}283` gói C. Nếu mix **bắt buộc chính xác 5:3:2**, số đơn phải là bội của 10 và kết quả khác — phần tiếp theo.

### 6.2. Kiểm tra bằng giá và biến phí bình quân

Giá bình quân theo đơn vị:

\[
\overline p
=0{,}50(1.000.000)+0{,}30(1.500.000)+0{,}20(2.000.000)
=\boxed{1.350.000\text{ VND/gói}}.
\]

Biến phí bình quân:

\[
\overline v
=0{,}50(700.000)+0{,}30(900.000)+0{,}20(1.000.000)
=\boxed{820.000\text{ VND/gói}}.
\]

Đối soát:

\[
\overline p-\overline v=1.350.000-820.000
=\boxed{530.000}.
\]

Nếu hai cách tính WACM không khớp, cần kiểm tra tỷ trọng, định nghĩa net price/variable cost và đơn vị tiền.

## 7. Giữ mix đúng 5:3:2: hòa vốn theo khối nguyên

Khi hợp đồng/công suất/chính sách kinh doanh yêu cầu **cứ 10 gói có đúng 5 A, 3 B, 2 C**, định nghĩa **một khối mix** gồm 10 gói.

Biên đóng góp trên **một khối 10 gói**:

\[
\begin{aligned}
M_{\mathrm{bundle},0}
&=5(300.000)+3(600.000)+2(1.000.000)\\
&=1.500.000+1.800.000+2.000.000\\
&=\boxed{5.300.000\ \mathrm{VND/khối}}.
\end{aligned}
\]

Số khối nguyên tối thiểu:

\[
\boxed{
B_{\mathrm{BE}}=
\left\lceil\frac{F}{M_{\mathrm{bundle}}}\right\rceil
=\left\lceil\frac{120.000.000}{5.300.000}\right\rceil
=\boxed{23\text{ khối}}.
}
\]

Số lượng đúng mix:

| Gói | Số gói trong một khối | Số ở 23 khối |
| --- | ---: | ---: |
| A | 5 | **115** |
| B | 3 | **69** |
| C | 2 | **46** |
| **Tổng** | **10** | **230 gói** |

Tổng contribution ở 23 khối:

\[
23\times5{,}3=121{,}9\text{ triệu VND},
\]
\[
\Pi=121{,}9-120=\boxed{1{,}9\text{ triệu VND}}.
\]

Với **22 khối (220 gói)** contribution là `22\times5{,}3=116{,}6` triệu, lợi nhuận **−3,4 triệu**, chưa hòa vốn.

**Kết luận:** nghiệm liên tục **226,415 gói**, trần lý thuyết **227 gói**, nhưng nếu giữ **chính xác mix 5:3:2**, sản lượng khả thi hòa vốn đầu tiên là **230 gói**. Không trộn ba câu trả lời khi trình bày.

### 7.1. Mix “xấp xỉ” cần quy tắc phân bổ rõ ràng

Nếu cho phép tỷ trọng thực khác nhẹ 50/30/20, ở `Q=227` có thể chia số nguyên gần mix, nhưng phải **định nghĩa cách làm tròn** và kiểm tra `\sum_i q_im_i\ge F`. Chẳng hạn với **largest remainder apportionment** ở 227 gói:

- Số lượng lý thuyết: A=113,5; B=68,1; C=45,4.
- Lấy phần nguyên: A=113, B=68, C=45, tổng=226.
- Còn một gói cấp cho phần thập phân lớn nhất: **A** (0,5).
- Phân bổ cuối: **A=114, B=68, C=45**, tổng=227.

Contribution:

\[
114(0{,}3)+68(0{,}6)+45(1{,}0)
=34{,}2+40{,}8+45
=\boxed{120{,}0\text{ triệu VND}}.
\]

Với quy tắc này, **227 gói hòa vốn đúng bằng 0 lợi nhuận**; còn ở `Q=226`, phân bổ largest remainder A=113, B=68, C=45 (tổng 226), contribution `33{,}9+40{,}8+45=119{,}7` triệu, chưa đủ. **Nhưng đây không phải chứng minh 227 là tối thiểu dưới mọi cách chọn mix xấp xỉ**: thay vài gói A bằng C có thể thay đổi contribution. Muốn tìm sản lượng tối thiểu có ràng buộc tỷ trọng/tồn kho/công suất thì phải giải một **bài toán tối ưu nguyên** theo ràng buộc đã công bố.

## 8. Hòa vốn theo doanh thu và tỷ suất đóng góp

Tỷ suất biên đóng góp bình quân theo doanh thu không bằng trung bình tỷ suất theo **số đơn vị** nếu các giá khác nhau. Với mix **theo đơn vị** cố định:

\[
\boxed{
\overline r
=\frac{\overline m}{\overline p}
=\frac{\sum_iw_i(p_i-v_i)}{\sum_iw_ip_i}.
}
\]

Ở mix cơ sở:

\[
\overline r_0=\frac{530.000}{1.350.000}
=\frac{53}{135}
\approx\boxed{39{,}2593\%}.
\]

Doanh thu hòa vốn **lý thuyết liên tục**:

\[
\boxed{
R_0^*=\frac{F}{\overline r_0}
=120.000.000\frac{1.350.000}{530.000}
\approx305.660.377\text{ VND}.
}
\]

Đối soát bằng `Q_0^*\times\overline p`:

\[
226{,}4150943\times1.350.000
\approx305.660.377\text{ VND}.
\]

Nhưng **230 gói với mix nguyên chính xác** mang doanh thu:

\[
115(1{,}0)+69(1{,}5)+46(2{,}0)
=115+103{,}5+92
=\boxed{310{,}5\text{ triệu VND}}.
\]

Tỷ lệ đóng góp ở một khối `5{,}3/13{,}5=39{,}2593\%`, khớp tỷ lệ đã tính.

### 8.1. Đừng nhầm 50/30/20 với tỷ trọng doanh thu

Trong **một khối 10 gói**, doanh thu là:

- A: `5\times1=5` triệu.
- B: `3\times1{,}5=4{,}5` triệu.
- C: `2\times2=4` triệu.
- Tổng: **13,5 triệu**.

Tỷ trọng doanh thu:

\[
s_A=\frac5{13{,}5}\approx37{,}04\%,\quad
s_B=\frac{4{,}5}{13{,}5}=33{,}33\%,\quad
s_C=\frac4{13{,}5}\approx29{,}63\%.
\]

**50/30/20 là tỷ trọng đơn vị**, không phải tỷ trọng doanh thu. Nếu muốn dùng tỷ trọng **doanh thu** `s_i`, tổng CM ratio có thể tính `\sum_i s_i(m_i/p_i)`, cho cùng `53/135` khi các phạm vi nhất quán. Không thay `s_i` vào `\sum_i w_im_i` rồi gọi là WACM trên một gói — mẫu số không tương thích.

## 9. Kiểm chứng bằng bảng lợi nhuận quanh hòa vốn

Với một khối mix cơ sở 10 gói tạo **5,3 triệu contribution**:

| Số khối | Tổng gói | Total contribution | Fixed cost | Operating profit |
| --- | ---: | ---: | ---: | ---: |
| **20** | 200 | 106,0m | 120m | **−14,0m** |
| **22** | 220 | 116,6m | 120m | **−3,4m** |
| **23** | 230 | 121,9m | 120m | **+1,9m** |
| **24** | 240 | 127,2m | 120m | **+7,2m** |
| **26** | 260 | 137,8m | 120m | **+17,8m** |

Đơn vị `m` là **triệu VND**. Không có khoản thuế thu nhập doanh nghiệp, lãi vay hay đầu tư ban đầu trong phép tính này. “Lãi +17,8 triệu” là **operating contribution profit của CVP model**, không tự là net profit kế toán.

### 9.1. Forecast bán 260 gói không tự chứng minh sẽ đạt

Giả sử bảng kế hoạch baseline có **260 gói** với mix 5:3:2 (**26 khối**). Khi đó A=130, B=78, C=52 và:

\[
\Pi_0(260)=260(530.000)-120.000.000
=\boxed{17.800.000\text{ VND}}.
\]

Đây là **kết quả điều kiện “nếu bán 260 gói như giả định”**, chưa có dữ liệu chứng minh cầu thị trường đạt 260. Phải kiểm tra dự báo bán hàng, nguồn cung và mix thực tế trước khi ra quyết định.

## 10. Bảng thuật ngữ và ba phép tính thường bị trộn

| Thuật ngữ | Công thức | Diễn giải |
| --- | --- | --- |
| **Unit contribution** `m_i` | `p_i-v_i` | Một gói i đóng góp bao nhiêu sau biến phí |
| **WACM** `\overline m` | `\sum_iw_im_i` | Đóng góp bình quân trên một gói, theo **mix đơn vị** |
| **CM ratio** `\overline r` | `\overline m/\overline p` | Đóng góp trên 1 đồng doanh thu với mix cố định |
| **Break-even units (liên tục)** | `F/\overline m` | Nghiệm toán học khi được chia nhỏ sản lượng |
| **Break-even units (khối nguyên)** | `\lceil F/M_{\mathrm{bundle}}\rceil\times b` | Sản lượng giữ đúng một khối tỷ lệ nguyên dài b |
| **Break-even revenue (liên tục)** | `F/\overline r` | Doanh thu lý thuyết bù F ở mix đã giả định |
| **Operating profit** | `\sum_iq_im_i-F` | Lợi nhuận theo mô hình CVP |
| **Unit sales mix** | `q_i/\sum_j q_j` | Tỷ trọng sản lượng, **không phải tỷ trọng tiền** |

**Mức hòa vốn trả lời câu hỏi cần bán bao nhiêu để đạt lợi nhuận 0; nó không trả lời sẽ bán được bao nhiêu.** Biến cầu và biến mix sau khi đổi giá cần ước lượng riêng.

## 11. Kịch bản 1: tăng giá A thêm 10%, mix giữ nguyên

Giả định:

- Giá bán thuần A từ **1,00 triệu lên 1,10 triệu VND** trên gói.
- Biến phí A vẫn **0,70 triệu** trong kịch bản này.
- Giá, biến phí B và C giữ nguyên.
- Mix đơn vị vẫn **50% A / 30% B / 20% C**.
- Định phí vẫn **120 triệu/tháng**.

Biên đóng góp A mới:

\[
m'_A=1{,}10-0{,}70=\boxed{0{,}40\text{ triệu/gói}}.
\]

WACM mới:

\[
\overline m_1
=0{,}50(0{,}40)+0{,}30(0{,}60)+0{,}20(1{,}00)
=0{,}20+0{,}18+0{,}20
=\boxed{0{,}58\text{ triệu/gói}}.
\]

Hòa vốn liên tục:

\[
Q_1^*=\frac{120}{0{,}58}
\approx206{,}8966,\quad
\lceil Q_1^*\rceil=\boxed{207\text{ gói lý thuyết}}.
\]

Với **mix nguyên 5:3:2**, mỗi khối 10 gói tạo:

\[
M_{\mathrm{bundle},1}
=5(0{,}4)+3(0{,}6)+2(1{,}0)
=\boxed{5{,}8\text{ triệu}}.
\]

\[
B_{\mathrm{BE},1}
=\left\lceil\frac{120}{5{,}8}\right\rceil
=21\text{ khối}
\ \Rightarrow\
\boxed{210\text{ gói đúng mix}}.
\]

Lợi nhuận tại 210 gói:

\[
21(5{,}8)-120=\boxed{+1{,}8\text{ triệu VND}}.
\]

Nếu mix và biến phí thực sự giữ nguyên, việc tăng giá A làm WACM tăng **50.000 VND/gói** và giảm ngưỡng exact-mix từ **230 xuống 210 gói**. Nhưng đây mới là **tác động kế toán điều kiện**, chưa mô hình hóa việc khách có sẵn lòng trả giá mới hay không.

### 11.1. Hòa vốn doanh thu khi giá A tăng

Giá bình quân mới:

\[
\overline p_1
=0{,}50(1{,}1)+0{,}30(1{,}5)+0{,}20(2{,}0)
=\boxed{1{,}40\text{ triệu}}.
\]

Tỷ suất đóng góp:

\[
\overline r_1=0{,}58/1{,}40\approx41{,}43\%.
\]

Doanh thu hòa vốn liên tục:

\[
R_1^*=\frac{120\times1{,}40}{0{,}58}
\approx\boxed{289{,}655\text{ triệu VND}}.
\]

Ở mix nguyên 210 gói, doanh thu là `210\times1{,}4=294` triệu. **Doanh thu hòa vốn thấp hơn** cơ sở 305,66m theo mô hình, nhưng cần kiểm chứng phản ứng cầu trước khi coi đó là kết quả kinh doanh sẽ xảy ra.

## 12. Kịch bản 2: giảm giá B 10%, mix giữ nguyên

Giả định giá B từ `1{,}50` còn `1{,}35` triệu VND, biến phí vẫn `0{,}90`:

\[
m'_B=1{,}35-0{,}90=\boxed{0{,}45\text{ triệu/gói}}.
\]

WACM:

\[
\overline m_2
=0{,}50(0{,}30)+0{,}30(0{,}45)+0{,}20(1{,}00)
=0{,}15+0{,}135+0{,}20
=\boxed{0{,}485\text{ triệu/gói}}.
\]

Nghiệm liên tục và trần:

\[
Q_2^*=\frac{120}{0{,}485}
\approx247{,}4227,
\quad
\lceil Q_2^*\rceil=\boxed{248}.
\]

Contribution một khối mix 5:3:2:

\[
5(0{,}30)+3(0{,}45)+2(1{,}00)
=1{,}50+1{,}35+2{,}00
=\boxed{4{,}85\text{ triệu}}.
\]

\[
B_{\mathrm{BE},2}
=\left\lceil120/4{,}85\right\rceil
=25,
\quad\boxed{Q_{\mathrm{BE,exact}}=250\text{ gói}}.
\]

Lợi nhuận ở 250 gói:

\[
25(4{,}85)-120=\boxed{+1{,}25\text{ triệu}}.
\]

**Giảm giá B có thể giúp bán thêm đơn**, nhưng nếu không tạo đủ tăng trưởng về số lượng hoặc chuyển mix thì contribution giảm. Để so với baseline tại `Q=260` gói:

\[
\Pi_2(260)=260(0{,}485)-120
=\boxed{6{,}1\text{ triệu}},
\]

thấp hơn baseline **17,8 triệu** ở cùng số lượng. Chưa thể kết luận giảm giá “tốt” nếu không ước lượng số gói tăng thêm, mix sau giảm giá và chi phí liên quan.

### 12.1. Điều kiện số lượng để giữ lợi nhuận baseline

Muốn đạt ít nhất lợi nhuận baseline `17{,}8` triệu theo WACM mới:

\[
Q\overline m_2-120\ge17{,}8
\Rightarrow Q\ge\frac{137{,}8}{0{,}485}
\approx284{,}124.
\]

Cần **ít nhất 285 gói lý thuyết**, hoặc **290 gói** nếu giữ chính xác mix 5:3:2 theo từng khối 10 gói. Con số đó là **mục tiêu số lượng cần thiết theo giả định**, chưa phải dự báo sẽ bán được nhờ giảm giá.

## 13. Kịch bản 3: thay mix A20%–B30%–C50%, giá giữ nguyên

Giả định cơ cấu đơn vị đổi từ `(50\%,30\%,20\%)` sang:

\[
(w'_A,w'_B,w'_C)=(0{,}20,0{,}30,0{,}50).
\]

Giá và biến phí **không thay đổi** so với bảng cơ sở. WACM mới:

\[
\overline m_3
=0{,}20(0{,}30)+0{,}30(0{,}60)+0{,}50(1{,}00)
=0{,}06+0{,}18+0{,}50
=\boxed{0{,}74\text{ triệu/gói}}.
\]

Hòa vốn liên tục:

\[
Q_3^*=\frac{120}{0{,}74}
\approx162{,}1622,
\quad
\lceil Q_3^*\rceil=\boxed{163\text{ gói}}.
\]

Mix mới có khối chính xác **2 A + 3 B + 5 C**, tổng 10 gói. Contribution một khối:

\[
2(0{,}30)+3(0{,}60)+5(1{,}00)
=0{,}60+1{,}80+5{,}00
=\boxed{7{,}40\text{ triệu VND}}.
\]

Số khối:

\[
B_{\mathrm{BE},3}
=\left\lceil120/7{,}40\right\rceil
=\boxed{17\text{ khối}},
\quad
Q_{\mathrm{BE,exact}}=\boxed{170\text{ gói}}.
\]

Lợi nhuận tại 17 khối:

\[
17(7{,}4)-120=\boxed{+5{,}8\text{ triệu}}.
\]

**Giảm từ 230 xuống 170 gói hòa vốn** khi mix chuyển nhiều sang C là kết quả của WACM tăng từ 530k lên 740k. Tuy nhiên C có thể yêu cầu **nhân lực, thời gian, vật tư hoặc mức cầu khác** so với A. Chỉ đổi tỷ trọng trong bảng tính không làm khách chuyển lên gói cao cấp ngoài đời.

### 13.1. Doanh thu hòa vốn cũng thay, không chỉ số lượng

Giá bình quân mix mới:

\[
\overline p_3=0{,}2(1)+0{,}3(1{,}5)+0{,}5(2)
=\boxed{1{,}65\text{ triệu VND/gói}}.
\]

Biến phí bình quân:

\[
\overline v_3=0{,}2(0{,}7)+0{,}3(0{,}9)+0{,}5(1)
=0{,}14+0{,}27+0{,}50
=\boxed{0{,}91\text{ triệu}}.
\]

\[
\overline r_3=0{,}74/1{,}65\approx44{,}85\%,
\]
\[
R_3^*=120(1{,}65)/0{,}74
\approx\boxed{267{,}568\text{ triệu VND}}.
\]

Với mix nguyên 170 gói, doanh thu `170\times1{,}65=\boxed{280{,}5\text{ triệu}}`. Một doanh nghiệp có thể cần ít **gói** hơn và ít **doanh thu hòa vốn** hơn nếu tỷ suất đóng góp tăng; nhưng giá trung bình thực mỗi gói lại cao hơn.

## 14. Kịch bản 4: tăng giá A 10% và đồng thời chuyển mix sang C

Không cộng “giảm 20 gói do tăng giá A” với “giảm 60 gói do mix mới” để lấy kết quả cuối. Tại sao? Vì **hiệu ứng tăng giá A phụ thuộc tỷ trọng A ở kịch bản cuối**:

- Giá A mới: `1{,}10` triệu; contribution A mới: `0{,}40` triệu.
- B và C giữ giá/biến phí.
- Mix mới: A20%/B30%/C50%.

WACM chung:

\[
\overline m_4
=0{,}20(0{,}40)+0{,}30(0{,}60)+0{,}50(1{,}00)
=0{,}08+0{,}18+0{,}50
=\boxed{0{,}76\text{ triệu/gói}}.
\]

Hòa vốn:

\[
Q_4^*=120/0{,}76
\approx157{,}8947,\quad
\lceil Q_4^*\rceil=\boxed{158}.
\]

Khối mới gồm 2 A, 3 B, 5 C:

\[
M_{\mathrm{bundle},4}
=2(0{,}40)+3(0{,}60)+5(1{,}00)
=\boxed{7{,}60\text{ triệu}},
\]
\[
B_{\mathrm{BE},4}
=\lceil120/7{,}60\rceil=16
\quad\Rightarrow\quad
\boxed{160\text{ gói giữ đúng mix}}.
\]

Lợi nhuận đúng mix 160 gói:

\[
16(7{,}6)-120=\boxed{1{,}6\text{ triệu VND}}.
\]

Tại mix mới, tỷ trọng A chỉ còn **20%**, nên tăng contribution A 100k chỉ làm WACM toàn mix tăng **20k**, từ 740k lên 760k. Nếu dùng tỷ trọng A **50% của baseline** cho hiệu ứng giá trong mix mới, sẽ phóng đại phần tăng contribution của A.

### 14.1. Giá bình quân và tỷ suất đóng góp của kịch bản kết hợp

\[
\overline p_4
=0{,}2(1{,}1)+0{,}3(1{,}5)+0{,}5(2)
=\boxed{1{,}67\text{ triệu}},
\]
\[
\overline r_4=0{,}76/1{,}67\approx45{,}51\%,
\]
\[
R_4^*=120(1{,}67)/0{,}76
\approx\boxed{263{,}684\text{ triệu VND}}.
\]

Mô hình này giữ nguyên F. Nếu chuyển sang C nhiều đòi thêm nhân lực, bảo hành, tồn kho hoặc đầu tư thì **F và biến phí phải cập nhật**, không thể giữ “hiệu quả mix” chỉ trên file giá.

## 15. Bảng so sánh bốn kịch bản chính và baseline

**Mọi giá trị đều là giả định điều kiện trong cùng tháng, F=120 triệu VND.** Đơn vị WACM: triệu VND/gói; revenue BE: triệu VND.

| Kịch bản | Mix A/B/C theo gói | CM A/B/C (m) | WACM (m) | `Q^*=F/WACM` | Trần lý thuyết | Exact-mix BE | Revenue BE liên tục |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| **0. Cơ sở** | 50/30/20 | 0,30/0,60/1,00 | **0,530** | **226,415** | **227** | **230** | **305,660** |
| **1. A +10% giá** | 50/30/20 | 0,40/0,60/1,00 | **0,580** | **206,897** | **207** | **210** | **289,655** |
| **2. B −10% giá** | 50/30/20 | 0,30/0,45/1,00 | **0,485** | **247,423** | **248** | **250** | **322,887** |
| **3. Mix C cao** | 20/30/50 | 0,30/0,60/1,00 | **0,740** | **162,162** | **163** | **170** | **267,568** |
| **4. A +10%, mix C cao** | 20/30/50 | 0,40/0,60/1,00 | **0,760** | **157,895** | **158** | **160** | **263,684** |

Để điền ô revenue BE của kịch bản 2, giá bình quân:

\[
\overline p_2=0{,}5(1)+0{,}3(1{,}35)+0{,}2(2)
=0{,}5+0{,}405+0{,}4=\boxed{1{,}305\text{ triệu}}.
\]

\[
R_2^*=120(1{,}305)/0{,}485
\approx\boxed{322{,}887\text{ triệu VND}}.
\]

**Con số 322,887 triệu VND trong bảng** là doanh thu hòa vốn liên tục ở giả định B giảm giá, không phải mục tiêu doanh thu đã được kiểm chứng từ thị trường. Nó **cao hơn** mức cơ sở 305,660 triệu do tỷ suất đóng góp thấp hơn.

### 15.1. Đối soát exact-mix tại ngưỡng

| Kịch bản | Khối exact | Số gói A/B/C ở ngưỡng | Total CM | Profit tại exact-mix BE |
| --- | ---: | --- | ---: | ---: |
| Cơ sở | 23 | 115/69/46 | **121,9m** | **+1,9m** |
| A +10% | 21 | 105/63/42 | **121,8m** | **+1,8m** |
| B −10% | 25 | 125/75/50 | **121,25m** | **+1,25m** |
| Mix C cao | 17 | 34/51/85 | **125,8m** | **+5,8m** |
| A +10%, mix C cao | 16 | 32/48/80 | **121,6m** | **+1,6m** |

Số gói exact-mix là bội của 10, nên lợi nhuận tại ngưỡng **thường dương**, không bắt buộc bằng đúng 0. **Điểm hòa vốn về kinh tế** là mức bắt đầu không lỗ khi điều kiện nguyên và tỷ trọng đã cho được thỏa mãn.

## 16. Hòa vốn giảm không có nghĩa lợi nhuận dự báo tăng

Giả định ban đầu **bán 260 gói** với mix A50/B30/C20:

\[
\Pi_0(260)=260(0{,}53)-120=\boxed{17{,}8\text{ triệu}}.
\]

### 16.1. Sau tăng giá A, nếu lượng bán giảm từ 260 xuống 230

Giả định mix vẫn cơ sở để tách riêng tác động **giá và số lượng**:

\[
\Pi_1(230)=230(0{,}58)-120
=133{,}4-120
=\boxed{13{,}4\text{ triệu}}.
\]

Mặc dù hòa vốn exact-mix đã giảm **230 → 210 gói**, lợi nhuận **giảm từ 17,8 xuống 13,4 triệu** vì lượng dự kiến giảm tới 230 gói.

### 16.2. Ngưỡng volume để giữ nguyên lợi nhuận baseline

Muốn `\Pi_1(Q)\ge\Pi_0(260)=17{,}8`:

\[
0{,}58Q-120\ge17{,}8
\quad\Longleftrightarrow\quad
Q\ge\frac{137{,}8}{0{,}58}
\approx237{,}5862.
\]

Tức **ít nhất 238 gói** theo xấp xỉ unit liên tục/làm tròn, hoặc **240 gói** nếu cần giữ mix nguyên 5:3:2. Khi bán 240 gói:

\[
240(0{,}58)-120
=\boxed{19{,}2\text{ triệu}},
\]

cao hơn baseline **1,4 triệu**.

Theo mức sản lượng cơ sở 260, phần giảm tối đa về tổng gói để **giữ contribution trước F không giảm**:

\[
1-\frac{0{,}53}{0{,}58}
\approx\boxed{8{,}62\%}.
\]

Nếu số gói thực giảm **11,54%** từ 260 còn 230, mức giảm đó **vượt ngưỡng 8,62%**, nên lợi nhuận giảm trong mô hình.

### 16.3. Chỉ số cầu phải phân biệt các gói

“Tăng giá A 10% làm tổng gói giảm 11,54%” ở đây chỉ là **giả định kịch bản**, không phải một ước lượng độ co giãn đã xác minh. Nếu A tăng giá, khách có thể chuyển sang B/C hoặc không mua. Khi ấy mix cũng đổi và không thể giữ WACM `0{,}58` như mô hình “chỉ volume đổi” một cách tự động.

## 17. Mix C cao cũng có thể giảm lợi nhuận nếu tổng lượng sụt mạnh

Mix mới A20/B30/C50 có WACM **0,74 triệu**. Dù chỉ cần **170 gói exact mix** để hòa vốn, giả định thực tế chỉ bán **180 gói**:

\[
\Pi_3(180)=180(0{,}74)-120
=133{,}2-120
=\boxed{13{,}2\text{ triệu}},
\]

thấp hơn baseline 260 gói, profit **17,8 triệu**. Nếu bán **200 gói** mix mới:

\[
\Pi_3(200)=200(0{,}74)-120
=\boxed{28{,}0\text{ triệu}},
\]

cao hơn baseline. Muốn giữ lợi nhuận baseline:

\[
Q\ge137{,}8/0{,}74
\approx186{,}2162\text{ gói}.
\]

Nếu bắt buộc mix 2:3:5 theo khối 10 gói, cần **ít nhất 190 gói** để đạt hoặc vượt lợi nhuận 17,8 triệu. Kết quả vẫn phụ thuộc vào khả năng **bán được** 190 gói mix mới, không chỉ việc C có contribution cao.

## 18. Vì sao không được cộng riêng hiệu ứng giá và mix?

Công thức WACM là:

\[
\overline m(\mathbf p,\mathbf v,\mathbf w)
=\sum_i w_i(p_i-v_i).
\]

Khi cả giá và mix thay đổi:

\[
\Delta\overline m
=\sum_i(w'_im'_i-w_im_i).
\]

Ta có thể phân rã **chính xác** theo một thứ tự giả định:

\[
\Delta\overline m
=\underbrace{\sum_iw_i(m'_i-m_i)}_{\text{Price/cost effect tại mix cũ}}
+\underbrace{\sum_i(w'_i-w_i)m'_i}_{\text{Mix effect tại biên mới}}.
\]

Hoặc đổi thứ tự:

\[
\Delta\overline m
=\underbrace{\sum_i(w'_i-w_i)m_i}_{\text{Mix effect tại biên cũ}}
+\underbrace{\sum_iw'_i(m'_i-m_i)}_{\text{Price/cost effect tại mix mới}}.
\]

**Hai cách đều cộng ra cùng tổng**, nhưng phần gán riêng cho “price” và “mix” khác do có **tương tác**. Đây là **phân rã kế toán**, không chứng minh thay đổi giá gây ra thay đổi mix.

### 18.1. Số học trong kịch bản 4

Tổng thay đổi WACM từ baseline:

\[
0{,}76-0{,}53=\boxed{+0{,}23\text{ triệu/gói}}.
\]

Phân rã thứ tự **giá trước, mix sau**:

- Giá A +0,1m tại mix A50%: `0{,}5\times0{,}1=+0{,}05m`.
- Chuyển mix tại bộ margin mới: `0{,}76-0{,}58=+0{,}18m`.
- Tổng `0{,}05+0{,}18=+0{,}23m`.

Phân rã thứ tự **mix trước, giá sau**:

- Mix mới ở giá cũ: `0{,}74-0{,}53=+0{,}21m`.
- Giá A +0,1m tại mix A20%: `0{,}2\times0{,}1=+0{,}02m`.
- Tổng `0{,}21+0{,}02=+0{,}23m`.

Không gọi một con số “effect do tăng giá” duy nhất mà không nói **thứ tự/benchmark**. Nếu cần phân bổ tương tác một cách đối xứng, có thể dùng **Shapley-style decomposition**, nhưng vẫn chỉ là phân rã giá trị đo được, không tự là tác động nhân quả.

## 19. Mức an toàn doanh số và đòn bẩy hoạt động

Hai metric bổ sung giúp quản lý hiểu **còn cách ngưỡng hòa vốn bao xa** và mức lợi nhuận nhạy với doanh số ra sao.

### 19.1. Margin of safety

Với forecast `Q_{\mathrm{plan}}` và break-even units `Q_{\mathrm{BE}}` cùng mix/định phí:

\[
\operatorname{MOS}_{units}
=Q_{\mathrm{plan}}-Q_{\mathrm{BE}},
\]
\[
\operatorname{MOS}_{rate}
=\frac{Q_{\mathrm{plan}}-Q_{\mathrm{BE}}}{Q_{\mathrm{plan}}}.
\]

Baseline forecast **260 gói**, ngưỡng exact-mix **230 gói**:

\[
\operatorname{MOS}_{units}=260-230=\boxed{30\text{ gói}},
\]
\[
\operatorname{MOS}_{rate}=30/260
\approx\boxed{11{,}54\%}.
\]

Số này chỉ là **biên dự phòng theo số gói trong mô hình giữ đúng mix**. Nó không phải xác suất có lãi hay khoảng tin cậy. Nếu mix/giá/biến phí thay đổi, đường hòa vốn dịch và MOS phải tính lại.

Nếu dùng nghiệm **liên tục** 226,415, margin of safety rate thành:

\[
(260-226{,}415)/260\approx12{,}92\%.
\]

**Phải ghi loại ngưỡng đã dùng**: exact-mix 11,54% khác continuous 12,92% do ràng buộc gói nguyên.

### 19.2. Degree of operating leverage (DOL)

Tại một điểm có operating profit dương, mix và unit CM cố định:

\[
\boxed{\operatorname{DOL}=
\frac{\text{Total contribution}}{\text{Operating profit}}
=\frac{Q\overline m}{Q\overline m-F}.}
\]

Ở baseline 260 gói:

\[
\operatorname{DOL}
=137{,}8/17{,}8
\approx\boxed{7{,}74}.
\]

Nghĩa là **xấp xỉ cục bộ**, nếu tổng sản lượng tăng 1% với mix, giá, biến phí và F **không đổi**, operating profit tăng khoảng 7,74% tại điểm này. **Không** diễn giải DOL như hệ số nhân doanh thu hay một cam kết lợi nhuận: gần điểm hòa vốn lợi nhuận nhỏ khiến DOL lớn và rất nhạy; tại lợi nhuận bằng 0 công thức không xác định.

## 20. Mục tiêu lợi nhuận khác với chỉ hòa vốn

Nếu cần lợi nhuận mục tiêu `T>0`:

\[
\boxed{
Q_{\mathrm{target}}^*=\frac{F+T}{\overline m}.
}
\]

**Ví dụ ngay trên baseline:** mục tiêu **20 triệu VND/tháng**, định phí **120 triệu**, WACM **0,53 triệu/gói**.

\[
Q_{\mathrm{target}}^*
=\frac{120+20}{0{,}53}
\approx264{,}1509\text{ gói}.
\]

Trần theo unit liên tục là **265 gói**. Nếu giữ mix 5:3:2, mỗi khối 10 gói tạo **5,3 triệu**, cần:

\[
\left\lceil140/5{,}3\right\rceil=27\text{ khối}
\Rightarrow\boxed{270\text{ gói}}.
\]

Lợi nhuận thực theo mô hình tại 270 gói:

\[
27(5{,}3)-120=\boxed{23{,}1\text{ triệu VND}},
\]

vượt mục tiêu 20 triệu do chỉ bán được **cả khối**. Không ghi 265 gói là kế hoạch đáp ứng chính xác mix nếu ràng buộc bắt buộc bội 10.

### 20.1. Thuế thu nhập và dòng tiền không nằm trong T

`T=20` triệu ở đây là **mục tiêu operating profit của CVP**, chưa tính thuế thu nhập, lãi vay, khấu hao ngoài F hoặc dòng tiền. Nếu quyết định yêu cầu **after-tax profit** hoặc **cash break-even**, phải dựng định nghĩa riêng, không chỉ thay nhãn.

## 21. Định phí bậc thang và công suất: không được chia sai F

Giả sử doanh nghiệp có hai mức vận hành:

| Phạm vi tổng gói/tháng | Tổng định phí tương ứng | Điều kiện công suất |
| --- | ---: | --- |
| **0–300 gói** | **120 triệu VND** | Hệ thống và nhân sự cơ sở |
| **301–600 gói** | **150 triệu VND** | Phải mở rộng năng lực; +30 triệu/tháng |

Đây là **một giả định mới về mô hình công suất**, dùng để stress-test chứ không thay đổi các phép tính baseline (vì baseline hòa vốn dưới 300).

Lợi nhuận trở thành **hàm từng đoạn**:

\[
\Pi(Q)=
\begin{cases}
Q\overline m-120,&0\le Q\le300,\\
Q\overline m-150,&300<Q\le600.
\end{cases}
\]

**Đơn vị tiền ở biểu thức trên là triệu VND**, nên `\overline m` cũng đo bằng triệu/gói.

### 21.1. Stress case: giá tất cả ba gói giảm 20%

**Tình huống riêng, không gộp vào bảng chính:** nếu giá ròng của A/B/C đều giảm 20%, còn biến phí như cũ:

| Gói | Giá mới (triệu) | Biến phí (triệu) | CM mới (triệu/gói) |
| --- | ---: | ---: | ---: |
| A | 0,80 | 0,70 | **0,10** |
| B | 1,20 | 0,90 | **0,30** |
| C | 1,60 | 1,00 | **0,60** |

Ở mix cơ sở 50/30/20:

\[
\overline m_{\mathrm{stress}}
=0{,}5(0{,}1)+0{,}3(0{,}3)+0{,}2(0{,}6)
=0{,}05+0{,}09+0{,}12
=\boxed{0{,}26\text{ triệu/gói}}.
\]

Nếu **cứ chia F=120 triệu**, nghiệm:

\[
120/0{,}26\approx461{,}54\text{ gói}.
\]

Nhưng **461,54 > 300** nên mức F=120 **không còn hợp lệ**; không thể báo “462 gói là hòa vốn” dưới mô hình công suất. Muốn đạt sản lượng đó phải bước sang vùng định phí **150 triệu**:

\[
Q^*_{\mathrm{expanded}}
=150/0{,}26
\approx576{,}9231,
\]

và `\lceil Q^*\rceil=577` nằm trong vùng **301–600**, vì vậy nhất quán về **phạm vi công suất**.

Nếu giữ **mix nguyên 5:3:2**, contribution một khối:

\[
5(0{,}1)+3(0{,}3)+2(0{,}6)
=0{,}5+0{,}9+1{,}2
=\boxed{2{,}6\text{ triệu/khối}}.
\]

\[
B_{\mathrm{BE,stress}}
=\left\lceil150/2{,}6\right\rceil
=58,
\quad
\boxed{580\text{ gói exact mix}}.
\]

Ở 580 gói, profit:

\[
580(0{,}26)-150
=150{,}8-150
=\boxed{0{,}8\text{ triệu}}.
\]

Con số 580 chỉ **khả thi trong mô hình** nếu công suất mở rộng đạt 600 và có **cầu thực tế đủ mua 580 gói ở giá mới**. Nếu công suất mở rộng chỉ 550, kịch bản stress **không có điểm hòa vốn khả thi trong tập công suất cho phép**.

### 21.2. Ở ranh giới mở rộng, profit có thể giảm đột ngột

Stress case:

\[
\Pi(300)=300(0{,}26)-120
=\boxed{-42\text{ triệu}},
\]
\[
\Pi(301)=301(0{,}26)-150
=\boxed{-71{,}74\text{ triệu}}.
\]

Dù bán thêm một gói, profit **giảm do phải chịu thêm 30 triệu định phí**. Vì vậy lợi nhuận không phải lúc nào cũng tăng liên tục theo Q khi **F thay đổi theo bậc**. Khi bài toán có nhiều bậc, phải **kiểm nghiệm nghiệm hòa vốn trong đúng khoảng công suất** tương ứng với F đã dùng.

## 22. Công suất theo gói và công suất theo nguồn lực khác nhau

Giả định “300 gói/tháng” đơn giản hóa tất cả A/B/C dùng công suất như nhau. Trong thực tế, gói cao cấp C có thể tốn nhiều giờ nhân sự hoặc xe hơn.

Nếu `h_i` là số giờ nguồn lực trên gói i, công suất phải xét:

\[
\boxed{\sum_i h_iq_i\le H},
\]

trong đó `H` là tổng giờ có thể cung cấp. Ví dụ **độc lập**:

- A cần 1 giờ, B cần 2 giờ, C cần 3 giờ.
- Mix 2:3:5 có tổng giờ một khối `2(1)+3(2)+5(3)=23` giờ.
- Hòa vốn exact-mix **170 gói = 17 khối** cần `17\times23=\boxed{391\text{ giờ}}`.

Nếu đội có tối đa **350 giờ**, kế hoạch **không khả thi** dù phép tính contribution nói hòa vốn ở 170 gói. Phải tăng giờ, cải thiện năng suất, điều chỉnh mix hoặc giá/biến phí. **Không cộng 391 giờ vào chi phí** khi chưa định nghĩa chi phí sử dụng giờ; đây là **một ràng buộc công suất**, chưa phải một khoản tiền.

## 23. Khi mix không cố định, hòa vốn là một bài toán tối ưu

Nếu quản lý có thể chọn `q_A,q_B,q_C`, bài toán:

\[
\text{Tìm } \min Q=q_A+q_B+q_C,
\]

với điều kiện:

\[
\sum_iq_im_i\ge F,\qquad
q_i\in\mathbb Z_{\ge0},\qquad
\sum_iq_i=Q.
\]

Thêm ràng buộc thực tế:

\[
L_iQ\le q_i\le U_iQ,
\]
\[
\sum_i h_iq_i\le H,\quad
q_i\le D_i(p_i,\text{điều kiện thị trường}),
\]

trong đó `L_i,U_i` là giới hạn mix đã công bố, `H` công suất và `D_i` là **giới hạn cầu** có cơ sở. Với mix bắt buộc 5:3:2, thay bằng:

\[
q_A=5k,\qquad q_B=3k,\qquad q_C=2k,\quad k\in\mathbb Z_{\ge0}.
\]

Nếu **không có bất kỳ ràng buộc mix/cầu/công suất**, tối thiểu số gói thường chỉ cần bán gói có CM cao nhất, trong bảng là C:

\[
120.000.000/1.000.000=120\text{ gói C}.
\]

Điều đó **đúng về đại số của bài toán quá đơn giản**, nhưng không phải một chiến lược được chứng minh khả thi. Khách có nhu cầu khác nhau, năng lực cung ứng, giá chấp nhận và thời gian phục vụ không thể bỏ qua. WACM là cách **ước lượng dưới mix đã giả định**, không là công cụ tối ưu hóa danh mục nếu mix thực sự có thể thay đổi.

### 23.1. Nghiệm nguyên là bài toán có ràng buộc, không chỉ `CEILING`

Với mix không phải tỷ số nguyên đơn giản, giữ các điều kiện `q_i\in\mathbb Z_{\ge0}`, tổng Q, share bounds, demand caps và nguồn lực có thể cần **integer linear programming (ILP)**. Giải gần đúng bằng WACM cho định hướng; trước khi cam kết số đơn phải đối soát **từng gói** và tình huống nếu không đủ cung/cầu.

## 24. Một gói có biên âm và hệ quả cho portfolio

**Ví dụ độc lập:** giảm giá A xuống **600.000 VND** trong khi biến phí A vẫn **700.000 VND**:

\[
m_A=600.000-700.000
=\boxed{-100.000\text{ VND/gói}}.
\]

Mỗi gói A bán thêm **làm giảm** total contribution 100.000 VND nếu không có tác động kèm theo nào khác. Với mix cơ sở 50/30/20:

\[
\overline m
=0{,}5(-0{,}1)+0{,}3(0{,}6)+0{,}2(1{,}0)
=-0{,}05+0{,}18+0{,}20
=\boxed{0{,}33\text{ triệu/gói}}.
\]

Portfolio vẫn có WACM dương do B/C bù chéo, nên toán học có thể cho điểm hòa vốn `120/0{,}33\approx363{,}64` gói nếu mix giữ nguyên và F phù hợp. Nhưng theo mô hình công suất bậc ở mục 21, con số này **vượt 300**, phải **đánh giá lại F**, không dùng trực tiếp nó như kế hoạch hoàn chỉnh.

Không nên kết luận gói A giá âm “luôn phải xóa”: có thể là sản phẩm mồi, tạo cơ hội cross-sell hợp lệ hoặc đáp ứng cam kết hợp đồng. Tuy vậy, **giá trị tăng thêm của cross-sell phải được chứng minh**, không tự giả định các khoản đó đã xuất hiện trong WACM. Việc giá dưới biến phí kéo dài còn có thể gây rủi ro kinh tế/đạo đức/giá và cần thẩm định theo chính sách áp dụng.

## 25. Giá thay đổi có thể làm biến phí thay đổi theo

Trên bảng chính, khi tăng giá A từ 1,0 lên 1,1 triệu ta **giữ v_A=0,7 triệu**. Nhưng không phải biến phí nào cũng cố định:

- Phí thanh toán có thể bằng **tỷ lệ phần trăm giá bán**.
- Chi phí hỗ trợ có thể tăng nếu gói cao cấp yêu cầu nhiều dịch vụ.
- Hoa hồng đối tác có thể tính trên **doanh thu ròng**.
- Ưu đãi hoặc thuế liên quan giá có thể thay đổi.
- Biến phí cung ứng có thể tăng ở mức công suất cao hoặc theo vùng.

Nếu `v_i(p_i)=a_i+b_ip_i`, thì:

\[
m_i(p_i)=p_i-[a_i+b_ip_i]
=(1-b_i)p_i-a_i.
\]

Biên tăng khi giá tăng `\Delta m_i=(1-b_i)\Delta p_i`, **không** nhất thiết bằng toàn bộ `\Delta p_i`.

**Ví dụ độc lập:** A có cost cố định trên đơn **650k** và phí tỷ lệ giá **5%**:

- Ở giá 1m, variable cost `650k+50k=700k`, CM **300k**.
- Ở giá 1,1m, variable cost `650k+55k=705k`, CM **395k**.

Tăng giá 100k chỉ tăng CM **95k**, không phải 100k. Nếu dùng đúng cost model này ở mix cơ sở, WACM sau tăng giá A sẽ là `0{,}5(0{,}395)+0{,}3(0{,}6)+0{,}2(1)=\boxed{0{,}5775}` triệu, **khác 0,580** của kịch bản 1. Hai kết quả thuộc **hai giả định biến phí khác nhau**, không được gộp.

## 26. Độ nhạy theo giá, mix và định phí

Ở `Q^*=F/\overline m` với `\overline m>0`, một thay đổi nhỏ cho thấy:

\[
\frac{\partial Q^*}{\partial F}=\frac1{\overline m}>0,
\qquad
\frac{\partial Q^*}{\partial \overline m}
=-\frac{F}{\overline m^2}<0.
\]

**Nghĩa:** định phí tăng thì ngưỡng cần bán tăng; WACM tăng thì ngưỡng giảm. Khi WACM rất nhỏ, cùng một thay đổi biến phí/giá có thể làm Q* thay đổi rất lớn. **Đạo hàm là độ nhạy tại chỗ** trong mô hình liên tục, không tự thể hiện bước nhảy của số nguyên/định phí bậc.

Với `\overline m=\sum_iw_i(p_i-v_i)` và giữ `w_i,v_i` cố định:

\[
\frac{\partial\overline m}{\partial p_i}=w_i.
\]

Ở baseline, tăng giá A thêm `\Delta p_A=0{,}1` triệu làm WACM tăng `w_A\Delta p_A=0{,}5(0{,}1)=0{,}05` triệu, khớp kịch bản 1. Nếu mix thay đổi, derivative phải tính tại **mix mới** hoặc tính WACM chung như mục 14.

### 26.1. Khi mix tăng C, tỷ trọng nào phải giảm?

Vì tổng `\sum_iw_i=1`, không thể tăng `w_C` mà giữ nguyên tất cả `w_A,w_B`. Một phép phân tích mix có ý nghĩa cần nói **C thay thế tỷ trọng của sản phẩm nào**.

Trong kịch bản 3, C tăng **30 điểm phần trăm**, A giảm **30 điểm**, B giữ nguyên. Vì `m_C-m_A=1{,}0-0{,}3=0{,}7` triệu/gói:

\[
\Delta\overline m
=0{,}30(m_C-m_A)
=0{,}30(0{,}70)
=\boxed{+0{,}21\text{ triệu/gói}},
\]

đúng bằng `0{,}74-0{,}53`. Nếu C tăng bằng cách thay B thay vì A, tác động khác; không có “hiệu ứng C tăng 30 điểm” duy nhất thiếu sản phẩm bị thay thế.

## 27. Kế hoạch phân tích từ dữ liệu giao dịch thực

Nếu được triển khai trong doanh nghiệp, nên xây quy trình:

1. **Định nghĩa đơn vị:** một gói fulfilled, ký hiệu A/B/C; chỉ đếm đúng một lần sau hoàn/hủy, không nhầm với số giao dịch thanh toán.
2. **Chốt thời gian:** ví dụ tháng lịch 2026-11 theo timezone tài chính, có `data_as_of` và policy điều chỉnh sau kỳ.
3. **Net price:** doanh thu thuộc về doanh nghiệp trên một gói, sau discount/refund phù hợp, loại phần tiền thu hộ và thuế không thuộc doanh thu.
4. **Variable cost:** đối tác, phí thanh toán, hỗ trợ biến đổi và chi phí liên quan **trong cùng scope**; xử lý cost chưa phân bổ.
5. **Fixed cost:** bảng định phí/tháng ở công suất thực, phân biệt khoản thay đổi theo bậc hoặc one-time.
6. **Sales mix:** tỷ trọng **số lượng gói đã hoàn tất**, không lấy tỷ trọng doanh thu làm trọng số unit CM.
7. **Forecast demand:** ước lượng tổng gói và mix có thể bán ở các kịch bản giá; không suy cầu từ công thức hòa vốn.
8. **Scenarios:** tính `m_i`, WACM, `Q^*`, exact-mix BE, revenue BE, operating profit ở forecast và khả năng cung ứng.
9. **Backtest/experiment:** kiểm tra độ chính xác demand, margin, mix và ràng buộc công suất trên dữ liệu ngoài mẫu/thử nghiệm giá phù hợp.
10. **Báo cáo quyết định:** kịch bản cơ sở, thuận lợi, bất lợi; công thức, giới hạn và ngưỡng hành động rõ.

### 27.1. Grain của giá và chi phí có thể khác nhau

| Dữ liệu | Grain đúng để nghiên cứu | Tránh |
| --- | --- | --- |
| `fulfilled_package_lines` | Một **gói đã hoàn tất** với `package_line_id` | JOIN raw payment events nhân dòng |
| `net_revenue_entries` | Một posting/điều chỉnh doanh thu | Dùng GMV như net revenue nền tảng |
| `variable_cost_entries` | Một cost ledger entry gắn gói/đối tượng phân bổ | Trừ cùng khoản chi nhiều lần |
| `price_versions` | Một product × vùng/kênh × effective interval | Lấy giá hôm nay cho giao dịch quá khứ |
| `monthly_fixed_cost` | Một kỳ × cost center × capacity tier | Nhân định phí theo mỗi gói |
| `capacity_calendar` | Một kỳ × nguồn lực / vùng | Bỏ ràng buộc năng lực khi đổi mix |

Nếu có **nhiều fee lines** và **nhiều variable cost lines** cho cùng gói, JOIN hai bảng raw trực tiếp sẽ tạo fanout và nhân revenue/cost. Tổng hợp **mỗi nhánh về package_line_id** rồi mới JOIN để tính net unit contribution.

### 27.2. Không gán thiếu số liệu thành không tốn chi phí

Một gói không thấy chi phí đối tác có thể là **chưa có ledger**, không tự là **0 VND**. Chỉ dùng 0 khi finance coverage xác nhận gói không có chi phí loại đó. Báo `UNKNOWN_COST`, loại/ước lượng theo policy minh bạch, và không trộn hàng thiếu chi phí vào WACM như hàng có margin cao thực.

## 28. Python/NumPy/pandas: dựng bảng sản phẩm và kịch bản tự chứa

Đoạn Python sau **không đọc dữ liệu thật**, xây đúng ba gói và năm kịch bản. Toàn bộ phép nhân tiền sử dụng **số nguyên VND**; kết quả đơn vị hòa vốn được tách giữa nghiệm liên tục, trần lý thuyết và mix nguyên.

~~~python
import math
import numpy as np
import pandas as pd

PRODUCTS = ["A", "B", "C"]
BASE_PRICE = np.array(
    [1_000_000, 1_500_000, 2_000_000],
    dtype=np.int64
)
VARIABLE_COST = np.array(
    [700_000, 900_000, 1_000_000],
    dtype=np.int64
)
FIXED_COST = 120_000_000

SCENARIOS = [
    {
        "scenario": "baseline",
        "prices": BASE_PRICE.copy(),
        "mix_bundle": np.array([5, 3, 2], dtype=np.int64),
    },
    {
        "scenario": "A_price_up_10pct",
        "prices": np.array(
            [1_100_000, 1_500_000, 2_000_000]
        ),
        "mix_bundle": np.array([5, 3, 2]),
    },
    {
        "scenario": "B_price_down_10pct",
        "prices": np.array(
            [1_000_000, 1_350_000, 2_000_000]
        ),
        "mix_bundle": np.array([5, 3, 2]),
    },
    {
        "scenario": "premium_mix",
        "prices": BASE_PRICE.copy(),
        "mix_bundle": np.array([2, 3, 5]),
    },
    {
        "scenario": "A_up_and_premium_mix",
        "prices": np.array(
            [1_100_000, 1_500_000, 2_000_000]
        ),
        "mix_bundle": np.array([2, 3, 5]),
    },
]

assert len(PRODUCTS) == 3
assert len(SCENARIOS) == 5
assert (BASE_PRICE > 0).all()
assert (VARIABLE_COST >= 0).all()
assert FIXED_COST == 120_000_000
assert BASE_PRICE.tolist() == [
    1_000_000, 1_500_000, 2_000_000
]
assert (BASE_PRICE - VARIABLE_COST).tolist() == [
    300_000, 600_000, 1_000_000
]

catalog = pd.DataFrame({
    "product": PRODUCTS,
    "net_price_vnd": BASE_PRICE,
    "variable_cost_vnd": VARIABLE_COST,
    "unit_contribution_vnd": BASE_PRICE - VARIABLE_COST,
})
catalog["contribution_margin_ratio"] = (
    catalog["unit_contribution_vnd"] / catalog["net_price_vnd"]
)
print(catalog.to_string(index=False))
~~~

### 28.1. Vì sao biểu diễn mix bằng số gói trong một khối?

`[5,3,2]` **chính xác** hơn việc lưu từng phần trăm dạng số thực khi cần ràng buộc mix nguyên. Với khối 10 gói, lấy `weights = bundle / sum(bundle)` để tính WACM. Một mix 50/30/20 có thể có nhiều cách bán 227 gói gần đúng, nhưng **không** có cách nào bán đúng tỷ lệ nguyên 5:3:2 ở 227 gói. Một khối nguyên bảo toàn tỷ lệ và khiến ràng buộc rõ.

## 29. Python: hàm tính WACM, hòa vốn và lợi nhuận

Chạy tiếp sau `SCENARIOS`:

~~~python
def evaluate_scenario(s, fixed_cost=FIXED_COST):
    price = np.asarray(s["prices"], dtype=np.int64)
    bundle = np.asarray(s["mix_bundle"], dtype=np.int64)
    if len(price) != 3 or len(bundle) != 3:
        raise ValueError("Mỗi kịch bản cần đúng ba gói A/B/C.")
    if (bundle < 0).any() or bundle.sum() <= 0:
        raise ValueError("Mix bundle phải có số gói không âm.")
    if (price <= 0).any() or (VARIABLE_COST < 0).any():
        raise ValueError("Giá phải dương và biến phí không âm.")

    margin = price - VARIABLE_COST
    bundle_units = int(bundle.sum())
    bundle_cm = int(np.dot(bundle, margin))
    bundle_revenue = int(np.dot(bundle, price))
    if bundle_cm <= 0:
        return {
            "scenario": s["scenario"],
            "status": "NO_FINITE_BE_WITH_FIXED_MIX",
            "weighted_cm_vnd": bundle_cm / bundle_units,
        }

    # Tính bằng số nguyên để tránh sai bước CEIL.
    be_bundles = (fixed_cost + bundle_cm - 1) // bundle_cm
    exact_units = int(be_bundles * bundle_units)
    weighted_cm = bundle_cm / bundle_units
    weighted_price = bundle_revenue / bundle_units
    continuous_units = fixed_cost / weighted_cm
    unit_ceiling = math.ceil(continuous_units)
    revenue_be = fixed_cost * weighted_price / weighted_cm

    exact_contribution = be_bundles * bundle_cm
    exact_profit = exact_contribution - fixed_cost
    assert exact_contribution >= fixed_cost
    assert (be_bundles - 1) * bundle_cm < fixed_cost

    return {
        "scenario": s["scenario"],
        "status": "BE_MATH_OK",
        "weighted_cm_vnd": weighted_cm,
        "weighted_price_vnd": weighted_price,
        "cm_ratio": weighted_cm / weighted_price,
        "continuous_units": continuous_units,
        "unit_ceiling": unit_ceiling,
        "bundle_cm_vnd": bundle_cm,
        "be_bundles": int(be_bundles),
        "exact_mix_units": exact_units,
        "exact_mix_profit_vnd": exact_profit,
        "revenue_be_vnd": revenue_be,
    }

results = pd.DataFrame([
    evaluate_scenario(s) for s in SCENARIOS
]).set_index("scenario")

EXPECTED = {
    "baseline": (530_000, 227, 230, 1_900_000),
    "A_price_up_10pct": (580_000, 207, 210, 1_800_000),
    "B_price_down_10pct": (485_000, 248, 250, 1_250_000),
    "premium_mix": (740_000, 163, 170, 5_800_000),
    "A_up_and_premium_mix": (760_000, 158, 160, 1_600_000),
}
for name, expected in EXPECTED.items():
    row = results.loc[name]
    assert (
        row["weighted_cm_vnd"],
        row["unit_ceiling"],
        row["exact_mix_units"],
        row["exact_mix_profit_vnd"],
    ) == expected
    assert row["status"] == "BE_MATH_OK"
    assert row["exact_mix_units"] % 10 == 0

expected_revenue_be_millions = {
    "baseline": 305.660377,
    "A_price_up_10pct": 289.655172,
    "B_price_down_10pct": 322.886598,
    "premium_mix": 267.567568,
    "A_up_and_premium_mix": 263.684211,
}
for name, target in expected_revenue_be_millions.items():
    assert np.isclose(
        results.loc[name, "revenue_be_vnd"] / 1_000_000,
        target,
        atol=0.0001
    )
print(results.round(4).to_string())
~~~

### 29.1. Phân biệt ba cột kết quả

- `continuous_units`: số gói dạng thực, áp dụng công thức mô hình.
- `unit_ceiling`: trần lên số nguyên của nghiệm liên tục, **chưa ép mix chính xác**.
- `exact_mix_units`: số gói ở **bội số khối** duy trì chính xác tỷ trọng quy định.

Đối với mọi kịch bản trong bài, `exact_mix_units≥unit_ceiling`. Điều này **không** cho phép gọi mọi `unit_ceiling` là bất khả thi nếu doanh nghiệp cho phép lệch mix nhỏ; phải xác định quy tắc và các ràng buộc nguyên cụ thể.

## 30. Python: phân bổ sản lượng gần mix bằng largest remainder

Phép làm tròn **theo tổng Q** dưới đây dành cho một lựa chọn **quy tắc phân bổ xấp xỉ**, **không** được dùng nếu hợp đồng yêu cầu đúng 5:3:2.

~~~python
def largest_remainder_counts(total_units, bundle_counts):
    b = np.asarray(bundle_counts, dtype=np.int64)
    if total_units < 0 or b.sum() <= 0:
        raise ValueError("Sản lượng/mix không hợp lệ.")
    ideal = total_units * (b / b.sum())
    counts = np.floor(ideal).astype(np.int64)
    remaining = int(total_units - counts.sum())
    fractions = ideal - counts
    # Stable sort: nếu phần dư bằng nhau, giữ thứ tự A/B/C.
    priority = np.argsort(-fractions, kind="stable")
    counts[priority[:remaining]] += 1
    assert counts.sum() == total_units
    return counts

baseline_bundle = np.array([5, 3, 2])
at_226 = largest_remainder_counts(226, baseline_bundle)
at_227 = largest_remainder_counts(227, baseline_bundle)
assert at_226.tolist() == [113, 68, 45]
assert at_227.tolist() == [114, 68, 45]

base_cm = BASE_PRICE - VARIABLE_COST
profit_226 = int(at_226 @ base_cm - FIXED_COST)
profit_227 = int(at_227 @ base_cm - FIXED_COST)
assert profit_226 == -300_000
assert profit_227 == 0

print("226 near-mix units:", at_226, "profit:", profit_226)
print("227 near-mix units:", at_227, "profit:", profit_227)
~~~

**Lưu ý:** `largest remainder` là **quy tắc minh họa**, không mặc định tối ưu hóa lợi nhuận, công bằng phân bổ hoặc bảo đảm số lượng tối thiểu cho mọi mix/công suất. Nếu được phép chuyển A→C để tăng contribution, có thể tìm phương án khác với Q nhỏ hơn — khi ấy là **bài toán tối ưu có giới hạn share**, không còn bài “mix đúng 5:3:2”.

## 31. Python: lợi nhuận dự kiến, giá và công suất bậc thang

Phần này kiểm tra điều kiện **giá mới/volume mới** và stress case **mở rộng định phí**, không trộn các kịch bản giả định vào dữ liệu thực tế.

~~~python
def profit_at_units(units, weighted_cm_vnd, fixed_cost_vnd=FIXED_COST):
    return units * weighted_cm_vnd - fixed_cost_vnd

base_cm_per_unit = results.loc[
    "baseline", "weighted_cm_vnd"
]
price_up_cm_per_unit = results.loc[
    "A_price_up_10pct", "weighted_cm_vnd"
]
premium_cm_per_unit = results.loc[
    "premium_mix", "weighted_cm_vnd"
]
assert profit_at_units(260, base_cm_per_unit) == 17_800_000
assert profit_at_units(230, price_up_cm_per_unit) == 13_400_000
assert profit_at_units(240, price_up_cm_per_unit) == 19_200_000
assert profit_at_units(180, premium_cm_per_unit) == 13_200_000
assert profit_at_units(200, premium_cm_per_unit) == 28_000_000

baseline_profit = 17_800_000
min_volume_price_up = math.ceil(
    (FIXED_COST + baseline_profit) / price_up_cm_per_unit
)
min_volume_premium = math.ceil(
    (FIXED_COST + baseline_profit) / premium_cm_per_unit
)
assert min_volume_price_up == 238
assert min_volume_premium == 187

def fixed_cost_by_capacity(units):
    if not (0 <= units <= 600):
        raise ValueError("Vượt phạm vi công suất mô hình 0–600.")
    return 120_000_000 if units <= 300 else 150_000_000

stress_prices = (BASE_PRICE * 80 // 100).astype(np.int64)
stress_cm = stress_prices - VARIABLE_COST
assert stress_prices.tolist() == [800_000, 1_200_000, 1_600_000]
assert stress_cm.tolist() == [100_000, 300_000, 600_000]

stress_bundle = np.array([5, 3, 2], dtype=np.int64)
stress_bundle_cm = int(stress_bundle @ stress_cm)
assert stress_bundle_cm == 2_600_000
stress_wacm = stress_bundle_cm / 10
assert stress_wacm == 260_000

# F=120m ngụ ý 462 gói, vượt giới hạn khu vực <=300.
wrong_tier_candidate = math.ceil(120_000_000 / stress_wacm)
assert wrong_tier_candidate == 462
assert wrong_tier_candidate > 300

# Cần dùng F=150m khi công suất >300 gói.
expanded_unit_ceiling = math.ceil(
    150_000_000 / stress_wacm
)
expanded_bundles = (
    150_000_000 + stress_bundle_cm - 1
) // stress_bundle_cm
expanded_exact_units = int(expanded_bundles * 10)
assert expanded_unit_ceiling == 577
assert expanded_exact_units == 580
assert 300 < expanded_exact_units <= 600
assert fixed_cost_by_capacity(expanded_exact_units) == 150_000_000
assert (
    profit_at_units(
        expanded_exact_units, stress_wacm,
        fixed_cost_by_capacity(expanded_exact_units)
    ) == 800_000
)
assert (
    profit_at_units(300, stress_wacm, fixed_cost_by_capacity(300))
    == -42_000_000
)
assert (
    profit_at_units(301, stress_wacm, fixed_cost_by_capacity(301))
    == -71_740_000
)

print(
    "Stress: invalid fixed-120m candidate =", wrong_tier_candidate,
    "; feasible expanded exact-mix BE =", expanded_exact_units
)
~~~

### 31.1. Đừng chỉ kiểm tra `Q^*≤600`

Nghiệm trong vùng công suất phải **đúng cả điều kiện dưới và trên**. Với khu vực mở rộng, cần `300<Q≤600` và F=150m. Nếu nghiệm F=150m rơi xuống 280 gói, nó **không thuộc vùng F=150m**; phải thử lại với F=120m ở vùng cơ sở. Cách tiếp cận đúng là **liệt kê từng tier**, giải `F_{\mathrm{tier}}/\overline m` rồi **kiểm tra nghiệm nằm trong tier đó**, kết hợp ràng buộc integer mix.

## 32. Base R: tái lập năm kịch bản, không cần thư viện ngoài

Ví dụ base R tự chứa dưới đây đặt giá/biến phí ở **VND trên một gói**, không sử dụng dữ liệu thật hoặc cần kết nối mạng. Hàm tính trả về cả WACM, số gói liên tục, trần unit và số khối nguyên đúng mix.

~~~r
base_price <- c(
  A = 1000000, B = 1500000, C = 2000000
)
variable_cost <- c(
  A = 700000, B = 900000, C = 1000000
)
fixed_cost <- 120000000

scenarios <- list(
  baseline = list(
    price = base_price,
    bundle = c(A = 5L, B = 3L, C = 2L)
  ),
  A_price_up_10pct = list(
    price = c(A = 1100000, B = 1500000, C = 2000000),
    bundle = c(A = 5L, B = 3L, C = 2L)
  ),
  B_price_down_10pct = list(
    price = c(A = 1000000, B = 1350000, C = 2000000),
    bundle = c(A = 5L, B = 3L, C = 2L)
  ),
  premium_mix = list(
    price = base_price,
    bundle = c(A = 2L, B = 3L, C = 5L)
  ),
  A_up_and_premium_mix = list(
    price = c(A = 1100000, B = 1500000, C = 2000000),
    bundle = c(A = 2L, B = 3L, C = 5L)
  )
)

calc_scenario <- function(case, F = fixed_cost) {
  p <- case$price[c("A", "B", "C")]
  v <- variable_cost[c("A", "B", "C")]
  b <- case$bundle[c("A", "B", "C")]
  stopifnot(
    length(p) == 3L, length(b) == 3L,
    all(!is.na(p)), all(!is.na(b)),
    all(p > 0), all(b >= 0), sum(b) > 0
  )
  m <- p - v
  units_per_bundle <- sum(b)
  bundle_cm <- sum(b * m)
  bundle_revenue <- sum(b * p)
  if (bundle_cm <= 0) {
    stop("Không có hòa vốn hữu hạn với mix và F dương.")
  }
  wacm <- bundle_cm / units_per_bundle
  weighted_price <- bundle_revenue / units_per_bundle
  exact_bundles <- ceiling(F / bundle_cm)
  exact_units <- exact_bundles * units_per_bundle
  data.frame(
    wacm_vnd = wacm,
    weighted_price_vnd = weighted_price,
    cm_ratio = wacm/weighted_price,
    continuous_units = F/wacm,
    unit_ceiling = ceiling(F/wacm),
    exact_bundles = exact_bundles,
    exact_mix_units = exact_units,
    exact_mix_profit_vnd = exact_bundles*bundle_cm-F,
    revenue_be_vnd = F*weighted_price/wacm
  )
}

results <- do.call(
  rbind,
  lapply(names(scenarios), function(n) {
    calc_scenario(scenarios[[n]])
  })
)
rownames(results) <- names(scenarios)

stopifnot(
  nrow(results) == 5L,
  all(results$wacm_vnd ==
      c(530000, 580000, 485000, 740000, 760000)),
  all(results$unit_ceiling ==
      c(227, 207, 248, 163, 158)),
  all(results$exact_mix_units ==
      c(230, 210, 250, 170, 160)),
  all(results$exact_mix_profit_vnd ==
      c(1900000, 1800000, 1250000, 5800000, 1600000))
)

print(results)
~~~

### 32.1. Tính volume và profit trong R

~~~r
profit_at <- function(Q, wacm_vnd, F = fixed_cost) {
  Q*wacm_vnd - F
}

stopifnot(
  profit_at(260, 530000) == 17800000,
  profit_at(230, 580000) == 13400000,
  profit_at(240, 580000) == 19200000,
  profit_at(180, 740000) == 13200000,
  profit_at(200, 740000) == 28000000
)
target_profit <- 20000000
target_exact_bundles <- ceiling(
  (fixed_cost+target_profit)/5300000
)
stopifnot(
  target_exact_bundles == 27,
  target_exact_bundles*10 == 270,
  target_exact_bundles*5300000-fixed_cost == 23100000
)

stress_prices <- base_price*0.8
stress_margin <- stress_prices-variable_cost
stress_wacm <- sum(stress_margin*c(A=5,B=3,C=2))/10
stopifnot(
  all(stress_margin == c(A=100000,B=300000,C=600000)),
  stress_wacm == 260000
)

fixed_for_volume <- function(Q) {
  if (Q < 0 || Q > 600) {
    stop("Ngoài phạm vi công suất cho phép.")
  }
  if (Q <= 300) 120000000 else 150000000
}
expanded_bundles <- ceiling(150000000/2600000)
stopifnot(
  expanded_bundles == 58,
  expanded_bundles*10 == 580,
  fixed_for_volume(580) == 150000000,
  profit_at(580, stress_wacm, fixed_for_volume(580)) == 800000
)
~~~

### 32.2. Không làm tròn WACM sớm

Nếu chi phí, giá được tính đến đồng hoặc cent, hãy **giữ độ chính xác** qua các phép tính; chỉ **làm tròn ở bước trình bày**. Làm tròn WACM thành 0,5 triệu thay vì 0,53 triệu sẽ cho ngưỡng `120/0{,}5=240` gói thay vì `226{,}415`, đủ gây sai quyết định trong một số tình huống.

## 33. PostgreSQL: tính năm kịch bản từ bảng giả định, không cần dữ liệu ngoài

Truy vấn sau dùng **CTE `VALUES`**, chứa cả price/mix scenario của bài. Nó có thể chạy trong môi trường PostgreSQL; các cột `bundle_*` là **số gói trong một khối tỷ lệ nguyên**, không phải count lịch sử.

~~~sql
WITH catalog(product_code, variable_cost_vnd) AS (
  VALUES
    ('A',  700000::numeric),
    ('B',  900000::numeric),
    ('C', 1000000::numeric)
),
scenario_params(
  scenario, bundle_a, bundle_b, bundle_c,
  price_a, price_b, price_c
) AS (
  VALUES
    ('baseline',             5, 3, 2, 1000000, 1500000, 2000000),
    ('A_price_up_10pct',     5, 3, 2, 1100000, 1500000, 2000000),
    ('B_price_down_10pct',   5, 3, 2, 1000000, 1350000, 2000000),
    ('premium_mix',          2, 3, 5, 1000000, 1500000, 2000000),
    ('A_up_and_premium_mix', 2, 3, 5, 1100000, 1500000, 2000000)
),
expanded AS (
  SELECT
    s.scenario,
    c.product_code,
    CASE c.product_code
      WHEN 'A' THEN s.bundle_a
      WHEN 'B' THEN s.bundle_b
      ELSE s.bundle_c
    END::numeric AS bundle_units,
    CASE c.product_code
      WHEN 'A' THEN s.price_a
      WHEN 'B' THEN s.price_b
      ELSE s.price_c
    END::numeric AS net_price_vnd,
    c.variable_cost_vnd
  FROM scenario_params AS s
  CROSS JOIN catalog AS c
),
per_scenario AS (
  SELECT
    scenario,
    SUM(bundle_units) AS units_per_bundle,
    SUM(
      bundle_units*(net_price_vnd-variable_cost_vnd)
    ) AS bundle_cm_vnd,
    SUM(bundle_units*net_price_vnd) AS bundle_revenue_vnd
  FROM expanded
  GROUP BY scenario
)
SELECT
  scenario,
  units_per_bundle,
  bundle_cm_vnd,
  bundle_cm_vnd/NULLIF(units_per_bundle, 0)
    AS weighted_cm_vnd,
  120000000::numeric
    / NULLIF(bundle_cm_vnd/NULLIF(units_per_bundle, 0), 0)
    AS continuous_units,
  CEIL(
    120000000::numeric
      / NULLIF(bundle_cm_vnd/NULLIF(units_per_bundle, 0), 0)
  ) AS unit_ceiling,
  CEIL(
    120000000::numeric / NULLIF(bundle_cm_vnd, 0)
  ) AS exact_mix_bundles,
  CEIL(
    120000000::numeric / NULLIF(bundle_cm_vnd, 0)
  ) * units_per_bundle AS exact_mix_units,
  120000000::numeric
    * bundle_revenue_vnd
    / NULLIF(bundle_cm_vnd, 0) AS break_even_revenue_vnd
FROM per_scenario
WHERE units_per_bundle > 0 AND bundle_cm_vnd > 0
ORDER BY scenario;
~~~

**Kết quả kỳ vọng:** WACM của các kịch bản lần lượt **530k, 580k, 485k, 740k, 760k** VND/gói và exact-mix break-even units **230, 210, 250, 170, 160** theo tên kịch bản tương ứng. Nếu thêm kịch bản có `bundle_cm_vnd≤0`, bản query lọc nó ra để tránh chia cho số không phù hợp. Trong báo cáo thực, nên **giữ hàng đó** với trạng thái `NO_FINITE_BE_WITH_FIXED_MIX` thay vì xóa âm thầm.

### 33.1. Không dùng mix 20/30/50 như một “dữ liệu cầu đã quan sát”

Trong CTE, `bundle_a=2,bundle_b=3,bundle_c=5` chỉ là **giả định tỷ trọng**. Một query thành công **không** làm cho tỷ trọng trở thành dự báo đã chứng minh; phải kiểm định khả năng bán và đổi mix trên dữ liệu thật.

## 34. SQL: ước lượng giá, biến phí và mix từ dữ liệu giao dịch

Giả định warehouse có bảng:

- `fulfilled_package_lines(package_line_id, package_code, fulfilled_at, status, net_platform_revenue_vnd, revenue_final, variable_cost_complete)`: **một dòng trên một gói hoàn tất**.
- `variable_cost_ledger(cost_entry_id, package_line_id, variable_cost_vnd, is_final)`: có thể có **nhiều dòng biến phí/gói**, lưu chi phí dương.

Mục đích query là **đối soát lịch sử** trước khi dựng kế hoạch, không phải tự dự báo mix sau đổi giá.

~~~sql
WITH eligible AS (
  SELECT
    package_line_id, package_code,
    net_platform_revenue_vnd,
    revenue_final,
    variable_cost_complete
  FROM fulfilled_package_lines
  WHERE status = 'fulfilled'
    AND fulfilled_at >= TIMESTAMPTZ '2026-11-01 00:00+00'
    AND fulfilled_at <  TIMESTAMPTZ '2026-12-01 00:00+00'
    AND package_code IN ('A', 'B', 'C')
),
cost_by_package AS (
  SELECT
    c.package_line_id,
    SUM(c.variable_cost_vnd)::numeric AS variable_cost_vnd
  FROM variable_cost_ledger AS c
  JOIN eligible AS e
    ON e.package_line_id = c.package_line_id
  WHERE c.is_final = TRUE
  GROUP BY c.package_line_id
),
one_row_per_package AS (
  SELECT
    e.package_line_id, e.package_code,
    CASE
      WHEN e.revenue_final = TRUE
       AND e.variable_cost_complete = TRUE
       AND e.net_platform_revenue_vnd IS NOT NULL
      THEN e.net_platform_revenue_vnd::numeric
           - COALESCE(c.variable_cost_vnd, 0::numeric)
      ELSE NULL
    END AS contribution_vnd
  FROM eligible AS e
  LEFT JOIN cost_by_package AS c
    ON c.package_line_id = e.package_line_id
),
product_counts AS (
  SELECT
    package_code,
    COUNT(*)::numeric AS total_packages,
    COUNT(contribution_vnd)::numeric
      AS complete_finance_packages,
    SUM(contribution_vnd) AS total_known_contribution_vnd
  FROM one_row_per_package
  GROUP BY package_code
),
totals AS (
  SELECT SUM(total_packages) AS n_total
  FROM product_counts
)
SELECT
  p.package_code,
  p.total_packages,
  p.total_packages/NULLIF(t.n_total, 0)
    AS observed_unit_mix,
  p.complete_finance_packages,
  CASE
    WHEN p.total_packages = p.complete_finance_packages
    THEN p.total_known_contribution_vnd
      / NULLIF(p.total_packages, 0)
    ELSE NULL
  END AS observed_cm_per_package_vnd,
  CASE
    WHEN p.total_packages = p.complete_finance_packages
    THEN 'COMPLETE'
    ELSE 'UNKNOWN_COST_OR_REVENUE'
  END AS finance_status
FROM product_counts AS p
CROSS JOIN totals AS t
ORDER BY p.package_code;
~~~

### 34.1. Vì sao cần tổng hợp trước khi JOIN?

Nếu một `package_line_id` có ba cost entries, JOIN trực tiếp `fulfilled_package_lines` với cost ledger sẽ lặp `net_platform_revenue_vnd` **ba lần**. Query trên cộng cost về **một dòng/gói** rồi JOIN, giữ revenue không bị nhân. Đồng thời **mẫu số mix** là tổng số gói, không phải số cost entries.

### 34.2. Phân biệt 0 có căn cứ và chưa đủ chi phí

Chỉ khi `variable_cost_complete=TRUE` và sổ khoản cost liên quan đã được kiểm tra, `COALESCE(cost,0)` mới có thể biểu thị **không có biến phí được ghi nhận**. Nếu `variable_cost_complete` chưa xác nhận, CM phải là **NULL/UNKNOWN**, không biến thành một sản phẩm “siêu lợi nhuận” do thiếu chi phí.

### 34.3. Chỉ tính WACM chung khi coverage đủ hoặc có phương pháp xử lý rõ

Nếu một vài SKU có contribution chưa biết, tổng `SUM(known contribution)/COUNT(all packages)` đánh giá thấp WACM; còn `SUM(known contribution)/COUNT(known packages)` có thể bị selection bias nếu nhóm thiếu chi phí không ngẫu nhiên. Báo **coverage theo SKU**, xử lý missing qua Finance/QA và ghi rõ phương pháp nếu ước lượng.

### 34.4. Giá lịch sử không phải giá niêm yết

Lấy `SUM(net_platform_revenue)/COUNT(packages)` có thể phản ánh **coupon, refunds, vùng, thời điểm và mix khách**. Khi lập kịch bản tăng giá 10%, cần định nghĩa **tăng giá ròng kỳ vọng** sau khuyến mại, chargebacks, phí tỷ lệ và thuế, không chỉ nhân giá hiển thị trên website lên 1,10.

## 35. Trực quan hóa các đường profit theo sản lượng

Một biểu đồ CVP có:

- **Trục X:** tổng gói hoàn tất trong một tháng.
- **Trục Y:** operating profit (triệu VND) theo giả định giá, biến phí và F cố định.
- **Đường ngang `0`:** ranh giới lỗ/lãi.
- **Các đường profit:** mỗi kịch bản có độ dốc WACM khác nhau.
- **Chấm/đánh dấu** tại ngưỡng hòa vốn exact-mix, không nối chúng thành một đường “dữ liệu thực”.

Đoạn mã Python tiếp sau `results` từ mục 29:

~~~python
import matplotlib.pyplot as plt

q_grid = np.arange(0, 301, 10)
fig, ax = plt.subplots(figsize=(10, 6))
for name, r in results.iterrows():
    cm_vnd = float(r["weighted_cm_vnd"])
    monthly_profit_millions = (
        q_grid * cm_vnd - FIXED_COST
    ) / 1_000_000
    ax.plot(
        q_grid,
        monthly_profit_millions,
        label=name,
    )
    ax.scatter(
        [r["exact_mix_units"]],
        [r["exact_mix_profit_vnd"] / 1_000_000],
        marker="o",
    )

ax.axhline(
    0, linestyle="--", linewidth=1.5,
    label="Operating profit = 0"
)
ax.set_xlim(0, 300)
ax.set_xlabel("Tổng số gói hoàn tất/tháng")
ax.set_ylabel("Operating profit (triệu VND/tháng)")
ax.set_title(
    "Hòa vốn theo kịch bản giá/mix — F=120 triệu,"
    " chưa xét cầu và cost tiers"
)
ax.legend()
ax.grid(alpha=0.2)
fig.tight_layout()
plt.show()
~~~

**Quan trọng:** biểu đồ trên hiển thị **các đường lợi nhuận điều kiện** khi tổng Q thay đổi, không phải ước lượng **bao nhiêu gói khách sẽ mua** ở mỗi mức giá. Mỗi đường còn giữ **một mix cố định**. Nếu đổi giá khiến mix thay đổi theo Q, không còn một đường thẳng duy nhất với WACM cố định. Với stress case và định phí bậc, cần vẽ **hàm từng đoạn** thay vì dùng đường F=120 cho toàn vùng 0–600.

## 36. Phân tích bất định: một con số hòa vốn không phải dự báo cầu

Ba lớp cần tách:

1. **Hòa vốn kế toán có điều kiện:** từ giá, biến phí, mix, F đã giả định → Q cần đạt.
2. **Dự báo sản lượng và mix:** `\widehat Q`, `\widehat w_i` từ dữ liệu hoặc nghiên cứu thị trường, có độ bất định.
3. **Kết quả quyết định:** `\Pi(\widehat Q,\widehat{\mathbf w},\widehat{\mathbf p},\widehat{\mathbf v},\widehat F)`, kèm ràng buộc công suất và chi phí triển khai.

### 36.1. Bảng độ nhạy cho tăng giá A

Kịch bản **tăng giá A 10%**, mix vẫn 5:3:2, F=120m:

| Tổng gói giả định | WACM | Total CM | Profit | So với baseline profit 17,8m |
| --- | ---: | ---: | ---: | --- |
| **200** | 0,58m | 116,0m | **−4,0m** | Kém 21,8m |
| **210** | 0,58m | 121,8m | **+1,8m** | Kém 16,0m |
| **230** | 0,58m | 133,4m | **+13,4m** | Kém 4,4m |
| **240** | 0,58m | 139,2m | **+19,2m** | Hơn 1,4m |
| **250** | 0,58m | 145,0m | **+25,0m** | Hơn 7,2m |

Đây là **các giá trị kịch bản**, không phải một prediction interval được học từ dữ liệu. Tuy nhiên chúng cho biết **điểm ngoặt kinh doanh**: với mix nguyên, muốn ít nhất giữ lợi nhuận 17,8m của baseline bán 260 gói, cần bán **tối thiểu 240 gói** sau tăng giá A.

### 36.2. Các đầu vào cần dải bất định

| Biến | Nguồn bất định | Cách kiểm tra |
| --- | --- | --- |
| Giá ròng `p_i` | Coupon, hoàn tiền, giá theo vùng/đối tác | Đối soát theo SKU/kênh/kỳ |
| Biến phí `v_i` | Phí đối tác, support, thanh toán, trả hàng | Ledger completeness; dải chi phí |
| Tổng cầu `Q` | Độ co giãn giá, mùa vụ, đối thủ, chiến dịch | Forecast/backtest, thí nghiệm giá |
| Mix `w_i` | Nâng/hạ gói, kênh và vùng, lựa chọn khách | Phân tầng, mô hình chọn gói |
| Định phí `F` | Bậc nhân sự, kho, xe, công cụ | Financial forecast, capacity tiers |
| Công suất `H` | Năng suất/giờ, thất bại phục vụ | Scenario theo nguồn lực |

Nên xây dải **base/upside/downside** có giả định minh bạch, tránh đưa 30 ô kết quả mà thiếu câu “những đầu vào nào thực sự được quan sát và đầu vào nào chỉ giả định?”.

### 36.3. Monte Carlo có thể hữu ích, nhưng không tự chữa thiếu dữ liệu

Nếu có phân phối hợp lý cho `Q, w_i, p_i, v_i` và sự phụ thuộc giữa chúng, có thể mô phỏng:

\[
\Pi^{(s)}=\sum_i q_i^{(s)}
\left(p_i^{(s)}-v_i^{(s)}\right)
-F^{(s)}.
\]

Sau đó báo tỷ lệ kịch bản có `\Pi^{(s)}\ge0`, quantiles profit và các ràng buộc công suất vi phạm. Nhưng nếu giả định `Q` và `w` độc lập trong khi tăng giá gây chuyển mix, mô phỏng vẫn có thể **sai có hệ thống** dù lặp 100.000 lần. Cần dữ liệu về **tương quan/độ co giãn/cầu** và mô hình được kiểm định ngoài mẫu.

## 37. Đánh giá tác động thay giá: tránh nhầm phân tích CVP với nhân quả

Từ công thức, nếu giữ mọi biến khác, tăng giá A 10% tăng `m_A` lên 100k, dẫn tới WACM mới. Đây là **phép suy diễn đại số**, không đo **hành vi khách hàng**.

Một nghiên cứu giá nghiêm túc có thể hỏi:

> “Trong các khách đủ điều kiện và vùng có nguồn cung tương đương, hiển thị mức giá A cao hơn 10% có làm **tăng contribution margin trên mỗi khách được phân bổ ngẫu nhiên** trong 30 ngày, sau khi tính lượng mua giảm, chuyển gói và hoàn tiền?”

### 37.1. Một thiết kế A/B có thể phù hợp, với điều kiện

- **Tập eligible trước assignment:** người dùng có cơ hội xem/giao dịch gói A, theo chính sách giá minh bạch.
- **Treatment:** một phương án giá/offer đã được phê duyệt; **control:** giá hiện tại.
- **Đơn vị randomize:** user hoặc cụm vùng nếu spillover/chia sẻ giá giữa người dùng là đáng kể; phải chú ý cạnh tranh/công bằng giá và pháp lý áp dụng.
- **Primary outcome:** **net contribution per assigned eligible user** (ITT), không chỉ margin trên người **đã mua** vì quyết định mua là biến **sau treatment**.
- **Secondary:** conversion, units, mix A/B/C, tỷ lệ đổi gói, doanh thu ròng, hài lòng, hủy/hoàn.
- **Guardrails:** chất lượng dịch vụ, khiếu nại, trải nghiệm, chênh lệch bất hợp lý giữa nhóm người dùng và quy tắc niêm yết giá.
- **Thời gian đo:** đủ ghi nhận hủy/hoàn và các biến phí có độ trễ; kiểm tra phân bổ và missing outcomes.
- **Analysis:** so ITT theo assignment, sai số phù hợp với đơn vị ngẫu nhiên hóa, multiple testing nếu thử nhiều mức giá.

**Không** chỉ so “CM/gói đã bán” giữa hai giá, vì người mua ở mức giá cao có thể tự chọn khác nhóm khách ở giá thấp. Để quyết định, cần so **tổng giá trị kinh tế trên đối tượng được tác động**, không lọc hậu nghiệm còn những người chịu mua.

### 37.2. Khi không thể randomize

Có thể dùng staggered rollout, matched markets, difference-in-differences hoặc phương pháp quasi-experiment khác, nhưng phải kiểm tra **tính so sánh, xu hướng tiền can thiệp, spillover và đồng thời thay chiến dịch/mix**. Không suy nhân quả chỉ vì tháng sau tăng giá và profit thay đổi.

### 37.3. Thời điểm triển khai ảnh hưởng cost structure

Nếu muốn bán gói C nhiều hơn, có thể phải thuê nhân sự/xe và tăng F ngay cả khi chưa thấy đủ doanh số. Mô hình thử nghiệm không thể giả định **chỉ contribution thay đổi** nếu treatment cần một khoản đầu tư/ràng buộc mới. Khi đó nên đo **incremental contribution − incremental fixed/implementation costs** với horizon phù hợp.

## 38. Một sơ đồ ra quyết định theo dữ liệu

~~~mermaid
flowchart TD
    A["Chốt đơn vị một gói hoàn tất, kỳ, currency"] --> B["Lấy giá ròng, biến phí, định phí theo cùng scope"]
    B --> C["Đối soát dữ liệu và mix theo số gói"]
    C --> D["Dựng kịch bản giá / biến phí / mix"]
    D --> E["Tính unit CM, WACM, Q* và doanh thu hòa vốn"]
    E --> F["Ràng buộc khối nguyên, công suất và định phí bậc"]
    F --> G{"Có nghiệm hòa vốn khả thi?"}
    G -->|Không| H["Xem lại giá, cost, mix, năng lực hoặc mục tiêu"]
    G -->|Có| I["Ước lượng cầu, mix thực tế và profit dự báo"]
    I --> J["Sensitivity/uncertainty và backtest"]
    J --> K{"Cần chứng minh giá gây thay đổi profit?"}
    K -->|Có| L["Thiết kế thử nghiệm hoặc quasi-experiment"]
    K -->|Không| M["Báo cáo điều kiện, không khẳng định nhân quả"]
    L --> N["Khuyến nghị với định nghĩa, ngưỡng và guardrails"]
    M --> N
~~~

### 38.1. Không xuất ngưỡng hòa vốn như một “đề xuất chốt giá”

Một khuyến nghị có trách nhiệm nên ghi:

> “Theo cơ cấu A50/B30/C20 và chi phí cố định 120 triệu/tháng, giá hiện tại cần **230 gói** để không lỗ nếu giữ đúng mix 5:3:2. Tăng giá A thêm 10%, **giả sử** biến phí và mix không đổi, giảm ngưỡng còn **210 gói**. Nhưng để không thấp hơn lợi nhuận baseline của kế hoạch bán 260 gói, vẫn cần đạt **ít nhất 240 gói** với mix chính xác. Trước khi đổi giá, cần kiểm tra khả năng đạt volume này, thay đổi mix và chi phí phục vụ.”

Đây là **đề xuất kiểm chứng**, không là cam kết nên tăng giá ngay lập tức.

## 39. Bẫy thường gặp trong ước lượng sản lượng hòa vốn

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng **doanh thu** trừ F, bỏ biến phí | Đánh giá quá cao khả năng bù định phí | Dùng `m_i=p_i-v_i` |
| Dùng trung bình đơn giản ba CM | Không xét tỷ trọng số gói | `\sum_iw_im_i` |
| Đưa **revenue shares** vào WACM theo đơn vị | Sai trọng số | Dùng unit mix; revenue share chỉ cho margin ratio đúng định nghĩa |
| Dùng mix trước tăng giá cho cả kịch bản mix mới | Đánh giá sai đóng góp | Cập nhật đồng thời `w'_i` và `m'_i` |
| Cộng riêng mức giảm Q* do hai thay đổi | Q*=F/WACM phi tuyến và có tương tác | Tính lại kịch bản kết hợp |
| Tỷ trọng C tăng nhưng không giảm sản phẩm khác | Tổng mix vượt 100% | `\sum_iw_i=1`, nêu sản phẩm thay thế |
| Đọc `Q^*=226,415` là bán được 226,415 gói | Số gói phải nguyên | Làm tròn/hàm tối ưu phù hợp |
| Chỉ `CEILING(Q*)` khi mix phải đúng 5:3:2 | 227 không là bội của 10 | Dùng khối mix nguyên, BE=230 |
| Mọi “hòa vốn” phải có profit đúng 0 | Ràng buộc nguyên có bước nhảy | Profit tại ngưỡng có thể dương |
| Dùng một mix gần đúng nhưng không nói cách phân bổ | Kết quả không tái lập | Công bố rounding/ILP rule |
| Giá thay đổi nhưng biến phí % giá vẫn giữ nguyên | Đánh giá sai incremental margin | Viết `v_i(p_i)` khi cần |
| Giảm giá B thì assume Q tăng tùy ý | Không có dữ liệu cầu | Kịch bản có nhãn, backtest/experiment |
| Hòa vốn giảm nên tuyên bố profit tăng | Cầu/mix có thể đổi bất lợi | Tính `\Pi(\widehat Q,\widehat w)` |
| Dùng F=120 khi Q* vượt 300 | Sai capacity tier | Thử F=150 ở vùng mở rộng |
| Không xét công suất giờ cho gói C | Số gói có thể không phục vụ được | `\sum_i h_iq_i\le H` |
| Gọi margin của một gói là lợi nhuận ròng | Chưa trừ F/chi phí khác | Gọi đúng unit contribution |
| WACM ≤ 0 nhưng chia ra Q âm/∞ | Không có hòa vốn hữu hạn dưới giả định | Báo no feasible BE |
| Một sản phẩm CM âm được bỏ khỏi phép tính | Lệch mix thực | Giữ đúng danh mục hoặc thay đổi scope có lý do |
| Trộn giá niêm yết với net revenue | Discount/refund làm margin sai | Dùng giá ròng theo chính sách |
| JOIN nhiều cost entries rồi SUM revenue | Doanh thu bị nhân theo cost rows | Aggregate cost ở package grain trước JOIN |
| Chi phí thiếu = 0 | Làm margin giả cao | Finance completeness flag |
| Cộng các đồng tiền khác nhau | Sai đơn vị | Currency + FX policy |
| Trộn F theo quý với Q theo tháng | Sai thời gian | Đồng bộ kỳ kinh tế |
| Dùng sản lượng “đã bán” với đơn hủy chưa trừ | Đếm sai contribution | Chốt fulfilled/refund policy |
| Lấy tỷ lệ lời trên **active buyers** để đo profit toàn funnel | Selection sau quyết định giá | ITT/eligible population cho causal effect |
| Gọi break-even là dự báo hoặc tác động nhân quả | CVP là mô hình điều kiện | Forecast demand và thí nghiệm riêng |
| Chỉ báo một con số không có sensitivity | Rủi ro đầu vào và tier không hiện | Báo base/upside/downside, điều kiện |

## 40. Bài tập thực hành

**Quy ước:** trừ khi ghi rõ **tình huống độc lập**, mọi bài đều dùng bộ số liệu **A giá 1m/biến phí 0,7m; B giá 1,5m/biến phí 0,9m; C giá 2m/biến phí 1m; F=120m/tháng; mix A50/B30/C20** của bài. Các đơn vị `m`, `k` lần lượt là **triệu** và **nghìn VND**; giữ chính xác trong tính toán rồi làm tròn khi báo cáo. Các tình huống độc lập **không được cộng vào bảng chính**.

### Bài 1 — Xác định grain

Một khách mua hai gói A và một gói C trong cùng một đơn hàng. Theo bài, `Q` tăng thêm bao nhiêu **gói**, và vì sao không gọi đó là số **đơn hàng**?

### Bài 2 — Unit contribution và tỷ suất

Tính `m_A,m_B,m_C` và `m_i/p_i` của ba gói. Gói nào có biên đóng góp **VND/gói** cao nhất? Gói nào có **CM ratio** cao nhất?

### Bài 3 — WACM cơ sở

Với unit mix 50/30/20, tính `\overline m` từng thành phần; tại sao không lấy `(300+600+1000)/3` nghìn VND?

### Bài 4 — Bình quân giá và biến phí

Tính `\overline p`, `\overline v` và đối soát `\overline p-\overline v=\overline m`. Con số đơn vị là VND trên **gói**, **đơn hàng** hay **đồng doanh thu**?

### Bài 5 — Hòa vốn liên tục

Tính `Q^*=F/\overline m` ở baseline và trần lên số nguyên. Vì sao chưa thể gọi trần đó là sản lượng giữ **chính xác 5:3:2**?

### Bài 6 — Hòa vốn theo khối nguyên

Tính contribution trên **một khối 5A–3B–2C**, số khối tối thiểu, số gói từng loại và lợi nhuận ở số khối đó. 22 khối có đủ hòa vốn không?

### Bài 7 — Doanh thu hòa vốn

Tính CM ratio của mix cơ sở và doanh thu hòa vốn **liên tục**. Tính doanh thu thực của **23 khối**. Hai số có phải bằng nhau không?

### Bài 8 — Mix đơn vị và mix doanh thu

Trong một khối 5A/3B/2C, tính tỷ trọng doanh thu của ba gói. Vì sao không coi 50/30/20 là tỷ trọng doanh thu?

### Bài 9 — Giá A tăng 10%

Giữ biến phí và mix cơ sở, tính CM A mới, WACM mới, ngưỡng liên tục, trần đơn vị và số gói exact mix hòa vốn.

### Bài 10 — Giảm giá B 10%

Giữ mix và biến phí, tính CM B mới, WACM, ngưỡng liên tục và exact-mix break-even. Tại Q=260, lợi nhuận thấp hơn baseline bao nhiêu?

### Bài 11 — Thay sales mix sang premium

Giữ giá gốc, đổi mix sang A20/B30/C50. Tính WACM, contribution trên khối **2A–3B–5C**, số gói exact-mix hòa vốn và lợi nhuận ở ngưỡng đó.

### Bài 12 — Kết hợp tăng giá và thay mix

Giá A tăng 10%, đồng thời mix thành 20/30/50. Tính WACM mới, số gói exact-mix hòa vốn và profit tại ngưỡng. Tại sao không cộng riêng các mức giảm ngưỡng của bài 9 và bài 11?

### Bài 13 — Decomposition theo hai thứ tự

Từ WACM baseline 0,53m, A+10% tại mix cũ 0,58m, mix C cao tại giá cũ 0,74m và kịch bản kết hợp 0,76m, phân tách thay đổi 0,23m theo **giá trước** và **mix trước**.

### Bài 14 — Near-mix rounding

Với Q=226 và Q=227, dùng phương pháp **largest remainder** trên tỷ trọng 50/30/20 (ưu tiên theo phần dư lớn). Viết số A/B/C và profit từng Q. Đây có phải bài toán tối thiểu số gói dưới mọi mix có thể chọn?

### Bài 15 — Lợi nhuận baseline ở 260 gói

Tính total contribution, profit và số A/B/C nếu 260 gói giữ chính xác 5:3:2. Trong kết quả, “profit” là lợi nhuận ròng sau thuế hay operating contribution profit?

### Bài 16 — Tăng giá nhưng doanh số giảm

Sau tăng giá A, giả định tổng Q giảm từ 260 xuống 230, mix giữ nguyên. Tính profit mới và mức chênh với baseline. Vì sao ngưỡng hòa vốn giảm chưa chứng minh chiến lược tăng giá tốt hơn?

### Bài 17 — Ngưỡng volume giữ profit

Giữ kịch bản giá A +10%, tính Q tối thiểu để đạt **ít nhất 17,8 triệu profit** như baseline: (a) nghiệm nguyên lý thuyết, (b) exact-mix bội 10. Nếu Q=240, profit là bao nhiêu?

### Bài 18 — Tăng mix C nhưng Q giảm

Với mix 20/30/50, so profit khi Q=180 và Q=200 với baseline profit 17,8m. Tìm Q nguyên lý thuyết tối thiểu để ít nhất giữ profit baseline và số gói exact-mix cần thiết.

### Bài 19 — Target profit không phải hòa vốn

Muốn operating profit ít nhất 20 triệu với mix cơ sở, tính continuous target Q, trần đơn vị và số gói exact-mix; profit ở số gói exact-mix ấy bằng bao nhiêu?

### Bài 20 — Margin of safety

Baseline forecast 260 gói và exact-mix break-even 230 gói. Tính MOS units, MOS rate; nếu dùng nghiệm hòa vốn liên tục 226,415 thì rate thay đổi như thế nào?

### Bài 21 — Đòn bẩy hoạt động

Ở baseline 260 gói, total contribution 137,8m và profit 17,8m. Tính DOL; vì sao không đọc con số đó như một hệ số nhân **doanh thu** chắc chắn?

### Bài 22 — Fixed cost có bậc

**Stress case độc lập:** mọi giá giảm 20%, variable costs và mix cơ sở không đổi. Công suất ≤300 có F=120m; từ 301 tới 600 có F=150m. Tính CM từng gói, WACM, nghiệm nếu sai lầm dùng F cũ và nghiệm hợp lệ ở tier mở rộng. Tính exact-mix gói và profit ở ngưỡng đó.

### Bài 23 — Công suất theo giờ

**Tình huống độc lập:** A/B/C cần 1/2/3 giờ trên một gói. Với mix C cao 2:3:5, tính số giờ cần cho 17 khối hòa vốn. Nếu năng lực chỉ có 350 giờ, kết quả hòa vốn theo số gói có khả thi không?

### Bài 24 — Sản phẩm CM âm

**Tình huống độc lập:** A giảm còn giá 0,6m, biến phí vẫn 0,7m. Tính CM A và WACM nếu vẫn giữ mix baseline; có thể kết luận portfolio không có điểm hòa vốn không?

### Bài 25 — Biến phí phụ thuộc giá

**Tình huống độc lập:** biến phí của A bằng 650k + 5% giá ròng. Tính CM A khi giá 1,0m và 1,1m. Nếu chỉ A tăng giá, WACM baseline mix mới là 580k hay 577,5k?

### Bài 26 — Cần bán thêm bao nhiêu sau giảm giá B?

Với B giảm 10% và WACM=0,485m, cần ít nhất bao nhiêu gói **lý thuyết** và bao nhiêu gói theo khối 5:3:2 để giữ profit baseline 17,8m? So với 260 gói baseline, phải tăng bao nhiêu gói ở mức exact mix?

### Bài 27 — Thay mix có ý nghĩa thay thế gì?

Với CM A=0,3m, B=0,6m, C=1,0m, nếu tỷ trọng C tăng 30 điểm phần trăm **bằng cách giảm A cùng mức**, WACM tăng bao nhiêu? Nếu thay bằng cách giảm B 30 điểm, mức tăng sẽ khác thế nào?

### Bài 28 — Missing variable cost

Warehouse có 100 gói A đã hoàn tất, nhưng biến phí của 25 gói chưa được đối soát. Vì sao lấy toàn bộ 100 gói, gán cost 0 cho 25 gói và tính WACM có thể sai? Nêu cách báo cáo/kiểm tra.

### Bài 29 — Giá, cầu và thử nghiệm

Đội kinh doanh nói “tăng giá A 10% chắc chắn tăng lợi nhuận vì hòa vốn từ 230 xuống 210 gói”. Nêu ít nhất **bốn** điều cần kiểm chứng và một primary outcome có thể dùng nếu triển khai thử nghiệm ngẫu nhiên phù hợp.

### Bài 30 — Báo cáo quản lý

Viết **5–8 câu** nêu unit, định phí, contribution baseline, ngưỡng hòa vốn lý thuyết vs exact mix, kết quả một kịch bản thay giá và một kịch bản thay mix, tình huống thay giá có Q giảm, một caveat về công suất và bước kiểm chứng đề xuất.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Có **3 gói** hoàn tất, gồm **2 A và 1 C**, đóng góp `Q=3`. Vì cả ba gói có thể cùng một `order_id`, số **đơn hàng** là 1; bài chọn **package unit** làm grain sản lượng. Nếu doanh nghiệp muốn order-level BE, phải biết số gói/đơn hoặc chuyển mô hình về per-order margin phù hợp.

**Bài 2:** `m_A=1{,}0-0{,}7=\boxed{0{,}3}` triệu/gói; `m_B=1{,}5-0{,}9=\boxed{0{,}6}`; `m_C=2{,}0-1{,}0=\boxed{1{,}0}`. CM ratios lần lượt **30%, 40%, 50%**. **C** cao nhất cả theo VND/gói và % doanh thu trong bộ số liệu, nhưng không tự chứng minh khách sẽ chấp nhận C thay mọi gói khác.

**Bài 3:** WACM `0{,}5(300k)+0{,}3(600k)+0{,}2(1.000k)=150k+180k+200k=\boxed{530k\text{ VND/gói}}`. Trung bình đơn giản `(300+600+1000)/3\approx633{,}33k` ngầm giả định bán tỷ trọng mỗi gói bằng nhau, mâu thuẫn mix 50/30/20.

**Bài 4:** `\overline p=0{,}5(1)+0{,}3(1{,}5)+0{,}2(2)=\boxed{1{,}35}` triệu/gói; `\overline v=0{,}5(0{,}7)+0{,}3(0{,}9)+0{,}2(1)=\boxed{0{,}82}` triệu/gói. Chênh `1{,}35-0{,}82=0{,}53` triệu/gói. Đây là **mỗi gói**, không phải mỗi đơn và không là CM ratio per revenue VND.

**Bài 5:** `Q^*=120/0{,}53\approx226{,}4151`; trần lý thuyết **227 gói**. Vì `227` không chia hết cho 10 nên không thể có **đúng** 50/30/20 gói với tỷ số nguyên 5:3:2; phải dùng cách làm tròn xấp xỉ hoặc khối nguyên.

**Bài 6:** Contribution một khối `5(0{,}3)+3(0{,}6)+2(1{,}0)=\boxed{5{,}3}` triệu. Số khối `\lceil120/5{,}3\rceil=\boxed{23}`, tương ứng A=115, B=69, C=46, tổng **230 gói**. Profit `23(5{,}3)-120=\boxed{+1{,}9}` triệu. 22 khối có CM `116{,}6` triệu, profit **−3,4 triệu**, không đủ.

**Bài 7:** CM ratio `0{,}53/1{,}35=53/135\approx\boxed{39{,}2593\%}`. Revenue BE liên tục `120\times1{,}35/0{,}53\approx\boxed{305{,}660}` triệu. Doanh thu thực 23 khối `23(13{,}5)=\boxed{310{,}5}` triệu. Không bằng nhau vì 23 khối **đưa Q lên 230 gói**, vượt nghiệm liên tục 226,415.

**Bài 8:** Doanh thu một khối: A `5\times1=5` triệu, B `3\times1{,}5=4{,}5`, C `2\times2=4`, tổng `13{,}5`. Revenue shares: A `5/13{,}5\approx37{,}04\%`; B `4{,}5/13{,}5=33{,}33\%`; C `4/13{,}5\approx29{,}63\%`. Unit shares 50/30/20 đếm **số gói**, không đếm tiền; giá khác nhau nên shares khác.

**Bài 9:** Giá A mới 1,1m, biến phí 0,7m, CM A mới **0,4m**. WACM `0{,}5(0{,}4)+0{,}3(0{,}6)+0{,}2(1)=\boxed{0{,}58}` triệu. `Q^*=120/0{,}58\approx206{,}8966`, trần **207 gói**. Một khối 5:3:2 góp **5,8m**, cần `\lceil120/5{,}8\rceil=21` khối hay **210 gói exact mix**.

**Bài 10:** Giá B mới `1{,}5(0{,}9)=1{,}35` triệu, CM B `1{,}35-0{,}9=0{,}45` triệu. WACM `0{,}15+0{,}135+0{,}2=\boxed{0{,}485}` triệu. `Q^*=120/0{,}485\approx247{,}423`, exact-mix `\lceil120/4{,}85\rceil=25` khối → **250 gói**. Ở Q=260 profit `260(0{,}485)-120=\boxed{6{,}1}` triệu, thấp hơn baseline 17,8m **11,7 triệu**.

**Bài 11:** Mix 20/30/50 có WACM `0{,}2(0{,}3)+0{,}3(0{,}6)+0{,}5(1)=\boxed{0{,}74}` triệu. Một khối **2A–3B–5C** góp `2(0{,}3)+3(0{,}6)+5(1)=\boxed{7{,}4}` triệu. `\lceil120/7{,}4\rceil=17` khối → **170 gói**; profit `17(7{,}4)-120=\boxed{5{,}8}` triệu. Không quên xem liệu nguồn lực đủ phục vụ 85 gói C.

**Bài 12:** Mix 20/30/50 với CM A mới 0,4m: WACM `0{,}2(0{,}4)+0{,}3(0{,}6)+0{,}5(1)=\boxed{0{,}76}` triệu. Khối góp **7,6m**, cần `\lceil120/7{,}6\rceil=16` khối, tức **160 gói**, profit `16(7{,}6)-120=\boxed{1{,}6}` triệu. Không cộng số gói giảm riêng lẻ vì `Q^*=F/\overline m` phi tuyến, mix đã đổi tỷ trọng sản phẩm chịu tăng giá và lượng nguyên có bước nhảy.

**Bài 13:** Giá trước: `0{,}58-0{,}53=\boxed{+0{,}05}` triệu, rồi mix `0{,}76-0{,}58=\boxed{+0{,}18}`, tổng +0,23. Mix trước: `0{,}74-0{,}53=\boxed{+0{,}21}`, rồi giá `0{,}76-0{,}74=\boxed{+0{,}02}`, tổng +0,23. Phân bổ riêng cho price/mix phụ thuộc **thứ tự**, còn tổng thay đổi WACM giống nhau.

**Bài 14:** Ở Q=226, đơn vị mục tiêu A113, B67,8, C45,2, phân bổ largest remainder thành **A113/B68/C45**. Contribution `113(0{,}3)+68(0{,}6)+45(1)=33{,}9+40{,}8+45=\boxed{119{,}7}` triệu, profit **−0,3 triệu**. Ở Q=227, lý thuyết A113,5/B68,1/C45,4, phân bổ thành **A114/B68/C45**. CM `34{,}2+40{,}8+45=\boxed{120}` triệu, profit **0**. Chưa chứng minh 227 là tối thiểu **nếu được phép chọn mix khác**; đây chỉ là kết quả của một quy tắc apportionment cụ thể.

**Bài 15:** 260 gói = **26 khối**, A=130, B=78, C=52. Contribution `260(0{,}53)=\boxed{137{,}8}` triệu; profit `137{,}8-120=\boxed{17{,}8}` triệu. Đây là **operating contribution profit trong mô hình CVP**, chưa tính thuế thu nhập và các khoản ngoài phạm vi, không được tự gọi lãi ròng.

**Bài 16:** Sau tăng giá A, WACM mới 0,58m. Q=230 cho total contribution `230(0{,}58)=133{,}4` triệu, profit **13,4 triệu**. So baseline **17,8 triệu**, giảm **4,4 triệu**. Break-even exact đã giảm 230→210 nhưng **volume dự kiến giảm nhiều hơn mức giữ profit**, nên kết quả không tốt hơn ở giả định này.

**Bài 17:** Để giữ profit 17,8m, cần contribution ít nhất `120+17{,}8=137{,}8` triệu: `Q\ge137{,}8/0{,}58\approx237{,}586`, trần **238 gói**. Với mix khối nguyên 5:3:2, cần **240 gói**; profit `240(0{,}58)-120=\boxed{19{,}2}` triệu. Đây là ngưỡng **giữ lợi nhuận**, không phải ngưỡng chỉ hòa vốn.

**Bài 18:** Ở mix C cao, Q=180 → CM `133{,}2`m, profit **13,2m**, thấp hơn baseline 17,8m. Q=200 → CM `148`m, profit **28m**, cao hơn baseline. Cần `Q\ge137{,}8/0{,}74\approx186{,}216`, trần lý thuyết **187 gói**, hoặc **190 gói exact mix**.

**Bài 19:** Mục tiêu profit 20m, cần CM 140m: `Q^*=140/0{,}53\approx264{,}151`, trần **265 gói**. Theo 5:3:2 cần `\lceil140/5{,}3\rceil=27` khối → **270 gói**. Profit `27(5{,}3)-120=\boxed{23{,}1}` triệu, cao hơn mục tiêu do bước khối nguyên.

**Bài 20:** MOS units `260-230=\boxed{30}` gói; MOS rate exact-mix `30/260\approx\boxed{11{,}54\%}`. Nếu dùng continuous BE `226{,}415` thì rate `(260-226{,}415)/260\approx\boxed{12{,}92\%}`. Hai số khác do quy tắc nguyên; phải ghi loại ngưỡng.

**Bài 21:** DOL `137{,}8/17{,}8\approx\boxed{7{,}74}`. Đây là **độ nhạy cục bộ của operating profit với volume** nếu giá, mix, cost/F giữ nguyên, không nhân doanh thu hay đảm bảo profit sẽ tăng 7,74 lần trong thế giới thực; gần BE DOL còn rất nhạy.

**Bài 22:** Giá giảm 20%: CM A `0{,}8-0{,}7=0{,}1`m, B `1{,}2-0{,}9=0{,}3`m, C `1{,}6-1=0{,}6`m. WACM `0{,}05+0{,}09+0{,}12=\boxed{0{,}26}`m. Nếu dùng F120 sai, `Q^*=120/0{,}26\approx461{,}54` gói, **vượt capacity 300**. Ở expanded F150, `Q^*=150/0{,}26\approx576{,}923`, trần 577 nằm trong **301–600**. Một khối 5:3:2 góp `2{,}6`m; cần `\lceil150/2{,}6\rceil=58` khối → **580 gói**, profit `580(0{,}26)-150=\boxed{0{,}8}`m.

**Bài 23:** Một khối 2A/3B/5C cần `2(1)+3(2)+5(3)=2+6+15=\boxed{23\text{ giờ}}`. 17 khối cần `17(23)=\boxed{391\text{ giờ}}`. Công suất 350 giờ không đủ; **170 gói** là break-even kế toán nhưng **không khả thi** nếu không thay năng lực hoặc mix/cost.

**Bài 24:** Giá A 0,6m, biến phí 0,7m, CM A **−0,1m**. Với mix baseline, WACM `0{,}5(-0{,}1)+0{,}3(0{,}6)+0{,}2(1)=\boxed{0{,}33}` triệu vẫn **dương**, vì B/C bù contribution. Về toán học có nghiệm liên tục `120/0{,}33\approx363{,}64` nếu F giữ nguyên, nhưng vượt công suất cơ sở nên phải **kiểm tra tier F=150**, demand và lựa chọn danh mục; không tuyên bố portfolio không hòa vốn chỉ vì một gói âm.

**Bài 25:** Ở giá 1,0m, variable cost `0{,}650+0{,}05(1)=0{,}700`m, CM **0,300m**. Ở giá 1,1m, variable cost `0{,}650+0{,}05(1{,}1)=0{,}705`m, CM **0,395m**. WACM mới `0{,}5(0{,}395)+0{,}3(0{,}6)+0{,}2(1)=0{,}1975+0{,}18+0{,}2=\boxed{0{,}5775}` triệu/gói, **không phải 0,580m** vì phí tỷ lệ giá tăng.

**Bài 26:** Contribution cần đạt baseline `137{,}8`m. Với WACM `0{,}485`m: `Q\ge137{,}8/0{,}485\approx284{,}124`, trần lý thuyết **285 gói**. Exact 5:3:2 cần khối `\lceil137{,}8/4{,}85\rceil=29` → **290 gói**, tăng **30 gói** so baseline 260 gói. Đây là target condition, không chứng minh sẽ có thêm 30 đơn do giá giảm.

**Bài 27:** Chuyển 30 điểm % từ A sang C: `\Delta\overline m=0{,}3(1{,}0-0{,}3)=\boxed{+0{,}21}` triệu/gói. Chuyển cùng mức từ B sang C: `0{,}3(1{,}0-0{,}6)=\boxed{+0{,}12}` triệu/gói. “C tăng 30 điểm” không đủ thông tin nếu không biết sản phẩm nào giảm và mix mới còn khả thi.

**Bài 28:** 25 gói thiếu cost mà bị gán **0** làm total contribution và WACM **cao giả**. Cần đánh dấu **UNKNOWN_COST**, kiểm tra nguồn ledger và cờ finance complete theo package; báo **100 gói tổng, 75 gói có cost đủ**, không gọi số bình quân của 75 gói là toàn bộ cohort trừ khi có phương pháp hiệu chỉnh selection bias/ước lượng được công bố. Chỉ gán cost 0 sau khi xác minh thực sự không phát sinh cost.

**Bài 29:** Cần kiểm chứng **(1)** tổng cầu có giảm khi A tăng giá, **(2)** khách chuyển A→B/C làm mix đổi, **(3)** biến phí có tăng theo giá hoặc theo gói, **(4)** công suất/định phí có thay đổi, **(5)** hoàn tiền/chất lượng và giá ròng sau coupon, **(6)** kết quả ngoài mẫu theo kênh/vùng. Một thử nghiệm ngẫu nhiên phù hợp có thể dùng primary **net contribution trên mỗi eligible user được assigned** (ITT), không chỉ CM trên những người mua, đồng thời theo dõi conversion/mix/refund/fairness.

**Bài 30:** Ví dụ: “Chúng tôi đo sản lượng theo **một gói dịch vụ A/B/C hoàn tất**, với định phí giả định **120 triệu VND/tháng**. Giá và biến phí cơ sở cho WACM **530.000 VND/gói** tại mix **50/30/20**. Hòa vốn liên tục là **226,415 gói**, nhưng nếu bắt buộc bán đúng khối **5 A, 3 B, 2 C** thì ngưỡng khả thi đầu tiên là **230 gói**. Tăng giá A 10% trong giả định mix/biến phí giữ nguyên làm ngưỡng exact-mix còn **210 gói**, còn chuyển mix về **20/30/50** ở giá cũ làm ngưỡng còn **170 gói**. Tuy vậy, nếu sau tăng giá A chỉ bán 230 thay vì 260 gói, operating profit **giảm từ 17,8 xuống 13,4 triệu**, dù ngưỡng hòa vốn thấp hơn. Nếu sản lượng vượt công suất, phải tính lại định phí theo tier hoặc ràng buộc giờ phục vụ trước khi coi nghiệm là khả thi. Đề xuất kiểm tra cầu theo giá, mix thực và chi phí phục vụ trên dữ liệu/thiết kế thử nghiệm phù hợp, sau đó báo cáo dải lợi nhuận thay vì chỉ một con số hòa vốn.”

</details>

## 41. Checklist trước khi chốt ước lượng hòa vốn

- [ ] Câu hỏi là **hòa vốn đơn vị**, **hòa vốn doanh thu**, **mục tiêu lợi nhuận** hay **khả năng sinh lời dự báo**?
- [ ] Có định nghĩa đúng **một unit**: một gói hoàn tất, không trộn order/customer/quantity khác đơn vị.
- [ ] Danh mục sản phẩm A/B/C có phạm vi rõ; gói độc lập hay có overlap?
- [ ] Giá bán là **giá ròng doanh nghiệp được hưởng**, sau discount/refund liên quan; không tự dùng GMV.
- [ ] Tất cả giá, chi phí và định phí cùng **currency, kỳ, timezone và policy**.
- [ ] Có chính sách riêng cho **VAT, thuế, fees, returns, chargebacks và điều chỉnh sau kỳ**.
- [ ] Biến phí phản ánh đủ cost tăng theo mỗi unit, kể cả fee theo % giá nếu có.
- [ ] Không trừ một khoản biến phí/voucher hai lần ở net price và cost.
- [ ] Định phí `F` được xác minh trong **relevant range**, biết lúc nào tăng theo bậc.
- [ ] Đã tính `m_i=p_i-v_i` và kiểm tra trường hợp `m_i≤0`.
- [ ] Sales mix là **tỷ trọng số unit**, tổng đúng 1, không lẫn revenue share.
- [ ] Biết giá bình quân `\overline p`, biến phí bình quân `\overline v` và đối soát WACM.
- [ ] Công thức `\overline m=\sum_iw_im_i` dùng **giá/mix của cùng kịch bản**.
- [ ] Dùng `Q^*=F/\overline m` **chỉ khi `\overline m>0`**.
- [ ] Phân biệt nghiệm liên tục, **trần số unit**, và **ràng buộc exact-mix khối nguyên**.
- [ ] Nếu mix chỉ xấp xỉ, công bố **quy tắc làm tròn** hoặc mô hình tối ưu nguyên.
- [ ] Nếu exact mix 5:3:2, giải số khối bằng `\lceil F/M_{\mathrm{bundle}}\rceil`.
- [ ] Tính profit tại ngưỡng exact mix để xác nhận **không lỗ**, kiểm tra khối ngay trước vẫn lỗ.
- [ ] Tính CM ratio đúng `\overline m/\overline p` và revenue BE `F/\overline r`.
- [ ] Không dùng tỷ trọng doanh thu thay unit mix trong WACM theo gói.
- [ ] Với thay giá A/B, cập nhật đúng margin và chi phí theo giá nếu có.
- [ ] Với thay mix, đã nêu **sản phẩm nào bị thay thế** và tổng tỷ trọng còn bằng 1.
- [ ] Với thay giá và mix cùng lúc, **tính lại mô hình kết hợp**, không cộng riêng mức giảm Q*.
- [ ] So **profit ở sản lượng dự báo**, không gọi break-even giảm là lợi nhuận tự tăng.
- [ ] Nếu dự kiến demand giảm/tăng, có bằng chứng từ lịch sử, nghiên cứu thị trường hoặc thử nghiệm.
- [ ] Đã tính ngưỡng volume để **giữ lợi nhuận baseline**, không chỉ ngưỡng hòa vốn mới.
- [ ] Có xét **marginal demand/cannibalization**, không giả định mọi khách chấp nhận gói premium.
- [ ] Công suất tổng gói, giờ, đối tác, địa bàn và cấp năng lực đã được kiểm tra.
- [ ] Nếu Q vượt capacity tier, đã dùng **F của đúng vùng** và xác nhận nghiệm nằm trong vùng.
- [ ] Với margin rất thấp hoặc âm, không báo nghiệm hòa vốn âm/vô hạn như kế hoạch hợp lệ.
- [ ] KPI margin-of-safety/DOL có nêu **ngưỡng liên tục hay exact mix**.
- [ ] Các tập dữ liệu thực có grain đúng, unique package ID, không nhân revenue khi JOIN cost ledger.
- [ ] Có cờ **finance completeness**; cost chưa biết không tự được gán bằng 0.
- [ ] Có version cho giá, biến phí, mix, chi phí cố định và `data_as_of`.
- [ ] Kịch bản **base/upside/downside** có ghi đầu vào nào giả định, đầu vào nào quan sát.
- [ ] Không gộp forecast hoặc stress case vào số actual mà thiếu nhãn.
- [ ] Nếu đánh giá thay giá như can thiệp, outcome/eligible/assignment/guardrails được xác định trước.
- [ ] Có giải thích rõ **lợi nhuận CVP không tự là lãi ròng sau thuế hay cash flow**.
- [ ] Báo cáo có số đếm, đơn vị, công thức, giới hạn và khuyến nghị kiểm chứng cụ thể.

## 42. Ghi nhớ

**Điểm hòa vốn nhiều sản phẩm phụ thuộc không chỉ vào tổng số lượng mà còn vào giá, biến phí và cơ cấu sản phẩm bán ra.** Với mix theo số gói `w_i` và contribution trên mỗi gói `m_i=p_i-v_i`:

\[
\boxed{
\overline m=\sum_i w_i(p_i-v_i),\qquad
Q^*=\frac{F}{\overline m},\qquad
R^*=\frac{F}{\overline m/\overline p},\quad
\overline p=\sum_iw_ip_i.
}
\]

Các công thức trên giả định WACM dương, giá/biến phí và mix ổn định trong khoảng liên quan, **không tự ước lượng cầu**. Nếu mix phải đúng một khối nguyên `b_i`, sử dụng:

\[
\boxed{
Q_{\mathrm{BE,exact}}=
\left(\sum_i b_i\right)
\left\lceil
\frac{F}{\sum_i b_im_i}
\right\rceil,
}
\]

khi tổng contribution khối dương và nghiệm nằm trong giới hạn công suất/định phí đã chọn.

Trong **dữ liệu học tập** gồm F=120 triệu/tháng và ba gói A/B/C:

- **Mix cơ sở 50/30/20:** WACM **530k VND/gói**, hòa vốn liên tục **226,415 gói**, trần lý thuyết **227**, exact mix 5:3:2 **230 gói**.
- **Tăng giá A 10%, mix cũ:** WACM **580k**, exact-mix BE **210 gói**.
- **Giảm giá B 10%, mix cũ:** WACM **485k**, exact-mix BE **250 gói**.
- **Chuyển mix sang 20/30/50 ở giá cũ:** WACM **740k**, exact-mix BE **170 gói**.
- **Tăng giá A và chuyển mix đồng thời:** WACM **760k**, exact-mix BE **160 gói**.

Không dùng các con số này làm dự báo **bán được** bao nhiêu. Chẳng hạn tăng giá A và giảm Q từ **260 xuống 230 gói** làm profit **giảm từ 17,8 xuống 13,4 triệu**, dù điểm hòa vốn đã giảm. Khi định phí tăng theo bậc hoặc mix cao cấp dùng nhiều giờ nguồn lực, nghiệm chia đơn giản có thể **không khả thi**.

Quy trình **DATA_ANALYTICS** có căn cứ là **chốt unit và scope → đối soát net price/variable/fixed cost → tính unit CM và mix → tính WACM/BE liên tục → xử lý nguyên và capacity tiers → tính profit với forecast cầu/mix → phân tích sensitivity và uncertainty → kiểm chứng tác động giá khi cần → trình bày quyết định với điều kiện rõ**. Một phép tính hòa vốn chỉ có giá trị ra quyết định khi người đọc biết **điều gì phải đúng để sản lượng ấy thực sự đạt được và có lợi nhuận**.
