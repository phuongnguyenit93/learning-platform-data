# Giảm kích thước bài toán và tiến dần đến trường hợp cơ sở

Một danh sách có một triệu phần tử có thể khiến bài toán “tìm một giá trị” trông rất lớn. Nhưng nếu sau mỗi lần so sánh, ta bỏ được khoảng một nửa danh sách, vấn đề nhanh chóng trở nên nhỏ: từ 1.000.000 xuống khoảng 500.000, 250.000, 125.000, rồi tiếp tục cho đến khi không còn phần tử nào cần xét. Ngược lại, khi sắp xếp một danh sách, ta có thể xử lý trước 1 phần tử, sau đó 2, 3, … cho đến khi cả danh sách được sắp xếp.

Hai cách làm có điểm chung: **biến bài toán thành một bài toán nhỏ hơn, có liên hệ rõ ràng với bài toán ban đầu**, rồi lặp lại quy tắc đó cho đến khi đạt một trường hợp đủ đơn giản để giải trực tiếp. Đây là ý tưởng của **giảm kích thước bài toán (decrease and conquer)** và **tiến dần đến trường hợp cơ sở (base case)**.

Trong chương *Thiết kế thuật toán* của nền tảng khoa học máy tính, phương pháp này kết nối tư duy tính toán với chứng minh tính đúng, cấu trúc dữ liệu, phân tích độ phức tạp và khả năng chương trình hoạt động trong môi trường thật. Bài học sẽ xem xét cả cách viết đệ quy lẫn vòng lặp, bởi **giảm kích thước là một chiến lược giải bài toán, không phải tên gọi khác của đệ quy**.

## 1. Từ bài toán lớn đến bài toán nhỏ

Giả sử ta cần giải bài toán trên đầu vào có **kích thước** \(n\), chẳng hạn độ dài mảng, số đỉnh đồ thị hoặc số chữ số của một số nguyên. Một thiết kế giảm kích thước thường gồm bốn phần:

1. **Xác định trường hợp cơ sở:** khi nào bài toán đủ nhỏ để trả kết quả ngay mà không cần giảm nữa?
2. **Đặt quy tắc giảm:** từ đầu vào hiện tại, làm thế nào tạo ra bài toán có kích thước nhỏ hơn?
3. **Giữ tính tương đương cần thiết:** vì sao lời giải của bài toán nhỏ hơn đủ để suy ra lời giải của bài toán ban đầu?
4. **Chứng minh có tiến triển:** sau hữu hạn bước, liệu quá trình có chắc chắn chạm trường hợp cơ sở không?

Ví dụ, tính tổng các phần tử của mảng \(a\) bằng cách giải bài toán trên tiền tố:

\[
S(n)=
\begin{cases}
0, & n=0,\\
S(n-1)+a[n-1], & n>0.
\end{cases}
\]

Ta không phải giải đồng thời nhiều bài toán độc lập: chỉ cần **một** bài toán tổng của \(n-1\) phần tử, rồi cộng thêm phần tử cuối để có tổng của \(n\) phần tử.

**Lưu ý về kích thước:** \(n\) ở đây là **số phần tử**, không phải tổng độ lớn của các giá trị. Nếu một phần tử có giá trị bằng một tỷ, nó vẫn chỉ là một phần tử. Chọn thước đo kích thước sai có thể khiến ta mô tả hoặc chứng minh thuật toán sai.

### Sơ đồ tư duy

```mermaid
flowchart TD
    A["Bài toán P có kích thước n"] --> B{"Đã ở trường hợp cơ sở?"}
    B -- "Có" --> C["Giải trực tiếp và trả kết quả"]
    B -- "Không" --> D["Rút về một bài toán nhỏ hơn P'"]
    D --> E["Giải P' theo cùng nguyên tắc"]
    E --> F["Kết hợp kết quả nhỏ với phần đã xử lý"]
    F --> G["Trả kết quả của P"]
    E -. "Tiếp tục tới cơ sở" .-> B
```

Sơ đồ cho thấy hai phần khác nhau: **đi xuống** bằng cách giảm bài toán và **đi lên** bằng cách khôi phục hoặc kết hợp kết quả. Không phải thuật toán nào cũng cần kết hợp phức tạp; tìm kiếm nhị phân thường chỉ cần chuyển tiếp vị trí tìm thấy từ bài toán nhỏ hơn.

## 2. Trường hợp cơ sở là gì?

**Trường hợp cơ sở (base case)** là những đầu vào mà lời giải có thể được xác định trực tiếp, không cần gọi lại cùng chiến lược trên đầu vào nhỏ hơn.

| Bài toán | Trường hợp cơ sở | Kết quả trực tiếp |
| --- | --- | --- |
| Tổng \(n\) phần tử đầu | \(n=0\) | \(0\) |
| Giai thừa \(n!\), với \(n\ge0\) | \(n=0\) | \(1\) |
| Tìm phần tử trong một khoảng chỉ số | Khoảng tìm kiếm rỗng | Không tìm thấy |
| Tìm ước chung lớn nhất bằng Euclid | Số thứ hai bằng \(0\) | Trả về số thứ nhất không âm |
| Sắp xếp một tiền tố bằng chèn | Tiền tố có \(0\) hoặc \(1\) phần tử | Đã có thứ tự |

Trường hợp cơ sở phải thỏa **hậu điều kiện của bài toán**, không chỉ “đủ nhỏ để không chạy nữa”. Nếu hàm tính tổng trả \(1\) khi mảng rỗng, thuật toán có thể kết thúc nhưng kết quả sai.

Một bài toán có thể cần **nhiều trường hợp cơ sở**. Ví dụ, tìm kiếm trong khoảng rỗng trả thất bại, còn gặp ngay phần tử cần tìm trả thành công; cả hai đều chấm dứt nhánh xử lý.

### Điều kiện cơ sở phải đạt được

Ví dụ sai:

```python
def bad_sum(n: int) -> int:
    if n == 0:
        return 0
    return n + bad_sum(n - 1)
```

Với \(n=3\), hàm dần tiến đến \(0\) và kết thúc. Nhưng nếu gọi bằng \(n=-1\), lời gọi tiếp theo là \(-2,-3,\ldots\), ngày càng xa \(0\). Hàm không có điều kiện bảo đảm kết thúc với đầu vào âm.

Ta phải **giới hạn miền đầu vào** ở \(n\ge0\), hoặc bổ sung cách xử lý \(n<0\). Đối với chương trình thực tế, xác thực đầu vào là một phần không thể tách rời khỏi lập luận về tính kết thúc.

## 3. Ba dạng giảm kích thước quan trọng

Không phải phương pháp giảm nào cũng giảm cùng một lượng. Ba dạng điển hình:

| Dạng chiến lược | Quy mô bài toán sau bước giảm | Ví dụ | Trực giác về số mức |
| --- | --- | --- | --- |
| **Giảm một lượng cố định** | \(n-c\), thường \(n-1\) | Tính tổng tiền tố, chèn phần tử vào dãy đã sắp | Khoảng \(n/c\) mức |
| **Giảm theo tỷ lệ** | Xấp xỉ \(n/c\), \(c>1\) | Tìm kiếm nhị phân bỏ khoảng nửa không thể chứa mục tiêu | Khoảng \(\log_c n\) mức |
| **Giảm một lượng thay đổi** | \(g(n)<n\), phụ thuộc dữ liệu | Thuật toán Euclid, một số bước loại bỏ phần tử trong cấu trúc | Phụ thuộc quy tắc giảm |

Đây là **mô tả kích thước**, chưa phải độ phức tạp thời gian. Nếu mỗi bước giảm còn cần quét một mảng \(O(n)\), toàn bộ chi phí khác với trường hợp mỗi bước chỉ so sánh \(O(1)\).

### Giảm \(n\) đi một

Đối với tính giai thừa:

\[
n!=
\begin{cases}
1, & n=0,\\
n\cdot(n-1)!, & n>0.
\end{cases}
\]

Mỗi bước chỉ còn bài toán giai thừa của số nhỏ hơn 1.

### Giảm \(n\) xuống khoảng một nửa

Trong một **mảng đã sắp xếp**, so sánh với phần tử giữa cho phép bỏ một phần lớn các vị trí không thể chứa mục tiêu. Nếu khoảng đang xét có \(n\) phần tử, khoảng tiếp theo thường có không quá \(\lfloor n/2\rfloor\) phần tử.

### Giảm không đều

Với thuật toán Euclid:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\quad b>0.
\]

Đại lượng thứ hai giảm từ \(b\) xuống \(a\bmod b\), có thể giảm ít hoặc nhiều tùy giá trị đầu vào, nhưng luôn thuộc khoảng \(0\le a\bmod b<b\).

## 4. Đệ quy và lặp: hai cách thể hiện cùng ý tưởng

**Đệ quy (recursion)** là khi hàm giải bài toán bằng cách gọi chính nó với đầu vào nhỏ hơn. **Lặp (iteration)** là khi trạng thái bài toán được cập nhật qua các vòng lặp, chẳng hạn bằng `for` hoặc `while`.

Không nên đồng nhất:

- **Chiến lược giảm kích thước:** *vì sao* ta được phép chuyển sang bài toán nhỏ hơn và vẫn giải đúng?
- **Đệ quy:** *cách tổ chức lời gọi* để thực hiện chiến lược.
- **Vòng lặp:** *cách tổ chức thay đổi trạng thái* để thực hiện chiến lược.

Ví dụ tính giai thừa với \(n\ge0\):

```python
def factorial_recursive(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n == 0:
        return 1
    return n * factorial_recursive(n - 1)


def factorial_iterative(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    result = 1
    for k in range(2, n + 1):
        result *= k
    return result


print(factorial_recursive(5))  # 120
print(factorial_iterative(5))  # 120
```

Về mặt giá trị toán học, cả hai đều tính:

\[
5!=5\cdot4\cdot3\cdot2\cdot1=120.
\]

Nhưng cơ chế bộ nhớ khác nhau:

- Bản đệ quy cần lưu các lời gọi đang chờ kết quả; độ sâu lời gọi là \(O(n)\).
- Bản lặp giữ một số ít biến điều khiển; bộ nhớ phụ cho các biến này là \(O(1)\), **chưa tính số bit cần để lưu giá trị \(n!\)**.

Trong Python, số nguyên có độ chính xác tùy ý, nhưng độ sâu đệ quy bị giới hạn trong thực tế. Hàm đệ quy này có thể gây `RecursionError` với \(n\) đủ lớn dù công thức toán học đúng. Python không bảo đảm tối ưu đệ quy đuôi; ở những bài toán lặp đơn giản, phiên bản vòng lặp thường phù hợp hơn.

## 5. Quy trình thiết kế một lời giải giảm kích thước

Một cách thực hành có thể lặp lại:

1. **Phát biểu kết quả cần tính:** đầu ra là giá trị, vị trí, cấu trúc hay trạng thái nào?
2. **Chọn thước đo tiến triển:** \(n\) là độ dài danh sách, độ rộng khoảng, số đỉnh chưa xử lý hay một đại lượng khác?
3. **Xác định trường hợp cơ sở:** khi đại lượng đạt mức nào thì trả lời được ngay?
4. **Xây dựng phép giảm:** từ \(P(n)\) tạo một bài toán nhỏ hơn \(P(n')\) với \(n'<n\) hoặc một thước đo khác giảm thật sự.
5. **Chứng minh liên hệ:** làm thế nào suy ra kết quả \(P(n)\) từ kết quả \(P(n')\)?
6. **Kiểm tra tính kết thúc:** phép giảm có thể tạo vòng hoặc không thay đổi dữ liệu trong trường hợp biên không?
7. **Phân tích chi phí:** một bước giảm tốn bao nhiêu và có bao nhiêu bước?
8. **Thử phản ví dụ nhỏ:** mảng rỗng, một phần tử, giá trị trùng, dữ liệu ngoài tiền điều kiện và kích thước lớn.

Với cách tổ chức đệ quy, khuôn mẫu khái niệm là:

```text
solve(problem):
    if is_base_case(problem):
        return direct_answer(problem)

    smaller, saved_context = reduce(problem)
    answer_for_smaller = solve(smaller)
    return reconstruct(saved_context, answer_for_smaller)
```

Không phải lúc nào cũng có bước `reconstruct` rõ ràng. Trong tìm kiếm nhị phân, khi đã bỏ nửa khoảng không phù hợp, ta đơn giản tiếp tục tìm trong nửa còn lại. Với bài toán thêm phần tử vào dãy đã sắp, ta cần công đoạn **chèn phần tử mới vào lời giải cho tiền tố nhỏ hơn**.

### Bốn câu hỏi cốt lõi

Khi gặp một lời giải đệ quy hoặc vòng lặp, hãy hỏi: **Bài toán nào nhỏ đi? Vì sao không mất lời giải? Khi nào dừng? Làm sao khôi phục kết quả?** Nếu một câu chưa rõ, thuật toán còn thiếu phần đặc tả hoặc lập luận quan trọng.

## 6. Ví dụ giảm một phần tử: tính tổng tiền tố

Cho mảng số nguyên \(a=[4,7,-2,5]\). Định nghĩa \(S(k)\) là tổng \(k\) phần tử đầu:

\[
S(0)=0,\qquad S(k)=S(k-1)+a[k-1]\quad(k>0).
\]

Bằng cách giảm dần:

\[
\begin{aligned}
S(4)&=S(3)+5\\
    &=(S(2)-2)+5\\
    &=((S(1)+7)-2)+5\\
    &=(((S(0)+4)+7)-2)+5\\
    &=14.
\end{aligned}
\]

Các phép cộng và trừ ở đây phản ánh giá trị cụ thể của mảng. **Số phần tử được xử lý giảm đi một ở mỗi bước**, còn trạng thái tổng được xây dựng từ trường hợp cơ sở.

### Cài đặt đệ quy với chỉ số tiền tố

```python
def prefix_sum(a: list[int], k: int) -> int:
    if not 0 <= k <= len(a):
        raise ValueError("k phải thuộc [0, len(a)]")
    if k == 0:
        return 0
    return prefix_sum(a, k - 1) + a[k - 1]


print(prefix_sum([4, 7, -2, 5], 4))  # 14
print(prefix_sum([], 0))             # 0
```

**Tiền điều kiện:** mảng chứa các số nguyên và \(0\le k\le len(a)\). **Hậu điều kiện:** trả về \(\sum_{i=0}^{k-1}a[i]\) và không sửa mảng.

**Chứng minh quy nạp theo \(k\):** với \(k=0\), hàm trả 0 đúng. Giả sử hàm đúng với \(k-1\). Với \(k>0\), hàm lấy tổng đúng của \(k-1\) phần tử rồi cộng \(a[k-1]\), nên trả tổng đúng của \(k\) phần tử.

**Tính kết thúc:** mỗi lời gọi giảm \(k\) đúng 1 và không có giá trị \(k<0\) trong những lời gọi hợp lệ; cuối cùng đạt \(k=0\).

**Độ phức tạp:** với mô hình phép cộng chi phí hằng số, \(T(k)=T(k-1)+O(1)=O(k)\). Độ sâu ngăn xếp đệ quy \(O(k)\). Có thể thay bằng `for` cộng dồn để dùng \(O(1)\) biến phụ.

## 7. Ví dụ giảm một nửa: tìm kiếm nhị phân

Cho mảng \(a\) **được sắp xếp không giảm** và một giá trị `target`. Hãy trả về một vị trí chứa `target`, hoặc \(-1\) nếu không có.

Nếu ta so sánh `target` với phần tử giữa tại vị trí `mid`:

- Nếu bằng nhau, ta đã có kết quả.
- Nếu `target < a[mid]`, phần tử cần tìm không thể nằm từ `mid` trở về phía phải trong khoảng đang xét.
- Nếu `target > a[mid]`, phần tử cần tìm không thể nằm từ đầu khoảng đến `mid`.

Việc loại bỏ được nửa khoảng chỉ đúng vì **mảng đã sắp xếp**. Nếu chưa sắp, không có cơ sở để loại nửa không được kiểm tra.

### Dùng khoảng nửa mở \([left,right)\)

```python
def binary_search(a: list[int], target: int) -> int:
    """a phải sắp không giảm; trả một vị trí hợp lệ hoặc -1."""
    left, right = 0, len(a)

    while left < right:
        mid = left + (right - left) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            left = mid + 1
        else:
            right = mid

    return -1


print(binary_search([2, 4, 4, 7, 9, 12, 15], 9))  # 4
print(binary_search([2, 4, 4, 7, 9, 12, 15], 5))  # -1
print(binary_search([], 10))                       # -1
```

Hàm **không cam kết trả vị trí đầu tiên** nếu có phần tử trùng. Ví dụ với `[2,4,4,7]` và `target=4`, vị trí 1 hoặc 2 đều hợp lệ theo hợp đồng hiện tại.

### Truy vết trên một ví dụ

Tìm số `9` trong `[2,4,4,7,9,12,15]`:

| Lượt | Khoảng \([left,right)\) | `mid` | `a[mid]` | Quyết định |
| ---: | --- | ---: | ---: | --- |
| 1 | \([0,7)\) | 3 | 7 | \(7<9\), bỏ \([0,4)\); đặt `left=4` |
| 2 | \([4,7)\) | 5 | 12 | \(12>9\), đặt `right=5` |
| 3 | \([4,5)\) | 4 | 9 | Tìm thấy, trả 4 |

Thay vì duyệt tuần tự từ 0 đến 6, thuật toán liên tục thu hẹp khoảng có khả năng chứa kết quả.

### Bất biến và chứng minh tính đúng

Ở đầu mỗi lượt, ta duy trì:

1. \(0\le left\le right\le n\).
2. Mọi vị trí **nằm ngoài** \([left,right)\) không chứa `target`.

**Khởi tạo:** \([left,right)=[0,n)\) chứa toàn bộ mảng; phần nằm ngoài rỗng.

**Duy trì:** giả sử `a[mid] < target`. Do mảng không giảm, mọi phần tử trước và tại `mid` trong khoảng đều không thể bằng `target`. Bỏ chúng bằng `left=mid+1` là hợp lệ. Lập luận đối xứng đúng khi `a[mid] > target`. Khi hai giá trị bằng nhau, vị trí trả về thỏa hậu điều kiện.

**Kết thúc không tìm thấy:** nếu `left=right`, khoảng khả dĩ rỗng. Bất biến cho biết không còn vị trí nào có giá trị bằng `target`, nên trả \(-1\) là đúng.

**Tiến triển:** đại lượng \(right-left\) là số nguyên không âm; mỗi lượt không trả về sẽ giảm nó. Vì vậy vòng lặp kết thúc.

### Số lần giảm và chi phí

Với khoảng kích thước \(n\), sau một lượt không tìm thấy, kích thước mới không vượt quá xấp xỉ \(n/2\). Sau \(k\) lượt, kích thước còn xấp xỉ \(n/2^k\). Khi \(2^k\ge n\), khoảng sẽ rỗng hoặc kết quả đã được tìm thấy.

Vì thế, với truy cập mảng và so sánh \(O(1)\), thời gian là:

\[
T(n)=T(\lfloor n/2\rfloor)+O(1)=O(\log(n+1)).
\]

Phiên bản vòng lặp dùng \(O(1)\) bộ nhớ phụ. Việc tính `mid = left + (right-left)//2` cũng tránh nguy cơ tràn số khi cộng thẳng `left+right` trong những ngôn ngữ dùng kiểu nguyên giới hạn.

**Bẫy thường gặp:** dùng `right=mid` và `left=mid` không đối xứng có thể khiến khoảng **không giảm** khi chỉ còn một phần tử. Cần nhất quán về khoảng đóng/mở và cập nhật sao cho mỗi lượt loại được ít nhất một vị trí.

## 8. Ví dụ giảm không đều: thuật toán Euclid tìm GCD

Đối với hai số nguyên \(a,b\), **ước chung lớn nhất** (greatest common divisor, GCD) là số nguyên không âm lớn nhất chia hết cả hai số. Theo quy ước, `gcd(0,0)=0` trong ví dụ này; nếu bài toán khác yêu cầu từ chối \((0,0)\), phải ghi rõ trong đặc tả.

Thuật toán Euclid dựa trên đẳng thức:

\[
\gcd(a,b)=\gcd(b,a\bmod b),\qquad b>0.
\]

Lý do: một số chia cả \(a\) và \(b\) cũng chia \(a-qb\), tức phần dư của \(a\) khi chia cho \(b\). Ngược lại, nếu nó chia \(b\) và phần dư, nó cũng chia \(a=qb+r\). Hai cặp vì vậy có cùng các ước chung.

### Cài đặt bằng vòng lặp

```python
def gcd_euclid(a: int, b: int) -> int:
    a, b = abs(a), abs(b)
    while b != 0:
        a, b = b, a % b
    return a


print(gcd_euclid(48, 18))     # 6
print(gcd_euclid(-48, 18))    # 6
print(gcd_euclid(0, 5))       # 5
print(gcd_euclid(0, 0))       # 0 theo quy ước bài
```

Truy vết:

| Lượt | \(a\) | \(b\) | \(a\bmod b\) |
| ---: | ---: | ---: | ---: |
| 1 | 48 | 18 | 12 |
| 2 | 18 | 12 | 6 |
| 3 | 12 | 6 | 0 |
| Kết thúc | 6 | 0 | Không thực hiện |

**Bất biến:** `gcd(a,b)` giữ nguyên qua mỗi phép thay cặp. **Tiến triển:** khi `b>0`, phần dư `a%b` thuộc \([0,b)\), nên số thứ hai giảm nghiêm ngặt. Vì vậy thuật toán chắc chắn đạt `b=0`.

Điều đáng chú ý là mức giảm **không cố định**: từ 18 xuống 12, rồi từ 12 xuống 6, rồi xuống 0. Dù không phải lúc nào cũng giảm một nửa trong một bước, thuật toán Euclid vẫn cần \(O(\log(\min(|a|,|b|)+1))\) phép chia lấy dư trong trường hợp chuẩn với hai đầu vào khác 0, theo phân tích về số bước; chi phí bit của mỗi phép chia còn phụ thuộc kích thước các số.

**Cơ sở** của thuật toán là `b=0`, khi `gcd(a,0)=a` với `a>=0`. Không được tiếp tục tính `a % b` tại đó, vì phép chia cho 0 không xác định.

## 9. Ví dụ giảm một phần tử rồi khôi phục: sắp xếp chèn

Cho một mảng \(a\) gồm \(n\) số cần sắp tăng không giảm. Xét cấu trúc bài toán:

1. Sắp xếp \(n-1\) phần tử đầu.
2. Chèn phần tử thứ \(n\) vào đúng vị trí của tiền tố đã sắp.

Đây là tư duy **giảm đi một phần tử**: có lời giải của tiền tố nhỏ hơn, ta khôi phục lời giải cho danh sách lớn hơn bằng thao tác chèn.

### Cài đặt lặp, tương đương mở rộng dần tiền tố

```python
def insertion_sort_inplace(a: list[int]) -> None:
    for k in range(1, len(a)):
        key = a[k]
        j = k - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key


values = [8, 3, 5, 2]
insertion_sort_inplace(values)
print(values)  # [2, 3, 5, 8]
```

Phiên bản vòng lặp này không gọi đệ quy nhưng vẫn dùng cùng mối quan hệ: **tiền tố \(k\) phần tử đã được sắp, rồi mở rộng thành \(k+1\) phần tử**.

### Bất biến vòng lặp ngoài

Trước mỗi lượt ứng với chỉ số `k`:

> Tiền tố `a[0:k]` đã được sắp không giảm và chứa đúng các phần tử ban đầu ở những vị trí `0` đến `k-1`, xét cả số lần xuất hiện.

**Khởi tạo:** tiền tố có một phần tử luôn đã sắp. **Duy trì:** đưa `key=a[k]` vào vị trí chính xác của tiền tố đã sắp bằng cách dịch các phần tử lớn hơn sang phải. **Kết thúc:** khi `k=len(a)`, tiền tố đã sắp chính là toàn bộ mảng.

Vì điều kiện dịch là `a[j] > key` chứ không phải `>=`, các phần tử bằng `key` không bị đẩy qua phần tử mới. Điều này giúp giữ **tính ổn định (stability)**: các phần tử bằng nhau vẫn giữ thứ tự tương đối so với nhau theo khóa sắp xếp.

### Độ phức tạp

Khi chèn phần tử thứ \(k+1\), ta có thể phải dịch tối đa \(k\) phần tử. Do đó:

\[
T(n)=T(n-1)+O(n)
=O(1+2+\cdots+n)
=O(n^2)
\]

trong trường hợp xấu; chẳng hạn mảng ban đầu có thứ tự giảm. Nếu mảng đã sắp tăng, vòng lặp bên trong hầu như không dịch phần tử, nên thời gian là \(\Theta(n)\) cho phiên bản cài đặt này. Bộ nhớ phụ \(O(1)\) vì sắp xếp ngay trên mảng đầu vào.

**Trường hợp cơ sở:** mảng rỗng hoặc một phần tử đã được sắp. **Tính kết thúc:** chỉ số `k` của vòng ngoài tăng tới `n`; trong mỗi lượt, `j` giảm mỗi khi thân vòng trong chạy nên vòng trong cũng kết thúc.

## 10. Chiến lược giảm kích thước khác gì chia để trị?

Hai chiến lược đều chia nhỏ vấn đề nhưng có điểm khác:

| Đặc điểm | Giảm kích thước (*decrease and conquer*) | Chia để trị (*divide and conquer*) |
| --- | --- | --- |
| Số bài toán con chủ yếu cần giải sau một bước | **Một** bài toán nhỏ hơn | Thường **nhiều** bài toán con |
| Ví dụ | Tìm kiếm nhị phân; Euclid; chèn phần tử vào tiền tố đã sắp | Merge sort; nhiều thuật toán trên cây |
| Chi phí kết hợp | Có thể ít hoặc cần chèn/cập nhật | Có thể cần ghép nhiều kết quả |
| Dạng truy hồi phổ biến | \(T(n)=T(g(n))+f(n)\) | \(T(n)=aT(n/b)+f(n)\) với \(a>1\) trong nhiều ví dụ |

**Tìm kiếm nhị phân** thường được xem là giảm theo tỷ lệ vì chỉ đi tiếp vào **một** nửa mảng, không phải giải cả hai nửa rồi ghép lại. Ngược lại, **merge sort** sắp xếp **cả hai nửa** rồi trộn chúng, nên là chia để trị.

```mermaid
flowchart TD
    A["Bài toán kích thước n"] --> B{"Chiến lược?"}
    B --> C["Giảm kích thước"]
    B --> D["Chia để trị"]
    C --> E["Chọn một bài toán con nhỏ hơn"]
    E --> F["Giải và xây lại kết quả"]
    D --> G["Giải nhiều bài toán con"]
    G --> H["Ghép các lời giải con"]
```

**Đệ quy** chỉ là kỹ thuật triển khai, không phải tiêu chí phân loại. Cả hai chiến lược có thể được viết đệ quy hoặc dùng vòng lặp/cấu trúc dữ liệu tường minh.

### Phân biệt với quy hoạch động

**Quy hoạch động (dynamic programming)** lưu hoặc tái sử dụng lời giải của những bài toán con **có thể lặp lại**, tránh tính cùng một kết quả nhiều lần. Một thuật toán đệ quy có thể gọi lại nhiều bài toán nhỏ mà **không** phải là giảm một bài toán đơn như ở trên.

Ví dụ Fibonacci đệ quy ngây thơ:

\[
F(n)=F(n-1)+F(n-2).
\]

Mỗi lời gọi không cơ sở tạo **hai** lời gọi con, các bài toán như \(F(n-3)\) xuất hiện nhiều lần. Lưu kết quả trung gian bằng memoization hoặc dùng bảng từ nhỏ lên giúp tránh tính lặp. Đừng lấy việc “có trường hợp cơ sở” để kết luận thuật toán là giảm kích thước một nhánh; phải nhìn **số bài toán con được giải và quan hệ phụ thuộc**.

## 11. Từ quy tắc giảm đến phương trình độ phức tạp

Ta thường dùng **hệ thức truy hồi thời gian** để mô tả công việc:

\[
T(n)=T(g(n))+f(n),
\]

trong đó \(g(n)\) là kích thước sau khi giảm, \(f(n)\) là chi phí tạo bài toán nhỏ và khôi phục kết quả, chưa kể công việc của lời gọi tiếp theo.

| Thuật toán | Kích thước sau giảm | Chi phí mỗi mức | Chi phí tổng (giả định thao tác đơn vị) |
| --- | --- | --- | --- |
| Tính tổng/giai thừa theo từng phần tử | \(n-1\) | \(O(1)\) | \(O(n)\) |
| Tìm kiếm nhị phân | Không quá khoảng \(n/2\) | \(O(1)\) | \(O(\log(n+1))\) |
| Sắp xếp chèn | Tiền tố \(n-1\) | Tối đa \(O(n)\) dịch/chèn | \(O(n^2)\) trường hợp xấu |
| Euclid | Từ \((a,b)\) thành \((b,a\bmod b)\) | Một phép chia lấy dư | \(O(\log(\min(a,b)+1))\) phép chia trong tình huống chuẩn với đầu vào dương |

Giảm theo tỷ lệ không mặc nhiên có thời gian \(O(\log n)\). Nếu tại mỗi mức ta phải quét toàn bộ đoạn còn lại, có thể có:

\[
T(n)=T(n/2)+O(n)=O(n)
\]

do tổng \(n+n/2+n/4+\cdots<2n\). Tương tự, giảm một phần tử không mặc nhiên là \(O(n)\): nếu mỗi mức phải xử lý \(O(n)\) công việc, chi phí có thể là \(O(n^2)\).

**Cần nói rõ đơn vị chi phí.** Khi \(n\) là độ dài mảng và mỗi phép cộng trên số nguyên nhỏ có chi phí hằng số, các bảng trên phù hợp. Với số nguyên rất lớn, phép nhân/chia có chi phí tăng theo số bit; với dữ liệu nằm ở máy chủ khác, một lời gọi truy vấn có độ trễ không thể chỉ coi như một phép toán CPU.

## 12. Chứng minh tính kết thúc bằng đại lượng giảm

Chỉ quan sát rằng “đầu vào trông nhỏ đi” chưa đủ để bảo đảm thuật toán không lặp vô hạn. Ta cần một **đại lượng tiến triển (ranking function / variant)** có những tính chất:

1. Nhận giá trị trong tập **có thứ tự tốt** cho mục đích chứng minh, thường là các số nguyên không âm.
2. Ở mỗi lần đệ quy hoặc mỗi lượt lặp chưa kết thúc, đại lượng **giảm nghiêm ngặt**.
3. Không thể giảm mãi trong tập giá trị đang xét; đến một lúc phải chạm trường hợp cơ sở hoặc thoát vòng lặp.

Các ví dụ:

| Thuật toán | Đại lượng có thể dùng | Vì sao giảm? |
| --- | --- | --- |
| Tổng tiền tố | \(k\) | Mỗi lời gọi dùng \(k-1\) |
| Tìm kiếm nhị phân | \(right-left\) | Mỗi lượt bỏ ít nhất một vị trí, nếu chưa tìm thấy |
| Euclid | Giá trị \(b\) ở đầu vòng | Phần dư thuộc \([0,b)\) khi \(b>0\) |
| Sắp xếp chèn, vòng ngoài | Số phần tử còn chưa xử lý \(n-k\) | Mỗi lượt tăng \(k\) |
| Sắp xếp chèn, vòng trong | \(j+1\) | Mỗi lần dịch giảm \(j\) đi 1 |

### Vì sao điều kiện “giảm” chưa đủ nếu không có cận dưới?

Một biến thực `x` nhận giá trị `x = x / 2` mãi mãi có thể giảm nghiêm ngặt nhưng **không bao giờ đúng bằng 0** trong mô hình số thực vô hạn nếu bắt đầu từ 1. Nếu điều kiện dừng là `x == 0` thì không có chứng minh kết thúc chỉ dựa vào “`x` đang giảm”.

Ngược lại, một đại lượng nguyên không âm giảm ít nhất 1 ở mỗi lượt thì không thể giảm vô hạn. Vì vậy, khi viết chứng minh tính kết thúc, cần nêu **tập giá trị và giới hạn** của đại lượng, không chỉ mô tả xu hướng.

### Ví dụ về quy tắc giảm sai

```python
# Giả mã Python cố ý có lỗi: không nên gọi với n > 0.
def bad_reduce(n: int) -> int:
    if n == 0:
        return 0
    return bad_reduce(n // 2)
```

Với \(n=1\), `n // 2` bằng 0, nên kết thúc. Nhưng nếu ngôn ngữ dùng phép chia nguyên theo hướng khác hoặc bài toán cho phép đầu vào âm, điều kiện dừng `n==0` có thể không đủ. Trong Python, \(n=-1\) cho `-1 // 2 == -1`, tức đầu vào **không hề giảm theo đại lượng \(|n|\)**; lời gọi lặp vô hạn cho đến khi chạm giới hạn đệ quy.

Một cách sửa hợp đồng là **chỉ chấp nhận \(n\ge0\)**, đồng thời xác thực trước lời gọi. Khi đó mỗi \(n>0\) đều giảm theo phép `n // 2` và chạm 0.

## 13. Lập luận tính đúng: không chỉ cần dừng

Một thuật toán có thể kết thúc rất nhanh nhưng trả kết quả sai. Ví dụ, hàm “tìm kiếm” luôn trả \(-1\) có độ phức tạp \(O(1)\), nhưng sai khi giá trị cần tìm xuất hiện trong mảng.

Chứng minh tính đúng cho chiến lược giảm kích thước thường tách thành:

- **Cơ sở:** với trường hợp nhỏ nhất, kết quả trực tiếp thỏa đặc tả.
- **Bước quy nạp/duy trì:** giả sử bài toán nhỏ hơn được giải đúng; chứng minh phép rút gọn và khôi phục giữ lời giải đúng cho bài toán hiện tại.
- **Kết thúc:** có một thước đo giảm để bảo đảm quá trình chạm cơ sở.

Với đệ quy, lập luận thường gần với **quy nạp toán học**. Với vòng lặp, ta dùng **bất biến vòng lặp**: sau mỗi bước, phần đã giải và phần còn phải giải vẫn có quan hệ đúng.

### Ví dụ thất bại vì rút gọn không bảo toàn lời giải

Một người đề xuất: “Muốn tìm số lớn nhất trong mảng, cứ bỏ phần tử đầu tiên đến khi còn một phần tử; đó là số lớn nhất”.

Phương pháp này **giảm kích thước** và chắc chắn dừng, nhưng không có lý do phần tử bị bỏ nhỏ hơn phần tử còn lại.

Phản ví dụ: `[9,2]`. Bỏ 9, còn 2 và trả 2; trong khi số lớn nhất là 9.

Để sửa, ta phải **giữ thông tin cần thiết**: hoặc so sánh phần tử đầu với số lớn nhất của phần còn lại:

\[
\operatorname{max}(a[0:n])=
\begin{cases}
a[0], & n=1,\\
\max(a[n-1],\operatorname{max}(a[0:n-1])), & n>1,
\end{cases}
\]

hoặc duy trì biến `best` khi duyệt từng phần tử.

Quy tắc “chỉ bỏ bớt phần tử” không đủ; phải có **mệnh đề bảo toàn** giải thích vì sao không đánh mất thông tin làm thay đổi đáp án.

### Độ mạnh của trường hợp cơ sở

Trong hàm tìm lớn nhất, mảng rỗng **không có giá trị lớn nhất** nếu không quy định một kết quả thay thế. Có thể:

- đặt tiền điều kiện “mảng không rỗng” và báo lỗi nếu vi phạm;
- hoặc mở rộng kiểu kết quả thành “có giá trị / không có giá trị”, như `None`.

Đặt cơ sở `n=0` rồi tự ý trả `0` sẽ sai nếu mảng chỉ có số âm. **Trường hợp cơ sở là quyết định thuộc đặc tả, không chỉ là chi tiết cú pháp.**

## 14. Khi triển khai: ngăn xếp, dữ liệu lớn và môi trường thực thi

Trong lý thuyết, một hàm đệ quy có thể được diễn đạt ngắn gọn. Trong máy tính thật, mỗi lời gọi thường cần giữ một **khung ngăn xếp (stack frame)** chứa trạng thái trở về, tham số và các giá trị cục bộ.

### Độ sâu đệ quy

- Tổng tiền tố và giai thừa kiểu giảm \(n-1\) có **độ sâu \(O(n)\)**.
- Tìm kiếm nhị phân đệ quy có **độ sâu \(O(\log n)\)**.
- Một thuật toán trên danh sách liên kết dài hoặc cây rất lệch có thể tạo độ sâu gần số nút.

Với đầu vào lớn, **tràn ngăn xếp** hoặc giới hạn đệ quy có thể xuất hiện trước khi phép tính hoàn thành. Nếu bài toán chỉ cần đi theo từng phần tử và không cần giữ nhiều trạng thái chờ, một vòng lặp có thể giảm bộ nhớ và tránh giới hạn đệ quy.

### Độ lớn dữ liệu khác với độ lớn kết quả

Thuật toán giai thừa dùng \(O(n)\) phép nhân trong mô hình thao tác nguyên tử, nhưng giá trị \(n!\) có số bit tăng theo \(n\), nên không thể coi toàn bộ phép nhân và lưu trữ luôn có chi phí \(O(1)\). Khi \(n\) lớn, kết quả số nguyên có thể quá lớn để lưu bằng kiểu cố định, mặc dù số mức giảm đúng là \(n\).

Khi phân tích hiệu năng, cần tách:

1. **Số mức giảm / số lượt lặp**.
2. **Chi phí mỗi mức** (tạo mảng con, sao chép, so sánh, truy cập bộ nhớ, tính toán số lớn).
3. **Dữ liệu trung gian đang giữ** và lượng bộ nhớ phụ.
4. **Chi phí I/O hoặc truyền mạng** nếu dữ liệu không nằm sẵn trong bộ nhớ.

Ví dụ, cách viết tìm kiếm nhị phân bằng cách **cắt nửa mảng để tạo mảng mới** ở mỗi bước sẽ có chi phí sao chép, khác với cách chỉ cập nhật hai chỉ số `left` và `right`. Cả hai đều giảm số phần tử cần xét, nhưng không có cùng chi phí bộ nhớ và thao tác.

## 15. Ứng dụng giảm phần việc trong hệ thống thực tế

Ý tưởng “giải một phần, giảm phần còn lại” không chỉ xuất hiện trong thuật toán trên mảng. Nó còn có ích để thiết kế luồng xử lý dữ liệu lớn và hệ thống có giới hạn tài nguyên.

### 15.1. Phân trang khi đọc dữ liệu từ cơ sở dữ liệu

Giả sử một dịch vụ cần xử lý 100.000 bản ghi nhưng không muốn tải tất cả vào RAM. Ta có thể xử lý từng lô `batch_size` bản ghi.

Với dữ liệu có khóa tăng và một **ảnh chụp nhất quán của tập bản ghi cần xử lý**, ý tưởng phân trang theo khóa:

```sql
SELECT id, payload
FROM jobs
WHERE id > :last_seen_id
ORDER BY id
LIMIT :batch_size;
```

Sau mỗi lô, chương trình ghi nhận `last_seen_id` bằng khóa lớn nhất đã xử lý, rồi tiếp tục. Trong tập hữu hạn với khóa duy nhất và thứ tự ổn định, số bản ghi chưa xử lý giảm dần.

**Những giả định cần nói rõ:** `id` là khóa so sánh được và duy nhất, thứ tự `ORDER BY` nhất quán, dữ liệu không thay đổi ngoài mô hình đã chọn hoặc có cơ chế snapshot/đồng bộ phù hợp, thao tác xử lý từng bản ghi có hợp đồng rõ. Nếu bản ghi được thêm hoặc thay đổi trong lúc quét, việc “chưa thấy lô mới” và việc “đã xử lý toàn bộ dữ liệu” có thể khác nhau. Một vòng lặp phân trang có thể phải xác định **mốc kết thúc** hoặc chiến lược xử lý dữ liệu đến liên tục.

Chỉ giảm kích thước lô đọc **không tự giải quyết** dữ liệu trùng, mất bản ghi hay giao dịch giữa các lần đọc. Nhưng nó minh họa cách đưa bài toán lớn về các phần vừa bộ nhớ, rồi tiến qua một thước đo trạng thái rõ ràng.

### 15.2. Đọc luồng và giải phóng phần đã xử lý

Khi đọc tệp lớn hoặc luồng dữ liệu, một chương trình có thể:

1. Đọc tối đa một khối dữ liệu.
2. Xử lý và ghi kết quả tương ứng.
3. Tiến con trỏ đọc hoặc số byte đã xử lý.
4. Tiếp tục đến khi gặp dấu kết thúc luồng.

Ở đây, **phần dữ liệu còn lại** có thể giảm nếu tệp hữu hạn và không thay đổi. Nếu nguồn là luồng sự kiện không ngừng phát sinh, không có “trường hợp cơ sở tự nhiên” là toàn bộ luồng rỗng; chương trình cần quy tắc dừng hoặc hủy theo yêu cầu.

### 15.3. Retry có giới hạn khi mạng lỗi

Một yêu cầu có thể thất bại tạm thời; chương trình thử lại tối đa \(K\) lần. Thước đo tiến triển có thể là:

\[
\text{remainingAttempts}=K-\text{attempts}.
\]

Mỗi lần thử tăng `attempts`, nên số lần thử còn lại giảm, và vòng lặp có thể kết thúc khi thành công, gặp lỗi vĩnh viễn hoặc hết lượt.

```text
attempts = 0
while attempts < max_attempts:
    attempts = attempts + 1
    result = call_with_timeout()
    if result is success:
        return result
    if result is permanent_failure:
        return error
return retry_exhausted
```

Giả mã giả định mỗi `call_with_timeout()` sẽ trả về hoặc kết thúc với lỗi trong thời gian hữu hạn. Nếu lời gọi mạng có thể chờ vô hạn, chỉ đặt giới hạn số lượt **không đủ** để bảo đảm toàn bộ thao tác kết thúc.

Ngoài ra, retry thao tác **có tác dụng phụ** như “tạo đơn hàng” có thể gây tạo trùng nếu máy chủ đã thực hiện thành công nhưng phản hồi bị mất. Hệ thống cần cơ chế idempotency, định danh yêu cầu hoặc tra cứu trạng thái phù hợp; một vòng lặp hữu hạn không tự bảo đảm đúng nghiệp vụ.

### 15.4. Bài toán trên đồ thị và trạng thái đã xử lý

Trong duyệt đồ thị, có thể quản lý tập đỉnh đã thăm và tập đỉnh cần xét. Nếu mỗi đỉnh được đánh dấu đã thăm đúng một lần, **số đỉnh chưa thăm** trên đồ thị hữu hạn là một thước đo hữu ích. Tuy nhiên, khi thuật toán mở rộng một đỉnh, hàng đợi có thể **tăng tạm thời** vì thêm các đỉnh kề. Vì thế, kích thước hàng đợi không phải lúc nào cũng là đại lượng giảm đơn điệu.

Ví dụ này nhắc rằng thước đo tiến triển phải tương ứng với **bất biến và cấu trúc thật** của thuật toán. “Hàng đợi sau cùng sẽ rỗng” chưa phải chứng minh đầy đủ nếu không lý giải vì sao một đỉnh không bị thêm và xử lý vô hạn.

## 16. Kiểm thử chiến lược giảm kích thước

Một thuật toán có vẻ hợp lý khi chạy đầu vào bình thường vẫn có thể sai ở các **trường hợp cơ sở**, tại ranh giới khi chỉ còn một phần tử hoặc khi quy tắc giảm không thực sự thu nhỏ đầu vào. Kiểm thử nên được tổ chức theo chính cấu trúc thuật toán.

### Bảng kiểm thử các loại trường hợp

| Nhóm trường hợp | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Cơ sở nhỏ nhất | Tổng của mảng rỗng; tìm trong mảng rỗng | Trả đúng giá trị cơ sở và không truy cập phần tử không tồn tại |
| Một bước trên cơ sở | Một phần tử; \(n=1\) | Phép giảm và khôi phục có đúng không |
| Kích thước chẵn/lẻ | Tìm kiếm trên mảng độ dài 4 và 5 | Khoảng mới có đúng ranh giới không |
| Không có đáp án | Tìm mục tiêu không thuộc mảng | Kết thúc và trả giá trị “không tìm thấy” |
| Trùng lặp | Mảng đã sắp có nhiều giá trị bằng nhau | Hậu điều kiện có cho phép một vị trí bất kỳ không |
| Tiền điều kiện bị vi phạm | Tìm kiếm nhị phân trên mảng chưa sắp | Phải xác định là ngoài hợp đồng hay có xử lý lỗi |
| Dữ liệu cực lớn | Tiền tố dài, số nguyên lớn | Ngăn xếp, RAM và kiểu số có đủ không |
| Điều kiện dừng đặc biệt | Ước chung lớn nhất với số thứ hai bằng 0 | Không thực hiện phép chia cho 0 |

### Đối chiếu với lời giải tham chiếu

Có thể kiểm thử hàm tìm kiếm nhị phân với một cách tìm tuyến tính đơn giản trên những mảng **đã sắp xếp**. Để không phụ thuộc việc chọn vị trí trùng lặp, hãy kiểm tra *thuộc tính* thay vì đòi đúng một vị trí cố định.

```python
def check_binary_search_contract(a: list[int], target: int) -> None:
    # Chỉ gọi với a đã sắp không giảm.
    original = a.copy()
    result = binary_search(a, target)

    assert a == original
    if result == -1:
        assert target not in a
    else:
        assert 0 <= result < len(a)
        assert a[result] == target


for a in ([], [3], [2, 4, 4, 7], [-5, 0, 0, 9]):
    for target in (-5, 0, 2, 3, 4, 7, 9, 99):
        check_binary_search_contract(a, target)
```

Đây là những phép thử hữu hạn; chúng giúp phát hiện lỗi thực tế nhưng **không thay thế chứng minh** cho mọi mảng đã sắp. Các thư viện kiểm thử dựa trên thuộc tính có thể sinh thêm nhiều trường hợp và tìm phản ví dụ tối giản.

### Kiểm thử bất biến và tiến triển

Nếu một vòng lặp có nguy cơ không giảm kích thước, trong phiên bản phục vụ phát triển ta có thể ghi lại thước đo ở đầu lượt và xác nhận nó giảm ở lượt tiếp theo:

```text
old_measure = measure(current_state)
perform_one_reduction()
new_measure = measure(next_state)
assert new_measure < old_measure
```

Việc bổ sung kiểm tra này giúp phát hiện lỗi sớm, nhưng phải đặt đúng phạm vi: nếu thuật toán có nhánh kết thúc ngay, ta chỉ cần kiểm tra giảm ở những nhánh **tiếp tục**. Hơn nữa, kiểm tra khi chạy không tự chứng minh mọi trường hợp; đó là công cụ hỗ trợ xác minh thiết kế.

## 17. Bài tập tự luyện

Hãy tự trả lời trước khi xem gợi ý. Với từng bài, xác định **trường hợp cơ sở**, **phép giảm**, **cách xây lại kết quả** và **lý do thuật toán kết thúc**.

**Bài 1 — Giai thừa.** Viết các bước giảm từ \(5!\) đến cơ sở \(0!\). Nếu đầu vào là \(-1\) mà hàm chỉ kiểm tra \(n=0\), điều gì có thể xảy ra?

**Bài 2 — Tìm kiếm nhị phân.** Cho mảng `[1,3,5,7,9]`, tìm `target=7` theo khoảng \([left,right)\). Ghi giá trị `left`, `right`, `mid` mỗi lượt.

**Bài 3 — Sắp xếp chèn.** Sắp mảng `[4,1,3]` bằng cách duy trì tiền tố đã sắp. Sau mỗi lượt `k` của vòng ngoài, tiền tố có dạng gì?

**Bài 4 — Euclid.** Dùng phép chia có dư tính `gcd(252,105)`. Đại lượng nào giảm và trường hợp cơ sở là gì?

**Bài 5 — Phản ví dụ.** Có người đề xuất tìm phần tử lớn nhất bằng cách luôn bỏ phần tử đầu tiên cho đến khi còn một phần tử. Hãy nêu mảng nhỏ nhất bác bỏ tính đúng của phương pháp.

**Bài 6 — Truy hồi thời gian.** So sánh:

\[
T_1(n)=T_1(n-1)+O(1),
\qquad
T_2(n)=T_2(\lfloor n/2\rfloor)+O(n).
\]

Giả sử trường hợp cơ sở \(O(1)\), cho biết cận trên của hai hàm và giải thích tại sao \(T_2\) không phải \(O(\log n)\).

**Bài 7 — Lỗi khoảng tìm kiếm.** Trong tìm kiếm nhị phân trên khoảng nửa mở, một người viết `left=mid` khi `a[mid]<target`. Hãy tìm một khoảng rất nhỏ khiến quá trình có thể không tiến triển. Sửa thế nào?

**Bài 8 — Đệ quy và bộ nhớ.** Hai cách tính tổng 100.000 phần tử: dùng hàm đệ quy giảm \(n-1\), hoặc một vòng `for`. Giả sử cùng xét một lần mỗi phần tử, hãy so sánh số bước và độ sâu ngăn xếp phụ; cách nào phù hợp hơn khi môi trường giới hạn độ sâu đệ quy?

**Bài 9 — Dữ liệu phân trang.** Tập dữ liệu hữu hạn cố định có 100 bản ghi, đọc mỗi lô tối đa 25 bản ghi. Nếu dùng khóa tăng và chỉ dừng khi truy vấn trả lô rỗng, có thể cần bao nhiêu truy vấn? Điều kiện nào giúp khẳng định đã xử lý đủ?

**Bài 10 — Dừng vòng lặp.** Với đầu vào là số thực \(x=1\), thuật toán lặp `x=x/2` trong khi `x != 0` có chắc chắn kết thúc trong mô hình số thực toán học không? Hãy đề xuất điều kiện dừng phù hợp với mục tiêu chỉ cần \(x<10^{-6}\).

**Bài 11 — Phân loại chiến lược.** Vì sao tìm kiếm nhị phân là giảm kích thước theo tỷ lệ, trong khi merge sort là chia để trị? Cả hai có thể dùng đệ quy không?

**Bài 12 — Tính đúng của bước khôi phục.** Khi tìm giá trị lớn nhất bằng cách giảm một phần tử, hãy viết công thức kết hợp kết quả bài toán nhỏ với phần tử đã loại. Vì sao công thức ấy đúng?

### Gợi ý và đáp án

**Bài 1.** \(5!=5\cdot4\cdot3\cdot2\cdot1\cdot0!=120\), với \(0!=1\). Đầu vào âm có thể làm hàm gọi xuống \(-2,-3,\ldots\) mà không bao giờ đạt 0; phải ràng buộc hoặc kiểm tra \(n\ge0\).

**Bài 2.** Bắt đầu \([0,5)\), `mid=2` có giá trị 5, nên chuyển `left=3`. Tiếp theo \([3,5)\), `mid=4` có giá trị 9, nên `right=4`. Cuối cùng \([3,4)\), `mid=3` có giá trị 7, trả vị trí **3**.

**Bài 3.** Sau khi chèn `a[1]=1` vào tiền tố `[4]`, mảng thành `[1,4,3]`, tiền tố hai phần tử đã sắp. Tiếp tục chèn 3 được `[1,3,4]`. Trường hợp cơ sở là tiền tố một phần tử.

**Bài 4.** `252%105=42`; `105%42=21`; `42%21=0`, nên GCD bằng **21**. Số thứ hai giảm trong mỗi bước Euclid cho đến 0.

**Bài 5.** Mảng `[9,2]`. Bỏ phần tử đầu 9 rồi trả 2 là sai. Phép giảm có kết thúc nhưng không bảo toàn thông tin cần cho lời giải.

**Bài 6.** \(T_1(n)=O(n)\) vì có \(n\) mức với chi phí hằng số. \(T_2(n)=O(n)\) vì tổng chi phí các mức không vượt một cấp số nhân cỡ \(n+n/2+n/4+\cdots<2n\), chứ không phải chỉ có \(O(1)\) công việc ở mỗi mức.

**Bài 7.** Với `left=0,right=2`, `mid=1`, nếu `a[1]<target` mà đặt `left=mid=1` thì lượt sau có `left=1,right=2,mid=1`; trạng thái lặp lại. Phải đặt `left=mid+1` khi đã loại chính phần tử ở `mid`.

**Bài 8.** Hai cách cùng xét \(O(n)\) phần tử. Bản đệ quy giảm một phần tử có thể cần \(O(n)\) khung ngăn xếp; bản lặp giữ \(O(1)\) biến trạng thái phụ, chưa xét số bit để lưu tổng. Với 100.000 phần tử, cách lặp thường an toàn hơn về giới hạn độ sâu lời gọi.

**Bài 9.** Bốn lô có dữ liệu, mỗi lô 25 bản ghi, rồi có thể thêm **truy vấn thứ năm trả rỗng** để phát hiện hết dữ liệu nếu không có thông tin tổng số/mốc kết thúc khác. Phải có thứ tự khóa duy nhất, bộ lọc đúng, tập dữ liệu cố định hoặc snapshot nhất quán và quy tắc xử lý từng bản ghi.

**Bài 10.** Trong số thực toán học, dãy \(1,1/2,1/4,\ldots\) tiến về 0 nhưng không bằng 0 sau hữu hạn bước. Với mục tiêu cho trước, dùng điều kiện `while x >= 1e-6` (khi \(x\ge0\)) hoặc giới hạn số lượt, có xét sai số biểu diễn số thực trên máy.

**Bài 11.** Tìm kiếm nhị phân chỉ theo **một** nửa có thể chứa kết quả; merge sort sắp **cả hai** nửa rồi trộn. Cả hai có thể viết đệ quy hoặc không; đệ quy là kỹ thuật triển khai.

**Bài 12.** Với mảng không rỗng và \(n>1\):

\[
\operatorname{max}(a[0:n])
=\max\big(\operatorname{max}(a[0:n-1]),\,a[n-1]\big).
\]

Mọi phần tử của mảng hoặc nằm trong tiền tố hoặc là phần tử cuối. Giá trị lớn nhất toàn mảng vì vậy chính là giá trị lớn hơn trong hai đại lượng ấy.

## 18. Danh sách tự kiểm khi thiết kế thuật toán giảm kích thước

Trước khi đưa một thuật toán vào sử dụng, hãy tự hỏi:

1. **Tôi đang giải chính xác bài toán nào?** Đầu vào, đầu ra và tiền điều kiện đã rõ chưa?
2. **Kích thước/đại lượng tiến triển là gì?** Có thực sự giảm ở mọi nhánh tiếp tục không?
3. **Trường hợp cơ sở đầy đủ không?** Có bao gồm dữ liệu rỗng, một phần tử và các điều kiện biên cần thiết không?
4. **Phép giảm có bảo toàn lời giải không?** Nếu bỏ một phần dữ liệu, ta có giữ đủ thông tin để không mất đáp án?
5. **Cần kết hợp kết quả thế nào?** Có chứng minh rằng từ lời giải bài toán nhỏ hơn sẽ có lời giải đúng của bài toán ban đầu không?
6. **Có chắc chắn kết thúc không?** Đại lượng tiến triển có cận dưới hay thứ tự tốt và giảm nghiêm ngặt không?
7. **Một bước giảm tốn bao nhiêu?** Có sao chép mảng, quét dữ liệu hay gọi mạng/cơ sở dữ liệu ở mỗi bước không?
8. **Có bao nhiêu mức giảm?** Giảm một đơn vị, theo tỷ lệ hay phụ thuộc dữ liệu?
9. **Đệ quy có phù hợp môi trường không?** Có thể vượt giới hạn stack, bộ nhớ hoặc kiểu số không?
10. **Đã thử phản ví dụ chưa?** Bao gồm trường hợp cơ sở, một bước sau cơ sở, trùng lặp, không tìm thấy và đầu vào sai hợp đồng.
11. **Có tác dụng phụ hay dữ liệu đồng thời không?** Khi phân trang, retry hoặc cập nhật trạng thái, cần thêm ràng buộc tính nhất quán nào?

**Giảm kích thước bài toán** là cách đưa một vấn đề khó về một vấn đề nhỏ hơn mà vẫn giữ được quan hệ đúng giữa các lời giải. **Trường hợp cơ sở** cho phép quá trình dừng ở một đáp án trực tiếp; **đại lượng tiến triển** chứng minh rằng ta sẽ tới đó; còn **bất biến và bước khôi phục** giải thích vì sao kết quả cuối cùng chính xác. Từ tìm kiếm nhị phân, Euclid, sắp xếp chèn cho tới phân trang và xử lý luồng, kỹ năng quan trọng nhất là luôn nêu được: *điều gì nhỏ đi, điều gì được giữ lại và khi nào ta biết mình đã giải xong?*
