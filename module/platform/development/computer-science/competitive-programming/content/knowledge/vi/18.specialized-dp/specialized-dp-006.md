# Quy hoạch động trên DAG và quan hệ thứ tự

Nhiều bài quy hoạch động có thể nhìn như một bài toán trên đồ thị: mỗi trạng thái là một đỉnh, mỗi phép chuyển là một cạnh. Khi đồ thị phụ thuộc không có chu trình, ta có thể tính các trạng thái theo một thứ tự mà mọi nguồn cần dùng đều đã hoàn thành.

Một đồ thị có hướng không có chu trình được gọi là **DAG**. Công cụ tổ chức tính toán của nó là **thứ tự tô-pô**: với mọi cạnh `u -> v`, đỉnh `u` đứng trước `v`.

DP trên DAG không chỉ xuất hiện khi đề cho sẵn một đồ thị. Dãy con tăng, chuỗi các đối tượng có quan hệ trước–sau, trạng thái tập con hoặc lưới chỉ đi theo hướng tăng cũng có thể tạo thành DAG ngầm.

Bài học xây dựng đầy đủ lời giải tìm đường đi có tổng trọng số lớn nhất, đếm số đường tối ưu, rồi liên hệ với quan hệ thứ tự để nhận diện và thiết kế các đồ thị trạng thái khác.

## 1. DAG bảo đảm điều gì cho quy hoạch động?

Giả sử một phép chuyển từ `u` sang `v` dùng kết quả của `u` để cải thiện kết quả của `v`. Nếu có một thứ tự mà mọi cạnh đều đi tới phía sau, khi xử lý `v` ta đã có kết quả của mọi đỉnh có cạnh đi vào nó.

Ta không cần lặp tới khi các giá trị ngừng thay đổi. Mỗi đỉnh có một thời điểm hoàn thành rõ ràng.

DAG có thể có:

- Nhiều nguồn, tức các đỉnh không có cạnh đi vào.
- Nhiều thành phần không liên thông.
- Các đỉnh không đi tới được từ đỉnh bắt đầu của bài toán.
- Cạnh giữa những đỉnh có nhãn tăng hoặc giảm.
- Trọng số âm, bằng 0 hoặc dương.

Tính không có chu trình là tính chất của hướng các cạnh, không phải dấu trọng số hay giá trị nhãn đỉnh.

### Nhãn đỉnh không phải thứ tự tính

Đồ thị có các cạnh:

```text
3 -> 1 -> 2
```

có thứ tự tô-pô `3,1,2`. Duyệt nhãn `1,2,3` sẽ xử lý đỉnh `1` trước đỉnh mà nó nhận đóng góp.

Nếu không có một đại lượng đã được chứng minh tăng nghiêm ngặt theo cạnh, không được tự coi thứ tự nhập hoặc thứ tự số nguyên của mã đỉnh là thứ tự DP.

## 2. Chốt chiều của cạnh trong đồ thị trạng thái

Trong bài này dùng quy ước:

> Cạnh `u -> v` nghĩa là có thể chuyển lời giải từ trạng thái `u` sang trạng thái `v`.

Khi đó `DP[v]` nhận đóng góp từ `DP[u]`, và thứ tự tính đi theo thứ tự tô-pô của các cạnh này.

Có tài liệu hoặc cách mô hình hóa vẽ cạnh từ một trạng thái tới những trạng thái mà nó phụ thuộc. Với quy ước ấy, hướng duyệt để tính có thể ngược lại. Hai cách vẽ đều dùng được nếu nhất quán.

Trước khi viết mã, hãy phát biểu rõ một cạnh có nghĩa là “đi tiếp tới” hay “cần tính từ”. Không dùng một cách vẽ rồi áp dụng thứ tự duyệt của cách còn lại.

### Dạng chuyển thường gặp

Với trọng số cạnh `w(u,v)`, đường đi giá trị lớn nhất tới `v` có dạng:

\[
DP[v]=\max_{u\to v}\bigl(DP[u]+w(u,v)\bigr).
\]

Nếu trọng số nằm trên đỉnh, khi đi từ `u` tới `v` ta cộng trọng số của `v`. Cơ sở cũng phải tính trọng số đỉnh bắt đầu theo đúng hợp đồng.

Tùy bài, phép kết hợp có thể là `min`, `max`, cộng số cách hoặc phép OR cho khả năng tới được. DAG cung cấp thứ tự tính; công thức và điều kiện khởi tạo vẫn phải xuất phát từ mục tiêu cụ thể.

## 3. Bài toán mẫu: giá trị đường đi lớn nhất và số đường tối ưu

Cho một đồ thị có hướng với `n` đỉnh, `m` cạnh, một đỉnh bắt đầu `s` và một đỉnh đích `t`. Đỉnh `v` có trọng số `a_v`, có thể âm.

Trước hết kiểm tra đồ thị có chu trình hay không:

- Nếu có chu trình ở bất kỳ thành phần nào, in `CYCLE` và kết thúc.
- Nếu là DAG, tìm tổng trọng số lớn nhất trên một đường đi từ `s` tới `t`.
- Đếm số đường đạt giá trị lớn nhất, lấy modulo `1000000007`.
- Nếu không có đường từ `s` tới `t`, in `IMPOSSIBLE`.

Trọng số của đường đi là tổng trọng số các đỉnh trên đường, tính cả `s` và `t`. Nếu `s=t` trong DAG, đường không có cạnh gồm đúng đỉnh `s` là một đường hợp lệ.

### Giới hạn và quy ước

- `1 ≤ n ≤ 200000`.
- `0 ≤ m ≤ 400000`.
- `1 ≤ s,t ≤ n`.
- `-10^9 ≤ a_v ≤ 10^9`.
- Mỗi cạnh cho hai đỉnh khác nhau.
- Không có hai cạnh trùng cùng hướng và cùng cặp đầu mút.
- Hai đường khác nhau nếu dãy đỉnh khác nhau.

Quy tắc không có cạnh trùng giúp số đường được hiểu trực tiếp theo dãy đỉnh. Nếu một đề cho nhiều cạnh song song và phân biệt đường theo cạnh, phép cộng trên từng bản ghi cạnh có ý nghĩa khác và cần đọc rõ quy ước.

### Đầu vào

Dòng đầu chứa `n m s t`. Dòng tiếp theo chứa `n` trọng số. Mỗi dòng trong `m` dòng tiếp theo chứa cạnh `u v`.

### Đầu ra

In `CYCLE`, `IMPOSSIBLE`, hoặc một dòng gồm `best ways` theo các trường hợp đã nêu.

```text
Input
6 7 1 6
2 -1 3 4 4 5
1 2
1 3
2 4
3 4
3 5
4 6
5 6

Output
14 2
```

Hai đường tối ưu là:

\[
1\to3\to4\to6,
\qquad
1\to3\to5\to6.
\]

Mỗi đường có tổng `2+3+4+5=14`. Đường `1->2->4->6` có tổng `10` nên không được tính vào số đường tối ưu.

## 4. Tạo thứ tự tô-pô bằng thuật toán Kahn

Tính `indegree[v]` là số cạnh đi vào mỗi đỉnh. Đưa tất cả đỉnh có bậc vào bằng `0` vào hàng đợi.

Lặp:

1. Lấy một đỉnh `u` khỏi hàng đợi và thêm vào danh sách thứ tự.
2. Với mỗi cạnh `u -> v`, giảm `indegree[v]` đi `1`.
3. Khi bậc vào của `v` trở thành `0`, đưa `v` vào hàng đợi.

Mỗi cạnh được xem như đã loại khỏi đồ thị còn lại khi đỉnh đầu của nó được lấy ra.

### Bất biến của bậc vào còn lại

Tại mỗi thời điểm, `indegree[v]` đếm số cạnh tới `v` từ các đỉnh chưa được lấy ra. Nếu nó bằng `0`, mọi đỉnh có cạnh trực tiếp tới `v` đều đã đứng trước trong danh sách, hoặc không có cạnh như vậy.

Vì thế khi đưa `v` ra khỏi hàng đợi, các điều kiện trước–sau của mọi cạnh vào nó đã được đáp ứng.

### Vì sao phát hiện được chu trình?

Một DAG không rỗng luôn có một đỉnh bậc vào bằng `0`. Nếu không, đi ngược một cạnh vào liên tục trong tập hữu hạn đỉnh sẽ phải gặp lại một đỉnh, tạo chu trình.

Do đó trong một DAG, Kahn lấy ra hết mọi đỉnh.

Nếu hàng đợi hết mà danh sách mới có ít hơn `n` đỉnh, phần còn lại có chu trình. Một số đỉnh còn lại có thể chỉ nằm sau chu trình, không trực tiếp thuộc chu trình, nên không được coi toàn bộ tập còn lại là danh sách chính xác các đỉnh trên chu trình.

### Phải xét toàn đồ thị theo hợp đồng bài mẫu

Khởi tạo hàng đợi bằng **mọi** đỉnh có bậc vào `0`, không chỉ `s`.

Đỉnh không tới được từ `s` vẫn thuộc kiểm tra chu trình và thứ tự tô-pô toàn đồ thị. Nếu có một chu trình ở thành phần khác, bài mẫu yêu cầu in `CYCLE` dù đường `s->t` có thể nằm trong một thành phần không chu trình.

Một thứ tự tô-pô không nhất thiết duy nhất. Mọi thứ tự hợp lệ đều dùng được cho công thức DP này.

## 5. Trạng thái tối ưu và trạng thái đếm

Sau khi có một thứ tự tô-pô đầy đủ, đặt:

\[
best[v]=\text{tổng trọng số lớn nhất của một đường từ s tới v}.
\]

Nếu không tới được, giá trị là `-∞`.

Đặt:

\[
ways[v]=\text{số đường từ s tới v đạt best[v], lấy modulo M},
\]

với `M=1000000007`.

### Khởi tạo

```text
best[v] = -∞, ways[v] = 0 cho mọi v
best[s] = a[s]
ways[s] = 1
```

Có đúng một đường khởi đầu chưa dùng cạnh nào ở `s`, và trọng số của nó là `a_s`.

Không đặt `best[v]=0` cho mọi đỉnh. Làm vậy vừa tạo ra những nguồn giả ở đỉnh không tới được, vừa làm một đường có tổng âm bị đánh giá kém hơn một phương án `0` không tồn tại.

### s không bắt buộc là một nguồn của đồ thị

Đỉnh `s` có thể có cạnh đi vào từ các đỉnh không tới được từ nó. Điều đó không làm mất ý nghĩa khởi tạo.

Trong DAG, không thể có một đỉnh vừa tới được từ `s` vừa có đường quay lại `s`, vì sẽ tạo chu trình. Vì vậy không có một đường đi tiếp hợp lệ từ `s` rồi quay lại cải thiện cơ sở của `s`.

Thứ tự tô-pô vẫn phải được lập theo toàn bộ các cạnh, không xóa cạnh vào `s` chỉ để làm nó thành nguồn.

## 6. Chuyển trạng thái trên từng cạnh

Duyệt `u` theo thứ tự tô-pô. Nếu `best[u]` là bất khả thi, bỏ qua các phép cập nhật giá trị từ nó.

Với mỗi cạnh `u -> v`, đặt:

\[
candidate=best[u]+a_v.
\]

Có ba tình huống:

### Tốt hơn giá trị đang có

Nếu `candidate>best[v]`:

```text
best[v] = candidate
ways[v] = ways[u]
```

Những đường tối ưu cũ tới `v` không còn tối ưu sau cải thiện này. Phải **thay** số cách, không cộng tiếp số cách của một giá trị nhỏ hơn.

### Bằng giá trị đang có

Nếu `candidate==best[v]`:

```text
ways[v] = (ways[v] + ways[u]) mod M
```

Đã tìm thêm những đường tối ưu có đỉnh trước cuối là `u`. Chúng khác những đường tới qua một đỉnh trước cuối khác, nên cần cộng.

### Kém hơn giá trị đang có

Không cập nhật gì. Các đường đó không đóng góp vào số đường đạt cực đại.

### Modulo chỉ áp dụng cho số cách

Giá trị `best` phải được so sánh theo tổng thật. Nếu lấy modulo tổng trọng số, thứ tự lớn nhỏ có thể bị đổi và thuật toán chọn sai đường.

Ngược lại, `ways` chỉ cần theo modulo đề yêu cầu. Đường đi có thể nhiều theo hàm mũ dù số đỉnh và cạnh không lớn.

## 7. Vì sao số đường không bị đếm trùng?

Mọi đường tới `v` khác đường khởi đầu ở `s` đều có một cạnh cuối `u -> v`.

Với một `u` cố định, nối mỗi đường tối ưu tới `u` với cạnh này tạo một đường tới `v`. Không có cạnh trùng trong bài, nên đây là ánh xạ một–một giữa các đường trước đó và những đường được tạo qua cạnh đang xét.

Hai đỉnh trước cuối khác nhau tạo hai dãy đỉnh khác nhau. Vì vậy có thể cộng số cách giữa các nguồn cho cùng giá trị tối ưu.

Khi gặp một ứng viên lớn hơn, mọi đường được đếm trước với tổng nhỏ hơn bị loại bằng phép gán `ways[v]=ways[u]`.

Thứ tự tô-pô bảo đảm `ways[u]` đã nhận đủ mọi đóng góp tối ưu trước khi được dùng để truyền tiếp. Không có một đỉnh chưa xử lý ở phía sau quay lại bổ sung cho `u`.

### Không dùng ways[v] = 0 làm cờ không tới được

Số đường thực tế có thể là một bội của `M`, khi đó giá trị theo modulo bằng `0` nhưng đỉnh vẫn tới được và có giá trị tối ưu hữu hạn.

Khả năng tới được được xác định bằng `best[v]` khác sentinel bất khả thi, không bằng việc số cách modulo có khác `0` hay không.

## 8. Chứng minh DP theo thứ tự tô-pô

### Cơ sở

Trước khi truyền các cạnh, chỉ `s` có đường khởi đầu hợp lệ với tổng `a_s` và một cách. Các đỉnh khác chưa nhận một đường từ `s`.

### Bước quy nạp

Xét lúc chuẩn bị xử lý đỉnh `v`. Mọi đỉnh `u` có cạnh `u -> v` đều đứng trước nó trong thứ tự tô-pô và đã hoàn thành.

Mọi đường từ `s` tới `v`, trừ đường không cạnh khi `v=s`, phải kết thúc bằng một trong các cạnh đó. Phần trước của nó là một đường từ `s` tới `u`.

Nếu phần trước chưa tối ưu tới `u`, thay bằng đường tốt hơn tới `u` sẽ tăng tổng khi nối cùng cạnh cuối. Trong DAG, việc nối như vậy không tạo lặp đỉnh: một đỉnh trong đường trước không thể xuất hiện lại ở đoạn sau mà không tạo chu trình.

Do đó chỉ cần các giá trị tối ưu `best[u]`. Thuật toán đã lấy lớn nhất trên mọi cạnh cuối và cộng đúng các số cách có tổng đạt giá trị đó. Vì vậy khi đến lượt `v`, cả `best[v]` và `ways[v]` đều đúng.

### Kết luận

Quy nạp theo toàn bộ thứ tự tô-pô cho kết quả đúng tại `t`. Nếu `best[t]` vẫn bất khả thi, không có một đường từ `s` tới `t`; nếu hữu hạn, nó và `ways[t]` là hai kết quả cần in.

Trọng số âm không phá chứng minh vì không có chu trình để đi lặp. Thứ tự tô-pô dựa trên quan hệ cạnh, không dựa vào việc giá trị DP tăng hay giảm.

## 9. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, source, target;
    cin >> n >> m >> source >> target;
    --source;
    --target;

    vector<long long> weight(n);
    for (long long& value : weight) {
        cin >> value;
    }

    vector<vector<int>> graph(n);
    vector<int> indegree(n, 0);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;
        graph[u].push_back(v);
        ++indegree[v];
    }

    queue<int> ready;
    for (int v = 0; v < n; ++v) {
        if (indegree[v] == 0) {
            ready.push(v);
        }
    }

    vector<int> order;
    order.reserve(n);
    while (!ready.empty()) {
        int u = ready.front();
        ready.pop();
        order.push_back(u);

        for (int v : graph[u]) {
            --indegree[v];
            if (indegree[v] == 0) {
                ready.push(v);
            }
        }
    }

    if (static_cast<int>(order.size()) != n) {
        cout << "CYCLE\n";
        return 0;
    }

    const long long NEG = -4000000000000000000LL;
    const long long MOD = 1000000007;
    vector<long long> best(n, NEG);
    vector<long long> ways(n, 0);
    best[source] = weight[source];
    ways[source] = 1;

    for (int u : order) {
        if (best[u] == NEG) {
            continue;
        }

        for (int v : graph[u]) {
            long long candidate = best[u] + weight[v];
            if (candidate > best[v]) {
                best[v] = candidate;
                ways[v] = ways[u];
            } else if (candidate == best[v]) {
                ways[v] = (ways[v] + ways[u]) % MOD;
            }
        }
    }

    if (best[target] == NEG) {
        cout << "IMPOSSIBLE\n";
    } else {
        cout << best[target] << ' ' << ways[target] << '\n';
    }
    return 0;
}
```

### Tách tạo thứ tự khỏi truyền giá trị

Chương trình hoàn thành kiểm tra chu trình trước, rồi mới chạy DP. Nhờ đó:

- Thứ tự toàn đồ thị được xử lý độc lập với việc đỉnh nào tới được từ `s`.
- Không bỏ quên việc giảm bậc vào của cạnh xuất phát từ đỉnh không tới được.
- Không sử dụng một danh sách tô-pô còn thiếu đỉnh như thể nó là nghiệm đầy đủ.

Có thể ghép DP vào vòng Kahn nếu giữ đúng hai công việc này, nhưng không được đặt `continue` cho đỉnh không tới được rồi bỏ luôn việc giảm bậc vào các đỉnh sau nó.

### Kiểu số và sentinel

Một đường trong DAG dùng nhiều nhất `n` đỉnh, nên trị tuyệt đối của tổng trọng số không vượt:

\[
n\cdot10^9\le2\cdot10^{14}.
\]

`long long` đủ chứa mọi tổng hợp lệ. `NEG=-4·10^18` nằm ngoài miền đó và được kiểm tra trước khi cộng.

Không cộng từ `NEG` rồi hy vọng phép lấy lớn nhất tự loại nó. Một số trọng số dương có thể làm sentinel đổi thành một số trông hữu hạn, và với sentinel sát giới hạn kiểu còn có nguy cơ tràn.

### Độ phức tạp

Kahn duyệt mỗi đỉnh và cạnh một lần. Vòng DP cũng duyệt mỗi cạnh tối đa một lần từ đỉnh tới được:

- Thời gian: `O(n+m)`.
- Bộ nhớ: `O(n+m)` cho danh sách kề, bậc vào, thứ tự và các mảng DP.

Không có đệ quy sâu theo độ dài đường. Điều này phù hợp với khả năng có một chuỗi gồm `200000` đỉnh mà không cần cùng số lượng khung ngăn xếp lời gọi.

## 10. Lần theo ví dụ

Một thứ tự tô-pô hợp lệ là:

```text
1, 2, 3, 4, 5, 6
```

Các kết quả cuối tại từng đỉnh:

| Đỉnh | best | ways | Một lý do |
|---:|---:|---:|---|
| 1 | 2 | 1 | Đường khởi đầu |
| 2 | 1 | 1 | `2+(-1)` |
| 3 | 5 | 1 | `2+3` |
| 4 | 9 | 1 | Qua 3 tốt hơn qua 2 |
| 5 | 9 | 1 | Qua 3 |
| 6 | 14 | 2 | Qua 4 và qua 5 cùng đạt 14 |

Chi tiết ở đỉnh `4`:

- Từ `2`, ứng viên là `1+4=5`.
- Từ `3`, ứng viên là `5+4=9`, tốt hơn nên thay số cách bằng `ways[3]`.

Chi tiết ở đỉnh `6`:

- Từ `4`, ứng viên `9+5=14`, nhận giá trị và một cách.
- Từ `5`, ứng viên cũng bằng `14`, cộng thêm một cách.

Nếu chỉ cộng số cách khi thấy một cạnh tới `6` mà không so giá trị, chương trình sẽ đếm cả đường tổng `10` khi ảnh hưởng của nó chưa bị loại đúng ở đỉnh `4` hoặc trong một mô hình đếm khác. Việc đếm phải đi cùng ý nghĩa của giá trị tối ưu tại từng trạng thái.

## 11. Khôi phục một đường tối ưu nếu đề yêu cầu

Có thể bổ sung `parent[v]`, ban đầu là một chỉ số không hợp lệ. Khi `candidate>best[v]`, đặt:

```cpp
parent[v] = u;
```

Khi hòa có thể giữ cha cũ nếu chỉ cần một đường bất kỳ. Phép cộng `ways` vẫn đếm mọi đường tối ưu, còn `parent` chỉ lưu một lựa chọn làm chứng.

Sau khi chắc chắn `t` tới được, đi từ `t` theo cha cho tới `s`, rồi đảo dãy đỉnh.

Mỗi cha đứng trước con trong thứ tự tô-pô, nên đường truy ngược không thể tạo chu trình. Với `s=t`, đường khôi phục chỉ chứa `s` và không cần đọc một cha của `s`.

Khi kiểm tra nghiệm, cần xác nhận:

- Đầu và cuối lần lượt là `s,t`.
- Mọi cặp liên tiếp có cạnh trong đầu vào.
- Không lặp đỉnh.
- Tổng trọng số đỉnh bằng `best[t]`.

Không suy số đường tối ưu bằng số cha đã lưu: một cha có thể nhận rất nhiều đường ở phía trước, và bản cha đơn chỉ giữ một trong các đường làm chứng.

## 12. Liên hệ với quan hệ thứ tự

Trên một DAG, định nghĩa:

\[
u\prec v\quad\text{nếu có một đường có ít nhất một cạnh từ }u\text{ tới }v.
\]

Quan hệ này là một **thứ tự bộ phận nghiêm ngặt**:

- Không có `u≺u`, vì như vậy có chu trình.
- Nếu `u≺v` và `v≺w`, ghép các đường cho `u≺w`.
- Không thể đồng thời có `u≺v` và `v≺u`.

“Bộ phận” nghĩa là có những cặp không so sánh được. Trong đồ thị hình thoi:

```text
    a
   / \
  b   c
   \ /
    d
```

`b` và `c` không nhất thiết có đường đi tới nhau. Thứ tự tô-pô có thể đặt `b` trước `c` hoặc ngược lại, nhưng việc đứng trước trong một thứ tự tô-pô không tự chứng minh có quan hệ `b≺c`.

Thứ tự tô-pô là một cách xếp tuyến tính **tôn trọng** mọi quan hệ bắt buộc, không phải cách tạo thêm các phép chuyển giữa mọi đỉnh đứng trước–sau.

### Từ quan hệ tới DAG ngầm

Nếu các đối tượng có một quan hệ trước–sau nghiêm ngặt và bắc cầu, nối cạnh từ một đối tượng tới đối tượng lớn hơn theo quan hệ sẽ không tạo chu trình.

Ta có thể tìm một chuỗi đối tượng tối ưu bằng công thức:

\[
DP[v]=weight[v]+\max_{u\prec v}DP[u],
\]

với cơ sở phù hợp nếu được bắt đầu ở bất kỳ đối tượng nào.

Trong biến thể bắt đầu tùy ý đó, `DP[v]` có thể khởi tạo bằng `weight[v]` vì chuỗi chỉ gồm `v` là hợp lệ. Không sao chép cách khởi tạo này sang bài bắt buộc bắt đầu tại một `s` cố định.

## 13. Ví dụ quan hệ thứ tự: dãy con tăng nghiêm ngặt

Cho dãy `a[0..n-1]`. Tìm độ dài dãy con tăng nghiêm ngặt, được bỏ phần tử nhưng giữ thứ tự vị trí.

Tạo một DAG ngầm trên các vị trí. Có cạnh:

\[
j\to i\quad\text{khi }j<i\text{ và }a_j<a_i.
\]

Chỉ số vị trí tăng nghiêm ngặt trên mọi cạnh, nên thứ tự `0,1,...,n-1` đã là thứ tự tô-pô. Không cần chạy Kahn.

Đặt:

\[
L[i]=\text{độ dài dãy con tăng dài nhất kết thúc tại vị trí }i.
\]

Mỗi phần tử riêng lẻ tạo một dãy độ dài `1`, nên:

\[
L[i]=1+\max_{j<i,\ a_j<a_i}L[j],
\]

với giá trị bằng `1` nếu không có vị trí trước phù hợp.

Với `[3,1,2,2,4]`, các giá trị `L` là:

\[
1,1,2,2,3.
\]

Hai lần xuất hiện của `2` không nối nhau vì điều kiện là `<`, không phải `≤`.

### Đồ thị ngầm vẫn có chi phí

Thử mọi `j<i` tốn `O(n²)`, dù không lưu cạnh thành danh sách. Số cạnh khả thi có thể là bậc hai.

Muốn nhanh hơn phải tối ưu việc lấy giá trị tốt nhất trên các vị trí có giá trị nhỏ hơn, hoặc dùng một thuật toán chuyên biệt phù hợp. Chỉ nói “DP trên DAG là O(n+m)” không xóa được việc `m` của mô hình ngầm có thể rất lớn.

### Không sắp xếp mảng rồi coi đó là cùng một bài

Dãy `[3,1,2]` có độ dài dãy con tăng bằng `2`. Sắp thành `[1,2,3]` rồi trả `3` đã thay đổi thứ tự vị trí và giải nhầm bài.

Trong mô hình này, cả điều kiện vị trí và điều kiện giá trị đều cần được giữ. Một trục dùng làm thứ tự tính không thay thế điều kiện còn lại của cạnh.

## 14. Ví dụ hai tọa độ và xử lý các giá trị bằng nhau

Giả sử cần chọn một chuỗi các điểm sao cho cả hai tọa độ tăng nghiêm ngặt:

\[
x_u<x_v\quad\text{và}\quad y_u<y_v.
\]

Quan hệ này không có chu trình vì tọa độ `x` tăng theo mỗi bước. Sắp điểm theo `x` tăng có thể cho một thứ tự xử lý tôn trọng cạnh hợp lệ.

Tuy nhiên, hai điểm có cùng `x` không được nối nhau, dù một điểm đứng trước trong mảng sau sắp xếp.

Nếu dùng cấu trúc truy vấn theo `y` để tăng tốc:

1. Gom một nhóm có cùng `x`.
2. Tính trạng thái của mọi điểm trong nhóm từ dữ liệu các nhóm `x` nhỏ hơn.
3. Chỉ sau đó đưa kết quả cả nhóm vào cấu trúc.

Việc hoãn cập nhật ngăn các điểm cùng `x` dùng kết quả của nhau. Điều kiện `y` tăng nghiêm ngặt cũng yêu cầu truy vấn các `y` nhỏ hơn, không lấy cả bằng.

Đây là nguyên tắc rộng hơn: **thứ tự duyệt chỉ bảo đảm những quan hệ đã được chứng minh; dấu bằng và điều kiện còn lại phải được xử lý tường minh**.

Nếu chọn một chiến lược sắp xếp khác để xử lý hòa, cần chứng minh nó loại đúng mọi chuyển không hợp lệ. Không mặc nhiên coi dữ liệu đã sắp là một chuỗi có thể nối toàn bộ.

## 15. Nhận diện DAG từ một đại lượng đơn điệu

Không nhất thiết phải dựng toàn bộ cạnh để chứng minh không có chu trình. Có thể tìm một đại lượng tăng nghiêm ngặt trên mọi phép chuyển.

| Không gian trạng thái | Đại lượng tăng trên một chuyển |
|---|---|
| Tiền tố dãy | Số phần tử đã xử lý |
| Lưới chỉ đi phải hoặc xuống | Tổng chỉ số hàng và cột |
| Tập con chỉ thêm phần tử mới | Số bit 1 của mặt nạ |
| Chọn các đối tượng theo thời điểm kết thúc phù hợp | Một mốc thời gian tăng nghiêm ngặt theo mô hình |
| Dãy con tăng theo vị trí | Chỉ số vị trí |

Nếu đại lượng tăng nghiêm ngặt và miền trạng thái hữu hạn, không thể quay về trạng thái cũ. Đó là một chứng minh DAG cho đồ thị phụ thuộc.

### “Không giảm” chưa đủ

Một phép chuyển giữ nguyên đại lượng vẫn có thể tạo vòng trong một nhóm giá trị bằng nhau. Cần hoặc tăng nghiêm ngặt, hoặc một thứ tự nhiều thành phần có tính tăng nghiêm ngặt đã được chứng minh.

Ví dụ, cho phép chuyển theo `x_u≤x_v` mà các điểm có cùng `x` đi hai chiều có thể tạo chu trình. Chỉ biết tọa độ không giảm không loại được vòng giữa các điểm bằng nhau.

### Ít chiều không có nghĩa ít trạng thái

DP tập con có DAG theo số phần tử đã chọn, nhưng vẫn có thể có `2^n` trạng thái. Tìm được thứ tự hợp lệ giải quyết phụ thuộc, không tự làm số trạng thái vừa giới hạn.

Tương tự, một đồ thị ngầm theo quan hệ so sánh có thể có `Θ(n²)` cạnh, cần đánh giá trước khi thử mọi cặp.

## 16. Cẩn thận khi thay đổi biểu diễn quan hệ

Quan hệ tới được trên DAG có tính bắc cầu. Điều đó không cho phép tùy ý thêm cạnh bắc cầu khi bài đếm đường hoặc tối ưu trọng số theo đường của đồ thị gốc.

Xét:

```text
a -> b -> c
```

Thêm cạnh `a -> c` không đổi việc `a` tới được `c`, nhưng tạo thêm một dãy đỉnh đường đi là `a,c`.

Nếu trọng số đỉnh là `2,-100,3`, đường gốc từ `a` tới `c` có tổng `-95`. Cạnh mới cho phép bỏ `b`, tạo tổng `5`, làm đổi cả bài cực đại.

Vì vậy cần phân biệt:

- Bài chỉ hỏi khả năng tới được.
- Bài hỏi đường đi trong đúng tập cạnh đầu vào.
- Bài chọn một chuỗi các phần tử so sánh được trong một quan hệ.

Chúng có thể dùng những DAG liên quan, nhưng tập lời giải và mục tiêu không nhất thiết giống nhau. Không thay đồ thị gốc bằng một biểu diễn khác của quan hệ rồi giữ nguyên kết luận về số đường hoặc chi phí.

## 17. Nếu đồ thị có chu trình thì sao?

Khi có chu trình, một đỉnh có thể phụ thuộc ngược trở lại chính nó. Danh sách Kahn không có đủ đỉnh và chứng minh “mọi nguồn đã hoàn thành trước khi xử lý đích” không còn áp dụng.

Đánh dấu `visited` trong DFS không tự làm công thức DP đúng. Nếu quay lại một trạng thái đang tính rồi đọc một giá trị chưa hoàn chỉnh, chương trình có thể cho kết quả phụ thuộc thứ tự duyệt.

Hướng xử lý tùy bài:

- Nếu đề yêu cầu phát hiện chu trình, báo theo hợp đồng.
- Nếu có thể gộp các thành phần liên thông mạnh, đồ thị giữa các thành phần là DAG, nhưng vẫn phải giải thích thông tin bên trong một thành phần được tóm tắt thế nào.
- Nếu bài đường đi có quy tắc khác, cần chọn thuật toán phù hợp với quy tắc đó.

Không được mặc nhiên cộng trọng số mọi đỉnh trong một thành phần rồi coi nó là một đỉnh đơn. Có thể không tồn tại một đường hợp lệ thu được tất cả trọng số theo yêu cầu, hoặc có thể có chu trình làm mục tiêu thay đổi bản chất nếu cho phép đi lặp.

Bài mẫu chủ động in `CYCLE` trước khi chạy DP, nên không phải giải một bài đường đi tối ưu trên đồ thị có chu trình.

## 18. Ca kiểm tra có chủ đích

Mỗi hàng là một đồ thị độc lập. Các trọng số được ghi theo thứ tự nhãn đỉnh.

| Đồ thị và truy vấn | Kết quả | Điều cần kiểm tra |
|---|---|---|
| Một đỉnh trọng số `-5`, không cạnh, `s=t=1` | `-5 1` | Đường không cạnh vẫn tính trọng số s |
| Hai đỉnh, không cạnh, `s=1,t=2` | `IMPOSSIBLE` | Không tạo đường giả có giá trị 0 |
| Trọng số `-2,-3,-4`, cạnh `1->2,2->3`, `s=1,t=3` | `-9 1` | Tổng âm vẫn là đáp án hợp lệ |
| Trọng số `5,-1,2`, cạnh `3->1,1->2`, `s=3,t=2` | `6 1` | Nhãn đỉnh không theo thứ tự tính |
| Bốn đỉnh trọng số đều 0, cạnh `1->2,1->3,2->4,3->4`, `s=1,t=4` | `0 2` | Hai đường tối ưu có tổng bằng 0 |
| Trọng số `0,1,2,0`, cùng cạnh hình thoi trên, `s=1,t=4` | `2 1` | Không cộng đường kém hơn |
| Trọng số `1,1,1`, cạnh `1->3,2->3`, `s=1,t=3` | `2 1` | Tiền nhiệm không tới được vẫn thuộc thứ tự tô-pô |
| Hai đỉnh, cạnh `1->2,2->1` | `CYCLE` | Chu trình không có nguồn bậc vào 0 |
| Bốn đỉnh, cạnh `1->2,3->4,4->3`, `s=1,t=2` | `CYCLE` | Chu trình ở thành phần khác vẫn phải báo |
| Ví dụ sáu đỉnh trong đề | `14 2` | Thay số cách khi cải thiện, cộng khi hòa |

Ở ca `1->3,2->3` với nguồn `1`, nếu chạy gộp Kahn và DP mà bỏ qua cả giảm bậc vào của đỉnh `2` do nó không tới được, đỉnh `3` có thể không bao giờ được đưa vào hàng đợi. Đây là lý do phải tách khả năng tới được khỏi việc xử lý thứ tự.

### Dữ liệu lớn có cấu trúc dễ kiểm tra

- Một chuỗi `n` đỉnh, mọi trọng số bằng `1`, nguồn đầu và đích cuối: đáp án giá trị `n`, một đường.
- Không có cạnh và hai đỉnh nguồn–đích khác nhau: không thể tới được.
- Nhiều nhánh nối lại theo các lớp: số đường có thể tăng nhanh, cần modulo cho số cách.
- Một chuỗi dài với trọng số gần `10^9`: kiểm tra tổng cần 64 bit và cách cài không dùng đệ quy sâu.

### Bộ đối chiếu nhỏ

Với ít đỉnh, chẳng hạn `n≤10`, có thể tạo DAG bằng cách chọn một hoán vị đỉnh rồi chỉ sinh cạnh đi từ trước tới sau hoán vị đó.

Trên đồ thị nhỏ đã chắc là DAG:

1. Liệt kê mọi đường từ `s` tới `t` bằng DFS.
2. Tính tổng trọng số từng đường từ dữ liệu gốc.
3. Lấy giá trị lớn nhất và đếm số đường đạt nó.
4. So với kết quả DP; với dữ liệu nhỏ có thể giữ số đếm thật trước khi lấy modulo.

Thêm ca chu trình riêng để kiểm tra nhánh `CYCLE`. Không dùng một bộ sinh chỉ tạo DAG rồi kết luận đã kiểm tra phát hiện chu trình.

Các bảng và phương pháp trong bài là thiết kế tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một verdict AC từ hệ thống chấm.

## 19. Câu hỏi tự kiểm tra

### Câu 1: Có cạnh từ đỉnh nhãn 7 tới đỉnh nhãn 2 thì đồ thị có chu trình không?

**Gợi ý giải:** Không thể kết luận chỉ từ nhãn. Chu trình phụ thuộc việc có đường quay lại, không phụ thuộc nhãn tăng hay giảm. Cần một thứ tự tô-pô thật hoặc một chứng minh đại lượng tăng theo cạnh.

### Câu 2: Vì sao không khởi tạo best bằng 0 cho bài có nguồn cố định?

**Gợi ý giải:** Nó coi mọi đỉnh như đã có đường giá trị 0, tạo nguồn giả và loại sai các đường tổng âm. Chỉ nguồn có cơ sở hữu hạn; các đỉnh khác bắt đầu bất khả thi.

### Câu 3: Khi tìm thấy đường tốt hơn tới v, vì sao gán ways[v] thay vì cộng?

**Gợi ý giải:** Những cách được đếm với giá trị thấp hơn không còn tối ưu. Chỉ các đường tới qua ứng viên mới tạo giá trị tốt hơn mới được giữ. Khi giá trị bằng nhau mới cộng thêm số cách.

### Câu 4: ways[v] bằng 0 có chắc v không tới được không?

**Gợi ý giải:** Không. Số cách theo modulo có thể bằng 0 dù có rất nhiều đường. Kiểm tra `best[v]` hoặc một cờ tới được riêng theo thiết kế.

### Câu 5: Tại sao trọng số âm không làm DP một lượt trên DAG sai?

**Gợi ý giải:** Phụ thuộc vẫn theo thứ tự tô-pô và không có vòng để đi lặp. Ta xét mọi cạnh cuối sau khi các nguồn đã tối ưu, không dùng giả thiết rằng giá trị luôn tăng trên đường đi.

### Câu 6: Đứng trước trong một thứ tự tô-pô có đồng nghĩa có đường tới đỉnh đứng sau không?

**Gợi ý giải:** Không. Hai đỉnh không so sánh được có thể nằm theo một trong nhiều thứ tự. Tô-pô tôn trọng cạnh bắt buộc, không tạo cạnh giữa mọi cặp trước–sau.

### Câu 7: Trong dãy con tăng, vì sao cần cả j<i và a[j]<a[i]?

**Gợi ý giải:** Điều kiện vị trí giữ thứ tự dãy con, còn điều kiện giá trị giữ tăng nghiêm ngặt. Bỏ một trong hai sẽ giải một bài khác. Sắp mảng theo giá trị không bảo toàn thứ tự vị trí gốc.

### Câu 8: Có thể thêm mọi cạnh bắc cầu rồi giữ nguyên bài đếm đường không?

**Gợi ý giải:** Không. Cạnh mới tạo đường với dãy đỉnh mới và có thể bỏ qua đỉnh có trọng số âm. Khả năng tới được được giữ, nhưng số đường và giá trị theo đường gốc có thể thay đổi.