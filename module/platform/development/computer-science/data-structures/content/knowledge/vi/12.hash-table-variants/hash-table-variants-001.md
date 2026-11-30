# Băm phổ dụng và lựa chọn ngẫu nhiên từ một họ hàm băm

## 1. Đặt vấn đề: nếu khóa luôn đụng nhau thì sao?

Một bảng băm có 8 bucket và dùng quy tắc đơn giản **h(x) = x mod 8** để lưu mã khách hàng là số nguyên. Các khóa 8, 16, 24, 32, 40 đều đi vào bucket 0. Nếu có rất nhiều khóa cùng dạng này, một bảng băm cài bằng **separate chaining** có thể phải duyệt một chuỗi dài ở bucket đó. Dù việc so sánh khóa và tính toán chỉ số bucket vẫn đúng, lợi thế tra cứu nhanh của bảng băm bị giảm đáng kể.

Một câu hỏi tự nhiên xuất hiện: **Có thể thiết kế cách chọn hàm băm để một tập khóa cố định khó đồng loạt va chạm hay không?** Thay vì sử dụng một hàm băm xác định cho mọi lần khởi tạo bảng, ta chuẩn bị **một họ hàm băm** và **chọn ngẫu nhiên một thành viên khi tạo bảng**. Cách tiếp cận này được gọi là **băm phổ dụng (universal hashing)**.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta học các cấu trúc như mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; tập trung vào **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ** để chọn cấu trúc phù hợp. Bài thuộc chương **Biến thể bảng băm**, nghiên cứu một kỹ thuật giúp phân tích xác suất va chạm của bảng băm bằng cách ngẫu nhiên hóa **việc chọn hàm**, chứ không phải ngẫu nhiên hóa định danh của mỗi khóa.

Sau bài này, bạn có thể:

1. Phát biểu đúng định nghĩa họ hàm băm phổ dụng và chỉ rõ **nguồn ngẫu nhiên** nằm ở đâu.
2. Phân biệt va chạm thông thường, va chạm bị gây ra bởi khóa có cấu trúc, và lỗi nhất quán **equality/hash**.
3. Giải thích họ hàm tuyến tính theo số nguyên tố và tính toán ví dụ cụ thể.
4. Sử dụng tính phổ dụng để suy ra chi phí tra cứu **kỳ vọng O(1 + α)** với separate chaining dưới giả định rõ ràng.
5. Phân biệt **universal hashing**, **pairwise independence** và hàm băm mật mã.
6. Cài đặt bộ chọn hàm băm, bảng băm minh họa và kiểm thử thực nghiệm có kiểm soát.
7. Biết khi nào kỹ thuật có ích và khi nào không nên tự xây bảng băm thay thư viện chuẩn.

## 2. Ba tầng khái niệm: khóa, hash và bucket

Đặt **U** là miền khóa hợp lệ, **m** là số bucket đang dùng, **n** là số khóa được lưu. Một hàm băm về bucket có dạng:

\[
h: U\longrightarrow \{0,1,\ldots,m-1\}.
\]

Nếu hai khóa **x và y khác nhau** nhưng **h(x) = h(y)**, chúng bị **va chạm (collision)** đối với hàm h. Do miền khóa có thể lớn hơn nhiều số bucket, va chạm là điều bình thường, không nhất thiết do lập trình sai.

| Khái niệm | Ý nghĩa | Cần bảo đảm gì? |
| --- | --- | --- |
| **Khóa logic** | Định danh mà ứng dụng dùng làm key | Equality nhất quán, khóa không đổi khi ở trong bảng |
| **Hàm băm** | Ánh xạ khóa sang giá trị/hash hoặc bucket | Hai khóa bằng nhau phải có cùng kết quả băm tương ứng |
| **Chính sách va chạm** | Chaining, open addressing hoặc cách khác | Hai khóa khác nhau vẫn được lưu và tra cứu chính xác |
| **Họ hàm băm** | Tập nhiều hàm băm ứng viên | Có thể chứng minh xác suất đụng nhau khi chọn ngẫu nhiên |

Đừng nhầm hai điều:

- **Tính đúng đắn:** Nếu equality xem hai khóa bằng nhau thì bảng phải xử lý chúng như một khóa, kể cả khi dùng hashing có ngẫu nhiên.
- **Hiệu năng:** Nếu quá nhiều khóa khác nhau rơi vào cùng vùng ứng viên, tra cứu có thể tốn nhiều phép so sánh.

Universal hashing là một công cụ chủ yếu để **phân tích và cải thiện tính phân phối theo xác suất**; nó **không thay thế phép so sánh bằng nhau**, không tự sửa khóa mutable và không xóa nhu cầu xử lý collision.

## 3. Vì sao một hàm băm cố định có thể gặp đầu vào bất lợi?

Giả sử m = 8 và chọn hàm **h(x) = x mod 8**. Nếu tập khóa là:

~~~text
{1, 2, 3, 4, 5, 6}
~~~

thì các khóa phân bố trên nhiều bucket. Nhưng với tập:

~~~text
{8, 16, 24, 32, 40, 48}
~~~

mọi khóa đều va chạm ở bucket 0.

Điều này **không chứng minh hàm mod luôn kém**: khi khóa được phân phối gần đều, nó có thể dùng tốt trong một mô hình giản lược. Vấn đề là **một quy tắc cố định có thể tương tác xấu với cấu trúc của tập khóa**. Nếu người gửi đầu vào biết quy tắc, họ có thể cố tình chọn khóa khiến bảng băm quá tải.

Khi nói đến bảo đảm kỳ vọng, cần nêu rõ đầu vào ngẫu nhiên hay thuật toán ngẫu nhiên:

- **Phân tích dựa trên đầu vào ngẫu nhiên:** giả định khóa được sinh theo phân phối nào đó. Nếu dữ liệu thực tế không tuân giả định, kết luận có thể không còn đúng.
- **Phân tích bằng universal hashing:** giữ một tập khóa **cố định**, sau đó **chọn ngẫu nhiên một hàm** từ một họ thỏa tính chất xác suất va chạm. Kỳ vọng được lấy theo lựa chọn hàm, không cần coi các khóa là ngẫu nhiên.

Đây là ưu điểm quan trọng của băm phổ dụng: cách kiểm soát va chạm không chỉ dựa vào hy vọng dữ liệu sản xuất phân bố ngẫu nhiên.

## 4. Định nghĩa chính thức của một họ hàm băm phổ dụng

Cho miền khóa U và tập bucket B có m phần tử. Một **họ hàm băm** \(\mathcal{H}\) gồm các ánh xạ \(h:U\to B\). Ta chọn h **đều ngẫu nhiên** từ họ này khi tạo bảng.

Một họ được gọi là **phổ dụng (universal)** nếu với **mọi cặp khóa phân biệt** \(x\ne y\):

\[
\boxed{
\Pr_{h\sim\mathcal{H}}\big[h(x)=h(y)\big]
\le \frac{1}{m}.
}
\]

### 4.1. Đọc định nghĩa bằng lời

**Với bất kỳ hai khóa khác nhau được xác định trước, xác suất chúng đụng nhau khi ta chọn ngẫu nhiên một hàm từ họ không vượt quá 1/m.**

Ba điểm cần nhấn mạnh:

1. **Mọi cặp x khác y:** không chỉ kiểm tra vài cặp dễ; tính chất cần đúng cho toàn bộ miền khóa đã công bố.
2. **Xác suất theo hàm h:** ta chọn hàm ngẫu nhiên, không giả định x hoặc y là biến ngẫu nhiên.
3. **Giới hạn trên 1/m:** một cặp có thể ít đụng nhau hơn, thậm chí xác suất 0; định nghĩa không đòi xác suất bằng đúng 1/m.

Ví dụ với m = 10, họ phổ dụng phải làm cho bất kỳ cặp khóa phân biệt **cố định trước khi chọn h** có xác suất collision **không quá 10%**.

### 4.2. Những điều định nghĩa không hứa

Universal hashing **không** có nghĩa:

- Không bao giờ có collision.
- Chọn một hàm xong thì mọi tập khóa đều phân bố đẹp.
- Mỗi lần tra cứu được phép tạo ngẫu nhiên một kết quả băm mới.
- Hash trả cùng giá trị chứng minh hai khóa bằng nhau.
- Bất kỳ đối thủ nào nhìn được hàm băm rồi chọn khóa cũng bị giới hạn như tập khóa cố định.
- Mọi thao tác riêng lẻ đều có **thời gian xấu nhất O(1)**.

Tính chất \(1/m\) là một **bảo đảm xác suất trên việc chọn hàm**. Một hàm cụ thể được chọn ngẫu nhiên vẫn có thể không may tạo nhiều collision đối với một tập khóa nhất định.

## 5. Thứ tự lượng từ: chọn hàm lúc nào?

Hãy phân biệt hai thí nghiệm:

**Thí nghiệm A — Đầu vào cố định trước:** người thiết kế kiểm tra một tập khóa S không phụ thuộc vào lựa chọn h. Sau đó bảng chọn h ngẫu nhiên từ họ phổ dụng. Ta phân tích kỳ vọng chi phí theo h. Đây là bối cảnh điển hình của bảo đảm universal hashing.

**Thí nghiệm B — Đối thủ thấy h rồi chọn khóa:** bảng đã công bố đầy đủ tham số h; đối thủ có thể tính toán rồi chọn những khóa cụ thể đụng nhau. Bảo đảm dành cho cặp cố định **không tự động chuyển** thành bảo đảm khi cặp được lựa chọn thích nghi sau khi biết h.

~~~text
Trường hợp A:
    Chọn tập khóa S
          |
          v
    Chọn ngẫu nhiên h
          |
          v
    Xây bảng, phân tích kỳ vọng theo h

Trường hợp B:
    Chọn ngẫu nhiên h
          |
          v
    Đối thủ quan sát h
          |
          v
    Chọn S phụ thuộc h  <-- cần phân tích khác
~~~

### 5.1. Một hàm cho cả vòng đời của bảng

Sau khi chọn các tham số của h, bảng phải dùng **cùng hàm đó** cho:

- Chèn khóa.
- Tìm khóa.
- Xóa khóa.
- Kiểm tra trùng khóa.
- Tái phân bố khi đổi số bucket, theo chính sách rehash rõ ràng.

Nếu chèn bằng h1 nhưng lần tìm lại dùng h2 mà không di chuyển các mục, tra cứu có thể sai. Vì vậy, **lựa chọn ngẫu nhiên lúc khởi tạo** không đồng nghĩa với **rút thăm lại mỗi khi tính hash**.

Một bộ khởi tạo có seed tạo ra tham số h; tham số này là **trạng thái của container**, không phải trạng thái tạm của từng thao tác.

## 6. Xây họ phổ dụng bằng số nguyên tố và phép biến đổi tuyến tính

Xét miền khóa:

\[
U=\{0,1,\ldots,p-1\},
\]

với **p là số nguyên tố**, và số bucket **m thỏa \(1\le m\le p\)**. Chọn ngẫu nhiên độc lập hai tham số:

\[
a\in\{1,\ldots,p-1\},\qquad
b\in\{0,\ldots,p-1\}.
\]

Hàm ứng với cặp tham số (a,b) là:

\[
\boxed{
h_{a,b}(x)=\big((ax+b)\bmod p\big)\bmod m.
}
\]

Ở đây:

- **a không được bằng 0**, để phép biến đổi \(ax+b\bmod p\) là một hoán vị trên trường \(\mathbb{F}_p\).
- **b** có thể bằng 0; cả a và b phải được chọn đều ngẫu nhiên từ miền của chúng.
- **p nguyên tố** cho phép phép chia modulo p theo nghĩa phần tử khác 0 có nghịch đảo nhân.
- **x nằm trong 0 đến p−1**. Nếu nhận khóa nguyên bất kỳ rồi tự động lấy x mod p, hai khóa phân biệt nhưng cùng phần dư modulo p sẽ có cùng hash với **xác suất 1**: không còn bảo đảm universal trên miền khóa rộng hơn đã khai báo.
- **m** là số bucket cuối cùng, không nhất thiết là số nguyên tố.

### 6.1. Ví dụ tính tay

Chọn \(p=11\), \(m=5\), \(a=3\), \(b=2\):

\[
h(x)=((3x+2)\bmod 11)\bmod 5.
\]

| Khóa x | 3x + 2 | Sau mod 11 | Bucket sau mod 5 |
| ---: | ---: | ---: | ---: |
| 1 | 5 | 5 | 0 |
| 2 | 8 | 8 | 3 |
| 3 | 11 | 0 | 0 |
| 4 | 14 | 3 | 3 |
| 5 | 17 | 6 | 1 |
| 6 | 20 | 9 | 4 |

Với **tham số cụ thể** này, 1 và 3 đụng bucket 0; 2 và 4 đụng bucket 3. Không có gì mâu thuẫn với universal hashing, vì định nghĩa nói về **xác suất khi chọn (a,b)**, không hứa một hàm đã chọn luôn tránh collision.

Nếu thử một cặp tham số khác như a = 4, b = 1, vị trí các khóa lại đổi. Điểm mạnh nằm ở việc chọn ngẫu nhiên **cả một họ**, thay vì phụ thuộc mãi vào một quy tắc cố định.

## 7. Vì sao họ tuyến tính này có bảo đảm va chạm?

Ta phác thảo lập luận để hiểu bản chất, không chỉ nhớ công thức.

Với hai khóa phân biệt \(x\ne y\) trong \(\mathbb{F}_p\), đặt:

\[
u=(ax+b)\bmod p,\qquad
v=(ay+b)\bmod p.
\]

Vì x khác y và p nguyên tố, y−x có nghịch đảo modulo p. Với **bất kỳ cặp u,v phân biệt**, ta giải duy nhất:

\[
a\equiv(v-u)(y-x)^{-1}\pmod p,
\qquad
b\equiv u-ax\pmod p.
\]

Khi u khác v, a phải khác 0, nên nghiệm thuộc đúng miền chọn tham số. Do đó, nếu a và b được lấy đều ngẫu nhiên, **cặp (u,v) phân bố đều trên các cặp có thứ tự gồm hai phần tử khác nhau** của \(\{0,\ldots,p-1\}\).

Sau phép mod m, u và v đụng nhau khi **cùng lớp phần dư modulo m**. Mỗi lớp phần dư chứa nhiều nhất:

\[
\left\lceil\frac{p}{m}\right\rceil
\]

giá trị trong 0 đến p−1. Với u cố định, có nhiều nhất **ceil(p/m)−1** giá trị v khác u cùng lớp. Vì v đều trên p−1 lựa chọn khác u:

\[
\Pr[h(x)=h(y)]
\le
\frac{\lceil p/m\rceil-1}{p-1}
\le \frac{1}{m}.
\]

**Như vậy họ này phổ dụng** trên miền khóa đã nêu.

### 7.1. Minh họa xác suất bằng số nhỏ

Với **p = 11** và **m = 5**, các lớp phần dư modulo 5 trong tập 0 đến 10 có kích thước **3, 2, 2, 2, 2**. Số cặp có thứ tự \((u,v)\) với u khác v nhưng cùng lớp là:

\[
3\cdot2+4\cdot(2\cdot1)=14.
\]

Tổng số cặp có thứ tự hai phần tử khác nhau là \(11\cdot10=110\). Do đó, với bất kỳ hai khóa x khác y cố định:

\[
\Pr[h(x)=h(y)]=\frac{14}{110}
=\frac{7}{55}\approx 0{,}1273
<\frac{1}{5}.
\]

Ta có thể kiểm lại bằng cách liệt kê toàn bộ 10 × 11 = 110 cặp tham số (a,b). Đây là ví dụ đặc biệt để thấy cách chứng minh áp dụng trực tiếp cho một miền nhỏ.

## 8. Python: chọn một thành viên của họ khi tạo bảng

Mã sau hiện thực đúng công thức họ hàm ở mục 6. Hàm **secrets.randbelow** cung cấp cách lấy tham số đều ngẫu nhiên trên miền nguyên được chỉ định. Việc dùng nguồn ngẫu nhiên này không có nghĩa cả thiết kế bảng băm đã trở thành một hệ thống mật mã.

~~~python
from secrets import randbelow


class ModularUniversalHash:
    """Họ h(x) = ((a*x+b) mod p) mod m.

    Tiền điều kiện: p là số nguyên tố, khóa thuộc [0, p).
    Lớp không kiểm tra tính nguyên tố của p.
    """

    def __init__(self, p: int, m: int, a=None, b=None):
        if type(p) is not int or p < 2:
            raise ValueError("p phải là số nguyên tố >= 2")
        if type(m) is not int or not 1 <= m <= p:
            raise ValueError("số bucket phải thuộc [1, p]")
        if (a is None) != (b is None):
            raise ValueError("phải truyền cả a,b hoặc không truyền")

        if a is None:
            a = 1 + randbelow(p - 1)  # Đều trên 1..p-1.
            b = randbelow(p)          # Đều trên 0..p-1.
        if (type(a) is not int or type(b) is not int
                or not 1 <= a < p or not 0 <= b < p):
            raise ValueError("tham số a hoặc b không hợp lệ")

        self.p = p
        self.m = m
        self.a = a
        self.b = b

    def __call__(self, key: int) -> int:
        if type(key) is not int or not 0 <= key < self.p:
            raise ValueError("khóa phải là số nguyên trong [0, p)")
        return ((self.a * key + self.b) % self.p) % self.m


# Chỉ định a,b để minh họa kết quả tái lập được.
toy = ModularUniversalHash(p=11, m=5, a=3, b=2)
assert [toy(x) for x in range(1, 7)] == [0, 3, 0, 3, 1, 4]

# Khi không truyền a,b, đối tượng rút tham số một lần.
selected = ModularUniversalHash(p=101, m=8)
first = selected(17)
assert selected(17) == first   # Cùng instance: cùng hash.
assert 0 <= first < 8
~~~

### 8.1. Vì sao kiểm tra miền khóa là bắt buộc?

Nếu p = 11 mà ta nhận cả khóa x = 1 và x = 12, thì:

\[
(a\cdot1+b)\bmod11
=
(a\cdot12+b)\bmod11
\]

với **mọi** a,b. Hai khóa phân biệt này có xác suất va chạm bằng **1**, vượt giới hạn 1/m khi m > 1. Lỗi không nằm ở chứng minh họ hàm mà do **đã sử dụng ngoài miền khóa đã chứng minh**.

Trong hệ thống thật có ID lớn, cần chọn miền số nguyên tố phù hợp hoặc dùng một họ hàm được chứng minh cho **toàn bộ kiểu khóa thực tế**, không được chỉ thêm mod p vào bất kỳ input nào rồi gọi là universal trên tập vô hạn.

### 8.2. Lựa chọn ngẫu nhiên khác kết quả ngẫu nhiên cho mỗi key

Với cùng đối tượng **selected**, các tham số a,b là bất biến theo giao diện; gọi lại selected(17) sẽ cho cùng bucket. Một đối tượng **ModularUniversalHash khác** có thể chọn tham số khác và cho bucket khác với khóa 17, nhưng không có nghĩa equality của khóa đã đổi.

Một bảng băm dùng **selected** phải giữ tham chiếu đến đối tượng này, và không tùy tiện thay nó khi chưa tổ chức lại những mục đang lưu.

## 9. Kiểm chứng trên miền nhỏ bằng cách liệt kê toàn bộ họ

Khi p nhỏ, có thể **liệt kê mọi cặp tham số a,b** thay vì đo Monte Carlo. Đoạn mã sau đếm số hàm gây va chạm cho cặp x = 1, y = 3, với p = 11, m = 5.

~~~python
p = 11
m = 5
x, y = 1, 3

collisions = 0
total = 0
for a in range(1, p):
    for b in range(p):
        h = ModularUniversalHash(p, m, a=a, b=b)
        total += 1
        if h(x) == h(y):
            collisions += 1

assert total == 110
assert collisions == 14
assert collisions / total <= 1 / m
~~~

**Tại sao kết quả là 14/110?** Vì với a khác 0 và b tùy ý, cặp giá trị trước phép mod m phân bố đều trên 110 cặp khác nhau của trường \(\mathbb{F}_{11}\); 14 cặp trong số đó có cùng phần dư modulo 5.

Nếu không muốn dùng số thực để so sánh xác suất khi chạy kiểm thử, có thể dùng bất đẳng thức số nguyên:

~~~python
assert collisions * m <= total
~~~

### 9.1. Kiểm mọi cặp khóa trong miền nhỏ

~~~python
def verify_universal_small(p, m):
    family = [
        ModularUniversalHash(p, m, a=a, b=b)
        for a in range(1, p)
        for b in range(p)
    ]
    total = len(family)

    for x in range(p):
        for y in range(x + 1, p):
            count = sum(h(x) == h(y) for h in family)
            assert count * m <= total, (x, y, count, total)
    return True


assert verify_universal_small(11, 5)
~~~

Đây là **kiểm thử đầy đủ trên một trường hữu hạn nhỏ**, không phải chứng minh cho mọi p. Lập luận đại số ở mục 7 mới cho phép tổng quát hóa. Khi p lớn, liệt kê toàn bộ họ tốn O(p²) đối tượng hàm và nhiều phép kiểm tra cặp khóa; trong trường hợp đó nên dựa trên chứng minh và test mẫu/thống kê.

## 10. Từ xác suất va chạm tới số phần tử cùng bucket

Giả sử bảng sử dụng **separate chaining** với m bucket và đang lưu **n khóa phân biệt** trong tập S. Tập này **đã được xác định và không phụ thuộc vào hàm h được rút ngẫu nhiên**. Chọn h đều từ họ phổ dụng.

Với một khóa x trong S, ký hiệu \(I_{x,y}\) là biến chỉ báo:

\[
I_{x,y}=
\begin{cases}
1 & \text{nếu }h(x)=h(y),\\
0 & \text{nếu ngược lại},
\end{cases}
\]

cho từng khóa y khác x. Số khóa **khác x** cùng bucket với x là:

\[
C_x=\sum_{y\in S\setminus\{x\}} I_{x,y}.
\]

Theo tính phổ dụng:

\[
\mathbb{E}[I_{x,y}]
=\Pr[h(x)=h(y)]\le\frac{1}{m}.
\]

Dùng **tính tuyến tính của kỳ vọng**:

\[
\mathbb{E}[C_x]
=\sum_{y\ne x}\mathbb{E}[I_{x,y}]
\le\frac{n-1}{m}.
\]

Đặt **hệ số tải** \(\alpha=n/m\). Khi đó:

\[
\mathbb{E}[C_x]\le \alpha.
\]

**Điểm rất quan trọng:** Lập luận này **không yêu cầu các sự kiện va chạm của nhiều cặp phải độc lập**. Chỉ cần giới hạn xác suất va chạm cho **từng cặp** và dùng tuyến tính kỳ vọng.

### 10.1. Ý nghĩa của kết quả

Trung bình theo hàm được chọn, một khóa x có **không quá khoảng α khóa khác** tranh cùng bucket. Nếu bucket là một danh sách được duyệt tuyến tính và ta không biết vị trí trong bucket, tìm x sẽ cần kiểm tra tối đa khoảng:

\[
\boxed{\mathbb{E}[\text{chi phí tìm thành công}]=O(1+\alpha)}
\]

trong mô hình tính hash, kiểm tra equality và duyệt mỗi ứng viên đều có chi phí O(1).

**Không có nghĩa:** bất kỳ h cụ thể nào được chọn đều có đúng α collision hoặc mọi tìm kiếm đều xét tối đa α ứng viên.

### 10.2. Tìm không thành công

Với một khóa truy vấn q **không thuộc S**, được xác định trước và không phụ thuộc vào lựa chọn h, số mục trong bucket của q là:

\[
C_q=\sum_{y\in S} [h(q)=h(y)].
\]

Vì tất cả y khác q:

\[
\mathbb{E}[C_q]\le\frac{n}{m}=\alpha.
\]

Do đó tra cứu không thành công có kỳ vọng **O(1 + α)**, tính cả thời gian băm/truy cập bucket ban đầu.

Nếu q được chọn **sau khi quan sát** h hoặc phụ thuộc vào những lần trả lời trước theo một cơ chế thích nghi, cần phân tích khác; không được tự động tái sử dụng bất đẳng thức cho cặp khóa cố định.

## 11. Vì sao hệ số tải cần được kiểm soát?

Nếu m cố định nhưng n tăng liên tục, thì:

\[
\alpha=\frac{n}{m}
\]

cũng tăng. Bảo đảm \(O(1+\alpha)\) không còn tương đương O(1) theo n khi \(\alpha\) không bị chặn.

| n | m | α = n/m | Nhận xét |
| ---: | ---: | ---: | --- |
| 100 | 128 | 0,78125 | Ít hơn một khóa trên mỗi bucket, theo trung bình |
| 1000 | 128 | 7,8125 | Nhiều ứng viên hơn nếu không tăng bảng |
| 1000 | 2048 | 0,48828125 | Tốn thêm bucket nhưng giảm số ứng viên kỳ vọng |

Một chiến lược thông dụng là tăng số bucket khi \(\alpha\) vượt một ngưỡng đã chọn. Nếu m được giữ tỷ lệ với n, \(\alpha=O(1)\) và mỗi tra cứu đạt:

\[
\mathbb{E}[T_{\text{lookup}}]=O(1).
\]

**Kết quả này vẫn là kỳ vọng**, không phải thời gian xấu nhất cho từng phép tra cứu. Một lần mở rộng/rehash có thể phải đọc và phân phối lại nhiều mục, mất O(n) công việc.

### 11.1. Chọn lại họ khi thay số bucket

Trong xây dựng ở mục 6, m là tham số của hàm băm. Khi m đổi thành m mới, công thức bucket cũng đổi. Có thể:

1. Giữ a,b, thay m theo chính sách và **phân phối lại tất cả mục**; hoặc
2. Chọn một cặp a,b mới và m mới, rồi **phân phối lại tất cả mục**.

Nếu chọn lại hàm ngẫu nhiên, các mục đang lưu phải được đặt vào bucket theo **h mới** trước khi bắt đầu tra cứu bằng h mới. Đây là hành động **rehash**, không phải chỉ gán lại biến a,b.

**Lưu ý về lập luận xác suất theo thời gian:** Nếu quyết định resize, chọn khóa hoặc thời điểm tái băm được đưa ra dựa trên các va chạm quan sát được từ h hiện tại, không thể tùy tiện coi toàn bộ quá trình là một thí nghiệm với tập khóa cố định độc lập với mọi lần chọn hàm. Phân tích động cần đặc tả quá trình chọn khóa và rehash. Bất biến đúng đắn vẫn luôn bắt buộc.

### 11.2. Chi phí bộ nhớ

Separate chaining dùng:

- **O(m)** vùng cho m bucket hoặc các đầu danh sách.
- **O(n)** vùng cho n mục và liên kết/metadata.

Tổng bộ nhớ thường được phân tích là **O(m+n)**, chưa tính payload của khóa và giá trị. Giữ \(\alpha\) nhỏ nhờ m rất lớn có thể giảm collision nhưng tăng bộ nhớ bucket rỗng. Đây là đánh đổi cần đo.

## 12. Universal hashing và tính độc lập từng cặp

Trong tài liệu về hashing, các thuật ngữ **universal**, **2-universal**, **strongly universal** và **pairwise independent** đôi khi được dùng với quy ước khác nhau. Để tránh nhập nhằng, bài này quy định rõ:

- **Universal:** với mọi x khác y, xác suất **collision** không quá \(1/m\).
- **Pairwise independent với đầu ra đều trên B:** với mọi x khác y và mọi cặp u,v trong B,

\[
\Pr[h(x)=u\ \land\ h(y)=v]=\frac{1}{m^2}.
\]

Tính độc lập từng cặp **mạnh hơn** tính phổ dụng. Nếu hai giá trị băm đều ngẫu nhiên và độc lập trên m bucket, thì:

\[
\Pr[h(x)=h(y)]
=\sum_{u\in B}\Pr[h(x)=u,h(y)=u]
=m\cdot\frac{1}{m^2}
=\frac{1}{m}.
\]

Ngược lại, một họ có xác suất collision không vượt 1/m **không bắt buộc** có phân phối đều độc lập của các cặp đầu ra.

### 12.1. Ví dụ một họ độc lập từng cặp trên trường hữu hạn

Xét đầu ra trong chính \(\mathbb{F}_p\), tức **m = p**. Lần này chọn:

\[
a,b\in\{0,1,\ldots,p-1\}
\]

**đều và độc lập**, cho phép **a = 0**, rồi đặt:

\[
g_{a,b}(x)=(ax+b)\bmod p.
\]

Với hai x khác y, hệ phương trình:

\[
ax+b=u,\qquad ay+b=v
\quad(\bmod p)
\]

có **đúng một nghiệm (a,b)** cho mỗi cặp đầu ra u,v, **kể cả khi u=v**. Vì ta chọn đều từ \(p^2\) cặp tham số:

\[
\Pr[g(x)=u,\ g(y)=v]=\frac{1}{p^2}.
\]

Do đó họ g này **pairwise independent** và xác suất collision của hai khóa khác nhau là \(1/p\).

### 12.2. Tại sao phần a = 0 quan trọng?

Với g, khi a = 0, mọi khóa có cùng đầu ra b, nên một lần chọn hàm có thể dẫn đến collision hàng loạt. Sự kiện đó xảy ra với xác suất **1/p** đối với a. Nó được chấp nhận trong phân tích xác suất của cả họ.

Nếu **không cho a = 0** và dùng m = p, ánh xạ \(ax+b\bmod p\) là hoán vị: hai khóa khác nhau **không bao giờ đụng nhau**. Khi đó họ đáp ứng universal nhưng **không** pairwise independent trên \(\mathbb{F}_p\), vì các cặp đầu ra bằng nhau có xác suất 0, không phải \(1/p^2\).

Đây là phản ví dụ minh bạch cho nhận định sai **“universal tương đương độc lập từng cặp”**.

### 12.3. Cẩn thận khi nén từ p giá trị xuống m bucket

Từ họ g pairwise independent trên p giá trị, nếu ta lấy thêm **mod m** với \(m<p\), hai giá trị đầu ra sau nén **không nhất thiết đều trên m bucket**, vì các lớp phần dư có thể khác kích thước.

Ví dụ với p = 11 và m = 5, các lớp phần dư có kích thước 3,2,2,2,2; xác suất collision của **hai đầu ra độc lập đều trên 0..10** sau mod 5 là:

\[
\frac{3^2+4\cdot2^2}{11^2}
=\frac{25}{121}
>\frac{1}{5}.
\]

Vậy không được tuyên bố rằng **bất kỳ họ pairwise independent trên p giá trị, sau mod m, đều tự động universal đúng ngưỡng 1/m**. Với họ có a khác 0 ở mục 6, ta đã đưa ra **chứng minh riêng** cho ngưỡng collision sau mod m.

## 13. Một họ có tham số ngẫu nhiên vẫn có thể không phổ dụng

Chỉ thêm chữ “random” vào công thức không đủ. Hãy xem:

\[
h_b(x)=(x+b)\bmod m,
\]

với b được chọn đều ngẫu nhiên từ 0 đến m−1.

Chọn x = 1 và y = m+1. Dù b là bao nhiêu:

\[
h_b(1)=h_b(m+1).
\]

Hai khóa khác nhau **va chạm với xác suất 1**. Nếu m > 1 thì \(1>1/m\), vi phạm định nghĩa universal.

**Kết luận:** Ngẫu nhiên hóa chỉ bằng phép cộng một offset modulo m **không phá vỡ** các lớp đồng dư vốn đụng nhau.

### 13.1. Ba ví dụ để phân loại

| Thiết kế | Có ngẫu nhiên? | Có bảo đảm universal như đã định nghĩa? |
| --- | --- | --- |
| h(x) = x mod m | Không | Không phải một họ chọn hàm phổ dụng trên miền nguyên lớn |
| h_b(x) = (x+b) mod m | Có tham số b | Không trên miền chứa x và x+m |
| Họ affine modulo p, sau đó modulo m, với a khác 0 và đúng miền khóa | Có a,b | Có, theo chứng minh ở mục 7 |
| Một hàm hash mật mã cụ thể | Có thể dùng khóa bí mật | Không tự động đồng nghĩa với cùng định nghĩa universal; cần xem cấu trúc và bảo đảm riêng |

**Không nên lấy vài phép thử hash đều đẹp làm chứng minh universal.** Tính chất yêu cầu giới hạn xác suất **cho mọi cặp khóa phân biệt** trong miền đã công bố.

## 14. Khóa không phải số nguyên nhỏ: cần ánh xạ hợp lệ

Ví dụ affine ở mục 6 dùng miền \(U=\{0,\ldots,p-1\}\). Trong thực tế, khóa có thể là:

- Chuỗi SKU Unicode.
- Cặp (tenant_id, product_id).
- Đường dẫn tệp.
- Địa chỉ mạng hoặc khóa nhị phân.
- Số nguyên lớn hơn p.

Không được chỉ chuyển một chuỗi sang một số **bằng một phép tiền băm bất kỳ** rồi mặc định bảo đảm universal vẫn đúng cho các chuỗi khác nhau.

### 14.1. Ánh xạ một–một và va chạm có sẵn

Giả sử có hàm mã hóa \(E:K\to\{0,\ldots,p-1\}\) là **một–một** trên toàn bộ miền khóa K. Ta có thể dùng:

\[
h(k)=h_{a,b}(E(k)).
\]

Nếu k1 khác k2, E(k1) khác E(k2), nên chứng minh universal của họ affine vẫn áp dụng.

Nhưng nếu hai khóa khác nhau **cùng mã E**, thì chúng đụng nhau dưới **mọi** lựa chọn a,b. Vì vậy một phép ánh xạ many-to-one không giữ được giới hạn \(1/m\) cho toàn bộ K.

Một cách thực tế để dùng mô hình affine là ứng dụng đã có **ID nguyên duy nhất** nằm trong miền p, rồi hash các ID ấy. Nếu cần ánh xạ chuỗi tùy ý sang ID duy nhất, việc quản lý ánh xạ có chi phí và phải đảm bảo tính duy nhất bằng cấu trúc hoặc hệ thống khác.

### 14.2. Khóa nhiều trường

Nếu dữ liệu phân biệt bằng cặp **(tenant_id, item_id)**, không được bỏ tenant_id khi xây định danh nếu hai tenant được phép có cùng item_id. Có thể dùng mã hóa tuple có biên trường rõ ràng và ánh xạ hợp lệ, hoặc chọn trực tiếp một họ hash phù hợp với tuple.

Ghép chuỗi không có độ dài trường:

~~~text
("ab", "c") -> "abc"
("a", "bc") -> "abc"
~~~

đã tạo collision **trước khi** đi qua hàm hash. Random hóa hàm ở bước sau không thể phục hồi ranh giới trường đã mất.

### 14.3. Băm đa thức cho chuỗi: một hướng khác

Với chuỗi byte có độ dài tối đa L, có thể biểu diễn chuỗi bằng một đa thức trên trường \(\mathbb{F}_p\), rồi **chọn ngẫu nhiên điểm đánh giá a**:

\[
P_a(s)
=c_0+c_1a+c_2a^2+\cdots+c_La^L\pmod p.
\]

Các hệ số \(c_i\) mã hóa độ dài và từng byte theo cách làm cho **hai chuỗi khác nhau tạo hai đa thức khác nhau** trên trường (ví dụ p đủ lớn, có hệ số độ dài riêng và quy tắc mã hóa cố định). Với hai đa thức khác nhau bậc không quá L, hiệu của chúng là đa thức khác 0 và có **nhiều nhất L nghiệm** trên trường:

\[
\Pr_a[P_a(s)=P_a(t)]\le\frac{L}{p}.
\]

Đây là một kiểu **bảo đảm va chạm ngẫu nhiên hóa**, nhưng **không mặc nhiên bằng ngưỡng 1/m** của universal hashing khi ta tiếp tục nén vào m bucket. Việc chọn công thức, mã hóa chuỗi, độ dài tối đa và bước nén cần một chứng minh đầy đủ phù hợp với ứng dụng.

**Mấu chốt:** Tính phổ dụng là tính chất của **cả họ hàm trên một miền khóa xác định**, không phải một nhãn có thể gắn cho mọi công thức thêm seed ngẫu nhiên.

## 15. Chi phí tính hàm hash và giới hạn số học

Các chứng minh O(1) cho việc tính \(h_{a,b}(x)\) thường dùng **mô hình từ máy**: x, a, b và các phép toán modular có kích thước đủ nhỏ để xử lý trong số lượng hằng số bước trên máy.

Trong Python, số nguyên có độ chính xác tùy ý. Công thức vẫn đúng với số nguyên đủ lớn nếu p nguyên tố và miền được kiểm tra, nhưng chi phí nhân/chia modulo trên số có rất nhiều bit không tự động là O(1).

Trong C/C++ hoặc Java, phải kiểm soát **tràn số** khi tính a*x+b:

- Nếu p vừa trong 32 bit, phép nhân hai số gần p có thể vượt **32 bit**; cần dùng kiểu trung gian đủ rộng.
- Nếu p rất lớn gần giới hạn 64 bit, kể cả kiểu 64 bit cũng có thể không đủ; cần phép nhân modular an toàn hoặc số nguyên độ chính xác cao.
- Không dùng tràn số nguyên có dấu của C++ để mô phỏng modulo p; hành vi không được phép giả định an toàn.
- Nếu chấp nhận khóa âm, phải định nghĩa cách chuẩn hóa số dư rõ ràng; ví dụ trong bài **cấm khóa âm** để giữ đúng miền \([0,p)\).

### 15.1. C++: minh họa khi chọn p đủ nhỏ cho uint64_t

~~~cpp
#include <cassert>
#include <cstdint>
#include <stdexcept>

struct UniversalHash {
    std::uint64_t p;
    std::uint64_t m;
    std::uint64_t a;
    std::uint64_t b;

    std::uint64_t operator()(std::uint64_t x) const {
        if (x >= p || m == 0 || m > p || a == 0 || a >= p || b >= p) {
            throw std::invalid_argument("invalid hash domain/params");
        }
        // Tiền điều kiện bổ sung: a*x+b phải vừa uint64_t.
        return ((a * x + b) % p) % m;
    }
};

int main() {
    UniversalHash h{11, 5, 3, 2};
    assert(h(1) == 0);
    assert(h(2) == 3);
    assert(h(3) == 0);
}
~~~

Trong ví dụ nhỏ p = 11, phép nhân không tràn. Nếu triển khai tổng quát cho p lớn, **phải kiểm soát phép nhân/tràn** trước khi dùng công thức; việc kiểm tra x < p trong mã **không đủ** để bảo đảm không tràn.

Ví dụ này chưa có bộ chọn ngẫu nhiên a,b, vì mục đích chỉ minh họa phép tính bucket trên số nguyên không dấu. Khi chọn a,b ngẫu nhiên trong C++, phải chọn đều trong miền phù hợp và dùng công cụ tạo số ngẫu nhiên thích hợp.

## 16. Tính ổn định equality/hash vẫn là bất biến bắt buộc

Hãy giả sử hai đối tượng a và b được xem là cùng khóa logic (ví dụ mã SKU sau chuẩn hóa). Bảng băm đã chọn một hàm phổ dụng h ngẫu nhiên. Để tra cứu a bằng b thành công, vẫn cần:

\[
a=b\quad\Longrightarrow\quad h(a)=h(b).
\]

Nếu hai đối tượng bằng nhau nhưng khâu mã hóa sang số nguyên tạo hai ID khác nhau, rồi đưa qua hàm affine universal, kết quả có thể tới hai bucket khác nhau. **Tính universal với hai ID khác nhau không sửa được lỗi định nghĩa khóa logic.**

Một cách thiết kế:

1. Xác định **dạng khóa chuẩn** bất biến theo nghiệp vụ.
2. Đưa dạng chuẩn qua một hàm mã hóa/biểu diễn đúng miền, bảo đảm hai khóa bằng nhau có cùng biểu diễn.
3. Chọn một hàm trong họ băm một lần khi khởi tạo bảng.
4. Dùng cùng hàm và cùng quy tắc equality cho chèn/tìm/xóa.
5. Không đổi trường tham gia định danh khi khóa còn trong bảng.

Nếu cần đổi hàm/seed, phải **rehash các mục**. Nếu cần đổi chính định danh khóa, phải **xóa và chèn lại** hoặc cập nhật cấu trúc theo quy trình được đặc tả.

## 17. Python: bảng băm chaining dùng họ hàm đã chọn

Để thấy mối liên hệ giữa lựa chọn hàm băm và các thao tác của container, ta viết một bảng băm tối giản cho **khóa nguyên phân biệt trong 0 đến p−1**. Mỗi bucket là một danh sách các cặp **(key,value)**. Ta dùng hàm của mục 8.

~~~python
class UniversalChainingMap:
    def __init__(self, p, bucket_count, a=None, b=None):
        self._hasher = ModularUniversalHash(p, bucket_count, a, b)
        self._buckets = [[] for _ in range(bucket_count)]
        self._size = 0

    def __len__(self):
        return self._size

    def put(self, key, value):
        """True nếu thêm key mới; False nếu cập nhật key cũ."""
        bucket = self._buckets[self._hasher(key)]
        for entry in bucket:
            if entry[0] == key:
                entry[1] = value
                return False
        bucket.append([key, value])
        self._size += 1
        return True

    def get(self, key):
        bucket = self._buckets[self._hasher(key)]
        for saved_key, value in bucket:
            if saved_key == key:
                return value
        raise KeyError(key)

    def remove(self, key):
        bucket = self._buckets[self._hasher(key)]
        for index, (saved_key, value) in enumerate(bucket):
            if saved_key == key:
                bucket.pop(index)
                self._size -= 1
                return value
        raise KeyError(key)

    def bucket_lengths(self):
        return [len(bucket) for bucket in self._buckets]

    def reseed_and_rehash(self, new_bucket_count=None):
        """Chọn seed mới và tổ chức lại toàn bộ mục."""
        p = self._hasher.p
        m = (self._hasher.m if new_bucket_count is None
             else new_bucket_count)
        new_hasher = ModularUniversalHash(p, m)
        new_buckets = [[] for _ in range(m)]

        for old_bucket in self._buckets:
            for key, value in old_bucket:
                new_buckets[new_hasher(key)].append([key, value])

        # Chỉ công bố cấu trúc mới khi đã xây xong.
        self._hasher = new_hasher
        self._buckets = new_buckets


table = UniversalChainingMap(p=11, bucket_count=5, a=3, b=2)
assert table.put(1, "one")
assert table.put(3, "three")  # 1 và 3 cùng bucket.
assert table.put(2, "two")
assert table.get(1) == "one"
assert table.get(3) == "three"
assert len(table) == 3

assert not table.put(3, "THREE")  # Cập nhật đúng key 3.
assert table.get(3) == "THREE"
assert len(table) == 3
assert table.remove(1) == "one"
assert len(table) == 2

table.reseed_and_rehash(new_bucket_count=7)
assert table.get(2) == "two"
assert table.get(3) == "THREE"
assert sum(table.bucket_lengths()) == len(table)
~~~

### 17.1. Bất biến quan trọng

1. **Một khóa logic có đúng một entry** theo equality của khóa.
2. Mỗi entry (k,v) nằm ở bucket **h(k)** theo **hàm hiện hành của bảng**.
3. **size** bằng tổng số entry trong tất cả bucket.
4. Khi put gặp khóa đã tồn tại, chỉ cập nhật value, **không tăng size**.
5. Khi remove thành công, entry biến mất và **size giảm đúng 1**.
6. Khi rehash, mọi entry được định tuyến lại theo **hàm mới**, giữ nguyên khóa và giá trị.

Phương thức reseed_and_rehash xây một cấu trúc bucket mới trước khi thay bộ tham số, nhờ đó tránh tình huống đổi hàm đang sử dụng trong lúc phần lớn entry vẫn ở vị trí cũ. Trong một hệ thống nhiều luồng, còn cần **đồng bộ** để các thao tác khác không đọc trạng thái giữa chừng.

### 17.2. Vì sao minh họa này chưa phải container sản xuất?

- Không có **đồng bộ đa luồng**.
- Không tự tăng số bucket theo hệ số tải.
- Không xử lý rollback phức tạp khi caller hoặc giá trị có hành vi ngoại lệ bất thường.
- Dùng danh sách và phần tử Python nên overhead bộ nhớ lớn hơn một bảng băm tối ưu cấp thấp.
- Giới hạn khóa vào **số nguyên 0..p−1**; không chấp nhận chuỗi và số nguyên lớn tùy ý.
- Chưa có API iterator ổn định, quy tắc cạnh tranh truy cập, bảo vệ seed, lưu bền hay giới hạn tài nguyên toàn hệ.

Mục đích là làm rõ **cơ chế lựa chọn hàm một lần và sử dụng lại**, không phải thay thế **dict** hoặc **set** đã được tối ưu của Python.

## 18. Reseed, resize và mức độ độc lập của lần chọn mới

Giả sử bảng đang dùng h cũ và m = 8. Khi đổi thành m = 16 hoặc chọn seed mới, một khóa k có thể chuyển bucket dù **k không đổi**:

~~~text
Trước:
    h_old(k) = 2
    bucket 2 chứa (k, value)

Chọn m hoặc seed mới:
    h_new(k) = 11

Đúng:
    chuyển (k, value) sang bucket 11

Sai:
    chỉ đổi biến h_old -> h_new
    nhưng vẫn giữ entry trong bucket 2
~~~

### 18.1. Các nguồn tái băm

| Tình huống | Việc cần làm | Lý do |
| --- | --- | --- |
| Tăng bucket để giảm α | Phân phối lại các entry | Chỉ số bucket phụ thuộc m |
| Thay tham số a,b | Phân phối lại các entry | Hàm băm hiện hành đã đổi |
| Đổi quy tắc canonicalization của khóa | Cần migration/đánh giá trùng, rồi xây lại chỉ mục | Có thể đã thay **ý nghĩa định danh** |
| Chỉ đổi value của một key bất biến | Không cần rehash | Hash/equality của key không đổi |
| Xóa một entry | Cập nhật bucket chứa key | Không cần đổi seed cho toàn bảng |

Khi chọn seed mới **độc lập** từ cùng họ phổ dụng và tập khóa vẫn cố định, ta có thể áp dụng lại bảo đảm xác suất theo seed mới. Nhưng không được mặc định một chiến lược “thử liên tục đến khi đẹp” cho ra **phân phối đều trên họ** nữa; quy tắc chấp nhận/loại bỏ seed đã làm thay đổi phân phối được chọn.

Điều này không có nghĩa chiến lược kiểm tra chất lượng rồi chọn seed **luôn sai**. Nó có thể hợp lý, nhưng cần một **phân tích xác suất mới** thay vì tự động viện dẫn định nghĩa đã chứng minh cho lựa chọn đều.

### 18.2. Nếu cần giữ các chỉ số bucket ổn định?

Hash bucket index là **chi tiết cài đặt nội bộ của container**, không nên dùng làm ID lưu lâu dài hoặc gửi qua hệ thống khác rồi giả định không đổi. Khi rehash, chỉ số có thể thay đổi.

Nếu ứng dụng cần **định danh bền vững**, hãy lưu key chuẩn hoặc ID nghiệp vụ. Nếu cần **phân vùng ổn định giữa nhiều máy**, đó là bài toán phân phối có hợp đồng riêng, có thể dùng kỹ thuật như consistent hashing/rendezvous hashing và phải phân tích sự thay đổi thành viên; không phải mục đích của phép băm phổ dụng một bảng trong RAM.

## 19. Khi nào thử nghiệm giúp ích, khi nào cần chứng minh?

Có hai phương pháp quan sát:

1. **Chứng minh lý thuyết:** xác minh giới hạn xác suất collision cho mọi cặp khóa trong miền; đây là nguồn bảo đảm universal.
2. **Đo thực tế:** chạy một số bộ khóa đại diện, theo dõi phân phối bucket và thời gian. Việc này giúp đánh giá overhead và chất lượng vận hành, nhưng không chứng minh tính phổ dụng.

### 19.1. Thống kê nên ghi

- Số entry **n** và số bucket **m**.
- Hệ số tải **α = n/m**.
- Bucket lớn nhất, độ dài bucket trung bình và phân bố các bucket có 0, 1, 2, ... entry.
- Số phép so sánh khóa trung bình/kỳ vọng thực nghiệm cho lookup thành công và thất bại.
- Thời gian xây bảng, thời gian tính hash, chi phí rehash, bộ nhớ giữ bucket.
- Tỷ lệ lỗi hoặc timeout trong ứng dụng ở các loại đầu vào có cấu trúc khác nhau.

### 19.2. Test tái lập và lựa chọn ngẫu nhiên

Trong kiểm thử hồi quy, có thể **cố định a,b** như ví dụ p=11,m=5 để luôn có cùng kết quả. Các test định hướng đúng sai cần kiểm cả trường hợp collision nặng.

Trong kiểm thử thống kê, có thể lấy nhiều seed độc lập rồi đo kết quả, nhưng:

- Không suy ra tính universal từ vài nghìn lần thử.
- Không gọi lại hàm chọn seed **cho mỗi lần lookup**.
- Không so sánh thời gian khi các bảng có số mục và hệ số tải khác nhau mà không ghi rõ.
- Không xem một trường hợp may mắn không có collision là bảo đảm cho mọi dữ liệu.

### 19.3. Một thí nghiệm có thể tự thực hiện

Chọn một tập khóa cố định **S** trong 0..p−1 với số bucket m nhỏ hơn p. Lặp nhiều lần: chọn a,b mới, đếm độ dài bucket lớn nhất và số collision. So với hàm cố định x mod m trên một tập khóa có cấu trúc, chẳng hạn các khóa cùng phần dư modulo m.

Kết quả hữu ích nhất là **phân phối số lần va chạm qua nhiều seed**, không phải duy nhất một phép đo. Hãy ghi rõ các giới hạn: tập khóa có độc lập với seed hay không, số bucket có giữ nguyên không và mỗi lần thử có xây lại bảng đúng không.

## 20. Universal hashing khác hàm băm mật mã ở đâu?

Băm phổ dụng là một khái niệm toán học về **xác suất collision qua lựa chọn một hàm**. Hàm băm mật mã được thiết kế nhằm chống những kiểu tấn công khác như tìm tiền ảnh hoặc va chạm theo mô hình an toàn được công bố. Hai nhóm có thể liên quan trong thiết kế thực tế, nhưng **không tương đương**.

| Câu hỏi | Universal hashing | Hash mật mã / hàm hash có khóa |
| --- | --- | --- |
| Bảo đảm điển hình | Với cặp khóa khác nhau cố định, xác suất collision theo lựa chọn h không quá 1/m | Phụ thuộc thuật toán và mô hình bảo mật: tính kháng va chạm, giả ngẫu nhiên, MAC... |
| Ngẫu nhiên nằm ở đâu? | Chọn h từ một họ | Có thể có khóa bí mật/nonce; cũng có hash không khóa |
| Có cần giữ seed bí mật? | Không cần cho lập luận với khóa cố định độc lập với h | Nhiều thiết kế chống đối thủ thích nghi dựa vào khóa bí mật |
| Có ngăn đối thủ biết h rồi gây collision? | **Không tự bảo đảm** | Cần thuật toán có chứng minh/đánh giá chống kiểu tấn công tương ứng |
| Có phù hợp để lưu mật khẩu hay chữ ký? | Không, chỉ vì có tính universal | Phải dùng đúng thuật toán chuyên dụng và giao thức phù hợp |

### 20.1. Nếu đối thủ có thể chọn khóa thích nghi?

Giả sử đối thủ nhìn thấy a,b,m của hàm affine. Vì miền khóa có thể lớn hơn số bucket, đối thủ có thể tìm các khóa khác nhau cùng bucket bằng cách thử hoặc suy luận. Định nghĩa universal cho cặp **được chốt trước khi chọn seed** không ngăn quá trình này.

Trong ứng dụng tiếp xúc dữ liệu **không tin cậy**, như server xử lý nhiều khóa do client cung cấp, nên sử dụng **bộ hash map thư viện đã được bảo vệ phù hợp với môi trường**, hoặc **hàm hash có khóa** và giải pháp chống tấn công DoS được đánh giá, thay vì tự cho rằng một công thức affine đơn giản bảo vệ đầy đủ.

### 20.2. Không trộn lẫn hai mục tiêu

- **Mục tiêu học thuật của bài:** chứng minh xác suất va chạm theo lựa chọn hàm và kỳ vọng số mục cùng bucket.
- **Mục tiêu bảo mật sản phẩm:** chống tấn công thích nghi, dò seed, kiểm soát CPU/bộ nhớ, giới hạn request và xử lý dữ liệu không tin cậy.

Một hệ thống thật có thể cần **cả hai kiểu tư duy**, nhưng một mệnh đề \(1/m\) không tự bảo đảm mọi tính chất bảo mật.

## 21. So sánh các biến thể bảng băm trong thiết kế

| Lựa chọn | Ưu điểm | Giới hạn cần cân nhắc |
| --- | --- | --- |
| Hàm băm cố định đơn giản, ví dụ mod m | Dễ cài và tính nhanh | Có thể tương tác xấu với khóa có quy luật |
| **Universal hashing**, chọn h ngẫu nhiên | Có giới hạn xác suất collision cho cặp khóa cố định; hỗ trợ phân tích kỳ vọng | Không xóa trường hợp xấu nhất; cần seed, miền khóa và chứng minh |
| Hash map thư viện chuẩn | API hoàn chỉnh, tối ưu bộ nhớ/CPU, xử lý collision và resize | Bảo đảm cụ thể phụ thuộc runtime; không nên đoán thuật toán nội bộ |
| Separate chaining | Dễ mô hình hóa kỳ vọng bằng số mục cùng bucket | Overhead nút/liên kết, truy cập bộ nhớ rời rạc |
| Open addressing | Có thể dùng vùng ô liên tiếp, locality tốt | Phân tích probing/load factor phức tạp hơn; xóa và tombstone cần xử lý |
| Cây tìm kiếm cân bằng | Tra cứu và cập nhật O(log n) theo điều kiện bảo đảm của cây | Cần comparator và overhead của cấu trúc |
| Mảng sắp xếp | Tra cứu nhị phân O(log n), duyệt cache-friendly | Chèn/xóa giữa thường tốn O(n) |

### 21.1. Chọn chiến lược theo yêu cầu

**Nếu cần lookup nhanh bình thường:** ưu tiên hash map tiêu chuẩn của ngôn ngữ. Universal hashing chủ yếu quan trọng khi bạn **nghiên cứu, chứng minh, hoặc tự thiết kế cấu trúc hash đặc thù**.

**Nếu đầu vào có cấu trúc dễ gây collision:** xem xét phân phối khóa, lựa chọn hash có seed và giới hạn tải; không chỉ tăng m một cách mù quáng.

**Nếu yêu cầu thời gian xấu nhất có bảo đảm:** O(1) kỳ vọng của universal hashing không thay thế được bảo đảm O(log n) xấu nhất từ cây cân bằng, hoặc các cấu trúc chuyên dụng có bảo đảm mạnh hơn.

**Nếu cần thứ tự:** một hash map thông thường không định nghĩa thứ tự tăng của khóa chỉ vì hash có dạng toán học đẹp. Dùng ordered map, BST hoặc chỉ mục thứ tự riêng.

**Nếu khối lượng lớn và bộ nhớ nhạy cảm:** đo overhead bucket, node, load factor, locality và chi phí tính hash trước khi chọn.

## 22. Các ngộ nhận thường gặp

### 22.1. “Chọn hàm ngẫu nhiên thì không có collision”

Sai. Một hàm được chọn vẫn có thể có nhiều collision. Universal chỉ chặn **xác suất collision của từng cặp cố định** khi chọn hàm ngẫu nhiên.

### 22.2. “Mỗi lần lookup chọn một hàm mới sẽ còn ngẫu nhiên hơn”

Sai về cơ chế bảng băm. Chèn và tra cứu cần **cùng quy tắc định tuyến**. Muốn đổi hàm phải rehash mọi entry.

### 22.3. “Dữ liệu nhập vào có vẻ ngẫu nhiên, nên tôi đã dùng universal hashing”

Sai. Universal hashing là tính chất của **một họ hàm** và phân phối chọn từ họ, không phải đặc tính ngẫu nhiên của dữ liệu.

### 22.4. “Một hàm có seed ngẫu nhiên tự động phổ dụng”

Sai. Họ offset \(h_b(x)=(x+b)\bmod m\) không phổ dụng trên miền chứa hai số khác nhau cùng phần dư modulo m.

### 22.5. “Universal tương đương pairwise independent”

Không theo định nghĩa đã dùng. Pairwise independence với đầu ra đều trên m bucket suy ra universal; chiều ngược lại không đúng.

### 22.6. “Có tính phổ dụng nên lookup xấu nhất O(1)”

Sai. Với một lần chọn h không may, bucket vẫn có thể chứa rất nhiều mục. Kết luận là **kỳ vọng O(1+α)** cho chaining dưới giả định phù hợp.

### 22.7. “Tất cả khóa khác nhau đều phải có hash khác nhau”

Sai. Nếu \(|U|>m\), mỗi hàm U → m bucket đều phải có va chạm theo nguyên lý chuồng bồ câu.

### 22.8. “Có thể đưa mọi chuỗi qua hash mặc định rồi xem như số trong Fp”

Không đủ. Nếu bước tiền xử lý gộp hai khóa khác nhau, xác suất collision toàn bộ trở thành 1 cho cặp đó. Cần thiết kế/chứng minh trên **toàn miền khóa thực tế**.

### 22.9. “Nếu chọn a = 0 trong họ affine thì vẫn đúng họ đã chứng minh”

Không đúng với **chứng minh của họ có a khác 0** và đầu ra nén mod m. Khi cho a = 0, xác suất collision thay đổi và có thể vượt ngưỡng 1/m sau bước nén; hãy phân biệt họ universal affine có a không 0 với họ pairwise independent trên p bucket có a cho phép 0.

### 22.10. “Băm phổ dụng tự giải quyết tất cả vấn đề bảo mật”

Sai. Bảo đảm với cặp cố định không tự chống được đối thủ có quyền quan sát seed và chọn khóa thích nghi. Hãy dùng cấu trúc/thư viện phù hợp mô hình đe dọa.

## 23. Mini project: bộ chọn hàm và thống kê va chạm

**Bối cảnh:** Bạn được giao xây một công cụ học tập so sánh **hash cố định h(x)=x mod m** với **hàm được chọn ngẫu nhiên từ họ phổ dụng**. Người dùng nhập một tập ID nguyên trong miền 0..p−1 và chọn m bucket.

### 23.1. Yêu cầu chức năng

1. Kiểm tra p là số nguyên tố (bằng cách dùng một danh sách p được xác nhận hoặc cài thêm bước kiểm tra; không mặc định lớp ở mục 8 đã tự làm việc này).
2. Bảo đảm m hợp lệ, tất cả ID trong miền, loại khóa trùng logic khi đo.
3. Với cùng tập S và m, xây phân bố bucket của hàm cố định.
4. Chọn ngẫu nhiên a,b theo họ ở mục 6, xây lại bảng và ghi phân bố.
5. Lặp qua nhiều seed độc lập, thu thập **kích thước bucket lớn nhất** và **số cặp collision** mỗi lần.
6. Cho phép cố định a,b để **tái lập ca kiểm thử**; không rút seed lại cho từng key.
7. Thêm chế độ lookup thành công và thất bại; đếm số phép so sánh khóa, không chỉ thời gian đồng hồ.

### 23.2. Cách đo số cặp collision

Nếu bucket j chứa \(t_j\) khóa, số **cặp không có thứ tự** trong bucket đó là:

\[
\binom{t_j}{2}=\frac{t_j(t_j-1)}{2}.
\]

Tổng số cặp đụng nhau:

\[
C=\sum_{j=0}^{m-1}\frac{t_j(t_j-1)}{2}.
\]

~~~python
def collision_pairs(bucket_lengths):
    return sum(length * (length - 1) // 2
               for length in bucket_lengths)

assert collision_pairs([3, 0, 2]) == 4
# Bucket dài 3 có 3 cặp; bucket dài 2 có 1 cặp.
~~~

### 23.3. Kỳ vọng số cặp collision

Với **n khóa phân biệt cố định** và họ phổ dụng:

\[
\mathbb{E}[C]
\le \binom{n}{2}\cdot\frac{1}{m}.
\]

Vì mỗi cặp khóa phân biệt có xác suất collision không quá 1/m, áp dụng tuyến tính kỳ vọng cho tất cả cặp. Kết luận này **không đòi các sự kiện collision độc lập**.

### 23.4. Các tập khóa để thử

- S gồm **n khóa liên tiếp**.
- S gồm các khóa **cùng phần dư modulo m** (đầu vào đối nghịch với hash cố định).
- S gồm n khóa phân biệt có khoảng cách lớn nhưng vẫn trong 0..p−1.
- S có n gần m và n lớn hơn m; quan sát tác động của load factor.
- S có đúng **một phần tử**, không thể có collision dù chọn hàm nào.

**Tránh bẫy:** Nếu cố tình chọn một tập S **phụ thuộc vào h ngẫu nhiên mới rút**, rồi dùng giới hạn cho tập khóa cố định, thí nghiệm đã đổi giả định. Khi muốn so sánh nhiều seed, hãy **giữ nguyên S giữa các lần thử**.

### 23.5. Tiêu chí hoàn thành mini project

Một bài làm tốt cần phân biệt: **bảo đảm xác suất từ chứng minh**, **số đo quan sát từ vài lần chạy**, và **trường hợp xấu nhất của một hàm cụ thể**. Công cụ phải bảo toàn định danh các khóa, báo rõ seed và số bucket, không xem cùng hash là cùng key, và kiểm tra được mọi mục sau khi rehash.

## 24. Bài tập tự luyện và gợi ý

### Bài 1 — Phát biểu định nghĩa

Cho m = 20. Một sinh viên nói: “Hàm universal phải bảo đảm mỗi cặp khóa khác nhau có hash khác nhau với xác suất ít nhất 95%”.

**Câu hỏi:** Cách phát biểu này có chấp nhận được không? Thiếu điều kiện nào?

**Gợi ý:** Về mặt số học, nếu collision không quá 1/20 thì không va chạm ít nhất 95%. Nhưng phải nói rõ đây là xác suất **theo việc chọn đều ngẫu nhiên h từ cả họ**, với **cặp khóa khác nhau cố định trước**, không phải xác suất theo một hàm duy nhất hay theo đầu vào tự chọn sau khi thấy h.

### Bài 2 — Tính bucket của họ affine

Chọn p = 11, m = 5, a = 3, b = 2. Tính h(x) với x = 0, 1, 3, 7. Hai khóa nào trong nhóm này đụng bucket?

**Gợi ý:** Theo công thức hai lần modulo: h(0) = 2, h(1) = 0, h(3) = 0, h(7) = 1. Khóa 1 và 3 đụng nhau.

### Bài 3 — Phát hiện sai miền

Một ứng dụng dùng p = 11 nhưng chấp nhận khóa 1 và 12, tính h(x) theo công thức affine modulo 11 rồi modulo m = 5.

**Câu hỏi:** Xác suất collision của hai khóa trên là bao nhiêu? Có mâu thuẫn với định lý không?

**Gợi ý:** Bằng 1, vì 1 và 12 cùng phần dư modulo 11. Không mâu thuẫn: định lý chỉ áp dụng khi hai khóa **phân biệt trong miền 0..p−1**.

### Bài 4 — Đếm cặp va chạm

Một bảng có độ dài các bucket là [4, 1, 0, 3, 2]. Có bao nhiêu cặp khóa không có thứ tự đụng nhau?

**Gợi ý:** \(\binom42+\binom12+\binom02+\binom32+\binom22=6+0+0+3+1=10\).

### Bài 5 — Chi phí tra cứu thành công

Chaining chứa n = 400 khóa phân biệt trong m = 200 bucket. Tập khóa cố định trước khi chọn h universal. Hãy cho biết chặn trên của **số khóa khác** kỳ vọng cùng bucket với một khóa x và chi phí tra cứu kỳ vọng.

**Gợi ý:** \(\mathbb{E}[C_x]\le399/200<2\). Chi phí tìm kỳ vọng là O(1+α), với α = 2; chỉ dưới giả định chi phí hash/equality từng khóa được coi hằng số.

### Bài 6 — Tính tuyến tính kỳ vọng

Khi chứng minh \(\mathbb{E}[C_x]\le(n-1)/m\), có cần chứng minh các biến chỉ báo collision của mọi cặp độc lập với nhau không?

**Gợi ý:** Không. Tuyến tính kỳ vọng đúng **không cần độc lập**, còn tính universal chỉ cho chặn xác suất của từng cặp.

### Bài 7 — Phản ví dụ về random seed

Một nhà phát triển chọn b ngẫu nhiên rồi dùng \(h_b(x)=(x+b)\bmod 8\). Hãy tìm hai khóa khác nhau luôn va chạm cho mọi b.

**Gợi ý:** x = 1 và y = 9; hiệu chia hết cho 8, xác suất va chạm bằng 1.

### Bài 8 — Phân biệt hai họ affine

Họ A chọn a từ 1..p−1 và b từ 0..p−1; họ B chọn cả a và b từ 0..p−1. Trước khi nén mod m, với đầu ra trong \(\mathbb{F}_p\):

**Câu hỏi:** Họ nào có thể tạo hai đầu ra bằng nhau cho hai khóa phân biệt? Họ nào pairwise independent? Vì sao?

**Gợi ý:** Họ A không tạo hai đầu ra bằng nhau khi x khác y trên \(\mathbb{F}_p\), nhưng không pairwise independent; họ B có a=0 và cho cặp đầu ra đều trên \(p^2\) khả năng nên pairwise independent.

### Bài 9 — Modulo cuối có giữ tính chất mạnh không?

Cho p = 11, m = 5. Một họ cho hai đầu ra **độc lập và đều** trên 0..10, rồi lấy mod 5.

**Câu hỏi:** Xác suất collision sau nén là bao nhiêu, có không quá 1/5 không?

**Gợi ý:** Các lớp có kích thước 3,2,2,2,2. Xác suất \(25/121\) lớn hơn 1/5. Không áp dụng máy móc bảo đảm trước nén.

### Bài 10 — Đổi seed mà không rehash

Một bảng đã có 100 khóa lưu theo h1. Lập trình viên cập nhật seed để dùng h2 nhưng không phân phối lại mục.

**Câu hỏi:** Những bất biến nào bị phá? Cách sửa đúng?

**Gợi ý:** Một mục k có thể không nằm trong bucket h2(k). Phải xây bucket theo h2 cho **toàn bộ entry** rồi mới công bố h2 là hàm hiện hành.

### Bài 11 — Đổi value hay đổi key?

Một map lưu ProductKey → tồn kho. Sau khi chèn, tồn kho thay đổi và một sản phẩm đổi mã SKU.

**Câu hỏi:** Trường hợp nào cần rehash hoặc xóa–chèn lại? Vì sao?

**Gợi ý:** Đổi tồn kho không đổi key, chỉ cập nhật value. Đổi SKU làm đổi định danh nên cần quy trình cập nhật key, đảm bảo equality/hash mới và xử lý trùng khóa.

### Bài 12 — Khóa chuỗi và ánh xạ không đơn ánh

Ứng dụng chuyển chuỗi sang số nguyên bằng tổng các mã ký tự rồi dùng hàm affine đã học.

**Câu hỏi:** Có thể kết luận họ trên **mọi chuỗi** universal không? Nêu phản ví dụ.

**Gợi ý:** Không. Hai chuỗi có ký tự đổi vị trí như "ab" và "ba" có cùng tổng, do đó băm giống nhau dưới mọi seed. Cần một phép mã hóa phù hợp và chứng minh cho toàn miền chuỗi.

### Bài 13 — Bảo đảm với đối thủ thích nghi

Một server công bố a,b,p,m cho tất cả client. Một client liên tục thử khóa và giữ những khóa có cùng bucket.

**Câu hỏi:** Giới hạn collision 1/m cho cặp khóa cố định có bảo đảm server không bị quá tải không?

**Gợi ý:** Không. Client chọn khóa **sau khi quan sát h**; đây không còn là thí nghiệm với cặp khóa cố định độc lập với lựa chọn ngẫu nhiên.

### Bài 14 — Thời gian xấu nhất và kỳ vọng

Một bảng chaining với universal hashing có α = 0,7 và n = 100.000. Có thể khẳng định mỗi lần tra cứu luôn mất O(1) không? Cấu trúc nào đáng cân nhắc nếu cần chặn xấu nhất theo n?

**Gợi ý:** Không; một lần rút h vẫn có thể tạo bucket dài. Cây tìm kiếm cân bằng cho bảo đảm O(log n) xấu nhất dưới các tiền điều kiện của cấu trúc.

### Bài 15 — Thống kê thực nghiệm

Hãy viết chương trình lấy 500 seed độc lập từ cùng họ, với cùng tập 100 khóa và cùng m = 128. Tính độ dài bucket lớn nhất và tổng số cặp collision ở mỗi lần.

**Câu hỏi:** Nếu giá trị trung bình phù hợp lý thuyết, kết luận được gì? Có chứng minh họ universal chưa?

**Gợi ý:** Đó là bằng chứng thực nghiệm trên mẫu đã chọn; **không phải chứng minh cho mọi cặp khóa trên toàn miền**. Cần chứng minh toán học hoặc kiểm hết họ và miền hữu hạn nhỏ.

## 25. Checklist thiết kế và tổng kết

Trước khi chọn hoặc tự xây một họ hàm băm cho bảng:

1. **Miền khóa:** Tập U thực sự là gì? Có bị nhầm số nguyên tùy ý với 0..p−1 không?
2. **Equality:** Hai khóa logic bằng nhau có cho cùng biểu diễn để tính hash?
3. **Họ hàm:** Có phát biểu chính xác tập các hàm và phân phối chọn không?
4. **Chứng minh:** Có giới hạn \(\Pr[h(x)=h(y)]\le1/m\) cho **mọi** cặp x khác y?
5. **Tham số:** p có là số nguyên tố, m có hợp lệ, a có khác 0 trong họ cần điều kiện ấy?
6. **Vòng đời:** Chọn h một lần rồi giữ ổn định cho chèn, tìm, xóa?
7. **Đổi hàm:** Nếu thay seed hoặc m, có tổ chức lại tất cả entry?
8. **Tập khóa:** Kỳ vọng đang phân tích trên tập khóa cố định độc lập với h hay trên đầu vào thích nghi?
9. **Va chạm:** Bảng có so equality và xử lý đúng các khóa khác nhau chung bucket?
10. **Hệ số tải:** Có giữ n/m ở mức hợp lý để kỳ vọng O(1+α) hữu ích?
11. **Tính toán:** Phép nhân cộng modulo có an toàn trước tràn số và có chi phí phù hợp từ máy?
12. **Chuỗi/tuple:** Nếu có bước mã hóa trước, đã chứng minh nó không làm sai bảo đảm trên miền khóa?
13. **Bảo mật:** Đối thủ có thể nhìn seed và chọn khóa thích nghi không; có cần hash có khóa hay thư viện được đánh giá?
14. **Đo lường:** Có so với hash map chuẩn, ghi phân bố bucket, collision và bộ nhớ trong nhiều lần chọn seed?
15. **Bảo đảm yêu cầu:** Ứng dụng cần **kỳ vọng** hay một **giới hạn xấu nhất** cho từng thao tác?

### Những điểm cần nhớ

- **Universal hashing là ngẫu nhiên hóa việc chọn hàm từ một họ**, không phải trả giá trị hash ngẫu nhiên mỗi lần gọi.
- Với mọi cặp khóa **x khác y xác định trước**, một họ phổ dụng bảo đảm:

\[
\boxed{\Pr_{h\sim\mathcal H}[h(x)=h(y)]\le1/m.}
\]

- Họ \(h_{a,b}(x)=((ax+b)\bmod p)\bmod m\), với **p nguyên tố**, **x thuộc 0..p−1**, **1≤a<p**, **0≤b<p** và lựa chọn a,b đều ngẫu nhiên, là một xây dựng cụ thể đạt bảo đảm trên.
- Với **separate chaining**, các khóa cố định độc lập với h, và thao tác từ máy có chi phí hằng số, số ứng viên collision kỳ vọng gần **α = n/m** và tra cứu mất **O(1+α) kỳ vọng**.
- **Pairwise independence** mạnh hơn điều kiện universal collision; bước nén đầu ra không được thực hiện mà bỏ qua chứng minh.
- Tính đúng đắn về **equality, khóa bất biến, collision handling, rehash** vẫn phải giữ ngay cả khi đã chọn một họ hàm có chứng minh tốt.
- Bảo đảm dành cho tập khóa cố định không tự động chống được **đối thủ thích nghi** hoặc thay thế đánh giá an toàn bảo mật.

**Kết luận:** Băm phổ dụng cho một cách tiếp cận có cơ sở toán học trước vấn đề khóa có cấu trúc và nguy cơ va chạm của một hàm băm cố định: **thiết kế một họ phù hợp, chọn ngẫu nhiên một hàm, giữ hàm ấy ổn định và phân tích kỳ vọng theo lựa chọn đó**. Kỹ thuật này là ví dụ điển hình về cách kết hợp **bất biến cấu trúc, xác suất và phân tích độ phức tạp** để lựa chọn và đánh giá một biến thể bảng băm. Nó không loại bỏ mọi trường hợp xấu, nhưng giúp ta nêu rõ điều gì được bảo đảm, trong điều kiện nào, và cần kiểm thử/đo lường thêm những gì khi triển khai thực tế.





