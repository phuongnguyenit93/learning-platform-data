# Lũy thừa nhanh theo số bit của số mũ

Lũy thừa nhanh tính \(a^e\) bằng cách khai thác biểu diễn nhị phân của số mũ \(e\). Thay vì nhân \(a\) với chính nó \(e-1\) lần, thuật toán bình phương kết quả ở mỗi bit và chỉ nhân thêm \(a\) khi bit đang xét bằng 1. Vì số bit của \(e\) là \(k=\lfloor\log_2 e\rfloor+1\), thuật toán chỉ cần \(O(k)=O(\log e)\) phép nhân số học.

Tuy nhiên, số phép nhân không phải toàn bộ chi phí khi các toán hạng là số nguyên lớn. Nếu tính chính xác \(a^e\), số bit của kết quả có thể tỷ lệ với \(e\), tức tăng theo hàm mũ của số bit \(k\) của số mũ. Phân tích bit phải tính cả kích thước các toán hạng, chi phí nhân số nguyên lớn và chi phí ghi kết quả. Với lũy thừa modulo, kết quả và các giá trị trung gian được giữ nhỏ hơn mô-đun, nên ta có một cận bit khác và thường hữu ích hơn trong mật mã.

Bài học thuộc chương **Độ phức tạp bit** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô tả thuật toán lũy thừa nhanh bằng biểu diễn nhị phân của số mũ.
- Chứng minh tính đúng đắn bằng bất biến tiền tố bit.
- Đếm chính xác số phép bình phương và phép nhân bổ sung.
- Phân biệt số phép toán số học với độ phức tạp bit.
- Phân tích kích thước kết quả \(a^e\) và chi phí nhân số nguyên lớn.
- Phân tích lũy thừa modulo khi các toán hạng bị chặn bởi mô-đun.
- Nhận diện giới hạn do kích thước đầu ra, bộ nhớ và cách cài đặt.

## 1. Số mũ được biểu diễn bằng bao nhiêu bit?

Trong bài này, trước hết xét số nguyên không âm \(e\). Với \(e\geq1\), biểu diễn nhị phân có dạng:

\[
e=(b_{k-1}b_{k-2}\ldots b_1b_0)_2
\]

trong đó \(b_{k-1}=1\) và mỗi bit \(b_i\) thuộc \(\{0,1\}\). Số bit là:

\[
\boxed{k=\lfloor\log_2 e\rfloor+1}
\]

Ví dụ:

| Số mũ \(e\) | Nhị phân | Số bit \(k\) | Số bit 1 |
|---:|---:|---:|---:|
| 1 | \(1\) | 1 | 1 |
| 5 | \(101\) | 3 | 2 |
| 13 | \(1101\) | 4 | 3 |
| 31 | \(11111\) | 5 | 5 |
| 32 | \(100000\) | 6 | 1 |

Đặt:

\[
\operatorname{popcount}(e)=\sum_{i=0}^{k-1}b_i
\]

là số bit 1 trong biểu diễn nhị phân.

Đối với \(e=0\), biểu diễn nhị phân là 0 theo quy ước thông thường và \(a^0=1\) theo quy ước của bài toán. Thuật toán có thể trả về ngay mà không cần phép nhân.

## 2. Ý tưởng bình phương và nhân theo bit

Ta xử lý các bit của \(e\) từ trái sang phải. Giả sử đã đọc một tiền tố nhị phân có giá trị \(p\), khi đó kết quả tạm thời là:

\[
r=a^p
\]

Khi đọc bit tiếp theo \(b\in\{0,1\}\), giá trị tiền tố mới là:

\[
p'=2p+b
\]

Vì vậy:

\[
a^{p'}=a^{2p+b}=(a^p)^2a^b
\]

Ta chỉ cần:

1. Bình phương kết quả hiện tại: \(r\leftarrow r^2\).
2. Nếu bit mới bằng 1, nhân thêm cơ số: \(r\leftarrow r\cdot a\).

Mỗi bit sau bit đầu tiên cần một phép bình phương và tối đa một phép nhân bổ sung.

## 3. Mã giả lũy thừa nhanh

Thuật toán dưới đây tính chính xác lũy thừa nguyên với \(e\geq0\):

~~~text
FAST-POWER(a, e):
    if e < 0:
        report "negative exponent is not an integer power"
        return ERROR

    if e == 0:
        return 1

    bits = binary representation of e
    result = a

    for bit in bits after the first bit:
        result = result * result

        if bit == 1:
            result = result * a

    return result
~~~

Bit đầu tiên luôn bằng 1, nên ta khởi tạo result bằng \(a\) thay vì thực hiện một phép nhân thừa \(1\cdot a\).

Nếu cần tính lũy thừa với số mũ âm trên số hữu tỉ, kết quả là nghịch đảo \(1/a^{|e|}\) khi \(a\ne0\). Nếu tính modulo \(m\), số mũ âm chỉ có nghĩa khi \(a\) có nghịch đảo modulo \(m\), tức \(\gcd(a,m)=1\). Hai trường hợp đó cần được xử lý riêng.

## 4. Chứng minh tính đúng đắn bằng bất biến

Ta chứng minh thuật toán trả về \(a^e\).

**Bất biến:** Sau khi xử lý một tiền tố nhị phân có giá trị \(p\), biến result bằng:

\[
result=a^p
\]

### 4.1. Khởi tạo

Bit đầu tiên của biểu diễn nhị phân của \(e>0\) luôn là 1. Tiền tố ban đầu có giá trị \(p=1\), và thuật toán gán:

\[
result=a=a^1
\]

Bất biến đúng trước khi xử lý các bit còn lại.

### 4.2. Duy trì

Giả sử bất biến đúng trước khi đọc bit tiếp theo \(b\). Giá trị tiền tố mới là \(p'=2p+b\).

Thuật toán bình phương:

\[
result^2=(a^p)^2=a^{2p}
\]

Nếu \(b=0\), không cần nhân thêm và \(a^{2p}=a^{p'}\).

Nếu \(b=1\), thuật toán nhân thêm \(a\):

\[
result^2a=a^{2p+1}=a^{p'}
\]

Vì vậy, bất biến tiếp tục đúng sau mỗi bit.

### 4.3. Kết thúc

Sau khi xử lý hết \(k\) bit, tiền tố chính là toàn bộ số mũ \(e\). Theo bất biến:

\[
result=a^e
\]

Thuật toán trả về đúng kết quả.

## 5. Đếm số phép nhân

Với \(e>0\) có \(k\) bit:

- Có \(k-1\) bit sau bit đầu tiên, nên có đúng \(k-1\) phép bình phương.
- Mỗi bit 1 sau bit đầu tiên tạo một phép nhân bổ sung với \(a\). Có \(\operatorname{popcount}(e)-1\) phép như vậy.

Tổng số phép nhân của mã giả:

\[
\boxed{
N_{\mathrm{mul}}
=(k-1)+(\operatorname{popcount}(e)-1)
=k+\operatorname{popcount}(e)-2
}
\]

Vì:

\[
1\leq\operatorname{popcount}(e)\leq k
\]

nên:

\[
k-1\leq N_{\mathrm{mul}}\leq2k-2
\]

với \(e>0\). Do đó:

\[
\boxed{N_{\mathrm{mul}}=O(k)=O(\log e)}
\]

Đây là số phép nhân số học, chưa phải số phép toán bit.

## 6. Ví dụ tính \(a^{13}\)

Ta có:

\[
13=(1101)_2
\]

Khởi tạo result bằng \(a\) từ bit đầu tiên 1. Sau đó xử lý ba bit còn lại:

| Bit mới | Thao tác | Giá trị số mũ tiền tố | Kết quả |
|---:|---|---:|---|
| Khởi tạo 1 | Gán \(result=a\) | 1 | \(a\) |
| 1 | Bình phương rồi nhân \(a\) | 3 | \(a^3\) |
| 0 | Bình phương | 6 | \(a^6\) |
| 1 | Bình phương rồi nhân \(a\) | 13 | \(a^{13}\) |

Số phép bình phương là \(k-1=3\). Số bit 1 là 3, nên có thêm \(3-1=2\) phép nhân với \(a\). Tổng cộng 5 phép nhân.

Nếu nhân tuần tự \(a\) với chính nó 12 lần, ta cần 12 phép nhân. Lũy thừa nhanh giảm số phép nhân từ tuyến tính theo giá trị \(e\) xuống tuyến tính theo số bit \(k\).

## 7. Phân tích trong mô hình phép toán số học

Nếu xem mỗi phép nhân số nguyên là một thao tác có chi phí hằng số, thuật toán có:

\[
T_{\mathrm{arith}}(e)=O(k)=O(\log e)
\]

Đây là mô hình phù hợp khi các số luôn nằm trong một kiểu số có độ rộng cố định và phép nhân của kiểu đó được xem là \(O(1)\).

Nhưng khi tính \(a^e\) chính xác bằng số nguyên lớn, độ dài toán hạng tăng theo từng bước. Phép nhân hai số 16 bit và phép nhân hai số hàng triệu bit không có cùng chi phí. Khi đó cần chuyển sang mô hình bit.

## 8. Kích thước bit của kết quả chính xác

Giả sử \(a\) là số nguyên với \(|a|\geq2\). Độ dài bit của \(a\) là:

\[
b=\lfloor\log_2|a|\rfloor+1
\]

Kết quả \(a^e\) có độ dài bit xấp xỉ:

\[
L=\lfloor e\log_2|a|\rfloor+1
\]

Do \(\log_2|a|=\Theta(b)\), ta có:

\[
\boxed{L=\Theta(eb)}
\]

Đây là kích thước của kết quả cần vật chất hóa. Nếu \(a=0,1,-1\), kết quả có thể có kích thước hằng số; công thức trên dành cho \(|a|\geq2\).

### 8.1. Ví dụ đầu ra tăng theo giá trị số mũ

Giả sử cơ số \(a=2\), khi đó:

\[
2^e
\]

có đúng \(e+1\) bit. Nếu số mũ có \(k\) bit thì giá trị \(e\) có thể gần \(2^k\), nên kết quả có thể cần gần \(2^k\) bit.

Ví dụ:

\[
e=2^{20}
\]

có biểu diễn nhị phân gồm 21 bit, nhưng \(2^e\) có \(e+1=1\,048\,577\) bit.

Vì vậy, không thể mô tả chi phí tính và xuất \(a^e\) chỉ bằng \(O(k)\) bit operations. Thuật toán chỉ dùng \(O(k)\) phép nhân, nhưng các phép nhân ngày càng lớn và đầu ra tự nó đã có thể rất dài.

## 9. Mô hình chi phí nhân số nguyên lớn

Gọi \(M(s)\) là số phép toán bit cần để nhân hai số nguyên có tối đa \(s\) bit. Một số lựa chọn:

| Phương pháp | Cận chi phí nhân hai số \(s\) bit |
|---|---|
| Nhân kiểu phổ thông (schoolbook) | \(O(s^2)\) |
| Karatsuba | \(O(s^{\log_2 3})\) |
| Các thuật toán nhân nhanh hơn | Gần tuyến tính theo \(s\), với các hệ số logarit |

Ta không cần cố định một thuật toán nhân cụ thể. Phân tích lũy thừa nhanh có thể biểu diễn theo hàm \(M(s)\), rồi thay bằng cận của phép nhân được dùng trong hệ thống.

Phép bình phương đôi khi có cài đặt chuyên biệt nhanh hơn phép nhân hai toán hạng khác nhau. Nếu mô hình có hàm \(S(s)\) cho chi phí bình phương, có thể dùng \(S(s)\) riêng; để đơn giản, bài này dùng \(M(s)\) làm cận chung.

## 10. Bit complexity khi tính chính xác \(a^e\)

Với thuật toán đọc bit từ trái sang phải, số mũ tiền tố tăng theo quy tắc:

\[
p'=2p+b_i
\]

Khi đó kết quả tạm thời có dạng \(a^p\). Với \(|a|\geq2\), độ dài của kết quả tạm thời tỷ lệ với \(p\cdot b\). Mỗi vòng bình phương làm số mũ tiền tố ít nhất tăng gấp đôi, nên kích thước toán hạng tăng theo cấp số nhân qua các vòng.

Nếu gọi \(L\) là số bit của kết quả cuối cùng, một cận an toàn là:

\[
\boxed{T_{\mathrm{bit}}=O(k\,M(L))}
\]

vì có \(O(k)\) phép nhân và mỗi phép nhân xử lý các toán hạng không quá \(L\) bit.

Với các hàm chi phí nhân thông dụng có tính đều đặn, trong đó tổng chi phí nhân trên các kích thước tăng hình học bị chặn bởi một hằng số nhân với chi phí ở kích thước cuối, ta có cận chặt hơn:

\[
\boxed{T_{\mathrm{bit}}=O(M(L))}
\]

Ý tưởng là các kích thước trung gian tăng gần gấp đôi. Tổng:

\[
M(L_1)+M(L_2)+\cdots+M(L_{k-1})
\]

được chi phối bởi một số hạng cuối khi \(M(s)\) tăng đủ đều theo \(s\). Với nhân schoolbook, tổng các bình phương kích thước hình học là một cấp số nhân và có bậc \(O(L^2)\), không phải \(O(kL^2)\).

Ngoài chi phí tính toán, chỉ riêng việc ghi \(L\) bit đầu ra đã cần:

\[
\boxed{\Omega(L)}
\]

thao tác bit hoặc thao tác xuất ký tự theo mô hình tương ứng. Vì vậy, khi tính lũy thừa chính xác, đầu ra lớn là một giới hạn không thể loại bỏ bằng cách tối ưu số phép nhân.

### 10.1. Cận với phép nhân schoolbook

Nếu:

\[
M(L)=O(L^2)
\]

thì với tính chất tăng kích thước hình học của các trung gian:

\[
T_{\mathrm{bit}}=O(L^2)
\]

theo cận tổng hình học. Cộng chi phí đọc số mũ và ghi kết quả, cận vẫn bị chi phối bởi \(O(L^2)\) khi \(L\) đủ lớn.

### 10.2. Bộ nhớ

Để lưu kết quả chính xác, cần \(\Theta(L)\) bit. Các phép nhân số nguyên lớn thường cần vùng nhớ tạm cùng bậc với kích thước toán hạng. Vì vậy, bộ nhớ làm việc có thể là \(O(L)\) bit với cài đặt tái sử dụng bộ đệm phù hợp; một thư viện có thể cần thêm bộ nhớ tạm tùy thuật toán nhân.

## 11. Vì sao O(log e) phép nhân không đồng nghĩa đa thức theo đầu vào?

Đầu vào của phép tính gồm biểu diễn của cơ số \(a\) và số mũ \(e\). Nếu số mũ có \(k\) bit thì:

\[
e<2^k
\]

Nhưng kết quả chính xác có thể cần:

\[
L=\Theta(eb)=\Theta(2^k b)
\]

bit trong trường hợp số mũ gần cực đại của miền \(k\) bit.

Một thuật toán không thể ghi một đầu ra có \(L\) bit trong thời gian nhỏ hơn \(\Omega(L)\). Vì vậy, dù thuật toán dùng \(O(k)\) phép nhân số học, nó không thể tính và xuất kết quả chính xác trong thời gian đa thức theo \(k\) nếu \(L\) tăng theo hàm mũ của \(k\).

Đây không phải nhược điểm của lũy thừa nhanh. Đó là chi phí bắt buộc của việc biểu diễn kết quả. Nếu bài toán chỉ cần một phần dư modulo, ta có thể tránh tạo số nguyên khổng lồ.

## 12. Lũy thừa nhanh modulo

Cho số nguyên \(a\), số mũ \(e\geq0\) và mô-đun \(m>1\). Ta cần tính:

\[
a^e\bmod m
\]

Sau mỗi phép nhân, lấy phần dư modulo \(m\). Vì phần dư luôn nằm trong khoảng:

\[
0\leq r<m
\]

nên mỗi giá trị trung gian chỉ cần tối đa:

\[
q=\lceil\log_2 m\rceil
\]

bit.

Mã giả:

~~~text
MODULAR-POWER(a, e, m):
    require m > 1 and e >= 0

    if e == 0:
        return 1 mod m

    bits = binary representation of e
    a = a mod m
    result = a

    for bit in bits after the first bit:
        result = (result * result) mod m

        if bit == 1:
            result = (result * a) mod m

    return result
~~~

Đây là cùng cấu trúc bình phương và nhân. Phép lấy modulo sau mỗi phép nhân giữ kích thước trung gian bị chặn bởi số bit của \(m\).

## 13. Chứng minh tính đúng đắn của lũy thừa modulo

Ta dùng bất biến:

\[
result\equiv a^p\pmod m
\]

trong đó \(p\) là giá trị của tiền tố bit đã xử lý.

Ban đầu \(p=1\), và:

\[
result=a\bmod m
\]

nên bất biến đúng.

Khi đọc bit tiếp theo \(b\), tiền tố mới \(p'=2p+b\). Bình phương modulo:

\[
result^2\equiv a^{2p}\pmod m
\]

Nếu \(b=1\), nhân thêm \(a\):

\[
result^2a\equiv a^{2p+1}\pmod m
\]

Nếu \(b=0\), chỉ cần bình phương. Bất biến được duy trì.

Sau bit cuối, \(p=e\), nên:

\[
result\equiv a^e\pmod m
\]

Thuật toán trả về đúng phần dư.

## 14. Bit complexity của lũy thừa modulo

Gọi:

- \(k\): số bit của số mũ \(e\).
- \(q=\lceil\log_2m\rceil\): số bit của mô-đun.
- \(b_a\): số bit của cơ số đầu vào \(a\).
- \(M(q)\): chi phí nhân hai số có tối đa \(q\) bit.
- \(D(q)\): chi phí rút gọn tích có tối đa \(2q\) bit theo mô-đun \(q\) bit.
- \(R(b_a,q)\): chi phí đưa cơ số đầu vào về phần dư modulo \(m\).

Mỗi vòng xử lý một bit thực hiện tối đa hai phép nhân modulo. Có \(k-1\) vòng, nên số phép nhân modulo là \(O(k)\).

Mỗi phép nhân modulo gồm nhân hai số \(q\) bit rồi rút gọn theo \(m\). Do đó:

\[
\boxed{
T_{\mathrm{mod}}(k,q)
=O(R(b_a,q)+k(M(q)+D(q)))
}
\]

Nếu cơ số đầu vào đã được chuẩn hóa trong khoảng từ 0 đến \(m-1\), có thể bỏ thành phần \(R(b_a,q)\). Với các cài đặt số nguyên lớn thông dụng có phép chia hoặc rút gọn trong \(O(M(q))\), ta có:

\[
\boxed{T_{\mathrm{mod}}(k,q)=O(R(b_a,q)+kM(q))}
\]

Nếu dùng phép nhân schoolbook và phép chia dài cơ bản:

\[
M(q)=O(q^2),\qquad D(q)=O(q^2)
\]

nên:

\[
\boxed{T_{\mathrm{mod}}(k,q)=O(R(b_a,q)+kq^2)}
\]

Bộ nhớ phụ là \(O(q)\) bit cho các giá trị trung gian và bộ đệm số học, ngoài phần lưu đầu vào.

Khác với lũy thừa chính xác, kết quả modulo chỉ có \(q\) bit, không tăng theo giá trị số mũ. Vì vậy, thuật toán có thời gian đa thức theo \(k\) và \(q\) trong mô hình bit.

## 15. Ví dụ: tính \(7^{13}\bmod 11\)

Ta có:

\[
13=(1101)_2
\]

Khởi tạo:

\[
result=7
\]

Xử lý các bit còn lại:

| Bit | Thao tác | Giá trị modulo 11 |
|---:|---|---:|
| Khởi tạo 1 | \(7\) | 7 |
| 1 | \(7^2\cdot7\bmod11\) | \(49\cdot7\bmod11=2\) |
| 0 | \(2^2\bmod11\) | 4 |
| 1 | \(4^2\cdot7\bmod11\) | \(16\cdot7\bmod11=2\) |

Vậy:

\[
\boxed{7^{13}\bmod11=2}
\]

Ở mọi bước, kết quả trung gian nhỏ hơn 11 và chỉ cần 4 bit để biểu diễn.

## 16. So sánh lũy thừa chính xác và lũy thừa modulo

| Thuộc tính | Tính chính xác \(a^e\) | Tính \(a^e\bmod m\) |
|---|---|---|
| Số vòng xử lý bit | \(O(k)\) | \(O(k)\) |
| Kích thước trung gian | Tăng đến \(L=\Theta(eb)\) với \(|a|\geq2\) | Bị chặn bởi \(q=O(\log m)\) bit |
| Số phép nhân số học | \(O(k)\) | \(O(k)\) phép nhân modulo |
| Bit complexity điển hình | \(O(M(L))\) với chi phí nhân đều đặn | \(O(kM(q))\) khi rút gọn tốn \(O(M(q))\) |
| Kích thước đầu ra | Có thể rất lớn | Tối đa \(q\) bit |
| Bộ nhớ chính | \(O(L)\) bit | \(O(q)\) bit |

Hai bài toán dùng cùng ý tưởng nhưng có kích thước trung gian khác nhau. Đây là lý do phân tích bit không thể chỉ đếm số vòng lặp hoặc số phép nhân.

## 17. Trường hợp đặc biệt và kiểm tra đầu vào

Một cài đặt đầy đủ nên xác định rõ:

- \(e=0\): trả về 1, hoặc \(1\bmod m\) trong bài toán modulo.
- \(e=1\): trả về \(a\), hoặc \(a\bmod m\).
- \(a=0\): với \(e>0\), kết quả là 0; cần xử lý riêng nếu bài toán cho phép \(0^0\).
- \(a=1\): kết quả luôn là 1.
- \(a=-1\): kết quả phụ thuộc tính chẵn lẻ của \(e\).
- \(e<0\): không phải lũy thừa nguyên thông thường; trong modulo cần kiểm tra nghịch đảo tồn tại.
- \(m\leq1\): không phải mô-đun hợp lệ theo quy ước đang dùng.

Nếu cơ số âm và số mũ nguyên không âm, thuật toán bình phương và nhân vẫn đúng. Dấu của kết quả được quyết định bởi tính chẵn lẻ của số mũ.

## 18. Ứng dụng trong mật mã

Lũy thừa modulo là thao tác cơ bản trong nhiều hệ mật mã khóa công khai. Một phép tính có dạng:

\[
c=m^e\bmod N
\]

hoặc:

\[
m=c^d\bmod N
\]

Trong RSA, số mũ và mô-đun có thể có hàng trăm hoặc hàng nghìn bit. Lũy thừa nhanh làm số phép nhân modulo tỷ lệ với số bit của số mũ thay vì giá trị số mũ.

Tuy nhiên, phân tích thời gian thông thường chưa đủ để đánh giá an toàn mật mã. Nếu nhánh điều kiện theo bit 1 làm thời gian chạy phụ thuộc vào bit của số mũ bí mật, thời gian có thể rò rỉ thông tin qua kênh kề thời gian (timing side channel).

Các cài đặt mật mã thường dùng thuật toán thời gian hằng (constant-time) hoặc phương pháp xử lý bit được thiết kế để giảm phụ thuộc dữ liệu bí mật. Cần tránh tự viết phép lũy thừa modulo cho khóa bí mật nếu thư viện mật mã đã cung cấp triển khai đã được kiểm tra.

## 19. Cài đặt và đo hiệu năng

Khi triển khai lũy thừa nhanh, cần ghi rõ:

- Kiểu số có độ rộng cố định hay số nguyên lớn tùy ý.
- Có tràn số hay không; nếu có, tràn được phát hiện hay bị bỏ qua.
- Phép nhân dùng schoolbook, Karatsuba hay thuật toán khác.
- Phép modulo hoặc phép chia có chi phí nào.
- Số bit của cơ số, số mũ và mô-đun.
- Kích thước kết quả chính xác nếu không dùng modulo.
- Bộ nhớ đỉnh và số byte được cấp phát.

Để đo thực nghiệm, nên thay đổi độc lập:

1. Số bit \(k\) của số mũ.
2. Số bit \(b\) của cơ số.
3. Số bit \(q\) của mô-đun.
4. Mật độ bit 1 của số mũ.
5. Kiểu phép nhân và cấu hình thư viện số nguyên lớn.

Với lũy thừa chính xác, đo thời gian theo \(k\) một mình có thể gây hiểu nhầm vì kích thước kết quả còn phụ thuộc giá trị số mũ. Với lũy thừa modulo, cần theo dõi cả \(k\) và \(q\), vì \(k\) quyết định số vòng còn \(q\) quyết định chi phí mỗi phép nhân modulo.

## 20. Những lỗi thường gặp

- **Gọi \(O(\log e)\) là bit complexity hoàn chỉnh.** Đây chỉ là số phép nhân số học; kích thước toán hạng có thể tăng theo \(e\).
- **Dùng giá trị số mũ thay cho số bit.** Nếu \(e\) có \(k\) bit thì \(e\) có thể gần \(2^k\).
- **Quên tính kích thước đầu ra.** Với \(|a|\geq2\), \(a^e\) có thể cần \(\Theta(eb)\) bit.
- **Cho rằng lũy thừa nhanh luôn chạy đa thức theo số bit đầu vào.** Nếu phải xuất toàn bộ kết quả chính xác, đầu ra có thể dài theo hàm mũ của \(k\).
- **Không rút gọn modulo sau từng phép nhân.** Trung gian có thể tăng rất lớn và làm mất lợi ích của lũy thừa modulo.
- **Tính mỗi phép nhân số nguyên lớn là \(O(1)\).** Chi phí phụ thuộc độ dài bit của các toán hạng.
- **Đếm sai số phép nhân.** Với cách khởi tạo từ bit đầu tiên, số phép nhân là \(k+\operatorname{popcount}(e)-2\) cho \(e>0\).
- **Bỏ qua số mũ bằng 0 hoặc âm.** Các trường hợp này cần quy ước và xử lý riêng.
- **Nhầm số phép nhân modulo với phép nhân số nguyên không giới hạn.** Mô-đun giữ kích thước trung gian ở \(O(q)\) bit.
- **Bỏ qua rò rỉ thời gian trong mật mã.** Nhánh phụ thuộc bit bí mật có thể tạo kênh kề.

## 21. Bài tập tự luyện

**Bài 1.** Số mũ \(e=45\) có bao nhiêu bit và bao nhiêu bit 1? Theo thuật toán trong bài, cần bao nhiêu phép bình phương và bao nhiêu phép nhân bổ sung?

**Gợi ý đáp án:**

\[
45=(101101)_2
\]

Do đó \(k=6\), \(\operatorname{popcount}(45)=4\). Số phép bình phương là \(k-1=5\); số phép nhân bổ sung là \(4-1=3\). Tổng cộng 8 phép nhân.

**Bài 2.** Cơ số \(a\) có 12 bit, \(|a|\geq2\), và số mũ \(e=1\,000\). Ước lượng bậc số bit của kết quả chính xác \(a^e\).

**Gợi ý đáp án:** Với \(b=12\), độ dài kết quả \(L=\Theta(eb)=\Theta(12\,000)\) bit. Giá trị gần đúng hơn là \(\lfloor e\log_2|a|\rfloor+1\).

**Bài 3.** Mô-đun \(m\) có \(q=2\,048\) bit, số mũ có \(k=3\,072\) bit. Nếu dùng phép nhân schoolbook và phép chia dài, cận bit complexity của lũy thừa modulo là bao nhiêu?

**Gợi ý đáp án:**

\[
O(kq^2)=O(3\,072\cdot2\,048^2)
\]

bit operations, bỏ qua hằng số và chi phí khởi tạo. Cận tổng quát là \(O(k(M(q)+D(q)))\).

**Bài 4.** Vì sao thuật toán dùng \(O(k)\) phép nhân vẫn có thể cần thời gian mũ theo \(k\) khi tính chính xác \(a^e\)?

**Gợi ý đáp án:** Số mũ \(e\) có thể gần \(2^k\). Với \(|a|\geq2\), kết quả có \(\Theta(eb)\) bit, có thể là \(\Theta(2^k b)\). Chỉ riêng việc xuất kết quả đã cần thời gian ít nhất tỷ lệ với số bit đầu ra.

## Kết luận

Lũy thừa nhanh xử lý biểu diễn nhị phân của số mũ, dùng \(k-1\) phép bình phương và \(\operatorname{popcount}(e)-1\) phép nhân bổ sung, nên cần \(O(k)\) phép nhân số học. Khi tính chính xác \(a^e\), kích thước kết quả có thể là \(\Theta(eb)\) bit và chi phí nhân phải được phân tích theo độ dài toán hạng; không thể đồng nhất \(O(\log e)\) phép nhân với \(O(\log e)\) bit operations. Khi tính modulo \(m\), rút gọn sau mỗi phép nhân giữ trung gian ở \(O(\log m)\) bit, cho cận điển hình \(O(kM(\log m))\). Phân tích đúng cần nêu rõ đang tính kết quả chính xác hay phần dư, mô hình nhân số nguyên, kích thước đầu vào, đầu ra và bộ nhớ.
