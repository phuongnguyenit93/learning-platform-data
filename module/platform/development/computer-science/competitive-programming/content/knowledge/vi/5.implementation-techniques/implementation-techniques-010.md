# Đánh giá khác biệt hiệu năng và thư viện giữa các ngôn ngữ thi đấu

Một thuật toán có thể được cài bằng nhiều ngôn ngữ, nhưng thời gian, bộ nhớ và lượng mã cần viết không nhất thiết giống nhau. Chi phí vòng lặp, cách biểu diễn số, thư viện cấu trúc dữ liệu và môi trường chạy đều ảnh hưởng đến lời giải thực tế. Vì vậy, chuyển một lời giải sang ngôn ngữ khác cần chuyển cả cách tổ chức dữ liệu và thao tác, không chỉ đổi cú pháp.

Mục tiêu trong lập trình thi đấu là chọn và cài một phương án đúng, đủ tài nguyên trong môi trường mà hệ thống chấm cung cấp. Không có một bảng xếp hạng ngôn ngữ duy nhất quyết định mọi bài. Bạn cần đánh giá **thuật toán, cách cài đặt, loại dữ liệu và giới hạn cụ thể** cùng nhau.

Các ví dụ trong bài dùng C++, Python và Java để minh họa những khác biệt thường gặp. Danh sách phiên bản, trình biên dịch, thư viện và hệ số thời gian của một kỳ thi phải được xác nhận từ chính kỳ thi đó; bài học không giả định một cấu hình hiện hành cho mọi nền tảng.

## 1. Bắt đầu bằng môi trường chấm, không bắt đầu bằng định kiến

Trước khi chọn ngôn ngữ hoặc chuyển lời giải, cần biết:

| Thông tin | Ảnh hưởng đến quyết định |
| --- | --- |
| Ngôn ngữ và phiên bản được chấp nhận | Tính năng và thư viện nào có thể dùng |
| Trình biên dịch hoặc môi trường chạy | Chi phí khởi động, tối ưu và tính tương thích |
| Giới hạn thời gian áp dụng cho ngôn ngữ | Một số hệ thống có giới hạn hoặc hệ số riêng |
| Giới hạn bộ nhớ và cách đo | Có thể tính cả môi trường chạy và các vùng nhớ phụ |
| Cách chấm | Chạy chương trình đầy đủ hay gọi hàm do thí sinh cài |
| Quy định về tệp và thư viện ngoài | Mã phụ thuộc gói cài thêm có được chạy không |

Hai triển khai của cùng một ngôn ngữ cũng có thể cho kết quả hiệu năng khác. Vì vậy, một số đo chỉ gắn nhãn “Python” hoặc “Java” mà không cho biết môi trường, phiên bản, dữ liệu và phạm vi đo thường chưa đủ để dự đoán kết quả thi.

Nếu hệ thống cho thời gian khác nhau theo ngôn ngữ, hãy đối chiếu thời gian của mỗi bản với giới hạn áp dụng cho chính bản đó. Không tự nhân một hệ số nhớ từ một nền tảng khác.

Ví dụ giả định: bản A chạy `0.6` giây với giới hạn `1` giây, bản B chạy `1.8` giây với giới hạn `3` giây. Cả hai đều dùng `60%` giới hạn trong số đo này. Điều đó không chứng minh hai bản sẽ có cùng mức dự phòng trên mọi dữ liệu, nhưng cho thấy chỉ so số giây tuyệt đối chưa đủ để đánh giá khả năng được chấp nhận.

## 2. Thuật toán và chi phí thao tác là hai tầng khác nhau

### 2.1. Đổi ngôn ngữ không đổi số trạng thái cần duyệt

Nếu một lời giải xét mọi cặp trong dãy `n = 200000`, số cặp là:

```text
n(n − 1)/2 = 19999900000
```

Chuyển ngôn ngữ có thể thay chi phí mỗi lượt, nhưng không loại bỏ gần hai mươi tỉ lượt đó. Bài vẫn cần một nhận xét hoặc thuật toán tốt hơn nếu lượng công việc vượt xa khả năng thực thi.

Tương tự, `2^40` tập con không trở thành một miền nhỏ chỉ vì mã được biên dịch. Cần xem xét chia đôi, quy hoạch động theo một tham số khác hoặc cấu trúc bổ sung của đề.

### 2.2. Cùng độ phức tạp có thể có chi phí rất khác

Hai cách đều `O(n log n)` có thể khác nhau ở:

- Số lần cấp phát đối tượng.
- Lượng dữ liệu phải sao chép.
- Chi phí so sánh hoặc tính khóa.
- Dữ liệu nằm liên tiếp hay phải theo nhiều tham chiếu.
- Phần việc chạy trong vòng lặp do bạn viết hay trong hàm thư viện đã được tối ưu.

Với dữ liệu nhỏ hoặc vừa, khác biệt này có thể quyết định thời gian. Với dữ liệu lớn đến mức hai phương án khác bậc tăng trưởng rõ rệt, nên ưu tiên xử lý bậc tăng trước khi tối ưu chi tiết.

### 2.3. Số phép toán không phải số giây cố định

Không có một quy tắc chính xác rằng một ngôn ngữ luôn thực hiện được bao nhiêu triệu thao tác mỗi giây. Một phép cộng số nguyên, một thao tác bảng băm và một phép so sánh chuỗi dài không cùng chi phí.

Hãy dùng phân tích để xác định quy mô, rồi dùng số đo cục bộ có kiểm soát khi cần trả lời một câu hỏi cụ thể. Một số đo tốt không thay thế chứng minh đúng; một nhãn Big-O tốt cũng không thay thế việc kiểm tra tài nguyên thực.

## 3. Những đặc điểm thực thi cần biết

| Khía cạnh | C++ | Python | Java |
| --- | --- | --- | --- |
| Số nguyên thường dùng | Các kiểu độ rộng cố định và các lựa chọn thư viện khác khi có | `int` có độ lớn tăng theo giá trị trong giới hạn tài nguyên | `int`, `long` độ rộng cố định; có `BigInteger` cho số lớn |
| Lưu nhiều số nguyên | Có thể lưu trực tiếp trong mảng hoặc `vector` | `list` chứa tham chiếu đến đối tượng; có kiểu lưu khác cho nhu cầu riêng | Mảng nguyên thủy khác với tập hợp chứa đối tượng số |
| Thao tác lặp do người viết | Chi phí phụ thuộc mã máy và tối ưu biên dịch | Vòng lặp mức ngôn ngữ và thao tác đối tượng có chi phí riêng | Môi trường chạy có thể tối ưu động; kết quả phụ thuộc giai đoạn chạy và mã |
| Quản lý bộ nhớ | Vòng đời và cấp phát cần được tổ chức đúng | Thu hồi đối tượng và cách lưu có chi phí của môi trường | Cấp phát đối tượng và thu gom rác có thể ảnh hưởng hiệu năng |
| Rủi ro dễ gặp | Tràn số có dấu, truy cập sai, vòng đời và trình lặp | Bộ nhớ đối tượng, sao chép, đệ quy, chia sẻ tham chiếu | Đóng hộp số, nhiều đối tượng, đọc dữ liệu và độ sâu ngăn xếp |

Bảng mô tả những yếu tố cần đánh giá, không gán một hệ số nhanh chậm cố định. Trong một triển khai Python phổ biến, nhiều hàm thư viện thực hiện công việc bằng mã mức thấp hiệu quả, nên một thao tác thư viện có thể khác nhiều so với vòng lặp tương đương viết trực tiếp. Tuy nhiên, vẫn phải hiểu chi phí thuật toán của hàm được gọi.

Với Java, tối ưu động và thu gom rác làm cho thời gian của lần chạy đầu, một đoạn chạy lặp nhiều lần và toàn bộ tiến trình có thể khác nhau. Trong bài thi chỉ chạy chương trình trong một khoảng ngắn, chi phí khởi động và các giai đoạn này vẫn thuộc thời gian cần xét theo cách hệ thống đo.

## 4. Bộ nhớ: cùng số phần tử chưa chắc cùng số byte

Giả sử cần lưu `N` số nguyên 64 bit trong một vùng dữ liệu thuần. Phần dữ liệu số chiếm `8N` byte. Nhưng cấu trúc của ngôn ngữ có thể còn chứa:

- Tham chiếu hoặc con trỏ tới từng đối tượng.
- Phần đầu của mỗi đối tượng.
- Dung lượng đã cấp phát nhưng chưa dùng.
- Các nút, liên kết, mảng bucket hoặc vùng nhớ quản lý.
- Bản sao được tạo trong quá trình xử lý.

### 4.1. C++

`vector` của kiểu số nguyên cố định lưu các phần tử liên tiếp. Cần tính dung lượng chứa, không chỉ số phần tử đang dùng, cùng các cấu trúc khác. Một `vector<long long>` không có cùng cách biểu diễn như một cây có một nút cho mỗi giá trị.

Nếu dùng bảng băm, tập hợp hoặc bản đồ, tổng byte trên mỗi khóa có thể lớn hơn bản thân giá trị khóa nhiều lần tùy triển khai. Không thể lấy `số khóa × sizeof(khóa)` làm toàn bộ bộ nhớ của cấu trúc.

### 4.2. Python

Một `list` số nguyên không nên được xem là một mảng thuần `8N` byte. Danh sách lưu tham chiếu và các số là đối tượng với cách biểu diễn riêng. Bộ nhớ còn phụ thuộc việc các phần tử chia sẻ đối tượng hay được tạo độc lập.

Khi dùng công cụ đo kích thước đối tượng, cần biết phép đo chỉ tính đối tượng ngoài hay tính cả các đối tượng được tham chiếu. Một con số đo riêng danh sách có thể chưa bao gồm mọi số nguyên và chuỗi bên trong.

Các kiểu lưu dữ liệu gọn hơn có thể phù hợp với một số bài, nhưng phải kiểm tra miền kiểu, thao tác được hỗ trợ và thư viện mà hệ thống cho phép. Không nên đổi cấu trúc chỉ dựa vào kích thước mà quên các thao tác thuật toán cần.

### 4.3. Java

`long[]` lưu các phần tử nguyên thủy với phần dữ liệu số theo kích thước kiểu, còn `ArrayList<Long>` có vùng tham chiếu và các đối tượng `Long` theo cách sử dụng thực tế. Chi phí đối tượng và cấp phát có thể đáng chú ý khi có hàng triệu phần tử.

Tương tự, một danh sách cạnh bằng nhiều đối tượng nhỏ khác với cách lưu cạnh trong các mảng nguyên thủy. Cách dùng mảng có thể giảm chi phí nhưng cũng tăng công việc quản lý chỉ số; cần cân bằng với độ rõ và khả năng kiểm tra.

### 4.4. Xử lý nhiều test

Nếu đọc, xử lý và bỏ từng test, dữ liệu chính có thể chỉ theo kích thước test lớn nhất. Nếu đọc toàn bộ tệp, tách thành mọi token và giữ các cấu trúc chuyển đổi, bộ nhớ có thể theo tổng kích thước dữ liệu và các bản biểu diễn cùng tồn tại.

Một cách đọc nhanh hơn về thời gian có thể dùng nhiều bộ nhớ hơn. Đó là đánh đổi cần tính rõ, đặc biệt ở ngôn ngữ có chi phí đối tượng cao hơn vùng dữ liệu nguyên thủy.

## 5. Chọn thư viện theo thao tác, không theo tên gần giống

| Nhu cầu | C++ | Python | Java |
| --- | --- | --- | --- |
| Dãy truy cập theo chỉ số | `vector`, mảng | `list` và các kiểu dãy phù hợp | Mảng nguyên thủy, `ArrayList` theo nhu cầu |
| Hàng đợi hai đầu | `deque` | `collections.deque` | `ArrayDeque` |
| Lấy phần tử ưu tiên | `priority_queue` | `heapq` trên một danh sách | `PriorityQueue` |
| Tập hoặc bảng ánh xạ bằng khóa | Các cấu trúc băm hoặc có thứ tự | `set`, `dict` cho các thao tác tương ứng | `HashSet`, `HashMap`, `TreeSet`, `TreeMap` theo nhu cầu |
| Sắp xếp | Các thuật toán trong thư viện chuẩn | `list.sort`, `sorted` | Các công cụ sắp xếp cho mảng hoặc tập hợp phù hợp |
| Tìm biên trên dãy có thứ tự | `lower_bound`, `upper_bound` | `bisect` | Có thể tự viết tìm biên hoặc dùng giao diện phù hợp mục tiêu |

Các tên trong cùng một hàng không có nghĩa giao diện, cận thời gian và thứ tự mặc định giống hệt nhau. Trước khi dùng, cần xác nhận cách xử lý rỗng, phần tử trùng, khóa hòa và kiểu dữ liệu được lưu.

### Một ví dụ quan trọng: lấy đầu dãy

Lấy và xóa phần tử đầu của một mảng động có thể phải dịch các phần tử còn lại. Nếu lặp lại thao tác đó cho mọi phần tử, tổng chi phí có thể thành `O(n²)`.

Một hàng đợi phù hợp cho BFS cần thao tác đưa vào cuối và lấy ở đầu có cận thích hợp. Viết đúng thuật toán BFS nhưng dùng cách xóa đầu mảng động lặp lại có thể làm chi phí khác dự kiến.

Với Python, `deque.popleft()` phù hợp với nhu cầu hàng đợi hai đầu hơn việc lặp `list.pop(0)`. Với C++ và Java, cũng cần chọn giao diện hàng đợi phù hợp thay vì mô phỏng bằng cách dịch mảng sau mỗi bước.

## 6. Heap: chiều ưu tiên và cách phá hòa khác nhau

### 6.1. Chiều mặc định

- `std::priority_queue<int>` mặc định đưa số lớn nhất lên đỉnh.
- `heapq` trong Python dùng heap nhỏ nhất theo các thao tác cơ bản.
- `PriorityQueue` của Java với thứ tự tự nhiên đưa phần tử nhỏ nhất theo thứ tự đó lên đầu.

Nếu muốn lấy khoảng cách nhỏ nhất trong một thuật toán đường đi, bạn không thể chép nguyên cách cấu hình heap từ ngôn ngữ này sang ngôn ngữ khác mà không kiểm tra đỉnh thực sự là gì.

Ví dụ C++ dùng heap số nhỏ nhất:

```cpp
std::priority_queue<int, std::vector<int>, std::greater<int>> pending;
```

Cần các header phù hợp như `queue`, `vector`, `functional` trong chương trình đầy đủ.

### 6.2. Khóa hòa trong Python

Nếu đẩy các tuple `(priority, object)` vào heap, Python có thể phải so thành phần thứ hai khi hai mức ưu tiên bằng nhau. Nếu các đối tượng đó không hỗ trợ thứ tự cần thiết, thao tác có thể phát sinh lỗi.

Một cách giữ khóa hòa có thứ tự rõ là thêm một số thứ tự nguyên:

```python
heapq.heappush(pending, (priority, sequence_number, item))
```

`sequence_number` cần phân biệt các mục trong phạm vi bạn dùng, để không phải so tiếp những đối tượng không có thứ tự. Đây là chi tiết giao diện của biểu diễn, không làm thay đổi bản chất heap.

### 6.3. Không sửa ưu tiên bên ngoài rồi mong heap tự cập nhật

Cả ba ngôn ngữ đều cần một thiết kế đúng nếu mức ưu tiên thay đổi. Một comparator đọc dữ liệu bên ngoài bị sửa có thể làm cấu trúc không còn phản ánh thứ tự đã thiết lập.

Một cách thường dùng là thêm mục mới chứa giá trị ưu tiên tại thời điểm chèn và bỏ qua mục cũ theo logic của thuật toán. Cách này có thể làm số mục trong heap tăng, nên phải tính thời gian và bộ nhớ theo số lần chèn thực, không chỉ số đỉnh hoặc số đối tượng gốc.

## 7. Sắp xếp: cùng yêu cầu nhưng khác cách biểu đạt

Giả sử cần xếp đối tượng theo điểm giảm dần, hòa thì mã tăng dần.

### C++

```cpp
std::sort(items.begin(), items.end(),
          [](const Item& a, const Item& b) {
              if (a.score != b.score) {
                  return a.score > b.score;
              }
              return a.id < b.id;
          });
```

Comparator trả `bool`, dùng quan hệ nghiêm ngặt. Không trả hiệu `a.score - b.score` như một kết quả âm hoặc dương: giá trị khác `0` đều chuyển thành `true`, và phép trừ còn có thể tràn.

### Python

```python
items.sort(key=lambda item: (-item.score, item.id))
```

Khóa biểu diễn thứ tự từ điển. Số nguyên Python không có cùng giới hạn độ rộng cố định cho phép đổi dấu, dù vẫn có chi phí theo kích thước giá trị.

### Java

Với đối tượng và trường `score` kiểu `long`, `id` kiểu `int`, có thể dùng một comparator theo các phép so đúng kiểu:

```java
items.sort((a, b) -> {
    int byScore = Long.compare(b.score, a.score);
    if (byScore != 0) {
        return byScore;
    }
    return Integer.compare(a.id, b.id);
});
```

Giao diện comparator ở đây trả số âm, `0` hoặc số dương. Không dùng phép trừ rồi ép kiểu để so hai giá trị lớn; việc tràn hoặc mất phần cao có thể phá thứ tự.

### Chi phí khóa và tính ổn định

Nếu mỗi phép so phải tính lại một đại lượng dài `L`, thời gian thực có thể có thêm yếu tố `L`. Có thể tính khóa cố định trước rồi sắp theo khóa đó, đổi thêm bộ nhớ để tránh công việc lặp.

Không tự giả định mọi thao tác sắp xếp đều ổn định. Python có sắp xếp ổn định; với C++ phải chọn công cụ hoặc khóa phụ phù hợp; với Java phải xem đúng giao diện và kiểu dữ liệu đang sắp. Cách đơn giản để có một quy tắc phá hòa minh bạch thường là đưa quy tắc ấy vào khóa hoặc comparator, thay vì dựa vào thứ tự quan sát được ở một lần chạy.

## 8. Tìm kiếm và chèn: thao tác nhanh đầu tiên chưa quyết định tổng

Tìm vị trí trong dãy đã sắp bằng tìm kiếm nhị phân dùng số phép so sánh logarithm. Nhưng chèn một phần tử vào giữa mảng động vẫn có thể cần dịch tuyến tính.

Ví dụ Python:

```python
position = bisect.bisect_left(values, x)
values.insert(position, x)
```

Dòng đầu có thể `O(log n)`, dòng sau có thể `O(n)`. Lặp toàn bộ cặp thao tác `n` lần có thể tốn `O(n²)`.

Tương tự, tìm vị trí nhanh trên `vector` C++ hay một cấu trúc dạng mảng ở Java không biến chi phí chèn giữa thành logarithm.

Nếu bài cần nhiều cập nhật theo thứ tự, hãy phân tích cấu trúc cung cấp đúng thao tác. Không được suy rằng vì một ngôn ngữ có một hàm tìm kiếm nhanh thì nó cũng có sẵn mọi cấu trúc có thứ tự với cùng giao diện và chi phí của ngôn ngữ khác.

Đối với việc tìm lần xuất hiện đầu hoặc cuối, một giao diện tìm kiếm bất kỳ phần tử bằng nhau chưa chắc đáp ứng trực tiếp. Cần xác định đúng vị trí biên mà bài yêu cầu và kiểm tra trường hợp không có phần tử phù hợp.

## 9. Số nguyên, chia và modulo ảnh hưởng cả tính đúng lẫn hiệu năng

### 9.1. Chọn kiểu từ cận số

Nếu `n ≤ 200000`, `|a[i]| ≤ 10^9`, tổng có thể đạt trị tuyệt đối `2 × 10^14`.

- C++ cần chọn kiểu đủ rộng cho tổng và phép tính trung gian.
- Java cần dùng `long` khi cận như trên vượt `int`, đồng thời bảo đảm phép tính được thực hiện theo kiểu đủ rộng trước khi gán.
- Python `int` biểu diễn được tổng này theo mô hình số nguyên của ngôn ngữ, nhưng thời gian và bộ nhớ của phép toán với số rất lớn vẫn tăng theo độ dài biểu diễn.

Số nguyên có độ lớn tùy ý không làm mọi phép toán số học thành hằng số. Ngược lại, việc một ngôn ngữ quy định tràn số theo một quy tắc nào đó không làm kết quả sau tràn phù hợp với bài.

### 9.2. Chia số âm

C++ và Java chia nguyên cắt phần lẻ về `0`. Python `//` làm tròn xuống với toán hạng nguyên.

```text
C++ / Java: -7 / 3 = -2.
Python:     -7 // 3 = -3.
```

Phần dư tương ứng cũng khác dấu trong ví dụ này. Nếu dùng số dư làm chỉ số từ `0` đến `m - 1`, phải chuẩn hóa theo ngôn ngữ khi cần.

Một bản chuyển mã có thể chậm vì cấu trúc dữ liệu chưa phù hợp, nhưng cũng có thể sai ngay từ ngữ nghĩa phép chia. Cần kiểm tra tính đúng trước khi dùng thời gian chạy để đánh giá.

## 10. Đọc dữ liệu và tạo đầu ra

### 10.1. Đọc toàn bộ và đọc từng phần

Đọc toàn bộ đầu vào rồi tách token có thể giảm một số chi phí gọi lặp, nhưng giữ đồng thời dữ liệu thô, các token và các giá trị đã chuyển đổi có thể làm bộ nhớ tăng.

Đọc theo dòng hoặc theo khối giảm nhu cầu giữ toàn bộ tệp, nhưng phải xử lý đúng dữ liệu phân bố trên nhiều dòng và chi phí chuyển đổi. “Nhanh nhất” phụ thuộc định dạng, quy mô, thư viện và giới hạn cụ thể.

Trong C++, cấu hình luồng vào/ra hoặc dùng các giao diện đọc khác cần được tổ chức nhất quán. Trong Java, một bộ đọc có đệm phù hợp có thể hữu ích với nhiều số. Trong Python, các giao diện đọc đệm có thể phù hợp cho dữ liệu lớn. Không cần viết bộ đọc phức tạp cho mọi bài nhỏ; cần một cách đọc đã hiểu và được kiểm tra.

### 10.2. Tạo đầu ra dài

Nếu nối chuỗi tích lũy nhiều lần trong một mô hình chuỗi bất biến, mỗi lần có thể phải tạo và sao chép nội dung mới. Cách tổ chức phù hợp thường là dùng bộ đệm hoặc thu các phần rồi ghép, tùy ngôn ngữ và yêu cầu bộ nhớ.

Nhưng giữ toàn bộ đầu ra đến cuối cũng tăng bộ nhớ theo tổng độ dài. Nếu có hàng triệu kết quả, có thể cần xuất theo khối thay vì giữ tất cả.

Không dùng thao tác buộc đẩy bộ đệm sau từng dòng khi bài không cần đồng bộ tức thời. Bài tương tác là trường hợp khác: có lúc bắt buộc phải đẩy dữ liệu để đối thoại tiếp tục. Tối ưu vào/ra không được làm hỏng giao thức.

## 11. Ví dụ đánh giá: BFS trên đồ thị lớn

### 11.1. Đề bài minh họa

Cho đồ thị vô hướng có `n` đỉnh, `m` cạnh và một đỉnh nguồn. Tìm khoảng cách ngắn nhất theo số cạnh từ nguồn đến mọi đỉnh. Cạnh không có trọng số khác nhau.

Giả sử:

```text
n ≤ 200000
m ≤ 300000
```

BFS bằng danh sách kề có thời gian `O(n + m)` nếu mỗi đỉnh được đưa vào hàng đợi theo cách quản lý phù hợp và mỗi mục kề được xét số lần hằng số.

### 11.2. Những lựa chọn cần đánh giá theo ngôn ngữ

| Thành phần | Câu hỏi hiệu năng và bộ nhớ |
| --- | --- |
| Danh sách kề | Mỗi cạnh được lưu mấy lần, mỗi hàng hoặc nút tốn những gì? |
| Hàng đợi | Lấy đầu có cần dịch dữ liệu không? |
| Mảng khoảng cách | Lưu kiểu nguyên thủy hay đối tượng, giá trị chưa tới là gì? |
| Đọc cạnh | Có giữ toàn bộ token và thêm một bản cạnh trước khi dựng danh sách kề không? |
| Đầu ra | Có tích lũy quá nhiều chuỗi kết quả không? |

Đồ thị vô hướng thường lưu mỗi cạnh ở hai đầu, nên có khoảng `2m` mục kề. Đó mới chỉ là số nhãn đỉnh lưu trong quan hệ; bộ nhớ còn có cấu trúc các danh sách và các đối tượng bao quanh.

C++ có thể dùng nhiều `vector` hoặc cách lưu cạnh bằng các mảng phù hợp. Python có thể dùng danh sách kề cùng `deque` nhưng cần tính chi phí đối tượng. Java có thể dùng mảng, danh sách đối tượng hoặc cách lưu bằng mảng nguyên thủy tùy mức giới hạn và độ phức tạp cài đặt chấp nhận được.

Không có kết luận rằng một biểu diễn phải được dùng cho mọi bài. Nếu giới hạn thoải mái, cấu trúc rõ ràng có thể giúp cài đúng nhanh hơn. Nếu sát bộ nhớ, phải xem cách lưu gọn hơn và kiểm tra kỹ chỉ số.

### 11.3. Đổi ngôn ngữ chưa phải giải pháp đầu tiên cho mọi TLE

Nếu bản Python dùng `pop(0)` trên danh sách làm hàng đợi, nên sửa cấu trúc hàng đợi trước khi kết luận BFS không phù hợp với ngôn ngữ. Nếu bản Java tạo quá nhiều đối tượng trung gian khi đọc dữ liệu, cần xem chi phí đó. Nếu bản C++ dùng ma trận kề và quét đủ `n` ô cho mỗi đỉnh, tên “BFS” không làm chi phí của mã thành `O(n + m)`.

Cần phân tích chính cách cài đặt đang chạy. Thay ngôn ngữ mà giữ nguyên một thao tác bậc hai ẩn có thể chỉ dời điểm thất bại sang dữ liệu lớn hơn.

## 12. Đo so sánh một cách có thể diễn giải

Một phép so nên trả lời câu hỏi cụ thể, chẳng hạn: “Với cùng thuật toán và miền dữ liệu này, cách lưu nào giảm đủ bộ nhớ?” hoặc “Bản đã tối ưu thuật toán còn tốn chủ yếu ở đọc dữ liệu không?”

Các bước đo hợp lý:

1. Kiểm tra các bản cho cùng kết quả đúng trên dữ liệu nhỏ và ca biên.
2. Dùng cùng đầu vào, gồm các trường hợp lớn và cấu trúc gây nhiều công việc.
3. Ghi môi trường, phiên bản và cấu hình chạy quan trọng.
4. Phân biệt thời gian toàn tiến trình với thời gian riêng phần xử lý.
5. Đo bộ nhớ theo cách có ý nghĩa với giới hạn đang xét.
6. Lặp đủ để thấy dao động, rồi dừng khi câu hỏi đã có bằng chứng rõ.

Không đo một bản trong cùng tiến trình đã chạy nhiều lần và bản khác gồm cả khởi động rồi coi chúng là hai kết quả tương đương. Đối với môi trường có tối ưu động, cách làm nóng có thể ảnh hưởng số đo; đối với bài thi, thời gian toàn chương trình ngắn có thể mới là phạm vi cần quan tâm.

Không so bản bật công cụ tìm lỗi với bản hiệu năng thông thường mà bỏ qua sự khác nhau đó. Công cụ kiểm tra bộ nhớ có thể thay đổi đáng kể cả thời gian lẫn dung lượng.

Kết quả cục bộ là bằng chứng trên cấu hình đã đo, không bảo đảm tuyệt đối cho máy chấm. Phân tích độ phức tạp và khoảng dự phòng vẫn cần thiết.

## 13. Khi nào nên chuyển ngôn ngữ?

Chuyển ngôn ngữ đáng cân nhắc khi có nguyên nhân rõ:

- Hệ thống không hỗ trợ ngôn ngữ hoặc thư viện cần dùng.
- Thuật toán đã phù hợp nhưng chi phí thực thi hoặc bộ nhớ vẫn không đáp ứng sau những điều chỉnh cài đặt hợp lý.
- Một thư viện chuẩn hoặc kiểu dữ liệu của ngôn ngữ khác giúp biểu đạt lời giải đáng tin cậy hơn.
- Bạn có thể hoàn thành, kiểm tra và duy trì bản mới trong thời gian cho phép.

Trước khi chuyển, hãy kiểm tra thuật toán, thao tác ẩn, cách đọc và lưu dữ liệu. Nếu đổi thuật toán từ `O(n²)` xuống `O(n log n)` giải quyết được vấn đề, việc đó thường có tác động căn bản hơn chỉ đổi ngôn ngữ.

Khi đã chuyển, giữ bản cũ làm đối chứng trên dữ liệu nhỏ nếu nó đúng trong miền đó. Rà lại:

```text
Kiểu số và phép tính trung gian.
Chia số âm, modulo và chỉ số.
Chiều ưu tiên của heap.
Thứ tự khóa, phá hòa và tính ổn định của sắp xếp.
Tính hợp lệ của việc sửa cấu trúc trong khi duyệt.
Độ sâu đệ quy và bộ nhớ đối tượng.
Định dạng, phiên bản và giao diện nộp bài.
```

Một bản dịch chưa kiểm tra không phải phiên bản tương đương đã được xác nhận.

## 14. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Thuật toán hay ngôn ngữ.** Một lời giải có `n = 200000` và duyệt mọi cặp. Vì sao chưa nên bắt đầu bằng việc đổi bộ đọc hoặc chuyển từ Python sang C++? Đại lượng nào cần tính trước?

**Bài 2 — Hàng đợi.** BFS Python dùng `list.pop(0)` sau mỗi lần lấy đỉnh. Ý tưởng BFS có thể tuyến tính theo đồ thị, nhưng chi tiết này tạo rủi ro gì? Nêu một cấu trúc phù hợp hơn và điều vẫn cần kiểm tra trong thuật toán.

**Bài 3 — Bộ nhớ.** Vì sao một triệu số lưu trong `list` Python, `long[]` Java và `vector` số nguyên 64 bit C++ không thể được coi mặc định là ba vùng nhớ có cùng tổng byte? Cần tính những phần nào ngoài dữ liệu số?

**Bài 4 — Heap.** Cần lấy mức ưu tiên nhỏ nhất. Ba cấu trúc `priority_queue<int>` C++, `heapq` Python và `PriorityQueue<Integer>` Java với thứ tự tự nhiên có mặc định cùng chiều không? Nếu Python lưu `(priority, object)`, trường hợp hòa còn có thể gây vấn đề gì?

**Bài 5 — Comparator.** Vì sao `return a.score - b.score;` không dùng nguyên được cho comparator của `std::sort`? Trong Java, dù comparator trả số có dấu, phép trừ hai điểm lớn có còn là cách luôn an toàn không?

**Bài 6 — Chi phí chèn.** Tìm vị trí bằng `bisect` rồi chèn vào `list` Python có tự tạo một cấu trúc cập nhật `O(log n)` không? Lập luận tương tự áp dụng thế nào cho mảng động ở ngôn ngữ khác?

**Bài 7 — Đo lường.** Bản Java được đo riêng hàm sau nhiều lần chạy, bản C++ được đo cả tiến trình gồm đọc dữ liệu. Có thể so trực tiếp để chọn ngôn ngữ cho bài thi không? Cần thống nhất phạm vi nào?

**Bài 8 — Chuyển mã.** Một bài chia tọa độ âm thành ô dùng `x // k` trong Python với `k > 0`. Khi chuyển sang C++, chỉ đổi thành `x / k` có luôn giữ kết quả không? Nêu một giá trị làm khác nhau.

### Gợi ý tự đối chiếu

1. Cần tính số cặp gần hai mươi tỉ và chi phí thật mỗi lượt. Thay ngôn ngữ hay vào/ra không làm mất bậc hai; trước hết phải tìm cách giảm lượng công việc nếu cận đó không khả thi.
2. Xóa đầu danh sách có thể dịch nhiều phần tử, làm tổng chi phí hàng đợi lớn. `collections.deque` hỗ trợ lấy đầu phù hợp hơn. Vẫn cần quản lý đánh dấu để không xử lý đỉnh lặp không cần thiết và xét đúng các cạnh.
3. Cách lưu tham chiếu, phần đầu đối tượng, dung lượng dự trữ, vùng quản lý và bản sao khác nhau. Chỉ phần số nguyên thuần 64 bit mới có mô hình `8N` byte; tổng cấu trúc có thêm chi phí.
4. Không: C++ mặc định lấy lớn nhất, hai giao diện còn lại ở cấu hình nêu trên lấy nhỏ nhất. Python có thể so tiếp đối tượng khi hòa, nên cần khóa phụ có thứ tự phù hợp nếu đối tượng không so được.
5. `std::sort` cần `bool`; hiệu khác `0` ở cả hai hướng đều chuyển thành `true`. Trong Java, phép trừ có thể tràn hoặc mất thông tin khi ép kiểu; dùng phép so đúng kiểu như `Long.compare` theo thứ tự cần.
6. Không. Tìm là logarithm nhưng chèn có thể phải dịch tuyến tính. Cần tính toàn bộ thao tác trên cấu trúc, không chỉ dòng tìm vị trí.
7. Chưa đủ căn cứ. Cần đo cùng phạm vi, đặc biệt toàn chương trình nếu đó là cách giới hạn thi được áp dụng, dùng cùng dữ liệu và mô tả rõ cấu hình cùng ảnh hưởng của quá trình chạy.
8. Không. Với `x = -1`, `k = 5`, Python cho `-1`, C++ chia nguyên cho `0`. Cần thực hiện phép chia làm tròn xuống đúng theo mô hình ô.

Đánh giá ngôn ngữ thi đấu hiệu quả bắt đầu từ nhu cầu của thuật toán và giới hạn thực tế. Hãy biết thư viện đang cung cấp thao tác gì, dữ liệu được biểu diễn thế nào và loại bảo đảm nào đang được dùng. Khi các yếu tố đó rõ ràng, việc giữ ngôn ngữ hiện tại, đổi cấu trúc hay chuyển lời giải mới là một quyết định có bằng chứng.