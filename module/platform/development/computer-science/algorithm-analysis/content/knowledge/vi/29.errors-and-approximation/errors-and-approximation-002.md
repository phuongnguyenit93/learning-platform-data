# Tỉ số xấp xỉ cho bài toán cực tiểu và cực đại

Nhiều bài toán tối ưu khó tìm nghiệm chính xác trong thời gian hợp lý. Một thuật toán xấp xỉ trả về nghiệm khả thi và bảo đảm chất lượng của nghiệm đó so với nghiệm tối ưu. Bảo đảm thường được biểu diễn bằng một hệ số \(\alpha\), gọi là tỉ số xấp xỉ (approximation ratio).

Cách định nghĩa tỉ số phụ thuộc vào mục tiêu:

- Với bài toán cực tiểu, nghiệm thuật toán thường có chi phí không nhỏ hơn tối ưu. Một thuật toán \(\alpha\)-approximation phải thỏa \(ALG(I)\leq\alpha OPT(I)\).
- Với bài toán cực đại, nghiệm thuật toán thường không lớn hơn tối ưu. Một thuật toán \(\alpha\)-approximation phải thỏa \(ALG(I)\geq OPT(I)/\alpha\).

Trong cả hai trường hợp, \(\alpha\geq1\), và giá trị càng gần 1 thì bảo đảm càng chặt.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Sai số và xấp xỉ**. Nội dung trình bày định nghĩa cho hai loại mục tiêu, cách đọc sai số tương đối, cách chứng minh tỉ số xấp xỉ và ví dụ với Vertex Cover cùng Max-Cut.

## 1. Nghiệm tối ưu và nghiệm xấp xỉ

Gọi \(I\) là một instance (một đầu vào cụ thể) của bài toán tối ưu.

- \(OPT(I)\): giá trị mục tiêu của nghiệm tối ưu trên \(I\).
- \(ALG(I)\): giá trị mục tiêu của nghiệm do thuật toán trả về trên cùng \(I\).

Một thuật toán xấp xỉ cần đáp ứng hai yêu cầu:

1. Trả về một nghiệm khả thi, nghĩa là nghiệm thỏa mọi ràng buộc của bài toán.
2. Giá trị mục tiêu của nghiệm có một bảo đảm định lượng so với \(OPT(I)\).

Một thuật toán chỉ trả về nghiệm có vẻ tốt trên nhiều ví dụ chưa đủ để được gọi là thuật toán có tỉ số xấp xỉ đã chứng minh. Cần có bất đẳng thức đúng cho mọi instance thuộc phạm vi bài toán, hoặc cho mọi instance thỏa các giả định đã nêu.

## 2. Tỉ số xấp xỉ cho bài toán cực tiểu

Trong bài toán cực tiểu, mục tiêu là tìm chi phí nhỏ nhất. Vì nghiệm thuật toán là nghiệm khả thi nên:

\[
OPT(I)\leq ALG(I)
\]

Thuật toán có tỉ số xấp xỉ \(\alpha\) nếu:

\[
\boxed{ALG(I)\leq\alpha\,OPT(I)}
\]

với mọi instance \(I\) trong phạm vi xét và \(\alpha\geq1\).

Có thể định nghĩa tỉ số worst-case:

\[
\rho_{\min}(ALG)
=
\sup_{I:OPT(I)>0}
\frac{ALG(I)}{OPT(I)}
\]

Nếu \(\rho_{\min}(ALG)\leq\alpha\), thuật toán là \(\alpha\)-approximation cho bài toán cực tiểu.

### Cách đọc hệ số

- \(\alpha=1\): thuật toán luôn trả về nghiệm tối ưu.
- \(\alpha=1{,}1\): chi phí không vượt quá 110% chi phí tối ưu.
- \(\alpha=2\): chi phí không vượt quá hai lần tối ưu.
- \(\alpha=5\): chi phí không vượt quá năm lần tối ưu.

Ví dụ, nếu \(OPT(I)=40\) và thuật toán có bảo đảm \(\alpha=2\), thì:

\[
ALG(I)\leq80
\]

Kết quả thực tế có thể là 40, 52 hoặc 80; bất đẳng thức chỉ đặt ra giới hạn trên.

## 3. Tỉ số xấp xỉ cho bài toán cực đại

Trong bài toán cực đại, mục tiêu là tìm giá trị lớn nhất. Nghiệm khả thi của thuật toán không thể vượt quá tối ưu:

\[
ALG(I)\leq OPT(I)
\]

Thuật toán có tỉ số xấp xỉ \(\alpha\) nếu:

\[
\boxed{ALG(I)\geq\frac{OPT(I)}{\alpha}}
\]

với mọi instance hợp lệ và \(\alpha\geq1\).

Một cách viết tương đương, khi \(ALG(I)>0\), là:

\[
\frac{OPT(I)}{ALG(I)}\leq\alpha
\]

Tỉ số worst-case:

\[
\rho_{\max}(ALG)
=
\sup_{I:ALG(I)>0}
\frac{OPT(I)}{ALG(I)}
\]

Nếu \(\rho_{\max}(ALG)\leq\alpha\), thuật toán bảo đảm thu được ít nhất \(1/\alpha\) giá trị tối ưu.

### Cách đọc hệ số

- \(\alpha=1\): thuật toán luôn tìm được giá trị tối ưu.
- \(\alpha=2\): giá trị thuật toán ít nhất bằng một nửa tối ưu.
- \(\alpha=4\): giá trị thuật toán ít nhất bằng một phần tư tối ưu.

Ví dụ, nếu \(OPT(I)=100\) và thuật toán là 2-approximation cho bài toán cực đại:

\[
ALG(I)\geq50
\]

Thuật toán có thể trả về 50, 75 hoặc 100; điều quan trọng là giá trị không thấp hơn 50.

## 4. Vì sao công thức của cực tiểu và cực đại khác nhau?

Hai loại bài toán có hướng tối ưu ngược nhau.

| Nội dung | Cực tiểu | Cực đại |
|---|---|---|
| Mục tiêu | Chi phí càng nhỏ càng tốt | Giá trị càng lớn càng tốt |
| Quan hệ khả thi | \(OPT\leq ALG\) | \(ALG\leq OPT\) |
| Bảo đảm \(\alpha\) | \(ALG\leq\alpha OPT\) | \(ALG\geq OPT/\alpha\) |
| Tỉ số thường dùng | \(ALG/OPT\) | \(OPT/ALG\) |
| Ý nghĩa \(\alpha=2\) | Chi phí tối đa gấp đôi tối ưu | Giá trị ít nhất bằng một nửa tối ưu |

Nếu dùng cùng một chiều chia cho cả hai loại bài toán, ta có thể kết luận sai về chất lượng nghiệm. Trước khi tính tỉ số, cần xác định rõ mục tiêu là cực tiểu hay cực đại.

## 5. Tỉ số xấp xỉ và sai số tương đối

Với bài toán cực tiểu, sai số tương đối so với tối ưu:

\[
\varepsilon_{\min}
=
\frac{ALG-OPT}{OPT}
\]

Nếu thuật toán là \(\alpha\)-approximation:

\[
ALG\leq\alpha OPT
\]

thì:

\[
\varepsilon_{\min}\leq\alpha-1
\]

Với bài toán cực đại:

\[
\varepsilon_{\max}
=
\frac{OPT-ALG}{OPT}
\]

Nếu thuật toán là \(\alpha\)-approximation:

\[
ALG\geq\frac{OPT}{\alpha}
\]

thì:

\[
\varepsilon_{\max}
\leq1-\frac1\alpha
\]

Ví dụ, hệ số \(\alpha=2\) tương ứng:

- Cực tiểu: sai số tương đối không vượt quá 100%.
- Cực đại: phần giá trị thiếu so với tối ưu không vượt quá 50%.

Không nên nhầm tỉ số xấp xỉ với phần trăm sai số. Với bài toán cực đại, hệ số 2 có nghĩa nghiệm đạt ít nhất một nửa giá trị tối ưu.

## 6. Ví dụ cực tiểu: Vertex Cover với tỉ số 2

Bài toán Minimum Vertex Cover nhận một đồ thị vô hướng \(G=(V,E)\). Cần chọn tập đỉnh \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\), và số đỉnh được chọn là nhỏ nhất.

Một thuật toán xấp xỉ đơn giản:

1. Tìm một matching cực đại \(M\), tức tập cạnh đôi một không chung đầu mút và không thể thêm cạnh nào nữa.
2. Chọn cả hai đầu mút của mọi cạnh trong \(M\).
3. Trả về tập đỉnh \(C\) gồm các đầu mút đó.

Vì các cạnh trong matching không chung đầu mút:

\[
|C|=2|M|
\]

### Chứng minh nghiệm là vertex cover

Giả sử có cạnh \(uv\) mà cả hai đầu mút đều không thuộc \(C\). Khi đó \(u\) và \(v\) không phải đầu mút của bất kỳ cạnh nào trong \(M\). Ta có thể thêm cạnh \(uv\) vào matching mà không tạo xung đột, trái với tính cực đại của \(M\).

Vì vậy mọi cạnh đều có ít nhất một đầu mút trong \(C\), nên \(C\) là vertex cover khả thi.

### Chứng minh tỉ số xấp xỉ

Mọi vertex cover phải chọn ít nhất một đầu mút của mỗi cạnh trong matching \(M\). Các cạnh này đôi một không chung đầu mút, nên:

\[
OPT(I)\geq|M|
\]

Mặt khác:

\[
ALG(I)=|C|=2|M|
\]

Kết hợp hai bất đẳng thức:

\[
ALG(I)=2|M|\leq2OPT(I)
\]

Do đó thuật toán là 2-approximation cho Minimum Vertex Cover.

Chứng minh có hai phần tách biệt: thuật toán trả về nghiệm khả thi và giá trị của nghiệm không vượt quá hai lần tối ưu.

## 7. Ví dụ cực đại: Max-Cut với bảo đảm kỳ vọng một nửa

Bài toán Max-Cut nhận đồ thị vô hướng \(G=(V,E)\). Cần chia tập đỉnh thành hai phía \(S\) và \(V\setminus S\), sao cho số cạnh có hai đầu mút nằm ở hai phía khác nhau là lớn nhất.

Một thuật toán ngẫu nhiên đơn giản đặt mỗi đỉnh độc lập vào một trong hai phía với xác suất \(1/2\).

Với mỗi cạnh \(e=(u,v)\), đặt biến chỉ thị \(I_e=1\) nếu hai đầu mút của cạnh nằm ở hai phía khác nhau, ngược lại bằng 0.

Một cạnh có xác suất bị cắt bằng \(1/2\):

\[
\mathbb{E}[I_e]=\frac12
\]

Gọi \(X\) là số cạnh bị cắt. Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[X]
&=\sum_{e\in E}\mathbb{E}[I_e]\\
&=\frac{|E|}{2}
\end{aligned}
\]

Giá trị tối ưu không thể vượt quá tổng số cạnh:

\[
OPT(I)\leq|E|
\]

Vì vậy:

\[
\mathbb{E}[X]
=\frac{|E|}{2}
\geq\frac{OPT(I)}{2}
\]

Thuật toán có bảo đảm xấp xỉ ngẫu nhiên 1/2 theo kỳ vọng, tương đương hệ số \(\alpha=2\) theo quy ước cho bài toán cực đại.

Đây là bảo đảm kỳ vọng của thuật toán ngẫu nhiên. Nó không khẳng định mọi lần chạy đều tạo ra cut có ít nhất một nửa giá trị tối ưu. Nếu cần một thuật toán xác định, có thể dùng phương pháp kỳ vọng có điều kiện để chọn từng đỉnh mà không làm giảm kỳ vọng cuối cùng.

## 8. Phải nêu rõ bảo đảm là xác định hay ngẫu nhiên

Với thuật toán xác định, tỉ số xấp xỉ thường yêu cầu bất đẳng thức đúng cho mọi instance:

\[
ALG(I)\leq\alpha OPT(I)
\]

hoặc:

\[
ALG(I)\geq\frac{OPT(I)}{\alpha}
\]

Với thuật toán ngẫu nhiên, cần chỉ rõ kỳ vọng hoặc xác suất đang được dùng.

Một bảo đảm theo kỳ vọng cho bài toán cực tiểu có dạng:

\[
\mathbb{E}[ALG(I,R)]\leq\alpha OPT(I)
\]

Với bài toán cực đại:

\[
\mathbb{E}[ALG(I,R)]\geq\frac{OPT(I)}{\alpha}
\]

Trong đó \(R\) là ngẫu nhiên nội bộ của thuật toán. Bảo đảm theo kỳ vọng không giống bảo đảm high-probability; nếu cần xác suất thất bại nhỏ, phải nêu thêm một bất đẳng thức xác suất.

Cũng cần phân biệt kỳ vọng theo ngẫu nhiên nội bộ với average-case theo phân phối đầu vào. Hai nguồn ngẫu nhiên này có thể xuất hiện cùng lúc nhưng là hai giả định khác nhau.

## 9. Trường hợp OPT bằng 0

Tỉ số dạng \(ALG/OPT\) hoặc \(OPT/ALG\) không được xác định khi mẫu số bằng 0.

Với bài toán cực tiểu có hàm mục tiêu không âm, nếu \(OPT(I)=0\), bảo đảm nhân:

\[
ALG(I)\leq\alpha OPT(I)
\]

buộc thuật toán phải trả về \(ALG(I)=0\). Vì vậy, có thể giữ bất đẳng thức nhân làm định nghĩa và xử lý riêng khi tính tỷ số.

Với bài toán cực đại, nếu \(OPT(I)=0\) và mọi giá trị khả thi đều không âm, mọi nghiệm khả thi đều có giá trị 0. Tỷ số vẫn không cần thiết để đánh giá instance đó.

Một số phân tích dùng bảo đảm có hằng số cộng:

\[
ALG(I)\leq\alpha OPT(I)+\beta
\]

cho bài toán cực tiểu, hoặc dạng tương ứng cho bài toán cực đại. Khi dùng dạng này, phải nêu rõ \(\beta\) và cách nó phụ thuộc vào kích thước đầu vào.

## 10. Tỉ số xấp xỉ không phải kết quả thực nghiệm

Giả sử một thuật toán được thử trên 1.000 instance và thường trả về nghiệm cách tối ưu 2%. Điều đó chỉ mô tả tập thử nghiệm. Nó chưa chứng minh thuật toán có tỉ số xấp xỉ 1,02.

Một bảo đảm \(\alpha\)-approximation là mệnh đề worst-case trên toàn bộ lớp instance được xét, trừ khi đề bài nói rõ đây là bảo đảm trung bình theo một phân phối.

Ngược lại, một thuật toán có bảo đảm hệ số 2 vẫn có thể thường xuyên tìm nghiệm rất gần tối ưu trên dữ liệu thực tế. Tỉ số lý thuyết và kết quả thực nghiệm trả lời hai câu hỏi khác nhau:

- Tỉ số lý thuyết: trường hợp xấu nhất có thể cách tối ưu bao xa?
- Thực nghiệm: thuật toán thường hoạt động thế nào trên workload được thử?

Khi báo cáo, nên trình bày riêng bảo đảm lý thuyết, phân phối thử nghiệm và sai số quan sát được.

## 11. Liên hệ với PTAS và FPTAS

Một số bài toán có thể giải gần tối ưu với hệ số điều khiển bởi tham số \(\varepsilon\).

**PTAS (Polynomial-Time Approximation Scheme)** là một họ thuật toán: với mọi \(\varepsilon>0\) cố định, thuật toán trả về nghiệm có chất lượng tùy ý gần tối ưu trong thời gian đa thức theo kích thước đầu vào. Hệ số thường là \(1+\varepsilon\) cho cực tiểu hoặc \(1-\varepsilon\) cho cực đại.

**FPTAS (Fully Polynomial-Time Approximation Scheme)** có yêu cầu thời gian đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).

Các khái niệm này mở rộng ý tưởng tỉ số xấp xỉ: thay vì một hệ số cố định, người dùng chọn mức sai số mong muốn và thuật toán điều chỉnh thời gian để đạt bảo đảm đó.

Cần kiểm tra định nghĩa cụ thể của bài toán, vì quy ước hệ số cho cực tiểu và cực đại có chiều bất đẳng thức khác nhau.

## 12. Quy trình chứng minh một tỉ số xấp xỉ

Khi phân tích một thuật toán xấp xỉ:

1. **Xác định loại mục tiêu:** cực tiểu hay cực đại.
2. **Định nghĩa \(OPT(I)\):** nghiệm tối ưu cho đúng instance và hàm mục tiêu.
3. **Xác nhận tính khả thi:** chứng minh thuật toán luôn trả về nghiệm hợp lệ.
4. **Tìm cận so sánh:** chứng minh một đại lượng dễ tính có quan hệ với OPT.
5. **Liên hệ nghiệm thuật toán với đại lượng đó:** dùng cấu trúc hoặc bước lựa chọn của thuật toán.
6. **Kết hợp bất đẳng thức:** suy ra \(ALG\leq\alpha OPT\) hoặc \(ALG\geq OPT/\alpha\).
7. **Nêu phạm vi:** mọi instance, một lớp instance, kỳ vọng hay high-probability.
8. **Xử lý trường hợp biên:** OPT bằng 0, instance rỗng hoặc không có nghiệm khả thi.

Với Vertex Cover, matching cho cận dưới \(OPT\geq|M|\), còn thuật toán tạo cover có kích thước \(2|M|\). Với Max-Cut, kỳ vọng của cut ngẫu nhiên được so sánh với cận trên \(OPT\leq|E|\). Hai chứng minh dùng những hướng bất đẳng thức khác nhau vì mục tiêu tối ưu khác nhau.

## 13. Những nhầm lẫn thường gặp

- **Dùng cùng chiều bất đẳng thức cho cực tiểu và cực đại:** cực tiểu dùng \(ALG\leq\alpha OPT\); cực đại dùng \(ALG\geq OPT/\alpha\).
- **Quên chứng minh nghiệm khả thi:** một giá trị mục tiêu tốt không có ý nghĩa nếu nghiệm vi phạm ràng buộc.
- **Nhầm hệ số 2 với sai số 2%:** hệ số là tỉ lệ nhân, không phải phần trăm trực tiếp.
- **Dùng kết quả thử nghiệm làm bảo đảm worst-case:** cần chứng minh cho mọi instance thuộc phạm vi.
- **Không phân biệt kỳ vọng và high-probability:** một bảo đảm kỳ vọng không đảm bảo mọi lần chạy đều tốt.
- **Bỏ qua trường hợp OPT bằng 0:** tỷ số có thể không xác định.
- **So sánh với OPT của bài toán khác:** hàm mục tiêu và ràng buộc phải giống nhau.
- **Dùng cận không đúng chiều:** bài toán cực tiểu cần cận trên cho ALG và cận dưới cho OPT; bài toán cực đại cần cận dưới cho ALG và cận trên cho OPT.
- **Gọi heuristic là approximation algorithm:** cần có một hệ số bảo đảm được chứng minh.
- **Không nêu phụ thuộc của thời gian vào \(\varepsilon\):** PTAS và FPTAS có yêu cầu thời gian khác nhau.

## 14. Tự kiểm tra

**Câu 1.** Với bài toán cực tiểu, điều kiện để thuật toán là \(\alpha\)-approximation là gì?

Đáp án:

\[
ALG(I)\leq\alpha OPT(I)
\]

với mọi instance hợp lệ và \(\alpha\geq1\).

**Câu 2.** Với bài toán cực đại, điều kiện tương ứng là gì?

Đáp án:

\[
ALG(I)\geq\frac{OPT(I)}{\alpha}
\]

**Câu 3.** Nếu thuật toán cực tiểu có hệ số 2 và \(OPT=30\), chi phí thuật toán tối đa là bao nhiêu?

Đáp án: \(ALG\leq60\).

**Câu 4.** Nếu thuật toán cực đại có hệ số 4 và \(OPT=80\), giá trị thuật toán tối thiểu được bảo đảm là bao nhiêu?

Đáp án: \(ALG\geq20\).

**Câu 5.** Vì sao thuật toán Vertex Cover từ matching là 2-approximation?

Đáp án: tập đỉnh trả về có \(2|M|\) đỉnh, trong khi mọi vertex cover phải có ít nhất \(|M|\) đỉnh vì các cạnh matching không chung đầu mút.

**Câu 6.** Với Max-Cut ngẫu nhiên, vì sao kỳ vọng số cạnh bị cắt ít nhất bằng một nửa OPT?

Đáp án: mỗi cạnh được cắt với xác suất \(1/2\), nên kỳ vọng là \(|E|/2\), còn \(OPT\leq|E|\).

**Câu 7.** Tỉ số xấp xỉ thực nghiệm trên một tập dữ liệu có chứng minh bảo đảm cho mọi instance không?

Đáp án: không; cần chứng minh worst-case hoặc nêu rõ phân phối nếu là bảo đảm trung bình.

**Câu 8.** PTAS khác FPTAS ở yêu cầu thời gian nào?

Đáp án: FPTAS có thời gian đa thức theo cả kích thước đầu vào và \(1/\varepsilon\); PTAS chỉ yêu cầu đa thức theo kích thước đầu vào với mỗi \(\varepsilon\) cố định.

## 15. Kết nối với phân tích thuật toán

Tỉ số xấp xỉ định lượng chất lượng nghiệm khả thi khi không nhất thiết tìm được nghiệm tối ưu trong thời gian hợp lý. Với bài toán cực tiểu, hệ số giới hạn mức chi phí vượt quá OPT; với bài toán cực đại, nó giới hạn phần giá trị có thể thiếu so với OPT.

Một chứng minh xấp xỉ cần xác định đúng chiều bất đẳng thức, chứng minh tính khả thi và thiết lập quan hệ với nghiệm tối ưu. Khi thuật toán có ngẫu nhiên, cần nêu rõ bảo đảm theo kỳ vọng hay xác suất cao. Khi đánh giá thực nghiệm, phải tách kết quả trên dữ liệu thử khỏi bảo đảm worst-case đã được chứng minh.
