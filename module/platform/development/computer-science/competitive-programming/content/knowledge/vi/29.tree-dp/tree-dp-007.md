# Dùng prefix và suffix để loại đóng góp một cây con

Trong DP đổi gốc, một đỉnh u thường nhận dữ liệu từ nhiều nhánh. Khi truyền kết quả sang một con v, cần dùng mọi nhánh khác và phần phía cha, nhưng phải loại chính nhánh v để không đưa dữ liệu của v quay trở lại nó.

Nếu với mỗi con lại duyệt tất cả các nhánh còn lại, một đỉnh bậc lớn có thể tốn O(degree[u]^2). Trên cây hình sao, riêng gốc đã có thể làm lời giải thành O(n^2).

Prefix và suffix giải quyết việc đó bằng cách tiền xử lý các phần đã gộp ở bên trái và bên phải mỗi vị trí. Kết quả bỏ một nhánh được ghép trong O(1), nếu phép gộp có chi phí hằng số. Không cần phép trừ, phép chia hoặc một phép nghịch đảo.

Bài học dùng phép nhân số cách theo modulo bất kỳ để minh họa. Ta đếm số tập đỉnh liên thông chứa từng đỉnh bằng hai lượt DP. Các tích prefix,suffix cho phép tính thông điệp sang từng nhánh ngay cả khi modulus hợp số hoặc một thừa số bằng 0 theo modulo.

## 1. Nút thắt khi phải bỏ lần lượt từng nhánh

Giả sử u có d đóng góp từ các hàng xóm:

\[
a_0,a_1,\ldots,a_{d-1}.
\]

Cần với mỗi i lấy kết quả gộp của tất cả phần tử trừ a_i. Một cách trực tiếp:

```text
với mỗi i:
    khởi tạo kết quả rỗng
    với mỗi j khác i:
        gộp a[j]
```

Có d lựa chọn bỏ và mỗi lựa chọn xét O(d) phần tử, tổng O(d^2). Cây có tổng bậc O(n), nhưng tổng bình phương bậc không nhất thiết O(n).

Ví dụ cây sao n đỉnh có tâm bậc n-1, nên một thuật toán như vậy tại tâm mất O(n^2) dù mỗi lá rất đơn giản.

### Chỉ cần gộp hai phần còn lại

Bỏ a_i làm dãy còn hai đoạn:

```text
a[0],...,a[i-1]     và     a[i+1],...,a[d-1]
```

Nếu đã có kết quả gộp của mọi đoạn đầu và đoạn cuối, mỗi lần bỏ chỉ cần gộp hai giá trị đã chuẩn bị.

Đây là thao tác theo vị trí, không phải xóa mọi đóng góp có cùng giá trị với a_i. Nếu hai nhánh có dữ liệu bằng nhau, bỏ một nhánh vẫn phải giữ nhánh còn lại.

## 2. Công thức prefix và suffix tổng quát

Gọi phép gộp là ⊗ và phần tử trung hòa là e. Cần tính kết hợp:

\[
(a\otimes b)\otimes c=a\otimes(b\otimes c),
\]

cùng:

\[
e\otimes a=a\otimes e=a.
\]

Đặt prefix[i] là kết quả của i phần tử đầu, chỉ số nửa mở [0,i):

\[
\operatorname{prefix}[0]=e,
\qquad
\operatorname{prefix}[i+1]
=\operatorname{prefix}[i]\otimes a_i.
\]

Đặt suffix[i] là kết quả đoạn [i,d):

\[
\operatorname{suffix}[d]=e,
\qquad
\operatorname{suffix}[i]
=a_i\otimes\operatorname{suffix}[i+1].
\]

Bỏ đúng phần tử i:

\[
\operatorname{without}[i]
=\operatorname{prefix}[i]\otimes\operatorname{suffix}[i+1].
\]

Hai mảng dài d+1 để có phần rỗng ở hai đầu. Không cần viết riêng vòng gộp cho con đầu hoặc con cuối.

### Không yêu cầu phép gộp giao hoán

Công thức giữ nguyên thứ tự của các phần tử còn lại: đoạn trái trước đoạn phải. Nếu phép gộp không giao hoán, không được đổi vị trí prefix và suffix hoặc viết recurrence suffix theo chiều ngược ý nghĩa.

Với bài đếm nhân các lựa chọn độc lập, phép nhân giao hoán nên thứ tự hàng xóm không đổi kết quả. Với một mô hình có thứ tự như tích ma trận, phải định nghĩa rõ thứ tự nhánh và cách thông điệp được hiểu; chỉ có tính kết hợp không cho phép tráo các nhánh tùy ý.

### Ví dụ phần tử trung hòa

| Phép gộp | Phần tử trung hòa |
|---|---|
| Tổng | 0 |
| Tích theo modulo M | 1 modulo M |
| Cực đại với giá trị có thể âm | Âm vô cùng hoặc trạng thái rỗng thích hợp |
| Cực tiểu | Dương vô cùng hoặc trạng thái rỗng thích hợp |
| Hợp thành theo thứ tự | Phép biến đổi đồng nhất |

Nếu M=1, giá trị 1 modulo M bằng 0. Điều này không phá quy tắc tích trong miền phần dư; mọi kết quả số cách đều bằng 0 theo modulo 1.

Không dùng 0 làm tích rỗng hoặc dùng 1 làm tổng rỗng chỉ vì chúng là các giá trị khởi tạo quen thuộc. Phần tử trung hòa phải đi cùng phép gộp.

## 3. Vì sao lấy tích tổng rồi chia có thể sai?

Với phép cộng số nguyên, tổng bỏ một số có thể tính bằng total-a_i nếu kiểu số đủ và đúng mô hình. Với tích theo modulo, thao tác tương ứng chỉ dùng được khi a_i có nghịch đảo modulo modulus.

### Modulus hợp số

Modulo 8, các thừa số [2,2,2] có tích 0. Bỏ một thừa số 2, tích hai phần còn lại là 4.

Không thể tính `0 / 2` như phép chia số nguyên để ra kết quả modulo cần tìm. Số 2 không có nghịch đảo modulo 8. Tích tổng không đủ thông tin để khôi phục phần còn lại bằng cách chia.

Prefix,suffix vẫn tính trực tiếp 2*2 modulo 8 và trả 4, không đòi điều kiện nguyên tố.

### Modulus nguyên tố cũng chưa đủ nếu thừa số bằng 0

Trong một bài đếm, một số cách dương thật có thể bằng 0 theo modulo p. Khi đó thừa số cần bỏ bằng 0 và không có nghịch đảo, dù p là số nguyên tố.

Ví dụ một tích gồm duy nhất thừa số 0 modulo p. Bỏ nó phải cho tích rỗng 1 modulo p, không phải 0. Một lời giải nhân toàn bộ rồi dùng nghịch đảo ở mọi vị trí sẽ không xử lý được trường hợp này nếu không thiết kế thêm.

### Prefix,suffix xử lý việc loại phần tử, không giải mọi phép biến đổi

Kỹ thuật chỉ cần các đóng góp a_i và phép gộp đúng đã được xác định. Nếu thông điệp từ u sang v còn phải thêm chính u, cộng chi phí cạnh hoặc đổi trạng thái, bước đó vẫn cần được thực hiện theo mô hình.

Không lấy tích mọi thứ trừ v rồi mặc định nó đã là trạng thái gửi đi, khi định nghĩa trạng thái còn một phép chuyển khác chưa áp dụng.

## 4. Mô hình thông điệp trên cạnh có hướng tạm

Cây gốc là vô hướng. Với mỗi cạnh u-v, tưởng tượng có hai thông điệp u->v và v->u.

Bỏ cạnh u-v. Thông điệp u->v mô tả kết quả của phía chứa u, ở dạng mà v có thể dùng khi ghép qua cạnh đó. Hai hướng thuộc hai phần khác nhau, không phải một số đếm dùng lại tùy chiều.

Trong bài đếm sắp xây dựng, đặt:

\[
f_{u\to v}
=\text{số tập đỉnh liên thông ở phía u, bắt buộc chứa u.}
\]

Nếu biết các thông điệp w->u từ mọi hàng xóm w khác v, khi tạo f(u->v) phải loại đúng thông điệp v->u. Nếu giữ nó, dữ liệu của phía v sẽ quay lại chính v và các vùng không còn rời nhau.

### Hai lượt khi đã chọn một gốc tính toán

Root tạm tại 1:

- Lượt từ dưới lên tính thông điệp từ con lên cha.
- Lượt từ trên xuống dùng thông điệp cha tới u cùng các thông điệp con tới u, rồi truyền sang từng con bằng cách loại đúng nhánh đó.

Đây là một thứ tự tính phụ thuộc, không phải dựng lại cây và chạy DFS từ từng gốc. Số thông điệp chỉ bằng 2(n-1), nhưng phải tính mỗi thông điệp đủ nhanh để tổng không thành bình phương bậc.

Prefix,suffix cho tất cả các hướng đi ra của một u với tổng O(degree[u]) khi mỗi lần gộp O(1).

## 5. Đếm các tập đỉnh liên thông chứa một đỉnh

Một tập S được xem là liên thông nếu đồ thị con gồm các đỉnh S và các cạnh cây nối chúng liên thông. Khi tập chứa u, giao của nó với một nhánh hàng xóm v có hai khả năng:

1. Không lấy gì từ nhánh, đúng một cách.
2. Lấy một tập liên thông ở nhánh đó, bắt buộc chứa v để nối với u.

Nhánh v có f(v->u) cách ở khả năng thứ hai. Vì vậy hệ số lựa chọn của nhánh là:

\[
a_v=1+f_{v\to u}.
\]

Các nhánh có tập đỉnh rời nhau và chỉ nối qua u. Sau khi bắt buộc có u, mọi cặp lựa chọn từ các nhánh ghép hợp lệ độc lập, nên nhân các hệ số.

### Đáp án tại u

\[
\operatorname{answer}[u]
=\prod_{v\in N(u)}(1+f_{v\to u})\pmod M.
\]

Chính u được chọn theo đúng một cách, không có thêm hệ số 2 cho “chọn hoặc bỏ u”. Tập nào cũng chứa u nên không rỗng.

### Thông điệp u gửi sang v

Ở phía u sau khi bỏ cạnh u-v, không được dùng nhánh v. Do đó:

\[
f_{u\to v}
=\prod_{w\in N(u),w\ne v}(1+f_{w\to u})\pmod M.
\]

Đây chính là tích tất cả đóng góp trừ một vị trí. Nếu u chỉ có hàng xóm v, tích rỗng bằng 1: phía u chỉ có tập {u}.

Mỗi tập cuối có giao với từng nhánh xác định duy nhất. Vì thế phép nhân không đếm nhiều thứ tự xây cùng một tập đỉnh. Các đỉnh được phân biệt bằng số hiệu, không phân biệt tập chỉ bằng hình dạng.

## 6. Viết dưới dạng down và up

Với gốc tạm 1:

- Down[u] là thông điệp từ u lên cha, tính bằng các nhánh con của u. Với gốc, cùng recurrence cho số tập trong toàn cây chứa gốc.
- Up[u] là thông điệp từ cha của u tới u, mô tả phía ngoài cây con u. Gốc không có phía cha; đặt up[1]=0 nhưng không tạo một hàng xóm giả trong danh sách.

Lượt dưới lên:

\[
\operatorname{down}[u]
=\prod_{v\text{ là con của }u}(1+\operatorname{down}[v])\pmod M.
\]

Tại u trong lượt trên xuống, đóng góp của hàng xóm v là:

\[
a_i=
\begin{cases}
1+\operatorname{up}[u], & v=\operatorname{parent}[u],\\
1+\operatorname{down}[v], & v\text{ là con của }u.
\end{cases}
\]

Mỗi a_i lấy modulo M. Tính prefix,suffix trên **mọi hàng xóm thật**, gồm phía cha nếu có. Tích đầy đủ là answer[u]. Với mỗi con v ở vị trí i:

\[
\operatorname{up}[v]
=\operatorname{prefix}[i]\cdot\operatorname{suffix}[i+1]
\pmod M.
\]

Không cộng 1 thêm lần nữa vào up[v] ở bước gán: up[v] tự nó là số tập chứa u ở phía cha. Khi v sử dụng nhánh cha, nó mới tạo hệ số 1+up[v] để chọn hoặc bỏ cả phía đó.

Nếu nhầm up là hệ số đã cộng 1 trong một đoạn mã nhưng lại dùng như số thông điệp ở đoạn khác, kết quả sẽ lệch ở mọi nhánh tiếp theo. Tên và định nghĩa trạng thái cần nhất quán với công thức.
## 7. Bài toán hoàn chỉnh

Cho cây vô hướng đơn, liên thông gồm n đỉnh, đánh số từ 1 tới n, và một số nguyên M. Với mỗi u, đếm số tập đỉnh S thỏa:

- U thuộc S.
- Đồ thị con của cây trên các đỉnh S là liên thông.

In kết quả theo modulo M. Không yêu cầu kích thước tập cố định. Các tập khác nhau theo số hiệu đỉnh được chọn; thứ tự liệt kê không tạo cách mới.

Ràng buộc:

\[
1\le n\le200000,\qquad 1\le M\le10^9.
\]

M không được bảo đảm nguyên tố. Nếu M=1, mọi kết quả phải là 0 theo modulo, dù luôn có tập hợp lệ chứa u.

### Dữ liệu vào

Dòng đầu chứa n,M. Mỗi dòng trong n-1 dòng tiếp theo chứa u,v, biểu diễn một cạnh vô hướng, với số hiệu đỉnh thuộc đoạn 1 tới n.

Đề bảo đảm không có tự nối, không có cạnh song song và mọi đỉnh liên thông.

### Dữ liệu ra

In n số answer[1],answer[2],...,answer[n] trên một dòng, mỗi số là phần dư trong đoạn 0 tới M-1.

### Ví dụ với modulus hợp số

Dữ liệu vào:

```text
4 8
1 2
1 3
1 4
```

Kết quả:

```text
0 5 5 5
```

Cây hình sao có tâm 1. Một tập chứa 1 được chọn thêm hoặc bỏ độc lập mỗi lá, có 2^3=8 tập, phần dư 0.

Một tập chứa lá 2 có thể chỉ là {2}, hoặc chứa cả 1 rồi chọn tùy ý hai lá còn lại. Có 1+2^2=5 tập. Hai lá khác tương tự.

Tại tâm, các thừa số [2,2,2] có tích 0 modulo 8 nhưng tích bỏ một nhánh bằng 4. Kết quả gửi sang lá phải là 4; lá sau đó tạo hệ số 1+4=5.

### Ví dụ đường ba đỉnh

Dữ liệu vào:

```text
3 100
1 2
2 3
```

Kết quả:

```text
3 4 3
```

Các tập chứa 1 là {1},{1,2},{1,2,3}. Các tập chứa 2 là {2},{1,2},{2,3},{1,2,3}. Tập {1,3} không liên thông vì thiếu đỉnh nối 2.

### Ví dụ một đỉnh

Với n=1, chỉ có một tập chứa đỉnh đó là {1}. Đáp án bằng 1 modulo M. Nếu M=1, in 0; nếu M>1, in 1.

Không tạo tập rỗng như một tập chứa đỉnh 1. Số 1 trong từng hệ số nhánh chỉ biểu diễn bỏ **nhánh đó**, trong khi đỉnh trung tâm vẫn được chọn.

## 8. Cài đặt C++17 với hai lượt lặp

```cpp
#include <iostream>
#include <vector>
using namespace std;

using ll = long long;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    ll modulus;
    cin >> n >> modulus;

    vector<vector<int>> graph(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    vector<int> parent(n + 1, -1);
    vector<int> order;
    order.reserve(n);
    parent[1] = 0;
    order.push_back(1);

    for (int index = 0; index < static_cast<int>(order.size()); ++index) {
        int u = order[index];
        for (int v : graph[u]) {
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            order.push_back(v);
        }
    }

    const ll identity = 1 % modulus;
    vector<ll> down(n + 1, identity);
    vector<ll> up(n + 1, 0);
    vector<ll> answer(n + 1, 0);

    // Con truoc cha: tinh thong diep con -> cha.
    for (int index = n - 1; index >= 0; --index) {
        int u = order[index];
        ll product = identity;
        for (int v : graph[u]) {
            if (parent[v] == u) {
                ll factor = (down[v] + 1) % modulus;
                product = product * factor % modulus;
            }
        }
        down[u] = product;
    }

    // Cha truoc con: tinh dap an va thong diep cha -> con.
    for (int u : order) {
        int degree = static_cast<int>(graph[u].size());
        vector<ll> factor(degree);
        vector<ll> prefix(degree + 1, identity);
        vector<ll> suffix(degree + 1, identity);

        for (int i = 0; i < degree; ++i) {
            int v = graph[u][i];
            ll incoming = (v == parent[u]) ? up[u] : down[v];
            factor[i] = (incoming + 1) % modulus;
            prefix[i + 1] = prefix[i] * factor[i] % modulus;
        }

        for (int i = degree - 1; i >= 0; --i) {
            suffix[i] = factor[i] * suffix[i + 1] % modulus;
        }

        answer[u] = prefix[degree];

        for (int i = 0; i < degree; ++i) {
            int v = graph[u][i];
            if (parent[v] == u) {
                up[v] = prefix[i] * suffix[i + 1] % modulus;
            }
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

### Hai thứ tự xử lý phục vụ hai chiều phụ thuộc

Order có cha trước con. Duyệt ngược cho down vì con phải hoàn tất trước cha. Duyệt xuôi cho up vì thông điệp từ phía cha phải có trước khi tính tại một đỉnh.

Không cần order là một thứ tự DFS cụ thể: tính cha trước con là đủ cho hai lượt này. Cây liên thông nên order có đúng n đỉnh. Mã không dựa vào độ sâu đệ quy của cây.

### Mọi hàng xóm đều có đúng một loại thông điệp vào

Tại u:

- Hàng xóm là cha dùng up[u].
- Hàng xóm khác là con và dùng down[v].

Khi đang tạo up[v], prefix và suffix loại đúng vị trí của v trong danh sách này. Tác động của phía cha u được giữ lại nếu có, không bị bỏ chỉ vì lượt dưới lên chỉ từng xét các con.

Nếu xây prefix,suffix chỉ theo danh sách con rồi quên nhân phần phía cha, answer ở những đỉnh không phải gốc sẽ chỉ đếm các tập trong cây con của chúng.

### Không có phép chia hoặc nghịch đảo

Mã chỉ cộng 1, nhân và lấy phần dư. Những phép đó đúng với mọi M>=1 theo đề. Factor bằng 0 không cần một nhánh xử lý chia đặc biệt; prefix,suffix vẫn lấy đúng các tích còn lại.

Không kiểm tra answer=0 để kết luận không có tập. Mỗi đỉnh luôn có tập singleton {u}; kết quả 0 chỉ có thể là phần dư của số tập, như ví dụ tâm có 8 tập modulo 8.

### Đoạn rỗng được xử lý tự nhiên

Một lá có degree=1. Bỏ hàng xóm duy nhất dùng prefix[0]*suffix[1], đúng tích rỗng. Gốc một đỉnh có degree=0, answer=prefix[0]=identity.

Mã không truy cập factor[-1] hoặc yêu cầu có ít nhất một con. Vòng suffix dùng chỉ số int có dấu, nên với degree=0, i bắt đầu -1 và không chạy.

### An toàn số học

Down,up,factor,prefix,suffix đều lấy modulo và nằm trong đoạn 0 tới M-1. Phép cộng incoming+1 không vượt M. Tích hai phần dư nhỏ hơn 10^18 theo M<=10^9, nằm trong long long có dấu 64 bit.

Các phép nhân được thực hiện bằng long long vì các toán hạng đã có kiểu ll. Không dùng int cho hai thừa số rồi mới chuyển kết quả sau phép nhân.

Nếu tăng M đáng kể, phải tính lại cận tích hoặc dùng cách nhân modulo phù hợp. Số học an toàn ở giới hạn này không tự mở rộng cho mọi modulus có thể đọc được vào long long.

## 9. Chứng minh tính đúng

### Down mô tả đúng phần cây con

Ở lá, tập liên thông trong phía lá bắt buộc chứa lá chỉ có chính nó, được đếm bằng tích rỗng 1 modulo M.

Giả sử down của mọi con đúng. Một tập trong cây con u chứa u chọn ở mỗi nhánh hoặc rỗng, hoặc một tập liên thông chứa con đầu nhánh. Hệ số 1+down[v] đếm đúng hai loại lựa chọn ấy.

Các lựa chọn ở các nhánh rời nhau ghép độc lập qua u và mỗi tập có phân tách theo nhánh duy nhất. Nhân các hệ số cho down[u] đúng. Lượt ngược order giữ thứ tự cần cho quy nạp.

### Up được tính đúng từ thông điệp các phía

Xét u trong lượt xuôi. Thông điệp từ phía cha đã đúng vì cha đã được xử lý trước; mọi thông điệp từ phía con đã đúng từ lượt dưới lên.

Tập liên thông ở phía u sau khi bỏ cạnh u-v có thể lấy độc lập từ mọi nhánh khác v, luôn chứa u. Prefix[i]*suffix[i+1] gộp đúng các nhánh đó, không chứa bất kỳ đỉnh nào thuộc phía v.

Vì vậy giá trị gán up[v] chính là f(u->v) cần thiết. Quy nạp theo order cho mọi thông điệp cha tới con đúng.

### Answer dùng toàn bộ nhánh một lần

Khi xử lý u, tất cả thông điệp vào đúng. Tích mọi hệ số đếm đúng các tập chứa u trên toàn cây theo cùng phân tách nhánh duy nhất.

Prefix[degree] chứa mỗi nhánh đúng một lần. Chính u được chọn cố định, nên không có thêm nhân tử lựa chọn ở u. Các phép modulo bảo toàn kết quả đếm theo phần dư dù M hợp số.

Kết hợp hai lượt và bước gộp cho answer đúng với mọi đỉnh, không chỉ gốc tính toán.

## 10. Độ phức tạp

Tạo parent và order xét mỗi mục kề một lần. Lượt down cũng xét các mục kề một lần và chỉ gộp các cạnh con.

Tại u trong lượt up:

- Tạo factor và prefix: O(degree[u]).
- Tạo suffix: O(degree[u]).
- Gán thông điệp cho các con: O(degree[u]).

Vì:

\[
\sum_u\operatorname{degree}[u]=2(n-1),
\]

tổng thời gian là O(n), gồm cả khởi tạo các vùng rỗng và xuất n đáp án.

Các mảng theo đỉnh và đồ thị dùng O(n). Factor,prefix,suffix chỉ giữ cho một u tại một thời điểm, có độ dài tối đa O(n). Tổng bộ nhớ O(n), không giữ một bản prefix đầy đủ của mọi gốc khác nhau.

Cây hình sao vẫn tuyến tính: tâm bậc n-1 tạo ba lượt quét dài O(n), thay vì n-1 lần quét lại gần toàn danh sách.

Nếu đóng góp là một bảng K trạng thái và mỗi phép gộp tốn O(K^2), prefix,suffix chỉ giảm số lần gộp theo bậc. Chi phí mỗi phép gộp vẫn phải nhân vào cận tổng; không tự báo O(n) khi phần tử đang gộp không còn là một số.
## 11. Theo dõi prefix,suffix khi tích toàn bộ bằng 0

Ở tâm ví dụ sao, các hệ số đều bằng 2 modulo 8:

```text
factor:  [2, 2, 2]
prefix:  [1, 2, 4, 0]
suffix:  [0, 4, 2, 1]
```

Các vị trí prefix,suffix là cận của đoạn, không phải cùng chỉ số với factor theo một nghĩa đóng.

| Nhánh bị bỏ i | Phần trái | Phần phải | Tích còn lại |
|---:|---:|---:|---:|
| 0 | prefix[0]=1 | suffix[1]=4 | 4 |
| 1 | prefix[1]=2 | suffix[2]=2 | 4 |
| 2 | prefix[2]=4 | suffix[3]=1 | 4 |

Tích đầy đủ prefix[3]=0, nhưng không có tích bỏ một nhánh nào bằng 0. Không thể khôi phục những kết quả đó bằng một phép chia số nguyên trên tích đầy đủ.

### Khi có nhiều thừa số 0

Ví dụ factor=[0,3,0] modulo một M thích hợp. Bỏ một vị trí 0 vẫn còn vị trí 0 khác, nên tích còn lại vẫn bằng 0. Bỏ vị trí 3 cũng giữ hai thừa số 0.

Prefix,suffix xử lý đúng theo từng vị trí mà không cần tách riêng số lượng số 0. Nếu một phương án dùng tổng tích kèm số lượng thừa số 0 và nghịch đảo của phần khác, đó là một thiết kế khác cần phân tích điều kiện của từng thừa số. Bản bài này không cần những nhánh đặc biệt đó.

### Không thay giá trị 0 bằng 1 để “tránh mất tích”

Một hệ số 0 modulo M có thể biểu diễn rất nhiều lựa chọn thật, số lượng chia hết cho M. Đổi nó thành 1 sẽ làm sai số cách khi ghép với các vùng khác.

Phần tử trung hòa 1 dành cho **không có thừa số**, không dành để thay mọi thừa số có giá trị bằng 0. Loại một vị trí và sửa giá trị của vị trí ấy thành 1 chỉ tương đương khi được thực hiện như một thao tác có kiểm soát trên chính tích đó, không phải xóa số 0 khỏi dữ liệu toàn cục.

## 12. Cùng công thức cho phép gộp khác

### Tổng: có thể trừ, nhưng vẫn cần đúng tập đóng góp

Nếu mọi a_i là một số cộng được, kết quả bỏ i bằng total-a_i. Prefix,suffix cũng trả đúng phép tính này và không cần thiết khi đã có một tổng đầy đủ an toàn.

Nếu tổng được lưu modulo, phép trừ phải chuẩn hóa về phần dư theo quy ước ngôn ngữ. Nếu tổng từng bị bão hòa, cắt ngưỡng hoặc biến đổi mất thông tin, không mặc định còn có thể trừ để khôi phục phần còn lại.

Kỹ thuật cần chọn theo phép gộp đang lưu, không theo tên biến là total.

### Cực đại: không có phép trừ tương ứng

Muốn bỏ một đóng góp khỏi max, biết riêng max tổng và giá trị bị bỏ chưa đủ để biết max còn lại. Prefix,suffix cực đại xử lý trực tiếp bằng cùng công thức.

Có thể tối ưu riêng bằng hai giá trị lớn nhất **theo vị trí**. Phải giữ đủ trường hợp đồng hạng: với [10,10,3], bỏ một vị trí 10 vẫn còn max=10. Nếu chỉ giữ hai giá trị phân biệt 10 và 3 rồi nhận rằng bỏ max thì trả 3, kết quả sẽ sai.

Giữ id vị trí tạo max hoặc số lần max xuất hiện là một cách xử lý riêng. Prefix,suffix giữ tính đúng tự nhiên vì vị trí bị bỏ không làm mất phần tử đồng hạng ở vị trí khác.

### Chiều cao và khoảng cách xa nhất trên cây

Một thông điệp h(u->v) có thể biểu diễn khoảng cách lớn nhất từ u tới một đỉnh ở phía u sau khi bỏ cạnh u-v, tính cả u với khoảng cách 0.

Với cây cạnh độ dài 1, nhánh w đóng góp 1+h(w->u). Để gửi sang v, lấy max của mọi nhánh khác v và giá trị 0 của chính u.

Prefix,suffix max cho phép loại từng nhánh, tương tự tích đếm của bài chính. Khi truyền một thông điệp từ u sang v, phải giữ rõ nó đo khoảng cách từ u hay đã cộng thêm cạnh u-v; không cộng cạnh hai lần ở cả phía gửi lẫn phía nhận.

### Gộp một cặp số: số đỉnh và tổng khoảng cách

Để tính tổng khoảng cách từ mỗi u tới mọi đỉnh, có thể gửi một cặp dữ liệu:

```text
(count, totalDistanceFromBoundary)
```

Thông điệp v->u có count đỉnh ở phía v và tổng khoảng cách đo từ v. Qua cạnh trọng số w, đóng góp nhìn từ u trở thành:

```text
(count, totalDistanceFromV + w * count)
```

Gộp các nhánh bằng cộng từng thành phần. Chính u đóng góp (1,0). Khi gửi u->v, loại nhánh v rồi thêm chính u, tạo dữ liệu phía u đo từ u. Phía v sẽ cộng độ dài cạnh khi nhận.

Ở bài này phép gộp cặp là cộng nên có thể dùng tổng rồi trừ cặp cần bỏ. Prefix,suffix là cách tổng quát hơn để thực hiện cùng thao tác mà không phụ thuộc một phép nghịch đảo cụ thể.

Ví dụ này làm rõ ba bước riêng: biến đổi qua cạnh, gộp các nhánh và thêm đóng góp tại đỉnh. Không phải ở mọi DP thông điệp gửi đi đều chỉ bằng một prefix nhân một suffix như công thức đếm đã chọn.

### Trạng thái là một bảng

Nếu thông điệp chứa K giá trị theo số lượng đã chọn, phép gộp có thể là duyệt các cặp ngân sách. Prefix,suffix khi ấy lưu các bảng chứ không còn một số.

Tính kết hợp và điều kiện tương thích phải được chứng minh theo mô hình. Một phép bỏ nhánh có thể cần gộp hai bảng với chi phí O(K^2), không còn O(1). Bộ nhớ các prefix tại một đỉnh bậc d cũng nhân theo kích thước bảng.

Không dùng số lượng thông điệp O(n) để suy toàn thuật toán tuyến tính khi mỗi thông điệp đã lớn và đắt để hợp nhất.

## 13. Tách gộp nhánh khỏi đóng góp tại đỉnh

Trong bài chính, một tập bắt buộc chọn u theo đúng một cách, nên nhân tử của u là 1. Nếu mỗi đỉnh được chọn còn có b[u] lựa chọn nội bộ độc lập, các thông điệp có thể cần nhân b[u] một lần sau khi gộp các nhánh.

Khi đó, với mô hình đã nêu:

\[
f_{u\to v}
=b[u]\prod_{w\ne v}(1+f_{w\to u}).
\]

Đáp án tại u dùng cùng b[u] nhân tích mọi nhánh. Không nhân b[u] một lần cho mỗi nhánh, vì lựa chọn tại u chỉ xuất hiện một lần trong cấu hình cuối.

B là số lựa chọn theo một mô hình đếm, không phải bất kỳ trọng số tối ưu nào được đặt vào công thức nhân. Nếu bài hỏi tổng nhỏ nhất hoặc trọng số lớn nhất, phải xác định lại trạng thái và phép gộp.

### Các nhánh có thể không độc lập sau khi cố định u

Nếu đề giới hạn chọn đúng K đỉnh hoặc yêu cầu chỉ có một nhánh được mở, không thể lấy độc lập “chọn hoặc bỏ” ở mọi nhánh rồi nhân trực tiếp một số.

Cần thông tin tài nguyên hoặc trạng thái biên để chỉ ghép những lựa chọn tương thích. Prefix,suffix giúp loại một nhánh trong cấu trúc gộp hợp lệ, không làm những nhánh có ràng buộc chung tự trở thành độc lập.

Hãy chứng minh recurrence trước, rồi mới dùng prefix,suffix để giảm phần tính lại. Một phép gộp sai được tăng tốc vẫn cho đáp án sai.

## 14. Gốc tính toán, dữ liệu tĩnh và phạm vi áp dụng

### Đáp án chứa u không phụ thuộc gốc tạm

Root 1 chỉ tạo thứ tự tính down và up. Answer[u] đếm tập liên thông chứa u trên cây vô hướng, không có điều kiện “chỉ nằm dưới u theo gốc 1”.

Nếu chọn một gốc tính toán khác và thực hiện lại đúng hai lượt, answer theo số hiệu đỉnh giữ nguyên. Các giá trị down,up và parent có thể đổi vì cách chia phía cha–con đổi.

Không so hai mảng down từ hai gốc rồi kết luận một lời giải sai. Cần so những đối tượng có cùng ý nghĩa, nhất là mảng answer cuối.

### Không cần chuyển gốc vật lý n lần

Reroot DP ở đây tính các thông điệp hai chiều trên mỗi cạnh. Nó không sửa toàn bộ parent cho từng u rồi chạy lại phép nhân từ đầu.

Giữ một gốc tạm cùng hai lượt xử lý là đủ vì mỗi phía cạnh có đúng một kết quả được tái sử dụng. Đây là phần chia sẻ công việc chính; prefix,suffix tránh lặp lại các nhánh ngay trong một đỉnh.

### Thay cạnh làm thay thông điệp

Mã dành cho cây tĩnh. Nếu thêm,xóa hoặc nối lại một cạnh, các phía sau khi bỏ cạnh thay đổi và down,up cũ có thể không còn đúng.

Tương tự, nếu có thêm dữ liệu b[u] thay đổi trong mô hình mở rộng, các thông điệp phụ thuộc b có thể bị ảnh hưởng ở nhiều nơi. Không thay một ô factor ở một đỉnh rồi coi toàn bộ answer khác đã tự cập nhật.

Cần xây lại khi giới hạn cho phép hoặc dùng phương pháp duy trì được thiết kế cho kiểu cập nhật. Prefix,suffix là công cụ tính một tập phép loại hiện tại, không tự là cấu trúc động cho mọi cây.

### Không dùng trực tiếp trên đồ thị có chu trình

Khi bỏ cạnh trong cây, hai phía tách rời. Trong đồ thị có chu trình, phía hàng xóm có thể nối lại với u qua nhánh khác. Những vùng không rời nhau nên phép nhân các lựa chọn sẽ đếm các tương tác sai.

Một cây khung chỉ giữ một phần cạnh, không bảo toàn mọi tập liên thông của đồ thị gốc. Chạy recurrence trên cây khung cho số tập của cây đó, không phải lời giải tự động cho đồ thị tổng quát.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Với mỗi con lại nhân tất cả con khác | Có thể O(n^2) ở cây sao | Tạo prefix,suffix một lần tại mỗi u |
| Chia tích tổng bằng số nguyên | Không phải phép loại thừa số trong modulo | Gộp trực tiếp hai phần hoặc chứng minh điều kiện nghịch đảo |
| Dùng nghịch đảo mọi thừa số vì M nguyên tố | Thừa số 0 vẫn không có nghịch đảo | Prefix,suffix xử lý cả thừa số 0 |
| Dùng lũy thừa M-2 cho modulus hợp số tùy ý | Không có bảo đảm nghịch đảo theo công thức đó | Không dùng phép chia trong lời giải này |
| Prefix[0]=0 cho bài tích khi M>1 | Mọi prefix thành 0 | Dùng 1 modulo M cho tích rỗng |
| Bỏ i bằng prefix[i+1]*suffix[i+1] | Vẫn giữ chính thừa số i | Dùng prefix[i]*suffix[i+1] |
| Suffix chạy sai chiều | Dùng dữ liệu chưa tính hoặc đảo thứ tự | Tính từ d-1 về 0 |
| Cấp mảng dài d thay d+1 | Không có ô đoạn rỗng ở cận d | Cấp đủ hai cận |
| Chỉ gộp các con ở lượt up | Mất mọi tập đi qua phía cha | Có một đóng góp cho mọi hàng xóm thật |
| Không loại nhánh v khi tạo up[v] | Đưa dữ liệu của v quay lại chính nó | Bỏ đúng vị trí v trong danh sách u |
| Nhầm up[v] là hệ số 1+thông điệp ở một chỗ | Cộng 1 thiếu hoặc thừa | Giữ định nghĩa up là thông điệp, factor mới cộng 1 |
| Lượt up chạy con trước cha | Phần phía cha chưa có | Dùng order cha trước con |
| Lượt down chạy cha trước con | Bảng con chưa hoàn tất | Duyệt ngược order |
| Số cách 0 bị coi không có phương án | Nhầm phần dư với khả thi | Modulo có thể cho 0 dù số tập thật dương |
| Loại mọi đóng góp có cùng giá trị với a_i | Bỏ nhầm nhiều nhánh | Loại theo vị trí hoặc danh tính nhánh |
| Dùng hai max phân biệt để bỏ một max đồng hạng | Mất phần tử bằng max còn lại | Giữ vị trí, tần suất hoặc dùng prefix,suffix |
| Thay phép nhân bằng phép không giao hoán nhưng đảo phần gộp | Sai thứ tự của mô hình | Giữ prefix trái trước suffix phải và định nghĩa thứ tự nhánh |
| Coi phép gộp bảng K trạng thái là O(1) | Bỏ hệ số thời gian,bộ nhớ | Tính chi phí thật của từng lần combine |
| Không xử lý n=1 hoặc M=1 | Sai tích rỗng hoặc kết quả phần dư | Dùng identity=1%M và không đòi có hàng xóm |
| Dùng thông điệp cũ sau đổi cạnh | Phía cạnh không còn như cũ | Xây lại hoặc có phương pháp cập nhật phù hợp |

Khi một đáp án ở gốc đúng nhưng những đỉnh khác sai, hãy kiểm tra nhánh cha có được đưa vào factor và nhánh con có bị loại khỏi chính up của nó hay không. Hai lỗi đó có thể không ảnh hưởng down của gốc nên dễ bị bỏ qua nếu chỉ thử một nguồn.

Khi chỉ sai ở modulus hợp số hoặc ở kết quả bằng 0, hãy xem lại phép chia và việc dùng phần dư làm dấu không thể. Những lỗi này thuộc hợp đồng số học, không phải lý do đổi thứ tự cây hoặc chọn một gốc khác.
## 16. Bộ ca tự kiểm thử

Các ca trong bảng là các cây độc lập, modulus thuộc đúng phạm vi bài.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh,M>1 | Không cạnh | Answer=1 |
| Một đỉnh,M=1 | Không cạnh | Answer=0 theo modulo |
| Hai đỉnh | Một cạnh | Mỗi đỉnh thuộc hai tập: singleton và cả cây |
| Chuỗi | Các đỉnh nối theo thứ tự | Có công thức answer[i]=i(n-i+1) modulo M |
| Sao,tâm là 1 | Nhiều con ở gốc | Cần prefix,suffix để tránh bậc hai |
| Sao,tâm khác 1 | Gốc tạm nằm ở lá | Phải dùng thông điệp phía cha tại tâm và các lá khác |
| Modulus hợp số | 4,8,12 hoặc giá trị khác | Không phụ thuộc nghịch đảo Fermat |
| Modulus nguyên tố với hệ số 0 | Chẳng hạn chuỗi 5 đỉnh modulo 5 | Loại thừa số 0 vẫn trả tích còn lại đúng |
| Nhiều nhánh giống nhau | Cùng giá trị thông điệp | Chỉ loại một vị trí, không loại mọi giá trị bằng nhau |
| Nhiều mức phân nhánh | Có cả cha và nhiều con ở một đỉnh | Up và down dùng đúng hướng |
| Modulus lớn | M gần 10^9 | Tích thực hiện bằng long long |
| Chuỗi 200000 đỉnh | Độ sâu lớn | Hai lượt lặp, không đệ quy sâu |
| Sao 200000 đỉnh | Bậc lớn | Thời gian theo tổng bậc, bộ nhớ mảng tạm tuyến tính |

### Ca gốc tạm nằm ở lá

Dữ liệu vào:

```text
5 100
1 3
2 3
3 4
3 5
```

Kết quả:

```text
9 9 16 9 9
```

Tâm 3 của sao có bốn lá, nên các tập chứa nó có 2^4=16 cách. Mỗi lá có một tập singleton và 2^3 cách chọn cùng tâm, tổng 9.

Mã root tại 1, tức một lá. Khi xử lý 3, phía cha chứa đỉnh 1 phải được coi như một nhánh lựa chọn. Nếu chỉ tính các con của 3 trong lượt trên xuống, kết quả tâm và các lá khác sẽ thiếu các tập có đỉnh 1.

### Ca modulus nguyên tố nhưng có thừa số 0

Dữ liệu vào:

```text
5 5
1 2
2 3
3 4
4 5
```

Kết quả:

```text
0 3 4 3 0
```

Một tập liên thông trên chuỗi là một đoạn liên tiếp. Số đoạn chứa đỉnh i bằng i*(n-i+1), nên các số thật là 5,8,9,8,5 trước khi lấy modulo.

Ở gốc 1, nhánh phía 2 có bốn tập liên thông chứa 2, tạo hệ số 1+4=0 modulo 5. Để gửi thông điệp 1->2, cần bỏ hệ số ấy và trả tích rỗng 1, không phải chia số 0 bằng một giá trị không có nghịch đảo.

Ca này xác nhận số nguyên tố không thay được điều kiện thừa số khác 0 của một phép chia theo modulo.

### Ca modulus hợp số làm mất thông tin của tích tổng

Dùng ví dụ sao n=4,M=8. Tổng tích tại tâm bằng 0 nhưng mọi thông điệp từ tâm sang một lá bằng 4. Mọi đáp án lá bằng 5.

Nếu một mã trả 0 cho cả bốn đỉnh, cần xem lại cách loại thừa số. Không sửa bằng cách thay mọi số 0 thành 1, vì chính đáp án tâm 0 là kết quả phần dư đúng.

### Công thức tham chiếu trên chuỗi và sao

Với chuỗi 1-2-...-n, tập liên thông là đoạn [l,r]. Một đoạn chứa i khi l<=i<=r, có:

\[
\operatorname{answer}[i]
=i(n-i+1)\pmod M.
\]

Với sao n>=2, tâm c và n-1 lá:

\[
\operatorname{answer}[c]=2^{n-1}\pmod M,
\]

\[
\operatorname{answer}[\text{lá}]
=1+2^{n-2}\pmod M.
\]

Tính lũy thừa tham chiếu bằng nhân modulo, không suy 2^(n-2) bằng cách chia phần dư 2^(n-1) cho 2 khi M có thể chẵn.

Các công thức này cho phép kiểm tra hình dạng lớn mà không cần vét cạn. Chuỗi kiểm tra phụ thuộc nhiều tầng, sao kiểm tra loại từng nhánh ở một đỉnh bậc lớn; chúng bổ sung cho nhau.

### Vét cạn tập đỉnh trên cây nhỏ

Với n nhỏ, chẳng hạn n<=16:

1. Liệt kê mọi mặt nạ khác rỗng.
2. Chọn một đỉnh trong mặt nạ, duyệt chỉ qua các đỉnh được chọn.
3. Nếu duyệt được hết mặt nạ, tập đó liên thông.
4. Với mỗi u trong tập liên thông này, tăng answerReference[u] một lần, lấy modulo M.

So mọi answer với bản reroot. Mỗi mặt nạ là một tập duy nhất nên không đếm thứ tự chọn đỉnh. Không chỉ liệt kê các tập chứa gốc 1, vì các đáp án ở những đỉnh khác còn gồm những tập hoàn toàn nằm ngoài gốc.

Cách này có chi phí theo 2^n, chỉ phục vụ dữ liệu nhỏ. Nó kiểm tra trực tiếp mục tiêu liên thông, không dùng lại công thức tích thông điệp hoặc prefix,suffix đang cần xác nhận.

Nên thử nhiều modulus: 1,nguyên tố nhỏ,hợp số nhỏ và gần giới hạn. Cùng một số tập thật sẽ có các phần dư khác nhau, tạo các trường hợp bằng 0 ở những vị trí khác nhau.

### Một tham chiếu khác để kiểm tra lượt up

Trên cây nhỏ, với mỗi r từ 1 tới n, root lại toàn cây tại r rồi tính số tập liên thông chứa r bằng một lượt DP dưới lên:

\[
\operatorname{count}[u]
=\prod_{v\text{ là con}}(1+\operatorname{count}[v]).
\]

Giá trị tại r là đáp án tham chiếu của r. Chạy n lần có thời gian O(n^2), không phù hợp dữ liệu lớn nhưng không dùng thao tác loại một nhánh ở lượt trên xuống.

Nếu tham chiếu này khớp vét cạn nhưng bản hai lượt sai, có thể tập trung kiểm tra up, vị trí hàng xóm trong prefix,suffix và thứ tự cha trước con. Nó giúp tách lỗi recurrence đếm khỏi lỗi tính lại thông điệp.

### Kiểm tra riêng phép loại một vị trí

Với một dãy factor nhỏ, tính cho mỗi i tích mọi j khác i bằng vòng lặp trực tiếp. So với prefix[i]*suffix[i+1] modulo M.

Thử các dãy:

```text
[2]
[2,3]
[2,2,2] modulo 8
[0,3,4]
[0,3,0]
```

Cũng thử d=0 cho tích đầy đủ của một đỉnh không hàng xóm; không có truy vấn loại vị trí nào trong một dãy rỗng. Với d=1, kết quả bỏ vị trí duy nhất phải là identity.

Kiểm tra lớp mảng riêng giúp tìm lỗi lệch một ở prefix,suffix mà không phải phân tích toàn bộ cây. Sau khi lớp đó đúng, vẫn cần kiểm tra các factor được tạo từ đúng thông điệp phía cha hoặc phía con.

### Bất biến của hai lượt

Có thể tự đối chiếu trên dữ liệu nhỏ:

- Order chứa n đỉnh, mỗi cha đứng trước các con.
- Với một lá không phải gốc, down bằng 1 modulo M.
- Down[u] bằng tích 1+down[v] trên các con, không gồm phía cha.
- Mọi factor,prefix,suffix,down,up,answer nằm trong đoạn 0 tới M-1.
- Prefix[0] và suffix[degree] đều bằng identity.
- Prefix[degree]=suffix[0], là tích mọi đóng góp tại u.
- Với mỗi con v ở vị trí i, up[v] không dùng factor[i].

Không yêu cầu down của gốc bằng up của gốc. Down của gốc là số tập toàn cây chứa gốc; up của gốc là giá trị quy ước cho phía cha không tồn tại và không được thêm vào danh sách hàng xóm.

Không yêu cầu answer phải dương trong miền phần dư. Với M=1 mọi giá trị bằng 0, và với M>1 một số lượng lớn vẫn có thể chia hết cho M.

### Kiểm tra thông điệp theo từng phía cạnh

Trên cây rất nhỏ, bỏ cạnh u-v rồi lấy thành phần chứa u. Vét cạn những tập trong thành phần đó, bắt buộc chứa u và liên thông, cho giá trị tham chiếu của f(u->v).

So từng hướng của cạnh với down hoặc up tương ứng theo gốc đang dùng. Hai hướng không nhất thiết bằng nhau vì kích thước và hình dạng hai phía có thể khác.

Cách này phát hiện một thông điệp đã vô tình mang cả dữ liệu của phía bị loại. Một mảng answer tình cờ đúng modulo nhỏ có thể chưa làm lộ mọi thông điệp sai; đối chiếu từng phía cụ thể cung cấp thêm bằng chứng khi gỡ lỗi.

### Các phép biến đổi giữ kết quả

- Đổi thứ tự các hàng xóm không đổi answer của bài đếm này vì phép nhân các nhánh giao hoán.
- Đảo hai đầu một cạnh vô hướng không đổi cây.
- Hoán vị nhãn đỉnh làm answer hoán vị tương ứng, không đổi các giá trị đếm theo cấu trúc.
- Đổi gốc tính toán nhưng thực hiện lại đúng hai lượt giữ nguyên answer.
- Nếu có số đếm thật từ vét cạn nhỏ, lấy nó theo các modulus khác nhau phải khớp từng lần chạy tương ứng.

Không so trực tiếp parent,down,up giữa các gốc khác nhau vì các phía mà chúng mô tả đã đổi. Cùng một đáp án nội tại có thể được tính bằng những giá trị trung gian khác nhau.

### Kiểm tra giới hạn lớn

Chuỗi dài làm chiều cao gần n, cần bảo đảm không còn một lời gọi DFS đệ quy sâu ở bước tạo parent hoặc tính down. Sao lớn kiểm tra không có vòng “mỗi con quét lại mọi con” còn sót trong lượt up.

Các mảng tạm theo degree được tạo rồi hủy cho từng đỉnh. Tổng số phần tử được khởi tạo theo toàn bộ vòng là O(n), còn bộ nhớ đỉnh bậc lớn nhất vẫn O(n). Không giữ lại một bảng cho từng **gốc chạy lại**, vì bản tuyến tính không cần các lần root riêng đó.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Bỏ phần tử i dùng prefix ở cận nào?

Dùng prefix[i] cho các vị trí trước i và suffix[i+1] cho các vị trí sau i. Prefix[i+1] đã chứa a_i nên không loại được nó.

### Câu 2. Tại sao các mảng cần d+1 ô?

Để có kết quả của đoạn rỗng trước phần tử đầu và sau phần tử cuối. Nhờ đó công thức bỏ một vị trí dùng chung cho cả hai biên, kể cả d=1.

### Câu 3. Phép gộp cần giao hoán không?

Không cho phép loại một vị trí theo thứ tự bằng prefix,suffix; cần tính kết hợp và phần tử trung hòa. Nếu không giao hoán, phải giữ nguyên thứ tự đoạn trái rồi đoạn phải và mô hình thứ tự nhánh tương ứng.

### Câu 4. Modulus nguyên tố có đủ để chia mọi thừa số không?

Không. Thừa số 0 theo modulo không có nghịch đảo. Một số cách thật dương có thể tạo thừa số bằng 0 sau khi lấy modulo, nên lỗi này vẫn có thể xuất hiện dưới modulus nguyên tố.

### Câu 5. Vì sao ví dụ [2,2,2] modulo 8 không chia tích tổng được?

Tích đầy đủ bằng 0, nhưng bỏ một thừa số cho 4. Số 2 không có nghịch đảo modulo 8, còn phép chia số nguyên 0/2 không biểu diễn thao tác cần làm.

### Câu 6. Tại sao hệ số nhánh là 1+f mà không chỉ f?

Vì tập chứa u được phép không chọn đỉnh nào từ nhánh đó, có đúng một cách rỗng ở nhánh. Nếu chọn thì phải dùng một tập liên thông chứa đầu nhánh, có f cách.

### Câu 7. Up[v] có bao gồm cây con v không?

Không. Nó mô tả các tập ở phía cha sau khi bỏ cạnh cha-v, chứa đỉnh cha. Khi tạo up[v], phải loại đóng góp của v để tránh phản hồi chính dữ liệu phía v.

### Câu 8. Tại sao phải tính down ngược order và up xuôi order?

Down cần kết quả các con trước cha. Up tại một đỉnh cần thông điệp từ phía cha đã được tính. Hai chiều xử lý đáp ứng hai chiều phụ thuộc đó.

### Câu 9. N=1 cho tích rỗng thì đáp án bằng bao nhiêu?

Một tập singleton, nên bằng 1 modulo M. Với M=1, phần dư là 0. Không cần có cạnh hoặc một con để tạo tập chứa đỉnh duy nhất.

### Câu 10. Hai nhánh có cùng đóng góp thì loại một nhánh có bỏ cả hai không?

Không. Loại theo vị trí. Nhánh còn lại vẫn phải được giữ. Đây cũng là lý do xử lý hai giá trị max đồng hạng cần giữ thông tin vị trí hoặc tần suất nếu dùng cách đặc thù.

### Câu 11. Prefix,suffix có làm mọi DP đổi gốc thành O(n) không?

Không. Nó giảm số lần gộp theo bậc, nhưng phải tính chi phí của một lần gộp và kích thước trạng thái. Với một số đếm và nhân modulo ở bài này, chi phí hằng số nên tổng tuyến tính; với bảng lớn có thể cao hơn.

### Câu 12. Vì sao đổi gốc tính toán không đổi answer?

Answer đếm các tập liên thông chứa từng đỉnh trên cây vô hướng, không bị giới hạn trong cây con theo một gốc. Gốc chỉ quyết định cách chia down và up để tính mọi phía cạnh hiệu quả.

Prefix và suffix biến việc bỏ lần lượt một đóng góp thành ghép hai phần đã chuẩn bị, không đòi một phép nghịch đảo. Trong DP đổi gốc, phải xác định đúng thông điệp từ mỗi phía, loại nhánh nhận và giữ các phép chuyển qua cạnh hoặc tại đỉnh. Khi recurrence đã đúng và mỗi lần gộp có chi phí hằng số, toàn bộ các phép loại theo mọi đỉnh chỉ cần thời gian theo tổng bậc của cây.