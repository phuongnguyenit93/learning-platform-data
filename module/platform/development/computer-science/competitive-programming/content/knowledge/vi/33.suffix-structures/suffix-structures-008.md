# Kiểm tra sentinel, bảng chữ cái và chi phí bộ nhớ

Một thuật toán cấu trúc hậu tố có thể đúng về ý tưởng nhưng sai vì giả định âm thầm về ký tự kết thúc, miền mã ký tự hoặc kích thước vùng cấp phát. Nối ký tự '$' không tự bảo đảm nó không xuất hiện trong dữ liệu; đọc char vào chỉ số mảng có thể gặp giá trị âm; một cấu trúc O(n) vẫn có thể chiếm hàng trăm MiB khi mỗi trạng thái chứa cả bảng con.

Bài học tập trung vào ba việc cần chốt trước khi cài đặt:

- Sentinel và separator có ý nghĩa gì trong thuật toán đang dùng.
- Các phần tử dữ liệu được ánh xạ vào alphabet như thế nào.
- Những mảng, nút, cạnh và vùng tạm nào cùng tồn tại ở thời điểm bộ nhớ lớn nhất.

Ví dụ C++17 dựng suffix array cho một dãy byte bất kỳ trên môi trường byte 8 bit. Mã hóa bằng số nguyên giúp tách dữ liệu thật khỏi ký hiệu phụ, không cần đoán một ký tự “chắc không có trong input”.

## 1. Bắt đầu từ hợp đồng dữ liệu

Trước khi dùng cấu trúc hậu tố, ghi rõ:

~~~text
Đơn vị một phần tử:
    chữ a-z, byte, mã Unicode hay số nguyên?

Độ dài:
    n đếm những phần tử nào?
    n có bao gồm ký hiệu phụ không?

Thứ tự:
    dùng thứ tự mã số hay thứ tự riêng của đề?
    có cần giữ đúng thứ tự từ điển không?

Đầu vào:
    có khoảng trắng, xuống dòng hoặc byte NUL không?
    dữ liệu gồm một hay nhiều văn bản?

Cấu trúc:
    SA được xây trực tiếp trên hậu tố hay qua dịch vòng?
    API có tự thêm sentinel không?
    cấu trúc cuối có chứa hậu tố rỗng không?
~~~

Các câu hỏi này ảnh hưởng cả tính đúng và ngân sách. Độ dài một chuỗi UTF-8 theo byte không nhất thiết là số ký tự mà đề muốn xử lý. Hai byte khác nhau có thể là phần của cùng một mã ký tự; nếu đề đếm đơn vị khác byte, phải biểu diễn dữ liệu theo đơn vị ấy trước.

Không tự đổi hoa/thường, bỏ dấu hoặc chuẩn hóa văn bản khi đề không yêu cầu. Cấu trúc hậu tố chỉ phản ánh dãy phần tử đã đưa vào.

### 1.1. Ba miền chỉ số nên đặt tên riêng

Trong bài dùng:

~~~text
n: số phần tử dữ liệu gốc
m: số phần tử sau khi thêm sentinel
M: tổng độ dài sau ghép nhiều văn bản, nếu có
~~~

Với một văn bản và một sentinel:

~~~text
m = n + 1
~~~

Nếu code dùng cùng tên n trước và sau khi nối ký hiệu phụ, phải kiểm tra từng công thức độ dài hậu tố, vòng lặp và output. Một sai lệch 1 có thể làm đếm thêm các đoạn chứa sentinel hoặc đọc quá cuối.

Bản suffix array cuối của ví dụ chỉ giữ các vị trí bắt đầu 0..n − 1. Sentinel không được xem là một ký tự dữ liệu.

## 2. Sentinel, separator và giá trị “không tồn tại” khác nhau

### 2.1. Sentinel ở cuối văn bản

Sentinel là ký hiệu phụ được thêm để thuật toán nhận biết kết thúc theo một cách đã định.

Trong cách dựng suffix array bằng sắp các dịch vòng, bài dùng một sentinel:

~~~text
duy nhất
không có trong dữ liệu gốc
nhỏ hơn mọi phần tử dữ liệu
được đặt ở cuối
~~~

Nó làm thứ tự dịch vòng tương ứng với thứ tự hậu tố. Đây là một **điều kiện của phương pháp cụ thể**, không phải mọi cách xây suffix array đều cần người gọi nối sentinel.

### 2.2. Separator giữa các văn bản

Separator đánh dấu ranh giới giữa hai văn bản khi ghép chúng thành một dãy. Nó giúp các đoạn ứng viên không đi từ cuối văn bản này sang đầu văn bản khác mà bị tưởng là dữ liệu hợp lệ.

Có thể dùng nhiều separator khác nhau, cùng một separator kèm chặn ranh giới, hoặc một biểu diễn nhiều dãy không ghép vật lý. Phải xem thuật toán và ứng dụng yêu cầu gì.

Một separator giữa văn bản không tự đóng vai trò sentinel duy nhất nhỏ nhất ở cuối dãy. Nếu phương pháp dựng cần sentinel, vẫn phải bảo đảm điều kiện đó riêng.

### 2.3. Sentinel số cho liên kết thiếu

Trong SAM hoặc một mảng con, -1 có thể biểu diễn:

~~~text
không có trạng thái đích
không có suffix link
~~~

Đây là một giá trị chỉ số đặc biệt, không phải ký tự được thêm vào văn bản. Không dùng -1 làm chỉ số mảng, không đưa nó qua ánh xạ alphabet như dữ liệu bình thường.

Các số 0, -1 có thể mang nhiều vai trò khác nhau trong những cấu trúc khác nhau. Cần nêu rõ:

~~~text
mã ký tự sentinel = 0
id trạng thái gốc = 0
không có liên kết = -1
~~~

Cùng giá trị số không có nghĩa cùng loại đối tượng.

## 3. Vì sao sentinel nhỏ nhất giúp dịch vòng thành hậu tố?

Xét hai hậu tố của s. Nếu chúng khác nhau ở một phần tử trước khi một hậu tố kết thúc, phần tử ấy quyết định thứ tự; việc nối sentinel không thay đổi.

Nếu một hậu tố là tiền tố đúng của hậu tố kia, hậu tố ngắn hơn phải đứng trước. Sau khi nối sentinel nhỏ hơn mọi dữ liệu, tại nơi hậu tố ngắn kết thúc:

~~~text
hậu tố ngắn: sentinel
hậu tố dài:  một ký tự dữ liệu
~~~

So sánh cũng đặt hậu tố ngắn trước, đúng quy tắc từ điển.

Khi sắp dịch vòng của dãy đã nối sentinel, phép so gặp sentinel trước khi việc vòng lại có thể làm đảo thứ tự hậu tố. Sentinel duy nhất còn làm mọi dịch vòng khác nhau.

Hậu tố chỉ chứa sentinel đứng đầu. Loại phần tử ấy khỏi kết quả thì còn suffix array của dữ liệu gốc. Mối liên hệ này được dùng trong [CP-Algorithms — Suffix Array](https://cp-algorithms.com/string/suffix-array.html).

### 3.1. Duy nhất nhưng không nhỏ nhất vẫn có thể sai

Giả sử dữ liệu là "aa", chọn z làm ký hiệu cuối:

~~~text
aaz
~~~

Hai dịch vòng bắt đầu ở dữ liệu:

~~~text
vị trí 0: aaz
vị trí 1: aza
~~~

Thứ tự dịch vòng đặt 0 trước 1. Nhưng hậu tố thật "a" ở vị trí 1 phải đứng trước "aa" ở vị trí 0.

Vì vậy chỉ kiểm tra “z không có trong dữ liệu” chưa đủ cho cách dựng này.

### 3.2. Nhỏ nhất nhưng xuất hiện trong dữ liệu cũng không đủ

Nếu dữ liệu đã có ký hiệu được chọn làm sentinel, nó không còn duy nhất. Với dữ liệu chỉ gồm nhiều bản sao ký hiệu đó, các dịch vòng có thể hoàn toàn giống nhau.

Khi ấy không thể tự kết luận phần tử đầu của thứ tự là sentinel vừa thêm. Xóa phần tử đầu một cách máy móc có thể bỏ vị trí dữ liệu và giữ lại vị trí phụ.

Không chỉ thử sentinel có trùng ở một ca tình cờ vẫn đúng. Điều cần là một bất biến bảo đảm trên mọi input hợp lệ.

### 3.3. '$' chỉ là một ký hiệu minh họa

Nếu đề chỉ cho a–z và thứ tự mã môi trường đã biết, '$' thường được dùng thuận tiện trong ví dụ. Với byte tùy ý, dữ liệu có thể chứa chính '$' hoặc những mã nhỏ hơn nó.

Thay '$' bằng '#' hoặc một ký tự “hiếm” khác không giải quyết được vấn đề khi miền input vẫn cho phép nó. Có thể kiểm tra toàn dữ liệu để tìm ký tự trống nếu miền có chỗ, nhưng khi mọi byte đều có thể xuất hiện, không tồn tại byte ngoài miền để dành.

Cách đơn giản hơn là chuyển sang miền số nguyên rộng hơn.

## 4. Mã hóa dữ liệu để dành chỗ cho sentinel

### 4.1. Với alphabet a–z

~~~text
a -> 1
b -> 2
...
z -> 26
sentinel -> 0
~~~

Dùng mảng đếm có ít nhất 27 ô cho bước phân loại ký tự đầu tiên. Mọi ký tự gốc có mã dương, nên 0 vừa duy nhất vừa nhỏ nhất.

Nếu input có chữ hoa hoặc dấu câu, công thức ch − 'a' + 1 không còn được bảo đảm hợp lệ. Không dùng chung cài đặt mà bỏ kiểm tra đặc tả.

### 4.2. Với byte 8 bit

Mã hóa:

~~~text
byte x trong 0..255 -> int(x) + 1 trong 1..256
sentinel -> int 0
~~~

Cần kiểu đích chứa được 256. Lỗi dễ gặp là:

~~~cpp
// Sai neu x = 255:
// unsigned char code = x + 1;
~~~

Trên môi trường byte 8 bit, giá trị ấy không còn biểu diễn được trong unsigned char và chuyển về 0, gây va chạm với sentinel.

Dùng:

~~~cpp
int code = static_cast<int>(x) + 1;
~~~

và giữ dãy đã mã hóa bằng vector<int> hoặc một kiểu đủ rộng khác.

Ví dụ dữ liệu có các byte:

~~~text
00 FF 24 00
~~~

Trong hệ thập phân, 24 theo hex là 36. Dãy mã hóa là:

~~~text
1, 256, 37, 1, 0
~~~

Hai byte NUL thật được mã hóa thành 1. Chỉ ký hiệu phụ ở cuối có mã 0.

### 4.3. Char có dấu và chỉ số âm

Tính có dấu của char phụ thuộc môi trường. Một byte có bit cao có thể trở thành giá trị âm nếu đọc trực tiếp từ char rồi dùng làm chỉ số. [cppreference — Fundamental types](https://en.cppreference.com/cpp/language/types).

Nếu dữ liệu nằm trong std::string và muốn thứ tự theo byte không dấu:

~~~cpp
unsigned char byte = static_cast<unsigned char>(s[i]);
int code = static_cast<int>(byte) + 1;
~~~

Không viết count[s[i]] khi s[i] có thể âm. Mở rộng sang int sau khi đã có giá trị char âm không khôi phục thứ tự byte mong muốn.

Đây cũng là vấn đề của comparator chuẩn tự viết. Nếu một bên so theo byte không dấu còn bên khác so char có dấu, hai cách có thể cho suffix array khác nhau ở những mã >= 128.

### 4.4. Byte NUL trong string và chuỗi C

std::string quản lý độ dài riêng và có thể chứa ký tự NUL ở giữa nếu được xây/đọc với độ dài đúng. Những hàm dựa vào chuỗi C kết thúc bằng NUL như strlen hoặc một số cách dựng từ const char* lại dừng ở NUL đầu.

Ví dụ dãy ba byte a, NUL, b phải có độ dài 3. Nếu độ dài bị lấy thành 1 trước khi xây cấu trúc, việc ánh xạ sentinel phía sau không thể khôi phục phần dữ liệu đã bỏ.

Bản mẫu dùng vector<unsigned char> và input bằng mã hex để các byte đặc biệt hiển thị được. Đây là cách biểu diễn bài học, không phải yêu cầu mọi bài chuỗi phải chuyển input sang hex.

### 4.5. Số nguyên có thứ tự bất kỳ

Nếu dữ liệu là số nguyên lớn hoặc có số âm, nén tọa độ:

1. Sao chép các giá trị.
2. Sắp và loại trùng.
3. Mỗi giá trị được gán hạng tăng bắt đầu từ 1.
4. Thêm sentinel 0.

~~~text
-7, 10^9, -7, 3
    -> 1, 3, 1, 2, 0
~~~

Ánh xạ phải giữ:

~~~text
x = y <=> code(x) = code(y)
x < y <=> code(x) < code(y)
~~~

Nén theo thứ tự gặp lần đầu chỉ giữ quan hệ bằng nhau, không giữ thứ tự. Nếu gán 10^9 thành 1 và -7 thành 2 vì gặp trước, suffix array theo mã không còn là suffix array theo thứ tự số gốc.

Chi phí nén bằng sắp xếp là O(n log n), có thêm vùng bản sao và danh sách giá trị phân biệt. Cần tính cả bước này trong thời gian và bộ nhớ đỉnh.

## 5. Alphabet ban đầu khác với số lớp khi nhân đôi

Trong suffix array nhân đôi:

~~~text
lượt đầu: lớp theo từng ký hiệu
lượt sau: lớp theo các khối dài 2, 4, 8, ...
~~~

Dù alphabet gốc chỉ có hai ký tự, số lớp tương đương có thể tăng tới m. Vì vậy mảng count cho counting sort không thể luôn chỉ có σ ô ở mọi lượt.

Một phương án:

~~~text
lượt đầu cấp max(m, alphabetBound) ô đếm
các lượt sau dùng ít nhất số classes hiện tại
~~~

Trong code mẫu, count.assign(classes, 0) điều chỉnh miền đếm theo lớp hiện tại.

Không dùng “alphabet nhỏ” để kết luận mọi mảng của SA có kích thước nhỏ theo alphabet. Những mảng order, rank, class và chỉ số đếm lớp vẫn theo độ dài dãy.

Nếu dùng thư viện, đọc hợp đồng về miền phần tử và đối số upper. [AtCoder Library — String](https://atcoder.github.io/ac-library/production/document_en/string.html) cung cấp các overload cho dãy số nguyên; miền giá trị và độ phức tạp phụ thuộc overload được gọi. Không tự nối sentinel rồi giả định thư viện sẽ bỏ nó giống code tự viết.

## 6. Nối nhiều văn bản: quản lý cả ký hiệu lẫn ranh giới

Giả sử có q văn bản, tổng độ dài dữ liệu thật L. Một cách mã hóa rõ ràng:

~~~text
sentinel cuối toàn dãy: 0
separator riêng:       1..q
dữ liệu thật:          q+1 .. q+σ'
~~~

Ghép:

~~~text
S0, sep0, S1, sep1, ..., S(q-1), sep(q-1), sentinel
~~~

Mỗi separator có mã riêng, không xuất hiện trong dữ liệu và đều nhỏ hơn dữ liệu. Tổng độ dài:

~~~text
m = L + q + 1
~~~

Việc dùng separator riêng để tạo generalized suffix array được trình bày trong [tài liệu về generalized suffix array](https://par.cse.nsysu.edu.tw/resource/paper/2018/181210/An%20improved%20algorithm%20for%20the%20all-pairs%20suffix%E2%80%93prefix%20problem.pdf).

### 6.1. Vì sao separator riêng giúp LCP dừng đúng?

Hai hậu tố bắt đầu trong dữ liệu thật:

- Nếu thuộc cùng một văn bản nhưng khác vị trí, một hậu tố sẽ gặp ranh giới trước; nó so separator với dữ liệu thật.
- Nếu thuộc hai văn bản và cùng tới ranh giới, hai separator khác nhau.
- Vì separator không có trong dữ liệu, LCP không thể đi qua ranh giới như một phần khớp dữ liệu thật.

Điều này còn giúp thứ tự của những hậu tố đã kết thúc một văn bản giữ đúng quy tắc “ngắn hơn đứng trước” so với hậu tố còn dữ liệu.

Nếu dùng lại cùng một separator, hai hậu tố có thể cùng khớp separator rồi tiếp tục sang văn bản sau. Không coi LCP đó là độ dài một đoạn chung trong văn bản gốc mà không chặn.

Ví dụ:

~~~text
văn bản 0: "a"
văn bản 1: "a"
văn bản 2: "a"

ghép cùng '#':
a#a#a#
~~~

Hai hậu tố bắt đầu ở hai chữ a đầu có thể chung "a#a#" dài hơn độ dài một văn bản. LCP thô ấy không phải một đoạn hợp lệ nằm trong từng văn bản.

Dùng separator chung có thể là một lựa chọn hợp lệ trong thuật toán có xử lý ranh giới rõ ràng. Điều sai là dùng nó mà không có cơ chế phân biệt ý nghĩa LCP.

### 6.2. Giữ owner và số phần tử còn lại

Cho mỗi vị trí p của dãy ghép:

~~~text
owner[p] = id văn bản nếu p là dữ liệu thật
           -1 nếu p là separator/sentinel

remaining[p] = số phần tử dữ liệu thật từ p tới cuối văn bản
~~~

Một ứng viên bắt đầu ở p chỉ được dài tối đa remaining[p]. Nếu so hai vị trí p, t, độ dài khớp hợp lệ không được vượt:

~~~text
min(rawLcp, remaining[p], remaining[t])
~~~

Các mảng này cũng dùng để lọc theo nguồn văn bản, khôi phục vị trí cục bộ và loại các hậu tố chỉ bắt đầu bằng ký hiệu phụ.

Không chỉ kiểm tra vị trí bắt đầu hợp lệ. Một đoạn bắt đầu đúng trong văn bản vẫn có thể vượt qua separator nếu độ dài không bị giới hạn.

### 6.3. Không đếm mọi đoạn của dãy ghép như dữ liệu gốc

Văn bản "ab" và "cd" có các nội dung hợp lệ:

~~~text
a, ab, b, c, cd, d
~~~

Hợp có 6 nội dung. Nối trần thành "abcd" rồi dùng công thức đếm một văn bản cho 10 nội dung, bao gồm bc, abc và các đoạn qua biên không thuộc văn bản nào.

Thêm separator nhưng vẫn áp công thức cho toàn dãy ghép cũng đếm những đoạn chứa separator. Cần dùng độ dài hợp lệ theo từng hậu tố và LCP hợp lệ giữa các hậu tố được giữ.

Nếu bỏ các hậu tố khỏi một SA tổng quát, LCP giữa hai phần tử **còn lại** không nhất thiết là ô LCP cũ tại một đầu. Phải lấy cực tiểu LCP trên đoạn hạng nằm giữa hoặc tính lại theo quy tắc ứng dụng. Với các separator nhỏ hơn mọi dữ liệu, các hậu tố bắt đầu bằng ký hiệu phụ nằm trước khối hậu tố dữ liệu; nhưng các phép lọc tiếp theo theo owner vẫn có thể bỏ phần tử ở giữa.


## 7. Cài đặt C++17 cho dãy byte bất kỳ

### 7.1. Định dạng bài mẫu

Môi trường dùng byte 8 bit. Input:

~~~text
n
b0 b1 ... b(n-1)
~~~

Trong đó:

~~~text
0 <= n <= 1 000 000
mỗi bi viết bằng hệ 16, giá trị 00..FF
~~~

Output:

~~~text
SA các vị trí hậu tố theo thứ tự
LCP các độ dài theo quy ước của bài
~~~

Chỉ số bắt đầu từ 0. SA không chứa hậu tố sentinel hoặc hậu tố rỗng.

LCP có n phần tử:

~~~text
lcp[0] = 0
lcp[r] = LCP của hậu tố sa[r-1] và sa[r], r >= 1
~~~

Với n = 0, in hai nhãn SA và LCP, không có phần tử theo sau.

Input hex giúp nhìn thấy NUL, '$' và các byte bit cao. Trên bài cho chuỗi chữ thường, có thể đọc string rồi chuyển từng phần tử qua unsigned char; giữ nguyên ý nghĩa mã hóa.

### 7.2. Mã nguồn đầy đủ

~~~cpp
#include <algorithm>
#include <cassert>
#include <climits>
#include <iostream>
#include <limits>
#include <utility>
#include <vector>
using namespace std;

static_assert(CHAR_BIT == 8, "The sample uses 8-bit bytes.");
static_assert(numeric_limits<int>::max() >= 2000003,
              "The sample needs a sufficiently wide int.");

// encoded khong rong, ket thuc bang 0 duy nhat.
// Moi phan tu truoc do nam trong [1, alphabetSize-1].
// Gioi han bai mau: encoded.size() <= 1 000 001.
vector<int> suffixArrayWithZero(
    const vector<int>& encoded,
    int alphabetSize
) {
    int m = static_cast<int>(encoded.size());

    assert(m >= 1);
    assert(encoded.back() == 0);
    assert(alphabetSize >= 1);

    for (int i = 0; i + 1 < m; ++i) {
        assert(1 <= encoded[i] && encoded[i] < alphabetSize);
    }

    vector<int> order(m);
    vector<int> cls(m);
    vector<int> count(max(m, alphabetSize), 0);

    for (int code : encoded) {
        ++count[code];
    }
    for (int i = 1; i < static_cast<int>(count.size()); ++i) {
        count[i] += count[i - 1];
    }
    for (int i = m - 1; i >= 0; --i) {
        order[--count[encoded[i]]] = i;
    }

    int classes = 1;
    cls[order[0]] = 0;

    for (int i = 1; i < m; ++i) {
        if (encoded[order[i]] != encoded[order[i - 1]]) {
            ++classes;
        }
        cls[order[i]] = classes - 1;
    }

    vector<int> shifted(m);
    vector<int> nextClass(m);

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
        for (int c = 1; c < classes; ++c) {
            count[c] += count[c - 1];
        }
        for (int i = m - 1; i >= 0; --i) {
            int position = shifted[i];
            order[--count[cls[position]]] = position;
        }

        int newClasses = 1;
        nextClass[order[0]] = 0;

        for (int i = 1; i < m; ++i) {
            int current = order[i];
            int previous = order[i - 1];

            pair<int, int> a = {
                cls[current],
                cls[(current + length) % m]
            };
            pair<int, int> b = {
                cls[previous],
                cls[(previous + length) % m]
            };

            if (a != b) {
                ++newClasses;
            }
            nextClass[current] = newClasses - 1;
        }

        cls.swap(nextClass);
        classes = newClasses;
    }

    assert(order[0] == m - 1);

    // O(m) dich chi so trong mang ket qua; khong co lien ket
    // noi bo nao dung vi tri trong order lam id nut.
    order.erase(order.begin());

    return order;
}

vector<int> buildByteSuffixArray(
    const vector<unsigned char>& bytes
) {
    int n = static_cast<int>(bytes.size());
    vector<int> encoded(n + 1, 0);

    for (int i = 0; i < n; ++i) {
        encoded[i] = static_cast<int>(bytes[i]) + 1;
    }

    return suffixArrayWithZero(encoded, 257);
}

vector<int> buildByteLcp(
    const vector<unsigned char>& bytes,
    const vector<int>& sa
) {
    int n = static_cast<int>(bytes.size());
    assert(static_cast<int>(sa.size()) == n);

    vector<int> rank(n);
    vector<int> lcp(n, 0);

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
               bytes[i + matched] == bytes[j + matched]) {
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

    int n;
    if (!(cin >> n) || n < 0 || n > 1000000) {
        return 0;
    }

    vector<unsigned char> bytes(n);

    for (int i = 0; i < n; ++i) {
        int value;
        if (!(cin >> hex >> value) || value < 0 || value > 255) {
            return 0;
        }
        bytes[i] = static_cast<unsigned char>(value);
    }

    vector<int> sa = buildByteSuffixArray(bytes);
    vector<int> lcp = buildByteLcp(bytes, sa);

    cout << "SA";
    for (int position : sa) {
        cout << ' ' << position;
    }
    cout << '\n';

    cout << "LCP";
    for (int length : lcp) {
        cout << ' ' << length;
    }
    cout << '\n';
}
~~~

Ví dụ input:

~~~text
4
00 FF 24 00
~~~

Output kỳ vọng:

~~~text
SA 3 0 2 1
LCP 0 1 0 0
~~~

Hai hậu tố bắt đầu bằng NUL là:

~~~text
vị trí 3: [00]
vị trí 0: [00, FF, 24, 00]
~~~

Hậu tố ngắn đứng trước và LCP của chúng bằng 1. Sau đó tới hậu tố bắt đầu 24, rồi FF.

### 7.3. Những bảo đảm của mã hóa

- encoded có m = n + 1 phần tử.
- Mọi phần tử dữ liệu nằm trong 1..256.
- Chỉ encoded[n] bằng 0.
- Thứ tự số của byte gốc được giữ.
- count ở lượt đầu có ô cho cả 256.
- Các lượt sau đếm theo classes, có thể lên tới m.
- Sau dựng, order[0] là n và được bỏ.
- LCP đọc bytes gốc với hai điều kiện biên, không so qua sentinel.

Hàm suffixArrayWithZero nhận dãy **đã có sentinel**. Hàm buildByteSuffixArray tự thêm sentinel rồi gọi nó. Không gọi một wrapper tự thêm sentinel lên một dãy mà người gọi cũng đã thêm ký hiệu phụ nhưng lại tưởng cả hai đều sẽ bị bỏ.

Các assert ghi hợp đồng của hàm nội bộ. Chúng có thể bị loại khi biên dịch với NDEBUG; độ đúng vẫn dựa vào wrapper và giới hạn input. Nếu biến hàm nội bộ thành API nhận dữ liệu tùy ý, cần quy định cách báo dữ liệu không hợp lệ trước khi truy cập mảng.

### 7.4. Vì sao có modulo m khi so lớp?

Trong bước nhân đôi, code đang sắp **dịch vòng của dãy encoded**:

~~~text
(cls[position], cls[(position + length) % m])
~~~

Modulo m đúng cho phần dựng ấy. Nó không có nghĩa ứng dụng sau được coi văn bản gốc là vòng tròn.

Sau khi loại sentinel, LCP của hậu tố gốc dùng biên n và không modulo. Thêm modulo vào vòng so LCP sẽ khiến nó khớp xuyên cuối hoặc có thể lặp mãi trên chuỗi toàn cùng ký tự.

Phải phân biệt toán học của bước dựng với ý nghĩa của dữ liệu cuối.

### 7.5. Vì sao erase đầu mảng kết quả được dùng ở đây?

order là danh sách các vị trí dữ liệu, không phải một pool nút mà các cạnh trỏ tới **ô thứ i của order**. Dịch các phần tử khi bỏ ô đầu chỉ thay cách chứa danh sách kết quả; các giá trị còn lại vẫn là vị trí văn bản gốc.

Điều đó khác với xóa một phần tử ở giữa vector<Node> trong SAM hoặc trie, nơi các liên kết đang giữ id theo vị trí vector. Với pool, dịch ô có thể làm mọi id phía sau sai đối tượng.

Cũng có thể giữ sentinel rồi trả một view bắt đầu từ phần tử thứ hai. Khi đó cần quản lý vòng đời và quy ước độ dài riêng. Bản mẫu bỏ trực tiếp để giao diện cuối đơn giản.

### 7.6. Độ phức tạp

Với byte alphabet cố định:

~~~text
mã hóa: O(n)
dựng SA: O(n log(n + 1))
bỏ sentinel: O(n)
LCP: O(n)
bộ nhớ phụ: O(n)
~~~

Lượt đầu count có max(m, 257) ô. Nếu dùng alphabetSize cực lớn cho dữ liệu số nguyên chưa nén, chi phí khởi tạo count có thể phụ thuộc miền mã lớn ấy; không còn chỉ theo số phần tử n.

Với overload thư viện có hợp đồng khác, xem đúng tài liệu. Một API tự xây trực tiếp hậu tố có thể không cần người gọi cung cấp sentinel.

## 8. Đếm bộ nhớ theo từng giai đoạn của bản SA

Big-O O(n) không nói có ba, sáu hay mười mảng số nguyên cùng sống. Trước khi nộp, lập bảng của code thật.

Giả sử:

~~~text
n >= 256
m = n + 1
sizeof(int) = 4 byte
sizeof(unsigned char) = 1 byte
capacity của các vector trực tiếp khởi tạo được xem theo
mốc số phần tử cần, rồi kiểm tra thực tế khi sát giới hạn
~~~

### 8.1. Giai đoạn dựng suffix array

Các mảng int đang sống:

~~~text
encoded
order
cls
count
shifted
nextClass
~~~

Mỗi mảng có mốc m ô. count có thể đổi size theo classes nhưng vùng capacity đã cấp không tự giảm theo assign.

Mốc phần tử:

~~~text
6 × 4m + n
= 25n + 24 byte
~~~

n byte là bytes gốc còn sống. Với n = 1 000 000:

~~~text
25 000 024 byte ≈ 23,84 MiB
~~~

Đây là phép đếm phần tử của các vùng nêu trên, không phải báo cáo đo tiến trình. Các đối tượng vector, bộ cấp phát, runtime và input/output còn có phần phụ.

### 8.2. Giai đoạn LCP

Sau khi hàm dựng SA trở về, encoded và các mảng tạm nội bộ đã kết thúc vòng đời. Còn:

~~~text
bytes: n byte
sa:    capacity còn có thể là n + 1 số int
rank:  n số int
lcp:   n số int
~~~

Mốc:

~~~text
n + 4(n + 1) + 4n + 4n
= 13n + 4 byte
~~~

Ở n = 1 000 000, khoảng 12,40 MiB.

Không cộng mọi mảng của mọi giai đoạn nếu chúng không cùng tồn tại. Ngược lại, nếu đổi code để giữ các mảng class làm thông tin truy vấn, chúng vẫn sống và phải cộng tiếp.

Trả vector order theo giá trị không đòi sao chép toàn bộ phần tử trong mẫu: vector có thể được chuyển quyền sở hữu vùng hoặc lược bỏ thao tác trả đối tượng. Nhưng một đoạn code chủ động gán bản sao ở nơi khác vẫn tạo vùng thứ hai; tính theo các thao tác thật.

### 8.3. Nếu tạo thêm một bản sao dữ liệu

Các thay đổi nhỏ có thể tăng đỉnh:

~~~cpp
// Tao mot ban sao day du cua day:
// auto backup = encoded;
~~~

Hoặc truyền vector<int> encoded theo giá trị thay vì const reference khi gọi hàm. Một bản sao m phần tử int ở n một triệu tăng khoảng 4 triệu byte.

Giữ mọi phiên bản lớp c của từng lượt nhân đôi để so đoạn có thể cần O(n log n) ô, thay vì hai mảng cls/nextClass được luân phiên. Không dùng ngân sách của bản xây SA O(n) cho bản còn giữ lịch sử toàn bộ các lớp.

### 8.4. Hàng đợi, stack và output

Ứng dụng có thể cần thêm:

- Deque cực tiểu cửa sổ trên LCP.
- Stack xử lý các khoảng LCP.
- Mảng owner, remaining cho nhiều văn bản.
- Danh sách vị trí xuất hiện.
- Chuỗi đáp án hoặc buffer output.

Nếu chỉ cần in một con số, không cần giữ mọi nội dung chuỗi con. Nếu chỉ cần in một đoạn, giữ start, length và lấy dữ liệu một lần thay vì sao chép các ứng viên ở mỗi bước.

Mảng cục bộ rất lớn đặt trên stack có thể gây lỗi ngay cả khi tổng giới hạn bộ nhớ còn đủ. Vector giữ phần tử ở vùng động, nhưng stack của hàm đệ quy vẫn là một chi phí riêng.

## 9. RMQ và các bảng phụ có thể chi phối bộ nhớ

LCP giữa hai hậu tố có hạng a < b được lấy bằng:

~~~text
min(lcp[a+1..b])
~~~

Nếu cần nhiều truy vấn, có thể xây sparse table. Mỗi mức lưu khoảng độ dài 1, 2, 4, ...; số mức là:

~~~text
floor(log2 n) + 1
~~~

### 9.1. Ví dụ n = 1 000 000

Có 20 mức, từ 0 tới 19.

Nếu mỗi mức cấp n int:

~~~text
20 × 1 000 000 × 4
= 80 000 000 byte
≈ 76,29 MiB
~~~

Nếu mỗi mức chỉ giữ các vị trí bắt đầu khoảng còn vừa:

~~~text
số ô = Σ (n - 2^k + 1), k từ 0 tới 19
      = 18 951 445

byte = 75 805 780
≈ 72,29 MiB
~~~

Số ô không giảm xuống O(n) chỉ vì vài ô cuối mỗi mức được bỏ.

Nếu còn giữ sa, rank, lcp, bảng log int và bytes gốc, bản hình chữ nhật có mốc:

~~~text
80n + 12n + 4n + n = 97n byte
~~~

Với n một triệu, khoảng 92,51 MiB, trước các phần phụ và sai khác capacity. Có thể không còn phù hợp một giới hạn mà SA đơn lẻ vẫn vừa.

### 9.2. Không xây RMQ khi chỉ cần quét

Một số bài chỉ cần:

~~~text
max LCP
tổng LCP
cực tiểu cửa sổ cố định
gom nhóm LCP theo một ngưỡng
~~~

Chúng có thể được giải bằng quét, deque hoặc stack theo yêu cầu, không cần sparse table cho mọi truy vấn khoảng.

Nếu cần RMQ thật, có các lựa chọn cân bằng khác:

| Cấu trúc | Tiền xử lý thông thường | Truy vấn | Bộ nhớ |
|---|---|---|---|
| Sparse table cơ bản | O(n log n) | O(1) | O(n log n) |
| Segment tree | O(n) | O(log n) | O(n) |
| Cách xử lý offline phù hợp bài | Tùy phép biến đổi | Tùy bài | Có thể O(n + q) |
| RMQ chuyên biệt | Có phương án tuyến tính | Có thể O(1) | Có thể O(n) |

Không gắn chặn O(n) của RMQ chuyên biệt cho một code sparse table cơ bản. Chọn theo số truy vấn, giới hạn và độ phức tạp cài đặt có thể kiểm soát.

## 10. Chi phí alphabet trong suffix automaton

SAM cho một chuỗi có O(n) trạng thái. Một chặn an toàn để dự kiến pool cho các n nhỏ là 2n + 1; chặn chặt hơn cho n >= 2 là 2n − 1 trạng thái. [CP-Algorithms — Suffix Automaton](https://cp-algorithms.com/string/suffix-automaton.html).

Nếu mỗi trạng thái chứa một bảng chuyển đủ σ ô:

~~~text
bộ nhớ bảng con = O(nσ)
~~~

O(n) về số trạng thái không có nghĩa O(n) byte với một hằng số nhỏ.

### 10.1. Ví dụ trạng thái dày

Giữ trong mỗi State:

~~~text
next[σ]: int mỗi ô
len, link: hai int
occ: int64
~~~

Giả sử các kiểu có kích thước 4 và 8 byte, bố trí State tương ứng các mốc sau:

| Alphabet | Mốc sizeof(State) | Pool 2 000 001 ô ở n = một triệu |
|---|---:|---:|
| 26 | 120 byte | 240 000 120 byte |
| 256 | 1 040 byte | 2 080 001 040 byte |

Dòng 26 đã khoảng 228,88 MiB trước mảng thứ tự, input và các thống kê. Dòng 256 vượt hai tỷ byte; không thể suy “SAM tuyến tính nên vừa vài trăm MiB”.

Các số sizeof là giả định bố trí công khai, cần đo trên môi trường cụ thể. Nếu reserve 2n + 1, vùng cấp theo chặn đó có thể lớn hơn số trạng thái cuối thực dùng.

### 10.2. Cạnh thưa và chi phí clone

Có thể giữ các chuyển thật bằng map, hash map hoặc cấu trúc cạnh thưa. Cần tính:

- Đối tượng container ở mỗi trạng thái.
- Phần tử chuyển thật và phần quản lý mỗi phần tử.
- Bucket/capacity nếu có.
- Chi phí tra và sửa chuyển.
- Việc sao chép chuyển khi tạo clone.

Một vector cạnh sao chép vào clone không chỉ tốn một phép gán chỉ số. Một map có tra O(log σ) cũng không tự thành O(1) chỉ vì số trạng thái tuyến tính.

Chọn cách lưu thưa có thể giảm bộ nhớ lớn, nhưng phải dùng phân tích đúng của biến thể xây đã chọn. Không giữ nguyên chặn và hằng số của bảng dày sau khi thay cấu trúc con.

### 10.3. SAM không cần cùng sentinel như SA qua dịch vòng

Cách xây SAM chuẩn thêm từng ký tự có thể làm việc trực tiếp trên văn bản gốc. Nó không cần người gọi tự nối một ký hiệu nhỏ nhất để so vòng.

Nếu tự thêm một ký hiệu phụ rồi dùng công thức đếm mọi đường/chuỗi con trên SAM, có thể đếm thêm các nội dung chứa ký hiệu ấy. Đó là một cấu trúc được xây trên văn bản đã thay đổi, không tự tương đương kết quả trên văn bản gốc.

Với nhiều văn bản, việc reset last, chèn separator hoặc xây một cấu trúc tổng quát có điều kiện riêng. Không sao chép quy tắc sentinel của SA sang SAM mà không xem thuật toán.

## 11. Suffix tree và nhãn cạnh

Một suffix trie không nén có thể có Θ(n²) nút. Suffix tree nén các đường không rẽ nhánh, nên số nút và cạnh tuyến tính với cách biểu diễn chuẩn.

Nhãn cạnh phải được giữ gọn, thường bằng:

~~~text
(left, right) là một đoạn trong văn bản gốc
~~~

Nếu sao chép toàn nội dung nhãn cho từng cạnh, có thể tạo tổng dữ liệu lớn hơn nhiều biểu diễn chỉ số. Văn bản gốc vì thế cần còn sống trong suốt thời gian cây dùng nhãn.

Nếu dùng string_view hoặc con trỏ vào vùng input, phải bảo đảm vùng ấy không bị hủy hoặc tái cấp phát theo cách làm view không còn hợp lệ. Hai số offset không bị mất địa chỉ như con trỏ, nhưng vẫn cần vùng dữ liệu gốc tồn tại và đúng nội dung.

Sentinel duy nhất thường được dùng để làm kết thúc mọi hậu tố rõ ràng trong suffix tree; quy tắc cần theo đúng thuật toán cây đang triển khai. Không dùng một ký tự trùng dữ liệu rồi giả định mọi hậu tố chắc chắn có lá kết thúc riêng.


## 12. Capacity, cấp phát và vòng đời dữ liệu

### 12.1. Size khác số ô đã dành

Với vector:

~~~text
size(): số phần tử đang dùng
capacity(): số phần tử vùng hiện cấp có thể chứa
~~~

Phần dữ liệu đã dành được ước lượng bằng capacity() × sizeof(T), không chỉ size() × sizeof(T). [cppreference — vector::capacity](https://en.cppreference.com/cpp/container/vector/capacity).

Các bảng trước dùng mốc dung lượng đúng số ô cần để dễ so sánh. Khi gần giới hạn, đọc capacity thật hoặc thiết kế cấp phát có chặn rõ.

### 12.2. reserve không tạo phần tử

~~~cpp
vector<int> sa;
sa.reserve(n);
~~~

sa vẫn chưa có phần tử để truy cập bằng sa[0]. Phải resize hoặc thêm phần tử theo cách xây.

reserve bảo đảm capacity ít nhất bằng yêu cầu nếu thành công, không bảo đảm chính xác bằng một con số trên mọi thư viện. Nó có thể tái cấp phát và làm mất hiệu lực tham chiếu/con trỏ tới vùng cũ. [cppreference — vector::reserve](https://en.cppreference.com/cpp/container/vector/reserve).

Trong pool SAM, lưu id bằng giá trị số thay cho tham chiếu tới states[p].next[c] qua emplace_back. Sau khi thêm, truy cập lại states[p] bằng id. Nếu các nút không bị dịch hoặc sắp lại, chỉ số vẫn giữ nghĩa dù vùng phần tử đã đổi địa chỉ.

### 12.3. Đỉnh khi tăng vùng

Khi capacity hết, vector có thể cấp vùng mới rồi di chuyển phần tử. Cả vùng cũ và mới có thể cùng sống trong quá trình đó. Một cấu trúc cuối 50 MiB chưa bảo đảm đỉnh chỉ 50 MiB.

Không có một hệ số tăng capacity chung cho mọi thư viện C++. Các mảng SA mẫu được tạo theo kích thước dự kiến, không push từng phần tử trong vòng dựng, nên dễ tính hơn một pool tăng dần.

Không gọi reserve(size + 1) trước từng push_back để cố tiết kiệm từng ô; cách đó có thể gây nhiều lần cấp lại nếu vùng được cấp sát yêu cầu.

### 12.4. Clear và thu nhỏ

clear làm size về 0 nhưng không tự giảm capacity. Điều này hữu ích để dùng lại vùng giữa các test, nhưng không chứng minh vùng đã dành giảm.

shrink_to_fit là yêu cầu không bắt buộc được thực hiện. Nếu thực hiện bằng vùng mới nhỏ hơn, nó còn có công tuyến tính và vùng tạm.

Sau khi bỏ sentinel khỏi vector khoảng một triệu phần tử, cố thu nhỏ chỉ để tiết kiệm một ô int có thể không đáng chi phí. Một ô dư khác với một capacity dư lớn do tăng nhiều lần.

Muốn kết thúc vòng đời vùng không cần, tổ chức scope hoặc hủy đúng đối tượng. Runtime/bộ cấp phát có thể còn quản lý vùng đã nhả; không đồng nhất clear với mức RSS chắc chắn giảm ngay.

### 12.5. Input và các bản sao

Với nhiều văn bản, các vùng có thể cùng sống:

~~~text
các string đầu vào
dãy mã hóa ghép
offset văn bản
owner và remaining
SA, rank, LCP
mảng tạm của bước dựng
~~~

Với L = 1 000 000 phần tử thật và q = 100 000 văn bản, thêm separator riêng cùng sentinel cho:

~~~text
m = L + q + 1 = 1 100 001
~~~

Các mảng theo vị trí phải tính theo miền phù hợp, không chỉ L.

Nếu vùng ghép và offset đã giữ đủ thông tin khôi phục, có thể không cần giữ các string đầu vào. Nhưng phải xác nhận dữ liệu cần output vẫn tồn tại trước khi bỏ bản sao.

## 13. Kiểm tra kiểu số cho chỉ số và đáp án

Những biểu thức cần xem trước:

~~~text
n + 1
L + q + 1
2n + 1
position + length
length × 2
n × số mức RMQ
số ô × sizeof(T)
~~~

Một phép tính tràn ở int không được sửa chỉ bằng việc gán kết quả sang size_t hoặc int64 sau đó.

### 13.1. Vòng nhân đôi

Nếu length quá lớn, length *= 2 có thể tràn trước lần kiểm tra vòng tiếp theo. Bản mẫu giới hạn n một triệu nên nằm trong miền đã nêu. Khi tăng giới hạn, cần điều kiện dừng hoặc kiểu phù hợp cho chính phép nhân.

Nếu m hoặc current + length vượt miền int, phép modulo phía sau không khắc phục được. Phải bảo đảm tổng trung gian hợp lệ trước.

### 13.2. Chỉ số và số nội dung có chặn khác nhau

Với n = 100 000:

~~~text
n(n + 1)/2 = 5 000 050 000
~~~

Chỉ số hậu tố vừa int32 theo giới hạn này, nhưng đáp án đếm chuỗi con có thể cần int64.

Tổng độ dài mọi đoạn có chặn:

~~~text
n(n + 1)(n + 2)/6
~~~

cần kiểm tra thêm miền đáp án và tích trung gian. Không chọn một kiểu nhỏ cho mọi đại lượng chỉ vì n vừa kiểu ấy.

### 13.3. Giá trị thiếu và số không dấu

Nếu link[root] = -1, phải xử lý trường hợp này trước khi truy cập states[link[v]]. Chuyển id sang kiểu không dấu làm -1 thành giá trị rất lớn; điều đó chỉ hợp lệ nếu toàn thiết kế dùng sentinel ấy nhất quán.

Các phép trừ biên có thể cần số âm tạm thời. Ví dụ position − length trong bước dịch dùng int rồi cộng m khi âm. Dùng size_t mà trừ trước có thể vòng về một giá trị lớn.

Kiểu rộng không thay thế kiểm tra miền vector: một id nằm trong miền số vẫn có thể ngoài vùng phần tử.

## 14. Input/output phải giữ đúng dữ liệu

### 14.1. Token, dòng và byte cố định

~~~cpp
cin >> s;
~~~

đọc một token, dừng ở khoảng trắng. Nó đúng cho từ không có khoảng trắng, sai nếu khoảng trắng là dữ liệu thật.

~~~cpp
getline(cin, s);
~~~

đọc một dòng, giữ khoảng trắng trong dòng và không giữ ký tự phân cách dòng. Cần quản lý phần xuống dòng còn lại nếu trước đó đã đọc header bằng toán tử >>.

Dữ liệu thô có độ dài byte cho trước và có thể chứa xuống dòng cần đọc đúng số byte, sau khi tiêu thụ đúng phần phân cách header theo giao thức. Không tùy ý bỏ mọi whitespace nếu byte đầu thật có thể là khoảng trắng.

Ví dụ cin >> ws trước dữ liệu thô có thể bỏ chính dữ liệu. Bản mẫu hex tách được hai tầng: khoảng trắng giữa các mã là định dạng, còn mã 20 là byte khoảng trắng thuộc dữ liệu.

### 14.2. Ký hiệu không nhìn thấy

NUL, xuống dòng hoặc byte điều khiển khó nhìn trực tiếp. Khi debug:

- In độ dài riêng.
- In mã số/hex theo vị trí.
- In id hậu tố và LCP.
- Không chỉ dựa vào hình dạng dòng chuỗi trên terminal.

Hai nội dung nhìn giống nhau có thể khác byte. Một dòng bị ngắt có thể do dữ liệu chứa xuống dòng, không phải thuật toán cắt đoạn.

Nếu đáp án có NUL, cách in theo chuỗi C có thể dừng sớm. Dùng cơ chế xuất theo độ dài phù hợp đặc tả.

### 14.3. Không sửa nội dung chỉ để dễ chọn sentinel

Bỏ mọi '$' để dùng '$' làm sentinel là thay input. Chuyển mọi byte 0 thành một ký tự vốn đã có mà không giữ ánh xạ một-một cũng làm sai quan hệ bằng nhau.

Mã hóa sang miền số nguyên rộng hơn giữ mọi phần tử và tách ký hiệu phụ có căn cứ. Nếu output là vị trí, không cần giải mã; nếu output nội dung, lấy từ dữ liệu gốc còn giữ bằng start/length.

## 15. Quy trình kiểm tra trước khi triển khai

Một phiếu cho SA theo byte:

~~~text
Dữ liệu:
    một dãy byte, n <= ...
    thứ tự unsigned byte

Mã hóa:
    byte x -> int(x)+1
    sentinel cuối 0
    m = n+1

API:
    hàm nội bộ nhận dãy đã có sentinel
    wrapper thêm đúng một sentinel
    SA cuối bỏ vị trí n

LCP:
    tính trên n byte gốc, có biên
    lcp[0]=0, lcp[r] so sa[r-1] và sa[r]

Bộ nhớ:
    sáu mảng int theo m trong pha dựng
    SA/rank/LCP trong pha sau
    có giữ RMQ, các lớp cũ hoặc bản input nào không?

Kiểu số:
    phép nhân đôi, cộng chỉ số trong miền kiểu
    đáp án theo chặn riêng

Ca thử:
    rỗng, giống nhau, NUL, '$', FF
    đủ 256 giá trị
    độ dài quanh các mốc nhân đôi
~~~

Với nhiều văn bản, thêm owner, remaining, separator và quy tắc lọc. Với SAM hoặc cây hậu tố, thay hợp đồng sentinel bằng điều kiện thật của cấu trúc đó.

Mỗi dòng phải khớp code, không chỉ là một dấu kiểm hình thức. Nếu một API thư viện không cần sentinel từ người gọi, wrapper phải tôn trọng điều ấy.

## 16. Các ca kiểm thử cho sentinel và alphabet

Các giá trị dưới đây là kỳ vọng để người học tự đối chiếu. Bài không báo cáo đã chạy code hoặc đo bộ nhớ.

### 16.1. Ca byte nhỏ

Các phần tử dữ liệu viết bằng hex.

| Dữ liệu | SA kỳ vọng | LCP kỳ vọng | Mục đích |
|---|---|---|---|
| Rỗng | [] | [] | Chỉ có sentinel trong bước dựng |
| 00 | [0] | [0] | NUL là dữ liệu |
| FF | [0] | [0] | Mã 256 cần kiểu rộng |
| 61 61 | [1, 0] | [0, 1] | Hậu tố ngắn đứng trước |
| 00 00 | [1, 0] | [0, 1] | Không dùng NUL thật làm sentinel |
| 24 61 24 | [2, 0, 1] | [0, 1, 0] | Dữ liệu chứa '$' |
| FF 00 | [1, 0] | [0, 0] | Thứ tự byte không dấu |
| 61 00 61 | [1, 2, 0] | [0, 0, 1] | NUL giữa không cắt độ dài |
| 20 61 20 | [2, 0, 1] | [0, 1, 0] | Khoảng trắng là dữ liệu |
| 00 FF 24 00 | [3, 0, 2, 1] | [0, 1, 0, 0] | Nhiều miền byte cùng tồn tại |

Mỗi SA chỉ chứa vị trí dữ liệu, không có n. Mỗi LCP có đúng n ô theo quy ước.

### 16.2. Chứa đủ miền byte

Lấy dãy 00, 01, ..., FE, FF. Mỗi byte xuất hiện một lần, nên ký tự đầu quyết định thứ tự:

~~~text
SA = [0, 1, ..., 255]
LCP toàn 0
~~~

Không có byte trống trong 0..255 để dành ngoài dữ liệu. Mã hóa +1 vẫn dành được int 0 riêng.

Một ca chỉ có chữ ASCII không phát hiện được sai lầm chọn ký tự hiếm làm sentinel.

### 16.3. Toàn cùng phần tử

Với n byte giống nhau:

~~~text
SA = [n-1, n-2, ..., 0]
LCP = [0, 1, 2, ..., n-1]
~~~

Ca này kiểm tra hậu tố ngắn trước, LCP có biên, không modulo nhầm và lớp nhân đôi tăng đủ. Thiếu sentinel trong sắp dịch vòng làm các dịch vòng của dãy này giống nhau, không tự có thứ tự hậu tố.

### 16.4. Nén số có dấu

Với:

~~~text
[-7, 1 000 000 000, -7, 3]
~~~

mã hóa tăng cho:

~~~text
[1, 3, 1, 2, 0]
SA = [2, 0, 3, 1]
LCP = [0, 1, 0, 0]
~~~

Ca này nhắm lỗi nén theo thứ tự gặp.

### 16.5. Nhiều văn bản

Tự thử:

- a, a, a: separator chung có thể khớp xuyên.
- ab, cd: nối trần tạo đoạn qua biên.
- Văn bản rỗng nếu đề cho phép.
- Một văn bản là tiền tố văn bản khác.
- Hai văn bản giống hệt nhưng owner khác.
- Dữ liệu có chính '#' hoặc '$'.

Mọi ứng viên khôi phục cần:

~~~text
owner[start] hợp lệ
length <= remaining[start]
~~~

Nếu cần hai nguồn khác nhau, kiểm tra owner của cả hai vị trí. Hai vị trí khác nhau trong cùng nguồn chưa đáp ứng yêu cầu ấy.

### 16.6. Mốc độ dài và quy mô bộ nhớ

Thử n = 0, 1, 2 và các dạng 2^k − 1, 2^k, 2^k + 1. Bước dựng làm việc trên m = n + 1, nên mốc không hoàn toàn trùng n.

Tách các ca đo lớn:

~~~text
SA không RMQ
SA có RMQ
nhiều văn bản kèm owner/remaining
SAM alphabet nhỏ
nhiều test sau một test lớn
~~~

Không cần cố cấp vượt ngân sách hàng chục lần. Biểu thức bộ nhớ đã đủ loại phương án rõ ràng không thể vừa.

## 17. Bộ đối chiếu độc lập cho dãy ngắn

Oracle so hậu tố trực tiếp không cần sentinel:

~~~text
compareSuffix(i, j):
    trong khi i < n và j < n:
        nếu data[i] != data[j]:
            so hai giá trị theo thứ tự đã chọn
            kết thúc
        tăng i, j

    hậu tố kết thúc trước đứng trước
    nếu cùng kết thúc thì bằng nhau
~~~

Sắp chỉ số 0..n − 1 bằng comparator này, rồi tính LCP mỗi cặp kề bằng vòng ký tự có biên. Nó chậm ở n lớn nhưng rõ và độc lập ở n nhỏ.

So toàn bộ SA và LCP, không chỉ một tổng đếm có thể tình cờ trùng.

Với alphabet {0, 1, 255}, có thể liệt kê mọi dãy rất ngắn để chạm NUL và byte cao, rồi thêm dãy ngẫu nhiên ngắn trong toàn miền.

### 17.1. Bất biến

~~~text
SA có đúng n phần tử
SA là hoán vị 0..n-1
SA cuối không có n
rank[sa[r]] = r

với r >= 1:
0 <= lcp[r] <= min(n-sa[r-1], n-sa[r])

n > 0 thì lcp[0] = 0
~~~

Nếu kiểm tra bước dựng nội bộ:

~~~text
dãy có m phần tử
chỉ một mã 0 ở cuối
mọi mã dữ liệu > 0
thứ tự dịch vòng có vị trí n đứng đầu
~~~

Các điều kiện này giúp tách lỗi mã hóa khỏi lỗi dựng và lỗi ứng dụng.

### 17.2. Các phép đổi dữ liệu có kiểm soát

- Ánh xạ ký hiệu tăng nghiêm ngặt giữ SA và LCP.
- Song ánh không giữ thứ tự có thể đổi SA, dù quan hệ bằng nhau của các đoạn vẫn giữ.
- Đổi mã separator riêng có thể đổi thứ tự những hậu tố kết thúc ở ranh giới; kết quả dữ liệu hợp lệ vẫn phải theo cùng bài toán.
- Thêm một ký tự mới vào cuối là thay văn bản, không yêu cầu SA cũ giữ nguyên.
- Chuyển string sang byte rồi mã hóa phải giữ đủ số byte đã định, kể cả NUL.
- So hai builder phải thống nhất chúng giữ hay bỏ hậu tố rỗng/sentinel.

Không so hai chương trình cùng có giả định '$' hoặc char có dấu sai rồi coi kết quả trùng là bằng chứng. Oracle cần dùng dữ liệu gốc và định nghĩa so với biên rõ.

### 17.3. Kiểm thử đúng khác đo bộ nhớ

Dữ liệu ngắn giúp kiểm tra ánh xạ, chỉ số và sentinel. Dữ liệu lớn giúp xem thời gian, capacity và đỉnh bộ nhớ.

Khi tự đo, ghi:

~~~text
n, m
alphabetBound, số lớp
size/capacity vùng lớn
sizeof kiểu nút/trạng thái
có RMQ hoặc lịch sử lớp không
thời điểm dựng, LCP, truy vấn, output
~~~

Sanitizer hoặc instrumentation có thể tăng bộ nhớ runtime; không lấy nguyên mức đó làm RSS chính xác của bản tối ưu. Bản không báo lỗi truy cập vẫn có thể sai về owner hoặc thứ tự sentinel.

Bài này nêu cách tự kiểm tra, chưa thực hiện các lượt benchmark/kiểm thử ấy.

## 18. Chẩn đoán lỗi

| Biểu hiện | Nguyên nhân nên xem xét |
|---|---|
| SA có n hoặc thiếu vị trí gốc | Sentinel không đứng đầu hoặc loại sai |
| Sai khi hậu tố này là tiền tố hậu tố khác | Sentinel không nhỏ nhất hoặc xử lý kết thúc sai |
| Chỉ sai khi có '$' | Sentinel trùng dữ liệu |
| Chỉ sai với byte >= 128 | Char có dấu hoặc comparator không nhất quán |
| Dãy ngắn đi ở NUL | Hàm/giao thức chuỗi C mất độ dài |
| Byte FF thành sentinel | Lưu +1 vào kiểu không chứa 256 |
| Crash khi lớp tăng | Count chỉ cấp theo alphabet đầu |
| Sai với nhiều văn bản giống nhau | Khớp separator chung hoặc thiếu remaining |
| Đếm đoạn lạ qua biên | Áp công thức toàn dãy ghép |
| LCP sai sau lọc | Chưa tính LCP giữa phần tử còn lại |
| SA vừa nhưng RMQ MLE | Bỏ bảng O(n log n) khỏi ngân sách |
| SAM tuyến tính vẫn MLE | Bảng con nhân alphabet lớn |
| Đỉnh cao hơn số liệu cuối | Vùng cũ/mới cùng sống |
| Clear mà vùng còn lớn | Capacity còn giữ |
| Crash lúc pool tăng | Tham chiếu vector mất hiệu lực |
| LCP lặp lâu trên chuỗi giống nhau | Thiếu biên hoặc modulo sai |
| Sai quanh lũy thừa 2 | Dừng nhân đôi hoặc nhầm n với m |
| Đáp án âm ở n lớn | Tràn phép đếm/phép nhân |
| Output nhìn bị cắt | Byte điều khiển hoặc in theo NUL |

Đây là hướng khoanh vùng, không phải kết luận duy nhất. Dùng dãy ngắn có mã số rõ, so SA/LCP trước rồi mới quay về input lớn.

## 19. Bài tập thực hành

### 19.1. Đề bài

**Bài 1 — Sentinel.** Sắp dịch vòng của aa sau khi thêm z vì z không có trong dữ liệu ấy. Viết hai dịch vòng bắt đầu tại dữ liệu và so với thứ tự hai hậu tố thật. Điều kiện nào thiếu?

**Bài 2 — Byte.** Mã hóa 00, 24, 80, FF bằng byte + 1 vào int rồi thêm sentinel. Vì sao unsigned char 8 bit không đủ giữ mọi mã?

**Bài 3 — SA nhỏ.** Với hex 61 00 61, liệt kê hậu tố theo byte không dấu, tính SA/LCP. Có dùng strlen để lấy đủ độ dài được không?

**Bài 4 — Nén.** Nén [-7, 10^9, -7, 3] theo thứ tự tăng và dành 0. Nén theo thứ tự gặp làm mất quan hệ nào?

**Bài 5 — Văn bản ghép.** Có ba văn bản a. Ghép cùng '#' rồi chỉ ra LCP có thể vượt 1. Viết cách mã hóa separator riêng và sentinel cuối.

**Bài 6 — Bộ nhớ SA.** n một triệu, int 4 byte, byte 1 byte. Tính mốc pha dựng và pha LCP theo mẫu. Có cộng hai mốc như mọi mảng cùng sống không? Giữ mọi lớp nhân đôi làm thay đổi chặn bộ nhớ thế nào?

**Bài 7 — RMQ.** Sparse table có 20 mức, mỗi mức một triệu int. Tính byte/MiB riêng bảng. Bài chỉ cần max LCP có cần nó không?

**Bài 8 — SAM.** n = 200 000, pool 2n + 1 ô. Tính mốc khi State 120 byte và 1 040 byte. Nêu một cách giảm bộ nhớ và công tìm/chỉnh chuyển cần xét lại.

**Bài 9 — API.** Một API tự trả SA của dữ liệu gốc, không yêu cầu nối sentinel. Bạn truyền s + sentinel rồi lấy nguyên kết quả để đếm nội dung s. Cần thống nhất những quy ước nào trước?

**Bài 10 — Oracle.** Mô tả comparator hậu tố trực tiếp trên dãy int không cần sentinel. Chọn ca có NUL, bit cao, toàn giống nhau và hậu tố tiền tố của nhau.

### 19.2. Phần tự đối chiếu

**Bài 1.**

~~~text
bắt đầu 0: aaz
bắt đầu 1: aza
~~~

Dịch vòng đặt 0 trước 1, nhưng hậu tố a ở 1 phải trước aa ở 0. Sentinel duy nhất còn cần nhỏ nhất trong cách dựng này.

**Bài 2.**

Theo hệ thập phân:

~~~text
00 -> 1
24 -> 37
80 -> 129
FF -> 256

dãy: [1, 37, 129, 256, 0]
~~~

unsigned char 8 bit không biểu diễn 256. Chuyển sang int trước và giữ dãy bằng kiểu đủ rộng.

**Bài 3.**

~~~text
vị trí 1: [00, 61]
vị trí 2: [61]
vị trí 0: [61, 00, 61]

SA = [1, 2, 0]
LCP = [0, 0, 1]
~~~

strlen dừng tại NUL, không mô tả đủ độ dài dãy này.

**Bài 4.**

~~~text
[-7, 10^9, -7, 3] -> [1, 3, 1, 2, 0]
~~~

Nén theo thứ tự gặp có thể giữ bằng nhau nhưng làm sai quan hệ nhỏ hơn và thứ tự hậu tố.

**Bài 5.**

Trong a#a#a#, hậu tố từ a đầu và a thứ hai có thể chung cả a#a#, vượt độ dài văn bản 1.

Một cách khác:

~~~text
sentinel 0
separator 1, 2, 3
a -> 4

[4,1,4,2,4,3,0]
~~~

Các hậu tố từ a chỉ khớp một phần tử trước khi gặp separator khác nhau.

**Bài 6.**

~~~text
pha dựng:
25 000 024 byte ≈ 23,84 MiB

pha LCP:
13 000 004 byte ≈ 12,40 MiB
~~~

Các mảng tạm dựng đã hết vòng đời trước pha LCP trong mẫu. Nếu giữ mọi lớp, số ô thường tăng thành O(n log n) và cần ngân sách mới.

**Bài 7.**

~~~text
80 000 000 byte ≈ 76,29 MiB
~~~

max LCP chỉ cần quét một lần. Không nên thêm một bảng lớn cho nhu cầu không có.

**Bài 8.**

~~~text
400 001 × 120 = 48 000 120 byte ≈ 45,78 MiB
400 001 × 1 040 = 416 001 040 byte ≈ 396,73 MiB
~~~

Có thể nén alphabet hoặc dùng cạnh thưa. Cần tính chi phí tra, sửa chuyển, sao chép clone và overhead container thực.

**Bài 9.**

Bạn đã thay dữ liệu API nhận nhưng áp công thức theo độ dài và tập hậu tố gốc. Cần biết API xử lý sentinel thế nào, có hậu tố rỗng không, miền alphabet/upper, thứ tự ký tự và quy ước LCP. Không tự bỏ phần tử đầu khi chưa biết nó là ký hiệu cần loại.

**Bài 10.**

So hai hậu tố từng phần tử tới cặp khác hoặc một hậu tố hết; hậu tố hết trước nhỏ hơn. Dùng dữ liệu gốc, thứ tự đã định và biên n. Sắp chỉ số rồi tính LCP trực tiếp để đối chiếu toàn mảng trên ca ngắn.

## 20. Tài liệu đọc thêm

- [CP-Algorithms — Suffix Array](https://cp-algorithms.com/string/suffix-array.html): dịch vòng, sentinel và suffix array.
- [AtCoder Library — String](https://atcoder.github.io/ac-library/production/document_en/string.html): hợp đồng API SA/LCP.
- [Generalized suffix array trong bài toán suffix–prefix](https://par.cse.nsysu.edu.tw/resource/paper/2018/181210/An%20improved%20algorithm%20for%20the%20all-pairs%20suffix%E2%80%93prefix%20problem.pdf): separator riêng cho tập văn bản.
- [CP-Algorithms — Suffix Automaton](https://cp-algorithms.com/string/suffix-automaton.html): trạng thái và cách lưu chuyển.
- [cppreference — Fundamental types](https://en.cppreference.com/cpp/language/types): char có dấu và miền kiểu.
- [cppreference — vector::capacity](https://en.cppreference.com/cpp/container/vector/capacity), [vector::reserve](https://en.cppreference.com/cpp/container/vector/reserve): vùng chứa và tái cấp phát.
- [cppreference — sizeof](https://en.cppreference.com/cpp/language/sizeof): kích thước đối tượng và padding.

Sentinel cần đúng với miền dữ liệu và thuật toán. Ánh xạ alphabet cần giữ những quan hệ mà ứng dụng dùng. Ngân sách bộ nhớ cần cộng các vùng thật sự cùng sống. Kiểm tra ba điểm ấy trước khi cài giúp tránh lỗi chỉ xuất hiện ở ký tự đặc biệt, văn bản ghép hoặc giới hạn lớn.
