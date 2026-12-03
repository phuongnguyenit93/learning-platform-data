# Nhận biết bài toán con trùng lặp trước khi cộng chi phí

Khi phân tích một thuật toán đệ quy, ta thường biểu diễn thời gian chạy bằng cách cộng chi phí của các lời gọi con. Cách làm này phù hợp khi mỗi lời gọi giải một bài toán con riêng. Nhưng có thuật toán tạo ra cùng một bài toán con nhiều lần. Nếu tính toàn bộ các lần gọi như những công việc độc lập, ta đang mô tả đúng chi phí của phiên bản đệ quy không lưu kết quả; nếu thuật toán có thể tái sử dụng kết quả đã tính, tổng công việc có thể nhỏ hơn rất nhiều.

Hiện tượng một bài toán con xuất hiện lặp lại được gọi là **bài toán con trùng lặp** (overlapping subproblems). Nhận ra hiện tượng này giúp quyết định khi nào cần cộng chi phí của mọi lời gọi, khi nào cần đếm số trạng thái khác nhau và khi nào có thể dùng ghi nhớ kết quả (memoization) hoặc quy hoạch động (dynamic programming).

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng vòng lặp, hệ thức truy hồi, ký pháp tiệm cận, khấu hao và xác suất. Bài học này tập trung vào việc nhận diện các trạng thái được giải lặp lại, phân biệt số lần xuất hiện với số bài toán con khác nhau và xây dựng mô hình chi phí phù hợp cho từng cách cài đặt.

## 1. Cây đệ quy ghi lại số lần gọi, không chỉ số bài toán khác nhau

Một cây đệ quy mô tả mỗi lần gọi hàm như một nút. Nếu hai nhánh gọi hàm với cùng một trạng thái, cây vẫn có hai nút riêng vì chương trình thực hiện hai lời gọi riêng biệt.

Ví dụ, số Fibonacci được định nghĩa bởi:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)
\]

Mã đệ quy trực tiếp:

```python
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
```

Khi tính `fib(5)`, cây lời gọi có dạng:

```text
fib(5)
├── fib(4)
│   ├── fib(3)
│   │   ├── fib(2)
│   │   └── fib(1)
│   └── fib(2)
└── fib(3)
    ├── fib(2)
    └── fib(1)
```

Trạng thái `fib(3)` xuất hiện hai lần; `fib(2)` xuất hiện ba lần. Phiên bản trên không ghi nhớ kết quả nên mỗi lần xuất hiện đều tính lại. Vì vậy, khi phân tích đúng chương trình này, phải tính chi phí của tất cả các nút trong cây, kể cả các trạng thái trùng nhau.

Điểm cần phân biệt là **số lần xuất hiện của lời gọi** và **số trạng thái khác nhau**. Hai đại lượng này có thể chênh lệch rất lớn.

## 2. Khi nào hai lời gọi là cùng một bài toán con?

Hai lời gọi là cùng một bài toán con nếu chúng yêu cầu giải cùng một trạng thái và kết quả của trạng thái đó có thể dùng thay thế cho nhau. Trạng thái thường được xác định bởi các tham số của hàm, nhưng đôi khi còn phụ thuộc vào dữ liệu hoặc ngữ cảnh bên ngoài.

Với Fibonacci, trạng thái chỉ là số nguyên `n`. Mọi lời gọi `fib(3)` đều cần cùng một giá trị `F(3)`, nên kết quả có thể được tái sử dụng.

Với bài toán xử lý đoạn mảng, trạng thái có thể là cặp chỉ số `(left, right)`. Hai lời gọi có cùng độ dài đoạn nhưng khác vị trí thường là hai bài toán con khác nhau vì chúng chứa dữ liệu khác nhau. Chỉ so sánh kích thước không đủ để kết luận hai trạng thái trùng lặp.

Với quy hoạch động trên chuỗi, trạng thái có thể gồm `(i, j)` biểu thị hai vị trí đang xét. Với bài toán ba lô, trạng thái có thể gồm `(i, capacity)` biểu thị đã xét đến vật thứ `i` và sức chứa còn lại. Nếu bỏ sót một tham số ảnh hưởng đến kết quả, việc dùng chung cache có thể trả về đáp án sai.

Một trạng thái có thể dùng làm khóa memoization khi:

- Nó chứa đủ thông tin để xác định bài toán con và kết quả của nó.
- Cùng một trạng thái luôn có cùng kết quả trong phạm vi một lần tính toán.
- Kết quả không phụ thuộc vào biến thay đổi bên ngoài mà khóa trạng thái không ghi nhận, chẳng hạn biến toàn cục hoặc ngữ cảnh chưa đưa vào tham số.

## 3. Bài toán con trùng lặp khác với nhiều bài toán con cùng kích thước

Một thuật toán có thể tạo ra nhiều bài toán con cùng kích thước nhưng không trùng trạng thái. Ngược lại, một trạng thái có thể được gọi lại từ nhiều nhánh khác nhau.

| Tình huống | Có nhất thiết trùng bài toán con? | Lý do |
|---|---|---|
| Hai đoạn mảng khác nhau, cùng độ dài | Không | Dữ liệu trong hai đoạn có thể khác nhau |
| Hai lời gọi `fib(4)` | Có | Cùng cần tính một giá trị Fibonacci |
| Hai trạng thái DP có cùng `i` nhưng khác sức chứa | Không | Tham số sức chứa ảnh hưởng kết quả |
| Hai lời gọi cùng cặp `(i, capacity)` trong bài toán ba lô | Có, nếu dữ liệu và quy tắc không đổi | Cùng biểu diễn một trạng thái |
| Hai nhánh gọi cùng một hàm với đối số bằng nhau nhưng hàm đọc biến toàn cục thay đổi | Chưa chắc | Trạng thái thực tế còn phụ thuộc biến toàn cục |

Vì vậy, hãy định nghĩa trạng thái trước khi đếm. Nếu chỉ gom các lời gọi theo kích thước `n`, ta có thể gộp nhầm những bài toán con khác nhau. Nếu bỏ qua các lời gọi có cùng trạng thái, ta có thể không nhận ra cơ hội tái sử dụng kết quả.

## 4. Chi phí của Fibonacci đệ quy trực tiếp

Với phiên bản không lưu kết quả, mỗi lời gọi `fib(n)` khi `n ≥ 2` tạo hai lời gọi con. Thời gian chạy thỏa mãn:

\[
T(n)=T(n-1)+T(n-2)+\Theta(1)
\]

Đây là hệ thức cho **số lần xuất hiện của lời gọi**, không phải số trạng thái Fibonacci khác nhau. Số lần gọi tăng theo hàm mũ; cận chặt có dạng:

\[
T(n)=\Theta(\varphi^n)
\]

trong đó `φ = (1 + √5)/2` là tỷ lệ vàng. Trực giác là mỗi lời gọi tạo thêm hai nhánh, và nhiều trạng thái như `fib(n-2)`, `fib(n-3)` bị tính lại từ các nhánh khác nhau.

Trong khi đó, chỉ có `n + 1` trạng thái khác nhau là `fib(0), fib(1), ..., fib(n)`. Khoảng cách giữa số lời gọi theo cây và số trạng thái khác nhau chính là cơ hội để tối ưu.

## 5. Ghi nhớ kết quả để không tính lại trạng thái

Memoization lưu kết quả của một trạng thái sau lần tính đầu tiên. Khi trạng thái đó được yêu cầu lần nữa, thuật toán tra cứu và trả về kết quả đã lưu.

```python
from functools import lru_cache

@lru_cache(maxsize=None)
def fib_memo(n):
    if n <= 1:
        return n
    return fib_memo(n - 1) + fib_memo(n - 2)
```

Với phiên bản này, mỗi trạng thái `n` chỉ được tính mới một lần. Những lần gọi lặp lại chỉ thực hiện thao tác tra cứu cache. Có `n + 1` trạng thái từ `0` đến `n`, mỗi trạng thái cần một lượng công việc hằng số ngoài các lời gọi con, nên thời gian là `O(n)` nếu tra cứu cache có chi phí kỳ vọng `O(1)`.

Bộ nhớ cache cần `O(n)` mục. Độ sâu đệ quy lớn nhất cũng là `O(n)`, nên stack vẫn cần `O(n)` trong môi trường không tối ưu lời gọi đuôi. Memoization giảm mạnh thời gian tính toán nhưng không tự động giảm độ sâu đệ quy.

## 6. Đếm số trạng thái và số chuyển tiếp

Khi có bài toán con trùng lặp, một cách phân tích hữu ích là xem mỗi trạng thái khác nhau như một nút của đồ thị phụ thuộc:

- Một nút đại diện cho một trạng thái cần giải.
- Một cạnh từ trạng thái `s` đến trạng thái `t` biểu diễn việc tính `s` cần kết quả của `t`.
- Các cạnh thể hiện những chuyển tiếp mà thuật toán thực hiện.

Nếu đồ thị phụ thuộc không có chu trình (DAG), ta có thể tính mỗi trạng thái một lần theo thứ tự phù hợp. Với memoization, thứ tự được tạo ra bởi đệ quy; với quy hoạch động từ dưới lên, ta chọn thứ tự tính toán sao cho mọi trạng thái phụ thuộc đã có kết quả.

Gọi:

- `S` là số trạng thái khác nhau thực sự được tính.
- `E` là tổng số chuyển tiếp được xét khi tính các trạng thái.
- `c(s)` là chi phí xử lý riêng trạng thái `s`, không tính chi phí của các trạng thái phụ thuộc.

Một mô hình tổng quát cho cách tính có lưu kết quả là:

\[
T = O\left(\sum_{s\in S} c(s) + E\right)
\]

Nếu mỗi trạng thái có tối đa `d` chuyển tiếp và chi phí xử lý ngoài chuyển tiếp là hằng số, ta có cận `O(Sd)`. Nếu `d` bị chặn bởi một hằng số, thời gian là `O(S)`. Công thức này giả định mỗi trạng thái được tính một lần và chi phí tra cứu/lưu cache được tính trong mô hình phù hợp.

Đếm `S` và `E` thường chính xác hơn việc chỉ nhìn số nhánh trong một lời gọi. Số lần gọi có thể lớn, nhưng số trạng thái được tính mới chỉ bằng số nút khác nhau trong đồ thị phụ thuộc.

## 7. Ví dụ: số đường đi trên lưới

Xét lưới có `r` hàng và `c` cột. Bắt đầu ở ô trên cùng bên trái, mỗi bước chỉ được đi sang phải hoặc đi xuống. Gọi `ways(i, j)` là số cách đi từ ô `(i, j)` đến ô đích `(r-1, c-1)`.

Trạng thái có thể được định nghĩa:

\[
ways(i,j)=ways(i+1,j)+ways(i,j+1)
\]

với điều kiện biên: nếu vượt ra ngoài lưới thì có `0` cách; nếu đang ở ô đích thì có `1` cách.

```python
def paths(i, j, rows, cols):
    if i >= rows or j >= cols:
        return 0
    if i == rows - 1 and j == cols - 1:
        return 1
    return paths(i + 1, j, rows, cols) + paths(i, j + 1, rows, cols)
```

Nhiều đường đi khác nhau có thể cùng đến một ô `(i, j)`. Phiên bản đệ quy trực tiếp sẽ giải lại trạng thái đó từ nhiều nhánh. Tuy nhiên, số trạng thái hợp lệ chỉ là `r × c`. Với memoization:

```python
def paths_memo(rows, cols):
    memo = {}

    def solve(i, j):
        if i >= rows or j >= cols:
            return 0
        if i == rows - 1 and j == cols - 1:
            return 1
        if (i, j) not in memo:
            memo[(i, j)] = solve(i + 1, j) + solve(i, j + 1)
        return memo[(i, j)]

    return solve(0, 0)
```

Mỗi ô trong lưới được tính tối đa một lần và mỗi ô xét tối đa hai chuyển tiếp. Do đó, thời gian là `O(rc)` và bộ nhớ cache là `O(rc)`, chưa kể stack đệ quy có độ sâu tối đa `O(r+c)`.

## 8. Memoization và quy hoạch động từ dưới lên

Hai cách thường dùng để tận dụng bài toán con trùng lặp là:

**Memoization (top-down):** giữ cấu trúc đệ quy ban đầu, nhưng lưu kết quả theo trạng thái. Chỉ tính những trạng thái thực sự được truy cập. Cách này thường dễ viết khi đã có định nghĩa đệ quy.

**Tabulation (bottom-up):** xây dựng bảng kết quả theo thứ tự từ trạng thái cơ sở đến trạng thái lớn hơn. Mỗi trạng thái được tính một lần sau khi các trạng thái phụ thuộc đã sẵn sàng. Cách này tránh chi phí stack đệ quy và có thể tối ưu bộ nhớ nếu chỉ cần giữ một số lớp trạng thái.

Ví dụ Fibonacci từ dưới lên:

```python
def fib_bottom_up(n):
    if n <= 1:
        return n

    prev2, prev1 = 0, 1
    for _ in range(2, n + 1):
        current = prev1 + prev2
        prev2, prev1 = prev1, current
    return prev1
```

Phiên bản này tính mỗi giá trị một lần, có thời gian `O(n)` và chỉ dùng `O(1)` bộ nhớ phụ theo mô hình số nguyên có kích thước cố định. Với số nguyên độ chính xác tùy ý, kích thước bit của các giá trị vẫn tăng theo `n`, nên chi phí số học và bộ nhớ bit cần được tính riêng.

## 9. Khi nào không thể gộp các lời gọi trùng hình thức?

Không phải mọi lời gọi có cùng tham số hiển thị đều an toàn để dùng chung kết quả. Hàm có thể phụ thuộc vào trạng thái ẩn:

```python
limit = 10

def count_from(x):
    if x >= limit:
        return 0
    return 1 + count_from(x + 1)
```

Nếu `limit` thay đổi giữa các lần gọi hoặc giữa các lần sử dụng cache, kết quả `count_from(x)` còn phụ thuộc vào `limit`. Khóa cache chỉ chứa `x` là chưa đầy đủ. Muốn tái sử dụng an toàn, cần đưa `limit` vào trạng thái hoặc bảo đảm nó bất biến trong suốt thời gian cache còn hiệu lực.

Tương tự, nếu hàm đọc thời gian hiện tại, dữ liệu mạng, tệp có thể thay đổi hoặc trạng thái ngẫu nhiên, cùng các tham số không nhất thiết tạo cùng kết quả. Memoization phù hợp nhất khi bài toán con có kết quả xác định bởi trạng thái được mô tả đầy đủ.

## 10. Chi phí của cache và giới hạn bộ nhớ

Memoization tránh tính lại nhưng phải trả chi phí lưu và tra cứu kết quả. Khi số trạng thái lớn, cache có thể chiếm nhiều bộ nhớ hơn khả năng hệ thống. Cần phân biệt:

- **Số trạng thái có thể có:** toàn bộ miền trạng thái theo định nghĩa bài toán.
- **Số trạng thái thực sự được thăm:** những trạng thái được truy cập trong lần chạy.
- **Kích thước mỗi kết quả:** một số nguyên, một chuỗi, một mảng hoặc cấu trúc lớn.
- **Chi phí khóa và tra cứu:** có thể phụ thuộc độ dài khóa hoặc cách cài đặt bảng băm.

Nếu top-down chỉ thăm một phần nhỏ miền trạng thái, memoization có thể tiết kiệm công việc so với việc điền toàn bộ bảng bottom-up. Nếu gần như mọi trạng thái đều cần, tabulation có thể tránh overhead lời gọi đệ quy và quản lý bộ nhớ rõ ràng hơn.

Trong một số bài toán, bảng DP có `O(n²)` trạng thái nhưng mỗi trạng thái chỉ cần phụ thuộc vào hàng trước. Khi đó, có thể chỉ giữ hai hàng để giảm bộ nhớ từ `O(n²)` xuống `O(n)`, miễn là không cần truy vết lại toàn bộ quyết định hoặc kết quả cũ.

## 11. Cách phân tích một thuật toán có khả năng trùng lặp

Khi thấy một hàm đệ quy gọi nhiều nhánh, hãy kiểm tra theo trình tự:

1. **Định nghĩa trạng thái.** Những tham số nào xác định đầy đủ một bài toán con?
2. **Vẽ vài tầng cây lời gọi.** Tìm các trạng thái xuất hiện ở nhiều nhánh.
3. **Tách số lần gọi và số trạng thái khác nhau.** Đếm số nút trong cây và số khóa trạng thái duy nhất.
4. **Kiểm tra khả năng tái sử dụng.** Cùng trạng thái có luôn cho cùng kết quả không? Có phụ thuộc dữ liệu hoặc biến ngoài nào chưa được đưa vào khóa không?
5. **Lập mô hình cho phiên bản thực thi.** Không cache thì cộng chi phí mọi lần gọi; có memoization thì tính mỗi trạng thái mới một lần cộng chi phí tra cứu/chuyển tiếp.
6. **Đếm chuyển tiếp.** Với mỗi trạng thái, xác định số trạng thái phụ thuộc cần xét.
7. **Tính bộ nhớ.** Gồm cache, stack, dữ liệu trung gian và kích thước thực tế của mỗi kết quả.

Nếu không có trạng thái trùng lặp hoặc không thể tái sử dụng kết quả, memoization không làm giảm đáng kể số phép tính và còn thêm overhead lưu trữ. Nếu trạng thái trùng lặp nhiều, việc tính mỗi trạng thái một lần có thể biến thuật toán tăng theo hàm mũ thành thuật toán đa thức.

## 12. Những lỗi thường gặp

- **Gộp mọi lời gọi cùng kích thước:** hai đoạn dữ liệu có cùng độ dài chưa chắc là cùng bài toán con.
- **Chỉ đếm trạng thái khác nhau cho mã không có cache:** phiên bản đệ quy trực tiếp vẫn thực hiện mọi lần gọi trong cây.
- **Đếm cả mọi lần gọi sau khi đã memoize:** cache hit không giải lại trạng thái; cần phân biệt lời gọi tra cứu với trạng thái tính mới.
- **Định nghĩa khóa trạng thái thiếu tham số:** có thể tái sử dụng kết quả sai nếu bỏ sót dữ liệu ảnh hưởng đáp án.
- **Bỏ qua chi phí chuyển tiếp:** mỗi trạng thái có thể phải duyệt nhiều trạng thái phụ thuộc, nên thời gian không chỉ bằng số trạng thái.
- **Đánh đồng thời gian với bộ nhớ:** memoization có thể giảm thời gian nhưng tăng bộ nhớ cache; stack đệ quy cũng có thể vẫn sâu.
- **Giả định memoization luôn tốt hơn:** nếu hầu như không có trạng thái trùng lặp, cache có thể chỉ tạo thêm chi phí.

Trước khi cộng chi phí các lời gọi đệ quy, hãy xác định chúng là những bài toán con khác nhau hay nhiều lần xuất hiện của cùng một trạng thái. Với phiên bản không lưu kết quả, mọi lần gọi đều phải được tính. Với memoization hoặc quy hoạch động, có thể đếm số trạng thái khác nhau và số chuyển tiếp được xử lý. Sự phân biệt này là cơ sở để xây dựng hệ thức truy hồi đúng và đánh giá chính xác lợi ích cũng như chi phí bộ nhớ của việc tái sử dụng kết quả.
