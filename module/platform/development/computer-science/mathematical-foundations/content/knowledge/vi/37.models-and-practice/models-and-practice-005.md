# Đếm cấu hình bằng nhiều phương pháp để đối chiếu

Trong khoa học máy tính, ta thường cần biết có bao nhiêu cấu hình có thể xuất hiện: số mã truy cập hợp lệ, số cách chọn nhóm kiểm thử, số lịch thực thi, số trạng thái của một hệ thống hoặc số cách phân bổ tài nguyên. Một kết quả đếm sai có thể khiến ta đánh giá thấp không gian tìm kiếm, bỏ sót trường hợp hoặc thiết kế thuật toán không đủ bao phủ.

Một bài toán đếm thường có thể giải bằng nhiều cách. Ta có thể xây dựng cấu hình từng bước, dùng hoán vị hoặc tổ hợp, đếm phần bù, áp dụng nguyên lý bao hàm–loại trừ, tìm một song ánh với tập hợp đã biết hoặc thiết lập hệ thức truy hồi. Đối chiếu các phương pháp là cách kiểm tra lập luận: mỗi cách nhìn làm rõ một khía cạnh khác nhau của cùng tập cấu hình.

Bài học này tập trung vào quy trình mô hình hóa, giải và kiểm tra một bài toán đếm bằng ít nhất hai phương pháp độc lập. Mục tiêu không chỉ là tính ra một con số, mà còn giải thích rõ mỗi cấu hình được tính đúng một lần và không có cấu hình hợp lệ nào bị bỏ sót.

## 1. Xác định chính xác cấu hình cần đếm

Trước khi chọn công thức, cần xác định đối tượng nào được xem là một cấu hình và khi nào hai cấu hình được coi là khác nhau.

Một cấu hình có thể là:

- Một dãy có thứ tự, ví dụ mã PIN gồm bốn chữ số.
- Một tập con, ví dụ nhóm gồm năm người.
- Một ánh xạ, ví dụ phân công mỗi tác vụ cho một máy chủ.
- Một đường đi, ví dụ chuỗi trạng thái trong đồ thị.
- Một chuỗi ký hiệu, ví dụ chuỗi bit hoặc chuỗi kiểm thử.

Các câu hỏi cần làm rõ:

1. **Có phân biệt thứ tự không?** Mã 1234 khác 4321, nhưng nhóm gồm Alice, Bình và Chi không khác nhóm gồm Chi, Alice và Bình.
2. **Có cho phép lặp không?** Một chữ số có thể xuất hiện nhiều lần hay chỉ được dùng một lần?
3. **Các đối tượng có được gắn nhãn không?** Hai máy chủ có vai trò khác nhau có được xem là hai lựa chọn khác nhau?
4. **Có ràng buộc nào?** Chẳng hạn ký tự đầu không được là 0, nhóm phải có ít nhất hai thành viên thuộc một loại, hoặc hai tác vụ không được đứng cạnh nhau.
5. **Đếm cấu hình hay đếm cách tạo cấu hình?** Nhiều quy trình tạo khác nhau có thể dẫn đến cùng một cấu hình.

Nếu bỏ qua những câu hỏi này, ta dễ dùng nhầm hoán vị thay cho tổ hợp, tính lặp nhiều lần hoặc bỏ sót ràng buộc.

## 2. Mô hình hóa bằng tập hợp và hàm

Gọi \(\Omega\) là tập tất cả cấu hình có thể xét. Tập cấu hình hợp lệ là:

\[
S=\{\omega\in\Omega:\omega\text{ thỏa các ràng buộc}\}.
\]

Mục tiêu của bài toán là tính lực lượng:

\[
|S|.
\]

Có hai cách tổ chức lập luận thường gặp:

- Đếm trực tiếp số phần tử của S.
- Đếm tập lớn hơn dễ tính rồi loại bỏ hoặc điều chỉnh các cấu hình không hợp lệ.

Một cách đếm trực tiếp tốt cần xác định được quy trình tạo cấu hình sao cho mỗi cấu hình hợp lệ xuất hiện đúng một lần. Nếu một cấu hình có thể được tạo theo nhiều thứ tự lựa chọn khác nhau, quy trình đó có thể đếm trùng.

Ví dụ, chọn ba người rồi ghi thứ tự chọn có thể tạo ra sáu dãy khác nhau cho cùng một nhóm ba người. Nếu bài toán chỉ quan tâm nhóm, ta phải loại bỏ sự khác biệt do thứ tự.

## 3. Nguyên lý cộng và nguyên lý nhân

### Nguyên lý cộng

Nếu một tập cấu hình được chia thành các trường hợp đôi một rời nhau \(S_1,S_2,\ldots,S_k\), thì:

\[
\boxed{|S_1\cup\cdots\cup S_k|
=|S_1|+\cdots+|S_k|}.
\]

Điều kiện quan trọng là các trường hợp không giao nhau. Nếu một cấu hình xuất hiện trong hai trường hợp, phép cộng đơn giản sẽ đếm trùng.

Ví dụ: một mã gồm đúng ba ký tự, hoặc toàn chữ cái hoa hoặc toàn chữ số. Nếu có 26 chữ cái hoa và 10 chữ số, số mã là:

\[
26^3+10^3=17\,576+1\,000=18\,576.
\]

Hai trường hợp rời nhau vì một chuỗi không thể đồng thời chỉ gồm chữ cái hoa và chỉ gồm chữ số.

### Nguyên lý nhân

Nếu một cấu hình được xây dựng qua k bước, và ở bước i có đúng \(n_i\) lựa chọn cho mỗi phần cấu hình đã xây dựng trước đó, thì tổng số cấu hình là:

\[
\boxed{n_1n_2\cdots n_k}.
\]

Ví dụ: một mã gồm bốn vị trí, mỗi vị trí chọn độc lập một chữ số từ 0 đến 9 và được phép lặp. Mỗi vị trí có 10 lựa chọn:

\[
10\cdot10\cdot10\cdot10=10^4=10\,000.
\]

Nếu số lựa chọn ở bước sau phụ thuộc vào lựa chọn trước, ta vẫn có thể dùng nguyên lý nhân bằng cách đếm số lựa chọn theo từng nhánh hoặc chia thành các trường hợp phù hợp. Không được nhân các số lựa chọn cố định nếu chúng không áp dụng cho mọi tiền tố.

## 4. Hoán vị và tổ hợp

### Hoán vị có thứ tự

Số cách chọn và sắp xếp k phần tử khác nhau từ n phần tử phân biệt là:

\[
\boxed{P(n,k)=\frac{n!}{(n-k)!}}.
\]

Khi sắp xếp toàn bộ n phần tử:

\[
P(n,n)=n!.
\]

Ví dụ, chọn chủ tịch, thư ký và thủ quỹ từ 8 người là bài toán có vai trò khác nhau:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

### Tổ hợp không xét thứ tự

Số cách chọn k phần tử từ n phần tử, không xét thứ tự, là:

\[
\boxed{\binom nk=\frac{n!}{k!(n-k)!}}.
\]

Ví dụ, chọn một nhóm ba người từ tám người:

\[
\binom83=56.
\]

Sự khác biệt giữa hai công thức là thứ tự. Với một nhóm gồm k người phân biệt, có \(k!\) cách sắp xếp nhóm đó; vì thế:

\[
P(n,k)=\binom nk k!.
\]

### Có lặp và không lặp

| Mô hình | Số cấu hình |
|---|---:|
| Dãy dài k, mỗi vị trí chọn một trong n ký hiệu, cho phép lặp | \(n^k\) |
| Dãy dài k, chọn ký hiệu không lặp và có xét thứ tự | \(P(n,k)\) |
| Chọn k phần tử không lặp, không xét thứ tự | \(\binom nk\) |
| Chọn k phần tử từ n loại, cho phép lặp, không xét thứ tự | \(\binom{n+k-1}{k}\) |

Cần xác định rõ mô hình trước khi áp dụng bảng. Chẳng hạn, mật khẩu là dãy có thứ tự; một nhóm người là tập không thứ tự.

## 5. Đếm mã có ràng buộc bằng nguyên lý nhân

**Bài toán.** Một mã có bốn chữ số thập phân. Chữ số đầu tiên không được là 0 và các chữ số không được lặp. Có bao nhiêu mã?

### Cách 1: Chọn từng vị trí

- Vị trí đầu có 9 lựa chọn: từ 1 đến 9.
- Vị trí thứ hai có 9 lựa chọn: còn 9 chữ số chưa dùng, kể cả 0.
- Vị trí thứ ba có 8 lựa chọn.
- Vị trí thứ tư có 7 lựa chọn.

Theo nguyên lý nhân:

\[
N=9\cdot9\cdot8\cdot7=4\,536.
\]

### Cách 2: Đếm tất cả rồi trừ mã bắt đầu bằng 0

Nếu không có ràng buộc chữ số đầu, số dãy bốn chữ số không lặp là:

\[
P(10,4)=10\cdot9\cdot8\cdot7=5\,040.
\]

Số dãy bắt đầu bằng 0 cố định chữ số đầu và sắp xếp ba chữ số khác nhau từ chín chữ số còn lại:

\[
P(9,3)=9\cdot8\cdot7=504.
\]

Do đó:

\[
N=P(10,4)-P(9,3)
=5\,040-504
=\boxed{4\,536}.
\]

Hai cách cho cùng kết quả. Cách thứ nhất làm rõ lựa chọn tại từng vị trí; cách thứ hai kiểm tra bằng tập toàn bộ trừ đi tập vi phạm điều kiện đầu tiên.

## 6. Đếm nhóm có điều kiện bằng cách chia trường hợp

**Bài toán.** Một nhóm kiểm thử gồm 4 người được chọn từ 6 lập trình viên và 4 kiểm thử viên. Nhóm phải có ít nhất 2 kiểm thử viên. Các thành viên trong nhóm không có thứ tự.

### Cách 1: Chia theo số kiểm thử viên

Nhóm hợp lệ có thể có 2, 3 hoặc 4 kiểm thử viên. Các trường hợp rời nhau:

- Đúng 2 kiểm thử viên và 2 lập trình viên:

\[
\binom42\binom62=6\cdot15=90.
\]

- Đúng 3 kiểm thử viên và 1 lập trình viên:

\[
\binom43\binom61=4\cdot6=24.
\]

- Đúng 4 kiểm thử viên:

\[
\binom44\binom60=1.
\]

Cộng ba trường hợp:

\[
N=90+24+1=\boxed{115}.
\]

### Cách 2: Đếm phần bù

Tổng số nhóm 4 người từ 10 người:

\[
\binom{10}{4}=210.
\]

Nhóm không hợp lệ có 0 hoặc 1 kiểm thử viên:

- Không có kiểm thử viên: \(\binom40\binom64=1\cdot15=15\).
- Có đúng 1 kiểm thử viên: \(\binom41\binom63=4\cdot20=80\).

Vậy:

\[
N=\binom{10}{4}-\binom64-\binom41\binom63
=210-15-80
=\boxed{115}.
\]

Hai cách đối chiếu cho kết quả giống nhau. Cách chia trường hợp đếm trực tiếp các nhóm hợp lệ; cách đếm phần bù thường gọn hơn khi số trường hợp không hợp lệ dễ mô tả.

## 7. Đếm phần bù

Nếu \(S\subseteq\Omega\), thì:

\[
\boxed{|S|=|\Omega|-|\Omega\setminus S|}.
\]

Đây là nguyên lý đếm phần bù. Nó đặc biệt hữu ích khi điều kiện hợp lệ khó đếm trực tiếp nhưng điều kiện vi phạm lại đơn giản.

Ví dụ, số chuỗi bit độ dài 8 có ít nhất một cặp bit 1 đứng cạnh nhau có thể được tính bằng:

\[
2^8-\text{số chuỗi không có hai bit 1 liên tiếp}.
\]

Ta sẽ tính số chuỗi không có hai bit 1 liên tiếp bằng truy hồi ở phần sau.

Một lưu ý: phần bù phải được lấy trong đúng tập vũ trụ \(\Omega\). Nếu vũ trụ đã áp dụng một số ràng buộc, không được trừ các cấu hình vi phạm ngoài phạm vi đó hoặc bỏ sót những trường hợp vi phạm.

## 8. Nguyên lý bao hàm–loại trừ

Khi các điều kiện vi phạm có thể chồng lấn, cộng số phần tử từng tập vi phạm sẽ đếm một cấu hình nhiều lần. Nguyên lý bao hàm–loại trừ hiệu chỉnh phần giao.

Với hai tập A và B:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|}.
\]

Với ba tập:

\[
\begin{aligned}
|A\cup B\cup C|
=&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

Ta cộng các tập riêng, trừ các giao đôi vì chúng đã bị tính hai lần, rồi cộng lại giao ba vì nó đã bị trừ quá mức.

### Ví dụ: Số từ 1 đến 30 chia hết cho 2 hoặc 3

Gọi:

- A là tập các số chia hết cho 2.
- B là tập các số chia hết cho 3.

Ta có:

\[
|A|=\left\lfloor\frac{30}{2}\right\rfloor=15,
\qquad
|B|=\left\lfloor\frac{30}{3}\right\rfloor=10.
\]

Giao A và B gồm các số chia hết cho 6:

\[
|A\cap B|=\left\lfloor\frac{30}{6}\right\rfloor=5.
\]

Vì vậy:

\[
|A\cup B|=15+10-5=\boxed{20}.
\]

### Kiểm tra bằng cách đếm phần bù

Trong 30 số nguyên dương đầu tiên, số không chia hết cho 2 hoặc 3 là số vừa không chia hết cho 2 vừa không chia hết cho 3. Có thể liệt kê các số đó hoặc đếm theo chu kỳ 6: trong mỗi nhóm sáu số, có hai số không chia hết cho 2 hay 3 (dạng \(6k+1\) và \(6k+5\)). Có năm nhóm sáu số, nên có \(2\cdot5=10\) số không chia hết cho 2 hoặc 3.

Do đó số chia hết cho ít nhất một trong hai số là:

\[
30-10=20,
\]

khớp với kết quả bao hàm–loại trừ.

## 9. Song ánh: đếm bằng cách ghép cặp cấu hình

Một **song ánh** giữa hai tập S và T là một hàm vừa đơn ánh vừa toàn ánh. Mỗi phần tử của S được ghép với đúng một phần tử của T và ngược lại. Nếu tồn tại song ánh:

\[
S\leftrightarrow T,
\]

thì:

\[
\boxed{|S|=|T|}.
\]

Đây là một cách đếm mạnh: thay vì đếm trực tiếp tập khó, ta xây dựng một phép ghép với tập đã biết số phần tử.

### Ví dụ: Chuỗi bit có đúng k bit 1

Xét tất cả chuỗi bit độ dài n có đúng k vị trí chứa bit 1. Mỗi chuỗi xác định duy nhất tập các vị trí có bit 1:

\[
\{i: b_i=1\}\subseteq\{1,\ldots,n\}.
\]

Tập vị trí này có đúng k phần tử. Ngược lại, mỗi tập con k phần tử xác định duy nhất một chuỗi bit bằng cách đặt 1 ở các vị trí thuộc tập và 0 ở các vị trí còn lại.

Hai phép ánh xạ là nghịch đảo của nhau, nên có song ánh. Do đó số chuỗi là:

\[
\boxed{\binom nk}.
\]

Ví dụ, số chuỗi bit độ dài 6 có đúng hai bit 1 là:

\[
\binom62=15.
\]

Song ánh giúp giải thích vì sao công thức tổ hợp áp dụng được, thay vì chỉ ghi nhớ công thức.

## 10. Đếm chuỗi không có hai bit 1 liên tiếp bằng truy hồi

Gọi \(a_n\) là số chuỗi bit độ dài n không chứa hai bit 1 liên tiếp.

Xét ký tự đầu tiên:

- Nếu ký tự đầu là 0, phần còn lại là chuỗi hợp lệ độ dài \(n-1\), có \(a_{n-1}\) cách.
- Nếu ký tự đầu là 1, ký tự thứ hai bắt buộc là 0. Phần còn lại sau hai ký tự là chuỗi hợp lệ độ dài \(n-2\), có \(a_{n-2}\) cách.

Hai trường hợp rời nhau và bao phủ mọi chuỗi hợp lệ. Vì vậy:

\[
\boxed{a_n=a_{n-1}+a_{n-2}}.
\]

Điều kiện đầu:

\[
a_0=1,\qquad a_1=2.
\]

Ở đây \(a_0=1\) vì có đúng một chuỗi rỗng; quy ước này giúp hệ thức truy hồi nhất quán.

Tính lần lượt:

| n | \(a_n\) | Giải thích |
|---:|---:|---|
| 0 | 1 | Chuỗi rỗng |
| 1 | 2 | 0, 1 |
| 2 | 3 | 00, 01, 10 |
| 3 | 5 | \(2+3\) |
| 4 | 8 | \(3+5\) |
| 5 | 13 | \(5+8\) |
| 6 | 21 | \(8+13\) |
| 7 | 34 | \(13+21\) |
| 8 | 55 | \(21+34\) |

Tổng số chuỗi bit độ dài 8 là \(2^8=256\). Số chuỗi có ít nhất một cặp 1 liên tiếp:

\[
256-55=\boxed{201}.
\]

Đây là cách kết hợp hai phương pháp: dùng truy hồi đếm phần bù, sau đó lấy tổng trừ phần bù.

## 11. Đối chiếu bài toán chuỗi bit bằng đếm theo số lượng bit 1

Ta có thể kiểm tra kết quả 55 chuỗi hợp lệ độ dài 8 bằng cách chia theo số bit 1.

Nếu chuỗi có đúng k bit 1 và không có hai bit 1 liên tiếp, số cách chọn vị trí là:

\[
\boxed{\binom{n-k+1}{k}}.
\]

Để thấy công thức, gọi các vị trí của bit 1 là:

\[
1\leq i_1<i_2<\cdots<i_k\leq n,
\]

và điều kiện không kề nhau yêu cầu \(i_{j+1}\geq i_j+2\). Đặt:

\[
j_r=i_r-(r-1).
\]

Khi đó:

\[
1\leq j_1<j_2<\cdots<j_k\leq n-k+1.
\]

Vì vậy ta chỉ cần chọn k vị trí trong \(n-k+1\) vị trí, có \(\binom{n-k+1}{k}\) cách.

Với n=8:

\[
\begin{aligned}
a_8
&=\sum_{k=0}^{4}\binom{8-k+1}{k}\\
&=\binom90+\binom81+\binom72+\binom63+\binom54\\
&=1+8+21+20+5\\
&=\boxed{55}.
\end{aligned}
\]

Kết quả khớp với truy hồi. Đây là một phép đối chiếu độc lập: một cách đếm theo ký tự đầu, cách còn lại phân nhóm theo tổng số bit 1.

## 12. Đếm trực tiếp bằng chương trình để kiểm tra trường hợp nhỏ

Với không gian cấu hình nhỏ, có thể liệt kê tất cả cấu hình rồi đếm những cấu hình thỏa điều kiện. Liệt kê không phải lúc nào cũng là cách giải tối ưu, nhưng rất hữu ích để kiểm tra công thức.

Ví dụ, đếm chuỗi bit độ dài n không có hai bit 1 liên tiếp:

~~~python
from itertools import product


def brute_force_count(n):
    valid = 0
    for bits in product((0, 1), repeat=n):
        has_adjacent_ones = any(
            bits[i] == 1 and bits[i + 1] == 1
            for i in range(n - 1)
        )
        if not has_adjacent_ones:
            valid += 1
    return valid


print(brute_force_count(8))  # 55
~~~

Ta cũng có thể kiểm tra bằng truy hồi:

~~~python
def recurrence_count(n):
    if n == 0:
        return 1
    if n == 1:
        return 2

    previous_two = 1
    previous_one = 2

    for _ in range(2, n + 1):
        current = previous_one + previous_two
        previous_two = previous_one
        previous_one = current

    return previous_one


print(recurrence_count(8))  # 55
~~~

Hai đoạn mã dùng hai cách khác nhau:

- Brute force duyệt toàn bộ \(2^n\) chuỗi và kiểm tra điều kiện.
- Truy hồi chỉ cập nhật hai giá trị trước, dùng thời gian \(O(n)\) và bộ nhớ phụ \(O(1)\).

Với n nhỏ, brute force là bộ kiểm tra tham chiếu hữu ích. Với n lớn, truy hồi hiệu quả hơn rất nhiều.

## 13. Đối chiếu bằng bảng trường hợp và bất biến đếm

Một phép đếm đáng tin cậy cần bảo đảm ba điều:

1. **Đầy đủ:** mọi cấu hình hợp lệ đều được đưa vào một trường hợp.
2. **Không giao nhau:** một cấu hình không bị tính ở nhiều trường hợp, trừ khi đã dùng bao hàm–loại trừ để điều chỉnh.
3. **Đếm đúng trong từng trường hợp:** công thức hoặc quy trình sinh cấu hình phải phù hợp với số lựa chọn thực tế.

Một bảng trường hợp giúp kiểm tra điều này:

| Bài toán | Cách chia trường hợp | Cách đối chiếu |
|---|---|---|
| Mã 4 chữ số không lặp, chữ số đầu khác 0 | Theo từng vị trí | Tổng tất cả trừ mã bắt đầu bằng 0 |
| Nhóm 4 người có ít nhất 2 kiểm thử viên | Theo số kiểm thử viên | Tổng nhóm trừ nhóm có 0 hoặc 1 kiểm thử viên |
| Số chia hết cho 2 hoặc 3 | Theo các tập điều kiện | Bao hàm–loại trừ và đếm phần bù |
| Chuỗi bit không có 11 | Theo ký tự đầu | Theo số lượng bit 1 |

Khi hai cách cho kết quả khác nhau, không nên chọn ngay kết quả mình thích. Hãy kiểm tra lại định nghĩa cấu hình, ranh giới các trường hợp, điều kiện có lặp hay không và phép tính ở từng nhánh.

## 14. Khi nào hai cách đếm không thực sự độc lập?

Hai lời giải có thể trông khác nhau nhưng dựa trên cùng một giả định sai. Ví dụ:

- Cách thứ nhất dùng công thức tổ hợp.
- Cách thứ hai viết lại chính công thức tổ hợp dưới dạng giai thừa.

Hai cách trình bày này không phải hai kiểm tra độc lập về mô hình.

Một phép đối chiếu mạnh hơn nên dùng hai góc nhìn khác nhau:

- Đếm trực tiếp theo từng vị trí và đếm phần bù.
- Chia trường hợp và dùng bao hàm–loại trừ.
- Dùng song ánh và liệt kê brute force trên trường hợp nhỏ.
- Dùng hệ thức truy hồi và công thức tổ hợp.

Mục tiêu là kiểm tra cả cách mô hình hóa lẫn phép tính. Nếu hai cách chỉ khác ký hiệu nhưng cùng dựa vào một bước lập luận, chúng có thể cùng mắc một lỗi.

## 15. Đếm cấu hình trong các bài toán khoa học máy tính

### Không gian kiểm thử

Giả sử một cấu hình kiểm thử chọn giá trị cho ba tham số:

- Tham số A có 4 lựa chọn.
- Tham số B có 3 lựa chọn.
- Tham số C có 5 lựa chọn.

Nếu các lựa chọn độc lập, số cấu hình là:

\[
4\cdot3\cdot5=60.
\]

Nếu có ràng buộc như A và B không được đồng thời chọn giá trị đầu tiên, cần đếm phần vi phạm rồi trừ đi hoặc chia thành các trường hợp. Không thể tiếp tục dùng tích 60 như thể mọi kết hợp đều hợp lệ.

### Phân công tác vụ

Nếu có n tác vụ phân biệt và n máy chủ phân biệt, mỗi tác vụ được gán cho đúng một máy chủ và mỗi máy chủ nhận đúng một tác vụ, số cách phân công là:

\[
n!.
\]

Nếu mỗi máy chủ có thể nhận nhiều tác vụ và không yêu cầu dùng hết máy chủ, mô hình thay đổi thành số ánh xạ từ tập tác vụ sang tập máy chủ:

\[
n^n.
\]

Hai con số khác nhau vì điều kiện một-một đã thay đổi.

### Trạng thái của hệ thống

Nếu hệ thống có k biến Boolean độc lập, số trạng thái là:

\[
2^k.
\]

Nếu một số trạng thái bị cấm bởi các ràng buộc, cần đếm tập trạng thái hợp lệ. Đếm phần bù, truy hồi hoặc bao hàm–loại trừ có thể giúp xác định kích thước không gian trạng thái.

### Độ phức tạp của tìm kiếm

Nếu thuật toán vét cạn kiểm tra mọi cấu hình, số cấu hình là đầu vào quan trọng để ước lượng thời gian chạy. Ví dụ, nếu có \(2^n\) cấu hình, tăng n thêm 1 sẽ nhân đôi số trường hợp. Một sai lầm đếm từ \(2^n\) thành \(n^2\) có thể dẫn đến đánh giá hoàn toàn sai khả năng mở rộng.

## 16. Quy trình giải và đối chiếu một bài toán đếm

Khi nhận một bài toán đếm mới, có thể làm theo các bước:

1. **Định nghĩa cấu hình:** ghi rõ một cấu hình gồm những thành phần nào.
2. **Xác định tính phân biệt:** thứ tự, nhãn và việc lặp có ý nghĩa hay không.
3. **Viết tập vũ trụ:** xác định tất cả cấu hình trước khi áp dụng ràng buộc.
4. **Ghi các ràng buộc:** chuyển câu chữ thành điều kiện có thể kiểm tra.
5. **Chọn cách đếm đầu tiên:** nguyên lý nhân, cộng, hoán vị, tổ hợp hoặc truy hồi.
6. **Tìm cách đếm thứ hai:** phần bù, bao hàm–loại trừ, song ánh hoặc liệt kê trường hợp nhỏ.
7. **Kiểm tra tính đầy đủ và không giao nhau:** chứng minh mỗi cấu hình được tính đúng số lần.
8. **Đối chiếu kết quả:** tính lại độc lập hoặc dùng chương trình brute force với kích thước nhỏ.
9. **Kiểm tra biên:** thử các tham số nhỏ như 0, 1, hoặc trường hợp ràng buộc làm tập rỗng.
10. **Giải thích độ phức tạp:** nếu có chương trình đếm, phân tích số cấu hình được duyệt và bộ nhớ sử dụng.

## 17. Lỗi thường gặp

- **Không xác định thứ tự:** dùng hoán vị cho bài toán chỉ chọn nhóm sẽ đếm thừa hệ số giai thừa.
- **Bỏ qua khả năng lặp:** công thức thay đổi đáng kể giữa chọn có lặp và không lặp.
- **Nhân số lựa chọn không độc lập:** số lựa chọn ở bước sau có thể phụ thuộc vào các bước trước.
- **Cộng các trường hợp giao nhau:** nguyên lý cộng trực tiếp chỉ dùng cho các trường hợp rời nhau.
- **Trừ phần bù sai vũ trụ:** tập toàn bộ phải được xác định đúng trước khi loại cấu hình.
- **Dùng bao hàm–loại trừ thiếu giao:** khi các điều kiện vi phạm chồng lấn, phải trừ hoặc cộng các giao đúng dấu.
- **Đếm một cấu hình nhiều lần qua nhiều thứ tự sinh:** cần chia trường hợp chuẩn tắc hoặc loại bỏ thứ tự không có ý nghĩa.
- **Nhầm điều kiện cần với điều kiện đủ:** một cấu hình thỏa một vài điều kiện chưa chắc đã thỏa toàn bộ ràng buộc.
- **Dùng brute force cho không gian quá lớn:** liệt kê có thể tăng theo hàm mũ; chỉ dùng làm kiểm tra ở kích thước nhỏ.
- **Tin hai công thức giống nhau là xác minh độc lập:** hai cách đếm nên dựa trên lập luận khác nhau.

## 18. Bài tập tự kiểm tra

**Bài 1.** Một mã gồm 5 ký tự, mỗi ký tự là một chữ số từ 0 đến 9 và được phép lặp. Có bao nhiêu mã?

**Đáp án:** Mỗi vị trí có 10 lựa chọn độc lập:

\[
10^5=100\,000.
\]

**Bài 2.** Một mã gồm 5 chữ số khác nhau, chữ số đầu không được là 0. Đếm theo hai cách.

**Đáp án, cách 1:** Chọn từng vị trí:

\[
9\cdot9\cdot8\cdot7\cdot6=27\,216.
\]

**Cách 2:** Tổng dãy không lặp trừ dãy bắt đầu bằng 0:

\[
P(10,5)-P(9,4)
=30\,240-3\,024
=27\,216.
\]

**Bài 3.** Chọn 3 người từ 5 kỹ sư và 4 nhà phân tích. Nhóm phải có ít nhất một nhà phân tích. Có bao nhiêu nhóm?

**Đáp án, cách 1:** Chia theo số nhà phân tích:

\[
\binom41\binom52
+\binom42\binom51
+\binom43\binom50
=40+30+4=74.
\]

**Cách 2:** Đếm phần bù:

\[
\binom93-\binom53=84-10=74.
\]

**Bài 4.** Trong các số nguyên từ 1 đến 60, có bao nhiêu số chia hết cho 4 hoặc 6?

**Đáp án:** Gọi A là tập chia hết cho 4, B là tập chia hết cho 6. Khi đó:

\[
|A|=15,\quad |B|=10,\quad
|A\cap B|=\left\lfloor\frac{60}{12}\right\rfloor=5.
\]

Theo bao hàm–loại trừ:

\[
|A\cup B|=15+10-5=20.
\]

**Bài 5.** Giải thích vì sao số chuỗi bit độ dài n có đúng k bit 1 bằng \(\binom nk\).

**Đáp án:** Mỗi chuỗi xác định tập k vị trí chứa bit 1; mỗi tập k vị trí cũng xác định duy nhất một chuỗi. Đây là một song ánh với các tập con k phần tử của tập n vị trí.

**Bài 6.** Gọi \(a_n\) là số chuỗi bit độ dài n không có hai bit 1 liên tiếp. Hãy lập truy hồi và tính \(a_5\).

**Đáp án:** Xét bit đầu là 0 hoặc 10:

\[
a_n=a_{n-1}+a_{n-2},
\qquad a_0=1,\ a_1=2.
\]

Suy ra:

\[
a_2=3,\ a_3=5,\ a_4=8,\ a_5=\boxed{13}.
\]

**Bài 7.** Một hệ thống có 4 cờ Boolean. Có bao nhiêu trạng thái có ít nhất một cờ bật? Hãy tính bằng hai cách.

**Đáp án, cách 1:** Chia theo số cờ bật:

\[
\binom41+\binom42+\binom43+\binom44
=4+6+4+1=15.
\]

**Cách 2:** Tổng số trạng thái là \(2^4=16\), chỉ có một trạng thái không cờ nào bật:

\[
16-1=\boxed{15}.
\]

**Bài 8.** Một phép đếm trực tiếp và một phép đếm phần bù cho hai kết quả khác nhau. Hãy nêu các bước kiểm tra trước khi kết luận một trong hai lời giải sai.

**Đáp án:** Kiểm tra lại tập vũ trụ, định nghĩa cấu hình, thứ tự và khả năng lặp; xác định các trường hợp có rời nhau không; kiểm tra tập bị loại có đúng là phần bù trong vũ trụ không; tính lại từng nhánh và thử liệt kê brute force với kích thước nhỏ. Sau đó so sánh hai cách mô hình hóa để tìm giả định bị thiếu.

Đếm cấu hình là một bài toán mô hình hóa tập hợp trước khi là bài toán thay số vào công thức. Nguyên lý cộng và nhân, hoán vị và tổ hợp, đếm phần bù, bao hàm–loại trừ, song ánh và truy hồi cung cấp những góc nhìn khác nhau. Khi hai cách đếm độc lập cho cùng kết quả và mỗi cách đều chứng minh được tính đầy đủ, không đếm trùng, ta có cơ sở vững chắc hơn để tin vào con số và dùng nó trong phân tích không gian trạng thái, thiết kế kiểm thử hoặc đánh giá thuật toán.
