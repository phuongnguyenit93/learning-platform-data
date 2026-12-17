# Phân tích trò chơi trên đồ thị và các trạng thái có chu trình

## 1. Mục tiêu và kiến thức cần có

Trong lập trình thi đấu, nhiều trò chơi có thể mô tả bằng một đồ thị trạng thái: đỉnh là tình huống hiện tại, cạnh là một nước đi hợp lệ. Nếu đồ thị có chu trình, trò chơi có thể không kết thúc; vì vậy chỉ phân loại thắng và thua là chưa đủ.

Sau bài này, bạn có thể:

- Phân biệt trạng thái thắng, thua và hòa theo người sắp đi.
- Dùng phân tích ngược với hàng đợi để xử lý cả đồ thị có chu trình.
- Khôi phục một nước đi bảo đảm thắng hoặc tránh thua.
- Phân tích thời gian, bộ nhớ và tự tạo các ca kiểm thử dễ làm sai lời giải.

Kiến thức nền: đồ thị có hướng, danh sách kề, hàng đợi và ý nghĩa của chiến lược tối ưu. Không cần biết số Grundy để dùng thuật toán trong bài.

## 2. Chốt luật chơi trước khi xây đồ thị

Xét mô hình cụ thể sau:

1. Có một quân cờ nằm tại một đỉnh của đồ thị có hướng hữu hạn.
2. Hai người thay phiên nhau di chuyển quân cờ theo đúng một cạnh đi ra.
3. Cả hai có cùng tập nước đi hợp lệ tại cùng một đỉnh và biết toàn bộ trạng thái.
4. Người đến lượt nhưng không có nước đi bị thua.
5. Nếu ván chơi kéo dài vô hạn thì kết quả là hòa.
6. Mỗi người ưu tiên thắng hơn hòa, và hòa hơn thua.

Đây là mô hình được dùng xuyên suốt bài. Nếu đề quy định luật khác, phải điều chỉnh mô hình trước khi áp dụng thuật toán.

Gọi `next(v)` là danh sách các đỉnh có thể đi tới từ `v`. Mỗi nhãn sau đây được hiểu **từ góc nhìn của người sắp đi tại đỉnh đó**:

| Nhãn | Ý nghĩa chiến lược |
|---|---|
| `WIN` | Có chiến lược buộc đối phương thua sau hữu hạn nước đi, bất kể họ chống trả thế nào. |
| `LOSE` | Đối phương có chiến lược buộc người sắp đi thua sau hữu hạn nước đi. |
| `DRAW` | Không bên nào buộc được chiến thắng, nhưng mỗi bên có thể tránh thua. |

Đi từ `v` tới `u` cũng chuyển lượt cho đối phương. Vì vậy, đưa đối phương vào một đỉnh `LOSE` là nước đi thắng của mình, không phải nước đi thua.

### Khi nào đỉnh phải chứa cả lượt chơi?

Trong mô hình trên, luật di chuyển giống nhau cho hai người nên một đỉnh đã đủ để mô tả tình thế tương đối với người sắp đi. Nếu người A và B có quyền di chuyển khác nhau, trạng thái thường phải là `(v, turn)`.

Ví dụ, nếu A được đi theo cạnh đỏ còn B theo cạnh xanh, hai trạng thái `(v, A)` và `(v, B)` có thể có kết quả khác nhau. Cạnh phải chuyển từ `(v, A)` sang `(u, B)` hoặc ngược lại.

## 3. Vì sao cách làm trên DAG không đủ?

Trên đồ thị không có chu trình, có thể tính ngược theo thứ tự tô-pô:

- Không có nước đi: thua.
- Có ít nhất một nước đi sang trạng thái thua: thắng.
- Mọi nước đi đều sang trạng thái thắng: thua.

Nhưng xét đồ thị chỉ có hai cạnh:

```text
A → B
↑   ↓
└───┘
```

Không có đỉnh kết thúc và ván chơi luôn lặp lại. Kết quả ở cả A và B là hòa.

Đệ quy `solve(A) → solve(B) → solve(A)` không tạo ra một bài toán con nhỏ hơn. Chỉ thêm mảng `visited` không giải quyết được ý nghĩa chiến lược của chu trình.

### Phát hiện chu trình không đồng nghĩa kết luận hòa

Xét thêm một đỉnh kết thúc T:

```text
A → B → A
A → T
T: không có cạnh đi ra
```

- T là `LOSE`.
- A là `WIN` vì chọn đi thẳng đến T.
- B là `LOSE` vì bắt buộc đi đến A.

A và B cùng nằm trên một chu trình nhưng không hòa. Nếu DFS thấy cạnh quay lại rồi lập tức gán hòa cho các đỉnh đang nằm trên ngăn xếp, kết quả có thể sai.

Thậm chí các quy tắc thắng/thua cục bộ chưa đủ để tự chọn nghiệm trên chu trình: với chu trình A ↔ B không có lối ra, gán A thắng, B thua có vẻ thỏa các quan hệ cục bộ, nhưng không hề có chiến lược kết thúc ván chơi. Ta cần xây kết luận từ các trạng thái đã có chứng cứ kết thúc.

## 4. Hai quy tắc lan truyền có chứng cứ

Bắt đầu từ các đỉnh không có cạnh đi ra, chắc chắn là `LOSE`. Sau đó dùng hai quy tắc:

### Quy tắc 1: có một đích thua thì nguồn thắng

Nếu có cạnh `v → u` và `u` đã được chứng minh là `LOSE`, đặt `v = WIN`.

Chỉ cần một nước đi như vậy. Có thể lưu `winningMove[v] = u` để khôi phục chiến lược.

### Quy tắc 2: mọi đích đều thắng thì nguồn thua

Nếu mọi cạnh đi ra từ `v` đều dẫn tới các đỉnh đã được chứng minh là `WIN`, đặt `v = LOSE`.

Phải biết **tất cả** lựa chọn đều thắng cho đối phương. Có một đích thắng chưa đủ để kết luận nguồn thua.

Ở đây, “đã được chứng minh” rất quan trọng. Các nhãn được suy ra từ đỉnh kết thúc qua một chuỗi hữu hạn bước lan truyền, chứ không phải tự giả định kết quả của một vòng lặp.

## 5. Thuật toán phân tích ngược

### 5.1. Các cấu trúc dữ liệu

Với mỗi đỉnh `v`, lưu:

- `g[v]`: các đích của cạnh đi ra, dùng khi khôi phục nước đi hòa.
- `rev[v]`: các nguồn `p` của cạnh `p → v`.
- `state[v]`: ban đầu là `UNKNOWN`, sau đó là `WIN`, `LOSE` hoặc `DRAW`.
- `remaining[v]`: số cạnh đi ra chưa được loại khỏi khả năng tránh một đích `WIN`.
- `moveTo[v]`: một nước đi thắng hoặc một nước đi giữ hòa, nếu có.

Khởi tạo `remaining[v] = outdegree(v)`. Khi xử lý một đích đã biết là `WIN`, giảm bộ đếm ở các nguồn chưa được phân loại.

Diễn đạt chính xác hơn: trong lúc một đỉnh còn `UNKNOWN`, `remaining[v]` bằng tổng số cạnh đi ra trừ số cạnh dẫn đến đỉnh `WIN` **đã được lấy khỏi hàng đợi để xử lý**. Một đỉnh vừa được đánh dấu thắng nhưng chưa lấy khỏi hàng đợi vẫn chưa làm giảm bộ đếm của các nguồn.

### 5.2. Các bước

```text
Đánh dấu mọi đỉnh có outdegree = 0 là LOSE, đưa vào queue.

Trong khi queue chưa rỗng:
    Lấy u ra.
    Với mỗi cạnh p → u:
        Nếu p đã được phân loại: bỏ qua.

        Nếu u là LOSE:
            p là WIN.
            Lưu nước đi p → u.
            Đưa p vào queue.
        Ngược lại, u là WIN:
            Giảm remaining[p].
            Nếu remaining[p] = 0:
                p là LOSE.
                Đưa p vào queue.

Sau khi queue rỗng:
    Mọi đỉnh còn UNKNOWN là DRAW.
```

Chỉ `WIN` và `LOSE` được đưa vào hàng đợi. Không đưa `DRAW` vào cùng quá trình lan truyền.

### 5.3. Vì sao cần đồ thị đảo?

Khi biết kết quả ở `u`, thông tin đó ảnh hưởng trực tiếp đến các nguồn `p` có cạnh `p → u`. Danh sách `rev[u]` cho phép tìm đúng các nguồn này mà không phải quét lại toàn bộ đồ thị.

Cạnh trong `rev` chỉ dùng để truyền thông tin; nước đi thật vẫn theo cạnh của đồ thị gốc.

## 6. Ví dụ có đủ thắng, thua và hòa

Có 10 đỉnh từ 0 đến 9 với danh sách nước đi sau:

| Đỉnh | Các đích đi tới |
|---|---|
| 0 | Không có |
| 1 | 0 |
| 2 | 1 |
| 3 | 2, 4 |
| 4 | 5 |
| 5 | 4 |
| 6 | 6, 1 |
| 7 | 1, 3 |
| 8 | 9 |
| 9 | 8, 0 |

Một diễn tiến của thuật toán:

1. Khởi tạo 0 là thua.
2. Từ cạnh 1 → 0 và 9 → 0, suy ra 1 và 9 thắng.
3. Đỉnh 2 chỉ đi được đến 1 nên thua. Đỉnh 8 chỉ đi được đến 9 nên thua.
4. Đỉnh 3 có nước đi đến 2 nên thắng, dù nó còn có thể đi đến 4.
5. Đỉnh 7 chỉ đi đến 1 hoặc 3, đều thắng, nên thua.
6. Không suy ra thêm kết quả cho 4, 5, 6. Chúng là hòa.

| Đỉnh | Kết quả | Giải thích hoặc nước đi nên chọn |
|---|---|---|
| 0 | `LOSE` | Không thể đi. |
| 1 | `WIN` | Đi đến 0. |
| 2 | `LOSE` | Buộc đi đến 1. |
| 3 | `WIN` | Đi đến 2. |
| 4 | `DRAW` | Đi đến 5. |
| 5 | `DRAW` | Đi đến 4. |
| 6 | `DRAW` | Chọn cạnh tự lặp 6 → 6; đi đến 1 sẽ trao thế thắng cho đối phương. |
| 7 | `LOSE` | Cả hai lựa chọn đều đưa đối phương vào thế thắng. |
| 8 | `LOSE` | Buộc đi đến 9. |
| 9 | `WIN` | Đi đến 0 để thắng thay vì lặp qua 8. |

Chu trình 4 ↔ 5 tạo hòa, nhưng chu trình 8 ↔ 9 lại được phân loại thắng/thua do lối thoát 9 → 0. Đỉnh 6 cho thấy một trạng thái hòa vẫn có thể có nước đi thua nếu chọn sai.

## 7. Chứng minh tính đúng đắn

### 7.1. Mỗi nhãn thắng/thua được gán đều đúng

Các đỉnh không có nước đi là thua đúng theo luật.

Giả sử các nhãn đã được dùng để suy luận đều đúng:

- Khi gán `WIN` cho `v`, có một cạnh đến `u = LOSE`. Chọn cạnh đó khiến đối phương rơi vào thế thua đã được chứng minh.
- Khi gán `LOSE` cho `v`, mọi nước đi đều đến một đỉnh `WIN`. Dù chọn cạnh nào, đối phương cũng có chiến lược thắng.

Mỗi lần gán nhãn chỉ dựa trên các nhãn có trước. Do đó quy nạp theo thứ tự gán nhãn chứng minh tất cả kết luận thắng/thua đều đúng.

Đặc biệt, các chiến lược này thực sự kết thúc. Có thể xem thứ tự gán nhãn là một hạng: từ `WIN`, nước đi thắng đã lưu dẫn đến `LOSE` được gán trước; từ `LOSE` không kết thúc, mọi đích `WIN` cũng được gán trước. Khi người có thế thắng dùng đúng chiến lược, hạng giảm qua mỗi nước đi cho đến một đỉnh kết thúc. Không có việc tuyên bố thắng chỉ bằng cách đi vòng mãi.

### 7.2. Mọi đỉnh chưa được gán đều hòa

Gọi U là tập đỉnh còn `UNKNOWN` khi hàng đợi rỗng.

Với mỗi `v` thuộc U:

- Không có cạnh đến `LOSE`, nếu có thì v đã được gán `WIN`.
- Có ít nhất một cạnh đến một đỉnh trong U, có thể là chính v nếu có cạnh tự lặp. Nếu mọi đích đều là `WIN`, bộ đếm đã về 0 và v đã được gán `LOSE`. Đỉnh không có cạnh cũng đã được xử lý ngay từ đầu.

Vì vậy, từ một đỉnh trong U, người đến lượt luôn có thể chọn một cạnh tiếp tục nằm trong U. Nếu cả hai làm vậy, không ai tới đỉnh kết thúc và ván chơi hòa. Vì đồ thị hữu hạn, đường đi vô hạn này sẽ lặp lại trạng thái.

Nếu một người rời U, họ chỉ có thể đi đến một đỉnh `WIN`, qua đó trao chiến lược thắng cho đối phương. Người muốn tránh thua có thể ở lại U trên lượt của mình và tận dụng chiến lược thắng nếu đối phương tự rời U. Cả hai đều có cách tránh thua, nên không ai buộc được chiến thắng. Các đỉnh trong U chính là `DRAW`.

### 7.3. Khôi phục chiến lược

- Ở `WIN`: đi theo cạnh đến `LOSE` đã lưu khi lan truyền.
- Ở `DRAW`: chọn một cạnh đến `DRAW`.
- Ở `LOSE`: không có nước đi cứu được kết quả nếu đối phương chơi tối ưu.

Một cạnh `DRAW → WIN` là nước đi bất lợi, không phải cạnh giữ hòa. Chỉ tránh cạnh đến `LOSE` cũng không phải tiêu chuẩn chọn nước đi hòa, vì từ `DRAW` vốn không có cạnh như vậy.

## 8. Độ phức tạp và đối chiếu ràng buộc

Gọi n là số trạng thái và m là số cạnh chuyển trạng thái:

- Mỗi đỉnh được phân loại và đưa vào hàng đợi nhiều nhất một lần.
- Khi xử lý hàng đợi, mỗi cạnh trong đồ thị đảo được xét nhiều nhất một lần.
- Quét lại các cạnh để tìm nước đi hòa tốn thêm tối đa O(m).

Tổng thời gian là **O(n + m)**, bộ nhớ là **O(n + m)**.

Lưu cả `g` và `rev` nghĩa là lưu hai bản danh sách cạnh, nhưng vẫn có cùng bậc bộ nhớ. Nếu đề chỉ hỏi nhãn kết quả, có thể bỏ `g` và không khôi phục nước đi hòa.

Trong đề có n ≤ 200 000, m ≤ 500 000, thuật toán tuyến tính là một hướng phù hợp để tiếp tục kiểm tra ngân sách thời gian và bộ nhớ cụ thể. Không dùng DFS đệ quy sâu n tầng giúp tránh lỗi tràn ngăn xếp trên một đường đi dài. Khi mở rộng trạng thái thành tích nhiều thành phần, phải tính lại n và m của **đồ thị trạng thái**, không chỉ nhìn số đỉnh của đồ thị đầu vào.

## 9. Cài đặt C++17 hoàn chỉnh

### Bài toán minh họa và định dạng

Cho đồ thị có hướng, cho phép cạnh tự lặp và cạnh trùng. Áp dụng đúng luật ở mục 2. Hãy phân loại mọi đỉnh và in một nước đi phù hợp ở trạng thái thắng hoặc hòa.

Đầu vào:

- Dòng đầu: n, m với 1 ≤ n ≤ 200 000 và 0 ≤ m ≤ 500 000.
- m dòng tiếp theo: hai số u, v trong [0, n − 1], biểu diễn cạnh u → v.

Đầu ra gồm n dòng theo thứ tự đỉnh tăng dần:

- `v LOSE` nếu đỉnh v thua.
- `v WIN u` với cạnh v → u bảo đảm thắng.
- `v DRAW u` với cạnh v → u giữ được thế hòa.

Nếu có nhiều nước đi phù hợp, in một nước bất kỳ. Không yêu cầu tối thiểu hóa số lượt thắng.

```cpp
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

enum Outcome {
    UNKNOWN = 0,
    WIN = 1,
    LOSE = 2,
    DRAW = 3
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    vector<vector<int>> g(n), rev(n);
    vector<int> remaining(n, 0);

    for (int i = 0; i < m; ++i) {
        int u, v;
        cin >> u >> v;
        g[u].push_back(v);
        rev[v].push_back(u);
        ++remaining[u];
    }

    vector<Outcome> state(n, UNKNOWN);
    vector<int> moveTo(n, -1);
    queue<int> q;

    for (int v = 0; v < n; ++v) {
        if (remaining[v] == 0) {
            state[v] = LOSE;
            q.push(v);
        }
    }

    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int p : rev[u]) {
            if (state[p] != UNKNOWN) {
                continue;
            }

            if (state[u] == LOSE) {
                state[p] = WIN;
                moveTo[p] = u;
                q.push(p);
            } else { // u is WIN; DRAW is never put in q.
                --remaining[p];
                if (remaining[p] == 0) {
                    state[p] = LOSE;
                    q.push(p);
                }
            }
        }
    }

    // First classify all unresolved vertices, then find DRAW edges.
    for (int v = 0; v < n; ++v) {
        if (state[v] == UNKNOWN) {
            state[v] = DRAW;
        }
    }

    for (int v = 0; v < n; ++v) {
        if (state[v] != DRAW) {
            continue;
        }
        for (int u : g[v]) {
            if (state[u] == DRAW) {
                moveTo[v] = u;
                break;
            }
        }
    }

    for (int v = 0; v < n; ++v) {
        cout << v << ' ';
        if (state[v] == LOSE) {
            cout << "LOSE\n";
        } else if (state[v] == WIN) {
            cout << "WIN " << moveTo[v] << '\n';
        } else {
            cout << "DRAW " << moveTo[v] << '\n';
        }
    }
}
```

Với các giới hạn trên, `int` đủ cho đỉnh, chỉ số cạnh và bộ đếm. Cạnh trùng được tính đúng vì mỗi bản sao vừa tăng bậc ra một lần, vừa xuất hiện một lần trong danh sách đảo. Không được khử trùng ở một cấu trúc mà giữ nguyên số đếm ở cấu trúc còn lại.

### Đầu vào cho ví dụ mục 6

```text
10 13
1 0
2 1
3 2
3 4
4 5
5 4
6 6
6 1
7 1
7 3
8 9
9 8
9 0
```

Đầu ra của chương trình:

```text
0 LOSE
1 WIN 0
2 LOSE
3 WIN 2
4 DRAW 5
5 DRAW 4
6 DRAW 6
7 LOSE
8 LOSE
9 WIN 0
```

## 10. Tự kiểm thử và đọc lỗi từ hệ thống chấm

Đừng chỉ kiểm tra đồ thị có đường đi đến đỉnh kết thúc. Các ca không có đỉnh kết thúc mới bộc lộ nhiều lỗi xử lý chu trình.

| Ca độc lập | Đồ thị | Kết quả cần có |
|---|---|---|
| Một đỉnh cô lập | Đỉnh 0, không cạnh | 0 thua. |
| Một nước đi | 0 → 1; 1 kết thúc | 0 thắng, 1 thua. |
| Đường đi dài 2 cạnh | 0 → 1 → 2; 2 kết thúc | 0 thua, 1 thắng, 2 thua. |
| Cạnh tự lặp | 0 → 0 | 0 hòa. |
| Chu trình kín | 0 → 1 → 0 | Cả hai hòa. |
| Chu trình có lối thoát | 0 → 1, 1 → 0, 0 → 2; 2 kết thúc | 0 thắng, 1 và 2 thua. |
| Hai lựa chọn khác nhau | 0 → 1, 0 → 2, 1 → 2; 2 kết thúc | 0 thắng nhờ đi đến 2. |
| Cạnh trùng | Hai cạnh 0 → 1; 1 kết thúc | 0 vẫn thắng. |
| Kiểm tra bộ đếm cạnh trùng | Hai cạnh 0 → 1 và một cạnh 1 → 2; 2 kết thúc | 0 thua sau khi xử lý đủ hai bản sao cạnh đến 1. |
| Nhiều thành phần | Một đỉnh kết thúc tách rời một chu trình kín | Thành phần kết thúc không làm chu trình kín hết hòa. |

Khi nhận kết quả chấm:

- **Wrong Answer:** kiểm tra có đảo nhầm góc nhìn người sắp đi không; có giảm `remaining` khi gặp đích thua thay vì đích thắng không; có dùng “tồn tại” thay cho “mọi” ở quy tắc thua không.
- **Time Limit Exceeded:** kiểm tra có quét toàn bộ cạnh sau mỗi lần đổi nhãn không. Đồ thị đảo giúp tránh cách làm gần O(nm).
- **Runtime Error:** kiểm tra chỉ số 0-based/1-based, truy cập ngoài mảng hoặc DFS đệ quy quá sâu.
- **Memory Limit Exceeded:** tính lại số trạng thái sau khi thêm lượt chơi, vị trí nhiều quân hoặc tài nguyên còn lại; xem có lưu đồ thị nhiều bản không cần thiết không.

Một bộ kiểm tra nước đi đầu ra cũng hữu ích: mọi nước đi phải là cạnh thật; `WIN` phải chọn đích `LOSE`, còn `DRAW` phải chọn đích `DRAW`. Đây là kiểm tra tính nhất quán và khôi phục chiến lược, không tự nó thay thế chứng minh hoặc xác minh toàn bộ nhãn kết quả.

## 11. Những ranh giới không được áp dụng máy móc

### 11.1. SCC không tự quyết định kết quả

Thành phần liên thông mạnh giúp tìm vùng có thể đi vòng. Nhưng một SCC có lối thoát chiến lược có thể chứa cả trạng thái thắng lẫn thua, như cặp 8 và 9 trong ví dụ. Không thể gán hòa cho mọi SCC có chu trình.

Thuật toán phân tích ngược xử lý trực tiếp đồ thị có chu trình; không bắt buộc nén SCC trước.

### 11.2. Không dùng mex và XOR một cách tự động

Công thức Grundy thông thường dựa trên trò chơi kết thúc và các giá trị trạng thái con đã xác định. Với cạnh tự lặp, phương trình `g(v) = mex({g(v)})` không có nghiệm nguyên không âm. Với chu trình phức tạp, việc tìm được vài giá trị thỏa quan hệ mex cục bộ cũng không chứng minh được trò chơi phù hợp với định lý Sprague–Grundy thông thường.

Không lấy nhãn `WIN/LOSE/DRAW` rồi XOR để giải tổng nhiều trò chơi. Trò chơi có vòng lặp cần các điều kiện hoặc lý thuyết mở rộng riêng; bài này chỉ giải một quân cờ trên đồ thị với luật hòa đã nêu.

### 11.3. Luật phụ có thể làm thay đổi trạng thái và đáp án

- Nếu tối đa K lượt rồi xử lý kết quả theo luật riêng, thường phải thêm số lượt còn lại và xác định rõ kết quả ở mốc 0.
- Nếu không được thăm lại đỉnh cũ, danh sách đỉnh đã thăm ảnh hưởng nước đi và có thể cần nằm trong trạng thái.
- Nếu người không có nước đi thắng thay vì thua, nhãn khởi tạo ở đỉnh kết thúc phải đổi; không tái sử dụng nguyên chương trình trên.
- Nếu đi vào đỉnh đích làm ván chơi kết thúc ngay với người thắng được quy định riêng, phải mô hình hóa kết quả đó, không coi đây chỉ là một đỉnh thông thường.
- Nếu chuyển trạng thái có yếu tố ngẫu nhiên, bài toán không còn được giải bằng đúng hai quy tắc tồn tại/mọi nước đi ở đây.

Chỉ coi một tình huống là cùng trạng thái khi các nước đi hợp lệ và điều kiện kết thúc trong tương lai đều giống nhau.

## 12. Bài tập tự làm

### Bài 1: Không có đỉnh kết thúc

Cho 5 đỉnh 0 đến 4 với các cạnh: 0 → 1, 1 → 2, 2 → 1, 3 → 0, 4 → 4. Phân loại mọi đỉnh và giải thích vì sao không cần chạy DFS để tìm riêng từng chu trình.

### Bài 2: Thêm một lối thoát

Cho các cạnh: 0 → 1, 1 → 2, 2 → 0, 1 → 3; đỉnh 3 không có cạnh đi ra. Hãy phân loại cả bốn đỉnh và chỉ ra một nước đi thắng ở mỗi đỉnh thắng.

### Bài 3: Chu trình chỉ là một lựa chọn

Cho các cạnh: 0 → 0, 0 → 1, 1 → 2; đỉnh 2 kết thúc. Nếu bắt đầu ở 0, đi đến 1 có giữ được hòa không? Thuật toán để lại bộ đếm nào khiến 0 chưa thể bị kết luận thua?

### Phần tự đối chiếu

**Bài 1:** cả năm đỉnh hòa. Mỗi đỉnh có ít nhất một cạnh đi ra nên hàng đợi ban đầu rỗng. Không ai có thể làm ván chơi kết thúc theo luật; mọi trạng thái còn lại được gán `DRAW`.

**Bài 2:** 3 thua; 1 thắng nhờ đi đến 3; 0 thua vì chỉ đi đến 1; 2 thắng nhờ đi đến 0. Chu trình độ dài lẻ không ngăn việc phân loại hết đồ thị khi có lối thoát phù hợp.

**Bài 3:** 2 thua, 1 thắng, 0 hòa. Đi từ 0 đến 1 là trao thế thắng cho đối phương, không giữ hòa. Sau khi xử lý đỉnh 1 thắng, `remaining[0]` giảm từ 2 xuống 1; cạnh tự lặp vẫn chưa bị loại, nên 0 không trở thành thua. Nước đi giữ hòa là 0 → 0.

## 13. Ghi nhớ khi thi

Chốt luật kết thúc và luật hòa trước. Khởi tạo từ đỉnh kết thúc, truyền ngược bằng cạnh đảo: **có đích thua thì thắng; mọi đích thắng thì thua; phần chưa xác định sau khi lan truyền dừng mới là hòa**. Chu trình là dấu hiệu cần thận trọng, không phải đáp án tự động.
