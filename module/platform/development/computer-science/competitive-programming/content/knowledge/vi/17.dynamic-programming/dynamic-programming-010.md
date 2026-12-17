# Kiểm tra tính đầy đủ và không đếm trùng trong quy hoạch động

Một chương trình quy hoạch động có thể chạy đúng giới hạn, dùng đúng kiểu số và vẫn trả về một đáp án đếm sai. Hai nguyên nhân quan trọng là bỏ sót một nhóm phương án hoặc sinh cùng một phương án qua nhiều nhánh rồi cộng tất cả các lần ấy.

Muốn kiểm tra, cần bắt đầu từ đối tượng đang được đếm. Hai đường chuyển trạng thái khác nhau có thể biểu diễn hai lời giải khác nhau, nhưng cũng có thể chỉ là hai cách mô tả cùng một lời giải. Điều này không thể được quyết định chỉ bằng cách nhìn vào phép cộng trong mã.

Bài này xây dựng một quy trình chứng minh tính hợp lệ, tính đầy đủ và số lần đếm. Các ví dụ C++17 tập trung vào đếm tổ hợp đổi tiền và đếm tập con chỉ số, sau đó đối chiếu với đường đi, LCS và các trạng thái tối ưu. Những kết quả nhỏ được nêu để tự kiểm tra, không phải báo cáo đã chạy hay nộp chương trình lên hệ thống chấm.

## 1. Trước hết, xác định hai lời giải khác nhau ở đâu

Một đề bài có thể dùng các từ “cách”, “phương án”, “dãy”, “tập” nhưng chúng không đồng nghĩa.

Ví dụ, với các mệnh giá 1 và 2, tổng đích 3:

```text
Các dãy có thứ tự:
1 + 1 + 1
1 + 2
2 + 1
=> 3 dãy

Các tổ hợp số lượng theo loại:
Ba đồng 1
Một đồng 1 và một đồng 2
=> 2 tổ hợp
```

Hai cách viết `1 + 2` và `2 + 1` là khác nhau trong bài đếm dãy, nhưng cùng một tổ hợp nếu thứ tự không có ý nghĩa.

Tương tự, với mảng `[5, 5]`, chọn vị trí 0 và chọn vị trí 1 là hai tập **chỉ số** khác nhau. Nếu đề chỉ quan tâm dãy giá trị kết quả `[5]`, chúng có thể được coi là cùng một kết quả.

### 1.1. Một bảng câu hỏi cần chốt

| Câu hỏi | Ví dụ phân biệt |
|---|---|
| Thứ tự có ý nghĩa không? | `1+2` và `2+1` có là hai cách? |
| Các phần tử bằng giá trị có khác danh tính không? | Hai đồ vật cùng khối lượng có là hai lựa chọn? |
| Một đối tượng dùng được bao nhiêu lần? | Mỗi đồng xu thật một lần hay mệnh giá dùng không giới hạn? |
| Có tính phương án rỗng không? | Tổng 0 có một cách không chọn gì hay bị cấm? |
| Chỉ đếm lời giải tối ưu hay mọi lời giải hợp lệ? | Mọi cách tạo tổng hay chỉ cách ít đồng nhất? |
| Đối xứng có tạo lời giải mới không? | Đổi tên hai nhóm có làm khác một cách chia? |

Nên viết một câu định nghĩa đối tượng đếm trước khi lập trạng thái. Ví dụ:

> Mỗi phương án là một vector số lượng không âm của các mệnh giá phân biệt, có tổng giá trị bằng X; thứ tự lấy đồng không được xét.

Câu này loại bỏ sự mơ hồ giữa tổ hợp và dãy thao tác.

## 2. Ba nghĩa vụ chứng minh tách biệt

Với một trạng thái s, gọi `S(s)` là tập các đối tượng hợp lệ mà trạng thái ấy cần đếm. Mục tiêu là tính `|S(s)|`, hoặc phần dư của số đó theo mô-đun.

Một công thức cần thỏa ba điều.

### 2.1. Tính hợp lệ

Mọi đối tượng được sinh từ cơ sở và các chuyển đều thuộc `S(s)`.

Nếu một chuyển cho phép dùng cùng một đồ vật hai lần trong bài 0/1, nó sinh phương án không hợp lệ. Dù mọi phương án thật đều được xét, kết quả vẫn có thể quá lớn.

### 2.2. Tính đầy đủ

Mọi đối tượng thuộc `S(s)` được sinh bởi ít nhất một cơ sở hoặc chuyển hợp lệ.

Nếu chỉ thử đồng cuối là mệnh giá lớn nhất, một số cách tạo tổng có thể bị bỏ. Nếu quên trường hợp không chọn một đồ vật, có thể bỏ những tập không chứa đồ vật ấy.

### 2.3. Số lần đếm đúng

Với bài đếm mỗi đối tượng một lần, mỗi đối tượng phải được sinh và cộng đúng một lần.

Đủ và hợp lệ chưa kéo theo không trùng. Một phương án có thể hoàn toàn hợp lệ nhưng được sinh hai lần qua hai mô tả khác nhau. Ngược lại, không trùng cũng chưa chứng minh đầy đủ: chỉ sinh một phần nhỏ các lời giải mà không lặp vẫn có thể cho đáp án thiếu.

Một phản ví dụ có thể vi phạm nhiều điều cùng lúc. Khi sửa, nên chỉ rõ lỗi thuộc đâu để tránh thay một lỗi đếm trùng bằng một lỗi bỏ sót.

## 3. Cách mạnh nhất: phân hoạch tập lời giải

Giả sử ta chia `S(s)` thành các nhóm:

```text
S_1, S_2, ..., S_k
```

Muốn cộng kích thước các nhóm, cần:

```text
S(s) = S_1 hợp S_2 hợp ... hợp S_k
S_i giao S_j = rỗng nếu i khác j
```

Điều kiện thứ nhất cho tính đầy đủ; điều kiện thứ hai cho không đếm trùng. Mỗi nhóm còn phải có một ánh xạ đúng tới những trạng thái nhỏ hơn.

### 3.1. Chứng minh song ánh cho từng chuyển

Một chuyển thường gồm:

1. Lấy một đối tượng của trạng thái nguồn.
2. Thêm một lựa chọn hoặc thao tác xác định.
3. Nhận một đối tượng thuộc nhóm hiện tại.

Để số lượng nhóm bằng số lượng nguồn, cần thấy có cách đảo duy nhất: từ đối tượng kết quả, bỏ phần vừa thêm để thu lại đúng nguồn.

Ví dụ, với tập chỉ số có chứa đồ vật i, bỏ i cho duy nhất một tập chỉ số dùng các đồ vật trước. Ngược lại, thêm i vào tập ấy cho lại đúng tập ban đầu. Đây là một song ánh, không chỉ một phép sinh “có vẻ bao phủ”.

### 3.2. Chọn đặc trưng phân loại có thể xác định duy nhất

Những đặc trưng thường phù hợp:

- Có chọn đồ vật cuối i hay không.
- Ký hiệu cuối của một dãy có thứ tự.
- Bước cuối từ hướng nào đến một ô lưới.
- Số lượng dùng của một loại được xử lý cố định.
- Vị trí tách cuối cùng của một phân đoạn có quy tắc rõ ràng.

Những đặc trưng dễ gây trùng:

- Chọn một phần tử bất kỳ trong tập làm “phần tử cuối”, khi tập không có thứ tự.
- Chọn một cạnh bất kỳ để mô tả một cấu trúc nhưng cùng cấu trúc có nhiều cạnh dùng được.
- Chọn một thao tác cuối không phản ánh một thuộc tính duy nhất của đối tượng đếm.

“Bước cuối” phù hợp với dãy thao tác có thứ tự, nhưng chưa chắc phù hợp khi chỉ đếm kết quả cuối cùng.

## 4. Cơ sở cũng phải đầy đủ và không trùng

Nếu đếm một cách rỗng duy nhất:

```text
ways[0] = 1
```

Giá trị 1 không phải mẹo để phép cộng chạy; nó biểu diễn một đối tượng thật: không chọn gì hoặc chưa thực hiện bước nào.

Những trạng thái không có phương án phải bằng 0 trong bài đếm. Nếu cơ sở gán 1 cho nhiều cách mô tả cùng một đối tượng rỗng rồi các nhánh nhập lại, có thể sinh trùng ngay từ đầu.

Ví dụ trên lưới, chỉ đặt một nguồn có một đường rỗng. Nếu vừa đặt nguồn bằng 1, vừa đặt các ô biên bằng 1 rồi vẫn cộng các đóng góp theo một cách không nhất quán, một số đường có thể bị thêm nhiều lần.

Cũng cần kiểm tra điều kiện hợp lệ của nguồn. Một ô xuất phát bị cấm không có một đường hợp lệ chỉ vì nó là nguồn về tọa độ.

### 4.1. Đếm tối ưu không dùng cùng cơ sở với mọi bài

Khi vừa lưu giá trị tối ưu vừa lưu số cách, thường có một trạng thái xuất phát với giá trị 0 và số cách 1; trạng thái không đạt được có số cách 0. Nếu giá trị tối ưu cũng có thể bằng 0, không dùng riêng giá trị ấy để kết luận trạng thái đã đạt được.

Với mô-đun, số cách lưu bằng 0 còn có thể là một bội dương của MOD. Nếu cần thông tin khả thi độc lập, phải thiết kế phù hợp thay vì suy nó từ phần dư.
## 5. Ví dụ 1: đếm tổ hợp đổi tiền không xét thứ tự

### 5.1. Mô hình và các giả thiết

Có các mệnh giá nguyên dương, mỗi mệnh giá dùng không giới hạn. Cần đếm số vector số lượng theo **giá trị mệnh giá**, tạo đúng tổng X. Thứ tự lấy đồng không có ý nghĩa.

Danh sách đầu vào có thể có giá trị trùng, nhưng các bản sao ấy không phải các loại tiền khác nhau. Vì vậy trước khi đếm, chuẩn hóa thành các mệnh giá phân biệt.

Trong chương trình minh họa:

```text
1 <= m <= 100
1 <= coin[i] <= 10^9
0 <= X <= 200000
Đáp án lấy theo mô-đun 1000000007.
Tổ hợp rỗng được tính cho X = 0.
```

Giả thiết mệnh giá dương rất quan trọng: nó bảo đảm các tổng giảm khi bỏ một đồng và không có vô hạn cách dùng đồng giá trị 0.

### 5.2. Trạng thái có chiều loại tiền

Sau khi loại trùng, đánh số các mệnh giá từ 1 đến k. Đặt:

```text
F[i][x] = số tổ hợp tạo tổng x chỉ dùng i mệnh giá đầu.
```

Cơ sở:

```text
F[0][0] = 1
F[0][x] = 0 nếu x > 0
```

Chưa có loại tiền nào thì chỉ tạo được tổng 0 bằng vector số lượng rỗng.

### 5.3. Phân hoạch theo việc có dùng loại i không

Gọi c là mệnh giá thứ i. Một tổ hợp trong `F[i][x]` thuộc đúng một trong hai nhóm:

- Không dùng loại i: được đếm bởi `F[i - 1][x]`.
- Dùng ít nhất một đồng loại i: bỏ đi một đồng loại ấy, còn một tổ hợp được đếm bởi `F[i][x - c]`, nếu x không nhỏ hơn c.

Do đó:

```text
F[i][x] = F[i - 1][x]
          + F[i][x - c] nếu x >= c
```

Hai nhóm rời nhau vì số lượng của loại i không thể vừa bằng 0 vừa dương. Mọi vector số lượng thuộc một trong hai nhóm, nên đầy đủ.

Trong nhóm thứ hai, thao tác giảm số lượng loại i đi 1 là duy nhất. Dù có nhiều đồng cùng mệnh giá, chúng không có danh tính riêng; không có nhiều cách khác nhau để “chọn một đồng c cần bỏ”. Thêm lại một đồng loại i là phép đảo duy nhất, nên số lượng nhóm bằng số lượng nguồn.

### 5.4. Nén một chiều và thứ tự tính

Công thức đọc hàng trước ở cùng tổng x và hàng hiện tại ở tổng `x - c`. Khi nén:

```text
for từng mệnh giá c:
    for x từ c đến X tăng dần:
        ways[x] += ways[x - c]
```

Trước lần cập nhật, `ways[x]` giữ phần không dùng loại hiện tại; nguồn `ways[x - c]` đã bao gồm việc dùng loại ấy. Vì x tăng, các tổ hợp có nhiều đồng loại c được tạo đúng theo việc tăng số lượng, không theo các thứ tự lấy đồng.

Sau mỗi loại, mảng biểu diễn số tổ hợp chỉ dùng những loại đã xét.

### 5.5. C++17 hoàn chỉnh

Đầu vào gồm `m X`, sau đó m mệnh giá. In số tổ hợp theo mô-đun đã nêu.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int m, target;
    cin >> m >> target;
    vector<int> coins(m);
    for (int &coin : coins) cin >> coin;

    sort(coins.begin(), coins.end());
    coins.erase(unique(coins.begin(), coins.end()), coins.end());

    const int MOD = 1000000007;
    vector<int> ways(target + 1, 0);
    ways[0] = 1;

    for (int coin : coins) {
        if (coin > target) continue;
        for (int x = coin; x <= target; ++x) {
            ways[x] = int((static_cast<long long>(ways[x])
                           + ways[x - coin]) % MOD);
        }
    }

    cout << ways[target] << '\n';
}
```

Việc sắp xếp thuận tiện cho loại trùng và tạo thứ tự loại thống nhất. Về toán học, bất kỳ thứ tự cố định nào của các mệnh giá phân biệt cũng cho cùng số tổ hợp; không được hiểu rằng chỉ thứ tự tăng mới đúng.

Với đầu vào mệnh giá `[1, 2, 2]`, X bằng 3, sau chuẩn hóa là `{1, 2}`. Hai tổ hợp là ba đồng 1 hoặc một đồng 1 và một đồng 2, nên kết quả là 2.

Nếu giữ hai bản sao 2 như hai loại khác nhau, phương án dùng một đồng 2 có thể được gán cho bản sao thứ nhất hoặc thứ hai, làm kết quả sai với định nghĩa của bài này.

### 5.6. Chi phí

Chuẩn hóa tốn `O(m log m)`. Với k mệnh giá phân biệt, phần DP tốn `O(kX)` cho X dương và có thể bỏ qua các loại lớn hơn X. Bộ nhớ là `O(X + m)`.

Giá trị mô-đun được cộng trong `long long` trước khi lấy phần dư. Chứng minh không trùng là một khẳng định về số tổ hợp thật; phép lấy mô-đun chỉ đổi cách biểu diễn đáp án, không sửa một công thức đếm sai.

## 6. Một vòng lặp khác đếm dãy có thứ tự

Xét mã:

```cpp
ways[0] = 1;
for (int x = 1; x <= X; ++x) {
    for (int coin : coins) {
        if (coin <= x) {
            ways[x] = int((static_cast<long long>(ways[x])
                           + ways[x - coin]) % MOD);
        }
    }
}
```

Mã này có một lời giải thích tự nhiên: chọn mệnh giá của đồng cuối cùng trong một **dãy có thứ tự**. Bỏ đồng cuối cho duy nhất một tiền tố, và các nhóm theo giá trị đồng cuối rời nhau nếu các mệnh giá đã phân biệt.

Vì vậy mã đúng cho bài đếm dãy. Với `{1, 2}`, X bằng 3, nó đếm ba dãy `111`, `12`, `21`.

Nếu đề hỏi tổ hợp không có thứ tự, `12` và `21` lại là hai cách sinh cùng một đối tượng. Khi ấy vấn đề không phải mã cộng sai số học; nó đang đếm một tập đối tượng khác.

### 6.1. Không chữa bằng cách chia cho giai thừa

Tổ hợp ba đồng 1 có một thứ tự giá trị, còn tổ hợp một đồng 1 và một đồng 2 có hai thứ tự giá trị. Các tổ hợp không có cùng số biểu diễn có thứ tự.

Do đó không thể lấy tổng số dãy rồi chia cho một hằng số như X!, số đồng trung bình hoặc số mệnh giá. Muốn loại trùng bằng chia, phải chứng minh mỗi lớp tương đương có cùng kích thước và phép chia được thực hiện đúng cả về số học mô-đun. Trong bài này, phân hoạch theo loại tiền là cách trực tiếp hơn.

## 7. Ví dụ 2: đếm tập con chỉ số tạo tổng X

### 7.1. Đối tượng khác bài đổi tiền

Cho n phần tử nguyên không âm `a[0..n - 1]`. Mỗi vị trí chọn tối đa một lần. Đếm các tập chỉ số có tổng bằng X, tính cả tập rỗng.

Hai phần tử bằng nhau ở hai vị trí vẫn là hai đối tượng khác nhau. Không loại trùng các giá trị đầu vào.

Giới hạn minh họa:

```text
0 <= n <= 100
0 <= a[i] <= 10^9
0 <= X <= 200000
Đáp án lấy theo mô-đun 1000000007.
```

Các phần tử không âm cho phép chỉ lưu tổng từ 0 đến X: một tổng lớn hơn X không thể giảm về X nhờ những phần tử còn lại.

### 7.2. Phân hoạch theo chỉ số cuối được xét

Đặt:

```text
F[i][x] = số tập chỉ số trong {0, ..., i - 1} có tổng x.
```

Cơ sở `F[0][0] = 1`, các tổng dương bằng 0.

Với phần tử ở vị trí `i - 1` có giá trị v:

```text
F[i][x] = F[i - 1][x]
          + F[i - 1][x - v] nếu x >= v
```

- Nhóm đầu không chứa vị trí `i - 1`.
- Nhóm sau chứa vị trí ấy; bỏ nó cho một tập duy nhất thuộc nguồn.

Hai nhóm rời nhau theo **chỉ số**, kể cả v bằng 0 hoặc bằng một giá trị đã có. Cả hai nguồn đều là hàng trước để vị trí hiện tại không thể bị dùng lại.

### 7.3. C++17 với tổng duyệt giảm

Đầu vào gồm `n X`, sau đó n giá trị. In số tập chỉ số theo mô-đun.

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;
    vector<int> a(n);
    for (int &value : a) cin >> value;

    const int MOD = 1000000007;
    vector<int> ways(target + 1, 0);
    ways[0] = 1;

    for (int value : a) {
        if (value > target) continue;
        for (int x = target; x >= value; --x) {
            ways[x] = int((static_cast<long long>(ways[x])
                           + ways[x - value]) % MOD);
        }
    }

    cout << ways[target] << '\n';
}
```

Với v dương, chiều giảm bảo đảm `ways[x - v]` còn là hàng trước. Với v bằng 0, cập nhật đọc giá trị cũ của chính ô rồi cộng với nó một lần: mỗi tập cũ tạo hai tập chỉ số khác nhau, không chọn hoặc có chọn vị trí 0 ấy. Do đó mọi số cách nhân đôi, đúng với mô hình.

Biến x có dấu. Khi v bằng 0 và x giảm từ 0 xuống -1, điều kiện `x >= value` trở thành sai và vòng lặp dừng. Không đổi x sang kiểu không dấu rồi giữ nguyên kiểu điều kiện này.

### 7.4. Một ví dụ không được loại trùng

Với `a = [1, 1, 2]`, X bằng 1, có hai tập: `{0}` và `{1}`. Loại hai số 1 trùng nhau sẽ làm mất một đối tượng hợp lệ.

Với `a = [0, 0, 1]`, X bằng 1, phải chọn vị trí 2, còn mỗi vị trí 0 chọn hoặc bỏ tự do. Có bốn tập, không phải một.

Thời gian là `O(nX)` cho X dương, bộ nhớ `O(X + n)`. Khi X bằng 0, vẫn phải xử lý n phần tử để nhân đôi cho các giá trị 0; một cận thống nhất cho phần vòng lặp là `O(n(X + 1))`.

### 7.5. Chiều tăng sinh phương án không hợp lệ trong bài 0/1

Nếu chỉ có một phần tử giá trị 2 và đích 4, chiều tăng sẽ cập nhật tổng 2 trước rồi dùng nó để cập nhật tổng 4. Như vậy vị trí duy nhất đã bị dùng hai lần.

Khác với bài tổ hợp tiền không giới hạn, nguồn của nhánh chọn ở đây phải thuộc hàng trước. Sự khác nhau về hướng vòng lặp thể hiện chính ràng buộc số lần sử dụng đối tượng.
## 8. Đếm đường đi: gộp trạng thái không có nghĩa bỏ các lịch sử khác nhau

Xét đồ thị có hướng không chu trình, nguồn s, đếm đường đi từ s đến các đỉnh. Một công thức là:

```text
ways[s] = 1
ways[v] = tổng ways[u] trên mọi cạnh u -> v hợp lệ
```

Với đồ thị đơn, một đường đi không rỗng đến v có duy nhất một đỉnh áp chót u. Bỏ cạnh cuối cho một đường đến u; thêm cạnh `u -> v` là phép đảo. Các nhóm theo cạnh cuối rời nhau và đầy đủ.

Ví dụ hình thoi:

```text
s -> a -> t
s -> b -> t
```

Có hai đường đến t. Cả hai kết thúc cùng trạng thái t nhưng là hai đối tượng khác nhau, nên phải cộng số cách.

### 8.1. Cờ visited không thay số cách

Trong tìm kiếm khả thi, lần đầu đến t có thể đủ để biết t đạt được. Trong bài đếm, bỏ mọi lần đóng góp sau chỉ vì t đã được thăm sẽ làm mất đường thứ hai.

Một trạng thái được **tính giá trị tổng hợp một lần** không có nghĩa chỉ nhận đóng góp từ một nguồn. Nếu đẩy số cách trên DAG, phải nhận đủ mọi nguồn trước khi dùng tổng của nó để đẩy tiếp.

Duyệt theo thứ tự tô-pô bảo đảm điều này. Nếu đẩy tiếp một giá trị còn thiếu rồi không cập nhật lại các đỉnh sau, số cách ở cuối có thể thiếu dù các phép cộng cục bộ đều có vẻ đúng.

### 8.2. Cạnh song song và định nghĩa đường đi

Nếu có hai cạnh khác nhau cùng từ u đến v:

- Nếu đường đi phân biệt theo danh tính cạnh, đi cạnh thứ nhất và cạnh thứ hai là hai đường khác nhau; hai đóng góp là đúng.
- Nếu chỉ phân biệt theo dãy đỉnh, hai cạnh ấy có thể mô tả cùng một dãy đỉnh; phải xử lý theo đúng định nghĩa đề.

Không tự xóa cạnh trùng hoặc giữ mọi cạnh mà chưa xác định đối tượng đếm. Đây là cùng vấn đề danh tính như hai phần tử có cùng giá trị trong một mảng.

### 8.3. Lưới là trường hợp dễ thấy của phân loại bước cuối

Trên lưới chỉ đi phải hoặc xuống, đường tới một ô khác nguồn có bước cuối từ trên hoặc trái. Một đường không thể có đồng thời hai bước cuối ấy, nên:

```text
ways[r][c] = ways[r - 1][c] + ways[r][c - 1]
```

khi ô hiện tại không bị cấm và các nguồn trong miền. Hai nhóm có thể đi qua nhiều ô chung trước đó nhưng vẫn rời nhau như **tập các đường hoàn chỉnh**, vì bước cuối khác nhau.

Vì vậy, thấy hai nhánh dùng chung trạng thái trước không có nghĩa chúng đếm trùng. Cần xét đối tượng kết quả và thuộc tính dùng để phân loại.

## 9. Khi các nhóm có giao nhau

Muốn đếm các chuỗi nhị phân dài 3 có ít nhất một đoạn `00` liên tiếp. Có thể nghĩ đến hai nhóm:

```text
Nhóm A: hai ký tự đầu là 00 -> 000, 001
Nhóm B: hai ký tự cuối là 00 -> 000, 100
```

Cộng kích thước hai nhóm cho 4, nhưng chỉ có ba chuỗi: `000`, `001`, `100`. Chuỗi `000` thuộc cả hai nhóm.

Có ít nhất hai hướng sửa.

### 9.1. Xử lý phần giao nếu có công thức đúng

Với hai nhóm:

```text
|A hợp B| = |A| + |B| - |A giao B|
```

Trong ví dụ, phần giao chỉ có `000`, nên kết quả là `2 + 2 - 1 = 3`.

Trong DP lớn, không phải lúc nào phần giao cũng đơn giản hoặc có sẵn trong một trạng thái. Không được tự động “trừ ô chéo” chỉ vì thấy hai nhánh có vẻ giao nhau; phải chứng minh ô bị trừ đếm đúng phần giao theo cùng định nghĩa đối tượng.

### 9.2. Đổi trạng thái để mỗi đối tượng có một lịch sử sinh

Có thể xây chuỗi từ trái sang phải, mỗi bước nối đúng một bit. Lưu:

```text
dp[pos][lastZero][found]
```

Trong đó:

- pos là độ dài tiền tố.
- lastZero cho biết tiền tố kết thúc bằng 0 hay không.
- found cho biết đã có đoạn `00` hay chưa.

Với chuỗi rỗng, đặt một cách ở `pos = 0`, `lastZero = 0`, `found = 0`. Trạng thái lastZero bằng 0 ở đây chỉ nghĩa là không có một số 0 cuối tiền tố để ghép thành cặp với ký tự mới.

Khi nối bit b:

```text
newLastZero = (b == 0)
newFound = found OR (lastZero AND b == 0)
```

Mỗi chuỗi nhị phân có đúng một chuỗi quyết định các bit theo thứ tự trái sang phải. Một chuỗi có nhiều lần xuất hiện `00` vẫn chỉ đóng góp một lần vào trạng thái found bằng 1, vì found là thuộc tính của chuỗi, không phải lựa chọn một lần xuất hiện để đếm.

Đây là cách đổi từ “chọn một chứng cứ chuỗi có 00” sang “sinh chuỗi một lần rồi theo dõi đã có 00 chưa”. Nhiều lỗi đếm trùng có thể được nhận ra bằng việc phân biệt đối tượng và chứng cứ cho tính chất của nó.

## 10. Giá trị tối ưu đúng không tự cho số lời giải đúng

Phép `min` và `max` có tính chất:

```text
max(x, x) = x
min(x, x) = x
```

Một ứng viên được xét hai lần có thể không làm đổi giá trị tối ưu. Nhưng phép cộng số cách sẽ cộng cả hai lần.

### 10.1. Ví dụ ở LCS

Đặt `len[i][j]` là độ dài LCS của hai tiền tố. Khi hai ký tự cuối khác nhau:

```text
len[i][j] = max(len[i - 1][j], len[i][j - 1])
```

Công thức giá trị này đúng ngay cả khi các LCS xuất hiện ở cả hai nguồn.

Với `A = "ab"`, `B = "ac"`, LCS tối ưu duy nhất theo chuỗi giá trị là `"a"`. Ở ô cuối, cả nguồn bỏ b và nguồn bỏ c đều có độ dài 1 và đều chứa chuỗi `"a"`.

Nếu số cách ở hai nguồn đều là 1 rồi cộng chúng khi hòa độ dài, ta được 2, sai nếu cần đếm **chuỗi LCS phân biệt**.

Hai đường truy vết khác nhau trong bảng có thể cùng tạo một chuỗi. Chương trình in một LCS hoặc tính độ dài LCS không tự cung cấp một thuật toán đếm LCS phân biệt chỉ bằng cách thêm một biến count vào mọi ô.

### 10.2. Mẫu lưu giá trị tốt nhất và số cách

Khi các chuyển đã được chứng minh phân biệt đúng đối tượng, có thể cập nhật:

```text
Nếu ứng viên tốt hơn giá trị hiện tại:
    thay giá trị tối ưu
    thay số cách bằng số cách của ứng viên

Nếu ứng viên bằng giá trị tối ưu hiện tại:
    cộng thêm số cách của ứng viên

Nếu ứng viên kém hơn:
    bỏ qua
```

Mẫu này giải quyết việc chỉ giữ các phương án tối ưu. Nó không tự giải quyết phần giao giữa các tập phương án của những ứng viên hòa.

Phải có chứng minh rằng các lời giải cộng vào là khác nhau, hoặc có một phương pháp riêng xử lý giao và biểu diễn trùng.

### 10.3. Đếm LIS theo bộ chỉ số có một phân hoạch rõ

Với LIS tăng nghiêm ngặt, đặt trạng thái kết thúc tại vị trí i. Một dãy chỉ số có độ dài lớn hơn 1 có duy nhất vị trí áp chót j.

Các nhóm theo j rời nhau nếu lời giải phân biệt theo bộ chỉ số. Vì vậy có thể lưu độ dài tốt nhất và số dãy chỉ số đạt độ dài ấy tại i, cập nhật từ các j nhỏ hơn i với `a[j] < a[i]`.

Với `[1, 1, 2]`, có hai LIS theo chỉ số: `{0, 2}` và `{1, 2}`. Nhưng nếu chỉ đếm dãy giá trị phân biệt, chỉ có `[1, 2]`.

Một chứng minh không trùng cho bộ chỉ số không chuyển tự động thành chứng minh không trùng cho dãy giá trị.

## 11. Gộp trạng thái phải giữ đúng thông tin về tương lai

DP thường gộp nhiều lịch sử vào cùng một trạng thái. Việc này đúng khi trạng thái giữ đủ thông tin để xác định các lựa chọn và chi phí tiếp theo.

Nhưng còn hai câu hỏi khác nhau:

1. Những lịch sử ấy có cùng tập cách tiếp tục hợp lệ không?
2. Chúng có phải những đối tượng riêng cần cộng số lượng, hay chỉ là các mô tả khác nhau của cùng một đối tượng?

Ví dụ, các đường đi khác nhau đến cùng một đỉnh trong một DAG có thể tiếp tục theo cùng các cạnh ra. Nếu đếm đường đi, số lượng lịch sử phải được cộng. Nếu chỉ kiểm tra có đường hay không, một cờ khả thi đủ.

Ngược lại, hai thứ tự lấy các đồng 1 và 2 cùng dẫn tới tổng 3 không phải hai tổ hợp nếu thứ tự bị bỏ qua. Chỉ gộp chúng vào trạng thái tổng mà cộng cả hai lịch sử vẫn đếm dãy thao tác, không tự loại trùng tổ hợp.

### 11.1. Thiếu chiều trạng thái có thể gây cả thiếu lẫn thừa

Nếu đếm tập con 0/1 nhưng chỉ ghi tổng mà không duy trì giai đoạn đã xét các đồ vật, một chuyển có thể vô tình dùng lại đồ vật. Nếu một hạn chế tương lai phụ thuộc vào phần tử cuối mà trạng thái không ghi phần tử cuối, chương trình có thể cho phép nối những phương án không hợp lệ hoặc loại những phương án thật.

Cách kiểm tra là tìm hai lịch sử có cùng trạng thái đang dùng nhưng có tập tiếp tục khác nhau. Nếu tồn tại, trạng thái chưa đủ cho mô hình đó, trừ khi có thêm một lập luận khác cho phép gộp.

### 11.2. Nén bộ nhớ phải giữ nguyên ý nghĩa giai đoạn

Trong mã tập con, chiều tổng giảm mô phỏng việc đọc hàng trước. Trong mã tổ hợp tiền, chiều tổng tăng cho phép đọc hàng hiện tại của cùng loại tiền.

Cùng một mảng một chiều có thể thể hiện các mô hình khác nhau tùy thứ tự tính. Khi kiểm tra đầy đủ và không trùng, nên viết công thức có đủ chiều trước, rồi chứng minh giá trị được đọc trong mã nén thuộc đúng chiều đã bỏ đi.
## 12. Loại trùng bằng một biểu diễn chuẩn

Nếu một đối tượng có nhiều cách mô tả, có thể chỉ cho phép một mô tả đại diện. Điều kiện quan trọng là mỗi đối tượng hợp lệ phải có **đúng một** đại diện được phép, không phải chỉ ít đại diện hơn trước.

Ví dụ, tổ hợp tiền được mô tả bằng số lượng của từng loại theo một thứ tự cố định. Mỗi vector số lượng có một biểu diễn, không còn các hoán vị thứ tự lấy đồng.

### 12.1. Chia một tập thành các nhóm không có nhãn

Giả sử cần chia tập S thành các nhóm không rỗng, các nhóm không có tên hay thứ tự. Mỗi nhóm hợp lệ được quyết định chỉ bởi các phần tử của chính nó, và không có thêm ràng buộc phụ thuộc vào thứ tự nhóm.

Một công thức có vẻ tự nhiên là:

```text
D[S] = tổng D[S bỏ T]
       trên mọi T không rỗng, T là tập con của S và T hợp lệ
D[rỗng] = 1
```

Nhưng công thức này chọn “nhóm đầu tiên” T trong khi phân hoạch không có nhóm đầu. Một phân hoạch có k nhóm có thể được liệt kê theo k! thứ tự, nên bị đếm nhiều lần.

Với ba đối tượng a, b, c và mọi nhóm đều hợp lệ:

- Phân hoạch một nhóm `{a,b,c}` có 1 thứ tự nhóm.
- Mỗi phân hoạch hai nhóm có 2 thứ tự nhóm.
- Phân hoạch ba nhóm đơn có 6 thứ tự nhóm.

Có 5 phân hoạch không nhãn, nhưng tổng số danh sách nhóm có thứ tự là `1 + 3*2 + 6 = 13`.

### 12.2. Nhóm chứa phần tử cố định

Với S không rỗng, chọn phần tử có chỉ số nhỏ nhất trong S, gọi là p. Trong mỗi phân hoạch, có duy nhất một nhóm chứa p.

Dùng công thức:

```text
D[S] = tổng D[S bỏ T]
       trên các T là tập con của S,
       T chứa p và T là một nhóm hợp lệ
D[rỗng] = 1
```

Từ một phân hoạch của S, nhóm T chứa p được xác định duy nhất. Bỏ nó cho một phân hoạch của phần còn lại. Ngược lại, ghép một nhóm T hợp lệ chứa p với một phân hoạch của phần còn lại tạo một phân hoạch của S.

Vì có phép đảo duy nhất, các trường hợp theo T không giao nhau và bao phủ mọi phân hoạch. Quy tắc chọn p được áp dụng lại ở trạng thái phần còn lại, tạo một biểu diễn chuẩn cho toàn bộ danh sách nhóm.

Nếu cần đúng k nhóm, thêm chiều số nhóm còn lại và cơ sở tương ứng. Nếu các nhóm có nhãn hoặc có vai trò khác nhau, quy tắc loại thứ tự nhóm này có thể làm mất những phương án thật; phải xét lại theo đề.

### 12.3. Biểu diễn chuẩn phải được kiểm tra ở cả hai phía

Một hạn chế tùy ý như “chỉ xét những nhóm T có mặt nạ nhỏ hơn phần còn lại” có thể loại cả đại diện của một số cấu trúc khi lặp nhiều cấp. Không được xem mọi quy tắc phá đối xứng là đúng.

Cần trả lời:

- Với mỗi đối tượng hợp lệ, vì sao có ít nhất một mô tả đạt quy tắc?
- Vì sao không thể có hai mô tả khác nhau cùng đạt quy tắc?

Hai câu hỏi lần lượt là tính đầy đủ và tính duy nhất của đại diện.

## 13. Đếm đối tượng và đếm chứng cứ của đối tượng

Một đối tượng có thể thỏa một tính chất theo nhiều cách.

Ví dụ chuỗi `000` có hai vị trí xuất hiện đoạn `00`, nhưng vẫn là một chuỗi. Nếu chọn vị trí xuất hiện rồi đếm các chuỗi tương ứng, kết quả là số cặp:

```text
(chuỗi, vị trí chứng minh có 00)
```

chứ không phải số chuỗi có ít nhất một đoạn `00`.

Các tình huống tương tự gồm:

- Một tập có nhiều phần tử có thể được chọn làm phần tử đặc biệt.
- Một chuỗi LCS có nhiều cách ghép các vị trí lặp trong hai đầu vào.
- Một kết quả cuối có thể nhận được qua nhiều thứ tự thao tác.
- Một cấu trúc có nhiều gốc hoặc hướng duyệt nếu đề không phân biệt chúng.

Đây là một cách chẩn đoán hữu ích: hãy viết chính xác chương trình đang sinh một đối tượng đơn hay một cặp gồm đối tượng và một lựa chọn phụ. Nếu lựa chọn phụ không thuộc danh tính lời giải mà vẫn tạo thêm nhánh cộng, có nguy cơ đếm trùng.

Không phải lựa chọn phụ nào cũng phải loại. Nếu đề thực sự hỏi số cặp, số cách ghép vị trí hoặc số lịch sử thao tác, nó là một phần hợp lệ của đối tượng đếm.

## 14. Một quy trình kiểm tra công thức trước khi cài đặt

### Bước 1: Định nghĩa tập lời giải

Viết một ví dụ có hai mô tả trông khác nhau và quyết định chúng là một hay hai lời giải. Nên có ít nhất một trường hợp phần tử trùng, thứ tự đổi hoặc phương án rỗng nếu chúng liên quan.

### Bước 2: Viết trạng thái bằng một câu

Nêu rõ các đối tượng mà mỗi ô đếm. Các giới hạn như “chỉ dùng i phần tử đầu”, “kết thúc bằng ký tự c” hoặc “đã xuất hiện mẫu chưa” phải nằm trong câu ấy.

### Bước 3: Liệt kê nhóm chuyển

Với mỗi nhóm, ghi điều kiện phân loại. Cố gắng chọn một thuộc tính được xác định duy nhất từ đối tượng cuối: có chứa chỉ số i không, ký hiệu cuối là gì, nhóm chứa phần tử nhỏ nhất là nhóm nào.

### Bước 4: Chứng minh đầy đủ và không giao nhau

Lấy một đối tượng hợp lệ bất kỳ và chỉ ra nhóm của nó. Nếu không chỉ ra được, có thể công thức thiếu trường hợp hoặc dùng một đặc trưng không thuộc đối tượng.

Sau đó giả sử một đối tượng thuộc hai nhóm và kiểm tra điều này có mâu thuẫn với đặc trưng phân loại không. Nếu không mâu thuẫn, phải xử lý phần giao hoặc đổi cách phân loại.

### Bước 5: Chứng minh ánh xạ nguồn và đích

Giải thích thao tác thêm một lựa chọn. Từ kết quả, có thể khôi phục nguồn duy nhất và lựa chọn đã thêm không? Nếu không, số phương án nguồn không tự bằng số đối tượng đích.

### Bước 6: Kiểm tra cơ sở và thứ tự

Mỗi cơ sở phải đếm đúng số đối tượng nhỏ nhất. Mỗi nguồn phải hoàn tất trước khi được dùng theo ý nghĩa công thức. Với bảng nén, xác định rõ nguồn thuộc giai đoạn cũ hay mới.

### Bước 7: Đánh giá độ phức tạp và miền số

Một công thức đúng nhưng có quá nhiều trạng thái hoặc chuyển vẫn không đạt yêu cầu bài thi. Đếm mọi tập con trong mọi mặt nạ có thể tạo `O(3^n)` cặp, dù mỗi phép kiểm tra bằng bit rất nhanh.

Số cách có thể tăng theo hàm mũ. Nếu đề yêu cầu phần dư, lấy mô-đun đúng chỗ; nếu yêu cầu chính xác, chọn kiểu hoặc cách biểu diễn đủ rộng. Không để tràn số che lấp lỗi đếm trùng khi tự thử.

## 15. Đối chiếu bằng vét cạn trên dữ liệu nhỏ

Không nên chỉ so với một cài đặt khác dùng cùng công thức. Hai chương trình có thể cùng lặp lại một lỗi mô hình. Một bộ đối chiếu bám sát định nghĩa giúp kiểm tra độc lập hơn.

### 15.1. Với tổ hợp tiền

Sau khi chuẩn hóa mệnh giá phân biệt, đệ quy theo loại. Ở loại i, thử số lượng từ 0 đến phần tổng còn lại chia cho mệnh giá i. Khi hết loại, nhận phương án nếu tổng còn lại bằng 0.

Mỗi nhánh lá xác định một vector số lượng duy nhất. Mệnh giá dương bảo đảm số lựa chọn hữu hạn và tổng còn lại không âm. Dùng tổng đích và số loại rất nhỏ khi tự đối chiếu.

Nếu muốn so thêm với bài dãy có thứ tự, có thể liệt kê các dãy đồng, rồi chuẩn hóa mỗi dãy thành vector số lượng và đưa vào một tập hợp. Số dãy có thể lớn hơn nhiều số vector, nhưng trên miền rất nhỏ cách này làm lộ rõ các nhóm biểu diễn trùng.

### 15.2. Với tập con chỉ số

Khi n nhỏ, duyệt mọi mặt nạ từ 0 đến `2^n - 1`, cộng các giá trị theo bit rồi đếm tổng bằng X. Mặt nạ biểu diễn bộ chỉ số, nên hai phần tử bằng nhau vẫn riêng biệt.

Bộ đối chiếu này không dựa vào chiều cập nhật tổng của DP, nên dễ phát hiện việc bản một chiều vô tình dùng lại một vị trí.

### 15.3. Giữ danh sách thay vì chỉ tổng số khi tìm lỗi

Nếu hai cách cho số lượng khác nhau, hãy in đối tượng trên miền nhỏ:

- Vector số lượng cho bài tổ hợp tiền.
- Mặt nạ chỉ số cho bài tập con.
- Chuỗi ký hiệu cho bài dãy.
- Danh sách đỉnh hoặc cạnh theo định nghĩa đường đi.

Sau đó tìm đối tượng bị thiếu hoặc xuất hiện nhiều lần. Một tổng số sai như 7 thay vì 5 chưa cho biết lỗi ở chuyển nào; một đối tượng cụ thể xuất hiện hai lần thường chỉ thẳng tới hai nhánh gây trùng.

Cũng có trường hợp thiếu một đối tượng và trùng một đối tượng khác khiến tổng số vẫn đúng. Vì vậy, trên dữ liệu rất nhỏ, so danh sách chuẩn hóa hoặc bảng số lần xuất hiện mạnh hơn chỉ so đáp án cuối.

## 16. Các ca nhỏ cần có

### 16.1. Tổ hợp tiền không xét thứ tự

| Danh sách mệnh giá đầu vào | X | Số tổ hợp | Điều được kiểm tra |
|---|---:|---:|---|
| `[2, 3]` | 0 | 1 | Tổ hợp rỗng |
| `[2]` | 3 | 0 | Tổng không tạo được |
| `[2]` | 4 | 1 | Được lặp mệnh giá |
| `[1, 2]` | 3 | 2 | Phân biệt tổ hợp và dãy có thứ tự |
| `[1, 2, 2]` | 3 | 2 | Bản sao mệnh giá không tạo loại mới |
| `[2, 3]` | 6 | 2 | Ba đồng 2 hoặc hai đồng 3 |
| `[5, 10]` | 3 | 0 | Mệnh giá vượt đích không đóng góp |

Với `{1, 2}`, X bằng 3, đáp án dãy có thứ tự là 3, nên đây là ca phân biệt được hai mô hình. Với X bằng 1 hoặc 2, các đáp án có thể trùng nhau và không phát hiện việc đổi vòng lặp sai mục tiêu.

### 16.2. Tập con chỉ số 0/1

| Mảng | X | Số tập | Điều được kiểm tra |
|---|---:|---:|---|
| `[]` | 0 | 1 | Tập rỗng |
| `[]` | 1 | 0 | Không có phần tử để tạo tổng dương |
| `[2]` | 4 | 0 | Không dùng lại cùng vị trí |
| `[1, 1, 2]` | 1 | 2 | Không loại trùng theo giá trị |
| `[1, 1, 2]` | 2 | 2 | Tập hai số 1 và tập chứa số 2 |
| `[0]` | 0 | 2 | Chọn hoặc bỏ vị trí giá trị 0 |
| `[0, 0, 1]` | 1 | 4 | Mỗi số 0 tạo thêm một lựa chọn độc lập |

### 16.3. Các trường hợp về biểu diễn trùng

| Bài toán | Ca thử | Kết quả cần hiểu |
|---|---|---|
| Chuỗi nhị phân dài 3 chứa `00` | `000`, `001`, `100` | 3 chuỗi, nhưng 4 cặp chuỗi và vị trí xuất hiện |
| LCS phân biệt theo chuỗi | `ab`, `ac` | Chỉ có chuỗi tối ưu `a`, dù có nhiều nhánh bỏ ký tự |
| LIS phân biệt theo chỉ số | `[1, 1, 2]` | 2 bộ chỉ số tối ưu, chỉ 1 dãy giá trị tối ưu |
| Phân hoạch 3 đối tượng không nhãn | Mọi nhóm không rỗng đều hợp lệ | 5 phân hoạch, 13 danh sách nhóm có thứ tự |
| Đường đi hình thoi | `s-a-t`, `s-b-t` | Phải cộng hai lịch sử khác nhau dù cùng đỉnh cuối |

Những ca này giúp xác định chương trình đang đếm đúng đối tượng hay đang đếm một biểu diễn giàu thông tin hơn đề yêu cầu.

## 17. Các tính chất biến đổi dữ liệu giúp tự kiểm tra

### 17.1. Với tổ hợp theo mệnh giá

Theo đúng mô hình của chương trình thứ nhất:

- Hoán vị danh sách đầu vào không làm đổi đáp án.
- Thêm một bản sao của một mệnh giá đã có không làm đổi đáp án.
- Thêm một mệnh giá lớn hơn X không làm đổi đáp án.
- Nhân mọi mệnh giá và X với cùng một số nguyên dương không làm đổi tập vector số lượng hợp lệ, nếu các giá trị vẫn trong miền kiểu.
- X bằng 0 luôn có một tổ hợp khi mọi mệnh giá dương và tập rỗng được phép.

Nếu chương trình thay đáp án khi chỉ thêm một bản sao mệnh giá, có thể nó đang coi các bản sao là những loại có danh tính riêng.

### 17.2. Với tập con chỉ số

Theo mô hình chương trình thứ hai:

- Hoán vị mảng không làm đổi số tập đạt tổng X, dù các mặt nạ cụ thể được đổi nhãn.
- Thêm một phần tử 0 làm số tập đạt mỗi tổng tăng gấp đôi, theo mô-đun nếu cần.
- Nếu n bằng 0, chỉ tổng 0 có một tập.
- Nếu mọi phần tử đều dương, tổng 0 chỉ có tập rỗng.
- Nếu lưu bảng cho toàn bộ miền tổng từ 0 đến tổng mảng, tổng số tập qua các tổng bằng `2^n`.

Điều kiện miền tổng trong tính chất cuối rất quan trọng. Nếu bảng chỉ lưu đến một đích X nhỏ hơn tổng mảng, tổng các ô trong bảng không cần bằng `2^n` vì có các tập có tổng nằm ngoài bảng.

Các quan hệ kiểm tra không thay cho chứng minh. Một công thức sai vẫn có thể thỏa vài quan hệ đơn giản; nên kết hợp chúng với vét cạn và các ví dụ phân biệt mô hình.
## 18. Khoanh vùng lỗi từ kết quả quan sát

Một đáp án lớn hơn mong đợi gợi ý đếm trùng hoặc sinh phương án không hợp lệ, nhưng cũng có thể do điều kiện đầu sai. Một đáp án nhỏ hơn gợi ý bỏ sót, đọc nguồn chưa hoàn tất hoặc tính toán bị tràn. Không nên suy nguyên nhân chỉ từ chiều sai của một con số.

| Triệu chứng | Câu hỏi nên kiểm tra |
|---|---|
| Đổi thứ tự các mệnh giá làm đổi số tổ hợp | Bảng có còn biểu diễn cùng giai đoạn và được khởi tạo lại đúng không? |
| Thêm mệnh giá trùng làm đáp án tăng | Bản sao là một loại mới theo đề hay cần chuẩn hóa? |
| Đếm tập con mất các cách có giá trị trùng | Có loại trùng những đối tượng chỉ số thật không? |
| Một phần tử duy nhất tạo được hai lần giá trị của nó | Chiều cập nhật có dùng lại chính vị trí hiện tại không? |
| Tập hợp không thứ tự bị đếm theo nhiều hoán vị | Đặc trưng “phần tử cuối” có thuộc danh tính lời giải không? |
| Đếm lời giải tối ưu lớn hơn số chuỗi phân biệt | Các ứng viên hòa có cùng tạo một chuỗi kết quả không? |
| Mọi đáp án đếm bằng 0 | Có thiếu một cơ sở hợp lệ với một cách rỗng không? |
| Trạng thái đích nhận đủ đóng góp nhưng đỉnh sau vẫn thiếu | Có đẩy giá trị trước khi nhận hết nguồn không? |
| Các ca nhỏ đúng nhưng dữ liệu lớn sai | Kiểm tra kiểu số, mô-đun và cận trước khi kết luận mô hình đúng |
| Chia đôi đáp án sửa một ca nhưng hỏng ca khác | Các lớp biểu diễn trùng có thực sự cùng kích thước không? |

### 18.1. Wrong Answer

Chọn một đầu vào nhỏ đủ liệt kê tay. Ghi danh sách đối tượng chuẩn và đối chiếu với những gì chương trình sinh. Nếu bị trùng, tìm hai lịch sử sinh cùng một đối tượng. Nếu thiếu, chọn một đối tượng bị thiếu và thử đi ngược công thức để xác định chuyển nào không bao phủ nó.

Cách đi ngược rất hữu ích: với một lời giải cụ thể, chương trình phải quyết định nhánh nguồn nào? Nếu có hai câu trả lời hợp lệ, công thức có nguy cơ trùng; nếu không có câu trả lời nào, công thức thiếu hoặc trạng thái chưa đúng.

### 18.2. Time Limit Exceeded

Sau khi xác nhận công thức đúng, đếm số trạng thái và tổng số chuyển. Tránh tạo mọi lịch sử rồi mới dùng một tập hợp để loại trùng nếu có thể sinh trực tiếp biểu diễn chuẩn với ít công việc hơn.

Dùng cấu trúc tập hợp để đối chiếu trên miền nhỏ rất hữu ích. Nhưng trong lời giải chính, lưu mọi kết quả để loại trùng có thể tốn thời gian và bộ nhớ theo số kết quả, thay vì theo số trạng thái DP.

### 18.3. Memory Limit Exceeded

Xem có lưu danh sách phương án trong mọi ô thay vì một số đếm hay không. Một ô chứa một tập các chuỗi không còn có chi phí hằng số như một ô số nguyên; tổng số chuỗi và độ dài của chúng cần được tính.

Nén bộ nhớ khi có thể, nhưng giữ nguyên giai đoạn nguồn. Một bản ít bộ nhớ mà đọc nhầm hàng hiện tại thay hàng trước có thể nhanh và gọn hơn nhưng đếm sai đối tượng.

### 18.4. Đáp án theo mô-đun

Khi tự kiểm tra những ca rất nhỏ, nên so số lượng chính xác nếu chúng nằm trong kiểu để thấy rõ một đối tượng bị đếm hai lần. Ở dữ liệu lớn, hai số đếm sai khác nhau vẫn có thể cùng phần dư, nên một lần khớp đáp án mô-đun không thay thế được chứng minh.

Nếu công thức có phép trừ phần giao, chuẩn hóa phần dư âm theo quy ước phù hợp. Nhưng trước khi sửa số học, phải chứng minh phần bị trừ thật sự là phần giao cần loại. Một phép trừ thực hiện hoàn hảo không cứu được công thức giao sai.

## 19. Bài tập tự kiểm tra

### Câu 1

Với các mệnh giá phân biệt `{1, 2}`, tổng 4, hãy liệt kê các tổ hợp không xét thứ tự và các dãy có thứ tự. Công thức phân loại theo đồng cuối đếm đối tượng nào?

### Câu 2

Đầu vào mệnh giá là `[2, 2]`, tổng 2. Nếu đề chỉ xét giá trị mệnh giá và cho dùng không giới hạn, đáp án là bao nhiêu? Nếu đây là hai đồ vật theo vị trí, mỗi đồ vật chọn một lần, đáp án đếm tập con chỉ số là bao nhiêu?

### Câu 3

Với `a = [0, 0, 1]`, đích 1, vì sao cập nhật mỗi phần tử 0 bằng cách nhân đôi số cách là đúng trong bài tập con chỉ số? Vì sao không chấp nhận mệnh giá 0 trong bài đổi tiền không giới hạn theo công thức đã học?

### Câu 4

Đếm chuỗi nhị phân dài 3 có ít nhất một cặp `00` liên tiếp. Vì sao cộng số chuỗi có `00` ở vị trí đầu với số chuỗi có `00` ở vị trí cuối cho kết quả sai? Hãy chỉ rõ đối tượng bị trùng.

### Câu 5

Một chương trình tính độ dài LCS đúng. Khi hai nguồn có cùng độ dài tối ưu, nó cộng số chuỗi tối ưu ở hai nguồn. Vì sao mẫu này chưa đủ để đếm các chuỗi LCS phân biệt? Dùng `A = "ab"`, `B = "ac"` làm ví dụ.

### Câu 6

Trong bài chia một tập thành các nhóm không nhãn, vì sao quy tắc “nhóm được lấy tiếp theo phải chứa phần tử nhỏ nhất của phần chưa chia” tránh đếm các thứ tự nhóm khác nhau? Cần chứng minh điều gì để quy tắc không bỏ sót?

### Câu 7

Đồ thị hình thoi có hai đường `s-a-t` và `s-b-t`. Có nên bỏ đóng góp từ b khi t đã được thăm qua a không? Nếu chỉ hỏi có đường hay không thì tình huống khác như thế nào?

### Câu 8

Một công thức sinh mọi lời giải hợp lệ ít nhất một lần và không sinh phương án không hợp lệ. Hai điều đó có đủ để cộng số lượng mọi nhánh không? Còn thiếu nghĩa vụ chứng minh nào?

## 20. Đáp án tự đối chiếu

### Câu 1

Ba tổ hợp là: bốn đồng 1; hai đồng 1 và một đồng 2; hai đồng 2. Năm dãy có thứ tự là `1111`, `112`, `121`, `211`, `22`.

Phân loại theo đồng cuối phân biệt các dãy có thứ tự. Với tổ hợp, một nhóm số lượng có thể được mô tả bằng nhiều lựa chọn đồng cuối nếu có nhiều mệnh giá được dùng, nên không trực tiếp cho một phân hoạch rời nhau.

### Câu 2

Bài tổ hợp theo giá trị có một cách dùng một đồng mệnh giá 2; đầu vào được chuẩn hóa còn một loại 2. Bài tập con chỉ số có hai cách: chọn vị trí 0 hoặc chọn vị trí 1. Khác biệt đến từ danh tính đối tượng, không phải giá trị tổng.

### Câu 3

Mỗi tập chỉ số cũ cho hai tập khác nhau: không chứa vị trí giá trị 0 hoặc có chứa vị trí ấy. Hai phần tử 0 tạo bốn lựa chọn độc lập, nên khi bắt buộc chọn số 1 có bốn tập đạt đích.

Với một loại tiền giá trị 0 được dùng không giới hạn, có thể thêm 0, 1, 2 hoặc nhiều đồng 0 mà tổng không đổi. Nếu số lượng đồng là một phần của tổ hợp, có vô hạn tổ hợp cho mỗi tổng vốn tạo được. Công thức hữu hạn và thứ tự giảm tổng không còn áp dụng như với mệnh giá dương.

### Câu 4

Nhóm đầu gồm `000`, `001`; nhóm cuối gồm `000`, `100`. Chuỗi `000` xuất hiện ở cả hai, nên cộng trực tiếp cho 4 thay vì 3. Có thể trừ phần giao đúng bằng một chuỗi, hoặc sinh từng chuỗi một lần rồi theo dõi cờ đã xuất hiện `00`.

### Câu 5

Hai nguồn có thể chứa cùng một chuỗi tối ưu. Với `ab` và `ac`, bỏ b hoặc bỏ c đều dẫn đến chuỗi `a`; cộng 1 với 1 cho 2 đường mô tả nhưng chỉ có một chuỗi LCS phân biệt. Cần xử lý giao hoặc thiết kế cách sinh chuỗi duy nhất, không chỉ sao chép mẫu cập nhật độ dài và số cách.

### Câu 6

Mỗi phân hoạch có duy nhất một nhóm chứa phần tử nhỏ nhất hiện tại. Nhóm ấy xác định duy nhất trường hợp T của chuyển, phần còn lại là một phân hoạch nhỏ hơn. Mọi phân hoạch đều có nhóm đó, nên không bị bỏ; hai lựa chọn T khác nhau không thể mô tả cùng một phân hoạch vì nhóm chứa phần tử cố định là duy nhất.

Lập luận dùng giả thiết nhóm không nhãn, không rỗng và tính hợp lệ của nhóm được xác định phù hợp với mô hình. Nếu đề có vai trò hoặc thứ tự nhóm riêng, cần xét lại.

### Câu 7

Không, nếu đếm đường đi thì hai lịch sử là hai đối tượng khác nhau và đều phải đóng góp. Nếu chỉ hỏi có tồn tại đường, một đường đã đủ chứng minh t đạt được; phép gộp là OR thay vì cộng số lượng. Thông tin cần giữ phụ thuộc mục tiêu bài toán.

### Câu 8

Chưa đủ. Đó là tính đầy đủ và tính hợp lệ, còn thiếu việc mỗi đối tượng được đếm đúng một lần. Cần chứng minh các nhóm cộng vào rời nhau hoặc có một phương pháp xử lý phần giao và các biểu diễn trùng đúng đắn.