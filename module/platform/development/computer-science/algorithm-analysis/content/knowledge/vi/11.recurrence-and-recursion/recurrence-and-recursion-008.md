# Xử lý n lẻ, hàm sàn và hàm trần

Trong thuật toán đệ quy và chia để trị, dữ liệu thường được chia thành hai hoặc nhiều bài toán con. Khi kích thước đầu vào \(n\) không chia hết cho số nhánh, các bài toán con không thể có cùng số phần tử. Với \(n\) lẻ, một nửa sẽ có ít hơn nửa còn lại đúng một phần tử. **Hàm sàn** và **hàm trần** giúp mô tả chính xác kích thước đó, viết hệ thức truy hồi đúng và chứng minh thuật toán không bỏ sót hoặc xử lý trùng dữ liệu.

Ví dụ, chia 9 phần tử thành hai nửa thì kích thước hai nửa là 4 và 5:

\[
\left\lfloor\frac{9}{2}\right\rfloor=4,\qquad
\left\lceil\frac{9}{2}\right\rceil=5
\]

Hai phần vẫn bao phủ đủ 9 phần tử. Chênh lệch một phần tử không làm mất tính cân bằng của phép chia và thường không thay đổi bậc tiệm cận, nhưng phải được xử lý đúng trong chỉ số, điều kiện dừng và hệ thức truy hồi.

## 1. Vì sao n lẻ cần hàm sàn và hàm trần?

Với số nguyên không âm \(n\), khi chia thành hai phần gần bằng nhau, ta đặt:

\[
n_1=\left\lfloor\frac n2\right\rfloor,\qquad
n_2=\left\lceil\frac n2\right\rceil
\]

Hai kích thước thỏa mãn:

\[
n_1+n_2=n,\qquad |n_1-n_2|\leq1
\]

Nếu \(n\) chẵn, hai phần bằng nhau. Nếu \(n\) lẻ, phần thứ hai lớn hơn phần thứ nhất một phần tử theo cách chia đã chọn.

Có thể thấy rõ qua phép chia có dư:

\[
n=2q+r,\qquad r\in\{0,1\}
\]

Trong đó \(q=\lfloor n/2\rfloor\), còn \(r=n\bmod2\) cho biết \(n\) chẵn hay lẻ.

- Nếu \(r=0\), \(n=2q\), hai phần có kích thước \(q,q\).
- Nếu \(r=1\), \(n=2q+1\), hai phần có kích thước \(q,q+1\).

Ví dụ:

| \(n\) | \(\lfloor n/2\rfloor\) | \(\lceil n/2\rceil\) | Tổng |
|---:|---:|---:|---:|
| 6 | 3 | 3 | 6 |
| 7 | 3 | 4 | 7 |
| 8 | 4 | 4 | 8 |
| 9 | 4 | 5 | 9 |
| 10 | 5 | 5 | 10 |
| 11 | 5 | 6 | 11 |

Điều quan trọng là hai phần phải vừa đủ bao phủ đầu vào, vừa không chồng lặp. Chỉ nói “chia đôi” mà không mô tả cách phân phối phần dư có thể khiến thuật toán bỏ mất phần tử cuối hoặc xử lý một phần tử hai lần.

## 2. Chia mảng có n phần tử thành hai đoạn

Giả sử mảng có \(n\) phần tử, chỉ số từ 0 đến \(n-1\). Dùng khoảng nửa mở \([lo,hi)\), trong đó \(hi\) không thuộc đoạn, ta có kích thước đoạn là \(hi-lo\).

Để chia đoạn thành hai phần, tính:

\[
m=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

Sau đó dùng hai đoạn:

\[
[lo,m)\qquad\text{và}\qquad[m,hi)
\]

Đoạn trái có:

\[
m-lo=\left\lfloor\frac n2\right\rfloor
\]

phần tử. Đoạn phải có:

\[
hi-m=\left\lceil\frac n2\right\rceil
\]

phần tử, với \(n=hi-lo\).

Ví dụ, \(n=9\), \(lo=0\), \(hi=9\):

\[
m=0+\lfloor9/2\rfloor=4
\]

Hai đoạn là \([0,4)\) và \([4,9)\), chứa lần lượt 4 và 5 phần tử. Hợp của chúng là toàn bộ đoạn ban đầu; giao của chúng rỗng.

### 2.1. Pseudocode chia đoạn

    function divide(lo, hi):
        n = hi - lo

        if n <= 1:
            solveBaseCase(lo, hi)
            return

        mid = lo + floor(n / 2)

        divide(lo, mid)
        divide(mid, hi)

Điều kiện cơ sở \(n\leq1\) bảo đảm thuật toán dừng khi đoạn rỗng hoặc chỉ còn một phần tử. Với đoạn có ít nhất hai phần tử, cả hai đoạn con đều nhỏ hơn đoạn cha.

Có thể phân phối phần tử dư sang đoạn trái bằng cách dùng:

\[
m=lo+\left\lceil\frac n2\right\rceil
\]

Khi đó đoạn trái có \(\lceil n/2\rceil\) phần tử và đoạn phải có \(\lfloor n/2\rfloor\) phần tử. Cả hai cách chia đều đúng nếu chỉ số đầu/cuối được tính nhất quán. Thứ tự đoạn lớn hơn không ảnh hưởng đến bậc tiệm cận của các thuật toán chia đều hai nhánh.

### 2.2. Vì sao nên dùng khoảng nửa mở?

Với đoạn \([lo,hi)\), số phần tử luôn là \(hi-lo\). Hai đoạn con \([lo,mid)\) và \([mid,hi)\) nối nhau tại \(mid\), không cần cộng hoặc trừ thêm một đơn vị.

Nếu dùng đoạn đóng \([lo,hi]\), số phần tử là \(hi-lo+1\). Khi đó phải điều chỉnh công thức chỉ số và điều kiện cơ sở. Trộn hai quy ước có thể tạo ra lỗi lệch một đơn vị.

Với mảng có 5 phần tử đánh số từ 0 đến 4:

- Khoảng nửa mở \([0,2)\) chứa chỉ số 0, 1.
- Khoảng nửa mở \([2,5)\) chứa chỉ số 2, 3, 4.

Tổng số phần tử là \(2+3=5\), không có khoảng trống hoặc phần tử trùng.

## 3. Chia n phần tử thành k bài toán con

Cách chia tương tự áp dụng khi một bài toán được phân thành \(k\) nhánh. Theo phép chia có dư:

\[
n=qk+r,\qquad
q=\left\lfloor\frac nk\right\rfloor,\qquad
0\leq r<k
\]

Để các nhánh gần bằng nhau:

- \(r\) nhánh đầu có \(q+1\) phần tử.
- \(k-r\) nhánh còn lại có \(q\) phần tử.

Tổng kích thước vẫn bằng:

\[
r(q+1)+(k-r)q=qk+r=n
\]

Ví dụ, chia 23 phần tử thành 5 nhóm:

\[
23=4\cdot5+3
\]

Có 3 nhóm gồm 5 phần tử và 2 nhóm gồm 4 phần tử. Tổng là:

\[
3\cdot5+2\cdot4=23
\]

Cách phân phối này giữ kích thước các bài toán con chênh nhau không quá một, nhờ đó tránh tạo ra một nhánh quá lớn so với các nhánh còn lại.

Nếu \(n<k\), ta có \(q=0\) và \(r=n\). Khi đó một số nhánh có kích thước 1, các nhánh còn lại rỗng. Tùy thuật toán, có thể bỏ qua nhánh rỗng hoặc xử lý chúng bằng điều kiện cơ sở; không nên vô tình tạo đệ quy không tiến triển.

## 4. Viết hệ thức truy hồi khi n lẻ

Hệ thức truy hồi mô tả chi phí của một lời gọi theo chi phí của các lời gọi con. Nếu thuật toán chia đầu vào thành hai phần gần bằng nhau, một mô hình thường gặp là:

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)
+T\left(\left\lceil\frac n2\right\rceil\right)+g(n)
\]

Trong đó \(g(n)\) là chi phí ngoài các lời gọi đệ quy, chẳng hạn chia dữ liệu, kết hợp kết quả hoặc xử lý phần tử ở mức hiện tại.

Cần kèm điều kiện cơ sở, ví dụ:

\[
T(0)=T(1)=\Theta(1)
\]

Công thức có hai kích thước con khác nhau khi \(n\) lẻ. Không nên tự ý thay chúng bằng \(T(n/2)\) trong một phép tính chính xác; có thể đơn giản hóa khi chứng minh tiệm cận sau khi đã kiểm tra các kích thước con vẫn gần \(n/2\).

### 4.1. Ví dụ: mergesort

Mergesort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả. Với \(n\) phần tử, hai kích thước con là \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\). Việc trộn xử lý tổng cộng \(n\) phần tử, nên có chi phí \(\Theta(n)\).

Hệ thức truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)
\]

với \(T(0),T(1)=\Theta(1)\).

Có thể phân tích bằng cây đệ quy:

- Ở mỗi mức, các đoạn con không chồng lặp và tổng kích thước của chúng bằng \(n\).
- Chi phí trộn trên mỗi mức là tổng kích thước các đoạn được xử lý, tức \(\Theta(n)\).
- Mỗi lần đi xuống, kích thước nhánh lớn nhất giảm gần một nửa.
- Số mức cho đến khi mọi đoạn có kích thước không quá 1 là \(\Theta(\log n)\).

Vì mỗi mức có chi phí \(\Theta(n)\) và có \(\Theta(\log n)\) mức:

\[
T(n)=\Theta(n\log n)
\]

Việc \(n\) lẻ chỉ làm một số đoạn ở mức đó lớn hơn đoạn còn lại một phần tử. Tổng kích thước ở mỗi mức vẫn là \(n\), nên bậc tăng không đổi.

### 4.2. Ví dụ: chia đôi và chỉ xử lý một nửa

Một thuật toán tìm kiếm có thể so sánh phần tử giữa rồi chỉ tiếp tục ở một nửa có khả năng chứa đáp án. Trong một cách cài đặt chuẩn, kích thước phần còn lại không vượt quá \(\lceil n/2\rceil\). Vì vậy, có thể viết cận truy hồi:

\[
T(n)\leq T(\lceil n/2\rceil)+\Theta(1)
\]

với điều kiện cơ sở cho \(n\leq1\).

Sau mỗi bước, kích thước giảm theo tỷ lệ gần một nửa. Số bước tối đa là \(\Theta(\log n)\), nên:

\[
T(n)=O(\log n)
\]

Nếu mỗi bước cần ít nhất một thao tác và có một đường tìm kiếm dài theo logarit, ta có cận dưới tương ứng và kết luận \(\Theta(\log n)\).

### 4.3. Ví dụ: hai nhánh chỉ tốn chi phí hằng số ở mỗi nút

Xét một thuật toán tạo hai bài toán con gần bằng nhau, giải cả hai và chỉ thực hiện một lượng công việc hằng số tại mỗi lời gọi:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(1)
\]

với trường hợp cơ sở \(T(0),T(1)=\Theta(1)\).

Cây đệ quy có số lá tỷ lệ với \(n\), vì mỗi lá ứng với một phần tử hoặc một trường hợp cơ sở kích thước hằng số. Với cây nhị phân đầy đủ, số nút trong cây có quan hệ tuyến tính với số lá. Do đó tổng chi phí là:

\[
T(n)=\Theta(n)
\]

Ví dụ này cho thấy số lời gọi đệ quy và công việc tại mỗi mức đều ảnh hưởng đến kết quả. Không thể chỉ nhìn độ sâu \(\Theta(\log n)\) rồi kết luận tổng thời gian là logarit khi mỗi nút sinh hai nhánh.

## 5. Độ sâu đệ quy khi liên tục lấy nửa lớn hơn

Khi chia một bài toán thành hai phần có kích thước \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\), nhánh sâu nhất luôn đi qua phần lớn hơn. Gọi kích thước nhánh đó sau \(d\) lần chia là \(n_d\):

\[
n_{d+1}=\left\lceil\frac{n_d}{2}\right\rceil
\]

Sau \(d\) lần chia, có thể biểu diễn:

\[
n_d=\left\lceil\frac{n}{2^d}\right\rceil
\]

Để mọi nhánh có kích thước không quá 1, cần:

\[
\left\lceil\frac{n}{2^d}\right\rceil\leq1
\]

Với \(n\geq1\), điều này đạt được khi:

\[
d\geq\lceil\log_2 n\rceil
\]

Vì vậy độ sâu nhánh dài nhất là \(\lceil\log_2 n\rceil\) nếu mỗi lần chia tiếp tục cho đến khi còn một phần tử.

Ví dụ với \(n=9\), kích thước nhánh lớn nhất thay đổi như sau:

\[
9\rightarrow5\rightarrow3\rightarrow2\rightarrow1
\]

Cần 4 lần chia, phù hợp với:

\[
\lceil\log_2 9\rceil=4
\]

Độ sâu này giúp ước lượng stack đệ quy. Nếu mỗi lời gọi giữ \(O(1)\) biến cục bộ, không gian stack theo nhánh sâu nhất là \(O(\log n)\). Nếu mỗi lời gọi giữ một mảng con mới có tổng kích thước lớn, cần tính thêm các vùng dữ liệu đó; không gian stack và tổng bộ nhớ phụ trợ là hai đại lượng khác nhau.

## 6. Tác động của cách chia đến thời gian và bộ nhớ

Hai cách chia có thể khác nhau ở việc nhánh nào nhận phần tử dư, nhưng nếu cả hai đều tạo các phần có kích thước chênh không quá một thì thường có cùng bậc tiệm cận.

Cần phân biệt:

- **Chi phí của mỗi lời gọi:** công việc tại nút hiện tại, \(g(n)\).
- **Tổng chi phí các nhánh:** tổng \(T(n_i)\) trên mọi bài toán con.
- **Độ sâu đệ quy:** số lời gọi liên tiếp trên nhánh dài nhất.
- **Không gian phụ trợ:** vùng nhớ cần thiết đồng thời trong quá trình chạy.

Ví dụ, mergesort có hai nhánh đệ quy và chi phí trộn tuyến tính. Nếu thực hiện đệ quy tuần tự, sau khi xử lý xong nhánh trái, stack của nhánh trái có thể được giải phóng trước khi đi sâu vào nhánh phải. Stack đệ quy vẫn có độ sâu \(O(\log n)\), còn mảng phụ để trộn thường cần \(O(n)\) bộ nhớ. Nếu tạo bản sao riêng cho từng đoạn ở nhiều tầng mà không giải phóng kịp, bộ nhớ đỉnh có thể cao hơn mô hình chỉ tính stack.

Trong thuật toán song song, hai nhánh có thể chạy đồng thời. Khi đó, thời gian phụ thuộc lịch thực thi và chi phí đồng bộ; bộ nhớ tạm của cả hai nhánh có thể cùng tồn tại. Việc chia cân bằng giúp tránh một nhánh dài hơn đáng kể, nhưng không loại bỏ chi phí tạo tác vụ và giao tiếp.

## 7. Điều kiện dừng và lỗi thường gặp với n lẻ

### 7.1. Phải bảo đảm bài toán con nhỏ hơn bài toán cha

Với \(n>1\), cả hai kích thước:

\[
\left\lfloor\frac n2\right\rfloor,\quad
\left\lceil\frac n2\right\rceil
\]

đều nhỏ hơn \(n\). Điều này bảo đảm tiến gần đến trường hợp cơ sở.

Tuy nhiên, tại \(n=1\):

\[
\left\lceil\frac12\right\rceil=1
\]

Nếu thuật toán chỉ dừng khi \(n=0\) nhưng luôn gọi tiếp nhánh có kích thước \(\lceil n/2\rceil\), nó có thể gọi lại chính bài toán kích thước 1 mãi mãi. Vì vậy, phải kiểm tra trường hợp cơ sở \(n\leq1\) trước khi chia.

### 7.2. Không bỏ phần tử dư

Nếu chia \(n=7\) thành hai đoạn có kích thước 3 và 3, một phần tử sẽ bị bỏ sót. Kích thước đúng phải là 3 và 4, hoặc 4 và 3.

### 7.3. Không xử lý trùng phần tử tại ranh giới

Nếu đoạn trái là \([lo,mid]\) và đoạn phải là \([mid,hi]\), phần tử tại \(mid\) xuất hiện ở cả hai đoạn. Với khoảng nửa mở, nên dùng \([lo,mid)\) và \([mid,hi)\) để tránh trùng.

### 7.4. Không nhầm hàm sàn với phép chia trong mọi ngôn ngữ

Với kích thước mảng, \(n\) là số nguyên không âm nên phép chia nguyên thông thường thường tương ứng với hàm sàn. Với số âm, một số ngôn ngữ làm tròn phép chia về 0, trong khi hàm sàn làm tròn về âm vô cực. Không nên dùng quy tắc chia cho số âm để suy ra công thức kích thước đoạn.

### 7.5. Tránh tràn khi tính chỉ số giữa

Công thức \((lo+hi)/2\) có thể tràn số nguyên nếu \(lo\) và \(hi\) rất lớn. Dạng:

\[
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\]

thường an toàn hơn khi \(0\leq lo\leq hi\) và hiệu \(hi-lo\) biểu diễn được trong kiểu số đang dùng.

## 8. Quy trình lập truy hồi cho bài toán có n lẻ

Khi phân tích một thuật toán chia để trị, có thể làm theo trình tự:

1. **Xác định kích thước đầu vào.** Nêu rõ \(n\) là số phần tử, số nút hay một tham số khác.
2. **Mô tả phép chia.** Xác định chia thành bao nhiêu nhánh và phần dư được phân phối thế nào.
3. **Viết kích thước từng bài toán con.** Với hai nhánh cân bằng, dùng \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\).
4. **Kiểm tra tính đầy đủ.** Tổng kích thước con phải bằng \(n\), nếu thuật toán chia toàn bộ dữ liệu.
5. **Kiểm tra tính rời nhau.** Các đoạn hoặc tập con không được chồng lặp nếu mỗi phần tử chỉ cần xử lý một lần.
6. **Xác định chi phí tại nút.** Viết \(g(n)\) cho việc chia, kết hợp hoặc xử lý cục bộ.
7. **Viết trường hợp cơ sở.** Bảo đảm mọi nhánh giảm kích thước và cuối cùng dừng.
8. **Phân tích truy hồi.** Dùng cây đệ quy, thế lặp hoặc định lý phù hợp; giữ floor/ceiling khi cần cho chứng minh chính xác.
9. **Tính không gian riêng.** Xét stack, dữ liệu tạm và các nhánh chạy đồng thời.
10. **Kiểm tra đầu vào biên.** Thử \(n=0,1,2\), một giá trị chẵn và một giá trị lẻ.

## 9. Bài tập tự luyện

1. Chia mảng 15 phần tử thành hai nửa gần bằng nhau. Hãy tính kích thước hai nửa và viết hai khoảng chỉ số nửa mở nếu chỉ số ban đầu là 0.
2. Một thuật toán chia \(n\) phần tử thành 4 nhánh gần bằng nhau. Với \(n=19\), hãy xác định số phần tử ở mỗi nhánh và kiểm tra tổng.
3. Viết hệ thức truy hồi cho một thuật toán giải cả hai nửa của mảng và thực hiện thêm \(\Theta(n)\) thao tác để kết hợp kết quả.
4. Giải thích vì sao trường hợp cơ sở \(n\leq1\) cần được kiểm tra trước khi gọi đệ quy với kích thước \(\lceil n/2\rceil\).
5. Một nhánh đệ quy luôn chọn nửa lớn hơn. Với \(n=17\), hãy liệt kê kích thước nhánh lớn nhất sau mỗi lần chia cho đến khi còn 1 phần tử và xác định độ sâu.
6. Một chương trình chia đoạn thành \([lo,mid]\) và \([mid,hi]\). Hãy chỉ ra phần tử nào bị xử lý trùng và sửa lại bằng khoảng nửa mở.
7. So sánh thời gian và bộ nhớ đỉnh của việc chạy hai nhánh đệ quy tuần tự với việc chạy chúng đồng thời. Nêu các giả định cần thiết để kết luận.

Khi \(n\) lẻ, hàm sàn và hàm trần mô tả phần chia không đều một cách chính xác. Chúng bảo đảm tổng kích thước các bài toán con bằng kích thước ban đầu, giúp viết truy hồi đúng và xác định độ sâu đệ quy. Sau khi xử lý rõ phần dư, chỉ số, trường hợp cơ sở và chi phí tại mỗi nút, ta có thể phân tích thời gian và bộ nhớ mà không bỏ sót các trường hợp biên.
