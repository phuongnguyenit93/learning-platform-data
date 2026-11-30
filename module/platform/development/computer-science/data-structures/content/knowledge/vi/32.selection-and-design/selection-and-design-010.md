# Chọn cấu trúc cho lịch sự kiện, gợi ý tiền tố và truy vấn thời gian

Một ứng dụng lịch sự kiện thường phải giải quyết nhiều kiểu truy vấn khác nhau: tìm sự kiện theo mã, liệt kê sự kiện trong một khoảng thời gian, tìm các sự kiện đang diễn ra, lấy sự kiện sắp bắt đầu và gợi ý tên lịch hoặc địa điểm khi người dùng nhập vài ký tự đầu. Không có một cấu trúc dữ liệu đơn lẻ tối ưu cho tất cả các thao tác này.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, việc lựa chọn cấu trúc dựa trên bất biến, thao tác và chi phí thời gian, bộ nhớ. Bài này dùng một hệ thống lịch làm ví dụ để phối hợp bảng băm, chỉ mục có thứ tự theo thời gian, interval tree, heap và trie. Mục tiêu là hiểu mỗi cấu trúc phục vụ truy vấn nào, dữ liệu nào cần được lập chỉ mục, và chi phí phát sinh khi một sự kiện được thêm, sửa hoặc xóa.

## 1. Xác định dữ liệu và câu hỏi cần trả lời

Một bản ghi sự kiện có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| event_id | Mã duy nhất của sự kiện |
| calendar_id | Lịch hoặc nhóm sở hữu sự kiện |
| title | Tiêu đề sự kiện |
| start_time | Thời điểm bắt đầu |
| end_time | Thời điểm kết thúc |
| timezone_id | Múi giờ dùng để hiển thị và diễn giải lịch |
| location | Địa điểm, nếu có |
| version | Phiên bản hoặc số thứ tự cập nhật |

Ta giả định sự kiện có khoảng thời gian không rỗng, với bất biến:

\[
start\_time < end\_time.
\]

Để tránh sự kiện chạm biên bị tính là chồng lấn, bài này dùng khoảng nửa mở:

\[
[start\_time,end\_time).
\]

Điều đó có nghĩa sự kiện bao gồm thời điểm bắt đầu nhưng không bao gồm thời điểm kết thúc. Hai sự kiện [09:00, 10:00) và [10:00, 11:00) không chồng lấn.

Trước khi chọn chỉ mục, hãy phân biệt các truy vấn:

1. Tìm một sự kiện theo event_id.
2. Liệt kê sự kiện có thời điểm bắt đầu nằm trong [from, to).
3. Liệt kê sự kiện có bất kỳ phần nào giao với [from, to).
4. Tìm sự kiện đang diễn ra tại thời điểm t.
5. Tìm sự kiện tiếp theo bắt đầu sau hoặc tại thời điểm hiện tại.
6. Gợi ý tiêu đề, lịch hoặc địa điểm bắt đầu bằng tiền tố người dùng nhập.

Truy vấn 2 và 3 trông giống nhau nhưng có điều kiện khác nhau. Sự kiện bắt đầu trước from vẫn có thể kéo dài vào khoảng truy vấn. Sự khác biệt này quyết định có cần một chỉ mục khoảng thời gian hay chỉ cần chỉ mục theo start_time.

## 2. Hai kiểu truy vấn thời gian không được nhầm lẫn

### 2.1. Sự kiện bắt đầu trong khoảng

Với khoảng truy vấn [a,b), điều kiện là:

\[
a \le start\_time < b.
\]

Nếu dữ liệu được sắp xếp theo start_time, ta tìm vị trí đầu tiên có start_time không nhỏ hơn a bằng lower_bound, rồi đọc tiếp đến khi start_time đạt b. Với N sự kiện và K kết quả:

\[
O(\log N + K).
\]

Đây là truy vấn thuận lợi cho mảng đã sắp xếp, cây tìm kiếm cân bằng hoặc B+ tree có khóa theo thời gian.

### 2.2. Sự kiện giao với khoảng truy vấn

Một sự kiện [s,e) giao với khoảng [a,b) khi và chỉ khi:

\[
s < b \quad\text{và}\quad e > a.
\]

Ví dụ, truy vấn [10:00, 12:00) phải trả về sự kiện [09:30, 10:30), dù sự kiện bắt đầu trước 10:00. Chỉ mục theo start_time có thể tìm các sự kiện có s nhỏ hơn b, nhưng nếu có nhiều sự kiện cũ đã kết thúc trước a, ta vẫn phải loại bỏ chúng sau khi đọc.

Muốn tìm hiệu quả các khoảng chồng lấn, có thể dùng **interval tree**. Một cách triển khai là cây tìm kiếm cân bằng theo (start_time, event_id), đồng thời lưu max_end của mỗi cây con:

\[
max\_end(x)=\max(end(x),max\_end(left),max\_end(right)).
\]

Nếu max_end của một cây con không lớn hơn a, không khoảng nào trong cây con đó có thể giao với [a,b), nên có thể bỏ qua cả nhánh. Nếu start_time của một nút đã không nhỏ hơn b, nút và các nút bên phải theo thứ tự start_time không thể giao với truy vấn.

Việc tăng cường max_end giúp loại bỏ nhiều nhánh không liên quan. Số nút phải thăm phụ thuộc cách phân bố khoảng và số kết quả; không nên mặc định mọi biến thể cây tăng cường đều có chi phí O(log N + K) cho mọi truy vấn báo cáo. Cần chọn biến thể interval tree có bảo đảm phù hợp, hoặc đo số nút thăm trong workload thật.

### 2.3. Sự kiện đang diễn ra tại một thời điểm

Với thời điểm t, một sự kiện đang diễn ra khi:

\[
start\_time \le t < end\_time.
\]

Đây là truy vấn điểm trên tập khoảng. Interval tree có thể tìm các khoảng chứa t và bỏ qua những cây con có max_end không vượt t hoặc có start_time nằm sau t.

Nếu ứng dụng chỉ cần biết sự kiện tiếp theo bắt đầu, điều kiện lại khác: tìm giá trị start_time nhỏ nhất không nhỏ hơn now. Heap hoặc chỉ mục có thứ tự theo start_time phù hợp hơn.

## 3. Bảng băm: tra cứu sự kiện theo mã

Một bảng băm ánh xạ event_id đến bản ghi sự kiện:

\[
event\_id \longrightarrow Event.
\]

Tra cứu, thêm và xóa thường có chi phí O(1) kỳ vọng khi hàm băm tốt và hệ số tải được kiểm soát. Bảng băm thích hợp cho:

- Mở trang chi tiết khi người dùng chọn một sự kiện.
- Xác thực event_id khi cập nhật hoặc xóa.
- Tìm bản ghi hiện tại trước khi cập nhật các chỉ mục phụ.

Bảng băm không giữ thứ tự thời gian. Nó không phù hợp để liệt kê sự kiện trong một khoảng thời gian hoặc tìm tiền tố của tiêu đề.

Một lớp quản lý có thể giữ bản ghi chính trong bảng băm:

~~~cpp
#include <string>
#include <unordered_map>

struct Event {
    std::string id;
    std::string title;
    long long start;
    long long end;
};

std::unordered_map<std::string, Event> events_by_id;
~~~

Đây mới là kho tra cứu theo ID. Để truy vấn thời gian, ta cần thêm chỉ mục phụ; không nên quét toàn bộ bảng băm mỗi lần người dùng đổi ngày trên lịch nếu số sự kiện lớn.

## 4. Chỉ mục có thứ tự theo thời gian

### 4.1. Mảng đã sắp xếp

Nếu lịch ít thay đổi hoặc được nạp theo lô, có thể lưu một vector các cặp (start_time, event_id), sắp xếp theo thứ tự:

\[
(start\_time,event\_id).
\]

Truy vấn sự kiện bắt đầu trong [a,b) dùng lower_bound để tìm a rồi duyệt đến b. Chi phí O(log N + K). Duyệt cả lịch theo thứ tự thời gian tốn O(N) và tận dụng bộ nhớ liên tục tốt.

Điểm yếu là chèn hoặc xóa giữa vector cần dịch chuyển phần tử, tốn O(N). Với cập nhật nhỏ, có thể chấp nhận; với cập nhật liên tục, cây cân bằng hoặc B+ tree thường phù hợp hơn.

### 4.2. Cây tìm kiếm cân bằng

Cây cân bằng lưu các khóa theo (start_time,event_id). Nó hỗ trợ tìm biên, chèn, xóa và duyệt theo thứ tự trong O(log N) cho thao tác tìm/cập nhật và O(N) cho duyệt toàn bộ. Với truy vấn bắt đầu trong [a,b), chi phí thường là O(log N + K).

Cây cân bằng thích hợp khi dữ liệu thay đổi thường xuyên và cần thứ tự. Nó cần thêm con trỏ và metadata cân bằng cho mỗi nút; locality thường kém hơn vector do các nút có thể nằm rải rác trong bộ nhớ.

### 4.3. B+ tree cho dữ liệu lớn

Nếu dữ liệu vượt RAM và lưu trên SSD hoặc ổ đĩa, B+ tree có thể lưu nhiều khóa trong một trang. Chỉ mục có thể dùng khóa ghép:

\[
(calendar\_id,start\_time,event\_id).
\]

Khi truy vấn theo một lịch và một khoảng bắt đầu, hệ thống tìm trang lá đầu tiên rồi đọc liên tiếp các trang lá. Chi phí I/O xấp xỉ:

\[
O(\log_F N + K/B),
\]

trong đó F là hệ số phân nhánh và B là số mục chỉ mục hoặc bản ghi mỗi trang. Ước lượng này giả định dữ liệu kết quả được lưu trong các trang lá hoặc có bố trí locality tốt; nếu chỉ mục trỏ đến bản ghi phân tán, việc lấy bản ghi thật có thể tạo thêm I/O.

## 5. Heap: tìm sự kiện sắp bắt đầu

Nếu ứng dụng thường xuyên cần lấy sự kiện có start_time nhỏ nhất, min-heap là lựa chọn tự nhiên. Mỗi nút cha có khóa không lớn hơn các nút con; phần tử nhỏ nhất nằm ở gốc.

- Xây heap từ N phần tử bằng bottom-up heapify: O(N).
- Xem sự kiện sắp tới: O(1) để đọc gốc.
- Lấy sự kiện sắp tới: O(log N).
- Thêm sự kiện: O(log N).

Heap không hỗ trợ tìm hoặc xóa tùy ý một event_id nhanh nếu không có thêm chỉ mục vị trí. Một lịch có thể hủy sự kiện trước thời điểm bắt đầu; nếu chỉ dùng heap, có thể dùng **lazy deletion**:

1. Mỗi sự kiện có version hoặc trạng thái hiện hành trong bảng băm theo ID.
2. Khi sửa hoặc hủy, cập nhật bản ghi chính và tăng version.
3. Đưa phiên bản mới vào heap nếu cần.
4. Khi lấy phần tử ở gốc, đối chiếu ID và version với bảng băm. Nếu phần tử đã bị hủy hoặc là phiên bản cũ, bỏ nó và lấy phần tử tiếp theo.

Cách này đơn giản nhưng heap có thể tích tụ phần tử cũ. Cần dọn heap định kỳ hoặc dùng indexed heap nếu cập nhật/hủy tùy ý xảy ra thường xuyên.

## 6. Trie: gợi ý theo tiền tố

Truy vấn tiền tố khác truy vấn thời gian. Nếu người dùng nhập “họp”, ứng dụng muốn tìm các tiêu đề bắt đầu bằng “họp”, chẳng hạn “Họp nhóm”, “Họp dự án” hoặc “Họp phụ huynh”.

**Trie** là cây ký tự. Mỗi cạnh biểu diễn một ký tự hoặc đơn vị ký tự; đường đi từ gốc đến một nút biểu diễn tiền tố. Nút có thể đánh dấu kết thúc một từ hoặc lưu danh sách gợi ý.

Với tiền tố dài L và K kết quả, việc đi đến nút tiền tố tốn O(L). Phần lấy kết quả phụ thuộc cách lưu danh sách gợi ý ở nút:

- Nếu duyệt toàn bộ cây con, chi phí phụ thuộc số nút được thăm và số kết quả.
- Nếu mỗi nút lưu sẵn top K gợi ý, truy vấn có thể nhanh hơn, đổi lại cập nhật một tiêu đề có thể phải cập nhật metadata trên đường từ nút lá về gốc.
- Nếu dùng hàng đợi ưu tiên để lấy top K theo điểm xếp hạng, còn có chi phí duyệt và chọn kết quả.

Trie có thể dùng nhiều bộ nhớ vì mỗi nút chứa nhiều nhánh hoặc bảng con. Trie nén (radix tree) gộp các đoạn đường chỉ có một nhánh để giảm số nút.

### 6.1. Mảng từ điển đã sắp xếp

Nếu tập tiêu đề ít thay đổi, một vector các chuỗi được chuẩn hóa và sắp xếp từ điển cũng hỗ trợ truy vấn tiền tố:

1. Dùng lower_bound để tìm chuỗi đầu tiên không nhỏ hơn prefix.
2. Duyệt các chuỗi tiếp theo khi chúng còn bắt đầu bằng prefix.
3. Dừng ngay khi tiền tố không còn khớp.

Chi phí tìm vị trí là O(log N), sau đó phụ thuộc số chuỗi cần kiểm tra và số kết quả K. Cách này thường tiết kiệm bộ nhớ hơn trie và tận dụng locality tốt, nhưng cập nhật chuỗi giữa vector có thể tốn O(N).

### 6.2. Vì sao bảng băm không thay thế trie?

Bảng băm tốt cho tra cứu toàn bộ khóa như “Họp dự án A”. Nhưng tiền tố “Họp” không phải một khóa hoàn chỉnh. Muốn tìm mọi chuỗi bắt đầu bằng tiền tố, bảng băm thường phải quét toàn bộ khóa, tốn O(N) kỳ vọng theo số chuỗi được lưu.

Nếu sản phẩm cần gợi ý khi người dùng gõ từng ký tự, trie hoặc mảng đã sắp xếp là lựa chọn phù hợp hơn. Nếu chỉ cần tìm chính xác sau khi người dùng nhập xong, bảng băm có thể đủ.

### 6.3. Chuẩn hóa tiếng Việt và Unicode

Không nên xem chuỗi UTF-8 là mảng byte mà mỗi byte tương ứng một ký tự. Một ký tự tiếng Việt có thể được biểu diễn bằng nhiều byte; cùng một văn bản nhìn giống nhau cũng có thể có dạng Unicode tổ hợp khác nhau.

Trước khi lập chỉ mục tiền tố, cần quy định:

- Chuẩn hóa Unicode, thường dùng NFC hoặc một dạng chuẩn thống nhất.
- Chính sách không phân biệt hoa/thường.
- Có phân biệt dấu tiếng Việt hay không. Nếu cho phép tìm không dấu, có thể duy trì khóa chuẩn hóa phụ hoặc tạo các biến thể tìm kiếm; không nên âm thầm bỏ dấu nếu điều đó gây nhập nhằng.
- Tiền tố được tính theo ký tự Unicode hay theo byte. Giao diện nên cắt theo ranh giới ký tự hợp lệ.

Ví dụ, tìm “hop” có thể được định nghĩa là tìm không dấu các tiêu đề “Họp nhóm”. Đây là một quyết định sản phẩm và chuẩn hóa dữ liệu, không phải tính chất tự động của trie.

## 7. Phối hợp nhiều chỉ mục trong một hệ thống lịch

Một kiến trúc thực tế có thể duy trì nhiều chỉ mục phục vụ các truy vấn khác nhau:

| Chỉ mục | Khóa | Mục đích |
|---|---|---|
| Bảng băm chính | event_id | Mở, sửa hoặc xóa sự kiện theo ID |
| Chỉ mục thời gian | (calendar_id, start_time, event_id) | Liệt kê sự kiện bắt đầu trong khoảng và duyệt theo lịch |
| Interval tree | (start_time, event_id), kèm max_end | Tìm sự kiện giao với khoảng hoặc chứa một thời điểm |
| Min-heap | start_time, event_id, version | Lấy sự kiện bắt đầu tiếp theo |
| Trie hoặc từ điển sắp xếp | title đã chuẩn hóa | Gợi ý tiêu đề theo tiền tố |

Không nhất thiết phải triển khai cả năm chỉ mục. Mỗi chỉ mục thêm bộ nhớ, chi phí xây dựng và chi phí cập nhật. Chỉ thêm cấu trúc khi một nhóm truy vấn đủ quan trọng để bù chi phí đó.

### 7.1. Quy trình thêm hoặc sửa sự kiện

Khi một sự kiện thay đổi thời gian hoặc tiêu đề, cần cập nhật tất cả chỉ mục liên quan. Một quy trình logic:

1. Tìm bản ghi cũ bằng event_id.
2. Xác định khóa cũ trong chỉ mục thời gian, interval tree, heap và trie.
3. Xóa hoặc đánh dấu vô hiệu các mục cũ.
4. Kiểm tra bất biến start_time < end_time và chuẩn hóa tiêu đề.
5. Cập nhật bản ghi chính và chèn các khóa mới vào chỉ mục.
6. Công bố thay đổi theo một giao dịch hoặc cơ chế đồng bộ nhất quán.

Nếu chỉ cập nhật bảng băm chính mà quên chỉ mục thời gian, người dùng có thể thấy sự kiện ở ngày cũ. Nếu cập nhật chỉ mục trước rồi thao tác ghi bản ghi chính thất bại, chỉ mục có thể trỏ đến dữ liệu không tồn tại.

Trong cơ sở dữ liệu, nên dùng transaction để cập nhật bản ghi và các chỉ mục có liên quan trong cùng một giao dịch. Trong bộ nhớ, có thể dùng mutex chung cho trạng thái liên quan hoặc một cơ chế snapshot/version được thiết kế rõ ràng. Lazy deletion trong heap là ngoại lệ có chủ đích: phần tử cũ được giữ tạm thời nhưng phải được xác minh trước khi sử dụng.

### 7.2. Xóa sự kiện

Xóa cần xử lý tất cả các biểu diễn phụ:

- Xóa bản ghi trong bảng băm.
- Xóa khóa thời gian và khoảng.
- Đánh dấu phần tử heap cũ là không còn hợp lệ hoặc xóa bằng indexed heap.
- Xóa tiêu đề khỏi trie/từ điển, đồng thời cập nhật gợi ý top-K nếu có.

Nếu việc xóa có thể được thử lại sau lỗi mạng, thao tác nên idempotent: xóa một event_id đã không còn tồn tại không được làm hỏng các chỉ mục hoặc xóa nhầm phiên bản mới.

## 8. Truy vấn hàng loạt và xử lý theo lô

Khi người dùng tải lịch một tuần, hệ thống có thể cần nhiều truy vấn ngày liên tiếp. Thực hiện từng ngày bằng một truy vấn độc lập có thể lặp lại việc tìm kiếm và đọc cùng các trang.

Nếu truy vấn là các khoảng thời gian liên tiếp hoặc không chồng lấn, có thể:

1. Sắp xếp các truy vấn theo thời điểm bắt đầu.
2. Duyệt các sự kiện theo start_time một lần.
3. Phân phối sự kiện cho các khoảng phù hợp bằng sweep line hoặc hai con trỏ.

Với các truy vấn khoảng chồng lấn, cần quản lý tập sự kiện đang hoạt động: thêm sự kiện khi start_time đi vào vùng quan tâm và loại bỏ khi end_time không còn giao với truy vấn. Một min-heap theo end_time có thể hỗ trợ loại bỏ nhanh sự kiện đã kết thúc; một cấu trúc khác lưu các sự kiện đang hoạt động để phát kết quả.

Với nhiều tiền tố gợi ý, có thể sắp xếp các tiền tố và duyệt trie hoặc từ điển theo nhóm để tái sử dụng phần đường đi chung. Nếu các tiền tố có chung “họp”, không nhất thiết phải bắt đầu tìm từ gốc cho từng tiền tố.

Xử lý theo lô có lợi khi số truy vấn đủ lớn và có thể trì hoãn trả kết quả. Nếu giao diện yêu cầu phản hồi ngay sau mỗi phím gõ, độ trễ của từng truy vấn và debounce có thể quan trọng hơn thông lượng tối đa.

## 9. Múi giờ, sự kiện lặp và các biên thời gian

Thời gian là dữ liệu có quy tắc riêng. Một sự kiện được tạo lúc 09:00 theo giờ địa phương không nên được diễn giải chỉ bằng chuỗi “09:00”, vì múi giờ và thay đổi giờ mùa hè có thể làm thời điểm UTC khác nhau.

Một thiết kế thường lưu:

- Thời điểm bắt đầu/kết thúc đã chuyển thành instant chuẩn, chẳng hạn timestamp UTC.
- Múi giờ IANA của lịch hoặc sự kiện để hiển thị lại đúng giờ địa phương.
- Quy tắc lặp (nếu có) cùng ngoại lệ và lần sửa riêng lẻ.

Với sự kiện lặp hằng tuần, không nhất thiết tạo trước mọi lần xuất hiện vô hạn. Có thể lưu quy tắc lặp và mở rộng các lần xuất hiện trong một khoảng thời gian truy vấn. Khi đó, chỉ mục thời gian thường lập trên các occurrence đã được mở rộng trong một cửa sổ hữu hạn, hoặc dùng một lớp truy vấn riêng cho quy tắc lặp.

Luôn xác định rõ khoảng thời gian truy vấn là [from,to), xử lý thời điểm bằng nhau, sự kiện kéo dài qua nửa đêm và sự kiện chạm biên. Nếu dùng thời gian nguyên có độ phân giải giây hoặc mili giây, hãy thống nhất độ chính xác trên toàn hệ thống.

## 10. Ví dụ lựa chọn theo nhu cầu

Giả sử một ứng dụng quản lý 500.000 sự kiện, mỗi ngày có 8.000 lần tạo/sửa/xóa. Người dùng thường:

- Mở sự kiện theo ID.
- Xem lịch tuần hoặc tháng.
- Tìm mọi sự kiện đang diễn ra tại một thời điểm.
- Nhận gợi ý tiêu đề khi gõ.
- Xem sự kiện tiếp theo cần tham gia.

Một thiết kế hợp lý có thể là:

- Bảng băm theo event_id cho thao tác mở và cập nhật.
- B+ tree theo (calendar_id,start_time,event_id) nếu dữ liệu nằm trong cơ sở dữ liệu và cần truy vấn tuần/tháng theo thứ tự.
- Interval tree nếu truy vấn chồng lấn hoặc sự kiện đang diễn ra có tần suất cao và số lượng lớn.
- Min-heap nếu có một worker cần liên tục lấy sự kiện sắp đến; nếu nhiều worker hoặc cần hủy thường xuyên, cân nhắc hàng đợi ưu tiên có khóa hoặc indexed heap.
- Trie cho gợi ý tiền tố khi tiêu đề được cập nhật thường xuyên; từ điển sắp xếp nếu dữ liệu ít thay đổi và cần tiết kiệm bộ nhớ.

Nếu hệ thống chỉ có vài nghìn sự kiện trong RAM, một vector đã sắp xếp theo start_time cùng bảng băm theo ID có thể đơn giản và đủ nhanh. Interval tree, trie hoặc heap chuyên biệt chỉ nên được thêm khi phép đo cho thấy truy vấn tương ứng là nút thắt.

| Nhu cầu chính | Lựa chọn gọn | Khi nào cần cấu trúc bổ sung |
|---|---|---|
| Tìm theo ID | Hash map | Khi cần duyệt theo thời gian, thêm chỉ mục có thứ tự |
| Bắt đầu trong khoảng | Sorted vector, balanced tree hoặc B+ tree | Chọn B+ tree khi dữ liệu lớn hoặc ở trên đĩa |
| Chồng lấn thời gian | Interval tree | Khi chỉ mục start_time phải quét quá nhiều sự kiện cũ |
| Sự kiện tiếp theo | Min-heap | Indexed heap nếu cần xóa/sửa tùy ý thường xuyên |
| Gợi ý tiền tố | Trie hoặc sorted dictionary | Trie khi cập nhật nhanh và phản hồi tiền tố thường xuyên |

## 11. Ghi nhớ

Lịch sự kiện kết hợp nhiều loại truy vấn nên thường cần nhiều chỉ mục chuyên biệt. Hash map tìm bản ghi theo ID; mảng/cây/B+ tree theo start_time phục vụ truy vấn bắt đầu trong khoảng; interval tree phục vụ truy vấn chồng lấn; min-heap lấy sự kiện tiếp theo; trie hoặc từ điển sắp xếp phục vụ gợi ý tiền tố.

Phải phân biệt “bắt đầu trong khoảng” với “giao với khoảng”: điều kiện thứ hai cần xét cả end_time. Phải thống nhất khoảng nửa mở, múi giờ và quy tắc sự kiện lặp. Khi cập nhật hoặc xóa một sự kiện, mọi chỉ mục phụ phải được đồng bộ theo một giao dịch hoặc giao thức nhất quán.

Không nên thêm mọi cấu trúc có thể dùng. Hãy đo workload, chọn chỉ mục phục vụ truy vấn quan trọng, tính chi phí cập nhật và bộ nhớ, rồi tối ưu theo số liệu thực tế.
