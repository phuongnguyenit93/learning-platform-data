# Sử dụng sparse table cho dữ liệu tĩnh và phép toán phù hợp

Sparse table lưu trước kết quả trên các đoạn có độ dài là lũy thừa của 2. Khi mảng không thay đổi và phép toán phù hợp, một truy vấn đoạn có thể được trả lời bằng hai lần đọc bảng và một phép gộp.

Điểm cần kiểm tra trước khi chọn cấu trúc này là tính chất của phép toán. Phép min cho phép gộp hai đoạn chồng nhau vì đọc lại cùng một phần tử không làm đổi giá trị nhỏ nhất. Phép cộng thì không: phần giao bị cộng hai lần. Cùng một bảng các đoạn lũy thừa của 2 có thể phục vụ cả hai phép toán, nhưng cách truy vấn và chi phí khác nhau.

Bài học xây dựng lời giải truy vấn giá trị nhỏ nhất trên đoạn, giải thích vì sao công thức đúng, rồi mở rộng sang max, gcd, AND, OR và các trạng thái khác. Các lựa chọn được gắn với ràng buộc thời gian, bộ nhớ và cách tự tạo ca kiểm thử trong lập trình thi đấu.

## 1. Khi nào nên nghĩ đến sparse table?

Xét bài toán:

- Có mảng A gồm n phần tử.
- Có q truy vấn, mỗi truy vấn yêu cầu giá trị nhỏ nhất trên một đoạn.
- Sau khi đọc mảng, không có thao tác thay đổi phần tử.

Nếu duyệt toàn bộ đoạn cho mỗi truy vấn, một truy vấn tốn O(n) trong trường hợp xấu nhất. Với n và q đều khoảng 200 000, cách này có thể phải xét hàng chục tỉ phần tử.

Segment tree có thể xử lý bài toán với O(n) xây dựng và O(log n) cho một truy vấn. Tuy nhiên, nếu không cần cập nhật, ta có thể dành nhiều thời gian và bộ nhớ tiền xử lý hơn để giảm chi phí truy vấn xuống O(1).

Những dấu hiệu thuận lợi cho sparse table:

1. Dữ liệu dùng để trả lời truy vấn giữ nguyên.
2. Có nhiều truy vấn trên các đoạn bất kỳ.
3. Kết quả của hai đoạn ghép được từ kết quả của từng đoạn.
4. Với công thức hai khối chồng nhau, việc lặp lại cùng một kết quả không làm thay đổi đáp án.
5. Bộ nhớ O(n log n) nằm trong giới hạn của đề.

“Tĩnh” nói về dữ liệu, không yêu cầu biết trước mọi truy vấn. Có thể xây bảng rồi đọc và trả lời từng truy vấn ngay khi nó xuất hiện. Nếu biên truy vấn được giải mã từ đáp án trước, sparse table vẫn sử dụng được, miễn mảng không thay đổi.

Tên “sparse table” cũng không có nghĩa mảng đầu vào phải có nhiều số 0 hay ít phần tử khác 0. Bảng chọn lưu các độ dài 1, 2, 4, 8, … thay vì lưu đáp án cho mọi đoạn trong số O(n²) đoạn có thể có.

## 2. Thống nhất quy ước đoạn

Toàn bài dùng chỉ số bắt đầu từ 0 và đoạn nửa mở:

~~~text
[l, r) = các vị trí l, l+1, ..., r-1
~~~

Độ dài:

~~~text
len = r - l
~~~

Ví dụ với:

~~~text
chỉ số: 0  1  2  3  4  5  6
A:      8  3  6  1  5  2  7
~~~

Đoạn [1, 5) chứa [3, 6, 1, 5], độ dài 4 và min bằng 1.

Bài RMQ trong phần cài đặt chỉ chấp nhận đoạn không rỗng:

~~~text
0 <= l < r <= n
~~~

Min của đoạn rỗng không được định nghĩa trong giao diện này. Không gọi logarit của r−l khi l = r. Nếu một bài khác cần hỗ trợ đoạn rỗng, phải thiết kế kết quả rỗng hoặc phần tử đơn vị rõ ràng thay vì để nó vô tình đi vào công thức.

Nếu đề cho đoạn đóng [L, R] với chỉ số từ 1, đoạn tương ứng trong chương trình là:

~~~text
[L-1, R)
~~~

Chỉ giảm L đi 1; R đã là biên phải không thuộc đoạn theo chỉ số 0. Ví dụ [2, 4] của đề chứa các phần tử thứ 2, 3, 4 và trở thành [1, 4).

Nếu đề cho đoạn đóng [L, R] với chỉ số từ 0, phải chuyển thành [L, R+1). Hai trường hợp này không dùng chung một quy tắc giảm cả hai biên.

## 3. Hai tính chất đại số quyết định cách dùng

Gọi phép gộp là op(x, y). x và y có thể là giá trị đơn lẻ hoặc dữ liệu tổng hợp của hai đoạn.

### 3.1. Tính kết hợp

Phép toán có tính kết hợp nếu:

~~~text
op(op(x, y), z) = op(x, op(y, z))
~~~

Tính chất này cho phép chia một đoạn thành các khối rồi gộp kết quả, miễn vẫn giữ đúng thứ tự phần tử.

Ví dụ:

~~~text
min(min(x, y), z) = min(x, min(y, z))
(x + y) + z = x + (y + z)
gcd(gcd(x, y), z) = gcd(x, gcd(y, z))
~~~

Các đẳng thức về cộng được hiểu trên miền số mà phép tính không bị tràn. Với số thực dấu phẩy động, thay cách nhóm phép cộng có thể thay đổi sai số; cần xét yêu cầu của đề trước khi áp dụng các lập luận số nguyên một cách máy móc.

Phép trừ không có tính kết hợp:

~~~text
(8 - 3) - 1 = 4
8 - (3 - 1) = 6
~~~

Vì vậy, không thể thay phép min bằng phép trừ trong công thức dựng bảng và kỳ vọng bảng biểu diễn cùng một phép trừ tuần tự theo đề.

### 3.2. Tính lũy đẳng

Phép toán có tính lũy đẳng nếu:

~~~text
op(x, x) = x
~~~

Một số ví dụ:

~~~text
min(x, x) = x
max(x, x) = x
gcd(x, x) = x, với x không âm
x AND x = x
x OR x = x
~~~

Phép cộng không lũy đẳng nói chung:

~~~text
5 + 5 = 10, không phải 5
~~~

XOR cũng không lũy đẳng:

~~~text
5 XOR 5 = 0
~~~

Hai tính chất có vai trò khác nhau:

| Điều kiện | Vai trò |
|---|---|
| Kết hợp | Cho phép dựng đáp án đoạn lớn từ hai nửa và gộp các khối |
| Lũy đẳng | Cho phép dùng công thức hai khối có phần giao bị xử lý lặp |

Tính giao hoán, tức op(x, y) = op(y, x), không thay thế được tính lũy đẳng. Cộng và XOR đều giao hoán nhưng vẫn không dùng được công thức hai khối chồng nhau theo cách thông thường.

Ngược lại, khi chứng minh công thức hai khối bằng tính kết hợp và lũy đẳng, không cần giả định giao hoán. Điều quan trọng là kết quả đoạn bên trái được đặt trước kết quả đoạn bên phải, và phần bị lặp tạo thành hai bản liên tiếp của cùng một khối.

## 4. Bảng lưu những gì?

Định nghĩa:

~~~text
st[k][i] = kết quả trên đoạn [i, i + 2^k)
~~~

Trong bài RMQ:

~~~text
st[k][i] = min(A[i], A[i+1], ..., A[i+2^k-1])
~~~

Một ô chỉ có nghĩa khi:

~~~text
0 <= i
i + 2^k <= n
~~~

Tầng 0 lưu các đoạn một phần tử:

~~~text
st[0][i] = A[i]
~~~

Đoạn độ dài 2^k được chia thành hai nửa liên tiếp, mỗi nửa dài 2^(k−1):

~~~text
[i, i + 2^k)
= [i, i + 2^(k-1))
  nối với
  [i + 2^(k-1), i + 2^k)
~~~

Suy ra công thức dựng bảng:

~~~text
st[k][i]
    = op(st[k-1][i],
         st[k-1][i + 2^(k-1)])
~~~

Với min:

~~~text
st[k][i]
    = min(st[k-1][i],
          st[k-1][i + 2^(k-1)])
~~~

Hai nửa trong công thức dựng bảng không chồng nhau. Chỉ riêng bước xây dựng này chưa cần tính lũy đẳng; tính kết hợp đủ để ghép đáp án của hai nửa theo thứ tự.

### 4.1. Ví dụ dựng các tầng

Với A = [8, 3, 6, 1, 5, 2, 7]:

| Tầng k | Độ dài 2^k | Các ô hợp lệ từ trái sang phải |
|---:|---:|---|
| 0 | 1 | 8, 3, 6, 1, 5, 2, 7 |
| 1 | 2 | 3, 3, 1, 1, 2, 2 |
| 2 | 4 | 1, 1, 1, 1 |

Ví dụ:

~~~text
st[1][4]
= min(st[0][4], st[0][5])
= min(5, 2)
= 2

st[2][1]
= min(st[1][1], st[1][3])
= min(3, 1)
= 1
~~~

Vì n = 7, không có đoạn độ dài 8. Tầng cao nhất là k = 2.

Sparse table lưu đoạn bắt đầu tại mọi vị trí hợp lệ, không chỉ các vị trí chia hết cho độ dài khối. Chẳng hạn st[2][1] ứng với [1, 5) vẫn tồn tại. Đây là điểm giúp hai khối truy vấn có thể bám chính xác vào hai biên l và r.

### 4.2. Số tầng

Với n ≥ 1:

~~~text
K = floor(log2(n)) + 1
~~~

Các tầng có chỉ số từ 0 đến K−1.

Ví dụ:

| n | Tầng cao nhất | Số tầng |
|---:|---:|---:|
| 1 | 0 | 1 |
| 2 | 1 | 2 |
| 3 | 1 | 2 |
| 4 | 2 | 3 |
| 7 | 2 | 3 |
| 8 | 3 | 4 |

Không nhầm “tầng cao nhất” với “số tầng”. Nếu n là lũy thừa của 2, vẫn cần chứa tầng tương ứng với đúng độ dài n.

## 5. Truy vấn bằng hai khối chồng nhau

Xét đoạn không rỗng [l, r), độ dài m = r−l. Chọn:

~~~text
k = floor(log2(m))
p = 2^k
~~~

Theo định nghĩa:

~~~text
p <= m < 2*p
~~~

Lấy hai khối:

~~~text
khối trái: [l, l+p)
khối phải: [r-p, r)
~~~

Cả hai đều có độ dài p và nằm hoàn toàn trong [l, r). Chúng phủ hết đoạn cần hỏi vì:

~~~text
r - p <= l + p
~~~

Thực tế, với cách chọn p ở trên, hai khối có phần giao không rỗng. Nếu m = p, hai khối trùng nhau hoàn toàn. Nếu p < m < 2p, phần giao có độ dài 2p−m.

Công thức RMQ:

~~~text
rangeMin(l, r)
    = min(st[k][l], st[k][r-p])
~~~

Chỉ đọc hai ô ở cùng một tầng.

### 5.1. Ví dụ với đoạn dài 6

Với mảng minh họa, truy vấn [1, 7):

~~~text
m = 6
k = 2
p = 4

khối trái: [1, 5) -> [3, 6, 1, 5]
khối phải: [3, 7) -> [1, 5, 2, 7]
~~~

Sơ đồ theo vị trí:

~~~text
đoạn hỏi:    1  2  3  4  5  6
khối trái:  [1  2  3  4]
khối phải:        [3  4  5  6]
~~~

Các vị trí 3 và 4 xuất hiện trong cả hai khối. Min của phần giao bị xét hai lần nhưng giá trị nhỏ nhất không đổi:

~~~text
min(st[2][1], st[2][3])
= min(1, 1)
= 1
~~~

### 5.2. Vì sao được phép lặp phần giao?

Nếu hai khối không trùng hoàn toàn, chia đoạn hỏi thành ba phần liên tiếp:

~~~text
P: phần chỉ thuộc khối trái
Q: phần giao
R: phần chỉ thuộc khối phải
~~~

Gọi kết quả của chúng là pVal, qVal, rVal. Hai khối có kết quả:

~~~text
khối trái: op(pVal, qVal)
khối phải: op(qVal, rVal)
~~~

Gộp hai khối và dùng tính kết hợp:

~~~text
op(op(pVal, qVal), op(qVal, rVal))
= pVal op qVal op qVal op rVal
~~~

Nhờ lũy đẳng:

~~~text
qVal op qVal = qVal
~~~

nên kết quả trở thành:

~~~text
pVal op qVal op rVal
~~~

Đó là kết quả của đoạn hỏi. Không cần đảo thứ tự các phần.

Nếu hai khối trùng hoàn toàn, công thức chỉ gộp kết quả đoạn với chính nó; tính lũy đẳng tiếp tục bảo đảm đáp án không đổi.

Đây cũng là giới hạn quan trọng của cách truy vấn này. [cp-algorithms: Sparse Table](https://cp-algorithms.com/data_structures/sparse-table.html#range-minimum-queries-rmq) trình bày cách dùng hai khối chồng nhau cho RMQ và phân biệt nó với cách tách khối không giao nhau khi tính tổng. Khi đổi phép toán, cần kiểm tra lại điều kiện thay vì chỉ thay tên hàm min.

## 6. Tính floor(log2) bằng số nguyên

Trong mỗi truy vấn, cần tìm tầng k của độ dài m.

Một cách đơn giản trong C++17 là tiền xử lý:

~~~text
lg[1] = 0

với x từ 2 đến n:
    lg[x] = lg[x/2] + 1
~~~

Ở đây x/2 là chia nguyên. Vì bỏ bit thấp nhất của x làm số mũ của lũy thừa 2 lớn nhất giảm đi một, công thức cho:

~~~text
lg[x] = floor(log2(x))
~~~

Ví dụ:

~~~text
x:     1  2  3  4  5  6  7  8  9
lg[x]: 0  1  1  2  2  2  2  3  3
~~~

Thời gian dựng lg là O(n), bộ nhớ O(n), truy xuất O(1).

Không dùng lg[0] để trả lời một truy vấn rỗng. Dù vector có thể khởi tạo ô đó bằng 0, giá trị ấy không phải floor(log2(0)) và không làm công thức truy vấn trở nên hợp lệ.

Có thể dùng thao tác bit để tìm bit cao nhất của số nguyên dương. Tuy nhiên, phải kiểm tra kiểu dữ liệu, độ rộng bit, điều kiện đầu vào khác 0 và khả năng hỗ trợ của trình biên dịch. Một bảng lg thường dễ đọc và đủ nhanh cho bài minh họa.

Hàm log2 trên số thực không cần thiết ở đây. Khi đã có giải pháp số nguyên chính xác, ta tránh được việc phải lập luận về làm tròn ở gần các lũy thừa của 2.

Với ràng buộc n ≤ 200 000 của chương trình dưới đây, k ≤ 17. Biểu thức `1 << k` an toàn trong kiểu int thông thường của môi trường thi đấu. Nếu mở rộng n hoặc dùng chỉ số rộng hơn, phải xem lại cả phép dịch bit và kiểu của hằng số 1.

## 7. Chương trình C++17 hoàn chỉnh cho RMQ

Bài toán minh họa:

- 1 ≤ n ≤ 200 000.
- 0 ≤ q ≤ 200 000.
- −10^12 ≤ A[i] ≤ 10^12.
- Mỗi truy vấn thỏa 0 ≤ l < r ≤ n.
- Mảng không thay đổi trong suốt q truy vấn.

Đầu vào:

~~~text
n q
A[0] A[1] ... A[n-1]
l1 r1
l2 r2
...
lq rq
~~~

Mỗi dòng truy vấn yêu cầu min trên [l, r). Chương trình in một đáp án trên một dòng.

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <vector>

using namespace std;
using i64 = long long;

class SparseTableMin {
private:
    int n;
    vector<int> lg;
    vector<vector<i64>> st;

public:
    explicit SparseTableMin(const vector<i64>& a)
        : n(static_cast<int>(a.size())), lg(n + 1, 0) {
        assert(n >= 1);

        for (int len = 2; len <= n; ++len) {
            lg[len] = lg[len / 2] + 1;
        }

        int levels = lg[n] + 1;
        st.assign(levels, vector<i64>(n));
        st[0] = a;

        for (int k = 1; k < levels; ++k) {
            int blockLength = 1 << k;
            int half = blockLength / 2;

            for (int i = 0; i + blockLength <= n; ++i) {
                st[k][i] = min(st[k - 1][i],
                               st[k - 1][i + half]);
            }
        }
    }

    i64 rangeMin(int l, int r) const {
        assert(0 <= l && l < r && r <= n);

        int k = lg[r - l];
        int blockLength = 1 << k;

        return min(st[k][l], st[k][r - blockLength]);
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

    SparseTableMin rmq(a);

    for (int queryIndex = 0; queryIndex < q; ++queryIndex) {
        int l, r;
        cin >> l >> r;
        cout << rmq.rangeMin(l, r) << '\n';
    }

    return 0;
}
~~~

Ví dụ đầu vào:

~~~text
7 6
8 3 6 1 5 2 7
0 7
0 1
4 7
1 3
5 7
2 6
~~~

Đầu ra tương ứng:

~~~text
1
8
2
3
2
1
~~~

Trong code, mỗi tầng cấp phát n ô cho đơn giản, nhưng vòng lặp chỉ tính những ô ứng với đoạn nằm trong mảng. Các ô còn lại không có ý nghĩa và không được truy cập bằng công thức truy vấn hợp lệ.

Việc các ô không dùng ban đầu chứa 0 không có nghĩa 0 là phần tử đơn vị của phép min. Mảng toàn số dương hoặc toàn số âm đều được xử lý bằng dữ liệu thật; không có bước khởi tạo đáp án truy vấn bằng một số giả định.

Hàm truy vấn có thể là const vì chỉ đọc bảng và lg. Không có push, lazy tag hay sự thay đổi biểu diễn nội bộ trong một truy vấn sparse table.

## 8. Chứng minh đúng và tính chi phí

### 8.1. Tính đúng của bảng

Chứng minh theo tầng k.

Cơ sở k = 0: st[0][i] = A[i], đúng với đoạn một phần tử [i, i+1).

Bước quy nạp: giả sử mọi ô hợp lệ của tầng k−1 đều đúng. Đoạn [i, i+2^k) được chia thành hai nửa liên tiếp:

~~~text
[i, i+2^(k-1))
[i+2^(k-1), i+2^k)
~~~

Hai ô ở tầng k−1 lưu đúng min của hai nửa. Lấy min hai kết quả cho min của toàn đoạn. Vì thế st[k][i] đúng.

### 8.2. Tính đúng của truy vấn

Với m = r−l > 0, chọn p là lũy thừa 2 lớn nhất không vượt m. Hai đoạn [l, l+p) và [r−p, r) nằm trong đoạn hỏi và phủ hết nó.

Theo chứng minh bảng, hai ô được đọc chứa đúng min của hai đoạn. Mọi phần tử trong đoạn hỏi có mặt ở ít nhất một khối; phần tử nằm trong phần giao có thể có mặt hai lần nhưng không làm đổi min. Do đó, min của hai ô là min đúng trên [l, r).

### 8.3. Thời gian

Tầng k có:

~~~text
n - 2^k + 1
~~~

ô hợp lệ. Có floor(log2(n))+1 tầng, nên tổng số ô không vượt:

~~~text
n * (floor(log2(n)) + 1)
~~~

Nếu một phép min tốn O(1), thời gian tiền xử lý là O(n log n). Dựng lg tốn thêm O(n), không làm thay đổi cận này.

Một truy vấn thực hiện:

1. Tính r−l.
2. Đọc lg[r−l].
3. Tính độ dài khối và chỉ số bắt đầu khối phải.
4. Đọc hai ô.
5. Thực hiện một phép min.

Do đó, thời gian truy vấn O(1), và tổng thời gian với q truy vấn là O(n log n + q).

Cận O(1) giả định dữ liệu một ô có kích thước cố định và phép gộp có chi phí hằng số. Nếu mỗi ô chứa một cấu trúc lớn hoặc phép gộp cần nhiều bước theo một tham số khác, phải nhân thêm chi phí tương ứng.

### 8.4. Bộ nhớ

Bảng chữ nhật trong code dùng:

~~~text
n * (floor(log2(n)) + 1)
~~~

giá trị 64 bit, cộng mảng lg và dữ liệu đầu vào.

Với n = 200 000:

~~~text
floor(log2(n)) = 17
số tầng = 18
số ô đã cấp phát = 3 600 000
dữ liệu các ô = 3 600 000 * 8 byte
             = 28 800 000 byte
             ≈ 27,5 MiB
~~~

Con số trên chỉ tính dữ liệu các ô của st. Còn có mảng đầu vào, lg, đối tượng vector và các vùng nhớ phụ của chương trình. Không dùng riêng 27,5 MiB để kết luận toàn chương trình chắc chắn vừa một giới hạn bộ nhớ sát mức đó.

Nếu mọi giá trị vừa kiểu số nguyên 32 bit và truy vấn chỉ lấy min, có thể dùng ô 32 bit để giảm phần dữ liệu bảng xuống một nửa. Nhưng với A[i] tới 10^12 trong ví dụ, phải dùng kiểu rộng hơn.

Có thể cấp mỗi tầng đúng n−2^k+1 ô thay vì n ô. Cách đó giảm số ô không dùng nhưng vẫn có cận O(n log n). Cần cân nhắc độ rõ của code và mức bộ nhớ thực sự tiết kiệm trước khi thay đổi.

Bố trí st[k][i] với k cố định và i chạy liên tiếp giúp vòng xây một tầng đọc, ghi theo các dãy ô liên tục. Không nên chuyển sang một cấu trúc đối tượng phức tạp ở mỗi ô nếu dữ liệu chỉ cần một số nguyên.


## 9. Chọn phép toán: không phải chỉ thay hàm min

### 9.1. Bảng đối chiếu

Các chi phí trong bảng giả định dữ liệu một ô có kích thước cố định; riêng gcd cần xét thêm chi phí tính gcd nếu phân tích theo độ lớn số.

| Phép gộp | Kết hợp? | Lũy đẳng? | Dùng hai khối chồng nhau? |
|---|---|---|---|
| Min | Có | Có | Có |
| Max | Có | Có | Có |
| Gcd trên số không âm | Có | Có | Có |
| AND theo bit | Có | Có | Có |
| OR theo bit | Có | Có | Có |
| Cộng số nguyên không tràn | Có | Không | Không |
| XOR theo bit | Có | Không | Không |
| Nhân số nguyên không tràn | Có | Không | Không |
| Trừ thông thường | Không | Không | Không |
| Trung bình của hai giá trị | Không nói chung | Có | Không |

Cột cuối đánh giá đúng công thức:

~~~text
op(st[k][l], st[k][r - 2^k])
~~~

Một đáp án “không” không có nghĩa mọi dạng tiền xử lý đều vô dụng. Nó chỉ cho biết không được sử dụng công thức chồng khối này với phép gộp đã chọn.

### 9.2. Max

Thay min bằng max trong cả xây bảng và truy vấn:

~~~text
st[k][i] = max(st[k-1][i], st[k-1][i+half])
answer = max(st[k][l], st[k][r-blockLength])
~~~

Mảng toàn số âm vẫn phải trả về một giá trị thuộc đoạn. Ví dụ max của [−7, −4] là −4, không phải 0.

Công thức hai ô không cần một biến đáp án khởi tạo bằng 0. Nếu dùng cách gộp nhiều khối với max, cần khởi tạo từ khối đầu tiên hoặc dùng một phần tử đơn vị phù hợp với miền dữ liệu.

### 9.3. Gcd

Với dữ liệu không âm, dùng std::gcd trong C++17 và include <numeric>:

~~~cpp
st[k][i] = std::gcd(st[k - 1][i],
                    st[k - 1][i + half]);

answer = std::gcd(st[k][l],
                  st[k][r - blockLength]);
~~~

Gcd có tính lũy đẳng. Các số 0 cũng được xử lý theo:

~~~text
gcd(0, x) = x, với x không âm
gcd(0, 0) = 0
~~~

Ví dụ đoạn [0, 12, 18] có gcd bằng 6.

Nếu đề cho số âm và yêu cầu gcd không âm, cần chuẩn hóa đúng theo miền đầu vào. Giá trị nhỏ nhất của kiểu nguyên có dấu không có trị tuyệt đối biểu diễn được trong chính kiểu đó; không gọi abs một cách vô điều kiện nếu ràng buộc có thể chạm giới hạn kiểu. Một ràng buộc như |A[i]| ≤ 10^12 cho phép chuẩn hóa an toàn bằng long long.

Về độ phức tạp, một truy vấn cần đúng hai lần đọc bảng và một lần gọi gcd. Nếu tính một phép gcd là một thao tác trên số nguyên máy, có thể mô tả chi phí cấu trúc là hằng số theo n. Nếu phân tích thêm theo giá trị lớn nhất V, thuật toán Euclid có chi phí O(log V), nên một truy vấn có thêm yếu tố đó; tiền xử lý cũng nhân với chi phí của phép gcd.

Không nên ghi “mọi phép toán đều O(1)” chỉ vì đã dùng cùng một khuôn sparse table.

### 9.4. AND và OR theo bit

Với các số nguyên không dấu có độ rộng cố định:

~~~text
x & x = x
x | x = x
~~~

Do đó, sparse table có thể xử lý AND hoặc OR trên đoạn bằng hai khối chồng nhau.

Ví dụ trên dữ liệu 4 bit:

~~~text
A = [14, 11, 7]

14 = 1110
11 = 1011
 7 = 0111

AND toàn đoạn = 0010 = 2
OR toàn đoạn  = 1111 = 15
~~~

Nếu mỗi phần tử là một bitset có kích thước tăng theo đầu vào, phép AND hoặc OR không còn nhất thiết tốn O(1). Phải xét số từ máy được thao tác và bộ nhớ của mỗi ô trong bảng.

### 9.5. Min và max cùng lúc

Có thể lưu một cặp:

~~~text
S = (minimum, maximum)

merge(S1, S2)
    = (min(S1.minimum, S2.minimum),
       max(S1.maximum, S2.maximum))
~~~

Phép gộp trên cặp vẫn kết hợp và lũy đẳng. Vì vậy, một truy vấn có thể lấy đồng thời min và max từ hai ô.

Nếu đề hỏi độ chênh max−min, thực hiện phép trừ sau khi đã lấy đúng hai giá trị. Với ràng buộc |A[i]| ≤ 10^12, độ chênh không quá 2*10^12 và vừa long long. Với miền số rộng hơn, phải kiểm tra phép trừ, dù riêng hai phép min và max không có nguy cơ cộng dồn giá trị.

Lưu cả min và max làm tăng dữ liệu mỗi ô. Có thể dùng hai bảng riêng hoặc một bảng trạng thái chứa hai trường; cả hai đều cần tính lại lượng bộ nhớ trước khi chọn.

## 10. Trả về vị trí của giá trị nhỏ nhất

Nhiều bài yêu cầu chỉ số của phần tử nhỏ nhất, chẳng hạn ưu tiên chỉ số nhỏ nhất nếu có nhiều phần tử bằng nhau.

Một cách thiết kế là mỗi phần tử trở thành cặp:

~~~text
(A[i], i)
~~~

Phép gộp chọn cặp nhỏ hơn theo thứ tự từ điển:

1. So sánh giá trị.
2. Nếu giá trị bằng nhau, so sánh chỉ số.

Trong C++17, std::pair<long long, int> đã có phép so sánh theo thứ tự này:

~~~cpp
using Choice = pair<long long, int>;

Choice mergeChoice(const Choice& left, const Choice& right) {
    return min(left, right);
}
~~~

Tầng cơ sở:

~~~text
st[0][i] = (A[i], i)
~~~

Các tầng sau và truy vấn vẫn dùng cùng khuôn hai khối. Khi một ứng viên nằm trong phần giao, nó xuất hiện với đúng cùng cặp (giá trị, chỉ số), nên gộp hai bản vẫn giữ nguyên ứng viên đó.

Ví dụ:

~~~text
A = [5, 1, 4, 1, 3]
truy vấn [1, 5)
~~~

Hai vị trí 1 và 3 đều có giá trị 1. So sánh (1, 1) với (1, 3) chọn (1, 1), nên trả chỉ số 1.

Nếu chỉ lưu giá trị nhỏ nhất, sau truy vấn không thể tự suy ra chỉ số đúng trong O(1) mà không có thêm thông tin. Nếu lưu chỉ số trong bảng, có thể so sánh A[index] rồi xử lý hòa bằng chỉ số; lúc đó phải giữ mảng A để phục vụ phép so sánh.

Mỗi ô chỉ số 32 bit có thể ít bộ nhớ hơn mỗi ô chứa cả giá trị 64 bit và chỉ số. Tuy nhiên, khi dùng struct hoặc pair, cần tính theo sizeof của kiểu thực tế, vì bố trí bộ nhớ có thể có padding. Không mặc định một cặp trường 8 byte và 4 byte sẽ luôn chiếm đúng 12 byte.

Quy tắc phá hòa phải giống nhau trong mọi tầng và khi truy vấn. Chọn “bên trái” ở một nơi nhưng “bên phải” ở nơi khác có thể trả sai chỉ số dù giá trị min vẫn đúng.

## 11. Vì sao tổng và XOR không dùng hai khối này?

### 11.1. Tổng bị đếm thừa

Cho:

~~~text
A = [2, 5, 1]
truy vấn [0, 3)
~~~

Độ dài 3 cho p = 2. Hai khối là:

~~~text
[0, 2) -> tổng 7
[1, 3) -> tổng 6
~~~

Cộng hai tổng được:

~~~text
7 + 6 = 13
~~~

Trong khi tổng đúng:

~~~text
2 + 5 + 1 = 8
~~~

Giá trị 5 ở phần giao bị cộng hai lần.

Ngay cả đoạn độ dài 1 cũng cho thấy vấn đề: hai khối truy vấn trùng hoàn toàn, nên công thức sẽ cộng A[l] với chính A[l]. Đây là một ca kiểm thử rất ngắn để phát hiện việc dùng công thức RMQ cho tổng.

### 11.2. XOR làm mất phần giao

Trên cùng A:

~~~text
XOR đúng:
    2 XOR 5 XOR 1 = 6

Gộp hai khối:
    (2 XOR 5) XOR (5 XOR 1)
    = 2 XOR 1
    = 3
~~~

Hai bản của 5 triệt tiêu nhau thay vì chỉ giữ một bản. “Có thể loại bản trùng” của XOR không giống tính lũy đẳng; kết quả cần một bản của phần giao, không phải xóa cả hai.

### 11.3. Giá trị min kèm số lần xuất hiện

Giả sử trạng thái nút là:

~~~text
(minimum, count)
~~~

Phép gộp chọn min nhỏ hơn; nếu min bằng nhau thì cộng count. Phép gộp này có tính kết hợp trên các đoạn rời nhau, nhưng không lũy đẳng:

~~~text
merge((3, 1), (3, 1)) = (3, 2)
~~~

Vì vậy, không thể dùng công thức hai khối chồng nhau để vừa lấy min vừa đếm số lần xuất hiện của min.

Với A = [3, 3, 3], hai khối dài 2 đều có trạng thái (3, 2). Gộp chúng cho (3, 4), trong khi đáp án đúng là (3, 3).

Một trường bổ sung có thể làm thay đổi tính chất của toàn bộ phép gộp. Không suy luận rằng trạng thái có chứa min thì tự động dùng được công thức RMQ.

### 11.4. Trung bình cộng cần xem lại trạng thái

Phép lấy trung bình trực tiếp của hai giá trị không có tính kết hợp:

~~~text
avg(avg(2, 4), 8) = avg(3, 8) = 5,5
avg(2, avg(4, 8)) = avg(2, 6) = 4
~~~

Có thể biểu diễn một đoạn bằng (sum, count), rồi cộng từng trường để tính trung bình sau cùng. Phép gộp mới có tính kết hợp, nhưng không lũy đẳng: gộp một đoạn với chính nó làm sum và count đều tăng gấp đôi. Khi hai khối chỉ chồng một phần, tỉ trọng của phần giao tăng và trung bình có thể sai.

Trong bài trung bình đoạn tĩnh với số nguyên, prefix sum và độ dài thường cung cấp lời giải trực tiếp hơn.

## 12. Truy vấn bằng các khối không giao nhau

Nếu phép toán kết hợp nhưng không lũy đẳng, bảng các đoạn lũy thừa của 2 vẫn có thể được sử dụng. Thay vì chồng hai khối, phân rã độ dài thành tổng các lũy thừa của 2 và lấy các khối nối tiếp, không giao nhau.

Ví dụ:

~~~text
13 = 8 + 4 + 1
~~~

Đoạn [l, l+13) được chia thành:

~~~text
[l, l+8)
[l+8, l+12)
[l+12, l+13)
~~~

Với bảng tổng đã được dựng bằng phép cộng:

~~~text
sum = sumTable[3][l]
    + sumTable[2][l+8]
    + sumTable[0][l+12]
~~~

Không phần tử nào bị dùng hai lần.

Một hàm minh họa:

~~~cpp
long long rangeSumByBlocks(
    int l,
    int r,
    const vector<vector<long long>>& sumTable,
    const vector<int>& lg
) {
    // sumTable phai duoc dung bang phep cong, khong phai phep min.
    long long answer = 0;

    while (l < r) {
        int k = lg[r - l];
        answer += sumTable[k][l];
        l += 1 << k;
    }

    return answer;
}
~~~

Hàm này giả định bảng và các biên đã hợp lệ, tổng không tràn long long. Với l = r, vòng lặp không chạy và trả 0.

Mỗi vòng lấy lũy thừa 2 lớn nhất không vượt độ dài còn lại. Độ dài phần còn lại nhỏ hơn khối vừa lấy, nên các số mũ giảm dần. Số khối bằng số bit 1 của độ dài ban đầu và không vượt floor(log2(m))+1 khi m > 0.

Chi phí truy vấn là O(log n) phép gộp. Nếu phép toán không có phần tử đơn vị thuận tiện, có thể khởi tạo kết quả bằng khối đầu tiên thay vì một hằng số.

Với một phép toán không giao hoán, phải gộp các khối theo thứ tự từ trái sang phải. Tính kết hợp cho phép thay dấu ngoặc, không cho phép hoán đổi các khối. Ngoài ra, nếu một ô chứa dữ liệu có độ dài tăng theo số phần tử, chi phí của phép gộp và tổng bộ nhớ có thể vượt các cận tính theo một ô số nguyên.

### 12.1. Khi prefix sum phù hợp hơn

Với tổng đoạn tĩnh, đặt:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + A[i]
~~~

Khi đó:

~~~text
sum(l, r) = prefix[r] - prefix[l]
~~~

Tiền xử lý O(n), bộ nhớ O(n), truy vấn O(1). Vì vậy, dùng sparse table tổng với O(n log n) xây dựng và O(log n) truy vấn thường không có lợi cho bài tổng đoạn đơn thuần.

XOR đoạn cũng có công thức tiền tố:

~~~text
xor(l, r) = prefixXor[r] XOR prefixXor[l]
~~~

Không có phép “trừ min” tương tự để loại tiền tố. Chẳng hạn:

~~~text
B = [1, 9, 8]
C = [1, 2, 8]
~~~

có cùng dãy min tiền tố [1, 1, 1], nhưng min trên [1, 3) lần lượt là 8 và 2. Chỉ nhìn các min tiền tố không thể khôi phục min của đoạn hỏi.

### 12.2. Disjoint sparse table là cấu trúc khác

Có một biến thể tên disjoint sparse table, dùng cách tiền xử lý khác để trả lời truy vấn của các phép toán kết hợp bằng số lượng phép gộp hằng số, không yêu cầu lũy đẳng. Biến thể đó cũng được nhắc đến trong [cp-algorithms: Similar data structures](https://cp-algorithms.com/data_structures/sparse-table.html#similar-data-structures-supporting-more-types-of-queries).

Không thể biến bảng trong bài này thành disjoint sparse table bằng cách đổi một dấu cộng hoặc đổi chỉ số của khối phải. Các đoạn được lưu và cách chọn tầng truy vấn khác nhau. Khi chỉ cần tổng hoặc XOR tĩnh, công thức tiền tố vẫn nên được cân nhắc trước.

## 13. Dữ liệu thay đổi thì điều gì xảy ra?

Sparse table được dựng từ một phiên bản cụ thể của mảng. Nếu thay A[p], mọi ô có đoạn chứa p đều cần được xem xét lại; một số ô có thể tình cờ giữ nguyên kết quả, nhưng không thể mặc định chúng còn đúng.

Ví dụ:

~~~text
A = [5, 1, 4, 3]
st[1][0] = min(5, 1) = 1
~~~

Nếu đổi A[1] thành 9:

~~~text
A mới = [5, 9, 4, 3]
min trên [0, 2) phải là 5
~~~

Chỉ sửa A[1] hoặc st[0][1] không tự cập nhật st[1][0]. Truy vấn vẫn có thể đọc giá trị 1 đã lỗi thời.

Khác với segment tree, một phần tử xuất hiện trong nhiều đoạn bắt đầu ở các vị trí khác nhau tại cùng một tầng. Số ô liên quan đến một vị trí có thể tăng tuyến tính theo n trong trường hợp xấu nhất. Sparse table thông thường không cung cấp cập nhật điểm O(log n).

Một cách đơn giản sau khi thay mảng là dựng lại toàn bộ bảng trong O(n log n). Cách này có thể chấp nhận được nếu chỉ có rất ít giai đoạn thay đổi và rất nhiều truy vấn giữa các giai đoạn, nhưng phải tính tổng chi phí theo số lần dựng.

Nếu đề có cập nhật và truy vấn xen kẽ thường xuyên:

- Tổng với cập nhật điểm thường phù hợp với Fenwick tree.
- Các phép gộp kết hợp với cập nhật điểm có thể dùng segment tree.
- Cập nhật đoạn cần xét thêm dạng cập nhật và khả năng dùng lazy propagation.

Việc đề chỉ có “cập nhật một phần tử” không làm sparse table tự nhiên trở thành một cấu trúc động rẻ. Cần chọn theo toàn bộ chuỗi thao tác, không chỉ theo loại truy vấn.

## 14. So sánh các lựa chọn theo ràng buộc

Bảng sau tập trung vào các bài một chiều điển hình:

| Nhu cầu | Lựa chọn trực tiếp | Tiền xử lý | Một truy vấn | Bộ nhớ |
|---|---|---|---|---|
| Tổng đoạn, dữ liệu tĩnh | Prefix sum | O(n) | O(1) | O(n) |
| XOR đoạn, dữ liệu tĩnh | Prefix XOR | O(n) | O(1) | O(n) |
| Min hoặc max đoạn, dữ liệu tĩnh, nhiều truy vấn | Sparse table | O(n log n) | O(1) | O(n log n) |
| Phép gộp kết hợp, cập nhật điểm xen kẽ | Segment tree | O(n) | O(log n) | O(n) |
| Tổng đoạn, cập nhật điểm | Fenwick tree | Có thể O(n) | O(log n) | O(n) |
| Rất ít truy vấn, n nhỏ | Duyệt đoạn trực tiếp | Không cần bảng | O(độ dài đoạn) | O(n) để giữ mảng |

Các cận ở đây giả định phép gộp và dữ liệu nút có kích thước cố định. Với Fenwick, dòng tiền xử lý O(n) nói đến cách xây tuyến tính, không phải gọi n lần cập nhật O(log n).

Không chọn sparse table chỉ vì truy vấn O(1). Cần trả đủ chi phí xây dựng và bộ nhớ:

~~~text
sparse table: O(n log n + q)
segment tree: O(n + q log n)
duyệt thẳng:  O(n + tổng độ dài các đoạn hỏi)
~~~

Khi q rất nhỏ, tiền xử lý toàn bộ sparse table có thể tốn hơn việc duyệt trực tiếp. Khi giới hạn bộ nhớ chặt, segment tree có thể phù hợp dù một truy vấn dùng thêm vài mức cây.

Nếu tất cả truy vấn đều hỏi những cửa sổ liên tiếp có cùng độ dài, còn có những kỹ thuật chuyên dụng như hàng đợi đơn điệu để tìm min hoặc max cửa sổ. Không cần áp dụng một cấu trúc tổng quát nếu hình dạng truy vấn đã đơn giản hơn.

## 15. Tự tạo ca kiểm thử

Các ca dưới đây giúp người học kiểm tra cách dựng bảng, chọn tầng và chuyển đổi chỉ số. Chúng không thay cho lập luận về phép toán.

### 15.1. Kích thước nhỏ nhất

~~~text
A = [-9]
query [0, 1) -> -9
~~~

Ca này kiểm tra:

- Có cấp phát tầng 0 hay không.
- lg[1] có bằng 0 hay không.
- Hai khối trùng hoàn toàn có được gộp đúng không.
- Có vô tình khởi tạo đáp án bằng 0 không.

Nếu giao diện chỉ chấp nhận đoạn không rỗng, không gửi [0, 0) như một truy vấn RMQ hợp lệ.

### 15.2. Độ dài quanh lũy thừa của 2

Dùng các đoạn dài:

~~~text
1, 2, 3, 4, 5, 7, 8, 9
~~~

Đặc biệt:

- Độ dài đúng 2^k: hai khối trùng nhau.
- Độ dài 2^k−1: phải chọn tầng k−1.
- Độ dài 2^k+1: phải chọn tầng k.

Các lỗi dùng ceil(log2) thay floor(log2) thường làm khối vượt đoạn hoặc truy cập ô chưa được dựng.

### 15.3. Vị trí nhỏ nhất khác nhau

Kiểm tra min ở:

- Biên trái.
- Biên phải thuộc đoạn, tức vị trí r−1.
- Chính giữa.
- Phần giao của hai khối.
- Phần chỉ xuất hiện trong khối trái.
- Phần chỉ xuất hiện trong khối phải.

Ví dụ:

~~~text
A = [1, 9, 8, 7, 6] -> min ở đầu
A = [9, 8, 7, 6, 1] -> min ở cuối
A = [9, 8, 1, 7, 6] -> min ở giữa
~~~

Nếu chỉ thử dữ liệu có min trong phần giao, một công thức biên sai đôi khi vẫn trả đúng một cách tình cờ.

### 15.4. Giá trị lặp, số âm và giá trị lớn

Nên có:

~~~text
[4, 4, 4, 4]
[-8, -2, -5, -3]
[1000000000000, -1000000000000, 7]
~~~

Nếu trả về chỉ số, dùng nhiều vị trí có cùng min và xác nhận quy tắc phá hòa.

Với gcd, thêm mảng toàn 0 và mảng trộn 0 với số dương. Với AND hoặc OR, thêm số 0 và các mẫu bit bổ sung nhau. Mỗi phép toán cần ca kiểm tra đúng miền dữ liệu của nó.

### 15.5. So sánh với cách duyệt trực tiếp

Với n nhỏ, có thể kiểm tra mọi đoạn không rỗng:

~~~text
với l từ 0 đến n-1:
    currentMin = A[l]

    với r từ l+1 đến n:
        nếu r > l+1:
            currentMin = min(currentMin, A[r-1])

        so sánh rangeMin(l, r) với currentMin
~~~

Mỗi l mở rộng r dần và cập nhật min, nên bộ đối chiếu này chỉ cần O(n²) bước cho một mảng nhỏ, thay vì duyệt lại từng đoạn từ đầu.

Một cách sinh dữ liệu:

1. Chọn n từ 1 đến 30.
2. Sinh giá trị trong [−10, 10] để có nhiều trường hợp hòa.
3. Xây sparse table.
4. So sánh mọi đoạn với cách trực tiếp.
5. Lưu seed và mảng khi có sai lệch.

Bộ sinh cũng nên có các mẫu tăng dần, giảm dần, hằng số và một phần tử rất nhỏ giữa các phần tử lớn. Dữ liệu có cấu trúc giúp nhìn rõ lỗi hơn một mảng ngẫu nhiên dài.

### 15.6. Kiểm tra tính chất của kết quả

Với RMQ:

~~~text
min(l, l+1) = A[l]

min(l, r)
    = min(min(l, m), min(m, r))
    khi l < m < r

Nếu [l1, r1) nằm trong [l2, r2):
    min(l2, r2) <= min(l1, r1)
~~~

Mở rộng đoạn không thể làm min tăng. Với max, bất đẳng thức đảo chiều.

Các tính chất này có thể phát hiện sai lệch mà không cần biết trước mọi đáp án. Tuy vậy, chúng không đủ để thay thế đối chiếu với một lời giải trực tiếp trên dữ liệu nhỏ.

## 16. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm nên kiểm tra |
|---|---|
| Sai với đoạn một phần tử | lg[1], tầng 0, nhầm biên hoặc dùng phép toán không lũy đẳng |
| Sai ở độ dài đúng lũy thừa 2 | Thiếu tầng, nhầm số tầng với chỉ số tầng |
| Sai khi r = n | Công thức bắt đầu khối phải và điều kiện dựng ô |
| Chỉ sai khi đề đánh số từ 1 | Cách chuyển [L, R] thành [L−1, R) |
| Mảng toàn dương lại có min bằng 0 | Đọc ô chưa dựng hoặc dùng 0 làm giá trị khởi tạo sai |
| Giá trị min đúng, chỉ số sai | Chưa lưu chỉ số hoặc phá hòa không nhất quán |
| Min đúng nhưng số lần xuất hiện sai | Trạng thái (min, count) không lũy đẳng |
| Dùng cho tổng hoặc XOR cho đáp án lạ | Đã gộp hai khối chồng nhau bằng phép toán không phù hợp |
| Vượt bộ nhớ | Số tầng, kích thước ô, nhiều bảng cùng tồn tại, cấp phát thừa |
| Vượt thời gian | Tiền xử lý quá nhiều lần, tính log bằng vòng lặp mỗi truy vấn, hoặc chọn cấu trúc không hợp ràng buộc |

Một biểu hiện có thể có nhiều nguyên nhân. Cách hữu ích là lưu một ca nhỏ thất bại rồi ghi ra:

~~~text
l, r, len, k, blockLength
chỉ số hai ô được đọc
giá trị hai ô
đáp án trực tiếp
~~~

Chỉ in dấu vết khi gỡ lỗi; bỏ chúng trước khi nộp.

Với lỗi bộ nhớ hoặc truy cập ngoài mảng, kiểm tra hai điều kiện riêng:

~~~text
k nằm trong [0, số tầng)
i + 2^k <= n với mọi ô st[k][i] được đọc
~~~

Một ô có chỉ số vector còn nằm trong vùng cấp phát vẫn có thể là ô không hợp lệ về mặt đoạn. Bảng chữ nhật khiến một số lỗi đọc ô chưa dựng không lập tức làm chương trình dừng, nên cần cả kiểm tra ý nghĩa của chỉ số.

Nếu bảng được xây một lần nhưng q truy vấn vẫn chậm, trước hết kiểm tra mỗi truy vấn có thực sự chỉ đọc hai ô hay có đoạn duyệt lại mảng. Sau đó mới xét nhập xuất và chi phí thực tế của phép gộp.

## 17. Bài tập tự luyện

Các bài đều dùng chỉ số từ 0 và đoạn nửa mở. Hãy giải trước khi xem phần đối chiếu.

### Bài 1. Chọn tầng và hai khối

Cho:

~~~text
A = [9, 4, 7, 2, 8, 3, 6]
~~~

Với truy vấn [1, 6), tìm:

- Độ dài đoạn.
- k và p = 2^k.
- Hai khối được dùng.
- Min của từng khối và đáp án cuối.

### Bài 2. Phản ví dụ cho phép cộng

Cho A = [1, 2, 3, 4, 5], truy vấn tổng [0, 5).

Dùng hai khối của công thức RMQ, tính kết quả sai thu được. Sau đó chia đoạn thành các khối lũy thừa của 2 không giao nhau và tính lại.

### Bài 3. Gcd và phần giao

Cho A = [12, 18, 6, 9, 15], truy vấn gcd [0, 5).

Xác định hai khối, gcd của mỗi khối và đáp án. Giải thích vì sao phần giao không gây sai.

### Bài 4. Vị trí min với quy tắc hòa

Cho:

~~~text
A = [5, 1, 4, 1, 1, 7]
~~~

Trả về chỉ số nhỏ nhất có giá trị min trong [2, 6). Nếu bảng lưu cặp (giá trị, chỉ số), cặp kết quả là gì?

### Bài 5. Đánh giá bộ nhớ

Với n = 100 000, dùng bảng chữ nhật st[K][n], mỗi ô 8 byte:

- Có bao nhiêu tầng?
- Có bao nhiêu ô được cấp phát?
- Dữ liệu ô chiếm bao nhiêu byte, xấp xỉ bao nhiêu MiB?

Chưa tính mảng đầu vào, lg và chi phí quản lý vector.

### Bài 6. Nhận diện phép gộp

Một bài hỏi giá trị lớn nhất và số lần nó xuất hiện. Phép gộp chọn max lớn hơn, còn nếu max bằng nhau thì cộng số lần.

Phép gộp có thể dùng công thức hai khối chồng nhau hay không? Hãy tìm phản ví dụ chỉ gồm ba phần tử bằng nhau.

## 18. Phần tự đối chiếu

### Bài 1

~~~text
len = 6 - 1 = 5
k = 2
p = 4

khối trái = [1, 5) -> [4, 7, 2, 8], min 2
khối phải = [2, 6) -> [7, 2, 8, 3], min 2

đáp án = 2
~~~

### Bài 2

Hai khối dài 4:

~~~text
[0, 4) -> tổng 10
[1, 5) -> tổng 14
~~~

Gộp bằng cộng cho 24, trong khi tổng đúng là 15. Phần giao [1, 4) có tổng 9 bị cộng thêm một lần.

Chia không giao nhau:

~~~text
5 = 4 + 1

[0, 4) -> 10
[4, 5) -> 5

10 + 5 = 15
~~~

Trong bài tổng tĩnh, prefix sum còn cho truy vấn O(1) với ít bộ nhớ hơn sparse table.

### Bài 3

~~~text
len = 5, k = 2, p = 4

[0, 4) -> [12, 18, 6, 9], gcd 3
[1, 5) -> [18, 6, 9, 15], gcd 3

gcd(3, 3) = 3
~~~

Phần giao được xử lý lặp, nhưng tính lũy đẳng của gcd giữ nguyên kết quả.

### Bài 4

Đoạn [2, 6) chứa các vị trí 2, 3, 4, 5 với giá trị [4, 1, 1, 7]. Min bằng 1 ở chỉ số 3 và 4. Theo quy tắc ưu tiên chỉ số nhỏ nhất, chọn chỉ số 3.

Cặp trả về là:

~~~text
(1, 3)
~~~

### Bài 5

~~~text
floor(log2(100000)) = 16
số tầng = 17

số ô = 17 * 100000 = 1 700 000
số byte = 1 700 000 * 8 = 13 600 000
xấp xỉ 13,0 MiB
~~~

Đây chỉ là dữ liệu các ô, chưa phải tổng bộ nhớ của chương trình.

### Bài 6

Không dùng được công thức hai khối chồng nhau vì trạng thái có số lần xuất hiện không lũy đẳng.

Với [7, 7, 7], hai khối dài 2 đều cho (7, 2). Gộp chúng theo quy tắc của đề cho (7, 4), nhưng đáp án đúng là (7, 3).

Có thể xét tách thành các khối không giao nhau hoặc chọn cấu trúc khác. Không được giữ nguyên công thức RMQ chỉ vì thành phần giá trị lớn nhất riêng lẻ có tính lũy đẳng.

## 19. Quy trình chọn và cài đặt

Trước khi viết sparse table cho một bài mới, hãy chốt:

1. Mảng có giữ nguyên trong thời gian trả lời truy vấn không?
2. Dữ liệu của một ô là gì, và ghép hai đoạn rời nhau bằng phép nào?
3. Phép gộp có kết hợp trên toàn miền dữ liệu hợp lệ không?
4. Phép gộp trên toàn bộ trạng thái có lũy đẳng không?
5. Nếu không lũy đẳng, sẽ tách khối không giao nhau hay chọn cấu trúc khác?
6. Đoạn dùng chỉ số và quy ước biên nào; có cho phép rỗng không?
7. Số tầng và bộ nhớ theo kích thước ô thực tế có vừa giới hạn không?
8. Phép gộp có thật sự O(1), và các phép tính có an toàn với kiểu số không?

Với RMQ tĩnh trong bài này, bảng st[k][i] lưu min trên [i, i+2^k), công thức dựng ghép hai nửa, còn truy vấn dùng hai khối bám hai biên. Tính kết hợp giải thích cách dựng; tính lũy đẳng giải thích vì sao phần giao không làm sai kết quả.
