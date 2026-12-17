# Ứng dụng DSU trong kết nối, ghép nhóm và xử lý offline

Disjoint Set Union (DSU) phù hợp khi các đối tượng được chia thành những nhóm chỉ nhập lại mà không tách ra. Với đồ thị vô hướng, mỗi nhóm là một thành phần liên thông; với các quan hệ tương đương, mỗi nhóm chứa những đối tượng được nối với nhau qua một chuỗi quan hệ.

Nhiều đề bài không cho sẵn một thứ tự chỉ gộp. Truy vấn có thể hỏi theo các ngưỡng khác nhau, hoặc đồ thị chỉ mất cạnh dần theo thời gian. Xử lý offline giúp đọc trước toàn bộ dữ liệu, đổi thứ tự xử lý có kiểm soát, rồi đưa bài toán về những lần thêm kết nối mà DSU quản lý tốt.

Bài này trình bày cách xây mô hình, ghép nhóm qua thuộc tính chung, xử lý truy vấn ngưỡng và đảo các thao tác xóa cạnh. Hai chương trình C++17 đi kèm có quy định đầu vào, chứng minh và phân tích giới hạn. Các ví dụ là kết quả đối chiếu suy ra từ dữ liệu, không phải báo cáo đã chạy hoặc nộp mã lên hệ thống chấm.

## 1. Hợp đồng của DSU trong một ứng dụng

DSU duy trì một phân hoạch: mỗi đối tượng thuộc đúng một tập, các tập không giao nhau. Với n đối tượng, ban đầu mỗi đối tượng ở một tập riêng.

Các thao tác chính:

```text
find(x): đại diện hiện tại của tập chứa x.
unite(x, y): gộp hai tập nếu khác nhau; trả biết có gộp thành công không.
same(x, y): find(x) == find(y).
```

Có thể giữ size ở gốc để biết số phần tử và một biến components để biết số tập. Gộp theo kích thước cùng nén đường đi cho cận khấu hao gần hằng số, thường viết O(alpha(n)) cho mỗi thao tác trong một chuỗi, cộng O(n) khởi tạo.

Điều phải chứng minh trong một bài ứng dụng là:

> Hai đối tượng có cùng gốc DSU khi và chỉ khi chúng thuộc cùng một nhóm theo đúng trạng thái mà truy vấn đang hỏi.

DSU không tự biết “nhóm” của đề nghĩa là gì. Cách chọn đối tượng, các quan hệ được gộp và thời điểm trả lời quyết định tính đúng của mô hình.

### 1.1. Đồ thị chỉ thêm cạnh

Với cạnh vô hướng u--v:

- Nếu u, v đã cùng nhóm, phân hoạch không đổi.
- Nếu khác nhóm, cạnh nối đúng hai thành phần ấy, nên unite chúng.

Mỗi lần gộp thành công giảm số thành phần một. Cạnh trùng, cạnh khuyên hoặc một cạnh khép đường vòng có thể không gộp thành công, nhưng không phải lỗi thao tác.

### 1.2. Gốc là đại diện kỹ thuật

Không mặc định gốc là nhãn nhỏ nhất, người đại diện được đề chọn hoặc đỉnh gần nhất. DSU chọn gốc để giữ cấu trúc nông. Những đại lượng có ý nghĩa riêng như min nhãn, tổng trọng số hoặc mã nhóm phải được giữ dưới dạng metadata.

Tương tự, liên kết cha trong DSU không phải cạnh thật của đồ thị. Nén đường đi có thể cho nhiều đỉnh trỏ thẳng về gốc dù không có các cạnh trực tiếp tương ứng. Muốn dựng đường đi hoặc khoảng cách, phải có thêm mô hình thích hợp.

## 2. Ghép nhóm theo quan hệ trực tiếp và chuỗi quan hệ

Cho các đối tượng A, B, C, D với quan hệ cần gộp A--B, B--C. DSU tạo nhóm `{A, B, C}` dù không có quan hệ trực tiếp A--C.

Đó là bao đóng theo kết nối: đi qua một chuỗi quan hệ cũng làm hai đối tượng cùng nhóm. Nó đúng nếu đề định nghĩa nhóm như vậy, nhưng không đúng nếu yêu cầu mọi cặp trong nhóm phải trực tiếp thỏa quan hệ.

Ví dụ, hai số có chênh lệch không quá 1 là một quan hệ trực tiếp không bắc cầu:

```text
1 gần 2.
2 gần 3.
1 không gần 3 theo ngưỡng ấy.
```

Gộp các cặp gần nhau tạo nhóm liên thông `{1,2,3}`. Nó không tạo một nhóm mà mọi cặp số đều chênh nhau không quá 1.

Trước khi dùng DSU, hãy hỏi: đề muốn kết nối qua nhiều bước hay một điều kiện chung đúng cho tất cả cặp trong nhóm?

### 2.1. Nối các thành viên một nhóm cho trước

Nếu một dòng dữ liệu nói rằng các đối tượng `x_1, ..., x_k` phải cùng một nhóm, không cần thêm mọi cặp, vốn có k(k - 1)/2 cặp.

Chỉ cần nối theo hình sao:

```text
unite(x_1, x_2)
unite(x_1, x_3)
...
unite(x_1, x_k).
```

Hoặc nối chúng thành một chuỗi. Có k - 1 lần gộp thử, đủ tạo cùng bao đóng liên thông. Với k bằng 0 hoặc 1, không cần thao tác nào, nhưng các đối tượng đã được đề xác định vẫn tồn tại.

Nếu các nhóm đầu vào giao nhau, phần tử chung sẽ nối chúng tự nhiên. Ví dụ các dòng `{1,2,3}` và `{3,4}` làm cả bốn đối tượng cùng tập.

### 2.2. Chia sẻ thuộc tính: dùng một chủ sở hữu cho mỗi khóa

Giả sử mỗi tài khoản có một danh sách khóa định danh, và quy định học tập nói rằng hai tài khoản có khóa chung phải được gộp; quan hệ được truyền qua chuỗi tài khoản. Có thể dùng:

```text
owner[key] = một tài khoản đã gặp chứa key.
```

Khi tài khoản i chứa key:

- Nếu key chưa xuất hiện, đặt owner[key] bằng i.
- Nếu đã có, unite(i, owner[key]).

Một khóa xuất hiện ở nhiều tài khoản chỉ cần nối chúng với cùng một chủ sở hữu, không phải xét mọi cặp tài khoản cùng khóa.

Owner không nhất thiết là gốc hiện tại. Nếu tài khoản owner đã được gộp vào nơi khác, unite vẫn tìm gốc mới qua find. Không cần quét mọi khóa để sửa owner sau mỗi lần gộp.

### 2.3. Danh tính và quy tắc trùng phải theo đề

Hai tài khoản cùng tên hiển thị không tự có nghĩa là cùng người. Một khóa bị nhập lặp hai lần trong cùng tài khoản không tạo thêm tài khoản. Chỉ gộp theo những bằng chứng và quy tắc mà đề cho phép.

Nếu đề hỏi tổng số tài khoản, mỗi phần tử DSU nên có nghĩa tài khoản. Nếu dùng DSU trên các khóa rồi hỏi size, kết quả sẽ là số khóa, không tự là số tài khoản.

Có thể chọn mô hình trên tài khoản hoặc trên khóa cho những mục tiêu khác nhau, nhưng phải giữ rõ một phần tử đại diện điều gì. Các giá trị trùng không được làm mất những đối tượng có danh tính riêng.

### 2.4. Liệt kê kết quả sau khi gộp

DSU không mặc định giữ một danh sách mọi thành viên tại gốc. Nếu cần xuất các nhóm sau khi đọc hết quan hệ, duyệt mỗi đối tượng một lần:

```text
root = find(object)
Đưa object vào danh sách của root.
```

Nếu đề yêu cầu sắp tên, sắp nhãn hoặc loại khóa trùng trong từng nhóm, làm các bước đó theo đúng định dạng đầu ra. Cần cộng thời gian và bộ nhớ lưu danh sách vào phân tích, ngoài các thao tác DSU.

Không in trực tiếp mọi id gốc rồi coi đó là tên nhóm ổn định. Thứ tự gộp có thể thay gốc trong khi các nhóm đúng vẫn giữ nguyên.

## 3. Các ràng buộc bằng nhau và khác nhau

Một ứng dụng cơ bản là kiểm tra hệ ràng buộc trên các biến:

```text
x bằng y.
x khác y.
```

Với ý nghĩa các biến có thể nhận nhãn tùy ý và điều kiện duy nhất là bằng/khác:

1. Đọc và gộp **mọi** cặp bắt buộc bằng nhau.
2. Sau đó kiểm tra mỗi cặp bắt buộc khác nhau có cùng gốc không.
3. Nếu có, hệ mâu thuẫn; nếu không, có thể gán một nhãn riêng cho mỗi lớp bằng nhau.

### 3.1. Vì sao phải xét đủ các quan hệ bằng nhau trước?

Ví dụ:

```text
x khác z.
x bằng y.
y bằng z.
```

Nếu gặp dòng đầu, thấy x và z chưa cùng gốc rồi kết luận ràng buộc đã an toàn mãi mãi, chương trình bỏ mâu thuẫn xuất hiện sau đó. Các quan hệ bằng nhau tạo bao đóng x, y, z cùng lớp, nên điều kiện khác nhau không thể thỏa.

Ở bài kiểm tra tĩnh, gộp hết các bằng nhau trước là cách tổ chức rõ ràng. Nếu đề hỏi sau từng dòng ràng buộc, yêu cầu trở thành bài duy trì mâu thuẫn động, không được trả lời từng bất đẳng thức một lần rồi quên nó.

### 3.2. Không gộp các cặp khác nhau bằng DSU thường

Unite biểu diễn cùng lớp, không biểu diễn đối lập. Nếu miền chỉ có hai màu và điều kiện là hai đầu khác màu, có thể cần DSU lưu chẵn lẻ hoặc một mô hình hai bản sao được chứng minh riêng.

Còn nếu chỉ yêu cầu nhãn không hạn chế, hai cặp x khác y và y khác z không suy ra x bằng z hoặc x khác z. Không áp dụng tính bắc cầu của bằng nhau cho quan hệ khác nhau.

## 4. Online và offline khác nhau ở quyền đổi thứ tự

Online nghĩa là xử lý truy vấn theo thứ tự tới và cần trả lời bằng thông tin đã có. Offline cho phép biết trước toàn bộ dữ liệu để tổ chức lại công việc, rồi xuất kết quả theo thứ tự yêu cầu.

Offline không có nghĩa được dùng thông tin tương lai trong câu trả lời quá khứ. Nó có nghĩa xây một thứ tự tính mới mà tại mỗi lần trả lời, cấu trúc vẫn đại diện đúng trạng thái mà câu hỏi gốc quy định.

Ví dụ:

| Bài toán | Thứ tự giúp DSU chỉ gộp |
|---|---|
| Cạnh thêm dần, hỏi liên thông hiện tại | Giữ nguyên thời gian |
| Truy vấn dùng cạnh có trọng số không vượt ngưỡng | Sắp theo ngưỡng tăng |
| Đồ thị ban đầu có cạnh, sau đó chỉ xóa | Đảo thời gian, biến xóa thành thêm |
| Ô lưới được kích hoạt theo mức | Sắp mức, thêm ô và gộp hàng xóm đã hoạt động |

Cần giữ chỉ số truy vấn gốc hoặc một cơ chế đảo danh sách kết quả để xuất đúng thứ tự. Giá trị tính đúng cho một câu hỏi nhưng in ở vị trí của câu hỏi khác vẫn là đáp án sai.

### 4.1. Không sắp lại thao tác phụ thuộc thời gian tùy ý

Với bài ADD xen kẽ ASK về đồ thị hiện tại, không được sắp mọi ADD lên trước mọi ASK. Khi đó một truy vấn sớm có thể nhìn thấy cạnh chưa được thêm ở thời điểm của nó.

Tương tự, không sắp các truy vấn xóa cạnh theo mã đỉnh rồi vẫn dùng cùng một DSU mà bỏ lịch sử. Mỗi chiến lược offline phải có một bất biến thời điểm cụ thể.
## 5. Truy vấn liên thông theo ngưỡng cạnh

Cho đồ thị vô hướng có trọng số cạnh. Mỗi truy vấn `(u, v, T)` hỏi hai đỉnh có liên thông khi chỉ giữ các cạnh có trọng số **không vượt T** hay không.

Không cần tìm đường ngắn nhất hoặc tổng trọng số nhỏ nhất. Một đường được phép nếu mọi cạnh trên nó có trọng số không vượt T. Hai bài toán này khác nhau: điều kiện ở đây giới hạn từng cạnh của đường, không giới hạn tổng.

### 5.1. Tập cạnh tăng khi T tăng

Gọi E(T) là tập cạnh có trọng số không vượt T. Nếu `T_1 <= T_2` thì:

```text
E(T_1) là tập con của E(T_2).
```

Vì chỉ thêm cạnh khi tăng T, các thành phần chỉ có thể gộp. Sắp truy vấn theo T tăng cho một thứ tự phù hợp với DSU.

Thuật toán:

1. Sắp toàn bộ cạnh theo trọng số tăng.
2. Sắp truy vấn theo T tăng, giữ chỉ số ban đầu.
3. Duy trì một con trỏ edgePos vào danh sách cạnh.
4. Trước khi trả lời truy vấn, gộp mọi cạnh chưa xử lý có trọng số không vượt T.
5. Kết quả là same(u, v), được ghi vào vị trí gốc của truy vấn.

Mỗi cạnh được xét để thêm tối đa một lần. Không xây lại DSU từ đầu cho từng T.

### 5.2. Bất biến của lượt quét

Ngay trước khi trả lời một truy vấn có ngưỡng T:

```text
DSU biểu diễn thành phần liên thông của đúng đồ thị
chứa các cạnh có trọng số <= T.
```

Những cạnh nhỏ hơn hoặc bằng T đã được thêm hết; những cạnh lớn hơn chưa được thêm. Mỗi thao tác unite bảo toàn đúng liên thông của đồ thị đang xét, nên same cho đáp án của truy vấn.

Truy vấn cùng ngưỡng không làm thay đổi tập cạnh hợp lệ. Có thể trả lời chúng theo bất kỳ thứ tự nào sau khi đã thêm đủ mọi cạnh trong ngưỡng.

### 5.3. Cạnh bằng ngưỡng cần đứng phía nào?

Với điều kiện `weight <= T`, phải thêm cạnh bằng T **trước** khi trả lời. Nếu đề dùng `weight < T`, phải để chúng **sau** truy vấn tại đúng T.

Có hai cách hiện thực:

- Hai danh sách sắp riêng và một vòng while dùng đúng dấu so sánh.
- Một danh sách sự kiện gồm cạnh và truy vấn, với thứ tự ưu tiên được định nghĩa khi bằng ngưỡng.

Cách thứ nhất thường làm quy tắc dễ nhìn hơn. Nếu dùng sự kiện, chỉ sắp theo trọng số mà không quy định hòa có thể làm kết quả phụ thuộc thứ tự của các phần tử bằng nhau.

### 5.4. Truy vấn một đỉnh với chính nó

Với `u == v`, câu trả lời là YES ngay cả khi T thấp hơn mọi trọng số và chưa có cạnh nào. Đường đi không cạnh nối một đỉnh với chính nó.

Nếu đề yêu cầu một đường có ít nhất một cạnh hoặc một chu trình, đó là câu hỏi khác. Same chỉ kiểm tra cùng thành phần theo quy ước liên thông thông thường.

## 6. C++17: xử lý toàn bộ truy vấn ngưỡng

### 6.1. Quy định

Đầu vào:

```text
n m q
m dòng u v weight
q dòng u v threshold
```

Đỉnh đánh số từ 1 đến n. Giới hạn:

```text
1 <= n <= 200000
0 <= m, q <= 200000
|weight|, |threshold| <= 10^12
Đồ thị vô hướng, cho phép cạnh trùng và cạnh khuyên.
```

Mỗi truy vấn in YES hoặc NO theo thứ tự ban đầu. Những trọng số âm không ảnh hưởng cách sắp theo ngưỡng; bài không dùng lập luận đường đi ngắn nhất cần trọng số không âm.

### 6.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

class DSU {
    vector<int> parent, size;

public:
    explicit DSU(int n) : parent(n), size(n, 1) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) {
        int root = x;
        while (parent[root] != root) root = parent[root];
        while (parent[x] != x) {
            int next = parent[x];
            parent[x] = root;
            x = next;
        }
        return root;
    }

    bool unite(int x, int y) {
        int a = find(x), b = find(y);
        if (a == b) return false;
        if (size[a] < size[b]) swap(a, b);
        parent[b] = a;
        size[a] += size[b];
        return true;
    }

    bool same(int x, int y) {
        return find(x) == find(y);
    }
};

struct Edge {
    int u, v;
    long long weight;
};

struct Query {
    int u, v, index;
    long long threshold;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;
    vector<Edge> edges(m);
    for (auto &edge : edges) {
        cin >> edge.u >> edge.v >> edge.weight;
        --edge.u;
        --edge.v;
    }

    vector<Query> queries(q);
    for (int i = 0; i < q; ++i) {
        cin >> queries[i].u >> queries[i].v >> queries[i].threshold;
        --queries[i].u;
        --queries[i].v;
        queries[i].index = i;
    }

    sort(edges.begin(), edges.end(), [](const Edge &a, const Edge &b) {
        return a.weight < b.weight;
    });
    sort(queries.begin(), queries.end(), [](const Query &a, const Query &b) {
        return a.threshold < b.threshold;
    });

    DSU dsu(n);
    vector<char> answer(q, false);
    int edgePos = 0;

    for (const Query &query : queries) {
        while (edgePos < m && edges[edgePos].weight <= query.threshold) {
            dsu.unite(edges[edgePos].u, edges[edgePos].v);
            ++edgePos;
        }
        answer[query.index] = dsu.same(query.u, query.v);
    }

    for (char connected : answer) {
        cout << (connected ? "YES" : "NO") << '\n';
    }
}
```

Comparator chỉ dùng `<`, không dùng `<=`. Không cần quy tắc hòa đặc biệt trong từng danh sách vì vòng while luôn thêm hết mọi cạnh đủ điều kiện trước mỗi lần trả lời.

### 6.3. Ví dụ

Đầu vào:

```text
5 5 5
1 2 3
2 3 7
3 4 5
4 5 7
1 5 100
1 3 6
1 3 7
3 4 5
1 5 7
5 5 -1
```

Đầu ra cần có:

```text
NO
YES
YES
YES
YES
```

Ở T bằng 6, các nhóm là `{1,2}`, `{3,4}`, `{5}`, nên 1 chưa nối với 3. Ở T bằng 7, hai cạnh trọng số 7 đều được dùng và nối cả năm đỉnh. Cạnh trực tiếp 1--5 có trọng số 100 không cần tham gia để hai đỉnh ấy liên thông ở ngưỡng 7.

Truy vấn cuối ở ngưỡng -1 được xử lý sớm trong thứ tự offline nhưng vẫn được in ở dòng cuối. Nó trả YES do hai đỉnh trùng nhau, không cần cạnh.

### 6.4. Chi phí toàn lời giải

Khởi tạo DSU O(n). Sắp cạnh và truy vấn có cận:

```text
O(m log(m + 1) + q log(q + 1)).
```

Phần quét có không quá m lần unite và q lần same, chi phí khấu hao `O((m + q) * alpha(n))`. Tổng cộng cả việc đọc và lưu dữ liệu là:

```text
O(n + m log(m + 1) + q log(q + 1)
  + (m + q) * alpha(n)) thời gian,
O(n + m + q) bộ nhớ.
```

Đây không phải một lời giải O(q * alpha(n)) bỏ qua sắp xếp và các cạnh. Truy vấn trả nhanh sau khi quét tới ngưỡng, nhưng chuẩn bị và lưu toàn dữ liệu là chi phí có thật của offline.

Nếu đầu vào đã được bảo đảm cạnh và truy vấn theo đúng thứ tự ngưỡng, có thể tận dụng bảo đảm ấy; không sắp xếp chỉ để đủ một mẫu quen thuộc. Ngược lại, không bỏ bước sắp chỉ vì ví dụ đầu vào tình cờ tăng dần.

## 7. Biến thể: kích hoạt đỉnh theo ngưỡng

Có lưới hoặc đồ thị mà mỗi đỉnh có một mức h[v]. Truy vấn ngưỡng T chỉ cho dùng những đỉnh có `h[v] <= T`, và các cạnh hợp lệ nối những đỉnh đều đã được kích hoạt.

Một cách offline:

1. Sắp các đỉnh theo h tăng, các truy vấn theo T tăng.
2. Ban đầu mọi đỉnh đều không hoạt động.
3. Khi một đỉnh v được kích hoạt, đánh dấu active[v].
4. Gộp v với mỗi hàng xóm đang hoạt động.
5. Trả lời theo các thành phần trên tập đỉnh hoạt động.

### 7.1. DSU đã khởi tạo không có nghĩa đỉnh đã hoạt động

DSU thường khởi tạo một gốc cho mọi đỉnh, kể cả đỉnh chưa được phép dùng. Khi hỏi liên thông giữa u, v, cần:

```text
active[u] và active[v] và same(u, v).
```

Nếu u bằng v nhưng đỉnh ấy chưa hoạt động và đề chỉ xét đỉnh được phép dùng, không được trả YES chỉ từ same(u, u). Định nghĩa miền đối tượng ở truy vấn này khác bài mọi đỉnh luôn tồn tại và chỉ giới hạn cạnh.

### 7.2. Đếm thành phần đang hoạt động

Không lấy trực tiếp biến components của DSU khởi tạo n tập làm số nhóm hoạt động. Duy trì một biến riêng:

- Kích hoạt một đỉnh mới: tăng 1.
- Unite thành công hai nhóm đang hoạt động: giảm 1.

Một hàng xóm được xét hai lần qua hai đầu cạnh không làm giảm lặp, vì chỉ lần gộp hai gốc khác nhau trả true. Không gộp với hàng xóm chưa hoạt động rồi định loại nó sau; DSU cơ bản không tách lại được.

### 7.3. Các đỉnh bằng mức

Với điều kiện không vượt T, mọi đỉnh có mức bằng T phải được kích hoạt trước khi trả lời truy vấn ấy. Khi kích hoạt từng đỉnh trong cùng mức, chỉ gộp hàng xóm đã active. Đến khi cả nhóm mức đã được kích hoạt, mọi cạnh giữa các đỉnh đủ điều kiện đều đã được xét ít nhất một lần.

Nếu cần quan sát một tính chất ngay trong lúc xử lý nhóm bằng mức, phải xác định đề cho phép thấy trạng thái trung gian hay chỉ trạng thái sau cả nhóm. Không trả lời sớm một truy vấn về toàn bộ ngưỡng khi còn đỉnh cùng mức chưa được thêm.
## 8. Chỉ xóa cạnh: đảo thời gian thành chỉ thêm

Giả sử đồ thị ban đầu có một tập cạnh cố định. Các thao tác chỉ gồm xóa cạnh và hỏi liên thông hoặc số thành phần. DSU cơ bản không tách nhóm khi một cạnh bị xóa.

Nhưng nếu được đọc trước toàn bộ thao tác, có thể bắt đầu từ đồ thị **sau tất cả lần xóa**, rồi đi ngược:

```text
Một lần xóa có hiệu lực theo chiều thuận
<-> một lần thêm lại cạnh ấy theo chiều ngược.
```

Truy vấn không thay đổi đồ thị nên trả lời tại trạng thái tương ứng. Theo chiều ngược, ta chỉ thêm cạnh, phù hợp với DSU.

### 8.1. Không bắt đầu ngược từ đồ thị ban đầu

Nếu khởi tạo DSU bằng mọi cạnh ban đầu rồi đi ngược thêm lại các cạnh đã xóa, cấu trúc sẽ luôn biết những kết nối lẽ ra đã bị mất. Điểm xuất phát phải là đồ thị còn lại cuối chuỗi thao tác.

Các cạnh chưa bao giờ bị xóa phải được thêm vào DSU cuối ngay từ đầu. Chỉ bắt đầu bằng DSU rỗng rồi khôi phục các cạnh bị xóa sẽ bỏ mất những cạnh luôn tồn tại.

### 8.2. Trạng thái trước và sau một thao tác

Đánh số thao tác từ 0 đến q - 1. Gọi `G_t` là đồ thị sau khi thực hiện t thao tác đầu, nên G_0 là đồ thị ban đầu và G_q là đồ thị cuối.

Bất biến khi đang xét ngược thao tác t:

```text
Trước khi hoàn tác thao tác t, DSU biểu diễn G_(t+1).
Sau khi hoàn tác xong, DSU biểu diễn G_t.
```

- Với ASK hoặc COUNT, đồ thị không đổi: `G_t = G_(t+1)`. Có thể trả lời tại trạng thái đang có.
- Với CUT có hiệu lực, thêm lại cạnh để chuyển từ `G_(t+1)` về G_t.
- Với CUT không có hiệu lực, hai đồ thị bằng nhau, không thêm gì.

Không nói chung chung “đi ngược rồi trả lời trước hoặc sau đều được”. Phải xét thao tác có đổi trạng thái không và truy vấn gốc hỏi thời điểm nào. Trong quy định dưới đây, ASK là một thao tác riêng không thay đổi đồ thị nên không có sự khác biệt trước/sau chính ASK.

## 9. Cạnh song song và xóa lặp cần danh tính rõ ràng

### 9.1. Xóa bằng mã cạnh

Nếu có hai cạnh cùng nối u, v, xóa một cạnh không xóa cạnh còn lại. Gán mỗi cạnh ban đầu một id riêng để thao tác `CUT id` có nghĩa chính xác.

DSU không cần phân biệt hai bản sao khi chỉ gộp: cạnh thứ hai có thể không đổi phân hoạch. Nhưng bước xây đồ thị cuối và bước đảo xóa vẫn phải giữ đủ danh tính, vì bản sao còn lại có thể bảo toàn kết nối khi một bản bị xóa.

Không thay danh sách cạnh bằng một set các cặp đầu mút rồi coi hai cạnh song song là một nếu thao tác xóa của đề phân biệt theo id.

### 9.2. Một lệnh xóa lặp có thể là thao tác không đổi

Trong quy định minh họa, CUT một cạnh đã không còn tồn tại thì không làm gì. Ví dụ:

```text
CUT e
CUT e
```

Chỉ CUT đầu tiên có hiệu lực. Khi đi ngược, không được thêm e ở cả hai lần:

- Tới CUT thứ hai, cạnh vẫn phải đang vắng mặt vì theo chiều thuận nó đã bị xóa trước đó.
- Tới CUT đầu tiên, mới khôi phục cạnh về trạng thái trước lần xóa thật.

Một cách rõ ràng là đọc thao tác theo chiều thuận với bảng `activeEdge[id]` và lưu một cờ effective cho mỗi CUT. Cờ ấy nói lệnh có đổi trạng thái ở thời điểm nó xuất hiện hay không.

### 9.3. Vì sao đánh dấu “cạnh từng bị xóa” chưa đủ?

Một cờ cuối cho biết cạnh còn ở G_q hay không đủ để xây đồ thị cuối, nhưng không phân biệt CUT nào trong nhiều lần là lần có hiệu lực. Nếu khi đi ngược cứ gặp một CUT là thêm lại, cạnh sẽ được khôi phục quá sớm.

Có thể dùng một bộ đếm theo một mô hình xóa khác được chứng minh phù hợp. Tuy nhiên, đừng trộn ý nghĩa “xóa id nếu còn” với ý nghĩa “giảm một bản sao của cặp đầu mút” hoặc một mô hình nhiều yêu cầu xóa đang treo.

Nếu đề bảo đảm mỗi cạnh chỉ bị xóa tối đa một lần, cờ effective là không cần thiết về mặt dữ liệu. Mã minh họa vẫn xử lý lặp vì quy định đã cho phép và muốn làm rõ sự khác nhau giữa lệnh xuất hiện với thay đổi thật của đồ thị.

## 10. C++17: liên thông khi đồ thị chỉ mất cạnh

### 10.1. Quy định

Đầu vào:

```text
n m q
m dòng u v, cạnh có id từ 1 đến m theo thứ tự đọc
q thao tác trong các dạng CUT id, ASK u v, COUNT
```

Mọi cạnh ban đầu đều hoạt động. CUT xóa đúng cạnh mang id nếu nó còn; xóa một id đã bị xóa không làm gì. ASK in YES/NO cho liên thông hiện tại, COUNT in số thành phần hiện tại.

Giới hạn:

```text
1 <= n <= 200000
0 <= m, q <= 200000
Đỉnh trong 1..n; id cạnh hợp lệ trong 1..m.
Cho phép cạnh song song và cạnh khuyên.
Nếu m = 0 thì không có CUT.
Không có thao tác thêm cạnh theo chiều thuận.
```

### 10.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
using namespace std;

class DSU {
    vector<int> parent, size;
    int components;

public:
    explicit DSU(int n) : parent(n), size(n, 1), components(n) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) {
        int root = x;
        while (parent[root] != root) root = parent[root];
        while (parent[x] != x) {
            int next = parent[x];
            parent[x] = root;
            x = next;
        }
        return root;
    }

    bool unite(int x, int y) {
        int a = find(x), b = find(y);
        if (a == b) return false;
        if (size[a] < size[b]) swap(a, b);
        parent[b] = a;
        size[a] += size[b];
        --components;
        return true;
    }

    bool same(int x, int y) {
        return find(x) == find(y);
    }

    int count() const {
        return components;
    }
};

struct Edge {
    int u, v;
};

struct Operation {
    // C: CUT, A: ASK, N: COUNT.
    char type = 'N';
    int edge = -1;
    int u = -1, v = -1;
    bool effective = false;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;
    vector<Edge> edges(m);
    for (auto &edge : edges) {
        cin >> edge.u >> edge.v;
        --edge.u;
        --edge.v;
    }

    vector<char> activeEdge(m, true);
    vector<Operation> operations(q);
    for (int i = 0; i < q; ++i) {
        string type;
        cin >> type;
        if (type == "CUT") {
            int id;
            cin >> id;
            --id;
            operations[i].type = 'C';
            operations[i].edge = id;
            operations[i].effective = activeEdge[id];
            activeEdge[id] = false;
        } else if (type == "ASK") {
            int u, v;
            cin >> u >> v;
            operations[i].type = 'A';
            operations[i].u = u - 1;
            operations[i].v = v - 1;
        } else {
            // Dau vao bao dam truong hop con lai la COUNT.
            operations[i].type = 'N';
        }
    }

    DSU dsu(n);
    for (int id = 0; id < m; ++id) {
        if (activeEdge[id]) {
            dsu.unite(edges[id].u, edges[id].v);
        }
    }

    vector<string> answer(q);
    for (int i = q - 1; i >= 0; --i) {
        const Operation &op = operations[i];
        if (op.type == 'A') {
            answer[i] = dsu.same(op.u, op.v) ? "YES" : "NO";
        } else if (op.type == 'N') {
            answer[i] = to_string(dsu.count());
        } else if (op.effective) {
            const Edge &edge = edges[op.edge];
            dsu.unite(edge.u, edge.v);
        }
    }

    for (const string &line : answer) {
        if (!line.empty()) cout << line << '\n';
    }
}
```

Mỗi câu trả lời được lưu tại chỉ số thao tác gốc, nên chỉ cần duyệt answer theo chiều thuận để xuất đúng thứ tự. Các ô ứng với CUT để rỗng và không in.

Biến i của vòng ngược có dấu. Nếu q bằng 0, nó bắt đầu -1 và vòng không chạy. Không dùng một biến không dấu với điều kiện i lớn hơn hoặc bằng 0 để mong dừng sau khi đã qua đầu mảng.
### 10.3. Ví dụ có cạnh song song và CUT lặp

Đầu vào:

```text
4 4 10
1 2
1 2
2 3
3 4
COUNT
CUT 1
ASK 1 3
CUT 2
ASK 1 3
CUT 2
COUNT
CUT 3
ASK 2 4
COUNT
```

Hai cạnh đầu có cùng đầu mút nhưng khác id. Đầu ra cần có:

```text
1
YES
NO
2
NO
3
```

Theo chiều thuận:

| Sau thao tác | Các cạnh còn hoạt động theo id | Các thành phần |
|---|---|---|
| Ban đầu | 1, 2, 3, 4 | `{1,2,3,4}` |
| CUT 1 | 2, 3, 4 | `{1,2,3,4}` |
| CUT 2 lần đầu | 3, 4 | `{1}`, `{2,3,4}` |
| CUT 2 lần sau | 3, 4 | `{1}`, `{2,3,4}` |
| CUT 3 | 4 | `{1}`, `{2}`, `{3,4}` |

Đồ thị cuối chỉ có cạnh id 4. Khi đi ngược, CUT 3 khôi phục cạnh 2--3. CUT 2 lần sau là thao tác không có hiệu lực, nên chưa khôi phục cạnh 1--2 ở đó. Vì vậy ASK 1 3 nằm sau lần xóa đầu nhưng trước lần xóa lặp vẫn nhận NO.

Đến CUT 2 lần đầu mới khôi phục cạnh id 2, nối lại đỉnh 1. Khi hoàn tác CUT 1, thêm cạnh id 1 không đổi phân hoạch vì id 2 đã nối cùng hai đầu; điều đó hoàn toàn đúng cho đa đồ thị đang xét.

### 10.4. Chứng minh

Sau lúc đọc toàn bộ thao tác, activeEdge đúng bằng trạng thái tồn tại của từng cạnh ở G_q. Gộp tất cả các cạnh active tạo đúng thành phần của đồ thị cuối, nên bất biến ngược đúng ở điểm bắt đầu.

Giả sử DSU đang đúng với `G_(t+1)`. Nếu thao tác t là truy vấn hoặc CUT không hiệu lực, đồ thị G_t bằng `G_(t+1)`, nên không cần đổi DSU. Nếu CUT có hiệu lực, G_t có thêm đúng cạnh mang id ấy; unite hai đầu cập nhật đúng phân hoạch khi thêm cạnh trở lại.

Vì vậy sau mỗi lần hoàn tác, DSU đúng với G_t. Ở mỗi ASK hoặc COUNT, hai đồ thị trước và sau thao tác bằng nhau, nên kết quả được lưu là đúng trạng thái thời gian mà đề yêu cầu. Xuất theo chỉ số thao tác gốc bảo toàn thứ tự câu trả lời.

### 10.5. Chi phí

Mỗi cạnh ban đầu thuộc đúng một trong hai nhóm:

- Còn ở đồ thị cuối: được thêm trong bước khởi tạo DSU.
- Bị xóa có hiệu lực đúng một lần: được thêm lại khi hoàn tác lần CUT ấy.

Vì chiều thuận không có thêm lại, tổng số lần thử unite ở hai bước này bằng m. Các CUT lặp không tạo thao tác gộp bổ sung. Cạnh song song hoặc khuyên vẫn có thể tạo unite thất bại, nhưng được tính trong m lần thử.

Ngoài O(n) khởi tạo, đọc và lưu dữ liệu O(m + q), phần DSU có chi phí khấu hao `O((m + q) * alpha(n))`. Bộ nhớ `O(n + m + q)` cho DSU, cạnh, cờ tồn tại, thao tác và kết quả.

Offline cần giữ thao tác để đi ngược. Nếu bài yêu cầu trả lời tương tác ngay mà không cho biết tương lai, không thể dùng chương trình này như một lời giải online.

## 11. Giữ thông tin cấp nhóm khi xử lý offline

Thay đổi thứ tự xử lý không làm mất khả năng giữ size, tổng trọng số hoặc các thống kê khác tại gốc, miễn chúng mô tả đúng trạng thái mà DSU đang đại diện.

### 11.1. Kích thước và số thành phần

Khi gộp hai gốc khác nhau:

```text
size[gốc mới] = size[gốc thứ nhất] + size[gốc thứ hai].
components giảm 1.
```

Một truy vấn SIZE u theo ngưỡng hoặc theo thời gian ngược chỉ cần lấy size tại find(u) ở đúng trạng thái của truy vấn. Không đọc size[u] nếu u có thể không phải gốc.

Cạnh đã có hai đầu cùng nhóm không tăng size và không giảm components. Tuy nhiên, nếu đề còn hỏi số cạnh hoặc số chu trình, cạnh ấy vẫn có thể cần cập nhật các thống kê riêng. Unite trả false chỉ nói phân hoạch không đổi.

### 11.2. Số cặp vừa trở nên liên thông

Gộp hai thành phần kích thước a, b tạo đúng a*b cặp hai đỉnh khác nhau mới cùng nhóm. Có thể duy trì:

```text
connectedPairs += a*b
```

ở mỗi lần gộp thành công, khởi tạo 0 khi mọi đỉnh riêng lẻ. Tổng số cặp chưa liên thông là:

```text
n*(n - 1)/2 - connectedPairs.
```

Dùng số nguyên 64 bit và chuyển kiểu trước phép nhân, chẳng hạn `1LL*a*b`. Với n bằng 200000, tổng số cặp có thể tới 19999900000, vượt int 32 bit có dấu.

Trong chương trình đảo thời gian, nếu muốn duy trì thống kê này, phải cộng cả các gộp của đồ thị cuối trước khi bắt đầu hoàn tác. Không khởi tạo connectedPairs bằng 0 sau khi đã gộp nhiều cạnh của G_q rồi chỉ tính các cạnh phục hồi.

### 11.3. Số cặp bị tách khi xóa

Giả sử một CUT có hiệu lực theo chiều thuận. Khi hoàn tác nó, nếu unite nối hai nhóm kích thước a, b, chính a*b là số cặp bị mất liên thông bởi lần xóa gốc.

Nếu hai đầu đã cùng nhóm trước khi phục hồi, có đường thay thế trong đồ thị sau xóa; cạnh gốc bị xóa không làm mất liên thông của cặp nào, nên số cặp bị tách là 0.

Lập luận này dùng trạng thái đúng theo thời gian. Không lấy kích thước hai nhóm ở đồ thị ban đầu để suy số cặp bị tách bởi một lần xóa xuất hiện sau nhiều thay đổi.

### 11.4. Tổng, min và nhãn xuất ra

Với trọng số đỉnh cố định, tổng của nhóm có thể cộng khi gộp. Nhãn nhỏ nhất lấy min của hai nhóm. Thông tin phải nằm tại gốc được chọn sau cân bằng, không nhất thiết tại gốc có nhãn nhỏ hơn.

Nếu đề yêu cầu xuất danh sách nhóm cho nhiều ngưỡng hoặc nhiều thời điểm, bản thân lượng đầu ra có thể lớn. DSU trả lời cùng nhóm nhanh không có nghĩa có thể xuất mọi thành viên của mọi nhóm ở mọi truy vấn trong thời gian gần hằng số.

Cần cộng công việc liệt kê, sắp xếp và dung lượng lưu kết quả theo đúng yêu cầu. Không để cận thao tác find che mất cận đầu ra của bài.

## 12. Khi offline đơn giản chưa đủ

### 12.1. Cả thêm và xóa xen kẽ

Theo chiều thuận có cả ADD và CUT, đảo thời gian biến CUT thành ADD nhưng ADD lại thành CUT. Chuỗi ngược vẫn chứa thao tác tách, nên DSU thường chưa giải được chỉ bằng một lần đảo.

Ví dụ:

```text
ADD e
ASK ...
CUT e
ASK ...
```

Đi ngược cần phục hồi e khi qua CUT rồi lại loại e khi qua ADD. Một cấu trúc chỉ có unite không tự bỏ được hiệu lực của lần gộp trước.

Một hướng chuyên biệt là xác định mỗi khoảng thời gian cạnh tồn tại, phân phối các cạnh vào một cấu trúc trên trục thời gian, rồi dùng DSU rollback khi đi vào và ra các nhánh. Đó là thuật toán khác với hai chương trình trong bài và cần chứng minh riêng về khoảng tồn tại, lưu lịch sử, hoàn tác và độ phức tạp.

### 12.2. Rollback không dùng nguyên nén đường đi tùy ý

Nén đường đi sửa nhiều parent ngay trong find. Nếu chỉ lưu một bản ghi thay đổi cho lần unite rồi bỏ qua các phép nén xảy ra sau đó, hoàn tác sẽ không khôi phục đúng trạng thái cũ.

Một DSU rollback phổ biến dùng gộp theo kích thước hoặc rank, không nén đường đi, và lưu những trường bị đổi để phục hồi. Khi đó find có cận theo độ sâu O(log n), còn lịch sử được quản lý theo điểm chụp phù hợp.

Không gọi rollback là phép đặt cha của một đỉnh về chính nó. Gốc kỹ thuật có thể đã đổi, size và số nhóm cũng thay đổi, và nhiều nhánh thời gian cần trở về đúng trạng thái trước khi đi tiếp.

### 12.3. Có hướng và đường đi ngắn nhất

Unite hai đầu mọi cạnh có hướng chỉ xét kết nối khi bỏ hướng. Nó không trả lời có đường đi đúng hướng và không tự tìm thành phần liên thông mạnh.

Trong bài ngưỡng, DSU kiểm tra có đường chỉ dùng cạnh đủ điều kiện. Nó không tính khoảng cách ngắn nhất hoặc tổng trọng số đường. Ví dụ đường gồm ba cạnh đều có trọng số 5 hợp lệ ở T bằng 5, dù tổng của chúng bằng 15.

Muốn hỏi tổng chi phí không vượt T, quan hệ không còn chỉ là “giữ những cạnh riêng lẻ không vượt T rồi hỏi liên thông”. Phải chọn mô hình đường đi theo đúng mục tiêu mới.

### 12.4. Các truy vấn ảnh hưởng dữ liệu tương lai

Nếu thông số của thao tác sau được mã hóa bằng đáp án trước, không thể luôn đọc trước toàn bộ truy vấn rõ nghĩa để sắp lại. Nếu người dùng hoặc hệ thống tương tác chọn thao tác tiếp theo dựa trên câu trả lời, quyền offline cũng không tự có.

Cần đọc quy định đầu vào và thời điểm phải trả kết quả. Hai lời giải offline trong bài dựa vào việc toàn bộ dữ liệu đã có sẵn, không có sự phụ thuộc tương tác như vậy.

### 12.5. Ghép nhóm không có nghĩa chọn nhóm tối ưu

DSU duy trì bao đóng của những quan hệ đã quyết định gộp. Nếu đề yêu cầu chọn một số quan hệ để tối ưu chi phí, giới hạn kích thước nhóm hoặc tránh một kiểu xung đột, quyết định cạnh nào được chọn có thể cần một thuật toán riêng.

Trong Kruskal, DSU kiểm tra hai đầu có cùng nhóm và gộp khi chọn cạnh; tính tối ưu cây khung còn dựa trên việc xét cạnh theo trọng số và chứng minh tham lam. Bản thân union by size không chọn cạnh rẻ, nó chỉ chọn cách nối cây cha để thao tác nhanh.
## 13. Quy trình xây dựng một lời giải DSU offline

### Bước 1: Chốt đối tượng và quan hệ

Một phần tử DSU là đỉnh, tài khoản, khóa hay ô đã kích hoạt? Cùng nhóm nghĩa là nối qua một chuỗi quan hệ hay mọi cặp đều trực tiếp thỏa điều kiện? Các đối tượng cô lập có phải được đếm không?

Viết bất biến “cùng gốc khi và chỉ khi...” trước khi cài đặt. Nó giúp nhận ra một mô hình gộp quá rộng hoặc bỏ mất đối tượng ngay từ đầu.

### Bước 2: Tìm một trục chỉ gộp

Có thể là thời gian thêm cạnh, ngưỡng trọng số tăng, mức kích hoạt tăng hoặc thời gian đảo của một chuỗi chỉ xóa. Chứng minh tập kết nối được phép mở rộng theo trục ấy.

Nếu trạng thái vẫn có lúc cần tách sau khi đổi thứ tự, DSU cơ bản chưa đủ. Không cố tiếp tục chỉ vì đã sắp dữ liệu theo một khóa nào đó.

### Bước 3: Xác định trạng thái bắt đầu

Với ngưỡng cạnh, mọi đỉnh đã tồn tại nhưng chưa có cạnh nào được thêm vào trước khi quét. Với đảo xóa, phải dựng đồ thị cuối. Với kích hoạt ô, phần tử chưa active không thuộc miền truy vấn hợp lệ dù đã có một gốc kỹ thuật.

Khởi tạo cùng một lớp DSU không có nghĩa ba bài có cùng trạng thái logic ban đầu.

### Bước 4: Viết thứ tự cập nhật và trả lời

Chốt dấu `<` hay `<=` của ngưỡng, cách xử lý cùng mức, và trạng thái trước hoặc sau mỗi thao tác thời gian. Khi đi ngược, dùng ký hiệu G_t để tránh suy bằng trực giác mơ hồ.

### Bước 5: Quản lý danh tính và tính trùng

Mã cạnh phân biệt các cạnh song song; cờ effective phân biệt lệnh xóa với lần thay đổi thật. Với nhóm thuộc tính, các khóa lặp không tạo đối tượng mới nếu đề chỉ xét sự có mặt của khóa.

Không để một cấu trúc set tự quyết định thay đề rằng hai bản ghi giống đầu mút hoặc giống giá trị là cùng một đối tượng.

### Bước 6: Giữ liên hệ với đầu ra gốc

Lưu index của mỗi truy vấn khi sắp theo ngưỡng, hoặc ghi kết quả vào vị trí thao tác gốc khi đi ngược. Nếu chỉ lưu kết quả theo thứ tự xử lý mới, cần một phép sắp hoặc đảo lại đúng theo cách chúng được tạo.

### Bước 7: Kiểm tra metadata và cận số

Size, số nhóm và số cặp cần cập nhật đúng cả ở trạng thái khởi tạo offline. Chỉ gộp size và giảm số nhóm khi hai gốc khác nhau. Với tích kích thước, dùng kiểu rộng trước phép nhân.

### Bước 8: Phân tích toàn lời giải

Ngoài chi phí find/unite, cộng đọc dữ liệu, ánh xạ nhãn, sắp xếp, lưu thao tác và xuất danh sách. Nếu dùng map theo khóa chuỗi, chi phí so sánh hoặc băm chuỗi cũng có thể phụ thuộc độ dài khóa; không gộp mọi việc ấy vào alpha(n).

## 14. Bộ kiểm thử theo từng mô hình

Các kết quả sau là giá trị đối chiếu theo định nghĩa bài, không phải báo cáo đã chạy mã.

### 14.1. Truy vấn ngưỡng

| Đồ thị hoặc truy vấn | Kết quả cần có | Điều được kiểm tra |
|---|---|---|
| n bằng 3, không cạnh; hỏi 1 với 2 | NO ở mọi T | Không tự nối các đỉnh |
| Không cạnh; hỏi 2 với 2 | YES | Tự liên thông khi đỉnh luôn tồn tại |
| Một cạnh 1--2 trọng số 5; T bằng 4 | NO | Không thêm cạnh quá ngưỡng |
| Cùng cạnh; T bằng 5 | YES | Dấu không vượt và thứ tự khi bằng |
| Cạnh 1--2 trọng số -3; T bằng -4 | NO | Ngưỡng âm vẫn so đúng |
| Cùng cạnh; T bằng -3 | YES | Không tự đặt cận ngưỡng thấp nhất bằng 0 |
| Đường 1--2--3, hai cạnh trọng số 5; T bằng 5 | 1 với 3 là YES | Giới hạn từng cạnh, không phải tổng đường |
| Một cạnh 1--2; đỉnh 3 cô lập | SIZE 3 là 1 nếu có truy vấn size | Không bỏ đỉnh không xuất hiện trong cạnh |

Cho các truy vấn ngưỡng theo thứ tự cao, thấp, cao để kiểm tra việc lưu chỉ số gốc. Nếu chỉ thử ngưỡng đã tăng sẵn, lỗi in theo thứ tự sắp có thể không lộ.

Thêm nhiều cạnh và truy vấn cùng giá trị 5. Câu trả lời ở T bằng 5 phải phản ánh mọi cạnh có trọng số 5, không chỉ những cạnh tình cờ đứng trước truy vấn trong một danh sách sự kiện chưa phá hòa.

### 14.2. Đảo xóa với một đường và một chu trình

Với đường 1--2--3:

```text
ASK 1 3 -> YES
CUT cạnh 2--3
ASK 1 3 -> NO
COUNT -> 2.
```

Với tam giác 1--2--3--1, xóa riêng cạnh 1--2 vẫn còn đường qua đỉnh 3, nên ASK 1 2 là YES và COUNT bằng 1.

Hai ca này kiểm tra việc thêm lại cạnh trong chiều ngược có thực sự gộp hai nhóm không. Không giảm số thành phần chỉ vì đã gặp một lệnh phục hồi: chỉ unite thành công mới giảm.

### 14.3. Cạnh song song

Ban đầu có hai cạnh id 1, 2 cùng nối 1--2:

```text
CUT 1
ASK 1 2 -> YES
CUT 2
ASK 1 2 -> NO.
```

Nếu gộp hai cạnh đầu vào thành một phần tử theo cặp đầu mút rồi xóa nó ở CUT 1, câu hỏi đầu sẽ bị trả sai. Mỗi id có trạng thái tồn tại riêng dù DSU chỉ cần một kết nối giữa hai thành phần.

### 14.4. Xóa lặp

Ban đầu có đúng một cạnh id 1 nối 1--2:

```text
CUT 1
ASK 1 2 -> NO
CUT 1
ASK 1 2 -> NO.
```

Đi ngược, ASK cuối thấy đồ thị rỗng. CUT thứ hai không có hiệu lực, nên ASK trước nó vẫn phải thấy đồ thị rỗng. Chỉ sau khi hoàn tác CUT đầu tiên mới có lại cạnh.

Nếu thêm lại cạnh ở cả hai CUT, chương trình có thể trả YES cho ASK đầu, sai trạng thái thời gian. Đây là ca tối giản để kiểm tra cờ effective của chương trình chính.

### 14.5. Cạnh không bao giờ bị xóa

Ban đầu có cạnh 1--2 và cạnh 2--3, chỉ cạnh 2--3 bị xóa. Sau xóa:

```text
ASK 1 2 -> YES
ASK 1 3 -> NO.
```

Đồ thị cuối phải chứa cạnh 1--2 ngay từ bước dựng ban đầu của chiều ngược. Nếu bắt đầu DSU rỗng và chỉ thêm những cạnh được hoàn tác, ASK 1 2 có thể sai.

### 14.6. Kích hoạt đỉnh

Hai ô kề nhau có mức 2 và 5, chỉ ô có mức không vượt T được dùng. Ở T bằng 2, ô thứ nhất hoạt động, ô thứ hai chưa. Hỏi hai ô nối nhau phải NO; hỏi ô thứ hai với chính nó cũng không được coi là một kết nối giữa các ô hoạt động nếu quy định truy vấn yêu cầu cả hai đầu được phép dùng.

Ở T bằng 5, cả hai hoạt động và được gộp, số thành phần hoạt động là 1. Khi T thấp hơn 2, số thành phần hoạt động là 0, không phải số ô của lưới.

### 14.7. Ghép nhóm và ràng buộc

Các dòng nhóm `{1,2}`, `{2,3}`, `{4}` phải tạo hai thành phần `{1,2,3}` và `{4}`. Các dòng nhóm xuất hiện theo thứ tự khác vẫn cho cùng phân hoạch cuối.

Với ràng buộc x khác z, x bằng y, y bằng z, hệ phải bị báo mâu thuẫn sau khi gộp đủ các bằng nhau. Đổi thứ tự ba dòng không làm đổi kết quả của bài kiểm tra toàn hệ tĩnh.

## 15. Đối chiếu bằng BFS trực tiếp

### 15.1. Cho bài ngưỡng

Với n, m, q nhỏ, mỗi truy vấn tạo một đồ thị chỉ chứa các cạnh thỏa đúng điều kiện trọng số, rồi BFS từ u để kiểm tra v.

Bản đối chiếu không sắp các truy vấn và không chia sẻ trạng thái DSU, nên giúp phát hiện các lỗi về thứ tự offline. So mọi câu trả lời theo index gốc.

Nếu sai, ghi lại truy vấn, tập id cạnh đủ điều kiện, các nhóm BFS và các cạnh DSU đã thêm tới thời điểm đó. Kiểm tra xem sai do quan hệ `<`/`<=`, do con trỏ cạnh hay do phục hồi thứ tự kết quả.

### 15.2. Cho bài xóa cạnh

Giữ một bảng active theo id và mô phỏng các thao tác từ trái sang phải. CUT đặt false nếu đang true. Ở mỗi ASK hoặc COUNT, dựng danh sách kề từ đúng các id active rồi BFS để tính thành phần.

Giữ cả hai cạnh song song trong trạng thái theo id. Khi dựng danh sách kề để BFS, có thể các bản sao không đổi khả đạt, nhưng việc quyết định cạnh nào còn tồn tại phải đúng từng id.

So từng truy vấn sau từng tiền tố thao tác với bản đảo thời gian. Nếu chỉ so đáp án cuối, có thể bỏ qua một lỗi khôi phục cạnh quá sớm ở giữa chuỗi.

### 15.3. Kiểm tra nội bộ DSU

Trên dữ liệu nhỏ, có thể đếm lại số đỉnh tìm về từng gốc và xác nhận:

```text
Số gốc = số thành phần đang duy trì.
Tổng size qua các gốc = n, nếu mọi đỉnh luôn tồn tại logic.
Size của mỗi gốc bằng số đỉnh có cùng find.
```

Với bài kích hoạt, n ở bất biến DSU kỹ thuật vẫn là số phần tử cấp phát, nhưng số nhóm hoạt động cần kiểm tra riêng trên tập active. Không trộn hai đại lượng này.

Nếu một lần find có nén làm số thành phần thay đổi, lỗi nằm ở cập nhật dữ liệu chứ không phải ý nghĩa liên thông. Nén chỉ đổi đường cha trong cùng cây.

### 15.4. Các quan hệ giúp thử thêm

Theo ngưỡng không vượt T, khi tăng T, một cặp đã liên thông không thể mất liên thông. Số thành phần của đồ thị cạnh không tăng.

Theo chiều thuận chỉ xóa cạnh, một cặp đã mất liên thông không thể tự nối lại, và số thành phần không giảm. Theo chiều ngược, các quan hệ đổi về dạng chỉ gộp.

Hoán vị truy vấn ngưỡng không đổi kết quả của từng bộ `(u,v,T)`, chỉ đổi nơi cần xuất. Hoán vị các thao tác thời gian có thể đổi câu trả lời, vì chúng mô tả một lịch sử khác.

Với ghép nhóm theo quan hệ tĩnh, lặp lại một quan hệ cùng nhóm không đổi phân hoạch. Nhưng với lịch sử xóa cạnh theo id, hai cạnh cùng đầu mút vẫn có thể là hai đối tượng riêng. Mỗi tính chất kiểm tra phải bám đúng danh tính và quy tắc thao tác của bài đang giải.
## 16. Những lỗi phổ biến và cách đọc phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng xử lý |
|---|---|---|
| Sai khi trọng số bằng ngưỡng | Dấu so sánh hoặc thứ tự sự kiện khi hòa sai | Chốt điều kiện < hay <= và thời điểm trả lời |
| Kết quả đúng nhưng in sai dòng | Mất index gốc sau sắp hoặc đảo thời gian | Gắn truy vấn với vị trí đầu ra ban đầu |
| Ngưỡng nhỏ thấy cạnh của ngưỡng lớn | Xử lý truy vấn chưa sắp hoặc dùng chung DSU theo thứ tự không chỉ gộp | Tạo trục xử lý đơn điệu đúng |
| Truy vấn xóa luôn thấy đồ thị ban đầu | Khởi tạo ngược bằng mọi cạnh ban đầu | Chỉ thêm những cạnh còn sống ở cuối trước lượt ngược |
| Mất những kết nối không bao giờ bị xóa | Bắt đầu ngược từ DSU rỗng | Dựng đủ đồ thị cuối trước khi hoàn tác |
| Xóa một cạnh song song làm tách sớm | Gộp danh tính cạnh theo đầu mút | Giữ trạng thái tồn tại của từng id |
| ASK giữa hai CUT lặp nhận YES sai | Hoàn tác cả lệnh xóa không hiệu lực | Lưu effective theo chiều thuận |
| COUNT giảm khi phục hồi cạnh khuyên hoặc đường vòng | Giảm theo số cạnh phục hồi | Chỉ giảm khi hai gốc khác nhau |
| Ô chưa hoạt động vẫn liên thông với chính nó | Dùng same mà bỏ điều kiện active | Kiểm tra miền đỉnh hợp lệ của truy vấn |
| Ghép nhóm nhiều hơn yêu cầu | Đề cần quan hệ trực tiếp hoặc mọi cặp, nhưng dùng bao đóng liên thông | Xem lại ý nghĩa nhóm trước khi gộp |
| Size trả số khóa thay vì số tài khoản | Mỗi phần tử DSU biểu diễn sai loại đối tượng cho câu hỏi | Chọn đối tượng hoặc metadata đúng nghĩa |
| Số cặp sai ở dữ liệu lớn | Tích hai kích thước thực hiện trên int | Đưa toán hạng về kiểu đủ rộng trước phép nhân |

### 16.1. Wrong Answer

Tìm truy vấn đầu tiên khác bản BFS. Với ngưỡng, liệt kê cạnh nào được phép ở đúng T. Với thời gian, liệt kê các id cạnh hoạt động ở đúng tiền tố thao tác. Nếu tập cạnh đã sai, ưu tiên sửa tổ chức offline trước khi sửa find.

Nếu tập cạnh đúng mà phân hoạch sai, kiểm tra unite có tìm gốc và chỉ nối hai gốc khác nhau không. Nếu same đúng nhưng COUNT hoặc SIZE sai, tập trung vào metadata, khởi tạo và nhánh gộp thất bại.

Không thay mọi CUT bằng một lần unite khi đi ngược chỉ vì đầu ra mẫu chưa có xóa lặp. Miền thao tác đã cho phép no-op thì chứng minh và mã phải giữ đúng trường hợp ấy.

### 16.2. Time Limit Exceeded

Kiểm tra có xây lại DSU hoặc chạy BFS cho từng truy vấn ở bản nộp không. Cách ngưỡng chuẩn chỉ quét cạnh một lần sau sắp; cách đảo xóa chuẩn chỉ phục hồi mỗi cạnh bị xóa thật một lần.

Với ghép nhóm theo một khóa chung, tránh nối mọi cặp đối tượng có cùng khóa nếu một chủ sở hữu đủ tạo cùng liên thông. Với danh sách k thành viên cùng nhóm, k - 1 quan hệ hình sao đủ, không cần k(k - 1)/2 cặp.

Cộng cả thời gian sắp xếp, đọc dữ liệu và ánh xạ nhãn. Một lớp DSU nhanh không làm việc lưu hoặc sắp hàng triệu khóa chuỗi trở thành miễn phí.

### 16.3. Memory Limit Exceeded

Offline thường giữ cạnh, thao tác và kết quả, không chỉ hai mảng parent và size. Nếu bài chỉ hỏi liên thông và không cần đường đi, không nhất thiết giữ thêm cả danh sách kề trong lời giải chính.

BFS đối chiếu chỉ cần cho các ca nhỏ lúc tự kiểm tra. Nếu đề có nhiều bộ dữ liệu, làm mới và giải phóng hoặc tái sử dụng vùng nhớ theo thiết kế; không giữ lịch sử mọi bộ một cách không cần thiết.

Nếu nhãn lớn, ánh xạ sang chỉ số liên tiếp có thể tránh cấp phát tới nhãn lớn nhất. Vẫn phải tính đủ những đối tượng đã tồn tại theo đề, kể cả khi không có cạnh chứa chúng.

### 16.4. Runtime Error

Kiểm tra mã cạnh CUT có được chuyển từ 1 về 0 đúng một lần, chỉ số đỉnh có đúng miền và vòng ngược có dùng biến có dấu thích hợp không. Với m bằng 0, miền đầu vào không có CUT; không tự truy cập một cạnh mặc định.

Nếu dùng rank hoặc size để cân bằng, không trộn hai cách diễn giải giá trị gốc. Nếu viết DSU rollback cho một biến thể lớn hơn, không giữ nén đường đi mà thiếu lịch sử cho các phép sửa cha ấy.

## 17. Bài tập tự kiểm tra

### Câu 1

Có các dòng nhóm `{1,2,3}`, `{3,4}`, `{5}`. Sau khi gộp hết, có những nhóm nào? Vì sao dòng ba thành viên đầu chỉ cần hai lần unite thay vì ba cặp đầy đủ?

### Câu 2

Ba tài khoản lần lượt có khóa `{x}`, `{x,y}`, `{y}`. Theo quy tắc chia sẻ khóa rồi truyền quan hệ qua chuỗi, có bao nhiêu nhóm? Giá trị owner[x] có cần đổi thành gốc mới sau mỗi lần gộp không?

### Câu 3

Có hai cạnh 1--2 và 2--3 đều trọng số 5. Truy vấn 1 với 3 ở ngưỡng không vượt 5 có kết quả gì? Nếu đổi thành trọng số nhỏ hơn 5 thì sao? Tổng trọng số đường bằng 10 có ảnh hưởng câu hỏi đầu không?

### Câu 4

Đồ thị ban đầu là đường 1--2--3. Chỉ cạnh 2--3 bị xóa. Trong cách đảo thời gian, DSU khởi tạo phải chứa cạnh nào? Vì sao không bắt đầu từ cả hai cạnh hoặc từ rỗng?

### Câu 5

Ban đầu chỉ có cạnh id 1 nối 1--2. Các thao tác là CUT 1, ASK 1 2, CUT 1, ASK 1 2. Hãy cho hai kết quả và chỉ rõ thời điểm khôi phục cạnh khi đi ngược.

### Câu 6

Có hai cạnh song song id 1, 2 nối 1--2. Sau CUT 1, hai đỉnh còn liên thông không? Nếu CUT theo id, vì sao một cờ hoạt động cho riêng cặp đầu mút chưa mô tả đủ trạng thái?

### Câu 7

Khi phục hồi một cạnh trong chiều ngược, hai thành phần có kích thước 3 và 4. Có bao nhiêu cặp vừa nối lại, và số ấy nói gì về lần xóa ở chiều thuận? Nếu hai đầu đã cùng gốc thì sao?

### Câu 8

Vì sao đảo thời gian không tự giải bài có cả ADD và CUT xen kẽ? Một kỹ thuật cần hoàn tác có thể dùng nguyên find nén đường đi mà chỉ lưu một thay đổi của unite không?

## 18. Đáp án tự đối chiếu

### Câu 1

Có hai nhóm `{1,2,3,4}` và `{5}`. Nối 1--2 và 1--3 đã làm ba thành viên cùng nhóm; cạnh 2--3 chỉ bổ sung một quan hệ dư về liên thông. Dòng `{3,4}` nhập 4 vào nhóm đầu qua thành viên 3 chung.

### Câu 2

Cả ba tài khoản cùng một nhóm: tài khoản thứ nhất nối với thứ hai qua x, tài khoản thứ hai nối với thứ ba qua y. Owner chỉ cần giữ một chỉ số tài khoản hợp lệ đã có khóa; unite sẽ tự find gốc hiện tại của chỉ số ấy. Không cần sửa mọi owner sau khi gộp.

### Câu 3

Điều kiện không vượt 5 cho YES vì cả hai cạnh đều được phép. Điều kiện nhỏ hơn 5 cho NO vì chưa được dùng cạnh nào. Tổng đường bằng 10 không ảnh hưởng câu hỏi giới hạn từng cạnh; đây không phải truy vấn tổng chi phí đường không vượt 5.

### Câu 4

Đồ thị cuối còn cạnh 1--2, nên DSU khởi tạo từ cạnh ấy. Nếu khởi tạo cả hai, truy vấn sau xóa sẽ nhìn thấy cạnh đã mất. Nếu khởi tạo rỗng, các truy vấn theo chiều ngược chưa hoàn tác cạnh nào có thể bỏ mất kết nối 1--2 vốn luôn tồn tại.

### Câu 5

Cả hai ASK trả NO. Đi ngược bắt đầu từ không có cạnh, trả ASK cuối; bỏ qua CUT thứ hai vì nó không hiệu lực; trả ASK trước cũng NO; cuối cùng mới thêm cạnh khi hoàn tác CUT đầu tiên. Không được thêm nó ở lệnh CUT xuất hiện sau theo chiều thuận.

### Câu 6

Vẫn liên thông qua cạnh id 2. Cờ theo cặp chỉ cho biết có hay không có một kết nối cùng đầu mút, nhưng không nói id nào còn tồn tại và lần CUT tiếp theo của một id có hiệu lực không. Dùng trạng thái theo id, hoặc một mô hình đếm và theo dõi danh tính tương đương được chứng minh đúng.

### Câu 7

Có `3*4 = 12` cặp mới nối lại. Chính 12 cặp ấy đã mất liên thông khi cạnh bị xóa theo chiều thuận ở thời điểm tương ứng. Nếu hai đầu đã cùng gốc trước phục hồi, đã có đường thay thế, nên số cặp nối lại và số cặp bị tách bởi lần xóa đều bằng 0.

### Câu 8

ADD theo chiều thuận trở thành xóa theo chiều ngược, nên chuỗi ngược vẫn có lúc cần tách nhóm. DSU chỉ có unite không xử lý được việc ấy bằng một lần đảo đơn giản.

Nén đường đi có thể sửa nhiều cha trong find. Chỉ lưu một thay đổi gốc của unite rồi hoàn tác không khôi phục các phép nén đã xảy ra. Một DSU rollback cần thiết kế lịch sử đúng, thường dùng cân bằng mà không nén đường đi, cùng thuật toán tổ chức các khoảng thời gian cạnh hoạt động.