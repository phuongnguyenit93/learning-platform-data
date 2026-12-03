# Chỉ số tăng theo cộng, nhân hoặc lũy thừa

Số lần một vòng lặp chạy phụ thuộc vào cách chỉ số thay đổi sau mỗi lượt. Nếu chỉ số tăng thêm một lượng cố định, số lượt thường tăng tuyến tính theo giới hạn. Nếu chỉ số được nhân với một hệ số lớn hơn 1, số lượt thường tăng theo logarit. Nếu mỗi lượt nâng chỉ số lên một lũy thừa, số lượt có thể giảm xuống cỡ \(\log\log n\), thậm chí chậm hơn theo hàm logarit lặp.

Để phân tích đúng, cần viết chỉ số sau \(k\) lần cập nhật, rồi tìm giá trị \(k\) nhỏ nhất khiến điều kiện vòng lặp không còn đúng. Cách làm này biến việc đếm vòng lặp thành giải một bất đẳng thức.

Bài học tập trung vào ba quy luật tăng chỉ số: cộng, nhân và lũy thừa. Nội dung cũng phân biệt phép bình phương chỉ số với việc lấy số mũ của chính chỉ số, phân tích vòng lặp lồng nhau và chỉ ra vì sao số lượt lặp chưa phải lúc nào cũng bằng tổng thời gian chạy.

## 1. Mô hình chung: tìm thời điểm chỉ số vượt ngưỡng

Xét một vòng lặp có chỉ số \(x\), bắt đầu từ \(x_0\), cập nhật theo một quy luật xác định và tiếp tục khi \(x\le n\).

Gọi \(x_k\) là giá trị chỉ số sau \(k\) lần cập nhật. Nếu mỗi lần lặp thực hiện một lượng công việc hằng số, số lần lặp chính là số giá trị \(x_k\) còn thỏa điều kiện vòng lặp.

Ta tìm số nguyên nhỏ nhất \(k\) sao cho:

\[
x_k>n.
\]

Khi đó, số lần lặp là \(k\), nếu điều kiện được kiểm tra trước mỗi lượt và chỉ số bắt đầu thỏa điều kiện.

Quy trình tổng quát:

1. Ghi giá trị ban đầu \(x_0\).
2. Viết quy luật cập nhật để biểu diễn \(x_k\).
3. Giải bất đẳng thức \(x_k>n\).
4. Lấy số nguyên nhỏ nhất thỏa mãn.
5. Nhân số lượt lặp với chi phí thân vòng lặp, nếu mỗi lượt không có chi phí hằng số.

Trong phân tích tiệm cận, các hằng số như giá trị ban đầu và bước tăng cố định thường không làm thay đổi bậc tăng trưởng. Tuy nhiên, chúng vẫn quan trọng để bảo đảm vòng lặp thực sự tiến triển và kết thúc.

## 2. Chỉ số tăng theo phép cộng: Θ(n)

Xét vòng lặp:

~~~python
i = 0
while i < n:
    process(i)
    i += 1
~~~

Sau mỗi lượt, chỉ số tăng thêm 1. Sau \(k\) lần cập nhật:

\[
i_k=0+k=k.
\]

Vòng lặp tiếp tục khi \(i_k<n\), tức là \(k<n\). Với \(n\) nguyên dương, vòng lặp chạy đúng \(n\) lần:

\[
T(n)=\Theta(n)
\]

nếu process có chi phí hằng số.

### Bước cộng là một hằng số bất kỳ

Nếu mỗi lần tăng thêm \(c>0\):

~~~python
i = 3
while i <= n:
    process(i)
    i += c
~~~

Sau \(k\) lần cập nhật:

\[
i_k=3+kc.
\]

Vòng lặp dừng khi \(3+kc>n\). Số lần lặp là:

\[
k_{\min}
=
\left\lfloor\frac{n-3}{c}\right\rfloor+1
\]

khi \(n\ge3\). Với \(c\) là hằng số dương:

\[
T(n)=\Theta(n).
\]

Bước tăng có thể là 1, 2, 10 hoặc một hằng số khác; số lượt vẫn cùng bậc tuyến tính. Nếu bước tăng phụ thuộc vào \(n\) hoặc vào \(i\), cần lập lại phương trình thay vì áp dụng kết luận này.

### Cộng một lượng phụ thuộc chỉ số

Không phải mọi cập nhật có dấu cộng đều là tăng tuyến tính. Ví dụ:

~~~python
i = 1
while i <= n:
    process(i)
    i += i
~~~

Cập nhật i += i tương đương nhân đôi, nên chỉ số tăng theo cấp số nhân và số lượt là \(\Theta(\log n)\). Cần phân loại theo công thức cập nhật thực tế, không chỉ dựa vào ký hiệu cộng.

## 3. Chỉ số tăng theo phép nhân: Θ(log n)

Xét vòng lặp:

~~~python
i = 1
while i <= n:
    process(i)
    i *= 2
~~~

Sau mỗi lần cập nhật, chỉ số được nhân đôi. Sau \(k\) lần cập nhật:

\[
i_k=2^k.
\]

Vòng lặp dừng ở lần đầu tiên \(2^k>n\). Lấy logarit cơ số 2:

\[
k>\log_2 n.
\]

Số lần lặp là:

\[
\lfloor\log_2 n\rfloor+1
\]

với \(n\ge1\). Vì vậy:

\[
T(n)=\Theta(\log n)
\]

nếu thân vòng lặp có chi phí hằng số.

### Nhân với một hệ số cố định

Tổng quát, nếu:

\[
i_{k+1}=q i_k,\qquad q>1,\quad i_0>0,
\]

thì:

\[
i_k=i_0q^k.
\]

Điều kiện dừng \(i_k>n\) tương đương:

\[
i_0q^k>n
\quad\Longrightarrow\quad
k>\log_q(n/i_0).
\]

Do đó:

\[
k_{\min}
=
\left\lfloor\log_q(n/i_0)\right\rfloor+1
\]

khi \(n\ge i_0\). Với \(q\) và \(i_0\) là các hằng số phù hợp:

\[
T(n)=\Theta(\log n).
\]

Cơ số logarit không ảnh hưởng bậc tiệm cận vì:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hai logarit khác cơ số chỉ chênh nhau một hệ số hằng số.

### Điều kiện để vòng lặp kết thúc

Kết luận trên cần \(q>1\) và \(i_0>0\). Nếu i bắt đầu từ 0 rồi nhân đôi, chỉ số luôn bằng 0. Nếu nhân với 1, chỉ số không thay đổi. Nếu nhân với hệ số nằm giữa 0 và 1, chỉ số giảm dần và có thể không bao giờ vượt ngưỡng trên.

Vì vậy, trước khi đếm lượt lặp, phải xác nhận chỉ số tiến theo hướng làm điều kiện dừng trở thành sai.

## 4. Chỉ số được nâng lên lũy thừa: Θ(log log n)

Một quy luật khác là mỗi lượt lấy lũy thừa của chính chỉ số. Ví dụ, bình phương chỉ số:

~~~python
i = 2
while i <= n:
    process(i)
    i = i * i
~~~

Trong Python có thể viết i = i ** 2. Sau mỗi lượt, chỉ số được bình phương.

Các giá trị đầu tiên:

\[
2,\quad 4,\quad 16,\quad 256,\quad 65536,\ldots
\]

Đặt \(i_0=2\) và:

\[
i_{k+1}=i_k^2.
\]

Ta có:

\[
i_1=2^2,\qquad
i_2=(2^2)^2=2^4,\qquad
i_3=2^8.
\]

Tổng quát:

\[
i_k=2^{2^k}.
\]

Vòng lặp dừng khi:

\[
2^{2^k}>n.
\]

Lấy logarit cơ số 2 hai lần:

\[
2^k>\log_2 n,
\]

\[
k>\log_2\log_2 n.
\]

Do đó, số lần lặp là:

\[
T(n)=\Theta(\log\log n).
\]

Đây là tốc độ tăng rất chậm. Khi \(n\) tăng mạnh, số lượt bình phương chỉ tăng thêm một lượng nhỏ.

### Tổng quát: lũy thừa bậc p

Xét:

\[
i_{k+1}=i_k^p,\qquad p>1,\quad i_0>1.
\]

Ta có:

\[
i_k=i_0^{p^k}.
\]

Điều kiện dừng \(i_k>n\) dẫn đến:

\[
p^k\log i_0>\log n.
\]

Suy ra:

\[
k>\log_p\left(\frac{\log n}{\log i_0}\right).
\]

Với \(p\) và \(i_0>1\) là hằng số:

\[
\boxed{T(n)=\Theta(\log\log n).}
\]

Điều kiện \(i_0>1\) rất quan trọng. Nếu bắt đầu từ 1, lũy thừa bậc nào cũng giữ chỉ số bằng 1 và vòng lặp có thể không kết thúc.

## 5. Lũy thừa của chỉ số khác với nâng chỉ số lên lũy thừa

Cần phân biệt hai quy luật sau:

**Bình phương chỉ số hiện tại:**

\[
i\leftarrow i^2.
\]

Nếu bắt đầu từ \(i_0>1\), sau \(k\) bước ta có \(i_k=i_0^{2^k}\), nên số lượt đến ngưỡng \(n\) là \(\Theta(\log\log n)\).

**Lấy chỉ số làm số mũ:**

\[
i\leftarrow 2^i.
\]

Hai quy luật tạo ra tốc độ tăng rất khác nhau. Với quy luật thứ hai:

~~~python
i = 1
while i <= n:
    process(i)
    i = 2 ** i
~~~

Dãy giá trị là:

\[
1,\quad 2,\quad 4,\quad 16,\quad 65536,\quad
2^{65536},\ldots
\]

Để mô tả số lần lặp, dùng hàm logarit lặp:

\[
\log^* n
=
\min\{k\ge0:
\underbrace{\log_2\log_2\cdots\log_2}_{k\text{ lần}}n
\le1\}.
\]

Số lần lặp của cập nhật \(i\leftarrow2^i\), với điểm bắt đầu cố định thích hợp, có bậc:

\[
T(n)=\Theta(\log^* n).
\]

Hàm \(\log^* n\) tăng còn chậm hơn \(\log\log n\). Trong thực tế, nó chỉ tăng thêm một đơn vị khi ngưỡng đầu vào vượt qua một tháp lũy thừa cao hơn.

Không nên dùng chung kết luận \(\Theta(\log\log n)\) cho mọi phép cập nhật có dấu mũ. Cần viết đúng truy hồi của chỉ số:

- \(i\leftarrow i^2\): \(\Theta(\log\log n)\).
- \(i\leftarrow 2^i\): \(\Theta(\log^* n)\).

## 6. Bảng so sánh các quy luật tăng

Giả sử chỉ số bắt đầu từ một hằng số hợp lệ, điều kiện vòng lặp là chỉ số chưa vượt \(n\), và thân vòng lặp tốn \(\Theta(1)\):

| Quy luật cập nhật | Dãy chỉ số điển hình | Số lần lặp |
|---|---|---:|
| \(i\leftarrow i+c\), \(c>0\) cố định | \(i_0,i_0+c,i_0+2c,\ldots\) | \(\Theta(n)\) |
| \(i\leftarrow qi\), \(q>1\) cố định | \(i_0,i_0q,i_0q^2,\ldots\) | \(\Theta(\log n)\) |
| \(i\leftarrow i^p\), \(p>1\), \(i_0>1\) | \(i_0,i_0^p,i_0^{p^2},\ldots\) | \(\Theta(\log\log n)\) |
| \(i\leftarrow a^i\), \(a>1\) cố định | \(i_0,a^{i_0},a^{a^{i_0}},\ldots\) | Cỡ logarit lặp; với \(a=2\) là \(\Theta(\log^* n)\) |

Bảng là quy tắc nhận diện nhanh. Khi áp dụng vào chương trình cụ thể, vẫn phải kiểm tra điểm bắt đầu, điều kiện dừng, phép làm tròn và khả năng tràn số.

## 7. Số lượt lặp chưa chắc là tổng thời gian chạy

Các kết quả ở trên giả định thân vòng lặp có chi phí hằng số. Nếu thân vòng lặp thực hiện công việc phụ thuộc vào chỉ số hoặc kích thước đầu vào, phải cộng chi phí qua mọi lượt.

Gọi \(k(n)\) là số lượt và \(c(i,n)\) là chi phí thân vòng lặp ở lượt có chỉ số \(i\). Tổng thời gian là:

\[
T(n)=\sum_{\text{các lượt }i}c(i,n).
\]

Nếu \(c(i,n)=\Theta(1)\), ta có \(T(n)=\Theta(k(n))\). Nếu chi phí thay đổi, kết luận có thể khác.

Ví dụ:

~~~python
i = 1
while i <= n:
    for j in range(i):
        process(j)
    i *= 2
~~~

Chỉ số ngoài nhận các giá trị \(1,2,4,\ldots,2^m\), với \(2^m\le n<2^{m+1}\). Số lượt ngoài là \(\Theta(\log n)\), nhưng vòng trong chạy lần lượt \(1,2,4,\ldots,2^m\) lần.

Tổng số lần gọi process là:

\[
1+2+4+\cdots+2^m
=2^{m+1}-1
=\Theta(n).
\]

Vì vậy, tổng thời gian là \(\Theta(n)\), không phải \(\Theta(n\log n)\). Ta phải cộng chi phí từng lượt thay vì nhân số lượt ngoài với số lượt lớn nhất của vòng trong.

## 8. Phân tích vòng lặp lồng nhau

Khi hai vòng lặp độc lập đều tăng theo phép nhân:

~~~python
i = 1
while i <= n:
    j = 1
    while j <= n:
        process(i, j)
        j *= 2
    i *= 2
~~~

Mỗi vòng chạy \(\Theta(\log n)\) lần. Nếu mỗi cặp \((i,j)\) tốn hằng số, tổng số lần thực hiện thân trong là:

\[
\Theta(\log n)\cdot\Theta(\log n)
=\Theta((\log n)^2).
\]

Nhưng nếu giới hạn vòng trong phụ thuộc vào chỉ số ngoài, cần tính tổng. Ví dụ:

~~~python
i = 1
while i <= n:
    j = 1
    while j <= i:
        process(i, j)
        j *= 2
    i *= 2
~~~

Ở lượt ngoài thứ \(r\), \(i=2^r\), vòng trong chạy \(\Theta(r+1)\) lần. Tổng số lần thực hiện:

\[
\sum_{r=0}^{\lfloor\log_2 n\rfloor} \Theta(r+1)
=\Theta((\log n)^2).
\]

Hai ví dụ có kết quả cùng bậc nhưng cách đếm khác nhau. Một ví dụ là tích số lượt của hai vòng độc lập; ví dụ còn lại là tổng số lượt vòng trong theo từng giá trị của vòng ngoài.

## 9. So sánh vòng lặp tăng cộng và tăng nhân trong một chương trình

Xét hai cách duyệt các giá trị từ 1 đến \(n\):

~~~python
# Cách A: tăng cộng
i = 1
while i <= n:
    process(i)
    i += 1

# Cách B: tăng nhân
i = 1
while i <= n:
    process(i)
    i *= 2
~~~

Cách A xử lý mọi số nguyên trong đoạn, nên có \(\Theta(n)\) lượt. Cách B chỉ xử lý các lũy thừa của 2, nên có \(\Theta(\log n)\) lượt.

Hai vòng lặp không nhất thiết giải cùng một bài toán. Nếu mục tiêu là kiểm tra mọi giá trị, bỏ qua các giá trị trung gian có thể làm thay đổi kết quả. Phân tích hiệu năng phải đi cùng kiểm tra tính đúng: một vòng lặp nhanh hơn không có ý nghĩa nếu nó không thực hiện đủ công việc theo đặc tả.

Ví dụ, kiểm tra một thuộc tính chỉ tại các mốc gấp đôi có thể phù hợp nếu bài toán chỉ yêu cầu lấy mẫu theo cấp số nhân; nó không thay thế việc kiểm tra mọi số nguyên khi cần bảo đảm cho toàn bộ miền.

## 10. Các lỗi thường gặp khi đếm vòng lặp

### Nhầm số lượt với giá trị cuối của chỉ số

Vòng lặp nhân đôi không chạy \(n\) lần chỉ vì chỉ số có thể đạt gần \(n\). Số lượt là số lần nhân cần thiết để vượt ngưỡng, tức logarit.

### Quên giá trị bắt đầu

Cập nhật i *= 2 bắt đầu từ 1 sẽ tăng, nhưng bắt đầu từ 0 sẽ không đổi. Cập nhật i *= i bắt đầu từ 1 cũng không đổi. Điều kiện tiến triển phải được kiểm tra trước khi áp dụng công thức.

### Nhầm bình phương với lấy chỉ số làm số mũ

Cập nhật i = i * i và i = 2 ** i có tốc độ tăng khác nhau. Cập nhật thứ nhất dẫn đến \(\log\log n\), cập nhật thứ hai dẫn đến logarit lặp.

### Coi mọi vòng lặp lồng nhau là tích số lượt

Nếu giới hạn vòng trong phụ thuộc vòng ngoài, phải cộng số lượt theo từng vòng ngoài. Tổng cấp số nhân có thể làm kết quả nhỏ hơn tích của hai cận lớn nhất.

### Bỏ qua chi phí thân vòng lặp

Một vòng lặp có \(\Theta(\log n)\) lượt nhưng mỗi lượt xử lý \(\Theta(n)\) phần tử thì tổng thời gian là \(\Theta(n\log n)\), không phải \(\Theta(\log n)\).

### Bỏ qua kiểu số và điều kiện dừng

Trong cài đặt thực tế, số nguyên có giới hạn hoặc kiểu số dấu phẩy động có thể tràn, mất chính xác hoặc không biểu diễn được giá trị tiếp theo. Phân tích toán học giả định cập nhật thực hiện đúng; chương trình cần chọn kiểu dữ liệu và điều kiện dừng phù hợp.

## 11. Quy trình phân tích một vòng lặp theo chỉ số

Khi gặp vòng lặp có chỉ số tăng theo một quy luật khác thường, hãy làm theo các bước:

1. **Ghi giá trị bắt đầu:** xác định \(i_0\) và kiểm tra nó có thỏa điều kiện vòng lặp hay không.
2. **Viết công thức cập nhật:** chuyển câu lệnh thành quan hệ giữa \(i_{k+1}\) và \(i_k\).
3. **Suy ra \(i_k\):** tìm biểu thức chỉ số sau \(k\) lượt cập nhật.
4. **Giải điều kiện dừng:** tìm \(k\) nhỏ nhất khiến điều kiện vòng lặp sai.
5. **Xác định số lượt:** tính cả trường hợp biên và lượt cuối cùng còn thỏa điều kiện.
6. **Tính chi phí thân:** nếu mỗi lượt không phải \(O(1)\), cộng chi phí qua tất cả lượt.
7. **Phân tích vòng lặp lồng nhau:** dùng tích khi các số lượt độc lập; dùng tổng khi giới hạn hoặc chi phí phụ thuộc chỉ số ngoài.
8. **Kiểm tra tính kết thúc:** bảo đảm cập nhật tiến đến điều kiện dừng và không bị đứng yên hoặc tràn số.
9. **Đối chiếu đặc tả:** xác nhận các giá trị cần xử lý không bị bỏ qua.

## 12. Bài tập minh họa có lời giải

**Bài 1.** Vòng lặp sau chạy bao nhiêu lần?

~~~python
i = 5
while i <= n:
    work()
    i += 5
~~~

Sau \(k\) lần cập nhật, \(i=5+5k\). Điều kiện dừng là \(5+5k>n\), nên số lượt là \(\Theta(n)\) với \(n\) tăng và bước 5 cố định.

**Bài 2.** Vòng lặp sau có độ phức tạp gì?

~~~python
i = 3
while i <= n:
    work()
    i *= 3
~~~

Sau \(k\) lần cập nhật, \(i=3^{k+1}\). Điều kiện dừng cho \(k=\Theta(\log_3 n)\), nên thời gian là \(\Theta(\log n)\).

**Bài 3.** Vòng lặp bình phương chỉ số có bao nhiêu lượt?

~~~python
i = 2
while i <= n:
    work()
    i *= i
~~~

Sau \(k\) lần cập nhật, \(i=2^{2^k}\). Giải \(2^{2^k}>n\) cho \(k=\Theta(\log\log n)\).

**Bài 4.** Vòng lặp lồng nhau sau có tổng thời gian bao nhiêu?

~~~python
i = 1
while i <= n:
    j = 1
    while j <= n:
        work()
        j *= 2
    i += 1
~~~

Vòng ngoài chạy \(\Theta(n)\) lần; mỗi lần, vòng trong chạy \(\Theta(\log n)\) lần. Hai số lượt độc lập, nên tổng thời gian là \(\Theta(n\log n)\).

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chỉ số tăng thêm một lượng cố định nên luôn là \(O(n)\). | Chỉ đúng khi lượng tăng là hằng số dương và giới hạn tăng theo \(n\). |
| Cập nhật có dấu cộng luôn là tăng tuyến tính. | Cập nhật \(i\leftarrow i+i\) là nhân đôi, nên số lượt là \(\Theta(\log n)\). |
| Nhân chỉ số với 2 làm vòng lặp chạy \(O(n)\). | Chỉ số tăng theo cấp số nhân; số lượt là \(\Theta(\log n)\). |
| Bình phương chỉ số và lấy chỉ số làm số mũ tương đương. | \(i\leftarrow i^2\) cho \(\Theta(\log\log n)\); \(i\leftarrow2^i\) cho \(\Theta(\log^* n)\). |
| Vòng lặp có \(\log n\) lượt thì tổng thời gian luôn là \(O(\log n)\). | Cần tính chi phí thân vòng lặp ở từng lượt. |
| Vòng lặp lồng nhau luôn có thời gian bằng tích hai số lượt tối đa. | Khi giới hạn vòng trong phụ thuộc vòng ngoài, phải tính tổng theo từng lượt ngoài. |
| Chỉ cần giải bất đẳng thức mà không kiểm tra điều kiện đầu. | Một số giá trị bắt đầu khiến phép nhân hoặc lũy thừa không tiến triển, làm vòng lặp không kết thúc. |

Khi phân tích chỉ số vòng lặp, hãy bắt đầu từ quy luật cập nhật và biểu diễn giá trị sau \(k\) lượt. Tăng cộng với bước cố định thường cho số lượt tuyến tính; tăng nhân với hệ số lớn hơn 1 cho số lượt logarit; bình phương chỉ số cho số lượt logarit kép; còn lặp phép lấy chỉ số làm số mũ dẫn đến logarit lặp. Sau khi đếm lượt, vẫn phải cộng chi phí thân vòng lặp và kiểm tra điều kiện dừng để kết luận đúng thời gian của toàn thuật toán.
