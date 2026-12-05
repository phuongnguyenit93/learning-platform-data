# Sai số và xấp xỉ

## Tỉ số xấp xỉ cho bài toán cực tiểu và cực đại

Nhiều bài toán tối ưu có thể rất khó giải chính xác khi kích thước đầu vào lớn. Trong những trường hợp đó, ta tìm một lời giải khả thi có chất lượng được bảo đảm gần với lời giải tối ưu. Tỉ số xấp xỉ đo khoảng cách giữa giá trị lời giải của thuật toán và giá trị tối ưu, đồng thời cho phép so sánh thuật toán trên mọi thể hiện của bài toán.

Với bài toán cực tiểu, lời giải khả thi của thuật toán thường có chi phí không nhỏ hơn tối ưu. Ta gọi thuật toán là \(\alpha\)-xấp xỉ nếu:

\[
\boxed{\operatorname{ALG}(I)\le\alpha\operatorname{OPT}(I)}
\qquad \alpha\ge1
\]

Với bài toán cực đại, giá trị của lời giải khả thi không vượt quá tối ưu. Theo cùng quy ước hệ số luôn ít nhất 1, thuật toán là \(\alpha\)-xấp xỉ nếu:

\[
\boxed{\operatorname{ALG}(I)\ge
\frac{\operatorname{OPT}(I)}{\alpha}}
\qquad \alpha\ge1
\]

Trong hai công thức, \(I\) là một thể hiện đầu vào, \(\operatorname{ALG}(I)\) là giá trị lời giải thuật toán tìm được và \(\operatorname{OPT}(I)\) là giá trị tối ưu. Cùng một ký hiệu \(\alpha\) được dùng cho hai mục tiêu, nhưng chiều bất đẳng thức khác nhau. Với cực tiểu, chi phí càng thấp càng tốt; với cực đại, giá trị càng cao càng tốt.

Một cách diễn giải tương đương cho bài toán cực đại là thuật toán đạt ít nhất \(1/\alpha\) giá trị tối ưu. Ví dụ, thuật toán 2-xấp xỉ cho bài toán cực đại bảo đảm giá trị ít nhất một nửa OPT. Một số tài liệu gọi \(\operatorname{ALG}/\operatorname{OPT}\) là tỉ số cho bài toán cực đại; tài liệu khác dùng \(\operatorname{OPT}/\operatorname{ALG}\) để hệ số luôn không nhỏ hơn 1. Khi đọc hoặc viết kết quả, phải xác định rõ quy ước trước khi so sánh các con số.

Bài học thuộc chương **Sai số và xấp xỉ** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Tỉ số xấp xỉ kết nối phân tích độ phức tạp với chất lượng lời giải: một thuật toán cần vừa chạy trong thời gian phù hợp vừa đưa ra lời giải có bảo đảm định lượng.

Sau bài học, người học có thể:

- Phân biệt bài toán tối ưu cực tiểu và cực đại.
- Định nghĩa thể hiện đầu vào, lời giải khả thi, ALG và OPT.
- Viết đúng bất đẳng thức xấp xỉ cho từng mục tiêu.
- Diễn giải hệ số \(\alpha\) và tỉ lệ giá trị tối ưu được bảo đảm.
- Tính tỉ số xấp xỉ và sai số tương đối trên một thể hiện.
- Phân biệt sai số nhân với sai số cộng.
- Xử lý trường hợp OPT bằng 0 hoặc giá trị tối ưu rất nhỏ.
- Dùng cận trên và cận dưới để chứng minh bảo đảm.
- Chứng minh thuật toán 2-xấp xỉ cho Vertex Cover.
- Giải thích thuật toán double-tree 2-xấp xỉ cho Metric TSP.
- Chứng minh bảo đảm \(1-1/e\) của greedy Max Coverage.
- Phân biệt tỉ số xấp xỉ với sai số số học do làm tròn.
- Hiểu PTAS và FPTAS cùng quan hệ giữa độ chính xác và thời gian chạy.
- Trình bày một định lý xấp xỉ với đầy đủ giả định, lượng từ và độ phức tạp.

## 1. Bài toán tối ưu và lời giải khả thi

Một bài toán tối ưu yêu cầu tìm một lời giải trong tập các lời giải hợp lệ sao cho một hàm mục tiêu đạt giá trị tốt nhất.

Một thể hiện \(I\) thường bao gồm dữ liệu đầu vào, các ràng buộc và tham số của bài toán. Tập lời giải khả thi được ký hiệu là \(\mathcal{F}(I)\). Hàm mục tiêu \(f(I,x)\) gán một giá trị cho lời giải x.

Với bài toán cực tiểu:

\[
\operatorname{OPT}(I)=
\min_{x\in\mathcal{F}(I)} f(I,x)
\]

Với bài toán cực đại:

\[
\operatorname{OPT}(I)=
\max_{x\in\mathcal{F}(I)} f(I,x)
\]

Thuật toán xấp xỉ trả về một lời giải khả thi \(x_{\mathrm{ALG}}\), từ đó có giá trị:

\[
\operatorname{ALG}(I)=f(I,x_{\mathrm{ALG}})
\]

Điều kiện khả thi rất quan trọng. Một lời giải có giá trị mục tiêu tốt nhưng vi phạm ràng buộc không phải là lời giải xấp xỉ hợp lệ.

### 1.1. Ví dụ bài toán cực tiểu

Trong bài toán Vertex Cover, đầu vào là đồ thị vô hướng \(G=(V,E)\). Ta cần chọn một tập đỉnh \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc C, đồng thời tối thiểu hóa \(|C|\).

- Ràng buộc: mọi cạnh phải được phủ.
- Giá trị lời giải: số đỉnh được chọn.
- OPT: kích thước vertex cover nhỏ nhất.
- ALG: kích thước vertex cover mà thuật toán trả về.

Nếu thuật toán trả về tập đỉnh hợp lệ có 20 đỉnh và OPT bằng 10, tỉ số chi phí là 2. Thuật toán đạt bảo đảm 2-xấp xỉ trên thể hiện đó.

### 1.2. Ví dụ bài toán cực đại

Trong bài toán Max Coverage, đầu vào là một vũ trụ phần tử U, một họ tập con \(S_1,\ldots,S_m\) và số nguyên k. Ta chọn tối đa k tập để số phần tử khác nhau được phủ là lớn nhất.

- Ràng buộc: chọn không quá k tập.
- Giá trị lời giải: số phần tử thuộc hợp của các tập đã chọn.
- OPT: số phần tử phủ được lớn nhất bởi không quá k tập.
- ALG: số phần tử mà thuật toán chọn được phủ.

Nếu OPT bằng 100 phần tử và thuật toán phủ được 80, thuật toán đạt 80% giá trị tối ưu. Theo quy ước hệ số ít nhất 1, đây là hệ số \(100/80=1,25\)-xấp xỉ trên thể hiện đó.

### 1.3. ALG phải là lời giải khả thi

Khi đánh giá một thuật toán xấp xỉ, cần kiểm tra hai phần riêng:

1. Thuật toán có luôn tạo ra lời giải thỏa mọi ràng buộc không?
2. Giá trị lời giải khả thi có được chặn gần OPT theo hệ số yêu cầu không?

Bảo đảm tỉ số không thay thế chứng minh tính khả thi. Ví dụ, trong Vertex Cover, tập đỉnh có kích thước rất nhỏ nhưng bỏ sót một cạnh không phải là vertex cover và không được dùng làm lời giải để chứng minh tỉ số.

### 1.4. Vì sao OPT có thể khó tính?

Đối với nhiều bài toán NP-khó, tìm OPT chính xác có thể đòi hỏi thời gian tăng rất nhanh theo kích thước đầu vào nếu P khác NP. Thuật toán xấp xỉ tránh việc phải tìm nghiệm tối ưu chính xác, nhưng vẫn cung cấp một bảo đảm có thể chứng minh.

Trong thực tế, OPT thường không được biết khi chạy thuật toán. Nó là đại lượng chuẩn trong định nghĩa và chứng minh. Ta có thể dùng cận dưới hoặc cận trên của OPT để chứng minh tỉ số mà không cần tính chính xác OPT cho từng đầu vào.

## 2. Tỉ số xấp xỉ cho bài toán cực tiểu

Với bài toán cực tiểu, mọi lời giải khả thi có chi phí ít nhất bằng tối ưu:

\[
\operatorname{ALG}(I)\ge\operatorname{OPT}(I)
\]

Khi \(\operatorname{OPT}(I)>0\), tỉ số xấp xỉ trên thể hiện I là:

\[
\rho_{\min}(I)=
\frac{\operatorname{ALG}(I)}{\operatorname{OPT}(I)}
\]

Giá trị này không nhỏ hơn 1. Giá trị càng gần 1 thì lời giải càng gần tối ưu.

Một thuật toán có bảo đảm \(\alpha\)-xấp xỉ nếu:

\[
\forall I,\quad
\operatorname{ALG}(I)\le
\alpha\operatorname{OPT}(I)
\]

với \(\alpha\ge1\) là hằng số hoặc tham số được nêu rõ trong định lý.

### 2.1. Diễn giải hệ số

- \(\alpha=1\): thuật toán luôn tìm được nghiệm tối ưu.
- \(\alpha=1,1\): chi phí không vượt quá 110% chi phí tối ưu.
- \(\alpha=2\): chi phí không vượt quá hai lần tối ưu.
- \(\alpha=5\): chi phí không vượt quá năm lần tối ưu.

Hệ số nhỏ hơn hoặc bằng 1 không thể là bảo đảm tổng quát theo định nghĩa trên, trừ trường hợp thuật toán tối ưu với \(\alpha=1\). Một hệ số nhỏ hơn 1 sẽ yêu cầu thuật toán trả lời có chi phí thấp hơn OPT, trái với định nghĩa tối ưu.

### 2.2. Ví dụ tính tỉ số

Một thuật toán tìm đường đi có tổng trọng số 54, trong khi đường đi ngắn nhất có trọng số 45:

\[
\rho_{\min}=\frac{54}{45}=1,2
\]

Thuật toán tốn hơn tối ưu 20%. Trên thể hiện này, nó thỏa cận 1,2; để gọi toàn bộ thuật toán là 1,2-xấp xỉ, cần chứng minh cận đó đúng với mọi thể hiện đầu vào hợp lệ.

### 2.3. Sai số tương đối cho bài toán cực tiểu

Sai số tương đối của một lời giải cực tiểu có thể định nghĩa:

\[
\epsilon_{\min}(I)=
\frac{\operatorname{ALG}(I)-\operatorname{OPT}(I)}
{\operatorname{OPT}(I)}
\]

với OPT dương.

Vì:

\[
\rho_{\min}=1+\epsilon_{\min}
\]

một thuật toán \(\alpha\)-xấp xỉ có sai số tương đối không vượt quá \(\alpha-1\).

Ví dụ, bảo đảm 1,25-xấp xỉ tương ứng với chi phí dư không quá 25% so với OPT.

### 2.4. Cận trên của ALG và cận dưới của OPT

Để chứng minh một thuật toán cực tiểu là \(\alpha\)-xấp xỉ, ta thường tìm:

- Một cận trên cho chi phí của lời giải thuật toán.
- Một cận dưới cho giá trị tối ưu.

Nếu chứng minh được:

\[
\operatorname{ALG}(I)\le U(I)
\]

và:

\[
\operatorname{OPT}(I)\ge L(I)>0
\]

đồng thời:

\[
U(I)\le\alpha L(I)
\]

thì:

\[
\operatorname{ALG}(I)
\le U(I)
\le\alpha L(I)
\le\alpha\operatorname{OPT}(I)
\]

Đây là mẫu chứng minh thường gặp. Ta không cần biết chính xác OPT; một cận dưới đủ mạnh là có thể chứng minh bảo đảm.

## 3. Tỉ số xấp xỉ cho bài toán cực đại

Với bài toán cực đại, lời giải khả thi không thể có giá trị lớn hơn tối ưu:

\[
\operatorname{ALG}(I)\le\operatorname{OPT}(I)
\]

Nếu OPT dương, có thể dùng tỉ lệ đạt được:

\[
q_{\max}(I)=
\frac{\operatorname{ALG}(I)}{\operatorname{OPT}(I)}
\]

Giá trị nằm trong khoảng từ 0 đến 1. Giá trị càng gần 1 càng tốt.

Để dùng hệ số xấp xỉ \(\alpha\ge1\) thống nhất với bài toán cực tiểu, định nghĩa:

\[
\rho_{\max}(I)=
\frac{\operatorname{OPT}(I)}{\operatorname{ALG}(I)}
\]

khi ALG dương. Thuật toán là \(\alpha\)-xấp xỉ nếu:

\[
\boxed{
\forall I,\quad
\operatorname{ALG}(I)\ge
\frac{\operatorname{OPT}(I)}{\alpha}
}
\]

### 3.1. Diễn giải hệ số

- \(\alpha=1\): giá trị đạt được bằng tối ưu.
- \(\alpha=2\): thuật toán đạt ít nhất một nửa giá trị tối ưu.
- \(\alpha=4\): thuật toán đạt ít nhất một phần tư giá trị tối ưu.

Hệ số càng gần 1 càng tốt. Đừng diễn giải 2-xấp xỉ cho cực đại là thuật toán đạt gấp đôi tối ưu; điều đó không thể xảy ra đối với một lời giải khả thi.

### 3.2. Ví dụ tính tỉ lệ đạt được

Một thuật toán chọn các dự án có tổng lợi nhuận 72, trong khi lợi nhuận tối ưu là 90:

\[
q_{\max}=\frac{72}{90}=0,8
\]

Thuật toán đạt 80% tối ưu. Theo quy ước hệ số ít nhất 1:

\[
\rho_{\max}=\frac{90}{72}=1,25
\]

Do đó, lời giải trên thể hiện này có hệ số 1,25.

### 3.3. Sai số tương đối cho bài toán cực đại

Sai số tương đối được định nghĩa:

\[
\epsilon_{\max}(I)=
\frac{\operatorname{OPT}(I)-\operatorname{ALG}(I)}
{\operatorname{OPT}(I)}
\]

với OPT dương. Vì \(q_{\max}=\operatorname{ALG}/\operatorname{OPT}\), ta có:

\[
\epsilon_{\max}=1-q_{\max}
\]

Nếu thuật toán bảo đảm \(\operatorname{ALG}\ge\operatorname{OPT}/\alpha\), thì:

\[
\epsilon_{\max}\le1-\frac1\alpha
\]

Ví dụ, hệ số 2-xấp xỉ bảo đảm sai số tương đối không vượt quá 50% theo định nghĩa này.

### 3.4. Cận dưới của ALG và cận trên của OPT

Để chứng minh bảo đảm cho bài toán cực đại, ta thường cần:

- Cận dưới cho giá trị lời giải thuật toán.
- Cận trên cho giá trị tối ưu.

Nếu:

\[
\operatorname{ALG}(I)\ge L(I)
\]

và:

\[
\operatorname{OPT}(I)\le U(I)
\]

đồng thời:

\[
L(I)\ge U(I)/\alpha
\]

thì:

\[
\operatorname{ALG}(I)
\ge L(I)
\ge U(I)/\alpha
\ge \operatorname{OPT}(I)/\alpha
\]

Đây là hướng bất đẳng thức đối ngược với bài toán cực tiểu.

## 4. Hai quy ước tỉ số và cách tránh nhầm lẫn

Tài liệu và bài báo có thể dùng hai quy ước khác nhau, nhất là với bài toán cực đại.

| Mục tiêu | Tỉ số đạt được | Hệ số không nhỏ hơn 1 |
|---|---|---|
| Cực tiểu | \(\operatorname{ALG}/\operatorname{OPT}\) | \(\operatorname{ALG}/\operatorname{OPT}\le\alpha\) |
| Cực đại | \(\operatorname{ALG}/\operatorname{OPT}\) | \(\operatorname{ALG}/\operatorname{OPT}\ge1/\alpha\) |
| Cực đại, quy ước hệ số nghịch đảo | — | \(\operatorname{OPT}/\operatorname{ALG}\le\alpha\) |

Khi một tài liệu nói “approximation ratio 0,8” cho bài toán cực đại, có thể họ đang nói thuật toán đạt 80% OPT. Khi tài liệu khác nói “1,25-approximation”, họ có thể dùng hệ số nghịch đảo. Hai phát biểu tương đương nếu cùng mô hình và cùng lời giải:

\[
0,8=\frac1{1,25}
\]

### 4.1. Cách đọc một định lý

Trước khi so sánh hệ số, hãy kiểm tra:

1. Bài toán là cực tiểu hay cực đại?
2. Đại lượng ALG là chi phí hay giá trị?
3. Tỉ số được định nghĩa theo thứ tự nào?
4. Bảo đảm là bất đẳng thức nào?
5. Hệ số nhỏ hơn hay lớn hơn 1 có nghĩa là tốt hơn theo quy ước đó?

Cách an toàn nhất là viết bất đẳng thức trực tiếp, thay vì chỉ ghi “ratio = 2”.

### 4.2. So sánh hai thuật toán

Với bài toán cực tiểu, thuật toán có hệ số 1,2 tốt hơn hệ số 1,5 theo bảo đảm xấu nhất.

Với bài toán cực đại theo quy ước hệ số nghịch đảo, 1,2 cũng tốt hơn 1,5 vì nó bảo đảm một phần lớn hơn của OPT.

Nếu dùng tỉ lệ đạt được, thuật toán có bảo đảm 0,8 tốt hơn 0,67. Không được so sánh 0,8 với 1,2 mà không chuyển về cùng quy ước.

## 5. Sai số nhân và sai số cộng

Tỉ số xấp xỉ là bảo đảm nhân. Nó kiểm soát sai lệch theo tỷ lệ so với OPT.

Một bảo đảm cộng có dạng:

- Cực tiểu: \(\operatorname{ALG}\le\operatorname{OPT}+\Delta\).
- Cực đại: \(\operatorname{ALG}\ge\operatorname{OPT}-\Delta\).

Trong đó \(\Delta\) là giới hạn sai lệch tuyệt đối.

### 5.1. Ví dụ sai số cộng

Giả sử bài toán cực tiểu có OPT=100 và thuật toán trả về ALG=108. Sai số cộng là 8; sai số tương đối là 8%.

Nếu OPT=10 và ALG=18, sai số cộng vẫn là 8 nhưng sai số tương đối là 80%. Cùng một sai lệch tuyệt đối có ý nghĩa rất khác nhau tùy quy mô tối ưu.

### 5.2. Chuyển đổi giữa hai loại bảo đảm

Nếu OPT có cận dưới \(L>0\), một bảo đảm cộng:

\[
\operatorname{ALG}\le\operatorname{OPT}+\Delta
\]

suy ra:

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
\le1+\frac{\Delta}{L}
\]

vì \(\operatorname{OPT}\ge L\).

Ngược lại, bảo đảm nhân \(\operatorname{ALG}\le\alpha\operatorname{OPT}\) cho sai lệch cộng:

\[
\operatorname{ALG}-\operatorname{OPT}
\le(\alpha-1)\operatorname{OPT}
\]

Nếu OPT không bị chặn trên, vế phải không phải một hằng số cộng đồng nhất.

### 5.3. Không nhầm sai số xấp xỉ với sai số số học

Sai số xấp xỉ đến từ việc thuật toán chọn một lời giải khác tối ưu. Sai số số học đến từ biểu diễn số hữu hạn, làm tròn, phép tính dấu phẩy động hoặc đo lường.

Hai loại có thể cùng xuất hiện nhưng cần phân tích riêng. Một thuật toán có bảo đảm 2-xấp xỉ về mặt tổ hợp vẫn có thể cài đặt sai do tràn số; một phép tính dấu phẩy động chính xác không tự làm lời giải tổ hợp trở thành tối ưu.

## 6. Trường hợp OPT bằng 0 hoặc rất nhỏ

Tỉ số \(\operatorname{ALG}/\operatorname{OPT}\) cho cực tiểu và \(\operatorname{OPT}/\operatorname{ALG}\) cho cực đại cần được xem xét cẩn thận khi mẫu số bằng 0.

### 6.1. Cực tiểu với OPT bằng 0

Nếu OPT=0 và mọi chi phí khả thi đều không âm, một thuật toán có bảo đảm nhân:

\[
\operatorname{ALG}\le\alpha\operatorname{OPT}
\]

phải trả về ALG=0. Nếu thuật toán trả về chi phí dương, không tồn tại hệ số hữu hạn thỏa bất đẳng thức trên thể hiện đó.

Có thể xử lý bằng một trong các cách:

- Chứng minh thuật toán nhận biết và trả lời tối ưu trên mọi thể hiện có OPT=0.
- Giới hạn miền thể hiện xét sao cho OPT dương.
- Dùng một bảo đảm cộng nếu bài toán cho phép và phát biểu rõ sai lệch tuyệt đối.
- Định nghĩa riêng trường hợp suy biến.

Không được chia cho 0 rồi báo cáo một tỉ số hữu hạn.

### 6.2. Cực đại với OPT bằng 0

Nếu OPT=0 và giá trị khả thi không âm, mọi lời giải khả thi có giá trị 0. Bất đẳng thức:

\[
\operatorname{ALG}\ge\operatorname{OPT}/\alpha
\]

trở thành ALG≥0 và không gặp vấn đề về chia trong dạng bất đẳng thức. Tuy nhiên, tỉ số nghịch đảo OPT/ALG vẫn có thể là 0/0 nếu ALG=0.

Vì vậy, định nghĩa bảo đảm bằng bất đẳng thức thường an toàn hơn định nghĩa chỉ bằng thương số.

### 6.3. OPT rất nhỏ

Ngay cả khi OPT dương, một giá trị rất nhỏ có thể làm tỉ số nhạy với sai số đo hoặc chi phí cố định. Cần xác định đơn vị và miền giá trị mục tiêu, đồng thời tránh kết luận dựa trên thương số không ổn định khi mẫu số gần 0.

### 6.4. Hàm mục tiêu có thể âm

Các định nghĩa hệ số xấp xỉ chuẩn thường giả định giá trị mục tiêu không âm hoặc đã được chuẩn hóa phù hợp. Nếu mục tiêu có thể âm, phép nhân với \(\alpha\) có thể đảo ý nghĩa của so sánh và hệ số tỉ số không còn diễn giải thông thường.

Với mục tiêu có giá trị âm, cần chuyển về dạng không âm bằng một phép biến đổi hợp lệ hoặc dùng một định nghĩa sai số khác được nêu rõ. Không nên áp dụng máy móc công thức \(\operatorname{ALG}\le\alpha\operatorname{OPT}\).

## 7. Chứng minh bảo đảm xấp xỉ bằng cận

Một định lý xấp xỉ cần chứng minh cả tính khả thi lẫn chất lượng.

### 7.1. Mẫu cho bài toán cực tiểu

Ta muốn chứng minh:

\[
\operatorname{ALG}(I)\le\alpha\operatorname{OPT}(I)
\]

Một chiến lược là:

1. Xây dựng lời giải khả thi.
2. Chặn chi phí của lời giải thuật toán từ phía trên.
3. Tìm một cận dưới cho OPT.
4. So sánh hai cận để suy ra hệ số.

Ví dụ, nếu:

\[
\operatorname{ALG}(I)\le2L(I)
\]

và:

\[
L(I)\le\operatorname{OPT}(I)
\]

thì:

\[
\operatorname{ALG}(I)\le2\operatorname{OPT}(I)
\]

### 7.2. Mẫu cho bài toán cực đại

Ta muốn chứng minh:

\[
\operatorname{ALG}(I)\ge
\operatorname{OPT}(I)/\alpha
\]

Một chiến lược là:

1. Xây dựng lời giải khả thi.
2. Chứng minh giá trị lời giải thuật toán ít nhất L.
3. Chặn OPT từ phía trên bởi U.
4. Chứng minh \(L\ge U/\alpha\).

Khi đó:

\[
\operatorname{ALG}\ge L\ge U/\alpha
\ge\operatorname{OPT}/\alpha
\]

### 7.3. Dùng cận kép

Một số bài toán có thể xây dựng đồng thời cận dưới và cận trên. Nếu hai cận đủ sát, ta có thể chứng minh chất lượng thuật toán mà không tìm OPT chính xác.

Ví dụ, một nghiệm khả thi cho bài toán cực tiểu cho cận trên của OPT, còn một đối ngẫu khả thi trong quy hoạch tuyến tính có thể cho cận dưới. Nếu nghiệm thuật toán không vượt quá một hệ số cố định của cận dưới, ta có bảo đảm xấp xỉ.

### 7.4. Tính khả thi và chất lượng là hai định lý

Một chứng minh đầy đủ thường có hai mệnh đề:

- **Tính khả thi:** thuật toán luôn trả về một nghiệm thuộc \(\mathcal{F}(I)\).
- **Chất lượng:** giá trị mục tiêu của nghiệm đó thỏa bất đẳng thức xấp xỉ.

Nếu thiếu một trong hai, chưa thể gọi thuật toán là thuật toán xấp xỉ cho bài toán đang xét.

## 8. Ví dụ cực tiểu: Vertex Cover 2-xấp xỉ

Vertex Cover là bài toán chọn ít đỉnh nhất sao cho mọi cạnh có ít nhất một đầu mút được chọn. Bài toán này là NP-khó trên đồ thị tổng quát, nhưng có một thuật toán 2-xấp xỉ đơn giản.

### 8.1. Thuật toán dựa trên matching cực đại

Một matching là tập cạnh đôi một không chung đỉnh. Matching cực đại (maximal matching) là matching mà không thể thêm cạnh nào khác mà vẫn giữ tính chất đôi một không chung đỉnh. Matching cực đại không nhất thiết là matching có số cạnh lớn nhất.

Thuật toán:

1. Khởi tạo matching M rỗng.
2. Duyệt các cạnh chưa bị loại.
3. Khi gặp cạnh có cả hai đầu mút chưa được dùng, thêm cạnh đó vào M.
4. Loại khỏi các lựa chọn tiếp theo mọi cạnh có chung đầu mút với cạnh vừa chọn.
5. Sau khi hoàn tất, đưa cả hai đầu mút của mỗi cạnh trong M vào tập C.
6. Trả về C.

Mã giả:

    APPROX-VERTEX-COVER(G):
        M = empty set

        for each edge (u, v) in E:
            if u and v are not endpoints of an edge in M:
                add (u, v) to M

        C = empty set
        for each edge (u, v) in M:
            add u and v to C

        return C

### 8.2. Tính khả thi

Do M là matching cực đại, không còn cạnh nào có cả hai đầu mút nằm ngoài các đầu mút của M. Nếu còn một cạnh như vậy, ta có thể thêm nó vào M, trái với tính cực đại.

Tập C chứa cả hai đầu mút của mọi cạnh trong M. Xét một cạnh e bất kỳ:

- Nếu e thuộc M, cả hai đầu mút của e nằm trong C.
- Nếu e không thuộc M, vì M cực đại nên e phải có ít nhất một đầu mút chung với một cạnh trong M. Đầu mút chung đó được đưa vào C.

Do đó mọi cạnh đều được phủ, C là vertex cover hợp lệ.

### 8.3. Cận dưới cho OPT

Các cạnh trong M đôi một không chung đỉnh. Một vertex cover phải chọn ít nhất một đầu mút của mỗi cạnh trong M.

Vì các cạnh của M rời nhau, một đỉnh được chọn không thể đồng thời phủ hai cạnh khác nhau trong M. Do đó:

\[
\operatorname{OPT}(G)\ge|M|
\]

### 8.4. Cận trên cho ALG

Thuật toán chọn hai đầu mút của mỗi cạnh trong M. Vì M là matching, các đầu mút không trùng nhau, nên:

\[
|C|=2|M|
\]

Kết hợp với cận dưới:

\[
|C|=2|M|
\le2\operatorname{OPT}(G)
\]

Vì vậy:

\[
\boxed{
\operatorname{ALG}(G)\le2\operatorname{OPT}(G)
}
\]

Thuật toán là 2-xấp xỉ.

### 8.5. Độ phức tạp

Nếu duyệt cạnh một lần và đánh dấu các đỉnh đã được ghép, thuật toán có thể cài đặt trong:

\[
O(|V|+|E|)
\]

thời gian và \(O(|V|)\) bộ nhớ phụ, ngoài biểu diễn đồ thị. Đây là thời gian đa thức, phù hợp cho đồ thị lớn.

### 8.6. Ý nghĩa của chứng minh

Điểm cốt lõi không phải là matching cực đại có kích thước tối ưu. Ta chỉ cần một matching cực đại bất kỳ:

- Nó tạo một nghiệm vertex cover có kích thước 2|M|.
- Mọi vertex cover tối ưu cần ít nhất |M| đỉnh.

Hai cận này đủ để suy ra tỉ số 2. Đây là ví dụ điển hình về cách dùng một đại lượng dễ tính làm cận dưới cho OPT.

## 9. Ví dụ cực tiểu: Metric TSP 2-xấp xỉ

Bài toán người du lịch (Traveling Salesperson Problem, TSP) yêu cầu tìm chu trình có tổng trọng số nhỏ nhất đi qua mỗi đỉnh đúng một lần rồi quay về điểm xuất phát.

Trong Metric TSP, khoảng cách thỏa:

- Không âm.
- Đối xứng.
- Khoảng cách từ một đỉnh đến chính nó bằng 0.
- Bất đẳng thức tam giác: \(d(u,w)\le d(u,v)+d(v,w)\).

Ta có thuật toán 2-xấp xỉ dựa trên cây khung nhỏ nhất (MST).

### 9.1. Thuật toán double-tree

1. Tính một cây khung nhỏ nhất T của đồ thị đầy đủ theo khoảng cách metric.
2. Nhân đôi mỗi cạnh của T để tạo đa đồ thị Euler.
3. Tìm một chu trình Euler trong đa đồ thị.
4. Đi theo chu trình Euler, nhưng khi gặp một đỉnh đã thăm thì bỏ qua lần xuất hiện lặp và đi tắt đến đỉnh chưa thăm tiếp theo.
5. Quay về đỉnh xuất phát.

Việc đi tắt hợp lệ nhờ bất đẳng thức tam giác.

### 9.2. MST không đắt hơn OPT

Xóa một cạnh bất kỳ khỏi chu trình TSP tối ưu sẽ thu được một cây khung. Vì MST là cây khung có tổng trọng số nhỏ nhất:

\[
w(T)\le\operatorname{OPT}_{TSP}
\]

### 9.3. Nhân đôi cây

Nhân đôi mỗi cạnh của T tạo một đa đồ thị liên thông, trong đó bậc của mọi đỉnh là số chẵn. Do đó tồn tại chu trình Euler.

Tổng trọng số của chu trình Euler bằng:

\[
2w(T)
\]

### 9.4. Shortcut không tăng chi phí

Khi bỏ qua một đỉnh đã thăm, thay đoạn đi qua các đỉnh trung gian bằng một cạnh trực tiếp giữa hai đỉnh còn lại. Bất đẳng thức tam giác bảo đảm cạnh trực tiếp không dài hơn đường đi bị thay thế.

Sau khi shortcut, ta có một chu trình đi qua mỗi đỉnh đúng một lần, có tổng trọng số không vượt quá \(2w(T)\).

Suy ra:

\[
\operatorname{ALG}_{TSP}
\le2w(T)
\le2\operatorname{OPT}_{TSP}
\]

Do đó double-tree là thuật toán 2-xấp xỉ cho Metric TSP.

### 9.5. Điều kiện metric là thiết yếu

Nếu khoảng cách không thỏa bất đẳng thức tam giác, shortcut có thể làm tăng chi phí rất lớn. Chứng minh 2-xấp xỉ dựa trực tiếp vào tính chất metric; không thể áp dụng nguyên xi cho TSP tổng quát.

## 10. Ví dụ cực đại: Greedy cho Max Coverage

Max Coverage yêu cầu chọn không quá k tập trong họ tập con để tối đa hóa số phần tử khác nhau được phủ.

Thuật toán greedy ở mỗi bước chọn tập làm tăng số phần tử mới được phủ nhiều nhất.

### 10.1. Thuật toán

Gọi C là hợp các tập đã chọn, ban đầu rỗng. Trong tối đa k vòng:

1. Với mỗi tập chưa chọn, tính số phần tử mới mà tập đó bổ sung vào C.
2. Chọn tập có mức tăng lớn nhất.
3. Cập nhật C.
4. Dừng khi đã chọn k tập hoặc không còn mức tăng dương.

Mã giả:

    GREEDY-MAX-COVERAGE(U, S, k):
        C = empty set
        A = empty collection

        repeat at most k times:
            choose S_j maximizing |S_j - C|
            if |S_j - C| == 0:
                break
            add S_j to A
            C = C union S_j

        return A

### 10.2. Hàm phủ là hàm đơn điệu và dưới mô-đun

Đặt:

\[
f(A)=\left|\bigcup_{S_j\in A}S_j\right|
\]

Hàm f đơn điệu: thêm một tập không làm giảm số phần tử được phủ.

Hàm f cũng có tính chất lợi ích biên giảm dần (submodular): nếu \(A\subseteq B\), thì với một tập S:

\[
f(A\cup\{S\})-f(A)
\ge
f(B\cup\{S\})-f(B)
\]

Lý do là khi đã chọn nhiều tập hơn, số phần tử mới mà S có thể bổ sung chỉ có thể giảm.

### 10.3. Phân tích lợi ích biên

Gọi \(A_i\) là tập các lựa chọn sau i vòng greedy, và \(f(A_i)\) là số phần tử đang được phủ.

Gọi \(O\) là một lựa chọn tối ưu gồm không quá k tập. Tại bước i, số phần tử tối ưu còn chưa được phủ là:

\[
f(O\cup A_i)-f(A_i)
\]

Do f đơn điệu:

\[
f(O\cup A_i)\ge f(O)=\operatorname{OPT}
\]

Do tính dưới mô-đun, lợi ích biên của hợp tối ưu có thể được chặn bởi tổng lợi ích biên của từng tập trong O. Vì O có không quá k tập, tồn tại ít nhất một tập trong O có lợi ích biên không nhỏ hơn:

\[
\frac{\operatorname{OPT}-f(A_i)}{k}
\]

Greedy chọn tập có lợi ích biên lớn nhất trong tất cả tập, nên mức tăng của greedy ở vòng i+1 ít nhất bằng giá trị này.

Do đó:

\[
f(A_{i+1})-f(A_i)
\ge
\frac{\operatorname{OPT}-f(A_i)}{k}
\]

### 10.4. Giải truy hồi

Chuyển vế:

\[
\operatorname{OPT}-f(A_{i+1})
\le
\left(1-\frac1k\right)
(\operatorname{OPT}-f(A_i))
\]

Lặp k lần:

\[
\operatorname{OPT}-f(A_k)
\le
\left(1-\frac1k\right)^k
\operatorname{OPT}
\]

Suy ra:

\[
f(A_k)\ge
\left(1-\left(1-\frac1k\right)^k\right)
\operatorname{OPT}
\]

Vì:

\[
\left(1-\frac1k\right)^k\le e^{-1}
\]

nên:

\[
\boxed{
f(A_k)\ge(1-1/e)\operatorname{OPT}
}
\]

Greedy đạt ít nhất khoảng 63,2% giá trị tối ưu. Theo quy ước hệ số nghịch đảo cho cực đại, hệ số là:

\[
\alpha=\frac{1}{1-1/e}
\]

xấp xỉ 1,582.

### 10.5. Độ phức tạp

Nếu tính trực tiếp lợi ích biên của từng tập ở mỗi vòng, có thể cần O(kmN) thao tác kiểm tra trong cách cài đặt đơn giản, với m tập và N phần tử. Dùng cấu trúc dữ liệu đánh dấu phần tử đã phủ và cập nhật số lượng còn lại có thể giảm chi phí thực tế.

Bảo đảm xấp xỉ xuất phát từ tính đơn điệu và dưới mô-đun, không chỉ từ việc greedy chọn một tập có vẻ tốt nhất ở từng bước.

## 11. PTAS và FPTAS

Một hệ số xấp xỉ cố định không phải lựa chọn duy nhất. Một số bài toán có thuật toán cho phép người dùng chọn độ chính xác mong muốn.

### 11.1. PTAS

Một chương trình xấp xỉ thời gian đa thức (Polynomial-Time Approximation Scheme, PTAS) nhận tham số \(\epsilon>0\). Với mỗi \(\epsilon\) cố định, nó trả về nghiệm:

- Cực tiểu: \(\operatorname{ALG}\le(1+\epsilon)\operatorname{OPT}\).
- Cực đại: \(\operatorname{ALG}\ge(1-\epsilon)\operatorname{OPT}\), theo một quy ước thường dùng cho scheme.

Thời gian chạy là đa thức theo kích thước đầu vào n khi \(\epsilon\) cố định, nhưng số mũ hoặc hệ số có thể phụ thuộc mạnh vào \(1/\epsilon\).

PTAS cho phép độ chính xác gần tùy ý khi chấp nhận thời gian tăng theo \(\epsilon\).

### 11.2. FPTAS

Một chương trình xấp xỉ thời gian đa thức đầy đủ (Fully Polynomial-Time Approximation Scheme, FPTAS) có thời gian chạy đa thức theo cả:

- Kích thước đầu vào n.
- \(1/\epsilon\).

Đây là bảo đảm mạnh hơn PTAS. Mọi FPTAS đều là PTAS, nhưng không phải mọi PTAS đều là FPTAS.

### 11.3. Bảng so sánh

| Đặc điểm | PTAS | FPTAS |
|---|---|---|
| Tham số độ chính xác | \(\epsilon>0\) | \(\epsilon>0\) |
| Bảo đảm chất lượng | Tiến gần tối ưu khi \(\epsilon\) giảm | Tương tự |
| Thời gian theo n | Đa thức với mỗi epsilon cố định | Đa thức |
| Thời gian theo \(1/\epsilon\) | Có thể tăng siêu đa thức | Đa thức |
| Quan hệ | Scheme xấp xỉ | PTAS mạnh hơn về thời gian |

### 11.4. Ý nghĩa thực tế

Nếu cần lời giải trong giới hạn thời gian, ta có thể chọn epsilon lớn hơn để thuật toán chạy nhanh hơn. Nếu cần độ chính xác cao, epsilon nhỏ hơn thường làm thời gian chạy tăng.

Cần đọc đúng định lý của từng scheme: một số kết quả dùng \(1+\epsilon\) cho cực tiểu, số khác dùng \(1-\epsilon\) cho cực đại. Không nên thay đổi quy ước mà không đổi công thức.

## 12. Tỉ số xấp xỉ và độ phức tạp tính toán

Một thuật toán xấp xỉ hữu ích cần có cả hai thuộc tính:

1. Tạo ra lời giải khả thi.
2. Chạy trong thời gian phù hợp theo kích thước đầu vào và tham số chính xác.

Một thuật toán vét cạn tìm nghiệm tối ưu có tỉ số 1 nhưng có thể không chạy được trên đầu vào lớn. Một thuật toán rất nhanh nhưng chỉ bảo đảm hệ số rất lớn có thể không hữu ích cho ứng dụng.

### 12.1. Thời gian đa thức

Với một hệ số \(\alpha\) cố định, ta thường quan tâm thuật toán có thời gian đa thức theo kích thước mã hóa đầu vào hay không.

Ví dụ:

\[
O(n^2),\quad O(n^3),\quad O(n^4)
\]

đều là đa thức theo n. Một thuật toán có thời gian \(O(2^n)\) không phải thời gian đa thức.

### 12.2. Hệ số xấp xỉ và độ khó

Đối với một số bài toán, tồn tại thuật toán xấp xỉ đơn giản với hệ số hằng. Đối với bài toán khác, việc đạt hệ số tốt hơn có thể khó hơn đáng kể.

Một kết quả xấp xỉ thường gồm:

- Thuật toán và cách xây dựng nghiệm.
- Bảo đảm khả thi.
- Hệ số xấp xỉ.
- Phân tích thời gian và bộ nhớ.
- Điều kiện đầu vào.
- Có thể có cận dưới cho thấy không thể cải thiện hệ số trong một giả định độ phức tạp nhất định.

### 12.3. Không đánh đồng chất lượng với tốc độ

Hai thuật toán đều chạy đa thức nhưng có hệ số xấp xỉ khác nhau. Ngược lại, một thuật toán có hệ số gần 1 có thể chạy chậm hơn đáng kể.

Khi chọn thuật toán, cần cân nhắc cả chất lượng lời giải, kích thước đầu vào, thời gian, bộ nhớ và chi phí triển khai.

## 13. Đánh giá thực nghiệm thuật toán xấp xỉ

Bảo đảm lý thuyết áp dụng cho mọi thể hiện trong mô hình đã nêu. Benchmark cho biết thuật toán hoạt động thế nào trên một tập dữ liệu cụ thể.

### 13.1. Các đại lượng cần ghi

Với mỗi thể hiện I, có thể ghi:

- Kích thước đầu vào và tham số.
- Tính khả thi của lời giải.
- Giá trị ALG.
- Giá trị OPT nếu biết chính xác.
- Cận dưới hoặc cận trên của OPT nếu không biết chính xác.
- Tỉ số xấp xỉ hoặc khoảng tỉ số suy ra từ cận.
- Thời gian chạy và bộ nhớ.
- Số lần chạy và cách tổng hợp kết quả.

### 13.2. Khi không biết OPT

Đối với bài toán NP-khó, thường không thể tính OPT chính xác cho đầu vào lớn. Có thể dùng:

- Cận dưới từ relaxation hoặc đối ngẫu.
- Cận trên từ một nghiệm khả thi khác cho bài toán cực tiểu.
- Cận dưới từ một nghiệm khả thi khác cho bài toán cực đại.
- Nghiệm chính xác trên các thể hiện nhỏ để hiệu chỉnh.
- Bộ giải tối ưu trong thời hạn giới hạn, kèm trạng thái tối ưu hoặc gap.

Phải ghi rõ tỉ số đang dùng OPT chính xác hay một cận. Nếu chỉ có cận, không được báo cáo nó như tỉ số chính xác.

### 13.3. Kiểm tra tính khả thi

Một lời giải có giá trị mục tiêu tốt nhưng vi phạm ràng buộc cần được tính là thất bại. Benchmark nên có bộ kiểm tra độc lập để xác minh ràng buộc của từng lời giải.

### 13.4. So sánh công bằng

Khi so sánh nhiều thuật toán:

- Dùng cùng thể hiện đầu vào.
- Cùng quy ước hàm mục tiêu.
- Cùng điều kiện dừng.
- Ghi rõ tham số và seed ngẫu nhiên.
- Tách thời gian tiền xử lý nếu cần.
- Báo cáo cả trường hợp xấu và phân phối kết quả.
- Không chỉ chọn các thể hiện thuận lợi cho một thuật toán.

## 14. Những lỗi thường gặp

1. **Dùng cùng chiều bất đẳng thức cho cực tiểu và cực đại.** Cực tiểu cần ALG không vượt quá alpha OPT; cực đại cần ALG ít nhất OPT/alpha.
2. **Nhầm hệ số 2 cho cực đại là gấp đôi OPT.** Nó có nghĩa là đạt ít nhất một nửa OPT theo quy ước hệ số nghịch đảo.
3. **So sánh các hệ số theo hai quy ước khác nhau.** Hãy chuyển về cùng dạng bất đẳng thức.
4. **Quên chứng minh tính khả thi.** Nghiệm vi phạm ràng buộc không phải nghiệm xấp xỉ.
5. **Dùng ALG/OPT khi OPT bằng 0.** Cần dùng bất đẳng thức hoặc xử lý trường hợp suy biến riêng.
6. **Bỏ qua giả định không âm.** Hệ số nhân thông thường cần miền giá trị phù hợp.
7. **Nhầm sai số cộng với sai số nhân.** Một sai lệch tuyệt đối cố định không đồng nghĩa với một tỉ số cố định.
8. **Dùng nghiệm tham lam mà không chứng minh.** Chọn tốt nhất cục bộ không tự bảo đảm gần tối ưu toàn cục.
9. **Dùng cận sai chiều.** Cực tiểu cần cận trên ALG và cận dưới OPT; cực đại cần cận dưới ALG và cận trên OPT.
10. **Tuyên bố hệ số từ một thể hiện.** Bảo đảm thuật toán phải đúng với mọi thể hiện trong lớp xét.
11. **Nhầm maximal với maximum.** Matching cực đại không nhất thiết có kích thước lớn nhất; chứng minh Vertex Cover 2-xấp xỉ chỉ cần maximal matching.
12. **Bỏ qua điều kiện metric của TSP.** Chứng minh double-tree dựa vào bất đẳng thức tam giác.
13. **Không nêu ràng buộc k trong Max Coverage.** Bảo đảm greedy được chứng minh cho giới hạn chọn không quá k tập.
14. **Nhầm PTAS với FPTAS.** FPTAS phải đa thức theo cả n và \(1/\epsilon\).
15. **Báo cáo OPT ước lượng như giá trị chính xác.** Cần phân biệt nghiệm tối ưu, cận và khoảng.
16. **Đánh đồng sai số thuật toán với sai số dấu phẩy động.** Hai nguồn sai số cần kiểm tra riêng.

## 15. Quy trình trình bày một bảo đảm xấp xỉ

Khi viết hoặc kiểm tra một định lý xấp xỉ, hãy theo các bước:

1. **Xác định mục tiêu.** Bài toán cực tiểu hay cực đại?
2. **Định nghĩa thể hiện I.** Nêu các dữ liệu và ràng buộc.
3. **Định nghĩa tập khả thi.** Xác định nghiệm nào được chấp nhận.
4. **Định nghĩa hàm mục tiêu.** Nêu đại lượng được tối ưu.
5. **Định nghĩa ALG và OPT.** Cả hai phải cùng thể hiện và cùng đơn vị.
6. **Chọn quy ước tỉ số.** Ghi rõ công thức cho cực tiểu hoặc cực đại.
7. **Kiểm tra trường hợp OPT bằng 0.** Nêu cách xử lý.
8. **Chứng minh tính khả thi.** Chứng minh thuật toán luôn trả nghiệm hợp lệ.
9. **Tìm cận cần thiết.** Cận dưới cho OPT ở cực tiểu; cận trên cho OPT ở cực đại.
10. **So sánh cận.** Suy ra hệ số alpha hoặc tỉ lệ đạt được.
11. **Phân tích thời gian và bộ nhớ.** Dùng kích thước mã hóa đầu vào và tham số.
12. **Nêu giả định.** Chẳng hạn đồ thị metric, trọng số không âm hoặc giới hạn k.
13. **Đánh giá thực nghiệm.** Ghi ALG, OPT hoặc cận và tỉ số tương ứng.
14. **Phân biệt loại sai số.** Sai số nhân, sai số cộng và sai số số học.
15. **Phát biểu định lý đầy đủ.** Bao gồm lượng từ trên mọi thể hiện trong miền xét.

### 15.1. Mẫu cho bài toán cực tiểu

> Với mọi thể hiện I thuộc lớp đầu vào đã nêu, thuật toán A trả về một lời giải khả thi và có chi phí thỏa
>
> \[
> \operatorname{ALG}_A(I)\le
> \alpha\operatorname{OPT}(I),
> \]
>
> trong đó \(\alpha\ge1\) là hằng số. Thuật toán chạy trong thời gian đa thức theo kích thước đầu vào.

### 15.2. Mẫu cho bài toán cực đại

> Với mọi thể hiện I thuộc lớp đầu vào đã nêu, thuật toán A trả về một lời giải khả thi và có giá trị thỏa
>
> \[
> \operatorname{ALG}_A(I)\ge
> \frac{\operatorname{OPT}(I)}{\alpha},
> \]
>
> trong đó \(\alpha\ge1\) là hằng số. Thuật toán chạy trong thời gian đa thức theo kích thước đầu vào.

Nếu bảo đảm chỉ đúng trong kỳ vọng, cần thay ALG bằng kỳ vọng thích hợp và nêu rõ mô hình ngẫu nhiên. Nếu có sai số cộng, phải ghi thêm hằng số và nêu điều kiện độc lập với đầu vào.

## 16. Bài tập tự kiểm tra

### Bài 1: Tỉ số cực tiểu

Một bài toán cực tiểu có OPT=40 và thuật toán trả về ALG=50. Tỉ số trên thể hiện là bao nhiêu?

**Đáp án:**

\[
50/40=1,25
\]

Chi phí thuật toán bằng 125% tối ưu, tức dư 25%.

### Bài 2: Bảo đảm cực tiểu

Một thuật toán thỏa \(\operatorname{ALG}\le3\operatorname{OPT}\). Nó là thuật toán bao nhiêu xấp xỉ?

**Đáp án:**

Thuật toán 3-xấp xỉ cho bài toán cực tiểu, với điều kiện nó luôn trả về lời giải khả thi.

### Bài 3: Tỉ lệ cực đại

OPT=120 và thuật toán đạt ALG=90. Tỉ lệ giá trị đạt được là bao nhiêu?

**Đáp án:**

\[
90/120=0,75
\]

Thuật toán đạt 75% giá trị tối ưu.

### Bài 4: Hệ số cực đại

Với OPT=120 và ALG=90, hệ số nghịch đảo theo quy ước không nhỏ hơn 1 là bao nhiêu?

**Đáp án:**

\[
120/90=4/3\approx1,333
\]

### Bài 5: Diễn giải 2-xấp xỉ cực đại

Một thuật toán 2-xấp xỉ cho bài toán cực đại bảo đảm điều gì?

**Đáp án:**

Nó trả về nghiệm khả thi có giá trị ít nhất \(\operatorname{OPT}/2\), tức ít nhất 50% giá trị tối ưu.

### Bài 6: Sai số tương đối cực tiểu

Một thuật toán có hệ số 1,1 cho bài toán cực tiểu. Sai số tương đối tối đa được bảo đảm là bao nhiêu?

**Đáp án:**

\[
1,1-1=0,1=10\%
\]

### Bài 7: Sai số tương đối cực đại

Một thuật toán cực đại bảo đảm đạt ít nhất 80% OPT. Sai số tương đối tối đa là bao nhiêu?

**Đáp án:**

\[
1-0,8=0,2=20\%
\]

### Bài 8: OPT bằng 0

Với bài toán cực tiểu không âm, nếu OPT=0 thì bảo đảm ALG≤2OPT yêu cầu ALG bằng bao nhiêu?

**Đáp án:**

ALG≤0. Vì ALG không âm, phải có ALG=0.

### Bài 9: Cận cho cực tiểu

Ta biết ALG≤30 và OPT≥15. Có thể suy ra thuật toán 2-xấp xỉ trên thể hiện này không?

**Đáp án:**

Có:

\[
ALG\le30=2\cdot15\le2OPT
\]

### Bài 10: Cận cho cực đại

Ta biết ALG≥40 và OPT≤80. Có thể suy ra thuật toán đạt ít nhất một nửa OPT không?

**Đáp án:**

Có:

\[
ALG\ge40\ge OPT/2
\]

### Bài 11: Vertex Cover

Một matching cực đại có 12 cạnh. Thuật toán chọn cả hai đầu mút của mỗi cạnh. Kích thước vertex cover trả về là bao nhiêu và cận dưới của OPT là bao nhiêu?

**Đáp án:**

Tập trả về có 24 đỉnh; mọi vertex cover phải chứa ít nhất một đầu mút của mỗi cạnh matching, nên OPT≥12. Do đó ALG≤2OPT.

### Bài 12: Điều kiện Metric TSP

Tại sao thuật toán double-tree cần bất đẳng thức tam giác?

**Đáp án:**

Khi bỏ qua đỉnh đã thăm và nối trực tiếp hai đỉnh còn lại, bất đẳng thức tam giác bảo đảm cạnh tắt không dài hơn đường đi qua các đỉnh trung gian.

### Bài 13: Max Coverage greedy

Greedy Max Coverage chọn tập có đặc điểm gì ở mỗi vòng?

**Đáp án:**

Chọn tập làm tăng số phần tử mới được phủ nhiều nhất so với hợp các tập đã chọn.

### Bài 14: Bảo đảm Max Coverage

Greedy Max Coverage với giới hạn chọn k tập đạt bảo đảm nào?

**Đáp án:**

\[
ALG\ge(1-1/e)OPT
\]

tức ít nhất khoảng 63,2% giá trị tối ưu.

### Bài 15: PTAS và FPTAS

Điểm khác biệt về thời gian chạy giữa PTAS và FPTAS là gì?

**Đáp án:**

PTAS đa thức theo kích thước đầu vào với mỗi epsilon cố định; FPTAS đa thức theo cả kích thước đầu vào và \(1/\epsilon\).

### Bài 16: Sai số cộng và nhân

Một thuật toán cực tiểu luôn có ALG≤OPT+5. Có thể kết luận nó 1,05-xấp xỉ không?

**Đáp án:**

Không nếu không có cận dưới dương cho OPT. Tỉ số được suy ra là \(ALG/OPT\le1+5/OPT\), có thể lớn khi OPT nhỏ.

## 17. Kết luận về tỉ số xấp xỉ cho bài toán cực tiểu và cực đại

Tỉ số xấp xỉ so sánh giá trị lời giải khả thi với giá trị tối ưu trên cùng một thể hiện. Với bài toán cực tiểu, thuật toán \(\alpha\)-xấp xỉ phải thỏa:

\[
\operatorname{ALG}(I)\le
\alpha\operatorname{OPT}(I)
\]

Với bài toán cực đại theo quy ước hệ số nghịch đảo, thuật toán phải thỏa:

\[
\operatorname{ALG}(I)\ge
\operatorname{OPT}(I)/\alpha
\]

trong đó \(\alpha\ge1\). Cực tiểu dùng cận trên cho ALG và cận dưới cho OPT; cực đại dùng cận dưới cho ALG và cận trên cho OPT. Luôn kiểm tra tính khả thi trước khi đánh giá chất lượng.

Sai số nhân khác sai số cộng và khác sai số số học do làm tròn. Trường hợp OPT bằng 0 cần được xử lý bằng bất đẳng thức hoặc định nghĩa riêng thay vì chia cho 0. Các ví dụ Vertex Cover, Metric TSP và Max Coverage cho thấy cách xây dựng lời giải, tìm cận và chứng minh hệ số xấp xỉ.

PTAS và FPTAS cho phép điều chỉnh độ chính xác theo tham số epsilon, nhưng cần đọc kỹ bảo đảm và độ phức tạp thời gian. Khi báo cáo kết quả, hãy nêu rõ quy ước tỉ số, giả định của bài toán, ALG, OPT hoặc cận thay thế, tính khả thi, hệ số và thời gian chạy.
