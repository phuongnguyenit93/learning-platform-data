# Phân tích độ nhạy trước khi đề xuất tăng giá hoặc thay đổi ưu đãi

Doanh nghiệp muốn tăng giá gói dịch vụ thêm 10% hoặc giảm mức ưu đãi từ 10% còn 5%. Một phân tích đơn giản có thể nói: “Giá cao hơn 10%, doanh thu trên mỗi đơn tăng, vậy lợi nhuận sẽ tăng”. Kết luận đó **chưa đủ căn cứ**. Khi giá thay đổi, **số khách mua, tỷ lệ chuyển đổi, tỷ lệ hoàn tiền, chi phí phục vụ, tỷ lệ dùng ưu đãi và hành vi quay lại** đều có thể thay đổi. Phương án làm lợi nhuận tăng trong giả định nhu cầu ít nhạy giá có thể **làm lợi nhuận giảm** khi nhu cầu co giãn mạnh hoặc hoàn tiền tăng.

Trong chương **Lợi nhuận và hiệu quả đơn vị** của module **DATA_ANALYTICS**, bài học này hướng dẫn chuyển quyết định định giá thành một **phân tích độ nhạy có thể kiểm chứng**: định nghĩa đóng góp kinh tế trên một đơn → tính trạng thái gốc → mô phỏng thay đổi giá niêm yết hoặc ưu đãi → thay đổi các giả định đồng thời → tìm ngưỡng hòa vốn và kịch bản xấu → xem xét độ bất định → thiết kế thử nghiệm → chỉ đưa khuyến nghị với điều kiện và guardrail rõ. Python/pandas và SQL được dùng như công cụ phân tích; điều cần học là **tư duy nhân quả và tài chính** đằng sau những phép tính.

Ví dụ xuyên suốt là **một gói dịch vụ S giả định** được bán theo giao dịch, có giá niêm yết **500.000 VND**, ưu đãi đều **10%** nên khách trả **450.000 VND/đơn**; dự kiến **2.000 đơn trước hoàn tiền mỗi tháng**. Tỷ lệ hoàn toàn bộ **5%**, phí xử lý bằng **2% doanh thu giữ lại**, chi phí biến đổi **270.000 VND/đơn trước hoàn**, và chi phí cố định trong kỳ **180 triệu VND**. Các giả định mô tả **một mô hình dạy học**, không phải dữ liệu thực của bất kỳ công ty nào. Trong thực tế, việc chi phí hoàn trả, VAT, trợ giá từ bên thứ ba và giá theo nhóm khách được xử lý thế nào cần căn cứ vào hợp đồng, chính sách và dữ liệu đã đối soát.

> **Nguyên tắc ra quyết định:** kết quả độ nhạy cho biết **điều gì xảy ra nếu giả định đúng**, không tự chứng minh tăng giá sẽ gây ra mức giảm đơn hàng dự báo. Muốn biết tác động nhân quả, phải có dữ liệu đủ tin cậy hoặc thử nghiệm định giá được thiết kế hợp lệ, với điều kiện triển khai, quyền lợi khách hàng và quy định áp dụng được xem xét.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá niêm yết, giá thực trả sau ưu đãi, doanh thu ghi nhận, tiền thu, contribution margin và lợi nhuận hoạt động**.
2. Viết mô hình **lợi nhuận trên đơn và tổng kỳ**, chỉ rõ số lượng, hoàn tiền, phí thanh toán, chi phí biến đổi và chi phí cố định.
3. Tính trạng thái gốc của một sản phẩm theo dữ liệu giả định, kiểm tra từng thành phần và đơn vị.
4. Giải thích **độ co giãn của nhu cầu theo giá** và vì sao tác động doanh số phải tính trên **giá thực trả**, không chỉ giá niêm yết.
5. Mô phỏng ba thay đổi: **tăng giá niêm yết 10%**, **giảm ưu đãi từ 10% xuống 5%**, và **bỏ ưu đãi**.
6. Tính **chênh lệch lợi nhuận tuyệt đối và tương đối** khi lượng mua dự kiến thay đổi.
7. Dựng **độ nhạy một chiều** theo độ co giãn và **hai chiều** theo độ co giãn × hoàn tiền.
8. Tìm **số đơn tối thiểu, tỷ lệ sụt giảm đơn tối đa và ngưỡng co giãn hòa vốn** cho một thay đổi giá.
9. Phân biệt **độ nhạy kịch bản** với **khoảng tin cậy thống kê** và với **rủi ro mô hình**.
10. Xác định những giả định có thể thay đổi đồng thời, làm thất bại việc thay đổi một biến trong khi cố định các biến khác.
11. Hiểu tác động của **chi phí không được thu hồi ở đơn bị hoàn**, phí xử lý và việc phân bổ chi phí cố định.
12. Kiểm tra tính khả thi khi **giới hạn công suất, tồn kho, ngân sách marketing, hành vi mua lại và mix phân khúc** khác nhau.
13. Dùng **pandas/NumPy** sinh bảng kịch bản và xác minh các ngưỡng; dùng **SQL** tính contribution trên giao dịch đã chuẩn hóa.
14. Thiết kế phép thử giá/ưu đãi với **đơn vị randomization, outcome, guardrail, maturity và kiểm tra ngoại suy**.
15. Viết khuyến nghị kinh doanh có **điều kiện chấp nhận, ngưỡng dừng và bằng chứng còn thiếu**, thay vì chỉ chọn kịch bản có điểm dự báo cao nhất.

## 2. Cần tối ưu chỉ số nào?

Một quyết định giá có thể làm những chỉ số này đổi theo hướng khác nhau:

| Chỉ số | Công thức/diễn giải | Câu hỏi |
| --- | --- | --- |
| **List price** | Giá công bố trước ưu đãi | Đang thay đổi giá niêm yết bao nhiêu? |
| **Net paid price** | Giá khách thực chịu sau chiết khấu đủ điều kiện | Khách thực sự thấy giá thay đổi bao nhiêu? |
| **Gross booked sales** | Số đơn đặt × giá thực trả trước hoàn | Có bao nhiêu giá trị giao dịch ban đầu? |
| **Retained revenue** | Doanh thu giữ lại sau hoàn tiền/đảo doanh thu theo policy | Thực sự còn bao nhiêu doanh thu? |
| **Variable contribution** | Retained revenue − biến phí và phí gắn với giao dịch | Mỗi đơn đóng góp bao nhiêu sau biến phí? |
| **Operating profit (mô hình)** | Tổng contribution − chi phí cố định liên quan | Kết quả kỳ sau chi phí cố định là gì? |
| **Revenue per eligible visitor** | Doanh thu thuần / toàn bộ khách đủ điều kiện | Giá thay đổi tác động chuyển đổi thế nào? |
| **Incremental contribution per assigned user** | Chênh contribution/khách được phân ngẫu nhiên | Phương án có gây tăng giá trị kinh tế không? |

Đề xuất “tăng giá để tăng **doanh thu**” khác với “tăng giá để tăng **lợi nhuận**”; đề xuất “giảm coupon để tiết kiệm khuyến mại” cũng không đầy đủ nếu **mất khách mua lại**. Bài này lấy **contribution sau biến phí** và **operating profit của cùng kỳ** làm outcome chính trong mô hình; các chỉ số dài hạn vẫn là guardrail.

## 3. Khóa hợp đồng dữ liệu trước khi tính

| Thành phần | Quy ước fixture |
| --- | --- |
| Sản phẩm | Gói dịch vụ **S**, một đơn tương ứng một đơn vị dịch vụ có cấu trúc chi phí đồng nhất trong mô hình. |
| Kỳ | Một tháng kinh doanh giả định; tất cả phương án có **cùng độ dài kỳ, nguồn lực và ngân sách cố định**. |
| Giá niêm yết \(P_L\) | **500.000 VND/đơn** ở hiện trạng. |
| Ưu đãi áp dụng \(d\) | **10%** trên giá niêm yết, tất cả đơn đủ điều kiện và đều dùng; không có coupon cap/stacking. |
| Giá thực trả \(p=P_L(1-d)\) | **450.000 VND/đơn** ở hiện trạng. |
| Số đơn \(Q_0\) | **2.000 đơn đặt trước hoàn**, tính theo kỳ; không phải số khách duy nhất. |
| Tỷ lệ hoàn toàn bộ \(r\) | **5% số đơn**, mỗi đơn hoàn toàn bộ giá thực trả; trong kỳ mẫu đã trưởng thành đủ để đo. |
| Phí xử lý \(f\) | **2% trên doanh thu giữ lại sau hoàn**, không thu trên doanh thu đã hoàn. Đây là giả định giản lược. |
| Biến phí \(v\) | **270.000 VND trên mỗi đơn đã tạo, kể cả đơn bị hoàn**, không thu hồi được. |
| Chi phí cố định \(F\) | **180.000.000 VND/kỳ**, gồm chi phí hoạt động và ngân sách marketing giả định không thay đổi giữa kịch bản. |
| Thuế/đơn vị | VND, **không VAT, không phí giao hàng**, không thay đổi tỷ giá; số lợi nhuận chỉ theo chi phí nêu trong mô hình. |
| Độ co giãn \(\varepsilon\) | Dải **−0,5 tới −3,5**, điểm minh họa **−1,5**; giả định kịch bản **chưa được ước lượng thực nghiệm**. |
| Ngày dữ liệu | Kết quả hoàn tiền/đơn đủ trưởng thành theo một SLA cố định; nếu chưa, báo `PROVISIONAL`. |

**Điểm rất quan trọng:** biến phí \(v=270.000\) được giả định phát sinh **trên mọi đơn trước hoàn**, kể cả đơn đã refund. Nếu thực tế nhiều chi phí được thu hồi khi khách trả lại, cần đổi công thức, không sử dụng máy móc kết luận của bài. Cũng tương tự, nhiều payment gateway **không hoàn phí giao dịch**; ở đây phí được tính chỉ trên phần doanh thu giữ lại để giữ mô hình minh bạch.

## 4. Mô hình unit economics của một đơn kỳ vọng

Đặt:

- \(Q\): số đơn tạo trước hoàn trong tháng.
- \(p\): giá khách phải trả sau ưu đãi.
- \(r\): xác suất hoàn **toàn bộ** một đơn.
- \(f\): tỷ lệ phí xử lý trên doanh thu **giữ lại**.
- \(v\): chi phí biến đổi **trên mọi đơn phát sinh**, kể cả hoàn.
- \(F\): chi phí cố định của tháng.

Khi tỷ lệ hoàn và giá đồng nhất giữa các đơn, **doanh thu kỳ vọng được giữ lại trên một đơn đặt**:

\[
\mathrm{RetainedRevenuePerOrder}=p(1-r).
\]

**Phí xử lý kỳ vọng** trên mỗi đơn:

\[
\mathrm{FeePerOrder}=fp(1-r).
\]

**Contribution kỳ vọng** trên mỗi đơn đặt:

\[
\boxed{u(p,r,v)=p(1-r)(1-f)-v.}
\]

Tổng contribution và lợi nhuận hoạt động mô hình:

\[
\boxed{C=Q\,u(p,r,v),\qquad \Pi=Q\,u(p,r,v)-F.}
\]

### 4.1. Đơn bị hoàn đóng góp âm theo giả định

Nếu một đơn hoàn 100% và doanh nghiệp vẫn mất **270.000 VND biến phí**, contribution từ giao dịch đó trong mô hình là **−270.000 VND**. Đơn không hoàn có retained revenue \(p\), phí \(fp\), biến phí \(v\), nên contribution \(p(1-f)-v\).

Trung bình theo tỷ lệ hoàn:

\[
(1-r)[p(1-f)-v]+r[-v]
=p(1-r)(1-f)-v.
\]

Đây chính là công thức trên. Nếu refund chỉ một phần, có phí chargeback, tổn thất hàng hóa hay thu hồi hàng hoàn, hãy tạo các **nhóm outcome chi tiết** rồi tính trung bình có trọng số, thay vì gán mọi refund bằng 100%.

## 5. Tính trạng thái gốc: từ gross tới operating profit

Giá thực trả:

\[
p_0=500.000(1-10\%)=\boxed{450.000\text{ VND}}.
\]

Số đơn đặt trước hoàn \(Q_0=2.000\), tỷ lệ hoàn \(r_0=5\%\), phí \(f=2\%\).

| Thành phần | Phép tính | Kết quả |
| --- | --- | ---: |
| Gross booked sales trước hoàn | \(2.000\times450.000\) | **900.000.000 VND** |
| Số đơn hoàn kỳ vọng | \(2.000\times5\%\) | **100 đơn** |
| Giá trị hoàn toàn bộ kỳ vọng | \(100\times450.000\) | **45.000.000 VND** |
| Retained revenue kỳ vọng | \(900.000.000-45.000.000\) | **855.000.000 VND** |
| Phí xử lý | \(855.000.000\times2\%\) | **17.100.000 VND** |
| Biến phí | \(2.000\times270.000\) | **540.000.000 VND** |
| **Tổng contribution** | \(855.000.000-17.100.000-540.000.000\) | **297.900.000 VND** |
| Chi phí cố định | Giả định | **180.000.000 VND** |
| **Operating profit theo mô hình** | \(297.900.000-180.000.000\) | **117.900.000 VND** |

Contribution/đơn kỳ vọng:

\[
\begin{aligned}
u_0&=450.000(0{,}95)(0{,}98)-270.000\\
&=418.950-270.000\\
&=\boxed{148.950\text{ VND/đơn}}.
\end{aligned}
\]

Kiểm tra:

\[
2.000\times148.950
=\boxed{297.900.000},
\qquad
\Pi_0=\boxed{117.900.000}.
\]

Trong thực hành tài chính, **retained revenue** là doanh thu (theo basis giả định), còn **phí xử lý và biến phí** là chi phí, không tự trừ phí vào doanh thu sổ cái nếu chính sách kế toán ghi chúng vào expense.

## 6. Contribution margin và các mẫu số thường nhầm

**Contribution margin trên doanh thu giữ lại**:

\[
\mathrm{CMRatio}
=\frac{297.900.000}{855.000.000}
\approx\boxed{34{,}84\%}.
\]

**Contribution trên một đơn đặt trước hoàn**:

\[
\boxed{148.950\text{ VND/đơn}}.
\]

**Operating profit margin trên doanh thu giữ lại**:

\[
\frac{117.900.000}{855.000.000}
\approx\boxed{13{,}79\%}.
\]

Ba đại lượng **khác nhau**. Nếu một kênh có nhiều refund hơn, contribution/đơn đặt có thể thấp dù net selling price như nhau; nếu chia contribution/đơn **thành công sau hoàn**, mẫu số lại chỉ còn 1.900 đơn, làm giá trị có vẻ cao hơn mà không phản ánh chi phí 100 đơn hoàn bị mất.

### 6.1. Vì sao không phân bổ chi phí cố định vào từng đơn rồi coi là biến phí?

Với \(F=180\) triệu và \(Q_0=2.000\), phân bổ bình quân là **90.000 VND/đơn** ở hiện trạng. Nhưng khi đơn giảm còn khoảng 1.734, \(F\) giả định **không giảm**; suất phân bổ cố định/đơn sẽ tăng. Nếu lấy **90.000 VND/đơn** như một chi phí biến đổi bất biến trong mọi kịch bản rồi tiếp tục trừ \(F\), ta **đếm hai lần** chi phí cố định.

Trong quyết định ngắn hạn có cùng \(F\), so **chênh contribution** là đủ để biết chênh operating profit; nhưng vẫn phải kiểm tra liệu giá mới có cần thêm CS, marketing hay công suất làm **\(F\) thay đổi** hay không.

## 7. Độ co giãn theo giá: giả định nối giá với nhu cầu

Độ co giãn giá của nhu cầu trong mô hình liên tục:

\[
\varepsilon
=\frac{d\ln Q}{d\ln p}.
\]

Một mô hình kịch bản **độ co giãn không đổi**:

\[
\boxed{
Q(p;\varepsilon)
=Q_0\left(\frac{p}{p_0}\right)^{\varepsilon}.
}
\]

Nếu \(\varepsilon=-1{,}5\), khi giá thực trả tăng **10%**:

\[
Q_1=2.000(1{,}10)^{-1{,}5}
\approx\boxed{1.733{,}57\text{ đơn kỳ vọng}}.
\]

Số lượng là **kỳ vọng của mô hình**, nên có thể là số thập phân; đơn thực tế phải là số nguyên. Với kế hoạch vận hành, có thể làm tròn thành khoảng **1.734 đơn**, nhưng khi trình bày độ nhạy cần giữ số chưa làm tròn cho nhất quán.

### 7.1. Không suy độ co giãn chỉ từ tương quan giá và doanh số

Các giai đoạn giá cao cũng có thể trùng:

- Mùa mua sắm tăng/giảm.
- Thay đổi quảng cáo hoặc nguồn khách.
- Thay đổi chất lượng sản phẩm.
- Ra mắt tính năng hoặc đối thủ thay giá.
- Thiếu hàng/công suất.
- Khách nhiều lần được cùng một chương trình giảm giá.

Vì thế mô hình \(\varepsilon=-1{,}5\) trong bài **là giả định** để kiểm tra độ nhạy, **không phải hệ số ước lượng nhân quả**. Hồi quy doanh số theo giá quan sát chỉ có ý nghĩa dự báo hoặc nhân quả tùy thiết kế và giả định đã kiểm tra.

## 8. Phương án A: tăng giá niêm yết 10%, giữ ưu đãi 10%

Giá niêm yết thay đổi:

\[
P_{L,1}=500.000(1+10\%)=\boxed{550.000\text{ VND}}.
\]

Giá thực trả vì **vẫn giữ ưu đãi 10%**:

\[
p_1=550.000(1-10\%)
=\boxed{495.000\text{ VND}}.
\]

Tức **giá thực trả cũng tăng 10%** từ 450.000 lên 495.000 trong fixture; không được so 550.000 trực tiếp với 450.000 rồi gọi tăng **22,22%**.

### 8.1. Giữ refund, phí, biến phí và fixed cost không đổi

Khi \(r=5\%\), \(f=2\%\), \(v=270.000\):

\[
\begin{aligned}
u_1&=495.000(0{,}95)(0{,}98)-270.000\\
&=460.845-270.000\\
&=\boxed{190.845\text{ VND/đơn kỳ vọng}}.
\end{aligned}
\]

Với \(\varepsilon=-1{,}5\):

\[
Q_1\approx1.733{,}5683.
\]

\[
\begin{aligned}
C_1&=Q_1u_1
\approx\boxed{330{,}84\text{ triệu VND}},\\
\Pi_1&=C_1-180\text{ triệu}
\approx\boxed{150{,}84\text{ triệu VND}}.
\end{aligned}
\]

Chênh với hiện trạng:

\[
\Delta\Pi_A
=150{,}84285-117{,}90
\approx\boxed{+32{,}94\text{ triệu VND/tháng}}.
\]

**Kết luận có điều kiện:** phương án A **có thể** cải thiện operating profit khoảng 32,94 triệu nếu \(\varepsilon=-1{,}5\) và các giả định khác thực sự không đổi. Nó **không** chứng minh doanh nghiệp sẽ tăng lợi nhuận đúng số ấy sau triển khai.

## 9. Phương án B: giảm ưu đãi từ 10% xuống 5%

Giá niêm yết **giữ 500.000 VND**; mức giảm hạ từ 10% xuống 5%:

\[
p_B=500.000(1-5\%)
=\boxed{475.000\text{ VND}}.
\]

Độ tăng của giá **thực trả**, không phải giá niêm yết:

\[
\frac{475.000}{450.000}-1
=\boxed{5{,}56\%}\quad\text{(xấp xỉ)}.
\]

Với \(\varepsilon=-1{,}5\):

\[
Q_B
=2.000(475/450)^{-1{,}5}
\approx\boxed{1.844{,}20\text{ đơn}}.
\]

Contribution kỳ vọng trên một đơn:

\[
u_B=475.000(0{,}95)(0{,}98)-270.000
=\boxed{172.225\text{ VND}}.
\]

Tổng:

\[
\Pi_B=1.844{,}20\times172.225-180.000.000
\approx\boxed{137{,}62\text{ triệu VND}}.
\]

Chênh hiện trạng:

\[
\boxed{\Delta\Pi_B\approx+19{,}72\text{ triệu VND}}.
\]

Không gọi thay đổi này là **tăng giá niêm yết 5%**. Giá niêm yết không đổi; **giá thanh toán tăng do giảm ưu đãi**, nên cần đánh giá tính chấp nhận của khách, điều kiện áp dụng coupon và tác động truyền thông.

## 10. Phương án C: bỏ ưu đãi 10%

Giữ giá niêm yết 500.000 VND, bỏ ưu đãi:

\[
p_C=500.000,\qquad
\frac{500.000}{450.000}-1
=\boxed{11{,}11\%}.
\]

Với \(\varepsilon=-1{,}5\):

\[
Q_C=2.000(500/450)^{-1{,}5}
\approx\boxed{1.707{,}63}.
\]

\[
u_C=500.000(0{,}95)(0{,}98)-270.000
=\boxed{195.500\text{ VND/đơn}}.
\]

\[
\Pi_C=Q_C\times195.500-180.000.000
\approx\boxed{153{,}84\text{ triệu VND}}.
\]

\[
\boxed{\Delta\Pi_C\approx+35{,}94\text{ triệu VND}}.
\]

Tại **đúng bộ giả định điểm** của fixture, C có profit dự báo cao hơn A và B. **Không vì vậy mặc định khuyến nghị bỏ toàn bộ coupon**: khách nhận coupon có thể thuộc các nhóm có hành vi khác nhau, mức mất đơn thực có thể lớn hơn, giá cảm nhận/niềm tin có thể thay đổi và tác động mua lại dài hạn chưa được đo.

## 11. Bảng so ba phương án tại một bộ giả định

| Chỉ số | Hiện trạng | A: tăng list 10% | B: giảm promo 10→5% | C: bỏ promo |
| --- | ---: | ---: | ---: | ---: |
| Giá niêm yết, VND | **500.000** | **550.000** | **500.000** | **500.000** |
| Ưu đãi | **10%** | **10%** | **5%** | **0%** |
| **Giá thực trả, VND** | **450.000** | **495.000** | **475.000** | **500.000** |
| Độ tăng giá thực trả so gốc | **0%** | **+10%** | **+5,56%** | **+11,11%** |
| Q kỳ vọng, \(\varepsilon=-1{,}5\) | **2.000,00** | **1.733,57** | **1.844,20** | **1.707,63** |
| Unit contribution, VND | **148.950** | **190.845** | **172.225** | **195.500** |
| Total contribution, triệu VND | **297,90** | **330,84** | **317,62** | **333,84** |
| Operating profit, triệu VND | **117,90** | **150,84** | **137,62** | **153,84** |
| **Δ profit vs hiện trạng, triệu VND** | **0** | **+32,94** | **+19,72** | **+35,94** |

Các số Q/currency trong bảng được làm tròn **chỉ để đọc**; các công thức và ví dụ mã dùng giá trị chưa làm tròn để tính kết quả. Nếu ra kế hoạch ngân sách cho số đơn nguyên, hãy làm tròn **Q trước** rồi tính lại profit, ghi cách làm tròn.

## 12. Kiểm tra độ nhạy một chiều: độ co giãn không chắc chắn

Giữ các giả định \(r=5\%\), \(f=2\%\), \(v=270.000\), \(F=180\) triệu; chỉ thay **\(\varepsilon\)** đối với phương án A (giá thực trả **495.000**, tăng 10%).

| Giả định \(\varepsilon\) | Q dự báo | Operating profit A, triệu VND | Δ profit so gốc, triệu VND |
| ---: | ---: | ---: | ---: |
| **−0,5** — ít nhạy giá | **1.906,93** | **183,93** | **+66,03** |
| **−1,5** — điểm minh họa | **1.733,57** | **150,84** | **+32,94** |
| **−2,5** — khá nhạy giá | **1.575,97** | **120,77** | **+2,87** |
| **−3,5** — rất nhạy giá | **1.432,70** | **93,42** | **−24,48** |

**Bài học:** cùng một quyết định tăng 10%, tại \(\varepsilon=-1{,}5\) mô hình dự báo lợi nhuận **tăng**, nhưng tại \(\varepsilon=-3{,}5\) lợi nhuận **giảm**. Vì vậy, một đề xuất chỉ nêu \(\varepsilon=-1{,}5\) mà không kiểm tra dải nhạy cảm là thiếu thông tin rủi ro.

### 12.1. Không gọi kịch bản \(\varepsilon=-3{,}5\) là xác suất 25%

Bốn hàng độ co giãn ở trên là **giá trị giả định**, không có trọng số xác suất. Không thể nói “có 25% khả năng lỗ” chỉ vì **một trong bốn kịch bản** xấu. Để đưa ra xác suất, cần **phân phối tham số được ước lượng hợp lệ**, mô hình bất định và kiểm tra tương quan giữa các biến.

## 13. Tìm ngưỡng số đơn hòa vốn so với hiện trạng

Đối với A, khi các chi phí cố định không đổi, muốn **operating profit mới ít nhất bằng hiện trạng**, chỉ cần:

\[
Q_Au_A\ge Q_0u_0.
\]

Do đó ngưỡng số đơn:

\[
\boxed{
Q_{\min}
=\frac{Q_0u_0}{u_A}
=\frac{297.900.000}{190.845}
\approx1.560{,}95.
}
\]

**Vận hành với số đơn nguyên cần tối thiểu 1.561 đơn**, trong mô hình này, để không giảm profit so gốc (làm tròn ngưỡng lên).

So 2.000 đơn gốc, tỷ lệ sụt giảm tối đa của Q kỳ vọng:

\[
1-\frac{1560{,}95}{2000}
\approx\boxed{21{,}95\%}.
\]

Nếu lượng đơn giảm **nhiều hơn khoảng 21,95%**, lợi nhuận kỳ vọng của A **thấp hơn hiện trạng**, với các tham số phí, refund, biến phí và cố định đã khóa.

### 13.1. Đừng dùng công thức hòa vốn tuyệt đối khi cần hòa vốn so hiện trạng

**Q hòa vốn để profit = 0** của A:

\[
Q_{\Pi=0}
=\frac{F}{u_A}
=\frac{180.000.000}{190.845}
\approx\boxed{943{,}17\text{ đơn}}.
\]

Đây là ngưỡng **không lỗ hoạt động trong mô hình**, khác với ngưỡng **1.561 đơn để không kém hiện trạng 117,9 triệu**. Một phương án vẫn có lợi nhuận dương nhưng giảm giá trị kinh doanh so với không đổi giá.

## 14. Ngưỡng co giãn hòa vốn cho phương án tăng giá

Ta biết \(Q_{\min}/Q_0\) và \(p_A/p_0=1,10\). Từ mô hình độ co giãn không đổi:

\[
\left(\frac{p_A}{p_0}\right)^{\varepsilon_{\mathrm{crit}}}
=\frac{Q_{\min}}{Q_0}.
\]

\[
\boxed{
\varepsilon_{\mathrm{crit}}
=\frac{\ln(Q_{\min}/Q_0)}{\ln(p_A/p_0)}
\approx-2{,}60.
}
\]

Với phương án tăng giá **10%**:

- Nếu **độ co giãn thực nằm trên −2,60** (ví dụ −1,5), dự báo profit A **cao hơn** hiện trạng.
- Nếu **độ co giãn thực âm hơn −2,60** (ví dụ −3,5), dự báo profit A **thấp hơn** hiện trạng.
- Nếu gần **−2,60**, chênh lợi nhuận rất nhỏ và nhạy với sai số tham số, refund, chi phí.

Ngưỡng này **không có ý nghĩa cố định ngoài fixture**: nếu refund tăng, phí tăng, biến phí thay đổi hoặc marketing cần tăng thêm, ngưỡng co giãn cũng đổi.

## 15. Phương án giảm ưu đãi cũng có ngưỡng riêng

Với B (\(p_B=475.000\), \(u_B=172.225\)):

\[
Q_{\min,B}
=297.900.000/172.225
\approx\boxed{1.729{,}71\text{ đơn}}.
\]

Tỷ lệ giảm đơn tối đa:

\[
1-\frac{1729{,}71}{2000}
\approx\boxed{13{,}51\%}.
\]

Vì mức tăng giá thực trả của B chỉ **5,56%**, ngưỡng co giãn hòa vốn theo mô hình:

\[
\varepsilon_{\mathrm{crit},B}
=\frac{\ln(1729{,}71/2000)}{\ln(475.000/450.000)}
\approx\boxed{-2{,}69}.
\]

**Không suy ra B “an toàn hơn A” chỉ vì giá tăng ít hơn**: độ nhạy phụ thuộc ngưỡng mất đơn, mức contribution tăng và phản ứng của từng nhóm khách. B có thể dễ chấp nhận hơn về truyền thông, nhưng cũng có thể ảnh hưởng mạnh tới nhóm khách sử dụng coupon nhất.

## 16. Phân tích độ nhạy hai chiều: co giãn × hoàn tiền

Độ co giãn và tỷ lệ hoàn **có thể cùng thay đổi** khi định giá lại. Tăng giá có thể thu hút nhóm khách khác, làm kỳ vọng cao hơn và phản ứng hoàn tiền khác trước. Giả sử vẫn phương án A \(p_A=495.000\), biến phí 270.000, phí 2%, fixed 180 triệu. Ta thay đồng thời:

- \(\varepsilon\in\{-1{,}5,-2{,}5,-3{,}5\}\).
- \(r_A\in\{3\%,5\%,8\%\}\).

**Bảng là chênh operating profit A so với hiện trạng 117,90 triệu**; baseline **giữ r0=5%**, chỉ refund của A thay trong cột:

| Độ co giãn \(\varepsilon\) | Refund A = 3% | Refund A = 5% | Refund A = 8% |
| ---: | ---: | ---: | ---: |
| **−1,5** | **+49,76 triệu** | **+32,94 triệu** | **+7,71 triệu** |
| **−2,5** | **+18,16 triệu** | **+2,87 triệu** | **−20,07 triệu** |
| **−3,5** | **−10,58 triệu** | **−24,48 triệu** | **−45,33 triệu** |

**Đọc ô −20,07 triệu:** nếu cầu ở \(\varepsilon=-2,5\) và refund của phương án A tăng từ **5% lên 8%**, tổng lợi nhuận mô hình A có thể thấp hơn hiện trạng khoảng **20,07 triệu VND**. Không phải “giá tăng chắc chắn lỗ”, mà là **kịch bản xấu cần được đo hoặc kiểm soát**.

### 16.1. Vì sao không nên chỉ biến refund?

Refund và Q có thể liên quan: đơn hoàn có thể phát sinh sau trải nghiệm kém, nhóm khách nhạy giá hơn cũng khác tỷ lệ hoàn. Bảng hai chiều tách chúng để quan sát **độ nhạy toán học**, chưa mô hình hóa **tương quan** giữa chúng. Nếu muốn tính rủi ro xác suất, cần mô hình hóa **phân phối chung** và kiểm tra độ tin cậy của dữ liệu.

## 17. Độ nhạy theo biến phí, phí xử lý và chi phí cố định

### 17.1. Biến phí có thể tăng khi giá cao hơn

Một số doanh nghiệp cần thêm nhân sự chăm sóc, tiêu chuẩn dịch vụ hoặc phí kênh khi tăng giá. Nếu \(v_A\) khác \(v_0\), contribution đổi:

\[
u_A=p_A(1-r_A)(1-f_A)-v_A.
\]

Ví dụ **độc lập** với bảng chính: phương án A tại \(\varepsilon=-1,5\) nhưng **biến phí tăng thêm 20.000 VND trên mỗi đơn**, tức \(v_A=290.000\) thay vì 270.000. Với \(Q_A\approx1.733{,}57\):

\[
\Delta C_{\mathrm{do\ cost}}
=-1.733{,}57\times20.000
\approx\boxed{-34{,}67\text{ triệu VND}}.
\]

Chênh profit A so gốc **+32,94 triệu** biến thành xấp xỉ:

\[
32{,}94-34{,}67
\approx\boxed{-1{,}73\text{ triệu VND}}.
\]

**Đừng cộng kịch bản biến phí này vào bảng hai chiều hoàn tiền** nếu không nói rõ đang xây một kịch bản ba chiều mới.

### 17.2. Fixed cost tăng thêm

Nếu đổi chính sách cần thêm **10 triệu VND chi phí một lần trong kỳ**, chênh operating profit của A ở \(\varepsilon=-1,5\) từ **+32,94 triệu** còn **+22,94 triệu**; nhưng một lần triển khai không phải chi phí mỗi tháng mãi mãi. Phải phân biệt **one-off** với **recurring** để không tính sai NPV.

### 17.3. Payment fee thực tế trên tiền hoàn

Fixture giả định phí \(2\%\) chỉ trên doanh thu giữ lại. Nếu thực tế gateway không hoàn phí cho đơn refund, công thức có thể thành:

\[
u_{\mathrm{fee\ not\ refunded}}
=p(1-r)-fp-v
=p(1-r-f)-v.
\]

Khi \(r>0\) và \(f>0\), mô hình này cho unit contribution **thấp hơn** công thức gốc thêm \(prf\). Cần xác nhận chính sách phí trước khi quyết định.

## 18. Khi nào công thức độ co giãn không đổi không phù hợp?

Mô hình \(Q=Q_0(p/p_0)^\varepsilon\) thuận tiện nhưng có giới hạn:

1. Giá tăng theo nấc lớn có thể làm nhu cầu thay đổi **phi tuyến**, không theo một \(\varepsilon\).
2. Khách có thể thấy **giá niêm yết** và **giá gạch ngang**; phản ứng phụ thuộc cách trình bày, không chỉ net paid price.
3. **Cầu có giới hạn công suất**: nếu Q dự báo 3.000 nhưng tối đa phục vụ 2.500, phải dùng `min(Q_demand, capacity)`.
4. Hiệu ứng khuyến mại có thể **tạo nhu cầu ngắn hạn nhưng giảm mua lại**.
5. Đơn hàng có thể chuyển sang SKU khác (**substitution/cannibalization**), tổng lợi nhuận danh mục không bằng một SKU.
6. Đối thủ thay giá, kênh marketing đổi nguồn traffic hoặc mùa vụ gây sai forecast.
7. Thị trường có phân khúc với \(\varepsilon\) rất khác nhau; một hệ số trung bình có thể che **nhóm khách rủi ro**.
8. Sản phẩm thuê bao có thể có **churn, gia hạn, nâng cấp**, khác một giao dịch đơn.

Vì vậy cần tách mô hình **dự báo** dùng cho vận hành và **ước lượng tác động nhân quả** dùng để quyết định.

## 19. Phân khúc ưu đãi: không đồng nhất toàn bộ khách hàng

Trong fixture, **100% đơn áp 10% ưu đãi** để có ví dụ số học rõ. Dữ liệu thực có thể gồm:

- Khách mới nhận coupon **20%**.
- Khách quay lại không nhận coupon.
- Nhóm hợp đồng doanh nghiệp có **giá thương lượng**.
- Gói gia hạn có phí cố định hoặc hạn chế thay giá theo điều khoản.
- Kênh có phí thanh toán, hoàn tiền và mức độ dịch vụ khác nhau.

Nếu tỷ lệ áp ưu đãi là \(s\), giá niêm yết \(P_L\), discount \(d\), và mọi giao dịch khác đồng nhất thì **giá bình quân theo số đơn**:

\[
\bar p
=sP_L(1-d)+(1-s)P_L
=P_L(1-sd).
\]

Nhưng **không được áp một độ co giãn chung tùy tiện** rồi kết luận tác động của đổi coupon: chính \(s\), mix khách, conversion theo nhóm và xác suất mua có thể thay đổi vì chính sách ưu đãi. Nên ước lượng riêng **đối với khách đủ điều kiện được offer**, giữ nhóm đối chứng và đo **toàn bộ khách được gán offer**, không chỉ người redeem.

### 19.1. Ví dụ số học độc lập về mix

Giả sử có **100 giao dịch**, 40 giao dịch được giảm 10% từ giá 500.000, 60 giao dịch trả đầy đủ:

\[
\bar p=0{,}4\times450.000+0{,}6\times500.000
=\boxed{480.000\text{ VND/đơn}}.
\]

Đây chỉ là **mức giá bình quân của 100 giao dịch đã xảy ra**, **không phải forecast** nếu bỏ coupon. Không cộng 100 đơn này vào Q=2.000 của fixture chính.

## 20. Biến động composition: kiểm soát cách tính trung bình

Giả sử giá thực trả trung bình tăng vì khách chuyển sang mua **gói cao cấp**, chứ không phải vì doanh nghiệp tăng giá của gói S. Khi đó:

| Hiện tượng | Giá bình quân | Doanh thu | Có phải tác động tăng giá S? |
| --- | --- | --- | --- |
| Tăng niêm yết S, mix cố định | Có thể tăng | Tùy Q | Có thể, nếu xác nhận thiết kế nhân quả. |
| Nhiều khách chuyển từ S sang Premium | Tăng | Có thể tăng | **Không tự là tác động giá S**. |
| Ít coupon được redeem vì nhóm khách đổi | Tăng | Tùy Q | Mix + policy thay đổi đồng thời. |
| Sản phẩm giá thấp hết hàng | Tăng | Có thể giảm | Selection do supply constraint. |

**Giá bình quân = tổng tiền / số giao dịch** chịu tác động của **giá từng nhóm** và **tỷ trọng nhóm**. Khi làm sensitivity theo giá, cần cố định hoặc mô hình hóa mix theo **SKU, cohort, acquisition channel, new/returning, vùng và kỳ**.

### 20.1. Bẫy Simpson

Mỗi SKU giữ nguyên giá hoặc giảm, nhưng AOV chung vẫn có thể tăng vì tỷ trọng đơn ở SKU đắt tăng. Vì vậy không kết luận doanh nghiệp đã tăng giá chỉ từ AOV tăng; dùng **price index cùng rổ hàng**, decomposition **price × volume × mix** hoặc mô hình cấp SKU.

## 21. Chi phí mua khách và ảnh hưởng dài hạn

Nếu giữ ngân sách marketing cố định **trong F=180 triệu**, phương án giá cao có Q thấp hơn có thể làm **CAC trên mỗi đơn tăng** mà không làm tổng marketing cost trong kỳ thay đổi. Khi kết luận, cần xem:

- **Spend tổng** có thật sự cố định không, hay ad auction đòi thêm ngân sách để giữ volume?
- Conversion rate giảm sẽ làm **CPA/CAC** tăng dù CPC không đổi.
- Giá cao có làm **giảm mua lại, referral hoặc tăng churn** không?
- Khách lần đầu có giá trị dài hạn **LTV** khác khách cũ?
- Tăng giá có đổi support contacts, refund complaints hoặc chargebacks?

### 21.1. Không đếm marketing hai lần

Nếu marketing **60 triệu VND đã nằm trong fixed cost 180 triệu**, không trừ thêm 60 triệu “chi phí mua khách” khi tính \(\Pi\), trừ khi đang chuyển sang một định nghĩa khác đã **loại marketing khỏi F**. Có thể hiển thị CAC phân bổ như metric chẩn đoán, nhưng tổng profit phải dùng **một mô hình không trùng khoản chi**.

## 22. Phân tích rủi ro bằng optimistic/base/pessimistic scenarios

Một bảng kịch bản nên ghi **giả định đồng thời**, không chỉ ba nhãn “tốt/trung bình/xấu”:

| Kịch bản cho A | \(\varepsilon\) | Refund A | Variable cost A | Giả định cố định | Δ profit so gốc |
| --- | ---: | ---: | ---: | --- | ---: |
| **Lạc quan** | −1,5 | 3% | 270.000 | F=180 triệu | **+49,76 triệu** |
| **Cơ sở** | −1,5 | 5% | 270.000 | F=180 triệu | **+32,94 triệu** |
| **Cảnh báo** | −2,5 | 8% | 270.000 | F=180 triệu | **−20,07 triệu** |
| **Nhạy giá cao** | −3,5 | 5% | 270.000 | F=180 triệu | **−24,48 triệu** |

Đây **không phải** phân phối xác suất của lợi nhuận. “Pessimistic” nên là một bộ giả định **có cơ sở từ lịch sử, thử nghiệm, dữ liệu bên ngoài đã kiểm chứng hoặc hạn mức rủi ro kinh doanh**, không phải lấy những con số đáng sợ một cách tùy tiện.

### 22.1. Khi cần Monte Carlo

Nếu có ước lượng \(\varepsilon,r,v\) cùng **phân phối xác suất và tương quan** đã được kiểm tra, có thể mô phỏng nhiều bộ tham số để ước lượng xác suất \(\Delta\Pi<0\). Nhưng Monte Carlo **không sửa được sai lệch nhân quả hoặc dữ liệu thiếu hệ thống**: một phân phối đầu vào sai vẫn cho đầu ra có vẻ chính xác đến nhiều chữ số.

## 23. Trước khi đề xuất thay giá: dữ liệu phải đủ trưởng thành

Một tháng gần đây có thể trông rất có lợi nhuận vì **refund/chargeback chưa đến đủ**, hoặc vì COGS/fulfillment chưa hoàn tất. Để so cohort:

1. Chốt **cùng kỳ đặt đơn** và **cùng thời gian quan sát hoàn tiền**.
2. Theo dõi `posted_at` và `effective_at` của refund.
3. Tách **order created, paid, fulfilled, refunded, canceled**.
4. Đối soát discount funding, VAT/fees/currency, nonrecoverable vs recoverable variable costs.
5. Lưu `as_of`, `cohort_age_days`, `quality_status`, `revenue_basis`.
6. Nếu refund chưa mature, hiển thị **ước tính chưa hoàn thiện**, đừng gọi final.
7. Khi so price variants, áp **cùng một quyền nhận ưu đãi** hoặc ghi rõ sự khác biệt về quần thể.
8. Không lấy số đơn hiện tại của treatment sau thử nghiệm chia cho traffic của control để tính conversion.

### 23.1. Chậm ghi nhận không phải hiệu ứng giá

Nếu payment/refund của phương án A về chậm 15 ngày và phương án B về ngay, tại D+7 A có thể có net revenue cao hơn do **chưa nhận khoản hoàn**. Một kết luận vội có thể sai dấu. Hãy xem **cohort/vintage** hoặc cùng maturity trước khi chốt profit.

## 24. Python: tái tạo baseline và ba chính sách giá

Các khối Python dùng **NumPy/pandas**, được thiết kế để chạy **theo thứ tự trong một notebook**, chỉ tạo dữ liệu giả định trong bộ nhớ. Để tính toán tài chính thật, cần kiểm tra kiểu tiền (`DECIMAL` hoặc integer minor units), policy refund/cost và độ trưởng thành. **Đoạn mã minh họa không được thực thi trong bước biên soạn bài.**

~~~python
import math
import numpy as np
import pandas as pd

Q0 = 2_000
LIST0 = 500_000
DISCOUNT0 = 0.10
P0 = LIST0 * (1 - DISCOUNT0)  # 450,000 VND
R0 = 0.05
FEE_RATE = 0.02
VARIABLE_COST = 270_000
FIXED_COST = 180_000_000

def scenario(price_net, elasticity=-1.5, refund_rate=R0,
             variable_cost=VARIABLE_COST,
             fee_rate=FEE_RATE, fixed_cost=FIXED_COST):
    if not (price_net > 0 and 0 <= refund_rate < 1):
        raise ValueError("Price and refund rate invalid")
    if not (0 <= fee_rate < 1 and variable_cost >= 0):
        raise ValueError("Fee or cost invalid")

    expected_orders = Q0 * (price_net / P0) ** elasticity
    retained_revenue = expected_orders * price_net * (1 - refund_rate)
    payment_fee = retained_revenue * fee_rate
    variable_expense = expected_orders * variable_cost
    contribution = retained_revenue - payment_fee - variable_expense
    operating_profit = contribution - fixed_cost
    return {
        "net_price_vnd": price_net,
        "elasticity": elasticity,
        "refund_rate": refund_rate,
        "expected_orders": expected_orders,
        "unit_contribution_vnd": (
            price_net * (1 - refund_rate) * (1 - fee_rate)
            - variable_cost
        ),
        "retained_revenue_vnd": retained_revenue,
        "payment_fee_vnd": payment_fee,
        "variable_cost_vnd": variable_expense,
        "contribution_vnd": contribution,
        "operating_profit_vnd": operating_profit,
    }

baseline = scenario(P0)
assert P0 == 450_000
assert np.isclose(baseline["expected_orders"], 2_000)
assert np.isclose(baseline["unit_contribution_vnd"], 148_950)
assert np.isclose(baseline["retained_revenue_vnd"], 855_000_000)
assert np.isclose(baseline["payment_fee_vnd"], 17_100_000)
assert np.isclose(baseline["variable_cost_vnd"], 540_000_000)
assert np.isclose(baseline["contribution_vnd"], 297_900_000)
assert np.isclose(baseline["operating_profit_vnd"], 117_900_000)
~~~

Số đơn kỳ vọng và số tiền mô phỏng được lưu dưới dạng số thực cho phân tích liên tục. Khi đưa vào **lập ngân sách**, cần chính sách làm tròn hợp lệ và đánh giá kết quả với **đơn nguyên, VND integer**. Đừng báo lợi nhuận đến từng đồng từ giả định elasticity chưa được đo.

## 25. Python: so A, B, C và kiểm tra số

~~~python
policies = pd.DataFrame([
    ("baseline", 500_000, 0.10),
    ("A_raise_list_10pct", 550_000, 0.10),
    ("B_reduce_promo_to_5pct", 500_000, 0.05),
    ("C_no_promo", 500_000, 0.00),
], columns=["policy", "list_price_vnd", "discount_rate"])

policies["net_price_vnd"] = (
    policies["list_price_vnd"] * (1 - policies["discount_rate"])
)
assert policies["net_price_vnd"].tolist() == [
    450_000, 495_000, 475_000, 500_000
]

outcomes = pd.DataFrame([
    {"policy": row.policy, **scenario(row.net_price_vnd)}
    for row in policies.itertuples(index=False)
]).set_index("policy")
outcomes["delta_profit_million_vnd"] = (
    outcomes["operating_profit_vnd"]
    - baseline["operating_profit_vnd"]
) / 1_000_000

assert np.isclose(
    outcomes.loc["A_raise_list_10pct", "expected_orders"],
    1_733.568344, atol=1e-4
)
assert np.isclose(
    outcomes.loc["A_raise_list_10pct", "operating_profit_vnd"],
    150_842_850.63, atol=1
)
assert np.isclose(
    outcomes.loc["B_reduce_promo_to_5pct", "operating_profit_vnd"],
    137_617_589.42, atol=1
)
assert np.isclose(
    outcomes.loc["C_no_promo", "operating_profit_vnd"],
    153_841_652.58, atol=1
)
assert np.isclose(
    outcomes.loc["A_raise_list_10pct", "delta_profit_million_vnd"],
    32.94285063, atol=1e-5
)
print(outcomes[[
    "net_price_vnd", "expected_orders", "unit_contribution_vnd",
    "operating_profit_vnd", "delta_profit_million_vnd"
]])
~~~

**Dùng giá thực trả `net_price_vnd` làm biến giá trong mô hình**. Với chính sách B, giá niêm yết 500.000 không đổi nhưng net price tăng 25.000, nên cầu vẫn có thể giảm. Nếu một phần khách không nhận coupon, cần mô hình riêng theo tỷ lệ được offer, tỷ lệ dùng và nhóm đủ điều kiện.

## 26. Python: sensitivity table một chiều

~~~python
elasticities = [-0.5, -1.5, -2.5, -3.5]
one_way = pd.DataFrame([
    {
        "elasticity": e,
        **scenario(495_000, elasticity=e)
    }
    for e in elasticities
])
one_way["delta_profit_million_vnd"] = (
    one_way["operating_profit_vnd"]
    - baseline["operating_profit_vnd"]
) / 1_000_000

np.testing.assert_allclose(
    one_way["delta_profit_million_vnd"].to_numpy(),
    [66.02713569, 32.94285063, 2.86622784, -24.47615651],
    atol=1e-5
)
assert one_way.loc[
    one_way["elasticity"] == -3.5,
    "delta_profit_million_vnd"
].iloc[0] < 0
print(one_way[[
    "elasticity", "expected_orders",
    "operating_profit_vnd", "delta_profit_million_vnd"
]])
~~~

Nên vẽ **line chart** trục x là \(\varepsilon\), trục y là \(\Delta\Pi\) triệu VND, có **đường y=0** để nhìn điểm đảo dấu. Không dùng chart cột đã cắt baseline khiến chênh lời/lỗ trông lớn hơn thực tế. Nếu có **CI tham số** từ nghiên cứu, tô riêng dải bất định; không tự gọi dải kịch bản −0,5…−3,5 là CI.

## 27. Python: hai chiều elasticity × refund và ngưỡng hòa vốn

~~~python
refund_rates = [0.03, 0.05, 0.08]
grid = pd.DataFrame([
    {
        "elasticity": e,
        "refund_rate": r,
        "delta_profit_million_vnd": (
            scenario(495_000, elasticity=e, refund_rate=r)[
                "operating_profit_vnd"
            ] - baseline["operating_profit_vnd"]
        ) / 1_000_000,
    }
    for e in [-1.5, -2.5, -3.5]
    for r in refund_rates
])
matrix = grid.pivot(
    index="elasticity", columns="refund_rate",
    values="delta_profit_million_vnd"
)
assert np.isclose(matrix.loc[-1.5, 0.05], 32.94285063, atol=1e-5)
assert np.isclose(matrix.loc[-2.5, 0.08], -20.06888135, atol=1e-5)
assert np.isclose(matrix.loc[-3.5, 0.03], -10.57609033, atol=1e-5)
print(matrix.round(2))

u_new = scenario(495_000)["unit_contribution_vnd"]
min_orders_to_match = (
    baseline["contribution_vnd"] / u_new
)
max_qty_drop = 1 - min_orders_to_match / Q0
critical_elasticity = (
    math.log(min_orders_to_match / Q0)
    / math.log(495_000 / P0)
)

assert np.isclose(u_new, 190_845)
assert np.isclose(min_orders_to_match, 1_560.9526055, atol=1e-4)
assert math.ceil(min_orders_to_match) == 1_561
assert np.isclose(max_qty_drop, 0.219523697, atol=1e-7)
assert np.isclose(critical_elasticity, -2.6004662, atol=1e-6)
print({
    "min_orders_to_match_baseline": min_orders_to_match,
    "max_drop_pct": 100 * max_qty_drop,
    "critical_elasticity": critical_elasticity,
})
~~~

Hàm `scenario` mô phỏng **kỳ vọng**, không tạo observed random data; đây không phải A/B test. Nếu muốn có xác suất vượt ngưỡng, phải có mô hình phân phối \(Q,r,v\), không thể chỉ đếm 9 ô của ma trận rồi chia 9.

## 28. Python: ngưỡng chi phí tăng thêm và cảnh báo

Độ nhạy cho biến phí khác cần tính **cùng price/volume** rồi so với baseline đúng giả định:

~~~python
candidate = scenario(495_000, elasticity=-1.5)
delta_profit = (
    candidate["operating_profit_vnd"]
    - baseline["operating_profit_vnd"]
)
expected_q = candidate["expected_orders"]

# Chỉ tăng biến phí 20k cho mỗi đơn phương án A, không đổi baseline.
cost_shock_per_order = 20_000
candidate_shocked = scenario(
    495_000, elasticity=-1.5,
    variable_cost=VARIABLE_COST + cost_shock_per_order,
)
shocked_delta = (
    candidate_shocked["operating_profit_vnd"]
    - baseline["operating_profit_vnd"]
)

assert np.isclose(
    candidate_shocked["operating_profit_vnd"],
    candidate["operating_profit_vnd"] - expected_q * 20_000,
)
assert np.isclose(shocked_delta / 1_000_000, -1.72851625, atol=1e-5)

# Mức biến phí tăng thêm tối đa trước khi lợi thế A biến mất.
max_extra_variable_cost_vnd = delta_profit / expected_q
assert np.isclose(max_extra_variable_cost_vnd, 19_003.0, atol=5)
print({
    "delta_profit_after_20k_cost_shock_vnd": shocked_delta,
    "max_extra_variable_cost_vnd": max_extra_variable_cost_vnd,
})
~~~

**Đây là cảnh báo hữu ích cho vận hành:** lợi thế điểm khoảng 32,94 triệu VND của A có thể bị xóa nếu chi phí phục vụ tăng **khoảng 19.000 VND trên mỗi đơn A**, ngay cả khi elasticity vẫn −1,5. Không chỉ hỏi “giá tăng bao nhiêu?”, hãy hỏi “mỗi đơn cần thêm gì để duy trì chất lượng?”.

## 29. SQL: kiểm tra unit economics từ dữ liệu giao dịch

Ví dụ gần cú pháp **PostgreSQL**, bảng giả định:

- `orders`: một dòng trên `order_id`, có ngày đặt, giá niêm yết, mức discount **thực áp dụng**, `net_price_vnd`, `policy_version`, `treatment_group`, `quality_status`.
- `order_costs`: **một dòng trên đơn sau aggregate**, chi phí biến đổi của đơn, gồm chi phí không thu hồi khi refund.
- `refund_revenue_ledger`: **signed refunds đã đối soát theo tác động kinh tế**, nhiều refund trên một đơn có thể có, phải aggregate trước khi JOIN.
- `payment_fees`: phí xử lý thực tế theo order, nếu doanh nghiệp muốn thay công thức phí ước lượng trong fixture.

**Chỉ số contribution thực tế** nên lấy từ dữ liệu đã đủ trưởng thành; không tự giả định mỗi order được hoàn đúng 5% hay fees luôn đúng 2% nếu nguồn thực có các khoản phí và refund chi tiết.

~~~sql
-- PostgreSQL minh họa: October order cohort, after refund maturity.
WITH order_scope AS (
    SELECT
        o.order_id,
        o.policy_version,
        o.treatment_group,
        o.net_price_vnd,
        o.quality_status
    FROM orders o
    WHERE o.order_placed_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND o.order_placed_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND o.currency = 'VND'
      AND o.quality_status = 'PASS'
),
refund_by_order AS (
    SELECT
        r.order_id,
        SUM(r.revenue_reversal_vnd) AS refund_vnd
    FROM refund_revenue_ledger r
    WHERE r.quality_status = 'PASS'
      AND r.posted_at <
          TIMESTAMPTZ '2026-12-15 00:00:00+07'
    GROUP BY r.order_id
),
cost_by_order AS (
    SELECT
        c.order_id,
        SUM(c.variable_cost_vnd) AS variable_cost_vnd,
        SUM(c.payment_fee_vnd) AS payment_fee_vnd
    FROM order_cost_components c
    WHERE c.quality_status = 'PASS'
    GROUP BY c.order_id
),
order_contribution AS (
    SELECT
        o.order_id,
        o.policy_version,
        o.treatment_group,
        o.net_price_vnd,
        o.net_price_vnd
          - COALESCE(r.refund_vnd, 0) AS retained_revenue_vnd,
        COALESCE(c.variable_cost_vnd, 0) AS variable_cost_vnd,
        COALESCE(c.payment_fee_vnd, 0) AS payment_fee_vnd
    FROM order_scope o
    LEFT JOIN refund_by_order r USING (order_id)
    LEFT JOIN cost_by_order c USING (order_id)
)
SELECT
    policy_version,
    treatment_group,
    COUNT(*) AS order_count,
    SUM(net_price_vnd) AS booked_vnd,
    SUM(retained_revenue_vnd) AS retained_revenue_vnd,
    SUM(
        retained_revenue_vnd
        - variable_cost_vnd
        - payment_fee_vnd
    ) AS contribution_vnd
FROM order_contribution
GROUP BY policy_version, treatment_group
ORDER BY policy_version, treatment_group;
~~~

**Lưu ý:** `COALESCE(refund,0)` và `COALESCE(cost,0)` chỉ có nghĩa “không có khoản hoàn/chi phí” khi **completeness/watermark đã xác minh**. Nếu bảng phí bị lỗi pipeline, thiếu hàng **không được biến thành chi phí 0** rồi báo profit cao bất thường. Cần QA `order_id` unique, `refund` không trùng reversal, cost đầy đủ và `status` as-of phù hợp.

### 29.1. Cảnh báo tử số và mẫu số trong A/B test

SQL trên cho **contribution trên các đơn đã phát sinh**, nhưng để đo **tác động đổi giá** phải tính outcome **theo tất cả đối tượng đã được phân ngẫu nhiên**, kể cả khách **không mua**. Nếu chỉ so `AVG(contribution)` của những người đã mua, giá mới có thể trông tốt nhờ loại khỏi tập khách không mua sau khi tăng giá. Cần nối kết quả về bảng **assignment trước exposure** và cho non-purchaser contribution = 0 theo policy đã định.

## 30. SQL: độ nhạy bằng bảng tham số, không lấy kịch bản làm dữ liệu thật

~~~sql
-- PostgreSQL, toàn bộ thông số chỉ là fixture:
WITH inputs AS (
    SELECT
        2000.0::numeric AS q0,
        450000.0::numeric AS p0,
        495000.0::numeric AS p_new,
        0.02::numeric AS fee_rate,
        270000.0::numeric AS variable_cost,
        180000000.0::numeric AS fixed_cost,
        117900000.0::numeric AS baseline_profit
),
assumptions AS (
    SELECT e.elasticity, r.refund_rate
    FROM (VALUES (-1.5), (-2.5), (-3.5)) AS e(elasticity)
    CROSS JOIN (VALUES (0.03), (0.05), (0.08)) AS r(refund_rate)
),
computed AS (
    SELECT
        a.elasticity,
        a.refund_rate,
        i.q0 * POWER(
            i.p_new / i.p0,
            a.elasticity
        ) AS expected_orders,
        (
            i.p_new * (1 - a.refund_rate)
            * (1 - i.fee_rate) - i.variable_cost
        ) AS unit_contribution_vnd,
        i.fixed_cost,
        i.baseline_profit
    FROM inputs i CROSS JOIN assumptions a
)
SELECT
    elasticity,
    refund_rate,
    expected_orders,
    expected_orders * unit_contribution_vnd
      - fixed_cost AS profit_scenario_vnd,
    expected_orders * unit_contribution_vnd
      - fixed_cost - baseline_profit AS delta_profit_vnd
FROM computed
ORDER BY elasticity DESC, refund_rate ASC;
~~~

Không `ROUND(expected_orders)` quá sớm nếu đang dùng công thức để xác định ngưỡng liên tục. Khi chuyển sang forecast vận hành, ghi rõ dùng **round/floor/ceil** và thực hiện lại toàn bộ phép tính với số đơn nguyên.

## 31. Thiết kế A/B test cho thay đổi giá hoặc ưu đãi

Độ nhạy là **công cụ chuẩn bị quyết định**. Muốn biết hiệu ứng thật, cần thử nghiệm có thể triển khai hợp pháp, công bằng và không làm ảnh hưởng bất hợp lý tới quyền lợi khách:

1. **Đơn vị phân ngẫu nhiên:** user/account hoặc thị trường/geo, **trước khi thấy giá/ưu đãi**. Không chuyển nhóm vì đã click/redeem.
2. **Thỏa thuận chính sách giá:** rà soát giá hợp đồng hiện hành, khách doanh nghiệp, quy định và giao diện thông báo; không dùng giá thí nghiệm tùy tiện làm thay đổi nghĩa vụ của khách.
3. **Nhóm A/control:** chính sách list 500k, promo 10% net450k.
4. **Nhóm B/treatment:** phương án đã chọn, ví dụ list550k, promo10% net495k.
5. **Primary outcome:** **net contribution trên toàn bộ user/account được gán**, gồm cả 0 nếu không mua; hoặc **profit increment** theo đơn vị randomization phù hợp.
6. **Secondary metrics:** conversion, retained revenue, refund, units, AOV, 30/60-day repurchase, support tickets.
7. **Guardrails:** hoàn tiền, chargeback, khiếu nại, churn, gian lận coupon, chất lượng dịch vụ và khả năng chi trả công bằng.
8. **Sample size/power:** dựa trên baseline contribution/user, độ biến thiên/cluster, MDE kinh doanh và số tuần trưởng thành, không chỉ trên conversion rate.
9. **Tuân thủ phân tích:** giữ Intention-to-Treat, kiểm tra SRM, không dừng khi một ngày p-value tốt; báo CI và giới hạn triển khai.
10. **Chốt hiệu ứng sau hoàn:** không kết luận final khi refund window của treatment còn mở.

### 31.1. Ví dụ kết quả thử nghiệm độc lập để đọc đúng đơn vị

Giả sử **một thí nghiệm hoàn toàn riêng**, mỗi nhóm có 10.000 khách đủ điều kiện được randomize:

- Control: 1.000 đơn, tức **10%** conversion; contribution/đơn theo công thức đơn giản **148.950 VND**.
- Treatment: 860 đơn, tức **8,6%** conversion; contribution/đơn theo công thức đơn giản **190.845 VND**.

Contribution **trên mỗi khách được gán**:

\[
\begin{aligned}
\mathrm{Control}&=\frac{1000\times148.950}{10.000}
=\boxed{14.895\text{ VND/khách}},\\
\mathrm{Treatment}&=\frac{860\times190.845}{10.000}
=\boxed{16.412{,}67\text{ VND/khách}},\\
\Delta&=\boxed{+1.517{,}67\text{ VND/khách}}.
\end{aligned}
\]

Conversion giảm **1,4 điểm phần trăm**, nhưng point estimate contribution per assigned customer tăng. **Không khẳng định thay đổi có ý nghĩa thống kê** từ ba số trung bình; cần dữ liệu từng khách, biến thiên, hoàn tiền đã chốt và khoảng tin cậy đúng đơn vị randomization. Thí nghiệm này **không cộng 20.000 khách vào Q0=2.000** của mô hình kế hoạch.

## 32. Ngưỡng ra quyết định và cách nêu khuyến nghị

Một bản đề xuất tốt có thể đặt điều kiện **trước khi test**:

- **Giá trị tối thiểu:** \(\Delta\Pi\) kỳ vọng sau biến phí và chi phí triển khai **dương**, hoặc lớn hơn mức tác động tối thiểu có ý nghĩa kinh doanh.
- **Rủi ro:** giới hạn tổn thất trong kịch bản \(\varepsilon\) âm hơn, refund tăng hoặc v tăng.
- **Volume:** với phương án A, nếu mọi thứ khác theo fixture, **Q không được thấp hơn khoảng 1.561 đơn** nếu muốn không kém baseline trong kỳ.
- **Data quality:** xác nhận chi phí 270k/đơn gồm gì, phí gateway trên refund thế nào, tỷ lệ hoàn trưởng thành.
- **Statistical decision:** kiểm định/CI theo primary metric và pre-registered stopping rule; không tự coi dự báo kịch bản là CI.
- **Customer guardrails:** giá mới có ảnh hưởng chấp nhận, churn, complaint, fairness và hợp đồng hay không?
- **Rollout:** có thể thử giới hạn một nhóm/địa bàn, theo dõi tổn thất, rồi mở rộng nếu đạt điều kiện.

### 32.1. Mẫu khuyến nghị có điều kiện

> “Trong mô hình giả định tháng, hiện trạng 2.000 đơn tại net price 450.000 VND, refund 5%, biến phí 270.000/đơn và fixed cost 180 triệu tạo operating profit khoảng **117,9 triệu VND**. Tăng giá niêm yết 10% và giữ promo 10% đưa net price lên 495.000; tại elasticity −1,5, profit dự báo **150,84 triệu**, tăng khoảng **32,94 triệu**. Tuy nhiên ở elasticity −3,5 lợi nhuận có thể **giảm 24,48 triệu**, và tại elasticity −2,5 kèm refund 8% có thể **giảm 20,07 triệu**. Ngưỡng để phương án không kém hiện trạng là khoảng **1.561 đơn** hoặc elasticity không âm hơn khoảng **−2,60**, khi các giả định khác giữ nguyên. Vì độ co giãn/refund chưa được xác thực, đề xuất **thử nghiệm có đối chứng và guardrails**, đo net contribution per assigned customer sau khi hoàn tiền đã trưởng thành, trước khi mở rộng thay giá.”

Đây là khuyến nghị **“thử có điều kiện”**, không phải kết luận “tăng giá chắc chắn tốt”. Lợi ích điểm cao nhưng **dễ đảo dấu** ở các giả định hợp lý là dấu hiệu cần bổ sung dữ liệu trước quyết định diện rộng.

## 33. Checklist QA cho bảng độ nhạy

| Câu hỏi | Điều kiện PASS | Nếu không đạt |
| --- | --- | --- |
| **Cùng sản phẩm/kỳ/quần thể?** | Cùng S, cùng kỳ, eligibility đã khóa. | Mix hoặc mùa vụ làm lệch ước lượng. |
| **Giá thực trả?** | Tính từ list price và **discount thực áp**, bao gồm cap/stacking phù hợp. | So list price với net price sai. |
| **Q là đơn hay khách?** | \(Q\) là số đơn đặt trước hoàn; không dùng số khách để nhân giá/đơn. | Unit economics sai grain. |
| **Refund đầy đủ?** | Cohort maturity, partial/full, no double count. | Dự báo profit cao do thiếu khoản hoàn. |
| **Fee basis đúng?** | 2% retained revenue trong fixture; xác nhận fee thật. | Unit contribution sai. |
| **Biến phí đủ?** | Chi phí 270k trên mọi đơn theo đúng cơ sở; lưu cost recovery. | Che chi phí ở đơn hoàn. |
| **Fixed cost tính một lần?** | 180 triệu, không trừ marketing hai lần. | Profit thấp giả. |
| **Elasticity có bằng chứng?** | Có estimate/CI hoặc ghi **scenario only**. | Kịch bản bị hiểu là causal forecast chắc chắn. |
| **Các biến có tương quan?** | Kiểm tra refund, Q, cost, mix cùng thay đổi. | One-way quá lạc quan. |
| **Capacity constraint?** | \(Q\) không vượt năng lực, cost tăng khi cần. | Forecast không khả thi. |
| **Arithmetic invariant?** | Retained−fee−variable−fixed=profit; delta consistent. | Lệch do đơn vị hoặc làm tròn. |
| **Units/currency/tax?** | VND, không VAT/shipping, một định nghĩa. | Cộng dữ liệu không tương thích. |
| **Experiment assignment?** | Cùng eligibility, randomization, ITT, SRM. | Selection bias. |
| **Business guardrails?** | Churn, complaint, fairness, SLA và budget. | Tối ưu profit ngắn hạn nhưng hại khách. |
| **Decision version?** | Lưu assumption version, owner, ngày chốt, nguồn. | Không thể tái lập dự báo. |

### 33.1. Đánh giá điều gì là “đã biết” và “giả định”?

Một báo cáo nên gắn nhãn:

- **Đã quan sát và đối soát:** giá, số đơn, refund, biến phí thực, chi phí cố định kỳ trước khi có dữ liệu.
- **Tham số cần ước lượng:** elasticity, chuyển đổi, churn/retention khi đổi giá, marginal cost.
- **Chính sách:** eligible coupon, tax basis, xử lý refund, giá hợp đồng và ràng buộc luật.
- **Quyết định:** điều kiện triển khai, guardrail và ngưỡng tổn thất cho phép.

Không dùng nhiều chữ số thập phân trong bảng kịch bản để che việc **tham số quan trọng chưa có bằng chứng**.

## 34. Những sai lầm thường gặp

1. **Tăng list price 10% rồi giữ Q cố định**, không tính mất khách.
2. **So giá niêm yết 550k với giá thực trả 450k** rồi gọi tăng 22,22%, thay vì tăng net price 10%.
3. **Gọi 5% giảm ưu đãi là 5% tăng net price**, trong khi từ 450k lên 475k là 5,56%.
4. **Coi Q giảm 10% khi p tăng 10% như quy luật**, không phân tích elasticity.
5. **Chọn elasticity −1,5 từ trực giác rồi tuyên bố tác động nhân quả**, thiếu thử nghiệm hoặc ước lượng phù hợp.
6. **Chỉ nhìn gross revenue**, quên refund, fees và biến phí.
7. **Tính biến phí chỉ cho đơn không hoàn** dù chi phí đã phát sinh cả trên đơn hoàn.
8. **Trừ cash refund hai lần**, khi revenue reversal đã thực hiện.
9. **Dùng payment fee trên gross ở một kịch bản, retained ở kịch bản kia**, tạo chênh lệch giả.
10. **Trừ fixed cost vào mỗi đơn như biến phí rồi lại trừ F**, làm double count.
11. **So phương án có/không coupon theo nhóm tự chọn redeem**, không theo toàn bộ khách đủ điều kiện.
12. **Giữ tỷ lệ khách nhận coupon 100% khi dữ liệu thật chỉ 30%**, làm forecast sai.
13. **Chọn kịch bản có profit điểm cao nhất** mà không xem dải co giãn/refund/cost.
14. **Gọi 9 ô sensitivity là 9 kết quả quan sát**, rồi suy xác suất lỗ bằng số ô âm/9.
15. **Gọi dải kịch bản là confidence interval**, dù không dùng phân phối lấy mẫu hay bất định tham số.
16. **Làm tròn Q quá sớm**, tạo sai lệch ở ngưỡng profit.
17. **Dùng số đơn kỳ vọng lẻ làm số đơn thực đã bán**, không ghi đây là forecast.
18. **Tối ưu một SKU nhưng bỏ cannibalization sang SKU khác**, lợi nhuận danh mục giảm.
19. **Không kiểm soát thay đổi mix sản phẩm/khách hàng**, hiểu nhầm AOV tăng là giá tăng.
20. **Dùng conversion trước refund window** rồi gọi profit final.
21. **Coi profit theo mô hình là lợi nhuận sau thuế**, bỏ các khoản chi phí và chính sách kế toán chưa mô tả.
22. **Thử nghiệm giá xong chỉ phân tích buyers**, gây selection bias.
23. **Không tính churn/repeat purchase và phản ứng khách hàng**, tối ưu ngắn hạn gây hại dài hạn.
24. **Đưa khuyến nghị tăng giá diện rộng từ một điểm giả định**, không có guardrail, approval và kế hoạch đo.

## 35. Bài tập vận dụng

**Bài 1–16** dùng đúng fixture gói S, Q0=2.000, list0=500.000, ưu đãi0=10%, \(r_0=5\%\), \(f=2\%\), \(v_0=270.000\), \(F=180\) triệu và elasticity kịch bản như đã nêu. **Bài 17–20** là tình huống độc lập hoặc thiết kế, không cộng thêm đơn hàng hay chi phí vào fixture.

1. Nêu định nghĩa **net paid price**, **retained revenue**, **contribution/đơn** và **operating profit kỳ**; chúng khác nhau ra sao?
2. Tính giá thực trả hiện trạng sau ưu đãi 10% và gross booked sales cho 2.000 đơn.
3. Với refund 5% toàn bộ, tính số đơn hoàn kỳ vọng, revenue hoàn và retained revenue.
4. Tính phí xử lý 2% trên retained revenue và tổng biến phí 270.000 VND cho mỗi đơn đặt.
5. Tính unit contribution, tổng contribution và operating profit hiện trạng.
6. Phương án A tăng **list price 10%**, vẫn ưu đãi 10%. Giá list và net mới là bao nhiêu, net tăng bao nhiêu %?
7. Dùng elasticity −1,5, tính Q kỳ vọng của A; vì sao có số thập phân?
8. Tính unit contribution và operating profit của A, chênh so hiện trạng.
9. Phương án B giảm ưu đãi từ 10% xuống 5%, giữ list price. Tính net price và % tăng net so hiện trạng.
10. Với elasticity −1,5, tính Q, unit contribution, profit của B và chênh so gốc.
11. Phương án C bỏ ưu đãi. Tính net price, Q tại elasticity −1,5, profit và chênh so gốc.
12. Với A tại elasticity −3,5, tính Q và dấu chênh profit; điều này cho biết gì về kết luận “tăng giá chắc chắn tốt”?
13. Tìm số đơn tối thiểu của A để profit không thấp hơn hiện trạng; số đơn nguyên tối thiểu là bao nhiêu?
14. Tính tỷ lệ giảm Q tối đa và ngưỡng elasticity hòa vốn của A.
15. Với A, khi elasticity −2,5 và refund tăng từ 5% lên 8%, chênh profit dự báo so gốc xấp xỉ bao nhiêu?
16. Nếu biến phí của **riêng A** tăng thêm 20.000 VND/đơn tại elasticity −1,5, thay đổi profit A so baseline còn dương không? Vì sao?
17. **Tình huống độc lập:** 100 giao dịch, 40 giao dịch áp giảm 10% từ list500k, 60 trả list. Giá thực trả bình quân là bao nhiêu? Giá này có dự báo gì về việc bỏ coupon không?
18. **Tình huống độc lập:** mỗi nhóm thí nghiệm ngẫu nhiên 10.000 khách đủ điều kiện; control có 1.000 đơn với u148.950, treatment 860 đơn với u190.845. Tính contribution/assigned customer và chênh. Có thể khẳng định significance từ số này không?
19. Viết **ít nhất sáu kiểm tra QA/guardrail** trước khi triển khai A, gồm refund maturity, cost, elasticity và quyền lợi khách.
20. Viết báo cáo 5–7 câu cho quản lý nêu baseline, hai phương án A/B, ngưỡng đảo chiều, bất định, và bước đề xuất đo/triển khai an toàn.

### Tự đối chiếu

1. **Net paid price** là giá khách thực trả sau ưu đãi; **retained revenue** là tiền doanh thu còn lại theo policy sau refund; contribution trừ phí và biến phí; operating profit còn trừ fixed cost kỳ. Không đồng nhất với after-tax net profit.
2. \(500.000(1-0,10)=\boxed{450.000\text{ VND}}\); \(2.000\times450.000=\boxed{900\text{ triệu VND}}\).
3. Hoàn \(2.000\times0,05=\boxed{100\text{ đơn}}\); revenue hoàn \(100\times450.000=\boxed{45\text{ triệu}}\); giữ lại \(900-45=\boxed{855\text{ triệu}}\).
4. Phí \(855\times0,02=\boxed{17,1\text{ triệu}}\); biến phí \(2.000\times270.000=\boxed{540\text{ triệu}}\).
5. Unit \(450.000\times0,95\times0,98-270.000=\boxed{148.950\text{ VND}}\). Contribution \(2.000\times148.950=\boxed{297,9\text{ triệu}}\); profit \(297,9-180=\boxed{117,9\text{ triệu}}\).
6. List A \(500.000\times1,10=\boxed{550.000}\); net \(550.000\times0,90=\boxed{495.000}\), tăng \((495-450)/450=\boxed{10\%}\).
7. \(Q_A=2.000(1,10)^{-1,5}\approx\boxed{1.733,57\text{ đơn kỳ vọng}}\); đây là **giá trị dự báo liên tục**, đơn thực là số nguyên.
8. \(u_A=495.000\times0,95\times0,98-270.000=\boxed{190.845}\). \(Q_Au_A-180\text{ triệu}\approx\boxed{150,84\text{ triệu}}\), chênh \(\boxed{+32,94\text{ triệu}}\).
9. List B **500.000**, net \(500.000\times0,95=\boxed{475.000}\); tăng net \(25.000/450.000\approx\boxed{5,56\%}\).
10. \(Q_B=2.000(475/450)^{-1,5}\approx\boxed{1.844,20}\). \(u_B=475.000(0,95)(0,98)-270.000=\boxed{172.225}\); \(\Pi_B\approx\boxed{137,62\text{ triệu}}\); \(\Delta\Pi_B\approx\boxed{+19,72\text{ triệu}}\).
11. Net C **500.000**, \(Q_C\approx\boxed{1.707,63}\), \(u_C=195.500\), profit \(\approx\boxed{153,84\text{ triệu}}\); delta \(\boxed{+35,94\text{ triệu}}\).
12. \(Q_A=2.000(1,1)^{-3,5}\approx\boxed{1.432,70}\). Profit A khoảng \(\boxed{93,42\text{ triệu}}\), thấp hơn gốc khoảng \(\boxed{24,48\text{ triệu}}\); kết luận tăng giá có thể đảo dấu theo elasticity.
13. \(Q_{\min}=297.900.000/190.845\approx\boxed{1.560,95}\), cần **ít nhất 1.561 đơn nguyên** để không kém profit baseline trong mô hình.
14. Tỷ lệ giảm Q tối đa \(1-1560,95/2000\approx\boxed{21,95\%}\). \(\varepsilon_{\mathrm{crit}}=\ln(1560,95/2000)/\ln(1,1)\approx\boxed{-2,60}\).
15. Dùng refund A=8% và elasticity −2,5, \(\Delta\Pi_A\approx\boxed{-20,07\text{ triệu VND}}\) so với baseline r0=5%.
16. Thêm biến phí A \(20.000\times1.733,57\approx\boxed{34,67\text{ triệu}}\), lớn hơn lợi thế +32,94; delta mới khoảng **−1,73 triệu**. Không trừ tăng biến phí cho baseline khi giả định chỉ A bị ảnh hưởng.
17. \(\bar p=0,4\times450.000+0,6\times500.000=\boxed{480.000\text{ VND/đơn}}\). Đây là **trung bình của giao dịch đã xảy ra**, không dự báo hành vi/churn nếu bỏ coupon.
18. Control \(1.000\times148.950/10.000=\boxed{14.895\text{ VND/khách}}\), treatment \(860\times190.845/10.000=\boxed{16.412,67\text{ VND/khách}}\), delta \(\boxed{+1.517,67\text{ VND/khách}}\). **Không** có thể kết luận significance/causal profit chắc chắn chỉ từ các tổng; cần biến thiên theo user/cluster, CI và maturity.
19. Ví dụ: khóa eligibility/currency và net price; refund window như nhau, kiểm tra chargeback; phí gateway trên refund; chi phí 270k gồm cost không thu hồi; fixed marketing không trùng; elasticity có nguồn/CI; conversion/retention/churn guardrails; giới hạn công suất; legal/fairness hợp đồng; ITT/SRM/stopping rule; audit report version.
20. Ví dụ: “Ở mô hình giả định, gói S hiện có net price **450.000 VND**, 2.000 đơn, refund 5%, biến phí 270.000/đơn, dẫn tới operating profit **117,9 triệu VND/tháng**. Tăng list price 10% nhưng giữ promo 10% đưa net price lên 495.000; với elasticity −1,5, profit dự báo **150,84 triệu**, tăng **32,94 triệu**. Giảm promo xuống 5% đưa net price lên 475.000, profit dự báo **137,62 triệu**, tăng **19,72 triệu**. Tuy nhiên A có thể giảm profit nếu elasticity âm hơn khoảng **−2,60**, tương đương lượng đơn giảm quá **21,95%** trong mô hình. Nếu elasticity −2,5 và refund A tăng lên 8%, delta A có thể **−20,07 triệu**, nên chưa đủ cơ sở mở rộng toàn bộ. Đề nghị xác minh fee/refund/cost và thử nghiệm có đối chứng với **net contribution trên tất cả khách được gán**, kèm guardrail churn, complaint và policy giá trước rollout.”

## Ghi nhớ

**Độ nhạy trước quyết định giá không phải phép nhân giá mới với số đơn cũ.** Hãy xác định **giá thực trả sau ưu đãi**, mô hình số đơn kỳ vọng theo thay đổi giá, **retained revenue sau hoàn**, phí xử lý, biến phí trên từng đơn và fixed cost. Trong fixture, hiện trạng tạo **297,9 triệu contribution, 117,9 triệu operating profit**; tăng giá list 10% giữ promo 10% đưa net price 450k→495k, tại elasticity −1,5 dự báo profit **150,84 triệu** (**+32,94 triệu**) nhưng tại elasticity −3,5 chỉ còn **93,42 triệu** (**−24,48 triệu**). Ngưỡng để A không kém baseline là **ít nhất 1.561 đơn**, hoặc elasticity xấp xỉ **−2,60** theo giả định giữ nguyên refund/cost. Giảm promo 10%→5% và bỏ promo là **hai chính sách khác** dù đều làm net price tăng. Luôn trình bày **kịch bản, ngưỡng hòa vốn, độ bất định, bằng chứng ước lượng và guardrail**, không coi độ co giãn giả định là hiệu ứng nhân quả, và chỉ đề xuất mở rộng thay giá khi có kế hoạch đo **incremental contribution** phù hợp.
