# So sánh đoạn, tìm chu kỳ và nhận diện chuỗi lặp

Nhiều bài chuỗi có cùng một phép toán nền: kiểm tra hai đoạn có nội dung giống nhau hay không. Khi hai đoạn ấy là một tiền tố và một hậu tố lệch nhau p vị trí, phép so sánh trở thành kiểm tra chu kỳ. Khi p còn chia hết độ dài chuỗi, ta nhận diện được một chuỗi ghép từ các bản sao nguyên vẹn của một khối.

Bài học này trình bày cách chọn công cụ so sánh, suy chu kỳ từ border và prefix-function, liệt kê chu kỳ bằng Z-function, rồi phân biệt chu kỳ có phần cuối thiếu với phép lặp nguyên khối. Cài đặt chính dùng thuật toán xác định, không cần hash để tìm chu kỳ của toàn chuỗi.

## 1. Quy ước chỉ số và các khái niệm

### 1.1. Đoạn nửa mở

Chuỗi s có độ dài n, đánh chỉ số từ 0. Dùng đoạn:

~~~text
s[l..r)
~~~

bao gồm l và không bao gồm r. Độ dài đoạn là r − l, với:

~~~text
0 <= l <= r <= n
~~~

Ví dụ s = "abcabcab":

~~~text
s[0..3) = "abc"
s[3..6) = "abc"
s[6..8) = "ab"
~~~

Hai đoạn đầu bằng nhau; đoạn cuối chỉ bằng một phần đầu của chúng.

Đoạn [l, l) là chuỗi rỗng. Hai đoạn rỗng bằng nhau. Đừng dùng công thức độ dài r − l + 1 của đoạn đóng trong các hàm dưới đây.

### 1.2. Chu kỳ cho phép phần cuối thiếu

Với chuỗi không rỗng, p là một **độ dài chu kỳ** nếu:

~~~text
1 <= p <= n
s[i] = s[i - p] với mọi i từ p đến n - 1
~~~

Tương đương:

~~~text
s[0..n-p) = s[p..n)
~~~

Nghĩa là lấy tiền tố dài p, lặp nó mãi rồi cắt đúng n ký tự sẽ nhận được s.

Ví dụ:

~~~text
s = "abcabcab", n = 8
p = 3
~~~

Ta có:

~~~text
abc | abc | ab
~~~

Phần cuối chỉ dài 2 vẫn được phép, nên 3 là chu kỳ dù 3 không chia hết 8.

p = n luôn là chu kỳ: không còn cặp chỉ số nào phải so. Đây là trường hợp hợp lệ, không phải bằng chứng chuỗi có cấu trúc lặp ngắn.

### 1.3. Lặp nguyên khối

Chuỗi là một phép lặp nguyên khối của t nếu:

~~~text
s = t^k = t + t + ... + t
~~~

với k là số nguyên dương. Nếu gọi s là chuỗi lặp không tầm thường, yêu cầu thêm k >= 2.

Với độ dài khối p:

~~~text
s lặp nguyên khối độ dài p
<=> p là chu kỳ và n % p == 0
~~~

Ví dụ:

| Chuỗi | Chu kỳ ngắn nhất | Khối nguyên ngắn nhất | Số bản sao |
|---|---:|---:|---:|
| "ababab" | 2 | 2, nội dung "ab" | 3 |
| "ababa" | 2 | 5, toàn chuỗi | 1 |
| "aaaa" | 1 | 1, nội dung "a" | 4 |
| "abcd" | 4 | 4, toàn chuỗi | 1 |

"ababa" có chu kỳ 2 nhưng không phải "ab" ghép một số nguyên lần. Đây là phản ví dụ cần nhớ khi đọc đề.

Một chuỗi không phải lũy thừa không tầm thường của chuỗi ngắn hơn thường được gọi là **nguyên thủy** trong nghĩa primitive word. Theo nghĩa đó, "ababa" nguyên thủy dù vẫn có chu kỳ ngắn hơn độ dài của nó.

### 1.4. Border

Một border độ dài b của s là tiền tố bằng hậu tố:

~~~text
s[0..b) = s[n-b..n)
~~~

Thông thường xét proper border:

~~~text
0 < b < n
~~~

Ta cũng dùng b = 0 như border rỗng khi suy chu kỳ n. Toàn chuỗi b = n không được dùng để tạo chu kỳ 0.

Ví dụ "ababa" có các border không rỗng đúng nghĩa là:

~~~text
"a"   độ dài 1
"aba" độ dài 3
~~~

Border không nhất thiết là một khối lặp nguyên vẹn; nó chỉ nói hai đầu bằng nhau.

## 2. So sánh đoạn trước khi chọn thuật toán

### 2.1. So bằng nội dung trực tiếp

Để kiểm tra hai đoạn [l1, r1), [l2, r2) bằng nhau:

1. Nếu độ dài khác, kết luận khác.
2. Nếu cùng độ dài L, so L cặp ký tự theo thứ tự.
3. Dừng ngay ở cặp khác nhau đầu tiên.

~~~cpp
#include <string>
using namespace std;

// Tien dieu kien: hai doan nua mo deu hop le.
bool equalDirect(
    const string& s,
    int l1,
    int r1,
    int l2,
    int r2
) {
    if (r1 - l1 != r2 - l2) {
        return false;
    }

    int length = r1 - l1;
    for (int offset = 0; offset < length; ++offset) {
        if (s[l1 + offset] != s[l2 + offset]) {
            return false;
        }
    }
    return true;
}
~~~

Thời gian xấu nhất O(L), bộ nhớ phụ O(1), không tạo chuỗi con. Các đoạn chồng lên nhau vẫn được so bình thường.

Với q truy vấn, chi phí là tổng độ dài đã kiểm tra. Nếu q ít hoặc các đoạn ngắn, cách trực tiếp có thể là lựa chọn tốt hơn tiền xử lý phức tạp. Nếu q và L đều cỡ 200 000, chặn qL có thể lên tới hàng chục tỷ cặp so sánh.

Đừng chỉ nhìn số truy vấn; cần xem tổng công thực sự có thể phát sinh theo ràng buộc.

### 2.2. So bằng nhau khác với so thứ tự từ điển

Để biết A < B theo thứ tự từ điển:

- Tìm vị trí khác nhau đầu tiên; ký tự nhỏ hơn quyết định.
- Nếu một đoạn là tiền tố của đoạn còn lại, đoạn ngắn hơn đứng trước.
- Nếu độ dài và nội dung đều bằng nhau, hai đoạn bằng nhau.

Ví dụ:

~~~text
"ab" < "aba"
"abz" > "aby"
~~~

Một dấu vân tay hash chỉ hỗ trợ suy đoán bằng nhau; giá trị hash số nhỏ hơn không có nghĩa chuỗi nhỏ hơn theo thứ tự từ điển.

Muốn so từ điển nhanh, thường tìm độ dài tiền tố chung dài nhất, gọi là LCP, rồi xem ký tự ngay sau phần chung hoặc độ dài hai đoạn.

### 2.3. Chọn công cụ theo hình dạng truy vấn

| Nhu cầu | Công cụ phù hợp để xem xét |
|---|---|
| Vài đoạn hoặc tổng độ dài so nhỏ | So trực tiếp |
| So mọi vị trí với tiền tố của cùng chuỗi | Z-function |
| Tìm border, chu kỳ của mọi tiền tố | Prefix-function |
| Nhiều phép so bằng nhau giữa đoạn tùy ý, chấp nhận cơ chế hash | Prefix hash, có phân tích va chạm |
| Cần so đoạn tùy ý chính xác sau tiền xử lý | Cấu trúc suffix array/LCP/RMQ hoặc bảng lớp tương đương |
| Chuỗi có cập nhật ký tự | Cấu trúc động thích hợp; mảng tĩnh không tự cập nhật |

Z-function không trực tiếp là một bảng trả lời mọi cặp đoạn. Prefix-function cũng không mã hóa mọi truy vấn giữa hai vị trí bất kỳ.

Suffix array và LCP là một hướng xác định cho việc so các hậu tố rồi suy so đoạn; không cần triển khai chúng chỉ để tìm chu kỳ toàn chuỗi trong bài này. [CP-Algorithms — Suffix Array](https://cp-algorithms.com/string/suffix-array.html).

## 3. Từ so sánh đoạn tới kiểm tra một chu kỳ

Định nghĩa cho ta ngay:

~~~text
p là chu kỳ
<=> equal(s[0..n-p), s[p..n))
~~~

Ví dụ "abcabcab", p = 3:

~~~text
tiền tố dài 5:  abcab
hậu tố từ 3:   abcab
~~~

Nếu p = 4:

~~~text
s[0..4) = abca
s[4..8) = bcab
~~~

hai đoạn khác nhau, nên 4 không là chu kỳ.

Một hàm trực tiếp:

~~~cpp
bool isPeriodDirect(const string& s, int p) {
    int n = static_cast<int>(s.size());
    if (p < 1 || p > n) {
        return false;
    }

    for (int i = p; i < n; ++i) {
        if (s[i] != s[i - p]) {
            return false;
        }
    }
    return true;
}
~~~

Mỗi p tốn O(n − p) xấu nhất. Thử mọi p bằng hàm này có tổng O(n²). Nó phù hợp cho n nhỏ hoặc bộ đối chiếu; với n lớn cần dùng chung thông tin giữa các p.

### 3.1. Quan hệ chu kỳ–border

Đặt:

~~~text
b = n - p
~~~

Điều kiện chu kỳ trở thành:

~~~text
s[0..b) = s[n-b..n)
~~~

Vì vậy:

~~~text
p là chu kỳ <=> n - p là độ dài border
~~~

Quan hệ đảo thứ tự: border càng dài thì chu kỳ tương ứng càng ngắn.

Với "ababa", n = 5:

~~~text
border 3 -> chu kỳ 2
border 1 -> chu kỳ 4
border 0 -> chu kỳ 5
~~~

Tất cả chu kỳ là 2, 4, 5. Số 5 không phải bội của chu kỳ nhỏ nhất 2. Không được kết luận mọi chu kỳ của một chuỗi hữu hạn đều là bội của chu kỳ nhỏ nhất.

### 3.2. Không tìm kiếm nhị phân trực tiếp theo p

Mệnh đề “p là chu kỳ” không đơn điệu theo p.

Với "ababab":

~~~text
p = 2: true
p = 3: false
p = 4: true
~~~

Do đó không thể tìm chu kỳ ngắn nhất bằng tìm kiếm nhị phân trên 1..n với một phép kiểm tra chu kỳ thông thường, dù mỗi phép kiểm tra có thể rất nhanh.

Tiền tố chung dài nhất có tính đơn điệu theo **độ dài so sánh**; tập chu kỳ theo **độ dịch p** thì không. Đừng chuyển tính đơn điệu của bài toán này sang bài toán kia.

## 4. Prefix-function và chu kỳ ngắn nhất

### 4.1. Định nghĩa

pi[i] là độ dài proper border dài nhất của tiền tố s[0..i+1).

Ví dụ:

~~~text
s:      a b a b a
i:      0 1 2 3 4
pi[i]:  0 0 1 2 3
~~~

Ở i = 4, tiền tố đang xét là toàn chuỗi "ababa"; border dài nhất là "aba", nên pi[4] = 3.

Từ quan hệ chu kỳ–border:

~~~text
p_min = n - pi[n - 1]
~~~

Đây là chu kỳ ngắn nhất theo định nghĩa cho phép cắt phần lặp cuối. Chưa có điều kiện chia hết ở bước này.

### 4.2. Tính pi mà không thử mọi border

Khi xử lý ký tự s[i], giả sử j = pi[i − 1]. Đang có một border dài j của tiền tố trước đó. Muốn kéo dài nó, thử:

~~~text
s[i] == s[j]
~~~

Nếu khớp, border mới dài j + 1.

Nếu không khớp, một ứng viên ngắn hơn phải là border của phần tiền tố dài j. Ứng viên dài nhất tiếp theo là:

~~~text
j = pi[j - 1]
~~~

Lặp lại việc lùi theo liên kết này thay vì giảm j từng đơn vị hoặc so lại cả đoạn.

~~~cpp
#include <vector>

vector<int> prefixFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> pi(n, 0);

    for (int i = 1; i < n; ++i) {
        int j = pi[i - 1];

        while (j > 0 && s[i] != s[j]) {
            j = pi[j - 1];
        }

        if (s[i] == s[j]) {
            ++j;
        }

        pi[i] = j;
    }

    return pi;
}
~~~

Với chuỗi rỗng, vòng lặp không chạy và trả mảng rỗng. Không được lấy pi[n − 1] khi n = 0.

Prefix-function, cách lùi theo border và ứng dụng nén chuỗi được trình bày trong [CP-Algorithms — Prefix function](https://cp-algorithms.com/string/prefix-function.html).

### 4.3. Vì sao O(n)?

Biến j mô tả độ dài phần khớp hiện tại. Mỗi bước i chỉ có thể tăng j thêm 1. Các lần lùi trong while làm j giảm thật sự.

Trên toàn lượt, tổng số lần tăng chỉ O(n); số lần giảm không thể vượt quá tổng lượng đã tăng, tính cả trạng thái ban đầu 0. Do đó tổng công của các vòng while là O(n), ngoài O(n) bước duyệt.

Không phân tích một vòng while riêng rồi nhân với n mà bỏ qua việc nó tiêu hao trạng thái đã tích lũy. Tương tự, không nói pi[i] luôn tăng: nó có thể giảm nhiều tại một vị trí, nhưng tổng công vẫn tuyến tính.

### 4.4. Một ví dụ fallback

Dùng s = "ababaca":

~~~text
i:      0 1 2 3 4 5 6
s[i]:   a b a b a c a
pi[i]:  0 0 1 2 3 0 1
~~~

Ở i = 5, s[i] = c:

~~~text
j = pi[4] = 3
s[3] = b khác c -> j = pi[2] = 1
s[1] = b khác c -> j = pi[0] = 0
s[0] = a khác c -> pi[5] = 0
~~~

Không có border nào kéo dài được qua c. Ở i = 6, a khớp với s[0], nên pi[6] = 1.

Chu kỳ ngắn nhất của toàn chuỗi:

~~~text
p_min = 7 - 1 = 6
~~~

Dùng tiền tố "ababac" lặp rồi lấy 7 ký tự cho "ababaca"; không thể dùng khối ấy lặp nguyên lần để có độ dài 7.

## 5. Liệt kê mọi chu kỳ bằng chuỗi border

Sau khi có pi, các border không rỗng của toàn chuỗi có thể được liệt kê bằng:

~~~text
b = pi[n - 1]
trong khi b > 0:
    dùng border b
    b = pi[b - 1]
~~~

Vì sao không bỏ sót? Nếu một border có độ dài b, mọi border ngắn hơn của toàn chuỗi cũng là border của tiền tố dài b. Các liên kết pi đi lần lượt qua những border dài nhất còn lại.

Chuyển mỗi b thành p = n − b, rồi thêm p = n tương ứng border rỗng:

~~~cpp
vector<int> allPeriodsFromPrefix(const vector<int>& pi) {
    int n = static_cast<int>(pi.size());
    vector<int> periods;

    if (n == 0) {
        return periods;
    }

    int border = pi[n - 1];
    while (border > 0) {
        periods.push_back(n - border);
        border = pi[border - 1];
    }

    periods.push_back(n);
    return periods;
}
~~~

Các b giảm dần nên các p tăng dần; hàm không cần sắp xếp. Số border có thể là Θ(n), như chuỗi toàn a, nên việc xuất mọi chu kỳ có thể tốn Θ(n) ngay cả sau tiền xử lý.

Với "abcabca":

~~~text
pi[n - 1] = 4
border chain: 4 -> 1 -> 0
chu kỳ:      3, 6, 7
~~~

Đó là các khối "abc", "abcabc", toàn chuỗi, trong đó hai khối đầu có thể bị cắt ở lần lặp cuối.


## 6. Từ chu kỳ ngắn nhất tới khối lặp nguyên ngắn nhất

Với n > 0, đặt:

~~~text
p = n - pi[n - 1]
~~~

Khi đó độ dài khối nguyên ngắn nhất là:

~~~text
nếu n % p == 0:
    d = p
ngược lại:
    d = n
~~~

Số bản sao:

~~~text
k = n / d
~~~

Chuỗi có lặp không tầm thường khi k >= 2.

### 6.1. Chiều dễ: p chia hết n

Do p là chu kỳ, mọi ký tự ở vị trí i bằng ký tự ở vị trí i mod p. Nếu n chia hết p, các khối liên tiếp độ dài p đều bằng tiền tố đầu tiên.

Ví dụ:

~~~text
s = "xyzxyzxyz"
n = 9
pi[n - 1] = 6
p = 3
9 % 3 = 0

d = 3
k = 3
khối = "xyz"
~~~

Vì p đã là chu kỳ ngắn nhất, không thể có khối nguyên ngắn hơn nó.

### 6.2. Vì sao không thử một ước lớn hơn nếu p không chia hết n?

Đây là điểm không được bỏ qua khi dùng công thức.

Giả sử ngược lại có một khối nguyên độ dài q < n và q chia hết n. Khi ấy s = T^k với k >= 2, nên q <= n/2. Vì p là chu kỳ ngắn nhất, p <= q.

Xét một khối T dài q. Với mỗi chỉ số i trong 0..q − 1:

~~~text
s[i] = s[i + p]
~~~

Các chỉ số i + p đều còn trong hai khối đầu vì p <= q và có ít nhất hai khối. Do các khối q giống nhau:

~~~text
T[i] = T[(i + p) mod q]
~~~

Đi theo phép cộng p theo vòng q chia các chỉ số thành các nhóm đồng dư theo g = gcd(p, q). Các ký tự trong mỗi nhóm bằng nhau, nên T và toàn s có chu kỳ g.

Mà p là nhỏ nhất và g <= p, do đó g = p. Suy ra p chia q, rồi p chia n. Điều này mâu thuẫn với giả thiết p không chia n.

Vì vậy, khi n % p != 0, không có một khối nguyên ngắn hơn toàn chuỗi. Không cần thử lần lượt mọi ước của n sau đó.

### 6.3. Ba đại lượng cần xuất đúng theo đề

Đừng nhầm:

~~~text
p: chu kỳ ngắn nhất, có thể cắt phần cuối
d: độ dài khối nguyên ngắn nhất
k: số bản sao nguyên tối đa
~~~

Với "ababa":

~~~text
p = 2
d = 5
k = 1
~~~

Với "ababab":

~~~text
p = 2
d = 2
k = 3
~~~

Nếu đề chỉ hỏi có phải ít nhất hai bản sao hay không, dùng k >= 2. Nếu đề hỏi mọi period kể cả phần cuối thiếu, điều kiện chia hết không được áp lên danh sách ấy.

## 7. Z-function: so mọi hậu tố với tiền tố

### 7.1. Định nghĩa và kiểm tra chu kỳ

z[i] là số ký tự khớp liên tiếp từ vị trí i với đầu chuỗi:

~~~text
s[0..z[i]) = s[i..i+z[i])
~~~

Bài này quy ước z[0] = 0.

Ví dụ:

~~~text
s = "abcabcab"
z = [0, 0, 0, 5, 0, 0, 2, 0]
~~~

Với 1 <= p < n:

~~~text
p là chu kỳ <=> z[p] >= n - p
~~~

Vì z[p] không thể vượt độ dài hậu tố n − p, điều kiện này cũng có thể viết z[p] == n − p. Trường hợp p = n xử lý riêng vì không có z[n].

Do đó, sau một lần tính z trong O(n), quét p = 1..n để liệt kê mọi chu kỳ trong O(n). Định nghĩa Z và việc dùng nó cho nén chuỗi được mô tả trong [CP-Algorithms — Z-function](https://cp-algorithms.com/string/z-function.html).

### 7.2. Tính z trong O(n)

Giữ một đoạn [l, r) khớp với tiền tố và có biên phải xa nhất.

Nếu i nằm trong đoạn ấy, phần s[i..r) tương ứng với phần tiền tố bắt đầu tại i − l. Có thể khởi tạo:

~~~text
z[i] = min(r - i, z[i - l])
~~~

Sau đó thử mở rộng thật. Nếu i + z[i] vượt r, cập nhật cửa sổ.

~~~cpp
#include <algorithm>
#include <string>
#include <vector>
using namespace std;

vector<int> zFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> z(n, 0);

    int l = 0;
    int r = 0;

    for (int i = 1; i < n; ++i) {
        if (i < r) {
            z[i] = min(r - i, z[i - l]);
        }

        while (i + z[i] < n &&
               s[z[i]] == s[i + z[i]]) {
            ++z[i];
        }

        if (i + z[i] > r) {
            l = i;
            r = i + z[i];
        }
    }

    return z;
}

vector<int> allPeriodsFromZ(const vector<int>& z) {
    int n = static_cast<int>(z.size());
    vector<int> result;

    for (int p = 1; p <= n; ++p) {
        if (p == n || z[p] >= n - p) {
            result.push_back(p);
        }
    }
    return result;
}
~~~

Trong điều kiện cuối, toán tử || dừng ngay khi p == n, nên không đọc z[n].

Biên r không giảm. Các lần mở rộng thành công sau phần đã tái sử dụng đẩy r sang phải; mỗi i có tối đa một cặp ký tự thất bại. Tổng thời gian tuyến tính.

### 7.3. Prefix-function hay Z?

Hai cách cho cùng tập chu kỳ:

~~~text
Prefix-function:
    lấy các border b, đổi thành p = n - b

Z-function:
    kiểm tra trực tiếp hai đoạn lệch p qua z[p]
~~~

Nếu đã cần pi để tìm khối lặp ngắn nhất hoặc xử lý border của mọi tiền tố, dùng lại pi. Nếu đã cần so các vị trí với tiền tố, dùng lại z.

Không cần tính cả hai trong lời giải cuối chỉ để tìm cùng một danh sách. Trong quá trình học, so kết quả hai cách trên ca nhỏ có thể giúp phát hiện lỗi, nhưng chúng không làm tăng sức mạnh của thuật toán khi cùng được giữ không cần thiết.

## 8. Cài đặt C++17 cho chu kỳ và chuỗi lặp

### 8.1. Đề mẫu

Input là một chuỗi không rỗng gồm a–z, độ dài không quá 2 000 000.

Xuất ba dòng:

1. Chu kỳ ngắn nhất p, độ dài khối nguyên ngắn nhất d, số bản sao k.
2. Nội dung khối nguyên ngắn nhất.
3. Mọi độ dài chu kỳ theo thứ tự tăng dần, kể cả n.

Định dạng này dùng để học cả ba yêu cầu. Khi nộp một đề cụ thể, chỉ xuất những gì đề yêu cầu.

### 8.2. Mã nguồn đầy đủ

~~~cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

vector<int> prefixFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> pi(n, 0);

    for (int i = 1; i < n; ++i) {
        int j = pi[i - 1];

        while (j > 0 && s[i] != s[j]) {
            j = pi[j - 1];
        }

        if (s[i] == s[j]) {
            ++j;
        }

        pi[i] = j;
    }

    return pi;
}

struct RepetitionInfo {
    int shortestPeriod = 0;
    int blockLength = 0;
    int copies = 0;
    vector<int> periods;
};

// Chuoi rong tra cac gia tri 0 va danh sach rong.
// Gioi han bai mau bao dam s.size() vua int.
RepetitionInfo analyzeRepetition(const string& s) {
    int n = static_cast<int>(s.size());
    RepetitionInfo result;

    if (n == 0) {
        return result;
    }

    vector<int> pi = prefixFunction(s);

    int p = n - pi[n - 1];
    int d = (n % p == 0 ? p : n);

    result.shortestPeriod = p;
    result.blockLength = d;
    result.copies = n / d;

    int border = pi[n - 1];
    while (border > 0) {
        result.periods.push_back(n - border);
        border = pi[border - 1];
    }
    result.periods.push_back(n);

    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    if (!(cin >> s)) {
        return 0;
    }

    RepetitionInfo info = analyzeRepetition(s);

    cout << info.shortestPeriod << ' '
         << info.blockLength << ' '
         << info.copies << '\n';

    cout << s.substr(0, info.blockLength) << '\n';

    for (int i = 0; i < static_cast<int>(info.periods.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << info.periods[i];
    }
    cout << '\n';
}
~~~

Ví dụ:

~~~text
Input
ababa

Output
2 5 1
ababa
2 4 5
~~~

Ví dụ lặp nguyên khối:

~~~text
Input
ababab

Output
2 2 3
ab
2 4 6
~~~

### 8.3. Tính đúng của chương trình

- Prefix-function cho border dài nhất của mọi tiền tố.
- Border dài nhất toàn chuỗi tương ứng chu kỳ ngắn nhất p.
- Điều kiện n % p quyết định độ dài khối nguyên d theo lập luận ở phần 6.
- k = n/d là số bản sao của khối ấy.
- Chuỗi liên kết border liệt kê mọi border proper, từ đó sinh mọi chu kỳ nhỏ hơn n.
- Thêm n để bao gồm chu kỳ luôn hợp lệ.

Độ phức tạp:

~~~text
Tính pi: O(n)
Đi theo các border: O(n) xấu nhất
Lấy khối và xuất: O(n) theo số ký tự/giá trị xuất
Bộ nhớ phụ: O(n)
~~~

Ở chuỗi toàn a, danh sách chu kỳ có n phần tử. Không thể kỳ vọng việc xuất danh sách ấy là O(1).

Nếu chỉ cần trả lời có lặp không tầm thường, không cần tạo vector periods hoặc chuỗi con. Tính pi rồi kiểm tra:

~~~text
p < n và n % p == 0
~~~

## 9. Prefix hash để so các đoạn tùy ý

Tìm chu kỳ của toàn chuỗi không cần hash. Tuy nhiên, khi nhiều truy vấn hỏi hai đoạn bắt đầu ở hai vị trí bất kỳ, prefix hash là một công cụ phổ biến cần hiểu đúng.

### 9.1. Công thức không phụ thuộc vị trí

Chọn mô-đun m và cơ số B, mã hóa ký tự thành số v[i]. Dùng dạng Horner:

~~~text
H[0] = 0
H[i + 1] = (H[i] × B + v[i]) mod m
P[0] = 1
P[i + 1] = P[i] × B mod m
~~~

Hash đoạn [l, r):

~~~text
hash(l, r) = (H[r] - H[l] × P[r - l]) mod m
~~~

Phải chuẩn hóa phần dư về [0, m). Cách này đã đưa đoạn về cùng thang lũy thừa theo độ dài, nên hai đoạn bằng nhau ở hai vị trí khác nhau có cùng hash. Không cần nghịch đảo mô-đun.

Luôn so cả độ dài. Hash không tự mang đầy đủ thông tin về độ dài đoạn.

### 9.2. Hash bằng nhau chưa chứng minh nội dung bằng nhau

Chiều chắc chắn là:

~~~text
nội dung bằng nhau => hash bằng nhau
hash khác nhau    => nội dung khác nhau
~~~

Chiều ngược có thể sai do va chạm. Dùng hai cặp mô-đun/cơ số giảm khả năng va chạm với nhiều mô hình dữ liệu và cách chọn tham số, nhưng không biến phép so thành một chứng minh xác định.

Đặc biệt, với tham số cố định không có nguồn ngẫu nhiên, không nên tự gán một xác suất sai cho một input cố định. Nếu ngẫu nhiên hóa tham số, xác suất phải được phân tích theo mô hình chọn ngẫu nhiên và tổng số phép so, không chỉ một phép so riêng.

Tài liệu [CP-Algorithms — String Hashing](https://cp-algorithms.com/string/string-hashing.html) phân biệt rõ nội dung bằng nhau với fingerprint bằng nhau. Bài viết [Where to Use and How not to Use Polynomial String Hashing](https://ioinformatics.org/files/volume7.pdf) thảo luận việc đổi giữa chấp nhận va chạm và so lại ký tự để giữ tính đúng.

### 9.3. Mẫu hai fingerprint trong C++17

Lớp dưới chỉ trả lời **cùng fingerprint**, không hứa rằng mọi cặp được trả true đều bằng nội dung. Các chỉ số là đoạn nửa mở hợp lệ trong cùng chuỗi.

~~~cpp
#include <cassert>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>
using namespace std;

class DoubleFingerprint {
private:
    static constexpr uint32_t MOD1 = 1000000007u;
    static constexpr uint32_t MOD2 = 1000000009u;
    static constexpr uint32_t BASE1 = 911382323u;
    static constexpr uint32_t BASE2 = 972663749u;

    int n;
    vector<uint32_t> h1, h2, power1, power2;

    static uint32_t part(
        const vector<uint32_t>& h,
        const vector<uint32_t>& power,
        int l,
        int r,
        uint32_t mod
    ) {
        uint64_t removed =
            uint64_t(h[l]) * power[r - l] % mod;

        return static_cast<uint32_t>(
            (uint64_t(h[r]) + mod - removed) % mod
        );
    }

public:
    // Tien dieu kien cua mau: s.size() <= 2 000 000.
    explicit DoubleFingerprint(const string& s)
        : n(static_cast<int>(s.size())),
          h1(n + 1, 0),
          h2(n + 1, 0),
          power1(n + 1, 1),
          power2(n + 1, 1) {
        for (int i = 0; i < n; ++i) {
            uint32_t value =
                static_cast<unsigned char>(s[i]) + 1u;

            h1[i + 1] = static_cast<uint32_t>(
                (uint64_t(h1[i]) * BASE1 + value) % MOD1
            );
            h2[i + 1] = static_cast<uint32_t>(
                (uint64_t(h2[i]) * BASE2 + value) % MOD2
            );

            power1[i + 1] = static_cast<uint32_t>(
                uint64_t(power1[i]) * BASE1 % MOD1
            );
            power2[i + 1] = static_cast<uint32_t>(
                uint64_t(power2[i]) * BASE2 % MOD2
            );
        }
    }

    pair<uint32_t, uint32_t> get(int l, int r) const {
        assert(0 <= l && l <= r && r <= n);
        return {
            part(h1, power1, l, r, MOD1),
            part(h2, power2, l, r, MOD2)
        };
    }

    bool sameFingerprint(
        int l1,
        int r1,
        int l2,
        int r2
    ) const {
        assert(0 <= l1 && l1 <= r1 && r1 <= n);
        assert(0 <= l2 && l2 <= r2 && r2 <= n);

        if (r1 - l1 != r2 - l2) {
            return false;
        }
        return get(l1, r1) == get(l2, r2);
    }
};
~~~

Các phép nhân được nâng sang uint64_t trước khi tính. Với các hằng số đã dùng, tích nhỏ hơn 2^64; không nhân ở uint32_t rồi mới chuyển kiểu.

Ánh xạ qua unsigned char tránh việc một byte có giá trị lớn bị biến thành số âm trên môi trường char có dấu. Lớp làm việc theo byte; nếu đề có đơn vị ký tự khác, cần biểu diễn đầu vào tương ứng.

Bốn mảng uint32_t cần khoảng 16(n + 1) byte dữ liệu phần tử, chưa tính chuỗi và container. Không giữ cả hash, pi, z và cấu trúc suffix nếu bài chỉ cần một trong chúng.

### 9.4. Muốn chắc chắn đúng thì phải đổi chi phí hoặc công cụ

Có thể dùng fingerprint làm bộ lọc:

~~~text
nếu độ dài khác hoặc fingerprint khác:
    kết luận khác

nếu fingerprint bằng:
    so lại từng ký tự để kết luận
~~~

Cách này đúng xác định, nhưng thời gian xấu nhất mỗi lần có thể vẫn O(L), ngay cả khi hai đoạn thật sự bằng nhau. Trên chuỗi lặp dài với nhiều truy vấn bằng nhau, không được giữ lời hứa mọi truy vấn O(1).

Nếu cần nhiều phép so chính xác với chặn tốt hơn, có thể dùng suffix array cùng LCP và một cấu trúc RMQ. Ví dụ một phương án phổ biến dùng xây suffix array theo nhân đôi, LCP, rồi sparse table cho RMQ có chi phí tiền xử lý O(n log n), bộ nhớ O(n log n) và truy vấn LCP O(1). Các lựa chọn RMQ khác cho cân bằng thời gian/bộ nhớ khác.

Khi biết LCP của hai hậu tố bắt đầu tại l1, l2, hai đoạn cùng độ dài L bằng nhau khi và chỉ khi LCP >= L. Nếu l1 = l2, LCP chính là độ dài hậu tố còn lại, không cần hỏi RMQ trên khoảng rỗng.


## 10. So thứ tự từ điển qua LCP

Giả sử đã có một phép so **chính xác** hai đoạn cùng độ dài. Đặt:

~~~text
A = s[l1..r1), độ dài lenA
B = s[l2..r2), độ dài lenB
limit = min(lenA, lenB)
~~~

Mệnh đề:

~~~text
s[l1..l1+t) = s[l2..l2+t)
~~~

đúng với mọi t không vượt LCP và sai với mọi t lớn hơn LCP. Vì vậy có thể tìm kiếm nhị phân độ dài phần chung trong [0, limit]:

~~~text
lo = 0
hi = limit

trong khi lo < hi:
    mid = lo + (hi - lo + 1) / 2
    nếu hai tiền tố dài mid bằng nhau:
        lo = mid
    ngược lại:
        hi = mid - 1

common = lo
~~~

Sau đó:

- Nếu common = limit, so lenA và lenB.
- Nếu common < limit, so s[l1 + common] với s[l2 + common].

Nếu phép so bằng nhau O(1), bước tìm LCP này tốn O(log(limit + 1)). Nếu cấu trúc đã trả trực tiếp LCP của hai hậu tố, lấy min(LCP, limit) rồi so tiếp, không cần nhị phân.

Nếu dùng fingerprint thay cho phép so chính xác, kết quả này kế thừa nguy cơ va chạm. Một va chạm ở độ dài không thật sự khớp còn có thể phá tính đơn điệu mà tìm kiếm nhị phân dựa vào. Không gọi kết quả đó là phép so từ điển xác định chỉ vì đã dùng hai mô-đun.

Các ví dụ phải xử lý đúng:

~~~text
A = "",    B = "a"    => A < B
A = "abc", B = "abc"  => A = B
A = "abc", B = "abcd" => A < B
A = "abz", B = "aby"  => A > B
~~~

Định nghĩa thứ tự ký tự phải theo alphabet của đề; bản mẫu a–z dùng thứ tự thông thường của các chữ cái.

## 11. Kiểm tra chu kỳ cho một đoạn con

Với đoạn không rỗng s[l..r), đặt L = r − l. Một số p thỏa 1 <= p <= L là chu kỳ của **đoạn đó** khi:

~~~text
s[l..r-p) = s[l+p..r)
~~~

Điều kiện lặp nguyên khối thêm:

~~~text
L % p == 0
~~~

Ví dụ s = "xababq", xét [1, 5) = "abab", p = 2:

~~~text
s[1..3) = "ab"
s[3..5) = "ab"
~~~

Đoạn có chu kỳ 2 và gồm hai bản sao nguyên của "ab".

Với một công cụ so đoạn đúng O(1), kiểm tra một ứng viên p cũng O(1). Nếu dùng DoubleFingerprint:

~~~text
sameFingerprint(l, r - p, l + p, r)
~~~

chỉ là phép kiểm tra fingerprint tương ứng; cần giữ đúng giới hạn tính đúng đã giải thích.

### 11.1. Không lấy prefix-function toàn chuỗi cho một đoạn bất kỳ

pi[i] mô tả tiền tố bắt đầu ở **0**, không phải mọi đoạn kết thúc tại i.

Ví dụ:

~~~text
s = "xabab"
đoạn [1, 5) = "abab"
~~~

Mảng pi của toàn s có các giá trị 0 vì không có hậu tố bắt đầu bằng x tương ứng. Nhưng đoạn "abab" có chu kỳ ngắn nhất 2. Dùng L − pi[r − 1] sẽ cho 4 và sai.

Nếu đoạn cần hỏi chính là tiền tố s[0..L), công thức:

~~~text
p = L - pi[L - 1]
~~~

là hợp lệ. Với đoạn có l > 0, không được sử dụng nguyên công thức ấy.

Tương tự, z[p] của toàn chuỗi so với tiền tố bắt đầu ở 0; nó không tự chuyển thành so hai đoạn ở l và l + p.

### 11.2. Kiểm tra một p nhanh chưa đủ tìm p nhỏ nhất nhanh

Dù có oracle so đoạn O(1), quét mọi p cho một đoạn dài L vẫn O(L). Nếu q truy vấn mỗi truy vấn yêu cầu chu kỳ nhỏ nhất, tổng công có thể là O(ΣL), chưa phải O(q).

Tính lại prefix-function trên từng đoạn cũng mất thời gian theo tổng độ dài, và còn có thể sao chép đoạn nếu cài bằng substr.

Vì vậy, hãy phân biệt yêu cầu:

- Cho sẵn một ứng viên p và hỏi có hợp lệ không.
- Tìm mọi chu kỳ của một chuỗi cố định.
- Tìm chu kỳ nhỏ nhất cho nhiều đoạn tùy ý.
- Tìm khối lặp nguyên ngắn nhất cho nhiều đoạn.

Hai yêu cầu cuối có thể cần kỹ thuật và tiền xử lý khác. Bài học không biến chúng thành truy vấn O(1) chỉ bằng một mảng pi hoặc một lớp hash.

## 12. Một số ứng dụng thường gặp

### 12.1. Phát hiện lặp ở từng tiền tố

Sau khi tính pi, với mỗi độ dài L từ 1 đến n:

~~~text
pL = L - pi[L - 1]
~~~

Nếu L % pL == 0 thì tiền tố ấy gồm L/pL bản sao của một khối ngắn nhất. Chỉ báo lặp không tầm thường khi L/pL >= 2.

Ví dụ s = "abababx":

~~~text
tiền tố dài 4: "abab"   -> 2 bản sao "ab"
tiền tố dài 6: "ababab" -> 3 bản sao "ab"
~~~

Tiền tố cuối có thêm x phá cấu trúc lặp. Không suy rằng một khi đã có tiền tố lặp thì mọi tiền tố dài hơn vẫn lặp nguyên khối.

Tổng thời gian sau khi có pi là O(n), không cần chạy lại thuật toán cho mỗi tiền tố.

### 12.2. Nhận diện lặp qua phép xoay

Nếu s = t^k với k >= 2, xoay s đi |t| vị trí vẫn cho s. Vì vậy, có thể tìm một lần xuất hiện của s trong s + s bắt đầu tại vị trí:

~~~text
1 <= shift < n
~~~

Nếu có, s là một phép lặp không tầm thường. Chiều ngược có thể hiểu qua các nhóm vị trí theo gcd(n, shift): một phép xoay không đổi nội dung buộc s lặp theo một độ dài nhỏ hơn n.

Phải loại vị trí 0 và n vì chúng luôn xuất hiện. Với n = 1, không có shift bên trong để xét.

Cách này nói về **lặp nguyên khối**, không chỉ chu kỳ có phần cuối thiếu. "ababa" có chu kỳ 2 nhưng không bất biến qua phép xoay 2 vị trí.

Nếu muốn bảo đảm tuyến tính, tìm mẫu bằng KMP hoặc Z trên dãy ghép phù hợp. Không mặc định mọi hàm find của thư viện đều có chặn O(n) trên mọi dữ liệu. Phương án pi[n − 1] thường gọn hơn khi chỉ cần nhận diện lặp.

### 12.3. Kiểm tra một độ dài khối nguyên ứng viên

Nếu đề đã cung cấp d và hỏi s có phải các bản sao nguyên của tiền tố dài d hay không:

1. Kiểm tra 1 <= d <= n.
2. Kiểm tra n % d == 0.
3. Kiểm tra d là chu kỳ.

Không cần tìm d nhỏ nhất nếu đề không yêu cầu. Nếu có z, bước cuối O(1) cho d < n; với d = n thì tự đúng. Nếu chỉ có một lần hỏi, so trực tiếp O(n) là đủ và tránh tiền xử lý thừa.

Một chuỗi có thể dùng nhiều độ dài khối nguyên khác nhau. Ví dụ "aaaaaa" có thể là sáu bản sao "a", ba bản sao "aa", hai bản sao "aaa" hoặc một bản sao toàn chuỗi. Khi hỏi **số bản sao lớn nhất**, phải lấy khối ngắn nhất.

### 12.4. Dữ liệu tĩnh và cập nhật

pi, z và prefix hash trong các đoạn mã đều được xây cho một nội dung cố định. Sau khi sửa một ký tự, các mảng cũ không còn đáng tin cho mọi truy vấn.

Nếu bài có cập nhật, có thể cần cây đoạn với cách kết hợp hash hoặc một cấu trúc khác. Khi ghép hash hai đoạn A, B, công thức theo dạng Horner là:

~~~text
H(A + B) = H(A) × B_base^(|B|) + H(B) mod m
~~~

Độ dài đoạn là một phần của thông tin phải giữ. Dù cấu trúc cập nhật đúng hash, giới hạn va chạm vẫn tồn tại; không mất đi chỉ vì đặt hash trong cây đoạn.

## 13. Phân tích thời gian và bộ nhớ theo bài thi

### 13.1. So sánh số lượng công việc

Giả sử n = q = 200 000 và mỗi truy vấn có thể hỏi một đoạn dài gần n:

~~~text
so trực tiếp mọi truy vấn:
    chặn thô qn = 4 × 10^10 cặp ký tự
~~~

Nếu chỉ cần mọi chu kỳ của toàn chuỗi:

~~~text
pi hoặc z:
    O(n) tiền xử lý và O(n) xuất danh sách xấu nhất
~~~

Không cần xây cấu trúc cho mọi đoạn tùy ý chỉ vì lời giải có nhắc đến “so sánh đoạn”.

Nếu truy vấn thật sự tùy ý:

- Prefix hash cho fingerprint O(1) sau O(n) tiền xử lý.
- Fingerprint có kiểm tra ký tự giữ tính đúng nhưng có thể mất O(L) mỗi truy vấn.
- Một cấu trúc suffix/LCP/RMQ cho phép chọn chặn xác định phù hợp, với chi phí tiền xử lý và bộ nhớ cao hơn bản pi đơn giản.

Chọn theo yêu cầu độ chính xác và giới hạn, không so giá trị Big-O mà bỏ qua loại kết luận được bảo đảm.

### 13.2. Bộ nhớ phần tử chính

Với int và uint32_t đều 4 byte theo môi trường đang xét:

~~~text
một mảng pi hoặc z dài n:      khoảng 4n byte
danh sách mọi chu kỳ:          tối đa khoảng 4n byte
bốn mảng của DoubleFingerprint: khoảng 16(n + 1) byte
nội dung chuỗi:                khoảng n byte
~~~

Cộng thêm capacity, đối tượng container, bộ nhớ tạm và output nếu giữ toàn bộ trước khi in. Các con số trên là phần tử dữ liệu, không phải RSS đã đo.

Nếu dùng n = 2 000 000, riêng bốn mảng fingerprint đã khoảng 32 triệu byte. Một bài chỉ hỏi chu kỳ có thể tiết kiệm đáng kể bằng việc chỉ dùng pi hoặc z.

Không tạo một vector con hoặc string mới cho mỗi truy vấn nếu chỉ cần đọc một đoạn của s. Lưu cặp chỉ số giúp tránh sao chép và làm rõ tổng độ dài thao tác.

### 13.3. Kiểu số và miền chỉ số

Các cài đặt mẫu giới hạn n <= 2 000 000 để chỉ số int có dấu thuận tiện. Khi đổi miền input, cần kiểm tra:

~~~text
n + 1
l + length
i + z[i]
2n khi tạo s + s
số ký tự của dữ liệu ghép
tích hash × cơ số trước khi lấy mod
~~~

Các tiền điều kiện chỉ số phải được thỏa trước khi truy cập. assert giúp phát hiện sai lúc phát triển nhưng có thể bị loại khi biên dịch với NDEBUG; nó không thay thế bảo đảm từ input và logic lời giải.

Nếu đề dùng Unicode hoặc bảng ký tự có quy tắc so thứ tự riêng, phải xác định đơn vị phần tử và thứ tự theo đề. Với a–z, các mã mẫu làm việc trên byte là phù hợp.

## 14. Thiết kế ca kiểm thử

Các giá trị sau là kết quả kỳ vọng để người học tự chạy đối chiếu. Bài học không báo cáo đã thực thi mã nguồn hay benchmark.

### 14.1. Ca cho chu kỳ và khối nguyên

| Chuỗi | Mọi chu kỳ | Chu kỳ nhỏ nhất p | Khối nguyên nhỏ nhất d | Số bản sao k |
|---|---|---:|---:|---:|
| "a" | 1 | 1 | 1 | 1 |
| "aa" | 1, 2 | 1 | 1 | 2 |
| "ab" | 2 | 2 | 2 | 1 |
| "aaaaaa" | 1, 2, 3, 4, 5, 6 | 1 | 1 | 6 |
| "ababab" | 2, 4, 6 | 2 | 2 | 3 |
| "ababa" | 2, 4, 5 | 2 | 5 | 1 |
| "abcabca" | 3, 6, 7 | 3 | 7 | 1 |
| "abcabcab" | 3, 6, 8 | 3 | 8 | 1 |
| "abaaba" | 3, 5, 6 | 3 | 3 | 2 |
| "abcdef" | 6 | 6 | 6 | 1 |

"abaaba" cho thấy ngay cả một chuỗi lặp nguyên khối vẫn có thể có thêm chu kỳ không phải bội của chu kỳ nhỏ nhất: 5 là chu kỳ vì hai đoạn cần so chỉ dài 1 và cùng là a.

Chuỗi rỗng không thuộc input bài mẫu. Hàm phân tích quy ước trả các số 0 và danh sách rỗng; phải xử lý nhánh ấy trước khi truy cập phần tử cuối hoặc chia lấy dư.

### 14.2. Ca cho phép so đoạn

Với s = "abcabcab":

| Hai đoạn | Kết quả | Điều kiểm tra |
|---|---|---|
| [0, 3) và [3, 6) | Bằng | Hai vị trí khác nhau, cùng nội dung |
| [0, 2) và [6, 8) | Bằng | Hậu tố ngắn trùng tiền tố |
| [0, 3) và [6, 8) | Khác | Phải so độ dài |
| [0, 4) và [3, 7) | Bằng | Các đoạn có thể chồng nhau |
| [1, 4) và [4, 7) | Bằng | Không chỉ so đoạn bắt đầu ở 0 |
| [2, 2) và [7, 7) | Bằng | Hai đoạn rỗng |
| [0, 1) và [1, 2) | Khác | Một ký tự khác nhau |

Đối với hash, kiểm tra thêm rằng get(l, r) được chuẩn hóa theo cùng độ dài ở các vị trí. Nếu hai đoạn bằng nhau thật sự mà fingerprint khác, đó là lỗi công thức hoặc tham số, không phải va chạm: va chạm chỉ làm các nội dung khác nhau cùng hash.

Một ví dụ va chạm nhỏ để hiểu bản chất: mã a = 1, b = 2, c = 3, dùng Horner với B = 3 và m = 7:

~~~text
hash("aa") = 1 × 3 + 1 = 4 mod 7
hash("cb") = 3 × 3 + 2 = 11 mod 7 = 4
~~~

Hai chuỗi cùng độ dài nhưng khác nhau. Tăng mô-đun và dùng nhiều hash làm cách tấn công đơn giản này khó hơn, chứ không làm tập fingerprint hữu hạn trở thành ánh xạ một-một cho mọi chuỗi.

### 14.3. Các họ ca lớn

- Chuỗi toàn cùng ký tự: nhiều border và nhiều chu kỳ, kiểm tra O(n) và lượng output.
- Chuỗi lặp một khối ngắn rất nhiều lần: kiểm tra số bản sao lớn.
- Chuỗi lặp nhưng bỏ vài ký tự cuối: kiểm tra điều kiện chia hết.
- Chuỗi gần lặp rồi thay ký tự cuối: kiểm tra fallback của pi và biên khớp của z.
- Nhiều đoạn bằng nhau dài: kiểm tra chi phí khi dùng hash rồi so lại.
- Các đoạn chỉ khác ở ký tự cuối: làm so trực tiếp tốn gần hết độ dài.
- Nhiều test ngắn xen test lớn: kiểm tra reset mảng và chỉ số theo độ dài từng test.

Không chỉ thử chuỗi ngẫu nhiên, vì chuỗi ngẫu nhiên thường ít border và dừng so rất sớm.

## 15. Bộ đối chiếu độc lập cho n nhỏ

Để tạo đáp án chuẩn cho chu kỳ, có thể thử mọi p bằng định nghĩa:

~~~text
periods = []

với p từ 1 đến n:
    valid = true

    với i từ p đến n-1:
        nếu s[i] != s[i-p]:
            valid = false
            dừng

    nếu valid:
        thêm p vào periods
~~~

Đây là O(n²), phù hợp chuỗi ngắn. Từ danh sách:

~~~text
p_min = phần tử đầu
d_min = p đầu tiên trong danh sách thỏa n % p == 0
copies = n / d_min
~~~

So kết quả với:

1. Công thức n − pi[n − 1].
2. Danh sách từ border chain.
3. Danh sách từ z[p] >= n − p.
4. Điều kiện chia hết để chọn khối nguyên.
5. Việc dựng lại từng ký tự bằng s[i % d_min].

Oracle này dùng quan hệ từng cặp theo định nghĩa, không dùng liên kết fallback hay cửa sổ Z. Có thể liệt kê mọi chuỗi rất ngắn trên {a, b}, rồi thêm các ca ngẫu nhiên nhỏ và ca có cấu trúc.

Với so đoạn, dùng equalDirect làm chuẩn trên mọi cặp chỉ số nhỏ. Không kỳ vọng việc thử hữu hạn có thể chứng minh không có va chạm hash trên mọi input.

Các tính chất kiểm tra quan hệ:

- Đổi tên ký tự bằng ánh xạ một-một giữ nguyên mọi chu kỳ và mọi độ dài border.
- Đảo toàn chuỗi giữ nguyên tập độ dài chu kỳ.
- n luôn nằm trong danh sách chu kỳ của chuỗi không rỗng.
- Mỗi p trong danh sách tương ứng border n − p.
- Nếu p là chu kỳ, các bội dương của p không vượt n cũng là chu kỳ; chiều đảo hoặc khẳng định mọi chu kỳ đều là bội của p thì không đúng nói chung.
- Khối nguyên tìm được phải có độ dài chia n và dựng lại đúng s.
- Nếu copies >= 2, blockLength < n.
- Nếu thêm một ký tự, danh sách chu kỳ cũ không nhất thiết được giữ; phải tính theo chuỗi mới.

Khi một ca thất bại, nên in chuỗi ngắn, pi, z, hai danh sách và ứng viên khối. Các thông tin ấy giúp phân biệt lỗi định nghĩa với lỗi chỉ số.

## 16. Các lỗi tư duy và cài đặt thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mọi period phải chia n | Bỏ sót 2 của "ababa" | Chỉ thêm điều kiện chia hết cho lặp nguyên khối |
| p = n − pi[n − 1] luôn là khối nguyên | Nén sai chuỗi có phần cuối thiếu | Kiểm tra n % p |
| Mọi chu kỳ là bội của chu kỳ nhỏ nhất | Danh sách sai ở "abaaba" | Duyệt border chain hoặc quét z |
| Nhị phân trực tiếp độ dịch p | Predicate không đơn điệu | Dùng pi, z hoặc cấu trúc thích hợp |
| Hash bằng nhau nghĩa là chắc chắn bằng nội dung | Có thể Wrong Answer do va chạm | Nêu đúng giới hạn hoặc kiểm chứng/công cụ xác định |
| So số hash để quyết định từ điển | Không bảo toàn thứ tự ký tự | Tìm LCP rồi so ký tự hoặc độ dài |
| Quên kiểm tra độ dài | Có thể so nhầm các đoạn khác kích thước | So length trước fingerprint |
| Trộn đoạn đóng và nửa mở | Lệch độ dài, số mũ, chỉ số cuối | Dùng một quy ước xuyên suốt |
| Dùng pi toàn chuỗi cho đoạn có l > 0 | Chu kỳ đoạn bị sai | Xác nhận phạm vi tiền tố của pi |
| Đọc z[n] khi p = n | Truy cập ngoài mảng | Xử lý chu kỳ n riêng hoặc short-circuit |
| Lùi j bằng pi[j] thay vì pi[j − 1] | Có thể không lùi hoặc sai border | j là độ dài, vị trí cuối là j − 1 |
| Nhân hash ở kiểu 32 bit | Tràn trước khi lấy mod | Nâng kiểu toán hạng trước phép nhân |
| Giữ mảng tĩnh sau cập nhật | Kết quả truy vấn không còn đúng | Dùng cấu trúc cập nhật hoặc xây lại |
| Dùng substr cho từng truy vấn lớn | Chi phí sao chép bị bỏ sót | So qua chỉ số hoặc view phù hợp |
| Dựa vào một vài ca hash không va chạm | Hiểu sai mức bảo đảm | Phân biệt kiểm thử với chứng minh xác suất/đúng |

Khi hệ thống chấm trả Wrong Answer cho bài chu kỳ, trước hết xác nhận định nghĩa có cho phần lặp cuối thiếu hay không. Một lời giải chỉ lọc các ước của n có thể đúng hoàn toàn cho lặp nguyên khối nhưng sai đề tìm mọi chu kỳ.

## 17. Bài tập thực hành

### 17.1. Đề bài

**Bài 1 — Phân biệt ba đại lượng.** Với mỗi chuỗi "ababab", "ababa", "abcabca", "aaaa", hãy tìm chu kỳ nhỏ nhất, độ dài khối nguyên nhỏ nhất và số bản sao. Liệt kê mọi chu kỳ.

**Bài 2 — Border sang chu kỳ.** Cho s = "abacaba". Tự tính pi, viết chuỗi liên kết border của toàn chuỗi rồi suy danh sách chu kỳ. Chuỗi có lặp nguyên khối không tầm thường không?

**Bài 3 — So các đoạn lệch nhau.** Cho s = "abcabcab". Với p = 3, 4, 6, 8, viết hai đoạn cần so để kiểm tra chu kỳ. Nếu có z = [0, 0, 0, 5, 0, 0, 2, 0], giải thích cách trả lời mà không so lại ký tự.

**Bài 4 — Lỗi chỉ số toàn cục.** Cho s = "xabab", truy vấn đoạn [1, 5). Giải thích vì sao L − pi[r − 1] không cho chu kỳ nhỏ nhất của đoạn. Viết phép so kiểm tra ứng viên p = 2 đúng.

**Bài 5 — Hash và so từ điển.** Dùng mã a = 1, b = 2, c = 3, B = 3, m = 7. Tính hash("aa"), hash("cb"). Từ kết quả có thể kết luận hai đoạn bằng nhau không? Nếu một hash có giá trị nhỏ hơn hash khác, có thể suy thứ tự từ điển không?

**Bài 6 — Tiền tố lặp.** Với s = "abababx", tìm mọi độ dài L có tiền tố gồm ít nhất hai bản sao của một khối. Ghi số bản sao tối đa cho mỗi L.

**Bài 7 — Chọn công cụ.** Một chuỗi có độ dài một triệu; chỉ yêu cầu in mọi period, cho phép phần cuối thiếu. Bạn có cần lớp DoubleFingerprint hoặc suffix array không? Viết điều kiện O(1) để kiểm tra một p sau khi có Z.

**Bài 8 — Bài chấm tự động.** Giải [CSES — Finding Periods](https://cses.fi/problemset/task/1733). Đề cho phép lần lặp cuối bị thiếu và yêu cầu in mọi độ dài tăng dần. Điều chỉnh chương trình mẫu để chỉ xuất dòng danh sách, rồi tự đối chiếu với các ca không chia hết.

### 17.2. Phần tự đối chiếu

**Bài 1.**

~~~text
"ababab":
    chu kỳ 2, 4, 6
    p = 2, d = 2, k = 3

"ababa":
    chu kỳ 2, 4, 5
    p = 2, d = 5, k = 1

"abcabca":
    chu kỳ 3, 6, 7
    p = 3, d = 7, k = 1

"aaaa":
    chu kỳ 1, 2, 3, 4
    p = 1, d = 1, k = 4
~~~

**Bài 2.**

~~~text
pi = [0, 0, 1, 0, 1, 2, 3]
border chain: 3 -> 1 -> 0
chu kỳ: 4, 6, 7
~~~

Chu kỳ ngắn nhất 4 không chia 7, nên khối nguyên nhỏ nhất dài 7 và chỉ có một bản sao.

**Bài 3.**

~~~text
p = 3: [0, 5) với [3, 8), z[3] = 5 => true
p = 4: [0, 4) với [4, 8), z[4] = 0 => false
p = 6: [0, 2) với [6, 8), z[6] = 2 => true
p = 8: [0, 0) với [8, 8), hai đoạn rỗng => true
~~~

p = 8 xử lý riêng, không đọc z[8]. Chu kỳ 3 và 6 không chia hết 8 nhưng vẫn hợp lệ theo đề.

**Bài 4.**

pi toàn "xabab" là [0, 0, 0, 0, 0], không mô tả border của "abab". Đoạn cần hỏi có L = 4 và p = 2. So:

~~~text
s[1..3) với s[3..5)
~~~

Hai đoạn đều là "ab". L % 2 = 0, nên đây còn là hai bản sao nguyên.

**Bài 5.**

Cả hai hash bằng 4 theo mô-đun 7 nhưng hai nội dung khác nhau. Đây là va chạm. Giá trị số của hash cũng không bảo toàn thứ tự từ điển; muốn so thứ tự, phải dựa vào ký tự hoặc LCP đúng.

**Bài 6.**

Chỉ có:

~~~text
L = 4: 2 bản sao "ab"
L = 6: 3 bản sao "ab"
~~~

Tiền tố dài 2 chỉ có một bản sao của khối ngắn nhất. Các độ dài lẻ trước x có thể có period 2 nhưng không lặp nguyên khối. Tiền tố dài 7 có x phá phần lặp.

**Bài 7.**

Không cần hash hoặc suffix array cho yêu cầu đó. Dùng pi rồi duyệt border, hoặc tính Z và kiểm tra:

~~~text
p == n hoặc z[p] >= n - p
~~~

cho p = 1..n, với điều kiện không đọc z[n]. Tổng thời gian O(n), bộ nhớ O(n).

**Bài 8.**

Giữ các period không chia hết n nếu chúng thỏa điều kiện. Ví dụ "abcabca" phải có 3, 6, 7. Không in thêm p, d, k hoặc nội dung khối vì định dạng đề chỉ yêu cầu danh sách period.

## 18. Tài liệu đọc thêm

- [CP-Algorithms — Prefix function](https://cp-algorithms.com/string/prefix-function.html): border, fallback và nhận diện khối lặp.
- [CP-Algorithms — Z-function](https://cp-algorithms.com/string/z-function.html): so mọi vị trí với tiền tố và kiểm tra độ dịch.
- [CP-Algorithms — String Hashing](https://cp-algorithms.com/string/string-hashing.html): fingerprint của đoạn và va chạm.
- [Where to Use and How not to Use Polynomial String Hashing](https://ioinformatics.org/files/volume7.pdf): các điều kiện và hạn chế của hashing trong lời giải thi đấu.
- [CP-Algorithms — Suffix Array](https://cp-algorithms.com/string/suffix-array.html): so đoạn bằng lớp tương đương hoặc LCP/RMQ.
- [CSES — Finding Periods](https://cses.fi/problemset/task/1733): luyện đúng định nghĩa cho phép phần cuối thiếu.

Khi gặp một yêu cầu về chu kỳ, hãy viết ra hai đoạn phải bằng nhau trước. Từ đó chọn cách so phù hợp, xác định đề có yêu cầu chia hết độ dài hay không và kiểm tra công thức trên một chuỗi như "ababa". Ba bước ấy giúp tránh nhầm giữa một độ dịch hợp lệ, một border và một khối được ghép nguyên lần.
