# Sử dụng lower bound, upper bound và tìm vị trí chèn

Khi tìm kiếm trên một dãy đã sắp xếp, câu hỏi thường không chỉ là “x có tồn tại không?”. Bạn có thể cần phần tử đầu tiên không nhỏ hơn x, phần tử cuối không lớn hơn x, số lần xuất hiện của x hoặc số giá trị nằm trong một khoảng.

`lower_bound` và `upper_bound` trả về **ranh giới chia dãy thành hai phần**. Hiểu ranh giới giúp dùng đúng với phần tử trùng, giá trị không tồn tại và vị trí sau phần tử cuối, đồng thời suy ra nhiều truy vấn mà không cần viết riêng mỗi kiểu tìm kiếm.

Bài học dùng C++17 làm ngôn ngữ chính, có đối chiếu với `bisect` của Python. Trọng tâm là ý nghĩa, điều kiện áp dụng, xử lý đầu mút và công việc thật sự phải làm sau khi đã tìm vị trí chèn.

## 1. Hai ranh giới trên dãy tăng không giảm

Giả sử a có n phần tử và đã được sắp tăng không giảm. Dùng chỉ số từ 0.

### 1.1. Lower bound

Đặt:

```text
L(x) = chỉ số đầu tiên p sao cho a[p] ≥ x,
       hoặc n nếu không có phần tử như vậy.
```

Khi đó:

```text
Các vị trí [0,L(x)) có giá trị < x.
Các vị trí [L(x),n) có giá trị ≥ x.
```

Với thứ tự số tăng thông thường, đây là ý nghĩa của `std::lower_bound` trên phạm vi phù hợp. Hàm trả iterator tại ranh giới, không tự trả một cờ xác nhận bằng x. [Nguồn: cppreference — lower_bound](https://en.cppreference.com/w/cpp/algorithm/lower_bound.html).

### 1.2. Upper bound

Đặt:

```text
R(x) = chỉ số đầu tiên p sao cho a[p] > x,
       hoặc n nếu không có phần tử như vậy.
```

Khi đó:

```text
Các vị trí [0,R(x)) có giá trị ≤ x.
Các vị trí [R(x),n) có giá trị > x.
```

Với cùng thứ tự tăng, đó là ý nghĩa của `std::upper_bound`. Nó trả vị trí sau mọi lần xuất hiện bằng x, nếu x có trong dãy. [Nguồn: cppreference — upper_bound](https://en.cppreference.com/w/cpp/algorithm/upper_bound.html).

### 1.3. Một bảng ví dụ có phần tử trùng

Xét:

```text
Chỉ số:  0  1  2  3  4  5
Giá trị: 1  2  2  2  5  8
```

| x | L(x) | R(x) | Phần bằng x theo chỉ số nửa mở |
|---:|---:|---:|---|
| 0 | 0 | 0 | Rỗng `[0,0)` |
| 1 | 0 | 1 | `[0,1)` |
| 2 | 1 | 4 | `[1,4)` |
| 3 | 4 | 4 | Rỗng `[4,4)` |
| 8 | 5 | 6 | `[5,6)` |
| 9 | 6 | 6 | Rỗng `[6,6)` |

Với x=2, lower bound đứng trước ba số 2, upper bound đứng sau chúng. Với x=3, không có phần tử bằng 3 nhưng cả hai vẫn có một vị trí ranh giới hợp lệ là 4.

Ranh giới thuộc 0..n. Chỉ số phần tử để đọc thuộc 0..n−1. Việc hai miền khác nhau là nguồn của nhiều lỗi truy cập cuối dãy.

## 2. Điều kiện áp dụng đến từ thứ tự, không từ tên container

### 2.1. Vector không tự được sắp xếp

Gọi lower_bound trên một vector chưa có cấu trúc thứ tự cần thiết không biến nó thành một lần tìm tuyến tính đúng. Cần bảo đảm phạm vi được chia đúng theo điều kiện so sánh; sắp xếp theo cùng quan hệ là cách phổ biến để bảo đảm điều đó cho nhiều giá trị truy vấn.

Ở mức tổng quát, các hàm làm việc trên phạm vi đã phân hoạch theo phép so sánh tương ứng. Điều kiện này yếu hơn việc cả dãy được sắp hoàn toàn với mọi khóa, nhưng không nên dùng nó để bỏ qua việc chứng minh cấu trúc thật của phạm vi.

Trong bài truy vấn nhiều ngưỡng trên một dãy số tĩnh, sắp tăng một lần là cách dễ kiểm chứng. Sau khi thêm hoặc sửa dữ liệu, phải biết tính thứ tự còn được giữ hay cần duy trì lại.

### 2.2. Sắp xếp có được phép theo mô hình không?

Nếu chỉ đếm bao nhiêu giá trị nằm trong một khoảng, đổi thứ tự không làm thay đổi số lượng. Nếu cần một đoạn liên tiếp trong dãy gốc, sắp xếp có thể làm mất thông tin cần thiết.

Chỉ số trả về sau sắp xếp là vị trí trong dãy đã sắp, không tự là chỉ số gốc. Nếu bài hỏi vị trí ban đầu, cần giữ nhãn gốc và xử lý đúng quy tắc giữa những phần tử trùng.

Không áp một bước tiền xử lý quen thuộc trước khi xác nhận nó giữ ý nghĩa đầu ra.

### 2.3. Phạm vi phải nhất quán

Trong C++, các lời gọi dùng phạm vi nửa mở `[first,last)`. Có thể tìm trong toàn vector hoặc một đoạn con đã đáp ứng điều kiện thứ tự.

Nếu tìm trong đoạn con từ begin+left tới begin+right, iterator kết quả vẫn trỏ vào vector, nhưng ranh giới không vượt ngoài phạm vi con đã cho. Khi đổi sang chỉ số, phân biệt vị trí so với đầu toàn dãy và vị trí so với đầu đoạn con.

Mọi iterator dùng để trừ hoặc tạo phạm vi phải thuộc các vùng có quan hệ hợp lệ. Không trừ iterator của hai vector khác nhau chỉ vì chúng chứa cùng giá trị.

## 3. Dùng giao diện C++17 và kiểm tra iterator

Cần header `<algorithm>`, cùng container phù hợp:

```cpp
#include <algorithm>
#include <vector>

std::vector<long long> values{1, 2, 2, 2, 5, 8};
long long x = 2;

auto first = std::lower_bound(values.begin(), values.end(), x);
auto after = std::upper_bound(values.begin(), values.end(), x);

auto leftIndex = first - values.begin();
auto rightIndex = after - values.begin();
```

leftIndex bằng 1, rightIndex bằng 4. Kiểu của hiệu iterator là một kiểu chênh lệch có dấu phù hợp, không cần ép về int nếu chưa có cận bảo đảm.

### 3.1. Không giải tham chiếu end()

Nếu không có phần tử đủ điều kiện, hàm trả iterator bằng end. Có thể so sánh nó hoặc tính ranh giới theo giao diện hợp lệ, nhưng không đọc `*it` như một phần tử thật.

Kiểm tra tồn tại x:

```cpp
auto it = std::lower_bound(values.begin(), values.end(), x);
bool exists = it != values.end() && *it == x;
```

Điều kiện kiểm tra end đứng trước. Phép `&&` đoản mạch nên chỉ đọc *it khi iterator trỏ vào phần tử hợp lệ.

Nếu chỉ kiểm tra `it!=end`, bạn mới biết có phần tử ≥x, chưa biết có phần tử bằng x. Trên dãy mẫu, lower_bound của 3 trỏ vào 5 nhưng 3 không tồn tại.

### 3.2. Đọc phần tử trước ranh giới cần kiểm tra begin

Muốn phần tử lớn nhất nhỏ hơn x:

```cpp
auto it = std::lower_bound(values.begin(), values.end(), x);
if (it != values.begin()) {
    auto previous = it;
    --previous;
    // *previous là giá trị lớn nhất < x.
}
```

Nếu it=begin, không có phần tử bên trái. Không giảm iterator trước begin.

Muốn phần tử lớn nhất không vượt x, dùng upper_bound rồi xét phần tử ngay trước nó. Khi không có phần tử phù hợp, nhánh kiểm tra phải biểu diễn đúng trường hợp không có theo đề.

### 3.3. Dãy rỗng có ranh giới nhưng không có phần tử

Với một vector rỗng, begin=end; cả lower và upper đều trả ranh giới đầu/cuối đó. Số lượng bằng x là 0 và vị trí chèn là 0.

Mọi thao tác lấy phần tử tại hoặc trước ranh giới đều cần được bảo vệ. Ranh giới hợp lệ không chứng minh có một phần tử để đọc.

Chỉ thử dữ liệu rỗng khi đề hoặc hàm tổng quát cam kết cho phép nó. Một ca ngoài miền không bác bỏ lời giải chỉ dành cho n≥1.

## 4. Suy ra các truy vấn đếm từ hai ranh giới

Trên dãy tăng không giảm có n phần tử:

| Yêu cầu | Kết quả theo chỉ số ranh giới |
|---|---|
| Số phần tử < x | `L(x)` |
| Số phần tử ≤ x | `R(x)` |
| Số phần tử = x | `R(x)−L(x)` |
| Số phần tử ≥ x | `n−L(x)` |
| Số phần tử > x | `n−R(x)` |
| Vị trí đầu tiên bằng x | `L(x)` nếu L<n và a[L]=x |
| Vị trí cuối cùng bằng x | `R(x)−1` nếu L<R |

Cơ sở của phép đếm bằng x là mọi lần xuất hiện nằm trong đoạn nửa mở `[L(x),R(x))`. Độ dài đoạn là R−L, không cần cộng 1.

Với giá trị không có trong dãy, L=R nên số lượng bằng 0. Không cần một công thức đặc biệt chỉ để xử lý trường hợp vắng mặt.

### 4.1. Đếm trong đoạn giá trị đóng [A,B]

Nếu A≤B:

```text
Số giá trị A ≤ value ≤ B = R(B) − L(A).
```

Phần đứng trước L(A) nhỏ hơn A. Phần từ R(B) trở đi lớn hơn B. Các phần tử còn lại chính là những lần xuất hiện trong khoảng, kể cả giá trị trùng.

Nếu A>B, khoảng giá trị rỗng và câu trả lời là 0 theo định nghĩa này. Không lấy một hiệu iterator âm rồi in như số lượng.

### 4.2. Tránh thay upper_bound(B) bằng lower_bound(B+1) tùy tiện

Với số nguyên và khi B+1 biểu diễn được, hai ranh giới có thể tương đương. Nhưng nếu B ở giá trị lớn nhất của kiểu có dấu, phép cộng B+1 đã không an toàn.

Với số thực hoặc khóa không có khái niệm “phần tử kế tiếp”, phép thay thế ấy cũng không có cùng ý nghĩa. Dùng upper_bound trực tiếp thể hiện điều kiện >B mà không cần tạo một giá trị mới.

### 4.3. Các kiểu đầu mút khác

Nếu đã hiểu ranh giới, có thể suy ra:

```text
[A,B) : L(B) − L(A), khi A≤B
(A,B] : R(B) − R(A), khi A≤B
(A,B) : L(B) − R(A), khi A<B.
```

Với khoảng mở và hai đầu bằng nhau, kết quả là 0; không dùng công thức cuối để tạo một số lượng âm khi có phần tử bằng đầu mút.

Đừng nhớ công thức mà bỏ điều kiện miền. Hãy nhìn phần nào bị loại ở bên trái, phần nào bị loại ở bên phải rồi lấy độ dài đoạn còn lại.

## 5. Vị trí chèn không đòi hỏi x đã tồn tại

### 5.1. Chèn trước hoặc sau những phần tử bằng nhau

Trong dãy mẫu, chèn x=2 tại L=1 tạo một số 2 trước khối số 2 cũ. Chèn tại R=4 tạo nó sau khối ấy. Cả hai vẫn giữ dãy tăng không giảm.

Nếu x=3, L=R=4 và chỉ có một khoảng giữa 2 với 5 để chèn theo thứ tự. Nếu x nhỏ hơn mọi phần tử, vị trí là 0; nếu lớn hơn mọi phần tử, vị trí là n.

Đây là vị trí ranh giới, nên n là một vị trí chèn hợp lệ dù không phải chỉ số phần tử sẵn có.

### 5.2. Tìm vị trí và thực hiện chèn có chi phí khác nhau

```cpp
auto position = std::lower_bound(values.begin(), values.end(), x);
values.insert(position, x);
```

Tìm trên vector cần O(log n) phép so sánh và bước truy cập phù hợp. Chèn vào giữa vector phải dịch các phần tử và có thể cấp phát lại, nên phần chèn có chi phí O(n) trong trường hợp xấu nhất.

Nếu thực hiện n lần chèn giữa, tổng công việc có thể bậc hai. Không mô tả một cấu trúc cập nhật động là O(log n) chỉ vì đã dùng lower_bound để tìm chỗ.

Nếu các giá trị đến hết trước rồi mới truy vấn, gom vào vector và sắp xếp một lần có thể phù hợp hơn. Nếu thêm xóa và hỏi xen kẽ, chọn cấu trúc theo đúng thao tác, số lượng và giới hạn của bài.

### 5.3. Iterator có thể mất hiệu lực sau chèn

Một lần insert có thể làm vector cấp phát lại hoặc dịch các phần tử. Các iterator, con trỏ hoặc tham chiếu liên quan có thể mất hiệu lực theo quy tắc của thao tác.

Không giữ iterator từ lần lower_bound trước rồi dùng sau một chuỗi thêm xóa mà chưa kiểm tra tính hợp lệ. Nếu cần vị trí mới, dùng iterator trả về hoặc tra cứu lại theo thiết kế phù hợp và tính chi phí.

Vị trí là một con số cũng có thể đổi ý nghĩa khi chèn trước nó. Cần biết bạn đang theo dõi phần tử có danh tính hay chỉ một ranh giới trong trạng thái hiện tại.

## 6. Tự cài để hiểu bất biến

### 6.1. Lower bound bằng khoảng nửa mở

Giả sử a tăng không giảm và kích thước vừa int trong bài đang giải:

```cpp
int lowerBoundIndex(const std::vector<long long>& a, long long x) {
    int low = 0;
    int high = static_cast<int>(a.size());

    while (low < high) {
        int mid = low + (high - low) / 2;
        if (a[mid] < x) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return low;
}
```

Bất biến có thể phát biểu:

```text
Mọi chỉ số <low có giá trị <x.
Mọi chỉ số ≥high trong dãy có giá trị ≥x.
Ranh giới cần tìm nằm trong [low,high].
```

Khi low<high, mid<high≤n nên mid<n và truy cập a[mid] hợp lệ. Mỗi nhánh làm khoảng nhỏ đi. Khi low=high, hai phần đã được phân định và đó là vị trí đầu không nhỏ hơn x.

Nếu mọi phần tử đều nhỏ hơn x, hai cận hội tụ ở n. Hàm trả n mà không bao giờ đọc a[n].

### 6.2. Upper bound chỉ đổi điều kiện thuộc phần bên trái

Để tìm R(x), phần bên trái gồm các giá trị ≤x. Nhánh tiến low dùng:

```cpp
if (a[mid] <= x) {
    low = mid + 1;
} else {
    high = mid;
}
```

Thay một dấu đúng với ý nghĩa khác đi là điều làm hai ranh giới khác nhau ở phần tử bằng x. Không nên nhớ “hai hàm gần giống nhau” rồi quyết định dấu theo cảm giác.

Một ca `[2,2,2]`, x=2 làm rõ ngay: lower trả 0, upper trả 3. Ca không có trùng có thể chưa bộc lộ mọi nhầm lẫn.

### 6.3. Không trộn biến thể dừng và cập nhật

Trong biến thể trên, nhánh loại mid phải dùng low=mid+1. Gán low=mid có thể không tiến khi khoảng chỉ còn một phần tử chưa quyết định.

Một biến thể khác có thể dùng biên đúng/sai với điều kiện dừng khác. Nó cần bất biến riêng. Không ghép điều kiện while của một mẫu với cập nhật của mẫu khác chỉ vì cả hai cùng gọi là nhị phân.

Trong lời giải thực tế, thư viện giúp giảm mã dễ sai, nhưng hiểu bất biến vẫn cần để chọn đúng hàm và xử lý kết quả.

## 7. Ví dụ hoàn chỉnh: đếm số phần tử trong từng khoảng giá trị

### 7.1. Đề bài

Cho n số nguyên và q truy vấn. Mỗi truy vấn có A, B; hãy in số phần tử có giá trị trong đoạn đóng [A,B]. Nếu A>B, kết quả bằng 0. Mỗi lần xuất hiện được đếm riêng.

Dữ kiện minh họa:

```text
0 ≤ n ≤ 200 000
1 ≤ q ≤ 200 000
−10¹⁸ ≤ giá trị dãy, A, B ≤ 10¹⁸
Có đúng một bộ dữ liệu.
Dãy không thay đổi giữa các truy vấn.
```

Đầu vào gồm n, q, rồi n số và q cặp A, B. Khi n=0, phần dãy không có token. Đầu ra có một số lượng cho mỗi truy vấn theo thứ tự đầu vào.

Ví dụ:

```text
Input
7 5
5 1 2 2 8 2 -3
2 2
-3 1
3 7
9 20
7 3

Output
3
2
1
0
0
```

Sau sắp xếp, dãy là `[-3,1,2,2,2,5,8]`. Truy vấn đầu đếm đủ ba số 2; truy vấn thứ hai có −3 và 1; truy vấn thứ ba chỉ có 5.

### 7.2. Cài đặt C++17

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
    sort(values.begin(), values.end());

    for (int query = 0; query < q; ++query) {
        long long lower, upper;
        cin >> lower >> upper;
        if (lower > upper) {
            cout << 0 << '\n';
            continue;
        }

        auto first = lower_bound(values.begin(), values.end(), lower);
        auto after = upper_bound(values.begin(), values.end(), upper);
        cout << after - first << '\n';
    }
    return 0;
}
```

Các giá trị dùng long long, không cần tính upper+1 hoặc trừ hai giá trị có độ lớn tới `10¹⁸`. Hiệu iterator là số phần tử, không phải hiệu giá trị số.

Với lower≤upper, mọi phần tử từ first tới trước after chính là các giá trị thỏa điều kiện. after không đứng trước first. Khi dãy rỗng hoặc không có phần tử phù hợp, hai ranh giới bằng nhau và hiệu là 0.

### 7.3. Độ phức tạp và tính đúng

Sắp xếp giữ mọi lần xuất hiện và không đổi số lượng giá trị thuộc một khoảng. Lower bound loại các phần tử nhỏ hơn A; upper bound loại các phần tử lớn hơn B; phần còn lại được đếm bằng độ dài iterator.

Sắp xếp cần O(n log n) ở quy mô n tăng, hai tìm kiếm mỗi truy vấn cần O(log(n+1)) trên vector. Tổng có thể mô tả là `O(n log(n+1)+q(1+log(n+1)))`, trong đó thành phần q vẫn tính việc đọc và xuất khi n=0. Bộ nhớ O(n) cho dãy cùng phần phụ của sắp xếp.

Nếu duyệt dãy cho từng truy vấn, thời gian xấu nhất O(nq). Bản chậm phù hợp làm đối chứng trên dữ liệu nhỏ, còn lời giải đã sắp xếp dùng lại tiền xử lý cho nhiều câu hỏi.

Các mã và kết quả trong bài là hướng dẫn cùng tự đối chiếu bằng lập luận; chưa có tuyên bố đã biên dịch, benchmark hoặc nộp lên hệ thống chấm.

## 8. Thứ tự giảm và comparator tùy chỉnh

### 8.1. Tên lower không tự có nghĩa là giá trị lớn hơn hoặc bằng

Các mô tả ≥x và >x ở phần đầu gắn với thứ tự tăng thông thường. Khi đổi quan hệ sắp xếp, cần đọc hàm theo comparator.

Với dãy giảm `9,7,7,3` và quan hệ `greater`, lower_bound của 7 tìm vị trí đầu không đứng trước 7 theo thứ tự giảm, tức giá trị ≤7. Upper bound tìm phần tử đứng sau 7 theo thứ tự đó, tức giá trị <7.

Kết quả là chỉ số 1 và 3. Khoảng giữa vẫn là khối các giá trị tương đương với 7.

Cách dùng:

```cpp
#include <functional>

sort(values.begin(), values.end(), greater<long long>{});
auto left = lower_bound(values.begin(), values.end(), x,
                        greater<long long>{});
auto right = upper_bound(values.begin(), values.end(), x,
                         greater<long long>{});
```

Không sắp giảm rồi gọi bản mặc định với cách hiểu tăng. Thứ tự và phép tìm phải phù hợp cùng dữ liệu.

### 8.2. Tìm theo một trường của bản ghi

Giả sử records đã sắp không giảm theo score. Có thể tìm cả khối điểm bằng x mà không tạo một bản ghi giả:

```cpp
auto left = lower_bound(records.begin(), records.end(), x,
    [](const Record& record, long long value) {
        return record.score < value;
    });

auto right = upper_bound(records.begin(), records.end(), x,
    [](long long value, const Record& record) {
        return value < record.score;
    });
```

Đây là đoạn minh họa, trong đó Record và trường score phải được khai báo theo bài cụ thể. Chú ý hướng tham số: lower kiểm tra phần tử trước giá trị; upper kiểm tra giá trị trước phần tử.

Không chép nguyên lambda của lower sang upper nếu kiểu và ý nghĩa đối số không phù hợp. Chọn khóa tìm và thứ tự sao cho phạm vi có đúng tính phân hoạch cần dùng.

Nếu comparator coi hai bản ghi tương đương khi cùng score, khối tìm được gồm mọi bản ghi cùng điểm, không nhất thiết mọi trường đều bằng nhau. Khi cần đúng cả mã và điểm, mô hình khóa phải thể hiện đủ điều kiện.

## 9. Iterator và container ảnh hưởng chi phí

### 9.1. Số phép so sánh logarit chưa chắc là tổng thời gian logarit

Trên vector với iterator truy cập ngẫu nhiên, việc lấy vị trí giữa và trừ iterator có chi phí phù hợp cho tìm kiếm O(log n).

Với iterator chỉ tiến được, hàm nhị phân tổng quát vẫn có thể dùng số phép so sánh logarit nhưng cần nhiều bước dịch iterator. Không gán cùng chi phí tổng cho mọi container chỉ vì lời gọi có cùng tên.

Với set hoặc map có thứ tự, dùng hàm thành viên như `container.lower_bound(x)` để khai thác cấu trúc của chính container. Gọi thuật toán chung trên iterator của cây không tự có cùng bảo đảm tổng thời gian như thao tác thành viên.

### 9.2. Trừ vị trí và đếm thứ hạng trên set không giống vector

Iterator của set không hỗ trợ phép trừ trực tiếp như vector. Dùng distance từ begin tới một iterator có thể cần duyệt nhiều phần tử.

Nếu bài cần rất nhiều truy vấn đếm số khóa nhỏ hơn x trong một tập động, set chuẩn cùng lower_bound chưa tự cung cấp thứ hạng logarit. Cần chọn cấu trúc hoặc cách xử lý khác theo yêu cầu.

Đọc cả thao tác sau tìm kiếm trong phân tích. Một lời gọi tìm nhanh có thể bị theo sau bởi một phép đếm tuyến tính.

## 10. Đối chiếu với Python bisect

Trên list đã sắp tăng:

```python
from bisect import bisect_left, bisect_right

left = bisect_left(values, x)
right = bisect_right(values, x)
count_equal = right - left
```

bisect_left trả vị trí trước các phần tử bằng x, bisect_right trả vị trí sau chúng. Kết quả là chỉ số chèn, có thể bằng len(values), nên vẫn cần kiểm tra trước khi đọc phần tử. Việc tìm vị trí là logarit, còn chèn vào list có thể cần dịch tuyến tính. [Nguồn: Python — bisect](https://docs.python.org/3/library/bisect.html).

Một truy vấn đoạn đóng có thể viết:

```python
answer = 0 if lower > upper else (
    bisect_right(values, upper) - bisect_left(values, lower)
)
```

Python không làm vị trí n trở thành phần tử hợp lệ để đọc. `values[len(values)]` vẫn vượt phạm vi. Với phần tử trước ranh giới, chỉ số −1 còn có ý nghĩa đọc từ cuối trong Python, nên quên kiểm tra left>0 có thể trả một giá trị hợp lệ về cú pháp nhưng sai ngữ nghĩa.

Không suy mã Python và C++ có cùng biểu hiện khi truy cập sai. Giữ cùng hợp đồng ranh giới và ca biên ở cả hai ngôn ngữ.

## 11. Kiểm thử theo ranh giới thay vì chỉ theo giá trị có sẵn

Các ca nên bao gồm:

- Dãy rỗng nếu được phép.
- Một phần tử, với x nhỏ hơn, bằng và lớn hơn nó.
- Mọi phần tử bằng nhau.
- x nằm giữa hai giá trị mà không có mặt.
- x nhỏ hơn toàn dãy hoặc lớn hơn toàn dãy.
- Khoảng truy vấn chỉ gồm một giá trị có nhiều lần xuất hiện.
- Khoảng không chứa phần tử nào.
- A>B nếu hợp đồng yêu cầu trả 0.
- Giá trị gần biên kiểu để xác nhận không tạo B+1 ngoài miền.

Với n nhỏ, đếm trực tiếp từng phần tử thỏa A≤value≤B để đối chiếu. Giữ cùng đầu vào; bản nhanh có thể sắp xếp một bản sao nếu công cụ còn cần thứ tự gốc cho phần khác.

Nếu bị Wrong Answer, hỏi:

```text
Dãy có đúng thứ tự cần dùng không?
Tôi cần ≥ hay >?
Iterator có thể bằng end hoặc begin không?
Tôi đang cần vị trí trong dãy sắp hay chỉ số gốc?
Công thức đếm có dùng đúng đoạn nửa mở và điều kiện đầu mút không?
Có phép chèn hoặc sửa dữ liệu làm mất thứ tự hay hiệu lực iterator không?
```

Nếu bị TLE, kiểm tra thao tác chèn, distance hoặc sắp xếp lại bên ngoài lời gọi bound. Không tự kết luận nhị phân có vấn đề chỉ từ thời gian của toàn chương trình.

## 12. Bài tập tự đối chiếu

1. Với `[1,2,2,2,5,8]`, L(4) và R(4) bằng bao nhiêu? Giá trị 4 có tồn tại không?
2. Vì sao R(x)−L(x) đếm đúng số lần xuất hiện của x?
3. Muốn phần tử lớn nhất ≤x, dùng ranh giới nào và cần kiểm tra gì trước khi lùi một bước?
4. Nếu lower_bound trả end, có thể chèn tại đó không? Có được đọc *end không?
5. Vì sao tìm chỗ bằng O(log n) chưa làm việc chèn vào vector thành O(log n)?
6. Đếm trên đoạn đóng [A,B] có nên luôn tạo B+1 rồi dùng lower_bound không?
7. Một vector đã sắp giảm có được tìm bằng bản mặc định theo thứ tự tăng không?
8. Tại sao một kết quả vị trí bằng 0 cần được kiểm tra trước khi dùng vị trí trừ 1 trong Python?
9. Trong bài bản ghi, vì sao lambda của lower và upper có hướng tham số khác nhau?

### Gợi ý đối chiếu

1. Cả hai bằng 4, trỏ ranh giới trước giá trị 5. Không có 4; cần kiểm tra bằng nhau nếu hỏi tồn tại.
2. Mọi phần tử bằng x nằm đúng giữa hai ranh giới, tạo đoạn nửa mở có độ dài R−L.
3. Upper bound; chỉ lùi khi iterator khác begin, vì nếu không thì không có phần tử ≤x.
4. Chèn tại end là vị trí cuối hợp lệ theo giao diện vector; giải tham chiếu end không hợp lệ.
5. Chèn có thể phải dịch O(n) phần tử và cấp phát lại, ngoài phần tìm vị trí.
6. Không. B+1 có thể vượt kiểu và không có ý nghĩa tương đương với mọi kiểu khóa; dùng upper_bound(B) trực tiếp.
7. Không được bỏ qua tính phù hợp của quan hệ so sánh. Dùng comparator tương ứng hoặc một phạm vi đã được chứng minh có điều kiện phân hoạch cần thiết.
8. Chỉ số −1 đọc phần tử cuối nếu list không rỗng, có thể che lỗi không có phần tử đứng trước ranh giới.
9. Lower xác định phần tử đứng trước khóa; upper xác định khóa đứng trước phần tử. Với kiểu khác nhau, chữ ký và ý nghĩa phải khớp từng hướng.

Hãy dùng hai hàm như công cụ xác định phần nào nằm bên trái và bên phải một ngưỡng. Khi ranh giới, thứ tự và chi phí thao tác sau tìm kiếm đều rõ, bạn có thể suy ra vị trí chèn và nhiều truy vấn đếm mà vẫn giữ đúng điều kiện biên của lời giải.