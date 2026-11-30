# Chứng minh bất biến vòng lặp và kiểm tra bằng ca thử

> **Chương:** Thực hành nền tảng  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Ngữ cảnh:** Luyện tư duy tính toán và logic để biến một thuật toán thành lập luận có thể kiểm tra. Các ví dụ sử dụng mảng, vòng lặp, tìm kiếm và sắp xếp, rồi kết nối với cấu trúc dữ liệu, độ phức tạp và hoạt động của chương trình thực tế.

## Mục tiêu học tập

Sau bài thực hành, bạn có thể:

1. Phân biệt **điều kiện trước**, **điều kiện sau**, **bất biến vòng lặp** và **điều kiện dừng**.
2. Viết chứng minh theo ba bước: **khởi tạo – duy trì – kết thúc**.
3. Dùng một **đại lượng giảm** để chứng minh vòng lặp thực sự dừng.
4. Phát hiện lỗi lệch một chỉ số, xử lý sai dữ liệu trống, bỏ sót phần tử và cập nhật biên sai.
5. Thiết kế ca thử cho đường đi thông thường, trường hợp biên, phần tử trùng nhau và đầu vào vi phạm điều kiện trước.
6. Dùng kiểm thử đối chiếu với lời giải đơn giản để tăng độ tin cậy, đồng thời hiểu vì sao kiểm thử không thay thế chứng minh.

**Sản phẩm cần thực hiện:** một bản đặc tả đầu vào/đầu ra, một bất biến có giải thích, chứng minh tính đúng đắn và dừng, cùng bảng ca thử đủ để phát hiện các lỗi điển hình.

## 1. Tại sao “chạy đúng vài lần” chưa phải là chứng minh?

Giả sử bạn viết vòng lặp tìm phần tử nhỏ nhất trong một dãy. Bạn thử các dãy `[4,2,7]` và `[5,1,3]`, chương trình đều trả kết quả đúng. Nhưng với `[2,2,1]`, `[]` hoặc dãy có nhiều phần tử trùng, nó có còn đáp ứng **đúng yêu cầu** không?

Một vài phép thử kiểm tra **những lần chạy cụ thể**. Chứng minh thuật toán lại nói về **mọi đầu vào thỏa các giả định đã nêu**. Hai việc hỗ trợ lẫn nhau:

- **Chứng minh** cho biết điều gì phải đúng ở mọi bước, dưới điều kiện nào.
- **Kiểm thử** tìm lỗi trong cách mã hóa, trong giả định, trong ca biên hoặc trong chính lập luận của người viết.

Trong khoa học máy tính, ta thường mô tả một hàm bằng một **hợp đồng**:

| Thành phần | Câu hỏi |
|---|---|
| Điều kiện trước (*precondition*) | Đầu vào phải thỏa những gì trước khi chạy? |
| Điều kiện sau (*postcondition*) | Nếu hàm trả kết quả bình thường, điều gì phải đúng? |
| Bất biến (*invariant*) | Trong suốt các vòng lặp, điều gì luôn được bảo toàn tại một vị trí xác định? |
| Đại lượng giảm (*loop variant / ranking function*) | Điều gì giảm theo mỗi vòng và không thể giảm mãi, giúp bảo đảm dừng? |

Ví dụ: với hàm tìm vị trí phần tử nhỏ nhất, ta có thể đặt điều kiện trước là “mảng không rỗng” và điều kiện sau là “trả về chỉ số đầu tiên có giá trị nhỏ nhất”. Nếu không nói rõ **đầu tiên**, hai đoạn mã cùng tìm đúng giá trị nhỏ nhất nhưng trả chỉ số khác nhau vẫn có thể đều bị coi là đúng.

### 1.1. Đúng một phần và đúng hoàn toàn

Phân biệt:

- **Tính đúng một phần (*partial correctness*):** nếu chương trình kết thúc, kết quả của nó thỏa điều kiện sau.
- **Tính dừng (*termination*):** chương trình kết thúc với mọi đầu vào thỏa điều kiện trước.
- **Tính đúng hoàn toàn (*total correctness*):** kết hợp tính đúng một phần và tính dừng.

Một vòng lặp chạy mãi có thể không bao giờ trả kết quả sai, nhưng vẫn không giải quyết bài toán. Vì vậy bài thực hành sẽ luôn kiểm tra cả **bất biến** lẫn **đại lượng giảm**.

### 1.2. Không phát biểu bất biến mơ hồ

Một câu như “các phần tử trước đó đã được xử lý đúng” chưa đủ rõ, vì chưa nói “đúng” nghĩa là gì. Bất biến nên mô tả chính xác:

- **Ở thời điểm nào?** Ví dụ: ngay trước mỗi lần kiểm tra điều kiện `while`.
- **Những biến nào liên quan?** Ví dụ: `i`, `total` và mảng `a`.
- **Phần dữ liệu nào đã xử lý?** Ví dụ: tiền tố `a[0:i]`, tức các chỉ số từ 0 đến `i-1`.
- **Quan hệ nào phải luôn đúng?** Ví dụ: `total = sum(a[0:i])`.

Một bất biến tốt đủ mạnh để suy ra điều kiện sau khi vòng lặp dừng, nhưng đủ chính xác để chứng minh được ở từng bước.

## 2. Khung chứng minh chuẩn cho một vòng lặp

Xét khuôn mẫu:

```text
thiết lập trạng thái ban đầu
while điều_kiện:
    thực hiện các cập nhật
trả kết quả
```

Đặt `I` là bất biến, `B` là điều kiện tiếp tục vòng lặp, `Q` là điều kiện sau. Chứng minh gồm:

1. **Khởi tạo:** từ điều kiện trước và trạng thái ban đầu, suy ra `I` đúng trước vòng đầu tiên.
2. **Duy trì:** giả sử `I` đúng tại đầu vòng và `B` đúng, chứng minh sau khi thực hiện thân vòng thì `I` vẫn đúng tại đầu vòng tiếp theo.
3. **Kết thúc:** khi vòng lặp thoát, `B` sai. Từ `I` và `¬B`, suy ra `Q`.

Có thể viết logic ngắn gọn:

\[
\text{Pre} \Rightarrow I,\qquad
\{I\land B\}\ \text{Body}\ \{I\},\qquad
I\land\neg B\Rightarrow Q.
\]

Để chứng minh dừng, tìm một đại lượng nguyên không âm `V` sao cho trong mọi vòng còn chạy:

\[
V\ge 0,\qquad V_{\text{sau}} < V_{\text{trước}}.
\]

Ta cũng phải bảo đảm mỗi bước trong thân vòng hoàn thành và không phát sinh lỗi ngoài hợp đồng. Với mảng, việc chứng minh chỉ số không vượt giới hạn thường là phần thiết yếu của lập luận.

**Sơ đồ tư duy:**

```mermaid
flowchart TD
    A[Định nghĩa đầu vào và kết quả] --> B[Viết điều kiện trước và sau]
    B --> C[Chọn bất biến tại đầu vòng lặp]
    C --> D[Chứng minh khởi tạo]
    D --> E[Chứng minh duy trì]
    E --> F[Chọn đại lượng giảm và chứng minh dừng]
    F --> G[Từ bất biến và điều kiện thoát suy ra kết quả]
    G --> H[Viết ca thử biên và đối chiếu]
```

## 3. Ví dụ A — Tính tổng mảng bằng vòng lặp

### 3.1. Đặc tả và cài đặt

**Đầu vào:** dãy `a` gồm `n ≥ 0` số nguyên.  
**Đầu ra:** tổng `a[0]+a[1]+\dots+a[n-1]`.  
**Trường hợp biên:** mảng rỗng có tổng bằng 0.

```python
def sum_array(a: list[int]) -> int:
    n = len(a)
    i = 0
    total = 0

    while i < n:
        total += a[i]
        i += 1

    return total
```

Đặc tả này dùng các số nguyên Python, nên phép cộng không bị tràn theo kiểu số nguyên 32-bit cố định. Khi chuyển sang ngôn ngữ dùng kiểu nguyên hữu hạn, cần chọn miền đầu vào và kiểu tích lũy phù hợp.

### 3.2. Tìm bất biến từ ý nghĩa của biến

Khi `i=0`, chưa có phần tử nào được cộng. Khi `i=2`, ta mong `total=a[0]+a[1]`. Tổng quát:

\[
I:\quad 0\le i\le n
\quad\land\quad
\text{total}=\sum_{j=0}^{i-1}a[j].
\]

Theo quy ước, tổng của tập chỉ số rỗng bằng 0. Bất biến phát biểu rằng **ngay trước mỗi lần kiểm tra điều kiện `while`**, `total` bằng tổng của chính xác `i` phần tử đầu tiên.

### 3.3. Chứng minh theo ba bước

**Khởi tạo:** `i=0`, `total=0`. Vế tổng có 0 phần tử nên bằng 0. Đồng thời `0≤i≤n` vì `n≥0`. Do đó `I` đúng.

**Duy trì:** giả sử `I` đúng tại đầu vòng và `i<n`. Thân vòng trước hết cộng `a[i]`, tạo:

\[
\text{total}_{\text{mới}}
=\sum_{j=0}^{i}a[j].
\]

Sau đó `i` tăng thành `i+1`. Tổng mới bằng tổng của đúng `i+1` phần tử đầu, nên `I` tiếp tục đúng. Vì `i<n` trước khi truy cập, `a[i]` là phần tử hợp lệ.

**Kết thúc:** vòng lặp thoát khi `i≥n`. Từ bất biến `i≤n` suy ra `i=n`. Khi ấy:

\[
\text{total}=\sum_{j=0}^{n-1}a[j],
\]

chính là điều kiện sau.

**Tính dừng:** đại lượng `V=n-i` là số nguyên không âm trong lúc vòng lặp chạy; mỗi lần lặp tăng `i` một đơn vị nên `V` giảm đúng một. Vòng lặp kết thúc sau `n` lượt.

### 3.4. Truy vết và ca thử

Với `a=[4,-1,2]`:

| Thời điểm ngay trước kiểm tra `while` | `i` | `total` | Tiền tố đã xử lý |
|---|---:|---:|---|
| Ban đầu | 0 | 0 | `[]` |
| Sau vòng 1 | 1 | 4 | `[4]` |
| Sau vòng 2 | 2 | 3 | `[4,-1]` |
| Sau vòng 3 | 3 | 5 | `[4,-1,2]` |

Ca thử cần có:

| Đầu vào | Kỳ vọng | Mục đích |
|---|---:|---|
| `[]` | 0 | Không truy cập phần tử khi không có dữ liệu |
| `[7]` | 7 | Vòng lặp chạy đúng một lần |
| `[4,-1,2]` | 5 | Cộng có số âm |
| `[0,0,0]` | 0 | Nhiều lần lặp nhưng tổng không đổi |
| `[-2,-3]` | -5 | Tổng có thể âm |

**Bài học:** việc xác định `i` là **số phần tử đã xử lý** tạo ra một bất biến tự nhiên, đồng thời làm rõ điều kiện dừng và chỉ số truy cập.

## 4. Ví dụ B — Tìm vị trí xuất hiện đầu tiên của giá trị nhỏ nhất

Ví dụ này thêm một ràng buộc dễ bị quên: khi có nhiều giá trị nhỏ nhất bằng nhau, phải trả về **chỉ số xuất hiện đầu tiên**.

### 4.1. Đặc tả

**Điều kiện trước:** mảng `a` có ít nhất một số nguyên.  
**Điều kiện sau:** hàm trả chỉ số `best` thỏa:

\[
0\le \text{best}<n,\quad
a[\text{best}]\le a[j]\ \forall j,
\]

và nếu có nhiều chỉ số đạt giá trị nhỏ nhất, `best` là chỉ số nhỏ nhất trong số đó.

Với mảng rỗng, ta chủ động báo `ValueError` thay vì trả một chỉ số không tồn tại.

```python
def first_min_index(a: list[int]) -> int:
    if not a:
        raise ValueError("Mảng phải có ít nhất một phần tử")

    n = len(a)
    best = 0
    i = 1

    while i < n:
        if a[i] < a[best]:
            best = i
        i += 1

    return best
```

Lệnh so sánh dùng `<` **nghiêm ngặt**, không dùng `<=`, để không thay thế chỉ số đầu tiên khi gặp một giá trị bằng nhau.

### 4.2. Chọn bất biến

Tại đầu mỗi vòng:

\[
I:\quad
1\le i\le n
\]

và `best` là **chỉ số đầu tiên có giá trị nhỏ nhất trong tiền tố** `a[0:i]`.

Có thể viết chính xác hơn:

\[
0\le\text{best}<i,
\quad a[\text{best}]\le a[j]\ \forall\,0\le j<i,
\]

cùng với yêu cầu không có chỉ số `j<best` nào thỏa `a[j]=a[best]`.

**Khởi tạo:** lúc `i=1`, tiền tố có duy nhất phần tử `a[0]`; `best=0` chắc chắn là chỉ số xuất hiện đầu tiên của giá trị nhỏ nhất.

**Duy trì:** giả sử `best` đúng cho `a[0:i]`. Khi xét `a[i]`:

- Nếu `a[i]<a[best]`, phần tử mới là giá trị nhỏ nhất mới, nên đặt `best=i`.
- Nếu `a[i]≥a[best]`, giá trị nhỏ nhất và chỉ số đầu tiên của nó không thay đổi, nên giữ `best`.

Sau khi tăng `i`, bất biến đúng cho tiền tố mới `a[0:i]`.

**Kết thúc:** khi `i=n`, tiền tố đã xử lý là toàn mảng; từ bất biến suy ra chỉ số trả về đúng theo đặc tả.

**Tính dừng:** `V=n-i` giảm một mỗi vòng. Thao tác truy cập `a[i]` hợp lệ vì điều kiện lặp là `i<n`, còn `a[best]` hợp lệ nhờ bất biến.

### 4.3. Một lỗi nhỏ làm đổi ý nghĩa đặc tả

Nếu dùng:

```python
if a[i] <= a[best]:
    best = i
```

thì với `a=[2,2,1,1]` hàm trả chỉ số `3`, trong khi đặc tả yêu cầu chỉ số `2`. Giá trị trả về vẫn là giá trị nhỏ nhất, nên **bài kiểm tra chỉ so sánh giá trị** có thể không phát hiện lỗi; cần kiểm tra **chỉ số**.

Các ca thử hữu ích:

| Mảng | Chỉ số kỳ vọng | Lý do |
|---|---:|---|
| `[5]` | 0 | Một phần tử |
| `[3,1,4]` | 1 | Nhỏ nhất ở giữa |
| `[1,2,3]` | 0 | Nhỏ nhất ở đầu |
| `[5,4,1]` | 2 | Nhỏ nhất ở cuối |
| `[2,2,1,1]` | 2 | Hai giá trị nhỏ nhất trùng nhau |
| `[-3,-3]` | 0 | Bảo toàn lần xuất hiện đầu |
| `[]` | `ValueError` | Vi phạm điều kiện trước |

## 5. Ví dụ C — Chứng minh vòng lặp khi sắp xếp chèn

Vòng lặp sắp xếp là bài tập khó hơn, vì trạng thái cần chứng minh không chỉ là một biến số: ta phải chỉ ra phần tử nào đã có thứ tự và các phần tử gốc có bị mất hay nhân đôi hay không.

### 5.1. Thuật toán sắp xếp chèn (*insertion sort*)

Ý tưởng: phần đầu dãy đã được sắp xếp; lấy phần tử tiếp theo làm `key`, đẩy các phần tử lớn hơn nó sang phải rồi chèn `key` vào vị trí phù hợp.

```python
def insertion_sort_in_place(a: list[int]) -> None:
    n = len(a)
    i = 1

    while i < n:
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = key
        i += 1
```

Hàm thay đổi chính mảng `a`, không tạo bản sao, và trả `None`. Mảng rỗng và mảng có một phần tử không đi vào vòng ngoài, đúng vì chúng vốn đã được sắp xếp.

### 5.2. Bất biến vòng ngoài

Ngay trước lần kiểm tra `while i<n`:

1. `1≤i≤n` khi `n≥1` (với `n=0` thì không có vòng lặp; xử lý riêng trường hợp rỗng).
2. Tiền tố `a[0:i]` **đã sắp xếp không giảm**.
3. Tiền tố `a[0:i]` chứa **đúng cùng các phần tử, kể cả số lần lặp**, với `i` phần tử đầu của mảng lúc ban đầu.
4. Các vị trí `a[i:n]` vẫn bằng các vị trí tương ứng trong mảng ban đầu.

Hai tính chất 2 và 3 là cần thiết. Chỉ biết “tiền tố đã có thứ tự” là chưa đủ: thuật toán sai có thể xóa một phần tử, nhân đôi phần tử khác mà tiền tố vẫn trông như đã sắp xếp.

**Khởi tạo:** với `n≥1`, `i=1`, tiền tố một phần tử luôn được sắp xếp, có đúng phần tử đầu tiên ban đầu, và hậu tố chưa động tới.

**Duy trì:** giả sử `a[0:i]` đã sắp xếp. Đặt `key=a[i]`. Vòng trong dịch lần lượt các phần tử lớn hơn `key` về bên phải, giữ lại `key` trong biến riêng. Khi vòng trong kết thúc, ta chèn `key` vào vị trí `j+1`:

- Mọi phần tử bên trái vị trí chèn không lớn hơn `key`.
- Mọi phần tử đã dịch sang phải đều lớn hơn `key` và vẫn giữ thứ tự trước đó.
- Mỗi phần tử trong `a[0:i+1]` xuất hiện đúng số lần như trước khi chèn; `key` được đưa lại vào mảng.
- Các vị trí `i+1` trở đi không bị thay đổi.

Vậy `a[0:i+1]` đã sắp xếp và có cùng đa tập phần tử với tiền tố ban đầu. Sau khi tăng `i`, bất biến vòng ngoài được duy trì.

**Kết thúc:** khi `i=n`, toàn mảng `a[0:n]` đã sắp xếp và chứa đúng các phần tử ban đầu. Đó là điều kiện sau.

**Tính dừng:** vòng ngoài có đại lượng `n-i` giảm một theo mỗi lượt. Vòng trong có `j+1` giảm một ở mỗi lượt vì `j-=1`. Điều kiện `j≥0` bảo đảm truy cập `a[j]` không vượt qua đầu mảng.

**Tính ổn định:** điều kiện dịch là `a[j]>key`, nên các phần tử bằng nhau không bị đổi thứ tự tương đối trong cách sắp xếp chèn này. Nếu đổi thành `>=`, thuộc tính ổn định có thể bị mất.

### 5.3. Truy vết ví dụ

Với `a=[4,2,2,3]`:

| Vòng ngoài | `key` | Tiền tố đã sắp xếp sau vòng | Cả mảng sau vòng |
|---|---:|---|---|
| `i=1` | 2 | `[2,4]` | `[2,4,2,3]` |
| `i=2` | 2 | `[2,2,4]` | `[2,2,4,3]` |
| `i=3` | 3 | `[2,2,3,4]` | `[2,2,3,4]` |

**Độ phức tạp:** thời gian tốt nhất `O(n)` khi dãy đã tăng không giảm; trường hợp xấu và trung bình là `O(n²)` phép so sánh/dịch. Bộ nhớ phụ của thuật toán thao tác tại chỗ là `O(1)`, chưa tính mảng đầu vào.

## 6. Ví dụ D — Bất biến hai biên trong tìm kiếm nhị phân

Một lỗi phổ biến ở tìm kiếm nhị phân là lựa chọn sai bất biến cho hai biên, nhất là khi mảng có phần tử trùng nhau hoặc không chứa giá trị cần tìm.

Ta xét bài toán cụ thể **`lower_bound(a, x)`**:

> Với mảng `a` đã sắp xếp không giảm, tìm chỉ số đầu tiên có `a[i]≥x`. Nếu không có chỉ số đó, trả `len(a)`.

Đây là bài toán tìm **vị trí đầu tiên thỏa điều kiện**, khác với bài toán chỉ cần tìm một vị trí có giá trị bằng `x`.

### 6.1. Cài đặt theo khoảng nửa mở

```python
def lower_bound(a: list[int], x: int) -> int:
    lo = 0
    hi = len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
```

**Điều kiện trước:** mảng `a` sắp xếp không giảm. Thuật toán không tự kiểm tra điều kiện này.

**Điều kiện sau:** trả `p` trong đoạn `[0,n]` sao cho mọi vị trí `j<p` đều có `a[j]<x` và mọi vị trí `j≥p` đều có `a[j]≥x`.

### 6.2. Chọn bất biến cho hai biên

Ở đầu mỗi vòng, duy trì đồng thời:

\[
0\le lo\le hi\le n,
\]

\[
\forall j<lo:\quad a[j]<x,
\]

\[
\forall j\ge hi\text{ với }j<n:\quad a[j]\ge x.
\]

Ý nghĩa: phía **trái `lo`** chắc chắn chưa đạt ngưỡng; từ **`hi` trở đi** chắc chắn đã đạt ngưỡng. Vị trí đáp án còn nằm trong khoảng `[lo,hi]`.

**Khởi tạo:** `lo=0`, `hi=n`. Hai vùng đã được xác định đều rỗng, nên các mệnh đề “mọi phần tử trong vùng” đúng hiển nhiên.

**Duy trì:** khi `lo<hi`, chỉ số `mid=lo+(hi-lo)//2` luôn nằm trong `[lo,hi)`, nên `a[mid]` có thể truy cập.

- Nếu `a[mid]<x`, vì mảng đã sắp xếp, mọi vị trí từ `lo` đến `mid` đều nhỏ hơn `x`. Có thể đặt `lo=mid+1` mà không bỏ qua đáp án.
- Nếu `a[mid]≥x`, mọi vị trí từ `mid` đến trước `hi` đều lớn hơn hoặc bằng `x`. Có thể đặt `hi=mid` mà không bỏ qua vị trí đầu tiên đạt ngưỡng.

Hai vùng đã xác nhận được mở rộng hoặc giữ nguyên tính chất, nên bất biến được bảo toàn.

**Kết thúc:** khi `lo=hi=p`, mọi vị trí nhỏ hơn `p` đều có giá trị nhỏ hơn `x`, còn mọi vị trí từ `p` trở đi có giá trị lớn hơn hoặc bằng `x`. Vì thế `p` chính là vị trí đầu tiên đạt ngưỡng, hoặc `n` nếu không tồn tại.

**Tính dừng:** đại lượng `V=hi-lo` là số nguyên không âm. Khi vòng chạy, `lo≤mid<hi`. Nếu chuyển `lo=mid+1` thì `lo` tăng; nếu chuyển `hi=mid` thì `hi` giảm. Trong cả hai nhánh, `V` giảm nghiêm ngặt.

### 6.3. Ca thử bắt buộc

| `a` | `x` | Kết quả | Điều kiểm tra |
|---|---:|---:|---|
| `[]` | 5 | 0 | Mảng rỗng |
| `[2]` | 2 | 0 | Bằng ngay phần tử đầu |
| `[2]` | 3 | 1 | Không có phần tử đạt ngưỡng |
| `[1,2,2,2,5]` | 2 | 1 | Trả chỉ số **đầu tiên** trong các phần tử trùng |
| `[1,2,2,2,5]` | 3 | 4 | Giá trị không xuất hiện nhưng có phần tử lớn hơn |
| `[1,2,2,2,5]` | 0 | 0 | Ngưỡng nhỏ hơn mọi phần tử |
| `[1,2,2,2,5]` | 9 | 5 | Ngưỡng lớn hơn mọi phần tử |

**Lỗi phản ví dụ:** nếu thay điều kiện `a[mid]<x` bằng `a[mid]≤x`, hàm sẽ dịch sang phải cả các giá trị bằng `x` và trả **vị trí đầu tiên lớn hơn `x`**. Với `a=[2,2,2]`, `x=2`, kết quả sai là 3 thay vì 0.

**Độ phức tạp:** `O(log(n+1))` phép so sánh và `O(1)` bộ nhớ phụ. Với ngôn ngữ dùng số nguyên cố định, viết `mid=lo+(hi-lo)//2` giúp tránh rủi ro tràn từ phép cộng `lo+hi`.

## 7. Chọn ca thử từ chính bất biến

Kiểm thử có giá trị cao khi mỗi ca gắn với một điều mà chứng minh dựa vào, hoặc một cách dễ làm sai mã. Có thể dùng bảng sau để thiết kế:

| Phần của chứng minh | Ca thử nên có | Lỗi hay phát hiện |
|---|---|---|
| Khởi tạo | Mảng rỗng, mảng một phần tử | Truy cập khi chưa có dữ liệu; chọn trạng thái ban đầu sai |
| Duy trì | Dữ liệu có số âm, bằng nhau, tăng/giảm | Cập nhật biến sai; xử lý thiếu nhánh |
| Kết thúc | Đáp án ở biên đầu/cuối hoặc không tồn tại | Lỗi `<`/`<=`, bỏ phần tử cuối |
| Điều kiện trước | Đầu vào không hợp lệ nếu API có quy tắc xử lý | Thiếu kiểm tra, kết quả không có ý nghĩa |
| Đại lượng giảm | Trường hợp hai biên cách nhau 1; dãy dài | Vòng lặp vô hạn, không thu hẹp khoảng |
| Dữ liệu không mất | Mảng có các phần tử trùng trong sắp xếp | Nhân đôi, mất phần tử, mất thứ tự ổn định |
| Khả năng mở rộng | `n` lớn trong giới hạn cho phép | Thuật toán chậm quá mức, tràn số hoặc quá RAM |

**Phản ví dụ nhỏ** thường rất mạnh: mảng `[]`, `[x]`, `[x,x]` hoặc `[x,y,x]` giúp cô lập lỗi nhanh hơn một mảng ngẫu nhiên dài hàng nghìn phần tử.

### 7.1. Kiểm tra bất biến trực tiếp khi chạy

Trong giai đoạn học hoặc gỡ lỗi, có thể biến bất biến thành phép `assert`:

```python
def sum_array_checked(a: list[int]) -> int:
    n = len(a)
    i = 0
    total = 0

    while i < n:
        assert 0 <= i <= n
        assert total == sum(a[:i])  # Kiểm tra bất biến

        total += a[i]
        i += 1

    assert i == n
    assert total == sum(a)
    return total
```

Đây là một **công cụ kiểm tra lần chạy**, không phải chứng minh. Một ca thử chỉ xét được đường chạy cụ thể. Ngoài ra, `sum(a[:i])` tạo/cộng lại tiền tố nên tăng chi phí; việc kiểm tra như thế phù hợp để gỡ lỗi chứ không phải cách đo hiệu năng của thuật toán gốc. Trong Python, câu lệnh `assert` cũng có thể bị bỏ qua khi chạy với chế độ tối ưu `-O`; không dùng nó như cơ chế kiểm tra dữ liệu bắt buộc của ứng dụng.

### 7.2. Kiểm thử đối chiếu lời giải đã biết

Với tìm kiếm nhị phân, một lời giải mốc dễ kiểm tra là duyệt tuyến tính từ trái sang phải:

```python
def linear_lower_bound(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value >= x:
            return i
    return len(a)
```

Dù tốn `O(n)`, hàm mốc dễ đối chiếu với bất biến. Ta có thể tạo mọi dãy ngắn trong một miền giá trị nhỏ, **sắp xếp trước khi đưa cho `lower_bound`** vì đó là điều kiện trước:

```python
from itertools import product

values = (-2, -1, 0, 1, 2)

for n in range(6):
    for sample in product(values, repeat=n):
        a = list(sample)

        # Kiểm tra tổng bằng thư viện chuẩn.
        assert sum_array(a) == sum(a)

        # Kiểm tra sắp xếp và bảo toàn dữ liệu.
        work = a.copy()
        insertion_sort_in_place(work)
        assert work == sorted(a)

        # Kiểm tra chỉ số đầu tiên của giá trị nhỏ nhất.
        if a:
            expected = min(range(n), key=lambda i: a[i])
            assert first_min_index(a) == expected
        else:
            try:
                first_min_index(a)
            except ValueError:
                pass
            else:
                raise AssertionError("Mảng rỗng phải báo ValueError")

        # Kiểm tra lower_bound chỉ trên mảng đã sắp xếp.
        ordered = sorted(a)
        for x in range(-3, 4):
            assert lower_bound(ordered, x) == linear_lower_bound(ordered, x)
```

Đây là **kiểm thử toàn bộ đầu vào trong miền nhỏ đã chọn**, không phải chứng minh với mọi số nguyên hoặc mọi độ dài. Nhưng nó rất hiệu quả để phát hiện lỗi lệch một chỉ số và xử lý phần tử trùng.

### 7.3. Các giới hạn của kiểm thử

- Kiểm thử không tự chứng minh được thuật toán đúng trên **mọi** đầu vào; nó chỉ cung cấp bằng chứng cho những đầu vào và môi trường đã chạy.
- Nếu cả hàm mốc và hàm tối ưu có cùng một giả định sai, kết quả đối chiếu vẫn có thể khớp. Cần viết đặc tả độc lập và kiểm tra các tính chất khác.
- Một đoạn mã thực thi có thể sai do tràn số, lỗi chỉ số, dữ liệu đầu vào thay đổi đồng thời hoặc chi tiết ngôn ngữ, dù phép biến đổi toán học trên giấy đúng.
- Ca thử về hiệu năng cần tách chi phí thuật toán khỏi chi phí đọc tệp, mạng, cấp phát bộ nhớ và thiết lập môi trường.

## 8. Thực hành tự làm

### Bài 1 — Đếm số phần tử dương

Viết hàm `count_positive(a)` trả số phần tử lớn hơn 0 trong mảng số nguyên, kể cả mảng rỗng.

Yêu cầu nộp:

1. Mã giả hoặc chương trình dùng một vòng `while`.
2. Bất biến ở đầu mỗi vòng, mô tả chính xác số phần tử đã xét và số phần tử dương đã đếm.
3. Ba bước chứng minh và một đại lượng giảm.
4. Ít nhất sáu ca thử, gồm `[]`, chỉ số âm, toàn số âm, toàn số 0, toàn số dương và dãy trộn.

**Gợi ý bất biến:** tại đầu vòng có `0≤i≤n` và `count` bằng số vị trí `j` trong `[0,i)` thỏa `a[j]>0`.

### Bài 2 — Kiểm tra chuỗi đối xứng bằng hai con trỏ

Một chuỗi được coi là đối xứng nếu đọc từ trái sang phải và phải sang trái cho cùng chuỗi ký tự. Trong bài này, **phân biệt chữ hoa/thường và giữ nguyên khoảng trắng**, không tự loại dấu hoặc chuẩn hóa văn bản.

Viết hàm `is_palindrome(s)` với hai biến `left=0` và `right=len(s)-1`. Trong khi `left<right`, so sánh hai ký tự ở hai biên. Nếu khác nhau, trả `False`; nếu bằng, tiến hai biên vào giữa. Nếu vòng lặp kết thúc, trả `True`.

Chứng minh bất biến:

> Tại đầu mỗi vòng còn chạy, tất cả cặp ký tự đối xứng nằm ngoài đoạn `[left,right]` đã được kiểm tra và bằng nhau.

Hãy xác định một đại lượng giảm, kiểm tra các chuỗi `""`, `"a"`, `"aa"`, `"aba"`, `"abba"`, `"abca"`, `"Aa"` và giải thích tại sao trả `False` sớm vẫn đúng.

### Bài 3 — Tự sửa một tìm kiếm nhị phân sai

Đoạn code sau được quảng cáo là tìm vị trí đầu tiên `≥x` trong mảng đã sắp xếp:

```python
def broken_lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid

    return lo
```

Hãy:

1. Cho ít nhất **hai phản ví dụ** và kết quả sai thực tế.
2. Sửa đúng **một phép so sánh**.
3. Viết bất biến của hai vùng chắc chắn loại trừ được.
4. Chứng minh đại lượng `hi-lo` giảm và không có truy cập vượt giới hạn.
5. Viết ca thử có nhiều phần tử bằng `x` và ca `x` không có trong mảng.

### Bài 4 — Kiểm tra tính bảo toàn phần tử của thuật toán sắp xếp

Giả sử một bạn chỉ viết bất biến “`a[0:i]` đã sắp xếp”. Hãy đưa ra một cách cập nhật sai làm tiền tố vẫn có thứ tự nhưng **thay đổi số lần xuất hiện của các giá trị**. Sau đó bổ sung điều kiện “giữ nguyên đa tập phần tử” và giải thích tại sao bất biến mới loại trừ cập nhật sai.

Tự hỏi thêm: Nếu dùng `a[j] >= key` để dịch phần tử trong insertion sort, kết quả theo thứ tự giá trị có còn đúng không? Tính ổn định thay đổi ra sao? Làm thế nào kiểm thử điều đó nếu các phần tử có cùng khóa nhưng mang thông tin phụ khác nhau?

### Thang tự đánh giá

| Tiêu chí | Hoàn thành khi |
|---|---|
| Hợp đồng | Có điều kiện trước, điều kiện sau và quy tắc với đầu vào biên |
| Bất biến | Phát biểu chính xác tại **một vị trí** của vòng lặp, có phạm vi chỉ số rõ |
| Khởi tạo | Kiểm tra đúng trạng thái trước vòng đầu |
| Duy trì | Phân tích đủ các nhánh cập nhật và truy cập hợp lệ |
| Kết thúc | Từ bất biến và điều kiện thoát suy ra kết quả |
| Dừng | Nêu đại lượng nguyên không âm giảm nghiêm ngặt |
| Kiểm thử | Có ca thông thường, rỗng, một phần tử, trùng và phản ví dụ |
| Đánh đổi | Nêu được thời gian, bộ nhớ và giới hạn của kiểm tra khi chạy |

## 9. Liên hệ với hệ điều hành, mạng và cơ sở dữ liệu

Bất biến vòng lặp không chỉ xuất hiện trong bài thuật toán.

**Đọc tệp hoặc dữ liệu từ mạng:** khi chương trình đọc một thông điệp có độ dài `L` theo từng khối, một bất biến hữu ích là `0≤received≤L` và `buffer` chứa đúng `received` byte đầu của thông điệp. Mỗi lần đọc phải kiểm tra số byte thực sự nhận được, xử lý trường hợp đọc 0 byte hoặc lỗi kết nối, và bảo đảm tiến triển. Không được giả định một lần gọi đọc luôn nhận đủ `L` byte.

**Phân trang dữ liệu:** khi lần lượt lấy các trang kết quả từ API hoặc cơ sở dữ liệu, bất biến có thể là “`output` chứa đúng các bản ghi của những trang đã xác nhận, không trùng do xử lý lại”. Nếu dữ liệu thay đổi trong khi phân trang, chỉ số `offset` đơn thuần có thể bỏ sót hoặc lặp bản ghi; đặc tả phải nói rõ thứ tự và tính nhất quán cần bảo đảm.

**Cập nhật dữ liệu trong giao dịch:** trước và sau mỗi giao dịch, các ràng buộc dữ liệu cần đúng. Ví dụ, chuyển tiền trong mô hình đơn giản phải giữ tổng số dư không đổi nếu không có phí và không có tạo/hủy tiền. Tính đúng của một vòng lặp tính toán **không tự bảo đảm** tính đúng khi có cập nhật đồng thời; cần thêm cơ chế giao dịch và điều kiện nhất quán.

**Kiểm thử và hiệu năng:** kiểm tra bất biến bằng `assert` có thể tiêu tốn thời gian và bộ nhớ. Trong một chương trình được tối ưu, ta thường dùng chứng minh để chọn cấu trúc đúng, dùng kiểm thử để phát hiện lỗi triển khai và chỉ giữ các kiểm tra tại thời điểm chạy khi chúng có ích cho tính an toàn của hệ thống.

## 10. Những sai lầm nên tránh

- **Nói “mọi thứ đã xử lý đúng” mà không định nghĩa đúng là gì.** Không thể chứng minh hoặc viết kiểm thử từ câu mơ hồ.
- **Chứng minh bất biến nhưng quên điều kiện trước.** Tìm kiếm nhị phân không đúng với mảng chưa sắp xếp; tìm cực tiểu cần quy tắc cho mảng rỗng.
- **Chọn bất biến quá yếu.** “Tiền tố có thứ tự” không đủ để khẳng định sắp xếp đúng nếu phần tử có thể bị mất.
- **Chọn sai thời điểm phát biểu.** Bất biến tại đầu vòng khác với nhận xét về trạng thái giữa hai câu lệnh cập nhật.
- **Quên chứng minh dừng.** Vòng lặp có thể giữ một tính chất nhưng không tiến tới kết quả.
- **Chỉ thử dữ liệu ngẫu nhiên.** Dữ liệu rỗng, một phần tử, phần tử trùng và đáp án ở biên thường phát hiện lỗi dễ hơn.
- **Lấy kết quả thử nghiệm làm chứng minh.** Một triệu đầu vào đúng vẫn chưa loại trừ một đầu vào chưa thử bị sai.
- **Bỏ qua ngữ nghĩa kiểu số.** Tổng toán học có thể vượt kiểu số của chương trình; cần ghi rõ miền dữ liệu và cách biểu diễn.

## Kết luận thực hành

Bất biến vòng lặp trả lời câu hỏi: **“Sau mỗi bước, ta đã biết chắc điều gì?”**. Chứng minh **khởi tạo – duy trì – kết thúc** giải thích vì sao trạng thái cuối thỏa yêu cầu; **đại lượng giảm** giải thích vì sao vòng lặp đi tới trạng thái đó. Ca thử được thiết kế từ các mệnh đề trong chứng minh giúp phát hiện sai sót khi cài đặt, đặc biệt ở biên, dữ liệu trùng và phép so sánh.

Đây là một kỹ năng nền tảng của khoa học máy tính: dùng logic để giữ thuật toán đúng, dùng cấu trúc dữ liệu và phân tích độ phức tạp để làm nó hiệu quả, rồi dùng kiểm thử để kiểm tra chương trình cụ thể trong điều kiện thực tế.
