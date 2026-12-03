# Cộng, so sánh và dịch bit trên số nguyên nhiều từ máy

Khi số nguyên lớn hơn một từ máy, một phép cộng, so sánh hoặc dịch bit không còn nhất thiết là thao tác hằng số. Số nguyên phải được biểu diễn bằng nhiều từ (limbs hoặc words), và thuật toán cần xử lý các phần của biểu diễn đó.

Nếu số nguyên có \(b\) bit và mỗi từ máy chứa \(w\) bit, số từ cần dùng là:

\[
q=\left\lceil\frac bw\right\rceil
\]

Trong mô hình word-RAM, một số thao tác trên một từ được tính là \(O(1)\), nên cộng, so sánh hoặc dịch trên số nguyên nhiều từ thường cần \(O(q)\) thao tác từ máy. Trong mô hình bit, chi phí được tính theo số bit được xử lý; các thao tác này có thể cần \(\Theta(b)\) bit operations trong trường hợp xấu nhất.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Độ phức tạp bit**. Nội dung giải thích biểu diễn nhiều từ, cách thực hiện cộng có nhớ, so sánh từ cao xuống thấp và dịch qua ranh giới từ, đồng thời phân biệt chi phí bit với chi phí word-RAM.

## 1. Vì sao số nguyên lớn cần nhiều từ máy?

Một từ máy (machine word) là đơn vị dữ liệu mà mô hình máy tính có thể xử lý trực tiếp bằng các thao tác nguyên thủy. Gọi độ rộng từ là \(w\) bit.

Nếu một số nguyên có \(b\) bit và \(b>w\), nó cần nhiều từ để biểu diễn. Ta có thể chia số nguyên thành \(q\) phần, mỗi phần chứa tối đa \(w\) bit. Mỗi phần được gọi là một limb hoặc word của số nguyên lớn.

Chọn cơ số:

\[
\beta=2^w
\]

Một số nguyên không âm \(x\) được biểu diễn:

\[
x=\sum_{i=0}^{q-1}a_i\beta^i
\]

với:

\[
0\leq a_i<\beta
\]

Trong đó \(a_0\) là từ thấp nhất và \(a_{q-1}\) là từ cao nhất. Các từ được lưu theo thứ tự từ thấp đến cao trong mảng, nhưng khi so sánh hai số nguyên, ta thường kiểm tra từ cao trước.

### Ví dụ biểu diễn

Giả sử mỗi từ có 8 bit, nên \(\beta=256\). Số **0x1234** được chia thành hai từ:

- Từ thấp: **0x34**.
- Từ cao: **0x12**.

Ta có:

\[
x=0x34+0x12\cdot256
\]

Số này cần \(q=2\) từ máy.

## 2. Hai mô hình chi phí cần phân biệt

Cùng một thao tác trên số nguyên lớn có thể có hai cách phân tích.

### Mô hình word-RAM

Mô hình word-RAM xem một số thao tác trên một từ \(w\) bit là hằng số, chẳng hạn:

- Cộng hai từ và tạo cờ carry.
- So sánh hai từ.
- Dịch một từ trong phạm vi độ rộng từ.
- Đọc hoặc ghi một từ trong bộ nhớ.

Nếu thuật toán xử lý \(q\) từ, chi phí thường được đếm theo số thao tác từ máy.

### Mô hình bit

Mô hình bit đếm công việc theo số bit. Việc đọc, ghi hoặc xử lý một biểu diễn \(b\) bit có thể cần thời gian tỷ lệ với \(b\).

Nếu \(w\) được xem là cố định, \(q=\Theta(b)\), nên \(O(q)\) thao tác từ cũng là \(O(b)\) theo bậc tiệm cận. Nếu \(w\) tăng theo kích thước bài toán, cần giữ cả hai tham số:

\[
q=\left\lceil\frac bw\right\rceil
\]

Một phép cộng trên một từ được tính là \(O(1)\) trong word-RAM, nhưng không nên diễn giải điều đó thành việc cộng hai số nguyên dài tùy ý luôn tốn \(O(1)\).

## 3. Cộng hai số nguyên nhiều từ

Giả sử hai số nguyên không âm được biểu diễn bằng các từ:

\[
A=(a_0,a_1,\ldots,a_{q-1})
\]

\[
B=(b_0,b_1,\ldots,b_{q-1})
\]

Ta cộng từ thấp lên từ cao, giữ một bit nhớ (carry) sau mỗi từ.

Với mỗi vị trí \(i\):

\[
s_i=a_i+b_i+c_i
\]

Trong đó \(c_i\) là carry đi vào từ hiện tại, ban đầu \(c_0=0\).

Kết quả tại từ \(i\):

\[
r_i=s_i\bmod\beta
\]

Carry sang từ tiếp theo:

\[
c_{i+1}=\left\lfloor\frac{s_i}{\beta}\right\rfloor
\]

Vì mỗi \(a_i,b_i<\beta\) và \(c_i\in\{0,1\}\), carry đầu ra cũng chỉ có thể là 0 hoặc 1.

### Mã giả

~~~text
carry = 0
for i = 0 .. q - 1:
    total = a[i] + b[i] + carry
    result[i] = total mod beta
    carry = floor(total / beta)

if carry != 0:
    append carry to result
~~~

Thuật toán xử lý mỗi từ một lần. Vì vậy:

- Chi phí word-RAM: \(O(q)\) thao tác từ.
- Chi phí bit: \(O(b)\) trong mô hình xử lý từng bit.
- Bộ nhớ kết quả: \(O(q)\) từ nếu tạo một biểu diễn mới.

Nếu kết quả có thêm một bit do tràn từ cao nhất, cần thêm một từ lưu carry cuối. Độ dài kết quả khi đó có thể là \(b+1\) bit.

### Ví dụ carry lan qua nhiều từ

Dùng từ 8 bit, cộng:

\[
\textbf{0x00FF}+\textbf{0x0001}
\]

Biểu diễn từ cao đến thấp:

~~~text
A = [0x00, 0xFF]
B = [0x00, 0x01]
~~~

Tính từ thấp:

1. 0xFF + 0x01 = 0x100: ghi 0x00, carry bằng 1.
2. 0x00 + 0x00 + 1 = 0x01: ghi 0x01, carry bằng 0.

Kết quả là **0x0100**.

Một phép cộng giữa hai số nguyên 16 bit cần xử lý hai từ. Với \(q\) từ, carry có thể lan qua toàn bộ biểu diễn, nên worst-case cần \(\Theta(q)\) thao tác từ.

## 4. Cận dưới cho phép cộng

Nếu kết quả được xuất tường minh dưới dạng \(b\) bit, riêng việc ghi kết quả đã cần \(\Omega(b)\) thao tác bit trong mô hình ghi theo bit.

Vì vậy, với mô hình biểu diễn và xuất đầy đủ:

\[
T_{\mathrm{add}}(b)=\Omega(b)
\]

Thuật toán cộng theo từng bit hoặc từng từ đạt \(O(b)\) bit operations khi \(w\) cố định. Do đó, phép cộng số nguyên \(b\) bit có độ phức tạp \(\Theta(b)\) trong mô hình bit cơ bản.

Trong word-RAM, cùng thuật toán dùng \(O(\lceil b/w\rceil)\) thao tác từ. Cận này phụ thuộc giả định mỗi thao tác từ là hằng số.

## 5. So sánh hai số nguyên nhiều từ

Để so sánh hai số nguyên không âm \(A\) và \(B\), ta kiểm tra từ cao nhất trước.

- Nếu từ cao nhất khác nhau, từ lớn hơn quyết định kết quả.
- Nếu bằng nhau, tiếp tục kiểm tra từ kế tiếp.
- Nếu mọi từ đều bằng nhau, hai số bằng nhau.

Lý do phải bắt đầu từ từ cao: mỗi từ cao có trọng số lớn hơn toàn bộ phần thấp hơn có thể cộng lại. Một khác biệt ở từ cao nhất sẽ quyết định thứ tự bất kể các từ thấp.

### Mã giả

~~~text
compare(A, B):
    for i = q - 1 down to 0:
        if A[i] < B[i]:
            return LESS
        if A[i] > B[i]:
            return GREATER

    return EQUAL
~~~

### Phân tích chi phí

- Best-case: hai số khác nhau ngay ở từ cao nhất, chỉ cần \(O(1)\) thao tác từ.
- Worst-case: các từ cao bằng nhau và chỉ khác ở từ thấp nhất, hoặc hai số bằng nhau; cần \(O(q)\) thao tác từ.
- Bit complexity worst-case: \(O(b)\).

Nếu hai số bằng nhau, thuật toán phải kiểm tra hết biểu diễn trong cách so sánh tuần tự này. Nếu chỉ khác ở bit thấp nhất, các phần cao hơn không giúp kết luận sớm.

### Ví dụ

So sánh **0x0100** và **0x00FF**. Với từ 8 bit:

~~~text
A = [0x01, 0x00]
B = [0x00, 0xFF]
~~~

So sánh từ cao trước:

- 0x01 lớn hơn 0x00.

Do đó \(A>B\), không cần kiểm tra từ thấp.

Ngược lại, nếu so sánh **0x12FF** với **0x1201**, từ cao bằng nhau nên thuật toán phải kiểm tra từ thấp mới xác định được số thứ nhất lớn hơn.

## 6. So sánh số có dấu

Với số nguyên có dấu, cách so sánh còn cần xét quy ước biểu diễn, thường là bù hai (two's complement).

Trong biểu diễn bù hai có độ rộng cố định:

1. Kiểm tra bit dấu.
2. Nếu một số âm và số kia không âm, số không âm lớn hơn.
3. Nếu cùng dấu, so sánh theo quy tắc phù hợp với biểu diễn bù hai và độ rộng đã cố định.

Nếu cùng bit dấu, so sánh các từ như số không dấu theo thứ tự từ cao xuống thấp vẫn giữ đúng thứ tự trong từng nửa miền bù hai. Trước hết xử lý trường hợp khác dấu; sau đó phép so sánh từ như trên áp dụng cho hai số cùng dấu.

Điểm phân tích không thay đổi: trong worst-case, cần xem xét tới \(q\) từ, nên chi phí vẫn là \(O(q)\) thao tác từ và \(O(b)\) bit operations.

Không nên bỏ qua độ rộng biểu diễn. Hai số có cùng mẫu bit nhưng độ rộng khác nhau có thể mang ý nghĩa khác nhau trong biểu diễn có dấu.

## 7. Dịch bit trên số nguyên nhiều từ

Dịch bit (bit shift) di chuyển các bit sang trái hoặc phải. Với số nguyên chỉ vừa một từ, CPU thường có lệnh dịch một từ. Với số nguyên nhiều từ, bit có thể phải đi qua ranh giới giữa các từ.

Giả sử số nguyên có \(q\) từ, mỗi từ \(w\) bit. Khi dịch \(s\) bit, tách:

\[
s=tw+r
\]

với:

\[
t=\left\lfloor\frac sw\right\rfloor,\qquad
0\leq r<w
\]

Trong đó:

- \(t\) là số từ cần dịch chuyển.
- \(r\) là số bit cần dịch bên trong từ.

### Dịch trái

Dịch trái \(r\) bit bên trong từ làm các bit cao tràn sang từ kế tiếp. Khi tạo kết quả mới, mỗi từ đầu ra có thể cần kết hợp các bit từ từ hiện tại và từ liền kề.

Sau khi đã tính độ lệch nguyên từ \(t\), với \(r>0\), công thức kết hợp hai từ liền kề có dạng:

\[
r_i=
\left((a_i\ll r)\bmod\beta\right)
\ \vert\
(a_{i-1}\gg(w-r))
\]

với quy ước \(a_{-1}=0\) và xử lý riêng từ cao nhất nếu có carry tràn ra ngoài biểu diễn.

Nếu \(r=0\), chỉ cần dịch theo số từ \(t\). Trong biểu diễn mảng thông thường, thuật toán vẫn phải sắp xếp hoặc sao chép các từ vào vị trí mới nếu kết quả được tạo thành một số nguyên độc lập.

### Dịch phải

Dịch phải tương tự nhưng bit đi từ từ cao xuống từ thấp. Với dịch logic, các vị trí mới ở phía cao được điền bằng 0. Với dịch số học trên số có dấu, các vị trí mới có thể được điền bằng bit dấu.

Cần xác định rõ đang dùng:

- Logical shift: điền 0 ở phía được mở rộng.
- Arithmetic shift: giữ dấu theo quy ước số có dấu.
- Circular rotate: bit tràn quay lại đầu bên kia; đây là thao tác khác với shift thông thường.

### Chi phí dịch trên nhiều từ

Nếu số nguyên có độ rộng cố định \(b\) bit và kết quả cũng có độ rộng \(b\), thuật toán có thể cần xử lý tối đa \(q\) từ:

\[
T_{\mathrm{shift}}=O(q)
\]

trong word-RAM và \(O(b)\) trong mô hình bit với \(w\) cố định.

Nếu dịch trái tạo ra kết quả có độ rộng lớn hơn, phải tính cả số từ đầu ra. Gọi \(q_{\mathrm{out}}\) là số từ kết quả:

\[
T_{\mathrm{shift}}=O(q+q_{\mathrm{out}})
\]

theo số thao tác từ nếu thuật toán phải tạo biểu diễn mới. Nếu kết quả có \(b+s\) bit có ý nghĩa, riêng việc ghi kết quả có thể cần \(\Omega(b+s)\) bit operations.

## 8. Ví dụ dịch qua ranh giới từ

Dùng từ 8 bit và số **0x0123**. Dịch trái 4 bit:

\[
A\ll4=\textbf{0x1230}
\]

Biểu diễn ban đầu:

~~~text
A = [0x01, 0x23]
~~~

Khi dịch trái 4 bit:

- Từ thấp 0x23 trở thành phần thấp 0x30.
- Bốn bit cao của từ thấp chuyển sang phần thấp của từ cao.
- Từ cao 0x01 được kết hợp với phần bit tràn để tạo 0x12.

Kết quả là **0x1230**.

Nếu chỉ dịch riêng từng từ mà không truyền bit qua ranh giới, kết quả sẽ sai. Đây là lý do thao tác trên số nguyên nhiều từ phải xử lý sự liên kết giữa các từ.

## 9. So sánh chi phí của ba thao tác

Giả sử số nguyên có \(b\) bit, dùng từ \(w\) bit và cần \(q=\lceil b/w\rceil\) từ.

| Thao tác | Word-RAM, worst-case | Bit complexity, worst-case | Nguyên nhân |
|---|---:|---:|---|
| Cộng | \(O(q)\) | \(O(b)\) | Carry có thể đi qua mọi từ/bit |
| So sánh | \(O(q)\) | \(O(b)\) | Có thể phải kiểm tra đến từ thấp nhất |
| Dịch trên độ rộng cố định | \(O(q)\) | \(O(b)\) | Bit có thể đi qua mọi ranh giới từ |
| Dịch tạo đầu ra rộng hơn | \(O(q+q_{\mathrm{out}})\) | Phụ thuộc độ dài đầu ra | Phải tạo và ghi biểu diễn mới |

Các cận best-case có thể thấp hơn, đặc biệt với phép so sánh dừng sớm khi từ cao khác nhau. Bảng tập trung vào worst-case để thấy ảnh hưởng của độ dài biểu diễn.

## 10. Vì sao phép toán trên một từ không đại diện cho số nguyên tùy ý?

Một lệnh cộng trên CPU thường nhận hai toán hạng có độ rộng cố định, chẳng hạn 32 hoặc 64 bit. Khi số nguyên vượt quá độ rộng đó, thư viện số nguyên lớn phải chia nó thành nhiều từ và phối hợp các thao tác.

Nếu coi phép cộng hai số nguyên tùy ý là \(O(1)\), ta đang dùng một mô hình cho phép thao tác nguyên thủy trên số có độ dài không giới hạn. Mô hình đó có thể hữu ích trong một số chứng minh trừu tượng, nhưng không phản ánh chi phí bit.

Khi so sánh thuật toán, cần thống nhất:

- Số nguyên có tối đa bao nhiêu bit?
- Một từ máy có bao nhiêu bit?
- Phép toán trên một từ có được tính \(O(1)\) không?
- Có tính chi phí đọc và ghi biểu diễn kết quả không?
- Kết quả có giữ nguyên độ rộng hay được phép tăng số bit?

Nếu không nêu các giả định này, một kết quả \(O(1)\) có thể chỉ phản ánh thao tác trên từ máy chứ không phải chi phí của số nguyên lớn.

## 11. Cận dưới theo độ dài biểu diễn

Trong mô hình bit, đầu ra tường minh có độ dài \(b\) bit cần ít nhất \(\Omega(b)\) thao tác ghi bit.

Điều này tạo ra cận dưới tự nhiên cho phép cộng khi kết quả có \(b\) bit. Với so sánh, thuật toán trong worst-case có thể phải kiểm tra đến bit cuối cùng để phân biệt hai số chỉ khác nhau ở bit thấp nhất hoặc xác nhận chúng bằng nhau.

Vì vậy, trong mô hình truy cập từng bit:

- Cộng số nguyên \(b\) bit có cận dưới \(\Omega(b)\) nếu phải xuất đầy đủ kết quả.
- So sánh hai số \(b\) bit có worst-case \(\Omega(b)\) lần kiểm tra bit trong mô hình tổng quát.
- Dịch tạo đầu ra \(L\) bit có cận xuất \(\Omega(L)\) nếu phải ghi đầy đủ biểu diễn.

Các cận này phải gắn với mô hình truy cập bit và yêu cầu đầu ra tường minh. Trong word-RAM, chúng thường được biểu diễn theo số từ \(q\), không phải số bit đơn lẻ.

## 12. Ảnh hưởng đến phân tích thuật toán

Các thao tác số nguyên lớn xuất hiện trong nhiều thuật toán:

- Số học chính xác với số nguyên vượt độ rộng từ máy.
- Xử lý khóa hoặc chỉ số có biểu diễn dài.
- Thuật toán trên số lớn trong đại số và lý thuyết số.
- Mã hóa, giải mã và kiểm tra số học trong các hệ thống bảo mật.
- Thuật toán thao tác trên bitset hoặc bitmap lớn.

Nếu thuật toán thực hiện \(m\) phép cộng trên số nguyên \(b\) bit, một ước lượng đơn giản theo mô hình bit là:

\[
T(m,b)=O(mb)
\]

Nếu dùng word-RAM với từ \(w\) bit:

\[
T(m,b)=O\left(m\left\lceil\frac bw\right\rceil\right)
\]

Đây là cận khi mỗi phép cộng xử lý toàn bộ biểu diễn. Nếu thuật toán chỉ thao tác trên một phần của số hoặc có cấu trúc đặc biệt, cần phân tích số từ thực sự được truy cập.

Không nên thay \(b\) bằng \(n\) một cách tùy tiện. \(n\) có thể là số phần tử, trong khi \(b\) là độ dài bit của một số nguyên. Hai tham số có thể tăng độc lập.

## 13. Quy trình phân tích phép toán nhiều từ

Khi phân tích cộng, so sánh hoặc dịch trên số nguyên lớn:

1. Xác định độ dài biểu diễn \(b\) bit.
2. Xác định độ rộng từ máy \(w\) bit.
3. Tính số từ \(q=\lceil b/w\rceil\).
4. Nêu cách biểu diễn: thứ tự từ, dấu, độ rộng cố định hay độ rộng thay đổi.
5. Đếm số từ cần đọc, xử lý và ghi trong từng thao tác.
6. Xét trường hợp carry hoặc bit tràn đi qua toàn bộ biểu diễn.
7. Tính riêng chi phí tạo đầu ra nếu số bit kết quả tăng.
8. Báo cáo kết quả theo cả word-RAM và bit model khi hai mô hình có ý nghĩa.

Với phép so sánh, hãy xem thuật toán có thể dừng sớm ở từ cao hay không. Với phép cộng, hãy xét carry dài. Với phép dịch, hãy kiểm tra bit có đi qua ranh giới từ và kết quả có tăng độ rộng không.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng cộng hai số nguyên tùy ý luôn \(O(1)\):** thao tác trên một từ máy là hằng số, còn số nguyên nhiều từ cần xử lý nhiều từ.
- **Bỏ qua carry:** phép cộng có thể truyền nhớ từ từ thấp qua toàn bộ các từ cao.
- **So sánh từ thấp trước:** khác biệt ở từ cao mới quyết định thứ tự số nguyên.
- **Cho rằng so sánh luôn phải đọc mọi từ:** có thể dừng sớm khi gặp từ cao khác nhau; chỉ worst-case mới cần đến cuối.
- **Dịch từng từ độc lập:** bit tràn phải được truyền qua ranh giới từ.
- **Không phân biệt logical shift và arithmetic shift:** quy tắc điền bit mới khác nhau.
- **Bỏ qua độ rộng đầu ra:** dịch trái có thể tạo số nguyên dài hơn đầu vào.
- **Nhầm \(O(q)\) thao tác từ với \(O(1)\) thao tác:** \(q\) tăng theo độ dài số nguyên.
- **Không nêu kích thước từ máy:** cận word-RAM phụ thuộc \(w\).
- **Dùng \(n\) thay cho \(b\):** số phần tử và số bit là hai tham số khác nhau.
- **Bỏ qua chi phí ghi kết quả:** trong bit model, xuất một biểu diễn \(b\) bit cần công việc tỷ lệ với \(b\).

## 15. Tự kiểm tra

**Câu 1.** Số nguyên \(b\) bit cần bao nhiêu từ máy nếu mỗi từ có \(w\) bit?

Đáp án:

\[
q=\left\lceil\frac bw\right\rceil
\]

**Câu 2.** Vì sao cộng hai số nguyên nhiều từ cần xử lý từ thấp lên từ cao?

Đáp án: vì carry phát sinh ở từ thấp có thể ảnh hưởng đến tổng của từ cao tiếp theo.

**Câu 3.** Cộng hai số \(b\) bit cần bao nhiêu thao tác từ trong worst-case?

Đáp án: \(O(\lceil b/w\rceil)\).

**Câu 4.** So sánh hai số nguyên nhiều từ nên bắt đầu từ từ nào?

Đáp án: từ cao nhất, vì nó có trọng số lớn nhất.

**Câu 5.** Khi nào phép so sánh có thể dừng sớm?

Đáp án: khi tìm được từ cao nhất mà hai số khác nhau; từ đó quyết định thứ tự.

**Câu 6.** Vì sao dịch bit phải xử lý ranh giới từ?

Đáp án: bit bị đẩy ra khỏi một từ có thể trở thành bit đầu vào của từ liền kề.

**Câu 7.** Nếu dịch trái tạo đầu ra dài \(L\) bit, cận dưới ghi đầu ra trong bit model là gì?

Đáp án: \(\Omega(L)\).

**Câu 8.** Vì sao cần báo cáo riêng bit complexity và word-RAM complexity?

Đáp án: bit model đếm theo độ dài biểu diễn, còn word-RAM tính thao tác trên từ máy; hai mô hình có đơn vị chi phí khác nhau.

## 16. Kết nối với phân tích thuật toán

Cộng, so sánh và dịch bit trên số nguyên nhiều từ cho thấy chi phí phụ thuộc vào độ dài biểu diễn, không chỉ vào số lượng toán tử trong mã nguồn. Một lệnh cộng có thể là hằng số khi toán hạng vừa trong một từ máy, nhưng cần xử lý \(\lceil b/w\rceil\) từ khi số nguyên dài \(b\) bit.

Khi phân tích, hãy xác định mô hình, độ rộng từ, số từ, cách truyền carry và cách xử lý bit qua ranh giới. Tách rõ chi phí word-RAM, bit operations và ghi đầu ra giúp tránh kết luận sai rằng thao tác trên số nguyên lớn có chi phí hằng số.
