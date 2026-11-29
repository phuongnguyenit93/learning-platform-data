# Các quy tắc logarit và phép đổi cơ số

Logarit xuất hiện khi ta muốn biết một đại lượng đã được nhân lên bao nhiêu lần. Nếu một thuật toán tăng phạm vi xử lý từ 1 lên 2, 4, 8, 16, câu hỏi “cần bao nhiêu lần tăng gấp đôi để đạt kích thước \(n\)?” chính là một câu hỏi về logarit.

Các quy tắc logarit giúp biến phép nhân thành phép cộng, phép chia thành phép trừ và số mũ thành hệ số. Trong nền tảng toán học cho khoa học máy tính, chúng là công cụ để biến đổi biểu thức, giải phương trình, đếm số bước của thuật toán và hiểu vì sao cơ số thường không ảnh hưởng đến lớp tăng trưởng tiệm cận.

Sau bài học này, bạn có thể:

- Xác định điều kiện để một logarit có nghĩa trong tập số thực.
- Sử dụng và giải thích các quy tắc tích, thương, lũy thừa.
- Đổi cơ số đúng cách, kể cả khi hai cơ số khác phía so với 1.
- Giải các bài toán logarit mà vẫn kiểm soát miền xác định và chiều bất đẳng thức.
- Phân biệt phép biến đổi chính xác với việc bỏ qua hệ số trong phân tích tăng trưởng.

## 1. Logarit là phép toán ngược của lũy thừa

Với \(a>0\), \(a\ne1\), \(x>0\), định nghĩa:

$$
\log_a x=y \quad\Longleftrightarrow\quad a^y=x.
$$

Trong biểu thức \(\log_a x\):

- \(a\) là **cơ số**.
- \(x\) là **đối số**.
- Kết quả là số mũ cần đặt lên \(a\) để nhận được \(x\).

Ví dụ:

$$
\log_2 8=3 \quad\text{vì}\quad 2^3=8.
$$

$$
\log_2\frac18=-3 \quad\text{vì}\quad 2^{-3}=\frac18.
$$

$$
\log_{1/2}8=-3 \quad\text{vì}\quad \left(\frac12\right)^{-3}=8.
$$

Kết quả logarit có thể âm, bằng 0 hoặc dương. Điều kiện dương áp dụng cho đối số, không áp dụng cho kết quả.

### 1.1. Vì sao phải có điều kiện về cơ số và đối số?

Với \(a>0\), mọi giá trị \(a^y\) đều dương. Vì vậy, \(\log_a0\) và \(\log_a(-5)\) không xác định trong tập số thực.

Nếu \(a=1\), ta có \(1^y=1\) với mọi \(y\). Phương trình \(1^y=x\) không có nghiệm khi \(x\ne1\), còn khi \(x=1\) thì không xác định được một số mũ duy nhất. Do đó cơ số 1 bị loại.

Cơ số bằng 0 hoặc âm cũng không tạo ra hàm mũ thực xác định, khả nghịch trên toàn bộ \(\mathbb R\) như yêu cầu của định nghĩa đang dùng.

### 1.2. Các giá trị nền tảng

Với mọi cơ số hợp lệ:

$$
\log_a1=0,\qquad \log_a a=1.
$$

Hai phép toán ngược nhau cho ta:

$$
\log_a(a^t)=t\qquad(t\in\mathbb R),
$$

$$
a^{\log_a x}=x\qquad(x>0).
$$

Đừng bỏ qua điều kiện \(x>0\) ở đẳng thức thứ hai: phải xác định được \(\log_a x\) trước khi đặt nó vào số mũ.

### 1.3. Những ký hiệu thường gặp

| Ký hiệu | Ý nghĩa |
| --- | --- |
| \(\log_2 x\) | Logarit cơ số 2, thường dùng với bit và chia đôi |
| \(\log_{10}x\) | Logarit cơ số 10, thường dùng với chữ số thập phân |
| \(\ln x\) | Logarit tự nhiên, cơ số \(e\) |
| \(\log x\) | Ký hiệu có cơ số phụ thuộc quy ước của tài liệu |

Khi cần tính giá trị cụ thể, hãy ghi rõ cơ số. Trong một nhận xét tiệm cận, ký hiệu \(\log n\) thường ngầm chỉ một cơ số cố định lớn hơn 1; ta sẽ giải thích chính xác ý nghĩa này ở phần sau.

## 2. Ba quy tắc biến đổi cốt lõi

Trong toàn bộ phần này, giả sử:

$$
a>0,\qquad a\ne1,\qquad x>0,\qquad y>0.
$$

| Quy tắc | Công thức | Thao tác được chuyển đổi |
| --- | --- | --- |
| Logarit của tích | \(\log_a(xy)=\log_a x+\log_a y\) | Nhân thành cộng |
| Logarit của thương | \(\log_a(x/y)=\log_a x-\log_a y\) | Chia thành trừ |
| Logarit của lũy thừa | \(\log_a(x^r)=r\log_a x\), \(r\in\mathbb R\) | Số mũ thành hệ số |

Các hạng logarit được cộng hoặc trừ trong hai dòng đầu phải có cùng cơ số.

### 2.1. Quy tắc tích và nguồn gốc của nó

Đặt \(u=\log_a x\), \(v=\log_a y\). Theo định nghĩa:

$$
x=a^u,\qquad y=a^v.
$$

Dùng quy tắc nhân lũy thừa cùng cơ số:

$$
xy=a^u a^v=a^{u+v}.
$$

Vậy số mũ tạo ra \(xy\) từ cơ số \(a\) chính là \(u+v\):

$$
\log_a(xy)=u+v=\log_a x+\log_a y.
$$

Ví dụ:

$$
\log_2 32=\log_2(4\cdot8)=2+3=5.
$$

Quy tắc này cũng cho phép gộp biểu thức theo chiều ngược lại:

$$
\ln3+\ln7=\ln21.
$$

### 2.2. Quy tắc thương

Vẫn với \(x=a^u\), \(y=a^v\), ta có:

$$
\frac xy=a^{u-v}.
$$

Do đó:

$$
\log_a\frac xy=\log_a x-\log_a y.
$$

Ví dụ:

$$
\log_3\frac{81}{9}=\log_3 81-\log_3 9=4-2=2.
$$

Lấy \(x=1\), ta được một hệ quả hữu ích:

$$
\log_a\frac1y=-\log_a y.
$$

Đây là logarit của một nghịch đảo. Nó khác với nghịch đảo của một logarit, tức \(1/\log_a y\).

### 2.3. Quy tắc lũy thừa

Với \(x=a^u\), \(x>0\), \(r\in\mathbb R\):

$$
x^r=(a^u)^r=a^{ur}.
$$

Suy ra:

$$
\log_a(x^r)=ur=r\log_a x.
$$

Số mũ \(r\) có thể là số nguyên, số âm hoặc số vô tỉ; điều kiện \(x>0\) bảo đảm các lũy thừa thực đang dùng đều có nghĩa.

Ví dụ:

$$
\log_2(8^4)=4\log_2 8=12.
$$

$$
\log_9 3=\log_9(9^{1/2})=\frac12.
$$

$$
\ln\frac1{\sqrt{x}}=-\frac12\ln x\qquad(x>0).
$$

### 2.4. Biến đổi một biểu thức gồm nhiều phép toán

Cho \(x,y,z>0\). Khai triển:

$$
\log_2\left(\frac{x^3\sqrt y}{z^2}\right)
=3\log_2 x+\frac12\log_2 y-2\log_2 z.
$$

Ta xử lý cấu trúc ngoài cùng trước: thương, rồi tích, rồi lũy thừa.

Chiều ngược lại, với \(p,q>0\):

$$
2\ln p-\frac13\ln q
=\ln(p^2)-\ln(q^{1/3})
=\ln\left(\frac{p^2}{q^{1/3}}\right).
$$

Cả khai triển lẫn gộp đều hữu ích. Khai triển giúp phân tích từng thành phần; gộp giúp giải phương trình hoặc nhận ra cấu trúc của một biểu thức.

## 3. Công thức đổi cơ số

Giả sử \(a,c>0\), \(a\ne1\), \(c\ne1\), \(x>0\). Khi đó:

$$
\boxed{\log_a x=\frac{\log_c x}{\log_c a}}
$$

Có thể nhớ bằng câu: **logarit của đối số chia cho logarit của cơ số cũ**, cả hai cùng được tính theo cơ số mới.

Mẫu số khác 0 vì \(\log_c a=0\) chỉ khi \(a=1\), mà trường hợp đó đã bị loại.

### 3.1. Chứng minh

Đặt \(t=\log_a x\). Theo định nghĩa, \(x=a^t\). Lấy logarit cơ số \(c\) hai vế:

$$
\log_c x=\log_c(a^t)=t\log_c a.
$$

Chia hai vế cho \(\log_c a\), ta có:

$$
t=\frac{\log_c x}{\log_c a}.
$$

Công thức được suy ra từ định nghĩa và quy tắc lũy thừa; nó không phải một quy tắc riêng cần ghi nhớ mà không hiểu nguồn gốc.

### 3.2. Ví dụ đổi cơ số

**Ví dụ 1 — Cùng đưa về cơ số 2:**

$$
\log_4 8=\frac{\log_2 8}{\log_2 4}=\frac32.
$$

Kiểm tra lại: \(4^{3/2}=(\sqrt4)^3=8\).

**Ví dụ 2 — Cùng đưa về cơ số 3:**

$$
\log_9 27=\frac{\log_3 27}{\log_3 9}=\frac32.
$$

**Ví dụ 3 — Cơ số nhỏ hơn 1:**

$$
\log_{1/2}8
=\frac{\log_2 8}{\log_2(1/2)}
=\frac3{-1}=-3.
$$

**Ví dụ 4 — Dùng logarit tự nhiên:**

$$
\log_2 10=\frac{\ln10}{\ln2}\approx3.321928.
$$

Nếu máy tính hoặc thư viện chỉ cung cấp \(\ln\), công thức cuối đủ để tính logarit theo bất kỳ cơ số hợp lệ nào.

### 3.3. Hai hệ quả đáng nhớ

Với \(a,b>0\), \(a,b\ne1\):

$$
\log_a b=\frac1{\log_b a}.
$$

Bởi vì hai biểu thức lần lượt bằng \(\ln b/\ln a\) và \(\ln a/\ln b\). Ví dụ:

$$
\log_2 8=3,\qquad \log_8 2=\frac13.
$$

Với \(a,b,c>0\), \(a,b\ne1\), ta còn có:

$$
\log_a b\cdot\log_b c=\log_a c.
$$

Thật vậy:

$$
\frac{\ln b}{\ln a}\cdot\frac{\ln c}{\ln b}
=\frac{\ln c}{\ln a}.
$$

Ở công thức này, \(c\) chỉ là đối số nên có thể bằng 1.

## 4. Cơ số quyết định chiều biến thiên

Các quy tắc biến đổi đại số ở trên áp dụng cho cả \(a>1\) và \(0<a<1\). Tuy nhiên, khi so sánh hai giá trị logarit, phải phân biệt hai trường hợp.

| Cơ số | Tính chất trên \((0,+\infty)\) | Quan hệ giữa \(x,y>0\) |
| --- | --- | --- |
| \(a>1\) | Hàm đồng biến | \(\log_a x<\log_a y\iff x<y\) |
| \(0<a<1\) | Hàm nghịch biến | \(\log_a x<\log_a y\iff x>y\) |

Cả hai loại hàm đều một-một. Vì vậy, với cùng một cơ số hợp lệ:

$$
\log_a x=\log_a y\quad\Longleftrightarrow\quad x=y
\qquad(x,y>0).
$$

### Ví dụ về bất đẳng thức

Giải:

$$
\log_{1/2}(x-1)<-2.
$$

Trước hết, \(x-1>0\), tức \(x>1\). Vì:

$$
-2=\log_{1/2}4,
$$

và cơ số \(1/2\) tạo ra hàm nghịch biến, bất đẳng thức tương đương:

$$
x-1>4.
$$

Kết hợp điều kiện, nghiệm là \(x>5\).

Nếu giữ nguyên chiều và viết \(x-1<4\), ta sẽ nhận sai toàn bộ tập nghiệm. Có thể tự kiểm tra bằng \(x=9\): \(\log_{1/2}8=-3<-2\), nên 9 phải thuộc tập nghiệm.

## 5. Giải phương trình bằng quy tắc logarit

Một quy trình hữu ích gồm bốn bước:

1. Ghi điều kiện xác định của tất cả logarit trong phương trình ban đầu.
2. Đưa các logarit về cùng cơ số khi cần.
3. Gộp, tách hoặc đặt ẩn phụ để giải.
4. Đối chiếu nghiệm tìm được với điều kiện ban đầu.

### 5.1. Gộp logarit và loại nghiệm ngoài miền xác định

Giải:

$$
\log_2(x-1)+\log_2(x+1)=3.
$$

Điều kiện:

$$
x-1>0,\qquad x+1>0
\quad\Longleftrightarrow\quad x>1.
$$

Trong miền này, quy tắc tích cho:

$$
\log_2\big((x-1)(x+1)\big)=3.
$$

Dùng định nghĩa:

$$
x^2-1=2^3=8
\quad\Longleftrightarrow\quad x^2=9.
$$

Phương trình đại số có hai nghiệm \(x=3\) và \(x=-3\). Chỉ \(x=3\) thỏa điều kiện \(x>1\).

Điểm cần lưu ý: ở \(x=-3\), tích \((x-1)(x+1)\) vẫn dương, nhưng cả hai logarit ban đầu đều không xác định. Gộp các logarit rồi quên điều kiện sẽ làm mất thông tin về bài toán gốc.

### 5.2. Đổi cơ số trước khi đặt ẩn phụ

Giải:

$$
\log_2 x+\log_4 x=6.
$$

Điều kiện: \(x>0\). Đổi cơ số:

$$
\log_4 x=\frac{\log_2 x}{\log_2 4}=\frac12\log_2 x.
$$

Đặt \(t=\log_2 x\), ta có:

$$
t+\frac12t=6
\quad\Longleftrightarrow\quad t=4.
$$

Suy ra \(x=2^4=16\). Kiểm tra trực tiếp: \(\log_2 16+\log_4 16=4+2=6\).

## 6. Các lỗi biến đổi cần nhận ra

### 6.1. Logarit không phân phối qua phép cộng

Nói chung:

$$
\log_a(x+y)\ne\log_a x+\log_a y.
$$

Chẳng hạn:

$$
\log_2(4+4)=3,
\qquad
\log_2 4+\log_2 4=4.
$$

Quy tắc đúng áp dụng cho **tích**, không phải tổng.

Tương tự, không có quy tắc chung \(\log_a(x-y)=\log_a x-\log_a y\). Hiệu hai logarit tương ứng với một thương.

### 6.2. Thương của hai logarit khác logarit của một thương

Với \(x,y>0\), \(y\ne1\):

$$
\frac{\log_a x}{\log_a y}=\log_y x.
$$

Trong khi đó:

$$
\log_a\frac xy=\log_a x-\log_a y.
$$

Ví dụ, chọn \(a=2\), \(x=16\), \(y=4\):

$$
\frac{\log_2 16}{\log_2 4}=2,
\qquad
\log_2\frac{16}{4}=2.
$$

Hai giá trị tình cờ trùng nhau ở bộ số này, nên một ví dụ riêng lẻ không chứng minh được đồng nhất thức. Đổi thành \(x=8\), \(y=4\), ta thấy:

$$
\frac{\log_2 8}{\log_2 4}=\frac32,
\qquad
\log_2\frac84=1.
$$

### 6.3. Không đảo nhầm tử và mẫu khi đổi cơ số

Đúng là:

$$
\log_a x=\frac{\ln x}{\ln a}.
$$

Biểu thức \(\ln a/\ln x\), nếu xác định, bằng \(\log_x a\). Chẳng hạn, \(\log_2 8=3\), còn \(\ln2/\ln8=1/3\).

### 6.4. Quy tắc lũy thừa cần bảo toàn miền xác định

Biểu thức \(\log_a(x^2)\) xác định với mọi \(x\ne0\), kể cả \(x<0\). Nhưng \(2\log_a x\) chỉ xác định khi \(x>0\).

Đẳng thức bao phủ toàn bộ miền \(x\ne0\) là:

$$
\log_a(x^2)=2\log_a|x|.
$$

Ví dụ, \(\log_2((-4)^2)=4\), còn \(2\log_2(-4)\) không xác định trong tập số thực.

Cũng vậy, \(\log_a(xy)\) có thể xác định khi \(x,y\) đều âm, nhưng không thể tách thành \(\log_a x+\log_a y\) trong tập số thực. Quy tắc tích ở dạng đã học yêu cầu từng thừa số đều dương.

### 6.5. Phân biệt bình phương logarit và logarit của bình phương

Theo quy ước ký hiệu thông dụng:

$$
\log_a^2 x=(\log_a x)^2.
$$

Nó khác với:

$$
\log_a(x^2)=2\log_a x\qquad(x>0).
$$

Ví dụ tại \(a=2\), \(x=8\), hai giá trị lần lượt là \(9\) và \(6\). Khi viết mã hoặc trình bày công thức dễ gây nhầm lẫn, hãy thêm ngoặc rõ ràng.

## 7. Logarit trong đếm số bước thuật toán

### 7.1. Tăng gấp đôi đến khi đạt \(n\)

Xét mã giả với đầu vào nguyên \(n\ge1\), giả sử số nguyên đủ lớn để không tràn:

```text
size = 1
steps = 0
while size < n:
    size = 2 * size
    steps = steps + 1
```

Sau \(k\) vòng, \(size=2^k\). Vòng lặp kết thúc tại số nguyên không âm nhỏ nhất \(k\) thỏa:

$$
2^k\ge n.
$$

Vì cơ số 2 lớn hơn 1:

$$
k\ge\log_2 n.
$$

Do đó số vòng lặp chính xác là:

$$
\boxed{\lceil\log_2 n\rceil}.
$$

| \(n\) | Các giá trị `size` từ ban đầu đến khi dừng | Số vòng |
| --- | --- | --- |
| 1 | 1 | 0 |
| 8 | 1, 2, 4, 8 | 3 |
| 10 | 1, 2, 4, 8, 16 | 4 |
| 16 | 1, 2, 4, 8, 16 | 4 |

Nếu mỗi vòng nhân với một số nguyên cố định \(b>1\), cùng lập luận cho kết quả \(\lceil\log_b n\rceil\).

Phép làm tròn phụ thuộc điều kiện dừng. Với điều kiện `size <= n`, vòng lặp còn chạy khi `size` bằng \(n\); không thể giữ nguyên công thức đếm của vòng lặp trên.

### 7.2. Chia đôi và số mức xử lý

Giả sử \(n=2^k\). Một quá trình giảm kích thước từ \(n\) xuống \(n/2\), \(n/4\), …, 1 cần đúng \(k=\log_2 n\) lần chia.

Ví dụ, với truy hồi:

$$
T(n)=T(n/2)+c,\qquad T(1)=d,
$$

trên các đầu vào là lũy thừa của 2, khai triển được:

$$
T(n)=T(1)+c\log_2 n=d+c\log_2 n.
$$

Đây là nguồn gốc của chi phí logarit trong những quá trình mỗi mức chỉ tiếp tục trên một bài toán con có kích thước bằng một nửa và làm lượng công việc hằng số tại mức đó.

Nếu mỗi mức tạo ra nhiều nhánh cần xử lý, chỉ đếm chiều sâu logarit chưa đủ để kết luận tổng chi phí là logarit. Cần đếm cả số nhánh và công việc trên các nhánh.

### 7.3. Số bit của một số nguyên dương

Một số nguyên dương \(n\) cần đúng \(k\) bit trong biểu diễn nhị phân không có các số 0 ở đầu khi:

$$
2^{k-1}\le n<2^k.
$$

Lấy logarit cơ số 2:

$$
k-1\le\log_2 n<k.
$$

Vậy:

$$
\boxed{k=\lfloor\log_2 n\rfloor+1}.
$$

Ví dụ, \(n=8\) được viết là `1000`, cần 4 bit, trong khi \(\log_2 8=3\). Số mũ và số chữ số là hai đại lượng liên quan nhưng không bằng nhau.

Công thức tổng quát cho số chữ số trong cơ số nguyên \(b\ge2\) là:

$$
\lfloor\log_b n\rfloor+1\qquad(n\ge1).
$$

Số 0 cần được xử lý riêng theo quy ước biểu diễn; không thể thế \(n=0\) vào công thức logarit này.

## 8. Đổi cơ số trong phân tích tăng trưởng

Với hai cơ số **cố định** \(a,b>1\):

$$
\log_a n=\frac1{\log_b a}\log_b n.
$$

Hệ số \(1/\log_b a\) là một hằng số dương không phụ thuộc \(n\). Vì vậy:

$$
\log_a n=\Theta(\log_b n).
$$

Ký hiệu \(\Theta\) ở đây nói rằng hai hàm có cùng bậc tăng trưởng: khi \(n\) đủ lớn, mỗi hàm bị chặn trên và chặn dưới bởi một hằng số dương nhân với hàm còn lại.

Chẳng hạn:

$$
\log_2 n=\frac{\ln n}{\ln2}.
$$

Từ đó, một chi phí \(\Theta(\log_2 n)\) cũng có thể viết \(\Theta(\ln n)\). Nhưng khi cần số vòng lặp chính xác, \(\log_2 n\) và \(\ln n\) vẫn cho giá trị khác nhau.

### 8.1. Cơ số phải độc lập với đầu vào

Nếu cơ số phụ thuộc \(n\), hệ số đổi cơ số có thể không còn là hằng số. Ví dụ, với \(n>1\):

$$
\log_n n=1,
$$

trong khi \(\log_2 n\) tăng không giới hạn. Vì vậy không được nói rằng mọi thay đổi cơ số đều có thể bỏ qua trong phân tích tiệm cận.

### 8.2. Chú ý vị trí của logarit trong biểu thức

Đổi cơ số vẫn là một đẳng thức đúng, nhưng tác động đến toàn bộ biểu thức phụ thuộc vị trí của nó.

Ví dụ:

$$
2^{\log_2 n}=n,
$$

còn:

$$
2^{\log_4 n}
=2^{\frac12\log_2 n}
=\sqrt n.
$$

Hai hàm \(n\) và \(\sqrt n\) không cùng bậc tăng trưởng. Do đó không được thay cơ số tùy ý bên trong số mũ rồi cho rằng toàn bộ hàm chỉ thay đổi một hệ số hằng.

Tương tự, với \(n>0\):

$$
\log_a(n^2)=2\log_a n,
$$

nhưng:

$$
\log_a(n^n)=n\log_a n.
$$

Ở dòng thứ hai, hệ số \(n\) phụ thuộc đầu vào nên không thể bỏ đi như một hằng số.

## 9. Hai ứng dụng tính toán khác

### 9.1. Tìm số kỳ để một đại lượng vượt ngưỡng

Giả sử một lượng ban đầu \(V_0>0\) tăng đúng 10% sau mỗi kỳ theo một mô hình cố định:

$$
V_k=V_0(1.1)^k.
$$

Để lượng đó ít nhất gấp đôi ban đầu:

$$
V_0(1.1)^k\ge2V_0
\quad\Longleftrightarrow\quad
(1.1)^k\ge2.
$$

Suy ra:

$$
k\ge\log_{1.1}2=\frac{\ln2}{\ln1.1}\approx7.2725.
$$

Nếu \(k\) là số kỳ nguyên, cần ít nhất 8 kỳ. Giá trị 7.2725 mô tả ngưỡng theo biến liên tục; việc làm tròn lên đến từ yêu cầu đếm số kỳ nguyên.

### 9.2. Tính tích qua tổng logarit

Với các số dương \(p_1,p_2,\ldots,p_m\):

$$
\ln\left(\prod_{i=1}^{m}p_i\right)
=\sum_{i=1}^{m}\ln p_i.
$$

Trong tính toán xác suất, một tích của nhiều số rất nhỏ có thể bị làm tròn thành 0 do giới hạn biểu diễn số thực của máy. Nếu chỉ cần so sánh các tích dương, có thể so sánh tổng logarit của chúng vì \(\ln\) là hàm đồng biến.

Ví dụ:

$$
P=(0.01)^{1000}
\quad\Longrightarrow\quad
\ln P=1000\ln(0.01)\approx-4605.17.
$$

Tổng logarit vẫn có thể được biểu diễn ngay cả khi tích trực tiếp nhỏ hơn phạm vi số thực đang dùng. Nếu cuối cùng lấy hàm mũ để khôi phục tích, kết quả vẫn có thể quá nhỏ để biểu diễn.

Điều kiện \(p_i>0\) vẫn cần thiết. Giá trị \(p_i=0\) phải được xử lý riêng; \(\ln0\) không phải một số thực.

## 10. Cẩn thận khi chuyển công thức sang chương trình

Một hàm tính logarit theo cơ số bất kỳ có thể viết bằng mã giả:

```text
function logBase(x, base):
    require x and base are finite real numbers
    require x > 0
    require base > 0 and base != 1
    return ln(x) / ln(base)
```

Tuy nhiên, công thức đại số chính xác không có nghĩa mọi phép tính bằng số thực hữu hạn đều chính xác tuyệt đối.

- Khi cơ số rất gần 1, \(\ln(base)\) gần 0, nên sai số đầu vào và sai số tính toán có thể bị khuếch đại.
- Khi kết quả toán học nằm đúng tại một số nguyên, kết quả máy có thể lệch rất nhỏ về một phía. Áp dụng ngay `floor` hoặc `ceil` có thể tạo ra lỗi đếm một đơn vị.
- Nếu cần số bit hoặc kiểm tra lũy thừa của 2 cho số nguyên, các thao tác số nguyên hoặc bit phù hợp thường cho kết quả chính xác hơn việc tính logarit dấu phẩy động rồi làm tròn.
- Vòng lặp nhân đôi trên kiểu số nguyên có giới hạn cần xét khả năng tràn trước phép nhân.

Điểm phân biệt là: logarit cung cấp mô hình toán học và công thức; cách triển khai còn phải tôn trọng miền giá trị, kiểu dữ liệu và quy tắc làm tròn của chương trình.

## 11. Bài tập tự kiểm tra

### Bài 1 — Điều kiện xác định

Tìm miền xác định trong tập số thực của:

$$
f(x)=\log_2(x-3)+\log_{1/3}(7-x).
$$

### Bài 2 — Khai triển

Với \(x,y,z>0\), khai triển:

$$
\ln\left(\frac{x^2y^{1/3}}{z^5}\right).
$$

### Bài 3 — Đổi cơ số

Tính chính xác:

$$
\log_8 4,\qquad \log_{1/3}27,\qquad
\log_2 3\cdot\log_3 16.
$$

### Bài 4 — Phương trình

Giải:

$$
\log_3(x-2)+\log_3(x+2)=2.
$$

### Bài 5 — Chiều bất đẳng thức

Giải:

$$
\log_{1/2}(x+2)\ge-1.
$$

### Bài 6 — Đếm vòng lặp

Một biến bắt đầu bằng 1 và được nhân với 3 sau mỗi vòng. Vòng lặp chạy khi biến nhỏ hơn \(n\), với \(n\ge1\) là số nguyên. Hãy tìm công thức số vòng và tính khi \(n=28\).

### Bài 7 — Đánh giá lập luận

Một người nói: “Vì các cơ số logarit chỉ khác nhau một hằng số, nên \(2^{\log_2 n}\) và \(2^{\log_8 n}\) có cùng bậc tăng trưởng”. Lập luận sai ở đâu?

### Gợi ý và đáp án

**Bài 1.** Hai đối số phải dương:

$$
x-3>0,\qquad7-x>0.
$$

Miền xác định là \(3<x<7\). Cơ số \(1/3\) hợp lệ vì dương và khác 1.

**Bài 2.** Áp dụng quy tắc thương, tích và lũy thừa:

$$
2\ln x+\frac13\ln y-5\ln z.
$$

**Bài 3.** Đưa về các cơ số quen thuộc:

$$
\log_8 4=\frac{\log_2 4}{\log_2 8}=\frac23,
$$

$$
\log_{1/3}27=\frac{\log_3 27}{\log_3(1/3)}=-3,
$$

$$
\log_2 3\cdot\log_3 16=\log_2 16=4.
$$

**Bài 4.** Điều kiện \(x>2\). Gộp lại:

$$
\log_3(x^2-4)=2
\quad\Longrightarrow\quad
x^2-4=9.
$$

Hai nghiệm đại số là \(\pm\sqrt{13}\); chỉ \(x=\sqrt{13}\) thỏa điều kiện.

**Bài 5.** Điều kiện \(x>-2\). Vì \(-1=\log_{1/2}2\) và hàm nghịch biến:

$$
x+2\le2.
$$

Kết hợp lại, tập nghiệm là \(-2<x\le0\).

**Bài 6.** Sau \(k\) vòng, giá trị biến là \(3^k\). Số vòng nhỏ nhất để \(3^k\ge n\) là \(\lceil\log_3 n\rceil\). Với \(n=28\), ta có \(3^3=27<28\le81=3^4\), nên chạy 4 vòng.

**Bài 7.** Hệ số hằng nằm trong số mũ không trở thành một hệ số nhân hằng của toàn bộ hàm:

$$
2^{\log_8 n}
=2^{\frac13\log_2 n}
=n^{1/3},
$$

còn \(2^{\log_2 n}=n\). Tỉ số \(n/n^{1/3}=n^{2/3}\) tăng không giới hạn, nên hai hàm không cùng bậc \(\Theta\).

## 12. Những ý chính cần nhớ

- \(\log_a x\) trả lời câu hỏi “phải nâng \(a\) lên số mũ nào để được \(x\)?”; điều kiện là \(a>0\), \(a\ne1\), \(x>0\).
- Quy tắc tích, thương và lũy thừa lần lượt chuyển nhân thành cộng, chia thành trừ và số mũ thành hệ số. Chúng không cho phép tách logarit của một tổng.
- Đổi cơ số theo \(\log_a x=\ln x/\ln a\). Đối số nằm ở tử, cơ số cũ nằm ở mẫu.
- Giải phương trình cần giữ miền xác định; giải bất đẳng thức cần xét cơ số lớn hơn hay nhỏ hơn 1.
- Logarit với các cơ số cố định lớn hơn 1 có cùng bậc tăng trưởng, nhưng việc đếm chính xác và các biểu thức đặt logarit trong số mũ vẫn đòi hỏi giữ đúng cơ số và hệ số.