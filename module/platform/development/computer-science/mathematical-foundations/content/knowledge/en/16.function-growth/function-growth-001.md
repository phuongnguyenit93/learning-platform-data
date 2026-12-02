# Lũy thừa, hàm mũ và logarit

## 1. Vì sao ba loại hàm này xuất hiện trong khoa học máy tính?

Khi phân tích một thuật toán, ta thường cần mô tả số thao tác theo kích thước đầu vào \(n\). Những biểu thức tưởng giống nhau như \(n^2\), \(2^n\) và \(\log_2 n\) lại mô tả các kiểu tăng trưởng rất khác nhau:

- \(n^2\): mỗi phần tử có thể được ghép với mọi phần tử khác.
- \(2^n\): với mỗi phần tử, có hai lựa chọn độc lập là chọn hoặc không chọn.
- \(\log_2 n\): mỗi bước giảm quy mô công việc xuống khoảng một nửa.

Hiểu các hàm này giúp chuyển từ mô tả bằng lời sang mô hình toán học, giải phương trình đếm số bước và đánh giá liệu cách giải có thể mở rộng khi dữ liệu tăng. Trong bài này, ta tập trung vào ý nghĩa, quy tắc biến đổi và cách nhận diện chúng. Các khẳng định về tốc độ tăng trưởng được hiểu khi biến đầu vào tiến ra vô hạn, trừ khi có điều kiện khác.

## 2. Lũy thừa: cơ số, số mũ và miền xác định

### 2.1. Ý nghĩa của lũy thừa

Với số nguyên dương \(k\), biểu thức \(a^k\) là tích của \(k\) thừa số bằng \(a\):

\[
a^k=\underbrace{a\cdot a\cdots a}_{k\text{ thừa số}}.
\]

Trong đó, \(a\) là **cơ số**, còn \(k\) là **số mũ**. Chẳng hạn, \(3^4=81\).

Ta mở rộng định nghĩa bằng các quy ước nhất quán với phép nhân và phép chia:

\[
a^0=1\quad(a\ne0),\qquad
 a^{-k}=\frac{1}{a^k}\quad(a\ne0).
\]

Ví dụ:

\[
5^0=1,\qquad 2^{-3}=\frac18.
\]

Với \(a>0\), số mũ hữu tỉ được định nghĩa qua căn:

\[
a^{p/q}=\sqrt[q]{a^p},\qquad p\in\mathbb Z,\ q\in\mathbb Z_{>0}.
\]

Do đó, \(16^{1/2}=4\), \(27^{2/3}=9\) và \(9^{-1/2}=1/3\). Định nghĩa tiếp tục được mở rộng sang số mũ thực. Trong bài học này, điều kiện \(a>0\) được dùng khi nói về \(a^x\) với \(x\) là một số thực bất kỳ.

**Lưu ý về miền xác định:** cơ số âm vẫn có thể dùng với số mũ nguyên, chẳng hạn \((-2)^3=-8\), nhưng không tạo ra giá trị thực cho mọi số mũ thực. Biểu thức \(0^0\) cần quy ước theo ngữ cảnh; không tự ý dùng nó như một đẳng thức phổ quát. Số mũ âm cũng không được áp dụng cho cơ số bằng \(0\).

### 2.2. Các quy tắc cơ bản

Với \(a,b>0\) và \(u,v\in\mathbb R\), ta có:

| Quy tắc | Công thức | Ví dụ |
|---|---|---|
| Nhân cùng cơ số | \(a^u a^v=a^{u+v}\) | \(2^3\cdot2^4=2^7\) |
| Chia cùng cơ số | \(a^u/a^v=a^{u-v}\) | \(5^6/5^2=5^4\) |
| Lũy thừa của lũy thừa | \((a^u)^v=a^{uv}\) | \((3^2)^4=3^8\) |
| Lũy thừa của tích | \((ab)^u=a^u b^u\) | \((2\cdot3)^2=2^2\cdot3^2\) |
| Lũy thừa của thương | \((a/b)^u=a^u/b^u\) | \((6/2)^3=6^3/2^3\) |

Các điều kiện trên giúp những công thức này áp dụng an toàn trong tập số thực. Với cơ số âm và số mũ không nguyên, cần kiểm tra miền xác định trước khi biến đổi.

Không có quy tắc tương tự cho phép cộng:

\[
(a+b)^2=a^2+2ab+b^2,
\]

nên nhìn chung \((a+b)^2\ne a^2+b^2\). Ví dụ, \((2+3)^2=25\), còn \(2^2+3^2=13\).

### 2.3. Hàm lũy thừa

Một **hàm lũy thừa** có dạng:

\[
f(x)=x^p,
\]

trong đó \(p\) là hằng số, còn cơ số \(x\) là biến. Để tránh các trường hợp đặc biệt về miền xác định, trước hết xét \(x>0\):

- \(p>0\): hàm tăng; ví dụ \(x\), \(\sqrt{x}=x^{1/2}\), \(x^2\).
- \(p=0\): hàm bằng \(1\).
- \(p<0\): hàm giảm; ví dụ \(x^{-1}=1/x\).

Trong phân tích thuật toán, ta đặc biệt hay gặp \(n^p\) với \(n\) là số nguyên dương và \(p\ge0\) cố định. Một đa thức như \(3n^2+5n+7\) là tổng các hạng lũy thừa với số mũ nguyên không âm. Không phải mọi hàm lũy thừa đều là đa thức: \(\sqrt n\) và \(1/n\) không phải đa thức theo nghĩa này.

Nếu \(n\) được nhân với \(c>0\), thì:

\[
\frac{(cn)^p}{n^p}=c^p.
\]

Ví dụ, gấp đôi đầu vào làm \(n^2\) tăng gấp \(4\), còn \(n^3\) tăng gấp \(8\). Đây là đặc điểm giúp nhận diện tăng trưởng dạng lũy thừa.

## 3. Hàm mũ: biến nằm ở số mũ

### 3.1. Phân biệt \(x^p\) với \(a^x\)

Một **hàm mũ** có dạng:

\[
g(x)=a^x,\qquad a>0,\ a\ne1.
\]

Ở đây, cơ số \(a\) được giữ cố định, còn số mũ \(x\) là biến.

| Biểu thức | Đại lượng cố định | Biến nằm ở đâu? | Loại hàm |
|---|---|---|---|
| \(n^2\) | Số mũ \(2\) | Cơ số | Lũy thừa |
| \(2^n\) | Cơ số \(2\) | Số mũ | Mũ |
| \(n^{1/2}\) | Số mũ \(1/2\) | Cơ số | Lũy thừa |
| \((1/2)^n\) | Cơ số \(1/2\) | Số mũ | Mũ |

Tên gọi cần dựa vào vị trí của biến, không dựa vào việc biểu thức có ký hiệu số mũ hay không.

### 3.2. Tăng trưởng và suy giảm theo hàm mũ

- Nếu \(a>1\), \(a^x\) tăng theo \(x\) và tăng không bị chặn khi \(x\to\infty\).
- Nếu \(0<a<1\), \(a^x\) giảm theo \(x\) và tiến về \(0\) khi \(x\to\infty\).
- Nếu \(a=1\), ta chỉ được hàm hằng \(1\), nên thường tách khỏi định nghĩa hàm mũ.

Điểm đặc trưng là mỗi lần tăng đầu vào thêm \(1\), giá trị được nhân với cùng một hệ số:

\[
\frac{a^{n+1}}{a^n}=a.
\]

Ví dụ, dãy \(2^n\) lần lượt cho \(1,2,4,8,16,\ldots\) khi \(n=0,1,2,3,4,\ldots\). Mỗi phần tử gấp đôi phần tử trước.

Điều này khác với hàm \(n^2\), vì:

\[
\frac{(n+1)^2}{n^2}=\left(1+\frac1n\right)^2,
\]

không phải một hằng số và tiến về \(1\) khi \(n\) lớn.

### 3.3. Đếm lựa chọn độc lập

Cho tập hợp \(S\) có \(n\) phần tử. Để xác định một tập con của \(S\), với mỗi phần tử ta chọn một trong hai trạng thái:

1. Thuộc tập con.
2. Không thuộc tập con.

Các lựa chọn độc lập, nên số tập con là:

\[
\underbrace{2\cdot2\cdots2}_{n\text{ lần}}=2^n.
\]

Với \(n=3\), có \(8\) tập con, bao gồm tập rỗng và chính \(S\). Tổng quát hơn, một chuỗi độ dài \(n\) trên bảng chữ cái có \(a\) ký hiệu có \(a^n\) khả năng, nếu mỗi vị trí được chọn độc lập và được phép lặp ký hiệu.

Một thuật toán **liệt kê tường minh tất cả** các khả năng này phải tạo ra ít nhất \(a^n\) kết quả. Tuy nhiên, chỉ tính **số lượng** của chúng là một nhiệm vụ khác: ta có thể tính biểu thức \(a^n\) mà không liệt kê từng kết quả. Phải phân biệt kích thước không gian ứng viên với lượng công việc mà một thuật toán cụ thể thực sự thực hiện.

## 4. Logarit: giải bài toán tìm số mũ

### 4.1. Định nghĩa và điều kiện

Với \(a>0\), \(a\ne1\) và \(x>0\), ta định nghĩa:

\[
\boxed{\log_a x=y\quad\Longleftrightarrow\quad a^y=x.}
\]

Nói cách khác, \(\log_a x\) trả lời câu hỏi: “Phải nâng \(a\) lên số mũ bao nhiêu để được \(x\)?”

Ví dụ:

\[
\log_2 8=3,\qquad
\log_{10}100=2,\qquad
\log_2\frac14=-2.
\]

Vì \(a^0=1\), nên \(\log_a1=0\). Vì \(a^1=a\), nên \(\log_a a=1\).

Điều kiện \(x>0\) là bắt buộc đối với logarit thực. \(\log_a0\) và \(\log_a(-3)\) không xác định trong tập số thực. Cơ số bằng \(1\) không phù hợp vì \(1^y\) luôn bằng \(1\), không thể cho một số mũ duy nhất đối với mỗi \(x>0\).

### 4.2. Hàm mũ và logarit là hai hàm ngược nhau

Hai phép toán khử nhau trong miền xác định:

\[
\log_a(a^t)=t\quad(t\in\mathbb R),
\]

\[
a^{\log_a x}=x\quad(x>0).
\]

Hàm \(x\mapsto a^x\) đưa số thực sang số thực dương. Hàm \(x\mapsto\log_a x\) đi theo chiều ngược lại, từ số thực dương sang số thực.

Với \(a>1\), logarit tăng: nếu \(0<u<v\), thì \(\log_a u<\log_a v\). Với \(0<a<1\), logarit giảm và chiều bất đẳng thức đảo lại. Khi phân tích số bước của thuật toán, cơ số thường lớn hơn \(1\), chẳng hạn \(2\).

### 4.3. Quy tắc biến đổi logarit

Với \(a>0\), \(a\ne1\), \(u,v>0\) và \(r\in\mathbb R\):

\[
\log_a(uv)=\log_a u+\log_a v,
\]

\[
\log_a\left(\frac uv\right)=\log_a u-\log_a v,
\]

\[
\log_a(u^r)=r\log_a u.
\]

Có thể thấy nguồn gốc của quy tắc đầu bằng cách đặt \(u=a^s\), \(v=a^t\). Khi đó \(uv=a^{s+t}\), nên \(\log_a(uv)=s+t\).

Ví dụ:

\[
\log_2(8\cdot4)=\log_2 8+\log_2 4=3+2=5,
\]

\[
\log_2(n^3)=3\log_2 n\quad(n>0).
\]

Không có quy tắc biến logarit của tổng thành tổng logarit:

\[
\log_2(4+4)=3,
\qquad
\log_2 4+\log_2 4=4.
\]

Để rút gọn một biểu thức, phải kiểm tra phép toán **bên trong** logarit là tích, thương, lũy thừa hay tổng.

### 4.4. Đổi cơ số

Với \(a,b>0\), \(a,b\ne1\) và \(x>0\):

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}.}
\]

Chẳng hạn:

\[
\log_2 x=\frac{\ln x}{\ln2},
\qquad
\log_2 x=(\log_2 10)\log_{10}x.
\]

Ở đây, \(\ln x=\log_e x\) là logarit tự nhiên, với \(e\) xấp xỉ \(2{,}71828\).

Các logarit có cơ số cố định lớn hơn \(1\) chỉ khác nhau bởi một hệ số dương cố định. Do đó, khi chỉ xét lớp tăng trưởng tiệm cận, người ta thường viết \(\log n\) mà không ghi cơ số. Khi cần **giá trị cụ thể**, như số lần chia đôi hay số bit, phải ghi rõ cơ số.

Điều kiện “cố định” rất quan trọng. Chẳng hạn, \(\log_n n=1\) với \(n>1\); đây không phải logarit có cơ số hằng khi \(n\) biến thiên.

## 5. Chia lặp lại, nhân lặp lại và số bước nguyên

### 5.1. Giảm một nửa sau mỗi bước

Giả sử kích thước ban đầu là \(n\ge1\), và sau mỗi bước đại lượng lý tưởng được chia đôi. Sau \(k\) bước, nó là:

\[
\frac{n}{2^k}.
\]

Muốn đại lượng này không lớn hơn \(1\), cần:

\[
\frac{n}{2^k}\le1
\iff 2^k\ge n
\iff k\ge\log_2 n.
\]

Vì \(k\) là số nguyên không âm, số bước nhỏ nhất là:

\[
k=\lceil\log_2 n\rceil.
\]

Ví dụ, \(n=20\): sau \(5\) lần chia đôi ta có \(20/32\le1\), còn sau \(4\) lần thì \(20/16>1\).

Ký hiệu \(\lceil x\rceil\) là số nguyên nhỏ nhất không bé hơn \(x\); \(\lfloor x\rfloor\) là số nguyên lớn nhất không lớn hơn \(x\).

### 5.2. Phép chia nguyên có thể đổi công thức chính xác

Xét đoạn Java sau với \(n\) là số nguyên dương:

```java
int steps = 0;
int size = n;
while (size > 1) {
    size /= 2; // Chia nguyên: phần thập phân bị bỏ.
    steps++;
}
```

Sau \(k\) vòng, `size` bằng \(\lfloor n/2^k\rfloor\). Với đoạn code này:

\[
\text{steps}=\lfloor\log_2 n\rfloor.
\]

Ví dụ, \(n=20\) cho dãy `20 → 10 → 5 → 2 → 1`, nên chỉ có \(4\) vòng. Với \(n=1\), vòng lặp không chạy và \(\lfloor\log_2 1\rfloor=0\).

Cả mô hình chia số thực ở trên và đoạn code chia nguyên đều có số bước tăng theo logarit. Tuy nhiên, muốn đếm **chính xác**, phải xem cách làm tròn và điều kiện dừng. Không thể chọn dấu sàn hay dấu trần chỉ từ cụm từ “chia đôi”.

### 5.3. Tăng gấp đôi sau mỗi bước

Giả sử bắt đầu từ \(1\) và mỗi lần nhân \(2\). Sau \(k\) lần, giá trị bằng \(2^k\). Số lần nhỏ nhất để đạt hoặc vượt \(n\ge1\) là:

\[
k=\lceil\log_2 n\rceil.
\]

Tổng quát, nếu mỗi lần nhân với \(a>1\), thì cần \(\lceil\log_a n\rceil\) lần để từ \(1\) đạt hoặc vượt \(n\). Nếu đếm số lần **kiểm tra điều kiện** của một vòng lặp, có thể phải cộng thêm lần kiểm tra cuối cùng. Cần nêu rõ đang đếm đại lượng nào.

## 6. So sánh tốc độ tăng trưởng

### 6.1. Nhìn qua các giá trị cụ thể

| \(n\) | \(\log_2 n\) | \(n\) | \(n^2\) | \(2^n\) |
|---:|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 | 2 |
| 2 | 1 | 2 | 4 | 4 |
| 4 | 2 | 4 | 16 | 16 |
| 8 | 3 | 8 | 64 | 256 |
| 16 | 4 | 16 | 256 | 65 536 |
| 32 | 5 | 32 | 1 024 | 4 294 967 296 |

Khi \(n\) tăng từ \(16\) lên \(32\):

- \(\log_2 n\) tăng thêm \(1\).
- \(n^2\) được nhân \(4\).
- \(2^n\) được nhân \(2^{16}=65\,536\).

Một bảng hữu hạn minh họa xu hướng nhưng không thay thế chứng minh về mọi \(n\) đủ lớn.

### 6.2. Quan hệ khi đầu vào lớn

Với \(a>1\), \(b>1\) và \(p>0\) là các hằng số cố định:

\[
\lim_{n\to\infty}\frac{\log_b n}{n^p}=0,
\qquad
\lim_{n\to\infty}\frac{n^p}{a^n}=0.
\]

Phân số tiến về \(0\) nghĩa là tử số trở nên nhỏ tùy ý so với mẫu số khi \(n\) đủ lớn. Vì vậy:

- Logarit tăng chậm hơn mọi lũy thừa dương cố định của \(n\).
- Mọi lũy thừa cố định của \(n\) tăng chậm hơn hàm mũ cơ số cố định lớn hơn \(1\).

Một cách nhìn cho quan hệ thứ hai là đặt \(u_n=n^p/a^n\). Ta có:

\[
\frac{u_{n+1}}{u_n}
=\frac{(1+1/n)^p}{a}
\longrightarrow\frac1a<1.
\]

Từ một vị trí đủ xa, tồn tại hằng số \(q<1\) sao cho tỉ số này không lớn hơn \(q\). Khi đó các giá trị tiếp theo của \(u_n\) được chặn trên bởi một dãy hình học có công bội \(q\), nên tiến về \(0\). Đây là lý do hàm mũ cuối cùng vượt mọi lũy thừa cố định.

Quan hệ thứ nhất cũng có thể hiểu qua việc đổi biến \(t=\ln n\):

\[
\frac{\log_b n}{n^p}
=\frac{t}{(\ln b)e^{pt}}.
\]

Tử số là bậc nhất theo \(t\), còn mẫu số tăng theo hàm mũ của \(t\).

Các kết luận này không nói rằng bất đẳng thức tương ứng đúng ở mọi đầu vào nhỏ. Ví dụ, \(n^{10}\) có thể lớn hơn \(2^n\) trong một khoảng dài trước khi \(2^n\) vượt lên. Hệ số, số mũ và phạm vi dữ liệu thực tế vẫn cần được xem xét.

### 6.3. Đổi cơ số có tác động khác nhau

Đổi cơ số logarit chỉ nhân một hệ số:

\[
\log_2 n=\frac{\ln n}{\ln2}.
\]

Trong khi đó, đổi cơ số của hàm mũ có thể thay đổi tốc độ tăng trưởng rất lớn:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n\longrightarrow\infty.
\]

Vì vậy, không thể áp dụng nhận xét “bỏ cơ số vì chỉ khác hằng số” của logarit sang hàm mũ.

## 7. Những mô hình thường gặp trong máy tính

### 7.1. Số bit cần để biểu diễn một số nguyên dương

Một chuỗi \(b\) bit có \(2^b\) mẫu bit. Nếu dùng để biểu diễn số nguyên không dấu, các giá trị là từ \(0\) đến \(2^b-1\).

Với số nguyên dương \(N\), độ dài biểu diễn nhị phân không có số \(0\) vô nghĩa ở đầu là số nguyên \(b\) thỏa mãn:

\[
2^{b-1}\le N<2^b.
\]

Lấy logarit cơ số \(2\):

\[
b-1\le\log_2 N<b,
\]

nên:

\[
\boxed{b=\lfloor\log_2 N\rfloor+1.}
\]

Ví dụ, \(N=13\) có dạng nhị phân `1101`, cần \(4\) bit. Công thức này áp dụng cho \(N\ge1\); số \(0\) thường được viết bằng một bit `0` và được xử lý riêng. Công thức cũng không bao gồm bit dấu hay các phần mã hóa bổ sung.

Cần phân biệt **giá trị số** \(N\) với **độ dài đầu vào** \(b\). Vì \(N\) có thể xấp xỉ \(2^b\), một thuật toán chạy \(N\) lần có thể cần số vòng tăng theo hàm mũ của độ dài biểu diễn số đó.

### 7.2. Cây nhị phân đầy đủ theo tầng

Xét một cây có gốc ở độ sâu \(0\), và mỗi nút chưa ở tầng cuối có đúng hai con. Ở độ sâu \(d\), có \(2^d\) nút. Nếu các tầng từ \(0\) đến \(h\) đều đầy đủ, tổng số nút là:

\[
1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Theo chiều ngược lại, độ sâu liên quan đến logarit của số nút. Đây là cơ sở để hiểu vì sao một cấu trúc cây có hình dạng cân bằng có thể có đường đi ngắn, trong khi tổng số nút vẫn lớn.

Điều kiện hình dạng rất quan trọng: một cây chỉ có một nhánh dài có thể có chiều cao \(N-1\) khi có \(N\) nút. Không phải cứ dùng cây nhị phân là chiều cao tự động tăng theo logarit.

### 7.3. Lũy thừa nhanh

Tính \(a^n\) bằng cách nhân liên tiếp \(a\) với chính nó cần số phép nhân tăng tuyến tính theo \(n\). Ta có thể dùng:

\[
a^{2k}=(a^k)^2,
\qquad
a^{2k+1}=a\,(a^k)^2.
\]

Nhờ đó, mỗi lần xử lý một bit của số mũ hoặc chia số mũ cho \(2\). Đoạn Java sau minh họa số mũ nguyên không âm và dùng `BigInteger` để tránh tràn kiểu số nguyên cố định:

```java
import java.math.BigInteger;

static BigInteger power(BigInteger base, int exponent) {
    if (exponent < 0) {
        throw new IllegalArgumentException("exponent must be non-negative");
    }

    BigInteger result = BigInteger.ONE;
    BigInteger factor = base;
    int remaining = exponent;

    while (remaining > 0) {
        if ((remaining & 1) != 0) {
            result = result.multiply(factor);
        }
        remaining /= 2;
        if (remaining > 0) {
            factor = factor.multiply(factor);
        }
    }
    return result;
}
```

Với \(n\ge1\), vòng lặp chạy \(\lfloor\log_2 n\rfloor+1\) lần. Mỗi vòng thực hiện tối đa hai phép nhân, nên số phép nhân tăng theo logarit của \(n\). Với \(n=0\), hàm trả về \(1\); đây là quy ước của hàm kể cả khi `base` bằng \(0\).

Có thể kiểm tra tính đúng đắn bằng bất biến toán học:

\[
\text{result}\cdot\text{factor}^{\text{remaining}}
=\text{base}^{\text{exponent}}.
\]

Ban đầu bất biến đúng. Khi số mũ còn lại là lẻ, ta chuyển một thừa số sang `result`; sau đó chia đôi số mũ và bình phương `factor` nếu còn bước tiếp theo. Khi `remaining` bằng \(0\), `result` chính là kết quả cần tìm. Các lũy thừa số mũ \(0\) trong lập luận này dùng quy ước nhân rỗng bằng \(1\).

**Mô hình chi phí:** số phép nhân tăng theo logarit không có nghĩa toàn bộ thời gian tính luôn chỉ tăng theo logarit. Với `BigInteger`, các số trung gian dài dần, và chi phí mỗi phép nhân phụ thuộc số bit của chúng. Chẳng hạn, biểu diễn nhị phân của \(2^n\) đã cần \(n+1\) bit. Đếm phép toán và đếm thao tác trên bit là hai mức mô hình khác nhau.

## 8. Tránh nhầm lẫn khi chuyển sang Java

1. **`^` không phải phép lũy thừa.** Trong Java, với các toán hạng số nguyên, `a ^ b` là XOR theo bit. `2 ^ 3` cho \(1\), không phải \(8\).
2. **`Math.log(x)` là logarit tự nhiên.** Có thể biểu diễn \(\log_2 x\) bằng `Math.log(x) / Math.log(2.0)`, nhưng kết quả là số dấu phẩy động.
3. **Công thức toán học chính xác không bảo đảm phép tính số thực chính xác.** Sai số làm tròn có thể ảnh hưởng việc lấy sàn hoặc trần gần một số nguyên. Khi cần độ dài bit chính xác của một số nguyên dương, hãy dùng phép toán số nguyên hoặc API độ dài bit phù hợp thay vì mặc định lấy logarit dấu phẩy động.
4. **Kết quả lũy thừa có thể tràn rất nhanh.** Ví dụ, \(2^{31}\) vượt giá trị dương lớn nhất của `int`. Dùng `long` chỉ dời giới hạn; nếu cần số nguyên lớn chính xác, phải chọn biểu diễn thích hợp như `BigInteger`.
5. **Tăng biến gấp đôi có thể làm vòng lặp sai khi tràn.** Một biến `int` bị nhân \(2\) nhiều lần có thể đổi dấu hoặc trở thành \(0\). Khi hiện thực mô hình toán học, phải bảo đảm miền giá trị đủ lớn hoặc kiểm tra tràn.

## 9. Bài tập tự kiểm tra có lời giải

### Bài 1: Nhận diện loại hàm

Phân loại \(n^5\), \(5^n\), \(\log_5 n\), \(n^{-2}\) và \((1/5)^n\).

**Lời giải:** \(n^5\) và \(n^{-2}\) là hàm lũy thừa; \(5^n\) và \((1/5)^n\) là hàm mũ; \(\log_5 n\) là hàm logarit. Trong các hàm mũ, \(5^n\) tăng còn \((1/5)^n\) giảm khi \(n\) tăng.

### Bài 2: Giải phương trình bằng cách đổi về cùng cơ số

Giải \(2^{x+1}=32\).

**Lời giải:** Vì \(32=2^5\), tính đơn ánh của hàm mũ cơ số \(2\) cho \(x+1=5\), nên \(x=4\).

### Bài 3: Giải phương trình logarit và kiểm tra miền xác định

Giải \(\log_2(x-1)=3\).

**Lời giải:** Điều kiện là \(x>1\). Từ định nghĩa, \(x-1=2^3=8\), suy ra \(x=9\), thỏa điều kiện.

### Bài 4: Đếm số lần tăng gấp đôi

Từ \(1\), cần nhân \(2\) bao nhiêu lần để đạt hoặc vượt \(1000\)?

**Lời giải:** \(2^9=512<1000\le1024=2^{10}\), nên cần \(10\) lần. Đây là \(\lceil\log_2 1000\rceil\).

### Bài 5: Tính số bit

Cần bao nhiêu bit để viết số nguyên dương \(1000\) ở hệ nhị phân?

**Lời giải:** \(2^9\le1000<2^{10}\), nên cần \(10\) bit. Không nhầm với \(1024\): số đó cần \(11\) bit vì bằng \(2^{10}\).

### Bài 6: Kiểm tra một đẳng thức đáng nghi

Có đúng là \(\log_2(n+1)=\log_2 n+1\) với mọi \(n>0\) không?

**Lời giải:** Không. Vế phải bằng \(\log_2(2n)\). Vì logarit cơ số \(2\) là đơn ánh, đẳng thức chỉ đúng khi \(n+1=2n\), tức \(n=1\).

### Bài 7: Phân biệt số vòng và giá trị số mũ

Một chương trình thực hiện một thao tác cho mỗi tập con của tập \(n\) phần tử. Chương trình khác bắt đầu từ kích thước \(n\ge1\), mỗi bước thay kích thước bằng nửa trước đó và dừng khi không quá \(1\). Mỗi mô hình gắn với hàm nào?

**Lời giải:** Chương trình đầu thực hiện \(2^n\) thao tác theo mô tả. Chương trình sau gắn với \(\log_2 n\); số bước chính xác còn phụ thuộc phép chia là chia số thực, lấy sàn hay lấy trần. Một bên tạo số lượng khả năng bằng phép nhân lặp lại, bên kia hỏi cần bao nhiêu bước để đảo ngược sự tăng đó.

## 10. Các điểm cần nắm chắc

- Trong \(n^p\), số mũ \(p\) cố định; trong \(a^n\), cơ số \(a\) cố định.
- Logarit là số mũ cần tìm: \(\log_a x=y\) tương đương \(a^y=x\), với \(a>0\), \(a\ne1\), \(x>0\).
- Phép nhân bên trong logarit chuyển thành phép cộng; phép cộng bên trong không có quy tắc tách tương tự.
- Chia hoặc nhân kích thước theo một hệ số cố định lớn hơn \(1\) dẫn đến số bước logarit; các lựa chọn độc lập theo từng vị trí dẫn đến số khả năng dạng mũ.
- Khi đầu vào đủ lớn, logarit tăng chậm hơn lũy thừa dương cố định, và lũy thừa cố định tăng chậm hơn hàm mũ có cơ số cố định lớn hơn \(1\).
- Để dùng các mô hình này đúng trong chương trình, phải nói rõ kích thước đầu vào, cách làm tròn, điều kiện dừng và mô hình chi phí phép toán.