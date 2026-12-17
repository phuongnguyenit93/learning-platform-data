# Nhận diện hành vi không xác định và giả định phụ thuộc ngôn ngữ

Một chương trình chạy đúng trên ví dụ mẫu vẫn có thể dựa vào hành vi mà ngôn ngữ không bảo đảm. Khi đổi mức tối ưu, trình biên dịch, dữ liệu hoặc máy chạy, chương trình đó có thể sai theo cách khó tái hiện. Trong lập trình thi đấu, đây là một nguyên nhân thường gặp của tình trạng “máy mình đúng, hệ thống chấm sai”.

Cần phân biệt hai vấn đề: **chương trình đã vi phạm quy tắc của ngôn ngữ**, và **chương trình vẫn hợp lệ nhưng dựa vào một lựa chọn không cố định giữa các môi trường**. Cách xử lý hiệu quả là biết loại bảo đảm mình đang dùng, tính rõ phạm vi dữ liệu và loại bỏ những giả định không cần thiết khỏi cài đặt.

Các ví dụ chính dưới đây dùng C++17. Những đối chiếu với Python và Java nhằm cho thấy cùng một ý tưởng phải được chuyển thành mã theo đúng ngữ nghĩa của từng ngôn ngữ.

## 1. Bốn loại tình huống cần phân biệt

| Loại tình huống | Ý nghĩa | Ví dụ định hướng |
| --- | --- | --- |
| Hành vi được xác định | Quy tắc ngôn ngữ hoặc thư viện cho biết kết quả khi đáp ứng tiền điều kiện | Truy cập một phần tử hợp lệ của `vector` |
| Hành vi do triển khai quy định | Triển khai chọn một trong các khả năng được phép và cần mô tả lựa chọn ấy | `char` thường có dấu hay không dấu, kích thước một số kiểu |
| Hành vi không được chỉ định duy nhất | Có nhiều khả năng hợp lệ, không bảo đảm một lựa chọn cố định theo điều bạn đang dựa vào | Thứ tự giữa những phần tử tương đương sau `std::sort` |
| Hành vi không xác định, thường viết UB | Chương trình vi phạm quy tắc và không còn được bảo đảm hành vi theo chuẩn ngôn ngữ | Truy cập ngoài mảng, tràn số nguyên có dấu trong C++ |

Một lỗi thuật toán thông thường là một nhóm khác: mã có thể hoàn toàn tuân thủ ngôn ngữ nhưng công thức hoặc lập luận sai. Dùng kiểu số an toàn không làm một quy tắc tham lam sai trở thành đúng.

Các loại trên cũng không tương đương với “có báo lỗi hay không”. Một hành vi không xác định có thể không phát sinh thông báo. Một thao tác không hợp lệ ở ngôn ngữ khác có thể được quy định rõ là ném ngoại lệ. Phải xem đúng ngữ nghĩa, không đoán từ biểu hiện trên màn hình.

## 2. Hành vi không xác định không phải một kiểu kết quả ngẫu nhiên có thể khai thác

Khi C++ có hành vi không xác định, bạn không thể coi kết quả là một giá trị tùy ý rồi tiếp tục lập luận rằng phần còn lại vẫn chạy bình thường. Trình biên dịch được quyền tối ưu dựa trên giả định các chương trình hợp lệ không thực hiện những thao tác đó.

Ví dụ, nếu một phép cộng số nguyên có dấu vượt phạm vi kiểu, không được giả định nó luôn quay vòng về số âm rồi dùng kết quả để phát hiện tràn. Kiểm tra sau phép cộng đã quá muộn nếu chính phép cộng không hợp lệ.

UB có thể biểu hiện thành:

- Đầu ra có vẻ đúng trên vài bộ dữ liệu.
- Kết quả khác khi bật tối ưu.
- Lỗi khi chạy ở một chỗ không gần nguyên nhân ban đầu.
- Một nhánh kiểm tra bị tối ưu theo cách trái với trực giác dựa trên thao tác sai.
- Chương trình hoạt động khác sau một thay đổi tưởng như không liên quan.

Không có một phép sửa chung như thêm lệnh in, giảm mức tối ưu hoặc đổi vị trí biến. Những thay đổi đó có thể làm biểu hiện tạm biến mất nhưng không khôi phục tính hợp lệ. Cần tìm thao tác vi phạm và sửa nguyên nhân.

## 3. Tràn số: kiểm tra kiểu của phép tính, không chỉ biến nhận

### 3.1. Số nguyên có dấu trong C++

Nếu kết quả của một phép toán số nguyên có dấu không biểu diễn được trong kiểu thực hiện phép toán, chương trình có thể rơi vào UB theo quy tắc liên quan. Không mặc định mọi phép cộng và nhân đều quay vòng.

Ví dụ, với môi trường có `int` 32 bit:

```cpp
int n = 200000;
int value = 1000000000;
long long total = n * value;  // Khong du: phep nhan van dien ra bang int.
```

Tích toán học là `2 × 10^14`. Việc biến `total` có kiểu rộng hơn không thay đổi kiểu của phép nhân đã xảy ra trước khi gán.

Một cách phù hợp khi `long long` đủ chứa tích là:

```cpp
long long total = 1LL * n * value;
```

Hoặc chọn kiểu đủ rộng ngay cho các toán hạng dựa trên ràng buộc của bài. Dùng `std::int64_t` khi môi trường cung cấp kiểu nguyên đúng 64 bit và đó là lựa chọn cần thiết của lời giải.

### 3.2. Kiểm tra trước phép toán

Với hai số không âm `a`, `b` và cận dương `limit`, có thể kiểm tra tích không vượt cận mà không nhân trước:

```text
Nếu b khác 0 và a > limit / b:
    tích vượt limit.
Ngược lại:
    tích không vượt limit.
```

Công thức này có miền áp dụng rõ: các giá trị không âm và cận đã được chọn phù hợp. Không dùng nguyên cách so đó cho mọi tổ hợp dấu mà chưa phân tích lại.

Tương tự, trước khi cộng `a + b` với `a, b ≥ 0`, có thể kiểm tra `a > limit - b` nếu đã biết `b ≤ limit`. Mục đích là không tạo ra chính giá trị vượt phạm vi trong lúc đang cố phát hiện nó.

### 3.3. “Đáp án vừa kiểu” vẫn chưa đủ

Các biểu thức trung gian có thể lớn hơn đáp án:

- Nhân hai số trước khi chia.
- Cộng hai giá trị biểu diễn vô cùng.
- Tính bình phương khoảng cách.
- Tính tổng trước khi lấy modulo.
- Đổi dấu hoặc lấy trị tuyệt đối của số nguyên nhỏ nhất.

Với kiểu số nguyên có dấu thông thường, trị tuyệt đối của giá trị nhỏ nhất có thể lớn hơn giá trị lớn nhất biểu diễn được. Do đó, phép đổi dấu hoặc hàm trị tuyệt đối cũng cần xét phạm vi, không chỉ phép cộng và nhân.

## 4. Số không dấu có quy tắc khác nhưng không tự an toàn cho thuật toán

Trong C++, số học không dấu thực hiện theo modulo của kích thước kiểu trong các phép toán tương ứng. Việc quay vòng là hành vi được xác định, nhưng kết quả đó có thể vẫn trái yêu cầu bài.

Ví dụ, một biến không dấu bằng `0` bị trừ `1` sẽ trở thành một giá trị lớn thay vì `-1`. Nếu dùng nó làm chỉ số, chương trình có thể truy cập ngoài cấu trúc dữ liệu.

### 4.1. Vòng lặp giảm dùng kiểu không dấu

Một cách viết đáng ngờ:

```cpp
// Sai y dinh: i khong the nho hon 0 neu la kieu khong dau.
for (std::size_t i = a.size() - 1; i >= 0; --i) {
    // ...
}
```

Có hai vấn đề: `a.size() - 1` quay vòng nếu dãy rỗng, và điều kiện `i >= 0` không tạo điểm dừng mong muốn.

Có thể dùng mẫu giảm mà không trừ ở kích thước `0`:

```cpp
for (std::size_t i = a.size(); i > 0; --i) {
    use(a[i - 1]);
}
```

Hàm `use` ở đây đại diện cho công việc xử lý một phần tử. Phần tử truy cập luôn có chỉ số hợp lệ từ `size - 1` về `0`.

### 4.2. So sánh số âm với kích thước

Kích thước container thường có kiểu không dấu. Nếu trộn một chỉ số có dấu âm với kích thước không dấu, quy tắc chuyển kiểu có thể biến giá trị âm thành một số rất lớn.

Thay vì đổi kiểu tùy tiện để hết cảnh báo, hãy làm rõ miền của chỉ số:

```cpp
if (index >= 0 && static_cast<std::size_t>(index) < a.size()) {
    // Chi chuyen index sang khong dau sau khi da loai gia tri am.
}
```

Nếu toàn bộ ràng buộc vừa một kiểu chỉ số có dấu, có thể tổ chức mã nhất quán theo kiểu ấy. Việc chuyển từ kích thước lớn sang kiểu nhỏ hơn cũng cần được bảo đảm bởi cận dữ liệu.

## 5. Truy cập ngoài phạm vi: cấp phát đủ chưa chắc đã có phần tử

### 5.1. Mảng và `vector`

Với một `vector` có `n` phần tử, chỉ số hợp lệ là từ `0` đến `n - 1`. `a[n]` không phải một phần tử để đọc hoặc ghi bằng `operator[]`.

```cpp
std::vector<int> a(n);
for (int i = 0; i <= n; ++i) {  // Sai: co luot i = n.
    a[i] = 0;
}
```

Một chương trình có thể chưa bị dừng ngay khi truy cập sai. Điều đó không làm truy cập trở nên hợp lệ.

### 5.2. `reserve` không thay đổi số phần tử

```cpp
std::vector<int> a;
a.reserve(100);
// a[0] = 7;  // Sai: a.size() van bang 0.
```

`reserve` chuẩn bị dung lượng chứa, không tạo ra `100` phần tử của dãy. Muốn thêm phần tử, có thể dùng:

```cpp
a.push_back(7);
```

Hoặc tạo kích thước cần thiết:

```cpp
std::vector<int> a(100, 0);
a[0] = 7;
```

Sự khác biệt giữa **size** và **capacity** là một phần giao diện của cấu trúc, không phải chi tiết tối ưu có thể bỏ qua.

### 5.3. Kết quả không tồn tại của thư viện

Sau khi tìm kiếm, phải kiểm tra kết quả trước khi dùng:

```cpp
auto it = std::lower_bound(a.begin(), a.end(), x);
if (it != a.end() && *it == x) {
    // Su dung *it o day.
}
```

Đoạn này giả sử dãy đã được sắp theo quan hệ phù hợp. `end()` là vị trí kết thúc để so sánh, không phải phần tử có thể giải tham chiếu.

Tương tự, chỉ gọi `top`, `front`, `back` hoặc lấy phần tử khỏi cấu trúc khi đáp ứng tiền điều kiện về trạng thái rỗng của giao diện cụ thể.

## 6. Thứ tự kiểm tra điều kiện bảo vệ có ý nghĩa

Trong C++, các toán tử logic `&&` và `||` có đánh giá ngắn mạch theo quy tắc của chúng. Có thể dùng điều kiện đầu để bảo vệ thao tác sau:

```cpp
if (i < a.size() && a[i] == target) {
    // Hop le khi i co kieu va mien gia tri phu hop.
}
```

Nếu đảo lại:

```cpp
// a[i] duoc doc truoc khi biet i co hop le hay khong.
if (a[i] == target && i < a.size()) {
    // ...
}
```

thì kiểm tra biên không còn bảo vệ truy cập.

Đối với chỉ số có thể âm, còn cần kiểm tra `i >= 0` trước khi chuyển hoặc dùng. Một điều kiện chỉ có `i < n` không loại được số âm.

Không nhầm `&&` với phép toán bit `&`. Chúng có ngữ nghĩa khác nhau, và phép toán bit không cung cấp cùng cách dừng đánh giá để bảo vệ toán hạng sau.

Việc dùng điều kiện bảo vệ phải dựa vào quy tắc ngôn ngữ cụ thể, không dựa vào giả định mọi biểu thức đều được xử lý từ trái sang phải.

## 7. Biến chưa khởi tạo và dữ liệu của test trước

### 7.1. Biến cục bộ cơ bản

Trong C++17, một biến cục bộ kiểu số nguyên như sau không tự có giá trị `0`:

```cpp
int count;
// ++count;  // Doc gia tri chua duoc khoi tao: khong hop le.
```

Khởi tạo theo ý nghĩa trạng thái:

```cpp
int count = 0;
```

Tương tự, một mảng cục bộ có thể chưa có giá trị xác định nếu cách khai báo không khởi tạo các phần tử. Có thể dùng cách khởi tạo rõ ràng hoặc cấu trúc có giao diện khởi tạo phù hợp:

```cpp
std::vector<int> frequency(U, 0);
```

Không suy quy tắc của biến có thời gian lưu trữ tĩnh sang biến cục bộ thông thường. Cũng không dùng việc “lần trước nó in ra 0” làm bằng chứng đã được khởi tạo.

### 7.2. Dữ liệu cũ có thể hoàn toàn hợp lệ về ngôn ngữ nhưng sai thuật toán

Một mảng toàn cục được khởi tạo một lần không tự được đặt lại sau mỗi test. Nếu còn dữ liệu từ test trước, chương trình có thể đọc một giá trị đã xác định nhưng không đúng ý nghĩa của test hiện tại.

Đây thường là lỗi quản lý trạng thái, không nhất thiết UB. Cách sửa vẫn cần cụ thể: đặt lại các ô đã dùng, khởi tạo cấu trúc mỗi test hoặc dùng cơ chế đánh dấu đúng.

Hãy thử hai test liên tiếp có cấu trúc khác nhau: test đầu tạo nhiều dữ liệu, test sau rất nhỏ. Chỉ chạy từng test riêng có thể không làm lộ lỗi này.

## 8. Vòng đời đối tượng, tham chiếu và trình lặp

### 8.1. Không trả tham chiếu tới biến cục bộ đã hết vòng đời

```cpp
// Vi du sai: tham chieu tra ve khong con doi tuong hop le de tro toi.
const std::vector<int>& make_data() {
    std::vector<int> data = {1, 2, 3};
    return data;
}
```

Sau khi hàm kết thúc, biến `data` cục bộ đã bị hủy. Sử dụng tham chiếu đó để truy cập dữ liệu không còn hợp lệ.

Một giao diện trả giá trị phù hợp hơn trong trường hợp cần tạo một dãy mới:

```cpp
std::vector<int> make_data() {
    return {1, 2, 3};
}
```

Ngôn ngữ và thư viện có cơ chế hỗ trợ trả giá trị hiệu quả. Không tự đổi sang trả tham chiếu chỉ để tránh một bản sao tưởng tượng mà chưa xét vòng đời.

### 8.2. Thêm phần tử có thể làm mất hiệu lực tham chiếu cũ

Với `vector`, khi một thao tác làm cấp phát lại vùng lưu, các con trỏ, tham chiếu và trình lặp trỏ vào phần tử cũ không còn được dùng như trước.

```cpp
std::vector<int> a = {1};
int& first = a[0];
a.push_back(2);  // Co the cap phat lai.
// Khong duoc mac dinh first van hop le sau thao tac nay.
```

Không phải mọi lần `push_back` đều cấp phát lại. Nhưng nếu tính đúng cần tham chiếu còn hợp lệ, bạn phải dựa vào bảo đảm cụ thể về dung lượng hoặc thiết kế lại để không giữ tham chiếu qua thao tác đó.

Lưu chỉ số rồi truy cập lại sau thay đổi đôi khi là lựa chọn tốt hơn, miễn là thao tác không làm thay đổi ý nghĩa chỉ số, như chèn hoặc xóa ở phía trước.

### 8.3. Quy tắc mất hiệu lực phụ thuộc cấu trúc

Không dùng quy tắc của `vector` cho mọi container. Chèn, xóa và tái băm có các ảnh hưởng khác nhau tùy cấu trúc và thao tác. Khi thiết kế vòng lặp vừa duyệt vừa sửa dữ liệu, cần biết chính xác trình lặp nào còn hợp lệ và cách chuyển sang phần tử tiếp theo.

Nếu không chắc, có thể tách giai đoạn thu thập các thay đổi khỏi giai đoạn áp dụng, rồi đánh giá lại chi phí. Đừng sửa cấu trúc giữa vòng duyệt chỉ vì một ca nhỏ chưa bị lỗi.

## 9. Chia, phần dư và dịch bit

### 9.1. Mẫu bằng 0 và thương không biểu diễn được

Chia số nguyên hoặc lấy phần dư cho `0` trong C++ không hợp lệ. Với kiểu có dấu, giá trị nhỏ nhất chia cho `-1` cũng có vấn đề khi thương không biểu diễn được.

Điều kiện bảo vệ phải có trước phép chia. Nếu đề bảo đảm mẫu dương, có thể dùng bảo đảm đó, nhưng phải chắc biểu thức bạn tạo ra trong mã vẫn chính là mẫu được bảo đảm.

### 9.2. Chia số âm khác nhau giữa ngôn ngữ

```text
C++17: -7 / 3 cho -2; -7 % 3 cho -1.
Python voi so nguyen: -7 // 3 cho -3; -7 % 3 cho 2.
```

C++ chia nguyên cắt phần lẻ về `0`; Python `//` làm tròn xuống. Khi dùng tọa độ âm hoặc chuẩn hóa số dư, chuyển mã mà không xem lại quy tắc có thể tạo lỗi dù không có UB.

Với modulo dương `m` trong C++, muốn đại diện thuộc `[0, m - 1]`, có thể tính `r = a % m`, rồi nếu `r < 0` thì cộng `m`. Vẫn cần kiểm tra các phép toán khác trong biểu thức không tràn trước khi lấy phần dư.

### 9.3. Dịch bit phụ thuộc kiểu và số bước dịch

Một biểu thức như `1 << k` bắt đầu từ toán hạng kiểu `int`, không tự thành số 64 bit vì biến nhận có kiểu rộng.

Số bước dịch âm hoặc không nhỏ hơn số bit của toán hạng sau các quy tắc thăng hạng là không hợp lệ trong C++. Muốn dùng mặt nạ không dấu 64 bit, hãy chọn kiểu ngay từ đầu và bảo đảm `0 ≤ k < 64`:

```cpp
std::uint64_t mask = std::uint64_t{1} << k;
```

Cách viết này không tạo phép dịch hợp lệ với `k = 64`; cận phải được kiểm tra hoặc chứng minh từ đề.

Trong C++17, dịch phải một số nguyên có dấu âm còn phụ thuộc quy tắc triển khai. Nếu thuật toán thật sự xử lý bit, dùng kiểu không dấu với ý nghĩa rõ thường giúp tránh mang theo giả định về số âm.

## 10. Thứ tự đánh giá không phải thứ tự viết trên trang

Không nên đặt nhiều thay đổi trạng thái có quan hệ phụ thuộc trong cùng một biểu thức rồi dựa vào một thứ tự đánh giá chưa được ngôn ngữ bảo đảm.

Ví dụ C++17:

```cpp
// Sai: hai thay doi i khong duoc sap thu tu phu hop boi phep cong nay.
int value = i++ + i++;
```

Cách viết an toàn là tách ý định thành các bước rõ:

```cpp
int first = i;
++i;
int second = i;
++i;
int value = first + second;
```

Phép cộng cuối vẫn cần đủ phạm vi kiểu số theo dữ liệu. Tách câu lệnh giải quyết quan hệ thứ tự, không tự giải quyết tràn số.

Không suy từ việc các đối số thường được quan sát theo một thứ tự trên máy của bạn rằng mọi lời gọi đều được đánh giá theo thứ tự trái sang phải. Nếu thứ tự của hai lời gọi có ảnh hưởng kết quả, hãy tính chúng bằng các câu lệnh riêng theo thứ tự mong muốn.

Một số quy tắc đánh giá thay đổi giữa các phiên bản chuẩn. Thay vì học thuộc những biểu thức rắc rối để khai thác, mã thi dễ kiểm chứng thường tách các hiệu ứng phụ và dùng rõ phiên bản ngôn ngữ mà hệ thống chấp nhận.

## 11. Hợp đồng thư viện cũng là điều kiện của chương trình

Các công cụ chuẩn giảm lượng mã phải tự viết nhưng vẫn có tiền điều kiện.

| Thao tác | Điều kiện hoặc giả định cần giữ |
| --- | --- |
| `std::sort` | Comparator tạo thứ tự yếu nghiêm ngặt |
| `std::lower_bound` | Miền dữ liệu được phân hoạch phù hợp với điều kiện tìm kiếm |
| Dùng trình lặp | Trình lặp còn hiệu lực và thuộc miền phù hợp |
| Lấy phần tử đầu hoặc đỉnh | Cấu trúc đáp ứng điều kiện không rỗng của thao tác |
| Container có thứ tự | Quan hệ giữa khóa không bị thay đổi ngầm khi khóa đang nằm trong cấu trúc |

Ví dụ, comparator `a <= b` không hợp lệ cho `std::sort` vì trả `true` khi so một đối tượng với chính nó. Không thể dựa vào việc một dãy ít phần tử tình cờ được xếp đúng.

Nếu hai phần tử tương đương theo comparator, `std::sort` không giữ thứ tự ban đầu như một bảo đảm ổn định. Khi bài cần hòa điểm thì giữ thứ tự xuất hiện, hãy dùng một cách sắp ổn định hoặc thêm vị trí ban đầu làm khóa theo đúng yêu cầu.

Tương tự, thứ tự duyệt bảng băm không phải thứ tự tăng của khóa. Nếu cần đáp án có thứ tự hoặc một quy tắc phá hòa, phải tạo thứ tự đó một cách rõ ràng.

## 12. Giả định về môi trường cần được nêu và kiểm tra

Một số giả định thường xuất hiện trong mã thi:

- `int` luôn có đúng 32 bit.
- `char` luôn là số có dấu hoặc luôn không dấu.
- Mọi môi trường đều có cùng giới hạn ngăn xếp.
- Một header hoặc phần mở rộng riêng được mọi trình biên dịch hỗ trợ.
- Thứ tự duyệt một cấu trúc không có thứ tự sẽ giống giữa các lần chạy.
- Bộ nhớ của một đối tượng ở ngôn ngữ này bằng vùng dữ liệu nguyên thủy tương ứng ở ngôn ngữ khác.

Có thể sử dụng các bảo đảm của môi trường thi khi chúng đã được xác nhận. Điều cần tránh là coi chúng là sự thật của mọi ngôn ngữ và mọi hệ thống.

### Độ sâu đệ quy

Một cây có `200000` đỉnh vẫn có thể là một đường đi. Thuật toán DFS đúng về lý thuyết có thể tạo độ sâu lời gọi tuyến tính. Khả năng thực thi phụ thuộc ngăn xếp và lượng dữ liệu mỗi khung lời gọi.

Không có một ngưỡng đệ quy duy nhất an toàn cho mọi máy và mọi hàm. Nếu độ sâu xấu nhất lớn, hãy cân nhắc cấu trúc lặp với ngăn xếp tường minh và kiểm tra thứ tự xử lý cần thiết.

### Chế độ tìm lỗi và chế độ đo hiệu năng

Một bản bật kiểm tra bổ sung có thể dùng nhiều thời gian và bộ nhớ hơn. Một bản tối ưu có thể làm lỗi UB biểu hiện khác. Cần dùng công cụ phù hợp cho từng câu hỏi: bản tìm lỗi để phát hiện vi phạm, bản hiệu năng để đánh giá tài nguyên khi mã đã được kiểm tra đúng.

## 13. Chuyển ý tưởng giữa C++, Python và Java

| Tình huống | C++17 | Python với đối tượng thông dụng | Java với kiểu nguyên thủy thông dụng |
| --- | --- | --- | --- |
| Tổng số nguyên vượt kiểu cố định | Số nguyên có dấu có thể gây UB | `int` tăng độ lớn theo giá trị trong giới hạn tài nguyên | `int`, `long` có hành vi tràn được quy định, nhưng kết quả có thể sai yêu cầu |
| Chia số nguyên âm | Cắt về `0` | `//` làm tròn xuống | Chia nguyên cắt về `0` |
| Truy cập chỉ số âm | Ngoài miền phần tử thì không hợp lệ | Nhiều kiểu dãy dùng chỉ số âm tính từ cuối | Mảng dùng chỉ số âm gây ngoại lệ |
| Truy cập vượt kích thước | Có thể UB với cách truy cập không kiểm tra | Thường phát sinh ngoại lệ của giao diện | Mảng có kiểm tra biên và phát sinh ngoại lệ |
| Số đối tượng tham chiếu cùng dữ liệu | Phụ thuộc sao chép, con trỏ và tham chiếu | Gán tên không tự sao chép sâu đối tượng | Gán tham chiếu không tự sao chép đối tượng |

Hành vi được xác định vẫn có thể là lỗi thuật toán. Python cho phép `a[-1]`, nên một chỉ số `-1` do tính sai có thể âm thầm đọc phần tử cuối thay vì báo lỗi. Java quy định cách tràn số nguyên không làm một tổng bị tràn trở thành đáp án đúng.

### Ví dụ chia sẻ hàng trong Python

```python
matrix = [[0] * 3] * 2
matrix[0][0] = 7
```

Hai phần tử ngoài cùng trỏ tới cùng một danh sách hàng, nên thay đổi một hàng được thấy qua hàng kia. Nếu muốn các hàng độc lập:

```python
matrix = [[0] * 3 for _ in range(2)]
```

Đây là hệ quả được xác định của mô hình tham chiếu, không phải UB. Cách sửa đến từ hiểu đối tượng nào được tạo mới, không phải thêm một kiểm tra biên.

Khi chuyển mã, hãy chuyển cả ý nghĩa trạng thái và các bảo đảm về phép toán, vòng đời, tham chiếu, không chỉ dịch tên hàm và cú pháp.

## 14. Một quy trình tìm lỗi có căn cứ

Khi cục bộ và hệ thống chấm khác nhau, có thể làm theo các bước:

1. Xác nhận đúng mã đã nộp, ngôn ngữ, phiên bản và cách đọc dữ liệu.
2. Thu nhỏ đầu vào thất bại nếu đã biết một ca lỗi.
3. Tính cận các tổng, tích, hiệu và phép đổi dấu quan trọng.
4. Kiểm tra mọi vị trí truy cập, trạng thái rỗng và biến khởi tạo.
5. Xem con trỏ, tham chiếu và trình lặp có sống qua thao tác làm mất hiệu lực không.
6. Kiểm tra tiền điều kiện thư viện và giả định về thứ tự.
7. Dùng cảnh báo và công cụ phát hiện lỗi phù hợp nếu môi trường hỗ trợ.
8. Sau khi sửa, chạy lại ca lỗi và các ca liên quan để kiểm tra nguyên nhân đã được loại bỏ.

Với môi trường GCC hoặc Clang có hỗ trợ các tùy chọn tương ứng, một cấu hình tìm lỗi C++ có thể được minh họa như sau:

```text
g++ -std=c++17 -O1 -g -Wall -Wextra -Wshadow -fsanitize=address,undefined -fno-omit-frame-pointer main.cpp -o main_debug
```

Khả năng hoạt động phụ thuộc trình biên dịch, hệ điều hành và thư viện đi kèm. Các công cụ kiểm tra có thể tìm nhiều lỗi bộ nhớ hoặc UB trong những đường chạy thực sự được kiểm tra, nhưng không tìm hết mọi vi phạm và không chứng minh tính đúng của thuật toán.

Cảnh báo sạch và công cụ không báo lỗi là bằng chứng hữu ích, chưa phải bảo đảm tuyệt đối. Một nhánh chưa được chạy có thể còn lỗi; một công thức có kiểu hợp lệ vẫn có thể sai toán học.

## 15. Những cách sửa làm che lỗi thay vì loại nguyên nhân

| Cách làm | Vấn đề còn lại | Hướng sửa có căn cứ |
| --- | --- | --- |
| Thêm lệnh in làm chương trình hết sai | Trạng thái hoặc bố trí bộ nhớ thay đổi, nguyên nhân có thể vẫn còn | Tìm truy cập sai, giá trị chưa khởi tạo hoặc vòng đời không hợp lệ |
| Đổi mọi biến thành không dấu | Trừ dưới 0 và chuyển kiểu có thể làm chỉ số thành rất lớn | Chọn kiểu theo miền giá trị và kiểm tra phép toán cụ thể |
| Tăng kích thước mảng tùy ý | Có thể chỉ che một truy cập sai chỉ số | Chứng minh miền chỉ số và sửa điều kiện biên |
| Đổi sang kiểu rộng ở biến nhận | Phép tính trung gian vẫn có thể dùng kiểu hẹp | Chọn kiểu cho toán hạng trước phép tính |
| Tắt tối ưu để giống kết quả cũ | UB hoặc giả định không hợp lệ chưa được sửa | Sửa chương trình để hành vi có căn cứ với cấu hình được phép |
| Đặt công việc quan trọng trong `assert` | Khi tắt kiểm tra, công việc có thể không được thực hiện | Tách cập nhật trạng thái khỏi biểu thức kiểm tra |

`assert` nên kiểm tra một quan hệ, không thực hiện công việc thiết yếu mà chương trình cần để đúng. Nếu cấu hình bỏ đánh giá biểu thức kiểm tra, trạng thái thuật toán vẫn phải được cập nhật đầy đủ bằng các câu lệnh bình thường.

Một bản sửa tốt giải thích được: thao tác nào trước đây không hợp lệ hoặc dựa vào giả định sai, điều gì đã thay đổi và ca kiểm thử nào xác nhận hướng sửa.

## 16. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Kiểu trung gian.** Trong môi trường `int` 32 bit, `int a = 1000000000`, `int b = 3`, rồi gán `long long result = a * b`. Vì sao biến nhận rộng chưa đủ? Nêu một cách tính phù hợp với cận này.

**Bài 2 — Dung lượng và kích thước.** Sau `vector<int> a; a.reserve(50);`, có thể ghi `a[0] = 1` chưa? Nếu cần mảng có `50` phần tử bằng `0`, nên tạo thế nào?

**Bài 3 — Điều kiện bảo vệ.** Một chỉ số có dấu có thể âm. Vì sao kiểm tra riêng `i < n` chưa đủ trước khi đọc `a[i]`? Vì sao đặt phép đọc trước điều kiện biên trong `&&` cũng sai mục đích?

**Bài 4 — Vòng đời.** Một hàm tạo `vector` cục bộ rồi trả tham chiếu đến nó. Vấn đề xảy ra khi nào? Trả về giá trị có thay đổi điều kiện vòng đời theo hướng nào?

**Bài 5 — Chuyển ngôn ngữ.** Với `-7` và `3`, C++ chia nguyên và Python `//` cho thương nào? Một chỉ số `-1` có thể biểu hiện khác nhau thế nào trong dãy Python và mảng C++?

**Bài 6 — Mặt nạ bit.** Dùng `std::uint64_t{1} << k` đã đủ hợp lệ với mọi `k` từ `0` đến `64` chưa? Điều kiện chính xác nào còn cần?

**Bài 7 — Thư viện.** Một comparator dùng `<=` và chương trình sắp đúng ví dụ mẫu. Có đủ cơ sở coi nó hợp lệ không? Điều kiện nào bị vi phạm?

**Bài 8 — Loại lỗi.** Một mảng toàn cục còn dữ liệu từ test trước; một phép cộng số nguyên có dấu vượt kiểu; một lời giải Python dùng hai hàng tham chiếu cùng danh sách. Cả ba có nhất thiết đều là UB không? Cách phân loại có ích gì khi sửa?

### Gợi ý tự đối chiếu

1. Phép nhân được thực hiện theo kiểu toán hạng trước khi gán. Có thể dùng `1LL * a * b` hoặc kiểu đủ rộng ngay từ đầu; tích `3000000000` vừa kiểu 64 bit có dấu.
2. Chưa có phần tử nào vì `size()` vẫn là `0`. Dùng `vector<int> a(50, 0)` hoặc thay đổi kích thước qua giao diện phù hợp; `push_back` phù hợp khi muốn thêm lần lượt.
3. Số âm vẫn nhỏ hơn `n` dương nhưng không là chỉ số hợp lệ. Với `&&`, điều kiện bảo vệ phải được đánh giá trước thao tác nguy hiểm và phải loại đủ mọi miền sai.
4. Khi hàm kết thúc, đối tượng cục bộ bị hủy; tham chiếu trả về không kéo dài vòng đời ấy để dùng tiếp. Trả một giá trị tạo kết quả có vòng đời được quản lý theo đối tượng nhận và quy tắc ngôn ngữ, thay vì tham chiếu đến biến đã hủy.
5. C++ cho `-2`, Python `//` cho `-3`. Nhiều dãy Python hiểu `-1` là phần tử cuối, có thể che lỗi tính chỉ số; truy cập trước phần tử đầu mảng C++ không hợp lệ.
6. Chưa đủ. Với toán hạng 64 bit, cần `0 ≤ k < 64`; dịch `64` bước không hợp lệ trong C++.
7. Không. So một đối tượng với chính nó trả `true`, vi phạm tính không tự đứng trước của thứ tự nghiêm ngặt. Mẫu không chứng minh comparator đáp ứng hợp đồng.
8. Không. Dữ liệu cũ thường là lỗi quản lý trạng thái có giá trị vẫn xác định; tràn số nguyên có dấu trong C++ là vi phạm ngữ nghĩa tương ứng; chia sẻ hàng Python là hành vi tham chiếu được quy định. Phân loại giúp chọn đúng nguyên nhân thay vì coi mọi lỗi là vấn đề máy chấm hoặc bộ nhớ ngẫu nhiên.

Một cài đặt đáng tin cậy phải dựa vào những bảo đảm có thật: của đề, của kiểu dữ liệu, của thư viện và của môi trường được chọn. Hãy làm rõ phạm vi số, chỉ số và vòng đời ngay trong thiết kế; dùng kiểm thử và công cụ tìm lỗi để kiểm tra mã cụ thể. Khi bỏ được các giả định không có căn cứ, lời giải sẽ dễ tái hiện, dễ sửa và ít phụ thuộc vào may mắn của một lần chạy.