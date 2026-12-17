# Lựa chọn mảng, vector, chuỗi và container theo bài toán

Cấu trúc lưu trữ quyết định chương trình có thực hiện đúng các thao tác mà thuật toán cần hay không, và mỗi thao tác tốn bao nhiêu thời gian, bộ nhớ. Một ý tưởng tuyến tính có thể trở thành bậc hai nếu liên tục xóa đầu một vector; một bài cần đếm số lần xuất hiện có thể bị tính sai nếu dùng tập hợp làm mất phần tử trùng.

Trong lập trình thi đấu, hãy chọn cấu trúc từ **ý nghĩa dữ liệu, các thao tác phải hỗ trợ và giới hạn đầu vào**, rồi mới viết mã. Không có một container tốt nhất cho mọi bài.

Bài học dùng C++17 để minh họa mảng, `std::array`, `vector`, `string` và những container thường gặp. Mục tiêu là biết lựa chọn, đọc đúng chi phí thao tác và kiểm soát các chi tiết cài đặt ảnh hưởng đến tính đúng đắn.

## 1. Viết nhu cầu thao tác trước khi chọn tên container

Với mỗi nhóm dữ liệu, trả lời:

1. Một phần tử biểu diễn gì: giá trị, vị trí, bản ghi hay một trạng thái?
2. Có phải giữ thứ tự ban đầu không?
3. Có cần giữ các lần xuất hiện trùng nhau không?
4. Kích thước biết trước hay tăng giảm trong khi xử lý?
5. Cần truy cập theo chỉ số, tìm theo khóa hay lấy phần tử tốt nhất?
6. Thêm và xóa ở đâu: cuối, đầu, giữa hay theo khóa?
7. Có cần duyệt theo thứ tự sắp xếp không?
8. Số lần thực hiện mỗi thao tác và số phần tử đồng thời lớn nhất là bao nhiêu?

Ví dụ, “lưu các số” chưa đủ để chọn:

| Nhu cầu thực tế | Hướng lưu trữ thường phù hợp |
|---|---|
| Giữ dãy, truy cập vị trí và sắp xếp một lần | `vector` |
| Bảng số đếm có miền chỉ số nhỏ | Mảng hoặc `vector` số đếm |
| Lấy phần tử đến sớm nhất để xử lý | `queue` |
| Hoàn tác theo thứ tự ngược | `stack` hoặc `vector` làm ngăn xếp |
| Liên tục lấy phần tử nhỏ nhất | `priority_queue` cấu hình phù hợp |
| Kiểm tra giá trị có tồn tại, không cần giữ bản sao trùng | `set` hoặc `unordered_set` tùy yêu cầu |
| Gắn một tổng hoặc số đếm với mỗi khóa | `map` hoặc `unordered_map` |
| Lưu văn bản và xử lý từng ký tự | `string` |

Đây là các hướng khởi đầu. Vẫn phải xét chi phí, miền giá trị, quy tắc thứ tự và bộ nhớ của bài cụ thể.

## 2. Mảng cố định và std::array

### 2.1. Khi kích thước nhỏ, cố định và rõ ý nghĩa

Mảng cố định phù hợp với các cấu trúc như bốn hướng di chuyển, bảng cho một bảng chữ cái cố định hoặc một số trạng thái đã biết trước.

```cpp
#include <array>

std::array<int, 4> dr{-1, 1, 0, 0};
std::array<int, 4> dc{0, 0, -1, 1};
std::array<int, 26> frequency{};
```

`frequency{}` khởi tạo các phần tử số nguyên bằng 0. `std::array` có kích thước là một phần của kiểu và không tự tăng dung lượng. Nó hỗ trợ truy cập theo chỉ số, vòng lặp phạm vi và các thuật toán làm việc với iterator.

Mảng kiểu C cũng dùng được:

```cpp
int frequency[26] = {};
```

Điểm cần chốt không phải kiểu viết nào ngắn hơn, mà là kích thước có đúng với miền chỉ số và dữ liệu đã được khởi tạo hay chưa.

### 2.2. Không tự coi mảng độ dài biến đổi là C++17 chuẩn

Dạng:

```cpp
int n;
// ... đọc n ...
int values[n];
```

không phải mảng có kích thước hằng theo C++17 chuẩn. Một số công cụ biên dịch có thể chấp nhận dưới dạng mở rộng, nhưng điều đó không bảo đảm mã tương thích môi trường chấm.

Nếu kích thước chỉ biết khi chạy, `vector<int> values(n)` thường diễn đạt nhu cầu trực tiếp hơn.

### 2.3. Vị trí và thời gian tồn tại của mảng

Một mảng lớn là biến cục bộ tự động thường được đặt trên ngăn xếp trong môi trường thi thông dụng. Nó có thể chạm giới hạn ngăn xếp trước khi đạt giới hạn bộ nhớ tổng.

`std::array` chứa trực tiếp các phần tử bên trong đối tượng, không tự chuyển chúng thành vùng cấp phát động. Vì vậy đổi `int a[1000000]` thành một `std::array` cục bộ cùng số phần tử không tự giải quyết vấn đề đó.

Với mảng lớn có kích thước động, `vector` giúp quản lý vùng phần tử cấp phát động. Dù vậy, vẫn phải tính tổng byte; thay nơi cấp phát không miễn giới hạn bộ nhớ.

### 2.4. Khởi tạo và truy cập phải đúng miền

Biến mảng số cục bộ không được khởi tạo có thể chứa giá trị không xác định cho mục đích sử dụng. Không dựa vào việc “máy của mình thường cho 0”.

Với cấu trúc dài n, miền truy cập thông thường là từ 0 đến `n−1`. Nếu bài dùng chỉ số từ 1, cần dành ô phù hợp hoặc chuyển chỉ số nhất quán. Một cấu trúc hợp lý không bảo vệ được mã truy cập sai đầu mút.

## 3. vector cho dãy có kích thước biết khi chạy

### 3.1. Các thao tác cần hiểu

`vector<T>` lưu các phần tử theo một vùng liên tục, giữ thứ tự và giữ được các giá trị trùng nhau.

| Thao tác | Chi phí thường cần dùng trong phân tích |
|---|---|
| Truy cập `v[i]` | `O(1)` |
| Thêm cuối `push_back` | `O(1)` khấu hao; một lần riêng lẻ có thể tốn `O(n)` khi cấp phát lại |
| Xóa cuối `pop_back` | `O(1)` với phần tử đơn giản |
| Chèn hoặc xóa ở giữa | `O(n)` trong trường hợp xấu nhất do dịch phần tử |
| Tìm giá trị bằng một lần duyệt | `O(n)` |
| Tìm nhị phân trên vector đã sắp xếp | `O(log n)` lần so sánh |
| Sao chép vector | Tuyến tính theo số phần tử, cộng chi phí sao chép từng phần tử |

Các cận thao tác phần tử cần xét theo kiểu T. Sao chép một số nguyên khác với sao chép một chuỗi dài.

### 3.2. size và capacity khác nhau

`size()` là số phần tử đang tồn tại; `capacity()` là dung lượng phần tử có thể chứa trước khi cần cấp phát lại.

```cpp
std::vector<int> values;
values.reserve(1000);
```

Sau đoạn này, `size()` vẫn bằng 0. Không được viết `values[0] = 5` chỉ vì đã reserve. Muốn có phần tử, dùng:

```cpp
values.push_back(5);
```

hoặc tạo đủ kích thước trước:

```cpp
std::vector<int> values(1000, 0);
values[0] = 5;
```

`resize(k)` thay đổi số phần tử; `reserve(k)` chỉ yêu cầu dung lượng ít nhất k khi cần. Đây là hai thao tác có ý nghĩa khác nhau.

`clear()` làm size về 0 nhưng không làm giảm capacity. Khi tính bộ nhớ còn giữ, không chỉ nhìn số phần tử hiện tại.

### 3.3. Không dùng vector như hàng đợi bằng cách xóa đầu liên tục

Nếu lấy `v[0]` rồi `erase(v.begin())`, các phần tử phía sau phải dịch về trước. Lặp với n phần tử có thể tạo tổng công việc:

```text
(n−1) + (n−2) + ... + 1 = Θ(n²).
```

Nếu cần xử lý FIFO, dùng `queue` hoặc một thiết kế dùng chỉ số đầu trên vector nếu dữ liệu và vòng đời bộ nhớ phù hợp. Nếu chỉ tăng chỉ số đầu mà không xóa, phải nhớ vùng phần tử cũ vẫn còn được giữ.

### 3.4. Khi nào tìm nhị phân được?

Vector không tự duy trì thứ tự sắp xếp. Trước khi dùng tìm nhị phân, cần bảo đảm dữ liệu đã sắp theo quan hệ tương ứng và các thao tác sau không phá điều kiện đó.

Sắp xếp là một phép biến đổi của dữ liệu. Nó phù hợp nếu bài chỉ cần thống kê theo giá trị, nhưng có thể sai nếu yêu cầu đoạn liên tiếp hoặc vị trí trong thứ tự ban đầu. Nếu cần vừa sắp xếp vừa giữ chỉ số, có thể lưu bản ghi gồm giá trị và vị trí gốc, rồi phân tích lại điều thuật toán cần.

### 3.5. Giá trị boolean có cách lưu đặc biệt

`vector<bool>` là một dạng chuyên biệt có thể đóng gói nhiều giá trị trong các bit. Phần tử truy cập không có đầy đủ hành vi giống một tham chiếu `bool&` thông thường.

Nếu chỉ cần cờ đánh dấu và muốn thao tác phần tử đơn giản, `vector<unsigned char>` là một lựa chọn dễ dự toán theo từng byte. Nếu cần tiết kiệm tới mức bit hoặc dùng phép toán theo khối, phải hiểu cách biểu diễn và các thao tác của cấu trúc được chọn.

Không mặc định mọi `vector<T>` có cùng đặc điểm truy cập tham chiếu như nhau đối với T bằng bool.

## 4. string cho chuỗi và các giới hạn cần nhớ

### 4.1. Đọc theo từ hay theo dòng?

Với mã định danh không có khoảng trắng:

```cpp
std::string name;
std::cin >> name;
```

Với nội dung có khoảng trắng cần giữ trong một dòng, dùng `getline` theo đúng định dạng đề. Nếu trộn đọc bằng `>>` với đọc dòng, phải xử lý phần phân cách còn lại một cách có chủ đích.

Không tự bỏ khoảng trắng đầu dòng nếu chúng là dữ liệu có ý nghĩa. “Đọc chuỗi” chưa đủ để chọn cách đọc; cần biết hợp đồng đầu vào.

### 4.2. Truy cập theo vị trí và chi phí theo độ dài

Với chuỗi dài L:

- Truy cập một phần tử bằng chỉ số là thao tác trực tiếp.
- So sánh hai chuỗi có thể phải đọc nhiều ký tự, không luôn là `O(1)`.
- Tạo một chuỗi con bằng bản sao cần công việc theo độ dài phần được chép.
- Tìm một nội dung có thể phải duyệt dữ liệu; không xem mọi lời gọi `find` là chi phí hằng.

Nếu mỗi bước của thuật toán tạo một chuỗi con dài gần L, tổng chi phí có thể lớn hơn nhiều so với số bước nhìn thấy trên vòng lặp.

### 4.3. Nối chuỗi phải tránh chép lại phần đã có quá nhiều lần

Mẫu tạo chuỗi mới từ toàn bộ chuỗi cũ ở mỗi lần nối có thể lặp lại việc chép các tiền tố dài dần và dẫn tới tổng chi phí bậc hai.

Khi xây chuỗi từ nhiều phần, cân nhắc thêm vào chính chuỗi bằng các thao tác phù hợp và reserve trước nếu biết giới hạn tổng độ dài. Vẫn phải tính bộ nhớ tạm và khả năng dữ liệu nguồn đang tham chiếu vào chính vùng bị thay đổi.

Không cần tối ưu mọi phép nối ngắn. Hãy xem tổng độ dài và số lần thao tác trong ràng buộc của bài.

### 4.4. Byte không phải lúc nào cũng là ký tự người dùng nhìn thấy

`std::string` lưu các phần tử `char`. Với dữ liệu ASCII như chữ cái Latin không dấu hoặc chữ số của nhiều đề thi, cách xử lý từng phần tử thường khớp trực tiếp yêu cầu.

Với văn bản UTF-8, một ký tự có thể dùng nhiều byte. `size()` không tự là số ký tự hiển thị, và đảo từng byte có thể làm hỏng mã hóa. Nếu đề cho văn bản ngoài miền một byte, cần đọc rõ mô hình ký tự và chọn cách xử lý phù hợp.

Không tự thêm xử lý Unicode khi đề chỉ có chữ a–z, nhưng cũng không mở rộng giả thiết một byte sang mọi chuỗi.

## 5. deque, queue và stack theo thứ tự truy cập

### 5.1. deque khi cần hai đầu

`deque` hỗ trợ thêm và xóa ở cả đầu lẫn cuối với chi phí hằng cho các thao tác đầu cuối thông thường, và hỗ trợ truy cập chỉ số. Dữ liệu không được bảo đảm nằm trong một vùng liên tục như vector.

Nó phù hợp với một số cửa sổ trượt và hàng đợi hai đầu. Nếu chỉ thêm cuối và cần một vùng liên tục để sắp xếp hoặc duyệt, vector có thể đơn giản hơn. Chọn theo thao tác, không chỉ vì cả hai đều có chỉ số.

### 5.2. queue cho FIFO

`queue` cung cấp giao diện phần tử vào trước được xử lý trước: `push`, `front`, `pop`. Nó không cung cấp giao diện truy cập tùy ý như vector.

Trong BFS thông thường, đánh dấu một đỉnh ngay khi đưa vào hàng đợi để tránh đưa trùng trước khi xử lý:

```cpp
std::queue<int> pending;
visited[source] = 1;
pending.push(source);

while (!pending.empty()) {
    int u = pending.front();
    pending.pop();
    // Xét các đỉnh kề; chỉ đưa đỉnh chưa được phát hiện vào hàng đợi.
}
```

Các biến đồ thị và visited phải được chuẩn bị theo bài cụ thể. Đoạn này minh họa thứ tự dùng container, không phải chương trình BFS hoàn chỉnh.

`pop()` xóa phần tử, không trả về phần tử ấy. Muốn dùng giá trị, đọc `front()` trước và chỉ thực hiện khi không rỗng.

### 5.3. stack cho LIFO

`stack` phù hợp với phần tử vào sau ra trước, chẳng hạn xử lý ngoặc hoặc mô phỏng lời gọi cần quay lại theo thứ tự ngược.

Vector cũng có thể làm ngăn xếp bằng `push_back`, `back`, `pop_back`. Nếu cần duyệt hoặc truy cập thêm các vị trí, vector có giao diện rộng hơn. Nếu muốn giới hạn thao tác đúng kiểu ngăn xếp, `stack` thể hiện ý định rõ.

Đổi đệ quy sang một stack tường minh không làm biến mất trạng thái. Nếu cần lưu cả đỉnh và vị trí cạnh sẽ xét khi quay lại, mỗi mục phải là một khung đủ thông tin, không chỉ một số đỉnh.

## 6. priority_queue khi liên tục cần phần tử ưu tiên nhất

`priority_queue` mặc định lấy phần tử lớn nhất theo quan hệ so sánh. Với kiểu số và nhu cầu lấy nhỏ nhất, có thể dùng:

```cpp
#include <functional>
#include <queue>
#include <vector>

std::priority_queue<long long,
                    std::vector<long long>,
                    std::greater<long long>> pending;
```

Lấy `top()` là `O(1)`; thêm và xóa phần tử ưu tiên có chi phí `O(log n)` theo số phần tử đang giữ, ngoài các yếu tố cấp phát của container nền khi có.

Các điểm cần nhớ:

- Không được gọi `top()` hoặc `pop()` khi rỗng.
- `pop()` không trả về giá trị; lấy top trước nếu cần dùng.
- Nó không cung cấp sẵn thao tác xóa tùy ý một phần tử ở giữa hoặc sửa trực tiếp ưu tiên của một mục đã nằm trong hàng đợi.
- Thứ tự các phần tử cùng mức ưu tiên không tự là thứ tự được thêm vào.

Một cách cài thuật toán có thể thêm bản ghi mới rồi bỏ qua bản cũ khi lấy ra. Khi đó số mục có thể lớn hơn số đối tượng gốc; dự toán bộ nhớ phải theo số bản ghi thực sự được thêm, không chỉ số đỉnh hoặc công việc.

Nếu chỉ cần sắp xếp toàn bộ dữ liệu một lần rồi duyệt, chưa chắc phải dùng hàng đợi ưu tiên. Vector và sắp xếp có thể trực tiếp hơn.

## 7. set và multiset: giữ thứ tự nhưng xử lý trùng khác nhau

### 7.1. set giữ các khóa phân biệt

`set<T>` duy trì khóa có thứ tự và chỉ giữ một lần xuất hiện theo quan hệ so sánh. Tìm, chèn và xóa theo khóa có chi phí logarit theo số khóa.

Nếu đầu vào `[2,2,5]` và bài cần số phần tử, một set chỉ chứa hai khóa 2 và 5 sẽ làm mất số lần xuất hiện. Nếu bài cần số giá trị phân biệt, đó lại là đúng thông tin cần giữ.

Khi chỉ cần tập phân biệt sau khi đã đọc xong, vector rồi sắp xếp và loại trùng cũng là một phương án. Không cần dùng cây cân bằng nếu không có yêu cầu cập nhật và tra cứu xen kẽ.

### 7.2. multiset giữ nhiều bản sao

`multiset<T>` cho phép các khóa bằng nhau. Nó phù hợp khi vừa cần thứ tự vừa cần duy trì nhiều lần xuất hiện trong quá trình thêm xóa.

Phân biệt:

```cpp
values.erase(x);  // Xóa mọi phần tử có khóa x.
```

và:

```cpp
auto it = values.find(x);
if (it != values.end()) {
    values.erase(it);  // Xóa đúng phần tử mà iterator trỏ tới.
}
```

Nếu bài chỉ xóa một bản sao của x, chọn sai overload có thể làm mất nhiều phần tử và trả đáp án sai. Chi phí xóa tất cả bản sao cũng phải tính theo số phần tử bị xóa, không chỉ chi phí tìm khóa.

### 7.3. Tìm theo giá trị khác với lấy phần tử theo thứ hạng

`set` hỗ trợ `lower_bound` theo khóa, nhưng không có sẵn truy cập phần tử thứ k trong thời gian hằng như vector. Dịch iterator từ đầu qua k phần tử có thể tốn tuyến tính theo k.

Nếu bài cần nhiều truy vấn thứ hạng hoặc phần tử thứ k, phải phân tích cấu trúc bổ sung phù hợp với bài. Không gán chi phí `O(log n)` cho mọi thao tác chỉ vì đã dùng set.

## 8. map và unordered_map: một giá trị cho mỗi khóa

### 8.1. Dùng ánh xạ khi khóa đi kèm dữ liệu

Nếu mỗi tên có một tổng điểm, mỗi tọa độ có số lần xuất hiện hoặc mỗi trạng thái có kết quả đã tính, cần liên kết khóa với giá trị.

`map<Key,Value>` duy trì khóa có thứ tự. Tra cứu, chèn và xóa theo khóa có chi phí `O(log d)` lần so sánh khi có d khóa, còn phải tính chi phí của mỗi phép so sánh khóa.

`unordered_map` tổ chức theo băm, không cung cấp thứ tự khóa. Chi phí tra cứu và cập nhật thường được phân tích kỳ vọng hoặc trung bình là hằng theo số phần tử dưới các giả thiết phù hợp, nhưng trường hợp xấu nhất có thể tuyến tính. Băm và so sánh một khóa chuỗi cũng phụ thuộc nội dung khóa.

Nếu cần bảo đảm thứ tự để xuất kết quả, map có thể đáp ứng trực tiếp. Nếu dùng bảng băm, có thể phải gom khóa và sắp xếp ở cuối; cần tính cả bước ấy.

### 8.2. operator[] có thể chèn khóa mới

```cpp
std::map<std::string, long long> total;
total[name] += score;
```

Nếu name chưa có, toán tử `[]` tạo một giá trị số khởi tạo bằng 0 rồi cộng score. Đây là hành vi phù hợp khi cộng dồn.

Nhưng dùng `total[name]` chỉ để kiểm tra một khóa có tồn tại hay không lại có thể làm dữ liệu thay đổi. Khi không muốn chèn:

```cpp
auto it = total.find(name);
if (it != total.end()) {
    // Dùng it->second.
}
```

Phân biệt “khóa không tồn tại” với “khóa tồn tại có tổng bằng 0”. Một số bài cần giữ cả những đối tượng có giá trị cuối cùng bằng 0.

### 8.3. Khi nào mảng tốt hơn ánh xạ?

Nếu khóa là số nguyên trong một miền nhỏ như 0 đến `10⁶`, một vector số đếm có thể cho truy cập trực tiếp và ít chi phí quản lý mỗi phần tử hơn.

Nếu chỉ có `2 × 10⁵` khóa nhưng giá trị khóa tới `10¹²`, cấp phát bảng cho toàn miền là không phù hợp. Có thể cân nhắc map, bảng băm hoặc nén tọa độ nếu phép nén giữ đúng quan hệ bài cần.

Nén theo thứ hạng giữ thứ tự và quan hệ bằng nhau, không tự giữ phép cộng hay khoảng cách. Chỉ số sau nén dùng để quản lý dữ liệu, không tùy ý thay thế giá trị số trong công thức của đề.

## 9. Vòng đời dữ liệu, tham chiếu và iterator

### 9.1. Thêm vào vector có thể làm địa chỉ cũ mất hiệu lực

Khi vector cấp phát lại vùng phần tử, các con trỏ, tham chiếu và iterator tới vùng cũ bị mất hiệu lực. Ví dụ, giữ một tham chiếu tới `v[0]`, sau đó push thêm khiến vector tăng vùng lưu, rồi dùng lại tham chiếu ấy là không an toàn.

Nếu dùng chỉ số để truy cập lại sau khi thêm, cần biết chỉ số đó vẫn chỉ đúng phần tử và thao tác không đổi vị trí của nó. Nếu thêm hoặc xóa ở giữa, ý nghĩa chỉ số cũng có thể thay đổi.

`reserve` có thể giúp tránh cấp phát lại trong phạm vi dung lượng đã chuẩn bị, nhưng không bảo vệ khỏi mọi thao tác làm mất hiệu lực. Cần hiểu điều kiện của thao tác thật sự dùng.

### 9.2. Xóa phần tử trong lúc duyệt

Với vector, xóa phần tử làm các phần tử sau dịch vị trí và làm mất hiệu lực các iterator liên quan từ vị trí xóa trở đi. Không vừa tăng iterator cũ vừa xóa qua nó mà không xử lý iterator trả về theo giao diện.

Nếu cần bỏ mọi phần tử bằng x sau khi đã có toàn bộ dữ liệu, một cách C++17 là:

```cpp
v.erase(std::remove(v.begin(), v.end(), x), v.end());
```

Cách này gom phần tử còn lại rồi xóa phần cuối, tránh gọi erase ở giữa cho từng bản sao. Nó vẫn là một lượt xử lý theo độ dài vector, và cần thư viện `<algorithm>`.

Nếu thực hiện toàn bộ thao tác này cho mỗi trong q truy vấn, chi phí vẫn có thể là `O(nq)`. Một mẫu mã hiệu quả cho một lần không tự giải quyết số lần gọi quá lớn.

### 9.3. Đừng dùng chung một quy tắc cho mọi container

Quy tắc mất hiệu lực của vector, deque, cây và bảng băm không giống nhau. Việc một thao tác an toàn trên set không chứng minh cùng mẫu duyệt an toàn trên vector.

Khi thuật toán giữ iterator hoặc con trỏ qua các lần thêm xóa, đó là một quyết định cần kiểm tra riêng. Nếu không cần giữ, mã dùng giá trị hoặc tra cứu lại có thể dễ suy luận hơn, nhưng phải tính lại chi phí.

### 9.4. Tránh bản sao ngoài ý muốn

```cpp
void inspect(const std::vector<long long>& values);
```

phù hợp khi hàm chỉ đọc dãy. Nhận vector theo giá trị có thể tạo bản sao khi truyền một vector hiện có, tăng thời gian và bộ nhớ.

Ngược lại, nếu hàm cần sửa một bản sao độc lập mà không thay đổi đầu vào, bản sao là có mục đích. Chọn giao diện dựa trên quyền sửa và vòng đời dữ liệu, không đổi mọi tham số sang tham chiếu theo thói quen.

## 10. Ví dụ hoàn chỉnh: cộng điểm theo mã và xuất có thứ tự

### 10.1. Đề bài

Có n bản ghi. Mỗi bản ghi gồm một mã chữ thường Latin không có khoảng trắng và một số điểm. Một mã có thể xuất hiện nhiều lần; điểm có thể âm.

Hãy cộng tổng điểm theo từng mã. In số mã khác nhau, rồi in mỗi mã cùng tổng điểm theo thứ tự từ điển tăng dần. Mã từng xuất hiện vẫn phải được in ngay cả khi tổng điểm cuối cùng bằng 0.

Giới hạn:

```text
1 ≤ n ≤ 200 000
Độ dài mỗi mã từ 1 đến 20
Tổng độ dài các mã trong đầu vào không vượt 2 000 000
−10⁹ ≤ điểm mỗi bản ghi ≤ 10⁹
```

Đầu vào gồm n rồi n dòng `mã điểm`. Đầu ra có số mã ở dòng đầu, sau đó là các dòng `mã tổng`.

Ví dụ:

```text
Input
5
apple 5
banana 3
apple -2
banana -3
cherry 4

Output
3
apple 3
banana 0
cherry 4
```

### 10.2. Lựa chọn cấu trúc

Những yêu cầu trực tiếp là:

- Khóa là chuỗi, không có miền chỉ số nguyên nhỏ để dùng mảng trực tiếp.
- Mỗi khóa có một tổng cần cập nhật.
- Cần duyệt khóa có thứ tự ở cuối.
- Không cần giữ từng bản ghi sau khi đã cộng.

`map<string,long long>` đáp ứng cả cập nhật theo khóa và thứ tự xuất. Một set không chứa tổng điểm; vector bản ghi cần thêm bước sắp xếp và gộp; bảng băm cần thêm bước sắp khóa nếu muốn đầu ra có thứ tự.

Không phải các phương án còn lại đều sai. Map là một lựa chọn nhất quán với thao tác và giúp mã trực tiếp cho phiên bản này.

Tổng điểm của một mã có độ lớn không vượt `n × 10⁹ = 2 × 10¹⁴`, nên dùng `long long` trên môi trường thi thông dụng.

### 10.3. Cài đặt C++17

```cpp
#include <iostream>
#include <map>
#include <string>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    map<string, long long> total;
    for (int i = 0; i < n; ++i) {
        string code;
        long long score;
        cin >> code >> score;
        total[code] += score;
    }

    cout << total.size() << '\n';
    for (const auto& entry : total) {
        cout << entry.first << ' ' << entry.second << '\n';
    }

    return 0;
}
```

Khóa có tổng bằng 0 vẫn nằm trong map, đúng với yêu cầu. Không xóa khóa chỉ vì tổng về 0.

### 10.4. Phân tích thời gian và bộ nhớ

Gọi d là số mã khác nhau và L là độ dài mã lớn nhất. Mỗi lần cập nhật có `O(log(d+1))` lần so sánh khóa; mỗi so sánh có thể cần `O(L)` công việc. Một cận thời gian cho phần cập nhật là:

```text
O(nL log(d+1)).
```

Ở đây L ≤ 20, nhưng cần biết yếu tố độ dài đang được chặn bởi điều gì. Đọc và xuất dữ liệu còn phụ thuộc tổng số ký tự tương ứng.

Map giữ d khóa, d tổng và phần quản lý các nút. Bộ nhớ theo dữ liệu có cận `O(dL)` cùng chi phí quản lý `O(d)`. Không lưu toàn bộ n bản ghi.

Nếu d gần n, chi phí mỗi nút và mỗi chuỗi đáng quan tâm hơn khi d rất nhỏ. Đối chiếu giới hạn bộ nhớ bằng kích thước thực tế thay vì chỉ viết O(d) rồi bỏ qua hệ số.

## 11. Kiểm thử để xác nhận đã chọn đúng thông tin cần giữ

Với ví dụ cộng điểm, nên có các ca độc lập:

- Một mã xuất hiện một lần.
- Cùng một mã xuất hiện nhiều lần, có cả điểm âm.
- Một mã có tổng đúng bằng 0 và vẫn phải xuất hiện.
- Mọi mã đều khác nhau.
- Đầu vào có thứ tự mã ngược với đầu ra yêu cầu.
- Hai mã có tiền tố chung, chẳng hạn `a` và `aa`.
- Nhiều điểm lớn cùng một dấu để kiểm tra kiểu tổng.

Với các container khác, hỏi các câu tương ứng:

| Nhu cầu | Ca kiểm tra đáng chú ý |
|---|---|
| Giữ số lần xuất hiện | Nhiều phần tử trùng nhau |
| Chỉ xóa một bản sao | Có nhiều bản sao của khóa cần xóa |
| Duy trì ưu tiên | Thứ tự thêm khác thứ tự cần lấy |
| Truy cập chỉ số | Phần tử đầu, cuối và cấu trúc chỉ có một phần tử |
| Kích thước thay đổi | Thêm đủ để có khả năng cấp phát lại |
| Hàm cho phép rỗng | Rỗng trước khi gọi front, back, top hoặc pop |
| Giữ thứ tự ban đầu | Các hoán vị khác nhau của cùng tập giá trị |

Ca kiểm thử phải phù hợp miền mà hàm hoặc đề cam kết xử lý. Không tự đưa dữ liệu ngoài hợp đồng rồi dùng nó để bác bỏ lựa chọn.

Nếu chương trình vượt thời gian, kiểm tra số lần thao tác đắt thực hiện: xóa giữa vector, duyệt set tới phần tử thứ k, sao chép chuỗi hay khởi tạo bảng theo miền lớn. Nếu vượt bộ nhớ, kiểm tra số bản sao, dung lượng còn giữ và số mục phụ thật sự được thêm vào cấu trúc.

## 12. Bài tập tự đối chiếu

1. Biết cần lưu n số khi n chỉ được đọc lúc chạy; sau đó truy cập nhiều lần theo chỉ số và sắp xếp một lần. Vì sao vector thường phù hợp?
2. Sau `v.reserve(100)`, nếu v ban đầu rỗng thì `v[0] = 7` có hợp lệ không?
3. Dãy `[4,4,4]` cần được đếm số lần xuất hiện. Nếu chỉ đưa vào set rồi lấy size, thông tin nào đã mất?
4. Một multiset có ba phần tử bằng 5. Khác biệt giữa `erase(5)` và tìm một iterator rồi `erase(iterator)` là gì?
5. Vì sao không nên xóa đầu vector sau mỗi lượt lấy phần tử trong một BFS lớn?
6. Một bài chỉ yêu cầu các khóa phân biệt sau khi đọc xong, không có truy vấn xen kẽ. Có bắt buộc dùng set không?
7. Trong ví dụ cộng điểm, vì sao không được xóa banana khi tổng bằng 0?
8. Một map có khóa chuỗi rất dài. Có thể chỉ đếm `O(log d)` rồi mặc định chi phí từng so sánh là hằng không?

### Gợi ý đối chiếu

1. Vector có kích thước động, truy cập chỉ số hằng và lưu liên tục để duyệt, sắp xếp. Vẫn cần kiểm tra bộ nhớ theo n và kiểu phần tử.
2. Không. Reserve chưa tạo phần tử, size vẫn là 0. Cần push hoặc resize phù hợp.
3. Số lần xuất hiện; set chỉ giữ một khóa 4 nên size bằng 1 thay vì số phần tử bằng 3.
4. Dạng theo khóa xóa cả ba; dạng theo iterator hợp lệ xóa đúng một phần tử được trỏ tới.
5. Mỗi lần xóa đầu phải dịch nhiều phần tử, tổng có thể bậc hai. Queue hoặc cách quản lý đầu phù hợp tránh việc dịch đó.
6. Không. Có thể dùng vector, sắp xếp rồi loại trùng nếu đáp ứng các yêu cầu và tài nguyên.
7. Hợp đồng yêu cầu in mọi mã từng xuất hiện, kể cả khi tổng cuối bằng 0.
8. Không. Cần tính cả số ký tự có thể được đọc để so sánh khóa; chiều dài là một tham số hoặc một giới hạn cần nêu.

Một lựa chọn container tốt phải giữ đúng thông tin bài cần và hỗ trợ các thao tác với chi phí phù hợp. Khi đã viết rõ điều đó, hãy kiểm tra tiếp khởi tạo, kích thước, vòng đời và quy tắc thêm xóa; đây là những chi tiết nối thuật toán đúng với chương trình đúng.