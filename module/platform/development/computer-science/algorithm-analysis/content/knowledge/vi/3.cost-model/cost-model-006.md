# Mô hình chi phí bit khi số nguyên có độ dài thay đổi

Trong nhiều bài toán thuật toán, ta thường đếm mỗi phép cộng, nhân hoặc so sánh là một thao tác có chi phí hằng số. Giả định này phù hợp khi các giá trị luôn nằm trong một từ máy có độ dài cố định. Tuy nhiên, nhiều bài toán xử lý số nguyên rất lớn: số có hàng trăm, hàng nghìn hoặc hàng triệu bit. Khi đó, một phép cộng hay phép nhân có thể cần xử lý nhiều bit và không còn có chi phí hằng số.

**Mô hình chi phí bit** (bit-cost model) đo lượng công việc theo số bit cần để biểu diễn dữ liệu. Đây là mô hình quan trọng khi phân tích thuật toán số học, mật mã, số nguyên tùy ý và các bài toán mà độ dài biểu diễn tăng theo đầu vào. Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ theo quy mô đầu vào; mô hình bit giúp mô tả chính xác chi phí khi các toán hạng không bị giới hạn trong một từ máy.

## 1. Vì sao cần mô hình chi phí bit?

Trong mô hình RAM đơn giản, một số thao tác cơ bản như đọc một ô nhớ, cộng hai số hoặc so sánh hai giá trị thường được xem là có chi phí hằng số. Cách trừu tượng hóa này hữu ích cho nhiều thuật toán trên mảng, cây và đồ thị khi mỗi phần tử là một giá trị máy có độ dài cố định.

Nhưng hãy xét hai số nguyên:

- **a = 17**, có thể biểu diễn bằng 5 bit ở dạng nhị phân không dấu.
- **b** là một số nguyên có 100.000 bit.

Cả hai đều là một số nguyên về mặt toán học, nhưng phép cộng với **b** phải xử lý một lượng dữ liệu lớn hơn rất nhiều. Nếu cứ xem mọi phép cộng là một thao tác như nhau, ta có thể đánh giá thấp chi phí của thuật toán.

Mô hình bit giải quyết vấn đề bằng cách tính số thao tác trên các bit, hoặc trên các chữ số trong một cơ số cố định. Với biểu diễn nhị phân, một số có **b** bit cần khoảng **b** vị trí bit để lưu trữ. Các phép toán số học được phân tích theo độ dài của các toán hạng và kết quả.

Mô hình này đặc biệt hữu ích khi:

- Đầu vào chứa các số nguyên có độ dài tùy ý.
- Giá trị trung gian lớn dần trong quá trình tính toán.
- Thuật toán thực hiện nhiều phép cộng, nhân, chia hoặc so sánh số lớn.
- Cần đánh giá độ phức tạp theo kích thước mã hóa đầu vào, chẳng hạn trong lý thuyết độ phức tạp tính toán.
- Bộ nhớ cần thiết phụ thuộc vào số bit của giá trị thay vì số lượng biến.

## 2. Độ dài bit của một số nguyên

### 2.1. Định nghĩa

Với số nguyên dương **n**, độ dài bit của **n** trong biểu diễn nhị phân không dấu là:

\[
\ell(n)=\lfloor\log_2 n\rfloor+1,\qquad n\ge1.
\]

Quy ước \(\ell(0)=1\), vì số 0 có thể được biểu diễn bằng một bit 0. Với số nguyên có dấu, cách biểu diễn cụ thể có thể cần thêm bit dấu hoặc dùng biểu diễn bù hai; các chi tiết này thay đổi hằng số hoặc một lượng nhỏ bit, nhưng không làm thay đổi bậc tiệm cận của độ dài.

Ví dụ:

| Số nguyên | Biểu diễn nhị phân không dấu | Độ dài bit |
|---:|---|---:|
| 1 | 1 | 1 |
| 5 | 101 | 3 |
| 8 | 1000 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 31 | 11111 | 5 |
| 32 | 100000 | 6 |

Từ định nghĩa, số nguyên có **b** bit nằm trong khoảng:

\[
2^{b-1}\le n<2^b.
\]

Điều này cho thấy độ dài bit tăng theo logarit của giá trị số. Một số có giá trị gần \(10^{1000}\) chỉ cần vài nghìn bit để biểu diễn, trong khi giá trị số của nó lớn hơn rất nhiều so với số bit.

### 2.2. Kích thước đầu vào là độ dài mã hóa

Khi phân tích thuật toán trên số lớn, kích thước đầu vào thường là số bit dùng để mã hóa các giá trị, không phải giá trị số học của chúng.

Ví dụ, đầu vào chỉ gồm một số nguyên dương **N** có **b** bit. Ta có:

\[
2^{b-1}\le N<2^b.
\]

Một thuật toán thực hiện **N** lượt lặp có thời gian \(\Theta(N)\) theo giá trị **N**. Nhưng khi biểu diễn theo kích thước đầu vào **b**, số lượt đó có thể lớn đến \(\Theta(2^b)\). Vì thế, một thuật toán tuyến tính theo giá trị số có thể là thuật toán mũ theo độ dài mã hóa.

Đây là khác biệt quan trọng khi đánh giá khả năng mở rộng. Không nên viết “thời gian tuyến tính theo đầu vào” nếu chưa xác định đầu vào được đo bằng số phần tử, giá trị số học hay số bit biểu diễn.

### 2.3. Độ dài của nhiều số

Nếu đầu vào gồm hai số nguyên **x** và **y** có độ dài lần lượt là **a** và **b** bit, kích thước mã hóa của cặp số xấp xỉ **a + b** bit, cộng thêm phần dấu và dấu phân cách nếu có.

Nếu đầu vào là một dãy **n** số nguyên có độ dài bit lần lượt là \(b_1,b_2,\ldots,b_n\), tổng kích thước dữ liệu số học xấp xỉ:

\[
B=\sum_{i=1}^{n}b_i.
\]

Trong trường hợp mọi số có không quá **b** bit, ta có cận trên \(B=O(nb)\). Khi các số có độ dài rất khác nhau, dùng một tham số **b** chung có thể che mất chi phí thực tế; tổng độ dài bit là mô tả chính xác hơn.

## 3. Mô hình đơn vị và mô hình bit

Hai mô hình này trả lời những câu hỏi khác nhau.

| Đặc điểm | Mô hình đơn vị (unit-cost) | Mô hình chi phí bit |
|---|---|---|
| Đơn vị tính | Phép toán cơ bản | Thao tác trên bit hoặc chữ số |
| Cộng hai số nguyên | Thường xem là \(O(1)\) | Phụ thuộc độ dài toán hạng |
| Nhân hai số nguyên | Thường xem là \(O(1)\) | Phụ thuộc thuật toán nhân và độ dài |
| Số nguyên rất lớn | Có thể được xem như một giá trị đơn | Phải tính số bit biểu diễn |
| Phù hợp khi | Giá trị nằm trong từ máy cố định | Độ dài số có thể tăng theo đầu vào |

Mô hình đơn vị không sai nếu giả định của nó phù hợp. Chẳng hạn, trên một kiến trúc có từ máy 64 bit, phép cộng hai số nguyên 64 bit có thể được thực hiện bằng một số lượng lệnh máy cố định. Nhưng phép cộng hai số có hàng nghìn bit phải được chia thành nhiều thao tác trên các từ máy hoặc các chữ số nhỏ hơn.

Mô hình bit làm rõ giả định này. Khi số nguyên có độ dài thay đổi, ta không tính một phép cộng lớn bằng một thao tác; ta tính công việc cần để xử lý toàn bộ các bit.

## 4. Chi phí của các phép toán cơ bản

Giả sử các số được biểu diễn ở cơ số 2 và mỗi bit được xử lý bằng số thao tác hằng số. Các cận dưới đây mô tả những thuật toán số học cơ bản; các thư viện số lớn có thể dùng thuật toán nhanh hơn khi toán hạng đủ dài.

### 4.1. So sánh hai số

Để so sánh hai số nguyên không âm:

1. So sánh độ dài bit.
2. Nếu độ dài khác nhau, số có nhiều bit hơn có giá trị lớn hơn.
3. Nếu độ dài bằng nhau, so sánh các bit từ vị trí cao xuống thấp cho đến khi gặp vị trí khác nhau.

Với hai số có không quá **b** bit, thời gian xấu nhất là \(O(b)\), vì có thể phải xem tất cả các bit. Nếu biểu diễn đã chuẩn hóa và độ dài khác nhau, việc so sánh độ dài có thể rất nhanh; tuy nhiên, cận tổng quát vẫn là \(O(b)\) khi tính cả việc kiểm tra biểu diễn.

### 4.2. Cộng hai số

Xét phép cộng nhị phân theo từng cột:

~~~text
carry = 0
for i = 0 to max_length - 1:
    total = bit_a[i] + bit_b[i] + carry
    result[i] = total mod 2
    carry = floor(total / 2)
if carry != 0:
    append carry
~~~

Mỗi vị trí bit cần một số phép toán hằng số: đọc hai bit, cộng bit nhớ, ghi bit kết quả và cập nhật bit nhớ. Với hai số có tối đa **b** bit, ta có:

\[
T_{\text{add}}(b)=O(b).
\]

Kết quả có thể cần **b + 1** bit. Ví dụ, cộng hai số có dạng \(2^b-1\) có thể tạo ra \(2^{b+1}-2\), cần **b + 1** bit.

Với hai toán hạng có độ dài lần lượt **a** và **b**, phép cộng cơ bản có chi phí \(O(\max(a,b))\), vì cần duyệt độ dài của toán hạng dài hơn và xử lý phần còn lại của bit nhớ.

### 4.3. Trừ hai số

Phép trừ nhị phân thực hiện tương tự phép cộng nhưng sử dụng bit mượn. Với hai số không âm có tối đa **b** bit, phép trừ cơ bản có thời gian \(O(b)\) và bộ nhớ phụ \(O(b)\) nếu tạo một kết quả mới; nếu cài đặt tại chỗ và biểu diễn cho phép, bộ nhớ phụ có thể thấp hơn.

Cần xác định điều kiện để kết quả không âm hoặc quy tắc biểu diễn số âm. Nếu phép trừ được dùng để tính độ lớn hiệu giữa hai số, chương trình phải xử lý thứ tự toán hạng và dấu một cách nhất quán.

### 4.4. Nhân hai số

Thuật toán nhân phổ thông (schoolbook multiplication) nhân từng chữ số của số thứ nhất với từng chữ số của số thứ hai, sau đó cộng các tích riêng đã dịch vị trí.

Nếu hai toán hạng đều có **b** bit, có khoảng \(b^2\) cặp bit cần xử lý. Vì vậy:

\[
T_{\text{mul}}(b)=O(b^2)
\]

với thuật toán nhân cơ bản. Nếu hai toán hạng có độ dài **a** và **b**, cận tương ứng là \(O(ab)\).

Kết quả của phép nhân hai số có **a** và **b** bit cần không quá **a + b** bit. Do đó, khi phân tích một chuỗi phép nhân, phải tính cả việc độ dài toán hạng trung gian tăng lên.

Các thư viện số lớn có thể dùng thuật toán nhân nhanh như Karatsuba hoặc các phương pháp dựa trên biến đổi Fourier khi số bit đủ lớn. Những thuật toán này cải thiện số phép toán so với nhân phổ thông, nhưng có hằng số và ngưỡng chuyển thuật toán; với số nhỏ, phương pháp đơn giản đôi khi nhanh hơn.

### 4.5. Chia và lấy phần dư

Phép chia nguyên tạo ra thương và phần dư. Thuật toán chia dài trong hệ nhị phân xử lý các vị trí của thương, so sánh số bị chia hoặc phần dư trung gian với số chia, rồi thực hiện phép trừ và dịch bit.

Với hai số có độ dài cùng cỡ **b** bit, cách chia dài cơ bản có cận \(O(b^2)\). Chi phí cụ thể phụ thuộc thuật toán chia và cách biểu diễn; các thư viện số lớn có thể sử dụng phương pháp nhanh hơn.

Phép chia thường đắt hơn phép cộng và so sánh. Khi một thuật toán thực hiện nhiều phép chia trên số lớn, không nên gộp chúng thành chi phí hằng số nếu mô hình đang xét là mô hình bit.

### 4.6. Dịch bit và thao tác bit

Dịch trái một số nguyên có **b** bit sang trái **k** vị trí tương đương nhân với \(2^k\) trong số học nguyên không dấu, nếu không có giới hạn tràn. Dịch phải tương đương lấy phần nguyên khi chia cho \(2^k\) đối với số không âm.

Nếu kết quả được lưu thành một biểu diễn mới, thao tác dịch có thể phải sao chép hoặc tạo thêm các bit, nên chi phí phụ thuộc độ dài kết quả. Trong mô hình có biểu diễn dạng lát cắt hoặc tham chiếu, một số thao tác có thể được thực hiện gần như hằng số, nhưng khi vật chất hóa kết quả vẫn phải tính chi phí lưu trữ. Cần nêu rõ mô hình cài đặt trước khi kết luận.

## 5. Bảng tổng hợp chi phí số học

Với hai toán hạng có không quá **b** bit, các cận thường dùng cho thuật toán cơ bản là:

| Phép toán | Cận thời gian cơ bản | Ghi chú |
|---|---:|---|
| So sánh | \(O(b)\) | Có thể dừng sớm khi gặp bit khác |
| Cộng | \(O(b)\) | Xử lý bit nhớ |
| Trừ | \(O(b)\) | Xử lý bit mượn |
| Nhân phổ thông | \(O(b^2)\) | Có thuật toán nhân nhanh hơn |
| Chia dài | \(O(b^2)\) | Còn phụ thuộc thuật toán chia |
| AND, OR, XOR theo từng bit | \(O(b)\) | Xử lý các vị trí bit |
| Sao chép số | \(O(b)\) | Nếu tạo bản sao độc lập |

Các cận trên giả sử biểu diễn đầu vào đã có sẵn và tính công việc xử lý số bit. Khi tính toàn bộ chương trình, còn phải cộng chi phí đọc, phân tích cú pháp, cấp phát, ghi và xuất kết quả.

Không nên hiểu bảng như một quy luật cố định cho mọi thư viện hoặc mọi kích thước. Một thư viện có thể dùng thuật toán khác khi độ dài toán hạng vượt ngưỡng nhất định. Mô hình vẫn cần mô tả thuật toán thực sự được giả định.

## 6. Bộ nhớ trong mô hình bit

Nếu một số nguyên cần **b** bit, riêng dữ liệu biểu diễn số đó cần \(\Theta(b)\) bit bộ nhớ. Một phép toán tạo kết quả mới có thể cần thêm vùng nhớ cho kết quả và các biến trung gian.

Ví dụ:

- Cộng hai số **b** bit có kết quả dài tối đa **b + 1** bit.
- Nhân hai số **b** bit có kết quả dài tối đa **2b** bit.
- Một danh sách gồm **n** số, mỗi số không quá **b** bit, cần \(O(nb)\) bit để lưu phần giá trị, chưa tính con trỏ, độ dài, dấu và chi phí cấu trúc.
- Một ma trận **r × c** chứa các số có tối đa **b** bit cần \(O(rcb)\) bit cho phần dữ liệu số.

Khi báo cáo độ phức tạp không gian, cần phân biệt bộ nhớ lưu đầu vào với bộ nhớ phụ. Nếu thuật toán nhân tạo một bản sao của mỗi toán hạng và một kết quả, bộ nhớ đỉnh có thể lớn hơn nhiều so với thuật toán cập nhật tại chỗ. Độ dài kết quả trung gian cũng cần được tính, đặc biệt trong các phép lũy thừa hoặc tích liên tiếp.

## 7. Ví dụ: Fibonacci và chi phí của các phép cộng lớn

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1,\qquad F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Thuật toán lặp đơn giản (với **n** là số nguyên không âm):

~~~text
FIBONACCI(n):
    if n == 0:
        return 0
    a = 0
    b = 1
    for i = 2 to n:
        c = a + b
        a = b
        b = c
    return b
~~~

Nếu dùng mô hình đơn vị và xem mỗi phép cộng là \(O(1)\), thuật toán thực hiện \(O(n)\) phép cộng. Kết luận này đếm số phép toán số học, nhưng chưa tính độ dài của các số.

Trong mô hình bit, \(F_n\) có \(\Theta(n)\) bit. Có thể thấy điều này từ tốc độ tăng của Fibonacci: \(F_n\) xấp xỉ \(\varphi^n/\sqrt5\), với \(\varphi=(1+\sqrt5)/2>1\); lấy logarit cơ số 2 cho thấy số bit tăng tuyến tính theo **n**.

Ở bước tính \(F_i\), các toán hạng có độ dài \(O(i)\) bit. Phép cộng hai số như vậy cần \(O(i)\) thao tác bit. Tổng chi phí của các lần cộng là:

\[
\sum_{i=2}^{n}O(i)=O(n^2).
\]

Vì vậy, thuật toán lặp Fibonacci dùng \(O(n)\) phép cộng số học nhưng có chi phí bit \(O(n^2)\) với phép cộng nhị phân cơ bản. Bộ nhớ lưu hai số liên tiếp có độ dài \(O(n)\) bit, nên bộ nhớ phụ theo mô hình bit là \(O(n)\).

Ví dụ này cho thấy số lượng phép toán không đủ để mô tả chi phí khi kích thước toán hạng tăng theo quá trình chạy.

## 8. Ví dụ: lũy thừa và độ dài kết quả

Xét bài toán tính \(x^e\) với số nguyên dương **x** và số mũ nguyên không âm **e**.

Phương pháp nhân lặp **e** lần cần **e** phép nhân, nhưng số bit của kết quả tăng theo **e**. Nếu \(x\ge2\), độ dài bit của \(x^e\) xấp xỉ:

\[
\ell(x^e)=\lfloor e\log_2 x\rfloor+1.
\]

Ngay cả khi có thuật toán chỉ dùng \(O(\log e)\) phép nhân như lũy thừa nhanh, các phép nhân ở cuối có thể thao tác trên số có độ dài tỷ lệ với **e**. Vì thế, không thể kết luận thời gian bit là \(O(\log e)\) chỉ từ số lần nhân.

Nếu **e** được nhập bằng nhị phân và có **b** bit, giá trị của nó có thể gần \(2^b\). Khi \(x\ge2\), riêng việc ghi ra kết quả đầy đủ đã cần \(\Theta(e)\) bit, có thể là \(\Theta(2^b)\) bit theo độ dài mã hóa của số mũ. Không thuật toán nào có thể xuất toàn bộ kết quả trong thời gian nhỏ hơn kích thước đầu ra.

Một bài toán khác là tính \(x^e \bmod m\), tức chỉ cần phần dư theo môđun **m**. Khi đó các giá trị trung gian có thể được giữ dưới kích thước của **m**, thay vì tạo số mũ khổng lồ. Lũy thừa môđun bằng bình phương liên tiếp chỉ cần \(O(\log e)\) phép nhân môđun; nếu **m** có **b** bit và dùng phép nhân phổ thông, mỗi phép nhân môđun có chi phí bit bậc \(O(b^2)\), ngoài chi phí chia hoặc rút gọn phần dư theo thuật toán được chọn. Đây là lý do bài toán lũy thừa môđun thường khả thi hơn việc xuất trực tiếp \(x^e\).

## 9. Phân tích thuật toán theo kích thước bit

Khi một thuật toán xử lý số nguyên có độ dài thay đổi, có thể dùng quy trình sau:

1. **Xác định mã hóa đầu vào.** Số nguyên được cho ở dạng nhị phân, thập phân hay một cơ số khác? Có bao nhiêu số? Độ dài mỗi số là bao nhiêu?
2. **Đặt tham số bit.** Dùng **b**, **a**, **c** hoặc tổng độ dài **B** để mô tả kích thước các toán hạng.
3. **Liệt kê các phép toán số học.** Đếm số lần cộng, nhân, chia, so sánh và thao tác bit.
4. **Gắn chi phí cho từng phép toán.** Dùng độ dài toán hạng tại đúng thời điểm thực hiện; không mặc định mọi phép toán đều xử lý cùng số bit.
5. **Cộng chi phí qua toàn bộ thuật toán.** Nếu kích thước toán hạng tăng dần, cần tính tổng theo từng bước hoặc từng vòng lặp.
6. **Tính kích thước kết quả.** Kiểm tra số bit đầu ra và các giá trị trung gian.
7. **Tính bộ nhớ.** Cộng kích thước dữ liệu, kết quả và vùng nhớ phụ đang tồn tại đồng thời.

### 9.1. Ví dụ cộng một dãy số lớn

Giả sử có **n** số nguyên không âm, mỗi số không quá **b** bit. Ta cộng tất cả vào một biến tổng.

Ở bước thứ **i**, tổng của **i** số có thể cần nhiều hơn **b** bit. Vì mỗi số nhỏ hơn \(2^b\), tổng không vượt quá \(i(2^b-1)\), nên độ dài tổng tối đa là:

\[
b+\lceil\log_2 i\rceil
\]

bit, với quy ước điều chỉnh nhỏ cho trường hợp tổng bằng 0.

Phép cộng thứ **i** xử lý số có độ dài tối đa \(O(b+\log i)\). Tổng chi phí của **n** phép cộng là:

\[
O\left(\sum_{i=1}^{n}(b+\log i)\right)
=O(nb+n\log n).
\]

Cận này cho thấy ngay cả khi mỗi số đầu vào chỉ có **b** bit, biến tổng vẫn có thể dài hơn **b** bit khi số lượng phần tử tăng.

### 9.2. Khi số bit không đồng đều

Nếu độ dài các số lần lượt là \(b_1,\ldots,b_n\), chi phí cộng dãy cần xét độ dài tổng trung gian sau mỗi bước. Một cận đơn giản có thể dùng tổng độ dài dữ liệu đầu vào cộng với chi phí phát triển của tổng; nếu mọi số có độ dài tối đa **b**, ta quay về cận ở trên.

Không nên lấy độ dài lớn nhất rồi nhân với số thao tác một cách máy móc nếu kích thước toán hạng thay đổi rõ rệt. Cách đó đôi khi vẫn cho cận trên hợp lệ nhưng có thể lỏng và che mất cấu trúc của thuật toán.

## 10. Số nguyên tùy ý và từ máy

Trong nhiều ngôn ngữ, kiểu số nguyên máy có độ rộng cố định, ví dụ 32 hoặc 64 bit. Khi giá trị vượt miền của kiểu đó, chương trình có thể tràn số, báo lỗi hoặc cần một thư viện số nguyên lớn.

Một số thư viện biểu diễn số nguyên lớn bằng mảng các chữ số hoặc các khối từ máy. Ví dụ, một số có **b** bit được lưu thành khoảng:

\[
\left\lceil\frac{b}{w}\right\rceil
\]

khối, nếu mỗi khối có **w** bit.

Trong mô hình word-RAM, nếu **w** là độ rộng từ máy cố định, một phép toán trên một khối có thể được xem là hằng số. Nhưng một số nguyên **b** bit cần nhiều khối khi \(b>w\); phép cộng toàn số vẫn cần xử lý khoảng \(\lceil b/w\rceil\) khối. Vì thế, mô hình từ máy và mô hình bit có thể liên hệ với nhau, nhưng không nên nhầm “một từ máy” với “một số nguyên bất kỳ lớn đến đâu cũng chỉ mất một thao tác”.

Khi dùng kiểu số nguyên máy, ngoài thời gian còn cần kiểm tra giới hạn biểu diễn. Một phép nhân có thể tràn dù thuật toán toán học đã chứng minh đúng. Khi dùng số nguyên tùy ý, vấn đề tràn số có thể được giải quyết bằng cách mở rộng bộ nhớ, nhưng chi phí thời gian và bộ nhớ tăng theo độ dài số.

## 11. Những sai lầm thường gặp

- **Đếm mỗi phép toán số học là một đơn vị trong mọi trường hợp.** Điều này bỏ qua độ dài bit của toán hạng.
- **Dùng giá trị số học làm kích thước đầu vào.** Với số nguyên mã hóa nhị phân, kích thước đầu vào là số bit, xấp xỉ logarit của giá trị.
- **Bỏ qua độ dài kết quả trung gian.** Phép nhân và lũy thừa có thể tạo ra số lớn hơn nhiều so với đầu vào.
- **Chỉ đếm số phép nhân.** Một thuật toán có ít phép nhân vẫn có thể tốn nhiều thời gian bit nếu các phép nhân xử lý toán hạng rất dài.
- **Bỏ qua kích thước đầu ra.** Nếu kết quả có hàng triệu bit, riêng việc ghi kết quả đã cần thời gian tỷ lệ với số bit.
- **Không nêu thuật toán số học được giả định.** Cận của nhân phổ thông khác với cận của các thuật toán nhân nhanh.
- **Nhầm số nguyên tùy ý với số nguyên máy.** Kiểu số nguyên cố định có giới hạn biểu diễn; số nguyên tùy ý cần nhiều từ máy khi độ dài tăng.
- **Không tính bộ nhớ trung gian.** Bản sao toán hạng, kết quả và vùng tạm có thể làm bộ nhớ đỉnh tăng đáng kể.

## 12. Bài tập tự kiểm tra

1. Số nguyên dương có **b** bit nằm trong khoảng giá trị nào?
2. Vì sao một vòng lặp thực hiện **N** lần có thể là thời gian mũ theo độ dài bit của **N**?
3. Theo thuật toán nhị phân cơ bản, phép cộng hai số có **b** bit cần bao nhiêu thao tác bit?
4. Vì sao nhân phổ thông hai số **b** bit có cận \(O(b^2)\)?
5. Thuật toán Fibonacci lặp thực hiện \(O(n)\) phép cộng số học. Vì sao chi phí bit của nó là \(O(n^2)\) với phép cộng cơ bản?
6. Lũy thừa nhanh chỉ dùng \(O(\log e)\) phép nhân. Vì sao điều đó không đồng nghĩa kết quả \(x^e\) có thể được tạo ra trong \(O(\log e)\) thời gian bit?
7. Nếu một số nguyên **b** bit được lưu trong các khối **w** bit, cần khoảng bao nhiêu khối?

**Đáp án gợi ý**

1. \(2^{b-1}\le N<2^b\).
2. Vì **N** có thể gần \(2^b\), nên số lượt lặp có thể tăng theo hàm mũ của **b**.
3. \(O(b)\), vì phải xử lý tối đa **b** vị trí bit và bit nhớ cuối.
4. Có khoảng **b × b** cặp bit cần nhân và cộng vào các vị trí kết quả.
5. Ở bước **i**, các số Fibonacci có \(O(i)\) bit; tổng chi phí là \(\sum_{i=1}^{n}O(i)=O(n^2)\).
6. Các toán hạng và kết quả tăng độ dài theo số mũ; riêng kết quả đầy đủ có thể cần \(\Theta(e)\) bit khi \(x\ge2\).
7. \(\lceil b/w\rceil\) khối.

## 13. Ghi nhớ

Mô hình chi phí bit xem độ dài biểu diễn là một phần của kích thước bài toán. Một phép cộng số lớn thường cần thời gian tuyến tính theo số bit; phép nhân phổ thông cần thời gian bậc hai theo độ dài khi hai toán hạng có cùng kích thước. Các phép toán liên tiếp có thể làm toán hạng và kết quả dài dần, nên cần tính chi phí tại từng bước thay vì chỉ đếm số lần gọi phép toán.

Khi phân tích thuật toán xử lý số nguyên có độ dài thay đổi, hãy nêu rõ cách mã hóa đầu vào, dùng số bit làm tham số, chọn mô hình chi phí cho từng phép toán, cộng chi phí theo độ dài toán hạng và tính cả kích thước đầu ra cùng bộ nhớ trung gian. Cách làm này cho phép đánh giá đúng hơn khả năng mở rộng của thuật toán đối với số lớn.
