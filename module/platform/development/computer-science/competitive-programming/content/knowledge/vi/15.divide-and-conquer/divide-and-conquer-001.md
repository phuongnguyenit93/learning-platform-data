# Phân rã bài toán, giải các phần và kết hợp kết quả

Chia để trị giải một bài toán bằng cách tách nó thành những bài toán con nhỏ hơn, giải các phần đó rồi kết hợp kết quả. Điểm khó thường không nằm ở việc gọi đệ quy, mà ở cách chọn phần cần giải và thông tin phải trả về để bước gộp không mất nghiệm.

Một phép chia tốt cần bảo đảm bài toán con tiến tới cơ sở, kết quả của các phần đủ để suy ra kết quả toàn cục, và tổng công việc phù hợp giới hạn. Chia làm hai không tự làm một thuật toán nhanh hơn; một bước gộp đắt hoặc các phần chồng lấn lớn có thể khiến lợi ích biến mất.

Bài học đi từ khung chia–giải–gộp tới một ví dụ hoàn chỉnh về tổng đoạn con lớn nhất, trong đó thiết kế thông tin trả về làm bước kết hợp giảm xuống thời gian hằng số.

## 1. Ba bước và một trường hợp cơ sở

Một lời giải chia để trị thường có dạng:

```text
solve(problem):
    nếu problem đủ nhỏ:
        trả lời trực tiếp

    chia problem thành các bài toán con nhỏ hơn
    giải từng bài toán con
    kết hợp các kết quả thành đáp án của problem
```

Bốn phần phải gắn với ý nghĩa bài toán:

| Phần | Câu hỏi cần trả lời |
|---|---|
| Cơ sở | Kích thước nhỏ nhất nào trả lời được trực tiếp? |
| Chia | Các phần có bao phủ đúng dữ liệu hoặc không gian nghiệm cần xử lý không? |
| Giải con | Mỗi lời gọi trả thông tin gì và có thể thay đổi dữ liệu nào? |
| Gộp | Vì sao các kết quả con đủ để tạo đáp án đúng, kể cả nghiệm đi qua nhiều phần? |

Chỉ có đệ quy không đồng nghĩa với chia để trị hiệu quả. Một hàm gọi lại cùng bài toán không tiến triển là lỗi dừng; một hàm gọi các trạng thái trùng nhiều lần có thể cần cách ghi nhớ hoặc mô hình khác.

## 2. Hợp đồng bài toán con phải đủ chính xác

Với mảng, một giao diện thuận tiện là đoạn nửa mở:

```text
solve(left,right) xử lý a[left..right)
```

Tiền điều kiện và hậu điều kiện cần rõ:

- `0 ≤ left ≤ right ≤ n` hay chỉ cho đoạn không rỗng?
- Hàm trả một số, một cấu hình hay một bản tóm tắt nhiều đại lượng?
- Hàm có sắp hoặc ghi đè đoạn đầu vào không?
- Kết quả tính theo vị trí ban đầu hay thứ tự sau thay đổi?

Ví dụ, một hàm merge sort có thể cam kết sau lời gọi, đoạn đầu vào được sắp. Một hàm tổng đoạn con có thể chỉ đọc dữ liệu và trả bản tóm tắt, giữ nguyên thứ tự.

Nếu bước gộp giả sử dữ liệu con đã sắp nhưng lời gọi con chỉ trả min, hợp đồng không đủ. Nếu bước sau còn cần mảng gốc nhưng hàm con đã thay đổi nó, phải có một thiết kế lưu trữ hoặc cách gọi khác.

### Chia đoạn nửa mở

Với độ dài ít nhất `2`:

```text
middle = left + (right - left)/2
Các phần: [left,middle), [middle,right)
```

Hai phần rời nhau và hợp đúng đoạn gốc. Mỗi phần ngắn hơn đoạn ban đầu, nên đệ quy tiến tới cơ sở.

Nếu độ dài bằng `1`, `middle` có thể bằng `left`; không xử lý cơ sở trước khi chia sẽ tạo một lời gọi giữ nguyên độ dài và không dừng.

## 3. Không phải mọi nghiệm nằm trọn trong một phần

Với một bài chỉ cần cực đại phần tử:

```text
max(toàn đoạn) = max(max(trái), max(phải))
```

Hai giá trị con đã đủ, vì mỗi phần tử thuộc đúng một phía.

Với bài tổng đoạn con lớn nhất, một đoạn tốt nhất có thể:

1. Nằm hoàn toàn trong nửa trái.
2. Nằm hoàn toàn trong nửa phải.
3. Bắt đầu ở trái và kết thúc ở phải.

Nếu chỉ lấy `max(answer_left,answer_right)`, loại thứ ba bị bỏ sót.

Ví dụ:

```text
[2,-1 | 3,4,-2]
```

Đáp án trái là `2`, phải là `7` từ `[3,4]`, nhưng đoạn `[2,-1,3,4]` có tổng `8`. Đó là một nghiệm đi qua biên chia.

Khi thiết kế phép gộp, hãy phân loại **mọi dạng nghiệm** theo quan hệ với phép chia. Một trường hợp đi qua biên thường cho biết lời gọi con cần trả thêm thông tin nào.

## 4. Ví dụ chính: tổng đoạn con lớn nhất không rỗng

### Đặc tả

Cho dãy:

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 10⁹
```

Tìm tổng lớn nhất của một đoạn con liên tiếp **không rỗng**. Chỉ cần in giá trị, không cần đầu mút.

Nếu mọi phần tử âm, vẫn phải chọn ít nhất một phần tử. Ví dụ `[-5,-2,-7]` có đáp án `-2`, không phải `0`.

### Cách gộp bằng quét biên

Một cách chia để trị cơ bản:

- Lấy đáp án tốt nhất trong mỗi nửa.
- Quét từ biên sang trái để tìm hậu tố tốt nhất của nửa trái.
- Quét từ biên sang phải để tìm tiền tố tốt nhất của nửa phải.
- Cộng hai giá trị biên để có đoạn tốt nhất đi qua biên.

Mỗi bước gộp cần `O(độ dài đoạn)`, dẫn đến tổng `O(n log n)` với phép chia cân bằng.

Có thể làm bước gộp rẻ hơn nếu lời gọi con không chỉ trả đáp án cuối mà trả sẵn các đại lượng biên này.

## 5. Bốn đại lượng đủ để kết hợp

Với một đoạn không rỗng, trả bản tóm tắt:

```text
sum:    tổng mọi phần tử của đoạn
prefix: tổng lớn nhất của một tiền tố không rỗng
suffix: tổng lớn nhất của một hậu tố không rỗng
best:   tổng lớn nhất của một đoạn con không rỗng
```

Một tiền tố không rỗng bắt đầu ở đầu trái và kết thúc ở một vị trí trong đoạn. Một hậu tố không rỗng kết thúc ở phần tử cuối và bắt đầu ở một vị trí trong đoạn.

Nếu hai đoạn kề nhau là `L` rồi `R`, bản tóm tắt của đoạn nối được tính:

```text
sum    = L.sum + R.sum
prefix = max(L.prefix, L.sum + R.prefix)
suffix = max(R.suffix, R.sum + L.suffix)
best   = max(L.best, R.best, L.suffix + R.prefix)
```

Thứ tự `L` rồi `R` có ý nghĩa. Một tiền tố có thể nằm trọn ở trái hoặc lấy hết trái rồi một tiền tố phải. Nó không thể lấy một hậu tố tùy ý của trái rồi bỏ phần đầu mà vẫn là tiền tố của đoạn nối.

### Vì sao cần sum?

Để một tiền tố đi sang nửa phải, nó phải chứa **toàn bộ** nửa trái, nên cần tổng trái, không chỉ tiền tố tốt nhất trái. Tương tự đối với hậu tố đi sang nửa trái.

Một bản tóm tắt quá ít thông tin có thể không cho phép kết hợp đúng. Thiết kế kiểu dữ liệu trả về là một phần của thuật toán, không chỉ một lựa chọn tổ chức mã.

## 6. Suy ra từng công thức gộp

### Tổng toàn đoạn

Hai phần rời nhau, nối tiếp nhau, nên tổng là tổng hai bên.

### Tiền tố tốt nhất

Một tiền tố không rỗng của đoạn nối thuộc một trong hai dạng:

- Kết thúc ở nửa trái: tốt nhất là `L.prefix`.
- Kết thúc ở nửa phải: phải lấy hết trái và một tiền tố không rỗng của phải, tốt nhất là `L.sum + R.prefix`.

Hai ứng viên đều đạt được, nên lấy max là đúng.

### Hậu tố tốt nhất

Tương tự, hoặc bắt đầu ở phải, hoặc gồm một hậu tố trái rồi toàn bộ phải. Công thức là:

```text
max(R.suffix, R.sum + L.suffix)
```

### Đoạn con tốt nhất

Ba loại theo vị trí với biên chia:

- Trọn trái: `L.best`.
- Trọn phải: `R.best`.
- Chạm cả hai phía: một hậu tố không rỗng trái nối một tiền tố không rỗng phải, tốt nhất là `L.suffix + R.prefix`.

Mọi đoạn hợp lệ thuộc một loại. Mỗi giá trị ứng viên có một đoạn cụ thể đạt được, nên công thức vừa không bỏ sót vừa không tạo một giá trị không thể hiện thực hóa.

Đây là cách chứng minh bước kết hợp. Không chỉ nói “lấy max của các đáp án” mà bỏ lý do danh sách ứng viên đã đầy đủ.

## 7. Tự gộp ví dụ

Với:

```text
[2,-1 | 3,4,-2]
```

Hai bản tóm tắt:

| Đại lượng | Trái `[2,-1]` | Phải `[3,4,-2]` |
|---|---:|---:|
| `sum` | 1 | 5 |
| `prefix` | 2 | 7 |
| `suffix` | 1 | 5 |
| `best` | 2 | 7 |

Gộp:

```text
sum    = 1 + 5 = 6
prefix = max(2,1 + 7) = 8
suffix = max(5,5 + 1) = 6
best   = max(2,7,1 + 7) = 8
```

Tiền tố tốt nhất là `[2,-1,3,4]`, tổng `8`. Hậu tố tốt nhất là cả dãy, tổng `6`. Đoạn tốt nhất đi qua biên có tổng `8`, lớn hơn đáp án riêng của hai nửa.

Bảng giúp kiểm tra không chỉ `best` mà cả những đại lượng trung gian. Một lỗi ở `prefix` hoặc `suffix` có thể chưa làm sai đáp án ngay tại một nút nhưng sẽ ảnh hưởng bước gộp phía trên.

## 8. Cài đặt C++17 hoàn chỉnh

Đầu vào gồm `n`, sau đó là `n` số nguyên theo giới hạn đã nêu. Mã chỉ đọc mảng, không sắp hoặc thay giá trị.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Summary {
    long long sum;
    long long prefix;
    long long suffix;
    long long best;
};

Summary combine(const Summary& left, const Summary& right) {
    Summary result;
    result.sum = left.sum + right.sum;
    result.prefix = max(left.prefix, left.sum + right.prefix);
    result.suffix = max(right.suffix, right.sum + left.suffix);
    result.best = max({left.best, right.best,
                       left.suffix + right.prefix});
    return result;
}

Summary solve(const vector<long long>& values, int left, int right) {
    if (right - left == 1) {
        long long value = values[left];
        return {value, value, value, value};
    }

    int middle = left + (right - left) / 2;
    Summary first = solve(values, left, middle);
    Summary second = solve(values, middle, right);
    return combine(first, second);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> values(n);
    for (long long& value : values) cin >> value;

    cout << solve(values, 0, n).best << '\n';
}
```

Ca tự đối chiếu:

```text
5
2 -1 3 4 -2
```

Đầu ra:

```text
8
```

Đây là ca minh họa để tự chạy, không phải báo cáo chương trình đã được thực thi hay chấm trực tuyến.

### Cơ sở giữ đúng yêu cầu không rỗng

Một đoạn chỉ có giá trị `value` có mọi đại lượng bằng chính giá trị đó, kể cả khi âm. Không khởi tạo `prefix`, `suffix`, `best` bằng `0`, vì điều đó cho phép lấy một phần rỗng không nằm trong đặc tả.

Hàm `solve` chỉ nhận đoạn không rỗng, phù hợp `n ≥ 1`. Nếu mở rộng API cho mảng rỗng, cần biểu diễn riêng “không có đoạn con không rỗng”, không gọi lại đệ quy trên `[0,0)` rồi mong cơ sở độ dài `1` xử lý được.

## 9. Chứng minh toàn thuật toán bằng quy nạp

Phát biểu mệnh đề:

> Với mọi đoạn không rỗng `[left,right)`, `solve` trả đúng cả bốn đại lượng đã định nghĩa cho đoạn đó.

**Cơ sở độ dài 1.** Đoạn chỉ có một phần tử. Tiền tố, hậu tố và đoạn con không rỗng duy nhất đều là nó; tổng cũng là nó. Giá trị trả về đúng.

**Giả thiết quy nạp.** Mọi đoạn nhỏ hơn độ dài đang xét được giải đúng.

**Bước quy nạp.** Với độ dài ít nhất `2`, hai nửa đều không rỗng và ngắn hơn. Hai lời gọi con trả đúng bản tóm tắt theo giả thiết. Các công thức `combine` đã được chứng minh từ phân loại tiền tố, hậu tố và đoạn con, nên bản tóm tắt của đoạn nối đúng.

Mỗi lời gọi con có độ dài nhỏ hơn, nên sau hữu hạn lần chia đạt cơ sở. Thuật toán dừng, và `best` của toàn mảng là đáp án yêu cầu.

Điều đáng chú ý là mệnh đề quy nạp phải bao cả bốn trường. Chỉ giả sử `best` của hai con đúng không cung cấp cơ sở để tin các tổng biên dùng trong phép gộp.

## 10. Phân tích thời gian từ công việc thật của bước gộp

Trong ví dụ đã tối ưu, mỗi nút nội bộ làm `O(1)` phép cộng và so sánh. Phép chia hai phần có kích thước gần bằng nhau:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + O(1)
```

Cây đệ quy có `n` lá, mỗi lá tương ứng một phần tử. Mỗi nút không phải lá có đúng hai con, nên có `n - 1` nút nội bộ. Tổng số nút là `2n - 1`, dẫn tới `O(n)` thời gian.

Cách gộp bằng quét biên trong phần đầu có cùng phép chia nhưng chi phí gộp `O(n)` tại nút gốc, và tổng theo từng mức là tuyến tính. Nó cần `O(n log n)` thời gian.

So sánh:

| Thiết kế | Thông tin trả về | Chi phí gộp đoạn dài `m` | Tổng thời gian |
|---|---|---:|---:|
| Quét biên mỗi lần | Đáp án con, dùng mảng để tính lại biên | `O(m)` | `O(n log n)` |
| Bản tóm tắt bốn trường | Tổng, tiền tố, hậu tố, đáp án | `O(1)` | `O(n)` |

Đây là tác dụng của lưu đúng thông tin cần thiết, không phải chỉ thay cú pháp đệ quy.

### Một số truy hồi khác

- Hai nửa và gộp tuyến tính như merge sort thường dẫn tới `O(n log n)`.
- Chỉ giải một nửa và làm công việc hằng số như tìm kiếm nhị phân thường dẫn tới `O(log n)`.
- Chia lệch còn `n - 1` và gộp tuyến tính có thể dẫn tới `O(n²)`.

Không kết luận “chia để trị là `O(n log n)`” mà bỏ số bài toán con, kích thước của chúng và công việc tại mỗi nút.

## 11. Bộ nhớ và kiểu số

Phép chia cân bằng có độ sâu `O(log n)`. Mỗi khung trong ví dụ chỉ giữ một số chỉ số và vài bản tóm tắt kích thước hằng số.

Vì các lời gọi được thực hiện rồi hoàn tất theo chuỗi trước khi gộp, bộ nhớ phụ cho lời gọi là `O(log n)`, không phải tổng kích thước của mọi nút trong cả cây tưởng tượng cùng tồn tại.

Mảng đầu vào dùng `O(n)` bộ nhớ, nên tổng dữ liệu chương trình vẫn tuyến tính. Không báo bộ nhớ toàn lời giải là `O(log n)` mà bỏ mảng đã đọc.

Mọi trường trong bản tóm tắt là tổng của một đoạn hoặc toàn phần con, trị tuyệt đối không vượt:

```text
n · 10⁹ ≤ 2·10¹⁴
```

Các tổng ghép cũng đại diện những phần rời nhau trong đoạn đang xét, nên nằm trong cận tương ứng. `long long` đủ, `int` 32 bit chưa đủ bảo đảm.

### Khi dùng cắt hoặc sao chép mảng con

Viết mỗi lời gọi tạo một bản sao hai nửa có thể thêm công việc và vùng nhớ tạm. Phải phân biệt:

- Tổng lượng dữ liệu được sao chép qua mọi lời gọi.
- Bộ nhớ đỉnh của các bản đang sống cùng lúc.

Không tự kết luận cả hai đều là `O(n log n)` hoặc cả hai đều là `O(log n)` chỉ từ số mức. Mã dùng các cặp chỉ số như ví dụ tránh sao chép mảng con, làm phụ thuộc bộ nhớ rõ hơn.

## 12. Dừng đúng ở độ dài nhỏ và các khoảng không cân bằng

Một lỗi phổ biến là dùng cơ sở `left == right` nhưng phần còn lại vẫn chia đoạn một phần tử theo nửa mở. Với `[left,left + 1)`, điểm giữa có thể bằng `left`; lời gọi phải giữ nguyên đoạn một phần tử và không tiến tới cơ sở đó.

Cơ sở cần khớp hợp đồng:

- Nếu đoạn rỗng và một phần tử đều đã trả lời được, có thể xử lý `right - left <= 1` theo ý nghĩa từng loại.
- Nếu hàm chỉ nhận đoạn không rỗng và kết quả đoạn rỗng không được định nghĩa, dùng cơ sở độ dài `1` và bảo đảm không tạo đoạn rỗng ở bước chia.

Với độ dài ít nhất `2`, cách chia giữa bảo đảm hai độ dài dương và nhỏ hơn độ dài hiện tại.

Độ sâu logarithm chỉ đúng khi thuật toán thật sự giữ được một dạng giảm kích thước theo tỉ lệ. Một bài chia theo giá trị dữ liệu có thể rất lệch trong trường hợp xấu nhất; cần phân tích quy tắc chia thật, không lấy hình cây cân bằng làm mặc định.

## 13. Bài toán con độc lập và bài toán con chồng lấn

Trong ví dụ mảng, hai phần dữ liệu rời nhau. Lời gọi trái và phải cùng đọc mảng, không ghi đè phần dữ liệu của nhau, rồi kết hợp bằng giá trị trả về.

Trong merge sort, hai lời gọi có thể sửa hai đoạn rời nhau, rồi bước gộp dùng một vùng đệm theo hợp đồng. Cần bảo đảm mọi ghi đè xảy ra sau khi dữ liệu tương ứng không còn được đọc theo ý nghĩa cũ.

Một công thức như Fibonacci gọi cả `f(n - 1)` và `f(n - 2)` có nhiều bài toán con trùng lặp. Viết đệ quy trực tiếp lặp lại cùng trạng thái rất nhiều lần; phép “chia” không tạo hai phần độc lập rời nhau như mảng.

Khi nhận ra nhiều đường dẫn tới cùng trạng thái, ghi nhớ hoặc quy hoạch động có thể tránh tính lại. Không áp một cận `O(log n)` chỉ vì mỗi lời gọi có một nhánh làm số nhỏ đi; toàn bộ cây lời gọi mới quyết định công việc.

Dù các bài toán con độc lập về mặt logic, một cài đặt tuần tự vẫn cần quản lý đúng vùng đệm, biến kết quả và bộ đếm. Sự độc lập trong chứng minh không cấp quyền dùng một biến tạm chung cho những giá trị còn phải giữ đồng thời.

## 14. Từ phép gộp tới truy vấn và cập nhật

Bản tóm tắt bốn trường mô tả một đoạn liên tiếp. Vì cách gộp trả đúng bản tóm tắt của hai đoạn kề nhau, nó có thể được dùng làm thông tin ở các nút của một cấu trúc chia đoạn để trả lời những truy vấn phù hợp.

Khi ghép nhiều đoạn theo một phép chia khác nhưng vẫn giữ đúng thứ tự trái rồi phải, kết quả tóm tắt của toàn đoạn phải giống nhau theo định nghĩa. Đây là cơ sở để ghép theo nhiều cách tổ chức.

Tuy nhiên, phép gộp không giao hoán theo nghĩa có thể đổi trái và phải tùy ý. `prefix` và `suffix` phụ thuộc thứ tự phần tử. Một cấu trúc truy vấn phải ghép các phần kết quả theo đúng vị trí, không chỉ gom chúng vào một tập.

Nếu cần biểu diễn một đoạn rỗng làm phần tử trung hòa trong một giao diện truy vấn, nên thiết kế riêng cờ hợp lệ hoặc các giá trị đặc biệt và công thức an toàn. Không tự dùng `{0,0,0,0}` như bản tóm tắt rỗng cho bài đoạn không rỗng: nó có thể khiến kết quả toàn âm bị thay bằng `0`.

Nếu bài chỉ cần một đáp án trên cả mảng, thuật toán tuyến tính chuyên biệt như quét một lần cũng có thể phù hợp và dùng ít bộ nhớ phụ hơn. Ví dụ chia để trị vẫn có giá trị vì làm rõ thông tin cần cho gộp và mở đường cho nhiều truy vấn, chứ không chứng minh mọi bài nên dùng đệ quy.

## 15. Kiểm thử từ hợp đồng và phân loại nghiệm

Với tổng đoạn con, dùng oracle trên dãy ngắn: duyệt mọi đầu trái, kéo đầu phải và cộng trực tiếp, lấy tổng lớn nhất của các đoạn không rỗng.

Các ca cần có:

| Dữ liệu | Đáp án | Điều muốn kiểm tra |
|---|---:|---|
| `[7]` | 7 | Cơ sở dương |
| `[-7]` | -7 | Không cho đoạn rỗng |
| `[-5,-2,-7]` | -2 | Toàn âm |
| `[2,-1,3,4,-2]` | 8 | Nghiệm đi qua biên chia |
| `[5,-100,2]` | 5 | Nghiệm nằm trọn một phía |
| `[0,0,0]` | 0 | Nhiều nghiệm hòa |
| `[10⁹,10⁹,10⁹]` | 3000000000 | Kiểu tổng |

Trên ca nhỏ có thể kiểm tra cả bốn đại lượng cho mọi đoạn con, không chỉ `best` toàn mảng. Một lỗi `suffix` có thể bị che trên ca mà đáp án tốt nhất luôn ở phía còn lại.

Có thể thử ghép ba phần kề nhau theo hai cách đặt ngoặc và xác nhận cùng bản tóm tắt, theo định nghĩa của nó. Nhưng một thuộc tính đại số đơn lẻ vẫn chưa thay oracle: một hàm tóm tắt sai có thể thỏa một số quan hệ mà không trả đúng dữ liệu.

Khi lỗi, lưu đoạn nhỏ nhất đang có bản tóm tắt sai, hai kết quả con và từng công thức gộp. Điều này giúp phân biệt lỗi cơ sở, phân đoạn và thiếu trường hợp đi qua biên.

## 16. Đọc kết quả chấm và khoanh vùng

Nếu Wrong Answer:

- Có nghiệm đi qua biên bị bỏ không?
- Bản tóm tắt con có đủ thông tin cho bước cha không?
- Công thức có dùng nhầm tiền tố với hậu tố không?
- Có cho phép phần rỗng dù đề yêu cầu không rỗng không?
- Thứ tự trái–phải có bị đổi khi gộp không?
- Tổng có bị tràn trước khi gán sang kiểu rộng không?

Nếu Runtime Error hoặc không kết thúc, kiểm tra cơ sở, đoạn rỗng ngoài hợp đồng, điểm giữa và độ dài con có giảm không. Nếu dữ liệu bị ghi hỏng, xem vùng đệm có chồng lên phần còn cần đọc không.

Nếu Time Limit Exceeded, kiểm tra bước gộp thật sự làm gì: quét đoạn, sắp lại, tìm kiếm lặp hay sao chép. Phân tích số phép toán trên cả cây lời gọi, không chỉ thân một hàm.

Tên kết quả là dấu hiệu ban đầu. Một ca nhỏ kèm hai bản tóm tắt con thường giúp tìm nguyên nhân nhanh hơn việc đổi công thức gộp thử từng dấu.

## 17. Bài tập tự luyện

### Bài 1 — Hợp đồng đoạn

Với hàm nhận `[left,right)` không rỗng, cơ sở độ dài `1` trả lời điều gì? Tại sao chỉ kiểm tra `left == right` rồi chia mọi đoạn còn lại có thể không dừng?

### Bài 2 — Thiếu nghiệm chéo

Với `[2,-1 | 3,4,-2]`, đáp án hai phía riêng là bao nhiêu? Đoạn nào chứng minh lấy max hai đáp án đó chưa đủ?

### Bài 3 — Thiếu tổng toàn phần

Vì sao tính tiền tố tốt nhất của đoạn nối cần `L.sum`, không chỉ `L.prefix` và `R.prefix`? Một tiền tố đi vào phải phải chứa phần nào của trái?

### Bài 4 — Giá trị âm

Nếu một lá có `value = -5`, tại sao trả `{value,0,0,0}` sai cho bài không rỗng? Đáp án đúng cho mảng một phần tử này là gì?

### Bài 5 — Thay đổi bước gộp

Hai lời gọi mỗi lần chia gần đôi. Một bản gộp quét `O(m)` phần tử của đoạn dài `m`, bản kia gộp bốn đại lượng `O(1)`. Tổng thời gian tương ứng là gì và phần nào của truy hồi đã đổi?

### Bài 6 — Bộ nhớ đang sống

Cây đệ quy có `O(n)` nút nhưng chiều sâu `O(log n)`, mỗi nút giữ dữ liệu hằng số và các con được xử lý lần lượt. Vì sao không phải mọi khung của toàn cây cùng nằm trên ngăn xếp?

### Bài 7 — Thứ tự khi gộp

Nếu một giao diện truy vấn thu được nhiều phần đoạn, vì sao không thể gộp chúng theo một thứ tự tùy ý chỉ vì trường `sum` dùng phép cộng?

## 18. Gợi ý tự đối chiếu

**Bài 1.** Một đoạn một phần tử có tổng, tiền tố, hậu tố và đoạn tốt nhất đều bằng phần tử đó. Nếu chỉ dừng ở độ dài `0`, việc chia đoạn dài `1` có thể tạo một con vẫn dài `1`, lặp mãi.

**Bài 2.** Trái tốt nhất `2`, phải tốt nhất `7`. Đoạn `[2,-1,3,4]` tổng `8` đi qua biên, nên không nằm trong hai đáp án riêng.

**Bài 3.** Nó phải lấy toàn bộ nửa trái trước khi đi vào phải. `L.prefix` có thể bỏ phần cuối trái, làm dãy ghép không còn là một tiền tố liên tiếp của toàn đoạn.

**Bài 4.** Các số `0` ngầm đưa phần rỗng vào tập ứng viên và làm `best` có thể thành `0`. Đáp án đúng phải là `-5`.

**Bài 5.** Gộp tuyến tính tạo `O(n log n)`, gộp hằng số tạo `O(n)` trong phép chia này. Hạng công việc ngoài các lời gọi con đổi từ `O(m)` sang `O(1)`.

**Bài 6.** Một lời gọi con hoàn tất rồi khung của nó được rời trước khi xử lý và gộp tiếp ở cha. Chỉ chuỗi lời gọi đang hoạt động cùng các giá trị cần giữ trên chuỗi đó tồn tại đồng thời.

**Bài 7.** Tiền tố và hậu tố phụ thuộc vị trí của từng phần trong dãy. Phép cộng tổng có tính giao hoán không làm cả bản tóm tắt mất ý nghĩa thứ tự trái–phải.

## 19. Danh sách tự kiểm tra trước khi nộp

1. Bài toán con có tiền điều kiện, hậu điều kiện và quyền thay đổi dữ liệu rõ không?
2. Các phần chia có bao phủ đúng và giảm kích thước tới cơ sở không?
3. Mọi dạng nghiệm, kể cả đi qua biên, đã được xét chưa?
4. Thông tin trả về có đủ cho mọi công thức gộp không?
5. Bước kết hợp có chứng minh không bỏ sót và mỗi ứng viên đều đạt được không?
6. Mệnh đề quy nạp có bao mọi trường mà bước cha sử dụng không?
7. Thời gian đã tính số con, kích thước con và công việc gộp thật chưa?
8. Bộ nhớ đỉnh có tính các bản sao, vùng đệm và chuỗi gọi đang sống không?
9. Kiểu số và trường hợp rỗng có đúng hợp đồng bài không?
10. Đã đối chiếu từng phần tóm tắt trên ca nhỏ, toàn âm và nghiệm qua biên chưa?

Chia để trị hiệu quả khi phép chia và thông tin gộp được thiết kế cùng nhau. Một bài toán con trả đúng những gì phần cha cần có thể biến việc tính lại tốn kém thành vài phép kết hợp, đồng thời làm chứng minh và gỡ lỗi rõ ràng hơn.