# Áp dụng merge sort tree và cấu trúc theo phân bố giá trị

Nhiều truy vấn đoạn không chỉ hỏi một tổng, min hoặc max. Chúng hỏi có bao nhiêu phần tử nhỏ hơn một ngưỡng, giá trị nhỏ nhất không dưới x, hoặc phần tử nhỏ thứ k trong đoạn. Những câu hỏi này cần biết thêm về cách các giá trị phân bố, thay vì chỉ giữ một đại lượng tổng hợp cố định.

Merge sort tree là một cách bắt đầu trực tiếp: xây segment tree theo chỉ số mảng, nhưng mỗi nút lưu toàn bộ giá trị của đoạn nó quản lý theo thứ tự tăng dần. Một truy vấn được chia thành O(log n) đoạn chuẩn; trong mỗi danh sách đã sắp xếp, tìm kiếm nhị phân trả lời câu hỏi theo ngưỡng.

Bài học xây cấu trúc này cho dữ liệu tĩnh, cung cấp chương trình C++17 xử lý đếm, tìm giá trị kế tiếp và chọn hạng. Từ đó, ta so sánh với những cấu trúc chia theo miền giá trị như wavelet tree và cây tần suất bền vững, đồng thời phân tích bộ nhớ, giới hạn cập nhật và cách tự tạo ca kiểm thử trước khi nộp bài.

## 1. Từ truy vấn theo chỉ số đến truy vấn theo hai trục

Cho mảng:

~~~text
chỉ số: 0  1  2  3  4  5  6
A:      5  1  5  3  8  2  3
~~~

Trên đoạn [1, 7), các giá trị là:

~~~text
[1, 5, 3, 8, 2, 3]
~~~

Một số câu hỏi:

| Truy vấn | Đáp án |
|---|---:|
| Số phần tử ≤ 3 | 4 |
| Số phần tử < 3 | 2 |
| Số phần tử bằng 3 | 2 |
| Số phần tử trong miền giá trị [3, 5] | 3 |
| Giá trị nhỏ nhất ≥ 4 | 5 |
| Phần tử nhỏ thứ 4 | 3 |

Để tính hạng, sắp riêng đoạn cho mục đích giải thích:

~~~text
[1, 2, 3, 3, 5, 8]
~~~

Phần tử thứ 3 và thứ 4 đều bằng 3. Hạng trong bài đếm cả các bản sao; “nhỏ thứ k” không có nghĩa “giá trị phân biệt nhỏ thứ k”.

Có thể hình dung mỗi A[i] là một điểm:

~~~text
(i, A[i])
~~~

Truy vấn đếm phần tử thỏa:

~~~text
l <= i < r
low <= A[i] <= high
~~~

là một truy vấn đếm điểm trong hình chữ nhật theo hai trục:

- Trục thứ nhất là chỉ số.
- Trục thứ hai là giá trị.

Merge sort tree chia trước theo trục chỉ số, rồi lưu một danh sách tìm kiếm được theo giá trị tại mỗi nút. Cách nhìn hai trục giải thích vì sao cấu trúc cần nhiều dữ liệu hơn segment tree chỉ lưu tổng.

“Phân bố giá trị” ở đây là số lần xuất hiện của các giá trị trong một đoạn, không cần diễn giải thành phân bố xác suất.

## 2. Quy ước và phạm vi

Toàn bài dùng:

~~~text
chỉ số mảng: 0 đến n-1
đoạn chỉ số: [l, r)
độ dài: r-l
điều kiện: 0 <= l <= r <= n
~~~

Miền giá trị [low, high] trong truy vấn BETWEEN là đoạn đóng, tức tính cả low và high. Hai loại biên này cần được phân biệt:

~~~text
l <= i < r
low <= A[i] <= high
~~~

Mảng là dữ liệu tĩnh sau khi dựng cây. Các truy vấn có thể được trả lời ngay khi đọc, không cần sắp xếp lại. Vì vậy, nếu một đề giải mã truy vấn tiếp theo từ đáp án trước, merge sort tree vẫn có thể phù hợp, miễn ta giải mã đúng và mảng không đổi.

Giao diện minh họa quy định:

- Đếm trên đoạn rỗng trả 0.
- Không có giá trị kế tiếp thì trả trạng thái NONE.
- KTH dùng hạng từ 1, yêu cầu 1 ≤ k ≤ r−l.
- Hạng không hợp lệ trả NONE.

Không dùng một giá trị số đặc biệt như −1 làm “không tồn tại” nếu dữ liệu có thể chứa −1. Trong C++17, std::optional biểu diễn rõ việc có hoặc không có kết quả.

## 3. Mỗi nút của merge sort tree lưu gì?

Một nút quản lý đoạn chỉ số [L, R). Thay vì lưu một tổng, nó lưu:

~~~text
sorted[node] = tất cả A[L], A[L+1], ..., A[R-1]
               theo thứ tự không giảm
~~~

Đây là một đa tập được lưu trong vector đã sắp xếp: các giá trị trùng nhau phải được giữ đủ số lần.

Ví dụ đoạn chứa:

~~~text
[5, 1, 5, 3]
~~~

thì danh sách là:

~~~text
[1, 3, 5, 5]
~~~

Không đổi nó thành set {1, 3, 5}. Nếu xóa bản sao, truy vấn đếm phần tử và chọn hạng sẽ sai.

### 3.1. Dựng lá và gộp hai con

Ở lá, đoạn có một phần tử:

~~~text
sorted[node] = [A[L]]
~~~

Ở nút trong, hai con quản lý:

~~~text
[L, M)
[M, R)
~~~

Hai danh sách con đã được sắp xếp. Dùng bước merge của merge sort để trộn chúng:

~~~text
sorted[node] = merge(sorted[leftChild], sorted[rightChild])
~~~

Ví dụ:

~~~text
con trái: [1, 5]
con phải: [3, 5]

cha:      [1, 3, 5, 5]
~~~

Phép merge chạy tuyến tính theo tổng kích thước hai danh sách, không cần sắp xếp lại từ đầu.

Tên merge sort tree xuất phát từ việc chia đôi đoạn chỉ số và trộn các danh sách giống quá trình merge sort, đồng thời giữ lại danh sách ở mọi nút để phục vụ truy vấn.

### 3.2. Bất biến

Sau khi dựng xong:

1. Danh sách tại nút có đúng R−L phần tử.
2. Các phần tử là giá trị của đúng các vị trí trong [L, R).
3. Danh sách được sắp xếp không giảm.
4. Mỗi bản sao trong mảng được giữ đúng một lần trong danh sách của mỗi tổ tiên chứa nó.

Bất biến 4 không nói mỗi phần tử chỉ xuất hiện một lần trên toàn cây. Nó được chép vào nhiều nút trên đường từ lá lên gốc; chính điều này tạo bộ nhớ O(n log n).

Cách lưu toàn bộ đoạn dưới dạng danh sách sắp xếp tại mỗi nút được mô tả trong [cp-algorithms: Saving the entire subarrays in each vertex](https://cp-algorithms.com/data_structures/segment_tree.html#saving-the-entire-subarrays-in-each-vertex). Bài học dùng biểu diễn vector tĩnh và giữ nguyên mọi bản sao để xử lý các truy vấn đếm.

## 4. Tìm kiếm nhị phân trong một danh sách

Với vector v đã được sắp xếp không giảm:

~~~text
lower_bound(v, x) = vị trí đầu tiên có giá trị >= x
upper_bound(v, x) = vị trí đầu tiên có giá trị > x
~~~

Hai iterator có thể bằng v.end().

Ví dụ:

~~~text
v = [1, 3, 3, 5, 8]
~~~

| Biểu thức | Chỉ số trả về |
|---|---:|
| lower_bound(v, 3) | 1 |
| upper_bound(v, 3) | 3 |
| lower_bound(v, 4) | 3 |
| upper_bound(v, 8) | 5 |
| lower_bound(v, 0) | 0 |

Từ đó:

~~~text
số phần tử < x
    = lower_bound(v, x) - v.begin()

số phần tử <= x
    = upper_bound(v, x) - v.begin()

số phần tử == x
    = upper_bound(v, x) - lower_bound(v, x)
~~~

Số phần tử trong miền đóng [low, high], nếu low ≤ high:

~~~text
upper_bound(v, high) - lower_bound(v, low)
~~~

Giá trị nhỏ nhất ≥ x là phần tử tại lower_bound(v, x), nếu iterator chưa bằng end.

Không thay upper_bound(v, x) bằng lower_bound(v, x+1) một cách vô điều kiện. Khi x là giá trị lớn nhất của kiểu số, x+1 có thể tràn. Tương tự, không cần dùng low−1 để đếm phần tử nhỏ hơn low. lower_bound và upper_bound cho trực tiếp đúng quan hệ so sánh.

Tìm kiếm nhị phân cần danh sách có thứ tự. Trong chương trình static, tính chất này được thiết lập khi build và không bị thay đổi bởi truy vấn.

## 5. Trả lời truy vấn trên một đoạn chỉ số

Một truy vấn [l, r) được phân rã thành các đoạn nút của segment tree không giao nhau. Khi một nút được phủ kín, có thể dùng ngay danh sách của nó.

Luồng đệ quy:

~~~text
nếu đoạn nút không giao [l, r):
    trả đóng góp rỗng

nếu đoạn nút nằm hoàn toàn trong [l, r):
    tìm kiếm trong danh sách của nút
    trả kết quả

nếu chỉ giao một phần:
    truy vấn hai con
    gộp hai kết quả
~~~

Các đoạn phủ kín được chọn tạo thành một phân hoạch của đoạn hỏi. Mỗi vị trí được tính đúng một lần, dù giá trị của nó còn xuất hiện ở nhiều tổ tiên khác trên cây.

Không lấy thêm danh sách cha sau khi đã đếm ở các con. Điều đó sẽ đếm lại cùng các vị trí.

### 5.1. Đếm phần tử ≤ x

Với một nút phủ kín:

~~~text
count = upper_bound(sorted[node], x) - begin
~~~

Cộng count của các đoạn chuẩn.

Định nghĩa:

~~~text
C_le(l, r, x) = số i trong [l, r) có A[i] <= x
C_lt(l, r, x) = số i trong [l, r) có A[i] < x
~~~

Các biến thể:

~~~text
số phần tử > x
    = (r-l) - C_le(l, r, x)

số phần tử >= x
    = (r-l) - C_lt(l, r, x)

số phần tử == x
    = C_le(l, r, x) - C_lt(l, r, x)
~~~

Với low ≤ high:

~~~text
số phần tử trong [low, high]
    = C_le(l, r, high) - C_lt(l, r, low)
~~~

Nếu low > high, miền giá trị rỗng và đáp án là 0.

### 5.2. Tìm giá trị nhỏ nhất ≥ x

Trong mỗi nút phủ kín:

1. Dùng lower_bound tìm ứng viên nhỏ nhất ≥ x.
2. Nếu không có, nút không cung cấp ứng viên.
3. Nếu có nhiều ứng viên từ các nút, chọn giá trị nhỏ nhất.

Ví dụ [1, 7) trong mảng ban đầu có các giá trị [1, 5, 3, 8, 2, 3]. Với x = 4, những giá trị hợp lệ là 5 và 8; kết quả là 5.

Đây là truy vấn giá trị kế tiếp theo thứ tự giá trị, không phải vị trí đầu tiên có A[i] ≥ x.

Trên đoạn [0, 4) của [5, 1, 5, 3]:

~~~text
giá trị nhỏ nhất >= 3 là 3
vị trí đầu tiên có giá trị >= 3 là 0, với giá trị 5
~~~

Hai câu hỏi có đáp án khác nhau. Nếu chỉ cần vị trí đầu tiên thỏa ngưỡng, một segment tree lưu max và đi xuống ưu tiên con trái thường là hướng trực tiếp hơn.

### 5.3. Chi phí truy vấn cơ bản

Một đoạn liên tiếp được phân rã thành O(log n) nút chuẩn. Mỗi danh sách có tối đa n phần tử, nên tìm kiếm nhị phân mất O(log n).

Vì vậy:

~~~text
đếm theo một ngưỡng: O(log² n)
đếm trong miền giá trị: O(log² n)
tìm giá trị kế tiếp: O(log² n)
~~~

Đếm miền giá trị bằng hai lần đếm ngưỡng làm tăng hệ số hằng, không tăng bậc.

Một truy vấn phủ kín toàn mảng chỉ tìm kiếm ở gốc, nên có thể tốn O(log n). O(log² n) là cận trường hợp tổng quát, không yêu cầu mọi truy vấn đều ghé cùng số nút.

Không gộp tất cả danh sách của các nút truy vấn thành một vector mới rồi sắp xếp hoặc merge trong mỗi lần hỏi. Làm vậy có thể xử lý lại số phần tử tỷ lệ với độ dài đoạn và mất ưu điểm tìm kiếm trực tiếp trên các danh sách đã lưu.

## 6. Phần tử nhỏ thứ k bằng đếm và tìm kiếm giá trị

Giả sử đoạn có m = r−l phần tử và 1 ≤ k ≤ m.

Gọi v là đáp án nhỏ thứ k. Khi tăng ngưỡng x, số phần tử ≤ x không giảm:

~~~text
x1 <= x2
=> C_le(l, r, x1) <= C_le(l, r, x2)
~~~

Vì vậy, v là giá trị nhỏ nhất sao cho:

~~~text
C_le(l, r, v) >= k
~~~

### 6.1. Tìm kiếm trên các giá trị đã xuất hiện

Lấy danh sách các giá trị phân biệt toàn mảng:

~~~text
values = sorted unique(A)
~~~

Tìm chỉ số nhỏ nhất j thỏa:

~~~text
C_le(l, r, values[j]) >= k
~~~

Kết quả values[j] chắc chắn là một giá trị có trong mảng. Nó cũng xuất hiện trong đoạn hỏi: nếu không xuất hiện, số đếm sẽ không tăng tại giá trị đó, nên nó không thể là giá trị nhỏ nhất làm điều kiện từ sai thành đúng.

Dùng miền nén tránh tìm nhị phân trên cả khoảng số nguyên rất lớn và tránh phải tính trung điểm từ hai giá trị sát giới hạn kiểu. Ta chỉ tính trung điểm của hai chỉ số nhỏ.

### 6.2. Ví dụ với phần tử trùng

Đoạn đã sắp xếp:

~~~text
[1, 2, 3, 3, 5, 8]
~~~

Với k = 4:

~~~text
C_le(..., 2) = 2 < 4
C_le(..., 3) = 4 >= 4
~~~

Đáp án là 3. Không cần số đếm phải bằng k tại đáp án. Với nhiều bản sao, số đếm có thể nhảy từ nhỏ hơn k lên lớn hơn k.

Điều kiện kiểm chứng đáp án v là:

~~~text
C_lt(l, r, v) < k <= C_le(l, r, v)
~~~

Nếu dùng điều kiện C_le = k để tìm kiếm, có thể bỏ lỡ đáp án do bước nhảy tần suất.

### 6.3. Chi phí

Gọi σ là số giá trị phân biệt toàn mảng. Tìm kiếm dùng O(log σ) lần đếm khi σ ≥ 2; mỗi lần đếm tốn O(log² n):

~~~text
KTH bằng merge sort tree cơ bản:
O(log σ * log² n)
~~~

Vì σ ≤ n, thường được viết là O(log³ n). Khi σ = 1, mọi hạng hợp lệ trả cùng giá trị mà không cần vòng tìm kiếm.

Cách này dễ xây từ truy vấn đếm nhưng không phải cách chọn hạng nhanh nhất. Nếu có rất nhiều truy vấn KTH, cần cân nhắc wavelet tree hoặc cây tần suất bền vững ở phần sau.

## 7. Chương trình C++17 hoàn chỉnh

Chương trình hỗ trợ:

| Lệnh | Kết quả |
|---|---|
| LE l r x | Số phần tử ≤ x trong [l, r) |
| BETWEEN l r low high | Số phần tử có giá trị trong [low, high] |
| NEXT l r x | Giá trị nhỏ nhất ≥ x, hoặc NONE |
| KTH l r k | Giá trị nhỏ thứ k, k từ 1, hoặc NONE |

Giả thiết:

- 1 ≤ n ≤ 200 000; 0 ≤ q ≤ 200 000.
- 0 ≤ l ≤ r ≤ n.
- Giá trị và các ngưỡng vừa long long.
- k vừa int; các hạng không thuộc [1, r−l] được xem là không hợp lệ.
- Không có cập nhật mảng.

Các cận n, q xác định phạm vi chỉ số và kích thước dữ liệu minh họa; chúng không bảo đảm mọi bộ có q truy vấn KTH sẽ vừa một giới hạn thời gian bất kỳ. Phải tính theo loại và số lượng truy vấn thực sự của đề.

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <optional>
#include <string>
#include <vector>

using namespace std;
using i64 = long long;

class MergeSortTree {
private:
    int n;
    vector<vector<i64>> sorted;
    vector<i64> values;

    void build(int node, int l, int r, const vector<i64>& a) {
        if (r - l == 1) {
            sorted[node] = {a[l]};
            return;
        }

        int m = l + (r - l) / 2;
        build(node * 2, l, m, a);
        build(node * 2 + 1, m, r, a);

        const auto& left = sorted[node * 2];
        const auto& right = sorted[node * 2 + 1];
        sorted[node].resize(left.size() + right.size());

        merge(left.begin(), left.end(),
              right.begin(), right.end(),
              sorted[node].begin());
    }

    int countQuery(int node, int l, int r,
                   int ql, int qr, i64 x, bool inclusive) const {
        if (qr <= l || r <= ql) {
            return 0;
        }

        if (ql <= l && r <= qr) {
            const auto& v = sorted[node];

            if (inclusive) {
                return static_cast<int>(
                    upper_bound(v.begin(), v.end(), x) - v.begin()
                );
            }

            return static_cast<int>(
                lower_bound(v.begin(), v.end(), x) - v.begin()
            );
        }

        int m = l + (r - l) / 2;
        return countQuery(node * 2, l, m, ql, qr, x, inclusive)
             + countQuery(node * 2 + 1, m, r, ql, qr, x, inclusive);
    }

    optional<i64> nextQuery(int node, int l, int r,
                            int ql, int qr, i64 x) const {
        if (qr <= l || r <= ql) {
            return nullopt;
        }

        if (ql <= l && r <= qr) {
            const auto& v = sorted[node];
            auto it = lower_bound(v.begin(), v.end(), x);

            if (it == v.end()) {
                return nullopt;
            }
            return *it;
        }

        int m = l + (r - l) / 2;
        auto left = nextQuery(node * 2, l, m, ql, qr, x);
        auto right = nextQuery(node * 2 + 1, m, r, ql, qr, x);

        if (!left) {
            return right;
        }
        if (!right) {
            return left;
        }
        return min(*left, *right);
    }

    void checkRange(int l, int r) const {
        assert(0 <= l && l <= r && r <= n);
    }

public:
    explicit MergeSortTree(const vector<i64>& a)
        : n(static_cast<int>(a.size())),
          sorted(4 * a.size()) {
        assert(n >= 1);
        build(1, 0, n, a);

        values = sorted[1];
        values.erase(unique(values.begin(), values.end()), values.end());
    }

    int countLess(int l, int r, i64 x) const {
        checkRange(l, r);
        if (l == r) {
            return 0;
        }
        return countQuery(1, 0, n, l, r, x, false);
    }

    int countLessEqual(int l, int r, i64 x) const {
        checkRange(l, r);
        if (l == r) {
            return 0;
        }
        return countQuery(1, 0, n, l, r, x, true);
    }

    int countInValueRange(int l, int r, i64 low, i64 high) const {
        checkRange(l, r);
        if (low > high || l == r) {
            return 0;
        }
        return countLessEqual(l, r, high) - countLess(l, r, low);
    }

    optional<i64> nextAtLeast(int l, int r, i64 x) const {
        checkRange(l, r);
        if (l == r) {
            return nullopt;
        }
        return nextQuery(1, 0, n, l, r, x);
    }

    optional<i64> kthSmallest(int l, int r, int k) const {
        checkRange(l, r);
        if (k < 1 || k > r - l) {
            return nullopt;
        }

        int lo = 0;
        int hi = static_cast<int>(values.size()) - 1;

        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;

            if (countLessEqual(l, r, values[mid]) >= k) {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }

        return values[lo];
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) {
        return 0;
    }

    vector<i64> a(n);
    for (i64& value : a) {
        cin >> value;
    }

    MergeSortTree tree(a);

    for (int queryIndex = 0; queryIndex < q; ++queryIndex) {
        string type;
        int l, r;
        cin >> type >> l >> r;

        if (type == "LE") {
            i64 x;
            cin >> x;
            cout << tree.countLessEqual(l, r, x) << '\n';
        } else if (type == "BETWEEN") {
            i64 low, high;
            cin >> low >> high;
            cout << tree.countInValueRange(l, r, low, high) << '\n';
        } else if (type == "NEXT") {
            i64 x;
            cin >> x;
            auto answer = tree.nextAtLeast(l, r, x);

            if (answer) {
                cout << *answer << '\n';
            } else {
                cout << "NONE\n";
            }
        } else if (type == "KTH") {
            int k;
            cin >> k;
            auto answer = tree.kthSmallest(l, r, k);

            if (answer) {
                cout << *answer << '\n';
            } else {
                cout << "NONE\n";
            }
        }
    }

    return 0;
}
~~~

Ví dụ đầu vào:

~~~text
7 10
5 1 5 3 8 2 3
LE 1 7 3
BETWEEN 1 7 3 5
NEXT 1 7 4
NEXT 1 7 9
KTH 1 7 4
KTH 1 7 6
LE 2 2 100
BETWEEN 0 7 6 2
NEXT 0 0 -1
KTH 1 7 0
~~~

Đầu ra tương ứng:

~~~text
4
3
5
NONE
3
8
0
0
NONE
NONE
~~~

Chương trình không cộng, trừ hay lấy trung điểm từ giá trị mảng hoặc ngưỡng. Những phép tính theo giá trị đều là so sánh, nên không cần x+1 hay low−1 và không gây tràn ở các ngưỡng biên của long long.

Các số đếm không vượt n, nên int đủ theo ràng buộc. Nếu mở rộng cấu trúc sang tổng trọng số hoặc số cặp, phải phân tích lại kiểu đáp án; không suy ra an toàn số học chỉ từ việc code đếm dùng int.

## 8. Tính đúng và chi phí xây dựng

### 8.1. Tính đúng của danh sách

Ở lá, danh sách chứa đúng một giá trị. Nếu hai danh sách con đúng và đã được sắp xếp, merge giữ mọi phần tử của cả hai, bao gồm số lần xuất hiện, và tạo một danh sách không giảm.

Hai đoạn con phân hoạch đoạn cha, nên danh sách cha chứa đúng các giá trị của đoạn cha. Quy nạp theo cây cho thấy mọi danh sách đều thỏa bất biến.

### 8.2. Tính đúng của truy vấn đếm

Các nút phủ kín được chọn trong truy vấn có đoạn chỉ số đôi một không giao nhau và hợp lại thành [l, r).

Tại mỗi nút, lower_bound hoặc upper_bound trả đúng số phần tử thỏa ngưỡng trong danh sách đã sắp xếp. Mỗi vị trí của đoạn hỏi thuộc đúng một nút được đếm, nên tổng các số đếm là kết quả đúng.

Công thức đếm miền [low, high] loại khỏi tập phần tử ≤ high đúng những phần tử < low. Hai tập lồng nhau khi low ≤ high, nên phép trừ cho số phần tử trong miền đóng.

### 8.3. Tính đúng của NEXT và KTH

NEXT lấy ứng viên nhỏ nhất hợp lệ của từng đoạn chuẩn. Mọi phần tử trong đoạn hỏi thuộc một đoạn chuẩn, nên giá trị nhỏ nhất trong các ứng viên chính là giá trị nhỏ nhất hợp lệ toàn đoạn. Nếu không đoạn nào có ứng viên, kết quả không tồn tại.

KTH tìm giá trị nhỏ nhất có số phần tử ≤ nó ít nhất k. Trong dãy đã sắp xếp, mọi giá trị nhỏ hơn phần tử hạng k có ít hơn k phần tử nằm bên dưới hoặc bằng nó; tại giá trị hạng k, số đếm đạt hoặc vượt k. Tìm kiếm nhị phân trên điều kiện đơn điệu vì thế trả đúng giá trị.

### 8.4. Vì sao build là O(n log n)?

Tại một mức của cây, các đoạn nút không giao nhau. Tổng độ dài các danh sách trên mức đó không vượt n. Tổng chi phí merge của một mức là O(n).

Cây có O(log n) mức, nên:

~~~text
thời gian build = O(n log n)
tổng số giá trị được lưu = O(n log n)
~~~

Nếu ở mỗi nút lại sao chép đoạn gốc rồi gọi sort độc lập, tổng thời gian có thể tăng thành O(n log² n). Dùng merge hai danh sách con tránh bước sắp xếp lặp ấy.

Chứng minh bộ nhớ cũng có thể nhìn theo từng phần tử: A[i] thuộc đúng một nút ở mỗi mức trên đường từ lá tới gốc, tức O(log n) bản sao.

### 8.5. Ước lượng bộ nhớ thực tế

Trong code, mỗi giá trị danh sách là long long. Với n = 200 000, chiều cao tối đa tính theo số cạnh là ceil(log2(n)) = 18. Một cận trên số bản sao giá trị là:

~~~text
n * (18+1) = 3 800 000
~~~

Phần dữ liệu giá trị theo cận này:

~~~text
3 800 000 * 8 = 30 400 000 byte
xấp xỉ 29,0 MiB
~~~

Đó chưa phải tổng bộ nhớ:

- Có 4*n đối tượng vector trong mảng sorted, kể cả các nút không dùng.
- Mỗi vector có chi phí quản lý và có thể có vùng cấp phát riêng.
- Mảng đầu vào và danh sách values tồn tại thêm.
- erase sau unique làm giảm size của values nhưng không bắt buộc giảm capacity.
- Còn ngăn xếp đệ quy và các dữ liệu khác của chương trình.

Ví dụ, trên một môi trường mà sizeof(vector<long long>) bằng 24 byte, riêng 800 000 đối tượng vector tốn khoảng 19,2 triệu byte. Đây là ví dụ phụ thuộc môi trường, không phải kích thước cố định mà chuẩn C++ bảo đảm.

Vì vậy, giới hạn bộ nhớ cần được đánh giá từ toàn bộ biểu diễn. Chỉ nói “O(n log n) nên đủ” là chưa đủ khi n lớn và giới hạn sát.

Các hướng giảm bộ nhớ có thể gồm dùng kiểu 32 bit nếu miền giá trị cho phép, dùng cây lặp với số đối tượng ít hơn hoặc dồn dữ liệu danh sách vào một vùng liên tục. Mỗi thay đổi cần giữ được cách xác định đầu và độ dài danh sách của từng nút. Không giảm kiểu số nếu đầu vào vượt miền biểu diễn.

## 9. Đọc phân bố qua hàm đếm tích lũy

Với một đoạn cố định, C_le(l, r, x) là số đếm tích lũy theo ngưỡng x. Nó cho nhiều phép biến đổi truy vấn mà không cần thêm một loại cây mới.

### 9.1. Tần suất đúng một giá trị

~~~text
frequency(x) = C_le(l, r, x) - C_lt(l, r, x)
~~~

Không cần x là giá trị có trong mảng. Nếu x không xuất hiện, hai số đếm bằng nhau và tần suất là 0.

### 9.2. Số phần tử trong hoặc ngoài một miền

Với low ≤ high:

~~~text
inside = C_le(high) - C_lt(low)
outside = (r-l) - inside
~~~

Các hàm đếm ở đây đều ngầm dùng cùng l, r.

Nếu đề hỏi miền nửa mở giá trị [low, high), công thức đổi thành:

~~~text
C_lt(high) - C_lt(low)
~~~

Đừng sao chép công thức của miền đóng mà quên quan hệ ở biên phải.

### 9.3. Trung vị và phân vị

Với đoạn dài m > 0:

~~~text
trung vị dưới: hạng (m+1)/2
trung vị trên: hạng (m+2)/2
~~~

Các phép chia trên là chia nguyên. Khi m lẻ, hai hạng trùng nhau; khi m chẵn, đó là hai phần tử giữa.

Nếu đề định nghĩa trung vị là trung bình của hai phần tử giữa, phải lấy cả hai hạng rồi xử lý phép cộng và kiểu số theo đề. Tổng của hai số long long có thể tràn dù từng số hợp lệ, nên cần một cách tính phù hợp với ràng buộc.

“Phân vị” có nhiều quy ước về hạng và nội suy. Trong bài thi, phải dùng đúng định nghĩa của đề thay vì tự chọn một công thức theo tên gọi.

### 9.4. Số giá trị phân biệt không chỉ là số phần tử

Merge sort tree đang đếm số vị trí thỏa điều kiện. Đoạn [3, 3, 5] có:

~~~text
3 phần tử
2 giá trị phân biệt
~~~

Không thể tính số giá trị phân biệt chỉ bằng một lần countLessEqual với ngưỡng đủ lớn. Kết quả khi ấy là độ dài đoạn.

Bài distinct cần thêm thông tin hoặc một cách xử lý khác, chẳng hạn dựa trên vị trí xuất hiện hoặc thuật toán offline. Danh sách đã sắp xếp có chứa thông tin về trùng lặp, nhưng liệt kê mọi giá trị phân biệt trong mỗi truy vấn có thể tốn tuyến tính theo số giá trị cần xét.


## 10. Cây theo miền giá trị: đổi trục chia để chọn hạng

Merge sort tree ở trên chia đôi chỉ số. Vì con trái chứa các vị trí bên trái, số phần tử ở con trái không cho biết bao nhiêu phần tử nhỏ hơn đáp án.

Ví dụ:

~~~text
A = [100, 1, 90, 2]
~~~

Nửa chỉ số trái [0, 2) chứa cả 100 và 1; nửa phải chứa 90 và 2. Không thể chọn nhánh chứa phần tử nhỏ thứ k chỉ từ độ dài hai nửa.

Một cây theo miền giá trị chia khác:

~~~text
nửa trái: các giá trị có hạng nhỏ hơn mid
nửa phải: các giá trị có hạng từ mid trở lên
~~~

Nếu biết có cLeft phần tử của đoạn hỏi thuộc nửa giá trị trái:

~~~text
nếu k <= cLeft:
    đáp án nằm ở nửa trái
ngược lại:
    đáp án nằm ở nửa phải
    k -= cLeft
~~~

Đây là bước chọn hạng trực tiếp: mỗi lần loại được một nửa miền giá trị.

### 10.1. Nén tọa độ giữ điều gì?

Cho:

~~~text
values = sorted unique(A)
rank(A[i]) = vị trí của A[i] trong values
~~~

Ví dụ:

~~~text
A      = [10, -5, 10, 7]
values = [-5, 7, 10]
ranks  = [2, 0, 2, 1]
~~~

Nén bảo toàn:

- Quan hệ bằng nhau.
- Quan hệ nhỏ hơn, lớn hơn.
- Thứ tự hạng.
- Số lần xuất hiện.

Nén không bảo toàn khoảng cách số học:

~~~text
10 - (-5) = 15
2 - 0 = 2
~~~

Vì vậy, nếu đề hỏi chênh lệch giữa hai giá trị, phải quay về values để tính bằng giá trị gốc.

Ngưỡng x không nhất thiết xuất hiện trong values. Để đếm giá trị < x, lấy:

~~~text
t = lower_bound(values, x) - values.begin()
~~~

rồi đếm các rank < t. Để đếm giá trị ≤ x, dùng upper_bound để có t và cũng đếm rank < t. Không dùng lower_bound(x)+1 như thể x chắc chắn có mặt.

Nếu cấu trúc chỉ dùng dữ liệu tĩnh, không bắt buộc đưa mọi ngưỡng truy vấn vào tập nén. Chỉ cần chuyển ngưỡng sang biên hạng bằng tìm kiếm nhị phân.

## 11. Wavelet tree: giữ thứ tự và ánh xạ đoạn xuống miền giá trị

Wavelet tree là một cách thực hiện cây chia theo giá trị nhưng vẫn giữ được đoạn chỉ số của truy vấn.

Phần này mô tả một biểu diễn thông dụng bằng mảng đếm tiền tố, không phải một cài đặt nén bit tối ưu.

### 11.1. Dãy cục bộ tại một nút

Sau nén, mỗi nút quản lý một miền hạng [vLow, vHigh). Nó nhận một dãy các rank thuộc miền ấy theo đúng thứ tự xuất hiện tương đối trong mảng.

Nếu miền còn nhiều hơn một hạng:

~~~text
mid = (vLow + vHigh) / 2
~~~

Chia ổn định dãy thành:

~~~text
dãy trái: các rank < mid, giữ nguyên thứ tự tương đối
dãy phải: các rank >= mid, giữ nguyên thứ tự tương đối
~~~

“Ổn định” là yêu cầu cốt lõi. Nó giúp một đoạn của dãy cha ánh xạ thành một đoạn liên tiếp trong mỗi dãy con sau khi lọc.

Không được sắp xếp toàn bộ dãy cục bộ theo giá trị rồi quên thứ tự cũ. Làm vậy mất thông tin cần để truy vấn một đoạn chỉ số bất kỳ.

### 11.2. Mảng pref tại một nút

Với dãy cục bộ S dài m, đặt:

~~~text
pref[0] = 0

pref[i+1] = pref[i] + (S[i] < mid ? 1 : 0)
~~~

pref[j] là số phần tử trong S[0..j) được chuyển sang con trái.

Nếu truy vấn hiện tại là đoạn cục bộ [l, r):

~~~text
leftL = pref[l]
leftR = pref[r]

rightL = l - pref[l]
rightR = r - pref[r]
~~~

Hai đoạn con:

~~~text
con trái: [leftL, leftR)
con phải: [rightL, rightR)
~~~

Số phần tử truy vấn đi trái:

~~~text
cLeft = pref[r] - pref[l]
~~~

Mọi ánh xạ đều O(1), không phải tìm kiếm nhị phân tại từng tầng.

### 11.3. Ví dụ ánh xạ

Dãy hạng tại một nút:

~~~text
S = [2, 0, 2, 1, 3]
miền [0, 4), mid = 2
~~~

Dãy trái và phải:

~~~text
left  = [0, 1]
right = [2, 2, 3]
~~~

Mảng tiền tố:

~~~text
pref = [0, 0, 1, 1, 2, 2]
~~~

Xét đoạn [1, 4) trong S, chứa [0, 2, 1]:

~~~text
leftL = pref[1] = 0
leftR = pref[4] = 2
-> left[0..2) = [0, 1]

rightL = 1 - pref[1] = 1
rightR = 4 - pref[4] = 2
-> right[1..2) = [2]
~~~

Hai phần giữ đúng những phần tử của đoạn hỏi theo từng nửa giá trị.

Nếu tìm phần tử nhỏ thứ 2, cLeft = 2 nên đi trái với k = 2. Nếu tìm phần tử nhỏ thứ 3, đi phải với k mới bằng 1.

### 11.4. Mã giả chọn hạng

~~~text
kth(node, l, r, k):
    yêu cầu 1 <= k <= r-l

    nếu miền giá trị của node chỉ có một hạng:
        trả hạng đó

    cLeft = pref[r] - pref[l]

    nếu k <= cLeft:
        trả kth(leftChild, pref[l], pref[r], k)

    trả kth(rightChild,
            l-pref[l], r-pref[r],
            k-cLeft)
~~~

Mỗi tầng chỉ đi một nhánh. Chiều cao là O(log σ), nên KTH tốn O(log σ) với các ánh xạ tiền tố O(1).

Đếm rank < t cũng có thể dùng cùng cách đi theo miền giá trị:

- Nếu cả miền nút < t, cộng toàn bộ r−l.
- Nếu cả miền nút ≥ t, đóng góp 0.
- Nếu t nằm trong miền, tiếp tục xuống và cộng nhánh nằm trọn bên dưới t khi cần.

Cách xử lý ngưỡng đi qua O(log σ) mức, thay vì tìm kiếm lại trong nhiều danh sách chỉ số.

### 11.5. Chi phí và lựa chọn biểu diễn

Ở mỗi mức của cây giá trị, mỗi phần tử tham gia vào một dãy cục bộ. Nếu xây bằng phân hoạch ổn định tuyến tính:

~~~text
thời gian dựng: O(n log σ)
KTH hoặc đếm theo ngưỡng: O(log σ)
~~~

Với pref lưu bằng số nguyên thông thường, bộ nhớ dữ liệu có bậc O(n log σ) từ máy khi σ ≥ 2. Cần tính thêm các đối tượng nút và biên mảng. Trường hợp σ = 1 chỉ có một lớp giá trị và có thể xử lý riêng trong O(n) hoặc ít dữ liệu phụ hơn tùy giao diện.

Những cài đặt wavelet tree hoặc wavelet matrix dùng bitvector cùng cấu trúc rank có thể giảm bộ nhớ theo bit. Không áp cận “n log σ bit” cho một chương trình đang lưu mọi pref bằng int 32 bit.

[USACO Guide: Wavelet Tree](https://usaco.guide/adv/wavelet) đối chiếu các cách xử lý truy vấn hạng trên dãy tĩnh, trong đó ánh xạ qua tổng tiền tố giúp tránh tìm kiếm nhị phân lặp ở mỗi tầng. Khi q chủ yếu là KTH và bộ nhớ phù hợp, cách chia theo giá trị này thường đáng cân nhắc hơn việc dùng nhiều lần đếm của merge sort tree cơ bản.

## 12. Cây tần suất bền vững theo tiền tố

Một hướng khác cũng chia theo miền hạng nhưng biểu diễn đoạn bằng hiệu hai tiền tố.

Sau nén, xây các phiên bản:

~~~text
root[0]: không có phần tử
root[i]: phân bố tần suất của A[0..i)
~~~

Mỗi lá của cây ứng với một rank. Giá trị ở lá là số lần rank ấy xuất hiện trong tiền tố; nút trong giữ tổng số phần tử ở miền giá trị nó quản lý.

### 12.1. Dựng phiên bản bằng sao chép đường đi

Khi thêm A[i] để tạo root[i+1]:

1. Đi từ gốc tới lá rank(A[i]).
2. Tạo bản sao các nút trên đường đi.
3. Tăng count thêm 1 ở các nút mới.
4. Chia sẻ những nhánh không đổi với phiên bản trước.

Không sao chép toàn bộ cây cho mỗi tiền tố.

Một lần thêm tạo O(log σ) nút mới với cách tính cho σ ≥ 2. Tổng dữ liệu thường là O(n log σ), cộng gốc các phiên bản và cấu trúc nền nếu có. Với chỉ một rank, mỗi phiên bản có thể chỉ cần một nút hoặc một số đếm tương ứng.

### 12.2. Đoạn [l, r) là hiệu hai phân bố

Với mọi miền giá trị X:

~~~text
count trong A[l..r) thuộc X
    = count(root[r], X) - count(root[l], X)
~~~

Ở đây root[i] đã được định nghĩa cho tiền tố độ dài i, nên dùng root[r] và root[l]. Không đổi thành root[l−1] trong code chỉ số 0 với đoạn nửa mở này.

Đây là hiệu số đếm tương ứng ở các nút cùng miền, không phải thao tác trừ hai con trỏ để tạo một cây mới.

### 12.3. Chọn hạng bằng hai gốc

Tại một miền giá trị, tính:

~~~text
cLeft = count(left(root[r])) - count(left(root[l]))
~~~

Nếu k ≤ cLeft, đi đồng thời vào hai con trái. Ngược lại, đi vào hai con phải và giảm k đi cLeft.

Mỗi bước loại nửa miền, nên một truy vấn KTH tốn O(log σ). Truy vấn đếm theo ngưỡng cũng có thể dùng hiệu hai gốc.

Các số đếm trong hiệu không âm vì root[l] là tiền tố nằm trong root[r] khi l ≤ r. Nếu chọn hai phiên bản lịch sử tùy ý không có quan hệ bao hàm, hiệu của chúng không nhất thiết là một đa tập hợp lệ để chọn hạng.

### 12.4. Ví dụ số đếm bên trái

Cho:

~~~text
A = [5, 1, 5, 3]
values = [1, 3, 5]
~~~

Hỏi KTH trên [1, 4), các giá trị [1, 5, 3].

Nếu gốc chia miền thành {1} và {3, 5}:

~~~text
count trái của root[4] = 1
count trái của root[1] = 0
cLeft = 1
~~~

- k = 1 đi trái và trả 1.
- k = 2 đi phải với k mới = 1, rồi chọn 3.
- k = 3 đi phải với k mới = 2, rồi chọn 5.

Cơ chế dùng phân bố tiền tố để chọn hạng trực tiếp được trình bày trong [cp-algorithms: Finding the k-th smallest number in a range](https://cp-algorithms.com/data_structures/segment_tree.html#finding-the-k-th-smallest-number-in-a-range). Cách đánh số root trong một cài đặt cần được xác định từ đầu để tránh trộn công thức chỉ số 1 với đoạn [l, r).

### 12.5. Bền vững không có nghĩa tự động hỗ trợ mọi cập nhật

Các phiên bản root[i] ở đây được tạo theo thứ tự thêm phần tử tiền tố của mảng tĩnh. Nếu một phần tử ở giữa mảng thay đổi, nhiều tiền tố phía sau có phân bố khác.

Không thể chỉ tạo một root mới rồi dùng nguyên bộ root[0..n] cũ để trả lời mọi đoạn của mảng đã cập nhật. Một cấu trúc bền vững có thể lưu lịch sử cập nhật, nhưng cách giảm đoạn thành hiệu hai tiền tố phải được thiết kế đúng cho bài toán cụ thể.

## 13. Dùng offline sweep khi chỉ cần đếm theo ngưỡng

Nếu toàn bộ truy vấn có dạng:

~~~text
đếm A[i] <= x với l <= i < r
~~~

và được phép đổi thứ tự xử lý, có một hướng khác:

1. Sắp các vị trí i theo giá trị A[i] tăng dần.
2. Sắp truy vấn theo x tăng dần.
3. Duy trì Fenwick tree trên chỉ số.
4. Trước truy vấn ngưỡng x, kích hoạt mọi vị trí có A[i] ≤ x bằng cách cộng 1.
5. Tổng Fenwick trên [l, r) là đáp án.

Khi ngưỡng tăng, mỗi vị trí chỉ được kích hoạt một lần. Tổng thời gian:

~~~text
O((n+q) log(n+q))
~~~

với cách gộp chi phí sắp xếp và Fenwick; bộ nhớ O(n+q).

Quan hệ ở biên rất quan trọng:

- Đếm ≤ x: kích hoạt cả A[i] = x trước khi trả lời.
- Đếm < x: chưa kích hoạt các giá trị bằng x.

Với truy vấn miền [low, high], có thể tách thành đếm ≤ high trừ đếm < low và xử lý hai loại sự kiện đúng thứ tự. Không cần dùng low−1 nếu giá trị có thể ở biên kiểu số.

Cách sweep trả lời theo thứ tự ngưỡng rồi lưu về id, nên không dùng trực tiếp nếu truy vấn tiếp theo phụ thuộc đáp án trước và chưa thể biết trước ngưỡng.

Đây là một khác biệt quan trọng so với merge sort tree tĩnh: cả hai đều có thể xử lý đếm theo giá trị, nhưng merge sort tree trả từng truy vấn theo thứ tự bất kỳ, còn sweep dùng thứ tự offline để giảm bộ nhớ và thời gian.

## 14. Nếu cần cập nhật điểm

### 14.1. Sửa vector đã sắp xếp không còn rẻ

Một cập nhật A[p] = newValue ảnh hưởng các nút trên đường từ lá p lên gốc. Có O(log n) nút như vậy, nhưng mỗi danh sách vector cần xóa một bản giá trị cũ và chèn giá trị mới đúng vị trí.

Tìm vị trí bằng lower_bound chỉ tốn O(log n), nhưng xóa hoặc chèn vào giữa vector phải dịch nhiều phần tử. Riêng danh sách ở gốc có thể cần O(n) bước.

Vì vậy, không được kết luận “cập nhật chỉ đi O(log n) nút nên mất O(log² n)” cho phiên bản vector tĩnh.

### 14.2. multiset hỗ trợ ứng viên nhưng không tự có đếm hạng nhanh

Thay danh sách bằng multiset có thể hỗ trợ:

- Tìm lower_bound bằng hàm thành viên.
- Xóa đúng một bản giá trị cũ.
- Chèn một bản giá trị mới.

Mỗi nút xử lý các thao tác đó trong O(log n), nên cập nhật điểm và truy vấn NEXT có thể có cận O(log² n) theo cách lồng cây thông thường.

Nhưng truy vấn đếm ≤ x cần số phần tử đứng trước upper_bound. Với std::multiset, iterator không có phép trừ ngẫu nhiên:

~~~cpp
auto it = values.upper_bound(x);
auto count = distance(values.begin(), it);
~~~

distance ở đây có thể tốn tuyến tính theo số iterator phải đi qua. std::multiset không tự cung cấp thao tác order_of_key trong O(log n).

Ngoài ra, dùng hàm upper_bound tổng quát trên iterator cây không đem lại số bước di chuyển iterator hằng như trên vector. Khi tìm khóa trong multiset, nên dùng hàm thành viên; nhưng điều đó vẫn không giải quyết chi phí đếm hạng.

Nếu dữ liệu có bản sao, lệnh:

~~~cpp
values.erase(oldValue);
~~~

xóa mọi bản bằng oldValue trong multiset. Để xóa đúng một phần tử cập nhật, tìm một iterator rồi erase iterator đó, sau khi xác nhận nó tồn tại.

### 14.3. Những hướng động phù hợp hơn

Một số lựa chọn tùy ràng buộc:

- Mỗi nút giữ một cây cân bằng có kích thước cây con để hỗ trợ đếm hạng.
- Dùng khóa (value, uniqueId) để phân biệt bản sao nếu cấu trúc order statistic yêu cầu khóa duy nhất.
- Nếu biết trước mọi giá trị cập nhật, gom các giá trị có thể xuất hiện tại từng nút rồi dùng Fenwick cục bộ để giữ tần suất.
- Dùng một cấu trúc hai chiều động hoặc một cách xử lý offline khác phù hợp với loại truy vấn.

Với cách gom trước và Fenwick cục bộ, cập nhật đi qua O(log n) nút ngoài; mỗi nút tìm tọa độ và sửa tần suất trong một danh sách cục bộ. Chi phí có thể được mô tả theo tích hai logarit, nhưng bộ nhớ phụ thuộc cả những giá trị từ các cập nhật đã gom, không chỉ n giá trị ban đầu.

Nếu có U cập nhật và mỗi giá trị dự kiến được đưa lên O(log n) nút, một cận dữ liệu ứng viên là O((n+U) log n) trước khi loại trùng theo nút. Không tiếp tục ghi O(n log n) khi U cũng đóng góp nhiều tọa độ mới.

Đây là các cấu trúc khác với chương trình static trong bài. Chỉ sửa một kiểu container rồi giữ nguyên mọi lập luận chi phí thường không đủ.

## 15. Có thể giảm một logarit bằng liên kết tìm kiếm

Merge sort tree cơ bản phải tìm kiếm nhị phân trong nhiều danh sách. Một biến thể có thể lưu thêm ánh xạ giữa vị trí trong danh sách cha và vị trí tương ứng trong danh sách con.

Ví dụ, với một ngưỡng x:

1. Tìm số phần tử < x ở danh sách gốc.
2. Từ vị trí biên ấy, tra các mảng liên kết để biết biên tương ứng ở hai con.
3. Khi đi xuống, truyền biên bằng O(1), không tìm nhị phân lại tại mỗi nút.

Một cách xây liên kết là trong lúc merge, lưu số phần tử từ con trái xuất hiện trong mỗi tiền tố của danh sách cha. Với tiền tố dài p:

~~~text
pLeft = số phần tử từ con trái trong tiền tố p
pRight = p - pLeft
~~~

Nếu p là lower_bound hoặc upper_bound của ngưỡng trong cha, các vị trí ánh xạ cho đúng số phần tử thỏa cùng ngưỡng ở các con. Phải có ánh xạ cho cả biên 0 và biên bằng độ dài danh sách, không chỉ cho từng phần tử.

Với các liên kết được xây đúng, truy vấn đếm ngưỡng hoặc tìm ứng viên có thể giảm từ O(log² n) xuống O(log n): một lần tìm kiếm ở gốc, rồi các lần truyền biên và ghé nút.

Đổi lại, cần thêm mảng ánh xạ ở các nút, khiến hệ số bộ nhớ tăng. Chương trình của bài không chứa các liên kết này, nên các truy vấn cơ bản của nó vẫn có cận O(log² n).

Kỹ thuật liên kết nhiều tìm kiếm có liên quan đến fractional cascading. Không được chỉ ghi tên kỹ thuật trong phần phân tích rồi gán cận O(log n) cho một code vẫn gọi lower_bound độc lập ở mỗi nút.

## 16. Chọn cấu trúc theo yêu cầu chính

Các cận dưới đây dành cho dữ liệu tĩnh và các biểu diễn tiêu chuẩn đã được mô tả. σ là số giá trị phân biệt sau nén, các số đếm dùng kiểu máy cố định.

| Nhu cầu | Hướng phù hợp để cân nhắc | Chi phí truy vấn điển hình |
|---|---|---|
| Min hoặc max đoạn | Sparse table, segment tree | O(1) với sparse table tĩnh |
| Đếm theo ngưỡng, cần trả từng truy vấn ngay | Merge sort tree | O(log² n) |
| Giá trị nhỏ nhất ≥ x trong đoạn | Merge sort tree | O(log² n) |
| KTH bằng chương trình cơ bản của bài | Merge sort tree + tìm nhị phân giá trị | O(log σ log² n) |
| Nhiều truy vấn KTH tĩnh | Wavelet tree | O(log σ) |
| KTH và đếm qua phân bố tiền tố | Cây tần suất bền vững | O(log σ) |
| Chỉ đếm ngưỡng, được sắp lại truy vấn | Sweep theo giá trị + Fenwick | O(log n) sau khi sắp |
| Đếm với cập nhật điểm | Cấu trúc có đếm hạng động hoặc nén trước các cập nhật | Phụ thuộc thiết kế |
| Đếm giá trị phân biệt | Cần thêm kỹ thuật cho trùng lặp | Không phải một count ngưỡng thông thường |

Nếu chỉ có ít truy vấn, sắp một bản sao của đoạn hoặc duyệt trực tiếp có thể đủ. Nếu n lớn nhưng σ rất nhỏ, bảng tần suất tiền tố theo từng giá trị có thể là lựa chọn đơn giản, với bộ nhớ O(nσ); chỉ dùng khi tích này thật sự nhỏ.

Nếu bài chỉ hỏi tần suất đúng một giá trị x trong đoạn, có thể lưu danh sách vị trí xuất hiện của từng giá trị. Hai tìm kiếm nhị phân trong danh sách vị trí của x cho số lần xuất hiện trong [l, r), không cần lưu mọi danh sách merge sort tree.

Chọn theo câu hỏi cụ thể giúp tránh dùng một cấu trúc O(n log n) bộ nhớ cho bài có lời giải O(n) bộ nhớ ngắn hơn.

## 17. Tự tạo ca kiểm thử

Phần này hướng dẫn kiểm tra cài đặt của người học, không thay thế lập luận đúng của cấu trúc.

### 17.1. Một phần tử và đoạn rỗng

Với A = [−1]:

~~~text
LE 0 1 -1       -> 1
LE 0 1 -2       -> 0
BETWEEN 0 1 -1 -1 -> 1
NEXT 0 1 -1     -> -1
NEXT 0 1 0      -> NONE
KTH 0 1 1       -> -1
KTH 0 1 0       -> NONE
KTH 0 1 2       -> NONE
~~~

Giá trị −1 là kết quả hợp lệ, nên không thể dùng nó làm dấu hiệu không có đáp án.

Với mọi l hợp lệ:

~~~text
LE l l x -> 0
NEXT l l x -> NONE
KTH l l 1 -> NONE
~~~

### 17.2. Giá trị trùng nhau

Dùng:

~~~text
A = [4, 4, 4, 4]
~~~

Trên [0, 4):

~~~text
count < 4 = 0
count <= 4 = 4
count == 4 = 4
KTH với k=1,2,3,4 đều bằng 4
~~~

Ca này phát hiện việc dùng set thay cho danh sách có bản sao, dùng lower_bound nhầm chỗ upper_bound hoặc tìm KTH bằng điều kiện số đếm phải đúng bằng k.

### 17.3. Ngưỡng không xuất hiện

Dùng:

~~~text
A = [-10, 0, 20]
~~~

Thử các ngưỡng:

~~~text
-11, -10, -5, 0, 7, 20, 21
~~~

Chúng lần lượt nằm dưới min, bằng giá trị, giữa hai giá trị và trên max.

Với x = 7:

~~~text
count < 7 = 2
count <= 7 = 2
NEXT >= 7 = 20
~~~

Nén tọa độ hoặc tìm kiếm nhị phân phải xử lý được ngưỡng không nằm trong danh sách giá trị.

### 17.4. Các loại đoạn chỉ số

Nên có:

- n = 1, 2, 3.
- n ngay trước và sau lũy thừa 2.
- Đoạn toàn mảng.
- Đoạn chỉ thuộc một nửa cây.
- Đoạn cắt qua điểm giữa.
- Đoạn một phần tử ở đầu hoặc cuối.
- Đoạn rỗng ở 0 hoặc n.

Nếu chỉ thử toàn mảng, nhiều truy vấn chỉ tìm ở gốc nên có thể không phát hiện lỗi đệ quy phân hoạch.

### 17.5. Biên kiểu số

Nếu miền đầu vào cho phép, thử ngưỡng bằng giá trị nhỏ nhất và lớn nhất của kiểu. Code dùng lower_bound/upper_bound trực tiếp phải hoạt động mà không tính x+1 hay x−1.

Với dữ liệu chứa những giá trị rất xa nhau, tìm KTH trên chỉ số của values giúp tránh lỗi tính mid = (lowValue+highValue)/2. Không dùng phép trừ giữa hai giá trị gốc để suy ra độ lớn miền sau nén.

### 17.6. Đối chiếu với đoạn đã sắp

Với n nhỏ, cho mỗi truy vấn [l, r):

1. Sao chép A[l..r) thành một vector b.
2. Sắp xếp b.
3. Đếm trực tiếp hoặc dùng tìm kiếm nhị phân trong b để làm chuẩn.
4. Với KTH hợp lệ, lấy b[k−1].
5. Với NEXT, lấy phần tử đầu tiên ≥ x nếu có.

Có thể kiểm tra mọi đoạn trên một mảng nhỏ, bao gồm đoạn rỗng nếu giao diện cho phép. Với n từ 1 đến 20 và các giá trị trong [−5, 5], số bản sao nhiều giúp chạm các lỗi ở biên bằng nhau.

Khi sai, lưu mảng, l, r, ngưỡng hoặc k, đáp án nhận được và đáp án chuẩn. Nếu lỗi chỉ xuất hiện ở một lệnh, không cần giữ cả một chuỗi truy vấn không ảnh hưởng dữ liệu vì mảng static và truy vấn không đổi cây.

### 17.7. Các đẳng thức giúp khoanh vùng lỗi

Với cùng đoạn và giá trị x:

~~~text
0 <= C_lt(x) <= C_le(x) <= r-l

countEqual(x) = C_le(x) - C_lt(x)

countGreater(x) + C_le(x) = r-l
~~~

Với l ≤ m ≤ r:

~~~text
C_le(l, r, x)
    = C_le(l, m, x) + C_le(m, r, x)
~~~

Nếu v là KTH hợp lệ:

~~~text
C_lt(l, r, v) < k <= C_le(l, r, v)
~~~

Nếu NEXT trả v:

~~~text
v >= x
countEqual(l, r, v) > 0
không có phần tử của đoạn trong [x, v)
~~~

Các tính chất này giúp xác định phần đếm hay phần tìm kiếm giá trị bị lỗi. Tuy vậy, chúng nên đi cùng đối chiếu dữ liệu nhỏ, vì một số lỗi có thể vẫn thỏa vài bất đẳng thức.

## 18. Đọc kết quả sai hoặc vượt giới hạn từ hệ thống chấm

| Biểu hiện | Điểm nên kiểm tra |
|---|---|
| Chỉ sai khi giá trị bằng ngưỡng | Nhầm lower_bound và upper_bound |
| Số đếm thiếu khi có bản sao | Đã unique danh sách nút hoặc dùng set |
| Đếm quá nhiều trên đoạn cắt giữa | Cộng cả nút cha và con hoặc hai phần bị chồng |
| NEXT trả giá trị nhưng không nhỏ nhất | Chưa lấy min của các ứng viên |
| NEXT trả vị trí thay vì giá trị | Trộn hai định nghĩa truy vấn |
| KTH sai khi có nhiều giá trị bằng nhau | Dùng điều kiện count == k hoặc chọn hạng phân biệt |
| KTH lệch một hạng | Trộn k bắt đầu từ 0 với k bắt đầu từ 1 |
| Ngưỡng biên làm kết quả lạ | Tràn x+1 hoặc low−1 |
| Cập nhật vector quá chậm | Đã bỏ qua chi phí dịch phần tử |
| Đếm bằng multiset quá chậm | distance trên iterator không phải O(log n) |
| Vượt bộ nhớ dù số giá trị có vẻ đủ | Chưa tính đối tượng vector, capacity và các bản sao phụ |

Khi vượt thời gian, trước hết đếm loại truy vấn. Một code trả LE trong O(log² n) nhưng trả KTH trong O(log³ n) có thể chạy rất khác giữa hai bộ cùng n và q.

Kiểm tra build có dùng merge hay gọi sort độc lập tại mọi nút. Kiểm tra truy vấn có vô tình chép toàn bộ vector bằng giá trị thay vì đọc qua const reference. Một dòng như:

~~~cpp
auto v = sorted[node];
~~~

sao chép danh sách; còn:

~~~cpp
const auto& v = sorted[node];
~~~

chỉ tạo tham chiếu để đọc.

Nếu dùng cài đặt đệ quy, độ sâu là O(log n), khác với DFS trên một cây có thể dài n. Lỗi truy cập thường nên tìm ở chỉ số con, điều kiện đoạn và kích thước vùng lưu, trước khi kết luận do độ sâu ngăn xếp.

## 19. Bài tập tự luyện

Hãy làm trước khi xem phần đối chiếu. Dùng chỉ số từ 0, đoạn [l, r) và hạng k từ 1.

### Bài 1. Phân biệt các số đếm

Cho:

~~~text
A = [6, 2, 6, 1, 4, 2]
~~~

Trên đoạn [1, 6), tính:

- Số phần tử < 2.
- Số phần tử ≤ 2.
- Số phần tử bằng 2.
- Số phần tử thuộc miền [2, 4].
- NEXT với x = 3.
- KTH với k = 4.

### Bài 2. Kiểm tra điều kiện chọn hạng

Một đoạn sau sắp xếp là:

~~~text
[1, 1, 1, 5, 9]
~~~

Với k = 2, tính C_lt và C_le tại đáp án. Vì sao điều kiện C_le = k không có nghiệm phù hợp tại giá trị đáp án?

### Bài 3. Ánh xạ trong wavelet tree

Một nút chia miền rank tại mid = 2 và có:

~~~text
S = [3, 0, 1, 3, 2, 1]
~~~

Dựng pref đếm rank < 2. Với đoạn cục bộ [1, 5), tìm hai đoạn con và cLeft. KTH k = 3 đi nhánh nào, với hạng mới bao nhiêu?

### Bài 4. Hiệu hai tiền tố

Cho A = [3, 1, 3, 2]. Các root[i] giữ phân bố của tiền tố độ dài i.

Muốn chọn hạng trên [1, 4), cần dùng hai root nào? Trong miền giá trị {1, 2}, số đếm ở hai root và hiệu là bao nhiêu?

### Bài 5. Nhận diện cập nhật không rẻ

Một người thay vector tại nút bằng multiset rồi đếm bằng:

~~~cpp
distance(node.begin(), node.upper_bound(x))
~~~

Họ khẳng định mỗi nút mất O(log n). Hãy chỉ ra bước nào chưa có cận đó và nêu một loại dữ liệu cần thêm để đếm hạng nhanh.

### Bài 6. Giá trị và vị trí

Cho A = [9, 4, 7, 5], hỏi trên [0, 4) với x = 5:

- Giá trị nhỏ nhất ≥ x là gì?
- Vị trí đầu tiên có A[i] ≥ x là gì?

Vì sao hai bài không nên dùng chung một tên hàm mơ hồ?

## 20. Phần tự đối chiếu

### Bài 1

Đoạn [1, 6) là:

~~~text
[2, 6, 1, 4, 2]
~~~

Dãy sắp xếp:

~~~text
[1, 2, 2, 4, 6]
~~~

Do đó:

~~~text
số phần tử < 2 = 1
số phần tử <= 2 = 3
số phần tử == 2 = 2
số phần tử trong [2, 4] = 3
NEXT >= 3 = 4
KTH k=4 = 4
~~~

### Bài 2

Đáp án nhỏ thứ 2 là 1:

~~~text
C_lt(1) = 0
C_le(1) = 3
0 < 2 <= 3
~~~

Số đếm nhảy từ 0 lên 3 tại giá trị 1, nên không cần và cũng không có C_le(1) = 2. Tìm giá trị nhỏ nhất có C_le ≥ k mới là điều kiện đúng.

### Bài 3

Các rank đi trái là 0, 1, 1:

~~~text
pref = [0, 0, 1, 2, 2, 2, 3]

left  = [0, 1, 1]
right = [3, 3, 2]
~~~

Với [1, 5):

~~~text
left range
    = [pref[1], pref[5])
    = [0, 2)

right range
    = [1-pref[1], 5-pref[5])
    = [1, 3)

cLeft = 2
~~~

k = 3 lớn hơn cLeft, nên đi phải với k mới = 1. Đoạn gốc chứa [0, 1, 3, 2], phần tử nhỏ thứ 3 là rank 2; đó là phần tử nhỏ nhất của phần phải [3, 2].

### Bài 4

Dùng root[4] và root[1], vì:

~~~text
A[1..4) = tiền tố độ dài 4 bỏ tiền tố độ dài 1
~~~

Trong miền {1, 2}:

~~~text
root[4] có 2 phần tử: 1 và 2
root[1] có 0 phần tử, vì tiền tố chỉ chứa 3

hiệu = 2
~~~

Không dùng root[0] như thể l là chỉ số bắt đầu từ 1.

### Bài 5

upper_bound thành viên của multiset tìm khóa theo thời gian logarit. Nhưng distance phải đi qua các iterator hai chiều từ begin tới vị trí tìm được, có thể tuyến tính theo số phần tử.

Để đếm hạng nhanh, cần dữ liệu như kích thước cây con trong một cây order statistic, hoặc một bảng tần suất có truy vấn tiền tố hiệu quả sau khi nén tọa độ.

### Bài 6

~~~text
giá trị nhỏ nhất >= 5 là 5
vị trí đầu tiên có A[i] >= 5 là 0, giá trị tại đó là 9
~~~

Một hàm trả giá trị kế tiếp theo thứ tự giá trị khác một hàm trả vị trí đầu tiên theo thứ tự chỉ số. Tên như nextAtLeast và firstPositionAtLeast giúp người đọc biết chính xác kết quả cần nhận.

## 21. Những quyết định cần chốt trước khi cài đặt

Với một bài truy vấn theo giá trị trên đoạn, hãy xác định:

1. Mảng tĩnh hay có cập nhật?
2. Cần đếm vị trí, đếm giá trị phân biệt hay trả về một giá trị?
3. Biên chỉ số và biên giá trị là đóng hay nửa mở?
4. Hạng k bắt đầu từ 0 hay 1, có tính bản sao hay không?
5. Có cần trả từng truy vấn ngay, hay được sắp lại offline?
6. Số lượng truy vấn KTH có khiến O(log³ n) quá lớn không?
7. Bộ nhớ đã tính mọi bản sao danh sách và chi phí container chưa?
8. Cấu trúc bên trong có thật sự hỗ trợ đếm hạng, hay chỉ hỗ trợ tìm khóa?

Merge sort tree theo chỉ số là một cách rõ ràng để giữ các danh sách giá trị và trả lời truy vấn ngưỡng. Khi nhiệm vụ chính là chọn hạng, chia theo miền giá trị giúp đi trực tiếp đến đáp án bằng số đếm bên trái. Hiểu trục mà cấu trúc chia và thông tin mà mỗi nút giữ là cơ sở để chọn lời giải đúng với thời gian, bộ nhớ và kiểu truy vấn của đề.
