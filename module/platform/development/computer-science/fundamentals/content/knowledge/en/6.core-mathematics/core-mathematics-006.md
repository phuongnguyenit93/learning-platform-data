# Lũy thừa, logarit và ý nghĩa trong chia đôi, mã hóa, tìm kiếm

> **Chương:** Toán học cốt lõi  
> **Phạm vi:** Cách sử dụng lũy thừa và logarit để mô tả số khả năng biểu diễn, mức tăng kích thước bài toán, số lần chia đôi, tìm kiếm nhị phân và các cấu trúc dữ liệu có phân nhánh.

Giả sử một thư viện có **1.000.000 đầu sách**. Nếu tìm lần lượt từng cuốn, có trường hợp phải kiểm tra tới một triệu mã. Nhưng nếu các mã đã được sắp xếp và ta liên tục loại bỏ một nửa vùng tìm kiếm, chỉ khoảng **20 lần so sánh** có thể đủ để xác định cuốn sách hoặc kết luận không có mã cần tìm.

Tại sao khác biệt lớn như vậy? Và nếu cần gán mã nhị phân khác nhau cho một triệu đầu sách thì cần tối thiểu bao nhiêu bit? Cả hai câu hỏi đều có chung một ý tưởng toán học:

- **Lũy thừa** trả lời: nếu một bước nhân số khả năng lên nhiều lần, sau \(k\) bước có bao nhiêu khả năng?
- **Logarit** trả lời ngược lại: phải nhân hoặc chia lặp lại bao nhiêu bước mới đạt một quy mô cho trước?

Hiểu hai phép toán này giúp đọc đúng ký hiệu \(O(\log n)\), phân tích tìm kiếm nhị phân, tính độ dài mã hóa, lựa chọn cấu trúc dữ liệu và đánh giá các thuật toán trong khoa học máy tính.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tính và diễn giải lũy thừa, logarit; vận dụng các quy tắc biến đổi cơ bản với điều kiện xác định phù hợp.
2. Giải thích vì sao \(b\) bit cho \(2^b\) mẫu bit và vì sao cần \(\lceil\log_2 N\rceil\) bit để phân biệt \(N\) khả năng đồng đều về mặt định danh.
3. Suy ra số vòng chia đôi từ một biểu thức có lũy thừa hoặc logarit.
4. Giải thích điều kiện đúng đắn và số phép so sánh của tìm kiếm nhị phân.
5. Nhận biết dạng tăng tuyến tính, logarit, đa thức và hàm mũ trong phân tích thuật toán.
6. Liên hệ logarit với chiều cao cây cân bằng, chỉ mục cơ sở dữ liệu, chia để trị và cách mã hóa thông tin.

## 2. Lũy thừa: nhân lặp lại

Với cơ số \(a\) và số mũ nguyên dương \(k\):

\[
a^k=\underbrace{a\times a\times\cdots\times a}_{k\text{ thừa số}}.
\]

Ví dụ:

\[
2^3=2\times2\times2=8,\qquad 10^4=10\,000.
\]

Các thuật ngữ:

- \(a\) là **cơ số** (*base*).
- \(k\) là **số mũ** (*exponent*).
- \(a^k\) là giá trị lũy thừa.

Trong toán học, lũy thừa được mở rộng ngoài số mũ nguyên dương. Với \(a\ne0\), \(a^0=1\); với \(a\ne0\) và \(k>0\), \(a^{-k}=1/a^k\). Với \(a>0\), ta còn định nghĩa được \(a^x\) cho số mũ thực \(x\). Bài này tập trung chủ yếu vào cơ số 2 và số mũ nguyên không âm.

### 2.1. Quy mô tăng theo lũy thừa của 2

| Số mũ \(k\) | \(2^k\) | Diễn giải |
| :---: | ---: | --- |
| 0 | 1 | Một khả năng (tập chỉ chứa một trường hợp). |
| 1 | 2 | Hai khả năng. |
| 2 | 4 | Bốn khả năng. |
| 3 | 8 | Tám khả năng. |
| 4 | 16 | Mười sáu khả năng. |
| 8 | 256 | Số mẫu bit khác nhau của một byte 8 bit. |
| 10 | 1.024 | Gần \(10^3\), nhưng không bằng \(1.000\). |
| 16 | 65.536 | Số mẫu bit của 16 bit. |
| 20 | 1.048.576 | Hơn một triệu khả năng. |

Mỗi lần tăng \(k\) thêm 1, \(2^k\) **nhân đôi**:

\[
2^{k+1}=2\cdot2^k.
\]

Ngược lại, giảm số mũ đi 1 khiến số lượng chia 2. Đây là nguyên lý phía sau các bài toán chia đôi.

### 2.2. Các quy tắc lũy thừa quan trọng

Với những giá trị mà biểu thức có nghĩa:

| Quy tắc | Công thức | Ví dụ |
| --- | --- | --- |
| Nhân cùng cơ số | \(a^m a^n=a^{m+n}\) | \(2^3\cdot2^4=2^7=128\). |
| Chia cùng cơ số, \(a\ne0\) | \(a^m/a^n=a^{m-n}\) | \(2^7/2^3=2^4=16\). |
| Lũy thừa của lũy thừa | \((a^m)^n=a^{mn}\) | \((2^3)^2=2^6=64\). |
| Lũy thừa của tích | \((ab)^n=a^n b^n\) | \((2\cdot3)^2=4\cdot9\). |
| Số mũ bằng 0, \(a\ne0\) | \(a^0=1\) | \(2^0=1\). |
| Số mũ âm, \(a\ne0\) | \(a^{-n}=1/a^n\) | \(2^{-3}=1/8\). |

Đặc biệt, \((a+b)^n\) nói chung **không** bằng \(a^n+b^n\). Chẳng hạn \((2+3)^2=25\), trong khi \(2^2+3^2=13\). Tránh mang các quy tắc nhân sang phép cộng.

### 2.3. Khi số cách lựa chọn nhân lên

Giả sử một mã gồm \(b\) vị trí; mỗi vị trí có hai lựa chọn độc lập là 0 hoặc 1. Theo quy tắc nhân trong phép đếm:

\[
\underbrace{2\times2\times\cdots\times2}_{b\text{ vị trí}}=2^b.
\]

Với mã gồm 5 bit, có \(2^5=32\) chuỗi khác nhau từ `00000` đến `11111`. Đây là lý do số bit quyết định **khả năng phân biệt các mã**, dù việc những mã ấy mang ý nghĩa gì còn do quy ước biểu diễn.

Với mỗi vị trí có \(q\) lựa chọn độc lập và có \(k\) vị trí, số chuỗi độ dài \(k\) là \(q^k\). Nếu điều kiện giữa các vị trí hạn chế nhau, không thể lấy \(q^k\) một cách máy móc.

## 3. Logarit: phép toán hỏi ngược lại số mũ

Nếu

\[
a^x=N,
\]

thì

\[
\boxed{x=\log_a N}.
\]

**Logarit cơ số \(a\) của \(N\)** là số mũ phải đặt lên \(a\) để được \(N\).

Trong miền số thực, cần **\(a>0\), \(a\ne1\) và \(N>0\)** để định nghĩa \(\log_a N\).

Ví dụ:

\[
\log_2 8=3\quad\text{vì}\quad 2^3=8;
\]

\[
\log_2 1024=10\quad\text{vì}\quad 2^{10}=1024;
\]

\[
\log_{10}1000=3\quad\text{vì}\quad 10^3=1000.
\]

Logarit không nhất thiết là số nguyên:

\[
\log_2 10\approx3{,}322
\quad\text{vì}\quad 2^3<10<2^4.
\]

Nói một cách trực giác, logarit đo **số lần nhân theo một tỷ lệ cố định** để đi từ 1 đến một quy mô mong muốn.

### 3.1. Những điểm đặc biệt của logarit

Với \(a>0\), \(a\ne1\):

\[
\log_a 1=0,\qquad \log_a a=1.
\]

Với \(a>1\), hàm \(a^x\) và \(\log_a x\) đều **đồng biến**: giá trị đầu vào tăng thì đầu ra tăng. Với \(0<a<1\), logarit nghịch biến. Trong khoa học máy tính, ta thường dùng cơ số 2, 10 hoặc \(e\), đều lớn hơn 1.

Đặc biệt, \(\log_2 0\) **không xác định trong số thực**. Khi biểu diễn số vòng lặp cho đầu vào rỗng, đừng thay \(n=0\) vào \(\log_2 n\) mà không có quy ước riêng.

### 3.2. Quy tắc tính logarit

Với \(x>0\), \(y>0\), \(a>0\), \(a\ne1\):

| Quy tắc | Công thức |
| --- | --- |
| Logarit của tích | \(\log_a(xy)=\log_a x+\log_a y\). |
| Logarit của thương | \(\log_a(x/y)=\log_a x-\log_a y\). |
| Logarit của lũy thừa | \(\log_a(x^r)=r\log_a x\) với \(x>0\) và \(r\) thực. |
| Đổi cơ số | \(\displaystyle\log_a x=\frac{\log_b x}{\log_b a}\), với \(b>0\), \(b\ne1\). |
| Hai phép toán ngược nhau | \(a^{\log_a x}=x\) với \(x>0\); \(\log_a(a^t)=t\). |

Ví dụ:

\[
\log_2(8\cdot16)=\log_2 8+\log_2 16=3+4=7.
\]

**Không có quy tắc** \(\log_a(x+y)=\log_a x+\log_a y\). Chẳng hạn \(\log_2(2+2)=2\), trong khi \(\log_2 2+\log_2 2=2\) tình cờ bằng nhau; đổi \(x=2,y=4\) thì \(\log_2 6\ne\log_2 2+\log_2 4=3\). Không suy ra quy luật từ một ví dụ trùng hợp.

### 3.3. Đổi cơ số và ý nghĩa trong phân tích thuật toán

Từ công thức đổi cơ số:

\[
\log_2 n=\frac{\log_{10}n}{\log_{10}2}
\approx 3{,}322\,\log_{10}n.
\]

Trong ký hiệu Big O, cơ số logarit **cố định lớn hơn 1** chỉ làm thay đổi một hệ số nhân cố định:

\[
O(\log_2 n)=O(\log_{10}n)=O(\ln n).
\]

Vì vậy ta thường viết gọn \(O(\log n)\). Nhưng khi **tính số vòng lặp hay số bit cụ thể**, phải dùng đúng cơ số: chia đôi dùng \(\log_2\), chia thành 10 nhóm mỗi bước dùng \(\log_{10}\) trong mô hình tương ứng.

## 4. Số nguyên, số bit và biểu diễn nhị phân

Trong máy tính số, các chuỗi bit có thể dùng để biểu diễn số nguyên, mã định danh, ký tự, ảnh, lệnh máy và nhiều loại dữ liệu khác. **Bit** là đơn vị có hai trạng thái 0 hoặc 1; **byte** thường gồm 8 bit.

### 4.1. \(b\) bit biểu diễn được bao nhiêu giá trị?

Với đúng \(b\) bit, có:

\[
2^b
\]

mẫu nhị phân khác nhau.

Nếu dùng các mẫu ấy để biểu diễn số nguyên **không dấu** theo cách thông dụng, miền giá trị là:

\[
0,1,\dots,2^b-1.
\]

Ví dụ, 8 bit có \(2^8=256\) mẫu, có thể mã hóa các giá trị từ 0 đến 255. Giá trị 256 cần ít nhất **9 bit** nếu biểu diễn như một số nguyên không dấu độc lập.

Điều này không có nghĩa mọi hệ thống bắt buộc dùng kiểu dữ liệu 9 bit: kích thước kiểu số trong ngôn ngữ lập trình và phần cứng phụ thuộc các quy tắc hiện thực, thường là các độ rộng cố định lớn hơn.

### 4.2. Cần tối thiểu bao nhiêu bit cho \(N\) khả năng?

Nếu cần gán một mã bit có **độ dài cố định** khác nhau cho \(N\) trạng thái và \(N\ge1\), ta cần \(b\) sao cho:

\[
2^b\ge N.
\]

Lấy logarit cơ số 2:

\[
b\ge\log_2 N.
\]

Do \(b\) là số nguyên không âm, số bit tối thiểu về mặt toán học là:

\[
\boxed{b_{\min}=\lceil\log_2 N\rceil}.
\]

Ký hiệu \(\lceil x\rceil\) là **làm tròn lên** tới số nguyên nhỏ nhất không bé hơn \(x\).

| Số khả năng \(N\) | Số bit tối thiểu \(b\) | Giải thích |
| ---: | :---: | --- |
| 1 | 0 | Nếu chỉ có một khả năng đã biết, về lý thuyết không cần bit để phân biệt; định dạng thực tế có thể yêu cầu tối thiểu một bit hoặc một byte. |
| 2 | 1 | \(2^1=2\). |
| 3 | 2 | 1 bit chỉ có 2 mẫu; 2 bit có 4. |
| 8 | 3 | \(2^3=8\). |
| 9 | 4 | \(2^3<9\le2^4\). |
| 256 | 8 | \(2^8=256\). |
| 257 | 9 | \(2^8<257\le2^9\). |
| 1.000.000 | 20 | \(2^{19}=524.288<10^6\le2^{20}=1.048.576\). |

**Quan trọng:** đây là số bit tối thiểu để *phân biệt* \(N\) khả năng bằng mã cố định, chưa tính dấu hiệu phân cách, thông tin sửa lỗi, định dạng lưu trữ, nén, bảo mật hay siêu dữ liệu.

### 4.3. Số bit của một số nguyên dương

Với \(x\) nguyên dương, số bit tối thiểu để viết chính **giá trị \(x\)** ở hệ nhị phân là:

\[
\boxed{\lfloor\log_2 x\rfloor+1}.
\]

Ký hiệu \(\lfloor x\rfloor\) là **làm tròn xuống**.

Ví dụ:

- \(7=111_2\), cần 3 bit; \(\lfloor\log_2 7\rfloor+1=3\).
- \(8=1000_2\), cần 4 bit; \(\lfloor\log_2 8\rfloor+1=4\).
- \(255=11111111_2\), cần 8 bit.
- \(256=100000000_2\), cần 9 bit.

Đừng nhầm hai bài toán:

1. **Mã hóa \(N\) trạng thái** cần \(\lceil\log_2 N\rceil\) bit, với các nhãn từ 0 đến \(N-1\).
2. **Mã hóa giá trị nguyên dương \(x\)** cần \(\lfloor\log_2 x\rfloor+1\) bit.

Chúng liên hệ với nhau nhưng \(N\) là **số lượng khả năng**, còn \(x\) là **giá trị lớn nhất cần viết**.

### 4.4. Mã hóa ký tự không đơn giản là một ký tự bằng một byte

Mỗi byte có 256 mẫu bit, nhưng không có nghĩa mỗi ký tự Unicode chiếm đúng một byte. Trong UTF-8, số byte dùng cho một điểm mã Unicode có thể từ 1 đến 4. Một ký tự người dùng nhìn thấy đôi khi được tạo bởi nhiều điểm mã Unicode.

Logarit giúp tính **cận dưới về số bit phân biệt mã** khi biết có bao nhiêu ký hiệu cần biểu diễn. Còn số byte thực tế phụ thuộc chuẩn mã hóa, quy tắc biểu diễn, sự phân bố ký hiệu và độ dài biến đổi của mã.

Ví dụ “có 500 ký hiệu khác nhau thì tối thiểu 9 bit để gán mã cố định” không đồng nghĩa “chuỗi 500 ký tự Unicode chỉ tốn 500×9 bit trong UTF-8”.

## 5. Chia đôi và logarit: từ kích thước \(n\) tới 1

Giả sử có \(n\) ứng viên. Mỗi bước ta chỉ giữ **tối đa khoảng một nửa** số ứng viên trước đó. Sau \(k\) bước, quy mô xấp xỉ:

\[
\frac{n}{2^k}.
\]

Muốn kích thước không vượt 1, giải:

\[
\frac{n}{2^k}\le1
\ \Longleftrightarrow\ 2^k\ge n
\ \Longleftrightarrow\ k\ge\log_2 n.
\]

Số bước nguyên nhỏ nhất trong mô hình chia đôi lý tưởng là:

\[
\boxed{k=\lceil\log_2 n\rceil},\qquad n\ge1.
\]

Đây là lý do logarit xuất hiện ở những quá trình **liên tục giảm quy mô theo tỷ lệ cố định**.

### 5.1. Theo dõi một ví dụ \(n=1000\)

| Số lần chia đôi | Số ứng viên còn lại, làm tròn lên |
| :---: | ---: |
| 0 | 1000 |
| 1 | 500 |
| 2 | 250 |
| 3 | 125 |
| 4 | 63 |
| 5 | 32 |
| 6 | 16 |
| 7 | 8 |
| 8 | 4 |
| 9 | 2 |
| 10 | 1 |

Vì \(2^9=512<1000\le1024=2^{10}\), cần 10 bước để giảm về tối đa một ứng viên trong cách làm tròn lên này.

Nếu ban đầu đã có \(n=1\), số lần **chia đôi để còn một ứng viên** là 0. Tuy nhiên, kiểm tra ứng viên cuối để biết nó có phải đáp án vẫn có thể cần **một phép so sánh**. Số bước *thu hẹp tập* và số lần *so sánh với đáp án* là hai đại lượng gần nhau nhưng không luôn bằng nhau.

### 5.2. Không phải cứ có vòng lặp là \(O(\log n)\)

Xét ba vòng lặp:

```python
# Tuyến tính: giảm 1 sau mỗi bước
x = n
while x > 0:
    x -= 1

# Logarit: giảm còn khoảng một nửa sau mỗi bước
x = n
while x > 1:
    x //= 2

# Logarit: tăng gấp đôi sau mỗi bước
x = 1
while x < n:
    x *= 2
```

Vòng đầu thực hiện \(n\) lần nên là \(O(n)\). Hai vòng sau thực hiện khoảng \(\log_2 n\) lần khi \(n\ge1\) nên là \(O(\log n)\). Ta phải xem **biến điều khiển thay đổi thế nào**, không chỉ nhìn vào sự xuất hiện của vòng lặp.

Với vòng lặp giảm bằng phép chia nguyên `x //= 2`, khi \(n\ge1\), số vòng bằng \(\lfloor\log_2 n\rfloor\); riêng vòng tăng gấp đôi từ 1 tới ít nhất \(n\) thực hiện \(\lceil\log_2 n\rceil\) lần. Hai con số có thể khác nhau một bước vì điều kiện dừng và cách làm tròn.

## 6. Tìm kiếm nhị phân: biến phép chia đôi thành thuật toán

**Tìm kiếm nhị phân** (*binary search*) tìm một giá trị trong **dãy đã sắp xếp** bằng cách so sánh giá trị cần tìm với phần tử giữa, rồi loại bỏ nửa không thể chứa kết quả.

Giả sử mảng tăng dần:

```text
Chỉ số:  0    1    2    3    4    5    6    7
Giá trị: 3    7   12   18   25   31   44   50

Tìm 31:
  So sánh với 25 (vị trí 4) -> 31 lớn hơn, bỏ vị trí 0..4.
  So sánh với 44 (vị trí 6) -> 31 nhỏ hơn, bỏ vị trí 6..7.
  So sánh với 31 (vị trí 5) -> tìm thấy.
```

Mỗi lần so sánh với phần tử giữa, thuật toán có thể kết luận cả một khoảng không cần tìm nữa **nhờ giả định mảng đã sắp xếp**.

### 6.1. Cài đặt Python với khoảng nửa mở

Trong đoạn mã sau, ta giữ vùng ứng viên theo khoảng chỉ số \([left,right)\), nghĩa là **bao gồm `left` nhưng không bao gồm `right`**:

```python
def tim_nhi_phan(a: list[int], target: int) -> int | None:
    """Trả về chỉ số của một phần tử bằng target, hoặc None.

    Tiền điều kiện: a đã được sắp xếp không giảm.
    """
    left = 0
    right = len(a)

    while left < right:
        mid = left + (right - left) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return None


du_lieu = [3, 7, 12, 18, 25, 31, 44, 50]
assert tim_nhi_phan(du_lieu, 31) == 5
assert tim_nhi_phan(du_lieu, 19) is None
assert tim_nhi_phan([], 19) is None
```

**Tại sao công thức tính giữa lại là `left + (right - left) // 2`?** Trong Python, số nguyên không tràn theo độ rộng máy cố định, nhưng với nhiều ngôn ngữ dùng số nguyên độ rộng cố định, cách viết này giúp tránh nguy cơ tràn khi cộng trực tiếp `left + right`. Vẫn cần bảo đảm `left` và `right` hợp lệ theo kiểu dữ liệu sử dụng.

### 6.2. Vì sao thuật toán đúng?

Một cách chứng minh là dùng **bất biến vòng lặp**:

> Nếu `target` tồn tại trong mảng, thì có ít nhất một vị trí chứa nó trong khoảng ứng viên hiện tại \([left,right)\).

Ban đầu khoảng chứa toàn bộ mảng, nên bất biến đúng.

- Nếu `a[mid] == target`, trả về một chỉ số đúng.
- Nếu `a[mid] < target`, do mảng không giảm, mọi vị trí từ `left` đến `mid` có giá trị không lớn hơn `a[mid]`, nên đều nhỏ hơn `target`. Ta được quyền bỏ cả đoạn này: `left = mid + 1`.
- Nếu `a[mid] > target`, mọi vị trí từ `mid` trở đi trong khoảng hiện tại có giá trị không nhỏ hơn `a[mid]`, nên không thể là đáp án; đặt `right = mid`.

Mỗi vòng không kết thúc đều **giảm độ dài khoảng**, do đó thuật toán dừng. Nếu khoảng rỗng mà chưa tìm thấy, theo bất biến không còn vị trí nào có thể chứa giá trị cần tìm, nên trả `None` là hợp lý.

Với mảng có giá trị trùng lặp, thuật toán trả về **một vị trí bất kỳ có giá trị khớp**, không bảo đảm trả vị trí đầu tiên hay cuối cùng. Bài toán tìm biên trái/phải cần một biến thể với bất biến và điều kiện so sánh phù hợp.

### 6.3. Độ phức tạp và số phép so sánh

Với mỗi lần truy cập giữa và so sánh có chi phí \(O(1)\), vùng ứng viên giảm khoảng một nửa sau mỗi vòng. Vì vậy:

\[
\boxed{T(n)=O(\log n)}
\]

cho thời gian tìm kiếm, và \(O(1)\) bộ nhớ phụ trợ cho phiên bản lặp ở trên.

**Số vòng tối đa cụ thể:** với \(n\ge1\), trong thuật toán hiện tại, số lần xét phần tử giữa ở trường hợp xấu nhất là:

\[
\boxed{\lceil\log_2(n+1)\rceil}.
\]

| Số phần tử \(n\) | Số vòng xét phần tử giữa tối đa |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 8 | 4 |
| 100 | 7 |
| 1.000 | 10 |
| 1.000.000 | 20 |
| 1.024 | 11 |

Đừng nhầm công thức này với \(\lceil\log_2 n\rceil\) của bài toán **chia tới khi còn một ứng viên**. Thuật toán còn phải **xét ứng viên cuối**; với \(n=1\), không cần chia đôi nhưng vẫn cần một lần xét phần tử.

Số vòng ở bảng là số lần lấy phần tử giữa để xét. Một vòng có thể thực hiện cả phép kiểm tra bằng nhau và phép so sánh nhỏ hơn; vì vậy nếu đếm **từng phép toán so sánh** ở mức câu lệnh, con số có thể lớn hơn số vòng nhưng vẫn có bậc \(O(\log n)\).

### 6.4. Điều kiện để được chia đôi

Tìm kiếm nhị phân **không** tự hoạt động đúng trên một danh sách chưa sắp xếp. Nó cần:

1. Các phần tử có quan hệ so sánh nhất quán với thứ tự dùng để sắp xếp.
2. Có thể truy cập phần tử giữa hiệu quả; mảng thường hỗ trợ truy cập theo chỉ số \(O(1)\).
3. Dữ liệu được sắp xếp theo đúng khóa đang tìm và không bị thay đổi làm phá vỡ điều kiện trong quá trình tìm.

Nếu phải sắp xếp lần đầu chỉ để tìm một giá trị, chi phí sắp xếp có thể lớn hơn việc quét tuyến tính một lần. Tìm nhị phân đặc biệt hữu ích khi dữ liệu **đã có thứ tự** hoặc có **nhiều lần truy vấn** trên dữ liệu ít thay đổi.

Với danh sách liên kết, việc tìm phần tử giữa có thể tốn \(O(n)\) vì không truy cập trực tiếp theo chỉ số; đừng áp công thức \(O(\log n)\) cho toàn bộ thời gian nếu chi phí truy cập giữa không còn \(O(1)\).

## 7. Từ tìm kiếm nhị phân đến “tìm đáp án bằng nhị phân”

Ta không nhất thiết phải tìm một phần tử trong mảng. Có thể tìm **ngưỡng nhỏ nhất** thỏa một điều kiện **đơn điệu**.

Ví dụ: cần bao nhiêu bit để mã hóa ít nhất \(N\) trạng thái? Điều kiện:

\[
P(b): 2^b\ge N.
\]

Với \(N>0\), nếu \(P(b)\) đúng thì \(P(b+1)\) cũng đúng. Điều kiện này **đơn điệu theo \(b\)**, nên có thể tìm ngưỡng nhỏ nhất bằng tìm kiếm nhị phân trên miền số nguyên.

Về mặt toán học:

\[
b_{\min}=\lceil\log_2 N\rceil.
\]

Trong tình huống khác, có thể không có công thức logarit đóng. Ta vẫn dùng binary search trên đáp án khi xây được một phép kiểm tra **tính khả thi đơn điệu**.

Ví dụ, “nếu một máy xử lý được \(k\) công việc trong \(t\) giây, nó có xử lý được trong \(t+1\) giây không?” Chỉ khi điều kiện khả thi được định nghĩa hợp lý và thực sự đơn điệu, việc chia đôi miền thời gian mới có cơ sở đúng đắn.

### 7.1. Sai lầm khi bỏ qua tính đơn điệu

Giả sử \(P(x)\) đúng ở \(x=2\), sai ở \(x=3\), lại đúng ở \(x=4\). Nếu cứ coi mọi giá trị phía sau điểm đúng cũng đúng, thuật toán có thể bỏ sót đáp án. Tìm nhị phân theo ngưỡng phải dựa trên bằng chứng rằng miền có dạng:

```text
False False False ... False | True True True ... True
```

hoặc dạng ngược lại, tùy quy ước. Sự đơn điệu là điều kiện quyết định, không phải chỉ việc có thể chia khoảng số thành hai.

## 8. Cây cân bằng, phân nhánh và chỉ mục dữ liệu

Tìm nhị phân trên mảng là một cách giảm nửa số khả năng. Cấu trúc cây còn tổ chức dữ liệu thành nhiều tầng phân nhánh.

### 8.1. Cây nhị phân

Một cây nhị phân đầy đủ tới độ sâu \(h\), nếu gốc ở độ sâu 0, có tối đa:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nút, và tối đa \(2^h\) nút ở tầng sâu \(h\).

Vì số nút theo độ sâu có thể tăng theo lũy thừa 2, chiều cao cần để chứa nhiều nút trong một cây **được giữ cân bằng** thường tăng theo \(\log_2 n\).

```mermaid
flowchart TD
    R["Gốc"] --> A["Nhánh trái"]
    R --> B["Nhánh phải"]
    A --> C["Lá 1"]
    A --> D["Lá 2"]
    B --> E["Lá 3"]
    B --> F["Lá 4"]
```

Ví dụ, sau khoảng 20 mức phân nhánh nhị phân có thể phân biệt tới \(2^{20}\approx1{,}05\) triệu đường đi tới lá nếu các nhánh được sử dụng đầy đủ.

**Chú ý:** cây **không cân bằng** có thể thoái hóa thành một chuỗi dài, cao \(O(n)\). Khi đó tìm trong cây tìm kiếm nhị phân có thể mất \(O(n)\), dù tên cấu trúc có chữ “nhị phân”. Các cây cân bằng như AVL hoặc red-black duy trì ràng buộc để chiều cao là \(O(\log n)\).

### 8.2. Cây nhiều nhánh và chỉ mục cơ sở dữ liệu

Trong bộ nhớ ngoài, việc đọc một trang dữ liệu từ ổ lưu trữ thường đắt hơn vài phép so sánh trong CPU. Vì thế hệ quản trị cơ sở dữ liệu thường dùng cấu trúc chỉ mục cây nhiều nhánh, chẳng hạn **B-tree/B+ tree**.

Nếu mỗi bước chọn được trong khoảng \(B\) nhánh với \(B>1\), chiều cao lý tưởng để phân biệt \(n\) trường hợp có dạng:

\[
h\approx\log_B n.
\]

Ví dụ lý tưởng với \(B=100\) và \(n=1.000.000\):

\[
100^3=1.000.000,
\]

nên chỉ khoảng ba tầng phân nhánh có thể đủ về mặt số lượng đường đi. **Đây không phải dự đoán chính xác rằng mọi truy vấn cơ sở dữ liệu cần đúng ba lần đọc đĩa**: chiều cao thực phụ thuộc dung lượng trang, độ đầy nút, khóa, cấu trúc lá, bộ nhớ đệm và kế hoạch truy vấn.

Logarit giải thích xu hướng chiều cao tăng chậm, còn hiệu năng thực phải đo trên hệ quản trị và dữ liệu cụ thể.

## 9. Lũy thừa và mã hóa thông tin

### 9.1. Số bit tối thiểu và lượng thông tin

Nếu có \(N\) khả năng **đều có thể xảy ra** và muốn phân biệt chúng, một lựa chọn trong \(N\) khả năng tương ứng với khoảng:

\[
\log_2 N
\]

**bit thông tin** theo mô hình các khả năng đồng xác suất.

Ví dụ, một đồng xu công bằng có hai kết quả cho 1 bit thông tin mỗi lần tung. Ba lần tung độc lập tạo \(2^3=8\) chuỗi có cùng xác suất, tương ứng với 3 bit.

Nếu các kết quả **không đồng xác suất**, không thể chỉ nhìn số lượng kết quả rồi kết luận mỗi kết quả mang lượng thông tin như nhau. Trong lý thuyết thông tin, với các xác suất \(p_i>0\), entropy Shannon là:

\[
H(X)=-\sum_i p_i\log_2 p_i.
\]

Các kết quả có xác suất bằng 0 đóng góp 0 theo quy ước giới hạn \(0\log 0=0\). Với \(N\) kết quả đồng xác suất \(p_i=1/N\), ta thu được:

\[
H(X)=\log_2 N.
\]

Entropy là **lượng thông tin trung bình theo mô hình xác suất**, không đồng nghĩa độ dài của mọi mã thực tế, không mô tả đầy đủ ý nghĩa của một thông điệp và không tự bảo đảm tính bí mật.

### 9.2. Mã cố định và mã có độ dài thay đổi

Nếu 5 trạng thái được gán các mã **độ dài cố định**, cần ít nhất:

\[
\lceil\log_2 5\rceil=3\text{ bit}.
\]

Có 8 mã 3 bit, trong đó có thể dành 5 mã cho 5 trạng thái và 3 mã còn lại chưa dùng.

Nếu một số trạng thái xuất hiện thường xuyên hơn, có thể sử dụng mã **độ dài thay đổi** để giảm số bit trung bình, miễn là thiết kế cho phép giải mã không nhập nhằng và có cấu trúc phù hợp. Ví dụ, mã tiền tố (*prefix code*) không để một mã hoàn chỉnh là tiền tố của mã khác, giúp ghép chuỗi mã và giải mã tuần tự.

Giảm độ dài trung bình phụ thuộc xác suất xuất hiện, chi phí lưu bảng mã và nhiều yếu tố khác. Không thể mã hóa **mọi** chuỗi tùy ý thành chuỗi ngắn hơn bằng một phép mã hóa một-một mà vẫn khôi phục đầy đủ: đó là hệ quả của nguyên lý đếm số chuỗi đầu vào/đầu ra.

### 9.3. Số bit không tự bảo đảm độ an toàn

Một bộ mã có thể có \(2^{128}\) giá trị khác nhau về mặt lý thuyết. Điều đó **không đủ** để kết luận mã truy cập an toàn nếu người dùng chỉ chọn những chuỗi dễ đoán, nguồn ngẫu nhiên kém hoặc hệ thống làm lộ mã qua lỗi xử lý.

Logarit và số lượng khả năng cung cấp cách tính **không gian tìm kiếm**, nhưng độ khó đoán thực tế phụ thuộc phân bố giá trị, thông tin kẻ tấn công biết, giới hạn thử và nhiều thuộc tính hệ thống.

## 10. Tăng theo hàm mũ và tăng theo logarit: hai chiều ngược nhau

Hai quan hệ thường gặp:

\[
f(n)=2^n \quad\text{và}\quad g(n)=\log_2 n.
\]

- \(2^n\) **tăng rất nhanh** theo \(n\): tăng \(n\) thêm 1 làm số khả năng nhân đôi.
- \(\log_2 n\) **tăng rất chậm** theo \(n\): nhân đôi \(n\) chỉ tăng logarit thêm 1.

| \(n\) | \(n\) | \(\log_2 n\) xấp xỉ | \(2^n\) |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 2 |
| 2 | 2 | 1 | 4 |
| 4 | 4 | 2 | 16 |
| 8 | 8 | 3 | 256 |
| 10 | 10 | 3,32 | 1.024 |
| 16 | 16 | 4 | 65.536 |
| 20 | 20 | 4,32 | 1.048.576 |

Các cột này không phải chi phí của một thuật toán cụ thể; chúng cho thấy tốc độ tăng toán học. Khi \(n\) lớn, khác biệt giữa \(O(\log n)\), \(O(n)\) và \(O(2^n)\) trở nên đặc biệt quan trọng.

### 10.1. Tại sao duyệt mọi tập con thường là hàm mũ?

Cho \(n\) phần tử. Mỗi phần tử có hai lựa chọn: **thuộc tập con** hoặc **không thuộc tập con**. Có tổng cộng:

\[
2^n
\]

tập con khác nhau, kể cả tập rỗng và toàn bộ tập.

Nếu thuật toán cần xét **tất cả tập con**, số trường hợp đã là \(2^n\) trước khi tính chi phí xử lý mỗi trường hợp. Khi tăng từ \(n=20\) lên \(n=30\), số tập con tăng:

\[
\frac{2^{30}}{2^{20}}=2^{10}=1024\text{ lần}.
\]

Đó là **bùng nổ tổ hợp**. Một số bài toán có thể tránh duyệt hết nhờ cấu trúc, quy hoạch động, cắt tỉa hoặc phương pháp khác; không nên mặc định mọi bài toán liên quan tới tập con đều cần \(O(2^n)\).

### 10.2. So sánh các bậc độ phức tạp

| Dạng tăng | Ví dụ | Trực giác |
| --- | --- | --- |
| \(O(1)\) | Đọc một phần tử mảng theo chỉ số hợp lệ. | Không phụ thuộc vào độ dài mảng theo mô hình truy cập ngẫu nhiên. |
| \(O(\log n)\) | Tìm nhị phân trên mảng có thứ tự. | Mỗi bước giảm không gian tìm theo tỷ lệ cố định. |
| \(O(n)\) | Quét toàn bộ danh sách. | Thêm một phần tử có thể cần thêm một thao tác. |
| \(O(n\log n)\) | Một số thuật toán sắp xếp dựa trên so sánh, như merge sort. | Nhiều tầng chia đôi, mỗi tầng làm tổng cộng \(O(n)\) công việc. |
| \(O(n^2)\) | So sánh mọi cặp phần tử trong một thuật toán đơn giản. | Số cặp tăng theo bậc hai. |
| \(O(2^n)\) | Liệt kê mọi tập con của \(n\) phần tử. | Thêm một phần tử làm số trường hợp nhân đôi. |

Big O mô tả **cận trên tăng trưởng tiệm cận** trong mô hình chi phí và phạm vi đã nêu, không phải số giây hay số bước chính xác cho mọi đầu vào. Hai thuật toán có cùng Big O vẫn có thể khác nhau nhiều vì hằng số, cấu trúc dữ liệu, bộ nhớ đệm và chi phí truy xuất.

### 10.3. Logarit xuất hiện trong chia để trị

Một thuật toán chia một bài toán thành hai bài toán con cỡ khoảng \(n/2\), rồi giải và ghép kết quả. Ví dụ, với **merge sort**:

```text
Kích thước n
  ├─ n/2
  │   ├─ n/4
  │   └─ n/4
  └─ n/2
      ├─ n/4
      └─ n/4
```

Số tầng chia khoảng \(\log_2 n\). Nếu tổng công việc **ghép** ở mỗi tầng là \(O(n)\), tổng thời gian khoảng \(O(n\log n)\).

**Không phải** mọi thuật toán chia đôi đều chỉ mất \(O(\log n)\): tìm nhị phân chọn **một** nửa để xử lý tiếp, còn merge sort xử lý **cả hai** nửa và tốn công ghép. Muốn suy luận độ phức tạp, phải đếm số nhánh được giải và công việc ở từng tầng.

## 11. Lũy thừa nhanh: logarit còn giúp tính toán số mũ

Ta cần tính \(a^k\) với \(k\) là số nguyên không âm. Nhân \(a\) liên tục \(k\) lần cần \(O(k)\) phép nhân. Nhưng có thể dùng:

\[
a^{2m}=(a^m)^2,\qquad
a^{2m+1}=a\,(a^m)^2.
\]

Vì số mũ được chia đôi qua mỗi bước, ta có thuật toán **bình phương và nhân** (*exponentiation by squaring*).

```python
def luy_thua_nhanh(a: int, k: int) -> int:
    """Tính a**k với k nguyên không âm."""
    if k < 0:
        raise ValueError("Số mũ phải không âm")

    ket_qua = 1
    co_so = a
    so_mu = k

    while so_mu > 0:
        if so_mu % 2 == 1:
            ket_qua *= co_so
        co_so *= co_so
        so_mu //= 2

    return ket_qua


assert luy_thua_nhanh(2, 10) == 1024
assert luy_thua_nhanh(3, 5) == 243
assert luy_thua_nhanh(7, 0) == 1
```

Số vòng lặp chỉ là \(O(\log(k+1))\), thay vì \(O(k)\) của cách nhân từng bước. **Giới hạn của nhận định:** đây là số phép nhân theo mô hình mỗi phép nhân có chi phí hằng. Khi kết quả là số nguyên cực lớn, mỗi phép nhân số lớn có chi phí tăng theo số bit của toán hạng; thời gian chạy thực tế phải tính thêm chi phí số học đa chính xác.

Với số mũ và số nguyên rất lớn, cách thực hiện trong các ngôn ngữ và thư viện số có thể dùng các thuật toán khác. Mục tiêu ví dụ là minh họa nguyên tắc **giảm số mũ bằng chia đôi**.

## 12. Tính logarit và số bit trong chương trình

### 12.1. Logarit bằng số thực và sai số

Python cung cấp `math.log2(x)` để tính logarit cơ số 2 dưới dạng số thực. Ví dụ:

```python
import math

print(math.log2(1024))  # 10.0
print(math.log2(10))    # xấp xỉ 3.321928
```

Tuy nhiên, khi cần **số bit chính xác cho một số nguyên rất lớn**, nên ưu tiên phép tính số nguyên thay vì làm tròn kết quả dấu phẩy động. Sai số làm tròn gần lũy thừa của 2 có thể dẫn tới số bit sai nếu dùng `ceil(log2(...))` một cách bất cẩn.

### 12.2. `bit_length()` và công thức số nguyên chính xác

Trong Python, với số nguyên không âm \(x\), `x.bit_length()` trả số bit cần thiết để biểu diễn \(x\) ở dạng nhị phân không dấu; với `x=0`, kết quả là 0.

```python
def bit_cho_so_trang_thai(n: int) -> int:
    """Số bit tối thiểu để đặt mã cố định cho n trạng thái."""
    if n < 1:
        raise ValueError("Số trạng thái phải dương")
    return (n - 1).bit_length()


assert bit_cho_so_trang_thai(1) == 0
assert bit_cho_so_trang_thai(8) == 3
assert bit_cho_so_trang_thai(9) == 4
assert bit_cho_so_trang_thai(1_000_000) == 20

assert (255).bit_length() == 8
assert (256).bit_length() == 9
```

Vì \(n-1\) là **mã lớn nhất** trong tập mã \(0,1,\ldots,n-1\), công thức `(n - 1).bit_length()` đúng bằng \(\lceil\log_2 n\rceil\) cho \(n\ge1\), và không phụ thuộc sai số dấu phẩy động.

Đối với một định dạng truyền dữ liệu, kết quả 0 bit ở \(n=1\) có thể không đủ: định dạng phải quy định ít nhất bao nhiêu byte, cách nhận biết thông điệp và cách ghép các trường. **Cận dưới lý thuyết** khác với **kích thước bản ghi thực tế**.

### 12.3. Không nhầm logarit với độ rộng kiểu dữ liệu

Nếu một chương trình có tối đa 300 trạng thái, ta suy ra cần 9 bit để phân biệt theo cách mã hóa cố định tối thiểu. Nhưng nếu nền tảng chỉ cung cấp kiểu số nguyên 8, 16, 32, 64 bit, nhà phát triển có thể chọn 16 bit hoặc một cấu trúc mã hóa khác.

Ngoài ra, việc lưu cùng một mã trong JSON, cơ sở dữ liệu, một tệp văn bản hay giao thức nhị phân có thể tốn dung lượng khác nhau vì mỗi định dạng có quy tắc biểu diễn riêng.

## 13. Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Logarit là một kiểu phép chia.” | Logarit hỏi **số mũ cần có**, dù thường xuất hiện khi số lượng được chia theo tỷ lệ. |
| “Tìm nhị phân luôn mất đúng \(\log_2 n\) bước.” | Số vòng nguyên phải xét làm tròn, điều kiện dừng, số phần tử và việc có tìm thấy hay không. |
| “Tìm nhị phân chạy trên danh sách bất kỳ.” | Dữ liệu phải có thứ tự theo khóa và truy cập phần tử giữa hiệu quả để đạt chi phí đã nêu. |
| “Mọi thuật toán chia đôi đều \(O(\log n)\).” | Nếu xử lý cả hai nửa, như merge sort, tổng chi phí còn phụ thuộc công việc trên các nhánh. |
| “\(2^b\) là số giá trị của kiểu số nguyên có dấu từ 0 trở lên.” | \(2^b\) là tổng mẫu bit; cách phân bổ cho số âm, số dương và giá trị đặc biệt do quy tắc biểu diễn quyết định. |
| “\(O(\log n)\) nghĩa là chạy tức thời với mọi dữ liệu.” | Logarit tăng chậm, nhưng thời gian thực còn có chi phí mỗi bước, bộ nhớ, truy xuất lưu trữ và mạng. |
| “Một ký tự Unicode luôn bằng 8 bit.” | Mã hóa văn bản thực tế, như UTF-8, dùng số byte khác nhau cho các điểm mã; một ký tự hiển thị có thể gồm nhiều điểm mã. |
| “\(\log_2 0=0\).” | Logarit của 0 không xác định trong số thực. |
| “Độ dài 128 bit luôn đồng nghĩa an toàn 128 bit.” | Cần xem phân bố mã, chất lượng ngẫu nhiên và mô hình tấn công, không chỉ tổng số mã có thể có. |
| “Đổi cơ số logarit làm thay đổi bậc Big O.” | Với cơ số cố định \(>1\), logarit khác cơ số chỉ khác hệ số nhân hằng. |

## 14. Bài tập áp dụng và đáp án định hướng

### Bài 1 — Chọn độ dài mã

Một hệ thống có 300 loại trạng thái. Muốn gán mã nhị phân độ dài cố định, cần ít nhất bao nhiêu bit?

**Lời giải:** vì \(2^8=256<300\le512=2^9\), cần:

\[
\lceil\log_2 300\rceil=9\text{ bit}.
\]

8 bit thiếu 44 mã; 9 bit có 512 mẫu, đủ để gán 300 mã khác nhau.

### Bài 2 — Mở rộng số lượng

Một mã 10 bit có bao nhiêu khả năng? Muốn tăng gấp đôi số khả năng thì cần thêm bao nhiêu bit?

**Lời giải:** \(2^{10}=1.024\) mẫu. Thêm 1 bit tạo \(2^{11}=2.048\) mẫu, gấp đôi. Với mã có độ dài cố định, thêm \(k\) bit làm số mẫu tăng \(2^k\) lần.

### Bài 3 — Số vòng chia đôi

Đang có 1.000 ứng viên, mỗi bước chỉ giữ tối đa \(\lceil n/2\rceil\) ứng viên. Hỏi ít nhất bao nhiêu bước để còn tối đa một?

**Lời giải:** \(\lceil\log_2 1000\rceil=10\) bước, vì \(2^9=512<1000\le2^{10}=1024\). Trong thuật toán cụ thể, phải kiểm tra thêm điều kiện làm tròn và cách xác định ứng viên cuối.

### Bài 4 — So sánh tìm tuyến tính và tìm nhị phân

Có một triệu bản ghi được sắp theo mã. Mỗi lần tra cứu là tìm chính xác một mã.

1. Tìm tuyến tính có thể cần kiểm tra bao nhiêu phần tử ở trường hợp xấu nhất?
2. Tìm nhị phân theo chương trình ở mục 6 có thể xét phần tử giữa tối đa bao nhiêu lần?
3. Vì sao không thể chỉ từ hai số ấy suy ra thời gian thực tế?

**Lời giải:** (1) Tới 1.000.000 phần tử. (2) \(\lceil\log_2(1.000.000+1)\rceil=20\) lần xét phần tử giữa. (3) Chi phí truy cập, điều kiện dữ liệu đã sắp, CPU, bộ nhớ, I/O, mạng và tổ chức lưu trữ còn ảnh hưởng thời gian.

### Bài 5 — Tính chiều cao của một cây

Một cây nhị phân có tối đa \(2^h\) lá ở độ sâu \(h\) (gốc ở độ sâu 0). Muốn có ít nhất 1.000 lá khác nhau ở tầng sâu nhất, cần \(h\) nhỏ nhất bằng bao nhiêu?

**Lời giải:** \(h=\lceil\log_2 1000\rceil=10\). Nhưng **khả năng chứa** 1.000 lá không bảo đảm cây thực sự cân bằng hoặc các lá ở cùng một độ sâu.

### Bài 6 — Độ phức tạp của các vòng lặp

Xác định bậc số vòng:

```python
# A
i = 1
while i < n:
    i *= 2

# B
j = n
while j > 0:
    j -= 1

# C
k = n
while k > 1:
    k //= 2
```

**Lời giải:** A là \(O(\log n)\), B là \(O(n)\), C là \(O(\log n)\) với \(n\) nguyên dương; cụ thể A có \(\lceil\log_2 n\rceil\) vòng, B có \(n\) vòng, C có \(\lfloor\log_2 n\rfloor\) vòng. Với \(n=0\), A và C không chạy; không dùng \(\log_2 0\) để tính.

### Bài 7 — Lỗi tìm nhị phân

Đoạn mã sau có thể sai ở đâu?

```python
def tim_sai(a, x):
    left, right = 0, len(a)
    while left < right:
        mid = (left + right) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid       # Có vấn đề
        else:
            right = mid
    return None
```

**Lời giải:** khi `a[mid] < x`, phần tử ở `mid` đã được chứng minh không bằng `x`, nên phải bỏ nó bằng `left = mid + 1`. Gán `left = mid` có thể khiến khoảng không giảm và vòng lặp không kết thúc, ví dụ với mảng `[1, 3]` và `x=2`. Việc chứng minh thuật toán đúng phải xét **bất biến và tính dừng**, không chỉ kết quả trên vài ví dụ.

### Bài 8 — Phân biệt hàm mũ và logarit

Một thuật toán duyệt tất cả tập con của \(n\) phần tử. Nếu tăng số phần tử từ 15 lên 20 thì số tập con tăng bao nhiêu lần? Nếu tìm nhị phân trong mảng tăng từ \(2^{15}\) lên \(2^{20}\) phần tử, số bước tối đa tăng như thế nào?

**Lời giải:** số tập con tăng \(2^{20}/2^{15}=2^5=32\) lần. Với mảng có \(2^{15}\) phần tử, số vòng xét giữa tối đa là 16; với \(2^{20}\) phần tử là 21, tăng **5 vòng**. Quy mô dữ liệu nhân 32 nhưng số bước logarit chỉ cộng 5.

### Bài 9 — Miền xác định và làm tròn

Xét biểu thức \(\lceil\log_2 N\rceil\). Điều gì xảy ra khi \(N=0\), \(N=1\) và \(N=257\)?

**Lời giải:** \(N=0\) không thuộc miền của logarit số thực và không mô tả một tập mã có trạng thái cần phân biệt; cần đặc tả riêng. \(N=1\) cho 0 bit theo cận dưới toán học. \(N=257\) cho 9 bit vì \(256<257\le512\).

## 15. Bảng kiểm áp dụng vào bài toán mới

Khi gặp lũy thừa hoặc logarit trong lập trình, hãy đặt các câu hỏi:

1. **Đại lượng nào được nhân hoặc chia theo tỷ lệ?** Số khả năng, số phần tử chưa xét, độ rộng khoảng, số bit, hay chiều cao cây?
2. **Cơ số nào đúng?** Chia đôi là cơ số 2; phân thành \(B\) nhóm lý tưởng là cơ số \(B\).
3. **Miền giá trị và điều kiện đầu vào là gì?** Có \(n=0\), số âm, giá trị thiếu hoặc kiểu dữ liệu không hỗ trợ phép tính không?
4. **Cần làm tròn lên hay xuống?** Số bước và số bit phải là số nguyên; dấu ngoặc và điều kiện dừng ảnh hưởng kết quả.
5. **Đang đếm khả năng hay đếm giá trị lớn nhất?** \(\lceil\log_2 N\rceil\) cho \(N\) khả năng khác với \(\lfloor\log_2 x\rfloor+1\) cho giá trị dương \(x\).
6. **Có điều kiện tiền đề cho tìm nhị phân không?** Dữ liệu có thứ tự, truy cập giữa nhanh và tiêu chí quyết định đúng?
7. **Mỗi bước tốn bao nhiêu công việc?** Chia đôi một nhánh khác với giải cả hai nhánh.
8. **Đây là cận dưới thông tin hay dung lượng triển khai?** Mã thực tế còn phụ thuộc giao thức, định dạng, chỉ mục và siêu dữ liệu.
9. **Kết luận Big O có phản ánh mục đích đo không?** Phải kiểm tra thêm bộ nhớ, chi phí I/O, mạng, phân bố dữ liệu và hiệu năng thực tế.

## 16. Tổng kết

Hai phép toán có quan hệ ngược:

\[
\boxed{a^k=N\quad\Longleftrightarrow\quad k=\log_a N}
\quad (a>0,\ a\ne1,\ N>0).
\]

Trong khoa học máy tính, cơ số 2 đặc biệt hữu ích:

- **Lũy thừa \(2^b\):** đếm số mẫu của \(b\) bit, số nhánh hoặc số cách chọn khi mỗi bước có hai khả năng.
- **Logarit \(\log_2 N\):** suy ra số bit cần phân biệt \(N\) khả năng, số tầng phân nhánh hoặc số bước thu hẹp một không gian tìm kiếm.
- **Tìm nhị phân \(O(\log n)\):** nhanh vì mỗi bước loại bỏ một phần lớn ứng viên nhờ **tính có thứ tự** của dữ liệu.
- **Thuật toán hàm mũ \(O(2^n)\):** trở nên tốn kém rất nhanh nếu phải xét toàn bộ tổ hợp; tăng số đầu vào thêm một đơn vị có thể làm số trường hợp nhân đôi.
- **Cấu trúc dữ liệu cân bằng và mã hóa:** dùng các nguyên lý đếm, phân nhánh và logarit để đưa ra cận lý thuyết, sau đó kiểm tra điều kiện triển khai thực tế.

Khi gặp một thuật toán hoặc định dạng mới, hãy hỏi: **“Quy mô tăng hoặc giảm theo phép nhân nào? Cần bao nhiêu bước để đạt ngưỡng? Và phép tính logarit này đang dựa trên những giả định nào?”**. Trả lời được ba câu đó giúp chuyển từ việc nhớ công thức sang hiểu cách chương trình thực sự sử dụng toán học.
