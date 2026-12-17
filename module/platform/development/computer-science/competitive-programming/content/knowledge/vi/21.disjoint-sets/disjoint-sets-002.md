# Cài đặt path compression và hợp theo kích thước hoặc độ cao

Disjoint Set Union, viết tắt là **DSU**, quản lý một phân hoạch của các phần tử thành những tập không giao nhau. Hai thao tác cơ bản là tìm tập chứa một phần tử và hợp hai tập.

Một cách cài bằng cây cha rất ngắn, nhưng nếu nối tùy ý, cây có thể dài như một danh sách và một lần tìm gốc phải đi qua gần hết dữ liệu. Hai cải tiến thường đi cùng nhau là:

- **Path compression:** sau khi tìm gốc, làm đường đi của những phần tử vừa gặp ngắn hơn.
- **Union by size hoặc union by rank:** khi hợp, chọn hướng nối để cây không cao lên một cách tùy ý.

Bài học triển khai đầy đủ DSU dùng nén đường đi và hợp theo kích thước, rồi đối chiếu với biến thể theo rank. Mục tiêu là hiểu những ô nào mang thông tin có ý nghĩa, vì sao việc sửa cha vẫn giữ đúng các tập và loại bảo đảm thời gian mà hai kỹ thuật đem lại.

## 1. DSU đang lưu tập nào?

Giả sử có n phần tử, đánh số từ 1 tới n. Ban đầu mỗi phần tử thuộc một tập riêng:

\[
\{1\},\{2\},\ldots,\{n\}.
\]

Sau `unite(1,2)` và `unite(2,3)`, ba phần tử 1, 2, 3 nằm trong cùng một tập. Không cần một thao tác riêng hợp trực tiếp 1 với 3.

DSU thường cung cấp:

| Thao tác | Ý nghĩa |
|---|---|
| `find(v)` | Trả đại diện của tập chứa v |
| `unite(u,v)` | Hợp tập chứa u với tập chứa v |
| `same(u,v)` | Kiểm tra hai phần tử cùng tập |
| `componentSize(v)` | Trả số phần tử của tập chứa v, nếu có lưu kích thước |

Đại diện là một nhãn nội bộ được chọn để nhận biết tập. Nó không nhất thiết là phần tử nhỏ nhất, phần tử được thêm đầu tiên hoặc một đối tượng có ý nghĩa riêng trong đề.

Trong một bài đồ thị chỉ thêm cạnh, mỗi tập tương ứng một thành phần liên thông. Thêm cạnh `(u,v)` nghĩa là hợp hai thành phần của u và v. Nếu chúng vốn cùng thành phần, phân hoạch không thay đổi.

### Phân biệt một tập với hình dạng cây lưu nó

Cùng tập `{1,2,3,4}` có thể được lưu bằng nhiều cây cha khác nhau. Việc nén đường đi thay đổi hình dạng cây nhưng không thay đổi phần tử nào thuộc tập.

Một chương trình kiểm tra DSU nên so quan hệ cùng tập hoặc kích thước tập, không yêu cầu mảng cha giống hệt một hình minh họa duy nhất.

## 2. Biểu diễn bằng rừng cây cha

Mỗi phần tử v lưu `parent[v]`:

- Nếu `parent[v]==v`, v là gốc của một cây và là đại diện của tập.
- Nếu không, `parent[v]` là một phần tử khác trong cùng cây.
- Đi theo cha từ bất kỳ phần tử nào sẽ tới đúng một gốc.

Ban đầu:

```text
parent[1]=1, parent[2]=2, ..., parent[n]=n
```

Các bất biến cần giữ là:

1. Mỗi phần tử thuộc đúng một cây.
2. Mỗi gốc trỏ tới chính nó.
3. Không có chu trình cha nào ngoài vòng tự trỏ của gốc.
4. Hai phần tử cùng tập khi và chỉ khi đi tới cùng gốc.

Hàm tìm gốc cơ bản:

```cpp
int findRoot(int v) {
    while (parent[v] != v) {
        v = parent[v];
    }
    return v;
}
```

Đoạn này giả định `parent` đã được khởi tạo và v là chỉ số hợp lệ. Thời gian phụ thuộc độ sâu của v trong cây.

Chỉ so `parent[u]==parent[v]` chưa đủ để kiểm tra cùng tập. Hai phần tử có thể có cha trực tiếp khác nhau nhưng cuối cùng về chung một gốc. Phải so kết quả `find(u)` và `find(v)`.

## 3. Vì sao nối cây tùy ý có thể chậm?

Nếu mỗi lần hợp luôn nối gốc trước vào gốc sau, các thao tác có thể tạo:

```text
1 -> 2 -> 3 -> 4 -> 5
                    ^
                    |
                    5
```

Gốc 5 trỏ tới chính nó; các mũi tên còn lại là liên kết cha. Tìm gốc của 1 cần đi qua bốn cạnh cha.

Với n phần tử, cây có thể cao n-1. Nhiều truy vấn tìm gốc trên cây đó có thể tạo tổng chi phí lớn.

Không được kết luận mỗi `find` là O(1) chỉ vì thân vòng lặp có ít câu lệnh. Cần đếm số lần đi theo cha.

Cũng không chỉ nối `parent[u]=v` khi chưa tìm gốc. Nếu u không phải gốc, việc đổi cha có thể tách một phần cây cũ khỏi phần còn lại. Nếu v nằm dưới u trong cùng cây, nó còn có thể tạo chu trình.

Cách hợp chuẩn là tìm hai gốc trước, kiểm tra chúng có khác nhau không, rồi nối **một gốc vào gốc còn lại** theo tiêu chí đã chọn.

## 4. Path compression: sửa đường đi sau khi biết gốc

Giả sử trước khi tìm có:

```text
v -> p -> q -> root
               root -> root
```

Sau khi biết root, có thể đặt cha của v, p, q trực tiếp về root:

```text
v ----> root
p ----> root
q ----> root
```

Mọi phần tử vừa gặp đều vốn thuộc cây của root. Nối chúng trực tiếp tới root không thay đổi tập chứa chúng và không tạo chu trình mới.

### Cách viết đệ quy thường gặp

```cpp
int find(int v) {
    if (parent[v] == v) {
        return v;
    }
    return parent[v] = find(parent[v]);
}
```

Lời gọi bên trong tìm gốc của cha trước. Khi trả về, phép gán cập nhật cha của v về đúng gốc đó. Biểu thức cuối vừa sửa mảng vừa trả đại diện.

Nếu chỉ viết `return find(parent[v]);`, hàm vẫn có thể tìm đúng gốc nhưng không thực hiện nén đường đi.

### Cách lặp hai lượt

Bản đầy đủ trong bài dùng cách lặp để không cần khung đệ quy:

```cpp
int find(int v) {
    int root = v;
    while (parent[root] != root) {
        root = parent[root];
    }

    while (parent[v] != v) {
        int next = parent[v];
        parent[v] = root;
        v = next;
    }
    return root;
}
```

Lượt đầu chỉ đi theo cha để biết root. Lượt sau đi lại đường cũ và sửa từng cha.

Phải lưu `next` trước khi ghi đè `parent[v]`. Nếu cập nhật v ngay theo cha vừa bị đổi về root, hàm sẽ bỏ qua các đỉnh trung gian cần nén trong biến thể hai lượt này.

### Không phải mọi phần tử đều được nén sau một lần find

Một lời gọi chỉ ghé đường từ v tới gốc. Những nhánh khác trong cây giữ nguyên cho tới khi một lời gọi đi qua chúng.

Vì vậy không yêu cầu toàn bộ `parent` đều trỏ trực tiếp tới gốc sau bất kỳ một phép tìm nào. Điều được đảm bảo là đường vừa xử lý đã được làm ngắn trong cách nén đầy đủ ở trên.

## 5. Hợp theo kích thước: gắn cây nhỏ vào cây lớn

Lưu thêm `size[root]` là số phần tử thuộc tập của gốc. Ban đầu mỗi tập có kích thước 1.

Để hợp u và v:

1. `a=find(u)`, `b=find(v)`.
2. Nếu `a==b`, hai phần tử đã cùng tập, không sửa kích thước.
3. Nếu `size[a]<size[b]`, đổi a và b.
4. Đặt `parent[b]=a`.
5. Cập nhật `size[a]+=size[b]`.

Hàng kích thước của gốc mới chứa số phần tử của hai tập rời nhau cộng lại.

### Kích thước chỉ có ý nghĩa ở gốc

Sau khi b không còn là gốc, `size[b]` có thể giữ một giá trị cũ. Nó không còn là số phần tử của cả thành phần chứa b.

Muốn hỏi kích thước tập của v:

```cpp
return size[find(v)];
```

Không trả `size[v]` trừ khi đã biết v là gốc hiện tại. Không dùng kích thước cũ tại các đỉnh không gốc để quyết định hướng hợp.

Nén đường đi không làm đổi tập nên không cập nhật kích thước theo số con trực tiếp của gốc. `size[root]` là số phần tử **toàn thành phần**, không phải bậc của gốc trong cây cha.

### Vì sao hướng nối giúp hạn chế độ sâu?

Tạm xét hợp theo kích thước mà chưa nén. Khi độ sâu của một phần tử tăng 1, tập chứa nó nằm trong cây nhỏ bị gắn vào cây có kích thước ít nhất bằng nó.

Kích thước thành phần mới vì vậy ít nhất gấp đôi kích thước thành phần trước của phần tử đó. Bắt đầu từ 1 và không vượt n, số lần tăng độ sâu không vượt logarit theo n.

Do đó cây có độ cao O(log n) khi chỉ dùng hợp theo kích thước. Nén đường đi chỉ rút ngắn các đường cha, không làm độ sâu tăng.

Lập luận gấp đôi này giải thích vì sao không chọn gốc theo mã nhỏ hoặc theo thứ tự đối số một cách tùy ý nếu muốn bảo đảm cân bằng.

## 6. Hai kỹ thuật bổ sung cho nhau

Hợp theo kích thước ngăn cây trở nên quá lệch ngay khi nối. Nén đường đi tận dụng các truy vấn đã thực hiện để làm những lần tìm sau ngắn hơn.

Cần phân biệt các kết luận thời gian:

- Không có hai cải tiến, một lần tìm có thể tốn O(n).
- Chỉ hợp theo kích thước hoặc rank, độ cao cây có cận O(log n).
- Kết hợp nén đường đi với một trong hai quy tắc cân bằng cho cận khấu hao theo hàm nghịch đảo Ackermann, thường ký hiệu alpha(n).

Với n lần tạo phần tử và Q thao tác DSU có số lượng hằng số lời gọi find mỗi thao tác, một cách ghi cận tổng thông dụng là:

\[
O(n+Q\,\alpha(n)).
\]

Alpha tăng cực chậm, nên các thao tác gần như hằng số trong các kích thước lập trình thi đấu thường gặp. Nhưng không nên phát biểu mọi lời gọi đều có bảo đảm xấu nhất O(1).

Cận khấu hao cộng chi phí trên cả dãy thao tác, không phải kỳ vọng theo đầu vào ngẫu nhiên. Một `find` riêng có thể đi qua nhiều cha trước khi những liên kết đó được nén.

Chứng minh chặt cận alpha cần phân tích nâng cao hơn lập luận gấp đôi. Lập luận gấp đôi ở mục trước chứng minh cận chiều cao logarit; không dùng riêng nó để suy ra ngay cận nghịch đảo Ackermann.
## 7. Bài toán mẫu: liên thông khi chỉ thêm cạnh

Có n đỉnh đánh số từ 1 tới n, ban đầu không có cạnh. Xử lý Q thao tác:

| Loại | Dạng nhập | Ý nghĩa |
|---:|---|---|
| 1 | `1 u v` | Thêm một cạnh vô hướng nối u và v |
| 2 | `2 u v` | In `YES` nếu u và v cùng thành phần, ngược lại in `NO` |
| 3 | `3 u` | In số đỉnh trong thành phần chứa u |
| 4 | `4` | In tổng số thành phần liên thông hiện tại |

Giới hạn:

- `1<=n<=200000`.
- `0<=Q<=200000`.
- Mọi đỉnh trong thao tác thuộc `1..n`.
- Có thể thêm lại một cạnh hoặc thêm cạnh tự nối `u=v`.
- Không có thao tác xóa cạnh.

Đầu vào gồm `n Q`, rồi Q thao tác. Chỉ các loại 2, 3, 4 tạo đầu ra.

```text
Input
6 12
4
1 1 2
1 3 4
2 1 3
1 2 3
3 4
4
1 1 4
4
2 2 4
1 5 6
4

Output
6
NO
4
3
3
YES
2
```

Sau ba phép hợp làm thay đổi phân hoạch, một thành phần là `{1,2,3,4}`, hai thành phần còn lại là `{5}` và `{6}`. Thêm cạnh `(1,4)` không làm số thành phần giảm vì hai đỉnh đã nối với nhau qua các cạnh trước.

Cuối cùng thêm `(5,6)` tạo thành phần thứ hai. DSU không cần giữ danh sách cạnh để trả bốn loại thao tác này.

## 8. Cài đặt C++17: nén đường đi và hợp theo kích thước

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

class DSU {
private:
    vector<int> parent;
    vector<int> size;
    int componentCount;

public:
    explicit DSU(int n)
        : parent(n + 1), size(n + 1, 1), componentCount(n) {
        iota(parent.begin(), parent.end(), 0);
        size[0] = 0; // Chi so 0 khong thuoc mien phan tu cua bai.
    }

    int find(int v) {
        int root = v;
        while (parent[root] != root) {
            root = parent[root];
        }

        while (parent[v] != v) {
            int next = parent[v];
            parent[v] = root;
            v = next;
        }
        return root;
    }

    bool unite(int u, int v) {
        int a = find(u);
        int b = find(v);
        if (a == b) {
            return false;
        }

        if (size[a] < size[b]) {
            swap(a, b);
        }
        parent[b] = a;
        size[a] += size[b];
        --componentCount;
        return true;
    }

    bool same(int u, int v) {
        return find(u) == find(v);
    }

    int componentSize(int v) {
        return size[find(v)];
    }

    int components() const {
        return componentCount;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    DSU dsu(n);

    for (int query = 0; query < q; ++query) {
        int type;
        cin >> type;

        if (type == 1) {
            int u, v;
            cin >> u >> v;
            dsu.unite(u, v);
        } else if (type == 2) {
            int u, v;
            cin >> u >> v;
            cout << (dsu.same(u, v) ? "YES" : "NO") << '\n';
        } else if (type == 3) {
            int u;
            cin >> u;
            cout << dsu.componentSize(u) << '\n';
        } else if (type == 4) {
            cout << dsu.components() << '\n';
        }
    }
    return 0;
}
```

### Chỉ số 0 trong vùng cấp phát

Hai vector có n+1 ô để dùng trực tiếp các đỉnh `1..n`. Ô 0 tồn tại nhưng không được gọi như một phần tử của bài. `componentCount` bắt đầu ở n, không phải n+1.

Không gộp hai quy ước đánh số bằng cách cấp n ô rồi đọc đỉnh n vào `parent[n]`. Nếu chuyển mã sang chỉ số `0..n-1`, phải đổi cả khởi tạo, dữ liệu nhập và mọi vòng duyệt liên quan.

### Giá trị trả về của unite

`true` nghĩa là đã hợp hai thành phần khác nhau, không phải thao tác nhập có định dạng hợp lệ hay không.

`false` nghĩa hai đầu đã cùng thành phần. Trường hợp đó không được tăng kích thước hoặc giảm số thành phần, kể cả khi hai đối số là hai đỉnh khác nhau trong cùng cây.

Trả cờ giúp dùng DSU cho những thuật toán cần biết cạnh nào thật sự nối hai thành phần. Tuy nhiên, không cần in cờ đó nếu đề không yêu cầu.

### Find có thể thay đổi dữ liệu dù là một truy vấn

`same` và `componentSize` gọi find nên có thể sửa mảng cha do nén đường đi. Chúng không làm đổi phân hoạch hoặc số phần tử trong tập.

Đó là lý do các hàm này không được khai báo const trong lớp trên. Nếu một thiết kế khác cần find không sửa cấu trúc, có thể dùng cách tìm chỉ đọc, nhưng thời gian và tác dụng nén sẽ khác.

### Thời gian và bộ nhớ toàn chương trình

Khởi tạo O(n). Các thao tác thêm cạnh, hỏi cùng tập và hỏi kích thước có số lượng hằng số lần find, nên tổng xử lý có cận khấu hao `O(n+Q alpha(n))`. Hỏi số thành phần chỉ đọc một biến, tốn O(1).

Bộ nhớ O(n) cho hai mảng. Không có bảng Q dòng kết quả hoặc danh sách mọi cạnh được giữ trong mã. Các kích thước và số thành phần không vượt n, nên int đủ theo giới hạn này.

Nếu lưu tổng trọng số của thành phần, tổng đó có thể vượt 32 bit dù kích thước vẫn vừa int. Cần chọn kiểu riêng theo dữ liệu được tổng hợp, không theo kiểu chỉ số.

## 9. Vì sao mã giữ đúng phân hoạch và metadata?

### Khởi tạo

Mỗi đỉnh là một gốc tự trỏ, kích thước 1. Có n tập rời nhau, nên các bất biến đều đúng.

### Find không đổi phần tử thuộc tập

Lượt đầu chỉ đọc các cạnh cha hợp lệ để tìm gốc. Lượt sau chỉ nối một đỉnh tới gốc của chính cây nó đang ở. Không có phần tử chuyển sang cây khác, và không có liên kết từ gốc xuống một hậu duệ tạo vòng.

Kích thước thành phần và số thành phần không đổi khi find, nên không cần cập nhật hai đại lượng đó.

### Unite nối hai cây rời nhau

Nếu hai gốc bằng nhau, giữ nguyên mọi dữ liệu tổng hợp. Nếu khác nhau, hai cây không có phần tử chung theo bất biến.

Nối gốc b tới gốc a tạo một cây chứa hợp hai tập. Vì a không nằm trong cây b và vẫn là gốc, không có chu trình cha mới. Kích thước mới bằng tổng hai kích thước, và số cây giảm đúng 1.

Chọn hướng theo kích thước chỉ ảnh hưởng hiệu quả và nhãn đại diện. Dù đổi hướng hợp, quan hệ các phần tử cùng tập vẫn như nhau.

### Hỏi kích thước và liên thông

`componentSize(v)` tìm đúng gốc rồi đọc metadata của gốc đó. `same(u,v)` so hai đại diện, theo bất biến chính xác là kiểm tra cùng tập.

Vì mọi thao tác giữ các điều kiện trên, quy nạp theo dãy thao tác cho kết quả đúng của bài mẫu.

## 10. Biến thể hợp theo độ cao và rank

Nếu không nén đường đi, ta có thể lưu chiều cao cây tại gốc:

- Gắn cây thấp vào gốc cây cao thì chiều cao cây cao không đổi.
- Hai cây cùng chiều cao h được nối với nhau thì chiều cao gốc mới thành h+1.

Khi kết hợp với path compression, các đường cha có thể bị rút ngắn. Một giá trị chiều cao đã lưu từ những lần hợp trước có thể lớn hơn chiều cao thật hiện tại.

Trong cách cài chuẩn, ta **không tính lại chiều cao sau mỗi lần nén**. Thay vào đó, giữ một đại lượng lịch sử gọi là **rank**:

- Ban đầu rank của mỗi gốc bằng 0.
- Gắn gốc rank nhỏ vào gốc rank lớn.
- Chỉ tăng rank của gốc mới khi hai gốc có rank bằng nhau.
- Nén đường đi không sửa rank.

Rank vẫn là một cận trên của chiều cao và đủ cho phân tích cân bằng, nhưng không còn nhất thiết bằng chiều cao thật sau khi đã nén.

Vì vậy tên gọi “hợp theo độ cao” trong mã có nén thường cần được hiểu là hợp theo rank lịch sử, không phải luôn đo lại chiều cao của cây hiện tại.

### Rank không phải kích thước

Một tập có thể rất nhiều phần tử nhưng rank tương đối nhỏ. Không trả rank như số phần tử của tập.

Nếu cần cả union by rank và truy vấn kích thước, lưu thêm kích thước tại gốc và cập nhật nó khi hợp. Hai metadata phục vụ hai ý nghĩa khác nhau.

## 11. Mã lớp DSU theo rank

Lớp sau là một biến thể thay thế, không cần dùng đồng thời với lớp DSU theo kích thước của chương trình mẫu.

```cpp
#include <algorithm>
#include <numeric>
#include <vector>
using namespace std;

class DsuByRank {
private:
    vector<int> parent;
    vector<int> rankValue;

public:
    explicit DsuByRank(int n)
        : parent(n + 1), rankValue(n + 1, 0) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int v) {
        int root = v;
        while (parent[root] != root) {
            root = parent[root];
        }
        while (parent[v] != v) {
            int next = parent[v];
            parent[v] = root;
            v = next;
        }
        return root;
    }

    bool unite(int u, int v) {
        int a = find(u);
        int b = find(v);
        if (a == b) {
            return false;
        }

        if (rankValue[a] < rankValue[b]) {
            swap(a, b);
        }

        parent[b] = a;
        if (rankValue[a] == rankValue[b]) {
            ++rankValue[a];
        }
        return true;
    }

    bool same(int u, int v) {
        return find(u) == find(v);
    }
};
```

Cờ cùng gốc phải được kiểm tra trước bước so rank và tăng rank. Nếu hợp một đỉnh với chính nó rồi vẫn tăng rank do hai giá trị bằng nhau, rank không còn phản ánh các lần hợp độc lập.

Không tăng rank sau mọi lần hợp. Gắn một cây thấp hơn dưới cây cao không làm tăng cận chiều cao hiện có, nên rank gốc lớn giữ nguyên.

### Vì sao rank có cận logarit?

Một gốc rank 0 ban đầu có ít nhất một phần tử. Muốn tăng từ r lên r+1, phải hợp hai tập rời nhau đều có rank r.

Nếu mỗi tập rank r có ít nhất `2^r` phần tử, tập mới có ít nhất `2^(r+1)`. Quy nạp cho thấy rank r cần ít nhất `2^r` phần tử trong thành phần, nên rank không vượt logarit theo n.

Nén đường đi không xóa phần tử hay thay đổi rank, vì vậy quan hệ kích thước tối thiểu theo rank vẫn giữ. Đây là một cận dùng trong phân tích, không có nghĩa số phần tử của mọi tập luôn là lũy thừa của 2.

Kết hợp union by rank với path compression cũng có cận khấu hao theo alpha(n), như biến thể theo kích thước. Thường chọn một trong hai, không cần áp cả hai tiêu chí chọn hướng cùng lúc.

## 12. Minh họa rank khác chiều cao thật sau nén

Xét tám phần tử. Hợp từng cặp, rồi từng nhóm bốn, rồi hai nhóm bốn, luôn nối những gốc có rank bằng nhau:

```text
unite(1,2), unite(3,4), unite(5,6), unite(7,8)
unite(1,3), unite(5,7)
unite(1,5)
```

Với quy tắc giữ đối số gốc đầu khi hòa của mã, gốc 1 có rank 3. Một đường cha có thể là:

```text
8 -> 7 -> 5 -> 1
```

Gọi find(8) sẽ làm 8 và 7 trỏ trực tiếp về 1; những liên kết khác được cập nhật tùy các đường đã đi qua. Rank của gốc 1 vẫn bằng 3 dù cây có thể thấp hơn.

Nếu tiếp tục gọi find cho mọi phần tử, tất cả đỉnh không gốc đều có thể trỏ trực tiếp về gốc. Chiều cao lúc đó là 1, nhưng rank lịch sử không bị đổi về 1.

Tính lại chiều cao bằng cách duyệt cả cây sau mỗi find sẽ đánh mất mục đích tăng tốc. Cấu trúc không cần biết chiều cao chính xác để trả cùng tập hoặc giữ lựa chọn hợp cân bằng theo rank.
## 13. Chọn theo size hay rank?

Hai biến thể đều đủ để xây DSU nhanh khi kết hợp path compression.

| Nội dung | Union by size | Union by rank |
|---|---|---|
| Metadata dùng chọn hướng | Số phần tử của tập | Chỉ số lịch sử liên quan chiều cao |
| Khởi tạo | 1 ở mỗi gốc | 0 ở mỗi gốc |
| Hướng nối | Tập nhỏ vào tập lớn | Rank nhỏ vào rank lớn |
| Cập nhật khi hợp khác gốc | Cộng hai kích thước | Chỉ tăng khi hai rank bằng nhau |
| Có trả kích thước thành phần ngay không? | Có | Cần lưu thêm kích thước |
| Tác động của find lên metadata | Không đổi kích thước | Không đổi rank |
| Cận khấu hao khi có nén | Theo alpha(n) | Theo alpha(n) |

Nếu bài thường hỏi kích thước hoặc cần tổng hợp số phần tử, dùng size có một lợi ích trực tiếp là metadata đó đã cần cho đầu ra. Rank phù hợp khi chỉ cần phân hoạch và muốn dùng quy tắc cân bằng theo lịch sử chiều cao.

Không đổi tiêu chí tùy ý giữa các phép hợp rồi vẫn viện dẫn nguyên chứng minh đã chọn. Chẳng hạn, có lúc chọn theo size, có lúc bắt buộc gốc nhỏ nhất, có lúc chọn theo rank chưa được cập nhật đúng, sẽ không còn là một trong hai cấu trúc đã phân tích.

### Đại diện nhỏ nhất là một dữ liệu khác

Nếu đề yêu cầu số nhỏ nhất trong mỗi tập, không cần ép đại diện luôn là số nhỏ nhất. Có thể giữ `minimum[root]` và cập nhật:

```text
minimum[newRoot] = min(minimum[rootA], minimum[rootB])
```

khi hai gốc khác nhau được hợp, còn hướng nối vẫn theo size hoặc rank.

Tương tự với tổng trọng số, số đối tượng đặc biệt hoặc một cờ của thành phần: thông tin tổng hợp thuộc gốc mới. Không đọc metadata ở một phần tử tùy ý mà bỏ qua find.

Nếu gốc có vai trò ngữ nghĩa bắt buộc trong một thuật toán khác, cần thiết kế và phân tích theo vai trò đó. Không mặc nhiên gắn một gốc vào gốc lớn hơn chỉ để giữ tên đại diện mà vẫn coi độ cao được cân bằng.

## 14. Những lỗi làm sai phân hoạch hoặc kích thước

### Không tìm gốc trước khi hợp

Đặt `parent[u]=v` với u không phải gốc có thể chuyển riêng một nhánh, làm những phần tử trước đó cùng tập bỗng bị tách ra.

Ví dụ cây có `parent[2]=1`, `parent[3]=1`. Gán `parent[2]=4` không hợp cả tập `{1,2,3}` với `{4}`; nó chỉ kéo 2 sang cây khác. Cách đúng nối gốc của hai tập.

### Không kiểm tra a bằng b

Nếu `a==b` rồi vẫn thực hiện `size[a]+=size[b]`, kích thước bị nhân đôi dù tập không có thêm phần tử. Số thành phần cũng sẽ giảm sai nếu không chặn nhánh đó.

Ca `n=1`, `unite(1,1)` phải giữ kích thước 1, số thành phần 1 và trả false. Ca hai đỉnh đã cùng tập nhưng được hợp lại kiểm tra cùng lỗi trong một tình huống ít hiển nhiên hơn.

### So cha trực tiếp thay cho gốc

Với `4->3->1` và `2->1`, cha trực tiếp của 4 khác cha của 2 nhưng chúng cùng tập. Kết quả đúng phải dựa vào find.

### Cộng nhầm kích thước vào gốc cũ

Nếu đã chọn a làm gốc mới và đặt `parent[b]=a`, cập nhật cần là `size[a]+=size[b]`, không phải ngược lại.

Nếu dùng swap để đổi hai gốc, mọi metadata liên quan phải được đọc theo hai biến đã swap. Không lấy size từ các đối số u, v ban đầu vì chúng có thể không phải gốc.

### Cập nhật size theo số con sau nén

Một gốc có hai con trực tiếp vẫn có thể chứa hàng trăm phần tử trong các cây con. Size là số phần tử của tập, không phải số con. Nén làm số con trực tiếp thay đổi mà số phần tử không đổi.

### Tăng rank trong mọi phép hợp

Hợp cây rank thấp vào cây rank cao không cần tăng rank. Tăng tùy ý làm rank mất quan hệ với độ cao và số phần tử tối thiểu mà phân tích dùng.

### Đặt rank bằng 0 sau find

Nén làm cây ngắn hơn, nhưng rank lịch sử không được tính lại theo một đường vừa đi qua. Chỉ vì find(v) đưa v sát gốc không có nghĩa mọi nhánh khác của cây đã phẳng.

### Trả v ban đầu thay vì gốc

Trong bản find lặp, cần trả root đã tìm. Một hàm chỉ sửa cha nhưng trả nhầm chỉ số ban đầu khiến same và unite nhận đại diện không nhất quán.

### Chưa khởi tạo toàn bộ cha

Một vector mặc định toàn 0 không phải phân hoạch gồm n tập đơn. Với đánh số 1..n, phải đặt `parent[v]=v` cho từng phần tử, bằng vòng lặp hoặc iota như mã chính.

### Giữ dữ liệu của test trước

Một bài có nhiều test cần tạo DSU mới theo n hoặc đặt lại đầy đủ parent, size/rank và số thành phần. Chỉ xóa một mảng còn để componentCount cũ cũng làm kết quả sai.

## 15. Những điều DSU cơ bản không lưu

### Cây cha không phải cây cạnh gốc của đồ thị

Nối gốc b vào gốc a là một liên kết đại diện. Không có yêu cầu cạnh `(a,b)` đã xuất hiện trong đầu vào.

Sau nén, một phần tử có thể trỏ thẳng tới đại diện dù đồ thị không có cạnh trực tiếp giữa hai đỉnh đó. Vì vậy không dùng chuỗi parent để in một đường đi qua các cạnh thật của đồ thị.

Nếu cần đường đi làm chứng, cây khung hoặc thông tin cạnh được chọn, phải lưu dữ liệu phù hợp riêng theo thuật toán của bài.

### Không tự xóa cạnh hoặc tách tập

DSU chỉ hợp đã chủ động quên nhiều thông tin về cách các đỉnh nối với nhau. Xóa một cạnh đồ thị không đồng nghĩa đặt một parent về chính nó: cạnh cha có thể không phải cạnh đồ thị, và trong đồ thị còn có những đường nối khác.

Một bài có xóa hoặc hiệu lực theo thời gian có thể cần hướng ngoại tuyến, rollback DSU hoặc một cấu trúc khác. Các biến thể đó có hợp đồng riêng; path compression tạo nhiều phép sửa cha nên không tự ghép vào một cơ chế hoàn tác chỉ ghi một liên kết hợp.

Mã trong bài chỉ dành cho luồng thêm và truy vấn đã mô tả.

### Không kiểm tra đường đi có hướng

Hợp hai đầu của một cạnh có hướng chỉ bỏ qua hướng và gộp chúng theo quan hệ vô hướng tương ứng. Nó không trả lời u có đi theo cạnh có hướng tới v hay không.

Quan hệ cùng tập của DSU là đối xứng. Khả năng tới được trong đồ thị có hướng nói chung không đối xứng, nên không thể được thay trực tiếp bằng same.

### Không liệt kê mọi phần tử của tập chỉ từ một ô size

Size cho số lượng, không phải danh sách. Nếu chỉ cần liệt kê cuối cùng sau mọi phép hợp, có thể duyệt toàn bộ v, tính find(v) rồi gom theo gốc. Việc đó có chi phí theo số phần tử được duyệt và lưu.

Nếu cần liệt kê thành viên sau từng thao tác, phải tính khối lượng đầu ra và thiết kế bổ sung. DSU không biến một yêu cầu in s phần tử thành O(1).

## 16. Ca kiểm tra nhỏ có chủ đích

Mỗi hàng dưới là một dãy thao tác độc lập trên n phần tử. Các kết quả nói về ý nghĩa tập, không bắt buộc gốc có mã nào nếu chưa chốt quy tắc hòa.

| n | Các thao tác chính | Kết quả cần có | Điều cần kiểm tra |
|---:|---|---|---|
| 1 | Chưa hợp gì | size(1)=1, components=1 | Cơ sở một phần tử |
| 1 | unite(1,1) | false, size=1, components=1 | Không tự nhân đôi size |
| 2 | same(1,2), unite(1,2), same(1,2) | false, true, true | Hợp hai tập riêng |
| 3 | unite(1,2) hai lần | Lần hai false, size(2)=2, components=2 | Hợp lặp |
| 4 | unite(1,2), unite(3,4), unite(2,4) | Mọi size=4, components=1 | Hợp qua đỉnh không gốc |
| 5 | unite(1,2), unite(2,3), unite(3,4) | 1..4 cùng tập, 5 riêng | Chuỗi liên thông |
| 4 | unite(1,2), unite(3,4), chỉ find nhiều lần | Phân hoạch vẫn gồm hai tập size 2 | Find không đổi tập |
| 6 | Dãy thao tác trong đề mẫu | Đầu ra mẫu | Kết hợp truy vấn và cạnh dư |
| 8 | Các phép hợp cân bằng ở mục rank | Một tập size 8, rank gốc 3 trước/sau nén trong biến thể rank | Rank không giảm theo nén |

### Một ca để phân biệt size ở gốc và ở đỉnh thường

Với biến thể theo size, hợp `(1,2)`, `(3,4)`, rồi `(1,3)`. Sau đó hỏi kích thước qua 2, 3, 4 đều phải bằng 4.

Các ô size của đỉnh không gốc có thể vẫn là 1 hoặc 2. Điều đó không sai nếu hàm componentSize luôn đọc ở find(v). Chỉ kiểm tra toàn mảng size có cùng giá trị tại mọi thành viên sẽ tạo một yêu cầu không có trong thiết kế.

### Các ca giới hạn để kiểm tra cấu trúc

- Không có thao tác hợp: mọi phần tử giữ size 1, số thành phần n.
- Hợp đủ để nối mọi phần tử: số thành phần 1, mọi truy vấn cùng tập đúng.
- Thêm lại cùng một cạnh rất nhiều lần: kích thước và số thành phần không đổi sau lần hợp đầu thành công.
- Dùng cả thứ tự đối số `(u,v)` và `(v,u)` trên các bản DSU độc lập: phân hoạch kết quả phải giống nhau, gốc nội bộ có thể khác.
- Hợp các nhóm kích thước bằng nhau theo từng vòng: tạo các đường không phẳng để các lời gọi find thật sự thực hiện nén.

Chỉ hợp liên tiếp `(1,2),(2,3),...` chưa chắc tạo cây sâu với mã đã cân bằng; phần lớn lần sau có thể cùng gắn vào một gốc lớn. Không dùng riêng hình dạng của một luồng dễ để kiểm chứng cận tổng quát.

## 17. Đối chiếu với BFS hoặc nhãn tập trên dữ liệu nhỏ

Một bộ đối chiếu độc lập có thể giữ ma trận cạnh của đồ thị nhỏ, chẳng hạn n<=20.

Sau mỗi thao tác thêm cạnh:

1. Ghi cả hai hướng trong ma trận vì đồ thị vô hướng.
2. Dùng BFS hoặc DFS để gán nhãn thành phần cho toàn bộ đỉnh.
3. Đếm số đỉnh theo từng nhãn và số nhãn khác nhau.
4. So với DSU.

Với mọi cặp u, v, kiểm tra:

\[
find(u)=find(v)
\quad\Longleftrightarrow\quad
label[u]=label[v].
\]

Với từng v, so componentSize(v) với số đỉnh của nhãn tương ứng. So components với số thành phần mà BFS tìm được.

Tự nối và cạnh trùng không làm quan hệ liên thông của ma trận đổi; đó là các trường hợp nên chủ động tạo trong dãy thử.

### Nếu chỉ muốn một mô hình tập đơn giản

Có thể dùng mảng nhãn ban đầu `label[v]=v`. Khi hợp hai nhãn khác nhau, duyệt mọi phần tử và đổi một nhãn thành nhãn kia.

Cách này tốn O(n) mỗi lần hợp nhưng rất trực tiếp trên dữ liệu nhỏ. Nó không dùng cây cha hoặc cùng quy tắc nén, nên phù hợp để tìm lỗi trong hiện thực DSU.

Không dùng bản DSU thứ hai sao chép cùng hàm unite rồi coi đó là đối chiếu hoàn toàn độc lập: cả hai có thể chứa cùng lỗi gốc hoặc cùng sai cập nhật size.

### Kiểm tra find nhiều lần

Đối chiếu khả năng cùng tập trước và sau những lượt gọi find trên nhiều đỉnh theo thứ tự khác nhau. Phân hoạch và kích thước phải giữ nguyên.

Nếu muốn kiểm tra riêng nén đầy đủ trong mã hai lượt, ghi lại những đỉnh trên đường trước khi gọi và xác nhận cha của chúng trỏ về gốc sau đó. Không áp yêu cầu này nguyên vẹn cho một biến thể chỉ nén từng phần như path halving.

Các ca và cách đối chiếu trong bài được trình bày để tự kiểm tra bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy mã, benchmark hay nhận một kết quả AC từ hệ thống chấm.

## 18. Các tính chất kiểm tra metadata

### Số thành phần giảm đúng theo các lần hợp thành công

Nếu có k lời gọi unite trả true, thì:

\[
components=n-k.
\]

Số đó luôn nằm trong `1..n` với n>=1. Hợp lặp hoặc tự hợp trả false, không làm giảm.

Đếm số cạnh đã nhập thay cho số lần hợp thành công sẽ sai khi cạnh dư nối các đỉnh vốn cùng thành phần.

### Tổng kích thước ở các gốc bằng n

Lấy mỗi gốc r hiện tại đúng một lần rồi cộng size[r]. Kết quả phải bằng n.

Không cộng size ở mọi đỉnh: các ô không gốc có thể là dữ liệu lịch sử và sẽ bị tính trùng. Cũng không dùng số con trực tiếp thay size.

### Kích thước qua mọi thành viên phải nhất quán

Nếu same(u,v) đúng, componentSize(u) và componentSize(v) phải bằng nhau. Nếu một tập có size s, quét toàn miền và đếm những đỉnh có cùng gốc sẽ cho đúng s trên bộ kiểm tra nhỏ.

### Tính idempotent của find

Về kết quả đại diện:

\[
find(find(v))=find(v).
\]

Gốc trả ra phải tự trỏ ở thời điểm kiểm tra. Gọi find thêm có thể sửa cha nhưng không thể đưa v sang một tập khác khi không có unite xen giữa.

Sau một phép hợp, đại diện của tập cũ có thể thay đổi. Không lưu gốc cũ rồi mãi coi nó là một định danh đại diện hiện tại; muốn dùng lại phải tìm gốc hiện thời.

### Quan hệ cùng tập có tính tương đương

- same(v,v) luôn đúng.
- same(u,v) bằng same(v,u).
- Nếu u cùng v và v cùng w, u cùng w.

Đây là những tính chất cần có của phân hoạch. Chúng không thay thế đối chiếu toàn bộ với dữ liệu gốc: một DSU sai gộp hết mọi đỉnh ngay từ đầu cũng thỏa ba tính chất này nhưng trả sai bài toán.

## 19. Quy trình cài và gỡ lỗi DSU

1. Chốt miền chỉ số phần tử và khởi tạo mỗi phần tử thành một gốc.
2. Viết find trước, kiểm tra điều kiện dừng tại gốc.
3. Thêm nén đường đi với cách lưu đường cũ hoặc phép gán trả về đúng.
4. Chọn size hoặc rank làm tiêu chí hướng nối, định nghĩa metadata rõ ràng.
5. Trong unite, tìm cả hai gốc và trả ngay khi bằng nhau.
6. Chỉ cập nhật metadata của gốc mới và giảm số thành phần khi hợp thật sự.
7. Mọi truy vấn metadata của tập đều đi qua find.
8. Đối chiếu hợp lặp, tự hợp, giá trị qua đỉnh không gốc và dữ liệu nhiều test.
9. Kiểm tra yêu cầu bài có thật sự chỉ cần hợp tập hay còn xóa, hướng cạnh hoặc đường đi làm chứng.

Nếu nhận WA ở kích thước nhưng liên thông đúng, kiểm tra cập nhật size, trường hợp cùng gốc và việc đọc size ở find(v). Nếu chương trình không dừng trong find, kiểm tra chu trình cha do nối đỉnh không gốc hoặc sai khởi tạo.

Nếu TLE trong một bài chỉ hợp và tìm, kiểm tra đã thật sự có phép gán nén chưa, hướng hợp có dùng metadata của gốc không và có đang duyệt toàn bộ thành viên sau mỗi phép hợp hay không.

Bản find đệ quy không tự sai. Nhưng nếu cây có thể lệch vì thiếu cân bằng, cả thời gian đi cha lẫn ngăn xếp có thể lớn. Bản lặp tránh khung đệ quy nhưng vẫn cần kỹ thuật cân bằng để có bảo đảm thời gian tốt.

## 20. Câu hỏi tự kiểm tra

### Câu 1: parent[u] khác parent[v] có chứng minh u và v khác tập không?

**Gợi ý giải:** Không. Cha trực tiếp có thể khác nhau nhưng đường cha vẫn về cùng gốc. Cần so find(u) và find(v).

### Câu 2: Nén đường đi có làm giảm số thành phần không?

**Gợi ý giải:** Không. Nó chỉ sửa liên kết bên trong cùng một cây. Chỉ một phép hợp hai gốc khác nhau mới giảm số thành phần.

### Câu 3: Khi hợp theo size, vì sao phải tìm gốc trước khi so kích thước?

**Gợi ý giải:** Size được bảo đảm có nghĩa tại gốc. Một đỉnh thường có thể giữ kích thước lịch sử, không phải kích thước thành phần hiện tại. Cũng chỉ nối hai gốc mới hợp đầy đủ hai tập mà không tách cây cũ.

### Câu 4: Unite hai đỉnh vốn cùng tập cần cập nhật size hay rank không?

**Gợi ý giải:** Không. Phân hoạch không đổi. Tăng size hoặc rank trong nhánh đó làm metadata sai, và giảm số thành phần cũng sai.

### Câu 5: Vì sao rank có thể khác chiều cao thật sau path compression?

**Gợi ý giải:** Nén rút ngắn các đường mà không tính lại rank. Rank được giữ như một chỉ số lịch sử và cận trên phục vụ cân bằng, không phải phép đo chiều cao hiện thời.

### Câu 6: Union by size có nghĩa là phần tử mới luôn làm con trực tiếp của gốc không?

**Gợi ý giải:** Không. Khi hợp, ta nối gốc của cả cây nhỏ vào gốc cây lớn. Các phần tử bên trong cây nhỏ có thể giữ các liên kết cũ cho tới khi find nén đường của chúng.

### Câu 7: Vì sao O(alpha(n)) nên được gọi là khấu hao thay vì O(1) xấu nhất mỗi lần?

**Gợi ý giải:** Bảo đảm phân tích tổng chi phí cả dãy thao tác. Một lời gọi riêng vẫn có thể đi qua nhiều cha; các lời gọi trước và sau chia sẻ lợi ích của việc nén.

### Câu 8: Có thể in đường đi thật của đồ thị bằng cách đi theo parent không?

**Gợi ý giải:** Không. Cạnh cha là liên kết đại diện của DSU và có thể được sửa khi nén; nó không nhất thiết là cạnh đầu vào. Muốn đường đi thật phải giữ thông tin đồ thị hoặc một cấu trúc làm chứng phù hợp.