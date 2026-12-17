# Đọc theo token, theo dòng và đến cuối tệp

Đầu vào của bài lập trình không chỉ là các giá trị cần xử lý; nó còn có một cấu trúc phải được đọc đúng. Có bài cho một dãy số mà xuống dòng không mang ý nghĩa. Có bài cho văn bản với khoảng trắng và dòng rỗng là dữ liệu. Có bài không cho số lượng test mà yêu cầu đọc đến khi hết tệp.

Chọn sai cách đọc có thể làm một lời giải đúng về thuật toán nhận sai dữ liệu ngay từ đầu. Bài học này dùng C++17 để phân biệt đọc theo token, đọc theo dòng và điều khiển việc đọc đến cuối tệp, đồng thời chỉ ra cách kết hợp chúng an toàn.

Sau bài học, bạn cần có khả năng:

- Nhận ra khi nào khoảng trắng chỉ là dấu phân cách, khi nào là nội dung.
- Dùng `operator >>`, `getline` và thao tác đọc ký tự đúng hợp đồng.
- Xử lý phần còn lại của dòng khi chuyển từ đọc token sang đọc dòng.
- Đặt thao tác đọc vào điều kiện vòng lặp khi đọc đến hết dữ liệu.
- Tạo các ca có dòng rỗng, khoảng trắng và thiếu ký tự xuống dòng cuối để tự kiểm tra.

## 1. Bắt đầu từ hợp đồng đầu vào

Trước khi chọn hàm đọc, hãy trả lời:

1. Mỗi trường dữ liệu là một số, một từ hay cả một dòng?
2. Xuống dòng có kết thúc một bản ghi không, hay chỉ là một loại khoảng trắng?
3. Dòng rỗng và khoảng trắng đầu, cuối có được giữ lại không?
4. Có bao nhiêu bản ghi: một số lượng đã cho, một dấu kết thúc hay đến EOF?
5. Các trường có luôn xuất hiện đầy đủ theo định dạng không?

Ví dụ:

| Mô tả của đề | Cách đọc thường phù hợp |
|---|---|
| `n` số nguyên, cách nhau bởi khoảng trắng | Đọc `n` token số bằng `>>` |
| Một tên không có khoảng trắng | Đọc một token chuỗi bằng `>>` |
| Một dòng mô tả có thể chứa khoảng trắng | `getline` |
| Mỗi dòng là một nhóm số riêng | `getline`, rồi phân tích từng dòng |
| Các số xuất hiện đến hết dữ liệu | `while (cin >> x)` |
| Mọi ký tự, kể cả dấu cách và xuống dòng, đều quan trọng | Đọc từng ký tự bằng `get` hoặc cách đọc tương đương |

Đừng suy ra quy tắc chỉ từ cách ví dụ được trình bày. Nếu đề nói các số phân cách bằng khoảng trắng, chúng có thể được đặt trên một hoặc nhiều dòng mà vẫn là cùng dữ liệu hợp lệ.

## 2. Đọc theo token bằng `>>`

Một token chuỗi là một dãy ký tự liên tiếp không chứa ký tự phân cách trắng theo cách phân loại của luồng. Với chế độ mặc định, đọc có định dạng bằng `>>` bỏ qua khoảng trắng ở đầu trước khi đọc giá trị.

Ví dụ:

```cpp
int n;
long long value;
string word;
cin >> n >> value >> word;
```

Đầu vào:

```text
3     -12
hello
```

cho `n = 3`, `value = -12`, `word = "hello"`. Số dấu cách và vị trí xuống dòng giữa các trường không thay đổi ý nghĩa.

### 2.1. Đọc một dãy có số lượng đã biết

```cpp
int n;
cin >> n;
vector<long long> a(n);
for (long long& x : a) {
    cin >> x;
}
```

Hai đầu vào sau tương đương nếu đề chỉ quy định có `5` số nguyên:

```text
5
1 2 3 4 5
```

```text
5
1 2
3
4 5
```

Không cần đọc cả một dòng rồi tự tách nếu ranh giới dòng không phải một phần của đề bài.

### 2.2. Chuỗi có khoảng trắng không còn là một token

Với:

```text
Ha Noi
```

lệnh `cin >> name` chỉ lấy `"Ha"`; phần `"Noi"` vẫn còn để lần đọc sau xử lý. Nếu yêu cầu lấy cả tên, cần đọc dòng hoặc dùng một định dạng rõ ràng khác do đề quy định.

### 2.3. Đọc ký tự cũng có hai ý nghĩa khác nhau

```cpp
char c;
cin >> c;
```

mặc định bỏ qua khoảng trắng, nên không phù hợp nếu chính dấu cách hoặc xuống dòng là dữ liệu cần xét.

Ngược lại:

```cpp
char c;
while (cin.get(c)) {
    process(c);
}
```

đọc từng ký tự có trong luồng, gồm cả dấu cách và ký tự kết thúc dòng mà luồng cung cấp. Chỉ dùng cách này nếu bài toán thực sự cần làm việc ở mức ký tự.

## 3. Đọc cả dòng bằng `getline`

```cpp
string line;
getline(cin, line);
```

Với dấu phân cách mặc định là `\n`, `getline` lấy các ký tự cho đến trước ký tự xuống dòng. Ký tự phân cách được lấy khỏi luồng nhưng không đưa vào chuỗi kết quả.

Nếu đầu vào là:

```text
  Ha Noi  
```

thì dòng nhận được vẫn có hai dấu cách đầu và hai dấu cách cuối. `getline` không tự cắt khoảng trắng như khi đọc token.

### 3.1. Dòng rỗng là một lần đọc hợp lệ

Nếu ký tự tiếp theo là `\n`, `getline` tạo chuỗi rỗng và đã tiêu thụ ký tự xuống dòng đó. Đây là một dòng rỗng, không tự đồng nghĩa với hết tệp.

Với dữ liệu gồm ba dòng:

```text
alpha

beta
```

vòng lặp đọc dòng sẽ nhận lần lượt `"alpha"`, `""`, `"beta"`.

Dòng chỉ có dấu cách cũng khác dòng rỗng: chuỗi `"   "` không thỏa `line.empty()`. Nếu đề gọi cả hai là “dòng trống”, cần định nghĩa và kiểm tra theo đúng ý nghĩa đó.

### 3.2. Dòng cuối không bắt buộc phải có `\n`

Nếu tệp kết thúc ngay sau các ký tự của dòng cuối, `getline` vẫn có thể đọc thành công các ký tự đó. Vì vậy, nên dùng kết quả thao tác đọc làm điều kiện:

```cpp
string line;
while (getline(cin, line)) {
    process_line(line);
}
```

Không tự bỏ dòng cuối chỉ vì tệp không có một ký tự xuống dòng ở cuối.

### 3.3. Không tự bỏ dòng rỗng

Cách viết:

```cpp
if (line.empty()) continue;
```

chỉ đúng nếu đề cho phép bỏ những dòng đó. Với bài mà mỗi dòng là một bản ghi, dòng rỗng có thể là một bản ghi hợp lệ; bỏ nó sẽ làm lệch số lượng và vị trí dữ liệu.

## 4. Vì sao `getline` ngay sau `>>` thường đọc một chuỗi rỗng?

Xét:

```cpp
int n;
cin >> n;
string line;
getline(cin, line);
```

Đầu vào:

```text
3
Ha Noi
```

Lệnh `cin >> n` đọc số `3`, còn ký tự xuống dòng sau số vẫn nằm trong luồng. Lệnh `getline` tiếp theo gặp ngay ký tự đó, nên lấy phần còn lại của dòng hiện tại: một chuỗi rỗng.

Đây không phải `getline` bỏ qua dòng tên. Nó đang đọc đúng từ vị trí luồng hiện tại, trong khi người viết mã kỳ vọng nó tự nhảy sang dòng tiếp theo.

Cần chọn cách xử lý theo định dạng, thay vì thêm một lệnh đọc bỏ tùy ý.

## 5. Ba cách kết hợp token và dòng, với ba hợp đồng khác nhau

### 5.1. Bỏ phần còn lại của dòng số khi nó chỉ là phần phân cách

Nếu đề bảo đảm dòng hiện tại chỉ chứa số vừa đọc và phần trắng không có ý nghĩa, có thể bỏ đến hết dòng:

```cpp
#include <limits>

int n;
cin >> n;
cin.ignore(numeric_limits<streamsize>::max(), '\n');

string line;
getline(cin, line);
```

Sau `ignore`, lần `getline` tiếp theo bắt đầu ở dòng kế tiếp. Các khoảng trắng đầu dòng và dòng rỗng của dòng kế tiếp vẫn được giữ.

Dùng giới hạn lớn và dấu phân cách `\n` thể hiện ý định bỏ toàn bộ phần còn lại của dòng. Chỉ gọi `cin.ignore()` với mặc định bỏ một ký tự có thể không đủ nếu sau số còn nhiều dấu cách rồi mới xuống dòng.

**Điều kiện quan trọng:** phần còn lại của dòng hiện tại phải thật sự được phép bỏ. Nếu nó chứa dữ liệu, `ignore` sẽ làm mất dữ liệu đó.

### 5.2. Dùng `ws` khi mọi khoảng trắng đầu đoạn đều không có ý nghĩa

```cpp
getline(cin >> ws, line);
```

`ws` lấy đi các ký tự trắng ở đầu trước khi `getline` chạy. Cách này thuận tiện nếu đề muốn bỏ qua toàn bộ khoảng trắng trước nội dung.

Tuy nhiên, nó có thể bỏ cả:

- Nhiều dòng rỗng liên tiếp.
- Khoảng trắng đầu dòng nội dung.
- Những dòng chỉ chứa khoảng trắng.

Vì vậy, đây không phải cách sửa tổng quát cho mọi trường hợp kết hợp `>>` với `getline`. Nếu dòng rỗng hoặc khoảng trắng đầu dòng là dữ liệu, dùng cách này sẽ thay đổi nội dung.

### 5.3. Đọc phần văn bản ngay trên cùng một dòng

Với đầu vào:

```text
42 Ha Noi
```

nếu định dạng là “một mã số, sau đó là phần văn bản còn lại của cùng dòng”, có thể viết:

```cpp
int id;
string remainder;
cin >> id;
getline(cin, remainder);
```

Lúc này `remainder` bắt đầu bằng dấu cách phân cách sau `42`. Có giữ dấu cách đó, bỏ đúng một dấu cách hay bỏ toàn bộ phần trắng đầu hay không phải theo hợp đồng dữ liệu.

Không gọi `ignore(..., '\n')` trước `getline` trong trường hợp này nếu cần giữ phần `Ha Noi`: nó sẽ bị bỏ cùng phần còn lại của dòng.

Bảng chọn nhanh:

| Yêu cầu | Cách phù hợp |
|---|---|
| Đọc dòng kế tiếp nguyên vẹn sau một dòng số | Bỏ phần còn lại của dòng số, rồi `getline` |
| Bỏ mọi khoảng trắng trước văn bản | `getline(cin >> ws, line)` |
| Lấy phần văn bản còn lại trên cùng dòng | Gọi `getline` trực tiếp tại vị trí hiện tại |

## 6. Ví dụ hoàn chỉnh: bản ghi có số và dòng văn bản

### 6.1. Định dạng

Đầu vào gồm `n`, sau đó là `n` bản ghi. Mỗi bản ghi có:

1. Một dòng chứa một điểm số nguyên, ngoài số chỉ có thể có khoảng trắng.
2. Một dòng tên, có thể rỗng và có thể có khoảng trắng đầu, cuối cần được giữ.

Yêu cầu in tổng điểm và số tên là chuỗi rỗng. Dòng chỉ có dấu cách không được tính là tên rỗng.

Giả sử `1 ≤ n ≤ 200000`, trị tuyệt đối mỗi điểm không vượt `10⁹`, tổng độ dài các dòng tên phù hợp giới hạn bộ nhớ khi xử lý lần lượt.

### 6.2. Mã C++17

```cpp
#include <iostream>
#include <limits>
#include <string>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) return 0;

    long long total = 0;
    int empty_names = 0;

    for (int i = 0; i < n; ++i) {
        long long score;
        if (!(cin >> score)) return 0;

        cin.ignore(numeric_limits<streamsize>::max(), '\n');

        string name;
        if (!getline(cin, name)) return 0;

        total += score;
        if (name.empty()) ++empty_names;
    }

    cout << total << ' ' << empty_names << '\n';
}
```

Lần đọc điểm đầu tiên tự bỏ ký tự xuống dòng sau `n`, vì điểm là token số. Sau mỗi điểm, `ignore` bỏ phần còn lại của chính dòng điểm. `getline` tiếp theo đọc đúng một dòng tên, kể cả khi dòng đó rỗng.

Ví dụ:

```text
3
10
Ha Noi
-2

7
Da Nang
```

Kết quả:

```text
15 1
```

Nếu dùng `getline(cin >> ws, name)`, dòng tên rỗng sau điểm `-2` sẽ bị bỏ. Chương trình có thể lấy dòng `7` làm tên rồi làm lệch các trường sau đó.

Tổng điểm có trị tuyệt đối không vượt `2 · 10¹⁴`, nên `long long` đủ chứa. Mỗi dòng tên được xử lý rồi bỏ, không cần lưu mọi tên; bộ nhớ phụ cho văn bản phụ thuộc độ dài dòng đang đọc.

## 7. Đọc từng dòng rồi phân tích token bên trong

Có bài mà xuống dòng kết thúc một nhóm, nhưng mỗi nhóm lại chứa nhiều số. Khi đó có thể dùng `getline` ở lớp ngoài và `istringstream` ở lớp trong.

Giả sử mỗi dòng chứa không hoặc nhiều số nguyên, và cần in tổng riêng của mỗi dòng. Đầu vào bảo đảm các token trên dòng đều là số hợp lệ và các tổng nằm trong miền `long long`.

```cpp
#include <iostream>
#include <sstream>
#include <string>
using namespace std;

int main() {
    string line;
    while (getline(cin, line)) {
        istringstream row(line);
        long long sum = 0;
        long long x;

        while (row >> x) {
            sum += x;
        }

        cout << sum << '\n';
    }
}
```

Dòng rỗng tạo một nhóm không có số, nên tổng là `0` theo quy ước của bài ví dụ. Khoảng trắng thừa giữa các số không tạo thêm phần tử.

Không thể thay toàn bộ bằng `while (cin >> x)` rồi vẫn biết tổng thuộc dòng nào: đọc token trực tiếp đã bỏ qua ranh giới dòng.

Cách này cũng tách rõ hai tầng:

- Luồng chính quản lý bản ghi theo dòng.
- Luồng của từng chuỗi quản lý các trường trong bản ghi.

Nó hữu ích khi số lượng trường trên mỗi dòng thay đổi. Với một dãy có số lượng phần tử cố định và không quan tâm xuống dòng, đọc token trực tiếp thường đơn giản hơn.

## 8. Đọc đến cuối tệp: kiểm tra ngay thao tác đọc

EOF là viết tắt của “end of file”, tức cuối nguồn dữ liệu. Trong bài không cho số lượng bản ghi, điều kiện dừng thường được xác định bằng khả năng đọc bản ghi kế tiếp.

### 8.1. Một token cho mỗi lần xử lý

```cpp
long long x;
while (cin >> x) {
    process(x);
}
```

Thân vòng lặp chỉ chạy khi đã đọc thành công một giá trị. Khoảng trắng cuối tệp không tạo thêm một số mới.

### 8.2. Một bản ghi có nhiều token

Nếu mỗi bản ghi là một cặp số:

```cpp
long long a, b;
while (cin >> a >> b) {
    process_pair(a, b);
}
```

Chỉ xử lý khi cả hai trường được đọc thành công. Đề cần bảo đảm đầu vào gồm các cặp đầy đủ; nếu tự tạo tệp có một số bị lẻ ở cuối, đó là đầu vào không đúng định dạng của bài.

### 8.3. Một dòng cho mỗi lần xử lý

```cpp
string line;
while (getline(cin, line)) {
    process_line(line);
}
```

Đây là cách phù hợp khi dòng rỗng hoặc khoảng trắng trong dòng cần được nhìn thấy.

### 8.4. Không dùng trạng thái EOF trước khi thử đọc

Mẫu dễ sai:

```cpp
while (!cin.eof()) {
    cin >> x;
    process(x);
}
```

Kiểm tra trước lần đọc không bảo đảm lần đọc sắp tới thành công. Một vòng lặp có thể đi vào thân, không đọc được giá trị mới rồi vẫn xử lý `x` cũ hoặc một giá trị không hợp lệ.

Cờ cuối tệp được đặt khi một thao tác đọc gặp cuối nguồn dữ liệu; tùy thao tác, nó có thể đồng thời đã lấy được dữ liệu cuối cùng. Vì vậy không nên dùng một phỏng đoán về cờ này thay cho kết quả trực tiếp của phép đọc.

Câu hỏi đúng cho vòng lặp là “đã đọc được một bản ghi đầy đủ chưa?”, không phải “trước khi đọc, có vẻ đã hết chưa?”.

## 9. Đọc thất bại không phải lúc nào cũng vì EOF

Với:

```cpp
int x;
while (cin >> x) {
    process(x);
}
```

vòng lặp cũng dừng nếu token tiếp theo không đọc được thành số nguyên phù hợp. Ví dụ, một token chữ ở nơi cần số làm thao tác đọc thất bại dù nguồn dữ liệu có thể còn nhiều nội dung.

Một số trạng thái cần phân biệt về ý nghĩa:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| Đọc thành công | Có thể dùng giá trị vừa lấy theo thao tác yêu cầu |
| Đã gặp cuối nguồn | Cờ EOF cho biết thao tác đã chạm cuối dữ liệu |
| Không phân tích hoặc không đọc đủ được trường | Luồng có trạng thái thất bại; không nên tiếp tục dùng như một giá trị mới hợp lệ |
| Lỗi nhập nghiêm trọng hơn | Cần xem nguồn dữ liệu hoặc môi trường thực thi |

Trong bài thi, đầu vào được giả định đúng định dạng đã cho. Khi tự kiểm thử, hiểu sự khác nhau này giúp tìm lỗi tạo dữ liệu hoặc lỗi đọc lệch trường.

### 9.1. Một số có thể chỉ là tiền tố của phần còn lại

Đọc số không luôn có nghĩa là đã kiểm tra toàn bộ một token văn bản. Với nội dung như `12abc`, một phép đọc số có thể lấy phần `12` rồi để lại `abc` cho thao tác sau.

Nếu đề là dữ liệu số hợp lệ, không cần tự viết một bộ kiểm tra định dạng phức tạp. Nhưng nếu bài yêu cầu xác nhận một chuỗi có phải biểu diễn số nguyên hoàn chỉnh hay không, phải đọc chuỗi và kiểm tra toàn bộ biểu diễn theo quy tắc của bài; chỉ đọc được một tiền tố số chưa đủ.

### 9.2. Xóa cờ lỗi không tự bỏ dữ liệu gây lỗi

Trong chương trình tương tác tự xử lý đầu vào không hợp lệ, có thể cần khôi phục trạng thái luồng và tiêu thụ phần dữ liệu không hợp lệ theo một chính sách rõ ràng. Chỉ gọi `cin.clear()` rồi thử đọc lại cùng token sai có thể lặp lại thất bại ở đúng vị trí đó.

Với dữ liệu chấm tự động đúng định dạng, nếu gặp tình huống này thì nên kiểm tra xem chương trình đã hiểu đúng cấu trúc đầu vào chưa. Không dùng thao tác xóa cờ để che việc đọc nhầm một dòng văn bản thành số.

## 10. Khoảng trắng, dòng kết thúc và việc chuẩn hóa dữ liệu

### 10.1. Đừng cắt khoảng trắng nếu chưa có quyền bỏ

Tên, dòng văn bản, hàng của bản đồ ký tự hoặc chuỗi cần so khớp có thể chứa khoảng trắng có ý nghĩa. Một bước tự động xóa khoảng trắng đầu, cuối sẽ làm thay đổi dữ liệu.

Ngược lại, nếu đề chỉ quan tâm các token, việc giữ số lượng dấu cách thường là không cần thiết. Hãy để cấu trúc đầu vào quyết định cách xử lý.

### 10.2. Chú ý ký tự `\r` khi dữ liệu thật sự dùng `\r\n`

Nếu luồng cung cấp nguyên cặp `\r\n` mà không được lớp nhập chuyển đổi, `getline` với dấu phân cách `\n` có thể để lại ký tự `\r` ở cuối chuỗi.

Nếu định dạng xác định đó là một phần của kiểu kết thúc dòng và không phải dữ liệu nội dung, có thể chuẩn hóa đúng phần đó:

```cpp
if (!line.empty() && line.back() == '\r') {
    line.pop_back();
}
```

Không dùng bước này một cách mù quáng cho một bài yêu cầu giữ nguyên mọi ký tự. Cũng không cần xóa toàn bộ khoảng trắng chỉ để xử lý một ký tự kết thúc dòng.

### 10.3. Không nhầm dòng trống trong phần trình bày với dữ liệu tùy ý

Một số định dạng có dòng trống phân cách các nhóm; một số định dạng cho phép bản ghi là dòng rỗng. Hai trường hợp này cần cách đọc khác nhau.

Nếu đề cho đúng `n` dòng nội dung, hãy đọc đúng `n` dòng theo quy tắc của nó. Không thêm vòng “bỏ qua mọi dòng rỗng” trừ khi các dòng đó thực sự chỉ là phần phân cách được phép bỏ.

## 11. Mẫu điều khiển nhiều bộ dữ liệu

### Có số lượng `T`

```cpp
int T;
cin >> T;
for (int case_id = 1; case_id <= T; ++case_id) {
    solve_case();
}
```

Nếu `solve_case` bắt đầu bằng một dòng văn bản, phải xử lý phần còn lại của dòng chứa `T` theo hợp đồng trước khi đọc dòng đầu. Không nên để mỗi lần gọi tự bỏ thêm một dòng nếu các lần sau không còn cùng tình huống đó.

### Đến cuối tệp

```cpp
int n;
while (cin >> n) {
    solve_with_size(n);
}
```

### Đến một cặp dấu kết thúc

Nếu đề quy định cặp `0 0` là dấu kết thúc:

```cpp
int n, m;
while (cin >> n >> m) {
    if (n == 0 && m == 0) break;
    solve_with_sizes(n, m);
}
```

Chỉ có một trường bằng `0` không phải dấu kết thúc nếu quy tắc của đề yêu cầu cả hai cùng bằng `0`. Dấu kết thúc là một phần của đặc tả, không được tự suy ra từ giá trị thường gặp.

Trong cả ba mẫu, mỗi hàm phải đọc đủ phần còn lại của đúng một bộ dữ liệu. Biết đáp án sớm không cho phép bỏ mặc các token còn lại nếu chương trình còn phải đọc bộ tiếp theo.

## 12. Hiệu năng và bộ nhớ của cách đọc

Đọc token và đọc dòng đều phải xử lý các ký tự đầu vào. Lựa chọn trước hết cần đúng cấu trúc dữ liệu; sau đó mới tối ưu theo giới hạn.

Trong nhiều bài C++, có thể đặt trước các thao tác nhập xuất:

```cpp
ios::sync_with_stdio(false);
cin.tie(nullptr);
```

Hãy sử dụng nhất quán một hệ nhập xuất và kiểm tra yêu cầu riêng của bài nếu có tương tác. Hai lệnh này không sửa được lỗi đọc nhầm dòng, vòng lặp EOF hoặc một thuật toán có độ phức tạp quá lớn.

Về bộ nhớ:

- Đọc token rồi xử lý ngay không cần lưu toàn bộ tệp.
- Đọc từng dòng thường cần lưu dòng hiện tại.
- Lưu mọi dòng vào một vector làm bộ nhớ phụ thuộc tổng văn bản, có thể không cần thiết.
- Tách một dòng thành nhiều chuỗi con có thể tạo thêm cấp phát; chỉ làm khi cấu trúc bài toán cần các token đó.

Không cần thay `cin` bằng bộ đọc tự viết chỉ vì đề có nhiều dữ liệu. Trước hết cần có một cách đọc đúng và phân tích xem thời gian đang nằm ở nhập dữ liệu hay ở thuật toán chính.

## 13. Tự tạo ca kiểm thử cho phần đọc

Hãy thử những ca làm thay đổi trình bày nhưng vẫn thuộc đúng định dạng đề:

| Tình huống | Điều muốn kiểm tra |
|---|---|
| Nhiều dấu cách giữa các số | Đọc token không phụ thuộc một dấu cách duy nhất |
| Dãy số chia trên nhiều dòng | Không giả định tất cả số nằm cùng dòng khi đề không yêu cầu |
| Dòng văn bản có dấu cách đầu, cuối | Không vô tình dùng `ws` hoặc cắt chuỗi |
| Dòng nội dung rỗng | Phân biệt dòng rỗng với EOF |
| Dòng chỉ có dấu cách | Phân biệt với `line.empty()` |
| Tệp không có xuống dòng cuối | Vẫn xử lý bản ghi cuối đã đọc được |
| Khoảng trắng cuối tệp | Không tạo thêm lần xử lý với giá trị cũ |
| Số rồi đến một dòng văn bản | Xử lý đúng ký tự xuống dòng còn lại |
| Hai bộ dữ liệu liên tiếp | Không bỏ thừa dòng hoặc đọc thiếu phần còn lại |

Không biến đầu vào thành dạng không hợp lệ rồi coi đó là phản ví dụ cho lời giải. Ví dụ, nếu đề bắt buộc một bản ghi có hai trường, tệp chỉ chứa một trường cuối không phải ca hợp lệ để yêu cầu chương trình tạo ra một đáp án theo đặc tả.

Khi kết quả chấm là Wrong Answer, hãy kiểm tra dữ liệu mà thuật toán thực sự nhận được bằng các bản ghi gỡ lỗi trong môi trường tự thử. Nếu giá trị đầu tiên của bản ghi sau xuất hiện ở sai biến, cần sửa cách đọc trước khi nghi ngờ công thức xử lý.

## 14. Bài tập tự luyện

### Bài 1 — Chọn cách đọc

Chọn cách đọc phù hợp cho từng trường hợp:

1. `n` số nguyên, có thể xuống dòng tùy ý.
2. Một câu có khoảng trắng, cần giữ nguyên khoảng trắng đầu.
3. Mỗi dòng có một số lượng số nguyên khác nhau, cần tổng riêng của từng dòng.
4. Các cặp số xuất hiện đến hết tệp.

Giải thích vì sao không có một mẫu đọc duy nhất giữ đúng mọi thông tin trong cả bốn trường hợp.

### Bài 2 — `getline` nhận chuỗi rỗng

Đầu vào là số `2` trên một dòng, tiếp theo là dòng `Ha Noi`. Chương trình gọi `cin >> n` rồi `getline(cin, line)`. Vì sao `line` rỗng? Nếu cần giữ nguyên dòng kế tiếp, nên xử lý thế nào?

### Bài 3 — Khi `ws` làm mất dữ liệu

Sau một dòng số có một dòng nội dung rỗng, rồi tới một dòng khác chứa `abc`. So sánh hành vi của `getline(cin >> ws, line)` với cách bỏ phần còn lại của dòng số rồi gọi `getline` trực tiếp.

### Bài 4 — Vòng lặp EOF

Vì sao mẫu `while (!cin.eof()) { cin >> x; process(x); }` có thể xử lý một giá trị thừa? Viết cách đọc đúng khi mỗi bản ghi chỉ là một số nguyên.

### Bài 5 — Dòng và token

Một bài yêu cầu tổng riêng từng dòng, trong đó dòng rỗng có tổng `0`. Vì sao dùng một vòng `while (cin >> x)` trên toàn tệp không đủ? Nêu cách tổ chức hai tầng đọc phù hợp.

### Bài 6 — Phần còn lại của cùng dòng

Đầu vào là `42 Ha Noi`. Sau `cin >> id`, bạn gọi `ignore(..., '\n')` rồi `getline`. Vì sao không lấy được phần tên trên cùng dòng? Nếu dùng `getline` trực tiếp, chuỗi bắt đầu bằng ký tự gì?

## 15. Gợi ý tự đối chiếu

**Bài 1.** Lần lượt dùng đọc token với số lượng `n`, `getline`, `getline` kết hợp `istringstream`, và `while (cin >> a >> b)`. Token không giữ ranh giới dòng, còn đọc dòng không tự phân tích các trường số; lựa chọn phải khớp điều cần bảo toàn.

**Bài 2.** Ký tự xuống dòng sau số chưa được tiêu thụ. `getline` đọc phần còn lại của chính dòng số, nên nhận chuỗi rỗng. Nếu phần còn lại của dòng số chỉ là phân cách, bỏ đến `\n`, sau đó `getline` sẽ đọc dòng kế tiếp nguyên vẹn.

**Bài 3.** `ws` bỏ cả ký tự xuống dòng và dòng nội dung rỗng, rồi có thể đưa `getline` tới `abc`. Bỏ đúng phần còn lại của dòng số rồi `getline` sẽ nhận dòng nội dung rỗng như một bản ghi hợp lệ.

**Bài 4.** Cờ kiểm tra trước thao tác đọc không bảo đảm thao tác kế tiếp thành công. Khi đọc thất bại, chương trình vẫn có thể xử lý giá trị cũ. Cách đúng là:

```cpp
long long x;
while (cin >> x) {
    process(x);
}
```

**Bài 5.** Đọc token toàn tệp bỏ qua các dấu xuống dòng nên không biết nhóm nào kết thúc ở đâu và không nhìn thấy nhóm rỗng. Dùng vòng ngoài `getline`, tạo một `istringstream` cho mỗi dòng rồi đọc các số của riêng dòng đó.

**Bài 6.** `ignore` đã bỏ cả `Ha Noi` vì nó nằm trong phần còn lại của dòng. `getline` trực tiếp nhận phần còn lại bắt đầu bằng dấu cách sau `42`. Việc bỏ dấu phân cách đó phải làm theo quy tắc cụ thể của định dạng.

## 16. Danh sách tự kiểm tra trước khi nộp

1. Khoảng trắng và xuống dòng trong bài là dấu phân cách hay nội dung?
2. Có dòng rỗng hoặc khoảng trắng đầu, cuối cần giữ không?
3. Mỗi thao tác đọc đang bắt đầu ở vị trí nào trong luồng?
4. Sau khi chuyển từ `>>` sang `getline`, đã xử lý đúng phần còn lại của dòng chưa?
5. Có dùng `ws` hoặc bỏ dòng khi dữ liệu không cho phép không?
6. Vòng lặp đến EOF có kiểm tra trực tiếp thao tác đọc một bản ghi đầy đủ không?
7. Số lượng test và dấu kết thúc có được áp dụng đúng theo đề không?
8. Dòng cuối không có `\n` và khoảng trắng cuối tệp có được xử lý đúng không?
9. Kiểu số, bộ nhớ lưu văn bản và định dạng kết quả có phù hợp giới hạn không?

Phần đọc đúng giúp thuật toán nhận đúng bài toán mà bạn đã chứng minh và cài đặt. Khi phân biệt rõ token, dòng và điều kiện kết thúc, nhiều lỗi tưởng như nằm ở công thức có thể được phát hiện ngay tại ranh giới nhập dữ liệu.