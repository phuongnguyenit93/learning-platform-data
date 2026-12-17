# Dùng BFS cho CSES 1193 và viết bộ kiểm tra chấp nhận nhiều đường đi ngắn nhất

Trong bài [CSES 1193 – Labyrinth](https://cses.fi/problemset/task/1193), một lời giải không chỉ trả về một con số mà còn dựng lại đường đi. Vì có thể có nhiều đường đi ngắn nhất, việc so sánh nguyên văn kết quả với một tệp đáp án mẫu là không đủ. Bài học này xây dựng cả lời giải BFS và bộ kiểm tra cục bộ đánh giá ý nghĩa của đầu ra.

Mục tiêu sau bài học:

- Mô hình hóa lưới thành đồ thị không trọng số và giải thích vì sao BFS tìm được đường đi ngắn nhất.
- Lưu dấu vết để dựng đường đi mà không sao chép chuỗi tại mỗi ô.
- Viết bộ kiểm tra chấp nhận mọi đường đi hợp lệ có độ dài tối ưu.
- Tự tạo ca thử để phân biệt lỗi thuật toán, lỗi truy vết và lỗi kiểm tra đáp án.

## 1. Đề luyện và hợp đồng đầu ra

### Dữ kiện cần dùng

Cho lưới có `n` hàng, `m` cột, với `1 ≤ n, m ≤ 1000`. Mỗi ô chứa một ký tự:

| Ký tự | Ý nghĩa |
|---|---|
| `#` | Tường, không được đi vào |
| `.` | Ô trống |
| `A` | Ô xuất phát, xuất hiện đúng một lần |
| `B` | Ô đích, xuất hiện đúng một lần |

Mỗi bước di chuyển sang một ô chung cạnh, không đi chéo. Các ô `A` và `B` cũng đi được. Cần xác định có đường từ `A` tới `B` không; nếu có, in một đường đi dùng ít bước nhất.

Đầu vào gồm:

```text
n m
hàng thứ nhất
...
hàng thứ n
```

Đầu ra:

- Không có đường đi: in `NO`.
- Có đường đi: in `YES`, số bước `k`, rồi chuỗi gồm đúng `k` ký tự `U`, `D`, `L`, `R`.
- Các ký tự lần lượt chỉ lên, xuống, trái, phải. Độ dài tính bằng số bước, không phải số ô đã đi qua.

Khi thực hành trên hệ thống chấm, đọc lại định dạng, giới hạn thời gian, bộ nhớ và môi trường ngôn ngữ trên trang đề. Bài học không giả định một giới hạn thời gian cụ thể của máy chạy cục bộ.

### Ca luyện chính

```text
3 3
A..
.#.
..B
```

Trước khi xem phần tự đối chiếu ở cuối bài, hãy:

1. Đánh số lớp BFS từ ô `A`.
2. Viết hai chuỗi đường đi ngắn nhất khác nhau.
3. Giải thích vì sao một bộ kiểm tra chỉ so chuỗi với một đáp án chuẩn có thể loại nhầm lời giải đúng.
4. Thiết kế các kết quả sai: đi xuyên tường, vượt biên, sai đích và đến đúng đích nhưng không ngắn nhất.

Các mã đề khác trong bộ luyện không cần giải để hoàn thành bài này. Phần thực hành ở đây chỉ tập trung vào CSES 1193.

## 2. Vì sao đây là bài BFS?

### Từ lưới sang đồ thị

Mỗi ô không phải tường là một đỉnh. Hai đỉnh có cạnh nối nếu hai ô tương ứng chung cạnh. Mỗi cạnh có cùng chi phí là một bước.

Với tọa độ bắt đầu từ 0:

- Hàng nằm trong `[0, n-1]`.
- Cột nằm trong `[0, m-1]`.
- Các hàng tăng theo hướng xuống dưới.

| Hướng | Thay đổi hàng | Thay đổi cột |
|---|---:|---:|
| `U` | -1 | 0 |
| `D` | +1 | 0 |
| `L` | 0 | -1 |
| `R` | 0 | +1 |

Chỉ thêm một ô kề vào hàng đợi nếu ô đó nằm trong lưới, không phải tường và chưa được phát hiện.

Có tối đa `V = n × m` đỉnh và mỗi đỉnh có tối đa bốn ô kề. Không cần dựng danh sách cạnh riêng: tính các tọa độ kề khi lấy một ô ra khỏi hàng đợi.

### Thứ tự lớp là điều quan trọng

BFS dùng hàng đợi FIFO. Đầu tiên là lớp 0 chứa `A`, sau đó là các ô cách `A` một bước, rồi hai bước, v.v.

Khi lấy ô `u` ở khoảng cách `d` ra xử lý, một ô kề chưa thấy `v` nhận khoảng cách `d+1`. Nếu tồn tại đường ngắn hơn tới `v`, đỉnh đứng ngay trước `v` trên đường ấy phải thuộc một lớp nhỏ hơn và đã được xử lý trước `u`. Khi đó `v` đã được phát hiện, trái với giả thiết. Vì vậy, lần phát hiện đầu tiên đã cho khoảng cách ngắn nhất.

DFS thông thường không có tính chất này. Nó có thể đi hết một nhánh dài trước khi thử nhánh ngắn. Dijkstra giải được bài nhưng không cần thiết vì mọi cạnh đều có trọng số bằng nhau.

### Đánh dấu khi đưa vào hàng đợi

Đánh dấu ô ngay lúc đưa vào hàng đợi, không đợi tới khi lấy ra. Nhờ vậy:

- Mỗi ô được đưa vào hàng đợi tối đa một lần.
- Cha của ô được cố định tại lần phát hiện đầu tiên.
- Một ô có nhiều hàng xóm không bị thêm lặp và ghi đè dấu vết.

Thứ tự thử các hướng có thể thay đổi đường đi tìm được khi có nhiều lựa chọn tối ưu. Nó không thay đổi độ dài tối ưu và không cần tạo ra chuỗi nhỏ nhất theo thứ tự từ điển.

## 3. Lưu dấu vết và dựng đường đi

### Không mang theo cả chuỗi trong hàng đợi

Nếu mỗi trạng thái chứa một bản sao của toàn bộ đường từ `A` tới ô đó, việc nối và sao chép chuỗi có thể khiến tổng thời gian, bộ nhớ tăng rất lớn trên mê cung dài.

Thay vào đó, với mỗi ô `v`, chỉ lưu hướng của bước đã dùng để đi **từ cha sang `v`**:

```text
parent_move[v] = hướng từ cha của v tới v
```

Dùng `?` cho ô chưa thấy và `S` cho ô xuất phát. Mỗi ô chỉ cần một ký tự; không bắt buộc lưu cả tọa độ cha hay một mảng khoảng cách trong lời giải.

### Hai thao tác ngược nhau khi truy vết

Giả sử `v` lưu `R`: bước thuận từ cha tới `v` là sang phải. Khi truy vết từ `v` về cha, phải đi sang trái, nhưng ký tự thêm vào chuỗi kết quả vẫn là `R`.

| Hướng đã lưu | Cách từ ô hiện tại quay về cha |
|---|---|
| `U` | Xuống một hàng |
| `D` | Lên một hàng |
| `L` | Sang phải một cột |
| `R` | Sang trái một cột |

Bắt đầu tại `B`, lần theo cha tới `A`, thu được các bước theo thứ tự ngược. Đảo chuỗi đúng một lần ở cuối.

Hai lỗi dễ nhầm:

- Đảo cả hướng `R` thành `L` trong chuỗi: sai, chỉ tọa độ truy vết đi ngược.
- Không đảo thứ tự chuỗi: sai, vì đã thu các bước từ cuối đường về đầu đường.

### Tính đúng đắn của lời giải

Có ba ý cần tách biệt:

1. **BFS tìm đúng khả năng tới đích.** Mỗi ô được phát hiện đều có đường từ `A` nhờ cạnh nối từ cha. Ngược lại, nếu có một đường tới một ô, xét lần lượt các ô trên đường thì BFS sẽ phát hiện chúng. Do đó `B` chưa được phát hiện sau khi hàng đợi cạn đồng nghĩa không có đường đi.
2. **Đường truy vết hợp lệ.** Mỗi dấu vết được đặt khi đi từ một ô đã thấy sang ô kề hợp lệ. Lần theo cha làm giảm lớp BFS một đơn vị, nên không tạo chu trình và cuối cùng về `A`.
3. **Đường truy vết ngắn nhất.** Mỗi lần đi theo cha giảm khoảng cách một đơn vị. Số dấu vết từ `B` về `A` bằng khoảng cách BFS tới `B`, vốn là số bước tối thiểu.

Nếu `B` không có dấu vết thì không được cố truy vết từ nó.

## 4. Lời giải C++17 hoàn chỉnh

Mã dưới đây đánh số ô bằng `id = r × m + c`. Mảng `parent_move` và hàng đợi đều dùng chỉ số một chiều, còn lưới giữ dưới dạng các hàng để dễ đọc.

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<string> grid(n);
    int start = -1, target = -1;

    for (int r = 0; r < n; ++r) {
        cin >> grid[r];
        for (int c = 0; c < m; ++c) {
            int id = r * m + c;
            if (grid[r][c] == 'A') start = id;
            if (grid[r][c] == 'B') target = id;
        }
    }

    const int dr[4] = {-1, 1, 0, 0};
    const int dc[4] = {0, 0, -1, 1};
    const char move_name[4] = {'U', 'D', 'L', 'R'};

    vector<char> parent_move(n * m, '?');
    vector<int> que;
    que.reserve(n * m);

    parent_move[start] = 'S';
    que.push_back(start);

    for (size_t head = 0; head < que.size(); ++head) {
        int u = que[head];
        if (u == target) break;

        int r = u / m;
        int c = u % m;

        for (int d = 0; d < 4; ++d) {
            int nr = r + dr[d];
            int nc = c + dc[d];

            // Phải kiểm tra biên trước khi truy cập grid[nr][nc].
            if (nr < 0 || nr >= n || nc < 0 || nc >= m) continue;
            if (grid[nr][nc] == '#') continue;

            int v = nr * m + nc;
            if (parent_move[v] != '?') continue;

            parent_move[v] = move_name[d]; // Đánh dấu ngay khi thêm.
            que.push_back(v);
        }
    }

    if (parent_move[target] == '?') {
        cout << "NO\n";
        return 0;
    }

    string path;
    int cur = target;

    while (cur != start) {
        char step = parent_move[cur];
        path.push_back(step);

        // Quay về cha, không đổi ký tự bước thuận trong path.
        if (step == 'U') cur += m;
        else if (step == 'D') cur -= m;
        else if (step == 'L') cur += 1;
        else if (step == 'R') cur -= 1;
    }

    reverse(path.begin(), path.end());

    cout << "YES\n";
    cout << path.size() << '\n';
    cout << path << '\n';
    return 0;
}
```

Lưới của đề có đúng một `A` và một `B` ở hai ô khác nhau, nên mã không cần xử lý đầu vào thiếu điểm đầu hoặc điểm cuối. Bộ sinh ca tự tạo vẫn phải giữ các điều kiện này; chẳng hạn lưới `1 × 1` không thể chứa cả hai.

### Độ phức tạp và tài nguyên

- Đọc và khởi tạo: `O(nm)`.
- BFS: mỗi ô được xét một lần, mỗi lần thử tối đa bốn hướng, nên `O(nm)`.
- Truy vết và đảo chuỗi: `O(k)`, với `k ≤ nm-1`.
- Tổng bộ nhớ: `O(nm)`.

Chặn `nm-1` đúng vì một đường ngắn nhất không cần lặp lại ô. Nếu có đoạn đi thành vòng rồi về cùng ô, bỏ vòng sẽ tạo đường ngắn hơn.

Ở lưới một triệu ô, trên môi trường có `int` 4 byte, vùng dữ liệu chính xấp xỉ: lưới 1 MB, dấu vết 1 MB, hàng đợi 4 MB và đường đi tối đa khoảng 1 MB. Đây không phải tổng bộ nhớ tiến trình: còn đối tượng, vùng cấp phát dự phòng và thư viện. Cần đo trên môi trường chạy thực tế.

Hàng đợi dùng `vector` cùng chỉ số `head`; không xóa phần tử đầu vì thao tác ấy dồn các phần tử còn lại. Không dùng đệ quy nên đường đi dài không phụ thuộc giới hạn ngăn xếp lời gọi.

## 5. Bộ kiểm tra phải xác nhận những gì?

Một đường chuẩn chỉ là một nhân chứng, không phải đáp án duy nhất. Bộ kiểm tra đúng nên tính **khoảng cách ngắn nhất chuẩn** rồi kiểm tra đường của chương trình.

Gọi `best` là khoảng cách từ BFS tham chiếu; dùng `-1` nếu không tới được `B`.

### Nếu chương trình in NO

Chỉ chấp nhận khi `best == -1`. Không được tin `NO` chỉ vì không có chuỗi đường đi để mô phỏng.

### Nếu chương trình in YES

Phải kiểm tra đồng thời:

1. Cú pháp đủ cờ `YES`, số bước `k` và chuỗi đường đi; không có token thừa.
2. `k` là số nguyên không âm và bằng độ dài chuỗi.
3. Mỗi ký tự thuộc `U, D, L, R`.
4. Bắt đầu từ `A`; từng bước đều nằm trong lưới và không đi vào `#`.
5. Sau bước cuối cùng, đang đứng tại `B`.
6. `best != -1` và `k == best`.

Chỉ kiểm tra `k == best` vẫn có thể chấp nhận chuỗi đi xuyên tường. Chỉ mô phỏng tới `B` lại có thể chấp nhận đường đi vòng. Cần cả **tính hợp lệ** lẫn **tính tối ưu**.

Không dùng khoảng cách Manhattan `|rA-rB| + |cA-cB|` thay cho BFS tham chiếu. Nó chỉ là cận dưới; tường có thể buộc đi vòng hoặc làm đích hoàn toàn không tới được.

### Không nhất thiết cấm lặp lại ô

Bộ kiểm tra không cần thêm điều kiện “mỗi ô chỉ đi qua một lần”. Nếu mọi bước hợp lệ, kết thúc tại `B` và độ dài bằng khoảng cách tối ưu thì đường đi đã đáp ứng đề. Một vòng lặp thừa sẽ bị loại bởi kiểm tra độ dài.

Cũng không cần yêu cầu đường đi bắt đầu bằng một hướng cụ thể, hay yêu cầu thứ tự từ điển. Những điều kiện này không thuộc hợp đồng bài toán.

## 6. Bộ kiểm tra cục bộ bằng Python 3

Đây là công cụ đọc **tệp đầu vào** và **tệp đầu ra của lời giải**, không phải chương trình đem nộp cho bài Labyrinth.

Thiết kế tham chiếu khác với lời giải C++:

- Chỉ tính khoảng cách bằng BFS theo từng lớp, không dựng chuỗi chuẩn.
- Dùng `bytearray` để đánh dấu, `deque` chứa mã ô.
- Sau đó mô phỏng độc lập chuỗi của lời giải.

Không có đường chuẩn nào được dùng để so nguyên văn. Khoảng trắng giữa các token được bỏ qua; ký tự cờ và hướng phân biệt hoa/thường. Với `YES`, bộ kiểm tra yêu cầu đúng ba token; với `NO`, đúng một token. Vì hai đầu mút khác nhau, một đầu ra `YES` hợp lệ luôn có chuỗi không rỗng.

Lưu mã sau thành `check_1193.py` khi tự thực hành:

```python
from collections import deque
from pathlib import Path
import sys


def read_case(filename):
    parts = Path(filename).read_text(encoding="ascii").split()
    if len(parts) < 2:
        raise ValueError("Thiếu n, m")

    n, m = map(int, parts[:2])
    if not (1 <= n <= 1000 and 1 <= m <= 1000):
        raise ValueError("n, m ngoài miền của bài")

    rows = parts[2:]
    if len(rows) != n or any(len(row) != m for row in rows):
        raise ValueError("Số hàng hoặc số cột không khớp")

    flat = "".join(rows)
    if any(ch not in ".#AB" for ch in flat):
        raise ValueError("Ký tự lưới không hợp lệ")
    if flat.count("A") != 1 or flat.count("B") != 1:
        raise ValueError("Lưới phải có đúng một A và một B")

    return n, m, flat, flat.index("A"), flat.index("B")


def shortest_distance(n, m, flat, start, target):
    seen = bytearray(n * m)
    seen[start] = 1
    que = deque([start])
    distance = 0

    while que:
        # Chỉ lấy đúng những ô đang có trong lớp hiện tại.
        layer_size = len(que)
        for _ in range(layer_size):
            u = que.popleft()
            if u == target:
                return distance

            r, c = divmod(u, m)
            for nr, nc in ((r - 1, c), (r + 1, c),
                           (r, c - 1), (r, c + 1)):
                if not (0 <= nr < n and 0 <= nc < m):
                    continue
                v = nr * m + nc
                if flat[v] == "#" or seen[v]:
                    continue
                seen[v] = 1
                que.append(v)

        distance += 1

    return -1


def validate_output(n, m, flat, start, target, answer):
    best = shortest_distance(n, m, flat, start, target)
    tokens = answer.split()

    if not tokens:
        return False, "Đầu ra rỗng"

    if tokens[0] == "NO":
        if len(tokens) != 1:
            return False, "Có token thừa sau NO"
        if best != -1:
            return False, "In NO dù tồn tại đường đi"
        return True, "NO đúng: đích không tới được"

    if tokens[0] != "YES":
        return False, "Token đầu phải là YES hoặc NO"
    if len(tokens) != 3:
        return False, "YES cần đúng số bước và chuỗi đường đi"

    raw_k, route = tokens[1], tokens[2]
    if not raw_k.isdecimal():
        return False, "Số bước phải gồm các chữ số thập phân"
    try:
        k = int(raw_k)
    except ValueError:
        return False, "Số bước không đọc được hoặc quá lớn"

    if k != len(route):
        return False, "Số bước khai báo khác độ dài chuỗi"
    if k > n * m - 1:
        return False, "Đường dài hơn chặn của một đường ngắn nhất"
    if best == -1:
        return False, "In YES nhưng đích không tới được"

    delta = {"U": (-1, 0), "D": (1, 0),
             "L": (0, -1), "R": (0, 1)}
    r, c = divmod(start, m)

    for step, ch in enumerate(route, 1):
        if ch not in delta:
            return False, f"Ký tự hướng không hợp lệ ở bước {step}"

        dr, dc = delta[ch]
        nr, nc = r + dr, c + dc

        # Kiểm tra biên trước khi dùng chỉ số mảng.
        if not (0 <= nr < n and 0 <= nc < m):
            return False, f"Vượt biên ở bước {step}"
        if flat[nr * m + nc] == "#":
            return False, f"Đi vào tường ở bước {step}"

        r, c = nr, nc

    if r * m + c != target:
        return False, "Đường không kết thúc tại B"
    if k != best:
        return False, f"Đường hợp lệ nhưng dài {k}, tối ưu là {best}"

    return True, f"Đường hợp lệ và ngắn nhất, độ dài {best}"


def main():
    if len(sys.argv) != 3:
        print("Cách dùng: python3 check_1193.py case.in actual.out")
        return 2

    try:
        case = read_case(sys.argv[1])
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"CASE_ERROR: {exc}")
        return 2

    try:
        answer = Path(sys.argv[2]).read_text(encoding="ascii")
    except (OSError, UnicodeError) as exc:
        print(f"OUTPUT_ERROR: {exc}")
        return 1

    ok, reason = validate_output(*case, answer)
    print(("ACCEPT: " if ok else "REJECT: ") + reason)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

Quy ước mã thoát:

| Mã | Ý nghĩa |
|---|---|
| `0` | Bộ kiểm tra chấp nhận đầu ra |
| `1` | Đầu ra bị loại hoặc không đọc được |
| `2` | Cách gọi sai hoặc tệp ca thử không hợp lệ |

Tách lỗi của tệp ca thử khỏi lỗi của lời giải giúp tránh sửa thuật toán chỉ vì bộ sinh tạo lưới thiếu `A` hoặc `B`.

### Cách dùng trong buổi luyện

Ví dụ trên môi trường có `g++` và `python3`:

```sh
g++ -std=c++17 -O2 -Wall -Wextra main.cpp -o labyrinth
./labyrinth < case.in > actual.out
python3 check_1193.py case.in actual.out
```

Đây là các lệnh minh họa để người học tự chạy, không phải kết quả đã chạy hay kết quả chấm từ CSES. Nếu dùng hệ điều hành hoặc tên lệnh khác, ghi lại lệnh tương ứng trong nhật ký.

Bộ kiểm tra này phục vụ luyện cục bộ. Nó đọc toàn bộ tệp đầu ra vào bộ nhớ và không tự quản lý thời gian chạy của lời giải. Khi xây hệ thống chấm cho chương trình không tin cậy, cần thêm giới hạn kích thước đầu ra, thời gian và bộ nhớ ở tiến trình chạy ngoài; đó không phải trách nhiệm của kiểm tra đường đi.

## 7. Tự đối chiếu ca chính và kiểm thử chính bộ kiểm tra

### Hai kết quả đều đúng

Với lưới:

```text
3 3
A..
.#.
..B
```

Hai đường ngắn nhất là `RRDD` và `DDRR`, đều dài 4. Bộ kiểm tra phải chấp nhận cả:

```text
YES
4
RRDD
```

và:

```text
YES
4
DDRR
```

Khoảng cách Manhattan giữa hai góc là 4 nên mọi đường đều cần ít nhất 4 bước. Cả hai chuỗi đạt được 4 bước và không vào tường, vì vậy tối ưu. Với đúng 4 bước, chỉ có thể dùng hai bước phải và hai bước xuống; những cách xen kẽ còn lại đều chạm ô tường ở giữa. Do đó ca này có đúng hai đường ngắn nhất.

Các lớp BFS là:

```text
0 1 2
1 # 3
2 3 4
```

Cấu hình thứ tự hướng trong mã C++ có thể chọn một trong hai đường. Không sửa lời giải chỉ vì chuỗi khác một kết quả minh họa.

### Các đầu ra phải bị loại

Mỗi dòng dưới đây là **một lần thử độc lập** trên cùng ca chính. Dấu cách biểu diễn khoảng trắng giữa các token, không phải dữ liệu để nối các ca thành một đầu ra.

| Đầu ra thử | Kết quả cần có | Lý do |
|---|---|---|
| `YES 4 RDDR` | Loại | Bước thứ 2 đi vào tường ở hàng 2, cột 2 nếu đếm từ 1 |
| `YES 5 URRDD` | Loại | Bước đầu đi ra ngoài lưới |
| `YES 4 RRDU` | Loại | Các bước hợp lệ nhưng kết thúc ở ô khác B |
| `YES 6 RLRRDD` | Loại | Tới B hợp lệ nhưng đi vòng, dài hơn 4 |
| `YES 5 RRDD` | Loại | Số bước khai báo khác độ dài chuỗi |
| `YES 4 RRDX` | Loại | `X` không phải hướng cho phép |
| `NO` | Loại | B vẫn tới được |
| `YES 4 RRDD EXTRA` | Loại | Có token thừa |

Thử đầu ra rỗng và một đầu ra chỉ có `YES` để chắc rằng bộ kiểm tra báo lỗi thay vì tự truy cập token không tồn tại.

### Ca bổ sung cho lời giải và tham chiếu

| Tình huống | Đầu vào đầy đủ | Tự đối chiếu |
|---|---|---|
| Hai ô kề ngang | `1 2`, hàng `AB` | Khoảng cách 1, đường `R` |
| Một hàng | `1 4`, hàng `A..B` | Khoảng cách 3, đường `RRR` |
| Một cột | `4 1`, các hàng `A`, `.`, `.`, `B` | Khoảng cách 3, đường `DDD` |
| Bị ngăn hoàn toàn | `1 3`, hàng `A#B` | Chỉ `NO` được chấp nhận |
| Phải đi vòng | `3 4`, các hàng `A#..`, `.#B.`, `....` | Khoảng cách 5, một đường là `DDRRU` |

Trong bảng, các phần sau `n m` nằm trên các dòng riêng của tệp đầu vào. Ở ca đi vòng, khoảng cách Manhattan là 3 nhưng không thực hiện được vì tường; không được dùng nó làm đáp án chuẩn.

## 8. Mở rộng kiểm thử mà vẫn biết mình đang kiểm tra gì

### Sinh ca nhỏ và đối chiếu độc lập

Tách bộ sinh khỏi lời giải và bộ kiểm tra. Có thể dùng một seed cố định, chẳng hạn 17, để tái tạo cùng một lô ca:

1. Chọn kích thước nhỏ sao cho có ít nhất hai ô.
2. Chọn hai vị trí khác nhau đặt `A`, `B`.
3. Các ô còn lại được đặt tường hoặc để trống theo xác suất đã ghi lại.
4. Lưu từng đầu vào ra tệp, không chỉ lưu seed.
5. Chạy lời giải, lưu nguyên đầu ra và đưa vào bộ kiểm tra.

Nếu muốn kiểm tra cả BFS tham chiếu, trên lưới rất nhỏ có thể dựng rõ đồ thị các ô đi được rồi dùng Floyd–Warshall tính khoảng cách. Cách này chậm `O(V³)`, chỉ dành cho ca nhỏ, nhưng độc lập hơn việc sao chép nguyên BFS của lời giải thành “đáp án chuẩn”.

Không vét cạn mọi đường đi trên lưới lớn: số đường có thể bùng nổ. Mục tiêu của ca nhỏ là kiểm tra tính đúng; mục tiêu của ca lớn là kiểm tra tài nguyên.

### Biến đổi ca để bắt lỗi

Một số quan hệ hữu ích:

- **Quay lưới 180 độ, giữ ký tự A và B trên ô tương ứng:** khoảng cách tối ưu không đổi.
- **Đổi chỗ A và B:** khả năng tới được và khoảng cách không đổi; đường đi sẽ đảo thứ tự và đổi các hướng đối nhau.
- **Thêm tường vào một ô trống:** không thể tạo khoảng cách ngắn hơn; có thể khiến đích không tới được.
- **Bỏ một tường:** không thể làm khoảng cách ngắn nhất lớn hơn nếu trước đó đã tới được đích.

Không so sánh giá trị `-1` như một khoảng cách thông thường trong hai quan hệ cuối. `-1` biểu diễn không có đường, phải xử lý riêng.

### Kiểm tra lưới lớn

Dùng lưới lớn gần giới hạn và một hành lang ngoằn ngoèo để phát hiện:

- Mang cả chuỗi theo mỗi trạng thái, dẫn tới sao chép quá nhiều.
- Đánh dấu quá muộn, khiến hàng đợi có trạng thái trùng.
- Dùng đệ quy để truy vết, gặp giới hạn ngăn xếp.
- Chỉ kiểm tra chỉ số phẳng mà quên kiểm tra cột, làm bước phải ở cuối hàng “nhảy” sang đầu hàng sau.
- Không khởi tạo lại hàng đợi, dấu vết hoặc cờ đã thấy khi tự viết chương trình chạy nhiều ca liên tiếp.

Đề chính có một lưới trong mỗi lần chạy. Chạy nhiều tệp liên tiếp hoặc gọi một hàm giải nhiều lần là kỹ thuật tự kiểm tra, không phải lý do để tự thêm số lượng test vào định dạng đầu vào của đề.

## 9. Đọc lỗi và ghi lại một lượt luyện

| Biểu hiện | Chỗ nên kiểm tra trước |
|---|---|
| Đường dài đúng nhưng bộ kiểm tra báo xuyên tường | Quy ước hàng/cột, chiều hướng, đảo chuỗi |
| Đường tới đích nhưng dài hơn tối ưu | Dùng DFS, dấu vết bị ghi đè, hoặc logic hàng đợi sai |
| In NO khi có đường | Quên coi A/B là ô đi được, đánh dấu sai, bỏ sót hướng |
| Chạy chậm khi mê cung dài | Sao chép chuỗi hoặc xóa đầu `vector` |
| Chỉ lỗi ở mép lưới | Kiểm tra biên trước truy cập, không cho quấn hàng |
| Loại một đường đúng khác đáp án mẫu | Bộ kiểm tra đang so nguyên văn thay vì kiểm tra ngữ nghĩa |

Mỗi lượt luyện nên lưu:

```text
Mã đề: CSES 1193
Môi trường: phiên bản trình biên dịch/trình thông dịch, lệnh chạy
Ca thử: tên tệp, seed nếu sinh ngẫu nhiên, kích thước và đặc điểm
Đầu ra lời giải: giữ nguyên tệp
Kết quả cục bộ: ACCEPT/REJECT và bước lỗi đầu tiên nếu có
Kết quả trên hệ thống chấm: chỉ ghi khi thực sự đã chấm
Tài nguyên: thời gian đọc, xử lý, xuất và bộ nhớ nếu đo được
Nguyên nhân sai đầu tiên:
Sửa đổi đã thực hiện:
Ca cần chạy lại:
```

Khi có lỗi, giữ lại ca đầu tiên làm hai bên bất đồng. Rút gọn lưới trong khi vẫn giữ đúng một `A`, một `B` và vẫn tái hiện lỗi trước khi sửa. Một ca nhỏ cùng thông báo “đi vào tường ở bước 2” thường hữu ích hơn hàng loạt tệp lớn không rõ nguyên nhân.

## Kết luận

BFS giải phần tối ưu vì mỗi bước có chi phí như nhau. Dấu vết một ký tự cho mỗi ô đủ để dựng đường đi mà không sao chép chuỗi trong hàng đợi. Bộ kiểm tra phải mô phỏng từng bước, kiểm tra đích và so độ dài với một khoảng cách tối ưu tính độc lập. Với ca `A..`, `.#.`, `..B`, cả `RRDD` và `DDRR` đều là lời giải đúng; việc chấp nhận cả hai là yêu cầu về tính đúng của bộ kiểm tra, không phải sự nới lỏng bài toán.
