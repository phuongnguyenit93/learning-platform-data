# Cập nhật điểm, truy vấn đoạn và tìm vị trí thỏa điều kiện

Segment tree không chỉ tính một tổng hoặc một cực trị trên đoạn. Khi mỗi nút lưu đủ thông tin để biết một đoạn có thể chứa đáp án hay không, ta còn có thể **đi xuống cây để tìm vị trí** mà không thử từng phần tử.

Ba nhóm thao tác sẽ được triển khai trong bài:

- Gán lại giá trị ở một vị trí.
- Hỏi tổng hoặc cực đại của một đoạn.
- Tìm vị trí đầu tiên trong đoạn có giá trị không nhỏ hơn một ngưỡng.

Một cây có thể hỗ trợ cả ba nếu mỗi nút lưu tổng và cực đại của đoạn nó quản lý. Tuy nhiên, phép tìm kiếm phải dùng đúng thông tin của nút: tổng lớn không chứng minh có một phần tử lớn, còn cực đại không cho biết tổng tiền tố đã đạt ngưỡng chưa.

Bài học xây dựng C++17 theo đoạn nửa mở, chứng minh các phép cập nhật, truy vấn và tìm vị trí, rồi đối chiếu với tìm phần tử theo tổng tích lũy để làm rõ những giả thiết không được bỏ qua.

## 1. Từ yêu cầu của đề tới dữ liệu cần lưu

Một mảng động có thể được hỏi nhiều loại thông tin:

| Yêu cầu | Thông tin giúp trả lời |
|---|---|
| Tổng trên đoạn | Tổng của các phần con |
| Cực đại trên đoạn | Cực đại của các phần con |
| Có phần tử nào >= x không? | Cực đại của đoạn có >= x không? |
| Phần tử đầu tiên >= x | Cực đại để loại đoạn, thứ tự trái trước phải để chọn vị trí đầu |
| Tiền tố đầu tiên có tổng >= T | Tổng phần con, cùng điều kiện bảo đảm cách bỏ qua phần con là an toàn |

Hai câu cuối đều hỏi vị trí nhưng không phải cùng một phép tìm kiếm. Trước khi viết hàm đi xuống cây, phải phát biểu được:

> Khi thông tin nào của một nút cho biết chắc chắn toàn đoạn đó không chứa đáp án?

Với điều kiện `a[p]>=x`, nếu cực đại của nút nhỏ hơn x thì có thể loại cả đoạn. Điều này đúng ngay cả khi mảng chứa số âm và không được sắp xếp.

Nếu thông tin trong nút không đủ phân biệt “có thể có đáp án” với “chắc chắn không có”, việc đi một nhánh hoặc bỏ cả nút có thể làm mất vị trí cần tìm.

## 2. Quy ước chỉ số trong cây

Mã nội bộ dùng chỉ số mảng `0..n-1` và đoạn nửa mở:

\[
[left,right).
\]

Độ dài đoạn là `right-left`. Hai đoạn con khi chưa phải lá:

\[
[left,mid),\qquad [mid,right),
\]

với `mid=left+(right-left)/2`.

Một lá có `right-left=1`, đại diện phần tử `a[left]`. Không xây nút cho đoạn rỗng trong cách cài của bài.

### Quan hệ với đầu vào đánh số từ 1

Đề mẫu cho đoạn đóng `[l,r]` theo chỉ số `1..n`. Chuyển vào cây bằng:

\[
[l-1,r).
\]

Chỉ giảm đầu trái một đơn vị; đầu phải giữ nguyên vì nó trở thành biên không thuộc đoạn.

Ví dụ `[2,4]` của đề gồm ba phần tử có chỉ số nội bộ `1,2,3`, tương ứng `[1,4)`.

Khi cây trả chỉ số p, in p+1 để trở về chỉ số đề. Giá trị báo không có đáp án là -1 và phải giữ nguyên, không cộng 1 thành 0.

### Hai đoạn không giao nhau

Đoạn nút `[left,right)` và đoạn hỏi `[queryLeft,queryRight)` không giao nếu:

\[
right\le queryLeft
\quad\text{hoặc}\quad
queryRight\le left.
\]

Dấu bằng là cần thiết: hai đoạn chỉ chạm biên không có phần tử chung trong quy ước nửa mở.

## 3. Mỗi nút lưu tổng và cực đại

Với đoạn của nút, lưu:

\[
node.sum=\sum a_i,
\qquad node.maximum=\max a_i.
\]

Nếu hai con lưu thông tin L và R, phép kết hợp là:

\[
merge(L,R)=
(L.sum+R.sum,\ \max(L.maximum,R.maximum)).
\]

Một lá có giá trị v lưu `(v,v)`.

Không cộng hai cực đại hoặc lấy cực đại hai tổng. Mỗi trường có một phép ghép riêng và một ý nghĩa riêng.

### Giá trị của một phần truy vấn rỗng

Đối với tổng, phần rỗng đóng góp 0. Đối với cực đại, phần rỗng cần một giá trị không lớn hơn bất kỳ giá trị thật nào.

Mã dùng:

```cpp
Node{0, numeric_limits<long long>::lowest()}
```

làm phần tử trung hòa cho truy vấn không giao nhau. Ghép nó với một nút hợp lệ trả lại đúng nút đó.

Sentinel cực đại chỉ tham gia phép max, không đem cộng vào tổng. Dùng 0 làm cực đại của phần rỗng sẽ sai khi đoạn cần hỏi toàn số âm.

Theo giới hạn bài, các giá trị thật nằm trong `[-10^9,10^9]`, nên giá trị thấp nhất của long long nằm ngoài miền dữ liệu. Hàm truy vấn công khai chỉ được gọi với một đoạn không rỗng hợp lệ; sentinel là công cụ ghép nội bộ, không phải đáp án của một đoạn rỗng theo đề.

## 4. Xây cây và cập nhật một điểm

### Xây cây

Bắt đầu từ nút quản lý `[0,n)`:

1. Nếu là lá, ghi giá trị phần tử tương ứng.
2. Nếu không, xây hai con.
3. Ghép hai con để có thông tin nút cha.

Cây có n lá và n-1 nút trong vì mỗi nút trong có đúng hai con không rỗng. Tổng số nút thật là `2n-1`, nên dựng tốn O(n).

Mảng lưu kiểu đệ quy thường cấp khoảng `4n` ô để sử dụng chỉ số con `2*node`, `2*node+1` thuận tiện, kể cả khi n không phải lũy thừa của 2. Các ô cấp dư không mang ý nghĩa một phần tử mảng mới.

### Gán a[p] bằng x

Chỉ một lá thay đổi. Đi theo vị trí p:

- Nếu p<mid, cập nhật con trái.
- Nếu không, cập nhật con phải.
- Tại lá, gán cả sum lẫn maximum bằng x.
- Khi quay lên, ghép lại mỗi nút trên đường vừa đi.

Các nút không có đoạn chứa p không bị ảnh hưởng. Có O(log(n+1)) nút trên một đường gốc–lá, nên cập nhật điểm tốn logarit.

### Gán lại và cộng thêm khác nhau

Nếu thao tác đề là gán, tại lá đặt giá trị mới bằng x. Không dùng `+=x` như thể x là lượng tăng.

Nếu thao tác đề là cộng d tại điểm, có thể sửa lá bằng cộng d hoặc chuyển thành gán giá trị hiện tại cộng d. Giao diện cần nói rõ nó nhận giá trị mới hay lượng thay đổi.

Đối với cực đại, không cập nhật cha bằng `max(giá_trị_cũ,x)` sau mọi phép gán. Khi phần tử từng lớn nhất bị giảm, cực đại của đoạn có thể giảm theo và cần tính lại từ hai con.

Ví dụ `[9,2]`, gán phần tử đầu thành -1: cực đại mới là 2, không được giữ 9 vì một phép max với dữ liệu cũ không biết phần tử 9 đã biến mất.

## 5. Truy vấn một đoạn bằng các phần phủ

Để hỏi `[queryLeft,queryRight)` tại một nút `[left,right)`:

1. Không giao: trả phần tử trung hòa.
2. Đoạn nút nằm trọn trong đoạn hỏi: trả dữ liệu đã lưu, không đi sâu.
3. Còn lại: hỏi hai con và ghép kết quả.

Mã giả:

```text
query(node,left,right,ql,qr):
    nếu không giao: trả identity
    nếu ql <= left và right <= qr: trả tree[node]
    mid = điểm giữa
    trả merge(query(con trái), query(con phải))
```

Mỗi phần tử của đoạn hỏi thuộc đúng một phần được ghép. Các đoạn ngoài câu hỏi chỉ đóng góp identity, nên không lẫn giá trị ngoài phạm vi.

### Vì sao không thành O(n)?

Một đoạn liên tiếp có thể được phân rã thành O(log n) đoạn chuẩn của cây. Ở mỗi độ sâu, chỉ những nhánh chạm hai biên truy vấn cần tiếp tục tách; các đoạn nằm trọn bên trong được lấy bằng một ô đã lưu.

Vì phép merge hằng số, truy vấn tổng và cực đại đều tốn O(log(n+1)). Nếu một truy vấn được cài bằng cách đi tới từng lá trong đoạn, nó đã bỏ lợi thế của các nút nằm trọn và có thể tốn tuyến tính theo độ dài đoạn.

Một lần query có thể trả cả sum và maximum. Không cần hai cây riêng hoặc hai lần duyệt chỉ để lấy hai thông tin đã lưu đồng thời.

## 6. Tìm vị trí đầu tiên có a[p] >= x

Cho một đoạn hỏi không rỗng `[ql,qr)`. Cần chỉ số nhỏ nhất p trong đoạn sao cho `a[p]>=x`.

Tại một nút:

- Nếu đoạn nút không giao đoạn hỏi, loại nó.
- Nếu `tree[node].maximum<x`, không phần tử nào trong đoạn nút đạt ngưỡng, loại nó.
- Nếu tới lá còn hợp lệ, trả chỉ số lá.
- Nếu chưa là lá, tìm con trái trước; chỉ khi con trái không có đáp án mới tìm con phải.

Mã giả:

```text
firstAtLeast(node,left,right,ql,qr,x):
    nếu không giao hoặc maximum < x: trả -1
    nếu là lá: trả left

    thử con trái
    nếu có đáp án: trả ngay
    ngược lại thử con phải
```

Không cần mảng đã sắp xếp. Điều kiện `a[p]>=x` có thể đúng, sai, đúng trở lại theo các vị trí. Cây không tìm kiếm nhị phân trên chính dãy giá trị; nó dùng cực đại của một khối để kiểm tra **sự tồn tại** trong khối.

### Vì sao trả đúng vị trí đầu tiên?

Mỗi nút bị bỏ chắc chắn không có chỉ số hợp lệ: hoặc ngoài đoạn hỏi, hoặc mọi giá trị đều nhỏ hơn x. Khi tìm thấy một lá ở con trái, mọi chỉ số con phải đều lớn hơn lá đó, nên không cần xét chúng.

Nếu con trái không có đáp án, mọi đáp án còn lại trong đoạn nút phải ở con phải. Quy nạp theo cây cho kết quả là chỉ số hợp lệ nhỏ nhất, hoặc -1 nếu không có.

### Dấu so sánh và phần tử bằng ngưỡng

Đề hỏi `>=x`, nên chỉ loại nút khi maximum **nhỏ hơn** x. Nếu loại khi `maximum<=x`, ta đã bỏ cả những phần tử bằng x.

Muốn tìm phần tử lớn hơn x, điều kiện loại mới là `maximum<=x`. Phải đổi hợp đồng và điều kiện cùng lúc, không suy từ tên hàm chung chung như find.
## 7. Bài toán mẫu và chương trình C++17

Cho mảng n phần tử và Q thao tác theo thứ tự:

| Loại | Dạng nhập | Yêu cầu |
|---:|---|---|
| 1 | `1 p x` | Gán giá trị tại vị trí p bằng x |
| 2 | `2 l r` | In tổng và cực đại của đoạn đóng [l,r] |
| 3 | `3 l r t` | In chỉ số nhỏ nhất p thuộc [l,r] có a[p]>=t, hoặc `NONE` nếu không có |

Giới hạn:

- `1<=n<=200000`, `0<=Q<=200000`.
- Mọi giá trị ban đầu, giá trị gán và ngưỡng t thuộc `[-10^9,10^9]`.
- Đầu vào đánh số từ 1; `1<=p<=n` và `1<=l<=r<=n`.
- Mọi truy vấn phản ánh các phép gán đã xuất hiện trước nó.

Dòng đầu chứa n Q, dòng tiếp theo chứa n phần tử, sau đó là Q thao tác. Chỉ loại 2 và 3 tạo đầu ra, mỗi kết quả trên một dòng.

```text
Input
5 9
1 3 -1 -3 5
2 1 5
3 1 5 4
3 2 4 4
1 3 10
2 2 4
3 2 4 5
1 5 -6
2 4 5
3 1 5 5

Output
5 5
5
NONE
10 10
3
-9 -3
3
```

Sau phép gán thứ nhất, mảng là `[1,3,10,-3,5]`. Phần tử đầu tiên đạt ngưỡng 5 trong [2,4] ở vị trí 3. Sau khi gán vị trí 5 bằng -6, đoạn [4,5] gồm hai số âm nên cực đại của nó là -3.

Một đoạn có nhiều nhất n phần tử, mỗi phần tử có trị tuyệt đối không vượt `10^9`, nên trị tuyệt đối tổng không vượt `2*10^14`. Tổng phải dùng long long dù mỗi phần tử riêng lẻ vừa kiểu int 32 bit. Phép gán không cộng dồn ngoài giới hạn giá trị đã cho.

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>
using namespace std;

struct Node {
    long long sum = 0;
    long long maximum = numeric_limits<long long>::lowest();
};

Node mergeNode(const Node& left, const Node& right) {
    return Node{left.sum + right.sum,
                max(left.maximum, right.maximum)};
}

class SegmentTree {
private:
    int n;
    vector<Node> tree;

    void build(int node, int left, int right,
               const vector<long long>& values) {
        if (right - left == 1) {
            tree[node] = Node{values[left], values[left]};
            return;
        }

        int mid = left + (right - left) / 2;
        build(node * 2, left, mid, values);
        build(node * 2 + 1, mid, right, values);
        tree[node] = mergeNode(tree[node * 2], tree[node * 2 + 1]);
    }

    void assignPoint(int node, int left, int right,
                     int position, long long value) {
        if (right - left == 1) {
            tree[node] = Node{value, value};
            return;
        }

        int mid = left + (right - left) / 2;
        if (position < mid) {
            assignPoint(node * 2, left, mid, position, value);
        } else {
            assignPoint(node * 2 + 1, mid, right,
                        position, value);
        }
        tree[node] = mergeNode(tree[node * 2], tree[node * 2 + 1]);
    }

    Node query(int node, int left, int right,
               int queryLeft, int queryRight) const {
        if (right <= queryLeft || queryRight <= left) {
            return Node{};
        }
        if (queryLeft <= left && right <= queryRight) {
            return tree[node];
        }

        int mid = left + (right - left) / 2;
        Node leftResult = query(node * 2, left, mid,
                                queryLeft, queryRight);
        Node rightResult = query(node * 2 + 1, mid, right,
                                 queryLeft, queryRight);
        return mergeNode(leftResult, rightResult);
    }

    int firstAtLeast(int node, int left, int right,
                     int queryLeft, int queryRight,
                     long long threshold) const {
        if (right <= queryLeft || queryRight <= left
            || tree[node].maximum < threshold) {
            return -1;
        }
        if (right - left == 1) {
            return left;
        }

        int mid = left + (right - left) / 2;
        int answer = firstAtLeast(node * 2, left, mid,
                                 queryLeft, queryRight, threshold);
        if (answer != -1) {
            return answer;
        }
        return firstAtLeast(node * 2 + 1, mid, right,
                            queryLeft, queryRight, threshold);
    }

public:
    explicit SegmentTree(const vector<long long>& values)
        : n(static_cast<int>(values.size())),
          tree(4 * max(1, n)) {
        if (n > 0) {
            build(1, 0, n, values);
        }
    }

    void assignPoint(int position, long long value) {
        // Hop dong: n > 0 va 0 <= position < n.
        assignPoint(1, 0, n, position, value);
    }

    Node query(int left, int right) const {
        // Hop dong: 0 <= left <= right <= n.
        return query(1, 0, n, left, right);
    }

    int firstAtLeast(int left, int right,
                     long long threshold) const {
        // Hop dong: 0 <= left <= right <= n.
        return firstAtLeast(1, 0, n, left, right, threshold);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    SegmentTree tree(values);
    for (int i = 0; i < q; ++i) {
        int type;
        cin >> type;
        if (type == 1) {
            int position;
            long long value;
            cin >> position >> value;
            tree.assignPoint(position - 1, value);
        } else if (type == 2) {
            int left, right;
            cin >> left >> right;
            Node result = tree.query(left - 1, right);
            cout << result.sum << ' ' << result.maximum << '\n';
        } else if (type == 3) {
            int left, right;
            long long threshold;
            cin >> left >> right >> threshold;
            int position = tree.firstAtLeast(left - 1, right,
                                             threshold);
            if (position == -1) {
                cout << "NONE\n";
            } else {
                cout << position + 1 << '\n';
            }
        }
    }
    return 0;
}
```

Định dạng thao tác của chương trình:

- `1 p x`: gán `a[p]=x`.
- `2 l r`: in `sum maximum` trên đoạn đóng `[l,r]`.
- `3 l r t`: in vị trí đầu tiên `p` trong `[l,r]` có `a[p]>=t`, hoặc `NONE`.

Với n=0, mã cần một hợp đồng riêng vì `build(1,0,0,...)` không có lá và các phép query hoặc update không có phần tử. Bài giới hạn n>=1 cho chương trình mẫu.

### Vì sao Node{} làm identity hợp lệ?

`Node{}` có sum 0 và maximum là giá trị thấp nhất của long long. Khi ghép với một đoạn thật:

```text
sum: 0 + realSum = realSum
max: max(lowest, realMax) = realMax
```

Điều này đúng vì mọi giá trị thật theo giới hạn lớn hơn sentinel. Nếu đề mở rộng cho phép giá trị bằng `LLONG_MIN`, cần một cách biểu diễn “không có nút” riêng thay vì dùng sentinel trong cùng kiểu.

### Tìm đầu tiên không đọc kết quả sum

Hàm firstAtLeast chỉ dùng maximum của các nút để loại hoặc đi tiếp. Tổng ở Node vẫn được duy trì cho loại truy vấn 2 nhưng không tham gia điều kiện giá trị phần tử.

Đừng đổi điều kiện thành `tree[node].sum < threshold` để tìm phần tử >= threshold. Một đoạn có tổng lớn có thể toàn phần tử nhỏ; một đoạn có tổng âm vẫn có thể chứa phần tử rất lớn.

## 8. Theo dõi ví dụ và các đầu mút

Dữ liệu `[1,3,-1,-3,5]`.

- Query `2 2 4` đi vào nội bộ `[1,4)`, tổng `3-1-3=-1`, max `3`.
- Query `3 1 5 4`:
  - Nút gốc max `5`, không bị loại.
  - Nhánh trái `[0,2)` max `3<4`, loại cả nhánh.
  - Đi sang phần phải, rồi tới lá giá trị `5`, trả vị trí 5.
- Gán `1 3 10` cập nhật lá chỉ số nội bộ 2 và ghép lại các nút trên đường.

Đoạn `[2,4]` của đầu vào là `[1,4)` trong cây. Nút `[1,4)` có thể được lấy nguyên nếu nằm trọn trong truy vấn; nó không bao gồm phần tử đầu ở chỉ số 0 hoặc phần tử cuối ở chỉ số 4.

### Threshold bằng giá trị phần tử

Với `[2,5,5]` và ngưỡng 5, hàm phải trả vị trí đầu tiên có giá trị bằng 5. Điều kiện loại là `maximum < threshold`, không phải `<=`.

Nếu ngưỡng lớn hơn mọi giá trị, gốc bị loại ngay và trả `-1`, không đi sâu tới lá. Nếu ngưỡng nhỏ hơn hoặc bằng mọi giá trị, đường đi ưu tiên con trái sẽ trả vị trí đầu của đoạn hỏi.

### Truy vấn đoạn rỗng

Mã query cho `[left,right)` rỗng trả identity. Bài đầu ra không yêu cầu hỏi đoạn rỗng, nhưng điều này giúp các lời gọi đệ quy không giao hoặc hợp đồng mở rộng có định nghĩa rõ.

Hàm firstAtLeast trên đoạn rỗng trả -1 vì điều kiện không giao ngay từ đầu. Không đọc maximum của một lá không tồn tại.

## 9. Độ phức tạp

Với cây nhị phân cân bằng theo n phần tử:

- Xây cây: `O(n)`.
- Gán một điểm: `O(log(n+1))`.
- Query sum + max: `O(log(n+1))`.
- Tìm firstAtLeast: `O(log(n+1))` theo đường đi; có thể bỏ nhiều nút nhờ maximum.
- Bộ nhớ: `O(n)` cho khoảng 4n nút.

Hàm firstAtLeast không liệt kê mọi nút có phần tử đạt ngưỡng. Đoạn hỏi được phủ bởi O(log n) đoạn chuẩn theo thứ tự trái sang phải. Các đoạn chuẩn trước đoạn đầu tiên có đáp án bị loại tại gốc của chúng vì maximum nhỏ hơn ngưỡng; khi gặp một đoạn nằm trọn có maximum đủ lớn, phép tìm đi tới lá trong O(log n), bỏ các nhánh trái không có đáp án. Các nhánh cắt qua biên truy vấn cũng chỉ có O(log n) nút. Tổng số nút ghé vì vậy là O(log n), dù ở một mức có thể đã thử cả con trái và con phải.

Đây là cận cho mỗi truy vấn riêng, không tính các thao tác nhập xuất hoặc việc in nhiều dòng. Một truy vấn yêu cầu liệt kê mọi vị trí đạt ngưỡng sẽ có thêm chi phí theo số phần tử được in.

## 10. Điều kiện để tìm theo tổng tiền tố

Một bài khác hỏi vị trí nhỏ nhất p sao cho:

\[
\sum_{i=0}^{p}a_i\ge T.
\]

Có thể đi xuống segment tree lưu tổng **nếu mọi a_i không âm**. Khi đó tổng tiền tố tăng theo p:

- Nếu tổng của toàn bộ đoạn trái `<T` sau khi trừ phần đã đi, phải bỏ đoạn trái và đi phải.
- Nếu tổng đoạn trái `>=T`, đáp án nếu có nằm trong trái.

Mỗi lần đi phải, trừ sum đoạn trái khỏi ngưỡng còn thiếu. Điều này dựa trên việc một đoạn trái có tổng nhỏ hơn T thật sự không thể chứa tiền tố đạt T khi các phần tử không âm.

Nếu có số âm, tổng tiền tố có thể tăng rồi giảm. Một đoạn trái có tổng nhỏ hơn T vẫn có thể chứa một phần tử hoặc một tiền tố bên trong đạt T trước khi bị số âm kéo xuống. Không được dùng cùng phép bỏ cả đoạn dựa chỉ trên tổng nút.

### Ví dụ số âm phá điều kiện

Mảng `[5,-10,10]`, tìm tổng tiền tố đầu tiên >=5:

- Prefix tại vị trí 0 đã bằng 5, đáp án là 0.
- Tổng đoạn trái `[0,2)` là `-5`, nhỏ hơn 5. Nếu bỏ cả đoạn trái theo quy tắc cho số không âm, sẽ mất đáp án ở vị trí 0.

Cây lưu thêm maximum không sửa được điều kiện cho tổng tiền tố với số âm. Cần cấu trúc hoặc mô hình khác, tùy truy vấn.

### Tổng không vượt ngưỡng với số âm cũng không đơn điệu

Điều kiện “tổng prefix <=T” có cùng vấn đề. Cây tổng không đủ để loại một đoạn khi có số âm, trừ khi có thêm thông tin mạnh hơn và một chứng minh phù hợp.

Không chuyển tên hàm firstAtLeast từ điều kiện phần tử sang điều kiện tổng mà bỏ qua giả thiết dấu của mảng.

## 11. Các lỗi thường gặp

### Cập nhật lá nhưng quên ghép cha

Giá trị ở lá đúng nhưng tổng hoặc maximum của các nút tổ tiên vẫn cũ. Query bao trùm đoạn lớn sẽ trả sai trong khi query đúng một lá có thể đúng.

### Gán bằng max hoặc sum sai phép toán

Một phép gán có thể làm maximum giảm hoặc tổng đổi cả hai chiều. Luôn đặt lại lá rồi ghép từ hai con; không chỉ cập nhật nếu giá trị mới lớn hơn.

### Dùng identity maximum bằng 0

Đoạn truy vấn chứa số âm sẽ bị phần không giao `0` đánh bại. Sentinel phải thấp hơn mọi giá trị thật.

### Sai đầu phải khi chuyển [l,r] sang [l-1,r)

Dùng `[l-1,r-1)` làm mất phần tử r. Dùng `[l,r)` bỏ phần tử l. Viết một ca toàn đoạn và một ca một phần tử để kiểm tra chuyển chỉ số.

### Tìm `>=x` nhưng loại khi max `<=x`

Phần tử bằng ngưỡng là đáp án hợp lệ. Điều kiện loại đúng là max `<x`.

### Tìm vị trí trong toàn cây thay vì trong đoạn hỏi

Một phần tử đạt ngưỡng ở ngoài `[l,r]` không được trả về. Điều kiện không giao phải được kiểm tra trước khi dùng maximum.

### Dùng tổng nút cho điều kiện phần tử

Tổng lớn không chứng minh có phần tử lớn. `[100,-100]` có tổng 0 nhưng maximum 100; `[4,4]` có tổng 8 dù không phần tử nào >=9.

### Dùng cách đi xuống tổng khi có số âm

Không có tính đơn điệu của tổng tiền tố. Bản kiểm tra toàn số không âm không phát hiện lỗi; thêm số âm xen giữa để kiểm tra giả thiết.

### Query n=0 không có hợp đồng

Cấp cây 4n với n=0 có thể tạo vector rỗng hoặc một ô tượng trưng tùy cách viết. Nếu đề cho n=0, xử lý riêng trước build và chốt ý nghĩa query; không dựa vào chi tiết cấp phát.

## 12. Ca đối chiếu và kiểm tra bằng vector

Mỗi hàng là một trường hợp độc lập.

| Mảng | Truy vấn | Kết quả cần có | Mục đích |
|---|---|---|---|
| `[5]` | sum/max `[1,1]` | `5 5` | Một lá |
| `[-3,-1,-7]` | sum/max `[1,3]` | `-11 -1` | Identity max không được là 0 |
| `[1,3,-1,-3,5]` | first >=4 trên `[1,5]` | 5 | Đi qua nhánh trái bị loại |
| `[1,3,-1,-3,5]` | first >=3 trên `[1,3]` | 2 | Dấu bằng và biên phải |
| `[1,3,-1,-3,5]` | first >=10 trên `[1,5]` | NONE | Gốc bị loại |
| `[2,2,2,2]` | first >=2 trên `[2,4]` | 2 | Trả phần tử bằng ngưỡng |
| `[9,1,2,3]` | gán vị trí 1=-1, max toàn | 3 | Maximum giảm sau gán |
| `[0,0,0]` | cộng điểm/gán xen kẽ | Theo vector trực tiếp | Cập nhật cha |

Bản đối chiếu nhỏ giữ `vector<long long> direct`:

- Gán: `direct[p]=x`.
- Query sum/max: quét đoạn.
- First >= x: quét từ trái tới phải và trả vị trí đầu.

Sau mỗi thao tác, so kết quả segment tree với vector trực tiếp. So cả sum và maximum của mọi đoạn nhỏ, không chỉ những truy vấn đầu vào, giúp phát hiện nút cha không ghép lại đúng.

Có thể chọn một miền nhỏ, chẳng hạn mọi mảng độ dài `1..5` trên `{-1,0,1}`, rồi thử mọi đoạn, ngưỡng ở `[-2,2]` và các phép gán từ cùng miền giá trị. Đoạn rỗng được kiểm tra riêng ở giao diện nội bộ, còn đầu vào đề vẫn có n>=1. Với firstAtLeast, kiểm tra cả điều kiện `>=` và threshold nằm ngoài miền giá trị.

### Ca riêng cho tiền tố có và không có số âm

Nếu cài thêm hàm firstPrefixSumAtLeast theo điều kiện số không âm, kiểm tra:

- `[1,2,3]`, T=4: trả vị trí 2.
- `[0,0,5]`, T=5: trả vị trí 2.
- `[5,-10,10]`, T=5: phải xử lý theo hợp đồng có số âm; không dùng hàm monotone như trên.

Ca có số âm ở trên minh họa ranh giới của giả thiết. Không dùng nó để báo một hàm đã công bố hợp đồng chỉ nhận số không âm là sai trên đầu vào hợp lệ của hàm; cần từ chối sử dụng hàm đó cho bài có số âm hoặc thiết kế thêm thông tin phù hợp.

Các ca và phương pháp trong bài được trình bày để tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy mã, benchmark hay nhận một verdict AC.

## 13. Khi Fenwick phù hợp hơn segment tree

Fenwick có thể hỗ trợ cập nhật điểm và tổng đoạn với bộ nhớ nhỏ hơn, mã ngắn hơn và hằng số thường thấp hơn. Nhưng nó không trực tiếp hỗ trợ cực đại đoạn hoặc tìm firstAtLeast theo maximum.

Nếu chỉ cần:

- Cập nhật điểm.
- Tổng đoạn.

một Fenwick là lựa chọn tự nhiên. Nếu cần thêm maximum, gán điểm và tìm vị trí theo điều kiện cực trị, segment tree giữ nhiều thông tin hơn ở mỗi nút.

Một Fenwick tìm vị trí theo tổng tiền tố với các giá trị không âm có thể dùng thao tác binary lifting. Đó là một cách khác với segment tree nhưng vẫn cần tính đơn điệu của tổng để diễn giải vị trí. Không dùng nó cho tổng có số âm chỉ vì mã tìm bit được viết sẵn.

### Segment tree không tự làm truy vấn bất kỳ thành logarit

Một nút phải lưu phép gộp đủ mạnh cho truy vấn. Nếu muốn tìm phần tử thứ k trong đoạn, chỉ tổng và maximum là chưa đủ; cần tần suất hoặc thông tin thứ hạng phù hợp.

Nếu muốn gán đoạn, thông tin lazy phải mô tả tác động của phép gán lên sum và maximum. Mã bài chỉ cập nhật điểm, nên không có tag lười. Thêm một kiểu cập nhật mới cần suy lại cách biến đổi toàn bộ Node và cách ghép tag.

## 14. Quy trình thiết kế tìm vị trí trên segment tree

1. Viết chính xác điều kiện của vị trí cần tìm và đoạn hỏi.
2. Chọn đại lượng nút có thể chứng minh loại bỏ toàn đoạn khi không thể có đáp án.
3. Định nghĩa identity cho các đoạn không giao của từng phép ghép.
4. Chốt đoạn nửa mở hay đóng, rồi chuyển đầu vào một lần duy nhất.
5. Khi đi xuống, ưu tiên nhánh trái nếu cần vị trí đầu tiên.
6. Kiểm tra điều kiện bằng và đầu mút: `>=` khác `>`.
7. Đối chiếu cập nhật bằng vector trực tiếp trên dữ liệu nhỏ.
8. Chỉ dùng tìm theo tổng khi đã chứng minh điều kiện không âm hoặc tính đơn điệu tương ứng.
9. Tính cận kiểu số của tổng và maximum, gồm cả phép gộp trung gian.

Nếu query đoạn đúng nhưng firstAtLeast sai, kiểm tra maximum trong các nút sau update và điều kiện loại node. Nếu chỉ sai vị trí ngoài đoạn, kiểm tra chuyển `[l,r]` sang `[l-1,r)`. Nếu chỉ sai bằng ngưỡng, kiểm tra dấu `<` hoặc `<=` ở điều kiện loại.

## 15. Câu hỏi tự kiểm tra

### Câu 1: Vì sao Node cần lưu cả sum và maximum?

**Gợi ý giải:** Sum phục vụ truy vấn tổng, maximum phục vụ loại nút và tìm phần tử đạt ngưỡng. Một đại lượng không suy được đại lượng kia trong mảng tổng quát.

### Câu 2: Identity cho maximum của đoạn không giao nên là gì?

**Gợi ý giải:** Một giá trị nhỏ hơn mọi phần tử thật, như `numeric_limits<long long>::lowest()` theo giới hạn. Dùng 0 sai khi dữ liệu toàn số âm.

### Câu 3: Tại sao firstAtLeast phải thử con trái trước?

**Gợi ý giải:** Đề hỏi vị trí đầu tiên. Nếu con trái có đáp án, mọi vị trí của nó nhỏ hơn mọi vị trí con phải. Chỉ đi phải khi trái chắc chắn không có đáp án.

### Câu 4: Điều kiện loại node cho truy vấn a[p]>=x là gì?

**Gợi ý giải:** Loại khi maximum của node nhỏ hơn x. Nếu maximum bằng x, lá bằng x có thể là đáp án và không được loại.

### Câu 5: Có thể dùng tổng node để tìm phần tử đầu tiên >=x không?

**Gợi ý giải:** Không. Tổng không nói phần tử riêng lẻ có đạt ngưỡng. Cần maximum hoặc thông tin mạnh hơn phù hợp với điều kiện.

### Câu 6: Vì sao tìm tiền tố có tổng >=T cần a_i không âm?

**Gợi ý giải:** Khi không âm, tổng tiền tố tăng và một đoạn trái có tổng dưới ngưỡng thật sự không thể chứa tiền tố đạt ngưỡng cần tìm theo phép đi cây. Với số âm, tổng có thể đạt rồi giảm, nên cách loại cả đoạn không còn an toàn.

### Câu 7: Sau gán điểm, có được cập nhật maximum cha bằng max cũ và giá trị mới không?

**Gợi ý giải:** Không. Giá trị cũ có thể là phần tử vừa bị giảm. Phải ghép lại hai con để biết cực đại hiện tại.

### Câu 8: Cách kiểm tra nào phát hiện lỗi segment tree mà chỉ so truy vấn đầu vào có thể bỏ sót?

**Gợi ý giải:** Sau mỗi cập nhật, so tất cả đoạn nhỏ với một vector trực tiếp, hoặc sinh các truy vấn bổ sung cho từng nút và đoạn con. Như vậy lỗi nút cha không được hỏi trong đầu vào cũng lộ ra.