# Phân biệt Time Limit Exceeded với chương trình chờ dữ liệu

Một chương trình chưa kết thúc sau vài giây có thể đang tính quá nhiều, lặp không dừng, đọc dữ liệu chưa được cung cấp hoặc chờ phía đối thoại trả lời. Các tình trạng này cần những cách sửa khác nhau. Đổi thuật toán không giúp khi bạn chạy sai định dạng đầu vào; thêm thao tác đẩy luồng không giúp khi chương trình phải duyệt hàng tỉ trạng thái.

`Time Limit Exceeded`, thường viết tắt `TLE`, là kết quả hệ thống chấm báo khi chương trình không hoàn thành theo giới hạn thời gian được áp dụng. Nó là một quan sát về giới hạn, chưa phải kết luận rằng độ phức tạp thuật toán chắc chắn quá lớn. Cách hệ thống tính thời gian, quản lý tiến trình chờ và phân loại lỗi còn phụ thuộc môi trường chấm.

Bài học này giúp bạn tách công việc tính toán, việc đọc ghi và giao thức đối thoại để tìm nguyên nhân có bằng chứng trước khi sửa.

## 1. Bốn tình trạng có thể cùng trông như đang bị treo

| Tình trạng | Chương trình đang làm gì? | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| Tính toán nhiều nhưng hữu hạn | Tiếp tục xử lý trạng thái hoặc dữ liệu | Độ phức tạp, kích thước thực và thao tác bên trong |
| Vòng lặp không tiến triển | Lặp lại mà không tới điều kiện dừng | Biến điều khiển, bất biến và trạng thái tại mỗi lượt |
| Chờ đầu vào hoặc đầu ra | Đợi dữ liệu, EOF hoặc nơi nhận tiêu thụ đầu ra | Lệnh đọc, nguồn dữ liệu, bộ đệm và cách chạy |
| Hai phía chờ nhau | Bạn đợi phản hồi, phía chấm đợi câu hỏi hoặc kết thúc thông điệp | Giao thức tương tác và thời điểm đẩy dữ liệu |

Một chương trình cũng có thể chuyển giữa các tình trạng. Nó có thể đọc được một phần, xử lý rất lâu rồi lại chờ dữ liệu. Vì vậy, chỉ nói “nó chưa in gì” không chỉ ra đang kẹt ở bước nào.

Tương tự, không có đầu ra ngay chưa chắc là lỗi. Có chương trình cần đọc và xử lý toàn bộ đầu vào trước khi tạo đáp án; có chương trình đã ghi vào bộ đệm nhưng chưa gửi ra nơi quan sát. Phải xét hành vi dự kiến của bài và cấu hình luồng.

## 2. Hiểu TLE trong phạm vi hệ thống chấm

Một hệ thống có thể giới hạn thời gian CPU, thời gian trôi qua, thời gian cho từng tệp hoặc những đại lượng khác theo thể lệ. Chương trình chờ dữ liệu có thể ít dùng CPU nhưng vẫn không hoàn tất theo giới hạn thời gian trôi qua hoặc cơ chế giám sát của hệ thống.

Do đó, có các khả năng:

- Thuật toán quá chậm dẫn đến TLE.
- Vòng lặp vô hạn dẫn đến TLE.
- Giao thức khiến hai phía chờ nhau dẫn đến một lỗi thời gian hoặc phản hồi chuyên biệt.
- Công cụ cục bộ đặt timeout rồi dừng chương trình, dù chưa biết hệ thống chấm thật sẽ báo trạng thái nào.

Không được lấy một thông báo `timeout` của script cục bộ làm bằng chứng rằng hệ thống chính thức chắc chắn cũng báo TLE. Nó chỉ cho biết lần chạy không hoàn tất trong khoảng mà script cho phép.

Hãy đọc thông tin hệ thống cung cấp: giới hạn, đơn vị, ngôn ngữ, loại bài, trạng thái theo test và thông báo lỗi nếu có. Nếu không có chi tiết, bắt đầu bằng việc tái hiện trên đầu vào nhỏ và xác định bước chương trình đã đi tới.

## 3. Nguồn đầu vào quyết định một lệnh đọc có thể chờ gì

### 3.1. Tệp dữ liệu đã hoàn chỉnh

Một tệp đầu vào thường đã có toàn bộ byte. Khi đọc đến cuối, thao tác đọc báo hết dữ liệu theo giao diện. Một lệnh đọc thêm sau đó không tự tạo ra số mới và không có nghĩa nó sẽ chờ mãi để tệp tự dài ra.

Ví dụ, với luồng đọc tệp thông thường, C++ `cin >> x` có thể thất bại khi không còn token; Python `input()` có thể phát sinh `EOFError`; đọc khối có thể trả dữ liệu rỗng khi tới EOF.

Nếu chương trình vẫn lặp sau trạng thái đó, nguyên nhân có thể là mã không xử lý kết quả đọc, chứ không phải hệ thống vẫn đang giữ lại một token bí mật.

### 3.2. Terminal do người dùng nhập

Khi chạy tay, nguồn đầu vào chưa chắc đã kết thúc sau một dòng. Người dùng có thể tiếp tục gõ thêm. Một chương trình đọc đến EOF có quyền chờ dù bạn đã bấm Enter sau số cuối.

Enter kết thúc một dòng, không đồng nghĩa đóng toàn bộ đầu vào. Cách gửi EOF tương tác phụ thuộc terminal và hệ điều hành. Khi muốn kiểm tra dữ liệu cố định mà không phụ thuộc thao tác kết thúc bằng tay, dùng tệp hoặc một công cụ truyền đúng lượng dữ liệu rồi đóng đầu vào của tiến trình.

### 3.3. Ống dữ liệu giữa các tiến trình

Nếu một chương trình khác giữ đầu ghi của ống mở, tiến trình đọc có thể tiếp tục chờ dù hiện chưa có byte mới. EOF chỉ xuất hiện khi điều kiện đóng các đầu ghi liên quan được đáp ứng theo cơ chế hệ điều hành.

Một công cụ kiểm thử có thể đã gửi hết nội dung nhưng quên đóng luồng ghi. Chương trình con đọc đến EOF vẫn chờ; công cụ cha lại chờ chương trình con kết thúc. Đây là lỗi điều phối, không phải bằng chứng thuật toán con quá chậm.

### 3.4. Đầu vào do chương trình đối thoại cung cấp

Ở bài tương tác, phản hồi tiếp theo có thể chỉ được tạo sau câu hỏi hợp lệ của bạn. Cố đọc trước khi hỏi, đọc sai số token hoặc không gửi câu hỏi ra khỏi bộ đệm có thể khiến hai phía chờ nhau.

Cần phân biệt loại nguồn ngay từ đầu. Một kỹ thuật đúng với tệp hoàn chỉnh, như đọc toàn bộ đến EOF, có thể không phù hợp với một giao thức đối thoại còn tiếp diễn.

## 4. Ví dụ đọc thiếu dữ liệu: định dạng một bộ bị hiểu thành nhiều bộ

Giả sử định dạng thật là:

```text
n
n số nguyên
```

Ví dụ:

```text
3
10 20 30
```

Chương trình đúng cần đọc `n = 3`, ba giá trị và in tổng `60`.

Nếu bạn hiểu nhầm số đầu là số test `t`, chương trình có thể xem `10` là kích thước của test đầu và cố đọc mười giá trị tiếp theo. Khi chạy bằng terminal, sau khi nhận `20`, `30`, nó tiếp tục chờ vì còn thiếu những số mà chính chương trình đang yêu cầu.

Với tệp hoàn chỉnh đã kết thúc, lệnh đọc sẽ báo thất bại thay vì có thêm số. Nếu mã bỏ qua trạng thái đọc, nó có thể dùng biến không có giá trị hợp lệ, giữ giá trị cũ hoặc đi vào một vòng lặp sai. Hậu quả cụ thể phụ thuộc mã; không được coi mọi trường hợp đọc thiếu là cùng một lỗi chờ.

Trước khi tối ưu, hãy xác nhận:

```text
Số đầu tiên là n hay t?
Mỗi test có những trường nào?
Có dòng hoặc token kết thúc riêng không?
Có đọc đến EOF hay đọc đúng số lượng đã cho?
```

Cũng có nhầm lẫn ngược lại: đề có `t`, nhưng mã coi nó là `n` và chỉ giải một phần đầu vào. Chương trình này có thể kết thúc rất nhanh nhưng sai đáp án. Tốc độ hoàn tất không chứng minh định dạng đã được hiểu đúng.

## 5. C++: kiểm tra kết quả của phép đọc

### 5.1. Đọc đúng số lượng theo đặc tả

Ví dụ bài có một dãy, `n ≥ 0`, mỗi phần tử và tổng nằm trong kiểu 64 bit đã chọn:

```cpp
#include <cstdint>
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 1;
    }

    std::int64_t sum = 0;
    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        if (!(std::cin >> value)) {
            std::cerr << "Missing or invalid value at index " << i << '\n';
            return 1;
        }
        sum += value;
    }

    std::cout << sum << '\n';
    return 0;
}
```

Trong bài chấm cấp đầu vào hợp lệ, có thể dựa vào đặc tả để đơn giản hóa xử lý. Trong lúc kiểm tra cục bộ, nhánh báo thất bại giúp phát hiện tệp thiếu dữ liệu hoặc cách hiểu định dạng sai.

Kiểm tra kết quả đọc không làm dữ liệu đến sớm hơn. Với terminal còn mở, thao tác trích xuất vẫn có thể chờ token tiếp theo; sau khi nguồn báo EOF hoặc lỗi, chương trình mới biết phép đọc không thành công.

### 5.2. Đọc đến EOF khi đề thật sự yêu cầu

```cpp
std::int64_t value;
std::int64_t sum = 0;
while (std::cin >> value) {
    sum += value;
}
```

Điều kiện vòng lặp gắn với **thành công của lần đọc**. Khi không đọc được giá trị mới, thân vòng không dùng tiếp `value` như một token vừa có.

Nếu chạy đoạn này trong terminal, nó không biết trước bạn định nhập bao nhiêu số. Sau mỗi dòng hợp lệ, nó có thể đọc tiếp và chờ EOF. Đó là hành vi đúng với mô hình đọc đến hết nguồn, không phải tự thân một vòng lặp vô hạn.

Không dùng cách này thay cho định dạng có đúng `n` phần tử nếu việc đọc tiếp còn có thể nuốt các trường của phần khác trong đầu vào.

## 6. Những vòng đọc sai có thể biến EOF thành lặp vô hạn

### 6.1. Chờ đọc thành công bằng cách lặp mãi trên cùng trạng thái lỗi

```cpp
std::int64_t value;
while (!(std::cin >> value)) {
    // Khong thay doi nguon du lieu hay xu ly trang thai loi.
}
```

Nếu luồng đã ở trạng thái EOF hoặc lỗi và không có hành động phục hồi phù hợp, các lần đọc sau không tạo tiến triển mong muốn. Vòng này có thể dùng CPU để lặp lại, dù nguyên nhân ban đầu là đọc thiếu dữ liệu.

Không sửa bằng cách gọi `clear()` liên tục rồi thử lại mãi tại EOF. Xóa cờ lỗi không bổ sung token vào một tệp đã kết thúc. Trong bài có đầu vào cố định, điều cần làm là dừng hoặc sửa định dạng và dữ liệu thử.

### 6.2. Dùng `eof()` làm dự báo cho lần đọc kế tiếp

```cpp
// Khong nen dung mau nay de xu ly tung token.
while (!std::cin.eof()) {
    std::cin >> value;
    process(value);
}
```

Cờ EOF mô tả trạng thái đã được quan sát qua thao tác đọc; nó không bảo đảm lần đọc sắp tới sẽ thành công. Mã có thể gọi `process` dù không có token mới hợp lệ, hoặc không dừng đúng với một lỗi đọc khác.

Mẫu phù hợp là kiểm tra chính phép đọc:

```cpp
while (std::cin >> value) {
    process(value);
}
```

`process` trong các đoạn này đại diện cho phần xử lý, không phải hàm có sẵn của thư viện.

### 6.3. Lặp cho đến khi có dòng không rỗng nhưng bỏ qua EOF

```cpp
std::string line;
while (line.empty()) {
    std::getline(std::cin, line);
}
```

Nếu nguồn đã kết thúc và `line` vẫn rỗng, vòng có thể không thoát vì không kiểm tra thành công của `getline`. Nếu đặc tả cho phép bỏ các dòng rỗng, cần gắn điều kiện đọc với việc có dòng mới:

```cpp
while (std::getline(std::cin, line) && line.empty()) {
    // Bo qua dong rong neu de cho phep.
}
```

Sau vòng, còn cần phân biệt đã có dòng hợp lệ hay đã hết dữ liệu theo nhiệm vụ của chương trình. Không dùng mẫu bỏ dòng rỗng nếu dòng rỗng mang ý nghĩa trong đề.

## 7. Python: Enter, EOF và số lượng token

### 7.1. Đọc một dòng khác đọc toàn bộ nguồn

```python
line = input()
```

đọc một dòng theo giao diện văn bản; khi không còn dòng vì EOF, nó không tự trả một số mặc định để chương trình tiếp tục như có dữ liệu.

```python
data = sys.stdin.buffer.read()
```

đọc đến hết nguồn khi không truyền giới hạn. Nếu nguồn là terminal hoặc một ống chưa đóng đầu ghi, thao tác có thể còn chờ dù bạn thấy đã có đủ số cho bài.

Ví dụ, chương trình dùng `read().split()` để giải bài có đúng `n` số vẫn đợi EOF trước khi bắt đầu phân tích tất cả token. Khi chạy qua tệp hoàn chỉnh, điều này có thể phù hợp. Khi chạy tay, bạn cần kết thúc nguồn hoặc chọn cách đọc theo đúng số lượng cần thiết.

### 7.2. Không giả định tất cả phần tử nằm trên đúng một dòng

```python
n = int(input())
values = list(map(int, input().split()))
```

đọc đúng một dòng cho `values`. Nó chỉ phù hợp nếu cách xử lý tiếp theo và định dạng bảo đảm tương ứng. Nếu bài cho các số phân cách bằng khoảng trắng và có thể trải nhiều dòng, cần một cách đọc token không phụ thuộc bố cục một dòng hoặc tiếp tục đọc đến đủ số lượng.

Thiếu giá trị trong danh sách không nhất thiết làm chương trình chờ; nó có thể gây ngoại lệ, trả sai kết quả hoặc khiến một vòng bổ sung dữ liệu tiếp tục chờ. Hãy xác định mã thực sự đang làm gì.

### 7.3. Không nuốt lỗi đọc rồi thử lại vô hạn

```python
while True:
    try:
        value = int(input())
        break
    except EOFError:
        pass
```

Khi đầu vào cố định đã hết, vòng này không tạo thêm dữ liệu. Trong công cụ thi, bắt EOF rồi bỏ qua mãi có thể biến một lỗi dữ liệu thành một tiến trình không hoàn tất.

Nếu đề yêu cầu đọc đến EOF, kết thúc vòng khi nhận EOF. Nếu đề quy định số lượng, xác định dữ liệu thử hoặc cách đọc thiếu ở đâu. Không dùng cơ chế chờ nhập lại dành cho ứng dụng tương tác với người dùng để che một lỗi định dạng trong bài chấm tự động.

## 8. Chi tiết phân tích văn bản cũng có thể tạo cảm giác chờ

### 8.1. Khoảng trắng ở cuối chuỗi định dạng `scanf`

Trong một chuỗi định dạng đọc theo họ `scanf`, ký tự khoảng trắng có ý nghĩa bỏ qua một lượng khoảng trắng trong đầu vào. Một mẫu như:

```cpp
scanf("%d\n", &n);
```

có thể tiếp tục đọc qua xuống dòng và chờ gặp ký tự không phải khoảng trắng hoặc EOF sau phần số. Khi nhập tay số rồi Enter, bạn có thể thấy chương trình chưa đi tiếp như kỳ vọng.

Nếu chỉ cần đọc số nguyên, một mẫu không có khoảng trắng cuối như `scanf("%d", &n)` thường thể hiện đúng nhu cầu đó. Đọc dòng hoặc ký tự tiếp theo cần được thiết kế theo định dạng thật, không thêm `\n` tùy ý để “ăn dấu xuống dòng”.

Với tệp hoàn chỉnh, EOF giúp thao tác kết thúc theo quy tắc giao diện. Hiện tượng chờ dễ thấy hơn khi nguồn còn mở ở terminal hoặc ống dữ liệu.

### 8.2. Trộn đọc token và đọc dòng

Sau `cin >> n`, ký tự kết thúc dòng có thể còn trong luồng. Gọi `getline` ngay sau đó có thể nhận một dòng rỗng. Người viết đôi khi xử lý bằng một vòng đọc đến dòng không rỗng, rồi vô tình tạo vòng không dừng ở EOF.

Cần quyết định chính xác muốn bỏ phần còn lại của dòng hiện tại hay muốn giữ mọi dòng kế tiếp, kể cả dòng rỗng. Dùng thao tác bỏ hoặc đọc phù hợp với đặc tả; đừng chữa bằng cách liên tục đọc thêm cho đến khi một biến có hình thức mong muốn.

Những lỗi này thuộc giao diện đọc. Sau khi sửa, vẫn phải kiểm tra thuật toán và giới hạn tài nguyên riêng.

## 9. Vòng lặp tính toán không tiến triển cũng có thể bị nhầm là chờ dữ liệu

Một chương trình có thể không gọi thêm lệnh đọc nào mà vẫn không kết thúc.

### 9.1. Tìm kiếm nhị phân không thu hẹp

Với đoạn nửa mở `[left, right)`, nếu còn một phần tử thì `mid = left`. Nhánh cập nhật `left = mid` giữ nguyên trạng thái, khiến vòng `while (left < right)` tiếp tục mãi.

Cách tìm lỗi là ghi các biên trên một ca nhỏ. Nếu nhiều lượt liên tiếp có cùng `left`, `right`, `mid`, chương trình không tiến triển. Cần sửa quy ước cập nhật và chứng minh đại lượng `right - left` giảm đúng, không thêm lệnh đọc hoặc tăng timeout.

### 9.2. Chỉ số không dấu giảm qua 0

Một vòng giảm với kiểu không dấu và điều kiện `i >= 0` không có điểm dừng theo ý nghĩa số nguyên có dấu. Khi giảm qua `0`, giá trị quay vòng theo quy tắc của kiểu và có thể dẫn đến truy cập sai hoặc lặp ngoài dự kiến.

Đây không phải chương trình đang chờ bạn nhập thêm. Kiểm tra kiểu biến điều khiển và miền truy cập, rồi dùng một vòng giảm có điều kiện dừng rõ.

### 9.3. Duyệt đồ thị không quản lý thăm lại

Một đồ thị có chu trình, hoặc một cây lưu cạnh vô hướng ở cả hai chiều, có thể khiến mã đưa lại cùng đỉnh vào quá trình duyệt nếu không có cơ chế tránh quay lại phù hợp.

Tên thuật toán “DFS” hoặc “BFS” không bảo đảm mã chỉ xử lý mỗi đỉnh số lần cần thiết. Ghi số lần một đỉnh được thêm vào hàng đợi hoặc gọi đệ quy trên ca nhỏ để kiểm tra giả thuyết này.

## 10. Khi chương trình thật sự quá chậm

Sau khi xác nhận đã đọc đúng dữ liệu và vòng lặp có tiến triển, hãy tính tổng công việc.

Ví dụ, một dãy có `200000` phần tử, thuật toán xét mọi cặp `i < j`:

```text
200000 × 199999 / 2 = 19999900000 cặp
```

Chương trình có thể đang làm đúng kế hoạch nhưng kế hoạch không phù hợp giới hạn. Thay cách đọc chỉ giảm một phần nhỏ trước hoặc xen trong quá trình xử lý, không loại gần hai mươi tỉ lượt xét.

Các chi phí khác dễ bị bỏ sót:

- Mỗi truy vấn gọi một phép tìm tuyến tính.
- Mỗi lần lấy đầu hàng đợi lại dịch cả mảng.
- Comparator tính lại một khóa dài trong mỗi phép so sánh.
- Mỗi test xóa toàn bộ một mảng miền rất lớn.
- Đệ quy tạo lại cùng trạng thái nhiều lần.
- Mỗi lần nối chuỗi sao chép toàn bộ kết quả đã có.

Tính theo tổng kích thước mọi test trong đầu vào và cả chi phí đọc, tạo đầu ra. Với mỗi thao tác thư viện, xác nhận nó có cận mà bạn đang dùng trong phân tích.

Một phép đo theo nhiều kích thước và cùng cấu trúc dữ liệu có thể giúp phát hiện xu hướng tăng, nhưng không nên dùng vài số đo nhỏ để chứng minh một cận lý thuyết. Phân tích và đo đạc cần hỗ trợ nhau.

## 11. Bài tương tác: hai phía có thể đang chờ nhau

### 11.1. Đọc phản hồi trước khi gửi câu hỏi

Nếu giao thức yêu cầu chương trình của bạn hỏi trước, lệnh đọc ngay lúc bắt đầu có thể chờ phản hồi mà phía chấm chưa có lý do gửi. Cần đọc đúng thông tin ban đầu được đề quy định, rồi thực hiện lượt hỏi đúng thứ tự.

Không giả định mọi bài tương tác đều có cùng số token mở đầu hay cùng mẫu câu hỏi.

### 11.2. Câu hỏi còn ở bộ đệm

Sau khi đã cấu hình `cin.tie(nullptr)`, việc gọi đọc không tự cung cấp cùng cơ chế đẩy `cout` như liên kết ban đầu. Một câu hỏi có thể đã được chương trình tạo nhưng chưa được gửi cho phía đối thoại.

C++ có thể dùng cách đẩy rõ ràng theo giao thức:

```cpp
std::cout << "? " << value << '\n' << std::flush;
```

Python có thể dùng:

```python
print("?", value, flush=True)
```

Dấu `?` và cú pháp ở đây chỉ minh họa một loại giao thức, không phải quy ước chung để chép vào mọi bài. Phải dùng đúng câu hỏi mà đề yêu cầu.

### 11.3. Cú pháp hoặc số lượng token không đúng

Phía chấm có thể chờ kết thúc dòng, một tham số còn thiếu hoặc một kiểu thông điệp khác. Bạn có thể đã đẩy dữ liệu nhưng vẫn không nhận phản hồi vì thông điệp không hợp lệ.

Kiểm tra cả cấu trúc lẫn thứ tự: số câu hỏi cho phép, giới hạn tham số, tín hiệu kết thúc và phản hồi lỗi. Khi phía chấm báo lỗi hoặc đóng luồng, chương trình cần dừng theo quy định; không tiếp tục hỏi và chờ như chưa có gì xảy ra.

### 11.4. Đọc toàn bộ là không phù hợp với đối thoại đang tiếp tục

Một lệnh `read()` đến EOF có thể chờ phía chấm đóng toàn bộ luồng, trong khi phía chấm đang chờ câu hỏi tiếp theo. Bài tương tác cần đọc phần phản hồi tương ứng với một lượt, không gom toàn bộ tương lai ngay từ đầu.

Nếu có chương trình đối thoại cục bộ được cung cấp, dùng nó để kiểm tra giao thức. Một tệp đầu vào cố định không mô phỏng đầy đủ những phản hồi phụ thuộc câu hỏi của bạn.

## 12. Đầu ra cũng có thể làm chương trình chờ

Nếu chương trình ghi vào một ống có bộ đệm hữu hạn mà phía nhận không đọc, thao tác ghi có thể phải chờ. Công cụ kiểm thử tự viết dễ tạo tình trạng này khi:

1. Chương trình con in nhiều dữ liệu.
2. Công cụ cha gọi chờ con kết thúc trước khi đọc đầu ra.
3. Con không kết thúc vì đầu ra chưa được tiêu thụ.
4. Cha và con cùng chờ.

Một vấn đề tương tự có thể xuất hiện nếu công cụ chỉ đọc `stdout` nhưng để `stderr` đầy vì quá nhiều log. Công cụ phải quản lý những luồng đã mở theo thiết kế phù hợp.

Trong Python, `subprocess.run` hoặc `communicate` với cách dùng đúng có thể điều phối truyền đầu vào và thu các luồng, thay vì ghép những lời gọi chờ, đọc và ghi theo thứ tự gây kẹt. Việc thu toàn bộ đầu ra vào bộ nhớ vẫn có chi phí; với đầu ra lớn, có thể ghi tới tệp hoặc dùng một cách xử lý dòng phù hợp.

Không suy rằng giải pháp là in nhiều log hơn vào cùng luồng đang kẹt. Giảm lượng log và xác định bên nào chịu trách nhiệm tiêu thụ từng luồng.

Ở hệ thống chấm, in quá nhiều còn có thể vượt giới hạn đầu ra hoặc tiêu tốn thời gian. Bản nộp cần chỉ in dữ liệu đề yêu cầu.

## 13. Tái hiện bằng đầu vào hoàn chỉnh trong một tiến trình mới

Một công cụ cục bộ nên làm rõ đầu vào đã được gửi xong và kiểm tra mã thoát. Ví dụ Python sau chạy một bản C++ đã biên dịch thành công; tên tệp được chọn theo hệ điều hành:

```python
from pathlib import Path
import os
import subprocess
import time

base = Path(__file__).resolve().parent
name = "main_submit.exe" if os.name == "nt" else "main_submit"
command = [str(base / name)]

input_data = b"3\n10 20 30\n"
start = time.perf_counter()

try:
    result = subprocess.run(
        command,
        input=input_data,
        capture_output=True,
        cwd=base,
        timeout=3,
        check=False,
    )
except subprocess.TimeoutExpired:
    print("Local timeout: cause not yet determined")
else:
    elapsed = time.perf_counter() - start
    print("Exit code:", result.returncode)
    print("Elapsed:", elapsed)
    print("Stdout:", repr(result.stdout))
    print("Stderr:", repr(result.stderr))
```

Đối với cách dùng này, API truyền dữ liệu đầu vào và quản lý việc kết thúc luồng nhập cho tiến trình con. Vì thế, mã đọc đến EOF không phải chờ bạn thao tác kết thúc nhập trong terminal.

Ngưỡng ba giây chỉ là giới hạn chờ minh họa. Nếu hết thời gian, công cụ chưa phân biệt được vòng tính chậm, vòng vô hạn, tiến trình con khác hoặc một kiểu chờ. Cần tiếp tục chẩn đoán thay vì kết luận ngay thuật toán bậc cao.

Thời gian đo gồm tạo tiến trình, truyền dữ liệu, chạy và thu đầu ra. Nó không phải riêng thời gian CPU. `capture_output` còn giữ dữ liệu đầu ra trong bộ nhớ công cụ; ví dụ phù hợp ca nhỏ, không phải một bộ đo tài nguyên tổng quát.

Nếu muốn chạy lời giải Python, thay `command` bằng danh sách gồm đúng trình thông dịch và đường dẫn mã. Giữ cùng đầu vào và cùng phạm vi khi so hai bản.

## 14. Dùng mốc tiến độ để xác định nơi bị kẹt

Trên một ca nhỏ, có thể thêm các mốc chẩn đoán:

```text
Đã vào main.
Đã đọc xong tiêu đề.
Đã đọc xong dãy.
Đã xử lý truy vấn số k.
Đã tạo xong đáp án.
Sắp kết thúc.
```

Ghi mốc vào kênh chẩn đoán cục bộ, không trộn với đáp án. Nếu kênh có thể giữ dữ liệu trong bộ đệm, dùng cơ chế phù hợp để biết mốc đã thật sự được gửi.

Cách diễn giải:

- Không qua tiêu đề: kiểm tra nguồn dữ liệu, định dạng hoặc tệp đang mở.
- Qua tiêu đề nhưng không qua dãy: kiểm tra số lượng cần đọc và trạng thái nguồn.
- Đọc xong nhưng dừng ở một truy vấn: xem vòng xử lý, cấu trúc dữ liệu hoặc việc xuất ở đó.
- Tạo xong đáp án nhưng chưa kết thúc: xem phần ghi, luồng đang chờ, tiến trình phụ hoặc bước dọn dẹp.

Không đặt log ở mọi lượt của một vòng rất lớn rồi dùng thời gian đó đánh giá hiệu năng bản nộp. Log có thể tự tạo điểm nghẽn. Chỉ cần đủ mốc để phân biệt các giai đoạn, sau đó thu nhỏ vào phần đáng nghi.

Nếu có trình gỡ lỗi, tạm dừng tiến trình và xem ngăn xếp lời gọi có thể cho biết nó đang ở hàm đọc hay ở vòng tính toán nào. Đây là một ảnh chụp trạng thái, không tự chứng minh nguyên nhân toàn bộ; kết hợp với đầu vào và tiến triển qua thời gian.

## 15. CPU và thời gian trôi qua là dấu hiệu, không phải kết luận duy nhất

Một tiến trình dùng CPU cao liên tục có thể đang tính nhiều hoặc lặp bận trên một điều kiện không thay đổi. Một tiến trình ít dùng CPU có thể đang chờ đọc, chờ ghi hoặc chưa được hệ điều hành cấp nhiều thời gian.

Tuy nhiên:

- Lấy mẫu có thể bỏ lỡ các giai đoạn ngắn.
- Tiến trình nhiều luồng và công cụ điều phối có thể làm số đo khó đọc.
- Chờ bộ nhớ hoặc hoạt động hệ thống có thể tạo biểu hiện khác nhau.
- Một vòng đọc sai ở EOF có thể lặp bận và dùng CPU cao dù lỗi bắt nguồn từ đầu vào.

Vì vậy, dùng CPU để chọn hướng kiểm tra, rồi xác nhận bằng vị trí thực thi và trạng thái biến. Không viết quy tắc “CPU thấp nghĩa chắc chắn đang chờ dữ liệu” hoặc “CPU cao nghĩa thuật toán chắc chắn quá chậm”.

Khi đo hiệu năng thật, thống nhất cấu hình, tệp dữ liệu và cách thu đầu ra. Chạy trong terminal có thể khác đáng kể với ghi đầu ra tới tệp, đặc biệt khi lượng kết quả lớn và cửa sổ phải hiển thị, cuộn nhiều dòng.

## 16. Một cây quyết định chẩn đoán ngắn

```text
Chương trình không hoàn tất.
│
├─ Đã đọc hết phần dữ liệu dự kiến chưa?
│  ├─ Chưa: kiểm tra định dạng, số token, EOF và nguồn còn mở.
│  └─ Rồi: xác định đang tính, ghi hay chờ đối thoại.
│
├─ Có cùng trạng thái lặp lại mà không tiến triển không?
│  ├─ Có: sửa điều kiện và bước cập nhật; chứng minh dừng.
│  └─ Không: đếm tổng công việc trên dữ liệu hiện tại.
│
├─ Có trao đổi với chương trình khác không?
│  ├─ Có: kiểm tra thứ tự thông điệp, cú pháp, flush và các luồng.
│  └─ Không: kiểm tra chi phí thuật toán và nhập xuất thông thường.
│
└─ Sau khi tìm được giả thuyết:
   tạo ca tái hiện → sửa một nguyên nhân → chạy lại ca và kiểm tra liên quan.
```

Các nhánh không loại trừ hoàn toàn nhau; chương trình có thể có nhiều lỗi. Cây chỉ giúp chọn bước tiếp theo dựa vào bằng chứng đã có.

Sau khi sửa lỗi chờ, vẫn có thể xuất hiện TLE do thuật toán. Sau khi cải thiện thuật toán, vẫn có thể còn lỗi EOF hoặc giao thức. Đừng coi việc khắc phục một biểu hiện là bảo đảm cho mọi phần còn lại.

## 17. Ghi lại nguyên nhân TLE hoặc chờ dữ liệu

Một bản ghi hữu ích có thể như sau:

```text
Quan sát: chạy tay không kết thúc sau khi Enter ở dòng cuối.
Định dạng: đọc số nguyên đến EOF.
Kiểm tra: cùng dữ liệu truyền qua nguồn đã đóng thì hoàn tất và trả đúng tổng.
Nguyên nhân đã xác nhận: terminal chưa báo EOF, không phải thuật toán lặp vô hạn.
Thay đổi quy trình: dùng tệp hoàn chỉnh hoặc kết thúc nguồn đúng cách.
```

Một trường hợp khác:

```text
Quan sát: đọc hết dữ liệu nhưng hai biên tìm kiếm giữ nguyên ở đoạn dài 1.
Ca nhỏ: một phần tử, nhánh cập nhật left = mid.
Nguyên nhân: độ dài đoạn không giảm.
Sửa: cập nhật theo đúng quy ước tìm kiếm và chứng minh lại bước loại ứng viên.
Kiểm tra: ca lỗi, đáp án ở hai biên, phần tử trùng và không có giá trị phù hợp.
```

Hai tình huống cùng có biểu hiện chưa kết thúc, nhưng một tình huống cần sửa cách cung cấp đầu vào, tình huống kia cần sửa thuật toán cài đặt. Ghi nguyên nhân cụ thể giúp bạn không lặp lại một biện pháp không liên quan ở bài sau.

Nếu mới chỉ nghi ngờ, ghi “giả thuyết” thay vì kết luận. Không ghi TLE chính thức nếu mới có timeout của công cụ cục bộ và chưa có phản hồi từ hệ thống chấm.

## 18. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Terminal và EOF.** Một chương trình cộng mọi số đến EOF. Bạn nhập `1 2 3`, bấm Enter, nhưng chương trình tiếp tục chờ. Có đủ để kết luận vòng lặp sai không? Điều gì khác nhau giữa kết thúc dòng và kết thúc nguồn?

**Bài 2 — Hiểu sai tiêu đề.** Đề có một bộ với `n = 3`, ba giá trị `10 20 30`. Mã hiểu `3` là số test rồi coi `10` là kích thước test đầu. Vì sao chạy tay có thể chờ thêm? Nếu truyền một tệp hoàn chỉnh, kết quả đọc sau cuối tệp phải được xử lý thế nào?

**Bài 3 — Vòng đọc.** Vì sao `while (!cin.eof()) { cin >> x; process(x); }` không phải mẫu tin cậy để xử lý từng token? Viết điều kiện gắn trực tiếp với lần đọc thành công.

**Bài 4 — Tiến triển.** Trong tìm kiếm nhị phân nửa mở, có `left = 0`, `right = 1`, `mid = 0`. Nếu nhánh đặt `left = mid`, vòng `left < right` có tiến triển không? Đại lượng nào cần giảm để chứng minh dừng?

**Bài 5 — Tương tác.** Chương trình in câu hỏi vào luồng có đệm, không đẩy, rồi đọc phản hồi. Phía chấm chờ câu hỏi. Đổi sang thuật toán nhanh hơn có giải quyết quan hệ chờ này không? Cần kiểm tra những phần nào của giao thức?

**Bài 6 — Công cụ cha và con.** Công cụ cha mở ống để nhận đầu ra, chờ con kết thúc trước khi đọc, trong khi con in rất nhiều. Vì sao cả hai có thể cùng chờ? Cần một thiết kế thu luồng như thế nào?

**Bài 7 — TLE thật do lượng công việc.** Một mã đã đọc xong dữ liệu và đang duyệt mọi cặp của `200000` phần tử. Có bao nhiêu cặp? Tăng bộ đệm đọc có loại được phần công việc này không?

**Bài 8 — Diễn giải dấu hiệu.** Tiến trình dùng CPU cao. Có thể khẳng định nó chỉ đang tính toán hữu hạn và thuật toán quá chậm không? Nêu một vòng đọc ở EOF có thể tạo cùng dấu hiệu.

**Bài 9 — Báo cáo kết quả.** Script cục bộ dừng một tiến trình sau ba giây. Bạn chưa nộp lên hệ thống. Nên ghi kết quả quan sát và nguyên nhân ra sao để không vượt quá bằng chứng?

### Gợi ý tự đối chiếu

1. Chưa đủ. Enter kết thúc dòng; chương trình vẫn được phép đọc dòng tiếp. Cần EOF hoặc nguồn đóng theo mô hình đọc đến hết. Thử cùng dữ liệu từ một nguồn hoàn chỉnh để phân biệt.
2. Mã đang yêu cầu nhiều token hơn thực có vì hiểu sai định dạng. Tại EOF, kiểm tra phép đọc thất bại và dừng xử lý phù hợp, không dùng tiếp giá trị như token mới hoặc lặp thử mãi.
3. EOF không dự báo chắc chắn lần đọc kế tiếp thành công; thân có thể xử lý khi lần đọc đã thất bại. Dùng `while (cin >> x) { process(x); }` nếu đúng là bài đọc từng số đến EOF.
4. Không có thay đổi hai biên. Cần độ dài `right - left` giảm nghiêm ngặt theo quy ước cập nhật hợp lệ, đồng thời giữ bất biến về miền đáp án.
5. Không. Phải gửi thông điệp đúng cú pháp, đúng lượt và đẩy khi giao thức yêu cầu trước khi đọc. Cũng kiểm tra số token phản hồi và tín hiệu kết thúc, lỗi.
6. Ống đầy làm con chờ ghi; cha chờ con mà không tiêu thụ dữ liệu. Cần điều phối truyền và thu các luồng trong khi tiến trình chạy, hoặc dùng giao diện tiến trình quản lý việc đó đúng; nếu thu vào bộ nhớ phải tính lượng đầu ra.
7. Có `19999900000` cặp. Bộ đệm không làm mất số lượt đó; cần giảm lượng công việc thuật toán nếu nó không phù hợp giới hạn.
8. Không. Vòng `while (!(cin >> x)) {}` tại một trạng thái EOF hoặc lỗi không được xử lý có thể lặp bận. Cần xem vị trí thực thi và trạng thái biến, không chỉ CPU.
9. Ghi “timeout cục bộ sau ba giây theo cấu hình này”, cùng mã, dữ liệu và phạm vi đo. Nguyên nhân còn là giả thuyết đến khi xác nhận; chưa được ghi đó là phản hồi TLE chính thức hoặc chắc chắn do độ phức tạp.

Khi chương trình chưa hoàn tất, hãy xác định nó đang chờ điều gì hoặc còn thực hiện công việc nào. Dùng đầu vào hoàn chỉnh, kiểm tra kết quả đọc, quan sát tiến triển và đối chiếu giao thức trước khi sửa. Phản hồi TLE sẽ hữu ích hơn khi được nối với một nguyên nhân có ca tái hiện, thay vì bị coi ngay là yêu cầu đổi thuật toán hoặc tăng tốc nhập xuất.