# Ước chung lớn nhất và bội chung nhỏ nhất

Khi rút gọn một phân số, chia các đối tượng thành những nhóm có kích thước bằng nhau hoặc tìm thời điểm nhiều chu kỳ cùng lặp lại, ta thường cần hai khái niệm cơ bản của số học: **ước chung lớn nhất** và **bội chung nhỏ nhất**. Ước chung lớn nhất giúp tìm đơn vị chia chung lớn nhất; bội chung nhỏ nhất giúp tìm số dương nhỏ nhất là bội của tất cả các số đang xét.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, số học cung cấp công cụ để lập luận về chia hết, đồng dư, tính đúng đắn của thuật toán và cấu trúc số nguyên. Bài học thuộc chương **Số học và đồng dư**, tập trung vào định nghĩa UCLN và BCNN, mối liên hệ giữa chúng, thuật toán Euclid, cách tính bằng phân tích thừa số nguyên tố và các ứng dụng trong khoa học máy tính.

Sau bài học, bạn có thể:

- Xác định ước chung, bội chung, UCLN và BCNN của các số nguyên.
- Tính UCLN hiệu quả bằng thuật toán Euclid và giải thích vì sao thuật toán đúng.
- Tính BCNN từ UCLN hoặc từ phân tích thừa số nguyên tố.
- Sử dụng tính chất nguyên tố cùng nhau và đẳng thức Bézout trong các bài toán chia hết.
- Phân biệt khi nào dùng UCLN và khi nào dùng BCNN trong một bài toán thực tế.
- Viết mã giả tính UCLN, BCNN và phân tích độ phức tạp cơ bản.

## 1. Ước chung và ước chung lớn nhất

Với số nguyên dương a và b, một số nguyên dương d được gọi là **ước chung** của a và b nếu d chia hết cả a và b:

\[
d\mid a\quad\text{và}\quad d\mid b.
\]

Tập các ước chung của a và b là tập những số chia hết cả hai số. **Ước chung lớn nhất** (greatest common divisor, viết tắt GCD; tiếng Việt thường viết UCLN) là ước chung dương lớn nhất:

\[
\boxed{\gcd(a,b)=\max\{d\in\mathbb{Z}_{>0}\mid d\mid a\text{ và }d\mid b\}.}
\]

Ví dụ, các ước dương của 18 là `1, 2, 3, 6, 9, 18`; các ước dương của 30 là `1, 2, 3, 5, 6, 10, 15, 30`. Các ước chung là `1, 2, 3, 6`, nên:

\[
\gcd(18,30)=6.
\]

UCLN là ước chung lớn nhất, không phải tổng hay tích của các ước chung.

### UCLN của số nguyên âm và số 0

Với số nguyên a, b không đồng thời bằng 0, ta quy ước:

\[
\gcd(a,b)=\gcd(|a|,|b|)\ge0.
\]

Do đó dấu của các số không ảnh hưởng đến UCLN. Chẳng hạn:

\[
\gcd(-18,30)=\gcd(18,30)=6.
\]

Với `a≠0`:

\[
\gcd(a,0)=|a|.
\]

Vì mọi ước của 0 đều chia hết 0, các ước chung của a và 0 chính là các ước của a. Trong một số tài liệu đại số, người ta đặt thêm quy ước `gcd(0,0)=0`; bài học này không cần dùng trường hợp hai đầu vào cùng bằng 0.

## 2. Bội chung và bội chung nhỏ nhất

Với số nguyên dương a và b, số nguyên dương m được gọi là **bội chung** nếu cả a và b đều chia hết m:

\[
a\mid m\quad\text{và}\quad b\mid m.
\]

**Bội chung nhỏ nhất** (least common multiple, viết tắt LCM; tiếng Việt thường viết BCNN) là bội chung dương nhỏ nhất:

\[
\boxed{\operatorname{lcm}(a,b)=\min\{m\in\mathbb{Z}_{>0}\mid a\mid m\text{ và }b\mid m\}.}
\]

Ví dụ, các bội dương của 4 là `4, 8, 12, 16, 20, 24,...`; các bội dương của 6 là `6, 12, 18, 24,...`. Bội chung dương nhỏ nhất là 12, nên:

\[
\operatorname{lcm}(4,6)=12.
\]

Với các số nguyên khác 0, ta lấy trị tuyệt đối khi tính BCNN. Nếu một đầu vào bằng 0, quy ước thông dụng là `lcm(a,0)=0`, vì 0 là bội chung duy nhất không âm của a và 0. Trong các ví dụ cơ bản, ta chủ yếu xét hai số nguyên dương để BCNN là một số dương.

## 3. Phân biệt UCLN và BCNN

UCLN và BCNN đều liên quan đến quan hệ chia hết nhưng giải quyết hai câu hỏi khác nhau.

| Khái niệm | Câu hỏi cần trả lời | Giá trị được chọn |
|---|---|---|
| UCLN | Số lớn nhất chia hết cả a và b là bao nhiêu? | Ước chung dương lớn nhất |
| BCNN | Số dương nhỏ nhất chia hết cho cả a và b là bao nhiêu? | Bội chung dương nhỏ nhất |

Ví dụ với `a=12`, `b=18`:

- Các ước chung dương là `1, 2, 3, 6`, nên UCLN là 6.
- Các bội chung dương bắt đầu bằng `36, 72, 108,...`, nên BCNN là 36.

Không nên nhầm “ước chung lớn nhất” với “bội chung lớn nhất”. Với hai số nguyên dương, tập bội chung có vô hạn phần tử nên không có bội chung lớn nhất; điều cần tìm là bội chung nhỏ nhất.

## 4. Thuật toán Euclid tính UCLN

Liệt kê tất cả ước của hai số có thể tốn thời gian khi số đầu vào lớn. **Thuật toán Euclid** tính UCLN bằng phép chia có dư và thường hiệu quả hơn rất nhiều.

Với `a≥b>0`, theo phép chia có dư, tồn tại q và r sao cho:

\[
a=bq+r,\qquad 0\le r<b.
\]

Khi đó:

\[
\boxed{\gcd(a,b)=\gcd(b,r).}
\]

Ta lặp lại phép chia cho đến khi số dư bằng 0. Số chia ở bước cuối cùng khác 0 chính là UCLN.

### Vì sao phép chia có dư bảo toàn UCLN?

Giả sử `a=bq+r`.

- Nếu d chia hết cả a và b, thì d cũng chia hết `a−bq=r`.
- Nếu d chia hết cả b và r, thì d cũng chia hết `bq+r=a`.

Vì vậy tập ước chung của `(a,b)` giống tập ước chung của `(b,r)`. Hai cặp có cùng UCLN. Đây là cơ sở đúng đắn của thuật toán Euclid.

### Ví dụ: tính `gcd(252,105)`

Thực hiện phép chia liên tiếp:

\[
252=2\cdot105+42,
\]

\[
105=2\cdot42+21,
\]

\[
42=2\cdot21+0.
\]

Số dư cuối cùng khác 0 là 21. Do đó:

\[
\gcd(252,105)=21.
\]

Ta có thể trình bày ngắn gọn chuỗi UCLN tương đương:

\[
\gcd(252,105)=\gcd(105,42)
=\gcd(42,21)=21.
\]

### Mã giả thuật toán Euclid

```text
gcd(a, b):
    a = abs(a)
    b = abs(b)

    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
```

Ở mỗi vòng lặp, cặp `(a,b)` được thay bằng `(b, a mod b)`. Số thứ hai luôn nhỏ hơn số thứ nhất và không âm, nên dãy số dư giảm nghiêm ngặt khi còn dương. Cuối cùng b bằng 0 và thuật toán dừng.

Với đầu vào không đồng thời bằng 0, kết quả trả về là UCLN không âm. Nếu cho phép cả hai đầu vào bằng 0, đoạn mã trả về 0 theo quy ước đã nêu.

## 5. Thuật toán Euclid mở rộng và đẳng thức Bézout

Một tính chất sâu hơn của UCLN là **đẳng thức Bézout**: với hai số nguyên a, b không đồng thời bằng 0, tồn tại các số nguyên x, y sao cho:

\[
\boxed{ax+by=\gcd(a,b).}
\]

Các hệ số x và y được gọi là hệ số Bézout. Thuật toán Euclid mở rộng tìm được cả UCLN và hai hệ số này.

### Ví dụ với 252 và 105

Từ chuỗi phép chia:

\[
252=2\cdot105+42,
\qquad 105=2\cdot42+21,
\]

ta có:

\[
21=105-2\cdot42.
\]

Thay `42=252−2·105`:

\[
\begin{aligned}
21&=105-2(252-2\cdot105)\\
&=5\cdot105-2\cdot252.
\end{aligned}
\]

Vậy:

\[
252(-2)+105(5)=21.
\]

Đây là một biểu diễn Bézout của UCLN.

### Vì sao đẳng thức Bézout hữu ích?

Nếu `gcd(a,b)=1`, tồn tại x, y sao cho:

\[
ax+by=1.
\]

Đẳng thức này cho thấy hai số nguyên tố cùng nhau có thể kết hợp tuyến tính để tạo ra 1. Trong số học modulo, nó là nền tảng để tìm nghịch đảo modulo: nếu `gcd(a,m)=1`, từ `ax+my=1` suy ra `ax≡1 (mod m)`, nên x là nghịch đảo của a modulo m.

Ví dụ, `gcd(7,26)=1` và:

\[
7\cdot15-26\cdot4=1.
\]

Do đó `7·15≡1 (mod 26)`, nghĩa là 15 là nghịch đảo của 7 modulo 26.

## 6. Hai số nguyên tố cùng nhau

Hai số nguyên dương a và b được gọi là **nguyên tố cùng nhau** (coprime) nếu:

\[
\gcd(a,b)=1.
\]

Điều này không có nghĩa cả a và b đều là số nguyên tố. Ví dụ 8 và 15 không phải số nguyên tố, nhưng chúng nguyên tố cùng nhau vì không có ước chung dương nào lớn hơn 1.

Một số tính chất hữu ích:

- Nếu a và b nguyên tố cùng nhau, không có số nguyên tố nào chia hết cả hai.
- Nếu `gcd(a,b)=1` và `a|bc`, thì `a|c` (bổ đề Euclid).
- Nếu `gcd(a,b)=1`, thì `gcd(a,b^k)=1` với mọi số nguyên dương k.
- Nếu `gcd(a,b)=1` và `gcd(a,c)=1`, thì `gcd(a,bc)=1`.

Các tính chất này thường được dùng để rút gọn phân số, chứng minh chia hết và giải phương trình đồng dư.

### Bổ đề Euclid

Nếu `gcd(a,b)=1` và `a|bc`, thì `a|c`.

Một cách chứng minh dùng Bézout: vì a và b nguyên tố cùng nhau, tồn tại x,y sao cho `ax+by=1`. Nhân hai vế với c:

\[
acx+bcy=c.
\]

Hai số hạng bên trái đều chia hết cho a: `a|acx` hiển nhiên và `a|bcy` vì `a|bc`. Do đó `a|c`.

## 7. Tính BCNN bằng UCLN

Với hai số nguyên dương a và b, ta có đẳng thức quan trọng:

\[
\boxed{\gcd(a,b)\cdot\operatorname{lcm}(a,b)=a\cdot b.}
\]

Do đó:

\[
\boxed{\operatorname{lcm}(a,b)=\frac{a\cdot b}{\gcd(a,b)}.}
\]

Để tránh tràn số trong chương trình, thường tính `a / gcd(a,b) * b` thay vì `a*b / gcd(a,b)`, vì phép chia trước có thể làm tích trung gian nhỏ hơn. Dù vậy, tích cuối vẫn có thể vượt phạm vi kiểu số; cài đặt thực tế cần chọn kiểu số đủ rộng hoặc kiểm tra tràn.

### Vì sao công thức đúng?

Có thể thấy công thức qua phân tích thừa số nguyên tố. Giả sử:

\[
a=\prod_p p^{\alpha_p},\qquad
b=\prod_p p^{\beta_p},
\]

trong đó chỉ hữu hạn số mũ khác 0.

UCLN lấy số mũ nhỏ hơn ở từng thừa số nguyên tố:

\[
\gcd(a,b)=\prod_p p^{\min(\alpha_p,\beta_p)}.
\]

BCNN lấy số mũ lớn hơn:

\[
\operatorname{lcm}(a,b)=\prod_p p^{\max(\alpha_p,\beta_p)}.
\]

Vì với mọi hai số mũ:

\[
\min(\alpha,\beta)+\max(\alpha,\beta)=\alpha+\beta,
\]

nhân hai biểu thức trên cho ta:

\[
\gcd(a,b)\cdot\operatorname{lcm}(a,b)
=\prod_p p^{\alpha_p+\beta_p}=ab.
\]

### Ví dụ: tính `lcm(84,120)`

Ta có:

\[
84=2^2\cdot3\cdot7,
\qquad
120=2^3\cdot3\cdot5.
\]

UCLN lấy số mũ nhỏ nhất:

\[
\gcd(84,120)=2^2\cdot3=12.
\]

BCNN lấy số mũ lớn nhất:

\[
\operatorname{lcm}(84,120)=2^3\cdot3\cdot5\cdot7=840.
\]

Kiểm tra bằng công thức tích:

\[
12\cdot840=10080=84\cdot120.
\]

## 8. Tính UCLN và BCNN bằng phân tích thừa số nguyên tố

Nếu đã biết phân tích thừa số nguyên tố của các số, có thể tính UCLN và BCNN theo quy tắc:

- UCLN: lấy các thừa số nguyên tố xuất hiện ở cả hai số, với số mũ nhỏ nhất.
- BCNN: lấy tất cả thừa số nguyên tố xuất hiện ở ít nhất một số, với số mũ lớn nhất.

Ví dụ:

\[
a=2^4\cdot3^2\cdot5,
\qquad b=2^2\cdot3\cdot7^2.
\]

Suy ra:

\[
\gcd(a,b)=2^2\cdot3=12,
\]

\[
\operatorname{lcm}(a,b)=2^4\cdot3^2\cdot5\cdot7^2.
\]

Phương pháp phân tích thừa số hữu ích khi các thừa số đã biết hoặc số không quá lớn. Với số nguyên lớn, việc phân tích thừa số có thể khó; thuật toán Euclid thường là cách hiệu quả hơn để tính UCLN, rồi dùng công thức tích để tính BCNN.

## 9. Tính UCLN và BCNN của nhiều số

Ta có thể mở rộng theo từng cặp:

\[
\gcd(a,b,c)=\gcd(\gcd(a,b),c),
\]

\[
\operatorname{lcm}(a,b,c)=\operatorname{lcm}(\operatorname{lcm}(a,b),c).
\]

Do đó, để tính UCLN hoặc BCNN của một dãy số, ta có thể gộp lần lượt từ trái sang phải. Phép gộp có tính kết hợp, nên có thể thay đổi cách đặt ngoặc mà kết quả không đổi.

Ví dụ, với 24, 36 và 54:

\[
\gcd(24,36)=12,\qquad \gcd(12,54)=6,
\]

nên `gcd(24,36,54)=6`.

Với BCNN:

\[
\operatorname{lcm}(24,36)=72,
\]

\[
\operatorname{lcm}(72,54)=216,
\]

nên `lcm(24,36,54)=216`.

Không nên áp dụng trực tiếp công thức `gcd(a,b)·lcm(a,b)=ab` cho ba số theo cùng cách nhân một lần. Công thức cơ bản nêu ở đây dành cho hai số; với nhiều số, ta gộp từng cặp hoặc dùng số mũ nguyên tố nhỏ nhất/lớn nhất trên toàn bộ các số.

## 10. Ứng dụng trong khoa học máy tính và đời sống

### Rút gọn phân số

Để rút gọn phân số `a/b` với b khác 0, chia cả tử và mẫu cho UCLN của `|a|` và `|b|`:

\[
\frac{a}{b}=\frac{a/d}{b/d},\qquad d=\gcd(|a|,|b|).
\]

Ví dụ:

\[
\frac{84}{120}=\frac{84/12}{120/12}=\frac7{10}.
\]

Kết quả có tử và mẫu nguyên tố cùng nhau, nên phân số đã tối giản.

### Chia vật liệu thành các đoạn bằng nhau lớn nhất

Có hai thanh dài 84 cm và 120 cm. Muốn cắt cả hai thanh thành các đoạn bằng nhau, dài nhất có thể và không thừa vật liệu, độ dài mỗi đoạn phải là ước chung của 84 và 120. Độ dài lớn nhất là:

\[
\gcd(84,120)=12\text{ cm}.
\]

Thanh thứ nhất được 7 đoạn, thanh thứ hai được 10 đoạn.

### Tìm thời điểm các chu kỳ cùng lặp lại

Một tác vụ chạy mỗi 12 phút, một tác vụ khác chạy mỗi 18 phút. Nếu cả hai vừa chạy cùng lúc, lần tiếp theo chúng cùng chạy lại sau số phút nhỏ nhất là bội chung dương nhỏ nhất:

\[
\operatorname{lcm}(12,18)=36\text{ phút}.
\]

UCLN thường phù hợp với bài toán chia thành nhóm hoặc đơn vị bằng nhau lớn nhất; BCNN thường phù hợp với bài toán đồng bộ các chu kỳ.

### Mẫu số chung trong phép cộng phân số

Để cộng `1/6` và `1/8`, có thể chọn mẫu số chung nhỏ nhất là:

\[
\operatorname{lcm}(6,8)=24.
\]

Khi đó:

\[
\frac16+\frac18=\frac4{24}+\frac3{24}=\frac7{24}.
\]

Chọn BCNN giúp mẫu số chung nhỏ nhất, thường tránh tạo ra phân số trung gian có tử và mẫu quá lớn.

### Đồng dư và phương trình tuyến tính modulo

UCLN còn quyết định một phương trình đồng dư tuyến tính có nghiệm hay không. Với số nguyên a, b và số nguyên dương m:

\[
ax\equiv b\pmod m
\]

có nghiệm khi và chỉ khi:

\[
\gcd(a,m)\mid b.
\]

Ví dụ, phương trình:

\[
6x\equiv8\pmod{14}
\]

có `gcd(6,14)=2`, và 2 chia hết 8, nên phương trình có nghiệm. Chia cả hệ số và vế phải cho 2, ta được:

\[
3x\equiv4\pmod7.
\]

Vì 3 có nghịch đảo 5 modulo 7 (`3·5=15≡1 mod 7`), nhân hai vế với 5:

\[
x\equiv20\equiv6\pmod7.
\]

Các nghiệm modulo 14 là `x≡6` và `x≡13 (mod 14)`. Ví dụ này cho thấy UCLN là bước kiểm tra điều kiện tồn tại trước khi tìm nghiệm.

## 11. Độ phức tạp của thuật toán Euclid

Thuật toán Euclid sử dụng một số phép chia có dư. Ở mỗi bước, số dư mới nhỏ hơn số chia trước đó. Vì vậy các giá trị giảm và thuật toán chắc chắn kết thúc.

Số vòng lặp của thuật toán Euclid tăng theo logarit của đầu vào nhỏ hơn. Một kết quả cổ điển cho biết trường hợp cần nhiều bước nhất xuất hiện với các cặp số liên tiếp trong dãy Fibonacci. Do đó số phép chia là `O(log min(a,b))` với a,b dương.

Điều này giải thích vì sao thuật toán Euclid có thể tính UCLN của các số nguyên rất lớn mà không cần liệt kê ước hoặc phân tích đầy đủ thành thừa số nguyên tố.

Mã giả tính cả UCLN và BCNN:

```text
gcd(a, b):
    a = abs(a)
    b = abs(b)
    while b != 0:
        a, b = b, a mod b
    return a

lcm(a, b):
    if a == 0 or b == 0:
        return 0
    return abs((a / gcd(a, b)) * b)
```

Trong mã thực tế, phép chia `a / gcd(a,b)` ở hàm lcm là phép chia nguyên chính xác vì UCLN luôn chia hết a. Nếu dùng kiểu số có giới hạn, vẫn cần kiểm tra tràn khi nhân kết quả với b.

## 12. Những lỗi thường gặp

- **Nhầm UCLN với BCNN:** UCLN là ước chung lớn nhất; BCNN là bội chung dương nhỏ nhất.
- **Chỉ xét số dương mà quên dấu:** với số nguyên âm, UCLN và BCNN thường được tính trên trị tuyệt đối.
- **Dừng thuật toán Euclid quá sớm:** phải tiếp tục cho đến khi số dư bằng 0; số chia khác 0 ở bước cuối là UCLN.
- **Đổi thứ tự phép chia sai:** từ `gcd(a,b)` chuyển thành `gcd(b,a mod b)`, không phải `gcd(a mod b,a mod b)`.
- **Tính BCNN bằng tích trực tiếp:** `a*b` có thể tràn trước khi chia cho UCLN; nên chia một thừa số cho UCLN trước.
- **Nhầm nguyên tố cùng nhau với đều là số nguyên tố:** `8` và `15` nguyên tố cùng nhau dù cả hai đều là hợp số.
- **Dùng công thức tích cho nhiều số như công thức hai số:** phải gộp lần lượt hoặc xét số mũ nguyên tố trên tất cả các số.
- **Bỏ qua trường hợp đầu vào bằng 0:** cần thống nhất quy ước và xử lý trước khi chia cho UCLN trong công thức BCNN.
- **Dùng UCLN khi bài toán hỏi thời điểm trùng chu kỳ:** bài toán đồng bộ chu kỳ thường cần BCNN.
- **Dùng BCNN khi bài toán hỏi kích thước nhóm lớn nhất:** bài toán chia đều thành các phần bằng nhau lớn nhất thường cần UCLN.

## 13. Quy trình giải bài toán UCLN và BCNN

Khi gặp một bài toán, hãy thực hiện theo thứ tự:

1. **Xác định các số đầu vào:** chúng là số nguyên dương, số nguyên bất kỳ hay có thể bằng 0?
2. **Diễn giải yêu cầu:** cần tìm một số chia chung lớn nhất hay một bội chung dương nhỏ nhất?
3. **Chọn phương pháp:** dùng thuật toán Euclid để tính UCLN; dùng công thức tích để suy ra BCNN; dùng phân tích thừa số nếu các phân tích đã có.
4. **Tính toán:** ghi lại từng phép chia có dư hoặc số mũ nguyên tố được chọn.
5. **Kiểm tra kết quả:** UCLN phải chia hết cả hai đầu vào; BCNN phải là bội của cả hai.
6. **Đối chiếu ngữ cảnh:** kiểm tra đơn vị, dấu và các trường hợp đặc biệt như số 0.

## 14. Bài tập tự kiểm tra

**Bài 1 – Tìm UCLN.** Tính `gcd(48,180)` bằng cách liệt kê ước chung, sau đó kiểm tra lại bằng thuật toán Euclid.

**Bài 2 – Thuật toán Euclid.** Tìm `gcd(414,662)` bằng các phép chia có dư. Ghi đầy đủ chuỗi số dư và giải thích vì sao số dư cuối cùng khác 0 là UCLN.

**Bài 3 – Tìm BCNN.** Tính `lcm(84,120)` bằng công thức liên hệ với UCLN. Kiểm tra kết quả có chia hết cho cả 84 và 120 không.

**Bài 4 – Phân tích thừa số.** Cho `a=2^3·3^2·5` và `b=2^2·3·7`. Tìm UCLN và BCNN bằng cách chọn số mũ nhỏ nhất/lớn nhất.

**Bài 5 – Nguyên tố cùng nhau.** Xác định các cặp `(14,25)`, `(21,35)` và `(16,27)` có nguyên tố cùng nhau không. Giải thích vì sao một cặp gồm hai hợp số vẫn có thể nguyên tố cùng nhau.

**Bài 6 – Bézout.** Dùng thuật toán Euclid mở rộng để tìm các số nguyên x,y sao cho `30x+18y=gcd(30,18)`.

**Bài 7 – Chu kỳ.** Hai cảm biến gửi dữ liệu lần lượt sau mỗi 20 giây và 30 giây. Nếu chúng vừa gửi cùng lúc, sau bao lâu chúng lại gửi cùng lúc? Dùng BCNN và giải thích.

**Bài 8 – Đồng dư.** Xác định phương trình `8x≡6 (mod 14)` có nghiệm không. Dựa vào điều kiện UCLN chia hết vế phải trước khi giải.

**Bài tập tổng hợp:** Một xưởng có hai cuộn dây dài 168 m và 210 m. Xưởng muốn cắt cả hai cuộn thành các đoạn bằng nhau, dài nhất có thể, không thừa dây. Hãy tìm độ dài mỗi đoạn, số đoạn từ mỗi cuộn và tổng số đoạn. Sau đó, nếu hai máy kiểm tra chạy theo chu kỳ 14 phút và 21 phút, hãy tính thời gian ngắn nhất để chúng đồng thời hoàn thành một chu kỳ lần nữa. Giải thích vì sao hai câu hỏi dùng hai khái niệm khác nhau.

UCLN giúp tìm đơn vị chung lớn nhất để chia đều; BCNN giúp tìm bội chung nhỏ nhất để đồng bộ các chu kỳ. Thuật toán Euclid biến việc tìm UCLN thành một chuỗi phép chia có dư ngắn gọn, còn công thức `gcd(a,b)·lcm(a,b)=a·b` cho phép tính BCNN hiệu quả. Hãy xác định đúng câu hỏi của bài toán trước khi chọn công cụ.
