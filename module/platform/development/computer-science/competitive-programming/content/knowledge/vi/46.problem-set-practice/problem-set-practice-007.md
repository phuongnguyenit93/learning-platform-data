# Giải CSES 1666 bằng thành phần liên thông rồi kiểm tra số cạnh bổ sung tối thiểu

Trong chương **Luyện đề theo mã bài**, bài này dùng CSES 1666, thường được gọi là *Building Roads*, để luyện một quy trình hoàn chỉnh: mô hình hóa đồ thị, chứng minh số cạnh tối thiểu, dựng một đáp án hợp lệ và tự kiểm tra đáp án đó. Mục tiêu không chỉ là làm cho mọi đỉnh đi tới được nhau, mà còn phải giải thích vì sao không thể dùng ít cạnh hơn.

## 1. Đề bài dùng trong bài học

Có `n` thành phố đánh số từ `1` đến `n` và `m` con đường hai chiều. Mỗi con đường nối hai thành phố. Hãy thêm ít đường nhất để từ một thành phố bất kỳ có thể đi tới mọi thành phố khác.

- Dòng đầu: hai số nguyên `n m`.
- `m` dòng tiếp theo: mỗi dòng chứa hai đầu mút `a b` của một đường hiện có.
- Đầu ra: dòng đầu là số đường cần thêm; các dòng sau là hai đầu mút của từng đường mới.
- Có thể có nhiều đáp án đúng. Không cần tìm thứ tự hay cặp đỉnh nhỏ nhất theo từ điển.

Trong mô hình này, `n ≥ 1`, các đỉnh thuộc `[1, n]`, đồ thị vô hướng và các thành phố có thể chưa liên thông. Mỗi đường mới nối hai thành phố khác nhau. Bài học có ca kiểm tra quy mô `100.000` đỉnh; trước khi nộp, đọc giới hạn số đỉnh, số cạnh, thời gian, bộ nhớ và phiên bản ngôn ngữ hiện hành trên [trang đề CSES 1666](https://cses.fi/problemset/task/1666).

### Ca thực hành

~~~text
6 3
1 2
2 3
4 5
~~~

Hãy tự tìm:

1. Các nhóm thành phố đã đi tới được nhau.
2. Số đường ít nhất cần thêm.
3. Một danh sách đường đạt đúng số lượng đó.

Đừng đọc phần đối chiếu ngay. Nếu mới chỉ tìm được một cách nối, hãy thử chứng minh không có cách nào dùng ít hơn.

## 2. Từ đường đi tới thành phần liên thông

Hai đỉnh thuộc cùng một **thành phần liên thông** nếu tồn tại đường đi giữa chúng. Một thành phần phải chứa toàn bộ các đỉnh đi tới được từ bất kỳ đỉnh nào trong nhóm, chứ không chỉ các đỉnh kề trực tiếp.

Ví dụ, có cạnh `(1, 2)` và `(2, 3)` thì ba đỉnh `1, 2, 3` thuộc cùng một thành phần, dù chưa có cạnh `(1, 3)`. Thêm cạnh `(1, 3)` không giúp kết nối nhóm này với phần còn lại.

Đỉnh không có cạnh vẫn tạo thành một thành phần gồm một đỉnh. Do đó, phải xét mọi đỉnh từ `1` đến `n`, không chỉ các đỉnh xuất hiện trong đầu vào.

Gọi số thành phần ban đầu là `k`. Thay mỗi thành phần bằng một nút đại diện, ta thu được `k` nhóm tách rời. Vấn đề còn lại là nối các nhóm ấy.

## 3. Vì sao đáp án tối thiểu là k − 1?

Cần hai phần chứng minh: ít nhất phải thêm bao nhiêu cạnh, và có cách nào đạt đúng số đó.

### Cận dưới: không thể ít hơn k − 1

Xét tác dụng của một cạnh mới:

- Nếu hai đầu mút đã thuộc cùng một thành phần, số thành phần không giảm.
- Nếu hai đầu mút thuộc hai thành phần khác nhau, cạnh đó hợp nhất hai thành phần, nên số thành phần giảm đúng một.

Ban đầu có `k` thành phần; cuối cùng cần còn một. Mỗi cạnh giảm được nhiều nhất một thành phần, nên cần ít nhất `k − 1` cạnh.

Đây là lập luận về **số thành phần hiện tại** sau từng lần thêm cạnh. Không thể cho rằng một cạnh sẽ hợp nhất ba nhóm rời nhau cùng lúc.

### Cách dựng đạt cận dưới

Chọn một đỉnh đại diện từ mỗi thành phần:

~~~text
r[0], r[1], ..., r[k-1]
~~~

Giữ `r[0]` làm điểm nối chung, rồi thêm:

~~~text
(r[0], r[1])
(r[0], r[2])
...
(r[0], r[k-1])
~~~

Có đúng `k − 1` cạnh. Mỗi thành phần đều đi được tới thành phần chứa `r[0]`; vì các đỉnh bên trong một thành phần vốn đã nối với nhau, toàn bộ đồ thị trở nên liên thông.

Mỗi đường này cũng chắc chắn là đường mới: nếu đã có một đường trực tiếp giữa hai đại diện thuộc hai thành phần khác nhau, chúng đã phải thuộc cùng một thành phần ngay từ đầu.

Cận dưới và cách dựng trùng nhau, nên số cạnh tối thiểu chính xác là **`k − 1`**.

Có thể nối thành một chuỗi `(r[0], r[1]), (r[1], r[2]), ...` thay cho hình sao trên. Cả hai đều đúng; một hình sao thường dễ cài đặt và kiểm tra hơn. Không cần dùng Kruskal hay tối ưu tổng trọng số vì bài này không có chi phí cạnh và cho phép thêm đường giữa hai thành phố bất kỳ.

## 4. Tìm đại diện bằng DFS lặp

Dùng danh sách kề và mảng `visited`:

~~~text
representatives = danh sách rỗng
visited[1..n] = false

với start từ 1 đến n:
    nếu visited[start]:
        tiếp tục

    thêm start vào representatives
    đánh dấu visited[start]
    stack = [start]

    khi stack chưa rỗng:
        u = lấy phần tử cuối stack
        với mỗi v kề u:
            nếu chưa visited[v]:
                đánh dấu visited[v]
                đưa v vào stack
~~~

Mỗi lần gặp một `start` chưa thăm, ta vừa phát hiện một thành phần mới. Ghi `start` làm đại diện rồi duyệt hết thành phần đó.

### Vì sao phải đánh dấu khi đưa vào stack?

Nếu chỉ đánh dấu khi lấy ra, một đỉnh có thể bị nhiều hàng xóm đưa vào stack trước khi được xử lý. Đánh dấu ngay khi đưa vào giúp mỗi đỉnh chỉ vào stack một lần.

Trong đồ thị vô hướng, khi đi qua `u → v`, danh sách kề của `v` có cả `u`. Kiểm tra `visited` ngăn việc đi qua lại mãi giữa hai đỉnh.

### Vì sao thuật toán không bỏ sót thành phần?

Sau khi vòng lặp duyệt từ `start` kết thúc:

- Mọi đỉnh đã đánh dấu trong lượt đó đều nối được với `start`, vì chúng được tìm qua các cạnh hiện có.
- Mọi đỉnh nối được với `start` đều đã được đánh dấu: lần lượt xét các đỉnh trên một đường đi từ `start`, mỗi đỉnh sẽ dẫn tới đỉnh kế tiếp.

Vậy mỗi lượt duyệt bao phủ đúng một thành phần. Vòng ngoài xét đủ `n` đỉnh, nên danh sách đại diện có đúng một đỉnh cho mỗi thành phần.

BFS dùng hàng đợi cũng tìm được cùng các thành phần. Bài này không yêu cầu đường đi ngắn nhất, nên không bắt buộc phải dùng BFS.

## 5. Lời giải C++

~~~cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<int>> adj(n + 1);
    for (int i = 0; i < m; ++i) {
        int a, b;
        cin >> a >> b;
        adj[a].push_back(b);
        adj[b].push_back(a);
    }

    vector<char> visited(n + 1, false);
    vector<int> representatives;
    vector<int> st;
    st.reserve(n);

    for (int start = 1; start <= n; ++start) {
        if (visited[start]) continue;

        representatives.push_back(start);
        visited[start] = true;
        st.clear();
        st.push_back(start);

        while (!st.empty()) {
            int u = st.back();
            st.pop_back();

            for (int v : adj[u]) {
                if (!visited[v]) {
                    visited[v] = true;
                    st.push_back(v);
                }
            }
        }
    }

    int k = static_cast<int>(representatives.size());
    cout << k - 1 << '\n';
    for (int i = 1; i < k; ++i) {
        cout << representatives[0] << ' '
             << representatives[i] << '\n';
    }
}
~~~

Vì `n ≥ 1`, luôn có ít nhất một đại diện. Khi `k = 1`, chương trình in `0` và không in đường nào.

Ở đây số lượng đỉnh, cạnh và chỉ số dùng kiểu `int` với quy mô thực hành đã nêu. Không có phép cộng giá trị cạnh lớn như trong bài truy vấn tổng. Khi chuyển bài sang giới hạn khác, vẫn phải đối chiếu miền giá trị với kiểu dữ liệu thay vì dùng một kiểu cho mọi bài.

## 6. Lời giải Python

~~~python
import sys


def solve():
    read = sys.stdin.buffer.readline
    n, m = map(int, read().split())

    adj = [[] for _ in range(n + 1)]
    for _ in range(m):
        a, b = map(int, read().split())
        adj[a].append(b)
        adj[b].append(a)

    visited = bytearray(n + 1)
    representatives = []

    for start in range(1, n + 1):
        if visited[start]:
            continue

        representatives.append(start)
        visited[start] = 1
        stack = [start]

        while stack:
            u = stack.pop()
            for v in adj[u]:
                if not visited[v]:
                    visited[v] = 1
                    stack.append(v)

    k = len(representatives)
    answer = [str(k - 1)]
    for i in range(1, k):
        answer.append(
            f"{representatives[0]} {representatives[i]}"
        )
    sys.stdout.write("\n".join(answer) + "\n")


if __name__ == "__main__":
    solve()
~~~

Mã đọc đầu vào theo từng dòng, tránh giữ thêm toàn bộ các token đầu vào cùng lúc. `bytearray` lưu trạng thái thăm gọn hơn một danh sách đối tượng số nguyên. Danh sách kề vẫn chiếm phần bộ nhớ đáng kể; cùng độ phức tạp không có nghĩa C++ và Python dùng cùng số byte.

Hai lời giải đều đọc **một** bộ dữ liệu theo định dạng đề. Nếu tự làm trình kiểm thử nhiều bộ, hãy gọi lại hàm giải với dữ liệu mới hoặc tạo lại đầy đủ danh sách kề, trạng thái thăm và danh sách đại diện. Không nối nhiều bộ đầu vào rồi mong mã một bộ tự hiểu ranh giới.

## 7. Độ phức tạp và rủi ro đệ quy

- Dựng danh sách kề: `O(n + m)` bộ nhớ; mỗi cạnh vô hướng lưu hai lượt.
- Duyệt: mỗi đỉnh xử lý một lần, mỗi mục danh sách kề xét một lần, nên `O(n + m)` thời gian.
- In đáp án: `O(k)`, với `k ≤ n`.
- Bộ nhớ phụ ngoài danh sách kề: `O(n)` cho trạng thái thăm, stack và đại diện.
- Tổng thời gian và bộ nhớ: **`O(n + m)`**.

Đồ thị đường thẳng `1–2–3–...–100000` chỉ có một thành phần, nhưng DFS đệ quy có thể cần độ sâu gọi hàm tuyến tính theo `n`. Đây là rủi ro khác với độ phức tạp thời gian: thuật toán tuyến tính vẫn có thể lỗi vì ngăn xếp lời gọi.

Giới hạn đệ quy và dung lượng ngăn xếp phụ thuộc môi trường. Không nên khẳng định một độ sâu luôn an toàn cho mọi máy, hoặc chỉ tăng giới hạn đệ quy rồi coi như đã xử lý xong. DFS lặp ở trên lưu công việc bằng cấu trúc dữ liệu tường minh, không tạo một lời gọi hàm cho từng đỉnh trên đường dài.

## 8. Tự đối chiếu ca sáu đỉnh

Với đầu vào ở đầu bài, các thành phần là:

| Thành phần | Các đỉnh | Đại diện theo vòng lặp tăng dần |
|---|---|---|
| 1 | 1, 2, 3 | 1 |
| 2 | 4, 5 | 4 |
| 3 | 6 | 6 |

Vậy `k = 3`, cần `3 − 1 = 2` đường. Một đầu ra đúng:

~~~text
2
1 4
1 6
~~~

Sau khi thêm `(1, 4)`, hai nhóm đầu hợp nhất. Sau khi thêm `(1, 6)`, đỉnh `6` cũng nối vào nhóm chung.

Một đáp án khác cũng đúng:

~~~text
2
3 5
5 6
~~~

Không được so sánh nguyên văn đầu ra của lời giải với một đáp án mẫu duy nhất. Điều cần đúng là số đường tối thiểu và tính liên thông sau khi thêm.

### Hai lỗi mà chỉ nhìn số đường không phát hiện được

~~~text
2
1 3
4 6
~~~

Đầu ra này ghi đúng số `2`, nhưng `(1, 3)` nằm trong thành phần đầu, còn `(4, 6)` chỉ nối hai thành phần sau. Đồ thị cuối vẫn có hai thành phần.

Ngược lại:

~~~text
3
1 4
1 6
2 5
~~~

Đồ thị cuối liên thông, nhưng dùng ba cạnh trong khi hai cạnh đã đủ. Kiểm tra riêng tính liên thông cũng chưa đủ.

## 9. Bộ kiểm tra cục bộ độc lập bằng DSU

**DSU** là cấu trúc quản lý các tập rời nhau, hỗ trợ tìm nhóm của một đỉnh và hợp nhất hai nhóm. Dùng DSU trong bộ kiểm tra tạo một cách đối chiếu khác với DFS của lời giải.

Bộ kiểm tra phải xác nhận đồng thời:

1. Số cạnh công bố bằng số thành phần ban đầu trừ một.
2. Có đúng từng ấy cặp đầu mút, không thiếu hoặc thừa dữ liệu.
3. Mỗi cặp hợp lệ, không phải cạnh tự nối, cạnh cũ hay cạnh mới lặp lại.
4. Sau khi hợp nhất các cạnh cũ và mới, mọi đỉnh cùng một nhóm.

Dưới đây là hàm dành cho **kiểm thử cục bộ**, không phải mã nộp cho CSES. `original_edges` là danh sách cạnh đầu vào hợp lệ; `output_text` là toàn bộ đầu ra của lời giải.

~~~python
class DSU:
    def __init__(self, n):
        self.parent = list(range(n + 1))
        self.size = [1] * (n + 1)
        self.components = n

    def find(self, x):
        while x != self.parent[x]:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        a = self.find(a)
        b = self.find(b)
        if a == b:
            return False
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a
        self.size[a] += self.size[b]
        self.components -= 1
        return True


def check_answer(n, original_edges, output_text):
    dsu = DSU(n)
    used = set()

    for a, b in original_edges:
        dsu.union(a, b)
        used.add((min(a, b), max(a, b)))

    minimum = dsu.components - 1

    try:
        values = list(map(int, output_text.split()))
    except ValueError:
        return False, "Dau ra co token khong phai so nguyen"

    if not values:
        return False, "Dau ra rong"

    added = values[0]
    if added != minimum:
        return False, f"Can dung {minimum} canh, nhan {added}"

    if len(values) != 1 + 2 * added:
        return False, "Sai so luong dau mut"

    for i in range(added):
        a = values[1 + 2 * i]
        b = values[2 + 2 * i]
        if not (1 <= a <= n and 1 <= b <= n) or a == b:
            return False, f"Canh moi thu {i + 1} co dau mut sai"

        edge = (min(a, b), max(a, b))
        if edge in used:
            return False, f"Canh moi thu {i + 1} da ton tai"
        used.add(edge)
        dsu.union(a, b)

    if dsu.components != 1:
        return False, "Do thi sau khi them chua lien thong"

    return True, "Hop le va toi thieu"
~~~

Ví dụ gọi hàm:

~~~python
edges = [(1, 2), (2, 3), (4, 5)]

print(check_answer(6, edges, "2\n1 4\n1 6\n"))
# (True, 'Hop le va toi thieu')

print(check_answer(6, edges, "2\n1 3\n4 6\n"))
# (False, 'Do thi sau khi them chua lien thong')
~~~

Bộ kiểm tra này so sánh các token nguyên và cho phép khác biệt khoảng trắng. Nó không yêu cầu chọn đúng các đại diện của lời giải mẫu. Với đầu vào hợp lệ, chứng minh ở trên cho biết tại sao hai điều kiện “đúng `k − 1` cạnh” và “cuối cùng liên thông” bảo đảm tối ưu.

Không dùng kết quả của chính hàm DFS đang cần kiểm tra làm điều kiện duy nhất cho cả lời giải lẫn bộ kiểm tra. Nếu hai bên có chung một lỗi bỏ quên đỉnh cô lập, việc chúng đồng ý với nhau không chứng minh được đáp án đúng.

## 10. Bộ ca cần tự tạo trước khi nộp

Hãy viết đầu vào của từng ca trước, rồi tự dự đoán `k` và `k − 1`. Các ca dưới đây độc lập, không cộng dồn cạnh giữa các hàng.

| Ca | Đồ thị | Số thành phần | Số cạnh thêm tối thiểu | Lỗi nhắm tới |
|---|---|---:|---:|---|
| Một đỉnh | `n=1, m=0` | 1 | 0 | Truy cập đại diện hoặc vòng in sai |
| Toàn đỉnh cô lập | `n=4, m=0` | 4 | 3 | Chỉ duyệt đỉnh có cạnh |
| Đã liên thông | `n=4`, cạnh `(1,2), (2,3), (3,4)` | 1 | 0 | Luôn thêm ít nhất một cạnh |
| Có chu trình và đỉnh cô lập | `n=4`, cạnh `(1,2), (2,3), (3,1)` | 2 | 1 | Dùng `n − 1 − m` thay vì đếm thành phần |
| Nhãn đỉnh xen kẽ | `n=5`, cạnh `(1,4), (2,5)` | 3 | 2 | Cho rằng một thành phần chiếm đoạn nhãn liên tiếp |
| Ca thực hành | `n=6`, cạnh `(1,2), (2,3), (4,5)` | 3 | 2 | Kiểm tra cả tính hợp lệ lẫn tối thiểu |

Công thức `n − 1 − m` không đúng nói chung: ở hàng có chu trình, nó cho `0`, trong khi đỉnh `4` vẫn bị cô lập. Các cạnh nằm trong chu trình không thay thế được một cạnh nối sang thành phần khác.

### Ca dài và ca nhiều đầu ra

- **Đường thẳng 100.000 đỉnh:** có `99.999` cạnh `(i, i+1)`; kỳ vọng in `0`. Dùng để quan sát rủi ro DFS đệ quy và chi phí đọc, dựng đồ thị.
- **100.000 đỉnh không có cạnh:** kỳ vọng thêm `99.999` cạnh. Dùng để kiểm tra bộ nhớ danh sách đại diện và thời gian xuất dữ liệu, không chỉ thời gian duyệt.

Ghi lại phiên bản trình biên dịch hoặc trình thông dịch, lệnh chạy và giới hạn môi trường. Nếu đo hiệu năng, tách thời gian đọc/dựng danh sách kề, thời gian tìm thành phần và thời gian dựng/in đáp án. Không so sánh thời gian hai cách nếu một bên tính cả nhập/xuất còn bên kia bỏ qua.

Với ca nhỏ, có thể tự sinh nhiều đồ thị rồi chạy cả hai ngôn ngữ trên cùng các file đầu vào. Mỗi đầu ra được kiểm tra bằng DSU; hai chương trình không cần in cùng cặp cạnh. Khi gặp lỗi, lưu đầu vào, đầu ra sai và thông báo đầu tiên của bộ kiểm tra, rồi thử bỏ bớt cạnh hoặc đỉnh để giữ lại một phản ví dụ nhỏ dễ hiểu.

## 11. Đọc kết quả chạy và quyết định sửa gì

| Hiện tượng | Kiểm tra có ích |
|---|---|
| Wrong Answer | Có bỏ sót đỉnh cô lập, quên thêm chiều ngược, in sai số cạnh hoặc nối lại trong cùng thành phần không? |
| Runtime Error | Chỉ số có thuộc `[1,n]` không? Mảng có kích thước `n+1` không? Có dùng đệ quy quá sâu không? |
| Time Limit Exceeded | Có duyệt lại toàn bộ đồ thị cho từng đỉnh, dùng ma trận kề hay in quá vụn không? |
| Memory Limit Exceeded | Có giữ nhiều bản đầu vào, dùng ma trận `n × n` hoặc lưu công việc trùng lặp không? |

Đây là hướng điều tra, không phải kết luận tự động từ tên lỗi. Trước hết tái hiện trên một ca cụ thể và xác định bước sai đầu tiên.

Sau một lượt luyện, lưu ngắn gọn: mã đề `CSES 1666`, ca biên đã thử, kết quả chạy cục bộ, kết quả chấm thực tế nếu có, nguyên nhân lần sai đầu và điều cần thử lại. Việc bộ kiểm tra cục bộ chấp nhận không đồng nghĩa đã có kết quả **Accepted** trên hệ thống chấm.

## Kết luận

Bài toán dựng đường trở nên đơn giản khi chuyển từ từng thành phố sang từng thành phần liên thông:

1. Duyệt đủ mọi đỉnh để lấy một đại diện cho mỗi thành phần.
2. Chứng minh cần ít nhất `k − 1` cạnh.
3. Nối các đại diện bằng một hình sao hoặc chuỗi để đạt đúng cận dưới.
4. Kiểm tra cả tính liên thông cuối cùng lẫn số cạnh tối thiểu, thay vì so khớp một đầu ra mẫu.

Đó là mẫu tư duy có thể dùng lại: xác định các nhóm đã kết nối, chứng minh mức giảm tối đa của một thao tác, rồi dựng một đáp án đạt cận dưới.
