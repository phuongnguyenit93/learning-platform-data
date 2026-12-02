# SET, GET và các tùy chọn ghi có điều kiện trong Redis

Redis là hệ thống dữ liệu khóa–giá trị hoạt động chủ yếu trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set và Streams. Trong đó, **String** là kiểu dữ liệu đơn giản nhất nhưng rất quan trọng: nó có thể giữ văn bản, JSON, dữ liệu nhị phân hoặc biểu diễn số dùng làm bộ đếm. Hai lệnh nền tảng để làm việc với String là **`SET`** (ghi giá trị) và **`GET`** (đọc giá trị).

Trong chương **Chuỗi và bộ đếm** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bài này tập trung vào các trường hợp ghi **không điều kiện** và **có điều kiện**: chỉ ghi nếu khóa chưa tồn tại (`NX`), chỉ ghi nếu khóa đã tồn tại (`XX`), trả giá trị cũ (`GET` trong `SET`), và kết hợp các tùy chọn đó với thời hạn tồn tại (TTL). Đây là các thao tác thường xuất hiện khi xây cache, session, dấu mốc idempotency, xử lý tranh chấp đồng thời và tích hợp Redis vào ứng dụng Java.

**Mục tiêu:** sau bài học, bạn có thể dự đoán kết quả của `GET`/`SET`, phân biệt `nil` với chuỗi rỗng, sử dụng `NX` và `XX` đúng yêu cầu nghiệp vụ, thiết lập TTL cùng lúc ghi, giải thích giới hạn tính nguyên tử của một lệnh và nhận ra khi nào cần giao dịch hoặc kiểm tra giá trị cũ.

## 1. Redis String và mô hình khóa–giá trị

Một key Redis có **một kiểu dữ liệu** tại mỗi thời điểm. Với kiểu String, giá trị thực chất là **một chuỗi byte**, không bắt buộc phải là văn bản Unicode. Redis có thể lưu chuỗi UTF-8, chuỗi chứa JSON, số nguyên dưới dạng ký tự hoặc payload nhị phân. Ứng dụng quyết định cách tuần tự hóa và giải mã giá trị.

Ví dụ trên Redis lab:

```redis
SET user:42:name "Lan"
GET user:42:name

SET user:42:theme "dark"
GET user:42:theme

SET view:article:17 0
GET view:article:17
```

Kết quả tương ứng là `Lan`, `dark` và chuỗi biểu diễn số `0`. Với `view:article:17`, ta có thể dùng `INCR` để tăng số đếm một cách nguyên tử, thay vì viết logic đọc–cộng–ghi ở Java.

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Key** | Tên định danh như `user:42:name`; dùng để tìm dữ liệu |
| **Value** | Nội dung String; có thể là văn bản hoặc byte nhị phân |
| **Type** | Kiểu dữ liệu của key, ví dụ `string`, `hash`, `set` |
| **TTL** | Thời hạn tồn tại có thể có của **toàn bộ key** |
| **Reply** | Phản hồi Redis: thành công, giá trị, `nil` hoặc lỗi |

**Không nhầm String trong Redis với tập ký tự Java `String`.** Chẳng hạn một file nhỏ đã được nén hoặc một giá trị protobuf vẫn có thể lưu trong Redis String, nhưng đọc bằng codec UTF-8 sẽ không nhất thiết tạo ra văn bản có nghĩa. Với dữ liệu nhị phân, cần dùng client và serializer hỗ trợ `byte[]`.

## 2. GET: đọc nội dung của khóa kiểu String

Cú pháp:

```text
GET key
```

Ví dụ:

```redis
SET lab:strings:color "blue"
GET lab:strings:color
GET lab:strings:missing
```

| Tình huống | Kết quả GET |
| --- | --- |
| Key tồn tại và là String `blue` | Trả chuỗi byte có nội dung `blue` |
| Key tồn tại với String rỗng | Trả String rỗng (`""`), **khác null** |
| Key không tồn tại hoặc đã hết hạn | Trả `nil`/Null Reply |
| Key đang chứa Hash/List/Set/... | Trả lỗi `WRONGTYPE` |

Ví dụ phân biệt chuỗi rỗng và key không tồn tại:

```redis
SET lab:strings:empty ""
GET lab:strings:empty
EXISTS lab:strings:empty
GET lab:strings:missing
EXISTS lab:strings:missing
```

`GET` **không tự làm mới TTL**. Một key có hạn 60 giây vẫn đếm ngược sau mỗi lần đọc `GET`. Nếu nghiệp vụ cần gia hạn khi đọc, phải thiết kế cơ chế thích hợp, ví dụ `GETEX` trên phiên bản hỗ trợ hoặc lệnh thay đổi TTL khác; không thể dựa vào `GET` thông thường.

Khi làm việc với `redis-cli`, chế độ hiển thị mặc định có thể trình bày chuỗi rỗng và `(nil)` khác nhau, còn `--raw` có thể làm mất một số dấu hiệu hiển thị. Không nên dựa vào một ảnh chụp màn hình CLI để suy ra rằng một chuỗi trống là key không tồn tại.

### 2.1. GET trả lỗi khi nào?

Lệnh sau tạo Hash:

```redis
HSET lab:strings:profile name "Lan"
TYPE lab:strings:profile
GET lab:strings:profile
```

`TYPE` báo `hash`. `GET` yêu cầu String nên Redis trả `WRONGTYPE`; server không tự chuyển Hash thành JSON hoặc String. Muốn đọc trường `name` của Hash phải dùng `HGET lab:strings:profile name`.

**Độ phức tạp:** `GET` có độ phức tạp tra cứu trung bình O(1), nhưng khi value lớn, tổng thời gian phản hồi còn gồm sao chép dữ liệu, truyền mạng và giải mã ở client. Vì vậy không nên suy luận `GET` của một giá trị nhiều MB sẽ nhanh ngang `GET` của chuỗi vài byte.

## 3. SET: ghi mới hoặc ghi đè giá trị

Cú pháp cơ bản:

```text
SET key value
```

```redis
SET lab:strings:status "pending"
GET lab:strings:status

SET lab:strings:status "approved"
GET lab:strings:status
```

Nếu không có tùy chọn ràng buộc, `SET` **tạo key nếu chưa có** và **ghi đè nếu đã có**. Nếu lệnh thành công và không dùng tùy chọn `GET`, Redis trả `OK`.

### 3.1. SET có thể thay đổi kiểu của key

Không giống `GET`, `SET` không yêu cầu giá trị cũ phải là String. Nếu một key đang chứa Hash, `SET` không điều kiện có thể thay thế nội dung cũ bằng một String:

```redis
HSET lab:strings:record name Lan
TYPE lab:strings:record
SET lab:strings:record "replaced"
TYPE lab:strings:record
GET lab:strings:record
```

Sau `SET`, key có kiểu `string`. Điều này là tính năng Redis nhưng cũng là rủi ro nếu ứng dụng dùng trùng tên key cho nhiều mục đích. Hãy thiết kế namespace như `user:42:profile` (Hash) khác `user:42:name` (String), đồng thời quy định rõ nơi sở hữu dữ liệu.

### 3.2. SET thông thường làm mất TTL cũ

```redis
SET lab:strings:token "v1" EX 120
TTL lab:strings:token

SET lab:strings:token "v2"
TTL lab:strings:token
```

Lệnh `SET` thứ hai không có tùy chọn expiration; nếu ghi thành công, Redis **xóa thời hạn hết hạn đã có**. `TTL` khi đó trả `-1` (key tồn tại, không có TTL), thay vì tiếp tục giảm từ 120. Đây là nguyên nhân rất thường gặp khiến cache hoặc session sống lâu hơn dự kiến.

## 4. Cú pháp SET đầy đủ và các nhóm tùy chọn

Trong các phiên bản Redis hiện đại, cú pháp thường gặp:

```text
SET key value [NX | XX] [GET]
              [EX seconds | PX milliseconds |
               EXAT unix-time-seconds | PXAT unix-time-milliseconds | KEEPTTL]
```

| Tùy chọn | Điều kiện/tác dụng | Nhóm |
| --- | --- | --- |
| `NX` | Chỉ SET nếu key **chưa tồn tại** | Điều kiện ghi |
| `XX` | Chỉ SET nếu key **đã tồn tại** | Điều kiện ghi |
| `GET` | Trả về **giá trị String trước khi ghi** (nếu có) | Kiểu phản hồi |
| `EX n` | Gắn TTL mới là `n` giây | Expiration tương đối |
| `PX n` | Gắn TTL mới là `n` mili giây | Expiration tương đối |
| `EXAT t` | Hết hạn tại Unix timestamp `t` tính bằng giây | Expiration tuyệt đối |
| `PXAT t` | Hết hạn tại Unix timestamp `t` tính bằng mili giây | Expiration tuyệt đối |
| `KEEPTTL` | Giữ thời điểm hết hạn cũ của key khi ghi đè | Expiration giữ nguyên |

Các điều kiện `NX` và `XX` **loại trừ nhau**. Tương tự, chỉ chọn **tối đa một** trong `EX`, `PX`, `EXAT`, `PXAT`, `KEEPTTL`. Có thể ghép một điều kiện ghi với một tùy chọn expiration, ví dụ `SET key value NX EX 60`.

**Lưu ý tương thích:** bộ tùy chọn của `SET` được mở rộng theo thời gian. `KEEPTTL` có từ Redis 6.0, còn `GET` trong `SET` và `EXAT`/`PXAT` có từ Redis 6.2. Cần đối chiếu phiên bản server và client thực tế trước khi dùng một tính năng mới trên cụm hoặc dịch vụ Redis được quản lý.

## 5. NX: chỉ tạo key nếu chưa tồn tại

`NX` là viết tắt của *Not eXists*. Khi gắn vào `SET`:

```text
SET key value NX
```

Redis kiểm tra sự tồn tại của key và chỉ ghi nếu key đang **không tồn tại** tại thời điểm lệnh được thực thi. Kiểm tra này và thao tác ghi nằm **trong cùng một lệnh**, tránh được khoảng trống tranh chấp giữa kiểm tra và ghi.

Ví dụ:

```redis
DEL lab:strings:once
SET lab:strings:once "worker-A" NX
SET lab:strings:once "worker-B" NX
GET lab:strings:once
```

Giả sử không có client khác sửa key:

1. Lần `SET ... NX` đầu thành công, trả `OK` và lưu `worker-A`.
2. Lần `SET ... NX` thứ hai không thực hiện ghi, trả Null Reply (thường được `redis-cli` hiển thị là `(nil)`).
3. `GET` trả `worker-A`, không phải `worker-B`.

### 5.1. NX với TTL: tạo dấu mốc có thời hạn

```redis
SET dedup:request:8f21 "processing" NX EX 600
TTL dedup:request:8f21
```

Lệnh này có hai đặc tính:

- Nếu key chưa tồn tại, tạo giá trị `processing` **và** TTL 600 giây trong một thao tác.
- Nếu key đã tồn tại, **không** thay đổi giá trị và **không** gia hạn TTL.

Mẫu này thường hỗ trợ chống xử lý một request lặp trong một khoảng thời gian. Tuy nhiên, nó **không tự bảo đảm exactly-once** cho tác động bên ngoài Redis. Nếu dấu mốc bị hết hạn trước khi workflow hoàn tất, hoặc Redis failover làm mất ghi, request có thể được thực hiện lại. Với thanh toán hoặc đơn hàng, cần thêm idempotency bền vững ở nguồn giao dịch và cách xử lý retry.

### 5.2. NX và trạng thái đã hết hạn

Redis xem key đã hết hạn là không tồn tại khi kiểm tra điều kiện ghi. Vì vậy, sau khi một key được đặt TTL và đã hết hạn, `SET ... NX` có thể tạo lại key đó. Đừng dùng NX để bảo đảm một ID chỉ được tạo đúng một lần trong toàn bộ lịch sử nếu key có thể bị xóa hoặc hết hạn.

## 6. XX: chỉ ghi đè key đang tồn tại

`XX` là viết tắt của *eXists*. Khi dùng `SET key value XX`, Redis chỉ ghi nếu key tồn tại **tại lúc thực thi**:

```redis
DEL lab:strings:session
SET lab:strings:session "v2" XX
GET lab:strings:session

SET lab:strings:session "v1"
SET lab:strings:session "v2" XX
GET lab:strings:session
```

Khi key chưa tồn tại, `XX` không tạo mới và trả Null Reply. Khi key đã tồn tại, `XX` ghi giá trị mới. Nếu bản ghi đã hết hạn trước khi lệnh thực thi, `XX` không làm bản ghi “sống lại”.

### 6.1. XX không giữ TTL nếu không yêu cầu

```redis
SET lab:strings:session "v1" EX 180
SET lab:strings:session "v2" XX
TTL lab:strings:session
```

**Kết quả:** lệnh `XX` chỉ kiểm tra key có tồn tại, không tự giữ hạn cũ. Khi cập nhật thành công, `SET` thông thường xóa TTL, vì vậy `TTL` trả `-1`.

Nếu muốn cập nhật key tồn tại mà **giữ nguyên mốc hết hạn**:

```redis
SET lab:strings:session "v1" EX 180
SET lab:strings:session "v2" XX KEEPTTL
TTL lab:strings:session
```

Nếu muốn cập nhật và **gia hạn từ thời điểm ghi**:

```redis
SET lab:strings:session "v2" XX EX 180
```

Hai chiến lược có ý nghĩa khác nhau:

| Chiến lược | Lệnh | Mốc hết hạn |
| --- | --- | --- |
| **Absolute session lifetime** | `SET ... XX KEEPTTL` | Giữ deadline đã có |
| **Sliding session lifetime** | `SET ... XX EX 180` | Bắt đầu một hạn mới 180 giây |

`XX` không có nghĩa “chỉ cập nhật nếu giá trị cũ bằng giá trị mong đợi”. Đó là **kiểm tra sự tồn tại**, không phải *compare-and-set theo giá trị*.

## 7. So sánh không điều kiện, NX và XX

| Trước khi gọi SET | `SET k "B"` | `SET k "B" NX` | `SET k "B" XX` |
| --- | --- | --- | --- |
| Key chưa tồn tại | Ghi `B`, `OK` | Ghi `B`, `OK` | Không ghi, Null |
| Key có String `A` | Ghi đè thành `B`, `OK` | Không ghi, Null | Ghi đè thành `B`, `OK` |
| Key có Hash | Thay Hash bằng String `B`, `OK` | Không ghi, Null | Thay Hash bằng String `B`, `OK` |
| Key đã hết hạn | Xem như không tồn tại rồi ghi `B` | Có thể ghi `B` | Không ghi nếu key đã hết hạn |

Giả định các trường hợp không bị thay đổi đồng thời bởi client khác và không dùng `GET` trong `SET`. Khi một lệnh `SET` bị chặn bởi `NX` hoặc `XX`, **value và TTL hiện có không đổi**. Khi `SET` thực sự ghi thành công, các quy tắc thay đổi TTL của `SET` áp dụng như bình thường.

```mermaid
flowchart TD
    Start["Client: SET k v"] --> Cond{"Có tùy chọn NX / XX?"}
    Cond -->|Không| Write["Ghi v; áp dụng TTL mới hoặc xóa/giữ TTL theo option"]
    Cond -->|NX| Nx{"Key chưa tồn tại?"}
    Cond -->|XX| Xx{"Key đang tồn tại?"}
    Nx -->|Có| Write
    Nx -->|Không| Skip["Bỏ qua; giá trị và TTL không đổi"]
    Xx -->|Có| Write
    Xx -->|Không| Skip
    Write --> Success["Phản hồi thành công: OK nếu không dùng GET"]
    Skip --> NoWrite["Phản hồi Null nếu không dùng GET"]
```

Sơ đồ mô tả ngữ nghĩa ở cấp lệnh. Redis xử lý các bước kiểm tra và ghi của **một lệnh `SET`** như một thao tác nguyên tử trên key đó; các chi tiết persistence và failover là một lớp bảo đảm khác.

## 8. GET là lệnh đọc, còn GET trong SET là lấy giá trị cũ

Hai cách dùng từ `GET` có ý nghĩa khác nhau:

| Cú pháp | Chức năng | Có sửa key không? |
| --- | --- | --- |
| `GET key` | Đọc String hiện tại | Không |
| `SET key newValue GET` | Ghi String mới và trả String **trước khi ghi** | Có, nếu điều kiện ghi cho phép |

Ví dụ thay thế một giá trị và lấy phiên bản cũ:

```redis
SET lab:strings:mode "draft"
SET lab:strings:mode "published" GET
GET lab:strings:mode
```

Lệnh `SET ... GET` trả `draft`, còn lần `GET` tiếp theo trả `published`. Tính năng này tương đương trường hợp đơn giản dùng `GETSET`, nhưng `SET` linh hoạt hơn vì có thể kết hợp điều kiện và tùy chọn TTL tùy phiên bản.

Khi key chưa có, `SET k "new" GET` có thể ghi `new` nhưng trả `nil` vì **không có giá trị cũ**. Vì vậy **`nil` từ `SET ... GET` không tự chứng minh rằng thao tác ghi thất bại**.

### 8.1. GET trong SET và TTL

```redis
SET lab:strings:mode "draft" EX 60
SET lab:strings:mode "published" GET KEEPTTL
TTL lab:strings:mode
```

Thao tác ghi trả giá trị cũ và giữ nguyên deadline. Nếu bỏ `KEEPTTL`, `SET ... GET` vẫn làm mất TTL như một lệnh `SET` không khai báo expiration.

### 8.2. GET trong SET với NX/XX

```redis
SET lab:strings:guard "first" NX EX 30
SET lab:strings:guard "second" NX GET EX 30
GET lab:strings:guard
```

Lệnh thứ hai không ghi vì key đã tồn tại; với `GET`, Redis có thể trả **giá trị String đang có** (`first`) thay cho phản hồi thành công `OK`. Đừng viết code giả định rằng mọi `SET` có điều kiện đều trả `OK` hoặc `nil` khi kết hợp `GET`. Hãy đọc chính xác ngữ nghĩa phản hồi của bộ tùy chọn và phiên bản Redis mà ứng dụng sử dụng.

Nếu key đang chứa kiểu không phải String, `SET ... GET` có thể trả lỗi `WRONGTYPE` vì cần lấy **giá trị cũ dạng String**; điều này khác với `SET` thông thường có khả năng ghi đè một Hash thành String.

## 9. SET với EX, PX, EXAT, PXAT và KEEPTTL

Để String tồn tại có thời hạn, ứng dụng nên gắn TTL ngay trong lệnh ghi, không tách `SET` và `EXPIRE` thành hai lệnh nếu nghiệp vụ bắt buộc key luôn có TTL.

| Tùy chọn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `EX 60` | `SET cache:42 v EX 60` | Hết hạn sau 60 giây |
| `PX 1500` | `SET cache:42 v PX 1500` | Hết hạn sau 1.500 mili giây |
| `EXAT 1893456000` | `SET campaign:42 v EXAT 1893456000` | Hết hạn lúc 00:00:00 UTC ngày 01/01/2030 |
| `PXAT 1893456000000` | `SET campaign:42 v PXAT 1893456000000` | Cùng mốc thời gian, đơn vị mili giây |
| `KEEPTTL` | `SET session:42 v2 KEEPTTL` | Giữ deadline đã có nếu key tồn tại |

Ví dụ kết hợp điều kiện và TTL:

```redis
# Tạo nếu chưa có; thời hạn tối đa 10 phút
SET cache:product:42 "{json}" NX EX 600

# Chỉ cập nhật khóa có sẵn, đồng thời giữ hạn cũ
SET cache:product:42 "{new-json}" XX KEEPTTL

# Chỉ cập nhật khóa có sẵn và đặt TTL mới
SET cache:product:42 "{new-json}" XX PX 30000
```

Không dùng `EX` cùng `KEEPTTL` trong một `SET` vì chúng là các lựa chọn loại trừ nhau. `EX/PX` là hạn **tương đối**; `EXAT/PXAT` là thời điểm **tuyệt đối**, tính từ Unix epoch. Dùng sai đơn vị timestamp có thể làm key hết hạn ngay hoặc sống rất lâu.

Các lệnh kiểm tra:

```redis
TTL cache:product:42
PTTL cache:product:42
EXISTS cache:product:42
```

`TTL` trả thời gian còn lại theo giây, `PTTL` theo mili giây; `-1` biểu thị key còn tồn tại nhưng không có hạn, `-2` biểu thị key không tồn tại. Do thời gian trôi giữa các lệnh, không nên yêu cầu TTL trả chính xác một con số tuyệt đối trong kiểm thử.

## 10. Tính nguyên tử và vấn đề race condition

Redis thực thi một lệnh `SET` đơn lẻ với điều kiện `NX`/`XX` như một thao tác không bị lệnh khác chen vào giữa **khâu kiểm tra và ghi**. Nhưng nếu ứng dụng tách thao tác thành nhiều lệnh, giữa chúng có thể xuất hiện tranh chấp.

### 10.1. Sai: GET rồi quyết định SET từ client

Giả sử hai worker cùng muốn tạo một key:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant Redis as Redis
    participant B as Worker B
    A->>Redis: GET job:42:owner
    Redis-->>A: nil
    B->>Redis: GET job:42:owner
    Redis-->>B: nil
    A->>Redis: SET job:42:owner A
    Redis-->>A: OK
    B->>Redis: SET job:42:owner B
    Redis-->>B: OK
    Note over A,B: Worker B đã ghi đè Worker A
```

Cả hai cùng quan sát key chưa tồn tại, nhưng kết quả cuối là `B`. Nếu thay bằng `SET job:42:owner A NX` và `SET job:42:owner B NX`, chỉ một lệnh có thể tạo key thành công trên một primary Redis đang xử lý tuần tự.

**Tuy nhiên**, tính nguyên tử của `NX` không tương đương bảo đảm không mất ghi sau lỗi mạng, crash hoặc failover trong mọi cấu hình persistence/replication. Nếu quyền sở hữu một tài nguyên có hậu quả quan trọng, phải đánh giá cả tình huống lỗi, timeout, fencing token và hệ thống giao dịch cuối cùng.

### 10.2. XX chỉ kiểm tra tồn tại, không phải compare-and-set theo giá trị

Giả sử một profile đang có phiên bản `v1`. Hai client đều đọc `v1`, mỗi client thực hiện `SET profile:42 v2 XX`. Cả hai lệnh có thể thành công vì key luôn tồn tại. Redis không biết rằng client thứ hai muốn tránh ghi đè thay đổi của client thứ nhất.

Nếu cần ngữ nghĩa “chỉ ghi khi giá trị hiện tại vẫn bằng `v1`”, phải dùng cơ chế phù hợp:

- **`WATCH` + `MULTI`/`EXEC`:** optimistic locking; transaction hủy khi key bị thay đổi sau `WATCH` và trước `EXEC`. Client cần đọc, kiểm tra điều kiện, thử `EXEC` và xử lý retry.
- **Lua script hoặc Redis Function:** thực hiện kiểm tra giá trị và cập nhật trong một đoạn xử lý nguyên tử, với script đủ ngắn và chỉ thao tác trên dữ liệu phù hợp.
- **Cơ sở dữ liệu nguồn có transaction/version column:** cần thiết nếu quyết định nghiệp vụ phải có ràng buộc bền vững mạnh hoặc liên quan nhiều thực thể.

Ví dụ logic compare-and-set với Lua trên **một key String**:

```lua
-- KEYS[1]: key cần cập nhật
-- ARGV[1]: giá trị cũ mong đợi
-- ARGV[2]: giá trị mới
local oldValue = redis.call('GET', KEYS[1])
if oldValue == false or oldValue ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 1
```

Script trả `1` khi cập nhật, `0` khi key không tồn tại hoặc giá trị không khớp. Nó giữ TTL cũ khi cập nhật thành công. Đây là ví dụ học tập để hiểu **kiểm tra và ghi trong cùng vùng thực thi**, không phải một hệ thống compare-and-swap phân tán đầy đủ. Trên Redis Cluster, các key trong script phải tuân thủ ràng buộc hash slot và cách định danh key bằng `KEYS`.

## 11. Bộ đếm: vì sao GET rồi SET không thay thế INCR?

Redis String cũng dùng để lưu số nguyên dạng văn bản:

```redis
SET stats:page:17 0
INCR stats:page:17
GET stats:page:17
```

`INCR` đọc, tăng và ghi kết quả **trong một lệnh**, nên hai client tăng cùng key không gây mất một lần tăng theo mô hình đọc–ghi tách biệt.

Ngược lại, đoạn logic sau có thể sai khi có nhiều request:

```text
GET stats:page:17        -> 10
Ứng dụng cộng 1           -> 11
SET stats:page:17 11     -> ghi
```

Nếu hai client đều đọc `10` và cùng ghi `11`, tổng tăng chỉ 1 thay vì 2. `SET ... XX` vẫn không sửa được bài toán vì nó không kiểm tra **giá trị cũ**. Khi thao tác là tăng số, dùng `INCR`/`INCRBY`/`DECR`/`DECRBY` và xử lý riêng các yêu cầu về TTL.

`INCR` không tự thiết lập thời hạn hết hạn. Nếu cần “bộ đếm trong cửa sổ thời gian”, phải thiết kế mốc thời gian, key theo bucket, hoặc thao tác nguyên tử phù hợp để bảo đảm TTL được đặt đúng khi key mới được tạo.

## 12. Java/Spring Data Redis: ghi có điều kiện và kiểm tra phản hồi

Ứng dụng Java thường dùng Lettuce, Jedis hoặc Spring Data Redis thay vì tự gửi RESP qua socket. Ví dụ với `StringRedisTemplate` của Spring Data Redis:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisStringService {
    private final StringRedisTemplate redis;

    public RedisStringService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean createOnce(String requestId) {
        Boolean created = redis.opsForValue().setIfAbsent(
            "dedup:request:" + requestId,
            "processing",
            Duration.ofMinutes(10)
        );
        return Boolean.TRUE.equals(created);
    }

    public String readStatus(String requestId) {
        return redis.opsForValue().get("dedup:request:" + requestId);
    }

    public boolean refreshExistingSession(String sessionId, String payload) {
        Boolean updated = redis.opsForValue().setIfPresent(
            "session:" + sessionId,
            payload,
            Duration.ofMinutes(30)
        );
        return Boolean.TRUE.equals(updated);
    }
}
```

Ở đây:

- `setIfAbsent(..., Duration)` thể hiện ý tưởng `SET ... NX EX/PX ...`: chỉ tạo khi chưa có và cấp TTL ngay.
- `setIfPresent(..., Duration)` thể hiện `SET ... XX EX/PX ...`: chỉ cập nhật key hiện có và **đặt lại TTL** theo `Duration`.
- `get` đọc giá trị và trả `null` khi key không tồn tại; với JSON/binary serializer, loại trả về phụ thuộc template/codec.
- Dùng `Boolean.TRUE.equals(...)` để phân biệt thành công với thất bại; một số ngữ cảnh giao dịch/pipeline của Spring Data Redis có thể không trả Boolean trực tiếp theo cách gọi đồng bộ đơn giản.

**Bảo mật:** không ghép thẳng `requestId` thiếu kiểm tra nguồn vào namespace nhạy cảm; cần giới hạn độ dài, ký tự, tránh key trùng và không ghi token bí mật ra log. TTL chỉ kiểm soát hạn dùng của khóa Redis, không thay thế xác thực và phân quyền ở ứng dụng.

### 12.1. Vì sao nên ưu tiên API một lệnh?

Không nên viết như sau nếu yêu cầu bắt buộc là “tạo marker phải có TTL”:

```java
// KHÔNG an toàn nếu tiến trình gặp sự cố giữa hai lệnh.
redis.opsForValue().set("dedup:request:42", "processing");
redis.expire("dedup:request:42", Duration.ofMinutes(10));
```

Nếu tiến trình dừng sau `set` nhưng trước `expire`, key còn lại không có TTL. Thay bằng `setIfAbsent(key, value, Duration)` hoặc thao tác một lệnh thích hợp. Đồng thời, không nên dựa vào lệnh đó để suy ra một transaction ngoại vi đã được thực hiện exactly-once.

## 13. Kiểm tra bằng redis-cli trên môi trường lab

Các lệnh sau dùng key có tiền tố `lab:strings:` và phù hợp với instance thử nghiệm riêng. Không sử dụng key production hoặc đưa token/credential thật vào dòng lệnh.

### Thí nghiệm A — Ghi đè String và phân biệt nil

```bash
redis-cli DEL lab:strings:name lab:strings:empty
redis-cli GET lab:strings:name
redis-cli SET lab:strings:empty ""
redis-cli GET lab:strings:empty
redis-cli EXISTS lab:strings:empty
redis-cli SET lab:strings:name "Lan"
redis-cli GET lab:strings:name
redis-cli TYPE lab:strings:name
```

Dự đoán: key chưa tồn tại trả nil; key String rỗng vẫn có `EXISTS` bằng 1; key `name` có kiểu `string`.

### Thí nghiệm B — NX và XX

```bash
redis-cli DEL lab:strings:owner
redis-cli SET lab:strings:owner "A" NX
redis-cli SET lab:strings:owner "B" NX
redis-cli GET lab:strings:owner
redis-cli SET lab:strings:owner "C" XX
redis-cli GET lab:strings:owner
```

Dự đoán: thao tác `NX` đầu tạo `A`, lần thứ hai không đổi `A`, sau đó `XX` đổi thành `C`.

### Thí nghiệm C — TTL khi ghi có điều kiện

```bash
redis-cli SET lab:strings:session "v1" EX 60
redis-cli TTL lab:strings:session

redis-cli SET lab:strings:session "v2" NX EX 60
redis-cli TTL lab:strings:session

redis-cli SET lab:strings:session "v3" XX KEEPTTL
redis-cli TTL lab:strings:session

redis-cli SET lab:strings:session "v4" XX
redis-cli TTL lab:strings:session
```

Hãy giải thích vì sao `NX` thất bại không làm mới TTL; `XX KEEPTTL` thành công giữ deadline; `XX` không có expiration sẽ xóa TTL và dẫn đến `TTL = -1`.

### Thí nghiệm D — SET GET trả giá trị cũ

```bash
redis-cli SET lab:strings:mode "draft"
redis-cli SET lab:strings:mode "published" GET
redis-cli GET lab:strings:mode
```

Dự đoán: kết quả `SET ... GET` là `draft`; `GET` sau đó là `published`. Không nhập `GET` hai lần vào lệnh `SET` chỉ vì nhìn thấy cả tên lệnh `GET` và tùy chọn `GET`.

### Lệnh quan sát bổ sung

```bash
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli MEMORY USAGE lab:strings:session
redis-cli TTL lab:strings:session
redis-cli PTTL lab:strings:session
```

`INFO commandstats` cho biết thống kê theo lệnh, `SLOWLOG` giúp phát hiện lệnh chậm ở server; không thay thế phép đo latency end-to-end tại Java client. Việc `MEMORY USAGE` tăng hay giảm phụ thuộc value, overhead và cách Redis mã hóa/cấp phát bộ nhớ.

## 14. Lỗi thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Tự viết `GET` rồi `SET` để tạo key duy nhất | Hai client có thể cùng thấy key trống rồi ghi đè nhau | Dùng `SET ... NX` |
| Nghĩ `XX` kiểm tra giá trị cũ | Có thể ghi đè cập nhật đồng thời | Dùng WATCH/transaction, Lua hoặc versioning phù hợp |
| Dùng `SET` trên tên key đã chứa Hash | Thay toàn bộ Hash bằng String | Thiết kế namespace và kiểm tra `TYPE` khi cần |
| Nhầm `GET key` với `SET key value GET` | Đọc sai giá trị cũ/mới | Phân biệt lệnh GET và tùy chọn GET |
| Coi mọi Null Reply của `SET ... GET` là ghi thất bại | Có thể xử lý sai trường hợp tạo mới thành công | Xem ngữ nghĩa tổ hợp tùy chọn |
| Ghi lại cache bằng `SET` không có TTL | Vô tình xóa TTL của key | Đặt `EX/PX` mới hoặc `KEEPTTL` |
| Ghi token NX nhưng không đặt hạn | Key có thể chặn xử lý lặp vô thời hạn | Chọn TTL hợp lý, có xử lý trạng thái bị mắc kẹt |
| Coi `SET NX EX` bảo đảm đúng một lần cho thanh toán | Redis crash/failover hoặc marker hết hạn gây xử lý lại | Dùng idempotency bền vững ở nguồn giao dịch |
| Dùng `GET` nhiều lần để gia hạn session | `GET` không gia hạn TTL | Thiết kế sliding TTL bằng lệnh hỗ trợ |
| Dùng `GET` rồi `SET` để tăng bộ đếm | Mất lượt tăng khi đồng thời | Dùng `INCR`/`INCRBY` |
| Dùng giá trị nhiều MB mà chỉ nhìn O(1) | Độ trễ mạng, copy, giải mã cao | Giới hạn kích thước value, đo end-to-end |

## 15. Câu hỏi và bài tập vận dụng

**Bài tập 1 — Bảng trạng thái.** Bắt đầu từ một key không tồn tại. Dự đoán reply và giá trị sau từng lệnh:

```redis
SET lab:exercise:k "A" NX
SET lab:exercise:k "B" NX
SET lab:exercise:k "C" XX
GET lab:exercise:k
```

**Bài tập 2 — TTL.** Một key đang có TTL 50 giây. Sau `SET k "new" XX`, `TTL k` còn bao nhiêu? Câu trả lời thay đổi thế nào nếu dùng `XX KEEPTTL` hoặc `XX EX 120`?

**Bài tập 3 — Thiết kế hệ thống.** API nhận request thanh toán có `requestId`. Hãy đề xuất một cách dùng `SET ... NX EX` để chặn retry gần nhau, rồi giải thích vì sao vẫn phải có khóa idempotency/unique constraint ở cơ sở dữ liệu giao dịch chính.

**Bài tập 4 — Đồng thời.** Hai client cùng muốn đổi trạng thái `pending` sang `approved` chỉ khi trạng thái vẫn là `pending`. Tại sao `SET state approved XX` chưa đủ? Hãy phác thảo quy trình dùng `WATCH`/`MULTI`/`EXEC` hoặc Lua để kiểm tra giá trị rồi ghi.

**Bài tập 5 — Java client.** Viết phương thức nhận `sessionId`, `payload` và `Duration`, chỉ cập nhật session nếu key còn tồn tại và đặt lại TTL. Phân biệt ngữ nghĩa đó với việc cập nhật mà giữ deadline cũ.

**Ghi nhớ:** `GET` đọc String, `SET` tạo mới hoặc ghi đè String; `NX` yêu cầu key chưa tồn tại, `XX` yêu cầu key đang tồn tại, còn tùy chọn `GET` trong `SET` giúp lấy giá trị cũ. Điều kiện kiểm tra và ghi của **một lệnh `SET`** có tính nguyên tử, nhưng `NX`/`XX` không so sánh giá trị cũ, không biến Redis thành nguồn giao dịch bền vững và không thay thế xử lý lỗi/failover. Luôn kiểm tra ý nghĩa của TTL, phản hồi, phiên bản Redis và trường hợp concurrent access trước khi đưa mẫu lệnh vào Java production.
