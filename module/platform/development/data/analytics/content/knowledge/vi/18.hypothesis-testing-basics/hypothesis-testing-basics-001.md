# Xây dựng giả thuyết không, giả thuyết đối và đại lượng kiểm định

> **Chương:** Kiểm định giả thuyết cơ bản  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Từ nghi vấn kinh doanh đến một câu hỏi có thể kiểm định

Đội sản phẩm của một nền tảng cho thuê thử nghiệm phiên bản **B** của màn hình xác nhận đơn so với phiên bản đang dùng **A**. Câu hỏi được đưa ra:

> “Phiên bản B có làm tăng tỷ lệ người dùng hoàn tất thuê không?”

Một bản báo cáo chỉ ghi “B đạt 50%, A đạt 40%, B tốt hơn 10 điểm phần trăm” đã mô tả **chênh lệch quan sát** nhưng **chưa xác định** chênh lệch ấy có thể đến từ dao động ngẫu nhiên hay không. Ngược lại, ghi một `p-value` mà không nói rõ ai được đo, tỷ lệ nào, giả thuyết gì và kiểm định nào cũng không đủ để ra quyết định.

Để chuyển câu hỏi trên thành **kiểm định giả thuyết (hypothesis test)**, cần nối các phần:

1. **Câu hỏi nghiệp vụ** và tác động cần tìm.
2. **Đơn vị phân tích**, quần thể, điều kiện đủ, biến đo và thời gian quan sát.
3. **Tham số tổng thể (estimand)** và chiều chênh lệch.
4. **Giả thuyết không `H0`** và **giả thuyết đối `H1`**.
5. **Đại lượng kiểm định (test statistic)** và phân phối tham chiếu khi `H0` đúng.
6. **Quy tắc ra quyết định** đã chọn trước, kết quả, độ bất định và giới hạn.

**Mục tiêu bài học:** người học tự viết được `H0`, `H1` rõ ràng; chọn một đại lượng kiểm định phù hợp cho dữ liệu; tính, giải thích p-value và khoảng tin cậy; tránh hiểu sai “không bác bỏ `H0`”; và xây dựng bản khuyến nghị kinh doanh cân xứng với bằng chứng.

**Tất cả số liệu và tình huống dưới đây là giả định phục vụ học tập**, không phải kết quả sản phẩm thực tế.

## 2. Chốt quần thể, grain, KPI và thời điểm trước khi đặt giả thuyết

Ta xét một thí nghiệm giả định được tổ chức đủ chặt chẽ:

| Thành phần | Quy ước minh họa |
| --- | --- |
| Đối tượng | Người dùng được xác minh đủ điều kiện nhận màn hình xác nhận thuê mới |
| Đơn vị phân bổ | **Một người dùng**; gán ngẫu nhiên đúng một biến thể A hoặc B |
| Đơn vị phân tích | **Một người dùng** (không phải một dòng event hay một đơn) |
| Cửa sổ outcome | **14 ngày đầy đủ** sau thời điểm phân bổ của mỗi người |
| KPI chính | `completed_14d=1` nếu người đó có **ít nhất một đơn thuê COMPLETED hợp lệ** trong 14 ngày; nếu không là 0 |
| Mẫu số | Mọi người đủ điều kiện đã được phân bổ theo quy tắc **intention-to-treat (ITT)** |
| Điều kiện đủ | Phê duyệt trước phân bổ; không loại người theo hành vi sau khi thấy A/B |
| Dữ liệu thử nghiệm | Không gồm tài khoản test; xác nhận trước phân bổ |
| Đơn vị thời gian | Một thước đo 14 ngày có ranh giới và múi giờ nhất quán |
| Quy tắc đếm | Một người có 3 đơn COMPLETED vẫn đóng góp outcome = **1** |
| Mốc dữ liệu | Chỉ phân tích cohort đã đủ **14 ngày quan sát**, nguồn đã hoàn chỉnh theo mốc chốt |
| Phân phối số liệu | 200 người A, 200 người B; mỗi người chỉ có một quan sát nhị phân |
| Ngưỡng kiểm định minh họa | \(\alpha=0{,}05\), hai phía, chọn **trước** khi xem kết quả |
| Chiều chênh lệch | \(\Delta = p_B-p_A\), đơn vị **điểm tỷ lệ** |

### Vì sao cần chốt trước?

Nếu người chưa đủ 14 ngày quan sát được xem là “chưa hoàn tất”, B có thể bị bất lợi chỉ vì cohort B được phân bổ muộn hơn. Nếu chỉ xét **người đã mở màn hình**, nhưng khả năng mở màn hình bị A/B tác động, ta đã điều kiện hóa theo hành vi **sau phân bổ**, làm méo so sánh ITT.

Một trường hợp khác: một người có 5 sự kiện `COMPLETED` do hệ thống ghi trùng. Đếm event thay vì user sẽ làm sai cả mẫu số, tử số và giả định độc lập.

**Thống kê không sửa được định nghĩa KPI sai.** Chốt outcome và đơn vị là điều kiện tiên quyết để đặt giả thuyết có thể kiểm tra được.

## 3. Tham số tổng thể, ước lượng mẫu và chênh lệch quan sát

Dùng ký hiệu:

- \(p_A\): xác suất một người thuộc quần thể đủ điều kiện hoàn tất thuê trong 14 ngày **nếu được phân bổ A**.
- \(p_B\): xác suất tương ứng **nếu được phân bổ B**.
- \(\Delta=p_B-p_A\): **hiệu ứng chênh lệch tuyệt đối** trên tỷ lệ hoàn tất, đo bằng điểm tỷ lệ.
- \(n_A,n_B\): số người phân bổ cho từng biến thể đã đủ điều kiện và quan sát.
- \(x_A,x_B\): số người có outcome bằng 1.
- \(\hat p_A=x_A/n_A,\ \hat p_B=x_B/n_B\): **tỷ lệ trong mẫu**, không phải tham số tổng thể.
- \(\hat\Delta=\hat p_B-\hat p_A\): **ước lượng chênh lệch từ mẫu**.

Trong bộ dữ liệu minh họa:

| Nhóm | Số người `n` | Có hoàn tất trong 14 ngày `x` | Không hoàn tất | Tỷ lệ mẫu |
| --- | ---: | ---: | ---: | ---: |
| A | **200** | **80** | 120 | **40%** |
| B | **200** | **100** | 100 | **50%** |
| **Tổng** | **400** | **180** | 220 | **45%** |

Tỷ lệ quan sát chênh nhau:

\[
\hat\Delta
=\frac{100}{200}-\frac{80}{200}
=0{,}50-0{,}40
=\boxed{0{,}10}.
\]

Diễn giải **đúng đơn vị** là “B cao hơn A **10 điểm phần trăm** trong mẫu”. Nếu so **tương đối** với tỷ lệ A, đó là:

\[
\frac{\hat p_B-\hat p_A}{\hat p_A}
=\frac{0{,}10}{0{,}40}
=\boxed{25\%\ \text{mức tăng tương đối}}.
\]

**10 điểm phần trăm và 25% tương đối không hoán đổi được.** Bản báo cáo phải chỉ rõ hiệu ứng được đo bằng đại lượng nào.

## 4. Giả thuyết không H0: mô hình tham chiếu cần thử thách

**Giả thuyết không** (\(H_0\), *null hypothesis*) mô tả tập giá trị của tham số được dùng làm **điểm xuất phát cho phép kiểm định**.

Với câu hỏi “tỷ lệ hoàn tất giữa A và B có khác nhau không?”:

\[
\boxed{H_0:\ p_B-p_A=0}
\quad\text{hay}\quad
\boxed{H_0:\ p_B=p_A}.
\]

Nghĩa là **không có chênh lệch trong xác suất hoàn tất mục tiêu** giữa hai điều kiện A/B theo mô hình kiểm định. Nó **không** có nghĩa:

- Không người dùng nào hoàn tất thuê.
- Cả A và B đều có tỷ lệ 0%.
- Mọi người có cùng hành vi.
- Hai tỷ lệ mẫu bắt buộc giống hệt nhau.
- B đã được chứng minh vô tác dụng ngoài thực tế.
- Giá trị doanh thu, chi phí hoặc các KPI phụ của A và B đều bằng nhau.

Khi \(H_0\) đúng, ta **vẫn có thể** nhìn thấy chênh lệch \(\hat\Delta\ne0\) do lấy mẫu/ngẫu nhiên trong dữ liệu. Kiểm định đánh giá **mức độ bất thường của số liệu** nếu mô hình \(H_0\) cùng các giả định được sử dụng là đúng.

### H0 nên dùng đại lượng quần thể, không dùng con số mẫu

Không viết:

\[
H_0:\ 40\%=50\%
\]

vì **40% và 50%** là kết quả đã quan sát trong ví dụ, không phải giả thuyết về **tham số chưa biết**. Viết \(H_0:p_A=p_B\) mới chỉ rõ điều kiện cần kiểm tra.

Tương tự, không viết “\(H_0\): sản phẩm tốt” hoặc “\(H_0\): không có ý nghĩa thống kê”; chúng không xác định được một mô hình tính toán cụ thể.

## 5. Giả thuyết đối H1: ta muốn phát hiện chênh lệch nào?

**Giả thuyết đối** (\(H_1\), *alternative hypothesis*) mô tả những giá trị của tham số **đối lập** với \(H_0\) trong bài toán đã đặt.

Đối với kế hoạch **hai phía** (*two-sided*):

\[
\boxed{H_1:\ p_B-p_A\ne0}.
\]

Kiểm định hai phía tìm bằng chứng rằng B **cao hơn hoặc thấp hơn** A. Nó phù hợp nếu bất kỳ thay đổi nào, kể cả suy giảm, đều quan trọng để đánh giá. Trong bộ mẫu \(\hat\Delta=+0{,}10\), nhưng quy tắc hai phía **đã được quyết định trước** chứ không đổi sau khi thấy B cao hơn.

### Bộ ba chuẩn của bài toán chính

| Thành phần | Cách viết |
| --- | --- |
| **Estimand** | \(\Delta=p_B-p_A\) |
| **H0** | \(\Delta=0\) |
| **H1** | \(\Delta\ne0\) |
| **Mẫu và thống kê mô tả** | \(\hat\Delta=0{,}10\), \(n_A=n_B=200\) |
| **Kiểm định** | Hai tỷ lệ độc lập, thống kê `z` với phương sai gộp dưới \(H_0\) |
| **Mức ý nghĩa** | \(\alpha=0{,}05\), hai phía |

Trong trường hợp bài toán thực sự là một **cải thiện có hướng** và chiều này đã được xác định trước, có thể xây dựng kiểm định một phía ở mục tiếp theo. Tuy nhiên không được chuyển từ hai phía sang một phía vì p-value hai phía “chưa đủ nhỏ”.

## 6. Kiểm định một phía, hai phía và cách đặt giả thuyết đúng

Giữ \(\Delta=p_B-p_A\):

| Mục đích | H0 | H1 | Đuôi kiểm định |
| --- | --- | --- | --- |
| B khác A theo bất kỳ hướng nào | \(\Delta=0\) | \(\Delta\ne0\) | Hai phía |
| Muốn chứng minh B **tăng** tỷ lệ hoàn tất | \(\Delta\le0\) | \(\Delta>0\) | Phía phải |
| Muốn chứng minh B **giảm** tỷ lệ hủy | \(\Delta_{\text{hủy}}\ge0\) | \(\Delta_{\text{hủy}}<0\) | Phía trái |
| Muốn phát hiện thay đổi **âm** của doanh thu/người | \(\Delta_{\text{doanh thu}}\ge0\) | \(\Delta_{\text{doanh thu}}<0\) | Phía trái |

Trong kiểm định một phía với \(H_0:\Delta\le0\), ta thường tính thống kê và p-value ở **ranh giới** \(\Delta=0\) theo mô hình hợp lệ, vì đó là tình huống quyết định của giả thuyết không phức hợp. Quy tắc cụ thể vẫn phụ thuộc loại kiểm định.

### Cấm chọn hướng sau khi thấy kết quả

Một quy trình không đúng:

1. Ban đầu nói “kiểm tra xem A và B có khác nhau không”.
2. Xem dữ liệu và thấy B cao hơn.
3. Đổi sang \(H_1:\Delta>0\) để dùng p-value một phía nhỏ hơn.
4. Công bố “thành công” như thể lựa chọn đó được định trước.

Cách này làm **mức lỗi loại I thực tế** không còn đúng như đã tuyên bố. Nếu bài toán chỉ quan tâm tăng, hãy đăng ký **kiểm định một phía trước khi dữ liệu được mở để phân tích**; đồng thời quy định cách xử lý nếu B giảm mạnh.

Một lựa chọn ít gây nhầm hơn trong đánh giá sản phẩm là kiểm định hai phía cho KPI chính, đi kèm **hướng, độ lớn hiệu ứng, khoảng tin cậy và ngưỡng có ý nghĩa kinh doanh**.

## 7. Đại lượng kiểm định là gì? Không chỉ là “chênh lệch lớn”

**Đại lượng kiểm định** (*test statistic*) là một hàm tính từ dữ liệu, có **phân phối tham chiếu khi \(H_0\) đúng** theo những giả định nhất định.

Với hai tỷ lệ độc lập, chênh lệch quan sát:

\[
\hat\Delta=\hat p_B-\hat p_A
\]

là một **ước lượng hiệu ứng**, chưa phải thống kê kiểm định đã được chuẩn hóa. Khi dùng kiểm định `z`, ta so chênh lệch với độ dao động kỳ vọng dưới \(H_0\):

\[
\boxed{Z=\frac{\hat p_B-\hat p_A-0}
                 {\operatorname{SE}_0(\hat p_B-\hat p_A)}}.
\]

Trong đó \(\operatorname{SE}_0\) là **sai số chuẩn dưới \(H_0\)**. Chỉ số `z` trả lời câu hỏi: “Chênh lệch quan sát cách giá trị null bao nhiêu **đơn vị sai số chuẩn**?”

- `z` lớn dương: B có tỷ lệ mẫu cao hơn A một mức lớn so với độ dao động được mô hình hóa.
- `z` âm lớn về trị tuyệt đối: B thấp hơn A nhiều theo thang sai số chuẩn.
- `z` gần 0: chênh lệch quan sát nhỏ so với độ dao động dự kiến.

**Độ lớn của `z` phụ thuộc cỡ mẫu và biến thiên**, không chỉ phụ thuộc tác động kinh doanh. Một hiệu ứng rất nhỏ có thể cho \(|z|\) lớn khi mẫu rất lớn; một hiệu ứng hữu ích về kinh doanh có thể không vượt ngưỡng khi mẫu nhỏ.

## 8. Chọn đại lượng kiểm định theo outcome và thiết kế dữ liệu

Không có một công thức `z` áp dụng cho mọi KPI. Trước khi chọn kiểm định, xem:

| Dữ liệu / thiết kế | Ví dụ Rental App giả định | Estimand / H0 | Kiểm định ứng viên |
| --- | --- | --- | --- |
| Hai nhóm **độc lập**, outcome 0/1 | Người có hoàn tất thuê trong 14 ngày | \(p_B-p_A=0\) | Kiểm định hai tỷ lệ `z`; Fisher exact khi đếm nhỏ và phù hợp điều kiện |
| Hai nhóm độc lập, giá trị liên tục | Phí thuê bình quân **mỗi user được phân bổ** | \(\mu_B-\mu_A=0\) | Welch `t` nếu giả định/mẫu thích hợp |
| Một nhóm so với chuẩn tỷ lệ đã chốt | Tỷ lệ lỗi thực tế so với \(p_0\) | \(p=p_0\) | Binomial exact hoặc một tỷ lệ `z` nếu xấp xỉ hợp lệ |
| Cặp trước–sau trên **cùng đơn vị** | Thời gian tác vụ của cùng nhân viên trước/sau | \(\mu_D=0\) | Paired `t` trên chênh lệch từng cặp |
| Outcome nhị phân cặp trước–sau | Cùng user có/không hoàn tất ở hai điều kiện ghép | Xác suất đổi 0→1 bằng 1→0 | McNemar theo dữ liệu cặp |
| Tỷ lệ theo nhiều nhóm độc lập | Phân phối loại trạng thái theo kênh | Không có liên hệ giữa hai biến phân loại | Chi-square independence, nếu giả định và tần suất ô đủ |
| Số sự kiện theo lượng thời gian phơi bày | Khiếu nại / 1.000 ngày thuê | Hai rate bằng nhau | Kiểm định rate Poisson nếu mô hình phù hợp |
| Cửa sổ theo dõi không đều/censoring | Thời gian đến đơn đầu tiên | Đường sống sót/hazard khác nhau | Log-rank hoặc mô hình survival theo thiết kế |
| Tỷ số tổng tiền / tổng ngày | VND trên ngày thuê | Chênh tỷ số bằng 0 | Delta method, bootstrap theo **đơn vị ngẫu nhiên hóa**, hoặc mô hình phù hợp |

**Điều kiện thiết kế quan trọng hơn hình thức cột.** Nếu random theo cửa hàng/vùng nhưng mỗi cửa hàng có hàng nghìn người dùng, các user trong cùng cụm **không tự độc lập**. Kiểm định hai tỷ lệ coi từng user là độc lập có thể đánh giá sai phương sai; phải dùng phương pháp theo cụm hoặc randomization inference phù hợp.

**Fisher exact** là một lựa chọn hữu ích với bảng \(2\times2\) và dữ liệu nhỏ, nhưng cách suy luận phụ thuộc vào giả định/điều kiện điều kiện hóa. Không chỉ thay `z` bằng Fisher mà bỏ qua việc gán biến thể ở cấp cụm hoặc bias dữ liệu.

## 9. Tính tay thống kê z của hai tỷ lệ độc lập

Quay về bộ mẫu:

- A: \(n_A=200\), \(x_A=80\), \(\hat p_A=0{,}40\).
- B: \(n_B=200\), \(x_B=100\), \(\hat p_B=0{,}50\).
- \(H_0:p_A=p_B\), \(H_1:p_A\ne p_B\).

### 9.1. Tỷ lệ gộp dưới H0

Khi \(H_0\) cho rằng hai nhóm có cùng xác suất thành công \(p\), ước lượng gộp là:

\[
\hat p_{\mathrm{pool}}
=\frac{x_A+x_B}{n_A+n_B}
=\frac{80+100}{200+200}
=\frac{180}{400}
=\boxed{0{,}45}.
\]

**Không dùng tỷ lệ gộp \(\hat p_{\mathrm{pool}}\) như một KPI riêng của B.** Nó chỉ phục vụ mô hình phương sai dưới \(H_0\) trong công thức kiểm định này.

### 9.2. Sai số chuẩn dưới H0

Với hai nhóm nhị phân **độc lập**, quan sát cùng định nghĩa và số lượng đủ lớn cho xấp xỉ chuẩn:

\[
\operatorname{SE}_0
=\sqrt{
\hat p_{\mathrm{pool}}
(1-\hat p_{\mathrm{pool}})
\left(\frac{1}{n_A}+\frac{1}{n_B}\right)
}.
\]

Thay số:

\[
\begin{aligned}
\operatorname{SE}_0
&=\sqrt{0{,}45\cdot0{,}55
\left(\frac{1}{200}+\frac{1}{200}\right)}\\
&=\sqrt{0{,}002475}
\approx\boxed{0{,}04975}.
\end{aligned}
\]

Đơn vị của \(\operatorname{SE}_0\) là **phần tỷ lệ**, nên \(\operatorname{SE}_0\approx4{,}975\) **điểm phần trăm**.

### 9.3. Giá trị thống kê quan sát

\[
Z_{\mathrm{obs}}
=\frac{0{,}50-0{,}40}{0{,}049749\ldots}
\approx\boxed{2{,}010}.
\]

**Diễn giải:** nếu mô hình null và các giả định phù hợp, chênh lệch mẫu cách mốc bằng nhau khoảng **2,01 sai số chuẩn**.

### 9.4. Kiểm tra điều kiện xấp xỉ

Trong nhóm A có **80 thành công, 120 không thành công**; nhóm B có **100 thành công, 100 không thành công**. Các tần suất đủ lớn cho xấp xỉ chuẩn thông dụng trong ví dụ.

Trong dữ liệu thật, vẫn phải kiểm tra:

- Mỗi user chỉ có một outcome nhị phân đúng định nghĩa.
- Hai nhóm được phân bổ độc lập ở cấp user và không ảnh hưởng lẫn nhau ngoài giả định thiết kế.
- Không loại bản ghi theo outcome hoặc điều kiện sau phân bổ.
- Follow-up 14 ngày đã đủ hoặc có phương pháp xử lý censoring khác.
- Không có dữ liệu thiếu lớn hoặc lệch khác nhau giữa hai biến thể.
- Kỳ dữ liệu, snapshot và quy tắc test account đã chốt.

Cỡ mẫu lớn không giải quyết được bias từ việc chọn nhóm hoặc outcome sai.

## 10. Từ thống kê z đến p-value và quy tắc bác bỏ

Với kiểm định hai phía, dưới \(H_0\), `Z` xấp xỉ chuẩn tắc \(N(0,1)\). **p-value** là xác suất — theo mô hình \(H_0\) — thấy trị tuyệt đối thống kê **ít nhất cực đoan bằng số đã quan sát**:

\[
p_{\text{two-sided}}
=P(|Z|\ge|2{,}010|\mid H_0)
=2P(Z\ge2{,}010)
\approx\boxed{0{,}0444}.
\]

Ở mức ý nghĩa đã chọn trước \(\alpha=0{,}05\):

\[
0{,}0444<0{,}05,
\]

nên **bác bỏ \(H_0\)** theo kiểm định hai phía và giả định đã nêu.

**Không được diễn giải p-value là:**

- “Có 4,44% khả năng \(H_0\) đúng.”
- “Có 95,56% xác suất B thực sự tốt hơn A.”
- “Có 4,44% xác suất kết quả hoàn toàn do may rủi.”
- “Hiệu ứng B chắc chắn đúng cho toàn bộ khách tương lai.”
- “Chênh lệch 10 điểm phần trăm chắc chắn sẽ lặp lại.”
- “KPI doanh thu và tỷ lệ hủy cũng cải thiện.”

p-value là một **xác suất của dữ liệu (hay dữ liệu cực đoan hơn) khi giả thuyết null và mô hình đúng**, không phải xác suất có điều kiện ngược lại \(P(H_0\mid\text{data})\).

### Vùng bác bỏ ở mức 5%

Với kiểm định `z` hai phía:

\[
|Z|>z_{0{,}975}\approx1{,}96
\]

là quy tắc xấp xỉ tương ứng với \(p<0{,}05\).

Trong ví dụ, \(|Z|\approx2{,}010>1{,}96\). Kết quả **vượt ngưỡng ở mức 5%**, nhưng ở gần ranh giới. Một thay đổi nhỏ trong dữ liệu hoặc phương pháp hợp lệ có thể ảnh hưởng quyết định ngưỡng. **Không chia kết quả thành “thật” và “giả” tuyệt đối** chỉ bằng một ngưỡng p.

## 11. Khoảng tin cậy: kiểm tra độ lớn và độ bất định của chênh lệch

Một bản phân tích kinh doanh cần trả lời cả hai:

- Có bằng chứng về chênh lệch so với 0 theo kiểm định không?
- Chênh lệch hợp lý **lớn đến đâu** trên thang KPI?

Với hai tỷ lệ độc lập và cỡ mẫu đủ lớn, một **khoảng tin cậy Wald hai phía xấp xỉ 95%** cho \(\Delta\) dùng sai số chuẩn **không gộp**:

\[
\operatorname{SE}_{\mathrm{unpooled}}
=\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Thay số:

\[
\begin{aligned}
\operatorname{SE}_{\mathrm{unpooled}}
&=\sqrt{\frac{0{,}4\cdot0{,}6}{200}
+\frac{0{,}5\cdot0{,}5}{200}}\\
&=\sqrt{0{,}00245}
\approx0{,}04950.
\end{aligned}
\]

Khoảng tin cậy:

\[
\begin{aligned}
\hat\Delta\pm1{,}96\operatorname{SE}_{\mathrm{unpooled}}
&=0{,}10\pm1{,}96\cdot0{,}04950\\
&\approx[0{,}002985;\ 0{,}197015].
\end{aligned}
\]

Theo **điểm phần trăm**:

\[
\boxed{\text{CI 95% xấp xỉ: }+0{,}30\ \text{đến }+19{,}70\ \text{điểm phần trăm}}.
\]

Khoảng này **rộng**: dữ liệu phù hợp với hiệu ứng dương rất nhỏ cũng như hiệu ứng dương lớn. Việc khoảng này không chứa 0 nhất quán với kết luận kiểm định xấp xỉ hai phía ở mức 5% trong ví dụ.

**Chú ý phương pháp:** Khoảng trên là **Wald bình thường để minh họa**, không nhất thiết tối ưu, đặc biệt khi số thành công nhỏ, tỷ lệ sát 0/1 hoặc mẫu không cân bằng. Báo cáo quan trọng có thể dùng khoảng tin cậy theo **score/Newcombe**, mô hình nhị thức hoặc randomization inference phù hợp thiết kế, và phải ghi rõ phương pháp. Khoảng tin cậy sau điều chỉnh nhiều lần kiểm định cũng có thể khác.

### Cách diễn giải đúng khoảng tin cậy

Không viết “có 95% xác suất hiệu ứng thật nằm trong khoảng vừa tính” theo diễn giải frequentist thông dụng. Trước khi quan sát dữ liệu, **quy trình** xây khoảng như vậy có tính chất bao phủ tham số thật khoảng 95% qua nhiều mẫu hợp lệ dưới giả định mô hình. Với dữ liệu đã có, khoảng thể hiện tập giá trị tham số phù hợp với phương pháp và mức tin cậy đã chọn.

## 12. Có ý nghĩa thống kê khác có ý nghĩa kinh doanh

Giả sử đội kinh doanh nói:

> “Chỉ thay màn hình nếu hiệu ứng tăng tối thiểu **5 điểm phần trăm**, vì triển khai và hỗ trợ có chi phí.”

Điều kiện này là một **ngưỡng giá trị kinh doanh** (minimum practically important effect), khác mức ý nghĩa thống kê \(\alpha\).

Bộ ví dụ có:

- **Ước lượng điểm:** \(+10\) điểm phần trăm, lớn hơn ngưỡng kinh doanh \(+5\).
- **CI xấp xỉ:** từ khoảng \(+0{,}30\) đến \(+19{,}70\) điểm phần trăm.
- **Kết luận thống kê:** có bằng chứng chênh lệch khác 0 theo kiểm định đã chọn ở mức 5%.
- **Hạn chế quyết định:** CI **còn chứa** các hiệu ứng dương **nhỏ hơn 5 điểm phần trăm**. Do đó chưa chứng minh chắc hiệu ứng thực **vượt ngưỡng 5** bằng tiêu chí bảo đảm kiểu CI một phía đã nêu.

Nếu cần chứng minh \(\Delta>0{,}05\), phải đặt câu hỏi và kiểm định/ước lượng **theo ngưỡng ấy** một cách có kế hoạch, không suy rằng p-value của kiểm định \(\Delta=0\) đã trả lời điều này.

Bảng diễn giải:

| Phát hiện | Có thể nói | Chưa thể nói |
| --- | --- | --- |
| \(\hat\Delta=+10\) điểm % | B cao hơn A trong mẫu 10 điểm % | Hiệu ứng thật chắc bằng 10 điểm % |
| \(p\approx0{,}0444\) | Bác bỏ null bằng nhau ở mức 5% nếu giả định đúng | Có 95,56% xác suất B tốt hơn |
| CI 95% xấp xỉ \([+0{,}30;+19{,}70]\) điểm % | Có độ bất định đáng kể về kích thước hiệu ứng | Chứng minh lợi ích luôn ít nhất 5 điểm % |
| Random hóa ở cấp user | Hỗ trợ suy luận nhân quả trong quần thể thử nghiệm nếu thiết kế đúng | Tự động áp dụng cho mọi nhóm khách/kỳ khác |

**Khuyến nghị phù hợp:** cân nhắc chi phí triển khai, KPI bảo vệ, độ nhạy và khả năng tổng quát hóa; không dùng riêng một ngưỡng p để thay quyết định sản phẩm.

## 13. Lỗi loại I, lỗi loại II, power và mức ý nghĩa

Hai loại sai lầm có thể xảy ra vì quyết định được đưa ra khi không biết tham số thật.

| Thực trạng trong quần thể | Quyết định từ kiểm định | Kết quả |
| --- | --- | --- |
| `H0` đúng | Bác bỏ `H0` | **Lỗi loại I** (*false positive*) |
| `H0` đúng | Không bác bỏ `H0` | Không mắc lỗi loại I ở lần đó |
| `H1` đúng theo hiệu ứng mục tiêu | Bác bỏ `H0` | Phát hiện chênh lệch |
| `H1` đúng theo hiệu ứng mục tiêu | Không bác bỏ `H0` | **Lỗi loại II** (*false negative*) |

- \(\alpha\) là mức kiểm soát xác suất lỗi loại I **theo quy trình và giả định**, thường đặt trước phân tích.
- \(\beta\) là xác suất lỗi loại II tại **một giá trị hiệu ứng cụ thể**, không có một \(\beta\) duy nhất cho mọi \(H_1\) phức hợp.
- **Power** tại hiệu ứng mục tiêu là \(1-\beta\), xác suất kiểm định phát hiện khi hiệu ứng mục tiêu thực sự tồn tại theo mô hình thiết kế.

**Giảm \(\alpha\)** trong điều kiện cố định khác có thể làm khó bác bỏ `H0` hơn. **Tăng cỡ mẫu**, giảm nhiễu hoặc cải thiện phép đo có thể tăng khả năng phát hiện các hiệu ứng nhỏ, nhưng không tự khắc phục thiên lệch chọn mẫu.

### Chọn cỡ mẫu theo tác động tối thiểu có ý nghĩa

Đối với tỷ lệ 40% ở A và hiệu ứng mục tiêu \(\Delta=+10\) điểm phần trăm, với hai nhóm độc lập cân bằng, kiểm định hai phía \(\alpha=0{,}05\) và power mục tiêu khoảng 80%, một xấp xỉ hoạch định đơn giản là:

\[
n_{\mathrm{mỗi\ nhóm}}\approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2
\bar p(1-\bar p)}{\delta^2}.
\]

Với \(\bar p=0{,}45\), \(\delta=0{,}10\), \(z_{0{,}975}\approx1{,}96\), \(z_{0{,}8}\approx0{,}84\):

\[
n\approx
\frac{2(1{,}96+0{,}84)^2(0{,}45)(0{,}55)}
{0{,}10^2}
\approx\boxed{389\ \text{người mỗi nhóm}}.
\]

**Đây là công thức xấp xỉ minh họa**, chưa tính rời bỏ, điều chỉnh nhiều phép kiểm định, phân bổ không cân bằng hoặc thiết kế theo cụm. Không dùng kết quả này như cỡ mẫu chính thức cho mọi thí nghiệm có baseline 40%. Cần lập kế hoạch power theo đúng phương pháp và dữ liệu dự kiến.

**200 người mỗi nhóm trong ví dụ** là một bộ số học kiểm định, không được quảng bá là đã bảo đảm power 80% cho hiệu ứng 10 điểm %. Một lần ngẫu nhiên cho p nhỏ không chứng minh thiết kế ban đầu đủ power.

## 14. “Không bác bỏ H0” không có nghĩa “chứng minh không có hiệu ứng”

Giả sử một thí nghiệm khác cho p-value lớn hơn 0,05. Cách viết đúng theo kiểm định thông thường là:

> “Chưa có đủ bằng chứng để bác bỏ \(H_0\) ở mức ý nghĩa đã chọn.”

**Không** viết:

> “Chứng minh A và B hoàn toàn như nhau”, “B không có tác động”, hoặc “Kết quả chắc chắn không khác 0”.

Vì một kết quả không có ý nghĩa thống kê có thể xuất phát từ:

- Hiệu ứng thật bằng 0.
- Hiệu ứng nhỏ mà mẫu không đủ nhạy để phát hiện.
- Biến thiên dữ liệu lớn hoặc có lỗi đo lường.
- Điều kiện theo dõi chưa đủ hoặc thực thi thí nghiệm không đúng.
- Phương pháp kiểm định không phù hợp thiết kế.

Nếu mục tiêu kinh doanh là chứng minh B **tương đương** A trong một sai số cho phép, cần **kiểm định tương đương** với biên tương đương được xác định trước (xem mục 16), không dùng `p>0,05` của phép thử khác biệt như bằng chứng tương đương.

## 15. Một số bẫy khi chọn outcome và đơn vị phân tích

### 15.1. Người dùng, sự kiện và đơn thuê không đồng nhất

Ví dụ:

- User U01 có 3 đơn COMPLETED trong 14 ngày.
- User U02 có 1 đơn COMPLETED.
- User U03 không có đơn.

Với KPI **“user có ít nhất một đơn COMPLETED”**, outcome lần lượt là **1, 1, 0**. Tử số = 2/3 user, **không** là 4/3 đơn.

Nếu KPI đổi thành “số đơn trung bình mỗi user”, outcome là **3, 1, 0**; đó là biến đếm, cần định nghĩa và phương pháp khác.

### 15.2. Theo dõi chưa đủ thời gian

Một người mới được phân bổ 3 ngày không có đơn chưa thể được xem là thất bại của KPI “hoàn tất trong 14 ngày” tại snapshot hiện tại. Cần đợi cohort đủ quan sát hoặc có phương pháp riêng cho thời gian đến sự kiện/censoring, và nhất quán giữa A/B.

Không tùy tiện loại những người “chưa hoạt động” sau khi phân bổ nếu hoạt động bị treatment tác động.

### 15.3. Đơn vị gán thử nghiệm là cụm

Nếu tính năng được triển khai **theo từng cửa hàng**, 200 người của A có thể cùng nằm trong vài cửa hàng. Khi đó mức độc lập không nhất thiết là 200 người A và 200 người B; user chung cửa hàng có thể chịu yếu tố tương tự. Cần phương sai theo cụm, thí nghiệm cụm hoặc randomization inference phù hợp.

### 15.4. Chỉ phân tích người mua thay vì người được phân bổ

Nếu mục tiêu là tăng **tỷ lệ hoàn tất**, việc chỉ giữ những người đã hoàn tất làm mẫu số sẽ làm metric vô nghĩa. Nếu mục tiêu là **giá trị đơn trung bình trong người đã hoàn tất**, tập người/đơn đó có thể bị ảnh hưởng bởi treatment: so sánh có điều kiện ở người đã hoàn tất không còn trực tiếp là hiệu ứng nhân quả trên toàn bộ người được phân bổ.

Một KPI dễ diễn giải trên ITT là **tổng phí hợp lệ/những user được phân bổ**, gồm 0 khi không có đơn theo định nghĩa, với kiểm tra số liệu tiền và thời gian phù hợp.

## 16. Các kiểu giả thuyết khác: trung bình, cặp trước–sau, tương đương

### 16.1. Giá trị liên tục: hai trung bình độc lập

Một thí nghiệm khác hỏi liệu **phí thuê gộp bình quân trên mỗi user được phân bổ** có khác nhau giữa hai giao diện.

Định nghĩa \(Y_i\) là phí thuê VND của user trong 14 ngày, bằng 0 nếu không có đơn theo định nghĩa đã phê duyệt; không tự loại người không mua.

\[
H_0:\mu_B-\mu_A=0,
\qquad
H_1:\mu_B-\mu_A\ne0.
\]

Một đại lượng kiểm định ứng viên khi nhóm độc lập là thống kê **Welch t**:

\[
T=
\frac{\bar Y_B-\bar Y_A}
{\sqrt{s_B^2/n_B+s_A^2/n_A}}.
\]

Ở đây \(\bar Y_g\) là trung bình mẫu, \(s_g^2\) là phương sai mẫu. Phân phối tham chiếu thường dùng **t với bậc tự do Welch–Satterthwaite xấp xỉ** trong điều kiện phù hợp.

Vì tiền có thể lệch phải và có nhiều số 0, cần xem phân phối, ngoại lệ, kích thước mẫu, mức độ phụ thuộc và phương pháp dự phòng như **bootstrap ở cấp user** hoặc randomization inference. Không mặc định một phép `t` sẽ đáng tin chỉ vì biến là số.

### 16.2. Trước–sau theo cặp

Nếu mỗi người có cả số đo trước và sau, đặt:

\[
D_i=Y_{i,\mathrm{sau}}-Y_{i,\mathrm{trước}},
\quad
H_0:E[D]=0,\quad H_1:E[D]\ne0.
\]

Thống kê paired t:

\[
T_{\mathrm{paired}}
=\frac{\bar D}{s_D/\sqrt n}.
\]

Đơn vị là **cặp của cùng người**, không tách mọi lần đo thành hai nhóm độc lập. Đồng thời, trước–sau **không ngẫu nhiên hóa** có thể chịu xu hướng thời gian, mùa vụ và thay đổi bên ngoài; việc \(\bar D\ne0\) không tự chứng minh can thiệp gây ra thay đổi.

Với outcome nhị phân trước–sau, thường dùng phép thử trên **các cặp đổi trạng thái**, chẳng hạn McNemar, chứ không áp ngay công thức z cho hai mẫu độc lập.

### 16.3. Không thua kém và tương đương

Khi cần chứng minh B **không kém A quá một biên** \(M>0\), chẳng hạn cho phép giảm tối đa 5 điểm phần trăm để đổi lấy chi phí thấp hơn, đặt:

\[
H_0:\Delta\le-M,
\quad H_1:\Delta>-M.
\]

Đây là kiểm định **non-inferiority**, không đồng nghĩa kiểm định “B tốt hơn A”.

Nếu cần chứng minh hai phương án **tương đương trong biên** \((-M,+M)\):

\[
H_0:\Delta\le-M\ \text{hoặc}\ \Delta\ge+M,
\quad
H_1:-M<\Delta<+M.
\]

Một phương pháp phổ biến là **TOST** (two one-sided tests), với biên chọn trước và mức ý nghĩa phù hợp.

**Không sử dụng kết quả `p>0,05` của kiểm định khác biệt \(\Delta=0\) để tuyên bố non-inferiority hay equivalence.** Chúng có **giả thuyết không khác nhau** và cần thiết kế cỡ mẫu, chỉ tiêu, biên cùng phương pháp riêng.

## 17. Nhiều giả thuyết, nhiều KPI và việc nhìn dữ liệu nhiều lần

Giả sử nhóm sản phẩm đồng thời kiểm định:

- Tỷ lệ hoàn tất trong 14 ngày.
- Tỷ lệ hủy.
- Phí thuê bình quân.
- Tỷ lệ liên hệ hỗ trợ.
- Kết quả của 8 phân khúc.
- Kết quả theo ngày và nhiều lần xem dashboard.

Mỗi lần thử ở mức 5% có xác suất lỗi loại I theo quy trình. Thực hiện nhiều phép kiểm định rồi chỉ báo kết quả p nhỏ nhất sẽ làm tăng rủi ro **phát hiện giả**, nếu không có kế hoạch điều chỉnh.

### Quy tắc nên thiết kế trước

1. Chọn **một KPI chính** và chiều kiểm định rõ.
2. Ghi **các KPI bảo vệ** (guardrails) và quy tắc quyết định; không tự gọi việc các guardrails có p lớn là chứng minh an toàn.
3. Đặt trước **phân khúc** và giả thuyết tương tác nếu muốn tuyên bố hiệu ứng khác nhau giữa nhóm.
4. Nếu có nhiều giả thuyết cùng gia đình, cân nhắc điều chỉnh **FWER** như Holm/Bonferroni hoặc **FDR** như Benjamini–Hochberg theo mục tiêu.
5. Nếu cần xem kết quả liên tục, dùng thiết kế **sequential/group-sequential** hoặc phương pháp phù hợp; không lặp kiểm định thông thường mỗi ngày rồi dừng ngay khi p nhỏ.
6. Phân biệt kết quả **exploratory** (khám phá) với **confirmatory** (xác nhận).

**Không được tùy ý chọn ngưỡng, chiều H1, tập dữ liệu, tiêu chí loại hàng hoặc thời điểm dừng sau khi nhìn thấy hiệu ứng.** Các lựa chọn sau khi xem dữ liệu phải được ghi rõ và có thể cần xác nhận trên dữ liệu/đợt thử nghiệm khác.

## 18. Python: ví dụ độc lập tính tỷ lệ, z, p và khoảng tin cậy

Đoạn mã dùng **Python, pandas, NumPy và SciPy**, tính từ bộ đếm của ví dụ. Không cần tập dữ liệu thật, không gọi API và không yêu cầu chạy lệnh ngoài bài.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

# Một dòng đại diện cho một biến thể đã được ngẫu nhiên hóa ở cấp user.
# counts là DỮ LIỆU GIẢ ĐỊNH, không phải kết quả thử nghiệm thật.
counts = pd.DataFrame(
    {
        "variant": ["A", "B"],
        "users": [200, 200],
        "completed_users": [80, 100],
    }
).set_index("variant")

assert counts.index.is_unique
assert (counts["users"] > 0).all()
assert (
    (counts["completed_users"] >= 0)
    & (counts["completed_users"] <= counts["users"])
).all()

n_a = int(counts.loc["A", "users"])
n_b = int(counts.loc["B", "users"])
x_a = int(counts.loc["A", "completed_users"])
x_b = int(counts.loc["B", "completed_users"])

p_a = x_a / n_a
p_b = x_b / n_b
effect = p_b - p_a

assert np.isclose(p_a, 0.40)
assert np.isclose(p_b, 0.50)
assert np.isclose(effect, 0.10)

# Kiểm định hai tỷ lệ độc lập; H0: pB - pA = 0.
p_pool = (x_a + x_b) / (n_a + n_b)
se_null = np.sqrt(
    p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b)
)
if se_null <= 0 or not np.isfinite(se_null):
    raise ValueError("Không tính được sai số chuẩn dưới H0")

z_stat = effect / se_null
p_value_two_sided = 2 * norm.sf(abs(z_stat))

# Khoảng tin cậy Wald minh họa cho difference;
# SE unpooled, KHÁC SE dưới H0.
se_unpooled = np.sqrt(
    p_a * (1 - p_a) / n_a +
    p_b * (1 - p_b) / n_b
)
critical = norm.ppf(0.975)
ci_lower = effect - critical * se_unpooled
ci_upper = effect + critical * se_unpooled

alpha = 0.05
reject_null = p_value_two_sided < alpha

assert np.isclose(p_pool, 0.45)
assert np.isclose(z_stat, 2.0100756, atol=0.0001)
assert 0.044 < p_value_two_sided < 0.045
assert np.isclose(ci_lower, 0.002985, atol=0.0001)
assert np.isclose(ci_upper, 0.197015, atol=0.0001)
assert reject_null

result = {
    "n_A": n_a,
    "n_B": n_b,
    "rate_A": p_a,
    "rate_B": p_b,
    "difference_pp": 100 * effect,
    "pooled_rate_under_H0": p_pool,
    "z": z_stat,
    "p_two_sided": p_value_two_sided,
    "alpha": alpha,
    "reject_H0": reject_null,
    "wald_ci_95_pp": (100 * ci_lower, 100 * ci_upper),
}
print(result)
~~~

Kết quả gần đúng:

~~~text
rate_A = 0.40
rate_B = 0.50
difference_pp = 10.0
pooled_rate_under_H0 = 0.45
z ≈ 2.010
p_two_sided ≈ 0.0444
reject_H0 = True (alpha = 0.05)
wald_ci_95_pp ≈ (0.30, 19.70)
~~~

### 18.1. Vì sao hai sai số chuẩn khác nhau?

Trong kiểm định null **hai tỷ lệ bằng nhau**, `se_null` dùng **pooled p** vì \(H_0\) giả định một tỷ lệ chung.

Trong khoảng tin cậy Wald của **chênh lệch thực** không bị ép về 0, `se_unpooled` dùng hai ước lượng nhóm riêng.

Không thay `se_null` tùy tiện bằng `se_unpooled` trong phép kiểm định gộp mà vẫn gọi là cùng một phương pháp; hai thủ tục có thể cho p khác nhau. Trên thực tế còn nhiều khoảng tin cậy hai tỷ lệ có tính bao phủ tốt hơn Wald.

### 18.2. Nếu dữ liệu đầu vào là event theo user

Trước khi dùng `counts` thật, cần xây một bảng **một hàng/user đã phân bổ**:

~~~python
# Sơ đồ thao tác cho dữ liệu thật (không có bảng thực trong ví dụ):
#
# assigned_users = one row per user after valid random assignment
# completed_events = actual valid COMPLETED rental events
#
# flags = (
#     completed_events
#     .groupby("user_id")["completed_14d"]
#     .max()
# )
#
# assigned_users = assigned_users.join(flags, on="user_id")
# assigned_users["completed_14d"] = (
#     assigned_users["completed_14d"].fillna(0).astype(int)
# )
#
# CHECK:
# - assignment uniqueness, and outcome time relative to assignment
# - >=14 days completed observation for every included user
# - event status, test filtering, missing user_id and orphan joins
# - no outcome-dependent exclusion after randomization
# - one binary metric per randomized eligible user
~~~

Code trên là **phác thảo**, không tự chạy độc lập vì bảng nguồn không được cung cấp. Không nên biến `fillna(0)` thành quy tắc chung nếu chưa kiểm tra dữ liệu có thực sự đầy đủ: **chưa thấy event do trễ đồng bộ** khác với **không có completed trong cửa sổ đã chốt**.

## 19. R: tự tái lập kiểm định hai tỷ lệ

R có hàm `prop.test()` cho các phép kiểm định tỷ lệ trong những điều kiện phù hợp. Để gần với kiểm định hai tỷ lệ không dùng hiệu chỉnh liên tục trong ví dụ, đặt `correct=FALSE`. Giá trị kiểm định từ `prop.test` là **chi-square một bậc tự do**, tương đương bình phương `z` theo cấu trúc hai nhóm này.

~~~r
n_a <- 200L
n_b <- 200L
x_a <- 80L
x_b <- 100L

p_a <- x_a / n_a
p_b <- x_b / n_b
effect <- p_b - p_a

p_pool <- (x_a + x_b) / (n_a + n_b)
se_null <- sqrt(
  p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b)
)
z_stat <- effect / se_null
p_two_sided <- 2 * pnorm(-abs(z_stat))

# Tham số kiểm định trong prop.test:
# Hai tỷ lệ bằng nhau, không hiệu chỉnh liên tục.
test <- prop.test(
  x = c(x_b, x_a),
  n = c(n_b, n_a),
  alternative = "two.sided",
  correct = FALSE
)

stopifnot(
  isTRUE(all.equal(effect, 0.10)),
  abs(z_stat - 2.0100756) < 1e-4,
  p_two_sided > 0.044 && p_two_sided < 0.045,
  abs(test$p.value - p_two_sided) < 1e-8,
  abs(as.numeric(test$statistic) - z_stat^2) < 1e-8
)

# Wald CI minh họa: KHÔNG dùng ngầm test$conf.int
# vì prop.test có quy tắc khoảng tin cậy riêng.
se_unpooled <- sqrt(
  p_a * (1 - p_a) / n_a +
  p_b * (1 - p_b) / n_b
)
ci <- effect + c(-1, 1) * qnorm(0.975) * se_unpooled

stopifnot(
  abs(ci[1] - 0.002985) < 1e-4,
  abs(ci[2] - 0.197015) < 1e-4
)

print(list(
  rate_A = p_a,
  rate_B = p_b,
  difference_pp = 100 * effect,
  z_stat = z_stat,
  p_value_two_sided = p_two_sided,
  wald_ci_95_pp = 100 * ci,
  p_from_prop_test = test$p.value
))
~~~

**Giải thích kết quả:** R `prop.test` có thể xuất khoảng tin cậy khác với công thức Wald tính riêng ở trên, vì các cách dựng khoảng cho chênh lệch tỷ lệ **không nhất thiết trùng nhau**. Khi so giữa Python/R, cần so **cùng thống kê, cùng chiều giả thuyết, cùng hiệu chỉnh và cùng phương pháp khoảng**, không chỉ so tên hàm.

Một phân tích theo nhóm trước–sau hoặc nhiều event cùng user **không** nên dùng `prop.test` cho hai mẫu độc lập mà không xét lại thiết kế.

## 20. Mẫu bản báo cáo kiểm định từ câu hỏi đến quyết định

Một bản tóm tắt có thể kiểm toán nên có:

| Trường báo cáo | Giá trị minh họa |
| --- | --- |
| **Câu hỏi kinh doanh** | Giao diện B có làm thay đổi tỷ lệ hoàn tất thuê trong 14 ngày không? |
| **Thiết kế** | A/B, gán ngẫu nhiên ở cấp user, mỗi user một outcome |
| **Đối tượng/kỳ** | 400 user đủ điều kiện, đủ 14 ngày follow-up, một snapshot giả định |
| **KPI và mẫu số** | Có ít nhất 1 COMPLETED trong 14 ngày / mọi user được phân bổ hợp lệ (ITT) |
| **Estimand** | \(\Delta=p_B-p_A\) |
| **H0 / H1** | \(\Delta=0\) / \(\Delta\ne0\) |
| **Ngưỡng** | \(\alpha=0{,}05\), hai phía, đặt trước |
| **Phương pháp** | Kiểm định z hai tỷ lệ độc lập; SE pooled dưới H0 |
| **Đếm thô** | A: 80/200; B: 100/200 |
| **Hiệu ứng mẫu** | \(+10\) điểm phần trăm; tăng tương đối 25% |
| **Thống kê** | \(z\approx2{,}010\) |
| **p-value** | \(\approx0{,}0444\) |
| **CI 95% minh họa** | \([+0{,}30;+19{,}70]\) điểm phần trăm, Wald |
| **Kết luận thống kê** | Bác bỏ null bằng nhau ở ngưỡng 5% theo các giả định |
| **Ngưỡng kinh doanh** | \(+5\) điểm phần trăm (giả định); chưa chứng minh chắc đạt ngưỡng đó |
| **Giới hạn** | Bộ mẫu giả định; chưa có QA nguồn thật, kiểm định phụ, độ nhạy và tổng quát hóa |
| **Hành động** | Thẩm định dữ liệu, guardrails, chi phí, kết quả trên kỳ/cohort phù hợp |

### Mẫu diễn giải thành văn

> Trong thí nghiệm A/B giả định với 200 người mỗi biến thể và cửa sổ 14 ngày đã hoàn tất, tỷ lệ người dùng có ít nhất một đơn thuê hoàn tất là **40% ở A** và **50% ở B**. Chênh lệch quan sát là **+10 điểm phần trăm**. Với giả thuyết không rằng tỷ lệ quần thể bằng nhau và kiểm định z hai phía chọn trước (\(\alpha=0{,}05\)), thống kê \(z\approx2{,}010\), p-value khoảng **0,0444**; do đó bác bỏ H0 trong mô hình này. Khoảng tin cậy Wald 95% xấp xỉ từ **+0,30 đến +19,70 điểm phần trăm**, cho thấy độ bất định của kích thước hiệu ứng còn lớn. Kết quả **không tự chứng minh mức lợi ích tối thiểu +5 điểm phần trăm** hay khả năng áp dụng cho mọi cohort. Cần xác minh dữ liệu và KPI bảo vệ trước quyết định triển khai.

**Không nên viết:** “B có 95,56% xác suất tốt hơn A”, “Đã chứng minh tăng đúng 10%”, hoặc “Tăng mọi KPI vì p<0,05”.

## 21. Lỗi thường gặp khi đặt giả thuyết và chọn thống kê

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Viết H0/H1 bằng các tỷ lệ mẫu đã biết | Lẫn số liệu quan sát với tham số cần kiểm tra | Viết \(H_0:p_B=p_A\) trên quần thể |
| “H0: không ai hoàn tất thuê” | Null không liên quan câu hỏi chênh lệch | Null về \(\Delta=0\), không phải conversion=0 |
| Đặt H1 “B tốt hơn” sau khi thấy B cao | Chọn chiều theo dữ liệu, sai kiểm soát lỗi | Chốt hướng trước; báo exploratory nếu đổi |
| Không định nghĩa KPI/cửa sổ 14 ngày | Sai mẫu số, lệch follow-up | Chốt đơn vị, outcome, thời điểm và cutoff |
| Đếm số event như số người | Vi phạm grain, phương sai và KPI | Một user một outcome |
| Loại người không mở màn hình sau random | Selection sau treatment | ITT hoặc estimand khác được định nghĩa hợp lệ |
| Dùng kiểm định độc lập cho dữ liệu cặp/cụm | Sai SE và p-value | Paired/cluster-robust theo thiết kế |
| Dùng SE unpooled nhưng gọi pooled z | Sai tên phương pháp/khác p | Nhất quán công thức và kiểm định |
| Chọn test z khi tần suất ô rất nhỏ | Xấp xỉ chuẩn kém | Xem exact/score/phương pháp phù hợp |
| Báo p-value mà không báo hiệu ứng | Không đánh giá được giá trị kinh doanh | Báo \(\hat\Delta\), CI và đơn vị |
| Coi p-value là xác suất H0 | Sai xác suất có điều kiện | Giải thích data extremeness dưới H0 |
| Coi p>0,05 là “hai phương án như nhau” | Nhầm không đủ bằng chứng với bằng chứng tương đương | Thiết kế equivalence/noninferiority riêng |
| Xem liên tục đến khi p nhỏ rồi dừng | Tăng false positives | Sequential design hoặc plan dừng trước |
| Thử nhiều KPI rồi chọn p nhỏ nhất | Tăng lỗi do multiple testing | Định nghĩa primary/family và điều chỉnh |
| Coi CI Wald luôn tối ưu | Có thể bao phủ kém ở mẫu nhỏ/biên | Phương pháp score/exact phù hợp |
| So p ở các phân khúc để kết luận khác hiệu ứng | p khác nhau chưa chắc effect khác nhau | Kiểm định tương tác/heterogeneity |
| Xem ý nghĩa thống kê = có lợi kinh doanh | Chi phí/giới hạn hiệu ứng chưa xét | So MDE, practical threshold, guardrails |
| Tuyên bố nhân quả khi A/B phân bổ không ngẫu nhiên | Confounding/selection có thể lớn | Kiểm tra thiết kế, giả định và phương pháp |
| Tự gán khách thiếu log là outcome=0 | Có thể đếm nhầm trễ đồng bộ | Kiểm tra completeness/snapshot |

## 22. Bài tập thực hành — lập H0, H1 và chọn đại lượng

Các tình huống sau **độc lập với nhau** trừ khi nêu rõ. Đừng cộng số liệu của tình huống khác vào bộ A/B chính.

### Đề bài

1. Trong bộ A/B, hãy viết **tham số quan tâm**, \(H_0\), \(H_1\) hai phía và thống kê \(\hat\Delta\).
2. Tính \(\hat p_A,\hat p_B,\hat\Delta\), hiệu ứng tương đối của B so với A. Giải thích sự khác nhau giữa **điểm phần trăm** và **phần trăm tương đối**.
3. Từ \(n_A=200,x_A=80,n_B=200,x_B=100\), tự tính tỷ lệ pooled và \(\operatorname{SE}_0\).
4. Tính `z` và p-value hai phía từ phân phối chuẩn. Ở \(\alpha=0{,}05\), kết luận về `H0` thế nào?
5. Tính CI Wald 95% của \(\Delta\) dùng SE không gộp. Kết quả có đủ để nói hiệu ứng thật **ít nhất 5 điểm phần trăm** không?
6. Nếu mục tiêu được chốt trước là **B chỉ được coi là tốt khi tăng tỷ lệ hoàn tất**, hãy viết H0/H1 một phía theo \(\Delta=p_B-p_A\).
7. Nếu chuyển KPI sang **tỷ lệ hủy**, với mục tiêu B làm giảm hủy, chiều giả thuyết đổi thế nào?
8. Vì sao H0 không nên viết “tỷ lệ của A và B đều bằng 0%”?
9. Nếu mỗi user có thể tạo nhiều đơn, tại sao đếm `COUNT(*)` của bảng order không phải là tử số của KPI “user có ít nhất một completed”?
10. Nếu dữ liệu chỉ có 3 thành công và 2 thất bại ở mỗi nhóm, có nên mặc nhiên áp cùng công thức z xấp xỉ mà không kiểm tra phương pháp không?
11. Một thí nghiệm theo **cửa hàng** phân bổ A/B, sau đó đếm 400 khách trong 8 cửa hàng. Có thể xem 400 khách là 400 đơn vị phân bổ độc lập không?
12. Nếu p-value là 0,20 ở một bài toán khác, có thể kết luận hiệu ứng bằng 0 không? Cần thêm kết quả nào?
13. Một phân tích trước–sau đo **giá trị tiền của cùng 50 khách**. H0/H1 và thống kê nào phù hợp để kiểm tra chênh lệch trung bình trong các cặp, nếu giả định phù hợp?
14. Nếu đội muốn chứng minh B **không thua A quá 5 điểm phần trăm**, hãy viết H0/H1 cho noninferiority. Vì sao đây không phải H0/H1 bằng nhau thông thường?
15. Vì sao không thể kiểm định 30 phân khúc rồi chỉ báo 3 phân khúc có p<0,05 như các phát hiện xác nhận độc lập?
16. Nêu tối thiểu **sáu thông tin** phải có trong đoạn báo cáo kết quả để người đọc đánh giá chất lượng bằng chứng.

### Tự đối chiếu

1. \(\Delta=p_B-p_A\); \(H_0:\Delta=0\); \(H_1:\Delta\ne0\); \(\hat\Delta=\hat p_B-\hat p_A\).
2. A **40%**, B **50%**; chênh **+10 điểm phần trăm**; tăng tương đối **25%** so với A \((0{,}5-0{,}4)/0{,}4\).
3. \(\hat p_{\mathrm{pool}}=180/400=0{,}45\); \(\operatorname{SE}_0=\sqrt{0{,}002475}\approx0{,}04975\).
4. \(z\approx2{,}010\); \(p_{\mathrm{hai\ phía}}\approx0{,}0444\). **Bác bỏ H0** theo kiểm định xấp xỉ hai phía ở \(\alpha=0{,}05\) nếu giả định đúng; không suy xác suất H0.
5. SE không gộp \(\sqrt{0{,}00245}\approx0{,}04950\); CI Wald xấp xỉ **[+0,30; +19,70] điểm phần trăm**. **Chưa** chứng minh chênh thực luôn trên **+5 điểm phần trăm**.
6. \(H_0:\Delta\le0\); \(H_1:\Delta>0\), một phía **phải**, được chọn **trước** khi mở kết quả.
7. Nếu \(\Delta_{\mathrm{hủy}}=p_{\mathrm{hủy},B}-p_{\mathrm{hủy},A}\), mục tiêu giảm hủy có \(H_0:\Delta_{\mathrm{hủy}}\ge0\); \(H_1:\Delta_{\mathrm{hủy}}<0\).
8. Null chính đo **khác biệt giữa hai xác suất**, không nói hai xác suất bằng 0; trong dữ liệu quan sát đã có 80 và 100 người thành công.
9. Vì KPI được định nghĩa trên **người duy nhất**; nhiều đơn của một user đóng góp outcome 1, không phải nhiều lần vào tử số.
10. **Không.** Mẫu quá nhỏ cho xấp xỉ thông thường; có thể dùng Fisher exact hoặc phương pháp phù hợp với thiết kế/dữ liệu, báo rõ giả định.
11. **Không** theo mặc định; assignment ở cấp cửa hàng, khách cùng cửa hàng có thể tương quan. Cần kiểm định/phương sai theo cụm và đủ đơn vị cụm.
12. **Không**. `p>0,05` chỉ là chưa đủ bằng chứng để bác bỏ H0 theo quy trình; cần \(\hat\Delta\), CI, power, chất lượng đo và mục tiêu equivalence nếu có.
13. Đặt \(D=Y_{\mathrm{sau}}-Y_{\mathrm{trước}}\), \(H_0:E[D]=0\), \(H_1:E[D]\ne0\); dùng **paired t** trên chênh lệch nếu các điều kiện phù hợp. Trước–sau không tự chứng minh quan hệ nhân quả.
14. Với \(M=0{,}05\), \(H_0:\Delta\le-0{,}05\), \(H_1:\Delta>-0{,}05\). Đây là kiểm định một phía theo **biên không thua kém** đã chốt; null khác \(\Delta=0\).
15. Vì thử nhiều giả thuyết rồi chọn p nhỏ làm tăng rủi ro false positives; cần đăng ký family, mục tiêu, điều chỉnh FWER/FDR hoặc xác nhận trên dữ liệu mới.
16. Ví dụ: **thiết kế/gán biến thể, quần thể, KPI/grain/cửa sổ, H0/H1, cỡ mẫu và đếm gốc, \(\hat\Delta\), kiểm định và giả định, p-value, CI, \(\alpha\), hiệu ứng kinh doanh tối thiểu, guardrails, dữ liệu thiếu và giới hạn**.

## 23. Checklist trước khi công bố một kiểm định giả thuyết

~~~text
BÀI TOÁN VÀ THIẾT KẾ
[ ] Đã chốt câu hỏi kinh doanh, KPI chính và mục tiêu quyết định.
[ ] Xác định quần thể, đơn vị phân bổ, đơn vị quan sát, grain và kỳ.
[ ] Xác định cửa sổ outcome đã đủ quan sát, cutoff và nguồn hoàn chỉnh.
[ ] Cờ test, điều kiện đủ và quy tắc loại được chốt trước treatment.
[ ] Khái niệm nhân quả được tách khỏi liên hệ mô tả quan sát.

THAM SỐ VÀ GIẢ THUYẾT
[ ] Định nghĩa estimand, phép trừ B−A, đơn vị hiệu ứng và mẫu số.
[ ] H0 và H1 viết trên THAM SỐ quần thể, không viết trên số mẫu.
[ ] Kiểm định một/hai phía được chọn trước khi xem dữ liệu.
[ ] Ngưỡng alpha, effect tối thiểu có ý nghĩa và thời điểm dừng rõ.
[ ] Có kế hoạch multiple testing nếu nhiều KPI, phân khúc hoặc lần nhìn.

ĐẠI LƯỢNG KIỂM ĐỊNH
[ ] Phép kiểm định phù hợp loại outcome: tỷ lệ, mean, cặp, count, time.
[ ] Kiểm tra độc lập/cụm, tần suất ô và giả định phân phối/xấp xỉ.
[ ] Thống kê kiểm định và SE dưới H0 được tính đúng công thức.
[ ] p-value được diễn giải dưới H0, không thành P(H0|data).
[ ] CI/ước lượng hiệu ứng có phương pháp và đơn vị được ghi rõ.
[ ] Không coi p>alpha là chứng minh không hiệu ứng/tương đương.

DỮ LIỆU VÀ ĐỐI SOÁT
[ ] Một user có tối đa một outcome cho KPI nhị phân của bài.
[ ] Count thành công/thất bại cộng lại đúng n mỗi nhóm.
[ ] Không loại người sau random vì hành vi chịu ảnh hưởng treatment.
[ ] Trạng thái COMPLETED và mốc 14 ngày được kiểm tra.
[ ] Báo missingness, censoring, source lag và ngoại lệ theo nhóm.
[ ] Rerun trên snapshot/cấu hình đã chốt có kết quả nhất quán.

BÁO CÁO VÀ QUYẾT ĐỊNH
[ ] Nêu n_A, x_A, n_B, x_B; tỷ lệ, chênh pp và tương đối nếu cần.
[ ] Nêu H0/H1, alpha, tên kiểm định, z/t/chi2 và p-value.
[ ] Nêu CI, độ lớn hiệu ứng và ngưỡng quan trọng kinh doanh.
[ ] Cân nhắc chi phí triển khai, guardrails, thiết kế và power.
[ ] Không ngoại suy tới mọi user/kỳ khác nếu chưa có bằng chứng.
[ ] Kết luận thống kê tách biệt rõ với khuyến nghị hành động.
~~~

**Ghi nhớ:** Một kiểm định đáng tin bắt đầu từ **tham số và thiết kế đo lường**, không bắt đầu từ một p-value. Hãy xác định rõ \(\Delta\), viết \(H_0\) và \(H_1\) trên **quần thể**, chọn **đại lượng kiểm định có phân phối tham chiếu và giả định phù hợp**, rồi báo **ước lượng hiệu ứng, khoảng tin cậy, p-value, mẫu số và giới hạn**. Trong ví dụ A/B, dữ liệu giả định cho chênh lệch **+10 điểm phần trăm**, \(z\approx2{,}010\), \(p\approx0{,}0444\); điều đó cung cấp bằng chứng thống kê theo mô hình đã chọn nhưng **không tự bảo đảm lợi ích thực vượt ngưỡng kinh doanh hay suy rộng ra mọi người dùng**.
