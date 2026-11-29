# XREAD và đọc chặn từ một hay nhiều stream

## 1. XREAD giải quyết bài toán nào?

Redis Streams là cấu trúc dữ liệu lưu **chuỗi bản ghi có thứ tự theo ID**. Mỗi bản ghi gồm một ID và các cặp field–value; producer ghi bằng `XADD`, còn client có thể đọc bằng `XRANGE`, `XREVRANGE`, `XREAD` hoặc các lệnh consumer group. Trong hệ thống Java, Streams thường được dùng cho sự kiện nghiệp vụ, đồng bộ trạng thái, thông báo thay đổi và một số loại hàng đợi.

Giả sử dịch vụ bán hàng phát sự kiện khi đơn hàng được tạo:

~~~redis
XADD orders:events * type created orderId 1001
XADD orders:events * type paid orderId 1001
~~~

Dịch vụ theo dõi muốn:

- Đọc những sự kiện **sau một ID đã xử lý** mà không tải lại toàn bộ Stream.
- Khi chưa có sự kiện mới, **chờ** Redis thông báo thay vì liên tục gọi lệnh polling.
- Có thể theo dõi **nhiều Stream** bằng một kết nối đọc.
- Khôi phục đúng vị trí đọc sau khi tạm ngắt kết nối.

`XREAD` đáp ứng phần đọc theo cursor và có thể chờ dữ liệu mới bằng tùy chọn `BLOCK`. Tuy nhiên, **XREAD không tạo cơ chế xác nhận (ack), pending list hoặc phân chia công việc giữa các consumer**. Nếu cần worker group chia việc và khôi phục message chưa ack, phải đánh giá `XREADGROUP`, `XACK`, `XPENDING` và `XAUTOCLAIM`.

Trong module Redis, bài này thuộc chương **Streams**. Mục tiêu là hiểu sâu lệnh `XREAD`, nhất là khi đọc chặn từ một hoặc nhiều Stream, và biết kết nối với những chủ đề khác như TTL, persistence, replication, Redis Cluster, Java client và chẩn đoán hiệu năng.

### Kết quả cần đạt

Sau bài học, người học có thể:

1. Viết đúng cú pháp `XREAD` với `COUNT`, `BLOCK`, `STREAMS` và danh sách ID.
2. Phân biệt `0-0`, ID cuối đã nhận và ký hiệu `$`.
3. Thiết kế vòng lặp đọc chặn và cập nhật cursor **riêng cho từng Stream**.
4. Xử lý timeout, mất mạng, restart và trường hợp bản ghi bị trim trước khi đọc.
5. Giải thích khác biệt giữa XREAD không có consumer group và XREADGROUP.
6. Triển khai ví dụ bằng `redis-cli` và Java Lettuce, với các ràng buộc vận hành thích hợp.

## 2. Hiểu cấu trúc một Stream và ID bản ghi

Producer thêm dữ liệu bằng:

~~~text
XADD key * field value [field value ...]
~~~

Ví dụ trong Redis CLI:

~~~redis
XADD lab:orders * type created orderId 1001 source web
XADD lab:orders * type paid orderId 1001 source payment
XLEN lab:orders
# (integer) 2
~~~

Redis trả một ID cho mỗi bản ghi. Khi để Redis tự sinh ID bằng `*`, ID thường có dạng:

~~~text
<millisecondsTime>-<sequence>

Ví dụ minh họa:
1795900000123-0
1795900000123-1
1795900000140-0
~~~

Phần đầu biểu diễn giá trị thời gian theo mili giây do Redis dùng khi cấp ID; phần sau phân biệt nhiều bản ghi trong cùng mốc hoặc duy trì thứ tự tăng. Không coi ID là bằng chứng đồng hồ chính xác tuyệt đối giữa **các Stream trên các server khác nhau**. Ứng dụng cũng không được tự suy luận rằng ID là một số liên tục tăng 1.

Kiểm tra nội dung:

~~~redis
XRANGE lab:orders - +
~~~

Lệnh trả những bản ghi đã lưu theo thứ tự ID, mỗi bản ghi gồm ID và các cặp field–value. Trong bài này, mỗi khi viết `id-1`, `id-2`, đó là **ký hiệu minh họa** cho ID thực được Redis trả, không phải chuỗi phải nhập nguyên văn vào mọi lệnh.

### Phân biệt stream, entry và cursor

| Khái niệm | Ý nghĩa |
|---|---|
| Stream key | Tên khóa, ví dụ `lab:orders` |
| Entry | Bản ghi mang ID và danh sách field–value |
| Entry ID | Mốc định vị và sắp thứ tự bản ghi trong **một** Stream |
| Cursor của reader | ID cuối mà reader quyết định sẽ dùng để đọc tiếp |
| `XADD` | Ghi thêm bản ghi |
| `XREAD` | Trả bản ghi có ID **lớn hơn** cursor được truyền |
| `BLOCK` | Cho phép reader chờ khi chưa có entry phù hợp |

**Mấu chốt:** ID truyền vào `XREAD` là mốc **loại trừ**; Redis trả các entry có ID **lớn hơn**, không trả lặp lại entry đúng bằng ID đó.

## 3. Cú pháp đầy đủ của XREAD

~~~text
XREAD [COUNT count] [BLOCK milliseconds]
      STREAMS key [key ...] id [id ...]
~~~

Ví dụ với một Stream:

~~~redis
XREAD COUNT 10 STREAMS lab:orders 0-0
~~~

Ví dụ với hai Stream:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:orders lab:payments 0-0 0-0
~~~

Các thành phần:

- `COUNT count`: giới hạn số entry trả về **cho mỗi Stream** trong một lần đọc. Nó không hứa trả đủ `count` entry nếu dữ liệu hiện có ít hơn.
- `BLOCK milliseconds`: cho phép chờ đến khi có entry mới; `0` nghĩa là chờ không thời hạn ở phía Redis.
- `STREAMS`: tách phần tùy chọn khỏi **danh sách tên Stream và danh sách ID**.
- `key [key ...]`: một hoặc nhiều Stream cần theo dõi.
- `id [id ...]`: **mỗi key tương ứng chính xác một ID** theo đúng thứ tự đã liệt kê.

Khi truyền hai key, thứ tự đối số là:

~~~text
STREAMS       key-A      key-B      id-for-A   id-for-B
              \___________/        \_________________/
                 KEY LIST                ID LIST
~~~

**Không viết** `STREAMS key-A id-A key-B id-B`. Cú pháp đó làm Redis hiểu sai đâu là tên Stream, đâu là ID.

### Điều kiện phiên bản

`XREAD` và Redis Streams xuất hiện từ **Redis 5.0**. Các thư viện Java hoặc managed service có thể giới hạn cú pháp/chức năng theo phiên bản. Tài liệu của phiên bản Redis thực tế vẫn là nguồn xác minh cuối cùng khi triển khai.

## 4. XREAD không chặn: đọc những entry đang có

Đầu tiên, tạo dữ liệu nhỏ:

~~~redis
XADD lab:read:basic * event created orderId 1
XADD lab:read:basic * event paid orderId 1
~~~

Đọc tất cả entry từ trước đến nay:

~~~redis
XREAD STREAMS lab:read:basic 0-0
~~~

Kết quả có dạng cấu trúc:

~~~text
1) "lab:read:basic"
   1) ID thứ nhất
      event -> created
      orderId -> 1
   2) ID thứ hai
      event -> paid
      orderId -> 1
~~~

Đây là dạng mô tả logic; cách `redis-cli` hiển thị phụ thuộc chế độ RESP và phiên bản công cụ.

Nếu đọc với cursor là **ID của entry thứ nhất**, Redis chỉ trả entry có ID lớn hơn:

~~~redis
XREAD STREAMS lab:read:basic <ID-cua-entry-thu-nhat>
~~~

Trong lệnh trên, placeholder phải được thay bằng ID thực nhận được từ `XADD` hoặc `XRANGE`.

Khi chưa có entry mới phù hợp, `XREAD` **không có `BLOCK`** trả kết quả rỗng/nil ngay lập tức:

~~~redis
XREAD STREAMS lab:read:basic <ID-cua-entry-cuoi>
# (nil) nếu không có entry nào có ID lớn hơn
~~~

Không chặn thích hợp cho các lần kiểm tra nhanh, job chạy theo lịch hoặc luồng ứng dụng tự quản lý polling. Nếu cứ gửi lệnh liên tục trong một vòng lặp không nghỉ khi không có sự kiện, ứng dụng sẽ tạo traffic không cần thiết.

## 5. ID 0-0, ID cuối và ký hiệu $ không giống nhau

Ba cách chọn điểm bắt đầu phổ biến:

| Điểm bắt đầu | Ý nghĩa khi đọc bằng XREAD | Trường hợp sử dụng |
|---|---|---|
| `0-0` | Đọc các entry có ID lớn hơn `0-0`, thường là toàn bộ lịch sử còn lưu | Đọc lại/backfill từ đầu Stream |
| ID cuối đã nhận | Đọc tiếp **sau ID đó** | Theo dõi liên tục, resume sau lần trước |
| `$` | Dùng ID cuối **hiện có lúc Redis xử lý yêu cầu** để chỉ chờ entry đến sau đó | Bắt đầu nghe **sự kiện mới**, cố ý bỏ qua lịch sử |

### 5.1. Đọc lịch sử từ đầu bằng 0-0

~~~redis
XREAD COUNT 100 STREAMS lab:read:basic 0-0
~~~

Phù hợp khi muốn duyệt lịch sử còn giữ. Nếu kết quả nhiều hơn `COUNT`, cần lấy ID cuối trong kết quả và lặp để đọc tiếp.

### 5.2. Resume với ID cuối đã xử lý

~~~text
Lần 1: XREAD COUNT 2 STREAMS stream 0-0
       trả ID A, B

Lần 2: XREAD COUNT 2 STREAMS stream B
       trả những entry có ID > B
~~~

**Không tăng bằng tay** một ID như số nguyên thường. Redis ID có hai thành phần và có thể nhảy theo thời gian; hãy truyền **nguyên ID đã nhận**.

### 5.3. Dùng $ khi chỉ muốn nghe sự kiện tương lai

~~~redis
XREAD BLOCK 5000 STREAMS lab:read:basic $
~~~

Nếu đã có nhiều entry trong Stream, ký hiệu `$` **bỏ qua chúng** và cho phép chờ những entry đến sau mốc hiện tại.

**Lỗi rất dễ gặp:** đặt `$` ở **mọi vòng lặp**:

~~~text
while running:
    XREAD BLOCK 5000 STREAMS stream $
~~~

Nếu producer thêm vài entry giữa hai lần gọi, lần tiếp theo dùng `$` sẽ lấy mốc mới và **bỏ qua** những entry đó. Cách đúng là dùng `$` **một lần khi bắt đầu nếu cố ý bỏ lịch sử**, sau đó lưu ID của entry mới nhất đã nhận rồi dùng ID ấy cho lần đọc tiếp.

### Ký hiệu $ và consumer group

Trong `XREAD`, `$` có nghĩa “sau entry mới nhất hiện có”. Cú pháp `>` thường thấy trong `XREADGROUP` có ý nghĩa riêng liên quan đến consumer group; **không thay `$` bằng `>` trong XREAD thông thường**.

## 6. BLOCK: chờ dữ liệu thay vì polling liên tục

Không có `BLOCK`, `XREAD` không chờ khi chưa có dữ liệu. Khi thêm:

~~~redis
XREAD BLOCK 5000 STREAMS lab:notify $
~~~

Redis có thể giữ lệnh đang chờ **tối đa 5.000 mili giây** nếu chưa có entry mới; khi có dữ liệu phù hợp, nó trả kết quả. Nếu hết thời gian mà vẫn chưa có entry, kết quả là nil/không có dữ liệu.

### Thí nghiệm hai terminal

**Terminal A — reader:**

~~~redis
XREAD BLOCK 5000 STREAMS lab:notify $
~~~

**Terminal B — producer, chạy trong lúc A đang chờ:**

~~~redis
XADD lab:notify * event ping source terminal-b
~~~

Terminal A được đánh thức và nhận entry mới cùng ID Redis cấp. Để bài thử nhất quán, nên bảo đảm Terminal A đã bắt đầu chờ trước khi producer gửi.

Nếu trong 5 giây không có producer ghi, Terminal A trả nil. Khi đó ứng dụng có thể kiểm tra trạng thái shutdown rồi tiếp tục gọi `XREAD`.

### BLOCK 0

~~~redis
XREAD BLOCK 0 STREAMS lab:notify $
~~~

`BLOCK 0` nghĩa là **chờ không giới hạn thời gian ở phía server**, cho đến khi có dữ liệu hoặc kết nối/lệnh bị ngắt bởi một yếu tố khác. Nó không bảo đảm kết nối tồn tại mãi; network, proxy, load balancer, Redis failover hoặc quá trình shutdown vẫn có thể cắt kết nối.

Trong ứng dụng Java, **BLOCK hữu hạn** (ví dụ vài giây) thường dễ quản lý vòng đời thread và shutdown hơn. Nếu dùng `BLOCK 0`, phải có cách hủy/đóng kết nối và cấu hình timeout của client phù hợp, tránh hiểu nhầm idle timeout hoặc command timeout là một lần đọc không có dữ liệu.

### BLOCK không luôn khiến lệnh chờ

Nếu tồn tại entry có ID lớn hơn cursor truyền vào, Redis **trả ngay** với dữ liệu hiện có, kể cả khi có `BLOCK 5000`.

~~~text
XREAD BLOCK 5000 STREAMS stream 0-0
~~~

Nếu Stream đã có dữ liệu, lệnh này có thể trả gần như tức thì, **không đợi 5 giây**. BLOCK chỉ phát huy tác dụng khi hiện tại chưa có entry nào phù hợp.

## 7. COUNT và kích thước mỗi lần trả về

~~~redis
XREAD COUNT 2 STREAMS lab:read:basic 0-0
~~~

`COUNT 2` giới hạn số entry trả cho Stream trong lần đọc đó. Nếu Stream có 10.000 entry, ứng dụng có thể duyệt thành nhiều lần:

~~~text
cursor = "0-0"
repeat:
    batch = XREAD COUNT 100 STREAMS key cursor
    if batch rỗng:
        stop
    xử lý từng entry theo thứ tự
    cursor = ID cuối của batch
~~~

Đây là mô hình duyệt **lịch sử hiện còn lưu**. Nếu dữ liệu liên tục được append, chưa chắc có một thời điểm tự nhiên để dừng ở “cuối cùng” tuyệt đối; ứng dụng cần định nghĩa mục tiêu backfill và thời điểm chuyển sang theo dõi liên tục.

### COUNT không bảo đảm số entry luôn bằng giới hạn

- Nếu chỉ có một entry mới, Redis có thể chỉ trả một.
- Nếu reader đang chặn và producer vừa ghi một entry, Redis có thể thức dậy với một entry, không phải chờ đủ `COUNT`.
- Với nhiều Stream, mỗi Stream có thể trả số entry khác nhau.
- `COUNT` không giới hạn kích thước **byte** tuyệt đối; một entry có field/value cực lớn vẫn có thể gây response lớn.

Muốn chống quá tải, ngoài `COUNT` còn cần giới hạn **payload size** phía producer, timeout, concurrency, queue nội bộ và memory của client Java.

## 8. XREAD từ hai hoặc nhiều Stream trong một lệnh

Một ứng dụng có thể theo dõi nhiều nguồn:

~~~redis
XADD lab:multi:orders * event order-created id 101
XADD lab:multi:payments * event payment-authorized id 101
~~~

Đọc tất cả dữ liệu đang có:

~~~redis
XREAD COUNT 10 STREAMS lab:multi:orders lab:multi:payments 0-0 0-0
~~~

Cấu trúc logic:

~~~text
lab:multi:orders:
  - <ID-order-1> event=order-created id=101

lab:multi:payments:
  - <ID-payment-1> event=payment-authorized id=101
~~~

Redis trả **các nhóm kết quả theo từng Stream**, không bảo đảm trộn mọi entry thành một danh sách toàn cục theo thời gian. Nếu cần quan hệ nhân quả giữa sự kiện đơn hàng và thanh toán, phải lưu thêm correlation ID, phiên bản trạng thái hoặc sequence của nghiệp vụ.

### Đọc chặn nhiều Stream

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:multi:orders lab:multi:payments $ $
~~~

Trong ví dụ này:

1. `$` thứ nhất thuộc `lab:multi:orders`.
2. `$` thứ hai thuộc `lab:multi:payments`.
3. Redis có thể thức dậy khi **một trong các Stream** có dữ liệu mới.
4. Lần trả về có thể chỉ chứa **Stream phát sinh sự kiện**, không nhất thiết chứa cả hai.

Nếu một Stream trống, đừng coi việc nó vắng trong kết quả là lỗi. Nếu hết thời gian chặn mà không có dữ liệu phù hợp từ Stream nào, lệnh trả nil.

### Lưu ý danh sách key và ID phải có cùng số phần tử

Đúng:

~~~redis
XREAD BLOCK 5000 STREAMS stream:A stream:B idA idB
~~~

Trong đó `idA` và `idB` là placeholder.

Sai về cấu trúc:

~~~text
XREAD BLOCK 5000 STREAMS stream:A idA stream:B idB
~~~

Redis không tự nhận biết đây là hai cặp key–ID nối tiếp. Hãy tổ chức code xây đối số từ hai danh sách cùng thứ tự.

## 9. Mỗi Stream cần một cursor riêng

Với hai Stream, không nên dùng **một ID lớn nhất chung** làm cursor cho cả hai. Ví dụ:

~~~text
Stream orders:
  1000-0, 1001-0, 1002-0

Stream payments:
  900-0, 901-0, 902-0
~~~

Nếu reader dùng cursor toàn cục `1002-0` để đọc `payments`, nó có thể bỏ qua các entry `900-0` đến `902-0` mà chưa từng xử lý.

Phải lưu:

~~~text
lastIds["orders"]   = "1002-0"
lastIds["payments"] = "901-0"
~~~

Lần đọc tiếp:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:multi:orders lab:multi:payments 1002-0 901-0
~~~

Các ID trong đoạn này là số **minh họa** cho nguyên tắc cursor; không nhất thiết là ID có trong các Stream của bài lab.

### Vòng lặp khái niệm với nhiều nguồn

~~~text
streams = [orders, payments]
lastId = {orders: "0-0", payments: "0-0"}

while running:
    reply = XREAD COUNT 100 BLOCK 5000
                  STREAMS orders payments
                  lastId[orders] lastId[payments]

    if reply is timeout:
        continue

    for each returned stream:
        for each entry in ascending stream ID:
            process(entry)
            lastId[stream] = entry.id
~~~

**Quan trọng:** chỉ cập nhật cursor của Stream **thực sự trả dữ liệu và đã được xử lý theo chính sách**. Khi một Stream không xuất hiện trong kết quả, giữ nguyên cursor của nó.

Nếu ứng dụng phải restart mà vẫn nhớ vị trí, cần lưu cursor vào nơi bền vững (database, file được quản lý, hoặc Redis key riêng có persistence phù hợp). Một biến Java trong RAM chỉ hỗ trợ đọc liên tục trong một tiến trình còn sống.

## 10. Luồng thực thi khi producer đánh thức reader bị chặn

~~~mermaid
sequenceDiagram
    participant C as Java reader
    participant R as Redis
    participant P as Producer
    C->>R: XREAD BLOCK 5000 STREAMS orders lastId
    Note over R,C: Chưa có entry > lastId, reader đang chờ
    P->>R: XADD orders * type created orderId 102
    R-->>P: new-entry-id
    R-->>C: orders + entry mới
    C->>C: Xử lý và cập nhật cursor
    C->>R: XREAD BLOCK 5000 STREAMS orders new-entry-id
~~~

Một producer ghi vào Stream có nhiều reader đang chờ có thể phải phục vụ **nhiều kết nối bị chặn**. Trong một số trường hợp, chi phí của `XADD` có thể tăng theo số client cần được đánh thức/phục vụ. Không nên tạo hàng chục nghìn kết nối `XREAD BLOCK` vô hạn chỉ để mỗi kết nối nghe cùng một Stream mà không đo tác động.

### BLOCK không phải push subscription

Về mặt giao thức, Redis **giữ phản hồi của một lệnh XREAD** cho đến khi thỏa điều kiện hoặc timeout. Đây là lệnh request/response có khả năng block, **không** phải một kênh Pub/Sub được server tự ý đẩy sự kiện vô hạn trên một subscription duy nhất.

Khi trả một batch, lệnh `XREAD` đã hoàn thành. Client phải **gọi XREAD lần tiếp theo** với cursor mới nếu muốn nghe tiếp.

## 11. XREAD là fan-out: nhiều reader có thể đọc cùng một entry

Nếu hai client gọi:

~~~text
Reader A: XREAD BLOCK 5000 STREAMS orders 0-0
Reader B: XREAD BLOCK 5000 STREAMS orders 0-0
~~~

cả hai có thể đọc **cùng những entry**. XREAD không tự gán từng entry cho một reader duy nhất.

Điều này phù hợp với các dịch vụ độc lập cần cùng nhìn thấy sự kiện:

~~~text
orders stream
    |
    +--> analytics reader
    +--> notification reader
    +--> audit reader
~~~

Mỗi dịch vụ lưu cursor riêng và xử lý theo mục tiêu của nó. Nếu hai instance thực thi **cùng một nghiệp vụ không được phép chạy hai lần**, XREAD fan-out có thể gây xử lý trùng. Trong trường hợp đó cần phân phối công việc qua consumer group hoặc cơ chế điều phối khác.

### Không có ack hay pending trong XREAD thường

Một entry được trả về không bị xóa khỏi Stream. Redis **không biết** ứng dụng đã xử lý thành công hay chỉ vừa nhận byte qua socket. XREAD thường không tạo Pending Entries List (PEL) cho reader. Vì vậy:

- Không có `XACK` tương ứng cho từng entry nhận bằng XREAD thường.
- Không có bản ghi server-side tự động “reader A đã nhận nhưng chưa xử lý”.
- Redis không tự giao lại entry chưa xử lý cho instance khác khi reader A chết.

Ứng dụng cần chủ động thiết kế cursor và chính sách xử lý lặp, hoặc chuyển sang **consumer group** khi đúng bài toán.

## 12. XREAD và XREADGROUP: lựa chọn theo mục tiêu

| Tiêu chí | XREAD | XREADGROUP |
|---|---|---|
| Đơn vị đọc | Stream + cursor do client giữ | Stream + consumer group + consumer |
| Nhiều client nhận cùng entry? | Có thể, nếu cursor cho phép | Trong một group, entry mới được phân phối cho consumer theo cơ chế group |
| Theo dõi trạng thái pending | Không | Có PEL |
| Xác nhận xử lý qua XACK | Không áp dụng | Có |
| Khôi phục entry đang pending | Tự quản lý bằng cursor | Dùng cơ chế đọc pending/claim như `XAUTOCLAIM` |
| Fan-out cho nhiều dịch vụ độc lập | Tự nhiên với mỗi reader có cursor riêng | Có thể tạo **group riêng cho từng dịch vụ** |
| Chia việc cho nhiều worker cùng nhóm | Không tự làm | Phù hợp hơn |
| Đơn giản để đọc stream theo ID | Rất phù hợp | Cần quản lý group và consumer |

Ví dụ luồng worker group (chỉ minh họa ý tưởng):

~~~redis
XGROUP CREATE lab:orders workers 0 MKSTREAM
XREADGROUP GROUP workers worker-1 COUNT 10 BLOCK 5000 STREAMS lab:orders >
~~~

Khi xử lý xong một entry của group, consumer có thể dùng `XACK lab:orders workers <entry-id>`. Khác với XREAD thường, dấu `>` trong XREADGROUP chỉ những entry **chưa từng được giao cho group** theo cơ chế của group.

XREADGROUP không tự bảo đảm exactly-once cho tác động nghiệp vụ. Consumer có thể xử lý thành công rồi chết trước `XACK`, khiến entry được giao lại và xử lý lặp; vẫn cần idempotency.

## 13. Đọc chặn không đồng nghĩa dữ liệu được bảo toàn

Một reader dùng `BLOCK` vẫn có thể mất dữ liệu trong những tình huống sau:

1. Reader dùng `$` ở mỗi vòng, bỏ qua entry được tạo giữa hai lần gọi.
2. Reader chỉ giữ cursor trong RAM và restart rồi dùng `$`, bỏ qua lịch sử trong thời gian offline.
3. Producer hoặc job retention thực hiện trim trước khi reader đọc kịp.
4. Stream bị xóa bởi `DEL`, hết hạn TTL hoặc eviction theo chính sách Redis.
5. Dữ liệu vừa ghi chưa được persistence/replication đủ theo yêu cầu và bị mất sau crash/failover.
6. Logic ứng dụng cập nhật cursor **trước khi xử lý xong**, sau đó bị crash.

`BLOCK` chỉ giúp **chờ sự kiện mới** mà không cần polling liên tục. Nó không tự cấp quyền lưu bền, xác nhận xử lý hay chính sách retention.

## 14. Lưu cursor khi restart: đánh đổi at-most-once và at-least-once

Giả sử reader nhận entry ID `E` và cần gọi một dịch vụ bên ngoài.

### Lưu cursor trước khi xử lý

~~~text
read E
save lastId = E
call external API
~~~

Nếu tiến trình chết sau khi lưu cursor nhưng trước khi gọi API thành công, lần sau bắt đầu từ E và **bỏ qua E**. Đây là nguy cơ **mất xử lý**.

### Lưu cursor sau khi xử lý

~~~text
read E
call external API successfully
save lastId = E
~~~

Nếu tiến trình chết sau khi API thành công nhưng trước khi lưu cursor, lần sau đọc lại E và **có thể gọi API lần thứ hai**. Đây là nguy cơ **xử lý trùng**.

Giải pháp thực tế cho mục tiêu at-least-once:

- Lưu checkpoint **sau khi xử lý**.
- Dùng một **idempotency key** theo ID sự kiện/ID nghiệp vụ để tác động lặp không gây sai.
- Khi side effect liên quan database, cố gắng lưu kết quả nghiệp vụ và checkpoint/idempotency trong **một transaction của hệ thống có thẩm quyền**.
- Có đường retry và dead-letter/error handling cho entry không xử lý được.
- Định nghĩa thứ tự xử lý cần bảo toàn **trong từng Stream**.

Không có một thao tác XREAD đơn lẻ nào commit nguyên tử cùng transaction SQL hoặc cùng yêu cầu HTTP sang hệ thống khác.

### Cursor ứng dụng nên biểu thị “đã nhận” hay “đã xử lý”?

Trong bài học này, nếu mục tiêu không mất công việc, cursor bền vững nên là **ID cuối đã xử lý thành công**. Nếu chỉ là dashboard best-effort, có thể dùng cursor cuối đã nhận và chấp nhận mất sự kiện sau lỗi. Phải ghi rõ hợp đồng thay vì dùng cùng biến `lastId` cho hai ý nghĩa.

## 15. Trim và retention: entry có thể biến mất trước khi reader kịp đọc

Redis Streams không nên tăng vô hạn mà thiếu chính sách dung lượng. Producer có thể ghi và giới hạn số entry xấp xỉ:

~~~redis
XADD lab:retention MAXLEN ~ 1000 * event created id 1001
~~~

Hoặc quản trị viên có thể dùng `XTRIM`:

~~~redis
XTRIM lab:retention MAXLEN ~ 1000
~~~

`~` là chính sách trim **xấp xỉ**, thường hiệu quả hơn trim chính xác; số entry thực còn lại có thể lớn hơn mốc được yêu cầu. Các phương án retention theo ID/time trên phiên bản Redis phù hợp cũng có thể hữu ích khi mô hình dữ liệu yêu cầu.

### Tác động tới XREAD

Giả sử reader checkpoint tại ID `1000-0`, nhưng khi nó quay lại, entry bắt đầu từ `1100-0` do các entry cũ đã bị trim. Lệnh:

~~~redis
XREAD STREAMS lab:retention 1000-0
~~~

trả những entry **hiện còn** có ID lớn hơn cursor; Redis **không tự báo đầy đủ những entry đã biến mất**, cũng không tự phục hồi các entry bị trim.

Muốn phát hiện một khoảng mất dữ liệu, cần metadata bổ sung: ID/sequence nghiệp vụ liên tục, offset nguồn, số lượng đã phát, watermark retention hoặc đối chiếu với database. ID Stream của Redis không phải dãy số nguyên liên tiếp, nên chỉ nhìn hai ID cách xa nhau không đủ chứng minh chính xác bao nhiêu entry đã mất.

### Định nghĩa SLA giữ dữ liệu

Nếu reader có thể offline 24 giờ, hãy đặt retention đủ dài cho lưu lượng đỉnh trong ít nhất khoảng đó **cộng dự phòng**. Nếu trim chỉ theo `MAXLEN`, lưu lượng tăng đột biến có thể khiến dữ liệu bị loại sớm hơn dự kiến về mặt thời gian.

Không dùng TTL toàn khóa Stream để thay thế retention từng entry:

~~~redis
EXPIRE lab:retention 86400
~~~

Lệnh này làm **cả Stream key** hết hạn sau 24 giờ, không phải mỗi entry tự hết hạn 24 giờ sau khi được ghi. Nếu producer liên tục append vào một Stream có TTL mà không quản lý lại thời hạn, toàn bộ Stream có thể biến mất khi deadline tới.

## 16. XREAD từ nhiều Stream không phải thứ tự toàn cục

Giả sử hai hệ thống tạo event:

~~~text
orders:
  order-created, order-cancelled

payments:
  payment-authorized, payment-refunded
~~~

Trong phản hồi `XREAD STREAMS orders payments ...`, Redis nhóm entry **theo Stream**. Ứng dụng không được hiểu thứ tự các nhóm trong phản hồi là một chuỗi transaction toàn cục.

Vì sao?

- Mỗi Stream quản lý thứ tự ID của **chính nó**.
- Hai producer có thể sử dụng đồng hồ, node và độ trễ khác nhau.
- Một giao dịch nghiệp vụ có thể tạo sự kiện ở Stream A rồi B nhưng B được đọc/nhìn thấy trước ở một phía khác.
- Trộn nhiều nguồn theo phần timestamp của ID không bảo đảm thứ tự nhân quả nghiệp vụ.

Nếu cần xử lý theo thứ tự cho **một đơn hàng**, có thể sử dụng một Stream chung chứa các event có cùng `orderId`, một version/counter nghiệp vụ hoặc lưu trạng thái chuyển đổi có CAS/transaction phù hợp. Nếu cần total ordering thật, phải thiết kế nguồn tuần tự hóa chung hoặc cơ chế có thẩm quyền; không suy ra nó miễn phí từ `XREAD` nhiều Stream.

## 17. Redis Cluster: nhiều Stream phải có ràng buộc hash slot

`XREAD` với **một key** trên Redis Cluster có thể được định tuyến đến node sở hữu hash slot của key đó. Với **nhiều key trong một lệnh**, Redis Cluster có ràng buộc các key thuộc **cùng hash slot**; nếu khác slot có thể nhận:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

Ví dụ tên khóa không bảo đảm cùng slot:

~~~text
orders:tenant-42:events
payments:tenant-42:events
~~~

Nếu nghiệp vụ thường đọc chúng **trong cùng XREAD**, có thể sử dụng hash tag:

~~~text
orders:{tenant-42}:events
payments:{tenant-42}:events
~~~

Phần trong ngoặc nhọn `{tenant-42}` là hash tag; các key có tag giống nhau được đưa vào **cùng slot**, giúp lệnh XREAD nhiều key tương thích với hạn chế này.

### Đánh đổi khi gom nhiều Stream

- Các Stream cùng hash tag sẽ dồn lên một shard, có thể tạo **hot slot** nếu cùng có lưu lượng rất cao.
- Dữ liệu của các tenant khác nhau nên cân nhắc khả năng phân phối tải; không gom tất cả tenant vào một tag chung.
- Đọc nhiều Stream từ nhiều shard bằng **một lệnh XREAD** không được bảo đảm; có thể cần nhiều reader/connection rồi phối hợp kết quả ở Java.
- Một lệnh không xuyên slot cũng không có nghĩa ứng dụng có transaction toàn cục giữa các Stream trên các node khác nhau.

Với Redis Sentinel/standalone, không có giới hạn hash slot như Redis Cluster, nhưng vẫn phải xác định đúng primary/replica và hành vi reconnect sau failover.

## 18. Kết nối bị chặn, timeout và pool của Java client

Một lệnh `XREAD BLOCK 5000` có thể giữ kết nối chờ đến 5 giây. Nếu trên cùng kết nối còn các lệnh Redis khác, cách client quản lý kết nối và multiplexing quyết định những lệnh đó có bị ảnh hưởng hay không.

**Thiết kế nên dùng:** một **kết nối dành riêng cho các lệnh đọc chặn** hoặc một tập kết nối reader có giới hạn, tách khỏi pool phục vụ thao tác GET/SET nóng. Đặc biệt khi dùng API synchronous, thread gọi `xread` sẽ chờ kết quả và không nên dùng để phục vụ một request HTTP cần phản hồi ngay.

### Kiểm soát số lượng kết nối

Ví dụ 10.000 request HTTP đồng thời mà mỗi request mở một `XREAD BLOCK 0` có thể khiến Redis giữ nhiều client và buffer, tạo chi phí đánh thức writer, vượt hạn mức kết nối hoặc gặp idle timeout. Thay vì mỗi HTTP request một kết nối Redis blocking:

~~~text
Redis Stream
      |
  N reader bounded
      |
 application event bus / cache
      |
  nhiều HTTP/WebSocket clients
~~~

Thiết kế thực tế tùy yêu cầu realtime và phạm vi phát sự kiện; không coi một kết nối blocking cho mỗi người dùng là lựa chọn mặc định.

### Phối hợp timeout

| Tham số | Tác động | Lưu ý |
|---|---|---|
| Redis `BLOCK 5000` | Chờ tối đa 5 giây khi không có dữ liệu | Nil là timeout **bình thường** |
| Command timeout của client | Thời gian client chấp nhận chờ phản hồi | Phải lớn hơn hoặc phù hợp với `BLOCK` và độ trễ mạng |
| Socket/idle timeout của proxy | Có thể đóng đường truyền ít hoạt động | `BLOCK 0` có nguy cơ gặp idle close |
| Application shutdown | Cần dừng vòng lặp/đóng connection | BLOCK hữu hạn dễ shutdown |
| Retry backoff | Giảm vòng lỗi sau mất kết nối | Đừng retry tức thì vô hạn khi Redis không sẵn sàng |

Nếu client ném exception do timeout socket trong khi Redis đang chờ, điều đó **khác** với phản hồi nil do `BLOCK` hết hạn. Logic retry cần phân biệt “không có sự kiện” với “không có kết nối”.

## 19. Java Lettuce: đọc chặn một Stream

Lettuce là Java client Redis thường gặp. Dưới đây là **ví dụ học tập** với Redis standalone cục bộ; chương trình dùng một connection đọc và một producer riêng để tạo entry. Cấu hình Redis lab không yêu cầu xác thực.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.StreamOffset;
import io.lettuce.core.XAddArgs;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public class RedisBlockingXReadDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> producer = client.connect();
             StatefulRedisConnection<String, String> reader = client.connect()) {

            RedisCommands<String, String> write = producer.sync();
            RedisCommands<String, String> read = reader.sync();
            String stream = "lab:java:orders:events";

            // Lab: ghi trước để có thể đọc lịch sử bằng 0-0.
            write.xadd(stream, Map.of("type", "created", "orderId", "1001"));

            String lastId = "0-0";
            XReadArgs args = XReadArgs.Builder.count(10).block(Duration.ofSeconds(5));

            List<StreamMessage<String, String>> messages =
                read.xread(args, StreamOffset.from(stream, lastId));

            if (messages != null) {
                for (StreamMessage<String, String> message : messages) {
                    System.out.println(message.getId() + " " + message.getBody());
                    // Ứng dụng thực tế chỉ checkpoint sau xử lý thành công.
                    lastId = message.getId();
                }
            }

            System.out.println("Next cursor: " + lastId);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đây là ví dụ cấu trúc API phổ biến của Lettuce. Phương thức/tên overload cụ thể cần đối chiếu với **phiên bản dependency** của ứng dụng; nếu cần producer và reader chạy thật song song, hãy đưa chúng vào các thread/service riêng. Ví dụ trên ghi trước rồi đọc từ `0-0` nên thường trả ngay, mặc dù có tùy chọn `BLOCK`. Để quan sát reader **thực sự chờ**, hãy dùng cursor cuối hiện tại và chạy producer trong tiến trình hoặc terminal thứ hai.

### Không cập nhật cursor chỉ vì đã nhận batch

Nếu `process(message)` có thể lỗi, vòng lặp nên có cấu trúc:

~~~text
for message in batch:
    process(message)           # có thể gây side effect
    saveCheckpoint(message.id) # chỉ sau xử lý thành công
~~~

Khi một entry trong batch thất bại, đừng tự nhảy cursor tới ID của entry cuối trong batch. Làm vậy có thể bỏ qua entry thất bại. Đưa ra chính sách retry/dead-letter hoặc tạm dừng theo thứ tự Stream.

## 20. Java Lettuce: đọc chặn hai Stream và giữ hai cursor

Ví dụ sau nhấn mạnh **mapping key → cursor**, chứ không giả định rằng một ID dùng được cho mọi Stream:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.StreamOffset;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class MultiStreamReaderDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        Map<String, String> cursors = new HashMap<>();
        String orders = "lab:java:stream:orders";
        String payments = "lab:java:stream:payments";
        cursors.put(orders, "0-0");
        cursors.put(payments, "0-0");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            XReadArgs args = XReadArgs.Builder.count(20).block(Duration.ofSeconds(5));

            // Minh họa một lượt đọc; trong dịch vụ thật đặt trong vòng lặp
            // có điều kiện dừng, backoff và checkpoint bền vững.
            List<StreamMessage<String, String>> messages = redis.xread(
                args,
                StreamOffset.from(orders, cursors.get(orders)),
                StreamOffset.from(payments, cursors.get(payments))
            );

            if (messages != null) {
                for (StreamMessage<String, String> msg : messages) {
                    String stream = msg.getStream();
                    System.out.println(stream + "/" + msg.getId() + ": " + msg.getBody());

                    // Phải xử lý thành công và lưu checkpoint trước khi
                    // coi cursor mới là trạng thái bền vững.
                    cursors.put(stream, msg.getId());
                }
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Định nghĩa quan trọng:** map `cursors` trong code chỉ nằm trong bộ nhớ JVM. Khi muốn resume sau restart, thay bằng kho checkpoint có độ bền và thỏa chính sách xác nhận công việc. Không để producer cập nhật cursor của reader.

Nếu dùng Redis Cluster, hai Stream phải ở cùng hash slot trong một lời gọi `XREAD`. Các thư viện cluster-aware có thể giúp định tuyến kết nối đến node đúng, nhưng không thể bỏ qua giới hạn đa khóa của server.

## 21. Ví dụ vòng lặp reader có khả năng phục hồi

Pseudocode sau thể hiện những điểm chính mà code production cần có:

~~~text
streamNames = [orders, payments]
cursor = loadDurableCheckpoints(streamNames)

while serviceRunning:
    try:
        response = XREAD COUNT 100 BLOCK 5000
                    STREAMS orders payments
                    cursor[orders] cursor[payments]

        if response == nil:
            continue

        for stream in response:
            for entry in stream.entries:
                validateSchema(entry)
                processIdempotently(entry)
                saveCheckpoint(stream, entry.id)
                cursor[stream] = entry.id

    catch connectionOrCommandError:
        reconnectWithBackoff()
        cursor = loadDurableCheckpoints(streamNames)

    if shutdownRequested:
        break
~~~

Các điều cần bổ sung tùy mức độ sản xuất:

- **Checkpoint theo stream:** cặp `streamName, entryId`, không chỉ một scalar `lastId`.
- **Idempotency:** tránh ghi trùng lên database khi retry sau timeout/crash.
- **Dead-letter:** chính sách xử lý entry không hợp schema hoặc lỗi không hồi phục.
- **Backpressure:** giới hạn số entry in-flight, tốc độ xử lý và queue trong JVM.
- **Shutdown:** dừng nhận batch mới, hoàn tất phần đã nhận hoặc lưu trạng thái an toàn.
- **Tracing:** correlation ID của sự kiện, thời điểm xử lý, độ trễ và lỗi.
- **Khả năng đọc bù:** nếu checkpoint quá cũ nhưng entry đã bị trim, phát hiện và quyết định backfill từ nguồn khác.

Vòng lặp trên giả định xử lý **tuần tự theo thứ tự từng Stream**. Nếu xử lý song song một batch, không được checkpoint ID cuối khi các entry có ID nhỏ hơn chưa thành công; cần watermark của phần **đã hoàn tất liên tục**, hoặc một cơ chế acknowledgement riêng.

## 22. Quan sát Stream và reader khi chẩn đoán

Các lệnh hữu ích để kiểm tra một Stream:

~~~redis
TYPE lab:orders
XLEN lab:orders
XINFO STREAM lab:orders
XRANGE lab:orders - + COUNT 5
XREVRANGE lab:orders + - COUNT 5
~~~

Ý nghĩa:

- `TYPE` nên cho `stream` nếu khóa đang là Stream.
- `XLEN` trả số entry hiện có trong Stream, không phải tổng số entry đã từng được tạo.
- `XINFO STREAM` cung cấp thông tin tổng quan như chiều dài và các mốc entry; trường cụ thể phụ thuộc Redis version.
- `XRANGE` xem các entry từ ID thấp đến cao.
- `XREVRANGE` xem từ ID cao xuống thấp.

### Chẩn đoán reader có bị chặn không

Trên môi trường được cấp quyền, có thể quan sát các client:

~~~redis
CLIENT LIST
INFO clients
~~~

Thông tin client có thể hiển thị trạng thái chặn/lệnh gần nhất tùy phiên bản Redis và chế độ quan sát. Tránh dùng `MONITOR` không kiểm soát trên instance tải lớn vì lệnh có thể tạo thêm tải và làm lộ nội dung lệnh/field nhạy cảm.

### Các chỉ số nên theo dõi

| Nhóm chỉ số | Ý nghĩa vận hành |
|---|---|
| Stream length/bytes | Khối lượng dữ liệu còn lưu, nguy cơ retention quá ngắn |
| Read lag theo thời gian nghiệp vụ | Reader xử lý chậm bao nhiêu so với producer |
| Số batch và số entry mỗi batch | Hiệu quả sử dụng COUNT và BLOCK |
| Thời gian xử lý entry | Xác định nghẽn tại business logic hoặc hệ thống bên ngoài |
| Số lần reconnect/timeout | Phân biệt Redis không có event với lỗi hạ tầng |
| Số kết nối blocked | Đánh giá tải reader chờ và chi phí đánh thức producer |
| Dead-letter/retry | Phát hiện schema lỗi hoặc side effect thất bại |
| Cursor checkpoint age | Khả năng khôi phục trước khi dữ liệu bị trim |

Không suy ra “không có event” chỉ từ việc `XREAD BLOCK` trả nil một lần: có thể đúng là Stream im lặng, nhưng cũng có thể reader đang dùng cursor quá cao, endpoint sai hoặc chính sách dữ liệu khác với kỳ vọng.

## 23. Lỗi thường gặp khi dùng XREAD

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `XREAD` trả nil ngay | Không có entry có ID lớn hơn cursor; không đặt BLOCK | Kiểm tra cursor, `XRANGE`, thêm `BLOCK` nếu cần chờ |
| `XREAD BLOCK` trả nil sau vài giây | Hết thời gian BLOCK mà chưa có entry mới | Xem như timeout bình thường và tiếp tục vòng lặp |
| `XREAD BLOCK` trả ngay dù dự kiến sẽ chờ | Có entry lịch sử sau cursor | Kiểm tra ID; dùng `$` khi thật sự chỉ muốn nghe tương lai |
| Bỏ lỡ entry giữa các lần đọc | Dùng `$` ở mọi vòng lặp | Chỉ dùng `$` lúc khởi đầu; sau đó dùng ID cuối nhận được |
| Đọc lại entry sau restart | Checkpoint chưa được lưu sau xử lý | Thiết kế idempotency và checkpoint bền vững |
| Mất xử lý entry sau crash | Lưu checkpoint trước side effect | Lưu sau xử lý hoặc có transaction/idempotency |
| Đọc một Stream mới nhưng không thấy lịch sử | Khởi tạo cursor bằng `$` | Chọn `0-0` nếu phải đọc lịch sử còn lưu |
| Một trong hai Stream không xuất hiện trong response | Stream đó không có entry mới | Giữ nguyên cursor của Stream ấy |
| Bỏ qua dữ liệu ở Stream chậm hơn | Dùng ID lớn nhất chung cho mọi key | Lưu cursor theo từng Stream |
| `CROSSSLOT` | Multi-key XREAD trên các hash slot khác nhau | Dùng hash tag hoặc tách reader theo shard |
| `WRONGTYPE` | Khóa đang là String/Hash/Set thay vì Stream | Kiểm tra `TYPE` và key naming |
| `NOAUTH` / `NOPERM` | Kết nối chưa xác thực hoặc ACL thiếu quyền | Xem AUTH/HELLO, quyền lệnh và pattern khóa |
| Command timeout từ Lettuce | Thời gian client ngắn hơn BLOCK hoặc lỗi kết nối | Cấu hình timeout hợp lý; phân biệt exception với nil |
| Reader offline quá lâu, thiếu entry cũ | XTRIM/MAXLEN/MINID, DEL, TTL, eviction | Rà retention và backfill từ nguồn có thẩm quyền |
| Hai instance cùng xử lý một entry | XREAD fan-out với cursor riêng | Dùng consumer group nếu muốn chia công việc |
| Dữ liệu đến sai thứ tự nghiệp vụ | Giả định ID nhiều Stream là thứ tự toàn cục | Dùng sequence/version/correlation do nghiệp vụ quản lý |

## 24. Thực hành 1 — Đọc từ đầu và tiếp tục theo cursor

Trên Redis thử nghiệm, dùng một khóa lab riêng:

~~~redis
XADD lab:exercise:history * type created orderId 501
XADD lab:exercise:history * type confirmed orderId 501
XADD lab:exercise:history * type shipped orderId 501
~~~

Ghi lại ba ID được Redis trả, gọi lần lượt là `A`, `B` và `C`.

Đọc hai entry đầu:

~~~redis
XREAD COUNT 2 STREAMS lab:exercise:history 0-0
~~~

Đọc tiếp từ `B` bằng cách thay placeholder:

~~~text
XREAD COUNT 2 STREAMS lab:exercise:history <ID-B>
~~~

**Kỳ vọng:** lần thứ nhất trả hai entry có ID A và B; lần thứ hai trả entry C. `XREAD` không trả lại B vì ID được truyền vào là mốc loại trừ.

**Tự kiểm tra:** nếu đọc tiếp từ `A` thay vì B, entry nào có thể xuất hiện lại? Đáp án: B và C vẫn lớn hơn A.

## 25. Thực hành 2 — BLOCK hữu hạn và BLOCK vô hạn

Mở hai terminal kết nối cùng Redis.

**Terminal A:**

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:exercise:block $
~~~

**Terminal B**, chạy ngay khi A đang chờ:

~~~redis
XADD lab:exercise:block * message hello source terminal-b
~~~

**Kỳ vọng:** A nhận entry vừa được B tạo. Nếu B không ghi trước khi 5 giây kết thúc, A trả nil.

Thử lại với:

~~~redis
XREAD BLOCK 0 STREAMS lab:exercise:block $
~~~

Đây là lệnh có thể chờ cho đến khi producer ghi một entry mới. **Không thực hiện trên kết nối đang dùng cho các công việc khác**, và cần biết cách ngắt lệnh hoặc đóng terminal.

**Câu hỏi:** tại sao Redis trả ngay nếu thay `$` bằng `0-0` và Stream đã có lịch sử? Vì đã có entry với ID lớn hơn cursor.

## 26. Thực hành 3 — Đọc chặn hai Stream

Khởi tạo:

~~~redis
XADD lab:exercise:orders * event order-created id 601
XADD lab:exercise:payments * event payment-received id 601
~~~

Đọc lịch sử:

~~~redis
XREAD COUNT 10 STREAMS lab:exercise:orders lab:exercise:payments 0-0 0-0
~~~

Sau đó, muốn chỉ theo dõi entry mới của cả hai:

~~~redis
XREAD COUNT 10 BLOCK 5000 STREAMS lab:exercise:orders lab:exercise:payments $ $
~~~

Trong terminal khác:

~~~redis
XADD lab:exercise:payments * event payment-refunded id 601
~~~

**Kỳ vọng:** reader có thể nhận nhóm `lab:exercise:payments` mà không có nhóm orders. Khi cập nhật cursor, chỉ thay cursor của payments; giữ nguyên cursor orders.

**Câu hỏi:** có thể dùng ID của payment-refunded để đọc tiếp orders không? Không nên: hai Stream có ID và tiến độ độc lập.

## 27. Thực hành 4 — XREAD không phải hàng đợi phân chia công việc

Tạo một sự kiện:

~~~redis
XADD lab:exercise:fanout * event published id 701
~~~

Mở **hai terminal reader** và thực hiện cùng lệnh:

~~~redis
XREAD STREAMS lab:exercise:fanout 0-0
~~~

**Kỳ vọng:** cả hai terminal đều nhìn thấy cùng entry. Không có lệnh nào “giành quyền sở hữu” và loại entry khỏi Stream.

**Câu hỏi:** nếu hai worker gửi email từ cùng entry này, có thể gửi trùng không? Có. Khi cần một công việc giao cho một consumer trong một group, hãy thiết kế `XREADGROUP`, ack, retry và idempotency.

## 28. Thực hành 5 — Kiểm tra giới hạn của retention

Trên Redis lab:

~~~redis
XADD lab:exercise:trim * event a
XADD lab:exercise:trim * event b
XADD lab:exercise:trim * event c
XRANGE lab:exercise:trim - +
~~~

Ghi lại các ID. Tiếp đó dùng:

~~~redis
XTRIM lab:exercise:trim MAXLEN 1
XRANGE lab:exercise:trim - +
XREAD STREAMS lab:exercise:trim 0-0
~~~

**Kỳ vọng:** với trim **chính xác** đến 1 entry, Stream còn một entry gần nhất. `XREAD` từ `0-0` chỉ đọc dữ liệu còn lưu; không khôi phục hai entry đã trim.

**Câu hỏi:** reader offline mà chưa đọc hai entry cũ sẽ được Redis báo “missed two entries” tự động không? Không. Cần metadata nghiệp vụ hoặc nguồn dữ liệu phục hồi khác.

## 29. Thực hành 6 — Thiết kế checkpoint bền vững

Cho luồng xử lý:

~~~text
XREAD -> gọi API gửi hóa đơn -> lưu lastId
~~~

Hãy phân tích ba tình huống:

1. Reader chết sau khi XREAD nhưng trước khi gọi API.
2. Reader gọi API thành công rồi chết trước khi lưu lastId.
3. Reader lưu lastId thành công nhưng Redis Stream đã trim mất entry chưa được xử lý ở một tiến trình khác.

**Gợi ý đáp án:**

- Tình huống 1: nếu chưa lưu checkpoint, entry còn cơ hội được đọc lại.
- Tình huống 2: entry có thể được xử lý **lần hai**; API cần idempotency key.
- Tình huống 3: nếu checkpoint sai tiến độ hoặc retention quá ngắn, có thể mất dữ liệu; cần backfill/reconciliation theo nguồn có thẩm quyền.

Thiết kế một bảng checkpoint có khóa `consumerName + streamName`, lưu ID cuối đã xử lý, thời gian cập nhật và trạng thái lỗi để hỗ trợ vận hành.

## 30. Thực hành 7 — Phân tích hệ thống Redis Cluster

Giả sử có hai Stream:

~~~text
orders:tenant-42:events
payments:tenant-42:events
~~~

Ứng dụng gọi:

~~~text
XREAD BLOCK 5000 STREAMS orders:tenant-42:events payments:tenant-42:events $ $
~~~

**Hỏi:** tại sao lệnh có thể lỗi CROSSSLOT trên Redis Cluster?

**Đáp án:** tiền tố hoặc hậu tố giống nhau không bảo đảm cùng hash slot. Có thể đổi schema:

~~~text
orders:{tenant-42}:events
payments:{tenant-42}:events
~~~

Nếu muốn gom chúng cùng một lệnh XREAD. Sau đó phải đánh giá nguy cơ dồn tải tenant lớn vào một shard. Nếu không muốn dồn slot, tách việc đọc thành các kết nối/lời gọi theo shard.

## 31. Case study — Notification và đồng bộ đơn hàng

Một hệ thống bán hàng có producer `order-service` và hai dịch vụ độc lập:

~~~text
order-service
     |
     | XADD orders:{tenant-42}:events *
     v
 Redis Stream
     |                           |
     +--> notification-service   +--> analytics-service
          XREAD (cursor N)            XREAD (cursor A)
~~~

Hai reader có nhiệm vụ khác nhau:

- Notification gửi thông báo cho người dùng khi đơn hàng thanh toán thành công.
- Analytics tăng số liệu bán hàng theo ngày.

Nếu cả hai dùng XREAD với cursor riêng, mỗi dịch vụ có thể nhận cùng event và xử lý độc lập. Tuy nhiên:

1. Notification phải dùng **idempotency key** để tránh gửi trùng sau crash.
2. Analytics phải tránh tăng counter hai lần cho cùng event.
3. Producer cần giới hạn kích thước event và xác định schema version.
4. Retention phải đủ dài cho dịch vụ offline lâu nhất hoặc có nguồn backfill.
5. Nếu nhân bản thêm nhiều instance notification-service cùng thực hiện gửi thông báo, nên cân nhắc **consumer group riêng cho notification-service** để chia việc, thay vì mọi instance đọc toàn bộ sự kiện qua XREAD.
6. Dữ liệu nghiệp vụ có thẩm quyền (trạng thái đơn hàng, giao dịch thanh toán) cần nằm ở hệ thống phù hợp; Redis Stream không tự tạo transaction giữa hai service.

Đây là lý do việc chọn XREAD hay XREADGROUP phụ thuộc yêu cầu **fan-out** hoặc **work distribution**, không chỉ phụ thuộc lệnh nào có khả năng BLOCK.

## 32. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “XREAD trả entry có ID bằng ID đã truyền.” | Nó chỉ trả entry **lớn hơn** ID đó. |
| “`0-0` và `$` đều có nghĩa đọc từ đầu.” | `0-0` đọc lịch sử còn lưu, `$` bỏ qua lịch sử để đợi dữ liệu mới. |
| “Luôn dùng `$` trong vòng lặp.” | Có thể bỏ lỡ entry giữa hai lần gọi; phải chuyển sang ID cuối đã nhận. |
| “BLOCK 5000 luôn đợi 5 giây.” | Nếu có entry phù hợp ngay, trả ngay. |
| “BLOCK 0 bảo đảm kết nối không bao giờ gián đoạn.” | Network, proxy, failover, shutdown vẫn có thể ngắt. |
| “COUNT 10 nghĩa là chờ đủ 10 entry.” | COUNT giới hạn số trả, không bắt buộc chờ đủ. |
| “Đọc hai Stream dùng một ID chung.” | Mỗi Stream cần cursor riêng. |
| “XREAD nhiều Stream trộn tất cả theo thời gian toàn cục.” | Kết quả nhóm theo Stream; không có total ordering nghiệp vụ tự động. |
| “Một entry chỉ được một XREAD client nhận.” | XREAD có thể fan-out cho nhiều reader. |
| “Đã nhận event nghĩa là đã ack.” | XREAD thường không có PEL/XACK; ứng dụng tự quản checkpoint. |
| “BLOCK ngăn mất entry khi reader offline.” | Retention, checkpoint, persistence và reconnect vẫn quyết định nguy cơ mất. |
| “XADD trả ID nghĩa là mọi replica đã lưu bền.” | Xử lý lệnh khác với độ bền AOF/RDB và replication. |
| “XREAD nhiều Stream chạy tự do trên mọi shard.” | Trong Redis Cluster phải tuân thủ ràng buộc cùng hash slot. |
| “Redis Stream ID liên tục nên có thể cộng 1 để lấy ID tiếp.” | ID là cặp thời gian–sequence; dùng ID đã nhận, không tự tăng. |
| “Một kết nối XREAD BLOCK vô hạn phù hợp cho mọi HTTP request.” | Có thể cạn connection và gây khó shutdown; cần bounded readers. |

## 33. Checklist trước khi đưa XREAD vào ứng dụng

- [ ] Đã xác định ứng dụng cần **đọc lịch sử**, **theo dõi tương lai** hay cả hai?
- [ ] Cursor khởi tạo là `0-0`, ID checkpoint hay `$` có chủ đích?
- [ ] Có tránh dùng `$` ở mọi vòng lặp sau khi bắt đầu không?
- [ ] Nếu đọc nhiều Stream, mỗi Stream có cursor riêng và đúng thứ tự đối số không?
- [ ] `COUNT` đã được chọn theo throughput và kích thước payload thực tế chưa?
- [ ] `BLOCK` hữu hạn hay vô hạn; command/socket timeout và cách shutdown có phù hợp không?
- [ ] Reader có connection dành riêng và giới hạn concurrency không?
- [ ] Checkpoint được lưu **sau xử lý** với idempotency, hoặc đã chấp nhận semantics khác chưa?
- [ ] Có phân biệt timeout nil, lỗi Redis, mất mạng và lỗi schema?
- [ ] Retention có đủ cho thời gian offline và lưu lượng đỉnh của reader chậm nhất không?
- [ ] Có quy trình phát hiện/backfill khi entry đã bị trim hoặc Stream bị xóa không?
- [ ] Có cần consumer group, PEL, XACK, retry và phân phối công việc thay vì XREAD fan-out không?
- [ ] Redis Cluster có ràng buộc cùng slot cho multi-key XREAD chưa?
- [ ] Có theo dõi XLEN, backlog, read lag, reconnect, processing latency và lỗi không?
- [ ] Có đánh giá persistence, replication, failover, ACL/TLS và nguồn dữ liệu có thẩm quyền không?
- [ ] Các field/value của entry có schema, giới hạn kích thước, correlation ID và kiểm soát dữ liệu nhạy cảm chưa?

## 34. Tổng kết

`XREAD` là lệnh đọc Redis Streams bằng **cursor theo ID**, có thể đọc một hoặc nhiều Stream và dùng `BLOCK` để chờ sự kiện mới. Với `COUNT`, ứng dụng giới hạn số entry trong mỗi lần lấy; với nhiều Stream, phải cung cấp danh sách key trước danh sách ID và duy trì **một cursor riêng cho từng Stream**. `0-0` dùng để đọc lịch sử còn lưu, ID cuối đã nhận dùng để tiếp tục, còn `$` chỉ phù hợp khi bắt đầu theo dõi **tương lai** và chấp nhận bỏ qua lịch sử.

XREAD giúp xây dựng reader theo dõi sự kiện hiệu quả hơn polling liên tục nhưng **không tự bảo đảm ack, retry, phân chia công việc hay lưu bền**. Ứng dụng Java phải xử lý checkpoint, idempotency, timeout, kết nối blocking, retention, lỗi sau failover và ràng buộc cùng hash slot của Redis Cluster. Nếu nhiều worker cần chia việc và khôi phục entry chưa ack, hãy dùng consumer group phù hợp; nếu nhiều dịch vụ cần cùng thấy sự kiện, XREAD với cursor độc lập là mô hình dễ hiểu và hữu ích.
