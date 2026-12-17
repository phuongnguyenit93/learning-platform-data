# Bổ sung trọng số, khoảng cách hoặc quan hệ chẵn lẻ giữa các nút

DSU cơ bản trả lời hai phần tử có cùng tập hay không. Nhiều bài còn cho quan hệ giữa chúng: hiệu độ cao, chênh lệch thời điểm, độ lệch tọa độ hoặc hai đối tượng cùng nhóm hay khác nhóm.

Ta có thể bổ sung thông tin trên mỗi liên kết cha để tìm cả **gốc** lẫn **quan hệ từ phần tử tới gốc**. Khi nén đường đi hoặc hợp hai cây, thông tin này phải được biến đổi cùng liên kết cha.

Phần khó nhất là chốt ý nghĩa và chiều của đại lượng lưu. Nếu chỉ sao chép một công thức cộng hoặc XOR mà không định nghĩa nó biểu diễn gì, một lần đảo hướng nối hai gốc có thể làm mọi truy vấn sau sai dấu.

Bài học triển khai hai mô hình:

- Hiệu giá trị nguyên `value[v]-value[u]=w`.
- Quan hệ chẵn lẻ `color[u] XOR color[v]=p`.

Bản chương trình chính xử lý thêm ràng buộc hiệu và từ chối ràng buộc mâu thuẫn. Tập ràng buộc đã chấp nhận luôn được giữ nhất quán.

## 1. Trọng số thành phần và trọng số liên kết là hai ý khác nhau

Trong DSU có kích thước, `size[root]` là tổng số phần tử của thành phần. Nén đường đi không làm nó đổi vì các phần tử vẫn ở cùng tập.

Với DSU có thế năng, mỗi phần tử x giữ một đại lượng **so với cha trực tiếp**. Nếu cha của x thay đổi, đại lượng đó cũng phải được cập nhật.

| Dữ liệu | Ý nghĩa | Có đổi khi nén đường đi không? |
|---|---|---|
| `size[root]` | Số phần tử toàn thành phần | Không |
| `sum[root]` | Tổng trọng số các phần tử, nếu có lưu | Không |
| `delta[x]` | Hiệu giá trị của x và cha | Có thể có |
| `parity[x]` | Quan hệ XOR của x và cha | Có thể có |

“DSU có trọng số” có thể được dùng để gọi nhiều cách bổ sung dữ liệu. Trong bài này, trọng tâm là trọng số quan hệ trên đường cha, không phải chỉ giữ một tổng ở gốc và cũng không phải trọng số dùng để chọn cạnh của cây khung nhỏ nhất.

## 2. Mô hình hiệu giá trị: định nghĩa trước khi viết công thức

Mỗi phần tử x có một giá trị ẩn `V[x]`. Một ràng buộc:

\[
V[v]-V[u]=w
\]

nói giá trị tại v lớn hơn giá trị tại u đúng w đơn vị. w có thể âm hoặc bằng 0.

Lưu:

\[
delta[x]=V[x]-V[parent[x]].
\]

Nếu x là gốc, `parent[x]=x` và `delta[x]=0`.

Đây là chiều quy ước của toàn bộ phần cộng. Có tài liệu dùng chiều ngược lại; công thức của chúng cũng có thể đúng nhưng không được trộn với quy ước này.

### Cộng dồn dọc một đường cha

Với đường:

```text
x -> p -> r
```

có:

\[
V[x]-V[r]
=(V[x]-V[p])+(V[p]-V[r])
=delta[x]+delta[p].
\]

Sau khi find đã nén đầy đủ x về gốc r, `delta[x]` cần mang nghĩa mới:

\[
delta[x]=V[x]-V[r].
\]

Nó vẫn đúng với định nghĩa “so với cha”, vì cha mới chính là r.

### Vì sao không cần biết giá trị tuyệt đối?

Nếu cộng cùng một hằng số vào mọi V của một thành phần, mọi hiệu bên trong giữ nguyên. DSU có thể chọn gốc làm mốc tham chiếu mà không cần biết giá trị thật của gốc.

Hai thành phần chưa liên hệ có hai mốc độc lập. Không được trừ các delta tới hai gốc khác nhau rồi xem đó là một hiệu đã biết giữa hai phần tử.

## 3. Nén đường đi phải ghép cả quan hệ

Dùng find đệ quy để diễn đạt phép cập nhật rõ ràng:

```cpp
int find(int x) {
    if (parent[x] == x) {
        return x;
    }

    int oldParent = parent[x];
    int root = find(oldParent);
    delta[x] += delta[oldParent];
    parent[x] = root;
    return root;
}
```

Sau lời gọi `find(oldParent)`, `delta[oldParent]` đã là `V[oldParent]-V[root]`. Trong khi đó delta[x] trước phép cộng vẫn là `V[x]-V[oldParent]`.

Cộng hai hiệu rồi đổi cha cho:

\[
delta[x]=V[x]-V[root].
\]

Thứ tự này là một phần của thuật toán:

1. Giữ cha cũ.
2. Đưa cha cũ tới gốc và hoàn thành delta của nó.
3. Ghép delta của x với delta của cha cũ.
4. Đổi cha của x về gốc.

### Vì sao lưu oldParent riêng?

Nếu ghi `parent[x]=find(parent[x])` trước rồi dùng `delta[parent[x]]`, cha vừa đổi có thể đã là gốc với delta bằng 0. Chương trình bỏ mất hiệu của đoạn từ cha cũ tới gốc.

Đừng chỉ thay hàm find cơ bản bằng một hàm nén cha rồi thêm một phép cộng không gắn với ý nghĩa cha tại thời điểm đọc.

### Ví dụ có đường dài hai cạnh

Các ràng buộc đã biết:

\[
V[2]-V[1]=4,
\quad V[4]-V[3]=7,
\quad V[3]-V[2]=5.
\]

Một cây phù hợp có:

```text
parent[2]=1, delta[2]=4
parent[3]=1, delta[3]=9
parent[4]=3, delta[4]=7
```

Trước find(4), delta[4] là hiệu tới 3, không phải tới gốc 1. Sau nén:

```text
parent[4]=1
delta[4]=7+9=16
```

Điều này đúng vì `V[4]-V[1]=16`. Chỉ đổi parent[4] thành 1 mà giữ delta bằng 7 sẽ làm mảng tự mâu thuẫn về ý nghĩa.

## 4. Hỏi hiệu giữa hai phần tử

Gọi find cho cả u và v. Nếu chúng có cùng gốc r, đặt:

\[
d_u=V[u]-V[r],
\qquad d_v=V[v]-V[r].
\]

Khi đó:

\[
V[v]-V[u]=d_v-d_u.
\]

Trong mã, sau find:

```cpp
answer = delta[v] - delta[u];
```

Nếu khác gốc, kết quả chưa xác định từ tập ràng buộc hiện tại. Nó không đồng nghĩa bằng 0 hoặc không tồn tại một phép gán giá trị; chỉ là các ràng buộc chưa liên kết hai mốc.

Một truy vấn tự hỏi u=v luôn có hiệu 0. Điều đó đúng ngay cả khi u chưa liên hệ với bất kỳ phần tử nào khác.

### Đảo chiều truy vấn phải đảo dấu

Nếu hiệu từ u tới v theo hợp đồng là w, hiệu từ v tới u là -w. Với quan hệ cộng, chiều là thông tin thật sự.

Ví dụ `V[2]-V[1]=5`: hỏi `(1,2)` trả 5, hỏi `(2,1)` trả -5. Không lấy trị tuyệt đối nếu đề hỏi hiệu có hướng.

## 5. Suy ra công thức nối hai gốc

Thêm ràng buộc:

\[
V[v]-V[u]=w.
\]

Sau find, gọi hai gốc là `r_u`, `r_v`, và các hiệu tới gốc là d_u, d_v:

\[
V[u]=V[r_u]+d_u,
\quad V[v]=V[r_v]+d_v.
\]

Thế vào ràng buộc:

\[
V[r_v]+d_v-V[r_u]-d_u=w.
\]

Suy ra:

\[
V[r_v]-V[r_u]=w+d_u-d_v.
\]

Nếu gắn r_v làm con của r_u, cần đặt:

\[
parent[r_v]=r_u,
\qquad delta[r_v]=w+d_u-d_v.
\]

Đây là hiệu giữa hai gốc, không phải chỉ w. Hai đầu u,v có thể nằm sâu trong các cây và đã có các hiệu d_u,d_v khác 0.

### Nếu union by size chọn hướng ngược lại

Gắn r_u dưới r_v cần:

\[
delta[r_u]=V[r_u]-V[r_v]=-(w+d_u-d_v).
\]

Có thể tính một biến `rootDifference=w+d_u-d_v`, rồi khi đổi chỗ hai gốc phải **đổi dấu biến đó**.

Chỉ swap gốc mà không đảo hiệu là lỗi phổ biến. Dữ liệu chỉ làm cây mới nhỏ hơn gắn vào một hướng cố định có thể không phát hiện lỗi; cần ca buộc union by size chọn chiều ngược với chiều ràng buộc đầu vào.

### Vì sao hợp hai thành phần luôn có thể chấp nhận?

Trong mỗi thành phần, các hiệu nội bộ đã nhất quán. Hai thành phần chưa có quan hệ, nên có thể dịch toàn bộ một thành phần đi cùng một hằng số để thỏa ràng buộc mới.

Phép nối hai gốc chọn đúng độ dịch đó. Nó không làm thay đổi hiệu giữa các phần tử vốn cùng thành phần.

## 6. Khi hai đầu đã cùng thành phần

Nếu hai gốc bằng nhau, hiệu `delta[v]-delta[u]` đã được các ràng buộc cũ xác định.

- Nếu hiệu đó bằng w, ràng buộc mới tương thích. Không cần nối hoặc tăng kích thước.
- Nếu khác w, ràng buộc mới mâu thuẫn với tập đã chấp nhận.

Trong mô hình của bài, một ràng buộc mâu thuẫn bị từ chối. Phân hoạch và các quan hệ đã chấp nhận giữ nguyên. Find vẫn có thể nén đường đi trong lúc kiểm tra, nhưng việc đó không thay đổi hệ ràng buộc.

Ví dụ đã có:

\[
V[2]-V[1]=4,
\quad V[3]-V[2]=-1.
\]

Suy ra `V[3]-V[1]=3`. Thêm hiệu 3 cho cặp `(1,3)` là dư nhưng hợp lệ; thêm hiệu 5 cho cùng cặp bị từ chối.

### Tự ràng buộc

Ràng buộc `V[u]-V[u]=0` luôn tương thích. Ràng buộc `V[u]-V[u]=w` với w khác 0 luôn mâu thuẫn.

Không coi mọi thao tác có hai gốc bằng nhau là dư rồi bỏ qua kiểm tra trọng số. Với DSU có quan hệ, chính trường hợp này phát hiện điều kiện không nhất quán trên một vòng ràng buộc.
## 7. Bài toán mẫu: chấp nhận ràng buộc và hỏi hiệu

Có n phần tử đánh số từ 1 tới n, với các giá trị nguyên ẩn V. Ban đầu chưa biết quan hệ giữa các phần tử khác nhau.

Có Q thao tác:

| Loại | Dạng nhập | Ý nghĩa |
|---:|---|---|
| 1 | `1 u v w` | Đề xuất ràng buộc `V[v]-V[u]=w`; chấp nhận nếu tương thích với mọi ràng buộc đã nhận |
| 2 | `2 u v` | Hỏi hiệu `V[v]-V[u]`; in `UNKNOWN` nếu chưa xác định |

Mỗi thao tác loại 1 in `ACCEPTED` hoặc `CONTRADICTION`. Ràng buộc bị báo mâu thuẫn không được thêm vào hệ đang giữ.

Giới hạn:

- `1<=n<=200000`, `0<=Q<=200000`.
- Các đỉnh thuộc `1..n`.
- `-10^9<=w<=10^9`.
- Các giá trị ẩn không có thêm cận tuyệt đối hoặc điều kiện ngoài những hiệu đã cho.
- Có thể có cặp lặp, ràng buộc dư hoặc u=v.

Không áp một miền như `V[x]>=0` nếu đề không quy định. Một phép dịch cả thành phần có thể thay giá trị tuyệt đối mà giữ mọi hiệu.

### Ví dụ

```text
Input
5 11
1 1 2 4
1 2 3 -1
2 1 3
1 1 3 3
1 1 3 5
2 3 1
2 1 4
1 4 5 7
1 3 4 2
2 1 5
2 2 5

Output
ACCEPTED
ACCEPTED
3
ACCEPTED
CONTRADICTION
-3
UNKNOWN
ACCEPTED
ACCEPTED
12
8
```

Sau ràng buộc nối 3 với 4, có thể chọn các giá trị tương đối:

\[
V[1]=0,\quad V[2]=4,\quad V[3]=3,\quad V[4]=5,\quad V[5]=12.
\]

Đây là một phép gán làm chứng, không phải những giá trị tuyệt đối duy nhất. Cộng cùng hằng số vào cả năm giá trị vẫn thỏa mọi ràng buộc đã nhận.

Ràng buộc hiệu 5 của cặp `(1,3)` đã bị từ chối, nên nó không tham gia các truy vấn sau.

## 8. Cài đặt DSU lưu hiệu bằng C++17

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

class PotentialDSU {
private:
    vector<int> parent;
    vector<int> componentSize;
    vector<long long> delta;
    // delta[x] = V[x] - V[parent[x]].

public:
    explicit PotentialDSU(int n)
        : parent(n + 1), componentSize(n + 1, 1),
          delta(n + 1, 0) {
        iota(parent.begin(), parent.end(), 0);
        componentSize[0] = 0;
    }

    int find(int x) {
        if (parent[x] == x) {
            return x;
        }

        int oldParent = parent[x];
        int root = find(oldParent);
        delta[x] += delta[oldParent];
        parent[x] = root;
        return root;
    }

    // true: rang buoc duoc chap nhan, ke ca khi no da du.
    // false: mau thuan, khong them rang buoc nay vao he.
    bool addConstraint(int u, int v, long long w) {
        int rootU = find(u);
        int rootV = find(v);

        if (rootU == rootV) {
            return delta[v] - delta[u] == w;
        }

        long long rootDifference = w + delta[u] - delta[v];
        // V[rootV] - V[rootU].
        if (componentSize[rootU] < componentSize[rootV]) {
            swap(rootU, rootV);
            rootDifference = -rootDifference;
        }

        parent[rootV] = rootU;
        delta[rootV] = rootDifference;
        componentSize[rootU] += componentSize[rootV];
        return true;
    }

    bool difference(int u, int v, long long& answer) {
        int rootU = find(u);
        int rootV = find(v);
        if (rootU != rootV) {
            return false;
        }
        answer = delta[v] - delta[u];
        return true;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    PotentialDSU dsu(n);

    for (int query = 0; query < q; ++query) {
        int type, u, v;
        cin >> type >> u >> v;

        if (type == 1) {
            long long w;
            cin >> w;
            bool accepted = dsu.addConstraint(u, v, w);
            cout << (accepted ? "ACCEPTED" : "CONTRADICTION") << '\n';
        } else if (type == 2) {
            long long answer;
            if (dsu.difference(u, v, answer)) {
                cout << answer << '\n';
            } else {
                cout << "UNKNOWN\n";
            }
        }
    }
    return 0;
}
```

### Giá trị trả về của addConstraint khác một hàm unite thông thường

Một hàm unite cơ bản có thể trả true chỉ khi thật sự nối hai gốc khác nhau. Hàm trên trả true khi ràng buộc được chấp nhận, bao gồm trường hợp cùng gốc và hiệu đã tương thích.

Nếu cần phân biệt ba trường hợp “hợp mới”, “ràng buộc dư đúng”, “mâu thuẫn”, có thể dùng một kiểu kết quả riêng. Không dùng cờ accepted để giảm số thành phần trong mọi lần true, vì ràng buộc dư không làm số thành phần đổi.

Hàm difference chỉ gán answer khi trả true. Bên gọi phải kiểm tra cờ trước khi đọc answer; false không có nghĩa hiệu bằng giá trị mặc định nào.

### Độ sâu đệ quy

Mã vẫn hợp theo kích thước, nên chiều cao có cận logarit trước khi nén và không tăng do nén. Vì vậy find không tự tạo một chuỗi n khung gọi như một cách nối cây tùy ý.

Nếu sửa mã bỏ tiêu chí kích thước, không được giữ nguyên giả thiết chiều sâu nhỏ. Bản lặp cũng có thể triển khai được, nhưng phải cộng quan hệ từ dưới lên hoặc theo một phép tích lũy đã chứng minh, không chỉ sao chép find lặp của DSU không trọng số.

### Kiểu số của quan hệ

Mỗi quan hệ được dùng để nối hai thành phần có trị tuyệt đối không vượt `10^9`. Các quan hệ nối gốc tương ứng với một rừng ràng buộc được chọn từ đầu vào. Một hiệu giữa hai phần tử trong cùng cây có thể là tổng có dấu của tới n-1 ràng buộc.

Các delta và hiệu vì thế có cận theo n nhân `10^9`, lớn hơn 32 bit. Những biểu thức trung gian như `w+delta[u]-delta[v]` cũng phải dùng kiểu đủ rộng; một cận thô vài lần `n*10^9` vẫn nằm an toàn trong long long với giới hạn đề.

Không chọn kiểu chỉ từ w riêng lẻ. Nếu một bài cho trọng số gần giới hạn 64 bit hoặc một quan hệ có phép nhân, cần tính lại cận trung gian trước khi dùng mã này.

### Thời gian và bộ nhớ

Mỗi lần đi qua một liên kết cha chỉ cộng số lượng hằng số hiệu. Hợp vẫn theo size và find vẫn nén đường đi.

- Khởi tạo O(n).
- Tổng Q thao tác có cận khấu hao `O(n+Q alpha(n))`.
- Bộ nhớ O(n) cho parent, size và delta.

Đại lượng bổ sung không làm mỗi bước nén phải duyệt cả thành phần. Nếu metadata là một đối tượng lớn thay vì một số máy, phải tính thêm chi phí ghép đối tượng đó.

## 9. Chứng minh cấu trúc có thế năng giữ đúng quan hệ

Ban đầu mỗi cây là một phần tử, delta ở gốc bằng 0. Chưa có hiệu giữa hai thành phần khác nhau, đúng với hệ ràng buộc rỗng.

Nén một đường thay hai hiệu liên tiếp bằng tổng của chúng, nên hiệu từ phần tử tới gốc không đổi. Nó chỉ đổi cách biểu diễn của cùng quan hệ.

Khi hai gốc khác nhau, công thức `w+d_u-d_v` chọn đúng độ lệch giữa hai mốc để ràng buộc mới đúng. Dịch cùng một hằng số cho mọi phần tử của một cây không đổi các hiệu nội bộ, nên mọi ràng buộc cũ tiếp tục đúng.

Khi hai gốc giống nhau, cấu trúc đã xác định một hiệu duy nhất giữa u và v theo các ràng buộc cũ. So với w nhận đúng một điều kiện dư hoặc một mâu thuẫn. Từ chối mâu thuẫn giữ hệ cũ nhất quán.

Vì vậy, bằng quy nạp theo các thao tác:

- Mọi quan hệ đã chấp nhận được bảo toàn.
- Mỗi cây có một hệ hiệu nhất quán.
- Mọi phần tử cùng cây có hiệu xác định qua hai thế năng tới gốc.
- Những cây khác nhau chưa có ràng buộc nối mốc, nên truy vấn giữa chúng trả UNKNOWN.

Đây là bài về hệ đẳng thức hiệu. Nếu còn bất đẳng thức như `V[v]-V[u]<=w`, công thức hợp và kiểm tra cùng gốc ở trên không tự giải được hệ mới.

## 10. Đổi phép cộng thành XOR cho quan hệ chẵn lẻ

Cho mỗi đỉnh một màu ẩn `C[x]` thuộc `{0,1}`. Ràng buộc:

\[
C[u]\oplus C[v]=p,
\quad p\in\{0,1\}.
\]

- p=0: hai đỉnh cùng màu.
- p=1: hai đỉnh khác màu.

Lưu:

\[
parity[x]=C[x]\oplus C[parent[x]].
\]

Gốc có parity bằng 0. Trên đường cha, ghép quan hệ bằng XOR vì các màu trung gian xuất hiện hai lần và triệt tiêu:

\[
(C[x]\oplus C[p])\oplus(C[p]\oplus C[r])
=C[x]\oplus C[r].
\]

Find vì thế dùng:

```cpp
int oldParent = parent[x];
int root = find(oldParent);
parity[x] ^= parity[oldParent];
parent[x] = root;
```

Sau find, parity[x] là quan hệ màu của x với gốc.

### Truy vấn trong cùng thành phần

Nếu hai đỉnh có cùng gốc:

\[
C[u]\oplus C[v]=parity[u]\oplus parity[v].
\]

Nếu khác gốc, chưa biết chúng cùng hay khác màu. Mỗi thành phần vẫn có thể lật toàn bộ màu mà không phá các quan hệ nội bộ.

### Suy ra quan hệ giữa hai gốc

Đặt `p_u=C[u] XOR C[r_u]`, `p_v=C[v] XOR C[r_v]`. Từ ràng buộc nhận được:

\[
C[r_u]\oplus C[r_v]=p\oplus p_u\oplus p_v.
\]

Nếu gắn một gốc dưới gốc kia, parity của gốc bị gắn là giá trị bên phải.

Khác với hiệu cộng, XOR đối xứng và mỗi phần tử là nghịch đảo của chính nó. Vì vậy swap hai gốc **không cần đổi dấu hoặc đổi giá trị parity nối gốc**.

Không mang quy tắc “swap thì giữ nguyên” này sang DSU hiệu cộng. Hai công thức giống cấu trúc nhưng dùng các phép toán và phép đảo khác nhau.

## 11. Lớp DSU chẵn lẻ với chính sách từ chối mâu thuẫn

Đây là biến thể độc lập của lớp quan hệ hiệu. Nó dùng cùng chính sách: chỉ thêm ràng buộc tương thích; hàm trả false khi điều kiện mới bị từ chối.

```cpp
#include <algorithm>
#include <numeric>
#include <vector>
using namespace std;

class ParityDSU {
private:
    vector<int> parent;
    vector<int> size;
    vector<int> parity;

public:
    explicit ParityDSU(int n)
        : parent(n + 1), size(n + 1, 1), parity(n + 1, 0) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) {
        if (parent[x] == x) {
            return x;
        }
        int oldParent = parent[x];
        int root = find(oldParent);
        parity[x] ^= parity[oldParent];
        parent[x] = root;
        return root;
    }

    bool addRelation(int u, int v, int requiredParity) {
        // Hop dong: requiredParity la 0 hoac 1.
        int rootU = find(u);
        int rootV = find(v);
        if (rootU == rootV) {
            return (parity[u] ^ parity[v]) == requiredParity;
        }

        int betweenRoots = parity[u] ^ parity[v] ^ requiredParity;
        if (size[rootU] < size[rootV]) {
            swap(rootU, rootV);
        }
        parent[rootV] = rootU;
        parity[rootV] = betweenRoots;
        size[rootU] += size[rootV];
        return true;
    }

    bool relation(int u, int v, int& answer) {
        int rootU = find(u);
        int rootV = find(v);
        if (rootU != rootV) {
            return false;
        }
        answer = parity[u] ^ parity[v];
        return true;
    }
};
```

Ví dụ yêu cầu 1 khác 2 và 2 khác 3 cho biết 1 cùng 3:

\[
(C[1]\oplus C[2])\oplus(C[2]\oplus C[3])=1\oplus1=0.
\]

Thêm yêu cầu 1 khác 3 lúc đó mâu thuẫn. Cấu trúc không cần quyết định C[1] thật sự là 0 hay 1; nó chỉ giữ quan hệ.
## 12. Ứng dụng chẵn lẻ: cùng nhóm, khác nhóm và đồ thị hai phía

Nếu một cạnh vô hướng yêu cầu hai đầu khác màu, nó tương ứng ràng buộc parity bằng 1. Một đồ thị tô được bằng hai màu khi mọi ràng buộc khác màu trên cạnh có thể đồng thời thỏa mãn.

Với đường `1-2-3`, hai cạnh cho 1 cùng màu với 3. Thêm cạnh `3-1` yêu cầu khác màu, tạo mâu thuẫn. Đây là chu trình lẻ trong ví dụ nhỏ nhất không có cạnh tự nối.

Một chu trình chẵn có XOR của những yêu cầu khác màu bằng 0 nên không tạo mâu thuẫn đó. Tổng quát, XOR các quan hệ dọc một vòng phải bằng 0 vì màu của mỗi đỉnh xuất hiện hai lần.

### Hai chính sách xử lý mâu thuẫn là hai bài khác nhau

Lớp ParityDSU ở trên **từ chối** quan hệ mới khi mâu thuẫn. Nếu dùng nó cho đồ thị, cạnh bị từ chối không nằm trong tập quan hệ đang được duy trì.

Một bài khác có thể bắt buộc giữ mọi cạnh đã nhập và hỏi thành phần hoặc toàn đồ thị còn hai phía không. Khi ấy không được bỏ cạnh mâu thuẫn rồi trả lời như thể đồ thị vẫn hợp lệ.

Có thể mở rộng một rừng quan hệ bằng cờ `good[root]`:

- Ban đầu mỗi thành phần good=true.
- Cạnh nối hai thành phần: hợp rừng theo parity cần có, đồng thời cờ gốc mới là AND hai cờ cũ.
- Cạnh nằm trong cùng thành phần mà parity không thỏa: đặt good[root]=false.
- Cờ false không tự trở thành true khi chỉ thêm cạnh.

Trong thành phần đã bad, các parity lưu theo cây vẫn mô tả quan hệ của một rừng được chọn, nhưng không thể coi chúng là một phép tô màu thỏa **mọi** cạnh của thành phần. Cờ cho biết hệ đầy đủ đã mâu thuẫn.

Khi hợp một thành phần bad với một thành phần good, kết quả vẫn bad. Không ghi đè cờ bằng true chỉ vì cạnh nối mới không tạo thêm một mâu thuẫn với rừng.

Nếu chỉ cần hỏi toàn đồ thị có hai phía không và không có xóa cạnh, sau khi toàn đồ thị đã không hai phía thì nó không thể tự trở lại hai phía bằng cách thêm cạnh. Nếu cần hỏi riêng từng thành phần, phải giữ cờ theo gốc và truyền khi hợp.

Đó là thiết kế bổ sung cho chính sách giữ mọi cạnh, không phải một ý nghĩa ngầm của giá trị trả về trong mã từ chối ràng buộc.

## 13. Khoảng cách nào có thể lưu bằng DSU có thế năng?

Những đại lượng phù hợp với mô hình cộng là hiệu theo một mốc, ví dụ:

- Chênh lệch độ cao giữa hai mốc.
- Hiệu tọa độ trên một trục.
- Hiệu chỉ số tích lũy đã được ràng buộc.
- Hiệu thời điểm giữa các sự kiện.
- Tổng có hướng của các nhãn quan hệ nhất quán trên một đường.

Điểm chung là quan hệ ghép bằng cộng và đảo chiều bằng đổi dấu. Mỗi vòng ràng buộc phải có tổng có hướng bằng 0.

### Không đồng nghĩa khoảng cách ngắn nhất trong đồ thị

Khoảng cách ngắn nhất phụ thuộc lựa chọn đường, có thể thay đổi khi thêm một cạnh dù hai đầu đã cùng thành phần. DSU hiệu khi hai đầu cùng gốc chỉ kiểm tra một đẳng thức đã xác định, không xét lại mọi đường cạnh để chọn đường ngắn hơn.

Ví dụ một đồ thị có một đường giữa u,v dài 10 rồi được thêm một cạnh trực tiếp dài 3. Khoảng cách ngắn nhất có thể giảm xuống 3. Nếu coi hai độ dài đó là hai ràng buộc `V[v]-V[u]=10` và `=3`, DSU sẽ báo mâu thuẫn, vì nó đang giải một hệ hiệu chứ không giải bài cực tiểu đường đi.

### Hiệu độ sâu không phải khoảng cách giữa hai đỉnh bất kỳ của cây

Trong một cây có gốc, hai đỉnh con khác nhau cùng độ sâu 1 có hiệu độ sâu bằng 0, nhưng khoảng cách theo cạnh giữa chúng bằng 2 nếu mỗi cạnh dài 1.

Lưu được hiệu độ sâu không tự cho tổng chiều dài đường đi qua tổ tiên chung. Cần thông tin hoặc thuật toán khác theo bài cây đang xét.

### Cây cha DSU không phải các cạnh gốc

Hợp hai thành phần và nén đường đi tạo các liên kết đại diện có thể không có trong đầu vào. Delta đi kèm là quan hệ đã suy ra giữa hai đầu của liên kết đại diện đó.

Không đọc một cạnh parent như một cạnh vật lý để dựng đường hoặc tính số cạnh thật đã đi. Chỉ dùng các delta theo bất biến quan hệ của cấu trúc.

Nếu đề gọi đại lượng là “khoảng cách”, vẫn phải đọc định nghĩa phép ghép và hướng của nó. Tên gọi không quyết định công thức DSU.

## 14. Tổng quát hóa từ phép cộng và XOR

Hai mô hình đã dùng cùng một cấu trúc:

1. Mỗi phần tử giữ quan hệ tới cha.
2. Find ghép các quan hệ trên đường và thay chúng bằng quan hệ tới gốc.
3. Khi hợp hai gốc, giải phương trình để tìm quan hệ nối gốc.
4. Khi đã cùng gốc, so quan hệ suy ra với ràng buộc mới.

Bảng đối chiếu:

| Mô hình | Quan hệ lưu ở x | Ghép trên đường | Đảo chiều |
|---|---|---|---|
| Hiệu cộng | `V[x]-V[parent[x]]` | Cộng | Đổi dấu |
| Màu hai giá trị | `C[x] XOR C[parent[x]]` | XOR | Giữ nguyên |
| Hiệu modulo D | Hiệu lấy modulo D | Cộng rồi chuẩn hóa | Lấy đối rồi chuẩn hóa |

Với hiệu modulo D, các đại lượng và so sánh phải cùng được chuẩn hóa vào một miền như `0..D-1`. Trong C++, phần dư của số âm có thể âm, nên `(x%D+D)%D` là một cách chuẩn hóa khi các phép cộng trung gian được đánh giá an toàn.

Không chỉ thay kiểu delta hoặc thay một toán tử trong mã mà chưa suy lại công thức nối gốc. Nếu quan hệ có phép ghép không giao hoán, thứ tự nhân hoặc hợp thành có vai trò và các công thức cộng ở bài không được dùng nguyên dạng.

### Không phải mọi dữ liệu đường cha đều có thể nén theo một phép cộng

Nếu dữ liệu là min trên đường, việc ghép min không có phép đảo để suy quan hệ ngược giữa hai gốc từ một ràng buộc ở hai đỉnh theo cách trên. Cần kiểm tra cấu trúc đại số mà bài yêu cầu, không chỉ thấy “metadata trên cha” là dùng cùng công thức.

Bài này triển khai chính xác hai phép ghép đã chứng minh. Những quan hệ khác cần định nghĩa, điều kiện cơ sở và công thức riêng.

## 15. Những lỗi sai dấu và sai vòng đời dữ liệu

### Không nói rõ delta theo chiều nào

Nếu một phần mã hiểu `delta[x]=V[x]-V[parent[x]]`, phần khác hiểu chiều ngược, hàm find và hợp có thể cho đáp án trái dấu mà không có lỗi truy cập.

Viết định nghĩa ngay cạnh trường dữ liệu, rồi suy cả find, query và merge từ cùng phương trình.

### Đổi cha nhưng không đổi delta

Đường cũ `x->p->r` chứa hai quan hệ. Nối x thẳng r phải ghép cả hai. Giữ delta cũ sau khi đổi cha làm mất đoạn từ p tới r.

### Đọc delta trước khi tìm gốc

Trước find, delta[x] có thể chỉ là quan hệ tới cha trực tiếp. Truy vấn lấy `delta[v]-delta[u]` phải thực hiện sau khi cả hai đã về gốc, và chỉ có nghĩa khi hai gốc giống nhau.

### Gắn một đỉnh thường thay cho gốc

Nối parent[u] với v khi chưa tìm gốc có thể tách cây hoặc tạo chu trình. Đồng thời công thức hiệu gốc không còn tương ứng với liên kết vừa tạo.

### Gán trọng số đầu vào làm trọng số nối gốc

`delta[rootV]=w` chỉ đúng trong một số trường hợp đặc biệt d_u=d_v=0. Khi đầu vào chỉ tới hai đỉnh thường, phải dùng `w+d_u-d_v` theo quy ước của bài.

### Swap gốc nhưng quên đổi dấu hiệu cộng

Quan hệ từ gốc V tới gốc U là đối của quan hệ từ U tới V. Cần đảo dấu khi đổi hướng gắn ở DSU hiệu.

Ngược lại, với XOR, đảo chiều giữ nguyên giá trị. Không thêm một phép đổi dấu không có ý nghĩa cho parity chỉ vì đã quen với bản cộng.

### Coi cùng gốc là luôn chấp nhận

Cùng gốc là lúc quan hệ giữa hai đầu đã được xác định. Bỏ qua kiểm tra khi đó sẽ không phát hiện một vòng có tổng hiệu khác 0 hoặc một vòng parity khác 0.

### Tăng size dù ràng buộc chỉ là dư

Size chỉ cộng khi hai gốc khác nhau thật sự được nối. Ràng buộc dư được chấp nhận không làm tăng số phần tử.

### Dùng 0 làm UNKNOWN

Hiệu 0 hoặc parity 0 có thể là đáp án thật. Giữ một cờ kết nối hoặc so gốc để phân biệt chưa biết với quan hệ bằng 0.

### Xóa hoặc thay ràng buộc trong một bản chỉ thêm

Cấu trúc đã suy và nén nhiều quan hệ từ lịch sử. Không thể bỏ một delta hoặc đặt một parent tự trỏ để xóa tùy ý một ràng buộc gốc. Cần biến thể quản lý thời gian, hoàn tác hoặc thuật toán khác nếu đề có cập nhật loại đó.

### Giữ cache gốc cũ qua các lần hợp

Một gốc trước đây có thể bị gắn dưới gốc khác. Delta của nó lúc đó có ý nghĩa mới so với cha mới. Trước khi dùng dữ liệu để trả quan hệ tới đại diện hiện tại, gọi find theo đúng hợp đồng.

## 16. Ca đối chiếu cho DSU hiệu

Mỗi hàng là một hệ độc lập. Ký hiệu `add(u,v,w)` nghĩa thêm `V[v]-V[u]=w`, `diff(u,v)` hỏi cùng chiều đó.

| Thao tác | Kết quả cần có | Điều cần kiểm tra |
|---|---|---|
| `diff(1,1)` trên một phần tử | 0 | Hiệu tự thân |
| Hai phần tử riêng, `diff(1,2)` | UNKNOWN | Không trừ hai mốc khác nhau |
| `add(1,1,0)` rồi `add(1,1,1)` | Chấp nhận, mâu thuẫn | Tự ràng buộc |
| `add(1,2,5)`, hỏi hai chiều | 5 và -5 | Chiều và dấu |
| `add(1,2,4)`, `add(2,3,-1)`, `diff(1,3)` | 3 | Ghép hiệu có số âm |
| Thêm `add(1,2,5)` hai lần | Cả hai chấp nhận | Quan hệ dư không tăng size |
| Sau hiệu 5, thêm cùng cặp hiệu 6 | Mâu thuẫn, diff vẫn bằng 5 | Từ chối không phá hệ cũ |
| `add(1,2,3)`, `add(3,1,7)`, `diff(3,2)` | 10 | Buộc swap gốc theo kích thước và đảo dấu |
| `add(1,2,4)`, `add(3,4,7)`, `add(2,3,5)`, `diff(1,4)` | 16 | Nén và cộng đoạn qua gốc cũ |
| Chuỗi ba hiệu liên tiếp đều `10^9` trên bốn đỉnh | Hiệu đầu-cuối bằng 3000000000 | Delta vượt 32 bit |

Ở ca buộc swap, thành phần `{1,2}` có kích thước 2, còn 3 đứng riêng. Đề xuất `V[1]-V[3]=7` sẽ làm gốc của tập chứa 3 được gắn vào tập lớn, ngược chiều gắn mặc định từ công thức. Hiệu từ 3 tới 2 phải là `7+3=10`.

### Ca cho parity

| Quan hệ thêm | Kết quả suy ra hoặc phản hồi |
|---|---|
| Chưa nối 1 và 2 | Quan hệ chưa biết |
| 1 cùng 2, 2 khác 3 | 1 khác 3 |
| 1 khác 2, 2 khác 3 | 1 cùng 3 |
| Ba cạnh khác màu tạo tam giác | Cạnh thứ ba mâu thuẫn theo chính sách từ chối |
| Bốn cạnh khác màu tạo chu trình bốn đỉnh | Tương thích |
| u khác chính u | Mâu thuẫn |
| u cùng chính u | Tương thích |
| Một quan hệ được thêm lặp với cùng p | Tương thích, không hợp thêm |

Đừng chỉ thử p=1: các quan hệ p=0 làm rõ trường hợp các đỉnh khác nhau nhưng bắt buộc cùng màu.

## 17. Bộ đối chiếu độc lập bằng đồ thị ràng buộc

Với n nhỏ, có thể lưu trực tiếp các ràng buộc đã chấp nhận thành đồ thị có nhãn.

Một ràng buộc hiệu `V[v]-V[u]=w` tạo:

- Cạnh từ u tới v có nhãn +w.
- Cạnh từ v tới u có nhãn -w.

Khi BFS từ u, đặt khoảng tích lũy của u bằng 0 và cộng nhãn trên các cạnh. Trong một hệ nhất quán, mọi đường tới cùng đỉnh cho cùng giá trị tích lũy.

Để kiểm tra đề xuất mới:

1. BFS trên **hệ cũ** từ u.
2. Nếu chưa tới v, đề xuất có thể nối hai thành phần và được chấp nhận.
3. Nếu tới v, so giá trị tích lũy với w để quyết định chấp nhận hoặc từ chối.
4. Chỉ thêm hai cạnh có hướng vào đồ thị đối chiếu khi đề xuất được chấp nhận.
5. So kết quả chấp nhận và mọi truy vấn hiệu với DSU.

Có thể thêm cả quan hệ dư đúng vào đồ thị đối chiếu; chúng tạo chu trình nhất quán. Cần giữ danh sách hoặc ma trận có nhãn phù hợp, không làm mất một cạnh mới mà đổi nhãn cạnh cũ không có kiểm tra.

### Đối chiếu parity

Cạnh hai chiều có cùng nhãn p. BFS tích lũy bằng XOR thay phép cộng. Gặp một đỉnh đã gán với giá trị khác suy ra từ một cạnh là mâu thuẫn.

Một cách khác trên n rất nhỏ là liệt kê mọi phép gán màu, rồi kiểm tra những quan hệ đã nhận cùng đề xuất mới có ít nhất một phép gán thỏa hay không. Cách này tăng theo `2^n`, chỉ dùng ở miền nhỏ.

### Chủ động tạo cả quan hệ đúng và sai

Có thể sinh trước các giá trị ẩn nhỏ, tạo một số ràng buộc bằng hiệu thật của chúng để bảo đảm tương thích. Nhưng nếu chỉ làm vậy, bộ kiểm tra chưa thử nhánh mâu thuẫn.

Bổ sung các điều kiện bị đổi w hoặc p trong những thành phần **đã kết nối**. Thay w trên hai thành phần khác nhau không nhất thiết tạo mâu thuẫn, vì chúng vẫn có thể dịch mốc để đáp ứng điều kiện mới.

Thêm các lần truy vấn lặp sau khi find đã nén. Kết quả phải không đổi dù mảng parent và delta bên trong thay hình dạng.

Các ca và cách đối chiếu trong bài được trình bày để tự kiểm tra bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một verdict AC từ hệ thống chấm.

## 18. Các tính chất giúp kiểm tra quan hệ

### Tính cộng trong cùng thành phần

Với ba đỉnh u,v,z cùng thành phần:

\[
diff(u,z)=diff(u,v)+diff(v,z).
\]

Ngoài ra `diff(u,u)=0`, `diff(v,u)=-diff(u,v)`.

Với parity, thay phép cộng bằng XOR và quan hệ đảo chiều giữ nguyên. Không dùng những công thức này khi một trong các quan hệ còn UNKNOWN.

### Thêm quan hệ đã suy ra không đổi mọi câu trả lời

Nếu diff(u,v) đã bằng w, thêm ràng buộc đó phải được chấp nhận, không đổi số tập hoặc mọi hiệu đã biết. Nó có thể kích hoạt nén đường, nhưng đó chỉ là thay cách biểu diễn.

### Dịch toàn bộ giá trị ẩn giữ hiệu

Khi tạo bộ dữ liệu từ các giá trị ẩn, cộng cùng hằng số cho mọi phần tử của một thành phần không đổi các ràng buộc nội bộ. Đây là lý do hệ không cần lưu giá trị tuyệt đối.

Với màu, lật mọi màu trong một thành phần cũng giữ mọi parity nội bộ.

### Đảo cách viết của một ràng buộc

Hai cách:

\[
V[v]-V[u]=w,
\qquad V[u]-V[v]=-w
\]

phải có cùng ý nghĩa chấp nhận và tạo cùng tập quan hệ. Thử hai cách trên những DSU mới độc lập giúp tìm lỗi đổi dấu khi swap.

Không yêu cầu gốc hoặc các delta bên trong hai lần chạy phải giống nhau. Hướng hợp có thể khác, còn mọi hiệu quan sát được phải nhất quán.

### Một mâu thuẫn bị từ chối không đổi hệ đang duy trì

Ghi các quan hệ trước và sau đề xuất sai; chúng phải giữ nguyên về giá trị và khả năng xác định. Nếu một thao tác mâu thuẫn làm các truy vấn đã biết đổi dấu hoặc đổi tập, nhánh từ chối đã sửa quá nhiều dữ liệu ngoài việc nén hợp lệ.

Những tính chất trên kiểm tra các điều kiện cần. Một chương trình trả UNKNOWN cho mọi cặp khác nhau có thể tránh được nhiều đẳng thức kiểm tra nhưng vẫn sai. Cần kết hợp với đối chiếu kết nối và các ca có kết quả biết trước.

## 19. Quy trình thiết kế DSU có quan hệ

1. Viết chính xác quan hệ cần lưu: hiệu, XOR hay một phép ghép khác.
2. Chốt chiều giữa phần tử và cha bằng một phương trình.
3. Suy công thức ghép quan hệ khi nén, giữ rõ cha cũ và gốc mới.
4. Suy công thức nối hai gốc từ ràng buộc giữa hai đỉnh thường.
5. Xét cả hai hướng nối do size hoặc rank quyết định.
6. Viết kiểm tra khi hai gốc đã giống nhau.
7. Chốt chính sách mâu thuẫn: từ chối điều kiện mới hay giữ dữ liệu và đánh dấu hệ không hợp lệ.
8. Chọn kiểu số theo mọi hiệu tích lũy và biểu thức trung gian.
9. Đối chiếu với một đồ thị nhỏ có nhãn và thử cả nhánh swap gốc.
10. Xác nhận đề thật sự là quan hệ đẳng thức, không phải khoảng cách ngắn nhất hoặc bất đẳng thức.

Nếu nhận WA chỉ khi đổi thứ tự đối số, kiểm tra chiều query và việc đảo hiệu khi swap. Nếu sai sau nhiều lần find, kiểm tra phép ghép delta với cha cũ. Nếu không phát hiện chu trình mâu thuẫn, kiểm tra nhánh hai gốc bằng nhau.

Nếu giá trị nhỏ đúng nhưng chuỗi dài sai, kiểm tra tràn số của delta và các biểu thức nối gốc. Tăng tốc nhập xuất không sửa được một phép cộng đã vượt kiểu.

Một cấu trúc DSU có trọng số đúng phải giữ cả hai tầng: phân hoạch đúng và quan hệ bên trong từng phần đúng. Chỉ thấy same(u,v) vẫn đúng chưa đủ để xác nhận các delta.

## 20. Câu hỏi tự kiểm tra

### Câu 1: delta[x] có luôn là hiệu từ x tới gốc ngay trước mọi lời gọi find không?

**Gợi ý giải:** Không. Theo bất biến chung, nó là hiệu tới cha trực tiếp. Chỉ sau find(x) nén đầy đủ, cha của x là gốc và delta[x] mới trực tiếp là hiệu tới gốc.

### Câu 2: Vì sao cần lưu cha cũ khi nén đường?

**Gợi ý giải:** Cần ghép hiệu từ x tới cha cũ với hiệu từ cha cũ tới gốc. Nếu thay parent[x] bằng gốc trước rồi đọc delta của cha mới, phần hiệu trung gian có thể bị mất.

### Câu 3: Khi hai đầu cùng gốc, có thể bỏ qua một ràng buộc mới không?

**Gợi ý giải:** Phải kiểm tra quan hệ suy ra có đúng yêu cầu mới hay không. Cùng gốc là lúc phát hiện một ràng buộc dư tương thích hoặc một mâu thuẫn.

### Câu 4: Với quy ước V[v]-V[u]=w, nếu gắn rootV dưới rootU thì delta mới là gì?

**Gợi ý giải:** `w+delta[u]-delta[v]` sau khi đã find hai đầu. Đó là hiệu của hai gốc, được suy bằng cách thế giá trị mỗi đỉnh theo gốc của nó.

### Câu 5: Tại sao swap hai gốc cần đảo dấu trong mô hình cộng nhưng không cần trong mô hình XOR?

**Gợi ý giải:** Hiệu ngược là số đối, còn XOR là quan hệ đối xứng và một giá trị XOR với chính nó bằng 0. Công thức phải theo phép ghép của bài, không theo tên DSU.

### Câu 6: UNKNOWN có được biểu diễn bằng số 0 không?

**Gợi ý giải:** Không. Hiệu hoặc parity bằng 0 có thể là đáp án thật. Chỉ gốc khác nhau mới cho biết hai mốc chưa liên hệ trong cấu trúc hiện tại.

### Câu 7: DSU lưu chênh lệch độ sâu có tự trả khoảng cách giữa hai đỉnh cây không?

**Gợi ý giải:** Không. Hai đỉnh cùng độ sâu có hiệu 0 nhưng vẫn cách nhau qua tổ tiên chung. Hiệu thế năng và tổng chiều dài đường đi là những đại lượng khác nhau.

### Câu 8: Từ chối cạnh làm mâu thuẫn parity có giải đúng bài hỏi mọi cạnh đã nhập còn hai phía không?

**Gợi ý giải:** Chưa đủ. Bài đó giữ mọi cạnh nên phải ghi nhớ thành phần đã mâu thuẫn. Bỏ cạnh rồi trả kết quả của hệ còn lại giải một hợp đồng khác.