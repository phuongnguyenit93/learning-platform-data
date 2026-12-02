# Hợp, giao, hiệu và kiểm tra quan hệ tập con

## 1. Vì sao cần các phép toán tập hợp?

Giả sử một ứng dụng học tập cần giải quyết các câu hỏi:

- Có **những học viên nào** tham gia ít nhất một trong hai nhóm?
- Những học viên nào **đồng thời** tham gia cả hai nhóm?
- Ai ở nhóm A **nhưng không** ở nhóm B?
- Mọi quyền mà một hành động yêu cầu có nằm trong **tập quyền người dùng được cấp** không?

Các câu hỏi này tương ứng với **hợp** (*union*), **giao** (*intersection*), **hiệu** (*difference*) và **quan hệ tập con** (*subset*). Cấu trúc dữ liệu **tập hợp** (*set*) biểu diễn một tập các phần tử **không lặp**; cấu trúc **ánh xạ** (*map/dictionary*) liên kết **khóa duy nhất** với giá trị và cho phép áp dụng nhiều ý tưởng tập hợp lên các khóa.

Trong chương **Tập hợp và ánh xạ** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, việc hiểu các phép toán này giúp lựa chọn đúng giữa tập băm, tập có thứ tự, mảng sắp xếp và dãy bit. Các đánh đổi này liên quan tới bất biến, thao tác và chi phí thời gian–bộ nhớ, tương tự khi chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hay cách biểu diễn đồ thị.

**Mục tiêu sau bài học:**

1. Viết và giải thích đúng các phép `A ∪ B`, `A ∩ B`, `A \ B` và `A ⊆ B`.
2. Phân biệt tập con, tập con thực sự, bằng nhau và hai tập rời nhau.
3. Cài đặt bằng `set`/`frozenset` của Python và hiểu sự khác nhau giữa **tạo kết quả mới** với **sửa tập hiện có**.
4. Phân tích thời gian, bộ nhớ theo biểu diễn: bảng băm, dữ liệu đã sắp xếp, cây và bitset.
5. Áp dụng các phép tập hợp vào kiểm tra quyền, thay đổi dữ liệu, danh sách kề đồ thị và khóa của map.

## 2. Mô hình toán học: phần tử, tập hợp và miền giá trị

Một tập `A` gồm các phần tử thỏa một điều kiện nào đó. Ký hiệu:

- `x ∈ A`: phần tử `x` thuộc tập `A`.
- `x ∉ A`: phần tử `x` không thuộc tập `A`.
- `∅`: tập rỗng.
- `|A|`: số phần tử **phân biệt** của `A`, còn gọi là lực lượng tập hợp.
- `U`: **tập vũ trụ** (*universe*), miền những phần tử đang được xét.

Ví dụ:

\[
A=\{1,2,3,5\},\quad B=\{3,4,5,8\},\quad
U=\{1,2,3,4,5,6,7,8\}.
\]

Ta có `3 ∈ A`, `4 ∉ A`, `|A| = 4` và `|B| = 4`.

Tập hợp **không mang số lần xuất hiện**. Ví dụ `{1, 1, 2}` và `{1, 2}` biểu diễn cùng tập. Trong một tập, phần tử `1` chỉ tồn tại **một lần**. Muốn lưu số lượng mỗi giá trị, cần **multiset/bag** hoặc map `giá trị → số lần xuất hiện`.

Về mặt toán học, tập hợp **không có thứ tự phần tử**. Mặc dù một implementation có thể xuất phần tử theo một thứ tự cụ thể, thứ tự duyệt không phải là bản chất của `∪`, `∩`, `\` hay `⊆`.

### 2.1. Bảng đối chiếu kết quả

| Phép toán | Ký hiệu | Kết quả với `A`, `B` bên trên |
| --- | --- | --- |
| Hợp | `A ∪ B` | `{1, 2, 3, 4, 5, 8}` |
| Giao | `A ∩ B` | `{3, 5}` |
| Hiệu A trừ B | `A \ B` | `{1, 2}` |
| Hiệu B trừ A | `B \ A` | `{4, 8}` |
| Hiệu đối xứng | `A △ B` | `{1, 2, 4, 8}` |

Trong ví dụ, `A` **không** là tập con của `B` vì `1 ∈ A` nhưng `1 ∉ B`. Tương tự, `B` không là tập con của `A` vì `4 ∈ B` nhưng `4 ∉ A`.

## 3. Hợp: lấy mọi phần tử xuất hiện ở ít nhất một tập

**Định nghĩa:**

\[
A\cup B=\{x\mid x\in A\ \lor\ x\in B\}.
\]

Điều kiện `∨` là **hoặc** theo logic: một phần tử thuộc kết quả nếu nó có trong A, trong B **hoặc cả hai**.

Với `A = {1,2,3,5}` và `B = {3,4,5,8}`:

```text
A:            1  2  3  5
B:                  3  4  5  8
Hợp A ∪ B:    1  2  3  4  5  8
```

Hai số `3` và `5` cùng có mặt trong A, B nhưng **không bị lặp** trong kết quả.

### Những tính chất nên nhớ

1. **Giao hoán:** `A ∪ B = B ∪ A`.
2. **Kết hợp:** `(A ∪ B) ∪ C = A ∪ (B ∪ C)`.
3. **Lũy đẳng:** `A ∪ A = A`.
4. **Phần tử trung hòa:** `A ∪ ∅ = A`.
5. **Tập phủ:** `A ⊆ A ∪ B` và `B ⊆ A ∪ B`.

Đặc biệt, hợp **không làm tăng số phần tử bằng tổng số lượng** nếu hai tập giao nhau:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Với ví dụ: `4 + 4 - 2 = 6` phần tử. Trừ `|A ∩ B|` để tránh đếm trùng những phần tử nằm trong cả hai.

## 4. Giao: lấy phần tử thuộc đồng thời cả hai tập

**Định nghĩa:**

\[
A\cap B=\{x\mid x\in A\ \land\ x\in B\}.
\]

Điều kiện `∧` là **và**: chỉ những phần tử đồng thời có trong hai tập mới được giữ lại.

Với ví dụ ban đầu, `A ∩ B = {3,5}`.

**Tính chất:**

- `A ∩ B = B ∩ A`: giao hoán.
- `(A ∩ B) ∩ C = A ∩ (B ∩ C)`: kết hợp.
- `A ∩ A = A`: lũy đẳng.
- `A ∩ ∅ = ∅`.
- `A ∩ B ⊆ A` và `A ∩ B ⊆ B`.

### 4.1. Hai tập rời nhau

Hai tập **rời nhau** (*disjoint*) khi:

\[
A\cap B=\varnothing.
\]

Ví dụ `{2,4,6}` và `{1,3,5}` rời nhau. **Rời nhau khác với không bằng nhau**: hai tập có thể khác nhau nhưng vẫn có phần tử chung, như A và B trong ví dụ chính.

### 4.2. Ứng dụng giao vào bài toán

Cho `registered` là tập người đã đăng ký và `paid` là tập người đã thanh toán. Khi cần danh sách người **vừa đăng ký vừa thanh toán**, dùng `registered ∩ paid`. Nếu chỉ cần kiểm tra **có người trùng hay không**, có thể dùng phép kiểm tra rời nhau mà không cần lưu trọn tập kết quả.

## 5. Hiệu: phần tử trong A nhưng không trong B

**Định nghĩa:**

\[
A\setminus B=\{x\mid x\in A\ \land\ x\notin B\}.
\]

Với ví dụ:

\[
A\setminus B=\{1,2\},\qquad B\setminus A=\{4,8\}.
\]

**Hiệu nói chung không giao hoán:** `A \ B ≠ B \ A`.

Một vài đẳng thức cơ bản:

- `A \ ∅ = A`.
- `A \ A = ∅`.
- `∅ \ A = ∅`.
- `A \ B = A \ (A ∩ B)`.
- `A = (A \ B) ∪ (A ∩ B)` và hai tập ở vế phải rời nhau.

Ví dụ thực tế: `before` là tập ID đang tồn tại trước khi đồng bộ, `after` là tập ID ở bản mới.

- `after \ before`: **ID được thêm**.
- `before \ after`: **ID bị xóa**.
- `before ∩ after`: **ID vẫn tồn tại ở cả hai phiên bản**.

**Lưu ý:** cùng một ID xuất hiện ở cả hai phiên bản **không có nghĩa nội dung bản ghi không đổi**. Để kiểm tra trường dữ liệu thay đổi, cần so sánh giá trị tương ứng trong map hoặc cơ sở dữ liệu.

### 5.1. Hiệu đối xứng: thay đổi thành viên theo hai chiều

**Hiệu đối xứng** (*symmetric difference*) lấy các phần tử chỉ thuộc **đúng một trong hai** tập:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Với ví dụ, `A △ B = {1,2,4,8}`. Trong bài toán đồng bộ ID, đây là tập các ID có **trạng thái tồn tại thay đổi**, nhưng không cho biết ID nào thêm và ID nào xóa trừ khi đối chiếu lại hướng hiệu.

## 6. Quan hệ tập con, tập con thực sự và bằng nhau

### 6.1. Tập con không chặt: `A ⊆ B`

**Định nghĩa:**

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\ (x\in A\Rightarrow x\in B).
\]

Mọi phần tử của A phải có trong B. **Không bắt buộc B có phần tử nhiều hơn A**.

Ví dụ:

```text
C = {1, 3}
A = {1, 2, 3, 5}

C ⊆ A        đúng
A ⊆ A        đúng
∅ ⊆ A        đúng
```

Điều kiện **tập rỗng là tập con của mọi tập** đúng vì không có phần tử nào của tập rỗng vi phạm mệnh đề `x ∈ A ⇒ x ∈ B`. Đây còn gọi là đúng một cách *hiển nhiên* (*vacuous truth*).

### 6.2. Tập con thực sự: `A ⊂ B`

Theo **quy ước dùng trong bài này**, ký hiệu `A ⊂ B` nghĩa là **tập con thực sự** (*proper subset*):

\[
A\subset B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ A\ne B.
\]

Vậy `C ⊂ A`, nhưng `A ⊂ A` **sai**. Chú ý một số tài liệu dùng dấu `⊂` để chỉ quan hệ tập con không chặt; khi cần tránh mơ hồ, nên viết rõ `A ⊊ B` cho tập con thực sự.

Với tập hữu hạn:

\[
A\subset B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ |A|<|B|.
\]

Với tập vô hạn, phép so sánh kích thước không giúp nhận diện mọi quan hệ tập con thực sự. Ví dụ `{2,4,6,...}` là tập con thực sự của các số nguyên dương, dù cả hai đều vô hạn đếm được.

### 6.3. Ba cách tương đương để kiểm tra tập con

Với mọi tập hợp A và B:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\setminus B=\varnothing
\quad\Longleftrightarrow\quad
A\cap B=A
\quad\Longleftrightarrow\quad
A\cup B=B.
\]

Trong thuật toán, cách trực tiếp nhất thường là: **duyệt mọi phần tử của A, kiểm tra từng phần tử có thuộc B không**. Nếu gặp một phần tử thiếu thì có thể **trả kết quả sai ngay** mà không cần xây tập giao hay hiệu.

### 6.4. Bằng nhau và quan hệ hai chiều

\[
A=B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ B\subseteq A.
\]

Hai tập bằng nhau **không cần cùng thứ tự duyệt**. Với tập hữu hạn, `A ⊆ B` và `|A| = |B|` cũng đủ để kết luận `A = B`.

Ví dụ `{1,2,3} = {3,2,1}` theo nghĩa tập hợp, dù danh sách `[1,2,3]` và `[3,2,1]` là hai dãy có thứ tự khác nhau.

## 7. Bảng chân trị và những luật biến đổi hữu ích

Để hiểu một phần tử `x` thuộc kết quả hay không, chỉ cần xét hai trạng thái `x ∈ A` và `x ∈ B`:

| `x ∈ A` | `x ∈ B` | `x ∈ A∪B` | `x ∈ A∩B` | `x ∈ A\B` | `x ∈ A△B` |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 0 | 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 | 0 |

Các đẳng thức giúp tối ưu hoặc kiểm tra biểu thức tập hợp:

**Phân phối:**

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C)
\]

\[
A\cup(B\cap C)=(A\cup B)\cap(A\cup C).
\]

**Hiệu và giao:**

\[
A\setminus(B\cup C)=(A\setminus B)\cap(A\setminus C).
\]

**Định luật De Morgan**, khi đã định rõ tập vũ trụ `U` và phần bù `A^c = U\setminus A`:

\[
(A\cup B)^c=A^c\cap B^c,\qquad
(A\cap B)^c=A^c\cup B^c.
\]

**Không được dùng phần bù mà không có miền `U`**. Với miền người dùng đã đăng ký, “người không thuộc A” có nghĩa là `U \ A`, không phải mọi đối tượng có thể tưởng tượng trong hệ thống.

### Chứng minh ngắn bằng phần tử

Muốn chứng minh `A \ B = ∅` tương đương `A ⊆ B`:

1. Nếu `A \ B = ∅`, không có phần tử nào thuộc A mà vắng mặt ở B. Vậy mọi phần tử của A đều thuộc B, tức `A ⊆ B`.
2. Ngược lại, nếu `A ⊆ B` thì mọi phần tử thuộc A đều có trong B; không thể có phần tử thuộc `A \ B`. Do đó `A \ B = ∅`.

Kiểu chứng minh bằng **điều kiện thành viên** thường đơn giản hơn so với vẽ sơ đồ Venn cho những biểu thức nhiều tập.

## 8. Thực hành Python: `set`, `frozenset` và các toán tử

Python cung cấp `set` để lưu tập **khả biến** và `frozenset` cho tập **bất biến về thành viên**. Các phần tử trong cả hai loại phải **hashable** theo quy tắc của Python.

```python
A = {1, 2, 3, 5}
B = {3, 4, 5, 8}
C = {1, 3}

print(sorted(A | B))          # [1, 2, 3, 4, 5, 8]  hợp
print(sorted(A & B))          # [3, 5]              giao
print(sorted(A - B))          # [1, 2]              hiệu A \ B
print(sorted(B - A))          # [4, 8]              hiệu B \ A
print(sorted(A ^ B))          # [1, 2, 4, 8]        hiệu đối xứng

print(C <= A)                 # True: tập con
print(C < A)                  # True: tập con thực sự
print(A <= A)                 # True
print(A < A)                  # False
print(A == {5, 3, 2, 1})     # True: không quan tâm thứ tự
print(A.isdisjoint({6, 7}))   # True: giao rỗng
```

Trong ví dụ, `sorted(...)` chỉ để **in kết quả có thứ tự dễ kiểm chứng**; bản thân `set` không phải là một dãy được sắp xếp.

### 8.1. Toán tử và phương thức tương ứng

| Mục đích | Toán tử giữa các set | Phương thức |
| --- | --- | --- |
| Hợp | `A \| B` | `A.union(B)` |
| Giao | `A & B` | `A.intersection(B)` |
| Hiệu | `A - B` | `A.difference(B)` |
| Hiệu đối xứng | `A ^ B` | `A.symmetric_difference(B)` |
| Tập con | `A <= B` | `A.issubset(B)` |
| Tập con thực sự | `A < B` | `A < B` |
| Tập cha | `A >= B` | `A.issuperset(B)` |
| Hai tập rời nhau | Không cần tạo giao | `A.isdisjoint(B)` |

**Khác biệt về tham số:** các phương thức như `union`, `intersection`, `difference` và `issubset` có thể nhận **iterable** phù hợp, ví dụ list hoặc generator, còn các toán tử nhị phân `|`, `&`, `-`, `^` thường yêu cầu toán hạng thuộc họ set/set-like hỗ trợ chúng.

```python
A = {1, 2}

print(A.union([2, 3]))       # {1, 2, 3}
print(A.issubset([1, 2, 3]))  # True

# A | [2, 3]                 # TypeError: list không là toán hạng set
print(A | set([2, 3]))       # {1, 2, 3}
```

### 8.2. Tạo tập mới khác với sửa tập hiện có

Các biểu thức `A | B`, `A & B`, `A - B` thường tạo **một set kết quả mới**, không cập nhật tập A.

```python
original = {1, 2}
other = {2, 3}

merged = original | other
print(sorted(merged))        # [1, 2, 3]
print(sorted(original))      # [1, 2]: không thay đổi

original.update(other)       # Cập nhật ngay trong original
print(sorted(original))      # [1, 2, 3]
```

Các phương thức cập nhật tại chỗ:

- `A.update(B)` hoặc `A |= B`: thêm mọi phần tử từ B.
- `A.intersection_update(B)` hoặc `A &= B`: chỉ giữ phần tử chung.
- `A.difference_update(B)` hoặc `A -= B`: bỏ những phần tử thuộc B.
- `A.symmetric_difference_update(B)` hoặc `A ^= B`: đảo trạng thái thành viên theo B.

Với `frozenset`, không có các phương thức cập nhật thành viên; tạo tập mới từ kết quả nếu cần.

### 8.3. Tập rỗng và phần tử trùng lặp

```python
empty_set = set()
not_a_set = {}                       # Đây là dict rỗng!
print(type(empty_set).__name__)     # set
print(type(not_a_set).__name__)     # dict

duplicates = set([1, 1, 2, 2, 3])
print(sorted(duplicates))           # [1, 2, 3]
print(len(duplicates))              # 3

print(empty_set.issubset({1, 2}))   # True
print(empty_set < {1, 2})           # True
print(empty_set < empty_set)        # False
```

Điều này ảnh hưởng trực tiếp tới kiểm tra **tập con thực sự**: hai tập rỗng **bằng nhau**, nên không tập nào là tập con thực sự của tập kia.

## 9. Thiết kế thuật toán kiểm tra tập con

Cho tập `A` và `B`. Muốn biết `A ⊆ B`, có một giải pháp trực tiếp:

```text
IS_SUBSET(A, B):
    for mỗi phần tử x trong A:
        if x không thuộc B:
            return false
    return true
```

**Bất biến vòng lặp:** trước mỗi lần kiểm tra phần tử tiếp theo, mọi phần tử của A đã xét đều thuộc B. Gặp một phần tử không thuộc B là đủ để kết luận **không phải tập con**. Nếu vòng lặp kết thúc mà không gặp phản ví dụ, mọi phần tử A đã thỏa điều kiện, nên trả đúng.

### 9.1. Tối ưu đơn giản khi có kích thước tập

Với hai tập **hữu hạn**:

```text
if |A| > |B|:
    return false
```

Một tập hữu hạn có nhiều phần tử hơn không thể là tập con của tập có ít phần tử hơn. Điều kiện này là **bộ lọc nhanh**, không thay thế kiểm tra thành viên.

Ví dụ `A = {1, 2}` và `B = {3, 4, 5}` có `|A| < |B|` nhưng `A ⊆ B` vẫn **sai**.

### 9.2. Hàm Python dùng kết quả và phản ví dụ

```python
def subset_with_witness(required, available):
    """
    required, available: set hữu hạn.
    Trả (is_subset, missing_element).
    Khi đúng, missing_element là None.
    """
    if len(required) > len(available):
        # Cách đơn giản: vẫn tìm một phần tử thiếu để giải thích kết quả.
        for item in required:
            if item not in available:
                return False, item
        raise AssertionError("Kích thước tập mâu thuẫn")

    for item in required:
        if item not in available:
            return False, item

    return True, None


required = {"read", "export"}
granted = {"read", "write"}

ok, missing = subset_with_witness(required, granted)
print(ok)                       # False
print(missing)                  # export
print(required <= granted)      # False
```

Trong chương trình cần quyền thực sự, `None` có thể là một phần tử của tập; nếu muốn tránh nhập nhằng giữa “không có phản ví dụ” và phần tử `None`, nên trả một cấu trúc có cờ `ok` riêng như ví dụ hoặc dùng đối tượng sentinel riêng.

**Vì sao không luôn tạo `required - granted`?** Nếu chỉ cần biết có đủ quyền hay không, thuật toán kiểm tra từng phần tử có thể **dừng ngay ở phần tử thiếu đầu tiên**, không phải tạo thêm một tập mới. Nếu cần **danh sách đầy đủ các quyền còn thiếu**, phép hiệu sẽ phù hợp hơn.

## 10. Độ phức tạp: phụ thuộc cách lưu tập

Đặt `a = |A|`, `b = |B|` và `u` là kích thước miền chỉ số hữu hạn nếu dùng bitset. Một phép toán tập hợp trên giấy không ấn định thuật toán duy nhất; chi phí phụ thuộc cấu trúc nền.

### 10.1. Tập băm (*hash set*)

Hash set ánh xạ phần tử qua hàm hash vào bảng có cơ chế xử lý va chạm. Với điều kiện hash phân bố hợp lý và bảng duy trì mức tải phù hợp, kiểm tra thành viên, chèn hoặc xóa một phần tử thường **`O(1)` kỳ vọng**, không phải cam kết hằng số trong mọi trường hợp.

Giả sử dùng một hash set làm kết quả:

- **Hợp:** chép hoặc duyệt mọi phần tử A, sau đó thêm từng phần tử B; **`O(a+b)` kỳ vọng**.
- **Giao:** duyệt tập nhỏ hơn và kiểm tra thành viên trong tập kia; **`O(min(a,b))` kỳ vọng**, cộng bộ nhớ cho kết quả.
- **Hiệu A \ B:** duyệt A rồi kiểm tra từng phần tử trong B; **`O(a)` kỳ vọng** nếu B có tra cứu thành viên kỳ vọng hằng số.
- **Kiểm tra A ⊆ B:** duyệt A và kiểm tra từng phần tử trong B; **`O(a)` kỳ vọng**, có thể kết thúc sớm.
- **Kiểm tra rời nhau:** duyệt tập nhỏ hơn và tra cứu ở tập kia; **`O(min(a,b))` kỳ vọng**, có thể kết thúc ngay khi thấy phần tử chung.

Các mức trên là **thuật toán tham chiếu**, không nhất thiết trùng từng chi tiết của mọi thư viện. Khi hash xấu hoặc nhiều va chạm đối kháng, thao tác tra cứu một phần tử có thể tệ hơn, thậm chí `O(n)` ở cách cài đơn giản, khiến tổng thời gian suy giảm.

### 10.2. Danh sách đã sắp xếp

Nếu `A` và `B` đều được lưu thành **dãy đã sắp xếp, không trùng phần tử**, có thể dùng **hai con trỏ** đi từ trái sang phải:

```text
left[i] và right[j]

Nếu hai giá trị bằng nhau:
    giao: đưa giá trị vào kết quả
    tăng cả i và j
Nếu left[i] nhỏ hơn right[j]:
    hiệu A\B: phần tử này thuộc A nhưng không có ở B
    tăng i
Nếu left[i] lớn hơn right[j]:
    hiệu B\A: phần tử này thuộc B nhưng không có ở A
    tăng j
```

Toàn bộ quá trình quét có chi phí `O(a+b)` thời gian. **Điều kiện tiên quyết** là dữ liệu đã được sắp xếp theo **cùng một thứ tự so sánh**. Nếu dữ liệu chưa sắp xếp, chi phí sắp xếp trước đó phải được tính vào bài toán.

```python
def intersect_sorted_unique(left, right):
    """Hai dãy tăng dần, không trùng phần tử."""
    i = j = 0
    result = []

    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            result.append(left[i])
            i += 1
            j += 1
        elif left[i] < right[j]:
            i += 1
        else:
            j += 1

    return result


print(intersect_sorted_unique([1, 2, 3, 5], [3, 4, 5, 8]))
# [3, 5]
```

Nếu đầu vào **có trùng lặp**, mã trên có thể đưa một phần tử vào kết quả nhiều lần; phải loại trùng hoặc thay đổi vòng lặp để bảo toàn ngữ nghĩa **tập hợp**.

### 10.3. Cây tìm kiếm cân bằng (*ordered set*)

Một tập có thứ tự thường có thể được cài bằng **cây tìm kiếm tự cân bằng**. Tra cứu, chèn và xóa từng phần tử là **`O(log n)` trường hợp xấu nhất** với bất biến cân bằng được duy trì. Duyệt `a` phần tử và tra ở cây chứa `b` phần tử cho thời gian khoảng `O(a log(b+1))` để kiểm tra tập con, không tính chi phí tạo cây ban đầu.

Lợi ích riêng là **duyệt tăng dần, truy vấn theo khoảng, phần tử gần nhất**. Không phải lúc nào cây cũng nhanh hơn hash set: nút cây có con trỏ/metadata, thường tốn overhead và có tính cục bộ bộ nhớ khác.

### 10.4. Bảng so sánh lựa chọn

| Biểu diễn | Tra thành viên | Giao hai tập | Bộ nhớ nổi bật | Phù hợp khi |
| --- | --- | --- | --- | --- |
| Hash set | `O(1)` kỳ vọng | `O(min(a,b))` kỳ vọng nếu kiểm tra trên tập còn lại | Bảng có capacity dư, bucket/metadata, đối tượng phần tử | Tra cứu, thêm/xóa thường xuyên |
| Dãy đã sắp xếp | `O(log n)` tìm nhị phân | `O(a+b)` bằng hai con trỏ | Vùng mảng liên tiếp, ít metadata | Đọc/quét nhiều; dữ liệu ít thay đổi |
| Cây cân bằng | `O(log n)` | Có thể duyệt/tra từng phần tử hoặc merge hai iterator đã sắp xếp | Nút, con trỏ, metadata cân bằng | Cần thứ tự và truy vấn khoảng |
| Bitset trên miền `u` phần tử | `O(1)` theo từ máy | `O(ceil(u/w))` thao tác từ | Gần `u` bit + bit đệm | Miền chỉ số dày đặc, ổn định |

Độ phức tạp trong bảng giả định **chi phí xử lý một khóa hoặc một từ máy có độ rộng cố định là hằng số**. Với khóa chuỗi rất dài, việc tính hash hay so sánh khóa còn có chi phí theo độ dài khóa; với số nguyên có độ rộng tùy ý, phép toán bitwise cũng có chi phí theo kích thước biểu diễn.

## 11. Bitset: hợp, giao và tập con bằng phép toán bit

Khi miền là các chỉ số `0,1,...,u-1` và `u` không quá lớn, có thể dành **một bit cho mỗi phần tử**:

```text
Miền:        7  6  5  4  3  2  1  0
A = {0,2,5} 0  0  1  0  0  1  0  1   = 00100101
B = {2,3,5} 0  0  1  0  1  1  0  0   = 00101100
```

Trên các từ có cùng ánh xạ chỉ số:

- **Hợp**: phép **OR** (`|`).
- **Giao**: phép **AND** (`&`).
- **Hiệu A \ B**: `A & ~B`, có mặt nạ giới hạn miền khi cần.
- **Hiệu đối xứng**: phép **XOR** (`^`).
- **Tập con A ⊆ B**: `(A & B) == A` hoặc `(A & ~B) == 0` trong miền được quy định.

Ví dụ dùng số nguyên Python làm bitmask trên miền tám phần tử:

```python
U_SIZE = 8
U_MASK = (1 << U_SIZE) - 1

def encode_set(items):
    mask = 0
    for x in items:
        if not 0 <= x < U_SIZE:
            raise ValueError(f"Phần tử {x} ngoài miền")
        mask |= 1 << x
    return mask

def decode_set(mask):
    return {i for i in range(U_SIZE) if mask & (1 << i)}

A = encode_set({0, 2, 5})
B = encode_set({2, 3, 5})

print(sorted(decode_set(A | B)))                # [0, 2, 3, 5]
print(sorted(decode_set(A & B)))                # [2, 5]
print(sorted(decode_set((A & ~B) & U_MASK)))    # [0]
print(sorted(decode_set(A ^ B)))                # [0, 3]
print((A & B) == A)                            # False
print((encode_set({2, 5}) & B) == encode_set({2, 5}))  # True
```

**Tại sao cần `U_MASK`?** Python `int` có độ rộng tùy ý và phép `~` không tạo ra một “từ 8 bit” mà trả về số nguyên theo ngữ nghĩa không giới hạn bit dấu. Khi thực hiện phần bù `~A`, phải giới hạn bằng `U_MASK` nếu muốn **phần bù trong miền 0..7**.

Nếu bitset dài hơn một từ `w` bit, các phép AND/OR/XOR cần áp dụng **theo từng từ tương ứng** và xử lý bit đệm ở từ cuối. Tập con có thể kiểm tra bằng cách xác nhận **không có từ nào chứa bit của A đang tắt ở B**. Mô hình này có chi phí `O(ceil(u/w))` cho phép toán cả dãy và vùng dữ liệu gần `u/8` byte, nhưng có thể lãng phí khi miền cực lớn và các phần tử đang có rất thưa.

**Giới hạn quan trọng:** dùng một số nguyên Python lớn để mô phỏng bitset là một lựa chọn thuật toán, **không chứng minh** mọi phép toán trên số nguyên dài hàng triệu bit đều `O(1)`. Trong cài đặt bitset trên mảng từ cố định, mỗi phép toán từ máy mới có thể được xem là đơn vị `O(1)`.

## 12. Kết nối với map: phép tập hợp trên các khóa

**Map/dictionary** lưu các cặp `key → value`, trong đó mỗi khóa xuất hiện tối đa một lần. Tập khóa của map là một **tập hợp**, nhưng map còn lưu **giá trị gắn với từng khóa**.

Ví dụ có hai phiên bản trạng thái công việc:

```python
before = {
    "frontend": "done",
    "api": "pending",
    "worker": "done",
}

after = {
    "api": "done",
    "worker": "done",
    "docs": "new",
}

old_keys = set(before)
new_keys = set(after)

added = new_keys - old_keys
removed = old_keys - new_keys
common = old_keys & new_keys

print(sorted(added))         # ['docs']
print(sorted(removed))       # ['frontend']
print(sorted(common))        # ['api', 'worker']

changed_values = {
    key for key in common if before[key] != after[key]
}
print(sorted(changed_values)) # ['api']
```

Ở đây phép **giao khóa** xác định những công việc còn tồn tại ở cả hai phiên bản; bước **so sánh giá trị** mới phát hiện công việc `api` đổi từ `pending` sang `done`.

### 12.1. Hợp khóa không định nghĩa quy tắc hợp giá trị

Nếu hai map chứa cùng khóa `"api"` nhưng **giá trị khác nhau**, chỉ viết “hợp hai tập khóa” chưa đủ để biết giá trị nào được giữ.

Trong Python 3.9+, toán tử `dict | dict` thực hiện phép **gộp ánh xạ**, thường lấy giá trị ở **toán hạng bên phải** khi khóa trùng:

```python
left = {"x": 1, "shared": "old"}
right = {"y": 2, "shared": "new"}

merged = left | right
print(merged)
# {'x': 1, 'shared': 'new', 'y': 2}
```

Đây **không phải** phép hợp tập hợp đơn thuần trên các cặp `(key,value)`. Ở ứng dụng thật, chính sách xử lý khóa trùng có thể là ưu tiên bản mới, ưu tiên bản cũ, từ chối xung đột hoặc kết hợp giá trị theo quy tắc riêng.

### 12.2. Quan hệ tập con trên khóa và yêu cầu nghiệp vụ

Giả sử một hàm cần các khóa `required_keys`. Điều kiện **đủ trường** là:

```python
required_keys = {"id", "timestamp"}
payload = {"id": 12, "timestamp": 170, "source": "mobile"}

print(required_keys.issubset(payload.keys()))  # True
missing = required_keys.difference(payload.keys())
print(missing)                         # set()
```

Điều kiện này **chỉ** xác nhận khóa tồn tại, không kiểm tra kiểu hoặc giá trị hợp lệ. Nếu `timestamp` phải là số không âm, vẫn cần bước validate độc lập. Sự khác biệt giữa **map key set** và **map values** rất quan trọng trong xử lý dữ liệu.

## 13. Tình huống ứng dụng

### 13.1. Kiểm tra quyền truy cập

Cho `required` là tập quyền một thao tác cần và `granted` là tập quyền tài khoản đang có:

```python
required = {"read", "export"}
granted = {"read", "write", "export"}

allowed = required.issubset(granted)
print(allowed)                 # True
```

**Bất biến nghiệp vụ:** chỉ cho phép khi **mọi quyền bắt buộc** đều thuộc tập quyền được cấp. Dùng giao không rỗng (`required & granted`) sẽ sai nếu chỉ có **một** trong nhiều quyền cần thiết.

Nếu `required = ∅`, điều kiện tập con là đúng về toán học. Hệ thống bảo mật có thể còn các điều kiện khác như xác thực, trạng thái tài khoản, tài nguyên hoặc chính sách từ chối mặc định; tập con chỉ mô hình hóa **một phần** của quyết định.

### 13.2. Bạn chung và hàng xóm chung trong đồ thị

Một đồ thị vô hướng có thể lưu danh sách kề của mỗi đỉnh bằng set nếu cần tra cứu cạnh nhanh. **Giao hai tập láng giềng** là các đỉnh kề với cả hai đỉnh:

```python
neighbors = {
    "A": {"B", "C", "D"},
    "B": {"A", "C", "E"},
    "C": {"A", "B", "D"},
    "D": {"A", "C"},
    "E": {"B"},
}

common = neighbors["A"] & neighbors["B"]
print(sorted(common))          # ['C']

is_neighbor = "C" in neighbors["A"]
print(is_neighbor)             # True
```

Nếu đồ thị được lưu bằng **list hàng xóm**, giao hai danh sách không tự trở thành phép giao tập hợp trừ khi chuyển sang set hoặc dùng thuật toán phù hợp. Chuyển từng list sang set có chi phí thời gian và bộ nhớ; lựa chọn phải dựa trên **tần suất truy vấn hàng xóm chung**, khả năng trùng cạnh và yêu cầu về thứ tự.

### 13.3. Phát hiện bản ghi thêm, xóa khi đồng bộ

Hai tập ID `snapshot_before` và `snapshot_after` cho phép:

```python
snapshot_before = {11, 12, 15}
snapshot_after = {12, 15, 20, 25}

added_ids = snapshot_after - snapshot_before
removed_ids = snapshot_before - snapshot_after
kept_ids = snapshot_before & snapshot_after

print(sorted(added_ids))        # [20, 25]
print(sorted(removed_ids))      # [11]
print(sorted(kept_ids))         # [12, 15]
```

Để phát hiện sửa nội dung **ID vẫn tồn tại**, phải đối chiếu thêm map `id → record`, hash nội dung hoặc phiên bản dữ liệu. Chỉ có tập ID không đủ nhận biết thay đổi bên trong bản ghi.

## 14. Những lỗi thường gặp

### 14.1. Nhầm phép giao với kiểm tra đủ mọi phần tử

`required & granted` chỉ liệt kê quyền **trùng nhau**. Nếu kết quả không rỗng, điều đó chứng minh tồn tại **ít nhất một** quyền chung, không chứng minh mọi quyền bắt buộc đều được cấp. Dùng `required <= granted`.

### 14.2. Nhầm tập con với tập con thực sự

`A <= A` luôn đúng. `A < A` luôn sai. Không dùng `<` nếu bài toán cho phép hai tập bằng nhau.

### 14.3. Đổi thứ tự toán hạng của hiệu

`A - B` và `B - A` thường khác nhau. Khi đối chiếu hai phiên bản, ghi tên biến rõ `added`, `removed` và kiểm tra chiều trừ bằng ví dụ nhỏ.

### 14.4. Đếm phần tử trùng như trong multiset

`set([1,1,2])` chỉ có hai phần tử. Nếu bài toán tính **số lần** học viên tham dự hoặc số hàng có cùng ID, hãy dùng map tần suất/`collections.Counter` thay vì bỏ trùng bằng set.

### 14.5. Đưa phần tử không hashable vào Python `set`

`list` và `dict` khả biến không thể làm phần tử `set` thông thường. Một tuple chỉ hashable nếu các phần tử bên trong nó phù hợp.

```python
ok = {(1, "A"), (2, "B")}
print(len(ok))               # 2

# bad = {[1, 2]}             # TypeError: unhashable type: 'list'
```

Khóa hoặc phần tử của hash set không nên thay đổi theo cách làm thay đổi **hash/equality** trong thời gian chúng đang nằm trong cấu trúc. Nếu không, bất biến tra cứu có thể bị phá vỡ.

### 14.6. Thay đổi set ngay trong khi duyệt nó

Sửa kích thước một `set` Python trong vòng lặp trực tiếp có thể phát sinh `RuntimeError`. Nếu cần lọc, hãy tạo một tập mới hoặc duyệt trên snapshot:

```python
items = {1, 2, 3, 4, 5}
items = {x for x in items if x % 2 == 0}
print(sorted(items))        # [2, 4]
```

### 14.7. Dựa vào thứ tự in của `set`

Set không phải một dãy có thứ tự theo hợp đồng của Python. Không kiểm thử bằng cách so chuỗi in ra của set nếu thứ tự không có ý nghĩa. Dùng so sánh tập trực tiếp hoặc `sorted(...)` cho phần tử so sánh được.

### 14.8. Lẫn lộn phép tập hợp với phép trên map

`set(map_a) | set(map_b)` chỉ hợp **các khóa**. Nó không quyết định giá trị nào thắng khi khóa trùng. Đừng dùng kết quả khóa để suy ra bản ghi nào đã đổi nội dung.

### 14.9. Không xác định miền khi lấy phần bù

“Không thuộc tập A” phải hiểu trong **miền U** đã xác định: `U - A`. Trong bitset độ dài hữu hạn, cần giới hạn phép NOT để không tạo các bit ngoài miền.

### 14.10. Khẳng định thao tác trên hash set luôn `O(1)`

`O(1)` là chi phí **kỳ vọng** trong mô hình hash tốt và mức tải thích hợp. Xử lý khóa dài, va chạm hoặc đối thủ cố ý tạo đầu vào xấu có thể làm chi phí lớn hơn. Đo thực tế và xem yêu cầu trường hợp xấu trước khi chọn.

## 15. Kiểm thử và xác nhận các bất biến

Các phép toán tập hợp có nhiều **tính chất đại số** có thể dùng làm kiểm thử thuộc tính (*property-based testing*):

1. `A | B == B | A` và `A & B == B & A`.
2. `A | A == A`; `A & A == A`.
3. `A - A == set()`.
4. `(A - B).isdisjoint(B)`.
5. `(A & B) <= A` và `(A & B) <= B`.
6. `(A - B) | (A & B) == A`.
7. `A <= B` khi và chỉ khi `not (A - B)`.
8. `len(A | B) == len(A) + len(B) - len(A & B)`.

```python
def check_set_laws(a, b):
    assert (a | b) == (b | a)
    assert (a & b) == (b & a)
    assert (a | a) == a
    assert (a & a) == a
    assert (a - a) == set()
    assert (a - b).isdisjoint(b)
    assert ((a - b) | (a & b)) == a
    assert (a <= b) == (not (a - b))
    assert len(a | b) == len(a) + len(b) - len(a & b)


check_set_laws({1, 2, 3, 5}, {3, 4, 5, 8})
check_set_laws(set(), set())
check_set_laws({1}, set())
check_set_laws({1, 2}, {1, 2})
```

**Trường hợp biên nên thử:** hai tập rỗng; một tập rỗng; hai tập bằng nhau; hai tập rời nhau; một tập con thực sự; tập có phần tử trùng ở **đầu vào trước khi chuyển thành set**; và khóa có cùng hash nhưng khác giá trị nếu tự cài bảng băm.

Nếu tự cài hash set, ngoài các tính chất trên còn phải kiểm tra **bất biến xử lý va chạm**, xóa/đánh dấu ô trống, resize, số phần tử và tính nhất quán giữa hàm hash với equality.

## 16. Quy trình lựa chọn cách biểu diễn

Khi gặp bài toán cần hợp, giao, hiệu hoặc kiểm tra tập con:

1. **Xác định ngữ nghĩa:** cần phần tử duy nhất hay cần cả số lần xuất hiện? Nếu cần tần suất, dùng multiset/map đếm.
2. **Xác định miền:** khóa là ID liên tiếp trong miền nhỏ, chuỗi hay đối tượng? Có cần thứ tự hay truy vấn khoảng?
3. **Xác định thao tác chủ đạo:** kiểm tra thành viên, giao hai tập lớn, xác định ID mới/xóa, hay liên tục thêm/xóa phần tử?
4. **Xác định mức độc lập và khả biến:** có cần snapshot, có khóa/đối tượng bị sửa, có dùng lại dữ liệu giữa nhiều thành phần không?
5. **Ước lượng độ phức tạp:** theo `a`, `b`, số lượng truy vấn, chi phí hash/so sánh và miền `u` nếu dùng bitset.
6. **Tính bộ nhớ thực:** bảng băm có capacity dự phòng, cây có node, bitset có bit đệm; kết quả giao/hợp/hiệu cũng cần chỗ nếu xây tập mới.
7. **Dùng các luật đại số để kiểm thử:** đặc biệt các trường hợp `∅`, hai tập bằng nhau, tập con thực sự và hai tập rời nhau.

Một **hash set** thường thuận tiện khi dữ liệu phân biệt, thêm/xóa nhiều và tra cứu kỳ vọng nhanh. **Dãy đã sắp xếp** phù hợp khi dữ liệu ít đổi và cần quét/giao theo thứ tự. **Cây cân bằng** phù hợp khi có yêu cầu thứ tự hay truy vấn khoảng. **Bitset** phù hợp với miền dày đặc, cố định và các phép toán hàng loạt. Không có cấu trúc tốt nhất cho mọi dữ liệu.

## 17. Bài tập tự kiểm tra

**Bài 1 — Tính bằng tay.** Cho `A = {2,4,5,7}`, `B = {1,4,6,7}`. Tính `A ∪ B`, `A ∩ B`, `A \ B`, `B \ A` và `A △ B`. Kiểm chứng công thức `|A∪B|`.

**Bài 2 — Tập con hay không?** Cho `C = {2,5}`, `A = {2,4,5,7}` và `E = ∅`. Các mệnh đề `C ⊆ A`, `C ⊂ A`, `A ⊂ A`, `E ⊆ C` và `E ⊂ E` đúng hay sai?

**Bài 3 — Phản ví dụ.** Hãy tìm hai tập hữu hạn có `|A| < |B|` nhưng `A ⊆ B` **sai**. Từ đó giải thích vì sao chỉ so kích thước không đủ để kiểm tra tập con.

**Bài 4 — Phát hiện thay đổi.** Bản trước có các ID `{10,11,15,20}`, bản mới có `{11,20,21}`. Xác định ID thêm, ID xóa và ID chung. Có thể biết ID `11` đã đổi giá trị chỉ từ hai tập ID không?

**Bài 5 — Python API.** Dùng `set` và các toán tử để kiểm tra một tập quyền `required = {"read", "write"}` có phải tập con của `granted = {"read", "export"}` không. In danh sách quyền còn thiếu theo thứ tự từ điển.

**Bài 6 — Tập có thứ tự.** Hai dãy tăng dần không trùng là `[1,3,5,8]` và `[2,3,6,8]`. Dùng hai con trỏ tính giao và giải thích vì sao mỗi con trỏ chỉ tăng, không giảm.

**Bài 7 — Bitset.** Với miền `U = {0,1,...,7}`, `A = {0,2,5}` và `B = {2,3,5}`, mã hóa bằng bitmask 8 bit. Tính mask của hợp, giao và hiệu A \ B.

**Bài 8 — Chi phí.** Nếu A có 1.000 phần tử và B có 1.000.000 phần tử trong hash set, cách nào thường hiệu quả để tính giao? Tại sao nên duyệt tập nhỏ hơn?

**Bài 9 — Map.** Hai map có cùng khóa `"user-1"` nhưng giá trị khác nhau. Việc lấy giao tập khóa trả lời điều gì và **không** trả lời điều gì? Hãy đề xuất cách phát hiện trường hợp giá trị thay đổi.

**Bài 10 — Chọn cấu trúc.** Xét hai ứng dụng: (a) xử lý tập các đỉnh có ID liên tiếp từ 0 tới 10.000.000, cần giao rất nhiều tập trạng thái; (b) lưu vài nghìn ID nằm rải rác trên miền vài tỷ ID. Hãy so sánh bitset và hash set theo chi phí bộ nhớ và thao tác.

### Gợi ý đối chiếu

- **Bài 1:** `A∪B = {1,2,4,5,6,7}`, `A∩B = {4,7}`, `A\B = {2,5}`, `B\A = {1,6}`, `A△B = {1,2,5,6}`. `|A∪B| = 4+4-2 = 6`.
- **Bài 2:** đúng, đúng, sai, đúng, sai.
- **Bài 4:** thêm `{21}`, xóa `{10,15}`, chung `{11,20}`; không đủ thông tin để biết giá trị của `11` có đổi hay không.
- **Bài 5:** không đủ quyền; tập quyền thiếu là `{"write"}`.
- **Bài 7:** `A = 0b00100101`, `B = 0b00101100`, hợp `0b00101101`, giao `0b00100100`, hiệu A \ B `0b00000001`.

## 18. Ghi nhớ

**Hợp** `A ∪ B` lấy phần tử thuộc **ít nhất một** tập; **giao** `A ∩ B` lấy phần tử thuộc **cả hai**; **hiệu** `A \ B` lấy phần tử thuộc A **nhưng không** thuộc B; **tập con** `A ⊆ B` nghĩa là **mọi phần tử A đều nằm trong B**. Quan hệ tập con **cho phép bằng nhau**, còn tập con thực sự thì không. Khi lập trình, `set` mang ngữ nghĩa **không trùng phần tử**, `map` mang thêm **giá trị theo khóa**, nên phép tập hợp trên khóa không tự giải quyết xung đột giá trị. Thời gian và bộ nhớ của các phép toán phụ thuộc vào **hash set, dãy sắp xếp, cây cân bằng hay bitset**; hãy chọn cách biểu diễn theo bất biến, loại truy vấn và đặc điểm miền dữ liệu.
