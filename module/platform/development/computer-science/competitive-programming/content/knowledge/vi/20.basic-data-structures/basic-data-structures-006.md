# Đánh giá độ phức tạp, invalidation và chi phí cấp phát của container

Một lời giải có thể chọn đúng thuật toán nhưng vẫn vượt thời gian vì xóa đầu vector nhiều lần, sao chép cả container trong mỗi vòng hoặc cấp phát quá nhiều đối tượng nhỏ. Một lời giải khác có thể chạy đúng trên máy cá nhân rồi sai trên hệ thống chấm vì giữ iterator hay tham chiếu sau khi vùng lưu đã thay đổi.

Khi chọn container, cần trả lời ba câu hỏi cùng lúc:

```text
Các thao tác cần làm có độ phức tạp bao nhiêu?
Sau khi sửa container, những cách truy cập cũ nào còn hợp lệ?
Dữ liệu được cấp phát, di chuyển và giữ trong bộ nhớ như thế nào?
```

Bài học tập trung vào C++17 với các container thường gặp trong lập trình thi đấu. Những ví dụ cố ý sai được dùng để phân tích, không phải những đoạn nên chạy để xem có bị lỗi hay không. Hành vi không được bảo đảm có thể không gây crash ngay.

## 1. Đếm thao tác thật, không chỉ tên container

Một vòng lặp n lần gọi thao tác O(n) có thể tạo tổng O(n²), dù mã chỉ có một vòng for nhìn thấy được.

Ví dụ:

```cpp
while (!values.empty()) {
    values.erase(values.begin());
}
```

Với vector, mỗi lần xóa đầu phải dịch các phần tử còn lại. Nếu ban đầu có n phần tử, tổng số lần dịch có thể là:

```text
(n - 1) + (n - 2) + ... + 1 = O(n²).
```

Dùng deque để pop_front hoặc giữ vector kèm chỉ số đầu xử lý có thể tránh việc dịch này, tùy yêu cầu lưu dữ liệu của bài.

Ngược lại, một vòng while nằm trong vòng for chưa chắc bậc hai. Nếu mỗi phần tử được thêm một lần rồi bị xóa tối đa một lần, tổng số thao tác xóa vẫn có thể tuyến tính.

Cách phân tích nên bắt đầu bằng:

```text
Có bao nhiêu lần tra cứu, chèn, xóa, sao chép?
Mỗi lần chạm đến bao nhiêu phần tử?
Một phần tử có thể bị di chuyển lại bao nhiêu lần?
```

## 2. Ba kiểu bảo đảm thời gian thường bị nhầm

### Trường hợp xấu nhất của một lần gọi

Một thao tác có cận O(log n) trong trường hợp xấu nhất nghĩa là với mọi dữ liệu hợp lệ trong mô hình ấy, một lần gọi không vượt bậc chi phí đã nêu.

Ví dụ tra cứu trong map có số phép so sánh logarithm theo số khóa. Chi phí của từng phép so sánh vẫn phải được xét nếu khóa không phải kiểu nhỏ.

### Chi phí cộng dồn

Push_back của vector có chi phí cộng dồn O(1). Một lần riêng lẻ có thể cần cấp vùng lớn hơn và di chuyển nhiều phần tử; nhưng một chuỗi thêm thông thường có tổng công việc tuyến tính theo số phần tử được thêm, dưới giả định phép xử lý từng phần tử có chi phí hằng số.

Không suy ra rằng từng push có cùng thời gian hoặc không bao giờ cấp phát.

### Chi phí trung bình của cấu trúc băm

Tra cứu và chèn unordered_map có chi phí trung bình hằng số theo số phần tử, với chi phí băm, so sánh khóa phù hợp. Trường hợp xấu nhất một thao tác có thể tuyến tính khi nhiều khóa tập trung vào cùng vùng băm.

Không viết O(1) trường hợp xấu nhất chỉ vì container có tiền tố unordered. Reserve có thể giảm số lần rehash, nhưng không biến hàm băm xấu thành phân bố tốt hoặc tạo bảo đảm logarithm như cấu trúc cây có thứ tự.

Ba khái niệm này có lập luận khác nhau. Trong phân tích lời giải, nên ghi rõ đang dùng bảo đảm nào.

## 3. Bảng thao tác dưới các giả định thông thường

Gọi N là số phần tử hiện có. Bảng dưới tính số bước container với phép so sánh, băm, sao chép hoặc di chuyển một phần tử nhỏ là O(1).

| Container | Truy cập hoặc tìm | Thêm, xóa thường dùng | Điều cần chú ý |
|---|---|---|---|
| vector | Chỉ số O(1), tìm tuyến tính O(N) | Thêm cuối cộng dồn O(1), chèn/xóa giữa O(N) | Vùng liên tục có thể được cấp lại |
| deque | Chỉ số O(1), tìm tuyến tính O(N) | Hai đầu O(1), giữa có thể O(N) | Không phải một vùng phần tử liên tục |
| list | Không có truy cập chỉ số O(1), tìm O(N) | Một nút tại iterator đã biết có thể O(1) | Tìm đến vị trí đó vẫn có chi phí |
| map, set | Tìm theo khóa O(log(N + 1)) | Chèn theo khóa O(log(N + 1)) | Duy trì thứ tự khóa |
| unordered_map, unordered_set | Trung bình O(1), xấu nhất O(N) | Tương tự theo khóa, có thể rehash | Phụ thuộc hàm băm và bảng bucket |
| priority_queue | Xem top O(1) | Sửa heap theo O(log(N + 1)) | Không hỗ trợ tìm khóa tùy ý nhanh qua giao diện |

Xóa theo khóa, xóa theo iterator và xóa cả một khoảng có thể có các cận khác nhau. Không lấy một hàng trong bảng làm công thức cho mọi hàm thành viên của container.

Ví dụ list xóa một nút khi đã có iterator thì nhanh, nhưng để xóa phần tử thứ k bằng cách đi từ đầu cần O(k) bước tìm. Làm việc ấy nhiều lần có thể vẫn tốn O(n²).

Các đặc điểm lưu liên tục và quy tắc thao tác của vector được tổng hợp tại [cppreference: std::vector](https://en.cppreference.com/cpp/container/vector). Bảng là điểm bắt đầu; phân tích cuối cùng phải gắn với các lời gọi thật trong mã.

## 4. Size và capacity là hai đại lượng khác nhau

Với vector:

```text
size: số phần tử đang tồn tại, có thể truy cập hợp lệ.
capacity: số phần tử có thể chứa trong vùng đã cấp trước khi cần cấp lại.
```

Luôn có size không vượt capacity. Phần vùng nhớ từ size đến capacity chưa phải các phần tử có thể truy cập bằng operator[].

### Reserve không tạo phần tử

```cpp
std::vector<int> values;
values.reserve(1000);
// values.size() vẫn bằng 0.

// Sai: values[0] chưa tồn tại.
// values[0] = 7;

values.push_back(7);  // Đúng: tạo phần tử đầu.
```

Nếu muốn n phần tử int đã tồn tại và có giá trị ban đầu 0:

```cpp
std::vector<int> values(n, 0);
```

hoặc resize một vector đang có theo ý nghĩa phù hợp.

[cppreference: vector::reserve](https://en.cppreference.com/cpp/container/vector/reserve) nêu rõ reserve không thay size. Nó chỉ cấp lại khi yêu cầu lớn hơn capacity hiện tại, và việc cấp lại làm mất hiệu lực các cách truy cập cũ vào phần tử.

### Resize thay đổi số phần tử sống

Resize tăng có thể phải tạo thêm nhiều đối tượng và có thể cấp lại vùng nhớ. Resize giảm hủy các phần tử bị bỏ ở cuối. Dùng resize(n) không chỉ là đặt trước dung lượng để sau đó push thêm n phần tử nữa: cách đó sẽ làm size thành 2n nếu push đủ n lần tiếp.

Reserve không bảo đảm capacity đúng bằng số yêu cầu; nó bảo đảm ít nhất số đó sau khi thành công. Không viết kiểm thử bắt buộc thư viện tăng dung lượng theo đúng hệ số 2 hoặc theo một chuỗi cố định.

## 5. Vì sao reserve từng phần tử có thể phá chi phí cộng dồn?

Mẫu không nên dùng:

```cpp
for (int x : input) {
    values.reserve(values.size() + 1);
    values.push_back(x);
}
```

Nó cố điều khiển dung lượng tăng từng chút. Một triển khai có thể cấp đúng yêu cầu reserve, khiến gần như mỗi vòng đều cấp lại và di chuyển toàn bộ các phần tử cũ.

Tổng công việc di chuyển có thể theo:

```text
0 + 1 + 2 + ... + (n - 1) = O(n²).
```

Nếu biết tổng số phần tử tối đa hợp lý, gọi reserve một lần trước khi thêm. Nếu không biết, thường để cơ chế tăng trưởng của vector xử lý thay vì ép tăng dung lượng từng bước.

Reserve một cận rất lớn cũng có giá phải trả: chiếm dung lượng, có thể không cấp được và làm vượt giới hạn bộ nhớ. Chọn cận dựa vào dữ liệu hoặc ràng buộc đề, không dùng một số lớn tùy ý để tránh mọi lần cấp lại.

Reserve giúp kiểm soát việc cấp lại trong những lần thêm không vượt capacity, nhưng không sửa mọi nguyên nhân invalidation. Chèn hoặc xóa giữa vector vẫn có thể làm dịch các phần tử dù không cấp lại.

## 6. Invalidation là mất quyền dùng một cách truy cập cũ

Giả sử:

```cpp
std::vector<int> values = {10, 20, 30};
auto iterator = values.begin() + 1;
int* pointer = &values[1];
int& reference = values[1];
std::size_t index = 1;
```

Bốn biến lưu bốn loại thông tin:

| Loại | Thông tin đang giữ |
|---|---|
| Iterator | Một vị trí duyệt theo giao diện container |
| Con trỏ | Địa chỉ một đối tượng phần tử |
| Tham chiếu | Một cách truy cập trực tiếp đối tượng phần tử |
| Chỉ số | Một số dùng để truy cập lại theo vị trí |

Khi container đổi vùng lưu, iterator, pointer, reference có thể không còn được dùng để truy cập phần tử cũ. Chỉ số không trỏ vào vùng nhớ nên không bị dangling theo cùng cách, nhưng vẫn phải nằm trong size và vẫn phải mang ý nghĩa đúng sau thay đổi thứ tự.

Invalidation không nhất thiết làm chương trình báo lỗi ngay. Địa chỉ cũ có thể còn chứa những byte giống trước hoặc đã được dùng cho dữ liệu khác. Việc vẫn in ra 20 một vài lần không chứng minh tham chiếu còn hợp lệ.

Cũng cần phân biệt mất hiệu lực với đổi giá trị logic. Sort một vector không nhất thiết cấp lại vùng nhớ, nhưng hoán đổi các giá trị ở từng vị trí. Một chỉ số hoặc tham chiếu vẫn truy cập được một ô có thể không còn đại diện cho thực thể mà thuật toán muốn theo dõi.

## 7. Những quy tắc vector cần nhớ

Giả sử xét các phần tử thông thường, không phải chuyên biệt vector<bool>:

| Thao tác | Iterator, con trỏ, tham chiếu cũ tới phần tử |
|---|---|
| Push_back có cấp lại | Tất cả mất hiệu lực |
| Push_back không cấp lại | Các phần tử cũ còn hợp lệ; end cũ mất hiệu lực |
| Insert có cấp lại | Tất cả mất hiệu lực |
| Insert không cấp lại | Từ điểm chèn trở về sau mất hiệu lực |
| Erase một đoạn | Từ vị trí xóa đầu tiên trở về sau mất hiệu lực |
| Pop_back | Phần tử bị xóa mất hiệu lực; các phần tử trước còn hợp lệ |
| Reserve làm tăng capacity | Tất cả mất hiệu lực |
| Reserve không tăng capacity | Không gây invalidation |
| Clear | Các cách truy cập tới phần tử bị hủy mất hiệu lực |

End không trỏ tới một phần tử, nên không được dereference. Nó vẫn là iterator dùng làm mốc, và có thể mất hiệu lực khi size đổi. Không chỉ theo dõi tham chiếu tới phần tử mà bỏ qua iterator end đã lưu trong vòng lặp.

### Mẫu giữ tham chiếu qua cấp lại là sai

```cpp
std::vector<int> values = {10, 20};
int& first = values[0];
values.reserve(values.capacity() + 1);  // Yêu cầu lớn hơn dung lượng cũ.
// Không dùng first sau lần cấp lại này.
```

Với lượng dữ liệu nhỏ hợp lệ như ví dụ, reserve buộc tạo vùng lưu mới khi thành công. `first` vẫn trỏ tới đối tượng ở vùng cũ đã hết vòng đời; không thể dùng nó để đọc hoặc ghi phần tử đầu hiện tại.

### Ba cách sửa theo nhu cầu

Nếu chỉ cần giá trị cũ, sao chép ra một biến:

```cpp
int firstValue = values[0];
values.push_back(99);
// Dùng firstValue như một bản chụp độc lập.
```

Nếu cần truy cập lại phần tử ở cùng vị trí và chỉ thêm cuối:

```cpp
std::size_t position = 0;
values.push_back(99);
int firstValue = values[position];  // Lấy lại từ container hiện tại.
```

Nếu cần giữ tham chiếu trong một giai đoạn thêm cuối có cận đã biết, có thể reserve đủ **trước khi lấy tham chiếu**, rồi bảo đảm không vượt capacity và không thực hiện thao tác khác làm mất hiệu lực.

Gọi reserve sau khi đã giữ tham chiếu có thể chính là thao tác làm hỏng tham chiếu đó.

## 8. Chỉ số ổn định qua cấp lại, không ổn định qua mọi thay đổi

Giả sử có values bằng `[10, 20, 30]` và position bằng 1. Nếu chỉ push_back làm cấp lại, truy cập lại values[position] vẫn cho phần tử thứ hai hiện tại, vì thứ tự các phần tử cũ không đổi.

Nếu chèn 5 ở đầu, values thành `[5, 10, 20, 30]`; position bằng 1 nay chỉ tới 10, không còn là phần tử 20 mà ta định theo dõi. Số chỉ số vẫn tồn tại nhưng ý nghĩa thực thể đã thay đổi.

Nếu cần danh tính ổn định qua chèn, xóa hoặc sắp xếp, có thể giữ id riêng và một cơ chế tra cứu theo id. Hoặc chọn cách lưu nút có tính ổn định phù hợp. Mọi cách đều cần tính thêm chi phí, không có một kiểu biến thay thế cho mọi yêu cầu.

Trường hợp vector chứa unique_ptr cũng có hai tầng: cấp lại vector làm mất hiệu lực cách truy cập vào các ô unique_ptr cũ, nhưng không tự di chuyển đối tượng được cấp riêng mà unique_ptr sở hữu. Lựa chọn này thêm cấp phát và truy cập gián tiếp; không nên dùng chỉ để né việc phân tích vòng đời nếu một chỉ số là đủ.

## 9. Range-for và việc thêm vào chính vector đang duyệt

Mẫu sau không an toàn:

```cpp
for (int x : values) {
    values.push_back(x + 1);
}
```

Vòng range-for dùng iterator và mốc kết thúc được xác định cho quá trình duyệt. Push_back có thể cấp lại làm hỏng iterator hiện tại; kể cả reserve đủ để không cấp lại, end cũ vẫn mất hiệu lực khi thêm phần tử.

Nếu mục tiêu là xét đúng những phần tử có trước vòng lặp, chụp số lượng và dùng chỉ số:

```cpp
std::size_t originalSize = values.size();
for (std::size_t i = 0; i < originalSize; ++i) {
    int x = values[i];
    values.push_back(x + 1);
}
```

Giá trị x được sao chép trước khi push. Chỉ số i không trỏ vào vùng nhớ cũ, và originalSize làm các phần tử vừa thêm không bị xử lý tiếp trong cùng đợt.

Nếu thật sự muốn xử lý cả các phần tử mới như một hàng công việc, có thể dùng chỉ số head nhỏ hơn size hiện tại. Khi đó phải có điều kiện dừng hoặc đánh dấu bảo đảm không tạo công việc vô hạn. Đổi từ originalSize sang values.size() là đổi tập phần tử được xử lý, không chỉ đổi một chi tiết an toàn.

Nếu cần xóa hoặc chèn giữa trong khi duyệt, lập luận chỉ số trên không đủ: chỉ số các phần tử sau vị trí sửa có thể đổi. Cần chọn mẫu xử lý theo mục tiêu cụ thể.

## 10. Xóa trong khi duyệt: iterator hợp lệ chưa chắc đủ nhanh

Mẫu xóa theo iterator đúng về vòng đời:

```cpp
for (auto it = values.begin(); it != values.end(); ) {
    if (*it < 0) {
        it = values.erase(it);
    } else {
        ++it;
    }
}
```

Erase trả một iterator mới tới phần tử sau vùng bị xóa, hoặc end mới. Không tăng it lần nữa ngay sau nhánh xóa vì phần tử vừa dịch vào vị trí ấy chưa được xét.

Quy tắc erase và giá trị trả về được mô tả tại [cppreference: vector::erase](https://en.cppreference.com/cpp/container/vector/erase).

Mẫu này an toàn nhưng có thể O(n²) nếu xóa nhiều phần tử, vì mỗi erase vẫn dịch phần đuôi.

### Lọc một lần bằng erase-remove trong C++17

```cpp
#include <algorithm>

values.erase(
    std::remove_if(values.begin(), values.end(),
                   [](int x) { return x < 0; }),
    values.end());
```

Remove_if dồn những phần tử cần giữ về đầu, giữ thứ tự tương đối của chúng, và trả mốc kết thúc logic mới. Nó không tự làm vector ngắn lại. Erase đoạn đuôi sau đó mới hủy phần dư và đổi size.

Số lần xét và di chuyển phần tử theo O(n). Các cách truy cập cũ tới những giá trị bị di chuyển không nên được dùng như thể còn theo dõi đúng phần tử cũ; thao tác lọc thay cách bố trí nội dung.

Không dùng std::erase_if nếu đang yêu cầu C++17 vì giao diện ấy thuộc chuẩn sau. Mẫu erase-remove diễn đạt được việc lọc trong môi trường của bài.

### Khi thứ tự không quan trọng

Có thể thay phần tử cần xóa bằng phần tử cuối rồi pop_back để tránh dịch cả đuôi. Nhưng thao tác đó đổi thứ tự và đổi phần tử ở vị trí đang xét; nếu có bảng id đến vị trí phải cập nhật cả bảng đó.

Không dùng cách này khi đề cần giữ thứ tự ban đầu hoặc khi các chỉ số khác đang đại diện cho vị trí cũ.

## 11. Deque: tham chiếu ổn định không đồng nghĩa iterator ổn định

Deque cho phép thêm ở đầu và cuối mà không phải di chuyển mọi phần tử đang có như vector chèn đầu. Nhưng quy tắc của iterator khác quy tắc của tham chiếu.

Ví dụ:

```cpp
std::deque<int> values = {10, 20};
int& first = values.front();
auto it = values.begin();

values.push_back(30);
// first vẫn tham chiếu tới phần tử 10.
// Không tiếp tục dùng it cũ sau push_back.
```

Theo [cppreference: deque::push_back](https://en.cppreference.com/cpp/container/deque/push_back), thao tác thêm cuối làm mất hiệu lực các iterator, kể cả end, nhưng không làm mất các tham chiếu tới phần tử cũ. Thêm đầu cũng cần phân biệt hai loại cách truy cập theo cùng tinh thần.

Nếu xóa chính phần tử được tham chiếu, tham chiếu đương nhiên không còn được dùng. Chèn hoặc xóa ở giữa deque còn có thể làm mất hiệu lực cả iterator và tham chiếu tới các phần tử khác.

[Quy tắc deque::erase](https://en.cppreference.com/cpp/container/deque/erase) phân biệt xóa ở đầu, cuối và giữa. Iterator end có quy tắc riêng: chẳng hạn xóa ở đầu mà không xóa phần tử cuối khác với xóa phần tử cuối. Khi không cần giữ các iterator ấy, lấy lại chúng sau thao tác là cách tổ chức đơn giản hơn việc dựa vào một trường hợp biên khó theo dõi.

Deque không có reserve như vector và không bảo đảm mọi phần tử nằm liên tục. Nếu một hàm cần con trỏ tới một mảng liên tục có N phần tử, không truyền `&dq[0]` rồi giả định có thể đi tiếp đủ N phần tử bằng số học con trỏ.

## 12. Container theo nút: ổn định có điều kiện và có giá

### List

List hỗ trợ chèn hoặc xóa một nút ở vị trí iterator đã biết mà không phải dịch các giá trị phía sau. Thêm nút không làm mất iterator và tham chiếu tới các nút đang có; xóa nút làm mất cách truy cập tới chính nút đó.

Các đặc điểm này được mô tả tại [cppreference: std::list](https://en.cppreference.com/cpp/container/list).

Đổi lại, list không có truy cập chỉ số như vector. Tìm một nút bằng cách đi từ đầu có chi phí tuyến tính. Các nút thường có phần lưu liên kết và cấp phát riêng, nên lượng nhớ không chỉ là tổng kích thước dữ liệu.

Không chọn list chỉ vì “xóa O(1)” nếu thuật toán mỗi lần vẫn phải quét để tìm vị trí xóa. Khi chủ yếu duyệt toàn bộ và lọc một lần, vector với phép dồn tuyến tính có thể phù hợp hơn về cấu trúc thao tác.

### Map và set có thứ tự

Chèn map không làm mất hiệu lực iterator, tham chiếu tới các phần tử đã có, theo [cppreference: map::insert](https://en.cppreference.com/cpp/container/map/insert). Xóa một phần tử làm mất cách truy cập tới phần tử ấy, không phải mọi phần tử còn lại.

Mẫu xóa khi duyệt:

```cpp
for (auto it = counts.begin(); it != counts.end(); ) {
    if (it->second == 0) {
        it = counts.erase(it);
    } else {
        ++it;
    }
}
```

Mẫu trên giả sử counts là map từ khóa sang số đếm và không chèn thêm trong quá trình duyệt. Sau erase, chỉ dùng iterator được trả về; không tăng một iterator đã bị xóa.

Sự ổn định của iterator không bảo đảm vòng lặp có đúng ngữ nghĩa. Nếu liên tục chèn những khóa mới nằm phía sau trong thứ tự duyệt, vòng lặp có thể thấy thêm các phần tử ấy, xử lý nhiều hơn dự kiến hoặc không kết thúc. Cần quy định xử lý tập phần tử ban đầu hay cả phần mới.

Tính ổn định là một điều kiện an toàn bộ nhớ, không phải bằng chứng thuật toán duyệt đúng tập công việc.

## 13. Unordered_map: rehash làm đổi cấu trúc duyệt

Unordered_map tổ chức các khóa vào những bucket theo hàm băm. Khi số phần tử tăng hoặc khi yêu cầu reserve, rehash, số bucket và cách tổ chức duyệt có thể thay đổi.

Những điều cần phân biệt:

```text
Thêm một phần tử mà không rehash: iterator tới các phần tử cũ còn hợp lệ.
Thêm có rehash: iterator cũ mất hiệu lực.
Rehash: tham chiếu và con trỏ tới phần tử còn tồn tại không bị mất chỉ vì rehash.
Xóa một phần tử: cách truy cập tới phần tử ấy mất hiệu lực.
```

Quy tắc iterator và tham chiếu khác nhau được nêu tại [cppreference: std::unordered_map](https://en.cppreference.com/cpp/container/unordered_map).

### Một lỗi giữ iterator qua các lần chèn

```cpp
auto it = table.find(key);
// Giả sử it khác table.end().

for (const auto& entry : incoming) {
    table.emplace(entry.first, entry.second);
}

// Không dùng it cũ nếu các lần chèn có thể rehash.
```

Nếu cần tìm lại phần tử, giữ khóa theo cách độc lập rồi gọi find sau các thay đổi. Nếu dùng một tham chiếu tới mapped value, phải kiểm tra quy tắc ổn định và bảo đảm phần tử đó không bị erase hoặc container không bị hủy hay gán thay toàn bộ.

Không suy rộng câu “rehash không làm mất tham chiếu tới phần tử” thành “mọi thao tác unordered_map đều giữ tham chiếu”. Clear và erase hủy đối tượng; tham chiếu tới đối tượng đã hủy không được dùng.

### Duyệt và đồng thời thêm khóa mới

Range-for trên unordered_map dùng iterator. Chèn khóa trong chính vòng duyệt có thể rehash, làm iterator mất hiệu lực. Ngay cả khi đã chuẩn bị để không rehash, việc có duyệt những khóa mới hay không không nên được dùng như một cơ chế xử lý công việc tùy ý.

Một cách rõ ràng là thu các cập nhật vào danh sách riêng, hoàn tất vòng duyệt hiện tại rồi mới chèn. Nếu muốn lan truyền trạng thái mới cho đến hết, tổ chức một hàng công việc và một bảng tra cứu với bất biến rõ ràng.

## 14. Reserve của bảng băm không giống reserve của vector

Với unordered_map, reserve dự trù số phần tử theo chính sách tải và số bucket. Nó không tạo ra những khóa có thể truy cập sẵn, cũng không có nghĩa mọi nút dữ liệu tương lai đều được cấp một lần như một mảng liên tục.

Ví dụ:

```cpp
std::unordered_map<long long, int> frequency;
frequency.reserve(expectedDistinctKeys);
```

Có thể giảm số lần rehash khi thêm lượng khóa đã dự tính, nhưng các phép chèn vẫn có thể cần tạo nút và lưu khóa, giá trị. Nếu thêm vượt cận dự trù hoặc thay chính sách tải, việc rehash có thể xuất hiện lại.

Nếu điều chỉnh max_load_factor, cần chọn chính sách trước khi reserve theo số phần tử dự định. Hạ tải có thể dùng nhiều bucket hơn; không phải một tối ưu miễn phí cho mọi dữ liệu.

Nên thực hiện reserve trước giai đoạn giữ iterator lâu dài, và không giữ iterator cũ qua một lời gọi reserve hoặc rehash mà tiếp tục dùng như thể cấu trúc duyệt chưa đổi.

### Operator[] có thể là một phép chèn

```cpp
if (frequency[x] == 0) {
    // ...
}
```

Nếu x chưa có, phép truy cập có thể tạo khóa x với mapped value mặc định. Một câu tưởng chỉ kiểm tra có thể làm size tăng, cấp thêm nút và gây rehash.

Khi chỉ cần đọc mà không chèn trong C++17:

```cpp
auto it = frequency.find(x);
int count = (it == frequency.end() ? 0 : it->second);
```

Khi đang đếm và cố ý tạo khóa lần đầu, `++frequency[x]` lại là một cách dùng đúng. Cần phân biệt mục đích, không cấm operator[] trong mọi tình huống.

Hàm contains không thuộc C++17, nên không dùng nó trong một chương trình yêu cầu đúng chuẩn này.

## 15. Chi phí phần tử có thể lớn hơn chi phí quản lý container

Những cận theo số phần tử thường giả định mỗi phép so sánh, băm hoặc di chuyển có chi phí đơn giản. Nếu phần tử chứa dữ liệu lớn, cần phân tích thêm.

### Sao chép khi truyền tham số

```cpp
void inspect(std::vector<int> values);
```

Nhận vector theo giá trị có thể sao chép toàn bộ phần tử khi gọi với một vector lvalue. Nếu chỉ đọc:

```cpp
void inspect(const std::vector<int>& values);
```

tránh bản sao đó. Nếu hàm cần sở hữu một bản độc lập hoặc cố ý nhận rồi di chuyển tiếp, truyền theo giá trị có thể phù hợp; chữ ký hàm cần khớp mục đích.

Trong range-for:

```cpp
for (auto row : matrix) {
    // row là một bản sao của hàng.
}
```

khác với:

```cpp
for (const auto& row : matrix) {
    // Chỉ đọc hàng gốc.
}
```

Với matrix có nhiều hàng dài, những bản sao tạo lượng công việc và cấp phát đáng kể dù thân vòng lặp rất ngắn.

### Chi phí khóa chuỗi

Map có O(log N) phép so sánh khi tìm khóa, nhưng so hai chuỗi có thể phải đọc một tiền tố dài. Băm một chuỗi cũng cần xử lý dữ liệu khóa theo hàm băm đang dùng, không tự là một phép toán hằng số theo độ dài chuỗi.

Nếu độ dài khóa tối đa là L, mô hình phân tích cần phản ánh chi phí ấy. Khi các chuỗi có tiền tố chung dài, số lần đọc ký tự có thể tăng dù số phép gọi comparator vẫn đúng cận logarithm.

### Emplace không loại mọi di chuyển

Emplace_back có thể tạo phần tử từ đối số mà tránh một đối tượng tạm trong một số cách gọi. Nhưng nếu vector hết capacity, nó vẫn cần cấp vùng mới và di chuyển hoặc sao chép các phần tử cũ theo khả năng của kiểu dữ liệu.

Đổi mọi push_back thành emplace_back không sửa một thuật toán O(n²), không làm iterator ổn định qua cấp lại và không bảo đảm mọi kiểu dữ liệu được di chuyển miễn phí.

## 16. Chi phí cấp phát và tính cục bộ bộ nhớ

Vector lưu phần tử liên tục. Khi duyệt tuần tự một vector các số nhỏ, các lần truy cập thường có tính cục bộ tốt. Container theo nút có thể cần theo các địa chỉ nằm rải rác, cùng phần lưu liên kết hoặc bucket.

Đây là lý do hai cấu trúc cùng thời gian O(n) cho một lượt duyệt vẫn có thể khác đáng kể về thời gian thực tế. Tuy nhiên không có một hệ số tốc độ đúng cho mọi kiểu phần tử, thư viện và máy chấm.

### Nhiều container nhỏ cũng có giá

```cpp
std::vector<std::vector<int>> graph(n);
```

tạo n đối tượng vector hàng. Khi thêm cạnh, mỗi hàng có cơ chế cấp vùng riêng. Bộ nhớ gồm:

```text
Các đối tượng vector của n hàng.
Dung lượng phần tử đã cấp của từng hàng.
Phần phụ quản lý những vùng cấp phát.
```

Không chỉ tính m cạnh nhân sizeof(int) rồi kết luận đó là toàn bộ mức sử dụng bộ nhớ.

Nếu biết bậc của các đỉnh, có thể đếm bậc trước rồi reserve từng hàng theo số cạnh thật của nó. Đổi lại, để làm hai lượt có thể phải giữ danh sách cạnh đầu vào hoặc đọc từ một nguồn cho phép đọc lại; dữ liệu giữ thêm cũng phải tính.

Một cách khác là lưu các cạnh liên tục với mảng offset cho từng đỉnh. Nó giảm số vùng cấp phát nhưng khó sửa danh sách cạnh động hơn. Chọn theo các thao tác của đề, không chỉ theo mong muốn ít lần cấp phát.

Không reserve m phần tử cho mọi hàng trong graph: cách ấy có thể yêu cầu vùng nhớ theo n*m dù chỉ có m cạnh tổng cộng.

### Hai tầng invalidation của vector lồng nhau

Nếu số hàng graph cố định và chỉ push_back vào graph[u], một tham chiếu tới chính đối tượng vector hàng vẫn còn tồn tại. Nhưng tham chiếu hoặc iterator tới một phần tử cạnh bên trong hàng có thể mất hiệu lực khi hàng cấp lại.

Nếu còn push_back thêm hàng vào vector ngoài graph, các cách truy cập tới những đối tượng hàng cũ cũng có thể mất hiệu lực do cấp lại tầng ngoài. Cần xác định đang giữ đối tượng ở tầng nào.

## 17. Clear, shrink và tái sử dụng qua nhiều test

Clear của vector hủy các phần tử đang có và đưa size về 0, nhưng giữ capacity để có thể dùng lại. Với kiểu có destructor phức tạp, việc hủy các phần tử có chi phí; với kiểu tầm thường, triển khai có thể tối ưu mạnh phần công việc đó.

Mẫu tái sử dụng:

```cpp
std::vector<int> work;
work.reserve(maximumNeeded);

for (int test = 0; test < testCount; ++test) {
    work.clear();
    // Đọc và thêm dữ liệu của test hiện tại.
}
```

Phù hợp khi vùng nhớ tối đa đó vẫn trong giới hạn và các test cần dùng lại. Không phải mỗi test đều phải cấp vùng mới.

### Shrink_to_fit không phải cam kết giải phóng tức thì

[cppreference: vector::shrink_to_fit](https://en.cppreference.com/cpp/container/vector/shrink_to_fit) mô tả đây là yêu cầu không bắt buộc được đáp ứng để giảm dung lượng dư. Nếu nó gây cấp lại, các cách truy cập vào phần tử cũ mất hiệu lực.

Gọi shrink_to_fit sau từng lần pop rồi lại push có thể tạo thêm công việc cấp phát và di chuyển. Chỉ dùng khi có lý do cụ thể từ vòng đời dữ liệu, không coi đó là bước phải thêm để chương trình nhanh hoặc ít bộ nhớ hơn.

Hủy container có thể trả vùng cấp phát cho bộ cấp phát, nhưng mức bộ nhớ mà hệ điều hành hoặc hệ thống chấm quan sát có thể không giảm ngay như phép tính số phần tử. Không suy ra các số đo này chỉ từ lời gọi clear hay shrink.

Nếu cần kết thúc vòng đời một cấu trúc lớn rồi làm việc khác, đặt nó trong một phạm vi cục bộ thích hợp có thể giúp phần mã phản ánh rõ thời điểm không còn cần dữ liệu. Mọi tham chiếu tới phần tử của nó cũng phải kết thúc trước khi dùng lại ở bên ngoài phạm vi ấy.

## 18. Chương trình mẫu: lọc, thống kê và truy vấn

### Đề bài

Cho n số nguyên và ngưỡng T. Giữ lại những số không nhỏ hơn T theo đúng thứ tự ban đầu. Tính số lượng, tổng các số được giữ và trả lời q truy vấn số lần xuất hiện trong dãy đã lọc.

Ràng buộc:

```text
0 ≤ n, q ≤ 200000
-10^9 ≤ T, a[i], x của mỗi truy vấn ≤ 10^9
```

Đầu vào:

```text
n q T
a[0] a[1] ... a[n - 1]
x[0]
...
x[q - 1]
```

Khi n bằng 0, không có giá trị dãy cần đọc. Khi q bằng 0, không có truy vấn.

Đầu ra:

1. Dòng đầu là số phần tử còn lại và tổng của chúng.
2. Dòng tiếp theo là dãy đã lọc, cách nhau bằng dấu cách; in dòng rỗng nếu không còn phần tử.
3. Với mỗi truy vấn, in một dòng số lần xuất hiện tương ứng.

Ví dụ:

```text
Input
6 4 3
5 -1 3 5 0 7
5
-1
7
100

Output
4 20
5 3 5 7
2
0
1
0
```

### Chương trình C++17

```cpp
#include <algorithm>
#include <iostream>
#include <unordered_map>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, queryCount;
    long long threshold;
    std::cin >> n >> queryCount >> threshold;

    std::vector<long long> values;
    values.reserve(n);

    for (int i = 0; i < n; ++i) {
        long long x;
        std::cin >> x;
        values.push_back(x);
    }

    auto newEnd = std::remove_if(
        values.begin(), values.end(),
        [threshold](long long x) { return x < threshold; });
    values.erase(newEnd, values.end());

    std::unordered_map<long long, int> frequency;
    frequency.reserve(values.size());

    long long sum = 0;
    for (long long x : values) {
        sum += x;
        ++frequency[x];
    }

    std::cout << values.size() << ' ' << sum << '\n';
    for (std::size_t i = 0; i < values.size(); ++i) {
        if (i > 0) {
            std::cout << ' ';
        }
        std::cout << values[i];
    }
    std::cout << '\n';

    for (int i = 0; i < queryCount; ++i) {
        long long x;
        std::cin >> x;
        auto it = frequency.find(x);
        std::cout << (it == frequency.end() ? 0 : it->second) << '\n';
    }

    return 0;
}
```

### Những quyết định liên quan đến container

- Reserve một lần theo n trước khi push, không reserve từng phần tử.
- Không truy cập các ô chỉ mới được reserve nhưng chưa có trong size.
- Lọc một lượt bằng remove_if rồi erase đuôi, tránh dịch đuôi lặp lại.
- Không giữ iterator hoặc tham chiếu cũ qua bước lọc; newEnd chỉ được dùng ngay cho thao tác erase tương ứng.
- Tần suất được xây sau khi lọc, nên không cần sửa hàng loạt khóa để trừ các phần tử đã bỏ.
- Khi đếm, operator[] cố ý tạo khóa mới; khi truy vấn, find không tạo khóa vắng mặt.
- Iterator của find chỉ dùng ngay trong giai đoạn không chèn hoặc xóa bảng.
- Tổng có độ lớn tối đa `200000*10^9 = 2*10^14`, nên dùng long long. Tần suất mỗi khóa không vượt n, đủ trong int ở miền này.

Reserve của bảng băm lấy số phần tử đã giữ làm một cận trên cho số khóa phân biệt. Nếu mọi giá trị trùng nhau, cận này có thể rộng hơn nhiều số khóa thật và dùng nhiều bucket hơn cần thiết. Đây là lựa chọn đơn giản của chương trình, không phải bảo đảm cách reserve ấy tối ưu bộ nhớ cho mọi phân bố.

### Tính đúng và độ phức tạp

Bước lọc giữ đúng những giá trị thỏa `x ≥ T`, giữ thứ tự tương đối. Duyệt các giá trị ấy cộng đúng mỗi số một lần vào sum và tăng đúng một lần tần suất của khóa tương ứng. Mỗi find sau đó trả số đếm đã có hoặc 0 nếu khóa không xuất hiện.

Thời gian lọc, tính tổng và xuất dãy theo O(n). Với chi phí băm số nguyên thông thường, phần xây tần suất và q truy vấn có thời gian trung bình O(n + q). Trường hợp băm xấu có thể tăng đến bậc O((n + q)(n + 1)); không có bảo đảm tuyến tính trường hợp xấu nhất chỉ từ tên unordered_map.

Bộ nhớ theo O(n) ở cách cài đặt mẫu, gồm vector còn giữ capacity ban đầu và bảng băm có tối đa n khóa cùng bucket dự trù. Việc lọc còn m phần tử không tự giảm capacity vector về m.

Nếu cần một cận thời gian xác định hơn theo số phép so sánh, có thể xem map hoặc một cách sắp xếp rồi tìm kiếm nhị phân, với thời gian và dữ liệu giữ thêm tương ứng. Thay cấu trúc phải bảo toàn yêu cầu xuất dãy lọc theo thứ tự ban đầu.

## 19. Ước lượng bộ nhớ cực đại của toàn quá trình

Một biểu thức hữu ích cho vector phần tử đơn giản là:

```text
Dung lượng vùng phần tử gần bằng capacity × sizeof(T),
chưa tính phần quản lý của container và bộ cấp phát.
```

Không dùng size để thay capacity nếu muốn hiểu phần vùng nhớ được giữ. Với kiểu chứa dữ liệu cấp riêng như string hoặc vector, sizeof(T) chỉ là kích thước đối tượng vỏ, chưa tính toàn bộ nội dung nó quản lý.

Khi vector cấp lại, vùng cũ và vùng mới có thể cùng tồn tại trong thời gian chuyển phần tử. Bộ nhớ cực đại không nhất thiết bằng vùng mới sau cùng. Tương tự, tạo một bản sao lớn để lọc hoặc sắp rồi giữ cả bản gốc có thể làm đỉnh bộ nhớ tăng.

Với container theo nút hoặc bảng băm, còn có:

```text
Khóa và giá trị.
Liên kết hoặc cấu trúc quản lý của mỗi nút.
Mảng bucket, nếu có.
Độ căn chỉnh và phần phụ của các lần cấp phát.
Dung lượng tạm trong lúc xây lại hoặc sao chép.
```

Không mặc định một nút map hoặc unordered_map có số byte cố định trên mọi thư viện, kiến trúc và kiểu dữ liệu. Nếu cần một con số cụ thể, phải đo trên môi trường tương ứng hoặc ghi rõ đó là một giả định, không biến phép ước lượng thành số đo thực tế.

Khi tổng kích thước dữ liệu của mọi test có cận chung, tái sử dụng vùng làm việc có thể thuận tiện. Nếu từng test nhỏ nhưng chương trình giữ kết quả hoặc container của tất cả test, bộ nhớ có thể tăng theo tổng thay vì theo test lớn nhất. Cần xem đối tượng sống đến lúc nào.

## 20. Chọn container từ toàn bộ tập thao tác

Một quy trình thực dụng trước khi cài:

1. Liệt kê các thao tác, tần suất và số phần tử tối đa.
2. Xác định có cần thứ tự, trùng khóa, truy cập chỉ số hoặc tìm theo khóa không.
3. Xác định có giữ iterator, con trỏ, tham chiếu qua thao tác sửa không.
4. Ước lượng dữ liệu sống và dung lượng cấp phát cực đại.
5. Xem chi phí kiểu phần tử, comparator và hàm băm.
6. Chọn cách tổ chức giúp giữ bất biến đơn giản, rồi tính tổng thời gian.

Ví dụ:

| Tình huống | Điều quyết định |
|---|---|
| Đọc n số, lọc rồi duyệt tuần tự | Vector và lọc một lượt phù hợp thao tác |
| Hàng đợi dài, liên tục lấy đầu | Tránh erase đầu vector; xét deque hoặc chỉ số head |
| Tra cứu khóa thưa, không cần thứ tự | Bảng băm có thể phù hợp, kèm cận trung bình và bộ nhớ |
| Cần lower_bound theo thứ tự trong lúc thêm, xóa | Xem container có thứ tự và hàm thành viên phù hợp |
| Giữ vị trí nút trong nhiều lần chèn | Cần xem bảo đảm invalidation, không chỉ thời gian chèn |
| Dữ liệu gần như cố định, rất nhiều truy vấn | Tiền xử lý và lưu liên tục có thể giảm thao tác động |

Một lưu ý về tìm kiếm: `std::lower_bound` trên iterator không có truy cập ngẫu nhiên có thể cần nhiều lần tăng iterator, dù số so sánh logarithm. Với set hoặc map, dùng hàm lower_bound thành viên để khai thác cấu trúc tìm kiếm của chính container.

Không đổi vector sang list, map hoặc unordered_map chỉ theo một khẩu hiệu như “chèn nhanh” hay “tra cứu O(1)”. Phải tính công việc tìm vị trí, phân bố khóa, nhu cầu thứ tự và dữ liệu cần giữ.

## 21. Kiểm thử tính đúng và độ ổn định

### Ca cho chương trình lọc, thống kê

| Dữ liệu | Điều cần kiểm tra |
|---|---|
| n bằng 0, có truy vấn | Dòng dãy rỗng đúng định dạng; mọi tần suất bằng 0 |
| q bằng 0 | Không đọc hoặc in truy vấn không tồn tại |
| Mọi số nhỏ hơn T | Lọc hết, tổng bằng 0 |
| Mọi số bằng T | Giữ đủ, không nhầm dấu so sánh |
| Dãy xen kẽ số bị bỏ và số được giữ | Không bỏ sót phần tử vừa dịch vào khi lọc |
| Nhiều giá trị trùng nhau | Tần suất đúng, số khóa khác số phần tử |
| Truy vấn nhiều khóa vắng mặt | Bảng không tăng chỉ vì đọc |
| T bằng số âm, dãy toàn âm | Tổng và điều kiện lọc vẫn đúng |
| Nhiều giá trị gần `10^9` | Tổng không tràn int |

Có thể đối chiếu với một lời giải tham chiếu chỉ đẩy các phần tử hợp lệ vào vector mới rồi đếm trực tiếp mỗi truy vấn trên dữ liệu nhỏ. Nó giúp tách lỗi lọc khỏi lỗi truy vấn.

### Kiểm tra những mốc có thể cấp lại

Với vector, có thể theo dõi size và capacity trong một chương trình thử nghiệm hợp lệ. Để kiểm tra logic sau cấp lại, thiết kế mã chỉ giữ chỉ số hoặc bản sao rồi truy cập lại từ container.

Không viết một kiểm thử mong rằng đọc tham chiếu đã mất hiệu lực sẽ luôn crash. Kết quả của hành vi sai ấy không phải một đặc tả đáng tin cậy để xác nhận quy tắc.

Với unordered_map, có thể quan sát bucket_count để hiểu khi nào cấu trúc đổi, nhưng không đặt kỳ vọng về một dãy số bucket cụ thể của mọi thư viện. Bài toán cần đúng theo giao diện, không phụ thuộc tình cờ một test chưa chạm ngưỡng rehash.

### Công cụ chẩn đoán cục bộ

Trong môi trường có hỗ trợ, AddressSanitizer có thể giúp phát hiện một số truy cập vùng đã giải phóng hoặc ngoài miền. Chế độ kiểm tra iterator của thư viện có thể phát hiện thêm các lỗi iterator không còn hợp lệ. Mức hỗ trợ và cách bật phụ thuộc bộ biên dịch, thư viện đang dùng.

Không phải mọi truy cập ngoài size nhưng vẫn nằm trong capacity đều được mọi cấu hình phát hiện, và không phải mọi iterator sai đều tạo một truy cập vùng đã giải phóng. Không thấy báo lỗi không chứng minh chương trình đúng.

Các gợi ý kiểm thử và chẩn đoán là hướng dẫn dành cho người học. Tài liệu không tuyên bố đã chạy mã, đo bộ nhớ hay nhận kết quả chấp nhận từ hệ thống chấm.

## 22. Đo hiệu năng sao cho kết quả có ý nghĩa

Sau khi mã đúng trên các kiểm tra phù hợp, nếu cần so sánh cách lưu:

- Dùng cùng dữ liệu và cùng điều kiện biên dịch tối ưu.
- Đo riêng công việc cần so, hoặc ghi rõ nếu thời gian gồm nhập xuất và sinh dữ liệu.
- Dùng nhóm dữ liệu gần giới hạn, không chỉ dữ liệu nhỏ.
- Thay phân bố: nhiều khóa trùng, nhiều khóa phân biệt, chèn ở đầu, thêm cuối, nhiều lần xóa.
- Quan sát cả thời gian và bộ nhớ cực đại, không chỉ size cuối.

Có thể ghi số lần capacity hoặc bucket_count thay đổi để tìm nguyên nhân cấp phát, nhưng số liệu này phản ánh triển khai cụ thể. Không biến một lần đo thành một quy tắc rằng container A luôn nhanh hơn B.

Chế độ chẩn đoán có thể làm chương trình chậm hơn hoặc đổi cách quản lý iterator. Dùng nó để tìm lỗi, rồi đánh giá giới hạn thời gian theo điều kiện chạy thích hợp; không so hai biến thể với các cấu hình khác nhau mà không nêu rõ.

Nếu đã thấy tổng phép dịch theo n² do erase đầu vector, nên sửa nguyên nhân cấu trúc đó trước khi thử những điều chỉnh nhỏ như đổi tên hàm chèn hoặc tinh chỉnh một hệ số reserve.

## 23. Đọc biểu hiện lỗi trên hệ thống chấm

| Biểu hiện | Câu hỏi nên kiểm tra |
|---|---|
| Sai hoặc crash chỉ khi dữ liệu lớn hơn | Có tham chiếu, iterator cũ bị lộ khi vector cấp lại hay bảng băm rehash không? |
| Sai sau nhiều lần xóa | Có tăng iterator đã bị xóa hoặc bỏ qua phần tử vừa dịch vào không? |
| Đã reserve nhưng vẫn truy cập lỗi | Chỉ số có nhỏ hơn size, hay chỉ nhỏ hơn capacity? |
| Chỉ sai ở một thư viện khác | Mã có dựa vào hệ số tăng capacity, thứ tự duyệt bảng băm hoặc iterator không được bảo đảm không? |
| TLE dù chỉ có một vòng for | Trong mỗi vòng có sao chép container, xóa giữa, tìm tuyến tính hoặc băm khóa dài không? |
| TLE khi thêm dữ liệu | Có reserve tăng từng đơn vị hoặc cấp lại cấu trúc tạm nhiều lần không? |
| MLE sau khi clear | Container có giữ capacity, bucket hoặc dữ liệu của nhiều test không? |
| Bộ nhớ lớn hơn số phần tử dự tính | Có tính vector hàng, nút, bucket, bản sao và đỉnh cấp phát cùng lúc chưa? |
| Bảng tần suất tăng theo số truy vấn vắng | Có dùng operator[] ở nơi chỉ cần find không? |

Khi có dấu hiệu hành vi không được bảo đảm, không dựa vào một lần đổi compiler hoặc reserve lớn hơn để xem như đã sửa. Cần chỉ ra thao tác làm cách truy cập mất hiệu lực và thay cách giữ dữ liệu qua đúng điểm đó.

## 24. Bài tập tự luyện

### Bài 1: size và capacity

Một vector rỗng được gọi reserve(100), sau đó push_back ba giá trị. Có bao nhiêu phần tử tồn tại? Có được ghi vào chỉ số 10 vì capacity ít nhất 100 không? Nếu muốn 100 phần tử int bằng 0, nên tạo theo cách nào?

### Bài 2: an toàn nhưng chậm

Một vòng lặp xóa mọi phần tử âm bằng `it = values.erase(it)` và không dùng iterator cũ. Vì sao vẫn có thể O(n²)? Viết cách lọc tuyến tính giữ thứ tự trong C++17.

### Bài 3: hai loại invalidation

Có deque chứa hai số, giữ cả tham chiếu tới phần tử đầu và iterator begin. Sau push_back một số mới, có thể tiếp tục dùng từng biến nào? Điều gì thay đổi nếu xóa chính phần tử đầu ấy?

### Bài 4: truy vấn tưởng chỉ đọc

Một unordered_map có 10 khóa. Chương trình hỏi 10000 khóa khác chưa từng có bằng `if (table[x] == 0)`.

Điều gì có thể xảy ra với size, cấp phát và iterator đã giữ? Viết cách trả 0 cho khóa vắng mà không chèn.

### Bài 5: chỉ số và danh tính

Vector bằng `[10, 20, 30]`, giữ chỉ số 1 để theo dõi giá trị 20. So sánh hai thao tác: push_back làm cấp lại và insert vào đầu. Vì sao chỉ số giải quyết được vấn đề địa chỉ ở thao tác đầu nhưng không tự giữ danh tính ở thao tác sau?

### Bài 6: chọn cận bộ nhớ

Sau khi đọc một triệu số vào vector, lọc còn 10 số. Chương trình chỉ gọi erase đoạn đuôi, không đổi container. Vì sao không thể kết luận vùng phần tử được giữ chỉ còn khoảng `10*sizeof(T)`? Shrink_to_fit có bảo đảm giải phóng ngay một lượng byte cụ thể cho hệ điều hành không?

### Gợi ý tự đối chiếu

**Bài 1.** Có ba phần tử. Chỉ số 10 ngoài size nên không hợp lệ dù nằm trong vùng dung lượng đã dự trù. Dùng `std::vector<int> values(100, 0)` hoặc resize theo ý nghĩa tạo phần tử.

**Bài 2.** Mỗi lần xóa có thể dịch đuôi, tổng theo bậc hai. Dùng remove_if để dồn một lượt rồi erase phần đuôi như phần 10.

**Bài 3.** Tham chiếu tới phần tử cũ vẫn dùng được sau thêm cuối; iterator cũ không còn được bảo đảm. Khi xóa chính phần tử được tham chiếu, tham chiếu đó cũng mất hiệu lực.

**Bài 4.** Mỗi khóa vắng có thể được chèn với giá trị 0, làm tăng size, cấp thêm nút và có thể rehash khiến iterator cũ mất hiệu lực. Dùng find rồi so với end để trả số đếm hoặc 0.

**Bài 5.** Cấp lại giữ thứ tự các phần tử cũ nên lấy lại `values[1]` vẫn truy cập 20. Chèn đầu làm 20 chuyển sang chỉ số 2; chỉ số 1 vẫn là một số hợp lệ nhưng nay chỉ giá trị khác.

**Bài 6.** Erase đổi size nhưng không tự giảm capacity. Shrink_to_fit là một yêu cầu không bắt buộc được đáp ứng và việc bộ cấp phát trả vùng nhớ khác với số đo bộ nhớ mà hệ điều hành quan sát ngay sau đó.

Container phù hợp cần đáp ứng cả chi phí thao tác, độ ổn định của cách truy cập và vòng đời vùng nhớ. Khi một lời giải chậm hoặc sai ở dữ liệu lớn, hãy kiểm tra những thao tác ẩn bên trong vòng lặp và những biến còn giữ địa chỉ, iterator qua một lần thay đổi cấu trúc; đó thường là nơi ràng buộc tài nguyên và tính đúng gặp nhau.