# Xử lý bảng chữ cái, ký tự đặc biệt và chuỗi rỗng theo đề

## 1. Thuật toán đúng còn cần dữ liệu đúng

Trong bài toán chuỗi, một lời giải có thể chọn đúng thuật toán nhưng vẫn sai vì đã đọc hoặc biểu diễn sai dữ liệu.

Ví dụ, đề yêu cầu tìm mẫu:

~~~text
a b
~~~

trong văn bản:

~~~text
a b a b
~~~

Nếu đọc bằng `cin >> pattern`, mẫu nhận được chỉ là `a`. Thuật toán tìm mẫu có thể chạy hoàn toàn đúng trên chuỗi đã đọc, nhưng nó đang giải một bài toán khác.

Những sai lệch tương tự xuất hiện khi:

- Bỏ dấu cách đầu hoặc cuối dù chúng là dữ liệu.
- Giả sử bảng chữ cái chỉ có 26 chữ thường.
- Dùng một ký tự thật của đầu vào làm dấu phân cách nhân tạo.
- Truy cập ký tự đầu của mẫu rỗng.
- Xem mỗi byte UTF-8 là một ký tự hiển thị.
- Trừ hai chỉ số không dấu theo cách gây tràn xuống.
- In ký tự thay vì in mã số hoặc ngược lại.

Trong lập trình thi đấu, cần biến phần mô tả chuỗi của đề thành một hợp đồng cụ thể trước khi cài thuật toán:

> Chuỗi gồm những phần tử nào, được đọc ra sao, có được rỗng không, chỉ số tính theo đơn vị nào và phép bằng nhau có ý nghĩa gì?

Bài này tập trung vào hợp đồng đó, cách biểu diễn an toàn và những ca kiểm thử dễ bị bỏ qua.

## 2. Đọc đề theo bốn lớp

### 2.1. Lớp dữ liệu: chuỗi gồm gì?

Một đề có thể cho:

- Chỉ chữ thường `a` đến `z`.
- Chữ hoa, chữ thường và chữ số.
- ASCII in được, có cả dấu cách và dấu câu.
- Một dãy byte bất kỳ.
- Văn bản mã hóa UTF-8.
- Một dãy số hoặc token được gọi là “chuỗi”.

Các trường hợp này không tương đương. Một bảng tần suất 26 phần tử chỉ phù hợp với miền chữ thường đã được bảo đảm.

### 2.2. Lớp đầu vào: dữ liệu được đóng gói thế nào?

Cùng một chuỗi có thể được cung cấp dưới dạng:

- Một token không chứa khoảng trắng.
- Một dòng, có thể chứa dấu cách.
- Độ dài rồi đến đúng từng ấy byte.
- Nhiều dòng mà ký tự xuống dòng thuộc nội dung.
- Một dạng có dấu nháy và quy tắc escape.

Phải phân biệt ký tự thuộc dữ liệu với ký tự dùng để phân cách các trường.

Ví dụ, dòng:

~~~text
hello world
~~~

có thể là một chuỗi dài 11, hoặc hai token `hello` và `world`, tùy hợp đồng của đề.

### 2.3. Lớp ngữ nghĩa: bằng nhau theo cách nào?

Đề có thể yêu cầu:

- So đúng từng phần tử.
- Không phân biệt chữ hoa/thường trong ASCII.
- Bỏ qua một số dấu câu.
- So từ sau khi tách token.
- So văn bản sau một quy tắc chuẩn hóa được nêu rõ.

Không tự chuyển sang chữ thường hoặc xóa dấu cách chỉ vì dữ liệu “trông giống văn bản tự nhiên”. Mọi biến đổi phải xuất phát từ định nghĩa của đề.

### 2.4. Lớp chỉ số: đếm theo đơn vị nào?

Cần xác định:

- Đánh số từ 0 hay từ 1.
- Đoạn đóng \([l,r]\) hay đoạn nửa mở \([l,r)\).
- Độ dài theo byte, mã Unicode hay đơn vị khác.
- Vị trí sau một phép chuẩn hóa có phải đổi về vị trí ban đầu không.

Một thuật toán trên dãy byte trả chỉ số byte. Nếu đề hỏi vị trí theo ký tự đã giải mã, kết quả ấy chưa đáp ứng yêu cầu.

## 3. Chọn cách đọc theo hợp đồng

| Hợp đồng của đề | Cách đọc thường phù hợp trong C++ |
|---|---|
| Một token không chứa khoảng trắng | `cin >> s` |
| Một dòng, giữ khoảng trắng trong dòng | `getline(cin, s)` |
| Đúng n byte, kể cả khoảng trắng hoặc xuống dòng | Đọc đủ n byte theo định dạng đã cho |
| Dữ liệu có dấu nháy/escape | Dùng bộ phân tích đúng quy tắc của định dạng |
| Chuỗi gồm các số nguyên | Đọc từng số vào vector |

Không có một cách đọc duy nhất đúng cho mọi bài chuỗi.

### 3.1. Toán tử >> bỏ qua khoảng trắng phân cách

~~~cpp
string s;
cin >> s;
~~~

Cách này thường:

- Bỏ các ký tự trắng ở đầu theo quy tắc của luồng.
- Đọc tới trước ký tự trắng kế tiếp.
- Không biểu diễn một token rỗng bằng một dòng trống.

Nó phù hợp khi đề bảo đảm chuỗi là một token, chẳng hạn chỉ có chữ thường và độ dài dương.

Nếu chuỗi được phép chứa dấu cách hoặc rỗng, cần xét cách đọc khác.

### 3.2. getline giữ nội dung dòng nhưng bỏ dấu kết thúc dòng

~~~cpp
string s;
getline(cin, s);
~~~

`getline` đọc tới dấu phân cách xuống dòng mặc định rồi bỏ dấu phân cách đó. Nó giữ:

- Dấu cách đầu dòng.
- Dấu cách cuối dòng.
- Tab trong dòng.
- Dòng rỗng thành chuỗi rỗng.

Nếu ký tự xuống dòng thật sự là một phần của chuỗi cần xử lý, việc đọc từng dòng rồi nối lại không có dấu xuống dòng sẽ làm thay đổi dữ liệu.

### 3.3. Sau khi đọc số, ký tự xuống dòng có thể vẫn còn

~~~cpp
int q;
cin >> q;

string s;
getline(cin, s);
~~~

Lần `getline` này thường chỉ lấy phần còn lại của dòng chứa q, có thể là chuỗi rỗng. Nó chưa đọc dòng dữ liệu tiếp theo như người viết mong muốn.

Khi định dạng bảo đảm q nằm trên một dòng riêng, có thể bỏ phần còn lại của **đúng dòng số**:

~~~cpp
#include <limits>

cin.ignore(numeric_limits<streamsize>::max(), '\n');
getline(cin, s);
~~~

Không dùng cách đó nếu sau q trên cùng dòng còn dữ liệu cần giữ.

Một lựa chọn khác là đọc dòng số bằng `getline` rồi phân tích số trong dòng riêng. Cách này giữ ranh giới giữa các bản ghi rõ ràng; chương trình đầy đủ ở mục 13 dùng lựa chọn này.

### 3.4. cin >> ws có thể nuốt mất dữ liệu

Cách viết:

~~~cpp
getline(cin >> ws, s);
~~~

tiện khi chủ đích muốn bỏ mọi ký tự trắng trước nội dung. Nhưng `ws` có thể bỏ:

- Dòng rỗng.
- Dấu cách đầu chuỗi.
- Tab đầu chuỗi.
- Nhiều dòng chỉ chứa khoảng trắng.

Vì vậy nó không phù hợp khi các dữ liệu đó có ý nghĩa.

Muốn bỏ một dấu xuống dòng còn lại sau trường số không đồng nghĩa muốn bỏ toàn bộ khoảng trắng trước chuỗi kế tiếp.

## 4. Dòng rỗng, dòng toàn khoảng trắng và thiếu dữ liệu

Ba trường hợp sau khác nhau:

1. Có một dòng rỗng.
2. Có một dòng gồm ba dấu cách.
3. Không còn dòng nào để đọc.

Với `getline`:

~~~cpp
string line;

if (!getline(cin, line)) {
    // Không đọc được một bản ghi.
} else if (line.empty()) {
    // Đã đọc được một bản ghi có nội dung rỗng.
} else {
    // Có dữ liệu; có thể chỉ là khoảng trắng.
}
~~~

Không dùng `line.empty()` thay cho kiểm tra đọc thành công.

### 4.1. Kết thúc tệp không nhất thiết phải có xuống dòng

Nếu một dòng cuối có các ký tự nhưng tệp kết thúc ngay sau chúng, `getline` vẫn có thể đọc được dòng đó.

Ngược lại, không thể tự suy ra một bản ghi rỗng còn thiếu chỉ vì tệp đã hết. Nếu định dạng yêu cầu thêm một dòng rỗng, đầu vào phải thật sự biểu diễn bản ghi ấy theo định dạng.

Ví dụ chương trình cần ba dòng:

~~~text
1
abc

~~~

Dòng cuối rỗng là một bản ghi mẫu rỗng. Nếu tệp chỉ chứa dòng số và dòng `abc` rồi kết thúc, đó là thiếu mẫu, không phải mẫu rỗng.

### 4.2. Dòng trống có thể là dấu phân cách hoặc dữ liệu

Một số đề dùng dòng trống để chia các ca kiểm thử. Một số đề cho phép chính chuỗi dữ liệu rỗng.

Không tự viết vòng lặp “bỏ qua mọi dòng rỗng” trước khi xác định vai trò của chúng. Nếu cùng một hình thức được dùng cho hai vai trò, đề phải có quy tắc hoặc số lượng bản ghi giúp phân biệt.

Nếu dữ liệu được cho theo độ dài, độ dài 0 có thể biểu diễn chuỗi rỗng mà không cần một token chứa ký tự đặc biệt. Phải đọc theo đúng định dạng độ dài của đề.

## 5. Xuống dòng LF, CRLF và ký tự CR

Trong các biểu diễn tệp phổ biến:

- LF có byte 10.
- CR có byte 13.
- CRLF gồm hai byte CR rồi LF.

Nếu luồng còn nguyên CRLF và `getline` chỉ bỏ LF, chuỗi đọc được có thể còn CR ở cuối. Một số môi trường xử lý chuyển đổi dòng trước đó; không nên dựa vào một giả định ngầm nếu đề hoặc hệ thống cung cấp dữ liệu theo cách khác.

### 5.1. Chỉ bỏ CR khi hợp đồng cho phép

Khi đề quy định mỗi chuỗi là một dòng, ký tự kết thúc dòng có thể là LF hoặc CRLF, và CR không thể là dữ liệu, có thể dùng:

~~~cpp
bool readLineRecord(istream& input, string& line) {
    if (!getline(input, line)) {
        return false;
    }

    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }

    return true;
}
~~~

Hàm chỉ bỏ một CR cuối dòng. Nó không xóa các dấu cách hoặc tab thật sự thuộc chuỗi.

Nếu chuỗi có thể chứa byte CR ở cuối như một phần dữ liệu, không được áp dụng hàm này tùy tiện. Cần một định dạng khác phân biệt rõ nội dung với dấu kết thúc bản ghi, chẳng hạn đọc theo độ dài.

### 5.2. Không xóa mọi ký tự điều khiển để chữa đầu vào

Việc xóa mọi byte có giá trị nhỏ hơn 32 có thể làm mất:

- Tab nếu tab được cho phép.
- Ký tự xuống dòng thuộc nội dung.
- Các byte dữ liệu hợp lệ trong bài xử lý byte.

Sửa cách đọc theo hợp đồng cụ thể. Không dùng một bước “làm sạch” rộng hơn yêu cầu để che lỗi phân tích đầu vào.

## 6. Ký tự đặc biệt là gì?

Trong một bài so chuỗi chính xác, `#`, `$`, `?`, `*`, dấu nháy hoặc dấu gạch chéo ngược đều chỉ là các phần tử bình thường, trừ khi đề gán cho chúng vai trò riêng.

Cần phân biệt ba môi trường.

### 6.1. Trong dữ liệu đầu vào

Nếu nhập hai ký tự:

~~~text
\n
~~~

thì một cách đọc dòng thông thường nhận dấu gạch chéo ngược rồi chữ n. Nó không tự biến hai ký tự đó thành một ký tự xuống dòng.

Nếu nhập `"abc"` mà đề không nói dấu nháy là cú pháp bao chuỗi, dấu nháy cũng thuộc dữ liệu.

### 6.2. Trong mã nguồn C++

Các literal có cú pháp escape:

~~~cpp
string a = "\n";   // Một ký tự xuống dòng.
string b = "\\n";  // Hai ký tự: gạch chéo ngược và n.
char quote = '"';
char slash = '\\';
~~~

Cùng hình thức nhìn thấy trong văn bản có thể mang ý nghĩa khác khi nó nằm trong mã nguồn. Khi tạo ca kiểm thử, cần phân biệt các byte thật sự được đưa vào tệp với cách viết chúng trong literal.

### 6.3. Trong ngôn ngữ mẫu của đề

Đề có thể định nghĩa:

- `?` khớp đúng một ký tự.
- `*` khớp một dãy tùy ý.
- Dấu chấm hoặc ngoặc có ý nghĩa trong biểu thức chính quy.
- Một ký hiệu là dấu kết thúc dữ liệu.

Chỉ áp dụng các quy tắc đó khi đề thật sự nêu ra. Tìm mẫu chính xác `a*b` khác bài wildcard với mẫu `a*b`.

Không đưa một chuỗi vào bộ máy biểu thức chính quy nếu mục tiêu chỉ là so ký tự đúng nghĩa; các ký hiệu có thể bị hiểu thành cú pháp.


## 7. Ánh xạ bảng chữ cái sang chỉ số mảng

### 7.1. Bảng chữ cái nhỏ được bảo đảm

Nếu đề bảo đảm mọi ký tự thuộc `a` đến `z`:

~~~cpp
int index = ch - 'a';
~~~

cho chỉ số 0 đến 25 trong môi trường ký tự ASCII thông thường của các hệ thống chấm.

Cấu trúc như trie có thể dùng:

~~~cpp
array<int, 26> next;
~~~

Điều kiện quan trọng là miền dữ liệu đã được bảo đảm hoặc kiểm tra. Với ký tự `A`, `#` hoặc dấu cách, phép trừ trên không còn cho chỉ số hợp lệ.

Không dùng giá trị ngoài miền làm chỉ số rồi hy vọng nó chỉ dẫn tới kết quả sai nhẹ; đó là truy cập bộ nhớ không hợp lệ.

### 7.2. Bảng gồm nhiều nhóm ký tự

Nếu bảng chữ cái được định nghĩa gồm chữ thường, chữ hoa và chữ số, có thể tạo hàm ánh xạ tường minh.

Ví dụ với ASCII:

~~~cpp
int alphabetIndex(unsigned char ch) {
    if ('a' <= ch && ch <= 'z') {
        return ch - 'a';
    }

    if ('A' <= ch && ch <= 'Z') {
        return 26 + ch - 'A';
    }

    if ('0' <= ch && ch <= '9') {
        return 52 + ch - '0';
    }

    return -1;
}
~~~

Hàm này gán 62 ký hiệu vào các chỉ số riêng. Giá trị -1 biểu thị ký tự không thuộc bảng; phải xử lý nó trước khi truy cập mảng.

Cách đánh số này phục vụ ánh xạ, không tự mô tả thứ tự từ điển mà đề mong muốn. Nếu đề yêu cầu thứ tự riêng, cần định nghĩa phép so tương ứng.

### 7.3. Khi mọi byte đều có thể xuất hiện

Một bảng 256 phần tử phù hợp với miền byte 0 đến 255.

~~~cpp
#include <array>

array<int, 256> frequency{};

for (unsigned char ch : s) {
    ++frequency[ch];
}
~~~

Chuyển mỗi phần tử sang `unsigned char` giúp chỉ số không âm.

Cách sau có thể sai:

~~~cpp
for (char ch : s) {
    ++frequency[ch];
}
~~~

Trên môi trường `char` mang dấu, một byte có bit cao bằng 1 có thể được biểu diễn bằng giá trị âm. Dùng nó làm chỉ số dẫn tới truy cập sai.

Việc dùng bảng 256 phần tử vẫn là đếm byte. Nó không biến một byte thành một mã Unicode đầy đủ.

### 7.4. Bảng chữ cái lớn hoặc là số nguyên

Nếu các ký hiệu là số nguyên lớn, có thể:

- Dùng map hoặc hash map cho các chuyển trạng thái thưa.
- Nén các giá trị xuất hiện thành chỉ số nhỏ.
- Dùng vector các cặp nếu số cạnh từ một trạng thái ít.

Khi chỉ cần so bằng, phép nén phải gán cùng giá trị vào cùng chỉ số và khác giá trị vào khác chỉ số.

Khi cần giữ thứ tự, nén theo thứ tự tăng của giá trị gốc hoặc dùng một quy tắc phù hợp với thứ tự đề yêu cầu. Gán mã theo thứ tự gặp đầu tiên không tự bảo toàn thứ tự từ điển.

Với hai dãy cần so chéo, phải dùng chung một ánh xạ. Hai bảng nén xây độc lập có thể gán cùng số cho hai ký hiệu khác nhau, làm sai phép so.

### 7.5. Chi phí của bảng chữ cái

Một trie có V nút, mỗi nút chứa mảng 26 số nguyên 4 byte, riêng các chuyển trạng thái tốn khoảng:

\[
26\cdot4\cdot V
\]

byte, chưa kể các trường khác.

Nếu tăng từ 26 lên 256 ký hiệu, hệ số bộ nhớ tăng đáng kể. Vì thế không chỉ sửa hằng số bảng chữ cái mà bỏ qua giới hạn bộ nhớ.

Bảng nhỏ dày thuận tiện và nhanh. Bảng lớn thưa có thể phù hợp hơn với cấu trúc thưa. Chọn cách lưu từ miền dữ liệu và số chuyển trạng thái thật sự.

## 8. Các hàm phân loại ký tự trong C++

### 8.1. Điều kiện đầu vào của cctype

Các hàm như `isalpha`, `isdigit`, `isspace` và `tolower` trong `<cctype>` nhận một giá trị biểu diễn được bằng `unsigned char`, hoặc giá trị EOF.

Nếu đang có một biến `char` có thể âm, cách gọi an toàn là:

~~~cpp
#include <cctype>

bool isDigit(char ch) {
    return std::isdigit(
        static_cast<unsigned char>(ch)
    ) != 0;
}
~~~

Tương tự:

~~~cpp
char lower = static_cast<char>(
    std::tolower(static_cast<unsigned char>(ch))
);
~~~

Không truyền một giá trị `char` âm tùy ý trực tiếp vào các hàm này.

### 8.2. Locale và bảng chữ cái của đề

Các hàm phân loại có thể phụ thuộc locale. Nếu đề định nghĩa chính xác chữ số ASCII, kiểm tra trực tiếp:

~~~cpp
bool isAsciiDigit(unsigned char ch) {
    return '0' <= ch && ch <= '9';
}
~~~

sẽ diễn đạt đúng miền đó.

Không dùng một phép phân loại rộng hơn rồi ánh xạ bằng `ch - 'a'`. Một ký tự được coi là chữ cái trong một locale không có nghĩa nó thuộc 26 chữ thường ASCII.

Với bài chỉ dùng ASCII, nêu rõ quy tắc ASCII. Với bài Unicode, các phép phân loại trên từng byte UTF-8 không đủ để phân loại ký tự.

### 8.3. Đọc từng byte bằng get cần phân biệt EOF

Khi dùng hàm đọc một ký tự trả về kiểu `int`, giữ kết quả trong `int` để phân biệt EOF với mọi byte hợp lệ:

~~~cpp
int value;

while ((value = cin.get()) != char_traits<char>::eof()) {
    unsigned char byte = static_cast<unsigned char>(value);
    // Xử lý byte.
}
~~~

Nếu lưu kết quả vào `char` trước khi kiểm tra EOF, thông tin có thể bị mất hoặc nhầm với một giá trị byte.

Cách này chỉ phù hợp khi cần đọc liên tiếp mọi byte của luồng. Nếu luồng còn chứa số lượng truy vấn và các trường khác, vẫn phải phân tích đúng ranh giới định dạng.

## 9. ASCII, UTF-8 và đơn vị độ dài

### 9.1. std::string là một dãy char

`std::string` lưu các phần tử `char` và biết độ dài của chúng. Với dữ liệu UTF-8, mỗi phần tử thường chứa một byte mã hóa.

Ví dụ, ký tự `é` dạng mã U+00E9 được mã hóa UTF-8 bằng hai byte có giá trị hex C3 A9. Một chuỗi chứa đúng cách mã hóa đó có `size()` bằng 2 theo byte, dù nhìn thấy một ký tự.

Điều này ảnh hưởng đến:

- Vị trí mẫu xuất hiện.
- Độ dài đoạn.
- Việc đảo chuỗi.
- Bảng tần suất.
- Cách lấy ký tự thứ k.

### 9.2. Đảo byte không phải đảo ký tự Unicode

Nếu đảo toàn bộ byte của một chuỗi UTF-8, thứ tự byte trong từng mã nhiều byte cũng bị đảo. Kết quả có thể không còn là UTF-8 hợp lệ.

Muốn đảo theo mã Unicode, cần giải mã thành dãy mã rồi đảo dãy đó. Muốn đảo theo ký tự hiển thị, còn có thể phải xét nhóm ký tự gồm mã cơ sở và các dấu kết hợp.

Không cần triển khai xử lý Unicode khi đề chỉ cho ASCII. Nhưng khi đề cho UTF-8 và đòi thao tác theo ký tự, phải chọn đúng đơn vị trước khi áp dụng thuật toán.

### 9.3. Cùng hình thức hiển thị chưa chắc cùng dãy mã

Một ký tự có dấu có thể được biểu diễn bằng:

- Một mã dựng sẵn.
- Một mã cơ sở theo sau bởi mã dấu kết hợp.

Ví dụ, một biểu diễn của `é` dùng U+00E9; một biểu diễn khác dùng U+0065 rồi U+0301. Chúng có thể hiển thị giống nhau nhưng khác dãy mã và khác byte.

Nếu đề yêu cầu so byte hoặc so mã chính xác, hai dãy đó khác nhau. Nếu đề yêu cầu coi chúng tương đương theo một chuẩn hóa, cần áp dụng đúng chuẩn hóa được yêu cầu.

Không tự đưa chuẩn hóa vào lời giải vì tên dữ liệu là “văn bản”.

### 9.4. Ký tự hiển thị có thể gồm nhiều mã

Một ký tự mà người đọc nhìn thấy có thể gồm nhiều mã Unicode. Vì thế ba khái niệm sau cần tách biệt:

| Đơn vị | Ý nghĩa |
|---|---|
| Byte | Đơn vị lưu trữ 8 bit của dữ liệu mã hóa trong bối cảnh bài |
| Mã Unicode | Một giá trị mã sau khi giải mã |
| Cụm ký tự hiển thị | Nhóm mã được xử lý như một ký tự nhìn thấy |

Đề thi cần cung cấp đủ thông tin để biết đơn vị nào được dùng. Nếu đề chỉ cho chữ thường Latin không dấu, sự khác biệt này không làm phức tạp lời giải.

## 10. Dấu phân cách nhân tạo phải nằm ngoài dữ liệu

Nhiều thuật toán chuỗi ghép các phần bằng một dấu phân cách, chẳng hạn:

\[
P+\#+T.
\]

Lập luận của thuật toán thường cần \(\#\) không xuất hiện trong P hoặc T.

Nếu đề cho mọi ký tự ASCII in được, `#` không còn an toàn chỉ vì nó ít gặp.

### 10.1. Chọn một byte vắng mặt khi có thể

Nếu có một miền byte được cho phép và vẫn còn byte ngoài dữ liệu, có thể tìm một byte không xuất hiện ở bất kỳ phần nào sẽ ghép.

Nhưng:

- Phải kiểm tra trên tất cả các phần liên quan.
- Có thể không còn byte trống nếu dữ liệu chứa đủ 256 giá trị.
- Byte được chọn có thể khó biểu diễn trong cách đọc token hoặc dòng.

Không giả định byte 0 luôn vắng mặt nếu đề cho dữ liệu nhị phân.

### 10.2. Mở rộng miền bằng dãy số nguyên

Cách tổng quát cho dữ liệu byte:

- Mỗi byte b được mã hóa thành b + 1, trong khoảng 1 đến 256.
- Dùng số 0 làm dấu phân cách.
- Chạy thuật toán trên `vector<int>`.

~~~cpp
vector<int> joinWithSeparator(
    const string& pattern,
    const string& text
) {
    vector<int> sequence;
    sequence.reserve(pattern.size() + 1 + text.size());

    for (unsigned char ch : pattern) {
        sequence.push_back(static_cast<int>(ch) + 1);
    }

    sequence.push_back(0);

    for (unsigned char ch : text) {
        sequence.push_back(static_cast<int>(ch) + 1);
    }

    return sequence;
}
~~~

Ngay cả khi dữ liệu chứa byte NUL bằng 0, nó được mã hóa thành 1, vẫn khác dấu phân cách 0.

Nếu cần nhiều dấu phân cách khác nhau, có thể dành các số âm riêng cho chúng trong khi mã dữ liệu vẫn dương. Số lượng và tính khác nhau của dấu phân cách phải đáp ứng lập luận của thuật toán cụ thể.

### 10.3. Chọn thuật toán không cần ghép

KMP trực tiếp giữ mảng prefix của mẫu và quét văn bản, không cần dấu phân cách nhân tạo.

Nếu yêu cầu chỉ là tìm một mẫu, đây có thể là cách tránh hẳn vấn đề lựa chọn sentinel. Tuy nhiên, mẫu rỗng vẫn cần xử lý riêng trước khi truy cập mẫu.

Việc loại dấu phân cách không loại mọi trường hợp biên của chuỗi.

## 11. Chuỗi rỗng là một giá trị hợp lệ

Gọi \(\varepsilon\) là chuỗi rỗng. Nó có độ dài 0 và không chứa ký tự nào.

Một số tính chất:

\[
S+\varepsilon=\varepsilon+S=S.
\]

Chuỗi rỗng là tiền tố và hậu tố của mọi chuỗi. Đoạn rỗng \([i,i)\) hợp lệ tại mỗi ranh giới \(0\le i\le n\).

Các tính chất cụ thể như “mẫu rỗng xuất hiện bao nhiêu lần” hoặc “từ rỗng có nằm trong từ điển không” cần tuân theo định nghĩa của bài.

### 11.1. Quy ước tìm mẫu rỗng

Một quy ước toán học phổ biến là mẫu rỗng xuất hiện tại mọi ranh giới:

\[
0,1,\ldots,n.
\]

Có \(n+1\) lần xuất hiện, kể cả khi n = 0 thì có một lần tại 0.

Chương trình ở mục 13 dùng quy ước này.

Nếu đề cấm mẫu rỗng hoặc định nghĩa khác, làm theo đề. Không lấy hành vi ngẫu nhiên của một đoạn mã truy cập P[0] làm định nghĩa.

### 11.2. Hệ quả với các thuật toán

| Cấu trúc hoặc thao tác | Điều cần xét khi chuỗi rỗng |
|---|---|
| Truy cập s[0], front(), back() | Không có phần tử dữ liệu để đọc |
| Prefix function | Mảng kết quả rỗng; không gọi pi.back() |
| Tìm mẫu | Nhánh mẫu rỗng đặt trước truy cập mẫu |
| Hash đoạn | Hash của [i,i) thường bằng 0; vẫn giữ độ dài |
| Trie | Gốc có thể là điểm kết thúc từ rỗng nếu đề cho phép |
| Quy hoạch động hai chuỗi | Hàng và cột ứng với độ dài 0 cần giá trị cơ sở |
| Đảo hoặc kiểm tra đối xứng | Tránh khởi tạo chỉ số cuối sai; chuỗi rỗng thường được coi đối xứng |

Việc `s[s.size()]` có một số quy định riêng trong giao diện `std::string` không làm vị trí đó trở thành một ký tự dữ liệu. Không dùng nó để chứng minh mẫu chưa rỗng hoặc để thay cho kiểm tra giới hạn thuật toán.

### 11.3. Không tự thêm phần tử để tránh xử lý rỗng

Thêm dấu cách, thêm ký tự `#` hoặc thay rỗng bằng từ `EMPTY` sẽ đổi nội dung, trừ khi đó là cách biểu diễn được đề quy định.

Có thể dùng một giá trị hiển thị như `<rỗng>` khi mô tả ví dụ, nhưng giá trị ấy không tự thuộc đầu vào.

Chương trình phải phân biệt dữ liệu rỗng với một chuỗi chứa các ký tự viết chữ “rỗng”.

## 12. Chỉ số và độ dài: tránh lỗi không dấu

`string::size()` trả về một kiểu không dấu. Vì thế:

~~~cpp
size_t last = s.size() - 1;
~~~

không cho -1 khi s rỗng; phép trừ bị quấn trong miền số không dấu.

Một vòng lặp ngược như:

~~~cpp
for (size_t i = s.size() - 1; i >= 0; --i) {
    // ...
}
~~~

cũng sai vì i không bao giờ nhỏ hơn 0 trong kiểu không dấu.

### 12.1. Cách duyệt ngược an toàn

~~~cpp
for (size_t i = s.size(); i > 0; --i) {
    char ch = s[i - 1];
    // Xử lý ch.
}
~~~

Nếu chuỗi rỗng, vòng lặp không chạy.

Hoặc dùng iterator ngược:

~~~cpp
for (auto it = s.rbegin(); it != s.rend(); ++it) {
    char ch = *it;
    // Xử lý ch.
}
~~~

### 12.2. Chỉ trừ độ dài khi đã biết thứ tự

Muốn xét vị trí bắt đầu của mẫu P trong T, không viết ngay:

~~~cpp
size_t limit = text.size() - pattern.size();
~~~

nếu mẫu có thể dài hơn văn bản.

Cần:

~~~cpp
if (pattern.size() > text.size()) {
    // Không có lần xuất hiện của mẫu không rỗng.
} else {
    size_t limit = text.size() - pattern.size();
    // Dùng limit.
}
~~~

Nếu dùng `int` vì giới hạn đề nhỏ, ép độ dài sau khi đã biết nó nằm trong miền int. Đổi kiểu không thay thế việc kiểm tra giới hạn của bài.

### 12.3. Chốt một quy ước đoạn nội bộ

Đoạn nửa mở \([l,r)\) có các ưu điểm:

- Độ dài bằng r - l.
- Đoạn rỗng được biểu diễn bằng l = r.
- Đoạn toàn bộ là [0,n).
- Hai đoạn kề nhau [l,k), [k,r) ghép thành [l,r).

Dùng đoạn đóng cũng có thể đúng, nhưng chuỗi rỗng thường cần biểu diễn riêng. Chọn một quy ước và đổi đầu vào ở một chỗ, thay vì trộn lẫn trong các hàm.


## 13. Chương trình C++17 hoàn chỉnh theo hợp đồng rõ ràng

### 13.1. Đề bài minh họa

Dữ liệu đầu vào gồm:

1. Dòng đầu chứa số nguyên Q.
2. Dòng tiếp theo là văn bản T.
3. Q dòng tiếp theo, mỗi dòng là một mẫu P.

Quy định:

- T và mỗi P có thể rỗng.
- Mỗi chuỗi có thể chứa tab ASCII 9 và các byte ASCII in được từ 32 đến 126.
- Dấu cách đầu/cuối và tab đều là dữ liệu.
- Ký tự kết thúc bản ghi có thể là LF hoặc CRLF.
- CR và LF không được xuất hiện trong nội dung chuỗi.
- `?`, `*`, `#`, dấu nháy và gạch chéo ngược đều là ký tự bình thường.
- So khớp chính xác, phân biệt chữ hoa/thường.
- Các lần xuất hiện được phép chồng lấn.
- Mẫu rỗng xuất hiện tại mọi ranh giới 0 đến \(|T|\).

Giới hạn:

\[
0\le |T|\le2000,
\]

\[
0\le Q\le30,
\]

\[
0\le |P_i|\le2000,
\]

\[
\sum_{i=1}^{Q}(|P_i|+1)\le5000.
\]

Với mỗi mẫu, in hai dòng:

- Dòng thứ nhất là số lần xuất hiện.
- Dòng thứ hai là các vị trí bắt đầu 0-based theo thứ tự tăng, cách nhau bằng một dấu cách. Nếu không có vị trí, dòng này rỗng.

Mục tiêu minh họa là xử lý đầu vào và trường hợp biên. Với giới hạn trên, so trực tiếp từng vị trí là đủ; không cần thêm một thuật toán chuỗi phức tạp để che phần xử lý dữ liệu.

### 13.2. Mã nguồn

~~~cpp
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

bool readLineRecord(istream& input, string& line) {
    if (!getline(input, line)) {
        return false;
    }

    // Theo hợp đồng: CR chỉ có thể thuộc CRLF kết thúc dòng.
    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }

    return true;
}

vector<int> findExactOccurrences(
    const string& text,
    const string& pattern
) {
    int n = static_cast<int>(text.size());
    int m = static_cast<int>(pattern.size());
    vector<int> positions;

    if (m == 0) {
        for (int start = 0; start <= n; ++start) {
            positions.push_back(start);
        }
        return positions;
    }

    if (m > n) {
        return positions;
    }

    for (int start = 0; start <= n - m; ++start) {
        bool equal = true;

        for (int offset = 0; offset < m; ++offset) {
            if (text[start + offset] != pattern[offset]) {
                equal = false;
                break;
            }
        }

        if (equal) {
            positions.push_back(start);
        }
    }

    return positions;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string header;
    if (!readLineRecord(cin, header)) {
        return 0;
    }

    istringstream parser(header);
    int queryCount;

    if (!(parser >> queryCount)) {
        return 0;
    }

    string text;
    if (!readLineRecord(cin, text)) {
        return 0;
    }

    for (int query = 0; query < queryCount; ++query) {
        string pattern;

        if (!readLineRecord(cin, pattern)) {
            return 0;
        }

        vector<int> positions =
            findExactOccurrences(text, pattern);

        cout << positions.size() << '\n';

        for (size_t i = 0; i < positions.size(); ++i) {
            if (i > 0) {
                cout << ' ';
            }
            cout << positions[i];
        }

        cout << '\n';
    }

    return 0;
}
~~~

Chương trình giả sử dữ liệu đáp ứng các giới hạn và bảng chữ cái của đề minh họa. Các phép ép độ dài sang int hợp lệ vì độ dài không quá 2000.

Việc trả về khi thiếu một bản ghi chỉ ngăn sử dụng dữ liệu không đọc được; nó không coi đầu vào thiếu là một mẫu rỗng.

### 13.3. Ví dụ với mẫu rỗng và dấu cách

Đầu vào:

~~~text
5
a b a b
a b

 
#
a
~~~

Để tránh nhầm các dòng khó nhìn, năm mẫu theo thứ tự là:

| Thứ tự | Nội dung mẫu |
|---|---|
| 1 | Ba ký tự: a, dấu cách, b |
| 2 | Chuỗi rỗng |
| 3 | Đúng một dấu cách |
| 4 | Ký tự # |
| 5 | Ký tự a |

Văn bản dài 7, các vị trí:

~~~text
Chỉ số: 0 1 2 3 4 5 6
Dữ liệu: a ␠ b ␠ a ␠ b
~~~

Ký hiệu `␠` ở dòng mô tả chỉ dùng để nhìn thấy dấu cách, không thuộc dữ liệu đầu vào.

Đầu ra:

~~~text
2
0 4
8
0 1 2 3 4 5 6 7
3
1 3 5
0

2
0 4
~~~

Dòng rỗng sau `0` là dòng danh sách vị trí của mẫu `#`.

### 13.4. Vì sao chương trình giữ đúng hợp đồng?

- Đọc dòng số riêng rồi phân tích số, nên không để dấu xuống dòng của trường Q làm mất dòng T.
- Không dùng `ws` trước khi đọc chuỗi.
- Không bỏ dấu cách hoặc tab đầu/cuối.
- Chỉ bỏ CR cuối theo quy định CRLF và miền dữ liệu đã nêu.
- Không dùng một ký tự thật làm dấu phân cách nhân tạo.
- So trực tiếp các phần tử, nên `?` và `*` không có nghĩa wildcard.
- Xử lý mẫu rỗng trước mọi truy cập pattern[offset].
- Kiểm tra m > n trước khi dùng n - m làm giới hạn.
- Không thay đổi hoa/thường.
- Không dùng hash, nên phép so này không có rủi ro va chạm.

### 13.5. Độ phức tạp

Với một mẫu dài m, tìm trực tiếp có cận:

\[
O((n+1)(m+1)).
\]

Cận này bao gồm cả trường hợp m = 0 và chi phí ghi nhận vị trí. Nếu m > n, hàm trả nhanh sau khi đã nhận chuỗi mẫu.

Với nhiều mẫu, đặt:

\[
A=\sum_{i=1}^{Q}(|P_i|+1).
\]

Thời gian xử lý các phép so và vị trí là:

\[
O((n+1)A),
\]

ngoài phần đọc dữ liệu. Theo giới hạn minh họa, cận số bước cơ bản ở mức khoảng mười triệu, phù hợp cho một cài đặt so trực tiếp.

Chương trình chỉ giữ văn bản, một mẫu và danh sách vị trí của mẫu đó:

\[
O(n+\max_i|P_i|)
\]

bộ nhớ phụ thuộc dữ liệu, vì một danh sách vị trí có nhiều nhất n + 1 phần tử.

Nếu tăng giới hạn, có thể thay hàm tìm bằng KMP để đạt \(O(n+m)\) cho mỗi mẫu. Phần đọc dòng và quy ước mẫu rỗng vẫn phải giữ đúng; đổi thuật toán tìm không sửa lỗi đọc dữ liệu.

## 14. Dữ liệu nhị phân và byte NUL

Bài minh họa ở trên không cho dữ liệu nhị phân. Tuy nhiên, cần biết giới hạn của cách đọc dòng và cách dùng chuỗi.

### 14.1. std::string có thể chứa byte 0

Một `std::string` có thể chứa byte NUL ở giữa và vẫn biết độ dài đầy đủ.

Ví dụ tạo bằng độ dài tường minh:

~~~cpp
string s("a\0b", 3);
~~~

s có ba phần tử: a, byte 0, b.

Cách tạo:

~~~cpp
string s = "a\0b";
~~~

dùng constructor nhận chuỗi C kết thúc bằng NUL, nên chỉ lấy phần trước byte 0 đầu tiên.

Tương tự, các hàm theo chuỗi C như `strlen` dừng ở NUL. Không dùng chúng để tính độ dài một dãy byte có thể chứa 0.

### 14.2. Đầu ra cũng cần giữ độ dài

Xuất một đối tượng `std::string` bằng:

~~~cpp
cout << s;
~~~

xử lý nội dung theo độ dài chuỗi. Xuất con trỏ:

~~~cpp
cout << s.c_str();
~~~

đi theo quy ước chuỗi C và dừng ở NUL.

Với dữ liệu nhị phân, thường dùng phương thức ghi có độ dài tường minh:

~~~cpp
cout.write(s.data(), static_cast<streamsize>(s.size()));
~~~

Việc byte 0 hoặc byte điều khiển không nhìn thấy rõ trên màn hình không có nghĩa nó không nằm trong kết quả.

### 14.3. Đọc theo độ dài

Nếu định dạng nói “đọc n byte tiếp theo”, có thể dùng `read` và kiểm tra số byte đã đọc:

~~~cpp
string payload(n, '\0');

cin.read(
    payload.data(),
    static_cast<streamsize>(n)
);

if (cin.gcount() != static_cast<streamsize>(n)) {
    // Thiếu dữ liệu.
}
~~~

Trong C++17, `data()` của chuỗi không const cho phép ghi vào các phần tử của chuỗi đã có kích thước thích hợp.

Trước khi đọc payload, phải xử lý chính xác các byte phân cách giữa trường n và payload theo định dạng. Nếu dùng `cin >> n` rồi đọc ngay, dấu xuống dòng còn lại có thể bị đọc thành byte dữ liệu đầu tiên.

Không dùng `ws` để bỏ phân cách khi payload có thể bắt đầu bằng dấu cách hoặc xuống dòng. Nó có thể nuốt mất một phần nội dung.

### 14.4. Chế độ luồng và dữ liệu nguyên byte

Khi đề yêu cầu byte chính xác, cần biết môi trường có chuyển đổi dòng trong luồng văn bản không. Với đọc tệp nhị phân, chế độ binary tránh các chuyển đổi văn bản do môi trường áp dụng.

Các bài thi chuỗi thông thường chỉ cho token hoặc dòng văn bản; không cần thêm xử lý nhị phân nếu đề không yêu cầu. Cần nhận ra ranh giới giữa hai loại hợp đồng để không dùng một hàm “đọc mọi chuỗi” cho cả hai.

## 15. Chuẩn hóa chỉ khi đề yêu cầu

Chuẩn hóa có thể là một phần hợp lệ của bài toán, nhưng phải tách rõ dữ liệu gốc và dữ liệu đã biến đổi.

### 15.1. Không phân biệt hoa/thường trong ASCII

Nếu đề chỉ yêu cầu coi `A` và `a` như nhau trong ASCII, có thể đổi chữ hoa ASCII thành chữ thường:

~~~cpp
unsigned char foldAscii(unsigned char ch) {
    if ('A' <= ch && ch <= 'Z') {
        return static_cast<unsigned char>(ch - 'A' + 'a');
    }

    return ch;
}
~~~

Hàm này không tuyên bố xử lý mọi chữ cái Unicode. Nó đúng với miền ASCII đã nêu.

Phải áp dụng cùng quy tắc cho cả mẫu và văn bản. Chỉ chuẩn hóa một phía sẽ làm phép so không nhất quán.

### 15.2. Biến đổi có thể làm đổi vị trí

Giả sử đề yêu cầu bỏ dấu gạch nối trước khi tìm mẫu:

~~~text
Dữ liệu gốc: a-b-c
Sau lọc:    abc
~~~

Mẫu `bc` bắt đầu tại 1 trong chuỗi đã lọc, nhưng ký tự b ở vị trí 2 trong chuỗi gốc.

Nếu đề hỏi vị trí gốc, cần giữ ánh xạ:

~~~text
Chỉ số sau lọc: 0 1 2
Chỉ số gốc:     0 2 4
~~~

Không trả trực tiếp chỉ số trên chuỗi đã chuẩn hóa nếu định nghĩa đầu ra dùng dữ liệu gốc.

Các phép chuẩn hóa phức tạp có thể thay đổi số mã theo nhiều cách. Cần xác định rõ đề muốn vị trí bắt đầu, khoảng bao phủ gốc hay một loại ánh xạ khác.

### 15.3. Lọc ký tự khác thay ký tự

Với T = `a-b`:

- Xóa `-` tạo `ab`.
- Thay `-` bằng dấu cách tạo `a b`.
- Tách theo `-` tạo hai token `a` và `b`.

Ba thao tác cho ba dãy khác nhau và có thể thay đổi việc mẫu xuất hiện.

Không coi các thao tác này tương đương chỉ vì cùng có mục tiêu “bỏ qua dấu câu”. Quy tắc của đề phải quyết định biến đổi cụ thể.


## 16. Bộ ca kiểm thử từ hợp đồng của đề

Không chỉ thử các từ chỉ có chữ thường. Bộ kiểm thử cần bao phủ những phân biệt mà cách đọc và cách biểu diễn có thể làm mất.

### 16.1. Rỗng và khoảng trắng

| Văn bản | Mẫu | Kết quả theo quy ước của chương trình |
|---|---|---|
| Rỗng | Rỗng | Một vị trí 0 |
| abc | Rỗng | 0, 1, 2, 3 |
| Rỗng | a | Không có |
| Một dấu cách | Một dấu cách | Vị trí 0 |
| Hai dấu cách | Một dấu cách | Vị trí 0 và 1 |
| a, một dấu cách | Một dấu cách | Vị trí 1 |
| Một dấu cách, a | a | Vị trí 1 |

Một dòng có một dấu cách khác dòng rỗng. Khi viết ca kiểm thử thủ công, có thể ghi thêm bảng byte để tránh trình soạn thảo hoặc người đọc bỏ sót dấu cách.

Không đưa ký hiệu mô tả `␠` vào tệp rồi coi nó là byte 32.

### 16.2. Ký tự có vẻ mang cú pháp

Thử văn bản và mẫu chứa:

~~~text
# $ ? * . [ ] ( ) " ' \ /
~~~

Tùy hợp đồng, các ký hiệu có thể là dữ liệu thường. Với chương trình minh họa:

- Mẫu `a*b` chỉ khớp đúng ba ký tự a, *, b.
- Mẫu `?` chỉ khớp dấu hỏi.
- Mẫu `\n` là hai ký tự nếu tệp thật sự chứa gạch chéo ngược rồi n.
- Dấu nháy là một phần dữ liệu nếu nằm trên dòng mẫu.

Ca này phát hiện việc vô tình dùng wildcard, biểu thức chính quy hoặc parser có cú pháp khác với đề.

### 16.3. Hoa/thường và miền ánh xạ

Với T = `aA0a`:

- Mẫu `a` xuất hiện tại 0 và 3.
- Mẫu `A` xuất hiện tại 1.
- Mẫu `0` xuất hiện tại 2.

Nếu chương trình được viết cho bảng chữ cái 26 chữ thường nhưng đề cho dữ liệu này, nó cần một biểu diễn khác. Không chỉ sửa phép so mà giữ nguyên các truy cập mảng chỉ hợp lệ cho `a..z`.

Khi đề có dữ liệu byte, thử byte có giá trị lớn hơn 127 để phát hiện lỗi `char` âm. Không dùng dữ liệu ngoài miền đề minh họa để đánh giá chương trình chỉ cam kết ASCII; ca đó dành cho một phiên bản được giao hợp đồng byte rộng hơn.

### 16.4. Ranh giới và độ dài

Cần có:

- Mẫu dài hơn văn bản.
- Mẫu bằng toàn bộ văn bản.
- Chỉ khớp ở đầu.
- Chỉ khớp ở cuối.
- Các lần xuất hiện chồng lấn.
- Chuỗi dài một.
- Số truy vấn bằng 0 nếu đề cho phép.

Ví dụ `aaa` trong `aaaa` có vị trí 0 và 1. Chỉ báo vị trí 0 là sai với yêu cầu mọi lần xuất hiện.

### 16.5. Hình thức bản ghi

Trong môi trường kiểm tra phù hợp, thử:

- Tệp dùng LF.
- Tệp dùng CRLF khi hợp đồng cho phép.
- Dòng cuối có nội dung nhưng không có LF ở cuối tệp.
- Bản ghi rỗng được biểu diễn thật sự.
- Thiếu một bản ghi, để phân biệt với bản ghi rỗng.

Dữ liệu thiếu là ca kiểm tra cách xử lý đầu vào không đầy đủ, không phải một đầu vào hợp lệ để chương trình suy ra kết quả bình thường.

## 17. Quan sát dữ liệu khi ký tự không nhìn thấy rõ

### 17.1. In độ dài và mã phần tử

Trong gỡ lỗi cục bộ, một hàm mô tả byte có thể giúp phân biệt dữ liệu:

~~~cpp
void showBytes(const string& s) {
    cerr << "length=" << s.size() << " bytes:";

    for (unsigned char ch : s) {
        cerr << ' ' << static_cast<int>(ch);
    }

    cerr << '\n';
}
~~~

Ví dụ:

~~~text
length=0 bytes:
length=1 bytes: 32
length=2 bytes: 92 110
length=2 bytes: 97 13
~~~

Lần lượt là:

1. Chuỗi rỗng.
2. Một dấu cách.
3. Gạch chéo ngược rồi n.
4. a rồi CR.

Các dòng có thể trông gần giống nhau khi in thẳng ra màn hình nhưng là dữ liệu khác.

Dùng `cerr` hoặc cơ chế gỡ lỗi cục bộ để không trộn thông tin này vào đầu ra mà hệ thống chấm yêu cầu.

### 17.2. Theo dõi riêng độ dài được khai báo và độ dài đã đọc

Nếu đề có trường độ dài n:

- Đọc n theo định dạng.
- Đọc dữ liệu theo quy tắc được mô tả.
- Trong kiểm tra cục bộ, đối chiếu độ dài thật với n theo đúng đơn vị.

Nếu n đếm ký tự Unicode mà `size()` đếm byte UTF-8, hai số có thể khác mà không phải dữ liệu lỗi. Đơn vị cần được xác định trước khi viết điều kiện kiểm tra.

Nếu n đếm byte, nhưng cách đọc token bỏ mất dấu cách, độ dài không khớp là dấu hiệu lỗi parser.

### 17.3. Tách lỗi đọc khỏi lỗi thuật toán

Một quy trình ngắn:

1. Kiểm tra số bản ghi đã đọc.
2. Kiểm tra độ dài và mã byte trên phản ví dụ nhỏ.
3. Kiểm tra ánh xạ bảng chữ cái.
4. Sau đó mới theo dõi trạng thái thuật toán.

Nếu mẫu dự định là `a b` nhưng mẫu thật trong biến chỉ là `a`, không cần sửa bước chuyển lui của KMP hoặc công thức hash. Lỗi nằm trước khi thuật toán bắt đầu.

## 18. Đọc phản hồi từ hệ thống chấm

### 18.1. Wrong Answer trên ca có khoảng trắng

Kiểm tra:

- Có đọc bằng `>>` thay vì đọc dòng không?
- Có dùng `ws` trước `getline` không?
- Có trim toàn bộ chuỗi không?
- Có bỏ qua dòng rỗng bằng một vòng lặp không?
- Có mất CR hoặc giữ CR sai với hợp đồng không?

Chỉ bỏ ký tự phân cách mà đề quy định. Dấu cách cuối có thể là dữ liệu thật.

### 18.2. Wrong Answer trên ca đặc biệt hoặc bảng chữ cái rộng

Kiểm tra:

- Ký tự `#` có bị dùng làm sentinel dù xuất hiện trong dữ liệu không?
- Dấu `?` hoặc `*` có bị hiểu thành wildcard không?
- Ký tự có bị chuyển hoa/thường ngoài yêu cầu không?
- Có dùng chỉ số `ch - 'a'` cho một ký tự không phải chữ thường không?
- Hai dãy có được nén bằng cùng ánh xạ không?

Một ca có ký tự đặc biệt không nhất thiết đòi một thuật toán mới. Nhiều khi chỉ cần giữ nguyên nó như một phần tử thường và sửa cách biểu diễn.

### 18.3. Runtime Error trên chuỗi rỗng

Các điểm dễ lỗi:

- `s.front()` hoặc `s.back()` khi s rỗng.
- `pi.back()` khi mảng prefix rỗng.
- `pattern[j]` trước nhánh mẫu rỗng.
- `size() - 1` bị quấn trong kiểu không dấu.
- Truy cập mảng bằng mã ký tự âm hoặc chỉ số ngoài bảng.

Việc đầu vào mẫu không có dòng trống không chứng minh chuỗi rỗng không xuất hiện trong ca ẩn. Dựa vào ràng buộc của đề, không dựa vào vài ví dụ.

### 18.4. Time Limit Exceeded hoặc Memory Limit Exceeded

Xử lý bảng chữ cái cũng ảnh hưởng chi phí:

- Tăng bảng 26 lên 256 ở mỗi nút trie làm tăng bộ nhớ.
- Nén dữ liệu có thể thêm chi phí sắp xếp hoặc tra cứu.
- Giải mã hoặc chuẩn hóa văn bản cần tính vào thời gian.
- Dùng cách so trực tiếp chỉ phù hợp khi tổng giới hạn đủ nhỏ.
- Tạo nhiều bản sao chuỗi để lọc hoặc cắt đoạn có thể tốn thời gian và bộ nhớ.

Trước khi đổi thuật toán, đo đúng số đối tượng và kích thước cấu trúc sau ánh xạ.

## 19. Bài tập tự thực hành

### 19.1. Đề bài

**Bài 1 — Chọn cách đọc.**

Với mỗi định dạng, chọn cách đọc phù hợp và nêu một cách đọc sẽ làm mất dữ liệu:

1. Một từ chỉ gồm chữ thường, độ dài ít nhất 1.
2. Một dòng có thể rỗng và có dấu cách đầu/cuối.
3. Một dãy đúng n byte, có thể chứa LF và NUL.
4. Một chuỗi trong dấu nháy, với quy tắc `\"` biểu diễn dấu nháy bên trong.

**Bài 2 — Dòng số và dòng dữ liệu.**

Đầu vào có số nguyên Q trên dòng đầu, sau đó là Q chuỗi theo dòng, có thể rỗng.

Một lời giải đọc Q bằng `cin >> Q` rồi dùng:

~~~cpp
for (int i = 0; i < Q; ++i) {
    getline(cin >> ws, s);
}
~~~

Tại sao cách này có thể sai? Nêu hai cách tổ chức đọc đúng với hợp đồng này.

**Bài 3 — Rỗng và một dấu cách.**

Văn bản T gồm đúng ba phần tử:

~~~text
a, dấu cách, a
~~~

Theo quy ước mẫu rỗng xuất hiện tại mọi ranh giới, tìm danh sách vị trí cho:

1. Mẫu rỗng.
2. Mẫu gồm một dấu cách.
3. Mẫu `a`.
4. Mẫu `a a`.
5. Mẫu gồm hai dấu cách.

**Bài 4 — Sentinel.**

P và T có thể chứa mọi byte từ 0 đến 255.

1. Có thể bảo đảm chọn được một byte không xuất hiện trong cả hai không?
2. Đề xuất cách mã hóa vào dãy số nguyên để có một sentinel riêng.
3. Nếu cần ba sentinel khác nhau, chọn mã như thế nào?

**Bài 5 — Tìm lỗi kiểu dữ liệu.**

Phân tích ba đoạn mã:

~~~cpp
int frequency[256] = {};
for (char ch : s) {
    ++frequency[ch];
}
~~~

~~~cpp
for (size_t i = s.size() - 1; i >= 0; --i) {
    cout << s[i];
}
~~~

~~~cpp
bool letter = isalpha(ch);
~~~

Giả sử ch có kiểu char và dữ liệu có thể chứa byte lớn hơn 127. Nêu vấn đề và cách sửa.

**Bài 6 — Unicode và vị trí.**

Một chuỗi UTF-8 gồm đúng ký tự `é` ở dạng U+00E9, theo sau bởi `a`.

1. Chuỗi có bao nhiêu byte?
2. Có bao nhiêu mã Unicode?
3. Vị trí byte 0-based của `a` là bao nhiêu?
4. Vị trí theo mã Unicode 0-based của `a` là bao nhiêu?
5. Đảo toàn bộ byte có chắc tạo chuỗi UTF-8 hợp lệ không?

**Bài 7 — Chuẩn hóa và chỉ số gốc.**

Theo đề, xóa dấu `-` trước khi tìm mẫu. Văn bản gốc là `x-a-b-a`, mẫu là `aba`.

1. Văn bản sau lọc là gì?
2. Mẫu bắt đầu ở đâu trên văn bản sau lọc?
3. Ký tự đầu của lần khớp tương ứng ở vị trí nào trên văn bản gốc?
4. Cần lưu dữ liệu gì để đổi chỉ số về gốc?

### 19.2. Gợi ý

- Bài 1: phân biệt token, dòng, dãy byte và cú pháp của một định dạng.
- Bài 2: `ws` không chỉ bỏ một dấu xuống dòng.
- Bài 3: ranh giới nằm cả trước phần tử đầu và sau phần tử cuối.
- Bài 4: miền số nguyên có thể mở rộng hơn miền byte.
- Bài 5: kiểm tra giá trị âm và phép trừ không dấu.
- Bài 6: ký tự `é` dạng đã nêu dùng hai byte UTF-8.
- Bài 7: ghi lại chỉ số gốc mỗi khi giữ một ký tự sau lọc.

### 19.3. Lời giải đối chiếu

**Bài 1.**

1. Có thể dùng `cin >> s`. Đề không có khoảng trắng trong token và không có chuỗi rỗng.
2. Dùng `getline` ở đúng ranh giới dòng. `>>` làm mất khoảng trắng và không biểu diễn dòng rỗng; `ws` cũng có thể nuốt dữ liệu đầu chuỗi.
3. Đọc đúng n byte sau khi xử lý đúng phần phân cách của định dạng. `getline` dừng ở LF và `>>` dừng ở ký tự trắng nên không phù hợp.
4. Cần parser hiểu quy tắc dấu nháy và escape được cho. Đọc cả dòng chưa tự giải mã các dấu escape hoặc xác định đúng dấu nháy kết thúc.

**Bài 2.**

`ws` bỏ mọi ký tự trắng liên tiếp, nên có thể bỏ qua dòng rỗng và dấu cách đầu dữ liệu.

Hai cách đúng:

- Đọc Q bằng `>>`, bỏ phần còn lại của đúng dòng Q bằng `ignore` theo hợp đồng Q ở dòng riêng, rồi dùng `getline` không kèm `ws`.
- Đọc dòng Q bằng `getline`, phân tích Q trong dòng đó, rồi tiếp tục đọc Q dòng bằng `getline`.

Không bỏ các dòng rỗng trong vòng đọc chuỗi.

**Bài 3.**

T có độ dài 3, chỉ số phần tử 0, 1, 2.

| Mẫu | Vị trí |
|---|---|
| Rỗng | 0, 1, 2, 3 |
| Một dấu cách | 1 |
| a | 0, 2 |
| a a | 0 |
| Hai dấu cách | Không có |

Mẫu rỗng không đồng nhất với mẫu một dấu cách.

**Bài 4.**

1. Không. Hai chuỗi có thể chứa đủ mọi giá trị byte.
2. Mã byte b thành b + 1 trong miền 1 đến 256, dùng số 0 làm sentinel.
3. Có thể giữ miền dữ liệu dương và dùng 0, -1, -2 cho ba sentinel riêng, nếu thuật toán chỉ cần phép so trên các giá trị nguyên đó.

Khi thuật toán còn phụ thuộc thứ tự của sentinel, cần chọn thứ tự mã đáp ứng điều kiện riêng của thuật toán, không chỉ tính khác nhau.

**Bài 5.**

- Bảng tần suất có thể bị truy cập bằng chỉ số âm nếu char mang dấu. Duyệt bằng `unsigned char` hoặc ép sang kiểu đó trước khi lập chỉ số.
- Vòng lặp ngược sai với chuỗi rỗng và điều kiện `i >= 0` luôn đúng với kiểu không dấu. Dùng vòng từ `size()` xuống khi i > 0 rồi đọc s[i-1], hoặc iterator ngược.
- `isalpha` không được nhận một giá trị char âm tùy ý. Chuyển sang unsigned char trước khi gọi. Nếu đề chỉ cần chữ ASCII, kiểm tra đúng các khoảng ASCII và không dựa vào locale.

**Bài 6.**

- `é` dạng U+00E9 dùng hai byte; `a` dùng một byte. Tổng là 3 byte.
- Có hai mã Unicode.
- Vị trí byte của `a` là 2.
- Vị trí theo mã Unicode của `a` là 1.
- Đảo byte không bảo đảm UTF-8 hợp lệ vì làm đảo cả thứ tự byte bên trong `é`.

Không trả cùng một con số vị trí cho hai đơn vị đếm khác nhau.

**Bài 7.**

Văn bản gốc có các chỉ số:

~~~text
0 1 2 3 4 5 6
x - a - b - a
~~~

Sau lọc là `xaba`. Mẫu `aba` bắt đầu tại 1 trong chuỗi sau lọc, tương ứng chỉ số 2 của văn bản gốc.

Ánh xạ cần giữ:

~~~text
Chỉ số sau lọc: 0 1 2 3
Chỉ số gốc:     0 2 4 6
~~~

Nếu đề còn yêu cầu khoảng gốc bao phủ lần khớp, có thể lấy thông tin các chỉ số gốc của đầu và cuối theo định nghĩa đầu ra. Khoảng đó có thể chứa các dấu đã bị lọc, nên không tự coi nó là một đoạn nguyên vẹn bằng mẫu trong dữ liệu gốc.

## 20. Quy trình trước khi cài một thuật toán chuỗi

1. Ghi rõ bảng chữ cái được cho, gồm cả khoảng trắng và byte điều khiển nếu có.
2. Xác định chuỗi là token, dòng hay dữ liệu theo độ dài.
3. Xác định chuỗi rỗng có hợp lệ và được biểu diễn thế nào.
4. Chốt đơn vị độ dài, vị trí và quy ước đoạn.
5. Chọn cách ánh xạ, bảo đảm mọi phần tử cho chỉ số hợp lệ.
6. Dành sentinel ngoài miền dữ liệu nếu thuật toán cần nó.
7. Xử lý rỗng và thứ tự độ dài trước các phép truy cập hoặc phép trừ.
8. Chỉ chuẩn hóa theo quy tắc đề yêu cầu, giữ ánh xạ vị trí nếu cần.
9. Thử dữ liệu chứa khoảng trắng, ký tự đặc biệt, rỗng và các ranh giới.
10. Khi có lỗi, kiểm tra dữ liệu thật đã đọc trước khi sửa trạng thái thuật toán.

Một bài chuỗi được giải đúng khi thuật toán vận hành trên đúng dãy mà đề định nghĩa. Việc giữ nguyên khoảng trắng, phân biệt byte với ký tự, dành sentinel riêng và xử lý chuỗi rỗng là những phần của tính đúng đó.
