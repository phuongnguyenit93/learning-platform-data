# LRANGE, LINDEX, LLEN và LSET trong Redis List

Redis **List** là cấu trúc dữ liệu lưu một dãy phần tử **có thứ tự**, cho phép phần tử trùng nhau và hỗ trợ thêm, lấy hoặc loại bỏ phần tử ở hai đầu. Trong các hệ thống sử dụng Redis làm cache, hàng đợi đơn giản, danh sách công việc hay bộ đệm sự kiện, ứng dụng thường cần **xem một đoạn**, **đọc một vị trí**, **đếm số phần tử** hoặc **sửa một phần tử đã có**. Bốn lệnh tương ứng là **`LRANGE`, `LINDEX`, `LLEN` và `LSET`**.

Trong chương **List** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bài học này đặt các lệnh trong bối cảnh thiết kế dữ liệu, TTL, Java client và chẩn đoán hiệu năng. Mỗi lệnh Redis thực thi nguyên tử theo phạm vi lệnh, nhưng **đọc độ dài rồi đọc/sửa theo chỉ số bằng nhiều lệnh riêng** vẫn có thể chịu tác động của các client ghi đồng thời.

**Sau bài học, bạn có thể:**

1. Phân biệt `LRANGE` (đọc đoạn), `LINDEX` (đọc một vị trí), `LLEN` (đếm) và `LSET` (thay phần tử).
2. Tính chỉ số bắt đầu từ 0, xử lý chỉ số âm và hiểu rằng `stop` của `LRANGE` là **bao gồm**.
3. Dự đoán kết quả khi List rỗng, key không tồn tại, chỉ số vượt biên hoặc key sai kiểu dữ liệu.
4. Chọn lệnh phù hợp với List lớn và tránh phân trang/ghi theo chỉ số không an toàn khi nhiều client thay đổi List.
5. Thực hành bằng `redis-cli` và sử dụng các API tương ứng trong Spring Data Redis.

## 1. Redis List lưu phần tử theo thứ tự nào?

Một List có dạng:

```text
Key: lab:list:colors
Vị trí từ đầu:      0        1         2        3        4
Phần tử:         "red"   "green"   "blue"   "yellow"  "black"
Chỉ số từ cuối:    -5       -4        -3       -2       -1
```

**Đầu List** ở phía chỉ số `0`; **cuối List** ở phía chỉ số `-1`. Thứ tự này quan trọng khi sử dụng các lệnh:

- `LPUSH key a b`: đưa các phần tử vào **đầu** List, theo quy tắc phần tử được đưa vào sau nằm gần đầu hơn.
- `RPUSH key a b`: đưa các phần tử vào **cuối** List, giữ thứ tự đối số khi nối thêm vào đuôi.
- `LPOP` và `RPOP`: lấy và **xóa** phần tử ở hai đầu.
- `LRANGE` và `LINDEX`: chỉ **đọc**, không tiêu thụ phần tử.
- `LSET`: thay giá trị tại một vị trí, **không chèn** và **không xóa** phần tử.

Tạo List cố định cho ví dụ trong bài:

```bash
redis-cli DEL lab:list:colors
redis-cli RPUSH lab:list:colors red green blue yellow black
redis-cli LRANGE lab:list:colors 0 -1
```

List lúc này chứa đúng năm phần tử theo thứ tự `red`, `green`, `blue`, `yellow`, `black`. Lệnh `RPUSH` trả số phần tử sau khi thêm, ở đây là `5`; `DEL` trước đó giúp kết quả có thể tái lập trên một instance lab.

### 1.1. Phân biệt LPUSH và RPUSH

```bash
redis-cli DEL lab:list:push
redis-cli LPUSH lab:list:push A B C
redis-cli LRANGE lab:list:push 0 -1
```

Kết quả theo thứ tự từ đầu đến cuối là `C, B, A`, **không** phải `A, B, C`. Nếu thay bằng `RPUSH lab:list:push A B C`, thứ tự từ đầu đến cuối là `A, B, C`.

Tất cả phần tử trong Redis List được lưu dưới dạng chuỗi byte. Một phần tử có thể là chuỗi rỗng, số biểu diễn bằng chữ, JSON hoặc dữ liệu nhị phân tùy serializer của client; Redis không mặc định biến List thành mảng object Java.

## 2. Quy tắc chỉ số: 0, số âm và biên

Các lệnh trong bài sử dụng chỉ số nguyên có dấu:

| Chỉ số | Ý nghĩa với List năm phần tử |
| --- | --- |
| `0` | Phần tử đầu: `red` |
| `1` | Phần tử thứ hai: `green` |
| `4` | Phần tử cuối: `black` |
| `-1` | Phần tử cuối: `black` |
| `-2` | Phần tử kế cuối: `yellow` |
| `-5` | Phần tử đầu: `red` |
| `5` hoặc `-6` | Vượt biên với List này |

Với độ dài `n > 0`, chỉ số âm `-k` tương ứng vị trí `n-k` khi nó nằm trong phạm vi hợp lệ. Nhưng cách xử lý **chỉ số vượt biên** còn phụ thuộc lệnh:

- `LINDEX`: trả Null Reply khi vị trí không tồn tại.
- `LSET`: trả lỗi khi vị trí không tồn tại.
- `LRANGE`: có quy tắc điều chỉnh biên để trả đoạn hợp lệ hoặc mảng rỗng.

Không nên suy ra rằng các lệnh này sẽ tự mở rộng List nếu chỉ số lớn hơn độ dài.

## 3. LRANGE: đọc một đoạn List

Cú pháp:

```text
LRANGE key start stop
```

`LRANGE` trả về các phần tử từ vị trí `start` tới vị trí `stop` **bao gồm cả stop**; kết quả là một dãy theo thứ tự của List và **không** xóa phần tử. Đây là điểm khác với nhiều API Java dùng khoảng nửa mở `[start, end)`.

### 3.1. Ví dụ cơ bản

Với `lab:list:colors` có năm phần tử:

```bash
redis-cli LRANGE lab:list:colors 0 2
redis-cli LRANGE lab:list:colors 1 3
redis-cli LRANGE lab:list:colors 0 -1
redis-cli LRANGE lab:list:colors -3 -1
redis-cli LRANGE lab:list:colors -2 -2
```

| Lệnh | Kết quả theo thứ tự | Giải thích |
| --- | --- | --- |
| `LRANGE k 0 2` | `red, green, blue` | Ba phần tử, vì stop=2 được **bao gồm** |
| `LRANGE k 1 3` | `green, blue, yellow` | Bắt đầu từ phần tử thứ hai |
| `LRANGE k 0 -1` | Cả năm phần tử | Từ đầu đến cuối |
| `LRANGE k -3 -1` | `blue, yellow, black` | Ba phần tử cuối |
| `LRANGE k -2 -2` | `yellow` | Một vị trí, dùng chỉ số âm |

Trong bảng, `k` là viết tắt của khóa `lab:list:colors`. Ví dụ để lấy đúng `n` phần tử kể từ chỉ số `start`, dùng:

```text
LRANGE key start (start + n - 1)
```

Chẳng hạn `LRANGE key 10 19` lấy tối đa **10 phần tử**, không phải 9. Khi dùng tham số trang từ ứng dụng, cần chuyển từ `pageSize` sang `stop = start + pageSize - 1`.

### 3.2. Start/stop vượt biên

Redis điều chỉnh các biên của `LRANGE` theo quy tắc của lệnh: phần vị trí nằm ngoài phạm vi không tạo lỗi chỉ vì vượt giới hạn List.

```bash
redis-cli LRANGE lab:list:colors 2 99
redis-cli LRANGE lab:list:colors 9 15
redis-cli LRANGE lab:list:colors 3 2
redis-cli LRANGE lab:list:colors -100 100
```

Với List năm phần tử:

- `2 99` → `blue, yellow, black`; stop xa hơn cuối được giới hạn về cuối.
- `9 15` → mảng rỗng; start vượt khỏi cuối.
- `3 2` → mảng rỗng; start đứng sau stop.
- `-100 100` → toàn bộ List; điểm bắt đầu âm quá xa có thể được giới hạn về đầu.

Kết quả rỗng của `LRANGE` **không nhất thiết có nghĩa key không tồn tại**. Có thể key tồn tại nhưng khoảng được yêu cầu không chứa phần tử.

### 3.3. Cẩn thận với LRANGE 0 -1

`LRANGE key 0 -1` rất tiện khi debug một List nhỏ, nhưng **không nên mặc định dùng trên mọi List trong production**:

- Nếu List chứa hàng trăm nghìn phần tử, Redis phải đọc và trả tất cả.
- Nếu mỗi phần tử là JSON lớn, response có thể làm tăng băng thông, bộ nhớ ở client và độ trễ.
- Trong khi trả response lớn, Redis và client còn mất thời gian mã hóa/giải mã, làm chậm request khác.

Vì vậy, trong API hiển thị dữ liệu, nên áp dụng **giới hạn số phần tử** có thể trả về và đo p95/p99 latency. Với lượng dữ liệu quá lớn hoặc yêu cầu truy vấn phân trang sâu, cần cân nhắc thiết kế khác thay vì đọc toàn bộ List rồi cắt ở Java.

## 4. LINDEX: đọc đúng một phần tử

Cú pháp:

```text
LINDEX key index
```

Ví dụ:

```bash
redis-cli LINDEX lab:list:colors 0
redis-cli LINDEX lab:list:colors 2
redis-cli LINDEX lab:list:colors -1
redis-cli LINDEX lab:list:colors -2
redis-cli LINDEX lab:list:colors 99
redis-cli LINDEX lab:list:colors -99
```

Kết quả:

| Chỉ số | Kết quả |
| --- | --- |
| `0` | `red` |
| `2` | `blue` |
| `-1` | `black` |
| `-2` | `yellow` |
| `99` | Null Reply, không phải lỗi |
| `-99` | Null Reply, không phải lỗi |

`LINDEX` **không xóa phần tử**. Nó khác `LPOP` hay `RPOP`, vốn tiêu thụ và loại bỏ phần tử khỏi List.

### 4.1. Vì sao chỉ số giữa List có thể chậm hơn chỉ số đầu/cuối?

Redis List được tối ưu cho thao tác tại **hai đầu**. Việc tra một vị trí bất kỳ có thể cần di chuyển qua các phần tử/cấu trúc bên trong. Độ phức tạp của `LINDEX` là **O(N)** theo số phần tử phải duyệt để tới vị trí, còn vị trí gần đầu hoặc cuối có thể rẻ hơn.

Nếu ứng dụng liên tục truy cập phần tử thứ 500.000 trong List, `LINDEX` không phải giải pháp tra cứu ngẫu nhiên tối ưu như một mảng trong RAM của JVM. Trường hợp cần truy vấn theo định danh nên cân nhắc Redis Hash hoặc String theo key; nếu cần sắp xếp theo score/thời gian, đánh giá Sorted Set hoặc Streams phù hợp.

### 4.2. Khi chỉ cần một giá trị, nên dùng LINDEX

```redis
LINDEX lab:list:colors 2
```

Lệnh này trực tiếp thể hiện ý định “đọc phần tử ở chỉ số 2”, thay vì gọi `LRANGE lab:list:colors 2 2` rồi lấy phần tử đầu từ mảng một phần tử. Cả hai đều có thể trả cùng dữ liệu khi vị trí hợp lệ, nhưng kiểu phản hồi khác nhau:

- `LINDEX` trả **một Bulk String hoặc Null**.
- `LRANGE` trả **một Array**, có thể gồm một phần tử hoặc rỗng.

Khi dùng RESP và Java client, khác biệt về kiểu phản hồi này ảnh hưởng cách giải mã.

## 5. LLEN: lấy độ dài List

Cú pháp:

```text
LLEN key
```

Ví dụ:

```bash
redis-cli LLEN lab:list:colors
redis-cli RPUSH lab:list:colors white
redis-cli LLEN lab:list:colors
redis-cli LINDEX lab:list:colors -1
```

Nếu ban đầu List có năm phần tử, `LLEN` trước `RPUSH` trả **5**; sau khi nối thêm `white`, `LLEN` trả **6**, và `LINDEX -1` trả `white`.

**Độ phức tạp:** `LLEN` là **O(1)**, không cần quét từng phần tử để đếm. Đây là lệnh phù hợp để kiểm tra kích thước hiện tại của List, theo dõi backlog đơn giản hoặc kiểm tra ngưỡng tải.

Tuy nhiên:

- `LLEN` cho biết số lượng **tại thời điểm lệnh thực thi**; client khác có thể thay đổi List ngay sau đó.
- `LLEN` **không** cho biết List đang được tiêu thụ nhanh tới đâu; cần thêm metric producer/consumer, latency và tốc độ xử lý.
- Một List dài không đồng nghĩa chứa nhiều byte nếu mỗi phần tử nhỏ; ngược lại, List ngắn vẫn có thể chiếm nhiều RAM nếu phần tử lớn.
- Không nên dựa vào chuỗi `LLEN` → kiểm tra → `LPUSH`/`LSET` như một transaction nếu điều kiện phải đúng trong môi trường đồng thời.

### Dùng LLEN để xác định phần tử cuối

Một cách thông thường:

```redis
LLEN lab:list:colors
LINDEX lab:list:colors -1
```

**Không cần** tính `lastIndex = LLEN - 1` để đọc phần tử cuối; `LINDEX key -1` ngắn hơn và tránh khoảng trống tranh chấp khi List bị push/pop giữa hai lệnh.

## 6. LSET: thay một phần tử tại chỉ số đã tồn tại

Cú pháp:

```text
LSET key index element
```

`LSET` thay **giá trị tại vị trí có sẵn** trong List. Nó không thêm phần tử mới, không xóa phần tử và không đổi thứ tự các vị trí.

```bash
redis-cli LSET lab:list:colors 1 emerald
redis-cli LRANGE lab:list:colors 0 -1
redis-cli LSET lab:list:colors -1 silver
redis-cli LINDEX lab:list:colors -1
redis-cli LLEN lab:list:colors
```

Với danh sách đã có `white` được nối ở ví dụ `LLEN`, các thao tác trên đổi `green` thành `emerald` và phần tử cuối `white` thành `silver`; độ dài vẫn là **6**.

### 6.1. LSET trả gì khi thành công hoặc sai chỉ số?

Nếu ghi thành công, `LSET` trả **`OK`**. Nếu chỉ số nằm ngoài List, nó trả **lỗi**, thay vì mở rộng List bằng những phần tử rỗng:

```bash
redis-cli LSET lab:list:colors 999 "too-far"
redis-cli LSET lab:list:colors -999 "too-far"
```

Với List sáu phần tử, cả hai ví dụ đều tạo lỗi dạng `ERR index out of range` (thông báo cụ thể có thể thay đổi theo phiên bản). Không có phần tử nào được tự sinh để lấp chỗ trống.

**So sánh quan trọng:** `LINDEX key 999` → Null Reply; `LSET key 999 value` → Error Reply.

### 6.2. LSET không phải “chèn tại vị trí”

```text
Trước:  [A, B, C]
LSET k 1 X
Sau:    [A, X, C]   (độ dài vẫn = 3)
```

Nếu muốn **chèn** một phần tử tương đối với phần tử đã có, Redis có `LINSERT` theo pivot value; nếu muốn nối đầu/cuối, dùng `LPUSH`/`RPUSH`. `LSET` chỉ **thay thế** phần tử.

### 6.3. LSET và TTL

TTL trong Redis List gắn với **key List**, không phải từng phần tử riêng lẻ. Nếu `lab:list:colors` có TTL trước khi `LSET`, lệnh thay thế **không tự xóa hoặc gia hạn TTL của key**.

```bash
redis-cli EXPIRE lab:list:colors 120
redis-cli TTL lab:list:colors
redis-cli LSET lab:list:colors 0 crimson
redis-cli TTL lab:list:colors
```

TTL sau `LSET` tiếp tục đếm ngược theo deadline cũ. Điều này khác với `SET` của kiểu String, nơi thao tác ghi đè không có tùy chọn giữ TTL thường xóa TTL cũ.

## 7. Bảng so sánh bốn lệnh

| Lệnh | Tác dụng | Đổi nội dung? | Phản hồi chính | Độ phức tạp |
| --- | --- | --- | --- | --- |
| `LRANGE key start stop` | Đọc nhiều phần tử theo đoạn | Không | Mảng phần tử (có thể rỗng) | O(S+N), S là chi phí tới start, N là số phần tử trả |
| `LINDEX key index` | Đọc một phần tử | Không | Một giá trị hoặc Null | O(N) theo quãng cần duyệt |
| `LLEN key` | Đếm phần tử hiện có | Không | Số nguyên | O(1) |
| `LSET key index value` | Thay phần tử đã có | Có | `OK` hoặc lỗi | O(N) theo quãng cần duyệt |

Độ phức tạp của `LRANGE` thường được biểu diễn **O(S+N)**: chi phí tìm điểm đầu `S` cộng chi phí đọc `N` phần tử trong đoạn. Redis có thể tối ưu hướng duyệt tùy vị trí và cách mã hóa List; không nên hiểu đây là bảo đảm thời gian thực thi tuyệt đối.

Tất cả bốn lệnh làm việc trên **một key List**. Nếu key tồn tại nhưng mang kiểu String, Hash, Set... thì lệnh List không phù hợp sẽ trả `WRONGTYPE`.

## 8. Trường hợp key không tồn tại, List hết hạn và sai kiểu

Một List Redis thông thường không được duy trì như một key “List rỗng” độc lập sau khi xóa phần tử cuối: khi hết phần tử, key có thể biến mất. Điều này có nghĩa một List chưa từng tạo và một List đã bị pop hết thường có cùng hành vi đối với các lệnh đọc.

```bash
redis-cli DEL lab:list:missing
redis-cli LRANGE lab:list:missing 0 -1
redis-cli LINDEX lab:list:missing 0
redis-cli LLEN lab:list:missing
redis-cli LSET lab:list:missing 0 anything
```

| Lệnh trên key không tồn tại | Kết quả |
| --- | --- |
| `LRANGE missing 0 -1` | Mảng rỗng |
| `LINDEX missing 0` | Null Reply |
| `LLEN missing` | Số nguyên `0` |
| `LSET missing 0 value` | Lỗi vì key chưa có List để thay phần tử |

Ví dụ key sai kiểu:

```bash
redis-cli SET lab:list:not-a-list hello
redis-cli TYPE lab:list:not-a-list
redis-cli LLEN lab:list:not-a-list
redis-cli LRANGE lab:list:not-a-list 0 -1
redis-cli LINDEX lab:list:not-a-list 0
redis-cli LSET lab:list:not-a-list 0 world
```

Sau `SET`, `TYPE` trả `string` và các lệnh List trên đều trả lỗi `WRONGTYPE`. Không nên chuyển kiểu bằng cách tự động `DEL` rồi tạo lại List trên production nếu key thuộc nghiệp vụ khác; hãy kiểm tra namespace và điểm phát sinh dữ liệu trước.

### Phân biệt List rỗng và phần tử chuỗi rỗng

```bash
redis-cli DEL lab:list:empty-string
redis-cli RPUSH lab:list:empty-string ""
redis-cli LLEN lab:list:empty-string
redis-cli LINDEX lab:list:empty-string 0
redis-cli LRANGE lab:list:empty-string 0 -1
```

Đây là **List có một phần tử là chuỗi rỗng**, nên `LLEN` trả **1**. `LINDEX 0` trả chuỗi rỗng, không phải Null. Khi đọc qua API Java, phải phân biệt chuỗi rỗng với giá trị không tồn tại.

## 9. Đọc phân trang bằng LRANGE: giới hạn và điểm dễ sai

Giả sử muốn hiển thị tối đa 20 phần tử mỗi trang:

```text
pageSize = 20
start = pageNumber * pageSize
stop = start + pageSize - 1
LRANGE key start stop
```

Với cách đánh số trang từ 0:

| Trang | Start | Stop | Số phần tử tối đa |
| --- | --- | --- | --- |
| 0 | 0 | 19 | 20 |
| 1 | 20 | 39 | 20 |
| 2 | 40 | 59 | 20 |

Đây là **phân trang theo chỉ số**. Nó đơn giản với List nhỏ hoặc ít thay đổi, nhưng không tạo một ảnh chụp ổn định khi nhiều client `LPUSH`/`LPOP` trong lúc người dùng đang xem các trang.

### 9.1. Vì sao phân trang có thể trùng hoặc mất phần tử?

Giả sử trang đầu đọc:

```text
List:   [A, B, C, D, E]
Page 1: LRANGE k 0 2 -> [A, B, C]
```

Ngay sau đó một client thực hiện `LPUSH k X`:

```text
List mới: [X, A, B, C, D, E]
Page 2:  LRANGE k 3 5 -> [C, D, E]
```

Phần tử `C` xuất hiện ở cả hai trang. Ngược lại, nếu phần tử bị `LPOP` giữa hai request, có thể xảy ra trường hợp một phần tử bị bỏ qua. **Mỗi lệnh `LRANGE` riêng lẻ nhất quán với trạng thái tại lúc thực thi, nhưng nhiều lệnh không có snapshot chung.**

Nếu yêu cầu một luồng dữ liệu có ID ổn định và phân trang liên tục, hãy cân nhắc:

- **Redis Streams** với ID sự kiện tăng dần khi dữ liệu là event/log cần theo dõi và có yêu cầu retention/consumer.
- **Sorted Set** khi cần sắp xếp theo score/thời điểm và truy vấn dựa trên giá trị sắp xếp.
- Cơ sở dữ liệu có cơ chế snapshot/transaction nếu yêu cầu danh sách nhất quán mạnh cho báo cáo.

### 9.2. Phân trang sâu có thể tốn CPU

Khi start rất lớn, Redis vẫn cần tìm vị trí bắt đầu của đoạn. Nếu ứng dụng lặp nhiều trang từ đầu đến cuối bằng `LRANGE` và mỗi trang có start tăng dần, tổng chi phí định vị có thể lớn. `LRANGE` không phải con trỏ duyệt kiểu `SCAN` hoặc `XREAD` và không cung cấp khóa truy vấn có ID ổn định.

Với nhiệm vụ phân tích List lớn, hãy giới hạn phạm vi tải, đo chi phí tại server và cân nhắc cấu trúc dữ liệu khác để không lặp đi lặp lại việc duyệt sâu.

## 10. LSET và tranh chấp khi nhiều client thay đổi List

`LSET` ghi tại **vị trí**, không ghi theo **định danh phần tử**. Điều này nguy hiểm khi có producer/consumer thêm hoặc lấy dữ liệu ở hai đầu List.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis List
    participant B as Worker B
    A->>R: LINDEX k 1
    R-->>A: B
    B->>R: LPUSH k X
    Note over R: List từ [A,B,C] thành [X,A,B,C]
    A->>R: LSET k 1 edited-B
    R-->>A: OK
    Note over R: Vị trí 1 giờ là A, không còn là B
```

Worker A dự định sửa `B` nhưng thực tế đã sửa `A`. Mặc dù `LINDEX` và `LSET` **đều là những lệnh nguyên tử riêng lẻ**, cặp lệnh **không tạo thành một transaction**.

### 10.1. Khi chỉ số có thể dịch chuyển

Các thao tác như `LPUSH`, `LPOP`, `LTRIM`, `LINSERT` hoặc một số thao tác xóa có thể thay đổi vị trí phần tử. `RPUSH` không làm dịch chuyển các vị trí hiện tại ở đầu List, nhưng vẫn làm thay đổi độ dài và có thể ảnh hưởng logic đếm/tính biên.

Nếu nghiệp vụ thật sự là “cập nhật trạng thái của task có ID 123” thì thiết kế `List` chứa đối tượng task và gọi `LSET` theo chỉ số tìm được trước đó không ổn định trong môi trường đồng thời. Phương án thường tốt hơn là:

- Để **ID task** trong List, còn nội dung/trạng thái task ở `Hash`/`String` theo key riêng.
- Dùng Redis **Streams** nếu cần consumer group, xử lý lại và xác nhận đã xử lý.
- Dùng cơ sở dữ liệu chính khi cần ràng buộc giao dịch và độ bền nghiệp vụ cao.

### 10.2. WATCH và Lua khi cần kiểm tra rồi cập nhật

Nếu muốn thay một vị trí **chỉ khi giá trị hiện tại đúng như mong đợi**, có thể dùng `WATCH`/`MULTI`/`EXEC` với xử lý retry, hoặc Lua script kiểm tra và thay trong một lần thực thi.

Ví dụ Lua minh họa, chỉ làm việc với một key List:

```lua
-- KEYS[1] = tên List
-- ARGV[1] = chỉ số (có thể âm)
-- ARGV[2] = giá trị cũ mong đợi
-- ARGV[3] = giá trị mới
local current = redis.call('LINDEX', KEYS[1], tonumber(ARGV[1]))
if current == false or current ~= ARGV[2] then
    return 0
end
redis.call('LSET', KEYS[1], tonumber(ARGV[1]), ARGV[3])
return 1
```

Script trả `1` nếu cập nhật thành công, `0` nếu vị trí không tồn tại hoặc giá trị khác. Nó bảo đảm phép kiểm tra và ghi **không bị lệnh khác chen vào giữa** trên instance thực thi script. Nhưng script này vẫn gắn với **vị trí**, không biết định danh nghiệp vụ; nếu một phần tử khác tình cờ có cùng value, bài toán nhận diện vẫn chưa được giải quyết.

Không giữ Lua script chạy lâu trên một Redis đang phục vụ tải cao. Với Redis Cluster, các key được script truy cập phải tuân thủ quy tắc chỉ định `KEYS` và hash slot; script minh họa chỉ dùng một key.

## 11. List, Queue và cách dùng đúng lệnh

Redis List thường được dùng như hàng đợi đơn giản:

```redis
RPUSH queue:notifications job-1 job-2 job-3
LRANGE queue:notifications 0 -1
LINDEX queue:notifications 0
LLEN queue:notifications
LPOP queue:notifications
```

Theo thứ tự trên, `LRANGE` dùng để **xem** các job, `LINDEX 0` xem job đầu, `LLEN` đo số job, còn `LPOP` mới là thao tác **lấy và xóa** job đầu.

**Không dùng `LSET` như thao tác xác nhận hoàn tất job** nếu consumer/producer đang pop hoặc push List khiến chỉ số có thể đổi. Với cơ chế xử lý tin cậy hơn cần đánh giá:

- `BLPOP`/`BRPOP` để chờ dữ liệu thay vì polling liên tục, nhưng thao tác pop thông thường **không tự có ack hoặc lịch sử xử lý lại**.
- Redis Streams và `XREADGROUP`/`XACK` nếu cần consumer group và cơ chế pending/ack thích hợp; vẫn phải thiết kế idempotency, retry và retention.
- Kafka/RabbitMQ hoặc hệ thống queue chuyên dụng khi yêu cầu throughput, retention, re-delivery hoặc vận hành vượt khả năng thiết kế đơn giản từ Redis List.

Redis lưu List chủ yếu trong RAM, nên kích thước queue dài có thể tăng tiêu thụ bộ nhớ. RDB/AOF/replication quyết định khả năng phục hồi riêng; `RPUSH` trả thành công không đồng nghĩa mọi dữ liệu đã được đồng bộ bền vững lên đĩa hoặc replica.

## 12. Java/Spring Data Redis: đọc, đếm và thay phần tử

Ứng dụng Java thường sử dụng Lettuce, Jedis hoặc Spring Data Redis. Ví dụ với `StringRedisTemplate`:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisListReader {
    private final StringRedisTemplate redis;

    public RedisListReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<String> readFirstPage(String key) {
        // LRANGE key 0 19: stop là inclusive.
        return redis.opsForList().range(key, 0, 19);
    }

    public String first(String key) {
        // LINDEX key 0
        return redis.opsForList().index(key, 0);
    }

    public String last(String key) {
        // LINDEX key -1
        return redis.opsForList().index(key, -1);
    }

    public Long length(String key) {
        // LLEN key
        return redis.opsForList().size(key);
    }

    public void replaceSecond(String key, String value) {
        // LSET key 1 value, key phải có ít nhất 2 phần tử.
        redis.opsForList().set(key, 1, value);
    }
}
```

Tên method ở đây thuộc `ListOperations` của Spring Data Redis. Kiểu trả về thực tế phụ thuộc cấu hình serializer, ngữ cảnh pipeline/transaction và phiên bản thư viện. Với `StringRedisTemplate`, các phần tử văn bản thông thường được giải mã thành `String`.

Lưu ý khi triển khai:

- `range(key, 0, -1)` có thể đưa toàn bộ List vào bộ nhớ JVM. Chỉ làm khi có giới hạn kích thước đã kiểm soát.
- `index(key, 100000)` không có chi phí O(1) chỉ vì nhìn giống cú pháp truy cập mảng Java.
- `set(key, index, value)` có thể ném exception khi List thiếu phần tử, key sai kiểu hoặc kết nối gặp lỗi; cần xử lý theo nghiệp vụ.
- `size(key)` cho số lượng tại thời điểm Redis xử lý lệnh, **không khóa** List để một lần `set`/`range` tiếp theo dùng cùng ảnh chụp.
- Không đưa credential, dữ liệu cá nhân hoặc payload nhạy cảm vào log khi in cả List để debug.

### 12.1. Java phân trang đúng stop inclusive

```java
public List<String> readPage(String key, long page, long pageSize) {
    if (page < 0 || pageSize <= 0 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid pagination");
    }
    long start = Math.multiplyExact(page, pageSize);
    long stop = Math.addExact(start, pageSize - 1);
    return redis.opsForList().range(key, start, stop);
}
```

Phương thức minh họa thuộc class có trường `redis` ở ví dụ trước. `Math.multiplyExact`/`addExact` giúp phát hiện overflow khi nhân/cộng tham số trang; giới hạn `pageSize` giúp giảm nguy cơ một yêu cầu kéo quá nhiều dữ liệu.

Tuy nhiên, cách phân trang này **không đảm bảo snapshot** khi List thay đổi đồng thời. Với feed hoặc event stream, cần thiết kế theo ID/time cursor phù hợp thay vì lấy offset List làm ID ổn định.

## 13. Hiệu năng: chọn lệnh theo cách truy cập

| Nhu cầu | Lệnh gợi ý | Điều phải nhớ |
| --- | --- | --- |
| Đếm số phần tử backlog | `LLEN key` | O(1), kết quả có thể cũ ngay sau khi trả |
| Xem phần tử đầu hoặc cuối | `LINDEX key 0` / `LINDEX key -1` | Không xóa phần tử; truy cập gần đầu/cuối thường rẻ |
| Xem 20 phần tử đầu | `LRANGE key 0 19` | Giới hạn số phần tử đọc |
| Xem 10 phần tử cuối | `LRANGE key -10 -1` | Không phải range “10 tới cuối” |
| Lấy tất cả phần tử từ List rất nhỏ | `LRANGE key 0 -1` | Chỉ khi kích thước đã được kiểm soát |
| Thay phần tử hiện có | `LSET key idx val` | Có thể lỗi vượt biên; không thêm phần tử |
| Thêm phần tử | `LPUSH` / `RPUSH` | Không dùng LSET để thêm |
| Tiêu thụ queue | `LPOP` / `RPOP` hoặc biến thể blocking | `LRANGE`/`LINDEX` chỉ nhìn, không pop |
| Cập nhật trạng thái theo ID | `HSET` hoặc key riêng theo ID | Tránh chỉ số List bị dịch chuyển |

### 13.1. Những yếu tố khiến độ trễ tăng

- **Phản hồi lớn:** `LRANGE 0 -1` trên hàng trăm nghìn phần tử tạo băng thông lớn và tăng áp lực bộ nhớ client.
- **Truy cập vị trí sâu:** `LINDEX`/`LSET` tới phần tử sâu thường tốn thêm CPU so với vị trí gần đầu/cuối.
- **Payload lớn:** dù số phần tử trong range nhỏ, mỗi phần tử có thể dài nhiều MB.
- **Hot key:** nhiều client cùng thao tác một List có thể khiến một key trở thành điểm nóng trên Redis Cluster.
- **Tác vụ nền hoặc tài nguyên host:** RAM, network, CPU và RDB/AOF rewrite có thể làm p99 latency tăng.

Lệnh chẩn đoán tham khảo trên instance lab:

```bash
redis-cli LLEN lab:list:colors
redis-cli MEMORY USAGE lab:list:colors
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

`SLOWLOG` phản ánh thời gian thực thi lệnh theo cách Redis đo tại server; không bao gồm toàn bộ network RTT, giải mã Java hoặc thời gian client chờ pool. Cần đối chiếu cả latency phía ứng dụng và số byte response.

## 14. Thực hành từng bước trên Redis lab

Sử dụng các key `lab:list:03:*` để tránh đụng dữ liệu ứng dụng. Chạy trên instance **thử nghiệm**, không thực hiện `DEL` đối với key production.

### Bài A — Tự kiểm chứng chỉ số âm và LRANGE inclusive

```bash
redis-cli DEL lab:list:03:items
redis-cli RPUSH lab:list:03:items A B C D E
redis-cli LRANGE lab:list:03:items 0 2
redis-cli LRANGE lab:list:03:items -3 -1
redis-cli LRANGE lab:list:03:items 2 -2
redis-cli LRANGE lab:list:03:items 4 3
redis-cli LINDEX lab:list:03:items -5
redis-cli LINDEX lab:list:03:items -6
```

Dự đoán:

- `0 2` → `A, B, C`.
- `-3 -1` → `C, D, E`.
- `2 -2` → `C, D`.
- `4 3` → mảng rỗng.
- `LINDEX -5` → `A`; `LINDEX -6` → Null Reply.

### Bài B — LLEN và LSET không đổi độ dài

```bash
redis-cli LLEN lab:list:03:items
redis-cli LSET lab:list:03:items 2 X
redis-cli LRANGE lab:list:03:items 0 -1
redis-cli LLEN lab:list:03:items
redis-cli LSET lab:list:03:items -1 Z
redis-cli LRANGE lab:list:03:items 0 -1
```

Kết quả sau hai `LSET`: `A, B, X, D, Z`; `LLEN` vẫn bằng **5**.

### Bài C — Thử giới hạn lỗi

```bash
redis-cli LINDEX lab:list:03:items 200
redis-cli LSET lab:list:03:items 200 nope
redis-cli DEL lab:list:03:missing
redis-cli LLEN lab:list:03:missing
redis-cli LRANGE lab:list:03:missing 0 -1
redis-cli LSET lab:list:03:missing 0 nope
```

Hãy phân loại: **Null**, **Error**, **0** hay **Array rỗng**. Đừng coi phản hồi lỗi là chuỗi dữ liệu bình thường trong client.

### Bài D — Theo dõi TTL sau LSET

```bash
redis-cli EXPIRE lab:list:03:items 90
redis-cli TTL lab:list:03:items
redis-cli LSET lab:list:03:items 0 Y
redis-cli TTL lab:list:03:items
```

TTL sau thay đổi vẫn tiếp tục đếm ngược, không biến thành `-1` và cũng không tự gia hạn 90 giây. Kiểm chứng này khác hành vi mặc định của lệnh `SET` trên String.

### Bài E — Quan sát phân trang khi List thay đổi

Trên một terminal:

```bash
redis-cli DEL lab:list:03:pages
redis-cli RPUSH lab:list:03:pages A B C D E
redis-cli LRANGE lab:list:03:pages 0 2
```

Trên một terminal khác thực hiện:

```bash
redis-cli LPUSH lab:list:03:pages X
```

Quay về terminal đầu:

```bash
redis-cli LRANGE lab:list:03:pages 3 5
```

Quan sát rằng `C` có thể xuất hiện ở cả hai trang, dù mỗi lệnh `LRANGE` đều hoạt động đúng. Đây là một ví dụ cụ thể về **phân trang không nhất quán khi List biến động**.

## 15. Lỗi hiểu sai thường gặp

| Hiểu lầm | Điều cần nhớ |
| --- | --- |
| “LRANGE 0 2 trả hai phần tử.” | `stop` được bao gồm → trả tối đa ba phần tử |
| “Chỉ số -1 nghĩa là không hợp lệ.” | `-1` biểu thị phần tử cuối |
| “LRANGE 0 -1 luôn an toàn.” | Có thể trả toàn bộ List rất lớn và gây phản hồi nặng |
| “LRANGE ngoài biên báo lỗi.” | Thường trả đoạn được giới hạn hoặc mảng rỗng |
| “LINDEX ngoài biên là lỗi.” | `LINDEX` trả Null Reply |
| “LSET ngoài biên sẽ thêm phần tử mới.” | `LSET` trả lỗi; chỉ thay phần tử đang có |
| “LSET làm LLEN tăng một.” | Thay một phần tử nên không đổi độ dài |
| “LSET tự xóa TTL.” | Thường giữ TTL của key List đang tồn tại |
| “LLEN + LSET là một thao tác nguyên tử.” | Hai lệnh riêng có thể bị thay đổi chen giữa |
| “LRANGE nhiều trang là snapshot.” | Offset có thể dịch chuyển khi có LPUSH/LPOP |
| “List trên Cluster tự tách phần tử ra nhiều node.” | Một List là một key Redis, được gán vào một hash slot |
| “Đọc bằng LINDEX sẽ tiêu thụ job.” | Chỉ `LPOP`/`RPOP` hoặc thao tác pop tương đương mới loại bỏ phần tử |

## 16. Câu hỏi tự kiểm tra và vận dụng

1. Một List có `[A, B, C, D, E]`. `LRANGE key 1 3`, `LRANGE key -2 -1` và `LINDEX key -5` trả gì?
2. Vì sao `LRANGE key 10 19` lấy tối đa 10 phần tử thay vì 9?
3. Lệnh nào lấy số phần tử mà không phải duyệt toàn bộ List? Độ phức tạp là gì?
4. `LINDEX key 100` và `LSET key 100 X` khác nhau ra sao khi List chỉ có năm phần tử?
5. `LSET key -1 X` có làm List dài thêm hoặc xóa TTL đang có không?
6. Một client đọc `LINDEX key 2`, client khác `LPUSH` vào đầu List, sau đó client đầu `LSET key 2 X`. Rủi ro là gì?
7. Vì sao phân trang bằng `LRANGE` theo offset có thể lặp hoặc bỏ qua phần tử khi List bị thay đổi?
8. Muốn cập nhật trạng thái của job theo mã job cố định, vì sao có thể tốt hơn nếu lưu ID trong List và trạng thái ở Redis Hash?
9. Khi nào bạn nên chuyển từ Redis List sang Streams, Sorted Set hoặc hệ thống queue có ack/retry?
10. Một ứng dụng Java gọi `range(key, 0, -1)` trên một List tăng mãi. Rủi ro bộ nhớ và độ trễ là gì, và bạn sẽ sửa API thế nào?

**Ghi nhớ:** `LRANGE` đọc đoạn có **stop bao gồm**, `LINDEX` đọc một phần tử tại chỉ số có thể âm, `LLEN` lấy độ dài với chi phí O(1), còn `LSET` thay phần tử **đã tồn tại** và không thay độ dài List. Với List lớn, hãy tránh tải toàn bộ hoặc truy cập sâu liên tục. Với List thay đổi đồng thời, đừng nhầm tính nguyên tử của từng lệnh với snapshot hoặc transaction nhiều lệnh; hãy chọn cách lưu dữ liệu theo ID, mô hình queue và cơ chế đồng bộ phù hợp với yêu cầu nghiệp vụ.
