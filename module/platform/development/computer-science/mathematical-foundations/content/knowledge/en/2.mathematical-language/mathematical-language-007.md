# Ký hiệu tổng, tích và các quy ước biên

Trong khoa học máy tính, nhiều đại lượng được tạo bằng cách cộng hoặc nhân một họ giá trị: tổng số thao tác của các vòng lặp, tổng chi phí các cạnh, tích số lựa chọn qua nhiều bước hoặc xác suất của một chuỗi sự kiện theo mô hình phù hợp.

Ký hiệu tổng `∑` và tích `∏` giúp viết những phép tính này gọn hơn. Nhưng sự ngắn gọn chỉ có ích khi bạn đọc đúng chỉ số, cận và trường hợp không có số hạng nào. Nhầm cận cuối có thể thêm một phép toán; khởi tạo tích bằng `0` có thể làm toàn bộ kết quả sai.

Trong chương **Ngôn ngữ toán học**, bài học này tập trung vào tổng và tích hữu hạn của các số, cách chuyển chúng thành vòng lặp, các quy ước biên và những điều kiện cần giữ khi biến đổi.

## 1. Cấu tạo của ký hiệu tổng

Biểu thức:

\[
\sum_{k=m}^{n}a_k
\]

được đọc là “tổng của `a_k` khi `k` chạy từ `m` đến `n`”.

Trong phạm vi bài học, `m,n` là các số nguyên. Nếu `m≤n`, biểu thức được khai triển thành:

\[
a_m+a_{m+1}+\cdots+a_n.
\]

Có bốn thành phần cần đọc:

| Thành phần | Vai trò |
|---|---|
| `∑` | Yêu cầu cộng các số hạng |
| `k` | Chỉ số chạy |
| `m` và `n` | Cận dưới và cận trên, đều được tính |
| `a_k` | Số hạng được cộng ở mỗi giá trị của chỉ số |

Ví dụ:

\[
\sum_{k=2}^{5}k^2
=2^2+3^2+4^2+5^2
=54.
\]

Cận trên không phải số lần cộng. Ở đây có bốn số hạng, không phải năm.

### 1.1. Chỉ số là một biến cục bộ

Tên chỉ số có thể thay đổi nếu thay nhất quán:

\[
\sum_{k=1}^{n}k^2
=
\sum_{j=1}^{n}j^2.
\]

Hai biểu thức chọn cùng các giá trị và cộng cùng các số hạng. Chữ `k` hay `j` không thay đổi kết quả.

Không được đổi tên ở một nơi rồi quên nơi khác. Chẳng hạn, `∑_{j=1}^n k²` không còn mang ý nghĩa “cộng các bình phương từ `1` đến `n`” nếu `k` không phải chỉ số chạy.

### 1.2. Phân biệt chỉ số chạy với tham số

Trong:

\[
\sum_{k=1}^{n}c\,k,
\]

`k` thay đổi, còn `c` và `n` được giữ cố định trong phép tổng này.

Với `c=3`, `n=4`:

\[
\sum_{k=1}^{4}3k=3+6+9+12=30.
\]

Khi phân tích thuật toán, `n` thường là kích thước đầu vào. Ta xem nó là tham số của hàm chi phí, còn `k` mô tả từng bước hoặc từng nhóm thao tác.

## 2. Cấu tạo của ký hiệu tích

Tương tự:

\[
\prod_{k=m}^{n}a_k
\]

được đọc là “tích của `a_k` khi `k` chạy từ `m` đến `n`”.

Với `m≤n`:

\[
\prod_{k=m}^{n}a_k
=a_m a_{m+1}\cdots a_n.
\]

Ví dụ:

\[
\prod_{k=2}^{5}k
=2\cdot3\cdot4\cdot5
=120.
\]

Nếu họ giá trị là `a_1=2, a_2=3, a_3=4`, thì:

\[
\sum_{k=1}^{3}a_k=9,
\qquad
\prod_{k=1}^{3}a_k=24.
\]

Tổng kết hợp bằng phép cộng; tích kết hợp bằng phép nhân. Không được thay ký hiệu chỉ vì cả hai đều “gom nhiều giá trị”.

### 2.1. Tích có thể chứa số âm hoặc số không

Ví dụ:

\[
\prod_{k=1}^{3}(-2)=-8.
\]

Nếu ít nhất một thừa số của một tích hữu hạn bằng `0`, tích bằng `0`. Chẳng hạn:

\[
\prod_{k=0}^{4}k=0,
\]

vì thừa số tại `k=0` bằng `0`.

Điều này khác với tích rỗng. Tích rỗng không chứa thừa số nào, còn tích trên có năm thừa số và một trong số đó bằng không.

### 2.2. Nêu rõ loại phép nhân

Trong bài học, các số hạng và thừa số là số nguyên hoặc số thực trong tính toán chính xác, trừ khi nói khác.

Nếu sau này dùng ký hiệu tích cho ma trận, phép hợp thành hàm hoặc đối tượng không giao hoán, thứ tự có thể ảnh hưởng kết quả. Khi đó, phải xác định rõ thứ tự của phép tích, không tự áp dụng quy tắc đổi chỗ của phép nhân số thực.

## 3. Cận được tính cả hai đầu

Với `m≤n`, số chỉ số nguyên từ `m` đến `n`, tính cả hai đầu, là:

\[
n-m+1.
\]

Ví dụ, từ `3` đến `7` có các chỉ số `3,4,5,6,7`, tức năm giá trị.

Một số dạng thường gặp:

| Dạng | Điều kiện | Số số hạng hoặc thừa số |
|---|---|---:|
| `∑_{k=1}^n a_k` hoặc `∏_{k=1}^n a_k` | `n≥0` | `n` |
| `∑_{k=0}^{n−1} a_k` hoặc `∏_{k=0}^{n−1} a_k` | `n≥0` | `n` |
| `∑_{k=0}^{n} a_k` hoặc `∏_{k=0}^{n} a_k` | `n≥0` | `n+1` |
| `∑_{k=m}^{n} a_k` hoặc `∏_{k=m}^{n} a_k` | `m≤n` | `n−m+1` |

Khi `n=0`, hai dòng đầu là trường hợp rỗng. Quy ước của chúng sẽ được trình bày ở phần tiếp theo.

### 3.1. Cận bằng nhau chỉ có một giá trị

Nếu số hạng được xác định tại `m`:

\[
\sum_{k=m}^{m}a_k=a_m,
\qquad
\prod_{k=m}^{m}a_k=a_m.
\]

Không có quy tắc nào nói “cận bằng nhau thì kết quả bằng không”. Với một giá trị chỉ số, tổng và tích đều nhận đúng giá trị của số hạng hoặc thừa số đó.

### 3.2. Phép tổng không tự chạy lùi

Trong bài học, ký hiệu từ `m` đến `n` chọn các số nguyên thỏa `m≤k≤n`. Nếu `m>n`, không có chỉ số nào.

Vì vậy, `∑_{k=5}^{3}a_k` được hiểu là tổng rỗng, không phải `a_5+a_4+a_3`.

Nếu muốn duyệt theo chiều giảm, cần mô tả điều đó rõ ràng, chẳng hạn bằng một dãy chỉ số hoặc bằng cách đổi biến. Không nên suy ý nghĩa của cận chỉ từ cách một vòng lặp cụ thể có thể chạy.

## 4. Tổng rỗng bằng không, tích rỗng bằng một

Quy ước:

\[
\sum_{k\in\varnothing}a_k=0,
\qquad
\prod_{k\in\varnothing}a_k=1.
\]

Theo quy ước cận của bài học, khi `m>n`:

\[
\sum_{k=m}^{n}a_k=0,
\qquad
\prod_{k=m}^{n}a_k=1.
\]

Các giá trị này không được chọn ngẫu nhiên. Chúng là phần tử trung hòa của phép kết hợp đang dùng.

### 4.1. Vì sao tổng rỗng bằng không?

Khi tích lũy một tổng, ban đầu chưa có số hạng. Ta khởi tạo:

```text
total = 0
với mỗi giá trị cần cộng:
    total = total + giá_trị
```

Nếu không có giá trị nào, kết quả giữ nguyên là `0`. Thêm một nhóm rỗng cũng không làm tổng cũ thay đổi:

\[
s+0=s.
\]

### 4.2. Vì sao tích rỗng bằng một?

Khi tích lũy một tích, ta khởi tạo:

```text
result = 1
với mỗi giá trị cần nhân:
    result = result * giá_trị
```

Nếu không có giá trị nào, kết quả là `1`. Thêm một nhóm thừa số rỗng không làm tích cũ thay đổi:

\[
p\cdot1=p.
\]

Nếu khởi tạo tích bằng `0`, mọi tích sau đó đều bằng `0`, kể cả khi các thừa số đều khác không.

### 4.3. Tách đoạn vẫn hoạt động ở biên

Với `n≥1`:

\[
\sum_{k=1}^{n}a_k
=
\left(\sum_{k=1}^{n-1}a_k\right)+a_n,
\]

và:

\[
\prod_{k=1}^{n}a_k
=
\left(\prod_{k=1}^{n-1}a_k\right)a_n.
\]

Khi `n=1`, tổng bên trong là tổng rỗng bằng `0`, nên vế phải là `0+a_1=a_1`. Tích bên trong là tích rỗng bằng `1`, nên vế phải là `1·a_1=a_1`.

Quy ước biên giúp một công thức chung làm việc ngay tại trường hợp nhỏ nhất.

### 4.4. Giai thừa của không

Với số nguyên `n≥0`, có thể định nghĩa:

\[
n!=\prod_{k=1}^{n}k.
\]

Do đó:

\[
0!=\prod_{k=1}^{0}k=1.
\]

Ở đây không có thừa số `0`. Cận dưới là `1`, cận trên là `0`, nên tập chỉ số rỗng.

Từ góc nhìn đếm, có đúng một cách sắp xếp toàn bộ phần tử của một tập rỗng: thứ tự rỗng. Điều này cũng phù hợp với `0!=1`.

## 5. Đọc miền chỉ số trước khi tính

Không phải mọi chỉ số đều hợp lệ cho mọi số hạng.

Ví dụ:

\[
\sum_{k=1}^{3}\frac1k
=1+\frac12+\frac13
\]

được xác định trên số thực. Nhưng:

\[
\sum_{k=0}^{3}\frac1k
\]

không được xác định theo phép chia số thực thông thường vì có số hạng `1/0`.

Ký hiệu tổng không làm một phép toán vốn không xác định trở nên hợp lệ.

Các trường hợp thường phải kiểm tra:

- Chỉ số có vượt phạm vi của dãy hoặc mảng không?
- Mẫu số có bằng không không?
- Biểu thức trong căn hoặc logarit có thuộc miền đang dùng không?
- Cận có phụ thuộc vào biến nào chưa được xác định không?

Một tổng rỗng không cần tính giá trị của số hạng ở bất kỳ chỉ số nào. Nhưng khi phát biểu công thức cho nhiều giá trị của tham số, vẫn phải bảo đảm tất cả số hạng thực sự được chọn đều có nghĩa.

## 6. Tổng và tích theo tập chỉ số

Thay vì chỉ dùng một đoạn số nguyên, có thể viết:

\[
\sum_{k\in I}a_k,
\qquad
\prod_{k\in I}a_k,
\]

với `I` là một tập chỉ số hữu hạn.

Ví dụ:

\[
\sum_{k\in\{1,3,5\}}k^2
=1^2+3^2+5^2
=35.
\]

Hoặc tổng chi phí của các cạnh trong một tập `E`:

\[
\sum_{e\in E}w(e).
\]

Cách viết này thường gặp khi mô hình hóa đồ thị, nhóm đối tượng hoặc dữ liệu được lọc theo điều kiện.

### 6.1. Điều kiện dưới dấu tổng giới hạn chỉ số

Ví dụ:

\[
\sum_{\substack{1\le k\le6\\k\text{ chẵn}}}k
=2+4+6
=12.
\]

Ta chỉ cộng các số hạng mà chỉ số thỏa toàn bộ điều kiện.

Nếu không có chỉ số nào thỏa điều kiện, kết quả là tổng rỗng hoặc tích rỗng tương ứng.

### 6.2. Lặp giá trị khác với lặp chỉ số

Cho dãy:

\[
a_1=1,\qquad a_2=1,\qquad a_3=2.
\]

Khi đó:

\[
\sum_{k=1}^{3}a_k=1+1+2=4.
\]

Hai giá trị `1` đều được cộng vì chúng nằm ở hai chỉ số khác nhau.

Ngược lại:

\[
\sum_{x\in\{1,2\}}x=3.
\]

Một tập hợp không chứa một phần tử nhiều lần. Nếu thay dãy bằng tập giá trị mà không chú ý, ta có thể mất thông tin về số lần xuất hiện.

Điều tương tự đúng với tích: tích các giá trị của một dãy không nhất thiết bằng tích trên tập các giá trị phân biệt của dãy.

## 7. Đổi chỉ số mà không đổi số hạng

Đổi chỉ số là thay cách đánh số nhưng giữ nguyên các giá trị được kết hợp.

### 7.1. Chuyển giữa chỉ số bắt đầu từ không và từ một

Với `n≥0`:

\[
\sum_{k=0}^{n-1}a_k
=
\sum_{j=1}^{n}a_{j-1}.
\]

Đặt `j=k+1`:

- `k=0` tương ứng `j=1`.
- `k=n−1` tương ứng `j=n`.
- Số hạng `a_k` trở thành `a_{j−1}`.

Tích cũng có phép đổi chỉ số tương tự:

\[
\prod_{k=0}^{n-1}a_k
=
\prod_{j=1}^{n}a_{j-1}.
\]

Nếu `n=0`, cả hai vế của công thức tổng bằng `0`; cả hai vế của công thức tích bằng `1`.

### 7.2. Không chỉ đổi cận

Biểu thức:

\[
\sum_{k=0}^{n-1}a_k
\]

không thể tự thay bằng:

\[
\sum_{k=1}^{n}a_k.
\]

Biểu thức đầu dùng `a_0,...,a_{n−1}`; biểu thức sau dùng `a_1,...,a_n`. Chúng bỏ và thêm các số hạng khác nhau.

Quy trình đổi chỉ số an toàn:

1. Viết quan hệ giữa chỉ số cũ và mới.
2. Đổi cả hai cận.
3. Đổi biểu thức số hạng.
4. Kiểm tra số hạng đầu và cuối.

## 8. Một số quy tắc biến đổi hữu hạn

Các quy tắc dưới đây áp dụng cho các số thực hoặc số nguyên trong tính toán chính xác, với cùng miền chỉ số hữu hạn và các biểu thức đều xác định.

### 8.1. Tính tuyến tính của tổng

\[
\sum_{k=1}^{n}(a_k+b_k)
=
\sum_{k=1}^{n}a_k
+
\sum_{k=1}^{n}b_k.
\]

Nếu `c` không phụ thuộc `k`:

\[
\sum_{k=1}^{n}ca_k
=
c\sum_{k=1}^{n}a_k.
\]

Ví dụ:

\[
\sum_{k=1}^{4}(2k+3)
=
2\sum_{k=1}^{4}k+\sum_{k=1}^{4}3
=2\cdot10+4\cdot3
=32.
\]

Khi cộng một hằng số, phải nhân với số số hạng, không mặc nhiên nhân với cận trên trong mọi dạng cận.

### 8.2. Nhân hai họ thừa số theo cùng chỉ số

\[
\prod_{k=1}^{n}(a_kb_k)
=
\left(\prod_{k=1}^{n}a_k\right)
\left(\prod_{k=1}^{n}b_k\right).
\]

Đây là hệ quả của tính kết hợp và giao hoán của phép nhân số.

Nhưng không có quy tắc:

\[
\prod_{k=1}^{n}(a_k+b_k)
=
\prod_{k=1}^{n}a_k+\prod_{k=1}^{n}b_k
\]

trong trường hợp tổng quát.

Với `n=2`, vế trái khai triển thành:

\[
(a_1+b_1)(a_2+b_2)
=a_1a_2+a_1b_2+b_1a_2+b_1b_2.
\]

Nếu chỉ giữ hai tích `a_1a_2` và `b_1b_2`, ta đã bỏ các số hạng chéo.

### 8.3. Tổng các tích không phải tích các tổng

Nói chung:

\[
\sum_{k=1}^{n}a_kb_k
\ne
\left(\sum_{k=1}^{n}a_k\right)
\left(\sum_{k=1}^{n}b_k\right).
\]

Ví dụ, với `a=(1,2)` và `b=(3,4)`:

\[
1\cdot3+2\cdot4=11,
\]

còn:

\[
(1+2)(3+4)=21.
\]

Hai biểu thức đếm những nhóm tích khác nhau.

### 8.4. Tổng rút gọn

Với dãy `b_0,...,b_n` và `n≥0`:

\[
\sum_{k=1}^{n}(b_k-b_{k-1})=b_n-b_0.
\]

Khi khai triển, các số hạng ở giữa triệt tiêu:

\[
(b_1-b_0)+(b_2-b_1)+\cdots+(b_n-b_{n-1}).
\]

Khi `n=0`, vế trái là tổng rỗng bằng `0`; vế phải là `b_0−b_0=0`. Công thức vẫn đúng tại biên.

Tổng này hữu ích khi cộng các thay đổi qua từng bước để tìm thay đổi tổng thể.

## 9. Tổng lồng nhau và cận phụ thuộc

Một tổng có thể nằm bên trong tổng khác:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1.
\]

Cách đọc:

1. Giữ một giá trị `i`.
2. Tính tổng bên trong theo `j` từ `1` đến `i`.
3. Cộng các kết quả theo `i`.

Với mỗi `i`, tổng bên trong có `i` số hạng bằng `1`, nên:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1
=
\sum_{i=1}^{n}i
=
\frac{n(n+1)}2.
\]

Nếu `n=0`, tổng ngoài rỗng và giá trị là `0`.

### 9.1. Diễn giải bằng vòng lặp

```text
count = 0
với i từ 1 đến n, tính cả n:
    với j từ 1 đến i, tính cả i:
        count = count + 1
```

Không thể nói “hai vòng lặp nên chính xác có `n²` lần tăng”. Vòng trong có số lần chạy phụ thuộc `i`.

### 9.2. Đổi thứ tự phải giữ đúng miền cặp chỉ số

Miền đang xét là:

\[
1\le j\le i\le n.
\]

Nếu đổi sang chọn `j` trước, với mỗi `j`, chỉ số `i` phải chạy từ `j` đến `n`. Vì vậy:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}a_{i,j}
=
\sum_{j=1}^{n}\sum_{i=j}^{n}a_{i,j}.
\]

Đổi thứ tự tổng hữu hạn được phép trong tính toán chính xác, nhưng đổi cận sai sẽ chọn những cặp chỉ số khác.

Ví dụ, thay bằng `∑_{j=1}^n ∑_{i=1}^n a_{i,j}` tạo miền hình vuông, gồm cả các cặp vốn không thuộc miền tam giác ban đầu.

### 9.3. Đếm các cặp vị trí khác nhau

Với `n≥0` vị trí đánh số từ `0` đến `n−1`, số cặp `i<j` là:

\[
\sum_{i=0}^{n-1}\sum_{j=i+1}^{n-1}1
=
\frac{n(n-1)}2.
\]

Ở `i=n−1`, tổng trong rỗng vì không còn `j` lớn hơn `i` trong phạm vi. Khi `n=0` hoặc `n=1`, không có cặp hợp lệ và kết quả bằng `0`.

Quy ước tổng rỗng giúp diễn đạt cùng một công thức cho cả các trường hợp nhỏ này.

## 10. Chuyển công thức thành vòng lặp

Cho mảng có `n≥0` phần tử và các chỉ số hợp lệ `0≤k<n`.

Tổng:

\[
S=\sum_{k=0}^{n-1}a_k.
\]

Mã giả:

```text
total = 0
k = 0
trong khi k < n:
    total = total + a[k]
    k = k + 1
trả về total
```

Tích:

\[
P=\prod_{k=0}^{n-1}a_k.
\]

Mã giả:

```text
result = 1
k = 0
trong khi k < n:
    result = result * a[k]
    k = k + 1
trả về result
```

Với mảng rỗng, vòng lặp không chạy. Hai giá trị trả về lần lượt là `0` và `1`.

### 10.1. Bất biến cho phép tích lũy

Ở đầu vòng lặp tổng, sau khi đã xử lý `k` phần tử:

\[
\operatorname{total}
=
\sum_{j=0}^{k-1}a_j.
\]

- Khi `k=0`, vế phải là tổng rỗng bằng `0`, khớp khởi tạo.
- Mỗi bước thêm `a_k`, nên giá trị mới là tổng của đoạn đầu dài `k+1`.
- Khi `k=n`, bất biến cho đúng tổng cần tính.

Với tích, bất biến tương ứng là:

\[
\operatorname{result}
=
\prod_{j=0}^{k-1}a_j.
\]

Giá trị khởi tạo `1` chính là điều cần để bất biến đúng tại `k=0`.

Như vậy, quy ước biên liên hệ trực tiếp với chứng minh tính đúng đắn của vòng lặp, không chỉ là một chi tiết ký hiệu.

### 10.2. Cận đóng và điều kiện vòng lặp

Biểu thức `∑_{k=0}^{n−1}a_k` dùng cận trên được tính, nhưng vòng lặp có thể dùng điều kiện `k<n`. Hai cách chọn cùng tập chỉ số.

Các lỗi thường gặp là:

- Dùng `k≤n` cho mảng có `n` phần tử, dẫn đến truy cập `a[n]`.
- Dùng `k<n−1`, bỏ mất phần tử cuối.
- Khởi tạo tích bằng `0`.
- Bắt đầu tổng bằng phần tử đầu mà chưa xử lý trường hợp mảng rỗng.

Để kiểm tra, hãy thử `n=0`, `n=1` và một dãy ngắn có các giá trị phân biệt.

## 11. Tính toán chính xác và số máy

Các đẳng thức đại số trong bài được hiểu trên các phép toán chính xác. Khi lập trình, còn có giới hạn biểu diễn.

### 11.1. Số nguyên có thể tràn

Tổng hoặc tích có thể lớn hơn miền biểu diễn của kiểu số đang dùng. Tích thường tăng rất nhanh; một công thức đúng về mặt toán không bảo đảm biến của chương trình chứa được kết quả.

Cần lựa chọn kiểu biểu diễn và kiểm tra giới hạn theo yêu cầu. Không nên xem giá trị sai do tràn là một sai sót của ký hiệu tổng hoặc tích.

### 11.2. Số dấu phẩy động có sai số làm tròn

Phép cộng số thực là kết hợp:

\[
(a+b)+c=a+(b+c).
\]

Phép cộng số dấu phẩy động có thể cho kết quả khác khi đổi cách nhóm do làm tròn ở các bước trung gian.

Vì vậy, đổi thứ tự cộng một tổng hữu hạn có thể giữ nguyên giá trị toán học nhưng thay đổi giá trị tính được trên máy. Điều tương tự có thể xảy ra với tích, tràn hoặc giá trị quá nhỏ để biểu diễn.

Khi phân tích một thuật toán số, cần phân biệt:

- Công thức toán cần tính.
- Thứ tự và cách nhóm phép tính.
- Sai số của biểu diễn và phép toán.

### 11.3. Tổng hữu hạn khác chuỗi vô hạn

Trong bài học, các tập chỉ số đều hữu hạn. Với tổng vô hạn, cần thêm khái niệm hội tụ và những điều kiện cho phép đổi thứ tự hoặc biến đổi.

Không nên lấy quy tắc đổi thứ tự của tổng hữu hạn rồi áp dụng cho mọi chuỗi vô hạn mà không kiểm tra điều kiện.

## 12. Bảng các quy ước biên cần nhớ

| Trường hợp | Tổng | Tích |
|---|---|---|
| Một chỉ số `k=m` | `a_m` | `a_m` |
| Không có chỉ số | `0` | `1` |
| `k=1,...,n`, `n≥0` | Có `n` số hạng | Có `n` thừa số |
| `k=0,...,n`, `n≥0` | Có `n+1` số hạng | Có `n+1` thừa số |
| Có một giá trị bằng `0` trong miền không rỗng | Chỉ đóng góp số hạng `0` | Làm cả tích bằng `0` |
| Một giá trị được chọn không xác định | Phép tổng chưa có nghĩa theo miền đã chọn | Phép tích chưa có nghĩa theo miền đã chọn |

Khi ký hiệu của một nguồn tài liệu khác có quy ước riêng, cần đọc quy ước đó. Trong các bài toán hữu hạn ở đây, cận dưới lớn hơn cận trên biểu thị miền chỉ số rỗng.

## 13. Bài tập tự kiểm tra

### Bài 1 — Khai triển và đếm số hạng

Tính:

\[
\sum_{k=3}^{6}(k-1).
\]

**Gợi ý trả lời:** có bốn số hạng: `2+3+4+5=14`.

### Bài 2 — Tích và cận một phần tử

Tính:

\[
\prod_{k=4}^{4}(k+2).
\]

**Gợi ý trả lời:** chỉ có một thừa số là `6`, nên kết quả bằng `6`.

### Bài 3 — Hai miền rỗng

Theo quy ước của bài, tính:

\[
\sum_{k=2}^{1}k,
\qquad
\prod_{k=2}^{1}k.
\]

**Gợi ý trả lời:** lần lượt là `0` và `1`. Không có chỉ số nguyên nào thỏa `2≤k≤1`.

### Bài 4 — Không nhầm tích rỗng với tích có số không

So sánh:

\[
\prod_{k=1}^{0}k
\quad\text{và}\quad
\prod_{k=0}^{0}k.
\]

**Gợi ý trả lời:** biểu thức đầu bằng `1` vì rỗng; biểu thức sau bằng `0` vì có một thừa số tại `k=0`.

### Bài 5 — Đổi chỉ số

Viết `∑_{k=0}^{n−1}(k+1)²` thành tổng có chỉ số bắt đầu từ `1`.

**Gợi ý trả lời:** đặt `j=k+1`, được `∑_{j=1}^n j²`. Cần đổi cả cận và số hạng.

### Bài 6 — Số lần tăng trong vòng lặp

Một chương trình có vòng ngoài `i=1,...,4`, vòng trong `j=1,...,i`; mỗi bước trong tăng biến đếm một lần. Kết quả là bao nhiêu?

**Gợi ý trả lời:** `1+2+3+4=10`, tương ứng `∑_{i=1}^4 ∑_{j=1}^i 1`.

### Bài 7 — Dãy và tập giá trị

Cho dãy `[2,2,3]`. Tổng theo các vị trí và tổng trên tập các giá trị phân biệt có giống nhau không?

**Gợi ý trả lời:** không. Tổng theo vị trí là `7`; tổng trên tập `{2,3}` là `5`.

### Bài 8 — Tìm lỗi miền xác định

Biểu thức `∑_{k=0}^2 1/k` có được xác định trên số thực không?

**Gợi ý trả lời:** không, vì chứa `1/0`. Nếu chủ ý chỉ cộng `k=1,2`, phải đổi miền chỉ số.

### Bài 9 — Kiểm tra bất biến của tích

Vì sao chương trình nhân lần lượt các phần tử không nên khởi tạo biến tích bằng `0`?

**Gợi ý trả lời:** trước khi xử lý phần tử nào, giá trị cần khớp tích rỗng là `1`. Khởi tạo bằng `0` vừa sai ở đầu vào rỗng, vừa khiến mọi phép nhân tiếp theo vẫn cho `0`.

## 14. Đọc cận như một phần của đặc tả

Ký hiệu tổng hoặc tích không chỉ nói “cộng” hay “nhân”. Nó còn xác định chính xác những giá trị nào được đưa vào phép tính. Đọc đúng cần đủ ba yếu tố: miền chỉ số, biểu thức số hạng và quy ước khi miền rỗng.

Khi phân tích thuật toán, hãy viết tập chỉ số mà vòng lặp thực sự duyệt trước khi dùng công thức. Khi chứng minh, hãy kiểm tra trường hợp khởi đầu và một phần tử. Khi triển khai, hãy nối giá trị khởi tạo `0` hoặc `1` với bất biến cần giữ, rồi kiểm tra giới hạn biểu diễn của dữ liệu.
