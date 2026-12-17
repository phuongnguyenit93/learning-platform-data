# Thiết kế DSU rollback và ghi lại thay đổi để hoàn tác

DSU thông thường hợp các tập rời nhau nhưng không cung cấp thao tác quay lại trước một lần hợp. Trong tìm kiếm theo nhánh, duyệt cây phiên bản hoặc xử lý kết nối ngoại tuyến, ta thường cần thử một số quan hệ, trả lời câu hỏi rồi khôi phục trạng thái trước khi chuyển sang nhánh khác.

DSU rollback giải quyết nhu cầu ấy bằng cách ghi lại những ô dữ liệu đã đổi. Một snapshot chỉ lưu vị trí hiện tại trong lịch sử; khi hoàn tác, ta lấy các bản ghi ra theo thứ tự ngược và khôi phục giá trị cũ. Không cần sao chép toàn bộ mảng parent và size ở mỗi nhánh.

Bài học xây dựng một phiên bản C++17 dùng union by size, find không nén đường đi, snapshot theo độ dài lịch sử và rollback về mốc. Ví dụ chính hỗ trợ các checkpoint lồng nhau; các phần sau kết nối thiết kế này với cây phiên bản và bài thêm, xóa cạnh ngoại tuyến.

## 1. Nhu cầu hoàn tác xuất hiện ở đâu?

Giả sử trước một nhánh tìm kiếm, các đỉnh 1 và 2 đã cùng nhóm, còn 3 riêng. Nhánh A thử hợp 2 với 3 rồi hỏi liên thông. Sau khi xong nhánh A, nhánh B cần nhìn thấy đúng trạng thái cũ, trong đó 3 chưa nhập vào nhóm của 1, 2.

Có hai cách trực tiếp:

```text
Sao chép toàn bộ DSU trước khi đi vào mỗi nhánh.
Hoặc chỉ ghi những thay đổi mà nhánh đã thực hiện rồi hoàn tác chúng.
```

Nếu n lớn và số nhánh nhiều, sao chép O(n) phần tử ở mỗi nhánh có thể vượt thời gian hoặc bộ nhớ. Một lần union thật sự chỉ sửa một số ít trường, nên ghi phần thay đổi thường rẻ hơn nhiều.

Rollback thích hợp với quá trình có phạm vi lồng nhau:

```text
Lưu mốc.
Thực hiện các thay đổi tạm thời.
Xử lý bên trong phạm vi, có thể tạo thêm phạm vi con.
Hoàn tác về mốc khi rời phạm vi.
```

Thứ tự khôi phục là vào sau ra trước. Vì vậy lịch sử thường được lưu bằng vector đóng vai trò stack.

DSU có rollback và snapshot theo lịch sử được giới thiệu trong [USACO Guide: Offline Deletion](https://usaco.guide/adv/offline-del).

## 2. Những thay đổi nhỏ của một lần union

Dùng biểu diễn:

```text
parent[v]: cha trực tiếp của v.
size[r]: số đỉnh của thành phần khi r là gốc.
components: số thành phần hiện tại.
```

Ban đầu:

```text
parent[v] = v.
size[v] = 1.
components = n.
```

Khi hợp hai gốc khác nhau a, b, sau khi chọn a là gốc của nhóm lớn hơn:

```text
parent[b] = a.
size[a] = size[a] + size[b].
components = components - 1.
```

Các ô parent khác không cần sửa nếu find không nén đường đi. Size của b không bị thay đổi; từ lúc b không còn là gốc, ô đó không được đọc như size của thành phần hiện hành.

Để hoàn tác lần hợp này, chỉ cần biết:

```text
b: gốc đã bị gắn làm con.
a: gốc sống sót tại lúc hợp.
size[a] trước khi hợp.
```

Vì b chắc chắn là gốc trước khi hợp, parent cũ của b bằng chính b. Số thành phần luôn giảm đúng 1 trong một lần hợp thành công, nên có thể khôi phục bằng tăng 1.

Không nhất thiết phải lưu mọi giá trị cũ nếu một giá trị được suy ra chắc chắn từ bất biến. Nhưng những gì không suy ra được phải được ghi trước khi bị ghi đè.

## 3. Vì sao hoàn tác theo thứ tự ngược?

Giả sử:

```text
Hợp A và B thành AB.
Sau đó hợp AB với C thành ABC.
```

Muốn khôi phục trước cả hai lần hợp, trước hết phải trả ABC về AB và C, rồi mới trả AB về A và B.

Bản ghi của lần hợp A, B biết trạng thái ngay trước lần đó, không phải một cách tách tùy ý trong một trạng thái lớn hơn đã có nhiều thay đổi khác. LIFO bảo đảm khi xử lý bản ghi cũ, mọi thay đổi sau nó đã được tháo bỏ.

Điều này cũng giải thích vì sao gốc a trong một bản ghi có thể được dùng để khôi phục size[a]. A có thể đã trở thành con của một gốc khác ở bước sau, nhưng bước sau ấy sẽ được hoàn tác trước. Đến lượt bản ghi a, b, cấu trúc đã quay về đúng bối cảnh ngay sau lần hợp của bản ghi đó.

Không cần gọi find(a) hoặc find(b) trong rollback để tìm một gốc “mới”. Bản ghi chứa đúng các ô đã sửa; hoàn tác phải khôi phục chính các ô ấy theo thứ tự, không sửa một đại diện suy ra từ trạng thái chưa được trả lại đầy đủ.

## 4. Vì sao không dùng find có nén đường đi trong phiên bản cơ bản?

Nén đường đi của DSU thông thường sửa nhiều ô parent ngay trong một truy vấn find. Nếu chỉ ghi lịch sử union mà không ghi những thay đổi ấy, rollback không thể khôi phục đầy đủ cấu trúc cũ.

### Phản ví dụ cụ thể

Ban đầu hợp 1 với 2, hợp 3 với 4. Giả sử có:

```text
parent[2] = 1.
parent[4] = 3.
1 và 3 là hai gốc riêng, mỗi nhóm có size 2.
```

Lưu snapshot. Sau đó hợp hai nhóm bằng cách đặt parent[3] bằng 1:

```text
4 → 3 → 1.
```

Nếu find(4) nén đường đi, nó đặt:

```text
parent[4] = 1.
```

Rollback bản ghi union chỉ đặt parent[3] về 3 và size[1] về 2. Parent[4] vẫn bằng 1, nên 4 còn bị xem là cùng nhóm với 1, trong khi trạng thái snapshot yêu cầu 4 thuộc nhóm của 3.

Cấu trúc đã sai dù phép hoàn tác một lần union nhìn có vẻ đúng.

### Có thể ghi cả nén đường đi không?

Về nguyên tắc, có thể ghi mọi ô parent bị sửa khi find và hoàn tác chúng. Nhưng số bản ghi, chi phí truy vấn và lập luận thời gian sẽ thay đổi. Những lần nén được hoàn tác có thể phải thực hiện lại ở các nhánh khác, nên không tự giữ được phân tích O(alpha(n)) của chuỗi union-find thông thường.

Phiên bản cơ bản chọn cách đơn giản hơn:

```text
Find chỉ đọc parent.
Union by size kiểm soát chiều cao.
Lịch sử chỉ ghi các lần union thành công.
```

Không nói rằng nén đường đi là bất khả thi với mọi thiết kế hoàn tác; điều cần tránh là thêm nó vào đoạn mã hiện tại mà không ghi các thay đổi và không phân tích lại chi phí.

## 5. Union by size vẫn giữ chiều cao logarithm

Khi gắn gốc của nhóm nhỏ hơn vào nhóm lớn hơn, với mỗi đỉnh nằm trong nhóm bị gắn, kích thước nhóm chứa nó ít nhất tăng gấp đôi.

Một đỉnh bắt đầu ở nhóm size 1. Nếu độ sâu tăng d lần do nhóm của nó được gắn làm con, nhóm hiện tại có ít nhất `2^d` đỉnh. Vì tổng số đỉnh là n:

```text
d ≤ floor(log2 n).
```

Find không nén đường đi vẫn chỉ đi qua O(log(n + 1)) cha trong trường hợp xấu nhất.

Rollback khôi phục một trạng thái trước đó vốn đã được tạo bởi cùng quy tắc hợp. Trên mỗi trạng thái hiện hành, cận chiều cao vẫn đúng. Không cần dựa vào lợi ích nén đường đi còn tích lũy qua các nhánh.

Size ở gốc phải được hoàn tác chính xác. Nếu chỉ tách parent mà giữ size quá lớn, các truy vấn kích thước sai và lập luận lựa chọn cây nhỏ theo kích thước thật cũng không còn đúng.

## 6. Snapshot là độ dài lịch sử, không phải bản sao DSU

Dùng history làm vector các lần hợp thành công chưa bị hoàn tác:

```cpp
std::size_t snapshot() const {
    return history.size();
}
```

Giá trị trả về là một mốc token. Rollback về token nghĩa là bỏ các bản ghi ở phía sau mốc:

```text
Trong khi history.size() > token:
    Đọc bản ghi cuối.
    Xóa bản ghi ấy khỏi lịch sử.
    Khôi phục các trường đã đổi.
```

Nếu token bằng kích thước hiện tại, không phải làm gì. Nếu token bằng 0, trả DSU về trạng thái cơ sở trước mọi union đang được ghi.

Snapshot O(1) vì chỉ lấy một số. Nó không lưu mảng parent, không chép các nhóm và không tốn O(n) cho mỗi lần gọi.

### Những token nào được phép dùng?

Token phải biểu diễn một tiền tố của **lịch sử hiện hành**, thường là một checkpoint của phạm vi cha còn đang hoạt động. Kiểm tra `token <= history.size()` chỉ là điều kiện số học cần, chưa chứng minh token thuộc đúng nhánh.

Ví dụ lưu token ở một nhánh, rollback về trước nhánh ấy rồi tạo một nhánh khác có cùng số bản ghi. Giá trị số của token cũ có thể lại bằng độ dài hiện tại, nhưng nội dung lịch sử tương ứng không còn là trạng thái cũ.

Không dùng token như mã phiên bản tồn tại vĩnh viễn và có thể nhảy tới bất kỳ lúc nào. Sau rollback, các thay đổi đã bỏ không được giữ để redo. Muốn đi lại nhánh đó phải thực hiện lại những phép cập nhật tương ứng, hoặc dùng một cấu trúc có cơ chế phiên bản khác.

## 7. Union không thay đổi nhóm và ý nghĩa của undo

Nếu find(u) bằng find(v), thao tác union không sửa parent, size hay components. Với snapshot theo số thay đổi, có thể không ghi gì vào history:

```cpp
if (a == b) {
    return false;
}
```

Rollback về một token vẫn đúng: không có dữ liệu nào cần khôi phục cho lần gọi không thay đổi trạng thái.

Nhưng điều này khác với giao diện “undo đúng một lần gọi UNION gần nhất”.

### Ví dụ làm lộ sự khác nhau

```text
UNION 1 2: thành công, history có một bản ghi.
UNION 1 2: không đổi gì, history vẫn có một bản ghi.
```

Nếu undo một bản ghi ngay bây giờ, ta tách 1 và 2. Nếu yêu cầu là undo lần gọi UNION thứ hai, trạng thái lẽ ra vẫn giữ 1, 2 cùng nhóm vì lần gọi ấy không làm gì.

Hai giao diện đều có thể đúng nếu được định nghĩa nhất quán:

| Giao diện | Cách xử lý lời gọi không đổi trạng thái |
|---|---|
| Rollback về snapshot độ dài lịch sử | Có thể không lưu bản ghi cho lời gọi không đổi |
| Undo mỗi lần gọi union | Lưu một marker cho lần không đổi, hoặc lưu token trước mỗi lời gọi vào một stack riêng |

Đoạn mã của bài dùng giao diện snapshot và rollback về mốc. Không gọi pop history một lần cho mỗi yêu cầu union rồi giả định hai số lượng luôn bằng nhau.

## 8. Đề bài checkpoint lồng nhau

Có n đỉnh, ban đầu mỗi đỉnh là một nhóm riêng. Thực hiện q lệnh:

| Lệnh | Ý nghĩa |
|---|---|
| `UNION u v` | Hợp hai nhóm chứa u, v; cùng nhóm thì giữ nguyên |
| `SNAP` | Lưu checkpoint của trạng thái hiện tại lên stack checkpoint |
| `ROLLBACK` | Nếu còn checkpoint, khôi phục về checkpoint gần nhất rồi xóa checkpoint đó; nếu không có thì giữ nguyên |
| `SAME u v` | In YES nếu u, v cùng nhóm, ngược lại in NO |
| `SIZE v` | In số đỉnh trong nhóm chứa v |
| `COUNT` | In số nhóm hiện có |

UNION, SNAP và ROLLBACK không in gì. Checkpoint có thể lồng nhau; hoàn tác checkpoint trong chỉ khôi phục các thay đổi sau checkpoint ấy và không làm mất checkpoint ngoài còn nằm trong stack.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
1 ≤ u, v ≤ n
```

Đầu vào gồm `n q`, sau đó q dòng lệnh. Các đỉnh dùng số từ 1 đến n.

Ví dụ:

```text
Input
5 16
SNAP
UNION 1 2
UNION 2 3
SIZE 1
SNAP
UNION 3 4
SAME 1 4
UNION 1 3
COUNT
ROLLBACK
SAME 1 4
SIZE 2
ROLLBACK
COUNT
SAME 1 3
SIZE 1

Output
3
YES
2
NO
3
5
NO
1
```

Checkpoint ngoài được lưu khi chưa có lần hợp nào. Checkpoint trong được lưu sau khi nhóm `{1,2,3}` đã hình thành.

Trong phạm vi trong, hợp thêm đỉnh 4; lệnh UNION 1 3 không tạo thay đổi. ROLLBACK đầu tiên chỉ tách 4 ra, giữ nhóm `{1,2,3}`. ROLLBACK thứ hai trả mọi đỉnh về nhóm đơn.

Những kết quả đã in ở quá khứ không bị xóa khi rollback. Lệnh chỉ thay trạng thái dùng cho các câu hỏi tiếp theo.

## 9. Cấu trúc bản ghi tối thiểu

```cpp
struct Change {
    int child;
    int parentRoot;
    int oldParentSize;
};
```

Trong một lần hợp thành công:

```text
child là gốc nhỏ đã bị gắn.
parentRoot là gốc được giữ.
oldParentSize là size của gốc được giữ trước khi cộng.
```

Ghi bản cũ trước khi sửa:

```cpp
history.push_back({b, a, componentSize[a]});
parent[b] = a;
componentSize[a] += componentSize[b];
--componentCount;
```

Hoàn tác:

```cpp
Change change = history.back();
history.pop_back();
parent[change.child] = change.child;
componentSize[change.parentRoot] = change.oldParentSize;
++componentCount;
```

Size của child không cần lưu trong phiên bản này vì không bị sửa lúc gắn làm con, và không được sửa khi nó là nút không phải gốc. Nếu thêm những thao tác sửa trường đó, nhận xét này cần được xét lại.

Lưu số nguyên chỉ số cùng giá trị cũ tránh phải giữ con trỏ tới phần tử của các vector có thể được cấp lại. Vector parent và size ở đây có kích thước cố định sau khởi tạo; vector history có thể tăng, nhưng Change được đọc bằng giá trị trước khi pop, không giữ tham chiếu tới một bản ghi đã bị xóa.

## 10. Chương trình C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <cstddef>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

class RollbackDSU {
private:
    struct Change {
        int child;
        int parentRoot;
        int oldParentSize;
    };

    std::vector<int> parent;
    std::vector<int> componentSize;
    std::vector<Change> history;
    int componentCount;

public:
    explicit RollbackDSU(int n)
        : parent(n + 1), componentSize(n + 1, 1), componentCount(n) {
        std::iota(parent.begin(), parent.end(), 0);
        componentSize[0] = 0;
    }

    int find(int vertex) const {
        while (parent[vertex] != vertex) {
            vertex = parent[vertex];
        }
        return vertex;
    }

    bool unite(int u, int v) {
        int a = find(u);
        int b = find(v);
        if (a == b) {
            return false;
        }

        if (componentSize[a] < componentSize[b]) {
            std::swap(a, b);
        }

        history.push_back({b, a, componentSize[a]});
        parent[b] = a;
        componentSize[a] += componentSize[b];
        --componentCount;
        return true;
    }

    std::size_t snapshot() const {
        return history.size();
    }

    // token phải là mốc còn hợp lệ trên nhánh lịch sử hiện tại.
    void rollback(std::size_t token) {
        while (history.size() > token) {
            Change change = history.back();
            history.pop_back();
            parent[change.child] = change.child;
            componentSize[change.parentRoot] = change.oldParentSize;
            ++componentCount;
        }
    }

    bool same(int u, int v) const {
        return find(u) == find(v);
    }

    int size(int vertex) const {
        return componentSize[find(vertex)];
    }

    int components() const {
        return componentCount;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    std::cin >> n >> queryCount;

    RollbackDSU dsu(n);
    std::vector<std::size_t> checkpoints;

    for (int query = 0; query < queryCount; ++query) {
        std::string command;
        std::cin >> command;

        if (command == "UNION") {
            int u, v;
            std::cin >> u >> v;
            dsu.unite(u, v);
        } else if (command == "SNAP") {
            checkpoints.push_back(dsu.snapshot());
        } else if (command == "ROLLBACK") {
            if (!checkpoints.empty()) {
                std::size_t token = checkpoints.back();
                checkpoints.pop_back();
                dsu.rollback(token);
            }
        } else if (command == "SAME") {
            int u, v;
            std::cin >> u >> v;
            std::cout << (dsu.same(u, v) ? "YES" : "NO") << '\n';
        } else if (command == "SIZE") {
            int vertex;
            std::cin >> vertex;
            std::cout << dsu.size(vertex) << '\n';
        } else if (command == "COUNT") {
            std::cout << dsu.components() << '\n';
        }
    }

    return 0;
}
```

Find được đánh dấu const vì chỉ đọc và không nén đường đi. Các truy vấn SAME, SIZE không thêm bản ghi lịch sử. Ô 0 không phải đỉnh thật và không xuất hiện trong lệnh hợp lệ.

RollbackDSU không quản lý danh sách checkpoint bên trong; nó chỉ hiểu token lịch sử. Main dùng stack checkpoints để bảo đảm mọi token được truyền vào còn là mốc tổ tiên của nhánh hiện hành.

Lưu snapshot nhiều lần khi history chưa thay đổi có thể tạo nhiều checkpoint cùng token. Điều đó hợp lệ: ROLLBACK một checkpoint như vậy có thể không bỏ bản ghi nào nhưng vẫn tiêu thụ đúng một mốc theo đề.

Nếu không có SNAP nào, ROLLBACK trong chương trình giữ nguyên theo quy tắc của đề mẫu. Đây là quy ước của giao diện, không phải một cách tự suy ra những lần hợp nào nên được xóa.

## 11. Theo dõi chính xác lịch sử trong ví dụ

Giả sử khi hai nhóm bằng size, gốc của đối số thứ nhất được giữ như mã mẫu.

| Thao tác | Bản ghi mới `(child, parentRoot, oldParentSize)` | Độ dài history | Số nhóm |
|---|---|---:|---:|
| Khởi tạo | Không có | 0 | 5 |
| SNAP ngoài | Chỉ lưu token 0 ở stack checkpoint | 0 | 5 |
| UNION 1 2 | `(2, 1, 1)` | 1 | 4 |
| UNION 2 3 | `(3, 1, 2)` | 2 | 3 |
| SNAP trong | Chỉ lưu token 2 | 2 | 3 |
| UNION 3 4 | `(4, 1, 3)` | 3 | 2 |
| UNION 1 3 | Không có, hai gốc đã bằng nhau | 3 | 2 |

Các câu hỏi không đổi bảng. Khi ROLLBACK trong về token 2:

```text
Lấy bản ghi (4, 1, 3).
Đặt parent[4] = 4.
Đặt size[1] = 3.
Tăng số nhóm từ 2 thành 3.
History còn hai bản ghi, đúng bằng token nên dừng.
```

Khi ROLLBACK ngoài về token 0:

```text
Lấy (3, 1, 2), tách 3 và trả size[1] về 2.
Lấy (2, 1, 1), tách 2 và trả size[1] về 1.
```

Mọi đỉnh trở lại nhóm đơn. Thứ tự ngược bảo đảm kích thước được trả qua các mức 4, 3, 2, 1 đúng lịch sử, không suy lại từ một cây đã bị sửa tùy ý.

Lệnh UNION 1 3 không có bản ghi cần tháo, nhưng nó cũng không làm sai số lần rollback vì vòng lặp dừng theo token, không theo số lệnh đã gọi.

## 12. Chứng minh tính đúng đắn

Cần giữ cả bất biến về cấu trúc hiện hành và bất biến về nhật ký.

### Bất biến cấu trúc

Ở mọi thời điểm:

1. Parent tạo một rừng cây; mỗi đỉnh tìm được đúng một gốc.
2. Các cây tương ứng đúng các nhóm của trạng thái hiện hành.
3. Size tại một gốc bằng số đỉnh của cây ấy.
4. ComponentCount bằng số cây.

Khởi tạo đúng vì mỗi đỉnh tự làm gốc, size 1 và có n cây.

Find chỉ đi theo cha, không sửa dữ liệu. Unite với cùng gốc giữ nguyên. Unite khác gốc gắn hai cây rời nhau, không tạo chu trình, cộng đúng hai kích thước và giảm một cây, nên giữ bất biến.

### Bất biến lịch sử

Mỗi bản ghi là một lần union thành công trên nhánh hiện hành. Nó chứa đủ thông tin để đảo đúng những ô được sửa bởi lần union ấy, nếu mọi thay đổi xảy ra sau nó đã được đảo.

Bản ghi được tạo trước lúc ghi parent và size, nên giá trị cũ được lưu đúng. Các thao tác truy vấn không có thay đổi ẩn cần ghi thêm.

Khi lấy bản ghi cuối ra, các lần hợp phía sau đã được hoàn tác hoặc không tồn tại. Parent của child có thể trả về chính child, size của parentRoot trả về giá trị cũ và số nhóm tăng 1. Size của child và các ô khác không bị sửa bởi lần hợp đang đảo, nên giữ nguyên là đúng.

Như vậy, một lần pop khôi phục chính xác trạng thái trước lần hợp tương ứng, không chỉ sửa quan hệ liên thông cho một vài đỉnh.

### Quay lại snapshot

Snapshot ghi số bản ghi đang có trong một tiền tố hợp lệ. Rollback đảo lần lượt mọi bản ghi sau tiền tố theo LIFO; bằng lập luận trên, sau mỗi lần đảo ta trả lại đúng một trạng thái trước đó.

Khi độ dài lịch sử bằng token, mọi thay đổi sau snapshot đã được tháo và những thay đổi trước snapshot vẫn còn. DSU đúng bằng trạng thái tại mốc.

Stack checkpoint của chương trình chỉ yêu cầu rollback mốc gần nhất còn hoạt động. Mọi token được dùng vì vậy thuộc tiền tố lịch sử hiện tại. Các kết quả SAME, SIZE, COUNT đọc từ trạng thái đã đúng, nên chương trình đúng với toàn bộ các lệnh của đề.

## 13. Độ phức tạp: hoàn tác nhiều thay đổi không phải O(1)

Với n đỉnh, union by size không nén đường đi:

| Thao tác | Chi phí |
|---|---|
| Find một gốc | O(log(n + 1)) trường hợp xấu nhất |
| Unite | Hai find và một số trường thay đổi cố định; O(log(n + 1)), tính phần quản lý vector theo cộng dồn |
| Same hoặc size | O(log(n + 1)) |
| Components | O(1) |
| Snapshot | O(1) |
| Đảo một bản ghi | O(1) |
| Rollback về token, bỏ k bản ghi | O(k + 1) cho lời gọi |

Một rollback có thể tháo nhiều lần hợp, nên không ghi nó là O(1) chỉ vì mỗi bản ghi nhỏ.

Tuy nhiên, trong một chuỗi q lệnh, mỗi bản ghi được tạo một lần và bị pop tối đa một lần. Nếu quay lại rồi hợp lại cùng hai nhóm ở một nhánh mới, đó là bản ghi mới, có một lời gọi union mới để tính chi phí.

Tổng số bản ghi đã tháo vì vậy không vượt tổng số union thành công đã thực hiện trong chuỗi. Với q lệnh của chương trình mẫu:

```text
Khởi tạo O(n).
Tổng thao tác find O(q log(n + 1)).
Tổng ghi và bỏ lịch sử O(q) cộng dồn.
Tổng thời gian O(n + q log(n + 1)).
```

Không dùng cận O(alpha(n)) của DSU có nén đường đi cho chính phiên bản này. Việc không có truy vấn sửa parent giúp chi phí mỗi find có cận trực tiếp theo chiều cao, thay vì một lợi ích đã bị rollback lấy lại.

### Lịch sử đang sống có tối đa bao nhiêu bản ghi?

Trong phiên bản chỉ ghi union thành công, bắt đầu từ n nhóm đơn:

```text
history.size() = n - componentCount.
```

Do đó lịch sử hiện hành có tối đa n - 1 bản ghi, dù cả chương trình có thể đã thử nhiều hơn n - 1 lần union qua các nhánh khác nhau.

Đây là cận số bản ghi còn sống cùng lúc, không phải tổng số lần push đã xảy ra. Nếu ghi marker cho cả lần union không đổi hoặc ghi thêm các loại cập nhật khác, quan hệ này không còn áp dụng nguyên dạng.

Các mảng DSU và lịch sử dùng O(n) bộ nhớ phụ trong mã mẫu. Stack checkpoint có thể chứa O(q) mốc nếu SNAP lặp nhiều lần mà chưa ROLLBACK, nên tổng bộ nhớ là O(n + q).

Vector history có capacity và phần quản lý ngoài số phần tử đang sống. Không suy mức bộ nhớ đo được chỉ từ số bản ghi nhân sizeof(Change). Nếu giả sử int 4 byte và mỗi Change có đúng ba int không thêm phần đệm, phần dữ liệu mỗi bản ghi là 12 byte; đó là giả định tính dung lượng, không phải số đo của toàn chương trình.

## 14. Hai bản thiết kế undo khác nhau, chọn một ngay từ đầu

### Thiết kế theo snapshot

Mỗi thay đổi thật tạo bản ghi. Một phạm vi lưu token trước khi làm việc rồi rollback về token sau khi xong.

Ưu điểm là không cần quan tâm một loạt union có bao nhiêu lần thật sự hợp thành công. Những truy vấn và union không đổi không làm lịch sử dài thêm.

### Thiết kế theo từng lần gọi

Nếu đề yêu cầu `UNDO` xóa đúng một lệnh UNION trước đó, có thể chọn một trong hai cách:

```text
Ghi một bản đánh dấu không thay đổi cho mỗi UNION không thành công.
Hoặc trước mỗi UNION, push token hiện tại vào stack mốc thao tác.
```

Với cách thứ hai:

```cpp
operationStarts.push_back(dsu.snapshot());
dsu.unite(u, v);
```

Khi undo một lần gọi:

```cpp
std::size_t token = operationStarts.back();
operationStarts.pop_back();
dsu.rollback(token);
```

Nếu lời gọi cuối không đổi gì, token bằng độ dài hiện tại; rollback không tách nhóm nhưng vẫn lấy đi đúng một mốc thao tác.

Khi vừa có undo theo lệnh vừa có checkpoint lồng nhau, phải xác định rõ mỗi kiểu hoàn tác có tiêu thụ các mốc khác hay không. Không ghép hai stack độc lập rồi để một stack còn giữ token của nhánh đã bị bỏ.

Giao diện càng rõ, bản ghi có thể càng nhỏ vì có nhiều giá trị cũ được suy ra từ bất biến. Một giao diện mơ hồ thường dẫn đến lỗi không phải do DSU, mà do hoàn tác sai đơn vị.

## 15. Mở rộng metadata: mọi phép ghi phải có cách đảo

Thêm tổng giá trị, mã nhỏ nhất hoặc cờ trạng thái của thành phần vẫn làm được, nhưng mỗi trường thay đổi cần được đưa vào thiết kế lịch sử.

Ví dụ union hai nhóm còn cộng tổng:

```text
sum[a] = sum[a] + sum[b].
```

Có thể ghi oldSumA trước khi cộng, rồi trả về khi rollback cùng với parent và size. Min và max cũng nên lưu giá trị cũ của gốc sống sót vì không thể suy ra cực trị cũ bằng cách đảo phép min hoặc max.

Một bản ghi mở rộng có thể chứa:

```text
child, parentRoot.
oldSizeA, oldSumA, oldMinA, oldMaxA.
oldLargestComponent nếu có thống kê toàn cục ấy.
```

Không nhất thiết ghi những trường không đổi. Nếu thành phần b không bị sửa metadata lúc gắn, các trường của b vẫn sẵn khi b trở lại làm gốc.

### Cực đại toàn cục cũng cần hoàn tác

Trong DSU chỉ hợp theo chiều tiến, kích thước lớn nhất có thể duy trì bằng max với kích thước nhóm mới. Nhưng rollback có thể trả một nhóm lớn về hai nhóm nhỏ, nên cực đại có thể giảm.

Nếu giữ largestSize, lưu giá trị cũ trong bản ghi rồi phục hồi khi đảo. Chỉ tách parent và giữ largestSize cũ sẽ làm COUNT hoặc SIZE đúng nhưng truy vấn cực đại sai.

### Cập nhật giá trị một đỉnh

Nếu có lệnh SET, nó thay giá trị riêng của đỉnh và tổng tại gốc. Một nhật ký chỉ chứa union sẽ không thể trả về trạng thái trước SET.

Có thể dùng những loại bản ghi khác nhau, chẳng hạn:

```text
MERGE_CHANGE: các trường cha, kích thước, tổng của lần hợp.
VALUE_CHANGE: đỉnh, giá trị cũ, gốc và tổng cũ bị sửa tại lúc SET.
```

Tất cả thay đổi đi chung theo thứ tự thời gian và được đảo ngược đúng thứ tự. Nếu sau SET có thêm union, các union ấy được đảo trước khi đến bản ghi SET; gốc được lưu lúc SET khi đó trở lại đúng bối cảnh.

Khi lịch sử chứa nhiều loại thay đổi, snapshot là số bản ghi của lịch sử ấy, không còn là số lần hợp thành công. Công thức components bằng n trừ history.size cũng không còn đúng.

### Union cùng gốc có thể vẫn là một sự kiện thay đổi

Nếu thêm cạnh trong một thành phần còn tăng số cạnh hoặc làm thay đổi một bộ đếm mâu thuẫn, lần gọi ấy không còn là thao tác không đổi toàn bộ trạng thái.

Dù parent không đổi, trường edgeCount hoặc cờ liên quan vẫn cần bản ghi để rollback. Không đặt `if (a == b) return false` trước mọi công việc rồi bỏ qua những dữ liệu mà đề cần ghi nhận từ sự kiện nội bộ.

Quy tắc tổng quát là ghi lại mọi thay đổi thuộc trạng thái cần khôi phục, không chỉ những thay đổi mà tên hàm union gợi ý.

## 16. Nhật ký bằng chỉ số và nhật ký bằng địa chỉ

Một mẫu rollback tổng quát có thể ghi cặp “ô bị sửa, giá trị cũ”. Nếu ô được mô tả bằng con trỏ hoặc tham chiếu, vùng nhớ chứa nó phải còn ổn định đến lúc hoàn tác.

Nếu lưu địa chỉ một phần tử vector rồi vector ấy cấp lại, địa chỉ trong lịch sử có thể trở thành địa chỉ cũ không còn hợp lệ. Rollback qua địa chỉ ấy không sửa dữ liệu hiện hành và có thể gây truy cập sai bộ nhớ.

Thiết kế bằng chỉ số như mã mẫu có giao diện rõ:

```text
Trường nào bị sửa?
Chỉ số nào trong trường ấy?
Giá trị trước thay đổi là gì?
```

Nó tránh phụ thuộc vào địa chỉ của bản ghi trong history khi history tăng dung lượng. Đổi lại, nếu vector dữ liệu còn cho phép xóa hoặc chèn giữa làm đổi chỉ số, cần xử lý danh tính ô riêng; chỉ số không tự ổn định qua mọi phép thay đổi.

Các mảng parent, size của bài có n cố định và không chèn, xóa giữa. Đây là một tiền điều kiện đơn giản giúp cách ghi bằng chỉ số phù hợp.

Một lỗi khác là:

```cpp
const Change& change = history.back();
history.pop_back();
// Tiếp tục dùng change ở đây là sai vòng đời.
```

Bản ghi đã bị xóa. Mã mẫu sao chép Change ra một biến giá trị trước pop để có đủ dữ liệu phục hồi độc lập với ô vừa hủy.

Reserve history có thể giảm số lần cấp lại nhưng không sửa việc giữ tham chiếu tới phần tử vừa bị pop. Chi phí cấp phát và tính đúng của vòng đời là hai vấn đề liên quan nhưng không thay thế nhau.

## 17. Duyệt cây phiên bản: chia sẻ quá khứ bằng rollback

Giả sử nhiều phiên bản được biết trước. Mỗi phiên bản con kế thừa DSU của phiên bản cha rồi thêm một quan hệ. Các câu hỏi được gắn với từng phiên bản.

Thay vì tạo một bản sao n phần tử cho mỗi phiên bản, duyệt DFS cây phiên bản với một DSU đang hoạt động:

```text
dfs(version):
    token = snapshot()
    áp dụng thay đổi riêng của version
    trả lời các câu hỏi của version
    với mỗi child:
        dfs(child)
    rollback(token)
```

Trước khi vào một con, DSU chứa đúng các cập nhật trên đường từ gốc cây phiên bản đến cha. Sau khi con trả về, rollback của nó đã gỡ các cập nhật riêng của nhánh con. Con kế tiếp không bị ảnh hưởng bởi nhánh trước.

Nếu quan hệ của một phiên bản không hợp thêm nhóm, nó không tạo bản ghi; token vẫn bảo đảm khôi phục đúng số thay đổi thật của cả nhánh.

Với V phiên bản, mỗi phiên bản có một union và tổng Q câu hỏi SAME, SIZE, phần thao tác DSU có thể tốn `O((V + Q) log(n + 1))`, thêm thời gian duyệt cây và khởi tạo. Bộ nhớ phải tính cả cây phiên bản và câu hỏi, không chỉ lịch sử DSU hiện hành.

Nếu cây có thể sâu tuyến tính theo V, DFS đệ quy có nguy cơ vượt ngăn xếp lời gọi trong môi trường chấm. Có thể tổ chức các sự kiện vào, ra bằng stack tường minh, lưu token ở sự kiện ra tương ứng. Đổi kiểu duyệt không làm mất yêu cầu khôi phục đúng khi kết thúc một nhánh.

Rollback hỗ trợ xử lý những phiên bản theo một lịch duyệt đã tổ chức. Nó không biến DSU thành cấu trúc persistent cho phép truy cập mọi phiên bản tùy ý ngay qua một token. Các kết quả lịch sử cần được lưu riêng nếu phải trả lại sau khi nhánh đã được tháo.

## 18. Kết nối động ngoại tuyến qua khoảng sống của cạnh

Rollback không xóa được một cạnh bất kỳ trực tiếp trong DSU đang có. Một ứng dụng quan trọng là biết trước chuỗi thêm, xóa, hỏi, rồi tổ chức lại nó thành các phạm vi lồng nhau trên thời gian.

Ý tưởng cây thời gian và hoàn tác khi rời một nút được mô tả trong [cp-algorithms: Deleting from a data structure in O(T(n) log n)](https://cp-algorithms.com/data_structures/deleting_in_log_n.html).

### Chuyển cạnh thành khoảng hoạt động

Đánh số T thao tác từ 0 đến T - 1. Chọn quy ước trạng thái tại thời điểm t là trạng thái sau thao tác t.

Nếu cạnh được thêm tại l và bị xóa tại r, nó hoạt động trên:

```text
[l, r).
```

Nếu chưa bị xóa đến cuối dữ liệu, khoảng là `[l, T)`. Nửa khoảng giúp thể hiện cạnh không còn hiệu lực ở chính thời điểm xóa.

Ví dụ:

| t | Lệnh |
|---:|---|
| 0 | ADD 1 2 |
| 1 | ASK 1 3 |
| 2 | ADD 2 3 |
| 3 | ASK 1 3 |
| 4 | REMOVE 1 2 |
| 5 | ASK 1 3 |
| 6 | ASK 2 3 |

Hai khoảng là `(1,2)` trên `[0,4)` và `(2,3)` trên `[2,7)`. Kết quả bốn ASK lần lượt là NO, YES, NO, YES.

### Gắn cạnh vào segment tree của thời gian

Một nút cây đại diện một đoạn thời gian. Phân mỗi khoảng sống của cạnh thành O(log(T + 1)) đoạn nút phủ đúng khoảng ấy, rồi lưu cạnh ở các nút tương ứng.

Khi DFS một nút:

```text
Lưu token.
Unite mọi cạnh gắn với nút.
Nếu là lá t, trả lời câu hỏi tại t.
Nếu chưa là lá, duyệt các con.
Rollback về token trước khi rời nút.
```

Tại một lá, những cạnh đang được áp dụng là các cạnh trên đường từ gốc cây thời gian tới lá. Cách phân khoảng bảo đảm đó chính xác là các cạnh có hiệu lực tại thời điểm ấy.

Một cạnh có thể là union không đổi trong bối cảnh một nút vì hai đầu đã được nối bằng những cạnh khác. Không cần ép nó tạo bản ghi trong DSU chỉ hỏi liên thông. Khi rời phạm vi, snapshot vẫn khôi phục đúng những thay đổi thật; các nhánh khác sẽ xét các cạnh trong bối cảnh riêng của chúng.

### Vì sao đúng với việc xóa cạnh?

Lúc đi từ lá t sang một thời điểm khác, thuật toán không trực tiếp xóa cạnh tùy ý khỏi DSU của t. Nó lùi khỏi các phạm vi thời gian đã kết thúc, hoàn tác về trạng thái cha, rồi thêm các cạnh của phạm vi mới.

Đây là biến đổi thứ tự xử lý dựa trên việc biết trước khoảng sống, không phải thêm một hàm removeEdge tổng quát vào DSU.

### Cạnh trùng và cách định danh

Trong đồ thị vô hướng, cặp `(u,v)` và `(v,u)` mô tả cùng đầu mút; có thể chuẩn hóa bằng min, max khi dùng làm khóa.

Nếu mỗi cạnh có id riêng, theo dõi khoảng sống theo id. Nếu đề cho nhiều bản sao cùng đầu mút và REMOVE chỉ xóa một bản, phải xử lý số lượng hoặc stack các lần thêm theo đúng quy tắc đề.

Đối với truy vấn chỉ liên thông, có thể trong một mô hình thích hợp coi cặp đầu mút hoạt động khi số bản sao dương, mở khoảng tại lần 0 lên 1 và đóng khi 1 về 0. Không xóa hiệu lực ngay lần REMOVE đầu nếu vẫn còn bản sao. Nếu đề còn hỏi số cạnh hoặc tính chất phụ thuộc số bản sao, việc gộp như vậy cần được xem lại.

### Cận tài nguyên của cách xử lý ngoại tuyến

Gọi M là số khoảng sống, Q là số câu hỏi có dùng find. Các khoảng tạo O(M log(T + 1)) lần gọi unite ở các nút. Mỗi lần có chi phí O(log(n + 1)); tổng rollback theo số bản ghi thực sự đã tạo.

Một cận cho phần cây thời gian và DSU là:

```text
O(n + T + (M log(T + 1) + Q) log(n + 1)) thời gian.
O(n + T + M log(T + 1)) bộ nhớ lưu chính.
```

Chưa tính thêm chi phí xây khoảng theo cách lưu id hoặc cặp cạnh được chọn. Với map quản lý các sự kiện, có thể phát sinh thêm thời gian logarithm theo số sự kiện.

Các vector cạnh tại nút có dung lượng và phần quản lý riêng. Bộ nhớ của toàn lời giải không chỉ là history tối đa n - 1 của DSU. Với T bằng 0, không xây hay duyệt một đoạn thời gian rỗng; xử lý trường hợp ấy riêng theo giao diện đề.

## 19. Vì sao undo một union không phải xóa một cạnh bất kỳ?

Xét đồ thị được thêm cạnh theo thứ tự:

```text
(1,2), (2,3), (1,3).
```

Hai cạnh đầu tạo hai lần union thành công. Cạnh cuối không đổi DSU vì cả ba đỉnh đã cùng nhóm.

Nếu bây giờ xóa cạnh `(2,3)`, đồ thị vẫn liên thông qua đường `2 → 1 → 3`. Nhưng nếu tìm một bản ghi union tương ứng rồi tách như thể không có cạnh cuối, DSU có thể trả nhóm sai.

Một bản ghi rollback biết cách đảo thao tác trong đúng bối cảnh mà mọi thao tác sau nó cũng được tháo. Nó không giữ đủ đồ thị để tháo riêng một thay đổi cũ và vẫn duy trì ảnh hưởng của mọi cạnh sau.

Parent của DSU cũng không phải cạnh thật của đồ thị. Cạnh mới nối u, v nhưng union có thể gắn hai gốc khác u, v. Nén hay không nén không thay sự khác biệt ấy.

Với chuỗi chỉ thêm cạnh, DSU thường đủ. Với truy vấn nhiều nhánh hoặc các khoảng sống đã biết, rollback giúp tổ chức việc hoàn tác. Với xóa cạnh trực tuyến tùy ý, phải xét một thuật toán kết nối động phù hợp, không chỉ thao tác trên lịch sử DSU cơ bản.

## 20. Những thay đổi bên ngoài DSU cũng có thể cần hoàn tác

Một nhánh tìm kiếm có thể đồng thời sửa:

```text
DSU parent và size.
Tổng đáp án tạm thời.
Tập phần tử đang được chọn.
Cờ của một cạnh hoặc một ràng buộc.
Metadata gắn với thành phần.
```

Chỉ gọi dsu.rollback(token) không tự khôi phục những biến khác. Có thể mỗi cấu trúc có snapshot riêng, hoặc một nhật ký thống nhất ghi đủ các thay đổi. Điều quan trọng là tất cả cùng trở về trạng thái trước khi nhánh khác bắt đầu.

Một bộ nhớ đệm dùng kết quả của một trạng thái tạm thời cũng cần khóa đủ thông tin. Kết quả đúng trong nhánh A không tự đúng ở nhánh B có cùng số lượng union nhưng tập quan hệ khác nhau.

Nếu hàm có nhiều đường return, bảo đảm mọi đường rời phạm vi đã thay đổi trạng thái đều thực hiện khôi phục cần thiết. Mẫu “snapshot, xử lý, rollback” ở cuối hàm chỉ đúng khi không có nhánh thoát sớm bỏ qua bước cuối.

Có thể dùng một cơ chế quản lý phạm vi phù hợp trong chương trình lớn, nhưng vẫn cần biết chính xác phạm vi nào sở hữu token và trạng thái nào phải được trả. Đừng dùng sao chép token thay cho sao chép cả trạng thái rồi cho rằng hai biến DSU trở thành độc lập.

## 21. Thiết kế ca kiểm thử theo từng bất biến

### Hoàn tác cơ bản

Với ba đỉnh:

```text
SNAP.
UNION 1 2.
SAME 1 2 phải là YES.
ROLLBACK.
SAME 1 2 phải là NO.
COUNT phải là 3.
SIZE 1 và SIZE 2 đều bằng 1.
```

Không chỉ so SAME: một lỗi quên trả size có thể vẫn tách đúng parent nhưng sai số thành viên và chính sách union sau đó.

### Union không đổi trạng thái

```text
SNAP.
UNION 1 2.
UNION 2 1.
UNION 1 1.
ROLLBACK.
```

Chỉ một lần hợp thật cần bản ghi. Sau rollback, mọi đỉnh riêng và số nhóm không bị tăng quá mức.

Nếu đang cài undo theo từng lời gọi, dùng ca hai lần UNION 1 2 rồi UNDO một lần: hai đỉnh phải vẫn cùng nhóm. Ca này phân biệt rõ giao diện với undo bản ghi thay đổi.

### Checkpoint lồng nhau và cùng token

- SNAP hai lần liên tiếp khi chưa thay đổi gì, rồi rollback từng mốc.
- SNAP ngoài, hợp nhóm, SNAP trong, hợp thêm rồi rollback trong: nhóm đã có trước mốc trong phải còn.
- Rollback trong xong, thêm các union mới trước khi rollback ngoài.
- Rollback khi không có checkpoint: giữ nguyên theo quy tắc đề mẫu.
- Các union trước SNAP không bị xóa khi rollback về SNAP ấy.

Các trường hợp này phát hiện quản lý mốc sai, dùng một biến token duy nhất khi cần stack hoặc giữ token của nhánh đã bỏ.

### Truy vấn không làm đổi cấu trúc

Tạo hai nhóm có ít nhất hai đỉnh, SNAP rồi hợp hai nhóm. Gọi SAME và SIZE trên đỉnh ở sâu trong nhóm trước khi rollback. Sau rollback, quan hệ và kích thước phải đúng như trước.

Ca bốn đỉnh ở phần nén đường đi đặc biệt hữu ích để phát hiện một find còn chứa `parent[v] = find(parent[v])` nhưng nhật ký chỉ ghi union.

### Hợp cân bằng rồi tách

Hợp các cặp riêng, hợp các nhóm đôi thành nhóm bốn, rồi tiếp tục. Lưu nhiều mốc và quay lại từng tầng. Kiểm tra size gốc và số nhóm sau mỗi lần tháo.

Sau khi rollback, tạo một nhánh hợp khác. Lỗi size chưa phục hồi thường ảnh hưởng cả kết quả truy vấn lẫn hình dạng cây ở nhánh mới.

## 22. Đối chiếu với lời giải sao chép trạng thái trên n nhỏ

Một bản tham chiếu có thể lưu nhãn nhóm của từng đỉnh. Khi union, quét toàn bộ đỉnh của một nhãn để đổi về nhãn còn lại. Khi SNAP, sao chép cả mảng nhãn vào stack. Khi ROLLBACK, lấy lại bản sao gần nhất rồi bỏ mốc ấy.

SAME so nhãn, SIZE đếm nhãn, COUNT đếm số nhãn khác nhau. Cách này chậm và dùng nhiều bản sao nhưng rõ ràng để kiểm tra trên n nhỏ.

Sinh chuỗi lệnh gồm hợp thật, hợp lặp, tự hợp, hỏi nhiều lần, mốc lồng nhau và mốc không có thay đổi. So sánh toàn bộ kết quả với RollbackDSU.

Không so trực tiếp mã đại diện giữa hai cách như thể phải bằng nhau. Hai cấu trúc có thể chọn nhãn khác nhau nhưng biểu diễn cùng phân hoạch. Cần so quan hệ cùng nhóm, kích thước và số thành phần.

### Những kiểm tra cấu trúc có thể dùng khi chẩn đoán

Trên dữ liệu nhỏ, sau mỗi lệnh:

```text
Mỗi đỉnh đi theo parent phải tới một gốc, không có chu trình.
Tổng size ở các gốc thật bằng n.
Số gốc bằng componentCount.
SIZE của mọi thành viên cùng nhóm phải bằng nhau.
SAME đối xứng và bắc cầu theo nhóm hiện hành.
Trong bản chỉ ghi union thành công: components + history.size() = n.
```

Trong một chương trình thử nghiệm cho phép quan sát nội bộ, có thể chụp parent, size, components trước snapshot; làm một đoạn thao tác rồi rollback; so lại toàn bộ các trường cần khôi phục. Điều này phát hiện cả lỗi dữ liệu cũ chưa được phục hồi dù vài câu hỏi liên thông chưa lộ sai.

Không đưa các lượt quét O(n) chẩn đoán vào sau mọi thao tác của lời giải lớn rồi giữ nguyên phân tích logarithm. Dùng chúng cho đối chiếu nhỏ hoặc cấu hình kiểm tra phù hợp.

Khi tìm được sai khác, lưu đầu vào và hạt giống nếu có để tái hiện. Những kiểm thử trong bài là hướng dẫn dành cho người học; tài liệu không tuyên bố mã đã được chạy hoặc chấp nhận trên một hệ thống chấm cụ thể.

## 23. Khoanh vùng lỗi khi nộp bài

| Biểu hiện | Điều cần xem trước |
|---|---|
| SAME sai chỉ sau rollback | Find có sửa parent mà không ghi nhật ký, hoặc rollback sai thứ tự không? |
| SAME đúng nhưng SIZE sai | Có quên lưu và phục hồi size của gốc sống sót không? |
| COUNT tăng quá nhiều | Có undo một lần cho mỗi lời gọi union, kể cả lần không đổi, trong khi chỉ lưu lần thành công không? |
| Nhánh sau chịu ảnh hưởng nhánh trước | Có quên rollback khi rời nhánh, hoặc biến bên ngoài DSU chưa được khôi phục không? |
| Lồng hai SNAP thì sai | Token đang được quản lý bằng stack hay chỉ một biến bị ghi đè? |
| Rollback một mốc cũ không khôi phục như mong muốn | Mốc đó còn thuộc nhánh lịch sử hiện hành hay chỉ có cùng giá trị số? |
| Lỗi bộ nhớ khi history lớn | Có giữ tham chiếu tới bản ghi qua push, pop hoặc con trỏ tới mảng đã cấp lại không? |
| Chạy chậm hơn dự tính | Có sao chép cả DSU mỗi snapshot, nén đường đi bị làm lại, hoặc đọc lại mọi thành viên không? |
| Kết nối động sai tại lúc REMOVE | Khoảng sống đóng, mở có đúng, cạnh trùng có bị đóng quá sớm không? |
| Metadata phụ sai | Mọi trường bị ghi, kể cả sự kiện cùng gốc, đã có cách đảo chưa? |

Với rollback, một lỗi ghi thiếu thường xuất hiện muộn: trạng thái ngay sau union đúng, truy vấn trước rollback đúng, chỉ khi quay lại rồi rẽ nhánh khác mới sai. Cần theo dõi những ô đã thay đổi, không chỉ đáp án của lần hợp hiện tại.

Mỗi bản ghi nên có một lời giải thích ngắn: nó đảo phép ghi nào và giá trị cũ được lấy lúc nào. Nếu không thể trả lời cho một trường đang sửa, nhật ký chưa đủ để hứa khôi phục trạng thái.

## 24. Bài tập tự luyện

### Bài 1: snapshot và union không đổi

Ban đầu có ba đỉnh riêng. Lưu token s, gọi unite(1,2), unite(1,2), unite(2,2), rồi rollback(s).

Có bao nhiêu bản ghi union trong lịch sử trước khi rollback? Có bao nhiêu bản ghi bị tháo? Kết quả components và size của mỗi đỉnh sau đó là gì?

### Bài 2: chọn thông tin cũ

Một union gắn gốc b có size 3 vào gốc a có size 5; componentCount giảm từ 7 xuống 6. Lớp còn giữ sum[a], sum[b] và largestSize.

- Những trường nào chắc chắn phải khôi phục nếu phép hợp cập nhật cả tổng và kích thước lớn nhất?
- Vì sao chỉ giữ size mới bằng 8 không đủ xác định size cũ của a nếu không có thêm thông tin?
- Có bắt buộc lưu size[b] nếu nó không bị thay đổi không?

### Bài 3: phá thiết kế có nén đường đi

Tạo hai nhóm `{1,2}`, `{3,4}` với gốc lần lượt 1 và 3. Lưu mốc, gắn 3 vào 1, rồi find(4) có nén đường đi. Rollback chỉ ghi union đặt 3 về chính nó.

Viết parent[4] trước và sau find. Vì sao truy vấn cùng nhóm có thể sai sau rollback? Sửa một dòng find hay phải ghi thêm các thay đổi nếu muốn giữ nén?

### Bài 4: một lần rollback tốn bao nhiêu?

Một snapshot nằm trước 1000 lần union thành công. Một lời gọi rollback về mốc ấy tốn O(1), O(log n) hay theo số bản ghi tháo? Vì sao tổng số bản ghi tháo trong q lệnh vẫn bị chặn theo số bản ghi đã từng tạo?

### Bài 5: khoảng sống

Cạnh được ADD tại thời điểm 2, REMOVE tại thời điểm 7; trạng thái thời điểm t được hiểu là sau thao tác t. Viết khoảng sống nửa mở của cạnh. Nếu cạnh không bị xóa và có T thao tác, khoảng kết thúc ở đâu?

### Bài 6: rollback và xóa tùy ý

Thêm ba cạnh tam giác theo thứ tự `(1,2)`, `(2,3)`, `(1,3)`. Giải thích vì sao thao tác tách riêng lần union của cạnh `(2,3)` không mô phỏng việc xóa cạnh ấy mà giữ hai cạnh còn lại.

### Gợi ý tự đối chiếu

**Bài 1.** Chỉ lần unite đầu tạo thay đổi, nên có một bản ghi cần tháo. Sau rollback có 3 nhóm, size của mỗi đỉnh bằng 1. Nếu dùng giao diện undo từng lời gọi, cần marker hoặc stack token để phân biệt các lần không đổi.

**Bài 2.** Cần trả parent[b], size[a], sum[a], largestSize và componentCount về trước lần hợp; những trường khác cần trả nếu cũng bị sửa. Size mới 8 không nói phần đóng góp cũ của mỗi nhóm nếu không có dữ liệu phân chia. Size[b] không cần ghi lại khi nó không bị sửa và LIFO bảo đảm b trở về đúng bối cảnh.

**Bài 3.** Parent[4] từ 3 bị nén thành 1. Chỉ trả parent[3] về 3 không kéo 4 theo, nên 4 bị giữ sai trong nhóm 1. Phiên bản cơ bản sửa find thành chỉ đọc; nếu giữ nén thì mọi phép ghi của nó cần được ghi, đảo và phân tích thời gian lại.

**Bài 4.** Chi phí theo số bản ghi tháo, ở đây tuyến tính theo 1000. Mỗi bản ghi là một phần tử stack được tạo một lần rồi pop tối đa một lần; những lần hợp lại ở nhánh mới tạo bản ghi mới, đã có chi phí tạo tương ứng trong chuỗi thao tác.

**Bài 5.** Khoảng là `[2,7)`. Không bị xóa thì là `[2,T)`. Tại thời điểm 7 trong trường hợp đầu, cạnh không còn hiệu lực.

**Bài 6.** Sau khi xóa cạnh 2,3, hai đỉnh vẫn nối qua 2,1,3. Cạnh 1,3 từng không tạo union mới nhưng vẫn có vai trò kết nối khi cạnh khác biến mất. Lịch sử union không thay cho việc giữ đầy đủ đồ thị khi xóa tùy ý.

DSU rollback có hiệu quả khi mỗi lần cập nhật sửa ít trường và quá trình có thể tổ chức thành những phạm vi hoàn tác theo LIFO. Ghi đủ giá trị cũ, dùng snapshot còn hợp lệ và giữ find không có thay đổi ẩn giúp việc quay lại trạng thái có một chứng minh rõ ràng, thay vì dựa vào suy đoán từ các nhóm hiện tại.