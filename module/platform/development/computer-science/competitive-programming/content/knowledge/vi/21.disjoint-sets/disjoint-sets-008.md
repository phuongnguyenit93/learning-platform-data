# Kiểm tra trường hợp hợp cùng thành phần và phụ thuộc thứ tự

Một phép hợp DSU không phải lúc nào cũng làm số thành phần giảm. Hai đối số có thể là cùng một đỉnh, hai đỉnh đã nối trực tiếp hoặc hai đỉnh đã liên thông qua một đường dài. Trong mọi trường hợp đó, hai lần tìm gốc cho cùng một đại diện.

Nhánh **hai gốc bằng nhau** cần được xử lý có chủ ý. Với kích thước thành phần, ta không cộng thêm gì; với một cạnh mới trong đồ thị, số cạnh có thể vẫn tăng; với ràng buộc có trọng số, có thể cần kiểm tra mâu thuẫn. Một lệnh `return` đúng cho thao tác hợp cơ bản không tự đúng cho mọi dữ liệu gắn với sự kiện đầu vào.

Bài học đồng thời phân biệt những kết quả phụ thuộc thứ tự và không phụ thuộc thứ tự. Xử lý cùng các cạnh vô hướng bằng DSU cho cùng phân hoạch cuối cùng, nhưng không nhất thiết cho cùng gốc, cùng mảng cha hoặc cùng danh sách cạnh hợp thành công. Các đáp án sau từng tiền tố cũng có thể khác vì đồ thị lúc được hỏi khác nhau.

Ví dụ xuyên suốt duy trì số thành phần và số cặp đỉnh liên thông khi thêm cạnh. Từ đó ta xây các ca hợp lặp, tự nối, thay đổi thứ tự và đối chiếu bằng một mô hình đồ thị nhỏ.

## 1. Khi nào hai đỉnh đã cùng thành phần?

DSU lưu một phân hoạch của n phần tử. Mỗi tập được biểu diễn bằng một cây cha, gốc là đại diện.

Điều kiện đúng để biết u và v cùng tập là:

\[
find(u)=find(v).
\]

Có ba tình huống thường gặp:

| Tình huống đầu vào | Vì sao cùng thành phần? |
|---|---|
| u bằng v | Một phần tử luôn cùng tập với chính nó |
| Cạnh u-v đã được thêm trước đó | Hai đầu đã được hợp khi cạnh đầu tiên được xử lý |
| Chưa có cạnh trực tiếp nhưng đã có đường u tới v | Các phép hợp dọc đường đã đưa chúng về cùng tập |

Ví dụ đã thêm `(1,2)` và `(2,3)`, thì hợp `(1,3)` không thay đổi phân hoạch dù cạnh đó chưa từng xuất hiện.

Không dùng việc “đã thấy cặp đầu mút này chưa” để quyết định có cần hợp không. Hai cạnh khác nhau vẫn có thể nối hai đỉnh đã liên thông. Ngược lại, nếu một bài có quy tắc phân biệt cạnh theo mã, việc trùng đầu mút cũng không tự xóa ý nghĩa của một sự kiện cạnh mới.

### Cha trực tiếp không phải đại diện trong mọi thời điểm

Hai đỉnh có cha trực tiếp khác nhau vẫn có thể về chung một gốc. Chỉ so `parent[u]==parent[v]` có thể bỏ sót trường hợp cùng tập.

Find cũng có thể nén đường đi, khiến mảng cha thay đổi trong một truy vấn chỉ đọc về mặt phân hoạch. Thay đổi hình dạng cây không có nghĩa thay đổi tập thành viên.

## 2. Hợp cùng thành phần phải giữ những gì?

Một hàm hợp cơ bản thường trả:

- `true` khi nối hai thành phần khác nhau.
- `false` khi hai đối số vốn cùng thành phần.

Sau khi tìm hai gốc a và b:

```cpp
if (a == b) {
    return false;
}
```

phải xuất hiện trước những cập nhật chỉ có nghĩa với hai tập rời nhau.

| Dữ liệu của phân hoạch | Hai gốc khác nhau | Hai gốc giống nhau |
|---|---|---|
| Số thành phần | Giảm đúng 1 | Giữ nguyên |
| Kích thước tập mới | Cộng hai kích thước | Giữ nguyên |
| Tổng trọng số các đỉnh trong tập | Cộng tổng hai tập | Giữ nguyên |
| Số cặp đỉnh khác nhau cùng tập | Tăng theo tích hai kích thước | Giữ nguyên |
| Rank phục vụ cân bằng cây | Có thể tăng nếu hai rank bằng nhau | Không tăng |

Các ô size hoặc tổng của đỉnh không còn là gốc có thể giữ giá trị cũ. Mọi truy vấn thành phần phải tìm gốc trước khi đọc metadata có ý nghĩa tại gốc.

### Lỗi nhân đôi kích thước

Nếu a bằng b mà vẫn viết:

```cpp
size[a] += size[b];
```

thì đã cộng một tập với chính nó. Tập có 3 phần tử sẽ bị báo thành 6, dù không có phần tử nào mới.

Nếu tiếp tục hợp lặp, giá trị sai có thể tăng rất nhanh và tràn. Đổi size sang kiểu rộng hơn chỉ trì hoãn biểu hiện; cách sửa là không thực hiện phép cộng sai về tập hợp.

Tương tự, `--components` trên mọi cạnh nhập sẽ sai khi có cạnh dư. Số cạnh đầu vào không bằng số lần hợp thành công.

## 3. Điều gì vẫn có thể cần cập nhật khi cùng gốc?

Phân hoạch không thay đổi chưa có nghĩa sự kiện đầu vào không có tác dụng.

### Thêm một cạnh vẫn làm số cạnh tăng

Giả sử một thành phần đang có v đỉnh và e cạnh. Thêm một cạnh mới giữa hai đỉnh vốn cùng thành phần vẫn làm e tăng 1, nếu hợp đồng đồ thị coi đó là một bản ghi cạnh mới.

Nếu gắn cạnh đếm ở gốc:

- Khác gốc: số cạnh mới là `edges[a]+edges[b]+1`.
- Cùng gốc: tăng `edges[a]` đúng 1.

Không cộng lại số đỉnh trong nhánh cùng gốc. Metadata về **đỉnh thuộc tập** và metadata về **các cạnh đã nhận** có quy tắc khác nhau.

### Ràng buộc có thể mâu thuẫn

Nếu DSU lưu hiệu `V[v]-V[u]=w` hoặc quan hệ parity, hai đầu cùng gốc là lúc quan hệ giữa chúng đã được xác định. Cần so quan hệ suy ra với yêu cầu mới.

Một hàm thêm ràng buộc có thể trả true cho điều kiện dư nhưng tương thích, khác ý nghĩa true của hàm hợp cơ bản. Phải đọc hợp đồng của hàm trước khi dùng giá trị trả về để giảm số thành phần hoặc đếm cạnh được chọn.

### Hợp đồng đồ thị đơn và đa đồ thị khác nhau

Trong một đồ thị đơn, nếu đầu vào lặp một cạnh nhưng ý nghĩa thao tác là “bảo đảm cạnh có mặt”, lần lặp có thể không làm số cạnh khác nhau tăng. Khi đó phải phát hiện trùng cạnh nếu bài cần số cạnh.

Trong đa đồ thị, mỗi lần thêm là một cạnh riêng; hai cạnh song song được tính hai lần. Cạnh tự nối cũng có thể được phép và được tính vào số cạnh.

DSU chỉ nhìn hai đầu đã liên thông không phân biệt được “cạnh đã tồn tại” với “cạnh mới tạo thêm đường”. Nếu đầu ra cần phân biệt, phải giữ thêm dữ liệu theo cạnh hoặc theo hợp đồng cụ thể.

## 4. Bài toán mẫu: số thành phần và số cặp liên thông

Có n đỉnh đánh số từ 1 tới n, ban đầu không có cạnh. Lần lượt thêm Q cạnh vô hướng. Mỗi lần thêm là một sự kiện, có thể lặp đầu mút hoặc có `u=v`.

Sau mỗi lần thêm, in:

1. Số thành phần liên thông hiện tại.
2. Số cặp đỉnh **khác nhau, không có thứ tự** đang liên thông.

Một cặp `{u,v}` chỉ được tính một lần với u khác v. Nó được tính nếu hai đỉnh thuộc cùng thành phần, không cần có cạnh trực tiếp.

Giới hạn:

- `1<=n<=200000`.
- `0<=Q<=200000`.
- Mọi đầu mút thuộc `1..n`.
- Không xóa cạnh.
- Cạnh lặp và tự nối không tạo thêm cặp đỉnh mới nếu hai đầu đã liên thông.

### Đầu vào và đầu ra

Dòng đầu chứa n Q, tiếp theo là Q dòng u v. In Q dòng `components connectedPairs`.

```text
Input
5 6
1 2
2 3
1 3
3 3
4 5
3 4

Output
4 1
3 3
3 3
3 3
2 4
1 10
```

Sau hai cạnh đầu, tập `{1,2,3}` có ba cặp liên thông: `{1,2}`, `{1,3}`, `{2,3}`. Cạnh `(1,3)` và tự nối `(3,3)` không tạo cặp mới.

Trước cạnh cuối có hai thành phần kích thước 3 và 2. Hợp chúng tạo thêm 6 cặp chéo, đưa tổng từ 4 lên 10.

## 5. Công thức tăng số cặp khi hợp thật sự

Một thành phần có s đỉnh chứa:

\[
\binom{s}{2}=\frac{s(s-1)}2
\]

cặp đỉnh khác nhau không có thứ tự.

Nếu hai thành phần rời nhau có kích thước a và b, sau khi hợp:

\[
\binom{a+b}{2}-\binom a2-\binom b2=ab.
\]

Có một cách hiểu trực tiếp: mỗi đỉnh trong tập thứ nhất được ghép với mỗi đỉnh trong tập thứ hai. Trước khi hợp các cặp chéo này chưa liên thông, sau khi hợp tất cả đều liên thông.

Do đó cập nhật:

```text
nếu hai gốc khác nhau:
    connectedPairs += size[a] * size[b]
    hợp hai gốc và cộng kích thước
    components -= 1
nếu cùng gốc:
    không đổi connectedPairs hoặc components
```

Phép tăng phải dùng hai kích thước **trước khi** cộng chúng. Nếu sửa `size[a]` rồi mới nhân với `size[b]`, kết quả sẽ đếm thêm cả những cặp đã có hoặc không đúng tập chéo.

### Tại sao không dùng tích trong nhánh cùng gốc?

Công thức ab dựa trên hai tập rời nhau. Khi a và b là cùng một gốc, chúng không phải hai tập độc lập; tích `size[a]*size[b]` không biểu diễn số cặp mới.

Một điều kiện tiên quyết của công thức phải được kiểm tra trong mã, không chỉ có trong phần giải thích.
## 6. Cài đặt C++17 cho bài mẫu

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
    long long pairCount = 0;

public:
    explicit DSU(int n)
        : parent(n + 1), size(n + 1, 1), componentCount(n) {
        iota(parent.begin(), parent.end(), 0);
        size[0] = 0;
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

        pairCount += 1LL * size[a] * size[b];
        parent[b] = a;
        size[a] += size[b];
        --componentCount;
        return true;
    }

    int components() const {
        return componentCount;
    }

    long long connectedPairs() const {
        return pairCount;
    }

    int componentSize(int v) {
        return size[find(v)];
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    DSU dsu(n);

    for (int i = 0; i < q; ++i) {
        int u, v;
        cin >> u >> v;
        dsu.unite(u, v);
        cout << dsu.components() << ' '
             << dsu.connectedPairs() << '\n';
    }
    return 0;
}
```

### Chỉ số và kiểu số

Bài dùng đỉnh `1..n`, nên cấp n+1 ô nhưng không coi ô 0 là một phần tử. Số thành phần bắt đầu ở n.

Kích thước một tập không vượt n, nên int đủ cho size. Số cặp tối đa là:

\[
\frac{n(n-1)}2=19999900000
\]

khi n=200000, vượt số nguyên có dấu 32 bit. `pairCount` phải đủ rộng.

`1LL * size[a] * size[b]` làm phép nhân ở kiểu long long ngay từ đầu. Chỉ gán một tích int đã tràn sang long long không sửa được giá trị đã sai.

### Không đặt thao tác thay đổi dữ liệu riêng trong assert

Nếu muốn kiểm tra một phép hợp dự kiến thành công, không viết việc hợp chỉ nằm trong `assert(dsu.unite(u,v))`. Ở một cấu hình biên dịch bỏ assert, lời gọi có tác dụng phụ đó có thể không được thực hiện.

Gọi unite trước, giữ cờ nếu cần rồi mới kiểm tra cờ. Chương trình chính không cần assert vì mỗi cạnh đều có thể hợp thành công hoặc không theo dữ liệu hợp lệ của đề.

### Độ phức tạp

Khởi tạo O(n). Với hợp theo kích thước và nén đường đi, tổng Q thao tác có cận khấu hao:

\[
O(n+Q\alpha(n)).
\]

Alpha là hàm nghịch đảo Ackermann tăng rất chậm. Đây là cận trên cả dãy thao tác, không phải một khẳng định xấu nhất O(1) cho từng lần find riêng.

Bộ nhớ O(n). Chương trình không cần giữ toàn bộ cạnh, vì hai đầu ra chỉ phụ thuộc phân hoạch hiện tại và kích thước các tập.

## 7. Chứng minh các đại lượng của chương trình

Ban đầu có n tập đơn, không có cặp đỉnh khác nhau cùng tập. `componentCount=n`, `pairCount=0` đúng.

Giả sử các đại lượng đúng trước một cạnh u-v.

- Nếu hai gốc giống nhau, cạnh không đổi những thành viên nào cùng tập. Chương trình trả ngay, giữ đúng số thành phần và số cặp.
- Nếu hai gốc khác nhau, cạnh nối đúng hai thành phần rời nhau. Số thành phần giảm 1, các cặp mới chính xác là những cặp chéo giữa hai tập, có số lượng bằng tích kích thước. Mọi cặp cũ vẫn liên thông.

Việc chọn hướng gắn cây không ảnh hưởng các tập thành viên hoặc số cặp chéo. Metadata size được cộng tại gốc mới sau khi dùng hai kích thước cũ.

Do đó sau mỗi cạnh, cả phân hoạch, số thành phần và số cặp đều đúng. Nén đường đi chỉ thay liên kết nội bộ nên không sửa các đại lượng này.

## 8. Phân hoạch cuối không phụ thuộc thứ tự cạnh

Giữ nguyên n đỉnh và cùng toàn bộ các cạnh vô hướng đã xử lý, nhưng hoán vị thứ tự chúng. DSU cuối cùng vẫn biểu diễn các thành phần liên thông của cùng đồ thị.

Có thể chứng minh qua hai chiều:

1. Mỗi phép hợp chỉ nối hai tập có một cạnh thật giữa chúng. Vì vậy DSU không đưa hai đỉnh không liên thông trong đồ thị thành cùng tập.
2. Sau khi xử lý mọi cạnh, hai đầu của từng cạnh cùng tập. Tính bắc cầu của quan hệ cùng tập đưa mọi đỉnh trên một đường đi về cùng tập.

Hai điều xác định đúng phân hoạch liên thông, không nhắc tới thứ tự thêm cạnh. Cạnh lặp và tự nối không làm thay đổi lập luận về khả năng liên thông.

Những đại lượng chỉ phụ thuộc phân hoạch cuối cũng được giữ:

- Hai đỉnh bất kỳ có cùng tập hay không.
- Kích thước thành phần chứa một đỉnh.
- Số thành phần cuối cùng.
- Tổng số cặp đỉnh liên thông cuối cùng.
- Tổng, min hoặc max trọng số đỉnh trong từng tập, nếu metadata được cập nhật đúng.

Không cần hai lần chạy có cùng đại diện để so các đại lượng này.

### Hợp là idempotent về phân hoạch

Thực hiện lại một phép hợp sau khi nó đã có tác dụng không đổi phân hoạch. Gọi find nhiều lần cũng không đổi quan hệ cùng tập.

“Idempotent về phân hoạch” không có nghĩa toàn bộ mảng cha giữ nguyên từng ô: các lời gọi find có thể tiếp tục nén những đường chưa được nén trước đó.

Cũng không có nghĩa thêm lại một sự kiện cạnh không đổi mọi thống kê đồ thị. Số bản ghi cạnh trong đa đồ thị vẫn tăng nếu bài đếm các cạnh đó.

## 9. Những kết quả có thể phụ thuộc thứ tự

### Nhãn đại diện và cây cha

Xét cùng hai cạnh `(1,2)`, `(2,3)`, dùng hợp theo size và giữ gốc đầu khi hai kích thước bằng nhau.

- Xử lý `(1,2)` trước: gốc của tập đầu là 1, rồi 3 được gắn vào tập đó; gốc cuối có thể là 1.
- Xử lý `(2,3)` trước: tập `{2,3}` có gốc 2; khi xử lý `(1,2)`, cây 1 nhỏ hơn nên gắn vào gốc 2.

Cả hai lần chạy có tập `{1,2,3}`, nhưng đại diện khác nhau. Điều đó không phải lỗi.

Nếu đề yêu cầu phần tử nhỏ nhất của mỗi thành phần, lưu thêm `minimum[root]` và cập nhật bằng min khi hợp. Không đọc find như một đáp án nhỏ nhất chỉ vì một vài ví dụ tình cờ chọn gốc nhỏ.

Ép gốc mới luôn là mã nhỏ nhất có thể bỏ mất quy tắc cân bằng theo size hoặc rank. Nếu cần giữ cách chọn hướng cân bằng đã phân tích, tách nhãn ngữ nghĩa khỏi gốc nội bộ bằng metadata.

### Cạnh nào hợp thành công

Ba cạnh có mã riêng:

```text
A = (1,2)
B = (2,3)
C = (1,3)
```

Xử lý A,B,C: A và B hợp thành công, C là cạnh cùng thành phần. Xử lý C,B,A: C và B hợp thành công, A cùng thành phần.

Không có một nhãn cố định “cạnh A luôn dư” hoặc “cạnh C luôn tạo chu trình” khi chưa nói các cạnh nào đã được xử lý trước nó.

Các cạnh hợp thành công tạo một rừng: mỗi cạnh nối hai cây riêng nên không tạo vòng trong tập cạnh được chọn. Sau khi xử lý hết, rừng đó nối đủ mỗi thành phần của đồ thị đầu vào.

Nếu số thành phần cuối là c, tổng số lần hợp thành công luôn bằng n-c, dù **danh sách cạnh** thành công có thể khác. Với Q bản ghi cạnh, số lần hợp không thành công bằng `Q-n+c`.

Công thức này tính các sự kiện cạnh theo hợp đồng bài mẫu, gồm cạnh lặp và tự nối. Nếu một bài bỏ qua bản ghi trùng theo đồ thị đơn, phải dùng đúng số sự kiện được giữ trong mô hình tương ứng.

### Đáp án sau từng tiền tố

Lấy n=3 và ba bản ghi cạnh `(1,2)`, `(1,2)`, `(2,3)`.

| Thứ tự | Số cặp sau từng cạnh | Số thành phần sau từng cạnh |
|---|---|---|
| `(1,2),(2,3),(1,2)` | `1,3,3` | `2,1,1` |
| `(1,2),(1,2),(2,3)` | `1,1,3` | `2,2,1` |

Kết quả cuối giống nhau. Kết quả tại bước thứ hai khác vì hai đồ thị tiền tố khác nhau.

Vì vậy không được sắp lại luồng thêm cạnh trước khi trả truy vấn trực tuyến theo thời gian, trừ khi có một thuật toán xử lý ngoại tuyến đã giữ đúng ý nghĩa từng mốc.

## 10. Metadata tổng hợp có phụ thuộc thứ tự không?

Nếu mỗi đỉnh có trọng số cố định, tổng trọng số thành phần chỉ cần cộng hai tổng của hai tập rời nhau. Min và max cũng ghép trực tiếp theo hai tập. Những kết quả này phụ thuộc tập thành viên cuối, không phụ thuộc cây hợp.

Nhưng không phải mọi phép gộp dữ liệu đều có tính chất đó.

### Trung bình không thể gộp bằng trung bình hai trung bình một cách tùy ý

Ba giá trị đỉnh 0, 0, 12 có trung bình thật là 4. Nếu lưu “trung bình thành phần” rồi gộp bằng `(averageA+averageB)/2`:

- Gộp hai số 0 trước, rồi gộp với 12: nhận 6.
- Gộp 0 với 12 trước, rồi gộp với 0 còn lại: nhận 3.

Cả hai đều sai vì đã coi hai thành phần khác kích thước là hai quan sát có cùng trọng số.

Cách giữ đúng là lưu tổng và số lượng, sau đó chia theo yêu cầu đầu ra. Nếu phải dùng số thực, còn phải xét sai số và quy tắc làm tròn của đề.

### Dữ liệu có ý nghĩa lịch sử thật sự có thể đổi

Một chuỗi ghi thứ tự các lần hợp, cạnh đầu tiên nối hai nhóm hoặc “lần đầu hai đỉnh trở nên liên thông” là thông tin về luồng thao tác. Nó được phép phụ thuộc thứ tự và không phải chỉ là thuộc tính của phân hoạch cuối.

Trước khi kiểm tra hoán vị đầu vào, cần xác định đầu ra đang đo thuộc tính tập cuối hay lịch sử xây dựng. Không đặt một yêu cầu bất biến sai lên một bài vốn hỏi theo thời gian.
## 11. Cạnh dư và chu trình: nói rõ đồ thị đang xét

Nếu thêm cạnh u-v khi hai đầu vốn liên thông, đã có một đường giữa u và v trong các cạnh trước. Cạnh mới khép một vòng theo mô hình đồ thị tương ứng.

Trong một đồ thị vô hướng đơn, cạnh mới có hai đầu khác nhau và chưa tồn tại tạo một chu trình thông thường. Với đa đồ thị cho phép cạnh song song, cạnh thứ hai giữa hai đỉnh tạo một vòng hai cạnh; tự nối được xem là vòng một cạnh.

Nếu một giao thức đồ thị đơn coi lệnh thêm lại cùng cạnh là không có tác dụng, không được dùng lần lặp đó để kết luận đồ thị đơn vừa có thêm chu trình. Phải phân biệt một bản ghi cạnh mới với việc nhắc lại trạng thái cạnh đã có.

### Cạnh bị DSU bỏ qua không phải cạnh không thuộc chu trình nào

DSU chọn một rừng trong quá trình xử lý. Những cạnh không hợp thành công nằm ngoài rừng đó. Nhưng một cạnh đã hợp thành công cũng có thể nằm trên một chu trình của **đồ thị đầy đủ về sau**.

Trong tam giác 1-2-3-1, cả ba cạnh đều thuộc một chu trình của đồ thị cuối. DSU vẫn hợp thành công hai cạnh đầu và chỉ từ chối hợp ở cạnh thứ ba.

Do đó `unite` trả false không phải cách đánh nhãn chính xác mọi cạnh “thuộc chu trình” hoặc “không phải cầu” của toàn đồ thị. Nó chỉ nói hai đầu đã nối với nhau tại thời điểm xử lý cạnh đó.

Cây cha DSU cũng không phải rừng gồm các cạnh được chấp nhận theo nghĩa cạnh thật: hợp gốc và nén tạo liên kết đại diện. Nếu cần danh sách cạnh rừng, lưu riêng các bản ghi cạnh có unite trả true.

## 12. Khi trọng số hoặc ngưỡng buộc một thứ tự xử lý

DSU chỉ thực hiện hợp tập. Thuật toán dùng DSU có thể cần một thứ tự bắt buộc để đạt mục tiêu khác liên thông cuối.

### Cây khung nhỏ nhất không lấy cạnh theo thứ tự tùy ý

Ba đỉnh có các cạnh:

```text
(1,2), trọng số 10
(2,3), trọng số 1
(1,3), trọng số 1
```

Nếu thêm theo thứ tự trên và chọn mọi cạnh hợp thành công, tổng cạnh được chọn là 11. Chọn hai cạnh trọng số 1 nối đủ ba đỉnh với tổng 2.

Hai cách xử lý cho cùng một thành phần cuối, nhưng không cùng chi phí rừng. Kruskal cần xét cạnh theo trọng số tăng để có bảo đảm cây khung nhỏ nhất. DSU kiểm tra cạnh có nối hai thành phần tại bước đó; chính lập luận của Kruskal mới bảo đảm tối ưu trọng số.

Trong một nhóm cạnh bằng trọng số, nhiều thứ tự có thể chọn các cạnh khác nhau mà vẫn tạo cây khung tối ưu có cùng tổng. Nếu đề cần một danh sách xác định theo ưu tiên mã cạnh, phải đưa quy tắc đó vào cách phá hòa và kiểm tra hợp đồng đầu ra.

Cũng không dùng việc một cạnh bị bỏ khi xử lý tuần tự trong nhóm bằng trọng số để kết luận cạnh đó không nằm trong bất kỳ cây khung nhỏ nhất nào. Tam giác có cả ba trọng số bằng 1: cạnh xử lý cuối bị bỏ trong một lần chạy, nhưng nó có thể thuộc một cây khung tối ưu khác.

### Truy vấn ngưỡng phải được đặt đúng phía của nhóm bằng nhau

Giả sử hỏi u và v có liên thông nếu chỉ dùng cạnh trọng số không vượt T. Khi xử lý ngoại tuyến theo ngưỡng tăng, trước khi trả truy vấn T phải thêm **mọi** cạnh có trọng số `<=T`.

Nếu chỉ thêm một phần nhóm trọng số T rồi trả lời, kết quả có thể phụ thuộc thứ tự các cạnh bằng nhau.

Ví dụ hai cạnh `(1,2)` và `(2,3)` cùng trọng số 5. Với ngưỡng 5, đỉnh 1 và 3 phải liên thông. Trả lời sau khi mới thêm cạnh thứ nhất là quan sát một đồ thị chưa đúng ngưỡng.

Nếu đề dùng cạnh có trọng số **nhỏ hơn** T, các cạnh bằng T lại phải được xử lý sau truy vấn đó. Đổi dấu `<=` thành `<` thay đổi lịch xử lý, không phải chỉ một chi tiết trình bày.

Tính không phụ thuộc thứ tự **bên trong một tập cạnh đã hoàn thành** không cho phép trả lời ở giữa khi tập cạnh theo hợp đồng chưa được thêm đủ.

## 13. Chính sách từ chối ràng buộc có thể làm thứ tự đổi kết quả

Tính bất biến về phân hoạch cuối đã chứng minh cho DSU nhận toàn bộ các phép hợp thuần túy. Nếu một thuật toán chỉ nhận ràng buộc tương thích và từ chối phần còn lại, tập dữ liệu được nhận có thể thay đổi theo thứ tự.

Ví dụ hai đề xuất:

\[
V[2]-V[1]=1,
\qquad V[2]-V[1]=2.
\]

Nếu hệ ban đầu chưa liên kết hai đỉnh, đề xuất đầu được chấp nhận và đề xuất thứ hai bị từ chối. Đảo thứ tự làm hiệu được giữ đổi từ 1 sang 2.

Không có mâu thuẫn với tính bất biến của phép hợp: trong hai lần chạy, **tập ràng buộc được giữ không giống nhau**. Cấu trúc có thêm một chính sách ưu tiên theo lịch sử.

Tương tự với một thuật toán chọn cạnh nếu còn vừa ngân sách, giữ các yêu cầu theo ưu tiên hoặc đánh dấu cạnh đầu tiên nối các nhóm. Phải phân tích hợp đồng chấp nhận, không chỉ nhìn mọi bước đều có gọi DSU.

### Nếu mục tiêu chỉ là kiểm tra cả hệ có nhất quán không

Sự tồn tại một phép gán thỏa toàn bộ cùng một tập đẳng thức là tính chất của tập đó, không phụ thuộc thứ tự kiểm tra. Một thuật toán phát hiện được mâu thuẫn cuối cùng phải kết luận như nhau, dù ràng buộc nào làm nó báo mâu thuẫn trước có thể khác.

Nếu chỉ giữ hệ con đã chấp nhận rồi hỏi quan hệ của hệ con ấy, đầu ra không còn là kiểm tra toàn bộ tập ban đầu. Tách hai bài này trước khi tạo phép thử hoán vị.

## 14. Bộ ca nhỏ cho nhánh cùng thành phần

Mỗi hàng là một trường hợp độc lập của bài mẫu số thành phần và số cặp. Các cặp đầu ra được ghi sau từng cạnh.

| n | Các cạnh theo thứ tự | Đầu ra `(components,pairs)` | Mục đích |
|---:|---|---|---|
| 1 | `(1,1),(1,1)` | `(1,0),(1,0)` | Tự hợp không tăng size hoặc cặp |
| 2 | `(1,2),(1,2),(2,1)` | `(1,1),(1,1),(1,1)` | Cạnh lặp và đảo đầu mút |
| 3 | `(1,2),(2,3),(1,3)` | `(2,1),(1,3),(1,3)` | Cùng tập qua đường, không chỉ cạnh trực tiếp |
| 4 | `(1,2),(3,4),(2,4)` | `(3,1),(2,2),(1,6)` | Hợp qua đỉnh không gốc, tăng 2*2 cặp |
| 4 | `(1,1),(2,2)` | `(4,0),(4,0)` | Nhiều tập đơn vẫn nguyên |
| 5 | `(1,2),(2,3),(1,3),(3,3),(4,5),(3,4)` | `(4,1),(3,3),(3,3),(3,3),(2,4),(1,10)` | Ví dụ đầy đủ |

Nếu Q=0, chương trình mẫu không in dòng nào. Trạng thái nội bộ vẫn là n thành phần, mỗi thành phần size 1, số cặp 0. Không tự in trạng thái ban đầu khi đề chỉ yêu cầu sau mỗi cạnh.

### Ca kiểm tra size qua nhiều thành viên

Hợp `(1,2)`, `(3,4)`, `(1,3)`, rồi hợp lại `(2,4)` nhiều lần. Mọi `componentSize(v)` với v từ 1 tới 4 phải bằng 4; số thành phần là 1 và số cặp là 6.

Các ô size trực tiếp của những đỉnh không gốc không bắt buộc bằng 4. Kiểm tra thông qua hàm truy vấn công khai hoặc đọc metadata đúng tại gốc.

### Ca kiểu số

Hợp đủ để nối cả 200000 đỉnh thành một thành phần. Số cặp cuối phải là 19999900000, không bị tràn hoặc trở thành số âm.

Có thể dùng một chuỗi cạnh `(1,2),(2,3),...,(n-1,n)` để biết trước phân hoạch cuối. Với union by size, chuỗi cạnh đó không nhất thiết tạo cây cha sâu; mục đích của ca này là kiểm tra kết quả kích thước và số cặp lớn.

## 15. So thứ tự bằng những đại lượng nào?

Dùng một tập cạnh cố định, tạo vài thứ tự khác nhau: thứ tự gốc, đảo ngược, hoán vị có seed và đảo chiều một số đầu mút của cạnh vô hướng.

Chạy một DSU mới cho mỗi lần. Sau khi xử lý **hết cùng tập cạnh**, so:

- Số thành phần cuối.
- Số cặp cuối.
- Kích thước thành phần chứa từng đỉnh.
- Quan hệ cùng tập của mọi cặp trên đồ thị nhỏ.

Không bắt buộc `find_A(v)==find_B(v)` dưới dạng số nguyên. Một lần có thể trả 1, lần khác trả 2 cho cùng tập thành viên.

### Chuẩn hóa nhãn để so toàn bộ phân hoạch

Có thể gán cho mỗi thành phần nhãn chuẩn là mã đỉnh nhỏ nhất trong nó:

1. Duyệt mọi đỉnh v và tìm gốc hiện tại r.
2. Giữ `minimum[r]` là đỉnh nhỏ nhất có gốc r.
3. Gán `canonical[v]=minimum[find(v)]`.

Hai lần chạy phải có cùng vector canonical nếu chúng biểu diễn cùng phân hoạch cuối. Đây là chuẩn hóa kết quả kiểm tra, không buộc DSU phải đổi chiến lược chọn gốc trong thuật toán chính.

So mọi cặp có chi phí O(n²), chỉ thích hợp cho dữ liệu nhỏ. Chuẩn hóa cho phép so phân hoạch trên dữ liệu lớn hơn bằng số lượt tìm gốc tuyến tính theo n, ngoài chi phí DSU.

### Không so nhầm các tiền tố khác tập cạnh

Sau t bước của hai hoán vị, hai bên có thể đã nhận những cạnh khác nhau. Không có yêu cầu kết quả tại t phải giống.

Nếu muốn kiểm tra tính bất biến tại một mốc, phải đảm bảo hai bên đã xử lý cùng một đa tập hoặc cùng tập cạnh có ý nghĩa theo hợp đồng. Trong bài ngưỡng, mốc tự nhiên là sau khi hoàn thành toàn bộ nhóm cạnh có trọng số không vượt ngưỡng.

## 16. Bộ đối chiếu độc lập bằng BFS trên đồ thị nhỏ

Với n nhỏ, chẳng hạn n<=20, giữ ma trận hoặc danh sách cạnh rồi tìm thành phần bằng BFS sau mỗi cạnh.

Đối với hai đầu ra bài mẫu, ma trận đánh dấu có cạnh là đủ vì cạnh song song và tự nối không thay đổi liên thông. Nếu kiểm tra thêm số cạnh hoặc số vòng của đa đồ thị, ma trận boolean không còn giữ đủ các bản sao cạnh.

Sau mỗi bước:

1. Thêm cạnh vô hướng vào dữ liệu đối chiếu.
2. BFS toàn bộ đỉnh để gán nhãn thành phần.
3. Đếm kích thước từng nhãn.
4. Tính số thành phần và tổng `s*(s-1)/2` trên các nhãn.
5. So với DSU.

Có thể kiểm tra thêm mọi cặp u,v bằng nhãn BFS và mọi size qua đỉnh. Đối chiếu này không dùng cây cha, nên tránh sao chép cùng một lỗi unite sang hai phía.

### Dữ liệu nên chủ động tạo

- Đỉnh được hợp với chính nó.
- Cùng một cạnh được thêm nhiều lần.
- Cạnh đảo đầu mút.
- Tam giác và các đường đi rồi đóng vòng.
- Hai nhóm lớn được nối sau nhiều cạnh nội bộ dư.
- Đỉnh cô lập không bao giờ xuất hiện trong cạnh.
- Cạnh giữa các đỉnh thường, không chỉ gốc hiện tại.

Sinh chỉ cạnh của một cây không đủ kiểm tra nhánh cùng thành phần, vì mỗi cạnh cây mới trong một lượt không trùng thường vẫn nối hai thành phần riêng.

### Kiểm tra gọi find xen kẽ

Chèn thêm những lượt gọi find hoặc same giữa các phép hợp, rồi so kết quả ngữ nghĩa với lần chạy không có các lượt đó. Cùng tập, size, số thành phần và số cặp tại các mốc phải giữ nguyên.

Mảng cha có thể khác vì các đường được nén ở thời điểm khác nhau. Không lấy việc mảng cha thay đổi sau một truy vấn làm bằng chứng truy vấn đã làm sai tập.

Các ca và phương pháp trên được trình bày để tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hoặc nhận một verdict AC từ hệ thống chấm.

## 17. Các bất biến để tìm lỗi sớm

### Số lần hợp thành công

Nếu đã có k lời gọi unite trả true:

\[
components=n-k.
\]

K nằm trong `0..n-1`. Khi chỉ thêm cạnh, components không tăng.

Đừng đếm mỗi true của một hàm “chấp nhận ràng buộc” như một phép hợp thành công nếu hàm đó dùng hợp đồng khác. Chỉ tính cờ true của thao tác nối hai tập riêng theo thiết kế bài mẫu.

### Tổng size tại các gốc

Lấy mỗi gốc hiện tại r đúng một lần:

\[
\sum_{r\text{ là gốc}}size[r]=n.
\]

Đếm số gốc phải bằng components. Một nhánh hợp cùng gốc mà vẫn cộng size sẽ làm tổng này sai ngay, trước khi giá trị lớn tới mức tràn.

Không cộng size của mọi đỉnh vì các ô không gốc có thể giữ dữ liệu cũ.

### Công thức số cặp theo phân hoạch

Từ kích thước các gốc:

\[
connectedPairs=\sum_{r\text{ là gốc}}\frac{size[r](size[r]-1)}2.
\]

Khi tự viết phép kiểm tra, dùng phép nhân 64 bit trước khi chia. Cận chung là:

\[
0\le connectedPairs\le\frac{n(n-1)}2.
\]

Số cặp không giảm khi chỉ hợp, nhưng một kết quả sai cũng có thể không giảm. Cần kết hợp công thức toàn phân hoạch và bản BFS.

### Một phép hợp cùng gốc giữ ngữ nghĩa

Ghi phân hoạch và metadata cần thiết trước khi gọi unite(u,v) với hai đầu đã cùng tập. Kết quả phải trả false, và các đại lượng đó không đổi.

Không yêu cầu mọi byte trạng thái đều giống trước: find có thể nén parent trên đường tới gốc. Bất biến kiểm tra nên mô tả thông tin thuật toán hứa giữ, không cấm một thay đổi nội bộ hợp lệ.

## 18. Lỗi phụ thuộc thứ tự thường bắt nguồn từ đâu?

| Biểu hiện | Nơi cần kiểm tra |
|---|---|
| Hợp lặp làm size tăng | Thiếu nhánh hai gốc bằng nhau |
| Số thành phần giảm theo số cạnh | Đếm cạnh thay cho số lần hợp thành công |
| Chỉ sai khi đảo đối số | Đang đọc metadata ở u,v thay vì gốc hoặc swap không đồng bộ |
| Gốc khác nhau bị coi là sai sau hoán vị | Bộ kiểm tra đang so nhãn nội bộ thay vì phân hoạch |
| Tổng trọng số cuối đổi khi đảo thứ tự | Công thức gộp, cập nhật cùng gốc, tràn số hoặc metadata bị đọc sai |
| Câu trả lời tiền tố đổi sau sắp cạnh | Đã thay đồ thị tại từng thời điểm |
| Truy vấn ngưỡng sai khi có trọng số bằng nhau | Trả lời trước khi xử lý đủ nhóm theo dấu < hoặc <= |
| Mỗi cạnh bỏ qua bị gán là không thể thuộc nghiệm tối ưu | Đã nhầm quyết định của một lần chạy với tính chất của toàn đồ thị |
| Hệ ràng buộc được nhận đổi theo thứ tự | Kiểm tra chính sách chấp nhận và tập dữ liệu được giữ có đổi không |

Nếu thử các hoán vị mà số cặp cuối khác nhau trên bài mẫu, đó là lỗi cần điều tra: bài không có chính sách loại cạnh làm thay đổi liên thông, và đầu ra cuối chỉ phụ thuộc phân hoạch.

Ngược lại, thấy danh sách cạnh rừng khác nhau là điều có thể đúng. Bộ kiểm tra quá chặt có thể báo lỗi cho một kết quả hợp lệ; bộ kiểm tra quá yếu chỉ xem số thành phần có thể bỏ sót việc thành viên bị chia sai.

Một quy trình sửa lỗi phù hợp là tìm thao tác đầu tiên làm một bất biến sai, giữ ca nhỏ rồi đối chiếu hai gốc, kích thước trước hợp và nhánh cập nhật. Không đổi tiêu chí chọn gốc chỉ để mảng cha trùng một ví dụ mong đợi.

## 19. Quy trình kiểm tra trước khi dùng DSU trong một thuật toán lớn

1. Chốt ý nghĩa mỗi phần tử và mọi thao tác đầu vào.
2. Xác định cùng tập bằng find, không bằng cha trực tiếp hoặc việc cạnh đã xuất hiện.
3. Đặt nhánh cùng gốc trước các cập nhật yêu cầu hai tập rời nhau.
4. Tách metadata theo thành viên với metadata theo sự kiện cạnh hoặc ràng buộc.
5. Định nghĩa rõ cờ hàm trả: hợp mới, chấp nhận điều kiện hay một ý nghĩa khác.
6. Đánh giá đại lượng nào chỉ phụ thuộc phân hoạch cuối, đại lượng nào hỏi lịch sử hoặc trọng số.
7. Nếu xử lý ngoại tuyến, xác định chính xác tập cạnh có mặt ở mỗi lần trả truy vấn, gồm cả quy tắc bằng ngưỡng.
8. So một dãy thao tác nhỏ với BFS hoặc nhãn tập, rồi thử cạnh lặp, tự nối và hoán vị toàn bộ.
9. Kiểm tra kiểu số cho tích kích thước, tổng trọng số và số cặp.

DSU là một cấu trúc cục bộ trong lời giải. Bảo đảm hợp nhanh và đúng tập không tự chứng minh thứ tự chọn cạnh tối ưu, chính sách từ chối hợp lý hoặc truy vấn theo thời gian đã được đặt đúng mốc.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Chưa từng thêm cạnh trực tiếp u-v thì unite(u,v) có chắc trả true không?

**Gợi ý giải:** Không. u và v có thể đã nối qua một đường các cạnh trước. Kết quả phụ thuộc hai gốc hiện tại, không chỉ lịch sử riêng của cặp đầu mút.

### Câu 2: Vì sao hợp cùng gốc không được cộng hai size?

**Gợi ý giải:** Đó là cùng một tập, không phải hai tập rời nhau. Cộng size sẽ đếm các phần tử cũ hai lần dù phân hoạch không đổi.

### Câu 3: Thêm cạnh trong cùng thành phần có luôn không làm gì không?

**Gợi ý giải:** Nó không đổi phân hoạch, nhưng có thể tăng số cạnh của đa đồ thị hoặc cần kiểm tra một quan hệ mới. Phải cập nhật theo ý nghĩa từng metadata và hợp đồng đầu vào.

### Câu 4: Cùng tập cạnh, hai lần chạy trả gốc khác nhau có chứng minh DSU sai không?

**Gợi ý giải:** Không. Gốc là nhãn nội bộ phụ thuộc hướng hợp và phá hòa. So quan hệ cùng tập hoặc nhãn chuẩn từ thành viên; không so nguyên số gốc giữa hai lần chạy.

### Câu 5: Có c thành phần cuối thì số lần hợp thành công bằng bao nhiêu?

**Gợi ý giải:** Bằng n-c khi bắt đầu từ n tập đơn. Mỗi lần thành công giảm đúng một tập; hợp cùng gốc không giảm. Danh sách cạnh thành công có thể khác theo thứ tự.

### Câu 6: Khi hai nhóm có kích thước a,b được nối, số cặp liên thông mới là gì?

**Gợi ý giải:** Là a*b, gồm mọi cặp chéo giữa hai tập rời nhau. Dùng kích thước trước hợp và phép nhân đủ rộng; nhánh cùng gốc không áp dụng công thức này.

### Câu 7: Vì sao kết quả cuối không phụ thuộc thứ tự không cho phép sắp lại các truy vấn trực tuyến?

**Gợi ý giải:** Các tiền tố sau khi đổi thứ tự có thể chứa cạnh khác nhau. Truy vấn tại một thời điểm hỏi đồ thị tiền tố cụ thể, không chỉ đồ thị cuối.

### Câu 8: Truy vấn chỉ dùng cạnh trọng số <=T phải trả ở đâu trong nhóm cạnh bằng T?

**Gợi ý giải:** Sau khi mọi cạnh bằng T và mọi cạnh nhỏ hơn đã được thêm. Trả giữa nhóm có thể phụ thuộc thứ tự nội bộ và không biểu diễn đúng ngưỡng.

### Câu 9: Một cạnh bị DSU bỏ qua có chắc không thuộc cây khung nhỏ nhất nào không?

**Gợi ý giải:** Không. Nó chỉ nối hai đầu đã liên thông trong lần chạy đó. Với các cạnh bằng trọng số, một cây khung tối ưu khác có thể dùng chính cạnh ấy và bỏ một cạnh khác.

### Câu 10: Khi kiểm tra hợp cùng gốc, có nên bắt toàn bộ mảng parent giữ nguyên không?

**Gợi ý giải:** Không. Find có thể nén đường đi hợp lệ. Cần kiểm tra phân hoạch, kích thước, số thành phần và các metadata theo hợp đồng không đổi, thay vì cấm mọi thay đổi biểu diễn nội bộ.