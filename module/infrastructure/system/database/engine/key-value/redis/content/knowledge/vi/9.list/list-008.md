# Độ phức tạp truy cập theo vị trí và dữ liệu lớn trong Redis List

## 1. Tại sao List dài có thể chậm dù Redis rất nhanh?

Redis là hệ thống dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams và List, thường được dùng cho cache, hàng đợi đơn giản, dữ liệu phiên và các cấu trúc có thời hạn TTL. Redis **List** là một dãy phần tử có thứ tự, có thể chứa các chuỗi byte và cho phép thêm hoặc lấy ở **hai đầu** rất hiệu quả. Nhưng List không phải mảng cho phép truy cập ngẫu nhiên mọi vị trí với cùng chi phí.

Ví dụ, hai lệnh sau đều trả về một phần tử nhưng có chi phí khác nhau khi List dài:

```redis
LINDEX activity:42 0
LINDEX activity:42 500000
```

Lệnh đầu đọc phần tử ở đầu List; lệnh sau phải định vị phần tử rất xa đầu (hoặc cuối). Khi dữ liệu tăng từ vài chục lên hàng triệu phần tử, thao tác theo vị trí giữa danh sách có thể trở thành nguyên nhân gây độ trễ. Lệnh `LRANGE key 0 -1` còn nguy hiểm ở khía cạnh khác: nó yêu cầu **trả toàn bộ nội dung** qua mạng.

Bài học tập trung vào cách Redis tổ chức List, độ phức tạp theo vị trí, hiệu quả của thao tác hai đầu, chi phí truy cập khối dữ liệu lớn và các quyết định thiết kế để ứng dụng Java dùng Redis ổn định.

**Sau bài học, bạn có thể:**

- Phân biệt chi phí `O(1)` gần hai đầu với `O(N)` khi truy cập sâu trong List.
- Giải thích các độ phức tạp quan trọng của `LINDEX`, `LSET`, `LRANGE`, `LINSERT`, `LREM`, `LTRIM` và lệnh thêm/lấy phần tử.
- Hiểu cấu trúc `quicklist` và các cụm phần tử `listpack` trong Redis hiện đại.
- Tránh chuyển List rất lớn thành một kết quả khổng lồ qua mạng hoặc thực hiện thao tác quét tuyến tính trên đường xử lý nóng.
- Biết khi nào nên chuyển mô hình sang Sorted Set, Streams, Hash hoặc chia dữ liệu theo nhiều khóa.

## 2. List được đánh chỉ số như thế nào?

Trong Redis List, phần tử được sắp theo thứ tự từ **trái (head)** sang **phải (tail)**. Chỉ số bắt đầu từ `0`; chỉ số âm đếm ngược từ phía cuối.

```text
                         LEFT (head)               RIGHT (tail)
Redis List:               [ A ][ B ][ C ][ D ][ E ]
Chỉ số từ trái:              0    1    2    3    4
Chỉ số âm từ phải:          -5   -4   -3   -2   -1
```

Ví dụ tự thực hành trên Redis thử nghiệm:

```redis
RPUSH lab:list:position A B C D E
LLEN lab:list:position
LINDEX lab:list:position 0
LINDEX lab:list:position -1
LINDEX lab:list:position 2
LRANGE lab:list:position 1 3
```

Kết quả dự kiến: `LLEN` trả `5`; `LINDEX 0` trả `A`, `LINDEX -1` trả `E`, `LINDEX 2` trả `C`; `LRANGE 1 3` trả `B C D`. Khoảng của `LRANGE` **bao gồm cả vị trí kết thúc**.

Hai điểm thường gây nhầm:

- `LPUSH key A B C` đẩy lần lượt từng phần tử về **đầu** nên thứ tự thu được là `C B A`. Ngược lại, `RPUSH key A B C` tạo thứ tự `A B C`.
- `LINDEX` với chỉ số ngoài phạm vi trả `nil`; `LSET` với chỉ số ngoài phạm vi báo lỗi, bởi nó phải cập nhật một phần tử đang có.

**Vị trí logic không phải địa chỉ mảng.** Redis phải xác định phần tử ở vị trí được yêu cầu bằng cách đi qua cấu trúc List; chi phí tùy vị trí và số phần tử.

## 3. Cấu trúc nội bộ: `quicklist` và `listpack`

Trong các phiên bản Redis hiện đại, List thường được biểu diễn dưới dạng **quicklist**: một chuỗi nút liên kết hai chiều, mỗi nút chứa một nhóm phần tử được mã hóa gọn, thường bằng **listpack** (các bản cũ dùng ziplist). Vì vậy nó không tương đương với một mảng các phần tử có địa chỉ cố định.

```text
Redis key: activity:42
           |
           v
         quicklist
           |
HEAD  [node 1] <--> [node 2] <--> [node 3]  TAIL
          |             |             |
      listpack       listpack       listpack
      [A B C]        [D E F]        [G H I]

Mỗi node quản lý một nhóm phần tử; kích thước nhóm
phụ thuộc dữ liệu, phiên bản và cấu hình Redis.
```

Cách tổ chức này tạo ra sự cân bằng:

- **Thêm/xóa ở hai đầu** thường chỉ liên quan đến nút đầu/cuối và một phần tử nằm gần mép nút, nhờ vậy rất hiệu quả.
- **Truy cập theo vị trí** cần đi tới đúng nút rồi tìm phần tử trong nhóm; Redis có thể bắt đầu từ đầu gần vị trí hơn, nhưng không có bảng chỉ số mảng để đến trực tiếp giữa List.
- **Đóng gói nhiều phần tử trong một node** giảm chi phí con trỏ và cấp phát cho dữ liệu nhỏ, đổi lại có thể phát sinh công việc di chuyển/giải mã phần tử.

Kiểm tra trên Redis đang dùng:

```redis
TYPE lab:list:position
OBJECT ENCODING lab:list:position
```

`TYPE` trả `list` nếu khóa là List; `OBJECT ENCODING` trên Redis hỗ trợ quicklist thường trả `quicklist`. Đây là **mã hóa nội bộ**, có thể thay đổi theo phiên bản và không nên trở thành giả định nghiệp vụ trong Java.

### Cấu hình kích thước node và nén

Trên các bản Redis hỗ trợ, người quản trị có thể quan sát:

```redis
CONFIG GET list-max-listpack-size
CONFIG GET list-compress-depth
```

`list-max-listpack-size` điều chỉnh mức đóng gói trong node: giá trị dương biểu thị giới hạn số phần tử, còn các giá trị âm được định nghĩa để biểu thị ngưỡng kích thước byte của node (ví dụ `-2` thường tương đương khoảng 8 KiB trong cấu hình hiện đại). `list-compress-depth` kiểm soát số lớp node ở hai đầu không bị nén khi bật nén node bên trong; `0` thường nghĩa là không nén. Giá trị mặc định và chi tiết mã hóa phụ thuộc phiên bản/deployment, vì vậy cần **đọc cấu hình thực tế**.

Tăng mức đóng gói có thể giảm overhead nhưng cũng làm thay đổi chi phí sửa một node, truy cập theo vị trí hoặc giải nén. Đừng chỉnh các tham số chỉ dựa trên cảm giác rằng nhiều phần tử trong một node sẽ nhanh hơn; cần đo workload và độ trễ trước/sau.

## 4. Bảng độ phức tạp các lệnh List

Ký hiệu: `N` là độ dài List hoặc số phần tử phải duyệt (tùy lệnh), `S` là quãng cần đi để đến phần tử bắt đầu, `M` là số phần tử được trả/xóa. Các biểu thức bên dưới phản ánh mô hình được Redis công bố và xu hướng thực hành; chi phí thực tế còn gồm kích thước value, băng thông, nén và cấp phát bộ nhớ.

| Lệnh | Độ phức tạp điển hình | Ý nghĩa khi List rất dài |
| --- | --- | --- |
| `LLEN key` | `O(1)` | Độ dài được theo dõi sẵn; không cần đếm từng phần tử. |
| `LPUSH`, `RPUSH` một phần tử | `O(1)` | Thêm ở đầu/cuối; thêm `M` phần tử có chi phí tỷ lệ với `M`. |
| `LPOP`, `RPOP` một phần tử | `O(1)` | Lấy/xóa ở đầu/cuối. Dạng có `count` phải xử lý số phần tử lấy ra. |
| `LINDEX key index` | `O(N)` theo số phần tử cần đi tới vị trí | Đầu/cuối rất rẻ; giữa List dài có thể tốn công việc tuyến tính. |
| `LSET key index value` | `O(N)` theo số phần tử phải đi tới | Cập nhật giữa List cần định vị trước; không giống gán vào mảng. |
| `LRANGE key start stop` | `O(S+M)` | Tốn chi phí định vị ban đầu và trả `M` giá trị; `0 -1` trả toàn bộ List. |
| `LTRIM key start stop` | `O(M)` với `M` là số phần tử bị loại bỏ | Giữ lại đoạn cần thiết, chi phí có thể lớn khi bỏ nhiều phần tử. |
| `LINSERT key BEFORE/AFTER pivot value` | `O(N)` | Phải tìm pivot; không phù hợp chèn liên tục giữa List khổng lồ. |
| `LREM key count value` | Tuyến tính theo phần danh sách phải kiểm tra | Có thể quét rất nhiều phần tử để tìm/xóa giá trị; đặc biệt đắt ở List dài. |
| `LPOS key element` | `O(N)` | Tìm theo nội dung bằng cách quét; không có chỉ mục value toàn cục. |
| `LMOVE source dest LEFT/RIGHT LEFT/RIGHT` | Thao tác ở đầu/cuối, thường `O(1)` | Phù hợp chuyển một phần tử giữa hai đầu danh sách; vẫn cần xét điều kiện Cluster/ACL. |

**`O(1)` là độ phức tạp theo số phần tử trong List**, không có nghĩa độ trễ mạng bằng 0 hay mọi value có kích thước khác nhau đều có cùng chi phí. Với giá trị hàng megabyte, chỉ việc truyền và sao chép payload cũng có thể tốn nhiều thời gian.

### Tại sao `LINDEX` ở đầu và cuối lại rẻ?

Vì quicklist là chuỗi liên kết hai chiều, Redis có thể đi từ phía gần chỉ số cần lấy. Với List 1.000.000 phần tử, những truy cập `LINDEX key 0`, `LINDEX key 1`, `LINDEX key -1` thường cần ít bước hơn rất nhiều so với `LINDEX key 500000`.

```text
List dài N phần tử:

0 ----------- 250000 ---------- 500000 ---------- 750000 ---------- N-1
^                              ^                                 ^
gần đầu                        giữa                              gần cuối

Ít bước duyệt           cần định vị sâu                       ít bước duyệt
```

Đọc ngay sát hai đầu có thể gần `O(1)` trong thực tế; về trường hợp tổng quát, `LINDEX` vẫn được mô tả là `O(N)`. Không diễn giải `LINDEX key -1` như `LPOP`: `LINDEX` **chỉ đọc**, còn `LPOP` xóa phần tử.

## 5. `LINDEX`, `LSET` và giá phải trả khi truy cập giữa danh sách

Giả sử một List lưu lịch sử thao tác theo thứ tự mới nhất ở đầu:

```redis
LPUSH lab:history "event-3" "event-2" "event-1"
LINDEX lab:history 0
LINDEX lab:history -1
LSET lab:history 1 "event-updated"
LRANGE lab:history 0 -1
```

Kết quả phụ thuộc thứ tự `LPUSH` đã nêu. Tuy nhiên, chi phí quan trọng nhất ở đây là **vị trí được yêu cầu**: sửa một phần tử giữa một danh sách dài phải tìm đúng vị trí trước khi thay.

Nếu dữ liệu có khóa định danh như `eventId` và ứng dụng thường xuyên cần sửa sự kiện bất kỳ, List đơn thuần là lựa chọn khó tối ưu: ta thường phải biết chỉ số hiện tại rồi chạy `LSET`, trong khi chỉ số còn có thể thay đổi khi nhiều producer thêm phần tử ở đầu. Có thể cân nhắc:

- **Hash**: ánh xạ `eventId -> payload`, thuận tiện đọc/cập nhật trực tiếp theo ID.
- **Sorted Set**: chứa ID với `score` thời gian/thứ tự, thuận tiện truy vấn theo điểm số và phân trang.
- **Streams**: phù hợp luồng sự kiện tăng dần, các ID có thứ tự và consumer group khi cần tiến trình xử lý đáng tin cậy.
- **List chỉ lưu ID**: phần nội dung để ở Hash hoặc khóa String riêng, kết hợp cấu trúc thứ tự được chọn đúng theo nhu cầu.

Không nhất thiết chuyển mọi List sang kiểu khác: nếu ứng dụng chủ yếu `LPUSH` và `RPOP`/đọc phần đầu thì List vẫn rất phù hợp.

## 6. `LRANGE`: chi phí định vị và kích thước phản hồi

Cú pháp:

```redis
LRANGE key start stop
```

Chi phí `O(S+M)` bao gồm:

1. **`S`**: công việc đi từ đầu hoặc cuối để tìm vị trí bắt đầu.
2. **`M`**: số phần tử được đọc và trả về cho client.

Với List dài, hai kiểu truy vấn sau rất khác nhau:

```redis
LRANGE activity:42 0 49
LRANGE activity:42 500000 500049
```

Cả hai cùng trả tối đa 50 phần tử, nhưng truy vấn thứ hai có thể tốn nhiều công việc để đến đúng vị trí bắt đầu. Nếu ứng dụng lặp nhiều lần lấy các trang ở offset rất lớn, tổng chi phí có thể tăng đáng kể.

### Tránh `LRANGE key 0 -1` trên List lớn

```redis
LRANGE activity:42 0 -1
```

Lệnh này yêu cầu **mọi phần tử** của List. Nếu có 1.000.000 phần tử với trung bình 200 byte payload, riêng phần nội dung thô đã xấp xỉ 200 MB, chưa tính framing RESP, bộ nhớ phản hồi, overhead đối tượng client, truyền mạng và giải mã trong Java.

Tác động có thể gồm:

- Một lệnh chiếm nhiều thời gian xử lý trên Redis, khiến độ trễ của các request khác tăng.
- Kết quả lớn tạo áp lực băng thông và output buffer; phía Java có thể cấp phát nhiều String, byte array hoặc đối tượng cùng lúc.
- Nếu dùng nhiều request đồng thời, bộ nhớ và số kết nối bận có thể tăng nhanh.

Thay vào đó, giới hạn số phần tử mỗi lần đọc khi List **đủ nhỏ và chỉ cần các trang đầu**:

```redis
LRANGE activity:42 0 49
LRANGE activity:42 50 99
```

Nhưng **phân trang bằng offset không biến List thành cơ sở dữ liệu có chỉ mục ngẫu nhiên**. Truy vấn trang 10.000 vẫn có thể tốn công việc tuyến tính để xác định offset. Nếu cần phân trang sâu, tìm theo thời gian, nhảy đến ID hoặc duyệt lịch sử dài có cursor ổn định, hãy cân nhắc Sorted Set hoặc Streams.

### Chỉ số âm và khoảng trống

```redis
LRANGE lab:history -3 -1
LRANGE lab:history 100 200
```

Lệnh đầu yêu cầu ba phần tử cuối (nếu đủ phần tử), thường định vị gần tail; lệnh sau trả mảng rỗng khi `start` vượt độ dài List. Đầu ra `LRANGE` là một danh sách phần tử, không phải `nil` giống `LINDEX` khi không có phần tử tại vị trí.

## 7. `LTRIM`, `LREM` và giới hạn List

### Giữ cửa sổ các phần tử mới nhất

Một mẫu cache lịch sử thường gặp: thêm sự kiện mới ở bên trái và chỉ giữ tối đa 100 phần tử gần nhất:

```redis
LPUSH lab:recent "event-new"
LTRIM lab:recent 0 99
LLEN lab:recent
```

`LTRIM key 0 99` giữ các vị trí từ 0 đến 99 và loại phần còn lại. Nếu mỗi lần chỉ thêm một phần tử và List đã giữ gần 100 phần tử, số phần tử phải bỏ trong mỗi lần thường rất nhỏ. Tuy nhiên:

- `LTRIM` có độ phức tạp theo **số phần tử bị xóa**, nên lần đầu cắt một List hàng triệu phần tử có thể tốn nhiều công việc.
- `LPUSH` và `LTRIM` là **hai lệnh riêng** nếu gửi tuần tự thông thường. Một client khác có thể quan sát chiều dài tạm thời vượt 100, hoặc một lỗi giữa hai lệnh khiến danh sách không được cắt.
- Nếu cần coi thêm và cắt là một thao tác logic nguyên tử với các client khác, cân nhắc `MULTI`/`EXEC` hoặc Lua script được thiết kế và kiểm thử phù hợp.

Ví dụ giao dịch:

```redis
MULTI
LPUSH lab:recent "event-atomic"
LTRIM lab:recent 0 99
EXEC
```

Hai lệnh trong transaction được thực thi liên tiếp, không bị các lệnh từ client khác xen vào. Điều này giúp giữ tính nhất quán về việc thêm/cắt trong cùng một lần xử lý, nhưng không thay thế thiết kế retry, xử lý lỗi và độ bền của dữ liệu.

### `LREM`: xóa theo nội dung có thể phải quét

```redis
LREM lab:recent 1 "event-new"
```

`LREM` phải tìm giá trị cần xóa trong List. Nếu giá trị nằm sâu hoặc không tồn tại, Redis có thể phải duyệt qua rất nhiều phần tử. Khi nhiều consumer thường xuyên xóa job theo ID giữa một List đang phình to, đây là dấu hiệu cần xem lại cấu trúc dữ liệu hoặc dùng mô hình có chỉ mục/trạng thái xử lý riêng.

**Giới hạn dung lượng bằng chính sách ứng dụng:** Redis List không có một tùy chọn `MAXLEN` tự động cho mọi lần `LPUSH` như tùy chọn của Redis Streams. Phải xác định chiến lược cắt, thời gian giữ dữ liệu hoặc phân đoạn khóa phù hợp; gắn TTL cho khóa List sẽ hết hạn **toàn bộ List**, không tự làm biến mất từng phần tử theo thời gian.

## 8. Kích thước phần tử, big key và chi phí bộ nhớ

Độ dài `LLEN` chỉ là một phần câu chuyện. Hai List cùng 100.000 phần tử có thể có mức sử dụng bộ nhớ chênh lệch rất lớn nếu kích thước value khác nhau.

| Kịch bản | Payload thô ước tính | Rủi ro |
| --- | --- | --- |
| 100.000 phần tử x 20 byte | Khoảng 2 MB | Có thể ổn, nhưng quét và trả toàn bộ vẫn tốn công việc. |
| 100.000 phần tử x 1 KiB | Khoảng 100 MiB | Phản hồi `LRANGE 0 -1` lớn, áp lực băng thông/heap. |
| 1.000.000 phần tử x 1 KiB | Khoảng 1 GiB | Một key rất lớn, rủi ro sao lưu, replication và các lệnh quét sâu. |

Các số trên chỉ là payload. **Bộ nhớ Redis thực tế** còn gồm tên khóa, metadata Redis object, các node quicklist/listpack, phân bổ bộ nhớ và phần vận hành khác. Nén node có thể làm giảm một phần dung lượng nhưng tăng chi phí CPU khi truy cập dữ liệu phải giải nén. Giá trị nhị phân có độ dài lớn còn gây chi phí sao chép và truyền mạng cho một thao tác chỉ cần một phần tử.

Kiểm tra:

```redis
LLEN lab:recent
OBJECT ENCODING lab:recent
MEMORY USAGE lab:recent SAMPLES 0
INFO memory
```

`MEMORY USAGE` trả số byte ước tính cho khóa và giá trị cùng overhead liên quan, hoặc `nil` khi khóa không tồn tại. `SAMPLES 0` yêu cầu đo dựa trên toàn bộ các phần tử lồng nhau theo cách Redis hỗ trợ, nhưng có thể tăng chi phí quan sát; tránh chạy quá thường xuyên trên big key production. `INFO memory` phản ánh số liệu cấp server, không thể coi chênh lệch RSS là chi phí chính xác của riêng List.

### Khi List trở thành hot key

Trong Redis Cluster, **một tên khóa** được gán vào một hash slot do một primary quản lý. Việc một List có hàng triệu phần tử không tự phân tán những phần tử của nó sang nhiều primary. Nếu mọi request cùng `LPUSH` hoặc `LRANGE` trên một List, primary đó có thể chịu tải rất cao, kể cả khi toàn cluster còn nhiều tài nguyên.

Nếu nghiệp vụ cho phép, có thể chia theo:

- **Chủ thể:** `events:user:42`, `events:user:43`.
- **Khoảng thời gian:** `events:2026-11`, `events:2026-12`.
- **Nhóm công việc:** `queue:emails:0`, `queue:emails:1`, có bộ định tuyến và worker tương ứng.

Phân đoạn chỉ có lợi khi logic đọc/ghi, TTL, thứ tự và sự nhất quán giữa các đoạn được thiết kế rõ ràng. Không chia ngẫu nhiên một hàng đợi cần thứ tự toàn cục nếu ứng dụng không thể chấp nhận thay đổi thứ tự xử lý.

## 9. List là cấu trúc phù hợp cho stack/queue hai đầu

Các thao tác thêm/lấy ở hai đầu là thế mạnh của Redis List.

| Mô hình | Producer | Consumer | Thứ tự tiêu thụ |
| --- | --- | --- | --- |
| Stack LIFO | `LPUSH key item` | `LPOP key` | Vào sau ra trước. |
| Queue FIFO | `LPUSH key item` | `RPOP key` | Vào trước ra trước. |
| Queue FIFO khác | `RPUSH key item` | `LPOP key` | Vào trước ra trước. |
| Chuyển giữa hai List | `LMOVE src dst RIGHT LEFT` | Xem chính sách bên nhận | Di chuyển phần tử giữa hai key trong một lệnh, cần lưu ý slot khi dùng Cluster. |

```redis
RPUSH lab:queue "job-1" "job-2" "job-3"
LPOP lab:queue
LPOP lab:queue
```

Kết quả lần lượt là `job-1` rồi `job-2`. Độ dài List lớn không khiến việc lấy một phần tử ở đầu có chi phí truy cập giống đọc phần tử ở giữa.

Với consumer cần chờ có dữ liệu, các lệnh chặn như `BLPOP`/`BRPOP` giúp giảm việc polling liên tục; nhưng quản lý kết nối chờ, timeout và phân phối nhiều consumer vẫn cần thiết kế cụ thể.

**Giới hạn:** khi một consumer dùng `LPOP` và nhận được job, job đã bị xóa khỏi List. Nếu consumer bị lỗi trước khi xử lý thành công, job có thể bị mất. Có thể dùng danh sách xử lý trung gian và `LMOVE`/`BLMOVE`, nhưng việc xác nhận bằng `LREM` có thể phải quét tuyến tính; cần xử lý retry, job trùng và job bị kẹt. Khi cần **consumer groups, pending entries và acknowledgement**, Redis Streams thường phù hợp hơn List đơn giản.

## 10. Khi nào không nên chọn List?

| Truy vấn hoặc nhu cầu nghiệp vụ | Điểm yếu của List | Cấu trúc nên cân nhắc |
| --- | --- | --- |
| Tìm mục bằng ID bất kỳ | `LPOS` phải quét; List không có chỉ mục ID trực tiếp. | Hash chứa `ID -> payload`. |
| Sửa phần tử ở vị trí giữa thường xuyên | `LSET` cần định vị tuyến tính; chỉ số có thể đổi khi chèn/xóa. | Hash hoặc mô hình dữ liệu riêng cho thuộc tính cần cập nhật. |
| Phân trang sâu theo thời gian, chuyển tới timestamp | Offset của `LRANGE` sâu có thể đắt. | Sorted Set với score timestamp hoặc Streams. |
| Xếp hạng theo điểm số | List chỉ sắp theo vị trí hiện tại. | Sorted Set. |
| Hàng đợi đáng tin cậy có ack/retry | `LPOP` xóa ngay; tự quản lý trạng thái khó. | Streams và consumer group, hoặc queue chuyên dụng. |
| Dữ liệu quá lớn cho một hash slot | Toàn List nằm trong một key trên một primary. | Chia key theo chủ thể/thời gian/shard có chủ đích. |
| Mỗi phần tử cần TTL độc lập | TTL của key List áp dụng cho cả List. | Các key riêng hoặc cấu trúc có cơ chế theo dõi hạn riêng. |

Một quy tắc thực dụng: **nếu hầu hết request tác động vào đầu hoặc cuối danh sách, List đáng cân nhắc**. Nếu request thường xuyên tìm, sửa, xóa hoặc phân trang sâu theo một tiêu chí khác vị trí đầu/cuối, nên mô hình hóa truy vấn trước rồi mới chọn kiểu Redis.

## 11. Đo và chẩn đoán List lớn trên Redis

### Kiểm tra kích thước và loại truy cập

Trên một môi trường thử nghiệm có quyền phù hợp:

```redis
TYPE lab:list:position
LLEN lab:list:position
OBJECT ENCODING lab:list:position
MEMORY USAGE lab:list:position
INFO commandstats
INFO memory
```

`INFO commandstats` cung cấp số lượt gọi và tổng thời gian xử lý theo từng lệnh ở phạm vi server (tùy phiên bản). Nó không cho biết riêng `LINDEX key 0` hay `LINDEX key 500000` đắt bao nhiêu; cần thêm giám sát độ trễ ở client, phân tích workload và thử nghiệm trên dữ liệu tương đương.

### Lập bài đo có kiểm soát

Để so sánh truy cập đầu và giữa List, hãy tạo dữ liệu ở môi trường thử nghiệm với số phần tử gần workload thật, **giữ nguyên kích thước phần tử**, rồi đo riêng các truy vấn:

```redis
LINDEX lab:large:list 0
LINDEX lab:large:list -1
LINDEX lab:large:list 1000
LINDEX lab:large:list 100000
LRANGE lab:large:list 0 49
LRANGE lab:large:list 100000 100049
```

Các lệnh trên chỉ minh họa cho một List **đã được tạo trước** đủ dài. Không dùng chúng trên dữ liệu sản xuất chưa được kiểm tra kích thước. Muốn đo chính xác, dùng nhiều lần lặp và công cụ benchmark/monitoring phù hợp, ghi lại độ dài, kích thước value, mã hóa, phiên bản Redis, CPU, độ trễ mạng và tải đồng thời.

Điểm cần rút ra từ kết quả thử nghiệm:

1. `LLEN` không phụ thuộc tuyến tính vào số phần tử.
2. `LINDEX` ở hai đầu thường ổn định hơn khi List lớn; truy cập sâu có xu hướng tăng chi phí.
3. `LRANGE` chịu ảnh hưởng của **cả offset bắt đầu lẫn số lượng/value trả về**; giới hạn 50 phần tử không khiến offset sâu trở thành miễn phí.
4. `MEMORY USAGE` phản ánh bộ nhớ gắn với một key, trong khi sử dụng RAM tổng thể còn chịu ảnh hưởng của allocator và các thành phần khác.
5. Nếu CPU và độ trễ tăng khi xử lý big key, thay đổi mô hình dữ liệu thường hiệu quả hơn tối ưu riêng một câu lệnh.

### Chậm do List, mạng hay phía Java?

Một request đọc 100.000 phần tử có thể tốn thời gian ở nhiều khâu:

```text
Java request
   |
   v
Redis tìm vị trí -> Redis xây phản hồi -> truyền qua mạng
   |                                   |
   v                                   v
Thời gian trên server                 Java decode / heap / GC
   \___________________________________/
                    |
            Độ trễ end-to-end
```

Đối chiếu số liệu server với đo end-to-end của client. Nếu Redis chỉ mất ít thời gian nhưng Java chậm hoặc GC tăng, vấn đề có thể nằm ở lượng dữ liệu nhận về và cách ứng dụng xử lý thay vì bản thân `LINDEX`. Ngược lại, khi offset sâu hoặc thao tác quét lớn làm chậm nhiều request, cần xem lại truy vấn và cấu trúc dữ liệu.

## 12. Ví dụ Java với Lettuce: đọc có giới hạn

Ví dụ sau thao tác trên Redis thử nghiệm, dùng Lettuce đồng bộ. Dữ liệu được thêm ở bên trái nên những mục mới nhất nằm ở đầu; ứng dụng đọc tối đa 20 phần tử đầu, tránh yêu cầu toàn bộ List.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class RecentEventsListExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:events:user:42";

            redis.lpush(key, "event-001", "event-002", "event-003");

            Long length = redis.llen(key);    // Không duyệt tất cả phần tử.
            String newest = redis.lindex(key, 0);
            List<String> firstPage = redis.lrange(key, 0, 19);

            System.out.println("length=" + length);
            System.out.println("head=" + newest);
            System.out.println("firstPageSize=" + firstPage.size());
        } finally {
            client.shutdown();
        }
    }
}
```

Đoạn mã minh họa API; khi dùng thật cần cấu hình TLS, xác thực, quản lý vòng đời client/connection pool, timeout và xử lý lỗi. Với Redis Cluster, client cần hỗ trợ định tuyến hash slot và biết rằng một key List nằm tại một slot. `List<String>` ở phía Java là một tập hợp dữ liệu sau khi tải về, **không** làm biến đổi Redis List thành cấu trúc truy cập ngẫu nhiên `O(1)` ở máy chủ.

Với giao diện cuộn lịch sử nhiều trang, tránh triển khai tải mọi phần tử rồi phân trang trên Java. Nếu dữ liệu dài và cần truy vấn theo thời gian, ưu tiên cấu trúc có chỉ mục tương thích như Sorted Set hoặc Streams ngay từ thiết kế.

## 13. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân hoặc hiểu lầm | Hướng xử lý |
| --- | --- | --- |
| `LINDEX key 0` nhanh nhưng `LINDEX key 500000` chậm. | List không có truy cập ngẫu nhiên `O(1)`; phải định vị sâu. | Dùng cấu trúc tra cứu theo ID hoặc thay truy vấn. |
| `LRANGE key 0 -1` làm tăng latency và memory của Java. | Phản hồi quá lớn, truyền và giải mã nhiều phần tử. | Giới hạn số phần tử, tránh đọc toàn bộ big key. |
| Trang 1 nhanh, trang 10.000 chậm dù mỗi trang 50 phần tử. | Offset lớn vẫn có chi phí định vị `S`. | Cân nhắc truy vấn theo score/ID bằng Sorted Set hoặc Streams. |
| `LLEN` rất nhanh nên cho rằng `LINDEX` cũng luôn nhanh. | Độ dài được giữ sẵn, còn truy cập theo chỉ số phải duyệt. | Chọn và đo lệnh theo đặc trưng truy vấn thật. |
| `LREM` xóa job rất chậm. | Phải quét List để tìm giá trị, có thể ở rất sâu. | Dùng cấu trúc quản lý job có chỉ mục/ack phù hợp. |
| `LTRIM` bất ngờ gây tốn CPU. | Đang loại bỏ rất nhiều phần tử trong một lần. | Duy trì giới hạn liên tục, chia việc cleanup khi cần. |
| `LRANGE` trả mảng rỗng, `LINDEX` trả `nil`. | Hai lệnh có kiểu kết quả khác nhau khi vượt phạm vi. | Xử lý đúng kiểu trả về trong client Java. |
| List không còn dữ liệu sau khi hết TTL. | TTL đặt cho **toàn key List**, không cho từng phần tử. | Xác định chiến lược hạn theo key/đoạn, hoặc dùng các key riêng. |
| Redis Cluster vẫn chậm dù có nhiều node. | Một big/hot List thuộc một hash slot và primary. | Phân chia theo subject/partition với quy tắc thứ tự rõ ràng. |
| Worker lấy job bằng `LPOP` rồi crash làm mất job. | Phần tử đã bị xóa trước khi xử lý thành công. | Cân nhắc Streams/ack hoặc thiết kế pending/retry. |

## 14. Bài thực hành và câu hỏi tự đánh giá

### Bài A — Đo khác biệt giữa hai đầu và giữa List

Trên Redis thử nghiệm, tạo một List đủ dài với các value có kích thước gần nhau. Dự đoán rồi đo thời gian của `LINDEX 0`, `LINDEX -1`, `LINDEX N/2`. Giải thích vì sao thời gian không tỷ lệ trực tiếp 1:1 với `N`, dù thao tác giữa List vẫn có xu hướng tuyến tính.

### Bài B — So sánh hai trang có cùng kích thước

Với List giả định 200.000 phần tử:

```redis
LRANGE lab:large:list 0 49
LRANGE lab:large:list 100000 100049
```

Trả lời hai phần của chi phí `O(S+M)`. Nếu mỗi phần tử có payload 2 KiB thay vì 20 byte, yếu tố nào khác tăng lên dù `S` và `M` không đổi?

### Bài C — Thiết kế danh sách 100 sự kiện gần nhất

Dùng `LPUSH` và `LTRIM 0 99` để giữ tối đa 100 phần tử. Giải thích khác biệt khi gửi hai lệnh rời rạc với việc gói vào `MULTI`/`EXEC`; nêu hành vi khi ứng dụng lỗi sau `LPUSH` nhưng trước `LTRIM`.

### Bài D — Chọn lại cấu trúc dữ liệu

Hệ thống giữ 5 triệu bản ghi hoạt động và cần:

- Xem 30 bản ghi mới nhất.
- Tìm bản ghi theo ID.
- Phân trang tới một mốc thời gian bất kỳ.
- Cho nhiều consumer xử lý bản ghi và ghi nhận trạng thái đã xử lý.

Hãy xác định phần nào List phù hợp, phần nào nên dùng Hash, Sorted Set hoặc Streams. Giải thích yêu cầu về thứ tự toàn cục, hash slot trên Cluster và khả năng xóa/TTL của dữ liệu.

### Câu hỏi ôn tập

1. Vì sao `LLEN` là `O(1)` nhưng `LINDEX` được mô tả tổng quát là `O(N)`?
2. Với List dài, `LINDEX key -1` khác gì `RPOP key`?
3. Hai thành phần `S` và `M` trong `LRANGE O(S+M)` tương ứng với gì?
4. Vì sao `LRANGE 0 -1` nguy hiểm khi value lớn ngay cả khi server có nhiều RAM?
5. `LTRIM` có chi phí phụ thuộc số phần tử giữ lại hay số phần tử bị loại bỏ?
6. Vì sao không nên dùng `LREM` như cơ chế xác nhận job cho List vô hạn?
7. `quicklist` và `listpack` giúp cân bằng những đặc tính nào?
8. Vì sao một List rất lớn không tự được chia trên nhiều node Redis Cluster?
9. Trong trường hợp phân trang sâu và tìm theo timestamp, bạn chọn cấu trúc nào thay cho List?
10. Sự khác nhau giữa một lệnh Redis có độ phức tạp tốt và độ trễ end-to-end tốt là gì?

## 15. Ghi nhớ

Redis List nổi bật ở các thao tác **thêm và lấy ở hai đầu**, thường có chi phí `O(1)` cho một phần tử. Truy cập theo vị trí như `LINDEX` và `LSET` có thể cần duyệt tuyến tính; `LRANGE` có chi phí theo cả quãng định vị lẫn số phần tử được trả. Cấu trúc quicklist kết hợp các nhóm listpack hỗ trợ hiệu quả bộ nhớ, nhưng không biến List thành mảng truy cập ngẫu nhiên.

Với dữ liệu lớn, hãy tránh `LRANGE 0 -1`, giới hạn kích thước phản hồi, không dùng offset sâu trên đường request nóng, đặt giới hạn chiều dài List khi thích hợp và giám sát kích thước key cùng độ trễ server/client. Nếu nhu cầu chủ yếu là tìm theo ID, phân trang theo thời gian hoặc hàng đợi có xác nhận và retry, hãy chọn Hash, Sorted Set hoặc Streams theo đúng truy vấn và yêu cầu của hệ thống Java.
