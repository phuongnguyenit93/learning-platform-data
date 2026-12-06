# Phân tích bằng cận dưới của tối ưu và cách tính phần chi phí dư

Khi đánh giá một thuật toán xấp xỉ, ta thường biết chi phí của nghiệm mà thuật toán tìm được nhưng không biết chính xác chi phí tối ưu. Cận dưới của giá trị tối ưu giúp thu hẹp khoảng chưa biết đó. Kết hợp một nghiệm khả thi với một cận dưới hợp lệ, ta có thể tạo ra khoảng chứng nhận, ước lượng phần chi phí dư và đôi khi chứng minh được một bảo đảm xấp xỉ mà không cần biết nghiệm tối ưu.

Bài học này thuộc chương **Sai số và xấp xỉ** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Trong bối cảnh đó, cần phân biệt cận dưới của giá trị tối ưu với cận dưới thời gian chạy: bài học này tập trung vào giá trị mục tiêu của nghiệm, khoảng cách đến tối ưu và sai số của lời giải xấp xỉ.

## 1. Bài toán tối ưu và giá trị tối ưu

Một bài toán tối ưu gồm:

- Tập các nghiệm có thể biểu diễn.
- Các ràng buộc xác định nghiệm nào là khả thi.
- Hàm mục tiêu đo chi phí hoặc lợi ích của mỗi nghiệm khả thi.
- Mục tiêu tìm nghiệm khả thi có giá trị tốt nhất.

Với bài toán tối thiểu hóa, ta muốn tìm nghiệm có chi phí nhỏ nhất:

\[
OPT(I)=\min_{S\in\mathcal F(I)} c_I(S),
\]

trong đó \(I\) là đầu vào, \(\mathcal F(I)\) là tập nghiệm khả thi và \(c_I(S)\) là chi phí của nghiệm \(S\).

Với bài toán tối đa hóa:

\[
OPT(I)=\max_{S\in\mathcal F(I)} v_I(S),
\]

trong đó \(v_I(S)\) là giá trị thu được.

Ký hiệu \(OPT\) thường chỉ giá trị mục tiêu của nghiệm tối ưu, còn nghiệm tối ưu là một đối tượng đạt được giá trị đó. Nếu có nhiều nghiệm cùng tối ưu, giá trị \(OPT\) vẫn là một số duy nhất.

Trong nhiều bài toán tổ hợp, tìm nghiệm tối ưu là khó hoặc tốn thời gian lớn. Thuật toán xấp xỉ trả về một nghiệm khả thi \(S_A\), có giá trị có thể tính trực tiếp. Ta cần một cách đánh giá chất lượng nghiệm mà không phải giải lại bài toán tối ưu.

## 2. Cận dưới và cận trên của giá trị tối ưu

Với bài toán tối thiểu hóa:

- Một cận dưới \(LB\) thỏa \(LB\le OPT\).
- Một nghiệm khả thi có chi phí \(U\) tạo ra cận trên \(OPT\le U\).

Do đó:

\[
\boxed{LB\le OPT\le U.}
\]

Với bài toán tối đa hóa, chiều bất đẳng thức đảo lại:

- Một nghiệm khả thi có giá trị \(L\) cho \(L\le OPT\).
- Một cận trên \(UB\) cho \(OPT\le UB\).

Vì vậy:

\[
\boxed{L\le OPT\le UB.}
\]

Hai cận tạo thành một khoảng chứa giá trị tối ưu. Nếu hai đầu khoảng bằng nhau, ta đã chứng minh được giá trị tối ưu chính xác.

| Loại bài toán | Từ nghiệm khả thi | Từ cận suy luận |
|---|---|---|
| Tối thiểu hóa | Chi phí nghiệm là cận trên | Cận dưới không vượt quá OPT |
| Tối đa hóa | Giá trị nghiệm là cận dưới | Cận trên không nhỏ hơn OPT |

Không được đổi chiều bất đẳng thức chỉ vì một giá trị được gọi là “cận tốt”. Chiều của cận luôn phụ thuộc bài toán đang tối thiểu hóa hay tối đa hóa.

## 3. Khoảng chứng nhận tối ưu

Giả sử bài toán tối thiểu hóa có nghiệm khả thi chi phí \(U\) và cận dưới \(LB\). Khi đó:

\[
LB\le OPT\le U.
\]

Độ rộng khoảng chứng nhận là:

\[
\boxed{\Delta=U-LB.}
\]

Vì \(OPT\ge LB\), phần chi phí dư thực sự của nghiệm đang xét là:

\[
E=U-OPT.
\]

Ta không biết \(OPT\), nhưng có:

\[
0\le E=U-OPT\le U-LB=\Delta.
\]

Như vậy, \(\Delta\) là một cận trên có thể tính được cho phần chi phí dư tuyệt đối. Nó có thể lớn hơn sai số thật vì cận dưới có thể chưa chặt.

Với bài toán tối đa hóa, nếu nghiệm khả thi có giá trị \(L\) và cận trên là \(UB\), thì:

\[
L\le OPT\le UB
\]

và phần giá trị còn thiếu:

\[
0\le OPT-L\le UB-L.
\]

Độ rộng \(UB-L\) là cận trên cho phần giá trị mà nghiệm hiện tại chưa đạt được.

## 4. Ví dụ số về chi phí dư

Một thuật toán giải bài toán tối thiểu hóa trả về nghiệm có chi phí \(U=125\). Một phép thư giãn hoặc chứng minh cấu trúc cho cận dưới \(LB=100\).

Ta có:

\[
100\le OPT\le125.
\]

Phần chi phí dư thật là \(125-OPT\), nhưng chưa biết chính xác. Tuy nhiên:

\[
0\le125-OPT\le125-100=25.
\]

Vì vậy có thể phát biểu chắc chắn rằng nghiệm của thuật toán có chi phí dư không quá 25 đơn vị.

Nếu sau đó tìm được một cận dưới tốt hơn, chẳng hạn \(LB=118\), thì:

\[
118\le OPT\le125
\]

và chi phí dư không quá 7. Nghiệm khả thi không thay đổi, nhưng bằng chứng về chất lượng nghiệm được cải thiện đáng kể.

Điều này cho thấy chất lượng đánh giá phụ thuộc cả vào nghiệm tìm được lẫn độ chặt của cận dưới.

## 5. Cận dưới phải được chứng minh

Một số ước lượng nhỏ hơn nghiệm hiện tại chưa chắc là cận dưới hợp lệ. Muốn dùng \(LB\) để chứng nhận, phải chứng minh mọi nghiệm khả thi đều có giá trị không nhỏ hơn \(LB\) trong bài toán tối thiểu hóa.

Các nguồn cận dưới thường gặp:

1. Ràng buộc cấu trúc: mọi nghiệm phải chọn ít nhất một số lượng đối tượng nhất định.
2. Đếm tài nguyên: mỗi đối tượng được chọn chỉ có thể đáp ứng một lượng yêu cầu giới hạn.
3. Thư giãn bài toán: bỏ một số ràng buộc hoặc cho phép nghiệm linh hoạt hơn để tạo bài toán dễ giải.
4. Đối ngẫu tuyến tính: một nghiệm đối ngẫu khả thi cung cấp cận dưới cho bài toán tối thiểu hóa tương ứng.
5. Bất đẳng thức toán học: dùng tổng, trung bình, định lý hoặc quan hệ tổ hợp để chặn giá trị mục tiêu.
6. Cận từ các bài toán con: chia bài toán thành các phần mà mỗi phần có một cận đã biết, rồi kết hợp theo một phép cộng hoặc cực đại hợp lệ.

Một kết quả thực nghiệm trên vài đầu vào có thể gợi ý cận, nhưng không thay thế chứng minh cho mọi đầu vào thuộc phạm vi cần bảo đảm.

## 6. Cận dưới từ thư giãn bài toán

Thư giãn (relaxation) là cách thay bài toán gốc bằng một bài toán có tập nghiệm khả thi rộng hơn hoặc ràng buộc yếu hơn, sao cho giá trị tối ưu của bài toán mới tạo ra một cận cho bài toán gốc.

Với bài toán tối thiểu hóa, nếu:

- Mọi nghiệm khả thi của bài toán gốc vẫn hợp lệ trong bài toán thư giãn.
- Hàm mục tiêu được giữ nguyên trên các nghiệm gốc.
- Bài toán thư giãn cho phép thêm nghiệm.

thì:

\[
\mathcal F_{\text{gốc}}\subseteq\mathcal F_{\text{thư giãn}}
\]

và do đó:

\[
\min_{x\in\mathcal F_{\text{thư giãn}}}c(x)
\le
\min_{x\in\mathcal F_{\text{gốc}}}c(x).
\]

Giá trị tối ưu của thư giãn là cận dưới cho giá trị tối ưu của bài toán gốc.

Trực giác: khi cho phép nhiều lựa chọn hơn, bài toán tối thiểu hóa có thể đạt chi phí nhỏ hơn hoặc bằng. Vì vậy nghiệm của bài toán dễ hơn không thể có chi phí lớn hơn tối ưu của bài toán gốc.

Đối với bài toán tối đa hóa, thư giãn bằng cách mở rộng tập nghiệm thường tạo ra cận trên, vì thêm lựa chọn không thể làm giá trị tối đa giảm.

## 7. Ví dụ: thư giãn nguyên thành tuyến tính

Xét một bài toán chọn vật có biến nhị phân:

\[
x_i\in\{0,1\},
\]

trong đó \(x_i=1\) nghĩa là chọn vật \(i\). Một mô hình tối thiểu hóa có thể có dạng:

\[
\min \sum_i c_i x_i
\]

với các ràng buộc bao phủ yêu cầu và \(x_i\in\{0,1\}\).

Ta thư giãn điều kiện nguyên bằng:

\[
0\le x_i\le1.
\]

Các giá trị phân số như \(x_i=0.4\) được phép trong bài toán thư giãn, dù chúng không tương ứng với một lựa chọn nguyên hợp lệ của bài toán gốc.

Vì tập nghiệm thư giãn chứa mọi nghiệm nguyên, giá trị tối ưu tuyến tính không lớn hơn giá trị tối ưu nguyên:

\[
OPT_{LP}\le OPT_{IP}.
\]

Do đó \(OPT_{LP}\) là cận dưới cho bài toán tối thiểu hóa nguyên. Một nghiệm nguyên khả thi do thuật toán làm tròn tạo ra lại cung cấp cận trên. Hai giá trị tạo thành khoảng chứng nhận.

Việc thư giãn không bảo đảm nghiệm LP tự nó là nghiệm hợp lệ của bài toán gốc. Cần một bước làm tròn hoặc xây dựng nghiệm để có cận trên.

## 8. Cận dưới từ đối ngẫu tuyến tính

Một mô hình quy hoạch tuyến tính có thể có bài toán đối ngẫu. Định lý đối ngẫu yếu nói rằng với một cặp nghiệm khả thi của bài toán gốc và đối ngẫu, giá trị mục tiêu đối ngẫu không vượt quá giá trị mục tiêu gốc trong trường hợp tối thiểu hóa theo dạng chuẩn tương ứng.

Ví dụ bài toán phủ tập thư giãn:

\[
\begin{aligned}
\min\quad & \sum_j c_jx_j\\
\text{với}\quad & \sum_{j:i\in S_j}x_j\ge1
&&\text{với mọi phần tử }i,\\
&x_j\ge0.
\end{aligned}
\]

Một dạng đối ngẫu tương ứng là:

\[
\begin{aligned}
\max\quad & \sum_i y_i\\
\text{với}\quad & \sum_{i\in S_j}y_i\le c_j
&&\text{với mọi tập }S_j,\\
&y_i\ge0.
\end{aligned}
\]

Mọi nghiệm đối ngẫu khả thi \(y\) cung cấp:

\[
\sum_i y_i\le OPT_{LP}\le OPT_{IP}.
\]

Vì vậy tổng giá trị đối ngẫu là một cận dưới có thể kiểm tra. Khi có nghiệm nguyên khả thi với chi phí \(U\), ta có:

\[
\sum_i y_i\le OPT_{IP}\le U.
\]

Định lý đối ngẫu mạnh cho biết trong điều kiện quy hoạch tuyến tính khả thi và có giá trị tối ưu hữu hạn, giá trị tối ưu của hai bài toán gốc và đối ngẫu bằng nhau. Tuy nhiên, đối với bài toán nguyên, giá trị LP vẫn có thể thấp hơn tối ưu nguyên.

## 9. Ví dụ cụ thể: cận dưới cho bài toán phủ đỉnh

Trong bài toán phủ đỉnh (Vertex Cover), đầu vào là đồ thị vô hướng \(G=(V,E)\). Ta cần chọn tập đỉnh \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\), đồng thời tối thiểu hóa \(|C|\).

Một matching là tập cạnh đôi một không chung đầu mút. Nếu matching có \(k\) cạnh, mọi phủ đỉnh phải chọn ít nhất một đầu mút cho mỗi cạnh. Do các cạnh matching không chung đầu mút, các lựa chọn này phải là các đỉnh khác nhau.

Suy ra:

\[
|C|\ge k
\quad\Longrightarrow\quad
OPT\ge k.
\]

Do đó kích thước của một matching bất kỳ là cận dưới cho kích thước phủ đỉnh tối ưu. Matching cực đại hoặc cực đại theo số cạnh có thể cho cận tốt hơn, nhưng ngay cả một matching chưa tối ưu vẫn là cận dưới hợp lệ.

Nếu dùng một matching cực đại theo nghĩa không thể thêm cạnh nào mà vẫn giữ tính rời nhau, lấy cả hai đầu mút của mỗi cạnh matching sẽ tạo ra một phủ đỉnh có kích thước \(2k\). Thật vậy, nếu còn cạnh có cả hai đầu mút chưa được chọn, cạnh đó có thể được thêm vào matching, mâu thuẫn với tính cực đại.

Ta có:

\[
LB=k,\qquad U=2k.
\]

Vì thế:

\[
LB\le OPT\le U,\qquad
\frac{U}{LB}\le2
\]

khi \(k>0\). Đây là một chứng minh bảo đảm xấp xỉ hệ số 2 cho thuật toán này.

## 10. Tính phần chi phí dư tuyệt đối

Với bài toán tối thiểu hóa, ký hiệu:

- \(U\): chi phí nghiệm khả thi do thuật toán tìm được.
- \(LB\): cận dưới đã chứng minh.
- \(OPT\): chi phí tối ưu chưa biết.

Phần chi phí dư tuyệt đối thực sự:

\[
E_{\text{abs}}=U-OPT.
\]

Ta không tính trực tiếp được nếu chưa biết \(OPT\), nhưng có:

\[
0\le E_{\text{abs}}\le U-LB.
\]

Đại lượng:

\[
\boxed{E_{\text{cert}}=U-LB}
\]

được gọi là khoảng cách chứng nhận hoặc cận trên của sai số tuyệt đối.

Ví dụ:

- Chi phí nghiệm khả thi \(U=84\).
- Cận dưới \(LB=72\).
- Chi phí tối ưu nằm trong đoạn \([72,84]\).
- Chi phí dư thật nằm trong đoạn \([0,12]\).

Ta có thể nói nghiệm có chi phí dư không quá 12, nhưng không thể nói chắc chắn chi phí dư đúng bằng 12.

Nếu \(U=LB\), sai số tuyệt đối bằng 0 và nghiệm khả thi là tối ưu.

## 11. Sai số tương đối và lựa chọn mẫu số

Sai số tương đối thường biểu diễn phần chênh lệch so với một thang đo tham chiếu. Tuy nhiên, có nhiều quy ước mẫu số. Cần ghi rõ quy ước trước khi so sánh.

Với bài toán tối thiểu hóa có \(0<LB\le OPT\le U\), một cận bảo thủ cho sai số tương đối so với tối ưu là:

\[
\frac{U-OPT}{OPT}
\le
\frac{U-LB}{LB}.
\]

Vế phải chỉ dùng các giá trị có thể biết hoặc chứng minh được. Do đó:

\[
\boxed{
\varepsilon_{\text{rel}}
=\frac{U-LB}{LB}
}
\]

là một cận trên cho phần chi phí dư tương đối so với \(OPT\), với điều kiện \(LB>0\).

Một số bộ giải dùng khoảng cách tương đối chuẩn hóa theo cận trên:

\[
g_U=\frac{U-LB}{\max(1,|U|)}
\]

hoặc dùng mẫu số \(|U|\) khi \(U\ne0\). Đây là quy ước đo độ rộng khoảng theo giá trị nghiệm hiện tại; không nên tự động đồng nhất nó với cận trên \((U-OPT)/OPT\). Khi báo cáo, hãy nêu chính xác mẫu số và mục đích của chỉ số.

Nếu \(LB=0\), công thức chia cho \(LB\) không xác định. Khi đó có thể báo cáo sai số tuyệt đối \(U-LB\), hoặc dùng một thang đo dương khác có ý nghĩa và ghi rõ quy ước. Không thêm một hằng số nhỏ vào mẫu số mà không giải thích.

## 12. Tỷ lệ xấp xỉ cho bài toán tối thiểu hóa

Một thuật toán xấp xỉ hệ số \(\rho\ge1\) cho bài toán tối thiểu hóa nếu với mọi đầu vào hợp lệ:

\[
c(S_A)\le\rho\cdot OPT.
\]

Vì \(LB\le OPT\), ta có:

\[
\frac{c(S_A)}{OPT}
\le
\frac{c(S_A)}{LB}.
\]

Do đó, nếu chứng minh được:

\[
\boxed{\frac{U}{LB}\le\rho,}
\]

thì thuật toán có bảo đảm xấp xỉ hệ số \(\rho\).

Đây là cách dùng cận dưới rất phổ biến: nghiệm khả thi cho cận trên \(U\), còn cận dưới cho mẫu số an toàn để chứng minh tỷ lệ.

Ví dụ nếu \(U=90\) và \(LB=60\), ta có \(U/LB=1.5\). Vì vậy:

\[
\frac{U}{OPT}\le1.5.
\]

Ta có thể kết luận nghiệm không đắt hơn 1.5 lần nghiệm tối ưu. Không cần biết \(OPT\) chính xác.

## 13. Tỷ lệ xấp xỉ cho bài toán tối đa hóa

Với bài toán tối đa hóa, gọi \(L\) là giá trị nghiệm khả thi và \(UB\) là cận trên:

\[
L\le OPT\le UB.
\]

Một quy ước thường dùng cho hệ số xấp xỉ \(\rho\ge1\) là:

\[
L\ge\frac{OPT}{\rho},
\]

tương đương:

\[
\frac{OPT}{L}\le\rho
\]

khi \(L>0\).

Vì \(OPT\le UB\), chỉ cần chứng minh:

\[
\boxed{\frac{UB}{L}\le\rho.}
\]

Ví dụ thuật toán tìm được giá trị \(L=40\), trong khi cận trên là \(UB=52\). Khi đó \(OPT/L\le52/40=1.3\), nên nghiệm đạt ít nhất \(1/1.3\) giá trị tối ưu.

Một số tài liệu dùng tỷ số \(L/OPT\) thay cho \(OPT/L\). Hai cách biểu diễn tương đương nhưng phải nêu rõ quy ước để tránh đảo chiều.

## 14. Chuyển khoảng chứng nhận thành phần trăm

Với bài toán tối thiểu hóa và \(LB>0\), nếu \(U=125\), \(LB=100\), thì:

\[
\varepsilon_{\text{rel}}
=\frac{125-100}{100}=0.25=25\%.
\]

Điều này chứng minh phần chi phí dư tương đối của nghiệm không vượt quá 25% so với tối ưu.

Nếu dùng mẫu số \(U\), ta nhận:

\[
g_U=\frac{125-100}{125}=20\%.
\]

Hai con số không mâu thuẫn; chúng đo theo hai mẫu số khác nhau. Chỉ số 20% biểu diễn độ rộng khoảng so với nghiệm hiện tại, còn 25% là cận bảo thủ cho phần chi phí dư so với tối ưu.

Khi lập bảng so sánh các thuật toán, không trộn hai quy ước trong cùng một cột mà không ghi chú.

## 15. Cận dưới lỏng và cận dưới chặt

Một cận dưới \(LB_1\) được gọi là tốt hơn \(LB_2\) cho bài toán tối thiểu hóa trên cùng đầu vào nếu:

\[
LB_1\ge LB_2
\]

và cả hai đều không vượt quá \(OPT\).

Ví dụ:

- Cận A: \(LB_A=50\).
- Cận B: \(LB_B=63\).
- Nghiệm khả thi: \(U=70\).

Cận B chặt hơn, tạo khoảng \([63,70]\) thay vì \([50,70]\). Sai số tuyệt đối được chứng nhận giảm từ 20 xuống 7.

Một cận chặt không nhất thiết dễ tính. Có thể phải giải một bài toán thư giãn tốn kém, tìm matching lớn, giải bài toán đối ngẫu hoặc kết hợp nhiều bất đẳng thức. Khi đánh giá thực tế, cần xét cả chi phí tính cận và lợi ích thu được.

## 16. Kết hợp nhiều cận dưới

Nếu có nhiều cận dưới hợp lệ \(LB_1,LB_2,\ldots,LB_k\) cho cùng một bài toán tối thiểu hóa, ta có thể lấy:

\[
LB=\max_i LB_i.
\]

Giá trị lớn nhất trong các cận vẫn không vượt quá \(OPT\), và thường chặt hơn từng cận riêng.

Ví dụ:

\[
LB_1=42,\quad LB_2=47,\quad LB_3=45.
\]

Ta chọn \(LB=47\).

Với bài toán tối đa hóa, nếu có nhiều cận trên hợp lệ, lấy:

\[
UB=\min_i UB_i.
\]

Đây là phép kết hợp an toàn vì mọi \(UB_i\) đều không nhỏ hơn \(OPT\).

Không được lấy trung bình các cận nếu chưa chứng minh trung bình vẫn giữ được hướng bất đẳng thức cần thiết. Phép max của các cận dưới và min của các cận trên có bảo đảm trực tiếp.

## 17. Cận từ bài toán con

Đôi khi có thể chia bài toán thành các phần. Cách cộng cận cần chú ý sự độc lập hoặc mức độ chồng lấp giữa các phần.

Nếu một nghiệm tối ưu phải trả chi phí riêng biệt ít nhất \(a_i\) cho từng phần \(i\), và các chi phí đó không bị đếm trùng, ta có thể suy ra:

\[
OPT\ge\sum_i a_i.
\]

Nếu mỗi phần có thể dùng chung tài nguyên, cộng trực tiếp có thể đếm một chi phí nhiều lần và tạo cận sai. Khi đó có thể lấy cận lớn nhất:

\[
OPT\ge\max_i a_i,
\]

hoặc cần một lập luận phân bổ tài nguyên để tránh đếm trùng.

Ví dụ, nếu một lịch phải hoàn thành hai nhóm công việc song song, tổng thời lượng của nhóm dài nhất là cận dưới cho thời gian hoàn tất. Nhưng cộng thời lượng hai nhóm có thể sai nếu chúng có thể chạy đồng thời trên các tài nguyên khác nhau.

Nguyên tắc: mỗi đơn vị chi phí được dùng trong chứng minh cận phải được tính theo cách không thể bị một nghiệm khả thi né tránh hoặc đếm trùng.

## 18. Cận dưới trong bài toán nhánh và cận

Branch-and-bound tìm nghiệm tối ưu bằng cách duy trì:

- Một nghiệm khả thi tốt nhất hiện có, gọi là incumbent.
- Các nút biểu diễn những miền nghiệm chưa khám phá.
- Cận dưới cho mỗi nút trong bài toán tối thiểu hóa.

Giả sử incumbent có chi phí \(U\). Một nút có cận dưới \(LB_{\text{node}}\). Mọi nghiệm hoàn chỉnh mở rộng từ nút đó đều có chi phí ít nhất \(LB_{\text{node}}\).

Nếu:

\[
LB_{\text{node}}\ge U,
\]

thì không có nghiệm trong nhánh đó tốt hơn incumbent. Ta có thể cắt nhánh mà không làm mất nghiệm tối ưu tốt hơn.

Đối với bài toán tối đa hóa, dùng cận trên cho nút và incumbent có giá trị \(L\). Nếu cận trên của nút không vượt quá \(L\), có thể cắt nhánh.

Cận không hợp lệ sẽ làm thuật toán có thể loại bỏ nhánh chứa nghiệm tối ưu. Vì vậy tính đúng đắn của chứng minh cận là một phần của tính đúng đắn toàn bộ thuật toán.

## 19. Cận dưới và chứng nhận tối ưu

Với bài toán tối thiểu hóa:

- Một nghiệm khả thi có chi phí \(U\) chứng minh \(OPT\le U\).
- Một cận dưới hợp lệ \(LB\) chứng minh \(LB\le OPT\).

Nếu:

\[
U=LB,
\]

thì:

\[
LB\le OPT\le U=LB
\quad\Longrightarrow\quad
OPT=U.
\]

Nghiệm khả thi đã tìm được là tối ưu.

Đây là một chứng nhận có thể kiểm tra độc lập nếu ta có thể xác minh:

1. Nghiệm được đưa ra thỏa mọi ràng buộc.
2. Giá trị mục tiêu của nghiệm được tính đúng.
3. Cận dưới được tạo từ một lập luận hoặc chứng chỉ hợp lệ.

Trong quy hoạch tuyến tính, nghiệm khả thi của bài toán gốc và nghiệm khả thi đối ngẫu có cùng giá trị mục tiêu là một cách chứng nhận tối ưu. Với bài toán nguyên, cần thêm điều kiện hoặc chứng minh thích hợp vì nghiệm thư giãn có thể phân số.

## 20. Khoảng cách chứng nhận không phải lúc nào cũng là sai số thật

Giả sử khoảng chứng nhận là:

\[
LB=80,\qquad U=100.
\]

Ta chỉ biết:

\[
80\le OPT\le100.
\]

Có thể \(OPT=99\), khi đó sai số thật chỉ là 1. Cũng có thể \(OPT=81\), khi đó sai số thật là 19. Dữ liệu hiện có không phân biệt hai trường hợp.

Vì vậy:

- \(U-LB=20\) là cận trên của sai số tuyệt đối.
- \(U-OPT\) là sai số tuyệt đối thực tế nhưng chưa biết.
- Không được gọi khoảng cách chứng nhận là sai số thực tế trừ khi \(LB=OPT\) hoặc có thông tin bổ sung.

Khi viết báo cáo, dùng cách diễn đạt “chi phí dư được chứng nhận không quá 20” thay vì “thuật toán dư đúng 20”.

## 21. Khoảng cách chứng nhận và chất lượng nghiệm

Hai thuật toán có thể trả về nghiệm có chi phí bằng nhau nhưng đi kèm cận dưới khác nhau.

| Thuật toán | Chi phí nghiệm \(U\) | Cận dưới \(LB\) | Cận sai số tuyệt đối |
|---|---:|---:|---:|
| A | 100 | 70 | 30 |
| B | 100 | 92 | 8 |

Cả hai tìm được nghiệm cùng chi phí. Tuy nhiên, thuật toán B cung cấp bằng chứng mạnh hơn rằng nghiệm gần tối ưu.

Ngược lại, một thuật toán có thể tìm được nghiệm tốt hơn nhưng cận dưới yếu hơn. Khi đó cần xem xét đồng thời cả hai đầu khoảng.

Một báo cáo tốt nên đưa ra:

- Giá trị nghiệm khả thi.
- Cận dưới hoặc cận trên tương ứng.
- Khoảng chứng nhận.
- Chỉ số sai số và mẫu số đã chọn.
- Thời gian tính nghiệm và thời gian tính cận.

## 22. Cận dưới và integrality gap

Trong bài toán nguyên, thư giãn tuyến tính thường tạo ra giá trị \(OPT_{LP}\) làm cận dưới cho bài toán tối thiểu hóa nguyên \(OPT_{IP}\):

\[
OPT_{LP}\le OPT_{IP}.
\]

Tỷ lệ:

\[
\frac{OPT_{IP}}{OPT_{LP}}
\]

khi mẫu số dương, đo mức chênh lệch do thư giãn cho phép nghiệm phân số. Trên một lớp đầu vào, cận lớn nhất của tỷ lệ này thường được gọi là integrality gap của thư giãn.

Cần phân biệt:

- **Khoảng cách chứng nhận của một lần chạy:** chênh lệch giữa nghiệm khả thi hiện tại và cận.
- **Integrality gap của thư giãn:** chênh lệch giữa tối ưu nguyên và tối ưu thư giãn, xét trên một đầu vào hoặc trường hợp xấu nhất của lớp đầu vào.

Một thư giãn có integrality gap nhỏ thường hữu ích cho thiết kế thuật toán xấp xỉ. Nhưng nếu gap lớn, chỉ biết nghiệm LP chưa đủ để bảo đảm nghiệm nguyên gần tối ưu.

## 23. Từ cận dưới đến thuật toán xấp xỉ

Một chứng minh xấp xỉ thường có cấu trúc:

1. Xây dựng nghiệm khả thi \(S_A\).
2. Đánh giá chi phí \(U=c(S_A)\).
3. Chứng minh cận dưới \(LB\le OPT\).
4. Chứng minh quan hệ \(U\le\rho LB\).
5. Suy ra:

\[
U\le\rho LB\le\rho OPT.
\]

Do đó:

\[
\boxed{c(S_A)\le\rho OPT.}
\]

Điều kiện then chốt là cận dưới phải hợp lệ cho mọi đầu vào trong phạm vi định lý, và nghiệm \(S_A\) phải khả thi. Nếu một trong hai điều kiện thiếu, kết luận tỷ lệ xấp xỉ không được bảo đảm.

## 24. Ví dụ: cây khung nhỏ nhất làm cận dưới cho chu trình người bán hàng

Xét bài toán người bán hàng đối xứng trên đồ thị đầy đủ có trọng số không âm thỏa bất đẳng thức tam giác. Ta cần tìm chu trình đi qua mỗi thành phố đúng một lần và quay lại điểm xuất phát với tổng chi phí nhỏ nhất.

Một chu trình Hamilton khi bỏ đi một cạnh sẽ tạo thành cây khung. Vì cây khung nhỏ nhất (MST) có chi phí không lớn hơn bất kỳ cây khung nào:

\[
MST\le OPT_{TSP}.
\]

Do đó chi phí MST là cận dưới cho chu trình tối ưu.

Thuật toán double-tree:

1. Tìm MST.
2. Nhân đôi mỗi cạnh của MST để có một đồ thị liên thông Euler.
3. Tìm một chu trình Euler.
4. Bỏ qua các lần ghé thăm thành phố đã gặp, dùng bất đẳng thức tam giác để nối tắt.

Chi phí chu trình Euler trước khi nối tắt là \(2MST\). Nối tắt không làm tăng chi phí do bất đẳng thức tam giác. Vì vậy:

\[
U\le2MST\le2OPT_{TSP}.
\]

Thuật toán là một xấp xỉ hệ số 2.

Nếu MST có chi phí 100 và chu trình thuật toán tìm được có chi phí 170, ta có:

\[
100\le OPT_{TSP}\le170.
\]

Chi phí dư tuyệt đối không quá 70, và tỷ lệ chi phí của nghiệm so với tối ưu không quá \(170/100=1.7\). Bảo đảm lý thuyết tổng quát vẫn là hệ số 2; cận trên cụ thể trên đầu vào này cho thấy chứng nhận mạnh hơn.

## 25. Cận dưới từ đếm và cấu trúc

Không phải lúc nào cũng cần giải một bài toán thư giãn. Nhiều cận dưới xuất phát từ việc mọi nghiệm phải đáp ứng một yêu cầu tối thiểu.

Ví dụ:

- Một phủ đỉnh phải chạm mọi cạnh trong một matching.
- Một lịch phải xử lý toàn bộ công việc trên một máy; tổng thời lượng công việc là cận dưới cho makespan.
- Một đường đi phải đi qua các vùng cách nhau ít nhất một tổng khoảng cách xác định.
- Một nghiệm phải chọn đủ đối tượng để đáp ứng tổng nhu cầu.

Với bài toán lập lịch trên một máy, nếu các công việc có thời lượng \(p_1,\ldots,p_n\) và không thể xử lý đồng thời trên cùng máy, thời gian hoàn tất tối thiểu thỏa:

\[
C_{\max}\ge\sum_{i=1}^{n}p_i.
\]

Nếu có \(m\) máy giống nhau, một cận khác là:

\[
C_{\max}\ge\frac{\sum_i p_i}{m}.
\]

Ngoài ra, thời gian hoàn tất không thể nhỏ hơn thời lượng của công việc dài nhất:

\[
C_{\max}\ge\max_i p_i.
\]

Kết hợp:

\[
LB=\max\left(
\frac{\sum_i p_i}{m},
\max_i p_i
\right).
\]

Đây là cận dưới hợp lệ cho makespan. Nếu một lịch khả thi có thời gian \(U\), ta có thể chứng nhận phần thời gian dư không quá \(U-LB\).

## 26. Cận dưới từ bất đẳng thức và phân bổ tài nguyên

Một kỹ thuật phổ biến là giả sử nghiệm có chi phí nhỏ hơn một giá trị rồi chứng minh điều đó không thể đáp ứng tất cả ràng buộc.

Ví dụ, nếu một hệ thống phải truyền tổng cộng \(D\) đơn vị dữ liệu qua một liên kết có tốc độ tối đa \(R\), thời gian hoàn tất ít nhất:

\[
T\ge\frac{D}{R}.
\]

Nếu còn độ trễ cố định \(d\) phải trả ít nhất một lần, ta có:

\[
T\ge d+\frac{D}{R}
\]

trong mô hình mà độ trễ và truyền dữ liệu diễn ra tuần tự như giả thiết.

Với nhiều liên kết hoặc truyền song song, cần xác định nút thắt cổ chai, luồng dữ liệu và khả năng chồng lấp. Không thể cộng các độ trễ độc lập nếu hệ thống có thể thực hiện đồng thời.

Một cận dưới tốt thường đến từ việc xác định tài nguyên bắt buộc: tổng công việc, dung lượng, số lần chọn, đường đi bắt buộc hoặc nút thắt nhỏ nhất.

## 27. Cận dưới ngẫu nhiên và độ tin cậy

Trong một số bài toán, đầu vào hoặc thuật toán có yếu tố ngẫu nhiên. Cận dưới có thể áp dụng:

- Cho mọi đầu vào.
- Theo kỳ vọng trên một phân phối.
- Với xác suất ít nhất \(1-\delta\).

Không được chuyển một cận kỳ vọng thành bảo đảm cho từng lần chạy. Nếu chỉ chứng minh:

\[
\mathbb E[LB]\le OPT
\]

thì cần kiểm tra chính xác mô hình và ý nghĩa của kỳ vọng trước khi dùng nó để tạo khoảng chứng nhận cho một lần chạy cụ thể.

Một chứng nhận cho từng đầu vào thường cần một giá trị cận được tính và xác minh trên chính đầu vào đó. Nếu cận chỉ có xác suất đúng, báo cáo phải nêu xác suất thất bại và điều kiện của định lý.

## 28. Sai số cộng và sai số nhân

Hai dạng bảo đảm thường dùng:

**Sai số cộng:**

\[
c(S_A)\le OPT+\alpha
\]

cho bài toán tối thiểu hóa, với \(\alpha\ge0\).

**Sai số nhân:**

\[
c(S_A)\le(1+\varepsilon)OPT
\]

với \(\varepsilon\ge0\).

Sai số cộng phù hợp khi đơn vị chi phí có ý nghĩa trực tiếp và không thay đổi quá lớn giữa các đầu vào. Sai số nhân phù hợp khi quy mô giá trị tối ưu thay đổi theo đầu vào.

Từ cận dưới \(LB\), ta có:

\[
c(S_A)-OPT\le U-LB.
\]

Nếu \(LB>0\), cũng có:

\[
\frac{c(S_A)}{OPT}
\le\frac{U}{LB}.
\]

Như vậy cùng một khoảng chứng nhận có thể tạo ra cả bảo đảm cộng và nhân.

## 29. Khi giá trị tối ưu bằng 0 hoặc có thể âm

Các tỷ lệ xấp xỉ cần thận trọng khi \(OPT=0\), \(LB=0\), hoặc mục tiêu có thể âm.

Nếu \(OPT=0\), tỷ lệ \(U/OPT\) không xác định. Khi đó sai số cộng có thể là đại lượng phù hợp hơn:

\[
U-OPT=U.
\]

Nếu giá trị mục tiêu có thể âm, bất đẳng thức tỷ lệ có thể không giữ ý nghĩa thông thường. Ví dụ, chia hai số âm có thể đảo trực giác về “gần tối ưu”. Cần chuyển đổi mục tiêu bằng một phép biến đổi hợp lệ, hoặc dùng khoảng cách cộng và chuẩn hóa theo một thang đo dương được xác định trước.

Một báo cáo không nên đưa ra tỷ lệ khi mẫu số bằng 0 hoặc khi dấu của mục tiêu làm tỷ lệ mất ý nghĩa.

## 30. Tính chi phí để có cận cũng là một phần của thuật toán

Một cận rất chặt nhưng tốn nhiều thời gian để tính có thể không hữu ích trong môi trường có ngân sách hạn chế.

Khi so sánh phương pháp, cần ghi:

- Thời gian tạo nghiệm khả thi.
- Thời gian tính từng cận.
- Bộ nhớ cần cho bài toán thư giãn hoặc đối ngẫu.
- Chi phí cập nhật cận trong branch-and-bound.
- Số nút được cắt nhờ cận.
- Độ rộng khoảng chứng nhận theo thời gian.

Một thuật toán có thể tìm nghiệm nhanh nhưng cận yếu; thuật toán khác tìm nghiệm chậm hơn nhưng cận rất chặt. Tùy mục tiêu, ta có thể dừng khi khoảng chứng nhận đủ nhỏ thay vì tiếp tục tìm tối ưu chính xác.

## 31. Dừng sớm theo ngưỡng sai số

Giả sử bài toán tối thiểu hóa có cận \(LB\) và nghiệm khả thi \(U\). Nếu yêu cầu sai số cộng không vượt quá \(\alpha\), ta có thể dừng khi:

\[
U-LB\le\alpha.
\]

Nếu yêu cầu sai số tương đối không vượt quá \(\varepsilon\) và \(LB>0\), dừng khi:

\[
\frac{U-LB}{LB}\le\varepsilon.
\]

Đây là điều kiện dừng có chứng nhận. Khi nó thỏa mãn, mọi giá trị tối ưu còn khả dĩ trong khoảng đều bảo đảm sai số không vượt ngưỡng đã đặt.

Ví dụ:

- \(LB=950\).
- \(U=970\).
- Ngưỡng sai số cộng là 25.

Vì \(970-950=20\le25\), có thể dừng và báo rằng phần chi phí dư không quá 20.

Nếu chỉ dừng sau 10 phút mà không có cận hợp lệ, ta chỉ có một nghiệm tìm được trong 10 phút, chưa có chứng nhận sai số.

## 32. Quy trình thực hành xây dựng khoảng chứng nhận

Với một bài toán tối thiểu hóa, thực hiện theo thứ tự:

1. Viết rõ tập nghiệm khả thi và hàm mục tiêu.
2. Chạy thuật toán để tìm một nghiệm khả thi.
3. Kiểm tra mọi ràng buộc của nghiệm.
4. Tính chính xác chi phí \(U\).
5. Chọn một phương pháp tạo cận dưới.
6. Chứng minh cận \(LB\le OPT\).
7. Kiểm tra \(LB\le U\); nếu không, có lỗi trong nghiệm, cận hoặc cách tính.
8. Tính khoảng \([LB,U]\).
9. Tính sai số cộng \(U-LB\).
10. Nếu \(LB>0\), tính cận sai số tương đối \((U-LB)/LB\).
11. Nếu cần, tính hệ số xấp xỉ \(U/LB\).
12. Ghi thời gian và bộ nhớ để tạo nghiệm lẫn cận.

Với bài toán tối đa hóa, đổi vai trò thành nghiệm khả thi \(L\), cận trên \(UB\), khoảng \([L,UB]\), sai số cộng \(UB-L\), và hệ số \(UB/L\) khi \(L>0\).

## 33. Kiểm tra tính nhất quán của số liệu

Với bài toán tối thiểu hóa, phải có:

\[
LB\le OPT\le U.
\]

Nếu báo cáo \(LB>U\), ít nhất một thành phần không hợp lệ:

- Nghiệm không khả thi.
- Hàm mục tiêu được tính sai.
- Cận dưới không đúng.
- Hai giá trị đang dùng hai phiên bản khác nhau của bài toán.
- Đơn vị hoặc hệ số quy đổi không nhất quán.

Với bài toán tối đa hóa, phải có:

\[
L\le OPT\le UB.
\]

Nếu \(L>UB\), cũng cần kiểm tra lại toàn bộ chứng cứ.

Không được tự sắp xếp lại hai số để làm cho khoảng trông hợp lệ. Hướng bất đẳng thức là một phần của chứng minh.

## 34. Mẫu báo cáo kết quả

Một báo cáo gọn nhưng có thể kiểm tra nên có dạng:

~~~text
Loại bài toán: Tối thiểu hóa
Nghiệm khả thi: S_A
Chi phí nghiệm U: 125
Cận dưới LB: 100
Nguồn cận: giá trị đối ngẫu khả thi
Khoảng chứa OPT: [100, 125]
Cận sai số tuyệt đối: 25
Cận sai số tương đối so với OPT: 25%
Cận tỷ lệ nghiệm / OPT: 1.25
Thời gian tìm nghiệm: ...
Thời gian tính cận: ...
~~~

Trong mẫu trên, cận sai số tương đối 25% được tính bằng \((U-LB)/LB\), và chỉ hợp lệ khi \(LB>0\). Nếu dùng một quy ước chuẩn hóa khác, phải ghi công thức tương ứng.

## 35. Những lỗi thường gặp

- **Nhầm cận dưới với nghiệm tốt nhất đã biết:** cận dưới phải được chứng minh không vượt quá tối ưu, còn nghiệm khả thi cho cận trên trong bài toán tối thiểu hóa.
- **Đảo chiều bất đẳng thức:** bài toán tối đa hóa và tối thiểu hóa dùng hướng cận khác nhau.
- **Gọi khoảng cách chứng nhận là sai số thật:** \(U-LB\) chỉ chặn trên sai số, trừ khi cận dưới bằng tối ưu.
- **Dùng cận thực nghiệm như cận toán học:** dữ liệu quan sát không chứng minh bất đẳng thức cho mọi nghiệm.
- **Dùng mẫu số sai khi tính sai số tương đối:** cần nêu rõ đang chuẩn hóa theo \(LB\), \(U\), hay một đại lượng khác.
- **Chia cho cận dưới bằng 0:** tỷ lệ không xác định; hãy dùng sai số cộng hoặc thang đo khác có giải thích.
- **Cộng cận của các bài toán con có phần chi phí chồng lấp:** điều này có thể đếm trùng tài nguyên và làm cận sai.
- **Làm tròn trước khi so sánh cận:** sai số số học có thể khiến kết luận cắt nhánh hoặc tối ưu bị sai; cần dùng độ chính xác và dung sai có kiểm soát.
- **Quên chi phí tính cận:** cận tốt hơn nhưng quá tốn kém có thể làm tổng thời gian kém hơn.
- **Nhầm integrality gap với khoảng cách của một lần chạy:** một bên nói về thư giãn, bên kia nói về khoảng nghiệm và cận hiện tại.
- **Dùng bảo đảm xác suất như bảo đảm tuyệt đối:** phải nêu xác suất, phân phối và điều kiện áp dụng.
- **Bỏ qua tính khả thi của nghiệm:** một giá trị mục tiêu thấp không phải cận trên nếu nghiệm vi phạm ràng buộc.

## 36. Tự kiểm tra

**Câu 1.** Với bài toán tối thiểu hóa, một nghiệm khả thi có chi phí \(U\) tạo ra cận nào cho \(OPT\)?

**Đáp án:** \(OPT\le U\), vì tối ưu không thể tệ hơn một nghiệm khả thi.

**Câu 2.** Nếu có cận dưới \(LB\le OPT\), phần chi phí dư của nghiệm chi phí \(U\) được chặn như thế nào?

**Đáp án:** \(0\le U-OPT\le U-LB\). Khoảng cách \(U-LB\) là cận trên của sai số tuyệt đối.

**Câu 3.** Vì sao thư giãn LP cho cận dưới trong bài toán tối thiểu hóa nguyên?

**Đáp án:** Thư giãn mở rộng tập nghiệm bằng cách cho phép thêm nghiệm phân số. Tối thiểu hóa trên tập lớn hơn có giá trị không lớn hơn tối ưu nguyên.

**Câu 4.** Với phủ đỉnh, vì sao kích thước matching là cận dưới?

**Đáp án:** Mỗi cạnh trong matching cần ít nhất một đầu mút được chọn, và các cạnh không chung đầu mút nên cần các đỉnh khác nhau.

**Câu 5.** Nếu \(U=90\), \(LB=60\), hệ số xấp xỉ tối thiểu hóa được chứng nhận là bao nhiêu?

**Đáp án:** \(U/LB=1.5\), do đó \(U/OPT\le1.5\).

**Câu 6.** Khi nào khoảng chứng nhận chứng minh nghiệm tối ưu?

**Đáp án:** Khi cận dưới và chi phí nghiệm khả thi bằng nhau, \(LB=U\).

**Câu 7.** Có thể cộng cận của nhiều bài toán con trong mọi trường hợp không?

**Đáp án:** Không. Cần chứng minh các phần chi phí độc lập hoặc không bị đếm trùng; nếu có tài nguyên dùng chung, phép cộng có thể không hợp lệ.

**Câu 8.** Nếu \(LB=0\), có nên dùng \((U-LB)/LB\) làm sai số tương đối không?

**Đáp án:** Không, vì mẫu số bằng 0. Hãy báo sai số tuyệt đối hoặc dùng một thang đo dương khác với quy ước được nêu rõ.

## Kết luận

Cận dưới của giá trị tối ưu cho phép đánh giá nghiệm xấp xỉ ngay cả khi chưa biết nghiệm tối ưu. Với bài toán tối thiểu hóa, nghiệm khả thi tạo cận trên \(U\), cận dưới hợp lệ tạo khoảng \([LB,U]\), và \(U-LB\) chặn trên phần chi phí dư tuyệt đối. Khi \(LB>0\), tỷ lệ \(U/LB\) chứng minh được hệ số xấp xỉ; với bài toán tối đa hóa, dùng nghiệm khả thi làm cận dưới và một cận trên để tạo khoảng tương ứng. Thư giãn, đối ngẫu, matching, đếm tài nguyên và bất đẳng thức cấu trúc là những cách dựng cận thường gặp. Một cận chỉ có giá trị khi được chứng minh, có thể kiểm tra và áp dụng đúng mô hình. Báo cáo tốt cần nêu cả nghiệm, cận, công thức sai số, chi phí tính cận và phạm vi bảo đảm.
