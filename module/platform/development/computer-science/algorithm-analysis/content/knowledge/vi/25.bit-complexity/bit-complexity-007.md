# Lũy thừa nhanh theo số bit của số mũ

Khi tính \(a^e\), cách nhân \(a\) với chính nó \(e-1\) lần cần số phép nhân tỷ lệ với giá trị số học của \(e\). Nhưng máy tính lưu số mũ dưới dạng nhị phân, nên kích thước đầu vào của số mũ chỉ là số bit của nó. Nếu \(e\) có \(b\) bit thì \(e\) có thể lớn tới \(2^b-1\). **Lũy thừa nhanh** (exponentiation by squaring) khai thác biểu diễn nhị phân này để tính lũy thừa bằng \(O(b)=O(\log e)\) phép nhân số nguyên.

Kết quả \(O(\log e)\) trước hết là số phép toán số học. Khi phân tích độ phức tạp bit, ta còn phải xét số bit của các toán hạng và chi phí mỗi phép nhân. Sự khác biệt này đặc biệt quan trọng giữa tính lũy thừa nguyên chính xác và tính lũy thừa modulo một số nguyên.

## 1. Số mũ được đo bằng số bit

Với số nguyên không âm \(e>0\), độ dài biểu diễn nhị phân là:

\[
b=\lfloor\log_2 e\rfloor+1.
\]

Do đó:

\[
2^{b-1}\leq e<2^b.
\]

Ví dụ, số mũ \(13\) có biểu diễn nhị phân:

\[
13=(1101)_2=1\cdot2^3+1\cdot2^2+0\cdot2^1+1\cdot2^0.
\]

Nó có 4 bit, dù giá trị số học là 13. Tổng quát, một số mũ có \(b\) bit có thể có giá trị xấp xỉ \(2^b\). Vì vậy, thuật toán thực hiện \(e\) phép nhân có thể cần thời gian hàm mũ theo độ dài mã hóa của số mũ.

Trường hợp \(e=0\) được xử lý riêng: với quy ước \(a^0=1\), thuật toán trả về 1 mà không cần vòng lặp.

## 2. Ý tưởng bình phương liên tiếp

Ta dùng hai quy tắc:

\[
a^{2q}=(a^q)^2,
\qquad
a^{2q+1}=a\cdot(a^q)^2.
\]

Mỗi lần chia số mũ cho 2, ta giảm khoảng một nửa giá trị còn lại. Đồng thời, ta bình phương cơ số để giữ đúng giá trị lũy thừa cần tính. Sau mỗi bước, một bit của số mũ được xử lý.

Một cách nhìn khác là viết:

\[
e=\sum_{i=0}^{b-1} e_i2^i,\qquad e_i\in\{0,1\}.
\]

Khi đó:

\[
a^e=\prod_{i:e_i=1}a^{2^i}.
\]

Các lũy thừa \(a^{2^i}\) được tạo bằng cách bình phương liên tiếp: \(a,a^2,a^4,a^8,\ldots\). Ta chỉ nhân vào kết quả những lũy thừa ứng với bit bằng 1.

## 3. Thuật toán lũy thừa nhanh

Phiên bản dưới đây tính \(a^e\bmod m\), trong đó \(e\geq0\) và \(m>0\). Bỏ các phép lấy modulo để nhận thuật toán tính lũy thừa nguyên chính xác.

~~~text
PowerMod(a, e, m):
    result = 1 mod m
    base = a mod m

    while e > 0:
        if e is odd:
            result = (result * base) mod m

        e = floor(e / 2)

        if e > 0:
            base = (base * base) mod m

    return result
~~~

Ở mỗi vòng lặp:

- Nếu bit thấp nhất của \(e\) bằng 1, nhân cơ số hiện tại vào kết quả.
- Chia \(e\) cho 2 để loại bỏ bit vừa xử lý.
- Nếu còn bit, bình phương cơ số để chuyển từ lũy thừa \(2^i\) sang \(2^{i+1}\).

Phép lấy modulo được thực hiện sau mỗi phép nhân để giữ các giá trị trung gian trong khoảng từ 0 đến \(m-1\). Với bài toán không modulo, các số trung gian sẽ tăng kích thước theo quá trình bình phương.

## 4. Ví dụ tính \(3^{13}\)

Ta có \(13=(1101)_2\), nên có 4 vòng lặp. Bắt đầu với kết quả bằng 1, cơ số bằng 3 và số mũ bằng 13.

| Số mũ trước bước | Bit thấp nhất | Kết quả sau bước | Cơ số sau bước |
|---:|:---:|---:|---:|
| 13 | 1 | \(1\cdot3=3\) | \(3^2=9\) |
| 6 | 0 | \(3\) | \(9^2=81\) |
| 3 | 1 | \(3\cdot81=243\) | \(81^2=6561\) |
| 1 | 1 | \(243\cdot6561=1594323\) | Không cần bình phương thêm |

Vì vậy:

\[
3^{13}=1\,594\,323.
\]

Số mũ có 4 bit, thuật toán thực hiện 4 lần kiểm tra bit, 3 lần nhân vào kết quả và 3 lần bình phương cơ số. Tổng cộng là 6 phép nhân số học. Với số mũ có \(b\) bit, số vòng lặp là \(b\), số phép nhân vào kết quả không vượt quá \(b\), và số phép bình phương không vượt quá \(b-1\).

## 5. Chứng minh tính đúng đắn bằng bất biến vòng lặp

Gọi \(E\) là số mũ ban đầu. Ở đầu mỗi vòng lặp, ta duy trì bất biến:

\[
result\cdot base^e\equiv a^E\pmod m.
\]

Nếu tính lũy thừa chính xác, bỏ ký hiệu modulo trong bất biến.

Ban đầu, kết quả bằng 1, cơ số bằng \(a\), số mũ còn lại bằng \(E\), nên:

\[
result\cdot base^e=1\cdot a^E=a^E.
\]

Xét một vòng lặp.

- Nếu \(e\) lẻ, ta cập nhật \(result'=result\cdot base\) rồi đặt \(e'=(e-1)/2\). Nếu \(e\) chẵn, giữ \(result'=result\) và đặt \(e'=e/2\).
- Sau đó, nếu \(e'>0\), ta đặt \(base'=base^2\). Khi đó \(base'^{\,e'}=base^{2e'}\).

Với \(e\) chẵn:

\[
result'\cdot base'^{\,e'}
=result\cdot(base^2)^{e/2}
=result\cdot base^e.
\]

Với \(e\) lẻ:

\[
result'\cdot base'^{\,e'}
=result\cdot base\cdot(base^2)^{(e-1)/2}
=result\cdot base^e.
\]

Do đó bất biến được bảo toàn qua mỗi vòng. Mỗi vòng chia \(e\) cho 2, nên sau hữu hạn bước \(e=0\). Khi vòng lặp kết thúc, bất biến trở thành:

\[
result\cdot base^0=result\equiv a^E\pmod m.
\]

Vì vậy thuật toán trả về đúng \(a^E\bmod m\).

## 6. Số phép nhân và độ phức tạp theo số bit của số mũ

Với \(e>0\), số vòng lặp bằng số bit:

\[
b=\lfloor\log_2 e\rfloor+1.
\]

Mỗi vòng có nhiều nhất hai phép nhân: một phép nhân kết quả với cơ số nếu bit hiện tại bằng 1, và một phép bình phương cơ số nếu còn bit cần xử lý. Vì vậy:

\[
\text{số phép nhân}=O(b)=O(\log e).
\]

Trong khi đó, phương pháp nhân lặp cần \(e-1\) phép nhân để tính \(a^e\). Nếu \(e\) có \(b\) bit, số phép nhân lặp có thể là \(\Theta(2^b)\), còn lũy thừa nhanh chỉ cần \(O(b)\) phép nhân.

Đây là phân tích theo **số phép toán số học**. Nó xem một phép nhân hai số nguyên là một đơn vị công việc, bất kể các số đó có bao nhiêu bit. Trong mô hình độ phức tạp bit, giả thiết này không còn phù hợp khi toán hạng tăng kích thước.

## 7. Lũy thừa modulo: số bit trung gian được khống chế

Lũy thừa modulo xuất hiện trong số học máy tính, kiểm tra số nguyên tố và mật mã. Ta cần tính:

\[
a^e\bmod m
\]

mà không tạo ra toàn bộ số \(a^e\), vốn có thể rất lớn.

Với \(m\geq2\), đặt \(L=\lceil\log_2 m\rceil\) là số bit cần để biểu diễn mô-đun. Trường hợp \(m=1\) cho kết quả 0 ngay. Vì sau mỗi phép nhân ta lấy phần dư modulo \(m\), cả kết quả và cơ số đều có không quá \(L\) bit. Do đó, mọi phép nhân làm việc với các toán hạng có kích thước \(O(L)\).

Gọi \(M(L)\) là chi phí bit để nhân hai số có tối đa \(L\) bit. Nếu phép giảm modulo cũng có chi phí \(O(M(L))\), thời gian bit của lũy thừa modulo là:

\[
O\bigl(\log e\cdot M(L)\bigr).
\]

Với phép nhân kiểu phổ thông, \(M(L)=O(L^2)\), nên cận tương ứng là:

\[
O(L^2\log e).
\]

Nếu dùng thuật toán nhân nhanh hơn, có thể thay \(M(L)\) bằng cận chi phí nhân phù hợp. Điểm quan trọng là số phép nhân chỉ phụ thuộc logarit của số mũ, còn chi phí mỗi phép nhân phụ thuộc số bit của mô-đun.

**Ví dụ.** Nếu số mũ có 2048 bit và mô-đun có 2048 bit, thuật toán chỉ cần tối đa khoảng 4096 phép nhân/bình phương trên các số có kích thước khoảng 2048 bit. Nó không tạo ra số nguyên có hàng triệu bit như khi tính lũy thừa chính xác.

## 8. Lũy thừa nguyên chính xác: đầu ra có thể rất lớn

Khi tính \(a^e\) mà không lấy modulo, các số trung gian tăng kích thước sau mỗi lần bình phương. Nếu \(|a|\geq2\), số bit của kết quả xấp xỉ:

\[
S=\lfloor e\log_2|a|\rfloor+1
=\Theta(e\log|a|).
\]

Vì \(e\) có thể gần \(2^b\), độ dài kết quả có thể tăng theo hàm mũ của số bit \(b\) của số mũ. Chỉ riêng việc ghi toàn bộ kết quả đã cần \(\Omega(S)\) bit thời gian đầu ra.

Lũy thừa nhanh vẫn giảm số phép nhân xuống \(O(b)\), nhưng không thể làm cho việc xuất một kết quả dài \(S\) bit chỉ tốn \(O(b)\) bit thời gian. Các phép nhân cuối cùng phải xử lý những số có kích thước gần \(S\).

Nếu dùng phép nhân phổ thông \(M(t)=O(t^2)\), kích thước toán hạng trong các lần bình phương tăng gần gấp đôi: \(t,2t,4t,\ldots,S\). Tổng chi phí các phép nhân bị chặn bởi một cấp tương đương phép nhân ở kích thước lớn nhất:

\[
O(t^2+(2t)^2+(4t)^2+\cdots+S^2)=O(S^2).
\]

Vì vậy, một cận đơn giản cho tính lũy thừa nguyên chính xác bằng lũy thừa nhanh với phép nhân phổ thông là \(O(S^2)\) bit phép toán, trong đó \(S\) là số bit của kết quả. Cận này phản ánh kích thước đầu ra; nó khác hẳn cận \(O(b)\) phép nhân số học.

Trường hợp \(|a|=0\), \(|a|=1\) hoặc \(e=0\) có thể xử lý riêng vì kết quả có kích thước rất nhỏ.

## 9. So sánh các cách tính

| Cách tính | Số phép nhân số học | Đặc điểm về bit |
|---|---:|---|
| Nhân lặp \(a\) thêm \(e-1\) lần | \(e-1\) | Số phép toán tăng theo giá trị số mũ |
| Lũy thừa nhanh chính xác | \(O(\log e)\) | Toán hạng tăng kích thước; đầu ra có thể rất dài |
| Lũy thừa nhanh modulo \(m\) | \(O(\log e)\) | Toán hạng được giữ dưới \(O(\log m)\) bit |

Khi đánh giá một chương trình tính lũy thừa, cần xác định rõ nó đang trả về số nguyên chính xác hay phần dư modulo. Hai yêu cầu có thể có cùng số phép nhân ở mức trừu tượng nhưng khác nhau rất lớn về chi phí bit và kích thước bộ nhớ.

## 10. Những lỗi thường gặp khi phân tích

1. **Viết \(O(\log e)\) rồi gọi đó là số bit thời gian.** Đây là số vòng lặp hoặc số phép nhân số học; phải nhân thêm chi phí bit của từng phép nhân.
2. **Dùng giá trị \(e\) thay cho độ dài mã hóa.** Đầu vào số mũ có \(b\) bit, với \(e<2^b\); thuật toán \(O(e)\) không phải đa thức theo số bit của số mũ.
3. **Bỏ qua kích thước kết quả chính xác.** Không thể xuất \(a^e\) nếu kết quả có \(S\) bit trong ít hơn \(\Omega(S)\) thời gian ghi đầu ra.
4. **Không lấy modulo trong vòng lặp khi chỉ cần phần dư.** Điều này làm các số trung gian lớn không cần thiết và có thể làm tăng mạnh chi phí bit.
5. **Không nêu chi phí phép nhân.** Cận bit phải dựa trên \(M(L)\) hoặc một mô hình nhân cụ thể, không chỉ đếm số lần gọi phép nhân.

## 11. Quy trình phân tích một thuật toán lũy thừa

Khi phân tích thuật toán tính lũy thừa, hãy thực hiện theo thứ tự:

1. Xác định số mũ \(e\) được mã hóa nhị phân và tính số bit \(b=\lfloor\log_2e\rfloor+1\).
2. Đếm số vòng lặp và số phép nhân: lũy thừa nhanh dùng \(O(b)\) phép nhân.
3. Xác định có lấy modulo hay không.
4. Nếu có modulo, đặt \(L\) là số bit của mô-đun và tính chi phí theo \(O(bM(L))\) với mô hình nhân/chia đã nêu.
5. Nếu tính chính xác, ước lượng số bit \(S\) của đầu ra và tính chi phí các phép nhân theo kích thước toán hạng đang tăng.
6. Tách riêng thời gian tính toán, bộ nhớ trung gian và thời gian ghi kết quả nếu đầu ra được xuất tường minh.

Lũy thừa nhanh cho thấy cách biểu diễn nhị phân có thể biến một thuật toán tuyến tính theo giá trị số mũ thành thuật toán chỉ cần số phép nhân tuyến tính theo số bit của số mũ. Phân tích bit đầy đủ còn phải xét độ dài các toán hạng: phép modulo giữ chúng nhỏ, trong khi lũy thừa chính xác có thể tạo ra đầu ra khổng lồ.
