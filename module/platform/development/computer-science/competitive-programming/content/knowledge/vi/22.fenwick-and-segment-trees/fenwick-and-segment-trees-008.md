# Xử lý miền tọa độ lớn bằng cây động hoặc nén tọa độ

Một trục tọa độ có thể trải từ 0 tới một tỷ, nhưng chỉ vài trăm nghìn vị trí thật sự nhận cập nhật. Cấp một mảng cho toàn trục sẽ trả chi phí theo miền số quá lớn, thay vì theo lượng dữ liệu hữu ích.

Hai hướng thường dùng là:

- **Nén tọa độ:** đổi các tọa độ có liên quan thành một dãy chỉ số nhỏ có cùng thứ tự.
- **Cây động:** giữ nguyên miền tọa độ và chỉ tạo những nút cây cần thiết khi cập nhật đi qua.

Hai hướng có thể giải cùng một bài nhưng có điều kiện áp dụng, ý nghĩa ô lá và cách tính bộ nhớ khác nhau. Đặc biệt, thứ hạng sau nén không tự giữ khoảng cách thật; một nút chưa tạo trong cây động cũng không tự đồng nghĩa với không có dữ liệu trong mọi mô hình.

Bài học dùng bài cộng trọng số tại các điểm rồi hỏi tổng trên đoạn làm ví dụ xuyên suốt. Có mã C++17 cho cả cách Fenwick sau nén và segment tree động, cùng các ca kiểm tra đầu mút, khoảng trống và tọa độ xuất hiện muộn.

## 1. Độ lớn tọa độ khác số tọa độ cần lưu

Giả sử các vị trí có thể thuộc miền nguyên `[0,10^9]`. Một mảng trực tiếp cần `1000000001` ô.

Nếu mỗi ô là số 64 bit, riêng dữ liệu số đã cần hơn 8 tỷ byte theo phép nhân số ô với 8. Một segment tree cấp trước theo toàn miền còn lớn hơn nhiều.

Nhưng nếu chỉ có 200000 cập nhật điểm, số tọa độ từng nhận cập nhật không vượt 200000. Cần tìm cách làm công việc và lưu trữ theo số vị trí đó hoặc theo các đường cây thật sự được dùng.

Ba đại lượng cần phân biệt:

| Ký hiệu | Ý nghĩa |
|---|---|
| U | Độ lớn miền tọa độ hoặc cận trên của miền |
| D | Số tọa độ cập nhật phân biệt |
| Q | Tổng số thao tác |

Có thể `D<=Q` rất nhỏ so với U. Một thuật toán O(Q log D) hoặc O(Q log(U+1)) có thể hợp lý, trong khi cấp O(U) ô là không phù hợp.

Chỉ nói một cây thao tác logarit chưa đủ: phải hỏi logarit theo miền nào và số nút được cấp theo đại lượng nào.

## 2. Bài toán mẫu: trọng số trên các điểm nguyên

Mỗi tọa độ nguyên x thuộc `[0,10^9]` có trọng số `value[x]`, ban đầu bằng 0. Có Q thao tác theo thứ tự:

| Loại | Dạng nhập | Ý nghĩa |
|---:|---|---|
| 1 | `1 x delta` | Cộng delta vào trọng số tại đúng tọa độ x |
| 2 | `2 l r` | In tổng trọng số tại mọi tọa độ nguyên trong đoạn đóng [l,r] |

Giới hạn:

- `0<=Q<=200000`.
- Mọi tọa độ và đầu mút thuộc `[0,10^9]`.
- `l<=r` trong mỗi truy vấn.
- `-10^9<=delta<=10^9`.
- Có thể cập nhật cùng một tọa độ nhiều lần hoặc làm trọng số trở về 0.
- Được phép đọc toàn bộ thao tác trước khi xuất kết quả trong phiên bản nén.

Các tọa độ chưa nhận cập nhật có trọng số 0, không phải 1 và không có một khối lượng mặc định theo độ dài.

### Ví dụ

```text
Input
10
2 0 1000000000
1 1000000000 5
1 7 3
1 7 -1
2 0 7
2 8 999999999
1 42 -4
2 7 1000000000
2 8 42
2 1000000000 1000000000

Output
0
2
0
3
-4
5
```

Tại cuối ví dụ, chỉ ba tọa độ có trọng số khác 0: vị trí 7 có 2, vị trí 42 có -4 và vị trí một tỷ có 5. Khoảng trống giữa chúng không góp thêm gì vào tổng.

Các truy vấn ở những thời điểm trước vẫn chỉ được thấy các cập nhật trước chúng. Biết trước tọa độ tương lai để dựng miền nén không có nghĩa thêm trọng số tương lai vào cây sớm.

## 3. Chọn nén tọa độ hay cây động

### Nén phù hợp khi biết trước những vị trí có thể thay đổi

Nếu có thể đọc hết thao tác hoặc tập tọa độ cập nhật đã được cung cấp, ta có thể sắp các tọa độ đó rồi dựng một Fenwick hoặc segment tree kích thước D.

Không nhất thiết phải đọc trước **mọi truy vấn** nếu tập tọa độ cập nhật đã biết bằng cách khác. Điều cần cho bản nén tĩnh là một miền chỉ số đủ chứa những vị trí sẽ được cập nhật.

### Cây động phù hợp khi vị trí cập nhật tới dần

Nếu thao tác mới chỉ được cung cấp sau khi đã trả lời thao tác trước, có thể không biết tọa độ cập nhật tiếp theo. Segment tree động chia miền số học cố định và tạo đường tới tọa độ mới khi cần.

Trong giao thức mã hóa đầu vào bằng đáp án trước hoặc tương tác, việc đọc trước mọi tọa độ có thể không thực hiện được theo hợp đồng. Một chương trình giải ngoại tuyến không tự thay thế được lời giải trực tuyến đó.

### Hai lựa chọn không tương đương về bộ nhớ

Fenwick sau nén lưu O(D) ô cùng danh sách thao tác nếu cần đọc trước. Cây động có thể tạo nhiều nút trên đường cho mỗi tọa độ, với cận O(D log(U+1)) nút trước khi chặn theo toàn cây.

Nút chia sẻ giữa các đường làm lượng thực tế thường nhỏ hơn cận tích thô, nhưng không cho phép báo cây động là O(D) nút mà không có chứng minh phù hợp với miền.

Nếu biết trước tọa độ, nén thường cho một cách biểu diễn gọn và dễ dự đoán hơn cho bài điểm–tổng này. Cây động giữ được khả năng nhận tọa độ mới và một số cấu trúc miền khác, với chi phí cấp phát cần đánh giá riêng.

## 4. Nén tọa độ giữ thứ tự, không giữ khoảng cách

Lấy mọi tọa độ cập nhật, sắp và bỏ bản ghi trùng để có:

\[
xs[0]<xs[1]<\cdots<xs[D-1].
\]

Ánh xạ một tọa độ x đã có trong xs thành hạng:

\[
rank(x)=\operatorname{lower\_bound}(xs,x)-xs.begin().
\]

Ví dụ:

```text
Tọa độ thật: 7, 42, 1000000000
Hạng 0-based: 0, 1, 2
```

Cùng một tọa độ luôn có cùng hạng. Những lần cập nhật trùng vẫn được thực hiện đầy đủ tại ô đó; bước unique chỉ bỏ các tọa độ lặp trong bảng ánh xạ, không xóa thao tác đầu vào.

### Những quan hệ được bảo toàn

- x nhỏ hơn y khi và chỉ khi rank(x) nhỏ hơn rank(y), với x,y trong bảng.
- x bằng y khi và chỉ khi hai lần tra nhận cùng hạng.
- Một đoạn theo tọa độ chọn một dải hạng liên tiếp của các điểm đang lưu.

### Những đại lượng không được bảo toàn

- Khoảng cách `y-x`.
- Số tọa độ nguyên nằm giữa x và y.
- Độ dài vật lý, diện tích hoặc các trọng số phụ thuộc tọa độ thật.

Hai hạng liên tiếp có thể đại diện hai vị trí cách nhau một đơn vị hoặc gần một tỷ đơn vị. Khi tính toán dùng khoảng cách hoặc hệ số tọa độ, cần dùng giá trị trong xs, không thay bằng hạng.

Trong bài mẫu, mọi điểm không nằm trong xs luôn bằng 0. Bỏ các điểm ấy khỏi bảng không mất đóng góp nào, nên giữ thứ tự đã đủ cho tổng các trọng số tại điểm.

## 5. Đầu mút truy vấn không cần là tọa độ cập nhật

Với đoạn đóng `[l,r]`, ta cần đúng các tọa độ xs có:

\[
l\le xs[i]\le r.
\]

Đặt:

\[
L=\operatorname{lower\_bound}(xs,l)-xs.begin(),
\]

\[
R=\operatorname{upper\_bound}(xs,r)-xs.begin().
\]

Các điểm cần cộng nằm ở đoạn hạng nửa mở `[L,R)`.

- lower_bound tìm vị trí đầu tiên có tọa độ không nhỏ hơn l.
- upper_bound tìm vị trí đầu tiên có tọa độ lớn hơn r.

Với xs gồm `7,42,1000000000`, truy vấn `[8,42]` chọn hạng `[1,2)`, tức chỉ vị trí 42. Truy vấn `[8,41]` cho L=R=1, không có điểm cập nhật nào trong đoạn nên tổng bằng 0.

Không ép l hoặc r sang tọa độ gần nhất rồi giả định nó là cùng một vị trí. Hai hàm biên trực tiếp chọn đúng tập điểm nằm trong đoạn, kể cả khi đầu mút không xuất hiện trong xs.

### Vì sao không cần thêm l và r vào xs ở bài này?

Chúng chỉ dùng để xác định biên tổng, không nhận trọng số tại một ô riêng. Tìm biên giữa các tọa độ đã cập nhật đủ để trả lời.

Có thể thêm chúng và giữ các ô tương ứng bằng 0, nhưng làm bảng lớn hơn mà không cần thiết. Với những bài khác như cập nhật trên cả khoảng hoặc đo độ phủ, các đầu mút có thể cần góp vào cách chia ô; không dùng kết luận của bài điểm cho mọi bài tọa độ.

### Không cần viết r+1 để chọn đầu phải

Dùng upper_bound(r) biểu đạt dấu <=r trực tiếp. Nó tránh phải tăng r bằng một đơn vị, hữu ích khi miền số của bài khác có thể chạm giới hạn kiểu.

Mã cập nhật Fenwick sẽ chuyển hạng 0-based p thành vị trí p+1. Truy vấn prefix với t trả tổng của t hạng đầu, nên đáp án là `prefix(R)-prefix(L)`.

## 6. Đọc trước miền, phát lại đúng trình tự

Quy trình ngoại tuyến cho bài mẫu:

1. Đọc Q thao tác và lưu đúng thứ tự.
2. Thu thập x của các thao tác loại 1.
3. Sắp, unique thành xs và tạo Fenwick D ô, ban đầu toàn 0.
4. Duyệt lại từng thao tác theo thứ tự ban đầu.
5. Cập nhật tại hạng hoặc hỏi tổng qua hai biên.

Chỉ thu tọa độ trong bước đọc, chưa cộng delta. Một tọa độ xuất hiện ở cuối vẫn có ô trong miền nén từ đầu, nhưng trọng số ô đó vẫn 0 trước cập nhật của nó.

Nếu không có bất kỳ thao tác cập nhật nào, D=0. Mọi truy vấn trả 0 qua hiệu hai prefix rỗng; không được cố gọi add tại vị trí 0 hoặc truy cập xs[0].

Độ phức tạp dự kiến là O(Q log(Q+1)) gồm sắp xếp và tra hạng, bộ nhớ O(Q+D). Các đầu mút tới một tỷ không xuất hiện trong kích thước mảng được cấp.
## 7. Chương trình C++17: Fenwick sau nén tọa độ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Operation {
    int type;
    long long first;
    long long second;
};

class Fenwick {
private:
    int n;
    vector<long long> tree;

public:
    explicit Fenwick(int size) : n(size), tree(size + 1, 0) {}

    void add(int position, long long delta) {
        // Hop dong: 1 <= position <= n.
        for (int i = position; i <= n; i += i & -i) {
            tree[i] += delta;
        }
    }

    long long prefix(int count) const {
        // Tra tong cua count hang dau, 0 <= count <= n.
        long long answer = 0;
        for (int i = count; i > 0; i -= i & -i) {
            answer += tree[i];
        }
        return answer;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;
    vector<Operation> operations(q);
    vector<long long> xs;

    for (Operation& operation : operations) {
        cin >> operation.type >> operation.first >> operation.second;
        if (operation.type == 1) {
            xs.push_back(operation.first);
        }
    }

    sort(xs.begin(), xs.end());
    xs.erase(unique(xs.begin(), xs.end()), xs.end());
    Fenwick fenwick(static_cast<int>(xs.size()));

    for (const Operation& operation : operations) {
        if (operation.type == 1) {
            long long x = operation.first;
            long long delta = operation.second;
            int position = static_cast<int>(
                lower_bound(xs.begin(), xs.end(), x) - xs.begin());
            fenwick.add(position + 1, delta);
        } else {
            long long left = operation.first;
            long long right = operation.second;
            int first = static_cast<int>(
                lower_bound(xs.begin(), xs.end(), left) - xs.begin());
            int afterLast = static_cast<int>(
                upper_bound(xs.begin(), xs.end(), right) - xs.begin());
            cout << fenwick.prefix(afterLast) - fenwick.prefix(first)
                 << '\n';
        }
    }
    return 0;
}
```

Hai trường số của Operation có ý nghĩa theo loại thao tác: loại 1 là tọa độ và lượng cộng, loại 2 là hai đầu đoạn. Chương trình dựa trên đầu vào chỉ có hai loại hợp lệ của đề.

Trong cập nhật, x chắc chắn nằm trong xs vì chính những x đó đã được thu thập lúc đọc. Trong truy vấn, hai biên có thể bằng 0, D hoặc bằng nhau. Fenwick cho phép prefix(0) và prefix(D), nên cả ba trường hợp đều có ý nghĩa.

Không có cập nhật nào gọi add(0): hạng nhỏ nhất được đổi thành vị trí 1. Khi xs rỗng, chỉ có truy vấn, mọi prefix nhận 0 và trả 0.

### Tại sao unique không làm mất lần cập nhật trùng?

Danh sách operations vẫn giữ nguyên mọi bản ghi. Unique chỉ làm hai cập nhật cùng tọa độ dùng chung một vị trí cây, và mỗi delta tiếp tục được cộng khi phát lại.

Nếu vô tình unique cả thao tác hoặc chỉ giữ một delta cuối mà đề yêu cầu cộng dồn, dữ liệu đã thay đổi. Nén khóa không phải loại bỏ sự kiện.

### Thời gian và bộ nhớ

Gọi D là số tọa độ cập nhật phân biệt. Sắp danh sách x có cận O(Q log(Q+1)), mỗi thao tác tra biên hoặc hạng và đọc/sửa Fenwick trong O(log(D+1)).

Tổng có cận O(Q log(Q+1)); lưu thao tác O(Q), lưu xs và cây O(D), ngoài dung lượng đệm của vector. Không cấp mảng theo độ lớn một tỷ.

Nếu chỉ cần biết toàn bộ tọa độ từ một dữ liệu có sẵn và các thao tác có thể tới trực tuyến sau đó, không bắt buộc giữ operations. Mã hiện tại lưu chúng vì dùng việc đọc hết đầu vào để biết miền.

## 8. Segment tree động: chia miền nhưng chỉ tạo đường cần thiết

Giữ nguyên các tọa độ nguyên của bài, nhưng dùng đoạn nửa mở cho cây:

\[
[0,1000000001).
\]

Biên phải lớn hơn tọa độ tối đa đúng một, nên miền chứa đủ các số nguyên `0..10^9`.

Mỗi nút lưu:

- Tổng trọng số trong đoạn nó quản lý.
- Chỉ số nút con trái, nếu đã tạo.
- Chỉ số nút con phải, nếu đã tạo.

Một chỉ số con bằng 0 biểu diễn cây con chưa tồn tại. Các nút thật dùng chỉ số từ 1, tránh nhầm null với một nút dữ liệu.

### Điều kiện cho nút chưa tạo có tổng 0

Trong bài này mọi điểm ban đầu bằng 0. Nút chỉ được tạo khi một cập nhật đi qua. Vì vậy một cây con chưa từng được tạo không có đóng góp nào, tổng bằng 0.

Một nút thật có tổng bằng 0 **không nhất thiết rỗng**. Nó có thể chứa trọng số +5 tại một điểm và -5 tại điểm khác. Không bỏ cây con chỉ vì tổng hiện tại bằng 0.

Nếu đề cho dữ liệu ban đầu là 1 tại mọi tọa độ, nút chưa tạo có tổng bằng số điểm nguyên trong đoạn, không phải 0. Nếu có tag lười từ tổ tiên, một con chưa tạo có thể chịu ảnh hưởng của tag đó. Bản điểm–tổng ở đây không có những điều kiện ấy.

## 9. Cập nhật và hỏi trên cây động

### Cộng tại một tọa độ

Tại nút quản lý `[left,right)`:

1. Nếu nút chưa tồn tại, tạo một nút tổng 0.
2. Cộng delta vào tổng nút.
3. Nếu đoạn có độ dài 1, đã tới đúng điểm cần cập nhật.
4. Nếu chưa phải lá, tính mid, đi con trái khi x<mid và đi phải nếu không.
5. Ghi lại chỉ số con trả về sau cập nhật.

Một cập nhật chỉ đi một đường. Các nhánh còn lại không cần tạo nếu chưa từng nhận cập nhật.

### Tổng đoạn

Chuyển truy vấn đóng `[l,r]` thành nửa mở `[l,r+1)` theo tọa độ thật. Ở bài `r<=10^9`, r+1 vừa trong long long và nằm trong biên phải cây.

Tại một nút:

- Nút không tồn tại: trả 0.
- Đoạn nút không giao đoạn hỏi: trả 0.
- Đoạn nút nằm trọn trong câu hỏi: trả sum.
- Còn lại: hỏi các con và cộng kết quả.

**Truy vấn không tạo nút.** Nó chỉ đọc những nút đã tồn tại. Một đoạn rất rộng hoặc nhiều câu hỏi trước cập nhật không được làm cây tự nở thành một mảng khổng lồ.

Với cập nhật điểm và tổng, không có lazy propagation cần đẩy. Không thêm thao tác tạo cả hai con tại mọi truy vấn chỉ vì đã quen một mẫu segment tree có tag lười.

### Điểm giữa phải tính trong miền đủ rộng

Dùng:

```cpp
long long mid = left + (right - left) / 2;
```

Các biên trong bài nằm an toàn trong long long. Công thức tránh cộng trực tiếp hai đầu có thể lớn trong một miền khác, nhưng vẫn cần bảo đảm cả hiệu right-left nằm trong kiểu. Không dùng một công thức điểm giữa như một lý do bỏ mọi phân tích tràn số.

Điều kiện lá là `right-left==1`. Nhờ hai con nửa mở `[left,mid)` và `[mid,right)`, mọi điểm thuộc đúng một phía và kích thước giảm tới 1.

## 10. Quản lý pool nút bằng vector

Có thể dùng con trỏ và cấp phát từng nút, hoặc dùng một vector làm pool rồi lưu chỉ số con. Bài dùng pool để quản lý dữ liệu gọn và không cần tự giải phóng từng nút.

Nhưng push_back có thể làm vector cấp một vùng mới. Sau đó các reference hoặc con trỏ vào phần tử vector cũ có thể mất hiệu lực.

Một cách dễ sai là:

```cpp
int& child = nodes[node].left;
child = add(child, left, mid, position, delta);
```

Lời gọi add có thể tạo nút và làm nodes cấp lại vùng nhớ. Reference child giữ từ trước có thể không còn dùng được khi phép gán diễn ra.

Cách an toàn trong mã:

```cpp
int child = nodes[node].left;
child = add(child, left, mid, position, delta);
nodes[node].left = child;
```

Biến child là một bản sao chỉ số, không phải reference tới vùng lưu của vector. Sau lời gọi, truy cập lại nodes[node] qua chỉ số hiện thời.

Tương tự, không giữ `Node& current=nodes[node]` qua một lời gọi đệ quy có thể push_back. Việc đã dùng chỉ số cho các con không tự làm những reference cục bộ khác trở nên an toàn.

Reserve có thể giảm số lần cấp lại nhưng không nên dùng như một giả thiết ngầm để cho phép giữ reference. Nếu reserve không đủ và vector tiếp tục tăng, lỗi vẫn xuất hiện. Mã đúng nên giữ an toàn ngay cả khi có reallocation.

## 11. Chương trình C++17: cây động xử lý từng thao tác ngay

Chương trình này giải cùng định dạng bài mẫu, độc lập với main của bản nén.

```cpp
#include <iostream>
#include <vector>
using namespace std;

class DynamicSegmentTree {
private:
    struct Node {
        long long sum = 0;
        int left = 0;
        int right = 0;
    };

    static constexpr long long DOMAIN_END = 1000000001LL;
    vector<Node> nodes;
    int root = 0;

    int add(int node, long long left, long long right,
            long long position, long long delta) {
        if (node == 0) {
            node = static_cast<int>(nodes.size());
            nodes.push_back(Node{});
        }
        nodes[node].sum += delta;

        if (right - left == 1) {
            return node;
        }

        long long mid = left + (right - left) / 2;
        if (position < mid) {
            int child = nodes[node].left;
            child = add(child, left, mid, position, delta);
            nodes[node].left = child;
        } else {
            int child = nodes[node].right;
            child = add(child, mid, right, position, delta);
            nodes[node].right = child;
        }
        return node;
    }

    long long query(int node, long long left, long long right,
                    long long queryLeft, long long queryRight) const {
        if (node == 0 || right <= queryLeft || queryRight <= left) {
            return 0;
        }
        if (queryLeft <= left && right <= queryRight) {
            return nodes[node].sum;
        }

        long long mid = left + (right - left) / 2;
        return query(nodes[node].left, left, mid, queryLeft, queryRight)
             + query(nodes[node].right, mid, right, queryLeft, queryRight);
    }

public:
    DynamicSegmentTree() {
        nodes.push_back(Node{}); // Chi so 0 duoc danh rieng cho null.
    }

    void addPoint(long long position, long long delta) {
        // Hop dong: 0 <= position < DOMAIN_END.
        if (delta != 0) {
            root = add(root, 0, DOMAIN_END, position, delta);
        }
    }

    long long rangeSum(long long left, long long right) const {
        // Dau vao la doan dong: 0 <= left <= right < DOMAIN_END.
        return query(root, 0, DOMAIN_END, left, right + 1);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;
    DynamicSegmentTree tree;

    for (int i = 0; i < q; ++i) {
        int type;
        long long first, second;
        cin >> type >> first >> second;

        if (type == 1) {
            tree.addPoint(first, second);
        } else {
            cout << tree.rangeSum(first, second) << '\n';
        }
    }
    return 0;
}
```

Root có thể vẫn bằng 0 nếu chưa có cập nhật khác 0. Mọi query khi ấy trả 0 mà không cần một nút gốc thật. Bỏ qua delta bằng 0 là một tối ưu hợp lệ vì thao tác đó không thay đổi dữ liệu.

Khi tổng một nhánh trở về 0, mã giữ nguyên các nút đã tạo. Nó không thực hiện thu hồi nút và không dựa vào tổng bằng 0 để kết luận mọi điểm bên trong đều 0.

Đối với kiểu vị trí `[0,10^9]` và số thao tác tối đa của bài, số nút được tạo có cận đủ nhỏ để lưu chỉ số trong int theo phân tích ở phần tiếp. Nếu mở rộng số lần cập nhật hoặc độ sâu miền, cần kiểm tra lại điều này cùng giới hạn bộ nhớ.
## 12. Chứng minh hai cách giải đúng cùng bài toán

### Bản nén tọa độ

Sau khi xử lý một tiền tố thao tác, ô Fenwick tại hạng của x mang đúng tổng những delta đã nhận tại tọa độ x. Các điểm khác không nằm trong xs chưa bao giờ được cập nhật và luôn bằng 0.

Một thao tác thêm cộng đúng delta vào một ô đã ánh xạ, giữ bất biến đó. Hai phép tìm biên chọn đúng mọi x thuộc [l,r], không thêm điểm ngoài và không bỏ điểm ở hai đầu.

Hiệu hai tổng tiền tố của Fenwick vì thế bằng tổng trọng số thật của đoạn. Việc biết trước tập tọa độ không làm trọng số tương lai xuất hiện trong dữ liệu trước thời điểm cập nhật.

### Bản cây động

Bất biến của một nút thật là sum bằng tổng trọng số hiện tại của tất cả điểm nguyên trong đoạn nút. Một nút null biểu diễn toàn một đoạn chưa có cập nhật khác 0 đi qua, nên tổng bằng 0.

Cập nhật một điểm đi qua đúng các đoạn chứa điểm đó và cộng delta vào tổng của mỗi đoạn. Không nút nào ngoài đường bị thay đổi, nên bất biến giữ nguyên.

Truy vấn phân rã đoạn hỏi thành các đoạn nút được phủ trọn, bỏ những đoạn không giao và cộng các tổng. Các điểm chưa có nút đóng góp 0, đúng theo dữ liệu ban đầu của bài.

Cả hai cách đều thực hiện đúng phép cộng điểm và tổng đoạn của cùng một dãy thao tác. Vì vậy chúng phải cho cùng kết quả sau từng truy vấn hợp lệ, dù hình dạng và dung lượng dữ liệu nội bộ hoàn toàn khác.

## 13. Thời gian và số nút của cây động

Gọi H là chiều cao lớn nhất của cây chia miền thành các điểm nguyên. Với miền có `10^9+1` điểm:

\[
H=\lceil\log_2(10^9+1)\rceil=30.
\]

Mỗi cập nhật chạm nhiều nhất H+1 nút. Một tọa độ mới tạo nhiều nhất một đường gốc–lá; những đoạn chung với các tọa độ cũ được dùng lại.

Một truy vấn đoạn liên tiếp có O(H) đoạn chuẩn cần lấy tổng. Các nút cắt qua hai biên truy vấn tiếp tục được tách; những nút nằm trọn bên trong trả ngay một tổng. Query không đi tới từng điểm nguyên của đoạn.

Do đó:

- Cộng điểm: O(H).
- Tổng đoạn: O(H).
- Q thao tác: O(Q log(U+1)) nếu U là cận tọa độ của miền `[0,U]`.
- Ngăn xếp mỗi thao tác: O(H).

Nếu D tọa độ phân biệt từng nhận cập nhật khác 0, số nút thật có cận:

\[
O(D(H+1)).
\]

Một cận thô cho bài là không quá `31D` nút thật, thêm một ô null trong pool. Với D<=200000, cận đó khoảng 6,2 triệu nút, nhỏ hơn phạm vi int cho chỉ số nút nhưng có thể là một lượng bộ nhớ đáng kể.

Trên một môi trường có `sizeof(Node)=16`, 6,2 triệu ô riêng dữ liệu đã gần 100 triệu byte. Đây là cận thô, không phải số nút luôn được tạo: chia sẻ đường giữa các điểm thường giảm số nút, và cây hữu hạn còn giới hạn số nút ở mỗi mức.

### Dung lượng vector không nhất thiết bằng số nút đang dùng

Vector có thể giữ capacity lớn hơn size, và lúc tăng vùng lưu có thể phải cùng tồn tại vùng cũ và vùng mới trong quá trình chuyển dữ liệu. Các mảng khác, ngăn xếp và bộ quản lý bộ nhớ cũng cần được tính.

Vì vậy không kết luận chương trình vừa một giới hạn bộ nhớ chỉ từ `nodes.size()*sizeof(Node)` trong một ca nhỏ. Nếu giới hạn chặt, có thể cần:

- Dùng nén tọa độ khi điều kiện đầu vào cho phép.
- Dự trữ pool theo một cận được đánh giá và phù hợp ngân sách, không theo một con số tùy ý.
- Chọn cách cấp pool ổn định hoặc cấu trúc khác có chi phí quản lý rõ ràng.
- Đếm số nút trên những họ dữ liệu làm đường cập nhật tách nhau nhiều.

Reserve giảm số lần cấp lại, nhưng không tự giảm số nút toán học cần lưu. Cấp sẵn theo một cận quá rộng cũng có thể tiêu nhiều bộ nhớ hơn một ca thật sự cần.

### Lặp lại một tọa độ không tạo mãi các đường mới

Sau khi đường của x đã có, những lần cập nhật tiếp theo tại x đi trên các nút cũ. Chương trình không tạo một nút mới cho mỗi lượt đi qua.

Một bộ kiểm tra có thể ghi số nút trước và sau khi hỏi: phải không đổi. Ghi số nút sau nhiều cập nhật trùng x cũng giúp phát hiện lỗi tạo nút vô điều kiện thay vì chỉ khi node bằng 0.

## 14. Kiểu số: tổng trọng số khác tổng theo độ dài

Trong bài điểm, một truy vấn tổng là tổng của một tập con những lượng cập nhật đã xảy ra. Vì có tối đa Q cập nhật, mỗi delta có trị tuyệt đối không vượt `10^9`:

\[
|answer|\le Q\cdot10^9\le2\cdot10^{14}.
\]

Tổng trong một nút hoặc một phần prefix cũng có cùng cận theo tổng trị tuyệt đối các delta. Long long đủ cho dữ liệu này, dù chỉ số tọa độ lớn hơn nhiều so với số thao tác.

Độ dài đoạn truy vấn không nhân vào kết quả: mỗi cập nhật chỉ đặt trọng số tại **một điểm**. Cộng 5 tại tọa độ một tỷ không có nghĩa cộng 5 ở mọi điểm từ 0 tới một tỷ.

Nếu đổi sang cập nhật cộng delta lên cả khoảng, tổng thay đổi bằng delta nhân số điểm hoặc chiều dài tương ứng. Cận số lúc đó phải tính thêm độ dài, và mã cây động hiện tại không còn thực hiện đúng loại cập nhật đó.

### Chuyển đầu phải sang r+1

Bài có r<=10^9, nên dùng long long cho r+1 an toàn. Nếu miền khác cho phép r chạm giá trị lớn nhất của kiểu, phép tăng này có thể tràn.

Có thể chọn đoạn đóng trong cây hoặc một biểu diễn biên khác phù hợp với miền. Không chỉ tăng kiểu của biến nhận sau khi r+1 đã được tính bằng kiểu quá hẹp.

Bản nén dùng upper_bound(r), không cần r+1 cho truy vấn điểm. Hai chương trình có cách chuyển biên khác nhau nhưng cùng chọn đúng tập tọa độ đóng [l,r].

## 15. Khi phải giữ độ dài thật sau nén

Bài mẫu chỉ cộng trọng số ở những điểm được cập nhật, nên bỏ các điểm luôn bằng 0 là an toàn. Với yêu cầu khác, một ô nén có thể phải đại diện **một khoảng**, không phải một điểm.

Ví dụ, ban đầu mọi tọa độ nguyên bằng 0, sau đó cộng 1 vào mọi điểm nguyên trong đoạn `[10,12]`. Tổng toàn đoạn tăng 3 vì có ba điểm 10,11,12.

Nếu chỉ nén hai đầu 10 và 12 thành hai hạng rồi coi mỗi hạng là một đơn vị, có thể đếm 2 thay vì 3. Hạng không bảo toàn số điểm bên trong.

### Chia thành các ô có độ dài

Với các đoạn nguyên đóng `[l,r]`, có thể chuyển thành các biên nửa mở `[l,r+1)` khi r+1 biểu diễn an toàn. Thu thập những biên cần thiết, sắp thành:

\[
y_0<y_1<\cdots<y_T.
\]

Lá thứ i đại diện khoảng:

\[
[y_i,y_{i+1}),
\]

có độ dài `y[i+1]-y[i]`. Với miền nguyên, khoảng này có đúng số đó điểm nguyên. Nếu mọi điểm trong lá cùng có giá trị v, tổng của lá là:

\[
v\cdot(y_{i+1}-y_i).
\]

Cập nhật hoặc query phải giữ các biên cần cho việc phân tách. Một segment tree có lazy trên những ô này cần dùng **độ dài thật** khi biến đổi tổng nút, không chỉ số lá.

Với độ dài liên tục, đoạn `[10,12)` có độ dài 2; với số điểm nguyên của đoạn đóng `[10,12]`, số lượng là 3. Phải chốt đơn vị đo và quy ước đầu mút trước khi chuyển bài toán sang các ô.

### Không thêm x-1 và x+1 theo thói quen

Một số bài về liên thông, khoảng trống hoặc điểm nguyên cần giữ tọa độ lân cận để bảo toàn một quan hệ cụ thể. Nhưng bài tổng trọng số tại điểm không cần thêm mọi x-1, x+1.

Thêm tọa độ cần dựa vào ý nghĩa của ô và phép gộp. Với cách chia theo biên đoạn, giữ độ dài giữa các biên có thể mô tả khoảng trống trực tiếp; không coi vài điểm lân cận như một cách thay thế mọi độ dài thật.

Nếu dùng x-1, x+1 hoặc r+1 trong bài khác, kiểm tra chúng còn trong miền dữ liệu và không tràn kiểu.

## 16. Cây động mở rộng sang cập nhật đoạn cần gì?

Để cộng delta lên toàn bộ một đoạn và hỏi tổng, cây động có thể cần tag lười. Khi đoạn nút nằm trọn trong cập nhật:

\[
node.sum\mathrel{+}=delta\cdot\text{độ dài đoạn nút}.
\]

Nếu con chưa tạo, nó vẫn có thể chịu một lượng tăng được giữ ở tổ tiên. Vì vậy không được trả tổng 0 cho mọi con null trong lúc bỏ qua tag của cha.

Một thiết kế có thể tạo con khi cần đẩy tag; thiết kế khác truyền phần ảnh hưởng tổ tiên trong query để tránh cấp thêm. Cả hai cần bất biến và cách tính riêng. Việc query có cấp nút hay không, và số nút sinh do cập nhật đoạn, cũng phải được phân tích lại.

Tương tự, cập nhật **gán** đoạn có quy tắc kết hợp tag khác cộng đoạn. Gán một vùng bằng 0 không phải “không có tag”: cần phân biệt giá trị gán 0 với việc không có phép gán đang chờ.

Bản cây động trong bài cố ý chỉ triển khai cộng điểm. Không thêm một biến lazy vào Node rồi coi phép update và query cũ tự xử lý đủ mọi trường hợp.

### Nút tổng 0 không có nghĩa toàn bộ con đều 0

Ngay trong bài điểm, cập nhật +5 tại 7 và -5 tại 42 cho tổng gốc bằng 0. Query riêng tại 7 vẫn phải trả 5.

Nếu xóa mọi con chỉ vì sum của nút bằng 0, cấu trúc đã mất khả năng trả lời các đoạn hẹp. Chỉ một điều kiện mạnh hơn về toàn bộ dữ liệu mới cho phép thu hồi nhánh, cùng cơ chế quản lý nút tương ứng.

## 17. Ca kiểm tra cho hai chương trình

Mỗi hàng là một chuỗi thao tác độc lập từ dữ liệu toàn 0. Ký hiệu `add(x,d)` là cộng tại điểm, `sum(l,r)` hỏi đoạn đóng.

| Thao tác | Các kết quả hỏi theo thứ tự | Điều cần kiểm tra |
|---|---|---|
| `sum(0,1000000000)` | 0 | Chưa cập nhật, miền nén rỗng hoặc root null |
| `add(0,3); sum(0,0); sum(1,10)` | `3,0` | Tọa độ nhỏ nhất và đoạn không có điểm |
| `add(1000000000,5); sum(1000000000,1000000000)` | 5 | Tọa độ lớn nhất và r+1 của cây động |
| `add(7,5); add(7,-2); sum(7,7)` | 3 | Nhiều cập nhật cùng tọa độ |
| `add(7,5); add(7,-5); sum(0,100)` | 0 | Hủy trọng số, không tạo lần xuất hiện mới |
| `add(7,5); add(42,-5); sum(0,100); sum(7,7)` | `0,5` | Tổng nút 0 vẫn có dữ liệu con khác 0 |
| `add(10,2); add(20,3); sum(11,19); sum(10,20)` | `0,5` | Khoảng trống và hai đầu mút được tính |
| `sum(8,42); add(42,9); sum(8,42)` | `0,9` | Không cộng trước dữ liệu tương lai |
| `add(7,-4); sum(0,1000000000)` | -4 | Giá trị âm và tổng có dấu |
| `add(7,2); add(42,3); sum(8,41)` | 0 | Hai đầu truy vấn không có trong xs |

Nếu Q=0, cả hai chương trình không in dòng nào. Bản nén có danh sách xs rỗng, bản động có root null, đều là trạng thái hợp lệ.

### Những họ dữ liệu lớn kiểm tra các mặt khác nhau

- Tất cả cập nhật cùng một x: D nhỏ, kiểm tra tích lũy và việc cây động không tạo lại đường cũ.
- Cập nhật ở nhiều tọa độ phân tán: kiểm tra lượng nút và dung lượng pool.
- Nhiều query trước cập nhật đầu: bản động không được tạo nút do hỏi, bản nén chưa được có giá trị tương lai.
- Query phủ toàn miền sau mỗi cập nhật: kết quả bằng tổng mọi delta đã nhận.
- Query một điểm xen giữa các đoạn rộng: kiểm tra thông tin chi tiết không bị mất khi tổng một nút bằng 0.
- Nhiều delta cùng dấu gần giới hạn: kiểm tra tổng vượt 32 bit.

Một chương trình cấp mảng theo r-l lớn có thể không lộ trên tọa độ nhỏ. Có ít nhất một ca dùng 0 và một tỷ để kiểm tra thật sự đang lưu theo D hoặc các đường cây, thay vì theo toàn miền.

## 18. Đối chiếu độc lập và thu nhỏ ca sai

Với ít thao tác, giữ `map<long long,long long>` làm dữ liệu trực tiếp:

- Add tại x: tăng mapped value của x.
- Query [l,r]: duyệt mọi khóa đang lưu và cộng giá trị của những khóa thuộc đoạn.

Việc giữ một khóa có giá trị 0 không làm sai tổng. Bộ đối chiếu không dùng Fenwick, không phân chia cây theo miền và không cần nén.

Chi phí query có thể tuyến tính theo số khóa, nên chỉ dùng cho dữ liệu nhỏ. So kết quả sau từng truy vấn với cả hai chương trình nhanh. Khi một bản sai, giữ nguyên chuỗi thao tác tới truy vấn đầu tiên khác biệt.

### Đừng chỉ dùng tọa độ liên tiếp nhỏ

Ngoài tọa độ trong `0..10`, tạo một bảng điểm thưa như `0,1,7,42,999999999,1000000000`, đồng thời tạo các đầu mút nằm giữa chúng.

Các trường hợp đầu mút không có trong bảng nén kiểm tra dấu của lower_bound và upper_bound. Các điểm cách xa nhau kiểm tra việc không dùng nhầm hạng để thay khoảng cách thật.

Để kiểm tra bản nén, cho một tọa độ chỉ xuất hiện ở một cập nhật rất muộn nhưng có query bao nó ở đầu. Đáp án đầu phải không thấy delta chưa được thực hiện.

### Theo dõi cấu trúc động

Trên một bản kiểm tra, có thể đọc số nút trước và sau query, phải bằng nhau đối với mã của bài. Sau nhiều cập nhật tại một tọa độ đã có đường, số nút cũng không tăng.

Đừng giữ reference vào pool khi thêm bộ đếm hoặc ghi log. Mã kiểm tra cũng có thể vô tình tạo chính lỗi reallocation mà bản thuật toán đang tránh.

### Thu nhỏ một chuỗi sai

Thử bỏ các thao tác không ảnh hưởng truy vấn sai, giảm số tọa độ phân biệt, thay delta bằng các số nhỏ và đưa điểm về gần biên. Sau mỗi thay đổi, chạy lại phép so sánh để xác nhận sai khác vẫn còn.

Không nén lại toàn bộ tọa độ của một phản ví dụ cây động rồi mặc nhiên giữ nguyên lỗi: việc đó thay hình dạng các đường cây và vị trí điểm giữa. Một lỗi chỉ xuất hiện ở biên một tỷ hoặc khi vector cấp lại có thể mất khi miền bị thu nhỏ.

Mục đích là tìm ca dễ giải thích nhưng vẫn giữ cấu trúc gây sai, không phải luôn ép các giá trị về 0,1,2.

Các ca và phương pháp trong bài là thiết kế tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy các chương trình, benchmark hoặc nhận một verdict AC từ hệ thống chấm.

## 19. Quy trình chọn biểu diễn cho miền tọa độ lớn

1. Xác định tọa độ biểu diễn điểm, vị trí nguyên hay một khoảng có độ dài thật.
2. Chốt giá trị mặc định ở nơi chưa cập nhật; từ đó xác định ý nghĩa nút null hoặc ô không lưu.
3. Kiểm tra có thể biết trước tập vị trí cập nhật hay không.
4. Nếu nén, chọn tập tọa độ hoặc biên cần giữ và chứng minh các truy vấn được ánh xạ đúng.
5. Nếu dùng cây động, chốt miền hữu hạn, quy ước đầu mút, điều kiện lá và kiểu của điểm giữa.
6. Giữ truy vấn không cấp nút khi mô hình cho phép, và tránh reference mất hiệu lực trong pool.
7. Tính thời gian theo log D hoặc log U tương ứng; tính số nút và capacity thực tế cần dự phòng.
8. Kiểm tra kiểu số của tổng, độ dài nhân delta và mọi chuyển r+1 trong biến thể đang dùng.
9. Đối chiếu với map nhỏ, thử đầu mút không có trong dữ liệu và tọa độ tới muộn.

Nếu bản nén chỉ sai tại đúng r, kiểm tra upper_bound thay vì lower_bound cho đầu phải đóng. Nếu query trước cập nhật đã thấy giá trị, kiểm tra có cộng delta trong lượt đọc dữ liệu trước hay không.

Nếu cây động chỉ sai sau nhiều lần tạo nút, kiểm tra reference hoặc con trỏ giữ qua push_back. Nếu tổng toàn miền đúng nhưng các đoạn con sai, kiểm tra ghi lại chỉ số con và việc bỏ nhánh chỉ vì sum bằng 0.

Nếu MLE, trước hết tính số nút và phần quản lý/capacity của pool; đổi kiểu dữ liệu của sum thành int khi chưa đủ miền số không phải một cách sửa hợp lệ.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Vì sao chỉ số tọa độ tới một tỷ không có nghĩa phải cấp một tỷ ô?

**Gợi ý giải:** Chỉ D tọa độ được cập nhật có thể mang trọng số khác 0 trong bài mẫu. Nén lưu D ô hoặc cây động chỉ tạo đường tới những tọa độ đó, thay vì lưu cả miền.

### Câu 2: Truy vấn [l,r] cần thêm l và r vào bảng nén không?

**Gợi ý giải:** Không với bài tổng trọng số tại điểm. Lower_bound(l) và upper_bound(r) chọn đúng các điểm cập nhật nằm trong đoạn. Với bài độ dài hoặc cập nhật khoảng, tập biên cần giữ phải được suy lại.

### Câu 3: Unique tọa độ có làm mất những lần cộng tại cùng x không?

**Gợi ý giải:** Không nếu chỉ unique danh sách ánh xạ. Mọi thao tác vẫn được phát lại và cộng vào chung một ô. Unique hoặc ghi đè các thao tác cập nhật lại là một việc khác và có thể sai.

### Câu 4: Vì sao một nút null trả 0 trong chương trình cây động?

**Gợi ý giải:** Mọi điểm ban đầu bằng 0, chỉ có cập nhật điểm và không có tag tổ tiên đang chờ. Một đoạn chưa có nút chưa từng nhận đóng góp. Định nghĩa đó phải đổi nếu dữ liệu mặc định hoặc cập nhật khác.

### Câu 5: Nút thật sum=0 có được xóa cả nhánh không?

**Gợi ý giải:** Không. Các giá trị dương và âm bên trong có thể triệt tiêu. Query đoạn con vẫn có tổng khác 0, nên chỉ tổng nút chưa đủ chứng minh toàn nhánh rỗng.

### Câu 6: Tại sao không giữ int& trỏ vào nodes[node].left qua lời gọi tạo nút?

**Gợi ý giải:** Push_back có thể cấp lại vector làm reference cũ mất hiệu lực. Giữ bản sao chỉ số con, gọi đệ quy rồi truy cập lại nodes[node] để ghi chỉ số trả về.

### Câu 7: Khi nào phải nhân giá trị với khoảng cách tọa độ sau nén?

**Gợi ý giải:** Khi một ô đại diện một khoảng và tổng đo đóng góp trên mọi đơn vị hoặc chiều dài trong khoảng. Hạng không giữ độ dài; cần giữ biên thật và trọng số chiều dài. Bài điểm của chương trình chính không có phép nhân này.

### Câu 8: Có thể đọc trước tọa độ rồi cộng luôn mọi delta để tăng tốc không?

**Gợi ý giải:** Không nếu query hỏi trạng thái theo thời gian. Chỉ miền tọa độ được biết trước; trọng số phải được cập nhật theo thứ tự thao tác ban đầu.

### Câu 9: Tại sao cây động không tự có bộ nhớ O(D)?

**Gợi ý giải:** Mỗi tọa độ có thể cần một đường dài O(log U), các đường chỉ chia sẻ một phần nút. Cận đơn giản là O(D log(U+1)), và pool có thể có capacity cùng chi phí quản lý lớn hơn số nút thật.

### Câu 10: Hai bản cho cùng kết quả trên dữ liệu nhỏ đã chứng minh đúng trên toàn miền chưa?

**Gợi ý giải:** Chưa. Đối chiếu giúp tìm lỗi hiện thực; tính đúng vẫn cần bất biến ánh xạ hoặc bất biến tổng của cây. Các ca đầu mút, miền rộng và phân tích tràn số bổ sung những điều dữ liệu nhỏ thông thường không bao phủ.