# Tìm kiếm trên miền số thực với yêu cầu sai số

Khi đáp án là thời gian, độ dài hoặc một ngưỡng thực, không thể luôn dừng ở “giá trị đúng đầu tiên” như trên một dãy số nguyên. Các số thực nằm dày trên trục số, còn máy tính chỉ biểu diễn được một tập hữu hạn các giá trị gần đúng.

Tìm kiếm nhị phân trên miền số thực vì vậy cần một hợp đồng sai số rõ ràng. Phải kiểm soát độ rộng khoảng còn lại, độ chính xác của hàm kiểm tra và việc làm tròn khi xuất kết quả. Một vòng lặp chạy nhiều lần không tự sửa được một predicate sai hoặc một phép tính mất chính xác.

Sau bài học, bạn cần có khả năng:

- Phân biệt tìm biên của một tính chất đơn điệu với tìm nghiệm bằng đổi dấu liên tục.
- Chọn số lần lặp từ độ rộng ban đầu và sai số cần đạt.
- Tránh cập nhật `±1` hoặc vòng lặp chờ hai cận bằng nhau trên miền thực.
- Nhận biết việc điểm giữa làm tròn về một đầu mút.
- Tách sai số tìm kiếm, sai số tính toán và sai số khi in.
- Tạo ca có đáp án biết trước và kiểm tra theo đúng công thức của đề.

## 1. Trước hết cần một biên có ý nghĩa

Giả sử `P(x)` đơn điệu theo hướng:

```text
sai ... sai | đúng ... đúng
```

Ta muốn tìm ngưỡng chuyển từ không thỏa sang thỏa, chẳng hạn thời gian nhỏ nhất để hoàn thành công việc. Một khoảng `[left,right]` phải bao biên cần tìm, với ý nghĩa phù hợp ở hai đầu.

Trong số thực, có trường hợp giá trị tại đúng biên không thuộc phía thỏa. Ví dụ, `P(x)` là `x > 2`: tập thỏa không có phần tử nhỏ nhất, nhưng có cận dưới là `2`.

Do đó cần phân biệt:

- Giá trị biên hoặc cận mà bài yêu cầu xấp xỉ.
- Một giá trị ứng viên bắt buộc phải khả thi.

Nếu đề chỉ chấm một số trong sai số cho phép, xấp xỉ biên có thể là mục tiêu. Nếu đề yêu cầu một nghiệm khả thi hoặc làm tròn xuống theo đơn vị cố định, chọn điểm trong khoảng cần tuân thủ yêu cầu đó.

### Hướng đúng rồi sai

Nếu ngưỡng càng lớn càng khó thỏa, tính chất có dạng:

```text
đúng ... đúng | sai ... sai
```

Khi tìm giới hạn lớn nhất khả thi, giữ đầu trái phía khả thi và đầu phải phía không khả thi theo hợp đồng đã chọn. Không dùng hướng cập nhật của bài tìm ngưỡng nhỏ nhất mà không đổi bất biến.

## 2. Đơn điệu và liên tục không phải cùng một điều kiện

Có hai mô hình thường dùng phép chia đôi:

### Tìm biên một predicate đơn điệu

Chỉ cần biết những giá trị phía nào thỏa tính chất. Hàm kiểm tra có thể có bước nhảy. Ví dụ, số đoạn dây cắt được có chứa phép lấy phần nguyên nhưng vẫn có tính đơn điệu theo độ dài đoạn.

### Chia đôi để tìm nghiệm của một hàm liên tục

Nếu `f(left)` và `f(right)` khác dấu và `f` liên tục trên đoạn, có ít nhất một nghiệm trong đoạn. Giữ một khoảng con có hai đầu khác dấu giúp bao một nghiệm. Không bắt buộc hàm phải đơn điệu nếu chỉ cần một nghiệm trong khoảng đó.

Điều kiện khác dấu mà thiếu liên tục chưa bảo đảm có nghiệm. Chẳng hạn một hàm nhảy từ `-1` sang `1` có thể không nhận giá trị `0` ở đâu cả.

Ngược lại, tính đơn điệu của câu hỏi khả thi không yêu cầu một công thức liên tục. Hãy xác định mô hình đang dùng để không viện dẫn nhầm định lý.

## 3. Sai số của khoảng tìm kiếm trong mô hình chính xác

Giả sử biên `x*` luôn nằm trong `[left,right]`, khoảng ban đầu rộng `W₀`. Nếu mỗi bước chia đôi chính xác, sau `K` bước:

```text
W_K = W₀ / 2ᴷ
```

Nếu trả một đầu mút của khoảng, độ lệch tới biên không vượt `W_K`. Nếu trả điểm giữa, độ lệch không vượt `W_K / 2`.

Để sai số tuyệt đối không vượt `ε` trong mô hình này:

```text
Trả đầu mút: K ≥ ceil(log₂(W₀ / ε))
Trả điểm giữa: K ≥ ceil(log₂(W₀ / (2ε)))
```

Nếu khoảng đã đủ nhỏ, không cần một số lần lặp âm; lấy ít nhất `0` bước theo cách tính đó.

Ví dụ, `W₀ = 10⁶`, `ε = 10⁻⁶`:

- Sau `40` bước, độ rộng khoảng không vượt khoảng `9.095 · 10⁻⁷`.
- Trong số học chính xác, trả bất kỳ đầu mút nào đã đủ ngưỡng tuyệt đối đó.
- Trả điểm giữa cần ít bước hơn theo cận nửa độ rộng.

Đây là cận toán học về quá trình thu hẹp. Trên máy, còn phải kiểm tra các phép tính và việc làm tròn có giữ đủ chính xác không.

## 4. Vì sao không dùng khung số nguyên nguyên xi?

Mã kiểu:

```text
nếu giữa không thỏa:
    left = middle + 1
```

bỏ qua cả một đoạn thực có độ dài `1`. Đáp án có thể nằm ngay trong đoạn vừa bỏ.

Trên miền thực, cập nhật thường là:

```text
left = middle
hoặc right = middle
```

Không có một “bước kế tiếp” cố định bằng `1` giữa hai số thực.

Điều kiện `while left < right` cũng chưa đủ để dừng. Trong mô hình thực chính xác, hai cận có thể mãi khác nhau dù khoảng thu hẹp. Trên máy, điểm giữa có thể làm tròn bằng đúng một đầu mút, khiến phép gán không thay đổi trạng thái.

Vì vậy thường chọn:

- Một số lần lặp đã được phân tích, kèm xử lý khi không còn điểm giữa mới.
- Hoặc điều kiện độ rộng theo sai số phù hợp, có thêm cơ chế dừng khi biểu diễn không tiến triển.

## 5. Hai cách dừng và ý nghĩa của chúng

### 5.1. Số vòng lặp cố định

```text
lặp K lần:
    middle = left + (right - left) / 2
    nếu middle bằng một đầu mút thì dừng
    cập nhật theo predicate
```

Ưu điểm là số lần gọi checker được chặn rõ. Chọn `K` dựa vào độ rộng ban đầu và sai số, không chỉ theo thói quen “mọi bài dùng 100 lần”.

Sau khi khoảng chạm mức phân giải của kiểu số, thêm vòng lặp không tạo thông tin mới. Kiểm tra điểm giữa không đổi làm giới hạn đó xuất hiện rõ ràng.

### 5.2. Dừng theo độ rộng

```text
trong khi right - left > tolerance:
    chia đôi và cập nhật
```

Cách này gắn trực tiếp với một ngưỡng sai số tuyệt đối. Nhưng nếu `tolerance` nhỏ hơn khoảng cách giữa các số biểu diễn được tại độ lớn đang xét, vòng lặp có thể không tiến triển mà vẫn chưa đạt điều kiện dừng.

Cần kiểm tra điểm giữa và có cận số bước hợp lý. Nếu dừng vì không còn số biểu diễn mới mà độ rộng vẫn lớn hơn yêu cầu, không được âm thầm coi là đã đạt sai số; cần xem lại kiểu số, cách biểu diễn hoặc thuật toán.

### 5.3. Sai số tương đối

Với giá trị lớn, yêu cầu tương đối có thể cho phép một độ lệch tuyệt đối lớn hơn. Gần `0`, chỉ dùng tương đối có thể không phù hợp hoặc cần quy tắc riêng.

Nếu đề dùng:

```text
|answer - reference|
    ≤ max(ε_abs, ε_rel · |reference|)
```

thì phải kiểm tra theo đúng công thức đó. Một tiêu chí dừng dựa trên độ lớn các cận có thể hữu ích để thiết kế, nhưng không tự đồng nghĩa với quy tắc checker nếu chưa có lập luận nối hai điều kiện.

## 6. Ba nguồn sai số phải được tách riêng

| Nguồn | Ví dụ | Cách cần xem xét |
|---|---|---|
| Khoảng tìm kiếm chưa đủ hẹp | Dừng quá sớm | Tính số vòng hoặc ngưỡng độ rộng |
| Biểu diễn và tính toán | Số thập phân không lưu chính xác, phép cộng hoặc nhân làm tròn | Miền giá trị, kiểu số, công thức và độ ổn định |
| Định dạng đầu ra | Chỉ in ba chữ số sau dấu thập phân | In đủ thông tin theo yêu cầu |

Một cách phân bổ thực hành là làm sai số thu hẹp và sai số xuất nhỏ hơn đáng kể ngưỡng chấm, để còn khoảng cho tính toán. Nhưng phải kiểm tra bài cụ thể; không có một hệ số dự phòng luôn đủ cho mọi công thức.

Tài liệu Python minh họa rằng nhiều số thập phân, như `0.1`, chỉ được lưu gần đúng trong biểu diễn nhị phân. In thêm chữ số cho thấy biểu diễn gần đúng chứ không biến nó thành giá trị thập phân chính xác. Cùng loại vấn đề xuất hiện ở các ngôn ngữ dùng số thực nhị phân. [Tài liệu về giới hạn số thực của Python](https://docs.python.org/3/tutorial/floatingpoint.html).

Không dùng việc so `0.1 + 0.2` với `0.3` làm lý do thêm một epsilon tùy ý vào mọi phép so. Mỗi epsilon có thể làm thay đổi ngưỡng mà predicate đang mô tả.

## 7. Ví dụ đầy đủ: xấp xỉ căn bậc hai không âm

### 7.1. Đặc tả

Cho một số thực hữu hạn `x`, với `0 ≤ x ≤ 10¹²`. Cần in một xấp xỉ của căn bậc hai không âm, sai số tuyệt đối không quá `10⁻⁶`.

Bài minh họa dùng tìm kiếm để học cách giữ biên; nếu chỉ cần căn bậc hai trong một bài thực tế, thư viện toán có thể đã cung cấp phép tính phù hợp và cần được đánh giá theo yêu cầu riêng.

Vì:

```text
0 ≤ sqrt(x) ≤ 10⁶
```

có thể chọn khoảng cố định `[0,10⁶]`.

Đặt:

```text
P(y): y² ≥ x, với y ≥ 0
```

Trên miền không âm, bình phương không giảm, nên `P` có hướng sai rồi đúng. Biên là `sqrt(x)`.

Nếu `middle² < x`, biên ở bên phải hoặc tại khoảng còn lại sau `middle`; tăng đầu trái. Nếu `middle² ≥ x`, giảm đầu phải về `middle`.

### 7.2. C++17

```cpp
#include <iomanip>
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long double x;
    cin >> x;

    if (x == 0) {
        cout << fixed << setprecision(10) << 0.0L << '\n';
        return 0;
    }

    long double left = 0.0L;
    long double right = 1000000.0L;

    for (int iteration = 0; iteration < 100; ++iteration) {
        long double middle = left + (right - left) / 2.0L;
        if (middle == left || middle == right) break;

        if (middle * middle < x) {
            left = middle;
        } else {
            right = middle;
        }
    }

    long double answer = left + (right - left) / 2.0L;
    cout << fixed << setprecision(10) << answer << '\n';
}
```

Số `100` lớn hơn số bước thu hẹp lý tưởng cần cho độ rộng và sai số của ví dụ. Nó không phải một bảo đảm tạo thêm `100` bit thông tin: vòng lặp có thể dừng khi kiểu số không còn biểu diễn một điểm giữa khác hai đầu.

Trong miền đã nêu, bình phương của các điểm đang xét không vượt `10¹²`, nên không có nguy cơ tràn độ lớn do phép bình phương trong các kiểu số thực thông dụng đang dùng. Khi đổi miền, phải kiểm tra lại điều đó.

`long double` được dùng để có khả năng chính xác cao hơn trên những môi trường hỗ trợ. Không giả định nó luôn có cùng mức chính xác hoặc luôn rộng hơn `double` trên mọi hệ thống. Cần kiểm tra môi trường thật và các ca biên theo sai số bài.

### 7.3. Python

```python
import sys


def approximate_sqrt(x):
    if x == 0.0:
        return 0.0

    left = 0.0
    right = 1_000_000.0
    for _ in range(100):
        middle = left + (right - left) / 2.0
        if middle == left or middle == right:
            break
        if middle * middle < x:
            left = middle
        else:
            right = middle
    return left + (right - left) / 2.0


x = float(sys.stdin.buffer.readline())
print(f"{approximate_sqrt(x):.10f}")
```

Các hàm giả sử đầu vào đúng miền và hữu hạn theo đặc tả. Không dùng `NaN` hoặc vô cực trong kiểm thử như thể chúng là một giá trị hợp lệ của bài này.

Trong môi trường số thực nhị phân thông dụng với độ chính xác kép, mức phân giải quanh kết quả lớn nhất `10⁶` nhỏ hơn nhiều `10⁻⁶`, nên miền minh họa có khoảng phù hợp để đáp ứng yêu cầu. Vẫn cần kiểm tra số học thực tế, không coi cận chia đôi của số học chính xác là một chứng minh máy đầy đủ bỏ qua mọi làm tròn.

## 8. Chứng minh ví dụ và giới hạn của lập luận số học

Trong mô hình số thực chính xác, giữ bất biến:

```text
left ≤ sqrt(x) ≤ right
```

Khoảng đầu thỏa vì `0 ≤ x ≤ 10¹²`. Trên miền không âm:

- `middle² < x` suy ra `middle < sqrt(x)`, nên cập nhật trái giữ biên.
- `middle² ≥ x` suy ra `middle ≥ sqrt(x)`, nên cập nhật phải giữ biên.

Sau mỗi bước, độ rộng chia đôi. Trả điểm giữa có sai số không vượt nửa độ rộng. Đó là chứng minh cho thuật toán lý tưởng.

Khi chuyển sang số thực máy, phép đọc `x`, tính bình phương và điểm giữa có thể làm tròn. Cần xác nhận độ chính xác của kiểu và công thức đủ cho miền cùng sai số yêu cầu. Với ví dụ này, miền bình phương hữu hạn, phép so đơn giản và mức sai số `10⁻⁶` cho phép dùng các kiểu thông dụng như các bản minh họa.

Một bài có miền lớn hơn hoặc yêu cầu sát mức phân giải cần phân tích sâu hơn, đổi công thức hoặc dùng biểu diễn chính xác cao hơn. Chạy thêm vòng lặp không tự khôi phục những bit mà phép toán đã không giữ.

### Chi phí

Mỗi bước ví dụ làm công việc hằng số, có nhiều nhất `100` bước, bộ nhớ phụ hằng số. Với một bài có checker `O(n)`, chi phí thực sẽ là số bước nhân `O(n)`, cộng phần đọc và tiền xử lý.

## 9. Sai số theo giá trị hàm không đồng nhất với sai số đáp án

Một điều kiện dừng có vẻ hợp lý là:

```text
|middle² - x| ≤ ε
```

Nhưng nó kiểm soát sai số của giá trị bình phương, không trực tiếp là sai số của căn bậc hai.

Ta có:

```text
|y² - r²| = |y - r| · |y + r|
```

với `r = sqrt(x)`. Hệ số `y + r` phụ thuộc miền.

Ví dụ `x = 0`, `y = 0.0005`:

```text
|y² - x| = 0.00000025 < 10⁻⁶
|y - sqrt(x)| = 0.0005 > 10⁻⁶
```

Dừng theo sai số hàm `10⁻⁶` có thể chấp nhận một đáp án không đạt sai số theo biến mà đề yêu cầu.

Độ rộng một khoảng thật sự bao đáp án cho một cận trực tiếp theo biến. Nếu muốn dùng residual của hàm, cần một liên hệ được chứng minh giữa residual và khoảng cách tới nghiệm, không chỉ dùng cùng một epsilon cho hai đại lượng khác đơn vị.

## 10. Ví dụ quyết định hình học: thời gian hai người có thể gặp

Hai người bắt đầu trên một trục tại `0` và `10`. Tốc độ tối đa lần lượt là `1` và `2` đơn vị mỗi đơn vị thời gian, được đi theo hai chiều và được đứng chờ.

Tại thời gian `T ≥ 0`, vùng có thể tới của họ là:

```text
[-T, T]
[10 - 2T, 10 + 2T]
```

Có thể gặp nếu hai khoảng giao nhau. Tăng thời gian chỉ mở rộng vùng có thể tới, nên predicate có hướng sai rồi đúng.

Điều kiện giao trong trường hợp này tương đương:

```text
T ≥ 10 - 2T
3T ≥ 10
```

Thời gian nhỏ nhất là `10/3`. Ví dụ này có đáp án phân số rõ ràng để tự kiểm tra một hàm tìm kiếm tổng quát.

Với nhiều người có vị trí `position[i]`, tốc độ không âm `speed[i]`, vùng tới được tại `T` là:

```text
[position[i] - speed[i]·T,
 position[i] + speed[i]·T]
```

Tồn tại điểm gặp chung nếu:

```text
max các đầu trái ≤ min các đầu phải
```

Phải kiểm tra có một cận trên khả thi. Nếu có những người không thể di chuyển ở các vị trí khác nhau, có thể không tồn tại thời gian gặp; vòng tìm kiếm giả định đáp án tồn tại không tự xử lý được trường hợp đó.

Khi tính các đầu mút, cần xét độ lớn phép nhân và hiện tượng triệt tiêu khi trừ các số lớn gần nhau. Độ rộng khoảng `T` chưa đủ nếu checker về giao khoảng đã tính không chính xác ở mức mà bài yêu cầu.

## 11. Predicate có phần nguyên: cần kiểm soát cả biên số học

Một bài cắt dây có thể định nghĩa số đoạn dài `L > 0` tạo được là:

```text
pieces(L) = tổng floor(length[i] / L)
```

Khi `L` tăng, từng thương không tăng, nên predicate `pieces(L) >= required` có hướng đúng rồi sai trong mô hình chính xác. Hàm có bước nhảy nhưng vẫn dùng được tìm biên theo tính đơn điệu.

Các điểm dễ sai:

- Gọi checker tại `L = 0` làm phép chia không hợp lệ.
- Lấy phần nguyên của một thương bị làm tròn sát số nguyên có thể đổi quyết định ở biên.
- Chuyển một thương rất lớn sang kiểu đếm hẹp có thể vượt miền.
- Cộng số đoạn tới rất lớn dù chỉ cần biết đã đạt `required`.
- Tự cộng một epsilon vào thương làm đổi ranh giới của phép lấy phần nguyên.

Có thể dừng đếm khi đã chứng minh đủ số đoạn và giới hạn bộ đếm theo mục tiêu, nhưng cách thực hiện phải kiểm tra cả phép chuyển kiểu trước khi nó vượt miền.

Nếu đề yêu cầu độ dài theo một lưới thập phân cố định, chẳng hạn chỉ chọn bội của một đơn vị được quy định, có thể chuyển sang tìm kiếm số nguyên trên lưới đó khi thiết lập được phép so chính xác. Nếu đề chỉ cho phép sai số trên một đáp án thực bất kỳ, không tự giới hạn lên một lưới quá thô.

Phần này minh họa vì sao sai số của checker là một vấn đề riêng. Một cận `W₀/2ᴷ` không chữa được phép `floor` đã bị tính sai ở bước quyết định.

## 12. Chọn giá trị trả về theo mục tiêu

Trong tìm ngưỡng nhỏ nhất khả thi, một khung có thể giữ:

```text
left ở phía chưa khả thi
right ở phía khả thi
```

Nếu cần giữ tính khả thi về phía toán học, đầu phải là lựa chọn phù hợp hơn điểm giữa, miễn checker và xử lý số học thực sự giữ bất biến đó.

Trong tìm ngưỡng lớn nhất khả thi, đầu trái có thể là phía cần giữ.

Nếu chỉ cần xấp xỉ biên theo sai số hai phía, điểm giữa cho cận lý tưởng bằng nửa độ rộng. Không gọi nó là nghiệm khả thi chỉ vì nó nằm trong khoảng bao.

Cuối cùng, làm tròn khi in có thể đẩy một đầu mút sang phía khác của biên. Nếu đề yêu cầu nghiêm ngặt tính khả thi, làm tròn xuống, làm tròn lên hoặc xuất một cấu hình đi kèm cần được thiết kế theo đúng hợp đồng. Không dựa vào câu “đã lấy đầu khả thi” rồi bỏ qua bước định dạng.

Với ví dụ căn bậc hai của bài, yêu cầu chỉ là sai số tuyệt đối, nên trả điểm giữa và in đủ chữ số là phù hợp mục tiêu minh họa.

## 13. In đủ chính xác và kiểm tra đúng công thức

C++:

```cpp
cout << fixed << setprecision(10) << answer << '\n';
```

Python:

```python
print(f"{answer:.10f}")
```

Đây là cách in `10` chữ số sau dấu thập phân. Không có nghĩa mọi bài đều cần hoặc chỉ cần đúng `10` chữ số đó.

Nếu chỉ do làm tròn tới `d` chữ số sau dấu thập phân, sai số xuất lý tưởng không vượt khoảng `0.5 · 10⁻ᵈ`. Cần để mức này nhỏ hơn phần sai số còn lại bạn dành cho xuất.

Với C++, `setprecision` không có `fixed` có ý nghĩa theo số chữ số có nghĩa ở chế độ mặc định, khác số chữ số sau dấu phẩy. Với một kết quả lớn, chọn nhầm chế độ có thể làm mất độ chính xác bạn đang kỳ vọng.

Không thêm dấu phân nhóm hàng nghìn, lời nhắc nhập hoặc dữ liệu gỡ lỗi vào kết quả. Nếu checker phân tích số, dùng biểu diễn được định dạng bài cho phép.

Trong bộ đối chiếu, không so chuỗi thập phân chính xác nếu đề cho sai số. Phân tích giá trị, kiểm tra nó thuộc miền hữu hạn được yêu cầu rồi áp đúng công thức sai số. Ngược lại, bài cần số nguyên chính xác không tự có quyền sai số chỉ vì bạn dùng một hàm so gần bằng.

## 14. Kiểm thử với các nhóm có ý nghĩa số học

Với ví dụ căn bậc hai:

| Đầu vào | Đáp án biết trước hoặc cách đối chiếu |
|---:|---|
| 0 | 0 |
| 1 | 1 |
| 0.25 | 0.5 |
| 4 | 2 |
| 2 | Đối chiếu bằng một giá trị tham chiếu đủ chính xác |
| 10¹² | 10⁶ |
| Số dương rất nhỏ trong miền | Kiểm tra sai số theo biến gần 0 |
| Giá trị gần một bình phương | Kiểm tra cách quyết định sát biên |

Một thư viện căn bậc hai có thể là đối chứng thực dụng trên các ca thông thường, nhưng nó cũng là phép tính số thực hữu hạn. Với yêu cầu chặt hoặc kiểm tra sát ngưỡng, cần một tham chiếu có độ chính xác phù hợp hoặc các ca cấu trúc biết đáp án.

Với bài gặp nhau, ca hai người trong phần trước có đáp án `10/3`. Ca hai người ở cùng vị trí có đáp án `0`; ca hai người không di chuyển ở hai vị trí khác nhau kiểm tra nhánh không có nghiệm nếu đặc tả cho phép.

Với mọi bài:

- Thử cả gần `0` và độ lớn lớn nhất.
- Gọi checker tại các ngưỡng tăng dần để kiểm tra dạng đơn điệu trên ca nhỏ.
- Gọi lại một ngưỡng sau các ngưỡng khác để tìm trạng thái còn sót.
- So với oracle hoặc công thức trên miền đơn giản để kiểm tra đúng điểm chuyển, không chỉ dạng đơn điệu.
- Giữ đầu vào, kết quả thực nhận, tham chiếu và công thức sai số khi có bất đồng.

Không ghi nhận đạt sai số hoặc Accepted nếu chưa thực hiện phép đối chiếu hoặc nộp thật tương ứng.

## 15. Khoanh vùng khi hệ thống chấm báo sai

Nếu Wrong Answer ở bài số thực, hãy kiểm tra theo lớp:

1. Predicate có đúng đặc tả và thực sự đơn điệu trên miền không?
2. Hai cận có bao đáp án và có tồn tại nghiệm như giả định không?
3. Hướng cập nhật có đúng phía khả thi không?
4. Số bước hoặc điều kiện dừng có đủ cho độ rộng ban đầu không?
5. Có phép chia gần `0`, tràn độ lớn, `NaN` hoặc phép lấy phần nguyên sát biên không?
6. Định dạng có đủ chữ số theo công thức sai số của đề không?
7. Bộ đối chiếu có đang dùng một epsilon khác đề không?

Nếu vòng lặp không kết thúc, kiểm tra `middle == left` hoặc `middle == right`, cùng các giá trị không hữu hạn. Không chỉ giảm epsilon thêm nhiều bậc vì điều đó có thể làm vấn đề dừng nặng hơn.

Nếu Time Limit Exceeded dù số bước nhỏ, tính chi phí mỗi checker. `100` lần một checker `O(n²)` vẫn có thể quá lớn; đọc hoặc sao chép dữ liệu lại ở từng lần thử cũng là chi phí cần tính.

## 16. Bài tập tự luyện

### Bài 1 — Cận số bước

Khoảng đầu rộng `10⁶`, muốn sai số tuyệt đối không quá `10⁻⁶`. Trong số học chính xác, sau `40` lần chia đôi, độ rộng còn khoảng bao nhiêu? Nếu trả điểm giữa, sai số tối đa theo khoảng là bao nhiêu?

### Bài 2 — Cập nhật số nguyên

Tại sao `left = middle + 1` không phù hợp với đáp án thực? Hãy dùng một đáp án nằm giữa `middle` và `middle + 1` để giải thích phần bị bỏ.

### Bài 3 — Điểm giữa không đổi

Vì sao điều kiện `right - left > 1e-30` có thể vẫn đúng dù `middle` làm tròn về `left`? Tăng số vòng lặp có tạo thêm độ chính xác trong tình huống đó không?

### Bài 4 — Sai số residual

Với `x = 0`, `y = 0.0005`, tính `|y² - x|` và `|y - sqrt(x)|`. Hai điều kiện cùng dùng epsilon `10⁻⁶` có tương đương không?

### Bài 5 — Đơn điệu nhưng không liên tục

Vì sao `floor(length/L)` có thể tạo một predicate đơn điệu theo `L > 0` dù có bước nhảy? Điều đó có bắt buộc phải dùng định lý về hàm liên tục đổi dấu không?

### Bài 6 — Điểm trả về

Trong bài tối thiểu hóa một thời gian khả thi, nếu đầu phải luôn là phía khả thi, vì sao có thể cần trả đầu phải thay vì điểm giữa? Làm tròn khi in còn có thể tác động gì nếu bài đòi tính khả thi nghiêm ngặt?

### Bài 7 — Đổi miền giá trị

Bạn mở rộng ví dụ căn bậc hai tới những số rất gần giới hạn độ lớn của kiểu số. Vì sao `middle * middle` và cận sai số theo số vòng cũ cần được xem lại?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Độ rộng là `10⁶ / 2⁴⁰`, khoảng `9.095 · 10⁻⁷`. Điểm giữa có sai số theo khoảng không vượt khoảng `4.548 · 10⁻⁷`. Đây chưa tính sai số của phép tính máy.

**Bài 2.** Nếu đáp án là `middle + 0.2`, cập nhật thêm `1` loại bỏ chính đáp án dù nó lớn hơn `middle`. Trên miền thực phải giữ biên bằng điểm giữa theo hướng chứng minh, rồi dừng bằng sai số hoặc số bước.

**Bài 3.** Khoảng cách giữa các số biểu diễn được tại độ lớn đang xét có thể lớn hơn ngưỡng mong muốn. Điểm giữa không tạo giá trị mới nên cập nhật không thu hẹp. Cần xem kiểu số hoặc phương pháp; lặp cùng trạng thái không thêm thông tin.

**Bài 4.** Sai số bình phương là `2.5 · 10⁻⁷`, nhỏ hơn `10⁻⁶`; sai số theo căn là `5 · 10⁻⁴`, lớn hơn `10⁻⁶`. Hai đại lượng không dùng chung một ngưỡng mà tự tương đương.

**Bài 5.** Tăng mẫu số dương làm thương không tăng, nên phần nguyên không tăng. Tính đơn điệu của câu hỏi khả thi đủ cho tìm biên; không cần giả sử hàm đếm liên tục.

**Bài 6.** Điểm giữa có thể nằm ở phía chưa khả thi dù gần biên. Đầu phải phù hợp hơn nếu bất biến được giữ, nhưng định dạng có thể làm tròn nó qua biên; cần tuân thủ cả yêu cầu đầu ra cụ thể.

**Bài 7.** Bình phương có thể vượt miền biểu diễn hoặc mất độ chính xác phù hợp. Độ rộng đầu mới thay số bước cần và mức phân giải ở kết quả lớn cũng khác. Không suy rộng bảo đảm từ miền cũ mà không phân tích lại.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Mục tiêu là xấp xỉ biên, tìm nghiệm của hàm hay xuất một giá trị khả thi?
2. Đơn điệu hoặc liên tục đã được dùng đúng vai trò và có chứng minh chưa?
3. Các cận ban đầu có ý nghĩa rõ và bao đáp án cần tìm không?
4. Hướng cập nhật có giữ bất biến và không dùng bước `±1` của số nguyên không?
5. Số vòng hoặc ngưỡng dừng có được chọn từ độ rộng cùng yêu cầu sai số không?
6. Có xử lý trường hợp điểm giữa không khác đầu mút không?
7. Miền phép nhân, phép chia, tổng và phần nguyên trong checker có an toàn không?
8. Sai số tìm kiếm, tính toán và định dạng có được xem xét riêng không?
9. Điểm trả về và cách làm tròn có đáp ứng đúng hợp đồng đầu ra không?
10. Bộ kiểm thử có dùng đúng công thức sai số trên các ca gần `0`, lớn nhất và sát biên không?

Tìm kiếm trên miền thực cần một khoảng bao đúng và một kế hoạch sai số phù hợp. Khi kiểm soát được cả predicate, độ rộng, biểu diễn và cách xuất, bạn có thể giải thích vì sao kết quả đủ chính xác thay vì chỉ dựa vào một số vòng lặp quen thuộc.