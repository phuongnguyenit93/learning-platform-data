# XRANGE, XREVRANGE và truy xuất lịch sử trong Redis Streams

## 1. Bài toán: đọc lại những sự kiện đã xảy ra

Redis là hệ thống dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL, replication, clustering và các Java client. Với **Streams**, Redis lưu chuỗi bản ghi có thứ tự theo **Stream ID**. Mỗi bản ghi (entry) gồm một ID và các cặp `field–value`, ví dụ mã đơn hàng, trạng thái và thời gian ghi nhận.

Trong hệ thống thực, nhiều truy vấn không nhằm chờ sự kiện mới mà nhằm **đọc lại lịch sử**:

- Hiển thị các trạng thái gần nhất của một đơn hàng, từ mới nhất về cũ nhất.
- Xem lại những sự kiện trong khoảng thời gian để chẩn đoán lỗi.
- Phân trang lịch sử kiểm toán cho giao diện quản trị.
- Đọc lại một đoạn Stream để so sánh dữ liệu nguồn sau sự cố.
- Lấy bằng chứng phục vụ phân tích, có lưu ý rằng Stream bị trim/xóa không thể thay thế kho lưu trữ kiểm toán bất biến.

Hai lệnh nền tảng là **`XRANGE`** (đọc tăng dần theo ID) và **`XREVRANGE`** (đọc giảm dần theo ID). Cả hai trả về những entry **đang còn trong Stream**, không tự đánh dấu đã xử lý, không xác nhận công việc và không chờ sự kiện mới.

**Mục tiêu học tập**

1. Hiểu Stream ID dạng `milliseconds-sequence` và cách Redis sắp xếp entry.
2. Dùng `XRANGE`, `XREVRANGE`, `COUNT`, biên `-`/`+` và biên loại trừ `(ID`.
3. Thiết kế phân trang thuận/ngược bằng ID, tránh lặp phần tử tại ranh giới trang.
4. Phân biệt đọc lịch sử với `XREAD`, `XREADGROUP` và cơ chế consumer group.
5. Hiểu ảnh hưởng của `XDEL`, `XTRIM`, giới hạn giữ dữ liệu và việc thêm entry đồng thời.
6. Áp dụng trong Java, nhận diện chi phí bộ nhớ, độ trễ và giới hạn Redis Cluster.

## 2. Stream gồm những entry được sắp thứ tự theo ID

Một Redis Stream được lưu dưới một **key**. Bên trong key là nhiều entry:

```text
Stream key: events:order:42

ID                 Trường dữ liệu
----------------------------------------------------------
1700000000000-0    type=CREATED   orderId=42
1700000000120-0    type=PAID      orderId=42
1700000000120-1    type=PACKED    orderId=42
1700000000300-0    type=SHIPPED   orderId=42

          Thứ tự tăng dần theo ID -->
```

ID thông thường có hai thành phần:

```text
<milliseconds>-<sequence>
```

- **Milliseconds:** phần số nguyên 64-bit không âm thường gắn với thời gian tính bằng mili giây kể từ Unix epoch.
- **Sequence:** thành phần thứ hai dùng để phân biệt và sắp thứ tự các entry có cùng phần milliseconds.
- Redis so sánh hai thành phần **theo thứ tự số**, trước theo milliseconds rồi theo sequence. Ví dụ `1700000000120-1` lớn hơn `1700000000120-0` nhưng nhỏ hơn `1700000000300-0`.
- ID của entry được thêm mới trong một Stream phải tăng theo quy tắc Redis; không thể tùy ý thêm một ID cũ hơn ID cao nhất đã được tạo.

Khi gọi `XADD key * ...`, Redis tự cấp ID. Phần milliseconds thường liên hệ đồng hồ server, nhưng **không đồng nghĩa chính xác với thời điểm sự kiện nghiệp vụ xảy ra**. Dữ liệu đến muộn, queue phía trước Redis hoặc đồng hồ hệ thống có thể khiến thời gian thực của sự kiện khác với phần thời gian trong ID.

Nếu cần lọc theo thời điểm nghiệp vụ độc lập, hãy lưu một field rõ ràng như `occurredAt` và chọn chiến lược index phù hợp. `XRANGE` đọc theo **Stream ID**, không tự lọc bằng nội dung field.

## 3. Chuẩn bị một Stream thử nghiệm

Các lệnh bên dưới dành cho Redis thử nghiệm; để dễ tái lập ví dụ, dùng **ID chỉ định** thay vì ID tự sinh. Không sử dụng các ID quá khứ này trên key đã có entry mới hơn.

```redis
XADD lab:stream:history 1700000000000-0 type CREATED orderId 42
XADD lab:stream:history 1700000000120-0 type PAID orderId 42
XADD lab:stream:history 1700000000120-1 type PACKED orderId 42
XADD lab:stream:history 1700000000300-0 type SHIPPED orderId 42
XLEN lab:stream:history
TYPE lab:stream:history
```

Trên một key mới rỗng, các lệnh `XADD` thành công trả chính ID đã gán; `XLEN` trả `4`; `TYPE` trả `stream`. Nếu key tồn tại từ lần thực hành trước, hãy dùng một tên `lab:` mới để giữ các kết quả dự kiến. Không chạy `DEL` trên key đang chứa dữ liệu người khác chỉ để khởi tạo lại bài tập.

Có thể thêm entry dùng ID tự sinh như sau:

```redis
XADD lab:stream:auto * type CREATED orderId 99
```

Lệnh trả ID thực tế do Redis cấp, ví dụ `<milliseconds>-0`. Không lấy một ID minh họa của bài học làm dự đoán chính xác cho phần thời gian được server cấp.

## 4. XRANGE: đọc lịch sử theo chiều cũ đến mới

### Cú pháp

```redis
XRANGE key start end [COUNT count]
```

`start` là **ID nhỏ nhất**, `end` là **ID lớn nhất** cần đọc. Redis trả các entry theo ID **tăng dần**; mặc định cả hai biên đều **bao gồm**. Nếu key không tồn tại hoặc không có entry nào trong khoảng, kết quả là **mảng rỗng**, không phải `nil` của một thao tác đọc một String.

Ví dụ:

```redis
XRANGE lab:stream:history - +
XRANGE lab:stream:history 1700000000120-0 1700000000300-0
XRANGE lab:stream:history 1700000000120-0 1700000000120-0
```

- `-` tượng trưng cho biên thấp nhất có thể; `+` là biên cao nhất có thể. `XRANGE key - +` đọc **toàn bộ entry còn tồn tại** trong Stream.
- Lệnh thứ hai trả các entry `PAID`, `PACKED`, `SHIPPED`.
- Lệnh thứ ba chỉ lấy entry có ID đúng `1700000000120-0` nếu entry đó còn tồn tại.

Một entry có thể có nhiều field; câu trả lời của `XRANGE` gồm **ID và các cặp field–value** theo giao thức Redis. Java client có thể ánh xạ chúng thành một đối tượng `StreamMessage` chứa ID và map nội dung.

### COUNT: hạn chế số entry trả về

```redis
XRANGE lab:stream:history - + COUNT 2
```

Kết quả sẽ bắt đầu bằng hai entry có ID thấp nhất, tức `CREATED` và `PAID`. **`COUNT 2` giới hạn số entry trong phản hồi của lần gọi này**; nó không xóa hai entry, không tạo cursor lưu trên server và không làm thay đổi giới hạn giữ dữ liệu của Stream.

Tránh dùng `XRANGE key - +` không `COUNT` trên Stream lớn trong đường request: Redis phải đọc và truyền tất cả entry hiện có, có thể tạo phản hồi khổng lồ, tăng độ trễ và tiêu thụ heap Java. Thay vì vậy hãy phân trang theo ID.

## 5. XREVRANGE: đọc lịch sử theo chiều mới đến cũ

### Cú pháp và điểm dễ nhầm

```redis
XREVRANGE key end start [COUNT count]
```

`XREVRANGE` trả entry theo thứ tự ID **giảm dần**. Khác `XRANGE`, tham số biên **cao đứng trước, biên thấp đứng sau**. Dấu `+` vẫn chỉ biên cao nhất, dấu `-` chỉ biên thấp nhất.

```redis
XREVRANGE lab:stream:history + -
XREVRANGE lab:stream:history + - COUNT 2
XREVRANGE lab:stream:history 1700000000120-1 1700000000000-0
```

Với dữ liệu mẫu:

| Lệnh | Thứ tự ID được trả |
| --- | --- |
| `XRANGE key - +` | `1700000000000-0`, `1700000000120-0`, `1700000000120-1`, `1700000000300-0` |
| `XREVRANGE key + -` | `1700000000300-0`, `1700000000120-1`, `1700000000120-0`, `1700000000000-0` |
| `XREVRANGE key + - COUNT 2` | `1700000000300-0`, `1700000000120-1` |

Đây là cách tự nhiên để hiện **20 sự kiện gần nhất** trong UI. Lưu ý “gần nhất” ở đây là **ID cao nhất**, không nhất thiết là sự kiện có timestamp nghiệp vụ mới nhất nếu dữ liệu được ghi đến muộn.

### Kết quả khi khoảng không hợp lệ

Nếu biên cao nhỏ hơn biên thấp, không có entry thỏa điều kiện. Ví dụ:

```redis
XREVRANGE lab:stream:history 1700000000000-0 1700000000300-0
```

Không hoán đổi ý nghĩa hai tham số của `XREVRANGE` thành “start rồi end” theo trực giác: luôn kiểm tra **biên trên trước, biên dưới sau**.

## 6. Biên bao gồm và biên loại trừ: nền tảng để phân trang

Mặc định, các biên ID của `XRANGE` và `XREVRANGE` **bao gồm** entry đúng ID tại biên. Có thể đặt tiền tố **`(`** trước một ID để **loại trừ** chính ID đó khỏi phạm vi.

Ví dụ đọc các entry sau `1700000000120-0`:

```redis
XRANGE lab:stream:history (1700000000120-0 +
```

Kết quả có `1700000000120-1` và `1700000000300-0`, nhưng **không có** `1700000000120-0`.

Tương tự, đọc ngược các entry **nhỏ hơn** `1700000000120-1`:

```redis
XREVRANGE lab:stream:history (1700000000120-1 -
```

Kết quả lần lượt là `1700000000120-0` rồi `1700000000000-0`. Dấu `(` ở đây áp dụng cho **biên trên** của truy vấn giảm dần.

**Vì sao cần biên loại trừ?** Nếu trang 1 kết thúc ở ID X, trang 2 bắt đầu từ chính X với biên bao gồm, cùng một entry sẽ xuất hiện ở cả hai trang. Dùng `(X` giúp phân trang tiếp nối mà không lặp lại ID ranh giới.

### Viết tắt ID chỉ có milliseconds

Redis hỗ trợ sử dụng biên ID theo phần milliseconds mà không ghi đủ phần sequence trong một số cú pháp phạm vi. Trong ngữ cảnh phạm vi, biên dưới theo milliseconds được diễn giải bắt đầu từ sequence nhỏ nhất, còn biên trên được mở rộng tới sequence lớn nhất. Ví dụ nếu muốn lấy các entry trong cùng mili giây `1700000000120`:

```redis
XRANGE lab:stream:history 1700000000120 1700000000120
```

Kết quả gồm cả `1700000000120-0` và `1700000000120-1`. Tuy nhiên, khi xây **cursor phân trang**, hãy luôn lưu **đầy đủ ID hai thành phần do Redis trả về**, không chỉ phần milliseconds; nếu không, bạn có thể bỏ sót các entry cùng mili giây hoặc xử lý biên sai.

## 7. Phân trang thuận: đọc cũ đến mới mà không lặp ID

Giả sử giao diện muốn tải hai entry mỗi trang theo thứ tự tăng dần.

**Trang đầu:**

```redis
XRANGE lab:stream:history - + COUNT 2
```

Kết quả dự kiến:

```text
1700000000000-0  CREATED
1700000000120-0  PAID
```

Lưu **ID cuối của trang**: `1700000000120-0`.

**Trang kế tiếp:**

```redis
XRANGE lab:stream:history (1700000000120-0 + COUNT 2
```

Kết quả:

```text
1700000000120-1  PACKED
1700000000300-0  SHIPPED
```

Nếu còn dữ liệu, trang 3 tiếp tục với biên dưới `(1700000000300-0`. Truy vấn trả mảng rỗng khi không còn entry mới trong phạm vi.

Thuật toán:

```text
cursor = "-"                   # Chưa có trang nào
repeat:
    entries = XRANGE(key, cursor, "+", COUNT=pageSize)
    if entries is empty: stop
    xử lý entries theo ID tăng dần
    lastId = entries[-1].id
    cursor = "(" + lastId    # Loại trừ ID cuối của trang vừa đọc
```

**Lưu ý quan trọng:** `+` nghĩa là biên cao không cố định. Nếu producer tiếp tục `XADD` trong khi bạn phân trang, lệnh ở các trang sau có thể thấy thêm entry mới. Đó là hành vi đọc một Stream động, **không** phải ảnh chụp lịch sử tại một thời điểm.

## 8. Phân trang ngược: hiện mới nhất trước

Đây là tình huống thường gặp nhất của UI lịch sử sự kiện.

**Trang đầu:**

```redis
XREVRANGE lab:stream:history + - COUNT 2
```

Kết quả:

```text
1700000000300-0  SHIPPED
1700000000120-1  PACKED
```

Lấy **ID nhỏ nhất trong trang**, tức ID ở **cuối danh sách kết quả**: `1700000000120-1`.

**Trang kế tiếp:**

```redis
XREVRANGE lab:stream:history (1700000000120-1 - COUNT 2
```

Kết quả:

```text
1700000000120-0  PAID
1700000000000-0  CREATED
```

Thuật toán:

```text
upperBound = "+"              # Bắt đầu ở entry mới nhất
repeat:
    entries = XREVRANGE(key, upperBound, "-", COUNT=pageSize)
    if entries is empty: stop
    hiển thị entries theo ID giảm dần
    oldestId = entries[-1].id
    upperBound = "(" + oldestId  # Loại trừ ID cũ nhất của trang vừa đọc
```

**Không** lấy ID đầu của trang làm cursor trang tiếp theo khi đọc ngược: đó là ID **mới nhất**, khiến trang sau có nguy cơ lặp phần tử. Với phân trang ngược, cursor tiếp theo phải dựa trên **ID cuối cùng (nhỏ nhất)** của trang.

### Có cần dùng offset trang như SQL không?

`XRANGE` và `XREVRANGE` không có tham số `OFFSET` để nhảy tới “trang thứ 10.000”. `COUNT` là giới hạn số entry trả về **từ biên ID**. Thiết kế cursor dựa trên ID vừa đúng mô hình Streams vừa tránh phải quét toàn bộ các trang trước chỉ để nhảy theo offset. Nếu sản phẩm cần đi trực tiếp tới ngày cụ thể, có thể tính biên theo timestamp (với các điều kiện bên dưới) hoặc bổ sung chỉ mục riêng.

## 9. Truy xuất lịch sử theo khoảng thời gian

Vì phần đầu của ID thường biểu thị thời gian bằng mili giây, có thể dùng biên ID để truy vấn một khoảng **thời gian ghi vào Stream**:

```redis
XRANGE lab:stream:history 1700000000000 1700000000120
```

Trong mẫu này, truy vấn lấy các entry thuộc các mili giây `1700000000000` đến `1700000000120`, bao gồm cả hai entry cùng mili giây `1700000000120`.

Khi một API nhận đầu vào `fromInclusive` và `toExclusive` là milliseconds, có thể thực hiện theo hai hướng:

- Chuẩn hóa thành biên ID tương ứng và dùng **biên loại trừ** đúng cách khi biên trên không bao gồm.
- Hoặc dùng biên theo milliseconds rồi lọc/cắt ranh giới theo quy tắc thời gian được kiểm thử.

Không tự đổi Unix **giây** thành Stream ID mili giây mà quên nhân 1.000. Ví dụ `1700000000` (giây) và `1700000000000` (mili giây) cách nhau ba chữ số 0, nên dùng nhầm sẽ truy vấn sai khoảng thời gian.

**Giới hạn rất quan trọng:** nếu ứng dụng cung cấp ID thủ công hoặc có event đến muộn, phần milliseconds của ID không nhất thiết bằng `occurredAt` trong payload. `XRANGE` chỉ lọc theo ID của Stream. Nếu bắt buộc lọc đúng timestamp nghiệp vụ, cần tạo index riêng, chẳng hạn Sorted Set theo thời điểm hoặc sử dụng hệ thống lưu trữ/tìm kiếm phù hợp.

### Tránh đảo lẫn thứ tự Redis ID và thứ tự chuỗi văn bản

Ứng dụng không nên dùng so sánh từ điển của **chuỗi ID** làm quy tắc phân trang. Ví dụ so sánh chuỗi `"9-0"` với `"10-0"` có thể cho kết quả khác so sánh số. Hãy dùng cấu trúc tách hai thành phần số hoặc để Redis trực tiếp xử lý biên ID.

## 10. Có thể có lịch sử ổn định khi producer vẫn ghi liên tục không?

**Không nên mặc định `XRANGE` trên nhiều lần gọi là một snapshot nhất quán.** Giữa các trang:

- Producer có thể thêm entry mới với ID cao hơn.
- `XDEL` có thể xóa một entry đã từng xuất hiện.
- `XTRIM` hoặc cơ chế giới hạn `MAXLEN`/`MINID` có thể loại bỏ các entry cũ.
- Client có thể timeout hoặc retry; nếu không ghi nhớ đúng cursor, có thể lặp trang.

### Cố định biên trên cho một lượt quét

Một cách hạn chế các entry **mới thêm sau khi bắt đầu** lọt vào lượt quét thuận là lấy ID cao nhất ban đầu:

```redis
XREVRANGE lab:stream:history + - COUNT 1
```

Giả sử kết quả là `1700000000300-0`. Khi đó:

```redis
XRANGE lab:stream:history - 1700000000300-0 COUNT 2
XRANGE lab:stream:history (1700000000120-0 1700000000300-0 COUNT 2
```

Biên trên cố định giúp bỏ qua những ID được thêm lớn hơn ID đã chốt. Nhưng **không biến dữ liệu thành snapshot**: entry cũ có thể bị xóa/trim trong quá trình quét; một hành vi khôi phục dữ liệu hoặc thay đổi topology cũng cần được xử lý theo hợp đồng hệ thống.

### Xử lý retry và biên cuối

- Lưu cursor ở tầng client kèm stream key, bộ lọc thời gian, chiều sắp xếp và biên đã chốt.
- Chỉ cập nhật cursor sau khi **đã xử lý thành công** trang hiện tại; với xử lý có hiệu ứng bên ngoài, dùng cơ chế idempotency.
- Nếu kết quả ít hơn `COUNT`, thường đã đến cuối phạm vi **tại thời điểm gọi**, nhưng về sau có thể phát sinh dữ liệu mới (trong quét thuận không cố định biên).
- Việc rỗng/trống do xóa dữ liệu giữa các lần gọi không có nghĩa Redis mất khả năng lưu Streams; cần xem chính sách retention và trạng thái Stream.

## 11. Phân biệt XRANGE/XREVRANGE với XREAD và consumer group

Các lệnh có mục đích khác nhau:

| Lệnh | Mục đích | Có thay đổi trạng thái xử lý của consumer group không? |
| --- | --- | --- |
| `XRANGE` | Đọc entry hiện có theo ID tăng dần trong một khoảng. | **Không**. |
| `XREVRANGE` | Đọc entry hiện có theo ID giảm dần trong một khoảng. | **Không**. |
| `XREAD` | Đọc các entry có ID cao hơn ID được chỉ định; có thể chờ bằng `BLOCK`. | Không quản lý PEL của group. |
| `XREADGROUP` | Đọc theo consumer group và trạng thái giao hàng. | **Có** thể tạo/cập nhật trạng thái pending của group. |
| `XACK` | Xác nhận ID đã xử lý trong một group. | Có, ảnh hưởng Pending Entries List (PEL). |

Ví dụ đọc một lần lịch sử:

```redis
XRANGE lab:stream:history - + COUNT 10
```

Ví dụ đọc entry tiếp theo sau một ID trong luồng:

```redis
XREAD COUNT 10 STREAMS lab:stream:history 1700000000120-0
```

`XREAD` đọc các entry có ID **lớn hơn** ID đã chỉ định; `XRANGE` thì mặc định có thể **bao gồm** entry đúng biên. Nếu muốn chờ các entry mới sau một thời điểm, `XREAD BLOCK` có thể phù hợp hơn một vòng `XRANGE` liên tục gây polling.

**Đọc lịch sử bằng `XRANGE` không đánh dấu entry đã được một consumer group xử lý.** Không dùng số entry trả về từ `XRANGE` để suy ra backlog hay pending của group. Cần quan sát `XPENDING`, `XINFO GROUPS` và cơ chế xác nhận phù hợp.

## 12. Lịch sử không nhất thiết còn nguyên: XDEL, XTRIM và retention

Redis Streams không mặc định là nơi lưu lịch sử vĩnh viễn. Ứng dụng có thể xóa entry hoặc cắt bớt để giới hạn bộ nhớ.

### XDEL: xóa một entry theo ID

```redis
XDEL lab:stream:history 1700000000120-0
XRANGE lab:stream:history - +
```

Sau `XDEL`, entry `PAID` không còn xuất hiện trong `XRANGE`. Các entry khác vẫn giữ ID của chúng; Redis **không đánh số lại** các ID liên tiếp sau khi xóa.

`XDEL` có thể không làm dung lượng cấp phát giảm ngay theo đúng byte của entry vì Streams lưu nhiều entry trong cấu trúc nội bộ gộp. Một số tham chiếu pending trong consumer group có thể còn liên quan tới ID đã bị xóa, nên chính sách xóa/retention cần phối hợp với việc tiêu thụ sự kiện.

### XTRIM: cắt theo độ dài hoặc mốc ID

```redis
XTRIM lab:stream:history MAXLEN ~ 1000
```

Đây là ví dụ giới hạn dung lượng theo **số entry** với chế độ gần đúng (`~`). Trên Stream thử nghiệm ít entry, lệnh có thể không xóa gì. Với Streams lớn, `~` cho phép Redis cắt theo ranh giới cấu trúc hiệu quả hơn và **không bảo đảm** độ dài chính xác bằng 1.000 tại mọi thời điểm.

Ví dụ cắt theo ID tối thiểu ở Redis hỗ trợ `MINID`:

```redis
XTRIM lab:stream:history MINID 1700000000120-0
```

Lệnh này loại bỏ các entry có ID **nhỏ hơn** ngưỡng theo ngữ nghĩa của `MINID`. `MINID` là so sánh ID, không kiểm tra field `occurredAt` trong payload. Cú pháp, tùy chọn và phiên bản cần được kiểm chứng trên máy chủ sử dụng.

Producer cũng có thể đặt giới hạn ngay lúc thêm, chẳng hạn:

```redis
XADD lab:stream:bounded MAXLEN ~ 1000 * type TEST value 1
```

Đây là cơ chế **retention**, không phải TTL riêng cho từng entry. `EXPIRE key 86400` làm hết hạn **toàn bộ Stream key**, chứ không tự làm từng entry biến mất sau 24 giờ kể từ khi được thêm.

### Tại sao truy vấn lịch sử có thể trả ít hơn mong đợi?

- Entry chưa bao giờ được ghi hoặc đã bị xóa bằng `XDEL`.
- Stream bị `XTRIM` hoặc lệnh `XADD ... MAXLEN/MINID` giới hạn dung lượng.
- Key Stream đã hết TTL, bị xóa hoặc đang trỏ tới Redis deployment khác.
- Biên ID hoặc chiều `XRANGE`/`XREVRANGE` bị đảo.
- Ứng dụng dùng timestamp sai đơn vị hoặc nhầm thời điểm nghiệp vụ với Stream ID.

Đừng dùng Streams đang bị trim như nguồn lưu trữ duy nhất cho bằng chứng phải giữ lâu dài; nếu cần tính toàn vẹn/bất biến, thiết kế kho lưu trữ phù hợp.

## 13. Quan sát Stream trước khi truy vấn lịch sử

Các lệnh quản trị/chẩn đoán hữu ích:

```redis
XLEN lab:stream:history
XINFO STREAM lab:stream:history
XRANGE lab:stream:history - + COUNT 1
XREVRANGE lab:stream:history + - COUNT 1
TYPE lab:stream:history
MEMORY USAGE lab:stream:history
```

| Lệnh/chỉ số | Câu hỏi được trả lời | Lưu ý |
| --- | --- | --- |
| `XLEN key` | Hiện còn bao nhiêu entry trong Stream? | Không phải tổng số entry từng được ghi trong lịch sử. |
| `XINFO STREAM key` | Metadata như độ dài, entry đầu/cuối, ID sinh gần đây và thông tin cấu trúc. | Các trường cụ thể tùy phiên bản; entry đầu/cuối có thể thay đổi vì trim. |
| `XRANGE key - + COUNT 1` | Entry có ID nhỏ nhất còn tồn tại? | Không nhất thiết là entry đầu tiên từng được tạo. |
| `XREVRANGE key + - COUNT 1` | Entry có ID lớn nhất còn tồn tại? | Không nhất thiết là một timestamp nghiệp vụ lớn nhất. |
| `MEMORY USAGE key` | Redis cấp phát khoảng bao nhiêu bộ nhớ cho key? | Không phải số byte payload thô hay toàn bộ RSS. |
| `INFO memory` | Tải bộ nhớ cấp server. | Không trực tiếp xác định một entry cụ thể chiếm bao nhiêu byte. |

`XINFO STREAM` có thể cho biết `last-generated-id` và các entry đầu/cuối hiện lưu. **`last-generated-id` không đồng nghĩa luôn là một entry còn tồn tại**; entry đó có thể đã bị xóa. Nếu muốn chốt biên trên **entry thực sự còn đọc được**, `XREVRANGE key + - COUNT 1` thường rõ ràng hơn.

### Xem stream rỗng và key không tồn tại

`XRANGE` và `XREVRANGE` trả mảng rỗng khi không có entry phù hợp. `XINFO STREAM` trên key không tồn tại có thể báo lỗi tương ứng. Phân biệt ba tình huống: Stream chưa tạo, Stream hiện rỗng và Stream có entry nhưng truy vấn sai khoảng. Không tự coi một mảng rỗng là bằng chứng kết nối Redis bị lỗi.

## 14. Độ phức tạp, phản hồi lớn và Redis Cluster

Theo mô hình chi phí của Redis, `XRANGE` và `XREVRANGE` có độ phức tạp khoảng **`O(log N + M)`**, trong đó `N` là số entry của Stream và `M` là số entry được trả về. Redis sử dụng cấu trúc có chỉ mục theo ID để tìm vùng bắt đầu rồi duyệt các entry tiếp theo.

Tuy nhiên, `COUNT 20` không đồng nghĩa mọi phản hồi đều có cùng số byte: một entry có thể chứa nhiều field/value lớn. Khi dữ liệu tăng, thời gian mạng và giải mã JSON hoặc map ở Java còn có thể vượt chi phí định vị.

Một số quy tắc:

1. Luôn có **giới hạn trang hợp lý** trong API đọc lịch sử; tránh `XRANGE - +` không giới hạn trên Stream lớn.
2. Đặt giới hạn byte/payload của entry ở tầng producer; không cho phép một sự kiện chứa blob khổng lồ khi chỉ cần metadata.
3. Sử dụng ID làm cursor; không tải toàn bộ Stream về Java rồi `subList` để phân trang.
4. Theo dõi độ dài Stream, kích thước bộ nhớ, p95/p99 latency, số byte phản hồi và lỗi timeout.
5. Khi Stream phục vụ nhiều consumer, kiểm tra cả retention và backlog pending trước khi quyết định cắt dữ liệu.

### Cluster phân vùng theo key, không phải từng entry

Trong Redis Cluster, **toàn bộ entry của một Stream key** thuộc một hash slot do một primary quản lý. Tăng số lượng node không tự chia một Stream nóng thành nhiều phần.

Nếu hệ thống có hàng nghìn tenant hoặc đơn hàng, có thể dùng key riêng `events:order:42`, `events:order:43` để phân phối tải theo key. Với một Stream chung cực nóng, có thể chia thành các Stream shard như `events:shard:0`, `events:shard:1`, kèm quy tắc phân phối và tổng hợp.

**Đánh đổi:** các Stream shard khác nhau không tự cung cấp một thứ tự toàn cục duy nhất. Nếu cần giao diện lịch sử hợp nhất giữa nhiều shard, phải định nghĩa cách merge theo timestamp, ID từ nguồn và tie-breaker, xử lý late events và sự không đồng bộ giữa node. Không mặc nhiên so sánh ID của hai Stream khác nhau để suy ra một thứ tự nghiệp vụ tuyệt đối.

## 15. Ví dụ Java với Lettuce: đọc trang lịch sử

Ví dụ Java đồng bộ dùng Lettuce và Redis thử nghiệm. Ứng dụng có thể truy vấn tối đa 20 entry mới nhất thay vì đọc toàn bộ Stream:

```java
import io.lettuce.core.Limit;
import io.lettuce.core.Range;
import io.lettuce.core.RedisClient;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;

public class StreamHistoryExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:stream:java-history";

            // Producer ghi vài sự kiện bằng ID tự sinh.
            redis.xadd(key, java.util.Map.of("type", "CREATED", "orderId", "42"));
            redis.xadd(key, java.util.Map.of("type", "PAID", "orderId", "42"));
            redis.xadd(key, java.util.Map.of("type", "SHIPPED", "orderId", "42"));

            // Trang đầu: mới nhất tới cũ hơn, không tải toàn bộ Stream.
            List<StreamMessage<String, String>> page = redis.xrevrange(
                    key,
                    Range.<String>unbounded(),
                    Limit.from(0).count(20)
            );

            for (StreamMessage<String, String> message : page) {
                System.out.println(message.getId() + " " + message.getBody());
            }

            if (!page.isEmpty()) {
                String oldestId = page.get(page.size() - 1).getId();

                // Trang kế tiếp: biên trên loại trừ ID cũ nhất của trang trước.
                Range<String> older = Range.from(
                        Range.Boundary.<String>unbounded()
                ).to(Range.Boundary.excluding(oldestId));

                List<StreamMessage<String, String>> nextPage = redis.xrevrange(
                        key, older, Limit.from(0).count(20)
                );
                System.out.println("older page size=" + nextPage.size());
            }
        } finally {
            client.shutdown();
        }
    }
}
```

Các API `Range`, `Limit` và `xrevrange` phụ thuộc phiên bản Lettuce; khi tích hợp hãy đối chiếu chữ ký phương thức của **phiên bản thư viện đang dùng**. Ví dụ tập trung vào cơ chế phân trang: biên trên của trang tiếp theo là **exclusive oldest ID** từ trang trước, không phải một offset số.

Trong hệ thống thật:

- Không tạo `RedisClient` mới cho từng HTTP request; quản lý kết nối và vòng đời client theo ứng dụng.
- Cấu hình timeout, TLS, ACL, điều hướng Redis Cluster và chính sách retry phù hợp.
- Nếu xử lý entry có hiệu ứng bên ngoài, cần lưu checkpoint/cursor **sau khi xử lý thành công** và thiết kế thao tác idempotent. `XRANGE` không tự ghi checkpoint.
- Xác thực đầu vào phân trang từ client (key, ID, `COUNT`, thời gian); không cho phép một request tùy ý đọc lịch sử tenant khác hoặc đặt kích thước trang quá lớn.
- Với nhu cầu đọc nhiều Stream cùng lúc hoặc chờ sự kiện, đánh giá `XREAD`/`XREADGROUP` và kiến trúc consumer riêng, không biến API `XRANGE` thành vòng polling liên tục.

## 16. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `XREVRANGE` trả rỗng dù Stream có dữ liệu. | Đã đặt biên thấp trước biên cao, đảo thứ tự tham số. | Dùng `XREVRANGE key + -`, sau đó thu hẹp theo ID. |
| Phần tử cuối trang trước lặp ở đầu trang sau. | Dùng biên bao gồm cho cursor ranh giới. | Dùng tiền tố `(` trước ID để loại trừ. |
| Trang ngược lặp lại nhiều entry. | Dùng ID **đầu trang** làm cursor thay vì ID cuối trang (nhỏ nhất). | Lấy `page[page.length - 1].id` và dùng làm biên trên exclusive. |
| Hai entry cùng milliseconds bị bỏ sót. | Chỉ giữ phần milliseconds, bỏ sequence trong cursor. | Lưu nguyên ID đầy đủ `ms-seq`. |
| Truy vấn lịch sử theo ngày trả sai khoảng. | Nhầm Unix seconds và milliseconds hoặc nhầm `occurredAt` với ID. | Chuẩn hóa timezone, đơn vị, định nghĩa thời gian và biên. |
| `XRANGE - +` gây timeout/đầy heap Java. | Đọc toàn bộ Stream rất lớn. | Dùng `COUNT` với cursor và giới hạn payload entry. |
| `XLEN` nhỏ hơn số sự kiện từng phát. | Có `XDEL`, `XTRIM`, `MAXLEN` hoặc xóa key. | Xem retention và cách producer ghi. |
| Sự kiện đã xóa vẫn được một consumer group nhắc trong pending. | Trạng thái PEL có thể tồn tại độc lập với payload entry đã xóa. | Xem `XPENDING`, `XINFO GROUPS` và chính sách dọn pending. |
| `XRANGE` không làm số pending giảm. | Lệnh lịch sử không xác nhận consumer group. | Dùng `XACK`/quy trình xử lý group khi thích hợp. |
| Không đọc được key vừa tạo. | Sai endpoint/DB, stream key khác, TTL hết hoặc dữ liệu bị trim. | Kiểm tra `TYPE`, `XLEN`, `XINFO STREAM`, TTL và cấu hình client. |
| Truy vấn nhiều trang thấy dữ liệu thay đổi. | Stream đồng thời có XADD/XDEL/XTRIM. | Chốt biên, dùng cursor ID, nhưng không gọi đó là snapshot tuyệt đối. |
| Redis Cluster có một primary rất nóng. | Một Stream lớn nằm trong một hash slot. | Chia key/shard có chủ đích và thiết kế lại thứ tự hợp nhất. |

## 17. Bài thực hành có đáp án kỳ vọng

### Bài A — Phạm vi và thứ tự

Với một **Stream mới, chưa từng có entry**:

```redis
XADD lab:practice:stream 1700000010000-0 event A
XADD lab:practice:stream 1700000010000-1 event B
XADD lab:practice:stream 1700000010200-0 event C
XADD lab:practice:stream 1700000010300-0 event D

XRANGE lab:practice:stream - + COUNT 3
XREVRANGE lab:practice:stream + - COUNT 3
XRANGE lab:practice:stream 1700000010000 1700000010000
```

Hãy dự đoán ba entry đầu khi đọc thuận, ba entry đầu khi đọc ngược và số entry có cùng phần milliseconds `1700000010000`. Đáp án kỳ vọng lần lượt là **A, B, C**; **D, C, B**; và **2**. Giải thích vì sao chỉ số sequence phân biệt A và B.

### Bài B — Tự tính cursor

Giữ `COUNT 2` với các entry A, B, C, D ở trên:

```redis
XRANGE lab:practice:stream - + COUNT 2
XRANGE lab:practice:stream (1700000010000-1 + COUNT 2

XREVRANGE lab:practice:stream + - COUNT 2
XREVRANGE lab:practice:stream (1700000010200-0 - COUNT 2
```

Trong truy vấn thuận, hai trang lần lượt là **A, B** và **C, D**. Trong truy vấn ngược, hai trang lần lượt là **D, C** và **B, A**. Viết quy tắc chọn ID làm cursor cho hai chiều; giải thích vì sao phải dùng `(`.

### Bài C — Retention và lịch sử bị thiếu

Sau khi hoàn thành bài A/B, thử trên **chính key thử nghiệm**:

```redis
XDEL lab:practice:stream 1700000010000-0
XLEN lab:practice:stream
XRANGE lab:practice:stream - +
XTRIM lab:practice:stream MAXLEN 2
XLEN lab:practice:stream
XRANGE lab:practice:stream - +
```

`XTRIM ... MAXLEN 2` dùng cách cắt chính xác (không có `~`), giữ tối đa hai entry mới nhất còn lại. Quan sát rằng các ID không được đánh lại từ đầu và việc trim ảnh hưởng khả năng truy xuất lịch sử cũ. Không áp dụng lệnh xóa/trim trên Stream production nếu chưa được phép.

### Bài D — Thiết kế API lịch sử cho một đơn hàng

Đề xuất API `GET /orders/{orderId}/events?cursor=...&limit=20` với yêu cầu:

1. Sự kiện mới nhất trước, hỗ trợ tải thêm trang cũ.
2. Không lặp entry giữa hai trang ngay cả khi nhiều entry có cùng milliseconds.
3. Không cho đọc lịch sử của tenant khác.
4. Cần giữ dữ liệu 90 ngày và cảnh báo khi truy vấn vượt thời gian giữ dữ liệu.
5. Cho phép producer ghi liên tục, nhưng giao diện phải giải thích rõ đây không phải snapshot bất biến.

Nêu key pattern, cách kiểm tra `limit`, cách tạo cursor từ ID cuối trang, lệnh `XREVRANGE` phù hợp, chính sách TTL/trim và cách kiểm chứng ID hiện còn trong Stream.

### Câu hỏi tự kiểm tra

1. `XRANGE` và `XREVRANGE` sắp xếp khác nhau thế nào? Thứ tự hai biên của `XREVRANGE` là gì?
2. Ý nghĩa của `-` và `+` trong phạm vi Stream ID?
3. Vì sao `COUNT 20` không tạo cursor ở phía server?
4. Khi đọc ngược, cần dùng ID đầu hay cuối trang để tiếp tục lấy những entry cũ hơn?
5. Vì sao phân trang chỉ bằng phần milliseconds có thể bỏ sót entry?
6. `XRANGE key - +` có đánh dấu entry đã được consumer group xác nhận không?
7. `XREAD STREAMS key id` có bao gồm entry đúng `id` giống `XRANGE key id +` không?
8. `XTRIM MAXLEN ~ 1000` có bảo đảm luôn đúng 1.000 entry không?
9. Vì sao cố định biên ID cao không tạo một snapshot tuyệt đối khi có `XDEL`/`XTRIM`?
10. Nếu sự kiện có `occurredAt` trước thời điểm `XADD` rất lâu, có nên dùng phần milliseconds của Stream ID làm thời gian nghiệp vụ không?

## 18. Tổng kết

**`XRANGE`** đọc các entry đang còn tồn tại theo ID **tăng dần**, còn **`XREVRANGE`** đọc theo ID **giảm dần** và nhận biên **cao trước, thấp sau**. `COUNT` giới hạn số entry của mỗi phản hồi; dấu **`(`** loại trừ ID tại ranh giới và là chìa khóa để phân trang đúng, đặc biệt khi nhiều entry có cùng milliseconds.

Trong ứng dụng Java, nên dùng cursor gồm **Stream ID đầy đủ**, giới hạn kích thước trang, xác định rõ thời gian ghi vào Stream khác với thời gian xảy ra sự kiện, và kiểm tra chính sách `XDEL`/`XTRIM`/TTL. Đọc lịch sử bằng `XRANGE` không thay thế cơ chế chờ sự kiện mới, acknowledgement của consumer group hay kho kiểm toán bền vững. Redis Cluster phân phối theo **key Stream**, không chia các entry của một Stream tự động qua các node; khi phải phân shard, cần thiết kế riêng thứ tự hợp nhất và khả năng phục hồi.
