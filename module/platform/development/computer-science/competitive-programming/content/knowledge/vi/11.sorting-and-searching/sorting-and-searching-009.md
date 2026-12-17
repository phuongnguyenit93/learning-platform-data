# Đánh giá điều kiện áp dụng tìm kiếm tam phân

Tìm kiếm tam phân là một kỹ thuật thu hẹp miền để tìm cực trị của một hàm có hình dạng phù hợp. Mỗi lượt đánh giá tại hai điểm bên trong, so sánh rồi loại một phần miền không thể chứa nghiệm tối ưu cần giữ.

Điều quan trọng nhất không phải công thức chia ba. Bạn phải chứng minh hàm chỉ có một vùng cực trị theo hướng đang tối ưu, hiểu cách xử lý khi hai giá trị bằng nhau và tính được chi phí của việc đánh giá hàm. Một biểu thức có đồ thị trông mượt hoặc một vài mẫu cho kết quả hợp lý chưa đủ để áp dụng.

Bài học tập trung vào việc ra quyết định: khi nào tam phân có căn cứ, khi nào so sánh hai điểm không đủ để loại miền và khi nào một công cụ khác đơn giản hơn. Các ví dụ là bài minh họa tự chứa, không giả định cấu hình của một hệ thống chấm cụ thể.

## 1. Tam phân tìm cực trị, không phải tìm một ngưỡng khả thi

Có thể đối chiếu với tìm kiếm nhị phân:

| Thành phần | Tìm kiếm nhị phân trên đáp án | Tìm kiếm tam phân |
| --- | --- | --- |
| Thông tin dùng để loại miền | Một điều kiện đúng hoặc sai đơn điệu | So sánh giá trị hàm tại hai điểm |
| Mục tiêu điển hình | Điểm đúng đầu tiên hoặc đúng cuối cùng | Điểm cực tiểu hoặc cực đại |
| Cần chứng minh | Tính khả thi thay đổi theo một chiều | Hình dạng hàm cho phép loại một phía |
| Mỗi lượt cơ bản | Một lần kiểm tra | Hai lần đánh giá hàm |
| Cách xử lý hòa | Theo định nghĩa điểm chuyển | Theo giả thiết về vùng bằng nhau và cực trị |

Một hàm giá trị có một đáy không có nghĩa mọi câu hỏi “giá trị có dưới một ngưỡng không” là đơn điệu trên toàn miền. Tập thỏa ngưỡng có thể là một đoạn ở giữa, tạo dạng sai–đúng–sai.

Ngược lại, nếu đã có một điều kiện khả thi đơn điệu trả lời đúng bài, nhị phân thường trực tiếp hơn việc dựng một hàm rồi cố chứng minh đơn đáy.

## 2. Hình dạng đủ mạnh cho trường hợp tìm cực tiểu

Một giả thiết rõ và thuận tiện là tồn tại vùng tối ưu `[p, q]` sao cho:

```text
Hàm giảm nghiêm ngặt trước p.
Hàm giữ giá trị nhỏ nhất trên [p, q].
Hàm tăng nghiêm ngặt sau q.
```

Vùng tối ưu có thể chỉ là một điểm. Trên miền nguyên, nó có thể gồm một hoặc nhiều chỉ số liên tiếp theo giả thiết bài.

Hình dạng này thường được gọi là đơn đáy hoặc một dạng unimodal cho cực tiểu. Thuật ngữ có thể được dùng với các mức chặt khác nhau, nên khi chứng minh hãy viết quan hệ thật cần dùng thay vì chỉ nêu tên.

Với tìm cực đại, đổi hướng: tăng nghiêm ngặt, có thể có một vùng đạt lớn nhất, rồi giảm nghiêm ngặt.

### Hàm lồi và hàm lõm

Một hàm lồi trên miền thực là một nguồn căn cứ thường gặp cho tìm cực tiểu; một hàm lõm tương tự cho tìm cực đại. Những hàm đó không nhất thiết khả vi.

Nhưng không được suy “có bình phương” thì mọi biểu thức đều lồi. Hệ số âm, phép trừ các hàm lồi, cực tiểu của nhiều nhánh hoặc ràng buộc làm miền không liên thông có thể thay đổi hình dạng. Cần chứng minh cho toàn biểu thức trên đúng miền đang tìm.

Hàm chỉ có một nghiệm đạo hàm bằng 0 trong vài điểm đã thử cũng chưa tạo bằng chứng đầy đủ về cực trị toàn cục.

## 3. Vì sao so hai điểm có thể loại một phía?

Xét tìm cực tiểu, hai điểm bên trong:

```text
left < m1 < m2 < right
```

Dưới giả thiết giảm nghiêm ngặt, vùng cực tiểu, tăng nghiêm ngặt:

### Khi `f(m1) < f(m2)`

Cực tiểu không thể nằm hoàn toàn ở bên phải hoặc tại `m2`. Nếu cả hai điểm còn ở phía giảm trước vùng tối ưu, đi từ `m1` sang `m2` phải làm giá trị giảm, trái với so sánh đang có.

Vì vậy, có thể bỏ phần ở xa bên phải và giữ miền từ `left` tới `m2`. Trên miền nguyên với các tiền đề tương ứng, có thể bỏ cả `m2` khi đã biết giá trị của nó lớn hơn một giá trị còn giữ.

### Khi `f(m1) > f(m2)`

Lập luận đối xứng cho thấy có thể bỏ phần bên trái, giữ miền từ `m1` tới `right`.

### Khi `f(m1) == f(m2)`

Với giả thiết mạnh đã nêu, có một điểm tối ưu trong `[m1, m2]`:

- Hai điểm có thể cùng nằm trong vùng tối ưu.
- Hoặc chúng nằm hai phía với giá trị bằng nhau, bao quanh vùng đáy.

Vì vậy, giữ đoạn giữa là an toàn để tìm một giá trị tối ưu. Nếu bài cần mọi nghiệm tối ưu hoặc một quy tắc hòa cụ thể, còn phải xem phần đã loại có chứa những nghiệm bằng giá trị cần giữ hay không.

Đây là nơi giả thiết về vùng bằng nhau quan trọng. Không thể dùng cùng kết luận cho mọi hàm chỉ không tăng rồi không giảm theo nghĩa yếu mà không xét kỹ.

## 4. Một đoạn phẳng chưa tối ưu có thể làm nhánh bằng nhau sai

Xét hàm trên các chỉ số `0..6`:

```text
Chỉ số: 0 1 2 3 4 5 6
Giá trị: 5 5 5 5 5 5 0
```

Hàm không tăng và có một điểm nhỏ nhất ở cuối. Tuy nhiên, chọn `m1 = 2`, `m2 = 4` cho hai giá trị bằng `5`. Nếu giữ riêng `[2, 4]` vì “bằng nhau nên đáy ở giữa”, ta bỏ mất vị trí 6 có giá trị 0.

Ca này cho thấy mô tả yếu “giảm rồi tăng, cho phép bằng nhau ở bất kỳ đâu” chưa đủ cho nhánh equality đó. Trên đoạn phẳng không tối ưu, hai điểm bằng nhau không cho biết đáy nằm về hướng nào.

Không sửa tổng quát bằng cách luôn giữ trái hoặc luôn giữ phải khi bằng nhau. Với một đoạn phẳng cao và đáy nằm ở phía đối diện, lựa chọn cố định ấy vẫn có thể bỏ nghiệm.

Muốn dùng tam phân, cần một bảo đảm mạnh hơn, một tính chất như tính lồi phù hợp, hoặc một cách xử lý đoạn phẳng có chứng minh riêng. Nếu đề chỉ cho một mảng tùy ý hoặc hình dạng yếu không đủ, quét toàn bộ hoặc dùng một thông tin cấu trúc khác có thể là điều cần thiết.

## 5. Miền thực: thu hẹp khoảng nhưng chưa có điểm cuối chính xác

Một khuôn minh họa cho cực tiểu trên miền thực:

```text
Lặp một số bước đã được phân tích:
    m1 = left + (right − left) / 3
    m2 = right − (right − left) / 3
    Nếu f(m1) < f(m2):
        right = m2
    Nếu f(m1) > f(m2):
        left = m1
    Nếu bằng nhau và giả thiết cho phép:
        left = m1
        right = m2
```

Trong mô hình tính chính xác, mỗi lượt giữ nhiều nhất khoảng `2/3` độ dài cũ, còn nhánh giữ giữa có thể ngắn hơn. Với khoảng ban đầu dài `W`, sau `k` lượt có cận độ dài:

```text
W × (2/3)^k
```

Có thể dùng quan hệ này để chọn số lượt theo độ chính xác vị trí cần đạt. Nhưng độ dài khoảng nhỏ chưa tự là bảo đảm sai số **giá trị hàm** nhỏ theo cùng con số. Nếu hàm rất dốc hoặc tiêu chí chấm áp dụng cho `f(x)`, phải nối sai số vị trí với sai số giá trị bằng một cận hoặc lập luận phù hợp.

### Không có số lượt cố định dùng chung cho mọi bài

Một trăm lượt có thể dư trong một miền nhưng chưa giải thích gì nếu khoảng, kiểu số hoặc tiêu chí sai số khác. Hãy tính từ quy mô bài và xét giới hạn biểu diễn.

Khi hai điểm tính được trùng biên do làm tròn, vòng chỉ dựa vào so sánh `left < right` có thể không tiến triển như mô hình số thực lý tưởng. Có thể giới hạn lượt và kiểm tra sự tiến triển, nhưng cách dừng vẫn phải phù hợp điều kiện chấm.

Giữ biên, trung điểm hoặc giá trị tốt nhất đã đánh giá là các lựa chọn cần được phân tích theo đầu ra yêu cầu. Một bài cần tọa độ khả thi khác một bài chỉ cần giá trị tối ưu xấp xỉ.

## 6. Sai số so sánh có thể phá việc loại miền

Nếu `f(m1)` và `f(m2)` được tính gần đúng và rất sát nhau, thứ tự quan sát có thể khác thứ tự toán học. Lúc ấy chương trình có thể loại một phần miền dựa trên bằng chứng không đủ chính xác.

Những điểm cần xem:

- Kiểu số có đủ độ chính xác trên quy mô giá trị không?
- Công thức có trừ hai số lớn gần nhau hoặc tích lũy sai số không?
- Mỗi lần đánh giá có cùng một hàm xác định hay có nhiễu, ngẫu nhiên?
- Hai giá trị bằng nhau do đáy phẳng thật hay chỉ do làm tròn?
- Tiêu chí chấm cần sai số tuyệt đối, tương đối, vị trí hay giá trị?

Thêm epsilon rồi coi hai điểm gần nhau là bằng nhau không tự khôi phục tính đúng. Nhánh giữ giữa cần một lý do rằng vùng bị loại không chứa giá trị tốt hơn ở mức còn quan trọng với bài. Một epsilon tùy ý có thể biến hai điểm khác nhau thành một đoạn phẳng giả và loại nhầm phía có nghiệm.

Nếu hàm được đánh giá bằng mô phỏng ngẫu nhiên hoặc phép đo nhiễu, tam phân cơ bản không có ngay bảo đảm như với hàm xác định chính xác. Cần một phương pháp hoặc phân tích phù hợp dữ liệu ấy, không chỉ chạy nhiều lượt hơn.

## 7. Miền nguyên: dừng sớm để duyệt hết đoạn còn lại

Khi biến là số nguyên, phép chia tạo trung điểm nguyên. Không dùng một khuôn miền thực rồi lặp cho đến khi độ dài gần 0: ở đoạn ngắn, các điểm thử có thể trùng nhau hoặc trùng biên.

Một khuôn cho cực tiểu, dưới giả thiết đủ mạnh:

```text
Trong khi right − left > 3:
    m1 = left + floor((right − left)/3)
    m2 = right − floor((right − left)/3)
    Tính f(m1), f(m2).
    Nếu f(m1) < f(m2): right = m2 − 1.
    Nếu f(m1) > f(m2): left = m1 + 1.
    Nếu bằng nhau: left = m1, right = m2.

Duyệt mọi số nguyên trong [left, right] để lấy nhỏ nhất.
```

Khi khoảng dài hơn 3, các điểm thử nằm đủ bên trong để cập nhật tạo tiến triển. Đoạn cuối có tối đa 4 ứng viên và được xét trực tiếp, tránh suy đoán một điểm làm tròn đại diện cho mọi khả năng.

Nếu chỉ cần giá trị cực tiểu, giữ một nghiệm còn lại là đủ. Nếu cần chỉ số nhỏ nhất trong một vùng tối ưu rộng, nhánh giữ đoạn giữa có thể bỏ phần đầu của vùng đó. Khi ấy phải bổ sung cơ chế tìm biên tối ưu hoặc dùng một khuôn có chứng minh giữ quy tắc hòa.

Ví dụ cài đặt tiếp theo có cấu trúc mạnh hơn: hàm bậc hai với hệ số dương, trên miền nguyên có nhiều nhất hai điểm tối ưu kề nhau. Ta sẽ phân tích riêng quy tắc chọn tọa độ nhỏ hơn khi hòa trong chính miền này.
## 8. Ví dụ nguyên có thể chứng minh hình dạng: tổng bình phương khoảng cách

### 8.1. Đặc tả

Cho `n` tọa độ nguyên `a[i]` trên một trục. Chọn một tọa độ nguyên `x` trong `[0, 1000000]` để tối thiểu hóa:

```text
f(x) = tổng (x − a[i])² trên mọi i.
```

Ràng buộc:

```text
1 ≤ n ≤ 100000
0 ≤ a[i] ≤ 1000000
```

In tọa độ tối ưu nhỏ nhất, sau đó giá trị mục tiêu nhỏ nhất. Đầu vào gồm `n`, tiếp theo là `n` tọa độ.

Ví dụ:

```text
Đầu vào:
3
0 2 4

Đầu ra:
2 8
```

Tại `x = 2`, tổng là `4 + 0 + 4 = 8`. Đây là ví dụ dùng để minh họa cách chứng minh và cài tam phân. Bài có một cách giải theo trung bình cộng đơn giản hơn, sẽ được đối chiếu sau; không nên xem tam phân là bắt buộc chỉ vì nó dùng được.

### 8.2. Chứng minh hình dạng trên miền thực

Khai triển:

```text
f(x) = n x² − 2x × tổng a[i] + tổng a[i]².
```

Vì `n > 0`, đây là hàm bậc hai lồi nghiêm ngặt, có một cực tiểu thực tại:

```text
mu = (tổng a[i]) / n.
```

Tọa độ trung bình nằm trong `[0, 1000000]` vì mọi tọa độ đầu vào nằm trong khoảng đó. Trước `mu`, hàm giảm; sau `mu`, hàm tăng. Không có một đoạn phẳng không tối ưu như phản ví dụ ở mục 4.

### 8.3. Hình dạng trên miền nguyên và trường hợp hòa

Hiệu giữa hai giá trị kề nhau:

```text
f(x + 1) − f(x)
= 2n x − 2 × tổng a[i] + n.
```

Hiệu tăng nghiêm ngặt theo `x`, mỗi lần tăng thêm `2n`. Vì vậy, dãy giá trị giảm trước đáy rồi tăng; có thể có hai tọa độ nguyên kề nhau cùng đạt nhỏ nhất nếu `mu` nằm đúng giữa chúng.

Nếu hai điểm thử cách nhau ít nhất 2 có cùng giá trị, tính đối xứng của hàm bậc hai đặt `mu` ở trung điểm của chúng. Mọi tọa độ nguyên gần `mu` nhất đều nằm trong đoạn giữa, nên nhánh equality của khuôn minh họa không bỏ nghiệm nhỏ nhất trong trường hợp này.

Đây là chứng minh riêng cho dạng hàm đã cho. Không mở rộng quy tắc giữ đoạn giữa rồi quét tăng để lấy nghiệm nhỏ nhất cho một hàm có vùng tối ưu phẳng dài tùy ý.

## 9. Cài đặt C++17 trên miền nguyên

```cpp
#include <cstdint>
#include <iostream>
#include <limits>
#include <vector>

std::int64_t evaluate(std::int64_t x,
                      const std::vector<std::int64_t>& position) {
    std::int64_t total = 0;
    for (std::int64_t value : position) {
        std::int64_t difference = x - value;
        total += difference * difference;
    }
    return total;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }
    std::vector<std::int64_t> position(n);
    for (auto& value : position) {
        std::cin >> value;
    }

    std::int64_t left = 0;
    std::int64_t right = 1000000;

    while (right - left > 3) {
        std::int64_t third = (right - left) / 3;
        std::int64_t m1 = left + third;
        std::int64_t m2 = right - third;
        std::int64_t value1 = evaluate(m1, position);
        std::int64_t value2 = evaluate(m2, position);

        if (value1 < value2) {
            right = m2 - 1;
        } else if (value1 > value2) {
            left = m1 + 1;
        } else {
            left = m1;
            right = m2;
        }
    }

    std::int64_t answer_x = left;
    std::int64_t answer_value = std::numeric_limits<std::int64_t>::max();
    for (std::int64_t x = left; x <= right; ++x) {
        std::int64_t value = evaluate(x, position);
        if (value < answer_value) {
            answer_value = value;
            answer_x = x;
        }
    }

    std::cout << answer_x << ' ' << answer_value << '\n';
    return 0;
}
```

### Kiểu số và giá trị trung gian

Trong miền đã cho:

```text
|x − a[i]| ≤ 1000000.
(x − a[i])² ≤ 10^12.
f(x) ≤ 100000 × 10^12 = 10^17.
```

Các giá trị đó vừa số nguyên có dấu 64 bit. `difference` đã là kiểu 64 bit trước phép nhân, nên không bình phương bằng kiểu 32 bit rồi mới gán sang rộng.

Giá trị khởi tạo lớn nhất của kiểu chỉ được dùng làm mốc so sánh; mã không cộng thêm vào nó. Cận `10^17` chứng minh mọi ứng viên thật nhỏ hơn mốc đó.

Quét cuối từ trái sang phải và chỉ thay khi giá trị giảm nghiêm ngặt giữ tọa độ nhỏ nhất trong đoạn còn lại nếu có hòa. Chứng minh riêng ở mục 8 cho biết các nghiệm tối ưu liên quan vẫn được giữ.

## 10. Chứng minh vòng tìm kiếm của ví dụ

Bất biến:

> Đoạn nguyên `[left, right]` còn chứa tọa độ tối ưu nhỏ nhất của bài bậc hai đã nêu.

Ban đầu miền đầy đủ là `[0, 1000000]`, nên bất biến đúng.

Ở nhánh `value1 < value2`, mọi điểm từ `m2` về bên phải không thể có giá trị nhỏ hơn cực tiểu nằm về trái theo hình dạng hàm. Vì đã có một giá trị nhỏ hơn tại `m1`, `m2` không phải nghiệm tối ưu; loại đến `m2 - 1` vẫn giữ nghiệm.

Nhánh lớn hơn đối xứng. Nhánh bằng nhau giữ đoạn giữa, và tính đối xứng cùng khoảng cách hai điểm chứng minh các tọa độ nguyên gần cực tiểu thực nhất vẫn nằm ở đó.

Khi vòng chạy, độ dài lớn hơn 3, nên `third ≥ 1`, hai điểm thử nằm trong miền và cập nhật thu hẹp nghiêm ngặt. Vòng dừng với tối đa 4 số nguyên. Quét hết chúng lấy đúng giá trị nhỏ nhất; quy tắc cập nhật giữ tọa độ nhỏ nhất khi hòa.

Tính đúng của `evaluate` cũng là một tiền đề: nó cộng đúng các bình phương theo mô hình và không tràn dưới cận đã tính. Một vòng tam phân đúng không cứu được một hàm đánh giá sai hoặc dùng kiểu quá hẹp.

## 11. Tính độ phức tạp từ số lần đánh giá hàm

Gọi `U` là độ dài miền nguyên ban đầu và `C` là chi phí một lần tính `f`. Mỗi lượt giảm độ dài theo một tỉ lệ hằng ở quy mô lớn, nên số lượt là `O(log(U + 1))`.

Khuôn cơ bản gọi hai lần đánh giá mỗi lượt và một số hằng lần ở đoạn cuối:

```text
Thời gian = O(C log(U + 1)).
```

Trong ví dụ, `evaluate` duyệt `n` tọa độ nên `C = O(n)`. Cộng việc đọc, tổng là `O(n log(U + 1))`, với `U = 1000000` trong đặc tả. Bộ nhớ dữ liệu `O(n)`, bộ nhớ phụ của vòng tìm kiếm `O(1)`.

Không viết thời gian toàn bộ là `O(log U)` rồi bỏ qua việc cộng `n` bình phương mỗi lần. Cũng không coi hai lần gọi hàm là không đáng kể khi nó chứa một mô phỏng hoặc một thuật toán đắt.

### Nếu hàm chỉ là một mảng đã cho

Truy cập `f(i)` có thể là `O(1)`, nhưng đọc cả mảng `n` phần tử đã cần `O(n)` theo định dạng thông thường. Tìm vị trí cực tiểu với logarithm lần truy cập không biến toàn chương trình đọc tường minh mảng thành dưới tuyến tính.

Giảm số lần đánh giá hữu ích hơn khi hàm tính đắt, dữ liệu đã có sẵn hoặc bài quy định truy vấn một hàm qua giao diện. Hãy phân tích toàn bộ công việc của bài, không chỉ vòng thu hẹp.

## 12. Khi tìm kiếm nhị phân hoặc công thức tốt hơn

### 12.1. Nhị phân theo hiệu kề trên miền nguyên lồi

Nếu chứng minh được:

```text
delta(x) = f(x + 1) − f(x)
```

không giảm, có thể tìm vị trí đầu tiên mà `delta(x) ≥ 0`. Tại đó, đi sang phải không còn làm hàm giảm. Đây là một điều kiện đơn điệu phù hợp cho tìm kiếm nhị phân.

Một khuôn trong miền đóng, nếu việc đánh giá kề có điều kiện và quy ước phù hợp:

```text
Trong khi left < right:
    mid = left + floor((right − left)/2)
    Nếu f(mid) ≤ f(mid + 1):
        right = mid
    Ngược lại:
        left = mid + 1
```

Vì `mid < right` trong một lượt đang chạy, `mid + 1` không vượt cận trên hiện tại. Cần chứng minh hướng so và quy tắc hòa theo hình dạng hàm, không áp dụng cho mọi dãy tùy ý.

Với hiệu kề bằng 0 tại đáy, khuôn này có thể thuận tiện cho việc tìm tọa độ tối ưu đầu tiên dưới những bảo đảm tương ứng. Không dùng nó chỉ vì có thể gọi hai giá trị kề mà chưa chứng minh hiệu hoặc hình dạng.

### 12.2. Công thức trực tiếp của ví dụ bình phương

Cực tiểu thực là trung bình `mu = sum(a)/n`. Trên miền nguyên, chỉ cần xét các số nguyên gần trung bình nhất; có thể tạo ứng viên từ thương nguyên và ứng viên kế tiếp còn trong miền, rồi so giá trị chính xác.

Vì dữ liệu không âm, thương nguyên `sum(a)/n` là floor. Tổng tọa độ không vượt `10^11`, vừa kiểu 64 bit. Kiểm tra tối đa hai ứng viên cho thời gian `O(n)`, đơn giản hơn tam phân trong chính bài này.

Ví dụ tam phân vẫn hữu ích để học điều kiện và chứng minh, nhưng khi giải một đề thật, hãy chọn cách ngắn và hiệu quả nhất có căn cứ. Việc chứng minh dùng được một kỹ thuật không có nghĩa đó là kỹ thuật nên chọn.

### 12.3. Đạo hàm, trung vị hoặc cấu trúc khác

Tổng bình phương gợi trung bình; tổng khoảng cách tuyệt đối gợi trung vị; một hàm khả vi với đạo hàm đơn điệu có thể dẫn đến tìm dấu đạo hàm. Những nhận xét này cần điều kiện và mục tiêu đúng, nhưng có thể loại nhu cầu đánh giá lặp nhiều lần.

Không dùng tam phân như mặc định cho mọi bài “tìm nhỏ nhất trên một khoảng”. Trước hết hỏi có công thức, cấu trúc sắp xếp hoặc predicate đơn điệu đơn giản hơn không.

## 13. Dấu hiệu cần từ chối áp dụng ngay

| Tình huống | Vì sao hai điểm chưa đủ? |
| --- | --- |
| Hàm có nhiều đáy cục bộ | Một phía có thể giảm lại sau khi tăng |
| Đoạn phẳng không tối ưu chưa có xử lý | Hai điểm bằng nhau không chỉ hướng đáy |
| Đánh giá có nhiễu hoặc ngẫu nhiên | Thứ tự hai giá trị không còn đáng tin theo mô hình cơ bản |
| Miền khả thi không phải một khoảng và chưa được mô hình hóa | Thu hẹp theo tọa độ có thể bỏ các ứng viên hợp lệ rời rạc |
| Hàm check chỉ là heuristic | Giá trị quan sát chưa chắc là mục tiêu thật cho ứng viên |
| Mới kiểm tra vài mẫu | Chưa chứng minh hình dạng trên toàn miền |

Phản ví dụ rời rạc:

```text
Chỉ số: 0  1  2  3  4
Giá trị: 0 10  9  8  1
```

Với `m1 = 1`, `m2 = 3`, giá trị trái lớn hơn phải. Một cập nhật bỏ phía trái sẽ loại mất cực tiểu toàn cục `0` ở chỉ số 0, rồi chỉ còn các giá trị lớn hơn. Hàm có nhiều vùng thấp, nên không đáp ứng hình dạng cần thiết.

Một biểu thức như cực tiểu của hai parabol có tâm khác nhau cũng có thể có hai đáy. Ngược lại, cực đại của các hàm lồi trên cùng miền là một nguồn tính lồi có thể khai thác cho cực tiểu, khi từng thành phần thật sự có tính chất đó. Các phép kết hợp hàm cần được phân tích riêng, không suy từ tên toán tử.
## 14. Cực đại cần đổi hướng lập luận, không chỉ đổi tên hàm

Đối với hàm tăng đến vùng lớn nhất rồi giảm, quy tắc so sánh cho cực đại đảo chiều:

- `f(m1) < f(m2)`: bỏ phần xa bên trái.
- `f(m1) > f(m2)`: bỏ phần xa bên phải.
- Bằng nhau: chỉ giữ đoạn giữa nếu giả thiết tương ứng cho phép.

Một cách quy về cực tiểu là xét `-f(x)`, nhưng trong cài đặt số nguyên có dấu, đổi dấu giá trị nhỏ nhất có thể không biểu diễn được. Không cần tạo một nguy cơ số học mới khi có thể viết quan hệ trực tiếp theo mục tiêu.

Đổi chiều so không sửa một hàm nhiều đỉnh, một miền rời rạc hoặc một cách xử lý bằng nhau thiếu căn cứ. Chứng minh hình dạng và bảo toàn miền vẫn phải có đầy đủ.

Nếu đầu ra là cả tọa độ lẫn giá trị, phải giữ đúng quy tắc hòa. Tìm bất kỳ điểm cực đại khác với tìm điểm cực đại trái nhất, cũng như trường hợp cực tiểu.

## 15. Kiểm thử theo các giả thiết đang dùng

### 15.1. Ca cho bài tổng bình phương

Mỗi dòng mô tả một ca độc lập:

| Các tọa độ | Tọa độ tối ưu nhỏ nhất | Giá trị nhỏ nhất | Mục đích |
| --- | --- | --- | --- |
| `[7]` | 7 | 0 | Một điểm, đáy đúng số nguyên |
| `[0, 2, 4]` | 2 | 8 | Hai phía đối xứng |
| `[0, 1]` | 0 | 1 | Hai tọa độ nguyên hòa, chọn trái |
| `[1000000, 1000000]` | 1000000 | 0 | Đáy tại biên phải |
| `[0, 0]` | 0 | 0 | Đáy tại biên trái |
| `[0, 1000000]` | 500000 | 500000000000 | Bình phương vượt 32 bit |

Với `[0, 1]`, hai giá trị `f(0)` và `f(1)` cùng bằng 1. Bài yêu cầu tọa độ nhỏ nhất nên phải trả 0. Chỉ kiểm tra giá trị mục tiêu sẽ bỏ qua một lỗi phá hòa.

Với `[0, 1000000]`, tại `x = 500000`, mỗi bình phương là `250000000000`, tổng là `500000000000`. Các toán hạng cần có kiểu đủ rộng trước khi nhân.

### 15.2. Đối chiếu bằng quét toàn bộ miền nhỏ

Tạo những bài nhỏ có miền tọa độ `[0, B]`, chẳng hạn B đủ nhỏ để duyệt hết, rồi tính `f(x)` cho mọi số nguyên. So cả giá trị tối ưu và tọa độ theo quy tắc hòa với bản tam phân được cấu hình cho cùng miền.

Không đổi miền trong bộ sinh mà quên đổi miền của bản cần kiểm tra. Nếu bản tham chiếu xét `[0, B]` còn bản nhanh xét một miền khác có thêm ứng viên, hai kết quả có thể khác mà chưa phải lỗi tam phân.

Dữ liệu có thể gồm tọa độ lặp, đáy tại biên, trung bình có phần lẻ và trung bình đúng nửa đơn vị. Khi có sai khác, giữ đầu vào và tìm lượt cập nhật đầu tiên làm mất cực trị thật.

### 15.3. Phản ví dụ cho điều kiện áp dụng

Hai dãy ở mục 4 và mục 13 không thuộc dạng hàm bậc hai của chương trình. Chúng không phải đầu vào hợp lệ để yêu cầu chương trình tổng bình phương trả cực tiểu của một mảng bất kỳ.

Chúng là đối chứng cho việc áp dụng một **khuôn tìm kiếm tổng quát** vào một lớp hàm chưa có bảo đảm. Phân biệt mục đích này giúp tránh dùng dữ liệu ngoài mô hình để đánh giá sai một lời giải chuyên biệt.

## 16. Dùng kiểm tra cục bộ để tìm lỗi cập nhật

Trong một bản tìm lỗi trên miền nhỏ, có thể sau mỗi lượt xác nhận:

```text
Biên mới nằm trong biên cũ.
Biên trái không lớn hơn biên phải.
Miền thực sự ngắn đi khi vòng tiếp tục.
Đoạn mới còn chứa một nghiệm tối ưu theo bản quét nhỏ.
```

Quan hệ cuối cần lời giải chậm và chỉ phù hợp miền nhỏ. Nó có thể chỉ ra chính nhánh nào loại mất nghiệm, hữu ích hơn chỉ xem đáp án cuối sai.

Nếu điều kiện “giữ nghiệm trái nhất” thất bại nhưng vẫn còn một nghiệm cùng giá trị, cần xem bài đòi giá trị hay tọa độ có phá hòa. Một khuôn đúng cho tìm giá trị có thể chưa đúng cho đầu ra cụ thể hơn.

Không bật quét cả miền sau mỗi lượt trên dữ liệu lớn rồi dùng thời gian đó đánh giá hiệu năng bản nộp. Bản quan sát có thêm công việc, cần được tách khỏi cấu hình đo tài nguyên.

Đối với miền thực, một bộ tham chiếu trên lưới thưa không tự cho cực trị thật chính xác. Có thể dùng công thức cho một họ hàm biết trước, một thuật toán độc lập có độ tin cậy phù hợp hoặc các cận toán học để kiểm tra. Chỉ so hai số thực do hai bản gần giống nhau tạo ra chưa đủ phát hiện mọi sai số chung.

## 17. Những sai lầm khi đánh giá có nên dùng tam phân

| Sai lầm | Vấn đề | Cách thay bằng lập luận rõ |
| --- | --- | --- |
| “Đề hỏi cực tiểu nên tam phân” | Mục tiêu không bảo đảm hình dạng | Chứng minh đơn đáy hoặc tính lồi phù hợp |
| “Thấy đồ thị một đáy trên vài mẫu” | Mẫu không bao phủ miền | Phân tích biểu thức và giả thiết đầu vào |
| Cho phép đoạn phẳng tùy ý rồi giữ giữa khi bằng nhau | Có thể bỏ đáy ở ngoài | Nêu đủ điều kiện hoặc xử lý plateau riêng |
| Bỏ qua chi phí tính hàm | Tổng có thể lớn hơn nhiều logarithm | Nhân số lần gọi với chi phí một lần |
| Miền nguyên nhưng không quét đoạn cuối | Trung điểm làm tròn có thể bỏ hoặc kẹt ứng viên | Dừng khi đoạn ngắn rồi xét hết |
| In nhiều chữ số để chữa đánh giá thiếu chính xác | Thông tin tính sai không được khôi phục | Kiểm soát phép tính và điều kiện loại miền |
| Dùng tam phân dù có công thức tuyến tính | Tăng việc cài và số lần tính | So với công thức, đạo hàm hoặc predicate đơn điệu |
| Đạt giá trị đúng nhưng sai quy tắc hòa | Đầu ra vẫn chưa thỏa đề | Phân tích tọa độ cần trả và toàn bộ vùng tối ưu |

Không cần tìm một phương pháp dùng được cho mọi dạng. Chọn đúng phạm vi cho một kỹ thuật thường giúp lời giải ngắn hơn và dễ chứng minh hơn cố mở rộng một khuôn chưa đủ căn cứ.

## 18. Quy trình quyết định trước khi cài

Hãy trả lời lần lượt:

1. Đầu ra cần cực tiểu hay cực đại; cần giá trị, tọa độ hay mọi nghiệm?
2. Miền là đoạn thực hay tập số nguyên liên tiếp, có hữu hạn không?
3. Hàm có xác định và được tính đúng trên toàn miền không?
4. Tính đơn đỉnh hoặc đơn đáy đến từ đâu? Có thể chứng minh bằng khai triển, hiệu kề, tính lồi hoặc lập luận khác không?
5. Nếu hai giá trị thử bằng nhau, những vùng nào chắc chắn vẫn chứa nghiệm cần giữ?
6. Chi phí đánh giá hàm, số lượt và bộ nhớ có phù hợp giới hạn không?
7. Với số thực, tiêu chí sai số và sai số nội bộ được nối với điều kiện dừng thế nào?
8. Có cách trực tiếp, sắp xếp hoặc nhị phân đơn giản hơn không?

Một bản phân tích ngắn cho ví dụ:

```text
Mục tiêu: x nguyên nhỏ nhất đạt tổng bình phương nhỏ nhất.
Miền: 0..1000000.
Hình dạng: bậc hai lồi nghiêm ngặt trên thực; đáy nguyên tối đa hai điểm kề.
Hòa ở hai điểm thử: trung bình nằm giữa, giữ được các nghiệm nguyên gần nhất.
Đoạn cuối: duyệt tăng, chỉ cập nhật khi nhỏ hơn để giữ x nhỏ nhất.
Kiểu số: f(x) ≤ 10^17, dùng nguyên 64 bit trước khi nhân.
Chi phí tam phân: O(n log U).
Hướng đơn giản hơn: xét số nguyên gần trung bình, O(n).
```

Nếu một câu hỏi quan trọng chưa có lời đáp, chưa nên coi tam phân là lời giải đã được xác nhận. Có thể dùng nó như một hướng thử, nhưng cần tiếp tục tìm điều kiện hoặc phản ví dụ trước khi nộp.

## 19. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Giả thiết.** Với dãy giá trị `[5, 5, 5, 5, 5, 5, 0]`, hai điểm chỉ số 2 và 4 bằng nhau. Nếu giữ riêng đoạn giữa, nghiệm nào bị bỏ? Vì sao mô tả không tăng rồi không giảm theo nghĩa yếu chưa đủ cho nhánh này?

**Bài 2 — Loại miền.** Với một hàm giảm nghiêm ngặt đến vùng cực tiểu rồi tăng nghiêm ngặt, vì sao `f(m1) < f(m2)` cho phép bỏ vùng từ phía phải? Giá trị `m2` có thể còn là một cực tiểu khi đã có `m1` nhỏ hơn không?

**Bài 3 — Miền nguyên.** Vì sao nên dừng khi đoạn còn ít số nguyên rồi duyệt hết, thay vì sao chép nguyên điều kiện dừng của miền thực? Trên đoạn ngắn, hai điểm thử có thể trùng ở đâu?

**Bài 4 — Quy tắc hòa.** Một hàm có vùng tối ưu phẳng dài. Tam phân giữ được một phần vùng ấy và trả đúng giá trị nhỏ nhất. Có tự bảo đảm tọa độ tối ưu trái nhất không? Cần chứng minh thêm điều gì?

**Bài 5 — Ví dụ bậc hai.** Với tọa độ `[0, 1]`, những tọa độ nguyên nào đạt nhỏ nhất và giá trị là bao nhiêu? Nếu đề yêu cầu nhỏ nhất theo tọa độ, kết quả nào phải được in?

**Bài 6 — Kiểu số.** Với tối đa 100000 tọa độ trong `[0, 1000000]`, và x cùng miền, hãy tính cận cho một bình phương và cho tổng. Vì sao bình phương bằng `int` trước khi gán rộng có thể sai?

**Bài 7 — Độ phức tạp.** Mỗi `f(x)` cần `O(n)` thời gian, tam phân thực hiện logarithm số lượt theo độ dài miền nguyên U. Cận toàn phần là gì? Nếu phải đọc cả mảng đầu vào, có thể gọi chương trình là dưới tuyến tính theo n không?

**Bài 8 — Chọn phương pháp.** Với tổng `(x - a[i])²`, trung bình cộng cho biết vị trí cực tiểu thực. Có bắt buộc dùng tam phân vì hàm lồi không? Hãy nêu một cách giải nguyên có ít lần đánh giá hơn.

**Bài 9 — Số thực.** Khoảng tọa độ còn rất ngắn có tự chứng minh sai số giá trị hàm nhỏ hơn cùng ngưỡng không? Cần xét những mối liên hệ và nguồn sai số nào?

**Bài 10 — Nhiều đáy.** Trên dãy `[0, 10, 9, 8, 1]`, so hai điểm 1 và 3 rồi bỏ trái sẽ mất điều gì? Một vài mẫu chạy đúng có loại được nguy cơ này trên mọi dữ liệu không?

### Gợi ý tự đối chiếu

1. Bỏ chỉ số 6 có giá trị 0. Hai điểm bằng nhau có thể nằm trên đoạn phẳng chưa tối ưu, không cho biết đáy nằm giữa. Cần giả thiết mạnh hơn hoặc một cách xử lý khác có chứng minh.
2. Nếu đáy còn ở bên phải cả hai, hàm phải giảm từ m1 sang m2, mâu thuẫn. `m2` không tối ưu vì có giá trị nhỏ hơn tại m1. Giữ phần còn chứa vùng đáy là an toàn theo đúng giả thiết.
3. Chia nguyên có thể tạo điểm trùng hoặc cập nhật không thu hẹp. Duyệt hết đoạn ngắn kiểm tra rõ mọi ứng viên còn lại, không dựa vào một trung điểm làm tròn.
4. Không. Có thể đã loại phần đầu của plateau. Cần bảo đảm giữ tọa độ trái nhất hoặc tìm riêng biên của vùng tối ưu theo một tính chất phù hợp.
5. `x = 0` và `x = 1` cùng cho giá trị 1. Theo yêu cầu tọa độ nhỏ nhất, in `0 1`.
6. Một bình phương không vượt `10^12`, tổng không vượt `10^17`, vừa kiểu 64 bit có dấu. Phép nhân kiểu 32 bit có thể vượt phạm vi trước khi biến nhận rộng được gán.
7. `O(n log(U + 1))` cộng chi phí khác. Đọc tường minh n giá trị đã cần tuyến tính, nên không mô tả toàn chương trình là dưới tuyến tính theo n.
8. Không. Tính tổng và trung bình, xét các số nguyên gần trung bình trong miền, rồi so chính xác các ứng viên; thời gian O(n) và ít bước hơn.
9. Không. Cần nối sai số vị trí với độ biến thiên của hàm, đồng thời xét sai số đánh giá, so sánh, biểu diễn và định dạng đầu ra theo tiêu chí chấm.
10. Mất cực tiểu toàn cục ở chỉ số 0. Hàm có nhiều vùng thấp, không thỏa hình dạng yêu cầu. Mẫu hữu hạn không thay thế chứng minh trên miền hợp lệ.

Tìm kiếm tam phân có ích khi hình dạng hàm thật sự cho phép suy từ hai giá trị đến một miền có thể loại. Hãy kiểm tra kỹ các đoạn bằng nhau, quy tắc hòa, miền nguyên hay thực và chi phí đánh giá. Sau đó so với những cách đơn giản hơn để chọn một lời giải vừa có chứng minh, vừa phù hợp thời gian và bộ nhớ của bài.