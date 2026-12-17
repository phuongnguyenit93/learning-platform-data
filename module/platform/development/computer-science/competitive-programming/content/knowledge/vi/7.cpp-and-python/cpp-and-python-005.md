# Thử duyệt cây dạng đường thẳng và thay đệ quy bằng ngăn xếp tường minh trong hai ngôn ngữ

DFS trên một cây có `n` đỉnh có thể chỉ mất `O(n)` thời gian nhưng vẫn tạo chuỗi gần `n` lời gọi đệ quy đang hoạt động. Cây dạng đường thẳng là ca kiểm tra trực tiếp cho tình huống này: nếu bắt đầu từ một đầu, muốn tới đầu còn lại phải đi sâu qua mọi đỉnh.

Bài học dùng tình huống thực hành `luyen-de-theo-ma`: thử riêng đường thẳng **100.000 đỉnh**, ghi giới hạn môi trường và so sánh đệ quy với ngăn xếp tường minh trong C++ và Python. Sau đó dùng ca sáu đỉnh của CSES 1666 để kiểm tra việc chuyển từ duyệt một cây sang duyệt mọi thành phần liên thông.

Các số đỉnh, cạnh và đáp án dưới đây là dữ kiện để tự đối chiếu. Bài không khẳng định đã thực thi bốn phiên bản, không tạo số đo tốc độ và không ghi nhận một kết quả chấm chưa có.

## 1. Mục tiêu của phép thử phải rõ ràng

Phép thử cục bộ dùng đầu vào:

```text
n m
m dòng cạnh vô hướng u v
```

Với phần thử cây, dữ liệu được bảo đảm là một cây liên thông, các đỉnh từ `1` đến `n`, gốc ở đỉnh `1`. Trong mã, có thể chuyển sang chỉ số từ `0`.

Mỗi phiên bản cần xác nhận hai đại lượng:

1. Số đỉnh đã thăm từ gốc.
2. Độ sâu lớn nhất của cây có gốc, quy ước gốc có độ sâu `1`.

Đây là định dạng kết quả **của thí nghiệm cục bộ**, không phải định dạng nộp CSES 1666. Với đường thẳng `1-2-...-100000`, kết quả mong đợi là:

```text
100000 100000
```

Một bản chạy nhanh nhưng chỉ thăm một phần cây không được dùng làm bằng chứng rằng cách cài đặt tốt hơn.

## 2. Tạo đúng đường thẳng 100.000 đỉnh

Dữ liệu cần có:

```text
n = 100000
m = 99999
Các cạnh: (1,2), (2,3), ..., (99999,100000)
```

Bộ sinh có thể viết riêng như sau để người học chạy, không gộp vào hai lời giải:

```python
n = 100000
with open("chain_100000.in", "w", encoding="ascii", newline="\n") as target:
    target.write(f"{n} {n - 1}\n")
    for vertex in range(1, n):
        target.write(f"{vertex} {vertex + 1}\n")
```

Lưu chính tệp đã sinh rồi cho mọi phiên bản đọc cùng tệp đó. Dữ liệu hình dây này xác định hoàn toàn, không cần seed ngẫu nhiên. Nếu bổ sung các cây ngẫu nhiên, ghi seed và lưu đầu vào thực tế, thay vì giả định hai bộ sinh ở hai ngôn ngữ sẽ tạo cùng cây khi dùng cùng seed.

Không xây đường thẳng bằng một hàm sinh đệ quy; mục tiêu là kiểm tra bộ duyệt, không để bộ sinh thất bại trước khi tạo xong dữ liệu.

### Ca nhỏ để đọc bằng mắt

```text
5 4
1 2
2 3
3 4
4 5
```

Kết quả cục bộ phải là:

```text
5 5
```

Hãy xác nhận ca nhỏ trước khi chạy kích thước `100000`.

## 3. Vì sao hình dây làm đệ quy sâu?

DFS đệ quy bắt đầu từ đỉnh `1` tạo chuỗi lời gọi có dạng:

```text
dfs(1)
  dfs(2)
    dfs(3)
      ...
        dfs(100000)
```

Khi lời gọi cuối đang hoạt động, những lời gọi cha chưa kết thúc. Độ sâu logic do riêng DFS tạo ra là `100000` khung, ngoài các khung của hàm bao quanh hoặc môi trường thực thi.

Số đỉnh là `n`, mỗi cạnh chỉ được xét một số lần hằng số, nên thời gian vẫn là `O(n)`. Điều đó không làm bộ nhớ lời gọi thành hằng số.

Có thể ước lượng tăng trưởng:

```text
Bộ nhớ cho các lời gọi đang hoạt động
    phụ thuộc độ sâu × dữ liệu giữ trong mỗi khung
```

Không có một kích thước khung cố định áp dụng cho mọi bản biên dịch hoặc mọi trình thông dịch. Tham số, biến cục bộ, trạng thái vòng lặp và cơ chế triển khai đều ảnh hưởng bộ nhớ thực.

## 4. Bản đệ quy dùng làm đối chiếu cục bộ

### 4.1. C++

Giả sử `graph` là danh sách kề và `seen` đã được khởi tạo bằng `false`:

```cpp
void dfs_recursive(
    int v,
    int depth,
    const vector<vector<int>>& graph,
    vector<char>& seen,
    int& count,
    int& maximum_depth
) {
    seen[v] = true;
    ++count;
    maximum_depth = max(maximum_depth, depth);

    for (int to : graph[v]) {
        if (!seen[to]) {
            dfs_recursive(to, depth + 1, graph, seen,
                          count, maximum_depth);
        }
    }
}
```

Lần gọi bắt đầu:

```cpp
vector<char> seen(n, false);
int count = 0;
int maximum_depth = 0;
dfs_recursive(0, 1, graph, seen, count, maximum_depth);
```

Hàm chỉ tạo một lần thăm cho mỗi đỉnh, nhưng trên hình dây vẫn giữ một chuỗi lời gọi dài. C++ không quy định một con số độ sâu an toàn chung cho mọi chương trình và hệ thống chấm.

Không dựa vào giả định rằng trình biên dịch sẽ tự biến mọi DFS thành vòng lặp. Khả năng tối ưu cụ thể không thay thế được một bảo đảm về trường hợp xấu nhất của bản cài đặt.

### 4.2. Python

```python
def traverse_recursive(graph):
    seen = bytearray(len(graph))
    count = 0
    maximum_depth = 0

    def dfs(vertex, depth):
        nonlocal count, maximum_depth
        seen[vertex] = 1
        count += 1
        maximum_depth = max(maximum_depth, depth)

        for neighbor in graph[vertex]:
            if not seen[neighbor]:
                dfs(neighbor, depth + 1)

    dfs(0, 1)
    return count, maximum_depth
```

Python có một giới hạn đệ quy có thể kiểm tra bằng `sys.getrecursionlimit()`. `sys.setrecursionlimit()` thay đổi giới hạn của trình thông dịch, nhưng không cấp thêm bộ nhớ hay tạo một bảo đảm cho mọi nền tảng; tài liệu Python nêu giới hạn có thể dùng phụ thuộc nền tảng và đặt quá cao có thể làm tiến trình dừng bất thường. [Tài liệu `getrecursionlimit` và `setrecursionlimit`](https://docs.python.org/3/library/sys.html#sys.setrecursionlimit).

Do đó, không lấy câu “đã gọi `setrecursionlimit`” làm kết luận rằng DFS trên `100000` đỉnh chắc chắn chạy được. Cần ghi phiên bản, cách triển khai Python và kết quả thật trong môi trường đang thử.

Nếu bản đệ quy gặp `RecursionError` hoặc dừng trước khi hoàn tất, ghi đúng hiện tượng đó. Không dùng kết quả dở dang như một lần duyệt thành công, và không tiếp tục một thí nghiệm khác trên mảng `seen` đã bị cập nhật một phần mà chưa khởi tạo lại.

## 5. Thay chuỗi lời gọi bằng ngăn xếp các đỉnh đang chờ

Nếu chỉ cần thăm các đỉnh và biết độ sâu trong cây, có thể giữ cặp:

```text
(đỉnh cần xử lý, độ sâu của đỉnh)
```

trong một ngăn xếp tường minh.

Cách làm:

1. Đánh dấu gốc và thêm `(gốc, 1)`.
2. Lấy một cặp ra, cập nhật số đỉnh và độ sâu lớn nhất.
3. Với mỗi hàng xóm chưa thăm, đánh dấu ngay và thêm nó với độ sâu tăng `1`.
4. Lặp đến khi ngăn xếp rỗng.

Đánh dấu khi thêm giúp mỗi đỉnh xuất hiện trong danh sách chờ nhiều nhất một lần.

Trên cây, đường từ gốc đến mỗi đỉnh là duy nhất. Vì vậy độ sâu gán từ cha sang con là độ sâu đúng, không phụ thuộc việc các con được xử lý theo thứ tự nào.

## 6. Chương trình C++ lặp cho thí nghiệm cây

```cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

pair<int, int> traverse_iterative(const vector<vector<int>>& graph) {
    int n = static_cast<int>(graph.size());
    vector<char> seen(n, false);
    vector<pair<int, int>> pending;

    seen[0] = true;
    pending.push_back({0, 1});

    int count = 0;
    int maximum_depth = 0;

    while (!pending.empty()) {
        auto state = pending.back();
        pending.pop_back();
        int vertex = state.first;
        int depth = state.second;

        ++count;
        maximum_depth = max(maximum_depth, depth);

        for (int neighbor : graph[vertex]) {
            if (seen[neighbor]) continue;
            seen[neighbor] = true;
            pending.push_back({neighbor, depth + 1});
        }
    }

    return {count, maximum_depth};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;
    vector<vector<int>> graph(n);

    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    auto result = traverse_iterative(graph);
    cout << result.first << ' ' << result.second << '\n';
}
```

Tiền điều kiện của thí nghiệm là `n ≥ 1` và đồ thị là cây liên thông. Trên dữ liệu đó, hàm thăm toàn bộ cây và kết quả đầu tiên bằng `n`.

`pending` là cấu trúc dữ liệu do chương trình quản lý, không phải chuỗi gọi DFS. Tuy nhiên, nó vẫn chiếm bộ nhớ và phải được tính trong giới hạn tổng.

Để thử bản đệ quy trên cùng khung chương trình, giữ nguyên cách đọc và cấu trúc `graph`, chỉ thay lời gọi xử lý bằng hàm đệ quy với trạng thái mới. Không thay cả cách đọc hoặc bỏ bớt công việc rồi quy chênh lệch thời gian riêng cho đệ quy.

## 7. Chương trình Python lặp trên cùng dữ liệu

```python
import sys


def traverse_iterative(graph):
    seen = bytearray(len(graph))
    seen[0] = 1
    pending = [(0, 1)]

    count = 0
    maximum_depth = 0

    while pending:
        vertex, depth = pending.pop()
        count += 1
        maximum_depth = max(maximum_depth, depth)

        for neighbor in graph[vertex]:
            if seen[neighbor]:
                continue
            seen[neighbor] = 1
            pending.append((neighbor, depth + 1))

    return count, maximum_depth


def main():
    source = sys.stdin.buffer
    n, m = map(int, source.readline().split())
    graph = [[] for _ in range(n)]

    for _ in range(m):
        u, v = map(int, source.readline().split())
        u -= 1
        v -= 1
        graph[u].append(v)
        graph[v].append(u)

    count, maximum_depth = traverse_iterative(graph)
    print(count, maximum_depth)


if __name__ == "__main__":
    main()
```

`list.append()` và `list.pop()` ở cuối danh sách biểu diễn ngăn xếp. Không dùng `pop(0)` để thay thế: nó lấy ở đầu và có chi phí dịch các phần tử, đồng thời thay đổi cách tổ chức xử lý.

`bytearray` được dùng cho các cờ `0/1`. Các phần khác vẫn có chi phí đối tượng: danh sách kề, số nguyên và các cặp trong `pending`. Không suy ra rằng Python dùng đúng cùng số byte với mảng hoặc cặp số trong C++.

Cách lặp không cần tăng giới hạn đệ quy cho DFS này, vì không có chuỗi lời gọi đệ quy theo chiều sâu cây.

## 8. Chứng minh bản lặp giữ đúng yêu cầu trên cây

### 8.1. Không thêm một đỉnh nhiều lần

Một đỉnh được đánh dấu ngay khi đưa vào `pending`. Mọi lần gặp lại đều bỏ qua nó. Vì thế mỗi đỉnh được thêm và lấy ra nhiều nhất một lần.

### 8.2. Không bỏ sót đỉnh

Gốc được thêm đầu tiên. Khi một đỉnh đã được xử lý, mọi hàng xóm chưa được phát hiện đều được thêm. Với mỗi đỉnh trong cây, xét đường duy nhất từ gốc tới nó; lần lượt theo đường này, nếu cha được xử lý thì con sẽ được phát hiện. Do cây liên thông, mọi đỉnh cuối cùng đều được thêm và xử lý.

### 8.3. Độ sâu được gán đúng

Gốc có độ sâu `1`. Nếu một đỉnh có độ sâu đúng `d`, các con trong cây có độ sâu `d + 1`. Khi thêm hàng xóm chưa thăm, nó nằm phía tiếp theo trên đường duy nhất từ gốc, nên độ sâu gán đúng.

Theo quy nạp dọc đường từ gốc, mọi độ sâu đều đúng. Lấy cực đại của chúng cho chiều cao theo quy ước đếm số đỉnh trên đường.

### 8.4. Dừng và độ phức tạp

Chỉ có hữu hạn `n` đỉnh, mỗi đỉnh được thêm nhiều nhất một lần; vòng lặp vì vậy dừng. Mỗi danh sách kề được xét một lần, tổng thời gian `O(n + m)`, với cây là `O(n)`.

Bộ nhớ cho đồ thị, đánh dấu và cấu trúc chờ là `O(n + m)` trong trường hợp tổng quát. Bản lặp loại bỏ độ sâu lời gọi tuyến tính, không loại bỏ nhu cầu lưu đồ thị.

## 9. Số đỉnh đang chờ không phải độ sâu lời gọi

Đây là một khác biệt quan trọng của cách chuyển đổi vừa dùng.

Trên đường thẳng bắt đầu từ đầu mút, sau khi lấy một đỉnh ra chỉ có tối đa một hàng xóm chưa thăm để thêm. `pending` có thể chỉ chứa một đỉnh mỗi lần, dù độ sâu cây tăng tới `100000`.

Trên cây hình sao bắt đầu từ tâm, một lần xử lý tâm có thể thêm `n - 1` lá cùng lúc. Ngăn xếp đỉnh chờ khi đó lớn, dù chiều sâu cây chỉ bằng `2`.

| Cấu trúc, với `n ≥ 2` | Độ sâu logic của DFS đệ quy | Số phần tử chờ lớn nhất của mẫu lặp trên |
|---|---:|---:|
| Hình dây, bắt đầu ở đầu | `n` | 1 |
| Hình sao, bắt đầu ở tâm | 2 | `n - 1` |

Các con số ở bảng là tính chất của đúng mẫu xử lý và thứ tự thêm đã nêu, không phải quy tắc cho mọi kiểu ngăn xếp tường minh.

Nếu mô phỏng đầy đủ từng khung gọi đệ quy bằng cặp `(đỉnh, hàng xóm tiếp theo)`, hình dây lại cần `O(n)` khung đang chờ. Mẫu đó giữ trạng thái cha chưa hoàn tất; mẫu chỉ đỉnh phía trên không giữ toàn bộ chuỗi cha khi chưa cần.

Vì vậy, khi đo, hãy ghi riêng:

- Độ sâu logic của cây hoặc chuỗi gọi.
- Số phần tử lớn nhất trong cấu trúc chờ.
- Bộ nhớ đỉnh của toàn tiến trình.

Ba đại lượng không thể thay thế lẫn nhau.

## 10. Khi nào một ngăn xếp đỉnh chưa đủ?

Bài thăm đỉnh chỉ cần thực hiện công việc khi lấy đỉnh ra. Nhưng nhiều thuật toán còn cần làm việc sau khi con hoàn tất.

Ví dụ tính kích thước cây con:

```text
size[v] = 1
với mỗi con u:
    xử lý u
    size[v] += size[u]
```

Nếu cộng `size[u]` ngay khi vừa thêm `u` vào ngăn xếp, kết quả của `u` có thể chưa có.

Một cách phù hợp là:

1. Tạo mảng cha và một thứ tự mà cha đứng trước con.
2. Khởi tạo mọi kích thước bằng `1`.
3. Duyệt thứ tự ngược, cộng kích thước mỗi đỉnh khác gốc vào cha.

Trên hình dây gốc `1`, kích thước cây con theo vị trí đầu vào là:

```text
100000, 99999, ..., 1
```

Nếu kiểm tra bằng tổng tất cả các kích thước, tổng bằng:

```text
100000 × 100001 / 2 = 5000050000
```

Giá trị kiểm tra này vượt số nguyên có dấu 32 bit, dù từng kích thước riêng không vượt `100000`. Trong C++, phải dùng kiểu rộng ngay trong phép nhân, chẳng hạn `1LL * n * (n + 1) / 2`.

Nếu thuật toán cần chính xác các thời điểm vào, quay lại từ con và thoát, hãy dùng khung có chỉ số hàng xóm tiếp theo. Không tự thay mọi hàm đệ quy bằng mẫu chỉ lưu đỉnh rồi cho rằng hành vi luôn giữ nguyên.

## 11. Chuyển sang đồ thị tổng quát cần giữ đúng điều gì?

Các hàm có `seen` phía trên vẫn có thể tìm tập đỉnh đến được trong đồ thị có chu trình. Tuy nhiên, độ sâu do mẫu lặp gán có thể thuộc một cây phát hiện khác với DFS đệ quy, vì mẫu lặp đánh dấu nhiều hàng xóm trước khi đi sâu.

Do đó:

- Trên cây, độ sâu từ gốc được xác định duy nhất nên hai cách cho cùng đại lượng đang kiểm tra.
- Trên đồ thị tổng quát, không dùng độ sâu của mẫu này như khoảng cách ngắn nhất; nếu cần khoảng cách theo số cạnh, đó là yêu cầu khác.
- Nếu thuật toán dựa trên cây DFS cụ thể hoặc thời điểm thoát, cần cách mô phỏng đủ trạng thái.
- Nếu chỉ cần thành phần liên thông, khác biệt thứ tự không làm đổi tập đỉnh trong mỗi thành phần.

Chỉ bỏ qua đỉnh cha mà không có `seen` có thể đủ cho cây, nhưng không phải lời giải chung cho đồ thị có chu trình. Hãy giữ tiền điều kiện của từng mẫu rõ ràng.

## 12. Áp dụng ca sáu đỉnh của CSES 1666

[CSES 1666 — Building Roads](https://cses.fi/problemset/task/1666) yêu cầu thêm ít đường nhất để mọi đỉnh liên thông và xuất các đường cần thêm; chấp nhận bất kỳ nghiệm hợp lệ. Trang đề giới hạn đến `100000` đỉnh và `200000` cạnh, tại thời điểm đối chiếu hiển thị `1.00 s`, `512 MB`. Đọc lại định dạng và giới hạn trước khi nộp. [Nguồn đề chính thức](https://cses.fi/problemset/task/1666).

Dùng đúng ca tự kiểm tra:

```text
6 3
1 2
2 3
4 5
```

Có ba thành phần:

```text
{1, 2, 3}, {4, 5}, {6}
```

Cần thêm `2` cạnh. Một đầu ra hợp lệ là:

```text
2
1 4
1 6
```

Không đòi chương trình phải in đúng hai cặp này. Chẳng hạn, nối các thành phần thành một chuỗi bằng các đại diện khác cũng có thể đúng.

### 12.1. Tìm đại diện bằng DFS lặp

Duyệt các đỉnh theo thứ tự. Nếu gặp một đỉnh chưa thăm:

1. Ghi nó làm đại diện của thành phần mới.
2. Dùng ngăn xếp lặp để đánh dấu toàn bộ thành phần.

Nếu danh sách đại diện là `r₁, r₂, …, r_c`, thêm:

```text
(r₁, r₂), (r₁, r₃), ..., (r₁, r_c)
```

Đây là cùng ý tưởng thăm đỉnh của bản lặp, bổ sung một vòng ngoài để không bỏ các thành phần ngoài gốc ban đầu.

### 12.2. Chứng minh tối thiểu

Ban đầu có `c` thành phần. Một cạnh mới có thể làm số thành phần giảm nhiều nhất `1`. Muốn còn `1` thành phần cần ít nhất `c - 1` cạnh.

Cách nối từ đại diện đầu tới mọi đại diện khác dùng đúng `c - 1` cạnh và nối tất cả thành phần. Nó đạt cận dưới, nên tối ưu.

Với ca sáu đỉnh, `c = 3`, vì vậy cần và đủ `2` cạnh. Đây là chứng minh cho số cạnh, còn tính liên thông sau khi thêm kiểm tra rằng các cặp đã xuất thực sự hiện thực hóa ý tưởng đó.

### 12.3. Kiểm tra nghiệm thay vì so một tệp đáp án cố định

Một bộ kiểm tra cục bộ nên:

- Đọc đúng số cạnh mới mà chương trình khai báo.
- Kiểm tra đầu mút hợp lệ.
- Thêm các cạnh vào đồ thị ban đầu rồi kiểm tra mọi đỉnh liên thông.
- Tính số thành phần ban đầu và xác nhận số cạnh thêm bằng `c - 1`.

Chỉ so các cặp với một đáp án mẫu cố định sẽ từ chối sai những nghiệm hợp lệ khác. Chỉ kiểm tra số `2` mà không xét các cạnh cũng chưa đủ: hai cạnh có thể nối sai hoặc không chạm tới đỉnh `6`.

Nếu dùng đường thẳng `100000` đỉnh như một đầu vào liên thông cho bài nối đường, số cạnh cần thêm là `0`. Đừng nộp dòng `100000 100000` của thí nghiệm duyệt cây: đó là hai hợp đồng đầu ra khác nhau.

## 13. Thiết kế phép đo giữa C++ và Python

### 13.1. Kiểm tra tính đúng trước

Chạy ca nhỏ, xác nhận số đỉnh và độ sâu. Đối chiếu bản đệ quy với bản lặp trên những cây nhỏ mà cả hai hoàn tất được.

Với ca lớn, đáp án của hình dây đã biết bằng lập luận cấu trúc, nên không cần lấy một bản đệ quy đã thất bại làm đối chứng.

### 13.2. Giữ dữ liệu và công việc giống nhau

Trong cùng ngôn ngữ, giữ nguyên cách đọc và cấu trúc danh sách kề khi so đệ quy với lặp. Cả hai phải thực hiện cùng yêu cầu đếm đỉnh và độ sâu.

Đo riêng nếu bạn đồng thời đổi định dạng nhập, dùng ma trận kề, bỏ tính độ sâu hoặc thêm ghi nhật ký từng đỉnh. Những thay đổi đó làm phép so không còn chỉ tập trung vào cách quản lý việc duyệt.

### 13.3. Phân biệt thời gian dựng đồ thị và thời gian duyệt

Có thể ghi:

```text
Pha 1: đọc và dựng danh sách kề
Pha 2: tạo trạng thái của bộ duyệt và thực hiện duyệt
Pha 3: kiểm tra, định dạng và xuất kết quả nhỏ
```

Nêu rõ khởi tạo `seen` nằm trong pha nào. Không tính nó cho một phiên bản rồi bỏ khỏi phiên bản khác mà không ghi chú.

Ngoài số đo pha, đo cả lần chạy đầu cuối. Dữ liệu được đọc và đồ thị được dựng là một phần của bài nộp thực tế.

### 13.4. Ghi kết quả thất bại đúng nghĩa

Một bản bị `RecursionError`, bị hệ điều hành dừng hoặc không hoàn tất trong giới hạn không có thời gian thành công để so trực tiếp với bản hoàn tất. Ghi trạng thái thất bại, thông báo hoặc mã thoát nếu thu được, và điều kiện chạy.

Nếu tự thử tăng dần kích thước để khoanh vùng, ghi những điểm đã thử. Không biến “thành công ở kích thước này” thành một giới hạn an toàn chung cho mọi chương trình hoặc môi trường.

## 14. Nhật ký môi trường và kết quả

Theo tình huống thực hành, mỗi lượt cần lưu mã đề hoặc tên ca, ca biên, kết quả chấm thực tế nếu có, nguyên nhân lần sai đầu và quyết định thử lại.

Nhật ký cho lượt hình dây nên có:

| Mục | Nội dung cần ghi |
|---|---|
| Dữ liệu | Tệp hình dây thực tế, `n = 100000`, `m = 99999` |
| Ngôn ngữ | C++, hoặc Python với cách triển khai cụ thể |
| Phiên bản | Trình biên dịch hoặc trình thông dịch thực tế |
| Lệnh | Lệnh biên dịch, tùy chọn và lệnh chạy |
| Giới hạn | Bộ nhớ, thời gian, thông tin ngăn xếp nếu biết và đo được |
| Python | Giá trị `sys.getrecursionlimit()` ở lúc thử |
| Cách duyệt | Đệ quy, ngăn xếp đỉnh hoặc khung mô phỏng đầy đủ |
| Kết quả logic | Số đỉnh đã thăm, độ sâu, có hoàn tất hay không |
| Tài nguyên | Thời gian đọc, thời gian duyệt, bộ nhớ tối đa và cách đo |
| Theo dõi lỗi | Lỗi đầu tiên, nguyên nhân đã xác định, việc cần thử lại |
| Chấm trực tuyến | Kết quả thật nếu đã nộp đúng bản; nếu chưa thì ghi chưa nộp |

Với Python, có thể xem phiên bản và giới hạn trong môi trường tự thử bằng các giá trị của `sys` và thông tin cách triển khai. Không mặc định mọi lệnh tên `python` trên mọi máy đều trỏ tới cùng một trình thông dịch.

Đo bộ nhớ đỉnh của toàn tiến trình nếu muốn so với giới hạn chấm. Kích thước nông của một đối tượng không tự bao gồm mọi danh sách con hoặc đối tượng mà nó tham chiếu.

Bảng kết quả phải được điền sau khi chạy. Trước đó, các ô thời gian, bộ nhớ và trạng thái chấm vẫn là chưa đo hoặc chưa nộp, không phải những con số có thể suy ra chỉ từ mã nguồn.

## 15. Các ca bổ sung giúp phát hiện giới hạn của cách chuyển đổi

| Ca cục bộ | Kết quả hoặc tính chất cần có |
|---|---|
| Một đỉnh, không cạnh | Thăm `1` đỉnh, độ sâu `1` |
| Hình dây `5` đỉnh | Thăm `5`, độ sâu `5` |
| Hình sao, gốc ở tâm | Thăm đủ, độ sâu `2` khi có ít nhất hai đỉnh |
| Cây cân bằng | Thăm đủ, độ sâu theo cấu trúc đã tạo |
| Đường thẳng `100000` đỉnh | Đáp án cục bộ `100000 100000` |
| Ca CSES 1666 sáu đỉnh | Ba thành phần, thêm tối thiểu hai cạnh |

Ca một đỉnh là một kiểm tra của thí nghiệm cây cục bộ; khi chuyển sang một đề cụ thể, vẫn cần kiểm tra ca đó có thuộc toàn bộ giới hạn đầu vào của đề hay không.

Đảo thứ tự các dòng cạnh hoặc thứ tự hàng xóm có thể đổi thứ tự thăm, nhưng trên cây không đổi số đỉnh và độ sâu gốc đang xét. Nếu kết quả thay đổi, cần kiểm tra cách gán độ sâu hoặc trạng thái còn sót.

Chạy nhiều bộ trong cùng một lớp thử nghiệm cũng hữu ích để phát hiện `seen`, danh sách kề hoặc bộ đếm chưa được tạo lại. Nếu định dạng nộp chỉ có một bộ, lớp thử nghiệm nhiều bộ là công cụ riêng, không tự thêm `T` vào đầu vào chính thức.

## 16. Những kết luận không nên rút ra

### “C++ luôn chịu được độ sâu 100000”

Một kết quả thành công trên một bản biên dịch và máy cụ thể không tạo ra bảo đảm cho mọi chương trình C++. Cỡ khung và giới hạn môi trường vẫn quan trọng.

### “Python chỉ cần tăng recursion limit là xong”

Giới hạn của trình thông dịch không phải tài nguyên bộ nhớ vô hạn. Cần đọc đúng tài liệu, ghi môi trường và kiểm tra thực tế; cách lặp trực tiếp loại bỏ nhu cầu về chuỗi gọi sâu của DFS này.

### “Ngăn xếp tường minh luôn cần ít bộ nhớ hơn”

Nó thay cơ chế quản lý trạng thái. Số phần tử chờ, dữ liệu trong mỗi phần tử và biểu diễn ngôn ngữ quyết định chi phí. Trên hình sao, ngăn xếp đỉnh chờ của mẫu đã nêu có thể chứa nhiều phần tử cùng lúc.

### “DFS lặp giữ nguyên mọi đặc tính của DFS đệ quy”

Không mặc nhiên. Mẫu chỉ đỉnh đủ cho tập đỉnh đến được và các đại lượng trên cây đang xét, nhưng chưa giữ đầy đủ thời điểm trở về từ con. Thuật toán cần hậu xử lý phải bổ sung thứ tự hoặc khung phù hợp.

### “Một bản đếm đúng số cạnh thêm là đủ cho CSES 1666”

Bài còn yêu cầu các cạnh cụ thể tạo liên thông và đạt số tối thiểu. Cần kiểm tra cả cấu trúc nghiệm, không chỉ dòng đầu.

## 17. Bài tập và gợi ý tự đối chiếu

### Bài 1 — Chiều sâu xấu nhất

Trên đường thẳng `100000` đỉnh, gốc ở đầu mút, vì sao DFS đệ quy có độ sâu logic `100000` dù chỉ thăm mỗi đỉnh một lần?

**Tự đối chiếu:** mỗi lời gọi phải chờ lời gọi của đỉnh tiếp theo hoàn tất. Khi tới đầu cuối, mọi đỉnh trước đó vẫn nằm trên chuỗi gọi; số việc tổng cộng tuyến tính không làm độ sâu trở thành hằng số.

### Bài 2 — Hai loại ngăn xếp

Tại sao mẫu ngăn xếp đỉnh có thể chỉ giữ một đỉnh chờ trên hình dây, nhưng mẫu mô phỏng đầy đủ khung gọi vẫn giữ nhiều khung?

**Tự đối chiếu:** mẫu đỉnh không giữ toàn bộ cha khi chưa cần công việc sau con. Mẫu khung phải giữ vị trí tiếp tục của mỗi cha chưa hoàn tất, nên phản ánh chuỗi gọi đang hoạt động.

### Bài 3 — Cây hình sao

Với gốc là tâm, so độ sâu đệ quy và số đỉnh chờ của bản lặp đưa mọi hàng xóm vào ngăn xếp. Điều này bác bỏ phát biểu tuyệt đối nào về bộ nhớ?

**Tự đối chiếu:** độ sâu là `2`, nhưng số lá chờ có thể là `n - 1`. Không thể khẳng định mọi ngăn xếp tường minh luôn có ít phần tử hơn số khung đệ quy hoặc luôn dùng ít bộ nhớ hơn.

### Bài 4 — Sau khi con hoàn tất

Bạn thay hàm tính kích thước cây con bằng một ngăn xếp đỉnh và cộng kết quả con ngay khi đưa con vào. Vì sao sai? Nêu một cách sửa không đệ quy.

**Tự đối chiếu:** con chưa có kết quả cuối cùng. Có thể tạo thứ tự cha trước con, duyệt ngược để cộng vào cha, hoặc mô phỏng khung có thời điểm thoát rõ ràng.

### Bài 5 — Ca sáu đỉnh

Với các cạnh `(1,2)`, `(2,3)`, `(4,5)`, vì sao ít nhất hai cạnh mới là cần thiết? Có cần so chính xác các cạnh với một đáp án mẫu không?

**Tự đối chiếu:** có ba thành phần, một cạnh giảm nhiều nhất một thành phần, nên cần ít nhất hai. Nối ba thành phần bằng hai cạnh đạt được cận đó. Chấp nhận mọi bộ cạnh hợp lệ làm liên thông và có số lượng tối thiểu.

### Bài 6 — Nhật ký trung thực

Một bản Python đệ quy dừng vì `RecursionError`, bản lặp hoàn tất. Có thể ghi thời gian của lần dừng sớm như một chiến thắng về tốc độ của đệ quy không?

**Tự đối chiếu:** không. Hai lần chạy không hoàn thành cùng công việc. Ghi bản đệ quy thất bại với điều kiện chạy, bản lặp có kết quả đã kiểm tra, rồi quyết định thử lại hoặc dùng cách cài đặt phù hợp.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Đã phân tích độ sâu xấu nhất theo hình dạng dữ liệu chưa?
2. Tệp đường thẳng có đúng `100000` đỉnh và `99999` cạnh liên tiếp không?
3. Mọi phiên bản có thăm đủ đỉnh và tính cùng quy ước độ sâu không?
4. Cách lặp đang lưu đỉnh chờ hay đầy đủ khung gọi, và điều đó có đủ cho thuật toán không?
5. Thời điểm đánh dấu có ngăn việc thêm trùng đỉnh không?
6. Nếu cần kết quả sau các con, thứ tự tổng hợp đã đúng chưa?
7. Nhật ký có phiên bản, lệnh, giới hạn, số đo thật và kết quả thất bại nếu có không?
8. Đã phân biệt đầu ra thí nghiệm duyệt cây với đầu ra của bài nối đường chưa?
9. Với CSES 1666, nghiệm có vừa liên thông vừa dùng số cạnh tối thiểu không?

Thử hình dây làm rõ một rủi ro mà cây ngẫu nhiên nhỏ dễ che mất. Khi chuyển sang cách lặp, hãy giữ đúng đại lượng cần tính và những thời điểm quan trọng của thuật toán, rồi kiểm tra trên cùng dữ liệu trong cả hai ngôn ngữ.