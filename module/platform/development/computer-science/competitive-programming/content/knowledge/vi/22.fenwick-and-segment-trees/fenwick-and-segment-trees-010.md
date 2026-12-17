# Kiểm thử biên, phép gộp không giao hoán và trạng thái lazy

Một segment tree có thể qua nhiều ca tổng đoạn nhưng vẫn sai khi thay phép cộng bằng tích ma trận. Một cây lazy có thể đúng trên các cập nhật rời nhau nhưng sai ngay khi gán cả đoạn rồi cộng vào một phần bên trong.

Những lỗi này thường đến từ ba hợp đồng chưa được kiểm tra riêng:

- **Chỉ số:** nút và truy vấn đại diện đoạn nào, có bao gồm đầu phải không?
- **Phép gộp:** có được đổi thứ tự hai đoạn con hoặc các phần truy vấn không?
- **Lazy:** giá trị nút đã nhận cập nhật nào, các con còn thiếu cập nhật nào và tag mới tác động trước hay sau tag cũ?

Bài học xây các ca có chủ đích cho từng hợp đồng. Hai ví dụ C++17 độc lập minh họa tích ma trận trên đoạn và cập nhật affine với tổng đoạn. Chúng được dùng để mô tả cách tự đối chiếu khi luyện giải đề, không phải báo cáo đã chạy kiểm thử hay đã được hệ thống chấm chấp nhận.

## 1. Viết hợp đồng trước khi lập bộ ca

Một bản thiết kế tối thiểu cần có:

| Nội dung | Câu hỏi phải trả lời được |
|---|---|
| Miền phần tử | n có thể bằng 0 không? Chỉ số bắt đầu từ đâu? |
| Đoạn | Đóng [l,r] hay nửa mở [l,r)? Đoạn rỗng có được hỏi không? |
| Phép gộp | Kết hợp theo hướng nào? Phần tử trung hòa là gì? |
| Cập nhật | Gán, cộng hay một phép biến đổi khác? |
| Lazy | Tag biểu diễn những thay đổi nào chưa truyền xuống con? |
| Kiểu số | Giá trị thật, modulo hay số lớn? Tích trung gian có vừa kiểu không? |

Trong cả hai ví dụ của bài, dữ liệu có `1<=n<=200000`, chỉ số từ 0, và mọi đoạn công khai là nửa mở `[left,right)`, cho phép rỗng với `left==right`.

Một truy vấn rỗng trả phần tử trung hòa. Một cập nhật rỗng không thay đổi dữ liệu. Truy cập một phần tử riêng vẫn yêu cầu chỉ số thuộc `0..n-1`.

Không dùng việc một hàm ngẫu nhiên không gặp lỗi trên n=0 để kết luận nó hỗ trợ mảng rỗng. Nếu đề cho n=0, cần định nghĩa trạng thái và cách dựng cây theo đúng hợp đồng đó.

## 2. Chọn kích thước làm lộ lỗi chia đoạn

Nên có các độ dài:

\[
1,2,3,4,5,7,8,9.
\]

Chúng kiểm tra:

- Một lá và lần chia đầu tiên.
- Hai nửa có độ dài khác nhau.
- Các mức cân bằng khi n là lũy thừa của 2.
- Phần đệm hoặc nhánh không đều ngay trước và sau lũy thừa của 2.

Với mỗi n nhỏ, hỏi riêng:

- `[0,0)`, `[n,n)` và một đoạn rỗng bên trong.
- `[0,1)`, `[n-1,n)`.
- `[0,n)`.
- Các đoạn cắt qua điểm giữa.
- Các đoạn đúng bằng miền của một nút con.

Thử cập nhật tại 0 và n-1. Nếu có cập nhật đoạn, thử toàn mảng, một điểm, hai đoạn liền nhau, hai đoạn giao nhau và hai đoạn lồng nhau.

### Đầu phải không được đọc như một phần tử

Đoạn `[2,5)` chứa chỉ số 2,3,4, không có 5. Hai đoạn `[0,2)` và `[2,5)` liền nhau nhưng không giao nhau.

Với quy ước nửa mở, điều kiện không giao là:

\[
nodeRight\le queryLeft\quad\text{hoặc}\quad queryRight\le nodeLeft.
\]

Bỏ dấu bằng có thể khiến một đoạn chỉ chạm biên tiếp tục bị xử lý như có phần tử chung. Những truy vấn hoặc cập nhật đơn điểm quanh biên giữa hai con giúp tìm lỗi này.

## 3. Tính kết hợp khác tính giao hoán

Một phép gộp phù hợp cho segment tree cần tính kết hợp:

\[
merge(merge(A,B),C)=merge(A,merge(B,C)).
\]

Nó cho phép nhóm các đoạn liên tiếp theo hình dạng cây mà không đổi kết quả.

Tính giao hoán là điều kiện khác:

\[
merge(A,B)=merge(B,A).
\]

Segment tree không bắt buộc phép gộp giao hoán. Tích ma trận, ghép chuỗi và hợp thành nhiều phép biến đổi đều có thể kết hợp nhưng phụ thuộc thứ tự.

Nếu phép gộp không giao hoán:

- Nút cha phải gộp con trái trước con phải theo thứ tự đã định.
- Kết quả query cũng phải giữ thứ tự các phần từ trái sang phải.
- Các lá đệm phải dùng phần tử trung hòa, không dùng một giá trị tùy ý.

Tổng và min có tính giao hoán nên nhiều lỗi đảo thứ tự bị che. Một bộ kiểm tra chỉ dùng các phép đó chưa kiểm tra phần giữ thứ tự của một cây tổng quát.

### Phần tử trung hòa phải hoạt động ở cả hai phía

Cần một E sao cho:

\[
merge(E,A)=merge(A,E)=A.
\]

Với tổng, E=0. Với tích ma trận, E là ma trận đơn vị, không phải ma trận toàn 0. Với ghép chuỗi, E là chuỗi rỗng.

Một query rỗng và các lá đệm của cây lặp phải trả hoặc lưu đúng E. Chỉ dùng một đoạn toàn mảng có thể không làm lộ lỗi phần tử trung hòa nếu query đó vô tình không chạm lá đệm.

## 4. Tích ma trận làm phép thử thứ tự

Xét hai ma trận:

\[
A=\begin{pmatrix}1&1\\0&1\end{pmatrix},
\quad
B=\begin{pmatrix}1&0\\1&1\end{pmatrix}.
\]

Có:

\[
AB=\begin{pmatrix}2&1\\1&1\end{pmatrix},
\quad
BA=\begin{pmatrix}1&1\\1&2\end{pmatrix}.
\]

Hai kết quả khác nhau. Query của dãy `[A,B]` trên toàn đoạn phải trả AB nếu định nghĩa là nhân từ trái sang phải.

Dùng toàn ma trận đơn vị hoặc toàn ma trận đường chéo không đủ kiểm tra thứ tự: những ma trận được chọn có thể giao hoán với nhau. Cần ít nhất một cặp có AB khác BA như trên.

Đặt:

\[
product(l,r)=M_lM_{l+1}\cdots M_{r-1},
\]

với product(l,l)=I. Tất cả phép tính ở ví dụ lấy modulo `1000000007` và mọi phần tử ma trận nhập thuộc `0..MOD-1`.

Tích ma trận luôn kết hợp, nên cách chia cây không ảnh hưởng product. Đổi thứ tự ma trận lại có thể đổi đáp án, đúng với hợp đồng.

## 5. Hai biến tích lũy khi query cây lặp

Trong một segment tree lặp, query thường dịch hai biên lá lên gốc. Các nút ở phía trái được gặp theo thứ tự trái sang phải, nhưng các nút ở phía phải được gặp từ ngoài phải vào trong.

Cần hai biến:

```text
leftResult = I
rightResult = I

nếu lấy một nút từ phía trái:
    leftResult = merge(leftResult, node)

nếu lấy một nút từ phía phải:
    rightResult = merge(node, rightResult)

kết quả = merge(leftResult, rightResult)
```

Phía phải phải **thêm nút vào trước** rightResult. Viết `merge(rightResult,node)` sẽ đảo thứ tự những khối lấy từ phía phải.

Bất biến là tích đoạn hỏi ban đầu bằng:

```text
leftResult * phần đoạn chưa được xử lý * rightResult
```

Mỗi bước lấy một khối ở biên giữ nguyên thứ tự của biểu thức đó. Khi phần giữa rỗng, ghép trái với phải cho đúng kết quả.

Một query chỉ lấy đúng một nút có thể không phát hiện lỗi. Dùng n không phải lũy thừa của 2 và các đoạn cần nhiều khối ở cả hai phía, rồi so với một vòng nhân tuần tự từ l tới r-1.

## 6. Lớp C++17 cho tích ma trận và gán điểm

Đoạn mã sau là một cấu trúc hoàn chỉnh để dùng trong chương trình giải hoặc bộ đối chiếu. Nó không có main vì định dạng đầu ra ma trận tùy đề; giao diện và miền giá trị được chốt trong bài.

```cpp
#include <cassert>
#include <vector>
using namespace std;

constexpr long long MOD = 1000000007LL;

struct Matrix {
    long long cell[2][2]{};
};

Matrix identityMatrix() {
    Matrix result;
    result.cell[0][0] = 1;
    result.cell[1][1] = 1;
    return result;
}

Matrix multiply(const Matrix& left, const Matrix& right) {
    Matrix result;
    for (int i = 0; i < 2; ++i) {
        for (int j = 0; j < 2; ++j) {
            for (int k = 0; k < 2; ++k) {
                result.cell[i][j] =
                    (result.cell[i][j]
                     + left.cell[i][k] * right.cell[k][j]) % MOD;
            }
        }
    }
    return result;
}

class MatrixSegmentTree {
private:
    int n;
    int base = 1;
    vector<Matrix> tree;

public:
    explicit MatrixSegmentTree(const vector<Matrix>& values)
        : n(static_cast<int>(values.size())) {
        assert(n >= 1);
        while (base < n) {
            base *= 2;
        }
        tree.assign(2 * base, identityMatrix());
        for (int i = 0; i < n; ++i) {
            tree[base + i] = values[i];
        }
        for (int node = base - 1; node >= 1; --node) {
            tree[node] = multiply(tree[node * 2], tree[node * 2 + 1]);
        }
    }

    void assignPoint(int position, const Matrix& value) {
        assert(0 <= position && position < n);
        int node = base + position;
        tree[node] = value;
        for (node /= 2; node >= 1; node /= 2) {
            tree[node] = multiply(tree[node * 2], tree[node * 2 + 1]);
        }
    }

    Matrix product(int left, int right) const {
        assert(0 <= left && left <= right && right <= n);
        Matrix leftResult = identityMatrix();
        Matrix rightResult = identityMatrix();
        left += base;
        right += base;

        while (left < right) {
            if (left & 1) {
                leftResult = multiply(leftResult, tree[left++]);
            }
            if (right & 1) {
                rightResult = multiply(tree[--right], rightResult);
            }
            left /= 2;
            right /= 2;
        }
        return multiply(leftResult, rightResult);
    }
};
```

Các ô ngoài n nhưng trong miền base được khởi tạo bằng I, đúng phần tử trung hòa. Query rỗng trả I vì vòng lặp không lấy nút nào.

Mỗi tích phần tử nhỏ hơn MOD², nằm trong long long; sau mỗi lần cộng, kết quả được lấy modulo. Không dồn một lượng lớn tích vào một biến rồi lấy dư muộn. Nếu đổi kích thước ma trận hoặc modulo, phải kiểm tra lại cận trung gian và chi phí của multiply.

Với ma trận 2x2 cố định:

- Dựng cây O(n).
- Gán một điểm O(log(n+1)).
- Tích một đoạn O(log(n+1)).
- Bộ nhớ O(n).

Không đổi thành O(log n) nếu phép gộp được thay bằng một đối tượng kích thước biến thiên mà chưa nhân thêm chi phí merge.
## 7. Trạng thái lazy có nghĩa gì?

Trong cây lazy tổng đoạn, một tag ở nút không phải một thao tác chưa được áp dụng ở đâu cả. Theo quy ước của bài:

> Tổng của nút đã nhận đầy đủ tag; các nút con có thể chưa nhận biến đổi đó.

Vì thế:

- Query phủ trọn nút có thể trả sum ngay.
- Trước khi đi xuống các con, cần truyền tag đang chờ.
- Sau khi cập nhật một phần và quay lên, tính lại sum từ hai con đã nhận đủ ảnh hưởng của cha.

Nếu toàn đoạn dài len được cộng d, tổng nút tăng d*len, không chỉ tăng d. Nếu cả đoạn được gán v, tổng nút thành v*len, không phải sum cũ cộng v*len.

### Không luôn có sum cha bằng tổng sum con

Khi cha giữ một tag chưa truyền, sum của cha đã mới còn các con có thể cũ. Bất đẳng thức giữa chúng lúc này không tự chứng minh lỗi.

Sau khi push hoàn tất và cha không còn tag, sum cha phải bằng tổng hai con theo modulo. Một hàm kiểm tra invariant phải xét trạng thái lazy, không áp một đẳng thức không đúng với thiết kế.

### Push và pull có nhiệm vụ khác nhau

- `push`: đưa ảnh hưởng đang chờ từ cha xuống hai con, rồi đặt tag cha về identity.
- `pull`: ghép lại dữ liệu cha từ dữ liệu hai con sau khi một nhánh đã thay đổi.

Pull trên các con còn cũ sẽ xóa ảnh hưởng đã được ghi ở sum cha. Push mà không xóa tag cha có thể làm cùng cập nhật được áp dụng thêm lần nữa trong một truy vấn sau.

## 8. Dùng biến đổi affine để chốt thứ tự tag

Một tag biểu diễn phép biến đổi trên từng phần tử:

\[
f(x)=mx+b.
\]

Ba thao tác quen thuộc là:

| Thao tác | Tag `(m,b)` |
|---|---|
| Không làm gì | `(1,0)` |
| Cộng d | `(1,d)` |
| Nhân c | `(c,0)` |
| Gán v | `(0,v)` |

Gán 0 là tag `(0,0)`, **khác** identity `(1,0)`. Không dùng add=0 hoặc một cặp toàn 0 làm dấu “không có tag” trong cách biểu diễn này.

Với đoạn dài len có tổng S, áp f cho mọi phần tử tạo tổng:

\[
S'=mS+b\cdot len.
\]

Do đó sum và độ dài nút đủ để thực hiện tag, không cần đọc từng lá.

### Tag mới tác động sau tag cũ

Giả sử một nút đã giữ tag cũ:

\[
f(x)=m_fx+b_f,
\]

rồi nhận tag mới:

\[
g(x)=m_gx+b_g.
\]

Thứ tự theo thời gian là g sau f:

\[
g(f(x))=m_gm_fx+(m_gb_f+b_g).
\]

Vì vậy:

\[
compose(newer,older)
=(newer.m\cdot older.m,
\ newer.m\cdot older.b+newer.b).
\]

Tên tham số newer và older giúp nói rõ hướng, thay vì một hàm combine(a,b) không cho biết ai tới trước.

### Phép hợp thành tag cũng không giao hoán

Với x=1:

- Gán 4 rồi cộng 3 cho kết quả 7.
- Cộng 3 rồi gán 4 cho kết quả 4.
- Cộng 3 rồi nhân 2 cho kết quả 8.
- Nhân 2 rồi cộng 3 cho kết quả 5.

Hai phép cộng có thể đổi thứ tự, nên một bộ ca chỉ dùng cộng đoạn không kiểm tra đủ chiều hợp thành của một cấu trúc lazy tổng quát.

### Gán mới ghi đè mọi ảnh hưởng cũ trên cùng đoạn

Nếu tag mới là `(0,v)`, công thức cho tag tổng hợp `(0,v)` bất kể tag cũ. Nếu tag cũ là gán v rồi tag mới cộng d, kết quả là gán v+d.

Các điều này được suy trực tiếp từ phép hợp thành, không cần nhiều nhánh đặc biệt dễ bỏ sót. Dù dùng tag riêng `hasAssign`, `assignValue`, `addValue` thay affine, vẫn phải thỏa cùng thứ tự thời gian.

## 9. Bài toán mẫu lazy có cộng, gán và nhân đoạn

Cho n số, xử lý Q thao tác. Mọi giá trị và phép tính được xét modulo:

\[
MOD=1000000007.
\]

Đầu vào dùng chỉ số 0-based và đoạn nửa mở:

| Loại | Dạng nhập | Ý nghĩa |
|---:|---|---|
| 1 | `1 l r d` | Cộng d vào mọi phần tử trong [l,r) |
| 2 | `2 l r v` | Gán mọi phần tử trong [l,r) bằng v |
| 3 | `3 l r` | In tổng đoạn [l,r) theo modulo |
| 4 | `4 l r c` | Nhân mọi phần tử trong [l,r) với c |

Giới hạn:

- `1<=n<=200000`, `0<=Q<=200000`.
- `0<=l<=r<=n`, cho phép đoạn rỗng.
- Các giá trị ban đầu, d, v, c thuộc `0..MOD-1`.
- Đoạn rỗng có tổng 0; cập nhật đoạn rỗng không đổi dữ liệu.

Dòng đầu chứa n Q, tiếp theo là n giá trị, rồi Q thao tác. Chỉ loại 3 tạo đầu ra.

```text
Input
5 9
1 2 3 4 5
3 0 5
2 1 4 0
1 2 5 3
3 0 5
4 0 3 2
3 1 4
2 0 5 4
1 0 5 3
3 0 5

Output
15
15
9
35
```

Sau gán 0 và cộng một phần, mảng là `[1,0,3,3,8]`. Sau khi nhân mỗi phần tử trong [0,3) với 2, nó là `[2,0,6,3,8]`, nên tổng [1,4) bằng 9.

Hai cập nhật cuối cùng phủ toàn mảng: gán 4 rồi cộng 3, nên mỗi phần tử bằng 7 và tổng bằng 35. Đảo thứ tự hợp thành tag có thể giữ một kết quả khác dù phạm vi đoạn đã xử lý đúng.

## 10. Chương trình C++17 cho lazy affine

Đây là chương trình độc lập với lớp ma trận. Hai ví dụ cùng dùng modulo nhưng giữ các dữ liệu và thao tác khác nhau.

```cpp
#include <cassert>
#include <iostream>
#include <vector>
using namespace std;

class AffineSumTree {
private:
    static constexpr long long MOD = 1000000007LL;

    struct Tag {
        long long mul = 1;
        long long add = 0;
    };

    int n;
    vector<long long> sum;
    vector<Tag> lazy;

    static Tag compose(const Tag& newer, const Tag& older) {
        return Tag{
            newer.mul * older.mul % MOD,
            (newer.mul * older.add + newer.add) % MOD
        };
    }

    void pull(int node) {
        sum[node] = (sum[node * 2] + sum[node * 2 + 1]) % MOD;
    }

    void build(int node, int left, int right,
               const vector<long long>& values) {
        if (right - left == 1) {
            sum[node] = values[left];
            return;
        }
        int mid = left + (right - left) / 2;
        build(node * 2, left, mid, values);
        build(node * 2 + 1, mid, right, values);
        pull(node);
    }

    void apply(int node, int left, int right, const Tag& tag) {
        long long length = right - left;
        sum[node] = (tag.mul * sum[node] % MOD
                     + tag.add * length % MOD) % MOD;
        lazy[node] = compose(tag, lazy[node]);
    }

    void push(int node, int left, int right) {
        if (right - left == 1
            || (lazy[node].mul == 1 && lazy[node].add == 0)) {
            return;
        }
        int mid = left + (right - left) / 2;
        apply(node * 2, left, mid, lazy[node]);
        apply(node * 2 + 1, mid, right, lazy[node]);
        lazy[node] = Tag{};
    }

    void update(int node, int left, int right,
                int queryLeft, int queryRight, const Tag& tag) {
        if (right <= queryLeft || queryRight <= left) {
            return;
        }
        if (queryLeft <= left && right <= queryRight) {
            apply(node, left, right, tag);
            return;
        }
        push(node, left, right);
        int mid = left + (right - left) / 2;
        update(node * 2, left, mid, queryLeft, queryRight, tag);
        update(node * 2 + 1, mid, right, queryLeft, queryRight, tag);
        pull(node);
    }

    long long query(int node, int left, int right,
                    int queryLeft, int queryRight) {
        if (right <= queryLeft || queryRight <= left) {
            return 0;
        }
        if (queryLeft <= left && right <= queryRight) {
            return sum[node];
        }
        push(node, left, right);
        int mid = left + (right - left) / 2;
        return (query(node * 2, left, mid, queryLeft, queryRight)
                + query(node * 2 + 1, mid, right,
                        queryLeft, queryRight)) % MOD;
    }

    void transform(int left, int right, const Tag& tag) {
        assert(0 <= left && left <= right && right <= n);
        if (left != right) {
            update(1, 0, n, left, right, tag);
        }
    }

public:
    explicit AffineSumTree(const vector<long long>& values)
        : n(static_cast<int>(values.size())),
          sum(4 * n, 0), lazy(4 * n) {
        assert(n >= 1);
        build(1, 0, n, values);
    }

    void addRange(int left, int right, long long value) {
        transform(left, right, Tag{1, value});
    }

    void assignRange(int left, int right, long long value) {
        transform(left, right, Tag{0, value});
    }

    void multiplyRange(int left, int right, long long value) {
        transform(left, right, Tag{value, 0});
    }

    long long rangeSum(int left, int right) {
        assert(0 <= left && left <= right && right <= n);
        return left == right ? 0 : query(1, 0, n, left, right);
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
    AffineSumTree tree(values);

    for (int operation = 0; operation < q; ++operation) {
        int type, left, right;
        cin >> type >> left >> right;
        if (type == 3) {
            cout << tree.rangeSum(left, right) << '\n';
        } else {
            long long value;
            cin >> value;
            if (type == 1) {
                tree.addRange(left, right, value);
            } else if (type == 2) {
                tree.assignRange(left, right, value);
            } else if (type == 4) {
                tree.multiplyRange(left, right, value);
            }
        }
    }
    return 0;
}
```

`Tag{}` dùng giá trị mặc định `(1,0)`, nên bảng lazy ban đầu và tag đã xóa đều là identity. Mọi hệ số nhập đã nằm trong `[0,MOD-1]` theo đề; nếu mở rộng nhận hệ số âm, phải chuẩn hóa trước khi sử dụng cùng cách biểu diễn.

Các tích hệ số và tổng nút nhỏ hơn khoảng MOD²; tích add nhân độ dài không vượt `(MOD-1)*200000`. Cả các biểu thức trung gian trong compose và apply nằm trong long long theo giới hạn. Đổi modulo hoặc miền chiều dài cần tính lại những cận đó.

Dựng cây O(n), mỗi cập nhật hoặc query đoạn O(log(n+1)), bộ nhớ O(n). Lazy tránh đi tới từng lá khi một đoạn nút được phủ trọn; một cập nhật toàn mảng có thể chỉ sửa gốc.

## 11. Những thao tác phải làm trước khi đi xuống

Khi update phủ trọn một nút, apply sửa sum và hợp thành tag ngay tại nút rồi dừng. Không cần đưa tag xuống mọi con lúc đó.

Khi update chỉ giao một phần, push trước để dữ liệu của các con phản ánh ảnh hưởng cũ. Sau khi hai lời gọi con hoàn tất, pull tính lại sum cha từ dữ liệu hiện thời.

Query phủ trọn đọc sum trực tiếp. Query một phần push trước khi đọc con. Query có thể thay cấu hình tag nội bộ dù không đổi giá trị mảng.

Do đó không dùng phép so toàn bộ vector lazy trước và sau query để khẳng định query phải giữ nguyên từng byte. Điều cần giữ là mảng logic và mọi kết quả query tương lai không thay đổi.

### Lá có thể còn tag không phải identity

Apply ở lá vẫn hợp thành tag trong mã. Push không đi tiếp ở lá vì không có con cần nhận. Giá trị sum của lá đã đúng, và tag đó không được áp dụng lại vào chính lá ở một lần query.

Nếu muốn xóa tag lá như một tối ưu, có thể thiết kế riêng, nhưng không áp một phép kiểm tra “mọi lá luôn có identity” cho mã hiện tại rồi coi những tag khác là lỗi.

### Truy vấn lặp giúp phát hiện push không xóa tag

Sau một cập nhật phủ rộng, hỏi cùng một đoạn hẹp hai lần, rồi hỏi toàn đoạn. Kết quả phải giống trạng thái sau cập nhật, không tăng hoặc bị nhân thêm sau mỗi lần hỏi.

Nếu query lần đầu đúng nhưng lần sau sai, kiểm tra tag cha đã được đặt identity sau khi truyền chưa, hoặc sum đã bị áp lại cùng tag vào một nút không đúng vòng đời.
## 12. Kiểm tra đại số của merge và tag trước toàn cây

Có thể kiểm tra những hợp đồng nhỏ mà không dựng segment tree. Cách tách tầng này giúp phân biệt lỗi công thức với lỗi chỉ số đệ quy.

### Phép gộp có tính kết hợp và identity

Với ba đối tượng nhỏ A,B,C trong miền hợp lệ, so:

\[
merge(merge(A,B),C)
\quad\text{và}\quad
merge(A,merge(B,C)).
\]

So thêm `merge(I,A)` và `merge(A,I)` với A. Với ma trận, so đủ bốn ô theo modulo, không chỉ tổng các ô hoặc đường chéo.

Không yêu cầu AB=BA, vì mục đích đang kiểm tra một phép không giao hoán. Trái lại, chọn một cặp có AB khác BA để chắc dữ liệu có khả năng làm lộ lỗi thứ tự.

Một phép gộp do người dùng định nghĩa có thể thiếu tính kết hợp. Khi đó hai cách phân nhóm của cây có thể cho kết quả khác vòng trực tiếp; phải sửa định nghĩa thông tin nút, không chỉ đổi thứ tự query để khớp vài ca.

### Apply phải phù hợp với gộp hai đoạn

Gọi hai đoạn con có tổng A, B và độ dài p, q. Với tag f, kiểm tra:

\[
apply(f,A+B,p+q)
=apply(f,A,p)+apply(f,B,q)
\]

theo modulo. Dạng affine thỏa vì:

\[
m(A+B)+b(p+q)=(mA+bp)+(mB+bq).
\]

Nếu một công thức cập nhật sum quên nhân add với chiều dài, phép kiểm tra này có thể làm lộ lỗi trước khi xuất hiện trong một cây nhiều mức.

### Compose phải đúng thứ tự tác động

Với giá trị x và hai tag old,new:

\[
apply(compose(new,old),x)
=apply(new,apply(old,x)).
\]

Thử bằng các cặp không giao hoán như gán rồi cộng, cộng rồi gán, cộng rồi nhân. Chỉ dùng hai tag cộng không phân biệt được hướng compose bị đảo.

Identity tag `(1,0)` phải giữ nguyên kết quả ở cả hai phía hợp thành. Tag gán 0 `(0,0)` phải thật sự đưa mọi x về 0, không bị coi là không làm gì.

Các phép kiểm tra nhỏ dựa vào đúng thứ tự đã công bố, không dựa vào một tên hàm như compose thường được viết theo hướng nào trong tài liệu khác.

## 13. Bộ ca có chủ đích cho lazy

Mỗi hàng bắt đầu từ một mảng riêng. Ký hiệu `set(l,r,v)`, `add(l,r,d)`, `mul(l,r,c)` và `sum(l,r)` đều theo đoạn nửa mở.

| Mảng ban đầu | Chuỗi thao tác | Kết quả hỏi | Mục tiêu |
|---|---|---:|---|
| `[1,2,3]` | `sum(0,0)`, `sum(3,3)` | `0,0` | Tổng đoạn rỗng ở hai biên |
| `[1,2,3]` | `set(1,1,0)`, `sum(0,3)` | 6 | Cập nhật rỗng là no-op |
| `[1,2,3]` | `set(0,3,4)`, `add(0,3,3)`, `sum(0,3)` | 21 | Cộng mới sau gán cũ |
| `[1,2,3]` | `add(0,3,3)`, `set(0,3,4)`, `sum(0,3)` | 12 | Gán mới ghi đè cộng cũ |
| `[1,2,3]` | `set(0,3,0)`, `sum(1,3)` | 0 | Gán 0 và đẩy tag xuống con |
| `[1,2,3]` | `set(0,3,5)`, `add(1,3,2)`, `sum(0,3)` | 19 | Toàn đoạn rồi cập nhật một phần |
| `[1,2,3]` | `add(0,3,2)`, `set(1,3,0)`, `sum(0,3)` | 3 | Gán một phần sau cộng toàn đoạn |
| `[0,0,0,0]` | `set(0,2,4)`, `add(2,4,3)`, `sum(0,4)` | 14 | Hai đoạn chỉ chạm biên |
| `[1,2,3,4,5]` | `add(0,5,1)`, `set(1,4,0)`, `sum(0,5)` | 8 | Kích thước lẻ, cập nhật qua giữa |
| `[1,2,3]` | `mul(0,3,0)`, `add(0,1,5)`, `sum(0,3)` | 5 | Nhân 0 không phải identity |
| `[1,2,3]` | `add(0,3,2)`, `sum(1,2)` hai lần, `sum(0,3)` | `4,4,12` | Query lặp không áp tag thêm lần nữa |

Ngoài các tổng toàn đoạn trong bảng, nên hỏi từng điểm bằng `sum(i,i+1)` sau mỗi chuỗi cập nhật. Một lỗi có thể giữ tổng cả nút đúng nhưng phân bố sai xuống các con.

### Cặp cập nhật giao nhau không lồng hoàn toàn

Với n=5, thử add trên `[0,3)`, set trên `[2,5)`, rồi mul trên `[1,4)`. Ba phạm vi cắt các nút khác nhau và buộc nhiều tag được truyền trước khi ghép cha.

Thay các hệ số nhỏ và tính trực tiếp từng phần tử để có đáp án. Các cập nhật chỉ phủ đúng toàn gốc thường chưa kiểm tra pull hoặc push sâu; các cập nhật chỉ một lá lại chưa kiểm tra tag chờ trên đoạn lớn. Cần cả hai kiểu cùng trong một chuỗi.

### Đối chiếu modulo

Các ca giá trị nhỏ không kiểm tra đủ phép lấy dư. Thử các phần tử và hệ số gần MOD-1, sau mỗi thao tác tính lại vector theo modulo.

Ví dụ một phần tử MOD-1, cộng 1 cho kết quả 0. Gán MOD-1 rồi nhân MOD-1 cho kết quả 1. Đây là các phép tính trong vành modulo, không phải số thực hay một sentinel của trạng thái rỗng.

Không kiểm tra tính không giảm của tổng sau một cập nhật cộng số dương trên các phần dư: tổng theo modulo có thể quay về nhỏ hơn. Một tính chất đúng với số thật chưa chắc giữ dưới thứ tự số học của phần dư.

## 14. Bộ đối chiếu từ mảng trực tiếp

### Đối với tích ma trận

Giữ một vector ma trận thật:

- Gán điểm: thay đúng ma trận ở chỉ số p.
- Query `[l,r)`: khởi tạo I, duyệt i từ l tới r-1 và nhân vào bên phải.

Vòng đối chiếu phải dùng cùng định nghĩa tích trái–phải. Không dùng hàm query cây làm một phần của cách tính mong đợi.

Có thể dùng lại hàm multiply sau khi đã kiểm tra riêng bằng các ma trận biết trước. Nếu nghi ngờ multiply, dùng thêm một cách nhân trực tiếp độc lập hoặc các phép tính tay nhỏ để tránh hai phía cùng dùng lỗi.

Tại n nhỏ, thử mọi đoạn `0<=l<=r<=n` sau một phép gán. Việc này bao phủ đoạn rỗng, một lá và các phân rã query từ phía phải dễ bị đảo.

### Đối với cập nhật affine

Giữ vector các số theo modulo. Mỗi cập nhật lặp i thuộc `[l,r)`:

```text
add: a[i] = (a[i]+d) mod MOD
set: a[i] = v
mul: a[i] = a[i]*c mod MOD
```

Mỗi query cộng trực tiếp các a[i] trong đoạn. Bản này không có tag hoặc push/pull, nên kiểm tra độc lập cách lưu lười.

Trên n rất nhỏ, sau mỗi cập nhật hãy so mọi tổng đoạn. Trên bộ sinh dài hơn, so các query đã tạo và thêm một số query điểm hoặc toàn mảng theo định kỳ.

### So cả khi có và không có query trung gian

Tạo cùng một chuỗi cập nhật trên hai cây mới:

- Cây A chỉ nhận các cập nhật, rồi mới được hỏi.
- Cây B nhận cùng cập nhật, xen thêm nhiều query hẹp ở giữa.

Sau khi hoàn thành, mọi tổng tương ứng phải giống. Hai cây có thể có cấu hình tag khác nhau vì B đã push sớm hơn. Nếu kết quả khác, các query đang làm thay đổi dữ liệu logic hoặc một tag bị mất/áp lặp khi truyền.

Đây là một cách kiểm tra riêng sự phụ thuộc vào trạng thái nội bộ mà chỉ so một lịch thao tác cố định có thể bỏ sót.

## 15. Sinh dữ liệu nhỏ có kiểm soát

Đối với ma trận, bắt đầu từ tập nhỏ gồm I, A, B đã cho, ma trận 0 và một vài ma trận có số nhỏ. Duyệt các dãy ngắn hoặc sinh ngẫu nhiên rồi thử nhiều đoạn và phép gán.

Đối với lazy, dùng:

- n thuộc `1..6`.
- Giá trị ban đầu và hệ số từ `{0,1,2,3}`.
- Đoạn lấy từ mọi cặp biên hợp lệ, gồm l=r.
- Cả add, set, mul và sum.

Có thể liệt kê đầy đủ các chuỗi rất ngắn trên một miền đã giới hạn. Không gọi một phép thử “đầy đủ” nếu chỉ thử mọi mảng nhưng chỉ một loại cập nhật hoặc một độ dài thao tác.

Bổ sung ngẫu nhiên với seed cố định cho chuỗi dài hơn, đồng thời lưu nguyên đầu vào khi có lỗi. Seed giúp tái hiện trong cùng bộ sinh, nhưng thay số lần gọi sinh, thư viện hoặc cách ánh xạ phân phối có thể làm chuỗi dữ liệu đổi. Ca cụ thể là bằng chứng hữu ích nhất để sửa lỗi.

### Đừng để hai bài dùng cùng một miền không đủ mạnh

Ma trận toàn 0 hoặc toàn I dễ tính nhưng có thể che lỗi thứ tự. Hệ số affine chỉ có phép cộng lại che lỗi compose.

Một bộ sinh có nhiều ca chưa chắc mạnh hơn một bộ ít ca được chọn đúng cấu trúc. Ghi rõ mỗi nhóm đang đánh vào thứ tự, biên, zero assignment, modulo hay vòng đời tag.

Nếu có nhiều test, dựng lại cây cho mỗi test. Một vector sum mới nhưng vector lazy còn tag của test trước có thể tạo lỗi chỉ sau test thứ hai.

## 16. Thu nhỏ ca sai và xác định tầng lỗi

Khi có khác biệt, giữ đầu vào, hai kết quả và thao tác đầu tiên sai. Sau đó thử:

1. Bỏ các thao tác sau query đầu tiên có khác biệt.
2. Bỏ từng cập nhật trước đó nếu vẫn giữ được lỗi.
3. Giảm n hoặc thu phạm vi các đoạn nhưng luôn tạo đầu vào hợp lệ.
4. Đưa hệ số về 0 hoặc 1, giữ những cặp phép không giao hoán nếu lỗi liên quan thứ tự.
5. Đưa ma trận về một cặp nhỏ như A,B nếu còn làm lỗi xuất hiện.

Mỗi thay đổi phải được kiểm tra lại. Cắt một phần mảng làm các biên cây và hình dạng phần đệm đổi, nên một lỗi chỉ xảy ra với n lẻ hoặc query nhiều khối có thể biến mất khi giảm n.

### Lỗi nào nên tìm trước?

| Quan sát | Tầng đáng kiểm tra |
|---|---|
| Multiply riêng đã sai AB | Công thức gộp hoặc kiểu số |
| Tích toàn dãy đúng, một số đoạn sai | Thứ tự hai biến tích lũy và identity |
| Chỉ sai sau gán 0 | Cờ có tag, identity hoặc cách gán |
| Cộng và gán riêng đúng, kết hợp sai | Chiều compose(newer,older) |
| Query toàn đoạn đúng, query điểm sai | Push và giá trị con |
| Query lần sau khác dù không cập nhật | Tag chưa xóa sau push hoặc bị áp lại |
| Query điểm đúng, query rộng sai sau cập nhật một phần | Pull và tổng cha |
| Chỉ sai quanh điểm giữa hoặc n lẻ | Độ dài con, quy ước đầu mút |
| Chỉ sai với số gần MOD | Lấy dư, kiểu phép nhân và chuẩn hóa |

Bảng gợi hướng, không chẩn đoán duy nhất. Lần theo nút đầu tiên vi phạm bất biến để kết luận, thay vì sửa ngẫu nhiên dấu so sánh cho ca đang nhìn.

Một phản ví dụ lỗi thứ tự có thể ngắn chỉ hai phép biến đổi; lỗi query nhiều khối có thể cần n=5 hoặc n=7 để hiện rõ. Không bắt buộc mọi lỗi đều thu được về n=1.

## 17. Kiểm tra dữ liệu lớn và giới hạn tài nguyên

Bản đối chiếu trực tiếp chỉ phù hợp cho n và số thao tác nhỏ. Trên giới hạn lớn, dùng các họ có kết quả biết trước:

- Ma trận toàn I: mọi tích đoạn là I.
- Sau một phép gán ma trận tại p, query chỉ điểm p trả chính ma trận đó.
- Cây tổng sau gán toàn mảng bằng v: tổng `[l,r)` bằng `(r-l)*v mod MOD`.
- Gán toàn mảng bằng 0 rồi nhân một đoạn bất kỳ: mọi giá trị vẫn 0.
- Nhiều query rỗng: đều trả identity hoặc 0 theo phép gộp.
- Sau gán toàn mảng, hỏi từng lá: mọi giá trị bằng giá trị gán theo modulo.

Một ca toàn I có đáp án dễ kiểm tra nhưng không thay ca nhỏ không giao hoán. Một chuỗi update toàn đoạn đo công việc ở gốc nhưng không tạo hành vi giống chuỗi đoạn cắt sâu qua nhiều nhánh.

Đếm số lần apply, push, pull hoặc nút được ghé có thể giúp nhận ra việc một update đang đi tới mọi lá ngoài ý muốn. Tuy nhiên, bật log từng nút trên dữ liệu lớn có thể làm thời gian ghi ra lấn át thuật toán.

### Bộ nhớ phải tính cả Node và Tag

Cây affine lưu một sum và hai hệ số tag cho mỗi ô được cấp. Một cây 4n ô với các trường 64 bit dùng dung lượng theo cả ba mảng/trường, không chỉ 4n số.

Cây ma trận lưu bốn số 64 bit ở mỗi ô và đệm lên base là lũy thừa của 2. Base nhỏ hơn 2n khi n>1, nên số ô là O(n), nhưng hệ số byte lớn hơn cây chỉ lưu tổng.

Ngăn xếp đệ quy của cây affine có độ sâu O(log n), khác một DP đệ quy tuần tự sâu n. Tính cả bộ đệm input, bảng đối chiếu và dữ liệu đang giữ khi đánh giá bộ kiểm tra; bản chậm không nên chạy cùng giới hạn lớn chỉ để giữ hình thức so sánh.

### Công cụ kiểm tra bộ nhớ hỗ trợ điều gì?

Khi tự biên dịch, các công cụ kiểm tra truy cập ngoài mảng và hành vi không xác định có thể giúp tìm lỗi chỉ số hoặc tràn có dấu. Chúng không tự phát hiện đảo AB thành BA hay đảo compose khi chương trình vẫn truy cập bộ nhớ hợp lệ.

Một lần chạy không báo lỗi bộ nhớ là bằng chứng của nhóm lỗi đó trên các ca đã thử, không phải chứng minh tính đúng toàn bộ thuật toán.

## 18. Các kiểm tra không nên đặt sai hợp đồng

- Không yêu cầu merge giao hoán nếu bài chỉ cần kết hợp và giữ thứ tự.
- Không yêu cầu mọi tag lá phải identity trong cách cài vẫn giữ tag ở lá.
- Không yêu cầu sum cha bằng tổng sum con trước khi xét tag đang chờ ở cha.
- Không yêu cầu mảng lazy nguyên vẹn sau query; query được phép push mà giữ dữ liệu logic.
- Không dùng đầu vào âm cho một hàm chỉ nhận phần dư chuẩn hóa rồi coi đó là một lỗi trên miền hợp lệ.
- Không dùng n=0 để đánh giá một giao diện đã chốt n>=1; có thể bổ sung hỗ trợ nhưng phải định nghĩa riêng.
- Không đòi hai cây có cùng hình dạng nội bộ khi một cây đệm lá và một cây chia đúng theo n.

Bộ kiểm tra phải kiểm tra điều thuật toán hứa cung cấp. Một tiêu chí sai có thể báo lỗi cho chương trình đúng hoặc làm người viết sửa cấu trúc theo một yêu cầu không thuộc bài toán.

Ngược lại, hợp đồng không được dùng để bỏ những ca thật sự nằm trong đề: gán 0, đoạn cuối, các phần tử bằng nhau hoặc cận modulo đều là dữ liệu hợp lệ của ví dụ và cần được xử lý.

## 19. Quy trình kiểm chứng trước khi nộp

1. Chốt đoạn nửa mở/đóng, miền phần tử, query rỗng và identity của phép gộp.
2. Kiểm tra merge bằng đối tượng nhỏ biết trước, gồm ít nhất một cặp không giao hoán.
3. Với query lặp, đối chiếu thứ tự nối của tích lũy trái và phải.
4. Định nghĩa apply và compose bằng phương trình, ghi rõ tag mới sau tag cũ.
5. Phân biệt gán 0 với không có tag; kiểm tra add/set/mul theo cả hai thứ tự.
6. Kiểm tra push trước khi đọc hoặc sửa con, xóa tag cha sau truyền và pull sau cập nhật một phần.
7. So toàn bộ đoạn nhỏ với vector trực tiếp sau các chuỗi cập nhật ngắn.
8. Thử cùng lịch cập nhật với các lịch query trung gian khác nhau.
9. Giữ ca sai đã thu nhỏ làm kiểm tra hồi quy.
10. Kiểm tra kiểu số, byte của dữ liệu và lượng công việc bằng các họ lớn có kết quả suy được.

Nếu chỉ có ít thời gian trong một bài thi, ưu tiên các ca có sức phân biệt cao: n=1 và n=5, một query rỗng, một query cắt giữa, cặp ma trận AB khác BA, gán toàn đoạn bằng 0 rồi cộng một phần, và query hẹp lặp hai lần.

Các ca và chương trình trong bài được trình bày để tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Chưa có lần chạy mã, benchmark hoặc verdict của hệ thống chấm được khẳng định ở đây.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Segment tree có bắt buộc merge(A,B)=merge(B,A) không?

**Gợi ý giải:** Không. Cần tính kết hợp và identity cho cách ghép các đoạn, đồng thời giữ đúng thứ tự nếu không giao hoán. Tích ma trận là ví dụ điển hình.

### Câu 2: Trong query cây lặp, tại sao nút lấy từ phía phải được nhân vào trước rightResult?

**Gợi ý giải:** Những khối phía phải được gặp theo thứ tự từ phải vào trái. Chèn khối mới vào đầu rightResult giữ thứ tự trái–phải của mảng gốc.

### Câu 3: Gán 0 có phải là không có cập nhật đang chờ không?

**Gợi ý giải:** Không. Trong biểu diễn affine, gán 0 là `(0,0)`, identity là `(1,0)`. Hai tag có tác động hoàn toàn khác nhau.

### Câu 4: Đã có old rồi nhận new, tag tổng hợp phải biểu diễn old(new(x)) hay new(old(x))?

**Gợi ý giải:** Phải là new(old(x)), vì thao tác mới xảy ra sau. Với affine, hệ số cộng mới là `new.mul*old.add+new.add` theo modulo.

### Câu 5: Vì sao sum cha có thể khác tổng sum hai con mà cây vẫn đúng?

**Gợi ý giải:** Sum cha đã nhận tag của nó, nhưng các con có thể chưa nhận. Sau khi push tag xuống và đưa tag cha về identity, quan hệ sum cha bằng tổng con mới áp dụng trực tiếp.

### Câu 6: Query không cập nhật có được sửa vector lazy không?

**Gợi ý giải:** Có trong cách cài push khi đi xuống. Nó chỉ phân bố lại những tác động đã có, không đổi mảng logic hoặc kết quả tương lai. So từng byte lazy trước–sau là một yêu cầu quá chặt.

### Câu 7: Tại sao chỉ kiểm tra tổng đoạn rộng chưa đủ cho lazy?

**Gợi ý giải:** Giá trị cha có thể đúng trong khi tag chưa truyền hoặc truyền sai xuống con. Query một điểm hoặc một đoạn hẹp sau cập nhật phủ rộng làm lộ phần dữ liệu con đó.

### Câu 8: Hai phép cộng đoạn có đủ kiểm tra chiều compose không?

**Gợi ý giải:** Không, vì chúng giao hoán. Dùng gán rồi cộng, cộng rồi gán, hoặc cộng và nhân để hai thứ tự tạo kết quả khác nhau.

### Câu 9: Bản đối chiếu nên lưu tag giống cây tối ưu không?

**Gợi ý giải:** Không cần và thường không nên. Một vector được sửa từng phần tử mô tả trực tiếp mảng thật, giúp tránh cùng lặp lại lỗi tag ở cả hai phía. Phép nhân ma trận riêng vẫn cần được kiểm tra để tránh lỗi merge chung.

### Câu 10: PASS trên dữ liệu nhỏ có đủ để bỏ qua kiểu số và giới hạn bộ nhớ không?

**Gợi ý giải:** Không. Các tích gần modulo, số nút, kích thước ma trận và số thao tác lớn có thể chưa xuất hiện trong miền thử nhỏ. Cần phân tích giới hạn và các ca cấu trúc lớn bên cạnh đối chiếu đúng/sai.