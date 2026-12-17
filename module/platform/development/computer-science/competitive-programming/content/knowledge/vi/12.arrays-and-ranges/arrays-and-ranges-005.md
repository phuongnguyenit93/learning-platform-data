# Đếm đoạn con bằng tổng tiền tố và cấu trúc tra cứu

Tổng tiền tố không chỉ giúp tính tổng một đoạn đã biết. Nó còn biến điều kiện về tổng đoạn thành một quan hệ giữa **hai tổng tiền tố**, từ đó có thể đếm nhiều đoạn mà không liệt kê từng cặp đầu mút.

Với yêu cầu tổng đúng bằng K, quan hệ ấy là một phép tra khóa bằng nhau. Mỗi khi xử lý một đầu phải, ta đếm xem đã có bao nhiêu tiền tố trước đó có giá trị cần ghép. Tần suất là yếu tố quyết định: nhiều tiền tố bằng nhau có thể tạo nhiều đoạn khác nhau.

Bài học trình bày công thức, bất biến của cấu trúc tra cứu và cách cài đặt C++17. Bạn sẽ xử lý số âm, số 0, tiền tố rỗng, kiểu số và những lỗi làm đếm trùng hoặc đếm thiếu. Phần mở rộng phân biệt tra bằng nhau với tra theo khoảng để chọn cấu trúc đúng cho bài.

## 1. Bài toán xuyên suốt

### 1.1. Hợp đồng đầy đủ

Cho dãy n số nguyên và số nguyên K. Đếm số đoạn liên tiếp **không rỗng** có tổng đúng bằng K.

Hai đoạn khác nhau nếu cặp chỉ số đầu, cuối khác nhau, kể cả khi các giá trị trong chúng giống nhau.

Dữ kiện minh họa:

```text
1 ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
−10¹⁴ ≤ K ≤ 10¹⁴
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, K rồi n phần tử. Đầu ra chỉ là một số nguyên: số đoạn. Nếu không có đoạn phù hợp, in 0. Không yêu cầu in đầu mút, không chỉ đếm các dãy giá trị phân biệt và không tính đoạn rỗng.

Ca tự kiểm tra:

```text
Input
5 0
1 -1 0 2 -2
```

Hãy liệt kê các đoạn có tổng 0 trước khi đọc phần đối chiếu. Ca có số âm, số 0 và nhiều tiền tố trùng, nên không thể chỉ kiểm tra bằng một trực giác tổng luôn tăng.

### 1.2. Đáp án tự đối chiếu

Có sáu đoạn, dùng chỉ số từ 1:

| Đầu mút | Các giá trị | Tổng |
|---|---|---:|
| `(1,2)` | `1,−1` | 0 |
| `(1,3)` | `1,−1,0` | 0 |
| `(1,5)` | `1,−1,0,2,−2` | 0 |
| `(3,3)` | `0` | 0 |
| `(3,5)` | `0,2,−2` | 0 |
| `(4,5)` | `2,−2` | 0 |

Đầu ra:

```text
6
```

Các đoạn có thể chồng lấn. Một phần tử 0 là một đoạn không rỗng hợp lệ, khác với việc không chọn phần tử nào.

## 2. Chuyển điều kiện tổng đoạn thành một phép tra

### 2.1. Định nghĩa tiền tố

Đặt:

```text
P[0] = 0
P[j] = a[1]+a[2]+...+a[j], với 1≤j≤n.
```

Tổng đoạn từ l tới r, tính cả hai đầu:

```text
sum(l,r) = P[r]−P[l−1].
```

Điều kiện sum(l,r)=K tương đương:

```text
P[l−1] = P[r]−K.
```

Khi cố định r, vế phải đã biết. Cần đếm số chỉ số tiền tố i=l−1 thỏa:

```text
0≤i<r
P[i]=P[r]−K.
```

Đây là phép tra tần suất của một giá trị trong các tiền tố **đã xuất hiện trước r**.

### 2.2. Mỗi cặp tiền tố biểu diễn đúng một đoạn

Một đoạn không rỗng `[l,r]` tương ứng cặp `(i,r)` với i=l−1<r. Ngược lại, mỗi cặp chỉ số tiền tố 0≤i<r≤n tạo đúng đoạn `[i+1,r]` không rỗng.

Hai chỉ số i khác nhau tạo hai đầu trái khác nhau. Dù P[i] bằng nhau, các đoạn vẫn khác nhau và phải được đếm riêng.

Việc chuyển sang tổng tiền tố không bỏ ý nghĩa vị trí. Nó chỉ làm điều kiện tổng trở thành quan hệ bằng nhau giữa hai giá trị; thứ tự i<r vẫn phải được bảo toàn.

### 2.3. Vì sao có P[0]?

Những đoạn bắt đầu ở vị trí 1 có l−1=0. Nếu không đưa P[0]=0 vào tập tiền tố trước khi đọc phần tử đầu, bạn bỏ mất các đoạn ấy.

P[0] là một tiền tố rỗng, không phải một đoạn được đếm. Nó chỉ đóng vai trò đầu mút trái trong cặp với một tiền tố có chỉ số dương.

Đừng tránh việc đếm đoạn rỗng bằng cách bỏ P[0]. Cách tránh đúng là chỉ ghép với các chỉ số trước, không ghép tiền tố hiện tại với chính nó.

## 3. Bất biến của bảng tần suất

### 3.1. Ý nghĩa chính xác trước mỗi phần tử

Trước khi xử lý vị trí r:

```text
frequency[x] = số chỉ số i thuộc 0..r−1 có P[i]=x.
answer = số đoạn phù hợp có đầu phải nhỏ hơn r.
```

Khởi tạo:

```text
prefix=0
frequency[0]=1
answer=0.
```

Khi nhận a[r]:

```text
prefix += a[r]
answer += frequency[prefix−K]
frequency[prefix] += 1.
```

Sau bước tra, mọi đoạn kết thúc tại r đã được cộng. Sau bước thêm, bảng chứa P[0..r], đúng cho vòng tiếp theo.

### 3.2. Tra trước, thêm sau

Nếu K=0 và thêm prefix hiện tại trước khi tra, nó tự được xem như một chỉ số trái đã có. Cặp `(r,r)` tạo đoạn từ r+1 tới r, tức đoạn rỗng không thuộc đề.

Với n=1, a=[5], K=0:

- Thuật toán đúng chỉ thấy tiền tố trước là 0; không có tiền tố 5 trước đó, nên đáp án 0.
- Nếu thêm P[1]=5 trước, tra tần suất 5 thấy ít nhất chính nó và có thể đếm thừa một đoạn.

Thứ tự tra rồi thêm là một phần của chứng minh, không chỉ thói quen viết mã. Nó giữ điều kiện i<r mà không cần lưu mọi chỉ số trong mỗi khóa.

### 3.3. Tần suất không thể thay bằng cờ tồn tại

Với a=[0,0], K=0:

- Ở đầu phải 1, có một tiền tố 0 trước nó, tạo đoạn `(1,1)`.
- Ở đầu phải 2, có hai tiền tố 0 trước nó, tạo `(1,2)` và `(2,2)`.

Tổng là 3. Một set chỉ biết giá trị 0 đã tồn tại nhưng không biết có bao nhiêu lần, nên không đủ để cộng số đoạn ở mỗi bước.

Bạn có thể dùng set cho một bài chỉ hỏi tồn tại theo một thiết kế phù hợp, nhưng mục tiêu đếm yêu cầu lượng thông tin khác.

## 4. Truy vết ca chính theo đầu phải

Dãy `[1,−1,0,2,−2]` có tiền tố:

```text
P[0..5] = [0,1,0,0,2,0].
```

Với K=0, cần tra chính giá trị prefix hiện tại trong các tiền tố trước:

| r | a[r] | P[r] | P[r]−K | Tần suất cần tìm trước khi thêm P[r] | answer sau bước |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 1 | 1 | 0 | 0 |
| 2 | −1 | 0 | 0 | 1 | 1 |
| 3 | 0 | 0 | 0 | 2 | 3 |
| 4 | 2 | 2 | 2 | 0 | 3 |
| 5 | −2 | 0 | 0 | 3 | 6 |

Ở r=5, ba chỉ số tiền tố 0, 2, 3 có cùng giá trị 0. Chúng tạo ba đoạn `[1,5]`, `[3,5]`, `[4,5]`.

Bảng cho biết mỗi lượng được cộng có nguồn gốc nào. Nếu chương trình chỉ trả 3, hãy kiểm tra có đang chỉ cộng 1 cho mỗi giá trị tồn tại. Nếu trả 11, một khả năng cần xem là đã thêm tiền tố hiện tại trước khi tra và tạo thêm n đoạn rỗng.

Hai biểu hiện này là giả thuyết theo mã cụ thể, không phải quy tắc kết luận nguyên nhân chỉ từ một con số cuối.

## 5. Chứng minh tính đúng đắn

### 5.1. Mọi lượng cộng đều là một đoạn hợp lệ

Tại đầu phải r, mỗi tiền tố được tra có chỉ số i<r theo bất biến. Nếu P[i]=P[r]−K thì:

```text
P[r]−P[i]=K.
```

Đoạn `[i+1,r]` không rỗng, nằm trong dãy và có tổng K. Không có đối tượng ngoài yêu cầu được cộng.

### 5.2. Không bỏ sót một đoạn nào

Xét đoạn hợp lệ bất kỳ `[l,r]`. Trước khi xử lý r, tiền tố P[l−1] đã có trong bảng vì l−1<r. Điều kiện tổng K cho biết nó bằng P[r]−K, nên đoạn được tính ở bước tra của r.

Mỗi lần xuất hiện của cùng tiền tố được lưu trong tần suất, nên không mất các đầu trái khác nhau cùng tạo tổng K.

### 5.3. Không đếm trùng

Một đoạn xác định duy nhất cặp `(l−1,r)`. Nó chỉ được xét khi vòng duyệt tới đúng đầu phải r, và tần suất đếm mỗi chỉ số tiền tố trước đó đúng một lần.

Đoạn không thể được tính lại ở một đầu phải khác. Các nhóm đầu trái ở cùng r cũng là các chỉ số khác nhau. Vì vậy mọi đoạn phù hợp được tính đúng một lần.

### 5.4. Vai trò của dấu phần tử

Công thức P[r]−P[l−1] đúng cho cả số âm, số 0 và số dương. Cấu trúc tra bằng nhau không cần các tiền tố tăng.

Với số âm, mở rộng một đoạn có thể làm tổng giảm, nên một quy tắc cửa sổ trượt dựa vào tổng tăng khi thêm phần tử không còn cơ sở. Không đổi miền đầu vào thành dương chỉ để giữ một thuật toán quen thuộc.

Số 0 còn có thể làm nhiều tiền tố bằng nhau và nhiều đầu trái hợp lệ. Dùng tần suất xử lý trực tiếp điều này, không cần một trường hợp đặc biệt cho mỗi chuỗi 0.

## 6. Chọn cấu trúc tra cứu

### 6.1. Map có thứ tự

Một map từ tổng tiền tố tới tần suất hỗ trợ tra và cập nhật theo khóa. Nếu có d khóa hiện tại, các thao tác theo khóa phù hợp có chi phí O(log(d+1)).

Có n lượt tra và n lượt tăng tần suất, nên tổng thời gian O(n log(n+1)), bộ nhớ O(n). Cách này có một cận xấu nhất rõ cho các thao tác ấy, nhưng mỗi nút có chi phí quản lý ngoài khóa và số đếm.

Thứ tự của map không bắt buộc cho điều kiện bằng nhau trong bài này. Nó là một lựa chọn về cấu trúc và bảo đảm, không phải do thuật toán cần duyệt tổng từ nhỏ tới lớn.

### 6.2. Bảng băm

Một unordered_map giữ cùng dữ liệu và cùng bất biến, thường cho thời gian trung bình tuyến tính cho cả thuật toán khi các thao tác tra/cập nhật có chi phí trung bình hằng dưới điều kiện phù hợp.

Không coi đây là bảo đảm xấu nhất O(n) không điều kiện. Phân bố khóa có thể làm một thao tác tuyến tính, và tổng có thể lên bậc hai trong trường hợp bất lợi.

Reserve theo số khóa dự kiến có thể giảm một số lần thay đổi vùng tổ chức bảng nhưng không chứng minh không có va chạm hoặc phân bố xấu. Bộ nhớ cần tính cả bucket và các mục.

Chọn theo giới hạn và môi trường, giữ rõ loại cận trong phần phân tích. Hai cấu trúc không thay đổi công thức đếm nếu được dùng đúng.

### 6.3. Bảng chỉ số trực tiếp và nén giá trị

Miền tiền tố có thể rộng cỡ `10¹⁴`, có cả âm, nên không thể tạo một mảng cho mọi tổng có thể có chỉ từ cận đó.

Vì chỉ có n+1 tiền tố xuất hiện, có thể tính trước tất cả, sắp xếp các giá trị phân biệt rồi dùng hạng làm chỉ số tần suất. Khi tra P[r]−K, phải xác nhận giá trị ấy có trong bảng tọa độ; một vị trí chèn không tự là một khóa đã xuất hiện.

Khi cập nhật tần suất vẫn phải duyệt các tiền tố theo thứ tự chỉ số ban đầu. Sắp xếp để xây ánh xạ không có nghĩa được đếm như thể các tiền tố đã đến theo thứ tự giá trị.

Nếu dùng cách này, tiền xử lý và tra hạng thường đưa tổng về O(n log n), vùng đếm liên tục nhưng cần giữ các tiền tố và ánh xạ. Phải so cả thời gian, bộ nhớ và mức đơn giản với map hoặc bảng băm.

## 7. Cài đặt C++17 bằng map

```cpp
#include <iostream>
#include <map>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long target;
    cin >> n >> target;

    map<long long, long long> frequency;
    frequency[0] = 1;
    long long prefix = 0;
    long long answer = 0;

    for (int index = 0; index < n; ++index) {
        long long value;
        cin >> value;
        prefix += value;

        long long needed = prefix - target;
        auto position = frequency.find(needed);
        if (position != frequency.end()) {
            answer += position->second;
        }
        ++frequency[prefix];
    }

    cout << answer << '\n';
    return 0;
}
```

### 7.1. Những chi tiết gắn với bất biến

`frequency[0]=1` có trước phần tử đầu, đại diện đúng một tiền tố P[0]. Không cộng nó trực tiếp vào answer.

`find` không tạo khóa mới khi phần bù chưa xuất hiện. Sau khi cộng kết quả, `++frequency[prefix]` tạo hoặc tăng số lần xuất hiện của tiền tố hiện tại.

Nếu dùng `answer += frequency[needed]`, một map với toán tử [] sẽ tạo thêm khóa có tần suất 0 khi thiếu. Kết quả số học có thể vẫn đúng trong bài này, nhưng số khóa và bộ nhớ có thể khác với ý nghĩa “chỉ lưu tiền tố đã xuất hiện”. Dùng find làm vai trò đọc rõ ràng hơn.

Không cần giữ cả mảng a hoặc P vì chỉ cần prefix hiện tại và tần suất các giá trị trước. Dữ liệu được xử lý tuần tự.

### 7.2. Cận số học

Mọi prefix có độ lớn không vượt `n×10⁹≤2×10¹⁴`. Giá trị cần tra prefix−target có độ lớn không vượt `3×10¹⁴`.

Tổng số đoạn không rỗng là:

```text
n(n+1)/2 = 20 000 100 000 khi n=200000.
```

answer không thể vượt số ấy. Tần suất một tiền tố không vượt n+1. Long long đủ cho tất cả các giá trị trên trong môi trường thi có miền có dấu 64 bit thông dụng.

Đọc value và target bằng kiểu phù hợp khiến phép cộng và trừ trung gian cũng dùng miền rộng. Chỉ khai báo answer là long long không sửa được prefix đã cộng bằng int và vượt miền từ trước.

Trong C++, tràn số nguyên có dấu là hành vi không xác định; không dựa vào một kết quả âm cụ thể để phát hiện hoặc sửa sau phép toán.

### 7.3. Thời gian và bộ nhớ

Có n lần tìm và n lần cập nhật trên không quá n+1 tổng tiền tố khác nhau, nên thời gian O(n log(n+1)), bộ nhớ theo dữ liệu O(n).

Đây là chi phí của bản map, không gán nhãn trung bình O(n) của một lựa chọn băm cho đoạn mã này. Nếu đổi container, cập nhật lại phần phân tích và đánh giá bộ nhớ thực tế.

Mã và đáp án trong bài là hướng dẫn cùng lập luận tự đối chiếu, chưa có tuyên bố đã biên dịch, đo tài nguyên hoặc nhận verdict của một hệ thống chấm.

## 8. Vì sao đếm toàn bộ tần suất sau cùng có thể sai với K khác 0?

### 8.1. Phép tra còn chứa thứ tự i<r

Một ý tưởng là tính mọi P rồi gom tần suất, sau đó nhân số lần xuất hiện của hai giá trị cách nhau K. Nó có thể ghép những chỉ số theo chiều ngược với một đoạn hợp lệ.

Ví dụ a=[−1], K=1. Các tiền tố là P[0]=0, P[1]=−1. Theo giá trị, có cặp 0 và −1 cách nhau 1. Nhưng muốn tổng đoạn là 1 phải có:

```text
P[r]−P[i]=1 với i<r.
```

Cặp duy nhất theo thứ tự chỉ số là i=0, r=1, cho tổng −1. Không có đoạn tổng 1. Dùng P[r]=0 tại chỉ số 0 ghép với P[i]=−1 tại chỉ số 1 vi phạm i<r.

Bảng online giữ đúng thứ tự bằng việc chỉ chứa các tiền tố trước. Một bảng cuối chỉ giữ số lần xuất hiện đã bỏ thông tin cần cho K khác 0 trong cách đếm đơn giản này.

### 8.2. Trường hợp K=0 có công thức nhóm riêng

Nếu K=0, cần hai tiền tố bằng nhau. Trong một nhóm có f chỉ số, mỗi cặp hai chỉ số khác nhau có đúng một cách sắp theo i<r. Nhóm tạo:

```text
f(f−1)/2
```

đoạn tổng 0. Cộng công thức qua mọi giá trị tiền tố là đúng.

Ở ca chính, giá trị 0 xuất hiện tại bốn chỉ số 0,2,3,5, tạo `4×3/2=6` đoạn. Các nhóm khác có một chỉ số nên đóng góp 0.

Công thức này cần tiền tố P[0] và kiểu đủ rộng cho tích f(f−1) trước khi chia. Nó là một tính chất riêng của quan hệ bằng nhau, không phải lý do nhân tần suất tùy ý cho mọi K.

### 8.3. Khi phần tử có dấu đặc biệt có thể có tính chất thêm

Với dãy dương, tiền tố tăng nghiêm ngặt; với dãy không âm, tiền tố không giảm. Một số cách đếm khác có thể khai thác thứ tự giá trị trùng với thứ tự chỉ số theo điều kiện cụ thể.

Phiên bản đang xét có số âm nên không dùng các bảo đảm đó. Cách tra tần suất tiền tố trước hoạt động trực tiếp trên cả miền và tránh cần phân chia thêm trường hợp.

Không lấy kết quả đúng trên dãy dương làm chứng minh một phép gộp hậu kỳ đúng với số âm.

## 9. Đếm tổng chia hết và các quan hệ tương đương

### 9.1. Tổng đoạn chia hết cho M

Với M dương:

```text
P[r]−P[l−1] chia hết cho M
khi và chỉ khi
P[r] và P[l−1] có cùng lớp dư theo M.
```

Có thể đếm tần suất phần dư tiền tố trước, khởi tạo phần dư 0 một lần và tra trước khi thêm tương tự bài tổng bằng K.

Với số âm trong C++, chuẩn hóa phần dư về cùng miền:

```cpp
long long remainder = prefix % modulus;
if (remainder < 0) {
    remainder += modulus;
}
```

modulus phải dương. Không để −1 và M−1 thành hai khóa khác nhau nếu chúng đại diện cùng lớp dư theo mô hình.

Nếu M nhỏ, có thể dùng vector tần suất theo M. Nếu M rất lớn, không tự cấp M ô; số lớp thực sự xuất hiện chỉ có tối đa n+1 và có thể cần ánh xạ.

### 9.2. Cân bằng số lần xuất hiện

Một số bài chuỗi hoặc dãy ký hiệu có thể biến mỗi loại thành một lượng tăng hoặc giảm. Ví dụ, gán ký hiệu A thành +1, B thành −1 thì đoạn có số A bằng số B khi tổng biến đổi bằng 0.

Lúc ấy đếm các tiền tố cân bằng bằng nhau chính là một ứng dụng cùng mẫu. Cần xác định rõ mọi ký hiệu được phép và điều kiện cân bằng, không tự gán những ký hiệu khác thành 0 nếu đề chưa cho ngữ nghĩa ấy.

Nếu nhiều loại cần đồng thời cân bằng, khóa có thể là một bộ độ chênh lệch thay vì một số. Khóa phải giữ đủ các điều kiện; nối các số thành chuỗi không có ranh giới có thể làm hai bộ khác nhau bị nhập nhằng.

Các ví dụ này cho thấy cách tìm đại lượng tiền tố, không thay thế bước chứng minh quan hệ tương đương cho một bài mới.

## 10. Bất đẳng thức cần tra theo thứ tự, không chỉ theo khóa bằng nhau

Nếu cần đếm đoạn có tổng không vượt K:

```text
P[r]−P[i]≤K
⇔ P[i]≥P[r]−K, với i<r.
```

Đây là câu hỏi có bao nhiêu tiền tố trước nằm trong một nửa miền giá trị, không chỉ một khóa. Một map tần suất cùng find một giá trị không trả lời đủ.

Duyệt mọi khóa đạt điều kiện có thể làm tổng thời gian bậc hai. Lower_bound của một cây thông thường trả một vị trí theo khóa, nhưng không tự trả tổng tần suất từ vị trí ấy tới cuối trong O(log n).

Có thể cân nhắc nén các tiền tố rồi dùng cấu trúc lưu số lượng theo thứ hạng, như cây Fenwick hoặc cây đoạn theo thiết kế phù hợp. Khi thêm P[r], vẫn phải giữ đúng trình tự với câu hỏi cho đầu phải r.

Với yêu cầu tổng thuộc [A,B], phần cần đếm của P[i] là một khoảng giá trị tương ứng. Trước khi chọn cấu trúc, biến đổi bất đẳng thức cẩn thận và xác nhận hướng biên, thay vì dùng một bảng băm cho mọi bài có tổng tiền tố.

## 11. Kiểm thử tính đúng và cận đếm

### 11.1. Các ca độc lập

| Dãy | K | Đáp án | Điều được kiểm tra |
|---|---:|---:|---|
| `[5]` | 5 | 1 | Đoạn bắt đầu từ 1, cần P[0] |
| `[5]` | 0 | 0 | Không được tự ghép tiền tố hiện tại |
| `[0]` | 0 | 1 | Một phần tử 0 là đoạn không rỗng |
| `[0,0]` | 0 | 3 | Tần suất, nhiều đầu trái cùng hợp lệ |
| `[1,−1,0,2,−2]` | 0 | 6 | Tiền tố lặp và số âm |
| `[−1]` | 1 | 0 | Không được ghép ngược thứ tự tiền tố |
| `[1,1,1]` | 2 | 2 | Các đoạn có thể chồng lấn |
| `[−2,3,−1]` | 2 | 1 | Tổng dương qua cả phần tử âm |
| `[1000000000,1000000000,1000000000]` | 3000000000 | 1 | Prefix và K vượt miền 32 bit |

Mỗi dòng là một bộ riêng theo hợp đồng một bộ. Nếu muốn chạy nhiều ca, công cụ cục bộ cần khởi chạy hoặc gọi lời giải theo giao diện phù hợp, không tự dán n của ca sau như dữ liệu ca trước.

### 11.2. Bản đối chứng trực tiếp

```python
def count_direct(values, target):
    answer = 0
    for left in range(len(values)):
        total = 0
        for right in range(left, len(values)):
            total += values[right]
            if total == target:
                answer += 1
    return answer
```

Mỗi cặp đầu mút left≤right được xét đúng một lần. total là tổng đúng đoạn đang xét, nên bản này bám trực tiếp định nghĩa. Thời gian O(n²), bộ nhớ phụ O(1), chỉ dùng ở dữ liệu nhỏ.

Sinh các ca có số âm, số 0, giá trị trùng và nhiều K khác nhau trong miền hợp lệ. Lưu đầu vào lệch đầu tiên cùng hai kết quả. Kiểm tra lại bản đối chứng bằng ca tay, không xem nó tự đúng chỉ vì chậm.

Với ca lỗi, truy vết prefix, needed, tần suất trước khi thêm và answer. Bảng ấy thường chỉ ra P[0] bị thiếu, dấu của K bị đảo hoặc thứ tự hai thao tác bị sai.

### 11.3. Ca lớn có đáp án bằng công thức

Nếu mọi a[i]=0 và K=0, mọi đoạn không rỗng đều được tính. Đáp án là `n(n+1)/2`; tại n=200000 là `20 000 100 000`.

Ca này kiểm tra kiểu đếm dù prefix luôn nhỏ bằng 0. Ngược lại, dãy gồm nhiều giá trị một tỷ kiểm tra kiểu tiền tố. Hai cận khác nhau cần hai loại ca, không thay thế cho nhau.

Nếu mọi a[i]=0 nhưng K khác 0, đáp án bằng 0. Với dãy tăng trưởng tiền tố có nhiều khóa phân biệt, bộ nhớ bảng có thể khác ca toàn 0 chỉ có một khóa. Dùng dữ liệu hợp lệ theo mục tiêu tài nguyên đang đánh giá.

### 11.4. Quan hệ hỗ trợ kiểm tra

Đảo ngược dãy giữ số đoạn có tổng K vì mỗi đoạn tương ứng với một đoạn đảo có cùng tổng. Đổi dấu mọi phần tử và K cũng giữ số đoạn nếu dữ liệu mới còn trong miền và phép đổi dấu an toàn.

Hoán vị tùy ý không giữ đáp án vì quan hệ liên tiếp thay đổi. Một tính chất của bài đếm cặp phần tử không liên tiếp không tự áp dụng cho bài đếm đoạn.

Các quan hệ cần có chứng minh riêng và chỉ là điều kiện cần. Một chương trình luôn trả 0 vẫn có thể vượt nhiều phép thử giữ kết quả mà sai ở mọi ca có nghiệm.

## 12. Điều tra lỗi từ phản hồi chấm

| Dấu hiệu | Giả thuyết cần xác nhận |
|---|---|
| Thiếu các đoạn bắt đầu ở phần tử 1 | Chưa đưa P[0]=0 vào bảng |
| Đếm thừa khi K=0 | Thêm tiền tố hiện tại trước khi tra, tạo cặp chỉ số bằng nhau |
| Đếm thiếu khi nhiều số 0 | Dùng tồn tại thay cho tần suất |
| Chỉ sai khi có số âm | Dùng cửa sổ theo giả thiết không âm hoặc gộp tiền tố mất thứ tự |
| Sai ở tổng hoặc số đoạn lớn | Kiểu prefix, needed, K hoặc answer không đủ |
| TLE dù có map | Có duyệt toàn bảng cho mỗi vị trí hoặc sao chép cấu trúc không cần thiết |
| MLE ngoài dự đoán | Tạo khóa thiếu qua [], giữ cả dữ liệu và nhiều bản sao, chi phí container bị bỏ qua |
| Ca sau nhận số lượng cũ | Bảng tần suất, prefix hoặc answer chưa tạo lại theo bộ |

Tên verdict không tự chọn đúng một hàng trong bảng. Dùng một đầu vào hợp lệ nhỏ và đáp án độc lập để xác nhận cơ chế, rồi sửa quy tắc chung. Sau sửa, chạy lại ca gây lỗi và các ca liên quan đến P[0], dấu bằng và tần suất.

Nếu đổi container để xử lý tài nguyên, giữ nguyên bất biến và kiểu số. Một thay đổi có thời gian tốt hơn không đủ nếu thứ tự tra, thêm đã làm đếm một đối tượng khác.

## 13. Bài tập tự đối chiếu

1. Vì sao đoạn [l,r] tương ứng cặp tiền tố `(l−1,r)` chứ không phải `(l,r)`?
2. Với a=[0,0,0], K=0, số đoạn đúng là bao nhiêu và mỗi đầu phải đóng góp bao nhiêu?
3. Bỏ P[0] có phải cách đúng để ngăn đếm đoạn rỗng không?
4. Nếu dùng một set các tiền tố, thông tin nào bị mất khi nhiều chỉ số có cùng tổng?
5. Với a=[−1], K=1, vì sao biết có hai giá trị tiền tố 0 và −1 chưa đủ để đếm một đoạn tổng 1?
6. Chỉ khai báo answer là long long có bảo đảm các tiền tố được cộng đúng không?
7. Nếu bài đổi thành tổng đoạn≤K, find một khóa phần bù có trả đúng số lượng cần không?
8. Với công thức nhóm cho K=0, vì sao phải tính `f(f−1)/2` thay vì `f²`?
9. Vì sao ca n lớn toàn 0 kiểm tra kiểu answer nhưng chưa kiểm tra cận lớn của prefix?

### Gợi ý đối chiếu

1. Trừ P[l−1] mới loại đúng các phần tử trước l mà vẫn giữ a[l].
2. Có 6 đoạn; các đầu phải 1,2,3 lần lượt cộng 1,2,3.
3. Không. P[0] cần cho đoạn bắt đầu ở 1. Tra trước khi thêm hiện tại giữ i<r và loại cặp rỗng đúng cách.
4. Số lần xuất hiện, tức số đầu trái khác nhau cùng tạo đoạn hợp lệ.
5. Muốn dùng P[r]=0 và P[i]=−1 phải lấy r=0, i=1, trái điều kiện i<r. Đoạn thật duy nhất có tổng −1.
6. Không. Prefix và kiểu biểu thức cộng phải đủ miền ngay khi tính; answer rộng không sửa được dữ liệu đã sai.
7. Không. Cần đếm mọi tiền tố trước có giá trị ít nhất P[r]−K, là một truy vấn theo thứ tự hoặc khoảng.
8. Chọn hai chỉ số khác nhau trong f chỉ số rồi lấy thứ tự tăng duy nhất, không ghép một chỉ số với chính nó hoặc đếm hai chiều.
9. Mọi prefix đều bằng 0 nên không chạm số học lớn, nhưng số đoạn vẫn có thể vượt 32 bit.

Để đếm đoạn bằng tổng tiền tố, hãy giữ cả quan hệ giá trị lẫn thứ tự chỉ số trong mô hình. Biến đổi điều kiện thành phép tra cần thiết, lưu đủ tần suất, khởi tạo tiền tố rỗng và cập nhật đúng thời điểm. Khi những điều ấy rõ ràng, cấu trúc tra cứu có thể thay đổi theo tài nguyên mà phép đếm vẫn được bảo toàn.