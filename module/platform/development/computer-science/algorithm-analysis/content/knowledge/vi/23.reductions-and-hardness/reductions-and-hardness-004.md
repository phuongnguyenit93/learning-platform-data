# Cách quy dẫn đa thức khác với quy dẫn bảo toàn cận thời gian chặt

Quy dẫn là công cụ chuyển một bài toán thành bài toán khác để so sánh độ khó. Một quy dẫn đa thức cho biết lời giải đa thức của bài toán đích có thể được dùng để giải bài toán nguồn trong thời gian đa thức. Điều đó đủ để truyền tính dễ giải hoặc độ khó NP-hard, nhưng thường không đủ để giữ nguyên số mũ thời gian.

Trong phân tích thuật toán, khác biệt này rất quan trọng. Nếu bài toán nguồn có kích thước \(n\), phép biến đổi tạo ra bài toán đích có kích thước \(n^c\), và thuật toán đích chạy trong \(m^d\), thuật toán thu được cho bài toán nguồn có thể tốn \(n^{cd}\), cộng với chi phí dựng instance. Một kết quả đa thức vẫn được bảo toàn, nhưng cận thời gian chặt có thể thay đổi đáng kể.

**Quy dẫn bảo toàn cận thời gian chặt** (time-preserving reduction), thường được nghiên cứu trong phân tích độ phức tạp mịn (fine-grained complexity), kiểm soát cả thời gian thực hiện phép quy dẫn lẫn kích thước instance đầu ra. Mục tiêu là bảo đảm rằng một cải thiện số mũ đáng kể cho bài toán đích sẽ kéo theo một cải thiện tương ứng cho bài toán nguồn, từ đó tạo ra mâu thuẫn với một giả thuyết cận dưới đã nêu.

Bài học này trình bày hướng quy dẫn, công thức truyền thời gian, cách số mũ bị biến đổi, một ví dụ quy dẫn đa thức kinh điển và các điều kiện cần khi dùng quy dẫn để chứng minh cận dưới thời gian.

Sau bài học, người học có thể:

- Phát biểu một quy dẫn đa thức dạng many-one và xác định đúng chiều quy dẫn.
- Giải thích vì sao quy dẫn đa thức bảo toàn tính giải được trong thời gian đa thức nhưng không tự động bảo toàn số mũ.
- Tính thời gian của thuật toán nguồn khi dùng một thuật toán cho bài toán đích.
- Phân tích ảnh hưởng của chi phí biến đổi và kích thước instance đầu ra.
- Nêu điều kiện để một quy dẫn bảo toàn một cận thời gian hoặc một ngưỡng số mũ.
- Phân biệt chứng minh NP-hard với chứng minh cận dưới fine-grained.
- Tránh suy luận cận dưới mạnh hơn mức mà phép quy dẫn thực sự hỗ trợ.

## 1. Quy dẫn đa thức là gì?

Xét hai bài toán quyết định \(A\) và \(B\). Một quy dẫn đa thức many-one từ \(A\) sang \(B\), ký hiệu:

\[
A\le_p B,
\]

là một phép biến đổi \(f\) thỏa mãn hai điều kiện:

1. Có thể tính \(f(x)\) trong thời gian đa thức theo độ dài đầu vào \(x\).
2. Kết quả bảo toàn câu trả lời:

\[
x\in A\iff f(x)\in B.
\]

Đầu vào \(x\) là instance của bài toán nguồn \(A\); \(f(x)\) là instance của bài toán đích \(B\). Nếu có thuật toán giải \(B\), ta có thể giải \(A\) bằng cách biến đổi đầu vào rồi gọi thuật toán đó.

Hướng quy dẫn rất quan trọng:

\[
A\le_p B
\]

có nghĩa \(B\) ít nhất khó bằng \(A\) theo khả năng giải trong thời gian đa thức. Nếu \(B\) có thuật toán đa thức thì \(A\) cũng có thuật toán đa thức. Nếu \(A\) là NP-hard thì \(B\) cũng NP-hard, với các điều kiện định nghĩa chuẩn tương ứng.

Chiều suy luận không tự động đảo ngược. Từ \(A\le_p B\) và việc \(A\) dễ giải không thể kết luận \(B\) dễ giải; phép biến đổi có thể đưa một bài toán dễ vào một bài toán đích khó hơn.

## 2. Công thức truyền thời gian qua quy dẫn

Gọi:

- \(n=|x|\): độ dài đầu vào của bài toán nguồn \(A\).
- \(R(n)\): thời gian tính phép biến đổi \(f\), bao gồm cả việc ghi ra instance đích.
- \(m(n)=|f(x)|\): kích thước instance đích.
- \(T_B(m)\): thời gian của thuật toán giải \(B\).
- \(Q(n,m)\): chi phí hậu xử lý nếu cần chuyển câu trả lời của \(B\) thành câu trả lời của \(A\).

Khi đó thuật toán giải \(A\) có thời gian:

\[
T_A(n)\le R(n)+T_B(m(n))+Q(n,m(n)).
\]

Với many-one reduction cho bài toán quyết định, hậu xử lý thường chỉ là đọc câu trả lời yes/no nên có thể gộp vào chi phí đa thức nhỏ; tuy vậy, trong phân tích thời gian chặt, không nên bỏ qua nếu nó đáng kể.

Giả sử có các cận:

\[
R(n)=O(n^r),\qquad m(n)=O(n^c)
\]

và:

\[
T_B(m)=O(m^d).
\]

Thay vào công thức:

\[
\begin{aligned}
T_A(n)
&=O(n^r)+O((n^c)^d)+Q(n,m(n))\\
&=O(n^r+n^{cd})+Q(n,m(n)).
\end{aligned}
\]

Nếu hậu xử lý không lớn hơn hai thành phần trên, ta có:

\[
\boxed{T_A(n)=O(n^{\max(r,cd)}).}
\]

Vì \(r,c,d\) là hằng số, thời gian thu được vẫn là đa thức. Tuy nhiên, số mũ \(d\) của thuật toán đích đã bị nhân với hệ số phình kích thước \(c\), và chi phí dựng instance có thể trở thành thành phần chi phối.

Đây là điều một quy dẫn đa thức bảo đảm: tính đa thức được truyền qua. Nó không hứa rằng \(T_A(n)\) và \(T_B(n)\) có cùng số mũ.

## 3. Ví dụ về sự thay đổi số mũ

Giả sử phép quy dẫn từ \(A\) sang \(B\):

- Mất \(O(n^2)\) thời gian để tạo instance.
- Tạo instance \(B\) có kích thước \(m=O(n^3)\).

Nếu thuật toán cho \(B\) chạy trong \(O(m^2)\), thời gian giải \(A\) bằng cách quy dẫn là:

\[
\begin{aligned}
T_A(n)
&=O(n^2)+O((n^3)^2)\\
&=O(n^6).
\end{aligned}
\]

Thuật toán nguồn vẫn chạy trong thời gian đa thức, nhưng cận thu được là bậc sáu, không phải bậc hai.

Nếu sau đó có một cải thiện cho \(B\) từ \(O(m^2)\) xuống \(O(m^{1.8})\), thuật toán nguồn thu được là:

\[
T_A(n)=O(n^2+n^{5.4})=O(n^{5.4}).
\]

Cải thiện ở bài toán đích có truyền sang bài toán nguồn, nhưng mức cải thiện số mũ bị biến đổi bởi hệ số phình kích thước và có thể bị giới hạn bởi chi phí quy dẫn.

Ví dụ tổng quát này cho thấy vì sao chỉ ghi “quy dẫn đa thức” là chưa đủ khi mục tiêu là so sánh các cận như \(n^2\), \(n^{1.9}\) hoặc \(n^{1.5}\).

## 4. Ví dụ quy dẫn đa thức: 3SAT sang CLIQUE

Xét công thức 3CNF có \(q\) mệnh đề, mỗi mệnh đề chứa ba literal. Ta xây dựng đồ thị \(G\):

- Tạo một đỉnh cho mỗi lần xuất hiện literal trong mỗi mệnh đề, tổng cộng \(3q\) đỉnh.
- Chỉ nối hai đỉnh nếu chúng thuộc hai mệnh đề khác nhau và hai literal không mâu thuẫn nhau.
- Hỏi đồ thị có clique kích thước \(q\) hay không.

Nếu công thức thỏa được, ta chọn một literal đúng trong mỗi mệnh đề. Các literal được chọn không thể chứa một cặp mâu thuẫn, nên các đỉnh tương ứng đôi một kề nhau và tạo thành clique kích thước \(q\).

Ngược lại, một clique kích thước \(q\) phải chứa đúng một đỉnh từ mỗi mệnh đề, vì các đỉnh trong cùng mệnh đề không được nối với nhau. Các literal được chọn không mâu thuẫn, nên có thể gán giá trị biến để làm chúng cùng đúng. Khi đó mọi mệnh đề đều đúng và công thức 3SAT thỏa được.

Do đó:

\[
\varphi\in 3SAT
\iff
(G,q)\in CLIQUE.
\]

Đồ thị có \(V=3q\) đỉnh và tối đa \(O(q^2)\) cạnh. Có thể dựng đồ thị trong thời gian \(O(q^2)\) bằng cách kiểm tra các cặp literal thuộc các mệnh đề khác nhau. Đây là một quy dẫn đa thức.

Nếu CLIQUE có thuật toán thời gian đa thức theo kích thước biểu diễn đồ thị, ta thu được thuật toán đa thức cho 3SAT. Điều này là đủ cho lập luận NP-hardness: vì 3SAT là NP-hard, CLIQUE cũng NP-hard.

Tuy nhiên, phép quy dẫn này không tự động cho ta một quan hệ số mũ thời gian chặt giữa mọi thuật toán 3SAT và CLIQUE. Ta phải tính rõ chi phí dựng cạnh, số đỉnh, số cạnh và mô hình kích thước mà thuật toán CLIQUE sử dụng. Một thuật toán tính theo \(V\) có thể có biểu thức thời gian khác thuật toán tính theo \(V+E\).

## 5. Quy dẫn bảo toàn cận thời gian chặt cần kiểm soát điều gì?

Để truyền một cận dưới thời gian cụ thể, cần phân tích ít nhất ba thành phần.

**Chi phí quy dẫn.** Thời gian xây dựng instance đích phải thấp hơn ngưỡng thời gian mà ta đang muốn chứng minh. Nếu giả thuyết nguồn loại trừ \(O(n^{a-\varepsilon})\), nhưng phép quy dẫn đã tốn \(O(n^{a})\), thì ngay cả thuật toán đích chạy rất nhanh cũng không tạo ra mâu thuẫn.

**Kích thước đầu ra.** Nếu instance đích có kích thước \(m=n^c\), thuật toán \(O(m^d)\) trở thành \(O(n^{cd})\) khi chạy trên instance đó. Muốn bảo toàn số mũ, thường cần \(m=n^{1+o(1)}\), hoặc ít nhất phải biết chính xác hệ số phình \(c\) để tính ngưỡng mới.

**Cấu trúc và số lượng instance.** Nếu phép quy dẫn tạo nhiều instance đích, cần tính tổng kích thước và tổng thời gian giải tất cả instance. Không thể chỉ lấy kích thước của một instance nhỏ nhất rồi bỏ qua số lượng lời gọi.

Một quy dẫn fine-grained thường được thiết kế sao cho chi phí biến đổi không chi phối cận đang xét và kích thước đích chỉ tăng rất ít so với kích thước nguồn. Cụm từ “time-preserving” được dùng theo các quy ước khác nhau trong tài liệu; vì vậy, một chứng minh phải nêu rõ định lượng về thời gian quy dẫn, kích thước đầu ra và loại thuật toán đích mà nó loại trừ.

## 6. Suy ra cận dưới bằng số mũ

Giả sử có một giả thuyết fine-grained về bài toán nguồn \(A\):

\[
A\text{ không có thuật toán }O(n^{a-\varepsilon})
\]

với mọi hằng số \(\varepsilon>0\) thích hợp.

Giả sử quy dẫn \(A\) sang \(B\) có:

\[
R(n)=O(n^{r+o(1)}),\qquad
m(n)=O(n^{c+o(1)}).
\]

Nếu \(B\) có thuật toán:

\[
T_B(m)=O(m^{b+o(1)}),
\]

thì thuật toán nguồn thu được có thời gian:

\[
T_A(n)
=
O\left(n^{r+o(1)}+n^{cb+o(1)}\right).
\]

Nếu cả hai số mũ \(r\) và \(cb\) đều nhỏ hơn \(a\), ta có một thuật toán cho \(A\) nhanh hơn mức giả thuyết cho phép. Vì vậy phải có:

\[
\boxed{\max(r,cb)\ge a}
\]

ở mức số mũ tiệm cận, nếu giả thuyết nguồn đúng.

Khi \(r<a\), điều kiện này buộc:

\[
b\ge\frac ac.
\]

Đây là công thức tổng quát cho thấy chi phí quy dẫn và mức phình kích thước cùng quyết định cận dưới truyền sang bài toán đích.

### Ví dụ bảo toàn ngưỡng gần như tuyến tính

Giả sử một bài toán nguồn được tin là không có thuật toán \(O(n^{2-\varepsilon})\) với mọi \(\varepsilon>0\). Ta có quy dẫn sang \(B\) với:

\[
R(n)=O(n^{1.5}),\qquad m(n)=O(n).
\]

Nếu \(B\) có thuật toán \(O(m^{2-\delta})\) với một \(\delta>0\), ta giải được nguồn trong:

\[
T_A(n)=O(n^{1.5}+n^{2-\delta}).
\]

Đặt \(\eta=\min(0.5,\delta)>0\), suy ra:

\[
T_A(n)=O(n^{2-\eta}),
\]

mâu thuẫn với giả thuyết nguồn. Do đó, dưới giả thuyết ấy, \(B\) không thể có thuật toán \(O(m^{2-\delta})\) cho bất kỳ \(\delta>0\) tương ứng.

Ở đây quy dẫn có đầu ra tuyến tính và chi phí thấp hơn bậc hai, nên một cải thiện số mũ dưới hai cho \(B\) sẽ truyền thành cải thiện dưới hai cho \(A\).

### Ví dụ có phình kích thước

Giữ giả thuyết nguồn không có thuật toán \(O(n^{2-\varepsilon})\), nhưng lần này quy dẫn có:

\[
R(n)=O(n),\qquad m(n)=O(n^2).
\]

Nếu \(B\) chạy trong \(O(m^b)\), thuật toán nguồn chạy trong:

\[
O(n+n^{2b}).
\]

Để tránh mâu thuẫn với giả thuyết nguồn, phải có \(2b\ge2\), tức \(b\ge1\). Cận được truyền sang \(B\) là ngưỡng số mũ 1 theo kích thước \(m\), không phải ngưỡng 2. Phình kích thước làm thay đổi số mũ mà ta có thể kết luận.

## 7. Khi chi phí quy dẫn phá hỏng lập luận

Giả sử đầu ra của phép quy dẫn chỉ có kích thước tuyến tính:

\[
m(n)=O(n),
\]

nhưng việc dựng nó mất:

\[
R(n)=O(n^2).
\]

Ngay cả khi bài toán đích có thuật toán \(O(m)\), tổng thời gian giải bài toán nguồn vẫn là:

\[
T_A(n)=O(n^2)+O(n)=O(n^2).
\]

Nếu giả thuyết nguồn chỉ loại trừ thuật toán \(O(n^{2-\varepsilon})\), phép quy dẫn này không chứng minh được rằng \(B\) không có thuật toán tuyến tính. Thành phần dựng instance đã chiếm hết ngân sách bậc hai.

Điều này cũng giải thích vì sao không thể chỉ kiểm tra kích thước đầu ra. Một quy dẫn có output nhỏ vẫn có thể không bảo toàn thời gian nếu tính toán để tạo output quá đắt.

## 8. Quy dẫn many-one và quy dẫn gọi oracle

Quy dẫn many-one tạo một instance đích \(f(x)\), rồi dùng một câu trả lời của \(B\) để quyết định \(A\).

Một quy dẫn gọi oracle (Turing reduction) có thể gọi thuật toán \(B\) nhiều lần, và các truy vấn sau có thể phụ thuộc vào câu trả lời trước. Khi phân tích thời gian, phải cộng:

\[
T_A(n)
\le R(n)+
\sum_{i=1}^{k(n)}T_B(m_i(n))
+Q(n),
\]

trong đó \(k(n)\) là số lần gọi oracle, \(m_i(n)\) là kích thước truy vấn thứ \(i\), còn \(Q(n)\) là chi phí điều phối và hậu xử lý.

Nếu có \(n\) truy vấn, mỗi truy vấn kích thước \(n\), và mỗi lần gọi tốn \(n^d\), tổng chi phí oracle có thể lên đến \(n^{d+1}\). Vì vậy, số lượng truy vấn cũng là một dạng phình chi phí cần được kiểm soát.

Khi một tài liệu nói “quy dẫn bảo toàn thời gian”, hãy kiểm tra nó đang nói về many-one, oracle hay một dạng quy dẫn khác; các định nghĩa có thể cho phép số lượng instance và cách sử dụng lời giải đích khác nhau.

## 9. Kích thước đầu vào phải được đo nhất quán

Cận thời gian chỉ có ý nghĩa khi kích thước đầu vào được định nghĩa rõ.

- Với đồ thị, có thể dùng \(V\), \(E\), hoặc \(V+E\). Một thuật toán \(O(V^3)\) không đồng nhất với \(O((V+E)^3)\) trên mọi biểu diễn.
- Với số nguyên lớn, kích thước là số bit biểu diễn, không phải giá trị số học. Số \(N\) cần \(\Theta(\log N)\) bit.
- Với công thức logic, có thể dùng số biến, số mệnh đề hoặc tổng độ dài mã hóa. Phải ghi rõ biến nào được dùng trong giả thuyết.
- Với dữ liệu có trọng số hoặc tham số, cần xác định cận theo tổng kích thước biểu diễn và tham số liên quan.

Một phép quy dẫn có thể tuyến tính theo số đỉnh nhưng không tuyến tính theo số cạnh; hoặc có vẻ đa thức theo giá trị số học nhưng không đa thức theo độ dài bit. Nếu hai bài toán dùng các thước đo khác nhau mà không chuyển đổi, phép so sánh số mũ có thể sai.

## 10. Quy dẫn đa thức và quy dẫn bảo toàn thời gian: so sánh

| Khía cạnh | Quy dẫn đa thức | Quy dẫn bảo toàn cận thời gian chặt |
|---|---|---|
| Mục tiêu chính | Bảo toàn khả năng giải đa thức và độ khó NP-hard | Truyền một ngưỡng thời gian hoặc số mũ cụ thể |
| Chi phí biến đổi | Chỉ cần đa thức | Phải thấp hơn ngân sách thời gian đang xét |
| Kích thước đầu ra | Có thể là \(n^c\) với hằng số \(c\) | Phải được kiểm soát để biết chính xác biến đổi số mũ |
| Số lượng instance đích | Một instance trong many-one; dạng khác có thể nhiều | Tổng số instance và tổng chi phí giải phải được tính |
| Kết luận điển hình | \(B\) NP-hard nếu \(A\) NP-hard và \(A\le_p B\) | Nếu \(B\) nhanh hơn ngưỡng, suy ra \(A\) nhanh hơn giả thuyết cấm |
| Độ chi tiết cần báo cáo | Đủ để chứng minh tính đa thức | Cần nêu \(R(n)\), \(m(n)\), số truy vấn và hậu xử lý |

Quy dẫn bảo toàn thời gian chặt vẫn phải là một phép biến đổi đúng về mặt câu trả lời. Điểm khác biệt là chứng minh còn phải theo dõi chính xác chi phí và kích thước, thay vì chỉ xác nhận tất cả đều đa thức.

## 11. Quy trình kiểm tra một lập luận quy dẫn

Khi dùng quy dẫn để truyền độ khó hoặc cận dưới, hãy thực hiện lần lượt:

1. **Xác định bài toán nguồn và đích.** Viết rõ \(A\) và \(B\), cùng hướng \(A\le B\).
2. **Nêu tính đúng của phép biến đổi.** Chứng minh \(x\) là yes-instance khi và chỉ khi instance được tạo là yes-instance.
3. **Chốt thước đo kích thước.** Định nghĩa \(n\) và \(m\) theo độ dài mã hóa thực tế.
4. **Tính thời gian dựng.** Ghi \(R(n)\), bao gồm đọc dữ liệu, tạo cấu trúc và ghi output.
5. **Tính kích thước đầu ra.** Ghi \(m(n)\), số instance và kích thước từng instance.
6. **Thay thuật toán đích vào công thức.** Tính \(R(n)+\sum_iT_B(m_i(n))+Q(n)\).
7. **So sánh số mũ.** Kiểm tra xem thời gian thu được có thực sự thấp hơn ngưỡng mà giả thuyết nguồn loại trừ hay không.
8. **Phát biểu kết luận có điều kiện.** Nếu cận dưới dựa trên một giả thuyết như SETH, 3SUM hoặc APSP, phải nêu giả thuyết đó; không biến kết luận có điều kiện thành định lý vô điều kiện.
9. **Kiểm tra hướng suy luận.** Từ \(A\le B\), độ khó của \(A\) truyền sang \(B\), còn thuật toán nhanh cho \(B\) truyền ngược thành thuật toán cho \(A\).

## 12. Những lỗi thường gặp

**Đảo chiều quy dẫn.** Muốn chứng minh \(B\) khó, thường cần quy dẫn một bài toán đã biết khó \(A\) sang \(B\). Quy dẫn \(B\) sang \(A\) không cho cùng kết luận.

**Cho rằng mọi quy dẫn đa thức bảo toàn số mũ.** Đa thức \(n^{10}\) vẫn là đa thức, nhưng có thể phá hủy một cận dưới bậc hai.

**Chỉ tính thời gian thuật toán đích.** Chi phí dựng instance và hậu xử lý có thể chi phối toàn bộ thời gian.

**Chỉ đếm số đỉnh hoặc số biến.** Output có thể chứa nhiều cạnh, ràng buộc hoặc bit dữ liệu; phải dùng kích thước biểu diễn thực.

**Bỏ qua số lần gọi oracle.** Một truy vấn nhanh không có nghĩa toàn bộ quy dẫn nhanh nếu có rất nhiều truy vấn.

**Dùng cận dưới giả thuyết như định lý vô điều kiện.** Một kết luận dựa trên SETH hay 3SUM conjecture phải giữ nguyên điều kiện đó khi phát biểu.

**Nhầm NP-hard với cận dưới thời gian cụ thể.** NP-hard dưới quy dẫn đa thức loại trừ thuật toán đa thức nếu \(P\ne NP\), nhưng tự nó không chứng minh một cận như \(\Omega(n^2)\) hoặc không có \(O(n^{2-\varepsilon})\).

**Không phân biệt thời gian theo số học và độ dài bit.** Với số lớn, thao tác trên giá trị số học có thể không còn là thao tác hằng số trong mô hình bit.

## 13. Tự kiểm tra cách hiểu

**Tình huống 1.** \(A\le_p B\) có nghĩa gì? Có phép biến đổi đa thức từ instance \(A\) sang instance \(B\) bảo toàn câu trả lời.

**Tình huống 2.** Nếu \(B\) có thuật toán đa thức và \(A\le_p B\), ta kết luận gì? \(A\) cũng có thuật toán đa thức.

**Tình huống 3.** Nếu \(R(n)=O(n^2)\), \(m(n)=O(n^3)\), và \(T_B(m)=O(m^2)\), thuật toán nguồn chạy trong cận nào? \(O(n^6+n^2)=O(n^6)\).

**Tình huống 4.** Vì sao một quy dẫn có output tuyến tính vẫn có thể không bảo toàn cận dưới? Vì chi phí dựng output có thể đã bằng hoặc lớn hơn ngưỡng thời gian đang xét.

**Tình huống 5.** Muốn truyền cận dưới nguồn \(n^a\) qua quy dẫn có \(m=n^c\), \(R=n^r\), điều kiện số mũ là gì? Một thuật toán đích \(m^b\) sẽ tạo thời gian nguồn \(n^{\max(r,cb)+o(1)}\); nếu số mũ này nhỏ hơn \(a\), ta có mâu thuẫn.

**Tình huống 6.** Vì sao quy dẫn 3SAT sang CLIQUE chứng minh CLIQUE NP-hard? Vì 3SAT đã NP-hard và mỗi công thức có thể chuyển thành đồ thị trong thời gian đa thức, bảo toàn tính thỏa được.

**Tình huống 7.** Quy dẫn oracle có cần tính số lần gọi không? Có. Tổng thời gian của mọi truy vấn và hậu xử lý phải được cộng vào.

**Tình huống 8.** NP-hard có tự động chứng minh không có thuật toán \(O(n^{2-\varepsilon})\) không? Không. Cần thêm giả thuyết fine-grained hoặc một định lý cận dưới phù hợp.

## Kết luận

Quy dẫn đa thức cho phép chuyển lời giải đa thức của bài toán đích thành lời giải đa thức của bài toán nguồn, nhờ đó truyền NP-hardness và các kết luận về khả năng giải trong thời gian đa thức. Nhưng nó không tự bảo toàn số mũ thời gian: chi phí dựng instance, kích thước đầu ra và số lần gọi lời giải đích có thể làm thay đổi cận. Muốn chứng minh cận dưới thời gian chặt, cần một quy dẫn kiểm soát các đại lượng đó đủ tốt để mọi cải thiện số mũ cho bài toán đích sẽ tạo ra một cải thiện bị giả thuyết nguồn loại trừ. Khi trình bày một lập luận, hãy luôn viết công thức tổng thời gian trước khi kết luận độ khó.