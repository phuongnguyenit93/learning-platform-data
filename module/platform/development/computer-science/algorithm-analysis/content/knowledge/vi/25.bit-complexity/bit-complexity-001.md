# Số bit của một số nguyên và tác động của dấu hoặc cách mã hóa

Khi phân tích thuật toán, ta thường gọi một số nguyên là “một giá trị” và xem việc đọc, so sánh hoặc cộng hai số là một thao tác. Cách tính đó phù hợp với mô hình máy có từ máy cố định (word-RAM) khi mọi số nằm gọn trong một từ. Nhưng với số nguyên lớn tùy ý, chi phí phụ thuộc vào số bit cần để biểu diễn giá trị.

Số bit của một số nguyên phụ thuộc vào độ lớn của trị tuyệt đối, cách biểu diễn dấu và quy ước mã hóa. Chẳng hạn, số dương 13 có biểu diễn nhị phân không dấu **1101**, cần 4 bit; nếu lưu trong số nguyên có dấu 5 bit, ta cần thêm quy ước biểu diễn dấu. Trong bù hai 5 bit, \(+13\) là **01101** còn \(-13\) là **10011**. Với cùng một giá trị toán học, biểu diễn có dấu và không dấu có độ rộng khác nhau; biểu diễn cố định và biểu diễn độ dài thay đổi cũng có cách tính kích thước khác nhau.

Bài học này giải thích cách tính độ dài bit của số nguyên, so sánh sign-magnitude, bù một và bù hai, phân biệt độ rộng tối thiểu với độ rộng cố định, rồi chỉ ra tác động của cách mã hóa lên kích thước đầu vào và chi phí thuật toán. Đây là nền tảng để phân tích độ phức tạp bit trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi thời gian chạy cần được đánh giá theo độ dài biểu diễn thực tế của dữ liệu.

Sau bài học, người học có thể:

- Tính số bit tối thiểu để biểu diễn một số nguyên không dấu.
- Giải thích vì sao số âm cần quy ước biểu diễn dấu.
- So sánh sign-magnitude, bù một và bù hai.
- Tính độ rộng tối thiểu của một số nguyên có dấu trong biểu diễn bù hai.
- Phân biệt độ dài biểu diễn tối thiểu, độ rộng từ cố định và mã hóa có thêm bit phụ.
- Giải thích vì sao cùng một giá trị có thể có kích thước đầu vào khác nhau dưới các cách mã hóa khác nhau.
- Phân tích chi phí bit của so sánh, cộng, nhân và vòng lặp phụ thuộc giá trị số.
- Nhận diện thuật toán giả đa thức khi thời gian đa thức theo giá trị số nhưng không đa thức theo số bit đầu vào.

## 1. Số bit của một số nguyên không dấu

Một số nguyên không dấu chỉ biểu diễn các giá trị từ 0 trở lên. Trong hệ nhị phân, mỗi bit có trọng số là một lũy thừa của 2:

\[
x=b_{k-1}2^{k-1}+\cdots+b_1 2+b_0,
\]

trong đó \(b_i\in\{0,1\}\).

Với \(x\ge1\), số bit trong biểu diễn nhị phân tối giản là:

\[
\boxed{\ell(x)=\lfloor\log_2 x\rfloor+1.}
\]

Quy ước riêng cho số 0 là \(\ell(0)=1\), vì ta viết nó bằng một bit 0.

Ví dụ:

| Giá trị \(x\) | Nhị phân tối giản | Số bit |
|---:|---|---:|
| 0 | 0 | 1 |
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 13 | 1101 | 4 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |

Định nghĩa này tương đương với:

\[
2^{\ell(x)-1}\le x<2^{\ell(x)}
\quad\text{với }x\ge1.
\]

Vì vậy, một số nguyên có không quá \(b\) bit khi và chỉ khi:

\[
0\le x<2^b.
\]

Với \(x\ge1\), nhân \(x\) với 2 làm độ dài nhị phân tối thiểu tăng đúng một bit, vì \(\log_2(2x)=\log_2x+1\). Độ dài bit tăng theo logarithm của giá trị số, không tăng tuyến tính theo chính giá trị đó.

### Từ giá trị số sang độ dài đầu vào

Nếu một đầu vào chứa số nguyên không dấu \(N\), độ dài biểu diễn nhị phân của nó là:

\[
b=\Theta(\log(N+2)).
\]

Với \(N\ge1\), do đó:

\[
N=2^{\Theta(b)}
\]

ở mức tăng trưởng. Đây là khác biệt cốt lõi giữa kích thước theo giá trị số và kích thước theo số bit.

Ví dụ, số \(N=1\,000\,000\) cần khoảng 20 bit vì \(2^{19}\le N<2^{20}\). Một thuật toán lặp \(N\) lần có khoảng một triệu vòng lặp, tức thời gian tuyến tính theo giá trị \(N\), nhưng là thời gian mũ theo độ dài bit \(b\) nếu xem \(N\) là dữ liệu đầu vào.

## 2. Số âm và bit dấu

Biểu diễn không dấu không thể mã hóa số âm. Để lưu số nguyên có dấu, hệ thống phải dành một phần biểu diễn để phân biệt dấu hoặc dùng một quy ước mã hóa cho phép các mẫu bit đại diện cho cả giá trị âm lẫn dương.

Một cách trực quan là lưu:

- Một bit dấu: thường quy ước 0 là không âm, 1 là âm.
- Các bit còn lại biểu diễn độ lớn của số.

Đây là ý tưởng của **sign-magnitude** (dấu và độ lớn). Tuy nhiên, máy tính còn dùng các cách biểu diễn khác như bù một và bù hai.

Nếu chỉ xét độ dài tăng trưởng, thêm một bit dấu làm thay đổi số bit một lượng hằng số. Với số nguyên khác 0 có trị tuyệt đối \(x\), độ dài sign-magnitude thường là một bit dấu cộng với độ dài biểu diễn độ lớn. Vì vậy, độ dài vẫn là:

\[
\Theta(\log(|x|+2)).
\]

Dù vậy, bit dấu ảnh hưởng đến miền giá trị biểu diễn được, cách thực hiện phép toán, cách so sánh và xử lý giá trị biên. Không thể chỉ thêm một bit rồi bỏ qua quy tắc mã hóa khi cần xác định một số có nằm trong miền biểu diễn hay không.

## 3. Ba cách biểu diễn số nguyên có dấu

Giả sử một từ có độ rộng \(w\) bit. Ba cách biểu diễn thường dùng trong lý thuyết và lịch sử máy tính là sign-magnitude, bù một (one's complement) và bù hai (two's complement).

### 3.1. Sign-magnitude

Bit cao nhất là bit dấu; \(w-1\) bit còn lại biểu diễn trị tuyệt đối.

Với \(w\) bit, miền giá trị là:

\[
-(2^{w-1}-1)\le x\le 2^{w-1}-1.
\]

Cách này có hai mẫu bit cho số 0: \(+0\) và \(-0\). Phép cộng và trừ cần xử lý riêng dấu và độ lớn; trường hợp hai số trái dấu phải so sánh độ lớn rồi xác định dấu của kết quả.

Ví dụ với 5 bit:

- \(+5\): **00101**.
- \(-5\): **10101**.

Bit dấu đổi từ 0 sang 1, còn phần độ lớn giữ nguyên.

### 3.2. Bù một

Với số không âm, bù một dùng biểu diễn nhị phân thông thường có bit dấu 0. Để biểu diễn số âm, đảo tất cả bit của biểu diễn số dương tương ứng.

Với \(w\) bit, miền giá trị là:

\[
-(2^{w-1}-1)\le x\le 2^{w-1}-1.
\]

Bù một cũng có hai biểu diễn số 0: toàn bit 0 và toàn bit 1. Phép cộng có thể cần xử lý phần nhớ vòng (end-around carry).

Ví dụ với 5 bit:

- \(+5\): **00101**.
- \(-5\): **11010**.

### 3.3. Bù hai

Trong biểu diễn bù hai, số không âm dùng biểu diễn nhị phân thông thường với bit dấu 0. Số âm được tạo bằng cách đảo tất cả bit của độ lớn rồi cộng 1.

Với \(w\) bit, miền biểu diễn là:

\[
\boxed{-2^{w-1}\le x\le 2^{w-1}-1.}
\]

Bù hai có một biểu diễn duy nhất cho số 0. Miền âm có thêm một giá trị so với miền dương: giá trị nhỏ nhất là \(-2^{w-1}\), trong khi giá trị dương lớn nhất là \(2^{w-1}-1\).

Ví dụ với 5 bit:

- \(+5\): **00101**.
- Đảo bit của **00101**: **11010**.
- Cộng 1: **11011**, là biểu diễn của \(-5\).

Bảng so sánh:

| Cách biểu diễn | Miền giá trị với \(w\) bit | Số biểu diễn của 0 |
|---|---|---:|
| Sign-magnitude | \(-(2^{w-1}-1)\) đến \(2^{w-1}-1\) | 2 |
| Bù một | \(-(2^{w-1}-1)\) đến \(2^{w-1}-1\) | 2 |
| Bù hai | \(-2^{w-1}\) đến \(2^{w-1}-1\) | 1 |

Bù hai thuận tiện cho phần cứng vì phép cộng và trừ có thể dùng chung mạch cộng nhị phân với quy tắc xử lý bit dấu nhất quán. Đây là lý do nó là quy ước phổ biến trong các hệ thống máy tính hiện đại.

## 4. Độ rộng tối thiểu trong biểu diễn bù hai

Muốn biết số nguyên \(x\) cần ít nhất bao nhiêu bit bù hai, ta tìm số nguyên dương nhỏ nhất \(w\) thỏa mãn:

\[
-2^{w-1}\le x\le2^{w-1}-1.
\]

Có thể viết công thức theo hai trường hợp.

Với \(x\ge0\):

\[
\boxed{w_{\min}(x)=1+\lceil\log_2(x+1)\rceil.}
\]

Với \(x<0\):

\[
\boxed{w_{\min}(x)=1+\lceil\log_2(-x)\rceil.}
\]

Công thức này cho phép \(0\) được biểu diễn bằng một bit. Trong thực tế, kiểu số nguyên của một ngôn ngữ hoặc bộ xử lý thường có độ rộng cố định như 8, 16, 32 hoặc 64 bit; khi đó số bit dùng là độ rộng kiểu, không phải độ rộng tối thiểu của từng giá trị.

Ví dụ:

| Giá trị | Độ rộng bù hai tối thiểu | Giải thích |
|---:|---:|---|
| 0 | 1 | Miền 1 bit là \([-1,0]\) |
| 1 | 2 | 1 bit bù hai không biểu diễn được \(+1\) |
| 3 | 3 | Miền 3 bit là \([-4,3]\) |
| 7 | 4 | Miền 4 bit là \([-8,7]\) |
| 8 | 5 | Cần thêm bit dấu |
| -1 | 1 | Mẫu 1 biểu diễn \(-1\) |
| -4 | 3 | Miền 3 bit bắt đầu ở \(-4\) |
| -8 | 4 | Miền 4 bit bắt đầu ở \(-8\) |
| -9 | 5 | Cần thêm một bit |

### So sánh với sign-magnitude và bù một

Với sign-magnitude hoặc bù một, độ rộng \(w\) biểu diễn các giá trị có trị tuyệt đối không vượt quá \(2^{w-1}-1\). Theo quy ước cho phép độ rộng một bit chỉ biểu diễn số 0:

\[
w_{\min}=1+\lceil\log_2(|x|+1)\rceil.
\]

Với bù hai, miền âm có thêm một giá trị, nên một số âm như \(-8\) cần 4 bit bù hai, trong khi sign-magnitude và bù một cần 5 bit để biểu diễn cùng độ lớn.

### Ví dụ ở độ rộng 8 bit

Số nguyên có dấu 8 bit theo bù hai có miền:

\[
-128\le x\le127.
\]

Vì miền âm không đối xứng, trị tuyệt đối của giá trị nhỏ nhất là 128, lớn hơn giá trị dương lớn nhất 127. Do đó, trong số học độ rộng cố định, phép lấy trị tuyệt đối của số nhỏ nhất có thể tràn nếu kết quả vẫn phải nằm trong cùng kiểu 8 bit.

## 5. Độ rộng cố định và biểu diễn độ dài thay đổi

Cần phân biệt hai câu hỏi:

1. Một giá trị cần tối thiểu bao nhiêu bit để biểu diễn?
2. Hệ thống dành bao nhiêu bit cho trường chứa giá trị đó?

**Độ rộng cố định** (fixed-width) cấp một số bit đã định trước cho mọi giá trị trong kiểu. Ví dụ, mọi giá trị của một trường số nguyên 32 bit đều chiếm 32 bit, kể cả số 0 hoặc số 1. Giá trị vượt miền biểu diễn có thể gây tràn, bị từ chối hoặc được xử lý theo quy tắc của hệ thống.

**Biểu diễn độ dài thay đổi** (variable-length) dùng số bit phụ thuộc vào giá trị. Số nguyên lớn tùy ý thường được lưu bằng một số bit tỷ lệ với độ dài nhị phân của trị tuyệt đối, cộng thêm thông tin dấu và có thể có phần mô tả độ dài.

| Đặc điểm | Độ rộng cố định | Độ dài thay đổi |
|---|---|---|
| Số bit của trường | Không đổi theo giá trị | Thường tăng theo \(\log(|x|+2)\) |
| Giá trị vượt miền | Có thể tràn hoặc bị từ chối | Có thể mở rộng thêm bit |
| Chi phí lưu một giá trị nhỏ | Vẫn chiếm đủ độ rộng | Có thể dùng ít bit |
| Chi phí thao tác | Có thể phù hợp mô hình từ máy | Phụ thuộc độ dài thực tế |
| Ví dụ | Số nguyên 32/64 bit | Số nguyên lớn tùy ý, mã hóa số nguyên biến độ dài |

Với kiểu cố định, nếu độ rộng từ máy \(w\) được xem là hằng số, một phép toán trên một từ thường được tính là \(O(1)\) trong mô hình word-RAM. Với số nguyên tùy ý, độ dài \(b\) tăng theo đầu vào và phải được tính vào độ phức tạp.

## 6. Bit dấu, bit đệm và mở rộng dấu

Một số có thể được lưu với nhiều bit hơn độ dài tối thiểu. Ví dụ, số 5 có biểu diễn không dấu tối giản **101**, nhưng trong trường 8 bit có thể lưu thành **00000101**.

Các bit 0 ở đầu là **bit đệm** (leading zeros). Chúng không thay đổi giá trị nhưng vẫn chiếm dung lượng trong biểu diễn cố định.

Với số âm bù hai, khi tăng độ rộng cần **mở rộng dấu** (sign extension): sao chép bit dấu sang các vị trí mới ở bên trái. Ví dụ:

    4-bit:  1101   = -3
    8-bit:  11111101 = -3

Nếu chỉ thêm các bit 0 vào bên trái, giá trị âm sẽ thay đổi. Mở rộng dấu giữ nguyên giá trị toán học trong miền biểu diễn rộng hơn.

Ngược lại, khi thu hẹp độ rộng, không thể luôn bỏ các bit bên trái. Chỉ được bỏ chúng nếu giá trị còn lại vẫn biểu diễn được trong độ rộng mới. Nếu không, thao tác có thể làm thay đổi giá trị hoặc gây tràn.

Trong phân tích độ phức tạp, bit đệm không làm tăng độ dài tối thiểu của số, nhưng vẫn phải tính nếu định dạng đầu vào hoặc kiểu dữ liệu thực sự lưu các bit đó. Vì vậy, cần xác định đang phân tích giá trị toán học, biểu diễn chuẩn hóa hay trường dữ liệu có độ rộng cố định.

## 7. Dấu và cách mã hóa ảnh hưởng đến kích thước như thế nào?

Với biểu diễn nhị phân độ dài thay đổi, thêm một bit dấu thường chỉ làm độ dài tăng một hằng số. Vì vậy, đối với số nguyên \(x\), các cách biểu diễn nhị phân có dấu thông dụng đều có độ dài tiệm cận:

\[
\boxed{L(x)=\Theta(\log(|x|+2)).}
\]

Tuy nhiên, có ba khác biệt cần chú ý:

- **Miền biểu diễn:** bù hai có miền âm lớn hơn một giá trị ở mỗi độ rộng; sign-magnitude và bù một có hai số 0.
- **Độ rộng chính xác:** số bit tối thiểu có thể khác nhau ở các giá trị biên, như \(-8\) trong 4 bit.
- **Thông tin phụ:** mã hóa có thể thêm bit dấu, bit độ dài, bit kiểm tra, tiền tố hoặc padding. Các phần này phải được tính nếu chúng có mặt trong input thực tế.

Với một số nguyên lớn tùy ý, một quy ước sign-magnitude có thể dùng một bit dấu cộng độ dài nhị phân của trị tuyệt đối. Một mã hóa tự mô tả có thể cần thêm thông tin để biết số bit tiếp theo thuộc về số nguyên nào. Chi phí phụ thường không làm đổi bậc \(\Theta(\log(|x|+2))\) nếu chỉ thêm \(O(\log\log(|x|+2))\) hoặc \(O(1)\) bit, nhưng nó có thể quan trọng khi tính dung lượng chính xác hoặc phân tích định dạng truyền thông.

Không có một công thức độ dài duy nhất cho mọi định dạng số nguyên có dấu. Phải nêu rõ mã hóa đang dùng trước khi tính chính xác số bit.

## 8. Cách mã hóa làm thay đổi kích thước đầu vào

Một giá trị \(N\) có thể được mã hóa theo nhiều cách. Cách mã hóa quyết định độ dài đầu vào mà thuật toán phải đọc.

### Nhị phân

Số nguyên không dấu \(N\ge1\) cần:

\[
\lfloor\log_2N\rfloor+1
\]

bit. Vì thế độ dài là \(\Theta(\log N)\).

### Một ngôi (unary)

Trong mã hóa một ngôi, số \(N\) được biểu diễn bằng \(N\) ký hiệu giống nhau, thường kèm một ký hiệu kết thúc. Độ dài là:

\[
\Theta(N).
\]

Ví dụ số 13 trong nhị phân là **1101**, chỉ 4 bit; trong một ngôi có thể là 13 dấu 1, cộng ký hiệu phân cách nếu định dạng yêu cầu.

### So sánh

| Giá trị | Độ dài nhị phân | Độ dài một ngôi |
|---:|---:|---:|
| 8 | 4 bit | 8 ký hiệu |
| 16 | 5 bit | 16 ký hiệu |
| 1.024 | 11 bit | 1.024 ký hiệu |
| \(2^{20}\) | 21 bit | \(2^{20}\) ký hiệu |

Với nhị phân, tăng số bit thêm một có thể làm giá trị lớn gần gấp đôi. Với một ngôi, độ dài tăng tuyến tính theo giá trị.

Một thuật toán chạy \(O(N)\) có thể là đa thức theo độ dài một ngôi nhưng là mũ theo độ dài nhị phân. Vì vậy, phát biểu “thời gian đa thức theo kích thước đầu vào” chỉ chính xác khi cách mã hóa đã được xác định.

## 9. Ví dụ thuật toán giả đa thức

Một thuật toán được gọi là **giả đa thức** (pseudo-polynomial) nếu thời gian chạy là đa thức theo giá trị số của các tham số nguyên, nhưng có thể là mũ theo độ dài bit của chúng.

Ví dụ, bài toán ba lô (0/1 Knapsack) có \(n\) vật, mỗi vật có trọng lượng nguyên \(w_i\), giá trị \(v_i\), và sức chứa \(W\). Quy hoạch động cổ điển có thể chạy trong:

\[
O(nW)
\]

thời gian và \(O(W)\) bộ nhớ.

Cận này đa thức theo \(n\) và giá trị số \(W\). Nhưng nếu \(W\) được mã hóa nhị phân, độ dài của nó là \(b=\lfloor\log_2W\rfloor+1\) khi \(W\ge1\); quy ước \(b=1\) khi \(W=0\). Với \(W\ge1\), ta có \(2^{b-1}\le W<2^b\), nên \(W=\Theta(2^b)\). Khi đó \(O(nW)\) có thể là:

\[
O(n2^b),
\]

mũ theo độ dài bit \(b\), không phải đa thức theo biểu diễn đầu vào.

Nếu \(W\) được mã hóa một ngôi, độ dài của phần mã hóa \(W\) là \(\Theta(W)\), và thuật toán \(O(nW)\) là đa thức theo kích thước biểu diễn. Đây là lý do phải ghi rõ cách mã hóa khi phân loại độ phức tạp.

Giả đa thức không có nghĩa thuật toán vô dụng. Nó có thể rất hiệu quả khi giá trị số nhỏ, khi có thuật toán xấp xỉ, hoặc khi cấu trúc đầu vào giới hạn \(W\). Nhưng không được dùng cận \(O(nW)\) để kết luận bài toán có thuật toán đa thức theo độ dài bit nếu \(W\) được mã hóa nhị phân.

## 10. Chi phí bit của các phép toán số nguyên

Trong mô hình bit, một phép toán được tính theo số thao tác trên các bit, không mặc định mọi số nguyên đều là một đơn vị có kích thước cố định.

Gọi hai số nguyên không âm có độ dài không quá \(b\) bit.

### So sánh

So sánh hai số có thể cần xem từ bit cao xuống bit thấp cho đến khi gặp vị trí khác nhau. Trong trường hợp xấu nhất, phải kiểm tra \(O(b)\) bit:

\[
T_{\text{compare}}(b)=O(b).
\]

Nếu hai số khác nhau ở bit cao, cài đặt có thể dừng sớm; nhưng cận worst-case vẫn tuyến tính.

### Cộng và trừ

Cộng nhị phân dùng phép cộng từng cặp bit và truyền bit nhớ. Có tối đa \(b\) vị trí cần xử lý, và kết quả có thể cần thêm một bit:

\[
T_{\text{add}}(b)=O(b).
\]

Phép trừ có thể dùng bù hai hoặc thuật toán mượn bit, cũng cần \(O(b)\) thao tác bit trong mô hình thông thường.

### Nhân

Nhân kiểu phổ thông tạo các tích riêng rồi cộng chúng. Với hai số \(b\) bit, có \(O(b^2)\) cặp bit cần xử lý:

\[
T_{\text{multiply}}(b)=O(b^2)
\]

trong thuật toán nhân cổ điển. Các thuật toán nhân nhanh hơn có thể giảm số mũ; cận cụ thể phụ thuộc thuật toán và kích thước toán hạng.

### Chia

Chia dài nhị phân kiểu phổ thông thực hiện một số bước tỷ lệ với độ dài bit, mỗi bước có thể cần so sánh, trừ và dịch một số có \(O(b)\) bit. Cận đơn giản là:

\[
T_{\text{divide}}(b)=O(b^2).
\]

Các thuật toán chuyên biệt có thể cải thiện cận này. Khi nêu độ phức tạp phép chia, cần chỉ rõ mô hình hoặc thuật toán số học đang giả định.

Bảng tóm tắt cho các thuật toán cơ bản:

| Phép toán trên số \(b\) bit | Cận bit phổ thông |
|---|---:|
| Đọc hoặc ghi toàn bộ biểu diễn | \(\Theta(b)\) |
| So sánh | \(O(b)\) |
| Cộng, trừ | \(O(b)\) |
| Dịch bit và tạo kết quả tường minh | \(O(b)\) |
| Nhân kiểu phổ thông | \(O(b^2)\) |
| Chia kiểu phổ thông | \(O(b^2)\) |

Các cận này là cận theo mô hình bit và thuật toán số học phổ thông, không phải hằng số phổ quát cho mọi thư viện hoặc phần cứng.

## 11. Vì sao vòng lặp đến giá trị \(N\) có thể là thời gian mũ theo số bit?

Giả sử đầu vào là một số nguyên dương \(N\) có \(b\) bit. Xét vòng lặp:

    for i = 1 to N:
        do_constant_work()

Số vòng lặp là \(\Theta(N)\). Vì \(N\) có thể lớn gần \(2^b\), thời gian theo độ dài bit có thể là:

\[
T(b)=\Theta(2^b).
\]

Do đó, thuật toán tuyến tính theo giá trị số chưa chắc tuyến tính, hay thậm chí đa thức, theo kích thước biểu diễn.

Ngược lại, vòng lặp:

    while N > 0:
        N = floor(N / 2)

chạy khoảng \(\lfloor\log_2N\rfloor+1=b\) lần, vì mỗi bước bỏ đi một bit có trọng số thấp nhất. Thuật toán này chạy \(O(b)\) vòng lặp.

Khi phân tích mã có biến số nguyên, hãy hỏi vòng lặp chạy theo giá trị của biến hay theo số bit của biến. Hai cách đo có thể chênh lệch theo hàm mũ.

## 12. Mô hình word-RAM và mô hình bit

Hai mô hình thường dùng trả lời hai câu hỏi khác nhau.

**Word-RAM:** máy thao tác trên từ có \(w\) bit. Các phép toán số học, so sánh và truy cập một từ thường được tính \(O(1)\), với giả định các giá trị nằm trong một số hữu hạn từ và phép toán được hỗ trợ bởi mô hình.

**Bit model:** thời gian được tính theo số phép toán trên từng bit. Số nguyên dài \(b\) bit không còn là một đơn vị có chi phí cố định; phép cộng có thể tốn \(O(b)\), phép nhân phổ thông \(O(b^2)\).

| Tình huống | Word-RAM | Bit model |
|---|---|---|
| Cộng hai số vừa một từ | \(O(1)\) | \(O(w)\) |
| So sánh hai từ | \(O(1)\) | \(O(w)\) |
| Cộng số nguyên tùy ý dài \(b\) bit | Cần nhiều từ hoặc cơ chế mở rộng | \(O(b)\) |
| Nhân số nguyên lớn bằng cách phổ thông | Không phải một thao tác từ đơn | \(O(b^2)\) |
| Vòng lặp đến giá trị \(N\) | \(\Theta(N)\) lần thao tác từ | Có thể là \(\Theta(2^b)\) theo độ dài \(b\) |

Word-RAM hữu ích khi kích thước từ và giới hạn dữ liệu phù hợp với bài toán. Bit model cần thiết khi số nguyên lớn, số học chính xác tùy ý hoặc độ dài mã hóa là yếu tố chính. Không có mô hình nào “đúng hơn” cho mọi câu hỏi; cần chọn mô hình khớp với giả định và mục tiêu phân tích.

## 13. Tràn số và tác động của độ rộng

Với độ rộng cố định \(w\), chỉ có hữu hạn mẫu bit. Nếu kết quả toán học nằm ngoài miền biểu diễn, phép toán không thể trả về chính xác kết quả trong cùng độ rộng.

Với bù hai \(w\) bit:

\[
-2^{w-1}\le x\le2^{w-1}-1.
\]

Ví dụ 8 bit có miền \([-128,127]\). Cộng \(127+1\) cho kết quả toán học 128, nhưng 128 không biểu diễn được trong số nguyên có dấu 8 bit. Hệ thống có thể báo tràn, ném ngoại lệ hoặc có hành vi được quy định riêng bởi ngôn ngữ và nền tảng.

Với số nguyên độ dài thay đổi, hệ thống có thể cấp thêm bit để giữ kết quả chính xác. Khi đó phép cộng hoặc nhân phải trả chi phí theo độ dài kết quả, nhưng không bị giới hạn bởi một miền cố định nhỏ.

Các phép toán có dấu còn có những trường hợp biên. Chẳng hạn, trong bù hai 8 bit, giá trị \(-128\) không có đối số dương \(+128\) biểu diễn được trong cùng kiểu. Vì vậy, phép lấy trị tuyệt đối có thể tràn.

Khi phân tích thuật toán số nguyên, cần xác định:

- Độ rộng kiểu số.
- Miền giá trị hợp lệ.
- Quy tắc khi kết quả vượt miền.
- Thuật toán có cần số học chính xác tùy ý hay không.
- Chi phí mở rộng độ rộng khi kết quả tăng số bit.

## 14. Quy trình phân tích độ phức tạp bit

Khi một thuật toán xử lý số nguyên, hãy thực hiện:

1. **Xác định cách mã hóa.** Số không dấu, sign-magnitude, bù một, bù hai, một ngôi hay định dạng biến độ dài?
2. **Xác định độ dài đầu vào.** Gọi \(b\) là số bit thực tế của trường số nguyên; không dùng giá trị số \(N\) thay cho kích thước đầu vào.
3. **Xác định độ rộng và miền biểu diễn.** Nếu dùng từ cố định, kiểm tra giá trị có thể tràn hay không.
4. **Theo dõi độ dài trung gian.** Tổng, tích hoặc kết quả dịch bit có thể cần nhiều bit hơn toán hạng.
5. **Gán chi phí cho phép toán.** So sánh, cộng, nhân, chia có chi phí phụ thuộc độ dài bit.
6. **Phân tích vòng lặp theo biến điều khiển.** Nếu vòng lặp đến \(N\ge1\), đổi sang cận theo \(b=\Theta(\log N)\).
7. **Kiểm tra mã hóa của tham số.** Thuật toán đa thức theo \(W\) có thể chỉ là giả đa thức nếu \(W\) được mã hóa nhị phân.
8. **Nêu mô hình máy.** Ghi rõ đang dùng word-RAM hay bit model và vì sao mô hình đó phù hợp.
9. **Tính cả I/O khi cần.** Đọc hoặc ghi một số \(b\) bit cần ít nhất thời gian tỷ lệ với số bit được truyền trong mô hình tuần tự.

## 15. Những lỗi thường gặp

**Dùng \(\log_2x\) mà quên số 0.** Biểu thức \(\log_2 0\) không xác định; cần quy ước riêng \(\ell(0)=1\).

**Quên bit dấu.** Một số có dấu cần quy tắc biểu diễn dấu; độ rộng tối thiểu chính xác phụ thuộc sign-magnitude, bù một hay bù hai.

**Cho rằng miền bù hai đối xứng.** Miền \(w\) bit là từ \(-2^{w-1}\) đến \(2^{w-1}-1\), có thêm một giá trị âm.

**Coi mọi số nguyên là một từ máy.** Số nguyên tùy ý có thể dài nhiều từ; phép toán phải tính theo số bit.

**Nhầm độ rộng cố định với độ dài tối thiểu.** Số 1 có độ dài nhị phân tối giản một bit nhưng vẫn chiếm 32 hoặc 64 bit trong kiểu cố định.

**Bỏ qua cách mã hóa.** Một giá trị \(N\) có độ dài \(\Theta(\log N)\) ở nhị phân nhưng \(\Theta(N)\) ở một ngôi.

**Gọi thuật toán giả đa thức là đa thức theo input.** Cần đo input theo độ dài mã hóa, không chỉ theo giá trị số.

**Bỏ qua bit kết quả.** Nhân hai số \(b\) bit có thể tạo kết quả gần \(2b\) bit; không thể chỉ tính chi phí theo độ dài toán hạng rồi bỏ qua đầu ra.

**Quên tràn ở giá trị biên.** Số nhỏ nhất bù hai không có đối số dương cùng độ rộng; phép lấy trị tuyệt đối có thể không biểu diễn được kết quả.

**Không nêu mô hình phân tích.** Cận \(O(1)\) trên word-RAM có thể tương ứng \(O(b)\) trong bit model. Phải ghi rõ đang đếm loại thao tác nào.

## 16. Tự kiểm tra cách hiểu

**Tình huống 1.** Số nguyên không dấu 13 cần bao nhiêu bit tối thiểu? Bốn bit, vì 13 có biểu diễn nhị phân **1101**.

**Tình huống 2.** Số 0 cần bao nhiêu bit theo quy ước biểu diễn nhị phân tối giản? Một bit 0.

**Tình huống 3.** Vì sao số nguyên có dấu 8 bit bù hai biểu diễn được \(-128\) nhưng không biểu diễn được \(+128\)? Vì miền là \([-128,127]\), do một mẫu bit được dùng cho số 0 và miền âm có thêm một giá trị.

**Tình huống 4.** Số \(-8\) cần bao nhiêu bit bù hai tối thiểu? Bốn bit, vì miền 4 bit là \([-8,7]\).

**Tình huống 5.** Nếu \(N\) có \(b\) bit, vòng lặp chạy \(N\) lần có thể tốn bao nhiêu thời gian theo \(b\)? Có thể là \(\Theta(2^b)\), vì \(N\) có thể gần \(2^b\).

**Tình huống 6.** Vì sao thuật toán \(O(nW)\) của quy hoạch động ba lô có thể là giả đa thức? Vì \(W\) có thể có giá trị gần \(2^b\) dù chỉ cần \(b=\Theta(\log W)\) bit để mã hóa.

**Tình huống 7.** Cộng hai số \(b\) bit cần bao nhiêu thao tác bit theo thuật toán phổ thông? \(O(b)\), do phải xử lý các vị trí bit và bit nhớ.

**Tình huống 8.** Vì sao thêm bit 0 bên trái không phải cách mở rộng đúng cho số âm bù hai? Vì giá trị âm cần mở rộng bằng cách sao chép bit dấu; thêm 0 có thể thay đổi giá trị.

**Tình huống 9.** Khi nào phép nhân phổ thông có cận \(O(b^2)\)? Khi nhân hai toán hạng dài không quá \(b\) bit bằng cách tạo và cộng các tích riêng theo từng cặp bit.

**Tình huống 10.** Vì sao phải nêu rõ cách mã hóa khi phát biểu độ phức tạp? Vì cùng một giá trị có thể có độ dài biểu diễn khác nhau; tính đa thức theo một ngôi không đồng nghĩa đa thức theo nhị phân.

## Kết luận

Số bit của một số nguyên tăng theo logarithm của trị tuyệt đối, nhưng độ rộng chính xác và miền giá trị phụ thuộc cách mã hóa dấu. Sign-magnitude và bù một có hai biểu diễn số 0; bù hai có miền âm lớn hơn một giá trị ở cùng độ rộng và là cách biểu diễn phổ biến trong máy tính hiện đại. Độ rộng cố định khác với số bit tối thiểu của từng giá trị, còn mã hóa nhị phân khác một ngôi có thể làm thay đổi phân loại độ phức tạp. Khi số nguyên lớn hoặc tham số số học quyết định số vòng lặp, phải phân tích theo độ dài bit và chi phí phép toán trên bit; nếu chỉ dùng giá trị số hoặc giả định mọi phép toán là \(O(1)\), ta có thể bỏ sót thời gian mũ và nhầm thuật toán giả đa thức với thuật toán đa thức theo kích thước đầu vào.
