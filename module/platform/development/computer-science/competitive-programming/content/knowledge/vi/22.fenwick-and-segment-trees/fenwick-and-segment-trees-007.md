# Kết hợp cộng, gán và các phép biến đổi phù hợp

Khi một bài lập trình thi đấu yêu cầu vừa cộng trên đoạn, vừa gán trên đoạn, khó khăn chính nằm ở thứ tự cập nhật. Cộng 3 rồi gán 5 cho một phần tử cho kết quả 5; gán 5 rồi cộng 3 cho kết quả 8. Một lazy tag chỉ giữ “tổng lượng đã cộng” không còn diễn tả được cả hai trường hợp.

Bài học này xây dựng segment tree trả lời tổng đoạn khi các cập nhật cộng và gán xuất hiện xen kẽ. Từ đó, ta rút ra cách nhận biết những phép biến đổi có thể kết hợp trong lazy propagation, mở rộng sang phép nhân, đảo bit và một số loại dữ liệu tổng hợp khác. Mục tiêu là chọn được trạng thái nút, viết đúng phép hợp thành, phân tích giới hạn số và tự tạo ca kiểm thử trước khi nộp lên hệ thống chấm.

## 1. Bài toán và quy ước làm việc

Cho mảng số nguyên A có n phần tử, đánh số từ 0 đến n − 1. Cần xử lý các lệnh:

| Lệnh | Tác động hoặc kết quả |
|---|---|
| `ADD l r d` | Cộng d vào mọi A[i] với l ≤ i < r |
| `SET l r c` | Gán mọi A[i] với l ≤ i < r bằng c |
| `SUM l r` | In tổng A[l] + A[l+1] + … + A[r−1] |

Toàn bài dùng đoạn nửa mở [l, r). Độ dài đoạn là r − l, hai đoạn con của [l, r) là [l, m) và [m, r). Khi l = r, đoạn rỗng: cập nhật không làm gì và tổng bằng 0.

Bài toán minh họa có ràng buộc:

- 1 ≤ n ≤ 200 000; 0 ≤ q ≤ 200 000.
- 0 ≤ l ≤ r ≤ n trong mọi lệnh.
- Giá trị ban đầu, số được gán và lượng cộng đều nằm trong [−10^6, 10^6].
- Các lệnh được thực hiện theo đúng thứ tự xuất hiện trong đầu vào.

Cập nhật từng phần tử mất O(n) cho một đoạn dài, nên q lần có thể tốn O(nq). Lazy segment tree cho phép giữ kết quả của cả một đoạn và trì hoãn việc cập nhật các nút con. Với trạng thái và lazy tag kích thước cố định trong bài này, mỗi lệnh tốn O(log n), sau O(n) thời gian xây dựng.

Fenwick tree thường rất gọn cho các biến thể cộng và tổng. Khi thêm phép gán trên đoạn, một phép gán có thể xóa tác động của nhiều phép cộng trước đó trên đúng phần giao nhau. Vì vậy, không thể chỉ thêm một lượng cộng cố định vào công thức Fenwick cộng đoạn rồi coi phép gán đã được xử lý. Segment tree có lazy tag biểu diễn thứ tự biến đổi là một lựa chọn trực tiếp cho bài toán đang xét.

## 2. Dữ liệu ở một nút và ý nghĩa của lazy tag

Một nút quản lý đoạn [l, r), có độ dài len = r − l. Trước hết, lưu:

~~~text
sum = tổng hiện tại của các phần tử trong đoạn
~~~

Nếu cộng d vào toàn đoạn:

~~~text
sum mới = sum cũ + d * len
~~~

Nếu gán c cho toàn đoạn:

~~~text
sum mới = c * len
~~~

Hai công thức đều chỉ mất O(1). Do đó, khi một cập nhật phủ kín đoạn của nút, ta có thể sửa ngay tổng của nút mà chưa đi đến từng phần tử.

Lazy tag ghi phép biến đổi đã được tính vào tổng của nút nhưng có thể chưa được chuyển xuống các nút con. Nó không phải một cập nhật “chưa được tính ở đâu cả”.

Bất biến cần nhớ:

1. Tổng của một nút đã phản ánh mọi cập nhật được đưa đến nút đó.
2. Nếu nút còn tag chờ đẩy, tổng của hai nút con có thể chưa phản ánh tag ấy.
3. Trước khi đi xuống một phần của đoạn, phải đẩy tag của nút xuống hai con.
4. Sau khi sửa các con, gộp tổng của chúng để tính lại tổng của cha.

Một nút nằm bên dưới tổ tiên còn tag chờ đẩy có thể chưa phản ánh cập nhật của tổ tiên. Điều đó được cho phép, vì mọi đường đi xuống nút ấy đều phải xử lý các tag trên đường đi trước.

Cách trì hoãn cập nhật ở nút phủ kín rồi đẩy trước khi đi sâu được trình bày trong phần cập nhật đoạn của [cp-algorithms: Segment Tree](https://cp-algorithms.com/data_structures/segment_tree.html#range-updates-lazy-propagation). Trong phần còn lại, ta tập trung vào cách kết hợp nhiều loại cập nhật trong cùng một tag.

## 3. Biểu diễn cộng và gán bằng một dạng hàm

### 3.1. Phép biến đổi affine

Xét một phần tử có giá trị x. Dùng hàm:

~~~text
f(x) = a * x + b
~~~

Một tag là cặp (a, b).

| Phép toán | Tag (a, b) | Giải thích |
|---|---|---|
| Không thay đổi | (1, 0) | 1*x + 0 = x |
| Cộng d | (1, d) | x + d |
| Gán c | (0, c) | 0*x + c = c |

Phép gán không cần một nhánh đặc biệt trong công thức áp dụng. Nó là trường hợp a = 0, tức giá trị cũ bị loại bỏ.

Ví dụ:

~~~text
ADD 7  -> (1, 7)
SET 4  -> (0, 4)
SET 0  -> (0, 0)
ID     -> (1, 0)
~~~

Tag (0, 0) là phép gán bằng 0, khác hoàn toàn tag đơn vị (1, 0). Không được dùng “b = 0” làm dấu hiệu không có cập nhật, vì cả hai tag trên đều có b = 0.

### 3.2. Áp dụng tag lên tổng

Đoạn có các phần tử x1, x2, …, xlen và tổng S. Sau khi áp dụng cùng f cho mọi phần tử:

~~~text
S mới
= (a*x1 + b) + (a*x2 + b) + … + (a*xlen + b)
= a*S + b*len
~~~

Vì vậy:

~~~text
apply((a, b), sum, len) = a*sum + b*len
~~~

Độ dài là thông tin bắt buộc để tính tác động của b. Trong một segment tree tổng quát, có thể lưu trạng thái `(sum, len)`. Trong chương trình đệ quy của bài này, len được suy ra từ [l, r), nên không phải lưu lại trong mảng nút.

Nếu chỉ có tổng mà không biết độ dài, hai đoạn [5] và [2, 3] cùng có tổng 5 nhưng sau khi cộng 1, tổng của chúng lần lượt là 6 và 7. Cùng một tổng cũ không đủ để suy ra tổng mới.

### 3.3. Hợp thành tag theo thời gian

Giả sử một nút đã có tag cũ:

~~~text
g(x) = ag*x + bg
~~~

Sau đó, một cập nhật mới được áp dụng:

~~~text
f(x) = af*x + bf
~~~

Phần tử phải trải qua g trước rồi f. Tag thay thế là f ∘ g:

~~~text
f(g(x))
= af*(ag*x + bg) + bf
= (af*ag)*x + (af*bg + bf)
~~~

Ta chọn quy ước rõ ràng:

~~~text
compose(newer, older) = newer sau older

compose((af, bf), (ag, bg))
    = (af*ag, af*bg + bf)
~~~

Trong code, khi tag mới đến một nút:

~~~text
lazy[node] = compose(newTag, lazy[node])
~~~

Tên tham số là một phần của cách phòng lỗi. Chỉ viết `combine(a, b)` mà không xác định tag nào xảy ra trước khiến công thức rất dễ bị đảo.

Hợp thành hàm có tính kết hợp, nên nhiều cập nhật có thể được gộp dần vào một tag. Nó không có tính giao hoán nói chung: đổi thứ tự hai cập nhật có thể đổi kết quả.

### 3.4. Bảng bốn trường hợp cộng và gán

Trong bảng sau, cột “cũ” xảy ra trước, cột “mới” xảy ra sau:

| Cập nhật cũ | Cập nhật mới | Phép biến đổi tương đương |
|---|---|---|
| ADD u | ADD v | ADD (u + v) |
| SET u | ADD v | SET (u + v) |
| ADD u | SET v | SET v |
| SET u | SET v | SET v |

Ví dụ, cũ là SET 5, mới là ADD 3:

~~~text
g = (0, 5)
f = (1, 3)

compose(f, g)
= (1*0, 1*5 + 3)
= (0, 8)
~~~

Nếu đảo thứ tự, cũ là ADD 3, mới là SET 5:

~~~text
g = (1, 3)
f = (0, 5)

compose(f, g)
= (0*1, 0*3 + 5)
= (0, 5)
~~~

Phép gán mới loại bỏ toàn bộ lịch sử trước nó trên cùng đoạn. Phép cộng mới vẫn phải được thực hiện sau giá trị đã gán.

## 4. Hợp đồng để lazy propagation hoạt động

Có hai phép kết hợp khác nhau trong một lazy segment tree:

- `merge(left, right)` gộp dữ liệu của hai đoạn kề nhau theo vị trí.
- `compose(newer, older)` gộp các cập nhật theo thời gian.

Với tổng đoạn, merge là phép cộng nên đổi thứ tự hai tổng không làm thay đổi kết quả. Điều đó không cho phép đổi thứ tự tag. Nếu truy vấn là ghép chuỗi hoặc nhân ma trận, cả thứ tự trái–phải của merge cũng có thể quan trọng.

Một thiết kế lazy thông thường cần các điều kiện sau:

1. Dữ liệu tổng hợp có phép merge kết hợp và một trạng thái rỗng.
2. Có tag đơn vị biểu diễn không cập nhật.
3. Hợp thành hai tag vẫn tạo ra một tag thuộc dạng đang lưu.
4. Áp dụng tag lên dữ liệu của nút tính được trong thời gian phù hợp.
5. Áp dụng một tag lên cả đoạn phải tương đương với áp dụng tag lên từng đoạn con rồi merge.

Với `S = (sum, len)`:

~~~text
merge((s1, len1), (s2, len2))
    = (s1 + s2, len1 + len2)

empty = (0, 0)

mapping((a, b), (sum, len))
    = (a*sum + b*len, len)

id = (1, 0)
~~~

Ta kiểm tra tính tương thích với merge bằng khai triển:

~~~text
a*(s1+s2) + b*(len1+len2)
= (a*s1 + b*len1) + (a*s2 + b*len2)
~~~

Đoạn rỗng có sum = 0, len = 0 nên vẫn rỗng sau mọi tag. Không gán cho đoạn rỗng tổng bằng c: phép gán c phải tạo tổng c*len, ở đây bằng 0.

Các điều kiện về ánh xạ đơn vị, đóng dưới hợp thành và tương thích với phép gộp là nền tảng của [AtCoder Library: Lazy Segtree](https://atcoder.github.io/ac-library/production/document_en/lazysegtree.html). Tài liệu này cũng dùng quy ước `composition(f, g) = f ∘ g`. Khi dùng một thư viện khác, cần đọc lại quy ước tham số của chính thư viện đó.

## 5. Ba thao tác nội bộ: apply, push và pull

### 5.1. apply: sửa dữ liệu và tích lũy tag

Khi cập nhật phủ kín đoạn của nút:

~~~text
apply(node, len, f):
    sum[node] = f.a * sum[node] + f.b * len
    lazy[node] = compose(f, lazy[node])
~~~

Cần thực hiện cả hai dòng:

- Dòng sửa sum giúp truy vấn toàn đoạn trả kết quả ngay.
- Dòng sửa lazy giữ thông tin để các truy vấn hoặc cập nhật nhỏ hơn sau này tiếp tục đúng.

Chỉ sửa lazy mà không sửa sum sẽ làm truy vấn phủ kín đọc tổng cũ. Chỉ sửa sum mà quên lazy sẽ làm các nút con mất cập nhật khi truy vấn đi sâu.

### 5.2. push: chuyển cùng phép biến đổi xuống hai con

Giả sử nút cha quản lý [l, r), điểm giữa m = (l+r)/2:

~~~text
push(node, l, r):
    nếu là lá hoặc lazy[node] là đơn vị:
        kết thúc

    f = lazy[node]
    apply(con trái, m-l, f)
    apply(con phải, r-m, f)
    lazy[node] = id
~~~

`apply` lên con phải hợp thành tag cha với tag đang có ở con. Không được ghi đè trực tiếp tag của con một cách vô điều kiện.

Vì sao tag cha là cập nhật mới hơn tag đang chờ ở con? Trước một cập nhật chỉ đi vào một phần đoạn cha, chương trình luôn push tag cha trước. Nếu sau đó cha lại giữ một tag phủ kín, tag ấy phát sinh sau trạng thái mà các con đang giữ. Bất biến này cho phép dùng `compose(parentTag, childTag)`.

Cả hai con nhận cùng tag affine vì f(x) không phụ thuộc vị trí. Chúng có thể có độ dài khác nhau, nên phần b*len phải dùng đúng độ dài của từng con. Với n không phải lũy thừa của 2, không được giả định hai độ dài luôn bằng nhau.

### 5.3. pull: gộp tổng sau khi sửa con

Khi tag ở cha đã được đẩy và các con đã được xử lý:

~~~text
sum[node] = sum[leftChild] + sum[rightChild]
~~~

Không pull ngay sau một cập nhật phủ kín rồi quay về. Trong nhánh phủ kín, các con có thể còn cũ; pull lúc đó sẽ ghi đè tổng đúng vừa tính ở cha bằng tổng cũ của con.

Luồng cập nhật chuẩn:

~~~text
không giao nhau -> return
phủ kín        -> apply rồi return
giao một phần  -> push, đệ quy các con, pull
~~~

Luồng truy vấn chuẩn:

~~~text
không giao nhau -> trả 0
phủ kín        -> trả sum[node]
giao một phần  -> push, truy vấn hai con, cộng kết quả
~~~

Sau một truy vấn giao một phần, không bắt buộc pull. Push chỉ chuyển nơi lưu cập nhật mà không đổi tổng logic; truy vấn cũng không thay đổi giá trị phần tử.

## 6. Lần theo một chuỗi cập nhật

Bắt đầu từ:

~~~text
A = [2, 1, 3, 4, 5]
~~~

| Bước | Lệnh | Mảng sau lệnh | Tổng toàn mảng |
|---|---|---|---:|
| Ban đầu | — | [2, 1, 3, 4, 5] | 15 |
| 1 | ADD 1 4 2 | [2, 3, 5, 6, 5] | 21 |
| 2 | SET 2 5 0 | [2, 3, 0, 0, 0] | 5 |
| 3 | ADD 3 5 −1 | [2, 3, 0, −1, −1] | 3 |
| 4 | SET 0 5 4 | [4, 4, 4, 4, 4] | 20 |
| 5 | ADD 1 4 3 | [4, 7, 7, 7, 4] | 29 |

Sau bước 2, một nút phủ kín bởi SET 0 có tổng 0 và tag (0, 0), dù tổng hoặc tag trước đó là gì. Sau bước 3, phần giao với [3, 5) nhận thêm tag (1, −1). Trên một nút được cả hai cập nhật phủ kín, tag tương đương sẽ là:

~~~text
compose((1, -1), (0, 0)) = (0, -1)
~~~

Bước 4 phủ kín toàn mảng, nên có thể xử lý tại gốc. Bước 5 chỉ phủ một phần, vì vậy phải push phép gán 4 xuống trước khi tiếp tục cộng 3.

Một ví dụ nhỏ khác để nhìn thấy nhu cầu push:

~~~text
A = [1, 2, 3, 4]
SET 0 4 10
ADD 0 4 2
SUM 1 2
~~~

Sau hai cập nhật, tổng gốc là 48 và tag gốc tương đương SET 12. Các lá chưa nhất thiết đã nhận giá trị 12. Truy vấn [1, 2) phải đẩy tag trên đường đi để trả 12, thay vì đọc lại giá trị ban đầu 2.

## 7. Chương trình C++17 hoàn chỉnh

Định dạng đầu vào:

~~~text
n q
A[0] A[1] ... A[n-1]
q dòng lệnh ADD, SET hoặc SUM
~~~

Chương trình chỉ hỗ trợ cộng và gán trong ràng buộc ở mục 1. Công thức tag có dạng affine, nhưng giao diện không cung cấp phép nhân tùy ý.

~~~cpp
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace std;
using i64 = long long;

struct Tag {
    i64 a = 1;
    i64 b = 0;
};

// newer duoc thuc hien sau older.
Tag compose(const Tag& newer, const Tag& older) {
    return {
        newer.a * older.a,
        newer.a * older.b + newer.b
    };
}

bool isIdentity(const Tag& tag) {
    return tag.a == 1 && tag.b == 0;
}

class LazySegmentTree {
private:
    int n;
    vector<i64> sum;
    vector<Tag> lazy;

    void build(int node, int l, int r, const vector<i64>& initial) {
        if (r - l == 1) {
            sum[node] = initial[l];
            return;
        }

        int m = l + (r - l) / 2;
        build(node * 2, l, m, initial);
        build(node * 2 + 1, m, r, initial);
        pull(node);
    }

    void pull(int node) {
        sum[node] = sum[node * 2] + sum[node * 2 + 1];
    }

    void applyTag(int node, int len, const Tag& tag) {
        sum[node] = tag.a * sum[node] + tag.b * len;
        lazy[node] = compose(tag, lazy[node]);
    }

    void push(int node, int l, int r) {
        if (r - l == 1 || isIdentity(lazy[node])) {
            return;
        }

        int m = l + (r - l) / 2;
        Tag tag = lazy[node];
        applyTag(node * 2, m - l, tag);
        applyTag(node * 2 + 1, r - m, tag);
        lazy[node] = Tag{};
    }

    void update(int node, int l, int r,
                int ql, int qr, const Tag& tag) {
        if (qr <= l || r <= ql) {
            return;
        }

        if (ql <= l && r <= qr) {
            applyTag(node, r - l, tag);
            return;
        }

        push(node, l, r);
        int m = l + (r - l) / 2;
        update(node * 2, l, m, ql, qr, tag);
        update(node * 2 + 1, m, r, ql, qr, tag);
        pull(node);
    }

    i64 query(int node, int l, int r, int ql, int qr) {
        if (qr <= l || r <= ql) {
            return 0;
        }

        if (ql <= l && r <= qr) {
            return sum[node];
        }

        push(node, l, r);
        int m = l + (r - l) / 2;
        return query(node * 2, l, m, ql, qr)
             + query(node * 2 + 1, m, r, ql, qr);
    }

    void checkRange(int l, int r) const {
        assert(0 <= l && l <= r && r <= n);
    }

public:
    explicit LazySegmentTree(const vector<i64>& initial)
        : n(static_cast<int>(initial.size())),
          sum(4 * initial.size(), 0),
          lazy(4 * initial.size(), Tag{}) {
        assert(n >= 1);
        build(1, 0, n, initial);
    }

    void rangeAdd(int l, int r, i64 delta) {
        checkRange(l, r);
        if (l == r) {
            return;
        }
        update(1, 0, n, l, r, Tag{1, delta});
    }

    void rangeSet(int l, int r, i64 value) {
        checkRange(l, r);
        if (l == r) {
            return;
        }
        update(1, 0, n, l, r, Tag{0, value});
    }

    i64 rangeSum(int l, int r) {
        checkRange(l, r);
        if (l == r) {
            return 0;
        }
        return query(1, 0, n, l, r);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) {
        return 0;
    }

    vector<i64> initial(n);
    for (i64& value : initial) {
        cin >> value;
    }

    LazySegmentTree tree(initial);

    for (int step = 0; step < q; ++step) {
        string operation;
        int l, r;
        cin >> operation >> l >> r;

        if (operation == "ADD") {
            i64 delta;
            cin >> delta;
            tree.rangeAdd(l, r, delta);
        } else if (operation == "SET") {
            i64 value;
            cin >> value;
            tree.rangeSet(l, r, value);
        } else if (operation == "SUM") {
            cout << tree.rangeSum(l, r) << '\n';
        }
    }

    return 0;
}
~~~

Đầu vào minh họa:

~~~text
5 9
2 1 3 4 5
SUM 0 5
ADD 1 4 2
SET 2 5 0
ADD 3 5 -1
SUM 2 5
SET 0 5 4
ADD 1 4 3
SUM 0 5
SUM 2 2
~~~

Đầu ra tương ứng:

~~~text
15
-2
29
0
~~~

Các lệnh cập nhật không in gì. Kết quả −2 là tổng [0, −1, −1] sau ba cập nhật đầu. Truy vấn cuối có l = r, nên kết quả bằng 0.

Hàm `rangeSum` không được khai báo `const`: truy vấn có thể gọi push và thay đổi vị trí lưu các tag. Giá trị logic của mảng vẫn giữ nguyên. Việc biến đổi biểu diễn nội bộ khi đọc không có nghĩa truy vấn đã thực hiện một cập nhật mới.

## 8. Lập luận đúng và độ phức tạp

### 8.1. Vì sao tag gộp giữ nguyên tác dụng?

Mỗi tag biểu diễn một hàm trên từng phần tử. Công thức compose được suy ra trực tiếp từ f(g(x)), nên thay hai tag liên tiếp bằng một tag hợp thành không thay đổi giá trị sau cùng.

Công thức cập nhật tổng được suy ra từ tổng của a*x+b trên mọi phần tử. Vì thế, applyTag sửa đúng tổng của đoạn mà không cần đọc từng lá.

Khi push, cùng phép biến đổi được chuyển xuống cả hai con. Mỗi con cập nhật đúng tổng và hợp thành đúng lịch sử của nó. Tổng logic của đoạn cha được bảo toàn; chỉ nơi lưu thông tin trì hoãn thay đổi.

### 8.2. Vì sao cập nhật và truy vấn đúng?

Xét cập nhật trên một nút:

- Nếu không giao nhau, đoạn nút không có phần tử nào cần sửa.
- Nếu được phủ kín, applyTag sửa đúng toàn đoạn và ghi đủ thông tin cho các lần đi xuống.
- Nếu chỉ giao một phần, push làm các con nhận đủ cập nhật từ cha. Hai lời gọi đệ quy xử lý phần giao ở từng con; pull cộng hai tổng đúng thành tổng đúng của cha.

Xét truy vấn:

- Đoạn không giao nhau đóng góp tổng 0.
- Đoạn được phủ kín có thể trả ngay tổng đang lưu.
- Nếu giao một phần, push bảo đảm các con đủ dữ liệu trước khi truy vấn. Hai phần giao không chồng nhau, nên cộng kết quả cho đúng tổng cần tìm.

Khi xử lý một nút qua đệ quy, các tag tổ tiên cần thiết đã được đẩy trên đường đi. Đây là lý do có thể dùng tổng tại nút được phủ kín mà không phải ép toàn bộ cây cập nhật đến lá.

### 8.3. Chi phí thời gian và bộ nhớ

Xây cây thăm O(n) nút. Một truy vấn hoặc cập nhật trên một đoạn liên tiếp phân rã thành O(log n) đoạn chuẩn của segment tree; các nút trên đường biên cũng chỉ tạo chi phí O(log n). Tại mỗi nút, merge, apply và compose đều có chi phí O(1).

Do đó:

| Công việc | Chi phí |
|---|---|
| Xây cây | O(n) |
| ADD trên một đoạn | O(log n) |
| SET trên một đoạn | O(log n) |
| SUM trên một đoạn | O(log n) |
| Xử lý q lệnh | O(n + q log n), tính cả xây dựng |
| Bộ nhớ cây | O(n) |
| Độ sâu ngăn xếp đệ quy | O(log n) |

Một cập nhật toàn mảng có thể dừng ngay ở gốc và chỉ tốn O(1). O(log n) là cận cho thao tác tổng quát, không yêu cầu mọi thao tác đều đi xuống cùng số mức.

Mỗi tag chỉ giữ hai số, dù nút đã nhận rất nhiều cập nhật. Đây là tác dụng của tính đóng dưới hợp thành; nếu phải giữ cả danh sách lệnh cũ tại mỗi nút, chi phí trên không còn được bảo đảm.

### 8.4. Kiểu số phải được chọn từ ràng buộc

Với ràng buộc của bài minh họa, sau nhiều nhất q phép cộng, trị tuyệt đối của một phần tử không vượt quá:

~~~text
(q + 1) * 10^6
~~~

Phép gán có thể thay giá trị nền bằng một số trong [−10^6, 10^6], rồi chỉ các phép cộng sau nó tiếp tục tích lũy. Do đó, trị tuyệt đối của tổng một đoạn không vượt quá:

~~~text
n * (q + 1) * 10^6
≤ 200000 * 200001 * 10^6
= 40 000 200 000 000 000
~~~

Cận này nhỏ hơn giới hạn của số nguyên có dấu 64 bit. Trong chương trình, a luôn là 0 hoặc 1; b cũng chỉ tích lũy giá trị gán và các lượng cộng. Các phép tính trong apply và compose nằm trong phạm vi `long long` với ràng buộc đã cho.

Biểu thức `tag.b * len` được tính bằng `long long` vì `tag.b` có kiểu đó. Nếu cả hai toán hạng là `int`, phép nhân có thể tràn trước khi kết quả được gán vào biến 64 bit. Viết `1LL * delta * len` là một cách nâng kiểu khi delta và len vốn là `int`.

Lập luận trên chỉ dành cho cộng và gán có giới hạn đã nêu. Khi bổ sung nhân liên tiếp, trị tuyệt đối có thể tăng theo cấp số nhân; phải phân tích lại cả kết quả lẫn các phép nhân trung gian.


## 9. Cách viết tương đương bằng cờ gán

Nếu muốn mô tả trực tiếp các thao tác của đề, có thể dùng tag:

~~~text
hasSet:   có phép gán đang chờ hay không
setValue: giá trị nền được gán
addValue: lượng cộng sau giá trị nền
~~~

Phải xác định ý nghĩa trước khi viết các nhánh xử lý:

~~~text
Nếu hasSet = false:
    tag(x) = x + addValue

Nếu hasSet = true:
    tag(x) = setValue + addValue
~~~

Với quy ước này:

| Cập nhật mới | Cách sửa tag đang có |
|---|---|
| SET c | hasSet = true, setValue = c, addValue = 0 |
| ADD d | addValue += d |

SET mới phải xóa lượng cộng trước đó. ADD mới được thực hiện sau giá trị nền đã gán, nên chỉ tăng addValue.

Khi áp dụng tag lên tổng:

~~~text
Nếu hasSet:
    sum = (setValue + addValue) * len
Ngược lại:
    sum = sum + addValue * len
~~~

Hợp thành tag mới sau tag cũ:

~~~text
Nếu tag mới có hasSet:
    kết quả là toàn bộ tag mới

Nếu tag mới không có hasSet:
    giữ trạng thái gán của tag cũ
    cộng addValue mới vào addValue cũ
~~~

Nếu tag cha có phép gán, khi push phải thay lịch sử ở con bằng tag cha, bao gồm cả lượng cộng sau phép gán của cha. Nếu tag cha chỉ cộng, lượng cộng ấy phải nối vào sau tag của con.

Ví dụ:

~~~text
tag cũ: hasSet=true, setValue=4, addValue=3
ý nghĩa: mọi giá trị trở thành 7

tag mới: chỉ ADD -2
tag gộp: hasSet=true, setValue=4, addValue=1
ý nghĩa: mọi giá trị trở thành 5
~~~

Một cách biểu diễn khác có thể cộng thẳng vào setValue khi đã có hasSet. Cách đó cũng hợp lệ nếu luôn duy trì một ý nghĩa nhất quán. Không trộn công thức của hai cách biểu diễn trong cùng một chương trình.

Mối liên hệ với affine rất rõ:

~~~text
hasSet=false -> (a, b) = (1, addValue)
hasSet=true  -> (a, b) = (0, setValue + addValue)
~~~

Cờ hasSet không thể được thay bằng điều kiện `setValue != 0`. Gán bằng 0 là một cập nhật hợp lệ. Cũng không nên chọn một số âm làm dấu hiệu “không gán” khi đề cho phép giá trị âm. Cờ riêng hoặc tag affine tránh được việc đánh đồng dữ liệu với trạng thái điều khiển.

## 10. Mở rộng sang phép nhân và affine tổng quát

### 10.1. Ba phép toán trong cùng một họ tag

Nếu thêm lệnh `MUL l r k`, tức nhân mọi phần tử trong đoạn với k, tag tương ứng là:

~~~text
MUL k -> (k, 0)
~~~

Cộng, gán và nhân đều nằm trong cùng dạng:

~~~text
ADD d -> (1, d)
SET c -> (0, c)
MUL k -> (k, 0)
~~~

Công thức cập nhật tổng và hợp thành không đổi:

~~~text
sum mới = a*sum cũ + b*len

compose(newer, older)
= (newer.a * older.a,
   newer.a * older.b + newer.b)
~~~

Nhưng thứ tự vẫn quan trọng:

~~~text
ADD 3 rồi MUL 2:
    2*(x+3) = 2*x + 6
    tag (2, 6)

MUL 2 rồi ADD 3:
    2*x + 3
    tag (2, 3)
~~~

Một phép gán phía sau cũng xóa lịch sử nhân:

~~~text
MUL 100 rồi SET 7 -> (0, 7)
~~~

Gán trước rồi nhân lại sửa giá trị được gán:

~~~text
SET 7 rồi MUL -2 -> (0, -14)
~~~

Tính đóng của tag không đồng nghĩa với an toàn số học. Chẳng hạn, nhân 2 liên tục làm giá trị tăng rất nhanh. Trước khi thêm lệnh MUL vào chương trình, cần xác định đề yêu cầu số nguyên chính xác, số lớn hay phần dư theo modulo; sau đó chọn biểu diễn số phù hợp.

### 10.2. Biến thể tính tổng theo modulo

Nếu đề yêu cầu kết quả modulo M, các hệ số, tổng và phép hợp thành đều được tính trong modulo ấy. Phép cộng và nhân vẫn giữ các đẳng thức cần thiết cho lazy propagation. Không cần M nguyên tố nếu chỉ dùng cộng, nhân và gán.

Các thành phần phải được thay đồng bộ:

~~~text
merge:
    (sumLeft + sumRight) mod M

mapping:
    (a*sum + b*(len mod M)) mod M

composition:
    (af*ag mod M, (af*bg + bf) mod M)

identity:
    (1, 0), với M >= 2
~~~

Độ dài thật của đoạn vẫn được dùng để chia cây và xác định chỉ số. Chỉ khi đưa len vào phép tính phần dư mới dùng len mod M.

Nếu đầu vào có số âm, chuẩn hóa trước khi lưu:

~~~cpp
i64 normalize(i64 value, i64 mod) {
    value %= mod;
    if (value < 0) {
        value += mod;
    }
    return value;
}
~~~

Ví dụ với M = 1 000 000 007, nếu mỗi toán hạng đã nằm trong [0, M−1], tích của hai toán hạng vẫn vừa trong `long long`. Khi gộp nhiều tích, có thể lấy modulo từng tích rồi cộng phần dư để giữ cận trung gian rõ ràng.

Nếu M lớn hơn hoặc công thức chứa tích của nhiều thừa số, phải kiểm tra lại phép nhân trung gian. Một trình biên dịch hỗ trợ `__int128` có thể dùng kiểu đó để nhân trước khi lấy modulo; với môi trường khác, cần một cách nhân modulo phù hợp.

Không thể giữ nguyên toàn bộ code tổng nguyên rồi chỉ lấy modulo lúc in. Các tag đã có thể tràn từ trước, và mọi phép merge, apply, compose phải nhất quán với biểu diễn đã chọn.

Tổng theo modulo cũng không cung cấp thứ tự của các số nguyên ban đầu. Không dùng phần dư để suy ra min, max hoặc so sánh lớn bé của dữ liệu chưa lấy modulo.

## 11. Những phép biến đổi nào phù hợp với dữ liệu ở nút?

Câu hỏi cần trả lời là: “Từ thông tin hiện có ở một nút, có tính được thông tin sau cập nhật mà không đi xuống con hay không?”

Một cập nhật có công thức gọn trên từng phần tử chưa chắc có công thức gọn trên dữ liệu tổng hợp đã chọn.

### 11.1. Min và max khi cập nhật affine

Nếu nút giữ cả min và max, một phép affine trên số nguyên có thể được xử lý như sau với đoạn không rỗng.

Khi a ≥ 0, thứ tự được giữ:

~~~text
min mới = a*min cũ + b
max mới = a*max cũ + b
~~~

Khi a < 0, thứ tự đảo ngược:

~~~text
min mới = a*max cũ + b
max mới = a*min cũ + b
~~~

Phải đọc cả hai giá trị cũ trước khi ghi giá trị mới. Nếu sửa min rồi dùng min đã sửa để tính max, công thức sẽ sai.

Ví dụ:

~~~text
đoạn: [2, 5]
f(x) = -2*x + 3
đoạn mới: [-1, -7]

min mới = -2*5 + 3 = -7
max mới = -2*2 + 3 = -1
~~~

Nếu chỉ lưu min, phép nhân âm không thể được xử lý từ min cũ: hai đoạn [1, 3] và [1, 10] cùng có min 1, nhưng sau phép đổi dấu, min mới lần lượt là −3 và −10.

Với a = 0, mọi phần tử của đoạn không rỗng bằng b, nên min và max đều bằng b. Đối với trạng thái rỗng, cần giữ dấu hiệu rỗng hoặc len = 0 và xử lý riêng. Không nhân trực tiếp một giá trị vô cực giả lập bằng hệ số 0 hoặc số âm rồi coi đó là kết quả hợp lệ.

### 11.2. Tổng bình phương khi cập nhật affine

Nếu truy vấn yêu cầu tổng bình phương, chỉ lưu tổng là chưa đủ. Có thể lưu:

~~~text
sum       = tổng x
squareSum = tổng x*x
len       = số phần tử
~~~

Với x mới = a*x+b:

~~~text
(a*x+b)^2 = a^2*x^2 + 2*a*b*x + b^2
~~~

Suy ra:

~~~text
sum mới
    = a*sum cũ + b*len

squareSum mới
    = a^2*squareSum cũ
      + 2*a*b*sum cũ
      + b^2*len
~~~

Hai công thức phải dùng cùng trạng thái cũ:

~~~text
oldSum = sum
oldSquareSum = squareSum

sum = a*oldSum + b*len
squareSum = a*a*oldSquareSum
          + 2*a*b*oldSum
          + b*b*len
~~~

Đây là mã giả đại số, chưa chỉ định kiểu số. Tổng bình phương và các tích trung gian có thể lớn hơn tổng thông thường rất nhiều; cần phân tích riêng hoặc thực hiện toàn bộ phép tính trong modulo theo đề.

Phép merge cộng riêng từng trường sum, squareSum, len. Tag vẫn là (a, b), vì phép biến đổi trên từng phần tử không thay đổi; chỉ dữ liệu tổng hợp ở nút phong phú hơn.

### 11.3. Đảo bit trên một đoạn nhị phân

Với mảng chỉ gồm 0 và 1, nếu truy vấn đếm số bit 1, nút chỉ cần:

~~~text
ones = số lượng bit 1
len  = độ dài đoạn
~~~

Đảo mọi bit làm:

~~~text
ones mới = len - ones
~~~

Tag chỉ cần một cờ flip:

~~~text
false -> không đảo
true  -> đảo một lần
~~~

Hai lần đảo liên tiếp triệt tiêu nhau. Hợp thành dùng XOR:

~~~text
flip gộp = flip mới XOR flip cũ
~~~

Đây là một ví dụ khác của tính đóng dưới hợp thành. Không cần giữ số lần đảo không giới hạn; chỉ cần tính chẵn lẻ của số lần đảo.

Nếu bài còn có gán 0 và gán 1, phải thiết kế thêm các trường hợp hợp thành. Có thể biểu diễn bốn hàm trên bit: giữ nguyên x, đảo 1−x, gán 0, gán 1; không thể chỉ giữ một cờ flip để bao quát cả phép gán.

### 11.4. Cập nhật phụ thuộc chỉ số

Giả sử cập nhật dùng chỉ số toàn cục i:

~~~text
A[i] <- a*A[i] + c*i + d
~~~

Để cập nhật tổng đoạn trong O(1), cần biết thêm:

~~~text
indexSum = tổng các chỉ số i trong đoạn
~~~

Khi đó:

~~~text
sum mới = a*sum cũ + c*indexSum + d*len
~~~

indexSum không đổi theo giá trị phần tử. Có thể tính từ hai biên đoạn hoặc lưu như một phần của dữ liệu nút.

Tag trở thành (a, c, d). Nếu tag cũ là (ag, cg, dg), tag mới là (af, cf, df), ta có:

~~~text
a gộp = af*ag
c gộp = af*cg + cf
d gộp = af*dg + df
~~~

Lý do là cập nhật mới nhân toàn bộ kết quả cũ với af rồi cộng thêm cf*i+df. Tương tự trường hợp affine đơn giản, chỉ số của phần tử không bị thay đổi.

Nếu đề mô tả cấp số cộng bắt đầu từ đầu đoạn cập nhật, cần đổi biểu thức đó về chỉ số toàn cục trước khi tạo tag. Không được dùng chỉ số cục bộ của mỗi nút một cách độc lập, vì cùng một phần tử phải nhận đúng cùng lượng cập nhật khi đoạn bị chia nhỏ.

### 11.5. Phản ví dụ: chmin với chỉ tổng và độ dài

Xét cập nhật:

~~~text
A[i] <- min(A[i], c)
~~~

Hai đoạn:

~~~text
B = [0, 10]
C = [5, 5]
~~~

cùng có sum = 10 và len = 2. Với c = 6:

~~~text
B mới = [0, 6], tổng 6
C mới = [5, 5], tổng 10
~~~

Nếu dữ liệu nút chỉ là (sum, len), hai trạng thái đầu vào giống nhau nhưng kết quả cần khác nhau. Vì thế, không tồn tại hàm mapping chỉ từ c, sum và len có thể xử lý đúng cả hai.

Có thể bổ sung thông tin và dùng một thuật toán chuyên biệt, chẳng hạn họ kỹ thuật segment tree beats trong các bài thích hợp. Tuy nhiên, không được kết luận rằng chỉ thêm một tag chmin là mọi cập nhật sẽ có cận O(log n) như cây affine ở trên.

Tương tự, đảo thứ tự phần tử của một đoạn không chỉ là áp dụng cùng một hàm độc lập lên từng giá trị. Khi đề thay đổi vị trí phần tử hoặc ranh giới các nhóm, cần phân tích lại cấu trúc dữ liệu thay vì dùng nguyên mẫu lazy trên các đoạn chỉ số cố định.

## 12. Cách tự tạo ca kiểm thử

Phần này mô tả cách người học kiểm tra lời giải của mình. Một chương trình chạy đúng ví dụ đề chưa đủ để kết luận phép hợp thành và cơ chế push đã đúng.

### 12.1. Kiểm tra trực tiếp thứ tự các loại cập nhật

Dùng một phần tử ban đầu bằng 9:

| Cập nhật thứ nhất | Cập nhật thứ hai | Kết quả cuối |
|---|---|---:|
| ADD 2 | ADD 3 | 14 |
| SET 2 | ADD 3 | 5 |
| ADD 2 | SET 3 | 3 |
| SET 2 | SET 3 | 3 |

Ca một phần tử giúp tách lỗi compose khỏi lỗi chia đoạn. Sau đó phải kiểm tra lại trên đoạn có nhiều phần tử để ép chương trình đi qua push và pull.

Ca gán 0:

~~~text
A = [9]
SET 0 1 0
ADD 0 1 -4
SUM 0 1 -> -4
~~~

Nếu code coi giá trị gán 0 là “không có tag”, ca này có thể làm lộ lỗi. Để bắt lỗi khi đẩy xuống con, dùng thêm n > 1 và truy vấn một phần sau phép gán toàn mảng.

### 12.2. Kiểm tra cấu trúc đoạn

Nên có đủ các dạng:

- n = 1, n = 2 và n = 3.
- n ngay trước và ngay sau lũy thừa của 2, chẳng hạn 7 và 9.
- Cập nhật toàn mảng rồi truy vấn một điểm.
- Cập nhật một điểm rồi truy vấn toàn mảng.
- Hai đoạn rời nhau, hai đoạn chạm biên, hai đoạn lồng nhau.
- Hai đoạn giao nhau nhưng không chứa nhau.
- Cập nhật đoạn rỗng và truy vấn đoạn rỗng.
- Đoạn bắt đầu ở 0 hoặc kết thúc ở n.

Đặc biệt, n lẻ giúp phát hiện lỗi dùng cùng độ dài cho hai con. Với [0, 3), độ dài hai con là 1 và 2 theo cách chia trong chương trình.

Một chuỗi nhỏ có thể tính tay:

~~~text
A = [1, 2, 3, 4]

SET 0 4 0      -> [0, 0, 0, 0]
ADD 1 4 3      -> [0, 3, 3, 3]
SET 2 3 -2     -> [0, 3, -2, 3]

SUM 0 4        -> 4
SUM 2 3        -> -2
SUM 0 1        -> 0

ADD 0 0 99     -> mảng giữ nguyên
SUM 0 0        -> 0
~~~

### 12.3. So sánh với mảng mô phỏng trực tiếp

Với n nhỏ, giữ thêm một mảng chuẩn:

~~~text
ADD l r d:
    với i từ l đến r-1:
        brute[i] += d

SET l r c:
    với i từ l đến r-1:
        brute[i] = c

SUM l r:
    tính tổng brute[l..r)
    so sánh với segment tree
~~~

Một cách sinh dữ liệu:

1. Chọn n từ 1 đến 20, giá trị ban đầu từ −5 đến 5.
2. Sinh một chuỗi lệnh ngắn, trộn ADD, SET và SUM.
3. Chọn hai biên trong [0, n] rồi sắp xếp để có l ≤ r.
4. Chọn lượng cộng hoặc giá trị gán trong [−5, 5].
5. So sánh mọi kết quả SUM với mô phỏng.
6. Khi sai, lưu seed, mảng ban đầu và tiền tố lệnh ngắn nhất đã gây sai.

Ở kích thước nhỏ, cũng có thể so sánh từng điểm sau mỗi cập nhật. Chi phí cao hơn không đáng ngại trong bộ kiểm tra nhỏ, còn thông tin sai lệch dễ đọc hơn.

Đừng chỉ sinh ngẫu nhiên đều. Nên chủ động tăng tần suất SET 0, cập nhật toàn mảng, đoạn một phần tử và cặp lệnh SET rồi ADD. Các trường hợp này thường chạm đúng những nhánh dễ sai.

### 12.4. Kiểm tra các đẳng thức của thiết kế

Ngoài so sánh đầu ra, có thể kiểm tra riêng các hàm xử lý tag và trạng thái:

~~~text
mapping(id, S) = S

compose(id, f) = f
compose(f, id) = f

mapping(compose(f, g), S)
    = mapping(f, mapping(g, S))

mapping(f, merge(A, B))
    = merge(mapping(f, A), mapping(f, B))

compose(f, compose(g, h))
    = compose(compose(f, g), h)
~~~

Chỉ sinh trạng thái hợp lệ: len không âm; trạng thái rỗng có sum = 0; min, max hoặc squareSum nếu có phải tương ứng với một đoạn dữ liệu thật.

Các đẳng thức giúp khoanh vùng lỗi. Nếu phép hợp thành đúng trên dữ liệu nhỏ nhưng kết quả truy vấn vẫn sai, hãy kiểm tra điều kiện giao đoạn, vị trí push, độ dài con và thời điểm pull.

Đối với biến thể modulo, mọi vế phải được so sánh sau chuẩn hóa. Đối với các tag có nhiều biểu diễn tương đương, so sánh tác dụng của tag có thể phù hợp hơn so sánh từng trường dữ liệu.

### 12.5. Các tính chất dễ đối chiếu thêm

- Sau SET c rồi SET d trên cùng đoạn, tác dụng cuối tương đương chỉ SET d.
- Sau ADD u rồi ADD v trên cùng đoạn, tác dụng tương đương ADD (u+v).
- Truy vấn lặp lại cùng đoạn khi không có cập nhật phải cho cùng kết quả.
- Sau SET 0 trên toàn mảng, mọi tổng đoạn đều bằng 0.
- Cập nhật một đoạn không được làm thay đổi truy vấn trên đoạn rời nó.
- SUM l r phải bằng SUM l m + SUM m r khi l ≤ m ≤ r.

Truy vấn lặp lại có thể làm tag được đẩy xuống sâu hơn, nhưng không được đổi kết quả. Nếu kết quả thay đổi chỉ vì đã truy vấn trước đó, thường có lỗi áp dụng tag hai lần, không xóa tag cha hoặc dùng sai tổng cũ.

## 13. Nhận diện lỗi từ biểu hiện của hệ thống chấm

Khi hệ thống chấm trả kết quả sai, hãy thu nhỏ dữ liệu theo hành vi cụ thể.

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Chỉ sai khi SET và ADD xen kẽ | Thứ tự compose và quy tắc gán xóa lịch sử |
| Sai với SET 0 | Dùng giá trị dữ liệu làm cờ “không cập nhật” |
| Tổng toàn mảng đúng, tổng đoạn nhỏ sai | Thiếu push hoặc quên lưu tag sau apply |
| Sai ngay sau cập nhật phủ kín | Pull từ các con chưa nhận cập nhật |
| Sau truy vấn, các truy vấn sau đổi kết quả | Tag bị áp dụng lại hoặc không được xóa sau push |
| Chỉ sai khi n lẻ | Dùng sai độ dài một trong hai con |
| Chỉ sai ở biên r | Trộn đoạn đóng [l, r] với đoạn nửa mở [l, r) |
| Chỉ sai với giá trị lớn | Tràn số hoặc phép nhân được tính bằng kiểu quá hẹp |
| Chỉ sai với hệ số nhân âm | Min và max chưa đổi vai trò hoặc công thức dùng dữ liệu đã ghi đè |

Bảng trên gợi ý nơi bắt đầu tìm lỗi, không khẳng định một biểu hiện chỉ có đúng một nguyên nhân. Ví dụ, một tổng đoạn nhỏ sai cũng có thể do chỉ số hoặc công thức độ dài.

Nếu kết quả là vượt thời gian, kiểm tra xem nhánh phủ kín có dừng lại sau apply hay vẫn đi xuống mọi lá. Một lazy segment tree vẫn có thể chạy O(n) cho một cập nhật nếu vô tình bỏ điều kiện dừng này.

Nếu vượt bộ nhớ, kiểm tra số mảng đã cấp phát, kiểu dữ liệu của từng mảng và số nút thực sự cần dùng. Với cây đệ quy trong bài, mảng kích thước 4*n là O(n); không cấp một mảng riêng có kích thước n cho mỗi nút.

Đối với dữ liệu lớn, cần bật nhập xuất nhanh như chương trình minh họa và tránh in dấu vết trong vòng xử lý chính. Tuy nhiên, các tối ưu này chỉ có ích sau khi cấu trúc vẫn giữ đúng cận O(log n) cho mỗi thao tác.

## 14. Lấy giá trị từng phần tử sau các cập nhật

Một truy vấn điểm tại i tương đương SUM i i+1. Thực hiện n truy vấn điểm để lấy cả mảng tốn O(n log n).

Nếu chỉ cần toàn bộ mảng sau khi mọi cập nhật kết thúc, có thể duyệt cây một lần:

~~~text
collect(node, l, r):
    nếu là lá:
        result[l] = sum[node]
        kết thúc

    push(node, l, r)
    collect(con trái)
    collect(con phải)
~~~

Mỗi nút được thăm một lần và mỗi lần push là O(1), nên bước thu thập này tốn O(n). Nó không thay đổi các giá trị logic của mảng; nó làm dữ liệu trì hoãn được chuyển tới các lá trước khi đọc.

Không được đọc trực tiếp mọi tổng lá mà bỏ qua tag tổ tiên. Tổng gốc có thể đã đúng trong khi nhiều lá vẫn giữ giá trị cũ.

Nếu đề chỉ yêu cầu kết quả cuối và không có truy vấn trực tuyến, vẫn nên xem liệu có một lời giải khác đơn giản hơn dựa trên thứ tự xử lý hoặc tính chất riêng của cập nhật. Việc segment tree giải được bài không tự động khiến nó là lựa chọn ngắn nhất trong mọi biến thể.

## 15. Bài tập tự luyện

Các bài tập sau dùng chỉ số từ 0 và đoạn [l, r). Hãy tự làm trước khi đọc phần đối chiếu.

### Bài 1. Tính tag sau ba cập nhật

Trên cùng một đoạn, thực hiện:

~~~text
SET -2
ADD 7
ADD -3
~~~

Tìm tag affine tương đương. Sau đó tính tag nếu đổi thứ tự thành ADD −3, ADD 7, SET −2.

### Bài 2. Theo dõi các đoạn giao nhau

Cho:

~~~text
A = [1, 2, 3, 4]
~~~

Thực hiện:

~~~text
ADD 0 4 5
SET 1 3 0
ADD 2 4 -2
~~~

Tính mảng cuối, SUM 0 4 và SUM 1 3. Giải thích tại sao cập nhật cuối phải giữ được phần gán 0 ở vị trí 1 nhưng vẫn thay đổi vị trí 2.

### Bài 3. Nhân âm và dữ liệu tổng hợp

Một đoạn có hai phần tử [2, 5]. Thực hiện MUL −2 rồi ADD 3.

Tìm tag hợp thành, tổng mới, min mới và max mới. Nếu nút chỉ lưu min, thông tin nào bị thiếu khi xử lý phép nhân âm?

### Bài 4. Quyết định có đủ trạng thái hay chưa

Nút chỉ lưu sum và len. Đề cho cập nhật A[i] ← A[i]^2, truy vấn tổng.

Dùng hai đoạn [0, 4] và [2, 2] để giải thích tại sao không thể cập nhật đúng chỉ từ hai trường hiện tại. Không cần thiết kế một cấu trúc thay thế.

### Bài 5. Cập nhật phụ thuộc chỉ số

Các vị trí 2, 3, 4 đều đang có giá trị 1. Trên đoạn [2, 5), thực hiện:

~~~text
A[i] <- A[i] + 2*i + 1
~~~

Tính indexSum, tổng mới và ba giá trị mới. Nếu dùng chỉ số cục bộ 0, 1, 2 mà giữ nguyên công thức, kết quả sẽ sai ở đâu?

## 16. Phần tự đối chiếu

### Bài 1

~~~text
SET -2 rồi ADD 7 rồi ADD -3
-> SET 2
-> tag (0, 2)

ADD -3 rồi ADD 7 rồi SET -2
-> SET -2
-> tag (0, -2)
~~~

Trong trường hợp thứ hai, phép gán cuối xóa tác động của cả hai phép cộng.

### Bài 2

~~~text
Sau ADD 0 4 5:
    [6, 7, 8, 9]

Sau SET 1 3 0:
    [6, 0, 0, 9]

Sau ADD 2 4 -2:
    [6, 0, -2, 7]
~~~

SUM 0 4 = 11, SUM 1 3 = −2. Vị trí 1 không thuộc [2, 4), nên vẫn bằng 0. Vị trí 2 thuộc cả hai đoạn và nhận phép cộng sau phép gán. Khi phải tách nút chứa hai vị trí này, push chuyển đúng lịch sử xuống các con trước khi cập nhật phần giao.

### Bài 3

~~~text
compose((1, 3), (-2, 0)) = (-2, 3)

Mảng mới = [-1, -7]
Tổng mới = -8
Min mới = -7
Max mới = -1
~~~

Có thể tính tổng trực tiếp từ S = 7, len = 2:

~~~text
-2*7 + 3*2 = -8
~~~

Để tính min mới khi a âm, cần max cũ. Chỉ min cũ không đủ.

### Bài 4

~~~text
[0, 4]: sum = 4, len = 2
[2, 2]: sum = 4, len = 2
~~~

Sau khi bình phương từng phần tử:

~~~text
[0, 16]: tổng 16
[4, 4]:  tổng 8
~~~

Cùng một trạng thái nút cũ cần tạo hai kết quả khác nhau, nên trạng thái đó thiếu thông tin. Đây là cách chứng minh một mapping không tồn tại với dữ liệu hiện có, thay vì cố đoán một công thức từ sum.

### Bài 5

~~~text
indexSum = 2 + 3 + 4 = 9
len = 3
sum cũ = 3

sum mới = 3 + 2*9 + 1*3 = 24

A[2] = 1 + 2*2 + 1 = 6
A[3] = 1 + 2*3 + 1 = 8
A[4] = 1 + 2*4 + 1 = 10
~~~

Dùng các chỉ số cục bộ 0, 1, 2 với cùng công thức sẽ cho [2, 4, 6], không phải [6, 8, 10]. Nếu j = i−2 là chỉ số cục bộ, phải đổi biểu thức thành 2*j+5 để giữ cùng lượng cập nhật.

## 17. Các quyết định cần chốt trước khi cài đặt

Khi gặp một bài có nhiều loại cập nhật trên đoạn, hãy viết ra các thành phần sau trước khi xây cây:

1. Dữ liệu nút chứa những gì, và trạng thái rỗng được biểu diễn thế nào?
2. Hai đoạn kề nhau được gộp bằng phép nào?
3. Mỗi loại cập nhật biến đổi một phần tử ra sao?
4. Từ dữ liệu tổng hợp, có tính được kết quả sau cập nhật trong O(1) không?
5. Tag mới thực hiện sau tag cũ tạo thành tag nào?
6. Tag đơn vị là gì, và có bị nhầm với dữ liệu hợp lệ như SET 0 không?
7. Các tích, tổng trung gian có vừa kiểu số đã chọn không?
8. Ca nhỏ nào phân biệt được hai thứ tự cập nhật khác nhau?

Trong bài ADD–SET–SUM, câu trả lời là tổng cùng độ dài đoạn, merge bằng cộng, tag affine (a, b), mapping a*sum+b*len và composition theo thứ tự thời gian. Từ một công thức tag rõ nghĩa, các thao tác apply, push và pull có thể được xây dựng nhất quán và kiểm tra trên những chuỗi cập nhật ngắn.
