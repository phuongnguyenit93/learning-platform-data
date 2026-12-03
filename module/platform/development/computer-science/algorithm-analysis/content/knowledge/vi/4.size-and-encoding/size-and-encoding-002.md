# Độ lớn giá trị khác với số bit dùng để mã hóa giá trị

Khi phân tích một thuật toán, ta thường nói đầu vào có kích thước \(n\), hoặc một số nguyên có giá trị rất lớn. Hai cách nói này có thể đề cập đến hai đại lượng khác nhau. **Độ lớn của giá trị** cho biết số đó lớn hay nhỏ về mặt toán học; **độ dài mã hóa** cho biết cần bao nhiêu bit để biểu diễn nó theo một quy ước cụ thể. Phân biệt hai đại lượng này là điều cần thiết khi đánh giá thuật toán xử lý số nguyên lớn, dữ liệu có độ dài thay đổi hoặc đầu vào được lưu dưới dạng nhị phân.

Một số có giá trị lớn thường cần nhiều bit hơn khi dùng biểu diễn nhị phân không dấu tối giản. Tuy nhiên, quan hệ đó không có nghĩa số bit luôn bằng giá trị, cũng không có nghĩa mọi cách lưu cùng một giá trị đều dùng cùng số bit. Độ dài thực tế còn phụ thuộc vào kiểu dữ liệu, dấu, độ rộng cố định, phần đệm và định dạng mã hóa.

## 1. Độ lớn của giá trị là gì?

Với số nguyên \(x\), độ lớn thường được hiểu là giá trị tuyệt đối \(|x|\), hoặc quy mô của giá trị mà bài toán đang xét. Chẳng hạn, các số \(7\), \(70\) và \(700\) có độ lớn tăng dần; số \(-700\) có giá trị tuyệt đối bằng \(700\).

Độ lớn là thuộc tính toán học của giá trị. Nó không cho biết trực tiếp số đó đang được lưu bằng bao nhiêu bit. Cùng một số \(13\) có thể được viết ở hệ thập phân là 13, ở hệ nhị phân là \(1101_2\), hoặc được đặt trong một ô nhớ 8, 16, 32 hay 64 bit. Giá trị không đổi, nhưng độ dài biểu diễn có thể khác nhau.

Độ lớn cũng không đồng nghĩa với số chữ số được nhìn thấy trong một chuỗi. Chuỗi thập phân 00013 biểu diễn cùng giá trị với 13, nhưng có nhiều ký tự hơn. Nếu lưu nguyên chuỗi, các số 0 ở đầu vẫn chiếm dung lượng; nếu phân tích chuỗi rồi chuyển sang số nguyên, chúng không làm tăng độ lớn của giá trị số.

## 2. Số bit cần cho số nguyên không dấu

Trong biểu diễn nhị phân không dấu tối giản, một số nguyên dương \(x\) được viết thành các bit từ bit 1 cao nhất đến bit thấp nhất, không thêm số 0 ở đầu. Số bit cần thiết là:

\[
b(x)=\lfloor \log_2 x \rfloor + 1,\qquad x\ge 1
\]

Ví dụ:

| Giá trị thập phân | Biểu diễn nhị phân tối giản | Số bit |
|---:|---:|---:|
| 1 | 1 | 1 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 13 | 1101 | 4 |
| 15 | 1111 | 4 |
| 16 | 10000 | 5 |
| 255 | 11111111 | 8 |
| 256 | 100000000 | 9 |

Quy tắc này cho thấy số bit tăng theo các ngưỡng lũy thừa của 2. Mọi số nguyên trong đoạn từ \(2^{k-1}\) đến \(2^k-1\) đều cần đúng \(k\) bit trong biểu diễn không dấu tối giản. Vì vậy, tăng giá trị từ 15 lên 16 làm số bit tăng từ 4 lên 5; tăng từ 16 lên 17 thì số bit vẫn là 5.

Với số 0, một số định nghĩa toán học lấy độ dài bit là 0 vì biểu diễn nhị phân tối giản của nó không có bit 1. Trong thực tế, số 0 vẫn phải có một mã biểu diễn; nhiều quy ước dùng một bit 0. Khi tính kích thước dữ liệu, cần nêu rõ đang dùng quy ước nào.

Từ công thức trên, nếu \(b\) là số bit của số nguyên dương \(x\), ta có:

\[
2^{b-1}\le x < 2^b
\]

Do đó:

\[
b=\Theta(\log x)
\qquad\text{và}\qquad
x=\Theta(2^b)
\]

Các quan hệ tiệm cận này là cầu nối giữa độ lớn số học và kích thước biểu diễn. Một số có giá trị xấp xỉ một tỷ cần khoảng 30 bit ở dạng nhị phân không dấu tối giản, chứ không cần một tỷ bit.

## 3. Biểu diễn có dấu và độ rộng cố định

Số nguyên âm cần một quy ước biểu diễn dấu. Một cách phổ biến trong máy tính là bù hai (*two's complement*). Với độ rộng cố định \(w\) bit, miền giá trị biểu diễn được là:

\[
-2^{w-1}\le x\le 2^{w-1}-1
\]

Ví dụ, số nguyên có dấu 8 bit biểu diễn được các giá trị từ \(-128\) đến \(127\). Số 5 có thể được lưu trong 8 bit là 00000101, dù biểu diễn không dấu tối giản của nó chỉ cần 3 bit. Số \(-5\) trong cùng định dạng có biểu diễn bù hai 11111011.

Với độ rộng cố định, các số nhỏ và lớn trong cùng miền đều chiếm cùng số bit. Một biến 32 bit thường chiếm 32 bit theo định dạng đó dù giá trị hiện tại là 0, 1 hay vài triệu. Vì vậy, không thể suy ra dung lượng ô nhớ chỉ từ độ lớn hiện tại của giá trị.

Nếu cần số bit có dấu tối thiểu trong bù hai, ta phải chọn \(w\) sao cho:

\[
-2^{w-1}\le x\le 2^{w-1}-1
\]

Điều kiện này không hoàn toàn giống việc lấy độ dài nhị phân của \(|x|\) rồi cộng một bit dấu. Chẳng hạn, số \(-8\) vừa khít trong 4 bit bù hai, còn số \(+8\) cần 5 bit. Miền biểu diễn có một giá trị âm nhiều hơn số giá trị dương cùng độ rộng.

Một số định dạng số nguyên độ dài thay đổi có thể dùng thêm bit dấu, tiền tố độ dài hoặc mã hóa riêng cho số âm. Khi đó, số bit thực tế cần được tính theo quy tắc của định dạng cụ thể.

## 4. Độ dài mã hóa phụ thuộc vào cách biểu diễn

Một giá trị có thể có nhiều biểu diễn với độ dài khác nhau. Cần phân biệt ít nhất ba trường hợp:

| Cách biểu diễn | Đặc điểm | Ví dụ với giá trị 13 |
|---|---|---|
| Nhị phân tối giản | Chỉ giữ các bit cần thiết | 1101, 4 bit |
| Số nguyên độ rộng cố định | Mọi giá trị dùng cùng số bit | 00001101, 8 bit |
| Chuỗi ký tự thập phân | Mỗi ký tự được mã hóa theo bảng ký tự | 13, thường là 2 byte ASCII/UTF-8 |

Ví dụ trên chưa tính metadata, dấu phân cách hoặc cấu trúc bao quanh dữ liệu. Một định dạng tệp có thể thêm độ dài trường, mã kiểu, checksum hoặc phần tiêu đề. Một giao thức mạng có thể thêm header cho mỗi gói. Những phần này cũng chiếm dung lượng truyền hoặc lưu trữ, dù không làm thay đổi giá trị số được biểu diễn.

Các số 0 ở đầu minh họa rõ sự khác biệt giữa giá trị và độ dài mã hóa. 13, 013 và 00013 có cùng giá trị số, nhưng nếu được giữ như chuỗi thì độ dài lần lượt là 2, 3 và 5 ký tự. Ngược lại, khi chuyển cả ba chuỗi thành số nguyên rồi lưu bằng một kiểu số nguyên cố định, chúng có thể cùng chiếm một lượng bộ nhớ.

Với số thực dấu phẩy động, độ dài thường được quyết định bởi định dạng và độ chính xác, không tăng theo độ lớn của giá trị. Ví dụ, định dạng IEEE 754 binary32 dùng 32 bit gồm bit dấu, trường số mũ và phần trị; binary64 dùng 64 bit. Số mũ giúp biểu diễn phạm vi giá trị lớn, còn số bit phần trị ảnh hưởng độ chính xác. Một số rất nhỏ và một số rất lớn vẫn có thể cùng chiếm 32 bit nếu cùng dùng binary32.

Vì thế, khi nói một giá trị “cần bao nhiêu bit”, phải chỉ rõ đang nói về biểu diễn tối giản, kiểu số nguyên có độ rộng cố định, số thực dấu phẩy động hay chuỗi ký tự trong một định dạng cụ thể.

## 5. Kích thước đầu vào trong phân tích thuật toán

Trong phân tích độ phức tạp, ký hiệu \(n\) thường đại diện cho kích thước đầu vào. Với một dãy gồm \(n\) phần tử, \(n\) có thể là số phần tử. Với một số nguyên được nhập ở dạng nhị phân, kích thước tự nhiên của đầu vào là số bit dùng để mã hóa số đó. Hai cách chọn tham số này dẫn đến cách diễn giải độ phức tạp khác nhau.

Giả sử đầu vào là một số nguyên dương \(N\), được lưu bằng biểu diễn nhị phân tối giản và có \(b\) bit. Khi đó:

\[
b=\lfloor\log_2 N\rfloor+1
\]

Nếu một thuật toán thực hiện một lượt cho mỗi giá trị từ 1 đến \(N\), số lượt là \(\Theta(N)\). Viết theo độ lớn số học, thời gian là \(\Theta(N)\). Nhưng nếu đo theo số bit đầu vào \(b\), vì \(N\) có thể gần \(2^b\), thời gian trong trường hợp xấu nhất là \(\Theta(2^b)\). Đây là thời gian mũ theo độ dài mã hóa của đầu vào.

Ngược lại, nếu thuật toán liên tục chia \(N\) cho 2 cho đến khi còn 1, số lượt là \(\Theta(\log N)\), tương đương \(\Theta(b)\) với biểu diễn nhị phân tối giản. Cùng một giá trị \(N\), hai thuật toán có thể có chi phí khác nhau rất lớn khi đo theo số bit đầu vào.

Ví dụ này giải thích vì sao phân tích thuật toán số học thường đo thời gian theo độ dài biểu diễn của số, thay vì chỉ dùng giá trị số làm kích thước đầu vào. Một thuật toán tuyến tính theo giá trị số có thể là thuật toán mũ theo số bit của đầu vào.

## 6. Chi phí của phép toán trên số nguyên lớn

Mô hình RAM đơn giản thường giả định một phép cộng, so sánh hoặc truy cập một ô nhớ có chi phí hằng số. Giả định này phù hợp khi số nguyên nằm trong một từ máy có độ rộng cố định và phép toán được phần cứng hỗ trợ. Khi số nguyên có thể dài tùy ý, mỗi phép toán có thể phải xử lý nhiều bit.

Giả sử hai số nguyên không dấu có tối đa \(b\) bit:

- So sánh có thể cần kiểm tra các bit từ vị trí cao xuống thấp; trong trường hợp xấu nhất chi phí là \(O(b)\).
- Cộng hai số có thể phải đi qua các bit để truyền bit nhớ; chi phí là \(O(b)\).
- Nhân theo thuật toán nhân phổ thông cần \(O(b^2)\) phép toán bit. Các thuật toán nhân nhanh hơn có thể cải thiện cận này khi số đủ lớn.

Do đó, nếu một thuật toán thực hiện \(k\) phép toán số học trên các số dài \(b\) bit, không phải lúc nào thời gian cũng chỉ là \(O(k)\). Cần nhân số lần gọi với chi phí của từng phép toán theo độ dài toán hạng, hoặc dùng một hàm chi phí phù hợp cho phép toán đang xét.

Ví dụ, tính tổng của \(m\) số nguyên không âm, mỗi số có tối đa \(b\) bit, bằng cách cộng tuần tự có thể cần \(O(m(b+\log m))\) thao tác bit theo mô hình cộng nhị phân phổ thông. Sau khi cộng một số lượng phần tử, tổng trung gian có thể dài hơn mỗi toán hạng ban đầu đến khoảng \(\lceil\log_2 m\rceil\) bit. Vì vậy, chi phí cộng ở các bước sau có thể tăng theo độ dài của tổng hiện tại.

## 7. Kích thước của đầu vào có cấu trúc

Với đầu vào gồm nhiều số nguyên có độ dài khác nhau, tổng số bit không nhất thiết bằng số phần tử nhân với độ dài của một số. Nếu phần tử thứ \(i\) cần \(b_i\) bit, phần dữ liệu số học tối giản cần khoảng:

\[
B=\sum_{i=1}^{m} b_i
\]

Ngoài ra có thể có bit dấu, dấu phân cách, độ dài trường, header hoặc thông tin cấu trúc. Vì vậy, kích thước mã hóa tổng thể thường được mô tả bằng tổng số bit của dữ liệu và phần phụ trợ theo định dạng.

Ví dụ, một danh sách có một triệu số nhỏ có thể có kích thước mã hóa khác xa một danh sách cùng số phần tử nhưng chứa các số nguyên hàng trăm bit. Chỉ biết số phần tử chưa đủ để xác định chi phí đọc, lưu trữ hoặc xử lý dữ liệu khi độ dài từng phần tử thay đổi.

Với chuỗi ký tự, kích thước đầu vào thường được đo bằng số byte hoặc số bit sau mã hóa, không phải giá trị số học của chuỗi. Với dữ liệu nén, số bit còn phụ thuộc vào phân bố và cấu trúc dữ liệu. Một thông điệp dài có nhiều ký tự lặp có thể được nén thành ít bit hơn một thông điệp ngắn nhưng khó nén. Do đó, phải xác định rõ kích thước đang đo là kích thước logic, kích thước trước nén hay số bit thực tế được lưu/truyền.

## 8. Cách chọn thước đo phù hợp

Khi bắt đầu phân tích một bài toán, hãy xác định thước đo theo cách thuật toán nhận và xử lý dữ liệu:

1. Nếu đầu vào là một mảng có \(m\) phần tử thuộc kiểu số nguyên 32 bit, có thể dùng \(m\) làm kích thước đầu vào trong mô hình từ máy; nếu quan tâm dung lượng chính xác, dữ liệu số học chiếm \(32m\) bit, chưa kể metadata.
2. Nếu đầu vào là một số nguyên lớn được mã hóa bằng \(b\) bit, dùng \(b\) làm kích thước đầu vào. Phân tích chi phí phép toán theo số bit của các toán hạng.
3. Nếu đầu vào là chuỗi chữ số thập phân có \(d\) ký tự, dùng \(d\) hoặc số byte tương ứng làm kích thước chuỗi. Nếu chuyển chuỗi thành số nguyên, số bit của giá trị dương xấp xỉ \(d\log_2 10\), bỏ qua các số 0 ở đầu và chi tiết định dạng.
4. Nếu đầu vào là bản ghi hoặc thông điệp có cấu trúc, xác định kích thước tổng thể từ các trường dữ liệu và phần phụ trợ của định dạng.
5. Nếu đầu vào được nén hoặc truyền qua mạng, phân biệt kích thước dữ liệu gốc với số bit thực sự phải đọc hoặc truyền.

Khi trình bày kết quả, cần nêu rõ biến kích thước biểu diễn điều gì. Chẳng hạn, viết \(O(N)\) có thể gây mơ hồ nếu \(N\) là giá trị số học của đầu vào; viết \(O(2^b)\) cho cùng trường hợp theo độ dài mã hóa giúp thể hiện rõ mức tăng trưởng theo kích thước đầu vào thực tế.

## 9. Những nhầm lẫn thường gặp

- **Đồng nhất giá trị với số bit:** số 1000 không cần 1000 bit; biểu diễn nhị phân không dấu tối giản của nó cần 10 bit.
- **Cho rằng số nhỏ luôn chiếm ít bộ nhớ:** biến số nguyên 64 bit vẫn dùng độ rộng 64 bit dù giá trị hiện tại bằng 1.
- **Bỏ qua dấu và quy ước mã hóa:** số âm, số không và số dương có thể cần cách tính độ dài khác nhau tùy định dạng.
- **Đếm ký tự thay cho bit mà không nêu mã hóa:** số ký tự thập phân, số byte UTF-8 và số bit nhị phân là những thước đo khác nhau.
- **Giả định phép toán trên số nguyên lớn có chi phí hằng số:** cộng và nhân các số có độ dài tùy ý phải xử lý các bit của toán hạng.
- **Dùng giá trị số làm kích thước đầu vào:** một thuật toán \(O(N)\) theo giá trị số có thể là \(O(2^b)\) theo số bit mã hóa.

Để tránh các nhầm lẫn này, hãy tách ba câu hỏi: giá trị toán học của dữ liệu là bao nhiêu, định dạng đang dùng mã hóa nó như thế nào, và thuật toán phải xử lý bao nhiêu bit hoặc phần tử. Khi ba đại lượng này được xác định rõ, việc phân tích thời gian, bộ nhớ và khả năng mở rộng sẽ chính xác hơn.
