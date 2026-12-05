# Phép chia có dư và quy ước với số âm

Phép chia có dư là nền tảng của số học nguyên, đồng dư và nhiều thuật toán xử lý dữ liệu tuần hoàn. Với số dương, cách lấy thương và số dư thường khá trực quan. Khi số bị chia âm, các quy ước về thương và số dư có thể khác nhau giữa toán học và ngôn ngữ lập trình. Nếu không xác định rõ quy ước, cùng một biểu thức có thể cho kết quả khác nhau.

Bài học này trình bày định lý chia có dư, cách xác định thương và số dư khi số bị chia âm, cách xử lý số chia âm, và sự khác biệt giữa phép chia lấy sàn với phép chia cắt về 0. Các ví dụ cũng liên hệ trực tiếp đến phép toán modulo và kiểm tra đồng dư trong chương trình.

## 1. Định lý chia có dư

Với mọi số nguyên \(a\) và số nguyên dương \(d\), tồn tại duy nhất hai số nguyên \(q,r\) sao cho:

\[
a=dq+r,\qquad 0\le r<d
\]

Trong đó:

- \(a\) là **số bị chia**.
- \(d\) là **số chia**, phải dương trong phát biểu chuẩn này.
- \(q\) là **thương nguyên**.
- \(r\) là **số dư Euclid**.

Điều kiện \(0\le r<d\) là một phần của định lý. Không chỉ cần tìm được hai số \(q,r\) thỏa phương trình; số dư còn phải nằm trong khoảng từ 0 đến \(d-1\).

Thương được xác định bởi:

\[
q=\left\lfloor\frac{a}{d}\right\rfloor
\]

Sau đó:

\[
r=a-dq
\]

Ký hiệu \(\lfloor x\rfloor\) là **phần nguyên dưới** (floor), tức số nguyên lớn nhất không vượt quá \(x\).

### Ví dụ với số dương

Với \(a=17\), \(d=5\):

\[
17=5\cdot3+2
\]

Do \(0\le2<5\), thương là \(q=3\), số dư là \(r=2\).

## 2. Khi số bị chia là số âm

Quy tắc \(0\le r<d\) vẫn được giữ nguyên khi số bị chia âm. Ta không lấy số dư âm chỉ vì số bị chia âm.

Ví dụ, chia \(-17\) cho 5:

\[
-17=5\cdot(-4)+3
\]

Ta có:

\[
q=-4,\qquad r=3
\]

vì \(0\le3<5\).

Nếu chọn thương \(q=-3\), ta sẽ có:

\[
-17=5\cdot(-3)-2
\]

Phương trình đúng, nhưng số dư \(-2\) không thỏa điều kiện \(0\le r<5\). Vì vậy đây không phải cặp thương và số dư theo định lý chia có dư chuẩn.

Một vài ví dụ với số chia dương:

| Số bị chia \(a\) | Số chia \(d\) | Thương \(q\) | Số dư \(r\) | Phép biểu diễn |
|---:|---:|---:|---:|---|
| 17 | 5 | 3 | 2 | \(17=5\cdot3+2\) |
| -17 | 5 | -4 | 3 | \(-17=5\cdot(-4)+3\) |
| -15 | 5 | -3 | 0 | \(-15=5\cdot(-3)+0\) |
| -1 | 5 | -1 | 4 | \(-1=5\cdot(-1)+4\) |
| -20 | 5 | -4 | 0 | \(-20=5\cdot(-4)+0\) |

Điểm cần nhớ: với \(d>0\), số dư Euclid luôn không âm, kể cả khi \(a\) âm.

### Vì sao thương của số âm phải làm tròn xuống?

Xét:

\[
\frac{-17}{5}=-3.4
\]

Thương nguyên theo định lý chia có dư là:

\[
q=\lfloor-3.4\rfloor=-4
\]

Nếu lấy \(-3\), tức cắt phần thập phân về 0, số dư sẽ là \(-2\), không nằm trong khoảng từ 0 đến 4. Lấy phần nguyên dưới bảo đảm số dư không âm.

## 3. Chứng minh tính duy nhất của thương và số dư

Định lý chia có dư khẳng định cặp \((q,r)\) là duy nhất. Ta có thể thấy điều này từ điều kiện giới hạn số dư.

Giả sử cùng một \(a\) và \(d>0\) có hai cách biểu diễn:

\[
a=dq_1+r_1=dq_2+r_2
\]

với:

\[
0\le r_1<d,\qquad0\le r_2<d
\]

Chuyển vế:

\[
d(q_1-q_2)=r_2-r_1
\]

Vì cả \(r_1,r_2\) đều nằm trong \([0,d)\), ta có:

\[
-d<r_2-r_1<d
\]

Vế trái của đẳng thức là bội của \(d\), còn vế phải là một số nguyên nằm giữa \(-d\) và \(d\). Bội duy nhất của \(d\) trong khoảng này là 0. Do đó:

\[
r_2-r_1=0
\]

suy ra \(r_1=r_2\), rồi \(q_1=q_2\). Vậy thương và số dư là duy nhất.

## 4. Khi số chia âm

Phát biểu chuẩn thường yêu cầu số chia \(d>0\). Nếu bài toán đưa ra số chia \(b<0\), có thể chuẩn hóa bằng cách đặt:

\[
d=|b|=-b>0
\]

Trước hết tìm \(k,r\) sao cho:

\[
a=d k+r,\qquad0\le r<d
\]

Vì \(b=-d\), ta viết lại:

\[
a=b(-k)+r
\]

Do đó, nếu vẫn muốn giữ số chia âm trong biểu thức \(a=bq+r\) và giữ quy ước số dư không âm nhỏ hơn \(|b|\), ta lấy:

\[
q=-k,\qquad0\le r<|b|
\]

Ví dụ với \(a=17\), \(b=-5\):

\[
17=5\cdot3+2=(-5)\cdot(-3)+2
\]

Vậy theo quy ước số dư Euclid không âm:

\[
q=-3,\qquad r=2
\]

Với \(a=-17\), \(b=-5\):

\[
-17=5\cdot(-4)+3=(-5)\cdot4+3
\]

Ta có \(q=4\), \(r=3\). Trong thực hành, cách an toàn là chuẩn hóa số chia thành \(|b|\), tính số dư trong khoảng \([0,|b|)\), rồi điều chỉnh dấu của thương nếu cần.

## 5. Hai quy ước thường gặp trong máy tính

Trong toán học rời rạc, số dư Euclid thường được chọn sao cho:

\[
0\le r<d\qquad(d>0)
\]

Trong lập trình, phép chia số nguyên thường có một trong hai quy ước:

### Chia lấy sàn (floor division)

Thương được lấy bằng phần nguyên dưới:

\[
q=\left\lfloor\frac{a}{d}\right\rfloor
\]

Số dư được tính:

\[
r=a-dq
\]

Với số chia dương, quy ước này tạo số dư không âm. Python dùng toán tử // cho phép chia lấy sàn và toán tử % cho số dư tương ứng:

~~~python
-17 // 5   # -4
-17 % 5    # 3
~~~

### Chia cắt về 0 (truncation toward zero)

Thương được lấy bằng cách bỏ phần thập phân và tiến về 0:

\[
q=\operatorname{trunc}\left(\frac{a}{d}\right)
\]

Số dư vẫn được tính từ đẳng thức:

\[
r=a-dq
\]

Với số bị chia âm và số chia dương, số dư có thể âm:

~~~java
-17 / 5   // -3
-17 % 5   // -2
~~~

Các ngôn ngữ như C, C++ và Java dùng phép chia số nguyên cắt về 0. Trong các ngôn ngữ này, số dư khác 0 có cùng dấu với số bị chia.

### So sánh hai quy ước

Với \(a=17,d=5\), cả hai quy ước đều cho thương 3, số dư 2.

Với \(a=-17,d=5\):

| Quy ước | Thương \(q\) | Số dư \(r\) | Kiểm tra \(a=dq+r\) |
|---|---:|---:|---|
| Lấy sàn | -4 | 3 | \(-17=5(-4)+3\) |
| Cắt về 0 | -3 | -2 | \(-17=5(-3)-2\) |

Cả hai đều giữ đẳng thức \(a=dq+r\), nhưng chỉ kết quả lấy sàn thỏa điều kiện số dư Euclid \(0\le r<d\).

Không nên giả định toán tử % có cùng ngữ nghĩa trong mọi ngôn ngữ. Cần kiểm tra tài liệu của ngôn ngữ đang dùng và xác định rõ chương trình cần số dư theo quy ước nào.

## 6. Chuẩn hóa số dư trong chương trình

Khi cần số dư Euclid không âm với số chia dương \(d\), nhưng ngôn ngữ lập trình trả về số dư có thể âm, ta có thể chuẩn hóa:

~~~text
r = a % d
if r < 0:
    r = r + d
~~~

Điều kiện giả định \(d>0\) và toán tử % trả về số dư nằm trong khoảng \((-d,d)\), như quy ước cắt về 0. Sau bước điều chỉnh:

\[
0\le r<d
\]

Một biểu thức thường dùng là:

~~~text
r = ((a % d) + d) % d
~~~

Với \(d>0\), biểu thức này chuẩn hóa số dư về khoảng \([0,d)\) trong các môi trường mà % có thể trả số âm. Nếu ngôn ngữ đã dùng phép modulo theo quy ước không âm với số chia dương, bước chuẩn hóa bổ sung không gây thay đổi kết quả.

Ví dụ, với \(a=-17,d=5\), một toán tử remainder cắt về 0 có thể cho \(-2\). Sau chuẩn hóa:

\[
(-2+5)\bmod5=3
\]

Ta thu được số dư Euclid \(3\).

**Lưu ý:** phải loại trừ \(d=0\) trước khi thực hiện phép chia hoặc phép lấy dư. Chia cho 0 không được xác định.

## 7. Liên hệ với đồng dư

Hai số nguyên \(a,b\) được gọi là **đồng dư modulo \(d\)**, ký hiệu:

\[
a\equiv b\pmod d
\]

nếu \(d\) chia hết hiệu của chúng:

\[
d\mid(a-b)
\]

Với \(d>0\), điều này tương đương với việc \(a\) và \(b\) có cùng số dư Euclid khi chia cho \(d\).

Ví dụ:

\[
-17=5(-4)+3
\]

nên:

\[
-17\equiv3\pmod5
\]

Ta cũng có:

\[
18=5\cdot3+3
\]

Do đó \(-17\equiv18\pmod5\), vì cả hai có số dư Euclid bằng 3.

Số dư chuẩn \(r\in\{0,1,\ldots,d-1\}\) là đại diện duy nhất của mỗi lớp đồng dư modulo \(d\). Vì vậy, khi làm việc với ngày giờ, chu kỳ, chỉ số vòng tròn hoặc băm, việc chuẩn hóa số dư giúp kết quả luôn nằm trong miền chỉ số mong muốn.

## 8. Ứng dụng trong khoa học máy tính

### Chỉ số vòng tròn

Giả sử một mảng có \(d\) phần tử và cần quay lùi \(k\) vị trí. Chỉ số có thể trở thành số âm. Để lấy chỉ số hợp lệ, cần chuẩn hóa modulo:

\[
index=((i-k)\bmod d+d)\bmod d
\]

Trong đó \(d>0\). Kết quả luôn thuộc:

\[
\{0,1,\ldots,d-1\}
\]

Điều này đặc biệt quan trọng trong các ngôn ngữ mà phép % có thể trả về số âm.

### Đồng hồ và chu kỳ

Nếu biểu diễn giờ trong ngày bằng số phút kể từ nửa đêm, việc cộng hoặc trừ thời lượng có thể tạo ra giá trị âm hoặc lớn hơn 1439. Lấy modulo 1440 với số dư chuẩn đưa kết quả về khoảng một ngày:

\[
minuteOfDay=(totalMinutes\bmod1440)
\]

Với totalMinutes âm, cần bảo đảm phép modulo cho kết quả trong \([0,1440)\).

### Băm và phân nhóm

Một hàm băm đơn giản có thể dùng:

\[
bucket(k)=k\bmod m
\]

với \(m>0\). Nếu khóa \(k\) có thể âm, chuẩn hóa số dư để chỉ số nhóm luôn hợp lệ. Các hàm băm thực tế cần thêm phân tích về phân bố và va chạm, nhưng phép chia có dư là một thành phần cơ bản.

### Chia khối dữ liệu

Khi chia \(n\) phần tử thành các khối có kích thước \(d>0\):

\[
n=dq+r,\qquad0\le r<d
\]

Ta có \(q\) khối đầy đủ và \(r\) phần tử còn lại. Nếu \(r=0\), số phần tử chia hết cho kích thước khối; nếu \(r>0\), cần xử lý thêm một khối cuối chưa đầy.

## 9. Quy trình giải bài toán chia có dư

Khi gặp phép chia có dư, hãy thực hiện:

1. **Xác định số chia:** kiểm tra số chia khác 0; nếu cần dùng định lý chuẩn, chuyển về số chia dương \(d=|b|\).
2. **Chọn quy ước:** số dư Euclid không âm, phép chia lấy sàn hay phép chia cắt về 0?
3. **Tính thương:** với số dư Euclid và \(d>0\), dùng \(q=\lfloor a/d\rfloor\).
4. **Tính số dư:** dùng \(r=a-dq\).
5. **Kiểm tra điều kiện:** xác nhận \(a=dq+r\) và \(0\le r<d\).
6. **Nếu dùng trong mã nguồn:** đối chiếu ngữ nghĩa / và % của ngôn ngữ, chuẩn hóa số dư nếu cần.

Khi số bị chia âm, không nên đoán dấu của số dư. Hãy tính thương theo đúng quy ước rồi dùng đẳng thức \(r=a-dq\) để xác định số dư.

## 10. Những lỗi thường gặp

- **Cho rằng số dư luôn cùng dấu với số bị chia:** điều này đúng với một số quy ước lập trình, nhưng không đúng với số dư Euclid.
- **Dùng phép chia cắt về 0 để chứng minh định lý chia có dư:** với số bị chia âm, kết quả có thể cho số dư âm.
- **Chỉ kiểm tra đẳng thức:** \(a=dq+r\) chưa đủ; còn phải kiểm tra \(0\le r<d\).
- **Quên điều kiện số chia dương:** phát biểu chuẩn dùng \(d>0\); nếu số chia âm, cần chuẩn hóa hoặc nêu quy ước rõ.
- **Không loại trừ số chia 0:** phép chia và phép lấy dư cho số chia 0 không xác định.
- **Nhầm remainder với modulo:** một số ngôn ngữ dùng % theo quy ước số dư có thể âm; toán học thường chọn đại diện modulo không âm.
- **Giả sử % giống nhau ở mọi ngôn ngữ:** Python, C/C++ và Java có quy tắc khác nhau khi số bị chia âm.
- **Chuẩn hóa sai khi số chia âm:** biểu thức cộng thêm \(d\) giả định \(d>0\); nếu số chia âm, hãy chuẩn hóa bằng \(|d|\) trước.

## 11. Tự kiểm tra

**Bài 1.** Tìm thương và số dư Euclid khi chia \(-23\) cho 6.

Ta có:

\[
-23=6(-4)+1
\]

Vì \(0\le1<6\), thương là \(-4\), số dư là \(1\).

**Bài 2.** Vì sao \(-23=6(-3)-5\) không phải biểu diễn chuẩn theo định lý chia có dư?

Đẳng thức đúng nhưng số dư \(-5\) không thuộc khoảng \([0,6)\). Biểu diễn chuẩn là \(-23=6(-4)+1\).

**Bài 3.** Với số chia dương 7, Python và Java có thể cho kết quả nào với \(-10\)?

Python: \(-10//7=-2\), \(-10\%7=4\). Java: \(-10/7=-1\), \(-10\%7=-3\). Cả hai giữ đẳng thức chia tương ứng, nhưng chỉ cặp Python thỏa quy ước số dư Euclid không âm.

**Bài 4.** Chuẩn hóa số dư \(-8\) modulo 5 về khoảng \([0,5)\).

Ta có:

\[
-8=5(-2)+2
\]

Vì vậy số dư chuẩn là 2.

**Bài 5.** Nếu \(a\equiv b\pmod7\), hai số dư Euclid của \(a\) và \(b\) khi chia cho 7 có quan hệ gì?

Chúng bằng nhau. Đây là một đặc trưng tương đương của quan hệ đồng dư modulo 7.

Phép chia có dư xác định một cách biểu diễn duy nhất cho mọi số nguyên khi số chia dương và số dư được giới hạn trong \([0,d)\). Hiểu rõ quy ước với số âm giúp tránh lỗi khi cài đặt modulo, xử lý chỉ số vòng tròn, chu kỳ thời gian và các thuật toán số học trong máy tính.
