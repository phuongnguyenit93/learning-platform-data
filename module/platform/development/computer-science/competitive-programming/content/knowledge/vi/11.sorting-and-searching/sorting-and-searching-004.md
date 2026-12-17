# Nén tọa độ và ánh xạ giữa giá trị với thứ hạng

Một bài có thể chỉ chứa 200.000 giá trị nhưng mỗi giá trị lớn tới `10¹²`, âm hoặc cách nhau rất xa. Nếu tạo một mảng cho toàn bộ miền số, bộ nhớ có thể vượt giới hạn dù số phần tử thực tế không lớn.

**Nén tọa độ** thay mỗi giá trị xuất hiện bằng một chỉ số nhỏ theo thứ tự đã sắp xếp. Khi bài chỉ cần quan hệ bằng nhau, nhỏ hơn hoặc lớn hơn, ta có thể dùng các chỉ số ấy để quản lý dữ liệu mà vẫn giữ đúng thông tin cần thiết.

Tuy nhiên, hạng không phải giá trị gốc. Nén giữ thứ tự và quan hệ bằng nhau, không tự giữ tổng, hiệu hay khoảng cách. Bài học hướng dẫn xây hai chiều ánh xạ, xử lý phần tử trùng, truy vấn có ngưỡng chưa xuất hiện và chọn phạm vi nén cho dữ liệu tĩnh hoặc đã biết trước.

## 1. Khi nào cần nghĩ tới nén tọa độ?

### 1.1. Số giá trị được dùng nhỏ hơn rất nhiều miền tiềm năng

Giả sử có n≤200.000 số trong khoảng từ `−10¹²` tới `10¹²`. Muốn đếm số lần xuất hiện bằng mảng trực tiếp, việc cộng một hằng để bỏ dấu âm vẫn để lại khoảng hai nghìn tỷ chỉ số có thể có.

Điều đáng chú ý là số giá trị phân biệt thực sự không vượt n. Nếu chỉ cần quản lý những giá trị ấy, có thể thay một miền rất rộng bằng d chỉ số, với d là số giá trị phân biệt.

Nén có thể giúp:

- Dùng mảng tần suất thay cho bảng theo miền số gốc.
- Tạo chỉ số cho cây Fenwick, cây đoạn hoặc bảng trạng thái phụ thuộc thứ tự.
- Quản lý các thời điểm hoặc tọa độ đã được biết trước.
- Trả lại giá trị gốc sau khi tìm một hạng hoặc một vị trí trong cấu trúc.

Nén không tự cung cấp thuật toán cho mọi yêu cầu. Nó là một bước biểu diễn để cấu trúc dữ liệu phù hợp với số đối tượng thật sự cần giữ.

### 1.2. Không phải mọi khóa số lớn đều cần nén

Nếu chỉ cần kiểm tra tồn tại hoặc gắn một số đếm với khóa, một map hoặc bảng băm có thể phù hợp. Nếu khóa nằm trong một miền nhỏ, mảng trực tiếp có thể đơn giản hơn.

Nén đặc biệt hữu ích khi vừa cần miền chỉ số nhỏ vừa cần thứ tự giữa các giá trị. Nhưng nó thường có bước sắp xếp và cần biết tập giá trị có thể dùng; phải tính chi phí tiền xử lý và vòng đời ánh xạ.

Đừng nén theo thói quen nếu bài không cần và nó làm các quan hệ số học khó giải thích hơn. Chọn từ thao tác của bài và ràng buộc thực tế.

## 2. Định nghĩa hạng một cách nhất quán

### 2.1. Sắp xếp các giá trị phân biệt

Cho dãy gốc a. Tạo danh sách các giá trị khác nhau theo thứ tự tăng:

```text
coordinates[0] < coordinates[1] < ... < coordinates[d−1].
```

Trong bài này, dùng **hạng từ 1**:

```text
rank(coordinates[j]) = j+1.
```

Hạng thuộc 1..d, còn chỉ số vector coordinates thuộc 0..d−1. Hai quy ước chỉ khác một đơn vị nhưng phải được ghi rõ khi lấy giá trị ngược.

Với một bài dùng hạng từ 0, cũng có thể làm nhất quán. Không cần đổi sang từ 1 trừ khi cấu trúc hoặc công thức được chọn cần nó. Ví dụ cây Fenwick thường thuận tiện với chỉ số bắt đầu từ 1.

### 2.2. Một ví dụ có giá trị âm, lớn và trùng

Dãy gốc:

```text
[-1000000000000, 7, 7, 1000000000000, 42]
```

Danh sách phân biệt:

```text
[-1000000000000, 7, 42, 1000000000000]
```

Ánh xạ:

| Giá trị gốc | Hạng từ 1 | Chỉ số trong coordinates |
|---:|---:|---:|
| −1.000.000.000.000 | 1 | 0 |
| 7 | 2 | 1 |
| 42 | 3 | 2 |
| 1.000.000.000.000 | 4 | 3 |

Dãy hạng theo **đúng thứ tự vị trí ban đầu** là:

```text
[1,2,2,4,3].
```

Ta sắp xếp bản danh sách dùng làm bảng ánh xạ, không tự sắp xếp dãy vị trí gốc. Nếu thuật toán còn cần thứ tự ban đầu, dãy hạng phải giữ thứ tự ấy.

Hai số 7 nhận cùng hạng 2, nhưng vẫn là hai lần xuất hiện. Nén giá trị phân biệt không có nghĩa xóa các bản sao khỏi dữ liệu đang đếm.

### 2.3. Hạng không phải vị trí đầu tiên trong dãy gốc

Trong ví dụ, 42 có hạng 3 nhưng xuất hiện ở vị trí 5 của đầu vào. Hạng đếm vị trí giữa các **giá trị phân biệt đã sắp**, không phải vị trí trong dãy ban đầu.

Hạng cũng không tự là vị trí trong dãy đã sắp có cả phần tử trùng. Ví dụ giá trị lớn nhất có hạng 4 nhưng là phần tử thứ 5 khi sắp đầy đủ năm lần xuất hiện.

Phân biệt ba khái niệm:

```text
Vị trí gốc của một lần xuất hiện.
Hạng của một giá trị phân biệt.
Thứ tự của một lần xuất hiện trong tập có tính số lượng trùng.
```

Chọn nhầm một trong ba có thể làm chương trình dùng đúng container nhưng trả sai đối tượng.

## 3. Xây ánh xạ bằng C++17

### 3.1. Sắp xếp rồi loại trùng

```cpp
#include <algorithm>
#include <vector>

std::vector<long long> coordinates = values;
std::sort(coordinates.begin(), coordinates.end());
coordinates.erase(
    std::unique(coordinates.begin(), coordinates.end()),
    coordinates.end());
```

Sau khi sắp xếp, các giá trị bằng nhau nằm liên tiếp. `unique` đưa các giá trị cần giữ về phần đầu và trả ranh giới mới về mặt logic; nó không tự giảm size của vector. `erase` xóa phần đuôi ngoài ranh giới ấy.

Không gọi unique trên một dãy chưa được gom các bản sao phù hợp rồi cho rằng đã loại mọi giá trị lặp. Chức năng của bước này phải khớp với thứ tự đã chuẩn bị.

coordinates là một bản sao có mục đích. Nếu bài không cần giữ dãy gốc, có thể tổ chức khác, nhưng phải biết phần nào còn cần để tạo tần suất hoặc hạng theo vị trí.

### 3.2. Từ giá trị đã có sang hạng

```cpp
auto position = std::lower_bound(coordinates.begin(),
                                 coordinates.end(), value);
int rank = static_cast<int>(position - coordinates.begin()) + 1;
```

Công thức đúng khi value thật sự có trong coordinates và số lượng d vừa int theo ràng buộc bài.

Trong vòng nén chính các phần tử được dùng tạo coordinates, điều kiện tồn tại được bảo đảm. Nếu hàm nhận một giá trị tùy ý, phải kiểm tra:

```cpp
bool exists = position != coordinates.end() && *position == value;
```

Lower bound trả vị trí chèn nếu giá trị vắng mặt. Không dùng vị trí ấy như hạng của một giá trị đã được đăng ký rồi ghi vào bảng tần suất tùy ý.

### 3.3. Từ hạng về giá trị gốc

Với hạng r hợp lệ trong 1..d:

```cpp
long long originalValue = coordinates[r - 1];
```

Danh sách coordinates chính là chiều ánh xạ ngược. Không cần một map thứ hai cho việc tra theo hạng liên tục.

Nếu r=0 hoặc r=d+1 là giá trị đánh dấu của một thuật toán, chúng không tự trở thành chỉ số hợp lệ để đọc. Kiểm tra miền trước khi chuyển sang `r−1` và truy cập vector.

### 3.4. Chi phí xây dựng

- Sao chép dữ liệu: O(n) thời gian và O(n) vùng lưu theo thiết kế trên.
- Sắp xếp: O(n log n) thời gian theo quy mô n tăng.
- Loại trùng: O(n) thời gian.
- Tìm hạng của n phần tử bằng lower_bound: O(n log d) lần so sánh, với cách viết đầy đủ ở trường hợp nhỏ có thể dùng log(d+1).

Tổng thường được mô tả O(n log n), bộ nhớ O(n) cho danh sách và các cấu trúc theo hạng cần giữ. Nếu các khóa là chuỗi hoặc cấu trúc có so sánh không hằng, cần tính thêm chi phí nội dung khóa.

## 4. Chứng minh những quan hệ được giữ

### 4.1. Bằng nhau

Nếu x=y, cả hai trỏ tới cùng một phần tử duy nhất trong danh sách phân biệt, nên nhận cùng hạng.

Nếu hai giá trị nhận cùng hạng, ánh xạ ngược tại hạng ấy chỉ có một giá trị, nên x=y. Vì vậy:

```text
x = y khi và chỉ khi rank(x) = rank(y).
```

Điều này cho phép dùng một ô tần suất cho một giá trị mà vẫn cộng đủ các lần xuất hiện của nó.

### 4.2. Thứ tự

coordinates tăng nghiêm ngặt, nên giá trị nhỏ hơn đứng trước và có chỉ số nhỏ hơn. Với các giá trị thuộc miền đã nén:

```text
x < y khi và chỉ khi rank(x) < rank(y).
x ≤ y khi và chỉ khi rank(x) ≤ rank(y).
```

Các phép kiểm tra thứ tự có thể dùng hạng thay giá trị, miễn khóa và miền tra được chuẩn bị đúng.

### 4.3. Thông tin theo vị trí ban đầu vẫn giữ nếu ánh xạ từng phần tử

Khi gán `compressed[i]=rank(a[i])`, không thay vị trí i. Mọi cặp vị trí i,j vẫn có quan hệ `a[i]<a[j]` tương ứng `compressed[i]<compressed[j]`.

Đây là cơ sở dùng nén trong các bài nghịch thế hoặc truy vấn theo thứ tự giá trị mà vẫn quan tâm thứ tự đầu vào. Không nhầm bước xây coordinates đã sắp với việc được phép đảo dãy đang xử lý.

## 5. Những quan hệ không được tự thay bằng hạng

### 5.1. Tổng và hiệu

Với các giá trị 2, 5, 6, hạng lần lượt là 1, 2, 3. Ta có:

```text
2 + 5 không bằng 6,
nhưng
1 + 2 bằng 3.
```

Do đó, nén theo thứ tự rồi thay mọi số trong bài tổng bằng hạng có thể tạo một nghiệm không tồn tại.

Tương tự, hiệu hai hạng không bằng hiệu hai giá trị. Các tọa độ 10, 11, 1000 có hạng 1, 2, 3; hai khoảng liền kề trong hạng đều có độ dài 1, nhưng khoảng cách gốc lần lượt là 1 và 989.

Nếu bài tính tổng giá trị, dùng hạng làm chỉ số còn giá trị gốc vẫn là dữ liệu để cộng. Nếu bài tính khoảng cách, lấy lại tọa độ gốc hoặc giữ trọng số khoảng trống.

### 5.2. Quan hệ chia hết, chẵn lẻ và đơn vị đo

Hạng không tự giữ giá trị theo mô-đun, tính chẵn lẻ, tỷ lệ hoặc một đơn vị vật lý. Hạng 4 chỉ có nghĩa giá trị đứng thứ tư trong danh sách phân biệt, không có nghĩa tọa độ là 4 mét hay thời điểm 4 giây.

Không áp công thức số học lên hạng trừ khi công thức thật sự nói về thứ tự hoặc số lượng vị trí phân biệt. Phải xác định đại lượng đang dùng trong chứng minh.

### 5.3. Độ dài hợp các đoạn cần khoảng trống gốc

Giả sử cần tính độ dài hợp các đoạn nửa mở `[left,right)`. Sau khi nén mọi đầu mút thành coordinates, một ô phủ giữa hai mốc kề nhau cần độ dài:

```text
coordinates[j+1] − coordinates[j].
```

Không đếm mỗi khoảng hạng là một đơn vị chiều dài. Khoảng `[10,1000)` dài 990, không phải 1 chỉ vì hai đầu nhận hai hạng kề nhau.

Nếu bài hỏi số điểm nguyên được phủ bởi các đoạn đóng, ngữ nghĩa đầu mút và cách biểu diễn khác với độ dài liên tục. Có thể cần biến đổi đầu mút hoặc thêm mốc, nhưng phải chứng minh theo đề và kiểm tra tràn khi cộng 1. Không tự thêm x−1 và x+1 vào mọi bài nén.

## 6. Truy vấn có ngưỡng chưa xuất hiện trong dữ liệu

### 6.1. Không cần mọi ngưỡng trở thành một hạng thật

Giả sử coordinates là:

```text
[-1000000000000, 7, 42, 1000000000000].
```

Muốn đếm giá trị từ 8 tới `10¹²`, đầu mút 8 không có trong danh sách. Không vì vậy mà bài không trả lời được.

Dùng hai ranh giới theo chỉ số từ 0:

```text
left  = lower_bound(coordinates, A)  // đầu tiên ≥A
right = upper_bound(coordinates, B)  // đầu tiên >B.
```

Những giá trị phân biệt nằm trong `[A,B]` có chỉ số nửa mở `[left,right)`. left và right là ranh giới, có thể bằng d; không gọi chúng là hạng của A hoặc B nếu các ngưỡng không có trong danh sách.

### 6.2. Kết hợp bảng tần suất từ hạng 1

Gọi frequency[r] là số phần tử gốc có hạng r. Đặt:

```text
countPrefix[0] = 0
countPrefix[r] = frequency[1] + ... + frequency[r].
```

Vì chỉ số coordinates j tương ứng hạng j+1, các giá trị trong `[left,right)` tương ứng các hạng left+1 tới right. Số lần xuất hiện là:

```text
countPrefix[right] − countPrefix[left].
```

Công thức không cần truy cập coordinates[right], nên right=d vẫn hợp lệ khi countPrefix có d+1 ô.

Nhiều lỗi một đơn vị đến từ việc đổi hai ranh giới sang hạng rồi cộng trừ theo trí nhớ. Hãy viết ra đoạn nửa mở của chỉ số và đoạn đóng của hạng để xác nhận công thức.

### 6.3. Không tự dùng B+1

Dùng upper_bound(B) thể hiện trực tiếp điều kiện lớn hơn B. Thay bằng lower_bound(B+1) chỉ có ý nghĩa phù hợp trong một miền số nguyên và khi phép cộng biểu diễn được.

Ở một bài có B gần giới hạn kiểu, B+1 có thể tràn. Với khóa không có một giá trị kế tiếp tự nhiên, phép thay còn không được định nghĩa theo cùng ý nghĩa. Chọn ranh giới trực tiếp tránh tạo giá trị mới không cần thiết.

Nếu A>B, khoảng rỗng theo hợp đồng thông thường; trả 0 hoặc xử lý theo đề trước khi lấy hiệu có thể âm.

## 7. Phần tử thứ k khác với giá trị có hạng k

### 7.1. Tần suất làm thay đổi vị trí theo số lần xuất hiện

Với dãy:

```text
[-1000000000000,7,7,42,1000000000000,-1000000000000]
```

các hạng có tần suất:

| Hạng | Giá trị gốc | Tần suất | Tổng tần suất đến hạng |
|---:|---:|---:|---:|
| 1 | −1.000.000.000.000 | 2 | 2 |
| 2 | 7 | 2 | 4 |
| 3 | 42 | 1 | 5 |
| 4 | 1.000.000.000.000 | 1 | 6 |

Phần tử thứ 3 trong dãy đã sắp có cả bản sao trùng là 7. Giá trị có hạng phân biệt 3 lại là 42.

### 7.2. Tìm hạng chứa lần xuất hiện thứ k

Nếu `1≤k≤n`, tìm hạng r nhỏ nhất sao cho:

```text
countPrefix[r] ≥ k.
```

Mọi lần xuất hiện trước hạng r chỉ có countPrefix[r−1] phần tử, ít hơn k. Thêm tần suất của hạng r đạt hoặc vượt k, nên phần tử thứ k có giá trị coordinates[r−1].

Đây là một lần tìm vị trí đầu đạt ngưỡng trên một dãy tổng tần suất không giảm. Trong cấu trúc động, cùng ý nghĩa có thể được hỗ trợ bằng một phương pháp tìm theo tổng phù hợp; không tự gán chi phí của bảng tĩnh cho mọi cập nhật.

Kiểm tra k thuộc miền trước. Nếu k>n, lower_bound có thể trả vị trí sau bảng, không được tiếp tục đọc tọa độ như một phần tử thật.

## 8. Ví dụ hoàn chỉnh: đếm khoảng và trả giá trị thứ k

### 8.1. Đề bài

Cho dãy n số nguyên, không có cập nhật. Có hai loại truy vấn:

```text
1 A B : in số lần xuất hiện có giá trị thuộc đoạn đóng [A,B].
        Nếu A>B, in 0.
2 k   : in giá trị của phần tử thứ k khi sắp tất cả n lần xuất hiện
        theo thứ tự tăng; nếu k>n, in NONE.
```

Giới hạn minh họa:

```text
1 ≤ n,q ≤ 200 000
−10¹² ≤ a[i],A,B ≤ 10¹²
1 ≤ k ≤ 10⁹
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, q; n số; rồi q truy vấn. Mỗi truy vấn tạo đúng một dòng kết quả. Phần tử trùng được đếm đủ; không in hạng thay cho giá trị gốc của truy vấn loại 2.

Ca tự kiểm tra:

```text
Input
6 8
-1000000000000 7 7 42 1000000000000 -1000000000000
1 -1000000000000 7
1 8 999999999999
2 3
2 6
2 7
1 8 41
1 42 7
2 1
```

Tự tính bằng cách sắp đầy đủ sáu lần xuất hiện trước khi xem phần đối chiếu.

### 8.2. Đáp án tự đối chiếu

```text
4
1
7
1000000000000
NONE
0
0
-1000000000000
```

Truy vấn đầu có hai số âm lớn và hai số 7, tổng số lượng là 4. Truy vấn thứ hai chỉ chứa 42. Phần tử thứ 3 là 7, thứ 6 là `10¹²`; không có phần tử thứ 7.

Khoảng [8,41] không có giá trị nào. Khoảng [42,7] rỗng do hai đầu ngược theo hợp đồng. Phần tử thứ 1 là giá trị nhỏ nhất, không phải hạng 1 được in nguyên số 1.

### 8.3. Cài đặt C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    vector<long long> coordinates = values;
    sort(coordinates.begin(), coordinates.end());
    coordinates.erase(unique(coordinates.begin(), coordinates.end()),
                      coordinates.end());

    const int distinct = static_cast<int>(coordinates.size());
    vector<int> frequency(distinct + 1, 0);
    for (long long value : values) {
        int rank = static_cast<int>(
            lower_bound(coordinates.begin(), coordinates.end(), value)
            - coordinates.begin()) + 1;
        ++frequency[rank];
    }

    vector<int> countPrefix(distinct + 1, 0);
    for (int rank = 1; rank <= distinct; ++rank) {
        countPrefix[rank] = countPrefix[rank - 1] + frequency[rank];
    }

    for (int query = 0; query < q; ++query) {
        int type;
        cin >> type;
        if (type == 1) {
            long long lower, upper;
            cin >> lower >> upper;
            if (lower > upper) {
                cout << 0 << '\n';
                continue;
            }

            int left = static_cast<int>(
                lower_bound(coordinates.begin(), coordinates.end(), lower)
                - coordinates.begin());
            int right = static_cast<int>(
                upper_bound(coordinates.begin(), coordinates.end(), upper)
                - coordinates.begin());
            cout << countPrefix[right] - countPrefix[left] << '\n';
        } else {
            int k;
            cin >> k;
            if (k > n) {
                cout << "NONE\n";
                continue;
            }

            auto position = lower_bound(countPrefix.begin() + 1,
                                        countPrefix.end(), k);
            int rank = static_cast<int>(position - countPrefix.begin());
            cout << coordinates[rank - 1] << '\n';
        }
    }
    return 0;
}
```

Đề chỉ có hai loại truy vấn hợp lệ nên nhánh else là loại 2. k dương theo đầu vào; kiểm tra k>n loại trường hợp không có phần tử trước khi lấy giá trị ngược.

Giá trị gốc và đầu mút dùng long long vì có độ lớn tới `10¹²`. Tần suất và tổng tần suất không vượt n≤200000, nên int 32 bit thông dụng đủ. Nếu thay dữ liệu thành trọng số lớn hoặc cập nhật tổng số lượng vượt n, phải tính lại cận kiểu của bảng.

### 8.4. Tính đúng và tài nguyên

frequency[r] nhận đúng một lần tăng cho mỗi phần tử có giá trị coordinates[r−1], nên giữ đủ số lần xuất hiện. countPrefix cộng đúng số phần tử của những hạng đầu.

Với truy vấn loại 1, hai ranh giới chọn đúng các hạng nằm trong khoảng. Hiệu hai tổng tần suất vì vậy đếm đúng mọi phần tử và không đếm giá trị ngoài miền.

Với loại 2 hợp lệ, hạng nhỏ nhất có tổng tần suất đạt k chứa đúng vị trí thứ k. Ánh xạ ngược trả giá trị gốc của hạng ấy.

Tiền xử lý O(n log n), mỗi truy vấn O(log(d+1)), tổng thời gian O(n log(n+1)+q log(d+1)). Vì n≥1 nên d≥1, biểu thức vẫn tính được công việc mỗi truy vấn ở trường hợp nhỏ. Bộ nhớ O(n+d), tính cả dãy gốc, tọa độ và hai bảng theo hạng.

Bài có thể giải một số truy vấn bằng cách tìm trực tiếp trên dãy đã sắp đầy đủ. Mục đích của phiên bản này là thể hiện ánh xạ hai chiều và việc lưu tần suất theo miền nén, một nền tảng cho các cấu trúc theo hạng khác.

Mã và đáp án là hướng dẫn cùng tự đối chiếu bằng lập luận; chưa có tuyên bố đã biên dịch, đo tài nguyên hoặc nhận verdict của hệ thống chấm.

## 9. Dữ liệu cập nhật và phạm vi nén

### 9.1. Khi biết trước mọi giá trị sẽ xuất hiện

Nếu có thao tác gán phần tử thành một giá trị mới và được đọc trước toàn bộ thao tác, có thể:

1. Thu các giá trị ban đầu.
2. Thu thêm mọi giá trị mới trong thao tác cập nhật.
3. Sắp và loại trùng toàn bộ tập ấy.
4. Tạo cấu trúc theo hạng và xử lý lại các thao tác theo thứ tự gốc.

Đọc trước để chuẩn bị ánh xạ không cho phép thực hiện cập nhật sai thứ tự. Phải giữ danh sách thao tác và replay đúng trình tự nếu ngữ nghĩa phụ thuộc trạng thái.

Các giá trị chỉ dùng làm đầu mút truy vấn thường không cần trở thành hạng thật nếu trả lời bằng lower/upper bound trên miền đã chứa mọi giá trị có thể được lưu.

### 9.2. Thêm giá trị chưa có có thể đổi hạng cũ

Nếu coordinates đang là `[10,100]` với hạng 1,2, thêm 50 làm hạng của 100 thành 3. Một cây hoặc mảng cũ đang lưu theo hạng 2 không tự chuyển đóng góp ấy sang vị trí mới.

Không chèn giá trị mới vào giữa coordinates rồi tiếp tục dùng nguyên cấu trúc theo hạng cũ. Cần xây lại có căn cứ, biết trước tập giá trị hoặc chọn cấu trúc động hỗ trợ miền khóa theo yêu cầu.

Trường hợp giá trị mới luôn lớn hơn mọi giá trị cũ có một quan hệ đặc biệt, nhưng vẫn cần xem cấu trúc có hỗ trợ tăng kích thước đúng hay không. Đừng mở rộng thành bảo đảm cho mọi luồng trực tuyến.

### 9.3. Ánh xạ thuộc một ngữ cảnh

Hạng 2 của bộ này có thể là 7, của bộ khác là `10¹²`. Không giữ tần suất hoặc cache theo hạng từ bộ cũ mà dùng với coordinates mới.

Nếu tái sử dụng vùng nhớ, đặt lại trạng thái theo miền đang có hiệu lực và giữ cặp bảng ánh xạ với cấu trúc phụ của cùng bài. Nén không tự giải quyết lỗi trạng thái cũ.

## 10. Nhiều chiều và các ô khoảng trống

### 10.1. Nén riêng từng trục không làm mọi bảng hai chiều nhỏ

Với các điểm (x,y), có thể nén x và y riêng để giữ thứ tự theo từng trục. Nếu mỗi trục có d giá trị, tạo một ma trận d×d vẫn có thể cần O(d²) ô, rất lớn dù chỉ có n điểm đầu vào.

Phải phân biệt số điểm thật với tích số tọa độ phân biệt. Cấu trúc thưa hoặc xử lý theo thứ tự có thể cần thiết, tùy thao tác của bài. Chỉ nói “đã nén” chưa đủ để kết luận bộ nhớ phù hợp.

### 10.2. Điểm và khoảng giữa hai điểm là hai đối tượng

Một danh sách d đầu mút tạo d vị trí điểm, nhưng chỉ có d−1 khoảng liên tiếp nằm giữa chúng. Nếu mỗi ô trạng thái biểu diễn một đoạn `[coordinates[j],coordinates[j+1])`, chỉ số và độ dài ô phải được thiết kế cho khoảng, không cho điểm.

Phần cuối không có coordinates[d] để tạo khoảng tiếp theo. Đừng cấp phát d ô rồi tự đọc mốc sau phần tử cuối.

Khi cần giữ độ dài, mỗi khoảng phải kèm hiệu tọa độ gốc. Khi chỉ cần thứ tự sự kiện tại điểm, có thể không cần khoảng trống. Mô hình quyết định dữ liệu nào phải giữ sau nén.

## 11. Kiểm thử ánh xạ và điều kiện áp dụng

### 11.1. Những tính chất có thể kiểm tra trực tiếp

Sau khi nén đúng các giá trị đầu vào:

```text
coordinates.size() bằng số giá trị phân biệt.
coordinates tăng nghiêm ngặt.
Mọi rank(a[i]) thuộc 1..d.
coordinates[rank(a[i])−1] bằng a[i].
a[i]<a[j] tương đương rank(a[i])<rank(a[j]).
```

Các tính chất này giúp tìm lỗi xây ánh xạ và quy ước một đơn vị. Chúng không chứng minh mọi thuật toán phía sau dùng hạng đúng ý nghĩa.

Ví dụ, ánh xạ có thể hoàn toàn đúng nhưng chương trình vẫn cộng các hạng thay giá trị gốc, làm sai bài tổng.

### 11.2. Ca có mục đích

Nên thử các ca độc lập:

- Mọi phần tử bằng nhau: d=1, tần suất phải bằng n.
- Có cả âm, 0 và số lớn.
- Thứ tự đầu vào khác thứ tự giá trị.
- Ngưỡng truy vấn nằm giữa hai giá trị, không xuất hiện trong dữ liệu.
- Ngưỡng nhỏ hơn mọi giá trị hoặc lớn hơn mọi giá trị.
- Khoảng chỉ chứa một giá trị có nhiều lần xuất hiện.
- k nằm ở đầu, cuối một khối tần suất và k>n nếu được yêu cầu.
- Nhiều bộ độc lập dùng các tập tọa độ khác nhau trong công cụ hoặc đề có nhiều bộ.

Với ví dụ chính, lời giải đối chứng nhỏ có thể duyệt từng phần tử cho truy vấn khoảng và sắp một bản đầy đủ để lấy thứ k. Bản đối chứng không cần tự dùng lại ánh xạ nén đang bị nghi ngờ.

### 11.3. Khi kết quả chấm sai hoặc vượt tài nguyên

Nếu Wrong Answer, xác nhận trước bạn đang in giá trị gốc hay hạng, có giữ bản sao trùng và có xử lý ngưỡng vắng mặt đúng không. Kiểm tra cả miền chỉ số 0-based của coordinates với hạng 1-based của frequency.

Nếu Runtime Error, kiểm tra lower_bound hoặc truy vấn k có trả ranh giới sau cùng rồi bị giải tham chiếu không. Nếu MLE, xem kích thước bảng sau nén: O(d²) vẫn có thể quá lớn. Nếu TLE, xem có gọi tìm tuyến tính cho mỗi phần tử hoặc xây lại ánh xạ nhiều lần không cần thiết không.

Verdict chỉ định hướng. Tạo ca nhỏ hợp lệ và chỉ ra bước đầu tiên vi phạm một tính chất ánh xạ hoặc ngữ nghĩa của bài trước khi sửa.

## 12. Bài tập tự đối chiếu

1. Dãy `[100,5,100,-2]` có coordinates và dãy hạng từ 1 là gì?
2. Hai lần xuất hiện bằng nhau nhận cùng hạng có nghĩa chỉ được đếm một lần không?
3. Nếu ngưỡng A không có trong coordinates, lower_bound(A) đang biểu diễn điều gì?
4. Vì sao phần tử thứ k trong dãy có trùng không luôn là coordinates[k−1]?
5. Khoảng tọa độ gốc [10,1000) dài bao nhiêu? Nén hai đầu thành hai hạng kề nhau có thay độ dài thành 1 không?
6. Thêm một giá trị mới nằm giữa các tọa độ cũ có thể ảnh hưởng một cây Fenwick theo hạng ra sao?
7. Nén riêng hai trục có bảo đảm ma trận theo tích hai số hạng dùng được bộ nhớ không?
8. Với chỉ số ranh giới left,right từ 0 và countPrefix theo hạng 1, vì sao công thức đếm là countPrefix[right]−countPrefix[left]?

### Gợi ý đối chiếu

1. coordinates là `[-2,5,100]`; dãy hạng giữ thứ tự gốc là `[3,2,3,1]`.
2. Không. Một ô tần suất có thể nhận nhiều lần tăng; khử trùng bảng tọa độ không khử các lần xuất hiện đầu vào.
3. Số giá trị phân biệt nhỏ hơn A, đồng thời là vị trí đầu tiên không nhỏ hơn A hoặc d. Nó không tự là hạng thật của A.
4. Hạng phân biệt bỏ qua số lượng trùng; phải dùng tần suất tích lũy để xác định khối chứa lần xuất hiện thứ k.
5. Dài 990. Hạng giữ thứ tự, không giữ đơn vị khoảng cách; cần dùng hiệu mốc gốc.
6. Hạng các giá trị phía sau có thể dịch, làm đóng góp cũ nằm sai chỉ số nếu không xây lại hoặc có thiết kế khác.
7. Không. Mỗi trục có thể tới n hạng, tích vẫn là n² ô.
8. Các chỉ số `[left,right)` tương ứng hạng left+1..right, chính là phần sau prefix[left] và tới prefix[right].

Hãy coi nén tọa độ là một ánh xạ có những tính chất cụ thể: giữ thứ tự, giữ bằng nhau và có chiều ngược qua danh sách phân biệt. Giữ riêng giá trị gốc khi bài cần số học, chuẩn bị đúng miền giá trị sẽ dùng và đối chiếu quy ước chỉ số với cấu trúc phía sau. Nhờ đó, miền số rộng có thể được quản lý bằng một vùng chỉ số nhỏ mà không đổi yêu cầu bài toán.