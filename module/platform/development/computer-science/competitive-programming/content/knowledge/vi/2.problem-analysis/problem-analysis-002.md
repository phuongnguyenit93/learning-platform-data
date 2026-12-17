# Đọc kỹ ràng buộc, số bộ kiểm thử và tổng kích thước dữ liệu

Ràng buộc không chỉ cho biết chương trình phải đọc được những giá trị nào. Nó còn xác định quy mô công việc, lượng bộ nhớ cần dùng, kiểu số phù hợp và những thuật toán có thể cân nhắc.

Đặc biệt, khi một đầu vào chứa nhiều bộ kiểm thử, cần phân biệt **giới hạn của từng bộ** với **giới hạn cộng dồn của toàn bộ đầu vào**. Chỉ nhìn `n ≤ 200 000` hoặc chỉ nhìn `T ≤ 10 000` đều chưa đủ để đánh giá một lời giải.

Mục tiêu của bài này là biến phần ràng buộc thành một bản phân tích tài nguyên trước khi cài đặt, rồi dùng bản phân tích ấy để thiết kế kiểm thử và điều tra kết quả chấm.

## 1. Trích xuất đúng những gì đề bảo đảm

Khi đọc đề, hãy ghi mỗi ký hiệu cùng ý nghĩa và phạm vi áp dụng.

| Nhóm thông tin | Ví dụ | Ảnh hưởng đến lời giải |
|---|---|---|
| Số bộ kiểm thử | `1 ≤ T ≤ 10 000` | Có thể phải trả lời, khởi tạo và dọn trạng thái nhiều lần |
| Kích thước một bộ | `1 ≤ n ≤ 200 000` | Quy mô lớn nhất của một mảng trong một bộ |
| Tổng kích thước | `Σn ≤ 200 000` trên tất cả các bộ | Chặn tổng số phần tử được xử lý |
| Miền giá trị | `−10⁹ ≤ a[i] ≤ 10⁹` | Số âm có hợp lệ không, có thể dùng giá trị làm chỉ số không, cần kiểu số nào |
| Quan hệ giữa biến | `1 ≤ k ≤ n` | Loại bỏ các trường hợp không hợp lệ, hỗ trợ thiết kế vòng lặp |
| Cấu trúc dữ liệu | Đồ thị là cây, dãy đã sắp xếp, phần tử phân biệt | Cho phép sử dụng những tính chất thuật toán cụ thể |
| Giới hạn tài nguyên | Thời gian và bộ nhớ trong đề | Dùng để đánh giá mức phù hợp của cài đặt |

Phân biệt điều kiện được ghi rõ với điều bạn chỉ suy đoán từ ví dụ. Ví dụ chỉ có số dương không cho phép bỏ qua số âm nếu ràng buộc vẫn cho phép chúng.

Nếu đề có nhiều nhóm điểm với giới hạn khác nhau, hãy ghi riêng giới hạn của từng nhóm và giới hạn đầy đủ. Một thuật toán phù hợp với nhóm nhỏ chưa chắc đáp ứng toàn bộ bài.

## 2. Một bộ kiểm thử và toàn bộ đầu vào là hai phạm vi khác nhau

Gọi `n_i` là kích thước của bộ thứ `i`. Nếu mỗi bộ dùng thời gian `f(n_i)`, tổng thời gian thường có dạng:

```text
Chi phí chung + tổng chi phí xử lý các bộ
= chi phí chung + Σ f(n_i)
```

Ngoài phần thuật toán chính, có thể còn chi phí mỗi bộ như đặt lại mảng, tạo cấu trúc dữ liệu hoặc in đáp án.

### 2.1. Chỉ có giới hạn từng bộ

Giả sử đề cho:

```text
1 ≤ T ≤ 100
1 ≤ n_i ≤ 100 000
```

Nếu không có thêm ràng buộc tổng, tổng số phần tử có thể tới:

```text
Σn_i ≤ T × 100 000 ≤ 10 000 000
```

Một thuật toán `O(n)` mỗi bộ có tổng thời gian `O(T + Σn_i)`, được chặn trên bởi `O(T × 100 000)` trong cấu hình này. Một thuật toán `O(n²)` mỗi bộ có thể cần quy mô `100 × 100 000² = 10¹²` lượt xử lý cơ bản.

Những con số đó là quy mô công việc, không phải số giây chạy chính xác. Chúng giúp loại bỏ hoặc xem xét các hướng giải trước khi đo thời gian.

### 2.2. Có giới hạn tổng kích thước

Giả sử đề cho:

```text
1 ≤ T ≤ 10 000
1 ≤ n_i ≤ 200 000
Σn_i ≤ 200 000 trên tất cả các bộ kiểm thử
```

Không được đồng thời coi cả 10 000 bộ đều có 200 000 phần tử: cấu hình đó vi phạm ràng buộc tổng.

Nếu đi qua mỗi phần tử một số lần cố định, tổng số phần tử được xử lý không vượt 200 000. Kích thước đầu vào lớn có thể tập trung vào một vài bộ hoặc chia thành nhiều bộ nhỏ.

Giới hạn tổng cũng không có nghĩa mọi bộ đều nhỏ. Vì `T` có thể bằng 1, một bộ duy nhất với `n = 200 000` vẫn hợp lệ.

### 2.3. Khi có cả hai loại giới hạn

Nếu `n_i ≤ M`, `T ≤ K` và `Σn_i ≤ S`, có thể dùng:

```text
Σn_i ≤ min(K × M, S)
```

Nhưng đây mới là giới hạn tổng số phần tử. Để đánh giá thuật toán, vẫn phải thay đúng hàm chi phí `f(n_i)`, không tự đổi mọi thuật toán thành tuyến tính theo tổng.

## 3. Cộng đúng độ phức tạp qua nhiều bộ

### 3.1. Thuật toán tuyến tính

Nếu bộ `i` cần `O(n_i)` và có một lượng công việc hằng số mỗi bộ, toàn bộ đầu vào cần:

```text
O(T + Σn_i)
```

Với điều kiện `n_i ≥ 1`, ta có `T ≤ Σn_i`, nên có thể rút gọn thành `O(Σn_i)`. Viết dạng có `T` lúc phân tích ban đầu vẫn giúp nhớ rằng mỗi bộ có chi phí riêng.

Nếu cho phép bộ có kích thước bằng 0, không được dùng lập luận `T ≤ Σn_i` nếu chưa kiểm tra lại.

### 3.2. Thuật toán sắp xếp từng bộ

Nếu mỗi bộ có chi phí `O(n_i log n_i)` và `n_i ≤ M`, thì:

```text
Σ(n_i log n_i) ≤ (Σn_i) log M
```

Kèm công việc khởi tạo và đọc dữ liệu, một cách mô tả tổng quát là `O(T + S log M)` khi `Σn_i ≤ S` và `M ≥ 2`.

Không nhất thiết phải sắp xếp tất cả phần tử của mọi bộ chung với nhau. Các bộ thường là những bài toán độc lập; gộp dữ liệu có thể làm thay đổi yêu cầu và tốn thêm bộ nhớ.

### 3.3. Thuật toán bậc hai

Nếu mỗi bộ cần `O(n_i²)`, tổng là:

```text
O(Σn_i²)
```

Không phải `O(Σn_i)`.

Hai cách chia cùng 200 000 phần tử:

| Phân bố | Tổng kích thước | Tổng bình phương kích thước |
|---|---:|---:|
| Một bộ có 200 000 phần tử | 200 000 | 40 000 000 000 |
| 200 bộ, mỗi bộ 1 000 phần tử | 200 000 | 200 000 000 |

Tổng kích thước bằng nhau nhưng chi phí bậc hai khác nhau rất lớn.

Nếu `n_i ≤ M` và `Σn_i ≤ S`, ta có:

```text
Σn_i² ≤ M × Σn_i ≤ M × S
```

Đồng thời `Σn_i² ≤ (Σn_i)² ≤ S²`. Các chặn này giúp ước lượng; chúng không tự bảo đảm thuật toán đủ nhanh.

Một bài cho `n_i ≤ 100` và `Σn_i ≤ 200 000` khác nhiều với bài cho `n_i ≤ 200 000` cùng giới hạn tổng. Ở trường hợp đầu, `Σn_i² ≤ 20 000 000`; ở trường hợp sau, một bộ rất lớn đã có thể gây ra hàng chục tỉ lượt xử lý.

### 3.4. Có nhiều tham số

Một bài đồ thị có thể cho `n_i` đỉnh và `m_i` cạnh. Nếu thuật toán cần `O(n_i + m_i)`, tổng là:

```text
O(T + Σn_i + Σm_i)
```

Phải đọc cả giới hạn tổng số đỉnh lẫn tổng số cạnh nếu có. Chỉ có `Σn_i` không tự suy ra một giới hạn tuyến tính tương ứng cho `Σm_i` trên mọi loại đồ thị.

Tương tự, bài có `q_i` truy vấn cần tính cả chi phí xử lý truy vấn. Tiền xử lý `O(n_i)` không làm toàn bộ bài thành `O(n_i)` nếu mỗi truy vấn vẫn phải duyệt lại dãy.

## 4. Chi phí khởi tạo có thể lớn hơn phần giải chính

Xét bộ ràng buộc:

```text
T ≤ 10 000
n_i ≤ 200 000
Σn_i ≤ 200 000
```

Bạn dùng một mảng phụ dài `MAXN = 200 000` rồi đặt toàn bộ mảng về 0 ở đầu mỗi bộ:

```text
lặp T lần:
    xóa MAXN ô
    xử lý n_i phần tử
```

Chi phí thực tế là:

```text
O(T × MAXN + Σn_i)
```

Chỉ riêng phần xóa mảng có thể lên tới 2 000 000 000 lần ghi, dù tổng dữ liệu chỉ có 200 000 phần tử.

Tùy thuật toán, có thể:

- Chỉ khởi tạo vùng thực sự sẽ được dùng trong bộ hiện tại.
- Tạo cấu trúc có kích thước phụ thuộc `n_i` và tính chi phí đó vào tổng.
- Ghi lại những vị trí đã thay đổi rồi chỉ đặt lại các vị trí ấy.
- Dùng kỹ thuật đánh dấu phiên nếu phù hợp, đồng thời kiểm soát phạm vi của biến đánh dấu.

Không được bỏ khởi tạo chỉ để giảm thời gian nếu điều đó làm dữ liệu của bộ trước ảnh hưởng bộ sau. Mọi tối ưu phải giữ được tính độc lập và đúng đắn của từng bộ.

Đọc ràng buộc tổng vì vậy phải đi cùng việc kiểm tra toàn bộ vòng đời của dữ liệu: cấp phát, khởi tạo, xử lý và dọn trạng thái.

## 5. Miền giá trị quyết định kiểu số và cách lưu trữ

### 5.1. Phần tử vừa kiểu số không có nghĩa tổng cũng vừa

Với `n ≤ 200 000` và `|a[i]| ≤ 10⁹`, độ lớn tổng có thể tới:

```text
n × 10⁹ ≤ 2 × 10¹⁴
```

Số nguyên có dấu 32 bit không đủ cho mọi tổng hợp lệ, dù mỗi `a[i]` riêng lẻ vẫn nằm trong miền của kiểu đó. Trong C++, có thể dùng `long long` cho tổng theo giới hạn này.

Những đại lượng khác cũng có thể lớn:

- Số cặp chỉ số phân biệt là `n(n − 1) / 2`.
- Tích của hai giá trị có thể lớn hơn từng giá trị.
- Giá trị trung gian trước khi lấy phần dư có thể tràn kiểu số.

Với `n = 200 000`, số cặp là `19 999 900 000`, vượt số nguyên có dấu 32 bit.

### 5.2. Kiểu đích lớn không cứu được phép tính trung gian nhỏ

Trong C++, nếu `n` có kiểu `int`, đoạn sau có nguy cơ tính tích bằng `int` trước khi gán:

```cpp
long long pairs = n * (n - 1) / 2;
```

Với giới hạn đang xét, có thể chuyển phép nhân sang kiểu rộng ngay từ đầu:

```cpp
long long pairs = 1LL * n * (n - 1) / 2;
```

Cách này đủ cho giới hạn `n = 200 000`, không phải một bảo đảm cho mọi kích thước tưởng tượng. Luôn đối chiếu độ lớn phép tính với miền biểu diễn của kiểu đang dùng.

### 5.3. Giá trị lớn không đồng nghĩa dữ liệu có nhiều phần tử

Nếu `n ≤ 200 000` nhưng `a[i]` có thể bằng `10⁹`, một mảng tần suất đánh chỉ số trực tiếp tới `10⁹` có thể không phù hợp về bộ nhớ.

Tùy bài, có thể cân nhắc sắp xếp, nén tọa độ hoặc cấu trúc ánh xạ. Độ lớn của **giá trị** và số lượng **phần tử** là hai ràng buộc khác nhau.

Ngược lại, một bài có số lượng phần tử lớn nhưng miền giá trị nhỏ có thể khai thác một mảng đếm ngắn. Điều quyết định là toàn bộ ràng buộc, không chỉ riêng `n`.

## 6. Bộ nhớ cộng dồn thế nào qua các bộ kiểm thử?

Thời gian thường cộng qua các bộ; bộ nhớ thường được đánh giá theo mức sử dụng đồng thời lớn nhất.

Nếu xử lý lần lượt, giải phóng hoặc tái sử dụng dữ liệu đúng cách, một thuật toán dùng `O(n_i)` bộ nhớ mỗi bộ có thể chỉ cần mức đỉnh `O(max n_i)`, cộng các cấu trúc dùng chung và chi phí của môi trường chạy.

Nếu đọc và giữ tất cả bộ kiểm thử cùng lúc, mức sử dụng có thể thành `O(Σn_i)`. Hai chương trình có cùng thuật toán cho một bộ nhưng cách quản lý dữ liệu khác nhau có thể có bộ nhớ đỉnh khác nhau.

Khi ước lượng, tính cả:

- Mảng đầu vào, mảng phụ, bản sao để sắp xếp hoặc kiểm tra.
- Cấu trúc đồ thị; đồ thị vô hướng thường lưu hai hướng cho mỗi cạnh trong danh sách kề.
- Ngăn xếp đệ quy hoặc ngăn xếp tự quản lý.
- Chi phí quản lý của container và ngôn ngữ.
- Bộ đệm đầu vào, đầu ra nếu chủ động giữ dữ liệu lớn.

Ví dụ, một bảng `n × n` gồm các phần tử 8 byte cần xấp xỉ `8n²` byte cho phần dữ liệu thuần. Với `n = 2 000`, con số này là 32 000 000 byte, chưa gồm các cấu trúc phụ. Không nên chỉ nhìn thấy “2 000 phần tử” mà bỏ qua việc bạn đang tạo số ô bậc hai.

Kích thước cấu trúc thực tế có thể phụ thuộc cách cài đặt và môi trường. Ước lượng sơ bộ giúp chọn thiết kế; đo đạc trong môi trường phù hợp giúp kiểm chứng.

## 7. Ví dụ hoàn chỉnh: tính tổng cho nhiều bộ kiểm thử

### 7.1. Đề bài

Có `T` bộ kiểm thử. Với mỗi bộ, đọc `n` số nguyên và in tổng của chúng trên một dòng riêng.

Ràng buộc:

```text
1 ≤ T ≤ 10 000
1 ≤ n ≤ 200 000 cho mỗi bộ
−10⁹ ≤ a[i] ≤ 10⁹
Tổng n trên tất cả các bộ không vượt 200 000
```

Đầu vào:

```text
3
3
2 -1 4
1
-7
4
1000000000 1000000000 1000000000 1000000000
```

Đầu ra:

```text
5
-7
4000000000
```

Ba bộ có kích thước `3, 1, 4`, tổng kích thước là `8`. Không cộng đáp án của ba bộ thành một số duy nhất vì đề yêu cầu một kết quả cho từng bộ.

### 7.2. Bản phân tích trước khi viết mã

| Câu hỏi | Kết luận |
|---|---|
| Có cần đọc đúng `T` bộ không? | Có, mỗi bộ bắt đầu bằng `n` của chính nó |
| Có cần lưu cả dãy không? | Không; có thể cộng ngay khi đọc từng phần tử |
| Tổng số phần tử được đọc tối đa? | 200 000 |
| Kiểu số cho tổng? | `long long`, vì độ lớn tổng mỗi bộ có thể tới `2 × 10¹⁴` |
| Biến nào phải đặt lại mỗi bộ? | Tổng của bộ hiện tại |
| Tổng thời gian? | `O(T + Σn_i)` |
| Bộ nhớ phụ? | `O(1)`, không tính dữ liệu bên ngoài chương trình và bộ đệm thư viện |

### 7.3. Cài đặt C++17

```cpp
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int T;
    cin >> T;

    for (int test = 0; test < T; ++test) {
        int n;
        cin >> n;

        long long sum = 0;
        for (int i = 0; i < n; ++i) {
            long long x;
            cin >> x;
            sum += x;
        }

        cout << sum << '\n';
    }

    return 0;
}
```

Biến `sum` nằm bên trong vòng lặp các bộ nên được khởi tạo lại về 0 mỗi lần. Nếu đưa nó ra ngoài và không đặt lại, bộ sau sẽ chứa cả tổng của những bộ trước.

Chương trình không cần biết trước từng `n_i` để tận dụng giới hạn tổng. Giới hạn đó được dùng khi chứng minh chi phí của toàn bộ chương trình, còn việc đọc dữ liệu vẫn theo cấu trúc từng bộ.

## 8. Thiết kế kiểm thử từ ràng buộc

Không chỉ kiểm tra một đầu vào lớn duy nhất. Những cách phân bố khác nhau có thể làm lộ những loại lỗi khác nhau.

| Nhóm kiểm thử | Cách tạo | Nguy cơ được kiểm tra |
|---|---|---|
| Một bộ rất nhỏ | `T = 1`, `n = 1` | Khởi tạo, định dạng và số lần lặp |
| Một bộ lớn nhất | `T = 1`, `n = 200 000` | Thuật toán chậm ở một bộ lớn, bộ nhớ đỉnh |
| Nhiều bộ nhỏ | `T = 10 000`, mỗi bộ một hoặc vài phần tử, tổng vẫn hợp lệ | Chi phí khởi tạo theo `MAXN`, trạng thái không được đặt lại |
| Một bộ lớn rồi một bộ nhỏ | Tổng kích thước vẫn trong giới hạn | Dữ liệu thừa của bộ trước ảnh hưởng bộ sau |
| Giá trị gần hai đầu miền | Nhiều số `10⁹` hoặc `−10⁹` | Tràn tổng, xử lý dấu |
| Cùng tổng kích thước nhưng chia khác nhau | Một bộ lớn so với nhiều bộ vừa | Phân biệt chi phí tuyến tính và phi tuyến theo từng bộ |

Dữ liệu kiểm thử tự tạo phải hợp lệ. Chẳng hạn, `T = 10 000` và mọi bộ đều có `n = 200 000` không phù hợp khi tổng `n` bị chặn ở 200 000. Thời gian trên một đầu vào vi phạm đề không quyết định lời giải có đáp ứng bài hay không.

Ngoài kiểm thử hiệu năng, hãy có ca nhỏ tự tính được đáp án để kiểm tra tính đúng. Một chương trình chạy nhanh nhưng cộng dồn sai giữa các bộ vẫn không đạt yêu cầu.

## 9. Đọc phản hồi chấm bằng bản phân tích tài nguyên

Nếu nhận **quá thời gian**, quay lại tổng chi phí thật: có vòng lặp ẩn trong mỗi truy vấn, xóa cả mảng lớn mỗi bộ hoặc dùng phép toán đắt hơn dự kiến không? Tối ưu đầu vào có thể có ích, nhưng không tự sửa được một độ phức tạp quá lớn.

Nếu nhận **vượt bộ nhớ**, kiểm tra mức sử dụng đồng thời: có giữ các bộ cũ, tạo bản sao lớn hoặc cấp phát bảng theo miền giá trị thay vì số phần tử không?

Nếu nhận **sai đáp án**, kiểm tra ranh giới hợp lệ, kiểu số và trạng thái giữa các bộ. Chỉ cần một bộ có tổng vượt 32 bit hoặc một bộ nhỏ theo sau bộ lớn cũng có thể làm lộ lỗi.

Nếu nhận **lỗi khi chạy**, kiểm tra kích thước cấp phát và chỉ số theo bộ hiện tại. Việc mảng đủ cho bộ đầu không bảo đảm đủ cho bộ sau nếu có kích thước lớn hơn.

Các phản hồi này gợi hướng điều tra, không xác định duy nhất nguyên nhân. Hãy tạo đầu vào tái hiện lỗi rồi kiểm tra từng giả thuyết.

## 10. Những suy luận sai thường gặp

| Suy luận | Vấn đề | Cách sửa |
|---|---|---|
| “Có `T` bộ thì cứ nhân mọi giới hạn với `T`.” | Có thể bỏ qua giới hạn tổng | Ghi `n_i`, viết tổng chi phí rồi áp dụng tất cả ràng buộc |
| “Có tổng `n` nhỏ thì thuật toán bậc hai luôn đủ.” | `Σn_i²` có thể vẫn rất lớn | Kiểm tra cả kích thước tối đa của một bộ |
| “Phần xử lý là `O(n)` nên cả chương trình là `O(Σn)`.” | Có thể còn khởi tạo `O(MAXN)` mỗi bộ | Tính cả cấp phát, khởi tạo, dọn dữ liệu và truy vấn |
| “Mỗi số vừa `int` nên tổng cũng vừa.” | Tổng và tích có miền lớn hơn | Chặn độ lớn từng đại lượng và phép tính trung gian |
| “Bộ nhớ qua các bộ luôn phải cộng lại.” | Phụ thuộc dữ liệu có được giữ đồng thời không | Phân tích vòng đời dữ liệu và bộ nhớ đỉnh |
| “Ví dụ không có trường hợp ấy thì không cần xử lý.” | Ví dụ không thay thế ràng buộc | Lấy miền hợp lệ từ đề, không lấy từ một vài dữ liệu mẫu |

## 11. Tự kiểm tra

1. Đề cho `T ≤ 1 000`, `n_i ≤ 1 000`, không có giới hạn tổng. Tổng số phần tử có thể tới bao nhiêu?
2. Đề cho `T ≤ 1 000`, `n_i ≤ 100 000`, `Σn_i ≤ 100 000`. Một lời giải `O(n_i)` mỗi bộ có tổng chi phí thế nào, nếu có thêm công việc hằng số mỗi bộ?
3. Trong câu 2, có thể kết luận `O(n_i²)` mỗi bộ là đủ nhanh chỉ từ giới hạn tổng không?
4. Một chương trình xử lý đúng `n_i` phần tử nhưng xóa 100 000 ô ở đầu mỗi bộ. Cần cộng thêm chi phí nào?
5. Với `n ≤ 200 000`, `|a[i]| ≤ 10⁹`, vì sao tổng nên dùng kiểu rộng hơn số nguyên có dấu 32 bit?
6. Nếu xử lý từng bộ rồi bỏ dữ liệu, dùng `O(n_i)` bộ nhớ mỗi bộ, bộ nhớ đỉnh phụ thuộc `Σn_i` hay `max n_i` trong mô hình này?

### Gợi ý đối chiếu

1. Có thể tới `1 000 × 1 000 = 1 000 000` phần tử.
2. `O(T + Σn_i)`, với tổng số phần tử không vượt 100 000. Vì mỗi `n_i ≥ 1` nếu đề quy định như vậy, có thể rút gọn phần này thành `O(Σn_i)`.
3. Không. Một bộ với `n = 100 000` vẫn có thể hợp lệ và gây ra quy mô `10¹⁰` lượt xử lý bậc hai.
4. Thêm `O(T × 100 000)` cho việc xóa mảng, bên cạnh phần giải chính.
5. Độ lớn tổng có thể tới `2 × 10¹⁴`, vượt miền biểu diễn của số nguyên có dấu 32 bit.
6. Phụ thuộc `max n_i`, cộng bộ nhớ dùng chung và các chi phí khác đang tồn tại đồng thời. Nếu giữ cả dữ liệu cũ, kết luận có thể thay đổi.

## 12. Phiếu phân tích trước khi cài đặt

Với bài tiếp theo, điền các dòng sau trước khi chọn thuật toán:

```text
Số bộ kiểm thử và cách kết thúc đầu vào:
Các kích thước của một bộ:
Các giới hạn tổng trên toàn bộ đầu vào:
Miền giá trị và những tính chất được bảo đảm:
Chi phí xử lý một bộ:
Tổng chi phí qua mọi bộ:
Chi phí khởi tạo và dọn trạng thái:
Bộ nhớ đỉnh:
Độ lớn kết quả và giá trị trung gian:
Các ca hợp lệ dễ làm lộ lỗi:
```

Một bản điền đúng giúp bạn nhận ra sớm những hướng giải không phù hợp, đồng thời chỉ rõ cần kiểm thử điều gì sau khi viết mã.