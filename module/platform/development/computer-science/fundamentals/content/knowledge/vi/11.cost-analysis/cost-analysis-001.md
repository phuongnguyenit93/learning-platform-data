# Kích thước đầu vào và mô hình đếm phép toán

Hai thuật toán cùng xử lý “một số nguyên” không nhất thiết có chi phí như nhau: số `7` và số có một triệu chữ số là hai đối tượng khác hẳn nhau về lượng dữ liệu cần biểu diễn. Ngược lại, khi tìm kiếm trong danh sách 10.000 phần tử, số lượng phần tử thường là thước đo hữu ích hơn giá trị lớn nhất xuất hiện trong danh sách. Muốn nói một thuật toán “nhanh”, “chậm” hay “có độ phức tạp \(O(n)\)”, trước hết phải trả lời:

> **\(n\) là kích thước của cái gì, và mỗi phép toán được tính chi phí như thế nào?**

Nếu trả lời sai hai câu hỏi này, một phép phân tích có thể trông chặt chẽ về mặt đại số nhưng không phản ánh chương trình cần thực hiện bao nhiêu công việc.

Đây là bài học **“Kích thước đầu vào và mô hình đếm phép toán”** trong chương **Phân tích chi phí** thuộc học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung đặt nền để phân tích thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời liên hệ cách biểu diễn thông tin với chi phí thực thi trong hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **kích thước đầu vào** phù hợp cho mảng, chuỗi, số nguyên, ma trận, đồ thị và dữ liệu nhiều tham số.
2. Phân biệt **giá trị đầu vào** với **độ dài biểu diễn** của đầu vào.
3. Chọn **phép toán cơ bản** và mô hình chi phí rõ ràng, thay vì chỉ nói chung chung “đếm mỗi dòng một lần”.
4. Tính số lần thực hiện thao tác trong vòng lặp tuần tự, lồng nhau, có cận phụ thuộc biến ngoài, vòng lặp nhân/chia và đệ quy.
5. Phân biệt hàm chi phí trên **một đầu vào cụ thể** với chi phí trường hợp tốt nhất, xấu nhất và trung bình ở cùng kích thước.
6. Hiểu ý nghĩa và giới hạn của các ký hiệu \(O\), \(\Theta\), \(\Omega\).
7. Nhận ra những chi phí bị ẩn: sao chép mảng, so sánh chuỗi, số nguyên nhiều bit, truy cập đĩa, truy vấn cơ sở dữ liệu và truyền dữ liệu qua mạng.
8. Trình bày một bản phân tích chi phí có **giả định, phép đếm và kết luận** nhất quán.

## 2. Kích thước đầu vào không phải lúc nào cũng là một số \(n\)

Khi đo chi phí thuật toán, ta cần chọn một hoặc nhiều đại lượng mô tả quy mô công việc. Trong nhiều thuật toán xử lý dãy, \(n\) là **số phần tử**. Nhưng đó không phải định nghĩa phổ quát.

| Dữ liệu đầu vào | Thước đo thường dùng | Điều cần xác định thêm |
|---|---|---|
| Danh sách, mảng | \(n\): số phần tử | Phần tử có kích thước và chi phí xử lý cố định không? |
| Chuỗi | \(n\): số ký tự, code point hoặc byte | Cách mã hóa, phép truy cập và quy tắc “ký tự” |
| Số nguyên | \(b\): số bit biểu diễn | Không nhầm độ lớn số nguyên với độ dài bit |
| Hai danh sách | \(n,m\): hai độ dài | Không tự giả định \(n=m\) |
| Ma trận | \(r,c\): số hàng, số cột | Ma trận đặc hay thưa; chi phí truy cập |
| Đồ thị | \(V\): số đỉnh, \(E\): số cạnh | Đồ thị có hướng/vô hướng, cách lưu |
| Bảng dữ liệu | \(N\): số hàng, \(w\): độ rộng bản ghi | Chỉ mục, chọn lọc, I/O, kích thước kết quả |
| Tệp dữ liệu | \(B\): số byte | Số lần đọc, kích thước khối, định dạng nén |
| Mạng | \(B\): số byte, \(M\): số thông điệp | Độ trễ, băng thông và chính sách truyền |
| Bài toán nhiều chiều | \(n_1,n_2,\ldots,n_k\) | Quan hệ giữa các chiều có được bảo đảm không? |

Một biến kích thước chỉ hữu ích khi nói rõ **nó đo điều gì** và **các giả định về đơn vị dữ liệu**.

### 2.1. Đầu vào cụ thể và kích thước của đầu vào

Ký hiệu \(x\) là một đầu vào cụ thể, và \(s(x)\) là kích thước đầu vào đó theo thước đo đã chọn. Khi đó:

\[
s:\mathcal{I}\longrightarrow\mathbb{N},
\]

trong đó \(\mathcal{I}\) là miền đầu vào hợp lệ.

Ví dụ với danh sách:

\[
x=[4,8,1,8],\qquad s(x)=4.
\]

Hai danh sách `[4,8,1,8]` và `[8,8,8,8]` đều có kích thước 4, nhưng một thuật toán tìm kiếm có thể thực hiện số phép so sánh khác nhau tùy mục tiêu cần tìm và vị trí xuất hiện của nó.

Do đó **kích thước giống nhau không đồng nghĩa chi phí chạy giống nhau**. Đây là lý do cần phân biệt hàm chi phí \(C(x)\) theo đầu vào cụ thể với các hàm chi phí được tóm tắt theo kích thước.

### 2.2. Giá trị số nguyên không phải số bit

Nếu \(N\) là số nguyên dương, số bit tối thiểu để biểu diễn \(N\) bằng nhị phân không dấu là:

\[
b(N)=\lfloor\log_2 N\rfloor+1.
\]

Với \(N=0\), theo quy ước biểu diễn không dấu tối thiểu cần một bit `0`.

Ví dụ:

| Giá trị \(N\) | Dạng nhị phân | Số bit |
|---:|---|---:|
| 7 | `111` | 3 |
| 8 | `1000` | 4 |
| 255 | `11111111` | 8 |
| 256 | `100000000` | 9 |

Một thuật toán dùng \(N\) vòng lặp có thể thực hiện \(\Theta(N)\) bước, nhưng **theo độ dài bit đầu vào** \(b\), điều này có thể là \(\Theta(2^b)\) trong trường hợp \(N\) gần \(2^b\).

Đây là khác biệt nền tảng trong phân tích bài toán số học: **“tuyến tính theo giá trị \(N\)” có thể là mũ theo độ dài biểu diễn của chính \(N\)**.

### 2.3. Hai hoặc nhiều kích thước độc lập

Giả sử duyệt mọi cặp \((a_i,b_j)\) của hai danh sách dài \(n\) và \(m\). Số cặp là:

\[
n\times m,
\]

không nhất thiết là \(n^2\).

Chỉ có thể viết \(\Theta(n^2)\) khi **đã biết** hai danh sách có kích thước bằng nhau hoặc cùng tăng với quan hệ thích hợp. Nếu \(n=10^6\) và \(m=2\), \(\Theta(nm)=\Theta(n)\) khi coi \(m\) là hằng số; nếu cả hai cùng tăng, phải giữ hai tham số.

Việc dùng ký hiệu một biến \(N=n+m\) có thể thuận tiện trong một số bài toán, nhưng không thể tùy tiện thay \(\Theta(nm)\) bằng \(\Theta(N^2)\) theo cả hai chiều: \(nm\) có thể rất nhỏ so với \((n+m)^2\) khi một danh sách ngắn hơn nhiều.

## 3. Mô hình đếm phép toán: từ mã nguồn tới công thức

Thời gian thực thi đo bằng giây chịu ảnh hưởng của CPU, trình biên dịch, bộ nhớ đệm, hệ điều hành, bộ thu gom rác, độ tải hệ thống, ổ đĩa và mạng. Phân tích thuật toán thường bắt đầu bằng một **mô hình trừu tượng**, gán chi phí cho những thao tác được chọn.

### 3.1. Một công thức đếm tổng quát

Giả sử thuật toán có các loại thao tác \(1,\ldots,k\). Với đầu vào \(x\):

- \(N_i(x)\) là **số lần** thực hiện thao tác loại \(i\).
- \(c_i(x)\) là **chi phí** một lần thực hiện loại \(i\) trong mô hình đã chọn, hoặc giá trị chi phí thích hợp nếu mọi lần cùng loại có chi phí như nhau.

Khi đó có thể mô hình hóa tổng chi phí:

\[
C(x)=\sum_{i=1}^{k} c_i(x)N_i(x).
\]

Nếu mỗi lần gọi có chi phí thay đổi, cần viết tổng chi phí của **từng lần gọi**, hoặc thêm thông tin cho \(c_{i,j}(x)\). Công thức trên là công cụ tư duy, không phải mặc định mọi thao tác đều có chi phí hằng số.

Trong mô hình **unit-cost** đơn giản, một số phép toán cơ bản được gán giá trị \(1\), ví dụ một phép so sánh số nguyên máy, một phép gán, một lần tăng chỉ số. Khi ấy tổng số phép toán cơ bản là một ước lượng chi phí.

### 3.2. Cần chọn “phép toán cơ bản” trước khi đếm

Với thuật toán tìm kiếm:

~~~python
def find_first(a: list[int], target: int) -> int:
    for i in range(len(a)):
        if a[i] == target:
            return i
    return -1
~~~

Ta có thể chọn **một lần so sánh `a[i] == target`** làm phép toán cần đếm. Lý do: số lần so sánh phản ánh phần công việc chính, dễ phân tích và cùng cơ sở khi so sánh các thuật toán tìm kiếm.

Đây **không** phải phép đếm từng lệnh máy. Một lần so sánh bao gồm truy cập mảng, đọc giá trị, so sánh và có thể phát sinh các thao tác ngầm của ngôn ngữ. Phân tích dựa vào mô hình giả định chi phí của các thao tác ấy bị chặn bởi một hằng số phù hợp.

### 3.3. Hai mô hình quan trọng: unit-cost RAM và bit-cost

**Mô hình RAM với chi phí đơn vị** thường giả định:

- Truy cập một ô nhớ có địa chỉ hợp lệ mất chi phí hằng số.
- Phép toán cơ bản trên một **từ máy có kích thước được giả định phù hợp** mất chi phí hằng số.
- Các phép toán dài như sao chép một dãy \(n\) phần tử **không** tự nhiên trở thành \(O(1)\).

Mô hình này hữu ích cho thuật toán trên mảng, danh sách, bảng băm và nhiều cấu trúc dữ liệu.

**Mô hình chi phí bit** (*bit complexity*) quan tâm số bit cần đọc, lưu và biến đổi:

- Đọc hoặc ghi \(b\) bit cần ít nhất lượng công việc liên quan tới \(b\) trong các mô hình tuần tự.
- Cộng hai số nguyên \(b\)-bit bằng thuật toán cộng từng bit có chi phí \(O(b)\).
- Nhân, chia hoặc lấy dư trên số nguyên rất lớn thường có chi phí phụ thuộc \(b\), không phải phép toán hằng số.

Một chứng minh \(\Theta(\log N)\) **số lần chia** chưa tự là \(\Theta(\log N)\) **phép toán bit**, nếu mỗi lần chia làm việc trên số nguyên có nhiều bit.

### 3.4. Những điều không nên coi là \(O(1)\) một cách vô điều kiện

- So sánh hai chuỗi dài có thể phải đọc nhiều ký tự.
- Sao chép danh sách dài \(n\) phần tử thường tốn \(\Theta(n)\) thời gian và bộ nhớ phụ tương ứng.
- Sắp xếp một danh sách không phải một bước hằng số chỉ vì mã nguồn viết `sort()`.
- Truy vấn một bảng cơ sở dữ liệu không phải \(O(1)\) chỉ vì được gọi bằng một phương thức.
- Gửi một gói dữ liệu lớn qua mạng cần xét số byte, băng thông và độ trễ.
- Cấp phát bộ nhớ hoặc mở tệp có chi phí phụ thuộc hệ thống; khó mô tả chính xác bằng một mô hình RAM đơn giản.

Mỗi phân tích cần trả lời: **mô hình này bỏ qua chi phí nào, và sự bỏ qua đó có làm thay đổi kết luận cần dùng không?**

## 4. Ví dụ 1: đếm phép so sánh của tìm kiếm tuyến tính

Xét `find_first` trên danh sách có \(n\) phần tử.

Nếu mục tiêu xuất hiện lần đầu ở chỉ số \(j\) (bắt đầu từ 0), thuật toán thực hiện đúng:

\[
C(a,target)=j+1
\]

lần so sánh `==`.

Nếu không có mục tiêu, nó thực hiện:

\[
C(a,target)=n
\]

lần so sánh.

Nếu \(n=0\), thuật toán trả ngay và có **0 phép so sánh phần tử**. Nó vẫn cần một số thao tác điều khiển/hàm, nhưng chúng không thuộc đại lượng ta chọn đếm.

| Đầu vào \(a\), mục tiêu | \(n\) | Số so sánh `==` |
|---|---:|---:|
| `[]`, `7` | 0 | 0 |
| `[7,2,9,7]`, `7` | 4 | 1 |
| `[7,2,9,7]`, `2` | 4 | 2 |
| `[7,2,9,7]`, `9` | 4 | 3 |
| `[7,2,9,7]`, `4` | 4 | 4 |

**Kết luận:** số so sánh cho đầu vào cụ thể phụ thuộc vị trí hoặc việc có xuất hiện mục tiêu.

### 4.1. Số bước và thời gian tăng trưởng

Trong mô hình mỗi thao tác đọc/so sánh có chi phí hằng số:

- Tìm thấy ở phần tử đầu: thời gian tốt nhất \(\Theta(1)\) với \(n\ge1\).
- Không tìm thấy, hoặc mục tiêu chỉ ở cuối: thời gian trường hợp xấu nhất \(\Theta(n)\).
- Bộ nhớ phụ của cách cài đặt dùng chỉ số: \(O(1)\), không tính danh sách đầu vào.

Việc viết “tìm kiếm tuyến tính có độ phức tạp \(O(n)\)” thường nói tới **cận trên trường hợp xấu**; nó không khẳng định mọi lần chạy trên danh sách dài \(n\) đều thực hiện \(n\) phép so sánh.

### 4.2. Đếm bao nhiêu mức chi tiết là đủ?

Giả sử phiên bản vòng `while` dùng các thao tác:

~~~python
def find_first_while(a: list[int], target: int) -> int:
    i = 0
    while i < len(a):
        if a[i] == target:
            return i
        i += 1
    return -1
~~~

Trong trường hợp không tìm thấy, nếu `len(a)` và `a[i]` là thao tác hằng số theo mô hình:

- So sánh điều kiện vòng `i < n`: \(n+1\) lần.
- So sánh phần tử `a[i] == target`: \(n\) lần.
- Tăng chỉ số `i += 1`: \(n\) lần.
- Khởi tạo `i = 0`: 1 lần.
- Trả `-1`: 1 lần.

Nếu gán mỗi thao tác được liệt kê chi phí 1 thì tổng đếm là \(3n+3\) **theo đúng danh mục này**. Nếu coi `len(a)` hoặc phép truy cập là các thao tác riêng, hệ số và hằng số thay đổi. Tuy nhiên kết luận \(\Theta(n)\) của trường hợp xấu không đổi trong những mô hình mà mỗi vòng lặp có chi phí bị chặn trên/dưới bởi hằng số dương.

Đây là lý do cần **minh bạch danh mục thao tác**, chứ không cần tìm một “đáp số phép toán duy nhất” cho mọi ngôn ngữ và máy tính.

## 5. Đếm vòng lặp: đừng nhìn số dòng mã, hãy nhìn số lượt thực hiện

Một câu lệnh đặt trong vòng lặp có thể được thực hiện hàng triệu lần. Ngược lại, một đoạn mã dài có thể chỉ chạy một nhánh. Chi phí phụ thuộc **số lần thao tác thật sự xảy ra**, không phải số dòng nguồn.

### 5.1. Một vòng lặp tuyến tính

~~~python
def sum_numbers(a: list[int]) -> int:
    total = 0
    for x in a:
        total += x
    return total
~~~

Nếu \(n=|a|\), phép cộng `total += x` được thực hiện đúng \(n\) lần. Trong mô hình số nguyên máy với chi phí cộng hằng số, tổng thời gian là \(\Theta(n)\); bộ nhớ phụ là \(O(1)\).

Nếu các số nguyên có độ dài bit rất lớn, **một phép cộng** có thể không hằng số. Khi đó cần bổ sung độ dài bit của các toán hạng và tổng trung gian. Vì vậy \(\Theta(n)\) ở trên gắn với **mô hình chi phí** đã nêu.

### 5.2. Hai vòng lặp liên tiếp: cộng, không nhân

~~~python
for i in range(n):
    do_first(i)

for j in range(n):
    do_second(j)
~~~

Mỗi lời gọi `do_first` và `do_second` chạy \(n\) lần; tổng là \(2n\). Nếu cả hai mất thời gian hằng số và \(n\) biến thiên:

\[
T(n)=an+bn+c=\Theta(n).
\]

Hai vòng lặp **liên tiếp** không tạo chi phí \(\Theta(n^2)\). Cần tính tổng số lượt của các đoạn chạy liên tiếp.

Với hai độ dài \(n,m\), ta có:

\[
T(n,m)=\Theta(n+m)
\]

khi cả hai đoạn thật sự duyệt hết dữ liệu và có chi phí dương hằng số mỗi lượt.

### 5.3. Hai vòng lặp lồng nhau: nhân số lượt

~~~python
for i in range(n):
    for j in range(m):
        process_pair(i, j)
~~~

Với mỗi giá trị `i`, vòng trong chạy \(m\) lần; có \(n\) giá trị `i`. Tổng số lần gọi:

\[
C(n,m)=\sum_{i=0}^{n-1}m=nm.
\]

Nếu `process_pair` có chi phí \(\Theta(1)\), thì riêng phần xử lý cặp có chi phí \(\Theta(nm)\). Toàn bộ mã còn có chi phí điều khiển vòng ngoài \(O(n+1)\), nên khi các cận có thể bằng 0, một biểu thức bao quát là \(O(nm+n+1)\). Với \(n,m\ge1\), tổng là \(\Theta(nm)\).

**Không tự viết \(\Theta(n^2)\)** khi hai danh sách có độ dài độc lập.

### 5.4. Cận vòng trong phụ thuộc vòng ngoài: tổng tam giác

~~~python
for i in range(n):
    for j in range(i + 1):
        process_pair(i, j)
~~~

Vòng trong không chạy \(n\) lần ở mọi lượt; với `i=0` nó chạy 1 lần, với `i=1` chạy 2 lần, v.v. Tổng số lời gọi là:

\[
C(n)=1+2+\cdots+n
=\sum_{i=0}^{n-1}(i+1)
=\frac{n(n+1)}{2}.
\]

Do đó, với chi phí mỗi lần xử lý không đổi:

\[
C(n)=\Theta(n^2).
\]

Một biến thể chỉ duyệt những cặp có \(j>i\):

~~~python
for i in range(n):
    for j in range(i + 1, n):
        process_pair(i, j)
~~~

Số cặp được xử lý là:

\[
(n-1)+(n-2)+\cdots+1+0
=\frac{n(n-1)}2.
\]

Hai công thức khác nhau về hằng số và những phần tử trên đường chéo, nhưng cùng bậc \(\Theta(n^2)\) khi \(n\) lớn. Nếu yêu cầu bài toán cần biết **đúng số cặp**, phải giữ công thức chính xác, không chỉ ghi \(O(n^2)\).

### 5.5. Vòng lặp tăng theo cấp số nhân: logarit

~~~python
def doubling_steps(n: int) -> int:
    if n < 1:
        raise ValueError("n phải >= 1")
    k = 1
    steps = 0
    while k < n:
        k *= 2
        steps += 1
    return steps
~~~

Sau \(t\) lượt, \(k=2^t\). Vòng lặp kết thúc khi:

\[
2^t\ge n.
\]

Số lượt nhỏ nhất thỏa điều kiện là:

\[
C(n)=\lceil\log_2 n\rceil,\qquad n\ge1.
\]

Với \(n=1\), số lượt là 0; với \(n=9\), số lượt là 4 (các giá trị `k` sau mỗi lượt: 2, 4, 8, 16). Thời gian với phép nhân và so sánh đơn vị là \(O(1+\log n)\) đối với \(n\ge1\); phần tăng theo số lượt là \(\Theta(\log n)\) nếu \(n\ge2\).

Một vòng lặp có thể **chia đôi** kích thước vấn đề thay vì nhân đôi biến:

~~~python
def halving_steps(n: int) -> int:
    if n < 1:
        raise ValueError("n phải >= 1")
    steps = 0
    while n > 1:
        n //= 2
        steps += 1
    return steps
~~~

Số lượt là \(\lfloor\log_2 n\rfloor\). Hai thuật toán có số lượt logarit nhưng **không giống nhau từng giá trị \(n\)**; phép trần và phép sàn có ý nghĩa khi cần đếm chính xác.

### 5.6. Vòng lặp lồng nhau không phải lúc nào cũng là \(n^2\)

~~~python
for i in range(n):
    k = 1
    while k < n:
        inspect(i, k)
        k *= 2
~~~

Có \(n\) lượt ngoài, mỗi lượt trong \(\lceil\log_2 n\rceil\) bước. Số lần gọi `inspect` bằng:

\[
n\lceil\log_2 n\rceil.
\]

Với \(n\ge2\) và chi phí mỗi lần gọi hằng số, tổng là:

\[
\Theta(n\log n).
\]

Ngược lại, một vòng lặp lồng nhau có thể có tổng **tuyến tính** khi mỗi phần tử chỉ được xử lý một số lần bị chặn. Ví dụ duyệt một cấu trúc các nhóm rời nhau: vòng ngoài đi qua từng nhóm, vòng trong đi qua phần tử của nhóm ấy. Nếu tổng số phần tử qua tất cả nhóm là \(n\), tổng lượt xử lý vẫn là \(n\), không phải “số vòng lặp nhân với \(n\)” một cách máy móc.

## 6. Đầu vào cùng kích thước nhưng chi phí khác: tốt nhất, xấu nhất và trung bình

Với một đầu vào cụ thể \(x\), đặt \(C(x)\) là chi phí theo mô hình đã chọn, còn \(s(x)=n\) là kích thước đầu vào.

Khi đó:

\[
C_{\max}(n)=\max_{s(x)=n}C(x)
\]

là **chi phí trường hợp xấu nhất** ở kích thước \(n\), nếu cực đại tồn tại. Tương tự:

\[
C_{\min}(n)=\min_{s(x)=n}C(x).
\]

Đó là hai cách gom nhiều đầu vào cùng kích thước thành một hàm một biến.

### 6.1. Tìm kiếm tuyến tính

Với danh sách dài \(n\ge1\):

- **Tốt nhất:** mục tiêu ở đầu, cần 1 lần so sánh.
- **Xấu nhất:** mục tiêu ở cuối hoặc không có, cần \(n\) lần so sánh.
- **Trung bình:** phải chọn một **phân phối xác suất trên các đầu vào**; không có “trung bình” chung nếu chưa nêu giả định.

Nếu biết mục tiêu **chắc chắn xuất hiện** và vị trí đầu tiên của nó phân bố đều trên \(n\) chỉ số, số so sánh kỳ vọng là:

\[
E[C\mid\text{có mục tiêu}]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}.
\]

Đây là giả định toán học minh họa, không phải quy luật phổ quát của dữ liệu thực. Nếu vị trí đầu thường xuyên được tìm thấy do cache hoặc cách sắp xếp, phân phối có thể nghiêng về các chỉ số nhỏ.

Nếu có xác suất \(q\) rằng mục tiêu không xuất hiện, còn khi xuất hiện vị trí đầu là đều trên \(n\) chỉ số:

\[
E[C]=q\,n+(1-q)\frac{n+1}{2}.
\]

Với \(q\) cố định khác nhau, hệ số của \(n\) thay đổi; trường hợp xấu vẫn cần \(n\) so sánh. Không dùng một giá trị trung bình theo phân phối này để bảo đảm độ trễ cho **mọi yêu cầu**.

### 6.2. Phải làm rõ nguồn ngẫu nhiên

Có ít nhất hai kiểu phân tích kỳ vọng:

1. **Thuật toán ngẫu nhiên:** đầu vào được giữ cố định, số bước biến đổi vì thuật toán dùng lựa chọn ngẫu nhiên (ví dụ pivot ngẫu nhiên trong quicksort).
2. **Đầu vào ngẫu nhiên:** thuật toán xác định nhưng đầu vào được lấy theo một phân phối được giả định.

Hai nguồn này không tự giống nhau. Nếu dùng ký hiệu \(E[C]\), cần ghi rõ kỳ vọng được lấy **theo biến ngẫu nhiên nào**.

### 6.3. Chi phí khấu hao không phải chi phí trung bình xác suất

Một mảng động có thể mở rộng dung lượng theo tỷ lệ cố định khi đầy. Một lần `append` tại thời điểm mở rộng cần sao chép \(n\) phần tử, nhưng qua một chuỗi nhiều thao tác, tổng chi phí sao chép có thể bị chặn bởi \(O(n)\), dẫn tới **chi phí thêm phần tử khấu hao \(O(1)\)**.

Đây là **phân tích khấu hao** (*amortized analysis*): lấy tổng chi phí của một chuỗi thao tác chia cho số thao tác theo một chiến lược tính toán, không nhất thiết dựa vào xác suất. Nó không bảo đảm **mỗi** lần `append` đều có thời gian hằng số; cũng không tự là một mệnh đề về kỳ vọng.

Khi bàn về “trung bình”, hãy ghi rõ đó là **trung bình theo phân phối đầu vào**, **kỳ vọng theo ngẫu nhiên thuật toán** hay **khấu hao theo chuỗi thao tác**.

## 7. Từ số bước tới ký hiệu tiệm cận

Các hàm như \(3n+3\), \(n(n+1)/2\) hoặc \(2^n\) giúp đếm theo mô hình đã chọn. Khi chỉ quan tâm cách chi phí tăng theo kích thước lớn, ta dùng ký hiệu tiệm cận.

### 7.1. \(O\), \(\Omega\), \(\Theta\)

Với các hàm không âm \(f(n),g(n)\) và \(g(n)>0\) từ một ngưỡng đủ lớn:

- \(f(n)=O(g(n))\) nếu tồn tại \(c>0,n_0\) sao cho \(f(n)\le c\,g(n)\) với mọi \(n\ge n_0\). Đây là **cận trên tiệm cận**.
- \(f(n)=\Omega(g(n))\) nếu tồn tại \(c>0,n_0\) sao cho \(f(n)\ge c\,g(n)\) với mọi \(n\ge n_0\). Đây là **cận dưới tiệm cận**.
- \(f(n)=\Theta(g(n))\) nếu đồng thời \(f(n)=O(g(n))\) và \(f(n)=\Omega(g(n))\). Đây là **cận chặt tiệm cận**.

Ví dụ:

\[
3n+3=\Theta(n),\qquad
\frac{n(n+1)}2=\Theta(n^2).
\]

Với \(n\ge1\):

\[
n\le n(n+1)/2\le n^2
\]

(khi \(n=1\), cả hai vế bằng 1); đủ để thấy tổng tam giác tăng cùng bậc \(n^2\) về mặt tiệm cận, dù bất đẳng thức này còn cho cận dưới tuyến tính. Để chứng minh cận dưới bậc hai, dùng:

\[
\frac{n(n+1)}{2}\ge\frac12n^2,\qquad n\ge1.
\]

### 7.2. \(O\) không nhất thiết là một phép đếm chính xác

Nếu số phép toán là \(5n+20\):

- Có thể nói \(O(n)\) — cận trên phù hợp.
- Có thể nói \(\Theta(n)\) — cận chặt phù hợp.
- Cũng có thể nói \(O(n^2)\) — **đúng về mặt cận trên** nhưng ít thông tin hơn.
- Không thể kết luận “chạy đúng \(n\) phép toán” chỉ vì viết \(O(n)\).

Ngoài ra, cần phân biệt:

- **Cận dưới của một hàm chi phí đã chọn**: \(C_{\max}(n)=\Omega(n)\) là phát biểu về chi phí xấu nhất của thuật toán cụ thể.
- **Cận dưới của bài toán**: chứng minh **mọi thuật toán thuộc mô hình xét** đều cần ít nhất một lượng công việc, ví dụ phải xem đủ dữ liệu trong tình huống nào đó.

Chúng không phải cùng một khẳng định. Đừng suy rằng một thuật toán có chi phí \(\Omega(n)\) thì **không tồn tại** thuật toán khác nhanh hơn.

### 7.3. Các bậc tăng trưởng quen thuộc

| Bậc | Ví dụ mô hình | Ý nghĩa trực giác |
|---|---|---|
| \(O(1)\) | Truy cập mảng theo chỉ số hợp lệ trong RAM | Không tăng theo số phần tử đang xét |
| \(O(\log n)\) | Tìm kiếm nhị phân trên dãy đã sắp xếp | Mỗi bước loại xấp xỉ nửa số ứng viên |
| \(O(n)\) | Quét một dãy | Công việc tỷ lệ với số phần tử |
| \(O(n\log n)\) | Một số thuật toán sắp xếp so sánh | Nhiều tầng xử lý tổng chi phí \(O(n)\) mỗi tầng |
| \(O(n^2)\) | So sánh mọi cặp phần tử | Số cặp tăng theo bình phương |
| \(O(2^n)\) | Liệt kê mọi tập con của \(n\) phần tử | Có \(2^n\) tập con |
| \(O(n!)\) | Liệt kê mọi hoán vị của \(n\) phần tử | Có \(n!\) hoán vị |

Bảng mô tả **một số thuật toán/mô hình**, không khẳng định mọi bài toán thuộc nhóm ấy đều có đúng bậc chi phí đó. Ví dụ sắp xếp bằng so sánh có những cận dưới riêng trong mô hình cụ thể, còn sắp xếp khóa nguyên trong miền giới hạn có thể dùng cách khác.

### 7.4. Ký hiệu tiệm cận không thay phép đo thực tế

Một thuật toán \(O(n)\) có hệ số lớn vẫn có thể chậm hơn thuật toán \(O(n\log n)\) trên các đầu vào nhỏ hoặc vừa. Bộ nhớ đệm, khả năng song song, cách cài đặt, số lần cấp phát và thao tác I/O có thể tạo chênh lệch thực tế lớn.

Phân tích tiệm cận giúp dự báo **cách tăng trưởng** khi quy mô tăng, không cung cấp trực tiếp số mili giây cho một thiết bị cụ thể.

## 8. Đệ quy: viết phương trình truy hồi để đếm công việc

Đối với thuật toán đệ quy, số phép toán thường được mô tả bằng **phương trình truy hồi** (*recurrence*). Mỗi lần gọi xử lý một phần việc rồi gọi tiếp trên những đầu vào nhỏ hơn.

### 8.1. Tìm kiếm nhị phân

Với dãy đã sắp xếp và phép so sánh hằng số, tìm kiếm nhị phân giữ lại xấp xỉ nửa số phần tử sau mỗi bước:

\[
T(n)\le T(\lceil n/2\rceil)+c,
\qquad n\ge2,
\]

và \(T(1)\le d\), với \(c,d>0\) là các hằng số của mô hình.

Sau \(k\) lượt thu hẹp, kích thước còn xấp xỉ \(n/2^k\). Khi:

\[
\frac{n}{2^k}\le1,
\]

ta có \(k\ge\log_2 n\). Vì thế số tầng cần xét là \(O(\log n)\); trên những trường hợp thuật toán thật sự phải đi qua đủ các tầng, chi phí là \(\Theta(\log n)\). Để bao gồm cả dãy rỗng, thường viết giới hạn \(O(1+\log(n+1))\), hoặc tách riêng \(n=0\).

**Quan trọng:** Quy tắc “chia đôi” không đủ nếu mỗi tầng còn **sao chép cả nửa mảng**. Nếu dùng thao tác tạo danh sách mới ở mỗi lượt, chi phí ngoài đệ quy có thể phụ thuộc kích thước danh sách còn lại. Tổng chi phí sao chép trên các tầng lần lượt có thể là:

\[
n+n/2+n/4+\cdots<2n,
\]

nên tổng thời gian có thể trở thành \(O(n)\) thay vì \(O(\log n)\). Muốn đạt thời gian logarit trong mô hình mảng, nên dùng **chỉ số biên** thay cho việc liên tục tạo bản sao nửa mảng.

### 8.2. Merge sort

Giả sử có \(n=2^k\) phần tử, và thuật toán chia dãy thành hai nửa bằng nhau. Mỗi nửa được sắp xếp đệ quy, sau đó **trộn** hai dãy đã sắp xếp trong \(\Theta(n)\) công việc.

Truy hồi điển hình:

\[
T(n)=2T(n/2)+cn,\qquad n>1,
\]
\[
T(1)=d.
\]

Ở mỗi **tầng** của cây đệ quy, tổng kích thước các dãy con là \(n\), nên tổng chi phí trộn ở tầng đó là \(cn\). Có \(\log_2n\) tầng trộn. Chi phí cơ sở của \(n\) lá là \(dn\). Vì vậy:

\[
T(n)=cn\log_2n+dn=\Theta(n\log n).
\]

Khi \(n\) không là lũy thừa của 2, các nhánh có thể chênh lệch một phần tử; cách chia cân bằng vẫn dẫn tới bậc \(\Theta(n\log n)\) trong mô hình tương tự.

Trong một cách triển khai merge sort có mảng phụ để trộn, **bộ nhớ phụ** có thể là \(O(n)\) cho mảng tạm cùng với \(O(\log n)\) cho ngăn xếp đệ quy. Không được suy bộ nhớ \(O(\log n)\) chỉ từ độ sâu đệ quy nếu thao tác trộn còn cấp phát vùng dữ liệu đáng kể.

### 8.3. Một số dạng truy hồi và giả định

| Dạng truy hồi | Bậc chi phí điển hình | Giả định |
|---|---|---|
| \(T(n)=T(n-1)+c\) | \(\Theta(n)\) | Mỗi mức làm việc hằng số |
| \(T(n)=T(\lfloor n/2\rfloor)+c\) | \(\Theta(\log n)\) | \(n\ge2\), mỗi mức hằng số |
| \(T(n)=2T(n/2)+cn\) | \(\Theta(n\log n)\) | Chia cân bằng; \(n\) là lũy thừa của 2 để viết gọn |
| \(T(n)=2T(n/2)+c\) | \(\Theta(n)\) | Có \(O(n)\) nút đệ quy, mỗi nút làm việc hằng số |
| \(T(n)=T(n-1)+cn\) | \(\Theta(n^2)\) | Công việc mỗi mức tỷ lệ kích thước mức ấy |

Các dạng trên giả định **trường hợp cơ sở được định nghĩa**, mỗi lời gọi con có kích thước nhỏ hơn và mỗi bước cần thực hiện được. Một truy hồi được viết mà không mô tả đúng công việc **ngoài lời gọi con** sẽ đưa đến kết luận sai.

### 8.4. Đếm bước không tự chứng minh dừng

Để dùng một truy hồi như `T(n)=T(n-1)+c`, phải có miền đầu vào và trường hợp cơ sở, ví dụ `T(0)=d`, rồi bảo đảm \(n\) tiến tới 0.

Một lời gọi đệ quy dùng `T(n)=T(n)+c` không có kích thước giảm; không thể diễn giải nó như một phương trình đếm thời gian hữu hạn theo cách thông thường. **Chứng minh tiến triển và dừng** là tiền đề để phân tích chính xác chi phí của thuật toán trên miền được xét.

## 9. Kích thước đồ thị: vì sao \(V\) và \(E\) phải đi cùng nhau?

Một đồ thị có thể được mô tả bằng số đỉnh \(V\) và số cạnh \(E\). Hai đồ thị có cùng \(V\) nhưng lượng cạnh rất khác nhau:

- **Thưa:** \(E\) nhỏ, ví dụ một cây có \(E=V-1\) khi \(V\ge1\).
- **Dày:** với đồ thị vô hướng đơn không có cạnh tự nối, \(E\) có thể tới \(V(V-1)/2\).

Vì vậy, chỉ dùng \(n=V\) đôi khi che khuất chi phí xử lý cạnh.

### 9.1. Duyệt BFS với danh sách kề

Giả mã:

~~~text
BFS(G, start):
    đánh dấu start
    đưa start vào hàng đợi
    while hàng đợi không rỗng:
        u = lấy phần tử đầu hàng đợi
        for mỗi đỉnh v kề u:
            nếu v chưa được thăm:
                đánh dấu v
                đưa v vào hàng đợi
~~~

Với danh sách kề và cấu trúc hàng đợi có thêm/xóa đầu \(O(1)\) khấu hao hoặc trường hợp xấu phù hợp:

- Mỗi đỉnh được đưa vào hàng đợi **nhiều nhất một lần** nhờ đánh dấu.
- Mỗi danh sách kề của một đỉnh đã thăm được duyệt một lần.
- Tổng các phần tử trong danh sách kề bằng \(E\) với đồ thị có hướng; bằng \(2E\) với đồ thị vô hướng nếu mỗi cạnh xuất hiện ở cả hai đầu.

Nếu khởi tạo cấu trúc `visited` cho toàn bộ \(V\) đỉnh, chi phí được chặn bởi:

\[
T(V,E)=O(V+E).
\]

Trong trường hợp duyệt toàn bộ các thành phần liên thông (hoặc thành phần có thể tới được bao trùm toàn bộ đồ thị), thuật toán cần xem mọi đỉnh và các mục kề tương ứng, nên thường có chi phí \(\Theta(V+E)\) trong mô hình này.

Nếu chỉ chạy BFS từ một đỉnh trên đồ thị không liên thông, có thể chỉ duyệt một phần nhỏ đồ thị; không nên nói **mọi lần BFS đơn nguồn** đều thực hiện chính xác \(\Theta(V+E)\) thao tác.

### 9.2. Ma trận kề thay đổi mô hình đếm

Nếu đồ thị được lưu bằng **ma trận kề \(V\times V\)**, muốn tìm các hàng xóm của một đỉnh có thể phải duyệt \(V\) ô của hàng tương ứng. Khi xem nhiều nhất \(V\) đỉnh, tổng chi phí quét ma trận có cận:

\[
O(V^2).
\]

Đây không mâu thuẫn với \(O(V+E)\) ở trên: **biểu diễn dữ liệu khác nhau tạo ra chi phí thao tác khác nhau**.

| Biểu diễn đồ thị | Không gian lưu trữ điển hình | Duyệt các đỉnh/cạnh |
|---|---|---|
| Danh sách kề | \(O(V+E)\) | Duyệt đầy đủ thường \(\Theta(V+E)\) |
| Ma trận kề | \(\Theta(V^2)\) | Quét các hàng kề của mọi đỉnh thường \(\Theta(V^2)\) |

Với đồ thị thưa, danh sách kề thường tiết kiệm không gian và lượt quét hơn. Với đồ thị dày hoặc yêu cầu kiểm tra nhanh có cạnh nối hai đỉnh không, ma trận kề có những lợi thế riêng; lựa chọn cần dựa vào **thao tác chủ đạo và giới hạn bộ nhớ**.

### 9.3. \(V+E\) là thước đo tốt hơn trong thuật toán duyệt cạnh

Nếu bài toán xử lý từng đỉnh và từng cạnh tối đa vài lần, số phép toán thường được viết:

\[
\Theta(V+E)
\]

theo mô hình biểu diễn danh sách kề. Công thức này không gộp gượng \(V\) và \(E\) thành một biến khi mục tiêu là hiểu riêng ảnh hưởng của số đỉnh và mật độ cạnh.

## 10. Chuỗi, số nguyên lớn và kích thước biểu diễn

### 10.1. Chuỗi có ít nhất ba cách tính độ dài

Một chuỗi có thể được đo bằng:

1. **Số byte** của biểu diễn mã hóa.
2. **Số Unicode code point**.
3. **Số cụm ký tự người dùng cảm nhận** (*grapheme cluster*).

Các thước đo này không nhất thiết bằng nhau với văn bản Unicode. Vì vậy, khi phân tích thuật toán tìm kiếm chuỗi hoặc giới hạn độ dài đầu vào, cần nêu rõ thước đo.

Trong Python, `len(text)` cho độ dài chuỗi theo số code point của đối tượng `str` theo mô hình Unicode của Python; `len(text.encode("utf-8"))` cho số byte sau khi mã hóa UTF-8. Độ dài người dùng nhìn thấy có thể khác cả hai.

~~~python
text = "Aé"
print(len(text))                     # 2 code point với chuỗi ở dạng được viết
print(len(text.encode("utf-8")))      # 3 byte UTF-8
~~~

Trong thực tế, còn phải lưu ý các chuỗi Unicode tương đương về hiển thị có thể có cách biểu diễn code point khác nhau. Nếu thuật toán so sánh văn bản theo chuẩn hóa Unicode hay quy tắc ngôn ngữ, chi phí và ý nghĩa của một phép so sánh có thể thay đổi.

### 10.2. So sánh chuỗi không phải phép toán hằng số bất kể độ dài

Giả sử so sánh hai chuỗi dài tới \(L\) ký tự để kiểm tra bằng nhau. Trong trường hợp hai chuỗi giống nhau hoặc chỉ khác ở ký tự cuối, một thuật toán so sánh tuần tự có thể phải đọc \(\Theta(L)\) ký tự.

Khi dùng tìm kiếm tuyến tính trên danh sách \(n\) chuỗi:

- Có thể cần tối đa \(n\) lần so sánh khóa.
- Nếu mỗi phép so sánh tốn tới \(O(L)\) theo độ dài lớn nhất, tổng cận trên có thể là \(O(nL)\).

Không nên chỉ viết \(O(n)\) nếu kích thước chuỗi cũng là biến quan trọng. Với các đối tượng phức tạp, chi phí của `==`, hàm băm hoặc so sánh thứ tự tùy thuộc kiểu dữ liệu và cài đặt.

### 10.3. Một vòng lặp theo **giá trị** có thể là mũ theo số bit

~~~python
def count_until_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    total = 0
    for _ in range(n):
        total += 1
    return total
~~~

Theo **giá trị số nguyên** \(n\), vòng lặp thực hiện chính xác \(n\) lần tăng `total`: \(\Theta(n)\) theo số bước hằng chi phí.

Nhưng nếu đầu vào là một số nguyên dương có \(b\) bit, ta có:

\[
2^{b-1}\le n<2^b.
\]

Vì vậy số lượt của thuật toán nằm trong khoảng:

\[
2^{b-1}\le C(n)<2^b.
\]

Nó tăng **theo cấp số mũ đối với \(b\)**. Với số nguyên độ chính xác tùy ý, phép tăng biến `total` còn có chi phí bit phụ thuộc độ dài của giá trị trung gian, nhưng số lượt đã đủ cho cận dưới tăng mũ.

Đây là lý do thuật toán “lặp tới giá trị nhập vào” có thể trở nên rất chậm ngay cả khi người dùng chỉ gửi một chuỗi nhị phân dài vài chục hoặc vài trăm bit.

### 10.4. Đọc, ghi và độ dài kết quả cũng có chi phí

Nếu thuật toán phải xuất ra tất cả \(2^n\) chuỗi bit độ dài \(n\), riêng **lượng đầu ra** đã gồm:

\[
n2^n
\]

bit dữ liệu, chưa tính dấu phân cách. Trong mô hình ghi từng bit, thuật toán cần ít nhất \(\Omega(n2^n)\) thao tác ghi. Không có phép tối ưu nào giúp in đầy đủ mọi chuỗi ấy chỉ bằng \(O(n)\) thao tác ghi bit.

Khi bài toán yêu cầu danh sách, ma trận, tập nghiệm hoặc tệp đầu ra lớn, hãy xét **kích thước kết quả** bên cạnh kích thước đầu vào. Một thuật toán có thể phải mất thời gian lớn chỉ để tạo và xuất dữ liệu, ngay cả khi phần tính toán nội bộ rất đơn giản.

## 11. Chi phí bị ẩn trong thao tác của ngôn ngữ và thư viện

Trong ngôn ngữ lập trình cấp cao, một dòng mã có thể gọi một thuật toán phức tạp hoặc cấp phát một lượng bộ nhớ lớn. Phân tích chi phí cần xem **ngữ nghĩa thao tác và cấu trúc dữ liệu**, không chỉ đếm dòng.

### 11.1. Ví dụ những thao tác Python quen thuộc

| Biểu thức hoặc thao tác | Chi phí thường xét | Điều kiện và lưu ý |
|---|---|---|
| `a[i]` trên `list` | \(O(1)\) | Chỉ số hợp lệ; mô hình truy cập mảng |
| `len(a)` trên `list` | \(O(1)\) | Danh sách duy trì thông tin độ dài |
| `x in a` với `a` là `list` | \(O(n)\) xấu nhất | Có thể phải so sánh tới \(n\) phần tử |
| `x in s` với `s` là `set` | Kỳ vọng \(O(1)\) trong mô hình băm phù hợp | Có thể xấu hơn vì va chạm, chi phí băm/so sánh |
| `a[:k]` trên `list` | \(\Theta(k)\) | Tạo danh sách mới và sao chép \(k\) tham chiếu |
| `a.copy()` với độ dài \(n\) | \(\Theta(n)\) | Sao chép nông các tham chiếu, không nhân bản mọi đối tượng con |
| `a.append(x)` | \(O(1)\) khấu hao | Thỉnh thoảng phải mở rộng bộ nhớ và sao chép dữ liệu |
| `sum(a)` | \(\Theta(n)\) thao tác cộng | Chi phí một phép cộng còn phụ thuộc kiểu phần tử |
| `sorted(a)` | Trong mô hình so sánh, thường \(O(n\log n)\) xấu nhất cho Timsort | Sao chép/không gian và chi phí so sánh cần xét |
| `dict[key]` | Tra cứu kỳ vọng \(O(1)\) trong mô hình băm thông dụng | Chi phí tính băm, so sánh và va chạm phụ thuộc khóa |

Những phát biểu trên dùng các giả định thông thường cho kiểu dựng sẵn và mô hình chi phí phù hợp; không biến thành bảo đảm hằng số cho mọi đối tượng hay mọi môi trường.

### 11.2. Cắt mảng trong đệ quy làm thay đổi chi phí

Hai ý tưởng tìm kiếm nhị phân có thể trông tương tự:

~~~python
# Dùng chỉ số: không tạo bản sao mảng trong các lượt.
left, right = 0, len(a)
while left < right:
    mid = (left + right) // 2
    if a[mid] < target:
        left = mid + 1
    else:
        right = mid
~~~

~~~python
# Dùng cắt danh sách mới: phát sinh thao tác sao chép.
while len(a) > 1:
    mid = len(a) // 2
    if a[mid] < target:
        a = a[mid + 1:]
    else:
        a = a[:mid + 1]
~~~

Ví dụ thứ hai chỉ minh họa **một lựa chọn sao chép**, không phải thuật toán tìm kiếm hoàn chỉnh với cùng hậu điều kiện và không phải bản thay thế đúng trực tiếp cho đoạn thứ nhất. Nhưng chi phí bị ẩn rất đáng chú ý: cắt danh sách dài \(k\) thường cần \(\Theta(k)\) công việc để tạo danh sách mới.

Nếu kích thước các danh sách lần lượt giảm xấp xỉ một nửa, tổng số phần tử được sao chép có thể là:

\[
n+n/2+n/4+\cdots=O(n).
\]

Vì vậy một thiết kế dùng \(O(\log n)\) lượt **chưa chắc** có tổng thời gian \(O(\log n)\).

### 11.3. Tạo chuỗi bằng cách nối lặp lại

Giả sử tạo một chuỗi từ \(n\) đoạn, mỗi đoạn dài gần như nhau. Nếu liên tục tạo **chuỗi mới** bằng cách nối chuỗi đã có với đoạn tiếp theo, có thể cần sao chép các tiền tố với tổng độ dài:

\[
1+2+\cdots+n=\Theta(n^2)
\]

theo số đoạn, khi mỗi đoạn có chiều dài hằng số. Tối ưu của runtime có thể thay đổi chi phí thực tế, nên không nên khẳng định mọi phép `+=` trong mọi Python đều nhất thiết bậc hai.

Một cách diễn đạt ý đồ “thu thập rồi ghép một lần” là:

~~~python
pieces: list[str] = []
for i in range(n):
    pieces.append(str(i))
result = "".join(pieces)
~~~

Với các đoạn đã tạo sẵn có tổng độ dài \(L\), thao tác `join` cần xét lượng dữ liệu \(\Theta(L)\) để tạo chuỗi kết quả. Chi phí tạo `str(i)` cũng phụ thuộc **số chữ số** của \(i\); do đó chi phí toàn bộ mã không chỉ là \(n\) nếu ta tính từng ký tự được tạo.

### 11.4. Không nhầm lời gọi API với đơn vị công việc

Đoạn mã:

~~~python
rows = database.execute("SELECT * FROM events")
~~~

chỉ có một lời gọi ở cấp mã nguồn. Nhưng bên dưới có thể gồm phân tích SQL, lập kế hoạch, đọc hàng triệu hàng, truyền qua mạng, giải mã dữ liệu và cấp phát kết quả. Chi phí không thể được suy là \(O(1)\) chỉ vì phương thức được gọi một lần.

Khi viết báo cáo chi phí, hãy liệt kê các **thủ tục con** và phân tích hoặc viện dẫn hợp đồng chi phí của chúng; không dùng tên hàm để thay thế lập luận.

## 12. Bộ nhớ, I/O và mạng: không phải mọi chi phí là thời gian CPU

### 12.1. Phân biệt kích thước dữ liệu và bộ nhớ phụ

**Không gian đầu vào** là lượng bộ nhớ cần giữ dữ liệu đầu vào; **bộ nhớ phụ** (*auxiliary space*) là lượng bộ nhớ thuật toán dùng thêm ngoài đầu vào, tùy quy ước phân tích có thể không tính đầu ra.

Ví dụ:

- Tìm kiếm tuyến tính bằng chỉ số: \(O(1)\) bộ nhớ phụ.
- Sao chép một danh sách \(n\) phần tử: \(\Theta(n)\) không gian cho bản sao.
- Tìm kiếm nhị phân dạng lặp: \(O(1)\) bộ nhớ phụ.
- Tìm kiếm nhị phân dạng đệ quy: \(O(\log n)\) không gian ngăn xếp trong mô hình mỗi lần gọi dùng hằng số ô nhớ.
- Merge sort dùng mảng trộn phụ: có thể cần \(O(n)\) không gian phụ.
- Duyệt BFS trên đồ thị hữu hạn: cấu trúc visited/hàng đợi cần \(O(V)\) không gian phụ trong cách cài đặt thông dụng.

Nếu thuật toán **trả một danh sách có \(n\) phần tử**, bộ nhớ đầu ra có thể là \(\Theta(n)\) ngay cả khi một số lượng bộ nhớ phụ dùng trong lúc xử lý là hằng số theo quy ước. Nên ghi rõ có tính đầu ra vào tổng không gian hay không.

### 12.2. Mô hình I/O theo khối

Khi dữ liệu lớn hơn RAM, việc đọc/ghi đĩa có thể chi phối thời gian. Một mô hình trừu tượng xem dữ liệu được truyền theo **khối** (*block*) gồm \(B\) bản ghi hoặc một lượng byte xác định.

Nếu tệp có \(N\) bản ghi được lưu liên tiếp, quét toàn bộ có thể cần xấp xỉ:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

lượt đọc khối, khi khối chứa \(B\) bản ghi và bỏ qua phần điều khiển, cache và bố cục đặc biệt. Dù vẫn xét \(N\) bản ghi ở CPU, số lần **truy cập khối** là một đại lượng khác.

Thuật toán có ít phép so sánh hơn nhưng yêu cầu rất nhiều lần đọc ngẫu nhiên có thể chậm hơn thuật toán quét tuần tự trong môi trường lưu trữ. Vì vậy cơ sở dữ liệu và thuật toán bộ nhớ ngoài thường phân tích **số lần I/O** riêng với số phép toán CPU.

### 12.3. Chỉ mục trong cơ sở dữ liệu

Đối với truy vấn lọc theo khóa:

~~~sql
SELECT id, value
FROM records
WHERE key = :key;
~~~

Hai kế hoạch thực thi có thể gồm:

- **Quét bảng:** xem nhiều hoặc tất cả \(N\) hàng; lượng công việc theo hàng có thể là \(\Theta(N)\) trong trường hợp quét đầy đủ.
- **Tra cứu qua chỉ mục cây:** theo một số cấu trúc chỉ mục cân bằng, số bước tìm khóa có thể tăng theo logarit số mục, cộng chi phí đọc các bản ghi kết quả.

Tuy nhiên chi phí thật phụ thuộc số hàng trả về \(k\), bộ lọc bổ sung, loại chỉ mục, thống kê, độ chọn lọc, cách lưu bản ghi, cache và số lần I/O. Không thể suy “truy vấn có chỉ mục luôn \(O(\log N)\) thời gian toàn phần” mà bỏ qua việc phải **trả về \(k\) hàng**.

Trong mô hình đơn giản, ta có thể viết chi phí dựa trên hai tham số:

\[
T(N,k)\approx T_{\text{locate}}(N)+T_{\text{output}}(k).
\]

Nếu truy vấn trả về 100.000 hàng, riêng lượng dữ liệu phải đọc và truyền đã là chi phí đáng kể.

### 12.4. Mạng: độ trễ cố định và chi phí theo byte

Một mô hình lý tưởng hóa cho thời gian chuyển một thông điệp kích thước \(S\) byte có thể là:

\[
T(S)\approx L+\frac{S}{R},
\]

trong đó \(L\) là độ trễ khởi đầu, \(R\) là tốc độ truyền hiệu dụng (byte/giây). Công thức chỉ là **xấp xỉ**: bỏ qua tranh chấp, handshake, đóng gói, truyền lại, tắc nghẽn, xử lý tại hai đầu và nhiều điều kiện khác.

Nếu thuật toán cần gửi \(M\) thông điệp nhỏ tuần tự, **số lượt trao đổi** có thể quan trọng hơn tổng số byte. Ngược lại, với thông điệp rất lớn, băng thông và số byte trở thành yếu tố chính.

Vì thế thuật toán phân tán thường phân tích đồng thời:

- **Số thông điệp**.
- **Tổng dữ liệu truyền**.
- **Số vòng trao đổi/round-trip**.
- **Khả năng song song và điểm đồng bộ**.

Hai phương án có cùng số phép tính CPU vẫn có thể có độ trễ rất khác nhau do chi phí mạng.

### 12.5. CPU cache và bộ nhớ: một phép truy cập không luôn mất cùng thời gian

Trong mô hình RAM đơn giản, truy cập phần tử mảng là hằng số. Trên phần cứng thật, truy cập tuần tự vào một vùng nhớ liên tục thường tận dụng cache tốt hơn truy cập rải rác qua nhiều vùng.

Do vậy, hai thuật toán cùng bậc \(O(n)\) có thể khác nhau đáng kể về **hằng số thực tế**. Khi tối ưu chương trình, phân tích tiệm cận nên kết hợp với kiến thức về bố cục dữ liệu, cache locality, cấp phát và benchmark trong môi trường mục tiêu.

## 13. Từ phép đếm lý thuyết đến đo đạc thực nghiệm

Phân tích tĩnh và đo hiệu năng trả lời những câu hỏi khác nhau:

- **Phân tích phép toán:** dự báo cách công việc tăng khi đầu vào tăng trong mô hình đã chọn.
- **Benchmark:** đo thời gian, bộ nhớ hoặc tài nguyên trên một triển khai và môi trường cụ thể.
- **Profiling:** tìm ra phần nào của chương trình đang tiêu tốn tài nguyên.
- **Kiểm thử đúng đắn:** xác nhận kết quả đáp ứng đặc tả; không được thay thế bằng đo tốc độ.

### 13.1. Ví dụ thiết kế phép đo có ý nghĩa

Giả sử muốn so sánh tìm kiếm tuyến tính với tìm kiếm nhị phân. Để đo công bằng, cần quyết định:

1. **Cùng mục tiêu:** tìm vị trí đầu tiên, hay chỉ kiểm tra có tồn tại?
2. **Cùng dữ liệu hợp lệ:** tìm kiếm nhị phân đòi dãy đã sắp xếp.
3. **Có tính tiền xử lý không:** nếu phải sắp xếp hoặc tạo chỉ mục cho mỗi truy vấn, cần tính chi phí đó.
4. **Bao nhiêu lượt tìm:** một lần hay hàng triệu lần trên cùng dữ liệu? Chi phí xây chỉ mục có thể được phân bổ qua nhiều truy vấn.
5. **Vị trí mục tiêu:** ở đầu, giữa, cuối hay không tồn tại; phân phối các trường hợp.
6. **Kiểu dữ liệu:** số nguyên máy, chuỗi dài hay đối tượng cần so sánh phức tạp.
7. **Môi trường:** Python/interpreter, bộ nhớ, cache, trình biên dịch, các công việc khác của hệ thống.

Nếu chỉ đo tìm kiếm nhị phân trên dãy đã sắp xếp sẵn, nhưng đo tìm kiếm tuyến tính trên dữ liệu khác, so sánh có thể không phản ánh cùng một tác vụ.

### 13.2. Mẫu mã đo thời gian, không phải bằng chứng tổng quát

~~~python
from time import perf_counter
from bisect import bisect_left


def linear_find(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1


def binary_find(a: list[int], x: int) -> int:
    # Tiền điều kiện: a đã sắp xếp không giảm.
    i = bisect_left(a, x)
    return i if i < len(a) and a[i] == x else -1


a = list(range(100_000))
target = -1

for function in (linear_find, binary_find):
    started = perf_counter()
    result = function(a, target)
    elapsed = perf_counter() - started
    print(function.__name__, result, elapsed)
~~~

Đây chỉ là một **phép đo minh họa**. Một lần đo chịu nhiễu và khó phản ánh phân phối thời gian; để benchmark đáng tin hơn, cần lặp lại, tách khởi tạo dữ liệu khỏi phần được đo theo mục tiêu, kiểm tra cùng kết quả, dùng các kích thước khác nhau và báo bối cảnh phần cứng/phần mềm.

### 13.3. Đồ thị log–log và cách suy đoán bậc tăng trưởng

Nếu quan sát thời gian \(T(n)\) ở các kích thước tăng theo hệ số 2, ta có thể xem tỷ số:

\[
\frac{T(2n)}{T(n)}.
\]

Trong một miền kích thước đủ lớn và không bị các yếu tố khác chi phối:

- Với \(T(n)\approx cn\), tỷ số gần 2.
- Với \(T(n)\approx cn^2\), tỷ số gần 4.
- Với \(T(n)\approx cn\log n\), tỷ số gần \(2\log(2n)/\log n\), tiến gần 2 khi \(n\) tăng.
- Với \(T(n)\approx c\log n\), tỷ số tiến dần về 1.

Đây chỉ là **gợi ý thực nghiệm**, không phải chứng minh bậc tiệm cận. Các vùng cache, bộ nhớ, jitter, tối ưu hóa trình biên dịch, chi phí cấp phát và dữ liệu khác nhau có thể làm tỷ số dao động mạnh.

## 14. Ví dụ tổng hợp: phát hiện phần tử trùng lặp

Bài toán:

> Cho danh sách hữu hạn \(a\) có \(n\) khóa. Trả `True` nếu có ít nhất hai vị trí khác nhau chứa cùng một khóa; nếu không trả `False`. Không sửa danh sách gốc.

Đây là một bài toán để thấy cách **đặc tả**, **cấu trúc dữ liệu** và **mô hình đếm** ảnh hưởng kết luận chi phí.

### 14.1. Cách thứ nhất: so sánh mọi cặp

~~~python
def has_duplicate_pairs(a: list[int]) -> bool:
    n = len(a)
    for i in range(n):
        for j in range(i + 1, n):
            if a[i] == a[j]:
                return True
    return False
~~~

Trong trường hợp **không có khóa trùng**, mọi cặp chỉ số \(i<j\) được kiểm tra. Số phép so sánh bằng nhau là:

\[
C_{\text{pairs}}(n)=\frac{n(n-1)}2.
\]

Vì vậy số so sánh trường hợp xấu nhất là \(\Theta(n^2)\) khi \(n\) tăng. Bộ nhớ phụ là \(O(1)\) theo mô hình các khóa và chỉ số máy có kích thước cố định.

**Trường hợp tốt nhất:** nếu `n≥2` và hai phần tử đầu trùng nhau, chỉ cần 1 phép so sánh rồi trả `True`. Số lượt chạy trong một đầu vào cụ thể phụ thuộc **vị trí các khóa trùng**.

### 14.2. Cách thứ hai: dùng tập hợp

~~~python
def has_duplicate_set(a: list[int]) -> bool:
    seen: set[int] = set()
    for value in a:
        if value in seen:
            return True
        seen.add(value)
    return False
~~~

Với kiểu khóa băm được và chính sách băm phù hợp:

- Vòng lặp xét nhiều nhất \(n\) phần tử.
- Mỗi thao tác kiểm tra/tạo phần tử trong `set` thường có **chi phí kỳ vọng hoặc trung bình \(O(1)\)** trong mô hình băm thích hợp.
- Do đó chi phí trung bình/kỳ vọng theo giả định có thể là \(O(n)\).
- Bộ nhớ phụ trong trường hợp không có khóa trùng là \(O(n)\) vì lưu tới \(n\) khóa.

**Không được ghi “luôn \(O(n)\) trong mọi trường hợp” mà không nêu mô hình băm.** Va chạm, hàm băm tốn kém hoặc khóa có kích thước lớn có thể ảnh hưởng chi phí. Trong trường hợp xấu của một số triển khai bảng băm, thao tác có thể chậm hơn đáng kể.

### 14.3. Cả hai có cùng đặc tả nhưng đánh đổi khác nhau

| Thuộc tính | So sánh mọi cặp | Dùng tập hợp |
|---|---|---|
| Kết quả yêu cầu | Có trùng hoặc không | Có trùng hoặc không |
| Thời gian xấu nhất trong mô hình so sánh khóa hằng số | \(\Theta(n^2)\) | Phụ thuộc bảo đảm băm/va chạm |
| Thời gian thường mong đợi | Có thể gần bậc hai nếu nhiều khóa phân biệt | \(O(n)\) theo mô hình băm thích hợp |
| Bộ nhớ phụ | \(O(1)\) | \(O(n)\) |
| Yêu cầu dữ liệu | Khóa so sánh bằng nhau được | Khóa băm được; băm và bằng nhau nhất quán |
| Tác dụng phụ | Không sửa đầu vào | Không sửa đầu vào |

Nếu khóa là **chuỗi dài \(L\)**, phép so sánh hoặc hàm băm có thể cần đọc tới \(O(L)\) ký tự. Khi đó phải xét thêm **kích thước khóa**, thay vì chỉ đếm số lượt của vòng ngoài và tuyên bố mọi thao tác trên khóa là hằng số.

Bài toán này cho thấy cách phân tích đúng luôn có ba phần:

1. **Đầu vào và đặc tả**: khóa loại gì, độ dài bao nhiêu, có sửa dữ liệu không?
2. **Phép toán được đếm**: số phép so sánh, số thao tác băm, số byte đọc, bộ nhớ?
3. **Trường hợp và mô hình**: tốt nhất/xấu nhất/kỳ vọng, đơn vị hay chi phí bit, đặc tính cấu trúc dữ liệu?

### 14.4. Chọn phương án nào?

- Nếu \(n\) nhỏ và bộ nhớ hạn chế, phương pháp so sánh mọi cặp có thể đủ và dễ kiểm tra.
- Nếu \(n\) lớn và dùng khóa có phép băm phù hợp, tập hợp thường là lựa chọn thực tế tốt hơn.
- Nếu chỉ được phép dùng so sánh thứ tự, có thể **sắp xếp một bản sao rồi kiểm tra hai phần tử kề nhau**; đó là một phương án khác với thời gian thường \(O(n\log n)\) trong mô hình so sánh và bộ nhớ tùy cách sắp xếp.
- Nếu dữ liệu nằm trong cơ sở dữ liệu, ta còn phải tính chi phí chỉ mục, đọc bản ghi và di chuyển dữ liệu giữa cơ sở dữ liệu và ứng dụng.

Không có quyết định nào chỉ dựa trên ký hiệu \(O(n)\) hay \(O(n^2)\): cần cùng xét kích thước thực, loại khóa, bộ nhớ và chi phí môi trường.

## 15. Quy trình viết một bản phân tích chi phí chặt chẽ

Có thể dùng các bước sau cho hầu hết thuật toán cơ bản:

1. **Xác định chính xác tác vụ.** Đầu vào hợp lệ, đầu ra, trường hợp rỗng và tác dụng phụ là gì?
2. **Đặt ký hiệu kích thước.** Ví dụ \(n\) phần tử, \(b\) bit, \(V\) đỉnh và \(E\) cạnh; ghi rõ đơn vị.
3. **Nêu mô hình chi phí.** RAM đơn vị, phép so sánh khóa, chi phí bit, số lượt I/O hay số thông điệp?
4. **Chọn phép toán cơ bản.** So sánh, cộng, truy cập mảng, kiểm tra khóa, lấy dư, truyền một khối…
5. **Đếm số lượt thực hiện.** Vòng lặp tuần tự thì cộng, lồng nhau thì xét tích hoặc tổng phụ thuộc, đệ quy thì viết truy hồi.
6. **Xét chi phí của thao tác ngầm.** Sao chép, cắt chuỗi, xây chỉ mục, phân bổ bộ nhớ, gọi thư viện, tạo đầu ra.
7. **Chọn kiểu trường hợp.** Xấu nhất, tốt nhất, kỳ vọng theo một phân phối hoặc chi phí khấu hao.
8. **Lập công thức trước khi đơn giản hóa.** Ví dụ \(n(n+1)/2\) rồi mới kết luận \(\Theta(n^2)\).
9. **Tính tài nguyên khác nếu cần.** Bộ nhớ phụ, số khối I/O, số byte truyền, độ trễ, số lượt đồng bộ.
10. **Kiểm tra tính nhất quán của đơn vị và giả định.** Không dùng \(n\) vừa là số phần tử vừa là số bit; không tự gọi một bước thư viện là \(O(1)\).
11. **Kiểm chứng với trường hợp nhỏ.** Thử đếm tay khi \(n=0,1,2,3\), đặc biệt đối với tổng và cận vòng lặp.
12. **Đối chiếu đo thực tế theo mục tiêu.** Benchmark giúp phát hiện hằng số hoặc chi phí ẩn nhưng không thay thế chứng minh.

### 15.1. Mẫu báo cáo có thể dùng lại

~~~text
BÀI TOÁN:
    Phát biểu ngắn gọn, đầu vào hợp lệ và đầu ra.

KÍCH THƯỚC:
    n = số phần tử; m = số phần tử nhóm thứ hai; ...

MÔ HÌNH:
    Phép so sánh khóa nguyên máy và truy cập mảng là O(1).
    Không tính thời gian mạng / hoặc tính I/O theo số khối.

ĐẠI LƯỢNG ĐẾM:
    Số lần so sánh a[i] với target.

PHÉP ĐẾM:
    Không tìm thấy: n so sánh.
    Tìm thấy lần đầu ở j: j+1 so sánh.

TRƯỜNG HỢP:
    Xấu nhất trên đầu vào kích thước n.

KẾT LUẬN:
    Thời gian Θ(n), bộ nhớ phụ O(1).

GIỚI HẠN:
    Nếu khóa là chuỗi dài L, phép so sánh có thể tốn O(L).
    Nếu dữ liệu qua mạng hoặc cơ sở dữ liệu, cần mô hình bổ sung.
~~~

### 15.2. Những câu hỏi rà soát quan trọng

Trước khi chấp nhận một phát biểu “thuật toán này \(O(n)\)”, hãy hỏi:

- \(n\) được đo bằng số phần tử, byte, bit hay giá trị số?
- “Một phép toán” có phải một thao tác bị chặn bởi hằng số trong mô hình không?
- Có phụ thuộc thêm vào độ dài khóa, số cạnh, độ rộng ma trận hay kích thước kết quả không?
- Tất cả các đầu vào cùng kích thước có cùng số lượt không?
- Có dừng sớm, trường hợp trống hoặc điều kiện đặc biệt làm thay đổi phép đếm không?
- Kết luận đang nói về trường hợp xấu, kỳ vọng hay khấu hao?
- Có chi phí ẩn trong thao tác thư viện hoặc tiền xử lý không?
- Thao tác đọc dữ liệu, truyền mạng hoặc ghi đầu ra có đang chi phối chi phí không?

Một bản phân tích tốt có thể ngắn, nhưng **không bỏ trống những giả định làm nên kết luận**.

## 16. Sai lầm phổ biến và cách sửa

| Sai lầm | Ví dụ | Cách xử lý |
|---|---|---|
| Không định nghĩa \(n\) | “Chương trình \(O(n)\)” | Ghi \(n\) là số phần tử, bit hay byte |
| Dùng giá trị số thay độ dài biểu diễn | Với số nguyên \(N\), coi \(N\) là kích thước bit | Dùng \(b=\lfloor\log_2 N\rfloor+1\) khi \(N>0\) |
| Đếm số dòng mã | Một lệnh `sorted(a)` được tính 1 bước | Xét thuật toán và chi phí bên trong lời gọi |
| Hai vòng lặp liên tiếp bị nhân chi phí | \(n+n\) bị ghi \(n^2\) | Cộng số lượt của các đoạn liên tiếp |
| Hai vòng lặp lồng nhau luôn bị coi \(n^2\) | Vòng ngoài \(n\), vòng trong \(m\) | Dùng \(nm\); xét quan hệ giữa các cận |
| Không xét cận phụ thuộc | Vòng trong chạy từ 0 đến \(i\) | Dùng tổng \(\sum_i\), không tự nhân \(n\times n\) |
| Cho mọi thao tác chi phí hằng số | So sánh hai chuỗi dài | Xét thêm chiều dài \(L\) hoặc chi phí bit |
| Gọi \(O(n)\) là “đúng \(n\) bước” | Số bước thực tế là \(3n+3\) | Phân biệt phép đếm chính xác và bậc tăng |
| Nhầm kỳ vọng với bảo đảm xấu nhất | Hash lookup kỳ vọng \(O(1)\) | Nêu mô hình và rủi ro va chạm |
| Nhầm khấu hao với từng thao tác | `append` có lúc phải sao chép | Nêu chi phí tổng qua chuỗi thao tác |
| Bỏ qua dung lượng đầu ra | In \(2^n\) chuỗi độ dài \(n\) | Tính tối thiểu \(n2^n\) bit phải ghi |
| Bỏ qua tiền xử lý | Chỉ đo tra cứu trong mảng đã sắp xếp | Tính cả sắp xếp nếu bài toán đòi |
| Bỏ qua chi phí môi trường | Một truy vấn DB tính như một phép gán | Phân tích I/O, mạng, chỉ mục, kết quả |
| Suy độ phức tạp từ một benchmark | Một cỡ đầu vào chạy nhanh | Phân tích tăng trưởng và đo nhiều cỡ |
| Lấy kết quả O của thuật toán lõi áp cho mọi mã | Có bước xác thực toàn dãy trước binary search | Tính chi phí cả xác thực nếu thuộc phạm vi |

## 17. Bài luyện tập có lời giải định hướng

Các bài dưới đây được thiết kế để luyện **định nghĩa kích thước**, **chọn phép toán cần đếm**, **lập tổng số lượt** và **diễn giải kết luận với đúng mô hình**. Hãy thử giải trước khi xem hướng dẫn.

### Bài 1 — Tìm kiếm với cùng \(n\), khác số bước

Cho danh sách `a=[4,1,8,1,9,0]`, dùng thuật toán tìm vị trí xuất hiện đầu tiên từ trái sang phải.

**Yêu cầu:** Nếu đếm số lần so sánh phần tử với mục tiêu, tìm chi phí khi `target=1`, khi `target=7` và khi `target=4`.

**Lời giải định hướng:** \(n=6\).

- `target=1` lần đầu ở chỉ số 1 ⇒ **2** so sánh.
- `target=7` không xuất hiện ⇒ **6** so sánh.
- `target=4` ở chỉ số 0 ⇒ **1** so sánh.

Cùng kích thước \(n=6\) nhưng số bước khác nhau; không thể suy chính xác số bước chỉ từ \(n\) đối với mọi đầu vào.

### Bài 2 — Hai danh sách kích thước khác nhau

~~~python
for i in range(n):
    for j in range(m):
        use(i, j)
~~~

**Yêu cầu:** Đếm số lần gọi `use`, rồi xác định chi phí khi \(n=200,m=5\). Có thể nói vô điều kiện \(\Theta(n^2)\) không?

**Lời giải định hướng:**

\[
C(n,m)=nm.
\]

Ở \(n=200,m=5\), có **1.000** lần gọi. Trong mô hình mỗi lời gọi là hằng số, chi phí xử lý cặp là \(\Theta(nm)\) khi \(n,m\) đều biến thiên và dương. Nếu \(m=5\) cố định, chi phí theo riêng \(n\) là \(\Theta(n)\). Không thay \(m\) bằng \(n\) khi chưa có ràng buộc.

### Bài 3 — Tổng tam giác

~~~python
for i in range(n):
    for j in range(i + 1):
        work()
~~~

**Yêu cầu:** Tính số lần gọi `work` khi \(n=5\), và công thức tổng quát.

**Lời giải định hướng:**

\[
C(n)=\sum_{i=0}^{n-1}(i+1)=\frac{n(n+1)}2.
\]

Với \(n=5\), số lượt là \(1+2+3+4+5=15\). Bậc tăng trưởng là \(\Theta(n^2)\) khi mỗi lần gọi `work` có chi phí hằng số.

### Bài 4 — Cận trong chỉ chạy phần phía trên đường chéo

~~~python
for i in range(n):
    for j in range(i + 1, n):
        compare(i, j)
~~~

**Yêu cầu:** Công thức số cặp được xét là gì? Với \(n=4\), số cặp là bao nhiêu?

**Lời giải định hướng:** Vòng lặp chỉ duyệt mỗi cặp chỉ số \(i<j\) đúng một lần:

\[
C(n)=\frac{n(n-1)}2.
\]

Với \(n=4\), có \(6\) cặp. Không tính các cặp \((i,i)\) và không đếm lại cặp đảo ngược \((j,i)\).

### Bài 5 — Tăng gấp đôi

~~~python
k = 1
steps = 0
while k < n:
    k *= 2
    steps += 1
~~~

**Yêu cầu:** Với \(n=1,16,17\), số lượt là bao nhiêu? Viết công thức cho \(n\ge1\).

**Lời giải định hướng:** Các lượt lần lượt là **0**, **4**, **5**. Điều kiện sau \(t\) lượt là \(2^t\ge n\), nên:

\[
C(n)=\lceil\log_2 n\rceil.
\]

Điều kiện `k < n` quan trọng: nếu thay bằng `k <= n`, số lượt tại các lũy thừa của 2 sẽ khác.

### Bài 6 — Chia đôi cho đến 0

~~~python
while n > 0:
    n //= 2
    count += 1
~~~

Giả sử \(n\ge1\).

**Yêu cầu:** Với \(n=13\), có bao nhiêu lượt? Phân biệt với vòng lặp `while n > 1`.

**Lời giải định hướng:** Chuỗi với `n=13` là \(13\to6\to3\to1\to0\), có **4** lượt. Tổng quát `while n > 0` thực hiện \(\lfloor\log_2n\rfloor+1\) lượt. Nếu điều kiện là `n>1`, nó dừng ở 1 và có \(\lfloor\log_2n\rfloor\) lượt.

### Bài 7 — Có phải \(O(n^2)\) chỉ vì có hai vòng `for`?

~~~python
for x in a:
    process(x)
for y in b:
    process(y)
~~~

**Yêu cầu:** Với `len(a)=n`, `len(b)=m`, đếm số lời gọi và bậc thời gian khi một lời gọi có chi phí hằng số.

**Lời giải định hướng:** Có đúng \(n+m\) lượt gọi, vì hai vòng chạy **liên tiếp**. Thời gian \(\Theta(n+m)\) cho phần xử lý, không phải \(\Theta(nm)\). Nếu cả hai độ dài bằng \(n\), số lượt là \(2n\), thuộc \(\Theta(n)\).

### Bài 8 — Kích thước bit của một số nguyên

Một số nguyên dương \(N\) có đúng \(b=20\) bit khi viết nhị phân không dấu.

**Yêu cầu:** \(N\) nằm trong đoạn nào? Vòng lặp chạy đúng \(N\) lượt có bậc nào theo \(b\)?

**Lời giải định hướng:**

\[
2^{19}\le N<2^{20},
\]

tức \(524.288\le N\le1.048.575\). Vòng lặp chạy \(N\) lượt là \(\Theta(2^b)\) theo \(b\) trên lớp các đầu vào có đúng \(b\) bit. Nó là tuyến tính theo **giá trị \(N\)**, nhưng cấp số mũ theo **độ dài biểu diễn \(b\)**.

### Bài 9 — Phân tích chi phí ẩn của cắt danh sách

~~~python
for k in range(1, n + 1):
    prefix = a[:k]
    consume(sum(prefix))
~~~

Giả sử `a` dài \(n\) và các phép cộng trên phần tử có chi phí hằng số.

**Yêu cầu:** Tổng chi phí sao chép và tính tổng là bao nhiêu?

**Lời giải định hướng:** Ở lượt \(k\), cắt danh sách có chi phí \(\Theta(k)\), và `sum(prefix)` cũng có chi phí \(\Theta(k)\). Tổng:

\[
\sum_{k=1}^n\Theta(k)=\Theta(n^2).
\]

Dù vòng ngoài chỉ có \(n\) lượt, bên trong có hai thao tác tỷ lệ với \(k\). Bộ nhớ phụ **đỉnh** cho `prefix` là \(O(n)\), không phải tổng mọi bản sao cùng tồn tại nếu biến được gán lại và các bản sao cũ được giải phóng.

### Bài 10 — Đồ thị và cách biểu diễn

Một đồ thị có \(V=1.000\) đỉnh và \(E=2.000\) cạnh.

**Yêu cầu:** Nếu thuật toán duyệt toàn bộ đỉnh và cạnh bằng danh sách kề, biểu thức chi phí phù hợp là gì? Nếu thay bằng ma trận kề và quét mọi hàng thì sao?

**Lời giải định hướng:** Với danh sách kề, công việc thường tỷ lệ \(V+E\), tức \(\Theta(V+E)\) dưới giả định duyệt đầy đủ. Với ma trận kề, quét mọi hàng có \(\Theta(V^2)\) ô, tức khoảng một triệu ô khi \(V=1.000\). Các con số này là **đơn vị thao tác trừu tượng**, không phải dự báo trực tiếp số mili giây; cần xét loại cạnh và chi phí mỗi phép kiểm tra.

### Bài 11 — Đệ quy chia để trị

Cho \(n=2^k\) và:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d.
\]

**Yêu cầu:** Tính \(T(8)\) dưới dạng \(c,d\) và suy ra bậc tiệm cận.

**Lời giải định hướng:** Có ba tầng trộn với tổng công việc mỗi tầng là \(8c\), và tám lá cơ sở:

\[
T(8)=8d+24c.
\]

Tổng quát \(T(n)=dn+cn\log_2n=\Theta(n\log n)\) khi \(c,d\) là hằng số dương. Không được quên chi phí **trộn** sau hai lời gọi con.

### Bài 12 — Mô hình I/O theo khối

Một tệp gồm \(N=10.000\) bản ghi được lưu liên tiếp, mỗi khối chứa \(B=100\) bản ghi.

**Yêu cầu:** Nếu phải quét toàn bộ tệp và mỗi khối được đọc đúng một lần, số lượt đọc khối là bao nhiêu? Có thể nói chi phí CPU của việc xử lý từng bản ghi cũng bằng 100 không?

**Lời giải định hướng:**

\[
\left\lceil\frac{10000}{100}\right\rceil=100
\]

lượt đọc khối. Tuy nhiên việc xét **từng bản ghi** vẫn gồm 10.000 lượt xử lý bản ghi trong mô hình đó. **I/O** và **CPU** là hai đại lượng khác nhau, không được thay thế cho nhau.

### Bài 13 — Trung bình của tìm kiếm tuyến tính

Danh sách dài \(n=5\). Xác suất mục tiêu không có là \(q=1/4\). Khi có, vị trí đầu tiên xuất hiện phân bố đều trên 5 chỉ số.

**Yêu cầu:** Tính kỳ vọng số so sánh.

**Lời giải định hướng:** Nếu không có mục tiêu, cần 5 lần so sánh. Nếu có, kỳ vọng là \((5+1)/2=3\). Vậy:

\[
E[C]=\frac14\times5+\frac34\times3=3.5.
\]

Giá trị 3,5 là **kỳ vọng**, không phải số lần so sánh của một lần chạy cụ thể, vì số so sánh luôn nguyên.

### Bài 14 — Chi phí theo kích thước khóa

Một danh sách có \(n\) chuỗi, mỗi chuỗi dài không quá \(L\) ký tự. Tìm phần tử bằng một chuỗi mục tiêu.

**Yêu cầu:** Nếu so sánh hai chuỗi tốn tối đa \(O(L)\), cận trên thời gian tìm kiếm tuyến tính là gì?

**Lời giải định hướng:** Có nhiều nhất \(n\) phép so sánh; mỗi phép có thể đọc tới \(L\) ký tự. Vì vậy cận trên là \(O(nL)\). Nếu \(L\) được cố định và nhỏ, có thể rút về \(O(n)\), nhưng cần **nêu rõ giả định** này.

### Bài 15 — Độ phức tạp và công việc xuất dữ liệu

Một chương trình liệt kê tất cả chuỗi bit độ dài \(n\) và ghi từng chuỗi ra tệp.

**Yêu cầu:** Có bao nhiêu chuỗi? Có thể chạy trong \(O(n)\) lượt ghi bit không?

**Lời giải định hướng:** Có \(2^n\) chuỗi; mỗi chuỗi chứa \(n\) bit. Chỉ riêng việc ghi đủ nội dung đã cần \(\Omega(n2^n)\) thao tác ghi bit trong mô hình ghi tuần tự từng bit. Không thể đạt \(O(n)\) số thao tác ghi bit nếu vẫn phải tạo đầy đủ đầu ra đó.

### Bài 16 — So sánh thuật toán qua hai mục tiêu

Cho hai cách phát hiện khóa trùng:

- A: so sánh mọi cặp, dùng \(O(1)\) bộ nhớ phụ nhưng có thể cần \(\Theta(n^2)\) so sánh.
- B: dùng bảng băm, thông thường \(O(n)\) thời gian kỳ vọng trong mô hình khóa băm phù hợp và \(O(n)\) bộ nhớ phụ.

**Yêu cầu:** Có thể nói B tốt hơn A trên **mọi** máy, mọi kích thước và mọi loại khóa không?

**Lời giải định hướng:** Không. Cần xét bộ nhớ giới hạn, chi phí băm và so sánh, nguy cơ va chạm, hằng số thời gian và đặc tả khóa. Với \(n\) lớn và băm phù hợp, B thường có lợi thế. Với \(n\) rất nhỏ hoặc thiếu bộ nhớ, A có thể phù hợp hơn. So sánh phải dựa trên **đúng cùng mục tiêu** và cùng giả định.

## 18. Ghi nhớ cốt lõi

Khi nhìn một đoạn mã và muốn nói về chi phí, hãy giữ bốn nguyên tắc:

1. **Định nghĩa kích thước trước.** Số phần tử, số bit, số cạnh, số hàng, số byte hoặc nhiều biến kích thước — không giả định mọi bài toán có cùng một \(n\).
2. **Định nghĩa phép toán trước.** Có thể đếm so sánh, phép toán số học, truy cập bộ nhớ, số khối I/O hoặc số byte truyền, tùy câu hỏi.
3. **Đếm theo cấu trúc thực sự.** Vòng lặp liên tiếp thì cộng; vòng lặp lồng nhau cần xét cận; đệ quy cần truy hồi; thư viện có chi phí bên trong; kết quả có thể phải tốn thời gian để xuất.
4. **Nêu rõ loại bảo đảm.** Kích thước giống nhau chưa chắc số bước giống nhau; trường hợp xấu, tốt nhất, kỳ vọng và khấu hao là các câu hỏi khác nhau.

Một phát biểu tốt thường có dạng:

> “Với dãy \(n\) số nguyên máy, trong mô hình truy cập mảng và so sánh số nguyên tốn hằng số, tìm kiếm tuyến tính vị trí đầu tiên cần nhiều nhất \(n\) lần so sánh và có thời gian xấu nhất \(\Theta(n)\), bộ nhớ phụ \(O(1)\).”

Câu này mạnh hơn nhiều so với “thuật toán nhanh và có độ phức tạp \(O(n)\)” bởi nó nói rõ **đối tượng**, **thước đo**, **mô hình** và **trường hợp**. Từ cách phân tích ấy, ta mới có cơ sở so sánh thuật toán, dự báo khả năng mở rộng, cân nhắc cấu trúc dữ liệu và hiểu vì sao chương trình vận hành khác nhau trên CPU, bộ nhớ, đĩa, cơ sở dữ liệu và mạng.
