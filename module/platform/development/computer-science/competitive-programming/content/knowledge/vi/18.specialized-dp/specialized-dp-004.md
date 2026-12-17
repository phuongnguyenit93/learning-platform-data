# Thiết kế digit DP với trạng thái giới hạn và chữ số dẫn đầu

Nếu cần đếm các số nguyên thỏa một điều kiện trên chữ số trong đoạn có cận tới `10^18`, duyệt từng số thường không khả thi. Tuy nhiên, mỗi số chỉ có vài chục chữ số, và nhiều tiền tố khác nhau để lại cùng một bài toán đếm phần đuôi.

**Digit DP** xây dựng các chữ số từ trái sang phải, lưu thông tin cần thiết của tiền tố và gộp những trạng thái có cùng khả năng hoàn thành. Hai thành phần thường quyết định tính đúng đắn là:

- `tight`: tiền tố hiện tại còn bằng tiền tố của cận trên hay đã nhỏ hơn.
- `started`: phần biểu diễn thật của số đã bắt đầu hay ta vẫn đang đặt các số 0 đệm ở đầu.

Chúng trả lời hai câu hỏi khác nhau. Một tiền tố có thể đã nhỏ hơn cận nhưng vẫn chưa bắt đầu số thật; cũng có thể số đã bắt đầu mà vẫn bị giới hạn bởi cận.

Bài học dùng một bài đếm có cả điều kiện tổng chữ số và điều kiện hai chữ số kề nhau để thiết kế trạng thái, chứng minh phép chuyển và xử lý rõ số `0`.

## 1. Từ đoạn [L,R] về một cận trên

Đặt:

\[
F(X)=\text{số lượng số hợp lệ }x\text{ với }0\le x\le X.
\]

Tính hợp lệ có thể quy định chỉ chấp nhận số dương. Khi đó `0` nằm trong miền được xét nhưng không được cộng vào kết quả.

Với `0≤L≤R`:

\[
\operatorname{answer}(L,R)=F(R)-F(L-1).
\]

Quy ước:

\[
F(X)=0\quad\text{khi }X<0.
\]

Nhờ đó, đoạn bắt đầu tại `0` không cần một công thức đếm riêng. Cần chọn kiểu số phù hợp để `L-1` khi `L=0` thực sự trở thành `-1`; nếu `L` là số không dấu, phép trừ có thể biến thành một giá trị rất lớn.

Việc trừ hai hàm đếm đúng vì mọi số không vượt `L-1` cũng nằm trong miền không vượt `R`, và cùng được đánh giá bằng một bộ điều kiện hợp lệ.

Phần còn lại chỉ cần xây dựng một hàm đếm không vượt `X` thật chắc chắn.

## 2. Biểu diễn mọi ứng viên bằng cùng số vị trí

Giả sử `X=273`, có `3` chữ số. Mỗi ứng viên từ `0` tới `273` được viết bằng đúng ba vị trí, thêm số 0 ở đầu khi cần:

```text
7   -> 007
30  -> 030
101 -> 101
273 -> 273
```

Mỗi số có đúng một cách đệm lên độ dài này. Nhờ đó, ta có thể luôn xử lý lần lượt các vị trí `0,1,2`, không phải mở một vòng riêng cho từng độ dài số.

So sánh hai dãy chữ số cùng độ dài từ trái sang phải cho đúng thứ tự số học. Khi tiền tố ứng viên đã nhỏ hơn tiền tố cận, mọi phần đuôi đều không thể làm số vượt cận. Khi hai tiền tố còn bằng nhau, chữ số tiếp theo vẫn bị giới hạn.

Các số 0 đệm chỉ giúp thống nhất độ dài. Chúng không nhất thiết là chữ số thật để kiểm tra những điều kiện như hai chữ số kề nhau hay số lần xuất hiện của chữ số `0`.

## 3. Bài toán mẫu

Cho `L`, `R` và số nguyên dương `D`. Đếm các số nguyên **dương** `x` trong đoạn `[L,R]` thỏa đồng thời:

1. Tổng các chữ số thập phân của `x` chia hết cho `D`.
2. Không có hai chữ số thập phân kề nhau bằng nhau.

Biểu diễn thập phân thật của số dương không có chữ số `0` ở đầu.

### Giới hạn

- `0 ≤ L ≤ R ≤ 10^18-1`.
- `1 ≤ D ≤ 100`.
- Không tính số `0` là một đáp án.
- Có thể có chữ số `0` ở bên trong hoặc cuối một số.

Ví dụ `10` và `101` không có cặp chữ số kề nhau bằng nhau, còn `11` và `100` thì có.

Điều kiện tổng chữ số khác với điều kiện chính số đó chia hết cho `D`. Chúng trùng nhau trong một vài trường hợp như chia hết cho `3`, nhưng không được dùng sự trùng hợp đó cho mọi `D`.

### Đầu vào và đầu ra

Đầu vào chứa `L R D`. In số lượng đáp án.

```text
Input
1 30 3

Output
10
```

Mười số phù hợp là:

\[
3,6,9,12,15,18,21,24,27,30.
\]

Tất cả có tổng chữ số chia hết cho `3` và không có hai chữ số kề bằng nhau.

Với đoạn `[0,0]`, đáp án là `0`, vì đề chỉ chấp nhận số dương.

## 4. Thiết kế trạng thái từ điều kiện của đề

Viết cận `X` thành dãy chữ số `digits[0..m-1]`. Ta định nghĩa hàm:

\[
G(pos,rem,prev,started,tight)
\]

là số cách điền phần còn lại, khi đã xử lý các vị trí trước `pos`.

| Thành phần | Ý nghĩa |
|---|---|
| `pos` | Vị trí chữ số tiếp theo, từ `0` tới `m` |
| `rem` | Tổng chữ số thật đã chọn, lấy modulo `D` |
| `prev` | Chữ số thật gần nhất; dùng `10` nếu chưa có |
| `started` | Đã gặp chữ số khác `0` để bắt đầu biểu diễn thật hay chưa |
| `tight` | Tiền tố đã chọn còn bằng tiền tố cùng độ dài của `X` hay không |

Trạng thái bắt đầu:

\[
G(0,0,10,false,true).
\]

Chưa có chữ số thật, tổng bằng `0`, và tiền tố rỗng bằng tiền tố rỗng của cận.

### Vì sao các thông tin này đủ?

- Tổng chữ số quá khứ chỉ cần phần dư để kiểm tra chia hết ở cuối.
- Điều kiện kề nhau chỉ cần chữ số thật gần nhất, không cần cả tiền tố.
- Việc có chữ số thật hay chưa quyết định số `0` tiếp theo là đệm hay thuộc số.
- Quan hệ bằng hoặc nhỏ hơn cận quyết định giới hạn chữ số tiếp theo.
- Vị trí cho biết còn bao nhiêu chữ số phải điền.

Hai tiền tố có cùng các thông tin trên có cùng tập lựa chọn phần đuôi và cùng kết quả kiểm tra, nên có thể dùng chung một kết quả DP.

### started và prev có phần thông tin trùng nhau

Trong thiết kế này, luôn giữ bất biến:

```text
started = false  => prev = 10 và rem = 0
started = true   => prev thuộc 0..9
```

Vì vậy có thể suy `started` từ `prev==10` và bỏ một chiều nếu muốn. Bài giữ riêng cờ để làm rõ xử lý số 0 dẫn đầu; những tổ hợp trạng thái không phù hợp bất biến sẽ không bao giờ được gọi.

## 5. Trạng thái giới hạn tight

Tại vị trí `pos`, đặt:

```text
upper = digits[pos] nếu tight = true
upper = 9           nếu tight = false
```

Chỉ thử chữ số `d` trong `0..upper`.

Sau khi chọn:

\[
nextTight=tight\ \text{AND}\ (d=digits[pos]).
\]

Ở đây `digits[pos]` trong công thức là giá trị chữ số của cận tại vị trí đó.

### Ba tình huống theo tiền tố

| Quan hệ trước khi chọn | Chữ số được chọn | Quan hệ sau khi chọn |
|---|---|---|
| Bằng cận | Bằng chữ số cận | Tiếp tục bằng, `tight=true` |
| Bằng cận | Nhỏ hơn chữ số cận | Đã nhỏ hơn, `tight=false` |
| Đã nhỏ hơn cận | Bất kỳ `0..9` | Vẫn nhỏ hơn, `tight=false` |

Không có nhánh lớn hơn cận khi đang `tight`, vì giới hạn `upper` đã loại nó.

### Ví dụ với cận 273

- Chọn chữ số đầu `2`: vẫn bị giới hạn; vị trí tiếp theo chỉ được tới `7`.
- Sau tiền tố `21`: đã nhỏ hơn `27`, nên chữ số cuối có thể là `9`, dù chữ số cuối của cận là `3`.
- Sau tiền tố `27`: chữ số cuối chỉ được trong `0..3`.
- Chọn chữ số đầu `0`: đã nhỏ hơn cận nhưng có thể vẫn chưa bắt đầu số thật.

Khi `tight=false`, nó không được tự trở lại `true` chỉ vì chữ số hiện tại trùng chữ số cận. Những khác biệt ở vị trí cao hơn đã quyết định số nhỏ hơn.

Vì thế công thức thiếu vế `tight AND`, như `nextTight=(d==digits[pos])`, là sai.

## 6. Chữ số 0 đệm và cờ started

Với cận có ba chữ số, ứng viên `7` được biểu diễn là `007`. Hai số `0` đầu không phải một cặp chữ số thật kề nhau của số `7`.

Nếu kiểm tra kề nhau ngay từ vị trí đầu, chương trình có thể loại `007` vì thấy `00`, làm mất số `7` dù nó hợp lệ.

Cách xử lý một chữ số `d`:

### Chưa bắt đầu và d = 0

Đây là số 0 đệm. Giữ:

```text
nextStarted = false
nextPrev = 10
nextRem = 0
```

Không kiểm tra trùng chữ số trước, vì chưa có chữ số thật nào. Tuy nhiên, vẫn phải cập nhật `tight` theo chữ số `0` vừa đặt: đệm ở đầu cũng là một phần của dãy chữ số đang so với cận.

### Chưa bắt đầu và d khác 0

Đây là chữ số thật đầu tiên:

```text
nextStarted = true
nextPrev = d
nextRem = d % D
```

Không có cặp kề trước đó để kiểm tra.

### Đã bắt đầu

Mọi chữ số tiếp theo, kể cả `0`, đều thuộc biểu diễn thật.

- Nếu `d==prev`, bỏ nhánh do vi phạm điều kiện kề nhau.
- Nếu khác, cập nhật `nextPrev=d` và `nextRem=(rem+d)%D`.

Vì thế `101` hợp lệ theo điều kiện kề nhau, còn `100` không hợp lệ vì hai số `0` cuối đều là chữ số thật.

### Một lỗi ngắn nhưng thay đổi mô hình

Không dùng điều kiện `d==0` đơn độc để bỏ qua chữ số. Chỉ bỏ qua khi **chưa bắt đầu và d bằng 0**.

Sau chữ số thật đầu tiên, số `0` có đầy đủ vai trò trong các điều kiện trên chữ số, dù nó cộng thêm `0` vào tổng.

## 7. Điều kiện kết thúc và số 0

Khi `pos=m`, mọi vị trí đã được điền. Với đề mẫu, một nhánh được tính là `1` nếu:

\[
started=true\quad\text{và}\quad rem=0.
\]

Ngược lại trả `0`.

Điều kiện không có hai chữ số kề bằng nhau đã được kiểm tra ngay khi thêm từng chữ số, nên không cần duyệt lại ở cuối.

### Nhánh toàn số 0

Dãy `00...0` là cách đệm của số `0`. Nó giữ `started=false` đến cuối và không được tính vì đề yêu cầu số dương.

Không có nhiều cách khác nhau bắt đầu số `0`: tại mỗi chữ số 0 trước khi bắt đầu, quy tắc luôn giữ trạng thái chưa bắt đầu. Toàn bộ đường này chỉ là một ứng viên, sau đó bị điều kiện cuối loại đi.

### Nếu đề khác cho phép số 0

Phải đánh giá số `0` theo định nghĩa của đề, không chỉ xóa điều kiện `started` một cách máy móc.

Trong riêng bộ điều kiện hiện tại, biểu diễn thật `"0"` có tổng chữ số `0`, không có hai chữ số kề nhau, nên số `0` sẽ hợp lệ với mọi `D>0` nếu được phép. Có thể cho nhánh chưa bắt đầu đóng góp `1` ở cuối.

Nhưng nếu đếm số chữ số `0`, biểu diễn `"0"` có một chữ số `0`, không phải không có chữ số nào. Những bài có điều kiện khác phải xử lý nhánh toàn 0 theo ý nghĩa đó.

## 8. Viết phép chuyển đầy đủ

Với trạng thái chưa kết thúc:

```text
answer = 0
upper = chữ số cận tại pos nếu tight, ngược lại là 9

với d từ 0 tới upper:
    nextTight = tight và d bằng chữ số cận tại pos

    nếu chưa started và d == 0:
        cộng G(pos+1, 0, 10, false, nextTight)
    ngược lại:
        nếu đã started và d == prev:
            bỏ chữ số này
        nextRem = (rem + d) mod D
        cộng G(pos+1, nextRem, d, true, nextTight)
```

Công thức chuyển không chọn một chữ số tốt nhất. Đây là bài **đếm**, nên cần cộng số cách của tất cả nhánh hợp lệ, không dùng `min` hay `max`.

Mỗi nhánh chọn một chữ số tại vị trí hiện tại và vị trí luôn tăng `1`. Đệ quy dừng sau nhiều nhất `m` bước, khác với một phép duyệt số nguyên tới `X`.

## 9. Lưu nhớ trạng thái nào?

Một cách thuận tiện là chỉ lưu khi `tight=false`.

Khi đã nhỏ hơn cận, các chữ số còn lại đều có miền `0..9`. Với cận có độ dài cố định và `D` cố định, số cách hoàn thành chỉ phụ thuộc:

\[
(pos,rem,prev,started).
\]

Nó không còn phụ thuộc nội dung chữ số của cận tại các vị trí sau.

Khi `tight=true`, kết quả vẫn phụ thuộc phần đuôi của cận. Mã sẽ tính trực tiếp các trạng thái này và dùng kết quả lưu nhớ cho các nhánh đã thoát giới hạn.

### Có thể lưu cả tight không?

Có, nếu đưa `tight` vào khóa và bảng chỉ dùng trong một lần đếm với cận cụ thể. Đây cũng là một thiết kế đúng.

Không được bỏ `tight` khỏi khóa rồi cho cả trạng thái tự do và còn giới hạn dùng chung một ô. Chúng có tập chữ số được thử khác nhau.

### Khi đổi cận từ R sang L-1

Chương trình mẫu tạo lại bảng nhớ cho mỗi lần gọi hàm đếm. Điều này giữ rõ độ dài, `D` và ý nghĩa vị trí của lần gọi hiện tại.

Nếu cố tái sử dụng bảng giữa các cận có độ dài khác nhau, cùng `pos` có thể biểu diễn số vị trí còn lại khác nhau. Ví dụ `pos=1` của cận hai chữ số còn một vị trí, nhưng của cận ba chữ số còn hai vị trí.

Có thể xây một cache dùng chung theo số chữ số còn lại và bộ tham số phù hợp, nhưng phải thiết kế khóa theo ý nghĩa đó. Bản hiện tại không dựa vào tối ưu dùng chung này.

## 10. Chương trình C++17 đầy đủ

```cpp
#include <cstddef>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

class DigitCounter {
private:
    int divisor;
    string digits;
    vector<long long> memo;

    size_t indexOf(int pos, int remainder,
                   int previous, bool started) const {
        return (((static_cast<size_t>(pos) * divisor + remainder)
                  * 11 + previous) * 2
                  + static_cast<size_t>(started));
    }

    long long dfs(int pos, int remainder,
                  int previous, bool started, bool tight) {
        if (pos == static_cast<int>(digits.size())) {
            return started && remainder == 0 ? 1LL : 0LL;
        }

        if (!tight) {
            long long saved = memo[indexOf(pos, remainder,
                                          previous, started)];
            if (saved != -1) {
                return saved;
            }
        }

        int boundDigit = digits[pos] - '0';
        int upper = tight ? boundDigit : 9;
        long long answer = 0;

        for (int digit = 0; digit <= upper; ++digit) {
            bool nextTight = tight && digit == boundDigit;

            if (!started && digit == 0) {
                answer += dfs(pos + 1, 0, 10, false, nextTight);
                continue;
            }

            if (started && digit == previous) {
                continue;
            }

            int nextRemainder = (remainder + digit) % divisor;
            answer += dfs(pos + 1, nextRemainder,
                          digit, true, nextTight);
        }

        if (!tight) {
            memo[indexOf(pos, remainder, previous, started)] = answer;
        }
        return answer;
    }

public:
    explicit DigitCounter(int d) : divisor(d) {}

    long long countUpTo(long long bound) {
        if (bound < 0) {
            return 0;
        }

        digits = to_string(bound);
        size_t states = (digits.size() + 1) * divisor * 11 * 2;
        memo.assign(states, -1);
        return dfs(0, 0, 10, false, true);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long left, right;
    int divisor;
    cin >> left >> right >> divisor;

    DigitCounter counter(divisor);
    long long throughRight = counter.countUpTo(right);
    long long beforeLeft = counter.countUpTo(left - 1);

    cout << throughRight - beforeLeft << '\n';
    return 0;
}
```

### Các chi tiết bảo toàn hợp đồng

- `divisor≥1`, nên phép modulo luôn hợp lệ.
- Cận âm được xử lý trước `to_string`, không đưa ký tự dấu trừ vào DFS.
- `previous=10` là trạng thái chưa có chữ số trước; bảng dành đủ `11` giá trị.
- `-1` dùng làm chưa tính vì mọi kết quả đếm hợp lệ đều không âm.
- Mỗi lần đổi cận tạo lại bảng nhớ, không để kết quả của cận trước đổi ý nghĩa.
- Biến `left` có dấu và nằm trong giới hạn đã cho, nên `left-1` tại `0` là `-1` hợp lệ.

Chương trình không cần lưu các số được đếm. Nó chỉ cộng số lượng các cách điền phần đuôi.

## 11. Giới hạn số và độ phức tạp

Gọi `m` là số chữ số của cận, `B=10` là cơ số.

Số tổ hợp trạng thái có cận thô theo:

\[
(m+1)\cdot D\cdot(B+1)\cdot2\cdot2.
\]

Hai hệ số `2` lần lượt cho `started` và `tight`. Nhiều tổ hợp không xuất hiện do bất biến, nhưng có thể dùng cận này để đánh giá.

Mỗi trạng thái thử tối đa `B` chữ số. Một cận thời gian là:

\[
O\bigl(mD(B+1)B\bigr),
\]

bỏ các hệ số cờ hằng số. Khi cơ số cố định bằng `10`, thường viết gọn `O(mD)` với hệ số chuyển theo chữ số được hiểu rõ.

Bảng nhớ trong mã không lưu chiều `tight`, nên bộ nhớ là:

\[
O\bigl(mD(B+1)\bigr),
\]

cùng ngăn xếp `O(m)`. Các trạng thái còn giới hạn chỉ theo tiền tố đúng của cận, không tạo ra một cây hàm mũ ngoài phần đã gộp.

Với `m≤18`, `D≤100`, bảng được cấp nhiều nhất:

\[
19\cdot100\cdot11\cdot2=41800
\]

ô `long long`, khoảng `334400` byte cho dữ liệu số, chưa kể quản lý container và ngăn xếp.

### Có tràn số đếm không?

Có tối đa `10^18` dãy chữ số độ dài `18`, kể cả dãy toàn `0`. Số cách hoàn thành của một trạng thái không vượt số phần đuôi có thể điền.

Vì vậy các số đếm của bài này nằm trong miền `long long`. Đáp án số dương không vượt số lượng số nguyên dương trong đoạn.

Nếu cận là một chuỗi dài hàng trăm chữ số, số trạng thái vẫn có thể vừa nhưng số cách không còn vừa 64 bit. Khi đó phải dùng số lớn hoặc phép modulo theo yêu cầu đề, và đánh giá lại cả thời gian theo độ dài chuỗi.

Không suy rằng digit DP luôn cần modulo hoặc luôn không cần modulo. Kiểu kết quả phải theo số lượng có thể đếm của bài cụ thể.

## 12. Chứng minh đếm đúng và không đếm trùng

### Mỗi đường đi biểu diễn đúng một ứng viên

Một đường từ gốc tới `pos=m` chọn đúng một chữ số cho mỗi vị trí. Nó tạo một dãy độ dài `m`, tương ứng duy nhất với một số nguyên sau khi bỏ các số 0 đệm.

Ngược lại, mỗi số không vượt cận có đúng một dãy đệm độ dài `m`, nên có đúng một đường lựa chọn chữ số tương ứng.

### Không có ứng viên vượt cận

Khi tiền tố còn bằng cận, chỉ chọn tới chữ số cận. Khi đã nhỏ hơn, mọi phần đuôi vẫn cho một số nhỏ hơn. Bất biến của `tight` bảo đảm mọi đường hoàn chỉnh không vượt `X`.

### Các điều kiện trên chữ số được duy trì

- `rem` luôn là phần dư tổng chữ số thật đã chọn.
- `prev` luôn là chữ số thật gần nhất nếu đã bắt đầu.
- Mọi cặp chữ số thật bằng nhau đều bị loại ngay khi thêm chữ số thứ hai.
- Các số 0 đệm không tạo chữ số trước hoặc cặp kề giả.

Tại cuối, điều kiện `started` loại số `0`, còn `rem=0` giữ đúng những số có tổng chia hết cho `D`.

### Memoization không làm mất cách

Hai tiền tố tới cùng trạng thái có số cách hoàn thành giống nhau. Lưu số cách hoàn thành không có nghĩa gộp chúng thành một số duy nhất: mỗi lời gọi từ một nhánh trước vẫn cộng toàn bộ số cách đó vào tổng của nhánh mình.

Các tiền tố khác nhau tạo những dãy hoàn chỉnh khác nhau. Việc dùng chung kết quả tính toán chỉ tránh tính lại phần đuôi, không xóa số lần đóng góp của các nhánh.

Cuối cùng, trừ `F(L-1)` khỏi `F(R)` loại đúng những số nhỏ hơn `L`, nên nhận đúng số đáp án trong đoạn.

## 13. Vì sao không chỉ giữ pos và tổng chữ số?

Một khóa nhớ phải chứa mọi thông tin còn ảnh hưởng cách hoàn thành.

### Thiếu tight

Một trạng thái ở tiền tố bằng cận có thể chỉ được thử các chữ số nhỏ; trạng thái tự do tại cùng vị trí được thử tới `9`. Chúng không có cùng tập phần đuôi.

### Thiếu prev

Hai tiền tố có cùng tổng chữ số modulo `D` nhưng kết thúc bằng các chữ số khác nhau sẽ cấm những chữ số tiếp theo khác nhau.

Với `D=1`, các tiền tố `12` và `13` đều có phần dư `0`, nhưng chữ số tiếp theo `2` chỉ bị cấm sau `12`, còn chữ số `3` chỉ bị cấm sau `13`.

### Thiếu started trong một biểu diễn không có sentinel tương đương

Số `0` ở một vị trí có thể là đệm hoặc chữ số thật. Nếu không lưu được sự khác biệt này bằng cờ hoặc một trạng thái tương đương, không biết có nên kiểm tra cặp kề và loại đường toàn 0 hay không.

### Lưu cả tổng thay vì phần dư có cần không?

Nếu đề chỉ hỏi tổng chia hết cho `D`, hai tổng có cùng phần dư là tương đương đối với mọi phần đuôi. Lưu toàn bộ tổng vẫn có thể đúng, nhưng giữ nhiều thông tin hơn cần thiết.

Nếu đề hỏi tổng đúng bằng `S`, chỉ lưu modulo một số tùy ý có thể làm mất thông tin. Phải đổi trạng thái theo yêu cầu thật của đề.

## 14. Thiết kế lại trạng thái cho những điều kiện khác

Digit DP là cách tổ chức, không phải một mẫu khóa cố định cho mọi bài.

| Điều kiện cần kiểm tra | Thông tin tiền tố có thể cần |
|---|---|
| Tổng chữ số chia hết cho D | Phần dư tổng chữ số |
| Giá trị số chia hết cho D | Phần dư của chính số đang xây |
| Có đúng K chữ số 0 thật | Số chữ số 0 đã xuất hiện và trạng thái bắt đầu |
| Không có hai chữ số kề bằng nhau | Chữ số thật trước đó |
| Dùng mỗi chữ số tối đa một lần | Mặt nạ các chữ số thật đã dùng |
| Có hoặc tránh một mẫu chữ số | Trạng thái khớp mẫu phù hợp |

Ví dụ nếu kiểm tra chính số chia hết cho `D`, phép cập nhật phần dư là:

\[
nextRem=(rem\cdot10+d)\bmod D,
\]

không phải `(rem+d)%D` của tổng chữ số.

Nếu theo dõi mặt nạ chữ số đã dùng, không đưa số `0` đệm vào mặt nạ. Nhưng khi đã bắt đầu, chữ số `0` thật phải được đánh dấu như các chữ số khác.

Mỗi chiều thêm vào nhân số trạng thái. Một bài đồng thời có phần dư số, tổng chữ số, mặt nạ và trạng thái mẫu có thể lớn hơn nhiều so với bài mẫu. Cần tính số trạng thái và số chuyển trước khi cài, thay vì thêm mọi thông tin nhìn có vẻ hữu ích.

## 15. Những lỗi cụ thể và ca làm lộ lỗi

### Cho tight trở lại true

Dùng `nextTight=(digit==boundDigit)` mà không giữ cờ cũ có thể làm một tiền tố đã nhỏ hơn bị ràng buộc lại ở vị trí sau.

Khi tự kiểm tra, dùng cận có các chữ số không đều như `273` hoặc `102` và so với vét cạn. Những cận toàn `9` không tạo đủ tình huống để kiểm tra lỗi này.

### Không cập nhật tight khi đặt số 0 đệm

Chọn chữ số đầu `0` với cận bắt đầu bằng `2` nghĩa là đã nhỏ hơn. Nếu vẫn giữ `tight=true`, các vị trí sau có thể bị chặn sai theo phần đuôi cận.

Cờ bắt đầu xử lý ý nghĩa chữ số, không thay thế cờ giới hạn.

### Kiểm tra cặp kề trên số 0 đệm

Ứng viên `7` dưới cận `100` được viết `007`; hai số 0 đệm không được làm nó bị loại. Những ca cận có nhiều chữ số nhưng đáp án có ít chữ số kiểm tra trực tiếp điều này.

### Bỏ qua mọi chữ số 0

Số `100` phải bị loại do `00` thật ở cuối, còn `101` không bị loại theo điều kiện kề nhau. Nếu bỏ qua số `0` sau khi bắt đầu, cả hai có thể bị đánh giá sai.

### Quên started ở điều kiện cuối

Vì tổng chữ số của dãy toàn 0 bằng `0`, chỉ kiểm tra phần dư sẽ nhận số `0`. Đề mẫu yêu cầu số dương, nên `[0,0]` phải trả `0`.

### Dùng sentinel prev = 0 cho chưa bắt đầu mà không có cách phân biệt

Chữ số `0` thật có thể là chữ số trước, ví dụ sau tiền tố `10`. Dùng cùng trạng thái cho “chưa có chữ số” và “chữ số trước là 0” làm điều kiện kề nhau nhập nhằng.

Có thể dùng `started` để phân biệt hoặc dùng sentinel `10` như mã. Cách tối ưu hóa phải giữ được thông tin tương đương.

### Quên xóa cache khi đổi độ dài cận

Một ô ở `pos` cố định không có cùng số vị trí còn lại giữa hai độ dài khác nhau. Đếm cả hai cận trong cùng chương trình là một ca cần kiểm tra, không chỉ chạy mỗi `F(R)` riêng.

### Nhầm tổng chữ số với giá trị số

Cập nhật `rem*10+d` giải điều kiện chia hết của giá trị số; cập nhật `rem+d` giải điều kiện tổng chữ số. Một ví dụ với `D=3` có thể không làm lộ lỗi vì hai điều kiện tương đương khi chia hết cho `3`.

Để phân biệt, dùng `D=2` và các số như `12`: tổng chữ số là `3` không chia hết cho `2`, dù chính số `12` là số chẵn.

### Đếm số chữ số như một số nguyên thập phân

Khi đọc cận dạng chuỗi, phải đổi ký tự bằng `digits[pos]-'0'`. So sánh một chữ số nguyên với mã ký tự trực tiếp sẽ không thực hiện giới hạn mong muốn.

## 16. Ca kiểm tra để tự đối chiếu

Mỗi hàng là một đầu vào độc lập của bài mẫu.

| L | R | D | Đáp án | Điều cần kiểm tra |
|---:|---:|---:|---:|---|
| 0 | 0 | 1 | 0 | Loại số 0 |
| 0 | 9 | 3 | 3 | Các số 3, 6, 9 |
| 1 | 9 | 1 | 9 | Không có cặp kề trong số một chữ số |
| 1 | 9 | 10 | 0 | Tổng nhỏ hơn D và khác 0 |
| 10 | 10 | 1 | 1 | Chữ số 0 thật được phép |
| 11 | 11 | 1 | 0 | Hai chữ số kề bằng nhau |
| 12 | 12 | 2 | 0 | Tổng chữ số khác điều kiện số chẵn |
| 10 | 12 | 3 | 1 | Chỉ số 12 phù hợp |
| 1 | 30 | 3 | 10 | Ví dụ đầy đủ |
| 0 | 20 | 1 | 19 | Chỉ loại 11 trong các số dương 1..20 |
| 0 | 100 | 3 | 30 | Loại 33, 66, 99 khỏi các bội dương của 3 dưới 100 |
| 100 | 100 | 1 | 0 | Cặp 00 thật ở cuối |
| 101 | 101 | 1 | 1 | Số 0 ở giữa không phải đệm |
| 98 | 102 | 1 | 3 | Nhận 98, 101, 102; loại 99 và 100 |

Những đoạn có `L=R` là cách kiểm tra tính hợp lệ của một số riêng qua đúng hàm đếm đoạn. Chúng đồng thời kiểm tra hiệu `F(R)-F(L-1)`.

Nên bổ sung các cận quanh lũy thừa của `10`, như `9,10,11`, `99,100,101`, vì độ dài biểu diễn và đường toàn số 0 đệm thay đổi tại các mốc đó.

### Bộ đối chiếu nhỏ

Có thể tự viết một hàm kiểm tra số nguyên dương:

1. Chuyển số thành chuỗi thập phân bình thường, không đệm số 0.
2. Cộng các chữ số.
3. Kiểm tra từng cặp ký tự liên tiếp có bằng nhau không.
4. Nhận nếu tổng chia hết cho `D` và không có cặp bằng nhau.

Trên đoạn nhỏ, duyệt từng số bằng hàm này rồi so với digit DP. Cách kiểm tra dựa trên biểu diễn thật giúp tránh sao chép chính lỗi xử lý đệm vào bộ đối chiếu.

Nên thử nhiều `D`, không chỉ `1` và `3`, cùng các đoạn bắt đầu tại `0`, các đoạn một số và các cận có chữ số `0` ở giữa.

Các bảng kết quả và cách đối chiếu được trình bày để tự kiểm tra bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một verdict AC từ hệ thống chấm.

## 17. Tính chất giúp kiểm tra thêm

### F không giảm theo cận

Nếu `X≤Y` thì mọi số hợp lệ không vượt `X` cũng không vượt `Y`, nên:

\[
F(X)\le F(Y).
\]

Một kết quả giảm khi cận tăng là dấu hiệu sai rõ ràng, nhưng kết quả không giảm chưa đủ chứng minh chương trình đúng.

### Hiệu hai cận liên tiếp

Với `X≥1`:

\[
F(X)-F(X-1)=
\begin{cases}
1,&X\text{ hợp lệ},\\
0,&X\text{ không hợp lệ}.
\end{cases}
\]

Đây là cách đối chiếu từng số nhỏ mà vẫn gọi đúng hai lần hàm đếm như bài đoạn.

### Tính cộng của các đoạn rời nhau

Với `L≤M<R`, số đáp án trong `[L,R]` bằng tổng số đáp án trong `[L,M]` và `[M+1,R]`.

Nếu tính riêng hai nửa rồi cộng không khớp, cần kiểm tra tính bao gồm đầu mút, cache giữa các lần gọi và cách tính `L-1`.

### Số lượng bị chặn bởi kích thước đoạn

Đáp án luôn không âm và không vượt `R-L+1`. Vì số `0` bị loại, đoạn `[0,R]` với `R≥0` còn có cận trên `R`.

Một lỗi số không dấu ở `L-1` có thể làm hỏng cả hiệu hai cận; không chuyển một kết quả âm sai thành số không dấu rồi coi đó là số đếm hợp lệ.

### Không thay D giữa chừng mà giữ cache

Kết quả của cùng `pos,rem,prev,started` phụ thuộc giá trị `D`, vì phép cập nhật phần dư và điều kiện cuối đều theo `D`. Nếu xử lý nhiều test có `D` khác nhau, tạo đối tượng hoặc bảng nhớ phù hợp cho từng test.

Các tính chất này bổ sung cho chứng minh trạng thái và phép chuyển. Chúng không thay thế việc kiểm tra cụ thể các số có chữ số lặp hoặc có số 0 ở đầu biểu diễn đệm.

## 18. Câu hỏi tự kiểm tra

### Câu 1: tight = false có nghĩa là chữ số hiện tại nhỏ hơn chữ số cận không?

**Gợi ý giải:** Không. Nó có nghĩa tiền tố trước đó đã nhỏ hơn cận. Chữ số hiện tại có thể lớn hơn chữ số cùng vị trí của cận mà số hoàn chỉnh vẫn nhỏ hơn, như `219<273`.

### Câu 2: Vì sao cần cập nhật tight ngay cả khi đang đặt số 0 đệm?

**Gợi ý giải:** Dãy đệm vẫn là biểu diễn dùng để so sánh với cận. Chọn `0` nhỏ hơn chữ số đầu cận đã quyết định quan hệ nhỏ hơn, dù số thật chưa bắt đầu.

### Câu 3: Có thể bỏ qua chữ số 0 ở mọi vị trí không?

**Gợi ý giải:** Không. Chỉ bỏ qua số 0 trước khi số thật bắt đầu. Trong `100`, hai số 0 cuối là chữ số thật và tạo cặp bị cấm; trong `101`, số 0 cũng là chữ số thật nhưng không trùng hai chữ số kề nó.

### Câu 4: Nhánh toàn 0 có được tính trong bài mẫu không?

**Gợi ý giải:** Không, vì đề đếm số dương. Ở cuối cần `started=true`. Nếu đề khác nhận số 0, phải kiểm tra ý nghĩa biểu diễn `"0"` theo các điều kiện của đề đó.

### Câu 5: Vì sao chỉ lưu rem của tổng mà không lưu tổng đầy đủ?

**Gợi ý giải:** Điều kiện cuối chỉ hỏi chia hết cho `D`; hai tổng cùng phần dư sẽ phản ứng giống nhau với mọi phần đuôi. Nếu đề hỏi tổng chính xác thì cần trạng thái khác.

### Câu 6: Có thể gộp trạng thái tight và không tight vào cùng ô nhớ không?

**Gợi ý giải:** Không khi không có thông tin phân biệt tương đương. Chúng cho phép các tập chữ số tiếp theo khác nhau. Mã chỉ lưu trạng thái tự do; một cách khác là lưu thêm chiều `tight` cho cận cố định.

### Câu 7: Vì sao cùng pos không đủ để tái dùng cache giữa cận hai chữ số và ba chữ số?

**Gợi ý giải:** Số chữ số còn lại khác nhau. Có thể thiết kế cache theo số vị trí còn lại, nhưng khóa theo `pos` của mã hiện tại có ý nghĩa trong một độ dài cận cụ thể và được khởi tạo lại.

### Câu 8: Nếu muốn đếm chính số chia hết cho D, có giữ phép chuyển rem + digit không?

**Gợi ý giải:** Không. Cần `nextRem=(rem*10+digit)%D`. Phép cộng chữ số chỉ theo dõi tổng chữ số, là một đại lượng khác.