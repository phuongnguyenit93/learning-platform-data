# Sử dụng small to large và DSU on tree cho thông tin cây con

Một số bài trên cây yêu cầu biết màu, tần suất hoặc một thống kê của toàn bộ cây con tại mọi đỉnh. Nếu với mỗi u lại duyệt tất cả hậu duệ để đếm từ đầu, tổng công việc có thể tới O(n^2) trên cây dạng chuỗi.

Hai hướng thường dùng là:

- **Small to large:** mỗi vùng giữ một container, khi hợp nhất thì chuyển dữ liệu từ vùng nhỏ vào vùng lớn để hạn chế số lần di chuyển.
- **DSU on tree theo kiểu sack:** giữ một trạng thái đếm dùng chung, xử lý và xóa các nhánh nhẹ, giữ nhánh nặng, rồi thêm phần còn lại để trả lời tại cha.

Chúng cùng khai thác việc dữ liệu của một phần nhỏ không thể bị xử lý như phần nhỏ quá nhiều lần trước khi vùng chứa nó lớn lên đáng kể. Tuy nhiên, cách lưu và hợp nhất khác nhau; DSU on tree trong bài không phải một cấu trúc Union–Find gọi find và unite để quản lý liên thông.

Bài học dùng bài đếm số màu khác nhau trong cây con của mỗi đỉnh. Phần cài đặt chọn sack với mảng tần suất sau nén màu, thứ tự Euler để thêm hoặc xóa cả cây con, và stack sự kiện để không cần đệ quy sâu n.

## 1. Bài toán thông tin cây con và cận bậc hai

Root cây tại 1. Mỗi đỉnh u có màu color[u]. Cần tính:

\[
\operatorname{answer}[u]
=\left|\{\operatorname{color}[v]:v\text{ thuộc cây con }u\}\right|.
\]

Cây con tính cả u. Hai đỉnh cùng màu chỉ đóng góp một màu khác nhau, nhưng khi thêm hoặc xóa đỉnh vẫn phải theo dõi số lần xuất hiện của màu đó.

Một lời giải trực tiếp:

```text
với mỗi u:
    tạo bộ đếm rỗng
    duyệt mọi đỉnh trong cây con u
    đếm các màu có xuất hiện
```

Trên chuỗi root tại một đầu, kích thước các cây con lần lượt n,n-1,...,1. Tổng số đỉnh được xử lý là:

\[
n+(n-1)+\cdots+1=O(n^2).
\]

Chỉ thay set bằng một container nhanh hơn không loại được việc duyệt lại quá nhiều lần. Cần chia sẻ hoặc giữ lại dữ liệu giữa những cây con có phần chung lớn.

### Vì sao chỉ cộng các đáp án con không đủ?

Nếu hai cây con có các tập màu {1,2} và {2,3}, tổng số màu khác nhau là 3, không phải 2+2=4. Answer của con chỉ là một số, không cho biết màu nào trùng với con khác.

Cần giữ một mô tả đủ chi tiết như tập màu hoặc tần suất theo màu để hợp nhất đúng. Thống kê cuối cùng O(1) không có nghĩa dữ liệu trung gian cũng chỉ cần một số.

## 2. Small to large: chuyển phần nhỏ vào phần lớn

Mỗi vùng dữ liệu được biểu diễn bằng một container. Khi gộp hai vùng, chọn vùng nhỏ làm nguồn, duyệt các phần tử của nó và đưa vào container lớn. Sau đó container nhỏ không còn sở hữu dữ liệu riêng cần giữ.

Nếu mỗi phần tử tồn tại như một bản ghi riêng và không bị gộp trùng, một phần tử chỉ được di chuyển khi container chứa nó ít nhất tăng gấp đôi. Nó không thể trải qua quá O(log n) lần tăng như vậy trước khi chứa trong vùng tối đa n phần tử.

Vì thế tổng số lần chuyển là O(n log n), thay vì có thể O(n^2) khi luôn sao chép vùng lớn vào vùng nhỏ.

### Container có khóa trùng cần chọn cách chứng minh cẩn thận

Trong map đếm màu, hai vùng có cùng màu sẽ cộng vào cùng khóa. Số khóa sau gộp không nhất thiết bằng tổng số khóa ban đầu. Không nói máy móc rằng “mọi khóa còn lại luôn vào map có số khóa gấp đôi” khi phép gộp có thể làm mất bản sao trùng.

Một cách thiết kế dễ phân tích là giữ thêm **mass**, số đỉnh gốc mà container đang đại diện. Map lưu tần suất; mass đếm số lần xuất hiện, không phải số màu khác nhau.

Khi gộp hai bag, đổi quyền sở hữu nếu cần để bag đích có mass lớn hơn hoặc bằng nguồn:

```text
nếu target.mass < source.mass:
    đổi target và source

với mỗi (màu, số lượng) trong source.map:
    target.map[màu] += số lượng

target.mass += source.mass
hủy hoặc xóa container nguồn
```

Số khóa được quét ở nguồn không vượt source.mass. Có thể tính chi phí quét đó vào các đỉnh mà nguồn đại diện. Sau gộp, vùng chứa mỗi đỉnh phía nguồn ít nhất tăng gấp đôi theo mass, dù số khóa có trùng nhiều đến đâu.

Mỗi đỉnh bị tính chi phí như vậy O(log n) lần, nên tổng số khóa nguồn được xử lý có cận O(n log n). Với std::map, mỗi lần tra hoặc thêm khóa mất O(log n), cho cận tổng O(n log^2 n), ngoài các phần tuyến tính.

Nếu dùng unordered_map với thao tác trung bình kỳ vọng hằng số và quản lý cấp phát phù hợp, có thể đạt cận kỳ vọng tốt hơn cho phần gộp. Không biến cận kỳ vọng thành bảo đảm xấu nhất bất kể dữ liệu và cách băm.

### Gộp từ con lên cha

Tại một đỉnh u:

1. Tính bag của từng con.
2. Gộp các bag theo quy tắc nhỏ vào lớn.
3. Thêm một lần xuất hiện của color[u], tăng mass thêm 1.
4. Lưu answer[u]=số khóa có tần suất dương.

Sau khi đã ghi answer của con, bag của con có thể được chuyển quyền sở hữu hoặc tiêu thụ trong bag cha. Không còn bảo đảm mỗi con vẫn giữ một container độc lập đầy đủ để hỏi lại trực tiếp sau đó.

### Tránh sao chép toàn bộ map lớn

Nếu mỗi u lưu một bản sao riêng của mọi dữ liệu cây con, trên chuỗi có thể cần tổng kích thước O(n^2). Đổi sang `map` không làm biến mất chi phí sao chép.

Small to large dùng lại container lớn bằng đổi con trỏ, chuyển quyền sở hữu hoặc một cách gộp có chi phí phù hợp. Hủy bag nhỏ khi không còn cần; giữ riêng mảng answer để không mất kết quả đã tính.

Cách cài bằng container thường thuận tiện khi dữ liệu thưa, khóa động hoặc thống kê cần chính một cấu trúc tập. Bản sack phía sau chọn một trạng thái đếm chung để tránh có nhiều map cùng tồn tại.

## 3. Sack: một trạng thái dùng chung cho nhiều cây con

Duy trì:

- freq[c]: số đỉnh đang hoạt động có màu c.
- distinct: số màu đang có freq lớn hơn 0.

Thêm một đỉnh u:

```text
nếu freq[color[u]] bằng 0: tăng distinct
 tăng freq[color[u]]
```

Xóa một đỉnh u:

```text
 giảm freq[color[u]]
 nếu freq[color[u]] bằng 0: giảm distinct
```

Thứ tự kiểm tra trước hay sau thay đổi quan trọng. Khi thêm, màu mới xuất hiện ở chuyển 0->1. Khi xóa, màu biến mất ở chuyển 1->0.

Không chỉ giữ một cờ “đã thấy màu”. Nếu có ba đỉnh cùng màu đang hoạt động rồi xóa một đỉnh, màu vẫn phải được tính. Cần tần suất để biết lúc nào số lần xuất hiện thực sự về 0.

### Nén màu

Màu có thể là số lớn hoặc âm. Distinct chỉ phụ thuộc hai màu có bằng nhau hay không. Có thể sắp và loại trùng danh sách màu, ánh xạ mỗi màu sang một chỉ số từ 0 tới C-1.

Mảng freq khi đó chỉ cần C<=n ô. Sort và tìm chỉ số bằng lower_bound mất O(n log n), mỗi lần cập nhật freq sau đó O(1).

Nếu bài còn dùng giá trị số gốc của màu, chẳng hạn cộng các nhãn màu, phải giữ palette để tra lại nhãn. Chỉ số nén không phải chính giá trị màu được phép đem cộng thay thế.

## 4. Chọn cây con nặng để giữ trạng thái

Tính subtreeSize[u]. Với mỗi u có con, chọn con có size lớn nhất là heavy[u]. Những con khác là con nhẹ.

Một cạnh tới con nhẹ v thỏa:

\[
\operatorname{subtreeSize}[v]
<\frac{\operatorname{subtreeSize}[u]}2.
\]

Nếu không, cùng với con nặng có size không nhỏ hơn v, tổng số đỉnh ở các cây con vượt size của u. Do đó một đường từ gốc tới một đỉnh chỉ có O(log n) cạnh nhẹ.

DSU on tree dùng tính chất này để chỉ thêm lại hoặc dọn cả cây con qua những cạnh nhẹ. Một cây con lớn được giữ khi xử lý cha, thay vì quét lại nó tại mọi mức của một chuỗi.

Tên heavy ở đây dựa vào số đỉnh, không phải số màu khác nhau. Chọn theo size cho cận trực tiếp bằng số lần các đỉnh được thêm, xóa, kể cả khi rất nhiều đỉnh có cùng màu.

### Cách gọi solve(u,keep)

Ý nghĩa trong lịch xử lý của bài:

- Khi bắt đầu solve, trạng thái dùng chung đang rỗng.
- Khi lấy answer[u], trạng thái chứa đúng các đỉnh cây con u.
- Nếu keep=true, giữ trạng thái đó sau khi trả về.
- Nếu keep=false, xóa toàn bộ cây con u trước khi trả về, trạng thái lại rỗng.

Quy trình:

```text
solve(u, keep):
    với mọi con nhẹ v:
        solve(v, false)

    nếu có con nặng h:
        solve(h, true)

    với mọi con nhẹ v:
        thêm mọi đỉnh của cây con v
    thêm u

    answer[u] = distinct

    nếu keep=false:
        xóa mọi đỉnh của cây con u
```

Con nhẹ được xử lý và dọn trước, nên không làm nhiễu đáp án của những con xử lý tiếp. Con nặng xử lý sau và được giữ; lúc gộp chỉ cần thêm các con nhẹ cùng u.

### Không thêm cây con nặng lần thứ hai

Ngay trước bước thêm các con nhẹ, trạng thái đã chứa toàn bộ cây con heavy[u]. Nếu lặp thêm mọi con kể cả heavy, các đỉnh của nhánh nặng bị đếm hai lần.

Distinct có thể tạm thời chưa đổi khi cùng màu vẫn đang có tần suất dương, nên lỗi này có thể bị che trên một vài câu trả lời. Khi dọn hoặc ghép ở các mức sau, tần suất dư sẽ làm trạng thái sai. Bất biến cần đúng theo số lần xuất hiện của từng đỉnh, không chỉ một con số distinct tình cờ đúng.
## 5. Thứ tự Euler để thêm và xóa một cây con

DFS ghi mỗi đỉnh đúng một lần vào euler **khi bắt đầu vào đỉnh**. Lưu:

- tin[u]: vị trí của u trong euler.
- tout[u]: số đỉnh đã được ghi khi hoàn tất toàn bộ cây con u.

Theo quy ước chỉ tăng chỉ số khi vào một đỉnh mới, các đỉnh cây con u nằm đúng trong:

\[
[\operatorname{tin}[u],\operatorname{tout}[u]).
\]

Kích thước cây con bằng tout[u]-tin[u]. Để thêm hoặc xóa cả vùng:

```text
với i từ tin[u] tới tout[u]-1:
    thay đổi trạng thái của đỉnh euler[i]
```

Thao tác này vẫn mất O(size[u]), không phải O(1). Tính nhanh của DSU on tree đến từ việc tổng các lần quét vùng được giới hạn, không phải từ việc mỗi cây con đã thành một khoảng.

### Không dùng thứ tự BFS làm khoảng cây con

Một thứ tự cha trước con đủ để cộng size từ dưới lên nhưng chưa đủ cho tính liên tiếp. Với cây 1-2,1-3,2-4, BFS có thể cho [1,2,3,4]. Cây con 2 là {2,4}, không nằm liên tiếp trong thứ tự đó.

Lượt Euler cần hoàn tất một nhánh trước khi chuyển sang nhánh anh em. Bản lặp vì thế giữ khung gồm đỉnh và chỉ số cạnh tiếp theo, chỉ đặt tout khi khung đã xét hết cạnh.

Không tăng timer thêm một lần lúc thoát rồi vẫn dùng tout-tin làm số đỉnh. Có thể có quy ước Euler khác, nhưng các cận và cách quét phải nhất quán với quy ước đã chọn.

## 6. Mô phỏng lịch sack bằng stack sự kiện

Đệ quy solve có thể sâu n trên một chuỗi. Thay nó bằng ba loại sự kiện:

| Sự kiện | Việc thực hiện |
|---|---|
| SOLVE(u,keep) | Lên lịch các lời gọi con và bước hoàn tất của u |
| COLLECT(u) | Thêm các cây con nhẹ, thêm u, lưu answer[u] |
| CLEAR(u) | Xóa toàn bộ cây con u khỏi trạng thái |

Do stack lấy phần tử thêm sau ra trước, khi gặp SOLVE(u,keep), push theo thứ tự ngược với lịch muốn chạy:

1. Nếu keep=false, push CLEAR(u).
2. Push COLLECT(u).
3. Nếu có con nặng, push SOLVE(heavy[u],true).
4. Push SOLVE(v,false) cho mọi con nhẹ v.

Kết quả thực thi là: các con nhẹ xong và dọn sạch, con nặng xong và giữ lại, COLLECT trả lời cho u, cuối cùng CLEAR nếu cần.

Các con nhẹ có thể được xử lý theo thứ tự ngược danh sách kề do LIFO. Không ảnh hưởng đáp án vì chúng đều được dọn trước nhánh kế tiếp và thống kê không phụ thuộc thứ tự.

### CLEAR phải chạy sau khi lưu đáp án

Nếu xóa trước COLLECT hoặc trước lúc lấy distinct, answer của u không còn mô tả toàn bộ cây con. Ngược lại, nếu quên CLEAR cho một con nhẹ, dữ liệu của nó có thể còn lại khi tính một cây con anh em và làm đáp án của anh em bị nhiễu.

Sự kiện keep không có nghĩa u đã có đáp án thì sẽ giữ vĩnh viễn dữ liệu tới cuối chương trình. Một cây con được giữ cho cha vẫn có thể bị xóa khi cha thuộc một nhánh nhẹ của mức cao hơn.

Chỉ cần answer đã lưu độc lập; việc xóa trạng thái tần suất không xóa đáp án của những đỉnh đã hoàn tất.

## 7. Bài toán hoàn chỉnh

Cho cây vô hướng đơn, liên thông gồm n đỉnh đánh số từ 1 tới n, gốc cố định là 1. Mỗi đỉnh u có một màu nguyên c[u]. Với mọi u, hãy in số màu khác nhau trong cây con u, tính cả u.

Ràng buộc:

\[
1\le n\le200000,\qquad -10^9\le c[u]\le10^9.
\]

Đề bảo đảm có đúng n-1 cạnh, không có tự nối và cạnh song song. Màu là nhãn để so bằng nhau; không cộng trị số nhãn màu vào đáp án. Không có thao tác đổi màu hoặc đổi cạnh sau đầu vào.

### Dữ liệu vào

Dòng đầu chứa n. Dòng thứ hai chứa n màu c[1],c[2],...,c[n]. Mỗi dòng trong n-1 dòng tiếp theo chứa một cạnh vô hướng u,v, với số hiệu đỉnh thuộc đoạn 1 tới n.

### Dữ liệu ra

In n số answer[1],answer[2],...,answer[n] trên một dòng.

### Ví dụ

Dữ liệu vào:

```text
7
1 2 1 3 2 3 4
1 2
1 3
2 4
2 5
3 6
6 7
```

Kết quả:

```text
4 2 3 1 1 2 1
```

Cây con 2 gồm các đỉnh 2,4,5 có các màu 2,3,2 nên có 2 màu. Cây con 3 gồm 3,6,7 có các màu 1,3,4 nên có 3 màu. Cây con của gốc chứa 4 màu khác nhau.

### Theo dõi một phần trạng thái của ví dụ

Chọn heavy[1]=2; con nhẹ 3 được xử lý trước:

| Thời điểm | Các đỉnh đang hoạt động | Thông tin được giữ |
|---|---|---|
| Ngay trước khi trả lời tại 3 | {3,6,7} | Distinct=3, lưu answer[3]=3 |
| Sau CLEAR(3) | Rỗng | Distinct=0 |
| Sau SOLVE(2,true) | {2,4,5} | Freq màu 2 bằng 2, màu 3 bằng 1; distinct=2 |
| COLLECT(1) thêm cây con 3 và đỉnh 1 | {1,2,3,4,5,6,7} | Distinct=4, lưu answer[1]=4 |

Không cộng answer[2]+answer[3]+1 để trả lời gốc: màu 3 xuất hiện ở cả hai nhánh, màu của gốc cũng trùng với một đỉnh bên dưới. Mảng freq thực hiện việc hợp nhất chính xác theo từng màu.

## 8. Cài đặt C++17 không đệ quy theo chiều cao cây

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Frame {
    int vertex;
    int nextEdge;
};

enum class EventType {
    Solve,
    Collect,
    Clear
};

struct Event {
    EventType type;
    int vertex;
    bool keep;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<int> color(n + 1);
    vector<int> palette;
    palette.reserve(n);
    for (int u = 1; u <= n; ++u) {
        cin >> color[u];
        palette.push_back(color[u]);
    }
    sort(palette.begin(), palette.end());
    palette.erase(unique(palette.begin(), palette.end()), palette.end());
    for (int u = 1; u <= n; ++u) {
        color[u] = static_cast<int>(
            lower_bound(palette.begin(), palette.end(), color[u])
            - palette.begin());
    }

    vector<vector<int>> graph(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    // DFS co moc vao, ra de cay con la khoang Euler nua mo.
    vector<int> parent(n + 1, 0);
    vector<int> tin(n + 1, -1);
    vector<int> tout(n + 1, -1);
    vector<int> euler;
    euler.reserve(n);
    vector<Frame> callStack;
    callStack.reserve(n);

    tin[1] = 0;
    euler.push_back(1);
    callStack.push_back({1, 0});

    while (!callStack.empty()) {
        int u = callStack.back().vertex;
        if (callStack.back().nextEdge ==
            static_cast<int>(graph[u].size())) {
            tout[u] = static_cast<int>(euler.size());
            callStack.pop_back();
            continue;
        }

        int edgeIndex = callStack.back().nextEdge;
        ++callStack.back().nextEdge;
        int v = graph[u][edgeIndex];
        if (tin[v] != -1) {
            continue;
        }

        parent[v] = u;
        tin[v] = static_cast<int>(euler.size());
        euler.push_back(v);
        callStack.push_back({v, 0});
    }

    vector<int> subtreeSize(n + 1, 0);
    vector<int> heavy(n + 1, 0);
    for (int u = 1; u <= n; ++u) {
        subtreeSize[u] = tout[u] - tin[u];
    }
    for (int u = 1; u <= n; ++u) {
        for (int v : graph[u]) {
            if (parent[v] != u) {
                continue;
            }
            if (heavy[u] == 0 ||
                subtreeSize[v] > subtreeSize[heavy[u]]) {
                heavy[u] = v;
            }
        }
    }

    vector<int> frequency(palette.size(), 0);
    vector<int> answer(n + 1, 0);
    int distinct = 0;

    auto changeVertex = [&](int u, int delta) {
        int c = color[u];
        if (delta == 1) {
            if (frequency[c] == 0) {
                ++distinct;
            }
            ++frequency[c];
        } else {
            // Trong chuong trinh, delta con lai luon la -1.
            --frequency[c];
            if (frequency[c] == 0) {
                --distinct;
            }
        }
    };

    auto changeSubtree = [&](int u, int delta) {
        for (int i = tin[u]; i < tout[u]; ++i) {
            changeVertex(euler[i], delta);
        }
    };

    vector<Event> events;
    events.reserve(3 * n);
    events.push_back({EventType::Solve, 1, true});

    while (!events.empty()) {
        Event event = events.back();
        events.pop_back();
        int u = event.vertex;

        if (event.type == EventType::Solve) {
            if (!event.keep) {
                events.push_back({EventType::Clear, u, false});
            }
            events.push_back({EventType::Collect, u, false});

            if (heavy[u] != 0) {
                events.push_back({EventType::Solve, heavy[u], true});
            }
            for (int v : graph[u]) {
                if (parent[v] == u && v != heavy[u]) {
                    events.push_back({EventType::Solve, v, false});
                }
            }
        } else if (event.type == EventType::Collect) {
            for (int v : graph[u]) {
                if (parent[v] == u && v != heavy[u]) {
                    changeSubtree(v, 1);
                }
            }
            changeVertex(u, 1);
            answer[u] = distinct;
        } else {
            changeSubtree(u, -1);
        }
    }

    for (int u = 1; u <= n; ++u) {
        if (u > 1) {
            cout << ' ';
        }
        cout << answer[u];
    }
    cout << '\n';
    return 0;
}
```

### Stack được thêm theo thứ tự ngược lịch cần chạy

Mã push CLEAR trước, nhưng nó nằm dưới COLLECT và các lời gọi con, nên chạy cuối. Con nặng được push trước các con nhẹ, nên chạy sau khi mọi nhánh nhẹ đã xử lý và dọn.

Không đổi thứ tự các push chỉ vì muốn mã đọc từ trên xuống giống đệ quy. Với LIFO, lịch thực thi sẽ bị đảo. Có thể dùng một kiểu khung nhiều giai đoạn khác, nhưng phải giữ cùng quan hệ trước–sau.

### Cha được lưu từ đúng cây gốc hóa

Euler và parent được tạo trong cùng một DFS từ 1. Khi duyệt danh sách kề để chọn heavy hoặc tạo sự kiện con, điều kiện parent[v]==u chỉ chọn con trực tiếp, không lấy cạnh đi lên.

Tin=-1 là dấu chưa thăm; gốc có tin=0 nên không bị phát hiện lại qua cạnh ngược. Tout chỉ được ghi sau khi mọi cạnh của khung đã xong, giữ đúng khoảng cây con.

### CLEAR xóa từng lần xuất hiện, không xóa cả màu tùy tiện

Nếu màu c có nhiều đỉnh trong cây con, mỗi lần changeVertex(...,-1) chỉ giảm một đơn vị. Distinct giảm đúng khi lần xuất hiện cuối biến mất.

Không gán frequency[c]=0 ngay ở đỉnh đầu tiên có màu c được xóa rồi tiếp tục giảm ở những đỉnh khác: sẽ tạo số âm và phá trạng thái. Mỗi vùng bị dọn đang chứa đúng các đỉnh cần xóa theo lịch solve, nên việc trừ từng lần xuất hiện có đủ số đếm.

### Giữ đáp án riêng khỏi trạng thái tạm

Answer được ghi lúc cây con đầy đủ. Sau đó CLEAR có thể đưa mọi tần suất về 0 mà answer vẫn giữ nguyên. Vì dữ liệu màu và cây không đổi, kết quả đã tính vẫn có hiệu lực.

Mã không cần lưu một freq riêng cho từng u. Một mảng theo màu và mảng answer theo đỉnh có hai vai trò khác nhau; không sao chép trạng thái đếm tại mọi nút chỉ để lưu một số kết quả.

## 9. Chứng minh tính đúng của sack

Chứng minh theo lời gọi solve tương đương với stack sự kiện. Giả sử khi vào lời gọi, trạng thái hoạt động rỗng.

### Xử lý con nhẹ không để lại nhiễu

Mỗi solve(v,false) xử lý trọn cây con v, ghi đúng đáp án trong vùng của nó, rồi xóa toàn bộ vùng. Trạng thái rỗng được khôi phục trước khi bắt đầu con kế tiếp.

Vì vậy các con nhẹ được giải độc lập, không có màu từ một nhánh chưa cần thiết được tính vào đáp án nhánh khác.

### Con nặng được giữ và phần còn lại được thêm đúng một lần

Sau khi mọi con nhẹ xong, trạng thái vẫn rỗng. Solve(heavy[u],true) trả trạng thái chứa đúng cây con nặng.

COLLECT thêm các cây con nhẹ, vốn rời nhau và không giao cây con nặng, rồi thêm chính u. Tập đỉnh hoạt động lúc này là đúng cây con u, mỗi đỉnh một lần.

Mảng frequency là số lần xuất hiện thật của từng màu trong tập ấy; distinct đếm đúng các màu có tần suất dương. Lưu answer[u] vì vậy trả đúng mục tiêu.

### Trạng thái sau lời gọi đúng hợp đồng

Nếu keep=true, không có bước dọn và trạng thái cây con u được giữ cho cha. Nếu keep=false, CLEAR trừ đúng từng đỉnh của cây con u, đưa mọi số đếm của trạng thái hiện có về 0.

Lá là trường hợp cơ sở: không có con, chỉ thêm chính nó, lưu 1 màu, rồi giữ hoặc xóa theo keep. Quy nạp từ các con lên cha cho mọi lời gọi đúng; gốc chạy từ trạng thái rỗng nên mọi answer được tính đúng.

Stack sự kiện thực hiện chính lịch đó, nên thay đệ quy bằng stack không thay ý nghĩa thuật toán.

## 10. Vì sao tổng công việc chỉ O(n log n)?

Một lần quét cây con có thể lớn, nhưng không diễn ra ở mọi cạnh cha–con theo cách duyệt lại toàn bộ.

Trong lịch của mã:

- Mỗi đỉnh được thêm riêng một lần ở COLLECT của chính nó: tổng n lần.
- Với mỗi cạnh nhẹ u-v, COLLECT(u) thêm lại mọi đỉnh trong cây con v một lần.
- Chính lời gọi solve(v,false) ở cạnh nhẹ đó dọn cây con v một lần.
- Cạnh nặng được giữ, không tạo lần quét lại toàn bộ chỉ để cha nhận dữ liệu.

Tổng số lần đổi trạng thái đỉnh có dạng:

\[
n+2\sum_{u-v\text{ là cạnh nhẹ}}\operatorname{subtreeSize}[v],
\]

với gốc được gọi keep=true như mã. Mỗi đỉnh nằm trong cây con của O(log n) đầu cạnh nhẹ trên đường lên gốc, nên tổng là O(n log n).

Một lần changeVertex mất O(1) nhờ màu đã nén và mảng frequency. Số sự kiện SOLVE,COLLECT,CLEAR là O(n); các vòng chỉ duyệt danh sách con để lên lịch cũng tổng O(n), ngoài phần quét cây con đã tính.

Nén màu mất O(n log n), Euler và chọn heavy mất O(n). Tổng thời gian:

\[
O(n\log(n+1)).
\]

Các danh sách cạnh, Euler, khung DFS, sự kiện, mảng cấu trúc, màu và tần suất đều O(n). Tổng bộ nhớ O(n).

Trên chuỗi, hầu hết các cạnh là nặng nên số lần quét lại rất ít; cận chung vẫn bao phủ cây có nhiều nhánh nhẹ. Không gọi mỗi solve là O(log n): một lời gọi riêng có thể quét một vùng lớn. Cận là tổng công việc trên toàn bộ cây.

Nếu một thống kê mở rộng cần O(log n) cho mỗi lần thêm,xóa, phần sack có thể thành O(n log^2 n). Phải nhân thêm chi phí thao tác trạng thái, không giữ O(n log n) chỉ vì cách chọn heavy không đổi.
## 11. Hai cách dùng cùng một nguyên lý, khác cách lưu

Tên gọi trong các tài liệu có thể chồng lấn: một số lời giải gọi cả gộp map nhỏ vào lớn là DSU on tree. Để tránh phụ thuộc tên, hãy nhìn xem mã thực sự giữ dữ liệu kiểu nào.

| Yếu tố | Gộp container nhỏ vào lớn | Sack dùng trạng thái chung |
|---|---|---|
| Nơi giữ dữ liệu | Bag của các vùng, có chuyển quyền sở hữu | Một mảng hoặc cấu trúc trạng thái đang hoạt động |
| Cách cha nhận dữ liệu | Gộp nội dung container con | Giữ trạng thái con nặng và thêm lại các con nhẹ |
| Dọn dữ liệu | Tiêu thụ hoặc hủy container nguồn sau gộp | Remove toàn bộ vùng của lời gọi keep=false |
| Điều cần tránh | Sao chép lại container lớn ở mọi mức | Quét lại cây con nặng hoặc không xóa nhánh nhẹ |
| Điều kiện phân tích | Chi phí gộp phần nhỏ và thao tác từng khóa | Số cạnh nhẹ và chi phí add/remove từng đỉnh |

Cả hai đều tính xong đáp án của con trước khi hợp nhất cho cha. Cả hai cần lưu answer riêng nếu dữ liệu chi tiết của con sẽ bị tiêu thụ hoặc xóa sau đó.

### Phác thảo gộp map với mass

Một bag có bảng `count`, cùng số đỉnh đại diện là mass. Quy trình khái niệm:

```text
build(u):
    bag = rỗng, mass = 0

    với mỗi con v:
        childBag = build(v)
        nếu bag.mass < childBag.mass:
            đổi quyền sở hữu bag và childBag
        với mỗi (c, f) trong childBag.count:
            bag.count[c] += f
        bag.mass += childBag.mass
        hủy childBag

    bag.count[color[u]] += 1
    bag.mass += 1
    answer[u] = số khóa trong bag.count
    trả quyền sở hữu bag
```

Dữ liệu tần suất luôn dương ở các khóa đang lưu, vì cách này chỉ cộng. Nếu một biến thể có giảm tần suất về 0, muốn dùng count.size() làm số màu phải xóa khóa 0 hoặc duy trì distinct riêng.

Đổi quyền sở hữu không có nghĩa sao chép mọi phần tử map vào một biến khác. Khi cài thực tế, chọn cơ chế chuyển hoặc swap container phù hợp. Những bag đã bị tiêu thụ không còn giữ một bản sao độc lập để hỏi lại toàn bộ chi tiết.

Với các bag đại diện những vùng đỉnh rời nhau và việc hủy nguồn sau gộp, số khóa cùng tồn tại được kiểm soát theo các vùng đang giữ, thay vì lưu mọi cây con đầy đủ. Trong thời gian gộp có thể có các bản sao khóa ở nguồn và đích, nhưng vẫn có cận bộ nhớ O(n) cho cách quản lý quyền sở hữu này.

Đệ quy trong phác thảo chỉ mô tả phụ thuộc. Nếu n lớn và cây sâu, có thể dùng order ngược hoặc khung lặp để cài, giống nhu cầu tránh đệ quy sâu của sack.

### Vì sao chọn sack cho bản cài chính?

Màu có thể nén thành C<=n chỉ số. Thêm và xóa một đỉnh chỉ đổi một ô tần suất và distinct, có chi phí O(1). Giữ một mảng dùng chung làm phần thống kê đơn giản và cho cận O(n log n).

Nếu dữ liệu không có thao tác xóa thuận tiện nhưng có phép gộp container rõ ràng, cách small to large có thể phù hợp hơn. Nếu cần giữ chi tiết mọi phiên bản cây con để truy vấn sau đó, phải có cách lưu bền hoặc dữ liệu khác; không mặc định container bị gộp mất vẫn có thể dùng như cũ.

## 12. Mở rộng thông tin được lấy khi cây con đang hoạt động

Tại đúng thời điểm COLLECT(u) vừa thêm đủ dữ liệu, frequency mô tả toàn bộ cây con u. Có thể trả nhiều câu hỏi gắn với u nếu đã biết cách duy trì thống kê cần thiết.

### Số lần xuất hiện của một màu

Nếu hỏi màu c có bao nhiêu lần trong cây con u, lấy frequency[id(c)] tại thời điểm này. Nếu màu không có trong palette của toàn cây, đáp án là 0, không dùng một chỉ số không tồn tại để truy cập mảng.

Nhiều truy vấn cùng u có thể được gom trước vào danh sách của u và trả khi trạng thái đúng. Không dùng frequency còn lại ở cuối chương trình để trả cho mọi u: lúc ấy gốc keep=true đang giữ toàn cây, không phải từng cây con.

### Số màu xuất hiện đúng k lần

Có thể lưu thêm countOfFrequency[f], số màu đang có tần suất dương đúng f. Khi một màu chuyển từ old sang new:

- Nếu old>0, giảm countOfFrequency[old].
- Đổi frequency của màu.
- Nếu new>0, tăng countOfFrequency[new].

Sau đó câu hỏi “đúng k lần” với k>=1 lấy countOfFrequency[k] trong O(1). Không đưa mọi màu chưa xuất hiện vào ô 0 rồi tính chúng như các màu trong cây con.

Việc thêm một cấu trúc không làm tự thay đổi lịch sack. Nó chỉ bổ sung dữ liệu phải được cập nhật nhất quán trong cả add và remove.

### Số màu xuất hiện ít nhất k lần

Nếu cần nhiều k khác nhau, có thể duy trì dữ liệu theo tần suất với một cấu trúc hỗ trợ tổng trên đoạn tần suất, chẳng hạn Fenwick tree. Một lần đổi tần suất chuyển một đơn vị từ mức old sang mức new, bỏ mức 0 khỏi các màu đang hiện diện.

Mỗi add/remove có thể tốn O(log n), nên tổng thời gian sack có thể lên O(n log^2 n), cộng chi phí trả truy vấn. Không dùng nguyên cận O(n log n) của bản chỉ cập nhật một mảng hằng số thao tác.

### Màu có tần suất lớn nhất hoặc tổng nhãn đồng hạng

Đây là những thống kê cần thêm dữ liệu ngoài distinct. Đặc biệt, khi remove làm tần suất lớn nhất giảm, kết quả cực đại cũ hoặc tổng những màu đồng hạng cũ có thể không còn đúng.

Có thể thiết kế quy tắc cập nhật theo các mức tần suất hoặc tận dụng việc một CLEAR dọn trọn trạng thái về rỗng, nhưng phải chứng minh đúng với lịch dùng cụ thể. Chỉ viết cập nhật lúc add và bỏ qua remove không đủ cho một trạng thái được tái sử dụng giữa các nhánh.

Nếu cần cộng nhãn màu gốc, dùng palette để lấy lại nhãn và chọn kiểu tổng phù hợp. Các chỉ số nén 0,1,2,... chỉ giữ quan hệ bằng nhau, không giữ phép cộng của nhãn gốc.

## 13. Những điều kiện về truy vấn và dữ liệu

### Cây và màu tĩnh

Mọi answer trong bài được tính cho màu và tập cạnh ban đầu. Nếu đổi màu của một đỉnh, đáp án của nhiều tổ tiên có thể thay đổi. Thay riêng color[u] rồi in lại mảng answer cũ không cập nhật được chúng.

Nếu truy vấn có cập nhật màu xen kẽ, cần một phương pháp phù hợp với bài động hoặc tổ chức offline có xử lý thời gian. Bản sack hiện tại là lịch duyệt để tính thông tin của các cây con tĩnh, không tự là cấu trúc cho cập nhật online.

### Gốc cố định

Cây con của u phụ thuộc gốc 1. Đổi gốc có thể làm một vùng trở thành phần bù của cây con cũ hoặc toàn cây, nên khoảng [tin[u],tout[u]) cũ không còn mặc định là tập đỉnh cần hỏi.

Nếu chỉ có một gốc mới và muốn tính lại toàn bộ, có thể chạy lại tiền xử lý theo gốc đó trong giới hạn cho phép. Nếu mỗi truy vấn dùng một gốc khác, cần phân tích thêm quan hệ cây con theo gốc, không chỉ đổi giá trị biến root.

### Thống kê cây con khác thống kê đường đi

Khoảng Euler một lần vào đỉnh biểu diễn một cây con. Một đường u-v không nhất thiết là một khoảng như vậy. Không quét [tin[u],tin[v]] rồi coi đó là các đỉnh trên đường.

Các kỹ thuật cho truy vấn đường có thể dùng biểu diễn và lịch add/remove khác. Điều cần giữ là tập đang hoạt động phải đúng tập mà truy vấn hỏi, không phải chỉ có cùng số lượng đỉnh.

### Không phải lúc nào cũng cần DSU on tree

Với chỉ một cây con cần đếm, một lượt duyệt trực tiếp có thể đủ. Nếu mỗi đỉnh chỉ có một giá trị cộng được từ các con mà không gặp trùng khóa, DP tổng hợp đơn giản O(n) thường đã giải xong.

Với đúng bài số màu khác nhau trên các cây con tĩnh, Euler còn đưa mọi truy vấn về số phần tử phân biệt trên các đoạn mảng. Có thể xử lý offline bằng Fenwick tree và lần xuất hiện gần nhất:

1. Quét euler từ trái sang phải.
2. Mỗi màu chỉ đánh dấu 1 tại lần xuất hiện mới nhất đã quét; gỡ dấu ở vị trí cũ.
3. Với truy vấn có cận phải r đã quét đủ, tổng dấu trong [l,r) là số màu có xuất hiện trong đoạn.

Cách này cũng có thể đạt O(n log n) cho các câu hỏi của bài. Nó dựa vào cấu trúc riêng của đếm phân biệt tĩnh. Sack thuận tiện khi cần nhiều thống kê tần suất hơn và có quy tắc thêm,xóa phù hợp.

Không chọn một kỹ thuật chỉ vì tên bài có “cây con”. Hãy xét lượng thông tin cần hợp nhất, loại truy vấn và khả năng duy trì trạng thái.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Cộng số màu khác nhau của các con | Đếm trùng màu giữa các nhánh | Giữ tập hoặc tần suất để hợp nhất theo khóa |
| Duyệt lại toàn cây con tại mọi u | Có thể O(n^2) trên chuỗi | Giữ phần lớn hoặc chỉ quét lại qua cạnh nhẹ |
| Nói khóa map luôn vào container gấp đôi dù có gộp trùng | Lập luận thiếu khi số khóa không cộng | Dùng phân tích phù hợp, như mass số đỉnh của phiên bản bài |
| Sao chép map lớn của con vào map mới ở mọi cha | Tốn lại dữ liệu lớn nhiều lần | Chuyển quyền sở hữu, swap và chỉ gộp phần nhỏ |
| Giữ mọi map con đầy đủ sau khi gộp | Có thể O(n^2) bộ nhớ | Lưu answer riêng và tiêu thụ container khi hợp đồng cho phép |
| Chọn heavy theo số màu thay số đỉnh trong mã sack | Không còn cận theo số đỉnh được quét đã chứng minh | Chọn size lớn nhất hoặc có phân tích mới |
| Dùng thứ tự BFS làm khoảng Euler | Cây con có thể bị xen nhánh khác | Ghi thứ tự vào DFS và cận ra nhất quán |
| Tout tăng theo sự kiện thoát nhưng dùng như số vị trí đỉnh | Quét sai cận hoặc đếm thừa | Dùng một quy ước nửa mở chỉ tăng lúc vào như mã |
| Thêm lại heavy trong COLLECT | Tần suất nhánh nặng bị nhân đôi | Chỉ thêm các con nhẹ và chính u |
| Quên dọn một con nhẹ | Dữ liệu nhiễu đáp án các nhánh sau | Solve con nhẹ với keep=false |
| Dọn con nặng trước khi cha gộp | Mất dữ liệu cần được giữ | Solve heavy với keep=true |
| Push sự kiện theo thứ tự muốn chạy từ trên xuống | LIFO đảo lịch xử lý | Push ngược lịch thực thi |
| Dùng một cờ màu thay tần suất | Xóa một lần có thể xóa cả màu còn hiện diện | Theo dõi frequency và chuyển 0/1 |
| Gán freq[c]=0 ở từng đỉnh xóa rồi vẫn trừ tiếp | Sinh tần suất âm | Remove từng lần xuất hiện đúng một đơn vị |
| Dùng frequency ở cuối để trả mọi answer | Trạng thái cuối thường là toàn cây | Ghi hoặc trả truy vấn tại COLLECT của đúng u |
| Màu lớn đem làm chỉ số trực tiếp | Vượt phạm vi hoặc tốn bộ nhớ | Nén màu hoặc dùng cấu trúc khóa phù hợp |
| Cộng chỉ số nén khi đề yêu cầu tổng nhãn thật | Sai đại lượng | Giữ ánh xạ palette về giá trị gốc |
| Thêm cấu trúc O(log n) mỗi đổi trạng thái nhưng báo O(n log n) | Bỏ một hệ số chi phí | Nhân số add/remove với chi phí thật |
| Đổi màu hoặc cạnh rồi dùng lại answer | Kết quả thuộc dữ liệu cũ | Xây lại hoặc có phương pháp cho cập nhật |
| Dùng DSU Union–Find để thay lịch sack | Chưa có cơ chế trạng thái cây con và remove | Phân biệt liên thông với hợp nhất thống kê |

Nếu distinct đúng nhưng tổng tần suất sai, thuật toán vẫn có lỗi trạng thái có thể lộ ở mức cao hơn. Không xác nhận chỉ bằng một số answer của gốc; cần thử cả các nhánh nhỏ và những màu lặp giữa chúng.

Nếu một thay đổi chỉ làm mã “không bị số âm” bằng cách ép frequency về max(0,freq-1), nó có thể che việc remove sai vùng. Cần sửa lịch và tập hoạt động đúng, không kẹp giá trị để bỏ dấu hiệu vi phạm bất biến.
## 15. Bộ ca tự kiểm thử

Các ca trong bảng độc lập và có gốc 1.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh | Một màu bất kỳ | Answer[1]=1 |
| Mọi màu bằng nhau | Cây có bất kỳ hình dạng | Mọi answer bằng 1 |
| Mọi màu khác nhau | Cây có bất kỳ hình dạng | Answer[u]=subtreeSize[u] |
| Chuỗi dài | Mỗi đỉnh có tối đa một con | Giữ nhánh nặng, không quét lại toàn vùng ở mỗi cha |
| Hình sao | Nhiều con nhẹ có màu khác nhau | Nhánh nhẹ được dọn trước nhánh sau |
| Hai nhánh có màu trùng | Cùng màu ở nhiều cây con | Không cộng các answer con trực tiếp |
| Một màu xuất hiện nhiều lần trong heavy | Lặp ở nhiều đỉnh của nhánh được giữ | Tần suất không bị nhân đôi khi cha gộp |
| Màu chỉ có ở một nhánh nhẹ | Nhánh đó cần bị dọn khi giải anh em | Không để màu dư trong trạng thái |
| Size con bằng nhau | Nhiều lựa chọn heavy hợp lệ | Đáp án không phụ thuộc phá hòa |
| Nhãn màu âm và lớn | Có -10^9,0,10^9 và các lần lặp | Nén đúng quan hệ bằng nhau |
| Gốc có màu trùng với hậu duệ | Màu của u không tạo màu mới | Thêm chính u vẫn đúng theo tần suất |
| Nhãn đỉnh hoán vị | Cha có thể mang số hiệu lớn hơn con | Không dựa vào số hiệu để xử lý từ dưới lên |
| Chuỗi 200000 đỉnh | Độ sâu cực lớn | Khung và sự kiện lặp, không tràn ngăn xếp đệ quy |
| Cây cân đối lớn | Nhiều mức cạnh nhẹ | Tổng add/remove theo cận O(n log n) |

### Ca hình sao làm lộ việc không dọn nhánh nhẹ

Dữ liệu vào:

```text
5
9 1 2 1 3
1 2
1 3
1 4
1 5
```

Kết quả:

```text
4 1 1 1 1
```

Gốc có các màu 9,1,2,3. Mọi lá có đúng một màu, dù một số lá cùng màu với nhau. Nếu dữ liệu một con nhẹ còn sót lại, một lá khác có thể bị tính nhiều hơn một màu.

Đáp án của gốc đúng chưa đủ để chứng minh các lời gọi con đúng: trạng thái lẫn màu giữa các lá có thể vẫn chứa đủ tập màu của toàn cây khi tới gốc, nhưng đã làm sai những đáp án nhỏ hơn.

### Ca hai nhánh cùng màu

Dữ liệu vào:

```text
5
0 -7 -7 4 4
1 2
1 3
2 4
3 5
```

Kết quả:

```text
3 2 2 1 1
```

Hai cây con 2 và 3 đều có tập màu {-7,4}, mỗi vùng có 2 màu. Gốc thêm màu 0 nhưng hợp của toàn bộ chỉ có 3 màu, không phải 2+2+1=5.

Ca này đồng thời kiểm tra nhãn âm, nhãn 0 và việc nhiều đỉnh chia sẻ một chỉ số nén.

### Ca chuỗi với màu lặp

Dữ liệu vào:

```text
5
1 2 1 3 2
1 2
2 3
3 4
4 5
```

Kết quả:

```text
3 3 3 2 1
```

Mỗi đỉnh không phải lá chỉ có một con nặng. Trạng thái được giữ liên tục và chỉ thêm một đỉnh ở từng mức. Nếu bản cài vẫn quét lại toàn bộ heavy ở mọi cha, dữ liệu lớn dạng này có thể biến thành công việc bậc hai.

### Đối chiếu trực tiếp trên cây nhỏ

Một lời giải tham chiếu có thể làm riêng cho mỗi u:

1. Dùng cây đã root hoặc một phép duyệt độc lập để liệt kê các hậu duệ của u, gồm chính u.
2. Đưa các màu gốc của những đỉnh đó vào một set riêng.
3. Lấy kích thước set và so answer[u].

Trên n nhỏ, cách O(n^2) hoặc chậm hơn một hệ số log vẫn dùng được để kiểm tra. Không dùng cùng trạng thái frequency đang được sack giữ để tạo đáp án tham chiếu, vì lỗi còn sót trạng thái có thể ảnh hưởng cả hai phía so sánh.

Nếu dùng khoảng Euler để liệt kê tham chiếu, trước hết cần xác nhận khoảng Euler độc lập. Một phương án khác là đi xuống theo danh sách con và dùng set cục bộ, để không phụ thuộc chính tin,tout đang kiểm tra.

Có thể sinh cây bằng cách lần lượt gắn đỉnh mới vào một đỉnh đã có, rồi hoán vị nhãn. Với màu, cần có cả miền rất nhỏ để nhiều màu trùng và miền lớn để gần như mọi màu khác nhau. Chỉ sinh toàn màu riêng biệt không kiểm tra đủ chuyển tần suất nhiều lần.

### Kiểm tra trạng thái tại các mốc sự kiện

Trong một bản tự kiểm thử nhỏ, có thể giữ thêm cờ active[u] để đối chiếu:

- Add chỉ xảy ra khi u chưa hoạt động.
- Remove chỉ xảy ra khi u đang hoạt động.
- Trước một SOLVE theo lịch đã nêu, tập hoạt động rỗng.
- Sau COLLECT(u), tập hoạt động đúng bằng cây con u.
- Sau CLEAR(u), tập hoạt động rỗng.

Tại COLLECT(u), có thể dựng bộ đếm trực tiếp từ các đỉnh cây con rồi so **mọi tần suất**, không chỉ distinct. Tổng frequency phải bằng subtreeSize[u], và số màu có tần suất dương phải bằng distinct.

Khi gốc keep=true đã hoàn tất, tổng tần suất bằng n và frequency khớp số lần xuất hiện của mỗi màu trong toàn cây. Đó là trạng thái cuối được chủ động giữ, không phải một nhánh nhẹ quên dọn.

Những kiểm tra này giúp phát hiện việc thêm heavy hai lần, bỏ sót add chính u hoặc xóa sai cận. Không cần giữ cờ active trong lời giải chính khi lịch đã đúng và chỉ cần kết quả cuối.

### Kiểm tra Euler và heavy riêng

Các bất biến tiền xử lý:

- Euler có đúng n phần tử, mỗi đỉnh một lần.
- Tin là vị trí của chính u trong euler.
- Cây con u đúng bằng các đỉnh ở [tin[u],tout[u]).
- Mọi tout[u]>tin[u], lá có độ dài khoảng 1.
- Các khoảng cây con của hai con trực tiếp khác nhau không giao nhau.
- SubtreeSize[u]=tout[u]-tin[u].
- Heavy[u], nếu khác 0, là một con trực tiếp có kích thước lớn nhất.

Không cần heavy của hai bản cài trùng nhau khi có nhiều con đồng hạng. So tính chất size lớn nhất và đáp án, không yêu cầu cùng một cây con được giữ.

Nếu toàn bộ các khoảng đã đúng nhưng tần suất tại COLLECT sai, lỗi thường nằm ở lịch sự kiện hoặc add/remove. Nếu một cây con bị lẫn đỉnh nhánh khác ngay cả khi liệt kê riêng, cần sửa lượt DFS Euler trước.

### Kiểm tra small to large theo quyền sở hữu

Nếu chọn cài phiên bản map thay sack, ngoài so answer còn cần kiểm tra:

- Mass bằng tổng số lần xuất hiện mà bag đại diện, không phải số khóa.
- Tổng các tần suất trong map bằng mass.
- Mọi khóa đang lưu có tần suất dương.
- Bag nguồn sau khi đã tiêu thụ không còn được đọc như dữ liệu độc lập của cây con cũ.
- Đổi bag lớn bằng chuyển hoặc swap, không sao chép toàn bộ dữ liệu lớn mỗi mức.

Một hàm container mang tên merge không tự bảo đảm cộng tần suất của những khóa trùng đúng quy tắc bài. Phải xác định rõ cách hợp nhất từng cặp khóa–giá trị và việc gì xảy ra với dữ liệu nguồn sau đó.

Dùng cây chuỗi nhiều màu khác nhau để làm lộ sao chép lặp và bộ nhớ nhiều bản. Dùng mọi đỉnh cùng màu để kiểm tra mass khác số khóa và tần suất được cộng đúng qua các lần gộp.

### Những quan hệ hỗ trợ kiểm tra kết quả

Với cây và gốc giữ nguyên:

- Hoán vị thứ tự nhập cạnh không làm đổi answer, dù Euler và cách chọn heavy có thể đổi.
- Đảo hai đầu một cạnh vô hướng không đổi bài toán.
- Đổi nhãn màu bằng một ánh xạ một–một trên các màu đang dùng giữ nguyên mọi answer.
- Gộp hai màu thành một nhãn không thể làm số màu khác nhau của một cây con tăng.
- Tách một màu thành nhiều nhãn mới không trùng với màu khác không thể làm số màu khác nhau giảm.
- Mọi answer[u] nằm trong đoạn 1 tới subtreeSize[u].

Nếu hoán vị nhãn đỉnh, phải ánh xạ cả gốc về đúng đỉnh tương ứng và mọi cạnh. Trong bài đầu vào quy ước gốc luôn là 1, một phép hoán vị đỉnh bất kỳ làm gốc cũ chuyển sang số khác sẽ đổi bài nếu không điều chỉnh cách diễn đạt hoặc giới hạn phép hoán vị giữ 1.

Các tính chất trên không đủ riêng lẻ để xác nhận tối ưu thời gian hoặc tính đúng. Một lời giải duyệt lại O(n^2) vẫn cho mọi answer đúng trên ca nhỏ, nên phải kết hợp kiểm tra kích thước lớn và phân tích số lần add/remove.

### Kiểm tra chi phí thực sự

Có thể đếm số lần changeVertex được gọi, phân riêng add và remove, trên các dạng chuỗi,sao,cây cân đối. So với công thức n+2 tổng size của các đầu cạnh nhẹ trong bản gốc keep=true.

Nếu số lần quét cây con nặng xuất hiện ở mỗi tổ tiên trên chuỗi, cần xem lại COLLECT có bỏ heavy hay không. Nếu mảng freq được xóa toàn bộ bằng một vòng C phần tử sau mọi con nhẹ, phần dọn có thể thành O(nC) thay vì chi phí theo kích thước vùng; mã bài chỉ trừ các đỉnh thật sự thuộc vùng cần dọn.

Kích thước n lớn cũng kiểm tra stack tường minh của DFS và lịch sự kiện. Có một DFS lặp không đủ tránh tràn ngăn xếp nếu phần solve vẫn đệ quy sâu n ở một nơi khác.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 16. Câu hỏi tự kiểm tra

### Câu 1. Small to large có chỉ nghĩa là chọn một map bất kỳ làm đích không?

Không. Cần một quy tắc phần nhỏ vào phần lớn và cách đo kích thước gắn với chứng minh. Bản gộp map trong bài dùng mass số đỉnh được đại diện để bảo đảm số lần chuyển có cận, dù số khóa có thể trùng.

### Câu 2. Vì sao không cộng answer của các con để ra answer của cha?

Vì cùng một màu có thể xuất hiện ở nhiều nhánh. Một số đếm không cho biết các khóa trùng; phải hợp nhất tập hoặc tần suất, rồi lấy số màu thực sự hiện diện.

### Câu 3. DSU on tree trong bài có dùng find và unite không?

Không. Nó là lịch giữ và xóa trạng thái thống kê trên các cây con. Union–Find quản lý các tập liên thông là một cấu trúc khác, dù hai kỹ thuật có tên liên quan tới việc gộp dữ liệu.

### Câu 4. Tại sao giữ con nặng và dọn con nhẹ?

Để phần lớn được cha dùng lại mà không quét lại toàn bộ. Mỗi đỉnh chỉ nằm dưới O(log n) cạnh nhẹ, nên các lần thêm lại và dọn vùng có tổng O(n log n).

### Câu 5. Sau solve(v,false), dữ liệu nào còn lại?

Trạng thái tần suất hoạt động được dọn về rỗng, nhưng answer đã ghi cho v và các hậu duệ vẫn giữ. Không cần giữ chi tiết bag của v để bảo toàn một kết quả số đã tính.

### Câu 6. Tại sao COLLECT chỉ thêm các con nhẹ?

Vì dữ liệu cây con nặng đã được solve(heavy,true) giữ lại. Thêm nó nữa sẽ đếm mỗi đỉnh trong nhánh nặng hai lần và có thể làm trạng thái dọn sai ở mức sau.

### Câu 7. Một màu có nhiều đỉnh thì remove một đỉnh có xóa màu đó không?

Chỉ khi tần suất chuyển về 0. Nếu còn một hoặc nhiều đỉnh khác cùng màu đang hoạt động, màu vẫn đóng góp vào distinct. Đó là lý do cần đếm tần suất thay vì chỉ một cờ.

### Câu 8. Vì sao dùng Euler không làm mỗi lần quét cây con thành O(1)?

Khoảng chỉ cho biết các vị trí cần xử lý, vẫn phải đi qua từng đỉnh để đổi tần suất. Cận nhanh đến từ số lần một đỉnh bị thêm,xóa trên toàn lịch sack, không phải bản thân biểu diễn khoảng.

### Câu 9. Thay DFS Euler bằng thứ tự BFS có được không?

Không nếu vẫn dùng một khoảng liên tiếp cho cây con. BFS có thể xen các đỉnh của hai nhánh vào cùng mức. Cần thứ tự vào DFS hoàn tất trọn nhánh như mã.

### Câu 10. Tại sao chọn con nặng theo số đỉnh thay vì số màu khác nhau?

Chi phí add/remove trong sack tính theo số đỉnh được quét. Chọn size lớn nhất cho bất đẳng thức giảm một nửa ở cạnh nhẹ theo đúng chi phí đó. Một tiêu chí khác cần phân tích riêng.

### Câu 11. Có thể dùng màu nén để tính tổng nhãn màu gốc không?

Không nói chung. Nén giữ quan hệ bằng nhau và thứ tự để tra cứu, không giữ phép cộng của nhãn. Phải lấy lại giá trị gốc từ palette và dùng kiểu tổng phù hợp.

### Câu 12. Mã có trả đúng sau khi một đỉnh đổi màu không?

Không tự động. Answer đã tính cho dữ liệu tĩnh ban đầu, còn nhiều cây con tổ tiên có thể bị ảnh hưởng. Bài có cập nhật cần cách xử lý thời gian hoặc một cấu trúc khác được thiết kế cho yêu cầu đó.

Small to large và sack đều giảm việc làm lại thông tin bằng cách dùng lại một phần dữ liệu lớn. Với gộp container, cần quản lý chi phí chuyển và quyền sở hữu; với sack, cần giữ đúng lịch con nhẹ,con nặng,gộp,trả lời,dọn. Khi tập hoạt động chính xác và mỗi lần thêm,xóa có chi phí rõ ràng, các thống kê cây con được tính hiệu quả mà không lưu một bản đầy đủ cho mọi đỉnh.