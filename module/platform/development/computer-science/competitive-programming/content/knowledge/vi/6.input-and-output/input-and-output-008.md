# Kiểm tra mã hóa ký tự và giả định về bảng chữ cái

Một mảng tần suất có `26` ô chỉ đúng nếu mọi ký hiệu cần đếm thực sự thuộc một bảng chữ cái có `26` phần tử đã được ánh xạ đúng. Một thao tác đảo `std::string` chỉ đảo các phần tử lưu trong chuỗi; với văn bản UTF-8, những phần tử đó là byte, không tự động là ký tự mà người đọc nhìn thấy.

Trong lập trình thi đấu, nhiều bài cố ý giới hạn chuỗi ở chữ Latin thường, chữ số hoặc một vài ký hiệu. Giới hạn đó cho phép cài đặt đơn giản và nhanh. Nhưng nếu tự mở rộng giả thiết sang dữ liệu khác, chương trình có thể đếm sai, cắt giữa một ký tự hoặc truy cập ngoài mảng.

Bài học này phân biệt bảng chữ cái của bài toán với cách mã hóa văn bản, đồng thời hướng dẫn kiểm tra những giả thiết thường bị bỏ qua. Các ví dụ xử lý byte dùng C++17, với byte `8` bit; các công thức trừ mã chữ Latin được nêu dưới giả thiết môi trường tương thích ASCII.

## 1. Bảng chữ cái của bài toán là một tập ký hiệu

Trong thuật toán chuỗi, “bảng chữ cái” có thể chỉ tập ký hiệu được phép xuất hiện, không nhất thiết là bảng chữ cái của một ngôn ngữ tự nhiên.

Ví dụ:

| Đặc tả | Tập ký hiệu |
|---|---|
| Chuỗi nhị phân | `0`, `1` |
| Chữ Latin thường | `a` đến `z` |
| Dãy ngoặc | `(`, `)` |
| Bản đồ ô vuông | Chẳng hạn `.`, `#`, `S`, `T` |
| Chữ số thập lục phân viết hoa | `0` đến `9`, `A` đến `F` |
| Chuỗi Unicode | Cần làm rõ ký hiệu là điểm mã hay đơn vị văn bản khác |

Trước khi chọn cách lưu, hãy đọc chính xác:

- Có chữ hoa không?
- Có chữ số, dấu cách hoặc dấu câu không?
- Phân biệt chữ hoa và chữ thường không?
- Ký hiệu có thứ tự riêng do đề quy định không?
- Đầu vào có được bảo đảm là ASCII, UTF-8 hay một mã hóa khác không?

Không suy ra rằng “chuỗi” đồng nghĩa với “chỉ gồm `a..z`”. Cũng không tự chuẩn hóa ký hiệu nếu đề yêu cầu so khớp chính xác.

## 2. Khi nào `frequency[c - 'a']` đúng?

Xét:

```cpp
array<int, 26> frequency{};
for (char c : s) {
    ++frequency[c - 'a'];
}
```

Dưới quy ước ASCII, biểu thức `c - 'a'` ánh xạ:

```text
'a' → 0
'b' → 1
...
'z' → 25
```

Cài đặt đúng nếu từng phần tử `c` là đúng một trong các chữ đó và kiểu đếm đủ lớn.

Nếu có `'A'`, chỉ số không thuộc `0..25`. Nếu có một byte của ký tự có dấu, chỉ số cũng không còn hợp lệ. Ép sang `unsigned char` có thể sửa vấn đề dấu của byte, nhưng không biến một ký hiệu ngoài bảng chữ cái thành một chữ Latin thường hợp lệ.

### 2.1. Kiểm tra miền trước khi dùng làm chỉ số

Khi cần tự kiểm tra giả thiết trong lúc phát triển, có thể viết:

```cpp
int lowercase_index(unsigned char c) {
    if (c < 'a' || c > 'z') return -1;
    return static_cast<int>(c - 'a');
}
```

Nếu kết quả là `-1`, cần xử lý theo đặc tả: dữ liệu có thể không hợp lệ, hoặc mô hình bảng chữ cái của bạn đang thiếu. Không dùng kết quả đó để truy cập mảng.

Trong bài có đầu vào được bảo đảm chỉ chứa chữ thường, không nhất thiết kiểm tra lại từng ký hiệu trong bản nộp. Tuy nhiên, chứng minh rằng chỉ số luôn nằm trong miền vẫn phải dựa trên bảo đảm đó.

### 2.2. Không tự gộp chữ hoa và chữ thường

Nếu đề phân biệt `A` và `a`, chuyển cả hai thành chữ thường làm mất thông tin. Nếu đề không phân biệt, cần chọn quy tắc chuyển đổi phù hợp với đúng bảng ký hiệu.

“Không phân biệt hoa thường”, “bỏ dấu” và “coi các dạng mã hóa tương đương là giống nhau” là những yêu cầu khác nhau. Không được thay thế yêu cầu này bằng yêu cầu khác chỉ vì cách hiển thị có vẻ gần giống.

## 3. Ánh xạ tường minh khi bảng ký hiệu không phải một đoạn mã

Với một tập nhỏ, có thể dùng chuỗi liệt kê thứ tự ký hiệu:

```cpp
int hex_value(char c) {
    const string alphabet = "0123456789ABCDEF";
    size_t pos = alphabet.find(c);
    if (pos == string::npos) return -1;
    return static_cast<int>(pos);
}
```

Hàm này chỉ chấp nhận chữ thập lục phân viết hoa theo bảng đã cho. Nếu đề cho phép chữ thường, cần bổ sung cách xử lý rõ ràng; không mặc nhiên coi `a` là hợp lệ chỉ vì một ngôn ngữ lập trình khác thường chấp nhận nó khi đọc số.

Ánh xạ tường minh có hai lợi ích:

- Tập ký hiệu được thể hiện ngay trong mã.
- Thứ tự chỉ số có thể là thứ tự riêng của đề, không phụ thuộc việc suy đoán từ mã ký tự.

Nếu bảng ký hiệu lớn hoặc được suy ra từ đầu vào, có thể dùng ánh xạ hoặc nén tọa độ sau khi đã xác định đúng đơn vị ký hiệu. Nén các byte của UTF-8 khác với nén các điểm mã đã giải mã.

## 4. Ví dụ hoàn chỉnh: đếm chữ Latin thường

### 4.1. Đề bài

Cho một chuỗi không rỗng chỉ gồm các chữ ASCII từ `a` đến `z`, độ dài không quá `200000`. In chữ xuất hiện nhiều nhất và số lần xuất hiện. Nếu nhiều chữ cùng đạt cực đại, chọn chữ đứng trước theo thứ tự `a, b, …, z`.

### 4.2. Mã C++17

```cpp
#include <array>
#include <iostream>
#include <string>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    cin >> s;

    array<int, 26> frequency{};
    for (char c : s) {
        ++frequency[c - 'a'];
    }

    int best = 0;
    for (int i = 1; i < 26; ++i) {
        if (frequency[i] > frequency[best]) {
            best = i;
        }
    }

    cout << static_cast<char>('a' + best)
         << ' ' << frequency[best] << '\n';
}
```

Với `abacb`, kết quả là:

```text
a 2
```

`a` và `b` đều xuất hiện hai lần. Vòng lặp chỉ thay khi tần suất lớn hơn, nên giữ chữ đứng trước khi bằng nhau.

### 4.3. Vì sao cách đếm đúng?

Trước khi duyệt, mọi bộ đếm bằng `0`. Sau khi xử lý một tiền tố của chuỗi, `frequency[i]` bằng số lần chữ tương ứng xuất hiện trong tiền tố đó: mỗi lần đọc một chữ, thuật toán tăng đúng ô của chữ đó một đơn vị.

Theo quy nạp trên số phần tử đã xử lý, sau cả chuỗi các tần suất đều đúng. Vòng lặp sau giữ một vị trí có tần suất lớn nhất trong phần bảng đã xét và giữ vị trí nhỏ hơn khi hòa. Kết quả vì vậy thỏa cả tiêu chí chính và quy tắc hòa.

Thời gian là `O(n + 26)`, bộ nhớ phụ là `O(26)`. Vì bảng chữ cái chỉ chứa ASCII một byte cho mỗi ký hiệu, số byte và số ký hiệu trong chuỗi này trùng nhau. Đây là lý do cài đặt đơn giản trên phù hợp với đúng đề bài đã nêu.

## 5. `char` có dấu và chỉ số theo byte

Trong C++, `char` có thể là kiểu có dấu hoặc không dấu tùy môi trường. Một byte có bit cao bằng `1` có thể được biểu diễn thành giá trị âm khi đọc qua `char` có dấu.

Vì vậy, cách đếm mọi giá trị byte như sau có thể sai:

```cpp
array<int, 256> frequency{};
for (char c : s) {
    ++frequency[c]; // c co the am.
}
```

Với giả thiết byte `8` bit, cách ánh xạ byte vào `0..255` là:

```cpp
array<int, 256> frequency{};
for (unsigned char byte : s) {
    ++frequency[byte];
}
```

Hoặc chuyển đổi tại nơi sử dụng:

```cpp
unsigned char byte = static_cast<unsigned char>(s[i]);
```

Điều đã sửa là miền chỉ số **byte**. Điều chưa được sửa là cách hiểu “ký tự”: nếu `s` chứa UTF-8, một ký tự Unicode có thể chiếm nhiều byte. Bảng `256` ô lúc đó đếm tần suất byte, không tự đếm tần suất các ký tự Unicode.

Nếu mỗi tần suất có thể vượt miền `int`, còn phải đổi kiểu bộ đếm. Chọn đúng miền chỉ số không thay thế kiểm tra giới hạn của giá trị được lưu.

## 6. Các hàm phân loại ký tự và tiền điều kiện của chúng

Những hàm trong `<cctype>` như `isalpha` hoặc `tolower` làm việc với giá trị ký tự theo quy tắc của nhóm hàm đó. Đối số phải là `EOF` hoặc một giá trị biểu diễn được dưới dạng `unsigned char`.

Truyền trực tiếp một `char` âm không phải `EOF` có thể vi phạm tiền điều kiện. Cách gọi an toàn với một phần tử byte là:

```cpp
#include <cctype>

unsigned char byte = static_cast<unsigned char>(c);
if (std::isalpha(byte)) {
    // Xu ly theo quy tac phan loai dang duoc su dung.
}
```

Tuy nhiên, cách ép kiểu này không biến các hàm đó thành bộ xử lý Unicode hoàn chỉnh. Phân loại theo locale hoặc xử lý từng byte không tương đương với giải mã và phân loại một điểm mã UTF-8.

Tương tự, gọi `tolower` cho từng byte của văn bản UTF-8 không phải một thuật toán tổng quát để chuyển chữ Unicode sang chữ thường.

Nếu đề chỉ có ASCII và quy tắc riêng đã rõ, một phép kiểm tra miền trực tiếp thường dễ chứng minh hơn. Nếu đề yêu cầu quy tắc ngôn ngữ hoặc Unicode cụ thể, cần một cách xử lý đáp ứng đúng quy tắc đó, thay vì suy rộng từ các hàm một byte.

## 7. Byte, điểm mã và ký tự nhìn thấy là ba lớp khác nhau

### 7.1. Byte

Byte là đơn vị lưu trữ mà `std::string` sử dụng trong các ví dụ này. Với dữ liệu UTF-8, chuỗi giữ dãy byte đã mã hóa.

Các thao tác như:

```cpp
s.size();
s[i];
s.substr(pos, length);
```

làm việc theo vị trí và độ dài phần tử của `std::string`, tức byte trong cách dùng đang xét. Chúng không tự phân tích ranh giới ký tự UTF-8.

### 7.2. Điểm mã Unicode

Điểm mã là một giá trị trong không gian mã Unicode, thường được viết dưới dạng `U+...`. Một điểm mã có thể được mã hóa thành nhiều byte trong UTF-8.

Ví dụ, chữ `á` ở dạng một điểm mã là `U+00E1`, có hai byte UTF-8 `C3 A1`. Do đó một chuỗi chỉ chứa chữ đó có `s.size() == 2` trong biểu diễn UTF-8, dù có một điểm mã.

Unicode không đồng nghĩa với UTF-8. UTF-8 là một cách mã hóa; UTF-16 là một cách khác. Chương trình cần biết đầu vào được biểu diễn bằng cách nào trước khi giải mã.

### 7.3. Cụm ký tự người đọc nhìn thấy

Một ký tự nhìn thấy có thể gồm nhiều điểm mã. Chẳng hạn, hình thức chữ `á` có thể được biểu diễn bằng:

- Một điểm mã `U+00E1`.
- Chữ `a`, `U+0061`, tiếp theo là dấu sắc kết hợp `U+0301`.

Bảng minh họa:

| Nội dung | Điểm mã | Byte UTF-8 | Số byte | Số điểm mã |
|---|---|---|---:|---:|
| `A` | `U+0041` | `41` | 1 | 1 |
| `á` dạng một điểm mã | `U+00E1` | `C3 A1` | 2 | 1 |
| `a` rồi dấu sắc kết hợp | `U+0061 U+0301` | `61 CC 81` | 3 | 2 |

Hai dòng cuối có thể được trình bày như cùng một chữ nhìn thấy, nhưng dãy byte và dãy điểm mã khác nhau. Nếu đề yêu cầu đếm các cụm ký tự nhìn thấy, đếm byte hoặc chỉ đếm điểm mã đều có thể chưa đúng.

## 8. Những phép toán byte không tự trở thành phép toán văn bản

### 8.1. Đảo chuỗi UTF-8 theo byte có thể làm hỏng mã hóa

```cpp
reverse(s.begin(), s.end());
```

Với ASCII, mỗi ký hiệu có một byte nên thao tác này đảo thứ tự ký hiệu như thường mong đợi. Với chữ `á` mã hóa `C3 A1`, đảo byte tạo `A1 C3`, không còn là chuỗi UTF-8 hợp lệ cho chữ ban đầu.

Ngay cả khi đã giải mã rồi đảo theo điểm mã, một dấu kết hợp có thể bị tách khỏi chữ mà nó đi cùng. Nếu yêu cầu đảo theo ký tự người đọc nhìn thấy, cần xác định và xử lý các cụm tương ứng.

### 8.2. Cắt chuỗi có thể cắt giữa một điểm mã

Một đoạn `substr` bắt đầu ở byte tiếp diễn của UTF-8 hoặc kết thúc giữa một dãy byte không còn biểu diễn một văn bản hợp lệ theo ý định ban đầu.

Nếu đề định nghĩa chỉ số theo điểm mã, phải ánh xạ chỉ số điểm mã sang vị trí byte hoặc làm việc trên dãy điểm mã đã giải mã. Không thể dùng trực tiếp chỉ số đó như chỉ số byte.

### 8.3. Sắp xếp byte không phải thứ tự từ điển của mọi ngôn ngữ

Thứ tự mã hoặc thứ tự byte không tự tương đương thứ tự sắp xếp của một ngôn ngữ tự nhiên. Nếu đề cho bảng chữ cái riêng, phải dùng thứ tự đó. Nếu đề chỉ yêu cầu thứ tự theo mã hoặc theo một tập ASCII đã nêu, dùng đúng quy tắc của đề.

Cũng không nên đổi sang `wstring` rồi coi mọi vấn đề đã được giải quyết. Việc chuẩn hóa, phân tách cụm ký tự và thứ tự ngôn ngữ vẫn cần quy tắc rõ ràng; kiểu lưu trữ rộng hơn không tự cung cấp các quy tắc đó.

## 9. Một phép đếm điểm mã có tiền điều kiện rõ ràng

Nếu đầu vào **đã được bảo đảm là UTF-8 hợp lệ**, có thể đếm số điểm mã bằng cách đếm những byte không có dạng byte tiếp diễn.

Trong UTF-8 hợp lệ, một byte tiếp diễn có hai bit đầu là `10`. Mỗi điểm mã có đúng một byte đầu không mang dạng đó.

```cpp
size_t count_code_points_valid_utf8(const string& s) {
    size_t count = 0;
    for (unsigned char byte : s) {
        if ((byte & 0xC0) != 0x80) {
            ++count;
        }
    }
    return count;
}
```

Hàm chạy `O(B)` thời gian với `B` là số byte và dùng bộ nhớ phụ hằng số.

Tên hàm thể hiện tiền điều kiện quan trọng: đây là phép **đếm dưới giả thiết hợp lệ**, không phải bộ kiểm tra UTF-8. Nó không kiểm tra đầy đủ độ dài dãy, vị trí byte tiếp diễn và các ràng buộc của biểu diễn hợp lệ.

Ví dụ, một chuỗi chỉ chứa byte `80` không phải UTF-8 hợp lệ; hàm trên vẫn trả `0`. Vì vậy, không dùng kết quả này để kết luận rằng chuỗi đã được giải mã hoặc xác nhận mã hóa đúng.

Hàm cũng đếm điểm mã, không đếm cụm ký tự nhìn thấy. Hai cách biểu diễn chữ có dấu trong bảng trước có thể cho số đếm khác nhau dù cách hiển thị tương tự.

## 10. Chuẩn hóa và so sánh phải theo đúng yêu cầu

Với `std::string` chứa UTF-8, so sánh bằng `==` so sánh các phần tử của chuỗi. Hai cách biểu diễn `á` ở trên có dãy byte khác nhau, nên không bằng nhau theo phép so sánh byte trực tiếp.

Điều đó không có nghĩa chương trình sai trong mọi bài. Nếu đề định nghĩa so khớp chính xác dãy mã hóa hoặc dãy ký hiệu như được cung cấp, không được tự thay đổi dữ liệu.

Nếu đề muốn coi các biểu diễn tương đương là cùng một văn bản, cần chuẩn hóa theo quy tắc mà đề chọn trước khi so sánh hoặc xây dựng trạng thái thuật toán.

Tương tự:

- Không phân biệt hoa thường cần quy tắc tương ứng.
- Bỏ dấu là một phép biến đổi khác và có thể gộp những từ vốn khác nghĩa.
- Những ký tự trông giống nhau chưa chắc là cùng điểm mã hoặc cùng ký hiệu của bài toán.

Không tự loại bỏ dấu tiếng Việt chỉ vì một mảng `26` ô dễ cài đặt hơn. Đó là thay đổi bài toán, không phải tối ưu cách biểu diễn.

## 11. Kiểm tra mã hóa khi dữ liệu trông đúng nhưng chương trình sai

Khi tên hoặc chuỗi nhìn trên màn hình có vẻ giống nhau nhưng so sánh thất bại, hãy kiểm tra lần lượt:

1. Chuỗi có khoảng trắng đầu, cuối hoặc ký tự xuống dòng còn sót không?
2. Hai nguồn có cùng mã hóa không?
3. Có dấu hiệu mã hóa ở đầu tệp không?
4. Văn bản có dùng các cách biểu diễn kết hợp khác nhau không?
5. Mã đang so sánh byte, điểm mã hay một đơn vị khác?

### 11.1. Xem giá trị byte thay vì chỉ nhìn hình hiển thị

Có thể in byte dưới dạng thập lục phân trong lúc tự kiểm tra:

```cpp
#include <iomanip>

for (unsigned char byte : s) {
    cerr << hex << setw(2) << setfill('0')
         << static_cast<int>(byte) << ' ';
}
cerr << dec << '\n';
```

Ép sang `int` để xuất giá trị số, thay vì yêu cầu luồng in chính ký tự byte. Dòng gỡ lỗi không được lẫn vào kết quả chuẩn của bài.

So sánh byte giúp thấy các ký tự không dễ quan sát, nhưng không tự giải thích toàn bộ ý nghĩa văn bản. Cần đối chiếu với mã hóa được quy định.

### 11.2. Dấu BOM ở đầu tệp

Một tệp UTF-8 có thể có dãy byte `EF BB BF` ở đầu để làm dấu nhận diện. Nếu luồng cung cấp nguyên các byte này mà chương trình không xử lý theo định dạng, chúng có thể xuất hiện trước token đầu và gây bất ngờ cho cách đọc.

Chỉ bỏ dấu đó khi hợp đồng dữ liệu cho phép coi nó là dấu nhận diện, và chỉ xử lý ở vị trí thích hợp. Không xóa mọi lần xuất hiện của cùng dãy byte trong văn bản như một bước làm sạch tùy ý.

Nếu đề bảo đảm đầu vào chỉ có ASCII theo đúng định dạng, một tệp tự tạo có BOM hoặc một mã hóa khác có thể không thuộc miền đầu vào đã hứa. Cần phân biệt lỗi tạo dữ liệu với lỗi của lời giải trên dữ liệu hợp lệ.

### 11.3. Không sửa bằng những phép thay thế mù quáng

Xóa mọi byte có giá trị lớn hơn `127` sẽ làm mất dữ liệu ngoài ASCII. Bỏ mọi khoảng trắng có thể nối các từ vốn tách biệt. Chuyển toàn bộ sang chữ thường có thể phá bài phân biệt hoa thường.

Mỗi bước chuẩn hóa phải có căn cứ từ đặc tả. Nếu không, bước “sửa dữ liệu” có thể che triệu chứng của một lỗi đọc hoặc đổi yêu cầu bài toán.

## 12. Khi bài thật sự yêu cầu xử lý Unicode

Hãy chia thành các lớp rõ ràng:

1. **Đọc dữ liệu:** lấy đúng các byte hoặc đơn vị đầu vào, giữ những dấu phân cách có ý nghĩa.
2. **Giải mã và kiểm tra:** chuyển từ mã hóa được quy định sang biểu diễn mà thuật toán dùng; xử lý dữ liệu không hợp lệ theo yêu cầu nếu có.
3. **Chuẩn hóa nếu được yêu cầu:** thực hiện đúng quy tắc tương đương, hoa thường hoặc các biến đổi khác.
4. **Chọn đơn vị thuật toán:** điểm mã, cụm ký tự hoặc một bảng ký hiệu do bài định nghĩa.
5. **Chạy thuật toán và mã hóa đầu ra:** giữ đúng cách biểu diễn và định dạng cần xuất.

Không cần thực hiện mọi lớp nếu đề chỉ cho `a..z`. Khi đó giả thiết đơn giản là một phần có chủ đích của bài và nên được tận dụng.

Ngược lại, nếu đề đã yêu cầu Unicode đầy đủ, một vài phép trừ mã và kiểm tra byte đơn lẻ thường không đủ. Cần dùng một cách xử lý đúng chuẩn và đúng phạm vi được yêu cầu, đồng thời kiểm tra môi trường thi có cho phép công cụ hoặc thư viện tương ứng không.

## 13. Độ phức tạp cần nêu rõ đơn vị độ dài

Với chuỗi ASCII giới hạn một byte cho mỗi ký hiệu, `n = s.size()` cũng là số ký hiệu nên cách viết `O(n)` thường rõ ràng.

Với UTF-8, có thể dùng:

- `B`: số byte.
- `P`: số điểm mã.
- `G`: số cụm ký tự theo quy tắc đang dùng.

Một vòng duyệt `std::string` như trên làm `O(B)` công việc. Một thuật toán trên dãy điểm mã đã giải mã có số phần tử là `P`, nhưng vẫn phải tính cả chi phí giải mã và vùng lưu dãy đó.

Mảng `256` ô có bộ nhớ cố định cho đếm byte; nó không đại diện được trực tiếp mọi điểm mã Unicode. Nếu chỉ một tập ký hiệu nhỏ thực sự xuất hiện, ánh xạ hoặc nén tọa độ có thể tránh một mảng quá lớn, nhưng phải làm sau khi xác định đúng ký hiệu cần nén.

Lựa chọn kiểu bộ đếm cũng theo giới hạn số lần xuất hiện. Bảng chữ cái nhỏ không có nghĩa số lần xuất hiện mỗi ký hiệu cũng nhỏ.

## 14. Tự tạo kiểm thử theo giả thiết bảng chữ cái

Chỉ yêu cầu chương trình đáp ứng các dữ liệu thuộc miền hợp lệ của bài. Khi kiểm tra một lời giải có phạm vi rộng hơn, có thể tách các nhóm sau:

| Nhóm | Điều cần kiểm tra |
|---|---|
| Chữ đầu và cuối bảng, như `a`, `z` | Hai biên của ánh xạ chỉ số |
| Chữ hoa và chữ thường | Quy tắc phân biệt hoặc gộp |
| Chữ số, dấu câu, khoảng trắng | Có thật sự thuộc bảng ký hiệu không |
| Một ký hiệu lặp nhiều lần | Kiểu bộ đếm và kết quả hòa |
| Ký tự UTF-8 nhiều byte | Không nhầm số byte với số điểm mã |
| Dạng một điểm mã và dạng kết hợp | Quy tắc so sánh và chuẩn hóa |
| Byte không tạo UTF-8 hợp lệ nếu đề cho phép kiểm tra lỗi | Không nhầm phép đếm với bộ xác nhận mã hóa |
| Dấu nhận diện đầu tệp nếu định dạng cho phép | Không làm lệch token đầu |

Với bài chỉ có chữ thường ASCII, `A` hoặc chữ có dấu là dữ liệu ngoài miền, không phải phản ví dụ hợp lệ cho công thức `c - 'a'` dưới tiền điều kiện đó. Nhưng nếu đề thực sự cho các ký hiệu ấy, cùng dữ liệu sẽ là bằng chứng rằng trạng thái `26` ô hoặc cách ánh xạ đang thiếu.

Khi hệ thống chấm báo Runtime Error, hãy kiểm tra việc dùng `char` âm hoặc ký hiệu ngoài miền làm chỉ số. Khi báo Wrong Answer, hãy kiểm tra đơn vị độ dài, cách xử lý hoa thường và phép cắt hoặc đảo có đang thao tác trên byte thay vì đơn vị đề yêu cầu không.

## 15. Bài tập tự luyện

### Bài 1 — Miền của chỉ số

Mã dùng `frequency[c - 'a']` với mảng `26` ô. Dưới quy ước ASCII, vì sao ký tự `A` không hợp lệ cho cách truy cập đó? Ép `c` sang `unsigned char` có làm `A` trở thành một chữ thường không?

### Bài 2 — Đếm byte hay đếm chữ?

Một chuỗi UTF-8 chứa chữ `á`, có byte `C3 A1`. Mảng tần suất `256` ô đếm hai byte đó. Kết quả đang đo điều gì? Vì sao chuyển chỉ số sang `unsigned char` vẫn chưa tạo được bảng tần suất điểm mã?

### Bài 3 — Ba loại độ dài

So sánh `U+00E1` với dãy `U+0061 U+0301`. Với UTF-8, mỗi biểu diễn có bao nhiêu byte và bao nhiêu điểm mã? Vì sao số ký tự nhìn thấy có thể giống nhau?

### Bài 4 — Tiền điều kiện của một hàm

Hàm `count_code_points_valid_utf8` trả `0` cho một chuỗi chỉ chứa byte `80`. Có thể kết luận chuỗi đó là một văn bản UTF-8 rỗng hợp lệ không? Hàm thiếu trách nhiệm nào nếu muốn dùng nó làm bộ kiểm tra mã hóa?

### Bài 5 — Đảo chuỗi

Vì sao đảo trực tiếp các byte `C3 A1` làm hỏng biểu diễn chữ `á`? Nếu đã giải mã rồi đảo từng điểm mã, có luôn giữ được một chữ gồm chữ nền và dấu kết hợp không?

### Bài 6 — Chuẩn hóa không được yêu cầu

Đề yêu cầu so khớp chính xác, phân biệt hoa thường. Một bạn chuyển mọi chuỗi sang chữ thường và bỏ dấu trước khi so sánh. Vì sao đây có thể là thay đổi bài toán dù các chuỗi sau biến đổi dễ xử lý hơn?

## 16. Gợi ý tự đối chiếu

**Bài 1.** `A` không thuộc đoạn ASCII `a..z`, nên hiệu mã không nằm trong `0..25`. `unsigned char` chỉ thay cách biểu diễn giá trị byte để tránh giá trị âm; nó không thực hiện chuyển hoa thành thường hoặc kiểm tra thành viên bảng chữ cái.

**Bài 2.** Kết quả đo tần suất byte `C3` và `A1`, không phải tần suất của điểm mã `U+00E1`. Muốn đếm điểm mã cần hiểu và giải mã dãy byte thành đúng đơn vị đó; sửa dấu của chỉ số không thay thế bước giải mã.

**Bài 3.** `U+00E1` có `2` byte và `1` điểm mã. Dãy chữ `a` với dấu sắc kết hợp có `3` byte và `2` điểm mã. Bộ trình bày văn bản có thể ghép chữ nền và dấu thành cùng một cụm nhìn thấy.

**Bài 4.** Không. Byte tiếp diễn đứng riêng không tạo thành UTF-8 hợp lệ. Hàm chỉ đếm dưới giả thiết hợp lệ, chưa kiểm tra đầy đủ cấu trúc và các ràng buộc của mã hóa. Việc trả một số không xác nhận tiền điều kiện đã đúng.

**Bài 5.** Đảo byte tạo `A1 C3`, làm mất thứ tự byte đầu và byte tiếp diễn cần có. Đảo điểm mã cũng có thể đưa dấu kết hợp ra trước hoặc gắn sai chữ nền. Đảo theo ký tự nhìn thấy cần xác định cụm tương ứng theo quy tắc bài toán.

**Bài 6.** Hai chuỗi khác nhau theo yêu cầu gốc có thể bị gộp thành cùng một chuỗi sau biến đổi. Thuật toán lúc đó giải một quan hệ so sánh khác với đặc tả; việc cài đặt thuận tiện hơn không chứng minh phép gộp hợp lệ.

## 17. Danh sách tự kiểm tra trước khi nộp

1. Bảng ký hiệu được đề cho chính xác là gì?
2. Có đang tự giả định `a..z`, ASCII hoặc một thứ tự mã chưa được đề bảo đảm không?
3. Mọi giá trị dùng làm chỉ số có nằm trong miền mảng không?
4. Khi thao tác theo byte, đã xử lý đúng khả năng `char` có dấu chưa?
5. Những hàm phân loại một byte có bị dùng như một bộ xử lý Unicode không?
6. Độ dài và chỉ số của đề được tính theo byte, điểm mã hay đơn vị khác?
7. Cắt, đảo và so sánh chuỗi có giữ đúng đơn vị đó không?
8. Các bước chuẩn hóa có thật sự được yêu cầu không?
9. Bộ đếm, cấu trúc ánh xạ và bộ nhớ có phù hợp giới hạn không?

Giả thiết về bảng chữ cái là một phần của lời giải và chứng minh chỉ số an toàn. Khi tách rõ ký hiệu của bài toán khỏi mã hóa lưu trữ, bạn có thể dùng các cách đếm đơn giản ở đúng phạm vi và nhận ra khi nào cần một mô hình văn bản đầy đủ hơn.