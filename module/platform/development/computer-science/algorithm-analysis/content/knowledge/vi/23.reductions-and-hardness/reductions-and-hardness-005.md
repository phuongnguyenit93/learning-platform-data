# Phân biệt thuật toán đa thức, giả đa thức và hàm mũ

Khi đánh giá một thuật toán, ta thường nhìn vào biểu thức thời gian như \(O(n^2)\), \(O(nW)\) hoặc \(O(2^n)\). Tuy nhiên, để kết luận thuật toán có thời gian đa thức hay không, cần biết chính xác n, W và các tham số khác được đo theo cách nào.

Trong lý thuyết độ phức tạp, kích thước đầu vào thường là số bit cần để mã hóa toàn bộ dữ liệu. Một thuật toán có thời gian đa thức theo giá trị số của đầu vào chưa chắc có thời gian đa thức theo số bit dùng để biểu diễn giá trị đó. Đây là điểm khác biệt cốt lõi giữa thuật toán đa thức và thuật toán giả đa thức.

## 1. Kích thước đầu vào là gì?

Gọi \(L\) là độ dài mã hóa của một thể hiện bài toán, tính bằng số bit. Khi phân tích độ phức tạp theo mô hình máy Turing, thời gian được đo theo L, không mặc định theo giá trị số lớn nhất xuất hiện trong dữ liệu.

Ví dụ, một số nguyên không âm W được viết ở hệ nhị phân cần khoảng:

\[
\lfloor\log_2 W\rfloor+1
\]

bit nếu W dương. Vì vậy, số bit biểu diễn W tăng theo \(\log W\), trong khi giá trị W có thể lớn hơn theo cấp số nhân.

| Giá trị W | Số bit nhị phân cần thiết |
|---:|---:|
| 15 | 4 |
| 1.000 | 10 |
| 1.000.000 | 20 |
| 1.000.000.000 | 30 |

Một thuật toán chạy O(W) bước có thể chạy nhanh theo giá trị W trong một mô hình, nhưng O(W) không phải là đa thức theo số bit \(\log W\). Khi W tăng gấp đôi, số bit chỉ tăng thêm khoảng một, còn số bước O(W) tăng gấp đôi.

Đối với một danh sách n số nguyên \(a_1,\ldots,a_n\), độ dài mã hóa phụ thuộc vào số lượng phần tử và số bit của từng phần tử. Có thể mô tả gần đúng:

\[
L=\Theta\left(n+\sum_{i=1}^{n}\log_2(a_i+1)\right)
\]

với giả định cách mã hóa có dấu phân cách và kích thước phần tử được ghi rõ. Vì thế, phân tích cần giữ cả số lượng phần tử lẫn độ dài biểu diễn của các giá trị.

## 2. Thuật toán có thời gian đa thức

Một thuật toán có thời gian đa thức nếu tồn tại hằng số k và một đa thức p sao cho thời gian chạy trên mọi đầu vào có độ dài L được chặn bởi:

\[
T(L)\leq p(L)=O(L^k)
\]

Ví dụ về các dạng thời gian đa thức:

- \(O(L)\)
- \(O(L\log L)\)
- \(O(L^2)\)
- \(O(L^3+L^2)\)

Với bài toán quyết định, lớp P gồm các bài toán có thể giải bằng thuật toán xác định trong thời gian đa thức theo độ dài mã hóa đầu vào.

Một số ví dụ quen thuộc:

- Sắp xếp n phần tử bằng merge sort trong O(n log n) phép so sánh.
- Tìm kiếm nhị phân trên dãy đã sắp xếp trong O(log n) phép so sánh.
- Tìm đường đi ngắn nhất trong đồ thị với trọng số không âm bằng một thuật toán đa thức thích hợp.
- Kiểm tra tính liên thông của đồ thị bằng BFS hoặc DFS trong O(V + E).

Nếu dữ liệu chứa số nguyên lớn, cần tính thêm chi phí xử lý bit. Chẳng hạn, so sánh hai số có B bit có thể tốn O(B) thao tác bit trong mô hình cơ bản. Vì B không vượt quá độ dài đầu vào L, thuật toán vẫn có thể có thời gian đa thức theo L.

Thời gian đa thức là khái niệm tiệm cận. Một thuật toán O(L^10) vẫn là đa thức về mặt lý thuyết, dù hằng số và số mũ lớn có thể khiến nó không thực tế ở kích thước dữ liệu thường gặp.

## 3. Thuật toán có thời gian hàm mũ

Một thuật toán có thời gian hàm mũ nếu thời gian tăng theo hàm mũ của một tham số kích thước, thường là L hoặc số đối tượng n. Các ví dụ điển hình:

\[
O(2^L),\quad O(3^L),\quad O(2^n),\quad O(n!)
\]

Một thuật toán vét cạn chọn hoặc không chọn từng phần tử trong n phần tử có \(2^n\) tập con. Nếu tính tổng từng tập con từ đầu, thời gian có thể là O(n2^n). Thuật toán duyệt mọi hoán vị có n! trường hợp.

Hàm mũ tăng nhanh hơn mọi đa thức cố định. Ví dụ:

| n | \(n^3\) | \(2^n\) |
|---:|---:|---:|
| 10 | 1.000 | 1.024 |
| 20 | 8.000 | 1.048.576 |
| 30 | 27.000 | 1.073.741.824 |
| 40 | 64.000 | 1.099.511.627.776 |

Bảng chỉ minh họa tốc độ tăng; thời gian thực tế còn phụ thuộc số phép toán mỗi bước, phần cứng và cách cài đặt.

Một thuật toán hàm mũ vẫn có thể hữu ích khi n nhỏ, khi cần lời giải chính xác cho thể hiện nhỏ, hoặc khi nó là phương pháp tham chiếu để kiểm tra thuật toán khác. Một số bài toán còn có thuật toán hàm mũ theo n nhưng rất hiệu quả khi tham số n nhỏ.

## 4. Thuật toán giả đa thức

Một thuật toán có thời gian **giả đa thức** (pseudo-polynomial) nếu thời gian chạy là đa thức theo số lượng phần tử và giá trị số của các tham số nguyên, nhưng không nhất thiết là đa thức theo độ dài mã hóa nhị phân của đầu vào.

Ví dụ một cận có dạng:

\[
T(n,W)=O(nW)
\]

là đa thức theo n và W. Nhưng nếu W được mã hóa nhị phân, độ dài để ghi W chỉ là O(log W). Do đó, O(nW) có thể lớn theo cấp số nhân so với độ dài mã hóa.

Thuật toán giả đa thức thường xuất hiện trong quy hoạch động cho bài toán tối ưu tổ hợp có các tham số số nguyên như trọng lượng, ngân sách, tổng mục tiêu hoặc dung lượng.

Từ “giả” ở đây không có nghĩa thuật toán sai hoặc chỉ là gần đúng. Nó vẫn có thể tìm lời giải tối ưu chính xác. Tên gọi phản ánh cách cận thời gian phụ thuộc vào giá trị số thay vì chỉ phụ thuộc vào số bit mã hóa.

## 5. Ví dụ chính: quy hoạch động cho bài toán ba lô 0/1

Cho n món đồ. Món thứ i có trọng lượng \(w_i\) và giá trị \(v_i\). Ba lô có sức chứa W. Mỗi món chỉ được chọn tối đa một lần. Mục tiêu là chọn tập món có tổng trọng lượng không vượt quá W và tổng giá trị lớn nhất.

Một quy hoạch động phổ biến định nghĩa:

\[
dp[c]=\text{giá trị lớn nhất đạt được với sức chứa không quá c}
\]

Ban đầu \(dp[c]=0\) với mọi \(0\leq c\leq W\). Khi xét món i, cập nhật theo chiều giảm của c:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i)
\]

với \(c\geq w_i\).

Giả mã:

~~~text
knapsack01(weights, values, W):
    dp[0..W] = 0

    for i = 1..n:
        for c = W down to weights[i]:
            dp[c] = max(
                dp[c],
                dp[c - weights[i]] + values[i]
            )

    return dp[W]
~~~

Vòng lặp c chạy từ W giảm dần để mỗi món chỉ được dùng một lần. Nếu chạy tăng dần, trạng thái vừa cập nhật có thể được dùng lại trong cùng lượt, dẫn đến một biến thể cho phép lấy một món nhiều lần.

Có n lượt xử lý món và tối đa W + 1 trạng thái sức chứa trong mỗi lượt. Vì vậy:

\[
T(n,W)=O(nW)
\]

Mảng dp có W + 1 phần tử, nên bộ nhớ phụ là O(W).

Thuật toán tìm lời giải tối ưu chính xác, nhưng thời gian O(nW) là giả đa thức khi W được mã hóa nhị phân. W có thể rất lớn dù chỉ cần ít bit để biểu diễn.

## 6. Vì sao O(nW) không nhất thiết là đa thức theo đầu vào?

Giả sử đầu vào có n món và sức chứa W được viết bằng nhị phân. Phần mã hóa W chỉ cần:

\[
\Theta(\log W)
\]

bit. Nếu W có giá trị gần \(2^b\), nó chỉ cần khoảng b bit để ghi, nhưng quy hoạch động O(nW) có thể cần O(n2^b) bước.

Ví dụ, W = \(10^9\) cần khoảng 30 bit nhị phân. Một bảng quy hoạch động có hơn một tỷ trạng thái sức chứa sẽ rất lớn, dù phần mã hóa riêng của W khá ngắn.

Do đó, không thể kết luận thuật toán O(nW) có thời gian đa thức theo độ dài mã hóa chỉ vì biểu thức là đa thức theo n và W. Ta phải thay W bằng quan hệ với L. Trong mã hóa nhị phân, W có thể đạt \(2^{\Theta(L)}\), nên cận O(nW) có thể là hàm mũ theo L.

Nếu W được mã hóa một ngôi, tức ghi W bằng W ký hiệu, độ dài biểu diễn tỷ lệ với W. Khi đó O(nW) là đa thức theo độ dài mã hóa. Đây là lý do cách biểu diễn số có ảnh hưởng trực tiếp đến phân loại độ phức tạp.

## 7. Ví dụ khác: bài toán tổng tập con

Cho n số nguyên dương \(a_1,\ldots,a_n\) và một mục tiêu T. Cần xác định có tồn tại tập con có tổng đúng bằng T hay không.

Quy hoạch động có thể dùng trạng thái:

\[
reachable[s]=
\begin{cases}
\text{true} & \text{nếu có tập con tổng bằng }s\\
\text{false} & \text{ngược lại}
\end{cases}
\]

Ban đầu chỉ có tổng 0 đạt được. Với mỗi số a_i, duyệt s giảm dần từ T đến a_i và cập nhật:

\[
reachable[s]\leftarrow
reachable[s]\lor reachable[s-a_i]
\]

Thời gian là O(nT), bộ nhớ O(T). Nếu T là một số nguyên được mã hóa nhị phân, thuật toán này cũng là giả đa thức.

Thuật toán vét cạn có thể duyệt tất cả \(2^n\) tập con. So sánh hai cách:

- Vét cạn: O(n2^n) nếu tính tổng mỗi tập từ đầu.
- Quy hoạch động: O(nT).

Khi T nhỏ so với \(2^n\), quy hoạch động có thể hiệu quả hơn rất nhiều. Nhưng nếu T lớn theo cấp số nhân của độ dài mã hóa, lợi thế này có thể biến mất.

## 8. Mã hóa nhị phân và mã hóa một ngôi

Một số nguyên W có thể được biểu diễn theo nhiều cách.

- **Mã hóa nhị phân:** dùng khoảng \(\Theta(\log W)\) bit.
- **Mã hóa một ngôi:** dùng W ký hiệu, nên độ dài là \(\Theta(W)\).

Ví dụ, số 13 có thể được viết nhị phân là \`1101\`, chỉ cần 4 bit; dạng một ngôi có thể là 13 ký hiệu \`1\`.

Nếu một thuật toán mất O(W) thời gian:

- Với mã hóa một ngôi, thời gian là đa thức theo độ dài mã hóa.
- Với mã hóa nhị phân, thời gian có thể là hàm mũ theo độ dài mã hóa.

Phân loại thuật toán luôn phải gắn với cách biểu diễn đầu vào. Hai cách mã hóa có thể biểu diễn cùng một giá trị toán học nhưng tạo ra độ dài đầu vào rất khác nhau.

## 9. Số học trên số nguyên lớn cũng có chi phí

Một nguồn nhầm lẫn khác là giả định mọi phép cộng, nhân hoặc so sánh số nguyên đều tốn O(1). Điều này chỉ phù hợp với mô hình số học đơn vị hoặc khi giá trị nằm trong một kiểu máy có kích thước cố định.

Trong mô hình bit, nếu số nguyên có B bit:

- Cộng hai số có thể cần O(B) thao tác bit.
- So sánh hai số có thể cần O(B) thao tác bit trong trường hợp tổng quát.
- Nhân bằng thuật toán phổ thông có thể cần O(B²) thao tác bit.

Vì vậy, nếu thuật toán thực hiện nhiều phép toán trên số nguyên lớn, phải nhân thêm chi phí bit tương ứng. Một thuật toán có số phép toán số học đa thức nhưng mỗi phép toán xử lý số có độ dài tăng theo đầu vào vẫn có thể là đa thức nếu kích thước bit của các số trung gian được kiểm soát đa thức.

Ngược lại, nếu số trung gian có thể tăng đến số bit hàm mũ mà không có cách biểu diễn hoặc xử lý gọn, phân tích theo số phép toán số học đơn vị có thể che giấu chi phí thực tế.

## 10. Giả đa thức và độ khó yếu

Trong lý thuyết độ phức tạp, sự tồn tại của thuật toán giả đa thức thường liên quan đến khái niệm **NP-hard yếu** (weakly NP-hard).

Bài toán ba lô 0/1 và bài toán phân hoạch số nguyên là các ví dụ kinh điển có thuật toán quy hoạch động giả đa thức. Chúng vẫn là các bài toán NP-hard hoặc NP-complete theo cách mã hóa nhị phân, nhưng có thể giải trong thời gian đa thức theo tổng giá trị số.

Điều này cho thấy một bài toán có thể khó theo độ dài mã hóa trong trường hợp tổng quát, nhưng trở nên dễ hơn khi các giá trị số bị chặn bởi một đa thức theo số lượng phần tử.

Cần phân biệt “có thuật toán giả đa thức” với “đã có thuật toán đa thức theo mã hóa nhị phân”. Thuật toán giả đa thức không tự động chứng minh bài toán thuộc P.

## 11. Độ khó mạnh và bài toán 3-PARTITION

Một bài toán NP-hard được gọi là **NP-hard mạnh** khi tính khó vẫn tồn tại ngay cả khi các giá trị số được giới hạn ở mức đa thức theo số lượng phần tử, hoặc khi xét dạng mã hóa một ngôi tương ứng trong định nghĩa chuẩn.

Bài toán 3-PARTITION là ví dụ điển hình. Cho 3m số nguyên dương có tổng bằng mB, cần chia chúng thành m bộ, mỗi bộ gồm đúng ba số có tổng bằng B, với các điều kiện giới hạn từng số. Bài toán này NP-complete mạnh.

Ý nghĩa là nếu có một thuật toán giả đa thức cho 3-PARTITION theo các giá trị số, khi các giá trị được giới hạn đa thức theo m, thuật toán đó sẽ trở thành thuật toán đa thức cho một bài toán NP-complete. Điều này kéo theo P = NP.

Vì thế, giả đa thức là một khái niệm hữu ích để phân biệt các dạng khó yếu và khó mạnh. Nó giúp giải thích vì sao một số bài toán số có quy hoạch động theo tổng giá trị, còn một số bài toán khác không được kỳ vọng có thuật toán giả đa thức trừ khi P = NP.

## 12. So sánh ba loại thời gian

| Loại thuật toán | Dạng cận điển hình | Đa thức theo độ dài mã hóa? | Ví dụ |
|---|---|---|---|
| Đa thức | \(O(L^k)\) | Có | Merge sort, BFS/DFS |
| Giả đa thức | \(O(nW)\) | Không nhất thiết | DP ba lô 0/1 |
| Hàm mũ | \(O(2^n)\), \(O(2^L)\), \(O(n!)\) | Thường không | Duyệt mọi tập con hoặc hoán vị |

Bảng này là cách phân loại khái quát. Để phân loại một thuật toán cụ thể, cần xác định tham số nào phụ thuộc vào độ dài mã hóa và tham số nào là giá trị số của dữ liệu.

Một thuật toán giả đa thức có thể là đa thức theo một cách mã hóa một ngôi. Một thuật toán hàm mũ theo số lượng phần tử n có thể có hành vi khác nhau khi độ dài các số trong đầu vào tăng. Vì vậy không nên phân loại chỉ bằng tên tham số.

## 13. Cách nhận diện một cận giả đa thức

Khi thấy biểu thức thời gian như O(nW), O(nT), O(nC) hoặc O(nΣa_i), hãy tự hỏi:

1. W, T, C hoặc tổng giá trị có phải là số nguyên được ghi trong đầu vào không?
2. Độ dài mã hóa của tham số đó là \(\Theta(\log W)\) hay \(\Theta(W)\)?
3. Thuật toán chạy đa thức theo giá trị số hay theo số bit?
4. Giá trị tham số có thể lớn theo cấp số nhân của độ dài mã hóa không?
5. Có giả định bổ sung rằng giá trị bị chặn bởi một đa thức theo n không?
6. Nếu chuyển từ mã hóa nhị phân sang một ngôi, thời gian có trở thành đa thức theo độ dài biểu diễn không?

Nếu thuật toán đa thức theo n và các giá trị số nhưng không được chứng minh đa thức theo độ dài bit, cần xem xét phân loại giả đa thức.

## 14. Quy trình phân tích độ phức tạp theo cách mã hóa

Để tránh phân loại sai, hãy làm theo trình tự:

1. **Xác định thể hiện đầu vào:** liệt kê số lượng phần tử, các số nguyên, đồ thị, chuỗi và tham số.
2. **Đo độ dài mã hóa L:** đếm số bit cần thiết để biểu diễn toàn bộ dữ liệu.
3. **Viết cận thời gian theo tham số tự nhiên:** chẳng hạn O(nW) hoặc O(2^n).
4. **Thay các tham số bằng cận theo L:** xác định W có thể lớn đến đâu so với số bit của nó.
5. **Tính chi phí phép toán số học:** không mặc định số nguyên lớn có phép toán O(1).
6. **Phân loại:** đa thức, giả đa thức, hàm mũ hoặc một dạng khác nếu cận chưa đủ để kết luận.
7. **Nêu giả định:** cách mã hóa, giới hạn giá trị, mô hình máy và các tham số được xem là cố định.
8. **Diễn giải thực tế:** xem giá trị tham số có đủ nhỏ để thuật toán giả đa thức khả thi hay không.

Ví dụ với DP ba lô, cận O(nW) là đa thức theo n và W. Nếu W được mã hóa nhị phân và không có giới hạn bổ sung, đây là thuật toán giả đa thức. Nếu W được bảo đảm \(W\leq n^d\) với d là hằng số, cận trở thành O(n^{d+1}), tức đa thức theo n trên lớp đầu vào bị giới hạn đó.

## 15. Những lỗi thường gặp

- **Đồng nhất giá trị số với độ dài biểu diễn:** số W có thể rất lớn dù chỉ cần O(log W) bit.
- **Gọi O(nW) là đa thức mà không nêu W:** cận phải được đo theo độ dài mã hóa đầu vào.
- **Cho rằng giả đa thức nghĩa là gần đúng:** thuật toán giả đa thức vẫn có thể trả lời chính xác.
- **Coi mọi thuật toán giả đa thức là thuật toán đa thức:** điều này chỉ đúng khi giá trị số bị chặn phù hợp hoặc được mã hóa một ngôi.
- **Bỏ qua chi phí số học lớn:** cộng, nhân và so sánh số nhiều bit có chi phí phụ thuộc độ dài bit.
- **Kết luận bài toán thuộc P từ DP giả đa thức:** cần chứng minh thời gian đa thức theo mã hóa nhị phân.
- **Coi NP-hard yếu và NP-hard mạnh giống nhau:** khả năng có thuật toán giả đa thức giúp phân biệt hai dạng khó.
- **Áp dụng cận của một mô hình cho mô hình khác:** counting, radix hoặc DP theo giá trị khai thác cấu trúc đầu vào ngoài phép so sánh.

## 16. Ghi nhớ

Thuật toán đa thức có thời gian bị chặn bởi một đa thức theo độ dài mã hóa đầu vào L. Thuật toán giả đa thức có thời gian đa thức theo số lượng phần tử và giá trị số của các tham số nguyên, nhưng có thể tăng theo cấp số nhân của số bit dùng để ghi các giá trị đó. Thuật toán hàm mũ có cận như \(2^n\), \(2^L\) hoặc \(n!\), thường tăng rất nhanh khi kích thước tăng.

DP ba lô O(nW) là ví dụ điển hình: nó chính xác và đa thức theo n, W, nhưng chỉ giả đa thức khi W được mã hóa nhị phân không có giới hạn bổ sung. Luôn đo độ dài đầu vào, xem xét cách mã hóa và chi phí số học trước khi kết luận một thuật toán thuộc loại nào.
