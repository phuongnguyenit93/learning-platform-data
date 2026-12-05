# Phép chia hết, ước số và bội số

Trong khoa học máy tính, nhiều bài toán cần kiểm tra một số có chia đều thành các nhóm hay không, xác định các vị trí cách đều nhau, chia dữ liệu thành các khối bằng kích thước, hoặc tìm chu kỳ chung của nhiều tiến trình. Những thao tác này dựa trên các khái niệm cơ bản của số học: **chia hết**, **ước số** và **bội số**.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc.

## 1. Định nghĩa phép chia hết

Với hai số nguyên \(a,b\), ta nói **\(a\) chia hết \(b\)** nếu tồn tại một số nguyên \(k\) sao cho:

\[
b=a\cdot k.
\]

Ký hiệu \(a\mid b\). Trong bài học này, ước số \(a\) phải khác \(0\).

\[
a\mid b\iff \exists k\in\mathbb{Z}:\ b=ak,\quad a\neq0.
\]

Ví dụ: \(3\mid12\), vì \(12=3\cdot4\); \(5\mid-20\), vì \(-20=5\cdot(-4)\); \(7\nmid30\), vì không có số nguyên \(k\) sao cho \(30=7k\).

Với mọi \(a\neq0\), ta có \(a\mid0\) và \(a\mid a\). Theo quy ước, \(0\) không được dùng làm ước số vì phép chia cho \(0\) không được định nghĩa.

## 2. Ước số và bội số

Nếu \(a\mid b\), ta gọi \(a\) là **ước số** của \(b\), còn \(b\) là **bội số** của \(a\). Các bội của \(4\) trong số nguyên là:

\[
\ldots,-12,-8,-4,0,4,8,12,16,\ldots
\]

Các ước dương của \(18\) là \(\{1,2,3,6,9,18\}\). Với số nguyên dương \(n\), mọi ước dương của \(n\) nằm trong đoạn từ \(1\) đến \(n\), nên tập ước dương là hữu hạn.

| Khái niệm | Câu hỏi | Ví dụ với \(6\) |
|---|---|---|
| Ước | Số nào nhân với một số nguyên cho ra \(6\)? | \(1,2,3,6\) |
| Bội | \(6\) nhân với số nguyên nào? | \(\ldots,-6,0,6,12,\ldots\) |

## 3. Tính chất cơ bản

**Phản xạ:** với \(a\neq0\), \(a\mid a\), vì \(a=a\cdot1\).

**Bắc cầu:** nếu \(a\mid b\) và \(b\mid c\), thì \(a\mid c\). Thật vậy, viết \(b=am\), \(c=bn\) với \(m,n\in\mathbb{Z}\). Khi đó \(c=a(mn)\), nên \(a\mid c\).

**Nhân với số nguyên:** nếu \(a\mid b\), thì \(a\mid bc\) với mọi \(c\in\mathbb{Z}\), vì \(b=ak\) kéo theo \(bc=a(kc)\).

**Tổ hợp tuyến tính:** nếu \(a\mid b\) và \(a\mid c\), thì với mọi \(m,n\in\mathbb{Z}\):

\[
a\mid(mb+nc).
\]

Vì \(b=ar,c=as\), nên \(mb+nc=a(mr+ns)\). Các trường hợp \(a\mid(b+c)\) và \(a\mid(b-c)\) là hệ quả.

**Đổi dấu:** nếu \(a\mid b\), thì \((-a)\mid b\), \(a\mid(-b)\) và \((-a)\mid(-b)\).

**So sánh độ lớn:** nếu \(a\mid b\) và \(b\neq0\), thì \(|a|\leq|b|\). Bởi \(b=ak\), \(k\neq0\), nên \(|k|\geq1\) và \(|b|=|a||k|\geq|a|\).

Chia hết không có tính đối xứng: \(3\mid12\), nhưng \(12\nmid3\). Nếu \(a,b\) dương và \(a\mid b,b\mid a\), thì \(a=b\).

## 4. Định lý chia Euclid

Với mọi số nguyên \(a\) và số nguyên dương \(d\), tồn tại duy nhất \(q,r\in\mathbb{Z}\) sao cho:

\[
a=dq+r,\qquad 0\leq r<d.
\]

\(q\) là thương nguyên, \(r\) là số dư. Ví dụ \(23=5\cdot4+3\). Với số bị chia âm, số dư Euclid vẫn không âm: \(-17=5\cdot(-4)+3\).

Từ định lý này:

\[
d\mid a\iff r=0.
\]

Ví dụ \(6\mid42\) vì \(42=6\cdot7+0\), nhưng \(6\nmid43\) vì \(43=6\cdot7+1\).

Một hàm kiểm tra chia hết trong Java:

~~~java
boolean divides(int divisor, int value) {
    if (divisor == 0) {
        throw new IllegalArgumentException("Divisor must be non-zero");
    }
    return value % divisor == 0;
}
~~~

Trong Java, số dư có thể âm khi số bị chia âm, nhưng kiểm tra số dư bằng \(0\) vẫn đúng để xác định chia hết. Chương trình cần xử lý riêng trường hợp số chia bằng \(0\).

## 5. Ước chung và ước chung lớn nhất

\(d\neq0\) là ước chung của \(a,b\) nếu \(d\mid a\) và \(d\mid b\). Ước chung dương lớn nhất được ký hiệu \(\gcd(a,b)\).

Ví dụ, các ước chung dương của \(18\) và \(30\) là \(\{1,2,3,6\}\), do đó \(\gcd(18,30)=6\).

Với \(24\) và \(36\):

\[
Div^+(24)=\{1,2,3,4,6,8,12,24\},
\]
\[
Div^+(36)=\{1,2,3,4,6,9,12,18,36\}.
\]

Ước chung dương lớn nhất là \(12\), nên \(\gcd(24,36)=12\). Liệt kê phù hợp với số nhỏ; thuật toán Euclid phù hợp hơn khi số lớn.

## 6. Bội chung và bội chung nhỏ nhất

\(m\) là bội chung của \(a,b\) nếu \(a\mid m\) và \(b\mid m\). Với hai số nguyên dương, bội chung dương nhỏ nhất ký hiệu \(\operatorname{lcm}(a,b)\).

Bội dương của \(4\) là \(4,8,12,16,\ldots\); bội dương của \(6\) là \(6,12,18,24,\ldots\). Do đó \(\operatorname{lcm}(4,6)=12\).

Với \(a,b>0\):

\[
\gcd(a,b)\cdot\operatorname{lcm}(a,b)=a\cdot b.
\]

Ví dụ \(\gcd(12,18)=6\), \(\operatorname{lcm}(12,18)=36\), và \(6\cdot36=12\cdot18\).

## 7. Phân tích thành thừa số và đếm ước

Ví dụ:

\[
60=2^2\cdot3\cdot5.
\]

Mỗi ước dương của \(60\) có dạng \(2^a3^b5^c\), với \(a\in\{0,1,2\}\), \(b,c\in\{0,1\}\). Số cách chọn bộ số mũ là \(3\cdot2\cdot2=12\), nên \(60\) có \(12\) ước dương.

Tổng quát, nếu \(n=p_1^{e_1}\cdots p_k^{e_k}>1\) là phân tích nguyên tố với \(p_i\) là các số nguyên tố đôi một khác nhau và \(e_i\) là các số nguyên dương, số ước dương là:

\[
\tau(n)=\prod_{i=1}^{k}(e_i+1).
\]

## 8. Ứng dụng trong khoa học máy tính

- **Chia nhóm dữ liệu:** có \(n\) bản ghi, mỗi nhóm \(k\) bản ghi và không dư khi \(k\mid n\). Ví dụ \(120\) bản ghi chia nhóm \(8\) phần tử được thành \(15\) nhóm.
- **Lập lịch định kỳ:** nếu một tác vụ chạy mỗi \(a\) giây và tác vụ khác chạy mỗi \(b\) giây, thời gian dương nhỏ nhất chúng cùng chạy lại là \(\operatorname{lcm}(a,b)\). Với chu kỳ \(4\) và \(6\) giây, thời điểm chung là sau \(12\) giây.
- **Căn chỉnh dữ liệu:** vùng nhớ kích thước \(n\) byte được căn chỉnh theo khối \(k\) byte khi \(k\mid n\). Nếu không, có thể thêm phần đệm để đạt bội kế tiếp.
- **Kiểm tra chu kỳ:** điều kiện \(k\mid i\) xác định bộ đếm \(i\) đã đến một mốc sau mỗi \(k\) bước.

## 9. Những lỗi thường gặp

- Nhầm \(a\mid b\): \(a\) là ước, \(b\) là bội.
- Dùng \(0\) làm ước số.
- Cho rằng số dư Euclid luôn dương; điều kiện chính xác là \(0\leq r<d\) với \(d>0\).
- Nhầm chia hết với phép chia gần đúng; cần số dư bằng \(0\).
- Liệt kê cả ước âm khi đề chỉ yêu cầu ước dương.
- Nhầm ước chung với bội chung.
- Áp dụng hệ thức GCD–LCM mà không kiểm tra giả thiết; công thức trong bài được dùng cho \(a,b>0\).

## 10. Quy trình giải bài toán chia hết

1. Xác định miền số: số nguyên, số nguyên dương hay số tự nhiên.
2. Viết \(a\mid b\) thành \(b=ak\), với \(k\in\mathbb{Z}\) và \(a\neq0\).
3. Nếu cần, dùng \(b=aq+r\), \(0\leq r<a\) với \(a>0\).
4. Biến đổi biểu thức bằng tính chất cộng, trừ và nhân các bội.
5. Xác định bài toán yêu cầu ước chung lớn nhất hay bội chung nhỏ nhất.
6. Kiểm tra kết quả bằng định nghĩa hoặc số dư.
7. Khi viết chương trình, xử lý số chia bằng \(0\), giá trị biên và giới hạn kiểu dữ liệu.

## 11. Bài tập tự kiểm tra

**Bài 1.** Đúng hay sai: \(4\mid28\), \(6\mid35\), \(5\mid0\), \(0\mid5\).

**Bài 2.** Liệt kê ước dương của \(24\) và năm bội không âm đầu tiên của \(5\).

**Bài 3.** Chứng minh nếu \(d\mid a\) và \(d\mid b\), thì \(d\mid(3a-2b)\).

**Bài 4.** Tìm thương và số dư khi chia \(-23\) cho \(6\) theo định lý chia Euclid.

**Bài 5.** Tìm \(\gcd(24,36)\) và \(\operatorname{lcm}(24,36)\).

**Bài 6.** Có thể chia \(168\) bản ghi thành các nhóm \(12\) bản ghi không dư không? Có bao nhiêu nhóm?

**Bài 7.** Hai tác vụ chạy lần lượt mỗi \(8\) giây và \(12\) giây. Nếu bắt đầu cùng lúc, sau bao lâu chúng lại chạy cùng lúc?

### Đáp án gợi ý

1. \(4\mid28\) đúng; \(6\nmid35\); \(5\mid0\) đúng; \(0\mid5\) không được xác định vì \(0\) không là ước số theo quy ước.
2. Ước dương của \(24\): \(\{1,2,3,4,6,8,12,24\}\). Năm bội không âm đầu tiên của \(5\): \(0,5,10,15,20\).
3. Viết \(a=dr,b=ds\) với \(r,s\in\mathbb{Z}\). Khi đó \(3a-2b=d(3r-2s)\), nên \(d\mid(3a-2b)\).
4. \(-23=6\cdot(-4)+1\). Thương \(q=-4\), số dư \(r=1\).
5. \(\gcd(24,36)=12\); \(\operatorname{lcm}(24,36)=24\cdot36/12=72\).
6. Có, vì \(168=12\cdot14\), nên có \(14\) nhóm.
7. \(\operatorname{lcm}(8,12)=24\), nên sau \(24\) giây.

## Kết luận

Phép chia hết \(a\mid b\) diễn đạt rằng \(b\) là một bội nguyên của \(a\), hay \(a\) là ước của \(b\). Quan hệ chia hết có tính phản xạ, bắc cầu và ổn định dưới các tổ hợp tuyến tính nguyên của những bội cùng ước. Định lý chia Euclid bổ sung thương và số dư duy nhất, trong đó chia hết tương đương với số dư bằng \(0\). Các khái niệm ước chung, ước chung lớn nhất, bội chung và bội chung nhỏ nhất giúp giải quyết bài toán chia nhóm, căn chỉnh dữ liệu và đồng bộ chu kỳ trong khoa học máy tính.
