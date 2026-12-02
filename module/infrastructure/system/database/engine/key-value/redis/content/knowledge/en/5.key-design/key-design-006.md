# Quét không gian khóa bằng SCAN và giới hạn của KEYS trong Redis

Trong Redis, ứng dụng thường truy cập trực tiếp một khóa đã biết như `user:42` hoặc `cache:product:9`. Nhưng công việc quản trị, kiểm kê, di chuyển dữ liệu và dọn cache đôi khi cần tìm **nhiều khóa theo mẫu tên**. Redis có lệnh `KEYS` để trả ngay các khóa khớp mẫu và nhóm lệnh `SCAN` để duyệt từng đợt bằng cursor.

Điểm quan trọng trong **thiết kế khóa** là: `KEYS` dễ dùng nhưng có thể chiếm luồng thực thi lệnh chính lâu trên keyspace lớn; `SCAN` phân nhỏ công việc để Redis còn phục vụ các client khác. Đổi lại, `SCAN` **không tạo ảnh chụp nhất quán** của keyspace, có thể trả trùng khóa, trả trang rỗng và không bảo đảm một lần quét đang diễn ra sẽ phản ánh đầy đủ các thay đổi đồng thời.

Bài này đặt trong mô-đun Redis về cấu trúc String, Hash, Set, Sorted Set, Streams, TTL và lưu bền, làm nền cho việc thiết kế cache, xử lý dữ liệu nhiều khóa, replication, clustering, Java client và chẩn đoán hiệu năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả keyspace và phân biệt truy cập khóa trực tiếp với tìm kiếm khóa theo mẫu.
2. Giải thích vì sao `KEYS` có độ phức tạp O(N) và rủi ro độ trễ trên instance đang phục vụ tải.
3. Thực hiện vòng lặp `SCAN` đúng cách: bắt đầu bằng cursor `0`, dùng cursor trả về cho lần tiếp theo và dừng khi cursor trở về `0`.
4. Sử dụng các tùy chọn `MATCH`, `COUNT` và `TYPE`, đồng thời hiểu giới hạn của từng tùy chọn.
5. Thiết kế tác vụ quét chịu được khóa bị xóa/thêm/sửa, trang rỗng và kết quả trùng lặp.
6. Phân biệt `SCAN` với `HSCAN`, `SSCAN`, `ZSCAN`.
7. Hiểu phạm vi quét trên Redis standalone, Redis Cluster và khi dùng Java client.
8. Chọn cách xử lý phù hợp nếu nghiệp vụ yêu cầu danh sách khóa chính xác, có thứ tự hoặc snapshot nhất quán.

## 2. Keyspace và cách đặt tên khóa

**Keyspace** là tập khóa thuộc một Redis database logic trên instance được xét. Mỗi khóa trỏ tới một giá trị có kiểu như String, Hash, List, Set, Sorted Set hoặc Stream. Trong Redis standalone, có thể có nhiều database logic; ở Redis OSS Cluster thông thường chỉ dùng database `0` và mỗi primary sở hữu một phần các hash slot.

Ví dụ một hệ thống bán hàng:

```text
user:42                     -> Hash
user:81                     -> Hash
session:token-A7            -> String, TTL
cache:product:9             -> String, TTL
cache:product:10            -> String, TTL
cart:{42}:items             -> Hash
leaderboard:weekly          -> Sorted Set
stream:orders               -> Stream
```

Các dấu `:` trong tên là **quy ước đặt tên ở lớp ứng dụng**, không tự tạo thư mục hoặc chỉ mục thứ cấp. Lệnh `GET user:42` cũng không thể thay cho `HGETALL user:42` nếu `user:42` là Hash.

Thường không cần duyệt keyspace để phục vụ truy vấn trực tuyến. Ví dụ, nếu muốn lấy giỏ hàng của người dùng `42`, ứng dụng nên tạo được tên khóa `cart:{42}:items` từ ID rồi gọi lệnh trực tiếp. Việc phải “tìm tất cả khóa có tên gần giống” trong đường request thường là dấu hiệu cần xem lại thiết kế dữ liệu.

## 3. `KEYS`: đơn giản nhưng có giới hạn lớn

Cú pháp:

```text
KEYS pattern
```

Ví dụ trong môi trường thực hành:

```bash
redis-cli KEYS 'cache:product:*'
```

Redis trả danh sách khóa trên **instance/database được hỏi** mà tên khớp mẫu dạng glob. Một số ký hiệu phổ biến:

| Ký hiệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `*` | Khớp chuỗi bất kỳ, kể cả rỗng | `user:*` |
| `?` | Khớp một ký tự | `cart:?` |
| `[abc]` | Khớp một ký tự thuộc tập | `item:[ab]` |
| `[0-9]` | Khớp một ký tự trong khoảng | `product:[0-9]` |

Đây là **glob pattern**, không phải biểu thức chính quy (regex), và không tự hiểu rằng dấu `:` phân cách các cấp thư mục. `KEYS 'user:*'` có thể khớp `user:42` và `user:42:settings`.

### 3.1. Vì sao `KEYS` nguy hiểm trên keyspace lớn?

`KEYS` thường phải duyệt **toàn bộ keyspace** để kiểm tra mẫu, nên độ phức tạp là **O(N)** với N là số khóa trong database được xét. Redis thực thi phần lớn lệnh dữ liệu trong luồng chính; khi `KEYS` quét một tập khóa rất lớn, các lệnh khác có thể phải chờ lượt.

Chi phí không chỉ nằm ở việc dò tên. Nếu mẫu khớp hàng trăm nghìn khóa, Redis còn phải xây dựng và trả một phản hồi rất lớn, làm tăng bộ nhớ tạm và băng thông mạng.

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis (đường thực thi lệnh)
    participant B as Client B
    A->>R: KEYS *
    Note over R: Quét keyspace và xây dựng kết quả<br/>có thể kéo dài khi N lớn
    B->>R: GET session:abc
    Note over B,R: Yêu cầu B có thể bị tăng độ trễ
    R-->>A: Toàn bộ danh sách khóa
    R-->>B: Giá trị session
```

**Không dùng `KEYS *` để kiểm kê theo lịch hoặc tìm cache trong đường request trên instance production có nhiều khóa.** Lệnh có thể hữu ích khi đang debug một database thực hành rất nhỏ, môi trường tách biệt hoặc dưới điều kiện đã kiểm soát; dù mẫu chỉ khớp vài khóa, Redis vẫn có thể phải duyệt rất nhiều khóa.

### 3.2. `KEYS` có giải quyết được vấn đề nhất quán không?

`KEYS` trả danh sách theo một lần thực thi lệnh, nên những lệnh khác không chen vào giữa quá trình xử lý lệnh đó trong kiến trúc thực thi Redis OSS thông dụng. Nhưng kết quả `KEYS` không biến thành snapshot bất biến: ngay sau khi trả về, khóa có thể đã bị xóa, hết TTL hoặc đổi kiểu.

Kể cả khi bạn chấp nhận chi phí `KEYS`, các bước “lấy danh sách rồi xử lý từng khóa” vẫn cần ứng phó với thay đổi xảy ra **sau** lệnh liệt kê.

## 4. `SCAN`: duyệt tăng dần bằng cursor

Cú pháp tổng quát:

```text
SCAN cursor [MATCH pattern] [COUNT count] [TYPE type]
```

`SCAN` trả **hai phần**:

1. **Cursor mới** để tiếp tục duyệt trong lần gọi tiếp theo.
2. **Danh sách khóa** được tìm thấy trong lượt hiện tại, có thể rỗng.

Quy tắc vòng lặp:

```text
cursor = "0"
do:
    (cursor, keys) = SCAN cursor ...
    xử_lý_từng_khóa(keys)
while cursor != "0"
```

Giá trị cursor cần được coi là **opaque token**: sử dụng đúng giá trị Redis trả về, không tự cộng 1, không suy ra vị trí hay phần trăm tiến độ từ số cursor.

```mermaid
flowchart TD
    Start["cursor = 0"] --> Call["SCAN cursor MATCH ... COUNT ..."]
    Call --> Page["Nhận nextCursor và danh sách keys"]
    Page --> Work["Xử lý từng khóa, cho phép danh sách rỗng"]
    Work --> Decision{"nextCursor = 0?"}
    Decision -->|"Không"| Next["cursor = nextCursor"]
    Next --> Call
    Decision -->|"Có"| End["Kết thúc lượt quét"]
```

**Một cursor trả về bằng `0` báo rằng vòng quét đã hoàn tất**, kể cả khi lượt cuối trả thêm khóa. Phải xử lý trang cuối trước khi dừng.

### 4.1. Ví dụ thao tác bằng `redis-cli`

Tạo bộ dữ liệu nhỏ trong Redis thực hành:

```bash
redis-cli SET demo:scan:cache:1 "A"
redis-cli SET demo:scan:cache:2 "B"
redis-cli SET demo:scan:cache:3 "C"
redis-cli HSET demo:scan:user:42 name "Linh"
redis-cli HSET demo:scan:user:81 name "An"
redis-cli SET other:note "outside"
```

Bắt đầu quét:

```bash
redis-cli SCAN 0 MATCH 'demo:scan:*' COUNT 2
```

Kết quả thực tế có thể tương tự (chỉ để minh họa):

```text
1) "5"
2) 1) "demo:scan:cache:1"
   2) "demo:scan:user:42"
```

Sau đó dùng **cursor được Redis trả về**, ví dụ `5`:

```bash
redis-cli SCAN 5 MATCH 'demo:scan:*' COUNT 2
```

Cần lặp cho tới khi phần cursor của kết quả là `"0"`. Danh sách, cursor và thứ tự trả về trong ví dụ **không cố định**; chúng phụ thuộc số khóa khác, cấu trúc bảng băm, thời điểm quét và phiên bản Redis. Không ghi cứng `5` trong chương trình thực tế.

### 4.2. Một trang rỗng không có nghĩa đã hết khóa

Giả sử kết quả:

```text
1) "14"
2) (empty array)
```

Cursor `14` **chưa phải 0**, vì thế vẫn phải gọi `SCAN 14 ...`. Điều này thường gặp khi Redis xem một nhóm khóa nhưng không khóa nào khớp `MATCH`, hoặc khi lọc `TYPE`.

Sai lầm điển hình:

```text
Nếu keys.length == 0:
    break  # SAI: có thể bỏ sót các trang tiếp theo!
```

Cách đúng: điều kiện kết thúc là **cursor trả về bằng `0`**, không phải số khóa của một trang.

## 5. Những bảo đảm và giới hạn của một vòng quét

### 5.1. `SCAN` không phải snapshot

Trong khi một tác vụ quét chạy, các client khác có thể thêm, xóa, đổi tên khóa hoặc đặt TTL. Redis không “đóng băng” keyspace cho toàn bộ lượt `SCAN`.

Với **một lượt quét hoàn chỉnh**, những bảo đảm quan trọng là:

- Khóa tồn tại **liên tục trong toàn bộ khoảng từ đầu đến cuối lượt quét** được kỳ vọng sẽ xuất hiện ít nhất một lần.
- Khóa **không tồn tại ở bất kỳ thời điểm nào trong cả lượt quét** sẽ không được trả về.
- Khóa **được tạo hoặc bị xóa trong lúc quét** có thể xuất hiện hoặc không.
- Một khóa **có thể được trả lại nhiều lần**; ứng dụng phải chấp nhận kết quả trùng.

Các bảo đảm về tồn tại liên tục áp dụng cho việc duyệt tập không bị thay đổi trong suốt lượt; khi kết hợp `MATCH` hay `TYPE`, cũng cần xem các điều kiện lọc có được giữ ổn định không.

Ví dụ cache `cache:product:9` có thể được quét ở lượt thứ nhất, hết TTL sau đó, và không còn tồn tại khi worker cố `GET` ở lượt xử lý. Điều đó là bình thường; kiểm tra khóa/kiểu trước khi thao tác và xử lý trường hợp khóa đã biến mất.

### 5.2. `SCAN` không tự loại trùng, sắp xếp hoặc phân trang ổn định

`SCAN` không hứa:

- Danh sách kết quả được sắp xếp theo tên khóa.
- Mỗi khóa chỉ xuất hiện đúng một lần.
- Mỗi lần gọi trả đúng `COUNT` khóa.
- Khi nhận một cursor và gọi lại sau một thời gian dài, kết quả tương đương trang tiếp theo của một snapshot đã chụp trước đó.
- Có khả năng đọc một snapshot chính xác trong lúc các client khác cập nhật dữ liệu.

Nếu cần duyệt **đúng một lần theo tập khóa cố định** cho một tác vụ có ý nghĩa nghiệp vụ, nên thiết kế một tập đối tượng có quản lý riêng hoặc sử dụng cơ chế snapshot/phối hợp phù hợp thay vì dựa duy nhất vào `SCAN`.

### 5.3. Có thể xuất hiện trang rất lớn

`SCAN` được thiết kế để quét tăng dần, nhưng hành vi cụ thể còn phụ thuộc cấu trúc dữ liệu bên trong. `COUNT` chỉ là gợi ý; trong một số trường hợp có thể trả về nhiều phần tử hơn số `COUNT` được yêu cầu, đặc biệt với cấu trúc lưu trữ gọn hoặc tập nhỏ.

**Tư duy đúng:** Đặt `COUNT` để điều chỉnh chi phí mỗi lượt; không dùng `COUNT` như một giới hạn cứng của số khóa hoặc kích thước phản hồi.

## 6. Các tùy chọn `MATCH`, `COUNT` và `TYPE`

### 6.1. `MATCH`: lọc theo tên khóa

```bash
redis-cli SCAN 0 MATCH 'user:*' COUNT 100
redis-cli SCAN 0 MATCH 'cache:product:*' COUNT 100
```

`MATCH` dùng cú pháp glob như `KEYS`. Redis quét các vị trí dữ liệu rồi chọn những khóa khớp mẫu theo khả năng triển khai; **không nên mặc định `MATCH` làm lượt quét chỉ phải xem những khóa có tiền tố đó**. Trong Redis Cluster có các tối ưu đặc biệt theo hash tag ở những phiên bản phù hợp, nhưng quy tắc an toàn chung vẫn là xem `SCAN` như một lần duyệt phạm vi keyspace của node được hỏi.

Do quá trình lọc, một trang có thể chỉ có 0–3 khóa phù hợp dù `COUNT 100`; điều này không có nghĩa Redis đã kiểm tra đúng 100 khóa khớp mẫu.

### 6.2. `COUNT`: gợi ý lượng công việc mỗi lời gọi

```bash
redis-cli SCAN 0 COUNT 10
redis-cli SCAN 0 COUNT 200
redis-cli SCAN 0 MATCH 'cache:*' COUNT 1000
```

Giá trị `COUNT` lớn có thể giảm số round-trip nhưng cũng có thể tăng khối lượng xử lý và kích thước phản hồi của từng lần gọi. Giá trị nhỏ tăng số lần gọi, độ trễ mạng và tổng thời gian tác vụ nhưng thường giúp phân bổ tải đều hơn.

Nên thử từ mức vừa phải, ví dụ `COUNT 100` hoặc `COUNT 500`, sau đó đo theo workload thật. Đây là **điểm bắt đầu để thử nghiệm**, không phải thông số tối ưu cho mọi dataset. Một vòng quét hoàn chỉnh vẫn có tổng chi phí phụ thuộc số khóa.

### 6.3. `TYPE`: lọc kiểu của giá trị Redis

Ở các phiên bản Redis hỗ trợ tùy chọn `TYPE` của `SCAN` (ví dụ Redis 6 trở lên), có thể chỉ nhận khóa có kiểu cụ thể:

```bash
redis-cli SCAN 0 MATCH 'demo:scan:*' COUNT 100 TYPE hash
redis-cli SCAN 0 MATCH 'cache:*' COUNT 100 TYPE string
```

Một số tên kiểu thường dùng:

| Giá trị `TYPE` | Kiểu giá trị Redis |
| --- | --- |
| `string` | String |
| `hash` | Hash |
| `list` | List |
| `set` | Set |
| `zset` | Sorted Set |
| `stream` | Stream |

`TYPE hash` lọc **khóa chứa Hash**, không lọc field bên trong Hash. Để quét các field của một Hash đã biết, dùng `HSCAN`, được trình bày ở phần sau.

`MATCH` và `TYPE` giúp giảm dữ liệu **trả về**, nhưng không nên hiểu rằng Redis đã tạo chỉ mục tìm kiếm thứ cấp theo kiểu hoặc tiền tố. Nếu cần tìm kiếm theo thuộc tính nghiệp vụ, ví dụ mọi sản phẩm có `category=keyboard`, hãy thiết kế chỉ mục ứng dụng thích hợp thay vì quét hết keyspace rồi đọc từng Hash.

## 7. Dùng `redis-cli --scan` cho công việc thủ công

Khi chỉ cần xem các khóa trên một instance, công cụ dòng lệnh có thể điều khiển cursor thay bạn:

```bash
redis-cli --scan
redis-cli --scan --pattern 'demo:scan:*'
redis-cli -h 127.0.0.1 -p 6379 --scan --pattern 'cache:product:*'
```

`redis-cli --scan` có thể được dùng trong hoạt động kiểm kê/thăm dò tăng dần. Tuy nhiên:

- Nó không biến kết quả quét thành snapshot nhất quán.
- Nếu keyspace rất lớn, việc in toàn bộ khóa ra terminal hoặc ghi file khổng lồ vẫn tốn I/O và thời gian.
- Trường hợp quét qua một Redis Cluster cần xác định node, slot và phạm vi được quét; `--scan` từ một kết nối không đương nhiên tổng hợp cả Cluster.
- Khi mở terminal có quyền truy cập các khóa nhạy cảm, tránh lưu danh sách key chứa định danh hoặc thông tin bí mật vào log không kiểm soát.

Trong Docker Compose với service `redis`:

```bash
docker compose exec -T redis redis-cli --scan --pattern 'demo:scan:*'
```

`-T` tắt cấp phát pseudo-TTY của `docker compose exec`, thuận tiện khi lấy output bằng lệnh ngoài container. Nếu Redis bật ACL hoặc TLS, cần cấu hình xác thực/kết nối phù hợp.

## 8. Chi phí hiệu năng: `SCAN` giải quyết gì và chưa giải quyết gì?

### 8.1. So sánh định tính

| Khía cạnh | `KEYS pattern` | `SCAN cursor ...` |
| --- | --- | --- |
| Cách trả kết quả | Trả danh sách phù hợp sau một lệnh | Trả từng đợt, cần lặp cursor |
| Độ phức tạp | O(N) cho một lệnh, N là số khóa được duyệt | O(1) cho mỗi lời gọi theo trung bình, O(N) cho lượt quét hoàn chỉnh; có ngoại lệ cho lượt đơn |
| Tác động đến luồng lệnh chính | Có thể chặn lâu trong một lệnh lớn | Phân nhỏ công việc để xen kẽ xử lý lệnh khác |
| Kích thước phản hồi | Có thể rất lớn | Thường phân nhỏ hơn, nhưng `COUNT` không là giới hạn cứng |
| Khóa thay đổi trong lúc làm | Thay đổi sau lệnh có thể ảnh hưởng bước xử lý tiếp theo | Các thay đổi trong vòng lặp có thể gây thêm/bớt/trùng kết quả |
| Mức phù hợp | Debug keyspace nhỏ, thao tác có kiểm soát | Duyệt, kiểm kê, dọn dẹp tăng dần |
| Kết quả có thứ tự ổn định | Không bảo đảm thứ tự | Không bảo đảm thứ tự |

`SCAN` **giảm thời gian chiếm luồng chính trong mỗi lượt**, nhưng không miễn phí. Nếu mỗi giây có hàng chục job `SCAN` đồng thời trên hàng triệu khóa, tổng CPU, network và băng thông bộ nhớ vẫn đáng kể.

### 8.2. Điều chỉnh tốc độ quét

Một tác vụ kiểm kê chạy dài nên có **ngân sách tài nguyên**:

1. Chọn `COUNT` khởi đầu vừa phải.
2. Giới hạn số vòng `SCAN` hoặc số khóa xử lý mỗi khoảng thời gian.
3. Để các request nghiệp vụ vẫn có cơ hội được phục vụ; nếu cần, thêm khoảng nghỉ có kiểm soát giữa các batch ở phía client.
4. Xử lý khóa theo từng lô nhỏ, tránh giữ toàn bộ danh sách trong RAM ứng dụng.
5. Theo dõi thời gian lệnh, round-trip, CPU, network, memory và p95/p99 latency trong lúc quét.
6. Khi có nhiều node, điều tiết tải **theo từng node**, tránh dồn các job vào một primary.

Có thể quan sát:

```bash
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO clients
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

`SLOWLOG` tập trung vào thời gian thực thi lệnh ở server, không bao gồm toàn bộ thời gian mạng; nếu `SLOWLOG` ít mục nhưng client bị chậm, vẫn cần đo round-trip và tải hệ thống. Công cụ latency monitor cần được bật để có dữ liệu hữu ích.

## 9. Thiết kế một tác vụ quét an toàn khi dữ liệu thay đổi

Giả sử muốn dọn các khóa cache cũ theo quy ước `cache:temporary:*`. Không nên viết vòng lặp với giả định mỗi khóa chỉ xuất hiện một lần và luôn tồn tại khi worker xử lý.

Mẫu xử lý khái niệm:

```text
cursor = "0"
do:
    (nextCursor, keys) = SCAN cursor MATCH "cache:temporary:*" COUNT 200

    for key in keys:
        # Bước xử lý phải có thể chạy lặp
        # và chịu được khóa đã hết TTL/đổi trạng thái.
        if phù_hợp_quy_tắc_kinh_doanh(key):
            xử_lý_idempotent(key)

    cursor = nextCursor
while cursor != "0"
```

Các nguyên tắc quan trọng:

- **Idempotent:** xử lý hai lần một khóa không gây sai kết quả. Ví dụ ghi lại metadata với khóa định danh ổn định hoặc thao tác `UNLINK` khóa đã xác nhận cần xóa; nếu khóa đã không còn, thao tác xóa lần sau vẫn có thể được coi là hoàn tất.
- **Kiểm tra lại điều kiện:** tên khóa khớp mẫu chưa chắc nội dung hiện tại còn đúng mục tiêu dọn dẹp, vì khóa có thể đã được thay mới, hết TTL hoặc đổi kiểu.
- **Đừng dựa vào thứ tự quét:** một khóa có thể xuất hiện sớm hoặc muộn; không phân trang cho UI bằng cursor `SCAN` nếu cần thứ tự ổn định.
- **Giới hạn số khóa xử lý trong batch:** nếu mỗi khóa lại gọi nhiều lệnh tốn kém, tổng thời gian có thể vượt yêu cầu vận hành.
- **Ghi lại tiến độ nghiệp vụ riêng:** cursor không đại diện cho “đã xử lý chính xác N khóa”; việc khởi động lại job sau lỗi có thể cần quét lại và khử trùng lặp bằng trạng thái riêng.

### 9.1. Không mặc định quét và xóa là một thao tác nguyên tử

Ví dụ nếu worker thực hiện:

```text
SCAN ... -> nhận cache:temporary:42
GET cache:temporary:42 -> giá trị cũ
# client khác ghi giá trị mới vào cache:temporary:42
UNLINK cache:temporary:42
```

Lệnh `UNLINK` sẽ xóa **giá trị mới**, dù worker đã kiểm tra giá trị cũ trước đó. Đây là race condition dạng *time-of-check to time-of-use*. Muốn xóa có điều kiện dựa trên nội dung, phiên bản hoặc timestamp, cần thiết kế thao tác kiểm tra–xóa nguyên tử phù hợp, ví dụ script/Redis Functions hoặc cơ chế giao dịch/`WATCH`.

Bài tập thực tế nên dùng tiền tố `demo:*` trên Redis dành riêng cho lab. Các lệnh xóa hàng loạt như `FLUSHDB`, `FLUSHALL` hoặc vòng lặp `UNLINK` theo mẫu chỉ được dùng khi **đã xác định đúng instance và dữ liệu mục tiêu**.

### 9.2. `UNLINK` và `DEL` trong job dọn dẹp

- `DEL key` xóa khóa và giải phóng bộ nhớ trên đường thực thi lệnh; chi phí có thể tăng nếu giá trị chứa rất nhiều phần tử.
- `UNLINK key` tách khóa ra khỏi keyspace và có thể chuyển phần giải phóng bộ nhớ của đối tượng phức tạp sang background lazy-free, giúp giảm thời gian chặn trong nhiều trường hợp.

Không nên gọi hàng nghìn `UNLINK` trong một request trực tuyến; hãy dùng lô nhỏ, điều tiết và kiểm tra latency. Nếu mục tiêu chỉ là **cache tự hết hạn**, đặt TTL phù hợp thường đơn giản và ít rủi ro hơn một job quét-xóa định kỳ.

## 10. Redis Cluster: `SCAN` chạy ở phạm vi node

Trong Redis OSS Cluster, các khóa được phân phối giữa các **primary** theo 16.384 hash slot. `SCAN` là lệnh duyệt keyspace trên **node đang nhận lệnh**, không tự gom dữ liệu từ tất cả primary.

```mermaid
flowchart TB
    App["Công cụ kiểm kê / ứng dụng Java"] --> A["Primary A<br/>phần slot A"]
    App --> B["Primary B<br/>phần slot B"]
    App --> C["Primary C<br/>phần slot C"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
    A --- Label["Muốn kiểm kê toàn Cluster:<br/>duyệt keyspace trên từng primary"]
```

Các hệ quả:

1. Muốn quét toàn bộ **tập khóa logic** của Cluster, cần khám phá topology và **duyệt từng primary đang giữ slot**.
2. Mỗi node có **cursor SCAN riêng**; cursor lấy từ node A không nên dùng để tiếp tục quét node B.
3. Đừng mặc định `redis-cli -c --scan` từ một endpoint sẽ tự duyệt toàn bộ Cluster. Chế độ `-c` chủ yếu hỗ trợ chuyển hướng lệnh có key, trong khi `SCAN` không mang một key cụ thể để định tuyến giữa mọi shard.
4. Tránh quét cả primary lẫn replica để thống kê khóa logic: như vậy có thể **đếm lặp bản sao**. Replica cũng có thể trễ so với primary.
5. Khi có **resharding, failover** hoặc thay đổi topology trong lúc quét, các khóa có thể di chuyển giữa primary. Chỉ quét từng node một lần không tạo snapshot nguyên tử toàn Cluster; cần chấp nhận bất định hoặc phối hợp job theo yêu cầu chính xác.
6. Các khóa chia sẻ hash tag có thể thuộc cùng hash slot. Điều này giúp thiết kế những thao tác nhiều khóa, nhưng không mặc định làm truy vấn liệt kê trên toàn Cluster trở thành một truy vấn toàn cục duy nhất.

Để xem topology tại một node Cluster:

```bash
redis-cli -c -p 7000 CLUSTER NODES
redis-cli -c -p 7000 CLUSTER SLOTS
```

Các lệnh trên chỉ áp dụng khi Redis đang chạy **ở chế độ Cluster**. Cổng `7000` chỉ là ví dụ của một node lab.

### 10.1. Có thể dùng `SCAN` để kiểm kê chính xác toàn Cluster không?

Nếu dữ liệu tiếp tục đổi, không có bảo đảm snapshot chính xác chỉ bằng cách duyệt các primary lần lượt. Với yêu cầu báo cáo đối soát bắt buộc đầy đủ ở một thời điểm, nên xem xét thiết kế riêng, chẳng hạn:

- Duy trì **chỉ mục đối tượng** được cập nhật đồng bộ với thao tác nghiệp vụ, kèm cơ chế kiểm chứng.
- Tạo **snapshot** hoặc cơ chế phối hợp giảm thay đổi ở nguồn dữ liệu, theo yêu cầu vận hành.
- Ghi nhận chuỗi sự kiện vào hệ thống phù hợp để xây báo cáo có phiên bản/trạng thái rõ ràng.

Lựa chọn phụ thuộc chi phí và yêu cầu nhất quán của ứng dụng, không có một câu lệnh `SCAN` đơn lẻ thay thế được toàn bộ thiết kế này.

## 11. `HSCAN`, `SSCAN`, `ZSCAN`: quét phần tử trong một cấu trúc dữ liệu

`SCAN` làm việc với **tên khóa của database**. Nếu đã biết một khóa phức hợp và muốn duyệt các phần tử bên trong, dùng nhóm lệnh có phạm vi riêng:

| Lệnh | Phạm vi | Nội dung trả về |
| --- | --- | --- |
| `SCAN` | Keyspace của Redis database/node | Tên khóa |
| `HSCAN key cursor` | Một Hash | Cặp field và value |
| `SSCAN key cursor` | Một Set | Các member |
| `ZSCAN key cursor` | Một Sorted Set | Cặp member và score |

Ví dụ trong Redis lab:

```bash
redis-cli HSET demo:hash f1 a f2 b f3 c
redis-cli SADD demo:set red green blue
redis-cli ZADD demo:zset 100 alice 150 bob 120 linh

redis-cli HSCAN demo:hash 0 MATCH 'f*' COUNT 2
redis-cli SSCAN demo:set 0 MATCH '*e*' COUNT 2
redis-cli ZSCAN demo:zset 0 MATCH 'a*' COUNT 2
```

Mỗi lệnh trả cursor và phần tử để tiếp tục quét. Với Hash, đối tượng được quét là **field** trong Hash; với Set là **member**; với Sorted Set là **member/score**. Không nên nhầm `HSCAN user:42 0` với việc tìm mọi **key** bắt đầu bằng `user:42`.

Nhóm lệnh này có quy tắc cursor tương tự `SCAN`: có thể trả trùng hoặc trả hết phần tử trong một lần ở các encoding nhỏ; `COUNT` không phải giới hạn cứng. Với cấu trúc đang thay đổi liên tục, cần xử lý kết quả theo ngữ nghĩa nghiệp vụ thay vì giả định snapshot.

### 11.1. Khi nào không cần dùng nhóm `*SCAN`?

Nếu dữ liệu nhỏ và việc lấy trọn giá trị là hợp lý, các lệnh như `HGETALL`, `SMEMBERS` hay `ZRANGE` có thể đơn giản hơn. Nhưng với cấu trúc lớn, chúng có thể trả phản hồi khổng lồ hoặc giữ luồng xử lý lệnh lâu. Khi cần duyệt tăng dần, `HSCAN`/`SSCAN`/`ZSCAN` thường phù hợp hơn.

Ngoài ra, nếu bạn biết field cụ thể của Hash, vẫn nên dùng `HGET key field` thay vì `HSCAN` toàn bộ. Cũng như ở keyspace, **truy cập trực tiếp luôn nên được ưu tiên khi đã biết định danh**.

## 12. Ví dụ Java với Lettuce: duyệt keyspace theo từng trang

Dưới đây là ví dụ dành cho Redis standalone dùng Lettuce. Ứng dụng đã có dependency `lettuce-core` tương thích và có thể kết nối tới Redis local trên `127.0.0.1:6379`.

```java
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisScanExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            ScanArgs scanArgs = ScanArgs.Builder
                    .matches("demo:scan:*")
                    .limit(100);

            ScanCursor cursor = ScanCursor.INITIAL;

            do {
                KeyScanCursor<String> page =
                        commands.scan(cursor, scanArgs);

                for (String key : page.getKeys()) {
                    // Nhiệm vụ thực tế phải xử lý được duplicate
                    // và khóa vừa hết TTL hoặc đổi trạng thái.
                    System.out.println(key);
                }

                cursor = page;
            } while (!cursor.isFinished());
        } finally {
            client.shutdown();
        }
    }
}
```

Ý chính của ví dụ:

- `ScanCursor.INITIAL` là điểm bắt đầu; client truyền lại cursor do lời gọi trước trả về.
- `limit(100)` chỉ là `COUNT` hint, không bảo đảm 100 khóa/trang.
- `page.getKeys()` có thể rỗng ngay cả khi `page.isFinished()` chưa đúng.
- In từng khóa là thao tác minh họa; trong nghiệp vụ thực, cần xử lý idempotent, giới hạn tải và kiểm tra khóa có còn tồn tại hay không.
- Đoạn mã **không tự quét toàn Redis Cluster**. Với Cluster, cần dùng Redis Cluster-aware client và chiến lược quét từng node phù hợp với API/version của thư viện.

Nếu dùng Jedis hoặc Spring Data Redis, API cursor có thể khác nhưng các bảo đảm của `SCAN` ở phía Redis vẫn giữ nguyên.

## 13. Một ví dụ thiết kế: kiểm kê cache theo prefix

**Yêu cầu:** hệ thống có hàng triệu khóa cache sản phẩm, mỗi khóa có dạng `cache:product:<id>` và TTL riêng. Nhóm vận hành muốn ước lượng số khóa cache hiện còn để quan sát xu hướng, nhưng không muốn ảnh hưởng p99 latency của request.

### 13.1. Phương án dễ sai

```bash
redis-cli KEYS 'cache:product:*'
```

Lệnh chỉ trả kết quả khi đã quét keyspace và tập hợp phản hồi. Trên instance nhiều khóa, nó có thể gây độ trễ và truyền lượng dữ liệu rất lớn. Đếm dòng kết quả cũng không giải quyết được vấn đề chi phí liệt kê.

### 13.2. Phương án duyệt tăng dần

- Dùng `SCAN cursor MATCH 'cache:product:*' COUNT 200`.
- Đọc từng trang, xử lý tên khóa và lặp đến cursor `0`.
- Không đưa toàn bộ danh sách vào RAM của ứng dụng.
- Throttle batch để giới hạn lượng tải lên Redis.
- Với Cluster, quét từng primary, tổng hợp theo thời điểm và ghi rõ sai số do các khóa thay đổi.
- Nếu cần **số khóa của toàn database** và không cần lọc prefix, xem `DBSIZE` (theo phạm vi database/node) hoặc `INFO keyspace` thay vì liệt kê tên.

**Lưu ý về độ chính xác:** số khóa đếm được từ `SCAN` là **kết quả quan sát trong một khoảng thời gian**; nếu khóa đang hết hạn/tạo mới, có thể bị đếm trùng hoặc bỏ qua. Nếu chỉ cần metric gần đúng, gọi nó là “ước lượng kiểm kê” và theo dõi xu hướng. Nếu cần số chính xác tại thời điểm xác định, phải thiết kế cách đo/đồng bộ khác.

### 13.3. Nếu mục đích là tìm kiếm cache theo thuộc tính

Giả sử nghiệp vụ muốn tìm “mọi sản phẩm thuộc danh mục bàn phím đang được cache”. Tên khóa `cache:product:<id>` không có thông tin danh mục. Quét toàn keyspace, đọc từng giá trị JSON rồi lọc là thiết kế thiếu hiệu quả.

Một hướng là duy trì Set `cache:category:keyboard:productIds` hoặc chỉ mục nghiệp vụ khác, với thao tác cập nhật/TTL phù hợp. Khi muốn lấy ID của danh mục, truy cập trực tiếp chỉ mục thay vì dò tên từng khóa. Cần xử lý tình huống chỉ mục và dữ liệu cache hết hạn khác nhau, vì Redis không tự giữ các chỉ mục ứng dụng đồng bộ.

## 14. Các lỗi phổ biến và cách sửa

| Triệu chứng hoặc lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Lặp `SCAN 0` mãi nhưng kết quả giống nhau | Mỗi lần đều bắt đầu vòng quét mới | Truyền **cursor được trả về**, không lặp cursor `0` |
| Gặp trang rỗng thì kết thúc | Nhầm “hết kết quả trang” với “kết thúc vòng quét” | Chỉ dừng khi cursor trả về bằng `0` |
| Dùng `COUNT 100` mà một trang có 0 hoặc 100+ khóa | `COUNT` là hint, không phải kích thước trang cố định | Thiết kế xử lý batch theo kích thước thực tế |
| Đếm trùng khóa | `SCAN` có thể trả lại một khóa | Dùng xử lý idempotent hoặc cấu trúc khử trùng lặp có giới hạn |
| `GET` trả nil dù vừa thấy tên khóa | Khóa hết TTL hoặc bị xóa sau lượt quét | Xử lý khóa đã biến mất là trường hợp bình thường |
| `WRONGTYPE` khi đọc một khóa tìm được | Kiểu giá trị khác kỳ vọng hoặc khóa bị ghi lại | Dùng `TYPE`/`SCAN ... TYPE` và kiểm tra lại trước thao tác |
| `MATCH 'user:*'` trả ít dù database rất lớn | Lọc sau duyệt, pattern chỉ khớp một phần | Không xem số kết quả mỗi trang là số khóa đã quét |
| `KEYS '*'` làm chậm Redis | Duyệt toàn keyspace trong một lệnh | Tránh `KEYS` trên workload lớn, dùng `SCAN` điều tiết |
| `redis-cli --scan` không thấy khóa ở shard khác | Đang quét một node Cluster | Duyệt từng primary theo topology |
| Job khởi chạy lại làm xử lý một số khóa hai lần | Cursor không phải checkpoint nghiệp vụ chính xác | Thiết kế idempotency/progress riêng |
| Quét lâu làm CPU tăng mạnh | Quá nhiều vòng quét hoặc COUNT quá lớn, nhiều job cạnh tranh | Throttle, giới hạn batch và theo dõi p95/p99 |
| Không thể chạy `SCAN` vì `NOPERM` | Client thiếu quyền ACL | Cấp quyền tối thiểu cần thiết theo chính sách quản trị |

Khi kiểm tra thủ công, đặt mẫu glob trong dấu nháy phù hợp với shell để ký tự `*`, `?` hoặc dấu ngoặc không bị diễn giải trước khi Redis nhận lệnh.

## 15. Câu hỏi vận dụng có đáp án

**Câu 1.** `SCAN 0 MATCH 'session:*' COUNT 100` trả cursor `37` và danh sách rỗng. Bạn có nên dừng quét không?

**Đáp án:** Không. Phải dùng `SCAN 37 ...` ở lượt tiếp theo. Chỉ khi cursor Redis trả về bằng `0` mới hoàn tất vòng quét.

**Câu 2.** `SCAN` trả một khóa hai lần trong một vòng. Đây có phải lỗi Redis?

**Đáp án:** Không. Redis cho phép kết quả trùng. Worker cần có logic idempotent hoặc khử trùng lặp khi bài toán thật sự cần.

**Câu 3.** Một phiên chạy `KEYS 'cache:product:*'` chỉ trả 12 khóa dù database chứa 3 triệu khóa. Vì sao vẫn nguy hiểm?

**Đáp án:** Số khóa trả về có thể rất ít, nhưng Redis vẫn phải kiểm tra keyspace lớn để tìm mẫu; chi phí chính ở quá trình duyệt và có thể gây độ trễ trên luồng xử lý lệnh.

**Câu 4.** `SCAN 0 TYPE hash MATCH 'user:*'` sẽ trả các field `name` và `email` của Hash `user:42`?

**Đáp án:** Không. Nó trả **tên khóa** chứa giá trị kiểu Hash. Muốn duyệt field bên trong `user:42`, dùng `HSCAN user:42 0`.

**Câu 5.** Bạn cần kiểm kê khóa trên Redis Cluster có ba primary. Gọi `redis-cli -c --scan` một lần có đủ?

**Đáp án:** Không thể mặc định đủ. `SCAN` duyệt keyspace của node được hỏi. Cần duyệt từng primary phù hợp và hiểu giới hạn khi topology hoặc dữ liệu đang thay đổi.

**Câu 6.** Một job `SCAN` rồi `GET` để kiểm tra cache trước khi `UNLINK`. Tại sao vẫn có nguy cơ xóa giá trị mới?

**Đáp án:** Client khác có thể ghi đè giá trị giữa `GET` và `UNLINK`. Kiểm tra và xóa là hai lệnh riêng, nên cần thao tác nguyên tử phù hợp nếu việc xóa phụ thuộc nội dung hoặc phiên bản giá trị.

**Câu 7.** `SCAN` có thay cho chỉ mục tìm kiếm danh mục sản phẩm không?

**Đáp án:** Không. `SCAN` duyệt tên khóa và có thể lọc theo glob, không tìm kiếm thuộc tính nghiệp vụ trong giá trị. Nếu cần truy vấn thường xuyên theo danh mục, phải thiết kế chỉ mục/tập dữ liệu thích hợp.

## 16. Ghi nhớ

- **`KEYS` chạy trong một lệnh O(N)** và có thể khiến Redis chậm trên keyspace lớn; chỉ dùng khi phạm vi dữ liệu và tác động được kiểm soát.
- **`SCAN` là vòng lặp theo cursor:** bắt đầu bằng `0`, tiếp tục với cursor Redis trả về, xử lý cả trang rỗng, dừng khi cursor trở về `0`.
- **`COUNT` là gợi ý**, `MATCH` là lọc tên theo glob, `TYPE` lọc kiểu giá trị; không tùy chọn nào biến `SCAN` thành truy vấn có chỉ mục đa mục đích.
- **Quét không phải snapshot:** dữ liệu thay đổi có thể xuất hiện hoặc không, kết quả có thể trùng, thứ tự không ổn định. Tác vụ phải chịu được sự thay đổi và có thể cần idempotency.
- **Redis Cluster yêu cầu hiểu phạm vi node/shard.** `SCAN` trên một primary không mặc định liệt kê mọi khóa của Cluster.
- Khi biết khóa hoặc cấu trúc dữ liệu mục tiêu, ưu tiên lệnh truy cập trực tiếp như `GET`, `HGET`, `SISMEMBER`, `ZRANGE`. Dùng `HSCAN`/`SSCAN`/`ZSCAN` nếu cần duyệt phần tử bên trong cấu trúc lớn.

Thiết kế khóa tốt giúp phần lớn truy vấn **tính được tên khóa ngay từ định danh nghiệp vụ**. `SCAN` nên là công cụ cho các tác vụ duyệt tăng dần có kiểm soát; còn nhu cầu tra cứu thường xuyên, báo cáo nhất quán hoặc phân loại dữ liệu theo thuộc tính cần được giải quyết trong mô hình dữ liệu của ứng dụng.

