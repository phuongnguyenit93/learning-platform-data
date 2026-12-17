# Ước lượng uplift tuyệt đối, tương đối và khoảng tin cậy

Một A/B test không kết thúc khi bảng dashboard hiển thị **“B tốt hơn A 25%”**. Người phân tích cần kiểm tra 25% đó là **tăng tương đối của tỷ lệ nào**, tương ứng bao nhiêu **điểm phần trăm**, áp dụng cho **bao nhiêu người dùng**, và khoảng bất định rộng đến đâu. Một kết quả có ý nghĩa thống kê ở mức 5% vẫn có thể **không đủ chắc chắn vượt ngưỡng lợi ích kinh doanh**. Ngược lại, kết quả chưa có ý nghĩa thống kê cũng không chứng minh hai biến thể hoàn toàn tương đương.

Ví dụ xuyên suốt: trong một A/B test giả định, nhóm đối chứng có **200/2.000 = 10%** người dùng chuyển đổi, nhóm thử nghiệm có **250/2.000 = 12,5%**. Hai cách diễn giải cùng đúng là **uplift tuyệt đối +2,5 điểm phần trăm** và **uplift tương đối +25%** so với đối chứng. Khoảng tin cậy Wald 95% xấp xỉ cho **chênh lệch tuyệt đối** là **[+0,54; +4,46] điểm phần trăm**, còn khoảng tính trực tiếp trên **log risk ratio** cho uplift tương đối xấp xỉ **[+4,9%; +49,0%]**. **Không lấy khoảng của chênh lệch tuyệt đối rồi chia tùy tiện cho tỷ lệ đối chứng quan sát** để tuyên bố đó là CI chuẩn của uplift tương đối.

Bài thuộc chương **Đọc kết quả A/B test** của **DATA_ANALYTICS**, tập trung vào việc chuyển số liệu thử nghiệm thành **ước lượng độ lớn tác động, khoảng bất định và khuyến nghị có căn cứ**. Các ví dụ Python dùng **pandas, NumPy, SciPy** và một phương pháp khoảng bổ sung trong **statsmodels**. Mục tiêu không phải chọn cách trình bày khiến kết quả “đẹp”, mà là trả lời đúng câu hỏi kinh doanh và giới hạn suy luận.

> **Phạm vi minh họa:** mọi số người dùng, số chuyển đổi, mức đóng góp biên và chi phí trong bài đều **giả định**. Thử nghiệm được coi là **ngẫu nhiên hóa theo người dùng**, hai nhóm **độc lập**, không có giao thoa, cùng định nghĩa chuyển đổi trong một cửa sổ đã trưởng thành đầy đủ. Những điều kiện này phải được **kiểm tra trên dữ liệu thật**, không tự suy ra chỉ từ bảng tổng hợp. Những ví dụ phân khúc và tình huống không có chuyển đổi được ghi rõ là **ví dụ riêng**, không cộng vào thử nghiệm chính.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **estimand**, **đơn vị ngẫu nhiên hóa**, **mẫu số**, **cửa sổ quan sát** và **quy tắc phân tích** trước khi tính uplift.
2. Tính tỷ lệ chuyển đổi, **risk difference**, **relative uplift**, **risk ratio (RR)** và số chuyển đổi tăng thêm trên một quy mô chuẩn.
3. Giải thích vì sao **điểm phần trăm** khác **phần trăm tương đối**, và vì sao uplift tương đối phụ thuộc baseline.
4. Tính **sai số chuẩn và CI 95%** xấp xỉ cho chênh lệch hai tỷ lệ độc lập, ghi rõ phương pháp.
5. Tính khoảng tin cậy cho **RR/uplift tương đối** theo log RR; biết khi nào công thức này không áp dụng được.
6. Diễn giải đúng CI frequentist, mốc không tác động, p-value, ngưỡng hữu ích thực dụng và khả năng **không đủ power**.
7. Đọc kết quả A/B sau các kiểm tra **SRM, dữ liệu thiếu, mẫu chưa trưởng thành, lỗi tracking, phụ thuộc người/cụm và nhiều phép so sánh**.
8. Viết mã Python tái hiện tính toán, thực hiện bootstrap theo **đúng đơn vị quan sát độc lập**, và trình bày một kết luận có điều kiện.

## 2. Từ câu hỏi kinh doanh tới đại lượng cần ước lượng

Giả sử doanh nghiệp thử **giao diện thanh toán mới B** so với **giao diện hiện tại A**. Mỗi người dùng đủ điều kiện được gán vào đúng một nhóm khi tham gia thử nghiệm. KPI chính là:

\[
Y_i=
\begin{cases}
1,& \text{nếu người dùng hoàn tất ít nhất một đơn trong 7 ngày};\\
0,& \text{nếu không, sau khi đã đủ 7 ngày theo dõi}.
\end{cases}
\]

**Một người dùng = một kết quả nhị phân** trong tập phân tích chính, dù người đó mở nhiều phiên hoặc đặt nhiều đơn. Ký hiệu:

- \(p_A=P(Y=1\mid\text{được phân bổ A})\): tỷ lệ chuyển đổi mục tiêu dưới chính sách A.
- \(p_B=P(Y=1\mid\text{được phân bổ B})\): tỷ lệ chuyển đổi mục tiêu dưới chính sách B.
- \(n_A,n_B\): số người dùng đủ điều kiện **có kết quả được ghi nhận theo quy tắc phân tích** ở mỗi nhóm.
- \(x_A,x_B\): số người dùng có \(Y=1\).
- \(\hat p_A=x_A/n_A,\quad\hat p_B=x_B/n_B\): tỷ lệ **ước lượng từ mẫu**.

Estimand tuyệt đối:

\[
\Delta=p_B-p_A.
\]

Estimand tương đối:

\[
\mathrm{RR}=\frac{p_B}{p_A},
\qquad
\mathrm{Uplift}_{\mathrm{relative}}=\mathrm{RR}-1,
\]

với điều kiện \(p_A>0\).

**Cách chọn KPI làm thay đổi estimand:** “có ít nhất một đơn/người” khác với “số đơn/người”, “tỷ lệ đơn thành công trên lượt checkout” và “doanh thu/người”. Không được tính mẫu số là **session** ở một nhóm và **user** ở nhóm kia, hoặc chỉ giữ người đã nhìn thấy B **sau randomization** mà vẫn gọi kết quả là hiệu ứng theo phân bổ.

### 2.1. ITT và tác động trên người thực sự tiếp xúc

Nếu A/B phân bổ ngẫu nhiên theo người, so **mọi người được phân bổ** theo quy tắc định trước là phân tích **intention-to-treat (ITT)** cho *việc được gán* phiên bản. Một số người gán B có thể không thực sự nhìn thấy tính năng, nhưng loại họ ra sau khi xem trạng thái tiếp xúc có thể tạo **selection bias**, bởi khả năng nhìn thấy tính năng có thể liên quan hành vi của họ.

Nếu câu hỏi là tác động **khi thật sự tiếp xúc**, cần thiết kế estimand và phương pháp nhận diện riêng; không mặc định tỷ lệ “chỉ người đã xem tính năng” vẫn mang đặc tính randomization ban đầu.

## 3. Bộ dữ liệu A/B giả định dùng xuyên suốt

Sau khi đủ cửa sổ 7 ngày cho người cuối cùng và đối soát dữ liệu, giả sử báo cáo:

| Thông tin | Đối chứng A | Thử nghiệm B |
| --- | ---: | ---: |
| **Người dùng đủ điều kiện** | **2.000** | **2.000** |
| **Người dùng chuyển đổi** | **200** | **250** |
| Người dùng không chuyển đổi | 1.800 | 1.750 |
| **Tỷ lệ chuyển đổi** | **10,00%** | **12,50%** |

Kiểm tra tổng:

\[
200+1800=2000,\qquad250+1750=2000.
\]

\[
\hat p_A=\frac{200}{2000}=\boxed{0{,}10=10\%},
\qquad
\hat p_B=\frac{250}{2000}=\boxed{0{,}125=12{,}5\%}.
\]

Đây là **số liệu đã được tạo sẵn để học**. Việc hai nhóm có đúng 2.000 người **không tự xác minh** chất lượng randomization, tính nhất quán của định nghĩa KPI, thiếu dữ liệu hay tính độc lập giữa người dùng.

### 3.1. Một bảng kết quả A/B cần có ít nhất những gì?

Không nên chỉ đưa ra **A=10%, B=12,5%**. Cần kèm **tử số và mẫu số**:

- \(n_A=2.000, x_A=200\).
- \(n_B=2.000, x_B=250\).
- Khoảng thời gian, **người dùng nào đủ điều kiện**, định nghĩa chuyển đổi và đơn vị phân bổ.
- Phương pháp xử lý **người không đủ ngày theo dõi**, missing event, trùng người và nhiễm chéo nhóm.

Hai tỷ lệ 10% và 12,5% từ nhóm **20 người** sẽ có bất định rất khác hai tỷ lệ tương ứng từ **2.000 người**. Cỡ mẫu là một phần không thể thiếu của kết luận.

## 4. Uplift tuyệt đối: chênh lệch tỷ lệ theo điểm phần trăm

Ước lượng điểm của **risk difference**:

\[
\widehat{\Delta}
=\hat p_B-\hat p_A
=0{,}125-0{,}10
=\boxed{0{,}025}.
\]

Nhân 100 để trình bày theo **điểm phần trăm (*percentage points, pp*)**:

\[
\boxed{\widehat{\Delta}=+2{,}50\text{ điểm phần trăm}}.
\]

Cách nói đúng là “tỷ lệ chuyển đổi tăng **từ 10% lên 12,5%**, chênh **+2,5 điểm phần trăm**”.

**Không viết “tăng 2,5%”** mà không nói rõ đó là mức tăng tương đối hay tuyệt đối; +2,5% tương đối so với 10% chỉ đưa tỷ lệ lên **10,25%**, không phải 12,5%.

### 4.1. Quy đổi thành chuyển đổi tăng thêm theo cùng quy mô

Nếu áp dụng một trong hai phiên bản cho **1.000 người dùng tương tự nhau** và các tỷ lệ giữ nguyên:

\[
1000\hat p_A=100,\qquad1000\hat p_B=125.
\]

Chênh lệch chuyển đổi kỳ vọng:

\[
1000\widehat{\Delta}
=1000(0{,}025)
=\boxed{+25\text{ chuyển đổi/1.000 người dùng}}.
\]

Nếu áp dụng cho **10.000 người dùng**, chênh lệch kỳ vọng theo mô hình tuyến tính này là **+250 chuyển đổi**, nhưng đây không phải lời hứa sẽ có thêm chính xác 250 đơn. Mức tăng thật có thể khác do **bất định của tham số, dao động tương lai và khác biệt quần thể rollout**.

Trong báo cáo kinh doanh, **điểm phần trăm** hữu ích vì quy đổi thành mức tăng chuyển đổi trên cùng mẫu số, từ đó có thể phân tích biên lợi nhuận và chi phí.

## 5. Uplift tương đối và risk ratio

Uplift tương đối lấy **chênh tuyệt đối chia cho tỷ lệ đối chứng**:

\[
\widehat{\mathrm{Uplift}}_{\mathrm{relative}}
=\frac{\hat p_B-\hat p_A}{\hat p_A}
=\frac{0{,}025}{0{,}10}
=\boxed{0{,}25=+25\%}.
\]

Tương đương, **risk ratio**:

\[
\widehat{\mathrm{RR}}
=\frac{\hat p_B}{\hat p_A}
=\frac{0{,}125}{0{,}10}
=\boxed{1{,}25}.
\]

Kết luận: **tỷ lệ chuyển đổi B bằng 1,25 lần A**, hoặc **cao hơn 25% tương đối** so với A. **Không phải** tỷ lệ chuyển đổi tăng thêm 25 điểm phần trăm.

| Thước đo | Giá trị trong ví dụ | Điểm chuẩn không tác động |
| --- | ---: | ---: |
| Tỷ lệ A | 10,00% | — |
| Tỷ lệ B | 12,50% | — |
| **Chênh tuyệt đối B − A** | **+2,50 điểm %** | **0** |
| **Uplift tương đối** | **+25,0%** | **0%** |
| **RR = B/A** | **1,25** | **1** |
| Chuyển đổi thêm / 1.000 người | **+25 kỳ vọng** | **0** |

### 5.1. Tại sao luôn báo cả tuyệt đối lẫn tương đối?

Xét một **tình huống riêng**, không phải phân khúc của thử nghiệm chính:

| Kịch bản giả định | Baseline | Phương án mới | Chênh tuyệt đối | Uplift tương đối |
| --- | ---: | ---: | ---: | ---: |
| Nền thấp | 2% | 4% | **+2 điểm %** | **+100%** |
| Nền cao | 20% | 22% | **+2 điểm %** | **+10%** |

Hai tình huống cùng thêm **20 chuyển đổi kỳ vọng trên 1.000 người**, nhưng headline **“+100%”** và **“+10%”** trông rất khác. Độ lớn tác động **theo nghiệp vụ** thường được hiểu rõ hơn khi hiển thị cả **chênh theo điểm phần trăm** và **uplift tương đối gắn với baseline**.

### 5.2. Khi baseline bằng 0 hoặc rất nhỏ

Nếu \(\hat p_A=0\), công thức \(\hat p_B/\hat p_A\) và relative uplift **không xác định hoặc không hữu hạn**. Không gán tùy tiện “uplift vô hạn = sản phẩm tốt vô hạn”. Với biến cố hiếm, khoảng RR trên thang log dùng công thức thông thường cũng có thể không áp dụng khi một ô sự kiện bằng 0.

Khi đó nên:

- Báo **tử số/mẫu số**, chênh tỷ lệ tuyệt đối và khoảng được chọn theo đúng dữ liệu hiếm.
- Xem xét **score/exact/likelihood-based** hoặc cách hiệu chỉnh zero có lý do thống kê, công bố rõ lựa chọn.
- Không tự cộng `+1` vào cả hai nhóm chỉ để công thức chạy rồi trình bày như số liệu quan sát ban đầu.

## 6. Khoảng tin cậy cho chênh lệch tuyệt đối

Ước lượng +2,5 điểm phần trăm là **một điểm từ một mẫu thử nghiệm**. Ngay cả khi phân bổ ngẫu nhiên đúng, hai tỷ lệ ước lượng vẫn dao động giữa các mẫu. Cần mô tả **độ bất định chọn mẫu** của chênh lệch bằng CI hoặc phương pháp suy luận đã định trước.

### 6.1. Sai số chuẩn hai tỷ lệ độc lập

Với dữ liệu Bernoulli độc lập ở hai nhóm, sai số chuẩn **không gộp** của chênh lệch tỷ lệ:

\[
\widehat{SE}(\hat p_B-\hat p_A)
=\sqrt{
\frac{\hat p_B(1-\hat p_B)}{n_B}
+
\frac{\hat p_A(1-\hat p_A)}{n_A}
}.
\]

Thay số:

\[
\frac{0{,}125(0{,}875)}{2000}
=0{,}0000546875,
\]

\[
\frac{0{,}10(0{,}90)}{2000}
=0{,}000045.
\]

\[
\widehat{SE}
=\sqrt{0{,}0000996875}
\approx\boxed{0{,}009984}.
\]

SE tính trên **thang tỷ lệ**; nhân 100 để nói **khoảng 0,9984 điểm phần trăm**. Đây là sai số chuẩn của **ước lượng chênh lệch**, không phải độ lệch chuẩn của hành vi 0/1 của một người.

### 6.2. CI Wald xấp xỉ 95% cho risk difference

Với độ tin cậy danh nghĩa 95%, lấy \(z_{0,975}\approx1,96\):

\[
CI_{95\%}(\Delta)
\approx\widehat{\Delta}
\pm1{,}96\,\widehat{SE}.
\]

\[
=0{,}025\pm1{,}96(0{,}009984)
\]

\[
\approx0{,}025\pm0{,}019569
\]

\[
\boxed{
CI_{95\%}(\Delta)\approx
[0{,}00543;\ 0{,}04457].
}
\]

Trên thang điểm phần trăm:

\[
\boxed{
+2{,}50\text{ điểm phần trăm},
\quad CI_{95\%}\approx[+0{,}54;\ +4{,}46]
\text{ điểm phần trăm}.
}
\]

**Cận dưới rất quan trọng:** theo cách dựng khoảng này, dữ liệu còn tương thích với mức tăng **nhỏ hơn nhiều so với +2,5 điểm phần trăm**. Chỉ trình bày điểm ước lượng +2,5 mà không có CI sẽ che phần bất định lớn này.

### 6.3. Đây chỉ là khoảng Wald, không phải công thức vạn năng

Khoảng trên dùng **xấp xỉ chuẩn Wald không gộp**, thuận tiện để học và đối chiếu. Với **mẫu nhỏ, tỷ lệ rất gần 0 hoặc 1, biến cố hiếm hoặc ô bằng 0**, khoảng Wald có thể có **độ bao phủ kém**, thậm chí có cận phi thực tế.

Các lựa chọn khác gồm:

- **Newcombe–Wilson** cho chênh hai tỷ lệ độc lập.
- Khoảng kiểu **score** hoặc các phương pháp chính xác/likelihood phù hợp với estimand.
- **Bootstrap** đúng đơn vị độc lập, nếu điều kiện lấy mẫu lại và cỡ mẫu phù hợp.
- Mô hình có **cluster/strata/covariate** cùng SE tương ứng khi thiết kế không còn là hai nhóm Bernoulli độc lập đơn giản.

**Không lấy CI riêng của tỷ lệ A rồi trừ CI riêng của B** để mặc định tạo CI đúng cho \(p_B-p_A\). Cần dựng khoảng trực tiếp cho **đại lượng chênh lệch**, xét phương sai và hiệp phương sai nếu có phụ thuộc.

## 7. Khoảng tin cậy cho uplift tương đối không chỉ là đổi đơn vị

Relative uplift là:

\[
U=\frac{p_B-p_A}{p_A}=\frac{p_B}{p_A}-1
=\mathrm{RR}-1.
\]

Khác với việc nhân chênh tuyệt đối với 100 để đổi sang điểm phần trăm, tính CI của \(U\) phải tính đến việc **mẫu số \(p_A\) cũng là một đại lượng ước lượng ngẫu nhiên**.

**Sai thường gặp:** lấy CI tuyệt đối \([+0,54;+4,46]\) điểm phần trăm chia cho tỷ lệ A quan sát **10%** rồi kết luận uplift CI là khoảng **[+5,4%; +44,6%]**. Phép làm đó coi 10% là hằng số biết chắc, **không phản ánh đầy đủ bất định của tỷ lệ A** và không phải khoảng RR theo log.

### 7.1. Khoảng cho log risk ratio

Với \(x_A,x_B>0\), dữ liệu nhị thức độc lập và cỡ mẫu phù hợp, một xấp xỉ phổ biến:

\[
\widehat{SE}(\log\widehat{RR})
=\sqrt{
\frac{1}{x_B}-\frac{1}{n_B}
+
\frac{1}{x_A}-\frac{1}{n_A}
}.
\]

Thay số:

\[
\widehat{SE}(\log\widehat{RR})
=\sqrt{
\frac1{250}-\frac1{2000}
+
\frac1{200}-\frac1{2000}
}
\]

\[
=\sqrt{0{,}008}
\approx\boxed{0{,}08944}.
\]

\[
\log(\widehat{RR})=\log(1{,}25)
\approx\boxed{0{,}22314}.
\]

Khoảng trên thang log:

\[
\log(\widehat{RR})
\pm1{,}96\,\widehat{SE}(\log\widehat{RR}).
\]

Lấy hàm mũ hai đầu để trở về thang RR:

\[
\boxed{
CI_{95\%}(RR)\approx[1{,}049;\ 1{,}490].
}
\]

Do \(U=RR-1\), **chỉ sau khi đã tính CI trên thang RR**, ta trừ 1 ở hai cận:

\[
\boxed{
CI_{95\%}(\mathrm{relative\ uplift})
\approx[+4{,}9\%;\ +49{,}0\%].
}
\]

### 7.2. Hai khoảng khác nhau đang trả lời hai câu hỏi khác nhau

| Đại lượng mục tiêu | Ước lượng điểm | Khoảng 95% theo phương pháp đã nêu | Đơn vị |
| --- | ---: | --- | --- |
| **Risk difference** \(p_B-p_A\) | **+2,50** | **[+0,54; +4,46]** | **Điểm phần trăm** |
| **Risk ratio** \(p_B/p_A\) | **1,25** | **[1,049; 1,490]** | Tỷ số |
| **Relative uplift** \(RR-1\) | **+25,0%** | **[+4,9%; +49,0%]** | Phần trăm tương đối |

Khoảng của risk difference và khoảng của relative uplift **không cần** khớp khi đổi qua baseline quan sát, vì chúng được dựng cho **hai estimand và phép biến đổi thống kê khác nhau**. Không gọi một khoảng “đúng hơn tuyệt đối” nếu chưa xem loại dữ liệu và mục đích.

### 7.3. RR khác odds ratio (OR)

Nếu tính odds chuyển đổi trong B:

\[
\mathrm{odds}_B=\frac{250}{1750},
\qquad
\mathrm{odds}_A=\frac{200}{1800}.
\]

Odds ratio:

\[
\widehat{OR}
=\frac{250/1750}{200/1800}
\approx\boxed{1{,}286}.
\]

**OR ≈ 1,286 không có nghĩa xác suất chuyển đổi tăng 28,6%**. Trong ví dụ, RR = 1,25 và uplift tương đối = +25%. Khi xuất kết quả từ hồi quy logistic, phải ghi đúng OR, và nếu cần giải thích kinh doanh hãy chuyển về **xác suất dự báo/risk difference** theo mô hình và quần thể phù hợp.

## 8. Diễn giải CI và kết luận thống kê đúng mức

Theo cách hiểu **frequentist**, quy trình dựng khoảng tin cậy danh nghĩa 95% được thiết kế để, dưới các giả định đúng và qua nhiều lần lặp quá trình lấy mẫu, khoảng **xấp xỉ 95% những lần lập sẽ chứa giá trị tham số thật**. Sau khi có dữ liệu, tham số là giá trị cố định chưa biết; khoảng hiện tại là một kết quả đã thu được.

**Cách nói phù hợp:**

> Uplift tuyệt đối ước lượng **+2,50 điểm phần trăm** với CI Wald 95% xấp xỉ **[+0,54; +4,46] điểm phần trăm**. Theo mô hình hai nhóm độc lập, khoảng không chứa 0, nên dữ liệu cung cấp bằng chứng về khác biệt dương ở ngưỡng tương ứng với kiểm định hai phía 5% dựa trên xấp xỉ đó.

**Không nên nói:**

- “Có chính xác **95% xác suất** hiệu ứng thật nằm trong khoảng này” như một xác suất hậu nghiệm của tham số theo cách tiếp cận frequentist.
- “95% người dùng nhận thêm từ 0,54 đến 4,46 điểm phần trăm xác suất chuyển đổi.”
- “Cả khoảng đều dương nên **chắc chắn** B tốt hơn A trong mọi bối cảnh tương lai.”
- “B tăng 25% nên 25% người dùng chưa mua sẽ mua.”
- “Không có bias vì p-value nhỏ hoặc CI hẹp.”

CI mô tả **bất định chọn mẫu theo mô hình**, không bao gồm mọi sai lệch do **lỗi tracking, mất dữ liệu khác nhau, nhiễm chéo, mùa vụ hoặc thiết kế không hợp lệ**.

### 8.1. Quan hệ với kiểm định hai tỷ lệ

Trong ví dụ, nếu làm **kiểm định z hai tỷ lệ với phương sai gộp dưới \(H_0:p_A=p_B\)**:

\[
\hat p_{\mathrm{pooled}}
=\frac{200+250}{2000+2000}
=\boxed{0{,}1125}.
\]

\[
SE_{H_0}
=\sqrt{
\hat p_{\mathrm{pooled}}(1-\hat p_{\mathrm{pooled}})
\left(\frac1{n_A}+\frac1{n_B}\right)}
\approx\boxed{0{,}009992}.
\]

\[
z=\frac{0{,}025}{0{,}009992}
\approx\boxed{2{,}502},
\]

cho **p-value hai phía xấp xỉ 0,012**. Giá trị có thể khác một chút nếu dùng kiểm định score với hiệu chỉnh liên tục, Fisher exact hoặc phương pháp khác.

**Ghi rõ hai phương pháp:** CI ở mục 6 là **Wald không gộp** cho chênh lệch, còn kiểm định z vừa nêu dùng **phương sai gộp theo null**. Chúng cùng đưa ra tín hiệu trong ví dụ nhưng **không phải cặp quy trình đảo ngược đại số chính xác trong mọi dữ liệu**. Nếu cần một cặp kiểm định–CI nhất quán chặt chẽ, sử dụng quy trình **score/inversion** tương ứng và ghi lại lựa chọn trong kế hoạch phân tích.

### 8.2. “Không khác biệt có ý nghĩa” khác với “tương đương”

Nếu trong một A/B khác ta đo được **+0,5 điểm phần trăm** với CI 95% **[−1,5; +2,5] điểm phần trăm**, khoảng chứa 0 nên chưa đủ bằng chứng hai phía để bác bỏ không khác biệt. Nhưng nó cũng chứa tác động có ý nghĩa nghiệp vụ, nên **không kết luận hai phiên bản tương đương**.

Muốn nói “tương đương trong phạm vi ±1 điểm phần trăm” hoặc “B không kém A quá 1 điểm phần trăm” cần **biên tương đương/non-inferiority và phương pháp kiểm định, mức alpha, cỡ mẫu được xác định phù hợp từ trước**. Không dùng p-value lớn thay cho một kiểm định tương đương.

## 9. Từ uplift sang ngưỡng lợi ích kinh doanh

Giả sử chỉ trong tình huống minh họa này:

- Một chuyển đổi tăng thêm đem lại **40.000 VND đóng góp biên** sau chi phí biến đổi.
- Áp dụng B có thêm chi phí **700 VND trên mỗi người dùng**.
- Dự kiến áp dụng cho **1.000 người dùng tương đương**.
- Không có tác động khác đến hoàn tiền, chất lượng đơn, giữ chân, khiếu nại hoặc chi phí hệ thống — **giả định mạnh để minh họa**.

Chi phí tăng thêm:

\[
1000\times700=\boxed{700.000\text{ VND}}.
\]

Tỷ lệ tăng chuyển đổi để hòa vốn:

\[
\Delta_{\mathrm{BE}}=\frac{700}{40.000}
=0{,}0175
=\boxed{+1{,}75\text{ điểm phần trăm}}.
\]

Ở ước lượng điểm **+2,5 điểm phần trăm**:

\[
1000\times0{,}025=25\text{ chuyển đổi tăng thêm kỳ vọng}.
\]

\[
\text{Lợi ích ròng kỳ vọng theo ước lượng điểm}
=25\times40.000-700.000
=\boxed{+300.000\text{ VND}}.
\]

### 9.1. Quy đổi CI của risk difference sang kết quả trên 1.000 người

Với hàm tiền **tuyến tính** và coi **40.000 VND/conversion** và **700 VND/người** là **hằng số biết chắc**, ta đổi hai đầu CI của chênh lệch:

| Mốc | Chênh tỷ lệ | Chuyển đổi tăng thêm kỳ vọng / 1.000 người | Giá trị ròng quy đổi |
| --- | ---: | ---: | ---: |
| **Cận dưới CI** | **+0,54 điểm %** | **≈5,43** | **≈−483.000 VND** |
| **Ước lượng điểm** | **+2,50 điểm %** | **25,00** | **+300.000 VND** |
| **Cận trên CI** | **+4,46 điểm %** | **≈44,57** | **≈+1.083.000 VND** |

Công thức giá trị ròng trên cùng 1.000 người:

\[
G(\Delta)=1000\Delta(40.000)-1000(700).
\]

Vì \(G\) tăng tuyến tính theo \(\Delta\), khoảng cho **giá trị ròng kỳ vọng có điều kiện trên các hằng số kinh tế này** có thể được quy đổi trực tiếp từ khoảng risk difference. **Nó chưa phải khoảng dự đoán lãi lỗ thực tế của 1.000 người tới**, chưa bao gồm dao động số chuyển đổi thực tế và bất định của chi phí/biên lợi nhuận.

**Kết luận hợp lý:** dù CI của chênh lệch **không chứa 0**, nó vẫn chứa những mức nhỏ hơn **+1,75 điểm phần trăm**. Vì thế dữ liệu **chưa xác nhận chắc chắn rằng tác động vượt ngưỡng hòa vốn** ở cùng mức tin cậy và trong các giả định kinh tế này.

### 9.2. Không dùng “thống kê có ý nghĩa” làm nút triển khai duy nhất

Một quyết định ra mắt nên xem đồng thời:

1. **Hướng và độ lớn hiệu ứng:** risk difference và relative uplift.
2. **Độ chính xác:** CI có bao phủ các mức giảm, tăng nhỏ hoặc tăng lớn?
3. **Mức đủ hữu ích:** ngưỡng lợi ích ròng hoặc mục tiêu chiến lược tối thiểu.
4. **Guardrail:** hoàn tiền, chất lượng đơn, crash, thời gian tải, khiếu nại.
5. **Tính đại diện và khả năng tái lập:** tập thử nghiệm có giống tập rollout không, thay đổi có phụ thuộc mùa vụ?
6. **Chi phí sai lầm và giá trị thử thêm:** cần thêm dữ liệu hay triển khai giới hạn để kiểm soát rủi ro?

Nếu hiệu ứng thực là +2,5 điểm phần trăm, trung bình mô hình cho lãi dương; nhưng **độ bất định hiện tại** chưa đủ để loại trừ mức lợi ích ròng âm.

## 10. Bootstrap để kiểm tra bất định của uplift

Khi dữ liệu là **một dòng cho mỗi người dùng độc lập**, có thể lấy lại mẫu (*bootstrap*) có hoàn lại **bên trong từng nhóm A và B**:

1. Lấy ngẫu nhiên có hoàn lại \(n_A=2000\) kết quả 0/1 từ A.
2. Tương tự lấy \(n_B=2000\) kết quả từ B.
3. Tính \(\hat p_A^\ast,\hat p_B^\ast\), chênh \(\Delta^\ast\) và RR nếu \(\hat p_A^\ast>0\).
4. Lặp nhiều lần để xem **phân phối lấy mẫu gần đúng** của estimand.
5. Chọn phương pháp CI phù hợp, ví dụ percentile/BCa nếu các điều kiện có thể đáp ứng.

Bootstrap **không sửa lỗi ngẫu nhiên hóa, tracking hoặc thiên lệch chọn mẫu**; nó chỉ mô phỏng lại biến động từ mẫu hiện có theo quy tắc lấy lại mẫu. Với mẫu nhỏ, sự kiện hiếm, số 0, phân phối rời rạc hoặc dữ liệu phụ thuộc, percentile CI đơn giản có thể có **độ bao phủ kém**.

### 10.1. Nếu một người có nhiều dòng sự kiện?

Giả sử người dùng mở 10 phiên trong kỳ và ở bảng dữ liệu có 10 dòng. Nếu rút lại mẫu **theo phiên**, bootstrap có thể coi 10 phiên là 10 người độc lập và làm CI **quá hẹp**.

Cần rút lại mẫu theo **người dùng** hoặc **cụm được randomize**; nếu KPI là cấp người, tổng hợp về **một dòng/người** trước. Nếu randomization theo cửa hàng, phải xem phương pháp **cluster bootstrap/cluster-robust** và số lượng cửa hàng, không tự lấy mọi đơn hàng làm quan sát độc lập.

### 10.2. Hình dạng khoảng có thể không đối xứng

CI Wald cho chênh lệch có dạng đối xứng quanh điểm ước lượng, nhưng CI của **RR trên log scale** thường **không đối xứng trên thang RR**. Đây là điều bình thường do phép biến đổi hàm mũ, không phải lỗi tính toán.

Đối với uplift tương đối, nên trình bày **cận dưới và trên** thay vì chỉ viết “+25% ± một tỷ lệ phần trăm” vốn có thể dẫn đến hiểu sai rằng khoảng có đơn vị đối xứng.

## 11. Trước khi tính uplift: kiểm tra tính hợp lệ của A/B

Một A/B có bảng đẹp nhưng sai thiết kế có thể cho ra **CI rất chính xác quanh một kết quả sai lệch**. Cần xác nhận:

| Kiểm tra | Câu hỏi bắt buộc | Hậu quả nếu sai |
| --- | --- | --- |
| **Randomization** | Có gán theo khóa người dùng ổn định, không đổi nhóm giữa các phiên? | Nhiễm chéo, vi phạm định nghĩa hiệu ứng. |
| **Sample Ratio Mismatch (SRM)** | Số người gán A/B có hợp lý so với tỷ lệ thiết kế không? | Lỗi phân bổ hoặc lọc sau phân bổ, nguy cơ thiên lệch. |
| **Đơn vị phân tích** | `user_id` duy nhất hay có trùng do nhiều session/đơn? | Sai mẫu số, SE quá nhỏ. |
| **Cửa sổ kết quả** | Mọi người đã đủ 7 ngày quan sát chưa? | Cohort chưa trưởng thành, so sánh không đồng đều. |
| **Tracking** | Event đơn thành công có ghi nhận cùng quy tắc ở A và B không? | Uplift có thể là artefact. |
| **Missingness** | Thiếu người hoặc thiếu event có khác giữa A/B? | Conditioning sau phân bổ gây selection bias. |
| **Eligibility** | Cả hai nhóm dùng cùng điều kiện vào thử nghiệm? | Hai quần thể khác nhau, estimand bị thay đổi. |
| **Thời điểm** | Có ngày lễ, release phụ, khuyến mãi hoặc sự cố ảnh hưởng một nhóm không? | Hiệu ứng không tách được với thay đổi đồng thời. |
| **Cụm và giao thoa** | Có nhiều người trong một cửa hàng/hộ ảnh hưởng lẫn nhau không? | Giả định độc lập, estimand và SE cần thay đổi. |
| **Guardrail** | Có tăng lỗi, hoàn tiền, latency, churn không? | Không thể khuyến nghị chỉ theo conversion. |

### 11.1. SRM dùng để kiểm tra phân bổ, không phải kiểm định uplift

Trong ví dụ chính, số người A và B đều **2.000**, phù hợp tỷ lệ kỳ vọng 50:50 ở cấp bảng. Nhưng chỉ có số tổng bằng nhau **chưa xác minh được mọi lỗi phân bổ hoặc tracking**. Một sai sót có thể ảnh hưởng cả hai nhóm tương tự hoặc xuất hiện ở phân khúc.

Nếu thiết kế 50:50 nhưng đếm **2.200 ở A, 1.800 ở B**, tổng 4.000, kiểm tra Pearson SRM:

\[
\chi^2
=\frac{(2200-2000)^2}{2000}
+\frac{(1800-2000)^2}{2000}
=\boxed{40}.
\]

Đây là chênh phân bổ đáng điều tra, không phải bằng chứng B có hiệu quả. Khi SRM nghiêm trọng, **không tự cân bằng bằng cách xóa 200 người của A** rồi tiếp tục phân tích như một randomization hợp lệ.

### 11.2. Chuyển đổi trong 7 ngày cần dữ liệu trưởng thành

Nếu người vào thử nghiệm hôm nay và người khác vào tuần trước, không được so “đã chuyển đổi đến hiện tại” mà chưa cho họ **cùng 7 ngày**. Người vừa tham gia chưa chuyển đổi không nhất thiết là người thất bại; họ có thể chuyển đổi vào ngày thứ 4 hoặc 6.

Một quy tắc đơn giản là chỉ đọc kết quả đã **hoàn tất cửa sổ 7 ngày** theo hợp đồng dữ liệu. Việc lọc cohort quá mới phải được **định trước và áp dụng đối xứng**, không bỏ dữ liệu bất lợi của một nhóm sau khi nhìn kết quả.

## 12. Phân khúc, Simpson's paradox và baseline khác nhau

Khi chia A/B theo loại người dùng, kênh hoặc nền tảng, có hai vấn đề:

1. **Mức nền có thể khác nhau**, nên cùng chênh tuyệt đối cho relative uplift khác nhau.
2. **Cơ cấu các phân khúc có thể khác giữa hai nhóm**, khiến tỷ lệ gộp phản ánh cả cơ cấu lẫn mức tác động trong từng nhóm.

### 12.1. Minh họa độc lập về baseline

Trong hai phân khúc **giả định riêng** với mỗi phân khúc có đủ n:

| Phân khúc | Tỷ lệ A | Tỷ lệ B | Uplift tuyệt đối | Uplift tương đối |
| --- | ---: | ---: | ---: | ---: |
| Khách mới | 5% | 7% | **+2 điểm %** | **+40%** |
| Khách cũ | 25% | 27% | **+2 điểm %** | **+8%** |

Hai nhóm đều tăng **+20 chuyển đổi kỳ vọng trên 1.000 người**, nhưng mẫu số baseline khác khiến headline tương đối khác nhau mạnh. Nếu đưa ra quyết định về giá trị kinh doanh, cần xem **số người, giá trị chuyển đổi và chi phí** của từng phân khúc.

### 12.2. Không kết luận “hiệu ứng khác nhau giữa phân khúc” vì một p-value nhỏ, một p-value lớn

Giả sử phân khúc X có p-value <0,05 và phân khúc Y có p-value >0,05. Điều đó **không tự chứng minh hai hiệu ứng khác nhau**. Muốn kiểm tra dị biệt hiệu ứng, cần mô hình **tương tác hoặc chênh lệch giữa hai hiệu ứng** cùng sai số chuẩn phù hợp.

Nếu thăm dò hàng chục phân khúc sau khi xem kết quả, việc chọn phân khúc có uplift nổi bật tạo **multiple-testing/selection bias**. Hãy phân biệt **phân khúc xác định trước** và **khám phá sau thử nghiệm**, ghi kích thước mẫu, số chuyển đổi và CI từng nhóm.

### 12.3. Khi cơ cấu khác nhau, tỷ lệ gộp có thể gây hiểu nhầm

Tỷ lệ chuyển đổi gộp luôn là:

\[
\hat p_{\mathrm{all}}
=\frac{\sum_s x_s}{\sum_s n_s}
=\sum_s\frac{n_s}{\sum_jn_j}\hat p_s.
\]

Tỷ lệ gộp là **trung bình có trọng số theo số người của mỗi phân khúc**, không phải trung bình đơn giản các tỷ lệ phân khúc. Nếu nhóm A/B khác cơ cấu phân khúc đáng kể, sự khác biệt gộp có thể phản ánh **mức nền khác nhau** chứ không chỉ hiệu ứng biến thể.

Trong A/B randomization hợp lệ, cơ cấu theo biến **trước can thiệp** nên cân bằng **theo kỳ vọng**; điều này không bảo đảm cân bằng hoàn toàn trong một lần thử. Nếu định điều chỉnh, phải dùng biến trước can thiệp phù hợp, xác định estimand và kế hoạch phân tích rõ ràng, không tự chọn trọng số chỉ vì làm uplift cao hơn.

## 13. Khi nào công thức hai nhóm độc lập không phù hợp?

| Tình huống | Vấn đề | Hướng xử lý cần xem |
| --- | --- | --- |
| Mỗi người có **nhiều lần đo** | Các quan sát cùng người tương quan | Một KPI/người hoặc phương pháp theo cụm/ghép cặp. |
| Randomize theo **cửa hàng** | Người cùng cửa hàng chia sẻ ảnh hưởng | Phân tích và SE ở cấp cluster, đủ số cụm. |
| A/B **trước–sau cùng người** | Hai kết quả có covariance | Phương pháp cặp/longitudinal, không dùng SE hai nhóm độc lập. |
| **Crossover** giữa các phiên bản | Carryover hoặc thay đổi hành vi | Mô hình theo thiết kế crossover và period effects. |
| **Sequential testing** với dừng linh hoạt | Peeking làm thay đổi lỗi loại I | Group sequential/always-valid methods phù hợp. |
| **Nhiều biến thể/KPI chính** | Gia tăng cơ hội báo hiệu giả | Kế hoạch đa kiểm định, phân bổ alpha và power. |
| **Biến cố hiếm hoặc ô bằng 0** | Wald/log RR không ổn định | Score, exact hoặc phương pháp chuyên biệt. |
| **Dữ liệu quan sát không randomize** | Chênh tỷ lệ có thể bị confounding | Thiết kế nhân quả, mô hình confounder và sensitivity. |

Điều quan trọng không phải “công thức phức tạp hơn sẽ luôn đúng”, mà là **công thức phải phản ánh đơn vị ngẫu nhiên hóa, cách đo KPI và cơ chế dữ liệu**.

## 14. Python: tái hiện uplift và khoảng tin cậy từ bảng gộp

Đoạn mã tự chứa dữ liệu học tập. Khi dùng dữ liệu thật, cần tạo bảng từ **tập người dùng duy nhất đã đủ ngày theo dõi** và đối soát số chuyển đổi trước.

### 14.1. Tính điểm ước lượng và CI cho risk difference

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

ab = pd.DataFrame({
    "variant": ["A", "B"],
    "users": [2000, 2000],
    "converted": [200, 250],
})

assert ab["variant"].is_unique
assert (ab["users"] > 0).all()
assert (ab["converted"] >= 0).all()
assert (ab["converted"] <= ab["users"]).all()
assert ab["users"].sum() == 4000

ab["not_converted"] = ab["users"] - ab["converted"]
ab["conversion_rate"] = ab["converted"] / ab["users"]
ab = ab.set_index("variant")

n_a = int(ab.loc["A", "users"])
n_b = int(ab.loc["B", "users"])
x_a = int(ab.loc["A", "converted"])
x_b = int(ab.loc["B", "converted"])
p_a = float(ab.loc["A", "conversion_rate"])
p_b = float(ab.loc["B", "conversion_rate"])

delta = p_b - p_a
rr = p_b / p_a
relative_uplift = rr - 1

se_delta = np.sqrt(
    p_b * (1 - p_b) / n_b
    + p_a * (1 - p_a) / n_a
)
z95 = norm.ppf(0.975)
ci_delta = np.array([
    delta - z95 * se_delta,
    delta + z95 * se_delta,
])

assert np.isclose(p_a, 0.10)
assert np.isclose(p_b, 0.125)
assert np.isclose(delta, 0.025)
assert np.isclose(rr, 1.25)
assert np.isclose(relative_uplift, 0.25)
assert np.isclose(se_delta, 0.00998436, atol=1e-7)
np.testing.assert_allclose(ci_delta, [0.00543, 0.04457], atol=2e-5)

print(ab)
print("Absolute uplift (percentage points):", delta * 100)
print("Relative uplift (%):", relative_uplift * 100)
print("Risk difference CI (pp):", ci_delta * 100)
~~~

**Chỉ nhân 100 một lần** khi hiển thị điểm phần trăm. Trong Python, `delta=0.025` là tỷ lệ; `delta*100=2.5` là **2,5 điểm phần trăm**. Việc viết `delta=2.5` rồi tiếp tục nhân 100 sẽ tạo sai số gấp 100 lần.

### 14.2. Khoảng cho log RR, uplift tương đối và p-value hai phía

~~~python
from scipy.stats import norm

assert x_a > 0 and x_b > 0
se_log_rr = np.sqrt(
    1 / x_b - 1 / n_b
    + 1 / x_a - 1 / n_a
)
log_rr = np.log(rr)
ci_rr = np.exp([
    log_rr - z95 * se_log_rr,
    log_rr + z95 * se_log_rr,
])
ci_relative_uplift_pct = (ci_rr - 1) * 100

# Z-test hai ty le voi pooled variance duoi H0.
p_pooled = (x_a + x_b) / (n_a + n_b)
se_null = np.sqrt(
    p_pooled * (1 - p_pooled)
    * (1 / n_a + 1 / n_b)
)
z_stat = delta / se_null
p_two_sided = 2 * norm.sf(abs(z_stat))

assert np.isclose(se_log_rr, np.sqrt(0.008))
np.testing.assert_allclose(ci_rr, [1.049, 1.490], atol=0.001)
assert 0.011 < p_two_sided < 0.014

print("RR:", rr)
print("RR CI 95%:", ci_rr)
print("Relative uplift CI 95%, %:", ci_relative_uplift_pct)
print("Z pooled:", z_stat, "p-value two-sided:", p_two_sided)
~~~

`ci_relative_uplift_pct` được tạo bằng **cận CI của RR trừ 1**, không phải chia CI của risk difference cho baseline 10%. Hãy ghi rõ CI cho risk difference ở đoạn trước dùng **Wald không gộp**, trong khi z-test ở đây dùng **phương sai gộp theo null**.

### 14.3. Khoảng Newcombe–Wilson để đối chiếu khi môi trường có statsmodels

~~~python
# Tùy chọn: statsmodels hỗ trợ các phương pháp CI khác.
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
)

# count1/nobs1 = B, count2/nobs2 = A
newcombe_ci = confint_proportions_2indep(
    count1=x_b,
    nobs1=n_b,
    count2=x_a,
    nobs2=n_a,
    compare="diff",
    method="newcomb",
    alpha=0.05,
)

print(
    "Newcombe-Wilson CI of risk difference (pp):",
    100 * np.asarray(newcombe_ci),
)
~~~

Phương pháp Newcombe có thể cho cận khác đôi chút so với Wald; nó không có nhiệm vụ “khớp từng chữ số” với ví dụ Wald. Chọn phương pháp theo thiết kế và điều kiện dữ liệu **từ trước**, ghi thư viện/phiên bản để tái lập kết quả. Với dữ liệu có **cluster hoặc cặp**, không tự dùng hàm hai tỷ lệ độc lập.

## 15. Python: quy đổi kết quả sang giá trị và bootstrap

### 15.1. Ngưỡng hòa vốn và khoảng cho giá trị kỳ vọng

~~~python
# Chạy sau các khối 14.1–14.2.
rollout_users = 1000
margin_per_extra_conversion_vnd = 40_000
rollout_cost_per_user_vnd = 700

break_even_delta = (
    rollout_cost_per_user_vnd
    / margin_per_extra_conversion_vnd
)

def expected_net_value_vnd(difference):
    extra_conversions = rollout_users * difference
    return (
        extra_conversions * margin_per_extra_conversion_vnd
        - rollout_users * rollout_cost_per_user_vnd
    )

point_net = expected_net_value_vnd(delta)
ci_net = expected_net_value_vnd(ci_delta)

assert np.isclose(break_even_delta, 0.0175)
assert np.isclose(point_net, 300_000)
np.testing.assert_allclose(
    ci_net, [-482_760, 1_082_760], atol=10
)

print("Break-even effect (pp):", break_even_delta * 100)
print("Expected net at point estimate (VND):", point_net)
print("Confidence interval of expected net, VND:", ci_net)
~~~

Đây là **phép đổi thang tuyến tính** khi biên lợi nhuận và chi phí được **coi là hằng số**. Không gọi `ci_net` là khoảng dự đoán lãi/lỗ thực tế, và không làm tròn 5,43 kỳ vọng chuyển đổi thành 5 sự kiện chắc chắn.

### 15.2. Bootstrap theo người dùng, lấy mẫu lại riêng từng nhóm

Từ bảng gộp, ta tạo ra **mảng 0/1 giả định tương ứng chính xác số chuyển đổi đã biết**. Vì ví dụ không có covariate hoặc cấu trúc cụm, mỗi người được coi là một quan sát độc lập. Với dữ liệu thật, tốt hơn nên lấy trực tiếp **một dòng/người dùng** sau kiểm tra grain.

~~~python
import numpy as np

control = np.concatenate([
    np.ones(200, dtype=int),
    np.zeros(1800, dtype=int),
])
treatment = np.concatenate([
    np.ones(250, dtype=int),
    np.zeros(1750, dtype=int),
])
assert len(control) == len(treatment) == 2000
assert control.mean() == 0.10
assert treatment.mean() == 0.125

rng = np.random.default_rng(2026)
B = 3000
boot_diff = np.empty(B)
boot_rr = np.empty(B)

for b in range(B):
    a_sample = rng.choice(control, size=len(control), replace=True)
    b_sample = rng.choice(treatment, size=len(treatment), replace=True)
    pa_star, pb_star = a_sample.mean(), b_sample.mean()
    boot_diff[b] = pb_star - pa_star
    boot_rr[b] = pb_star / pa_star if pa_star > 0 else np.nan

ci_diff_boot = np.quantile(boot_diff, [0.025, 0.975])
valid_rr = boot_rr[np.isfinite(boot_rr)]
ci_rr_boot = np.quantile(valid_rr, [0.025, 0.975])

assert boot_diff.shape == (B,)
assert ci_diff_boot[0] <= ci_diff_boot[1]
assert valid_rr.size > 0

print("Bootstrap percentile RD CI (pp):", ci_diff_boot * 100)
print("Bootstrap percentile RR CI:", ci_rr_boot)
print("Bootstrap relative uplift CI (%):", (ci_rr_boot - 1) * 100)
~~~

Kết quả bootstrap sẽ gần các khoảng phân tích trong ví dụ với n lớn, nhưng **không cần trùng** vì phương pháp khác và có sai số Monte Carlo. Cách bỏ các lần `pa_star=0` là biện pháp kỹ thuật cho ví dụ đơn giản; nếu tỷ lệ chuyển đổi hiếm và hiện tượng này xảy ra thường xuyên, việc loại các lần đó có thể gây thiên lệch cho CI RR, cần **phương pháp chuyên biệt cho zero/rare events**.

### 15.3. Cách soát lỗi định dạng trước khi gửi dashboard

~~~python
summary = {
    "n_A": n_a,
    "conversions_A": x_a,
    "rate_A_pct": p_a * 100,
    "n_B": n_b,
    "conversions_B": x_b,
    "rate_B_pct": p_b * 100,
    "absolute_uplift_pp": delta * 100,
    "absolute_CI_low_pp": ci_delta[0] * 100,
    "absolute_CI_high_pp": ci_delta[1] * 100,
    "relative_uplift_pct": relative_uplift * 100,
    "RR": rr,
    "RR_CI_low": ci_rr[0],
    "RR_CI_high": ci_rr[1],
    "p_two_sided": p_two_sided,
}

display_table = pd.Series(summary, name="AB result")
print(display_table.to_string())

assert np.isclose(summary["absolute_uplift_pp"], 2.5)
assert np.isclose(summary["relative_uplift_pct"], 25.0)
assert np.isclose(summary["RR"], 1.25)
assert summary["absolute_CI_low_pp"] < 2.5
assert summary["absolute_CI_high_pp"] > 2.5
~~~

Tên cột nên **chứa đơn vị** như `_pp`, `_pct` hoặc `_vnd`; thiếu đơn vị là nguyên nhân thường gặp khiến người đọc hiểu nhầm tác động.

## 16. Biểu đồ nên thể hiện độ lớn tác động cùng khoảng bất định

Một biểu đồ chênh lệch tuyệt đối đơn giản có:

- Điểm tại **+2,50 điểm phần trăm**.
- Đoạn nằm ngang từ **+0,54** tới **+4,46 điểm phần trăm**.
- Đường thẳng đứng tại **0** là mốc không khác biệt.
- Đường tại **+1,75 điểm phần trăm** là ngưỡng hòa vốn **trong giả định của mục 9**.
- Chú thích **CI Wald 95%, n=2.000/nhóm, KPI có ít nhất một đơn trong 7 ngày**.

Nếu vẽ **risk ratio** thay vì chênh tuyệt đối, đường không tác động phải ở **RR=1**; muốn dùng trục log cần ghi rõ. Không trộn điểm phần trăm và RR trên cùng trục số mà không có chuyển đổi.

~~~python
import matplotlib.pyplot as plt

point_pp = 100 * delta
lower_pp, upper_pp = 100 * ci_delta

fig, ax = plt.subplots(figsize=(8, 3))
ax.errorbar(
    [point_pp], [0],
    xerr=[[point_pp - lower_pp], [upper_pp - point_pp]],
    fmt="o", capsize=5,
)
ax.axvline(0, linestyle="--", label="Khong co tac dong")
ax.axvline(1.75, linestyle=":", label="Nguong hoa von +1.75 pp")
ax.set_yticks([])
ax.set_xlabel("Uplift tuyet doi B - A (diem phan tram)")
ax.set_title("Uoc luong +2.50 pp; CI Wald 95% [+0.54; +4.46]")
ax.legend()
plt.tight_layout()
plt.show()
~~~

Đường hòa vốn **không phải** một tham số thống kê chung cho mọi doanh nghiệp; nó chỉ có nghĩa cùng giả định biên lợi nhuận và chi phí của ví dụ.

## 17. Quy trình phân tích kết quả từ dữ liệu đến khuyến nghị

Một trình tự thực hiện có thể dùng trong dự án A/B thật:

1. **Đóng băng phiên bản kế hoạch:** estimand, mẫu số, primary KPI, cửa sổ quan sát, mức alpha, phương pháp CI và quy tắc dừng.
2. **Đối soát randomization:** tỷ lệ gán, lỗi phân bổ, user trùng, crossover, SRM, trạng thái rollout.
3. **Khóa cohort đủ điều kiện:** bảo đảm cả A và B đã có đủ 7 ngày dữ liệu và cùng chính sách missingness.
4. **Tính lại từ tử số/mẫu số:** số người dùng, số chuyển đổi, tỷ lệ hai nhóm và tổng đối chứng.
5. **Tính uplift tuyệt đối:** \(\hat p_B-\hat p_A\), báo **điểm phần trăm**.
6. **Tính uplift tương đối:** \(\hat p_B/\hat p_A-1\), kiểm tra baseline >0 và báo **% tương đối**.
7. **Dựng CI trực tiếp cho estimand:** risk difference, RR/uplift; ghi đúng phương pháp và giả định độc lập/cụm.
8. **Đánh giá bằng chứng:** p-value theo kiểm định đã chọn, độ rộng CI, không tự kết luận từ một con số.
9. **So với ngưỡng kinh doanh:** lợi ích trên 1.000 người, chi phí, giá trị biên, guardrail và bất định.
10. **Đọc phân khúc đúng vai trò:** phân biệt đã chốt trước và khám phá; xem tương tác và đa kiểm định.
11. **Kiểm tra độ nhạy:** missing, ngoại lệ nghiệp vụ, cohort mix, lần đo lặp, khác biệt thời gian.
12. **Viết kết luận có điều kiện:** dữ liệu cho thấy gì, chưa chứng minh gì và hành động tiếp theo cần điều kiện nào.

### 17.1. Mẫu báo cáo kết quả A/B

> Trong thử nghiệm giả định với **2.000 người dùng đủ điều kiện ở mỗi nhóm**, tỷ lệ có ít nhất một chuyển đổi trong 7 ngày là **200/2.000 = 10,00%** ở A và **250/2.000 = 12,50%** ở B. Ước lượng **uplift tuyệt đối +2,50 điểm phần trăm** (CI Wald 95% **[+0,54; +4,46] điểm phần trăm**) và **uplift tương đối +25%** (RR **1,25**, CI log-RR 95% **[1,049; 1,490]**, tương đương uplift khoảng **+4,9% đến +49,0%**). Theo kiểm định z hai phía với phương sai gộp, p-value khoảng **0,012**; các kết quả dựa trên giả định hai nhóm ngẫu nhiên và độc lập, KPI đo nhất quán, không có mất dữ liệu gây thiên lệch. Với ngưỡng hòa vốn giả định **+1,75 điểm phần trăm**, CI vẫn chứa mức dưới ngưỡng, nên chưa đủ căn cứ xác nhận B vượt mức cần thiết để có lãi; cần kiểm tra guardrail, chi phí và khả năng tổng quát hóa trước khi triển khai rộng.

Điểm mạnh của cách trình bày này là **có tử số, mẫu số, đơn vị, CI, điều kiện và kết luận thực dụng**. Không cần một câu headline “B chiến thắng +25%” khiến người đọc bỏ qua bất định.

## 18. Những sai lầm thường gặp

1. **Nhầm +2,5 điểm phần trăm với +2,5% tương đối.** Từ 10% lên 12,5% là **+25% tương đối**, không phải +2,5% tương đối.
2. **Đổi CI risk difference thành CI relative uplift bằng cách chia baseline quan sát.** Baseline có bất định; cần CI của RR hoặc phương pháp thích hợp với tỷ số.
3. **Chỉ đưa tỷ lệ, không đưa tử số/mẫu số.** Người đọc không đánh giá được độ chính xác hoặc lỗi tính.
4. **Dùng odds ratio làm relative uplift xác suất.** OR và RR khác nhau, đặc biệt khi tỷ lệ không rất nhỏ.
5. **Nhầm CI frequentist với xác suất hậu nghiệm 95% của tham số sau khi thấy dữ liệu.** Cần diễn giải theo quy trình lấy mẫu.
6. **CI không chứa 0 ⇒ chắc chắn vượt ngưỡng lợi ích.** Ngưỡng hòa vốn có thể cao hơn cận dưới.
7. **CI chứa 0 ⇒ hai phiên bản tương đương.** Thiếu bằng chứng khác biệt không chứng minh tương đương.
8. **Lấy hai CI riêng trừ nhau để tạo CI của chênh.** Phải ước lượng trực tiếp đại lượng chênh lệch.
9. **Dùng Wald khi sự kiện quá hiếm hoặc mẫu quá nhỏ mà không kiểm tra.** Có thể cần score/exact/Newcombe.
10. **Gộp session thành user hoặc ngược lại.** Sai grain có thể làm sai mẫu số và SE.
11. **Bỏ người gán B nhưng không tiếp xúc B sau khi randomize mà không nêu estimand.** Có thể tạo selection bias.
12. **Quên kiểm tra cửa sổ 7 ngày và tracking khác nhau giữa A/B.** Uplift có thể là artefact.
13. **Dừng thử nghiệm khi p-value bất ngờ nhỏ.** Peeking không được điều chỉnh có thể tăng lỗi loại I.
14. **Đọc phân khúc có p-value nhỏ như bằng chứng dị biệt.** Cần kiểm tra tương tác/hiệu ứng giữa phân khúc và đa kiểm định.
15. **Biến CI của kỳ vọng thành dự đoán chắc chắn về số chuyển đổi tới.** Kết quả tương lai còn dao động và phụ thuộc điều kiện rollout.

## 19. Bài tập vận dụng

**Bài 1–12** dùng bảng chính \(n_A=n_B=2.000,x_A=200,x_B=250\), trừ khi đề có ghi giả định riêng. **Bài 13–16** yêu cầu nhận diện giới hạn phương pháp hoặc xây kết luận. Hãy tự làm trước khi xem phần tự đối chiếu.

1. Tính tỷ lệ chuyển đổi A và B, viết đầy đủ tử số/mẫu số và đơn vị của KPI.
2. Tính **uplift tuyệt đối theo điểm phần trăm** và số chuyển đổi tăng thêm kỳ vọng trên 1.000 người dùng tương tự.
3. Tính **RR** và **uplift tương đối**, giải thích vì sao không thể viết “tỷ lệ tăng 25 điểm phần trăm”.
4. Tính **sai số chuẩn không gộp** của chênh hai tỷ lệ và CI Wald 95% cho risk difference.
5. Tính sai số chuẩn \(\log RR\), CI RR và CI uplift tương đối trên thang phần trăm.
6. Một đồng nghiệp lấy CI tuyệt đối \([+0,54;+4,46]\) điểm phần trăm chia cho 10% rồi gọi là CI của uplift tương đối. Phân tích lỗi ở đâu.
7. Tính OR của chuyển đổi trong B so với A. Vì sao OR không phải RR trong ví dụ?
8. Kiểm định z hai tỷ lệ với phương sai gộp dưới null dùng tỷ lệ gộp bao nhiêu, z xấp xỉ bao nhiêu và p-value hai phía có ở dưới 5% không?
9. Với đóng góp biên **40.000 VND** mỗi chuyển đổi thêm, chi phí **700 VND/người**, tính ngưỡng hòa vốn theo điểm phần trăm.
10. Nếu triển khai trên **1.000 người dùng**, tính giá trị ròng kỳ vọng theo điểm ước lượng và quy đổi hai đầu CI khi chi phí/biên coi là cố định.
11. Vì sao khoảng không chứa 0 nhưng chưa thể kết luận chắc chắn uplift vượt ngưỡng hòa vốn +1,75 điểm phần trăm?
12. Nếu A có **0/100** chuyển đổi, B có **3/100**, relative uplift và CI log RR thông thường gặp vấn đề gì? Cần báo và chọn phương pháp thế nào?
13. Một người dùng có 15 phiên thanh toán. Vì sao không được coi 15 dòng phiên là 15 người độc lập trong bootstrap KPI cấp người?
14. Một thử nghiệm dự kiến 50:50 nhưng phân bổ A=2.200, B=1.800. Tính SRM chi-square và nêu điều cần làm trước khi đọc uplift.
15. Phân khúc khách mới có p-value 0,01 còn khách cũ có p-value 0,10. Có đủ để kết luận hiệu ứng B khác nhau giữa hai phân khúc không? Vì sao?
16. Viết 4–5 câu cho người quản lý gồm **số người và tỷ lệ hai nhóm, uplift tuyệt đối/tương đối, CI, ngưỡng giá trị và giới hạn suy luận**.

### Tự đối chiếu

1. A **200/2.000 = 10,00%**, B **250/2.000 = 12,50%**, KPI là **người dùng có ít nhất một đơn trong 7 ngày**.
2. \(\widehat\Delta=0{,}125-0{,}10=\mathbf{0{,}025=+2,50\text{ điểm phần trăm}}\), tương đương **+25 chuyển đổi kỳ vọng/1.000 người**.
3. \(RR=0{,}125/0{,}10=\mathbf{1,25}\), uplift \(RR-1=\mathbf{+25\%}\) tương đối. Chênh tỷ lệ theo điểm phần trăm chỉ là +2,5.
4. \(SE=\sqrt{0{,}125(0{,}875)/2000+0{,}10(0{,}90)/2000}\approx\mathbf{0,009984}\). CI Wald: \(0,025\pm1,96(0,009984)\approx[0,00543;0,04457]\), tức **[+0,54; +4,46] điểm phần trăm**.
5. \(SE(\log RR)=\sqrt{1/250-1/2000+1/200-1/2000}=\sqrt{0,008}\approx\mathbf{0,08944}\). \(RR=1,25\), CI log-RR 95% cho RR **[1,049; 1,490]**, uplift tương đối CI **[+4,9%; +49,0%]**.
6. Phép chia dùng tỷ lệ A **10% như thể đã biết chắc**, bỏ qua biến động của mẫu số; CI cho RR phải tính trên **tỷ số và sai số chuẩn của log RR** (hoặc phương pháp tỷ số phù hợp khác).
7. \(OR=(250/1750)/(200/1800)\approx\mathbf{1,286}\). OR là **tỷ số odds**, còn RR là tỷ số **xác suất chuyển đổi**, ở đây RR=1,25.
8. \(\hat p_{\mathrm{pooled}}=(200+250)/(2000+2000)=\mathbf{0,1125}\); \(SE_{H_0}\approx0,009992\); \(z\approx\mathbf{2,502}\), p hai phía xấp xỉ **0,012**, dưới 0,05 theo phép kiểm định minh họa.
9. \(\Delta_{\mathrm{BE}}=700/40.000=\mathbf{0,0175=+1,75\text{ điểm phần trăm}}\).
10. Chênh +0,025 trên 1.000 người ⇒ **25 chuyển đổi kỳ vọng**, tiền ròng \(25\cdot40.000-700.000=\mathbf{+300.000}\) VND. Cận dưới \(0,005431\cdot1000\cdot40.000-700.000\approx\mathbf{-483.000}\) VND; cận trên \(0,044569\cdot1000\cdot40.000-700.000\approx\mathbf{+1.083.000}\) VND trong giả định kinh tế cố định.
11. Vì **cận dưới +0,54 điểm phần trăm nhỏ hơn ngưỡng +1,75**, nên CI còn tương thích với mức không đủ hòa vốn, dù nó không chứa 0.
12. Với A **0/100**, \(\hat p_B/\hat p_A\) không hữu hạn, \(\log RR\) và SE theo công thức ô sự kiện dương không áp dụng. Báo **0/100, 3/100**, chênh tuyệt đối +3 điểm phần trăm và dùng **score/exact/likelihood** phù hợp hoặc hiệu chỉnh được nêu rõ; không tự đưa uplift vô hạn làm kết luận nghiệp vụ.
13. Cùng một người có nhiều phiên với kết quả **phụ thuộc**; KPI yêu cầu **một kết quả/người**, nên phải tổng hợp hoặc bootstrap theo user/cluster, không rút session như độc lập.
14. Với kỳ vọng 2.000/2.000, \(\chi^2=(2200-2000)^2/2000+(1800-2000)^2/2000=\mathbf{40}\). Cần **điều tra SRM**, không tự xóa người để cân bằng và không kết luận tác động khi có lỗi phân bổ chưa giải thích.
15. **Chưa.** “Một phân khúc có ý nghĩa, phân khúc kia không” không kiểm định **chênh lệch hai hiệu ứng**. Cần tương tác hoặc ước lượng hiệu ứng theo phân khúc và so trực tiếp, chú ý đa kiểm định và cỡ mẫu.
16. Ví dụ: “Trong thử nghiệm giả định **2.000 người/nhóm**, tỷ lệ chuyển đổi 7 ngày là **10,0%** ở A và **12,5%** ở B. Uplift tuyệt đối **+2,5 điểm phần trăm** (CI Wald 95% **[+0,54; +4,46] điểm phần trăm**) và uplift tương đối **+25%** (RR **1,25**; CI RR log **[1,049;1,490]**). Với ngưỡng hòa vốn giả định **+1,75 điểm phần trăm**, khoảng vẫn chứa các mức thấp hơn ngưỡng nên chưa thể khẳng định lợi ích chắc chắn vượt chi phí. Trước rollout cần xác minh randomization, SRM, missingness, guardrail và khả năng tổng quát hóa; kết luận phụ thuộc mô hình hai nhóm độc lập và cách đo KPI.”

## Ghi nhớ

**Một kết quả A/B có ích cần được đọc trên cả thang tuyệt đối lẫn tương đối và luôn đi kèm khoảng bất định đúng estimand.** Từ **10% lên 12,5%** là **+2,5 điểm phần trăm** và **+25% tương đối**, không phải hai hiệu ứng khác nhau. CI cho chênh tỷ lệ phải tính trực tiếp cho **risk difference**; CI cho uplift tương đối nên đi qua **RR hoặc phương pháp tỷ số phù hợp**, không chia máy móc CI chênh cho baseline quan sát. **CI không chứa 0** không tự bảo đảm vượt ngưỡng hòa vốn, cũng không sửa được lỗi ngẫu nhiên hóa, dữ liệu thiếu hay phụ thuộc cụm. Hãy báo **tử số, mẫu số, ước lượng, CI, cách tính, chất lượng A/B, ngưỡng kinh doanh và giới hạn** trước khi khuyến nghị triển khai.
