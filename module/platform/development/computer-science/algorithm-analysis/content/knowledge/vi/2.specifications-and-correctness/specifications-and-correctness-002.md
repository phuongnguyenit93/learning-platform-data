# Tiền điều kiện, hậu điều kiện và quan hệ giữa chúng

Khi thiết kế hoặc phân tích một thuật toán, ta cần trả lời hai câu hỏi: thuật toán được phép nhận những đầu vào nào, và sau khi chạy xong thì kết quả phải thỏa mãn điều gì? **Tiền điều kiện** mô tả yêu cầu đối với trạng thái trước khi thực hiện; **hậu điều kiện** mô tả điều thuật toán cam kết sau khi thực hiện. Hai điều kiện này tạo thành đặc tả cho thuật toán và là cơ sở để chứng minh tính đúng đắn.

Trong phân tích thuật toán, đặc tả còn giúp xác định rõ miền đầu vào mà ta đang đánh giá. Chẳng hạn, tìm kiếm nhị phân chỉ có thể đưa ra bảo đảm đúng khi dãy đầu vào đã được sắp xếp. Khi miền đầu vào và kết quả mong đợi được mô tả chính xác, ta mới có thể phân tích số phép toán, bộ nhớ sử dụng và giới hạn áp dụng của thuật toán một cách có ý nghĩa.

## 1. Tiền điều kiện và hậu điều kiện

### Tiền điều kiện

Tiền điều kiện (*precondition*) là một mệnh đề logic phải đúng trước khi thuật toán hoặc hàm bắt đầu thực hiện. Nó xác định những giả thiết mà người gọi phải bảo đảm.

Ví dụ, với hàm tính thương nguyên của hai số nguyên `a` và `b`, một tiền điều kiện có thể là:

\[
P(a,b): b \ne 0
\]

Nếu hàm yêu cầu đầu vào là số nguyên, điều kiện kiểu dữ liệu cũng thuộc đặc tả. Với một hàm tìm kiếm nhị phân, tiền điều kiện quan trọng là dãy đầu vào đã được sắp xếp theo thứ tự không giảm.

Tiền điều kiện có thể gồm nhiều mệnh đề kết hợp bằng phép hội. Ví dụ, một thuật toán truy cập phần tử `A[k]` có thể yêu cầu:

\[
P(A,k): A \text{ là dãy hợp lệ} \land 0 \le k < |A|
\]

Tiền điều kiện càng cụ thể thì phạm vi đầu vào được bảo đảm càng rõ. Nếu tiền điều kiện không đúng, đặc tả không cam kết kết quả của thuật toán, trừ khi ta mô tả riêng cách xử lý đầu vào không hợp lệ.

### Hậu điều kiện

Hậu điều kiện (*postcondition*) là một mệnh đề logic mô tả trạng thái hoặc kết quả phải có sau khi thuật toán kết thúc thành công. Nó xác định điều mà phần cài đặt phải bảo đảm với mọi đầu vào thỏa tiền điều kiện.

Ví dụ, với hàm tính giá trị lớn nhất của hai số `a` và `b`, nếu kết quả được lưu trong `r`, hậu điều kiện có thể là:

\[
Q(a,b,r): r \ge a \land r \ge b \land (r=a \lor r=b)
\]

Điều kiện này nói rằng `r` không nhỏ hơn số nào và phải bằng ít nhất một trong hai số. Chỉ viết `r >= a` là chưa đủ, vì kết quả có thể lớn hơn cả `a` lẫn `b` mà vẫn thỏa điều kiện đó.

Một hậu điều kiện có thể mô tả nhiều thuộc tính: giá trị trả về, cấu trúc dữ liệu sau khi biến đổi, các phần tử được giữ lại, hoặc những trạng thái không được phép thay đổi. Chẳng hạn, hậu điều kiện của thuật toán sắp xếp thường yêu cầu dãy kết quả có thứ tự không giảm và chứa đúng các phần tử của dãy ban đầu.

### Đặc tả đầu vào – đầu ra

Ta thường biểu diễn đặc tả của một thuật toán bằng cặp \((P,Q)\), trong đó `P` là tiền điều kiện và `Q` là hậu điều kiện. Có thể hình dung:

1. Trước khi chạy, trạng thái đầu vào phải thỏa `P`.
2. Thuật toán thực hiện các bước tính toán.
3. Khi thuật toán kết thúc, trạng thái đầu ra phải thỏa `Q`.

Tiền điều kiện nói về trách nhiệm của bên gọi thuật toán; hậu điều kiện nói về cam kết của thuật toán. Cách phân chia này giúp hai bên phối hợp mà không cần biết chi tiết cài đặt của nhau.

## 2. Bộ ba Hoare và ý nghĩa của tính đúng đắn

Một cách hình thức để diễn đạt quan hệ giữa tiền điều kiện, chương trình và hậu điều kiện là **bộ ba Hoare**:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó:

- `P` là tiền điều kiện trước khi chạy lệnh hoặc chương trình `C`.
- `C` là thuật toán hay đoạn chương trình cần phân tích.
- `Q` là hậu điều kiện cần đạt sau khi `C` kết thúc.

Bộ ba Hoare được gọi là đúng nếu với mọi trạng thái ban đầu thỏa `P`, mỗi lần thực hiện `C` mà kết thúc đều tạo ra trạng thái cuối thỏa `Q`. Đây là **tính đúng từng phần** (*partial correctness*). Khái niệm này chưa bảo đảm chương trình chắc chắn kết thúc.

Để có **tính đúng toàn phần** (*total correctness*), ta cần cả hai thuộc tính:

- Tính đúng từng phần: nếu chương trình kết thúc thì kết quả thỏa hậu điều kiện.
- Tính kết thúc: với mọi đầu vào thỏa tiền điều kiện, chương trình thực sự kết thúc sau hữu hạn bước.

Sự phân biệt này đặc biệt quan trọng với vòng lặp. Một vòng lặp có thể duy trì mọi thuộc tính cần thiết của kết quả nhưng vẫn chạy vô hạn. Khi chứng minh tính đúng toàn phần, ngoài việc chứng minh hậu điều kiện, ta còn phải chỉ ra lý do số vòng lặp giảm về điểm dừng.

## 3. Quan hệ logic giữa tiền điều kiện và hậu điều kiện

Tiền điều kiện và hậu điều kiện không độc lập. Chúng phải phù hợp với hành vi của chương trình: giả thiết ban đầu phải đủ để chương trình thực hiện an toàn và tạo ra kết quả được cam kết.

### Tiền điều kiện phải đủ để suy ra điều cần thiết

Giả sử một hàm thực hiện phép chia `a // b`. Nếu chương trình không có nhánh xử lý trường hợp chia cho 0, tiền điều kiện phải loại trừ trường hợp đó:

\[
P(a,b): b \ne 0
\]

Nếu đặc tả chỉ ghi `P(a,b): a \text{ và } b \text{ là số nguyên}`, thì có những đầu vào thỏa tiền điều kiện nhưng khiến phép chia không hợp lệ. Khi đó, tiền điều kiện chưa mô tả đủ giả thiết cần thiết.

### Tiền điều kiện mạnh hơn thu hẹp miền đầu vào

Mệnh đề `P_1` được gọi là mạnh hơn `P_2` nếu:

\[
P_1 \Rightarrow P_2
\]

Nghĩa là mọi đầu vào thỏa `P_1` đều thỏa `P_2`, nhưng chiều ngược lại có thể không đúng. Nếu `{P} C {Q}` đã được chứng minh, thì `{P'} C {Q}` cũng đúng khi `P'` mạnh hơn `P` (`P' ⇒ P`). Lý do là chương trình chỉ phải xử lý một tập đầu vào nhỏ hơn.

Tuy vậy, tăng cường tiền điều kiện quá mức có thể làm đặc tả kém hữu ích. Ví dụ, một hàm tìm giá trị lớn nhất của dãy không nhất thiết yêu cầu dãy phải có thứ tự; thêm giả thiết đó sẽ loại bỏ những đầu vào mà thuật toán vẫn xử lý được.

### Hậu điều kiện mạnh hơn đưa ra cam kết nhiều hơn

Mệnh đề `Q_1` mạnh hơn `Q_2` nếu:

\[
Q_1 \Rightarrow Q_2
\]

Nếu `{P} C {Q}` đúng và `Q` suy ra `Q'`, ta có thể kết luận `{P} C {Q'}` đúng. Hậu điều kiện mới yếu hơn vì nó yêu cầu ít thuộc tính hơn. Ngược lại, thêm yêu cầu vào hậu điều kiện làm cam kết mạnh hơn và cần được chứng minh từ hành vi thực tế của chương trình.

Ví dụ, với hàm trả về một phần tử lớn nhất trong dãy, yêu cầu `r >= A[i]` với mọi chỉ số hợp lệ là chưa đủ để nói `r` là một phần tử của dãy. Nếu đặc tả còn yêu cầu `r` phải xuất hiện trong dãy, cam kết trở nên mạnh hơn và loại bỏ những kết quả không hợp lệ như một giá trị lớn hơn mọi phần tử nhưng không có trong dãy.

### Quan hệ giữa giả thiết và cam kết

Một đặc tả tốt cần cân bằng hai phía:

- Tiền điều kiện phải đủ để bảo đảm thuật toán có thể thực hiện theo mô hình đã chọn.
- Hậu điều kiện phải mô tả đầy đủ kết quả mà người sử dụng cần, nhưng không yêu cầu những điều thuật toán không thể bảo đảm.

Nếu tiền điều kiện quá yếu, chứng minh có thể thất bại vì thuật toán gặp đầu vào ngoài khả năng xử lý. Nếu tiền điều kiện quá mạnh, thuật toán bị giới hạn không cần thiết. Nếu hậu điều kiện quá yếu, chương trình có thể được xem là đúng dù kết quả chưa đáp ứng nhu cầu. Nếu hậu điều kiện quá mạnh, một cài đặt đúng về mặt chức năng có thể không thỏa một cam kết không cần thiết.

## 4. Ví dụ: đặc tả và chứng minh tìm kiếm nhị phân

Xét thuật toán tìm kiếm nhị phân phiên bản trả về vị trí xuất hiện đầu tiên của `x` trong dãy tăng không giảm `A`. Nếu không tìm thấy, thuật toán trả về `-1`.

**Tiền điều kiện**:

\[
P(A,x): A \text{ được sắp xếp không giảm}
\]

Ta giả sử `A` là dãy có thể truy cập theo chỉ số từ `0` đến `n-1`, với `n = |A|`.

**Hậu điều kiện** với kết quả `r`:

\[
Q(A,x,r):
\begin{cases}
r=-1 &\Rightarrow \forall i\in[0,n),\ A[i]\ne x\\
0\le r<n &\Rightarrow A[r]=x \land \forall i\in[0,r),\ A[i]<x
\end{cases}
\]

Điều kiện thứ hai bảo đảm `r` là vị trí đầu tiên chứa `x`, kể cả khi dãy có phần tử trùng lặp.

```python
def binary_search_first(A, x):
    lo, hi = 0, len(A)

    while lo < hi:
        mid = (lo + hi) // 2
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    if lo < len(A) and A[lo] == x:
        return lo
    return -1
```

### Lập luận tính đúng

Trong suốt vòng lặp, ta duy trì bất biến:

\[
0\le lo\le hi\le n
\]

\[
\forall i\in[0,lo),\ A[i]<x
\qquad\land\qquad
\forall i\in[hi,n),\ A[i]\ge x
\]

Ban đầu, `lo = 0` và `hi = n`, nên hai đoạn `[0, lo)` và `[hi, n)` đều rỗng; bất biến đúng.

Ở mỗi lượt:

- Nếu `A[mid] < x`, do `A` được sắp xếp không giảm, mọi phần tử ở vị trí không lớn hơn `mid` đều nhỏ hơn `x`. Vì vậy có thể đặt `lo = mid + 1`.
- Nếu `A[mid] >= x`, mọi phần tử ở vị trí không nhỏ hơn `mid` đều lớn hơn hoặc bằng `x`. Vì vậy có thể đặt `hi = mid`.

Cả hai nhánh đều giữ bất biến. Mỗi lượt cũng làm khoảng tìm kiếm `[lo, hi)` ngắn hơn. Khi vòng lặp kết thúc, `lo = hi`. Bất biến khi đó cho biết mọi phần tử đứng trước `lo` đều nhỏ hơn `x`, còn mọi phần tử từ `lo` trở đi đều lớn hơn hoặc bằng `x`.

Nếu `lo < n` và `A[lo] == x`, vị trí `lo` chứa `x` và không có vị trí trước đó chứa `x`, nên trả về `lo` thỏa hậu điều kiện. Nếu điều kiện này không đúng, `x` không xuất hiện trong dãy: các vị trí trước `lo` có giá trị nhỏ hơn `x`, còn vị trí `lo` (nếu tồn tại) có giá trị lớn hơn `x`. Khi đó trả về `-1` cũng thỏa hậu điều kiện.

Khoảng `[lo, hi)` được chia gần đôi ở mỗi lượt, vì vậy số lượt là \(O(\log n)\) với `n > 0`; bộ nhớ phụ là \(O(1)\). Bảo đảm thời gian này đi cùng tiền điều kiện dãy đã sắp xếp. Nếu đầu vào không thỏa điều kiện đó, cả lập luận đúng đắn lẫn bảo đảm kết quả đều không còn hiệu lực.

## 5. Kết hợp đặc tả khi ghép các bước thuật toán

Đặc tả giúp chứng minh một thuật toán lớn bằng cách chia thành những đoạn nhỏ. Với hai đoạn `C1` và `C2`, nếu:

\[
\{P\}\ C_1\ \{R\}
\qquad\text{và}\qquad
\{R\}\ C_2\ \{Q\}
\]

thì có thể suy ra:

\[
\{P\}\ C_1;C_2\ \{Q\}
\]

Hậu điều kiện `R` của bước thứ nhất đóng vai trò tiền điều kiện cho bước thứ hai. Đây là quy tắc tuần tự trong logic Hoare. Nó khuyến khích ta xác định rõ mỗi hàm hoặc mỗi giai đoạn biến đổi dữ liệu phải tạo ra điều kiện gì cho giai đoạn tiếp theo.

Ví dụ, một quy trình sắp xếp rồi tìm kiếm có thể được đặc tả thành hai bước:

1. Bước sắp xếp nhận một dãy hợp lệ và bảo đảm dãy kết quả có thứ tự không giảm, đồng thời giữ nguyên đa tập phần tử.
2. Bước tìm kiếm nhận dãy đã sắp xếp và một giá trị cần tìm; tiền điều kiện của bước này chính là thuộc tính thứ tự do bước trước bảo đảm.

Khi hậu điều kiện của bước trước không đủ để suy ra tiền điều kiện của bước sau, ta chưa thể áp dụng phép ghép này. Cần sửa đặc tả, thay đổi thứ tự xử lý hoặc bổ sung một bước tạo ra thuộc tính còn thiếu.

## 6. Tìm tiền điều kiện cần thiết từ hậu điều kiện

Khi đã biết kết quả cần đạt, ta có thể suy ngược để tìm giả thiết tối thiểu cho một lệnh. Khái niệm **tiền điều kiện yếu nhất** (*weakest precondition*, ký hiệu `wp`) diễn đạt ý tưởng này: `wp(C, Q)` là điều kiện yếu nhất mà trạng thái ban đầu cần thỏa để sau khi thực hiện `C`, hậu điều kiện `Q` được bảo đảm (với giả thiết lệnh kết thúc).

Với phép gán đơn giản:

\[
wp(x := E, Q)=Q[E/x]
\]

Ký hiệu `Q[E/x]` nghĩa là thay các lần xuất hiện tự do của `x` trong `Q` bằng biểu thức `E`, có lưu ý tránh bắt biến. Ví dụ, nếu lệnh là `x := x + 1` và hậu điều kiện cần đạt là `x > 5`, thì tiền điều kiện yếu nhất là:

\[
x+1>5\quad\Leftrightarrow\quad x>4
\]

Do đó, chỉ cần giá trị `x` ban đầu lớn hơn `4` thì sau phép gán, `x` sẽ lớn hơn `5`.

Với một chuỗi lệnh, ta suy ngược qua từng lệnh từ cuối về đầu. Cách làm này hữu ích khi thiết kế thuật toán: bắt đầu từ kết quả mong muốn, xác định điều kiện ngay trước bước cuối, rồi tiếp tục suy ra điều kiện cần có ở đầu vào.

## 7. Vai trò của bất biến và điều kiện kết thúc trong vòng lặp

Đối với vòng lặp, tiền điều kiện và hậu điều kiện thường chưa đủ để trình bày chứng minh. Ta dùng **bất biến vòng lặp** (*loop invariant*) — một mệnh đề phải đúng trước và sau mỗi lượt lặp.

Để chứng minh tính đúng từng phần của vòng lặp, thường cần ba bước:

1. **Khởi tạo:** chứng minh tiền điều kiện ban đầu suy ra bất biến đúng trước lượt đầu tiên.
2. **Duy trì:** giả sử bất biến đúng và điều kiện lặp còn đúng; chứng minh thực hiện thân vòng lặp xong thì bất biến vẫn đúng.
3. **Kết thúc:** khi điều kiện lặp sai, kết hợp bất biến để suy ra hậu điều kiện.

Muốn chứng minh vòng lặp kết thúc, ta còn cần một **đại lượng biến thiên** (*variant*): một giá trị được sắp thứ tự tốt, thường là số nguyên không âm, giảm nghiêm ngặt sau mỗi lượt và không thể giảm mãi. Trong ví dụ tìm kiếm nhị phân, độ dài khoảng `[lo, hi)` là đại lượng giảm; khi độ dài bằng `0`, vòng lặp dừng.

Bất biến mô tả điều luôn đúng trong quá trình chạy; hậu điều kiện mô tả điều phải đúng khi kết thúc. Một bất biến có thể mạnh hơn hoặc khác hậu điều kiện, nhưng tại điểm dừng, kết hợp bất biến với điều kiện thoát phải đủ để suy ra hậu điều kiện.

## 8. Đặc tả chức năng và phân tích độ phức tạp

Tiền điều kiện và hậu điều kiện chủ yếu mô tả **tính đúng chức năng**. Chúng trả lời thuật toán nhận đầu vào nào và phải tạo ra kết quả gì. Phân tích độ phức tạp bổ sung một nhóm cam kết khác về tài nguyên:

- Thời gian: số phép toán hoặc thời gian chạy theo kích thước đầu vào `n`.
- Bộ nhớ: lượng bộ nhớ phụ cần dùng theo `n`.
- Trong những mô hình phù hợp, có thể xét thêm số lần truy cập I/O, số bước song song hoặc chi phí truyền thông.

Vì vậy, một mô tả thuật toán đầy đủ có thể gồm đặc tả chức năng `(P, Q)` và giới hạn tài nguyên, chẳng hạn `T(n) = O(log n)` cùng `S(n) = O(1)`. Hai loại cam kết cần được đánh giá riêng: thuật toán có thể trả kết quả đúng nhưng quá chậm, hoặc rất nhanh nhưng không đáp ứng hậu điều kiện.

Các giới hạn tài nguyên cũng phụ thuộc vào miền đầu vào và mô hình tính toán. Ví dụ, tìm kiếm nhị phân đạt thời gian `O(log n)` khi dãy đã sắp xếp và truy cập phần tử theo chỉ số có chi phí hằng số. Nếu dữ liệu nằm trên thiết bị lưu trữ có chi phí I/O đáng kể, hoặc việc truy cập phần tử không phải thời gian hằng số, cần nêu mô hình chi phí phù hợp trước khi diễn giải kết quả.

## 9. Quy trình xây dựng và kiểm tra đặc tả

Khi viết đặc tả cho một hàm hoặc thuật toán, có thể thực hiện theo trình tự sau:

1. Xác định đầu vào, đầu ra, kiểu dữ liệu và các giả thiết về cấu trúc dữ liệu.
2. Viết tiền điều kiện bằng những mệnh đề kiểm tra được hoặc có thể chứng minh, như miền giá trị, kích thước, thứ tự hoặc tính duy nhất.
3. Viết hậu điều kiện mô tả chính xác kết quả cần có. Kiểm tra xem nó có bao gồm cả trường hợp biên và dữ liệu trùng lặp hay không.
4. Xác định quan hệ giữa hai điều kiện: tiền điều kiện có đủ cho các phép toán trong thuật toán không, và hậu điều kiện có thực sự theo sau từ các bước xử lý không.
5. Chia chương trình thành các đoạn có đặc tả trung gian để chứng minh theo quy tắc tuần tự; với vòng lặp, xác định bất biến và đại lượng biến thiên.
6. Phân tích thời gian và bộ nhớ trên chính miền đầu vào được đặc tả, đồng thời nêu rõ mô hình tính toán và giả thiết về chi phí thao tác.
7. Kiểm tra các trường hợp biên: đầu vào rỗng, kích thước nhỏ nhất, giá trị cực trị, phần tử trùng nhau và đầu vào không thỏa tiền điều kiện.

Kiểm thử có thể phát hiện trường hợp vi phạm đặc tả, nhưng một số hữu hạn ca kiểm thử không thay thế được chứng minh cho mọi đầu vào trong miền hợp lệ. Đặc tả tốt giúp thiết kế ca kiểm thử có mục tiêu và cũng tạo ra các mệnh đề cần chứng minh bằng lập luận hình thức.

## 10. Những lỗi thường gặp

- **Bỏ sót giả thiết:** dùng tìm kiếm nhị phân nhưng không ghi rõ dãy phải được sắp xếp.
- **Hậu điều kiện chưa đủ mạnh:** chỉ yêu cầu kết quả lớn hơn mọi phần tử mà quên yêu cầu kết quả phải thuộc dãy khi bài toán cần phần tử lớn nhất.
- **Hậu điều kiện quá mạnh:** yêu cầu thuật toán trả về một vị trí duy nhất trong khi đặc tả chỉ cần bất kỳ vị trí chứa giá trị cần tìm.
- **Nhầm tính đúng từng phần với tính đúng toàn phần:** chứng minh kết quả đúng nếu vòng lặp dừng nhưng chưa chứng minh vòng lặp sẽ dừng.
- **Không nối được các bước:** hậu điều kiện của một hàm không bảo đảm tiền điều kiện của hàm tiếp theo.
- **Trộn lẫn tính đúng và hiệu năng:** kết luận thuật toán tốt chỉ từ việc nó trả về kết quả đúng, mà chưa phân tích thời gian và bộ nhớ.

Khi gặp một trong các lỗi này, hãy quay lại xem chính xác ai chịu trách nhiệm bảo đảm giả thiết, chương trình phải cam kết điều gì, và lập luận nào nối trạng thái ban đầu với trạng thái cuối. Đó là nền tảng để phân tích tính đúng đắn một cách có hệ thống.
