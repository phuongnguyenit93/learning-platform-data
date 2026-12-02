# Thuật toán lặp và thuật toán đệ quy

> **Chương:** Nền tảng thuật toán  
> **Trọng tâm:** Hai cách tổ chức phép tính lặp lại — dùng vòng lặp và dùng lời gọi hàm đệ quy — cùng cách lập luận về tính đúng đắn, tính dừng, chi phí thời gian, bộ nhớ và lựa chọn phù hợp trong hệ thống thực.

Một thư viện cần kiểm tra danh sách sách đã mượn để cộng tổng phí trễ hạn. Ta có thể lần lượt duyệt từng bản ghi bằng **vòng lặp**. Nhưng nếu muốn tìm một cuốn sách trong **cây phân loại** gồm nhiều chuyên mục lồng nhau, việc xử lý một chuyên mục rồi áp dụng chính quy trình đó cho các chuyên mục con bằng **đệ quy** lại rất tự nhiên.

Hai kỹ thuật đều mô tả cách giải một bài toán lớn bằng các bước nhỏ. Chúng khác nhau ở **cách duy trì trạng thái và điều khiển tiến trình thực thi**:

- **Lặp** (*iteration*) sử dụng cấu trúc như `for`, `while` để chạy một đoạn xử lý nhiều lần, thường cập nhật các biến điều khiển.
- **Đệ quy** (*recursion*) dùng một hàm gọi lại chính nó, trực tiếp hoặc gián tiếp, để xử lý một phiên bản nhỏ hơn của bài toán.

Không có quy tắc “đệ quy luôn tốt hơn vòng lặp” hay ngược lại. Chọn cách nào phụ thuộc cấu trúc bài toán, yêu cầu về tính đúng, giới hạn tài nguyên, khả năng đọc hiểu và đặc điểm ngôn ngữ thực thi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích cấu trúc **khởi tạo – điều kiện – bước cập nhật** của thuật toán lặp.
2. Xác định **trường hợp cơ sở**, **bước đệ quy** và **đại lượng tiến triển** của thuật toán đệ quy.
3. Dùng **bất biến vòng lặp** và **quy nạp toán học** để giải thích tính đúng đắn.
4. Phân tích số lần thực hiện, chiều sâu lời gọi, thời gian và bộ nhớ phụ trợ.
5. Chuyển đổi giữa phiên bản lặp và đệ quy đối với các bài toán phù hợp.
6. Nhận ra đệ quy chồng lặp, áp dụng ghi nhớ kết quả hoặc quy hoạch động khi thích hợp.
7. Lựa chọn cách thực hiện cho tìm kiếm nhị phân, duyệt cây/đồ thị và xử lý dữ liệu lồng nhau.

## 2. Đặt nền tảng: thuật toán, trạng thái và tính dừng

Một **thuật toán** là quy trình xác định để biến đầu vào thành kết quả theo một đặc tả. Cả lặp và đệ quy đều cần trả lời ba câu hỏi:

1. **Trạng thái hiện tại là gì?** Các biến nào đã mang thông tin về công việc hoàn thành?
2. **Bước tiếp theo làm gì?** Mỗi bước xử lý một phần và cập nhật trạng thái ra sao?
3. **Vì sao quy trình kết thúc?** Khi nào dừng, và điều gì bảo đảm ta tiến gần tới điểm dừng?

Ví dụ tính tổng danh sách số:

```text
Đầu vào: [4, 7, 2]
Đầu ra: 13
Ý tưởng: Cộng lần lượt từng số vào tổng đang có.
```

Biến `tong` giữ **trạng thái tích lũy**. Với đệ quy, trạng thái có thể nằm trong **tham số lời gọi hàm** và các giá trị đang chờ trả về. Hai cách có thể thực hiện cùng một phép tính, nhưng không nhất thiết dùng cùng thời gian và lượng bộ nhớ.

### 2.1. Đặc tả phải có trường hợp biên

Với hàm tính tổng một danh sách số nguyên:

- **Đầu vào:** danh sách hữu hạn chứa các số nguyên.
- **Đầu ra:** tổng các phần tử.
- **Danh sách rỗng:** kết quả là 0.
- **Không làm thay đổi danh sách:** nếu đó là yêu cầu của bài toán.

Với hàm giai thừa \(n!\):

- **Đầu vào hợp lệ:** số nguyên \(n\ge0\).
- **Kết quả:** tích \(1\cdot2\cdots n\).
- **Quy ước:** \(0!=1\).
- **Đầu vào âm:** cần bị từ chối hoặc xử lý theo một hợp đồng khác đã thống nhất, không tự động cho vào thuật toán.

Đặc tả rõ giúp tránh vòng lặp sai biên hoặc đệ quy không có trường hợp dừng.

## 3. Thuật toán lặp: tổ chức công việc thành các vòng

Một vòng lặp `while` thường có ba thành phần:

1. **Khởi tạo:** gán trạng thái trước vòng đầu tiên.
2. **Điều kiện tiếp tục:** xác định còn công việc cần làm hay không.
3. **Thân vòng lặp:** thực hiện công việc và cập nhật trạng thái để tiến tới kết thúc.

```text
KHỞI TẠO trạng thái
TRONG KHI điều_kiện_tiếp_tục đúng:
    thực hiện một bước xử lý
    cập nhật trạng thái
TRẢ VỀ kết quả
```

### 3.1. Ví dụ: tính giai thừa bằng vòng lặp

\[
n!=\prod_{i=1}^{n}i,\qquad 0!=1.
\]

```python
def giai_thua_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    ket_qua = 1
    i = 1

    while i <= n:
        ket_qua *= i
        i += 1

    return ket_qua


assert giai_thua_lap(0) == 1
assert giai_thua_lap(1) == 1
assert giai_thua_lap(5) == 120
```

Ở đây, `i` cho biết thừa số tiếp theo cần nhân; `ket_qua` giữ tích các thừa số đã xử lý. Với `n=0`, điều kiện `i <= n` sai ngay từ đầu, và hàm trả 1 như yêu cầu.

### 3.2. Theo dõi trạng thái vòng lặp

Với \(n=4\):

| Trước/sau bước | `i` tiếp theo | `ket_qua` | Ý nghĩa |
| --- | ---: | ---: | --- |
| Khởi tạo | 1 | 1 | Chưa nhân thừa số nào; tích rỗng bằng 1. |
| Sau vòng 1 | 2 | 1 | Đã xử lý \(1\). |
| Sau vòng 2 | 3 | 2 | Đã xử lý \(1\cdot2\). |
| Sau vòng 3 | 4 | 6 | Đã xử lý \(1\cdot2\cdot3\). |
| Sau vòng 4 | 5 | 24 | Đã xử lý \(1\cdot2\cdot3\cdot4\). |

Điều kiện `i <= 4` trở thành sai khi `i=5`; kết quả là 24.

### 3.3. Bất biến vòng lặp: chứng minh không chỉ bằng vài ví dụ

Một **bất biến vòng lặp** (*loop invariant*) là tính chất đúng trước mỗi lần kiểm tra điều kiện lặp và được bảo toàn sau từng bước xử lý.

Với chương trình trên, ta chọn:

\[
\boxed{\texttt{ket\_qua}=(i-1)!}.
\]

Ta chứng minh ba phần:

1. **Khởi tạo:** `i=1`, `ket_qua=1` nên \(\texttt{ket\_qua}=0!=1\). Bất biến đúng.
2. **Duy trì:** giả sử đầu vòng \(\texttt{ket\_qua}=(i-1)!\). Thân vòng nhân thêm `i`, được \(i!\), sau đó tăng `i` lên \(i+1\). Khi trở lại đầu vòng, giá trị bằng \(((i+1)-1)!\). Bất biến vẫn đúng.
3. **Kết thúc:** vòng chỉ kết thúc khi `i>n`. Vì `i` bắt đầu từ 1 và tăng đúng 1 mỗi vòng, khi thoát có `i=n+1`, do đó `ket_qua=n!`.

**Tính dừng** cũng cần được giải thích: khi `i <= n`, lượng \(n-i+1\) là số nguyên dương, giảm 1 sau mỗi vòng và không thể giảm mãi mà vẫn dương. Đây là một **hàm xếp hạng** (*ranking function*) cho vòng lặp.

Kiểm thử có thể tìm lỗi, còn lập luận về bất biến và tính dừng giúp lý giải vì sao thuật toán đúng cho toàn bộ miền đầu vào đã nêu.

### 3.4. Lặp bằng `for` và `while`

Trong Python, khi cần đi qua một dãy hoặc một khoảng đã biết, `for` thường ngắn gọn:

```python
def giai_thua_for(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    ket_qua = 1
    for i in range(1, n + 1):
        ket_qua *= i
    return ket_qua
```

`range(1, n + 1)` tạo các giá trị \(1,2,\ldots,n\); với `n=0`, khoảng rỗng. `while` thích hợp khi điều kiện dừng phụ thuộc nhiều hơn vào trạng thái động, ví dụ chờ hàng đợi hết phần tử.

Không thể kết luận mọi vòng `for` luôn kết thúc chỉ từ cú pháp: một vòng duyệt trên một bộ sinh vô hạn cũng có thể chạy mãi. Tính dừng phụ thuộc miền giá trị và cách các bước tiến triển.

## 4. Đệ quy: mô tả bài toán bằng những bài toán nhỏ hơn

Một hàm được gọi là **đệ quy trực tiếp** khi nó gọi lại chính nó. Cốt lõi của thiết kế là:

1. **Trường hợp cơ sở (*base case*):** trả kết quả ngay, không gọi đệ quy nữa.
2. **Bước đệ quy (*recursive step*):** đưa bài toán hiện tại về một bài toán **nhỏ hơn** thuộc cùng dạng.
3. **Điều kiện tiến triển:** mỗi lời gọi phải đưa ta gần hơn tới trường hợp cơ sở.

Với giai thừa:

\[
n!=
\begin{cases}
1, & n=0,\\
n\cdot(n-1)!, & n\ge1.
\end{cases}
\]

Công thức ấy trở thành chương trình:

```python
def giai_thua_de_quy(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    if n == 0:
        return 1

    return n * giai_thua_de_quy(n - 1)


assert giai_thua_de_quy(0) == 1
assert giai_thua_de_quy(5) == 120
```

Nếu quên `if n == 0`, các lời gọi tiếp tục với \(n-1,n-2,\ldots\) và không có điểm dừng như đặc tả. Nếu giữ trường hợp cơ sở nhưng gọi với `n + 1` thay vì `n - 1`, bài toán cũng không tiến gần tới điểm dừng.

### 4.1. Theo dấu lời gọi và kết quả trả về

Với `giai_thua_de_quy(4)`:

```text
giai_thua_de_quy(4)
  cần 4 * giai_thua_de_quy(3)
             cần 3 * giai_thua_de_quy(2)
                        cần 2 * giai_thua_de_quy(1)
                                   cần 1 * giai_thua_de_quy(0)
                                              trả 1

Trả ngược lên:
  giai_thua_de_quy(1) = 1 * 1  = 1
  giai_thua_de_quy(2) = 2 * 1  = 2
  giai_thua_de_quy(3) = 3 * 2  = 6
  giai_thua_de_quy(4) = 4 * 6  = 24
```

Quá trình có hai pha:

- **Đi xuống:** liên tục gọi bài toán nhỏ hơn cho tới trường hợp cơ sở.
- **Trở lên:** từng lời gọi nhận kết quả con để hoàn thành kết quả của mình.

Không phải mọi hàm đệ quy đều cần xử lý sau khi lời gọi con trả về. Nhưng ví dụ giai thừa `return n * ...` có việc nhân đang chờ hoàn tất, nên mỗi lời gọi phải giữ đủ thông tin để thực hiện phép nhân sau đó.

### 4.2. Ngăn xếp lời gọi (*call stack*)

Trong cơ chế thực thi thông dụng, mỗi lần gọi hàm tạo một **khung lời gọi** (*stack frame*) chứa thông tin cần để tiếp tục xử lý, như tham số, biến cục bộ và vị trí trở về. Các khung thường được quản lý theo nguyên tắc **vào sau ra trước** (*LIFO*).

```mermaid
flowchart TD
    A["giai_thua(4) chờ kết quả của 3"] --> B["giai_thua(3) chờ kết quả của 2"]
    B --> C["giai_thua(2) chờ kết quả của 1"]
    C --> D["giai_thua(1) chờ kết quả của 0"]
    D --> E["giai_thua(0): trả 1"]
```

Chiều sâu ngăn xếp của cách tính giai thừa đệ quy tăng theo \(n\), tức **\(O(n)\) khung** nếu mỗi lần gọi tốn lượng tài nguyên khung hữu hạn. Đó là một khác biệt quan trọng với phiên bản lặp chỉ giữ vài biến điều khiển.

**Liên hệ hệ điều hành:** lời gọi hàm được môi trường chạy tổ chức trong bộ nhớ của tiến trình/luồng; ngăn xếp có giới hạn trong hệ thống thực. Gọi đệ quy quá sâu có thể gây lỗi giới hạn đệ quy hoặc tràn ngăn xếp, tùy ngôn ngữ và môi trường. Bộ lập lịch của hệ điều hành không tự thay đổi tính đúng đắn của công thức đệ quy.

### 4.3. Chứng minh đúng bằng quy nạp

Đệ quy có cấu trúc gần với **quy nạp toán học**. Chứng minh `giai_thua_de_quy(n)` trả \(n!\) cho mọi \(n\ge0\):

1. **Cơ sở:** với \(n=0\), hàm trả 1, đúng bằng \(0!\).
2. **Giả thiết quy nạp:** với một \(n\ge1\), giả sử lời gọi trên \(n-1\) trả \((n-1)!\).
3. **Bước quy nạp:** lời gọi trên \(n\) trả \(n\times(n-1)!=n!\).

Tính dừng đi kèm: mỗi lời gọi với \(n>0\) chuyển tới \(n-1\); đại lượng \(n\) là số nguyên không âm giảm nghiêm ngặt, cuối cùng bằng 0.

Để chứng minh đúng **toàn phần**, cần cả kết quả đúng **và** tính dừng. Viết công thức đệ quy đúng về mặt toán học chưa đủ nếu mã hiện thực không tiến tới trường hợp cơ sở.

## 5. Lặp và đệ quy: cùng kết quả, cách dùng tài nguyên khác nhau

Với giai thừa, hai hiện thực đều tính \(n!\) trên miền hợp lệ nhưng có đặc điểm khác nhau:

| Tiêu chí | Phiên bản lặp | Phiên bản đệ quy |
| --- | --- | --- |
| Cách tổ chức | Vòng `for`/`while` với biến tích lũy. | Hàm tự gọi với `n-1`. |
| Điều kiện dừng | Điều kiện của vòng lặp sai. | Đạt trường hợp cơ sở `n=0`. |
| Lập luận đúng | Bất biến vòng lặp. | Quy nạp theo kích thước đầu vào. |
| Số bước tính toán chính | \(O(n)\). | \(O(n)\). |
| Bộ nhớ phụ trợ điều khiển | \(O(1)\) biến. | \(O(n)\) khung lời gọi. |
| Rủi ro thường gặp | Sai điều kiện biên, quên tăng biến. | Thiếu base case, đệ quy quá sâu. |
| Khi nào dễ diễn đạt | Quá trình quét tuyến tính, tích lũy. | Định nghĩa bài toán tự nhiên theo bài toán con. |

**Giới hạn của bảng:** các độ phức tạp trên đếm phép nhân và khung điều khiển trong mô hình chi phí đơn vị. Giai thừa tạo số nguyên rất lớn khi \(n\) tăng; chi phí nhân các số nhiều bit và bộ nhớ lưu kết quả thực tế không còn là hằng số. Vì vậy `O(1)` bộ nhớ phụ trợ của cách lặp **không** có nghĩa tổng bộ nhớ chương trình là hằng số nếu tính cả số nguyên kết quả.

Đệ quy không nhất thiết chậm hơn một cách tuyệt đối, cũng không nhất thiết dùng bộ nhớ \(O(n)\) với mọi thuật toán: chiều sâu đệ quy có thể là \(O(\log n)\), \(O(h)\) theo chiều cao cây, hoặc một giới hạn khác. Phải phân tích từng bài toán và môi trường thực thi.

## 6. Chuyển đệ quy thành lặp và ngược lại

Về ý tưởng, mỗi lời gọi đệ quy có thể được mô phỏng bằng một cấu trúc dữ liệu lưu **những công việc chưa hoàn thành**. Ngược lại, nhiều vòng lặp có thể được mô tả bằng một hàm đệ quy mang theo trạng thái.

### 6.1. Đệ quy mang biến tích lũy

Thay vì đợi kết quả `(n-1)!` để nhân sau, ta chuyển kết quả đang có xuống lời gọi kế tiếp:

```python
def giai_thua_tich_luy(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    def buoc(k: int, tich: int) -> int:
        if k > n:
            return tich
        return buoc(k + 1, tich * k)

    return buoc(1, 1)


assert giai_thua_tich_luy(5) == 120
```

Lời gọi `buoc(...)` là thao tác cuối cùng của hàm ở nhánh đệ quy. Đây là **đệ quy đuôi** (*tail recursion*). Về mặt lý thuyết, trình biên dịch hoặc bộ thông dịch **có thể** tối ưu một số lời gọi đuôi để không tăng khung ngăn xếp.

**Nhưng Python tiêu chuẩn không bảo đảm tối ưu lời gọi đuôi**; đoạn mã trên vẫn có giới hạn chiều sâu lời gọi. Vì vậy, nếu muốn tránh ngăn xếp đệ quy trong Python, nên dùng vòng lặp thay vì chỉ đổi sang đệ quy đuôi.

### 6.2. Viết lại bằng vòng lặp

```python
def giai_thua_tich_luy_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    k = 1
    tich = 1
    while k <= n:
        tich *= k
        k += 1
    return tich
```

Biến `k`, `tich` trong vòng lặp tương ứng với tham số `k`, `tich` của lời gọi đệ quy. Điều kiện chuyển trạng thái là như nhau, nhưng cách lặp không cần giữ một khung hàm mới ở mỗi bước.

### 6.3. Mô phỏng đệ quy bằng ngăn xếp tường minh

Nếu đệ quy xử lý nhiều nhánh hoặc cần thực hiện thao tác **sau** khi các bài toán con hoàn thành, một cặp biến đơn giản có thể không đủ. Khi đó ta lưu các tác vụ chưa xử lý trong một **ngăn xếp do chương trình quản lý**.

```text
NGAN_XEP <- [công_việc_gốc]
TRONG KHI NGAN_XEP không rỗng:
    công_việc <- lấy phần tử cuối
    NẾU công_việc là trường hợp cơ sở:
        xử lý trực tiếp
    NGƯỢC LẠI:
        thêm các công_việc_con vào ngăn xếp
```

Việc chuyển sang ngăn xếp tường minh **không tự động giảm bậc bộ nhớ**: nếu thuật toán cần giữ \(O(n)\) tác vụ chưa xử lý, ngăn xếp tường minh vẫn có thể chiếm \(O(n)\). Lợi ích có thể là kiểm soát tài nguyên, tránh giới hạn lời gọi hoặc điều khiển rõ thứ tự xử lý.

## 7. Fibonacci: ví dụ về đệ quy chồng lặp

Dãy Fibonacci được định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)\text{ với }n\ge2.
\]

Công thức đệ quy ngắn gọn:

```python
def fibonacci_de_quy(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n < 2:
        return n
    return fibonacci_de_quy(n - 1) + fibonacci_de_quy(n - 2)
```

Với `F(5)`, lời gọi `F(3)` xuất hiện ở nhiều nhánh:

```text
F(5)
├── F(4)
│   ├── F(3)
│   │   ├── F(2)
│   │   └── F(1)
│   └── F(2)
└── F(3)
    ├── F(2)
    └── F(1)
```

Vì những bài toán con giống nhau bị tính lại, số lời gọi tăng theo hàm mũ. Có thể phát biểu thời gian của cách đệ quy ngây thơ là **\(O(2^n)\)** như một cận trên đơn giản; phân tích chặt hơn cho số lời gọi là \(\Theta(\varphi^n)\), với \(\varphi=(1+\sqrt5)/2\). Chiều sâu lời gọi tối đa vẫn chỉ \(O(n)\).

**Bài học:** đệ quy không tự động đồng nghĩa thuật toán hiệu quả. Nếu cây lời gọi chứa nhiều bài toán con trùng nhau, cần cân nhắc **ghi nhớ kết quả** (*memoization*) hoặc **quy hoạch động**.

### 7.1. Ghi nhớ kết quả

```python
from functools import lru_cache


@lru_cache(maxsize=None)
def fibonacci_nho(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n < 2:
        return n
    return fibonacci_nho(n - 1) + fibonacci_nho(n - 2)


assert fibonacci_nho(10) == 55
```

Với một lần tính và bộ nhớ đệm ban đầu trống, mỗi giá trị `F(k)` từ 0 đến `n` chỉ được tính thật sự một lần; số trạng thái con là \(O(n)\). Theo mô hình các phép cộng có chi phí đơn vị, thời gian \(O(n)\), bộ nhớ lưu cache \(O(n)\), và lời gọi đệ quy có thể sâu \(O(n)\).

Ghi nhớ kết quả có thể làm giảm lượng tính toán lặp lại **nhưng không loại bỏ giới hạn chiều sâu đệ quy**. Cache không phải lựa chọn phù hợp cho mọi bài toán, đặc biệt nếu dữ liệu đầu vào thay đổi trong lúc xử lý hoặc hàm có tác dụng phụ cần thực hiện mỗi lần gọi.

### 7.2. Quy hoạch động theo cách lặp

Chỉ cần giữ hai giá trị Fibonacci gần nhất:

```python
def fibonacci_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


assert [fibonacci_lap(i) for i in range(7)] == [0, 1, 1, 2, 3, 5, 8]
```

Ở đầu mỗi vòng, `a=F(k)` và `b=F(k+1)` sau `k` lần cập nhật. Phép gán đồng thời đưa cặp thành `(F(k+1), F(k+2))`. Đây là bất biến giúp chứng minh kết quả khi vòng kết thúc ở `k=n`.

Trong mô hình cộng số có chi phí đơn vị, cách lặp dùng thời gian \(O(n)\) và bộ nhớ điều khiển \(O(1)\), không có ngăn xếp đệ quy hay bảng cache kích thước \(n\). Nhưng với số nguyên Fibonacci lớn, số bit của giá trị tăng theo \(n\); chi phí cộng và lưu chính các giá trị này không phải hằng số theo độ dài bit.

| Phương án Fibonacci | Thời gian (phép toán đơn vị) | Bộ nhớ phụ trợ | Đặc điểm |
| --- | --- | --- | --- |
| Đệ quy ngây thơ | \(O(2^n)\) cận trên; thực tế tăng hàm mũ | \(O(n)\) ngăn xếp | Rõ định nghĩa nhưng tính lặp bài toán con. |
| Đệ quy + memoization | \(O(n)\) | \(O(n)\) cache và ngăn xếp | Giảm tính trùng, vẫn có chiều sâu lời gọi. |
| Lặp hai biến | \(O(n)\) | \(O(1)\) biến điều khiển | Ít bộ nhớ phụ trợ, phù hợp tính tuần tự. |

## 8. Tìm kiếm nhị phân: cùng ý tưởng theo hai dạng

Với **mảng đã sắp xếp không giảm** và có thể truy cập phần tử theo chỉ số trong \(O(1)\), tìm kiếm nhị phân liên tục loại bỏ khoảng một nửa không gian tìm.

### 8.1. Phiên bản lặp

```python
def tim_nhi_phan_lap(a: list[int], x: int) -> int | None:
    """a phải được sắp xếp không giảm; trả một vị trí khớp hoặc None."""
    left, right = 0, len(a)  # Khoảng nửa mở [left, right)

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid
    return None
```

### 8.2. Phiên bản đệ quy

```python
def tim_nhi_phan_de_quy(a: list[int], x: int) -> int | None:
    """a phải được sắp xếp không giảm; trả một vị trí khớp hoặc None."""
    def tim(left: int, right: int) -> int | None:
        if left >= right:
            return None

        mid = left + (right - left) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            return tim(mid + 1, right)
        return tim(left, mid)

    return tim(0, len(a))


du_lieu = [2, 5, 8, 12, 16, 20]
assert tim_nhi_phan_lap(du_lieu, 12) == 3
assert tim_nhi_phan_de_quy(du_lieu, 12) == 3
assert tim_nhi_phan_lap(du_lieu, 11) is None
assert tim_nhi_phan_de_quy(du_lieu, 11) is None
```

Trong hai phiên bản:

- **Trạng thái** là khoảng chỉ số ứng viên `[left, right)`.
- **Bất biến:** nếu `x` tồn tại, có ít nhất một vị trí chứa `x` trong khoảng ứng viên.
- **Tiến triển:** mỗi nhánh loại bỏ ít nhất phần tử giữa; độ dài khoảng giảm nghiêm ngặt.
- **Điều kiện dừng:** tìm thấy `x` hoặc khoảng trở nên rỗng.

Theo số lần xem phần tử giữa, cả hai dùng \(O(\log n)\) thời gian trong trường hợp xấu nhất. Phiên bản lặp có \(O(1)\) bộ nhớ điều khiển; phiên bản đệ quy có \(O(\log n)\) khung lời gọi trong trường hợp xấu nhất.

**Không được bỏ tiền điều kiện mảng đã sắp xếp.** Ví dụ, với mảng chưa sắp, quyết định “`x` lớn hơn phần tử giữa thì bỏ nửa trái” có thể loại bỏ luôn vị trí chứa đáp án. Một thuật toán hoàn toàn đúng trong một tiền điều kiện có thể sai nếu sử dụng ngoài tiền điều kiện đó.

### 8.3. Đừng cắt danh sách trong mỗi lần đệ quy nếu cần tránh sao chép

Cách viết `tim(a[:mid], x)` hoặc `tim(a[mid+1:], x)` có thể dễ hiểu nhưng trong Python, **lát cắt danh sách tạo danh sách mới** và sao chép các phần tử tham chiếu trong lát cắt. Khi ấy mỗi bước không còn chỉ tốn \(O(1)\) cho việc giới hạn vùng tìm; tổng thời gian có thể thành \(O(n)\) do các lần sao chép và dùng thêm bộ nhớ.

Truyền **chỉ số trái/phải** như ví dụ trên giữ được ý tưởng giảm bài toán mà không cần sao chép mảng đầu vào.

## 9. Đệ quy trên cây và đồ thị

Cây là cấu trúc có các nút và quan hệ cha–con. Nút con có thể là gốc của **một cây con**; vì thế bài toán duyệt cây rất phù hợp với đệ quy.

### 9.1. Duyệt cây theo chiều sâu

Giả sử một cây thư mục hoặc chuyên mục sách:

```text
Khoa học máy tính
├── Thuật toán
│   ├── Tìm kiếm
│   └── Sắp xếp
└── Hệ thống
    ├── Hệ điều hành
    └── Mạng máy tính
```

Ta có thể duyệt theo kiểu **thăm nút trước, sau đó thăm các con** (*preorder*):

```python
def duyet_cay(nut: dict) -> list[str]:
    ket_qua: list[str] = []

    def tham(hien_tai: dict) -> None:
        ket_qua.append(hien_tai["ten"])
        for nut_con in hien_tai.get("con", []):
            tham(nut_con)

    tham(nut)
    return ket_qua


goc = {
    "ten": "Khoa học máy tính",
    "con": [
        {"ten": "Thuật toán", "con": [{"ten": "Tìm kiếm"}, {"ten": "Sắp xếp"}]},
        {"ten": "Hệ thống", "con": [{"ten": "Hệ điều hành"}, {"ten": "Mạng máy tính"}]},
    ],
}

assert duyet_cay(goc) == [
    "Khoa học máy tính", "Thuật toán", "Tìm kiếm",
    "Sắp xếp", "Hệ thống", "Hệ điều hành", "Mạng máy tính",
]
```

Ví dụ giả định đầu vào là **một cây hữu hạn không có vòng tham chiếu**. Nếu một nút có thể dẫn ngược về tổ tiên qua tham chiếu, thuật toán này có thể gọi lại những nút cũ mãi và không còn phù hợp.

### 9.2. Độ phức tạp duyệt cây

Giả sử cây có \(N\) nút, mỗi nút được thăm một lần; việc tạo/ghép danh sách ở ví dụ trên có thể được tính theo số phần tử được ghép.

- Nếu xử lý mỗi nút trong \(O(1)\), như phiên bản dùng một danh sách kết quả chung và thêm đúng một tên cho mỗi nút ở trên, duyệt cây có thời gian \(O(N)\).
- Chiều sâu ngăn xếp lời gọi là \(O(h)\), với \(h\) là chiều cao cây.
- Nếu **lưu toàn bộ kết quả** trong danh sách, phải dùng thêm \(O(N)\) bộ nhớ cho danh sách đó.

Cây cân bằng có thể có \(h=O(\log N)\), nhưng cây lệch hoàn toàn có thể có \(h=O(N)\). Không nên mặc định đệ quy trên mọi cây đều có chiều sâu logarit.

Nếu thay phiên bản trên bằng cách **trả danh sách riêng từ từng cây con rồi ghép** vào danh sách cha, chi phí sao chép/ghép có thể lớn hơn \(O(N)\): cùng một tên có thể bị sao chép qua nhiều tầng. Vì thế cần tính cả chi phí **tạo và kết hợp kết quả**, không chỉ đếm số nút đã ghé thăm.

### 9.3. Khi cấu trúc có chu trình: duyệt đồ thị

Đồ thị có thể có đường quay lại một đỉnh đã thăm. Ta cần một tập `da_tham` để tránh duyệt lặp:

```python
def dfs_de_quy(do_thi: dict[str, list[str]], bat_dau: str) -> list[str]:
    da_tham: set[str] = set()
    thu_tu: list[str] = []

    def tham(dinh: str) -> None:
        if dinh in da_tham:
            return
        da_tham.add(dinh)
        thu_tu.append(dinh)
        for ke in do_thi.get(dinh, []):
            tham(ke)

    tham(bat_dau)
    return thu_tu


do_thi = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["A"],  # Quay lại A tạo chu trình.
    "D": [],
}
assert dfs_de_quy(do_thi, "A") == ["A", "B", "D", "C"]
```

Khi lưu đồ thị bằng danh sách kề, mỗi đỉnh được xử lý một lần và mỗi cạnh trong các danh sách kề được xét hữu hạn lần. Với \(V\) đỉnh và \(E\) cạnh, DFS có thời gian \(O(V+E)\) đối với phần đồ thị được thăm; tập đã thăm và ngăn xếp dùng \(O(V)\) bộ nhớ trong trường hợp xấu nhất.

Với đồ thị lớn hoặc có một đường rất sâu, phiên bản đệ quy có thể vượt giới hạn ngăn xếp. Có thể thay bằng **DFS với ngăn xếp tường minh**:

```python
def dfs_lap(do_thi: dict[str, list[str]], bat_dau: str) -> list[str]:
    da_tham: set[str] = set()
    thu_tu: list[str] = []
    ngan_xep = [bat_dau]

    while ngan_xep:
        dinh = ngan_xep.pop()
        if dinh in da_tham:
            continue

        da_tham.add(dinh)
        thu_tu.append(dinh)

        # Đẩy ngược để thứ tự thăm gần với DFS đệ quy ở ví dụ.
        for ke in reversed(do_thi.get(dinh, [])):
            if ke not in da_tham:
                ngan_xep.append(ke)

    return thu_tu


assert dfs_lap(do_thi, "A") == ["A", "B", "D", "C"]
```

Đối với đồ thị bất kỳ, các đỉnh chưa được đánh dấu có thể được đẩy vào ngăn xếp **nhiều lần** trước khi được thăm. Để giới hạn chặt kích thước ngăn xếp ở \(O(V)\), có thể đánh dấu ngay **khi đưa vào ngăn xếp**; nhưng làm vậy có thể thay đổi thứ tự DFS trong một số trường hợp. Phiên bản minh họa bên trên dùng \(O(V+E)\) thời gian và có thể có \(O(E)\) phần tử chờ trong ngăn xếp ở một số đồ thị nếu cho phép đẩy trùng. Điều quan trọng là xác định rõ **thời điểm đánh dấu** và **cách duy trì thứ tự duyệt**.

Trong hệ thống thật, duyệt cấu trúc thư mục có thể gặp **liên kết tượng trưng (*symbolic link*)**, quyền truy cập, tệp bị thay đổi giữa lúc duyệt hoặc vòng tham chiếu. Thuật toán cần thêm quy tắc dừng, xử lý lỗi và bảo vệ tài nguyên; phiên bản cây lý tưởng chưa giải quyết hết những tình huống đó.

## 10. Chia để trị: khi đệ quy tạo nhiều bài toán con

Không phải mọi hàm đệ quy chỉ gọi chính mình **một lần**. Một thuật toán **chia để trị** (*divide and conquer*) thường:

1. Chia bài toán lớn thành nhiều bài toán con nhỏ hơn.
2. Giải các bài toán con (thường bằng đệ quy).
3. Ghép kết quả thành lời giải bài toán ban đầu.

Ví dụ, **merge sort** chia một dãy thành hai nửa, sắp xếp từng nửa, rồi trộn hai nửa đã sắp xếp.

```text
SAP_XEP_TRON(a):
    nếu a có tối đa 1 phần tử:
        trả a
    chia a thành left và right
    sorted_left  = SAP_XEP_TRON(left)
    sorted_right = SAP_XEP_TRON(right)
    trả TRON_HAI_DAY_DA_SAP_XEP(sorted_left, sorted_right)
```

Nếu chia khá cân bằng, với chi phí trộn hai dãy có tổng \(n\) phần tử là \(\Theta(n)\), thời gian thỏa một hệ thức truy hồi dạng:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Có khoảng \(\log_2 n\) tầng chia đôi; tổng công việc trộn ở mỗi tầng là \(\Theta(n)\), do đó:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

**So sánh quan trọng:** tìm kiếm nhị phân cũng chia đôi, nhưng sau mỗi bước chỉ tiếp tục xử lý **một nửa**. Merge sort xử lý **cả hai nửa** và thêm chi phí trộn. Vì vậy không thể thấy “đệ quy chia đôi” là kết luận ngay \(O(\log n)\).

### 10.1. Phân tích hệ thức truy hồi khác nhau

| Mẫu đệ quy | Mô hình chi phí | Bậc thời gian điển hình |
| --- | --- | --- |
| Giai thừa | \(T(n)=T(n-1)+\Theta(1)\) | \(\Theta(n)\) theo phép toán đơn vị. |
| Tìm nhị phân | \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\). |
| Merge sort | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\). |
| Fibonacci ngây thơ | \(T(n)=T(n-1)+T(n-2)+\Theta(1)\) | Tăng hàm mũ, \(\Theta(\varphi^n)\). |

Hệ thức truy hồi chỉ có ích khi **chi phí mỗi bước, kích thước bài toán con, trường hợp cơ sở và giả định** được xác định. Đừng dùng cùng một công thức cho các thuật toán khác nhau chỉ vì đều có lời gọi đệ quy.

## 11. Đệ quy, bộ nhớ và giới hạn trong ngôn ngữ thực thi

### 11.1. Giới hạn chiều sâu

Trong Python, gọi đệ quy quá sâu thường phát sinh `RecursionError`. Trong những ngôn ngữ và môi trường khác, ngăn xếp của luồng có thể bị tràn hoặc chương trình bị kết thúc khi vượt giới hạn.

```python
def dem_lui_de_quy(n: int) -> int:
    if n == 0:
        return 0
    return 1 + dem_lui_de_quy(n - 1)
```

Hàm trên có thể trả đúng với \(n\) nhỏ, nhưng với \(n\) đủ lớn, số khung lời gọi tăng lên và có nguy cơ vượt giới hạn. Nó cũng **không được thiết kế cho \(n<0\)**: khi đó `n` giảm mãi và không đạt cơ sở `n==0`.

Không nên cố nâng giới hạn đệ quy một cách tùy tiện để “chữa” một thuật toán sai hoặc để xử lý cấu trúc cực sâu. Cần kiểm tra tính tiến triển, lựa chọn hiện thực lặp hoặc chia nhỏ xử lý và đặt giới hạn dữ liệu hợp lý.

### 11.2. Đệ quy đuôi không đồng nghĩa tối ưu ngăn xếp

Một hàm có **lời gọi đuôi** khi lời gọi đệ quy là thao tác cuối của nhánh, không cần xử lý gì sau khi kết quả trở về. Một số trình biên dịch/ngôn ngữ có thể áp dụng **tối ưu lời gọi đuôi** (*tail-call optimization*) để tái sử dụng khung thực thi.

Tuy nhiên:

- Không phải ngôn ngữ nào cũng bảo đảm tối ưu này.
- Không phải mọi lời gọi đệ quy đều ở vị trí đuôi.
- Bảo đảm về stack cần dựa trên ngôn ngữ, trình biên dịch và môi trường chạy cụ thể.

Đừng đánh giá bộ nhớ của một thuật toán chỉ từ “đệ quy đuôi” nếu môi trường chưa bảo đảm tối ưu.

### 11.3. Khi đầu vào không đáng tin cậy

Trong máy chủ web, trình xử lý JSON lồng nhau, biểu thức do người dùng nhập hoặc dữ liệu cây từ dịch vụ ngoài, độ sâu cấu trúc có thể bị kiểm soát bởi người gửi.

Một chương trình đệ quy không giới hạn độ sâu có thể:

- Tốn ngăn xếp, CPU và bộ nhớ bất thường.
- Gặp lỗi xử lý đối với tài liệu lồng rất sâu.
- Bị lợi dụng để gây cạn tài nguyên nếu không có giới hạn phù hợp.

Vì vậy đặc tả đầu vào nên nêu **độ sâu tối đa, kích thước tối đa, cách xử lý chu trình, timeout và chính sách lỗi**. Dùng vòng lặp không tự giải quyết mọi vấn đề: nếu cây có hàng tỷ nút, lượng công việc vẫn có thể quá lớn.

## 12. Từ thuật toán tới hệ điều hành, mạng và cơ sở dữ liệu

Tư duy lặp/đệ quy xuất hiện trong nhiều tầng của hệ thống:

| Lĩnh vực | Dạng bài toán | Lựa chọn và ràng buộc |
| --- | --- | --- |
| **Hệ điều hành** | Bộ lập lịch lặp qua hàng đợi tác vụ, trình duyệt cây thư mục. | Vòng lặp phù hợp xử lý liên tục; đệ quy duyệt cây cần giới hạn chiều sâu và tránh chu trình liên kết. |
| **Mạng** | Đọc từng thông điệp, phân tích cấu trúc gói hoặc cây biểu diễn giao thức. | Vòng lặp nhận/xử lý yêu cầu; khi đệ quy trên dữ liệu lồng nhau cần kiểm soát đầu vào. |
| **Cơ sở dữ liệu** | Quét bản ghi, duyệt cây chỉ mục, xử lý quan hệ phân cấp. | Vòng lặp phù hợp quét; truy vấn đệ quy hoặc cấu trúc cây hữu ích cho dữ liệu có quan hệ cha–con. |
| **Ứng dụng** | Tính tổng giao dịch, duyệt giỏ hàng phân nhóm, duyệt cây giao diện. | Chọn theo cấu trúc dữ liệu, khả năng đọc hiểu và chi phí bộ nhớ. |

### 12.1. Vòng lặp xử lý yêu cầu không có nghĩa thuật toán “không kết thúc”

Một máy chủ thường có vòng lặp chủ động chờ và tiếp nhận nhiều yêu cầu:

```text
TRONG KHI dịch_vụ_đang_chạy:
    nhận_yêu_cầu()
    xử_lý_yêu_cầu()
```

Đây có thể là hành vi **đúng mục đích** của dịch vụ, không phải lỗi vô hạn. Đặc tả nên xét **mỗi yêu cầu** có được xử lý và kết thúc trong giới hạn mong muốn hay không; vòng đời toàn bộ dịch vụ có thể kéo dài cho đến khi nhận lệnh dừng.

Trong thực tế, máy chủ còn có mô hình bất đồng bộ, hàng đợi sự kiện, luồng và tiến trình. Một vòng lặp ở mức mô hình không đồng nghĩa toàn bộ yêu cầu được xử lý tuần tự trên một luồng.

### 12.2. Truy vấn đệ quy trong cơ sở dữ liệu

Quan hệ **cha–con** như chuyên mục sách có thể được lưu trong bảng:

```text
categories(id, parent_id, name)
```

Nhiều hệ quản trị cơ sở dữ liệu hỗ trợ **CTE đệ quy** (*recursive common table expression*) để duyệt phân cấp. Ý tưởng:

1. Tìm nút gốc (**trường hợp cơ sở**).
2. Lấy các nút con có `parent_id` bằng `id` của nút đã tìm (**bước đệ quy**).
3. Tiếp tục đến khi không còn nút mới (**điều kiện kết thúc**).

```sql
WITH RECURSIVE subtree AS (
    SELECT id, parent_id, name
    FROM categories
    WHERE id = 10

    UNION ALL

    SELECT c.id, c.parent_id, c.name
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.id
)
SELECT id, parent_id, name
FROM subtree;
```

Đây là **ví dụ cú pháp kiểu SQL hỗ trợ `WITH RECURSIVE`**, không phải cam kết mọi hệ quản trị đều có cú pháp và giới hạn thực thi giống nhau. Truy vấn giả định quan hệ phân cấp hợp lệ, không có chu trình; nếu dữ liệu tạo chu trình, `UNION ALL` có thể sinh lại bản ghi nhiều lần. Cần quy tắc ngăn chu trình, giới hạn độ sâu hoặc cơ chế phát hiện đã thăm tùy hệ quản trị và yêu cầu nghiệp vụ.

### 12.3. Đệ quy logic không nhất thiết là lời gọi hàm trên ngăn xếp

Một CTE đệ quy, một cấu trúc truy vấn hoặc một bộ xử lý công việc phân tán có thể dùng **định nghĩa đệ quy ở mức logic** nhưng triển khai bằng các vòng lặp, tập kết quả trung gian hoặc hàng đợi. Đừng mặc định mọi khái niệm đệ quy đều tạo ra một lời gọi hàm và một khung stack như mã Python.

Điều quan trọng là tách:

- **Cách đặc tả bài toán:** một quy tắc có thể tự tham chiếu tới phiên bản nhỏ hơn.
- **Cách thực thi:** một trình chạy có thể hiện thực bằng call stack, bảng nhớ, hàng đợi hay bộ máy khác.

## 13. Khi nào chọn lặp, khi nào chọn đệ quy?

Một quyết định thiết kế tốt nên xét đồng thời cấu trúc bài toán và môi trường chạy:

| Tình huống | Cách thường đáng cân nhắc | Lý do |
| --- | --- | --- |
| Cộng, đếm, tìm cực trị trong dãy dài | **Lặp** | Trạng thái tích lũy nhỏ, dễ tránh sâu ngăn xếp. |
| Duyệt cây nông, cấu trúc lồng nhau rõ | **Đệ quy** | Mã phản ánh trực tiếp cấu trúc dữ liệu. |
| Duyệt cây/đồ thị sâu hoặc do người dùng cung cấp | **Lặp + ngăn xếp tường minh** | Kiểm soát độ sâu và tài nguyên rõ hơn. |
| Tìm kiếm nhị phân trên mảng | **Cả hai** | Đều \(O(\log n)\) thời gian; lặp tiết kiệm khung stack. |
| Fibonacci theo định nghĩa toán học | **Đệ quy để học cấu trúc** | Trực quan nhưng có thể tính trùng rất nhiều. |
| Fibonacci cần hiệu quả | **Lặp hoặc memoization** | Tránh tính lại các bài toán con. |
| Thuật toán chia để trị trên nhiều nhánh | **Đệ quy thường thuận** | Chia, giải và ghép bài toán con tự nhiên. |
| Dịch vụ xử lý luồng sự kiện dài hạn | **Vòng lặp/kiến trúc sự kiện** | Vòng đời xử lý liên tục không cần tăng chiều sâu lời gọi. |

Tiêu chí chọn không chỉ là số dòng mã. Hãy kiểm tra:

1. **Tính đúng và dễ kiểm chứng:** bất biến hay quy nạp có diễn đạt được rõ không?
2. **Tính dừng:** trạng thái có tiến tới điều kiện dừng trong mọi đầu vào hợp lệ không?
3. **Tài nguyên:** số bước, chiều sâu, bộ nhớ, chi phí cấp phát và sao chép là bao nhiêu?
4. **Đặc điểm ngôn ngữ:** có giới hạn đệ quy, có tối ưu lời gọi đuôi, có tính toán số lớn không?
5. **Quy mô dữ liệu:** đầu vào có thể rất sâu, có chu trình hoặc không đáng tin cậy không?
6. **Khả năng bảo trì:** người khác có dễ đọc, kiểm thử và xử lý lỗi không?

Không nên ép mọi bài toán thành đệ quy vì “đẹp”, cũng không nên loại bỏ đệ quy nếu nó làm cấu trúc thuật toán rõ ràng và tài nguyên được kiểm soát tốt.

## 14. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| `while i <= n` nhưng không cập nhật `i`. | Có thể lặp vô hạn. | Xác định đại lượng phải thay đổi và chứng minh tiến triển. |
| Quên trường hợp cơ sở. | Đệ quy không có điểm dừng. | Viết base case trước, kiểm tra đầu vào nhỏ nhất. |
| Lời gọi đệ quy không thu nhỏ bài toán. | Có thể gọi mãi với cùng trạng thái. | Dùng hàm xếp hạng giảm nghiêm ngặt, ví dụ `n` hoặc độ dài khoảng. |
| Chỉ xử lý `n==1`, quên `n==0`. | Sai dữ liệu biên, thậm chí không dừng. | Dựa trên miền đầu vào và quy ước toán học. |
| Tính Fibonacci ngây thơ với `n` lớn. | Lặp lại nhiều bài toán con, thời gian hàm mũ. | Memoization hoặc quy hoạch động lặp. |
| Dùng lát cắt mảng ở mỗi bước tìm nhị phân. | Sao chép dữ liệu, làm tăng chi phí ngoài dự kiến. | Truyền chỉ số biên thay vì tạo mảng mới. |
| Duyệt đồ thị như cây mà không đánh dấu. | Chu trình có thể gây xử lý vô hạn. | Tập đã thăm, quy tắc xử lý trùng và tiêu chí dừng. |
| Duyệt dữ liệu do người dùng gửi mà không giới hạn độ sâu. | Nguy cơ hết tài nguyên hoặc lỗi stack. | Giới hạn đầu vào, xử lý an toàn, chuyển sang lặp khi phù hợp. |
| Chỉ đếm số lời gọi, bỏ qua chi phí trong từng lời gọi. | Phân tích độ phức tạp không chính xác. | Viết hệ thức truy hồi, tính cả công việc và sao chép dữ liệu. |
| Nghĩ đệ quy đuôi luôn dùng \(O(1)\) stack. | Không đúng trên nhiều môi trường như Python. | Kiểm tra bảo đảm của ngôn ngữ/trình biên dịch. |
| Chỉ thử vài đầu vào nhỏ rồi kết luận thuật toán luôn dừng. | Bỏ sót vòng lặp ở biên hoặc sâu bất thường. | Kết hợp kiểm thử với chứng minh tiến triển. |

## 15. Kiểm thử và chứng minh tính đúng

### 15.1. Thiết kế ca kiểm thử theo đặc tả

Với giai thừa:

| Trường hợp | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Cơ sở | `0` | `1` |
| Một phần tử tích | `1` | `1` |
| Bình thường | `5` | `120` |
| Giá trị lớn vừa phải | `10` | `3628800` |
| Không hợp lệ | `-1` | Lỗi đầu vào. |
| Không đúng kiểu theo hợp đồng | `2.5` | Lỗi đầu vào. |

Với tìm kiếm nhị phân: thử mảng rỗng, một phần tử, giá trị ở đầu/giữa/cuối, giá trị không có, phần tử trùng và sai tiền điều kiện “đã sắp xếp”. Với duyệt đồ thị: thử chu trình, đỉnh cô lập, đồ thị rỗng theo hợp đồng, và chuỗi đỉnh rất sâu.

### 15.2. So sánh hai hiện thực trên cùng miền

```python
for n in range(0, 20):
    assert giai_thua_lap(n) == giai_thua_de_quy(n)

for n in range(0, 25):
    assert fibonacci_lap(n) == fibonacci_nho(n)

for x in (2, 3, 8, 13, 20, 99):
    assert tim_nhi_phan_lap(du_lieu, x) == tim_nhi_phan_de_quy(du_lieu, x)
```

Đây là **mẫu kiểm thử minh họa**, giả định các hàm và dữ liệu ví dụ ở trên đã được định nghĩa trong cùng môi trường thực thi. Kết quả so sánh giống nhau **không tự chứng minh cả hai đúng** nếu chúng cùng mắc lỗi logic; cần đối chiếu đặc tả, kiểm thử giá trị kỳ vọng và chứng minh độc lập.

Ở vòng so sánh tìm nhị phân, nếu mảng có nhiều phần tử bằng nhau, hai thuật toán có thể trả hai **chỉ số khác nhau nhưng cùng hợp lệ**. Khi đó tiêu chí nên kiểm tra rằng chỉ số nằm trong biên và `a[index]==x`, hoặc `None` khi không có, thay vì buộc hai chỉ số luôn bằng nhau.

### 15.3. Lập luận bằng bất biến và quy nạp

Mối liên hệ cốt lõi:

- **Lặp:** tìm bất biến đúng trước/sau mỗi vòng, cộng với điều kiện dừng.
- **Đệ quy:** chứng minh base case, giả sử lời gọi con đúng rồi chứng minh lời gọi lớn đúng, cộng với thước đo tiến triển.

Hai phương pháp là những cách nhìn tương đồng về **chứng minh theo số bước hoặc kích thước bài toán**. Với hệ thống nhiều luồng, cơ sở dữ liệu hoặc mạng, còn cần phân tích tương tranh, giao dịch, lỗi và điều kiện thực thi; chứng minh đúng một hàm thuần chưa bảo đảm cả hệ thống luôn đúng.

## 16. Bài tập thực hành có hướng giải

### Bài 1 — Tính tổng dãy bằng hai cách

Viết hàm tính tổng \(1+2+\cdots+n\) bằng lặp và đệ quy với \(n\ge0\).

**Gợi ý:**

```python
def tong_lap(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    ket_qua = 0
    for i in range(1, n + 1):
        ket_qua += i
    return ket_qua


def tong_de_quy(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n == 0:
        return 0
    return n + tong_de_quy(n - 1)
```

Khi `n` tăng, cả hai dùng \(O(n)\) phép cộng trong mô hình số học đơn vị; phiên bản đệ quy giữ \(O(n)\) khung, còn bản lặp chỉ cần vài biến. Một cách khác dùng công thức \(n(n+1)/2\) có thể tính bằng số phép toán cố định theo mô hình đơn vị, cho thấy **lựa chọn thuật toán** quan trọng hơn chỉ lựa chọn hình thức lặp hay đệ quy.

### Bài 2 — Ước chung lớn nhất bằng thuật toán Euclid

Với hai số nguyên không âm \(a,b\), không đồng thời bằng 0, thuật toán Euclid dùng:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0,
\]

và \(\gcd(a,0)=a\) với \(a>0\).

**Phiên bản đệ quy:**

```python
def gcd_de_quy(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Cần a, b không âm và không cùng bằng 0")
    if b == 0:
        return a
    return gcd_de_quy(b, a % b)
```

**Phiên bản lặp:**

```python
def gcd_lap(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Cần a, b không âm và không cùng bằng 0")
    while b != 0:
        a, b = b, a % b
    return a


assert gcd_lap(48, 18) == 6
assert gcd_de_quy(48, 18) == 6
```

**Câu hỏi:** vì sao thuật toán dừng? Vì khi \(b>0\), số dư \(a\bmod b\) nằm trong khoảng \([0,b-1]\) đối với các số nguyên không âm, nên thành phần thứ hai giảm nghiêm ngặt đến 0 sau hữu hạn bước.

### Bài 3 — Tìm lỗi trong một hàm đệ quy

```python
def tim_sai(n):
    if n == 1:
        return 1
    return n * tim_sai(n - 1)
```

**Câu hỏi:** điều gì xảy ra với `n=0` hoặc `n=-2`? Trả lời: chương trình không đạt `n==1` nếu cứ giảm `n`, nên sẽ tiếp tục gọi đến khi gặp giới hạn thực thi. Cần đặc tả miền `n>=0`, từ chối số âm và dùng trường hợp cơ sở `n==0` trả 1.

### Bài 4 — Tìm số bước đệ quy

Một hàm xử lý một nửa dữ liệu mỗi lần:

```text
T(n) = T(n/2) + O(1), n > 1
T(1) = O(1)
```

**Câu hỏi:** với \(n=2^{10}\), có bao nhiêu lần giảm một nửa trước khi còn 1 phần tử? **Gợi ý:** 10 lần chia đôi; tính cả lời gọi ở trường hợp cơ sở thì đường gọi có 11 khung trong ví dụ lý tưởng. Từ đó suy ra thời gian \(O(\log n)\) và chiều sâu ngăn xếp \(O(\log n)\).

### Bài 5 — Cấu trúc phân cấp có chu trình

Danh mục chuyên mục có `A → B → C → A`. Hãy giải thích:

1. Vì sao hàm duyệt cây đệ quy ở mục 9.1 không đủ?
2. Tập `da_tham` được dùng để ngăn điều gì?
3. Nếu các nút có thể được thêm/xóa khi đang duyệt, phải đưa vào đặc tả những giả định nào?

**Gợi ý:** đây là đồ thị có chu trình, không phải cây thuần. Cần đánh dấu đã thăm và xác định cách xử lý dữ liệu thay đổi đồng thời, quyền truy cập, lỗi truy xuất và thứ tự kết quả.

### Bài 6 — Chọn cách hiện thực theo yêu cầu

Một hệ thống phải xử lý cây JSON mà người dùng có thể gửi độ sâu lên tới hàng chục nghìn tầng. Hãy đề xuất cách thiết kế.

**Gợi ý:** nên có giới hạn độ sâu/kích thước hợp lý, kiểm tra dữ liệu và cân nhắc ngăn xếp tường minh hoặc bộ phân tích cú pháp dạng luồng. Không nên giả định trình chạy Python sẽ chịu được hàng chục nghìn lời gọi đệ quy. Đồng thời xác định cách trả lỗi có kiểm soát khi dữ liệu vượt giới hạn.

## 17. Bảng tự kiểm tra trước khi chọn lặp hoặc đệ quy

| Câu hỏi | Tín hiệu đã thiết kế đúng hướng |
| --- | --- |
| Bài toán đã có miền đầu vào và kết quả mong đợi rõ chưa? | Có đặc tả trường hợp rỗng, nhỏ nhất và dữ liệu không hợp lệ. |
| Trạng thái hiện tại được giữ ở đâu? | Xác định biến lặp hoặc tham số/khung đệ quy. |
| Có cơ sở hoặc điều kiện dừng đúng không? | Không xử lý quá biên, không gọi mãi với cùng kích thước. |
| Có đại lượng tiến triển không? | Giảm số phần tử chưa xét, giảm \(n\), hoặc thu hẹp khoảng. |
| Có thể giải thích tính đúng không? | Bất biến vòng lặp hoặc lập luận quy nạp rõ ràng. |
| Có bao nhiêu nhánh đệ quy và chi phí mỗi nhánh? | Viết được hệ thức truy hồi hoặc đếm vòng. |
| Có bài toán con trùng nhau không? | Cân nhắc memoization hoặc quy hoạch động. |
| Chiều sâu có thể lớn đến mức nào? | Giới hạn stack được biết và xử lý. |
| Dữ liệu có chu trình hoặc do bên ngoài cung cấp không? | Tập đã thăm, hạn mức và xử lý lỗi được đặc tả. |
| Kết quả có được kiểm thử ở biên và quy mô thực tế? | Có kiểm thử cùng giá trị kỳ vọng và đánh giá tài nguyên. |

## 18. Tổng kết

**Lặp** và **đệ quy** là hai cách tổ chức cùng một ý tưởng quan trọng: giải bài toán bằng các bước có trạng thái và phải tiến tới điều kiện dừng.

- Vòng lặp thường sử dụng **biến điều khiển và bất biến vòng lặp**; đệ quy thường dựa vào **trường hợp cơ sở, lời gọi bài toán con và chứng minh quy nạp**.
- Hai cách có thể giải cùng một bài toán nhưng khác nhau về **chiều sâu ngăn xếp, bộ nhớ phụ trợ, số bước, chi phí sao chép và khả năng bảo trì**.
- Đệ quy phản ánh tốt cấu trúc **cây, đồ thị, dữ liệu lồng nhau và thuật toán chia để trị**, nhưng cần lưu ý bài toán con trùng, chu trình và giới hạn lời gọi.
- Một thuật toán đệ quy có thể không hiệu quả như Fibonacci ngây thơ; **ghi nhớ kết quả, quy hoạch động hoặc chuyển sang lặp** giúp tránh tính toán trùng.
- Cả hai đều cần **đặc tả đúng, kiểm tra trường hợp biên và phân tích tài nguyên**. Không thể chỉ nhìn số dòng mã hay số lần gọi để kết luận thuật toán tốt hơn.

Khi gặp bài toán mới, hãy tự hỏi: **“Phần nhỏ hơn của bài toán là gì? Trạng thái nào phải được giữ? Bước nào làm tiến tới kết thúc? Và có cần giữ những lời gọi chưa hoàn thành trên ngăn xếp không?”** Những câu hỏi này giúp lựa chọn lặp hay đệ quy dựa trên lý do kỹ thuật thay vì thói quen.
