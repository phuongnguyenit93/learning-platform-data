# Kiểm thử giao diện thư viện cây và đồ thị cá nhân qua nhiều bộ dữ liệu liên tiếp

Một đoạn Fenwick, BFS, DSU hoặc xử lý cây có thể cho đáp án đúng khi được chạy riêng, nhưng hỏng khi đối tượng được dùng lại. Những lỗi như cây tổng còn dữ liệu cũ, danh sách kề chưa rỗng, mảng cha từ lượt BFS trước hoặc biến `n` dùng chung giữa hai đối tượng thường chỉ lộ khi kiểm tra qua nhiều lần gọi.

Kiểm thử thư viện cá nhân vì vậy cần đi xa hơn việc nộp một bài đã Accepted. Phải xác định hợp đồng của giao diện, vòng đời trạng thái và cách các phương thức tương tác. Bài học dùng các nhánh truy vấn, đồ thị và lưới của tình huống `luyen-de-theo-ma`, tập trung vào tái sử dụng qua nhiều bộ liên tiếp.

Các ca và kết quả dưới đây là dữ liệu tự kiểm tra. Bài không khẳng định mã đã được chạy, không tạo số đo hoặc kết quả chấm giả.

## 1. Định nghĩa giao diện trước khi kiểm thử

Một giao diện cần nói rõ:

- Chỉ số bắt đầu từ `0` hay `1`.
- Đầu mút đoạn là đóng hay nửa mở.
- Phương thức xây dựng thay dữ liệu cũ hay thêm vào dữ liệu cũ.
- Đối tượng sở hữu một bản dữ liệu độc lập hay tham chiếu dữ liệu bên ngoài.
- Truy vấn trả gì khi không có nghiệm.
- Phương thức nào làm đổi trạng thái trừu tượng.
- Có được tạo nhiều đối tượng và gọi xen kẽ không.

Nếu không có hợp đồng, một kiểm thử có thể báo sai cho hành vi được thiết kế, hoặc bỏ sót lỗi vì tự thay đổi cách hiểu giữa các lần gọi.

### Ví dụ hợp đồng Fenwick cho mảng có phép gán

Trong bài này, chọn:

```text
build(values): thay toàn bộ dữ liệu bằng một bản độc lập của values
reset(n): thay dữ liệu bằng n số 0, với n >= 1
assign(k, value): gán tại vị trí k, chỉ số từ 1
sum_range(L, R): tổng đoạn đóng [L,R]
```

`build` không cộng thêm dữ liệu mới vào cây cũ. `assign` không phải phép cộng gia tăng. `sum_range` không làm thay đổi mảng trừu tượng, dù một cấu trúc khác có thể thay biểu diễn nội bộ khi truy vấn.

### Ví dụ hợp đồng đồ thị

Có thể chọn:

```text
reset(n): tạo một đồ thị n đỉnh, không có cạnh
add_edge(u,v): thêm cạnh theo hướng hoặc vô hướng đã định
components(): trả phân hoạch thành phần hoặc các đại diện
shortest_path(s,t): trả khoảng cách và một đường hợp lệ, hoặc không có đường
```

Phải ghi rõ miền đỉnh và loại đồ thị. Không để phương thức này hiểu đỉnh từ `0` trong khi phương thức khác giữ chỉ số đầu vào từ `1`.

## 2. Có nhiều tầng trạng thái cần làm sạch

| Tầng | Ví dụ | Thời điểm cần khởi tạo |
|---|---|---|
| Đối tượng dữ liệu | Fenwick, danh sách kề, gốc cây | Khi `build` hoặc `reset` thay bộ dữ liệu |
| Một lần chạy thuật toán | `visited`, khoảng cách, cha BFS, hàng đợi | Mỗi lần duyệt hoặc đổi nguồn nếu hợp đồng yêu cầu |
| Kết quả trả về | Đường đi, đại diện, tổng đáp án | Mỗi lời gọi tạo kết quả mới |
| Metadata | `n`, số cột, gốc, số mức bảng cha | Khi thông số tương ứng đổi |
| Bộ kiểm thử | Con trỏ đọc, danh sách đầu ra, bộ đếm ca | Mỗi bộ hoặc mỗi lượt đối chiếu |

Chỉ làm sạch khi đổi đồ thị chưa chắc đủ nếu bạn gọi BFS hai lần với hai nguồn khác nhau trên cùng đồ thị. Chỉ xóa `visited` cũng chưa đủ nếu mảng cha hoặc đường kết quả vẫn còn từ lượt cũ.

Ngược lại, dữ liệu chỉ đọc có thể được giữ nếu đúng với mọi lần dùng. Không cần xóa một bảng tiền xử lý độc lập với bộ hiện tại chỉ vì nó là biến sống lâu; cần phân loại theo ý nghĩa.

## 3. Ca Fenwick chuẩn từ tình huống thực hành

[CSES 1648 — Dynamic Range Sum Queries](https://cses.fi/problemset/task/1648) có phép gán tại một vị trí và hỏi tổng đoạn. Trước khi nộp, đọc định dạng cùng giới hạn trên trang đề; bộ kiểm thử giao diện dùng đúng các thao tác và chỉ số một gốc, đóng hai đầu của nhánh này.

Dùng nguyên ca:

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Đầu ra phải là:

```text
3000000000
2000000004
4
17
```

Điểm cần kiểm tra ở cấp giao diện:

1. Tổng đủ rộng để chứa các giá trị vượt 32 bit.
2. `assign(2,4)` thay giá trị cũ ở vị trí `2`.
3. Gán lại cùng giá trị không làm tổng đổi.
4. Cập nhật ở vị trí cuối hoạt động đúng.
5. Các đoạn một phần tử và đoạn qua biên cuối đều hợp lệ.

Với Fenwick chỉ hỗ trợ cộng tại một điểm, phép gán phải chuyển thành:

```text
delta = new_value - current[k]
current[k] = new_value
add(k, delta)
```

Lần gán thứ hai cùng giá trị có `delta = 0`. Nếu `current` không được khởi tạo lại khi `build`, ngay cả cây tổng đã xóa cũng có thể nhận một hiệu cập nhật sai.

### Kiểm tra thêm giao diện truy vấn tĩnh

Trên cùng mảng đầu, các truy vấn của nhánh [CSES 1646](https://cses.fi/problemset/task/1646) là `[1,1]`, `[5,5]`, `[1,3]`, `[2,5]`, cho lần lượt:

```text
1000000000
2
3000000000
2000000009
```

Không cộng dồn kết quả hai ca độc lập. Hãy gọi `build` lại với mảng ban đầu trước khi chạy một kịch bản mới.

Trong C++, dùng kiểu đủ rộng cho cây và phép cộng trung gian. Gán một biểu thức đã tràn ở `int` vào `long long` không lấy lại được giá trị đúng. Python dùng số nguyên theo độ lớn, nhưng cách lưu vẫn có chi phí thời gian và bộ nhớ cần đo.

## 4. Một lớp Fenwick minh họa có vòng đời rõ ràng

Mẫu Python sau dùng chỉ số một gốc ở giao diện truy vấn. Nó minh họa cách sở hữu dữ liệu và thay thế trạng thái, không phải một khẳng định về thời gian chấm trên mọi môi trường.

```python
class FenwickArray:
    def __init__(self, values):
        self.build(values)

    def reset(self, n):
        if n < 1:
            raise ValueError("n must be positive")
        self.n = n
        self.tree = [0] * (n + 1)
        self.current = [0] * (n + 1)

    def build(self, values):
        values = list(values)
        self.reset(len(values))
        for position, value in enumerate(values, 1):
            self.current[position] = value
            self._add(position, value)

    def _add(self, position, delta):
        while position <= self.n:
            self.tree[position] += delta
            position += position & -position

    def _prefix(self, position):
        result = 0
        while position > 0:
            result += self.tree[position]
            position -= position & -position
        return result

    def assign(self, position, value):
        if not (1 <= position <= self.n):
            raise IndexError("position is outside the array")
        delta = value - self.current[position]
        self.current[position] = value
        self._add(position, delta)

    def sum_range(self, left, right):
        if not (1 <= left <= right <= self.n):
            raise IndexError("invalid closed range")
        return self._prefix(right) - self._prefix(left - 1)
```

`build` tạo bản danh sách riêng và gọi `reset`, nên không giữ cạnh hay tổng cũ theo nghĩa của cấu trúc này. `tree` và `current` là thành viên của từng đối tượng.

Các phương thức nội bộ `_add` và `_prefix` chỉ được gọi với miền mà các phương thức công khai bảo đảm. Đặc biệt, không gọi `_add(0, delta)`: bước `position += position & -position` không tăng khi vị trí bằng `0`.

Mẫu xây bằng `n` lần thêm, có thời gian `O(n log n)`, mỗi gán và hỏi mất `O(log n)`, bộ nhớ `O(n)`. Có thể có cách xây nhanh hơn, nhưng thay đổi đó vẫn phải giữ nguyên hợp đồng và vượt qua cùng bộ kiểm thử.

## 5. Kiểm tra build, reset, quyền sở hữu và nhiều đối tượng

Một bộ kiểm tra có ý nghĩa cần có cả lần dùng lại đối tượng và lần dùng nhiều đối tượng xen kẽ.

```python
def require_equal(label, actual, expected):
    if actual != expected:
        raise AssertionError({
            "test": label,
            "actual": actual,
            "expected": expected,
        })


def run_fenwick_contract_suite(factory):
    initial = [1000000000, 1000000000, 1000000000, 7, 2]
    tree = factory(initial)

    require_equal("first item", tree.sum_range(1, 1), 1000000000)
    require_equal("last item", tree.sum_range(5, 5), 2)
    require_equal("wide sum", tree.sum_range(1, 3), 3000000000)
    require_equal("suffix", tree.sum_range(2, 5), 2000000009)

    tree.build(initial)
    actual = [tree.sum_range(1, 3)]
    tree.assign(2, 4)
    actual.append(tree.sum_range(1, 3))
    before = tree.sum_range(1, 5)
    tree.assign(2, 4)
    require_equal("repeated assignment", tree.sum_range(1, 5), before)
    actual.append(tree.sum_range(2, 2))
    tree.assign(5, 10)
    actual.append(tree.sum_range(4, 5))
    require_equal("dynamic fixture", actual,
                  [3000000000, 2000000004, 4, 17])

    # Lon -> nho -> lon tren cung doi tuong.
    tree.build([9])
    require_equal("smaller rebuild", tree.sum_range(1, 1), 9)
    tree.assign(1, 7)
    require_equal("single assignment", tree.sum_range(1, 1), 7)
    tree.build(initial)
    require_equal("rebuild restores data", tree.sum_range(1, 5),
                  3000000009)

    tree.reset(3)
    require_equal("reset creates zeros", tree.sum_range(1, 3), 0)
    tree.assign(3, 6)
    require_equal("after reset", tree.sum_range(1, 3), 6)

    # Hop dong build lay mot ban du lieu doc lap.
    source = [2, 3]
    tree.build(source)
    source[0] = 99
    require_equal("input ownership", tree.sum_range(1, 1), 2)

    # Hai doi tuong khong duoc dung chung trang thai rieng.
    first = factory(initial)
    second = factory([7, 8])
    first.assign(2, 4)
    require_equal("other instance unchanged", second.sum_range(1, 2), 15)
    second.build([1])
    require_equal("first instance survives", first.sum_range(1, 3),
                  2000000004)
```

Có thể gọi `run_fenwick_contract_suite(FenwickArray)` sau khi đưa lớp và hàm kiểm tra vào môi trường tự thử. Đây là mã để thực hành, không phải báo cáo nó đã được thực thi.

Nếu thư viện của bạn chọn hợp đồng khác, chẳng hạn cố ý giữ tham chiếu tới dữ liệu ngoài, kiểm thử quyền sở hữu phải đổi theo hợp đồng đó. Không đặt một kỳ vọng rồi dùng nó để bác bỏ một thiết kế chưa từng cam kết kỳ vọng ấy.

Trong thi đấu, một bản sao độc lập thường dễ tái sử dụng hơn, nhưng điều quyết định là cam kết của giao diện được giữ nhất quán.

## 6. Chuyển cùng hợp đồng sang C++

Khi viết bản C++, cần chú ý:

- `tree`, `current`, `n` thuộc từng đối tượng nếu muốn nhiều đối tượng độc lập.
- Không dùng biến `static` trong phương thức để chứa trạng thái riêng của một đối tượng.
- `build` thay nội dung cũ, không chỉ đổi `n` rồi cộng giá trị mới.
- `assign(n + 1, 0)` của vector khác ý nghĩa với `clear()`; phải tạo đủ phần tử trước khi ghi theo chỉ số.
- Kiểu của tổng và hiệu cập nhật đủ rộng, thường dùng `long long` theo giới hạn nhánh đang luyện.

Một bước reset theo hợp đồng có thể gồm:

```cpp
this->n = n;
tree.assign(n + 1, 0LL);
current.assign(n + 1, 0LL);
```

Nếu `build` nhận `const vector<long long>& values`, điều đó chỉ nói cách nhận tham số, không tự quyết định quyền sở hữu sau khi hàm kết thúc. Nếu hợp đồng là bản độc lập, dữ liệu cần thiết phải được sao chép hoặc chuyển vào phần lưu của đối tượng theo cách hợp lệ.

Các ca `A → B → A` và hai đối tượng xen kẽ phải được chạy ở cả hai ngôn ngữ trên cùng dữ liệu. Chúng dễ phát hiện một bản dùng mảng toàn cục hoặc `n` chung mà kiểm thử một đối tượng chưa làm lộ.

## 7. Đồ thị: reset cạnh và trạng thái một lượt duyệt là hai việc

Giả sử `Graph` dùng đỉnh từ `0` trong API, còn bộ đọc CSES chuyển các đỉnh một gốc về không gốc tại một nơi duy nhất.

Khi `reset(n)`:

- Đồ thị phải có đúng miền đỉnh mới.
- Danh sách kề trong miền mới không được chứa cạnh cũ.
- Metadata như số đỉnh, loại đồ thị hoặc thông số gốc nếu có phải đúng.

Khi gọi BFS hoặc tìm thành phần:

- `visited`, khoảng cách và cha phải phù hợp với lần chạy mới.
- Hàng đợi hoặc ngăn xếp không còn phần tử chờ từ lượt trước.
- Kết quả đường đi không được trả lại từ một lượt tìm thành công cũ.

Có thể để các mảng duyệt là biến cục bộ của phương thức. Nếu tái sử dụng chúng vì hiệu năng, cần reset hoặc gắn thế hệ cho mọi lần truy cập đúng theo hợp đồng.

Trong C++, `graph.clear()` trên vector ngoài làm số đỉnh đang lưu bằng `0`, không tự tạo lại `n` danh sách rỗng. Một cách tạo mới nội dung là `graph.assign(n, {})`. Nếu chọn giữ một mảng cố định các danh sách, cần xóa đúng mọi danh sách có thể được đọc ở lượt hiện tại.

## 8. Ca CSES 1666 qua nhiều bộ liên tiếp

Nhánh [CSES 1666 — Building Roads](https://cses.fi/problemset/task/1666) trong tình huống cho:

```text
6 3
1 2
2 3
4 5
```

Có ba thành phần `{1,2,3}`, `{4,5}`, `{6}`. Thêm hai cạnh là đủ. Ví dụ:

```text
2
1 4
1 6
```

Bộ kiểm tra cần xác nhận đồ thị sau khi thêm liên thông và số cạnh thêm là tối thiểu. Một cạnh chỉ giảm số thành phần nhiều nhất `1`, nên từ ba thành phần cần ít nhất hai cạnh; ví dụ trên đạt cận đó.

Không buộc mọi lời giải phải chọn đúng hai cạnh mẫu. Khi kiểm tra thư viện thành phần, cũng không nhất thiết buộc nhãn đại diện giống nhau nếu API cho phép đại diện bất kỳ.

### Chuỗi kiểm thử API cục bộ

Dùng cùng một đối tượng đồ thị:

| Bộ | Dữ liệu | Số thành phần mong đợi |
|---|---|---:|
| A | Sáu đỉnh, các cạnh của ca trên | 3 |
| B | Hai đỉnh, một cạnh nối chúng | 1 |
| C | Sáu đỉnh, không có cạnh | 6 |
| A lần nữa | Nạp lại ca sáu đỉnh ban đầu | 3 |

Bộ C là một ca của API đồ thị cục bộ cho phép không có cạnh. Trước khi dùng một ca để nộp một đề cụ thể, vẫn phải xác nhận nó thuộc giới hạn đầu vào của đề đó.

Bộ C đặc biệt hữu ích để phát hiện danh sách cạnh cũ. Chuỗi A–B–C–A còn kiểm tra thay kích thước xuống rồi lên.

### Kiểm tra phân hoạch, không chỉ đếm

Hai phân hoạch sai khác nhau có thể cùng có số thành phần bằng `3`. Trên ca nhỏ, dùng bản duyệt trực tiếp để so quan hệ “hai đỉnh có liên thông không” cho mọi cặp, hoặc chuẩn hóa thành các tập đỉnh rồi so.

Nếu API chỉ cam kết trả một đại diện hợp lệ cho mỗi tập, thay đổi thứ tự cạnh có thể đổi tên đại diện mà phân hoạch vẫn đúng. Không coi sự khác nhau ở tên đại diện là lỗi cấu trúc nếu hợp đồng không yêu cầu tính duy nhất.

## 9. BFS nhiều lần trên cùng đồ thị

Ngay cả khi không đổi cạnh, hai lần BFS có thể cần trạng thái khác:

```text
BFS từ nguồn s
BFS từ nguồn t
BFS lại từ s
```

Nếu `visited` giữ nguyên từ lượt đầu, lượt hai có thể không khám phá gì. Nếu khoảng cách đã reset nhưng cha chưa reset, một truy vấn không tới được có thể vẫn dựng ra một đường cũ.

Các ca cần có:

- Một đích tới được, sau đó một đích không tới được.
- Hai nguồn khác nhau trên cùng đồ thị.
- Truy vấn nguồn bằng đích, nếu API cho phép: khoảng cách là `0`, đường gồm chính nguồn.
- Lặp lại cùng truy vấn sau những truy vấn khác.

Phải phân biệt một kết quả như `None` báo không có đường với một đường rỗng hoặc một đường dài `0` theo quy ước API. Đừng dùng chung một biểu diễn mơ hồ mà bộ gọi không biết diễn giải.

Việc truy vấn thay đổi biểu diễn nội bộ không tự là lỗi. Điều cần giữ là kết quả và trạng thái trừu tượng đúng; chẳng hạn một cấu trúc có bộ nhớ đệm được phép cập nhật bộ nhớ đệm nếu không làm ảnh hưởng sai các lượt sau.

## 10. Lưới: thay hình dạng và chấp nhận đường ngắn nhất khác nhau

[CSES 1193 — Labyrinth](https://cses.fi/problemset/task/1193) yêu cầu một đường ngắn nhất trên lưới, dùng các bước `L`, `R`, `U`, `D`, và cho phép nhiều nghiệm đúng. Trang đề dùng `A` làm đầu, `B` làm đích, `#` là tường; cần đọc lại giới hạn và định dạng trước khi nộp. [Nguồn đề chính thức](https://cses.fi/problemset/task/1193).

Ca của tình huống là:

```text
3 3
A..
.#.
..B
```

Có hai đường ngắn nhất dài `4`:

```text
RRDD
DDRR
```

Bộ kiểm tra phải chấp nhận cả hai. Nó cần mô phỏng từng bước để phát hiện xuyên tường, vượt biên hoặc sai đích, đồng thời kiểm tra độ dài ngắn nhất bằng một cách tham chiếu thích hợp.

### Chuỗi dùng lại cùng bộ xử lý lưới

1. Nạp ca `3 × 3` trên: có đường dài `4`.
2. Nạp một hàng `A.......B`, kích thước `1 × 9`: có đường dài `8`.
3. Nạp lưới dưới: không có đường.
4. Nạp lại ca đầu: lại có đường dài `4`.

Lưới không có đường:

```text
3 3
A##
###
##B
```

Ca một hàng và ca đầu đều có `9` ô. Nếu thư viện chỉ đặt lại tổng số ô mà quên cập nhật số hàng hoặc số cột, kích thước vùng nhớ trông vẫn đúng nhưng phép ánh xạ vị trí có thể sai.

Với cách làm phẳng:

```text
id(row,col) = row · number_of_columns + col
```

`number_of_columns` phải là thông số của lưới hiện tại. `parent`, ký hiệu bước đi và trạng thái tìm thấy cũng phải thuộc lượt hiện tại, không được còn từ ca `YES` trước khi trả `NO`.

## 11. Thư viện cây: thay gốc cũng là thay dữ kiện

Không phải mọi lần dùng lại đều đổi tập cạnh. Một thuật toán trên cây có thể phụ thuộc gốc.

Ví dụ cây đường `1—2—3`:

- Với gốc `1`, tổ tiên chung thấp nhất của `1` và `3` là `1`.
- Với gốc `3`, kết quả cho cùng hai đỉnh là `3`.

Nếu thư viện LCA cho phép xây lại với gốc mới, cần dựng lại độ sâu và bảng cha tương ứng. Giữ bảng cũ rồi chỉ đổi biến tên gốc không thực hiện đúng hợp đồng.

Các metadata thường cần xem lại gồm:

- Gốc hiện tại.
- Mảng cha và độ sâu.
- Thứ tự vào, thoát hoặc vị trí tuyến tính hóa.
- Số mức của bảng nâng cha.
- Các mảng tổng hợp theo cây con.

Một ca có cùng số đỉnh, cùng cạnh nhưng khác gốc có thể phát hiện lỗi mà chuỗi chỉ thay kích thước không thấy.

Nếu thư viện không hỗ trợ đổi gốc theo một phương thức cụ thể, không gọi sai hợp đồng rồi kết luận nó có lỗi. Hãy chọn rõ: tạo đối tượng mới hoặc gọi hàm xây lại mà API cam kết hỗ trợ.

## 12. Kiểm tra tải trên đường thẳng 100.000 đỉnh

Theo tình huống thực hành, tạo riêng:

```text
n = 100000
Các cạnh (1,2), (2,3), ..., (99999,100000)
```

Cho bản C++ và Python đọc cùng tệp. So cách duyệt đệ quy với ngăn xếp tường minh, đồng thời ghi giới hạn môi trường.

Các kết quả có thể đối chiếu bằng cấu trúc:

- Có đúng một thành phần liên thông.
- Khoảng cách theo số cạnh từ đỉnh `1` đến `100000` là `99999`.
- Độ sâu lớn nhất nếu đếm gốc là `1` là `100000`.

Không nhầm khoảng cách tính theo cạnh với độ sâu theo số đỉnh. Một sai lệch `1` ở đây có thể là lỗi hợp đồng, không phải lỗi thuật toán duyệt.

DFS đệ quy trên hình dây có thể cần chuỗi lời gọi dài tuyến tính. Kết quả thành công hay lỗi phụ thuộc cách cài đặt và môi trường; không điền sẵn một mức an toàn hoặc tự coi tăng giới hạn đệ quy là bảo đảm tài nguyên.

Sau lượt lớn, nạp một đồ thị nhỏ rồi nạp lại đồ thị lớn nếu đang kiểm tra vòng đời trong cùng bộ chạy. Kiểm tra cả đáp án lẫn tài nguyên; cấu trúc còn giữ tham chiếu tới dữ liệu cũ có thể làm bộ nhớ tăng qua các lượt.

Nếu chỉ cần tìm tập đỉnh đến được, ngăn xếp đỉnh có thể đủ. Nếu cần tổng hợp sau các con hoặc giữ đúng sự kiện vào, thoát, phải dùng thứ tự ngược hoặc khung mô phỏng phù hợp. Thay đệ quy không được làm mất tính đúng của thư viện.

## 13. Chạy 100 bộ nhỏ có seed và đối chiếu sau từng truy vấn

Áp dụng đúng nhánh truy vấn của `luyen-de-theo-ma`:

- Tách bộ sinh khỏi hai lời giải.
- Dùng seed `17` để sinh `100` bộ nhỏ.
- Mỗi bộ có `1..30` phần tử và `60` thao tác.
- Lưu chính đầu vào để C++ và Python đọc cùng dữ liệu.
- Khi lệch, ghi truy vấn sai đầu tiên rồi rút gọn trước khi sửa.

Với mỗi bộ, chạy hai chế độ:

### Chế độ đối tượng mới

Tạo một đối tượng mới cho bộ đó, xây mảng rồi thực hiện thao tác. Chế độ này kiểm tra thuật toán trên từng dữ liệu độc lập.

### Chế độ dùng lại

Giữ cùng đối tượng, gọi `build` trước mỗi bộ rồi xử lý. Kết quả phải giống chế độ đối tượng mới và bản tham chiếu.

Với Fenwick, bản tham chiếu giữ mảng trực tiếp, phép loại `1` gán một ô và phép loại `2` cộng các phần tử trong đoạn. Kiểm tra sau từng truy vấn, không chỉ tổng hợp một giá trị cuối.

Thêm các bộ có gán cùng giá trị hai lần, đoạn một phần tử, đoạn toàn mảng, vị trí đầu và cuối. Ngẫu nhiên không tự bảo đảm đã kích hoạt mọi hành vi giao diện.

Nếu dùng các bộ dữ liệu theo định dạng một ca của CSES, không tự thêm `T` vào bản nộp. Một bộ chạy cục bộ có thể đọc từng tệp riêng hoặc truyền dữ liệu đã phân tích vào phương thức thư viện để gọi liên tiếp.

## 14. Kiểm thử theo vết thao tác và bất biến

Với một lần dùng lại thư viện, ghi vết ngắn:

```text
tạo hoặc build
thao tác thay đổi
truy vấn quan sát
reset hoặc build bộ tiếp
truy vấn quan sát đầu tiên
```

Những kiểm tra có ý nghĩa gồm:

| Giao diện | Thuộc tính cần quan sát |
|---|---|
| Fenwick | Gán lặp không đổi; đoạn một điểm bằng giá trị hiện tại |
| DSU | Reset trả về các tập đơn; số thành phần và kích thước đúng |
| Đồ thị | Reset không giữ cạnh; tìm thành phần đúng phân hoạch |
| BFS | Đổi nguồn tạo khoảng cách và đường phù hợp; `NO` không trả đường cũ |
| Cây có gốc | Xây lại với gốc mới cập nhật các kết quả phụ thuộc gốc |
| Nhiều đối tượng | Thao tác ở đối tượng này không sửa trạng thái riêng của đối tượng kia |

Không yêu cầu mọi mảng nội bộ giữ nguyên sau một truy vấn. Một DSU có nén đường đi hoặc một cấu trúc có bộ nhớ đệm có thể sửa biểu diễn mà vẫn giữ đúng ý nghĩa. Hãy kiểm tra những gì hợp đồng cho phép người dùng quan sát.

## 15. Khi có lỗi, giữ đủ bộ trước đó để tái tạo

Một lỗi trạng thái có thể không xuất hiện khi chạy riêng bộ bị sai. Bộ trước đó là một phần thiết yếu của phản ví dụ.

Khi phát hiện bất đồng, lưu:

1. Chuỗi các bộ đã nạp và thứ tự của chúng.
2. Thao tác `build`, `reset` và các phương thức đã gọi.
3. Hai đối tượng nếu có gọi xen kẽ.
4. Điểm quan sát sai đầu tiên và giá trị mong đợi, thực nhận.
5. Phiên bản thư viện, compiler hoặc interpreter, lệnh chạy.
6. Seed và tệp đầu vào thực tế nếu là ca sinh.

Rút gọn cả vết gọi, không chỉ bộ cuối:

- Thử bỏ các bộ không cần thiết.
- Giảm số cạnh hoặc phần tử của bộ gây nhiễm trạng thái.
- Giảm thao tác trước truy vấn sai.
- Giữ đúng thứ tự và điều kiện kích hoạt lỗi.

Một phản ví dụ có thể chỉ cần “build A, build B, hỏi một đoạn”, hoặc “BFS thành công, reset lưới bị chặn, BFS lại”. Nhưng phải chứng minh lần rút gọn vẫn gây cùng hiện tượng trước khi bỏ bản gốc.

## 16. Những lỗi giao diện phổ biến

### Chỉ đặt lại kích thước mà không thay nội dung

Đổi `n` không xóa các tổng Fenwick hoặc danh sách cạnh. Cần tạo đúng trạng thái theo hợp đồng `reset` hay `build`.

### Dùng biến toàn cục cho thư viện nhiều đối tượng

Nếu hai đối tượng dùng chung `n`, cây tổng hoặc mảng cha ngoài ý muốn, một lần xây lại có thể phá đối tượng kia. Ca gọi xen kẽ phát hiện điều này tốt hơn hai tiến trình tách biệt.

### Quên trạng thái một lần chạy

Cạnh đã đúng nhưng `visited`, cha hoặc đường kết quả vẫn từ lượt trước. Cần khởi tạo theo từng lần thuật toán quan sát một nguồn hoặc một bài toán mới.

### Quên metadata khi hình dạng không đổi số phần tử

Lưới `3 × 3` và `1 × 9` có cùng số ô nhưng cách đánh chỉ số khác. Hai cây cùng số đỉnh nhưng khác gốc có các quan hệ tổ tiên khác.

### So nghiệm không duy nhất bằng văn bản

Đường `RRDD` và `DDRR` đều đúng cho ca lưới. Các cạnh nối thành phần cũng có thể khác mẫu. Kiểm tra tính hợp lệ và tối ưu thay vì bắt đúng một nghiệm tình cờ.

### Dùng lại đối tượng dữ liệu nhưng quên bộ gọi

Bản thân thư viện đã reset đúng, nhưng bộ chạy còn danh sách đáp án hoặc iterator token của bộ trước. Cần lần theo lỗi qua cả bộ đọc, adapter và kết quả xuất.

## 17. Ghi thời gian, bộ nhớ và kết quả chấm trung thực

Với dữ liệu lớn, ghi riêng thời gian đọc, thời gian xử lý và bộ nhớ tối đa theo cách đo đã nêu. Tính cả chi phí reset hoặc build khi đánh giá API dùng lại.

Nếu một thư viện làm sạch bằng cách xóa cả miền lớn mỗi lần, nhiều bộ nhỏ có thể làm chi phí khởi tạo chi phối. Có thể tối ưu theo phần đã dùng hoặc dùng dấu thời gian, nhưng mọi phương thức đọc phải cùng tuân thủ quy ước đó.

Một bản ghi lượt luyện nên có:

| Mục | Nội dung |
|---|---|
| Mã đề hoặc ca API | CSES 1646, 1648, 1193, 1666 hoặc tên ca cục bộ |
| Hợp đồng | Chỉ số, khoảng đoạn, reset, quyền sở hữu |
| Môi trường | Phiên bản trình biên dịch hoặc thông dịch, lệnh chạy |
| Dữ liệu | Tệp, seed nếu có, thứ tự các bộ và các đối tượng |
| Kiểm tra | Bản trực tiếp hoặc validator tính hợp lệ, điểm sai đầu |
| Tài nguyên | Thời gian đọc, xử lý, build/reset và bộ nhớ tối đa |
| Chấm | Kết quả thực tế nếu đã nộp; nếu chưa thì ghi chưa nộp |
| Theo dõi | Nguyên nhân lần sai đầu và quyết định cần thử lại |

Không ghi Accepted chỉ vì bộ kiểm thử cục bộ đã qua. Không ghi một con số thời gian hoặc mức ngăn xếp như thể đã đo khi mới có phân tích lý thuyết.

## 18. Bài tập tự luyện

### Bài 1 — Build có nghĩa gì?

Một cây Fenwick đã chứa mảng A. Hàm `build(B)` chỉ đổi `n` rồi thêm mọi giá trị B vào cây hiện có. Nó vi phạm điều gì nếu hợp đồng là thay toàn bộ dữ liệu? Ca A–B–A kiểm tra được gì?

### Bài 2 — Gán lặp

Trên mảng đầu của ca CSES 1648, gán vị trí `2` thành `4` hai lần. Hiệu cập nhật của lần thứ hai bằng bao nhiêu? Mảng nào ngoài cây tổng cần giữ đúng để tính được hiệu đó?

### Bài 3 — Hai đối tượng

Đối tượng X có `5` phần tử, Y có `1` phần tử. X và Y dùng chung một biến toàn cục `n`. Vì sao xây Y có thể làm truy vấn hoặc cập nhật X sai? Nêu một vết gọi ngắn để kiểm tra.

### Bài 4 — BFS từ một lần `YES` sang `NO`

Bộ xử lý tìm thấy đường trên lưới ca đầu, sau đó được nạp lưới bị chặn nhưng trả lại đường cũ. Những lớp trạng thái nào cần kiểm tra ngoài danh sách ô?

### Bài 5 — Hai hình dạng cùng số ô

Vì sao cặp lưới `3 × 3` và `1 × 9` có ích? Nếu chỉ reset một mảng dài `9`, điều gì còn có thể sai?

### Bài 6 — Kiểm tra nghiệm CSES 1666

Có sáu đỉnh và ba cạnh của ca trong bài. Vì sao hai cạnh mới là tối thiểu? Nếu chương trình chọn hai cạnh khác ví dụ, cần kiểm tra những gì thay vì so nguyên văn?

### Bài 7 — Ca lỗi cần bộ trước

Bộ B chạy riêng đúng nhưng chạy sau A thì sai. Tại sao chỉ gửi tệp B không đủ để báo lỗi thư viện? Cần lưu và rút gọn những gì?

## 19. Gợi ý tự đối chiếu

**Bài 1.** `build` đã cộng dữ liệu mới lên trạng thái cũ thay vì thay thế. Chuỗi A–B–A kiểm tra cả thay kích thước và việc dữ liệu gốc được khôi phục độc lập với lịch sử trước đó.

**Bài 2.** Hiệu là `0`. Mảng giá trị hiện tại tại từng vị trí phải được cập nhật và được tạo lại đúng khi build, không chỉ mảng Fenwick.

**Bài 3.** X có thể dùng giới hạn của Y để dừng vòng cập nhật sớm hoặc diễn giải sai miền. Tạo X từ mảng năm phần tử, tạo Y từ một phần tử, rồi hỏi hoặc gán vị trí cuối của X là một vết thử ngắn. `n` riêng phải thuộc từng đối tượng nếu API cam kết độc lập.

**Bài 4.** Kiểm tra cờ tìm thấy, khoảng cách, cha, ký hiệu bước đi, hàng đợi và đường kết quả trả về. Reset ô không tự đặt lại mọi dữ liệu của thuật toán BFS.

**Bài 5.** Số ô không đổi nên lỗi cấp phát có thể không lộ. Số cột, số hàng, cách kiểm tra biên và ánh xạ vị trí vẫn phải đổi theo lưới mới.

**Bài 6.** Ba thành phần cần ít nhất `3 - 1 = 2` cạnh để thành một. Kiểm tra đầu mút, số cạnh và tính liên thông sau khi thêm; chấp nhận mọi lựa chọn hợp lệ đạt số tối thiểu.

**Bài 7.** Trạng thái do A để lại là một phần điều kiện gây lỗi. Cần lưu vết A–B, các lời gọi build/reset, thao tác trước điểm sai và hai phiên bản kết quả. Khi rút gọn, giữ chuỗi tối thiểu vẫn tái tạo lỗi, không chỉ giảm dữ liệu cuối.

## 20. Danh sách tự kiểm tra trước khi đưa vào thư viện thi đấu

1. Mỗi phương thức có hợp đồng rõ về chỉ số, khoảng, trạng thái và kết quả không?
2. Build/reset có thay đúng toàn bộ dữ kiện mà API cam kết thay không?
3. Trạng thái theo bộ, theo lượt duyệt và kết quả trả về đã được tách đúng chưa?
4. Hai đối tượng có thể gọi xen kẽ mà không dùng chung dữ liệu riêng không?
5. Quyền sở hữu đầu vào có được kiểm tra đúng theo cam kết không?
6. Đã thử A–B–A, lớn–nhỏ–lớn, nguồn khác nhau hoặc gốc khác nhau chưa?
7. Các nghiệm nhiều đáp án có được kiểm tra bằng tính chất thay vì chuỗi cố định không?
8. `100` bộ nhỏ seed `17` có được lưu để hai ngôn ngữ đọc cùng dữ liệu và đối chiếu từng truy vấn không?
9. Hình dây `100000` đỉnh có kết quả và giới hạn môi trường được ghi đúng sau khi thử không?
10. Mỗi lỗi đã có vết tái tạo, ca rút gọn và kiểm thử hồi quy chưa?

Một thư viện cá nhân đáng dùng trong thi đấu phải giữ đúng cam kết qua cả một lịch sử lời gọi. Khi bộ kiểm thử bao gồm xây lại, đổi cấu hình, nhiều đối tượng và nhiều bộ liên tiếp, bạn sẽ phát hiện những lỗi trạng thái mà một lần chạy riêng hoặc một bài Accepted dễ bỏ sót.