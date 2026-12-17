# Kết hợp automaton với quy hoạch động và ma trận chuyển

Automaton cho biết sau khi đọc một tiền tố, ta cần nhớ trạng thái nào để xử lý ký tự tiếp theo. Quy hoạch động đếm hoặc tối ưu trên những trạng thái ấy. Khi cùng một phép chuyển được lặp lại rất nhiều lần, ma trận chuyển cho phép thực hiện cả một khối bước bằng lũy thừa nhị phân.

Sự kết hợp này thường xuất hiện trong bài đếm chuỗi tránh mẫu cấm, chứa mẫu bắt buộc, có đúng số lần xuất hiện nhất định hoặc đồng thời thỏa một điều kiện số học. Điều quyết định là thiết kế trạng thái đủ thông tin và hiểu chính xác mỗi ô ma trận đang đếm cái gì.

Bài học dùng ví dụ chính: đếm chuỗi độ dài N trên một alphabet nhỏ, không chứa bất kỳ mẫu cấm nào làm **đoạn liên tiếp**. Ta xây Aho–Corasick, loại các chuyển vi phạm, viết DP và nâng lên ma trận. Cài đặt C++17 xử lý N tới 10^18 khi số trạng thái nhỏ.

## 1. Automaton giữ phần ký ức nào của tiền tố?

Giả sử đã đọc tiền tố x. Với các yêu cầu về mẫu con, không cần nhớ toàn bộ x. Thông tin liên quan đến lần khớp tiếp theo nằm ở các hậu tố của x có thể tiếp tục thành một mẫu.

Với Aho–Corasick:

~~~text
state(x) = nút biểu diễn hậu tố dài nhất của x
           đồng thời là tiền tố của một mẫu
~~~

Gốc biểu diễn chuỗi rỗng. Hàm chuyển:

~~~text
go[v][c] = trạng thái sau khi đang ở v và đọc ký tự c
~~~

Những tiền tố có cùng trạng thái có thể có cùng phản ứng với mọi ký tự tiếp theo đối với thông tin khớp mẫu. Tuy nhiên, trạng thái automaton chưa chắc đã chứa **mọi điều kiện của bài toán**.

Ví dụ hai tiền tố có cùng hậu tố nhưng một tiền tố đã từng chứa mẫu, còn tiền tố kia chưa từng chứa. Nếu bài hỏi “đã xuất hiện ít nhất một lần”, cần nhớ thêm cờ đã gặp. Nếu bài tránh mẫu, có thể loại bỏ ngay tiền tố vi phạm, nên các trạng thái DP còn lại đều ngầm có cùng lịch sử “chưa từng vi phạm”.

### 1.1. Điều kiện đủ để gộp vào một ô DP

Khi gộp hai tiền tố vào cùng ô DP, cần bảo đảm:

- Chúng có cùng tập lựa chọn ký tự tiếp theo.
- Với mỗi lựa chọn, cách cập nhật mọi điều kiện còn lại giống nhau.
- Việc chấp nhận ở cuối chỉ phụ thuộc thông tin trong trạng thái DP.
- Số cách được cộng không bị trùng hoặc bỏ sót theo nghĩa mà đề yêu cầu.

Không thể gộp chỉ vì hai tiền tố có cùng độ dài hay ký tự cuối. Với mẫu cấm "aba", hai tiền tố kết thúc bằng a có thể cần nhớ thêm trước a có b hay không.

### 1.2. Không phải lúc nào cũng cần Aho–Corasick

| Điều kiện mẫu | Automaton thường dùng |
|---|---|
| Một mẫu cố định | Automaton từ prefix-function/KMP |
| Nhiều mẫu cố định | Aho–Corasick |
| Điều kiện chỉ liên quan một số ký tự cuối | Trạng thái hữu hạn tự thiết kế |
| Điều kiện do một DFA đã được cho | Dùng trực tiếp DFA |
| Kết hợp nhiều điều kiện hữu hạn | Tích các trạng thái |

Ma trận không phụ thuộc việc automaton được xây bằng cách nào. Nó chỉ cần một tập trạng thái hữu hạn và một phép chuyển một bước đúng.

## 2. Bài toán mẫu: tránh mọi mẫu cấm

Cho:

~~~text
alphabet Σ có σ ký tự
các mẫu cấm P1, P2, ..., Pq
độ dài cần tạo N
~~~

Đếm các chuỗi x dài đúng N không chứa bất kỳ Pi nào làm đoạn liên tiếp. Hai chuỗi khác nhau nếu khác ký tự ở ít nhất một vị trí. Kết quả lấy modulo MOD.

Ví dụ alphabet {a, b}, cấm "bb", N = 3:

~~~text
hợp lệ:
aaa, aab, aba, baa, bab

không hợp lệ:
abb, bba, bbb
~~~

Đáp án là 5.

Các lần xuất hiện có thể chồng nhau. Mẫu cấm không chỉ cần được tránh ở đầu hoặc cuối; nó phải vắng mặt ở mọi vị trí. Vì thế chỉ kiểm tra trạng thái khi kết thúc chuỗi là chưa đủ nếu quá trình đã cho phép đi qua một lần khớp trước đó.

## 3. Xây automaton an toàn bằng Aho–Corasick

### 3.1. Trie, failure link và chuyển đầy đủ

Trước hết thêm mọi mẫu vào trie. Một nút có thể là điểm kết thúc mẫu.

Với mỗi nút v khác gốc:

~~~text
link[v] = nút biểu diễn hậu tố đúng dài nhất của từ tại v
          đồng thời có trong trie
~~~

Nếu không có cạnh trie qua ký tự c, phép chuyển có thể đi theo thông tin failure để tìm hậu tố phù hợp. Sau khi xây, go[v][c] phải được xác định cho **mọi trạng thái và mọi ký tự được phép**.

Một cạnh thiếu trong trie không có nghĩa ký tự ấy bị cấm. Nó thường dẫn về một hậu tố ngắn hơn hoặc về gốc.

Ví dụ chỉ có mẫu "ab":

~~~text
đang ở trạng thái "a", đọc 'a'
~~~

Ta không đi được theo cạnh trie a từ "a", nhưng trạng thái mới vẫn là "a": hậu tố a của "aa" còn có thể tiếp tục thành mẫu "ab".

BFS theo độ sâu trie là một cách xây các link và các chuyển đầy đủ. [CP-Algorithms — Aho–Corasick](https://cp-algorithms.com/string/aho_corasick.html) mô tả việc giữ hậu tố khớp dài nhất và xây chuyển theo thứ tự BFS.

### 3.2. Truyền cờ bad qua failure link

Gọi terminal[v] là có mẫu kết thúc **đúng ở nút v**. Trạng thái phải bị cấm nếu một mẫu kết thúc tại v hoặc tại một hậu tố của v:

~~~text
bad[v] = terminal[v] OR bad[link[v]]
~~~

Tính theo BFS để bad của failure state đã sẵn sàng.

Ví dụ các mẫu cấm:

~~~text
"b"
"abc"
~~~

Trie có nút "ab" vì nó là tiền tố của "abc". "ab" không phải điểm kết thúc trực tiếp của mẫu nào, nhưng:

~~~text
link["ab"] = "b"
terminal["b"] = true
~~~

Nên "ab" phải bad: tiền tố đã đọc kết thúc bằng mẫu cấm b. Nếu chỉ đánh dấu terminal trực tiếp, DP có thể nhận một chuỗi chứa b.

Đối với bài tránh mẫu, việc đánh dấu một trạng thái chỉ cần phép OR. Hai mẫu trùng nội dung không làm tăng số lượng chuỗi bị loại; thêm lặp cùng mẫu không đổi đáp án.

### 3.3. Cấm đi vào bad, không chỉ cấm dừng ở bad

Sau khi một mẫu đã xuất hiện, đọc thêm ký tự có thể làm automaton rời khỏi trạng thái có output. Điều đó không xóa lần vi phạm trong lịch sử.

Ví dụ cấm "aa":

~~~text
đọc "aa"  -> đã vi phạm
đọc thêm b -> trạng thái có thể trở lại gốc
~~~

"aab" vẫn không hợp lệ. Nếu cho DP đi qua trạng thái bad rồi chỉ cộng những trạng thái “không có mẫu kết thúc ngay lúc cuối”, có thể đếm nhầm nó.

Cách đúng trong bài tránh mẫu:

~~~text
mọi lần chuyển tới bad đều bị bỏ
~~~

Do đó mọi đường đi còn lại luôn chưa từng vi phạm, từ bước đầu tới bước cuối.

Một cách khác là thêm trạng thái “đã vi phạm” hấp thụ và chỉ lấy phần chưa vi phạm khi kết thúc; bản mẫu dùng cách loại chuyển để giữ mạng nhỏ.

### 3.4. Chèn mẫu xong mới hoàn tất chuyển

Cài đặt ở bài này dùng cùng mảng go để:

1. Lưu cạnh trie trong lúc chèn mẫu.
2. Điền những chuyển còn thiếu trong lúc build.

Sau build, một ô go khác -1 không còn bảo đảm đó là cạnh trie thật; nó có thể là chuyển fallback. Vì vậy:

~~~text
chèn tất cả mẫu -> build một lần -> chỉ truy vấn
~~~

Không thêm mẫu mới vào mảng đã được điền fallback mà không xây lại cấu trúc phù hợp. Nếu cần thêm mẫu động, phải có thiết kế khác; đó không phải thao tác được hỗ trợ tự động bởi bản mẫu.

## 4. DP theo độ dài

Gọi S là số nút automaton trước khi nén. Định nghĩa:

~~~text
dp[len][v] = số chuỗi dài len
             chưa từng chứa mẫu cấm
             và kết thúc ở trạng thái v
~~~

Khởi tạo, nếu gốc không bad:

~~~text
dp[0][root] = 1
các ô khác = 0
~~~

Có đúng một chuỗi rỗng. Nếu mọi mẫu không rỗng, nó không chứa mẫu cấm nào.

Chuyển:

~~~text
với mỗi v không bad:
    với mỗi ký tự c trong Σ:
        u = go[v][c]

        nếu u không bad:
            dp[len + 1][u] += dp[len][v]
~~~

Lấy modulo sau các phép cộng theo cách tránh tràn kiểu số.

Đáp án:

~~~text
Σ dp[N][v] trên mọi trạng thái không bad
~~~

Không chỉ lấy gốc. Một chuỗi có thể hợp lệ nhưng kết thúc bằng một tiền tố chưa hoàn thành của mẫu cấm.

Ví dụ cấm "bb": chuỗi "ab" hợp lệ và kết thúc ở trạng thái b, không phải gốc.

### 4.1. Chứng minh chuyển DP

Giả sử mọi ô của lớp len đúng.

Mỗi chuỗi hợp lệ dài len + 1 có thể tách **duy nhất** thành:

~~~text
tiền tố x dài len + ký tự cuối c
~~~

Tiền tố x cũng hợp lệ và nằm ở một trạng thái v duy nhất. Đọc c đi tới go[v][c]. Chuỗi mới hợp lệ đúng khi phép chuyển không hoàn thành mẫu cấm.

Ngược lại, mỗi cặp một tiền tố hợp lệ x và ký tự c qua chuyển an toàn tạo đúng một chuỗi mới. Không có hai cách tách khác nhau tạo cùng một chuỗi với ký tự cuối khác nhau.

Vì vậy phép cộng đếm đủ và không trùng. Khởi tạo đúng cho len = 0, nên quy nạp cho mọi độ dài.

### 4.2. Độ phức tạp và bộ nhớ

Với bảng go đầy đủ:

~~~text
thời gian DP: O(N × S × σ)
bộ nhớ dùng hai lớp: O(S)
~~~

Hai lớp được dùng theo kiểu:

~~~text
current = dp[len]
next = mảng 0
chuyển từ current sang next
đổi hai mảng
~~~

Không cập nhật ngay vào current rồi dùng giá trị mới cho các trạng thái sau. Điều đó có thể trộn nhiều độ dài trong một lượt, nhất là khi automaton có vòng về chính nó.

Với N cỡ 10^5 và S nhỏ, DP tuyến tính theo N thường đơn giản và phù hợp. Với N = 10^18, không thể duyệt từng lớp; cần khai thác phép chuyển không đổi giữa các bước.

## 5. Ma trận chuyển giữ đúng phép cộng của DP

Nén các trạng thái không bad thành K trạng thái, đánh số 0..K − 1. Gọi A là ma trận K × K:

~~~text
A[i][j] = số ký tự c trong Σ
          sao cho go[i][c] = j
          và phép chuyển an toàn
~~~

Các i, j ở đây là chỉ số sau nén; cần ánh xạ từ nút automaton gốc.

### 5.1. Một ô có thể lớn hơn 1

Nếu hai ký tự khác nhau đưa cùng một trạng thái i tới cùng j, ô A[i][j] phải tăng **hai lần**.

Ví dụ alphabet {a, b, c}, cấm "a". Chỉ còn gốc là trạng thái an toàn hữu ích:

~~~text
đọc b -> gốc
đọc c -> gốc
~~~

Ma trận là:

~~~text
A = [2]
~~~

Số chuỗi hợp lệ dài N là 2^N. Nếu chỉ gán A[0][0] = 1 vì “có một cạnh từ gốc về gốc”, sẽ đếm thiếu: b và c tạo hai chuỗi khác nhau dù cùng dãy trạng thái.

Automaton xác định có một trạng thái mới cho mỗi cặp trạng thái–ký tự. Nó vẫn có thể có nhiều nhãn ký tự giữa cùng một cặp trạng thái; ma trận phải giữ bội số đó.

### 5.2. Chọn quy ước vector hàng

Bài dùng dp là vector hàng:

~~~text
dp_next[j] = Σ dp_current[i] × A[i][j]
~~~

Viết gọn:

~~~text
dp_next = dp_current × A
dp_N = dp_0 × A^N
~~~

Không đổi giữa vector hàng và vector cột ở các bước khác nhau. Nếu dùng vector cột, ma trận hoặc công thức nhân phải được chuyển vị tương ứng.

Đáp án của bài tránh mẫu là tổng mọi phần tử của dp_N. Dạng tổng quát cho một tập trạng thái chấp nhận có thể viết:

~~~text
answer = dp_0 × A^N × accept
~~~

accept là vector cột có 1 tại các trạng thái được chấp nhận và 0 ở nơi khác.

## 6. Ví dụ hoàn chỉnh: không có "bb"

Alphabet {a, b}. Các trạng thái an toàn:

~~~text
0: ""   gốc, hậu tố chưa khớp b
1: "b"  ký tự cuối đang là b
~~~

Trạng thái "bb" là bad và bị loại.

Bảng chuyển:

| Trạng thái | Đọc a | Đọc b |
|---|---|---|
| 0 | 0 | 1 |
| 1 | 0 | Bị cấm |

Ma trận theo vector hàng:

~~~text
A = [1 1]
    [1 0]
~~~

Khởi tạo:

~~~text
dp_0 = [1, 0]
~~~

Các lớp:

| Độ dài | dp tại gốc | dp tại b | Tổng |
|---:|---:|---:|---:|
| 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 2 |
| 2 | 2 | 1 | 3 |
| 3 | 3 | 2 | 5 |
| 4 | 5 | 3 | 8 |
| 5 | 8 | 5 | 13 |

Tổng có dạng Fibonacci vì trạng thái mới ở gốc nhận từ cả hai trạng thái cũ, còn trạng thái b chỉ nhận từ gốc cũ.

Tuy nhiên, không cần nhận ra Fibonacci để áp dụng phương pháp. Automaton và phép nhân ma trận tự diễn đạt cùng truy hồi ngay cả khi có nhiều mẫu phức tạp hơn.

### 6.1. Ý nghĩa của A^2

Tính:

~~~text
A^2 = [2 1]
      [1 1]
~~~

Ô [0][0] bằng 2 vì từ gốc, hai chuỗi dài 2 là "aa" và "ba" kết thúc ở gốc mà không có bb.

Ô [0][1] bằng 1 vì chỉ "ab" kết thúc tại b. Chuỗi "bb" bị loại.

Chỉ số của một ô có nghĩa trạng thái bắt đầu và kết thúc, còn giá trị đếm **số cách chọn các ký tự** trong hai bước.

## 7. Vì sao lũy thừa ma trận đếm đúng cả một khối bước?

Giả sử B đếm các chuỗi ký tự của một khối dài x, C đếm các chuỗi của khối dài y. Với trạng thái đầu i và cuối j, một chuỗi dài x + y có đúng một trạng thái trung gian k sau x ký tự.

Do đó:

~~~text
(B × C)[i][j] = Σ B[i][k] × C[k][j]
~~~

- Phép nhân chọn một cách của khối đầu và một cách của khối sau.
- Phép cộng gom các trạng thái nối k.
- Mỗi chuỗi được tách tại vị trí x duy nhất, nên không bị đếm lặp.

Suy ra A^N đếm các khối dài N. Ma trận đơn vị I đếm khối rỗng:

~~~text
I[i][i] = 1
I[i][j] = 0 nếu i != j
~~~

Vì không đọc ký tự thì trạng thái không đổi.

Lũy thừa nhị phân áp dụng vì phép nhân ma trận có tính kết hợp. Không cần tính giao hoán. Liên hệ giữa lũy thừa ma trận và đếm hành trình có đúng một số bước được trình bày trong [CP-Algorithms — Binary exponentiation](https://cp-algorithms.com/algebra/binary-exp.html).


## 8. Lũy thừa nhị phân với một vector xuất phát

Nếu chỉ cần kết quả từ gốc, không nhất thiết giữ một ma trận kết quả R để tính toàn bộ A^N. Có thể giữ trực tiếp vector ways:

~~~text
ways = dp_0
base = A
remaining = N

trong khi remaining > 0:
    nếu bit thấp nhất của remaining là 1:
        ways = ways × base

    remaining chia nguyên 2
    nếu còn cần bước:
        base = base × base
~~~

Ban đầu base đếm khối dài 1; sau mỗi lần bình phương, nó đếm khối dài 2, 4, 8, ... Khi bit tương ứng của N bằng 1, nối khối ấy vào kết quả.

Với N = 13:

~~~text
13 = 1 + 4 + 8

ways = dp_0 × A × A^4 × A^8
     = dp_0 × A^13
~~~

Các ma trận này đều là lũy thừa của cùng A. Đối với những phép chuyển khác nhau theo vị trí, không được tự đổi thứ tự các khối, vì nhân ma trận nói chung không giao hoán.

N = 0 không đi vào vòng lặp. ways giữ dp_0, đúng với A^0 = I và chuỗi rỗng.

### 8.1. Chi phí

Với phép nhân ma trận dày thông thường:

~~~text
nhân hai ma trận K × K: O(K^3)
nhân vector hàng với ma trận: O(K^2)
số bit của N: O(log(N + 1))
~~~

Tổng:

~~~text
O(K^3 log(N + 1))
bộ nhớ O(K^2)
~~~

Cách nhân vector khi bit bật giảm phần công so với việc nhân cả ma trận kết quả, nhưng vẫn cần bình phương ma trận. Vì vậy bậc tổng quát không trở thành O(K² log N).

Ma trận chuyển ban đầu có thể thưa vì mỗi trạng thái chỉ có σ lựa chọn. Các lũy thừa có thể dày nhanh chóng, nên không giữ lời hứa chi phí theo số cạnh ban đầu cho mọi lần bình phương.

## 9. Cài đặt C++17: đếm chuỗi tránh mẫu cấm

### 9.1. Đề mẫu

Input:

~~~text
N sigma q
P1
P2
...
Pq
~~~

Ràng buộc:

~~~text
0 <= N <= 10^18
1 <= sigma <= 26
0 <= q <= 100
mọi mẫu không rỗng
mọi ký tự mẫu thuộc sigma chữ đầu tiên từ 'a'
tổng độ dài các mẫu <= 60
~~~

Alphabet gồm:

~~~text
'a', 'b', ..., ký tự thứ sigma
~~~

Output là số chuỗi hợp lệ dài đúng N, modulo 1 000 000 007.

Chặn tổng độ dài nhỏ làm số nút S <= 61, phù hợp với ma trận dày. Không bỏ điều kiện này rồi áp dụng nguyên cài đặt cho automaton hàng trăm nghìn nút.

Ví dụ:

~~~text
Input
3 2 1
bb

Output
5
~~~

### 9.2. Mã nguồn đầy đủ

~~~cpp
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <queue>
#include <string>
#include <vector>
using namespace std;

constexpr int64_t MOD = 1000000007LL;

class ForbiddenAutomaton {
private:
    struct Node {
        array<int, 26> go;
        int link = 0;
        bool bad = false;

        Node() {
            go.fill(-1);
        }
    };

    int sigma;
    bool built = false;
    vector<Node> nodes;

public:
    explicit ForbiddenAutomaton(int alphabetSize)
        : sigma(alphabetSize) {
        assert(1 <= sigma && sigma <= 26);
        nodes.emplace_back(); // Goc = 0.
    }

    void addPattern(const string& pattern) {
        assert(!built);

        // Input bai mau bao dam dieu kien alphabet.
        for (char ch : pattern) {
            assert('a' <= ch && ch < 'a' + sigma);
        }

        int v = 0;
        for (char ch : pattern) {
            int c = ch - 'a';
            int u = nodes[v].go[c];

            if (u == -1) {
                u = static_cast<int>(nodes.size());
                nodes.emplace_back();
                // Truy cap lai bang chi so sau emplace_back.
                nodes[v].go[c] = u;
            }
            v = u;
        }

        nodes[v].bad = true;
    }

    void build() {
        assert(!built);
        queue<int> q;

        for (int c = 0; c < sigma; ++c) {
            int u = nodes[0].go[c];

            if (u == -1) {
                nodes[0].go[c] = 0;
            } else {
                nodes[u].link = 0;
                q.push(u);
            }
        }

        while (!q.empty()) {
            int v = q.front();
            q.pop();

            nodes[v].bad =
                nodes[v].bad || nodes[nodes[v].link].bad;

            for (int c = 0; c < sigma; ++c) {
                int u = nodes[v].go[c];

                if (u == -1) {
                    nodes[v].go[c] =
                        nodes[nodes[v].link].go[c];
                } else {
                    nodes[u].link =
                        nodes[nodes[v].link].go[c];
                    q.push(u);
                }
            }
        }

        built = true;
    }

    int stateCount() const {
        return static_cast<int>(nodes.size());
    }

    int alphabetSize() const {
        return sigma;
    }

    int transition(int state, int c) const {
        assert(built);
        return nodes[state].go[c];
    }

    bool isBad(int state) const {
        assert(built);
        return nodes[state].bad;
    }
};

struct Matrix {
    vector<vector<int64_t>> a;

    explicit Matrix(int n)
        : a(n, vector<int64_t>(n, 0)) {}

    int size() const {
        return static_cast<int>(a.size());
    }
};

Matrix multiply(const Matrix& left, const Matrix& right) {
    int n = left.size();
    assert(n == right.size());

    Matrix result(n);

    for (int i = 0; i < n; ++i) {
        for (int k = 0; k < n; ++k) {
            if (left.a[i][k] == 0) {
                continue;
            }

            int64_t ways = left.a[i][k];

            for (int j = 0; j < n; ++j) {
                if (right.a[k][j] == 0) {
                    continue;
                }

                result.a[i][j] =
                    (result.a[i][j] +
                     ways * right.a[k][j]) % MOD;
            }
        }
    }

    return result;
}

vector<int64_t> multiplyRow(
    const vector<int64_t>& row,
    const Matrix& matrix
) {
    int n = matrix.size();
    assert(static_cast<int>(row.size()) == n);

    vector<int64_t> result(n, 0);

    for (int i = 0; i < n; ++i) {
        if (row[i] == 0) {
            continue;
        }

        for (int j = 0; j < n; ++j) {
            result[j] =
                (result[j] + row[i] * matrix.a[i][j]) % MOD;
        }
    }

    return result;
}

vector<int64_t> advanceByPower(
    vector<int64_t> row,
    Matrix base,
    uint64_t steps
) {
    while (steps > 0) {
        if ((steps & 1ULL) != 0) {
            row = multiplyRow(row, base);
        }

        steps >>= 1;
        if (steps > 0) {
            base = multiply(base, base);
        }
    }

    return row;
}

int64_t countAvoiding(
    const ForbiddenAutomaton& automaton,
    uint64_t length
) {
    // Neu co mau rong, moi chuoi deu chua no.
    if (automaton.isBad(0)) {
        return 0;
    }

    int states = automaton.stateCount();

    // Nen tat ca cac trang thai khong bad.
    vector<int> id(states, -1);
    int safeCount = 0;

    for (int v = 0; v < states; ++v) {
        if (!automaton.isBad(v)) {
            id[v] = safeCount++;
        }
    }

    Matrix base(safeCount);

    for (int v = 0; v < states; ++v) {
        if (id[v] == -1) {
            continue;
        }

        for (int c = 0; c < automaton.alphabetSize(); ++c) {
            int u = automaton.transition(v, c);

            if (id[u] != -1) {
                // Tang theo moi ky tu, khong chi gan 1.
                base.a[id[v]][id[u]] =
                    (base.a[id[v]][id[u]] + 1) % MOD;
            }
        }
    }

    vector<int64_t> initial(safeCount, 0);
    initial[id[0]] = 1;

    vector<int64_t> finalWays =
        advanceByPower(initial, base, length);

    int64_t answer = 0;
    for (int64_t ways : finalWays) {
        answer = (answer + ways) % MOD;
    }

    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    uint64_t length;
    int sigma, q;
    if (!(cin >> length >> sigma >> q)) {
        return 0;
    }

    ForbiddenAutomaton automaton(sigma);

    for (int i = 0; i < q; ++i) {
        string pattern;
        cin >> pattern;
        automaton.addPattern(pattern);
    }

    automaton.build();
    cout << countAvoiding(automaton, length) << '\n';
}
~~~

### 9.3. Các chi tiết cần giữ khi chuyển sang đề khác

**Gốc có các chuyển đầy đủ.** Ký tự không bắt đầu mẫu nào đưa về gốc; nó vẫn là một lựa chọn hợp lệ.

**Failure link được tính trước khi dùng.** BFS đưa các trạng thái nông hơn ra trước. Với nút con u của v, chuyển của link[v] đã sẵn sàng để đặt link[u].

**bad được truyền trước khi chuyển sang ma trận.** Việc nén chỉ dựa vào đánh dấu đã hoàn tất. Chưa truyền hết bad mà đã tạo id có thể giữ lại trạng thái không hợp lệ.

**Không giữ tham chiếu qua việc thêm nút.** nodes.emplace_back có thể chuyển vector sang vùng mới; chỉ số nút vẫn ổn định theo thứ tự nhưng tham chiếu vào phần tử cũ thì không.

**Không thêm mẫu hoặc build lần hai.** Mảng go sau build có chuyển fallback; nó không còn là bảng cạnh trie thuần để chèn tiếp.

**Độ dài dùng uint64_t.** 10^18 không vừa int32. Các phép đếm modulo và tích ma trận dùng int64_t.

**Mỗi phép cộng tích đều lấy mod.** Với MOD = 10^9 + 7, hai toán hạng nằm trong [0, MOD − 1], nên một tích cộng một số dư vẫn vừa int64 có dấu. Không cộng K tích thô rồi mới mod khi chưa có chặn tràn.

**Tách hàm dựng automaton khỏi hàm đếm.** Có thể gọi countAvoiding cho các độ dài khác nhau trên cùng automaton. Tuy nhiên, bản mẫu sẽ xây lại và bình phương ma trận cho mỗi lần gọi; nó chưa lưu sẵn các lũy thừa cho nhiều truy vấn.

### 9.4. N = 0 và mẫu rỗng

Trong input mẫu, mọi mẫu không rỗng, nên:

~~~text
N = 0 -> đáp án 1
~~~

Không cần special-case ở main: vector khởi tạo giữ nguyên qua mũ 0 và tổng là 1.

Lớp automaton cũng có thể được gọi trực tiếp với addPattern(""). Nó đánh bad ở gốc. Khi ấy mọi chuỗi, kể cả chuỗi rỗng, chứa mẫu rỗng theo quy ước khớp thông thường; countAvoiding trả 0 ngay.

Định dạng >> trong bài mẫu không nhập được một token rỗng. Hỗ trợ của API và đặc tả input là hai việc riêng.

## 10. Chọn DP thường hay ma trận trước khi cài

Gọi:

~~~text
D = tổng độ dài các mẫu
S <= D + 1 = số nút trie/automaton
K <= S = số trạng thái không bad sau nén
σ = kích thước alphabet
~~~

Với cách lưu bảng chuyển dày:

~~~text
xây trie và automaton: O(D + Sσ)
tạo ma trận: O(Sσ + K²) gồm khởi tạo vùng chứa
DP theo độ dài: O(NSσ)
lũy thừa ma trận: O(K³ log(N + 1))
~~~

Bộ nhớ:

~~~text
automaton: O(Sσ)
DP hai lớp: O(S)
ma trận: O(K²), có thể đồng thời giữ vài ma trận khi nhân
~~~

Cùng một mô hình không có nghĩa lúc nào ma trận cũng nhanh hơn:

| Tình huống | Hướng ưu tiên xem xét |
|---|---|
| N vừa phải, S khá lớn | DP theo từng độ dài |
| N rất lớn, K nhỏ | Ma trận chuyển |
| N rất lớn, K cũng rất lớn | Cần tìm cấu trúc hoặc thuật toán khác |
| Nhiều truy vấn độ dài trên cùng automaton nhỏ | Có thể lưu A^(1), A^(2), A^(4), ... |
| Chỉ cần tồn tại một chuỗi | DP khả thi/đồ thị; không nhất thiết đếm |
| Cần in chuỗi dài N | Tổng công còn ít nhất theo độ dài output |

Ví dụ K = 61 và N <= 10^18 có khoảng 60 bit độ dài. Biểu thức K³ × 60 có cỡ 1,36 × 10^7 bộ ba chỉ số của phép nhân dày, chưa quy đổi thành số giây. Với K = 1 000, cùng phép tính tăng lên cỡ 6 × 10^10; đổi N sang kiểu lớn không làm ma trận hàng nghìn trạng thái trở nên phù hợp.

Nếu nén thêm các trạng thái không thể tới từ gốc qua chuyển an toàn, K có thể giảm. Bản mẫu chỉ bỏ bad, giữ cả trạng thái an toàn nhưng không thể tới; điều đó vẫn đúng vì hệ số của chúng không bao giờ nhận từ vector khởi tạo, nhưng có thể tốn thêm công.

Không gộp hai trạng thái chỉ vì chúng có cùng số cung ra hoặc cùng độ sâu. Muốn gộp, cần chứng minh các hậu tố tiếp diễn được chấp nhận và số lượng tương ứng đều được bảo toàn.

## 11. Khi phép chuyển phụ thuộc vị trí

Một ma trận A duy nhất chỉ hợp lệ nếu luật chuyển và trọng số lựa chọn giống nhau ở mọi bước.

Nếu tại vị trí t chỉ cho phép một tập ký tự Ct:

~~~text
dp_N = dp_0 × A_0 × A_1 × ... × A_(N-1)
~~~

Không được thay bằng một A đại diện rồi nâng mũ N.

### 11.1. Các điều kiện theo chu kỳ vị trí

Nếu tập cho phép lặp theo chu kỳ h:

~~~text
A_0, A_1, ..., A_(h-1), A_0, A_1, ...
~~~

Đặt ma trận một khối:

~~~text
B = A_0 × A_1 × ... × A_(h-1)
N = qh + r
~~~

Với vector hàng:

~~~text
dp_N = dp_0 × B^q × A_0 × ... × A_(r-1)
~~~

Thứ tự các ma trận trong B phải khớp thứ tự đọc ký tự. Không đảo thứ tự chỉ vì cùng kích thước.

Một phương án khác là thêm vị trí modulo h vào trạng thái. Khi đó phép chuyển một bước trở lại cố định, nhưng số trạng thái có thể nhân h; ma trận dày sẽ chịu hệ số bậc ba của kích thước mới.

### 11.2. Digit DP và cờ tight

Trong digit DP theo một cận số cụ thể, tập chữ số được phép ở trạng thái tight phụ thuộc chữ số của cận tại vị trí hiện tại. Không thể mặc định mọi bước dùng cùng ma trận.

Khi đã thoát tight, phần hậu tố có thể dùng một luật đồng nhất; đó có thể là nơi tận dụng ma trận nếu chiều dài còn lại lớn và các điều kiện khác phù hợp.

Cờ started cũng ảnh hưởng việc các số 0 đầu có được đưa vào automaton hay không. Nếu mẫu mô tả biểu diễn số không có số 0 đầu, đọc toàn bộ các số 0 đệm như ký tự thật có thể tạo những lần khớp không thuộc biểu diễn cần đếm.


## 12. Đếm chuỗi chứa ít nhất một mẫu

Nếu yêu cầu là chứa ít nhất một trong các mẫu, có thể dùng phần bù:

~~~text
tổng chuỗi dài N = σ^N

chứa ít nhất một mẫu
    = σ^N - số chuỗi tránh mọi mẫu
~~~

Lấy modulo:

~~~text
answer = (total - avoiding + MOD) % MOD
~~~

Công thức đếm hợp của các sự kiện “chứa Pi”, không cần cộng riêng số chuỗi chứa từng mẫu rồi dùng bao hàm–loại trừ. Các chuỗi chứa nhiều mẫu vẫn chỉ nằm một lần trong phần bù của tập tránh tất cả.

Ví dụ alphabet {a, b}, mẫu "bb", N = 3:

~~~text
total = 8
avoiding = 5
containing = 3
~~~

Ba chuỗi là "abb", "bba", "bbb".

Nếu bài kết hợp thêm điều kiện khác, “tổng” phải là số chuỗi thỏa các điều kiện khác ấy, không nhất thiết bằng σ^N. Chẳng hạn chỉ đếm số có tổng chữ số chia hết d thì phải tính tổng trong cùng miền số đó trước khi lấy phần bù.

### 12.1. Cờ đã gặp thay cho phần bù

Một mô hình trực tiếp là:

~~~text
dp[len][v][seen]
seen = đã có ít nhất một mẫu xuất hiện trong tiền tố
~~~

Khi đọc ký tự c tới u:

~~~text
newSeen = seen OR output[u]
~~~

Ở đây output[u] phải bao gồm kết quả qua failure link. Không loại các trạng thái có output, vì chúng chính là nơi yêu cầu bắt đầu được thỏa.

Nếu seen đã true, nó luôn true về sau. Trạng thái automaton v vẫn có thể thay đổi bình thường.

Cuối cùng chỉ cộng seen = true. Số trạng thái không quá 2S. Có thể dùng ma trận trên các cặp (v, seen) nếu tổng kích thước còn phù hợp.

Cờ seen khác với cờ “ký tự cuối vừa hoàn thành mẫu”. Chỉ dùng output của trạng thái cuối sẽ bỏ sót mẫu xuất hiện ở giữa rồi không còn là hậu tố.

## 13. Đếm đúng R lần xuất hiện

Nếu cần đếm tổng số lần xuất hiện của các mẫu, không đủ dùng một cờ boolean. Cần số mẫu kết thúc tại mỗi trạng thái, gồm mọi hậu tố:

~~~text
outCount[v] = terminalCount[v] + outCount[link[v]]
~~~

Tính trong BFS.

Quy định trước mẫu trùng được tính thế nào:

- Nếu các mẫu là những nội dung cần nhận diện, thường khử trùng trước để không nhân một lần xuất hiện vì cùng mẫu được nhập hai lần.
- Nếu mỗi dòng là một nhãn độc lập và đề yêu cầu đếm theo nhãn, có thể giữ terminalCount theo số nhãn.

Với các mẫu khác nhau "a", "aa", văn bản "aa" có:

~~~text
"a" ở vị trí 0
"a" ở vị trí 1
"aa" ở vị trí 0..1
~~~

Tổng là 3. Khi đọc ký tự thứ hai, có hai mẫu kết thúc cùng vị trí. Chỉ tăng bộ đếm 1 khi output true sẽ sai.

### 13.1. DP có chiều số lần

Định nghĩa:

~~~text
dp[len][v][r] = số chuỗi dài len,
                trạng thái v,
                đã có đúng r lần xuất hiện
~~~

Khi đọc c tới u:

~~~text
newR = r + outCount[u]
~~~

Nếu chỉ cần đúng R lần và số lần chỉ tăng, có thể bỏ chuyển khi newR > R. Các trạng thái còn lại có tối đa:

~~~text
S × (R + 1)
~~~

Khởi tạo r = 0 với các mẫu không rỗng. Cuối cùng cộng mọi v ở lớp r = R.

Đối với bài đếm **số vị trí có ít nhất một mẫu kết thúc**, trọng số tăng lại là 1 khi outCount[u] > 0. Đối với số lần xuất hiện tính từng mẫu, trọng số là outCount[u]. Phải chọn theo đơn vị mà đề hỏi.

### 13.2. Các lần xuất hiện chồng nhau

Với một mẫu "aba", văn bản "ababa" có hai lần xuất hiện tại:

~~~text
0..2
2..4
~~~

Sau một lần khớp, phải giữ hậu tố phù hợp để có thể khớp tiếp. Trong KMP, sau khi ghi nhận đủ m ký tự, có thể chuyển trạng thái về pi[m − 1] theo cách thiết kế máy. Không reset về 0 một cách tùy ý, vì sẽ mất chữ a ở ranh giới chồng nhau.

Aho–Corasick và các chuyển đầy đủ tự giữ thông tin hậu tố đó. Khi đếm số lần, dùng đầy đủ automaton, không loại các trạng thái hoàn thành mẫu như trong bài tránh mẫu.

Automaton từ prefix-function có thể lưu chuyển và số lần hoàn thành mẫu khi đọc một ký tự, phù hợp cho DP hoặc xử lý các khối văn bản được mô tả gọn. [CP-Algorithms — Prefix-function automaton](https://cp-algorithms.com/string/prefix-function.html).

### 13.3. Khi nâng số lần vào ma trận

Một cặp (v, r) là một trạng thái của máy tích. Ma trận có kích thước:

~~~text
K' <= S(R + 1)
~~~

Nâng mũ bằng nhân dày có chi phí O((K')³ log N). Chỉ thêm một chiều R nhỏ trong DP thường có thể chấp nhận được, nhưng trong ma trận nó nhân kích thước và tác động bậc ba. Phải đếm lại trước khi cài.

Nếu chỉ hỏi ít nhất R lần, có thể bão hòa:

~~~text
newR = min(R, r + outCount[u])
~~~

Trạng thái R biểu diễn “đã đủ từ R trở lên”. Không bão hòa như vậy khi bài cần đúng R, vì sẽ trộn các chuỗi vượt mức với các chuỗi có đúng số lần.

## 14. Tích automaton với điều kiện khác

Nguyên tắc chung:

~~~text
trạng thái DP = (trạng thái khớp mẫu, các ký ức hữu hạn khác)
~~~

Mỗi lần đọc một ký tự, cập nhật mọi thành phần.

### 14.1. Số dư

Nếu các ký tự là chữ số trong cơ số b và cần giá trị số modulo d:

~~~text
newRemainder = (oldRemainder × b + digit) % d
~~~

Nếu cần tổng chữ số modulo d:

~~~text
newRemainder = (oldRemainder + digit) % d
~~~

Hai công thức giải hai điều kiện khác nhau; không thay thế lẫn nhau.

Một trạng thái kết hợp có dạng (v, remainder), tối đa Sd trạng thái. Nếu còn phải tránh mẫu, bỏ chuyển khi trạng thái automaton mới có output cấm.

Đối với số không có số 0 đầu, điều kiện ở vị trí đầu khác phần còn lại. Có thể xử lý bước đầu riêng, hoặc thêm started theo đúng ngữ nghĩa biểu diễn. Không đưa chữ số 0 đệm vào mẫu một cách ngầm định.

### 14.2. Mặt nạ các mẫu đã xuất hiện

Với q mẫu cần đều xuất hiện ít nhất một lần, mỗi trạng thái có thể lưu:

~~~text
mask: bit i cho biết mẫu Pi đã từng xuất hiện
outMask[v]: các mẫu kết thúc ở v hoặc theo failure link
~~~

Chuyển:

~~~text
newMask = mask OR outMask[newState]
~~~

Đáp án yêu cầu mask = (1 << q) − 1. Các mẫu xuất hiện cùng vị trí có thể bật nhiều bit trong một lần chuyển.

Số trạng thái có thể tới:

~~~text
S × 2^q
~~~

Nếu q = 15 và S = 100, chặn này đã hơn ba triệu trạng thái. DP hoặc BFS trên máy tích cần cân nhắc, còn ma trận dày trên toàn bộ không khả thi. Không lấy riêng S nhỏ để kết luận bài dùng được lũy thừa ma trận.

### 14.3. Chẵn lẻ, số lượng ký tự và trạng thái ngoài

Các điều kiện như số a chẵn, số ký tự đặc biệt modulo d hoặc trạng thái của một DFA khác đều có thể thêm bằng tích.

Cách đánh số cặp đơn giản:

~~~text
id(v, r) = v × d + r
~~~

Với ba chiều, suy công thức theo cùng thứ tự và kiểm tra tích kích thước không tràn. Giữ một hàm encode/decode rõ ràng để tránh trộn chiều khi xây ma trận và lấy đáp án.

Một tiêu chuẩn thiết kế hữu ích là tự hỏi: biết trạng thái hiện tại, có cập nhật được mọi thành phần khi đọc một ký tự mà không nhìn lại tiền tố không? Nếu chưa, trạng thái còn thiếu thông tin.

## 15. Khôi phục chuỗi hợp lệ hoặc nhỏ nhất theo từ điển

Đếm bằng modulo không trực tiếp trả lời tồn tại. Số cách có thể dương nhưng chia hết MOD, làm số dư bằng 0. Vì vậy:

~~~text
count modulo MOD == 0
~~~

không đủ để kết luận không có nghiệm.

Nếu cần dựng một chuỗi dài N với N đủ nhỏ để xuất, có thể dùng DP khả thi:

~~~text
can[remaining][v] =
    có thể nối thêm remaining ký tự từ v
    để đạt điều kiện chấp nhận hay không
~~~

Khởi tạo can[0][v] theo điều kiện kết thúc. Với bài chỉ tránh mẫu, mọi trạng thái an toàn đều chấp nhận ở remaining = 0.

Muốn lấy từ điển nhỏ nhất:

1. Ở trạng thái hiện tại, thử ký tự theo thứ tự tăng.
2. Chỉ xét chuyển an toàn.
3. Chọn ký tự đầu tiên mà can[remaining − 1][newState] là true.
4. Cập nhật trạng thái và giảm remaining.
5. Lặp tới khi đủ độ dài.

Không chỉ chọn ký tự nhỏ nhất chưa tạo mẫu cấm ngay lúc này. Một lựa chọn có thể an toàn ở bước hiện tại nhưng dẫn vào một vùng không thể hoàn thành số ký tự còn lại.

Ví dụ alphabet {a, b}, cấm:

~~~text
"aa", "ab"
~~~

Với N = 2, chọn a ở đầu là an toàn tức thời nhưng không thể thêm ký tự nào. Có các đáp án "ba", "bb"; nhỏ nhất là "ba". DP khả thi cho biết phải bỏ lựa chọn a tại bước đầu.

Nếu N cỡ 10^18, chỉ việc xuất N ký tự đã vượt khả năng thông thường. Một bài có N rất lớn thường chỉ hỏi số lượng, giá trị tối ưu hoặc một mô tả nén; không thể dùng lũy thừa để loại bỏ chi phí output mà vẫn in đầy đủ chuỗi.

## 16. Đổi phép cộng, phép nhân để đổi loại DP

Khung ghép khối qua trạng thái trung gian còn dùng được với những đại lượng khác, miễn các phép toán có các tính chất phù hợp để nhân ma trận và lũy thừa.

| Mục tiêu | Gom các phương án | Nối hai khối | Không có cách | Khối rỗng cùng trạng thái |
|---|---|---|---|---|
| Đếm modulo | Cộng modulo | Nhân modulo | 0 | 1 |
| Tồn tại | OR | AND | false | true |
| Chi phí nhỏ nhất | min | Cộng chi phí | +∞ | 0 |
| Điểm lớn nhất | max | Cộng điểm | −∞ | 0 |

### 16.1. Ma trận min-plus

Nếu mỗi lựa chọn ký tự có một chi phí và cần chi phí nhỏ nhất của chuỗi dài đúng N:

~~~text
A[i][j] = chi phí nhỏ nhất trong các ký tự
          đưa i tới j qua chuyển hợp lệ
~~~

Ghép:

~~~text
C[i][j] = min_k (B[i][k] + D[k][j])
~~~

Ma trận đơn vị có 0 trên đường chéo, +∞ ngoài đường chéo. Không dùng 1 trên đường chéo như phép đếm.

Một ô có nhiều ký tự chuyển tới cùng đích thì lấy min chi phí, không cộng số ký tự. Nếu cần vừa tối ưu vừa đếm số cách tối ưu, phải lưu cặp (giá trị tốt nhất, số cách) với quy tắc gộp riêng.

Các phép cộng với INF cần kiểm tra trước để không tràn. Kích thước kiểu số phải đủ cho tổng chi phí của N bước; nếu N rất lớn, một chi phí cạnh nhỏ vẫn có thể tạo tổng vượt int64.

Liên hệ giữa ma trận min-plus và hành trình có đúng số bước được trình bày trong [CP-Algorithms — Fixed-length paths](https://cp-algorithms.com/graph/fixed_length_paths.html).

### 16.2. Phân biệt đếm chuỗi với đếm đường đi không nhãn

Trong automaton xác định, một chuỗi ký tự tạo đúng một hành trình trạng thái từ gốc. Ma trận có bội số ký tự đếm lại các lựa chọn nhãn đó.

Nếu máy là không xác định và một chuỗi có nhiều hành trình chấp nhận, phép đếm đường đi có thể đếm cùng chuỗi nhiều lần. Không áp dụng kết luận đếm chuỗi của DFA cho NFA mà bỏ qua tính mơ hồ; có thể cần chuyển sang trạng thái tập hoặc một mô hình chứng minh không trùng.

## 17. Đếm các độ dài từ 0 tới N

A^N chỉ đếm **đúng N bước**. Nếu cần tổng các độ dài 0..N, không cộng một vòng tự do vào mỗi trạng thái rồi lấy mũ N: cùng một chuỗi ngắn có thể được chèn các bước chờ ở nhiều vị trí và bị đếm nhiều lần.

Một cách dùng trạng thái cộng dồn. Gọi x_t là vector hàng đếm chuỗi dài t, f là vector cột đánh dấu trạng thái chấp nhận và:

~~~text
total_t = Σ (x_i × f) với i từ 0 đến t
~~~

Ta có:

~~~text
x_(t+1) = x_t × A
total_(t+1) = total_t + x_t × A × f
~~~

Dùng vector hàng mở rộng [x_t, total_t] với ma trận khối:

~~~text
B = [ A    A×f ]
    [ 0     1  ]
~~~

Khởi tạo total_0 = x_0 × f. Sau N bước, thành phần cuối là tổng cần tìm. Kích thước ma trận chỉ tăng thêm 1.

Với bài tránh mẫu, f có mọi phần tử bằng 1; cột A×f chính là tổng mỗi hàng của A. Với cấm bb và N = 3:

~~~text
số chuỗi từng độ dài: 1, 2, 3, 5
tổng từ 0 tới 3 = 11
~~~

Nếu đề chỉ tính độ dài 1..N, bỏ phần đóng góp của chuỗi rỗng. Các công thức này vẫn phải dùng đúng phép toán và thứ tự vector hàng đã chọn.

## 18. Thiết kế ca kiểm thử có chủ đích

Những kết quả sau là kỳ vọng để người học tự đối chiếu, không phải báo cáo đã chạy chương trình.

### 18.1. Bảng ca nhỏ cho bài tránh mẫu

| Alphabet | Mẫu cấm | N | Số chuỗi hợp lệ | Mục đích |
|---|---|---:|---:|---|
| {a, b} | Không có mẫu | 0 | 1 | Mũ 0, chuỗi rỗng |
| {a, b} | Không có mẫu | 3 | 8 | Gốc có nhiều lựa chọn cùng về gốc |
| {a, b} | "a" | 3 | 1 | Chỉ còn "bbb" |
| {a, b, c} | "a" | 3 | 8 | Một ô ma trận bằng 2 |
| {a, b} | "bb" | 1 | 2 | Mẫu dài hơn chuỗi |
| {a, b} | "bb" | 2 | 3 | Một chuyển bị loại |
| {a, b} | "bb" | 3 | 5 | Ví dụ xuyên suốt |
| {a, b} | "aa" | 3 | 5 | Không cho lịch sử vi phạm biến mất |
| {a, b} | "a", "b" | 0 | 1 | Mọi ký tự cấm nhưng chuỗi rỗng còn hợp lệ |
| {a, b} | "a", "b" | 1 | 0 | Ma trận an toàn không có chuyển |
| {a, b, c} | "b", "abc" | 2 | 4 | Truyền bad tới nút "ab" |
| {a, b} | "a", "aa" | 4 | 1 | Mẫu dài thừa không đổi tập bị cấm |
| {a} | "aa" | 1 | 1 | Alphabet một ký tự |
| {a} | "aa" | 2 | 0 | Không thể kéo dài sau giới hạn |

Với mẫu "aa", N = 3, chuỗi "aab" không hợp lệ dù trạng thái cuối có thể là gốc. Ca này nhắm lỗi chỉ lọc output khi kết thúc.

Với "b", "abc" trên alphabet ba ký tự và N = 2, mọi chuỗi hợp lệ chỉ dùng a, c:

~~~text
aa, ac, ca, cc
~~~

Mẫu abc chưa đủ độ dài để xuất hiện, nhưng nút ab trong trie vẫn cần nhận bad qua failure của b.

### 18.2. Các phép biến đổi giữ hoặc thay đổi đáp án có kiểm soát

- Đổi thứ tự nhập mẫu không đổi đáp án.
- Thêm một bản sao cùng mẫu cấm không đổi đáp án.
- Thêm mẫu cấm mới không thể làm tăng số chuỗi hợp lệ **trước khi lấy modulo**.
- Nếu đã cấm P, thêm một mẫu có chứa P không đổi tập chuỗi hợp lệ.
- Khi mọi mẫu đều dài hơn N, đáp án là σ^N.
- Đổi tên alphabet bằng một song ánh, đồng thời đổi tất cả mẫu, giữ nguyên số cách.
- Kết quả DP theo từng bước và kết quả ma trận phải trùng ở cùng N nhỏ.
- Với cùng ma trận, đi x bước rồi y bước phải giống đi x + y bước.

Không kiểm tra tính không tăng bằng cách so trực tiếp hai số dư modulo: số lượng nhỏ hơn vẫn có thể cho số dư lớn hơn. Với ca nhỏ có thể đếm nguyên để kiểm tra quan hệ đó.

### 18.3. Ca cho bit của số mũ và kích thước

Tự thử N ở các dạng:

~~~text
0, 1, 2, 3
2^k
2^k - 1
2^k + 1
~~~

Các số có nhiều bit 1 kiểm tra việc nhân vector ở nhiều bước; số là lũy thừa 2 kiểm tra việc bình phương đủ số lần.

N lớn nhất kiểm tra kiểu số và vòng lặp dịch bit, nhưng không cung cấp đáp án chuẩn bằng vét cạn. Khi không có mẫu cấm hoặc chỉ có một ký tự bị cấm, đáp án có công thức lũy thừa số để đối chiếu.

Với automaton nhiều trạng thái, kiểm tra việc ánh xạ id sau khi loại bad. Không được giả sử id mới luôn bằng chỉ số nút cũ.

## 19. Xây bộ đối chiếu cho N nhỏ

Với alphabet nhỏ và N nhỏ, liệt kê mọi chuỗi:

~~~text
generate(prefix):
    nếu |prefix| == N:
        kiểm tra từng mẫu bằng so đoạn trực tiếp
        nếu không mẫu nào xuất hiện:
            tăng đáp án
        kết thúc

    với mỗi ký tự c:
        generate(prefix + c)
~~~

Chỉ dùng cho quy mô như σ <= 3, N <= 8 hoặc giới hạn tương đương. Số chuỗi là σ^N nên tăng rất nhanh.

So ba kết quả:

1. Vét cạn bằng kiểm tra mẫu trực tiếp.
2. DP trên automaton theo từng độ dài.
3. Vector nhân lũy thừa ma trận.

Việc DP và ma trận trùng nhau chưa đủ nếu cả hai cùng dùng một bảng go hoặc cờ bad sai. Oracle trực tiếp giúp kiểm tra cả lớp automaton.

### 19.1. Đối chiếu trạng thái sau từng ký tự

Với một văn bản ngắn đã cho, có thể tính trạng thái kỳ vọng bằng cách:

1. Xét các hậu tố của tiền tố vừa đọc.
2. Tìm hậu tố dài nhất là tiền tố của một mẫu.
3. So với trạng thái mà go đã dẫn tới.
4. Kiểm tra có mẫu nào kết thúc đúng ở vị trí hiện tại để đối chiếu output/bad.

Đây là oracle chậm nhưng độc lập với failure link. Nó giúp tách lỗi xây máy khỏi lỗi DP hoặc nhân ma trận.

Đối với bài tránh mẫu, cần ghi cả cờ “đã từng vi phạm” khi mô phỏng văn bản. Một trạng thái hiện tại không có output chưa bảo đảm tiền tố trước đó chưa có mẫu cấm.

### 19.2. Kiểm tra phép nhân theo ý nghĩa một bước

Với vector nhỏ bất kỳ có các hệ số modulo hợp lệ, so:

~~~text
chuyển bằng vòng lặp trạng thái–ký tự
~~~

với:

~~~text
nhân vector với ma trận một bước
~~~

Hai cách phải bằng nhau. Ca không có mẫu cấm, alphabet ba ký tự đặc biệt hữu ích: automaton chỉ có gốc và A[0][0] phải bằng 3.

Tiếp theo kiểm tra:

~~~text
(row × A) × A = row × (A × A)
~~~

Một lỗi đảo chỉ số có thể vẫn cho đúng trên ma trận đối xứng của ví dụ cấm bb. Vì vậy cần thêm một automaton có ma trận không đối xứng khi tự kiểm thử.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đánh dấu nút kết thúc trực tiếp | Bỏ sót mẫu là hậu tố của trạng thái | Truyền output/bad qua failure |
| Coi cạnh trie thiếu là ký tự không hợp lệ | Đếm thiếu nhiều chuỗi | Hoàn tất bảng chuyển fallback |
| Chỉ lọc bad ở lớp cuối | Nhận chuỗi đã vi phạm rồi rời output | Bỏ mọi chuyển đi vào bad hoặc nhớ cờ vi phạm |
| Chỉ cộng đáp án tại gốc | Bỏ chuỗi hợp lệ kết thúc ở tiền tố mẫu | Cộng mọi trạng thái được chấp nhận |
| Gán A[i][j] = 1 | Mất bội số nhãn ký tự | Tăng theo từng ký tự hợp lệ |
| Trộn vector hàng và cột | Sai hướng truyền DP | Viết rõ next[j] = Σ current[i] A[i][j] |
| Cập nhật DP tại chỗ | Trộn nhiều độ dài | Dùng hai lớp |
| Khởi tạo mũ 0 bằng ma trận 0 | Mất chuỗi rỗng | Dùng I hoặc giữ vector ban đầu |
| Cấm cả trạng thái hoàn thành mẫu trong bài cần chứa mẫu | Loại đúng các chuỗi phải đếm | Dùng seen, số lần hoặc phần bù |
| Reset KMP về 0 sau khi khớp | Mất lần chồng nhau | Giữ hậu tố theo prefix-function |
| Dùng output bool để đếm số lần nhiều mẫu | Thiếu các mẫu cùng kết thúc | Dùng outCount theo đúng đơn vị |
| Lấy ma trận dày khi S rất lớn | TLE/MLE dù N chỉ có 60 bit | Tính K³ và K² trước |
| Tin các lũy thừa luôn thưa | Đánh giá thiếu công bình phương | Xét khả năng dày hóa |
| Dùng cùng A khi tập ký tự thay đổi theo vị trí | Mô hình sai luật chọn | Dùng tích theo vị trí hoặc khối tuần hoàn |
| Dùng số dư 0 để kết luận không có nghiệm | Có thể tồn tại số cách chia hết MOD | Dùng DP khả thi hoặc phép toán boolean |
| Chỉ tính số trạng thái automaton trước khi thêm mask/r | Bỏ sót tích kích thước | Đếm lại toàn bộ trạng thái DP |
| Thêm mẫu sau build vào bảng đã điền go | Nhầm fallback với cạnh trie | Chèn hết trước build hoặc xây lại |
| Cộng nhiều tích rồi mới mod không kiểm tra tràn | Sai số học | Chặn giá trị trung gian, mod đủ sớm |
| Lấy A^N cho yêu cầu độ dài <= N | Sai miền độ dài | Thêm trạng thái cộng dồn hoặc công thức tổng |

Khi kết quả chỉ sai ở một số mẫu có quan hệ hậu tố, kiểm tra bad và outCount trước. Khi sai ngay ở trường hợp không có mẫu, kiểm tra bội số ký tự, vector khởi tạo và hướng nhân trước.

## 21. Bài tập thực hành

### 21.1. Đề bài

**Bài 1 — Viết DP và ma trận.** Alphabet {a, b}, cấm "aa". Chọn các trạng thái an toàn, lập bảng go và ma trận theo vector hàng. Tính số chuỗi hợp lệ dài 0, 1, 2, 3.

**Bài 2 — Bội số lựa chọn.** Alphabet {a, b, c, d}, chỉ cấm mẫu "a". Sau khi loại bad, ma trận nhỏ nhất có kích thước bao nhiêu và giá trị gì? Tính đáp án N = 4. Giải thích vì sao một ô 0/1 không đủ.

**Bài 3 — Failure output.** Với mẫu "b" và "abc", xác định link và bad của trạng thái "ab". Nếu chỉ đánh terminal, chuỗi nào dài 2 có thể bị đếm nhầm? Có bao nhiêu chuỗi hợp lệ dài 2 trên {a, b, c}?

**Bài 4 — Chứa mẫu ở giữa.** Alphabet {a, b}, cần chứa ít nhất một "aa", N = 3. Tìm đáp án bằng phần bù và liệt kê các chuỗi. Vì sao chỉ xem output cuối của "aab" là sai?

**Bài 5 — Đếm lần xuất hiện.** Có hai mẫu "a" và "aa". Đếm tổng số lần xuất hiện trong văn bản "aaa", có tính chồng nhau và tính từng mẫu. Viết lượng tăng sau mỗi ký tự. Nếu chỉ dùng output bool thì được con số nào và sai ở đâu?

**Bài 6 — Tích trạng thái.** Automaton có S = 20 trạng thái, cần số dư modulo 7 và cờ seen hai giá trị. Cho chặn kích thước máy tích. Nếu dùng ma trận dày, kích thước ấy tác động thế nào so với ma trận chỉ có 20 trạng thái?

**Bài 7 — Greedy có khả thi.** Alphabet {a, b}, cấm "aa", "ab", cần chuỗi dài 2 nhỏ nhất. Mô tả can[remaining][state] và giải thích vì sao không chọn a ở đầu dù chưa có mẫu nào hoàn thành ngay sau ký tự đó.

**Bài 8 — Tổng các độ dài.** Với cấm bb trên {a, b}, đếm số chuỗi hợp lệ có độ dài từ 0 tới 3. Dùng bảng DP rồi xác định vector accept và cột A×accept của ma trận cộng dồn.

**Bài 9 — Bài chấm tự động.** Giải [CSES — Required Substring](https://cses.fi/problemset/task/1112). Đề dùng chữ A–Z và yêu cầu đếm chuỗi có chứa một mẫu. Chọn DP automaton phù hợp giới hạn của đề hoặc dùng phần bù. Không dùng nguyên ánh xạ a–z trong code mẫu.

**Bài 10 — Liên hệ ma trận với đồ thị.** Giải [CSES — Graph Paths I](https://cses.fi/problemset/task/1723/). Tập trạng thái được cho dưới dạng đồ thị và yêu cầu đúng một số bước; xác định vector khởi tạo, ma trận và trạng thái chấp nhận. Nếu có nhiều cung cùng hai đầu, chúng được thể hiện như thế nào trong phép đếm?

### 21.2. Phần tự đối chiếu

**Bài 1.**

Dùng trạng thái gốc và a:

~~~text
gốc: a -> a, b -> gốc
a:   a -> cấm, b -> gốc

A = [1 1]
    [1 0]
~~~

Theo thứ tự trạng thái [gốc, a], đáp án các độ dài 0..3 là 1, 2, 3, 5.

**Bài 2.**

Chỉ cần gốc an toàn hữu ích:

~~~text
A = [3]
đáp án N = 4: 3^4 = 81
~~~

Ba ký tự b, c, d là ba lựa chọn khác nhau cùng đưa về gốc. Gán 1 chỉ đếm được một thay vì ba lựa chọn mỗi vị trí.

**Bài 3.**

~~~text
link["ab"] = "b"
bad["ab"] = true
~~~

"ab" là một chuỗi có thể lọt qua nếu chỉ đánh terminal. Mọi chuỗi hợp lệ dài 2 chỉ dùng a, c, nên có 4: aa, ac, ca, cc.

**Bài 4.**

Tổng là 8, tránh aa là 5, nên chứa aa là 3:

~~~text
aaa, aab, baa
~~~

Đọc thêm b sau aa có thể đưa automaton về gốc, nhưng lần xuất hiện aa vẫn nằm ở hai ký tự đầu. Cần seen hoặc cấm mọi bước vi phạm khi dùng phần bù.

**Bài 5.**

~~~text
sau ký tự thứ 1: tăng 1, mẫu a
sau ký tự thứ 2: tăng 2, mẫu a và aa
sau ký tự thứ 3: tăng 2, mẫu a và aa

tổng = 5
~~~

output bool chỉ đếm 3 vị trí có mẫu kết thúc, không đếm đủ 5 cặp (mẫu, vị trí kết thúc).

**Bài 6.**

~~~text
K' <= 20 × 7 × 2 = 280
~~~

Tỉ lệ số ô ma trận so với K = 20 là 14² = 196. Tỉ lệ biểu thức công của nhân dày là 14³ = 2 744. Đây là so kích thước/bậc công, không phải thời gian đã đo.

**Bài 7.**

Sau khi chọn a, không thể chọn a hoặc b ở bước thứ hai vì cả hai tạo mẫu cấm. Sau khi chọn b, có thể chọn a. Do đó đáp án là "ba". Truy vấn can với remaining = 1 loại nhánh a trước khi greedy chốt ký tự đầu.

**Bài 8.**

~~~text
tổng = 1 + 2 + 3 + 5 = 11
accept = [1, 1]^T

A×accept = [2, 1]^T
~~~

Vector mở rộng ban đầu là [1, 0, 1], gồm dp_0 và total_0. Ma trận khối có A ở góc trên trái, cột [2, 1]^T ở góc trên phải, hàng dưới là [0, 0, 1].

**Bài 9.**

Đếm chứa ít nhất một lần, không phải đúng một lần. Có thể lấy 26^n trừ số chuỗi tránh mẫu, hoặc dùng cờ seen. Các lần chồng nhau không được làm một chuỗi bị đếm nhiều lần trong yêu cầu chỉ cần chứa. Đổi alphabet, đọc input và output đúng đề.

**Bài 10.**

Vector ban đầu có 1 ở nút 1, 0 ở nơi khác. Ma trận lưu số cung từ i tới j. Sau đúng k bước, lấy thành phần nút n. Mỗi cung song song là một lựa chọn nếu định nghĩa đường đi của đề phân biệt cung; cần cộng bội số vào ô thay vì gán một cờ có cạnh.

## 22. Tài liệu đọc thêm

- [CP-Algorithms — Aho–Corasick](https://cp-algorithms.com/string/aho_corasick.html): trạng thái hậu tố, failure link, output và ứng dụng tránh mẫu.
- [CP-Algorithms — Prefix-function automaton](https://cp-algorithms.com/string/prefix-function.html): xây máy từ một mẫu và xử lý chuyển theo khối.
- [CP-Algorithms — Binary exponentiation](https://cp-algorithms.com/algebra/binary-exp.html): lũy thừa của phép toán kết hợp và đếm hành trình.
- [CP-Algorithms — Fixed-length paths](https://cp-algorithms.com/graph/fixed_length_paths.html): ma trận đếm và min-plus cho đúng số bước.
- [CSES — Required Substring](https://cses.fi/problemset/task/1112): thực hành DP với điều kiện xuất hiện mẫu.
- [CSES — Graph Paths I](https://cses.fi/problemset/task/1723/): thực hành lũy thừa ma trận trên trạng thái hữu hạn.

Một lời giải tốt bắt đầu từ câu hỏi trạng thái phải nhớ gì và một bước đọc ký tự thay đổi nó thế nào. DP kiểm chứng ý nghĩa ấy theo từng độ dài; ma trận chỉ đóng gói cùng phép chuyển để ghép các khối lớn. Mỗi khi thêm cờ, số dư, số lần hoặc mặt nạ, cần tính lại số trạng thái và kiểm tra các điều kiện chấp nhận trước khi quyết định có nên nâng mũ hay không.
