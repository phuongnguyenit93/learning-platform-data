# Xử lý số thực và sai số theo điều kiện chấm

Khi đáp án là độ dài, xác suất hoặc một đại lượng có phần thập phân, hệ thống chấm thường không yêu cầu chuỗi ký tự của bạn trùng hoàn toàn đáp án chuẩn. Thay vào đó, đề quy định một điều kiện sai số. Lời giải phải tính ra một giá trị đủ gần theo đúng điều kiện ấy, rồi in đủ chữ số để không làm mất độ chính xác đã có.

Có hai nguồn sai số khác nhau: sai số trong quá trình tính và sai số khi chuyển kết quả thành văn bản. In nhiều chữ số chỉ giúp hạn chế nguồn thứ hai. Nó không khôi phục thông tin đã mất do dùng kiểu không phù hợp, phép trừ hai số gần nhau hoặc một công thức không ổn định.

Bài học này giúp bạn đọc tiêu chí chấm số thực, chọn biểu diễn, kiểm soát phép tính và thiết kế các ca kiểm thử gần biên sai số. Các ví dụ chính dùng C++17, cùng một số đối chiếu Python.

## 1. Đọc nguyên văn tiêu chí chấm trước khi chọn epsilon

Gọi `x` là đáp án đúng và `y` là giá trị bạn in. Hai loại sai số thường gặp là:

```text
Sai số tuyệt đối: |y − x|
Sai số tương đối: |y − x| / |x|, khi x khác 0
```

### 1.1. Sai số tuyệt đối

Nếu đề yêu cầu sai số tuyệt đối không quá `epsilon`, điều kiện là:

```text
|y − x| ≤ epsilon
```

Với `epsilon = 0.000001`, một kết quả lệch `0.0000005` đạt điều kiện, dù đáp án đúng nhỏ hay lớn. Khoảng chấp nhận có độ rộng cố định theo đơn vị của kết quả.

Ví dụ, nếu đáp án là `1000000000`, việc in `1000000000.01` lệch chỉ một phần rất nhỏ theo tỉ lệ, nhưng vẫn sai nếu giới hạn tuyệt đối là `10^-6`.

### 1.2. Sai số tương đối

Nếu đề yêu cầu sai số tương đối không quá `epsilon` với `x ≠ 0`, có thể viết:

```text
|y − x| ≤ epsilon × |x|
```

Với `x = 1000000` và `epsilon = 10^-6`, độ lệch cho phép là `1`. Với `x = 0.001` và cùng epsilon, độ lệch cho phép chỉ là `10^-9`.

Sai số tương đối phù hợp để đo chênh lệch theo quy mô giá trị, nhưng không được định nghĩa bằng phép chia trên khi đáp án bằng `0`. Cần đọc cách đề xử lý trường hợp này.

### 1.3. Kết hợp tuyệt đối và tương đối

Một dạng điều kiện thường dùng là:

```text
|y − x| ≤ max(eps_abs, eps_rel × |x|)
```

Nó cho phép đạt một trong hai mức bảo vệ: mức tuyệt đối cho đáp án gần `0`, mức tương đối khi đáp án lớn. Khi hai ngưỡng đều bằng `epsilon`, công thức tương đương:

```text
|y − x| ≤ epsilon × max(1, |x|)
```

Nhưng đây chỉ là một dạng kết hợp. Một hệ thống có thể dùng tổng hai ngưỡng, cách chuẩn hóa khác, dấu bất đẳng thức khác hoặc quy tắc riêng cho nhiều giá trị đầu ra. Các công thức đó không được coi là hoàn toàn thay thế cho nhau.

Điều kiện chấm của bài cụ thể là nguồn quyết định. Không tự viết một bộ so sánh theo thói quen rồi dùng nó để khẳng định kết quả chắc chắn được chấp nhận.

## 2. So sánh tiêu chí bằng những con số cụ thể

Giả sử dùng điều kiện kết hợp:

```text
|y − x| ≤ max(10^-6, 10^-6 × |x|)
```

| Đáp án `x` | Giá trị in `y` | Sai số tuyệt đối | Ngưỡng được phép | Kết quả theo điều kiện giả định |
| --- | --- | --- | --- | --- |
| `0` | `0.0000008` | `0.0000008` | `0.000001` | Đạt |
| `0.001` | `0.0010005` | `0.0000005` | `0.000001` | Đạt |
| `1000000` | `1000000.5` | `0.5` | `1` | Đạt |
| `1000000` | `1000002` | `2` | `1` | Không đạt |

Nếu chỉ cho sai số tuyệt đối `10^-6`, hàng có độ lệch `0.5` sẽ không đạt. Nếu chỉ xét sai số tương đối `10^-6`, ví dụ gần `0.001` có thể không đạt dù nó đạt điều kiện kết hợp.

Vì vậy, cụm “cho phép sai số `10^-6`” chưa đủ nếu thiếu phần định nghĩa. Khi kiểm thử cục bộ, hãy dùng đúng công thức đã nêu trong đề hoặc tài liệu chấm của kỳ thi.

## 3. Vì sao số thập phân không luôn được lưu chính xác?

Nhiều môi trường dùng biểu diễn số thực nhị phân. Một số thập phân hữu hạn như `0.1` không có biểu diễn nhị phân hữu hạn, nên được lưu bằng một giá trị gần nó.

Ví dụ minh họa trong Python:

```python
print(0.1 + 0.2 == 0.3)
```

Ở các môi trường số thực nhị phân thông dụng, phép so sánh này có thể cho `False`. Đây không phải vì phép cộng toán học sai, mà vì các toán hạng và kết quả được biểu diễn gần đúng.

Tuy nhiên, không nên chuyển thành kết luận “mọi phép so sánh bằng trên số thực đều sai”. Một số giá trị và phép tính có thể biểu diễn chính xác; một trạng thái được gán trực tiếp cũng có ý nghĩa khác với một đại lượng tính qua chuỗi phép toán.

Cần phân biệt:

- **Quan hệ chính xác theo mô hình bài toán:** ví dụ hai số nguyên có bằng nhau không.
- **Quan hệ trên giá trị đã biểu diễn:** toán tử `==` so các giá trị máy đang lưu theo quy tắc của kiểu.
- **Tiêu chí đủ gần:** so theo ngưỡng có ý nghĩa với bài và nguồn sai số.

Không thay tất cả dấu bằng bằng một epsilon tùy ý. Hãy xác định đại lượng nào cần gần đúng và vì sao.

## 4. Chọn kiểu số dựa vào phép tính và giới hạn

### 4.1. Không dùng số thực nếu số nguyên đã giải đúng yêu cầu

Nhiều bài có vẻ cần số thực nhưng phần quan trọng có thể làm chính xác bằng số nguyên:

- So sánh hai khoảng cách không âm bằng bình phương khoảng cách, nếu các bình phương và tổng đủ phạm vi.
- Tính số nhóm bằng chia nguyên làm tròn đúng.
- Cộng các giá trị nguyên bằng kiểu đủ rộng rồi chỉ chia ở bước cuối.
- Xử lý số tiền có đúng một số chữ số thập phân cố định bằng đơn vị nhỏ hơn, nếu đặc tả cho phép cách quy đổi chính xác.

Cách này giảm số lần làm tròn. Nhưng phải tính cận biểu thức trung gian: bình phương hoặc tích chéo có thể tràn dù giá trị đầu vào vừa kiểu.

Không đổi một chuỗi thập phân sang số thực rồi nhân để mong khôi phục chính xác đơn vị nguyên trong mọi trường hợp. Nếu cần biểu diễn thập phân chính xác theo đơn vị cố định, có thể phân tích trực tiếp các chữ số theo định dạng đề.

### 4.2. `float`, `double` và `long double` trong C++

Trong nhiều môi trường thi thông dụng, `double` có độ chính xác cao hơn `float` và thường là điểm khởi đầu phù hợp cho tính toán số thực. `long double` có thể cung cấp thêm độ chính xác hoặc có cùng độ chính xác với `double`, tùy triển khai.

Không mặc định `long double` luôn có một số bit cụ thể trên mọi máy. Có thể kiểm tra thông tin kiểu ở môi trường cục bộ khi cần:

```cpp
#include <iostream>
#include <limits>

std::cout << std::numeric_limits<double>::digits << '\n';
std::cout << std::numeric_limits<long double>::digits << '\n';
```

`digits` cho số chữ số theo cơ số biểu diễn của kiểu, không phải số chữ số thập phân cố định sau dấu chấm. Có các trường thông tin khác như `digits10` hoặc `max_digits10` để phục vụ những mục tiêu biểu diễn tương ứng.

Chọn kiểu rộng hơn có thể giúp, nhưng không khắc phục mọi công thức mất ổn định hoặc một bài toán có độ nhạy quá cao.

### 4.3. Số thực Python không có độ chính xác tùy ý như `int`

Python `int` có độ lớn thay đổi theo giá trị trong giới hạn tài nguyên. Điều đó không làm `float` trở thành kiểu số thực chính xác tùy ý. Chuyển một số nguyên lớn sang số thực có thể mất các chữ số thấp.

Nếu bài yêu cầu tính thập phân chính xác, cần một biểu diễn phù hợp với yêu cầu đó. Dùng một kiểu chính xác cao hơn cũng tạo thêm chi phí và cần thiết lập ngữ cảnh làm tròn đúng; không phải thao tác thay tên kiểu là giải quyết xong.

## 5. Chia đúng kiểu trước khi nghĩ đến sai số

Trong C++:

```cpp
int a = 7;
int b = 3;

double wrong = a / b;
double right = static_cast<double>(a) / b;
```

`wrong` nhận `2.0` vì phép chia nguyên đã cho `2` trước khi gán. Đây là sai do ngữ nghĩa phép chia, không phải một sai số làm tròn rất nhỏ.

Nếu cần độ chính xác theo kiểu `long double`, chuyển toán hạng trước phép chia:

```cpp
long double result = static_cast<long double>(a) / b;
```

Vẫn phải bảo đảm mẫu khác `0` theo bài. Nếu cần tính `a * b / c`, phép nhân có thể diễn ra trong kiểu nguyên trước khi chia. Hãy chủ động chọn kiểu cho phép tính theo đúng cận và mục tiêu, thay vì chỉ chọn kiểu của biến nhận.

Ngược lại, nếu yêu cầu là chia nguyên làm tròn lên hoặc xuống, không nên chuyển sang số thực chỉ để gọi hàm làm tròn. Công thức nguyên phù hợp thường giữ được tính chính xác và tránh mất chữ số ở số lớn.

## 6. In đủ chữ số: định dạng không làm tăng độ chính xác tính toán

### 6.1. Số chữ số sau dấu chấm và chữ số có nghĩa

Trong C++:

```cpp
#include <iomanip>
#include <iostream>

std::cout << std::fixed << std::setprecision(12) << answer << '\n';
```

Khi dùng `fixed`, `setprecision(12)` yêu cầu 12 chữ số sau dấu chấm. Nếu không có `fixed`, ý nghĩa độ chính xác thuộc định dạng số có nghĩa mặc định, không phải cùng một số vị trí thập phân.

Trong Python:

```python
print(f"{answer:.12f}")
```

Định dạng này cũng in 12 chữ số sau dấu chấm.

Nếu đề yêu cầu đúng số chữ số hoặc một định dạng cố định, phải tuân thủ. Nếu dùng bộ chấm số thực cho phép nhiều chữ số, có thể in dư một lượng hợp lý so với ngưỡng cần đạt.

### 6.2. Sai số do làm tròn khi in

Nếu một giá trị đã tính chính xác được làm tròn tới `d` chữ số sau dấu chấm theo cách gần nhất, sai số định dạng có độ lớn không quá khoảng:

```text
0.5 × 10^(-d)
```

Đây là phân tích cho bước làm tròn văn bản, không phải cận cho toàn bộ chương trình. Nếu tính đã lệch `0.01`, in 15 chữ số vẫn in một giá trị lệch như vậy.

Nên để khoảng dự phòng giữa sai số định dạng và ngưỡng chấm, thay vì cố in vừa sát ngưỡng. Tuy nhiên, “luôn in 10 chữ số là đủ” không đúng cho mọi bài. Phải xét sai số tuyệt đối, tương đối, quy mô giá trị và định dạng được nhận.

Với giá trị cực nhỏ và tiêu chí tương đối nghiêm ngặt, định dạng cố định với quá ít chữ số có thể in thành `0`. Khi định dạng cho phép, ký pháp khoa học hoặc đủ chữ số có nghĩa có thể phù hợp hơn. Không tự đổi sang ký pháp khác nếu đề yêu cầu chuỗi theo cấu trúc riêng.

### 6.3. Không in độ chính xác giả

In rất nhiều chữ số có thể chỉ phơi ra biểu diễn gần đúng của kiểu, không mang thêm thông tin đúng. Chọn số chữ số theo điều kiện chấm và chất lượng phép tính, không theo quan niệm càng nhiều luôn càng tốt.

Nếu bài yêu cầu biểu diễn thập phân chính xác như một chuỗi dài, đó có thể là nhiệm vụ tính toán số nguyên hoặc thập phân riêng, không phải chỉ dùng `double` rồi tăng `setprecision`.

## 7. Ví dụ hoàn chỉnh: trung bình cộng với tổng nguyên chính xác

### 7.1. Đề bài minh họa

Cho `n` số nguyên. In trung bình cộng của chúng. Giả sử:

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 10^9
```

Với đáp án đúng `x`, chấp nhận giá trị in `y` nếu:

```text
|y − x| ≤ max(10^-6, 10^-6 × |x|)
```

Đây là tiêu chí của ví dụ, không phải quy tắc mặc định cho mọi bài.

Ví dụ:

```text
Đầu vào:
4
1 2 2 2

Đầu ra có thể là:
1.750000000000
```

### 7.2. Phân tích cách biểu diễn

Tổng có trị tuyệt đối không vượt `2 × 10^14`, nên số nguyên 64 bit có dấu đủ để cộng chính xác mọi phần tử theo ràng buộc này. Chỉ chuyển sang số thực ở phép chia cuối.

So với cộng dồn từng số dưới dạng số thực rồi chia, cách này loại sai số làm tròn khỏi toàn bộ phần cộng. Ta vẫn cần phép chia xấp xỉ và định dạng đầu ra, nhưng không làm tròn không cần thiết ở mỗi lượt.

### 7.3. Cài đặt C++17

```cpp
#include <cstdint>
#include <iomanip>
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::int64_t sum = 0;
    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        std::cin >> value;
        sum += value;
    }

    long double answer = static_cast<long double>(sum) / n;
    std::cout << std::fixed << std::setprecision(12)
              << answer << '\n';
    return 0;
}
```

Chương trình đọc đúng kiểu số cho phần tử và tổng, không giữ cả dãy, rồi chia theo kiểu số thực. Với các môi trường số thực thông dụng hỗ trợ độ chính xác ít nhất như kiểu double nhị phân 64 bit, phép tính cuối có mức chính xác phù hợp với ngưỡng của ví dụ. Việc in 12 chữ số sau dấu chấm để sai số định dạng thấp hơn nhiều ngưỡng tuyệt đối đã chọn.

Thời gian `O(n)` cho phần đọc và cộng, bộ nhớ phụ `O(1)` ngoài bộ đệm vào/ra. Điều kiện `n ≥ 1` bảo đảm mẫu khác `0`.

### 7.4. Các ca kiểm thử có mục đích

| Dãy | Trung bình đúng | Điều được kiểm tra |
| --- | --- | --- |
| `[7]` | `7` | Dữ liệu nhỏ nhất |
| `[1, 2, 2]` | `5/3` | Có phần thập phân không hữu hạn |
| `[-3, -2]` | `-2.5` | Dấu âm và phép chia thực |
| `[1000000000, -1000000000]` | `0` | Đáp án bằng `0`, tổng triệt tiêu |
| Nhiều phần tử bằng `1000000000` | `1000000000` | Tổng vượt kiểu 32 bit |

Một lời giải dùng `sum / n` với hai toán hạng nguyên sẽ sai ở trung bình `5/3`, dù in nhiều chữ số sau đó. Một lời giải dùng tổng 32 bit có thể sai trước khi đến phép chia. Cả hai lỗi cần sửa ngữ nghĩa và biểu diễn, không phải tăng epsilon.

## 8. Sai số tích lũy khi buộc phải cộng số thực

Nếu đầu vào đã là số thực hoặc công thức tạo ra các số xấp xỉ, không thể luôn chuyển phần cộng về số nguyên chính xác. Thứ tự cộng có thể ảnh hưởng kết quả do mỗi bước được làm tròn.

Một tình huống khó là cộng một số rất nhỏ vào một tổng lớn: khoảng cách giữa những giá trị biểu diễn được quanh tổng lớn có thể lớn hơn phần tăng, làm phần tăng đó bị mất trong kết quả đã làm tròn.

Các cách cần cân nhắc theo bài:

- Dùng kiểu có thêm độ chính xác nếu môi trường thực sự cung cấp.
- Giảm số bước tính lặp không cần thiết.
- Cộng theo cặp hoặc tổ chức lại thứ tự với một phân tích phù hợp.
- Dùng kỹ thuật cộng bù khi cần kiểm soát phần sai số nhỏ bị mất.
- Dùng công thức đại số ổn định hơn.

Không có một thứ tự cộng tối ưu chung cho mọi dãy có cả số dương và âm. Sắp theo độ lớn có thể hữu ích trong một số bối cảnh, nhưng thêm chi phí và vẫn cần xét hiện tượng triệt tiêu.

### Cộng bù Kahan: một công cụ, không phải chứng minh sai số tuyệt đối bằng 0

```cpp
long double sum = 0;
long double correction = 0;

for (long double x : values) {
    long double adjusted = x - correction;
    long double next = sum + adjusted;
    correction = (next - sum) - adjusted;
    sum = next;
}
```

Biến bù theo dõi một phần sai số do cộng để điều chỉnh lượt sau. Cách này vẫn dùng phép toán xấp xỉ, không biến mọi tổng thành chính xác và không bảo đảm đáp ứng mọi ngưỡng mà không phân tích bài.

Nó thêm một số phép toán hằng số mỗi phần tử, nên thời gian vẫn tuyến tính theo số phần tử trong mô hình kiểu số cố định. Các chế độ biên dịch cho phép tự do biến đổi số học thực có thể tác động ý nghĩa của thuật toán bù; không tùy ý bật tùy chọn đổi ngữ nghĩa phép tính khi độ chính xác phụ thuộc thứ tự này.

## 9. Phép trừ hai số gần nhau và độ nhạy của bài toán

Nếu hai số lớn gần bằng nhau được lưu xấp xỉ, lấy hiệu có thể làm kết quả nhỏ chịu sai số tương đối lớn. Các chữ số chung bị triệt tiêu, còn sai số từ các toán hạng vẫn ảnh hưởng hiệu.

Ví dụ, muốn tính một hiệu rất nhỏ bằng cách lấy hai kết quả cỡ `10^15` trừ nhau có thể khó hơn việc tính trực tiếp một biểu thức tương đương ở quy mô nhỏ.

Có thể xem xét biến đổi đại số. Với một số biểu thức, nhân với biểu thức liên hợp hoặc đổi cách nhóm phép tính giúp tránh trừ hai số gần nhau. Nhưng phải kiểm tra:

- Biểu thức mới có cùng miền xác định không?
- Có tạo mẫu gần `0`, tích lớn hoặc một nguồn sai số khác không?
- Có giữ đúng dấu và giá trị cần tính không?

Không phải mọi hiện tượng nhạy với sai số đều do công thức cài đặt kém. Có bài mà một thay đổi rất nhỏ của dữ liệu thật sự làm đáp án thay đổi lớn. Khi đó, tăng độ chính xác hoặc phân tích kỹ mô hình là cần thiết; không thể hứa rằng một mẹo đại số sẽ giải quyết mọi trường hợp.

Trong tổng tiền tố số thực, lấy hiệu hai tiền tố lớn để tính một đoạn nhỏ cũng có thể gặp vấn đề này. Công thức tổng đoạn đúng về toán học, nhưng độ chính xác của biểu diễn vẫn cần được đánh giá theo cận và ngưỡng chấm.

## 10. Sai số của thuật toán xấp xỉ khác sai số của phép toán máy

Một số thuật toán tự dừng ở một độ chính xác hữu hạn: tìm kiếm nhị phân trên số thực, tính gần đúng bằng chuỗi, mô phỏng số hoặc tích phân số.

Khi đó cần tính ít nhất ba phần:

```text
Sai số thuật toán do dừng hữu hạn.
Sai số do biểu diễn và phép toán.
Sai số định dạng khi in.
```

Nếu tìm kiếm nhị phân duy trì một khoảng chứa đáp án dài ban đầu `W`, sau `k` lần chia đôi trong mô hình chính xác, độ dài khoảng là `W / 2^k`. Có thể dùng quan hệ này để chọn số bước theo ngưỡng mong muốn.

Nhưng trong chương trình số thực, đến một mức nào đó trung điểm có thể trùng một biên vì không còn giá trị biểu diễn được ở giữa. Vì vậy:

- Không dựa vào một vòng lặp chỉ dừng khi `left == right` nếu cách cập nhật không bảo đảm tiến triển.
- Nếu dùng số lượt cố định, chọn theo quy mô khoảng và độ chính xác cần đạt, không lấy một hằng số nhớ từ bài khác như một bảo đảm chung.
- Kiểm tra tính đơn điệu và độ chính xác của hàm quyết định; chia khoảng đúng không cứu được một phép kiểm tra sai gần biên.
- Xem việc in biên trái, biên phải hay trung điểm có đáp ứng yêu cầu về tính khả thi hay không.

Đáp án xấp xỉ đủ gần và đáp án bắt buộc nằm ở một phía có thể là hai yêu cầu khác nhau. Đừng dùng điều kiện sai số để bỏ qua một ràng buộc khả thi mà đề vẫn yêu cầu.

## 11. Epsilon không phải cách sửa chung cho mọi phép so sánh

### 11.1. Chọn ngưỡng phải có ý nghĩa theo đại lượng

Cùng `10^-9` có thể rất nhỏ so với độ dài cỡ `10^9`, nhưng lớn hơn cả giá trị xác suất cỡ `10^-12`. Cần xét đơn vị, quy mô, số phép tính và sai số cho phép của đầu ra.

Ngưỡng dùng trong một điều kiện nội bộ chưa chắc nên bằng ngưỡng chấm. Một sai lệch nhỏ trong điều kiện có thể làm thuật toán chọn một nhánh hoàn toàn khác, rồi tạo sai lệch lớn ở đáp án.

### 11.2. Không dùng quan hệ gần bằng tùy ý làm comparator sắp xếp

Comparator kiểu:

```text
comp(a, b) = a + epsilon < b
```

có thể không thỏa yêu cầu thứ tự yếu nghiêm ngặt. Với `a = 0`, `b = 0.75 epsilon`, `c = 1.5 epsilon`:

- `a` và `b` được xem tương đương theo hai chiều đều false.
- `b` và `c` cũng tương đương.
- Nhưng `a` đứng trước `c`.

Quan hệ tương đương không bắc cầu. Một comparator như vậy không nên được dùng để chữa sai số trong `std::sort`.

Với miền số hữu hạn thông thường, có thể sắp theo thứ tự số rồi xử lý nhóm hoặc so gần nhau bằng một quy tắc riêng đã được định nghĩa. Nếu có NaN hoặc giá trị đặc biệt, cần một chính sách thứ tự phù hợp thay vì giả định mọi quan hệ vẫn hoạt động như với số hữu hạn.

### 11.3. Không cộng epsilon trước mọi lần làm tròn

Thêm một số nhỏ trước `floor`, `ceil` hoặc ép kiểu có thể tình cờ sửa một ví dụ, nhưng làm sai dữ liệu nằm thật sự ở phía còn lại của biên. Nếu đầu vào là số nguyên và cần một kết quả nguyên chính xác, nên tìm công thức nguyên. Nếu đầu vào là số thực, phải giải thích ngưỡng theo ý nghĩa của bài, không dựa vào việc đã thử qua mẫu.

## 12. Miền xác định, NaN và vô cực

Trước khi lo sai số nhỏ, cần bảo đảm phép tính có ý nghĩa:

- Mẫu có thể bằng `0` không?
- Biểu thức trong căn bậc hai có âm không?
- Đối số của logarithm có dương không?
- Một phép nhân hoặc hàm tăng nhanh có vượt miền biểu diễn không?

Các môi trường số thực có thể tạo giá trị đặc biệt như NaN hoặc vô cực. Không coi việc in `nan` hoặc `inf` là một đáp án số thực hữu hạn hợp lệ khi đề không cho phép.

Nếu một đại lượng được chứng minh không âm trong toán học nhưng do làm tròn trở thành một số âm rất nhỏ, có thể cần xử lý vùng sát biên. Tuy nhiên, không tự áp dụng `max(value, 0)` cho mọi giá trị âm. Nó có thể che lỗi công thức hoặc đầu vào ngoài miền mà bạn đang giả định.

Một cách xử lý có căn cứ cần nêu được vì sao giá trị thật không âm, sai số âm có thể lớn đến đâu và khi nào phải xem là lỗi thay vì hiệu chỉnh.

Tương tự, chỉ chặn một xác suất vào `[0, 1]` sau khi hiểu nguồn sai số. Chặn không thay thế kiểm tra công thức cộng xác suất, chuẩn hóa hoặc trạng thái bị đếm trùng.

## 13. Kiểm thử bằng điều kiện chấm thực tế

Một bộ so sánh cục bộ cần bắt chước tiêu chí đã đọc, không chỉ so chuỗi hoặc làm tròn cả hai phía cùng số chữ số.

Với điều kiện giả định ở mục 1.3 và các giá trị hữu hạn, có thể viết một kiểm tra cơ bản:

```python
import math


def accepted(expected, actual, eps_abs, eps_rel):
    if not math.isfinite(expected) or not math.isfinite(actual):
        return False
    error = abs(actual - expected)
    limit = max(eps_abs, eps_rel * abs(expected))
    return error <= limit
```

Hàm này phục vụ tiêu chí đã chọn và không đại diện cho mọi bộ chấm. Nếu đáp án tham chiếu được chuyển sang số thực cùng độ chính xác với bản cần kiểm tra, cả hai có thể chia sẻ cùng sai số. Với ca gần biên, nên dùng giá trị có thể suy ra chính xác, phân số, biểu diễn chính xác cao hơn hoặc cận toán học phù hợp để đối chiếu.

Các nhóm test nên có:

| Nhóm | Mục đích |
| --- | --- |
| Đáp án bằng `0` hoặc gần `0` | Phân biệt vai trò sai số tuyệt đối và tương đối |
| Đáp án rất lớn | Kiểm tra kiểu số và ý nghĩa độ lệch tương đối |
| Nhiều phần tử có dấu trái nhau | Phát hiện mất chính xác do triệt tiêu |
| Số lượng phép cộng lớn | Kiểm tra tích lũy sai số |
| Giá trị gần biên miền xác định | Kiểm tra căn, chia và điều kiện quyết định |
| Giá trị gần ngưỡng làm tròn | Kiểm tra định dạng và cách chuyển kiểu |
| Đáp án rất nhỏ | Kiểm tra định dạng có in thành `0` ngoài ý muốn không |

Sau mỗi bản sửa, kiểm tra cả đáp án và trạng thái hữu hạn. Một kết quả không phải số có thể làm các điều kiện so sánh hoạt động khác với trực giác “sai số lớn thì bị loại”.

## 14. Một quy trình xử lý số thực trước khi nộp

1. Ghi lại chính xác công thức sai số và định dạng đầu ra của bài.
2. Tìm những phần có thể giữ bằng số nguyên hoặc biểu diễn chính xác.
3. Tính cận giá trị, biểu thức trung gian và kiểm tra miền xác định.
4. Chọn kiểu đủ độ chính xác trong môi trường được chấp nhận.
5. Xem chuỗi phép tính có tích lũy lỗi hoặc trừ hai giá trị gần nhau không.
6. Nếu thuật toán xấp xỉ, chặn sai số do dừng theo quy mô bài.
7. In đủ chữ số với khoảng dự phòng hợp lý so với tiêu chí chấm.
8. Kiểm tra cục bộ theo đúng điều kiện chấm, gồm ca gần `0`, lớn và gần biên.

Nếu bị WA, không bắt đầu bằng cách tăng epsilon hoặc thêm chữ số ngẫu nhiên. Hãy phân biệt lỗi công thức, chia nguyên ngoài ý muốn, kiểu số không đủ, sai số phép tính và mất chính xác khi in. Mỗi nguồn cần một cách sửa khác nhau.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Đọc tiêu chí.** Đáp án đúng là `1000000`, giá trị in lệch `0.25`. Nó có đạt sai số tuyệt đối `10^-6` không? Có đạt sai số tương đối `10^-6` không?

**Bài 2 — Gần số 0.** Vì sao công thức sai số tương đối có mẫu `|x|` cần xử lý riêng khi `x = 0`? Điều kiện kết hợp với ngưỡng tuyệt đối giúp gì ở vùng này?

**Bài 3 — Kiểu phép chia.** Trong C++, `double mean = sum / n;` với `sum`, `n` đều nguyên có vấn đề gì nếu cần trung bình có phần lẻ? In `mean` với 15 chữ số có sửa được không?

**Bài 4 — Chính xác và định dạng.** Nếu sai số tính toán đã là `0.01`, tăng từ 6 lên 12 chữ số sau dấu chấm có bảo đảm đạt ngưỡng tuyệt đối `10^-6` không? Hai nguồn sai số cần phân biệt là gì?

**Bài 5 — Giữ số nguyên.** Với bài trung bình ở mục 7, vì sao cộng bằng số nguyên 64 bit rồi chia một lần là một lựa chọn phù hợp? Cận nào bảo đảm tổng không tràn?

**Bài 6 — Tìm kiếm xấp xỉ.** Một khoảng ban đầu dài `1024`, mỗi lượt chia đôi. Trong mô hình chính xác, sau 20 lượt độ dài là bao nhiêu? Vì sao con số đó chưa phân tích đầy đủ sai số của một chương trình số thực thật?

**Bài 7 — Comparator.** Vì sao dùng epsilon trực tiếp trong comparator có thể vi phạm yêu cầu của sắp xếp? Hãy nêu ba giá trị tạo tương đương không bắc cầu.

**Bài 8 — Đối chiếu.** Bạn kiểm tra hai bản bằng cách làm tròn đáp án đến sáu chữ số rồi so chuỗi. Vì sao cách này không tương đương mọi điều kiện sai số tuyệt đối hoặc tương đối? Nên đối chiếu theo gì?

### Gợi ý tự đối chiếu

1. Không đạt tuyệt đối vì `0.25 > 10^-6`. Đạt tương đối vì `0.25 / 1000000 = 2.5 × 10^-7 ≤ 10^-6`.
2. Mẫu bằng `0` làm biểu thức chia không xác định. Ngưỡng tuyệt đối tạo một khoảng chấp nhận có ý nghĩa quanh `0` khi tiêu chí chấm quy định như vậy.
3. Phép chia nguyên đã bỏ phần lẻ trước khi gán. Phải chuyển toán hạng sang kiểu số thực trước phép chia. In thêm chữ số chỉ in giá trị đã bị mất phần lẻ.
4. Không. Cần phân biệt sai số trong tính toán và sai số định dạng; giảm nguồn thứ hai không khôi phục thông tin đã mất ở nguồn thứ nhất.
5. Tổng có trị tuyệt đối không vượt `200000 × 10^9 = 2 × 10^14`, vừa kiểu 64 bit có dấu. Phần cộng được giữ chính xác và chỉ có bước chuyển, chia cuối cùng cần biểu diễn xấp xỉ.
6. Độ dài là `1024 / 2^20 = 1/1024`, khoảng `0.0009765625`. Chương trình thật còn sai số phép toán, độ chính xác kiểm tra điều kiện, khả năng trung điểm trùng biên và định dạng đầu ra.
7. Với `0`, `0.75 epsilon`, `1.5 epsilon`, hai cặp kề được coi tương đương nhưng cặp đầu, cuối có quan hệ trước. Tương đương không bắc cầu nên không đáp ứng hợp đồng cần thiết.
8. Làm tròn chuỗi có thể tách hai giá trị rất gần ở hai phía một mốc, hoặc gộp các giá trị theo cách khác ngưỡng thật; nó cũng không tự xét quy mô tương đối. Hãy dùng công thức chấm đã quy định và một đáp án tham chiếu đủ tin cậy.

Xử lý số thực đúng bắt đầu từ tiêu chí chấp nhận và miền giá trị của bài. Giữ phép tính chính xác khi có thể, kiểm soát những bước xấp xỉ cần thiết và in theo độ chính xác phù hợp. Khi mỗi nguồn sai số được xác định rõ, việc kiểm thử và sửa lời giải sẽ có căn cứ cụ thể hơn việc chỉ tăng số chữ số hoặc điều chỉnh epsilon.