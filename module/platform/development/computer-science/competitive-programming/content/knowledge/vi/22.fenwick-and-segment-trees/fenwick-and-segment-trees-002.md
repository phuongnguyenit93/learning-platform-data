# Biến đổi để hỗ trợ cập nhật đoạn và các dạng truy vấn tổng

Fenwick tree thường được giới thiệu với hai thao tác: cộng vào một phần tử và lấy tổng một tiền tố. Nếu đề yêu cầu cộng vào mọi phần tử trong đoạn, không nhất thiết phải lặp qua từng vị trí hoặc lập tức chuyển sang một cấu trúc phức tạp hơn.

Ta có thể **đổi dữ liệu mà cây đang lưu**:

- Lưu mảng gốc để hỗ trợ cộng điểm và hỏi tổng.
- Lưu mảng hiệu để biến cộng đoạn thành hai cập nhật điểm, từ đó hỏi giá trị tại một vị trí.
- Lưu cả mảng hiệu và mảng hiệu có trọng số để lấy được tổng tiền tố của mảng gốc.

Mấu chốt là phân biệt ba tầng: mảng mà đề nói tới, mảng đã biến đổi và dữ liệu nội bộ của Fenwick. Một hàm `prefix()` trả tổng của thứ được đưa vào cây, không tự trả tổng của mảng gốc trong mọi mô hình.

Bài học suy công thức hai Fenwick cho cập nhật cộng đoạn và truy vấn tổng đoạn, triển khai C++17 với dữ liệu âm, rồi kiểm tra các biên và phạm vi áp dụng của phép biến đổi.

## 1. Chốt thao tác và quy ước chỉ số

Dùng mảng a đánh số từ 1 tới n. Đoạn `[l,r]` là đoạn đóng, chứa cả hai đầu mút.

Các thao tác có thể gặp:

| Cập nhật | Truy vấn | Biểu diễn phù hợp cần cân nhắc |
|---|---|---|
| Không cập nhật giữa các câu hỏi | Tổng đoạn | Tổng tiền tố tĩnh |
| Cộng d vào một vị trí | Tổng tiền tố hoặc đoạn | Một Fenwick lưu mảng gốc |
| Cộng d vào mọi vị trí của đoạn | Chỉ hỏi giá trị tại một vị trí | Một Fenwick lưu mảng hiệu |
| Cộng đoạn | Tổng tiền tố hoặc đoạn | Hai Fenwick theo công thức suy dưới đây |
| Gán toàn bộ đoạn bằng một giá trị | Tổng đoạn | Cần mô hình khác; cộng mảng hiệu không tự giải trực tiếp |

“Cập nhật đoạn” cần được đọc đủ: **cộng thêm** và **gán lại** không có cùng đại số. Bài chính xét phép cộng một hằng số vào mọi phần tử của đoạn.

Với tổng tiền tố của mảng gốc, đặt:

\[
P(x)=\sum_{i=1}^{x}a_i,\qquad P(0)=0.
\]

Tổng đoạn là:

\[
\operatorname{sum}(l,r)=P(r)-P(l-1).
\]

Công thức hiệu này vẫn đúng khi phần tử hoặc cập nhật âm. Không cần các tổng tiền tố tăng theo x để lấy tổng đoạn.

## 2. Nhắc lại đúng ý nghĩa Fenwick cơ sở

Một Fenwick được xây trên dãy b hỗ trợ:

- `add(p,d)`: thay `b[p]` bằng `b[p]+d`.
- `prefix(x)`: trả tổng `b[1]+...+b[x]`.

Mỗi nút i của cây thường giữ tổng trên đoạn:

\[
[i-lowbit(i)+1,i],
\]

với `lowbit(i)=i & -i` cho chỉ số dương trong miền phù hợp.

Mã cơ bản:

```cpp
void add(int p, long long delta) {
    for (; p <= n; p += p & -p) {
        tree[p] += delta;
    }
}

long long prefix(int x) const {
    long long result = 0;
    for (; x > 0; x -= x & -x) {
        result += tree[x];
    }
    return result;
}
```

Các hàm này giả định `tree` đã có n+1 ô, được khởi tạo bằng 0, và `add` nhận `1<=p<=n`. `prefix(0)` được phép và trả 0.

Không gọi `add(0,d)`: lowbit của 0 bằng 0 nên chỉ số không tiến, vòng lặp có thể không dừng. Hợp đồng đánh số từ 1 phải được giữ cả sau khi đổi dữ liệu.

Thời gian mỗi thao tác là `O(log(n+1))`, bộ nhớ `O(n)`. Cây không biết b là dữ liệu gốc, mảng hiệu hay một dãy có trọng số; ý nghĩa đó do lớp bao ngoài quyết định.

## 3. Mảng hiệu biến cộng đoạn thành cập nhật điểm

Đặt thêm `a_0=0` và định nghĩa:

\[
d_i=a_i-a_{i-1},\qquad 1\le i\le n.
\]

Khi cộng lại các hiệu, phần trung gian triệt tiêu:

\[
a_x=\sum_{i=1}^{x}d_i.
\]

Ví dụ:

```text
a = [2, 1, 3, 0, 4]
d = [2,-1, 2,-3, 4]
```

Muốn cộng v vào mọi a ở đoạn `[l,r]`, sửa:

\[
d_l\mathrel{+}=v,
\qquad d_{r+1}\mathrel{-}=v
\]

nếu vị trí r+1 còn nằm trong miền đang lưu.

### Giải thích theo hiệu của hai phần tử liên tiếp

- Trước l: cả hai số trong hiệu không đổi.
- Tại l: a_l tăng v, a_{l-1} không tăng, nên d_l tăng v.
- Giữa l+1 và r: cả a_i và a_{i-1} cùng tăng v, hiệu giữ nguyên.
- Tại r+1: a_{r+1} không tăng nhưng a_r tăng v, nên hiệu giảm v.
- Sau đó: các hiệu còn lại giữ nguyên.

Chính việc cập nhật **cùng một lượng trên đoạn liên tiếp** làm các thay đổi bên trong triệt tiêu.

## 4. Một Fenwick đủ cho cộng đoạn và hỏi điểm

Xây Fenwick trên d, không phải trên a.

Cộng v vào `[l,r]`:

```text
add(l,+v)
add(r+1,-v) nếu r+1 <= n
```

Hỏi giá trị hiện tại tại x:

```text
a[x] = prefix(x)
```

Vì prefix của d bằng một phần tử a, một lời gọi cây trả đúng truy vấn điểm của đề.

### Theo dõi một cập nhật

Từ ví dụ ban đầu, cộng 3 vào `[2,4]`:

```text
d cu  = [2,-1, 2,-3, 4]
d moi = [2, 2, 2,-3, 1]
a moi = [2, 4, 6, 3, 4]
```

Hai vị trí thay đổi trong d là 2 và 5. Prefix của d tại 3 bằng `2+2+2=6`, đúng a_3 mới.

Nhưng tổng `a[1]+a[2]+a[3]` là 12, không phải 6. Đó là lý do một Fenwick trên d chưa tự giải truy vấn **tổng tiền tố của a** bằng đúng một lệnh prefix như trước.

### Nếu chỉ cần kết quả cuối sau mọi cập nhật

Có thể dùng mảng hiệu thường, ghi hai đầu mút cho mọi cập nhật trong O(1), rồi cộng dồn một lần O(n) khi kết thúc. Không cần Fenwick nếu không có truy vấn xen giữa cần thấy trạng thái hiện tại.

Ngược lại, khi câu hỏi xuất hiện giữa các lần sửa, tính lại toàn bộ a hoặc toàn bộ prefix sau mỗi thao tác có thể tốn O(nQ). Fenwick giữ các tổng của d để trả lời ngay theo thời điểm.

## 5. Từ hỏi điểm tới hỏi tổng: mỗi hiệu được tính bao nhiêu lần?

Muốn lấy tổng tiền tố của a:

\[
P(x)=\sum_{i=1}^{x}a_i.
\]

Thay biểu thức `a_i=sum(d_j)`:

\[
\begin{aligned}
P(x)
&=\sum_{i=1}^{x}\sum_{j=1}^{i}d_j\\
&=\sum_{j=1}^{x}(x-j+1)d_j.
\end{aligned}
\]

Hiệu d_j xuất hiện trong a_j, a_{j+1}, ..., a_x, tổng cộng x-j+1 lần.

Tách hệ số:

\[
P(x)
=x\sum_{j=1}^{x}d_j
-\sum_{j=1}^{x}(j-1)d_j.
\]

Ta cần đúng hai tổng tiền tố:

\[
S_1(x)=\sum_{j=1}^{x}d_j,
\qquad
S_2(x)=\sum_{j=1}^{x}(j-1)d_j.
\]

Giữ:

- Fenwick thứ nhất trên d_j.
- Fenwick thứ hai trên `(j-1)d_j`.

Sau đó:

\[
\boxed{P(x)=xS_1(x)-S_2(x).}
\]

Đây là toàn bộ cơ sở của kỹ thuật hai Fenwick. Không phải cây thứ hai tự lưu tổng đoạn; nó lưu các hiệu có trọng số để loại phần bị đếm thừa trong `x*S_1(x)`.

## 6. Công thức cập nhật hai cây

Mỗi khi sửa một hệ số hiệu `d_p += v`, phải thực hiện:

```text
B1.add(p,v)
B2.add(p,(p-1)*v)
```

Cộng v vào đoạn `[l,r]` tạo hai hệ số:

| Vị trí hiệu | Lượng cộng vào B1 | Lượng cộng vào B2 |
|---|---:|---:|
| l | v | `(l-1)*v` |
| r+1 | -v | `-r*v` |

Hàng thứ hai chỉ cần lưu khi r+1<=n, vì mọi truy vấn của bài đều có x<=n.

Do đó mã giả là:

```text
rangeAdd(l,r,v):
    addCoefficient(l,v)
    addCoefficient(r+1,-v) nếu r+1 <= n

prefixSum(x):
    trả x * B1.prefix(x) - B2.prefix(x)

rangeSum(l,r):
    trả prefixSum(r) - prefixSum(l-1)
```

Một số cách viết chọn B2 lưu `j*d_j` và dùng `(x+1)*S1-S2`. Cách đó cũng có thể đúng, nhưng công thức cập nhật tương ứng khác.

Không trộn B2 có trọng số j-1 với công thức x+1, hoặc trọng số j với công thức x. Chốt định nghĩa hai dãy trước khi viết các hệ số ở l và r+1.
## 7. Vì sao hệ số ở r+1 phải mang trọng số r?

Xét một mảng 5 số 0, cộng 3 vào đoạn `[2,4]`. Mảng mới là `[0,3,3,3,0]`.

Các hệ số được thêm là:

```text
B1: +3 tai 2, -3 tai 5
B2: +3 tai 2, -12 tai 5
```

Trọng số tại vị trí 5 là 5-1=4, nên phần thay đổi B2 ở đó bằng `-3*4=-12`.

Tại x=3, truy vấn thấy hệ số đầu nhưng chưa thấy hệ số kết thúc:

\[
S_1(3)=3,\quad S_2(3)=3,
\quad P(3)=3\cdot3-3=6.
\]

Tại x=5, cả hai hệ số B1 triệt tiêu:

\[
S_1(5)=0,
\quad S_2(5)=3-12=-9,
\quad P(5)=5\cdot0-(-9)=9.
\]

Đây là đúng tổng tăng thêm của ba vị trí. Việc B1 trở về 0 ở sau đoạn không có nghĩa tổng tiền tố phải trở về 0; phần tăng tích lũy trên toàn đoạn được giữ trong B2.

Nếu ghi nhầm trọng số r+1 thay vì r, tổng sau đoạn sẽ bị lệch thêm một lượng v. Ca hỏi tổng vượt qua đầu phải của cập nhật giúp phát hiện lỗi đó.

## 8. Theo dõi hai tổng trên một mảng không rỗng

Từ `[2,1,3,0,4]`, sau cộng 3 vào `[2,4]`:

```text
a = [2,4,6,3,4]
d = [2,2,2,-3,1]
```

Dữ liệu toán học mà hai Fenwick biểu diễn là:

```text
B1 luu cac he so: [2,2,2,-3,1]
B2 luu cac he so: [0,2,4,-9,4]
```

Đây không phải danh sách các ô nội bộ `tree[i]`: mỗi ô Fenwick còn là tổng của một khối hệ số. Bảng dưới dùng kết quả các truy vấn prefix của hai cây.

| x | S1(x) | S2(x) | x*S1(x)-S2(x) | Tổng a[1..x] |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 1 | 2 | 0 | 2 | 2 |
| 2 | 4 | 2 | 6 | 6 |
| 3 | 6 | 6 | 12 | 12 |
| 4 | 3 | -3 | 15 | 15 |
| 5 | 4 | 1 | 19 | 19 |

Ví dụ tổng `[2,5]` là `19-2=17`. Phần tử tại 3 có thể lấy bằng `P(3)-P(2)=6` hoặc trực tiếp bằng S1(3).

S2 có thể âm ngay cả khi mọi phần tử a hiện tại đều không âm. Không dùng kiểu không dấu cho hệ số hoặc tổng cây chỉ vì dữ liệu ban đầu của một đề là số không âm; mảng hiệu và thao tác hủy ở r+1 tự nhiên có thể âm.

## 9. Khởi tạo từ mảng ban đầu

Có ba cách rõ ràng để dựng trạng thái ban đầu. Chọn đúng một cách, không cộng cùng dữ liệu hai lần.

### Cách A: coi mỗi phần tử là một cập nhật đoạn đơn

Bắt đầu hai cây rỗng. Với từng i:

```text
rangeAdd(i,i,a[i])
```

Mỗi cập nhật đoạn đơn chỉ cộng vào đúng phần tử đó của mảng gốc. Sau tất cả n thao tác, hai cây biểu diễn đúng a ban đầu.

Chi phí O(n log(n+1)). Cách này tận dụng đúng hàm cập nhật sẽ dùng về sau, thuận tiện cho bản cài đặt đầu tiên.

### Cách B: dựng các hệ số hiệu rồi thêm điểm

Tính `d[i]=a[i]-a[i-1]`, với a[0]=0. Với từng i:

```text
B1.add(i,d[i])
B2.add(i,(i-1)*d[i])
```

Chi phí cũng O(n log(n+1)), nhưng thường ít lời gọi add hơn cách cập nhật các đoạn đơn.

Nếu đọc a theo thứ tự, chỉ cần giữ giá trị trước để tính d hiện tại, không bắt buộc lưu cả mảng.

### Cách C: xây Fenwick tuyến tính từ dãy hệ số

Với dãy b[1..n] cần đưa vào một Fenwick, gán ban đầu `tree[i]=b[i]`. Sau đó:

```text
với i từ 1 tới n:
    j = i + lowbit(i)
    nếu j <= n:
        tree[j] += tree[i]
```

Tại lúc xử lý i, các đóng góp từ những khối trước thuộc nút i đã được truyền tới nó. Gửi tổng của i tới nút cha cập nhật tạo đúng các khối Fenwick.

Áp dụng riêng cho b=d và b[i]=(i-1)d[i] cho thời gian dựng O(n). Sau đó mọi thao tác vẫn dùng công thức đã suy.

Một vòng truyền như trên phải bắt đầu từ các **hệ số từng vị trí**, không phải từ một mảng tree đã được dựng đầy đủ bằng add. Truyền lần nữa trên cây đã dựng sẽ đếm lặp các đóng góp.

Mã chính dùng cách A để giữ phần khởi tạo và thao tác cập nhật cùng một giao diện. Cận thời gian tổng sẽ tính cả n lần cập nhật ban đầu này.

## 10. Bài toán mẫu hoàn chỉnh

Cho mảng a gồm n phần tử. Xử lý Q thao tác theo thứ tự:

| Loại | Dạng nhập | Ý nghĩa |
|---:|---|---|
| 1 | `1 l r v` | Cộng v vào mọi phần tử trong `[l,r]` |
| 2 | `2 l r` | In tổng hiện tại của `[l,r]` |
| 3 | `3 p` | In giá trị hiện tại tại p |

Giới hạn:

- `1<=n<=200000`, `0<=Q<=200000`.
- `-10^6<=a[i]<=10^6` lúc đầu.
- Mỗi lượng cập nhật v thuộc `[-10^6,10^6]`.
- Các đoạn luôn hợp lệ `1<=l<=r<=n`, các vị trí p thuộc `1..n`.
- Câu hỏi phải phản ánh mọi cập nhật đã xuất hiện trước nó, không gồm cập nhật tương lai.

Đầu vào gồm `n Q`, tiếp theo là n phần tử và Q thao tác. Chỉ các loại 2,3 tạo đầu ra.

```text
Input
5 9
2 1 3 0 4
2 1 5
1 2 4 3
2 2 5
3 3
1 1 5 -2
2 1 3
1 5 5 5
2 4 5
3 1

Output
10
17
6
6
8
0
```

Sau cập nhật thứ hai, tức trừ 2 trên toàn mảng, dữ liệu là `[0,2,4,1,2]`. Cập nhật đơn tại vị trí 5 làm nó thành `[0,2,4,1,7]`, nên tổng `[4,5]` bằng 8.

## 11. Chương trình C++17 đầy đủ

```cpp
#include <iostream>
#include <vector>
using namespace std;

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

    long long prefix(int position) const {
        // Hop dong: 0 <= position <= n.
        long long result = 0;
        for (int i = position; i > 0; i -= i & -i) {
            result += tree[i];
        }
        return result;
    }
};

class RangeAddRangeSum {
private:
    int n;
    Fenwick first;
    Fenwick weighted;

    void addCoefficient(int position, long long delta) {
        // position co the la n+1: he so nay nam ngoai moi truy van.
        if (position > n) {
            return;
        }
        first.add(position, delta);
        weighted.add(position, delta * (position - 1));
    }

public:
    explicit RangeAddRangeSum(int size)
        : n(size), first(size), weighted(size) {}

    void rangeAdd(int left, int right, long long delta) {
        // Hop dong: 1 <= left <= right <= n.
        addCoefficient(left, delta);
        addCoefficient(right + 1, -delta);
    }

    long long prefixSum(int right) const {
        // Cho phep right = 0.
        return first.prefix(right) * right - weighted.prefix(right);
    }

    long long rangeSum(int left, int right) const {
        return prefixSum(right) - prefixSum(left - 1);
    }

    long long pointValue(int position) const {
        // Tong tien to cua mang hieu chinh la a[position].
        return first.prefix(position);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    RangeAddRangeSum data(n);

    for (int i = 1; i <= n; ++i) {
        long long value;
        cin >> value;
        data.rangeAdd(i, i, value);
    }

    for (int query = 0; query < q; ++query) {
        int type;
        cin >> type;
        if (type == 1) {
            int left, right;
            long long delta;
            cin >> left >> right >> delta;
            data.rangeAdd(left, right, delta);
        } else if (type == 2) {
            int left, right;
            cin >> left >> right;
            cout << data.rangeSum(left, right) << '\n';
        } else if (type == 3) {
            int position;
            cin >> position;
            cout << data.pointValue(position) << '\n';
        }
    }
    return 0;
}
```

### Các hợp đồng chỉ số được ghép như thế nào?

Mỗi lời gọi cập nhật đoạn có left>=1, nên hệ số đầu không bao giờ nằm ở 0. Hệ số cuối nằm tại right+1>=2. Nếu nó bằng n+1, hàm bao ngoài bỏ qua; không gọi add với một chỉ số ngoài miền.

Hàm rangeSum tại left=1 dùng prefixSum(0). Hai cây trả tổng rỗng bằng 0, công thức ngoài cũng trả 0.

Bỏ hệ số tại n+1 chỉ đúng vì miền truy vấn kết thúc ở n. Nếu một cấu trúc khác mở rộng miền và hỏi vị trí n+1 về sau, không được dùng dữ liệu đã bỏ như thể trước đó đã lưu hệ số kết thúc.

### Giá trị tại một điểm dùng cây nào?

Cây first biểu diễn d. Vì thế `first.prefix(position)` là a[position]. Nó không phải tổng tiền tố của a.

Một cách tương đương nhưng nhiều truy vấn cây hơn là `rangeSum(position,position)`. Hai cách phải cho cùng kết quả, giúp kiểm tra giao diện trên dữ liệu nhỏ.

Không đọc `tree[position]` làm a[position]. Một ô nội bộ Fenwick là tổng của một khối hệ số; ý nghĩa khác kết quả prefix lẫn giá trị điểm.

## 12. Chứng minh thuật toán giữ đúng mọi thao tác

Bất biến sau mỗi thao tác:

1. First là Fenwick của mảng hiệu hiện tại d.
2. Weighted là Fenwick của dãy `(i-1)d_i`.
3. Mảng a được suy lại bởi tổng tiền tố d, đúng với dữ liệu của đề.

Ban đầu hai cây rỗng biểu diễn mảng toàn 0. Mỗi cập nhật đơn trong khởi tạo tạo đúng a[i] ở vị trí i, nên sau khi đọc xong, bất biến đúng với mảng ban đầu.

Một cập nhật đoạn chỉ thay d tại l và r+1. Hàm addCoefficient đồng thời thay đúng hai dãy mà hai cây biểu diễn. Các phần tử bên trong đoạn tăng đúng v, bên ngoài giữ nguyên. Bất biến tiếp tục đúng.

Với truy vấn điểm, tổng tiền tố d trả đúng a_p. Với truy vấn tổng, phép đổi thứ tự tổng đã chứng minh `P(x)=x*S1(x)-S2(x)`. Lấy hiệu hai tiền tố trả đúng tổng đoạn.

Các truy vấn không sửa dữ liệu, nên không ảnh hưởng bất biến. Quy nạp theo dãy thao tác cho tất cả đầu ra đúng theo thời điểm.

Chứng minh gồm cả phép biến đổi toán học và việc hai cây được cập nhật đồng bộ. Chỉ biết từng Fenwick hoạt động đúng chưa đủ nếu hệ số của weighted bị viết sai.
## 13. Phân tích thời gian và bộ nhớ

Mỗi cập nhật đoạn gọi `addCoefficient` nhiều nhất hai lần. Mỗi lần chạm hai cây, mỗi cây đi qua `O(log(n+1))` nút. Mỗi truy vấn tổng gọi hai prefix, mỗi prefix đọc hai cây; truy vấn điểm chỉ đọc cây first.

Vì vậy:

- Cập nhật đoạn: `O(log(n+1))`.
- Truy vấn điểm: `O(log(n+1))`.
- Truy vấn tổng đoạn: `O(log(n+1))` với một hệ số hằng lớn hơn.
- Khởi tạo n phần tử bằng n cập nhật đơn: `O(n log(n+1))`.
- Toàn bộ Q thao tác: `O((n+Q)log(n+1))` theo cách khởi tạo của mã.
- Bộ nhớ: hai cây, `O(n)`.

Nếu dùng cách dựng Fenwick tuyến tính từ mảng hiệu, khởi tạo có thể giảm còn `O(n)`, còn cận các thao tác sau không đổi. Không ghi toàn bộ chương trình là `O(Q log n)` nếu mã còn chạy n cập nhật cho dữ liệu ban đầu.

Với `n=200000`, mỗi cây có `200001` ô `long long`; dữ liệu của hai cây khoảng `3.2` MB theo phép tính 8 byte mỗi ô, chưa tính vector và quản lý chương trình. Đây là ước lượng dữ liệu số, không phải đo toàn bộ heap hoặc runtime.

### Số bước trong vòng for

`i += i & -i` luôn tăng i với chỉ số dương; `i -= i & -i` luôn giảm i khi i>0. Nếu vô tình gọi add với position=0, lowbit bằng 0 và vòng tăng không tiến. Hợp đồng chỉ số 1-based là một phần bảo đảm vòng lặp kết thúc.

### Không có cận O(1) nhờ hai cây

Hai Fenwick giảm mỗi tổng đoạn từ O(n) xuống O(log n), nhưng không biến phép cộng đoạn thành một cập nhật hằng số; vẫn có hai điểm hiệu cần sửa và các đường Fenwick cần đi qua.

Nếu chỉ có một lần cập nhật cuối rồi một lần truy vấn, mảng hiệu thường có thể đơn giản hơn. Cấu trúc động chỉ có lợi khi cần xen kẽ nhiều thao tác.

## 14. Đối chiếu với phiên bản trực tiếp trên mảng nhỏ

Với n nhỏ, giữ một vector `direct` hiện tại:

- Cập nhật loại 1: lặp i từ l tới r, `direct[i]+=v`.
- Truy vấn điểm: đọc `direct[p]`.
- Truy vấn tổng: lặp i từ l tới r và cộng.

Cách này tốn O(n) cho cập nhật hoặc truy vấn, nhưng logic rõ và độc lập với mảng hiệu. Sau mỗi thao tác, so kết quả yêu cầu với hai Fenwick.

Một bộ sinh toàn diện nhỏ có thể thử:

- `n` từ 1 tới 6.
- Giá trị ban đầu trong `{-2,-1,0,1,2}`.
- Đoạn `[l,r]` mọi đầu mút hợp lệ.
- Lượng cập nhật trong `{-2,-1,0,1,2}`.
- Truy vấn điểm và tổng xen kẽ.

Để phát hiện lỗi n+1, phải tạo cập nhật có `r=n`. Để phát hiện lỗi prefix trái, phải tạo truy vấn với `l=1`. Để phát hiện số âm trong hệ số, cập nhật cả lượng âm và dương trên các đoạn giao nhau.

### So từng trạng thái chứ không chỉ đầu ra cuối

Sau mỗi cập nhật, so toàn bộ vector `direct` với các giá trị điểm `pointValue(i)` của Fenwick cho i=1..n. Nếu sai, chỉ số đầu tiên khác nhau cho biết một trong hai điểm hiệu hoặc phép nhân weighted bắt đầu sai.

Sau mỗi truy vấn tổng, có thể so thêm:

\[
rangeSum(l,r)=prefixSum(r)-prefixSum(l-1)
\]

với vòng cộng trực tiếp. Một hệ số weighted sai có thể vẫn cho giá trị điểm đúng, nên cần kiểm tra tổng đoạn riêng.

Không dùng chính công thức hai Fenwick trong bộ đối chiếu direct. Nếu cả hai bên cùng có lỗi `r+1`, việc so sánh không phát hiện được.

## 15. Ca kiểm tra biên và phản ví dụ lỗi đầu mút

Mỗi hàng là một trường hợp độc lập.

| Dữ liệu | Thao tác | Kết quả cần có | Lỗi được đánh vào |
|---|---|---:|---|
| `[5]` | sum(1,1) | 5 | Một phần tử |
| `[5]` | add(1,1,-5), point(1) | 0 | Cập nhật đoạn toàn mảng |
| `[0,0,0]` | add(1,3,2), sum(1,3) | 6 | Cập nhật r=n, bỏ qua n+1 |
| `[1,2,3]` | add(2,2,5), sum(1,3) | 11 | Cập nhật một điểm qua hiệu |
| `[1,2,3]` | add(1,2,-2), sum(1,2) | -1 | Lượng cập nhật âm |
| `[1,2,3,4]` | add(2,4,3), sum(1,4) | 22 | R+1=n+1 |
| `[1,2,3,4]` | add(1,4,-1), point(1), point(4) | 0,3 | Cả hai đầu mút |
| `[0,0,0]` | add(2,3,4), sum(1,1), sum(2,3) | 0,8 | Prefix trái và đoạn rỗng ngoài |
| `[2,-1,3]` | add(1,3,-2), sum(1,3) | -2 | Dữ liệu và cập nhật âm |
| `[0,0,0,0,0]` | add(2,4,3), add(3,5,-1), sum(1,5) | 7 | Cập nhật chồng lấn |

Ca cập nhật toàn mảng là nơi dễ làm mất hệ số kết thúc ở n+1. Ca `l=1` kiểm tra prefix rỗng `P(0)`; ca `r=n` kiểm tra điều kiện không gọi add ngoài miền.

### Một phản ví dụ cho trọng số sai

Mảng toàn 0, cập nhật `add(2,4,3`, rồi hỏi tổng toàn mảng. Kết quả đúng là 9.

Nếu ở r+1 dùng trọng số `(r+1)*v=15` thay vì `r*v=12`, hai cây cho:

\[
S_1(5)=0,\quad S_2(5)=3\cdot1-15=-12,
\quad P(5)=60? 
\]

Công thức với x=5 và B2 sai sẽ trả `12`, không phải 9. Một ca hỏi sau đoạn đủ dài giúp nhận ra lệch một lượng đúng bằng v.

Không cần dùng số lớn để phát hiện lỗi này; điều quan trọng là truy vấn vượt đầu phải của đoạn cập nhật.

## 16. Trường hợp modulo và kiểu số khác

Nếu đề yêu cầu số lượng hoặc tổng theo modulo M, có thể lưu tree theo modulo:

```cpp
long long addMod(long long x, long long y, long long mod) {
    x += y;
    x %= mod;
    if (x < 0) {
        x += mod;
    }
    return x;
}
```

Nhưng công thức `x*S1-S2` có phép nhân với x. Phải chuẩn hóa cả tích và hiệu modulo; không dùng một biến có thể lớn tới `n` nhân với số chưa lấy dư nếu nó vượt kiểu.

Nếu đề cần giá trị thật, không lấy modulo trong cây. Dùng kiểu đủ rộng cho:

- Tổng dãy hiện tại.
- Tích `(position-1)*delta` trong weighted.
- Tích `x*S1(x)` khi hỏi prefix.

Với giới hạn phần tử và cập nhật `10^6`, sau Q cập nhật mỗi phần tử có thể có trị tuyệt đối tới khoảng `10^6+Q*10^6`. Tổng toàn mảng cỡ n lần đại lượng đó; cần tính cận theo cả n và Q trước khi chọn long long.

Nếu cận vượt 64 bit, cần số lớn hoặc modulo theo đề. Không kẹp vào `INF` tùy ý: trong bài tổng, thay giá trị thật bằng sentinel sẽ làm sai ngay cả khi phép cộng và trừ không tràn.

## 17. Prefix sum tĩnh và Fenwick động khác nhau ở đâu?

Nếu không có cập nhật, tiền tố tĩnh:

\[
prefix[i+1]=prefix[i]+a[i]
\]

trả tổng đoạn O(1) sau O(n) tiền xử lý và O(n) bộ nhớ. Hai Fenwick không cần thiết.

Nếu có cộng điểm, một Fenwick trên a hỗ trợ:

- `add(p,v)`.
- Tổng tiền tố hoặc tổng đoạn bằng hiệu hai prefix.

Nếu có cộng đoạn và hỏi điểm, một Fenwick trên d là đủ. Nếu cộng đoạn và hỏi tổng, cần hai Fenwick vì một hệ số hiệu ảnh hưởng nhiều phần tử trong mọi prefix sau nó; weighted sửa việc đếm số lần đó.

Bảng lựa chọn:

| Cập nhật | Truy vấn | Cấu trúc thường đủ |
|---|---|---|
| Không có | Tổng đoạn | Prefix sum tĩnh |
| Cộng điểm | Tổng đoạn | Một Fenwick |
| Cộng đoạn | Giá trị một điểm | Một Fenwick trên hiệu |
| Cộng đoạn | Tổng đoạn | Hai Fenwick |
| Gán đoạn | Tổng đoạn | Segment tree lazy hoặc cấu trúc phù hợp khác |

Không dùng hai Fenwick cho phép gán đoạn chỉ bằng cách đổi dấu cập nhật. Gán phá tuyến tính của mảng hiệu theo một cách cần lưu thông tin khác; cộng thêm và gán lại là hai thao tác khác nhau.

## 18. Kiểm tra công thức bằng biến đổi đại số nhỏ

Khi không chắc hệ số weighted, viết ảnh hưởng của một cập nhật đơn `d_p += v` tới `P(x)`:

- Nếu `x<p`, không thấy ảnh hưởng.
- Nếu `x>=p`, một mình hiệu này làm `a_i` tăng v cho mọi `i>=p`, nên P(x) tăng `(x-p+1)v`.

Công thức hai cây với delta tại p cho:

\[
xv-(p-1)v=(x-p+1)v.
\]

Nếu hiệu kết thúc tại r+1 mang `-v`, với x>=r+1 nó đóng góp:

\[
-xv+rv=-(x-r)v,
\]

triệt phần vượt sau r và còn đúng `(r-p+1)v` trên đoạn `[p,r]`.

Đây là một cách kiểm tra độc lập ngắn hơn việc mở toàn bộ tổng đôi. Nó cũng chỉ rõ vì sao trọng số r, không phải r+1, xuất hiện ở đầu phải.

### Tích với vị trí 1-based

Nếu đổi sang chỉ số 0-based, mảng hiệu và hệ số weighted có thể viết khác. Ví dụ d[0]=a[0], và hệ số thứ hai có thể dùng `i*d[i]` thay vì `(i-1)d[i]`. Không lấy hệ số của một quy ước ghép với công thức prefix của quy ước kia.

Một ca cập nhật tại vị trí 1 và một ca tại vị trí n giúp phát hiện việc lệch một đơn vị do đổi cơ số chỉ số.

## 19. Quy trình cài đặt và gỡ lỗi

1. Viết rõ mảng nào Fenwick đang lưu: a, d hoặc `(i-1)d`.
2. Chốt đánh số 1-based và công thức tổng đoạn.
3. Viết hàm thêm một hệ số và bảo đảm không gọi add(0) hoặc add(n+1).
4. Suy công thức ảnh hưởng của một cập nhật đơn tới prefix.
5. Viết một lớp Fenwick cơ bản, kiểm tra riêng trên mảng b nhỏ.
6. Tạo hai cây và cập nhật đồng thời cùng một hệ số.
7. So điểm, tổng tiền tố và tổng đoạn với vector trực tiếp trên dữ liệu nhỏ.
8. Thử r= n, l=1, cập nhật âm, cập nhật chồng lấn và truy vấn sau nhiều lần sửa.
9. Tính kiểu số của tích weighted và tổng prefix trước khi dùng giới hạn lớn.

Nếu điểm đúng nhưng tổng đoạn sai, kiểm tra B2 và hệ số r ở điểm kết thúc. Nếu tổng đúng khi r<n nhưng sai khi r=n, kiểm tra điều kiện bỏ hệ số n+1. Nếu chỉ sai sau cập nhật âm, kiểm tra chuẩn hóa modulo hoặc kiểu không dấu ngoài ý muốn.

## 20. Câu hỏi tự kiểm tra

### Câu 1: Một Fenwick trên mảng hiệu trả gì khi gọi prefix(x)?

**Gợi ý giải:** Nó trả một phần tử hiện tại `a[x]`, vì tổng hiệu d[1..x] triệt các phần trung gian. Nó không tự trả tổng `a[1..x]`.

### Câu 2: Vì sao cộng v vào [l,r] chỉ sửa d[l] và d[r+1]?

**Gợi ý giải:** Hiệu tại l bắt đầu tăng, hiệu tại r+1 kết thúc phần tăng; các hiệu bên trong thấy cả hai đầu cùng tăng nên không đổi.

### Câu 3: Trong hai Fenwick, cây thứ hai lưu gì?

**Gợi ý giải:** Nó lưu `(i-1)d[i]` theo quy ước 1-based. Công thức `P(x)=x*S1(x)-S2(x)` loại số lần mỗi hiệu được tính trong tổng tiền tố.

### Câu 4: Cập nhật [l,n] có cần gọi add(n+1,-v) không?

**Gợi ý giải:** Hệ số kết thúc nằm ngoài mọi truy vấn và không cần lưu trong cây kích thước n. Bỏ nó theo điều kiện r+1<=n; nếu một bài mở rộng miền truy vấn, phải mở rộng cách lưu tương ứng.

### Câu 5: Vì sao `add(0,d)` có thể làm vòng lặp không dừng?

**Gợi ý giải:** `lowbit(0)=0`, nên `i += i & -i` vẫn bằng 0. Fenwick dùng chỉ số dương bắt đầu từ 1.

### Câu 6: Vì sao phải so cả điểm và tổng khi đối chiếu?

**Gợi ý giải:** Cây first có thể đúng mảng hiệu nên điểm đúng trong khi cây weighted sai, làm tổng prefix hoặc tổng đoạn sai. Hai loại truy vấn kiểm tra hai phần thông tin khác nhau.

### Câu 7: Có dùng phép biến đổi hai Fenwick cho cập nhật gán đoạn được không?

**Gợi ý giải:** Không chỉ bằng đổi hai đầu hiệu. Gán không phải cộng tuyến tính; cần cấu trúc hoặc trạng thái khác như segment tree lazy theo mô hình bài.

### Câu 8: Kiểu int có đủ nếu từng a[i] và delta đều nằm trong int không?

**Gợi ý giải:** Không nhất thiết. Tích `(i-1)*delta`, tích `x*S1` và tổng sau nhiều cập nhật có thể vượt 32 bit. Chọn kiểu theo các biểu thức trung gian và giới hạn toàn bộ luồng.