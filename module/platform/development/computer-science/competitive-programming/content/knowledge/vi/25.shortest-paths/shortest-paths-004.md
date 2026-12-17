# Áp dụng Floyd-Warshall cho mọi cặp đỉnh trên đồ thị phù hợp

Floyd–Warshall tính khoảng cách ngắn nhất giữa mọi cặp đỉnh bằng một ma trận và ba vòng lặp. Cách cài ngắn, nhưng tính đúng phụ thuộc vào ý nghĩa của từng vòng, còn tính khả thi phụ thuộc mạnh vào số đỉnh.

Thuật toán có thời gian O(n^3), bộ nhớ O(n^2). Nó thường đáng cân nhắc khi n ở mức vài trăm và cần nhiều truy vấn giữa các cặp đỉnh khác nhau. Nếu n rất lớn nhưng chỉ hỏi từ một nguồn, một thuật toán một nguồn thường phù hợp hơn.

Floyd–Warshall cho phép cạnh âm. Tuy nhiên, nếu có chu trình âm liên quan một cặp nguồn–đích, cặp đó không có khoảng cách nhỏ nhất hữu hạn theo mô hình hành trình cho phép lặp. Không được coi mọi số trong ma trận sau ba vòng là đáp án hữu hạn trong trường hợp đó.

Bài học bắt đầu với trường hợp không có chu trình âm, xây dựng đầy đủ khoảng cách và thông tin truy vết, rồi giải thích cách nhận biết và diễn giải ảnh hưởng của chu trình âm. Trọng tâm là nối được công thức quy hoạch động với các điều kiện cài đặt cụ thể: đường chéo, cạnh song song, giá trị INF, thứ tự vòng và cập nhật nghiêm ngặt.

## 1. Khi nào đồ thị phù hợp với Floyd–Warshall?

Trước khi chọn, kiểm tra cả thời gian, bộ nhớ và mẫu truy vấn.

| Yếu tố | Thuận lợi cho Floyd–Warshall | Cần cân nhắc phương án khác |
|---|---|---|
| Số đỉnh | Vài trăm, n^3 trong giới hạn | Hàng chục nghìn trở lên |
| Truy vấn | Nhiều cặp với nhiều nguồn, nhiều đích | Chỉ một hoặc vài nguồn |
| Mật độ cạnh | Đồ thị dày, ma trận tự nhiên | Đồ thị rất thưa với ít nguồn cần tính |
| Trọng số | Có thể có cạnh âm nhưng cần xử lý chu trình âm đúng nghĩa | Không âm, đồ thị lớn có thể dùng Dijkstra |
| Đầu ra | Nhiều câu hỏi khoảng cách O(1) sau tiền xử lý | In nhiều đường dài vẫn phải tính chi phí đầu ra |

Cụm “vài trăm” là định hướng, không phải một giới hạn chạy được trên mọi hệ thống. Cần đối chiếu n^3 với thời gian, ngôn ngữ, cách cài và bộ nhớ mà đề cho.

Một vài con số để ước lượng:

| n | n^3 | Dữ liệu của một ma trận long long n*n |
|---:|---:|---:|
| 300 | 27 triệu | 720000 byte |
| 450 | 91,125 triệu | 1620000 byte |
| 1000 | 1 tỷ | 8 MB theo đơn vị thập phân |
| 10000 | 1 nghìn tỷ | 800 MB theo đơn vị thập phân |

Các con số bộ nhớ trên chưa gồm ma trận truy vết, cấu trúc vector và phần còn lại của chương trình. Với ma trận next lưu int 32 bit, cần thêm khoảng 4n^2 byte trên môi trường có kiểu này rộng 4 byte.

Nếu mọi cạnh không âm và chỉ có K nguồn khác nhau trong truy vấn, có thể so O(n^3) với K lần Dijkstra. Nếu đồ thị là DAG, có thể tận dụng thứ tự tô-pô cho một nguồn. Không cần tính mọi cặp chỉ vì câu hỏi có nhắc đến đường đi ngắn nhất.

## 2. Mô hình và các loại kết quả

Cho đồ thị có hướng G gồm n đỉnh. Mỗi cạnh u->v có trọng số w. Chi phí một hành trình là tổng trọng số các cạnh đã đi. Cho phép lặp đỉnh và cạnh; khi không có chu trình âm, có thể chọn một đường tối ưu đơn bằng cách bỏ các chu trình không giúp giảm tổng.

Đối với một cặp i,j, có ba tình huống về mặt toán học:

1. Không có đường từ i tới j.
2. Có giá trị nhỏ nhất hữu hạn.
3. Có thể làm chi phí giảm không giới hạn bằng chu trình âm trên một hành trình từ i tới j.

Phần cài đặt hoàn chỉnh trong bài có bảo đảm **không có chu trình âm**, nên chỉ cần hai tình huống đầu. Cạnh âm riêng lẻ vẫn được phép.

Đồ thị vô hướng có thể lưu bằng hai hướng có cùng trọng số. Tuy nhiên một cạnh vô hướng âm có thể đi qua rồi quay lại, tạo hành trình khép kín âm. Vì vậy không tự chuyển một bài vô hướng có cạnh âm sang hai hướng rồi vẫn giữ giả thiết không có chu trình âm.

### Đường từ một đỉnh tới chính nó

Đường rỗng từ i tới i có chi phí 0. Nếu không có chu trình âm, khoảng cách d[i][i]=0, kể cả i là đỉnh cô lập.

Một cạnh tự nối trọng số dương không làm khoảng cách này tăng. Một cạnh tự nối trọng số âm lại là chu trình âm, cần được giữ để phát hiện nếu bài cho phép trường hợp đó.

## 3. Trạng thái quy hoạch động theo đỉnh trung gian

Đánh số đỉnh từ 1 tới n. Gọi:

\[
D^{(k)}[i][j]
\]

là chi phí nhỏ nhất từ i tới j khi các **đỉnh trung gian** chỉ được lấy trong tập {1,2,...,k}. Đỉnh đầu i và đỉnh cuối j không bị bắt buộc nằm trong tập này.

Đỉnh trung gian là các đỉnh nằm giữa hai đầu trên đường. Ví dụ đường `5->2->7` có đỉnh trung gian 2, đầu 5 và cuối 7.

### Cơ sở k=0

Không được dùng đỉnh trung gian, nên lựa chọn chỉ gồm:

- Đường rỗng nếu i=j, chi phí 0.
- Một cạnh trực tiếp i->j, chọn cạnh nhẹ nhất nếu có nhiều cạnh.
- Không có đường phù hợp, biểu diễn bằng INF.

### Chuyển từ k-1 sang k

Một đường tối ưu hợp lệ ở bước k có thể:

- Không dùng k làm đỉnh trung gian: giữ D^(k-1)[i][j].
- Có dùng k: tách thành đoạn i tới k và đoạn k tới j, với các đỉnh trung gian còn lại trong {1,...,k-1}.

Khi không có chu trình âm, có thể chọn đường tối ưu không lặp đỉnh, nên chỉ cần xét k xuất hiện một lần trong cách tách này.

Công thức:

\[
D^{(k)}[i][j]
=\min\left(
D^{(k-1)}[i][j],
D^{(k-1)}[i][k]+D^{(k-1)}[k][j]
\right).
\]

Chỉ xét tổng thứ hai nếu cả hai đoạn đều tồn tại.

Sau bước k=n, mọi đỉnh đều được phép làm trung gian. Ma trận là khoảng cách ngắn nhất của mọi cặp trong trường hợp không có chu trình âm.

## 4. Vì sao có thể cập nhật ngay trên một ma trận?

Không cần giữ n+1 lớp D. Dùng một ma trận dist và cập nhật tại chỗ với vòng k bên ngoài:

```cpp
for (int k = 1; k <= n; ++k) {
    for (int i = 1; i <= n; ++i) {
        for (int j = 1; j <= n; ++j) {
            // Thu ghep i -> k va k -> j.
        }
    }
}
```

Trong trường hợp không có chu trình âm, dist[k][k]=0. Ở pha k:

- Cập nhật dist[i][k] qua k chỉ thử dist[i][k]+0, không làm giảm.
- Cập nhật dist[k][j] qua k chỉ thử 0+dist[k][j], không làm giảm.

Vì vậy hàng k và cột k dùng cho phép ghép không bị thay thành một giá trị “từ tương lai” làm sai công thức. Các ô còn lại nhận đúng lựa chọn giữ đường cũ hoặc ghép qua k.

### Hai vòng trong có thể đổi, vòng k không đổi tùy tiện

Với cách cập nhật chuẩn này, i và j có thể đổi chỗ vì cùng xét mọi cặp cho một tập trung gian đã xác định. Nhưng đưa k vào trong cùng làm mất bất biến theo tập {1,...,k}.

Phản ví dụ cho thứ tự i,j,k, mỗi vòng chạy tăng từ 1 tới n:

```text
1 -> 3, trong so 1
3 -> 4, trong so 1
4 -> 2, trong so 1
```

Khoảng cách đúng 1 tới 2 là 3. Khi đang xét cặp (1,2) sớm, dist[3][2] chưa được cải thiện qua 4 và dist[1][4] cũng chưa được cải thiện qua 3. Cặp (1,2) có thể giữ INF.

Sau đó các ô cần thiết mới được cập nhật, nhưng một lượt i,j,k không quay lại cặp (1,2). Ba vòng lặp đủ số lần chưa có nghĩa đã thực hiện đúng quy hoạch động.

## 5. Khởi tạo ma trận chính xác

Quy trình dùng cho đồ thị có hướng:

```text
mọi dist[i][j] = INF
mọi next[i][j] = -1

với mỗi i:
    dist[i][i] = 0
    next[i][i] = i

với mỗi cạnh u->v trọng số w:
    nếu w < dist[u][v]:
        dist[u][v] = w
        next[u][v] = v
```

### Vì sao phải lấy min với cạnh song song?

Nếu có cạnh 1->2 trọng số 3 rồi một cạnh khác trọng số 10, câu lệnh gán trực tiếp sẽ làm mất lựa chọn tốt hơn và giữ 10. Đổi thứ tự đầu vào lại đổi đáp án, dù đồ thị không đổi về tập cạnh.

Dùng `if (w < dist[u][v])` hoặc min giữ cạnh nhẹ nhất. Với truy vết theo đỉnh, cả hai cạnh cùng đi tới v; nếu đề yêu cầu id cạnh cụ thể, cần lưu thêm thông tin cạnh được chọn.

### Vì sao phải đặt đường chéo trước rồi cập nhật bằng min?

Giữ d[i][i]=0 bảo đảm đường rỗng. Cạnh tự nối dương không ghi đè nó. Nếu bài mở rộng cho phép chu trình âm, cạnh tự nối âm vẫn có thể giảm đường chéo để phát hiện.

Không đặt lại mọi d[i][i]=0 sau khi đọc cạnh nếu muốn giữ thông tin cạnh tự nối âm. Trong bài chính, bảo đảm không có chu trình âm đồng nghĩa đầu vào không có tự nối âm, nhưng quy tắc khởi tạo vẫn nên phản ánh đúng ý nghĩa.

### Đừng dùng 0 để biểu diễn không có cạnh

Cạnh trọng số 0 có thể là cạnh thật. Nếu số 0 vừa có nghĩa miễn phí vừa có nghĩa không nối, ma trận mất thông tin. Dùng INF cho không tồn tại đường và giữ 0 như một trọng số hợp lệ.
## 6. INF và phép cộng phải phù hợp với giới hạn

INF là dấu biểu diễn không có đường, không phải một chi phí thật. Trước khi thử ghép i->k và k->j, cần kiểm tra cả hai đoạn:

```cpp
if (dist[i][k] == INF || dist[k][j] == INF) {
    continue;
}
long long candidate = dist[i][k] + dist[k][j];
```

Nếu bỏ kiểm tra, có thể mắc hai lỗi:

- INF cộng số âm thành một số nhỏ hơn INF, tạo ra đường giả giữa hai đỉnh không nối được.
- INF cộng một giá trị lớn vượt phạm vi kiểu số, làm kết quả không còn phản ánh phép cộng toán học.

### Tính cận trước khi chọn kiểu

Giả sử n<=450, mỗi trọng số có trị tuyệt đối không quá 10^9, và không có chu trình âm. Với mỗi cặp có đường, có thể chọn đường tối ưu đơn dài nhiều nhất n-1 cạnh. Do đó:

\[
|\operatorname{dist}[i][j]|\le(n-1)\cdot10^9
\le449\cdot10^9.
\]

Giá trị này vượt int 32 bit nhưng nằm trong long long. Khi ghép hai khoảng cách hữu hạn trong các pha quy hoạch động, tổng cũng nằm trong phạm vi long long theo giới hạn trên.

Có thể dùng:

```cpp
const long long INF = 4'000'000'000'000'000'000LL;
```

Giá trị này lớn hơn mọi chi phí hữu hạn cần lưu, đồng thời vẫn nằm trong phạm vi số nguyên có dấu 64 bit. Chỉ cộng sau khi đã bỏ trường hợp INF.

Nếu đầu vào có chu trình âm, các giá trị tạm có thể giảm qua nhiều phép ghép; cận đường đơn ở trên không dùng để bảo đảm an toàn cho toàn bộ quá trình nữa. Muốn hỗ trợ trường hợp đó phải phân tích kiểu số hoặc dùng cơ chế chặn có chứng minh riêng. Không tự mở rộng hợp đồng của một mã viết cho trường hợp không có chu trình âm.

## 7. Lưu bước kế tiếp để khôi phục đường đi

Khoảng cách dist[i][j] cho biết chi phí tối ưu, nhưng không cho biết các đỉnh cần đi qua. Lưu thêm:

> nextVertex[i][j] là đỉnh đi tới ngay sau i trên một đường tối ưu đã chọn từ i tới j.

Các trường hợp ban đầu:

- Có cạnh trực tiếp được chọn i->j: nextVertex[i][j]=j.
- i=j: nextVertex[i][i]=i để biểu diễn đường rỗng theo quy ước truy vết.
- Không có đường: nextVertex[i][j]=-1.

Nếu tìm được đường tốt hơn qua k:

```cpp
if (candidate < dist[i][j]) {
    dist[i][j] = candidate;
    nextVertex[i][j] = nextVertex[i][k];
}
```

Bước đầu của đường i->k->j là bước đầu của đoạn i->k, không phải luôn là k. Đoạn i->k có thể chứa nhiều cạnh.

Ví dụ đường tốt hơn là:

```text
1 -> 2 -> 3 -> 4
```

Ở một pha ghép qua k=3 để cập nhật 1 tới 4, nextVertex[1][3]=2. Vì vậy nextVertex[1][4] phải là 2. Gán thẳng 3 có thể yêu cầu một cạnh 1->3 không tồn tại.

### Vì sao dùng dấu nhỏ hơn, không phải nhỏ hơn hoặc bằng?

Nếu cập nhật khi candidate<=dist[i][j], ngay pha k=i ta có thể thử:

```text
dist[i][i] + dist[i][j] = 0 + dist[i][j]
```

Chi phí không đổi, nhưng câu lệnh gán bước kế tiếp có thể đổi nextVertex[i][j] thành nextVertex[i][i]=i. Khi truy vết một đích khác i, con trỏ đứng nguyên ở i và vòng lặp không kết thúc.

Chỉ cập nhật khi có cải thiện nghiêm ngặt giúp tránh việc một đoạn rỗng hoặc một chu trình tổng 0 tùy tiện thay đường đã chọn. Nếu đề chỉ cần một đường tối ưu, không cần xử lý thêm các trường hợp bằng nhau.

### Thao tác truy vết

Nếu dist[source][target]=INF, báo không có đường. Nếu có đường:

```text
path = [source]
u = source
trong khi u != target:
    u = nextVertex[u][target]
    thêm u vào path
```

Ở đây đích target được giữ nguyên. Mỗi bước hỏi “từ vị trí hiện tại, bước tiếp theo trên đường tới target là gì?”.

Nếu source=target, vòng lặp không chạy và path gồm một đỉnh. Không cố lấy nextVertex[source][source] rồi chờ nó dẫn sang đỉnh khác.

Một cạnh có thể âm hoặc bằng 0, nên dist[u][target] không nhất thiết giảm nghiêm ngặt khi chuyển sang đỉnh kế tiếp. Không dùng chứng minh giảm đúng một đơn vị của BFS để giải thích truy vết ở đây. Tính hợp lệ dựa vào các lựa chọn đường của quy hoạch động, giả thiết không có chu trình âm và cách chỉ thay thông tin khi cải thiện nghiêm ngặt.

### Lưu id cạnh khi đề cần

Ma trận bước kế tiếp nhận diện đỉnh, không phân biệt các cạnh song song cùng hai đầu. Nếu đề yêu cầu id cạnh, có thể lưu thêm id của cạnh đầu tiên trên đường đã chọn. Khi ghép qua k, id cạnh đầu lấy theo đoạn i tới k giống như bước kế tiếp.

Không lấy tùy tiện một cạnh nối hai đỉnh liên tiếp rồi cộng trọng số: cạnh được lấy có thể đắt hơn cạnh đã tạo khoảng cách tối ưu.

## 8. Bài toán hoàn chỉnh: khoảng cách và đường đi của mọi cặp

Cho đồ thị có hướng n đỉnh, m cạnh. Trọng số cạnh có thể âm, bằng 0 hoặc dương. **Đề bảo đảm không có chu trình âm trong toàn bộ đồ thị.** Có q truy vấn:

- `D u v`: in khoảng cách nhỏ nhất từ u tới v.
- `P u v`: in một đường đạt khoảng cách nhỏ nhất từ u tới v.

Nếu không có đường, in `NO PATH` cho truy vấn tương ứng. Dùng một chuỗi riêng vì -1 có thể là một khoảng cách hữu hạn hợp lệ khi cho phép cạnh âm.

Ràng buộc:

\[
1\le n\le450,\qquad
0\le m\le200000,\qquad
1\le q\le200000,
\]

\[
-10^9\le w\le10^9.
\]

Cho phép cạnh song song và cạnh tự nối, miễn không vi phạm bảo đảm không có chu trình âm. Tổng số đỉnh cần in trong các truy vấn P có đường không vượt 400000.

### Dữ liệu vào

Dòng đầu chứa n, m, q. Mỗi dòng trong m dòng tiếp theo chứa u, v, w, biểu diễn cạnh có hướng u->v trọng số w. Sau đó là q dòng truy vấn theo định dạng trên. Mọi số hiệu đỉnh thuộc đoạn 1 tới n.

### Dữ liệu ra

Mỗi truy vấn tạo một dòng:

- Với D có đường: in khoảng cách, có thể âm.
- Với P có đường: in số đỉnh k, tiếp theo là k số hiệu đỉnh theo thứ tự từ nguồn tới đích trên cùng dòng.
- Với truy vấn không có đường: in `NO PATH`.

Nếu có nhiều đường tối ưu, được in bất kỳ một đường. Không yêu cầu số cạnh ít nhất trong các đường cùng tổng trọng số, cũng không yêu cầu thứ tự từ điển nhỏ nhất.

### Ví dụ

Dữ liệu vào:

```text
5 6 8
1 2 4
1 3 10
2 3 -2
3 4 3
2 4 8
1 2 6
D 1 4
P 1 4
D 4 1
P 4 1
P 3 3
D 2 3
D 1 3
D 5 5
```

Kết quả:

```text
5
4 1 2 3 4
NO PATH
NO PATH
1 3
-2
2
0
```

Hai cạnh 1->2 có trọng số 4 và 6; chỉ cạnh nhẹ hơn cần giữ trong ma trận ban đầu. Đường 1->2->3->4 có tổng 4-2+3=5, tốt hơn đường qua cạnh 2->4 hoặc cạnh 1->3.

Đỉnh 5 cô lập nhưng khoảng cách từ 5 tới chính nó vẫn là 0. Không tồn tại đường từ 4 về 1 vì các cạnh có hướng.

## 9. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

using ll = long long;
const ll INF = 4'000'000'000'000'000'000LL;

vector<int> restorePath(int source, int target,
                        const vector<vector<int>>& nextVertex) {
    if (nextVertex[source][target] == -1) {
        return {};
    }

    vector<int> path;
    int current = source;
    path.push_back(current);

    while (current != target) {
        current = nextVertex[current][target];
        path.push_back(current);
    }

    return path;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;

    vector<vector<ll>> dist(n + 1, vector<ll>(n + 1, INF));
    vector<vector<int>> nextVertex(n + 1, vector<int>(n + 1, -1));

    for (int vertex = 1; vertex <= n; ++vertex) {
        dist[vertex][vertex] = 0;
        nextVertex[vertex][vertex] = vertex;
    }

    for (int index = 0; index < m; ++index) {
        int u, v;
        ll weight;
        cin >> u >> v >> weight;

        if (weight < dist[u][v]) {
            dist[u][v] = weight;
            nextVertex[u][v] = v;
        }
    }

    for (int k = 1; k <= n; ++k) {
        for (int i = 1; i <= n; ++i) {
            if (dist[i][k] == INF) {
                continue;
            }
            for (int j = 1; j <= n; ++j) {
                if (dist[k][j] == INF) {
                    continue;
                }

                ll candidate = dist[i][k] + dist[k][j];
                if (candidate < dist[i][j]) {
                    dist[i][j] = candidate;
                    nextVertex[i][j] = nextVertex[i][k];
                }
            }
        }
    }

    // De bao dam khong co chu trinh am.
    for (int index = 0; index < q; ++index) {
        char type;
        int source, target;
        cin >> type >> source >> target;

        if (dist[source][target] == INF) {
            cout << "NO PATH\n";
            continue;
        }

        if (type == 'D') {
            cout << dist[source][target] << '\n';
            continue;
        }

        // Theo de, loai con lai la 'P'.
        vector<int> path = restorePath(source, target, nextVertex);
        cout << path.size();
        for (int vertex : path) {
            cout << ' ' << vertex;
        }
        cout << '\n';
    }

    return 0;
}
```

Mã chỉ lưu ma trận khoảng cách và bước kế tiếp; không cần giữ danh sách mọi cạnh sau khi khởi tạo xong, vì bài không yêu cầu in id cạnh. Các cạnh song song đã được rút gọn bằng cách giữ trọng số nhỏ nhất cùng hướng.

Hàm restorePath dựa vào ma trận đã hoàn tất, chỉ số đầu vào hợp lệ và bảo đảm không có chu trình âm. Không gọi hàm này cho một cặp chịu ảnh hưởng chu trình âm rồi chờ nó trả một đường tối ưu, vì đường như vậy không tồn tại.

## 10. Chứng minh và chi phí của lời giải

### Khởi tạo đúng trạng thái cơ sở

Đường chéo chứa chi phí đường rỗng 0. Mỗi cặp khác giữ cạnh trực tiếp nhẹ nhất nếu có, còn không là INF. Vì chưa cho phép đỉnh trung gian, đây chính là D^(0).

NextVertex ban đầu biểu diễn đúng bước đầu của cạnh trực tiếp hoặc quy ước đường rỗng. Cặp không có đường giữ -1.

### Mỗi pha k đúng với tập trung gian được phép

Giả sử trước pha k, dist biểu diễn D^(k-1). Với mỗi cặp i,j, một đường tối ưu không dùng k đã được giữ sẵn. Nếu dùng k, có thể tách tại k thành hai đoạn chỉ dùng các trung gian trước đó.

Thuật toán xét đúng tổng hai đoạn khi chúng tồn tại và lấy giá trị nhỏ hơn. Hàng k, cột k không giảm trong pha khi không có chu trình âm, nên cập nhật tại chỗ không đổi ý nghĩa của hai đoạn được sử dụng. Kết thúc pha, dist biểu diễn D^(k).

Theo quy nạp, sau n pha, mọi đỉnh được phép làm trung gian và dist là khoảng cách mọi cặp. Các cặp INF không có cách ghép thành một đường và đúng là không tới được.

### Thông tin bước kế tiếp đi cùng lựa chọn đường

Khi giữ giá trị cũ, giữ luôn lựa chọn đường cũ. Khi một đường qua k rẻ hơn, đoạn đầu của đường mới là đoạn i tới k, nên sao chép bước đầu từ nextVertex[i][k]. Chỉ thay khi chi phí giảm, không chọn các đoạn rỗng chi phí bằng nhau làm bước đứng yên.

Trong trường hợp không có chu trình âm, thông tin này phục vụ truy vết một đường tối ưu hữu hạn. Các đoạn có chu trình tổng 0 không cần được thêm chỉ để giữ nguyên chi phí. Vòng truy vết bắt đầu ở nguồn, đi theo các bước của lựa chọn tới đích và in dãy đúng thứ tự mà không cần đảo.

### Thời gian và bộ nhớ

Khởi tạo ma trận mất O(n^2), đọc cạnh O(m), tiền xử lý ba vòng O(n^3). Mỗi truy vấn D hoặc không có đường tốn O(1). Với truy vấn P in k đỉnh, truy vết và xuất kết quả tốn O(k).

Gọi L là tổng số đỉnh được in trong các truy vấn P có đường. Tổng thời gian là:

\[
O(n^3+m+q+L).
\]

Hai ma trận dùng O(n^2) bộ nhớ. Chỉ dựng một đường cho truy vấn hiện tại, không giữ mọi đường đã in, nên bộ nhớ tổng vẫn O(n^2), với đường tạm không vượt O(n) trong cách chọn đường hữu hạn này.

Không tuyên bố mọi truy vấn đều O(1): đó là cận cho khoảng cách đã lưu hoặc trạng thái không có đường, không phải cho việc in một dãy có thể dài.
## 11. Nhận biết và diễn giải chu trình âm

Phần này mở rộng khái niệm, không thay đổi bảo đảm đầu vào của mã hoàn chỉnh. Nếu bài cho phép chu trình âm, cần thiết kế cả tính toán số học và định dạng kết quả cho trường hợp đó.

Sau một lần Floyd–Warshall được tính an toàn, tồn tại chu trình âm khi có một đỉnh k thỏa:

\[
\operatorname{dist}[k][k]<0.
\]

Một hành trình từ k quay về k có chi phí âm là bằng chứng của chu trình âm trong vùng liên quan. Ngược lại, nếu có chu trình âm, quá trình xét các đỉnh trung gian sẽ làm xuất hiện một giá trị đường chéo âm.

Không kiểm tra `dist[k][k] != 0` để kết luận chu trình âm. Điều cần tìm là dấu âm; một cách khởi tạo đường chéo sai có thể tạo giá trị dương nhưng không nói lên sự tồn tại của chu trình âm.

### Một chu trình âm không làm mọi cặp mất đáp án hữu hạn

Xét đồ thị có các cạnh:

```text
1 -> 2, trong so 2
2 -> 3, trong so -4
3 -> 2, trong so 1
3 -> 4, trong so 2
1 -> 5, trong so 7
```

Chu trình 2->3->2 có tổng -3. Mỗi vòng làm tổng giảm thêm 3.

- Với cặp 1 tới 4, có thể đi từ 1 vào chu trình, lặp tùy ý rồi đi tiếp tới 4. Chi phí không bị chặn dưới.
- Với cặp 1 tới 5, không có đường từ chu trình tới 5. Đường trực tiếp có chi phí 7 vẫn là đáp án hữu hạn.
- Với cặp 4 tới 1, không có đường.
- Với cặp 5 tới 5, đường rỗng có chi phí 0 và không tới được chu trình.
- Với cặp 2 tới 2, có thể lặp chu trình âm rồi trở về 2, nên không có giá trị nhỏ nhất hữu hạn.

Chỉ kiểm tra “nguồn có tới được chu trình âm” chưa đủ để kết luận cho một đích cụ thể. Phải đi tiếp được từ vùng chu trình tới đích đó.

### Điều kiện theo từng cặp

Một cặp i,j chịu ảnh hưởng khi tồn tại k sao cho:

\[
\operatorname{dist}[k][k]<0,
\qquad i\leadsto k,
\qquad k\leadsto j.
\]

Ký hiệu x dẫn tới y có nghĩa là tồn tại đường từ x tới y. Sau một quá trình tính khoảng cách an toàn, có thể kiểm tra khả năng tới được bằng việc ô tương ứng khác INF. Cũng có thể giữ một ma trận reach độc lập để mô tả đúng quan hệ này mà không phụ thuộc giá trị số bị giảm trong vùng chu trình âm.

Một cách tiền xử lý cờ ảnh hưởng, giả định đã có reach và đường chéo âm chính xác:

```text
mọi affected[i][j] = false

với mỗi k có dist[k][k] < 0:
    với mỗi i sao cho reach[i][k]:
        với mỗi j sao cho reach[k][j]:
            affected[i][j] = true
```

Phần đánh dấu có thời gian O(n^3), bộ nhớ thêm O(n^2). Sau đó có thể phân loại mỗi truy vấn trong O(1):

1. Nếu không tới được, trả trạng thái không có đường.
2. Nếu affected=true, trả trạng thái không có cận dưới hữu hạn.
3. Còn lại, trả khoảng cách hữu hạn.

Các chuỗi như `NO PATH`, `NEGATIVE INFINITY` hoặc ký hiệu khác phải theo đề. Dấu âm vô cùng là cách mô tả không có cận dưới, không phải một đường đạt được chi phí bằng một giá trị số đặc biệt.

### Không ghi đè ma trận khi còn dùng nó để đánh dấu

Nếu đang duyệt k rồi gán ngay dist[i][j] thành một giá trị đặc biệt, những lần kiểm tra sau có thể dùng nhầm dữ liệu đã biến đổi. Cách rõ ràng là tính quan hệ tới được, xác định các đường chéo âm và ghi kết quả vào ma trận cờ riêng trước khi định dạng đầu ra.

Không gọi truy vết đường tối ưu cho affected[i][j]=true. Có thể tìm các hành trình ngày càng rẻ hơn, nhưng không có một đường hữu hạn đạt giá trị nhỏ nhất để ma trận bước kế tiếp phải trả về.

### Phải phân tích lại số học nếu hỗ trợ chu trình âm

Khi không có chu trình âm, cận đường đơn giúp chọn long long. Khi có chu trình âm, các phép ghép tại chỗ có thể làm giá trị tạm giảm mạnh, vượt cận chi phí một đường đơn.

Một bản cài hỗ trợ tổng quát cần kiểu tính hoặc cơ chế giới hạn giá trị phù hợp, đồng thời bảo toàn khả năng phát hiện dấu âm và phân loại ảnh hưởng. Không khắc phục bằng cách để số nguyên tràn rồi chỉ kiểm tra đường chéo ở cuối; kết quả số đã không còn đáng tin.

Nếu đề bảo đảm không có chu trình âm như bài chính, không cần đưa thêm trạng thái không cận dưới vào luồng truy vấn. Nhưng phải biết chính xác bảo đảm nào cho phép bỏ phần xử lý đó.

## 12. Quan hệ với bài toán tới được và bao đóng bắc cầu

Nếu chỉ cần biết mọi cặp có đường hay không, không cần lưu chi phí. Dùng ma trận boolean reach:

```text
reach[i][i] = true
reach[u][v] = true với mỗi cạnh u->v

với k từ 1 tới n:
    với i từ 1 tới n:
        với j từ 1 tới n:
            reach[i][j] = reach[i][j]
                          hoặc (reach[i][k] và reach[k][j])
```

Đây là cùng cách phân chia theo tập đỉnh trung gian, nhưng thay lựa chọn chi phí nhỏ nhất bằng phép hoặc, thay việc cộng hai chi phí bằng phép và của hai đoạn tồn tại.

Kết quả là bao đóng bắc cầu: reach[i][j] đúng khi có đường i tới j, tính cả đường rỗng nếu đặt đường chéo true. Ma trận này không cho khoảng cách hay một đường cụ thể nếu không lưu thêm lựa chọn.

Trong đồ thị có hướng, reach[i][j] và reach[j][i] có thể khác nhau. Đừng làm ma trận đối xứng chỉ vì ma trận là hình vuông. Với cạnh vô hướng, cần thêm cả hai hướng theo đúng mô hình rồi thuật toán tự giữ quan hệ đối xứng tương ứng.

Nếu chỉ có một nguồn cần hỏi, một BFS hoặc DFS có thời gian O(n+m), thường không cần dùng O(n^3) để lập toàn bộ reach.

## 13. Phạm vi dữ liệu đã tiền xử lý

### Đồ thị phải là đồ thị đã dùng để tính ma trận

Dist và nextVertex là kết quả cho tập cạnh tại lúc tiền xử lý. Nếu thêm cạnh, có thể xuất hiện đường rẻ hơn. Nếu xóa cạnh, bước kế tiếp đã lưu có thể không còn hợp lệ.

Không xóa một cạnh rồi chỉ gán ô của cạnh đó thành INF trên ma trận khoảng cách và coi đã cập nhật xong. Nhiều khoảng cách khác có thể đang sử dụng cạnh đã xóa ở giữa đường.

Tương tự, cấm một đỉnh sau tiền xử lý không được xử lý chỉ bằng cách bỏ dòng và cột của nó: các ô giữa những đỉnh còn lại có thể đã dùng đỉnh bị cấm làm trung gian.

Bài chính có đồ thị tĩnh. Các bài cập nhật cạnh hoặc thay tập đỉnh trung gian cần thêm thuật toán hoặc một cách tổ chức tiền xử lý phù hợp với chính dạng cập nhật.

### Khoảng cách có thể cần ít dữ liệu hơn truy vết

Nếu toàn bộ truy vấn chỉ là D, có thể bỏ nextVertex để giảm bộ nhớ và phần cập nhật. Nếu cần id cạnh, ma trận bước kế tiếp theo đỉnh chưa đủ, cần lưu thêm dữ liệu cạnh.

Không lưu sẵn một vector đường cho mọi cặp. Có tới n^2 cặp và mỗi đường có thể dài theo n, nên cách sao chép toàn bộ có thể cần O(n^3) phần tử. Ma trận bước kế tiếp chia sẻ thông tin đường đi và chỉ dựng đường khi được hỏi.

### Đường tối ưu không tự có mọi tiêu chí phụ

Floyd–Warshall trong bài tối ưu tổng trọng số. Nó không tự bảo đảm ít cạnh nhất giữa các đường có cùng tổng, hay dãy đỉnh nhỏ nhất theo thứ tự từ điển.

Nếu đề có tiêu chí phụ, phải định nghĩa trạng thái so sánh và chứng minh cách cập nhật. Thay dấu `<` bằng `<=` để “chọn lại khi bằng nhau” không giải quyết tiêu chí phụ và có thể phá truy vết như ví dụ đứng yên tại nguồn.

## 14. Những lỗi thường gặp

| Lỗi hoặc giả định | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng Floyd cho n rất lớn vì q nhiều | Vượt thời gian O(n^3) hoặc bộ nhớ O(n^2) | Xem số nguồn, đích phân biệt và thuật toán một nguồn |
| Dùng 0 cho không có cạnh | Không phân biệt được cạnh miễn phí | Dùng INF hoặc trạng thái riêng |
| Không đặt d[i][i]=0 | Sai đường rỗng, có thể sai truy vấn chính nó | Khởi tạo đường chéo trước khi đọc cạnh |
| Gán trực tiếp cạnh đọc sau | Cạnh song song đắt hơn ghi đè cạnh rẻ | Giữ min với giá trị hiện có |
| Đặt lại mọi đường chéo sau khi đọc cạnh | Có thể che cạnh tự nối âm | Dùng 0 ban đầu rồi cập nhật cạnh bằng min |
| Thêm cả hai hướng cho đồ thị có hướng | Tạo đường không có trong đề | Chỉ thêm hướng được mô tả |
| Đưa k vào trong cùng | Mất bất biến tập trung gian | K là vòng ngoài của cập nhật chuẩn |
| Cộng INF với một số âm | Có thể sinh đường giả | Kiểm tra tồn tại cả hai đoạn trước khi cộng |
| Chọn int từ giới hạn từng cạnh | Tổng nhiều cạnh có thể vượt kiểu | Tính cận tổng đường và tổng ứng viên |
| Gán bước kế tiếp là k | Có thể nhảy qua một cạnh không tồn tại | Sao chép nextVertex[i][k] |
| Cập nhật next khi chi phí bằng nhau | Có thể tạo bước đứng yên hoặc vòng không cần thiết | Chỉ cập nhật khi cải thiện nghiêm ngặt trong bài một đường |
| Coi dist âm là chu trình âm | Một đường âm có thể không có chu trình | Kiểm tra đường chéo âm và quan hệ tới được |
| Một đường chéo âm làm mọi cặp vô hiệu | Đánh dấu quá rộng | Kiểm tra nguồn tới k và k tới đích |
| In đường cho cặp chịu ảnh hưởng chu trình âm | Không tồn tại đường tối ưu hữu hạn | Trả đúng trạng thái của cặp |
| Mọi truy vấn sau Floyd đều O(1) | Bỏ chi phí in đường dài | Tính tổng số đỉnh được in |

Trên một đồ thị không có chu trình âm, các phần tử dist ngoài đường chéo có thể âm. Ví dụ một cạnh 2->3 trọng số -2 tạo dist[2][3]=-2 hợp lệ. Điều phát hiện chu trình âm là khả năng đi từ một đỉnh trở về chính nó với chi phí âm.

## 15. Bộ ca tự kiểm thử cho mã hoàn chỉnh

Các ca trong bảng độc lập, đều tuân thủ bảo đảm không có chu trình âm. Cạnh được ghi theo hướng và có trọng số.

| Ca | Dữ liệu chính | Kết quả cần có | Điều kiểm tra |
|---|---|---|---|
| Một đỉnh cô lập | n=1, m=0 | D 1 1 bằng 0, P 1 1 là [1] | Đường rỗng |
| Hai đỉnh không nối | n=2, m=0 | D/P 1 2 là NO PATH | Không truy vết ô chưa có đường |
| Một cạnh có hướng | 1->2 trọng số 3 | D 1 2 bằng 3, D 2 1 là NO PATH | Giữ đúng hướng |
| Cạnh song song | 1->2 trọng số 3 và 10 | D 1 2 bằng 3 ở mọi thứ tự nhập | Khởi tạo min |
| Cạnh miễn phí | 1->2 trọng số 0 | Khoảng cách bằng 0 nhưng có đường | Không dùng 0 làm không nối |
| Đường qua trung gian rẻ hơn | 1->2=4, 2->3=-2, 1->3=10 | D 1 3 bằng 2 | Cho phép cạnh âm, ghép hai đoạn |
| INF cạnh âm | Chỉ có 2->3=-5, đỉnh 1 cô lập | D 1 3 là NO PATH | Không tạo đường từ INF-5 |
| Thứ tự vòng | 1->3=1, 3->4=1, 4->2=1 | D 1 2 bằng 3 | K phải là vòng ngoài |
| Chu trình tổng 0 | 1->2=0, 2->1=0, 2->3=1 | D 1 3 bằng 1, truy vết kết thúc | Không thay next theo dấu bằng |
| Tự nối dương | 1->1=7 | D 1 1 bằng 0 | Đường rỗng tốt hơn cạnh tự nối |
| Tổng dương lớn | Chuỗi bốn cạnh, mỗi cạnh 10^9 | Tổng bằng 4*10^9 | long long cho tổng |
| Tổng âm lớn trên DAG | Chuỗi bốn cạnh, mỗi cạnh -10^9 | Tổng bằng -4*10^9 | Cạnh âm không đồng nghĩa chu trình âm |
| Nhiều đường tối ưu | Hai nhánh có cùng tổng từ 1 tới 4 | Chấp nhận một đường đúng bất kỳ | Không so duy nhất một dãy mẫu |
| Nhiều truy vấn lặp | Hỏi D/P cùng cặp xen kẽ | Kết quả không làm đổi ma trận | Tiền xử lý tách khỏi truy vấn |

Một đầu vào đầy đủ làm lộ cả phép cộng INF sai và hướng cạnh sai:

```text
3 1 5
2 3 -5
D 1 3
P 1 3
D 2 3
D 3 2
P 2 2
```

Kết quả:

```text
NO PATH
NO PATH
-5
NO PATH
1 2
```

Không có đường bắt đầu từ 1 tới 3. Sự tồn tại của một cạnh âm ở vùng khác không tạo đường mới từ đỉnh cô lập.

### Kiểm tra khoảng cách bằng tính chất

Sau khi hoàn tất với giả thiết không có chu trình âm:

- Mọi dist[i][i] bằng 0.
- Với mỗi cạnh u->v trọng số w, dist[u][v]<=w.
- Nếu dist[i][k] và dist[k][j] hữu hạn, phải có dist[i][j]<=dist[i][k]+dist[k][j].
- Cặp không có đường không được xuất hiện một giá trị hữu hạn chỉ do phép cộng với INF.
- Đảo mọi cạnh làm ma trận khoảng cách tương ứng chuyển vị: khoảng cách i tới j trong đồ thị gốc bằng j tới i trong đồ thị đảo.

Những điều kiện này phát hiện được nhiều lỗi, nhưng không riêng một điều kiện nào xác nhận toàn bộ tính tối ưu. Có thể đối chiếu độc lập trên đồ thị nhỏ.

### Đối chiếu độc lập theo từng loại trọng số

Với đồ thị không âm, chạy Dijkstra từ từng đỉnh rồi so từng hàng của ma trận. Với đồ thị không trọng số, có thể dùng BFS từ từng nguồn.

Nếu muốn tự tạo đồ thị có cạnh âm mà chắc chắn không có chu trình âm, có thể dùng DAG: đánh số một thứ tự rồi chỉ thêm cạnh đi từ trước tới sau trong thứ tự đó. Cho trọng số âm, 0, dương tùy ý trong giới hạn. Dùng xử lý theo tô-pô từ mỗi nguồn để đối chiếu.

Trên các đồ thị nhỏ có cạnh âm tổng quát nhưng không có chu trình âm, Bellman–Ford từ từng nguồn cũng là một phương án tham chiếu. Cần xác nhận dữ liệu đúng giả thiết trước khi so kết quả hữu hạn.

Các cách đối chiếu dùng nguyên lý xử lý khác nhau, giúp tìm lỗi trong thứ tự vòng và khởi tạo, thay vì so hai bản cùng chép một công thức sai.

### Kiểm tra đường được in

Đối với mỗi truy vấn P có đường:

1. Số phần tử đúng bằng k đã in.
2. Phần tử đầu là nguồn và phần tử cuối là đích.
3. Mỗi cặp liên tiếp có cạnh theo đúng hướng.
4. Tổng trọng số các cạnh được chọn bằng khoảng cách tham chiếu.

Vì mã giữ cạnh nhỏ nhất cho mỗi cặp trực tiếp, nếu đầu ra chỉ có dãy đỉnh, có thể cộng trọng số nhỏ nhất giữa từng cặp liên tiếp. Nếu bài yêu cầu id cạnh, phải đối chiếu chính các id đã in.

Không bắt buộc đường trùng một dãy mẫu khi có nhiều đáp án tối ưu. Đổi thứ tự cạnh song song có cùng trọng số hoặc đổi cách chọn giữa hai đường cùng tổng có thể giữ đúng chi phí nhưng tạo lựa chọn đường khác.

### Kiểm tra riêng phần mở rộng chu trình âm

Nếu đang viết một bản khác có hỗ trợ chu trình âm và số học an toàn, cần thêm:

- Cạnh tự nối âm: cặp tại đỉnh đó không có cận dưới.
- Chu trình âm tách khỏi nguồn đang hỏi: không ảnh hưởng sai sang nguồn đó.
- Nguồn tới được chu trình nhưng chu trình không tới được đích: không đánh dấu quá rộng.
- Nguồn tới được chu trình và từ chu trình tới được đích: trả đúng trạng thái không có cận dưới.
- Cặp không có đường: vẫn phân biệt với cặp chịu ảnh hưởng chu trình âm.

Không đưa các dữ liệu này vào mã có hợp đồng không có chu trình âm rồi coi một lần trả số bất kỳ là kiểm tra thành công. Chúng thuộc phạm vi của một phiên bản đã thiết kế để hỗ trợ ba trạng thái.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 16. Câu hỏi tự kiểm tra

### Câu 1. Vì sao n=200000 không phù hợp với ma trận Floyd–Warshall thông thường?

Vì cần n^2 ô lưu và n^3 lượt xử lý. Riêng một ma trận long long đã cần khoảng 320 GB dữ liệu thuần, chưa tính thời gian rất lớn và các cấu trúc khác. Cần khai thác mẫu truy vấn hoặc thuật toán khác.

### Câu 2. D^(k)[i][j] có bắt buộc i,j thuộc {1,...,k} không?

Không. Chỉ các đỉnh trung gian bị giới hạn trong tập đó. Hai đầu i,j có thể là bất kỳ đỉnh nào của đồ thị.

### Câu 3. Vì sao vòng k đặt ngoài cùng?

Mỗi pha k mở rộng tập trung gian từ {1,...,k-1} sang {1,...,k}. Phải hoàn tất mọi cặp cho tập đó trước khi sang pha tiếp theo. Đưa k vào trong cùng không thực hiện cùng bất biến.

### Câu 4. Tại sao dist[i][i] khởi tạo bằng 0 khi không có cạnh tự nối?

Đường rỗng từ một đỉnh tới chính nó có chi phí 0. Không cần có cạnh tự nối mới tồn tại đường này.

### Câu 5. Có cạnh âm thì Floyd–Warshall có dùng được không?

Có. Cạnh âm riêng lẻ không phá quy hoạch động. Nhưng nếu có chu trình âm, phải phân loại các cặp bị ảnh hưởng và không trả giá trị số như một khoảng cách hữu hạn cho chúng; đồng thời bảo đảm số học an toàn.

### Câu 6. Dist[2][3]=-5 có chứng minh có chu trình âm không?

Không. Đó có thể chỉ là một đường chi phí âm. Đường chéo âm mới cho thấy có hành trình từ một đỉnh quay về chính nó với tổng âm.

### Câu 7. Tại sao phải kiểm tra cả hai đoạn khác INF trước khi cộng?

Nếu một đoạn không tồn tại thì phép ghép không tạo đường. INF cộng số âm có thể thành một giá trị nhỏ hơn INF, hoặc phép cộng số lớn có thể vượt kiểu số, nên không được dùng như một phép cộng chi phí thật.

### Câu 8. Vì sao cập nhật bước kế tiếp không gán thẳng k?

Đường từ i tới k có thể đi qua nhiều đỉnh. Bước đầu phải lấy từ nextVertex[i][k]; nhảy thẳng tới k có thể dùng một cạnh i->k không tồn tại.

### Câu 9. Có thể cập nhật khi chi phí bằng nhau để chọn lại đường không?

Không làm vậy tùy tiện với công thức next trong bài. Qua k=i, một đường bằng chi phí có thể đổi bước kế tiếp thành chính i và khiến truy vết đứng yên. Chỉ cải thiện nghiêm ngặt là đủ cho yêu cầu một đường tối ưu bất kỳ.

### Câu 10. Một chu trình âm ảnh hưởng cặp i,j khi nào?

Khi i tới được vùng chu trình âm và từ vùng đó tới được j. Khi ấy có thể lặp chu trình tùy ý trước khi đi tiếp tới đích, làm chi phí giảm không giới hạn.

### Câu 11. Vì sao truy vấn P không phải O(1)?

Ma trận cho biết bước kế tiếp trong O(1), nhưng đường có k đỉnh cần k bước dữ liệu để dựng và in. Tổng thời gian phải tính cả tổng số đỉnh xuất ra.

### Câu 12. Sau khi xóa một cạnh, có thể chỉ đổi một ô dist thành INF không?

Không. Các ô khác có thể đang dùng cạnh đó ở giữa đường và cần tính lại. Ma trận là kết quả cho đồ thị tại lúc tiền xử lý, không tự cập nhật theo thay đổi cạnh.

Để dùng Floyd–Warshall đúng, hãy kiểm tra n^3 và n^2 trước, khởi tạo ma trận theo ý nghĩa đường rỗng và cạnh trực tiếp, rồi giữ vòng k ngoài cùng. Khi cần đường đi, lưu bước kế tiếp cùng lần cải thiện; khi có chu trình âm, phân loại ảnh hưởng theo từng cặp thay vì diễn giải mọi ô thành một khoảng cách hữu hạn. Các điều kiện này quyết định cả tính đúng lẫn phạm vi áp dụng của ba vòng lặp ngắn.