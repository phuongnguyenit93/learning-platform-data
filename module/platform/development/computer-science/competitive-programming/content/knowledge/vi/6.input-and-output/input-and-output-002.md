# Xử lý khoảng trắng, dòng rỗng và dữ liệu có cấu trúc

Một chương trình có thuật toán đúng vẫn có thể đọc sai dữ liệu nếu coi mọi khoảng trắng là thứ được phép bỏ qua. Trong một dãy số, dấu cách và xuống dòng thường chỉ phân cách các token. Trong một dòng văn bản, khoảng trắng đầu dòng, cuối dòng hoặc một dòng rỗng có thể là dữ liệu thật.

Trước khi chọn cách đọc, cần xác định **ranh giới dữ liệu nằm ở token, ở dòng hay ở một ký tự phân cách cụ thể**. Sau đó phải giữ lại những ký tự mà hợp đồng đầu vào coi là nội dung.

Bài học dùng C++17 để minh họa đọc theo token, `getline`, việc chuyển giữa hai chế độ và cách tách một bản ghi có trường rỗng. Mục tiêu là giúp bạn xây một bộ đọc đúng mô hình, tự tạo ca kiểm thử và phân biệt lỗi nhập liệu với lỗi thuật toán khi bị chấm sai.

## 1. Khoảng trắng có hai vai trò khác nhau

### 1.1. Dấu phân cách giữa các token

Giả sử đề cho n số nguyên phân cách bằng khoảng trắng. Các cách viết sau có thể biểu diễn cùng ba giá trị nếu hợp đồng không yêu cầu ranh giới dòng riêng:

```text
1 2 3
```

và:

```text
1

2    3
```

Đọc số bằng `operator>>` bỏ qua khoảng trắng đầu vào theo quy tắc phân loại của luồng rồi đọc giá trị. Với cấu hình thường dùng cho dữ liệu thi ASCII, các dấu cách, tab và xuống dòng có vai trò phân cách.

```cpp
int first, second, third;
std::cin >> first >> second >> third;
```

Cách này phù hợp khi các giá trị được xác định bằng token, không cần biết chúng đã nằm trên những dòng nào.

### 1.2. Nội dung bên trong một dòng hoặc trường

Nếu đề yêu cầu đọc một dòng ghi chú, các chuỗi sau có thể khác nhau:

```text
Ada
  Ada
Ada  Lovelace
```

Dòng đầu không có khoảng trắng đầu; dòng thứ hai có hai khoảng trắng đầu; dòng cuối có hai khoảng trắng giữa hai từ.

Đọc bằng `cin >> text` chỉ lấy một token, không lấy toàn bộ dòng. Nó không phù hợp khi cần giữ các khoảng trắng ấy.

```cpp
std::string line;
std::getline(std::cin, line);
```

`getline` đọc đến dấu xuống dòng phân cách, lấy phần trước dấu đó vào chuỗi và loại dấu phân cách khỏi luồng. Các dấu cách và tab trong phần đã đọc được giữ lại.

### 1.3. Không có một lệnh “dọn khoảng trắng” đúng cho mọi đề

Bỏ khoảng trắng chỉ hợp lệ khi chúng không mang ý nghĩa trong mô hình. Một thao tác trim đầu cuối có thể làm đúng với trường số có cho phép khoảng trắng đệm, nhưng làm sai với một mật khẩu hoặc một dòng văn bản cần giữ nguyên.

Ngược lại, giữ mọi khoảng trắng rồi coi chúng là phần của một số cũng có thể không đúng nếu đề định nghĩa chúng chỉ là dấu phân cách.

Hãy ghi rõ quy tắc cho từng phần dữ liệu. Một đầu vào có thể chứa cả phần số theo token lẫn phần văn bản theo dòng.

## 2. Chọn đơn vị đọc từ định dạng đề

| Hợp đồng dữ liệu | Hướng đọc phù hợp | Điều cần giữ |
|---|---|---|
| Một dãy số, khoảng trắng tùy ý | `>>` cho từng số | Giá trị và thứ tự token |
| Một từ không chứa khoảng trắng | `>>` vào string | Toàn bộ token |
| Một dòng văn bản có thể chứa dấu cách | `getline` | Khoảng trắng bên trong và ở đầu cuối nếu có ý nghĩa |
| Có đúng n dòng, dòng có thể rỗng | Gọi `getline` đúng n lần sau khi xử lý phần đầu | Số lượng và vị trí các dòng rỗng |
| Mỗi dòng là một bản ghi | `getline`, rồi phân tích riêng dòng | Ranh giới bản ghi |
| Các trường phân cách bằng tab hoặc dấu đặc biệt | Đọc bản ghi rồi tách theo đúng dấu | Trường rỗng và quy tắc escape nếu được định nghĩa |
| Văn bản đọc đến hết tệp | Vòng lặp theo kết quả đọc | Không tạo thêm một bản ghi sau khi đọc thất bại |

Nếu đề dùng một dòng rỗng để kết thúc một khối, đó là một dấu phân cách có ý nghĩa. Nếu dòng rỗng là một bản ghi hợp lệ, không được dùng cùng quy tắc kết thúc ấy.

Các từ như “mỗi dòng”, “đúng n dòng”, “có thể rỗng” và “giữ nguyên” cần được đọc kỹ. Chúng quyết định có được bỏ qua dữ liệu trước lần đọc tiếp theo hay không.

## 3. Vì sao getline ngay sau >> có thể đọc một chuỗi rỗng?

### 3.1. Vị trí đọc sau một token số

Giả sử đầu vào là:

```text
2
first line
second line
```

Đoạn mã:

```cpp
int n;
std::cin >> n;
std::string line;
std::getline(std::cin, line);
```

Sau khi đọc n, dấu xuống dòng sau số 2 vẫn đang chờ trong luồng. Lần getline tiếp theo gặp dấu phân cách ngay, lấy phần trước nó là chuỗi rỗng và kết thúc. Nó chưa đọc `first line`.

Đây không phải getline tự bỏ mất một dòng văn bản. Hai cách đọc đã để vị trí luồng ở chỗ khác với điều người viết mã đang giả định.

### 3.2. Bỏ phần còn lại của dòng tiêu đề khi hợp đồng cho phép

Nếu đề quy định số n nằm trên một dòng riêng và không còn dữ liệu có nghĩa phía sau nó, có thể bỏ đến hết dòng ấy:

```cpp
#include <limits>

int n;
std::cin >> n;
std::cin.ignore(std::numeric_limits<std::streamsize>::max(), '\n');

for (int i = 0; i < n; ++i) {
    std::string line;
    std::getline(std::cin, line);
    // line là dòng dữ liệu thứ i, kể cả khi rỗng.
}
```

Phần ignore được thực hiện đúng một lần để chuyển khỏi dòng tiêu đề, không phải ở đầu mọi lượt đọc dòng.

Nếu sau n còn một trường văn bản có ý nghĩa trên chính dòng đó, ignore sẽ làm mất trường ấy. Vì vậy không dùng nó như một cách sửa chung cho mọi tình huống trộn `>>` và getline.

### 3.3. Vì sao bỏ đúng một ký tự có thể chưa đủ?

Một lệnh `cin.ignore()` mặc định chỉ bỏ một ký tự. Nếu sau n có vài dấu cách trước xuống dòng, nó có thể chỉ bỏ một dấu cách. Lần getline tiếp theo vẫn đọc phần còn lại của dòng tiêu đề.

Bỏ tới '\n' phù hợp khi cả phần còn lại của dòng tiêu đề được phép bỏ. Nếu cần giữ phần đó, phải đọc và phân tích nó theo một hợp đồng khác.

### 3.4. ws có thể bỏ nhiều hơn bạn muốn

Mẫu:

```cpp
std::getline(std::cin >> std::ws, line);
```

bỏ qua toàn bộ khoảng trắng liên tiếp trước khi bắt đầu getline. Nó có thể bỏ:

- Dấu xuống dòng còn lại sau token trước.
- Những dòng rỗng tiếp theo.
- Khoảng trắng đầu của dòng dữ liệu thật.

Mẫu này có thể đúng nếu đề yêu cầu dòng tiếp theo bắt đầu bằng một ký tự không phải khoảng trắng và các khoảng trắng trước đó chỉ là phân cách. Nó không đúng khi dòng rỗng hoặc khoảng trắng đầu dòng cần được bảo toàn.

Đừng chọn mẫu chỉ vì nó làm ví dụ không còn chuỗi rỗng. Hãy kiểm tra nó có đọc đúng miền đầu vào hay không.

## 4. Dòng rỗng, dòng chỉ có khoảng trắng và kết thúc tệp

### 4.1. Ba trường hợp khác nhau

| Tình huống | Kết quả cần phân biệt |
|---|---|
| Đọc thành công một dòng không có nội dung | `line.empty()` đúng |
| Đọc thành công một dòng gồm ba dấu cách | Chuỗi dài 3, không rỗng |
| Không còn một dòng để đọc | Thao tác đọc thất bại |

Một dòng gồm dấu xuống dòng vẫn là một dòng rỗng hợp lệ nếu đề cho phép. Không gọi nó là kết thúc tệp chỉ vì chuỗi nhận được có độ dài 0.

Nếu đề muốn bỏ qua cả dòng rỗng lẫn dòng chỉ có khoảng trắng, phải dùng định nghĩa đó rõ ràng. Không thay `line.empty()` bằng một phép trim tùy ý khi chưa đọc quy tắc.

### 4.2. Đọc đến hết tệp bằng kết quả của thao tác đọc

```cpp
std::string line;
while (std::getline(std::cin, line)) {
    // Xử lý một dòng đã đọc thành công.
}
```

Không dùng mẫu:

```cpp
while (!std::cin.eof()) {
    std::getline(std::cin, line);
    // Có thể xử lý dù lần đọc vừa thất bại.
}
```

Trạng thái hết tệp được phát hiện khi thao tác đọc gặp cuối luồng, không phải một lời hứa rằng lần đọc sắp tới sẽ thành công. Kiểm tra trực tiếp kết quả đọc tránh tạo thêm một bản ghi không tồn tại.

### 4.3. Dòng cuối không nhất thiết có ký tự xuống dòng

Nếu dòng cuối còn dữ liệu rồi gặp hết tệp, getline vẫn có thể trả thành công cho phần dữ liệu đó. Vòng `while (getline(...))` xử lý nó như một dòng cuối bình thường.

Một tệp kết thúc ngay sau dấu xuống dòng cuối không tự có thêm một dòng rỗng để xử lý. Muốn biểu diễn một dòng rỗng thật ở cuối phần dữ liệu, cần có cấu trúc phân cách tương ứng với dòng ấy.

Với đầu vào quy định đúng n dòng, gọi đọc đúng n lần và xử lý thất bại nếu thiếu dữ liệu theo yêu cầu công cụ của bạn. Đề thi thường bảo đảm hợp lệ; không cần phát minh giá trị thay thế cho một dòng không tồn tại.

### 4.4. Lỗi chuyển số không giống hết tệp

Nếu đang đọc số mà token tiếp theo không chuyển thành số hợp lệ, luồng có thể đặt trạng thái lỗi và các lần đọc sau không tiếp tục như bình thường.

Gọi `clear()` chỉ xóa trạng thái lỗi, không tự loại phần dữ liệu đã gây lỗi. Một cơ chế phục hồi phải biết bỏ hoặc xử lý phần nào theo định dạng. Trong bài được bảo đảm chỉ có số, lỗi ấy thường là dấu hiệu bạn đã đọc sai cấu trúc đầu vào.

Không dùng vòng lặp xóa lỗi và thử lại vô hạn khi vị trí luồng không thay đổi.

## 5. Ranh giới dòng có thể là một phần của cấu trúc

### 5.1. Không để token của dòng sau bù cho dòng trước

Giả sử mỗi dòng là một lệnh, như:

```text
ADD 3 5
PRINT
```

Nếu cú pháp quy định ADD có đúng hai số còn PRINT không có số, đọc từng dòng rồi phân tích bằng `istringstream` giúp giữ đúng phạm vi một lệnh.

Một bộ đọc chỉ cố lấy thêm số từ toàn luồng có thể vô tình lấy token của dòng sau nếu bản ghi trước thiếu trường. Dữ liệu thi có thể được bảo đảm hợp lệ, nhưng thiết kế theo dòng vẫn giúp mã thể hiện đúng mô hình và thuận tiện truy vết.

### 5.2. istringstream phù hợp với các trường theo khoảng trắng trong một dòng

```cpp
#include <sstream>

std::string line;
std::getline(std::cin, line);
std::istringstream input(line);

std::string command;
int left, right;
if (input >> command >> left >> right) {
    // Đã đọc các trường cần cho kiểu lệnh này.
}
```

Nếu định dạng yêu cầu không có trường thừa, có thể thử đọc thêm một token và phát hiện nội dung ngoài hợp đồng. Tuy nhiên, nếu phần cuối dòng là văn bản tự do, không thể coi mọi token thêm là lỗi; phải biết ranh giới của phần tự do.

`istringstream` cũng dùng quy tắc đọc token như một luồng thông thường. Nó không tự giữ các trường rỗng phân cách bằng tab nếu bạn chỉ dùng `>>` cho từng trường.

### 5.3. Dấu phân cách cụ thể khác với khoảng trắng tùy ý

Một bản ghi gồm ba trường phân cách bằng tab không giống ba token phân cách bằng khoảng trắng. Hai tab liên tiếp có thể biểu diễn một trường ở giữa rỗng. Một tab ở cuối có thể biểu diễn trường cuối rỗng.

Nếu đọc bằng `>>`, các tab sẽ bị gộp vai trò như dấu cách và trường rỗng biến mất. Cần tách theo ký tự '\t' khi định dạng nói tab có ý nghĩa cấu trúc.

Tương tự, tách theo dấu phẩy đơn giản chỉ đúng khi trường không có dấu phẩy hoặc quy tắc bao, escape. CSV có trường được đặt trong dấu nháy là một định dạng khác với “mọi dấu phẩy đều là ranh giới”. Không tự dùng một bộ tách chuỗi đơn giản để tuyên bố xử lý mọi dạng dữ liệu có dấu phẩy.

## 6. Giữ các trường rỗng khi tách bản ghi

Giả sử định dạng đơn giản quy định mọi dấu `|` là dấu phân cách, không có escape và không có ký tự này bên trong trường. Chuỗi:

```text
A||C|
```

có bốn trường:

```text
"A", "", "C", ""
```

Một vòng tách phải giữ cả khoảng giữa hai dấu liên tiếp và phần sau dấu cuối. Không dùng việc “không đọc được token nữa” làm lý do tự bỏ trường cuối rỗng.

Một cách tách trong C++17:

```cpp
std::vector<std::string> splitKeepingEmpty(const std::string& text,
                                          char delimiter) {
    std::vector<std::string> fields;
    size_t start = 0;

    while (true) {
        size_t position = text.find(delimiter, start);
        if (position == std::string::npos) {
            fields.push_back(text.substr(start));
            break;
        }
        fields.push_back(text.substr(start, position - start));
        start = position + 1;
    }
    return fields;
}
```

Nếu text là chuỗi rỗng, hàm trả một trường rỗng. Đó là quy ước rõ của hàm; một định dạng coi bản ghi rỗng là không có trường sẽ cần xử lý khác.

Hàm tạo bản sao các trường và chỉ xử lý một ký tự phân cách không có escape. Nó phù hợp đúng với hợp đồng đó, không phải bộ phân tích tổng quát cho mọi định dạng văn bản.

## 7. Kết thúc dòng, tab và các ký tự khó nhìn thấy

### 7.1. LF và CRLF

Một số dữ liệu dùng LF, tức '\n', để kết thúc dòng. Dữ liệu khác dùng CRLF, tức '\r' rồi '\n'. Cách chuyển đổi khi đọc có thể phụ thuộc môi trường.

Khi getline đọc tới '\n', nếu ký tự '\r' chưa được môi trường chuyển đổi, nó có thể còn ở cuối chuỗi. Nếu định dạng quy định '\r' không thuộc dữ liệu và cho phép kết thúc dòng CRLF, có thể chuẩn hóa đúng phần cuối:

```cpp
if (!line.empty() && line.back() == '\r') {
    line.pop_back();
}
```

Không xóa mọi ký tự điều khiển hoặc trim toàn dòng để giải quyết một ký tự kết thúc dòng. Các trường hợp có độ dài chính xác cần giữ nguyên nội dung không liên quan.

Nếu '\r' có thể là dữ liệu hợp lệ theo một định dạng đặc biệt, cần một quy tắc phân tách khác; thao tác trên không tự áp dụng.

### 7.2. Đừng nhầm tab thật với hai ký tự dấu gạch chéo và chữ t

Trong chuỗi C++, `"\t"` biểu diễn một tab. Trong một tệp văn bản thông thường, hai ký tự `\` và `t` không tự biến thành tab nếu định dạng không quy định giải mã escape.

Khi mô tả ca kiểm thử trong tài liệu, nên dùng ký hiệu nhìn thấy được rồi nói rõ cách tạo dữ liệu thật. Khi kiểm tra chương trình, phải cung cấp đúng ký tự phân cách mà đề yêu cầu.

### 7.3. Hiển thị độ dài và mã byte khi gỡ lỗi

Một dòng nhìn giống `Ada` có thể chứa dấu cách cuối hoặc '\r'. Khi cần điều tra, ghi tạm độ dài và mã byte thay vì chỉ nhìn chữ in ra:

```cpp
std::cerr << "length=" << line.size() << '\n';
for (unsigned char byte : line) {
    std::cerr << static_cast<unsigned int>(byte) << ' ';
}
std::cerr << '\n';
```

Nếu dùng các hàm phân loại như `std::isspace` với một giá trị char có thể âm, cần chuyển về `unsigned char` trước khi truyền, trừ giá trị EOF được xử lý đúng theo giao diện. Quy tắc phân loại còn phụ thuộc locale; nó không tự hiểu mọi ký tự khoảng trắng Unicode trong một chuỗi UTF-8.

Các dòng gỡ lỗi chỉ dùng cục bộ và cần tắt trước khi nộp theo hợp đồng đầu ra.

## 8. Ví dụ đầy đủ: bản ghi tab có nhãn có thể rỗng

### 8.1. Đề bài

Có n bản ghi. Mỗi bản ghi nằm trên đúng một dòng và có ba trường:

```text
id<TAB>score<TAB>label
```

Dữ kiện:

- `1 ≤ n ≤ 200 000`.
- Dòng đầu chỉ chứa n và khoảng trắng phân cách không có ý nghĩa ở cuối dòng.
- id là một số nguyên trong `[1,10⁹]`.
- score là số nguyên trong `[−10⁹,10⁹]`.
- Trường số chỉ dùng chữ số thập phân và dấu − ở đầu nếu score âm; không có dấu + hoặc khoảng trắng đệm trong hai trường số.
- Mỗi dòng bản ghi có đúng hai ký tự tab.
- label có thể rỗng. Nếu không rỗng, nó gồm các ký tự ASCII in được từ dấu cách đến dấu ngã; không chứa tab hoặc ký tự kết thúc dòng.
- Mọi khoảng trắng trong label, kể cả ở đầu và cuối, đều là dữ liệu.
- Tổng độ dài các dòng bản ghi không vượt `10⁷` byte.
- Kết thúc dòng có thể được cung cấp dưới dạng LF hoặc CRLF; các dấu kết thúc dòng không thuộc label.

Với mỗi bản ghi, in id và độ dài label. Sau cùng, in tổng score của mọi bản ghi. Vì label chỉ gồm ký tự ASCII trong miền đã nêu, số byte của chuỗi cũng là số ký tự cần đếm trong bài này.

Ví dụ biểu diễn bằng ký hiệu nhìn thấy được, **không phải đầu vào nguyên dạng**:

```text
3
101<TAB>7<TAB><SPACE><SPACE>Ada
102<TAB>-2<TAB>
103<TAB>5<TAB>Bo<SPACE>b<SPACE>
```

Khi tạo tệp thật, thay `<TAB>` bằng một tab và `<SPACE>` bằng một dấu cách. Bản ghi thứ hai có nhãn rỗng; bản ghi thứ ba có một dấu cách ở cuối.

Đầu ra đúng:

```text
101 5
102 0
103 5
10
```

### 8.2. Lập kế hoạch đọc

1. Đọc n theo token số.
2. Bỏ phần còn lại của dòng tiêu đề, vì đề bảo đảm không có dữ liệu có nghĩa ở đó.
3. Gọi getline đúng n lần, không bỏ qua dòng dựa trên khoảng trắng.
4. Loại một '\r' cuối nếu nó còn lại từ kết thúc dòng CRLF.
5. Tìm đúng hai dấu tab để xác định ba trường.
6. Chuyển hai trường số, giữ nguyên label từ sau tab thứ hai đến cuối chuỗi.
7. Xuất độ dài nhãn và cộng điểm bằng kiểu đủ rộng.

Dòng có label rỗng vẫn chứa id, score và hai tab, nên không phải dòng rỗng. Nếu có một dòng hoàn toàn rỗng ở vị trí một bản ghi, nó trái hợp đồng của ví dụ này; không được âm thầm bỏ nó rồi đọc lấn sang một bản ghi khác.

### 8.3. Chuyển số mà không làm mất phần văn bản

C++17 có `std::from_chars` để chuyển một đoạn ký tự số. Trong cách dùng dưới đây, hàm không tự bỏ khoảng trắng đầu hoặc chấp nhận dấu + cho số nguyên. Điều này khớp với cú pháp trường số đã nêu.

Cần kiểm tra cả trạng thái lỗi lẫn con trỏ kết thúc: chuỗi `12x` không được coi là một trường số hợp lệ chỉ vì tiền tố 12 chuyển được thành số.

`string_view` dùng để nhìn một phần của dòng mà không chép chuỗi. Các view chỉ được dùng trong lúc dòng nguồn còn tồn tại và chưa bị thay đổi; label cần giữ được sao chép vào bản ghi trước lần đọc tiếp theo.

### 8.4. Cài đặt C++17 hoàn chỉnh

```cpp
#include <charconv>
#include <iostream>
#include <limits>
#include <string>
#include <string_view>
#include <system_error>
using namespace std;

struct Record {
    long long id;
    long long score;
    string label;
};

bool parseInteger(string_view text, long long& value) {
    if (text.empty()) {
        return false;
    }
    const char* begin = text.data();
    const char* finish = begin + text.size();
    auto result = from_chars(begin, finish, value);
    return result.ec == errc{} && result.ptr == finish;
}

bool parseRecordLine(const string& line, Record& record) {
    size_t firstTab = line.find('\t');
    if (firstTab == string::npos) {
        return false;
    }
    size_t secondTab = line.find('\t', firstTab + 1);
    if (secondTab == string::npos) {
        return false;
    }
    if (line.find('\t', secondTab + 1) != string::npos) {
        return false;
    }

    string_view view(line);
    if (!parseInteger(view.substr(0, firstTab), record.id)) {
        return false;
    }
    if (!parseInteger(view.substr(firstTab + 1,
                                  secondTab - firstTab - 1),
                      record.score)) {
        return false;
    }
    record.label = line.substr(secondTab + 1);
    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) {
        return 0;
    }
    cin.ignore(numeric_limits<streamsize>::max(), '\n');

    long long totalScore = 0;
    for (int i = 0; i < n; ++i) {
        string line;
        if (!getline(cin, line)) {
            return 0;
        }
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }

        Record record;
        if (!parseRecordLine(line, record)) {
            return 0;
        }
        cout << record.id << ' ' << record.label.size() << '\n';
        totalScore += record.score;
    }

    cout << totalScore << '\n';
    return 0;
}
```

Các nhánh kết thúc khi đọc thất bại tránh xử lý một bản ghi chưa được tạo thành công. Đề bảo đảm dữ liệu hợp lệ nên không yêu cầu đầu ra chẩn đoán cho dữ liệu sai. Hàm phân tích kiểm tra dấu phân cách và cú pháp số; nó không được trình bày như một bộ xác minh toàn bộ mọi ràng buộc, chẳng hạn giới hạn số học của từng trường hay miền ký tự label.

### 8.5. Vì sao các cách đọc ngắn hơn có thể sai?

```cpp
cin >> id >> score >> label;
```

không giữ được label gồm nhiều từ hoặc label rỗng. Với nhãn rỗng, nó còn có thể lấy id của dòng sau làm label hiện tại.

```cpp
getline(cin >> ws, line);
```

nếu dùng để đọc riêng một trường văn bản sau các số, có thể bỏ các khoảng trắng đầu nhãn hoặc cả dòng rỗng hợp lệ trong một định dạng khác.

Trim line trước khi tách sẽ làm mất dấu cách cuối label. Thay mọi chuỗi khoảng trắng bằng một dấu cách làm mất hai dấu cách đầu nhãn Ada. Bộ đọc đúng phải giữ những dữ kiện mà đầu ra độ dài đang đo.

### 8.6. Tài nguyên của chương trình

Gọi L là tổng số byte các dòng bản ghi và M là độ dài bản ghi lớn nhất.

- Đọc, tìm dấu phân cách, chuyển số và chép nhãn có tổng thời gian `O(L+n)` trong mô hình các thao tác trên ký tự có chi phí hằng.
- Chương trình chỉ giữ một dòng và một bản ghi tại một thời điểm, nên bộ nhớ phụ theo văn bản là `O(M)`.
- Tổng điểm có độ lớn không vượt `200000 × 10⁹ = 2 × 10¹⁴`, nên dùng `long long` trên môi trường thi thông dụng.

Không cần lưu tất cả các dòng để xử lý bài này. Tuy nhiên, bộ đệm dòng và bản sao label cùng tồn tại trong mỗi lượt, nên không gọi bộ nhớ là O(1) chỉ vì chỉ có một biến record.

## 9. Tạo ca kiểm thử cho ranh giới đọc

### 9.1. Kiểm tra từng điều có thể bị bỏ mất

Với ví dụ bản ghi tab, nên có các ca độc lập:

| Đặc điểm | Điều cần xác nhận |
|---|---|
| label rỗng | Độ dài 0, không lấy token của dòng sau |
| label chỉ gồm ba dấu cách | Độ dài 3, không trim |
| label bắt đầu bằng hai dấu cách | Hai dấu cách được giữ |
| label kết thúc bằng dấu cách | Dấu cách cuối được tính |
| label có nhiều khoảng trắng giữa các từ | Không gộp chúng |
| score âm | Không nhầm dấu − với dấu phân cách |
| Dòng cuối không có '\n' | Bản ghi cuối vẫn được xử lý |
| Đầu vào CRLF | '\r' kết thúc dòng không bị tính vào label |
| Nhiều bản ghi liên tiếp | Ranh giới mỗi dòng không bị đọc lấn |

Không thử một label có tab rồi kết luận chương trình sai: phiên bản này cấm tab trong label. Nếu đề khác cho phép tab qua cơ chế escape hoặc bao trường, phải xây bộ phân tích theo định dạng mới.

### 9.2. Khi token là đơn vị, thay đổi cách xuống dòng để kiểm tra

Với một đề dãy số chỉ yêu cầu các token phân cách bằng khoảng trắng, có thể tạo các đầu vào có cùng token nhưng cách xuống dòng khác nhau. Kết quả phải giữ nguyên.

Phép biến đổi ấy không áp dụng cho bản ghi theo dòng hoặc văn bản tự do. Tự thêm dòng rỗng vào một đầu vào yêu cầu đúng n dòng có thể làm thay đổi dữ liệu hoặc làm đầu vào không hợp lệ.

Một phép kiểm thử quan hệ chỉ có ý nghĩa khi giữ đúng hợp đồng của bài đang xét.

### 9.3. Truy nguyên khi hệ thống chấm báo sai

Nếu kết quả lệch từ bản ghi thứ hai trở đi, kiểm tra một lần đọc trước đó có lấy lấn token hoặc bỏ nhiều dòng không. Nếu mọi độ dài đều hơn 1 ở dữ liệu CRLF chưa chuyển đổi, kiểm tra ký tự '\r' ở cuối.

Nếu chỉ sai ở văn bản rỗng hoặc có dấu cách, kiểm tra ws, trim và cách đọc bằng token. Nếu thiếu đúng bản ghi cuối, kiểm tra điều kiện vòng lặp đọc và việc xử lý dòng không có xuống dòng cuối.

Verdict Wrong Answer không tự chỉ ra lỗi nhập liệu. Dùng một đầu vào nhỏ, ghi tạm số dòng và mã byte để xác định dữ liệu chương trình thật sự đã đọc trước khi sửa thuật toán phía sau.

## 10. Bài tập tự đối chiếu

1. Một đề yêu cầu đọc ba số nguyên phân cách bằng khoảng trắng. Có cần chúng nằm trên cùng một dòng không, nếu hợp đồng không nói ranh giới dòng có ý nghĩa?
2. Vì sao getline ngay sau đọc n bằng `>>` có thể cho chuỗi rỗng dù dòng văn bản tiếp theo không rỗng?
3. Khi nào được bỏ toàn bộ phần còn lại của dòng sau n bằng ignore tới '\n'?
4. Vì sao `getline(cin >> ws, line)` không phù hợp để giữ nguyên một dòng có thể rỗng hoặc có khoảng trắng đầu?
5. Chuỗi `A||C|` có bao nhiêu trường theo quy ước giữ trường rỗng và không có escape?
6. Một bản ghi hợp lệ có label chỉ gồm hai dấu cách. Có được coi nó giống label rỗng không?
7. Tại sao chỉ kiểm tra `eof()` trước khi gọi getline chưa đủ để biết lần đọc đó thành công?
8. Nếu trường cuối được phép chứa dấu phẩy trong dấu nháy, có thể tách tùy ý tại mọi dấu phẩy không?
9. Với from_chars, vì sao cần kiểm tra con trỏ kết thúc ngoài trạng thái lỗi?

### Gợi ý đối chiếu

1. Không. Cách đọc theo token phù hợp với khoảng trắng phân cách; không tự thêm yêu cầu dòng.
2. Dấu xuống dòng sau n chưa bị lấy khỏi luồng. Getline đọc phần còn lại trước dấu ấy, có thể là chuỗi rỗng.
3. Khi định dạng bảo đảm phần đó không chứa dữ liệu có nghĩa cần giữ; không dùng nếu văn bản bắt đầu ngay trên cùng dòng.
4. Ws bỏ liên tiếp mọi khoảng trắng trước dữ liệu, gồm dòng rỗng và khoảng trắng đầu dòng thật.
5. Bốn trường: A, rỗng, C, rỗng.
6. Không. Hai trường có độ dài 2 và 0 khác nhau theo hợp đồng của ví dụ.
7. Trạng thái hết tệp được phát hiện bởi thao tác đọc; phải kiểm tra chính kết quả đọc để tránh xử lý dữ liệu không có.
8. Không. Cần bộ phân tích theo quy tắc bao trường và escape của định dạng đã nêu.
9. Một tiền tố số hợp lệ có thể được chuyển dù còn ký tự phía sau, chẳng hạn `12x`. Nếu yêu cầu cả trường là số, phải dùng hết trường.

Trước khi sửa lỗi đọc bằng một lệnh bỏ khoảng trắng, hãy xác định ranh giới và ký tự nào có ý nghĩa trong đề. Đọc đúng token, dòng và trường giúp phần thuật toán nhận đúng dữ liệu mà chứng minh và phân tích độ phức tạp đang giả định.