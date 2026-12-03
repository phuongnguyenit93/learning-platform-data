# DSU: hợp theo hạng, nén đường đi và chi phí cả chuỗi

Disjoint Set Union (DSU), còn gọi là Union-Find, duy trì một tập phần tử được chia thành các nhóm rời nhau. Cấu trúc hỗ trợ hai thao tác chính: tìm đại diện của nhóm chứa một phần tử và hợp nhất hai nhóm. Nếu cài đặt bằng cây có gốc, một thao tác tìm có thể phải đi qua nhiều nút cha. Hai kỹ thuật **hợp theo hạng** (union by rank) và **nén đường đi** (path compression) phối hợp để làm các cây thấp và ngày càng phẳng.

Khi kết hợp cả hai kỹ thuật, một chuỗi gồm `m` thao tác trên `n` phần tử có tổng chi phí khấu hao thường được chặn bởi `O(n + m α(n))`, trong đó `α(n)` là hàm nghịch đảo Ackermann và tăng cực chậm. Cận này mô tả chi phí của cả chuỗi thao tác; nó không khẳng định mọi thao tác riêng lẻ đều tốn `O(α(n))` trong trường hợp xấu nhất.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, cấu trúc dữ liệu và phân tích khấu hao. Bài học này giải thích cách DSU tổ chức các tập hợp, cách hai kỹ thuật tối ưu duy trì cấu trúc cây và cách diễn giải đúng cận chi phí trên toàn bộ chuỗi thao tác.

## 1. Bài toán tập hợp rời nhau

Giả sử có `n` phần tử, ban đầu mỗi phần tử thuộc một tập riêng. DSU cần hỗ trợ:

- `MAKE-SET(x)`: tạo một tập chỉ chứa `x`.
- `FIND(x)`: trả về đại diện của tập chứa `x`.
- `UNION(x, y)`: hợp nhất tập chứa `x` với tập chứa `y`.

Hai phần tử `x` và `y` thuộc cùng một tập khi và chỉ khi `FIND(x) == FIND(y)`. Nếu hai phần tử đã cùng tập, `UNION` không cần thay đổi cấu trúc.

DSU được dùng trong thuật toán Kruskal để xây dựng cây khung nhỏ nhất, kiểm tra hai đỉnh có nằm trong cùng thành phần liên thông hay không, xử lý các phép hợp nhất nhóm và một số bài toán phân hoạch động theo chuỗi sự kiện.

## 2. Biểu diễn các tập hợp bằng cây

Một cách cài đặt phổ biến biểu diễn mỗi tập hợp bằng một cây có gốc. Mỗi phần tử lưu chỉ số nút cha trong mảng `parent`:

- Nếu `parent[x] == x`, `x` là gốc và cũng là đại diện của tập.
- Nếu `parent[x] != x`, ta đi lên nút cha `parent[x]`.
- Lặp lại cho đến khi gặp gốc.

Khởi tạo `n` phần tử:

```python
parent = list(range(n))
```

Mỗi phần tử ban đầu là gốc của cây một nút. `FIND(x)` đi theo các liên kết cha để tìm gốc. `UNION(x,y)` tìm hai gốc rồi gắn một cây vào cây kia.

Nếu không kiểm soát cách gắn cây, một chuỗi hợp nhất có thể tạo thành cây dạng dây chuyền. Khi đó, `FIND` trên một nút ở cuối dây chuyền có thể phải đi qua `Θ(n)` liên kết.

## 3. Vì sao cần hợp theo hạng?

Hợp theo hạng giữ cho cây không trở nên quá cao khi hợp nhất. Mỗi gốc có một giá trị `rank`, ban đầu bằng `0`. Khi hợp hai cây:

1. Nếu hạng hai gốc khác nhau, gắn gốc có hạng thấp hơn làm con của gốc có hạng cao hơn.
2. Nếu hạng bằng nhau, chọn một gốc làm con của gốc kia và tăng hạng của gốc mới thêm `1`.

Mã giả:

```python
def union_roots(rx, ry):
    if rank[rx] < rank[ry]:
        parent[rx] = ry
    elif rank[rx] > rank[ry]:
        parent[ry] = rx
    else:
        parent[ry] = rx
        rank[rx] += 1
```

Hạng không phải lúc nào cũng bằng chiều cao hiện tại của cây. Sau khi nén đường đi, chiều cao thực tế có thể giảm nhưng hạng không giảm. Hạng là một nhãn cấu trúc được duy trì theo quy tắc hợp nhất và dùng để chứng minh giới hạn chiều cao.

### Bất biến quan trọng của hạng

Với hợp theo hạng, một gốc có hạng `r` đại diện cho một cây chứa ít nhất `2^r` phần tử. Lý do:

- Ban đầu, mỗi cây có một phần tử và hạng `0`, nên kích thước ít nhất là `2^0 = 1`.
- Hạng chỉ tăng khi hợp hai cây có cùng hạng `r`.
- Mỗi cây khi đó có ít nhất `2^r` phần tử; sau khi hợp, cây mới có ít nhất `2^(r+1)` phần tử và hạng tăng lên `r+1`.

Vì toàn bộ chỉ có `n` phần tử:

\[
2^r\leq n\quad\Longrightarrow\quad r\leq\lfloor\log_2 n\rfloor
\]

Do hạng của gốc chặn chiều cao của cây, chiều cao mỗi cây luôn là `O(log n)` khi chỉ dùng hợp theo hạng. Vì vậy, `FIND` có cận xấu nhất `O(log n)` trước khi xét lợi ích của nén đường đi.

## 4. Nén đường đi trong thao tác FIND

Nén đường đi làm phẳng cây mỗi khi tìm đại diện. Khi `FIND(x)` đi từ `x` lên gốc, ta cập nhật các nút đã đi qua để chúng trỏ trực tiếp đến gốc đó.

Ví dụ, trước khi tìm:

```text
        r
        |
        a
        |
        b
        |
        x
```

Sau `FIND(x)` có nén đường đi:

```text
        r
      / | \
     a  b  x
```

Lần tìm tiếp theo từ `x`, `a` hoặc `b` sẽ đi qua ít liên kết hơn. Nén đường đi không làm thay đổi đại diện của tập và không làm thay đổi quan hệ các phần tử thuộc cùng tập.

Một cài đặt đệ quy thường gặp:

```python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
```

Sau lời gọi đệ quy tìm gốc, phép gán `parent[x] = ...` làm cho `x` trỏ thẳng đến gốc. Các lời gọi trên đường đi cũng lần lượt cập nhật cha của chúng khi quay lui.

Có thể viết phiên bản lặp hai lượt để tránh dùng stack đệ quy:

```python
def find(x):
    root = x
    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next_x = parent[x]
        parent[x] = root
        x = next_x

    return root
```

Lượt đầu tìm gốc; lượt thứ hai cập nhật mọi nút trên đường đi để trỏ trực tiếp đến gốc.

## 5. Kết hợp hợp theo hạng và nén đường đi

Hai kỹ thuật giải quyết hai phần bổ sung cho nhau:

- **Hợp theo hạng** kiểm soát cách cây phát triển khi hai tập được hợp nhất.
- **Nén đường đi** làm các đường đi được sử dụng trở nên ngắn hơn sau mỗi thao tác tìm.

Khi dùng đồng thời, cận khấu hao của một chuỗi thao tác giảm từ mức `O(log n)` cho mỗi thao tác khi chỉ hợp theo hạng xuống mức nghịch đảo Ackermann rất nhỏ.

Cài đặt đầy đủ:

```python
class DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x):
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, x, y):
        rx = self.find(x)
        ry = self.find(y)

        if rx == ry:
            return False

        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx

        self.parent[ry] = rx
        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1

        return True

    def connected(self, x, y):
        return self.find(x) == self.find(y)
```

Trong `union`, hai đại diện được tìm trước. Nếu chúng khác nhau, gốc có hạng thấp hơn được gắn vào gốc có hạng cao hơn. Khi hai hạng bằng nhau, hạng của gốc mới tăng đúng một đơn vị. Việc gắn nút gốc không làm thay đổi hạng của những nút không còn là gốc.

## 6. Phân tích khi chỉ dùng hợp theo hạng

Từ bất biến `2^r ≤ n`, hạng lớn nhất không vượt `log₂ n`. Chiều cao cây vì vậy là `O(log n)`. Một thao tác `FIND` có thể đi từ nút sâu nhất lên gốc qua `O(log n)` liên kết.

Một thao tác `UNION` thực hiện hai lần `FIND` và một số phép so sánh/gán hằng số, nên cũng có cận `O(log n)` trong trường hợp xấu nhất. Nếu có `m` thao tác sau khi khởi tạo, cách cài đặt chỉ dùng hợp theo hạng có cận tổng đơn giản:

\[
O(n+m\log n)
\]

Đây là cải thiện so với cách gắn cây tùy ý có thể tạo chiều cao `Θ(n)`. Tuy nhiên, cận logarithm vẫn chưa phản ánh lợi ích tích lũy khi nhiều thao tác tìm lặp lại trên cùng cấu trúc.

## 7. Chi phí của cả chuỗi khi có nén đường đi

Khi kết hợp hợp theo hạng và nén đường đi, phân tích không chỉ xét chiều cao cây ở một thời điểm. Mỗi thao tác `FIND` có thể đi qua nhiều nút, nhưng sau đó các nút trên đường đi được nối gần hơn với gốc. Một nút có thể bị đi qua trong một số lần tìm, song cấu trúc ngày càng phẳng làm các lần tìm tiếp theo rẻ hơn.

Phân tích khấu hao gom chi phí của nhiều thao tác thành một chuỗi. Với `n` phần tử và `m` thao tác `FIND`/`UNION` sau khởi tạo, cận thường được viết:

\[
T(n,m)=O(n+m\,\alpha(n))
\]

Trong đó:

- `O(n)` là chi phí khởi tạo `n` phần tử.
- Mỗi `UNION` thực hiện tối đa hai lần tìm đại diện cùng một số thao tác hằng số.
- `α(n)` là hàm nghịch đảo Ackermann, xuất hiện trong cận tổng của chuỗi thao tác nhờ sự phối hợp giữa hạng và nén đường đi.

Một cách phát biểu tương đương thường dùng là chi phí khấu hao `O(α(n))` cho mỗi thao tác sau khi tính riêng chi phí khởi tạo. Nếu ký hiệu `m` bao gồm cả thao tác tạo tập ban đầu, có thể gộp các hạng trong một biểu thức tương ứng. Các tài liệu có thể dùng biến thể nghịch đảo Ackermann hai tham số hoặc một quy ước khác; các dạng phổ biến có cùng ý nghĩa thực tế là hàm tăng cực chậm.

## 8. Hàm nghịch đảo Ackermann tăng chậm đến mức nào?

Hàm Ackermann là một hàm tăng cực nhanh được xây dựng bằng đệ quy nhiều tầng. Hàm nghịch đảo Ackermann `α(n)` đo số tầng rất nhỏ cần thiết để đạt một giá trị cỡ `n`. Vì hàm gốc tăng cực nhanh, hàm nghịch đảo tăng cực chậm.

Một quy ước minh họa cho hàm Ackermann-Péter là:

\[
A(0,j)=j+1
\]

\[
A(i+1,0)=A(i,1)
\]

\[
A(i+1,j+1)=A(i,A(i+1,j))
\]

Ta có thể định nghĩa một biến thể nghịch đảo bằng:

\[
\alpha(n)=\min\{k\geq 1:A(k,k)\geq n\}
\]

Định nghĩa chính xác trong các chứng minh DSU có thể dùng một họ hàm Ackermann và nghịch đảo hai tham số khác. Do đó, giá trị nhỏ cụ thể của `α(n)` có thể khác theo quy ước. Nhưng mọi biến thể chuẩn đều tăng chậm đến mức rất nhỏ với kích thước dữ liệu có thể xử lý trong thực tế.

Điều cần nhớ:

- `α(n)` không phải hằng số về mặt toán học; nó vẫn tăng không giới hạn khi `n` tiến tới vô hạn.
- Với kích thước thực tế, giá trị của nó thường chỉ là một số rất nhỏ.
- Không nên thay `α(n)` bằng `1` trong một chứng minh tiệm cận tổng quát chỉ vì nó nhỏ trong các ví dụ thông thường.

## 9. Vì sao đây là phân tích khấu hao, không phải kỳ vọng?

Chi phí khấu hao và chi phí kỳ vọng đều có thể tạo ra một con số trung bình nhỏ cho thao tác, nhưng chúng dựa trên lập luận khác nhau.

**Phân tích khấu hao** xét tổng chi phí của một chuỗi thao tác hợp lệ. Nó không cần giả định các thao tác được chọn ngẫu nhiên. Một thao tác riêng lẻ có thể tốn `O(log n)` hoặc nhiều hơn mức khấu hao, nhưng tổng chi phí của chuỗi vẫn bị chặn bởi `O(n + m α(n))`.

**Phân tích kỳ vọng** lấy trung bình theo một phân phối xác suất, chẳng hạn ngẫu nhiên nội tại của thuật toán hoặc phân phối đầu vào. Cận kỳ vọng cần nêu rõ nguồn ngẫu nhiên.

DSU với hợp theo hạng và nén đường đi là một cấu trúc dữ liệu tất định. Cận nghịch đảo Ackermann là cận khấu hao cho chuỗi thao tác; không cần giả định thao tác hoặc đầu vào được chọn ngẫu nhiên.

## 10. Một thao tác riêng lẻ có thể đắt hơn cận khấu hao

Không được diễn giải `O(α(n))` như một cận worst-case cho từng lần gọi `FIND`. Trước khi đường đi được nén, một lần tìm có thể phải đi qua nhiều mức của cây. Với hợp theo hạng, chiều cao cây bị chặn bởi `O(log n)`, vì vậy cận worst-case đơn giản cho một lần `FIND` vẫn có thể là `O(log n)`.

Sau khi một đường đi được nén, các lần tìm sau trên những nút đó thường rẻ hơn. Phân tích khấu hao tính đến sự cải thiện này trên toàn chuỗi. Nói cách khác:

- **Worst-case của một thao tác:** chi phí lớn nhất của một lần chạy riêng lẻ trong trạng thái cấu trúc có thể có.
- **Amortized cost:** giới hạn trung bình theo chuỗi, được chứng minh bằng tổng chi phí hoặc phương pháp thế năng.
- **Expected cost:** trung bình theo một phân phối xác suất.

Đây là ba khái niệm khác nhau và không thể thay thế cho nhau.

## 11. Trực giác của chứng minh khấu hao

Chứng minh đầy đủ cận nghịch đảo Ackermann khá kỹ thuật. Ở mức định hướng, có thể hiểu qua hai tính chất:

1. **Hạng tăng có kiểm soát.** Một nút chỉ có thể đạt hạng cao nếu cây chứa nó đã được hợp với các cây có hạng tương ứng; vì vậy số nút ở hạng `r` cần tăng ít nhất theo cấp số nhân.
2. **Nén đường đi làm tiến triển qua các mức hạng.** Khi `FIND` đi qua các nút rồi nén chúng về gốc, các lần tìm sau không phải trả lại toàn bộ chi phí trên cùng đường đi. Các nút được phân nhóm theo những khoảng hạng tăng rất nhanh; số nhóm cần đi qua bị chặn bởi hàm nghịch đảo Ackermann.

Phương pháp thế năng có thể gán một đại lượng tiềm năng cho cấu trúc để ghi nhận phần lợi ích do các liên kết cha đã được rút ngắn. Một thao tác có chi phí thực tế lớn có thể làm giảm thế năng, bù lại một phần chi phí của nó. Tổng chi phí khấu hao được chặn bằng tổng chi phí thực tế cộng phần thay đổi thế năng.

Điểm quan trọng không phải ghi nhớ từng bước chứng minh, mà là hiểu vì sao không thể phân tích mỗi lần `FIND` độc lập rồi nhân cận `O(log n)` cho toàn bộ chuỗi: cách đó bỏ qua việc các lần tìm trước làm cấu trúc rẻ hơn cho các lần tìm sau.

## 12. Ví dụ sử dụng DSU trong Kruskal

Thuật toán Kruskal sắp xếp các cạnh theo trọng số tăng dần, rồi lần lượt thêm cạnh nếu hai đầu mút hiện nằm trong hai thành phần khác nhau. DSU giúp kiểm tra và hợp nhất các thành phần:

```python
def kruskal(n, edges):
    dsu = DSU(n)
    total_weight = 0
    chosen = []

    for weight, u, v in sorted(edges):
        if dsu.union(u, v):
            total_weight += weight
            chosen.append((u, v))
            if len(chosen) == n - 1:
                break

    return total_weight, chosen
```

Với `V` đỉnh và `E` cạnh:

- Sắp xếp cạnh tốn `O(E log E)` trong mô hình so sánh.
- Khởi tạo DSU tốn `O(V)`.
- Có tối đa `E` lần thử hợp nhất; mỗi lần gồm hai thao tác tìm và một thao tác cập nhật hằng số.
- Tổng chi phí DSU là `O(V + E α(V))` theo cận khấu hao.

Vì `α(V)` tăng rất chậm và thường nhỏ, chi phí sắp xếp thường chi phối tổng thời gian Kruskal. Nhưng trong phân tích tổng thể, vẫn cần nêu cả chi phí DSU và điều kiện của cận.

## 13. Bộ nhớ của DSU

DSU dùng hai mảng `parent` và `rank`, mỗi mảng có `n` phần tử. Vì vậy, bộ nhớ cấu trúc là:

\[
M(n)=\Theta(n)
\]

Nếu dùng `size` thay cho `rank`, mảng `size` cũng có `n` phần tử và bậc bộ nhớ không đổi. Phiên bản `FIND` đệ quy sử dụng stack theo độ sâu đường đi; với hợp theo hạng, độ sâu trước khi nén bị chặn bởi `O(log n)`. Phiên bản lặp tránh phần stack này và vẫn giữ bộ nhớ cấu trúc `Θ(n)`.

Nén đường đi cập nhật các phần tử trong mảng `parent` tại chỗ, không cần tạo một bản sao cây mới. Vì vậy, nó cải thiện chi phí tìm kiếm mà không làm tăng bậc bộ nhớ phụ.

## 14. Những lỗi thường gặp

- **Chỉ dùng `FIND` rồi hợp theo thứ tự tùy ý:** có thể tạo cây rất cao; cần hợp theo hạng hoặc kích thước.
- **Coi rank luôn bằng chiều cao hiện tại:** nén đường đi làm chiều cao giảm nhưng rank không giảm.
- **Tăng rank sau mọi lần hợp:** chỉ tăng khi hai gốc có rank bằng nhau.
- **Gắn gốc cao hơn dưới gốc thấp hơn:** làm mất bảo đảm chiều cao logarithm của union by rank.
- **Nén đường đi nhưng không trả về gốc:** `FIND` phải trả đại diện của toàn bộ tập, không phải nút trung gian.
- **Nghĩ mọi thao tác có worst-case `O(α(n))`:** đây là cận khấu hao cho chuỗi; một thao tác riêng lẻ vẫn có thể tốn `O(log n)`.
- **Gọi cận là expected time:** kết quả DSU chuẩn là cận khấu hao tất định, không dựa vào lựa chọn ngẫu nhiên.
- **Bỏ qua khởi tạo:** với `n` phần tử, cần tính `O(n)` thao tác tạo tập ban đầu.
- **Dùng α(n) như hằng số toán học:** hàm vẫn không bị chặn, dù rất nhỏ trong phạm vi thực tế.

Khi phân tích DSU, hãy bắt đầu từ biểu diễn cây và xác định chi phí của `FIND` và `UNION`. Hợp theo hạng giới hạn chiều cao cây; nén đường đi làm các lần tìm sau ngắn hơn. Cận `O(n + m α(n))` mô tả tổng chi phí của cả chuỗi thao tác sau khi tính chi phí khởi tạo, nên cần được diễn giải như một bảo đảm khấu hao. Đây là ví dụ điển hình cho việc phân tích chuỗi thao tác thay vì đánh giá từng thao tác một cách tách rời.
