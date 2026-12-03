# Chia đôi không gian tìm kiếm (meet-in-the-middle) và đánh đổi bộ nhớ

Meet-in-the-middle là kỹ thuật giải một bài toán bằng cách chia các lựa chọn thành hai nhóm, liệt kê kết quả trung gian của từng nhóm rồi ghép hai phía để tìm lời giải. Thay vì duyệt mọi tổ hợp của \(n\) phần tử, ta thường chỉ cần liệt kê khoảng \(2^{n/2}\) khả năng ở mỗi nửa.

Đổi lại, thuật toán phải lưu một tập kết quả trung gian lớn. Với bài toán subset sum, vét cạn có thể dùng thời gian \(O(2^n)\) và bộ nhớ phụ nhỏ, còn meet-in-the-middle thường giảm thời gian xuống \(O(n2^{n/2})\) với bộ nhớ \(O(2^{n/2})\).

Đây là một ví dụ điển hình của **đánh đổi thời gian và bộ nhớ**: thuật toán làm ít công việc hơn bằng cách ghi nhớ kết quả trung gian. Bài học này giải thích nguyên lý, chứng minh tính đúng đắn, phân tích chi phí theo cách chia, rồi xem cách điều chỉnh khi bộ nhớ bị giới hạn.

## 1. Ý tưởng meet-in-the-middle

Giả sử một bài toán có \(n\) lựa chọn nhị phân. Nếu thử mọi tập con, số trường hợp là:

\[
2^n
\]

Ta chia các lựa chọn thành hai nhóm:

\[
A=A_1\cup A_2,\qquad
A_1\cap A_2=\varnothing
\]

với kích thước:

\[
|A_1|=n_1,\qquad |A_2|=n_2,\qquad n_1+n_2=n
\]

Mỗi nửa có số tập con lần lượt là \(2^{n_1}\) và \(2^{n_2}\). Ta liệt kê kết quả của từng nửa, lưu một hoặc cả hai danh sách, rồi tìm cách ghép hai kết quả để thỏa điều kiện bài toán.

Nếu chia cân bằng:

\[
n_1\approx n_2\approx\frac n2
\]

thì số kết quả mỗi phía chỉ khoảng:

\[
2^{n/2}
\]

Thay vì xét \(2^n\) tổ hợp trực tiếp, ta xử lý hai danh sách có kích thước \(2^{n/2}\). Số mũ giảm một nửa, nhưng bộ nhớ tăng theo kích thước danh sách được lưu.

## 2. Bài toán mẫu: Subset Sum

Cho \(n\) số nguyên:

\[
a_1,a_2,\ldots,a_n
\]

và một mục tiêu \(T\). Cần xác định có tồn tại tập chỉ số \(S\subseteq\{1,\ldots,n\}\) sao cho:

\[
\sum_{i\in S}a_i=T
\]

Mỗi phần tử hoặc được chọn hoặc không được chọn, nên có \(2^n\) tập con.

### Vét cạn

Một thuật toán đơn giản liệt kê mọi tập con, tính tổng rồi so sánh với \(T\).

Nếu tính lại tổng từ đầu cho mỗi tập con, thời gian có thể là \(O(n2^n)\). Nếu duyệt theo cây quyết định hoặc mã Gray để cập nhật tổng bằng một phép cộng/trừ khi đổi một lựa chọn, có thể đạt \(O(2^n)\) thời gian.

Duyệt đệ quy theo từng phần tử chỉ cần lưu trạng thái hiện tại và độ sâu tối đa \(n\), nên bộ nhớ phụ là \(O(n)\).

### Meet-in-the-middle

Chia dãy thành hai nửa:

\[
L=\{a_1,\ldots,a_{n_1}\},\qquad
R=\{a_{n_1+1},\ldots,a_n\}
\]

Với mỗi tập con của \(L\), tính tổng và lưu vào danh sách \(S_L\). Làm tương tự cho \(R\), tạo danh sách \(S_R\).

Mọi tập con của toàn bộ dãy có thể viết duy nhất thành hợp của một tập con bên trái và một tập con bên phải. Vì vậy, tổng của nó có dạng:

\[
x+y,\qquad x\in S_L,\quad y\in S_R
\]

Bài toán trở thành tìm hai tổng thỏa:

\[
\boxed{x+y=T}
\]

hay tương đương tìm \(y=T-x\).

## 3. Thuật toán với danh sách tổng đã sắp xếp

Một cách triển khai xác định là:

1. Sinh mọi tổng tập con của nửa trái và nửa phải.
2. Sắp xếp hai danh sách tổng.
3. Dùng hai con trỏ để tìm cặp có tổng bằng \(T\).

Pseudocode:

~~~text
MEET-IN-THE-MIDDLE-SUBSET-SUM(a, T):
    chia a thành L và R
    SL = mọi tổng tập con của L
    SR = mọi tổng tập con của R

    sắp xếp SL tăng dần
    sắp xếp SR tăng dần

    i = 0
    j = len(SR) - 1

    while i < len(SL) and j >= 0:
        x = SL[i]
        y = SR[j]

        if x + y == T:
            return TRUE
        else if x + y < T:
            i = i + 1
        else:
            j = j - 1

    return FALSE
~~~

Hai con trỏ hoạt động vì cả hai danh sách đã được sắp xếp:

- Nếu \(x+y<T\), \(y\) đang là phần tử lớn nhất còn lại ở danh sách phải. Với \(x\) hiện tại, mọi \(y'\) còn lại đều không lớn hơn \(y\), nên không thể tạo tổng bằng \(T\); loại \(x\) bằng cách tăng \(i\).
- Nếu \(x+y>T\), \(x\) đang là phần tử nhỏ nhất còn lại ở danh sách trái. Với \(y\) hiện tại, mọi \(x'\) còn lại đều không nhỏ hơn \(x\), nên không thể tạo tổng bằng \(T\); loại \(y\) bằng cách giảm \(j\).
- Nếu \(x+y=T\), đã tìm được một tập con thỏa mãn.

Mỗi bước tăng \(i\) hoặc giảm \(j\), nên phần tìm kiếm sau khi sắp xếp tốn:

\[
O(|S_L|+|S_R|)
\]

## 4. Chứng minh tính đúng đắn

Ta chứng minh thuật toán trả YES khi và chỉ khi tồn tại tập con có tổng bằng \(T\).

### Nếu thuật toán trả YES

Thuật toán tìm được \(x\in S_L\) và \(y\in S_R\) sao cho:

\[
x+y=T
\]

Theo cách xây dựng danh sách, \(x\) là tổng của một tập con \(L'\subseteq L\), còn \(y\) là tổng của một tập con \(R'\subseteq R\).

Hai nửa không giao nhau, nên \(L'\cup R'\) là một tập con của toàn bộ đầu vào. Tổng của tập này bằng \(x+y=T\). Do đó, câu trả lời YES là đúng.

### Nếu tồn tại tập con có tổng bằng T

Giả sử có tập con \(S\) thỏa:

\[
\sum_{i\in S}a_i=T
\]

Tách \(S\) thành:

\[
S_L=S\cap L,\qquad S_R=S\cap R
\]

Đặt:

\[
x=\sum_{a_i\in S_L}a_i,\qquad
y=\sum_{a_i\in S_R}a_i
\]

Ta có \(x\in S_L\) và \(y\in S_R\) theo nghĩa hai tổng này xuất hiện trong danh sách tổng tập con tương ứng, đồng thời:

\[
x+y=T
\]

Vì vậy, một cặp tổng hợp lệ tồn tại trong hai danh sách. Thuật toán hai con trỏ duyệt danh sách đã sắp xếp và không bỏ qua cặp có tổng mục tiêu: mỗi bước loại bỏ một phía không thể tạo nghiệm với các phần tử còn lại. Do đó, thuật toán sẽ tìm thấy cặp này và trả YES.

Hai chiều đều đúng, nên thuật toán chính xác.

## 5. Phân tích thời gian và bộ nhớ

Gọi kích thước hai nửa là \(n_1,n_2\), với \(n_1+n_2=n\).

Số tổng tập con:

\[
|S_L|=2^{n_1},\qquad
|S_R|=2^{n_2}
\]

### Sinh tổng tập con

Nếu tính mỗi tổng từ đầu bằng cách quét tối đa \(n_i\) phần tử, chi phí là:

\[
O(n_1 2^{n_1}+n_2 2^{n_2})
\]

Có thể sinh tổng bằng đệ quy hoặc mã Gray để cập nhật tổng giữa các tập con, giảm công việc tạo tổng xuống \(O(2^{n_i})\) phép cập nhật sau khi khởi tạo. Cách cài đặt cụ thể quyết định hệ số và chi phí phụ.

### Sắp xếp

Sắp xếp hai danh sách tốn:

\[
O(2^{n_1}n_1+2^{n_2}n_2)
\]

### Ghép hai danh sách

Hai con trỏ duyệt tối đa tổng số phần tử của hai danh sách:

\[
O(2^{n_1}+2^{n_2})
\]

### Tổng thời gian

Với cách sinh tổng đơn giản và sắp xếp, thời gian tổng quát là:

\[
O(n_1 2^{n_1}+n_2 2^{n_2})
\]

Nếu chia cân bằng \(n_1,n_2\approx n/2\), ta có:

\[
\boxed{T(n)=O(n2^{n/2})}
\]

Bộ nhớ để lưu hai danh sách tổng là:

\[
S(n)=O(2^{n_1}+2^{n_2})
\]

Với cách chia cân bằng:

\[
\boxed{S(n)=O(2^{n/2})}
\]

Đây là điểm đánh đổi chính: giảm số mũ thời gian từ \(n\) xuống gần \(n/2\), đổi lại phải lưu một lượng kết quả trung gian tăng theo hàm mũ.

## 6. Vì sao chia cân bằng thường tốt nhất?

Với hai nửa có kích thước \(n_1,n_2\), tổng số kết quả cần xử lý có dạng:

\[
2^{n_1}+2^{n_2}
\]

Với tổng \(n_1+n_2=n\) cố định, biểu thức này nhỏ nhất khi hai số gần bằng nhau. Nếu một nửa lớn hơn nhiều, số tập con của nửa lớn sẽ chi phối thời gian và bộ nhớ.

Ví dụ:

| Cách chia \(n=40\) | Số tổng ở nửa 1 | Số tổng ở nửa 2 |
|---|---:|---:|
| 20 + 20 | \(2^{20}\) | \(2^{20}\) |
| 15 + 25 | \(2^{15}\) | \(2^{25}\) |
| 10 + 30 | \(2^{10}\) | \(2^{30}\) |

Chia 20 + 20 cân bằng hơn nhiều. Tuy nhiên, nếu bộ nhớ bị giới hạn, ta có thể cố ý chọn một nửa nhỏ để lưu và một nửa lớn để duyệt tuần tự. Khi đó thời gian tăng nhưng bộ nhớ giảm.

## 7. Đánh đổi khi chỉ lưu một nửa

Không nhất thiết phải lưu cả hai danh sách tổng.

Một cách khác:

1. Sinh tất cả tổng của nửa \(R\).
2. Sắp xếp và lưu \(S_R\).
3. Duyệt từng tập con của \(L\), tính tổng \(x\).
4. Tìm \(T-x\) trong \(S_R\) bằng tìm kiếm nhị phân.

Nếu hai nửa cân bằng:

- Sinh và sắp xếp \(S_R\): \(O(n2^{n/2})\).
- Duyệt \(2^{n/2}\) tổng bên trái.
- Mỗi lần tìm kiếm nhị phân tốn \(O(\log 2^{n/2})=O(n)\).

Tổng thời gian vẫn là:

\[
O(n2^{n/2})
\]

Bộ nhớ chỉ cần lưu một danh sách:

\[
O(2^{n/2})
\]

Cách này phù hợp khi không muốn lưu đồng thời hai danh sách. Nó cũng cho phép duyệt nửa còn lại theo luồng, chỉ giữ một tổng hiện tại.

Nếu cần truy vết tập con tạo ra tổng, mỗi mục trong danh sách có thể lưu thêm bitmask hoặc con trỏ về trạng thái cha. Phần thông tin truy vết làm tăng bộ nhớ trên mỗi mục; cần tính nó vào dung lượng thực tế.

## 8. Chọn kích thước nửa theo giới hạn bộ nhớ

Giả sử chỉ có thể lưu tối đa \(M\) tổng trung gian. Nếu lưu danh sách của nửa có \(n_2\) phần tử, cần:

\[
2^{n_2}\leq M
\]

Suy ra:

\[
n_2\leq\lfloor\log_2 M\rfloor
\]

Ta có thể chọn nửa lưu trữ lớn nhất mà bộ nhớ cho phép, còn nửa kia được duyệt tuần tự. Nếu \(M\) đủ lớn để lưu một nửa cân bằng, chọn \(n_2\approx n/2\) cho thời gian tốt. Nếu \(M\) nhỏ hơn, phải chọn \(n_2\) nhỏ hơn và chấp nhận nửa còn lại lớn hơn.

Mô hình gần đúng:

\[
T(n,n_2)=O(2^{n_2}n_2+2^{n-n_2}(n+n_2))
\]

với cách sắp xếp danh sách lưu và tìm kiếm nhị phân cho mỗi tổng phía còn lại. Bộ nhớ:

\[
S(n,n_2)=O(2^{n_2})
\]

Khi \(n_2\) giảm, bộ nhớ giảm theo hàm mũ nhưng số lần truy vấn trên nửa còn lại tăng theo hàm mũ.

## 9. Ví dụ với 40 phần tử

Giả sử có 40 số nguyên và cần kiểm tra có tập con nào đạt tổng \(T\).

Vét cạn phải xem xét:

\[
2^{40}\approx1.10\times10^{12}
\]

tập con.

Meet-in-the-middle chia thành hai nửa, mỗi nửa có 20 phần tử. Mỗi phía có:

\[
2^{20}=1,048,576
\]

tổng tập con.

Nếu lưu một triệu tổng dưới dạng số nguyên 64-bit, riêng dữ liệu số chiếm khoảng:

\[
1,048,576\times8\approx8\text{ MiB}
\]

Bộ nhớ thực tế còn có chi phí cấu trúc mảng, chỉ số, đối tượng và thông tin truy vết nếu dùng. Dù vậy, quy mô này thường khả thi hơn nhiều so với việc duyệt \(2^{40}\) trường hợp.

Đổi lại, ta phải sinh, sắp xếp và tìm kiếm trong các danh sách lớn. Nếu \(n\) tăng lên 60, mỗi nửa đã có \(2^{30}\) tổng, có thể vượt xa bộ nhớ khả dụng.

Meet-in-the-middle mở rộng giới hạn đầu vào đáng kể nhưng không biến một bài toán hàm mũ thành đa thức.

## 10. Ví dụ khác: 4SUM trên một dãy

Bài toán 4SUM cho \(n\) số và một mục tiêu \(T\). Cần tìm bốn chỉ số phân biệt \(i,j,k,l\) sao cho:

\[
a_i+a_j+a_k+a_l=T
\]

Vét cạn thử mọi bộ bốn có chi phí \(O(n^4)\).

Meet-in-the-middle chia tổng thành hai cặp:

\[
a_i+a_j=T-(a_k+a_l)
\]

Ta sinh các tổng cặp \((a_i+a_j)\) và lưu kèm hai chỉ số. Có \(O(n^2)\) cặp. Sau đó, với mỗi cặp ở phía kia, tìm tổng bù trong danh sách đã sắp xếp hoặc bảng băm.

- Sắp xếp danh sách tổng cặp: \(O(n^2\log n)\).
- Tìm các tổng bù bằng tìm kiếm nhị phân: \(O(n^2\log n)\).
- Bộ nhớ: \(O(n^2)\).

Một bảng băm có thể cho thời gian kỳ vọng \(O(n^2)\), nhưng cần lưu ý giả định hiệu năng hash và kiểm tra các chỉ số không trùng nhau.

Khi dùng danh sách tổng cặp, phải lưu chỉ số gốc để loại các trường hợp dùng lại cùng phần tử. Nếu chỉ lưu giá trị tổng, thuật toán có thể nhận nhầm một nghiệm không hợp lệ.

Lưu ý về cận thời gian: tìm kiếm nhị phân trả về một ứng viên có tổng bù, nhưng ứng viên đó có thể dùng chung chỉ số với cặp đang xét. Nếu các tổng trùng nhau, phải tìm một cặp rời nhau trong nhóm có cùng tổng; quét nhóm một cách ngây thơ có thể làm tăng worst-case. Vì vậy, cận \(O(n^2\log n)\) chỉ áp dụng khi cấu trúc nhóm và phép tìm cặp rời nhau được triển khai với chi phí đã chứng minh.

Một biến thể đơn giản tránh hẳn điều kiện chỉ số trùng là 4SUM trên bốn dãy riêng biệt. Cho \(A,B,C,D\), mỗi dãy có \(n\) phần tử, và cần tìm \(a\in A,b\in B,c\in C,d\in D\) sao cho \(a+b+c+d=T\). Sinh hai danh sách:

\[
S_{AB}=\{a+b:a\in A,b\in B\},\qquad
S_{CD}=\{c+d:c\in C,d\in D\}
\]

Mỗi danh sách có \(n^2\) phần tử. Sắp xếp chúng rồi dùng hai con trỏ tìm \(x+y=T\). Hai cặp luôn lấy từ các dãy khác nhau, nên chỉ số tự động rời nhau. Thời gian là \(O(n^2\log n)\), bộ nhớ \(O(n^2)\).

## 11. Dùng bảng băm thay cho sắp xếp

Trong subset sum, có thể lưu các tổng của nửa phải trong một tập hash. Với mỗi tổng \(x\) bên trái, kiểm tra xem \(T-x\) có trong tập hay không.

Nếu thao tác hash có thời gian kỳ vọng \(O(1)\), thời gian kỳ vọng sau khi sinh danh sách là:

\[
O(2^{n_1}+2^{n_2})
\]

và bộ nhớ:

\[
O(2^{n_2})
\]

Ưu điểm là không cần sắp xếp. Nhược điểm:

- Cận kỳ vọng dựa trên giả định phân bố hash phù hợp.
- Bảng hash thường có hệ số bộ nhớ lớn hơn mảng số nguyên đã sắp xếp.
- Worst-case của một số triển khai hash có thể kém hơn.
- Nếu cần liệt kê mọi nghiệm hoặc đếm số cách, phải lưu số lần xuất hiện của mỗi tổng thay vì chỉ lưu sự tồn tại.

Sắp xếp thường cho cận xác định rõ ràng và thuận tiện khi cần duyệt hai con trỏ.

## 12. Kết hợp với quy hoạch động và các kỹ thuật khác

Meet-in-the-middle không thay thế mọi thuật toán quy hoạch động. Nó phù hợp khi số phần tử \(n\) là tham số nhỏ vừa phải, còn giá trị mục tiêu hoặc tổng trọng số có thể rất lớn.

Ví dụ subset sum:

- Quy hoạch động theo tổng mục tiêu có thể tốn \(O(nT)\) thời gian và \(O(T)\) bộ nhớ.
- Meet-in-the-middle có thời gian khoảng \(O(n2^{n/2})\) và bộ nhớ \(O(2^{n/2})\).

Với subset sum có các số nguyên không âm, nếu \(T\) nhỏ, quy hoạch động thường phù hợp hơn. Nếu \(T\) rất lớn nhưng \(n\) khoảng vài chục, meet-in-the-middle có thể tốt hơn. Nếu có số âm, miền tổng cần được dịch chỉ số hoặc biểu diễn bằng một khoảng tổng phù hợp.

Có thể so sánh:

| Đặc điểm đầu vào | Hướng tiếp cận thường phù hợp |
|---|---|
| \(T\) nhỏ, \(n\) lớn hơn | Quy hoạch động theo tổng |
| \(n\) nhỏ vừa phải, \(T\) rất lớn | Meet-in-the-middle |
| \(n\) rất nhỏ | Vét cạn |
| Cần nghiệm tối ưu và có cận nhánh tốt | Branch and bound |
| Cần xử lý nhiều truy vấn cùng dữ liệu | Tiền xử lý và lưu kết quả trung gian |

Không có một kỹ thuật luôn tốt nhất. Cần xét cả \(n\), miền giá trị, giới hạn bộ nhớ và số truy vấn cần trả lời.

## 13. Khi bộ nhớ không đủ

Nếu danh sách \(2^{n/2}\) phần tử vượt quá RAM, có một số hướng xử lý:

- **Giảm kích thước nửa lưu:** dùng phép chia không cân bằng, chấp nhận tăng thời gian.
- **Sinh theo khối:** tạo một phần tổng, xử lý rồi giải phóng trước khi sinh phần tiếp theo; cần thiết kế cách ghép để không bỏ sót cặp.
- **Sắp xếp ngoài (external sorting):** lưu các đoạn đã sắp trên đĩa rồi trộn; đổi bộ nhớ RAM lấy I/O.
- **Dùng biểu diễn gọn:** lưu số nguyên cố định độ rộng, bitmask hoặc cấu trúc mảng thay cho đối tượng có overhead lớn.
- **Dùng thuật toán time-space tradeoff chuyên biệt:** với subset sum, Schroeppel–Shamir có thể đạt thời gian \(O(2^{n/2})\) và bộ nhớ \(O(2^{n/4})\) bằng cách chia thành bốn phần tư và sinh các tổng cặp theo thứ tự bằng cấu trúc heap. Cài đặt và chứng minh phức tạp hơn cách lưu đầy đủ hai nửa.

Không thể đơn giản chia danh sách thành các khối rồi chỉ so sánh từng khối tương ứng nếu chưa chứng minh mọi cặp tổng giữa các khối đều được xét. Một tối ưu bộ nhớ phải giữ tính đầy đủ của phép ghép.

## 14. Đánh giá chi phí thực tế

Khi chọn meet-in-the-middle, cần ước lượng số mục trung gian trước khi cài đặt.

Nếu lưu \(2^{n/2}\) tổng và mỗi mục chiếm \(b\) byte, dung lượng thô gần:

\[
M\approx b\cdot2^{n/2}
\]

Nếu lưu thêm bitmask \(n/2\) bit, chỉ số, trạng thái hoặc con trỏ, kích thước mỗi mục tăng. Cần tính cả dung lượng tạm khi sắp xếp, vì một số thuật toán sắp xếp cần bộ nhớ phụ.

Các câu hỏi thực tế:

1. Có thể lưu toàn bộ danh sách trong RAM không?
2. Số nguyên tổng có thể tràn kiểu dữ liệu đang dùng không?
3. Có cần lưu bitmask để khôi phục tập con không?
4. Sắp xếp tại chỗ hay cần mảng phụ?
5. Dùng hash hay binary search?
6. Có nhiều truy vấn với cùng một nửa dữ liệu để tái sử dụng tiền xử lý không?
7. Nếu dùng đĩa, chi phí đọc/ghi và trộn có chi phối thời gian không?

Với các tổng có thể vượt miền số nguyên 64-bit, cần dùng số nguyên độ chính xác tùy ý hoặc kiểu số phù hợp. Chi phí phép cộng và so sánh khi đó có thể phụ thuộc số bit của giá trị.

## 15. Quy trình thiết kế meet-in-the-middle

Có thể dùng quy trình sau:

1. Xác định tập lựa chọn và số khả năng \(2^n\) hoặc số tổ hợp tương ứng.
2. Tìm cách biểu diễn điều kiện nghiệm thành phép ghép hai phần, chẳng hạn \(x+y=T\).
3. Chọn cách chia \(n_1+n_2=n\); bắt đầu bằng chia cân bằng.
4. Xác định danh sách kết quả trung gian cần lưu và số mục tối đa.
5. Chọn cách sinh kết quả: đệ quy, mã Gray hoặc cập nhật tăng dần.
6. Chọn cách ghép: sắp xếp và hai con trỏ, binary search hoặc hash.
7. Chứng minh mọi nghiệm đều được biểu diễn thành một cặp kết quả trung gian.
8. Tính thời gian sinh, sắp xếp, truy vấn và bộ nhớ lưu trữ.
9. Kiểm tra trùng lặp, chỉ số không hợp lệ và tràn số.
10. Nếu bộ nhớ không đủ, thay đổi cách chia hoặc dùng xử lý theo khối có chứng minh đầy đủ.

Một thiết kế tốt phải chứng minh cả tính đúng đắn lẫn khả năng đáp ứng giới hạn tài nguyên.

## 16. Những lỗi thường gặp

**Cho rằng meet-in-the-middle biến bài toán hàm mũ thành đa thức.** Với subset sum, thời gian vẫn tăng theo \(2^{n/2}\), chỉ giảm số mũ.

**Chỉ tính thời gian mà quên bộ nhớ.** Danh sách tổng trung gian có thể lớn hơn khả năng RAM.

**Chia đôi nhưng không chứng minh cách ghép đầy đủ.** Phải chỉ ra mọi nghiệm toàn cục tương ứng với một cặp nghiệm con.

**Dùng hai con trỏ trên danh sách chưa sắp xếp.** Lập luận tăng/giảm con trỏ chỉ đúng khi hai danh sách đã được sắp xếp.

**Bỏ qua chỉ số gốc trong bài toán 4SUM.** Hai cặp tổng có thể dùng chung một phần tử, tạo nghiệm giả.

**Dùng hash rồi báo worst-case hằng số.** Hash thường cho thời gian kỳ vọng; cần nêu giả định và trường hợp xấu nhất.

**Tính lại tổng tập con từ đầu.** Có thể dùng đệ quy hoặc mã Gray để cập nhật tổng hiệu quả hơn.

**Không tính chi phí sắp xếp.** Sinh danh sách nhanh không có nghĩa toàn bộ thuật toán nhanh nếu bước sắp xếp chi phối.

**Lưu bitmask mà không tính thêm bộ nhớ.** Thông tin truy vết có thể làm tăng kích thước mỗi mục.

**Chia khối để giảm RAM nhưng bỏ sót cặp giữa các khối.** Mọi cặp có thể tạo nghiệm phải được xét hoặc được bao phủ bởi một cấu trúc ghép tương đương.

## 17. Tự kiểm tra

**Câu 1.** Nếu có \(n\) lựa chọn nhị phân, vét cạn phải xét bao nhiêu tập con?

**Gợi ý:** \(2^n\).

**Câu 2.** Khi chia đều thành hai nửa, mỗi phía có bao nhiêu tập con?

**Gợi ý:** Xấp xỉ \(2^{n/2}\).

**Câu 3.** Vì sao meet-in-the-middle có thể giải subset sum bằng cách tìm \(x+y=T\)?

**Gợi ý:** Mọi tập con toàn cục tách duy nhất thành tập con bên trái và bên phải; tổng toàn cục là tổng hai tổng con.

**Câu 4.** Với hai danh sách tổng đã sắp xếp, nếu \(x+y<T\), vì sao nên tăng con trỏ bên trái?

**Gợi ý:** \(y\) đang là phần tử lớn nhất còn lại ở danh sách phải; với \(x\) hiện tại không có \(y'\) nào còn lại tạo được tổng lớn hơn, nên loại \(x\) và tăng con trỏ trái.

**Câu 5.** Thời gian và bộ nhớ điển hình của subset sum meet-in-the-middle khi chia cân bằng là bao nhiêu?

**Gợi ý:** Thời gian \(O(n2^{n/2})\) với sinh/sắp xếp thông thường; bộ nhớ \(O(2^{n/2})\).

**Câu 6.** Nếu chỉ đủ bộ nhớ lưu một nửa danh sách tổng, có thể ghép như thế nào?

**Gợi ý:** Lưu và sắp xếp một phía; duyệt tuần tự phía còn lại rồi tìm tổng bù bằng binary search.

**Câu 7.** Vì sao 4SUM cần lưu chỉ số của các cặp tổng?

**Gợi ý:** Để bảo đảm hai cặp không dùng lại cùng một phần tử đầu vào.

**Câu 8.** Khi nào quy hoạch động theo tổng có thể phù hợp hơn meet-in-the-middle?

**Gợi ý:** Khi tổng mục tiêu \(T\) nhỏ, vì chi phí \(O(nT)\) có thể thấp hơn việc lưu \(2^{n/2}\) tổng.

