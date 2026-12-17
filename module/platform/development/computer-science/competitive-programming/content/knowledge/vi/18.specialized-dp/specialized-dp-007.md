# Kết hợp automaton với DP cho bài toán chuỗi bị ràng buộc

Nhiều bài đếm chuỗi yêu cầu đồng thời xử lý độ dài lớn và những điều kiện về đoạn ký tự: không được chứa một mẫu, phải chứa một số mẫu, hoặc một mẫu phải xuất hiện đúng k lần. Liệt kê mọi chuỗi có độ dài n trên bảng chữ cái gồm A ký tự cần xét `A^n` khả năng, nên nhanh chóng vượt giới hạn.

Automaton, hay ô-tô-mát, giúp gom các tiền tố khác nhau vào một số hữu hạn trạng thái có cùng ảnh hưởng lên phần chuỗi chưa xây. Quy hoạch động giữ số cách đến từng trạng thái sau mỗi vị trí. Automaton trả lời “thêm ký tự này thì tình trạng mới là gì?”, còn DP tổng hợp số chuỗi dẫn đến mỗi tình trạng.

Bài này xây dựng cách kết hợp ấy từ một mẫu đơn bằng automaton tiền tố KMP, xử lý số lần xuất hiện chồng lấn, rồi mở rộng sang nhiều mẫu với Aho–Corasick. Các chương trình dùng C++17; các ví dụ số học là giá trị đối chiếu từ định nghĩa, không phải báo cáo chạy mã hoặc kết quả nộp lên hệ thống chấm.

## 1. Làm rõ điều kiện chuỗi trước khi thiết kế trạng thái

Trong bài này, một mẫu xuất hiện trong chuỗi nếu nó xuất hiện như một **đoạn liên tiếp**. Không được bỏ ký tự ở giữa như khi xét dãy con.

Ví dụ mẫu `aba`:

```text
Trong ababa: xuất hiện ở các vị trí bắt đầu 0 và 2.
Trong axbya: không xuất hiện liên tiếp, dù a, b, a có thứ tự trong chuỗi.
```

Trước khi chọn automaton, cần xác định:

- Bảng chữ cái gồm những ký tự nào? Có phân biệt hoa và thường không?
- Chuỗi có độ dài đúng n, không quá n hay bị giới hạn bởi một chuỗi khác?
- Cần tránh mẫu, có ít nhất một mẫu, có đủ mọi mẫu hay đếm số lần xuất hiện?
- Các lần xuất hiện chồng lấn có được tính không?
- Nhiều mẫu giống nhau được coi là một điều kiện hay nhiều mã mẫu riêng?
- Mẫu rỗng có được cho phép không?
- Cần số chuỗi, số cách ghép vị trí, một chuỗi minh họa hay giá trị tối ưu?

Các chương trình về mẫu đơn dưới đây dùng bảng chữ cái `{a, b}`, mẫu không rỗng, và tính mọi vị trí xuất hiện liên tiếp kể cả chồng lấn. Quy tắc này được giữ nhất quán trong cả công thức và kiểm thử.

### 1.1. Mẫu rỗng cần được định nghĩa riêng

Theo quy ước thông thường, mẫu rỗng xuất hiện tại các khe của chuỗi, kể cả hai đầu. Vì vậy bài “tránh mẫu rỗng” khác căn bản với bài mẫu không rỗng. Không đưa mẫu rỗng vào mã KMP rồi truy cập `pattern[0]` như một trường hợp bình thường.

Nếu đề có mẫu rỗng, phải xử lý theo quy định của đề. Các cài đặt trong bài loại trường hợp này ngay trong miền đầu vào.

## 2. Vì sao không cần nhớ toàn bộ tiền tố?

Giả sử đang xây một chuỗi từ trái sang phải và muốn biết liệu lần thêm tiếp theo có hoàn thành mẫu `aba` hay không.

- Với tiền tố kết thúc bằng `ab`, thêm a sẽ tạo mẫu.
- Với tiền tố kết thúc bằng a nhưng không kết thúc bằng ab, tình trạng khác.
- Với tiền tố không có hậu tố phù hợp nào, ta chưa có phần đầu mẫu đang chờ hoàn thành.

Những ký tự cũ xa hơn chỉ quan trọng nếu chúng nằm trong một hậu tố có thể nối thành mẫu ở tương lai. Đó là phần thông tin automaton cần giữ.

### 2.1. Hậu tố dài nhất khớp tiền tố của mẫu

Với mẫu P dài m, trạng thái q biểu diễn:

```text
q = độ dài lớn nhất của một hậu tố của chuỗi đã xây,
    đồng thời là một tiền tố của P.
```

Khi chưa có lần khớp đầy đủ, q nằm trong `0..m - 1`.

Ví dụ `P = aba`:

| q | Phần mẫu đang khớp ở cuối chuỗi |
|---:|---|
| 0 | Rỗng |
| 1 | `a` |
| 2 | `ab` |

Một tiền tố rất dài và một tiền tố ngắn có thể cùng q. Nếu cùng tình trạng “đã gặp mẫu hay chưa”, cùng các bộ đếm hoặc cờ cần thiết khác, thì chúng có cùng quy tắc tiếp tục khi thêm ký tự.

### 2.2. Chỉ nhớ q chưa đủ cho mọi yêu cầu

Chuỗi `aba` và chuỗi `a` có thể đều được đưa về trạng thái hậu tố q bằng 1 sau khi xử lý lần khớp đầy đủ, nhưng chuỗi thứ nhất đã chứa một lần mẫu, chuỗi thứ hai chưa chứa.

Nếu cần tránh mẫu, ta loại đường đi ngay khi hoàn thành mẫu. Nếu cần đếm đúng k lần, phải lưu thêm số lần đã gặp. Nếu cần có ít nhất một lần, phải lưu một cờ hoặc dùng phép bù với số chuỗi tránh mẫu.

Automaton ghi nhớ phần hậu tố để xác định **những lần khớp mới**. Điều kiện về các lần khớp đã xảy ra cần được giữ trong trạng thái DP hoặc trong trạng thái chấp nhận tương ứng.

## 3. Automaton hữu hạn và bảng chuyển

Một automaton xác định có:

- Một tập hữu hạn trạng thái.
- Một trạng thái xuất phát.
- Một chuyển xác định cho mỗi cặp trạng thái và ký tự.
- Quy tắc nhận biết trạng thái chấp nhận hoặc sự kiện cần theo dõi.

Ký hiệu:

```text
next[q][c] = trạng thái sau khi thêm ký tự c vào một tiền tố ở trạng thái q.
```

Trong bài mẫu đơn, bảng chuyển còn cho biết thao tác vừa thêm có hoàn thành một lần xuất hiện hay không.

Điểm quan trọng cho đếm chuỗi là tính xác định: từ trạng thái đầu, mỗi chuỗi ký tự đi theo đúng một đường trạng thái. Nhiều chuỗi khác nhau có thể về cùng một trạng thái và số cách của chúng được cộng; nhưng một chuỗi không tự phân nhánh thành nhiều đường khớp mẫu.

Nếu dùng một mô hình cho phép nhiều đường trạng thái cho cùng chuỗi rồi cộng số đường, kết quả có thể là số cách nhận chuỗi thay vì số chuỗi phân biệt. Cần xử lý tính xác định hoặc chứng minh rõ đối tượng đang đếm.

## 4. Xây bảng chuyển KMP cho một mẫu

### 4.1. Hàm tiền tố

Đặt `pi[i]` là độ dài lớn nhất của một tiền tố **thực sự** của `P[0..i]` cũng là hậu tố của đoạn ấy. “Thực sự” nghĩa là ngắn hơn toàn đoạn.

Ví dụ:

```text
P       a b a b a
Chỉ số  0 1 2 3 4
pi      0 0 1 2 3
```

Khi một ký tự mới không nối được với phần khớp hiện tại dài q, KMP thử phần khớp ngắn hơn `pi[q - 1]`. Các mức lùi giữ lại đúng những hậu tố còn có thể là tiền tố mẫu.

Mã C++17:

```cpp
vector<int> prefixFunction(const string &pattern) {
    int m = int(pattern.size());
    vector<int> pi(m, 0);
    for (int i = 1; i < m; ++i) {
        int q = pi[i - 1];
        while (q > 0 && pattern[i] != pattern[q]) {
            q = pi[q - 1];
        }
        if (pattern[i] == pattern[q]) ++q;
        pi[i] = q;
    }
    return pi;
}
```

Đoạn này được dùng với mẫu không rỗng. Hàm tiền tố tính trong `O(m)` thời gian, `O(m)` bộ nhớ.

### 4.2. Bảng chuyển trước khi xử lý sự kiện khớp

Với `0 <= q < m`, thêm c:

- Nếu `P[q] == c`, độ dài khớp mới là `q + 1`.
- Nếu q bằng 0 và không khớp, độ dài mới bằng 0.
- Nếu q lớn hơn 0 và không khớp, dùng chuyển đã biết từ `pi[q - 1]` với cùng c.

Có thể xây q tăng dần vì `pi[q - 1] < q`:

```text
go[q][c] = q + 1                  nếu P[q] == c
         = 0                      nếu q == 0 và không khớp
         = go[pi[q - 1]][c]        nếu q > 0 và không khớp
```

go có thể trả giá trị m, nghĩa là ký tự vừa thêm hoàn thành mẫu. Chưa được dùng m làm chỉ số `P[m]` hoặc chỉ số hàng DP nếu chỉ cấp phát m trạng thái.

Với A ký tự, bảng chuyển xây theo công thức này tốn `O(mA)` thời gian và bộ nhớ. Nếu chạy lại một vòng lùi dài riêng cho mọi cặp `(q, c)` mà không tận dụng các chuyển đã có, chi phí tiền xử lý có thể lớn hơn.

### 4.3. Ví dụ P bằng aba

| q trước | Thêm a | Thêm b |
|---:|---|---|
| 0 | 1 | 0 |
| 1 | 1 | 2 |
| 2 | Khớp đủ mẫu, giá trị tạm 3 | 0 |

Từ q bằng 1 thêm a, không tạo q bằng 2 vì tiền tố dài 2 của mẫu là ab, không phải aa. Nhưng hậu tố a mới nhất vẫn khớp tiền tố dài 1, nên trạng thái giữ ở 1.

Từ q bằng 2 thêm b, chuỗi đuôi abb không có hậu tố không rỗng nào là tiền tố của aba, nên về 0.
## 5. DP đếm chuỗi tránh một mẫu

### 5.1. Trạng thái

Với độ dài cần xây n, đặt:

```text
dp[len][q] = số chuỗi dài len không chứa mẫu P,
             có trạng thái hậu tố q.
```

Cơ sở:

```text
dp[0][0] = 1
Các trạng thái còn lại bằng 0.
```

Chuỗi rỗng là một chuỗi duy nhất và không chứa mẫu không rỗng.

### 5.2. Chuyển và loại trạng thái cấm

Với mỗi trạng thái q và mỗi ký tự c trong bảng chữ cái:

```text
u = go[q][c]
Nếu u == m: bỏ chuyển này.
Nếu u < m: dp[len + 1][u] += dp[len][q].
```

Khi một lần xuất hiện vừa hoàn thành, chuỗi đã vi phạm điều kiện và không thể hợp lệ trở lại chỉ bằng cách nối thêm ký tự. Vì thế loại ngay là đúng, không cần giữ những tiền tố vi phạm để xử lý về sau.

Đáp án là tổng `dp[n][q]` trên mọi q còn hợp lệ. Không chỉ lấy trạng thái q bằng 0: một chuỗi có thể kết thúc bằng một phần đầu của mẫu nhưng chưa chứa toàn mẫu.

### 5.3. Vì sao không thiếu và không đếm trùng?

Mỗi chuỗi hợp lệ dài `len + 1` có một tiền tố dài len duy nhất và một ký tự cuối duy nhất. Tiền tố ấy cũng tránh mẫu, nên đã được tính ở đúng một trạng thái q.

Automaton cho đúng trạng thái sau khi nối ký tự cuối. Vì chuỗi đầy đủ hợp lệ, chuyển không hoàn thành mẫu nên không bị loại. Do đó mọi chuỗi hợp lệ được sinh.

Ngược lại, mọi chuyển được giữ nối một ký tự vào một tiền tố hợp lệ và không tạo lần khớp mới ở cuối. Những lần khớp ở vị trí cũ đã không tồn tại, nên chuỗi mới vẫn hợp lệ.

Cuối cùng, hai cặp tiền tố và ký tự cuối khác nhau không thể tạo cùng một chuỗi. Mỗi chuỗi đi theo một đường automaton xác định, nên mỗi chuỗi được cộng đúng một lần.

## 6. C++17: tránh một mẫu trên bảng chữ cái a, b

### 6.1. Quy định

Đầu vào gồm n và mẫu P, phân cách bằng khoảng trắng. P không rỗng và chỉ chứa a, b.

```text
0 <= n <= 100000
1 <= |P| <= 100
Đáp án theo mô-đun 1000000007.
```

Đầu ra là số chuỗi có đúng độ dài n trên `{a, b}` không chứa P liên tiếp.

### 6.2. Chương trình

```cpp
#include <algorithm>
#include <array>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    string pattern;
    cin >> n >> pattern;
    int m = int(pattern.size());

    vector<int> pi(m, 0);
    for (int i = 1; i < m; ++i) {
        int q = pi[i - 1];
        while (q > 0 && pattern[i] != pattern[q]) {
            q = pi[q - 1];
        }
        if (pattern[i] == pattern[q]) ++q;
        pi[i] = q;
    }

    vector<array<int, 2>> go(m);
    for (int q = 0; q < m; ++q) {
        for (int c = 0; c < 2; ++c) {
            char ch = char('a' + c);
            if (pattern[q] == ch) {
                go[q][c] = q + 1;
            } else if (q == 0) {
                go[q][c] = 0;
            } else {
                go[q][c] = go[pi[q - 1]][c];
            }
        }
    }

    const int MOD = 1000000007;
    vector<int> dp(m, 0), next(m, 0);
    dp[0] = 1;

    for (int len = 0; len < n; ++len) {
        fill(next.begin(), next.end(), 0);
        for (int q = 0; q < m; ++q) {
            for (int c = 0; c < 2; ++c) {
                int u = go[q][c];
                if (u == m) continue;
                next[u] = int((static_cast<long long>(next[u])
                               + dp[q]) % MOD);
            }
        }
        dp.swap(next);
    }

    int answer = 0;
    for (int ways : dp) {
        answer = int((static_cast<long long>(answer) + ways) % MOD);
    }
    cout << answer << '\n';
}
```

### 6.3. Ví dụ và biên

Với đầu vào:

```text
3 aa
```

Có năm chuỗi hợp lệ:

```text
aba, abb, bab, bba, bbb
```

Đầu ra cần có là 5. Ba chuỗi còn lại `aaa`, `aab`, `baa` đều chứa aa.

Các trường hợp quan trọng:

- n bằng 0: đáp án 1 vì chỉ có chuỗi rỗng.
- Mẫu dài hơn n: mọi chuỗi độ dài n đều hợp lệ, đáp án `2^n` theo mô-đun.
- P bằng a: chỉ chuỗi toàn b hợp lệ ở mỗi độ dài, đáp án 1.
- P bằng aa: số chuỗi hợp lệ theo n từ 0 đến 4 là `1, 2, 3, 5, 8`.

Các tính chất này thích hợp để tự đối chiếu, nhưng không thay cho chứng minh trạng thái.

### 6.4. Chi phí

Tính pi tốn `O(m)`, bảng chuyển tốn `O(mA)` với A bằng 2. Mỗi lớp DP xử lý m trạng thái và A ký tự, nên thời gian chính là `O(nmA)`.

Hai hàng DP dùng `O(m)` bộ nhớ, bảng chuyển dùng `O(mA)`. Không lưu cả n lớp vì công thức chỉ đọc lớp trước. Theo giới hạn minh họa, phần DP xét tối đa 20 triệu cặp trạng thái và ký tự qua các lớp; đây là số lượng thao tác theo mô hình, không phải số đo thời gian chạy.

Nếu bảng chữ cái có 26 ký tự thay vì 2, chi phí nhân thêm 26 thay vì 2. Không ghi độ phức tạp chỉ là `O(nm)` rồi bỏ qua kích thước bảng chữ cái khi nó cũng là tham số thay đổi.

## 7. Có ít nhất một lần xuất hiện

Một cách là thêm cờ `found` vào DP. Khi `go[q][c]` báo hoàn thành mẫu, bật cờ và chuyển về trạng thái hậu tố thích hợp để tiếp tục.

Với mẫu đơn, chỉ cần số chuỗi có ít nhất một lần xuất hiện, còn có cách dùng phép bù:

```text
Số chuỗi chứa P ít nhất một lần
= A^n - số chuỗi tránh P.
```

Mỗi chuỗi hoặc tránh hoàn toàn hoặc có ít nhất một lần, hai nhóm rời nhau và bao phủ mọi chuỗi. Không cần đếm số lần xuất hiện riêng cho cách này.

Nếu kết quả theo mô-đun MOD:

```text
answer = (total - avoid + MOD) % MOD
```

với total và avoid đã chuẩn hóa về `0..MOD - 1`. Tính `A^n` bằng lũy thừa nguyên theo mô-đun, không dùng số thực rồi ép về kiểu nguyên.

Không dùng phép bù này để lấy số chuỗi có đúng một lần: nhóm có ít nhất một lần bao gồm cả các chuỗi có nhiều lần và chồng lấn.

## 8. Đếm đúng k lần: xử lý phần chồng lấn

### 8.1. Sau khi khớp đủ, phải giữ hậu tố nào?

Giả sử mẫu P đã khớp đủ ở ký tự vừa thêm. Những ký tự cuối của lần khớp ấy có thể là đầu của lần khớp tiếp theo.

Với `P = aba`, chuỗi `ababa` có hai lần ở vị trí 0 và 2. Sau khi đọc ba ký tự đầu aba, ký tự a cuối cũng là đầu của mẫu kế tiếp.

Vì vậy, sau khi ghi nhận một lần khớp, đưa q về:

```text
pi[m - 1]
```

không phải luôn về 0. Đây là độ dài hậu tố dài nhất của toàn mẫu đồng thời là một tiền tố thực sự của mẫu.

Trong mô hình này, sau khi báo sự kiện khớp đầy đủ, q được hiểu là độ dài hậu tố khớp một **tiền tố thực sự** của P, để chuẩn bị cho lần nối sau. q luôn nhỏ hơn m.

### 8.2. Trạng thái và chuyển

```text
dp[len][q][used] = số chuỗi dài len,
                   đã có đúng used lần xuất hiện,
                   có trạng thái hậu tố q sau xử lý sự kiện khớp.
```

Cơ sở `dp[0][0][0] = 1`, các ô khác 0.

Với ký tự c:

```text
u = go[q][c]
hit = 0
Nếu u == m:
    hit = 1
    u = pi[m - 1]

Nếu used + hit <= k:
    next[u][used + hit] += dp[q][used]
```

Với một mẫu cố định, thêm một ký tự tạo nhiều nhất một lần xuất hiện mới của mẫu ấy, vì có đúng một vị trí bắt đầu tương ứng với vị trí kết thúc hiện tại và độ dài m.

Các lần cũ không biến mất khi thêm ký tự, nên nhánh đã có quá k lần không thể trở lại đúng k. Có thể loại những nhánh ấy ngay.

Đáp án cộng các q ở `used = k` sau n lớp. Thời gian `O(nm(k + 1)A)`, bộ nhớ hai lớp `O(m(k + 1) + mA)`.

### 8.3. Một ví dụ làm lộ lỗi reset về 0

```text
P = aaa
Chuỗi = aaaa
```

Các lần khớp bắt đầu ở 0 và 1, tổng hai lần. Sau lần khớp thứ nhất, `pi[2] = 2`, nên giữ hậu tố aa. Thêm a tiếp theo tạo ngay lần thứ hai.

Nếu đưa về 0, ký tự a cuối chỉ được xem là mở đầu một lần mới, và lần chồng lấn bị bỏ sót. Với chuỗi chỉ toàn a, lỗi này có thể làm số lần bị giảm rất mạnh.

Nếu đề yêu cầu số đoạn khớp không giao nhau được chọn, đó là một mô hình khác: có thể phải quyết định chọn hoặc không chọn từng đoạn, chứ không còn đếm mọi vị trí xuất hiện của mẫu. Không sửa quy tắc chồng lấn mà chưa đổi định nghĩa bài toán.
## 9. Nhiều mẫu: trie và liên kết thất bại

Nếu có nhiều mẫu, giữ riêng một trạng thái KMP cho từng mẫu rồi lấy tích các trạng thái có thể tạo số lượng tổ hợp rất lớn. Aho–Corasick chia sẻ các tiền tố chung giữa các mẫu bằng một trie và dùng liên kết thất bại để xử lý hậu tố.

### 9.1. Mỗi nút trie đại diện một tiền tố

Chèn mọi mẫu vào trie. Nút gốc đại diện chuỗi rỗng. Một cạnh mang ký tự c nối một tiền tố với tiền tố dài hơn một ký tự.

Ví dụ các mẫu `ab`, `bab`, `bc` có một số tiền tố chung ở nhánh b. Tổng số nút S không vượt tổng độ dài các mẫu cộng 1.

Trạng thái hiện tại là nút biểu diễn hậu tố dài nhất của chuỗi đã đọc cũng là một tiền tố xuất hiện trong trie. Không cần giữ một bộ trạng thái riêng cho từng mẫu.

### 9.2. Liên kết thất bại

`fail[v]` trỏ tới nút biểu diễn hậu tố thực sự dài nhất của nhãn nút v cũng có trong trie. Khi không nối được ký tự từ v, ta có thể thử tiếp từ `fail[v]`, tương tự thao tác lùi bằng pi trong KMP.

Có thể hoàn thiện bảng chuyển cho mọi ký tự bằng BFS:

```text
Ở gốc:
    Cạnh ký tự còn thiếu được đặt về gốc.
    Các con thật của gốc có fail bằng gốc và được đưa vào hàng đợi.

Với nút v lấy ra từ BFS:
    Với mỗi ký tự c:
        Nếu có cạnh trie thật v -> u:
            fail[u] = go[fail[v]][c]
            đưa u vào hàng đợi
        Nếu không có cạnh:
            go[v][c] = go[fail[v]][c]
```

BFS bảo đảm các trạng thái ngắn hơn cần dùng đã được hoàn thiện. Khi kết thúc, mỗi cặp nút và ký tự có một chuyển xác định.

### 9.3. Nút kết thúc mẫu chưa phải toàn bộ thông tin cấm

Đánh dấu `terminal[v]` nếu nhãn nút v chính là một mẫu. Một chuỗi mới có thể kết thúc bằng mẫu dù nút hiện tại không phải một nút terminal, vì một hậu tố của nhãn nút ấy là mẫu.

Trong bài tránh mọi mẫu, cần:

```text
bad[v] = terminal[v] OR bad[fail[v]]
```

Tính trong BFS, với gốc không bị cấm khi mọi mẫu không rỗng.

Ví dụ các mẫu là `ab` và `baba`. Khi đọc đến `bab`, trạng thái có thể là nút tiền tố `bab` của mẫu thứ hai. Nút này chưa kết thúc mẫu `baba`, nhưng hậu tố `ab` đã là mẫu cấm thứ nhất.

Nếu chỉ kiểm tra terminal của nút hiện tại, chương trình sẽ giữ lại một tiền tố đã vi phạm. Truyền thông tin cấm theo fail giúp nhận ra đúng trường hợp ấy.

### 9.4. DP trên các nút hợp lệ

Đặt:

```text
dp[len][v] = số chuỗi dài len chưa chứa mẫu cấm nào,
             có trạng thái Aho–Corasick v.
```

Cơ sở ở nút gốc bằng 1. Với mỗi ký tự c, chuyển tới u bằng `go[v][c]`. Chỉ cộng nếu `bad[u]` sai.

Đáp án là tổng số cách ở mọi nút sau n lớp. Cách chứng minh giống mẫu đơn: mỗi chuỗi có một tiền tố và ký tự cuối duy nhất, automaton xác định cho một đường duy nhất, mọi vi phạm được phát hiện tại ký tự kết thúc lần xuất hiện đầu tiên.

## 10. C++17: tránh toàn bộ danh sách mẫu

### 10.1. Quy định

Đầu vào gồm `n r`, sau đó r mẫu không rỗng chỉ có a, b. Cần đếm chuỗi độ dài n tránh mọi mẫu trong danh sách, theo mô-đun `1000000007`.

```text
0 <= n <= 5000
0 <= r <= 100
Tổng độ dài các mẫu <= 500
```

Danh sách có thể có mẫu trùng. Với yêu cầu tránh tất cả, một mẫu được ghi nhiều lần không làm đổi tập chuỗi hợp lệ, nên đánh dấu bool ở nút kết thúc là đủ.

Nếu r bằng 0, mọi chuỗi được phép và đáp án là `2^n` theo mô-đun. Nếu n bằng 0, đáp án 1 vì mọi mẫu không rỗng.

### 10.2. Chương trình

```cpp
#include <algorithm>
#include <array>
#include <iostream>
#include <queue>
#include <string>
#include <vector>
using namespace std;

struct Node {
    array<int, 2> go{-1, -1};
    int fail = 0;
    bool bad = false;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, r;
    cin >> n >> r;
    vector<Node> trie(1);

    for (int i = 0; i < r; ++i) {
        string pattern;
        cin >> pattern;
        int v = 0;
        for (char ch : pattern) {
            int c = ch - 'a';
            if (trie[v].go[c] == -1) {
                int newNode = int(trie.size());
                trie[v].go[c] = newNode;
                trie.emplace_back();
            }
            v = trie[v].go[c];
        }
        trie[v].bad = true;
    }

    queue<int> bfs;
    for (int c = 0; c < 2; ++c) {
        int u = trie[0].go[c];
        if (u == -1) {
            trie[0].go[c] = 0;
        } else {
            trie[u].fail = 0;
            bfs.push(u);
        }
    }

    while (!bfs.empty()) {
        int v = bfs.front();
        bfs.pop();
        int fallback = trie[v].fail;
        trie[v].bad = trie[v].bad || trie[fallback].bad;

        for (int c = 0; c < 2; ++c) {
            int u = trie[v].go[c];
            if (u == -1) {
                trie[v].go[c] = trie[fallback].go[c];
            } else {
                trie[u].fail = trie[fallback].go[c];
                bfs.push(u);
            }
        }
    }

    int states = int(trie.size());
    const int MOD = 1000000007;
    vector<int> dp(states, 0), next(states, 0);
    dp[0] = 1;

    for (int len = 0; len < n; ++len) {
        fill(next.begin(), next.end(), 0);
        for (int v = 0; v < states; ++v) {
            if (trie[v].bad) continue;
            for (int c = 0; c < 2; ++c) {
                int u = trie[v].go[c];
                if (trie[u].bad) continue;
                next[u] = int((static_cast<long long>(next[u])
                               + dp[v]) % MOD);
            }
        }
        dp.swap(next);
    }

    int answer = 0;
    for (int v = 0; v < states; ++v) {
        if (!trie[v].bad) {
            answer = int((static_cast<long long>(answer) + dp[v]) % MOD);
        }
    }
    cout << answer << '\n';
}
```

Khi thêm nút, mã lưu các chỉ số nguyên và truy cập lại vector sau `emplace_back`. Không giữ một tham chiếu tới phần tử vector qua thao tác có thể cấp phát lại, tránh việc tham chiếu bị mất hiệu lực khi trie lớn lên.

Bảng go ban đầu chứa các cạnh trie thật hoặc -1. Sau bước BFS, nó trở thành bảng chuyển đầy đủ, bao gồm cả những chuyển đi qua liên kết thất bại. Không chèn thêm mẫu vào chính cấu trúc này sau khi đã hoàn thiện bảng chuyển bằng cách coi mọi go là cạnh trie thật.

### 10.3. Ví dụ đối chiếu

Đầu vào:

```text
3 2
aa
bb
```

Chỉ có hai chuỗi hợp lệ `aba`, `bab`, nên đầu ra là 2. Chúng không có hai ký tự kề nhau bằng nhau.

Nếu danh sách là `ab`, `baba`, chuỗi `bab` phải bị loại vì chứa ab ở cuối, dù chưa hoàn thành baba. Đây là ca kiểm tra việc lan bad theo fail.

### 10.4. Chi phí

Gọi L là tổng độ dài mẫu và S là số nút trie, `S <= L + 1`. Với bảng chuyển dày trên A ký tự:

```text
Xây trie: O(L)
BFS hoàn thiện chuyển và thông tin cấm: O(SA)
DP: O(nSA)
Bộ nhớ: O(SA + S), ngoài dữ liệu mẫu đang đọc.
```

Chương trình xử lý từng mẫu rồi bỏ chuỗi đầu vào đó, không cần giữ lại toàn danh sách mẫu. Với A bằng 2, S không quá 501, số trạng thái còn nhỏ; nếu bảng chữ cái rất lớn, bảng dày cho mọi ký tự cần được đánh giá lại.

Không loại tùy ý những nút bad khỏi trie trước khi xây chuyển. Một nút cấm có thể vẫn nằm trên các liên kết hoặc đường đi dùng để xác định hậu tố của nút khác. Có thể bỏ chúng khỏi các trạng thái DP được duyệt sau khi automaton đã được xây đúng.
## 11. Có đủ mọi mẫu: thêm mặt nạ các mẫu đã gặp

Giả sử có r mẫu bắt buộc, r đủ nhỏ để lưu một bit cho mỗi điều kiện. Ở mỗi nút Aho–Corasick, lưu:

```text
out[v] = mặt nạ những mẫu kết thúc tại v hoặc trên chuỗi fail của v.
```

Ban đầu đặt bit cho các mẫu có nút kết thúc chính là v. Trong BFS, lan:

```text
out[v] |= out[fail[v]]
```

Một ký tự có thể hoàn thành đồng thời nhiều mẫu, vì các mẫu có độ dài khác nhau có thể cùng kết thúc ở vị trí ấy. out phải giữ đủ chúng, không chỉ một mã mẫu cuối.

### 11.1. Trạng thái tích

```text
dp[len][v][seen] = số chuỗi dài len,
                   có trạng thái hậu tố v,
                   đã gặp chính xác tập mã mẫu seen.
```

Ở đây seen nói mẫu nào đã xuất hiện ít nhất một lần, không đếm số lần của từng mẫu.

Chuyển:

```text
u = go[v][c]
newSeen = seen OR out[u]
next[u][newSeen] += dp[v][seen]
```

Cơ sở tại gốc và mặt nạ 0 bằng 1 khi không có mẫu rỗng. Đáp án cộng các trạng thái có `seen = (1 << r) - 1` sau n lớp.

Nếu một số mẫu bị cấm và một số mẫu bắt buộc, có thể lưu cả bad và out trong automaton, loại chuyển đến nút bad trước rồi cập nhật seen cho mẫu bắt buộc.

### 11.2. Ví dụ có mẫu là hậu tố của mẫu khác

Các mẫu bắt buộc là a và aa. Với chuỗi aa:

- Ký tự a đầu tiên bật bit mẫu a.
- Ký tự a thứ hai hoàn thành aa, đồng thời hậu tố a cũng là một mẫu.

out của nút aa phải chứa cả hai mã. Nếu chỉ lưu mẫu kết thúc trực tiếp ở nút aa mà bỏ thông tin từ fail, một quy tắc cập nhật tổng quát sẽ không ghi nhận đúng mọi sự kiện ở vị trí đó.

Với độ dài 2 và bảng chữ cái `{a, b}`, chỉ chuỗi aa chứa đủ cả hai mẫu, nên đáp án là 1.

### 11.3. Độ phức tạp không còn chỉ tuyến tính theo số mẫu

Với S nút, r điều kiện bắt buộc và A ký tự:

```text
Thời gian DP: O(n * S * 2^r * A)
Bộ nhớ hai lớp: O(S * 2^r), ngoài bảng chuyển và out.
```

Trie có kích thước theo tổng độ dài mẫu, nhưng chiều seen tăng theo hàm mũ của r. Chỉ vì automaton xây nhanh không có nghĩa trạng thái tích luôn đủ nhỏ.

Ví dụ r bằng 20 đã có hơn một triệu mặt nạ seen cho **mỗi** nút. Cần tính toàn bộ tích trước khi cấp phát, không chỉ kiểm tra `1 << r` còn vừa kiểu số.

### 11.4. Mẫu trùng và điều kiện dư thừa

Nếu hai mẫu giống hệt nhau nhưng được coi là hai điều kiện phải có, một lần xuất hiện có thể bật cả hai bit cùng lúc. Nếu đề chỉ quan tâm các chuỗi phân biệt, không được nhân số cách vì cùng mẫu được liệt kê hai lần.

Có thể loại các mẫu bắt buộc trùng nhau khi chứng minh chúng là cùng một yêu cầu. Cũng có những điều kiện kéo theo: chứa aa thì đã chứa a. Loại một điều kiện dư thừa có thể giảm chiều mask, nhưng phải giữ đúng nghĩa đề; không áp dụng nếu các mẫu có hạn ngạch số lần hoặc trọng số riêng.

## 12. Đếm sự kiện của nhiều mẫu khác với mặt nạ đã gặp

Nếu cần tổng số lần xuất hiện của mọi mẫu, lưu `emit[v]` là số mẫu kết thúc ở trạng thái v, gồm cả các mẫu trên fail. Khi nối ký tự vào u:

```text
newCount = oldCount + emit[u]
```

Khác mẫu đơn, một lần thêm ký tự có thể tăng nhiều hơn 1.

Ví dụ các mẫu a và aa, chuỗi aa có:

```text
Mẫu a: 2 lần
Mẫu aa: 1 lần
Tổng: 3 lần theo cặp mẫu và vị trí xuất hiện.
```

Sau ký tự đầu tăng 1, sau ký tự thứ hai tăng 2. Nếu chỉ dùng cờ “có mẫu kết thúc” và tăng 1 mỗi lần, kết quả sẽ là 2 thay vì 3.

Nếu bài muốn số **vị trí** có ít nhất một mẫu kết thúc, dùng điều kiện `emit[u] > 0` để tăng 1 là phù hợp. Đây là một đối tượng đếm khác: một vị trí có nhiều mẫu khớp vẫn chỉ được tính một lần.

Khi mẫu trùng xuất hiện trong danh sách, cần xác định chúng có mã riêng để mỗi mã đóng góp một sự kiện hay chỉ là cùng một mẫu. Chuẩn hóa dữ liệu theo định nghĩa trước khi xây emit, không sửa bằng cách chia đáp án sau DP.

## 13. Kết hợp thêm các ràng buộc khác

Automaton chỉ là một thành phần của trạng thái. Có thể lấy tích với các thông tin hữu hạn khác khi mọi chiều đều cần cho tương lai.

### 13.1. Tổng ký tự theo phần dư

Giả sử mỗi ký tự c có trọng số `weight[c]`, cần tổng trọng số chia d dư t, đồng thời tránh các mẫu. Trạng thái:

```text
dp[len][v][rem]
```

Chuyển tới u nếu hợp lệ, rồi:

```text
newRem = (rem + weight[c]) modulo d
```

Nếu trọng số âm, chuẩn hóa phần dư về một miền cố định như `0..d - 1`. Đáp án chọn rem bằng t sau khi t đã được chuẩn hóa đúng quy định.

Thời gian tăng thêm hệ số d. Không lưu toàn bộ tổng nếu bài chỉ phụ thuộc vào phần dư và không có điều kiện nào khác cần tổng chính xác.

### 13.2. Số lượng của một ký tự

Nếu cần đúng k ký tự a, lưu thêm usedA và chỉ tăng khi c bằng a. Nếu chỉ cần tính chẵn lẻ số ký tự a, chỉ hai trạng thái phần dư theo 2 là đủ.

Điều này khác bộ đếm số lần mẫu xuất hiện: một lần thêm a luôn tăng usedA một, nhưng số mẫu kết thúc phụ thuộc trạng thái automaton trước đó.

### 13.3. Ký tự được phép thay đổi theo vị trí

Nếu tại vị trí len chỉ được chọn trong tập `allowed[len]`, vòng lặp ký tự chỉ duyệt tập đó. Automaton và trạng thái hậu tố vẫn dùng được; phần thay đổi là những cạnh được phép tại mỗi lớp DP.

Mỗi chuỗi vẫn có một đường đi duy nhất, nên không nhân thêm số cách do có nhiều mô tả trùng của cùng ký tự. Nếu allowed là một danh sách có ký tự lặp nhưng đề chỉ chọn giá trị ký tự, cần loại lặp trong danh sách cho vị trí ấy.

### 13.4. Chuỗi số và các số 0 ở đầu

Với chuỗi ký tự có độ dài cố định, các ký tự 0 ở đầu là thành phần thật của chuỗi. Với bài đếm số theo cách viết thập phân thông thường, các số 0 đệm ở đầu có thể không thuộc biểu diễn của số.

Nếu kết hợp với DP chữ số, phải xác định khi nào một chữ số được đưa vào automaton, có cần cờ đã bắt đầu số hay không, và số 0 được biểu diễn thế nào. Đưa toàn bộ chữ số đệm vào automaton có thể tạo mẫu bị cấm vốn không xuất hiện trong biểu diễn thật.

Cờ giới hạn tiền tố và cờ đã bắt đầu, nếu có, là các chiều bổ sung của trạng thái. Không chỉ dùng automaton rồi mặc định các quy tắc biểu diễn số đã được xử lý.

## 14. Dựng một chuỗi hợp lệ nhỏ nhất theo thứ tự từ điển

DP từ trái sang phải ở trên đếm các tiền tố. Để dựng chuỗi bằng lựa chọn ký tự nhỏ nhất, cần biết một lựa chọn còn cho phép hoàn thành phần còn lại hay không.

Với bài tránh mẫu, đặt:

```text
can[remaining][v] = có thể nối remaining ký tự từ v
                    mà không đi qua trạng thái cấm không?
```

Với v hợp lệ:

```text
can[0][v] = true
can[t][v] = OR can[t - 1][go[v][c]]
            trên các ký tự c có đích hợp lệ.
```

Để dựng từ gốc, thử c theo thứ tự tăng. Chọn ký tự đầu tiên có đích u hợp lệ và `can[remaining - 1][u]` đúng; cập nhật trạng thái rồi tiếp tục.

### 14.1. Vì sao tham lam dựng chuỗi đúng?

Tại mỗi vị trí, mọi ký tự nhỏ hơn đã thử đều không có cách hoàn thành hợp lệ. Ký tự đầu tiên có can đúng là ký tự nhỏ nhất có thể đứng ở vị trí ấy trong một lời giải hoàn chỉnh.

Sau khi chốt ký tự này, tiếp tục cùng lập luận trên phần còn lại. Vì thế chuỗi dựng được nhỏ nhất theo thứ tự từ điển trong tập lời giải hợp lệ.

Nếu bài có thêm seen, số lần xuất hiện hoặc phần dư, can phải chứa những thông tin tương ứng và cơ sở khi remaining bằng 0 phải kiểm tra điều kiện đích. Không dùng bảng khả thi chỉ tránh mẫu để dựng một chuỗi còn phải có đủ mọi mẫu bắt buộc.

### 14.2. Số cách theo mô-đun không phải cờ khả thi

Một ô đếm có phần dư 0 có thể đại diện một số dương chuỗi bằng bội của MOD. Vì vậy không dùng `count % MOD != 0` như điều kiện tương đương với tồn tại một cách hoàn thành.

Nếu cần dựng chuỗi, dùng bảng bool, số đếm chính xác trong miền phù hợp, hoặc số đếm có chặn với cách chứng minh riêng. Chỉ lấy số đếm mô-đun của bài đếm rồi dùng nó để quyết định nhánh có thể bỏ sót lời giải.

Bảng can đầy đủ theo remaining dùng `O(nS)` bộ nhớ cho bài tránh nhiều mẫu. Hai lớp đủ để tính riêng một giá trị khả thi, nhưng việc dựng lại theo nhiều remaining cần giữ dữ liệu hoặc một phương án truy vấn, tính lại thích hợp. Nén bảng không tự giữ khả năng truy vết.

## 15. Khi độ dài n quá lớn: nhìn DP như phép nhân ma trận

Nếu tập ký tự cho phép và quy tắc chuyển không đổi theo vị trí, phần đếm trên automaton là một phép chuyển tuyến tính.

Giữ các trạng thái hợp lệ, định nghĩa:

```text
T[u][v] = số ký tự c cho phép chuyển từ u đến v
          mà không vi phạm điều kiện.
```

Với vector hàng dp:

```text
next = dp * T
Sau n ký tự: dp_n = dp_0 * T^n.
```

T[u][v] là số ký tự, không chỉ một cờ có cạnh. Hai ký tự khác nhau có thể dẫn tới cùng v nhưng vẫn tạo hai chuỗi khác nhau. Ví dụ không có mẫu cấm nào, automaton chỉ có gốc và cả a lẫn b quay về gốc; T[0][0] phải bằng 2 để đếm đúng `2^n` chuỗi.

Có thể lũy thừa nhị phân ma trận theo mô-đun. Với D trạng thái tích, nhân ma trận dày thông thường có chi phí `O(D^3)`, nên tổng khoảng `O(D^3 log n)` và bộ nhớ `O(D^2)`.

Cách này phù hợp khi n rất lớn nhưng D nhỏ. Nếu D đã gồm S nút nhân `2^r` mặt nạ hay nhiều bộ đếm, ma trận có thể lớn hơn khả năng tính toán. Không xem lũy thừa ma trận là một tối ưu tự động cho mọi automaton.

Nếu các ký tự cho phép thay đổi tùy vị trí, ma trận chuyển cũng thay đổi theo lớp; không thể dùng cùng một T^n trừ khi có thêm cấu trúc như chu kỳ vị trí được chứng minh và xử lý đúng.
## 16. Quy trình thiết kế một lời giải automaton và DP

### Bước 1: Chốt đối tượng đếm

Đếm chuỗi ký tự phân biệt, số vị trí khớp hay cặp mẫu và vị trí? Hai mẫu cùng kết thúc ở một vị trí được xem là một hay hai sự kiện? Câu trả lời quyết định out, emit và các chiều bộ đếm.

### Bước 2: Xác định phần lịch sử ảnh hưởng tới tương lai

Với điều kiện xuất hiện mẫu liên tiếp, các hậu tố có thể nối thành tiền tố mẫu là thông tin trọng tâm. KMP gom chúng theo mẫu đơn; Aho–Corasick gom theo tập tiền tố của nhiều mẫu.

Không lưu toàn bộ chuỗi đã xây nếu một trạng thái hậu tố đủ. Nhưng cũng không bỏ các cờ về sự kiện đã xảy ra khi điều kiện đích cần chúng.

### Bước 3: Xây và hiểu bảng chuyển trước DP

Với một trạng thái và ký tự, phải biết đúng:

- Đích hậu tố là gì?
- Có mẫu mới kết thúc không?
- Những mã mẫu nào kết thúc, kể cả trên fail?
- Đích có bị cấm không?

Có thể tự mô phỏng bảng chuyển trên vài chuỗi cụ thể trước khi nhìn vào số cách. Một bảng chuyển sai có thể làm DP tính nhất quán nhưng tính sai bài toán.

### Bước 4: Viết trạng thái tích và cơ sở

Ví dụ:

```text
(len, node)
(len, node, numberOfMatches)
(len, node, seenMask)
(len, node, seenMask, remainder)
```

Chỉ thêm chiều có ý nghĩa cần thiết. Tính số trạng thái tối đa của toàn tích, không chỉ số nút automaton.

### Bước 5: Chứng minh từng chuỗi có đúng một đường tính

Lấy tiền tố và ký tự cuối duy nhất của chuỗi để chứng minh tính đầy đủ. Dùng tính xác định của automaton để bảo đảm một chuỗi không bị nhân thành nhiều đường nhận.

Nếu có nhiều lựa chọn ký tự cùng đến một trạng thái, chúng vẫn là những chuỗi khác nhau và đều phải đóng góp. Nếu chỉ có một ký tự nhưng nhiều mẫu cùng khớp, không tạo nhiều nhánh chuỗi; cập nhật đủ sự kiện trên **một** chuyển.

### Bước 6: Chọn thứ tự và bộ nhớ

Mọi chuyển DP tăng len đúng một nên tính theo len tăng dần. Giữ hai lớp khi chỉ cần số lượng cuối và xóa sạch lớp đích trước mỗi bước.

Nếu cần truy vết hoặc dựng theo khả năng hoàn thành, thiết kế bảng bổ sung phù hợp. Không áp dụng cách kiểm tra khác 0 cho một số đếm đã lấy mô-đun.

### Bước 7: So giới hạn và chọn phương án

Một mẫu dùng KMP thường đủ. Nhiều mẫu có thể dùng Aho–Corasick. n rất lớn và số trạng thái nhỏ có thể cân nhắc ma trận. Số mẫu bắt buộc lớn làm chiều `2^r` thành nút thắt riêng, dù trie vẫn nhỏ.

## 17. Đối chiếu bằng vét cạn trên dữ liệu nhỏ

### 17.1. Cách kiểm tra độc lập

Với n không quá 8 trên `{a, b}`, chỉ có nhiều nhất 256 chuỗi. Có thể sinh mọi chuỗi rồi kiểm tra trực tiếp từng vị trí bắt đầu của mẫu:

```text
Một lần khớp tại i nếu đoạn text[i..i + m) bằng pattern,
với 0 <= i và i + m <= độ dài text.
```

Tăng i từng đơn vị, không nhảy i thêm m sau một lần khớp, vì cần tính cả chồng lấn.

Với nhiều mẫu, quét từng mẫu theo cách ấy, thu các thông tin:

- Có mẫu cấm nào xuất hiện không?
- Mỗi mẫu đã xuất hiện hay chưa?
- Có bao nhiêu cặp mẫu và vị trí khớp?
- Có bao nhiêu vị trí kết thúc với ít nhất một mẫu?

Bộ đối chiếu này không dùng pi hay fail, nên có thể phát hiện lỗi của automaton. Trên miền nhỏ, giữ danh sách chuỗi hợp lệ để tìm một chuỗi cụ thể bị nhận sai, thay vì chỉ nhìn một số đếm khác nhau.

### 17.2. Kiểm tra riêng chuyển trạng thái

Với mẫu đơn và mỗi q, dùng chuỗi ngắn `P[0..q)` làm một đại diện. Nối ký tự c, rồi thử trực tiếp mọi độ dài hậu tố để tìm độ dài lớn nhất khớp tiền tố P. So với go[q][c], trong đó giá trị m báo khớp đủ.

Sau khi báo khớp, kiểm tra phép đưa về pi[m - 1] bằng những chuỗi lặp như aaaa với mẫu aaa hoặc ababa với mẫu aba.

Với Aho–Corasick, đưa một chuỗi qua automaton từng ký tự và ở mỗi vị trí quét trực tiếp các mẫu kết thúc tại đó. So các mẫu nhận được với out hoặc emit; với bài tránh, chỉ cần so có vi phạm hay không. Ca có mẫu là hậu tố của một tiền tố dài hơn đặc biệt có ích cho fail.

### 17.3. Phân loại theo số lần phải bao phủ mọi chuỗi

Với một mẫu và n nhỏ, nếu đếm chính xác mọi số lần có thể:

```text
Tổng số chuỗi ở tất cả các nhóm số lần = A^n.
```

Các nhóm số lần là rời nhau và đầy đủ. Nếu tổng thiếu, có thể một chuyển bị loại sai; nếu tổng thừa, có thể một chuỗi bị tạo nhiều đường hoặc cộng lại lớp cũ.

Nếu chương trình chỉ lưu các nhóm từ 0 đến k và bỏ các nhánh vượt k, tổng các ô còn lại không bắt buộc bằng A^n. Điều kiện kiểm tra phải khớp miền bộ đếm đã giữ.

## 18. Các bảng kết quả nhỏ cần biết

### 18.1. Tránh một mẫu trên a, b

| n | Mẫu | Số chuỗi tránh mẫu | Điều được kiểm tra |
|---:|---|---:|---|
| 0 | a | 1 | Chuỗi rỗng và cơ sở |
| 3 | ababa | 8 | Mẫu dài hơn chuỗi |
| 3 | a | 1 | Mọi ký tự a đều bị loại |
| 2 | aa | 3 | Các chuỗi ab, ba, bb |
| 3 | aa | 5 | Không có aa ở bất kỳ vị trí nào |
| 3 | aba | 7 | Chỉ aba bị loại ở độ dài 3 |
| 4 | aba | 12 | Mẫu có thể bắt đầu ở nhiều vị trí |

Không cộng đơn giản số vị trí có thể xuất hiện để tìm số chuỗi có chứa mẫu. Một chuỗi có thể chứa mẫu tại nhiều vị trí, nên các nhóm theo vị trí khớp có thể giao nhau.

### 18.2. Đếm số lần, có chồng lấn

| n | Mẫu | 0 lần | Đúng 1 lần | Đúng 2 lần | Đúng 3 lần |
|---:|---|---:|---:|---:|---:|
| 3 | a | 1 | 3 | 3 | 1 |
| 3 | aa | 5 | 2 | 1 | 0 |
| 4 | aaa | 13 | 2 | 1 | 0 |
| 5 | aba | 21 | 10 | 1 | 0 |

Với n bằng 3, mẫu aa, chuỗi aaa có hai lần khớp chứ không phải một. Với n bằng 5, mẫu aba, chuỗi ababa là chuỗi duy nhất có hai lần. Tổng mỗi hàng bằng `2^n`.

Ở hàng n bằng 5, mẫu aba, ba vị trí bắt đầu khả dĩ tạo tổng 12 lần khớp khi cộng qua mọi chuỗi; chuỗi ababa được tính hai lần trong tổng sự kiện ấy. Vì thế có 11 chuỗi chứa ít nhất một lần, gồm 10 chuỗi đúng một lần và 1 chuỗi đúng hai lần; 21 chuỗi còn lại tránh mẫu.

Bảng này phân biệt số chuỗi và số sự kiện: tổng số lần khớp qua mọi chuỗi không bằng số chuỗi có ít nhất một lần khớp.

### 18.3. Tránh nhiều mẫu

| n | Danh sách cấm | Số chuỗi hợp lệ | Điều được kiểm tra |
|---:|---|---:|---|
| 3 | Không có mẫu | 8 | Automaton chỉ có gốc vẫn có hai lựa chọn mỗi vị trí |
| 0 | a, b | 1 | Mẫu không rỗng không cấm chuỗi rỗng |
| 1 | a, b | 0 | Mọi ký tự đều bị cấm |
| 3 | aa, bb | 2 | Chỉ aba và bab |
| 3 | ab, ba | 2 | Chỉ aaa và bbb |
| 3 | ab, baba | 4 | Mẫu ab vẫn cấm hậu tố của nút bab |
| 3 | aa, aa | 5 | Mẫu cấm trùng không làm nhân điều kiện |

Hàng có baba kiểm tra việc truyền trạng thái cấm qua fail: nút bab là tiền tố của baba và có hậu tố ab bị cấm.

### 18.4. Có đủ mẫu và số sự kiện

Với các mẫu bắt buộc a, aa, n bằng 2, chỉ aa chứa đủ hai mẫu. Chuỗi aa có 3 cặp mẫu và vị trí xuất hiện, nhưng chỉ 2 vị trí kết thúc mà có ít nhất một mẫu.

Với các mẫu a, b, n bằng 3, có `8 - 2 = 6` chuỗi chứa đủ cả hai ký tự; hai chuỗi bị loại là aaa và bbb. Điều kiện “có đủ hai mẫu” không có nghĩa mỗi mẫu chỉ xuất hiện một lần.

## 19. Các quan hệ biến đổi dữ liệu để kiểm tra thêm

Theo đúng bài đếm chuỗi tránh mẫu, với bảng chữ cái cố định:

- Thêm một mẫu cấm không thể làm số chuỗi hợp lệ thật tăng.
- Thêm một bản sao của mẫu cấm cũ không làm đổi tập chuỗi hợp lệ.
- Thêm một mẫu chứa sẵn một mẫu cấm khác không làm đổi kết quả, vì mọi lần xuất hiện mẫu dài đã vi phạm mẫu ngắn.
- Đổi tên các ký tự theo một song ánh trên bảng chữ cái, áp dụng cùng lúc cho mọi mẫu, không làm đổi số chuỗi hợp lệ.
- Nếu n nhỏ hơn độ dài của mọi mẫu cấm, mọi chuỗi độ dài n đều hợp lệ.

Những quan hệ so sánh lớn nhỏ cần dùng số đếm thật trong miền kiểm thử nhỏ. Hai phần dư mô-đun không giữ thứ tự lớn nhỏ của hai số thật, nên không dùng bất đẳng thức giữa phần dư để kết luận tính đơn điệu bị sai.

Với mẫu đơn, số chuỗi tránh mẫu bằng nhóm có đúng 0 lần trong DP bộ đếm. Đây là phép đối chiếu giữa hai mô hình trạng thái. Nếu dùng cùng một bảng chuyển sai cho cả hai, chúng có thể vẫn khớp nhau, nên cần thêm kiểm tra trực tiếp chuỗi để đối chiếu độc lập.

## 20. Các lỗi phổ biến và phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách sửa theo ý nghĩa |
|---|---|---|
| Chỉ sai khi mẫu tự chồng lấn | Đưa về q bằng 0 sau mỗi lần khớp | Giữ hậu tố pi[m - 1] sau khi báo sự kiện |
| Tránh mẫu đúng ở đầu nhưng sai ở giữa | Trạng thái không giữ hậu tố phù hợp hoặc bảng chuyển thiếu fallback | Kiểm tra từng chuyển với phép so hậu tố trực tiếp |
| Chỉ bắt được mẫu dài, bỏ mẫu ngắn ở cuối | Không lan terminal hoặc out theo fail | Tổng hợp thông tin từ trạng thái thất bại trong BFS |
| Số chuỗi bị nhân khi nhiều mẫu cùng khớp | Tạo nhiều nhánh cho một ký tự theo số mẫu | Giữ một chuyển xác định, cập nhật toàn bộ out trên chuyển ấy |
| Số lần nhiều mẫu bị thiếu | Chỉ tăng 1 khi có ít nhất một mẫu kết thúc | Dùng emit nếu đếm cặp mẫu và vị trí |
| Đáp án lớp sau lớn dần bất thường | Không xóa next trước mỗi lớp | Khởi tạo lớp đích về 0 trước khi cộng |
| Chỉ lấy dp[n][0] nên thiếu chuỗi | Bỏ các hậu tố khớp một phần nhưng vẫn hợp lệ | Cộng mọi trạng thái thỏa điều kiện đích |
| Đọc pattern[m] hoặc dp[m] | Chưa tách sự kiện khớp đầy đủ | Loại chuyển cấm hoặc ghi nhận rồi fallback trước khi dùng chỉ số |
| Không dựng được chuỗi dù có lời giải | Dùng số cách theo mô-đun bằng 0 như bất khả thi | Lưu khả thi riêng hoặc thiết kế phép đếm có chặn phù hợp |
| Bộ nhớ vượt xa dự tính | Chỉ tính S, bỏ chiều seen hoặc bộ đếm | Nhân toàn bộ kích thước trạng thái tích và số lớp được giữ |
| Ma trận cho số chuỗi quá ít | Lưu một cờ cạnh thay cho số ký tự dẫn tới cùng đích | Cộng số ký tự hợp lệ cho mỗi cặp trạng thái |
| Kết quả bị ảnh hưởng bộ dữ liệu trước | Trie, fail, out hoặc DP không được khởi tạo lại | Dựng trạng thái dữ liệu mới đầy đủ cho từng bộ |

Với **Wrong Answer**, phân biệt lỗi bảng chuyển, lỗi ghi nhận sự kiện và lỗi tổng hợp số cách. Một chuỗi cụ thể bị nhận sai thường giúp tìm lỗi nhanh hơn việc chỉ so một số đếm tổng.

Với **Time Limit Exceeded**, tính `n * S * A` rồi nhân các chiều cờ, mask và bộ đếm. Nếu dùng vòng lùi nhiều lần trong mỗi chuyển DP, cân nhắc bảng go tiền xử lý. Nếu n quá lớn nhưng trạng thái nhỏ, xét phép chuyển ma trận; nếu trạng thái tích quá lớn, cần tận dụng cấu trúc khác của yêu cầu.

Với **Memory Limit Exceeded**, xác định có thật sự cần giữ mọi len hay chỉ hai lớp. Bảng chuyển dày và `S * 2^r` có thể là phần chính dù đã nén chiều độ dài. Nếu dựng lời giải, tính cả bộ nhớ khả thi hoặc dấu vết.

Với **Runtime Error**, kiểm tra chỉ số ký tự thuộc bảng chữ cái, mẫu rỗng, trạng thái m sau khớp, và tham chiếu vector bị mất hiệu lực lúc thêm nút. Đổi kích thước DP lớn hơn không sửa một chuyển mang sai ý nghĩa.

## 21. Bài tập tự kiểm tra

### Câu 1

Với mẫu aba và bảng chữ cái a, b, hãy ghi bảng chuyển từ q bằng 0, 1, 2. Khi một chuyển báo khớp đủ, trạng thái hậu tố để đếm tiếp là bao nhiêu?

### Câu 2

Đếm các chuỗi dài 3 tránh aa. Hãy liệt kê chúng và chỉ ra vì sao đáp án không chỉ là số chuỗi kết thúc ở trạng thái q bằng 0.

### Câu 3

Mẫu aaa xuất hiện bao nhiêu lần trong aaaa nếu tính chồng lấn? Nếu đưa q về 0 sau lần khớp đầu, phần thông tin nào bị mất?

### Câu 4

Danh sách mẫu cấm là ab và baba. Vì sao nút trie mang nhãn bab phải bị đánh dấu bad dù nó không phải một mẫu hoàn chỉnh trong danh sách?

### Câu 5

Cần có đủ các mẫu a và aa trong chuỗi dài 2. Có bao nhiêu chuỗi hợp lệ? Cùng chuỗi ấy có bao nhiêu cặp mẫu và vị trí xuất hiện, và bao nhiêu vị trí có mẫu kết thúc?

### Câu 6

Một DP có S bằng 200 nút automaton và r bằng 15 mẫu bắt buộc. Chỉ một lớp `(node, seen)` có bao nhiêu ô? Vì sao trie nhỏ chưa đủ kết luận dùng được DP mặt nạ?

### Câu 7

Không có mẫu cấm, bảng chữ cái có hai ký tự a, b và automaton chỉ có gốc. Nếu chuyển sang ma trận, phần tử T[0][0] bằng bao nhiêu? Vì sao không thể chỉ lưu là 1 do “có cạnh về gốc”?

### Câu 8

Một ô đếm số cách hoàn thành theo mô-đun bằng 0. Có thể bỏ ký tự tương ứng khi dựng chuỗi nhỏ nhất không? Cần loại thông tin nào để quyết định đúng?

## 22. Đáp án tự đối chiếu

### Câu 1

```text
q = 0: a -> 1, b -> 0
q = 1: a -> 1, b -> 2
q = 2: a -> khớp đủ, b -> 0
```

Sau chuyển khớp đủ, nếu không loại chuỗi mà tiếp tục đếm sự kiện, đưa về `pi[2] = 1`. Ký tự a cuối của aba vẫn là đầu một lần khớp có thể xảy ra tiếp theo.

### Câu 2

Năm chuỗi là aba, abb, bab, bba, bbb. Chuỗi aba và bba kết thúc bằng a, nên còn một phần khớp với mẫu aa và ở q bằng 1; chúng vẫn tránh toàn mẫu. Chỉ lấy q bằng 0 sẽ bỏ hai chuỗi hợp lệ.

### Câu 3

Có hai lần, bắt đầu tại vị trí 0 và 1. Sau lần đầu, hậu tố aa cũng là tiền tố dài 2 của mẫu; đưa về 0 làm mất phần aa đang chờ ký tự cuối và bỏ sót lần chồng lấn ở vị trí 1.

### Câu 4

Hậu tố ab của bab là mẫu cấm. Liên kết fail của nút bab dẫn tới nút ab, nên bad phải được truyền từ nút ấy. Chỉ kiểm tra nút có kết thúc trực tiếp một mẫu sẽ không nhận ra lần khớp này.

### Câu 5

Chỉ chuỗi aa hợp lệ, nên có một chuỗi. Mẫu a xuất hiện ở hai vị trí, mẫu aa ở một vị trí, tổng ba cặp mẫu và vị trí. Có hai vị trí kết thúc chứa ít nhất một mẫu, nên bộ đếm vị trí là 2.

### Câu 6

Có `200 * 2^15 = 6553600` ô cho một lớp. Nếu mỗi ô là số nguyên 32 bit, riêng dữ liệu một lớp chiếm 26214400 byte; hai lớp gấp đôi, ngoài bảng chuyển và cấu trúc khác. Thời gian còn nhân độ dài và kích thước bảng chữ cái, nên phải tính cả trạng thái tích.

### Câu 7

T[0][0] bằng 2, vì hai ký tự khác nhau đều quay lại gốc nhưng tạo hai chuỗi khác nhau. Nếu đặt bằng 1, phép nhân ma trận sẽ đếm một đường không gắn nhãn thay vì đủ mọi chuỗi ký tự.

### Câu 8

Không. Có thể có một số dương cách hoàn thành là bội của mô-đun. Cần thông tin khả thi thật, chẳng hạn DP bool theo số vị trí còn lại và các chiều điều kiện đích, hoặc một phép đếm có chặn được thiết kế phù hợp. Phần dư 0 không tự chứng minh bất khả thi.