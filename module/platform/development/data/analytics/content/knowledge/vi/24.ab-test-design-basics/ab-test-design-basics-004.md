# Tính cỡ mẫu theo baseline, minimum detectable effect và power

Trong **Data Analytics**, một A/B test không nên bắt đầu bằng câu “chạy thử vài ngày rồi xem có p-value nhỏ không”. Trước khi phân bổ người dùng vào hai phiên bản, nhóm phân tích cần trả lời: **Tỷ lệ hiện tại (baseline) là bao nhiêu? Mức cải thiện nhỏ nhất đáng phát hiện (minimum detectable effect – MDE) là bao nhiêu? Chấp nhận xác suất báo động giả (alpha) và bỏ sót hiệu ứng (beta) ở mức nào? Với traffic thật, cần bao nhiêu người dùng và bao lâu mới đủ dữ liệu?**

Ví dụ xuyên suốt trong bài: tỷ lệ chuyển đổi đối chứng dự kiến **10%**, doanh nghiệp muốn thiết kế thử nghiệm đủ sức phát hiện mức tăng lên **12%** (**+2 điểm phần trăm**, hay **+20% tương đối**), sử dụng kiểm định **hai phía**, \(\alpha=5\%\), power \(=80\%\), chia người dùng **50:50**. Một công thức xấp xỉ chuẩn phổ biến cho hai tỷ lệ độc lập cho kết quả **3.841 người dùng hợp lệ mỗi nhóm**, tức **7.682 người dùng** trước khi dự phòng thiếu dữ liệu. Con số này là **yêu cầu thiết kế theo giả định**; nó không bảo đảm sẽ quan sát được mức tăng 2 điểm phần trăm hoặc chắc chắn đưa ra kết luận có ý nghĩa thống kê.

Bài thuộc chương **Thiết kế A/B test cơ bản**, trong phạm vi **DATA_ANALYTICS**: chuyển mục tiêu kinh doanh thành kế hoạch thu thập và phân tích dữ liệu có thể kiểm chứng. Người học sẽ tính tay, dùng **Python/NumPy/SciPy/pandas** để lập bảng kịch bản, hiểu các giới hạn của công thức, và lập kế hoạch kiểm tra thử nghiệm trước khi ra quyết định.

> **Dữ liệu minh họa:** tất cả baseline, MDE, traffic, chi phí và số người dùng ở đây đều là **giả định cho học tập**, không phải dữ liệu thực tế của bất kỳ doanh nghiệp nào. Công thức chính dựa trên **kiểm định z xấp xỉ chuẩn cho hai tỷ lệ Bernoulli độc lập**, chênh lệch hai phía, với hai nhóm có kích thước như nhau. Các phương pháp exact, score, Wald, phân tích tuần tự hoặc phần mềm khác có thể cho cỡ mẫu gần nhưng không hoàn toàn giống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **đơn vị ngẫu nhiên hóa**, **quần thể đủ điều kiện**, **KPI nhị phân chính** và **cửa sổ quy đổi** trước khi tính cỡ mẫu.
2. Phân biệt **baseline \(p_0\)**, **MDE tuyệt đối và tương đối**, **mức ý nghĩa \(\alpha\)**, **power \(1-\beta\)**, **tỷ lệ phân bổ hai nhóm** và **cỡ mẫu hợp lệ**.
3. Tính gần đúng số người dùng cần cho **kiểm định hai tỷ lệ độc lập** và tái hiện kết quả **3.841 mỗi nhóm**.
4. Giải thích vì sao giảm MDE, tăng power, giảm alpha hoặc tăng độ biến thiên của KPI thường làm cỡ mẫu tăng.
5. Chuyển cỡ mẫu thành **kế hoạch traffic và thời gian thu thập**, có dự phòng phần dữ liệu không thể đánh giá nhưng không mặc định được loại người sau phân bổ.
6. Nhận diện khi công thức đơn giản không phù hợp: **ngẫu nhiên hóa theo cụm**, quan sát lặp, phân bổ lệch, KPI liên tục, KPI tỷ lệ có mẫu số khác, nhiều phép kiểm định.
7. Viết **quy tắc dừng và kế hoạch phân tích** để tránh *peeking*, thay KPI sau khi nhìn kết quả hoặc kết luận quá mức về MDE.

## 2. Chốt câu hỏi kinh doanh và estimand trước khi chọn số người dùng

Giả sử một ứng dụng muốn thử **giao diện đặt hàng mới**. Quần thể mục tiêu là **người dùng đủ điều kiện nhìn thấy bước đặt hàng**, được phân bổ ngẫu nhiên khi lần đầu bước vào thử nghiệm.

KPI chính:

\[
Y_i=
\begin{cases}
1,& \text{người dùng }i\text{ hoàn tất ít nhất một đơn trong 7 ngày};\\
0,& \text{ngược lại, sau khi đủ 7 ngày quan sát}.
\end{cases}
\]

**Đơn vị phân tích là người dùng duy nhất**. Một người mở trang 20 lần hoặc tạo 3 đơn vẫn đóng góp **một kết quả 0/1** cho KPI chuyển đổi theo người dùng. Nhóm A (đối chứng) giữ giao diện cũ, nhóm B (thử nghiệm) thấy giao diện mới.

Đại lượng muốn ước lượng:

\[
\Delta=p_B-p_A,
\]

trong đó \(p_A\) và \(p_B\) là xác suất hoàn tất ít nhất một đơn trong 7 ngày của những người dùng đủ điều kiện theo chính sách phân bổ đã định. Nếu thử nghiệm phân bổ ngẫu nhiên hợp lệ và việc đo lường đầy đủ, chênh lệch theo phân bổ có thể hỗ trợ suy luận **tác động của việc được phân bổ vào phiên bản mới** (*intention-to-treat*, ITT).

**Các câu hỏi khác cần thiết kế khác:**

- **Doanh thu trung bình trên người dùng:** KPI liên tục, thường lệch và có nhiều số 0; không dùng máy móc công thức nhị phân này.
- **Số đơn trên người dùng:** biến đếm, có thể lớn hơn 1.
- **Tỷ lệ đơn hoàn tất trên lượt bắt đầu thanh toán:** đơn vị là lượt, có nguy cơ cùng người tạo nhiều lượt phụ thuộc.
- **Giá trị đơn trung bình của người mua:** mẫu số chỉ gồm người đã mua; đây là estimand khác với doanh thu trên mọi người được phân bổ.

Một con số cỡ mẫu chỉ có ý nghĩa cùng **KPI, mẫu số, cửa sổ quan sát và đơn vị ngẫu nhiên hóa** cụ thể.

## 3. Năm đầu vào quan trọng của phép tính

| Đầu vào | Ký hiệu | Giá trị giả định | Ý nghĩa |
| --- | --- | ---: | --- |
| **Baseline** đối chứng | \(p_0\) | **0,10 = 10%** | Tỷ lệ chuyển đổi dự kiến của giao diện cũ. |
| **MDE tuyệt đối** | \(\delta\) | **0,02 = +2 điểm phần trăm** | Chênh lệch mà thử nghiệm được thiết kế có đủ power để phát hiện. |
| **Tỷ lệ giả định ở B khi hiệu ứng bằng MDE** | \(p_1=p_0+\delta\) | **0,12 = 12%** | Giả thuyết thay thế dùng tính cỡ mẫu. |
| **Mức ý nghĩa của kiểm định hai phía** | \(\alpha\) | **0,05** | Xác suất lỗi loại I danh nghĩa nếu \(H_0\) đúng và quy trình kiểm định hợp lệ. |
| **Statistical power** | \(1-\beta\) | **0,80** | Khả năng bác bỏ \(H_0\) khi hiệu ứng thật đúng bằng MDE theo mô hình. |
| **Tỷ lệ phân bổ B/A** | \(r=n_B/n_A\) | **1** | Hai nhóm bằng nhau, mỗi người chỉ ở một nhóm. |

Chúng ta dùng **kiểm định hai phía**:

\[
H_0:p_B-p_A=0,\qquad H_1:p_B-p_A\ne0.
\]

MDE **+2 điểm phần trăm** là mức tác động **dương** được dùng làm kịch bản tính power, trong khi kiểm định cuối cùng hai phía vẫn có thể phát hiện **tăng hoặc giảm**. MDE không phải một “ngưỡng tự động được phần mềm kiểm tra” và không có nghĩa tác động thực tế nhỏ hơn MDE **không thể** được phát hiện.

### 3.1. Phải phân biệt điểm phần trăm và phần trăm tương đối

Baseline 10%, B kỳ vọng 12%:

\[
\delta_{\mathrm{absolute}}=12\%-10\%
=\boxed{+2\text{ điểm phần trăm}}.
\]

\[
\mathrm{Uplift}_{\mathrm{relative}}
=\frac{12\%-10\%}{10\%}
=\boxed{+20\%}.
\]

**MDE 2% tương đối** trên baseline 10% sẽ chỉ tương ứng tăng từ **10% lên 10,2%**, tức **+0,2 điểm phần trăm**. Thiết kế cho +0,2 điểm phần trăm cần cỡ mẫu lớn hơn rất nhiều so với +2 điểm phần trăm.

Quy tắc chuyển đổi:

\[
\boxed{\delta=p_0\times \mathrm{MDE}_{\mathrm{relative}}}
\]

khi MDE tương đối được viết dưới dạng tỷ số (ví dụ 20%=0,20), còn:

\[
p_1=p_0+\delta.
\]

**Luôn ghi cả hai dạng trong tài liệu thiết kế** để tránh lỗi đặt nhầm đơn vị.

### 3.2. Baseline đến từ đâu?

Baseline nên được ước lượng từ **cohort và điều kiện tương đương** với thử nghiệm dự kiến: cùng định nghĩa chuyển đổi 7 ngày, cùng thị trường, loại thiết bị, cửa sổ thời gian và quần thể đủ điều kiện. Nếu baseline cũ gồm tất cả khách nhưng thử nghiệm chỉ trên khách mới, con số 10% có thể sai.

Nguồn thực tế có thể là log chuyển đổi trước thử nghiệm, một kỳ A/A, hoặc các nghiên cứu trước. Cần kiểm tra **mùa vụ, độ trễ hoàn tất đơn, thiếu event, tracking thay đổi và cohort mix**. Baseline là **đầu vào dự báo**, không phải chân lý biết chắc. Phân tích nhiều kịch bản baseline là cách thể hiện bất định khi lập kế hoạch.

## 4. Alpha, beta và power đang kiểm soát lỗi nào?

Đặt \(H_0\) là **không có khác biệt tỷ lệ giữa hai phiên bản**.

| Trạng thái thật | Kết luận không bác bỏ \(H_0\) | Kết luận bác bỏ \(H_0\) |
| --- | --- | --- |
| **\(H_0\) đúng** | Quyết định phù hợp với không bác bỏ | **Lỗi loại I**: báo có khác biệt dù thật không có. |
| **Hiệu ứng thật bằng MDE thiết kế** | **Lỗi loại II**: chưa phát hiện dù có hiệu ứng | **Power**: phát hiện khác biệt theo quy tắc kiểm định. |

- \(\alpha=0,05\) nghĩa là **ngưỡng lỗi loại I danh nghĩa 5%** cho quy trình kiểm định đã chọn khi null đúng, không phải “95% xác suất kết luận đúng”.
- \(\beta=0,20\) khi thiết kế cho mức hiệu ứng +2 điểm phần trăm, nên **power = 1−0,20 = 80%**.
- Power **phụ thuộc độ lớn hiệu ứng thật**: ở mức nhỏ hơn MDE power thường thấp hơn 80%; ở mức lớn hơn MDE, power thường cao hơn nếu những yếu tố khác không đổi.
- Power 80% **không phải** xác suất 80% rằng tính năng mới có tác dụng, và **không phải** tỷ lệ người dùng sẽ tăng chuyển đổi.
- Quy trình kiểm định **hai phía** dùng giá trị tới hạn \(\pm z_{1-\alpha/2}\), khác với kiểm định **một phía**.

**Không chuyển từ hai phía sang một phía sau khi nhìn thấy dấu của kết quả** để giảm p-value. Hướng kiểm định phải xuất phát từ câu hỏi nghiên cứu và hậu quả của việc giảm chuyển đổi, được quyết định trước.

### 4.1. Vì sao mức alpha nhỏ hơn thường làm n tăng?

Trong kiểm định hai phía với alpha 5%, giá trị tới hạn chuẩn:

\[
z_{1-\alpha/2}=z_{0,975}\approx\boxed{1,960}.
\]

Để đạt power 80%:

\[
z_{1-\beta}=z_{0,80}\approx\boxed{0,842}.
\]

Nếu giảm alpha từ 5% xuống 1% hai phía, giá trị tới hạn tăng lên **2,576**. Với cùng baseline, MDE và power, cần **nhiều dữ liệu hơn** để phân biệt tín hiệu với dao động ngẫu nhiên.

## 5. Công thức cỡ mẫu gần đúng cho hai tỷ lệ độc lập

Giả sử mỗi người chỉ góp một kết quả nhị phân, các người dùng được phân bổ độc lập, \(n_A=n_B=n\), baseline \(p_0\), tỷ lệ khi hiệu ứng bằng MDE \(p_1\). Đặt:

\[
\delta=|p_1-p_0|,\qquad
\bar p=\frac{p_0+p_1}{2}.
\]

Một công thức xấp xỉ chuẩn phổ biến cho kiểm định z hai phía với phương sai gộp dưới \(H_0\) và phương sai theo kịch bản thay thế là:

\[
\boxed{
n\approx
\frac{\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)}
\right]^2}
{(p_1-p_0)^2}
}.
\]

Trong đó \(n\) là **cỡ mẫu cho mỗi nhóm**, **không phải tổng**. Sau tính, cần **làm tròn lên** bằng `ceil`; với một thiết kế A/B thực tế còn có thể phải cộng dự phòng hoặc điều chỉnh theo cấu trúc ngẫu nhiên hóa.

**Nguồn của các thành phần:**

- \(\sqrt{2\bar p(1-\bar p)}\) liên quan đến sai số chuẩn của chênh lệch tỷ lệ khi \(H_0\) cho hai nhóm bằng nhau.
- \(\sqrt{p_0(1-p_0)+p_1(1-p_1)}\) liên quan đến biến động khi tỷ lệ hai nhóm lần lượt là \(p_0,p_1\).
- \(z_{1-\alpha/2}\) thể hiện tiêu chuẩn bác bỏ null hai phía.
- \(z_{1-\beta}\) thể hiện power mong muốn tại mức tác động giả định.
- Chia cho \(\delta^2\) cho thấy: **MDE nhỏ đi làm cỡ mẫu tăng rất nhanh**.

Công thức là **xấp xỉ**, không phải định luật đúng cho mọi dữ liệu nhị phân. Với chuyển đổi cực hiếm, cỡ mẫu rất nhỏ, phân bổ phức tạp hoặc yêu cầu kiểm định chính xác, cần kế hoạch power và phương pháp kiểm định tương ứng.

## 6. Tính tay ví dụ baseline 10%, MDE +2 điểm phần trăm

Chốt các đầu vào:

\[
p_0=0{,}10,\quad
p_1=0{,}12,\quad
\delta=0{,}02,\quad
\bar p=0{,}11.
\]

\[
\alpha=0{,}05,\quad
1-\beta=0{,}80,\quad
z_{0,975}\approx1{,}960,\quad
z_{0,80}\approx0{,}842.
\]

**Bước 1 – tính thành phần độ biến thiên dưới null:**

\[
\sqrt{2\bar p(1-\bar p)}
=\sqrt{2(0{,}11)(0{,}89)}
=\sqrt{0{,}1958}
\approx0{,}4425.
\]

**Bước 2 – tính thành phần theo hai tỷ lệ kỳ vọng:**

\[
\sqrt{p_0(1-p_0)+p_1(1-p_1)}
\]

\[
=\sqrt{0{,}10(0{,}90)+0{,}12(0{,}88)}
=\sqrt{0{,}09+0{,}1056}
=\sqrt{0{,}1956}
\approx0{,}4423.
\]

**Bước 3 – thay vào công thức:**

\[
n\approx
\frac{[1{,}959964(0{,}4425)
+0{,}841621(0{,}4423)]^2}
{0{,}02^2}.
\]

Sử dụng giá trị đầy đủ thay vì các số trung gian đã làm tròn:

\[
\boxed{n\approx3840{,}85}.
\]

Làm tròn lên:

\[
\boxed{n_A=n_B=3.841\text{ người dùng hợp lệ}}.
\]

Tổng:

\[
\boxed{N_{\mathrm{total}}=2\times3841=7.682\text{ người dùng hợp lệ}}.
\]

### 6.1. Tỷ lệ kỳ vọng không phải số chuyển đổi bắt buộc quan sát

Nếu thật sự \(p_A=10\%\), \(p_B=12\%\) và có đúng 3.841 người ở mỗi nhóm, **số chuyển đổi kỳ vọng** lần lượt là:

\[
E[Y_A]=3841(0{,}10)=384{,}1,
\]

\[
E[Y_B]=3841(0{,}12)=460{,}92.
\]

Các số **384,1** và **460,92** là kỳ vọng toán học; số chuyển đổi thực tế phải là **số nguyên** và sẽ dao động từ lần thử này sang lần thử khác.

### 6.2. Một phép đối chiếu độ rộng CI ở mức hiệu ứng đúng bằng MDE

Nếu trong một thử nghiệm đủ mẫu, tỷ lệ thực tế tình cờ đo được đúng 10% và 12%, sai số chuẩn **không gộp** của chênh lệch tỷ lệ xấp xỉ:

\[
\widehat{SE}(\hat p_B-\hat p_A)
=\sqrt{\frac{0{,}10(0{,}90)}{3841}
+\frac{0{,}12(0{,}88)}{3841}}
\approx0{,}00714.
\]

Khoảng Wald 95% minh họa:

\[
0{,}02\pm1{,}96(0{,}00714)
\approx\boxed{[0{,}006;\ 0{,}034]}.
\]

Tức khoảng **+0,6 đến +3,4 điểm phần trăm**, theo mô hình và các tỷ lệ giả định. Khoảng này **không chứa 0**, nhưng **chứa nhiều mức thấp hơn +2 điểm phần trăm**. Đây là điểm rất quan trọng: **thiết kế có power để phát hiện sự khác biệt với 0 khi hiệu ứng thật bằng MDE không đồng nghĩa có bằng chứng ở mức 95% rằng hiệu ứng vượt chính MDE**.

Nếu mục tiêu ra quyết định là **khẳng định lợi ích vượt một ngưỡng kinh doanh**, cần định nghĩa và thiết kế kiểm định/ngưỡng tương ứng trước. Không nhầm MDE của kiểm định \(H_0:\Delta=0\) với tiêu chuẩn “cận dưới CI phải lớn hơn ngưỡng lợi ích”.

## 7. Phân tích độ nhạy: đổi một đầu vào thì cỡ mẫu đổi thế nào?

Giữ kiểm định hai phía, hai nhóm bằng nhau và công thức ở mục 5, thay lần lượt **một đầu vào** so với kịch bản chính:

| Kịch bản | Baseline \(p_0\) | Tỷ lệ \(p_1\) | MDE tuyệt đối | Alpha | Power | n mỗi nhóm xấp xỉ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Gốc** | 10% | 12% | **+2 điểm %** | 5% | 80% | **3.841** |
| **MDE nhỏ một nửa** | 10% | 11% | **+1 điểm %** | 5% | 80% | **14.751** |
| **MDE lớn hơn** | 10% | 13% | **+3 điểm %** | 5% | 80% | **1.774** |
| **Baseline thấp hơn** | 5% | 7% | **+2 điểm %** | 5% | 80% | **2.213** |
| **Baseline cao hơn** | 20% | 22% | **+2 điểm %** | 5% | 80% | **6.510** |
| **Power cao hơn** | 10% | 12% | **+2 điểm %** | 5% | 90% | **5.142** |
| **Alpha nghiêm ngặt hơn** | 10% | 12% | **+2 điểm %** | 1% | 80% | **5.716** |

**Cách đọc bảng:** khi thiết kế cho chênh lệch nhỏ từ 10% lên 11%, cần **14.751 người/nhóm**, gần **3,84 lần** con số gốc. Một tỷ lệ chuyển đổi gần vùng 50% có độ biến thiên Bernoulli cao hơn khi các yếu tố khác như MDE tuyệt đối giữ nguyên; vì vậy baseline 20% đòi hỏi nhiều người hơn baseline 5% trong ví dụ.

Không kết luận “baseline cao luôn tốt” hay “baseline thấp luôn làm n nhỏ”. Cỡ mẫu phụ thuộc **cặp tỷ lệ giả định \(p_0,p_1\)** và cách định nghĩa MDE. Nếu MDE là **20% tương đối** thay vì +2 điểm phần trăm tuyệt đối, khi baseline 5% thì \(p_1=6\%\), không phải 7%; cỡ mẫu phải tính lại.

### 7.1. Chọn MDE quá nhỏ hay quá lớn đều có giá phải trả

- MDE **quá nhỏ** có thể làm yêu cầu cỡ mẫu và thời gian vượt khả năng traffic.
- MDE **quá lớn** làm thử nghiệm thiếu power đối với cải thiện nhỏ hơn nhưng vẫn có giá trị kinh doanh.
- MDE không nên được điều chỉnh sau khi thấy kết quả chỉ để giải thích ngược p-value.
- Nếu thử nghiệm không đủ traffic cho MDE quan trọng, cần nói rõ **không đủ năng lực phát hiện**; không nâng MDE tùy ý rồi vẫn tuyên bố đã thử một thay đổi có ích ở mức nhỏ.

## 8. Gắn MDE với giá trị kinh doanh tối thiểu

MDE tốt cần có căn cứ từ **mức hiệu quả đủ đáng quan tâm**, không chỉ từ “muốn chạy khoảng hai tuần”.

Giả sử chỉ để minh họa:

- Mỗi chuyển đổi tăng thêm tạo **50.000 VND đóng góp biên**.
- Triển khai giao diện mới tốn thêm **1.000 VND trên mỗi người dùng tiếp cận**.
- Chỉ tính hiệu quả trên **10.000 người dùng tương đương**, không có chi phí cố định hoặc tác động phụ khác.

Mức tăng chuyển đổi tuyệt đối để hòa vốn:

\[
\delta_{\mathrm{BE}}
=\frac{1.000}{50.000}
=\boxed{0{,}02=+2\text{ điểm phần trăm}}.
\]

Ở đúng MDE +2 điểm phần trăm trên 10.000 người:

\[
\text{Chuyển đổi tăng thêm kỳ vọng}
=10.000\times0{,}02
=\boxed{200}.
\]

\[
\text{Đóng góp biên thêm}
=200\times50.000
=10.000.000\text{ VND}.
\]

\[
\text{Chi phí thêm}
=10.000\times1.000
=10.000.000\text{ VND}.
\]

Theo giả định, mức +2 điểm phần trăm **chỉ hòa vốn**, chưa tạo lợi ích ròng dương. Nếu mục tiêu thật sự là **“chứng minh lợi ích vượt hòa vốn”**, một thiết kế chỉ đủ power để bác bỏ **\(\Delta=0\)** khi hiệu ứng bằng +2 điểm phần trăm **chưa trực tiếp giải quyết** câu hỏi đó. Cần cân nhắc thiết kế có khả năng xác định hiệu ứng **lớn hơn ngưỡng hòa vốn** hoặc điều kiện quyết định dựa trên khoảng bất định và chi phí sai lầm.

### 8.1. Không biến MDE thành con số “được bảo đảm”

Một thử nghiệm đạt n theo thiết kế có thể quan sát:

- Hiệu ứng **âm** do thay đổi thực sự xấu hoặc dao động.
- Hiệu ứng **dương nhưng chưa có ý nghĩa thống kê**.
- Hiệu ứng **nhỏ hơn MDE nhưng vẫn được phát hiện**, nếu dữ liệu thuận lợi.
- Hiệu ứng **lớn hơn MDE nhưng không phát hiện**, dù xác suất xảy ra thấp hơn khi power cao.

Vì thế **MDE là đầu vào của bài toán thiết kế power**, không phải “lợi ích tối thiểu bảo đảm khi rollout”.

## 9. Từ cỡ mẫu đến traffic và số ngày thử nghiệm

Trên thực tế, cỡ mẫu là **số đơn vị độc lập hợp lệ**, còn thời gian chạy phụ thuộc lượng traffic **mới, đủ điều kiện và không trùng** mỗi ngày.

Giả sử:

- Có **400 người dùng mới đủ điều kiện được phân bổ mỗi ngày**.
- Phân bổ **50:50**, nên trung bình khoảng **200 người mỗi nhóm mỗi ngày**.
- Phân bổ ổn định, không có người dùng quay lại bị đếm thành một người mới.
- Chưa dự phòng thiếu kết quả; tạm coi mọi người dùng có được kết quả 7 ngày hoàn chỉnh.

Với **3.841 người hợp lệ mỗi nhóm**:

\[
\text{Số ngày phân bổ lý thuyết}
=\left\lceil\frac{3841}{200}\right\rceil
=\boxed{20\text{ ngày}}.
\]

Đây là **ước lượng công suất trung bình**, không phải lịch đảm bảo. Với lượng traffic 400/ngày, số người từng nhóm **có thể lệch 50:50**, traffic biến thiên theo ngày và có thể phát sinh lỗi phân bổ.

### 9.1. Dự phòng phần dữ liệu không đánh giá được

Giả sử nhóm lập kế hoạch **dự phòng 10% người dùng không thể có kết quả hợp lệ** do lỗi dữ liệu hoặc kỳ chưa đủ 7 ngày. Nếu **việc thiếu hoàn toàn độc lập với phiên bản và kết quả**, một phép dự trù số người cần phân bổ là:

\[
n_{\mathrm{planned,arm}}
=\left\lceil\frac{3841}{1-0{,}10}\right\rceil
=\boxed{4268}.
\]

Tổng dự kiến cần phân bổ:

\[
2\times4268=\boxed{8536\text{ người}}.
\]

Với 400 người đủ điều kiện/ngày:

\[
\left\lceil\frac{8536}{400}\right\rceil
=\boxed{22\text{ ngày phân bổ lý thuyết}}.
\]

**Cảnh báo nhân quả quan trọng:** không tự loại 10% người dùng **sau khi đã randomize** rồi khẳng định còn giữ được đặc tính randomization. Thiếu kết quả do người dùng rời đi có thể là **hậu quả của chính biến thể**, gây bias. Cần thiết kế tracking đủ 7 ngày, chốt quy tắc ITT và cách xử lý missingness **trước khi thử**, không coi mọi mất dữ liệu là “drop và bù n”.

### 9.2. Cửa sổ đo chuyển đổi khác thời gian phân bổ

Nếu người cuối cùng được phân bổ vào ngày 22 và KPI là **chuyển đổi trong 7 ngày tiếp theo**, dữ liệu cuối cùng chỉ trưởng thành **sau thêm ít nhất 7 ngày**, chưa tính delay ETL và QA. Vì thế có thể cần **khoảng 29 ngày từ lúc bắt đầu đến lúc đủ dữ liệu đọc kết quả** trong giả định traffic đều, chứ không phải 22 ngày rồi ra kết luận ngay.

Thử nghiệm còn nên bao phủ **chu kỳ kinh doanh phù hợp** (ngày thường/cuối tuần, lịch lương, chiến dịch theo tuần, mùa vụ) và tránh các sự kiện ngoại lệ đã biết. Không được dùng một quy tắc “tối thiểu 7/14 ngày” như thay thế cho tính n, cũng không để phép tính n bỏ qua mùa vụ.

## 10. Ngẫu nhiên hóa và phân bổ 50:50 có lý do thống kê

Với hai tỷ lệ và tổng số người \(N\) cố định, phân bổ gần **50:50** thường cho hiệu quả thông tin tốt khi chi phí mỗi người và độ biến thiên tương đương. Nếu nhóm B chỉ có rất ít người, sai số chuẩn của chênh tỷ lệ tăng.

Với số người nhóm A là \(n_A\), nhóm B là \(n_B\), sai số chuẩn của chênh lệch tỷ lệ được ước lượng dưới kịch bản thay thế bằng:

\[
SE_{\mathrm{alt}}
\approx\sqrt{
\frac{p_A(1-p_A)}{n_A}
+
\frac{p_B(1-p_B)}{n_B}
}.
\]

Mẫu số có **hai phần riêng**; tăng gấp đôi \(n_B\) không bù hoàn toàn nếu \(n_A\) quá nhỏ.

### 10.1. Nếu bắt buộc phân bổ B:A = 2:1?

Giả sử do rủi ro trải nghiệm hoặc mục tiêu rollout mà tỷ lệ cần là:

\[
r=\frac{n_B}{n_A}=2.
\]

Với số người đối chứng \(n_A\), giả sử \(n_B=r n_A\). Đặt:

\[
\bar p_r=\frac{p_0+r p_1}{1+r}.
\]

Một biến thể của công thức xấp xỉ chuẩn là:

\[
\boxed{
n_A\approx
\frac{\left[
z_{1-\alpha/2}\sqrt{\bar p_r(1-\bar p_r)(1+1/r)}
+
z_{1-\beta}\sqrt{p_0(1-p_0)+p_1(1-p_1)/r}
\right]^2}
{(p_1-p_0)^2}
}.
\]

Với baseline 10%, MDE +2 điểm phần trăm, alpha 5%, power 80%, \(r=2\):

\[
\boxed{n_A\approx2911,\qquad n_B\approx5822,\qquad N\approx8733}.
\]

So với 50:50 (**7.682 người tổng**), phân bổ 2:1 cần **nhiều người hơn** theo công thức và điều kiện này. Khi có khác biệt mạnh về chi phí hoặc phương sai, tỷ lệ tối ưu có thể khác 50:50; khi đó cần thiết kế tương ứng chứ không cố lấy một công thức mặc định.

### 10.2. Cơ chế phân bổ cần giữ được khi triển khai

Một thiết kế A/B tối thiểu phải nêu:

- **Khóa ngẫu nhiên hóa:** thường `user_id` ổn định, nhất quán qua các phiên và thiết bị theo chính sách.
- **Ai được phân bổ:** danh sách đủ điều kiện định trước, không chọn chỉ người đã chuyển đổi.
- **Tỷ lệ phân bổ:** 50:50 hoặc tỷ lệ đã chốt, xử lý rollout/ramp minh bạch.
- **Phơi nhiễm/tiếp cận:** người được gán B có thực sự nhận B? Phân tích ITT và phân tích tiếp xúc thực tế phải phân biệt.
- **Chống nhiễm chéo:** cùng người không lần lượt thấy cả A và B nếu điều đó làm thay đổi estimand.
- **Sample Ratio Mismatch (SRM):** kiểm tra số người gán thực tế có lệch đáng ngờ khỏi tỷ lệ dự kiến không.

## 11. Khi ngẫu nhiên hóa theo cụm: không được đếm từng dòng là độc lập

Nếu tính năng tác động theo **cửa hàng, đội hỗ trợ, lớp học hoặc nhóm người có giao thoa**, có thể phải ngẫu nhiên hóa theo **cụm**. Người trong cùng cụm có thể có hành vi giống nhau, nên 1.000 người trong 50 cửa hàng **không** cung cấp cùng lượng thông tin độc lập như 1.000 người ngẫu nhiên độc lập.

Một xấp xỉ đơn giản cho *design effect* của cluster randomization với kích thước cụm bằng nhau:

\[
\boxed{
DE=1+(m-1)\rho
}
\]

trong đó:

- \(m\): số người dùng trung bình trong một cụm.
- \(\rho\): **intracluster correlation coefficient (ICC)** của outcome theo cụm.

Nếu \(m=20\) và \(\rho=0{,}05\):

\[
DE=1+(20-1)(0{,}05)
=\boxed{1{,}95}.
\]

Dự trù thô từ công thức độc lập:

\[
n_{\mathrm{cluster\ adjusted,arm}}
\approx3841(1{,}95)
=7489{,}95
\Rightarrow\boxed{7490\text{ người/nhóm}}.
\]

Với đúng 20 người/cụm, cần làm tròn đến **ít nhất 375 cụm mỗi nhóm**, tương đương **7.500 người mỗi nhóm**. Đây **chỉ là ví dụ xấp xỉ**: số cụm, phân bổ cụm, thay đổi kích thước cụm, ICC ước lượng, kiểm định bậc tự do và mất cụm có thể thay đổi power đáng kể. Không dùng \(DE\) này như phép sửa chắc chắn cho mọi cluster trial.

### 11.1. Quan sát lặp trong cùng người dùng

Nếu randomize **theo người dùng** nhưng thu nhiều session, đếm session như người dùng độc lập sẽ làm **n ảo** và SE thường quá nhỏ. Có thể:

- Định nghĩa KPI **một giá trị/người** (ví dụ có ít nhất một chuyển đổi).
- Hoặc dùng phương pháp có **cụm theo người dùng**, nếu câu hỏi cần mức session.
- Điều chỉnh power theo thiết kế tương ứng, không tự lấy tổng session làm n.

**Cỡ mẫu phải theo đơn vị mang thông tin độc lập và đúng estimand**, không theo số dòng của hệ thống sự kiện.

## 12. Nhiều KPI, nhiều biến thể và peeking làm thay đổi bài toán power

### 12.1. Một primary KPI và các guardrail

Thiết kế nên có **một primary KPI rõ ràng** cho phép tính chính. Có thể theo dõi thêm:

- **Guardrail:** tỷ lệ lỗi thanh toán, khiếu nại, hoàn tiền, tốc độ tải hoặc churn.
- **KPI phụ:** số đơn, doanh thu, giữ chân 30 ngày.

Nếu muốn đưa ra **nhiều khẳng định xác nhận** ở mức lỗi gia đình (*family-wise error*) kiểm soát được, cần quy tắc **đa kiểm định** phù hợp. Ví dụ dùng Bonferroni cho **hai giả thuyết chính** với tổng alpha gia đình 5%, mỗi giả thuyết được kiểm tra hai phía ở alpha **2,5%**; điều này thường làm **n yêu cầu tăng** so với alpha 5% cho một KPI.

Guardrail còn có thể cần **kiểm định không kém hơn (*non-inferiority*)** hoặc ràng buộc ngưỡng riêng. “Guardrail có p-value >0,05” **không chứng minh guardrail an toàn**.

### 12.2. Ba biến thể A/B/C?

Với A, B, C, có thể quan tâm B−A, C−A, hoặc cả B−C. Tập so sánh phải được **chốt trước**, và alpha/power phân bổ cho những kết luận đó. Không dùng công thức hai nhóm tính cho một cặp rồi coi tổng số 3 nhóm đã đủ power cho mọi cặp và mọi phân khúc.

Nếu phân bổ ba nhóm bằng nhau, mỗi nhóm nhận ít traffic hơn so với 50:50 A/B ở cùng tổng traffic, nên thời gian hoặc tổng n có thể thay đổi.

### 12.3. Dừng sớm khi nhìn p-value hằng ngày

Chạy một kiểm định hai phía alpha 5% **mỗi ngày**, rồi dừng khi thấy p <0,05, không còn bảo đảm mức lỗi loại I 5% cho toàn bộ quá trình nếu không có thiết kế tuần tự. Đó là vấn đề **optional stopping/peeking**.

Trước khi bắt đầu cần chọn:

- **Fixed-horizon design:** chốt n, cửa sổ đo, quy tắc dừng từ đầu; các bảng theo dõi hằng ngày dùng để QA/guardrail, không dùng để liên tục ra quyết định khẳng định mà không điều chỉnh.
- **Group-sequential design:** định trước thời điểm đọc giữa kỳ và **alpha-spending/boundaries** tương ứng.
- **Always-valid / sequential methods:** dùng phương pháp kiểm định hoặc khoảng có hiệu lực tại thời điểm dừng linh hoạt theo điều kiện của nó.

**Không được lấy cỡ mẫu fixed-horizon rồi tùy ý dừng sớm khi p-value nhỏ** mà vẫn mô tả kết luận như đã kiểm soát alpha theo thiết kế cũ.

## 13. Kiểm tra power mô phỏng: xác minh công thức bằng chính phép kiểm định

Công thức ở mục 5 là **xấp xỉ**. Sau khi lên n, một thực hành tốt là **mô phỏng** nhiều lần thử nghiệm giả định, chạy **đúng quy tắc kiểm định dự định dùng**, và xem:

- Khi \(p_A=p_B=0{,}10\), tỷ lệ bác bỏ null có gần **alpha 5%** không?
- Khi \(p_A=0{,}10\), \(p_B=0{,}12\), tỷ lệ bác bỏ có gần **power 80%** không?
- Kết quả thay đổi thế nào nếu baseline thực là 8%, 15%, hoặc nếu có tỷ lệ thiếu khác nhau theo nhóm?
- Cỡ mẫu còn đủ khi tính **cụm, tương tác, nhiều phép thử hoặc quy tắc tuần tự** không?

Mô phỏng không tự chứng minh giả định đúng, nhưng giúp **phát hiện sai công thức, sai đơn vị MDE hoặc không khớp giữa tính power và kiểm định cuối cùng**.

### 13.1. Phân biệt power lý thuyết với kết quả của một lần A/B test

Power 80% là thuộc tính của **quy trình lặp lại** khi hiệu ứng thật bằng kịch bản MDE, không phải một con số được suy ra từ p-value của lần thử nghiệm đã chạy.

Một lần thử có thể ra p-value 0,03 hoặc 0,22; không nên dùng p-value đó để tính “observed post-hoc power” rồi giải thích như có thêm bằng chứng so với CI và ước lượng tác động. Sau thử nghiệm, ưu tiên báo **ước lượng chênh lệch, CI, n, mẫu số, guardrail và giới hạn**.

## 14. Python: tính cỡ mẫu và bảng kịch bản

Các đoạn mã dưới đây sử dụng **NumPy, pandas và SciPy**, tự chứa giả định của bài; người học có thể chạy lần lượt trong một phiên Python. Không cần dữ liệu cá nhân hoặc hệ thống bên ngoài.

### 14.1. Hàm tính n theo hai tỷ lệ

~~~python
import math
import numpy as np
import pandas as pd
from scipy.stats import norm

def plan_two_proportions(
    p_control,
    p_treatment,
    alpha=0.05,
    power=0.80,
    ratio=1.0,  # n_treatment / n_control
):
    if not (0 < p_control < 1 and 0 < p_treatment < 1):
        raise ValueError("Cac ty le phai nam trong (0,1)")
    if np.isclose(p_control, p_treatment):
        raise ValueError("MDE phai khac 0")
    if not (0 < alpha < 1 and 0.5 < power < 1):
        raise ValueError("Kiem tra alpha va power")
    if ratio <= 0:
        raise ValueError("Ty le phan bo phai duong")

    d = abs(p_treatment - p_control)
    p_bar = (p_control + ratio * p_treatment) / (1 + ratio)
    z_alpha = norm.ppf(1 - alpha / 2)  # Hai phia
    z_power = norm.ppf(power)

    se0_scaled = np.sqrt(
        p_bar * (1 - p_bar) * (1 + 1 / ratio)
    )
    se1_scaled = np.sqrt(
        p_control * (1 - p_control)
        + p_treatment * (1 - p_treatment) / ratio
    )
    n_control_raw = (
        (z_alpha * se0_scaled + z_power * se1_scaled) / d
    ) ** 2
    n_control = math.ceil(n_control_raw)
    n_treatment = math.ceil(ratio * n_control)
    return {
        "n_control_raw": n_control_raw,
        "n_control": n_control,
        "n_treatment": n_treatment,
        "n_total": n_control + n_treatment,
    }

base = plan_two_proportions(
    p_control=0.10,
    p_treatment=0.12,
    alpha=0.05,
    power=0.80,
    ratio=1,
)
assert 3840.84 < base["n_control_raw"] < 3840.86
assert base["n_control"] == 3841
assert base["n_treatment"] == 3841
assert base["n_total"] == 7682
print(base)
~~~

Chú ý `n_control_raw` chỉ là **giá trị giải gần đúng**, còn thiết kế thực tế cần **làm tròn lên theo đơn vị ngẫu nhiên hóa**. Với ratio khác 1, hàm dùng **công thức cho nhóm A trước**, sau đó lấy số B theo ratio và làm tròn, nên kết quả cũng có thể chênh một vài đơn vị so với phần mềm khác.

### 14.2. Kiểm tra bảng kịch bản

~~~python
scenarios = [
    ("Base",        0.10, 0.12, 0.05, 0.80),
    ("MDE 1 pp",    0.10, 0.11, 0.05, 0.80),
    ("MDE 3 pp",    0.10, 0.13, 0.05, 0.80),
    ("Baseline 5%", 0.05, 0.07, 0.05, 0.80),
    ("Baseline 20%",0.20, 0.22, 0.05, 0.80),
    ("Power 90%",   0.10, 0.12, 0.05, 0.90),
    ("Alpha 1%",    0.10, 0.12, 0.01, 0.80),
]

rows = []
for name, p0, p1, alpha, power in scenarios:
    result = plan_two_proportions(p0, p1, alpha, power)
    rows.append({
        "scenario": name,
        "baseline": p0,
        "mde_pp": (p1 - p0) * 100,
        "alpha": alpha,
        "power": power,
        "n_each": result["n_control"],
        "n_total": result["n_total"],
    })
scenario_table = pd.DataFrame(rows)

np.testing.assert_array_equal(
    scenario_table["n_each"].to_numpy(),
    [3841, 14751, 1774, 2213, 6510, 5142, 5716]
)
print(scenario_table.to_string(index=False))

unbalanced = plan_two_proportions(
    0.10, 0.12, ratio=2.0
)
assert unbalanced["n_control"] == 2911
assert unbalanced["n_treatment"] == 5822
assert unbalanced["n_total"] == 8733
print("2:1 allocation:", unbalanced)
~~~

Ở đây `mde_pp` là **điểm phần trăm**, không phải phần trăm tương đối. Nếu lưu MDE dưới dạng 2 (nghĩa là 2 điểm phần trăm) rồi truyền thẳng vào tham số xác suất trong hàm, giá trị sẽ sai miền.

### 14.3. Dự phòng thiếu kết quả và lịch chạy

~~~python
import math

n_per_arm_valid = base["n_control"]  # 3841
missing_fraction = 0.10
new_eligible_users_per_day = 400
fraction_each_arm = 0.50
conversion_window_days = 7

n_per_arm_planned = math.ceil(
    n_per_arm_valid / (1 - missing_fraction)
)
total_planned = 2 * n_per_arm_planned
expected_users_per_arm_day = (
    new_eligible_users_per_day * fraction_each_arm
)
assignment_days = math.ceil(
    n_per_arm_planned / expected_users_per_arm_day
)
earliest_full_readout_days = (
    assignment_days + conversion_window_days
)

assert n_per_arm_planned == 4268
assert total_planned == 8536
assert assignment_days == 22
assert earliest_full_readout_days == 29

print({
    "target_valid_each": n_per_arm_valid,
    "planned_randomized_each": n_per_arm_planned,
    "assignment_days_estimate": assignment_days,
    "readout_after_days_minimum": earliest_full_readout_days,
})
~~~

**Điều kiện:** đây chỉ là mô hình capacity với lượng người mới 400/ngày và tỷ lệ thiếu 10% **không phụ thuộc biến thể/kết quả**. Nếu thiếu sau randomization có cơ chế khác nhau, cần **thiết kế và phân tích missingness**, không chỉ nâng số phân bổ rồi bỏ người thiếu.

## 15. Python: kiểm tra power và lỗi loại I bằng mô phỏng

Đoạn mã dưới minh họa **kiểm định z hai tỷ lệ với phương sai gộp dưới null** ở mức \(\alpha=5\%\), đồng nhất với tinh thần công thức cỡ mẫu chính. Mỗi lần mô phỏng có hai nhóm Bernoulli độc lập; người dùng trong mô hình không chia sẻ cụm hay lịch sử giao thoa.

~~~python
import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(2026)
B = 20_000
n_a = n_b = 3841
alpha = 0.05

def two_prop_z_pvalue(count_a, count_b, n_a, n_b):
    pa = count_a / n_a
    pb = count_b / n_b
    pooled = (count_a + count_b) / (n_a + n_b)
    se_null = np.sqrt(
        pooled * (1 - pooled) * (1 / n_a + 1 / n_b)
    )
    # Giả định se_null > 0: thỏa gần như chắc chắn ở n lớn, p~10%.
    z = (pb - pa) / se_null
    return 2 * norm.sf(np.abs(z))

# Khi thật sự không có hiệu ứng: 10% vs 10%.
null_a = rng.binomial(n_a, 0.10, size=B)
null_b = rng.binomial(n_b, 0.10, size=B)
null_p = two_prop_z_pvalue(null_a, null_b, n_a, n_b)
empirical_type1 = np.mean(null_p < alpha)

# Khi hiệu ứng thật đúng MDE: 10% vs 12%.
alt_a = rng.binomial(n_a, 0.10, size=B)
alt_b = rng.binomial(n_b, 0.12, size=B)
alt_p = two_prop_z_pvalue(alt_a, alt_b, n_a, n_b)
empirical_power = np.mean(alt_p < alpha)

print("Estimated type-I error:", round(empirical_type1, 3))
print("Estimated power at +2pp:", round(empirical_power, 3))
~~~

Với 20.000 lần mô phỏng, các kết quả dự kiến **gần 0,05 và 0,80**, nhưng không nhất thiết bằng chính xác các giá trị lý thuyết do biến thiên Monte Carlo, số đếm rời rạc và cách xấp xỉ. Nếu thử nghiệm cuối cùng dùng **kiểm định khác** hoặc có **cụm/tuần tự**, mô phỏng cũng phải thay theo thiết kế đó.

## 16. Kiểm tra SRM, chất lượng đo và quy tắc dừng trước khi đọc tác động

Trong A/B thực tế, **mẫu đủ lớn không đồng nghĩa dữ liệu đã đáng tin**. Một checklist QA nên có:

| Kiểm tra | Câu hỏi | Nếu thất bại |
| --- | --- | --- |
| **Đúng đơn vị** | Cùng người có bị randomize lại hoặc xuất hiện hai phiên bản không? | Cần sửa assignment/grain trước khi kết luận. |
| **SRM** | Phân bổ quan sát có lệch đáng ngờ khỏi tỷ lệ kỳ vọng không? | Điều tra bot, bucket, eligibility, tracking, routing. |
| **Độ bao phủ** | Từng nhóm có theo dõi đủ 7 ngày không? | Chốt cohort trưởng thành; kiểm tra missingness khác nhau. |
| **Định nghĩa KPI** | “Có chuyển đổi” đo cùng logic, cửa sổ và timezone? | Đối soát event và metric contract. |
| **Phụ thuộc** | Randomize user nhưng phân tích session? | Đưa về người dùng hoặc dùng SE theo cụm. |
| **Balance trước can thiệp** | Các biến nền quan trọng có quá lệch không? | Kiểm tra randomization, tránh điều chỉnh sau khi nhìn effect. |
| **Interference** | Người A có bị người B ảnh hưởng qua mạng xã hội/đội không? | Cần thiết kế cụm hoặc xác định lại estimand. |
| **N và thời điểm** | Đã đạt số **người dùng hợp lệ mỗi nhóm** và cửa sổ hoàn tất chưa? | Không dừng/chốt chỉ vì p-value đẹp. |
| **Guardrail** | Có tăng lỗi, hoàn tiền hoặc khiếu nại không? | Ra quyết định theo quy tắc bảo vệ đã định. |

### 16.1. SRM không phải kiểm định hiệu quả của tính năng

Nếu dự kiến 50:50 nhưng quan sát 4.500 người ở A và 3.500 người ở B trên 8.000 người, có thể kiểm tra SRM bằng **chi-square goodness-of-fit** dưới phân bổ ngẫu nhiên hợp lệ:

\[
\chi^2
=\frac{(4500-4000)^2}{4000}
+\frac{(3500-4000)^2}{4000}
=\boxed{125}.
\]

Đây là lệch rất lớn so với tỷ lệ kỳ vọng 4.000/4.000 và cần **điều tra hệ thống**. SRM có thể do lọc chỉ một nhóm, phân bổ sai, tracking lỗi hoặc thay đổi eligibility. Nó **không chứng minh biến thể B tốt hay xấu**. Một p-value SRM nhỏ là **tín hiệu chất lượng thử nghiệm**, không phải p-value của KPI chuyển đổi.

### 16.2. Một số quy tắc nên khóa trước khi chạy

1. **Primary KPI và mẫu số:** chuyển đổi ≥1 lần trong 7 ngày trên người dùng đủ điều kiện được randomize.
2. **Tập phân tích:** định nghĩa ITT và cách xử lý dữ liệu thiếu, tài khoản bị khóa, bot, lỗi ghi nhận.
3. **MDE và alpha/power:** baseline 10%, MDE +2 điểm phần trăm, hai phía alpha 5%, power 80%.
4. **Phân bổ và n:** 50:50, mục tiêu 3.841 kết quả hợp lệ mỗi nhóm, dự trù traffic có ghi rõ giả định.
5. **Thời hạn:** đủ cửa sổ 7 ngày cho cohort cuối, thêm thời gian cho QA/ETL.
6. **Phương pháp kiểm định/CI:** công thức hoặc phần mềm, xử lý cụm/multiple testing nếu có.
7. **Quy tắc dừng:** fixed horizon hoặc thiết kế tuần tự thực sự; điều kiện khẩn cấp vì an toàn sản phẩm tách khỏi “đã có p nhỏ”.
8. **Quy tắc quyết định:** không chỉ dựa p-value; còn độ lớn tác động, CI, guardrail và mức giá trị kinh doanh.

## 17. Bản ghi kế hoạch A/B test ngắn có thể dùng thực tế

| Trường | Cách ghi theo tình huống học tập |
| --- | --- |
| **Mục tiêu** | Xác định liệu giao diện B làm thay đổi tỷ lệ có ít nhất một đơn thành công trong 7 ngày. |
| **Đối tượng** | Người dùng duy nhất, đủ điều kiện vào bước đặt hàng; phân bổ lần đầu. |
| **Estimand** | Chênh tỷ lệ chuyển đổi B − A theo phân bổ. |
| **Baseline dự kiến** | 10% từ dữ liệu lịch sử tương đương; cần kiểm chứng độ ổn định. |
| **MDE lập kế hoạch** | +2 điểm phần trăm, tức từ 10% lên 12% (+20% tương đối). |
| **Giả thuyết kiểm định** | Hai phía \(H_0:p_B=p_A\), \(\alpha=0,05\). |
| **Power mục tiêu** | 80% nếu hiệu ứng thật đúng +2 điểm phần trăm và các giả định phù hợp. |
| **Phân bổ** | 50% A, 50% B theo `user_id` ổn định. |
| **Cỡ mẫu** | **3.841 người hợp lệ/nhóm; 7.682 tổng**, theo công thức chuẩn xấp xỉ. |
| **Dự phòng minh họa** | Nếu 10% không đánh giá được **không thiên lệch**, dự trù 4.268/nhóm. |
| **Traffic** | Giả sử 400 người đủ điều kiện mới/ngày, ≈22 ngày phân bổ khi dự phòng. |
| **Readout** | Tối thiểu thêm 7 ngày cho cohort cuối, kiểm tra tracking và SRM. |
| **Guardrail** | Lỗi thanh toán, hoàn tiền, thời gian tải, khiếu nại. |
| **Điều kiện suy luận** | Kiểm tra assignment, missingness, cụm, mùa vụ và KPI trước khi đọc hiệu quả. |

### 17.1. Một đoạn giải thích cho người ra quyết định

> Với tỷ lệ chuyển đổi nền giả định **10%**, nếu muốn thử nghiệm có **80% power** để phát hiện mức tăng **+2 điểm phần trăm** (lên 12%, tương đương **+20% tương đối**) bằng kiểm định hai phía **alpha 5%**, cần khoảng **3.841 người dùng có kết quả hợp lệ mỗi nhóm**. Với 400 người dùng mới đủ điều kiện mỗi ngày và dự phòng minh họa 10% dữ liệu không đánh giá được, cần khoảng **22 ngày phân bổ**, cộng thêm tối thiểu **7 ngày** cho cửa sổ chuyển đổi của cohort cuối và thời gian đối soát. Đây là mục tiêu thu thập **theo giả định**, không bảo đảm hiệu ứng thực bằng +2 điểm phần trăm. Khi kết thúc, quyết định triển khai cần dựa trên **ước lượng tác động, khoảng bất định, chất lượng randomization, guardrail và hiệu quả kinh doanh**, không chỉ vào p-value.

## 18. Những sai lầm thường gặp

1. **“MDE là mức tăng chắc chắn sau khi đủ n.”** Sai: MDE là hiệu ứng dùng **thiết kế power**, không phải lời hứa về tác động.
2. **“Từ 10% lên 12% nghĩa là tăng 2% tương đối.”** Sai: đó là **+2 điểm phần trăm** hoặc **+20% tương đối**.
3. **“Tôi đã có 7.682 session nên đủ 7.682 người.”** Sai nếu một người có nhiều session; đơn vị đã định là người.
4. **“Power 80% nghĩa là 80% xác suất \(H_1\) đúng.”** Sai: power là xác suất bác bỏ \(H_0\) khi một hiệu ứng cụ thể đúng dưới mô hình.
5. **“Không phát hiện khác biệt nghĩa là hai phiên bản tương đương.”** Sai: cần phân biệt thiếu power với kiểm định tương đương/non-inferiority được thiết kế riêng.
6. **“Baseline không quan trọng vì chỉ cần MDE.”** Sai: phương sai Bernoulli phụ thuộc baseline và tỷ lệ giả định ở B.
7. **“Chia traffic 80:20 vẫn dùng cùng n tổng của 50:50.”** Sai: phân bổ khác thay đổi SE, power và n.
8. **“Mọi số liệu thiếu có thể bỏ rồi bù thêm user.”** Sai nếu missingness liên quan biến thể hoặc kết quả; ITT có thể bị phá vỡ.
9. **“Đủ n vào ngày 22 thì có thể đọc ngay chuyển đổi 7 ngày.”** Sai: cohort cuối cần trưởng thành và dữ liệu cần được chốt.
10. **“Chỉ cần p-value <0,05 ở bất kỳ ngày nào là dừng.”** Sai dưới fixed-horizon nếu không có điều chỉnh tuần tự.
11. **“Thử ba biến thể chỉ cần n của hai biến thể.”** Sai nếu có nhiều cặp so sánh/giả thuyết và traffic bị chia nhỏ.
12. **“P-value guardrail >0,05 chứng minh không có hại.”** Sai: cần thiết kế ngưỡng an toàn và độ nhạy phù hợp.
13. **“Randomize theo cửa hàng nhưng tính mỗi khách là độc lập.”** Sai khi có tương quan trong cụm.
14. **“Mô phỏng cho power 80% chứng minh dữ liệu thực sẽ đúng như giả định.”** Sai: mô phỏng chỉ kiểm tra **mô hình thiết kế đã nhập**.
15. **“Nếu đạt ý nghĩa thống kê thì chắc chắn vượt ngưỡng hòa vốn.”** Sai: kiểm định khác 0 và kiểm định vượt mức hữu ích là **hai câu hỏi khác nhau**.

## 19. Bài tập vận dụng

Dùng **kịch bản gốc** \(p_0=10\%, p_1=12\%, \alpha=5\%\) hai phía, power 80%, phân bổ 50:50, trừ khi đề ghi khác. Tự giải trước rồi xem phần tự đối chiếu.

1. KPI “có ít nhất một đơn trong 7 ngày” là **nhị phân** hay count? Một người tạo 4 đơn được tính thế nào?
2. Từ baseline 10% và MDE **20% tương đối**, tính MDE theo **điểm phần trăm** và \(p_1\).
3. Nếu một người nói “MDE +2% tương đối” trên baseline 10%, \(p_1\) bằng bao nhiêu? Vì sao không được thay bằng 12%?
4. Giải thích ý nghĩa **alpha 5% hai phía, beta 20%, power 80%** trong kế hoạch kiểm định.
5. Viết công thức xấp xỉ cỡ mẫu cho hai tỷ lệ bằng nhóm; tính \(\bar p\), hai thành phần phương sai và n mỗi nhóm.
6. Cỡ mẫu gốc là **3.841/nhóm**. Tổng người dùng cần là bao nhiêu? Vì sao đây là số **người có kết quả hợp lệ**, không phải số lượt xem trang?
7. Khi MDE chỉ còn **+1 điểm phần trăm**, cỡ mẫu mỗi nhóm tăng lên bao nhiêu theo công thức? So với kịch bản gốc tăng xấp xỉ bao nhiêu lần?
8. Giữ MDE +2 điểm phần trăm nhưng baseline đổi thành 20%, tỷ lệ B dự kiến phải là bao nhiêu và n mỗi nhóm khoảng bao nhiêu?
9. Nếu tăng power lên 90% hoặc giảm alpha xuống 1% hai phía, cỡ mẫu thay đổi ra sao?
10. Với traffic **400 người đủ điều kiện mới/ngày**, chia 50:50, không thiếu dữ liệu, cần khoảng bao nhiêu ngày phân bổ để đạt 3.841/nhóm?
11. Nếu dự phòng 10% không có kết quả đánh giá được, tính số người cần phân bổ mỗi nhóm và số ngày lý thuyết. Vì sao không thể tự bỏ người thiếu sau randomization?
12. KPI có cửa sổ chuyển đổi 7 ngày. Nếu phân bổ kết thúc sau 22 ngày, sớm nhất khi nào cohort cuối hoàn chỉnh? Những công việc gì còn cần trước readout?
13. Nếu phân bổ B:A = 2:1, cỡ mẫu theo công thức xấp xỉ trong bài là bao nhiêu ở mỗi nhóm và tổng?
14. Thử nghiệm theo cụm 20 người, ICC giả định 0,05. Tính design effect và số người/cụm cần dự trù sơ bộ mỗi nhóm so với 3.841 người độc lập.
15. Một thử nghiệm có A=4.500, B=3.500 dù dự kiến 4.000/4.000. SRM chi-square trong bài là bao nhiêu? Điều đó nói gì và **không** nói gì?
16. Khi quan sát được chênh **+2 điểm phần trăm** và CI xấp xỉ **[+0,6; +3,4] điểm phần trăm**, có đủ bằng chứng cho tuyên bố “đã chắc chắn vượt mức hòa vốn +2 điểm phần trăm” không?
17. Vì sao lặp kiểm định mỗi ngày và dừng khi p <0,05 có thể làm lỗi loại I vượt mức đã lên kế hoạch? Nêu một phương án đúng.
18. Viết một đoạn kế hoạch ngắn nêu **baseline, MDE, alpha, power, n, traffic, cửa sổ đo và điều kiện dừng**, kèm một giới hạn quan trọng.

### Tự đối chiếu

1. **Nhị phân theo người dùng**: 4 đơn vẫn tính \(Y=1\), không tính 4 chuyển đổi cho KPI này.
2. MDE \(=0{,}10\times0{,}20=0{,}02\) = **+2 điểm phần trăm**, nên \(p_1=0{,}12=12\%\).
3. MDE 2% tương đối \(=0{,}10\times0{,}02=0{,}002\) = **+0,2 điểm phần trăm**; \(p_1=10{,}2\%\), không phải 12%.
4. Alpha 5% là mức lỗi loại I danh nghĩa khi \(H_0\) đúng và thiết kế/kiểm định hợp lệ; beta 20% là xác suất không bác bỏ \(H_0\) khi hiệu ứng thật đúng +2 điểm phần trăm theo giả định, nên power 80%.
5. \(\bar p=0{,}11\); \(\sqrt{2\bar p(1-\bar p)}=\sqrt{0{,}1958}\approx0{,}4425\); \(\sqrt{0{,}1(0{,}9)+0{,}12(0{,}88)}=\sqrt{0{,}1956}\approx0{,}4423\). Thay \(z_{0,975}\approx1{,}960\), \(z_{0,80}\approx0{,}842\) cho \(n\approx3840{,}85\), làm tròn **3.841/nhóm**.
6. Tổng **7.682 người dùng hợp lệ**; nhiều lượt của cùng người không tạo thêm đơn vị ngẫu nhiên hóa độc lập.
7. **14.751 người/nhóm** với MDE +1 điểm phần trăm, gần **3,84 lần** mức gốc; n biến thiên gần nghịch đảo bình phương MDE trong điều kiện tương tự.
8. \(p_1=22\%\); cần khoảng **6.510 người/nhóm** theo công thức.
9. Power **90% → 5.142/nhóm**; alpha **1% hai phía → 5.716/nhóm** (giữ các đầu vào khác).
10. Mỗi nhóm kỳ vọng **200 người/ngày**, nên \(\lceil3841/200\rceil=\mathbf{20}\) ngày phân bổ lý thuyết.
11. \(\lceil3841/0{,}90\rceil=\mathbf{4268}\) mỗi nhóm, tổng **8.536 người**, cần \(\lceil8536/400\rceil=\mathbf{22}\) ngày. Nếu missing sau randomization liên quan phiên bản/kết quả, loại người làm hỏng tính so sánh ITT.
12. Cần tối thiểu **thêm 7 ngày theo dõi cohort cuối** sau 22 ngày phân bổ, xấp xỉ **29 ngày từ khi bắt đầu** nếu liên tục và đều; sau đó còn ETL, QA, kiểm tra eligibility, SRM, guardrail và khóa dữ liệu.
13. Theo công thức phân bổ B:A=2:1: **2.911 đối chứng**, **5.822 thử nghiệm**, tổng **8.733 người**.
14. \(DE=1+(20-1)\times0{,}05=\mathbf{1,95}\); khoảng \(3841\times1,95\approx7490\) người/nhóm, tương đương **ít nhất 375 cụm/nhóm** nếu đúng 20 người/cụm. Đây chỉ là xấp xỉ; thiết kế cụm thật cần xét số cụm và phân phối kích thước.
15. \(\chi^2= (4500-4000)^2/4000+(3500-4000)^2/4000=\mathbf{125}\). Là tín hiệu lệch tỷ lệ phân bổ đáng điều tra, **không phải** bằng chứng về KPI hoặc hiệu quả của B.
16. **Không**. CI **không chứa 0** nhưng vẫn chứa các mức tăng nhỏ hơn +2 điểm phần trăm; chưa chứng minh tác động vượt ngưỡng hòa vốn theo tiêu chuẩn CI được nêu.
17. Kiểm tra lặp rồi dừng tùy p-value làm thay đổi quy tắc kiểm định, có thể tăng xác suất lỗi loại I; dùng **fixed horizon đã chốt** hoặc một thiết kế **group-sequential/always-valid** có kiểm soát mức lỗi thích hợp.
18. Ví dụ: “Thử nghiệm giao diện B trên người dùng đủ điều kiện với KPI có ít nhất một đơn trong 7 ngày. Giả định baseline 10%, MDE +2 điểm phần trăm (12%), kiểm định hai phía alpha 5%, power 80%; tính cần **3.841 kết quả hợp lệ mỗi nhóm**. Nếu 400 người dùng mới/ngày và dự phòng minh họa 10% thiếu độc lập với kết quả, lập lịch **22 ngày phân bổ và thêm tối thiểu 7 ngày** trước readout, chốt kiểm định, SRM, guardrail và điều kiện dừng từ đầu. Kết quả có ý nghĩa thống kê không tự bảo đảm lợi ích ròng vượt ngưỡng kinh doanh, và dữ liệu thiếu sau ngẫu nhiên hóa phải được xử lý theo quy tắc phân tích đã định.”

## Ghi nhớ

**Tính cỡ mẫu A/B test là bài toán nối mục tiêu kinh doanh với khả năng thống kê và năng lực thu thập dữ liệu.** Bắt đầu từ **KPI/đơn vị ngẫu nhiên hóa**, baseline, **MDE rõ điểm phần trăm hay % tương đối**, alpha, power, tỷ lệ phân bổ và cửa sổ đo; sau đó tính **người dùng hợp lệ mỗi nhóm**, chuyển sang traffic và thời gian trưởng thành kết quả. MDE **không phải lợi ích được bảo đảm**, power **không phải xác suất giả thuyết đúng**, và một kiểm định khác 0 **không chứng minh đạt ngưỡng hòa vốn**. Thiết kế tốt còn phải kiểm tra **SRM, missingness, cụm, nhiều KPI, guardrail và quy tắc dừng**. Những giới hạn đó cần được trình bày cùng con số cỡ mẫu để quyết định triển khai dựa trên bằng chứng thay vì một kết quả p-value đơn lẻ.
