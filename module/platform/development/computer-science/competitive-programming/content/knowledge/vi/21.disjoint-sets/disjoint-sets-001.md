# Mô hình hóa thành phần liên thông bằng Disjoint Set Union

Khi các cạnh vô hướng được thêm dần, nhiều câu hỏi chỉ cần biết hai đỉnh đã nằm trong cùng một nhóm liên thông hay chưa. Chạy lại DFS hoặc BFS sau mỗi cạnh có thể lặp lại việc duyệt một đồ thị ngày càng lớn.

Disjoint Set Union, viết tắt DSU, duy trì một phân hoạch của các đối tượng thành những tập không giao nhau. Với đồ thị vô hướng, mỗi tập biểu diễn một thành phần liên thông. Thêm một cạnh nối hai thành phần khác nhau tương ứng với gộp hai tập; kiểm tra liên thông tương ứng với kiểm tra hai đỉnh có cùng đại diện hay không.

Bài này xây dựng mô hình, chứng minh bất biến, cài đặt C++17 và phân tích thời gian, bộ nhớ trong bối cảnh bài thi. Các ví dụ đầu ra là giá trị đối chiếu suy ra từ thao tác, không phải báo cáo đã chạy mã hoặc được hệ thống chấm chấp nhận.

## 1. Thành phần liên thông trong đồ thị vô hướng

Cho đồ thị vô hướng có tập đỉnh V và các cạnh nối hai đỉnh. Hai đỉnh u, v liên thông nếu có một đường đi từ u đến v.

Quan hệ này có ba tính chất:

- Phản xạ: mỗi đỉnh liên thông với chính nó qua đường đi không có cạnh.
- Đối xứng: nếu đi từ u đến v được thì đảo chiều đường đi cũng đi từ v đến u được.
- Bắc cầu: nếu u liên thông v và v liên thông w thì u liên thông w.

Vì vậy các đỉnh được chia thành những lớp tương đương, chính là các thành phần liên thông. Mỗi đỉnh thuộc đúng một thành phần; hai thành phần hoặc giống nhau hoặc không có đỉnh chung.

Ví dụ V gồm các đỉnh 1 đến 7, có các cạnh:

```text
1 -- 2
2 -- 3
4 -- 5
```

Các thành phần là:

```text
{1, 2, 3}, {4, 5}, {6}, {7}.
```

Đỉnh không có cạnh vẫn là một thành phần một phần tử. Không được bỏ các đỉnh 6 và 7 chỉ vì chúng không xuất hiện trong danh sách cạnh.

### 1.1. Thêm cạnh làm thay đổi phân hoạch như thế nào?

Thêm cạnh giữa 3 và 5 gộp hai thành phần đầu:

```text
{1, 2, 3, 4, 5}, {6}, {7}.
```

Thêm cạnh giữa 1 và 3 không đổi phân hoạch vì hai đầu đã có đường đi nối nhau. Cạnh mới có thể thêm thông tin về đồ thị, chẳng hạn tạo thêm chu trình, nhưng không tạo thành phần mới hay làm giảm số thành phần.

Không có thao tác thêm cạnh nào tách một thành phần ra. Tính chất chỉ gộp này là lý do DSU cơ bản phù hợp với bài thêm cạnh dần.

## 2. DSU lưu phân hoạch thay vì lưu mọi đường đi

Các thao tác nền:

| Thao tác | Ý nghĩa |
|---|---|
| Khởi tạo | Mỗi đối tượng ở một tập riêng |
| `find(x)` | Trả một đại diện của tập chứa x |
| `same(x, y)` | Kiểm tra hai đối tượng có cùng tập |
| `unite(x, y)` | Gộp hai tập nếu chúng đang khác nhau |
| `size(x)` | Số phần tử trong tập chứa x, nếu có lưu kích thước |

Để mô hình hóa đồ thị:

```text
Một đỉnh <-> một phần tử DSU.
Một thành phần liên thông <-> một tập DSU.
Một cạnh mới (u, v) <-> unite(u, v).
```

Tập DSU được dùng để lưu kết quả liên thông, không cần giữ toàn bộ danh sách cạnh nếu đề chỉ hỏi những thao tác trên.

### 2.1. Không cần gán cùng một nhãn cho mọi phần tử sau mỗi lần gộp

Một cách trực tiếp là lưu `label[x]` và khi gộp thì quét toàn bộ các phần tử của một nhóm để đổi nhãn. Trong trường hợp xấu, làm vậy nhiều lần có thể dẫn tới thời gian bậc hai.

DSU dùng các liên kết cha: nhiều phần tử có thể đi theo những liên kết ấy tới cùng một gốc. Đổi một liên kết ở gốc có thể gộp hai cây mà không quét mọi đỉnh của chúng.

### 2.2. Đại diện không phải một nhãn ngữ nghĩa cố định

Nếu các đỉnh 1, 2, 3 cùng tập, đại diện có thể là 1, 2 hoặc 3 tùy thứ tự gộp và quy tắc cân bằng. Điều cần đúng là chúng có cùng đại diện ở thời điểm truy vấn.

Nếu đề hỏi đỉnh nhỏ nhất, tổng trọng số hoặc một mã nhóm riêng, phải lưu thông tin ấy ở thành phần. Không mặc định gốc DSU chính là đỉnh nhỏ nhất hay đỉnh được thêm đầu tiên.

## 3. Biểu diễn bằng một rừng cây cha

Lưu một mảng parent:

```text
parent[x] = cha của x trong cây đại diện.
Nếu x là gốc: parent[x] = x.
```

Mỗi cây tương ứng một tập, gốc là đại diện. Tất cả phần tử của cùng cây đi theo cha sẽ tới cùng gốc.

Khởi tạo n đỉnh đánh số từ 0:

```cpp
for (int x = 0; x < n; ++x) {
    parent[x] = x;
}
```

Ví dụ:

```text
parent[0] = 0
parent[1] = 0
parent[2] = 1
parent[3] = 3
```

Ba phần tử 0, 1, 2 cùng gốc 0, còn 3 ở một tập khác. Dù parent[1] khác parent[2], chúng vẫn cùng tập.

### 3.1. Find phải đi tới gốc

Một bản đơn giản:

```cpp
int find(int x) {
    while (parent[x] != x) x = parent[x];
    return x;
}
```

Không dùng `parent[u] == parent[v]` để thay cho kiểm tra cùng tập. Cha trực tiếp có thể khác nhau trong cùng một cây. Điều kiện đúng là:

```cpp
find(u) == find(v)
```

Find chỉ cần đi theo các cha nếu cấu trúc vẫn là rừng, không có chu trình cha. Cách gộp đúng phải bảo toàn điều ấy.

### 3.2. Chỉ gộp hai gốc khác nhau

Để gộp x và y:

```text
rx = find(x)
ry = find(y)
Nếu rx == ry: hai tập đã là một, không đổi cấu trúc.
Nếu khác: cho một gốc làm con của gốc còn lại.
```

Hai cây vốn rời nhau nên thêm một liên kết từ gốc cây này tới gốc cây kia không tạo chu trình cha. Mọi phần tử của hai cây sẽ cùng đi tới gốc mới.

Không đặt tùy ý `parent[x] = y` với x chưa chắc là gốc. Nó có thể chỉ chuyển một nhánh nhỏ của tập x, không gộp toàn bộ tập, và nếu y nằm trong nhánh ấy còn có thể tạo chu trình cha.

## 4. Gộp theo kích thước

Lưu thêm:

```text
size[root] = số phần tử của tập có gốc root.
```

Ban đầu mọi tập có kích thước 1. Khi gộp hai gốc a, b, cho cây nhỏ hơn nối vào cây lớn hơn:

```cpp
if (size[a] < size[b]) swap(a, b);
parent[b] = a;
size[a] += size[b];
```

Khi bằng kích thước, có thể chọn một quy tắc nhất quán bất kỳ. Việc chọn gốc nhằm giữ cây nông, không thay đổi phân hoạch đúng của bài toán.

### 4.1. Vì sao không tạo một dây cha dài tuyến tính?

Một phần tử chỉ tăng độ sâu do gộp khi cây chứa nó bị treo vào cây có kích thước ít nhất bằng. Khi ấy kích thước thành phần chứa nó tăng ít nhất gấp đôi.

Một thành phần không thể có hơn n phần tử. Số lần một phần tử chịu tăng độ sâu theo cách ấy không vượt O(log n). Do đó chỉ với gộp theo kích thước, độ sâu cây và thời gian một find đã có cận O(log n).

Nếu nối gốc tùy ý liên tục, có thể tạo dây dài n - 1 và một find phải đi O(n) liên kết. “Mỗi lần gộp chỉ sửa một cha” không chứng minh mọi truy vấn rẻ nếu bỏ cân bằng.

### 4.2. Kích thước chỉ có nghĩa tại gốc

Sau khi b được gộp vào a, size[a] được cập nhật. Giá trị size[b] có thể còn là kích thước cũ và không còn đại diện cho một thành phần độc lập.

Muốn hỏi kích thước chứa x:

```cpp
size[find(x)]
```

Không đọc size[x] tùy ý khi x có thể đã không còn là gốc. Tương tự, những metadata khác như tổng, min hoặc số thành phần con phải được truy cập theo quy ước gốc đang giữ thông tin.

### 4.3. Cạnh có hai đầu đã cùng gốc

Nếu a bằng b, không cộng size[a] vào chính nó và không giảm số thành phần. Thao tác unite nên trả về một cờ để người gọi biết có thực sự gộp hai tập khác nhau hay không.

Đây là cách xử lý tự nhiên cho cạnh lặp và cạnh khuyên `(u, u)` khi chỉ xét liên thông. Chúng không làm số đỉnh trong thành phần tăng.

## 5. Nén đường đi

Find có thể đồng thời làm các phần tử đã thăm trỏ thẳng về gốc. Sau đó những truy vấn liên quan đi ít liên kết hơn.

Ví dụ đường cha:

```text
x -> p -> q -> root
```

Sau nén, có thể thành:

```text
x -> root
p -> root
q -> root.
```

Mọi đỉnh vẫn cùng gốc như cũ. Chỉ cách biểu diễn trong bộ nhớ thay đổi, phân hoạch logic không đổi.

### 5.1. Bản lặp hai lượt

```cpp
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
```

Lượt đầu tìm gốc. Lượt sau đi lại đường cha cũ, lưu next trước khi sửa, để đưa các nút về gốc mà vẫn biết nút nào cần xử lý tiếp.

Bản lặp không cần ngăn xếp đệ quy theo chiều cao cây. Một bản đệ quy nén đường đi cũng phổ biến, nhưng cần hiểu nó vẫn dùng ngăn xếp trong lúc đi tới gốc.

### 5.2. Find có thể sửa bộ nhớ dù chỉ đang hỏi

Một truy vấn same hoặc size có thể gọi find và làm thay đổi parent do nén. Điều đó không làm thay đổi tập nào chứa phần tử nào, nên vẫn đúng nghĩa truy vấn liên thông.

Tuy nhiên, nếu một bài yêu cầu hoàn tác, lưu ảnh chụp hoặc theo dõi lịch sử từng liên kết, việc find tự sửa nhiều cha cần được xử lý trong thiết kế riêng. Không dùng nguyên DSU nén đường đi rồi mặc định có thể hoàn tác chỉ một phép gán của lần gộp.

### 5.3. Nén đường đi không biến gốc thành một đỉnh đặc biệt của đồ thị

Gốc vẫn là đại diện kỹ thuật được chọn theo quy tắc DSU. Việc cho một đỉnh trỏ thẳng tới gốc không khẳng định có cạnh trực tiếp giữa hai đỉnh ấy trong đồ thị gốc.

Đây là điểm cần giữ rõ khi chuyển từ cấu trúc cha sang ý nghĩa liên thông: DSU biết hai đỉnh cùng thành phần, không giữ toàn bộ các bước của một đường đi giữa chúng.
## 6. C++17: thêm cạnh và truy vấn trực tuyến

### 6.1. Quy định

Đồ thị ban đầu có n đỉnh và chưa có cạnh. Đỉnh đầu vào được đánh số từ 1 đến n. Có q thao tác:

- `ADD u v`: thêm một cạnh vô hướng giữa u và v, không in kết quả.
- `SAME u v`: in YES nếu hai đỉnh liên thông, ngược lại in NO.
- `SIZE u`: in số đỉnh trong thành phần chứa u.
- `COUNT`: in số thành phần liên thông hiện tại.

Giới hạn:

```text
1 <= n <= 200000
0 <= q <= 200000
Mọi mã đỉnh trong 1..n.
Cho phép cạnh trùng và cạnh khuyên.
Không có thao tác xóa cạnh.
```

Trong lớp DSU, chỉ số được chuyển về 0 đến n - 1. Mỗi thao tác được xử lý ngay theo thứ tự đọc, không cần giữ toàn bộ danh sách truy vấn.

### 6.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>
using namespace std;

class DSU {
private:
    vector<int> parent;
    vector<int> componentSize;
    int components;

public:
    explicit DSU(int n)
        : parent(n), componentSize(n, 1), components(n) {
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
        int a = find(x);
        int b = find(y);
        if (a == b) return false;

        if (componentSize[a] < componentSize[b]) swap(a, b);
        parent[b] = a;
        componentSize[a] += componentSize[b];
        --components;
        return true;
    }

    bool same(int x, int y) {
        return find(x) == find(y);
    }

    int size(int x) {
        return componentSize[find(x)];
    }

    int componentCount() const {
        return components;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, queries;
    cin >> n >> queries;
    DSU dsu(n);

    for (int step = 0; step < queries; ++step) {
        string operation;
        cin >> operation;

        if (operation == "ADD") {
            int u, v;
            cin >> u >> v;
            dsu.unite(u - 1, v - 1);
        } else if (operation == "SAME") {
            int u, v;
            cin >> u >> v;
            cout << (dsu.same(u - 1, v - 1) ? "YES" : "NO") << '\n';
        } else if (operation == "SIZE") {
            int u;
            cin >> u;
            cout << dsu.size(u - 1) << '\n';
        } else {
            // Dau vao bao dam thao tac con lai la COUNT.
            cout << dsu.componentCount() << '\n';
        }
    }
}
```

Size và số thành phần không vượt n, nên int đủ theo giới hạn. Bảng parent chỉ dùng các chỉ số hợp lệ của lớp; mọi phép đổi từ chỉ số đầu vào thực hiện đúng một lần tại nơi gọi.

### 6.3. Ví dụ

Đầu vào:

```text
6 11
COUNT
ADD 1 2
ADD 2 3
SAME 1 3
SIZE 2
ADD 4 5
COUNT
SAME 3 4
ADD 3 5
SIZE 4
COUNT
```

Đầu ra cần có:

```text
6
YES
3
3
NO
5
2
```

Sau hai cạnh đầu, thành phần `{1, 2, 3}` có 3 đỉnh. Sau cạnh 4--5, còn ba thành phần: `{1, 2, 3}`, `{4, 5}`, `{6}`. Cạnh 3--5 gộp hai thành phần lớn, còn hai thành phần với kích thước 5 và 1.

### 6.4. Tại sao unite trả bool?

Giá trị true nghĩa là hai thành phần khác nhau thực sự vừa được gộp, không phải “cạnh đầu vào hợp lệ” hay “hai đỉnh cuối cùng liên thông”. Với một cạnh được thêm có hai đầu đã cùng tập, chúng vẫn liên thông nhưng unite trả false.

Cờ ấy hữu ích để đếm số lần gộp, chọn một tập cạnh tạo rừng khung hoặc biết một cạnh có thay đổi phân hoạch không. Đừng suy false là lỗi của cấu trúc.

## 7. Theo dõi rừng DSU và phân hoạch logic

Dùng các chỉ số nội bộ 0 đến 5, xét các thao tác:

```text
unite(0, 1)
unite(1, 2)
unite(3, 4)
unite(2, 4).
```

Với cách phá hòa của chương trình:

| Sau thao tác | Các tập | Số thành phần |
|---|---|---:|
| Khởi tạo | `{0}`, `{1}`, `{2}`, `{3}`, `{4}`, `{5}` | 6 |
| Gộp 0, 1 | `{0,1}`, `{2}`, `{3}`, `{4}`, `{5}` | 5 |
| Gộp 1, 2 | `{0,1,2}`, `{3}`, `{4}`, `{5}` | 4 |
| Gộp 3, 4 | `{0,1,2}`, `{3,4}`, `{5}` | 3 |
| Gộp 2, 4 | `{0,1,2,3,4}`, `{5}` | 2 |

Trước gộp cuối, hai gốc là 0 và 3. Cây gốc 0 có kích thước 3, cây gốc 3 kích thước 2, nên parent[3] được đặt bằng 0 và kích thước ở gốc 0 thành 5.

Phần tử 4 có thể còn đường cha:

```text
4 -> 3 -> 0.
```

Một find(4) đưa parent[4] về 0, nhưng không làm số thành phần giảm lần nữa và không tăng kích thước thành phần. Nén chỉ rút ngắn đường biểu diễn.

### 7.1. Cạnh DSU có thể không phải cạnh đồ thị

Cạnh cuối được thêm vào đồ thị là `(2, 4)`. Liên kết cha DSU lại là `3 -> 0` vì hai gốc đại diện được gộp. Đồ thị không nhất thiết có cạnh `(3, 0)`.

Do đó không đọc chuỗi parent như một đường đi thực trong đồ thị. Nếu cần in đường nối 2 với 4 hoặc tính độ dài đường đi, phải lưu những thông tin đồ thị phù hợp ngoài DSU.

### 7.2. Gốc có thể đổi nhưng câu trả lời vẫn đúng

Một cách phá hòa khác có thể chọn 1 hoặc 4 làm gốc của một nhóm ở những bước trước. Cùng các cạnh đầu vào vẫn tạo cùng phân hoạch liên thông và cùng câu trả lời SAME, SIZE, COUNT.

Khi kiểm thử, không so cứng mảng parent với một hình cây duy nhất trừ khi đang kiểm tra một hiện thực đã quy định đúng thứ tự và phá hòa. Kết quả cần đánh giá trước hết là quan hệ cùng thành phần và metadata đúng ở gốc.

## 8. Chứng minh mô hình DSU đúng với đồ thị

Duy trì bất biến sau mỗi tiền tố các thao tác ADD:

```text
Hai đỉnh có cùng gốc DSU khi và chỉ khi
chúng liên thông trong đồ thị gồm các cạnh đã thêm.
```

### 8.1. Cơ sở

Chưa có cạnh, mỗi đỉnh chỉ liên thông với chính nó. DSU cũng có mỗi phần tử là một gốc riêng. Bất biến đúng, size của mỗi tập bằng 1 và số thành phần bằng n.

### 8.2. Cạnh có hai đầu đã cùng tập

Theo bất biến trước thao tác, u và v đã có đường đi. Thêm cạnh u--v không nối tới một thành phần mới, nên phân hoạch đồ thị không đổi. DSU nhận ra hai gốc bằng nhau và giữ nguyên phân hoạch, kích thước, số thành phần.

Cạnh khuyên và cạnh trùng được bao phủ bởi trường hợp này.

### 8.3. Cạnh có hai đầu khác tập

Theo bất biến, u và v nằm trong hai thành phần khác nhau A và B. Cạnh mới nối mọi đỉnh của A tới mọi đỉnh của B qua u--v. Không có thành phần thứ ba tự được nối thêm chỉ bởi cạnh có hai đầu ở A, B.

Phân hoạch mới chính là thay A và B bằng hợp của chúng. Unite nối hai gốc nên tạo đúng phép gộp ấy. Kích thước mới bằng tổng hai kích thước cũ, số thành phần giảm đúng một.

### 8.4. Nén đường đi không làm thay đổi tập

Trong find, mỗi cha mới được đặt thành gốc vốn đã nằm trên đường cha của chính phần tử ấy. Nó vẫn tới cùng một gốc và không nối sang cây khác. Vì vậy mọi thao tác nén bảo toàn phân hoạch đã chứng minh đúng.

Bằng quy nạp theo các cạnh thêm vào, DSU biểu diễn đúng thành phần liên thông ở mọi thời điểm truy vấn.

## 9. Phân tích thời gian và bộ nhớ

Khởi tạo n phần tử tốn O(n). Với gộp theo kích thước và nén đường đi, một chuỗi thao tác find/unite có chi phí khấu hao rất nhỏ, thường được biểu diễn bằng hàm nghịch đảo Ackermann `alpha(n)`.

Với q thao tác của chương trình, cận thông dụng là:

```text
O(n + q * alpha(n)) thời gian,
O(n) bộ nhớ cho DSU.
```

SAME và SIZE thực hiện một số lượng hằng số find. COUNT đọc một biến đã duy trì nên O(1). Mỗi ADD gọi unite với số lượng hằng số find và cập nhật dữ liệu gốc nếu cần.

Alpha tăng cực chậm, vì vậy trong thực hành bài thi thường xem các thao tác gần như hằng số. Tuy nhiên, không nói mọi find có đúng O(1) thời gian trong trường hợp xấu nhất. Cận này là cận khấu hao trên một chuỗi thao tác.

### 9.1. Cận từng thao tác và cận chuỗi

Gộp theo kích thước đã bảo đảm độ sâu O(log n); nén đường đi chỉ làm các đường ngắn hơn. Vì vậy một thao tác có thể phải đi nhiều liên kết trước khi nén, dù các lần sau rẻ hơn.

Hai lớp phân tích không mâu thuẫn: độ sâu cho một cận từng thao tác, còn tổ hợp nén và gộp cho cận tổng mạnh hơn khi xét cả chuỗi.

### 9.2. Có cần lưu danh sách cạnh không?

Chương trình chỉ hỏi liên thông, kích thước và số thành phần, nên có thể đọc cạnh rồi gộp ngay. Mảng DSU chiếm O(n), không có bộ nhớ O(q) để giữ toàn bộ lịch sử cạnh.

Nếu đề yêu cầu đường đi, cây khung, loại cạnh hay truy vấn khác, có thể cần thêm dữ liệu. Khi đó tổng bộ nhớ của lời giải phải cộng cả phần ấy, không chỉ báo bộ nhớ của lớp DSU riêng.

### 9.3. Nhãn đỉnh lớn không có nghĩa phải cấp phát tới nhãn lớn nhất

Nếu các đối tượng có nhãn như mã số lớn hoặc chuỗi, có thể ánh xạ những đối tượng thực sự thuộc bài sang các chỉ số liên tiếp. DSU làm việc trên chỉ số, còn ánh xạ giữ quan hệ với nhãn gốc.

Nhưng nếu đề quy định sẵn n đỉnh kể cả những đỉnh không xuất hiện trong cạnh, phải tính cả chúng. Chỉ nén các nhãn thấy trong danh sách cạnh rồi dùng số ấy làm tổng đỉnh sẽ bỏ mất các đỉnh cô lập.
## 10. Thông tin tổng hợp của một thành phần

Một khi mỗi tập đã tương ứng một thành phần, nhiều đại lượng có thể được giữ ở gốc mà không duyệt lại mọi đỉnh của nhóm.

Ví dụ:

```text
componentSize[root] = số đỉnh.
componentSum[root] = tổng trọng số đỉnh.
componentMin[root] = nhãn nhỏ nhất của một đỉnh trong nhóm.
```

Khi gộp hai gốc a, b và chọn a làm gốc mới:

```text
size[a] = size[a] + size[b]
sum[a] = sum[a] + sum[b]
minLabel[a] = min(minLabel[a], minLabel[b]).
```

Các phép gộp này đúng vì hai tập trước thao tác không giao nhau. Mỗi đỉnh được tính đúng một lần trong hợp. Phải xác nhận hai gốc khác nhau trước khi cộng, nếu không một thành phần có thể bị cộng đôi.

### 10.1. Gốc kỹ thuật và đại diện mà đề yêu cầu

Nếu đề yêu cầu in nhãn nhỏ nhất trong nhóm, không cần ép cây luôn có gốc nhỏ nhất. Có thể tiếp tục gộp theo kích thước để giữ cận thời gian, đồng thời lưu minLabel ở gốc.

Khi hỏi một đỉnh x:

```cpp
int root = dsu.find(x);
// Doc metadata[root] theo du lieu ma lop DSU dang duy tri.
```

Nếu gốc cũ bị treo vào gốc mới, metadata ở gốc cũ có thể vẫn còn trong mảng nhưng không còn là dữ liệu hiện hành cho một thành phần riêng. Không đọc theo một gốc đã lưu từ lâu mà không xác nhận nó còn là gốc.

### 10.2. Dữ liệu đỉnh thay đổi sau khi gộp

Với trọng số đỉnh thay đổi, có thể cập nhật tổng của thành phần hiện tại bằng phần chênh lệch nếu biết trọng số cũ và thao tác chỉ đổi giá trị, không chuyển đỉnh sang nhóm khác.

Nhưng với min hoặc max, nếu phần tử đang đạt cực trị bị thay đổi, chỉ giữ một số cực trị ở gốc có thể không đủ để khôi phục cực trị mới. Cần một cấu trúc dữ liệu phù hợp cho các giá trị trong nhóm hoặc một cách xử lý khác.

DSU quản lý phân hoạch; khả năng cập nhật từng loại metadata phải được phân tích riêng. Không phải mọi đại lượng chỉ cần một phép cộng sau khi đã gộp.

## 11. Đếm những cặp đỉnh vừa trở nên liên thông

Khi gộp hai thành phần A, B có kích thước a, b, có đúng:

```text
a * b
```

cặp đỉnh không thứ tự mới trở nên liên thông, với một đỉnh từ A và một đỉnh từ B.

Các cặp nằm hoàn toàn trong A hoặc hoàn toàn trong B đã liên thông từ trước. Không có cặp mới nào với thành phần bên ngoài, vì cạnh vừa thêm chỉ nối A và B.

Nếu hai đầu cạnh đã cùng thành phần, số cặp mới bằng 0. Đây là một ứng dụng trực tiếp của việc unite phân biệt gộp thành công và cạnh không đổi phân hoạch.

### 11.1. Duy trì tổng số cặp liên thông

Ban đầu, mỗi đỉnh ở một tập riêng, nên không có cặp hai đỉnh khác nhau nào liên thông. Khởi tạo:

```text
connectedPairs = 0.
```

Trước mỗi lần gộp hai gốc khác nhau, thêm `a * b`. Số cặp chưa liên thông bằng:

```text
n * (n - 1) / 2 - connectedPairs.
```

Các cặp không thứ tự chỉ tính một lần, không tính cặp một đỉnh với chính nó. Với n bằng 200000, tổng có thể tới 19999900000, vượt int 32 bit có dấu.

Viết phép nhân trên kiểu đủ rộng ngay từ đầu:

```cpp
long long allPairs = 1LL * n * (n - 1) / 2;
long long newlyConnected = 1LL * sizeA * sizeB;
```

Nếu sizeA và sizeB là int, phép gán một tích int đã tràn vào long long không sửa được lỗi. Chuyển một toán hạng trước phép nhân để phép tính diễn ra ở kiểu rộng.

### 11.2. Ví dụ

Có 5 đỉnh, thêm các cạnh theo thứ tự:

```text
1--2, 3--4, 2--3, 1--4, 4--5.
```

| Cạnh thêm | Kích thước hai nhóm trước gộp | Cặp mới | Tổng cặp liên thông | Cặp chưa liên thông |
|---|---|---:|---:|---:|
| 1--2 | 1 và 1 | 1 | 1 | 9 |
| 3--4 | 1 và 1 | 1 | 2 | 8 |
| 2--3 | 2 và 2 | 4 | 6 | 4 |
| 1--4 | Đã cùng nhóm | 0 | 6 | 4 |
| 4--5 | 4 và 1 | 4 | 10 | 0 |

Có tổng cộng `5*4/2 = 10` cặp. Cạnh 1--4 không được làm tăng số cặp hoặc kích thước, dù nó vẫn là một cạnh thật được thêm vào đồ thị.

### 11.3. Tính tổng từ các nhóm ở cuối

Nếu chỉ cần đáp án sau khi đọc hết cạnh, có thể duyệt các gốc và cộng:

```text
size[root] * (size[root] - 1) / 2.
```

Mỗi cặp trong cùng một thành phần được tính tại đúng gốc của nhóm đó. Không cộng biểu thức này cho mọi đỉnh x dùng `size[find(x)]`, vì như vậy cùng một nhóm sẽ được tính nhiều lần theo số đỉnh của nó.

Duy trì tăng dần hay tổng hợp ở cuối là hai cách tổ chức theo yêu cầu đầu ra. Cả hai dựa trên cùng phân hoạch đúng, không cần biết đường đi cụ thể giữa từng cặp.

## 12. Từ liên thông tới các bài toán quen thuộc

### 12.1. Số cạnh ít nhất cần thêm để toàn đồ thị liên thông

Nếu đang có c thành phần và được phép thêm một cạnh giữa bất kỳ hai đỉnh nào, số cạnh tối thiểu cần thêm là:

```text
c - 1, với c >= 1.
```

Mỗi cạnh mới giảm số thành phần nhiều nhất một, nên cần ít nhất c - 1 cạnh. Mặt khác, chọn một đại diện ở mỗi thành phần rồi nối chúng thành một chuỗi hoặc hình sao dùng đúng c - 1 cạnh và nối được toàn đồ thị.

Điều kiện được chọn cạnh tùy ý quan trọng. Nếu đề giới hạn các cạnh có thể thêm, có chi phí, hướng hoặc ràng buộc riêng, chỉ biết c chưa chắc đủ kết luận tính khả thi hoặc chi phí.

### 12.2. Kiểm tra một cạnh có đóng chu trình trong đồ thị vô hướng

Khi thêm cạnh u--v:

- Nếu hai đầu khác thành phần, cạnh nối hai nhóm và không tạo chu trình mới qua một đường có sẵn giữa u, v.
- Nếu hai đầu đã cùng thành phần, đã có đường nối chúng; cạnh mới khép một chu trình theo mô hình đồ thị phù hợp.

Với đồ thị đơn, thường xét u khác v và không có cạnh lặp. Trong đa đồ thị, một cạnh khuyên hoặc hai cạnh song song có thể được coi là chu trình theo định nghĩa của bài. DSU vẫn trả đúng việc phân hoạch có đổi hay không, nhưng cách báo chu trình phải thống nhất với miền đầu vào và định nghĩa đề.

Một ví dụ cần đọc kỹ: nếu danh sách cạnh chỉ là các lần khai báo cùng một quan hệ vô hướng và cạnh trùng không được xem là một cạnh mới, một lần unite thất bại do khai báo lặp không nên tự bị báo là chu trình mới của đồ thị đơn.

### 12.3. DSU trong việc chọn cạnh của cây khung

Một quy trình chọn cạnh không tạo chu trình có thể dùng:

```text
Nếu unite(u, v) thành công, giữ cạnh.
Nếu thất bại, cạnh không nối hai thành phần khác nhau.
```

Nếu xử lý các cạnh theo trọng số tăng dần cùng chứng minh tham lam thích hợp, đây là cơ chế kiểm tra liên thông trong Kruskal. DSU đảm nhận việc gộp và phát hiện hai đầu cùng nhóm; tính tối ưu trọng số của cây khung đến từ chứng minh riêng của thuật toán chọn cạnh.

Không nói gộp theo kích thước DSU là tiêu chí chọn cạnh có trọng số nhỏ. Kích thước cây cha chỉ quyết định cách biểu diễn nhanh, không quyết định cạnh nào tốt về chi phí đồ thị.

### 12.4. Liên thông theo ngưỡng bằng xử lý ngoại tuyến

Giả sử mỗi cạnh có trọng số và một truy vấn hỏi hai đỉnh có liên thông khi chỉ dùng cạnh trọng số không vượt T không. Nếu được đọc trước toàn bộ truy vấn, có thể:

1. Sắp cạnh theo trọng số tăng.
2. Sắp truy vấn theo T tăng, giữ chỉ số gốc để trả kết quả đúng thứ tự.
3. Trước mỗi truy vấn, thêm mọi cạnh có trọng số không vượt T vào DSU.
4. Hỏi same cho hai đỉnh.

Các cạnh đã thêm không cần xóa vì T không giảm trong thứ tự xử lý. Phân hoạch DSU ở thời điểm truy vấn đúng là thành phần của đồ thị theo ngưỡng ấy.

Nếu điều kiện là trọng số **nhỏ hơn** T, việc thêm cạnh bằng T phải đổi theo đúng bất đẳng thức. Hai ngưỡng bằng nhau không tạo vấn đề nếu các truy vấn đều được trả sau khi đã xử lý đúng tập cạnh tương ứng.

Chi phí toàn bài phải cộng sắp xếp cạnh và truy vấn, không chỉ ghi O(alpha(n)) của một lần hỏi. Đây là một ví dụ đưa bài truy vấn về một chuỗi chỉ thêm để phù hợp với DSU cơ bản.

## 13. Giới hạn của mô hình DSU cơ bản

### 13.1. Xóa cạnh có thể cần tách thành phần

Với đường:

```text
1 -- 2 -- 3,
```

DSU gộp ba đỉnh vào một tập. Nếu xóa cạnh 2--3, đồ thị tách thành `{1, 2}` và `{3}`. Cấu trúc cha chỉ biết các đỉnh từng được gộp, không giữ đủ đồ thị để xác định cách tách.

Không thể hoàn tác một lần xóa cạnh bằng cách đặt tùy ý `parent[3] = 3`: cây DSU không tương ứng cạnh 2--3, và đỉnh 3 có thể không phải gốc của nhánh muốn tách.

Ngay cả khi lưu danh sách cạnh, việc tách đúng còn là một bài toán khác. DSU cơ bản không hỗ trợ xóa cạnh tùy ý với cùng thao tác đơn giản như unite.

### 13.2. Xóa một cạnh chưa chắc làm mất liên thông

Trong tam giác 1--2--3--1, xóa một cạnh vẫn còn đường vòng nối ba đỉnh. Để biết một cạnh bị xóa có tách nhóm không, cần thông tin về các đường thay thế mà phân hoạch DSU không giữ.

Nếu bài chỉ có xóa và được xử lý ngoại tuyến, đôi khi có thể đảo thứ tự để biến xóa thành thêm. Bài có cả thêm, xóa hoặc yêu cầu lịch sử có thể cần DSU rollback và cách tổ chức thời gian phù hợp. Đó là những kỹ thuật riêng, không phải gọi unite ngược chiều.

### 13.3. Đồ thị có hướng

Quan hệ “có đường đi từ u tới v” không đối xứng trong đồ thị có hướng. Với một cạnh `1 -> 2`, có thể đi từ 1 tới 2 nhưng chưa chắc đi từ 2 tới 1.

Nếu gộp hai đầu của mọi cạnh bằng DSU thông thường, ta chỉ thu được các thành phần của đồ thị khi bỏ hướng, thường gọi là liên thông yếu. Kết quả ấy không trả lời khả năng đi theo hướng, cũng không tự là các thành phần liên thông mạnh.

Muốn xử lý quan hệ có hướng, cần thuật toán phù hợp như tìm thành phần liên thông mạnh hoặc truy vấn khả đạt theo điều kiện cụ thể. Không dùng tính đối xứng của same để đại diện một quan hệ không đối xứng.

### 13.4. Khoảng cách và đường đi

Cùng gốc cho biết có đường đi, không cho biết đường ngắn nhất, độ dài, số đường hay các đỉnh trên đường. Nén đường đi trong DSU chỉ làm đường cha kỹ thuật ngắn hơn, không làm thay đổi khoảng cách đồ thị.

Nếu đề có các thông tin như độ lệch, chẵn lẻ hoặc quan hệ khoảng cách giữa phần tử, có những biến thể DSU lưu thêm thế năng hoặc ràng buộc. Không dùng size hay chiều cao cây cha như khoảng cách gốc của bài toán.

### 13.5. Đồ thị tĩnh chỉ cần một lần tính thành phần

Nếu toàn bộ cạnh đã có và không có cập nhật, DFS hoặc BFS có thể tìm mọi thành phần trong O(n + m) khi lưu danh sách kề. DSU cũng có thể xử lý cạnh lần lượt, nhưng không phải lựa chọn bắt buộc.

Nếu cần liệt kê các cạnh, duyệt hàng xóm hoặc dựng đường đi, danh sách kề và tìm kiếm đồ thị có thể phục vụ trực tiếp hơn. Nếu chỉ cần gộp và truy vấn nhóm khi cạnh thêm dần, DSU tránh duyệt lại toàn thành phần.

Chọn theo loại thao tác, yêu cầu đầu ra và bộ nhớ của toàn lời giải. Không xem DSU là một cách thay thế mọi bài toán đồ thị bằng một mảng parent.
## 14. Quy trình đưa một bài về mô hình tập hợp rời nhau

### Bước 1: Xác định các đối tượng cố định

Một phần tử DSU đại diện cho đỉnh, ô lưới, tài khoản hay vật thể nào? Các đối tượng có tồn tại ngay từ đầu không, có nhãn lớn không, có đỉnh cô lập phải tính không?

Không khởi tạo theo số cạnh nếu bài có n đỉnh. Một đồ thị n đỉnh, không có cạnh, vẫn có n tập.

### Bước 2: Viết ý nghĩa của việc cùng nhóm

Ví dụ:

```text
Hai phần tử cùng nhóm khi và chỉ khi có đường nối bằng các cạnh đã thêm.
```

Kiểm tra quan hệ có phản xạ, đối xứng, bắc cầu không. Nếu chỉ có một hướng truyền thông tin, hoặc có điều kiện “gần nhau dưới một ngưỡng” không bắc cầu, không tự gộp thành nhóm tương đương.

Chẳng hạn quan hệ trực tiếp “hai số chênh nhau không quá 1” không bắc cầu: 1 gần 2 và 2 gần 3 theo quy tắc ấy, nhưng 1 không gần 3. Nếu đề hỏi kết nối qua một chuỗi cặp gần nhau, bao đóng liên thông lại là một quan hệ khác có thể mô hình hóa bằng các cạnh. Phải phân biệt quan hệ trực tiếp và liên thông qua nhiều bước.

### Bước 3: Xác nhận trạng thái chỉ gộp

Một thao tác có làm hai nhóm nhập lại không, có thể tách nhóm hoặc chuyển riêng một phần tử không? DSU cơ bản xử lý nhập nhóm. Những yêu cầu tách cần một cách tổ chức hoặc cấu trúc khác.

Đôi khi có thể sắp xếp ngưỡng hoặc đảo thời gian để tạo thứ tự chỉ thêm. Phải chứng minh các truy vấn sau tổ chức lại vẫn đúng ở trạng thái mà đề yêu cầu.

### Bước 4: Liệt kê thông tin ở cấp thành phần

Chỉ same, size và số nhóm, hay còn tổng, min, số cạnh? Mỗi loại thông tin cần một công thức cập nhật rõ ràng khi gộp thành công và khi cạnh không làm thay đổi phân hoạch.

Ví dụ nếu cần số cạnh trong mỗi thành phần, thêm một cạnh có hai đầu đã cùng nhóm vẫn làm số cạnh tăng, dù size và số thành phần không đổi. Không bỏ toàn bộ cập nhật của bài toán chỉ vì unite trả false; ý nghĩa false chỉ nói không gộp thêm hai tập.

### Bước 5: Chọn biểu diễn và quy ước chỉ số

Với miền 1..n, có thể cấp phát n + 1 ô và không dùng 0, hoặc chuyển về 0..n - 1 như chương trình chính. Giữ cùng quy ước trong mọi thao tác và bảng metadata.

Đặt rõ gốc có parent bằng chính nó. Không trộn với một biến thể lưu kích thước âm ở gốc nếu chưa đổi toàn bộ cách find và unite cho biểu diễn ấy.

### Bước 6: Chứng minh bất biến với thao tác thêm

Xét riêng hai trường hợp đầu mút đã cùng tập và khác tập. Chứng minh số nhóm và metadata được cập nhật đúng, sau đó giải thích nén đường đi chỉ đổi hình cây kỹ thuật.

### Bước 7: Phân tích toàn lời giải

Tính thời gian khởi tạo, sắp xếp nếu có, các thao tác DSU và dữ liệu cần lưu ngoài nó. Nếu đầu vào là ma trận n x n, việc đọc dữ liệu đã có O(n^2), dù số lần gộp thành công không quá n - 1.

## 15. Các ca kiểm thử nhỏ cần có

Các bảng dưới đây dùng nhãn đỉnh từ 1 trong mô tả bài toán. Chúng là giá trị đối chiếu theo định nghĩa, không phải báo cáo chương trình đã chạy.

### 15.1. Cơ sở và đỉnh cô lập

| Trạng thái | Truy vấn | Kết quả |
|---|---|---|
| n bằng 1, chưa có cạnh | SAME 1 1 | YES |
| n bằng 1, chưa có cạnh | SIZE 1 | 1 |
| n bằng 1, chưa có cạnh | COUNT | 1 |
| n bằng 4, chưa có cạnh | SAME 1 4 | NO |
| n bằng 4, chưa có cạnh | COUNT | 4 |
| n bằng 4, chỉ có cạnh 1--2 | SIZE 4 | 1 |

Tự liên thông không cần một cạnh khuyên. Nếu SAME u u trả NO lúc ban đầu, lỗi nằm ngay ở mô hình hoặc khởi tạo.

### 15.2. Cạnh lặp và cạnh có hai đầu đã liên thông

Có n bằng 4, thực hiện:

```text
ADD 1 2
ADD 1 2
ADD 2 1
ADD 2 2
```

Chỉ thao tác đầu gộp thành công. Kết quả:

```text
SIZE 1 = 2
SIZE 2 = 2
COUNT = 3
SAME 1 2 = YES
SAME 1 3 = NO.
```

Cạnh đảo chiều không tạo quan hệ mới trong đồ thị vô hướng. Cạnh khuyên cũng không đưa thêm một đỉnh vào thành phần.

Nếu COUNT giảm sau mỗi dòng ADD bất kể cùng gốc, nó sẽ sai ở ca này. Nếu size cộng ngay khi cùng gốc, kích thước có thể lớn hơn tổng số đỉnh, một dấu hiệu vi phạm bất biến rõ ràng.

### 15.3. Liên thông bắc cầu và đọc metadata qua gốc

Có n bằng 5, thêm:

```text
1--2, 3--4, 2--4.
```

Sau đó:

```text
SAME 1 3 = YES
SIZE 1 = SIZE 2 = SIZE 3 = SIZE 4 = 4
SIZE 5 = 1
COUNT = 2.
```

Hai đỉnh 1 và 3 không có cạnh trực tiếp nhưng có đường qua các cạnh đã thêm. Nếu chỉ kiểm tra cạnh hoặc cha trực tiếp, chương trình có thể không nhận ra điều này.

Các đỉnh không phải gốc vẫn phải nhận đúng size 4. Ca này giúp phát hiện việc đọc componentSize[x] thay vì componentSize[find(x)].

### 15.4. Thứ tự cạnh và hình cây kỹ thuật

Thêm các cạnh 1--2, 2--3, 3--4 theo một thứ tự, rồi ở một bộ dữ liệu khác thêm chúng theo thứ tự ngược. Phân hoạch cuối phải giống nhau: một thành phần bốn đỉnh.

Mảng parent, số liên kết bị nén và gốc được chọn có thể khác. Không dùng chúng như đầu ra ngữ nghĩa trừ khi đề thật sự yêu cầu và cách chọn đã được xác định riêng.

### 15.5. Cận kích thước và số học

Tạo một chuỗi cạnh nối lần lượt các đỉnh từ 1 đến n. Cuối cùng COUNT bằng 1, mọi SIZE bằng n, mọi cặp SAME đều YES.

Đây không nhất thiết tạo một dây cha dài n trong DSU có cân bằng: hình cây được quyết định bằng hai gốc và kích thước, không chép nguyên đường của đồ thị.

Nếu có đếm cặp, với n bằng 200000 và một thành phần toàn bộ, số cặp phải là 19999900000. Ca này kiểm tra kiểu của phép nhân và biến tổng, ngoài tính đúng của phân hoạch.

## 16. Đối chiếu bằng một mô hình đồ thị trực tiếp

Với n nhỏ, giữ danh sách kề của mọi cạnh đã thêm. Sau mỗi ADD, có thể chạy BFS hoặc DFS để gán nhãn thành phần cho toàn đồ thị.

Dùng bảng nhãn ấy để đối chiếu:

```text
SAME u v: nhãn của u và v có bằng nhau không?
SIZE u: có bao nhiêu đỉnh cùng nhãn với u?
COUNT: có bao nhiêu nhãn thành phần khác nhau?
```

Mô hình này chậm hơn khi lặp sau nhiều cạnh, nhưng trên dữ liệu nhỏ nó bám trực tiếp định nghĩa đường đi và không dùng cùng cấu trúc cha. Nó giúp phát hiện lỗi gộp không đúng gốc, nén sai hoặc cập nhật size sai.

### 16.1. So mọi cặp khi n rất nhỏ

Sau mỗi thao tác thêm, có thể so SAME cho mọi cặp u, v thay vì chỉ những truy vấn đầu vào tình cờ hỏi. Một lần gộp sai có thể chưa ảnh hưởng đỉnh được hỏi ở bước ấy nhưng làm hỏng nhóm khác.

Khi gặp sai khác đầu tiên, ghi lại:

- Cạnh vừa thêm và hai gốc trước thao tác.
- Hai kích thước gốc trước và sau gộp.
- Cặp đỉnh có quan hệ DSU khác nhãn BFS.
- Các thao tác trước đó tạo ra trạng thái này.

Không chỉ nhìn thấy hai mảng parent khác nhau rồi kết luận có lỗi. Nhiều rừng đại diện cùng một phân hoạch là hợp lệ.

### 16.2. Các bất biến nội bộ có thể kiểm tra trên dữ liệu nhỏ

Với mỗi x:

```text
find(find(x)) = find(x).
```

Các gốc có parent bằng chính nó. Nếu đếm số phần tử tìm về từng gốc, số ấy phải bằng size đang lưu tại gốc. Tổng kích thước qua **các gốc** bằng n; số gốc bằng biến components.

Nếu đã có t lần unite thành công:

```text
components = n - t.
```

Số lần gộp thành công không vượt n - 1 khi n dương. Những phép SAME, SIZE và find có thể sửa parent do nén, nhưng không được làm t, components hoặc kích thước thành phần thay đổi.

Kiểm tra tổng size trên mọi ô mảng là không đúng bất biến, vì size tại các gốc cũ có thể còn dữ liệu không được dùng. Chỉ các ô đang là gốc đại diện cho những thành phần khác nhau.

### 16.3. Các quan hệ biến đổi dữ liệu

Với cùng tập đỉnh và các cạnh vô hướng:

- Đổi thứ tự các cạnh không làm đổi phân hoạch cuối.
- Thêm lại một cạnh đã có không đổi SAME, SIZE và COUNT.
- Đổi hai đầu của một cạnh không làm đổi kết quả.
- Thêm cạnh không thể làm một cặp đang liên thông trở thành không liên thông.
- Số thành phần không tăng khi chỉ thêm cạnh.
- Kích thước thành phần chứa một đỉnh không giảm qua các lần thêm cạnh.
- Đổi tên các đỉnh bằng một song ánh, đồng thời đổi mọi truy vấn, phải giữ các câu trả lời tương ứng.

Những quan hệ này áp dụng cho liên thông và các metadata phù hợp, không nhất thiết cho số cạnh hay số chu trình: thêm cạnh trùng có thể vẫn là một cạnh mới trong đa đồ thị.

Các kiểm tra hỗ trợ tìm lỗi nhưng không thay chứng minh tổng quát hoặc phân tích tài nguyên. Một bản gộp tùy ý có thể trả đúng mọi ca nhỏ mà vẫn quá chậm khi cây cha dài ở dữ liệu lớn.

## 17. Những lỗi phổ biến và cách đọc kết quả chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng xử lý |
|---|---|---|
| Hai đỉnh cùng nhóm nhưng SAME trả NO | So cha trực tiếp hoặc nhãn gốc đã lưu từ lâu | Gọi find cho cả hai tại thời điểm cần hỏi |
| Gộp chỉ chuyển được một phần nhóm | Đổi cha của phần tử không phải gốc | Tìm hai gốc trước khi nối |
| Find lặp mãi | Liên kết cha tạo chu trình hoặc mảng chưa khởi tạo | Bảo toàn rừng và chỉ nối hai gốc khác nhau |
| Size tăng khi thêm cạnh lặp | Không kiểm tra hai gốc bằng nhau | Trả false trước mọi cập nhật gộp |
| Size đúng ở gốc nhưng sai ở đỉnh khác | Đọc metadata theo x thay vì gốc | Đọc qua find(x) |
| COUNT giảm quá nhiều hoặc thành âm | Giảm cho mọi ADD | Chỉ giảm khi gộp hai thành phần khác nhau |
| COUNT thiếu các đỉnh không có cạnh | Khởi tạo theo nhãn thấy trong cạnh | Tính đủ n đối tượng của đề |
| Truy vấn sai ở đỉnh n | Trộn chỉ số 1..n và 0..n - 1 | Chọn một hệ nội bộ và đổi đúng một lần |
| Cố dựng đường đi từ parent cho ra cạnh không có thật | Nhầm cây kỹ thuật với đồ thị gốc | Lưu dữ liệu đồ thị hoặc rừng cạnh phù hợp nếu cần đường |
| Sai khi xóa cạnh hoặc hỏi khả đạt có hướng | Dùng mô hình chỉ gộp cho một quan hệ khác | Chọn thuật toán hoặc cách xử lý ngoại tuyến phù hợp |
| Tính cặp sai ở n lớn | Phép nhân kích thước dùng int | Chuyển toán hạng trước phép nhân và lưu tổng đủ rộng |

### 17.1. Wrong Answer

Ưu tiên kiểm tra bất biến phân hoạch bằng BFS trên một ca nhỏ. Nếu phân hoạch đúng mà SIZE sai, tập trung vào cập nhật metadata ở hai gốc và trường hợp unite không thành công.

Nếu chỉ sai sau một lần gộp hai nhóm đã có nhiều đỉnh, kiểm tra có đang nối x, y trực tiếp thay cho find(x), find(y) không. Nếu chỉ sai ở cạnh lặp, kiểm tra nhánh hai gốc bằng nhau có trả về trước khi cộng size và giảm components không.

Với truy vấn về nhãn nhỏ nhất hoặc một đại lượng khác, xác định dữ liệu ngữ nghĩa có được lưu riêng hay đang bị suy nhầm từ số hiệu gốc.

### 17.2. Time Limit Exceeded

Kiểm tra có quét toàn bộ n đỉnh để đổi nhãn sau mỗi cạnh không. Kiểm tra find có thật sự nén, unite có dùng kích thước hoặc rank đúng nghĩa không, và metadata có cần thao tác đắt hơn việc gộp số đơn giản không.

Nếu bài còn sắp xếp hàng triệu cạnh hoặc đọc ma trận lớn, tổng thời gian có thể do phần ngoài DSU. Một cấu trúc gộp gần hằng số không loại chi phí đọc và chuẩn bị dữ liệu.

Không gọi lại BFS toàn đồ thị sau mỗi thao tác trong bản nộp khi chỉ cần DSU cho đúng loại truy vấn. BFS là bộ đối chiếu tốt trên miền nhỏ, còn cận toàn bài quyết định cách dùng trong lời giải chính.

### 17.3. Runtime Error

Kiểm tra chỉ số trước find, n chưa được đọc hoặc cấp phát đúng chưa, và parent có được khởi tạo cho mọi đỉnh hợp lệ không. Một mảng toàn 0 không phải khởi tạo đúng cho DSU có mỗi đỉnh ở một tập riêng.

Nếu dùng find đệ quy và gộp không cân bằng, đường cha có thể rất sâu. Bản lặp trong bài tránh ngăn xếp đệ quy, nhưng vẫn cần cân bằng để có cận thời gian phù hợp.

### 17.4. Memory Limit Exceeded

DSU cơ bản chỉ cần một số mảng tuyến tính, nhưng chương trình có thể còn giữ danh sách kề, toàn bộ truy vấn, bản sao cạnh và dữ liệu sắp xếp. Chỉ lưu những phần thực sự cần cho mục tiêu.

Nếu nhãn rất lớn, cấp phát mảng tới giá trị nhãn lớn nhất có thể lãng phí. Dùng ánh xạ phù hợp với đối tượng thật và nhớ giữ các đỉnh đã được đề xác định, kể cả khi chúng chưa xuất hiện trong cạnh.
## 18. Bài tập tự kiểm tra

### Câu 1

Có 7 đỉnh, thêm các cạnh 1--2, 2--3, 4--5. Hãy liệt kê các thành phần, số thành phần và kích thước nhóm chứa đỉnh 6. Sau khi thêm 3--5, những giá trị nào thay đổi?

### Câu 2

Một rừng cha có `parent[0] = 0`, `parent[1] = 0`, `parent[2] = 1`. So `parent[1]` với `parent[2]` có đủ để trả lời hai phần tử 1, 2 cùng tập không? Cần thực hiện thao tác nào?

### Câu 3

Vì sao unite phải lấy hai gốc trước khi đổi một liên kết cha? Nếu x không phải gốc, `parent[x] = y` có thể làm gì khác với gộp toàn bộ hai thành phần?

### Câu 4

Đồ thị có n bằng 4. Thêm lần lượt 1--2, 2--3, 1--3, 2--2. Có bao nhiêu lần unite thành công, COUNT cuối bằng bao nhiêu và SIZE 1 bằng bao nhiêu?

### Câu 5

Một thành phần có kích thước 3, một thành phần khác có kích thước 4. Khi nối chúng bằng một cạnh, có bao nhiêu cặp hai đỉnh mới trở nên liên thông? Nếu sau đó thêm một cạnh khác bên trong nhóm mới thì số cặp tăng thêm bao nhiêu?

### Câu 6

Gộp theo kích thước có thể chọn gốc mang nhãn lớn hơn. Nếu đề hỏi nhãn nhỏ nhất của thành phần, có phải bỏ cân bằng và luôn treo gốc lớn vào gốc nhỏ không? Hãy nêu một cách giữ cả hiệu quả gộp và đáp án ngữ nghĩa.

### Câu 7

Với các cạnh đồ thị 1--2, 2--3, DSU có thể có cả 2 và 3 trỏ thẳng về 1. Điều đó có chứng minh đồ thị có cạnh 1--3 hoặc khoảng cách từ 1 đến 3 bằng 1 không?

### Câu 8

Trong tam giác 1--2--3--1, xóa một cạnh có làm mất liên thông không? Trong đường 1--2--3, xóa cạnh 2--3 thì sao? Vì sao parent DSU không đủ để xử lý hai tình huống xóa ấy bằng một lệnh gán đơn giản?

### Câu 9

Đồ thị có hướng chỉ có cạnh `1 -> 2`. Nếu gọi unite(1, 2) rồi dùng same để trả lời có đường đi theo hướng, câu trả lời nào có thể sai? Quan hệ DSU tạo ra khi gộp mọi cạnh có hướng thực chất bỏ qua điều gì?

### Câu 10

Một bài theo ngưỡng hỏi liên thông khi dùng cạnh có trọng số không vượt T. Vì sao có thể sắp truy vấn theo T tăng và dùng DSU? Nếu đề đổi thành trọng số nhỏ hơn T, cần thay thời điểm thêm cạnh bằng T như thế nào?

## 19. Đáp án tự đối chiếu

### Câu 1

Ban đầu sau ba cạnh, các nhóm là `{1,2,3}`, `{4,5}`, `{6}`, `{7}`. Có 4 thành phần, nhóm chứa 6 có kích thước 1.

Thêm 3--5 gộp hai nhóm đầu thành `{1,2,3,4,5}`. COUNT còn 3; kích thước nhóm của các đỉnh 1 đến 5 thành 5. Hai đỉnh 6, 7 vẫn ở các nhóm riêng một phần tử.

### Câu 2

Không. Cha trực tiếp lần lượt là 0 và 1, khác nhau, nhưng cả hai đường cha đều tới gốc 0. Cần so `find(1) == find(2)`. Nén đường đi có thể làm parent[2] thành 0 về sau, nhưng truy vấn đúng không được phụ thuộc việc một lần nén đã tình cờ xảy ra hay chưa.

### Câu 3

Gốc đại diện cho toàn bộ cây. Nối một gốc sang gốc của cây khác làm mọi phần tử của cây ấy cùng đổi nơi tới cuối đường cha.

Nếu x là một nút trong cây, đổi cha của x có thể chỉ chuyển x và những nút nằm dưới nó, làm tách một phần của nhóm cũ thay vì gộp cả nhóm. Nếu y nằm trong nhánh của x, phép gán còn có thể tạo chu trình cha khiến find không kết thúc.

### Câu 4

Hai lần đầu gộp thành công. Hai cạnh sau có hai đầu đã cùng nhóm nên không gộp. COUNT bằng `4 - 2 = 2`; SIZE 1 bằng 3. Đỉnh 4 vẫn cô lập.

### Câu 5

Có `3*4 = 12` cặp mới, chọn một đỉnh từ mỗi nhóm cũ. Cạnh tiếp theo có hai đầu trong cùng nhóm không tạo cặp liên thông mới, nên tăng 0. Nó có thể thay đổi số cạnh hoặc chu trình của đồ thị, nhưng phân hoạch và số cặp cùng thành phần không đổi.

### Câu 6

Không cần bỏ cân bằng. Giữ một mảng minLabel có giá trị đúng tại mỗi gốc. Khi gộp hai gốc, chọn gốc mới theo kích thước rồi đặt minLabel của gốc mới bằng min của hai giá trị cũ. Truy vấn đọc `minLabel[find(x)]`.

Gốc kỹ thuật phục vụ cấu trúc; nhãn nhỏ nhất là metadata ngữ nghĩa của thành phần. Chúng không bắt buộc phải là cùng một đỉnh.

### Câu 7

Không. Liên kết cha được chọn theo các gốc và có thể được nén, nên không tương ứng các cạnh gốc. Đồ thị ví dụ chỉ có đường 1--2--3 giữa 1 và 3, dài 2 cạnh. DSU trả lời có đường chứ không trả khoảng cách hoặc danh sách cạnh của đường.

### Câu 8

Tam giác vẫn liên thông nhờ đường vòng sau khi xóa một cạnh. Đường 1--2--3 bị tách khi xóa 2--3. Phân hoạch DSU không giữ đủ thông tin về cạnh nào là cầu hay có đường thay thế, và các liên kết parent cũng không phải cạnh gốc.

Muốn hỗ trợ xóa cần một thuật toán hoặc cách xử lý riêng, chẳng hạn khai thác thứ tự ngoại tuyến khi bài cho phép. Không thể suy phép tách từ một liên kết cha bất kỳ của DSU cơ bản.

### Câu 9

Same đối xứng nên sẽ trả hai đỉnh cùng nhóm trong cả hai thứ tự. Nhưng có đường 1 đến 2, còn chưa có đường 2 đến 1. Gộp hai đầu của cạnh đã bỏ hướng, chỉ giữ kết nối khi coi cạnh là vô hướng. Nó không trả lời khả đạt có hướng hoặc tự tìm liên thông mạnh.

### Câu 10

Theo thứ tự T tăng, tập cạnh được phép chỉ mở rộng. Có thể thêm mỗi cạnh một lần khi trọng số của nó không vượt T, rồi DSU đúng với đồ thị của truy vấn hiện tại. Lưu chỉ số truy vấn gốc để xuất theo thứ tự đề yêu cầu.

Nếu đổi thành trọng số nhỏ hơn T, trước khi trả lời chỉ thêm các cạnh có trọng số **nhỏ hơn** T. Các cạnh bằng T phải được để lại cho những truy vấn ngưỡng lớn hơn phù hợp, không được thêm trước truy vấn ở đúng T.