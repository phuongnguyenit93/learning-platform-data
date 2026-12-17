# Phân biệt đỉnh đã thăm, đang xử lý và đã hoàn tất

Trong nhiều bài duyệt đồ thị, một biến `visited` đủ để tránh thăm lặp. Nhưng nếu cần phát hiện chu trình có hướng, xử lý phụ thuộc hoặc lấy thứ tự hoàn tất của DFS, câu hỏi “đỉnh này đã từng được thấy chưa?” chưa đủ.

Ta cần phân biệt:

- Đỉnh **chưa được phát hiện**.
- Đỉnh **đang được xử lý**: lời gọi DFS của nó đã bắt đầu nhưng chưa kết thúc.
- Đỉnh **đã hoàn tất**: lời gọi DFS đã duyệt hết các cạnh đi ra và các lời gọi con cần thiết đã trả về.

Một cạnh đi tới đỉnh đang xử lý có ý nghĩa khác hẳn một cạnh đi tới đỉnh đã hoàn tất. Nhầm hai trường hợp sẽ làm một đồ thị không chu trình bị báo có chu trình, hoặc làm chương trình đệ quy mãi trên một vòng phụ thuộc.

Bài học xây dựng DFS ba màu, chứng minh cách phát hiện chu trình có hướng và tạo thứ tự tô-pô, rồi triển khai DFS lặp bằng các khung xử lý để đáp ứng đồ thị lớn. Các ví dụ bổ sung làm rõ vì sao không dùng nguyên quy tắc của DFS cho BFS hoặc đồ thị vô hướng.

## 1. “Đã thăm” có thể đang chỉ những việc khác nhau

Một đỉnh có thể đã:

- Được phát hiện lần đầu.
- Được đưa vào một stack hoặc queue chờ.
- Bắt đầu duyệt danh sách kề.
- Duyệt một số cạnh nhưng chưa hết.
- Duyệt xong mọi cạnh đi ra.

Những thời điểm đó không đồng nhất. Khi viết một cờ, cần định nghĩa nó đánh dấu **sự kiện nào**.

Với một bài chỉ đếm thành phần liên thông, điều quan trọng thường là mỗi đỉnh được nhận vào một thành phần một lần. Cờ đánh dấu ngay lúc phát hiện có thể đủ.

Với một bài phụ thuộc có hướng, ta còn cần biết một đỉnh đã được hoàn tất hay vẫn nằm trên chuỗi lời gọi hiện tại. Một ô boolean không thể tự lưu ba tình huống, trừ khi có thêm một cấu trúc khác biểu diễn phần thông tin còn thiếu.

### Ví dụ hai đồ thị không thể phân biệt chỉ bằng “đã thấy v”

Đồ thị thứ nhất:

```text
1 -> 2 -> 3
          |
          v
          1
```

Có chu trình `1->2->3->1`. Khi DFS từ 1 gặp cạnh 3->1, đỉnh 1 đã thấy nhưng lời gọi của nó vẫn đang chờ nhánh con.

Đồ thị thứ hai:

```text
1 -> 2
|    |
v    v
3 -> 4
```

Các cạnh là `1->2`, `1->3`, `2->4`, `3->4`. DFS có thể hoàn tất nhánh `2->4` trước khi vào 3. Khi gặp 3->4, đỉnh 4 đã thấy **và đã hoàn tất**. Đồ thị này không có chu trình.

Quy tắc “gặp một đỉnh đã thăm thì có chu trình” báo sai đồ thị thứ hai. Điều cần biết là trạng thái của đỉnh trong tiến trình DFS, không chỉ nó xuất hiện trước đó hay chưa.

## 2. Ba màu và các mốc chuyển trạng thái

Dùng mảng `color`:

| Mã | Tên thường dùng | Ý nghĩa chính xác |
|---:|---|---|
| 0 | Trắng | Chưa bắt đầu một lời gọi DFS cho đỉnh |
| 1 | Xám | Đã vào DFS, chưa thoát lời gọi của đỉnh |
| 2 | Đen | Đã thoát lời gọi sau khi xử lý hết cạnh đi ra |

Một đỉnh có tiến trình:

\[
0\longrightarrow1\longrightarrow2.
\]

Không đưa nó về 0 trong cùng một lượt DFS toàn đồ thị. Các thuật toán quay lui trên cấu hình có thể có quy tắc khác, nhưng đó không phải DFS ba màu đang xét.

### Mốc vào

Ngay khi bắt đầu xử lý một đỉnh trắng:

```cpp
color[u] = 1;
```

Phải đánh dấu trước khi gọi xuống hàng xóm. Nếu chờ tới sau mọi con mới đánh dấu, cạnh quay về u có thể coi u vẫn trắng và sinh lời gọi vô hạn.

### Mốc ra

Chỉ sau khi đã duyệt hết danh sách kề và mọi lời gọi con đã kết thúc:

```cpp
color[u] = 2;
```

Không đặt màu đen ngay sau khi phát hiện một hàng xóm hoặc ngay khi đẩy u vào stack. “Hoàn tất” cần đại diện đúng phần việc đã thực hiện, không chỉ một dòng đặt cờ thuận tiện.

### Xám trong DFS chuẩn là chuỗi tổ tiên đang hoạt động

Ở một lượt DFS tuần tự đúng với ngữ nghĩa lời gọi, các đỉnh xám chính là những đỉnh trên ngăn xếp lời gọi hiện tại. Chúng tạo một đường trong cây DFS từ gốc đang duyệt tới đỉnh hiện tại.

Đỉnh hiện tại cũng xám. Một đỉnh khác xám là tổ tiên đang chờ nhánh bên dưới trả về. Các nhánh đã trả về có màu đen.

Tính chất này là cơ sở của phát hiện chu trình. Nó không tự đúng nếu ta chỉ đẩy hàng loạt đỉnh vào một stack chờ rồi gọi mọi đỉnh chờ là xám.

## 3. Phản ứng theo màu của đỉnh đích

Khi DFS tại u xét cạnh có hướng `u->v`:

### v trắng

Chưa được duyệt. Ghi nhận u là cha trong cây DFS nếu cần, rồi bắt đầu DFS(v).

Khi DFS(v) trả về bình thường, v và mọi lời gọi bên trong nó đã hoàn tất. DFS(u) mới tiếp tục cạnh sau của u.

### v xám

Trong DFS chuẩn, v nằm trên chuỗi tổ tiên đang hoạt động, hoặc v=u đối với cạnh tự nối.

Đường cây DFS từ v tới u cộng cạnh u->v tạo chu trình có hướng. Có thể báo chu trình ngay.

Không bỏ cạnh về cha của DFS trong đồ thị có hướng. Nếu có cạnh u->parent[u], đường cha tới u và cạnh ngược đó tạo một chu trình dài hai; nó là dữ liệu cần phát hiện.

### v đen

DFS(v) đã hoàn tất. Cạnh này không phải bằng chứng trực tiếp của một chu trình theo ngăn xếp hiện tại. Không cần gọi lại DFS(v).

Đồ thị vẫn có thể có chu trình ở nơi khác, nhưng phải được phát hiện bằng các cạnh và trạng thái tương ứng. Không biến mỗi cạnh tới màu đen thành một kết luận sai.

Bảng ngắn:

| Màu v khi xét u->v | Cách xử lý của DFS phát hiện chu trình có hướng |
|---|---|
| 0 | Gọi xuống v |
| 1 | Có chu trình |
| 2 | Bỏ qua lời gọi lặp, tiếp tục cạnh khác |

## 4. DFS đệ quy biểu diễn tự nhiên trạng thái đang xử lý

Mã minh họa cho đồ thị có hướng:

```cpp
bool dfs(int u) {
    color[u] = 1;

    for (int v : graph[u]) {
        if (color[v] == 1) {
            return true;
        }
        if (color[v] == 0 && dfs(v)) {
            return true;
        }
    }

    color[u] = 2;
    finishOrder.push_back(u);
    return false;
}
```

Đoạn này giả định graph, color và finishOrder đã được khai báo, khởi tạo phù hợp. Kết quả true nghĩa đã phát hiện chu trình; false nghĩa phần DFS đã xử lý không phát hiện cạnh về đỉnh đang hoạt động.

Một lời gọi dfs(u) chỉ ghi màu đen sau vòng cạnh. Khi đi xuống một con, ngăn xếp ngôn ngữ tự nhớ:

- Đỉnh u đang tạm dừng.
- Cạnh nào của u sẽ được xét tiếp sau khi con trả về.
- Lúc nào toàn bộ lời gọi u thực sự hoàn tất.

Đó là thông tin mà một DFS lặp muốn mô phỏng đầy đủ phải giữ lại, không chỉ một danh sách các đỉnh chưa pop.

### Dừng sớm khi tìm chu trình

Nếu hàm trả true giữa vòng cạnh, một số đỉnh có thể còn màu xám. Điều đó không sai nếu toàn bộ việc tìm chu trình dừng tại đây và không dùng bảng như một kết quả DFS hoàn tất.

Không tiếp tục một thuật toán khác với giả thiết “mọi đỉnh đã xử lý đều đen” sau khi chủ động dừng sớm. Nếu cần tiếp tục hoặc tái sử dụng trạng thái cho một mục tiêu khác, phải xác định lại hợp đồng hoàn tất và dữ liệu còn hợp lệ.

### Độ sâu có thể là n

Đồ thị chuỗi `1->2->...->n` tạo n lời gọi lồng nhau. Cận thời gian O(n+m) không bảo đảm ngăn xếp đệ quy của môi trường chứa được n khung.

Với n tới 200000, bản lặp giữ khung tường minh là một cách kiểm soát độ sâu ở vùng lưu trữ động thay vì dựa vào ngăn xếp lời gọi. Nó vẫn cần O(n) bộ nhớ cho các khung trong trường hợp xấu nhất.

## 5. Vì sao một stack các đỉnh chờ chưa đủ cho ba màu?

Để chỉ tìm mọi đỉnh tới được, cách pop u rồi đẩy các hàng xóm chưa thăm có thể dùng được nếu đánh dấu đúng. Nhưng những đỉnh đang chờ trong stack không nhất thiết đều là tổ tiên của đỉnh hiện tại.

Xét đồ thị không chu trình:

```text
1 -> 2
1 -> 3
3 -> 2
```

Nếu xử lý 1 bằng cách đưa cả 2 và 3 vào stack, đánh dấu cả hai là xám, rồi pop 3 trước, cạnh 3->2 sẽ gặp màu xám. Nhưng 2 chỉ là một nhánh đang chờ; không có đường 2 tới 3 để khép chu trình.

Báo chu trình từ cạnh này là sai. Ý nghĩa “xám là đang chờ đâu đó trong stack” không tương đương “xám là tổ tiên trên chuỗi DFS đang hoạt động”.

### Mô phỏng đúng điểm dừng và quay lại

Dùng một khung:

```cpp
struct Frame {
    int vertex;
    int nextEdge;
};
```

`nextEdge` là chỉ số cạnh đi ra tiếp theo chưa được xử lý của vertex. Stack giữ đúng các lời gọi đang hoạt động.

Mỗi vòng:

- Nếu đỉnh ở khung trên cùng đã hết cạnh, đặt đen, ghi finishOrder rồi pop khung.
- Nếu còn cạnh, tăng nextEdge của khung cha trước khi xử lý cạnh đó.
- Nếu đích trắng, đặt xám và push một khung con mới.
- Nếu đích xám, phát hiện chu trình.
- Nếu đích đen, tiếp tục khung hiện tại.

Cha không bị pop khi vừa đẩy con. Nó ở lại để tiếp tục đúng cạnh tiếp theo sau khi con hoàn tất. Vì vậy các đỉnh xám lại đúng là đường tổ tiên đang hoạt động như DFS đệ quy.

### Hai kiểu DFS lặp giải hai nhu cầu khác nhau

Một stack đơn giản đánh dấu lúc phát hiện có thể đủ cho khả năng tới được. Muốn thời điểm ra, cạnh về tổ tiên hoặc mô phỏng chính xác đệ quy thì cần thêm thông tin giai đoạn.

Không có mâu thuẫn giữa hai cách: chúng hứa cung cấp những dữ liệu khác nhau. Chỉ nhận diện kiểu container là stack chưa xác định được toàn bộ ngữ nghĩa một phép duyệt.
## 6. Bài toán hoàn chỉnh: phát hiện chu trình và lấy thứ tự tô-pô

Cho đồ thị **có hướng** gồm n đỉnh đánh số từ 1 tới n và m cạnh. Có thể có cạnh tự nối và nhiều cạnh cùng hướng nối cùng một cặp đỉnh.

- Nếu có chu trình có hướng, in `CYCLE`.
- Nếu không có chu trình, in `DAG`, rồi in một thứ tự tô-pô của tất cả n đỉnh.

Trong bài này, cạnh `u->v` có nghĩa **u phải xuất hiện trước v** trong thứ tự kết quả. Khi mô hình hóa bài phụ thuộc thực tế, cần chọn chiều cạnh phù hợp: nếu v cần u hoàn thành trước, thêm cạnh u->v.

Giới hạn:

\[
1\le n\le200000,\qquad 0\le m\le400000.
\]

Đồ thị có thể không liên thông nếu bỏ qua hướng cạnh. Chỉ chạy DFS từ đỉnh 1 có thể bỏ sót cả đỉnh lẫn chu trình.

### Dữ liệu vào

Dòng đầu chứa n và m. Mỗi dòng trong m dòng tiếp theo chứa hai số u, v biểu diễn cạnh u->v, với 1 <= u, v <= n.

### Dữ liệu ra

Nếu có chu trình, chỉ in:

```text
CYCLE
```

Nếu không có chu trình, dòng đầu in `DAG`, dòng sau in một hoán vị n đỉnh sao cho với mọi cạnh u->v, u đứng trước v. Có thể có nhiều đáp án hợp lệ.

### Ví dụ không có chu trình

Dữ liệu vào:

```text
4 4
1 2
1 3
2 4
3 4
```

Một kết quả hợp lệ, cũng là kết quả của chương trình bên dưới với đúng thứ tự cạnh này:

```text
DAG
1 3 2 4
```

Đỉnh 4 đứng sau cả 2 lẫn 3. Việc 3 gặp lại đỉnh 4 đã hoàn tất không tạo ra chu trình.

### Ví dụ có chu trình

Dữ liệu vào:

```text
3 3
1 2
2 3
3 1
```

Kết quả:

```text
CYCLE
```

Cạnh 3->1 đi tới đỉnh vẫn đang xử lý, khép đường DFS `1->2->3` thành chu trình.

## 7. Cài đặt C++17 bằng các khung DFS

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Frame {
    int vertex;
    int nextEdge;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<int>> graph(n + 1);
    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
    }

    // 0: chua bat dau, 1: dang xu ly, 2: da hoan tat.
    vector<int> color(n + 1, 0);
    vector<int> finishOrder;
    finishOrder.reserve(n);

    vector<Frame> callStack;
    callStack.reserve(n);

    bool hasCycle = false;

    for (int start = 1; start <= n && !hasCycle; ++start) {
        if (color[start] != 0) {
            continue;
        }

        color[start] = 1;
        callStack.push_back({start, 0});

        while (!callStack.empty() && !hasCycle) {
            int u = callStack.back().vertex;

            if (callStack.back().nextEdge ==
                static_cast<int>(graph[u].size())) {
                color[u] = 2;
                finishOrder.push_back(u);
                callStack.pop_back();
                continue;
            }

            int edgeIndex = callStack.back().nextEdge;
            ++callStack.back().nextEdge;
            int v = graph[u][edgeIndex];

            if (color[v] == 0) {
                color[v] = 1;
                callStack.push_back({v, 0});
            } else if (color[v] == 1) {
                hasCycle = true;
            }
            // Neu v da den, khong goi lai DFS(v).
        }
    }

    if (hasCycle) {
        cout << "CYCLE\n";
        return 0;
    }

    reverse(finishOrder.begin(), finishOrder.end());

    cout << "DAG\n";
    for (int i = 0; i < n; ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << finishOrder[i];
    }
    cout << '\n';
    return 0;
}
```

### Vì sao tăng nextEdge trước khi xuống con?

Sau khi lấy cạnh thứ k của u, khung u phải nhớ lần tiếp theo xét cạnh k+1. Nếu tăng chỉ số sau khi con hoàn tất nhưng không lưu đúng khung cha, chương trình có thể cập nhật nhầm khung con hoặc xét lại cạnh cũ.

Trong mã trên, `edgeIndex` và u được chép ra trước. Chỉ số của khung u được tăng khi u còn ở đỉnh stack, rồi mới push con. Khi con bị pop, khung u đã sẵn sàng cho cạnh kế tiếp.

### Không giữ tham chiếu qua push_back

Nếu viết `Frame& frame = callStack.back()`, việc `push_back` có thể cấp phát lại vùng nhớ của vector và làm tham chiếu đó mất hiệu lực. Không được dùng một tham chiếu như vậy sau thao tác có thể gây cấp phát lại.

Mã trên chỉ dùng giá trị u, edgeIndex và truy cập `back()` tại thời điểm cần, không giữ tham chiếu qua lần push. `reserve(n)` còn giúp hạn chế cấp phát vì số khung cùng tồn tại không vượt quá n, nhưng tính đúng của cách truy cập không dựa vào việc một tham chiếu cũ còn hợp lệ.

### Vì sao không gọi clear cho mỗi gốc?

Nếu chưa thấy chu trình, vòng while chỉ kết thúc khi stack rỗng. Vì thế khi bắt đầu gốc trắng tiếp theo, không còn khung của gốc trước.

Nếu thấy chu trình, toàn bộ hai vòng dừng và chương trình chỉ in `CYCLE`. Các đỉnh xám còn lại không được dùng để dựng thứ tự tô-pô. Không cần giả vờ hoàn tất những khung chưa duyệt hết cạnh.

### Không dùng finishOrder của một lượt dừng sớm

Trước lúc tìm thấy chu trình, một số nhánh có thể đã đen và được đưa vào finishOrder. Danh sách này chỉ ghi những lời gọi đã kết thúc; nó chưa phải thứ tự tô-pô của toàn bộ đồ thị.

Chỉ đảo và in danh sách sau khi xác nhận không có chu trình và đã xét mọi gốc trắng. Khi đó mỗi đỉnh được đưa vào đúng một lần, nên kích thước danh sách bằng n.

## 8. Theo dõi ví dụ để thấy thời điểm hoàn tất

Xét lại các cạnh theo thứ tự nhập:

```text
1: 2, 3
2: 4
3: 4
4: (khong co canh)
```

Bảng ghi stack theo hướng từ gốc tới đỉnh đang xử lý. Cột màu xám chỉ các lời gọi còn hoạt động; các đỉnh chưa có trong hai tập xám, đen vẫn trắng.

| Sự kiện | Stack đang hoạt động | Các đỉnh xám | Các đỉnh đen | finishOrder |
|---|---|---|---|---|
| Bắt đầu 1 | [1] | {1} | {} | [] |
| Xét 1->2, vào 2 | [1,2] | {1,2} | {} | [] |
| Xét 2->4, vào 4 | [1,2,4] | {1,2,4} | {} | [] |
| 4 hết cạnh, thoát 4 | [1,2] | {1,2} | {4} | [4] |
| 2 hết cạnh, thoát 2 | [1] | {1} | {2,4} | [4,2] |
| Xét 1->3, vào 3 | [1,3] | {1,3} | {2,4} | [4,2] |
| Xét 3->4, gặp đen | [1,3] | {1,3} | {2,4} | [4,2] |
| 3 hết cạnh, thoát 3 | [1] | {1} | {2,3,4} | [4,2,3] |
| 1 hết cạnh, thoát 1 | [] | {} | {1,2,3,4} | [4,2,3,1] |

Đảo thứ tự hoàn tất thu được `[1,3,2,4]`.

Điểm cần quan sát không phải “4 được thấy trước 3”. Điểm quyết định là khi xét 3->4, lời gọi 4 đã kết thúc và không nằm trên chuỗi tổ tiên hiện tại.

Nếu thay cạnh 3->4 bằng 3->1, khi xử lý 3 ta sẽ gặp 1 xám trong stack `[1,3]`. Đường `1->3` cộng cạnh `3->1` là một chu trình. Lúc đó không có lý do hợp lệ để chuyển cả 1 lẫn 3 sang đen như thể chúng đã duyệt xong bình thường.

## 9. Vì sao thuật toán đúng?

### Bất biến về stack và màu

Xét trạng thái tại đầu mỗi vòng while trước khi phát hiện chu trình:

1. Mỗi khung ứng với một đỉnh xám, và mỗi đỉnh xám có đúng một khung.
2. Các đỉnh trong stack tạo thành một đường của cây DFS. Mỗi khung sau được tạo từ một cạnh đi ra của khung ngay trước.
3. `nextEdge` nằm trong đoạn từ 0 tới số cạnh đi ra của đỉnh. Những cạnh có chỉ số nhỏ hơn nextEdge đã được lấy ra để xử lý; nếu một cạnh vừa tạo lời gọi con còn hoạt động thì khung con nằm phía trên.
4. Một đỉnh đen chỉ được tạo khi không còn cạnh chưa xét và mọi lời gọi con của nó đã hoàn tất.

Khi khởi tạo một gốc, các điều kiện đúng với một khung duy nhất. Khi xuống đỉnh trắng, ta nối thêm một con trên đường hoạt động. Khi gặp đen, không thay đổi đường đó. Khi hết cạnh và pop, ta kết thúc đúng khung trên cùng. Vì vậy các điều kiện được giữ cho tới khi dừng.

### Gặp xám thì chắc chắn có chu trình

Khi khung u ở đỉnh stack xét u->v và v xám, v nằm trong chính stack này. Do đó có một đường cây có hướng từ v tới u. Ghép cạnh u->v vào cuối đường tạo chu trình.

Nếu v=u, đường cây có độ dài 0 và cạnh tự nối tạo chu trình một cạnh. Không cần loại riêng trường hợp đó.

### Có chu trình thì sẽ gặp xám

Giả sử có một chu trình nhưng thuật toán chưa dừng sớm ở chu trình khác. Chọn đỉnh s được bắt đầu DFS sớm nhất trong chu trình đó. Khi s bắt đầu, các đỉnh còn lại trên chu trình đều trắng.

Trước khi lời gọi s hoàn tất, DFS phải xử lý các đỉnh tới được từ s qua các đỉnh chưa thăm. Đi theo các cạnh của chu trình cho thấy mọi đỉnh còn lại của chu trình sẽ được phát hiện và xét cạnh trong thời gian s vẫn đang hoạt động.

Đặc biệt, đỉnh đứng ngay trước s trên chu trình sẽ xét cạnh trở về s khi s còn xám. Thuật toán phát hiện chu trình. Nếu đã dừng sớm trước đó thì kết luận có chu trình cũng đã đúng.

Vòng ngoài thử mọi gốc trắng nên lập luận không phụ thuộc chu trình có tới được từ đỉnh 1 hay không.

### Không có chu trình thì đảo thứ tự hoàn tất là thứ tự tô-pô

Xét bất kỳ cạnh u->v trong một lượt hoàn tất không phát hiện chu trình:

- Nếu v trắng khi xét cạnh, DFS(v) được thực hiện và hoàn tất trước khi DFS(u) hoàn tất.
- Nếu v đen, v đã hoàn tất trước thời điểm xét cạnh, nên cũng hoàn tất trước u.
- v không thể xám vì khi đó thuật toán đã báo chu trình.

Vậy với mọi cạnh u->v, v đứng trước u trong finishOrder. Sau khi đảo, u đứng trước v. Mỗi đỉnh xuất hiện đúng một lần, nên kết quả là một thứ tự tô-pô của toàn bộ đồ thị.

## 10. Chi phí và giới hạn triển khai

Mỗi đỉnh chỉ đi qua hai lần đổi màu. Mỗi cạnh được lấy ra đúng một lần từ danh sách kề của đỉnh nguồn; cạnh tới đen vẫn cần được đọc để biết có thể bỏ qua lời gọi.

Thời gian là:

\[
O(n+m).
\]

Bộ nhớ của danh sách kề là O(n+m). Ngoài danh sách kề, mảng màu, thứ tự hoàn tất và stack khung dùng O(n) bộ nhớ. Tổng bộ nhớ là O(n+m).

Trong dữ liệu có nhiều cạnh song song, m vẫn đếm từng cạnh được nhập. Không tự gộp chúng trong phân tích chi phí.

Bản lặp tránh phụ thuộc vào giới hạn ngăn xếp đệ quy, nhưng không loại bỏ nhu cầu nhớ chuỗi đang xử lý. Với một đường dài n đỉnh, callStack vẫn có thể chứa n khung.

Ràng buộc n, m trong đề cho phép dùng `int` cho số đỉnh, chỉ số cạnh trong từng danh sách và nextEdge. Nếu đổi sang bài có kích thước vượt phạm vi số nguyên này, phải xét lại kiểu dữ liệu và cả khả năng lưu đồ thị trong bộ nhớ.
## 11. Không chuyển nguyên quy tắc “gặp xám là chu trình” sang BFS

BFS cũng có thể dùng ba trạng thái, chẳng hạn chưa phát hiện, đã vào hàng đợi, đã lấy ra xử lý xong. Nhưng các trạng thái đó mô tả một tiến trình khác.

Các đỉnh đang chờ trong queue không tạo thành một đường tổ tiên đang hoạt động. Vì vậy một cạnh tới đỉnh còn trong queue không chứng minh có đường ngược từ đỉnh đó về nguồn cạnh.

Ví dụ đồ thị có hướng:

```text
1 -> 2
1 -> 3
2 -> 3
```

BFS từ 1 có thể đưa cả 2 và 3 vào queue. Khi xử lý 2, đỉnh 3 đã được phát hiện nhưng chưa được lấy ra. Cạnh 2->3 không tạo chu trình; `[1,2,3]` là một thứ tự tô-pô hợp lệ.

Nếu gọi các đỉnh trong queue là xám rồi áp dụng kiểm tra của DFS, ta sẽ báo sai.

Cũng cần phân biệt hai nghĩa của “xong”: BFS có thể đã duyệt hết cạnh đi ra của u trong khi nhiều đỉnh tới được từ u vẫn đang chờ. DFS chỉ thoát lời gọi u sau khi các lời gọi con của u đã trả về. Chỉ dùng cùng một mã màu không khiến hai sự kiện trở thành một.

Muốn phát hiện chu trình có hướng bằng cách xử lý các đỉnh bậc vào bằng 0, có thể dùng thuật toán Kahn. Điều kiện của Kahn là số đỉnh được loại khỏi đồ thị có bằng n hay không, không phải màu của đỉnh đích khi duyệt một cạnh trong queue.

## 12. Đồ thị vô hướng cần xử lý cạnh cha khác

Một cạnh vô hướng giữa 1 và 2 thường được lưu thành hai mục kề:

```text
graph[1] chua 2
graph[2] chua 1
```

DFS đi từ 1 xuống 2 sẽ gặp lại 1 qua chính cạnh đã dùng. Đỉnh 1 vẫn xám, nhưng một cạnh vô hướng đơn lẻ không phải chu trình trong đồ thị đơn vô hướng.

Vì vậy không áp dụng nguyên kiểm tra của bài có hướng cho cách lưu này. Khi phát hiện chu trình vô hướng, cần phân biệt cạnh đã đưa ta xuống đỉnh hiện tại với các cạnh khác.

### Nếu có nhiều cạnh nối cùng hai đỉnh

Cách `if (v == parent[u]) continue;` bỏ mọi cạnh tới đỉnh cha. Nó có thể dùng trong những thuật toán với giả thiết đồ thị đơn, nhưng sẽ làm mất thông tin khi đề cho phép cạnh song song.

Cách rõ ràng hơn là đánh số mỗi **cạnh vô hướng** một id. Hai mục kề biểu diễn cùng cạnh dùng chung id. Khi xuống con qua cạnh id=k, chỉ bỏ mục kề ngược có id=k.

Nếu tồn tại một cạnh thứ hai nối cùng hai đỉnh, nó có id khác và vẫn phải được xét. Theo quy ước chu trình của đa đồ thị vô hướng có cho phép độ dài 2, hai cạnh phân biệt đó tạo một chu trình. Cạnh tự nối tạo chu trình độ dài 1. Nếu đề dùng định nghĩa khác, phải đọc đúng quy ước của đề.

Trong đồ thị **có hướng** của bài chính, các cạnh u->v lặp lại cùng hướng không tự tạo chu trình. Còn cặp u->v và v->u có tạo chu trình, nên tuyệt đối không bỏ v->u chỉ vì u là cha DFS của v.

Ba màu diễn tả trạng thái của phép duyệt. Kết luận rút ra từ một cạnh còn phụ thuộc hướng cạnh, cách lưu cạnh và định nghĩa chu trình của bài toán.

## 13. Khi nào một cờ visited vẫn đủ?

Không phải bài nào cũng cần thay boolean bằng ba màu.

Nếu mục tiêu là tìm tập đỉnh tới được từ s, ta có thể đánh dấu ngay khi phát hiện và chỉ mở rộng mỗi đỉnh một lần. Sau khi phép duyệt kết thúc, visited cho biết đỉnh nào tới được. Ta không cần biết các lời gọi đã kết thúc theo thứ tự nào.

Trong đồ thị vô hướng, có thể lặp từ mỗi đỉnh chưa thăm để tìm các thành phần liên thông bằng cùng nguyên tắc. Cờ toàn cục ngăn một đỉnh được nhận vào hai thành phần.

Khi cần phát hiện chu trình có hướng hoặc lấy thứ tự hoàn tất DFS, boolean “đã phát hiện” phải đi kèm thông tin đang hoạt động. Có hai cách biểu diễn thường gặp:

- Một mảng ba giá trị như color trong bài.
- Hai mảng visited và inStack, trong đó inStack chỉ đúng khi lời gọi DFS của đỉnh còn hoạt động.

Với cách thứ hai, các trạng thái hợp lệ là:

| visited | inStack | Ý nghĩa |
|---|---|---|
| false | false | Chưa bắt đầu |
| true | true | Đang xử lý |
| true | false | Đã hoàn tất, nếu lượt DFS không bị dừng giữa chừng |

Trạng thái visited=false, inStack=true không phù hợp với định nghĩa này. Việc tách hai mảng không làm thay đổi lập luận; quan trọng là đặt và xóa cờ đúng mốc vào, ra.

### Đánh dấu toàn cục và đánh dấu trên đường đang thử

Trong bài tìm mọi đỉnh tới được, visited thường giữ nguyên tới hết lượt duyệt. Trong bài quay lui liệt kê các đường đi đơn, một đỉnh có thể được bỏ đánh dấu khi rời đường hiện tại để còn xuất hiện trong một đường khác.

Ví dụ có hai đường `1->2->4` và `1->3->4`. Nếu lần đầu tới 4 rồi dùng một cờ toàn cục để loại mọi lần tới 4 sau đó, cách liệt kê có thể bỏ mất đường thứ hai.

Không sửa DFS tìm khả năng tới được bằng cách tùy tiện trả mọi đỉnh về trắng; điều đó làm mất bảo đảm mỗi đỉnh chỉ được duyệt một lần. Trước hết phải xác định mục tiêu là tập đỉnh, số đường đi hay các đường đi cụ thể. Liệt kê đường đi có thể cần thời gian rất lớn theo số kết quả, dù phép DFS trên đồ thị với đánh dấu toàn cục có thời gian O(n+m).

## 14. Liên hệ với tính giá trị theo phụ thuộc

Một hàm có nhớ kết quả cũng gặp ba trạng thái tương tự:

| Trạng thái | Ý nghĩa trong tính toán có nhớ |
|---|---|
| Chưa tính | Chưa bắt đầu tính giá trị của trạng thái |
| Đang tính | Đang chờ kết quả từ một số phụ thuộc |
| Đã tính xong | Kết quả đã được xác lập và có thể tái sử dụng |

Ví dụ một bài quy hoạch động trên DAG yêu cầu tính dp[u] từ các đỉnh v mà u phụ thuộc. Trước khi tính các v, đánh dấu u đang tính. Chỉ sau khi đã kết hợp đầy đủ các kết quả cần thiết mới lưu kết quả hoàn chỉnh và đánh dấu u đã tính xong.

Nếu u phụ thuộc v mà v đang tính, ta đã gặp một vòng phụ thuộc. Nếu v đã tính xong, có thể tái sử dụng kết quả đã lưu của v.

Hai lỗi phổ biến là:

- Coi “đã bắt đầu” là “đã có kết quả”, rồi dùng giá trị mặc định hoặc kết quả dở dang.
- Không đánh dấu đang tính, để lời gọi lặp lại theo vòng cho tới khi tràn ngăn xếp.

Phát hiện vòng phụ thuộc chỉ cho biết cách tính đệ quy theo thứ tự phụ thuộc hiện tại không hoàn tất như trên DAG. Nó không tự giải được mọi hệ phụ thuộc có chu trình. Muốn xử lý trường hợp đó cần một mô hình và thuật toán phù hợp với chính bài toán.

Ngoài ra, phải xác định đúng **trạng thái được lưu nhớ**. Nếu kết quả phụ thuộc cả u và số bước còn lại k, một màu chỉ theo u có thể gộp nhầm các bài toán con khác nhau. Mảng màu của DFS trên đỉnh không tự thay thế được trạng thái quy hoạch động đầy đủ.

## 15. Những lỗi thường làm sai kết quả chấm

| Biểu hiện trong mã | Vì sao sai hoặc thiếu | Cách sửa theo mục tiêu bài chính |
|---|---|---|
| Gặp visited[v] thì báo chu trình | Gộp đỉnh đang xử lý với đỉnh đã hoàn tất | Chỉ báo khi v xám trong DFS có hướng chuẩn |
| Chỉ đánh dấu u sau khi duyệt mọi con | Cạnh quay lại u vẫn thấy trắng | Đặt xám ngay khi vào |
| Đặt đen ngay khi push | Không còn biết tổ tiên đang hoạt động | Chỉ đặt đen khi đã hết cạnh và con đã trả về |
| Pop u rồi mới push tất cả con, gọi các đỉnh chờ là xám | Stack chứa các nhánh chờ, không phải đường tổ tiên | Giữ khung u và chỉ xuống một con tại một thời điểm |
| Không nhớ chỉ số cạnh tiếp theo | Có thể lặp lại cạnh hoặc bỏ cạnh khi quay về | Lưu nextEdge trong từng khung |
| Chỉ duyệt từ đỉnh 1 | Bỏ sót vùng không tới được từ 1 | Vòng ngoài thử mọi đỉnh trắng |
| Bỏ cạnh về parent trong đồ thị có hướng | Bỏ mất chu trình hai đỉnh | Xét cạnh đó theo màu như mọi cạnh khác |
| In thứ tự hoàn tất mà không đảo | Thường đặt đích trước nguồn | Đảo finishOrder sau khi xác nhận DAG |
| Vẫn in tô-pô sau khi dừng vì chu trình | Danh sách hoàn tất thiếu hoặc không hợp lệ cho toàn đồ thị | Chỉ in CYCLE và dừng |
| Giữ tham chiếu tới phần tử vector qua push_back rồi dùng lại | Tham chiếu có thể mất hiệu lực khi cấp phát lại | Chép dữ liệu cần thiết, truy cập lại khung đúng lúc |
| Dùng lại mảng màu từ một đồ thị khác | Đỉnh có thể bị coi là đã xử lý dù cạnh đã đổi | Khởi tạo lại dữ liệu cho mỗi bộ dữ liệu độc lập |

Thay đổi thứ tự cạnh trong danh sách kề có thể làm đổi cây DFS, thứ tự hoàn tất và thứ tự tô-pô được in. Với một đồ thị cố định, việc có chu trình hay không không thay đổi theo thứ tự duyệt.

## 16. Tự tạo ca kiểm thử theo từng giả thiết

Các ca sau là những đồ thị độc lập. Ký hiệu trong bảng mô tả tập cạnh; khi nhập cần ghi n, m và từng cạnh trên một dòng theo định dạng đề.

| Ca | Đồ thị | Kết luận cần có | Điều được kiểm tra |
|---|---|---|---|
| Một đỉnh cô lập | n=1, m=0 | DAG, thứ tự [1] | Đỉnh không có cạnh vẫn phải hoàn tất |
| Nhiều đỉnh cô lập | n=4, m=0 | DAG, đủ bốn đỉnh | Vòng ngoài không bỏ sót đỉnh |
| Cạnh tự nối | n=1, cạnh 1->1 | CYCLE | Đỉnh hiện tại cũng xám |
| Chu trình hai đỉnh | n=2, cạnh 1->2, 2->1 | CYCLE | Không bỏ cạnh về cha trong đồ thị có hướng |
| Hai nhánh chung đích | n=4, cạnh 1->2, 1->3, 2->4, 3->4 | DAG | Gặp đen không bị báo chu trình |
| Nhánh đang chờ trong stack sai | n=3, cạnh 1->2, 1->3, 3->2 | DAG | Xám phải là lời gọi hoạt động, không phải mọi đỉnh chờ |
| Cạnh tới gốc đã hoàn tất | n=2, chỉ có 2->1 | DAG | Khi gốc 2 bắt đầu, 1 có thể đã đen |
| Chu trình ngoài vùng từ 1 | n=4, cạnh 1->2, 3->4, 4->3 | CYCLE | Phải duyệt mọi gốc trắng |
| Hai cạnh cùng hướng | n=2, có hai cạnh 1->2 | DAG | Cạnh song song có hướng không tự tạo chu trình |
| Đường dài | n=200000, cạnh i->i+1 với 1 <= i < n | DAG | Độ sâu lớn, stack khung đạt O(n) |
| Đường dài khép vòng | Ca đường dài và thêm n->1 | CYCLE | Bắt cạnh về tổ tiên ở độ sâu lớn |

Một dữ liệu nhỏ giúp nhìn rõ vòng ngoài là:

```text
4 3
1 2
3 4
4 3
```

DFS từ 1 có thể hoàn tất bình thường. Chương trình vẫn phải bắt đầu từ 3 và báo `CYCLE`. Thấy toàn bộ vùng tới được từ 1 đã đen không đồng nghĩa đã xử lý xong toàn đồ thị.

### Đối chiếu một thứ tự tô-pô

Không nên so đáp án của một DAG với duy nhất một chuỗi tham chiếu, trừ khi đề yêu cầu một thứ tự đặc biệt. Có thể kiểm tra bằng hai điều kiện:

1. Danh sách có đúng n phần tử, mỗi số từ 1 tới n xuất hiện đúng một lần.
2. Lập pos[u] là vị trí của u. Với mọi cạnh u->v, phải có pos[u] < pos[v].

Điều kiện thứ nhất ngăn một danh sách thiếu đỉnh hoặc lặp đỉnh được chấp nhận chỉ vì các cạnh đang xét chưa làm lộ lỗi. Điều kiện thứ hai kiểm tra trực tiếp định nghĩa của thứ tự tô-pô.

### Đối chiếu kết luận có chu trình

Trên các đồ thị nhỏ tự tạo, có thể dùng một cài đặt độc lập của Kahn để đối chiếu:

- Tính bậc vào của mọi đỉnh, có tính từng cạnh song song.
- Đưa các đỉnh bậc vào 0 vào queue.
- Mỗi lần lấy u ra, giảm bậc vào đích của từng cạnh đi ra; thêm đỉnh mới có bậc vào 0.
- Nếu xử lý đủ n đỉnh thì đồ thị là DAG; nếu ít hơn n thì có chu trình có hướng.

So sánh kết luận DAG/CYCLE, không yêu cầu hai thuật toán in cùng thứ tự. Một thứ tự tô-pô khác vẫn đúng nếu vượt qua hai điều kiện kiểm tra ở trên.

Đây là hướng tự kiểm thử khi cài lời giải. Các đoạn mã trong bài được trình bày để học và phân tích, không kèm khẳng định đã chạy hay đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Đỉnh đã thăm có chắc đã có kết quả hoàn chỉnh không?

Không. Nếu “đã thăm” được đặt lúc phát hiện, đỉnh có thể còn đang xử lý. Muốn tái sử dụng một kết quả phụ thuộc đầy đủ, cần mốc hoàn tất phù hợp với thuật toán.

### Câu 2. Vì sao cạnh u->v tới màu xám tạo chu trình trong DFS có hướng?

Vì các đỉnh xám chính là đường lời gọi đang hoạt động. Khi đang xét cạnh từ u, v xám là tổ tiên của u hoặc chính u. Đường v tới u trong cây DFS cùng cạnh u->v tạo chu trình.

### Câu 3. Vì sao cùng kết luận đó không dùng cho queue của BFS?

Các đỉnh đang trong queue có thể thuộc những nhánh khác nhau. Cạnh từ một đỉnh tới đỉnh đang chờ không bảo đảm có đường ngược để khép chu trình.

### Câu 4. Có phải gặp đỉnh đen nghĩa là toàn đồ thị không có chu trình?

Không. Nó chỉ nói lời gọi của đỉnh đó đã hoàn tất. Thuật toán còn phải xét các cạnh và gốc khác. Kết luận toàn đồ thị là DAG chỉ có sau một lượt duyệt đầy đủ không tìm thấy cạnh tới xám.

### Câu 5. Sau khi báo chu trình, còn đỉnh xám có phải lỗi không?

Không nếu chủ động dừng toàn bộ và không dùng tiếp trạng thái như một lượt DFS hoàn tất. Đó là những lời gọi chưa kết thúc tại lúc tìm thấy bằng chứng chu trình.

### Câu 6. Tại sao không thể chỉ dùng stack<int> rồi pop mỗi đỉnh một lần để lấy đúng thời điểm ra?

Một giá trị đỉnh đơn lẻ không tự ghi đỉnh đó đang ở giai đoạn vào hay ra và sẽ tiếp tục cạnh nào. Có thể thiết kế các dạng stack sự kiện hoặc khung khác, nhưng phải lưu đủ thông tin để duy trì đúng lời gọi hoạt động. Cách dùng Frame trong bài là một lựa chọn trực tiếp.

### Câu 7. Nếu đồ thị không có cạnh, finishOrder có chứa mọi đỉnh không?

Có. Vòng ngoài bắt đầu từng đỉnh trắng; đỉnh không có cạnh chuyển ngay từ xám sang đen và được thêm vào finishOrder. Đảo danh sách vẫn cho một thứ tự tô-pô hợp lệ.

### Câu 8. Đổi thứ tự hàng xóm có làm thay đổi đáp án không?

Nó có thể thay đổi thứ tự tô-pô cụ thể và các cạnh cây DFS. Nó không thay đổi việc đồ thị có chu trình hay không. Do đó nên kiểm tra tính hợp lệ của thứ tự thay vì chỉ so khớp một chuỗi bất kỳ.

Khi đọc hoặc viết một phép duyệt, hãy gắn mỗi cờ với mốc sự kiện rõ ràng: phát hiện đỉnh, bắt đầu lời gọi, hay hoàn tất lời gọi. Với DFS ba màu, xám là lời gọi còn hoạt động và đen là lời gọi đã kết thúc. Giữ đúng hai nghĩa này từ lập luận tới mã lặp là điều giúp phát hiện chu trình và lấy thứ tự hoàn tất một cách nhất quán.