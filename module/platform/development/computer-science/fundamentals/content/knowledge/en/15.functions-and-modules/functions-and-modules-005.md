# Đệ quy, ngăn xếp lời gọi và giới hạn độ sâu

Khi duyệt một cây thư mục, mỗi thư mục lại có thể chứa các thư mục con. Khi tính giai thừa, lời giải của `n!` sử dụng kết quả của `(n-1)!`. Khi phân tích một biểu thức lồng ngoặc, một phần bên trong có thể tuân theo đúng quy tắc của toàn biểu thức. Những bài toán này có một cấu trúc chung: **bài toán có thể được diễn đạt thông qua các bài toán cùng loại nhưng đơn giản hơn**. Đó là hoàn cảnh tự nhiên của **đệ quy** (*recursion*).

Tuy nhiên, một hàm tự gọi không phải lúc nào cũng dừng, và mỗi lời gọi thường cần một **khung thực thi** (*stack frame*) trong **ngăn xếp lời gọi** (*call stack*). Nếu độ sâu lồng lời gọi quá lớn, chương trình có thể gặp giới hạn của môi trường chạy dù thuật toán đúng về mặt toán học. Muốn dùng đệ quy an toàn, người lập trình phải hiểu **trường hợp cơ sở, điều kiện tiến triển, quá trình gọi–trả về, chi phí thời gian và bộ nhớ**.

Bài học thuộc chương **Hàm và mô-đun** của nền tảng khoa học máy tính. Các ví dụ Python được dùng để làm rõ khái niệm; các nguyên lý kết nối với thuật toán, cấu trúc dữ liệu cây/đồ thị, logic chứng minh, bộ nhớ tiến trình, hệ điều hành và cách tổ chức mã trong các mô-đun.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **đệ quy trực tiếp**, **đệ quy gián tiếp**, **lời gọi hàm thông thường** và **vòng lặp**.
2. Lần vết các khung ngăn xếp, tham số cục bộ, thứ tự gọi sâu và thứ tự trả về bằng bảng hoặc sơ đồ.
3. Xác định **điều kiện cơ sở** và **đại lượng tiến triển** để lập luận chương trình kết thúc.
4. Chứng minh tính đúng của một thuật toán đệ quy đơn giản bằng quy nạp.
5. Phân tích **số lần gọi**, **độ sâu đồng thời** và **bộ nhớ ngăn xếp**, không đánh đồng chúng.
6. Hiểu `RecursionError` và vai trò của giới hạn đệ quy trong Python; biết khi nào **không nên tự tăng giới hạn**.
7. Phân biệt đệ quy đuôi với tối ưu đệ quy đuôi, chuyển bài toán thích hợp sang **vòng lặp** hoặc **ngăn xếp tường minh**.
8. Dùng đệ quy đúng cách với cây, đồ thị, dữ liệu lồng nhau, đồng thời xử lý chu trình và đầu vào không tin cậy.

## 1. Đệ quy là gì?

**Đệ quy** là kỹ thuật định nghĩa hoặc giải quyết một vấn đề bằng cách áp dụng **cùng một quy tắc** cho một hay nhiều **trường hợp con** của vấn đề ấy.

Một thuật toán đệ quy có ba yếu tố quan trọng:

1. **Trường hợp cơ sở** (*base case*): giải trực tiếp, không cần gọi tiếp.
2. **Bước đệ quy** (*recursive step*): gọi cùng thuật toán trên trường hợp con.
3. **Tiến triển** (*progress*): mỗi chuỗi gọi tiếp phải tiến về một trường hợp cơ sở theo một đại lượng có thứ tự và không thể giảm vô hạn.

Ví dụ giai thừa của số nguyên không âm:

$$
0!=1,\qquad n!=n\cdot(n-1)! \quad(n\ge1).
$$

```python
def giai_thua(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n == 0:
        return 1
    return n * giai_thua(n - 1)


print(giai_thua(0))  # 1
print(giai_thua(4))  # 24
```

Trong hàm này:

- **Cơ sở:** `n == 0` trả 1.
- **Bước đệ quy:** `giai_thua(n - 1)`.
- **Tiến triển:** với `n > 0`, đối số mới nhỏ hơn đối số cũ một đơn vị và vẫn không âm.

**Gọi lại cùng tên hàm chưa đủ để là một lời giải đệ quy đúng.** Nếu bỏ điều kiện cơ sở hoặc gọi lại với dữ liệu không tiến triển, thuật toán có thể không kết thúc.

### 1.1. Đệ quy trực tiếp và gián tiếp

```python
def la_so_chan(n: int) -> bool:
    if n == 0:
        return True
    return la_so_le(n - 1)


def la_so_le(n: int) -> bool:
    if n == 0:
        return False
    return la_so_chan(n - 1)


print(la_so_chan(4))  # True
print(la_so_le(5))    # True
```

Ví dụ hai hàm trên **giả định** `n` là số nguyên không âm. Hàm `la_so_chan` gọi `la_so_le`, rồi hàm kia có thể gọi trở lại `la_so_chan`: đó là **đệ quy gián tiếp** (*mutual/indirect recursion*). Các tên hàm khác nhau không loại bỏ nhu cầu có điều kiện cơ sở và tiến triển.

Trong phần mềm thực, nên kiểm tra miền đầu vào ở một hàm giao diện chung hoặc ở các điểm công khai phù hợp. Nếu gọi ví dụ này với số nguyên âm, `n` sẽ tiếp tục giảm và không đạt 0.

### 1.2. Đệ quy khác vòng lặp ở đâu?

| Cơ chế | Đệ quy | Vòng lặp |
| --- | --- | --- |
| Lặp lại công việc | Hàm gọi hàm (có thể gọi chính nó) | `for`, `while` hoặc cơ chế lặp tương đương |
| Trạng thái trung gian | Thường nằm trong từng khung lời gọi | Thường được duy trì trong biến vòng lặp |
| Điều kiện dừng | Trường hợp cơ sở hoặc nhánh không gọi tiếp | Điều kiện lặp trở thành sai hoặc lệnh thoát |
| Ngữ nghĩa xử lý | Tự nhiên với dữ liệu phân cấp, chia bài toán con | Tự nhiên với chuỗi bước tuyến tính |
| Bộ nhớ | Có thể cần ngăn xếp lời gọi theo độ sâu | Có thể dùng ít bộ nhớ điều khiển hơn, hoặc cần ngăn xếp tường minh |

**Đệ quy không đồng nghĩa chậm**, và **vòng lặp không tự động đúng hơn**. Sự lựa chọn phụ thuộc cấu trúc bài toán, yêu cầu bộ nhớ, độ sâu và khả năng chứng minh.

## 2. Ngăn xếp lời gọi: trạng thái của các lời gọi chưa hoàn tất

Khi một hàm gọi hàm khác, chương trình thường cần nhớ **đang thực hiện tới đâu** để quay lại sau khi hàm con trả về. Các thông tin cần thiết cho một lời gọi được quản lý trong một **khung thực thi** (*frame*).

Tùy ngôn ngữ, trình biên dịch và runtime, một khung có thể bao gồm hoặc liên hệ tới:

- Các **tham số** và **biến cục bộ** của lời gọi đó.
- Vị trí hoặc thông tin để **tiếp tục thực thi** sau khi hàm con hoàn tất.
- Trạng thái phục vụ biểu thức đang tính, xử lý ngoại lệ và thông tin quản lý.
- Các tham chiếu tới đối tượng; **không nhất thiết toàn bộ đối tượng nằm ngay trong khung**.

Các khung đang hoạt động được tổ chức theo nguyên lý **vào sau, ra trước (LIFO)**: lời gọi mới xuất hiện trên đỉnh; khi nó hoàn tất, điều khiển trở về lời gọi đang chờ ngay bên dưới.

### 2.1. Lần vết `giai_thua(3)`

```text
giai_thua(3)
  cần 3 * giai_thua(2)
    cần 2 * giai_thua(1)
      cần 1 * giai_thua(0)
        gặp cơ sở -> trả 1
      giai_thua(1) trả 1 * 1 = 1
    giai_thua(2) trả 2 * 1 = 2
  giai_thua(3) trả 3 * 2 = 6
```

**Trong pha đi xuống**, chương trình tạo các lời gọi con và giữ trạng thái «còn chờ nhân với `n`». **Trong pha đi lên**, các lời gọi con trả kết quả, rồi từng lời gọi cha hoàn tất công việc còn lại.

### 2.2. Bảng lần vết theo sự kiện gọi–trả

| Sự kiện | Lời gọi ở đỉnh | `n` của lời gọi đó | Hành động | Giá trị trả nếu có |
| ---: | --- | ---: | --- | ---: |
| 1 | `giai_thua(3)` | 3 | Gọi `giai_thua(2)` | — |
| 2 | `giai_thua(2)` | 2 | Gọi `giai_thua(1)` | — |
| 3 | `giai_thua(1)` | 1 | Gọi `giai_thua(0)` | — |
| 4 | `giai_thua(0)` | 0 | Gặp cơ sở, trả `1` | 1 |
| 5 | `giai_thua(1)` | 1 | Nhân `1×1` | 1 |
| 6 | `giai_thua(2)` | 2 | Nhân `2×1` | 2 |
| 7 | `giai_thua(3)` | 3 | Nhân `3×2` | 6 |

**Có bốn lời gọi**, nhưng không phải cả bốn hoàn tất tại cùng một thời điểm. Khi `giai_thua(0)` đang chạy, ba lời gọi cha còn chờ kết quả. Ngay sau đó, các khung lần lượt được giải phóng khi từng lời gọi trả về.

### 2.3. Sơ đồ các khung khi đang ở mức sâu nhất

```mermaid
flowchart BT
    A["Đáy: giai_thua(3), chờ 3 × kết quả con"] --> B["giai_thua(2), chờ 2 × kết quả con"]
    B --> C["giai_thua(1), chờ 1 × kết quả con"]
    C --> D["Đỉnh: giai_thua(0), trả 1"]
```

Các hộp biểu diễn **các lời gọi đang hoạt động**, không phải bốn bản sao của biến `n` trong một phạm vi duy nhất. Mỗi lần gọi có **liên kết tham số cục bộ riêng**, dù tất cả cùng dùng tên `n`.

### 2.4. Khung lời gọi khác đối tượng trên heap

Trong CPython, đối tượng như list, dict và nhiều giá trị khác được quản lý bởi bộ nhớ của runtime; một khung có thể giữ **tham chiếu** tới những đối tượng đó. Nếu hai lời gọi giữ cùng một tham chiếu đến list mutable, việc một lời gọi sửa list có thể được lời gọi khác quan sát.

Không nên đơn giản hóa rằng «toàn bộ dữ liệu của hàm được sao chép lên stack». Cách bố trí bộ nhớ cụ thể tùy runtime, trong khi ý nghĩa quan trọng đối với thuật toán là **mỗi lời gọi đang chờ cần giữ đủ trạng thái để tiếp tục**.

## 3. Số lời gọi khác độ sâu lời gọi

Hai đại lượng thường bị đánh đồng:

- **Tổng số lời gọi:** trong cả quá trình chạy, hàm được gọi bao nhiêu lần.
- **Độ sâu đồng thời tối đa:** tại thời điểm sâu nhất, có bao nhiêu lời gọi **đang hoạt động và lồng nhau**.

Với `giai_thua(n)` (tính cả lời gọi cơ sở `giai_thua(0)`), cả tổng số lời gọi lẫn độ sâu tối đa đều bằng `n+1`.

Nhưng với một hàm xử lý cây có nhiều nhánh, **tổng số lời gọi có thể rất lớn trong khi độ sâu tối đa vẫn nhỏ**.

Ví dụ cây nhị phân cân bằng có `n` nút và chiều cao `h≈\log_2 n`:

- Duyệt đệ quy có thể gọi hàm **`\Theta(n)` lần**.
- Số lời gọi nút đang hoạt động đồng thời chỉ khoảng **`O(h)=O(\log n)`**.

Ngược lại, cây suy biến thành một đường dài có `n` nút vẫn có tổng số lời gọi `\Theta(n)` nhưng độ sâu tối đa **`\Theta(n)`**.

### Một cách hình dung

```mermaid
flowchart TB
    R["A"] --> L["B"]
    R --> M["C"]
    L --> LL["D"]
    L --> LR["E"]
    M --> ML["F"]
    M --> MR["G"]
```

Khi duyệt cây trên theo chiều sâu từ trái sang phải, đường đang mở sâu nhất có thể là `A→B→D`. Không phải mọi nút `A,B,C,D,E,F,G` cùng nằm trên ngăn xếp lời gọi.

**Phân tích độ sâu** đặc biệt quan trọng vì giới hạn ngăn xếp phụ thuộc **số khung đồng thời**, không đơn thuần phụ thuộc **tổng số lời gọi qua thời gian**.

## 4. Điều kiện cơ sở và đại lượng tiến triển

Một hàm đệ quy có thể có cơ sở nhưng vẫn không kết thúc nếu các lời gọi không bao giờ đạt tới cơ sở.

### 4.1. Có cơ sở nhưng không tiến triển

```python
# Ví dụ SAI — không chạy:
def sai(n):
    if n == 0:
        return 0
    return sai(n)  # Đối số không đổi.
```

Với `n=5`, điều kiện cơ sở `n==0` luôn sai. Mỗi lời gọi giữ nguyên `n=5`, nên hàm cứ tạo lời gọi mới cho đến khi môi trường chặn hoặc hết tài nguyên.

### 4.2. Tiến triển nhưng đi sai hướng

```python
# Ví dụ SAI — không chạy với n>0:
def sai_huong(n):
    if n == 0:
        return 0
    return sai_huong(n + 1)
```

Đối với miền số nguyên không âm, `n` tăng mãi, không tiến về `0`. Phải chọn quy tắc thay đổi **phù hợp với điều kiện cơ sở** và miền đầu vào.

### 4.3. Đại lượng hạng (*ranking function*)

Một cách chứng minh kết thúc là chọn đại lượng `V(state)` nhận giá trị trong tập **không có chuỗi giảm vô hạn**, thường là số nguyên không âm, sao cho:

1. Khi còn phải gọi đệ quy, `V≥0`.
2. Mỗi lời gọi tiếp theo làm `V` **giảm nghiêm ngặt**.
3. Khi không thể giảm tiếp, thuật toán xử lý một trường hợp cơ sở.

Với giai thừa, chọn `V=n`.

Với tìm kiếm nhị phân, có thể chọn **độ dài khoảng ứng viên** `V=hi-lo`. Mỗi lời gọi đệ quy phải làm khoảng này ngắn lại; chỉ thay đổi một cận mà vẫn giữ nguyên độ dài là dấu hiệu lỗi.

Với duyệt cây hữu hạn không có chu trình, có thể dùng **kích thước cây con** hoặc **độ cao còn lại** làm đại lượng tiến triển. Nhưng với đồ thị có chu trình, «đi sang một nút khác» chưa bảo đảm tiến triển; cần thêm tập đã thăm hoặc quy tắc ngăn quay lại trạng thái cũ.

### 4.4. Quy trình thiết kế từ cơ sở đến truy hồi

```mermaid
flowchart TD
    A["Nhận trạng thái của bài toán"] --> B{"Là trường hợp cơ sở?"}
    B -- "Có" --> C["Trả đáp án trực tiếp"]
    B -- "Không" --> D["Chọn một hoặc nhiều bài toán con"]
    D --> E{"Mỗi bài toán con có tiến triển?"}
    E -- "Không" --> F["Sửa định nghĩa trạng thái/truy hồi"]
    F --> B
    E -- "Có" --> G["Gọi hàm đệ quy trên trạng thái con"]
    G --> H["Kết hợp các kết quả con"]
    H --> I["Trả kết quả về lời gọi cha"]
```

Việc «có tiến triển» và «có cơ sở» là điều kiện trọng yếu để chứng minh kết thúc, nhưng còn cần chứng minh **công thức kết hợp là đúng** thì thuật toán mới cho kết quả đúng.

## 5. Chứng minh đúng đắn bằng quy nạp

Với `giai_thua(n)`, ta có thể chứng minh hàm trả `n!` cho mọi số nguyên không âm `n`, **nếu lời gọi thực thi hoàn tất** trong môi trường có đủ tài nguyên.

**Bước cơ sở:** `n=0`, hàm trả `1=0!`.

**Giả thiết quy nạp:** giả sử hàm trả đúng `(n-1)!` đối với `n-1≥0`.

**Bước quy nạp:** với `n≥1`, hàm tính `n * giai_thua(n-1)`. Theo giả thiết, lời gọi con trả `(n-1)!`. Vì vậy kết quả là:

$$
n\cdot(n-1)!=n!.
$$

**Kết luận:** với mỗi `n≥0`, quy tắc đệ quy toán học trả giá trị đúng, và `n` giảm về 0 nên có tính kết thúc ở mức thuật toán trừ khi gặp hạn chế tài nguyên bên ngoài.

### Hai mệnh đề cần phân biệt

- **Độ đúng từng phần (*partial correctness*):** nếu hàm hoàn tất bình thường, kết quả đáp ứng hậu điều kiện.
- **Độ đúng toàn phần (*total correctness*):** ngoài kết quả đúng còn có bảo đảm thuật toán kết thúc trên mọi đầu vào thuộc miền đã định, theo mô hình tính toán.

Một chứng minh toán học về độ đúng toàn phần **không tự bảo đảm** bản hiện thực chạy được với đầu vào cực lớn trên máy hữu hạn. Khi bộ nhớ ngăn xếp không đủ, runtime có thể báo lỗi trước khi đến cơ sở.

## 6. Phân tích thời gian và bộ nhớ của đệ quy

Có hai câu hỏi độc lập:

1. **Tổng công việc:** tất cả lời gọi cộng lại thực hiện bao nhiêu thao tác?
2. **Không gian đồng thời:** nhiều nhất bao nhiêu khung lời gọi và dữ liệu bổ sung cần giữ cùng lúc?

### 6.1. Giai thừa

Với mô hình xem phép nhân trên số nguyên là một phép toán chi phí hằng:

$$
T(n)=T(n-1)+\Theta(1),\qquad T(0)=\Theta(1).
$$

Do đó:

$$
T(n)=\Theta(n).
$$

Độ sâu lời gọi tối đa `n+1`, nên bộ nhớ **dành cho khung đệ quy** là `O(n)` nếu mỗi khung có chi phí hằng trong mô hình.

**Lưu ý về số nguyên lớn:** số chữ số của `n!` tăng khi `n` tăng, nên phép nhân số nguyên lớn không thực sự có chi phí hằng. Phát biểu `\Theta(n)` ở trên chỉ là **số bước nhân hoặc lời gọi** trong mô hình đơn giản; phân tích bit phức tạp hơn.

### 6.2. Bảng các dạng đệ quy phổ biến

| Thuật toán | Truy hồi thời gian mô hình | Thời gian | Độ sâu lời gọi tối đa |
| --- | --- | --- | --- |
| Giai thừa `n!` | `T(n)=T(n-1)+O(1)` | `O(n)` | `O(n)` |
| Tổng phần tử bằng cách giảm `n` | `T(n)=T(n-1)+O(1)` | `O(n)` | `O(n)` |
| Tìm nhị phân trên mảng đã sắp xếp | `T(n)=T(n/2)+O(1)` | `O(\log(n+1))` | `O(\log(n+1))` |
| Fibonacci đệ quy ngây thơ | `T(n)=T(n-1)+T(n-2)+O(1)` | Hàm mũ, `\Theta(\varphi^n)` trong mô hình đơn giản | `O(n)` |
| Duyệt cây có `N` nút | Mỗi nút được xử lý một lần | `O(N)` | `O(h)` theo chiều cao `h` |

Với cây, bảng giả định cấu trúc **không có chu trình**, và khung chỉ giữ lượng trạng thái phụ hằng. Với Fibonacci, `\varphi=(1+\sqrt5)/2` là tỷ số vàng. Cách đếm thực tế còn phụ thuộc các chi phí thao tác trên giá trị lớn và triển khai.

### 6.3. Độ sâu tối đa và bộ nhớ của nhánh chưa hoàn tất

Một lời gọi có thể cần giữ nhiều dữ liệu cục bộ, chẳng hạn mảng phụ kích thước `n` hoặc tập kết quả tạm. Khi đó không được tự kết luận **bộ nhớ `O(h)`** chỉ từ độ sâu `h`. Phải cộng **chi phí bộ nhớ mỗi khung** và **các đối tượng tồn tại đồng thời**.

Ví dụ hàm xử lý chuỗi bằng cách tạo bản sao `s[1:]` ở mỗi mức có thể tiêu tốn nhiều bộ nhớ hơn hàm chỉ tăng một chỉ số, dù cả hai có số mức đệ quy giống nhau.

## 7. Fibonacci: đệ quy dễ hiểu nhưng có bài toán con lặp

Dãy Fibonacci:

$$
F(0)=0,\qquad F(1)=1,\qquad
F(n)=F(n-1)+F(n-2)\quad(n\ge2).
$$

### 7.1. Bản đệ quy thuần

```python
def fib_thuan(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n <= 1:
        return n
    return fib_thuan(n - 1) + fib_thuan(n - 2)


print(fib_thuan(6))  # 8
```

Các lời gọi con lặp lại trạng thái:

```mermaid
flowchart TD
    A["F(5)"] --> B["F(4)"]
    A --> C["F(3)"]
    B --> D["F(3) tính lại"]
    B --> E["F(2)"]
    C --> F["F(2)"]
    D --> G["F(2) lại"]
```

Sơ đồ chỉ biểu diễn **một phần** cây lời gọi; các nhánh cơ sở được lược bỏ. Điều quan trọng: dù độ sâu chỉ `O(n)`, **số lời gọi tổng cộng** tăng theo hàm mũ vì `F(k)` bị tính lại nhiều lần.

### 7.2. Ghi nhớ kết quả (*memoization*)

```python
from functools import lru_cache


def fib_co_nho(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    @lru_cache(maxsize=None)
    def f(k: int) -> int:
        if k <= 1:
            return k
        return f(k - 1) + f(k - 2)

    return f(n)


print(fib_co_nho(6))   # 8
print(fib_co_nho(20))  # 6765
```

Với cache, mỗi trạng thái `k` từ 0 tới `n` thường chỉ cần tính một lần. Trong mô hình chi phí số học hằng số:

- **Thời gian:** `O(n)`, thay cho tăng theo hàm mũ.
- **Cache:** `O(n)` kết quả.
- **Độ sâu đệ quy:** vẫn có thể **`O(n)`**, do cần đi dần từ `n` tới cơ sở.

**Memoization giảm số lần tính lặp, không tự loại bỏ giới hạn độ sâu lời gọi.** Với `n` rất lớn, phiên bản có nhớ vẫn có thể gặp `RecursionError` trong Python.

### 7.3. Lập bảng (*tabulation*) để loại ngăn xếp đệ quy

```python
def fib_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


print(fib_lap(0))    # 0
print(fib_lap(1))    # 1
print(fib_lap(20))   # 6765
```

Hàm lặp dùng `O(n)` phép cộng và **`O(1)` biến giữ trạng thái** theo mô hình đếm biến, không dùng ngăn xếp đệ quy tăng theo `n`. Tuy nhiên, giá trị Fibonacci lớn cần ngày càng nhiều bit để biểu diễn; **bộ nhớ theo bit không phải hằng số**.

## 8. Đệ quy đuôi và câu chuyện tối ưu lời gọi

Một lời gọi đệ quy là **ở vị trí đuôi** (*tail position*) khi kết quả của nó được **trả trực tiếp**, không còn công việc cần thực hiện ở lời gọi cha sau khi hàm con trả về.

Hai ví dụ khác nhau:

```python
def giai_thua_khong_duoi(n: int) -> int:
    if n == 0:
        return 1
    return n * giai_thua_khong_duoi(n - 1)


def giai_thua_duoi(n: int, tich: int = 1) -> int:
    if n == 0:
        return tich
    return giai_thua_duoi(n - 1, tich * n)
```

**Giả định:** cả hai được gọi với `n` nguyên không âm; đây là ví dụ cấu trúc nên chưa có validation.

Ở hàm đầu, sau khi `giai_thua_khong_duoi(n-1)` trả, lời gọi cha vẫn phải **nhân với `n`**. Ở hàm thứ hai, kết quả lời gọi con được **trả ngay**, còn giá trị tích tích lũy được truyền xuống bằng tham số `tich`.

### 8.1. Tail-call optimization không phải tính chất của mọi runtime

Một số ngôn ngữ/trình biên dịch có thể tối ưu lời gọi ở vị trí đuôi để **tái sử dụng khung** và không tăng độ sâu ngăn xếp. Nhưng:

> **Python thông thường không bảo đảm tối ưu đệ quy đuôi; chuyển thành tail recursion không loại bỏ nguy cơ `RecursionError`.**

Hai phiên bản giai thừa ở trên đều có thể tạo `O(n)` mức lời gọi trên Python. Để kiểm soát bộ nhớ, cần **thực sự viết vòng lặp** hoặc dùng một cách biểu diễn khác.

### 8.2. Chuyển đệ quy đuôi sang vòng lặp

```python
def giai_thua_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    tich = 1
    while n > 0:
        tich *= n
        n -= 1
    return tich


print(giai_thua_lap(6))  # 720
```

Mỗi vòng lặp giữ lại hai thành phần **`n` còn phải xử lý** và **`tich` đã tích lũy**. Thay vì tạo một khung mới, nó **cập nhật trạng thái** trong cùng một lần gọi hàm.

### 8.3. Một phép biến đổi cần giữ đúng hợp đồng

Khi thay đệ quy bằng vòng lặp, cần kiểm tra:

- Thứ tự thao tác có quan trọng không?
- Có xử lý ngoại lệ, tài nguyên hoặc tác động phụ tại từng mức lời gọi không?
- Có một hay **nhiều nhánh đệ quy**?
- Có cần dựng kết quả khi quay ngược từ con về cha không?

Không phải mọi hàm đệ quy đều chuyển thành vòng lặp `while` chỉ bằng cách «đổi `return f(...)` thành `n = ...`». Đôi khi cần **ngăn xếp tường minh** để giữ trạng thái các nhánh đang chờ.

## 9. Thuật toán Euclid: đệ quy có độ sâu được chặn tốt

Để tính **ước chung lớn nhất (GCD)** của hai số nguyên không âm, không đồng thời bằng 0:

$$
\gcd(a,b)=
\begin{cases}
a,&b=0,\\
\gcd(b,\ a\bmod b),&b>0.
\end{cases}
$$

### 9.1. Phiên bản đệ quy

```python
def ucln_de_quy(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Cần hai số nguyên")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Hai số không âm và không cùng bằng 0")

    def tinh(x: int, y: int) -> int:
        if y == 0:
            return x
        return tinh(y, x % y)

    return tinh(a, b)


print(ucln_de_quy(48, 18))  # 6
print(ucln_de_quy(7, 0))    # 7
```

### 9.2. Lần vết

```text
ucln(48,18)
→ ucln(18,12)
→ ucln(12,6)
→ ucln(6,0)
→ trả 6
```

Ở mỗi bước `y>0`, phần dư thỏa `0≤x mod y<y`. Vì vậy đối số thứ hai **giảm nghiêm ngặt** khi nó đang dương và cuối cùng trở thành 0.

Chi phí theo số bước chia lấy dư tăng **`O(\log(\max(a,b)+1))`** trong mô hình phép chia số nguyên hằng số (với `a,b` không cùng bằng 0). Độ sâu lời gọi cũng cùng bậc logarit trong mô hình. Chi phí bit thực tế của phép chia phụ thuộc số bit của đầu vào.

### 9.3. Phiên bản lặp

```python
def ucln_lap(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Cần hai số nguyên")
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("Đầu vào không hợp lệ")

    while b != 0:
        a, b = b, a % b
    return a
```

Phiên bản lặp tránh tích lũy khung lời gọi, thích hợp khi tính toán trong một dịch vụ có yêu cầu kiểm soát tài nguyên. Trạng thái toán học `(a,b)` và quan hệ truy hồi **không thay đổi**.

## 10. Đệ quy trên cây: độ sâu phụ thuộc hình dạng dữ liệu

Một **cây** gồm các nút và các quan hệ cha–con, không có chu trình. Mỗi nút có thể chứa một danh sách nút con. Đệ quy phù hợp vì **mỗi cây con cũng là một cây**.

### 10.1. Định nghĩa nút cây

```python
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Node:
    value: str
    children: list[Node] = field(default_factory=list)


root = Node("A", [
    Node("B", [Node("D"), Node("E")]),
    Node("C", [Node("F")]),
])
```

`field(default_factory=list)` tạo danh sách con riêng cho từng nút. Không nên viết `children=[]` như một giá trị mặc định mutable dùng chung.

### 10.2. Duyệt tiền thứ tự (*preorder*)

Thứ tự tiền tự: **xử lý nút hiện tại trước**, sau đó duyệt lần lượt các cây con.

```python
def preorder_recursive(node: Node) -> list[str]:
    result = [node.value]
    for child in node.children:
        result.extend(preorder_recursive(child))
    return result


print(preorder_recursive(root))  # ['A', 'B', 'D', 'E', 'C', 'F']
```

Hàm này dễ đọc, nhưng có một điểm cần phân tích chi phí: mỗi lời gọi **tạo list kết quả mới**, rồi cha dùng `extend`. Trong cây suy biến thành đường dài, việc sao chép/ghép các danh sách con có thể khiến tổng công việc tăng đến **`O(N²)`**; không nên tự cho rằng mọi phiên bản duyệt cây đệ quy đều `O(N)` chỉ vì mỗi nút có một lời gọi.

### 10.3. Thu kết quả bằng một list tích lũy

```python
def preorder_collect(node: Node) -> list[str]:
    result: list[str] = []

    def visit(current: Node) -> None:
        result.append(current.value)
        for child in current.children:
            visit(child)

    visit(node)
    return result


print(preorder_collect(root))  # ['A', 'B', 'D', 'E', 'C', 'F']
```

Trong mô hình `append` khấu hao hằng số và mỗi cạnh được duyệt đúng một lần:

- **Thời gian:** `O(N)` cho cây có `N` nút.
- **Kết quả:** `O(N)` bộ nhớ để chứa `N` giá trị.
- **Ngăn xếp lời gọi:** `O(h)` với `h` là số mức nút tối đa trên một đường gốc–lá.

Với cây cân bằng `h≈\log N`; với cây một nhánh dài `h=N`. **Độ sâu dữ liệu quyết định rủi ro giới hạn đệ quy**, không chỉ số nút tổng cộng.

### 10.4. Nhận diện hình dạng cây

```mermaid
flowchart LR
    subgraph CanBang["Cây phân nhánh"]
        A["A"] --> B["B"]
        A --> C["C"]
        B --> D["D"]
        B --> E["E"]
        C --> F["F"]
        C --> G["G"]
    end
    subgraph Chuoi["Cây suy biến"]
        X["X"] --> Y["Y"]
        Y --> Z["Z"]
        Z --> W["W"]
    end
```

Cây bên phải có ít nút hơn nhưng một đường đi từ gốc đến lá **chiếm gần như toàn bộ số nút**. Nếu dữ liệu được tạo bởi người dùng hoặc tích lũy trong thời gian dài, không nên tự giả định cây luôn cân bằng.

## 11. Chuyển duyệt cây sang ngăn xếp tường minh

**Ngăn xếp lời gọi của runtime** và **ngăn xếp do chương trình tự tạo** cùng theo nguyên lý LIFO. Ta có thể mô phỏng duyệt sâu bằng một `list` dùng làm stack:

```python
def preorder_iterative(root: Node) -> list[str]:
    result: list[str] = []
    stack: list[Node] = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        # Vì stack là LIFO, đẩy con theo thứ tự ngược
        # để xử lý con đầu tiên trước.
        for child in reversed(node.children):
            stack.append(child)

    return result


print(preorder_iterative(root))  # ['A', 'B', 'D', 'E', 'C', 'F']
```

### 11.1. Vì sao phải đẩy con theo thứ tự ngược?

Giả sử nút `A` có hai con `B` và `C`, muốn duyệt `B` trước `C`. Vì `pop()` lấy phần tử **được đẩy cuối cùng**, ta cần đẩy `C` trước rồi mới đẩy `B`. Nếu đẩy `B` rồi `C`, thứ tự xử lý sẽ bị đảo.

### 11.2. Bộ nhớ của ngăn xếp tường minh

Phiên bản lặp:

- Không sử dụng **chuỗi lời gọi đệ quy** tăng theo chiều cao.
- Vẫn dùng một `stack` tự quản lý; lượng phần tử có thể lên đến **`O(N)`** với cây nhiều nhánh.
- Có thể xử lý cây rất sâu mà không chạm **giới hạn lời gọi đệ quy** của Python, nhưng vẫn có thể hết **bộ nhớ heap** nếu dữ liệu quá lớn.

**Chuyển sang iterative không đồng nghĩa thuật toán dùng `O(1)` bộ nhớ.** Nó chuyển trạng thái chờ từ stack do runtime quản lý sang cấu trúc do người lập trình quản lý, qua đó kiểm soát tài nguyên và xử lý lỗi linh hoạt hơn.

### 11.3. Tổng quát hóa: mô phỏng cả «quay về sau con»

Tiền thứ tự chỉ cần nhớ **nút sẽ xử lý tiếp**. Nếu bài toán cần tính kết quả **sau khi xử lý tất cả con** (*postorder*), mô phỏng đệ quy có thể cần lưu thêm:

- Nút hiện tại.
- Vị trí con tiếp theo.
- Trạng thái «chưa thăm/đã xử lý con».
- Kết quả tạm của những con đã hoàn tất.

Đây là bản chất của **mô phỏng khung lời gọi**: muốn thay thế đệ quy đúng, phải giữ những thông tin mà lời gọi cha vốn cần khi hàm con trả về.

## 12. Đồ thị có chu trình: khi đệ quy không còn tự tiến về cơ sở

Một **đồ thị** có thể chứa chu trình, ví dụ `A→B→C→A`. Nếu dùng hàm thăm hàng xóm rồi gọi tiếp mà không ghi nhận đã thăm, chương trình có thể lặp lại `A` vô hạn.

### 12.1. Ví dụ đồ thị

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
    C --> D["D"]
```

Thao tác:

```python
# Ví dụ SAI — có thể đệ quy vô hạn trên chu trình:
def visit_bad(node, graph):
    for neighbor in graph[node]:
        visit_bad(neighbor, graph)
```

Hàm trên không có cơ chế ngăn quay lại trạng thái đã gặp. **Giới hạn độ sâu là triệu chứng**, còn nguyên nhân logic là **thiếu quản lý trạng thái đã thăm**.

### 12.2. DFS đệ quy có tập đã thăm

```python
def dfs_recursive(
    graph: dict[str, list[str]], start: str
) -> list[str]:
    visited: set[str] = set()
    order: list[str] = []

    def visit(node: str) -> None:
        if node in visited:
            return
        visited.add(node)  # Đánh dấu TRƯỚC khi đi sang hàng xóm.
        order.append(node)
        for neighbor in graph.get(node, []):
            visit(neighbor)

    visit(start)
    return order


graph = {
    "A": ["B"],
    "B": ["C"],
    "C": ["A", "D"],
    "D": [],
}
print(dfs_recursive(graph, "A"))  # ['A', 'B', 'C', 'D']
```

Tập `visited` ngăn một nút bị duyệt đệ quy lặp vô hạn. Việc **đánh dấu trước khi gọi hàng xóm** rất quan trọng: nếu chỉ đánh dấu sau khi mọi hàng xóm đã xử lý xong, chu trình có thể quay lại nút chưa được đánh dấu.

### 12.3. Độ phức tạp

Với `V` đỉnh có thể tới được và `E` cạnh tương ứng, DFS đệ quy sử dụng:

- **Thời gian:** `O(V+E)` theo mô hình tra cứu set/hash trung bình hằng số.
- **`visited` và `order`:** `O(V)`.
- **Ngăn xếp lời gọi:** `O(V)` trong trường hợp đường đi sâu qua nhiều đỉnh.

Vì vậy, **ngăn chu trình không tự loại bỏ nguy cơ độ sâu lớn**. Một đồ thị dạng đường với hàng trăm nghìn đỉnh có thể hợp lệ và không có chu trình, nhưng DFS đệ quy Python vẫn không phù hợp với mọi độ sâu đó.

### 12.4. DFS lặp với stack

```python
def dfs_iterative(
    graph: dict[str, list[str]], start: str
) -> list[str]:
    visited: set[str] = set()
    order: list[str] = []
    stack = [start]

    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        order.append(node)

        # Đẩy ngược để duyệt giống thứ tự DFS đệ quy
        # trong ví dụ danh sách hàng xóm có thứ tự.
        for neighbor in reversed(graph.get(node, [])):
            if neighbor not in visited:
                stack.append(neighbor)

    return order


print(dfs_iterative(graph, "A"))  # ['A', 'B', 'C', 'D']
```

Phiên bản này tránh độ sâu lời gọi runtime tăng theo đường DFS. Tùy đồ thị, có thể có **một số đỉnh xuất hiện nhiều lần trong stack** trước khi được đánh dấu khi lấy ra; điều này không làm sai kết quả vì kiểm tra `visited` lúc pop, nhưng có thể ảnh hưởng bộ nhớ. Một biến thể khác đánh dấu khi **đẩy** vào stack có thể hạn chế các bản sao, song cần cẩn thận nếu muốn bảo toàn **đúng thứ tự duyệt** của phiên bản đệ quy.

## 13. Giới hạn độ sâu đệ quy trong Python

Python có cơ chế bảo vệ nhằm tránh đệ quy quá sâu trong quá trình thực thi. Với CPython, mô-đun chuẩn `sys` có hàm:

- `sys.getrecursionlimit()`: đọc giới hạn hiện tại mà runtime áp dụng cho đệ quy.
- `sys.setrecursionlimit(limit)`: yêu cầu thay đổi giới hạn trong phạm vi cho phép của runtime.

### 13.1. Xem giới hạn hiện tại

```python
import sys

print(sys.getrecursionlimit())
# Giá trị tùy phiên bản, triển khai và cấu hình;
# không nên mặc định luôn bằng một con số cố định.
```

Giới hạn này không đồng nghĩa «một hàm riêng có thể gọi đúng từng ấy lần» vì **các khung khác của chương trình, trình gỡ lỗi hoặc công cụ chạy** cũng có thể góp phần vào độ sâu đang hoạt động.

### 13.2. Ví dụ chạm giới hạn

```python
def dem_nguoc_de_quy(n: int) -> int:
    if n == 0:
        return 0
    return 1 + dem_nguoc_de_quy(n - 1)


try:
    # Chỉ minh họa kiểm tra trong môi trường có giới hạn;
    # giá trị cụ thể gây lỗi tùy runtime và độ sâu hiện có.
    result = dem_nguoc_de_quy(100_000)
except RecursionError:
    print("Vượt giới hạn đệ quy của môi trường chạy")
```

Hàm đếm ngược có **trường hợp cơ sở đúng** và giảm `n`, nhưng vẫn có thể phát sinh `RecursionError` trước khi đạt 0. Như vậy:

> **Thuật toán có tính kết thúc về mặt toán học không bảo đảm hiện thực đệ quy luôn chạy đến đích trên một máy hữu hạn.**

Trong những triển khai hoặc tình huống khác, tràn ngăn xếp ở mức thấp hơn còn có thể gây **dừng tiến trình**, không nhất thiết luôn được chuyển thành ngoại lệ Python có thể bắt.

### 13.3. Có nên dùng `sys.setrecursionlimit`?

Việc tăng giới hạn không phải cách sửa chung cho mọi lỗi đệ quy. Ví dụ:

```python
import sys

# Chỉ minh họa API, không nên tự động làm trong thư viện:
# sys.setrecursionlimit(10_000)
```

Những điểm cần hiểu:

1. Giới hạn cao hơn **không sửa** lời gọi không tiến triển hay đồ thị bị chu trình.
2. Giới hạn cao hơn **không tăng** bộ nhớ stack có sẵn của hệ điều hành hoặc độ bền của runtime.
3. Đặt giá trị quá cao có thể gây **tràn stack và làm chương trình dừng**.
4. Đặt giới hạn **thấp hơn độ sâu đang hoạt động** có thể bị từ chối.
5. Thay đổi giới hạn là **tác động tới môi trường chạy**, không phải lời giải cho mọi hàm trong ứng dụng.

Với dữ liệu đầu vào có thể rất sâu, ưu tiên **thuật toán lặp**, **stack tường minh**, hoặc **giới hạn độ sâu dữ liệu và xác thực đầu vào**. Chỉ điều chỉnh giới hạn khi có lý do cụ thể, đã đánh giá tài nguyên và kiểm soát môi trường.

### 13.4. Bắt `RecursionError` không thay thế thiết kế tốt

Bắt lỗi ở ranh giới phù hợp có thể giúp báo cho người dùng rằng dữ liệu quá sâu. Nhưng không nên dựa vào việc chạm giới hạn như **cơ chế dừng bình thường**:

- Chi phí tạo nhiều khung trước khi lỗi có thể lớn.
- Dữ liệu đã bị thay đổi một phần trước khi ngoại lệ xảy ra.
- Một số cơ chế tràn tài nguyên có thể không hồi phục an toàn như một ngoại lệ thông thường.

Thay vì «gọi đến khi lỗi», nên kiểm tra **độ sâu được phép** theo hợp đồng và thiết kế cách xử lý không phụ thuộc vào stack runtime.

## 14. Ngăn xếp lời gọi và hệ điều hành: ba giới hạn khác nhau

Một chương trình dùng đệ quy liên quan ít nhất ba lớp giới hạn:

| Lớp | Nội dung | Ví dụ hệ quả |
| --- | --- | --- |
| **Thuật toán** | Có cơ sở và tiến triển hay không? | Không tiến triển → không kết thúc theo mô hình |
| **Runtime/ngôn ngữ** | Có giới hạn độ sâu, cách tạo khung và tối ưu lời gọi nào? | `RecursionError` hoặc cơ chế báo lỗi khác |
| **Hệ điều hành/tài nguyên** | Có bao nhiêu bộ nhớ, stack cho luồng, giới hạn tiến trình? | Tràn stack, hết bộ nhớ, dừng tiến trình |

Giới hạn stack ở hệ điều hành có thể khác nhau giữa **nền tảng, luồng và cấu hình**. Không thể suy ra một hằng số «an toàn cho mọi máy» từ một thử nghiệm cục bộ.

### 14.1. Chương trình có nhiều luồng

Các luồng thực thi có ngữ cảnh ngăn xếp của riêng chúng theo mô hình runtime/OS tương ứng. Trong ứng dụng có nhiều luồng, một thuật toán đệ quy sâu có thể tiêu thụ tài nguyên stack của luồng đang chạy. Chi phí này khác với bộ nhớ heap được chia sẻ ở cấp tiến trình.

### 14.2. Dữ liệu được cấp phát không nhất thiết nằm trên stack

Trong Python, tạo một list chứa một triệu phần tử không đồng nghĩa tạo một triệu khung lời gọi. Ngược lại, một chuỗi đệ quy sâu có thể gặp giới hạn ngay cả khi mỗi khung chỉ giữ vài biến tham chiếu.

**Số phần tử dữ liệu**, **kích thước đối tượng** và **độ sâu khung lời gọi** là các đại lượng cần phân tích riêng.

### 14.3. Nếu hệ thống yêu cầu độ trễ nghiêm ngặt

Một API có thể chấp nhận dữ liệu lồng nhau từ người dùng. Nếu thời gian xử lý tăng mạnh theo độ sâu và có nguy cơ phát sinh lỗi tài nguyên, cần cân nhắc:

- Giới hạn **số nút**, **độ sâu**, **kích thước yêu cầu**.
- Cách đi qua cấu trúc không dựa vào ngăn xếp runtime.
- Hủy tác vụ khi vượt giới hạn hợp đồng.
- Đặt timeout và giới hạn bộ nhớ tại các tầng thích hợp.

Đây là ví dụ trực tiếp về mối liên hệ giữa **lựa chọn thuật toán** và **tính ổn định của một dịch vụ mạng**.

## 15. Dữ liệu lồng nhau: đếm độ sâu bằng một ngăn xếp tường minh

Giả sử một cấu trúc JSON biểu diễn danh sách lồng trong danh sách. Ta muốn biết **độ sâu lồng list tối đa**, không tính các giá trị khác là một mức list.

Ví dụ:

```python
data = [1, [2, [3]], []]
# Các mức list lần lượt:
# list ngoài: mức 1
# list chứa 2: mức 2
# list chứa 3: mức 3
# Kết quả: 3
```

### 15.1. Phiên bản đệ quy

```python
def do_sau_list_de_quy(value: object) -> int:
    if not isinstance(value, list):
        return 0
    if not value:
        return 1
    return 1 + max(do_sau_list_de_quy(x) for x in value)


print(do_sau_list_de_quy([1, [2, [3]], []]))  # 3
print(do_sau_list_de_quy([]))                 # 1
print(do_sau_list_de_quy(42))                 # 0
```

Hàm này đúng cho cấu trúc list hữu hạn không có chu trình theo định nghĩa vừa nêu. Nếu một list **chứa chính nó** (có thể tạo trong Python dù không phải JSON hợp lệ), hàm sẽ không kết thúc bằng cơ sở tự nhiên.

### 15.2. Phiên bản lặp có kiểm soát độ sâu

```python
def do_sau_list_lap(value: object, max_depth: int = 1000) -> int:
    if type(max_depth) is not int or max_depth < 0:
        raise ValueError("max_depth phải là số nguyên không âm")

    if not isinstance(value, list):
        return 0

    max_seen = 0
    active_lists: set[int] = set()

    # Cách dưới duyệt cấu trúc list có thể chia sẻ; để kiểm tra
    # chu trình, dùng thêm sự kiện rời khỏi một nút.
    events: list[tuple[object, int, bool]] = [(value, 1, False)]
    while events:
        node, depth, leaving = events.pop()
        if not isinstance(node, list):
            continue

        node_id = id(node)
        if leaving:
            active_lists.remove(node_id)
            continue

        if node_id in active_lists:
            raise ValueError("Phát hiện list tham chiếu vòng")
        if depth > max_depth:
            raise ValueError("Dữ liệu lồng quá sâu")

        active_lists.add(node_id)
        max_seen = max(max_seen, depth)
        events.append((node, depth, True))
        for child in reversed(node):
            events.append((child, depth + 1, False))

    return max_seen


print(do_sau_list_lap([1, [2, [3]], []]))  # 3
print(do_sau_list_lap([]))                 # 1
print(do_sau_list_lap(42))                 # 0
```

Ở phiên bản lặp:

- Danh sách `events` đóng vai trò **ngăn xếp tường minh** cho các sự kiện đi vào/đi ra khỏi list.
- `active_lists` đánh dấu các list đang nằm trên đường đi hiện tại để phát hiện **chu trình tham chiếu**; một list có thể được chia sẻ ở hai nhánh mà không tạo chu trình, vì dấu được xóa khi rời nhánh.
- `max_depth` là **giới hạn hợp đồng ứng dụng**, không phải giới hạn đệ quy của Python.

**Lưu ý về phân tích bộ nhớ:** cả hai phiên bản vẫn phải giữ trạng thái duyệt; phiên bản lặp tránh tích lũy khung đệ quy Python nhưng không bảo đảm bộ nhớ hằng. Tùy bề rộng của cấu trúc, `events` có thể lớn.

### 15.3. Tại sao phải kiểm tra chu trình?

Một cấu trúc list Python có thể tự chứa chính nó:

```python
cyclic = []
cyclic.append(cyclic)

# do_sau_list_lap(cyclic) sẽ báo ValueError về chu trình.
# do_sau_list_de_quy(cyclic) không có cơ chế dừng phù hợp.
```

Đối tượng JSON thuần trong cú pháp văn bản không biểu diễn trực tiếp vòng tham chiếu, nhưng dữ liệu dựng trong bộ nhớ hoặc một đồ thị đối tượng từ ORM có thể chứa vòng. Khi chuyển từ **cây dữ liệu** sang **đồ thị tham chiếu**, cần cập nhật giả định và thuật toán duyệt.

## 16. Ngoại lệ, `finally` và quá trình tháo ngăn xếp

Lời gọi hàm không chỉ quay lại khi gặp `return`. Nếu một lời gọi con phát sinh ngoại lệ mà chưa được xử lý, ngoại lệ có thể **lan lên** các lời gọi cha; quá trình bỏ qua các khung được gọi là **stack unwinding**.

```python
def inner() -> None:
    raise ValueError("Dữ liệu không hợp lệ")


def outer() -> None:
    try:
        inner()
    finally:
        print("Dọn dẹp ở outer")


try:
    outer()
except ValueError as exc:
    print(type(exc).__name__)
```

Đường đi trong ví dụ:

1. `outer` gọi `inner`.
2. `inner` phát sinh `ValueError` và không bắt nó.
3. Điều khiển đi qua khối `finally` của `outer`, nên thao tác dọn dẹp được thực hiện.
4. Ngoại lệ tiếp tục lan ra và được `except ValueError` ở nơi gọi bên ngoài xử lý.

### 16.1. Dọn dẹp tài nguyên và đệ quy

Nếu mỗi mức đệ quy mở tệp, giữ khóa hoặc bắt đầu giao dịch, việc dựa vào quá trình trả về bình thường có thể làm **rò rỉ tài nguyên** khi ngoại lệ xảy ra. Nên dùng cơ chế quản lý tài nguyên rõ, ví dụ `with` cho những đối tượng hỗ trợ context manager:

```python
def doc_noi_dung(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.read()
```

Đây là ví dụ minh họa cách bảo đảm đóng tài nguyên ngay cả khi thao tác bên trong phát sinh ngoại lệ theo giao thức context manager. Trong hệ thống thực, còn phải kiểm soát lỗi I/O, quyền truy cập và đường dẫn từ nguồn không tin cậy.

### 16.2. Traceback giúp tìm chuỗi lời gọi

Khi ngoại lệ không được bắt, Python thường in một **traceback** liệt kê các khung liên quan. Với đệ quy sâu, traceback có thể chứa những khung lặp lại hoặc được công cụ trình bày rút gọn.

Đọc traceback theo câu hỏi:

- Hàm nào được gọi lặp lại?
- Đối số có thay đổi về phía cơ sở không?
- Lỗi xảy ra vì logic sai, vì chu trình hay vì độ sâu hợp lệ nhưng quá lớn?
- Có khung ở lớp API/cơ sở dữ liệu cần thêm validation hay không?

Không nên tự động kết luận `RecursionError` luôn do «quên `if n == 0`». Dữ liệu hợp lệ nhưng rất sâu cũng có thể gây lỗi.

## 17. Mô-đun và tổ chức chương trình dùng đệ quy

**Hàm** đóng gói một phép xử lý. **Mô-đun Python** là một đơn vị mã có thể được nhập (*import*) để tổ chức nhiều hàm, lớp và hằng số có liên quan.

Trong nền tảng học tập, có thể tách:

```text
progress_math.py       Hàm tính điểm và tỷ lệ tiến độ
tree_traversal.py      Hàm duyệt cây nội dung
repository.py          Hàm truy cập cơ sở dữ liệu
api.py                 Hàm phối hợp HTTP và nghiệp vụ
```

Danh sách này chỉ là **ví dụ cấu trúc**, không phải yêu cầu tạo các tệp đó trong bài học.

### 17.1. Hàm công khai và hàm đệ quy hỗ trợ

Một mẫu thiết kế phổ biến là cung cấp hàm **giao diện công khai** xác thực đầu vào, rồi gọi hàm đệ quy **nội bộ**:

```python
def tong_so_tu_0_den_n(n: int) -> int:
    """Tổng các số nguyên từ 0 đến n, n phải không âm."""
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    def tinh(k: int) -> int:
        if k == 0:
            return 0
        return k + tinh(k - 1)

    return tinh(n)
```

Ưu điểm:

- Nơi gọi chỉ biết **hợp đồng rõ**.
- Không cần lặp validation toàn bộ ở mỗi mức đệ quy.
- Hàm nội bộ không được gọi trực tiếp từ nơi ngoài bằng giao diện thông thường.

Nếu dữ liệu đầu vào cực lớn, việc chỉ kiểm tra `n≥0` vẫn chưa đủ; cần xem xét **giới hạn tài nguyên** hoặc chuyển sang công thức toán học hay vòng lặp.

### 17.2. Không thực thi ví dụ nặng ngay khi import mô-đun

Trong một tệp module, nếu muốn chạy thử thủ công:

```python
def main() -> None:
    print(giai_thua_lap(5))


if __name__ == "__main__":
    main()
```

Khối bảo vệ `if __name__ == "__main__":` giúp mã chạy thử không tự chạy chỉ vì module được nhập ở một nơi khác. Điều này đặc biệt quan trọng với tác vụ tốn tài nguyên, truy cập tệp, chạy network request hoặc thử đệ quy sâu.

### 17.3. Đệ quy qua các mô-đun và phụ thuộc vòng

Hai hàm ở hai mô-đun có thể gọi qua lại nhau, tạo **đệ quy gián tiếp**. Nhưng nếu hai mô-đun **nhập lẫn nhau ở cấp module**, có thể gặp **phụ thuộc import vòng** và lỗi khởi tạo một phần.

Đây là **hai vấn đề khác nhau**:

- **Đệ quy gián tiếp:** đường đi của **lời gọi lúc chạy**.
- **Import vòng:** quan hệ **nạp và khởi tạo mô-đun**.

Để thiết kế dễ kiểm thử, thường nên đặt logic chung ở một mô-đun phụ thuộc thấp hoặc truyền hàm/phụ thuộc qua tham số, thay vì để các mô-đun cấp cao gọi/import lẫn nhau không có ranh giới rõ.

## 18. Kiểm thử đệ quy: đúng kết quả, dừng và giới hạn

Đệ quy có thể sai ở ba lớp: **công thức**, **điều kiện dừng** và **tài nguyên thực thi**. Kiểm thử nên bao quát cả ba.

### 18.1. Bộ ca cho giai thừa

| Đầu vào | Kỳ vọng | Vì sao cần |
| --- | ---: | --- |
| `n=0` | 1 | Trường hợp cơ sở |
| `n=1` | 1 | Bước ngay sau cơ sở |
| `n=5` | 120 | Nhiều mức gọi và trả |
| `n=-1` | `ValueError` | Ngoài miền không âm |
| `n=2.5` | `ValueError` theo hàm ví dụ | Sai kiểu nguyên |
| `n=True` | `ValueError` theo hàm ví dụ | Python `bool` là lớp con của `int` nhưng hợp đồng từ chối |
| `n` rất lớn | Có thể cần bản lặp/giới hạn | Kiểm soát độ sâu và số lớn |

### 18.2. So sánh hai hiện thực

```python
def kiem_tra_giai_thua() -> None:
    for n in range(0, 12):
        assert giai_thua(n) == giai_thua_lap(n)

    for n, expected in [(0, 1), (1, 1), (4, 24), (5, 120)]:
        assert giai_thua_lap(n) == expected
```

Những ca này kiểm tra **tính nhất quán** và vài giá trị đã biết. Chúng **không chứng minh** hai hiện thực đúng cho mọi đầu vào, và không có lý do chạy `giai_thua` đệ quy với đối số quá lớn chỉ để «thử giới hạn».

### 18.3. Kiểm thử theo cấu trúc dữ liệu

Với duyệt cây/đồ thị, cần xét:

- **Cây một nút:** không có con.
- **Cây phân nhánh:** kiểm tra thứ tự duyệt và xử lý mỗi nút.
- **Cây suy biến rất sâu:** kiểm tra khả năng vận hành với dữ liệu thật.
- **Đồ thị có chu trình:** không lặp vô hạn.
- **Đồ thị có các nhánh hội tụ:** một đỉnh được tới từ nhiều đường nhưng chỉ xử lý theo quy tắc.
- **Đầu vào có giới hạn:** xác nhận phản hồi rõ khi vượt độ sâu/số nút cho phép.

### 18.4. Tính chất thay vì chỉ kết quả

Với DFS có `visited`, một số tính chất quan trọng:

1. Mọi đỉnh trả về đều **đạt được từ đỉnh xuất phát**.
2. Mỗi đỉnh trong `order` xuất hiện **không quá một lần**.
3. Nếu đồ thị hữu hạn và không đổi trong lúc duyệt, mọi đỉnh đạt được được liệt kê.

Với phép đếm độ sâu list, cần:

1. Giá trị không âm.
2. Với list rỗng, độ sâu bằng 1 theo quy ước bài học.
3. Bọc một giá trị list trong một list mới làm độ sâu tăng 1 nếu không vượt giới hạn.
4. Phát hiện chu trình hoặc từ chối cấu trúc ngoài hợp đồng.

Kết hợp **bất biến, tính chất và trường hợp biên** giúp kiểm tra vững hơn một số ví dụ hiển thị thành công.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| «Hàm tự gọi là sẽ dừng» | Có thể không có cơ sở hoặc không tiến triển | Cần cơ sở, đại lượng tiến triển và miền đầu vào rõ |
| «Có `if n == 0` là đủ» | Lời gọi có thể không bao giờ đạt 0 | Phải chứng minh các nhánh đi về cơ sở |
| «Tổng số lời gọi bằng độ sâu» | Cây nhiều nhánh có nhiều lời gọi nhưng ít khung đồng thời | Đếm riêng tổng lời gọi và đường sâu nhất |
| «Mọi dữ liệu của hàm đều sao chép lên stack» | Runtime có thể giữ tham chiếu tới đối tượng trên heap | Phân biệt khung thực thi với đối tượng |
| «Memoization loại bỏ RecursionError» | Cache giảm tính lặp, không nhất thiết giảm độ sâu | Cân nhắc bottom-up hoặc iteration |
| «Tail recursion trong Python dùng bộ nhớ hằng số» | Python không bảo đảm tối ưu lời gọi đuôi | Chuyển thành vòng lặp nếu cần |
| «Gặp RecursionError thì cứ tăng limit» | Có thể gây tràn stack hoặc che lỗi logic | Sửa thuật toán, kiểm soát đầu vào và tài nguyên |
| «Cây lớn luôn có độ sâu lớn» | Cây cân bằng có thể có `h=O(log N)` | Xét hình dạng và đường đi dài nhất |
| «Bỏ recursion là không cần stack» | DFS iterative vẫn có stack tường minh | Bộ nhớ được quản lý ở cấu trúc khác |
| «Đồ thị có chu trình là không duyệt được» | Có thể duyệt với tập `visited` | Kiểm soát trạng thái đã thăm |
| «Đánh dấu visited sau khi duyệt con cũng được» | Có thể quay lại nút chưa đánh dấu | Đánh dấu trước khi đi theo cạnh |
| «Một hàm gọi bản thân qua module khác không là đệ quy» | Đó là đệ quy gián tiếp | Xem đường gọi thực thi, không chỉ tên module |
| «Đúng toán học thì luôn chạy trên máy thật» | Máy hữu hạn có giới hạn stack, bộ nhớ và thời gian | Tách chứng minh thuật toán với giới hạn hiện thực |
| «Số dòng code quyết định độ phức tạp» | Một dòng gọi hàm con có thể làm rất nhiều việc | Phân tích toàn bộ lời gọi và thao tác |

## 20. Bài tập tự luyện có gợi ý

### Bài 1 — Lần vết ngăn xếp giai thừa

Với `giai_thua(4)`, hãy liệt kê **thứ tự tạo lời gọi**, **thứ tự trả kết quả** và **độ sâu đồng thời tối đa** nếu chỉ tính lời gọi của `giai_thua`.

**Đáp án:** tạo `giai_thua(4),giai_thua(3),giai_thua(2),giai_thua(1),giai_thua(0)`; độ sâu tối đa **5** khung hàm giai thừa. Trả từ `0!` lên `4!` với các giá trị **1,1,2,6,24**.

### Bài 2 — Phát hiện lời gọi không tiến triển

```python
def count_down(n):
    if n == 0:
        return 0
    return count_down(n) + 1
```

Vì sao hàm trên có thể gây `RecursionError` với `n=5`? Hãy sửa đúng cho miền `n≥0`.

**Gợi ý:** đối số không thay đổi; sửa `count_down(n - 1)`. Kết quả sau khi sửa bằng `n`, nhưng nên thêm validation cho đầu vào âm hoặc sai kiểu.

### Bài 3 — Số lời gọi và độ sâu Fibonacci

Với `fib_thuan(5)`, tại sao `fib_thuan(3)` có thể được tính nhiều lần? Độ sâu có bằng tổng số lời gọi không?

**Gợi ý:** `F(5)` cần `F(4)` và `F(3)`, còn `F(4)` cũng cần `F(3)`. Số lời gọi tạo thành cây phân nhánh; độ sâu lớn nhất chỉ tăng tuyến tính theo `n`.

### Bài 4 — Chứng minh kết thúc Euclid

Vì sao `ucln_de_quy(a,b)` dừng khi `a,b` nguyên không âm, không cùng 0? Hãy chọn một đại lượng giảm.

**Đáp án:** khi `b>0`, đối số thứ hai của lời gọi mới là `a mod b`, thỏa `0≤a mod b<b`. Vì số nguyên không âm không có chuỗi giảm nghiêm ngặt vô hạn, cuối cùng `b=0` và hàm trả.

### Bài 5 — Tail recursion

Định nghĩa `giai_thua_duoi(n,tich)` trong phần 8 có lời gọi ở vị trí đuôi không? Trong Python, điều đó có bảo đảm không tăng stack không?

**Đáp án:** có, vì lời gọi con được trả trực tiếp. Nhưng Python không bảo đảm tối ưu lời gọi đuôi; cần vòng lặp thực sự nếu muốn tránh độ sâu đệ quy.

### Bài 6 — Cây cân bằng và cây suy biến

Hai cây đều có `N=1023` nút. Cây A gần cân bằng, cây B là đường dài. So sánh độ sâu lời gọi của DFS đệ quy.

**Đáp án:** cây nhị phân hoàn hảo có 1023 nút có **10 mức** nút; cây đường dài có **1023 mức**. Tổng số nút được duyệt ở mỗi cây vẫn là 1023, nhưng yêu cầu bộ nhớ ngăn xếp rất khác nhau.

### Bài 7 — Lặp giữ thứ tự preorder

Một nút có ba con `B,C,D`, và DFS cần xử lý theo thứ tự `B`, `C`, `D`. Với stack LIFO, phải đẩy các con theo thứ tự nào?

**Đáp án:** đẩy `D` rồi `C` rồi `B` để `B` được lấy ra đầu tiên.

### Bài 8 — Chu trình đồ thị

Cho `A→B`, `B→C`, `C→A`. Hàm DFS đệ quy không có `visited` sẽ gặp vấn đề gì? Nếu dùng `visited` thì nên đánh dấu khi nào?

**Đáp án:** có thể gọi lặp vô hạn qua chu trình. Đánh dấu **ngay khi bắt đầu xử lý đỉnh**, trước khi gọi đệ quy các hàng xóm.

### Bài 9 — Dữ liệu list lồng nhau

Với `data=[[], [1,[2]], 3]`, độ sâu list lớn nhất theo quy ước phần 15 bằng bao nhiêu? List rỗng có độ sâu bao nhiêu?

**Đáp án:** list ngoài mức 1, `[1,[2]]` mức 2, `[2]` mức 3 nên độ sâu **3**. List rỗng vẫn tính là một mức list, độ sâu **1**.

### Bài 10 — Chọn cách xử lý đầu vào sâu

Một dịch vụ nhận dữ liệu cấu trúc nhiều cấp từ bên ngoài. Vì sao không nên chỉ tăng `sys.setrecursionlimit` để xử lý đầu vào sâu hơn?

**Gợi ý:** giới hạn runtime không phải dung lượng stack thực tế; tăng quá cao có nguy cơ lỗi tài nguyên hoặc dừng tiến trình. Cần giới hạn kích thước/độ sâu được phép, kiểm tra chu trình nếu có và dùng thuật toán lặp/stack tường minh khi phù hợp.

### Bài 11 — Phân tích bộ nhớ

Một thuật toán duyệt cây dùng hàm đệ quy, tại mỗi nút tạo list mới chứa toàn bộ kết quả con. Vì sao độ sâu `O(h)` không đủ để kết luận tổng bộ nhớ phụ chỉ là `O(h)`?

**Gợi ý:** mỗi khung có thể giữ các list kết quả có kích thước lớn; các list có thể tồn tại đồng thời và `extend` có chi phí sao chép. Cần tính cả dữ liệu tạo ra, không chỉ số khung.

### Bài 12 — Giao diện mô-đun

Hãy tách một hàm công khai xác thực đầu vào với một helper đệ quy thực hiện xử lý trên dữ liệu đã được xác thực. Vì sao tốt hơn việc để mọi lời gọi helper tự kiểm tra toàn bộ các điều kiện như ở đầu API?

**Gợi ý:** giao diện công khai chịu trách nhiệm hợp đồng và thông báo lỗi; helper có thể tập trung vào truy hồi. Tuy nhiên, helper vẫn cần giữ bất biến nội bộ và không được để lời gọi con tạo trạng thái vi phạm giả định.

## 21. Bảng kiểm khi chọn và hiện thực đệ quy

1. **Cấu trúc bài toán:** có bài toán con cùng dạng và nhỏ hơn hay không?
2. **Trường hợp cơ sở:** đã xác định đủ các trường hợp trả kết quả trực tiếp chưa?
3. **Tiến triển:** có đại lượng hạng giảm nghiêm ngặt trên mọi nhánh gọi tiếp không?
4. **Miền đầu vào:** có xử lý số âm, rỗng, dữ liệu sai kiểu hoặc dữ liệu rất sâu không?
5. **Tính đúng:** đã chứng minh cơ sở và bước quy nạp cho công thức kết hợp chưa?
6. **Lời gọi:** mỗi khung cần giữ tham số và trạng thái gì để hoàn tất khi con trả về?
7. **Thời gian:** tổng số lời gọi và công việc mỗi lời gọi được tính đúng chưa?
8. **Bộ nhớ:** đã tách ngăn xếp lời gọi, kết quả, bản sao dữ liệu và cache chưa?
9. **Độ sâu:** dữ liệu có thể tạo đường gọi dài bao nhiêu, cân bằng hay suy biến?
10. **Giới hạn runtime:** đã xem xét `RecursionError`, stack của luồng và môi trường chạy chưa?
11. **Tối ưu:** memoization có giúp giảm bài toán con lặp nhưng vẫn giữ độ sâu lớn không?
12. **Thay thế:** vòng lặp hay ngăn xếp tường minh có phù hợp và giữ đúng thứ tự xử lý không?
13. **Chu trình:** nếu dữ liệu là đồ thị, có quản lý nút đã thăm và trạng thái đang hoạt động không?
14. **Tác động phụ:** ngoại lệ, tài nguyên và dọn dẹp khi tháo stack có được xử lý rõ không?
15. **Mô-đun:** giao diện công khai, helper và mã chạy thử có được tách hợp lý không?
16. **Kiểm thử:** đã thử cơ sở, một bước, nhánh sâu, chu trình và các giới hạn tài nguyên chưa?

**Ghi nhớ:** **đệ quy** giải bài toán bằng những bài toán con cùng dạng; **trường hợp cơ sở** và **tiến triển** quyết định khả năng dừng, còn **quan hệ truy hồi đúng** quyết định kết quả. **Ngăn xếp lời gọi** giữ các lời gọi đang chờ, nên cần phân biệt **tổng số lời gọi** với **độ sâu lớn nhất** và **bộ nhớ đang dùng**. Trong Python, đệ quy sâu có thể gặp `RecursionError` ngay cả khi thuật toán đúng; tăng giới hạn không phải giải pháp mặc định. Khi độ sâu không được kiểm soát, hãy cân nhắc **vòng lặp, ngăn xếp tường minh, kiểm tra chu trình và giới hạn đầu vào**, đồng thời giữ giao diện hàm/mô-đun rõ ràng để chương trình có thể kiểm thử và vận hành đáng tin cậy.
