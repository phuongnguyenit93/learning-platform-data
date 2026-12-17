# Ứng dụng chia để trị trong đếm cặp và xử lý thứ tự

Nhiều bài đếm cặp đồng thời có hai yêu cầu: đối tượng thứ nhất phải xuất hiện trước đối tượng thứ hai, và các giá trị của chúng phải thỏa một bất đẳng thức. Sắp toàn bộ dữ liệu theo giá trị có thể làm mất thứ tự ban đầu; giữ nguyên thứ tự rồi thử mọi cặp lại có thể tốn `O(n²)`.

Chia để trị cho phép tách hai vai trò. Phép chia theo vị trí gốc bảo đảm mọi phần tử trái đứng trước mọi phần tử phải. Trong bước đếm chéo, thứ tự giá trị bên trong hai phần giúp gom nhiều cặp bằng hai con trỏ hoặc một cấu trúc hỗ trợ.

Bài học dùng bài đếm tổng đoạn nằm trong một khoảng làm ví dụ chính, sau đó khái quát cách chọn chiều chia, thứ tự trả về và luật xử lý dấu bằng.

## 1. Mẫu bài đếm cặp có thứ tự

Một yêu cầu thường có dạng:

```text
Đếm (i,j) sao cho i < j và relation(value[i],value[j]) đúng.
```

Ở một lần chia đoạn chỉ số thành trái và phải, mọi cặp `i < j` thuộc đúng một nhóm:

1. Cả hai ở trái.
2. Cả hai ở phải.
3. `i` ở trái, `j` ở phải.

Không có nhóm hợp lệ với `i` ở phải và `j` ở trái. Vì vậy:

```text
answer = answer_left + answer_right + answer_cross
```

Lời gọi con xử lý hai nhóm đầu. Phần thiết kế chính là đếm nhóm chéo nhanh hơn xét từng cặp.

Nếu hai nửa được trả về theo một thứ tự giá trị phù hợp, có thể tìm những dải đối tác hợp lệ hoặc đếm chúng theo nhóm. Sau đó gộp hai nửa để lời gọi cha cũng nhận cùng loại thứ tự.

Đây là lý do phép gộp vừa tạo một dữ liệu có thứ tự vừa tích lũy thông tin, thay vì chỉ thực hiện sắp xếp như một bước độc lập.

## 2. Thứ tự gốc và thứ tự giá trị phải được phân biệt

Giả sử các phần tử trong mỗi nửa đã được sắp theo giá trị. Chúng không còn theo vị trí cũ **bên trong nửa**, nhưng vẫn thuộc đúng tập chỉ số gốc của nửa đó.

Khi đếm chéo, mọi thành viên trái có chỉ số gốc nhỏ hơn mọi thành viên phải. Không cần biết thứ tự chính xác bên trong mỗi phía để xác nhận `i < j` cho các cặp chéo.

Những cặp có cả hai chỉ số trong cùng một phía đã được đệ quy xử lý trước khi thứ tự giá trị được dùng ở mức hiện tại.

### Vì sao không sắp toàn bộ ngay từ đầu?

Nếu toàn bộ dữ liệu bị trộn trước khi xác định các nhóm chỉ số, một giá trị nhỏ hơn không cho biết nó xuất hiện trước hay sau một giá trị khác. Bạn có thể đếm một cặp theo giá trị đúng nhưng hướng thời gian sai.

Kỹ thuật dựa trên một hợp đồng hai phần:

```text
Lời gọi xử lý đúng cặp trong một miền chỉ số gốc.
Khi trả về, các giá trị của miền đó đã sắp theo khóa phục vụ cha.
```

Cả hai phần phải có trong mệnh đề chứng minh.

## 3. Bài toán chính: đếm đoạn có tổng trong [lower,upper]

Cho dãy số nguyên:

```text
0 ≤ n ≤ 200000
|a[i]| ≤ 10⁹
-10¹⁵ ≤ lower ≤ upper ≤ 10¹⁵
```

Đếm số đoạn con liên tiếp **không rỗng** có tổng nằm trong đoạn đóng `[lower,upper]`. Dãy có thể chứa số âm, nên tổng không đơn điệu khi mở rộng hoặc thu hẹp đoạn.

Ví dụ:

```text
a = [-2,5,-1]
lower = -2
upper = 2
```

Các đoạn hợp lệ là:

```text
[-2]       có tổng -2
[-1]       có tổng -1
[-2,5,-1] có tổng 2
```

Đáp án bằng `3`.

Vét cạn mọi đầu trái, đầu phải rồi cộng dần cần `O(n²)` thời gian. Mục tiêu là đếm bằng tổng tiền tố và chia để trị trong `O(n log n)`.

## 4. Biến tổng đoạn thành hiệu của hai tiền tố

Định nghĩa:

```text
P[0] = 0
P[t] = a[0] + ... + a[t - 1], với 1 ≤ t ≤ n
```

Tổng đoạn nửa mở `[i,j)`, không rỗng, là:

```text
P[j] - P[i], với 0 ≤ i < j ≤ n
```

Bài toán tương đương đếm cặp tiền tố:

```text
i < j
lower ≤ P[j] - P[i] ≤ upper
```

Cần `n + 1` tiền tố. `P[0]` tạo những đoạn bắt đầu tại phần tử đầu; bỏ nó sẽ thiếu các đoạn đó.

Điều kiện `i < j` loại đoạn rỗng. Không được đếm `P[i] - P[i] = 0` như một đoạn hợp lệ chỉ vì ngưỡng có chứa `0`.

Với ví dụ:

```text
P = [0,-2,3,2]
```

Các cặp tương ứng ba đoạn là:

```text
(0,1): -2 - 0 = -2
(2,3):  2 - 3 = -1
(0,3):  2 - 0 = 2
```

Dãy tiền tố có thể tăng giảm, nên không thể tự dùng một cửa sổ cho tổng không âm hoặc tìm biên nhị phân trên thứ tự hiện tại chưa được sắp.

## 5. Chia theo vị trí tiền tố ban đầu

Hàm xử lý một miền vị trí tiền tố `[left,right)`, chia tại `middle`.

Cặp chéo có:

```text
i thuộc [left,middle)
j thuộc [middle,right)
```

nên tự thỏa chỉ số gốc `i < j`.

Sau hai lời gọi con, hai tập giá trị tiền tố được sắp không giảm. Với một giá trị trái `x`, cần các giá trị phải `y` thỏa:

```text
lower ≤ y - x ≤ upper
```

Tương đương:

```text
x + lower ≤ y ≤ x + upper
```

Trên dãy phải đã sắp, các giá trị hợp lệ tạo một đoạn liên tiếp. Có thể tìm hai biên và lấy hiệu chỉ số để biết số đối tác.

Giá trị bằng nhau vẫn là các tiền tố ở những vị trí khác nhau. Không loại trùng chúng bằng `unique`: mỗi vị trí tạo các đoạn riêng và phải được đếm với đúng số lần xuất hiện.

## 6. Hai biên đơn điệu cho các cặp chéo

Gọi `first_valid` và `after_valid` là hai vị trí trong nửa phải.

Với từng giá trị trái `x` theo thứ tự tăng:

```text
Tăng first_valid trong khi P[first_valid] - x < lower.
Tăng after_valid trong khi P[after_valid] - x ≤ upper.
Số cặp với x = after_valid - first_valid.
```

`first_valid` là biên đầu có hiệu ít nhất `lower`. `after_valid` là biên đầu có hiệu lớn hơn `upper`, tức đầu mút loại trừ.

Dấu so sánh khác nhau là cần thiết để tính cả hai biên của khoảng đóng:

- Bỏ những hiệu **nhỏ hơn** cận dưới.
- Đi qua những hiệu **không lớn hơn** cận trên.

### Vì sao không đặt lại hai con trỏ cho mỗi x?

Khi `x` tăng, cả `x + lower` và `x + upper` không giảm. Vị trí đầu đạt từng ngưỡng trong nửa phải không thể lùi.

Vì vậy mỗi con trỏ tăng nhiều nhất bằng độ dài nửa phải trên cả vòng xét nửa trái. Bước đếm chéo là tuyến tính theo tổng độ dài hai phần.

Nếu khởi tạo lại rồi quét từ đầu phải cho mỗi `x`, chi phí có thể trở thành tích hai kích thước và làm mất cận `O(n log n)` của toàn thuật toán.

### Khi không có giá trị hợp lệ

Hai biên có thể bằng nhau, đóng góp `0`. Chúng cũng có thể ở cuối nửa phải; không được giải tham chiếu đầu mút cuối sau khi vòng kiểm tra đã kết thúc.

Tiền điều kiện `lower ≤ upper` bảo đảm dải hợp lệ không có thứ tự ngược. Nếu giao diện cho khoảng rỗng `lower > upper`, cần xử lý trả `0` riêng trước khi dùng công thức hai biên.

## 7. Đếm trước khi trộn hai tập

Sau khi đếm chéo, trộn hai nửa đã sắp vào vùng đệm rồi chép lại đoạn hiện tại. Hàm cha sẽ nhận đoạn đã sắp theo giá trị.

Không trộn xong rồi dùng `middle` cũ để coi các giá trị trước `middle` vẫn là tập trái theo chỉ số gốc. Sau trộn, hai tập đã xen vào nhau theo giá trị; ranh giới nguồn gốc của lần chia hiện tại không còn nằm ở một chỉ số đơn giản như trước.

Thứ tự công việc đúng ở mỗi nút:

```text
Giải trái và phải
→ Đếm cặp có nguồn trái, đích phải
→ Trộn các giá trị để phục vụ mức cha
```

Nếu một bài cần trả đáp án riêng cho từng phần tử, hãy giữ thêm chỉ số gốc trong bản ghi. Với bài chỉ cần một tổng số cặp, việc các phần tử thuộc đúng hai tập ở thời điểm đếm đã đủ; không nhất thiết giữ một trường chỉ số cho từng giá trị trong mã chính.

## 8. Cài đặt C++17 hoàn chỉnh

Đầu vào gồm `n`, `lower`, `upper`, tiếp theo là `n` giá trị theo giới hạn đã nêu. In số đoạn hợp lệ.

```cpp
#include <iostream>
#include <vector>
using namespace std;

class RangeSumCounter {
private:
    vector<long long> prefix;
    vector<long long> buffer;
    long long lower;
    long long upper;

    long long solve(int left, int right) {
        if (right - left <= 1) return 0;

        int middle = left + (right - left) / 2;
        long long result = solve(left, middle);
        result += solve(middle, right);

        int first_valid = middle;
        int after_valid = middle;
        for (int i = left; i < middle; ++i) {
            while (first_valid < right
                   && prefix[first_valid] - prefix[i] < lower) {
                ++first_valid;
            }
            while (after_valid < right
                   && prefix[after_valid] - prefix[i] <= upper) {
                ++after_valid;
            }
            result += after_valid - first_valid;
        }

        int i = left;
        int j = middle;
        int out = left;
        while (i < middle && j < right) {
            if (prefix[i] <= prefix[j]) {
                buffer[out++] = prefix[i++];
            } else {
                buffer[out++] = prefix[j++];
            }
        }
        while (i < middle) buffer[out++] = prefix[i++];
        while (j < right) buffer[out++] = prefix[j++];
        for (int position = left; position < right; ++position) {
            prefix[position] = buffer[position];
        }
        return result;
    }

public:
    RangeSumCounter(const vector<long long>& values,
                    long long low, long long high)
        : prefix(values.size() + 1, 0),
          buffer(values.size() + 1),
          lower(low), upper(high) {
        for (int i = 0; i < static_cast<int>(values.size()); ++i) {
            prefix[i + 1] = prefix[i] + values[i];
        }
    }

    // One-shot operation: solve sorts the internal prefix array.
    long long count() {
        return solve(0, static_cast<int>(prefix.size()));
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long lower, upper;
    cin >> n >> lower >> upper;
    vector<long long> values(n);
    for (long long& value : values) cin >> value;

    RangeSumCounter counter(values, lower, upper);
    cout << counter.count() << '\n';
}
```

Ca tự đối chiếu:

```text
3 -2 2
-2 5 -1
```

Đầu ra:

```text
3
```

Đây là ca minh họa để người học tự chạy, không phải báo cáo đã thực thi.

### Hợp đồng một lần đếm

`solve` sắp mảng tiền tố nội bộ, nên `count()` trong mẫu là thao tác một lần cho một đối tượng mới. Gọi lại trên cùng đối tượng đã sắp không còn giữ thứ tự tiền tố gốc cần cho bài toán.

Nếu muốn một giao diện có thể gọi lặp độc lập, lưu bản tiền tố gốc hoặc xây lại trạng thái đúng trước mỗi lần đếm, rồi tính cả bộ nhớ hoặc thời gian đó. Không gọi hai lần để kiểm tra tính ổn định mà bỏ qua hợp đồng thay đổi dữ liệu đã công bố.

Mảng `values` ở ngoài không bị sửa, vì bộ đếm tự xây một bảng tiền tố riêng.

## 9. Chứng minh không bỏ sót và không đếm lặp

Mệnh đề cho mỗi lời gọi:

> Hàm trả đúng số cặp theo vị trí tiền tố gốc trong miền của nó, đồng thời sắp các giá trị thuộc miền đó không giảm.

**Cơ sở.** Miền có không hoặc một tiền tố không có hai vị trí khác nhau `i < j`, số cặp bằng `0`; dữ liệu đã sắp.

**Hai nhóm bên trong.** Theo giả thiết quy nạp, lời gọi trái và phải đếm đúng mọi cặp nằm trọn trong từng miền và trả hai nửa đã sắp.

**Nhóm chéo.** Mọi thành viên trái có vị trí gốc trước mọi thành viên phải. Với từng giá trị trái, hai con trỏ chọn đúng các giá trị phải có hiệu nằm trong khoảng đóng. Số lượng lấy bằng hiệu biên đúng bằng số đối tác của giá trị trái đó.

Mỗi cặp chéo có đúng một phần tử trái làm đối tượng đang xét nên được cộng đúng một lần. Không có cặp trong cùng nửa được tính thêm ở bước chéo.

Ba nhóm rời nhau và bao phủ mọi cặp vị trí gốc tăng trong đoạn, nên tổng đúng. Phép trộn sau đó giữ đủ các giá trị và số lần xuất hiện, sắp đúng để phục vụ cha.

Độ dài các con giảm, nên đệ quy dừng. Trên toàn bộ `n + 1` tiền tố, các cặp đếm đúng tương ứng một-một với các đoạn con không rỗng có tổng thuộc ngưỡng.

### Một cách nhìn qua biên chia đầu tiên

Với một cặp vị trí gốc bất kỳ, có đúng một nút trên cây đệ quy nơi hai vị trí lần đầu nằm ở hai con khác nhau. Cặp đó được xét chéo tại nút này, không ở nút thấp hơn vì không cùng miền con, và không bị đếm lại tại tổ tiên vì lúc đó nó nằm trong cùng một phía con đã xử lý.

Cách nhìn này giúp kiểm tra các bài đếm cặp chia để trị khác: xác định mỗi cặp có một “nơi chịu trách nhiệm” duy nhất.

## 10. Thời gian, bộ nhớ và kiểu số

Tại một đoạn dài `m`:

- Hai con trỏ cùng vòng nửa trái tốn `O(m)`.
- Trộn và chép lại tốn `O(m)`.
- Hai bài toán con gần bằng nhau.

Với `N = n + 1` tiền tố:

```text
T(N) = T(⌊N/2⌋) + T(⌈N/2⌉) + O(N)
```

Suy ra `O(N log N)` thời gian cho các kích thước không tầm thường, và hằng số cho cơ sở.

Bảng tiền tố và vùng đệm dùng `O(N)` bộ nhớ, chuỗi gọi `O(log N)`. Chương trình minh họa còn giữ mảng đầu vào `O(n)`; tổng vẫn `O(n)`, nhưng khi đo số byte cần tính mọi vùng cùng tồn tại.

Có thể xây tiền tố ngay lúc đọc để bỏ bản mảng đầu nếu không cần dùng lại, với giao diện phù hợp. Đây là tối ưu vòng đời dữ liệu, không đổi phép đếm.

### Số lượng đoạn

Tối đa có:

```text
n(n + 1)/2 = 20000100000 khi n = 200000
```

nên dùng kiểu đếm rộng. Trong C++, phép tính cận phải có toán hạng rộng từ đầu:

```cpp
long long maximum = 1LL * n * (n + 1) / 2;
```

### Giá trị tiền tố và hiệu

Trị tuyệt đối mỗi tiền tố không vượt `2·10¹⁴` theo miền. Một cận thô cho hiệu hai tiền tố cũng nằm trong `long long`. Các cận truy vấn tới `10¹⁵` vẫn nằm trong kiểu này.

Mã so trực tiếp hiệu thay vì tạo `prefix[i] + lower` hay `+ upper`; cả hai kiểu công thức đều cần kiểm tra trung gian. Nếu đổi miền đến gần giới hạn kiểu số, phép trừ hoặc cộng ngưỡng có thể tràn dù từng toán hạng riêng hợp lệ.

## 11. Vì sao sắp toàn bộ tiền tố trước rồi đếm sẽ sai?

Xét:

```text
a = [5,-5]
P theo thứ tự gốc = [0,5,0]
```

Đếm đoạn có tổng đúng `5`:

- Cặp tiền tố `(0,1)` tạo đoạn `[5]`, đúng.
- Cặp `(1,2)` tạo tổng `0 - 5 = -5`, không đúng.
- Cặp `(0,2)` tạo tổng `0`, không đúng.

Đáp án bằng `1`.

Nếu sắp toàn bộ tiền tố thành `[0,0,5]` rồi chỉ xét các cặp trước–sau theo vị trí mới, có hai cặp hiệu `5`. Một cặp dùng tiền tố `0` xuất hiện **sau** tiền tố `5` trong thời gian gốc, nên không đại diện một đoạn tổng `5`.

Chia để trị tránh điều này bằng cách chỉ sắp bên trong từng tập sau khi các cặp nội bộ đã được xử lý, và giữ quan hệ trái–phải theo vị trí gốc ở thời điểm đếm chéo.

Đây cũng là lời nhắc khi tối ưu: một mảng đã bị sắp nội bộ sau lần chạy không tự dùng lại được như đầu vào thứ tự gốc cho lần chạy tiếp theo.

## 12. Các quan hệ cặp khác dùng cùng khung

### Nghịch thế

Điều kiện:

```text
i < j và a[i] > a[j]
```

Hai nửa sắp tăng. Khi lấy một phần tử phải nhỏ hơn đầu trái trong bước trộn, mọi phần tử trái chưa lấy đều lớn hơn nó; có thể cộng số lượng của cả nhóm.

Trường hợp bằng nhau không phải nghịch thế theo định nghĩa nghiêm ngặt. Dấu so sánh trong bước trộn quyết định có đếm sai các cặp bằng nhau không.

### Cặp lớn hơn hai lần

Điều kiện:

```text
i < j và a[i] > 2·a[j]
```

Có thể dùng một biên trong nửa phải đã sắp để đếm các đối tác cho mỗi phần tử trái, rồi trộn. Không được giữ nguyên điều kiện của nghịch thế thường vì quan hệ đã đổi, nhất là khi có số âm.

Ví dụ `[-5,-3]` không có nghịch thế thường nhưng thỏa `-5 > 2·(-3)` cho cặp duy nhất.

Phép nhân `2·a[j]` cần kiểu đủ rộng theo miền dữ liệu. Chọn `2LL` chỉ giúp thực hiện phép nhân ở kiểu đó, không bảo đảm mọi giá trị gần giới hạn `long long` đều nhân đôi an toàn.

### Số đối tác cho từng vị trí

Nếu bài cần `answer[i]` riêng, bước gộp có thể tích lũy vào chỉ số gốc tương ứng. Lúc này bản ghi cần giữ danh tính, không chỉ giá trị.

Quy tắc hòa khi sắp phải phù hợp việc các phần tử bằng nhau được tính vào điều kiện `≤`, `<`, `≥` hay `>`. Không có một luật “luôn lấy trái trước” tự giải đúng mọi quan hệ cặp; phải nối nó với công thức đang đếm.

## 13. Khi có nhiều chiều thứ tự

Một bài có thể yêu cầu đồng thời:

```text
thời gian[i] < thời gian[j]
x[i] ≤ x[j]
y[i] ≤ y[j]
```

Một hướng tổng quát là:

1. Chia theo chiều cần bảo toàn như thời gian hoặc thứ tự thao tác.
2. Trong bước chéo, sắp/quét theo một chiều giá trị.
3. Dùng cấu trúc hỗ trợ để đếm theo chiều còn lại.

Đây là ý tưởng xuất hiện trong các phương pháp chia để trị ngoại tuyến như CDQ. Nó không có nghĩa bài ba chiều được giải chỉ bằng hai con trỏ của ví dụ một hiệu tiền tố. Cần mô tả rõ thứ tự trả về và cấu trúc đang giữ gì.

Các nghĩa vụ bổ sung thường gồm:

- Sự kiện cập nhật và truy vấn thuộc phía nào.
- Dấu bằng ở chiều chia có được tính không.
- Các nhóm có cùng khóa cần xử lý cùng lúc hay theo một thứ tự riêng.
- Dữ liệu tạm trong bước chéo phải được dọn hoặc hoàn tác trước bước khác.
- Đáp án riêng được trả về đúng chỉ số gốc.

Nếu chiều thời gian dùng dấu `<` nghiêm ngặt, chia đôi một nhóm có cùng thời gian mà không có xử lý riêng có thể đếm các cặp không được phép. Việc “ở bên trái trong mảng đã sắp” chỉ tương đương thời gian nhỏ hơn khi thứ tự và nhóm bằng nhau đã được thiết kế đúng.

Các mở rộng nhiều chiều nên bắt đầu từ một bản định nghĩa sự kiện và oracle nhỏ, không chỉ chép khuôn đệ quy của một bài khác.

## 14. Khi nào dùng công cụ khác thay chia để trị?

Với bài tổng đúng một giá trị `S`, có thể đếm tiền tố trước đó bằng `P[j] - S` qua bảng tần suất, tùy miền và cấu trúc phù hợp. Đó có thể là cách đơn giản hơn cho câu hỏi đúng bằng.

Với tổng trong một khoảng, có thể duyệt theo thời gian và dùng một cấu trúc đếm các tiền tố trước đó nằm trong một dải giá trị, chẳng hạn sau nén tọa độ. Cách đó cũng cần xử lý dấu biên và thứ tự cập nhật đúng.

Chia để trị có lợi khi:

- Có một phân hoạch cặp theo vị trí rõ ràng.
- Bước đếm chéo có thứ tự đơn điệu hoặc cấu trúc hỗ trợ hiệu quả.
- Đầu vào có thể xử lý theo lịch ngoại tuyến phù hợp.
- Muốn ghép việc sắp với việc đếm trong cùng một cây chia.

Không bắt buộc chọn nó nếu một phương án đơn giản hơn đã có cận tốt và dễ chứng minh. Ngược lại, không sắp toàn bộ để dùng hai con trỏ khi thứ tự gốc là một ràng buộc chưa được xử lý.

## 15. Oracle và bộ ca kiểm tra

Với dãy nhỏ, oracle duyệt mọi đoạn không rỗng, cộng dần rồi kiểm tra trực tiếp:

```python
def brute_range_sums(values, lower, upper):
    result = 0
    for left in range(len(values)):
        total = 0
        for right in range(left, len(values)):
            total += values[right]
            if lower <= total <= upper:
                result += 1
    return result
```

Mỗi đoạn có một cặp đầu mút và được xét đúng một lần. Cách này không dùng cùng phép sắp tiền tố, nên giúp phát hiện lỗi thứ tự ở bản nhanh.

Các ca cố định:

| Dãy | `[lower,upper]` | Đáp án | Điều kiểm tra |
|---|---|---:|---|
| `[]` | `[0,0]` | 0 | Không đếm đoạn rỗng |
| `[0]` | `[0,0]` | 1 | Hai tiền tố bằng nhau vẫn tạo một đoạn |
| `[0,0,0]` | `[0,0]` | 6 | Giá trị trùng, mọi đoạn hợp lệ |
| `[-2,5,-1]` | `[-2,2]` | 3 | Số âm, hai dấu biên |
| `[5,-5]` | `[5,5]` | 1 | Giữ thứ tự tiền tố gốc |
| `[1,2]` | `[1,3]` | 3 | Các tổng đúng hai biên được tính |
| `[2]` | `[3,4]` | 0 | Dải không có đối tác |
| `[10⁹,10⁹,10⁹]` | `[3000000000,3000000000]` | 1 | Tổng vượt 32 bit |

Với ngẫu nhiên, dùng dãy ngắn có cả âm, dương, không và miền giá trị nhỏ để tạo nhiều tiền tố trùng. Lưu seed cùng dữ liệu thực tế và truy vết nút đệ quy đầu tiên trả sai nếu bất đồng.

Trên miền nhỏ có thể kiểm tra cả hậu điều kiện đoạn được sắp và số cặp theo miền gốc. Một đoạn đã sắp đúng không tự xác nhận số đếm đúng; hai nghĩa vụ cần quan sát riêng.

## 16. Khoanh vùng lỗi ở bước đếm chéo

Khi số đếm lệch oracle, ghi:

```text
Miền vị trí gốc của nút
Hai danh sách giá trị con trước trộn
lower, upper
Giá trị trái đang xét
first_valid, after_valid
Các đối tác mà oracle xác nhận
```

Những lỗi thường gặp:

| Lỗi | Hậu quả |
|---|---|
| Dùng `< upper` thay `≤ upper` | Mất các tổng đúng cận trên |
| Dùng `≤ lower` trong vòng bỏ cận dưới | Mất các tổng đúng cận dưới |
| Loại tiền tố bằng nhau | Mất đoạn riêng theo chỉ số |
| Trộn trước khi đếm chéo | Mất ranh giới nguồn gốc của hai phía |
| Sắp mọi tiền tố trước từ đầu | Đếm cặp sai hướng thời gian |
| Quên `P[0]` | Mất đoạn bắt đầu ở đầu dãy |
| Đếm cặp cùng chỉ số | Thêm đoạn rỗng |
| Dùng `int` cho kết quả | Tràn số lượng trên ca lớn |
| Gọi lại đối tượng đã sắp nội bộ | Không còn cùng hợp đồng thứ tự gốc |

Nếu Time Limit Exceeded, kiểm tra có đặt lại hai con trỏ trong mỗi vòng trái hay không, có sắp lại từng nửa ở mọi lần đếm hoặc tạo các thao tác dịch đầu container đắt không.

Nếu Runtime Error, xem miền nửa mở, kích thước vùng đệm, điều kiện con trỏ trước truy cập và cơ sở. Kết quả chấm chỉ định hướng; một nút nhỏ với hai nửa rõ ràng giúp xác định chính xác dấu hoặc thời điểm sai.

## 17. Bài tập tự luyện

### Bài 1 — Chuyển thành cặp tiền tố

Với `[-2,5,-1]`, viết các tiền tố và ba cặp chỉ số tạo tổng nằm trong `[-2,2]`. Vì sao cần tiền tố rỗng?

### Bài 2 — Hai biên đóng

Với một giá trị trái `x`, hãy phát biểu `first_valid` và `after_valid`. Vì sao hai vòng dùng hai dấu `< lower` và `≤ upper` khác nhau?

### Bài 3 — Con trỏ không quay lại

Khi `x` tăng theo nửa trái đã sắp, vì sao cả hai biên hợp lệ trong nửa phải không thể giảm? Điều gì xảy ra với thời gian nếu quét lại từ đầu cho mỗi `x`?

### Bài 4 — Trộn quá sớm

Tại sao `middle` trước khi trộn xác định được tập tiền tố xuất hiện sớm và muộn, còn sau khi trộn nó không còn mang ý nghĩa đó?

### Bài 5 — Phần tử trùng

Với dãy `[0,0,0]`, có bao nhiêu đoạn tổng `0`? Nếu `unique` dãy tiền tố `[0,0,0,0]` thành `[0]`, thông tin nào đã bị mất?

### Bài 6 — Thứ tự toàn cục

Với `[5,-5]`, tại sao sắp tiền tố `[0,5,0]` thành `[0,0,5]` rồi đếm các hiệu `5` theo thứ tự mới tạo hai cặp thay vì đáp án một?

### Bài 7 — Trạng thái dùng lại

Vì sao `count()` của lớp minh họa được ghi là thao tác một lần? Muốn nhiều lần gọi cùng dữ liệu trả cùng kết quả, cần thay đổi vòng đời dữ liệu nội bộ thế nào?

## 18. Gợi ý tự đối chiếu

**Bài 1.** Tiền tố `[0,-2,3,2]`; các cặp `(0,1)`, `(2,3)`, `(0,3)` có hiệu `-2`, `-1`, `2`. Tiền tố `0` đầu tạo những đoạn bắt đầu tại phần tử đầu.

**Bài 2.** `first_valid` là đầu có hiệu ít nhất cận dưới, nên bỏ những hiệu nhỏ hơn nó. `after_valid` là đầu có hiệu lớn hơn cận trên, nên đi qua cả những hiệu bằng cận trên. Lấy hiệu chỉ số giữ đúng khoảng đóng.

**Bài 3.** Hai ngưỡng theo giá trị phải là `x+lower`, `x+upper`, đều không giảm khi `x` tăng. Quét lại có thể tạo chi phí bình phương ở một bước chéo thay vì tuyến tính.

**Bài 4.** Trước trộn, mỗi vùng giữ các phần tử của một miền chỉ số gốc liên tiếp. Sau trộn, giá trị hai phía đã xen nhau, nên vị trí mới trước/sau `middle` không còn chỉ nguồn thời gian ban đầu.

**Bài 5.** Có `3·4/2 = 6` đoạn. Mỗi tiền tố là một thời điểm khác nhau; loại trùng bỏ danh tính và số lần xuất hiện, làm mất các cặp vị trí khác nhau có cùng giá trị.

**Bài 6.** Tiền tố `0` cuối xuất hiện sau `5`; hiệu theo hướng gốc là `0-5=-5`, không phải `5`. Sắp toàn cục đảo vai trò trước–sau của cặp đó và tạo một cặp `5` giả.

**Bài 7.** Lần đầu sắp bảng tiền tố, làm mất thứ tự thời gian gốc cho lần chia tiếp theo. Cần giữ hoặc xây lại bản tiền tố gốc trước mỗi lần chạy độc lập, đồng thời tính chi phí bổ sung.

## 19. Danh sách tự kiểm tra trước khi nộp

1. Điều kiện cặp có tách rõ thứ tự gốc và quan hệ giá trị không?
2. Ba nhóm trong trái, trong phải, chéo có rời nhau và bao phủ đủ không?
3. Lời gọi con cam kết trả thứ tự gì để cha dùng?
4. Hai biên có đúng các dấu nghiêm ngặt hoặc không nghiêm ngặt theo đề không?
5. Tính đơn điệu của các con trỏ có được chứng minh không?
6. Việc đếm có xảy ra trước khi mất ranh giới hai phía không?
7. Các giá trị bằng nhau có giữ đúng số lần xuất hiện và danh tính cần thiết không?
8. Tiền tố rỗng, đoạn không rỗng và cặp cùng chỉ số có xử lý đúng không?
9. Kiểu số, vùng đệm và hợp đồng thay đổi dữ liệu có rõ ràng không?
10. Đã đối chiếu số đếm và thứ tự trả về trên ca nhỏ có âm, trùng và đúng cận chưa?

Chia để trị trong đếm cặp hiệu quả vì bảo toàn thứ tự gốc ở cấp phân chia và khai thác thứ tự giá trị ở cấp kết hợp. Khi mỗi cặp có một nơi được đếm duy nhất và mỗi bước gộp giữ đúng hợp đồng, nhiều bài xét cặp bình phương có thể được chuyển thành một chuỗi quét tuyến tính trên từng mức chia.