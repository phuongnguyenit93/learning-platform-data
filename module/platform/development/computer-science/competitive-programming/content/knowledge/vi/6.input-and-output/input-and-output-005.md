# In kết quả đúng định dạng, thứ tự và yêu cầu độ chính xác

Đầu ra là phần kết quả mà hệ thống chấm thật sự nhận được từ chương trình. Một giá trị tính đúng vẫn có thể không được chấp nhận nếu in thiếu trường, nhầm thứ tự, thêm lời nhắc hoặc làm tròn khác yêu cầu. Ngược lại, một dòng trông giống ví dụ mẫu không bảo đảm giá trị bên trong chính xác.

Cần đọc phần đầu ra như một hợp đồng gồm ba lớp: **thông tin phải xuất, cách sắp xếp và biểu diễn thông tin, tiêu chí chấp nhận giá trị số**. Cách so sánh có thể khác nhau giữa các bài hoặc hệ thống, nên không tự giả định mọi khoảng trắng đều được bỏ qua hoặc mọi đáp án đều phải trùng từng ký tự với mẫu.

Bài học dùng C++17 để hướng dẫn in kết quả nguyên, kết quả có thứ tự và số thực. Một ví dụ tính tiền bằng số nguyên sẽ cho thấy định dạng thập phân không đồng nghĩa với việc bắt buộc dùng số thực.

## 1. Viết lại hợp đồng đầu ra trước khi cài đặt

Với mỗi bài, xác định:

| Mục cần chốt | Câu hỏi |
|---|---|
| Đối tượng | In giá trị, chỉ số, phương án, số lượng hay một câu trả lời tồn tại? |
| Số trường | Mỗi bộ có bao nhiêu dòng, mỗi dòng có bao nhiêu giá trị? |
| Thứ tự | Theo truy vấn, theo chỉ số, theo khóa hay theo quy tắc tối ưu? |
| Trường hợp đặc biệt | Không có đáp án, tập rỗng, số lượng bằng 0 được biểu diễn ra sao? |
| Ký tự cố định | Có tiền tố, dấu hai chấm, chữ hoa hoặc dấu phân cách bắt buộc không? |
| Độ chính xác | In số nguyên chính xác, số chữ số thập phân hay theo sai số được chấp nhận? |

Ví dụ, các yêu cầu sau khác nhau:

```text
In độ dài đường đi ngắn nhất.
In một đường đi ngắn nhất.
In số đỉnh rồi in các đỉnh của một đường đi ngắn nhất.
```

Không chỉ in độ dài nếu đề yêu cầu dựng đường. Không in cả đường nếu đề chỉ yêu cầu một số và bộ so sánh không chấp nhận dữ liệu thừa.

Nếu đầu ra có tiền tố như `Case #1:`, phải biết số thứ tự bắt đầu từ đâu, có dấu # hay không và vị trí dấu cách. Không lấy một mẫu tiền tố quen thuộc áp dụng cho mọi bài nhiều bộ.

## 2. Các cách chấm khác nhau dẫn tới yêu cầu khác nhau

### 2.1. So sánh biểu diễn và so sánh giá trị

Một bộ chấm có thể so sánh ký tự, tách token, kiểm tra số theo sai số hoặc xác minh một phương án bằng chương trình riêng. Đọc tiêu chí được nêu cho bài, không đoán từ giao diện hệ thống.

| Kiểu yêu cầu thường gặp | Cách người học nên hiểu |
|---|---|
| Văn bản hoặc định dạng chính xác | Ký tự cố định và cách biểu diễn có thể là một phần của đáp án |
| Các token số nguyên | Phải in đúng giá trị và đủ token; vẫn nên theo bố cục được yêu cầu |
| Số thực có sai số | Giá trị được đánh giá theo tiêu chí sai số đã cho |
| Một phương án bất kỳ | Phải đáp ứng điều kiện và mục tiêu; có thể khác phương án mẫu |
| Phương án theo quy tắc hòa | Ngoài hợp lệ, còn phải đúng thứ tự ưu tiên đã nêu |

Dù một bộ chấm bỏ qua một số khoảng trắng, xuất gọn và đúng bố cục đề vẫn là cách ít gây nhầm lẫn nhất. Không cần thử xem có thể thêm bao nhiêu dòng thừa trước khi bị từ chối.

### 2.2. Chữ hoa, dấu và giá trị đánh dấu

Nếu đề yêu cầu `YES` hoặc `NO`, hãy in đúng các chuỗi đó. Không giả định `Yes`, `yes`, `true` và `1` đều được chấp nhận.

Nếu không có đáp án phải in `-1`, không thay bằng `0` hoặc một dòng trống. Một giá trị 0 thật có thể mang ý nghĩa khác với không có lời giải.

Nếu đề in một số lượng rồi theo sau là danh sách, số lượng phải khớp số phần tử đã in. Chương trình tính đúng tập phần tử nhưng in một số lượng cũ vẫn tạo đầu ra không nhất quán.

### 2.3. Đáp án khác mẫu có thể vẫn đúng

Với bài cho phép một đường đi hoặc một tập vị trí bất kỳ, so sánh nguyên văn hai đầu ra có thể báo khác dù cả hai hợp lệ.

Khi tự kiểm tra phương án:

1. Đọc lại đầu ra theo đúng cấu trúc yêu cầu.
2. Xác nhận các đối tượng đều thuộc đầu vào và các chỉ số đúng miền.
3. Kiểm tra mọi điều kiện hợp lệ.
4. Kiểm tra giá trị mục tiêu nếu bài tối ưu.
5. Kiểm tra quy tắc hòa nếu có.

Không dùng kết quả khác ví dụ mẫu làm bằng chứng duy nhất cho lỗi. Cũng không dùng quyền chọn tùy ý để bỏ qua quy tắc hòa mà đề thật sự yêu cầu.

## 3. Thứ tự phải được bảo toàn trong cả quá trình xử lý

### 3.1. Thứ tự truy vấn khác thứ tự xử lý

Một thuật toán có thể sắp xếp truy vấn để xử lý thuận tiện. Nếu đầu ra phải theo thứ tự đầu vào, cần giữ chỉ số gốc và lưu kết quả vào đúng vị trí.

```cpp
struct Query {
    int originalIndex;
    long long threshold;
};

std::vector<long long> answers(q);
// Sau khi tính một truy vấn:
answers[query.originalIndex] = result;

// In theo thứ tự ban đầu:
for (long long answer : answers) {
    std::cout << answer << '\n';
}
```

Ở đây query, result và q thuộc phần thuật toán của bài cụ thể. Đoạn này chỉ minh họa cách tách thứ tự xử lý khỏi thứ tự xuất.

Nếu in ngay trong lúc duyệt truy vấn đã sắp xếp, các giá trị riêng có thể đúng nhưng gắn vào câu hỏi sai.

### 3.2. Quy tắc hòa cần đi vào comparator

Giả sử cần in thí sinh theo điểm giảm dần, nếu bằng điểm thì mã tăng dần:

```cpp
sort(records.begin(), records.end(),
     [](const Record& a, const Record& b) {
         if (a.score != b.score) {
             return a.score > b.score;
         }
         return a.code < b.code;
     });
```

Comparator phải dùng quan hệ phù hợp cho `sort`; không dùng `>=` chỉ để diễn đạt “điểm giảm dần”. Khi so sánh một đối tượng với chính nó, kết quả phải false.

`stable_sort` chỉ giữ thứ tự cũ giữa những đối tượng tương đương theo comparator. Nó không tự tạo thứ tự mã tăng dần nếu mã ban đầu chưa có thứ tự đó. Chỉ dùng tính ổn định khi quy tắc hòa thật sự là giữ thứ tự trước đó.

### 3.3. Container không tự có thứ tự mà bài muốn

Một bảng băm không cung cấp thứ tự khóa tăng dần. Nếu cần thứ tự đó, phải sắp xếp khóa hoặc chọn cách lưu phù hợp. Một `priority_queue` cũng không giữ thứ tự thêm cho các mục cùng mức ưu tiên nếu chưa thiết kế tiêu chí phụ.

Nếu cần in đường đi từ nguồn đến đích mà lưu cha theo chiều ngược, phải đảo dãy sau khi truy vết. Một danh sách chứa đúng các đỉnh nhưng đi từ đích về nguồn không đáp ứng yêu cầu chiều đi.

Thứ tự là thuộc tính của phương án, không phải một chi tiết trang trí ở bước cout cuối cùng.

## 4. Khoảng trắng, xuống dòng và nội dung thừa

### 4.1. Xuất danh sách bằng quy tắc rõ

Một cách tránh dấu cách ở cuối danh sách:

```cpp
for (size_t i = 0; i < values.size(); ++i) {
    if (i > 0) {
        std::cout << ' ';
    }
    std::cout << values[i];
}
std::cout << '\n';
```

Khi danh sách rỗng, đoạn này in một dòng trống. Điều đó chỉ đúng nếu hợp đồng yêu cầu dòng ấy; một bài khác có thể yêu cầu chỉ in số lượng 0 và không in dòng danh sách.

Với ma trận, giữ đúng thứ tự hàng và cột. Đừng in toàn bộ thành một dòng nếu bố cục dòng có ý nghĩa trong định dạng được nêu.

### 4.2. Không in lời nhắc nhập hoặc thông báo thành công

Những dòng như:

```text
Nhap n:
Ket qua la:
Done
```

không thuộc đầu ra nếu đề không yêu cầu. Chúng hữu ích trong một chương trình tương tác do bạn thiết kế, nhưng có thể làm hỏng hợp đồng của bài chấm theo lô.

Các nhãn `Input` và `Output` trong tài liệu minh họa cũng không phải chuỗi cần in. Chỉ in nội dung phần Output theo quy định.

### 4.3. Xuất gỡ lỗi cũng tốn tài nguyên

Tạm in trạng thái giúp điều tra lỗi, nhưng in toàn bộ bảng ở mỗi bước có thể làm thời gian tăng mạnh. Trước khi nộp, tắt nội dung gỡ lỗi không thuộc kết quả.

Không dựa vào việc dùng `cerr` để khẳng định mọi hệ thống đều bỏ qua log hoặc log không có chi phí. Hãy giữ mã nộp đúng yêu cầu và dùng cấu hình gỡ lỗi cục bộ có chủ đích.

### 4.4. Xuống dòng không đồng nghĩa với xả bộ đệm

Với đầu ra theo lô, `\n` thường đủ để kết thúc dòng. `std::endl` còn yêu cầu xả luồng, có thể làm tăng chi phí nếu dùng cho rất nhiều dòng.

Bài tương tác có thể cần xả đầu ra để bên chấm nhận câu hỏi trước khi trả lời. Đó là một hợp đồng khác; không tự bỏ xả luồng trong bài tương tác chỉ vì tối ưu cho bài theo lô.

## 5. Độ chính xác số thực là một yêu cầu về giá trị

### 5.1. Sai số tuyệt đối và tương đối

Gọi x là giá trị tham chiếu, y là giá trị chương trình xuất.

Sai số tuyệt đối:

```text
|y - x|.
```

Khi x khác 0, sai số tương đối thường có dạng:

```text
|y - x| / |x|.
```

Một số bài chấp nhận nếu sai số tuyệt đối hoặc tương đối không vượt ε. Có thể có công thức kết hợp dùng `max(1,|x|)` hoặc một quy tắc khác. Phải dùng đúng tiêu chí đề hoặc bộ chấm công bố; không xem mọi công thức là đồng nghĩa trong mọi trường hợp.

Ví dụ minh họa:

- Nếu x = 0,000001 và y = 0, sai số tuyệt đối là `10⁻⁶`, còn sai số tương đối là 1.
- Nếu x = `10⁹` và y = `10⁹ + 1`, sai số tuyệt đối là 1, còn sai số tương đối là `10⁻⁹`.

Một con số có thể nhỏ theo tiêu chí này nhưng lớn theo tiêu chí kia. Gần 0, sai số tương đối thuần túy không được xác định khi giá trị tham chiếu bằng 0, nên bộ chấm phải có cách xử lý được quy định.

### 5.2. In nhiều chữ số không sửa được giá trị đã sai

Nếu thuật toán dùng chia số nguyên ngoài ý muốn, bị hủy chữ số có nghĩa hoặc tích lũy sai số lớn, tăng số chữ số xuất không tự khôi phục giá trị đúng.

Ví dụ:

```cpp
int total = 1;
int count = 2;
double average = total / count;  // Phép chia nguyên cho kết quả 0.
```

Muốn tính trung bình thực:

```cpp
double average = static_cast<double>(total) / count;
```

Sau đó mới chọn định dạng xuất. Kiểu của biểu thức cần đúng trước khi quan tâm số chữ số sau dấu chấm.

### 5.3. Định dạng gây một lớp làm tròn bổ sung

Giả sử một giá trị chính xác được làm tròn về d chữ số sau dấu chấm theo cách gần nhất. Riêng bước làm tròn thập phân tạo sai số không quá khoảng:

```text
0,5 × 10^(-d).
```

Đây không phải cận tổng sai số của cả chương trình. Kết quả nội bộ đã có thể khác giá trị toán học trước khi được in. Cần chừa độ chính xác cho cả tính toán và biểu diễn cuối.

Không dùng cùng một số chữ số cho mọi bài chỉ vì một lần trước từng được chấp nhận. Đọc miền giá trị và tiêu chí sai số, rồi chọn định dạng đủ tốt cho bài hiện tại.

## 6. fixed, setprecision và trạng thái của luồng

### 6.1. Hai ý nghĩa khác nhau của setprecision

```cpp
#include <iomanip>

std::cout << std::fixed << std::setprecision(6) << value << '\n';
```

Với fixed, số 6 là số chữ số sau dấu chấm. Một giá trị 2 được biểu diễn như `2.000000`.

Khi dùng định dạng mặc định, setprecision điều khiển độ chính xác theo số chữ số có nghĩa, không phải luôn số chữ số sau dấu chấm. Luồng có thể dùng dạng khoa học tùy giá trị và chế độ.

Ví dụ, `setprecision(6)` đứng một mình không tương đương với fixed cùng precision 6. Nếu đề yêu cầu đúng d chữ số sau dấu chấm, cần chế độ tương ứng hoặc tự biểu diễn chính xác từ số nguyên khi phù hợp.

### 6.2. Các thiết lập có thể còn hiệu lực cho lần in sau

`fixed`, `setprecision`, ký tự điền và một số cờ định dạng là trạng thái của luồng. Nếu một hàm thay đổi chúng, các lần in tiếp theo có thể bị ảnh hưởng.

`setw` thường chỉ áp dụng cho trường kế tiếp, còn `setfill` còn được giữ. Điều này quan trọng khi dùng số 0 để điền các chữ số tiền nhỏ hoặc mã có độ rộng cố định.

Trong một chương trình ngắn, có thể đặt cấu hình số thực một lần trước khi in các kết quả cùng kiểu. Nếu chương trình có nhiều loại đầu ra, cần kiểm soát nơi đổi và khôi phục trạng thái hoặc tạo chuỗi kết quả riêng.

### 6.3. Khi cần giữ nhiều chữ số của giá trị nội bộ

Để xuất một số double với đủ chữ số phục vụ việc đọc lại cùng giá trị nhị phân, có thể dùng `numeric_limits<double>::max_digits10` trong định dạng phù hợp. Giá trị này phục vụ mục tiêu bảo toàn giá trị đã lưu, không bảo đảm nó bằng đáp án toán học cần tính.

`long double` có thể cung cấp độ chính xác cao hơn trên một số môi trường, nhưng không nên mặc định mức tăng giống nhau ở mọi nền tảng. Kiểm tra yêu cầu và môi trường nếu lời giải dựa vào độ rộng ấy.

Đổi kiểu hoặc in thêm chữ số không thay thế một công thức ổn định và phân tích sai số khi bài nhạy với số thực.

### 6.4. Số âm rất nhỏ và biểu diễn âm không

Một giá trị âm rất gần 0 có thể được in như `-0.000000`. Với bài so sánh số theo sai số, nó có thể không gây khác biệt về giá trị. Với định dạng văn bản hoặc quy tắc trình bày cụ thể, có thể cần chuẩn hóa.

Không đặt mọi giá trị có độ lớn nhỏ hơn một ngưỡng tùy ý về 0. Nếu ngưỡng đó lớn hơn sai số cho phép hoặc xóa một giá trị nhỏ có ý nghĩa, bạn làm sai bài toán. Chỉ chuẩn hóa khi đã chứng minh nó phù hợp với yêu cầu làm tròn hoặc tiêu chí chấp nhận.

## 7. Khi nào nên dùng số nguyên cho đầu ra thập phân?

Nếu dữ liệu là số tiền theo đơn vị nhỏ nhất, số lượng phần nghìn hoặc một đại lượng có thang đo nguyên cố định, có thể tính bằng số nguyên rồi tách phần để in. Cách này giúp thực hiện một quy tắc làm tròn được mô tả chính xác mà không phải dựa vào biểu diễn nhị phân của số thập phân.

Tuy nhiên, không nhân mọi đầu vào thực với 100 rồi mặc định trở thành số nguyên chính xác. Phải biết đề thật sự dùng bước 0,01, cách đọc dữ liệu và miền tích sau khi nhân. Nếu dữ liệu được nhập dưới dạng văn bản thập phân, có thể cần phân tích chuỗi theo thang đo thay vì đọc vào số thực rồi nhân và ép kiểu.

Một bài hình học có căn bậc hai hoặc góc nói chung không được biến thành bài số nguyên chỉ bằng chọn số chữ số muốn in. Chọn biểu diễn theo cấu trúc đại lượng, không theo hình thức dòng output.

## 8. Ví dụ đầy đủ: tính tiền và làm tròn một lần ở cuối

### 8.1. Đề bài minh họa

Mỗi bộ có n khoản tiền, được cho bằng số nguyên theo đơn vị nhỏ nhất. Một đơn vị tiền chính bằng 100 đơn vị nhỏ. Có mức giảm p trên 10 000 phần, áp dụng cho tổng của tất cả khoản.

Cần:

1. Cộng các khoản thành tổng A.
2. Tính số đơn vị nhỏ sau giảm là `A × (10000−p) / 10000`.
3. Làm tròn **một lần sau khi cộng và giảm**, đến số nguyên gần nhất. Nếu đúng nửa đơn vị nhỏ, làm tròn lên.
4. In số tiền theo đơn vị chính với đúng hai chữ số phần lẻ.

Giới hạn:

```text
1 ≤ số bộ ≤ 100
1 ≤ n ≤ 200 000
Tổng n qua mọi bộ không vượt 200 000
0 ≤ mỗi khoản ≤ 10⁹ đơn vị nhỏ
0 ≤ p ≤ 10 000
```

Đầu vào có số bộ. Mỗi bộ gồm `n p`, sau đó n khoản tiền. Đầu ra dùng đúng dạng:

```text
Case #k: whole.fraction
```

k bắt đầu từ 1 theo thứ tự đầu vào. Không in ký hiệu tiền tệ, dấu phân cách hàng nghìn hoặc dòng trống giữa các bộ.

Ví dụ:

```text
Input
3
2 2500
100 101
1 5000
1
3 0
123 7 70

Output
Case #1: 1.51
Case #2: 0.01
Case #3: 2.00
```

### 8.2. Kiểm tra phép tính và quy tắc làm tròn

Bộ 1 có A = 201. Sau giảm còn `201 × 7500 / 10000 = 150,75` đơn vị nhỏ. Làm tròn thành 151 đơn vị nhỏ, in `1.51`.

Bộ 2 có đúng 0,5 đơn vị nhỏ sau giảm. Quy tắc nửa làm tròn lên cho 1 đơn vị nhỏ, in `0.01`.

Bộ 3 không giảm, tổng là 200 đơn vị nhỏ, in `2.00`.

Vì mọi giá trị không âm, đặt:

```text
numerator = A × (10000−p)
rounded = floor((numerator + 5000) / 10000).
```

Công thức cộng nửa mẫu số rồi chia nguyên thể hiện đúng quy tắc làm tròn của đề cho các giá trị không âm. Không áp dụng nguyên công thức ấy cho tiền âm nếu một phiên bản khác cho phép hoàn tiền và quy định làm tròn theo hướng khác.

### 8.3. Chứng minh kiểu số đủ rộng

A không vượt `200000 × 10⁹ = 2 × 10¹⁴`. Tử số không vượt `2 × 10¹⁸`. Cộng 5000 vẫn nhỏ hơn giới hạn số nguyên có dấu 64 bit trên môi trường thi thông dụng.

Dùng `long long` cho khoản tiền, tổng và tử số. n, p và số thứ tự bộ có thể dùng int trong môi trường int 32 bit.

Không khai báo các toán hạng của phép nhân đều bằng int rồi chỉ gán vào biến long long sau đó. Kiểu rộng phải có mặt trước phép nhân cần miền lớn.

### 8.4. Biểu diễn hai chữ số phần lẻ

Nếu rounded là tổng tiền theo đơn vị nhỏ:

```text
whole = rounded / 100
fraction = rounded % 100.
```

fraction nằm từ 0 đến 99. Khi nó nhỏ hơn 10, cần in thêm một số 0 ở trước. `2.5` không đúng định dạng hai chữ số nếu giá trị cần in là `2.05` hoặc nếu đề yêu cầu `2.50`.

Không cần dùng double để chia rounded cho 100. Có thể in trực tiếp hai phần nguyên theo cấu trúc đó.

### 8.5. Cài đặt C++17 hoàn chỉnh

```cpp
#include <iostream>
using namespace std;

void printMoney(long long smallUnits) {
    long long whole = smallUnits / 100;
    int fraction = static_cast<int>(smallUnits % 100);

    cout << whole << '.';
    if (fraction < 10) {
        cout << '0';
    }
    cout << fraction;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int testCases;
    cin >> testCases;

    for (int caseIndex = 1; caseIndex <= testCases; ++caseIndex) {
        int n, discount;
        cin >> n >> discount;

        long long total = 0;
        for (int i = 0; i < n; ++i) {
            long long amount;
            cin >> amount;
            total += amount;
        }

        long long numerator = total * (10000LL - discount);
        long long rounded = (numerator + 5000) / 10000;

        cout << "Case #" << caseIndex << ": ";
        printMoney(rounded);
        cout << '\n';
    }
    return 0;
}
```

`printMoney` nhận số không âm, đúng với phiên bản này. Nếu truyền số âm từ một bài khác, phép chia và lấy dư cần được xử lý lại để tạo phần dấu và phần lẻ đúng.

Chương trình chỉ làm tròn ở cuối mỗi bộ và xử lý các bộ theo thứ tự. Thời gian tuyến tính theo tổng n, bộ nhớ phụ `O(1)` vì mỗi khoản được cộng ngay khi đọc.

### 8.6. Làm tròn từng phần có thể đổi đáp án

Với hai khoản mỗi khoản 1 đơn vị nhỏ và mức giảm 50%:

- Nếu giảm rồi làm tròn từng khoản: mỗi khoản 0,5 làm tròn thành 1, tổng thành 2.
- Nếu cộng trước theo đề: tổng 2, giảm còn 1 và làm tròn vẫn là 1.

Hai cách khác nhau không phải do sai số dấu phẩy động. Chúng áp dụng quy tắc làm tròn ở những thời điểm khác nhau. Định dạng cuối cùng giống nhau không che được sai lệch ngữ nghĩa này.

## 9. Kiểm thử đầu ra theo từng lớp

### 9.1. Kiểm tra cấu trúc trước giá trị

Với ví dụ tính tiền, xác nhận:

- Có đúng một dòng cho mỗi bộ.
- Tiền tố, dấu #, dấu hai chấm và số thứ tự đúng.
- Có đúng hai chữ số sau dấu chấm.
- Không có dấu phân cách hàng nghìn hoặc nhãn thừa.
- Các dòng vẫn theo thứ tự đầu vào.

Sau đó kiểm tra số tiền được biểu diễn có đúng công thức và quy tắc làm tròn không. Một ảnh chụp đầu ra trông hợp lý không thay thế việc tính đối chứng.

### 9.2. Tạo ca sát điểm làm tròn

Các tình huống độc lập nên có:

| Dữ liệu hoặc kết quả trung gian | Điều được kiểm tra |
|---|---|
| Tổng bằng 0 | In `0.00` |
| Không giảm, khoản bằng 5 đơn vị nhỏ | In `0.05` |
| Không giảm, khoản bằng 50 đơn vị nhỏ | In `0.50` |
| Giảm 100% | Kết quả bằng `0.00` |
| Một khoản 1, giảm 50% | Đúng nửa đơn vị làm tròn lên |
| Hai khoản 1, giảm 50% | Không làm tròn từng khoản |
| Phần tiền chính có nhiều chữ số | Không giới hạn độ rộng toàn kết quả |
| Tổng và tử số gần cận lớn | Không tràn số trước khi in |

Với số thực có sai số, tạo thêm giá trị gần 0, rất lớn trong miền, gần điểm mà công thức đổi nhánh và gần trường hợp triệt tiêu nếu phép tính có dạng đó. Ca phải nằm trong ràng buộc của bài.

### 9.3. Kiểm tra đầu ra có phương án

Nếu chương trình xuất một danh sách hoặc một đường đi, viết một bộ kiểm tra nhỏ theo định nghĩa có thể hữu ích hơn so sánh nguyên văn. Bộ kiểm tra cũng cần đáng tin: xác nhận số lượng, miền chỉ số, điều kiện hợp lệ và giá trị mục tiêu.

Với trường hợp tối ưu mà chưa biết giá trị đúng cho dữ liệu lớn, dùng lời giải đối chứng nhỏ hoặc các ca có đáp án xác định bằng lập luận. Không chấp nhận một phương án chỉ vì các phần tử của nó đều tồn tại trong đầu vào.

## 10. Đọc phản hồi chấm và thu hẹp lỗi

Khi bị Wrong Answer hoặc một thông báo liên quan định dạng, kiểm tra theo thứ tự:

1. Chương trình đang in đúng đối tượng mà đề hỏi chưa?
2. Số lượng dòng và trường có đúng không?
3. Kết quả có bị hoán đổi thứ tự do tiền xử lý không?
4. Chuỗi cố định và giá trị đánh dấu có đúng không?
5. Có log hoặc lời nhắc còn sót không?
6. Với số thực, biểu thức có bị chia nguyên, tràn hoặc thiếu chính xác trước khi in không?
7. Số chữ số xuất có làm mất độ chính xác cần thiết không?
8. Quy tắc làm tròn và thời điểm làm tròn có đúng không?

Không tự giả định một thông báo “Presentation Error” sẽ xuất hiện riêng cho mọi lỗi bố cục. Cách phân loại verdict phụ thuộc hệ thống. Một sai lệch ở đầu ra có thể được báo chung là Wrong Answer.

Nếu số thực sai, in tạm nhiều chữ số hơn cục bộ có thể giúp nhìn giá trị nội bộ. Nhưng nếu công thức gốc sai, đổi precision rồi nộp lại nhiều lần không giải quyết nguyên nhân.

Nếu tất cả giá trị đúng nhưng thứ tự khác, đối chiếu xem đề cho phép thứ tự tùy ý hay không. Chỉ sửa theo mẫu khi mẫu thể hiện quy tắc thật, không ép mọi phương án hợp lệ thành đúng một phương án mẫu.

## 11. Bài tập tự đối chiếu

1. Một đề cho phép in bất kỳ tập vị trí tối ưu nào. Hai chương trình in hai tập khác nhau. Cần kiểm tra gì trước khi kết luận một chương trình sai?
2. Vì sao `setprecision(6)` không kèm fixed không luôn cho sáu chữ số sau dấu chấm?
3. Tăng precision có sửa được phép chia `int / int` đã cho kết quả 0 trước khi gán sang double không?
4. Nếu đã sắp xếp truy vấn để xử lý, cần giữ thông tin gì để in theo thứ tự đầu vào?
5. Một bài yêu cầu thứ tự điểm giảm, hòa theo mã tăng. stable_sort chỉ theo điểm có tự bảo đảm thứ tự mã không?
6. Với ví dụ tính tiền, hai khoản 1 đơn vị nhỏ, giảm 50%, đầu ra theo đơn vị chính là gì?
7. Tại sao sai số tuyệt đối 1 có thể nhỏ theo tiêu chí tương đối ở giá trị tham chiếu rất lớn nhưng lại không phù hợp gần 0?
8. Hàm in tiền của ví dụ có được áp dụng nguyên cho số âm bất kỳ không?

### Gợi ý đối chiếu

1. Định dạng, tính hợp lệ, giá trị tối ưu và quy tắc hòa nếu có. Khác chuỗi đầu ra chưa đủ khi đề cho nhiều phương án.
2. Ở chế độ mặc định, precision gắn với chữ số có nghĩa và cách chọn dạng biểu diễn, không chỉ phần sau dấu chấm.
3. Không. Cần sửa kiểu của phép chia trước, sau đó mới chọn định dạng.
4. Chỉ số gốc của truy vấn và nơi lưu kết quả theo chỉ số đó.
5. Không, trừ khi thứ tự trước khi sắp xếp đã có điều kiện cần thiết. Cách trực tiếp là đưa tiêu chí mã vào comparator.
6. Tổng là 2, giảm còn 1 đơn vị nhỏ, in `0.01`. Không phải `0.02` do làm tròn riêng từng khoản.
7. Sai số tương đối chia theo độ lớn giá trị tham chiếu; cùng độ lệch tuyệt đối có ý nghĩa khác ở các thang đo. Tại 0 cần quy tắc xử lý phù hợp của bộ chấm.
8. Không. Nó dựa trên số không âm; tiền âm cần thiết kế dấu, phần nguyên, phần lẻ và quy tắc làm tròn riêng.

Hãy chốt hợp đồng đầu ra cùng lúc với mô hình bài toán, rồi giữ nó xuyên suốt thuật toán và cài đặt. Khi giá trị, thứ tự và cách biểu diễn đều được kiểm tra có căn cứ, đầu ra mới là kết quả hoàn chỉnh để hệ thống chấm đánh giá.