# Đếm chuỗi con khác nhau và giải bài toán lặp

Một chuỗi độ dài n có n(n + 1)/2 đoạn không rỗng theo vị trí, nhưng nhiều đoạn có cùng nội dung. Nếu tạo và lưu tất cả vào set, số đoạn và lượng ký tự sao chép có thể quá lớn. Cấu trúc hậu tố biểu diễn chung thông tin của các đoạn ấy để đếm nội dung mới và nhận ra những nội dung xuất hiện lại.

Bài học lấy **suffix array và LCP** làm công cụ chính. Từ hai mảng này, ta đếm chuỗi con khác nhau, tìm đoạn lặp dài nhất, xét yêu cầu lặp ít nhất k lần và xử lý hai lần xuất hiện không chồng nhau. Phần cuối liên hệ với suffix automaton khi cần thống kê theo số lần xuất hiện.

## 1. Xác định đúng thứ cần đếm

### 1.1. Đoạn liên tiếp và nội dung khác nhau

Dùng chuỗi s có độ dài n, chỉ số từ 0 và đoạn nửa mở:

~~~text
s[l..r), với 0 <= l < r <= n
độ dài = r - l
~~~

Chuỗi con trong bài này là đoạn **liên tiếp**, không phải dãy con cho phép bỏ ký tự.

Với s = "aaa":

~~~text
các đoạn theo vị trí:
[0,1), [1,2), [2,3), [0,2), [1,3), [0,3)

nội dung:
a, a, a, aa, aa, aaa
~~~

Có 6 lần xuất hiện nhưng chỉ 3 nội dung khác nhau:

~~~text
a, aa, aaa
~~~

Đề “đếm chuỗi con khác nhau” hỏi 3. Đề “đếm mọi chuỗi con có tính trùng” hỏi 6. Đề “đếm chuỗi con khác nhau xuất hiện ít nhất hai lần” hỏi 2: a và aa.

Chuỗi rỗng không được tính trong các công thức chính. Nếu đề muốn tính cả nó, cộng thêm một nội dung rỗng theo quy ước, không cộng n + 1 vị trí rỗng vào số nội dung khác nhau.

### 1.2. Lặp theo vị trí có thể chồng nhau

Một nội dung x lặp khi có ít nhất hai vị trí bắt đầu khác nhau tạo cùng x.

Trong "banana", "ana" xuất hiện tại:

~~~text
[1,4)
[3,6)
~~~

Hai đoạn chia sẻ ký tự ở vị trí 3. Nếu đề cho phép chồng nhau, đây là hai lần xuất hiện hợp lệ.

Trong "aaaaa", "aaaa" xuất hiện tại 0 và 1, nên độ dài lặp lớn nhất cho phép chồng là 4. Nếu hai đoạn không được giao nhau, độ dài lớn nhất chỉ là 2.

Cụm “xuất hiện hai lần” không tự đồng nghĩa “hai bản sao đặt cạnh nhau”. Những yêu cầu khác nhau gồm:

- Xuất hiện ở hai vị trí bất kỳ, cho phép chồng.
- Hai lần không chồng nhau.
- Ít nhất k lần, cho phép chồng.
- Đúng k lần.
- Hai bản sao liên tiếp tạo thành x + x.
- Toàn chuỗi là nhiều bản sao nguyên vẹn của một khối.

Phải xác định biến thể trước khi chọn công thức.

### 1.3. Vì sao set các đoạn không phù hợp cho n lớn?

Có Θ(n²) cặp l, r. Nếu sao chép nội dung mỗi đoạn, tổng số ký tự sao chép của mọi đoạn có thể là Θ(n³). Chi phí so và quản lý set còn cộng thêm.

Một set dùng để đối chiếu chuỗi ngắn rất hữu ích, nhưng không nên dùng cho n = 100 000 chỉ vì mỗi lần thêm được viết gọn bằng substr.

Hash có thể giảm việc sao chép và so, nhưng số lượng đoạn vẫn là Θ(n²); còn có giới hạn va chạm nếu chỉ dùng fingerprint. Bài này dùng cấu trúc hậu tố để tránh phải liệt kê mọi đoạn và có kết quả xác định.

## 2. Mọi chuỗi con là tiền tố của một hậu tố

Hậu tố bắt đầu tại p là:

~~~text
s[p..n)
~~~

Mọi đoạn s[p..p+L) là một tiền tố dài L của hậu tố ấy.

Vì vậy, thay vì nghĩ tới mọi cặp đầu–cuối, có thể:

1. Xét mỗi hậu tố một lần.
2. Mỗi hậu tố đại diện cho mọi tiền tố không rỗng của nó.
3. Loại phần nội dung đã được các hậu tố khác đại diện.

Hậu tố bắt đầu ở p có n − p tiền tố không rỗng. Tổng số tiền tố nếu chưa loại trùng:

~~~text
Σ (n - p), p từ 0 đến n-1
= n(n + 1)/2
~~~

Vấn đề còn lại là nhận ra các tiền tố giống nhau mà không so từng cặp hậu tố.

## 3. Suffix array và quy ước LCP

### 3.1. Suffix array

sa là hoán vị các chỉ số 0..n − 1 sao cho:

~~~text
s[sa[0]..n) < s[sa[1]..n) < ... < s[sa[n-1]..n)
~~~

theo thứ tự từ điển. Nếu một chuỗi là tiền tố của chuỗi khác, chuỗi ngắn hơn đứng trước.

Bài không đưa hậu tố rỗng vào sa cuối cùng. Cài đặt có thể dùng một sentinel khi xây rồi loại nó ra trước các ứng dụng.

Ví dụ s = "banana":

| Hạng r | sa[r] | Hậu tố |
|---:|---:|---|
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

sa chứa chỉ số, không giữ sáu bản sao hậu tố. Giữ toàn bộ các hậu tố dưới dạng string sẽ bỏ mất ưu điểm bộ nhớ.

### 3.2. LCP với hậu tố đứng trước

LCP là độ dài tiền tố chung dài nhất. Bài lưu:

~~~text
lcp[0] = 0

lcp[r] = LCP(s[sa[r-1]..n), s[sa[r]..n))
với 1 <= r < n
~~~

Đối với "banana":

~~~text
sa  = [5, 3, 1, 0, 4, 2]
lcp = [0, 1, 3, 0, 0, 2]
~~~

Có tài liệu lưu mảng dài n − 1, ô i so sa[i] và sa[i + 1]. Cả hai quy ước đều dùng được, nhưng chỉ số cửa sổ và công thức truy vấn phải đổi theo. Các đoạn mã dưới dùng đúng mảng dài n với lcp[0] = 0.

### 3.3. Những hậu tố có chung tiền tố đứng thành một đoạn

Cố định một nội dung x. Tất cả hậu tố bắt đầu bằng x nằm liên tiếp trong sa.

Nếu hai hậu tố bắt đầu bằng x mà một hậu tố nằm giữa chúng không bắt đầu bằng x, tại ký tự khác nhau đầu tiên nó phải đứng trước cả hai hoặc sau cả hai. Điều đó mâu thuẫn với vị trí nằm giữa.

Tính chất đoạn liên tiếp này là nền tảng của việc đếm phần mới và gom các lần xuất hiện.

### 3.4. LCP của hai hậu tố không kề nhau

Với hai hạng a < b:

~~~text
LCP(sa[a], sa[b]) = min(lcp[a+1], ..., lcp[b])
~~~

Một tiền tố dài L chung cho hai đầu phải chung cho mọi hậu tố ở giữa. Ngược lại, nếu mọi cặp kề trong đoạn cùng có tiền tố dài ít nhất L, cả đoạn chia sẻ L ký tự đầu.

Hệ quả: nhiều bài chỉ cần quét LCP hoặc lấy cực tiểu theo cửa sổ, không cần so hai hậu tố từ đầu.

Nếu có nhiều truy vấn LCP tùy ý, có thể xây RMQ trên mảng lcp. Các ứng dụng đếm và tìm lặp cơ bản dưới đây chưa cần một cấu trúc RMQ riêng.

## 4. Đếm chuỗi con khác nhau bằng phần mới của từng hậu tố

Duyệt hậu tố theo sa. Hậu tố tại sa[r] có:

~~~text
n - sa[r]
~~~

tiền tố không rỗng.

Các tiền tố có độ dài 1..lcp[r] đã xuất hiện ở hậu tố ngay trước nó. Các tiền tố dài hơn lcp[r] là mới đối với mọi hậu tố đã xử lý.

Vì sao chỉ nhìn một hậu tố đứng trước là đủ? Nếu một tiền tố dài L của hậu tố hiện tại từng xuất hiện ở một hậu tố trước xa hơn, mọi hậu tố giữa chúng cũng bắt đầu bằng tiền tố ấy. Hậu tố ngay trước hiện tại vì thế cũng chia sẻ ít nhất L ký tự.

Do đó số nội dung mới ở hạng r:

~~~text
newCount[r] = n - sa[r] - lcp[r]
~~~

Cộng mọi hạng:

~~~text
distinct
    = Σ (n - sa[r] - lcp[r])
    = n(n + 1)/2 - Σ lcp[r]
~~~

Đây là đếm các nội dung không rỗng. Công thức phần tiền tố mới và LCP được trình bày trong [CP-Algorithms — Suffix Array](https://cp-algorithms.com/string/suffix-array.html).

### 4.1. Tính tay trên "banana"

| Hậu tố | Độ dài | Phần đã có | Độ dài tiền tố mới | Số mới |
|---|---:|---:|---|---:|
| a | 1 | 0 | 1 | 1 |
| ana | 3 | 1 | 2..3 | 2 |
| anana | 5 | 3 | 4..5 | 2 |
| banana | 6 | 0 | 1..6 | 6 |
| na | 2 | 0 | 1..2 | 2 |
| nana | 4 | 2 | 3..4 | 2 |

Tổng:

~~~text
1 + 2 + 2 + 6 + 2 + 2 = 15
~~~

Hoặc:

~~~text
6 × 7 / 2 - (0 + 1 + 3 + 0 + 0 + 2)
= 21 - 6
= 15
~~~

Không lấy số đoạn 21 trừ số **nội dung lặp** 5. Một nội dung có thể xuất hiện nhiều hơn hai lần, nên số bản sao dư và số nội dung lặp là hai đại lượng khác nhau.

### 4.2. Kiểu số

Số nội dung khác nhau không vượt n(n + 1)/2. Với n = 100 000, chặn là:

~~~text
5 000 050 000
~~~

vượt int32 có dấu thông dụng. Dùng int64 cho đáp án và mở rộng kiểu trước khi nhân:

~~~cpp
int64_t total = int64_t(n) * (n + 1) / 2;
~~~

Nếu ép kiểu sau phép n * (n + 1), tích có thể đã tràn ở kiểu int.

## 5. Tìm chuỗi con lặp dài nhất, cho phép chồng nhau

Độ dài đáp án là:

~~~text
bestLength = max(lcp[r]), với 1 <= r < n
~~~

Mỗi lcp[r] chứng minh có hai hậu tố khác nhau chia sẻ một tiền tố, tức một nội dung xuất hiện tại hai vị trí.

Ngược lại, giả sử x dài L xuất hiện ít nhất hai lần. Các hậu tố bắt đầu bằng x thành một đoạn sa có ít nhất hai phần tử; một cặp kề trong đoạn phải có LCP ít nhất L. Vì vậy cực đại LCP không thể ngắn hơn x.

Đây là lý do không cần so mọi cặp hậu tố. Ứng dụng LCP cho longest repeated substring cũng được minh họa trong [bài giảng Stanford về LCP](https://web.stanford.edu/class/archive/cs/cs166/cs166.1206/lectures/03/Small03.pdf).

### 5.1. Khôi phục một nội dung và hai vị trí

Nếu cực đại ở r:

~~~text
nội dung = s[sa[r]..sa[r]+bestLength)
hai vị trí bắt đầu = sa[r-1], sa[r]
~~~

Nếu bestLength = 0, không có chuỗi con không rỗng xuất hiện hai lần. Không in một ký tự tùy ý trong trường hợp ấy.

Với "banana":

~~~text
bestLength = 3
hai vị trí = 3 và 1
nội dung = "ana"
~~~

Không được tự loại đáp án vì hai đoạn chồng. Điều đó chỉ cần khi đề có thêm yêu cầu không chồng nhau.

### 5.2. Quy tắc khi có nhiều nghiệm

Nếu đề cho phép bất kỳ, chọn một vị trí đạt cực đại là đủ.

Nếu muốn nội dung nhỏ nhất theo từ điển, có thể quét r tăng dần và chỉ cập nhật khi lcp[r] lớn hơn bestLength. Với độ dài tối ưu cuối cùng, lần gặp đầu tiên thuộc nhóm tiền tố nhỏ nhất theo từ điển có độ dài ấy.

Điều này không bảo đảm vị trí xuất hiện sớm nhất trong văn bản. Thứ tự hậu tố và thứ tự vị trí là hai trật tự khác nhau. Nếu đề cần vị trí nhỏ nhất, phải xét các vị trí thuộc nhóm đáp án theo yêu cầu đó.

## 6. Hai thống kê khác từ các khoảng độ dài mới

### 6.1. Số nội dung khác nhau theo từng độ dài

Ở hạng r, các nội dung mới có độ dài:

~~~text
lcp[r] + 1 .. n - sa[r]
~~~

Mỗi độ dài trong khoảng đóng góp đúng một nội dung. Dùng mảng hiệu:

~~~text
delta[lcp[r] + 1] += 1
delta[n - sa[r] + 1] -= 1
~~~

Cộng dồn từ độ dài 1 tới n để có số chuỗi con khác nhau ở từng độ dài. Tổng thời gian O(n) sau sa/lcp.

Với "banana":

~~~text
độ dài:           1 2 3 4 5 6
nội dung khác nhau: 3 3 3 3 2 1
~~~

Tổng là 15. Mảng kết quả theo độ dài không phải số lần xuất hiện: độ dài 1 có sáu vị trí nhưng ba nội dung a, b, n.

### 6.2. Tổng độ dài của mọi nội dung khác nhau

Với a = lcp[r] + 1, b = n − sa[r], đóng góp của hạng r là:

~~~text
a + (a + 1) + ... + b
= (a + b)(b - a + 1) / 2
~~~

Cộng qua các hậu tố. Cần xét miền số riêng: chặn tổng độ dài mọi đoạn theo vị trí là n(n + 1)(n + 2)/6, lớn hơn chặn số đoạn một bậc n.

Với giới hạn n = 200 000 trong cài đặt chính, chặn này còn vừa int64 có dấu thông dụng. Với n lớn hơn, không tự mang cùng kiểu số mà bỏ kiểm tra tích trung gian.

### 6.3. Số nội dung xuất hiện ít nhất hai lần

Một cách suy tiếp mà không liệt kê nội dung:

- Hạng r lần đầu tạo các độ dài lớn hơn lcp[r].
- Một tiền tố của hậu tố này có xuất hiện ở một hậu tố **sau** nó khi độ dài không vượt lcp[r + 1].
- Với r cuối, coi lcp[n] = 0.

Do các hậu tố cùng tiền tố đứng liên tiếp, nhìn hậu tố sau ngay kề cũng đủ. Số nội dung vừa mới ở hạng r, vừa còn xuất hiện lại:

~~~text
max(0, nextLcp - lcp[r])

nextLcp = (r + 1 < n ? lcp[r + 1] : 0)
~~~

Tổng các giá trị này là số **nội dung khác nhau** có ít nhất hai lần xuất hiện.

Với "banana", các nội dung ấy là:

~~~text
a, an, ana, n, na
~~~

Có 5 nội dung. Số nội dung xuất hiện đúng một lần là:

~~~text
15 - 5 = 10
~~~

Không lấy Σlcp làm số nội dung lặp: với "aaa", Σlcp = 3 nhưng chỉ có hai nội dung lặp a và aa. Σlcp đã phục vụ phép đếm phần dư theo thứ tự, không phải một danh sách không trùng của các nội dung lặp.


## 7. Cài đặt suffix array và LCP trong C++17

### 7.1. Bài toán mẫu

Input là một chuỗi không rỗng s gồm a–z:

~~~text
1 <= n <= 200 000
~~~

Output ba dòng:

1. Số chuỗi con khác nhau không rỗng.
2. Độ dài chuỗi con lặp dài nhất, cho phép chồng nhau.
3. Nội dung nhỏ nhất theo từ điển trong các đáp án dài nhất, hoặc NONE nếu không có.

Đây là định dạng tổng hợp của bài học. Khi giải một bài chấm tự động chỉ hỏi một đại lượng, đổi output theo đúng đề.

### 7.2. Cách xây được dùng

Bản mẫu thêm một phần tử sentinel nhỏ hơn mọi ký tự gốc:

~~~text
a..z -> 1..26
sentinel -> 0
~~~

Dãy mới có độ dài m = n + 1. Sắp các dịch vòng bằng cách nhân đôi độ dài khối; sentinel duy nhất làm thứ tự dịch vòng tương ứng với thứ tự hậu tố. Sau khi hoàn tất, hậu tố chỉ chứa sentinel đứng đầu và được loại ra.

Trong mỗi lượt độ dài length:

- Đã biết lớp tương đương của các khối length.
- Một khối 2 × length được phân biệt bằng cặp lớp nửa đầu, nửa sau.
- Dịch các vị trí đã sắp lùi length làm chúng có thứ tự theo nửa sau.
- Counting sort theo lớp nửa đầu hoàn tất việc sắp cặp trong O(m).

Số lượt O(log m), mỗi lượt O(m), nên xây suffix array O(n log n), bộ nhớ O(n). Không phải dùng std::sort với comparator so trực tiếp hai hậu tố.

Nếu dùng std::sort trên cặp hạng ở mỗi lượt, thường nhận O(n log² n). Đó cũng có thể là một phương án cho giới hạn phù hợp, nhưng không gắn chặn O(n log n) cho một đoạn code có thêm log do sắp so sánh.

### 7.3. Mã nguồn đầy đủ

~~~cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using namespace std;

// Tien dieu kien: s chi gom a-z, s.size() <= 200 000.
// Tra sa chi gom cac hau to khong rong cua s.
vector<int> buildSuffixArray(const string& s) {
    int n = static_cast<int>(s.size());
    int m = n + 1;

    vector<int> text(m, 0);
    for (int i = 0; i < n; ++i) {
        text[i] = s[i] - 'a' + 1;
    }

    vector<int> order(m), cls(m);
    vector<int> count(max(m, 27), 0);

    for (int value : text) {
        ++count[value];
    }
    for (int i = 1; i < static_cast<int>(count.size()); ++i) {
        count[i] += count[i - 1];
    }
    for (int i = m - 1; i >= 0; --i) {
        order[--count[text[i]]] = i;
    }

    int classes = 1;
    cls[order[0]] = 0;

    for (int i = 1; i < m; ++i) {
        if (text[order[i]] != text[order[i - 1]]) {
            ++classes;
        }
        cls[order[i]] = classes - 1;
    }

    vector<int> shifted(m), nextClass(m);

    for (int length = 1; length < m; length *= 2) {
        if (classes == m) {
            break;
        }

        for (int i = 0; i < m; ++i) {
            shifted[i] = order[i] - length;
            if (shifted[i] < 0) {
                shifted[i] += m;
            }
        }

        count.assign(classes, 0);
        for (int position : shifted) {
            ++count[cls[position]];
        }
        for (int i = 1; i < classes; ++i) {
            count[i] += count[i - 1];
        }
        for (int i = m - 1; i >= 0; --i) {
            int position = shifted[i];
            order[--count[cls[position]]] = position;
        }

        int nextClasses = 1;
        nextClass[order[0]] = 0;

        for (int i = 1; i < m; ++i) {
            int current = order[i];
            int previous = order[i - 1];

            pair<int, int> currentPair = {
                cls[current],
                cls[(current + length) % m]
            };
            pair<int, int> previousPair = {
                cls[previous],
                cls[(previous + length) % m]
            };

            if (currentPair != previousPair) {
                ++nextClasses;
            }
            nextClass[current] = nextClasses - 1;
        }

        cls.swap(nextClass);
        classes = nextClasses;
    }

    // Sentinel o vi tri n va dung dau thu tu.
    return vector<int>(order.begin() + 1, order.end());
}

// lcp[0] = 0; lcp[r] so sa[r-1] voi sa[r].
vector<int> buildLcp(
    const string& s,
    const vector<int>& sa
) {
    int n = static_cast<int>(s.size());
    vector<int> rank(n), lcp(n, 0);

    for (int r = 0; r < n; ++r) {
        rank[sa[r]] = r;
    }

    int matched = 0;

    for (int i = 0; i < n; ++i) {
        int r = rank[i];

        if (r == 0) {
            matched = 0;
            continue;
        }

        int j = sa[r - 1];

        while (i + matched < n &&
               j + matched < n &&
               s[i + matched] == s[j + matched]) {
            ++matched;
        }

        lcp[r] = matched;
        if (matched > 0) {
            --matched;
        }
    }

    return lcp;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    if (!(cin >> s)) {
        return 0;
    }

    int n = static_cast<int>(s.size());
    vector<int> sa = buildSuffixArray(s);
    vector<int> lcp = buildLcp(s, sa);

    int64_t distinct = int64_t(n) * (n + 1) / 2;
    for (int value : lcp) {
        distinct -= value;
    }

    int bestLength = 0;
    int bestStart = -1;

    for (int r = 1; r < n; ++r) {
        if (lcp[r] > bestLength) {
            bestLength = lcp[r];
            bestStart = sa[r];
        }
    }

    cout << distinct << '\n';
    cout << bestLength << '\n';

    if (bestLength == 0) {
        cout << "NONE\n";
    } else {
        cout << s.substr(bestStart, bestLength) << '\n';
    }
}
~~~

Input:

~~~text
banana
~~~

Output kỳ vọng:

~~~text
15
3
ana
~~~

Input không có lặp:

~~~text
abcd
~~~

Output kỳ vọng:

~~~text
10
0
NONE
~~~

### 7.4. Vì sao LCP xây được tuyến tính?

Đoạn buildLcp dùng tư tưởng Kasai: duyệt vị trí bắt đầu i theo thứ tự văn bản, thay vì tính độc lập theo thứ tự sa.

Nếu hai hậu tố tại i và j đã chung matched ký tự, bỏ ký tự đầu khỏi cả hai thì còn ít nhất matched − 1 ký tự chung. Thứ tự hậu tố bảo đảm có thể dùng giá trị ấy làm chặn dưới khi chuyển sang vị trí i + 1 rồi so với hậu tố đứng trước phù hợp.

Biến matched chỉ giảm tối đa 1 giữa hai vị trí kế nhau, ngoài nhánh rank = 0 được đặt về 0. Tổng công tăng của nó trong vòng while là O(n), nên tổng thời gian O(n). Mỗi so sánh vẫn phải kiểm tra biên cả hai hậu tố.

Không gọi một hàm so LCP từ đầu cho mỗi cặp sa kề nhau rồi khẳng định tuyến tính. Trên chuỗi toàn a, tổng độ dài của những LCP đó là Θ(n²); tiết kiệm đến từ tái sử dụng matched.

### 7.5. Sentinel và miền ký tự

Bản mẫu dùng dãy int và sentinel 0, còn ký tự gốc a–z được mã hóa thành 1..26. Sentinel chắc chắn duy nhất và nhỏ nhất.

Nếu mở rộng sang byte tùy ý, có thể mã hóa unsigned char + 1 thành 1..256 và vẫn dùng 0, đồng thời thay kích thước đếm ban đầu cho phù hợp. Không chọn một ký tự như '$' rồi bỏ qua khả năng nó xuất hiện trong input hoặc không nhỏ hơn mọi phần tử.

sa cuối không còn hậu tố sentinel. Nếu giữ nó, công thức độ dài n − sa[r], miền rank và số lượng hậu tố phải được điều chỉnh; không đưa sentinel vào các nội dung cần đếm.

### 7.6. Chi phí toàn chương trình

~~~text
suffix array: O(n log n)
LCP:          O(n)
thống kê:     O(n)
bộ nhớ phụ:   O(n)
~~~

Chương trình không tạo từng hậu tố dưới dạng string. substr chỉ dùng một lần cho đáp án cuối, tốn theo độ dài xuất; tổng vẫn trong chặn trên.

Với n <= 200 000, các phép length *= 2, current + length và n + 1 trong bản mẫu còn vừa int32 có dấu thông dụng. Khi đổi giới hạn lớn hơn, phải kiểm tra lại phép nhân đôi và kiểu chỉ số, không chỉ tăng vùng mảng.

Các giá trị output ở đây là kết quả kỳ vọng để tự đối chiếu; bài học không khẳng định đã chạy mã nguồn.

## 8. Lặp ít nhất k lần, cho phép chồng nhau

Với 2 <= k <= n, xét một cửa sổ k hậu tố liên tiếp:

~~~text
sa[l], sa[l+1], ..., sa[l+k-1]
~~~

Tiền tố chung của cả nhóm có độ dài:

~~~text
min(lcp[l+1], ..., lcp[l+k-1])
~~~

Vì các lần xuất hiện của cùng một nội dung thành một đoạn sa liên tiếp, nếu một nội dung xuất hiện ít nhất k lần thì có một cửa sổ k hậu tố nằm trong nhóm đó.

Do đó độ dài đáp án:

~~~text
max theo l của min(lcp[l+1 .. l+k-1])
~~~

Đây là cực tiểu cửa sổ độ rộng k − 1 trên LCP, rồi lấy cực đại trong các cửa sổ. Có thể dùng deque đơn điệu để tính O(n) sau sa/lcp.

Các trường hợp biên:

~~~text
k = 1: đáp án toàn chuỗi, độ dài n
k > n: không có chuỗi con không rỗng đủ lần
k <= 0: không hợp lệ theo định nghĩa bài
~~~

### 8.1. Hàm tìm độ dài bằng deque

~~~cpp
#include <deque>

// Tien dieu kien: lcp.size() = n, quy uoc lcp[0] = 0.
// k >= 1; k > n tra 0.
int longestAtLeastK(const vector<int>& lcp, int k) {
    int n = static_cast<int>(lcp.size());

    if (k == 1) {
        return n;
    }
    if (k > n) {
        return 0;
    }

    deque<int> minimum;
    int answer = 0;

    for (int r = 1; r < n; ++r) {
        // Cua so can cac canh LCP tu r-k+2 den r.
        int firstAllowed = r - k + 2;

        while (!minimum.empty() &&
               minimum.front() < firstAllowed) {
            minimum.pop_front();
        }

        while (!minimum.empty() &&
               lcp[minimum.back()] >= lcp[r]) {
            minimum.pop_back();
        }
        minimum.push_back(r);

        if (r >= k - 1) {
            answer = max(answer, lcp[minimum.front()]);
        }
    }

    return answer;
}
~~~

Mỗi chỉ số vào deque một lần và rời deque tối đa một lần. Giá trị tại đầu deque là nhỏ nhất trong các cạnh LCP còn thuộc cửa sổ.

Với "banana", k = 3:

~~~text
cửa sổ ba hậu tố đầu:
a, ana, anana

LCP chung = min(1, 3) = 1
~~~

Đáp án là "a", độ dài 1, xuất hiện ba lần. "ana" xuất hiện hai lần nên không đủ.

Với "aaaaa", k = 3, độ dài lớn nhất là 3: "aaa" tại 0, 1, 2. Các lần xuất hiện chồng nhau vẫn được tính.

### 8.2. Khôi phục và đếm số lần

Khi lấy một cửa sổ tốt nhất, lưu hạng đầu l và độ dài L. Nội dung là tiền tố dài L của bất kỳ hậu tố trong cửa sổ, chẳng hạn s[sa[l]..sa[l]+L).

Cửa sổ chỉ chứng minh **ít nhất k** lần. Nếu muốn số lần thực của nội dung, mở rộng sang trái/phải trong sa khi LCP nối còn >= L; kích thước cả nhóm là số lần xuất hiện.

Không báo “đúng k lần” chỉ vì đã chọn một cửa sổ k phần tử trong nhóm lớn hơn.

## 9. Hai lần xuất hiện không chồng nhau

Nếu hai vị trí bắt đầu là x < y và độ dài nội dung L:

~~~text
không chồng nhau <=> y - x >= L
~~~

Độ dài LCP chỉ bảo đảm nội dung bằng nhau; chưa bảo đảm khoảng cách vị trí đủ xa.

### 9.1. Vì sao chỉ kiểm tra cặp sa kề nhau không đủ?

Với s = "aaaaaa":

~~~text
sa = [5, 4, 3, 2, 1, 0]
~~~

Mọi cặp kề trong sa có khoảng cách vị trí 1. Nếu chỉ lấy min(LCP, khoảng cách) cho mỗi cặp kề, sẽ chỉ thu được 1.

Nhưng "aaa" xuất hiện tại 0 và 3, hai đoạn [0,3), [3,6) không chồng; đáp án dài 3. Hai vị trí xa nhất có thể không nằm cạnh nhau trong sa.

Tính chất cặp kề đủ cho lặp cho phép chồng không được giữ nguyên khi thêm ràng buộc vị trí.

### 9.2. Kiểm tra một độ dài L

Gom các hậu tố thành nhóm bằng các cạnh LCP >= L. Trong mỗi nhóm, mọi hậu tố đều có chung tiền tố L ký tự.

Giữ:

~~~text
minStart = vị trí nhỏ nhất trong nhóm
maxStart = vị trí lớn nhất trong nhóm
~~~

Có hai lần không chồng nhau khi:

~~~text
maxStart - minStart >= L
~~~

Cặp xa nhất là đủ cho yêu cầu hai lần: nếu có cặp nào đủ khoảng cách, khoảng cách cực đại cũng đủ. Nếu cực đại chưa đủ, mọi cặp khác đều không đủ.

### 9.3. Hàm kiểm tra

~~~cpp
bool hasNonOverlappingPair(
    const vector<int>& sa,
    const vector<int>& lcp,
    int length
) {
    int n = static_cast<int>(sa.size());

    if (length == 0) {
        return true; // Moc kha thi cho tim kiem nhi phan.
    }
    if (n == 0) {
        return false;
    }

    int minimumStart = sa[0];
    int maximumStart = sa[0];

    for (int r = 1; r < n; ++r) {
        if (lcp[r] < length) {
            minimumStart = sa[r];
            maximumStart = sa[r];
        } else {
            minimumStart = min(minimumStart, sa[r]);
            maximumStart = max(maximumStart, sa[r]);

            if (maximumStart - minimumStart >= length) {
                return true;
            }
        }
    }

    return false;
}
~~~

Một nhóm đơn lẻ không đủ chứng minh hai lần xuất hiện. Hàm chỉ kiểm tra khoảng cách sau khi nối thêm một hậu tố qua LCP đủ dài.

Tại length = 0, hàm trả true như một mốc thuật toán; đó không phải việc cộng chuỗi rỗng vào tập đáp án không rỗng của bài.

### 9.4. Tìm kiếm nhị phân độ dài

Nếu có một nội dung dài L xuất hiện ở hai đoạn rời nhau, lấy tiền tố ngắn hơn của hai đoạn vẫn có nội dung bằng nhau và vẫn rời nhau. Vì vậy tính khả thi đơn điệu theo L.

Hai đoạn rời cùng dài L cần 2L <= n. Có thể tìm:

~~~cpp
int longestNonOverlapping(
    const vector<int>& sa,
    const vector<int>& lcp
) {
    int n = static_cast<int>(sa.size());
    int lo = 0;
    int hi = n / 2;

    while (lo < hi) {
        int middle = lo + (hi - lo + 1) / 2;

        if (hasNonOverlappingPair(sa, lcp, middle)) {
            lo = middle;
        } else {
            hi = middle - 1;
        }
    }

    return lo;
}
~~~

Mỗi lần kiểm tra O(n), có O(log(n + 1)) lần; tổng O(n log n) sau khi xây sa/lcp. Bộ nhớ phụ kiểm tra chỉ O(1).

Với "banana", đáp án rời nhau dài 2, có thể lấy "an" ở 1 và 3. Với "aaaaaa", đáp án 3.

Nếu cần hai vị trí, lần kiểm tra độ dài tối ưu có thể lưu minStart, maxStart khi gặp nhóm đạt điều kiện, rồi lấy nội dung tại một trong hai vị trí.

### 9.5. Ít nhất k lần không chồng là một yêu cầu khác

Điều kiện maxStart − minStart >= L chỉ chứng minh có **hai** lần rời nhau. Nó không đủ cho k >= 3.

Với một nhóm chung tiền tố dài L, muốn chọn nhiều vị trí không chồng, cần xét thứ tự tăng của các vị trí bắt đầu và chọn cách nhau ít nhất L. Chẳng hạn có thể chọn tham lam vị trí sớm nhất rồi vị trí kế tiếp đủ xa, sau khi đã có danh sách vị trí theo thứ tự.

Việc sắp vị trí trong từng nhóm và tổng chi phí qua các lần kiểm tra phải được tính riêng. Không gắn nguyên chặn O(n) của phép min–max cho biến thể k lần rời nhau.


## 10. Khi cần đếm theo tần suất: liên hệ suffix automaton

Suffix array nhóm theo thứ tự từ điển. Suffix automaton, thường gọi tắt là SAM, nhóm những chuỗi con có cùng tập vị trí kết thúc.

Với nội dung x, đặt:

~~~text
endpos(x) = tập các vị trí kết thúc của những lần xuất hiện x
~~~

Hai nội dung có cùng endpos thuộc cùng một trạng thái SAM. Vì có cùng tập vị trí kết thúc, chúng có cùng số lần xuất hiện, tính cả chồng nhau.

Một trạng thái v khác gốc biểu diễn đúng một nội dung ở mỗi độ dài trong khoảng:

~~~text
len[link[v]] + 1 .. len[v]
~~~

Trong đó:

- len[v] là độ dài lớn nhất của nội dung thuộc v.
- link[v] trỏ tới lớp hậu tố ngắn hơn với endpos khác.
- Khoảng trên có len[v] − len[link[v]] nội dung.

Vì các lớp phân hoạch toàn bộ nội dung chuỗi con không rỗng:

~~~text
distinct = Σ (len[v] - len[link[v]]), v khác gốc
~~~

Tư tưởng đường đi từ trạng thái đầu và khoảng độ dài mỗi lớp được trình bày trong [ghi chú suffix automaton của trại ICPC Brazil](https://maratona.ic.unicamp.br/BrazilianICPCSummerSchool2018/documents/2018-01-27-cheatsheet.pdf).

### 10.1. Tính số lần xuất hiện của một trạng thái

Trong cách xây SAM bằng thêm từng ký tự:

~~~text
trạng thái mới cur của mỗi lần thêm: occ ban đầu = 1
trạng thái clone:                  occ ban đầu = 0
gốc:                               occ ban đầu = 0
~~~

Mỗi vị trí văn bản đóng góp một lần kết thúc tại trạng thái cur được tạo khi đọc tới vị trí đó. Clone chia lại các lớp đã có, không đại diện cho một vị trí mới nên không được tự nhận thêm 1.

Sau khi xây xong, duyệt các trạng thái theo len giảm dần:

~~~text
occ[link[v]] += occ[v]
~~~

Sau lan truyền, occ[v] là kích thước endpos của mọi nội dung thuộc v. Thứ tự giảm len bảo đảm các lớp dài đã gửi đủ đóng góp trước khi lớp ngắn gửi tiếp.

Quy tắc khởi tạo và lan số lần theo suffix link được mô tả trong [CP-Algorithms — Suffix Automaton](https://cp-algorithms.com/string/suffix-automaton.html).

Không lan theo thứ tự id giảm nếu chưa chứng minh id đồng nhất với thứ tự len: clone tạo sau có thể có len nhỏ hơn nhiều trạng thái cũ.

### 10.2. Các công thức theo tần suất

Gọi width[v] = len[v] − len[link[v]].

~~~text
số nội dung xuất hiện đúng k lần:
    Σ width[v] trên các v có occ[v] = k

số nội dung xuất hiện ít nhất k lần:
    Σ width[v] trên các v có occ[v] >= k

độ dài lớn nhất xuất hiện ít nhất k lần:
    max len[v] trên các v có occ[v] >= k
~~~

Mỗi nội dung trong cùng khoảng trạng thái có chung occ. Vì vậy dùng len[v] để lấy độ dài lớn nhất trong lớp là hợp lệ.

Một đẳng thức đối chiếu hữu ích:

~~~text
Σ occ[v] × width[v]
= n(n + 1)/2
~~~

Vế trái đếm mỗi nội dung đúng theo số vị trí xuất hiện của nó; vế phải đếm mọi đoạn theo vị trí.

Với "banana":

~~~text
tần suất 1: 10 nội dung
tần suất 2:  4 nội dung
tần suất 3:  1 nội dung

tổng nội dung = 10 + 4 + 1 = 15
tổng lần      = 10 + 2×4 + 3×1 = 21
~~~

Bốn nội dung xuất hiện hai lần là an, ana, n, na. Nội dung a xuất hiện ba lần.

### 10.3. Một hàm C++17 để thống kê tần suất bằng SAM

Hàm dưới là một phương án bổ sung độc lập với suffix array. Nó nhận chuỗi a–z, n <= 200 000, trả:

~~~text
distinctExactly[k]: số nội dung khác nhau có đúng k lần
longestAtLeast[k]:  độ dài lớn nhất có ít nhất k lần
~~~

Các chỉ số k có ý nghĩa từ 1 tới n; ô 0 không dùng. Với chuỗi rỗng, cả hai vector chỉ có một ô 0.

~~~cpp
#include <algorithm>
#include <array>
#include <cstdint>
#include <string>
#include <vector>
using namespace std;

struct FrequencySummary {
    vector<int64_t> distinctExactly;
    vector<int> longestAtLeast;
};

FrequencySummary summarizeWithSam(const string& s) {
    struct State {
        array<int, 26> next;
        int len = 0;
        int link = -1;
        int64_t occ = 0;

        State() {
            next.fill(-1);
        }
    };

    int n = static_cast<int>(s.size());
    vector<State> states;
    states.reserve(2 * n + 1);
    states.emplace_back();

    int last = 0;

    for (char ch : s) {
        int c = ch - 'a';

        int current = static_cast<int>(states.size());
        states.emplace_back();
        states[current].len = states[last].len + 1;
        states[current].occ = 1;

        int p = last;
        while (p != -1 && states[p].next[c] == -1) {
            states[p].next[c] = current;
            p = states[p].link;
        }

        if (p == -1) {
            states[current].link = 0;
        } else {
            int q = states[p].next[c];

            if (states[p].len + 1 == states[q].len) {
                states[current].link = q;
            } else {
                State copied = states[q];
                copied.len = states[p].len + 1;
                copied.occ = 0;

                int clone = static_cast<int>(states.size());
                states.push_back(copied);

                while (p != -1 && states[p].next[c] == q) {
                    states[p].next[c] = clone;
                    p = states[p].link;
                }

                states[q].link = clone;
                states[current].link = clone;
            }
        }

        last = current;
    }

    int stateCount = static_cast<int>(states.size());

    // Counting sort theo len, mien len la 0..n.
    vector<int> lengthCount(n + 1, 0);
    for (const State& state : states) {
        ++lengthCount[state.len];
    }
    for (int length = 1; length <= n; ++length) {
        lengthCount[length] += lengthCount[length - 1];
    }

    vector<int> order(stateCount);
    for (int v = stateCount - 1; v >= 0; --v) {
        order[--lengthCount[states[v].len]] = v;
    }

    // Goc la trang thai duy nhat len = 0, nam dau order.
    for (int i = stateCount - 1; i > 0; --i) {
        int v = order[i];
        int parent = states[v].link;
        states[parent].occ += states[v].occ;
    }

    FrequencySummary result;
    result.distinctExactly.assign(n + 1, 0);
    result.longestAtLeast.assign(n + 1, 0);

    for (int v = 1; v < stateCount; ++v) {
        int frequency = static_cast<int>(states[v].occ);
        int width =
            states[v].len - states[states[v].link].len;

        result.distinctExactly[frequency] += width;
        result.longestAtLeast[frequency] = max(
            result.longestAtLeast[frequency],
            states[v].len
        );
    }

    // Tu gia tri theo dung tan suat sang "it nhat".
    for (int k = n - 1; k >= 1; --k) {
        result.longestAtLeast[k] = max(
            result.longestAtLeast[k],
            result.longestAtLeast[k + 1]
        );
    }

    return result;
}
~~~

Hàm xây cấu trúc, lan occ **một lần** rồi thống kê. Không tiếp tục thêm ký tự sau khi đã lan occ rồi lan lại trên các giá trị đã cộng mà không có cách cập nhật đúng; sẽ có nguy cơ đếm trùng.

Clone sao chép các chuyển và link của q nhưng phải đổi len và đặt occ về 0. Việc clone là chia lớp endpos để giữ đúng khoảng độ dài, không phải tạo một lần xuất hiện mới.

Một lượt thêm tạo tối đa hai trạng thái. Với alphabet cố định, cách xây chuẩn và các mảng 26 con có thời gian O(n), số trạng thái O(n), bộ nhớ O(26n). Khi alphabet được lưu bằng map, chi phí tìm/cập nhật chuyển cần được tính lại.

### 10.4. Tần suất không giải quyết ngay yêu cầu không chồng

occ >= 2 chứng minh có hai vị trí, nhưng chúng vẫn có thể chồng. Trong "aaaaa", occ của "aaaa" là 2 mà hai đoạn giao nhau.

Nếu muốn dùng SAM cho hai lần không chồng, cần thêm thông tin vị trí kết thúc, chẳng hạn minEnd và maxEnd của lớp. Khoảng cách đầu và cuối bằng nhau với các đoạn cùng độ dài:

~~~text
maxEnd - minEnd >= L
~~~

mới chứng minh hai lần dài L rời nhau. Việc ghép khoảng độ dài của lớp với điều kiện khoảng cách phải được xét rõ; không chỉ lấy max len[v] khi occ[v] >= 2.

Bản SA ở phần 9 đã cung cấp một cách kiểm tra hoàn chỉnh bằng nhóm hậu tố và min–max vị trí.

## 11. Chuỗi con thứ k khác nhau theo thứ tự từ điển

Các nội dung mới do hạng r tạo có độ dài:

~~~text
lcp[r] + 1, lcp[r] + 2, ..., n - sa[r]
~~~

Chúng cùng là tiền tố của một hậu tố, nên đứng theo độ dài tăng. Toàn bộ các nhóm nội dung mới, theo r tăng, tạo danh sách nội dung khác nhau theo từ điển.

Lý do: mọi nội dung bắt đầu bằng một tiền tố x xuất hiện trong một đoạn hậu tố liên tiếp. Khi sang một hậu tố mới, các tiền tố ngắn đã có bị bỏ bằng lcp; phần mới còn lại nằm sau các nội dung đã ghi trước đó.

Với k 1-based:

1. Tính cnt = n − sa[r] − lcp[r].
2. Nếu k > cnt, bỏ nhóm, k -= cnt.
3. Nếu k <= cnt, độ dài cần lấy là lcp[r] + k.
4. Trả tiền tố độ dài ấy của hậu tố sa[r].

~~~cpp
#include <optional>

optional<pair<int, int>> kthDistinctSpan(
    const vector<int>& sa,
    const vector<int>& lcp,
    int64_t k
) {
    int n = static_cast<int>(sa.size());

    if (k <= 0) {
        return nullopt;
    }

    for (int r = 0; r < n; ++r) {
        int64_t block = n - sa[r] - lcp[r];

        if (k > block) {
            k -= block;
        } else {
            int length = lcp[r] + static_cast<int>(k);
            return pair<int, int>{sa[r], length};
        }
    }

    return nullopt;
}
~~~

Đây là (start, length), chưa sao chép nội dung. Một truy vấn quét O(n); nếu nhiều truy vấn, lưu tổng tiền tố của block để tìm nhóm bằng nhị phân O(log n), rồi xác định độ dài O(1).

Với "banana", phần đầu danh sách là:

~~~text
a, an, ana, anan, anana, b, ba, ban, bana, banan, banana, ...
~~~

k = 3 trả "ana".

Nếu đề tính cả bản sao theo vị trí, các block trên không còn đúng. Không thay cnt bằng một công thức tùy ý để biến truy vấn distinct thành truy vấn có trùng; khi ấy cần xét trọng số tần suất trong cấu trúc phù hợp.

## 12. Lặp bất kỳ khác với chu kỳ và hai bản sao liền nhau

Với s = "abxab", nội dung "ab" xuất hiện hai lần nhưng cả chuỗi không phải các bản sao của "ab". Với "banana", "ana" lặp chồng mà không tạo một đoạn "anaana".

Một đoạn x + x, thường gọi là hai bản sao liên tiếp của x, có điều kiện:

~~~text
LCP của hậu tố bắt đầu i và i + |x| ít nhất |x|
~~~

Nếu đã có RMQ cho LCP tùy ý, kiểm tra một cặp (i, |x|) có thể nhanh. Nhưng vẫn có thể có Θ(n²) cặp ứng viên. Truy vấn nhanh không tự biến việc tìm tất cả các lần lặp liền nhau thành O(n).

Toàn chuỗi là lặp nguyên khối lại thường được xử lý gọn bằng prefix-function hoặc Z:

~~~text
p = n - pi[n - 1]
lặp nguyên khối ngắn hơn n khi p < n và n % p == 0
~~~

Không cần suffix array chỉ để kiểm tra một toàn chuỗi là lũy thừa của khối ngắn hơn. Ngược lại, một phép kiểm tra chu kỳ toàn chuỗi không thay thế được bài tìm đoạn lặp ở vị trí bất kỳ.

Khi đọc từ “repeat” trong đề, xác định:

~~~text
nội dung xuất hiện ở đâu?
có yêu cầu liền nhau không?
có được chồng không?
đếm lần hay đếm nội dung?
cần ít nhất hay đúng k lần?
~~~

## 13. Chọn suffix array hay suffix automaton

| Yêu cầu chính | Hướng phù hợp để xem xét |
|---|---|
| Đếm nội dung khác nhau của một chuỗi tĩnh | SA/LCP hoặc SAM |
| Lấy nội dung theo thứ tự từ điển | SA/LCP có các nhóm tiền tố tự nhiên |
| LCP giữa nhiều hậu tố | SA, rank, LCP và RMQ |
| Longest repeated substring, cho phép chồng | max LCP hoặc SAM với occ |
| Lặp ít nhất k lần trong một lần hỏi | Cửa sổ LCP hoặc thống kê SAM |
| Thống kê số nội dung theo đúng tần suất | SAM với occ và khoảng len |
| Hai lần không chồng | Nhóm LCP + min–max, hoặc SAM có vị trí bổ sung |
| Thêm ký tự và duy trì số nội dung khác nhau | SAM có cách cập nhật theo mỗi lần mở rộng |
| Sửa ký tự tùy ý trong chuỗi | Các cấu trúc tĩnh trên không tự đáp ứng |

Một cấu trúc được xây từ s không tự cập nhật khi thay ký tự ở giữa s. Các rank, LCP hoặc lớp endpos có thể đổi ở nhiều nơi.

Không cần giữ cả SA và SAM trong một bài chỉ hỏi số nội dung nếu một cách đã đủ. Hai cách cùng hữu ích trong bài học vì cho hai cách nhìn; trong bài nộp, chọn theo yêu cầu, độ tin cậy cài đặt và giới hạn bộ nhớ.

## 14. Phân tích giới hạn thời gian và bộ nhớ

### 14.1. Đầu ra thống kê có thể nhỏ dù tập nội dung lớn

Số nội dung khác nhau có thể là Θ(n²), nhưng một con số đếm vừa int64 ở các giới hạn thông dụng. SA và SAM biểu diễn gọn các lớp thông tin, không giữ nội dung của từng chuỗi.

Nếu đề yêu cầu **in mọi nội dung khác nhau**, thời gian còn bị chặn dưới bởi số nội dung và tổng số ký tự phải in. Không thể lấy chặn O(n log n) của bước xây SA để mô tả toàn bộ output Θ(n²) hoặc lớn hơn.

### 14.2. Bộ nhớ của bản SA

Bản nhân đôi trong code dùng các mảng int theo n + 1:

~~~text
text, order, cls, count, shifted, nextClass
~~~

Phần xây có O(n) ô, rồi trả một vector sa mới. Một số vùng có thể cùng sống khi tạo kết quả trước khi hàm kết thúc. Phần LCP còn có rank và lcp.

Nếu int 4 byte, mốc của vài mảng này thường nhỏ hơn một cấu trúc giữ 26 con ở mỗi trạng thái SAM. Nhưng phải tính theo biến thật, capacity và vòng đời; không lấy một con số mảng tối thiểu để khẳng định RSS.

Không đặt các mảng dài n lớn thành biến tự động trên stack nếu môi trường có stack nhỏ. Các vector trong mẫu giữ dữ liệu phần tử trên vùng động.

### 14.3. Bộ nhớ của bản SAM

Một trạng thái có 26 chỉ số int, len, link và occ. Nếu môi trường có sizeof(State) = 120 byte, reserve khoảng 2n + 1 ô ở n = 200 000 dành gần:

~~~text
400 001 × 120 = 48 000 120 byte
~~~

trước các mảng thứ tự, tần suất và dữ liệu khác. Các phép tính này dùng giả định sizeof; cần xác nhận trên môi trường tương ứng khi sát giới hạn.

Nếu giảm bảng con sang cạnh thưa, không giữ nguyên lời hứa tìm chuyển O(1) mà bỏ qua chi phí biểu diễn mới.

### 14.4. Số nguyên và các phép nhân

Phân biệt:

~~~text
id, len, lcp:      thường vừa int ở n <= 200 000
số nội dung:      cần int64
tổng số lần:      cần int64
k thứ tự:         cần int64
tổng độ dài:      cần chặn riêng và tính kiểu rộng từ đầu
~~~

Nếu tính width × occ, mở rộng ít nhất một toán hạng trước phép nhân. Nếu tính tổng độ dài qua công thức ba thừa số, có thể chia một thừa số chẵn trước để giảm tích trung gian, hoặc dùng kiểu rộng hơn theo giới hạn.

Đừng để một phép tính đã tràn ở int rồi mới gán sang int64.

## 15. Các ca kiểm thử có kết quả kỳ vọng

Phần này hướng dẫn người học tự kiểm thử. Không phải báo cáo đã chạy chương trình hoặc Content QA.

### 15.1. Ca nhỏ tổng hợp

| Chuỗi | Số nội dung khác nhau | Dài nhất lặp, cho phép chồng | Dài nhất lặp hai lần rời |
|---|---:|---:|---:|
| Rỗng | 0 | 0 | 0 |
| a | 1 | 0 | 0 |
| ab | 3 | 0 | 0 |
| aa | 2 | 1 | 1 |
| aaa | 3 | 2 | 1 |
| aaaaaa | 6 | 5 | 3 |
| ababab | 11 | 4 | 2 |
| banana | 15 | 3 | 2 |
| abcd | 10 | 0 | 0 |
| ababa | 9 | 3 | 2 |

Ca rỗng dùng bằng cách gọi trực tiếp các hàm; main đọc token không rỗng.

Với "ababab", "abab" ở vị trí 0 và 2 cho độ dài 4 khi cho chồng. Hai lần rời dài 3 không có: "aba" chỉ bắt đầu 0, 2 và chồng; "bab" chỉ bắt đầu 1, 3 và chồng. Lấy "ab" ở 0, 2 đạt độ dài 2.

### 15.2. Ca làm rõ định nghĩa

**Nhiều lần cùng nội dung.** Với "aaaa":

~~~text
số đoạn theo vị trí = 10
số nội dung khác nhau = 4
số nội dung lặp >= 2 = 3
~~~

**Cặp xa trong cùng nhóm.** Với "aaaaaa", cặp sa kề chỉ cách một vị trí, nhưng hai lần "aaa" ở 0 và 3 rời nhau.

**Nhiều nghiệm dài nhất.** Với "abxxcdabyycd", hai nội dung "ab", "cd" cùng lặp dài 2. Nếu yêu cầu nhỏ nhất theo từ điển, chọn "ab"; không lấy vị trí xuất hiện lại sớm hơn để suy thứ tự nội dung.

**Lặp không liền nhau.** Với "abxab", có "ab" lặp, nhưng không có hai khối "ab" đặt ngay cạnh nhau.

**Không lặp.** Với "abcdef", mọi LCP bằng 0. Số nội dung là 21; không có đáp án không rỗng cho lặp hai lần.

### 15.3. Kiểm tra số lần và k

Với "banana":

~~~text
k = 1: độ dài 6
k = 2: độ dài 3
k = 3: độ dài 1
k >= 4: độ dài 0
~~~

Với n ký tự a:

~~~text
số nội dung khác nhau = n
nội dung a^L có tần suất n - L + 1
độ dài lớn nhất lặp ít nhất k lần = n - k + 1
với 1 <= k <= n
~~~

Đây là họ ca có đáp án công thức, hữu ích cho cả cửa sổ LCP và lan occ của SAM.

### 15.4. Ca quy mô

- Chuỗi toàn cùng ký tự: LCP dài, kiểm tra Kasai và kiểu số.
- Chuỗi luân phiên: nhiều lặp chồng và nhiều cửa sổ tương tự.
- Chuỗi gần lặp nhưng đổi ký tự cuối: kiểm tra ranh giới khớp.
- Chuỗi có ít tiền tố chung: kiểm tra đếm phần mới gần tổng số đoạn.
- Một ký tự và hai ký tự: kiểm tra mảng LCP nhỏ và deque k = 2.
- k = 1, k = n, k = n + 1: kiểm tra nhánh biên.
- k thứ tự bằng 1, distinct, distinct + 1: kiểm tra bỏ nhóm và ngoài miền.
- Các ký tự ngoài alphabet mẫu nếu đã mở rộng cài đặt: kiểm tra ánh xạ và sentinel.

Đo riêng thời gian xây cấu trúc với thời gian tạo/in đáp án nếu output lớn. Một lần chạy ngẫu nhiên nhanh không chứng minh việc dựng bằng so trực tiếp hậu tố sẽ nhanh trên chuỗi lặp.

## 16. Bộ đối chiếu độc lập cho chuỗi rất nhỏ

Với n nhỏ, tạo map từ nội dung tới danh sách vị trí bắt đầu:

~~~text
với l từ 0 đến n-1:
    với r từ l+1 đến n:
        x = s[l..r)
        thêm l vào positions[x]
~~~

Từ đó có đáp án chuẩn:

~~~text
distinct = số khóa

longest repeated:
    max |x| với positions[x].size() >= 2

longest at least k:
    max |x| với positions[x].size() >= k

two non-overlapping:
    max |x| với max(positions[x]) - min(positions[x]) >= |x|

distinct exactly k:
    số khóa có positions[x].size() = k
~~~

Các vị trí trong danh sách tới từ l tăng nhưng min/max vẫn nên được hiểu theo giá trị vị trí, không theo thứ tự từ điển.

Nếu dùng std::map<string, ...>, thứ tự khóa còn cho danh sách nội dung khác nhau để kiểm tra kth. Cách vét cạn chỉ dùng cho chuỗi ngắn, chẳng hạn bắt đầu n <= 30; nó cố tình tốn nhiều công để giữ ý nghĩa đơn giản, không thay lời giải cho giới hạn lớn.

### 16.1. Kiểm tra riêng SA và LCP

Với n rất nhỏ:

1. Tạo mọi hậu tố trực tiếp rồi sắp để lấy sa chuẩn.
2. So sa có đúng hoán vị 0..n − 1 không.
3. So hai hậu tố kề bằng vòng lặp ký tự để tính LCP chuẩn.
4. Đối chiếu toàn bộ mảng, không chỉ tổng LCP.

Một sa sai có thể tình cờ cho tổng đúng ở một chuỗi. Một lcp sai ở hai ô bù nhau còn có thể giữ số nội dung đúng nhưng làm lặp dài nhất sai.

### 16.2. Các quan hệ đối chiếu

- Đổi tên ký tự bằng ánh xạ một-một giữ số nội dung và số lần xuất hiện tương ứng; nếu ánh xạ không giữ thứ tự, sa có thể đổi nhưng các số đếm vẫn giữ.
- Đảo chuỗi giữ số nội dung khác nhau, phân bố theo độ dài và tần suất, độ dài lặp lớn nhất, cả yêu cầu hai lần rời.
- Thêm ký tự vào cuối không thể giảm số nội dung khác nhau.
- Với n > 0: n <= distinct <= n(n + 1)/2.
- Mỗi newCount[r] phải không âm.
- max LCP không vượt n − 1 với các hậu tố khác nhau.
- Đáp án lặp ít nhất k lần không tăng khi k tăng.
- Đáp án hai lần không chồng không vượt n/2 và không vượt đáp án cho phép chồng.
- Σ distinctExactly[k] = distinct.
- Σ k × distinctExactly[k] = n(n + 1)/2.
- Mọi nội dung trả bởi kth phải xuất hiện trong input và đúng vị trí trong danh sách khóa chuẩn.

Đây là các kiểm tra hỗ trợ, không thay thế chứng minh thuật toán. Với SAM, đẳng thức tổng có trọng số đặc biệt hữu ích để phát hiện occ clone bị khởi tạo sai hoặc lan nhiều lần.

## 17. Lỗi thường gặp và cách khoanh vùng

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đếm đoạn theo vị trí thay vì nội dung | Trả n(n+1)/2 cho mọi chuỗi | Dùng phần tiền tố mới hoặc lớp SAM |
| Giữ mọi hậu tố như string | Bộ nhớ sao chép Θ(n²) | Lưu chỉ số bắt đầu |
| So trực tiếp hậu tố trong comparator rồi gọi là O(n log n) | TLE ở chuỗi lặp | Dùng hạng, counting/radix theo cách xây đã phân tích |
| Trộn hai quy ước LCP | Cửa sổ và công thức lệch một | Chốt lcp[r] so sa[r-1], sa[r] |
| Đếm cả sentinel như dữ liệu | Sai số lượng và nội dung | Loại hậu tố sentinel trước ứng dụng |
| Dùng int cho tổng số nội dung | Tràn ở n lớn | Dùng int64 ngay từ phép nhân đầu |
| Lấy ΣLCP làm số nội dung lặp | Sai khi một nội dung có nhiều lần | Dùng công thức đếm nội dung lặp hoặc SAM theo occ |
| max LCP cho bài không chồng | Nhận đoạn giao nhau | Thêm điều kiện khoảng cách trong cả nhóm |
| Chỉ xét min(LCP, khoảng cách) của cặp sa kề | Bỏ cặp xa trong nhóm | Gom nhóm LCP >= L và giữ min–max vị trí |
| Cửa sổ k giá trị LCP cho k hậu tố | Đếm sai số cạnh | k hậu tố cần k − 1 giá trị LCP |
| Nhận cửa sổ k là đúng k lần | Bỏ qua các hậu tố ngoài cửa sổ cùng tiền tố | Mở rộng nhóm hoặc dùng occ đúng |
| Clone có occ = 1 | Tạo thêm lần xuất hiện giả | Clone bắt đầu 0, cur mới bắt đầu 1 |
| Lan occ theo id thay vì len | Kết quả phụ thuộc lịch sử clone | Sắp theo len giảm |
| Lan occ lại trên giá trị đã lan | Đếm cộng dồn trùng | Tách dữ liệu gốc/lan hoặc tính một lần |
| Chỉ nhìn terminal SAM để đếm chuỗi con | Bỏ các đoạn không phải hậu tố | Mọi đường từ gốc biểu diễn đoạn; công thức khoảng len bỏ gốc |
| kth có trùng dùng block distinct | Sai thứ hạng | Chọn mô hình đúng trọng số tần suất |
| Sửa văn bản nhưng giữ cấu trúc cũ | SA/LCP/endpos không còn đúng | Xây lại hoặc dùng phương pháp cập nhật riêng |

Nếu chỉ sai ở k lớn, kiểm tra độ rộng cửa sổ và trường hợp k > n trước. Nếu số nội dung đúng nhưng số lần sai trong SAM, kiểm tra clone và thứ tự lan. Nếu biến thể không chồng sai trên chuỗi toàn a, kiểm tra có đang xét cả nhóm hay chỉ cặp kề.

## 18. Bài tập thực hành

### 18.1. Đề bài

**Bài 1 — Đếm bằng LCP.** Với s = "ababa", tự lập sa, lcp theo quy ước bài. Tính số nội dung khác nhau, độ dài lặp lớn nhất và số nội dung có ít nhất hai lần.

**Bài 2 — Độ dài và số lần.** Với "banana", liệt kê các nội dung khác nhau theo độ dài 1, 2, 3, rồi đối chiếu phân bố 3, 3, 3, 3, 2, 1. Tính số nội dung xuất hiện đúng 1, đúng 2, đúng 3 lần.

**Bài 3 — Chồng nhau.** Với "aaaaaa", tính đáp án cho:
1. Ít nhất hai lần, cho phép chồng.
2. Ít nhất ba lần, cho phép chồng.
3. Hai lần không chồng.
Giải thích vì sao cặp kề trong sa không đủ cho ý 3.

**Bài 4 — Cửa sổ.** Cho sa của "banana" và lcp = [0, 1, 3, 0, 0, 2]. Với k = 3, ghi cực tiểu của từng cửa sổ ba hậu tố rồi lấy cực đại.

**Bài 5 — Chuỗi con thứ k.** Với "aba", viết toàn bộ danh sách nội dung khác nhau theo từ điển. Tìm k = 1, 3, 5; k = 6 có hợp lệ không? Ghi đóng góp theo từng hậu tố.

**Bài 6 — Kiểu số.** Nếu n = 100 000, cho chặn số nội dung khác nhau và lý do int32 không đủ. Nếu chỉ có chuỗi a^n, đáp án distinct thực tế bằng bao nhiêu? Chặn tổng quát và giá trị trên một họ ca khác nhau thế nào?

**Bài 7 — Tần suất SAM.** Với "aaaa", viết số nội dung ở mỗi tần suất k = 1..4 và kiểm tra hai tổng:
- Tổng số nội dung.
- Tổng có trọng số k.
Clone trong SAM có được thêm một vị trí kết thúc mới không?

**Bài 8 — Chọn biến thể.** Với "abxab", bài tìm đoạn lặp ở hai vị trí bất kỳ có đáp án nào? Điều đó có chứng minh toàn chuỗi lặp nguyên khối hay có đoạn "abab" không? Nêu công cụ gọn hơn khi chỉ hỏi toàn chuỗi có lặp nguyên khối.

**Bài 9 — Nộp bài đếm.** Giải [CSES — Distinct Substrings](https://cses.fi/problemset/task/2105). Chỉ in số nội dung, không in các dòng đáp án lặp của chương trình mẫu.

**Bài 10 — Nộp bài lặp.** Giải [CSES — Repeating Substring](https://cses.fi/problemset/task/2106). Đọc đúng định dạng khi không có đáp án và quy tắc cho nhiều nghiệm. Phân biệt yêu cầu của đề với biến thể hai đoạn không chồng trong bài học.

### 18.2. Phần tự đối chiếu

**Bài 1.**

~~~text
sa  = [4, 2, 0, 3, 1]
lcp = [0, 1, 3, 0, 2]

distinct = 5×6/2 - 6 = 9
longest repeated = 3, nội dung "aba"
~~~

Các nội dung lặp là a, ab, aba, b, ba: có 5. Tổng max(0, nextLcp − lcp[r]) cũng bằng 5.

**Bài 2.**

~~~text
dài 1: a, b, n
dài 2: an, ba, na
dài 3: ana, ban, nan
~~~

Các tần suất tổng hợp là:

~~~text
đúng 1: 10 nội dung
đúng 2: 4 nội dung
đúng 3: 1 nội dung
~~~

Tổng khác nhau 15; tổng theo vị trí 10 + 8 + 3 = 21.

**Bài 3.**

~~~text
hai lần cho chồng: 5, "aaaaa"
ba lần cho chồng:  4, "aaaa"
hai lần rời:      3, "aaa"
~~~

sa của chuỗi toàn a có các vị trí giảm từng đơn vị, nên mọi cặp kề chỉ cách 1. Cặp 0 và 3 trong cả nhóm mới chứng minh hai đoạn dài 3 rời nhau.

**Bài 4.**

Các cửa sổ có cực tiểu:

~~~text
min(1,3) = 1
min(3,0) = 0
min(0,0) = 0
min(0,2) = 0
~~~

Đáp án độ dài 1, nội dung a.

**Bài 5.**

~~~text
sa  = [2, 0, 1]
lcp = [0, 1, 0]

các phần mới:
"a"   -> a
"aba" -> ab, aba
"ba"  -> b, ba

danh sách: a, ab, aba, b, ba
~~~

k = 1 trả a; k = 3 trả aba; k = 5 trả ba; k = 6 không hợp lệ.

**Bài 6.**

Chặn là 5 000 050 000, vượt int32 có dấu thông dụng. Với a^n, chỉ có n nội dung a, aa, ..., a^n. Cài đặt vẫn cần kiểu chịu được mọi input hợp lệ, không chỉ họ ca có ít nội dung.

**Bài 7.**

~~~text
k = 1: aaaa
k = 2: aaa
k = 3: aa
k = 4: a
~~~

Mỗi tần suất có một nội dung. Tổng là 4; tổng có trọng số 1 + 2 + 3 + 4 = 10. Clone chỉ chia lớp, không thêm vị trí kết thúc mới; occ khởi tạo bằng 0.

**Bài 8.**

"ab" lặp tại 0 và 3. Điều đó không chứng minh chuỗi là các khối nguyên, cũng không tạo đoạn abab. Nếu chỉ hỏi toàn chuỗi lặp nguyên khối, prefix-function hoặc Z thường gọn hơn suffix array.

**Bài 9.**

Dùng int64 cho đáp án và loại sentinel khỏi cấu trúc được áp công thức. Định dạng đề chỉ hỏi một con số.

**Bài 10.**

Lấy max LCP cho biến thể xuất hiện tại ít nhất hai vị trí. Khi không có nội dung lặp không rỗng, xuất đúng ký hiệu mà đề yêu cầu, không tự dùng NONE nếu đề quy định khác. Nội dung được phép khác ví dụ nếu vẫn tối ưu và đề cho chọn bất kỳ.

## 19. Tài liệu đọc thêm

- [CP-Algorithms — Suffix Array](https://cp-algorithms.com/string/suffix-array.html): xây mảng hậu tố, LCP và đếm tiền tố mới.
- [Stanford — Using LCP Arrays](https://web.stanford.edu/class/archive/cs/cs166/cs166.1206/lectures/03/Small03.pdf): ứng dụng LCP vào chuỗi lặp.
- [ICPC Brazil — Suffix automaton lecture notes](https://maratona.ic.unicamp.br/BrazilianICPCSummerSchool2018/documents/2018-01-27-cheatsheet.pdf): các lớp và khoảng độ dài của SAM.
- [CP-Algorithms — Suffix Automaton](https://cp-algorithms.com/string/suffix-automaton.html): thống kê endpos, số nội dung và số lần xuất hiện.
- [CSES — Distinct Substrings](https://cses.fi/problemset/task/2105): thực hành đếm nội dung khác nhau.
- [CSES — Repeating Substring](https://cses.fi/problemset/task/2106): thực hành tìm đoạn lặp dài nhất.

Mỗi nội dung chuỗi con là một tiền tố của hậu tố nào đó. Suffix array đặt những tiền tố giống nhau cạnh nhau; LCP đo phần đã có, còn các khoảng độ dài mới đếm phần chưa có. Khi bài thêm điều kiện về số lần hoặc khoảng cách vị trí, cần bổ sung đúng thông tin ấy thay vì giữ nguyên một công thức chỉ giải biến thể cơ bản.
