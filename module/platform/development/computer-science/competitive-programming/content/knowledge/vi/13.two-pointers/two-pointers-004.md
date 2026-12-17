# Duy trì tần suất, tổng và số giá trị khác nhau trong cửa sổ

Một cửa sổ là một đoạn liên tiếp đang được thuật toán xét. Khi hai đầu thay đổi, bạn thường cần biết tổng các phần tử, số lần một giá trị xuất hiện và có bao nhiêu giá trị phân biệt. Nếu tính lại toàn bộ thông tin sau mỗi lần dịch, một ý tưởng hai con trỏ có thể trở thành bậc hai.

Thay vào đó, hãy xem mỗi lần dịch là một phép **thêm hoặc bỏ một lần xuất hiện**. Tổng thay đổi theo giá trị phần tử; tần suất thay đổi theo khóa; số giá trị phân biệt chỉ đổi khi một tần suất đi qua ranh giới 0.

Bài học trình bày cách duy trì ba đại lượng ấy, tách chúng khỏi quy tắc quyết định dịch con trỏ và kiểm tra các trạng thái trung gian. Ví dụ C++17 tìm đoạn dài nhất có không quá K giá trị khác nhau sẽ dùng cả ba thống kê, đồng thời cho thấy số âm không phá việc cập nhật tổng nhưng có thể phá một số điều kiện cửa sổ dựa trên tổng.

## 1. Định nghĩa cửa sổ trước khi định nghĩa biến thống kê

### 1.1. Dùng đoạn nửa mở để biểu diễn cả cửa sổ rỗng

Với dãy a có n phần tử đánh số từ 0, biểu diễn cửa sổ bằng `[left,right)`:

```text
0≤left≤right≤n.
```

Nó chứa các chỉ số left tới right−1, có độ dài right−left. Khi left=right, cửa sổ rỗng.

Một lần mở rộng bên phải thêm a[right] rồi tăng right. Một lần thu hẹp bên trái bỏ a[left] rồi tăng left. Chỉ đọc a[right] khi right<n và chỉ bỏ a[left] khi cửa sổ không rỗng.

Trong một vòng `for` mà biến index chỉ phần tử mới, sau khi thêm a[index], cửa sổ có thể được mô tả là `[left,index+1)`. Đừng trộn right là ranh giới sau cuối với right là chỉ số cuối được tính cả.

### 1.2. Bất biến thống kê

Với cửa sổ hiện tại W:

```text
frequency[x] = số vị trí trong W có giá trị x.
windowSum = tổng các phần tử trong W.
distinct = số khóa x có frequency[x]>0.
```

Nếu W rỗng:

```text
Mọi tần suất bằng 0.
windowSum=0.
distinct=0.
```

Tổng bằng 0 không tự chứng minh cửa sổ rỗng. `[3,−3]` và `[0]` đều không rỗng nhưng có tổng 0. Muốn biết rỗng, dùng các ranh giới hoặc độ dài.

### 1.3. Vị trí khác nhau có thể cùng một giá trị

Cửa sổ `[2,2,5]` có:

```text
Độ dài=3
frequency[2]=2
frequency[5]=1
distinct=2
windowSum=9.
```

Bỏ một số 2 chỉ giảm frequency[2] từ 2 xuống 1. Giá trị 2 vẫn hiện diện nên distinct vẫn bằng 2.

Đây là lý do một set khóa đơn thuần không đủ để biết khi nào được xóa một giá trị trong một cửa sổ có bản sao trùng. Bạn cần số lần xuất hiện còn lại.

## 2. Quy tắc thêm một phần tử

Giả sử thêm giá trị x vào cửa sổ:

```text
Nếu frequency[x]=0 trước khi thêm:
    distinct tăng 1
frequency[x] tăng 1
windowSum cộng x.
```

Chỉ sự kiện 0→1 làm xuất hiện một giá trị mới. Chuyển 1→2, 2→3 hoặc các mức dương khác không thay số khóa hiện diện.

| Tần suất cũ | Tần suất mới | Thay đổi distinct |
|---:|---:|---:|
| 0 | 1 | +1 |
| 1 | 2 | 0 |
| 5 | 6 | 0 |

Có thể tăng tần suất trước rồi kiểm tra nó bằng 1, hoặc kiểm tra tần suất cũ bằng 0 rồi tăng. Hai cách đều đúng nếu ngữ nghĩa được giữ nhất quán.

Không tăng distinct ở mọi lần thêm. Nếu cửa sổ nhận ba phần tử cùng giá trị, distinct phải là 1, không phải 3.

### 2.1. Tổng cập nhật cả khi x âm hoặc bằng 0

Thêm x nghĩa là `windowSum += x`, không phải cộng trị tuyệt đối. Với x âm, tổng giảm; với x=0, tổng không đổi dù độ dài cửa sổ tăng và tần suất 0 có thể thay đổi.

Số 0 là một khóa dữ liệu bình thường. Nó không phải dấu hiệu hết input hoặc một trạng thái “không có giá trị” trừ khi hợp đồng đề nêu riêng như vậy.

### 2.2. Thêm lần xuất hiện, không thêm khóa một cách mơ hồ

Khi dùng map hoặc bảng băm, toán tử [] có thể tạo khóa thiếu với số đếm bằng 0 rồi trả tham chiếu tới nó. Hành vi ấy phù hợp khi thật sự muốn cập nhật tần suất.

Nếu chỉ muốn kiểm tra có xuất hiện không, một phép truy cập chèn khóa thiếu có thể làm số mục của container khác số giá trị hiện diện. Điều này quan trọng nếu dùng size() để suy distinct.

Hãy phân biệt một lần đọc không đổi dữ liệu với một lần thêm phần tử vào cửa sổ. Bất biến tần suất phải bám vào các phần tử thật, không bám vào số khóa từng bị truy cập.

## 3. Quy tắc bỏ một phần tử

Giả sử x đang có ít nhất một lần trong cửa sổ và bỏ đúng một lần xuất hiện:

```text
frequency[x] giảm 1
Nếu frequency[x]=0 sau khi bỏ:
    distinct giảm 1
windowSum trừ x.
```

Chỉ sự kiện 1→0 làm một giá trị biến mất. Chuyển 3→2 hoặc 2→1 vẫn giữ giá trị hiện diện.

| Tần suất cũ | Tần suất mới | Thay đổi distinct |
|---:|---:|---:|
| 1 | 0 | −1 |
| 2 | 1 | 0 |
| 6 | 5 | 0 |

Nếu dùng cấu trúc ánh xạ, có thể xóa hẳn khóa khi tần suất về 0. Khi mọi khóa đang giữ đều có số đếm dương, size() tương ứng số giá trị phân biệt. Nếu giữ các khóa 0 để tái sử dụng, cần một biến distinct riêng và không được gọi size() là số giá trị trong cửa sổ.

### 3.1. Không xóa mọi bản sao khi chỉ bỏ một phần tử

Xóa khóa x khỏi bảng ngay khi đầu trái có giá trị x có thể làm mất các bản sao còn trong cửa sổ. Với `[2,2,5]`, bỏ phần tử đầu phải để lại `[2,5]`, không phải `[5]`.

Cần giảm số đếm trước rồi chỉ xóa khóa nếu không còn lần xuất hiện. Nếu dùng multiset, cũng phải phân biệt xóa một iterator với xóa theo khóa có thể loại mọi bản sao.

### 3.2. Trừ một số âm có thể làm tổng tăng

Với cửa sổ `[−2,5]`, tổng là 3. Bỏ −2 tạo `[5]`, tổng mới bằng 5:

```text
3−(−2)=5.
```

Đây là hành vi đúng. Không đặt một điều kiện rằng tổng phải giảm sau mọi lần bỏ nếu dữ liệu có thể âm.

Việc cập nhật số học vẫn đơn giản, nhưng quy tắc thuật toán dựa vào “thu hẹp làm tổng giảm” cần miền không âm. Tách hai ý ấy giúp tránh đổ lỗi cho biến tổng khi giả thiết dịch cửa sổ mới là phần sai.

### 3.3. Chỉ bỏ phần tử thật sự đang có

Tần suất không được âm trong mô hình cửa sổ. Nếu remove(x) gặp số đếm 0 hoặc khóa không có, đó là dấu hiệu ranh giới, thứ tự thao tác hoặc dữ liệu thống kê đã không khớp.

Không ép số đếm âm về 0 rồi tiếp tục như thể trạng thái đã được sửa. Hãy tìm lần đầu invariant bị phá: bỏ trước khi thêm, tăng left hai lần, hoặc dùng sai chỉ số phần tử ra.

Nếu có công cụ kiểm tra cục bộ, một kiểm tra tiền điều kiện ở hàm remove có thể giúp dừng ngay tại điểm sai. Nó hỗ trợ điều tra trên các ca đã chạy, không thay thế chứng minh ranh giới trên toàn miền.

## 4. Cửa sổ cố định: thay phần tử ra và vào

### 4.1. Một ví dụ theo dõi cả ba đại lượng

Xét a=`[2,2,5,−1,2]`, độ dài cửa sổ k=3:

| Cửa sổ theo chỉ số từ 1 | Các giá trị | Tổng | Tần suất khác 0 | distinct |
|---|---|---:|---|---:|
| `[1,3]` | `2,2,5` | 9 | 2:2, 5:1 | 2 |
| `[2,4]` | `2,5,−1` | 6 | 2:1, 5:1, −1:1 | 3 |
| `[3,5]` | `5,−1,2` | 6 | 5:1, −1:1, 2:1 | 3 |

Từ cửa sổ đầu sang cửa sổ thứ hai:

1. Bỏ một số 2: tần suất 2 từ 2 xuống 1, distinct chưa đổi; tổng từ 9 xuống 7.
2. Thêm −1: tần suất −1 từ 0 lên 1, distinct từ 2 lên 3; tổng từ 7 xuống 6.

Từ cửa sổ thứ hai sang thứ ba, phần tử ra và vào cùng là 2. Bỏ rồi thêm có thể làm distinct giảm tạm rồi tăng trở lại, nhưng thống kê cuối của cửa sổ mới vẫn đúng.

### 4.2. Quan sát ở đúng thời điểm

Sau khi bỏ phần tử cũ mà chưa thêm phần tử mới, cửa sổ tạm có k−1 phần tử. Sau khi thêm trước rồi chưa bỏ, nó có k+1 phần tử.

Cả hai thứ tự có thể dùng được nếu không đọc thống kê như kết quả của một cửa sổ k phần tử tại thời điểm tạm. Chỉ cập nhật đáp án hoặc xuất kết quả khi ranh giới và số phần tử đã đúng hợp đồng.

Nếu một điều kiện được kiểm tra ngay giữa hai thao tác, thứ tự có thể ảnh hưởng luồng thuật toán. Cần biết trạng thái tạm mang ý nghĩa nào, không chỉ rằng sau hai phép toán tổng có vẻ đúng.

### 4.3. Giới hạn của việc tính lại

Mỗi lần dịch có một phần tử ra và một phần tử vào, nên tổng có thể cập nhật bằng số thao tác hằng. Tần suất cập nhật theo chi phí container.

Tính lại tổng và distinct bằng một vòng duyệt k phần tử cho mỗi cửa sổ cần O(nk) công việc trong trường hợp xấu nhất. Đây có thể là một đối chứng nhỏ, nhưng không phải bản tuyến tính chỉ vì hai ranh giới đều dịch một bước.

## 5. Ví dụ chính: đoạn dài nhất có không quá K giá trị khác nhau

### 5.1. Đề bài đầy đủ

Cho n số nguyên và một số K. Chọn một đoạn liên tiếp không rỗng có không quá K giá trị phân biệt, sao cho độ dài lớn nhất. Nếu nhiều đoạn dài như nhau, chọn đoạn bắt đầu sớm nhất.

In bốn số:

```text
length l r sum
```

l,r là chỉ số đầu vào bắt đầu từ 1, tính cả hai đầu. sum là tổng các phần tử trong đoạn đã chọn; nó chỉ mô tả kết quả, không phải tiêu chí tối ưu thứ hai.

Nếu không có đoạn không rỗng phù hợp, in:

```text
0 0 0 0
```

Dữ kiện minh họa:

```text
1≤n≤200000
0≤K≤n
−10⁹≤a[i]≤10⁹
Có đúng một bộ dữ liệu.
```

K=0 không cho phép bất kỳ đoạn không rỗng nào. Dãy có số âm vẫn hợp lệ; điều kiện được dùng để dịch cửa sổ là số giá trị phân biệt, không phải tổng.

Ca tự kiểm tra:

```text
Input
7 2
1 2 1 3 3 2 2

Output
4 4 7 10
```

Đoạn từ vị trí 4 tới 7 gồm `3,3,2,2`, có hai giá trị khác nhau, độ dài 4 và tổng 10. Không có đoạn dài hơn thỏa điều kiện.

### 5.2. Ý tưởng hai con trỏ cùng hướng

Duyệt từng đầu phải index:

1. Thêm a[index] vào thống kê.
2. Trong khi distinct>K, bỏ a[left] và tăng left.
3. Sau khi hợp lệ, xét cửa sổ `[left,index+1)` làm ứng viên.

Khi thêm một phần tử, distinct không thể giảm. Khi bỏ một phần tử, distinct không thể tăng. Tính chất này đúng bất kể giá trị dương, âm hay 0, vì đang nói về sự hiện diện của khóa.

Không phải mọi cửa sổ con đều cần được xét làm ứng viên dài nhất. Với một đầu phải, nếu đã tìm đầu trái sớm nhất hợp lệ thì đó là đoạn dài nhất kết thúc tại đầu phải ấy.

### 5.3. Truy vết dữ liệu mẫu

Bảng ghi trạng thái sau khi đã thu hẹp để hợp lệ. left dùng chỉ số từ 1; cửa sổ kết thúc tại r hiện tại.

| r | Giá trị thêm | left cuối | Cửa sổ | distinct | Tổng | Độ dài tốt nhất tới đó |
|---:|---:|---:|---|---:|---:|---:|
| 1 | 1 | 1 | `1` | 1 | 1 | 1 |
| 2 | 2 | 1 | `1,2` | 2 | 3 | 2 |
| 3 | 1 | 1 | `1,2,1` | 2 | 4 | 3 |
| 4 | 3 | 3 | `1,3` | 2 | 4 | 3 |
| 5 | 3 | 3 | `1,3,3` | 2 | 7 | 3 |
| 6 | 2 | 4 | `3,3,2` | 2 | 8 | 3 |
| 7 | 2 | 4 | `3,3,2,2` | 2 | 10 | 4 |

Tại r=4, bỏ vị trí 1 chứa 1 chỉ làm tần suất 1 từ 2 xuống 1, distinct vẫn là 3. Cần bỏ tiếp vị trí 2 chứa 2, làm khóa 2 biến mất, mới còn hai giá trị.

Đây là ca cụ thể cho thấy “bỏ một phần tử” không đồng nghĩa distinct luôn giảm 1.

## 6. Tách thao tác thống kê thành một giao diện nhỏ

### 6.1. Hợp đồng của bộ thống kê

Một cấu trúc WindowStats có thể cung cấp:

```text
add(x): thêm đúng một lần xuất hiện x.
remove(x): bỏ đúng một lần x; yêu cầu x hiện có.
sum(): tổng các lần xuất hiện đang giữ.
distinct(): số khóa có tần suất dương.
```

Nó không quyết định left hoặc index nên dịch lúc nào. Phần thuật toán giữ ranh giới và gọi các thao tác tương ứng.

Tách hai vai trò giúp kiểm tra độc lập. Nếu thống kê của một chuỗi thêm/bỏ nhỏ đã sai, chưa cần đổi tiêu chí tối ưu. Nếu thống kê đúng nhưng cửa sổ bị thu quá xa, xem điều kiện và ranh giới của thuật toán.

### 6.2. Đọc distinct từ đâu?

Có hai thiết kế nhất quán:

- Chỉ giữ khóa có tần suất dương và dùng size() của map làm số giá trị phân biệt.
- Duy trì biến distinct riêng qua các sự kiện 0→1, 1→0, bất kể có xóa khóa 0 hay không.

Mã dưới đây dùng biến riêng và xóa khóa 0 để thể hiện rõ các chuyển trạng thái, đồng thời giữ số mục theo số khóa hiện diện. Có thể bỏ một phần dữ liệu trùng nếu đã hiểu bất biến; không cần giữ cả hai chỉ để tăng số biến.

Nếu đọc [] để tra một khóa thiếu rồi không thêm phần tử thật, nó có thể tạo khóa 0. Trong thiết kế dùng size(), thao tác đọc ấy làm distinct suy ra sai. Dùng find cho các phép đọc không muốn thay đổi dữ liệu.

## 7. Cài đặt C++17 hoàn chỉnh

```cpp
#include <iostream>
#include <map>
#include <vector>
using namespace std;

class WindowStats {
public:
    void add(long long value) {
        int& count = frequency[value];
        if (count == 0) {
            ++distinctCount;
        }
        ++count;
        total += value;
    }

    void remove(long long value) {
        // Tiền điều kiện: value đang có trong cửa sổ.
        auto position = frequency.find(value);
        --position->second;
        total -= value;
        if (position->second == 0) {
            --distinctCount;
            frequency.erase(position);
        }
    }

    int distinct() const {
        return distinctCount;
    }

    long long sum() const {
        return total;
    }

private:
    map<long long, int> frequency;
    int distinctCount = 0;
    long long total = 0;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, limit;
    cin >> n >> limit;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    WindowStats window;
    int left = 0;
    int bestLength = 0;
    int bestLeft = 0;
    int bestRight = 0;  // Ranh giới phải nửa mở của đoạn tốt nhất.
    long long bestSum = 0;

    for (int index = 0; index < n; ++index) {
        window.add(values[index]);
        while (window.distinct() > limit) {
            window.remove(values[left]);
            ++left;
        }

        int length = index + 1 - left;
        if (length > 0 &&
            (length > bestLength ||
             (length == bestLength && left < bestLeft))) {
            bestLength = length;
            bestLeft = left;
            bestRight = index + 1;
            bestSum = window.sum();
        }
    }

    if (bestLength == 0) {
        cout << "0 0 0 0\n";
    } else {
        cout << bestLength << ' ' << bestLeft + 1 << ' '
             << bestRight << ' ' << bestSum << '\n';
    }
    return 0;
}
```

### 7.1. Cửa sổ rỗng khi K=0

Sau khi thêm một phần tử, distinct ít nhất 1 nên vòng while bỏ dần tới khi không còn phần tử. left có thể thành index+1, tạo cửa sổ `[index+1,index+1)` rỗng, tổng 0 và distinct 0.

While dừng ở đó vì limit không âm. Nó không đọc tiếp values[left] khi cửa sổ đã rỗng. Điều kiện length>0 ngăn ghi nhận rỗng như một đoạn hợp lệ; trạng thái bestLength=0 cuối cùng được chuyển thành bốn số đánh dấu theo đề.

Không kiểm tra window.sum()==0 để xác định rỗng. Dãy `[0]` với K=1 có một đoạn không rỗng hợp lệ, phải được xét bình thường.

### 7.2. Tổng gắn với đúng đoạn đã chọn

Khi cập nhật đoạn tốt nhất, chương trình lưu ngay window.sum() cùng hai ranh giới. Sau đó cửa sổ tiếp tục thay đổi, nhưng bestSum vẫn mô tả đoạn đã ghi nhận.

Không in tổng của cửa sổ cuối cùng nếu nó không phải đoạn tốt nhất. Tương tự, không lưu một tham chiếu tới trạng thái đang thay đổi rồi coi đó là ảnh chụp của ứng viên cũ.

Vì quy tắc hòa chỉ ưu tiên đầu sớm nhất, không chọn đoạn tổng lớn hơn trong các đoạn cùng độ dài nếu đầu của nó muộn hơn. Tổng là thông tin đầu ra, không phải mục tiêu tối ưu bổ sung.

## 8. Chứng minh thuật toán cửa sổ

### 8.1. Thống kê luôn khớp các ranh giới

Ban đầu cửa sổ rỗng, mọi tần suất và tổng bằng 0. Khi thêm a[index], các công thức add mô tả đúng cửa sổ mở rộng.

Mỗi lượt while bỏ đúng phần tử ở left, cập nhật thống kê rồi tăng left. Những phần tử khác không đổi, nên tần suất, tổng và distinct tiếp tục đúng với cửa sổ mới.

Sau khi while dừng, distinct≤K. Bất biến thống kê và điều kiện hợp lệ vì vậy cùng đúng tại thời điểm đọc ứng viên.

### 8.2. Không bỏ mất một đầu trái có thể tạo đoạn dài hơn

Một đầu trái bị loại khi cửa sổ từ nó tới đầu phải đang có hơn K giá trị phân biệt. Khi kéo đầu phải xa hơn, tập giá trị của đoạn với cùng đầu trái chỉ có thể giữ nguyên hoặc lớn hơn.

Vì vậy, đầu trái ấy cũng không thể hợp lệ cho bất kỳ đầu phải sau nào. Thu hẹp không bỏ một đầu trái có thể trở lại tốt về sau.

Trong một lượt, while chỉ bỏ khi còn vi phạm và dừng ngay lúc đạt điều kiện. Mọi đầu trái trước left đều đã bị chứng minh không hợp lệ cho đầu phải hiện tại; `[left,index+1)` là cửa sổ hợp lệ dài nhất kết thúc ở index.

### 8.3. Đủ các ứng viên tối ưu và quy tắc hòa

Mọi đoạn không rỗng có một đầu phải. Với mỗi đầu phải, cửa sổ được xét có độ dài ít nhất mọi đoạn hợp lệ kết thúc ở đó. Do đó chọn dài nhất trong các cửa sổ ấy đạt độ dài tối ưu toàn cục.

Nếu một đoạn đạt độ dài tối ưu nhưng bắt đầu sớm nhất, tại đầu phải của nó không thể có một cửa sổ hợp lệ dài hơn, vì sẽ vượt độ dài tối ưu. Nó vì thế được thể hiện trong các ứng viên. So sánh left khi bằng độ dài giữ đúng quy tắc hòa.

Nếu K=0, không có đoạn không rỗng hợp lệ nên không ứng viên nào được ghi, đúng đầu ra đặc biệt.

### 8.4. Kết thúc và số thao tác

index tăng từ 0 tới n−1. left chỉ tăng và không vượt index+1 sau bước thu hẹp. Tổng số lần add là n; tổng số lần remove không vượt n.

Có hai vòng lặp lồng nhau về cú pháp nhưng không có n lần xóa cho mỗi index một cách độc lập. Mỗi lần xuất hiện được thêm và bỏ nhiều nhất một lần, nên phần dịch cửa sổ chỉ có O(n) thao tác thống kê.

Mức thời gian của các thao tác ấy còn phụ thuộc cấu trúc tần suất, không tự là O(n) với mọi container.

## 9. Cấu trúc tần suất và tài nguyên

### 9.1. Map trong mã hiện tại

Mỗi add hoặc remove cần thao tác theo khóa có chi phí logarit theo số khóa hiện diện. Một cận tổng của mã là O(n log(n+1)) thời gian, bộ nhớ O(n+d) gồm dãy đầu vào và d khóa của cửa sổ, với d≤n.

Cửa sổ sau khi đã hợp lệ có d≤K, nhưng ngay sau thêm có thể có K+1 khóa trước khi thu hẹp. Nếu K=0, vẫn có một khóa tạm trong lúc xử lý phần tử mới. Dự toán đỉnh cần tính trạng thái tạm, không chỉ lúc đọc kết quả.

Tần suất một giá trị không vượt n, nên int 32 bit thông dụng đủ. Tổng có độ lớn không vượt n×`10⁹≤2×10¹⁴`, nên dùng long long. Mọi cửa sổ tạm sau khi thêm cũng chỉ chứa các phần tử của dãy, không cần miền lớn hơn cận này.

### 9.2. Bảng băm

Có thể thay map bằng unordered_map mà giữ nguyên các quy tắc 0→1, 1→0 và tổng. Khi các thao tác có chi phí trung bình hằng dưới giả thiết phù hợp, toàn bộ phần cửa sổ có thời gian trung bình O(n).

Không mô tả đó là bảo đảm xấu nhất tuyến tính không điều kiện. Phân bố khóa bất lợi và chi phí tổ chức bảng cần được xem trong môi trường bài. Reserve không tự loại mọi trường hợp bất lợi.

Việc đổi container không thay thế chứng minh hai con trỏ. Nếu remove xóa tất cả bản sao hoặc add tăng distinct sai, một bảng nhanh hơn chỉ tạo cùng đáp án sai nhanh hơn.

### 9.3. Mảng trực tiếp hoặc nén tọa độ

Nếu giá trị là số nguyên trong một miền nhỏ M, vector tần suất có thể cho add và remove hằng. Phải tính cả chi phí khởi tạo O(M) và O(M) bộ nhớ, không chỉ n.

Với giá trị âm hoặc lớn, có thể nén các giá trị xuất hiện về d hạng, giữ dãy theo thứ tự vị trí. Dùng hạng làm chỉ số tần suất, nhưng windowSum vẫn phải cộng và trừ giá trị gốc, vì hạng không giữ tổng.

Nén thường cần O(n log n) tiền xử lý; phần quét theo hạng có thể O(n). Không xóa phần tử trùng khỏi dãy đang xử lý, chỉ khử trùng bảng ánh xạ.

### 9.4. Chi phí ghi log và tính lại trạng thái

Nếu mỗi lần add hoặc remove đều in toàn bộ bảng, thời gian có thể lớn hơn nhiều thiết kế thao tác chính. Nếu mỗi lượt lại tính distinct bằng cách duyệt mọi khóa, bạn cũng chưa tận dụng cập nhật qua ranh giới 0.

Log cục bộ nên nhắm vào một cửa sổ nhỏ hoặc một lần chuyển sai. Đánh giá tài nguyên của bản chuẩn bị nộp với log không cần đã được tắt; không dùng thời gian của bản in dày làm bằng chứng trực tiếp cho thuật toán không log.

Mã và đáp án trong bài là hướng dẫn cùng tự đối chiếu bằng lập luận, chưa có tuyên bố đã biên dịch, benchmark hoặc nhận verdict của một hệ thống chấm.

## 10. Mở rộng thống kê mà không làm đổi ý nghĩa

### 10.1. Đếm số giá trị xuất hiện ít nhất hai lần

Ngoài distinct, có thể giữ repeated là số khóa có tần suất≥2:

- Thêm x làm repeated tăng khi tần suất chuyển 1→2.
- Bỏ x làm repeated giảm khi chuyển 2→1.
- Những chuyển khác không làm đại lượng ấy đổi.

Đây là cùng một nguyên tắc: xác định mốc tần suất làm điều kiện của khóa chuyển từ sai sang đúng hoặc ngược lại. Không cần duyệt lại mọi khóa sau mỗi lần dịch.

### 10.2. Số cặp bằng nhau trong cửa sổ

Nếu muốn biết số cặp vị trí có cùng giá trị, một khóa có tần suất f đóng góp `f(f−1)/2`.

Khi thêm một lần x với tần suất cũ f, nó tạo f cặp mới với các lần x trước đó. Khi bỏ một lần x với tần suất cũ f, nó bỏ f−1 cặp chứa lần xuất hiện ấy.

Chọn kiểu số đủ rộng cho tổng cặp và biểu thức trung gian. Với n=200000, số cặp có thể gần 20 tỷ dù chỉ có một khóa duy nhất.

### 10.3. Đếm các cửa sổ thay vì chọn dài nhất

Sau khi thu hẹp để có không quá K giá trị, mọi đoạn kết thúc tại index và bắt đầu từ left tới index đều là các cửa sổ con hợp lệ. Có index−left+1 đoạn không rỗng như vậy.

Muốn đếm mọi đoạn có không quá K giá trị khác nhau có thể cộng lượng này cho mỗi đầu phải, với chứng minh đầu trái trước left không hợp lệ như đã trình bày.

Đó là mục tiêu khác với chỉ cập nhật đoạn dài nhất. Với yêu cầu đúng K, một hướng là lấy số đoạn không quá K trừ số đoạn không quá K−1 khi K dương; cần định nghĩa và xử lý K=0 riêng theo miền đoạn không rỗng.

Không dùng một lượng cộng tối đa 1 cho mỗi đầu phải trong bài đếm, vì có thể có nhiều đầu trái hợp lệ.

## 11. Kiểm thử từng thao tác và cả lời giải

### 11.1. Kiểm tra bộ thống kê độc lập

Chuỗi thao tác cục bộ:

| Thao tác | Các giá trị còn lại | Tổng | distinct |
|---|---|---:|---:|
| Bắt đầu | Rỗng | 0 | 0 |
| Thêm 2 | `2` | 2 | 1 |
| Thêm 2 | `2,2` | 4 | 1 |
| Thêm −1 | `2,2,−1` | 3 | 2 |
| Bỏ một 2 | `2,−1` | 1 | 2 |
| Bỏ −1 | `2` | 2 | 1 |
| Bỏ 2 | Rỗng | 0 | 0 |

Bộ thống kê không lưu thứ tự, nên bảng chỉ liệt kê các lần xuất hiện. Thuật toán cửa sổ mới chịu trách nhiệm bỏ đúng phần tử ở biên theo trình tự.

Nếu cùng giá trị được thêm rồi bỏ một lần, trạng thái phải trở lại như trước. Nếu mọi phần tử được bỏ hết, tổng và distinct trở về 0, không còn khóa dương. Những kiểm tra này hỗ trợ phát hiện thiếu cập nhật nhưng chưa chứng minh mọi lần sử dụng thống kê có đúng ranh giới.

### 11.2. Ca độc lập cho bài chính

| Dãy | K | Output `length l r sum` | Điều cần kiểm tra |
|---|---:|---|---|
| `[5]` | 0 | `0 0 0 0` | Không có cửa sổ không rỗng hợp lệ |
| `[0]` | 1 | `1 1 1 0` | Tổng 0 khác rỗng |
| `[2,2,2]` | 1 | `3 1 3 6` | Nhiều bản sao, distinct vẫn 1 |
| `[1,2,1,3,3,2,2]` | 2 | `4 4 7 10` | Thu hẹp nhiều lần và gom khóa trùng |
| `[−5,−5,2]` | 1 | `2 1 2 -10` | Số âm và tối ưu độ dài, không tối ưu tổng |
| `[1,2,3]` | 2 | `2 1 2 3` | Hai đoạn cùng độ dài, chọn bắt đầu sớm |
| `[1,2,3]` | 3 | `3 1 3 6` | Toàn dãy hợp lệ |
| `[1000000000,1000000000,1000000000]` | 1 | `3 1 3 3000000000` | Tổng vượt 32 bit |

Ở dãy toàn âm, một tổng ít âm hơn không được ưu tiên nếu đoạn ấy ngắn hơn. Kiểm tra đúng mục tiêu trước khi kết luận một output có tổng nhỏ là sai.

### 11.3. Đối chiếu bằng duyệt mọi đoạn nhỏ

Với n nhỏ, duyệt từng đầu trái, mở rộng đầu phải và xây một bảng tần suất mới cho đầu trái ấy. Đối với từng đoạn, tính tổng, distinct và so theo độ dài, đầu trái.

Bản chậm có O(n²) đoạn. Nếu distinct được cập nhật hằng theo một miền nhỏ, phần thống kê có thể đủ đơn giản để đối chiếu. Không cần sao chép quy tắc thu hẹp của bản nhanh vào đối chứng, vì chính quy tắc đó có thể là phần cần kiểm tra.

Khi lệch, lưu đầu vào và ứng viên hai bên, xác minh tính hợp lệ của đầu mút rồi tính tổng, distinct trực tiếp. Một output khác không chỉ là số độ dài: sum và l,r cũng cần khớp đoạn đã chọn.

### 11.4. Kiểm tra trạng thái giữa nhiều lần gọi

Nếu một công cụ gọi bộ thống kê hoặc lời giải nhiều lần, cần tạo lại hoặc xóa đúng trạng thái. Một map còn tần suất cũ và total chưa về 0 có thể làm ca sau sai dù từng ca chạy riêng đúng.

Đề chính chỉ có một bộ; muốn thử nhiều ca, công cụ cục bộ phải điều phối từng ca theo giao diện rõ. Không tự thêm số test vào chương trình nộp khi định dạng gốc không có.

## 12. Những lỗi thường gặp và câu hỏi điều tra

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| distinct tăng theo độ dài dù có trùng | Có tăng ở mọi lần add thay vì chỉ 0→1 không? |
| Bỏ một bản sao làm mất cả khóa | Có giảm tần suất rồi mới xóa khi về 0 không? |
| Bảng có nhiều khóa nhưng cửa sổ ít giá trị | Có giữ khóa 0 hoặc vô tình chèn qua [] trong phép đọc không? |
| Tổng tăng khi bỏ số âm bị coi là lỗi | Cập nhật có đúng phép trừ x không; giả thiết thuật toán có nhầm với không âm không? |
| Chỉ số trái đi quá đầu phải | Điều kiện dừng có xử lý cửa sổ rỗng và K=0 không? |
| Độ dài đúng nhưng tổng hoặc chỉ số sai | Có lưu đồng thời thống kê và ranh giới của cùng ứng viên không? |
| TLE dù mỗi con trỏ chỉ tăng | Chi phí tra, tính lại distinct, sao chép hoặc log có bị bỏ sót không? |
| Sai ở tổng lớn | total, bestSum hoặc phép cộng trung gian có đủ miền không? |

Verdict chỉ định hướng, không tự xác nhận một nguyên nhân trong bảng. Dùng ca nhỏ và ý nghĩa từng biến để tìm bước đầu không còn mô tả cửa sổ thật. Sửa quy tắc chung rồi kiểm tra lại các chuyển 0→1, 1→0 và những chuyển tần suất dương không qua 0.

## 13. Bài tập tự đối chiếu

1. Cửa sổ `[2,2,5]` có độ dài, tổng và distinct lần lượt là gì?
2. Khi thêm một giá trị đã xuất hiện ba lần, distinct có tăng không?
3. Khi bỏ một giá trị có tần suất cũ bằng 1, phải thay đổi những đại lượng nào?
4. Vì sao dùng size() của map không đúng với distinct nếu giữ cả khóa có tần suất 0?
5. Thêm và bỏ cùng giá trị có thể làm distinct tạm đổi nhưng cuối cùng không đổi trong một lần dịch cố định không?
6. Trong bài chính, dữ liệu âm có phá tính đơn điệu của số giá trị phân biệt khi mở rộng không?
7. Với `[−5,−5,2]`, K=1, vì sao không chọn đoạn `[2]` dù tổng 2 lớn hơn −10?
8. Khi K=0, tại sao không được dùng tổng 0 để nhận cửa sổ rỗng là đáp án hợp lệ?
9. Nếu nén giá trị thành hạng để dùng mảng tần suất, có được cộng hạng vào windowSum không?

### Gợi ý đối chiếu

1. Độ dài 3, tổng 9, distinct 2.
2. Không. Tần suất 3→4 không làm một khóa mới xuất hiện.
3. Giảm tần suất về 0, giảm distinct 1, trừ đúng giá trị khỏi tổng và xóa khóa nếu thiết kế chỉ giữ khóa dương.
4. Size còn tính khóa từng có hoặc từng được truy cập, không chỉ khóa có lần xuất hiện trong cửa sổ hiện tại.
5. Có. Bỏ bản sao cuối làm 1→0 rồi thêm lại làm 0→1; chỉ đọc kết quả sau khi cửa sổ đã đúng kích thước.
6. Không. Thêm một phần tử không thể làm tập khóa nhỏ đi. Nó có thể làm tổng giảm, nhưng tổng không điều khiển phép thu hẹp ở bài này.
7. Mục tiêu đầu tiên là độ dài lớn nhất. Đoạn hai phần tử −5 dài hơn và hợp lệ; sum chỉ là dữ liệu phải in của đoạn đã chọn.
8. Đề chỉ nhận đoạn không rỗng; trạng thái rỗng là một bước nội bộ và kết quả không có được biểu diễn riêng bằng bốn số 0.
9. Không. Hạng giữ bằng nhau và thứ tự nhưng không giữ tổng; dùng nó làm chỉ số tần suất, còn tổng dùng giá trị gốc.

Hãy xem mỗi lần dịch cửa sổ như một thay đổi có hợp đồng: thêm hoặc bỏ đúng một lần xuất hiện, cập nhật tổng và chỉ đổi số khóa ở ranh giới tần suất 0. Khi thống kê và ranh giới luôn khớp, quy tắc hai con trỏ có thể được chứng minh và kiểm thử riêng, giúp lời giải vừa đúng vừa có chi phí rõ ràng.