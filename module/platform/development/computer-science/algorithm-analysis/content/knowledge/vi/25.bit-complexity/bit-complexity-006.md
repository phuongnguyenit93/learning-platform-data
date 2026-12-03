# Thuật toán Euclid: số vòng lặp khác với tổng chi phí bit

Thuật toán Euclid tìm ước chung lớn nhất của hai số nguyên bằng cách liên tục thay cặp số \((a,b)\) bằng \((b,a\bmod b)\). Số lần chia dư chỉ tăng theo số bit của đầu vào, nhưng mỗi phép chia dư có thể xử lý các số nguyên nhiều bit.

Vì vậy, khi phân tích thuật toán Euclid cần tách hai đại lượng: số vòng lặp và tổng số thao tác bit. Đếm được O(log b) phép chia không có nghĩa toàn bộ chương trình chỉ tốn O(log b) thao tác máy ở mọi mô hình tính toán.

## 1. Bài toán và thuật toán Euclid

Cho hai số nguyên không âm a và b, không đồng thời bằng 0. Mục tiêu là tìm số nguyên dương lớn nhất chia hết cả a và b, ký hiệu \(\gcd(a,b)\).

Thuật toán dựa trên tính chất:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

Nếu b = 0, kết quả là a. Nếu b khác 0, thay cặp \((a,b)\) bằng \((b,a\bmod b)\) rồi tiếp tục.

Giả mã:

~~~text
gcd(a, b):
    a = abs(a)
    b = abs(b)

    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
~~~

Mỗi vòng lặp thực hiện một phép chia lấy dư. Khi b khác 0, phần dư r thỏa mãn:

\[
0\leq r < b
\]

Do đó, số thứ hai giảm nghiêm ngặt sau mỗi vòng và thuật toán cuối cùng dừng.

## 2. Ví dụ chạy với 48 và 18

Tính \(\gcd(48,18)\):

| Vòng | a | b | Thương q | Phần dư r |
|---:|---:|---:|---:|---:|
| 1 | 48 | 18 | 2 | 12 |
| 2 | 18 | 12 | 1 | 6 |
| 3 | 12 | 6 | 2 | 0 |

Các bước tương ứng:

\[
48=2\cdot18+12
\]

\[
18=1\cdot12+6
\]

\[
12=2\cdot6+0
\]

Khi phần dư bằng 0, ước chung lớn nhất là số chia ở bước cuối:

\[
\gcd(48,18)=6
\]

Ví dụ có ba vòng lặp. Nhưng mỗi vòng xử lý các số có biểu diễn nhị phân nhiều bit; chi phí của một phép chia dư phụ thuộc độ dài các toán hạng và cách cài đặt phép chia.

## 3. Số vòng lặp được chặn bởi số bit

Gọi \(r_0=a\), \(r_1=b\), với \(a\geq b>0\). Các phần dư tiếp theo thỏa mãn:

\[
r_{i-1}=q_i r_i+r_{i+1}
\]

trong đó:

\[
0\leq r_{i+1}<r_i
\]

Một tính chất quan trọng là sau nhiều nhất hai bước, số dư giảm xuống dưới một nửa:

\[
r_{i+2}<\frac{r_i}{2}
\]

Có hai trường hợp:

- Nếu \(r_{i+1}\leq r_i/2\), vì \(r_{i+2}<r_{i+1}\), ta có ngay \(r_{i+2}<r_i/2\).
- Nếu \(r_{i+1}>r_i/2\), thương ở bước tiếp theo bằng 1, nên \(r_{i+2}=r_i-r_{i+1}<r_i/2\).

Vì vậy, cứ tối đa hai vòng lặp thì kích thước số dư giảm ít nhất một bit. Nếu số nhỏ hơn ban đầu có B bit, số vòng lặp bị chặn bởi O(B).

Viết theo giá trị số, số vòng lặp là:

\[
O(\log \min(a,b))
\]

Nếu \(a,b\leq N\), số vòng lặp là O(log N). Vì B = \(\Theta(\log N)\), hai cách viết mô tả cùng một cận theo hai thước đo khác nhau.

## 4. Trường hợp có nhiều vòng lặp nhất: các số Fibonacci liên tiếp

Thuật toán Euclid có nhiều vòng lặp nhất khi các thương liên tiếp nhỏ, đặc biệt là bằng 1. Khi đó dãy số dư giảm chậm.

Với hai số Fibonacci liên tiếp:

\[
(F_{t+1},F_t)
\]

ta có:

\[
F_{t+1}=1\cdot F_t+F_{t-1}
\]

Các bước tiếp theo tiếp tục đi qua các số Fibonacci nhỏ hơn. Vì:

\[
F_t\approx\frac{\varphi^t}{\sqrt5}
\]

với \(\varphi=(1+\sqrt5)/2\), số bit của \(F_t\) tăng tỷ lệ với t. Do đó, hai số Fibonacci liên tiếp có B bit tạo ra \(\Theta(B)\) vòng lặp.

Kết quả này cho thấy cận O(B) cho số phép chia là chặt theo bậc tiệm cận: có đầu vào thực sự cần số vòng tỷ lệ với số bit.

## 5. Vì sao đếm phép chia chưa đủ?

Trong mô hình số học đơn vị, ta có thể giả sử phép chia dư giữa hai số nguyên tốn O(1). Theo mô hình đó, thuật toán có O(B) vòng nên thời gian là O(B).

Nhưng trong mô hình bit, một số nguyên B bit được lưu bằng B bit. Phép chia dư phải xử lý các bit của số bị chia, số chia và thương. Chi phí một vòng có thể lớn hơn hằng số.

Ví dụ:

- Số 48 có biểu diễn nhị phân \(110000_2\), cần 6 bit.
- Số 18 có biểu diễn nhị phân \(10010_2\), cần 5 bit.
- Một phép chia 48 cho 18 xử lý các toán hạng nhiều bit, dù kết quả thương chỉ là 2 và phần dư là 12.

Nếu a và b có hàng nghìn bit, một vòng chia dư không thể được xem như một phép toán hằng số trong mô hình bit.

## 6. Chi phí của phép chia nhị phân

Gọi m là số bit của số bị chia và d là số bit của số chia. Trong phép chia dài nhị phân, mỗi bit của thương tương ứng với một bước so sánh và có thể trừ một phiên bản dịch bit của số chia khỏi phần dư tạm thời.

Nếu thương có q bit, một cận đơn giản cho phép chia dài là:

\[
O(mq)
\]

thao tác bit, vì mỗi bước có thể xử lý một số có tối đa m bit.

Với phép chia giữa hai số có không quá B bit, cận thô \(O(B^2)\) cho một phép chia là hợp lệ. Nếu nhân cận này với O(B) vòng lặp, ta nhận được cận O(B³) cho thuật toán Euclid.

Đây là một cận trên đơn giản nhưng chưa khai thác quan hệ giữa độ dài thương và mức giảm của các số dư. Để phân tích tổng chi phí chặt hơn, cần cộng chi phí các phép chia theo từng vòng.

## 7. Cộng chi phí bit qua toàn bộ các vòng

Đặt \(B_i\) là số bit của số dư \(r_i\). Ở vòng i, thương \(q_i\) thỏa mãn:

\[
q_i=\left\lfloor\frac{r_{i-1}}{r_i}\right\rfloor
\]

Độ dài bit của thương có thể được chặn bởi:

\[
\operatorname{bits}(q_i)
\leq B_{i-1}-B_i+1
\]

Vì các số dư giảm dần, tổng các hiệu độ dài bit là một tổng rút gọn:

\[
\sum_i(B_{i-1}-B_i)=B_0-B_t\leq B
\]

Mặt khác, số vòng t là O(B), nên:

\[
\sum_i\operatorname{bits}(q_i)=O(B)
\]

Trong phép chia dài nhị phân, chi phí vòng i có thể được chặn bởi \(O(B\cdot\operatorname{bits}(q_i))\), vì mỗi bit của thương có thể cần một lần xử lý trên tối đa B bit. Cộng qua mọi vòng:

\[
\begin{aligned}
T_{\text{bit}}(B)
&=O\left(B\sum_i\operatorname{bits}(q_i)\right)\\
&=O(B^2)
\end{aligned}
\]

Vì vậy, với phép chia dài cổ điển và cách đếm thao tác bit nêu trên, tổng chi phí bit của thuật toán Euclid có cận O(B²), dù số vòng chia chỉ là O(B).

Cách cộng chi phí này chặt hơn việc lấy cận O(B²) cho từng phép chia rồi nhân thẳng với số vòng. Nó tận dụng việc các phép chia có thương dài thường làm độ dài các số dư thay đổi nhiều hơn, nên không thể đồng thời có thương rất dài ở mọi vòng.

## 8. Vì sao dãy Fibonacci cũng giải thích chi phí bậc hai?

Với hai số Fibonacci liên tiếp, thương ở phần lớn các vòng bằng 1. Mỗi vòng chủ yếu thực hiện phép trừ hai số có độ dài bit gần nhau.

Độ dài bit của các số Fibonacci giảm dần qua \(\Theta(B)\) vòng. Gọi độ dài ở các vòng lần lượt là \(B_1,B_2,\ldots\), tổng chi phí trừ theo mô hình xử lý từng bit có dạng:

\[
B_1+B_2+\cdots+B_t
\]

Vì t = \(\Theta(B)\) và độ dài giảm đều theo bậc, tổng này có bậc:

\[
\Theta(B^2)
\]

Do đó, với phép toán chữ số cơ bản, họ đầu vào Fibonacci thể hiện rằng cận bậc hai không chỉ là kết quả của một phép chặn quá lỏng.

Điều quan trọng là số vòng lặp và chi phí mỗi vòng cùng thay đổi theo độ dài toán hạng. Trong trường hợp Fibonacci, số vòng gần đạt tối đa và mỗi vòng vẫn xử lý các số nhiều bit.

## 9. So sánh ba mô hình chi phí

| Mô hình | Chi phí một phép chia dư | Tổng chi phí Euclid |
|---|---|---|
| Số học đơn vị | O(1) | O(B) phép chia |
| Nhân cận thô của phép chia dài | O(B²) mỗi vòng | O(B³) cận trên đơn giản |
| Phân tích tổng theo độ dài thương | O(B · bits(thương)) mỗi vòng | O(B²) thao tác bit |

Cận O(B³) là kết quả hợp lệ nếu ta tính mỗi phép chia như một phép chia B-bit tốn O(B²), rồi nhân với O(B) vòng. Tuy nhiên, đây là cận thô. Phân tích theo độ dài thương cho cận O(B²) cho phép chia dài cổ điển.

Không nên trộn các cận từ những mô hình khác nhau. Nếu tài liệu nói “O(log N) bước”, cần xác định “bước” là một phép chia dư nguyên tử hay một thao tác bit cơ bản.

## 10. Đổi từ số bit B sang giá trị số N

Giả sử hai đầu vào không vượt quá N. Khi đó số bit lớn nhất là:

\[
B=\Theta(\log N)
\]

Số vòng lặp:

\[
O(\log N)
\]

Tổng chi phí bit với phép chia dài cổ điển:

\[
O((\log N)^2)
\]

Hai cận này không mâu thuẫn. Cận thứ nhất đếm số lần gọi phép chia dư; cận thứ hai đếm tổng công việc để thực hiện tất cả phép chia trên các số nhiều bit.

Ví dụ, nếu đầu vào có khoảng 1.000 bit, số vòng lặp chỉ bị chặn theo một hằng số tỷ lệ với 1.000, nhưng tổng công việc bit có thể tăng theo bình phương số bit.

## 11. Bộ nhớ của thuật toán Euclid

Thuật toán chỉ cần giữ một số lượng hằng số các biến nguyên: a, b, phần dư r và có thể là thương q.

Mỗi biến có tối đa B bit, nên bộ nhớ phụ là:

\[
O(B)\text{ bit}
\]

Nếu cài đặt dùng các vùng đệm tạm cho phép chia, cần tính thêm bộ nhớ của thuật toán chia. Với phép chia dài cơ bản, vùng đệm có thể được tổ chức trong O(B) bit ngoài các toán hạng.

Nếu lưu lại toàn bộ dãy thương hoặc các cặp số dư để phục vụ truy vết, bộ nhớ sẽ tăng theo số vòng. Đây là lựa chọn triển khai riêng, không phải yêu cầu của thuật toán tìm gcd cơ bản.

## 12. Cài đặt và các trường hợp biên

Một cài đặt cần xử lý đúng các trường hợp:

- Nếu một đầu vào bằng 0, kết quả là giá trị tuyệt đối của đầu vào còn lại.
- Nếu hai đầu vào đều bằng 0, gcd không được định nghĩa theo quy ước thông thường.
- Nếu đầu vào âm, lấy giá trị tuyệt đối trước khi chạy.
- Phải bảo đảm phép chia dư luôn dùng số chia khác 0.
- Cần chọn kiểu số đủ rộng hoặc kiểu số nguyên lớn để không làm tràn dữ liệu.

Với số nguyên có kích thước cố định trong một từ máy, phép chia có thể được phần cứng hỗ trợ với chi phí gần hằng số. Với số nguyên lớn nhiều từ, thư viện số học phải thực hiện phép chia trên các khối bit và chi phí phụ thuộc B.

## 13. Khi dùng thư viện số nguyên lớn

Nhiều ngôn ngữ cung cấp kiểu số nguyên tùy ý độ dài. Cách gọi hàm gcd có thể rất ngắn, nhưng thư viện vẫn phải thực hiện các phép toán trên số nhiều bit.

Nếu thư viện dùng thuật toán chia hoặc nhân nhanh, cận tổng có thể khác so với phép chia dài cơ bản. Một số phân tích biểu diễn chi phí bằng hàm \(M(B)\), là chi phí nhân hai số B bit, rồi đưa ra cận phụ thuộc vào \(M(B)\) và số bước giảm kích thước.

Vì vậy, khi đánh giá một triển khai cụ thể, cần biết:

- Kiểu số là số nguyên máy hay số nguyên tùy ý độ dài.
- Thuật toán chia dư được dùng.
- Chi phí cấp phát và sao chép các số trung gian.
- Kích thước bit lớn nhất của đầu vào và kết quả trung gian.

Không nên áp dụng nguyên cận của phép chia dài cơ bản cho một thư viện dùng thuật toán số học nhanh, hoặc ngược lại.

## 14. Quy trình phân tích thuật toán Euclid

Khi phân tích Euclid, hãy tách các bước:

1. **Xác định kích thước:** gọi B là số bit lớn nhất của hai đầu vào.
2. **Đếm số vòng:** dùng tính chất sau tối đa hai vòng, số dư giảm ít nhất một nửa.
3. **Tìm trường hợp xấu nhất về vòng lặp:** xét hai số Fibonacci liên tiếp.
4. **Chọn mô hình số học:** số học đơn vị, phép chia dài hay thư viện số nguyên lớn.
5. **Tính chi phí một vòng:** phụ thuộc độ dài toán hạng và thương.
6. **Cộng qua các vòng:** không nhân máy móc cận lớn nhất của một vòng với số vòng nếu có thể khai thác sự giảm kích thước.
7. **Tính bộ nhớ:** đếm số biến và vùng đệm, mỗi biến có bao nhiêu bit.
8. **Viết kết quả theo B hoặc N:** nêu rõ B = \(\Theta(\log N)\) nếu đổi sang giá trị số.
9. **Ghi giả định:** loại số nguyên, thuật toán chia và cách đếm thao tác bit.

## 15. Những lỗi thường gặp

- **Đồng nhất số vòng với tổng thời gian:** O(B) phép chia không đồng nghĩa O(B) thao tác bit.
- **Xem phép chia số nguyên lớn là O(1):** điều này chỉ đúng trong một mô hình số học đơn vị hoặc khi số nằm trong một từ máy.
- **Nhân cận thô mà không kiểm tra:** O(B²) cho mỗi phép chia nhân O(B) vòng cho O(B³), nhưng có thể chưa phải cận chặt.
- **Bỏ qua độ dài thương:** phép chia có thương ngắn thường rẻ hơn phép chia có thương nhiều bit.
- **Không xét đầu vào Fibonacci:** các cặp Fibonacci liên tiếp tạo ra số vòng lặp cực đại theo bậc.
- **Nhầm B với N:** B là số bit, còn N là giá trị số; B có bậc logarit theo N.
- **Bỏ qua chi phí bộ nhớ tạm:** thư viện số nguyên lớn có thể cấp phát và sao chép vùng đệm.
- **Không nêu mô hình tính toán:** cận theo phép toán số học và cận theo bit trả lời hai câu hỏi khác nhau.

## 16. Ghi nhớ

Với hai số nguyên có tối đa B bit, thuật toán Euclid cần O(B) phép chia dư; cặp Fibonacci liên tiếp cho số vòng \(\Theta(B)\). Nhưng mỗi phép chia xử lý các toán hạng nhiều bit, nên số vòng không phải là tổng chi phí bit.

Trong mô hình phép chia dài nhị phân cổ điển, phân tích theo độ dài thương và tổng các số dư cho cận O(B²) thao tác bit. Nếu \(a,b\leq N\), điều này tương ứng O((log N)²), trong khi số vòng vẫn là O(log N). Luôn nêu rõ mô hình số học và phân biệt số phép chia với tổng công việc trên các bit.
