# Quy tắc cộng và các trường hợp rời nhau

Nhiều bài toán đếm trở nên đơn giản khi chia đối tượng cần đếm thành một số trường hợp nhỏ hơn. Ta đếm từng trường hợp rồi cộng kết quả. Tuy nhiên, phép cộng chỉ cho đúng tổng khi các trường hợp không đếm trùng nhau và không bỏ sót đối tượng nào.

Quy tắc cộng là nền tảng để đếm cấu hình, mã định danh, chuỗi, trạng thái chương trình và các nhánh của một mô hình tổ hợp. Kỹ năng quan trọng không chỉ là thực hiện phép cộng, mà là thiết kế cách phân chia sao cho mỗi đối tượng được đếm đúng một lần.

## 1. Phát biểu quy tắc cộng

Cho hai tập hữu hạn `A` và `B`. Nếu:

\[
A\cap B=\varnothing,
\]

thì:

\[
\boxed{|A\cup B|=|A|+|B|}.
\]

Ký hiệu \(|A|\) là số phần tử của `A`. Điều kiện \(A\cap B=\varnothing\) nói rằng `A` và `B` **rời nhau**: không phần tử nào thuộc đồng thời cả hai tập.

### Ví dụ đơn giản

Một hệ thống có:

- `8` tác vụ đang ở trạng thái `WAITING`.
- `5` tác vụ đang ở trạng thái `RUNNING`.

Nếu mỗi tác vụ có đúng một trạng thái hiện tại, hai nhóm rời nhau. Số tác vụ thuộc một trong hai trạng thái là:

\[
8+5=13.
\]

Điều kiện “đúng một trạng thái hiện tại” là lý do cho phép cộng trực tiếp. Nếu đang đếm các tác vụ từng chờ và từng chạy trong lịch sử, cùng một tác vụ có thể xuất hiện ở cả hai nhóm; khi đó dữ kiện có ý nghĩa khác.

## 2. Vì sao phải rời nhau?

Xét:

\[
A=\{1,2,3\},\qquad B=\{3,4\}.
\]

Ta có:

\[
|A|=3,\qquad |B|=2,
\]

nhưng:

\[
A\cup B=\{1,2,3,4\},
\qquad |A\cup B|=4.
\]

Cộng `3 + 2` cho `5` vì phần tử `3` đã được đếm hai lần.

Trong các tập hữu hạn, công thức tổng quát cho hai tập là:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Quy tắc cộng là trường hợp phần giao rỗng, nên không có phần đếm trùng cần trừ đi.

Một cách khác để xử lý giao nhau là sửa cách chia trường hợp:

\[
A\cup B=A\;\dot\cup\;(B\setminus A),
\]

trong đó ký hiệu \(\dot\cup\) nhấn mạnh hợp rời nhau. Khi đó:

\[
|A\cup B|=|A|+|B\setminus A|.
\]

Ta đếm tất cả phần tử của `A`, rồi chỉ đếm những phần tử của `B` chưa có trong `A`.

## 3. Mở rộng cho nhiều trường hợp

Nếu các tập hữu hạn \(A_1,\ldots,A_k\) **đôi một rời nhau**, tức:

\[
A_i\cap A_j=\varnothing\qquad(i\ne j),
\]

thì:

\[
\boxed{
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|
}.
\]

“Đôi một rời nhau” mạnh hơn việc tất cả các tập không có một phần tử chung.

### Không có giao chung vẫn có thể đếm trùng

Cho:

\[
A=\{1,2\},\quad B=\{2,3\},\quad C=\{3,4\}.
\]

Ta có:

\[
A\cap B\cap C=\varnothing,
\]

nhưng `A` giao `B` tại `2`, còn `B` giao `C` tại `3`. Vì vậy không được cộng trực tiếp ba lực lượng để tính số phần tử của hợp.

Điều cần kiểm tra là mỗi cặp trường hợp khác nhau có giao rỗng, không chỉ giao của toàn bộ các trường hợp.

## 4. Phân hoạch: mỗi đối tượng thuộc đúng một trường hợp

Giả sử \(\Omega\) là tập đối tượng cần đếm. Ta chia thành các lớp \(A_1,\ldots,A_k\).

Để dùng:

\[
|\Omega|=|A_1|+\cdots+|A_k|,
\]

cần hai tính chất:

1. **Bao phủ:** \(\Omega=A_1\cup\cdots\cup A_k\).
2. **Không trùng:** \(A_i\cap A_j=\varnothing\) nếu \(i\ne j\).

Cách chia như vậy thường được gọi là một phân hoạch, với các lớp không rỗng nếu dùng định nghĩa phân hoạch chặt chẽ. Trong lời giải đếm, cho phép giữ một số trường hợp rỗng cũng không gây vấn đề vì chúng đóng góp `0`.

Có thể kiểm tra hai tính chất bằng câu hỏi:

- Mỗi đối tượng hợp lệ đi vào ít nhất một trường hợp nào?
- Nó có thể đi vào hai trường hợp khác nhau không?

Khi cả hai đã được giải quyết, mỗi đối tượng được đếm đúng một lần.

### Bằng tổng chưa chứng minh được phân hoạch

Cho \(\Omega=\{a,b,c\}\), lấy:

\[
A=\{a,b\},\qquad B=\{b\}.
\]

Ta có \(|A|+|B|=3=|\Omega|\), nhưng `b` bị đếm hai lần và `c` bị bỏ sót. Hai sai sót tình cờ triệt tiêu trong tổng.

Vì vậy, kiểm tra con số tổng khớp nhau có ích, nhưng không thay thế lập luận bao phủ và rời nhau.

## 5. Từ “hoặc” có thể che giấu sự chồng lấn

Một câu như “chọn người biết Java hoặc Python” thường dùng “hoặc” theo nghĩa bao hàm: người biết cả hai vẫn thuộc tập cần đếm.

Nếu có:

- `20` người biết Java.
- `15` người biết Python.
- `7` người biết cả hai.

thì số người biết ít nhất một trong hai ngôn ngữ là:

\[
20+15-7=28.
\]

Có thể phân thành các trường hợp rời nhau:

| Trường hợp | Số người |
|---|---:|
| Biết Java, không biết Python | \(20-7=13\) |
| Biết Python, không biết Java | \(15-7=8\) |
| Biết cả hai | 7 |

Tổng vẫn là:

\[
13+8+7=28.
\]

Nếu đề bài yêu cầu biết **đúng một** trong hai ngôn ngữ, nhóm biết cả hai bị loại và kết quả là:

\[
13+8=21.
\]

Trước khi đếm, cần xác định “ít nhất một”, “đúng một” hay “một nhóm được gắn nhãn riêng” là đối tượng thực sự của bài toán.

## 6. Ví dụ: mã định danh có độ dài khác nhau

Một hệ thống cho phép mã định danh là chuỗi có độ dài `1` hoặc `2`, theo quy tắc:

- Ký tự đầu là một trong `26` chữ cái thường từ `a` đến `z`.
- Nếu có ký tự thứ hai, nó là một chữ cái thường hoặc một trong `10` chữ số.

Ta chia theo độ dài.

### Trường hợp 1: độ dài bằng 1

Có:

\[
26
\]

chuỗi.

### Trường hợp 2: độ dài bằng 2

Có `26` lựa chọn cho ký tự đầu và `36` lựa chọn cho ký tự sau, nên có:

\[
26\cdot36=936
\]

chuỗi.

Hai trường hợp rời nhau vì một chuỗi không thể đồng thời có độ dài `1` và độ dài `2`. Chúng cũng bao phủ mọi mã hợp lệ. Do đó tổng số mã là:

\[
26+936=962.
\]

Trong ví dụ này, phép nhân đếm các lựa chọn bên trong một trường hợp; phép cộng kết hợp các trường hợp thay thế nhau.

### Đếm chuỗi khác đếm giá trị số

Hai chuỗi `"7"` và `"07"` khác nhau vì độ dài và nội dung vị trí khác nhau. Nhưng nếu giải mã cả hai thành cùng số nguyên `7`, chúng có thể đại diện cho cùng một đối tượng sau giải mã.

Vì vậy, chia theo độ dài là rời nhau đối với tập chuỗi, nhưng chưa chắc rời nhau nếu mục tiêu là đếm các giá trị số được biểu diễn. Cần thống nhất đối tượng cần đếm trước khi áp dụng quy tắc cộng.

## 7. Ví dụ: sửa các trường hợp bị trùng

Xét các chuỗi gồm đúng hai chữ số thập phân, cho phép chữ số đầu là `0`. Cần đếm chuỗi bắt đầu bằng `1` hoặc kết thúc bằng `1`.

Đặt:

\[
A=\{\text{chuỗi bắt đầu bằng 1}\},
\]

\[
B=\{\text{chuỗi kết thúc bằng 1}\}.
\]

Ta có \(|A|=10\), \(|B|=10\). Nhưng chuỗi `"11"` nằm trong cả hai tập.

### Cách chia rời nhau

- Trường hợp thứ nhất: bắt đầu bằng `1`, có `10` chuỗi.
- Trường hợp thứ hai: kết thúc bằng `1` nhưng không bắt đầu bằng `1`, có `9` chuỗi.

Tổng:

\[
10+9=19.
\]

Hai trường hợp bao phủ yêu cầu vì chuỗi kết thúc bằng `1` hoặc đã thuộc nhóm bắt đầu bằng `1`, hoặc chưa thuộc nhóm đó. Điều kiện “không bắt đầu bằng `1`” loại chính xác phần chồng lấn.

## 8. Dùng một đặc trưng duy nhất để chia trường hợp

Một cách chia tốt thường dựa vào một thuộc tính mà mỗi đối tượng chỉ có đúng một giá trị:

- Độ dài của chuỗi.
- Ký tự đầu tiên.
- Số phần tử được chọn.
- Vị trí xuất hiện đầu tiên của một ký hiệu.
- Trạng thái hiện tại trong một tập trạng thái loại trừ nhau.

Về mặt hàm, nếu:

\[
c:\Omega\to\{1,\ldots,k\}
\]

gán cho mỗi đối tượng đúng một nhãn, đặt:

\[
A_i=\{x\in\Omega:c(x)=i\}.
\]

Các tập \(A_i\) tự động đôi một rời nhau và bao phủ \(\Omega\). Khi đó:

\[
|\Omega|=\sum_i|A_i|.
\]

Điểm cần làm là chọn một hàm phân loại rõ ràng, thay vì những tính chất có thể đúng đồng thời.

### “Vị trí đầu tiên” giúp tạo tính duy nhất

Đếm các chuỗi nhị phân độ dài `n` có ít nhất một bit `1`. Chia theo vị trí `k` của bit `1` đầu tiên.

Với \(1\le k\le n\):

- `k - 1` vị trí đầu bắt buộc là `0`.
- Vị trí `k` bắt buộc là `1`.
- `n - k` vị trí còn lại tùy ý.

Số chuỗi trong trường hợp `k` là:

\[
2^{n-k}.
\]

Mỗi chuỗi có ít nhất một bit `1` có đúng một vị trí xuất hiện đầu tiên, nên các trường hợp rời nhau. Tổng số chuỗi là:

\[
\sum_{k=1}^{n}2^{n-k}=2^n-1.
\]

Với `n = 0`, không có chuỗi nào thỏa yêu cầu; tổng rỗng bằng `0`, khớp \(2^0-1=0\).

Nếu chia theo “có bit `1` ở vị trí `k`” mà không thêm chữ “đầu tiên”, một chuỗi có nhiều bit `1` sẽ bị đếm ở nhiều trường hợp.

## 9. Quy tắc cộng tạo quan hệ truy hồi

Gọi \(f(n)\) là số chuỗi nhị phân độ dài `n` không chứa hai bit `1` liên tiếp.

Điều kiện đầu:

\[
f(0)=1,
\qquad f(1)=2.
\]

Ở đây `f(0) = 1` vì có đúng một chuỗi rỗng, và nó không vi phạm điều kiện. Không nên nhầm “độ dài bằng 0” với “không có đối tượng”.

Với \(n\ge2\), chia chuỗi hợp lệ theo đầu chuỗi.

### Trường hợp bắt đầu bằng 0

Bỏ bit `0` đầu, phần còn lại là một chuỗi hợp lệ độ dài `n - 1`. Ngược lại, thêm `0` vào đầu mọi chuỗi hợp lệ độ dài `n - 1` luôn cho một chuỗi hợp lệ.

Số chuỗi trong trường hợp này là:

\[
f(n-1).
\]

### Trường hợp bắt đầu bằng 1

Bit tiếp theo bắt buộc là `0`, nên chuỗi bắt đầu bằng `10`. Bỏ hai bit đó, còn một chuỗi hợp lệ độ dài `n - 2`. Ngược lại, thêm `10` vào đầu mọi chuỗi hợp lệ độ dài `n - 2` không tạo cặp `11` tại chỗ nối.

Số chuỗi trong trường hợp này là:

\[
f(n-2).
\]

Hai trường hợp rời nhau vì khác bit đầu và bao phủ mọi chuỗi nhị phân hợp lệ. Quy tắc cộng cho:

\[
\boxed{f(n)=f(n-1)+f(n-2)}\qquad(n\ge2).
\]

Ví dụ, với `n = 3`, các chuỗi hợp lệ là:

```text
000, 001, 010, 100, 101
```

Có `5` chuỗi, khớp \(f(2)+f(1)=3+2=5\).

Ví dụ này cho thấy một truy hồi đếm không chỉ đến từ quan sát số liệu: nó có thể được chứng minh bằng một phân chia rời nhau và các phép tương ứng rõ ràng.

## 10. Hợp có gắn nhãn khác hợp thông thường

Giả sử cùng một tên `"An"` xuất hiện trong danh sách lớp `A` và lớp `B`.

Nếu đếm **tên khác nhau**, tên đó chỉ được tính một lần trong hợp hai tập tên.

Nếu đếm **cặp gồm lớp và tên**, ta có hai đối tượng:

\[
(A,\text{An}),\qquad(B,\text{An}).
\]

Khi ấy nhãn lớp là một phần của đối tượng. Các nhóm cặp có nhãn `A` và nhãn `B` là rời nhau dù phần tên trùng nhau.

Đây là ý tưởng của hợp rời có gắn nhãn. Nó giải thích vì sao tổng kích thước hai danh sách có thể đúng khi đếm số bản ghi, nhưng sai khi đếm số giá trị duy nhất sau khi bỏ nhãn hoặc loại bản ghi trùng.

Trong xử lý dữ liệu, cần xác định đang đếm người, tên, bản ghi, lượt xuất hiện hay cặp dữ liệu có nhãn. Các đối tượng khác nhau dẫn tới các tập khác nhau.

## 11. Liên hệ với nhánh chương trình và thống kê trạng thái

Một cách phân loại có thứ tự:

```text
if conditionA(item):
    put item in groupA
else if conditionB(item):
    put item in groupB
else:
    put item in groupOther
```

Mỗi phần tử đi vào đúng một nhánh. Nhưng nhóm thứ hai thực chất là:

\[
B\setminus A,
\]

không phải toàn bộ tập các phần tử thỏa `conditionB`.

Nếu thay bằng hai câu `if` độc lập, cùng một phần tử có thể được đưa vào cả hai nhóm. Khi đó việc cộng số phần tử của các nhóm có thể đếm trùng.

### Kiểm tra báo cáo tổng hợp

Nếu mỗi yêu cầu có đúng một trạng thái trong:

```text
NEW, PROCESSING, DONE, FAILED
```

thì bốn lớp trạng thái tạo thành một phân hoạch của tập yêu cầu đang xét. Tổng số yêu cầu bằng tổng bốn bộ đếm, với điều kiện các bộ đếm cùng xét một tập dữ liệu và cùng một thời điểm logic.

Nếu đang đếm “đã từng ở trạng thái”, các lớp lịch sử có thể chồng lấn. Cũng không được cộng số người có các vai trò độc lập như quản trị, biên tập và kiểm duyệt để suy ra số người duy nhất nếu một người có thể giữ nhiều vai trò.

## 12. Những sai sót thường gặp

| Sai sót | Cách kiểm tra hoặc sửa |
|---|---|
| Cộng ngay khi thấy từ “hoặc” | Kiểm tra phần giao và nghĩa của yêu cầu |
| Chỉ chứng minh không trùng | Còn phải chứng minh không bỏ sót |
| Chỉ chứng minh bao phủ | Còn phải chứng minh mỗi đối tượng vào tối đa một trường hợp |
| Kiểm tra giao của tất cả tập là rỗng | Cần kiểm tra rời nhau từng cặp |
| Đếm chuỗi rồi báo số giá trị sau giải mã | Xác định lại đối tượng và quan hệ trùng nhau |
| Cộng các bộ đếm từ những thời điểm khác nhau | Thống nhất tập dữ liệu hoặc thời điểm đang xét |
| Quên chuỗi rỗng ở cơ sở | Đếm số đối tượng, không nhầm với độ dài đối tượng |

### Phân biệt cộng và nhân

- **Cộng:** chọn một trong các trường hợp thay thế nhau đã được làm rời nhau.
- **Nhân:** thực hiện nhiều bước lựa chọn liên tiếp, với số khả năng ở mỗi bước được xác định phù hợp.

Một bài toán có thể dùng cả hai. Điều quan trọng là giải thích từng phép toán bằng cấu trúc của đối tượng cần đếm, không dựa vào một từ khóa đơn lẻ trong đề.

## 13. Quy trình áp dụng

1. Viết rõ tập đối tượng \(\Omega\) cần đếm.
2. Chọn tiêu chí phân loại có giá trị xác định cho từng đối tượng.
3. Định nghĩa các trường hợp bằng điều kiện chính xác.
4. Chứng minh mọi đối tượng hợp lệ thuộc ít nhất một trường hợp.
5. Chứng minh không đối tượng nào thuộc hai trường hợp khác nhau.
6. Đếm từng trường hợp, kiểm tra thêm các tương ứng hoặc lựa chọn bên trong.
7. Cộng các kết quả.
8. Thử vài đầu vào nhỏ để phát hiện trường hợp thiếu hoặc bị trùng.

Nếu các trường hợp ban đầu chồng lấn, có thể thêm điều kiện loại trừ, chọn một đặc trưng duy nhất như “vị trí đầu tiên”, hoặc sử dụng công thức trừ phần giao thích hợp.

## 14. Bài tập tự luyện

### Bài 1: chia theo độ dài

Một mã là chuỗi gồm một hoặc hai chữ số thập phân, cho phép chữ số đầu là `0`. Có bao nhiêu mã khác nhau nếu đếm chuỗi? Nếu giải mã thành số nguyên, vì sao cách cộng theo độ dài cần được xem xét lại?

### Bài 2: phát hiện giao nhau

Trong các số nguyên từ `1` đến `30`, hãy đếm số chia hết cho `2` hoặc chia hết cho `3`. Chỉ rõ những số bị đếm trùng nếu cộng hai bộ đếm trực tiếp.

### Bài 3: sửa cách chia trường hợp

Đếm chuỗi nhị phân độ dài `4` có bit đầu bằng `1` hoặc bit cuối bằng `1`. Hãy tạo hai trường hợp rời nhau rồi cộng kết quả.

### Bài 4: chứng minh truy hồi

Gọi \(g(n)\) là số chuỗi độ dài `n` trên bảng chữ cái \(\{a,b\}\) kết thúc bằng `a` hoặc không chứa ký tự `a` nào. Với \(n\ge1\), hai trường hợp này có rời nhau không? Hãy đếm từng trường hợp và giải thích vì sao chúng bao phủ đúng yêu cầu.

### Bài 5: tổng bằng nhau vẫn chưa đủ

Hãy tự tạo một tập có `4` phần tử và hai nhóm có tổng kích thước bằng `4`, nhưng vừa có phần tử bị đếm trùng vừa có phần tử bị bỏ sót. Dùng ví dụ đó để giải thích vì sao cần chứng minh cấu trúc của cách phân loại.

## 15. Điều cần nắm vững

Quy tắc cộng cho phép cộng số phần tử của các trường hợp rời nhau. Khi dùng nó để đếm toàn bộ một tập, các trường hợp còn phải bao phủ tập ấy.

Một cách chia đáng tin cậy gán mỗi đối tượng hợp lệ vào đúng một trường hợp. Tư duy này nối trực tiếp tập hợp và logic với việc đếm cấu hình, xây truy hồi tổ hợp, thiết kế nhánh chương trình và kiểm tra báo cáo dữ liệu.