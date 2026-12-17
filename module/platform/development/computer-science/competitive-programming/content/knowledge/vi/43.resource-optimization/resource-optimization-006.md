# Đánh giá cấu trúc băm, cây cân bằng và mảng theo hằng số thực tế

## 1. Mục tiêu: chọn cấu trúc vừa đúng chức năng, vừa đủ nhanh

Trong lập trình thi đấu, hai lời giải có độ phức tạp phù hợp vẫn có thể khác nhau rõ rệt về thời gian và bộ nhớ. Một lần truy cập mảng liên tiếp, một lần tính hàm băm và một lần đi qua con trỏ tới nút cây không có cùng chi phí.

Sau bài này, bạn cần làm được bốn việc:

- Chuyển yêu cầu đề bài thành các thao tác cụ thể: tìm chính xác, đếm, thêm, xóa, duyệt có thứ tự hoặc tìm cận.
- Phân biệt bảo đảm thuật toán với tốc độ quan sát được trên một bộ dữ liệu.
- Ước lượng chi phí cấp phát, bộ nhớ và tính cục bộ truy cập trước khi cài đặt.
- Thiết kế phép đo công bằng để chọn giữa cấu trúc băm, cây cân bằng và mảng trong giới hạn thời gian, bộ nhớ của hệ thống chấm.

Các ví dụ dùng C++17. Chúng xét các lựa chọn quen thuộc: `unordered_map`, `map`, `vector` và mảng đánh chỉ số trực tiếp. Không có cấu trúc nào luôn thắng trong mọi bài.

## 2. Xác định khối lượng công việc trước khi so sánh

Ký hiệu:

- `n`: số phần tử đầu vào.
- `m`: số khóa phân biệt đang được lưu.
- `q`: số truy vấn.
- `U`: số vị trí cần có nếu dùng khóa làm chỉ số trực tiếp.

Cùng một tập khóa nhưng cách sử dụng khác nhau sẽ dẫn đến lựa chọn khác nhau:

| Công việc | Thông tin quan trọng |
|---|---|
| Đếm tần suất rồi tra cứu khóa | Có cần trả lời ngay khi dữ liệu đến không? |
| Tìm khóa nhỏ nhất lớn hơn hoặc bằng `x` | Cần thứ tự, không chỉ kiểm tra tồn tại |
| Thêm và xóa khóa thường xuyên | Mảng đã sắp xếp phải dịch bao nhiêu phần tử? |
| Duyệt tất cả khóa theo thứ tự tăng | Kết quả đã được duy trì có thứ tự hay phải sắp xếp lại? |
| Truy vấn trên tập khóa cố định | Có thể trả chi phí sắp xếp hoặc nén tọa độ một lần không? |

Đừng chọn `unordered_map` chỉ vì thấy “tra cứu `O(1)`”. Cũng đừng chọn `map` chỉ vì `O(log m)` có vẻ an toàn. Trước hết phải kiểm tra cấu trúc có cung cấp đúng thao tác cần thiết hay không.

## 3. Bảng độ phức tạp và điều nó chưa nói

Các chi phí dưới đây xét một thao tác; với chuỗi dài, chi phí băm và so sánh khóa còn phụ thuộc độ dài chuỗi.

| Cấu trúc | Tra cứu chính xác | Chèn khóa mới | Xóa khóa | Tìm cận, giữ thứ tự |
|---|---|---|---|---|
| Bảng băm | Trung bình kỳ vọng `O(1)`, xấu nhất `O(m)` | Thường kỳ vọng khấu hao `O(1)`, có thể phải tái băm | Trung bình kỳ vọng `O(1)`, xấu nhất `O(m)` | Không cung cấp thứ tự khóa |
| Cây tìm kiếm cân bằng | `O(log(m+1))` | `O(log(m+1))` | `O(log(m+1))` | Có; tìm cận `O(log(m+1))` |
| Mảng đã sắp xếp | `O(log(m+1))` bằng tìm kiếm nhị phân | `O(m)` nếu phải dịch phần tử | `O(m)` nếu phải dịch phần tử | Có; tìm cận `O(log(m+1))` |
| Mảng đánh chỉ số trực tiếp | `O(1)` | `O(1)` cho cập nhật một ô | `O(1)` cho cập nhật một ô | Không tự hỗ trợ tìm khóa kế tiếp hiệu quả |

Một vài chi tiết cần đọc cùng bảng:

- Chèn cuối `vector` khác với chèn vào giữa mảng đã sắp xếp. `push_back` có chi phí khấu hao hằng số, nhưng không giữ được thứ tự nếu khóa mới nằm ở giữa.
- Một lần chèn vào bảng băm có thể kích hoạt tái băm, tức tổ chức lại bảng khi số phần tử tăng. Chi phí của riêng lần đó không phải hằng số.
- `map` trong C++ cung cấp các bảo đảm thời gian lôgarit cho các thao tác trên. Không cần phụ thuộc một dạng cây cụ thể của thư viện để lập luận.
- Với mảng trực tiếp, việc đặt lại toàn bộ `U` ô trước mỗi test vẫn tốn `O(U)`. Bảng không tính chi phí này vào một lần tra cứu.
- Sắp xếp `n` phần tử ban đầu cần được tính vào tổng thời gian nếu chọn mảng đã sắp xếp.

Độ phức tạp loại bỏ những phương án không thể mở rộng. Hằng số thực tế giúp phân biệt những phương án còn lại, chứ không cứu được một thuật toán sai cấp độ.

## 4. Hằng số thực tế đến từ đâu?

### 4.1. Mảng: ít quản lý bộ nhớ, truy cập gần nhau

`vector<T>` lưu các phần tử liên tiếp. Khi duyệt tuần tự, dữ liệu vừa được đọc vào bộ nhớ đệm của CPU thường có ích cho các lần đọc tiếp theo. Không cần một con trỏ riêng cho mỗi phần tử và không cần cấp phát từng nút.

Điều này đặc biệt có lợi cho:

- Sắp xếp rồi quét để gộp khóa trùng.
- Duyệt toàn bộ tập dữ liệu nhiều lần.
- Lưu giá trị theo mã số nguyên liên tiếp.
- Truy vấn trên tập khóa không thay đổi.

Tuy nhiên, tìm kiếm nhị phân không duyệt tuần tự: các vị trí được thăm cách nhau khá xa ở những bước đầu. Mảng vẫn có lợi về cách lưu trữ gọn, nhưng không nên đồng nhất “tìm nhị phân” với “truy cập bộ nhớ đệm hoàn hảo”.

### 4.2. Cây cân bằng: nhiều bước phụ thuộc nhau

Một lần tìm kiếm trong cây thường phải:

1. Đọc khóa ở nút hiện tại.
2. So sánh để chọn nhánh.
3. Đọc con trỏ tới nút kế tiếp.
4. Chờ dữ liệu nút đó rồi mới tiếp tục.

Các nút có thể nằm rải rác trong bộ nhớ. Mỗi nút còn cần thông tin liên kết và thông tin quản lý cây ngoài khóa, giá trị. Chèn hoặc xóa thường liên quan tới cấp phát hoặc giải phóng nút.

Đổi lại, cây duy trì được thứ tự ngay khi dữ liệu thay đổi. Chi phí này đáng trả nếu đề cần các thao tác như:

- Khóa nhỏ nhất không bé hơn `x`.
- Phần tử lớn nhất không vượt quá `x`.
- Xóa một khóa bất kỳ rồi tiếp tục truy vấn theo thứ tự.
- Duyệt một đoạn khóa theo thứ tự.

`map` thông thường không tự cung cấp truy vấn “phần tử thứ `k`” trong `O(log m)`. Duy trì thứ tự không đồng nghĩa với hỗ trợ thống kê thứ tự.

### 4.3. Bảng băm: ít bước theo số phần tử, nhưng có chi phí riêng

Một lần tìm trong bảng băm bao gồm tính hàm băm, xác định vùng lưu, rồi kiểm tra các khóa ứng viên. Khi phân bố băm tốt và bảng không quá đầy, số ứng viên thường nhỏ.

Nhưng cấu trúc này vẫn có thể phải trả chi phí cho:

- Tính băm, đặc biệt với chuỗi dài.
- Bộ nhớ dành cho các bucket hoặc vùng trống.
- So sánh khóa khi có va chạm.
- Cấp phát nút, tùy cách triển khai.
- Tái băm khi dung lượng không đủ.

Không phải mọi bảng băm đều có cùng cách bố trí bộ nhớ. Không nên lấy kết quả đo của một thư viện bảng băm dạng mảng phẳng để khẳng định tốc độ của `std::unordered_map` trên hệ thống chấm.

### 4.4. Khóa dài làm thay đổi phép so sánh

Với khóa số nguyên nhỏ, băm và so sánh thường rẻ. Với chuỗi dài:

- Tính băm phải xử lý nội dung chuỗi.
- So sánh theo thứ tự có thể phải đọc nhiều ký tự nếu các chuỗi chung tiền tố.
- Phần bộ nhớ giữ nội dung chuỗi có thể lớn hơn phần quản lý cấu trúc.

Vì vậy, một benchmark khóa số nguyên không đủ để kết luận cho bài dùng chuỗi. Hãy đo đúng dạng khóa hoặc ước lượng cả chi phí xử lý khóa.

## 5. Bộ nhớ: đếm cả phần không nhìn thấy

Giả sử môi trường đang dùng có `sizeof(long long) == 8`, mảng 200 000 số kiểu đó có phần dữ liệu chiếm:

```text
200 000 × 8 = 1 600 000 byte ≈ 1,53 MiB
```

Đây mới là phần dữ liệu của mảng, không phải bộ nhớ đỉnh của toàn chương trình. Cần cộng thêm mảng phụ, dữ liệu truy vấn, bộ đệm vào/ra và các đối tượng khác.

Đối với `map` hoặc `unordered_map`, không thể lấy:

```text
m × (kích thước khóa + kích thước giá trị)
```

làm tổng bộ nhớ. Còn có thông tin liên kết, vùng bucket, căn chỉnh dữ liệu và chi phí bộ cấp phát. Kích thước chính xác phụ thuộc thư viện, kiến trúc và kiểu dữ liệu.

Những phép tính dễ gây hiểu nhầm:

- `sizeof(map_object)` chỉ đo đối tượng điều khiển, không đo các nút được cấp phát.
- `sizeof(pair<long long, int>)` có thể lớn hơn tổng kích thước hai thành viên vì căn chỉnh.
- `vector.resize(m)` giảm số phần tử nhưng thường không giảm `capacity()`.
- Giữ cả mảng gốc và bảng tần suất làm tăng bộ nhớ đỉnh, dù cuối cùng chỉ dùng bảng.
- Nén tọa độ cần dữ liệu trung gian; đừng chỉ tính mảng kết quả sau khi nén.

Với nhiều test và miền khóa nhỏ, việc xóa mảng trực tiếp có thể tốn nhiều thời gian hơn phần xử lý thật. Có thể lưu danh sách chỉ số đã chạm để chỉ đặt lại những ô đó. Nếu dùng kỹ thuật dấu thời gian, phải xử lý cả khởi tạo và khả năng bộ đếm thời gian tràn.

## 6. Ba cách lưu cùng một bảng tần suất

Xét bài toán:

> Cho `n` số nguyên và `q` truy vấn. Mỗi truy vấn cho một số `x`; hãy in số lần `x` xuất hiện trong dãy ban đầu. Dãy không thay đổi sau khi đọc xong.

Ràng buộc dùng để phân tích trong ví dụ này:

- `1 ≤ n, q ≤ 200 000`.
- `-10^12 ≤ a_i, x ≤ 10^12`.
- Truy vấn được trả lời theo thứ tự đầu vào.

Khóa có miền giá trị rộng nên không thể cấp phát một mảng trực tiếp bao phủ toàn miền. Tập dữ liệu không đổi và không cần duyệt có thứ tự, vì vậy cả bảng băm, cây và mảng sắp xếp đều làm được.

Ví dụ:

```text
Input
7 5
-5 7 7 10 -5 7 100
-5
7
8
100
-5

Output
2
3
0
1
2
```

### 6.1. Bảng băm: đếm trực tiếp, tra cứu không chèn

Đoạn cốt lõi:

```cpp
unordered_map<long long, int> freq;
freq.max_load_factor(0.7f);
freq.reserve(n);  // n là chặn trên của số khóa phân biệt

for (long long value : a) {
    ++freq[value];
}

auto it = freq.find(x);
int answer = (it == freq.end() ? 0 : it->second);
```

Giá trị `0.7f` chỉ là một cấu hình có thể thử, không phải hệ số tối ưu chung. Hệ số tải nhỏ hơn thường cần nhiều bucket hơn, tức đánh đổi bộ nhớ để có khả năng giảm va chạm.

Đặt `max_load_factor` trước `reserve` để việc dự trữ dựa trên hệ số tải bạn định dùng. `reserve(n)` hướng tới khả năng chứa khoảng `n` phần tử theo hệ số tải, không có nghĩa là yêu cầu đúng `n` bucket. Nếu `m` nhỏ hơn nhiều so với `n`, dự trữ theo `n` có thể lãng phí.

Một lỗi âm thầm là trả lời bằng:

```cpp
cout << freq[x] << '\n';
```

Nếu `x` chưa tồn tại, `operator[]` sẽ thêm khóa với giá trị mặc định. Đáp án lúc đó vẫn là 0, nhưng bảng tăng kích thước, có thể tái băm và tăng bộ nhớ. Dùng `find` cho thao tác chỉ đọc.

Trong điều kiện phân bố băm tốt, tổng thời gian kỳ vọng gần `O(n+q)`. Trường hợp va chạm xấu có thể làm suy giảm mạnh hiệu năng. `reserve` giảm tái băm do tăng kích thước; nó không sửa được một tập khóa va chạm với hàm băm.

### 6.2. Cây cân bằng: trả tiền cho tính thứ tự

Thay bằng:

```cpp
map<long long, int> freq;
for (long long value : a) {
    ++freq[value];
}

auto it = freq.find(x);
int answer = (it == freq.end() ? 0 : it->second);
```

Tổng thời gian có chặn `O((n+q) log(m+1))`, bộ nhớ theo số khóa phân biệt nhưng có chi phí từng nút.

Với bài chỉ đếm tần suất, cây không mang thêm chức năng cần thiết. Tuy nhiên, nếu yêu cầu đổi thành “tìm khóa nhỏ nhất không bé hơn `x` trong tập đang thay đổi”, `freq.lower_bound(x)` trở nên hữu ích.

Với `map`, dùng hàm thành viên:

```cpp
auto it = freq.lower_bound(x);
```

Không thay nó bằng `std::lower_bound(freq.begin(), freq.end(), ...)` rồi mặc định rằng vẫn có thời gian lôgarit. Hàm tổng quát không có quyền đi theo cấu trúc cây; với iterator hai chiều, số bước di chuyển iterator có thể tuyến tính.

### 6.3. Mảng sắp xếp: lời giải gọn và có chặn rõ ràng

Đây là chương trình hoàn chỉnh cho bài tần suất:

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

    vector<long long> a(n);
    for (long long& value : a) cin >> value;
    sort(a.begin(), a.end());

    while (q--) {
        long long x;
        cin >> x;

        auto range = equal_range(a.begin(), a.end(), x);
        cout << (range.second - range.first) << '\n';
    }

    return 0;
}
```

Sau khi sắp xếp, mọi lần xuất hiện của `x` nằm liên tiếp. `equal_range` trả về đoạn nửa mở chứa đúng các phần tử bằng `x`; độ dài đoạn là đáp án. Nếu không có `x`, hai đầu đoạn trùng nhau nên đáp án bằng 0.

- Tiền xử lý: `O(n log n)`.
- Mỗi truy vấn: `O(log n)`.
- Lưu dữ liệu chính: `O(n)`; không cần lưu toàn bộ truy vấn.
- Không có cập nhật làm thay đổi thứ tự mảng.

Phương án này không cần lưu một nút cho mỗi khóa và không phụ thuộc phân bố băm. Tuy nhiên, nó vẫn lưu đủ `n` phần tử, kể cả các giá trị trùng. Khi chỉ có rất ít khóa phân biệt, bảng tần suất theo `m` khóa có thể dùng ít dữ liệu hơn. Phải xét cả `n`, `m` và chi phí quản lý, không chỉ tên cấu trúc.

## 7. Nén tọa độ: đổi khóa rộng thành chỉ số gọn

Nếu tập khóa biết trước, sắp xếp và bỏ trùng tạo ra danh sách:

```text
khóa:      -5   7   10   100
chỉ số:     0   1    2     3
tần suất:   2   3    1     1
```

Sau khi tìm được mã của một khóa, cập nhật hoặc truy cập mảng tần suất tại mã đó là `O(1)`. Nhưng chuyển một giá trị bất kỳ thành mã bằng tìm kiếm nhị phân vẫn tốn `O(log m)`.

Do đó:

- Nếu mỗi truy vấn chỉ xuất hiện một lần, đừng gọi toàn bộ lời giải là `O(n+q)` chỉ vì phần cuối dùng mảng.
- Nếu các thao tác dùng lại khóa nhiều lần, có thể chuyển chúng sang mã một lần rồi xử lý bằng mảng.
- Nếu đầu vào đã cho mã từ 0 đến `m-1`, bạn không cần trả chi phí ánh xạ.
- Nén tọa độ bảo toàn thứ tự, không bảo toàn khoảng cách. Không được dùng hiệu hai mã thay cho hiệu hai giá trị gốc.

Với khóa truy vấn không có trong danh sách, `lower_bound` cho vị trí có thể chèn vào, không khẳng định khóa tồn tại. Cần kiểm tra cả điều kiện chưa đến cuối lẫn bằng khóa đang tìm.

Nén tọa độ đặc biệt có ích khi các cấu trúc tiếp theo chỉ cần chỉ số, chẳng hạn lưu nhiều mảng trạng thái cho cùng tập khóa. Chi phí tìm mã được trả một lần có thể giúp các vòng xử lý sau gọn và dễ dự đoán hơn.

## 8. Cách đo công bằng trước khi đổi cấu trúc

Không có bảng số “một lần tra cứu mất bao nhiêu nano giây” đúng trên mọi máy chấm. Một phép đo hữu ích phải giống công việc thật của lời giải.

### 8.1. Chia thời gian thành từng phần

Một mô hình đơn giản:

```text
T_tổng = T_đọc + T_xây_dựng + T_truy_vấn + T_dọn_dẹp + T_ghi
```

Nếu so sánh riêng tốc độ truy vấn, hãy nói rõ thời gian sắp xếp, cấp phát và tái băm đã bị loại ra. Để chọn lời giải nộp bài, đo thêm toàn bộ quá trình vì hệ thống chấm không bỏ qua tiền xử lý.

Nếu có `t` test, chi phí xây dựng và dọn dẹp có thể lặp lại `t` lần. Một cấu trúc nhanh sau khi xây xong chưa chắc tốt khi mỗi test rất nhỏ.

### 8.2. Dùng cùng dữ liệu và cùng ý nghĩa thao tác

Quy trình có thể lặp lại:

1. Chuẩn bị một bộ đầu vào dùng chung cho mọi phương án.
2. Dùng cùng kiểu khóa, kiểu giá trị, trình biên dịch và mức tối ưu.
3. Tách sinh dữ liệu và in kết quả ra khỏi vùng đo thao tác lõi.
4. Xây từng phương án từ cùng dữ liệu; ghi rõ có tính thời gian dự trữ hay không.
5. Chạy cùng danh sách truy vấn, cộng đáp án vào một biến kiểm tra đủ rộng và xuất biến đó sau vùng đo.
6. Đo nhiều lần, xem cả giá trị điển hình lẫn các lần chậm bất thường.
7. Chạy từng phương án riêng khi đo bộ nhớ đỉnh.
8. Cuối cùng đo chương trình hoàn chỉnh với vào/ra giống lúc nộp.

Biến kiểm tra giúp kết quả tính toán được sử dụng và giúp phát hiện khác biệt đáp án, nhưng tổng bằng nhau không chứng minh mọi truy vấn đều đúng. Khi đối chiếu tính đúng, so sánh từng đáp án với một cách làm đơn giản trên test nhỏ.

Dùng `std::chrono::steady_clock` để đo khoảng thời gian trong C++. Nếu một lượt quá ngắn so với độ phân giải đồng hồ, tăng lượng công việc hoặc số lần lặp, đồng thời nói rõ số lần lặp. Không suy diễn từ vài lần tra cứu.

### 8.3. Bộ dữ liệu phải có nhiều hình dạng

| Trường hợp | Điều cần quan sát |
|---|---|
| Hầu hết khóa khác nhau | Chi phí lưu nhiều phần tử, cấp phát và kích thước bảng |
| Rất nhiều khóa trùng | Khác biệt giữa lưu `n` phần tử và chỉ lưu `m` khóa |
| Tất cả truy vấn trúng | Chi phí tìm được phần tử |
| Tất cả truy vấn trượt | Chi phí kết luận không tồn tại; kiểm tra có vô tình chèn không |
| Truy vấn lặp đi lặp lại một nhóm khóa nhỏ | Ảnh hưởng của dữ liệu đã nằm trong bộ nhớ đệm |
| Truy vấn rải khắp tập khóa | Hành vi khi làm việc trên vùng nhớ lớn hơn |
| Khóa tăng dần, giảm dần, ngẫu nhiên | Không chỉ đo một thứ tự đầu vào thuận lợi |
| Nhiều test nhỏ | Chi phí khởi tạo và dọn dẹp |
| Số lượng sát giới hạn | Thời gian, bộ nhớ đỉnh và dư địa an toàn |

Nếu đề có thao tác thêm, xóa, hãy đo đúng tỷ lệ thêm/xóa/tra cứu. Benchmark chỉ đọc không đại diện cho công việc liên tục thay đổi.

Không công bố kết luận như “bảng băm nhanh gấp ba” nếu chưa có số đo. Với số đo đã có, giới hạn kết luận vào môi trường, dữ liệu và cấu hình đã dùng.

### 8.4. Mẫu bảng ghi nhận

| Phương án | Cấu hình | Xây dựng | Truy vấn | Tổng | Bộ nhớ đỉnh | Đáp án khớp |
|---|---|---|---|---|---|---|
| Mảng sắp xếp | Lưu đủ `n` phần tử | Tự đo | Tự đo | Tự đo | Tự đo | Có/Không |
| Bảng băm | Hệ số tải, dự trữ ghi rõ | Tự đo | Tự đo | Tự đo | Tự đo | Có/Không |
| Cây cân bằng | Không có cấu hình băm | Tự đo | Tự đo | Tự đo | Tự đo | Có/Không |
| Nén tọa độ + mảng | Tính cả chuyển khóa sang mã | Tự đo | Tự đo | Tự đo | Tự đo | Có/Không |

Đừng giữ cả ba cấu trúc trong cùng một chương trình rồi lấy mức dùng bộ nhớ toàn tiến trình làm bộ nhớ riêng của cấu trúc cuối cùng.

## 9. Các đánh đổi thường quyết định kết quả chấm

### 9.1. Tái băm và tính hợp lệ của iterator

Khi bảng băm tái băm, iterator có thể bị vô hiệu. Không giữ iterator rồi tiếp tục dùng nó sau các thao tác có thể tái băm mà không kiểm tra quy tắc của container.

Tương tự, `vector` có thể đổi vùng nhớ khi tăng quá dung lượng; iterator, con trỏ và tham chiếu tới phần tử cũ có thể không còn hợp lệ. Tối ưu tốc độ mà gây lỗi truy cập không phải là tối ưu hợp lệ.

### 9.2. Tải thấp hơn không phải luôn nhanh hơn

Giảm hệ số tải có thể làm giảm số va chạm nhưng tăng vùng bucket, gây áp lực bộ nhớ và bộ nhớ đệm. Dự trữ quá nhiều cũng có thể đẩy lời giải tới giới hạn bộ nhớ.

Hãy thử cấu hình dựa trên số khóa có thể xuất hiện và đo toàn chương trình. Không sao chép một con số từ bài khác như một quy luật.

### 9.3. Dữ liệu bất lợi cho hàm băm

Bảo đảm kỳ vọng của bảng băm không tương đương bảo đảm xấu nhất của cây. Một số bộ khóa có thể phân bố không tốt với một hàm băm và cách chọn bucket cụ thể.

Hàm băm tùy biến hoặc có yếu tố ngẫu nhiên có thể giảm nguy cơ gặp mẫu khóa bất lợi trong một số tình huống, nhưng không biến bảng băm thành cấu trúc có chặn xấu nhất `O(1)`.

Khi giới hạn đòi hỏi thời gian ổn định, hãy cân nhắc cây hoặc sắp xếp thay vì chỉ cố sửa hằng số của bảng băm.

### 9.4. Xử lý ngoại tuyến có thể loại bỏ cả cấu trúc

Nếu được phép biết trước toàn bộ truy vấn và có thể khôi phục thứ tự đáp án, đôi khi sắp xếp dữ liệu cùng truy vấn rồi quét là đủ. Đây là thay đổi cách tổ chức thuật toán, không chỉ thay container.

Ngược lại, nếu truy vấn tiếp theo phụ thuộc đáp án trước đó, không được tự ý sắp xếp lại để dùng lời giải ngoại tuyến.

## 10. Quy trình chọn nhanh khi làm bài

1. **Liệt kê thao tác bắt buộc.** Có tìm cận hay duyệt theo thứ tự không?
2. **Kiểm tra miền khóa.** Nếu `U` nhỏ và đủ bộ nhớ, thử mảng trực tiếp trước.
3. **Xác định dữ liệu có thay đổi không.** Tập tĩnh thường đáng thử sắp xếp một lần.
4. **Xét mức độ lặp khóa.** Dùng `m` thay vì `n` khi ước lượng số nút của bảng tần suất.
5. **Tính tổng thời gian.** Không bỏ qua khởi tạo, sắp xếp, chuyển mã và dọn nhiều test.
6. **Tính bộ nhớ đỉnh.** Cộng cả cấu trúc trung gian và dung lượng dự trữ.
7. **Chọn bảo đảm phù hợp.** Kỳ vọng tốt có chấp nhận được hay cần chặn xấu nhất?
8. **Chỉ đo những phương án đúng chức năng và đúng độ phức tạp.** Ưu tiên đơn giản, dư địa an toàn và dễ kiểm tra.

Một vài lựa chọn điển hình:

| Tình huống | Điểm xuất phát hợp lý |
|---|---|
| Khóa đã là số nguyên trong miền nhỏ | Mảng trực tiếp |
| Chỉ tra cứu khóa trong tập tĩnh | Mảng sắp xếp hoặc bảng băm, rồi đo |
| Đếm tần suất trực tuyến, không cần thứ tự | Bảng băm, nếu chấp nhận bảo đảm kỳ vọng |
| Thêm/xóa và tìm cận liên tục | Cây cân bằng |
| Duyệt có thứ tự nhiều lần, ít cập nhật | Mảng sắp xếp |
| Tập khóa biết trước, nhiều thao tác dùng lại khóa | Nén tọa độ rồi dùng mảng cho phần xử lý chính |

Đây là điểm khởi đầu để phân tích, không phải bảng đáp án cố định cho mọi đề.

## 11. Bài tập tự kiểm tra

### Đề bài

**Bài 1.** Có tối đa 200 000 phần tử, khóa thuộc `[0, 100 000]`. Chỉ cần đếm tần suất và trả lời tra cứu. Cấu trúc nào nên được cân nhắc đầu tiên? Cần tính thêm chi phí nào nếu có nhiều test?

**Bài 2.** Có 200 000 khóa cố định, mỗi khóa là số nguyên 64-bit. Chương trình dùng mảng sắp xếp nhưng mỗi truy vấn lại duyệt tuyến tính để đếm khóa. Việc đổi sang `vector` đã đủ để có lời giải nhanh chưa?

**Bài 3.** Một bảng băm có 50 khóa sau khi xây dựng. Sau một triệu truy vấn đều hỏi các khóa không tồn tại, bảng có hơn một triệu khóa. Đâu là lỗi thao tác thường gặp?

**Bài 4.** Benchmark cho bảng băm chỉ đo truy vấn sau khi xây dựng, còn mảng lại đo cả sắp xếp. Có thể dùng kết quả để kết luận tổng thời gian của bảng băm tốt hơn không?

**Bài 5.** Cần thêm và xóa khóa, sau mỗi thao tác tìm khóa nhỏ nhất không bé hơn `x`. Vì sao thay cây bằng bảng băm không phải là một tối ưu tương đương?

### Gợi ý đối chiếu

1. Mảng trực tiếp có 100 001 ô là lựa chọn đáng thử đầu tiên. Kiểm tra bộ nhớ và tổng chi phí đặt lại mảng giữa các test; có thể chỉ xóa các ô đã chạm nếu phù hợp.
2. Chưa. Duyệt tuyến tính cho mỗi truy vấn vẫn có thể tốn `O(nq)`. Dùng hai cận nhị phân như ví dụ, hoặc gộp tần suất và tìm kiếm trên khóa phân biệt.
3. Có thể đang dùng `operator[]` để đọc. Khóa vắng mặt bị chèn với giá trị mặc định. Dùng `find` khi chỉ cần tra cứu.
4. Không. Hai vùng đo khác nhau. Phải so sánh cùng ý nghĩa thời gian và đo thêm tổng quá trình.
5. Bảng băm không cung cấp thứ tự khóa. Muốn tìm cận có thể phải quét nhiều phần tử hoặc duy trì cấu trúc phụ, làm thay đổi cả thuật toán lẫn bộ nhớ.

## 12. Kết luận

Đừng so sánh cấu trúc dữ liệu bằng một ký hiệu độ phức tạp duy nhất. Trong bài thi có giới hạn tài nguyên, lựa chọn tốt là lựa chọn đồng thời thỏa mãn:

- Đúng các thao tác đề yêu cầu.
- Có độ phức tạp phù hợp với số phần tử, số khóa và số truy vấn.
- Có chi phí bộ nhớ, cấp phát và truy cập dữ liệu chấp nhận được.
- Được kiểm tra bằng dữ liệu đại diện và phép đo công bằng.

Mảng thường là điểm xuất phát rất mạnh cho dữ liệu tĩnh hoặc khóa đã được nén. Cây trả chi phí để duy trì thứ tự khi cập nhật. Bảng băm trả chi phí băm và dung lượng dự phòng để có tra cứu kỳ vọng nhanh. Hãy chọn theo công việc thật của lời giải, không theo danh tiếng của container.
