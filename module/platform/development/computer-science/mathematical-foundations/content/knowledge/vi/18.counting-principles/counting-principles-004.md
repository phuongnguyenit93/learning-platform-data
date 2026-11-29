# Đếm phần bù và tránh đếm trực tiếp phức tạp

Những điều kiện như “có ít nhất một”, “không xảy ra trường hợp cấm” hoặc “không phải tất cả đều giống nhau” thường làm cách đếm trực tiếp phải chia nhiều trường hợp. Khi đó, phần đối tượng không thỏa yêu cầu đôi khi lại có cấu trúc đơn giản hơn.

Ví dụ, muốn đếm mã bốn chữ số có ít nhất một chữ số 0, ta có thể chia theo số lần và vị trí xuất hiện của 0. Một cách ngắn hơn là đếm toàn bộ mã, rồi trừ các mã không có chữ số 0 nào.

**Đếm phần bù** dựa trên ý tưởng đó. Phần quan trọng là chọn đúng tập nền, phủ định đúng điều kiện và đếm mỗi đối tượng bị loại đúng một lần.

Sau bài học này, bạn có thể:

- Lập công thức đếm phần bù trong một tập hữu hạn.
- Chuyển điều kiện “ít nhất”, “mọi”, “và”, “hoặc” thành điều kiện phủ định chính xác.
- Chọn tập nền đã chứa những ràng buộc bắt buộc.
- Tránh đếm trùng khi phần bù gồm nhiều loại vi phạm.
- Nhận ra trường hợp phần bù giúp đơn giản hóa và trường hợp cách trực tiếp vẫn thuận tiện hơn.

## 1. Công thức cơ bản và lý do đúng

Gọi \(U\) là một tập hữu hạn các đối tượng đang xét. Gọi \(S\subseteq U\) là tập cần đếm. Phần bù của \(S\) trong \(U\) là:

$$
B=U\setminus S.
$$

Hai tập \(S\), \(B\) có hai tính chất:

$$
S\cap B=\varnothing,
\qquad
S\cup B=U.
$$

Vì vậy:

$$
|U|=|S|+|B|,
$$

suy ra:

$$
\boxed{|S|=|U|-|B|}.
$$

Nếu \(S=\{x\in U\mid P(x)\}\), thì:

$$
B=\{x\in U\mid\neg P(x)\}.
$$

Một đối tượng trong \(U\) hoặc thỏa \(P\), hoặc không thỏa \(P\), và không thể đồng thời thuộc cả hai phía. Đó là cơ sở của phép trừ.

### 1.1. Phần bù luôn phụ thuộc tập nền

“Không có chữ số 0” trong tập mã độ dài 4 khác với “không có chữ số 0” trong tập số nguyên có bốn chữ số. Những đối tượng được phép xuất hiện ở vị trí đầu đã khác nhau.

Không nên nói riêng “lấy phần bù” mà chưa xác định phần bù trong tập nào. Nếu tập nền là mọi chuỗi với độ dài không giới hạn, nó còn có thể là tập vô hạn, không thích hợp để áp dụng trực tiếp phép trừ hai số lượng hữu hạn đang dùng.

## 2. Khi nào nên nghĩ đến phần bù?

Một dấu hiệu thuận lợi là yêu cầu có nhiều cách thỏa nhưng chỉ có một dạng vi phạm đơn giản.

| Điều kiện cần đếm | Điều kiện ở phần bù |
| --- | --- |
| Có ít nhất một ký tự 0 | Không có ký tự 0 nào |
| Có ít nhất hai ký tự 1 | Có 0 hoặc đúng 1 ký tự 1 |
| Mọi vị trí đều thỏa quy tắc | Có ít nhất một vị trí vi phạm |
| Có ít nhất một người từ nhóm \(A\) | Không chọn người nào từ \(A\) |
| Không phải mọi ký tự đều giống nhau | Mọi ký tự đều giống nhau |
| Không đi qua một điểm cấm | Có đi qua điểm đó |

Bảng này không nói rằng phần bù luôn dễ đếm. Chẳng hạn, “có đúng một chữ số 0” thường dễ đếm trực tiếp bằng cách chọn vị trí của 0. Phần bù của nó gồm cả trường hợp không có 0 và trường hợp có từ hai số 0 trở lên, có thể phức tạp hơn.

Cần so sánh cấu trúc của hai phía trước khi chọn cách làm.

## 3. Ví dụ cơ bản: mã có ít nhất một chữ số 0

Một mã gồm đúng bốn chữ số thập phân, cho phép lặp và cho phép chữ số đầu bằng 0.

Đặt:

$$
D=\{0,1,\ldots,9\},\qquad U=D^4.
$$

Tập cần đếm là các mã có ít nhất một chữ số 0.

### 3.1. Đếm toàn bộ

Mỗi vị trí có 10 lựa chọn, nên:

$$
|U|=10^4=10000.
$$

### 3.2. Đếm phần bù

Một mã không có chữ số 0 chỉ dùng \(\{1,\ldots,9\}\). Mỗi vị trí có 9 lựa chọn:

$$
|B|=9^4=6561.
$$

### 3.3. Lấy hiệu

$$
|S|=10^4-9^4=3439.
$$

Mỗi mã hoặc chứa ít nhất một số 0, hoặc không chứa số 0 nào. Hai trường hợp không giao nhau và bao phủ đúng tập mã độ dài 4.

### 3.4. Vì sao không chọn một vị trí cho 0 rồi nhân thẳng?

Nếu chọn một trong 4 vị trí để đặt 0 và để ba vị trí còn lại tùy ý, ta nhận \(4\cdot10^3=4000\) cách mô tả. Nhưng đó chưa phải số mã khác nhau:

- Mã `0123` được mô tả theo một vị trí chứa 0.
- Mã `0100` được mô tả theo ba vị trí chứa 0.
- Mã `0000` được mô tả theo bốn vị trí chứa 0.

Số lần biểu diễn không đồng đều, nên không thể dùng một phép chia cố định để sửa ngay. Đếm phần bù tránh việc phải phân loại theo số lượng số 0 xuất hiện.

### 3.5. “Ít nhất một” khác “đúng một”

Nếu yêu cầu đúng một chữ số 0, ta chọn vị trí của 0, rồi ba vị trí còn lại chỉ dùng chữ số khác 0:

$$
4\cdot9^3=2916.
$$

Đây là một bài toán khác. Các mã như `0000`, `1020` thuộc bài “ít nhất một” nhưng không thuộc bài “đúng một”.

## 4. Phủ định điều kiện bằng logic

Phần bù cần chứa chính xác những đối tượng không thỏa yêu cầu, không nhiều hơn và không ít hơn.

### 4.1. Các lượng từ

Nếu cần ít nhất một vị trí thỏa tính chất \(Q\):

$$
P(x)\equiv\exists i:\ Q(x_i),
$$

thì phủ định là:

$$
\neg P(x)\equiv\forall i:\ \neg Q(x_i).
$$

Ngược lại, nếu yêu cầu mọi vị trí đều thỏa \(Q\):

$$
P(x)\equiv\forall i:\ Q(x_i),
$$

thì phủ định là có ít nhất một vị trí không thỏa:

$$
\neg P(x)\equiv\exists i:\ \neg Q(x_i).
$$

Vì thế, phần bù của “mọi phần tử đều khác 0” là “có ít nhất một phần tử bằng 0”, không phải “mọi phần tử đều bằng 0”.

### 4.2. Các ngưỡng số lần xuất hiện

Nếu \(N(x)\) là số lần một tính chất xuất hiện, thì:

| Yêu cầu | Phủ định |
| --- | --- |
| \(N(x)\ge k\) | \(N(x)\le k-1\) |
| \(N(x)\le k\) | \(N(x)\ge k+1\) |
| \(N(x)=k\) | \(N(x)<k\) hoặc \(N(x)>k\) |

Các dạng trên dùng việc \(N(x)\) là số nguyên. Khi chuyển từ “ít nhất” sang phần bù, cần đổi cả chiều lẫn ngưỡng cho đúng.

### 4.3. Quy tắc De Morgan

Nếu mục tiêu là thỏa cả \(P\) và \(Q\):

$$
\neg(P\land Q)=(\neg P)\lor(\neg Q).
$$

Nếu mục tiêu là thỏa ít nhất một trong \(P,Q\):

$$
\neg(P\lor Q)=(\neg P)\land(\neg Q).
$$

Một lỗi thường gặp là phủ định “có 0 và có 1” thành “không có cả 0 lẫn 1”. Phủ định đúng là **không có 0 hoặc không có 1**, bao gồm cả hai loại thiếu và cả trường hợp thiếu đồng thời.

## 5. Ít nhất hai lần xuất hiện: phần bù là vài trường hợp nhỏ

Đếm chuỗi nhị phân độ dài \(n\ge0\) có ít nhất hai ký tự 1.

Tập nền:

$$
U=\{0,1\}^n,\qquad |U|=2^n.
$$

Phần bù gồm:

1. Không có ký tự 1: chỉ có chuỗi toàn 0, số lượng 1.
2. Có đúng một ký tự 1: chọn vị trí của nó, số lượng \(n\).

Hai trường hợp không giao nhau, nên:

$$
|B|=1+n.
$$

Vậy:

$$
\boxed{|S|=2^n-1-n}.
$$

Với \(n=4\), có \(16-1-4=11\) chuỗi. Với \(n=0\) hoặc \(n=1\), công thức đều cho 0, phù hợp vì chưa có đủ vị trí để chứa hai ký tự 1.

Điểm thuận lợi là không cần cộng riêng các trường hợp có 2, 3, 4, … ký tự 1. Các trường hợp bị loại chỉ có 0 hoặc 1 lần xuất hiện.

## 6. Chọn tập nền đã chứa những ràng buộc bắt buộc

Không nhất thiết phải lấy tập nền rộng nhất. Đôi khi nên đưa một số điều kiện vào \(U\), rồi chỉ dùng phần bù cho điều kiện còn lại.

### 6.1. Số nguyên bốn chữ số có ít nhất một chữ số 0

Chữ số đầu không được là 0. Tập nền có:

$$
|U|=9\cdot10^3=9000
$$

số nguyên bốn chữ số.

Phần bù trong tập nền này là các số không có chữ số 0, có \(9^4\) số. Vậy:

$$
|S|=9\cdot10^3-9^4=2439.
$$

Không được dùng \(10^4\) làm tổng, vì như vậy đã đưa cả các mã bắt đầu bằng 0 vào bài toán số nguyên bốn chữ số.

### 6.2. Mã bốn chữ số, kề nhau khác nhau và có ít nhất một số 0

Bây giờ cho phép chữ số đầu bằng 0, nhưng cấm hai chữ số kề nhau bằng nhau.

Chọn \(U\) là tập mã đã thỏa điều kiện kề nhau khác nhau. Ta có:

$$
|U|=10\cdot9^3=7290.
$$

Phần bù cần loại là mã **vừa kề nhau khác nhau, vừa không có số 0**. Chữ số đầu có 9 lựa chọn; mỗi chữ số sau có 8 lựa chọn khác chữ số trước:

$$
|B|=9\cdot8^3=4608.
$$

Do đó:

$$
|S|=10\cdot9^3-9\cdot8^3=2682.
$$

Nếu trừ \(9^4\), ta đã trừ cả nhiều mã không thuộc \(U\), chẳng hạn `1111`. Phần bị trừ phải là một tập con của đúng tập nền đã chọn.

### 6.3. Ba bài gần giống nhau nhưng có ba đáp án

| Đối tượng | Tổng trong tập nền | Phần bù | Kết quả |
| --- | --- | --- | --- |
| Mã dài 4 có ít nhất một số 0 | \(10^4\) | \(9^4\) | 3439 |
| Số nguyên bốn chữ số có ít nhất một số 0 | \(9\cdot10^3\) | \(9^4\) | 2439 |
| Mã dài 4, kề nhau khác nhau, có ít nhất một số 0 | \(10\cdot9^3\) | \(9\cdot8^3\) | 2682 |

Điều kiện ở vị trí đầu và điều kiện kề nhau thay đổi mô hình, nên không thể dùng một công thức chung mà bỏ qua chúng.

## 7. Phần bù có nhiều loại vi phạm: tránh trừ hai lần

Đếm mã bốn chữ số, cho phép lặp và cho phép 0 ở đầu, có ít nhất một chữ số 0 **và** ít nhất một chữ số 1.

Đặt:

- \(B_0\): mã không có chữ số 0.
- \(B_1\): mã không có chữ số 1.

Phần bù là \(B_0\cup B_1\). Ta có:

$$
|B_0|=9^4,\qquad |B_1|=9^4.
$$

Nhưng không được cộng thẳng hai số lượng này, vì mã không có cả 0 lẫn 1 nằm trong cả hai tập. Giao của chúng chỉ dùng 8 chữ số còn lại:

$$
|B_0\cap B_1|=8^4.
$$

Khi cộng \(|B_0|+|B_1|\), các mã trong giao bị đếm hai lần; trừ đi một lần giao để mỗi mã bị loại được tính đúng một lần:

$$
|B_0\cup B_1|=9^4+9^4-8^4.
$$

Vì vậy:

$$
|S|=10^4-2\cdot9^4+8^4=974.
$$

Đây là nguyên lý cộng trừ giao nhau cho hai tập. Đếm phần bù không tự loại bỏ vấn đề đếm trùng: nếu phần bù là một hợp, vẫn phải xử lý các giao.

Một cách khác là chia phần bù thành hai trường hợp không giao nhau: “không có 0” và “có 0 nhưng không có 1”. Cách chia này cũng cho cùng kết quả khi đếm đúng từng phần.

## 8. Chọn nhóm có ít nhất một thành viên đặc biệt

Có 8 người phân biệt, trong đó 3 người thuộc nhóm \(A\), 5 người không thuộc \(A\). Cần chọn một nhóm 3 người, không phân vai trò, có ít nhất một người thuộc \(A\).

Ký hiệu \(\binom nr\) là số nhóm \(r\) phần tử chọn từ \(n\) phần tử phân biệt, không xét thứ tự. Với \(0\le r\le n\):

$$
\binom nr=\frac{n!}{r!(n-r)!}.
$$

Nếu chọn trực tiếp, ta có thể chia thành nhóm có đúng 1, đúng 2 hoặc đúng 3 người từ \(A\). Phần bù chỉ có một dạng: không có người nào từ \(A\).

Tổng số nhóm:

$$
|U|=\binom83=56.
$$

Nhóm không có ai từ \(A\) phải chọn cả 3 người trong 5 người còn lại:

$$
|B|=\binom53=10.
$$

Vậy:

$$
|S|=\binom83-\binom53=46.
$$

Tổng quát, từ \(n\) người có \(k\) người thuộc một nhóm đặc biệt, số nhóm \(r\) người có ít nhất một người đặc biệt là:

$$
\binom nr-\binom{n-k}{r},
$$

với \(0\le k\le n\), \(0\le r\le n\), và quy ước \(\binom mr=0\) khi \(r>m\). Nếu \(r>n-k\), mọi nhóm \(r\) người buộc phải có người đặc biệt, nên phần bù bằng 0.

## 9. Đường đi tránh một điểm: đếm các đường đi qua nó

Xét lưới từ \((0,0)\) đến \((3,2)\). Mỗi bước chỉ được đi sang phải một đơn vị hoặc đi lên một đơn vị. Cần đếm đường đi không qua điểm \(P=(1,1)\).

Một đường đi được xác định bởi thứ tự của 3 bước phải và 2 bước lên. Tổng cộng có 5 bước; chọn 2 vị trí cho các bước lên:

$$
|U|=\binom52=10.
$$

Phần bù gồm những đường đi qua \(P\). Mỗi đường như vậy được tách duy nhất thành:

1. Đoạn từ \((0,0)\) đến \((1,1)\): có 1 bước phải, 1 bước lên, nên có \(\binom21=2\) cách.
2. Đoạn từ \((1,1)\) đến \((3,2)\): có 2 bước phải, 1 bước lên, nên có \(\binom31=3\) cách.

Ghép một đoạn đầu với một đoạn sau tạo đúng một đường đi qua \(P\). Vì chỉ được đi phải và đi lên, đường đi không quay lại \(P\) nhiều lần, nên cách tách không mơ hồ.

Số đường bị loại:

$$
|B|=2\cdot3=6.
$$

Vậy số đường tránh \(P\) là:

$$
10-6=4.
$$

Tập nền phải giữ đúng các quy tắc đi và điểm đích. Không thể lấy số chuỗi tùy ý của 5 hướng đi làm tổng rồi chỉ trừ những đường qua \(P\), vì nhiều chuỗi như vậy không đến đúng đích ngay từ đầu.

## 10. “Không phải tất cả” và “tất cả đều không” là hai yêu cầu khác nhau

Có ba đối tượng phân biệt A, B, C, ban đầu theo thứ tự `ABC`.

### 10.1. Có ít nhất một đối tượng đổi vị trí

Phần bù là không có đối tượng nào đổi vị trí, tức chỉ có cách giữ nguyên `ABC`. Tổng có \(3!=6\) thứ tự, nên số cần đếm là:

$$
3!-1=5.
$$

### 10.2. Không đối tượng nào ở vị trí cũ

Đây là điều kiện mạnh hơn. Với ba đối tượng, chỉ có `BCA`, `CAB`, tổng cộng 2 cách.

Phần bù lúc này là “có ít nhất một đối tượng ở vị trí cũ”, không phải chỉ có `ABC`. Chẳng hạn, `ACB` giữ A ở vị trí cũ nên phải bị loại, dù hai đối tượng còn lại đã đổi chỗ.

Do đó không được dùng \(n!-1\) cho bài yêu cầu mọi đối tượng đều rời vị trí cũ. Trước khi tính phần bù, cần viết rõ lượng từ của điều kiện gốc.

## 11. Trường hợp biên và các kiểm tra quan trọng

### 11.1. Chuỗi rỗng

Có đúng một chuỗi nhị phân độ dài 0: chuỗi rỗng. Nó không chứa ký tự 1, nên số chuỗi có ít nhất một ký tự 1 là:

$$
2^0-1=0.
$$

Công thức tổng quát \(2^n-1\) cho bài “có ít nhất một ký tự 1” đúng cả tại \(n=0\).

Nhưng công thức cho một bài khác có thể cần giới hạn miền. Ví dụ, với \(n\ge1\), số chuỗi nhị phân chứa cả 0 lẫn 1 là \(2^n-2\), do loại chuỗi toàn 0 và chuỗi toàn 1.

Tại \(n=0\), hai mô tả “toàn 0” và “toàn 1” cùng chỉ chuỗi rỗng, không phải hai đối tượng khác nhau. Công thức \(2^0-2=-1\) không đúng; đáp án thực tế là 0. Phải xét lại giao của các trường hợp ở biên hoặc nêu miền \(n\ge1\).

### 11.2. Không có đối tượng hợp lệ

Nếu chọn nhóm 0 người nhưng yêu cầu có ít nhất một người đặc biệt, đáp án là 0. Công thức phần bù cho:

$$
\binom n0-\binom{n-k}{0}=1-1=0.
$$

Nếu yêu cầu số lần xuất hiện vượt quá độ dài chuỗi, tập hợp lệ cũng rỗng.

### 11.3. Kết quả phải nằm trong tập nền

Vì \(S\subseteq U\):

$$
0\le|S|\le|U|.
$$

Một kết quả âm thường báo hiệu đã trừ thừa, dùng sai tập nền hoặc cộng các loại vi phạm có giao mà chưa điều chỉnh.

### 11.4. Thêm điều kiện không thể làm số kết quả tăng

Trên cùng tập nền mã bốn chữ số:

- “Có ít nhất một số 0” cho 3439 mã.
- “Có ít nhất một số 0 và ít nhất một số 1” cho 974 mã.

Điều kiện thứ hai mạnh hơn, nên kết quả nhỏ hơn hoặc bằng kết quả đầu. Nếu tính ra ngược lại, cần kiểm tra mô hình hoặc phép đếm.

## 12. Quy trình áp dụng phần bù

1. Mô tả đối tượng và quy tắc phân biệt kết quả, gồm thứ tự, lặp lại và điều kiện ở vị trí đầu.
2. Chọn tập nền hữu hạn \(U\), giữ lại những ràng buộc muốn áp dụng cho cả hai phía.
3. Viết điều kiện mục tiêu \(P\) và phủ định chính xác \(\neg P\).
4. Kiểm tra rằng tập bị loại \(B\) đúng là \(\{x\in U\mid\neg P(x)\}\).
5. Đếm \(|U|\), \(|B|\); nếu \(B\) gồm nhiều loại vi phạm, xử lý giao hoặc chia thành trường hợp không giao nhau.
6. Tính \(|U|-|B|\), rồi kiểm tra miền tham số và các trường hợp biên.

Một câu hỏi hữu ích ở bước 4 là: “Mọi đối tượng bị trừ có thực sự nằm trong tổng ban đầu không, và mọi đối tượng không hợp lệ đã bị trừ chưa?”

## 13. Bài tập tự kiểm tra

### Bài 1 — Ít nhất một ký tự

Có bao nhiêu chuỗi độ dài 5 trên \(\{A,B,C,D\}\) chứa ít nhất một ký tự A? Cho phép lặp.

### Bài 2 — Số nguyên và mã

Có bao nhiêu số nguyên dương có đúng ba chữ số thập phân chứa ít nhất một chữ số 0?

### Bài 3 — Ít nhất hai ký tự 1

Có bao nhiêu chuỗi nhị phân độ dài 4 chứa ít nhất hai ký tự 1? Hãy đếm qua phần bù.

### Bài 4 — Hai loại vi phạm có giao

Trong các số nguyên từ 1 đến 100, kể cả hai đầu, có bao nhiêu số không chia hết cho 4 và cũng không chia hết cho 6?

### Bài 5 — Tránh một điểm trên lưới

Đi từ \((0,0)\) đến \((2,2)\), chỉ đi phải hoặc lên. Có bao nhiêu đường không qua \((1,1)\)?

### Bài 6 — Đúng một hay ít nhất một?

Một người đếm mã bốn chữ số có đúng một số 0 bằng \(10^4-9^4\). Kết quả đó thực sự đếm những mã nào? Hãy sửa công thức cho yêu cầu đúng một số 0.

### Bài 7 — Điều kiện trên mọi phần tử

Phần bù của tập mảng độ dài \(n\) mà mọi phần tử đều khác 0 là gì? Vì sao không phải tập mảng toàn 0?

### Bài 8 — Kiểm tra miền công thức

Với bảng chữ cái ba ký tự, số chuỗi độ dài \(n\ge1\) có ít nhất hai ký tự phân biệt là \(3^n-3\). Giải thích công thức và cho biết có thể dùng nguyên công thức tại \(n=0\) hay không.

### Gợi ý và đáp án

**Bài 1.** Tổng có \(4^5\) chuỗi. Không có A thì mỗi vị trí chỉ dùng B, C, D, có \(3^5\) chuỗi. Kết quả:

$$
4^5-3^5=1024-243=781.
$$

**Bài 2.** Tổng số nguyên có ba chữ số là 900. Không có chữ số 0 thì ba vị trí đều dùng \(\{1,\ldots,9\}\), có \(9^3=729\) số. Kết quả \(900-729=171\).

**Bài 3.** Phần bù gồm chuỗi không có 1 và chuỗi có đúng một số 1, số lượng \(1+4=5\). Kết quả \(2^4-5=11\).

**Bài 4.** Phần bị loại là các số chia hết cho 4 hoặc 6. Có \(\lfloor100/4\rfloor=25\) số chia hết cho 4 và \(\lfloor100/6\rfloor=16\) số chia hết cho 6. Các số chia hết cho cả hai chính là bội của 12, có \(\lfloor100/12\rfloor=8\) số. Kết quả:

$$
100-(25+16-8)=67.
$$

**Bài 5.** Tổng có \(\binom42=6\) đường. Qua \((1,1)\) có \(\binom21\binom21=4\) đường. Vậy có \(6-4=2\) đường tránh điểm đó.

**Bài 6.** \(10^4-9^4\) đếm mã có ít nhất một số 0. Với đúng một số 0, chọn một trong 4 vị trí và cho ba vị trí còn lại 9 lựa chọn khác 0:

$$
4\cdot9^3=2916.
$$

**Bài 7.** Phần bù là các mảng có ít nhất một phần tử bằng 0. Một mảng như `(1, 0, 2)` đã vi phạm yêu cầu gốc nhưng không phải mảng toàn 0, nên chỉ loại các mảng toàn 0 sẽ bỏ sót nhiều trường hợp không hợp lệ.

**Bài 8.** Với \(n\ge1\), phần bù gồm đúng ba chuỗi hằng: toàn ký tự thứ nhất, toàn ký tự thứ hai hoặc toàn ký tự thứ ba. Vì vậy số cần tìm là \(3^n-3\). Tại \(n=0\), ba cách mô tả cùng chỉ một chuỗi rỗng, không phải ba đối tượng khác nhau. Đáp án là 0 và công thức đó không áp dụng tại biên này.

## 14. Những ý chính cần nhớ

- Đếm phần bù dùng \(|S|=|U|-|U\setminus S|\) trong một tập nền hữu hạn được xác định rõ.
- Phần bù của “ít nhất một” là “không có”; phần bù của “mọi” là “có ít nhất một trường hợp vi phạm”.
- Có thể chọn tập nền đã thỏa một số ràng buộc, nhưng mọi đối tượng bị trừ phải nằm trong tập nền ấy.
- Nếu phần bù gồm nhiều loại vi phạm, các loại có thể giao nhau. Cần tránh trừ một đối tượng nhiều lần.
- Phương pháp hữu ích khi phần không thỏa yêu cầu dễ đếm hơn phần thỏa; yêu cầu đúng một lần xuất hiện có thể thuận tiện hơn với cách đếm trực tiếp.
- Trường hợp chuỗi rỗng, nhóm rỗng và tham số nhỏ có thể làm những trường hợp tưởng là khác nhau trùng thành một đối tượng; luôn kiểm tra miền của công thức.