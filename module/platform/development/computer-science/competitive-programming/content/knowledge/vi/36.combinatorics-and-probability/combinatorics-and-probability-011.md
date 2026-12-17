# Đánh giá sai số và kiểm chứng bằng liệt kê trường hợp nhỏ

Trong bài toán tổ hợp và xác suất, một đáp án sai thường xuất phát từ một trong ba tầng: đếm sai đối tượng, tính đúng công thức nhưng sai số học, hoặc dùng một phép xấp xỉ không đủ chính xác. Ba tầng này cần ba cách kiểm tra khác nhau. Tăng số chữ số in ra không thể sửa một mẫu số sai; chạy mô phỏng nhiều hơn cũng không chứng minh một công thức đếm là đúng.

Bài học này tập trung vào cách xây dựng lời giải có thể tự kiểm chứng trước khi nộp lên hệ thống chấm: xác định đại lượng cần tính, chọn biểu diễn số phù hợp, đánh giá sai số, rồi đối chiếu thuật toán nhanh với một bộ giải vét cạn độc lập trên miền nhỏ.

## 1. Mục tiêu và quy trình làm việc

Sau bài này, bạn cần làm được các việc sau:

- Phân biệt lỗi mô hình, lỗi số học nguyên, sai số dấu phẩy động và sai số xấp xỉ.
- Đọc đúng điều kiện chấp nhận sai số của đề bài.
- Tạo một bộ giải tham chiếu bằng cách liệt kê hết các kết quả nhỏ.
- So sánh lời giải nhanh với kết quả tham chiếu mà không nhầm nhiễu số với lỗi thuật toán.
- Lưu lại ca sai và dùng nó để sửa lỗi, thay vì chỉ thử thêm vài ví dụ thuận mắt.

Quy trình phù hợp với luyện thi lập trình:

~~~text
Đọc ràng buộc và điều kiện sai số
          ↓
Viết rõ không gian mẫu, biến cố, đại lượng đầu ra
          ↓
Xây dựng lời giải nhanh trong giới hạn thời gian/bộ nhớ
          ↓
Viết bộ giải nhỏ độc lập, ưu tiên số nguyên chính xác
          ↓
Đối chiếu nhiều đầu vào nhỏ và các trường hợp biên
          ↓
Kiểm tra ổn định số và tài nguyên trên đầu vào lớn
          ↓
Nộp bài, dùng phản hồi của hệ thống chấm để định hướng sửa lỗi
~~~

Vét cạn nhỏ kiểm tra tính đúng của mô hình và cài đặt trên miền đã xét. Nó không thay thế chứng minh thuật toán, cũng không chứng minh rằng lời giải chạy đủ nhanh ở giới hạn lớn.

## 2. Phân loại lỗi trước khi chọn cách kiểm tra

| Loại vấn đề | Ví dụ | Cách xử lý chính |
|---|---|---|
| Mô hình hoặc công thức sai | Đếm một tập con nhiều lần; coi các kết quả không đồng xác suất là đồng xác suất | Viết lại định nghĩa đối tượng; liệt kê và đối chiếu |
| Số học nguyên sai | Tràn khi nhân; chia nguyên làm mất phần lẻ | Chứng minh miền giá trị trung gian; đổi biểu diễn |
| Sai số dấu phẩy động | Cộng nhiều số nhỏ; trừ hai số gần nhau | Đổi công thức, thứ tự tính hoặc độ chính xác |
| Sai số xấp xỉ | Cắt bỏ đuôi một tổng xác suất | Chặn phần bỏ đi và phân bổ ngân sách sai số |
| Sai số lấy mẫu | Ước lượng xác suất bằng mô phỏng ngẫu nhiên | Phân tích số mẫu và độ tin cậy |
| Lỗi hiệu năng | Bộ giải đúng nhưng liệt kê quá nhiều trạng thái | Phân tích độ phức tạp và đo riêng trên dữ liệu lớn |

Một kết quả lệch `0.25` so với đáp án `0.5` thường không phải chuyện cần đổi `double` thành `long double`. Hãy kiểm tra mẫu số, điều kiện biên và cách đếm trước.

Ngược lại, một kết quả lệch ở chữ số rất xa sau dấu phẩy có thể chỉ là sai số làm tròn, nhưng chỉ được chấp nhận khi nó nằm trong tiêu chuẩn của đề.

## 3. Sai số tuyệt đối, tương đối và điều kiện của bộ chấm

Gọi giá trị cần tính là x, kết quả tính được là y.

### 3.1. Sai số tuyệt đối

~~~text
E_abs = |y - x|
~~~

Đại lượng này có cùng đơn vị với kết quả. Nếu đang tính một xác suất trong đoạn [0, 1], sai số tuyệt đối cho biết trực tiếp độ lệch trên thang xác suất.

Ví dụ: x = 0.125, y = 0.1250001 thì sai số tuyệt đối bằng 0.0000001.

### 3.2. Sai số tương đối

Với x khác 0:

~~~text
E_rel = |y - x| / |x|
~~~

Sai số tương đối đo độ lệch so với độ lớn của đáp án.

- x = 1 000 000, y = 1 000 000.01: sai số tuyệt đối là 0.01, sai số tương đối là khoảng 10^-8.
- x = 10^-12, y = 2 × 10^-12: sai số tuyệt đối là 10^-12 nhưng sai số tương đối bằng 1.

Vì thế, một sai số tuyệt đối nhỏ chưa chắc là sai số tương đối nhỏ. Tại x = 0, biểu thức sai số tương đối phía trên không được định nghĩa.

### 3.3. Không tự thay tiêu chuẩn của đề

Bộ chấm có thể dùng điều kiện sai số tuyệt đối, tương đối hoặc kết hợp. Phải đọc đúng biểu thức, không chỉ nhìn thấy chữ “epsilon”.

Một cách so sánh hữu ích trong bộ kiểm thử nội bộ là:

~~~text
|a - b| ≤ atol + rtol × max(|a|, |b|)
~~~

Trong đó:

- `atol` bảo vệ vùng gần 0.
- `rtol` điều chỉnh theo quy mô của kết quả.

Đây không mặc nhiên là công thức của bộ chấm. Chẳng hạn, điều kiện “sai số tuyệt đối hoặc sai số tương đối không vượt ngưỡng” thường dẫn đến một biểu thức dùng `max` giữa hai ngưỡng, không phải tổng hai ngưỡng. Bộ kiểm thử muốn mô phỏng chính xác bộ chấm phải dùng đúng quy tắc được công bố.

Không dùng phép kiểm tra `a == b` để so sánh hai kết quả dấu phẩy động nói chung. Cũng không dùng một `eps` thật lớn chỉ để làm mọi ca thử đều qua.

### 3.4. Kiểm tra giá trị không hữu hạn trước

Một phép tính có thể tạo `NaN` hoặc vô cực do chia cho 0, tràn hoặc phép toán không hợp lệ. Khi đó, so sánh sai số thông thường dễ cho kết luận khó hiểu.

Trong bộ kiểm thử xác suất:

1. Kiểm tra kết quả hữu hạn.
2. Kiểm tra nó không lệch đáng kể khỏi đoạn [0, 1].
3. Sau đó mới so sánh với đáp án tham chiếu.

Không kẹp mọi kết quả về [0, 1] ngay từ đầu. Một giá trị như 1.2 là bằng chứng cần điều tra, không phải nhiễu số để che đi.

## 4. Chọn biểu diễn số trước khi tối ưu

### 4.1. Số đếm nên được giữ chính xác khi có thể

Nếu đề yêu cầu số cách, ưu tiên số nguyên, số nguyên lớn hoặc phép tính theo modulo mà đề chỉ định.

Nếu cần xác suất của các kết quả đồng xác suất:

~~~text
P(A) = số kết quả thuộc A / tổng số kết quả
~~~

Có thể đếm tử số và mẫu số bằng số nguyên trước, rồi thực hiện phép chia thực ở cuối. Điều này tránh tích lũy sai số qua nhiều phép cộng xác suất.

Tuy nhiên, phải chứng minh cả giá trị trung gian đều vừa kiểu dữ liệu. Một đáp án cuối nhỏ không bảo đảm tích trung gian cũng nhỏ.

~~~cpp
// Sai nếu numerator và denominator đều là số nguyên:
// phép chia nguyên xảy ra trước khi ép kiểu.
long double wrong = (long double)(numerator / denominator);

// Đúng về thứ tự chuyển kiểu:
long double value =
    (long double)numerator / (long double)denominator;
~~~

Tương tự, ép kiểu sau một phép nhân nguyên bị tràn không thể khôi phục kết quả đã mất.

### 4.2. Phân số chính xác không đồng nghĩa với số thực chính xác

Một phân số hữu tỉ có thể được lưu chính xác bằng hai số nguyên, nhưng khi đổi sang `double` hoặc `long double`, kết quả thường vẫn phải làm tròn.

Điều này tạo hai tầng tham chiếu:

- Tử số và mẫu số là bằng chứng chính xác của phép đếm.
- Giá trị dấu phẩy động sau phép chia chỉ là một xấp xỉ của phân số đó.

Nếu cần độ chính xác khắt khe hơn khả năng kiểu số hiện có, hãy giữ phép so sánh ở dạng chính xác khi thích hợp hoặc dùng thư viện đa chính xác được môi trường thi cho phép. Khi nhân chéo hai phân số, vẫn phải kiểm tra nguy cơ tràn.

### 4.3. Modulo không thay thế xác suất thực

`count % MOD` chỉ giữ phần dư, không giữ độ lớn của số đếm. Không thể lấy hai phần dư, chia như số thực rồi coi đó là xác suất.

Nghịch đảo modulo chỉ giải quyết phép chia trong cấu trúc số học modulo khi điều kiện tồn tại được thỏa mãn. Nó không tạo ra biểu diễn thập phân của một xác suất.

### 4.4. Độ chính xác của kiểu số và số chữ số in ra

`long double` có thể giúp, nhưng số bit chính xác của nó phụ thuộc trình biên dịch và nền tảng. Không mặc định rằng nó luôn chính xác hơn `double`.

Có thể xem `std::numeric_limits<T>::epsilon()` và `digits` để biết đặc tính kiểu số. Epsilon của kiểu số mô tả độ phân giải gần 1, không phải một ngưỡng sai số tuyệt đối áp dụng cho mọi phép tính.

In thêm chữ số chỉ tránh mất thông tin ở bước xuất kết quả; nó không sửa được phép tính đã sai. Với bài nộp, dùng định dạng đề yêu cầu và số chữ số đủ cho ngưỡng sai số. Với nhật ký kiểm thử, nên in nhiều chữ số để thấy rõ mức lệch.

## 5. Sai số có thể tích lũy như thế nào?

### 5.1. Cộng nhiều hạng

Khi cộng một số rất nhỏ vào một tổng rất lớn, phần nhỏ có thể bị làm tròn mất. Nếu lặp lại nhiều lần, kết quả phụ thuộc thứ tự cộng.

Các cách cải thiện thường gặp:

- Cộng theo cặp để giảm chiều sâu chuỗi cộng.
- Khi phù hợp, cộng từ các trị tuyệt đối nhỏ đến lớn.
- Dùng cộng bù như Kahan cho một dãy dài.
- Đổi công thức để tránh tạo các đại lượng có quy mô chênh lệch quá lớn.

Kahan không sửa công thức sai và không bảo đảm loại bỏ mọi sai số.

### 5.2. Triệt tiêu khi trừ gần bằng nhau

Nếu cần một xác suất rất nhỏ, tính `1 - q` khi q rất gần 1 có thể làm mất nhiều chữ số có nghĩa. Nếu có cách tính trực tiếp biến cố hiếm đó bằng quy hoạch động hoặc tổng các xác suất nhỏ không âm, cách trực tiếp thường đáng ưu tiên.

Tính biến cố bù là công cụ tốt về mặt tổ hợp, nhưng vẫn phải đánh giá tác động số học của phép trừ cuối.

### 5.3. Tích dài, tràn và hụt số

Công thức gồm giai thừa hoặc lũy thừa có thể tạo số khổng lồ rồi mới chia về một xác suất nhỏ. Số trung gian có thể tràn dù kết quả cuối nằm trong [0, 1].

Các hướng xử lý:

- Rút gọn các thừa số trước khi nhân.
- Dùng quan hệ truy hồi giữa các giá trị lân cận.
- Chuẩn hóa trạng thái trong quy hoạch động.
- Dùng log khi chỉ cần so sánh tích hoặc khi thật sự cần xử lý xác suất cực nhỏ.

Dùng log không tự động giải quyết mọi vấn đề. Phép cộng các xác suất trong miền log cần cách tính ổn định riêng; chuyển ngược bằng hàm mũ vẫn có thể hụt số.

Một kết quả bị làm tròn thành 0 có thể chấp nhận nếu đề chỉ yêu cầu sai số tuyệt đối lớn hơn xác suất thật. Nó có thể hoàn toàn không chấp nhận nếu đề yêu cầu sai số tương đối. Quyết định phải dựa trên tiêu chuẩn đầu ra.

### 5.4. Tách ngân sách sai số

Có thể tổ chức phân tích thành:

~~~text
Sai số tổng
≤ sai số mô hình xấp xỉ
+ sai số cắt bỏ
+ sai số số học
+ sai số xuất kết quả
~~~

Phân rã cụ thể phụ thuộc thuật toán. Đây là cách lên kế hoạch, không phải giấy phép gán tùy ý một ngưỡng cho từng phần mà không chứng minh.

Ví dụ, nếu bỏ một nhóm hạng không âm khỏi tổng xác suất, tổng khối lượng xác suất bị bỏ là một chặn trên trực tiếp cho sai số tuyệt đối do việc cắt bỏ. Không được suy ra chặn đó chỉ vì “các hạng cuối trông nhỏ”.

## 6. Liệt kê nhỏ: tạo một bộ giải tham chiếu đáng tin

Bộ giải tham chiếu, còn gọi là oracle, nên đơn giản và độc lập với lời giải nhanh.

Nếu lời giải nhanh dùng truy hồi, oracle tốt thường là liệt kê trực tiếp từng đối tượng và kiểm tra định nghĩa. Viết cùng một truy hồi bằng hai kiểu dữ liệu không phải là kiểm chứng độc lập mạnh: hai chương trình có thể cùng chứa một lỗi chuyển trạng thái.

### 6.1. Hai mức “liệt kê hết” khác nhau

Cần phân biệt:

1. Liệt kê hết các kết quả của một đầu vào để tính chính xác đáp án của đầu vào đó.
2. Liệt kê hết các đầu vào thuộc một miền nhỏ để so sánh hai bộ giải.

Ví dụ, liệt kê mọi chuỗi nhị phân độ dài 8 chỉ giải một giá trị n = 8. Nếu bài còn có tham số xác suất p, việc đó không kiểm tra mọi p.

Một bộ kiểm thử mạnh thực hiện cả hai mức trong miền đủ nhỏ.

### 6.2. Các quy tắc để oracle không tự lừa mình

- Xác định rõ đối tượng được liệt kê: chuỗi, tập con, hoán vị hay kết quả có nhãn.
- Mỗi kết quả phải xuất hiện đúng số lần theo định nghĩa.
- Chỉ dùng “đếm đạt / đếm tất cả” khi các kết quả đồng xác suất.
- Với kết quả có xác suất khác nhau, phải cộng đúng trọng số.
- Xử lý trường hợp rỗng, tổng xác suất bằng 0 hoặc biến cố chắc chắn.
- Chọn miền nhỏ sao cho cả liệt kê và số học chính xác đều an toàn.
- Giữ oracle chậm và dễ đọc; không đưa toàn bộ tối ưu của lời giải nhanh vào nó.

Với n phần tử, tập con có 2^n cấu hình; hoán vị có n! cấu hình. Nếu mỗi cấu hình cần O(n) để kiểm tra thì phải tính cả thừa số đó. Không đợi đến khi hết thời gian mới phát hiện oracle cũng đang chạy ở kích thước lớn.

## 7. Ví dụ xuyên suốt: không có hai lần ngửa liên tiếp

### 7.1. Đề bài học tập

Tung độc lập một đồng xu n lần. Mỗi lần có xác suất ngửa là p, sấp là 1 - p. Tính xác suất chuỗi kết quả không chứa hai lần ngửa liên tiếp.

Quy ước:

- Chuỗi rỗng hợp lệ.
- Chuỗi một lần tung luôn hợp lệ.
- p có thể bằng 0 hoặc 1.
- Trong bộ kiểm thử chính xác nhỏ, biểu diễn p = a/b với 0 ≤ a ≤ b.

Đây là bài phù hợp để vừa kiểm tra mô hình xác suất, vừa kiểm tra sai số.

### 7.2. Lời giải nhanh bằng quy hoạch động

Gọi q[n] là xác suất chuỗi độ dài n hợp lệ.

~~~text
q[0] = 1
q[1] = 1
~~~

Với n ≥ 2, chia các chuỗi hợp lệ thành hai nhóm rời nhau theo phần cuối:

1. Kết thúc bằng sấp: phần trước là một chuỗi hợp lệ độ dài n - 1, đóng góp (1 - p) × q[n - 1].
2. Kết thúc bằng ngửa: ký tự ngay trước bắt buộc là sấp, nên đuôi là “sấp, ngửa”; phần trước đuôi là chuỗi hợp lệ độ dài n - 2, đóng góp (1 - p) × p × q[n - 2].

Do các lần tung độc lập:

~~~text
q[n] = (1 - p) × q[n - 1]
     + p × (1 - p) × q[n - 2]
~~~

Thuật toán cần O(n) thời gian và O(1) bộ nhớ phụ. Các hệ số không âm giúp tránh phép trừ hai xác suất gần nhau. Tuy vậy, với n rất lớn, đáp án có thể cực nhỏ và vấn đề hụt số vẫn cần được xét theo ràng buộc thực tế.

Khi p = 1/2, có thể tự đối chiếu:

| n | Số chuỗi hợp lệ | Tổng số chuỗi | Xác suất |
|---:|---:|---:|---:|
| 0 | 1 | 1 | 1 |
| 1 | 2 | 2 | 1 |
| 2 | 3 | 4 | 0.75 |
| 3 | 5 | 8 | 0.625 |
| 4 | 8 | 16 | 0.5 |
| 5 | 13 | 32 | 0.40625 |
| 6 | 21 | 64 | 0.328125 |

Các giá trị này chưa đủ kiểm tra một cài đặt hỗ trợ p bất kỳ. Một lỗi chỉ đúng với đồng xu cân bằng vẫn có thể qua hết bảng.

### 7.3. Oracle nguyên cho đồng xu có p = a/b

Mã hóa ngửa bằng bit 1, sấp bằng bit 0. Với một chuỗi có h lần ngửa và n - h lần sấp:

~~~text
P(chuỗi) = a^h × (b - a)^(n - h) / b^n
~~~

Mọi chuỗi có cùng mẫu số b^n. Vì vậy, oracle có thể:

1. Liệt kê mọi mặt nạ bit từ 0 đến 2^n - 1.
2. Kiểm tra trực tiếp xem có hai bit 1 kề nhau không.
3. Tính trọng số nguyên của chuỗi bằng cách nhân a hoặc b - a ở từng vị trí.
4. Cộng trọng số của các chuỗi hợp lệ.
5. Trả về phân số “tổng trọng số / b^n”.

Với n ≤ 12 và b ≤ 10, mẫu số không vượt 10^12. Mỗi trọng số và tổng trọng số hợp lệ đều không vượt mẫu số, nên `uint64_t` đủ cho oracle này.

Đây là miền kiểm thử được chọn có chủ đích, không phải cam kết rằng `uint64_t` đủ cho mọi n, b.

Ví dụ, n = 2 và p = 1/3:

| Chuỗi | Trọng số nguyên, mẫu số 9 | Hợp lệ |
|---|---:|---|
| Sấp, sấp | 4 | Có |
| Sấp, ngửa | 2 | Có |
| Ngửa, sấp | 2 | Có |
| Ngửa, ngửa | 1 | Không |

Xác suất cần tìm là 8/9, không phải 3/4. Có ba trong bốn chuỗi hợp lệ, nhưng bốn chuỗi không đồng xác suất.

## 8. Bộ kiểm thử C++17 hoàn chỉnh

Chương trình dưới đây là công cụ kiểm thử cục bộ, không phải mẫu đọc/ghi đầu vào để nộp nguyên xi. Nó kiểm tra mọi bộ tham số:

~~~text
0 ≤ n ≤ 12
1 ≤ b ≤ 10
0 ≤ a ≤ b
~~~

Oracle dùng liệt kê và số nguyên; lời giải nhanh dùng truy hồi xác suất. Hai cách dựa trên hai cấu trúc tính toán khác nhau.

~~~cpp
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <stdexcept>

using u64 = std::uint64_t;
using Real = long double;

struct Fraction {
    u64 numerator;
    u64 denominator;
};

Fraction brute_probability(int n, int a, int b) {
    if (n < 0 || n > 12 || b < 1 || b > 10 || a < 0 || a > b) {
        throw std::invalid_argument("outside exact oracle domain");
    }

    u64 denominator = 1;
    for (int i = 0; i < n; ++i) {
        denominator *= static_cast<u64>(b);
    }

    u64 numerator = 0;
    const u64 number_of_masks = 1ULL << n;

    for (u64 mask = 0; mask < number_of_masks; ++mask) {
        bool valid = true;
        bool previous_head = false;
        u64 weight = 1;

        for (int i = 0; i < n; ++i) {
            const bool head = ((mask >> i) & 1ULL) != 0;

            if (head && previous_head) {
                valid = false;
            }
            previous_head = head;

            weight *= static_cast<u64>(head ? a : b - a);
        }

        if (valid) {
            numerator += weight;
        }
    }

    return {numerator, denominator};
}

Real fast_probability(int n, Real p) {
    if (n < 0 || !(p >= 0 && p <= 1)) {
        throw std::invalid_argument("invalid input");
    }

    if (n <= 1) {
        return 1;
    }

    const Real tail = 1 - p;
    Real previous_two = 1;  // q[0]
    Real previous_one = 1;  // q[1]

    for (int length = 2; length <= n; ++length) {
        const Real current =
            tail * previous_one + p * tail * previous_two;
        previous_two = previous_one;
        previous_one = current;
    }

    return previous_one;
}

bool close_enough(Real x, Real y, Real atol, Real rtol) {
    if (!std::isfinite(x) || !std::isfinite(y)) {
        return false;
    }

    const Real scale = std::max(std::abs(x), std::abs(y));
    return std::abs(x - y) <= atol + rtol * scale;
}

int main() {
    // Nguong cho bo kiem thu noi bo nay, khong phai moi de thi.
    const Real atol = 1e-12L;
    const Real rtol = 1e-12L;

    int tested = 0;
    Real maximum_absolute_error = 0;
    Real maximum_relative_error = 0;

    std::cout << std::setprecision(20);

    for (int n = 0; n <= 12; ++n) {
        for (int b = 1; b <= 10; ++b) {
            for (int a = 0; a <= b; ++a) {
                const Fraction exact = brute_probability(n, a, b);
                const Real reference =
                    static_cast<Real>(exact.numerator) /
                    static_cast<Real>(exact.denominator);

                const Real p =
                    static_cast<Real>(a) / static_cast<Real>(b);
                const Real actual = fast_probability(n, p);

                const bool in_range =
                    std::isfinite(actual) &&
                    actual >= -atol && actual <= 1 + atol;

                if (!in_range ||
                    !close_enough(actual, reference, atol, rtol)) {
                    std::cout << "MISMATCH\n";
                    std::cout << "n=" << n
                              << " a=" << a << " b=" << b << '\n';
                    std::cout << "exact=" << exact.numerator
                              << '/' << exact.denominator << '\n';
                    std::cout << "reference=" << reference << '\n';
                    std::cout << "actual=" << actual << '\n';
                    std::cout << "absolute_error="
                              << std::abs(actual - reference) << '\n';
                    return 1;
                }

                const Real error = std::abs(actual - reference);
                maximum_absolute_error =
                    std::max(maximum_absolute_error, error);

                if (reference != 0) {
                    maximum_relative_error =
                        std::max(maximum_relative_error,
                                 error / std::abs(reference));
                }

                ++tested;
            }
        }
    }

    std::cout << "OK, tested=" << tested << '\n';
    std::cout << "max_absolute_error="
              << maximum_absolute_error << '\n';
    std::cout << "max_relative_error_for_nonzero_reference="
              << maximum_relative_error << '\n';
}
~~~

### 8.1. Hiểu đúng kết quả kiểm thử

Có 65 cặp (a, b) trong miền trên và 13 giá trị n, nên chương trình thực hiện 845 phép đối chiếu. Các phân số tương đương như 1/2 và 2/4 được kiểm tra riêng, điều này không làm sai phép kiểm thử.

Nếu thành công, kết luận đúng là:

> Lời giải nhanh khớp oracle trong ngưỡng đã chọn trên toàn bộ 845 bộ tham số nhỏ đã kiểm tra.

Không kết luận rằng sai số tối đa trên mọi đầu vào lớn đã được chứng minh bằng sai số lớn nhất quan sát được.

Oracle có chi phí O(n × 2^n) cho một bộ tham số và O(1) bộ nhớ phụ. Lời giải nhanh có chi phí O(n) và O(1). Việc giữ oracle ở n ≤ 12 là một phần của thiết kế công cụ, không phải giới hạn bài toán cần giải.

### 8.2. Giới hạn của oracle này

- Tử số và mẫu số chính xác, nhưng `reference` sau phép chia vẫn có sai số biểu diễn.
- p đưa vào lời giải nhanh cũng là một xấp xỉ của a/b.
- Các ca nhỏ không gây áp lực giống một chuỗi cập nhật rất dài.
- Ngưỡng 10^-12 phù hợp làm ngưỡng kiểm tra nội bộ cho ví dụ này, không được sao chép mù quáng sang bài khác.

Nếu đề yêu cầu đầu ra rất nghiêm ngặt, cần bổ sung phân tích sai số hoặc tham chiếu có độ chính xác cao hơn. Không chỉ hạ ngưỡng rồi mặc định bên nào khác biệt là bên sai.

## 9. Thiết kế tập kiểm thử ngoài ví dụ nhỏ

### 9.1. Ca biên có đáp án suy ra ngay

Với bài không có hai lần ngửa liên tiếp:

- n = 0, 1: xác suất bằng 1.
- p = 0: xác suất bằng 1 với mọi n.
- p = 1: xác suất bằng 0 khi n ≥ 2.
- n = 2: xác suất bằng 1 - p².
- p rất gần 0 hoặc 1: dễ bộc lộ lỗi số học hoặc điều kiện biên.

Đáp án suy ra bằng lập luận riêng là nguồn tham chiếu có giá trị, kể cả khi n quá lớn để vét cạn.

### 9.2. Tính chất bất biến và quan hệ giữa các đầu vào

Khi chưa có đáp án chính xác cho ca lớn, có thể kiểm tra các tính chất cần thiết:

- Xác suất nằm trong [0, 1].
- Với cùng p, q[n + 1] ≤ q[n], vì thêm một lần tung không thể cứu một tiền tố đã không hợp lệ.
- Với cùng n, tăng p không được làm xác suất “không có hai lần ngửa liên tiếp” tăng.
- Tổng xác suất của các trạng thái rời nhau, đầy đủ trong một DP phân phối phải xấp xỉ 1.

Các bất đẳng thức dấu phẩy động cần một dung sai nhỏ thích hợp. Kiểm tra tính chất chỉ phát hiện một số lỗi; một chương trình luôn trả 0 cũng có thể vượt qua nhiều tính chất đơn giản.

### 9.3. Kiểm thử ngẫu nhiên bổ sung

Sau miền vét cạn, có thể sinh thêm đầu vào nhỏ hoặc trung bình và so sánh với oracle nếu vẫn đủ tài nguyên.

Cần lưu:

- Seed của bộ sinh.
- Đầu vào cụ thể.
- Kết quả tham chiếu và kết quả thực tế.
- Sai số tuyệt đối, tương đối hoặc phần đếm bị lệch.
- Phiên bản chương trình đang được kiểm tra.

Seed giúp tái hiện quá trình sinh, nhưng lưu chính ca sai giúp tránh phụ thuộc vào chi tiết bộ sinh hoặc thứ tự gọi hàm ngẫu nhiên.

Không nhầm sinh đầu vào ngẫu nhiên với ước lượng xác suất bằng mô phỏng: cách thứ nhất chọn ca kiểm thử; cách thứ hai tự tạo thêm sai số lấy mẫu trong đáp án tham chiếu.

## 10. Mô phỏng không thay thế liệt kê chính xác

Nếu chạy M lần mô phỏng độc lập rồi lấy tỷ lệ thành công, bạn nhận được một ước lượng xác suất, không phải đáp án chính xác.

Với biến chỉ báo nhận giá trị 0 hoặc 1, phương sai của trung bình mẫu là p(1 - p)/M, không vượt 1/(4M). Do đó, độ lệch chuẩn giảm theo bậc 1/√M, không phải 1/M.

Hệ quả thực hành:

- Muốn giảm độ nhiễu đi khoảng 10 lần thường cần khoảng 100 lần số mẫu.
- Biến cố hiếm có thể không xuất hiện lần nào dù xác suất thật khác 0.
- Hai kết quả mô phỏng gần nhau không chứng minh công thức đúng.
- Một khoảng tin cậy thống kê, nếu sử dụng, không phải chặn sai số tuyệt đối chắc chắn cho mọi lần chạy.

Mô phỏng hữu ích để kiểm tra thô quy mô hoặc xu hướng. Khi có thể liệt kê hết miền nhỏ và cộng trọng số chính xác, nên dùng kết quả chính xác làm oracle.

## 11. Khi phát hiện ca sai, sửa theo thứ tự nào?

### Bước 1: Giữ nguyên đầu vào gây lỗi

Đừng đổi seed hoặc tăng dung sai ngay. Lưu lại ca sai đầu tiên và cả phân số tham chiếu nếu có.

### Bước 2: Thu nhỏ phản ví dụ

Thử giảm n, giảm kích thước tham số hoặc đơn giản hóa dữ liệu mà lỗi vẫn còn. Một ca sai với n = 2 dễ phân tích hơn một ca với hàng nghìn trạng thái.

### Bước 3: Xác minh oracle bằng tay

Với ca đủ nhỏ, liệt kê đối tượng, xác suất từng đối tượng và điều kiện hợp lệ. Oracle cũng là chương trình, không phải chân lý tự động.

Trong ví dụ n = 2, p = 1/3, bảng bốn chuỗi cho biết ngay đáp án phải là 8/9.

### Bước 4: Phân loại mức lệch

- Lệch số đếm nguyên: ưu tiên kiểm tra mô hình, đếm trùng và điều kiện biên.
- Lệch lớn ở xác suất: kiểm tra trọng số, chuẩn hóa và truy hồi.
- Lệch rất nhỏ nhưng tăng theo kích thước: xem lại cách cộng, trừ, tràn hoặc hụt số.
- `NaN` hoặc vô cực: tìm phép toán không hợp lệ trước khi chỉnh dung sai.

### Bước 5: Sửa nguyên nhân và giữ ca sai làm kiểm thử hồi quy

Mỗi lỗi đã sửa nên để lại ít nhất một ca kiểm thử. Sau khi sửa, chạy lại cả miền nhỏ, không chỉ chạy ca vừa làm bạn chú ý.

Nếu hệ thống chấm trả:

- **Wrong Answer**: kiểm tra mô hình, biên, sai số và định dạng xuất.
- **Time Limit Exceeded**: kiểm tra độ phức tạp và trường hợp xấu, không chỉ dữ liệu ngẫu nhiên.
- **Memory Limit Exceeded**: kiểm tra kích thước bảng DP, cấu trúc lưu và dữ liệu phụ.
- **Runtime Error**: kiểm tra chỉ số, chia cho 0 và hành vi không hợp lệ.

Tên phản hồi giúp định hướng, nhưng không cung cấp đầy đủ nguyên nhân. Không suy luận chắc chắn rằng Wrong Answer đồng nghĩa với “thiếu chữ số sau dấu phẩy”.

## 12. Bài tập tự luyện

### Bài 1: Bắt lỗi chuẩn hóa sai

Một chương trình liệt kê các chuỗi hợp lệ rồi lấy:

~~~text
số chuỗi hợp lệ / 2^n
~~~

cho mọi giá trị p.

1. Tìm ca nhỏ nhất theo n làm lộ lỗi với p = 1/3.
2. Tính đáp án đúng bằng trọng số nguyên.
3. Giải thích tại sao p = 1/2 che được lỗi này.

### Bài 2: Đếm số lần ngửa

Với n ≤ 15 và đồng xu cân bằng, hãy liệt kê mọi chuỗi để tính xác suất có đúng k lần ngửa.

- So sánh với công thức tổ hợp C(n, k)/2^n.
- Kiểm tra k < 0, k = 0, k = n và k > n.
- Kiểm tra tổng số chuỗi theo k bằng 2^n trước khi đổi sang số thực.
- Xác định kiểu số đủ cho từng bước trung gian.

### Bài 3: Tách lỗi số học và lỗi mô hình

Tạo hai phiên bản cố ý sai của lời giải:

- Một phiên bản dùng sai giá trị q[1].
- Một phiên bản ép kiểu sau khi chia hai số nguyên.

Dùng bộ kiểm thử để tìm ca sai, thu nhỏ ca sai và giải thích nguyên nhân. Không chữa hai lỗi này bằng cách tăng `eps`.

### Gợi ý tự đối chiếu

- Bài 1: n = 0, 1 chưa phân biệt được vì mọi chuỗi đều hợp lệ; n = 2 cho đáp án đúng 8/9, còn cách đếm không trọng số cho 3/4.
- Bài 2: mỗi chuỗi đóng góp đúng một nhóm k; vì thế tổng số đếm phải khớp 2^n chính xác.
- Bài 3: q[1] đúng bằng 1; chia nguyên có thể biến một xác suất nằm giữa 0 và 1 thành 0 trước khi ép kiểu.

## 13. Checklist trước khi nộp bài

- [ ] Tôi đã xác định đúng đối tượng đếm, không gian mẫu và các trọng số.
- [ ] Tôi biết vì sao các kết quả được coi là đồng xác suất, hoặc đã cộng đúng xác suất riêng.
- [ ] Tôi đã xử lý trường hợp rỗng, chắc chắn, bất khả thi và tham số ở biên.
- [ ] Tôi đã kiểm tra tràn số ở giá trị trung gian và thứ tự ép kiểu.
- [ ] Tôi đọc đúng tiêu chuẩn sai số của đề, đặc biệt vùng gần 0.
- [ ] Oracle dùng cách tính độc lập và đã được kiểm tra bằng tay trên vài ca.
- [ ] Tôi đã đối chiếu toàn bộ một miền nhỏ, không chỉ vài ví dụ mẫu.
- [ ] Tôi lưu ca sai, không che lỗi bằng cách nới dung sai.
- [ ] Tôi kiểm tra thời gian, bộ nhớ và ổn định số riêng trên miền lớn.
- [ ] Tôi không in nhật ký kiểm thử trong chương trình nộp.

Điểm cốt lõi: giữ phần đếm chính xác càng lâu càng tốt, chỉ dùng xấp xỉ khi hiểu nguồn sai số, và để một bộ giải nhỏ, đơn giản, độc lập liên tục chất vấn lời giải nhanh.

