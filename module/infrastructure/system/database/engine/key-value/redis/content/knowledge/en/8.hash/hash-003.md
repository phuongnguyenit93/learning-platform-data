# HSETNX, HEXISTS, HDEL và HLEN trong Redis Hash

## 1. Mục tiêu bài học

Trong Redis, **Hash** là kiểu dữ liệu tổ chức nhiều cặp **field–value** dưới một key. Hash thích hợp để lưu các thuộc tính của một đối tượng, trạng thái phiên, bộ cấu hình nhỏ, hoặc ánh xạ nhiều mã định danh với giá trị tương ứng. Khi triển khai ứng dụng Java dùng Redis làm cache hay nơi lưu trạng thái tạm thời, người phát triển thường phải giải quyết bốn câu hỏi:

1. Làm sao **chỉ thêm một field nếu field đó chưa tồn tại**, tránh ghi đè giá trị đã được thiết lập?
2. Làm sao **kiểm tra field có tồn tại hay không**?
3. Làm sao **xóa một hoặc nhiều field** mà không xóa nhầm cả Hash?
4. Làm sao **đếm số field hiện có** trong Hash?

Bốn lệnh tương ứng là `HSETNX`, `HEXISTS`, `HDEL` và `HLEN`. Chúng thao tác trên **field nằm bên trong một Redis key có kiểu Hash**. Bài học thuộc chương **Hash** của module Redis, nên sẽ tập trung vào hành vi lệnh, trường hợp biên, tính nguyên tử, TTL và cách gọi trong Java.

**Sau khi học**, bạn có thể thực thi và giải thích kết quả của cả bốn lệnh, phân biệt chúng với `HSET`/`HGET`/`DEL`, thiết kế quy trình khởi tạo field an toàn khi có nhiều client, và nhận biết các trường hợp phải dùng một thao tác nguyên tử phức tạp hơn.

## 2. Ôn lại mô hình Hash: key, field và value

Ví dụ một hồ sơ người dùng:

```text
Key: prod:shop:profile:u42                Redis type: hash
    |
    +-- field: name        -> value: "An"
    +-- field: city        -> value: "Da Nang"
    +-- field: status      -> value: "active"
    +-- field: loginCount  -> value: "3"
```

Đây là **một key Redis**, có bốn field. Redis Hash không tạo bốn key riêng. `HLEN` đếm bốn field này; `HEXISTS` kiểm tra một field; `HDEL` xóa field đã chọn; `HSETNX` chỉ thêm field chưa tồn tại.

| Khái niệm | Ví dụ | Ghi nhớ |
| --- | --- | --- |
| Key | `prod:shop:profile:u42` | Tên key trong không gian Redis; kiểu dữ liệu là `hash` |
| Field | `name`, `city`, `status` | Định danh bên trong Hash; mỗi field là duy nhất trong cùng Hash |
| Value | `"An"`, `"active"`, `"3"` | Dữ liệu gắn với field, được Redis lưu như chuỗi byte |
| Số lượng field | `4` | `HLEN` đếm field, không đếm key hay số byte |

Redis Hash lưu field và value dưới dạng chuỗi byte, có thể chứa cả dữ liệu nhị phân. Dữ liệu `"3"` trong field `loginCount` không khiến Hash trở thành kiểu số; các lệnh tương ứng như `HINCRBY` mới diễn giải giá trị đó như số nguyên.

Tạo dữ liệu minh họa trong Redis CLI:

```redis
HSET demo:hash:profile:u42 name "An" city "Da Nang" status "active"
TYPE demo:hash:profile:u42
HGETALL demo:hash:profile:u42
```

Nếu key mới hoàn toàn, `HSET` trả về `3` vì thêm ba field mới. `TYPE` trả về `hash`. `HGETALL` hiển thị các cặp field–value; không nên dựa vào thứ tự trả về của Hash để suy luận thứ tự nghiệp vụ.

> **Phạm vi thao tác:** Trong bốn lệnh của bài, tham số `key` chỉ đến toàn bộ Hash, còn `field` chỉ đến một thuộc tính. Các lệnh không tự kiểm tra schema của hồ sơ, không xác thực người dùng và không tạo quan hệ giữa các Hash khác nhau.

## 3. Bảng so sánh bốn lệnh

| Lệnh | Cú pháp | Tác dụng | Kết quả trả về | Độ phức tạp điển hình |
| --- | --- | --- | --- | --- |
| `HSETNX` | `HSETNX key field value` | Chỉ thêm field khi chưa tồn tại | `1` nếu đã thêm; `0` nếu field đã tồn tại | O(1) |
| `HEXISTS` | `HEXISTS key field` | Kiểm tra sự tồn tại của field | `1` nếu có; `0` nếu không có | O(1) |
| `HDEL` | `HDEL key field [field ...]` | Xóa một hay nhiều field | Số field thực sự bị xóa | O(N), N là số field được chỉ định |
| `HLEN` | `HLEN key` | Đếm tổng số field hiện có | Số nguyên không âm | O(1) |

Các độ phức tạp là đặc trưng ở mức lệnh. Chi phí thực tế còn phụ thuộc số lượng field, kích thước dữ liệu, encoding nội bộ, tải máy chủ và kết nối mạng. Cả bốn lệnh đều xử lý **một key Hash** nên không yêu cầu các key khác phải cùng hash slot khi chạy trên Redis Cluster.

## 4. HSETNX: thêm field chỉ khi chưa tồn tại

### 4.1. Cú pháp và hành vi

```redis
HSETNX key field value
```

`HSETNX` là viết tắt của “Hash SET if Not eXists”. Điều kiện `NX` áp dụng cho **field trong Hash**, không phải sự tồn tại của toàn bộ key:

- Nếu **key chưa tồn tại**, Redis tạo một Hash mới, thêm field và trả về `1`.
- Nếu **key đã là Hash nhưng field chưa tồn tại**, Redis thêm field, trả về `1`.
- Nếu **field đã tồn tại**, Redis giữ nguyên giá trị cũ và trả về `0`.
- Nếu key tồn tại với kiểu **không phải Hash**, Redis trả lỗi `WRONGTYPE`.

Ví dụ:

```redis
DEL demo:hash:init
HSETNX demo:hash:init status "pending"
HSETNX demo:hash:init status "approved"
HGET demo:hash:init status
HLEN demo:hash:init
```

Kết quả của hai lệnh `HSETNX` lần lượt là `1` và `0`; `HGET` vẫn cho `pending`; `HLEN` là `1`. Lần gọi thứ hai không thay `pending` bằng `approved`.

### 4.2. Field rỗng vẫn là field tồn tại

`HSETNX` kiểm tra **sự hiện diện của field**, không kiểm tra value có rỗng, bằng 0 hay bằng `"null"` hay không:

```redis
HSET demo:hash:init note ""
HEXISTS demo:hash:init note
HSETNX demo:hash:init note "first-value"
HGET demo:hash:init note
```

`HEXISTS` trả về `1`; `HSETNX` trả về `0`; `HGET` trả về giá trị rỗng. Field có giá trị chuỗi rỗng khác hoàn toàn với **field không tồn tại**.

Nếu ứng dụng muốn “chỉ gán khi value rỗng hoặc field vắng mặt”, `HSETNX` đơn lẻ không đáp ứng được. Khi đó cần quy trình cập nhật có kiểm tra điều kiện nguyên tử, chẳng hạn Lua script hoặc transaction thích hợp.

### 4.3. Vì sao HSETNX tốt hơn HEXISTS rồi HSET?

Giả sử hai service muốn khởi tạo field `createdBy` cho cùng một Hash:

```text
Client A: HEXISTS key createdBy -> 0
Client B: HEXISTS key createdBy -> 0
Client A: HSET key createdBy "service-A"
Client B: HSET key createdBy "service-B"
```

Client B ghi đè giá trị do client A vừa thêm. Việc `HEXISTS` và `HSET` là hai lệnh riêng không bảo đảm điều kiện còn đúng khi lệnh ghi chạy.

Thay bằng:

```redis
HSETNX demo:hash:order:o77 createdBy "service-A"
```

Nếu cả hai client gọi `HSETNX` đồng thời với các giá trị khác nhau, **chỉ một lệnh có thể thêm field thành công khi field ban đầu chưa tồn tại**; lệnh còn lại nhận `0`. Mỗi lệnh Redis là thao tác nguyên tử trên key đó. Đây là cách phù hợp để **khởi tạo một field duy nhất**, chẳng hạn `firstSeenAt`, `createdBy`, hoặc một dấu mốc chưa từng được thiết lập.

**Không suy rộng quá mức:** một lần `HSETNX` thành công không làm toàn bộ quy trình nhiều bước thành nguyên tử. Nếu sau khi thêm field ứng dụng còn phải ghi database, phát sự kiện hay cập nhật key khác, các bước đó cần chiến lược nhất quán/khôi phục riêng.

### 4.4. So sánh HSET và HSETNX

| Trường hợp | `HSET key field value` | `HSETNX key field value` |
| --- | --- | --- |
| Key chưa tồn tại | Tạo Hash, thêm field | Tạo Hash, thêm field |
| Field chưa tồn tại | Thêm field | Thêm field |
| Field đã tồn tại | **Ghi đè value** | **Giữ nguyên value** |
| Giá trị trả về | Số field **được thêm mới**; cập nhật field cũ không tăng số này | `1` khi thêm, `0` khi đã có |
| Ghi nhiều field trong cùng lệnh | Có: `HSET key f1 v1 f2 v2` | Không: cú pháp chỉ nhận một cặp field/value |

`HSETNX` không phải biến thể của `SET key value NX`: `SET ... NX` kiểm tra **key Redis**; `HSETNX` kiểm tra **field bên trong Hash**.

## 5. HEXISTS: kiểm tra field tồn tại

### 5.1. Cú pháp

```redis
HEXISTS key field
```

Redis trả về:

- `1` nếu key là Hash và có field được hỏi.
- `0` nếu Hash không có field đó **hoặc key không tồn tại**.
- Lỗi `WRONGTYPE` nếu key tồn tại nhưng thuộc kiểu khác.

Ví dụ:

```redis
HSET demo:hash:user:u42 name "An" status "active"
HEXISTS demo:hash:user:u42 name
HEXISTS demo:hash:user:u42 phone
HEXISTS demo:hash:missing name
```

Kết quả lần lượt: `1`, `0` và `0`. Giá trị `0` không tự cho biết đó là **Hash thiếu field** hay **key Redis hoàn toàn vắng mặt**. Nếu nghiệp vụ cần phân biệt hai trường hợp, ứng dụng có thể kiểm tra `EXISTS key` hoặc `TYPE key`, nhưng nhớ rằng dữ liệu có thể thay đổi giữa các lệnh.

### 5.2. HEXISTS không đọc value

Giả sử field `balance` đang có giá trị `"0"`:

```redis
HSET demo:hash:wallet:u42 balance "0"
HEXISTS demo:hash:wallet:u42 balance
HGET demo:hash:wallet:u42 balance
```

`HEXISTS` trả về `1`, còn `HGET` trả về chuỗi `"0"`. Chỉ dùng `HEXISTS` nếu câu hỏi là **có hay không**, không dùng kết quả này để suy luận value khác rỗng, có quyền truy cập hay số dư dương.

### 5.3. Khi nào kiểm tra trước là đủ?

`HEXISTS` hữu ích cho nhánh logic đọc thông tin hoặc quan sát trạng thái:

- Giao diện cần biết người dùng có thiết lập field `avatarUrl` hay chưa.
- Cần kiểm tra liệu Hash cache có field `etag`.
- Công cụ hỗ trợ vận hành muốn xác nhận field cấu hình tồn tại.

Tuy nhiên, nếu mục tiêu là **ghi có điều kiện**, hãy ưu tiên `HSETNX` hoặc lệnh/script có điều kiện thay vì `HEXISTS` rồi `HSET`. Trong hệ thống nhiều client, trạng thái Hash có thể thay đổi ngay sau khi `HEXISTS` trả về.

## 6. HDEL: xóa một hoặc nhiều field

### 6.1. Cú pháp và kết quả

```redis
HDEL key field [field ...]
```

`HDEL` xóa các field được chỉ định trong **một Hash**. Kết quả là **số field thực sự đã bị xóa**, không phải số tên field gửi vào.

```redis
HSET demo:hash:account:u42 name "An" city "Da Nang" phone "012345"
HDEL demo:hash:account:u42 phone nickname
HGETALL demo:hash:account:u42
HLEN demo:hash:account:u42
```

Nếu trước đó Hash chỉ có `name`, `city` và `phone`, `HDEL` trả về `1`: `phone` bị xóa, còn `nickname` vốn không tồn tại. Hai field còn lại được giữ nguyên; `HLEN` trả về `2`.

Các trường hợp quan trọng:

- Nếu key chưa tồn tại, `HDEL` trả về `0`.
- Nếu mọi field được chỉ định đều không tồn tại, trả về `0`.
- Nếu nhiều field tồn tại, trả về số field đã xóa thành công.
- Nếu key tồn tại nhưng là String, Set, List hay kiểu khác, Redis báo `WRONGTYPE`.

### 6.2. Xóa field cuối cùng sẽ làm Hash biến mất

Redis không duy trì một Hash rỗng như một key còn tồn tại. Khi xóa field cuối cùng, **toàn bộ key Hash bị xóa**.

```redis
HSET demo:hash:one-field status "pending"
HLEN demo:hash:one-field
HDEL demo:hash:one-field status
EXISTS demo:hash:one-field
TYPE demo:hash:one-field
HLEN demo:hash:one-field
```

Kết quả theo thứ tự: `1` (field), `1` (đã xóa), `0` (key không còn), `none` và `0`. Điều này ảnh hưởng đến TTL: khi key biến mất, expiration của key cũng biến mất; nếu sau đó `HSETNX` tạo lại Hash cùng tên, đó là key mới và không tự thừa hưởng TTL cũ.

### 6.3. Phân biệt HDEL và DEL

```redis
HDEL demo:hash:user:u42 phone
DEL demo:hash:user:u42
```

- `HDEL` xóa **field `phone`**, giữ các field khác nếu còn.
- `DEL` xóa **nguyên key Redis**, tức xóa toàn bộ các field/value trong Hash.

Nếu mục tiêu là “xóa một thuộc tính trong hồ sơ”, dùng `HDEL`; nếu mục tiêu là “xóa toàn bộ hồ sơ cache”, dùng `DEL` sau khi đã xác định phạm vi phù hợp.

### 6.4. HDEL và xử lý đồng thời

Nếu chỉ cần biết một field có bị xóa hay không, **kết quả `HDEL` đã mang thông tin đó**. Không nhất thiết phải gọi `HEXISTS` trước:

```redis
HDEL demo:hash:account:u42 obsoleteField
```

Kết quả `1` nghĩa là field thực sự tồn tại và đã bị xóa trong thao tác này; `0` nghĩa là không xóa được field nào. Hai client cùng xóa một field sẽ không khiến field bị “xóa hai lần”; một client có thể nhận `1` và client kia `0`.

Nếu yêu cầu là “chỉ xóa khi value hiện tại bằng một giá trị dự kiến”, `HDEL` đơn lẻ không có điều kiện so sánh value. Đọc `HGET` rồi gọi `HDEL` có thể bị race condition; cần một thao tác kiểm tra và xóa nguyên tử bằng script hoặc giao dịch có kiểm soát.

## 7. HLEN: đếm số field trong Hash

### 7.1. Cú pháp

```redis
HLEN key
```

`HLEN` trả về số field trong Hash tại thời điểm lệnh chạy:

- Hash có 5 field → `5`.
- Key không tồn tại → `0`.
- Key tồn tại nhưng thuộc kiểu khác → lỗi `WRONGTYPE`.

```redis
HSET demo:hash:profile:count name "An" city "Da Nang" status "active"
HLEN demo:hash:profile:count
HSET demo:hash:profile:count status "inactive"
HLEN demo:hash:profile:count
HDEL demo:hash:profile:count city
HLEN demo:hash:profile:count
```

Các kết quả `HLEN` là `3`, `3` và `2`. Ghi đè một field bằng `HSET` không làm tăng số lượng field; chỉ thêm field mới mới tăng `HLEN`.

### 7.2. HLEN không phải kích thước dữ liệu theo byte

Hash chứa 2 field, mỗi value dài hàng kilobyte, vẫn có `HLEN = 2`. Ngược lại, Hash có hàng nghìn field ngắn có `HLEN` lớn nhưng không cho biết chính xác tổng bộ nhớ đã tiêu thụ.

Phân biệt:

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Đếm số field đang có trong Hash | `HLEN` |
| Kiểm tra một field cụ thể | `HEXISTS` |
| Đọc tất cả field và value (thận trọng với Hash lớn) | `HGETALL` |
| Duyệt Hash lớn theo từng phần | `HSCAN` |
| Ước lượng bộ nhớ của một key để chẩn đoán | `MEMORY USAGE key` (nếu môi trường cho phép) |

`HLEN` có độ phức tạp O(1), không cần duyệt rồi đếm toàn bộ field ở phía client. Nhưng kết quả là trạng thái tại một thời điểm; không thể dùng `HLEN` rồi ghi ở lệnh khác để bảo đảm giới hạn số field khi có nhiều client đồng thời.

### 7.3. Đếm field không đồng nghĩa với đếm thực thể

Nếu Hash được dùng để lưu sản phẩm theo `productId → payload`, `HLEN` có thể tương ứng số sản phẩm. Nhưng nếu Hash còn chứa field metadata như `__version` hoặc `__updatedAt`, số field không còn chính là số sản phẩm.

Trong thiết kế dữ liệu, phải xác định liệu **mỗi field có đại diện đúng một thực thể cần đếm** hay không. Không suy diễn ý nghĩa nghiệp vụ của `HLEN` chỉ từ tên key.

## 8. Tình huống key vắng mặt, field vắng mặt và sai kiểu

Đây là bộ trường hợp biên nên kiểm tra khi viết ứng dụng hoặc test:

| Trạng thái đầu vào | `HSETNX key f v` | `HEXISTS key f` | `HDEL key f` | `HLEN key` |
| --- | --- | --- | --- | --- |
| Key **không tồn tại** | Tạo Hash, thêm field, trả `1` | `0` | `0` | `0` |
| Hash tồn tại, **field f chưa có** | Thêm field, trả `1` | `0` | `0` | Số field hiện có |
| Hash tồn tại, **field f đã có** | Không ghi đè, trả `0` | `1` | `1` và xóa field | Số field hiện có |
| Key tồn tại, kiểu là `string` | `WRONGTYPE` | `WRONGTYPE` | `WRONGTYPE` | `WRONGTYPE` |

**Chú ý về bảng:** mỗi ô mô tả **một lệnh chạy độc lập trên trạng thái đầu vào đã nêu**, không phải chạy tuần tự từ trái sang phải. Vì `HSETNX` và `HDEL` có thể thay đổi Hash, kết quả của các lệnh chạy sau sẽ phụ thuộc trạng thái mới.

Ví dụ thử lỗi kiểu:

```redis
SET demo:hash:wrongtype "plain-string"
TYPE demo:hash:wrongtype
HLEN demo:hash:wrongtype
```

Lệnh `TYPE` cho `string`, còn `HLEN` báo lỗi kiểu dữ liệu. Khi gặp `WRONGTYPE`, cần kiểm tra thiết kế key namespace và nguồn ghi, không nên tự động chuyển đổi hay ghi đè dữ liệu chưa rõ chủ sở hữu.

## 9. TTL, vòng đời của Hash và ảnh hưởng khi xóa field

Trong Redis, các lệnh `HSETNX`, `HEXISTS`, `HDEL` và `HLEN` **không dùng để đặt TTL**. Với TTL ở cấp key, ứng dụng có thể dùng `EXPIRE`/`PEXPIRE` để đặt thời hạn của **toàn bộ Hash**:

```redis
HSET demo:hash:session:s77 status "active"
EXPIRE demo:hash:session:s77 600
TTL demo:hash:session:s77

HSETNX demo:hash:session:s77 device "mobile"
TTL demo:hash:session:s77

HDEL demo:hash:session:s77 status
TTL demo:hash:session:s77
```

Trong ví dụ này, sau khi tạo thêm field `device` hoặc xóa field `status`, TTL cấp key vẫn được duy trì vì Hash còn field `device`. Nếu xóa luôn `device`:

```redis
HDEL demo:hash:session:s77 device
EXISTS demo:hash:session:s77
TTL demo:hash:session:s77
```

`EXISTS` trả `0` và `TTL` trả `-2` vì Hash đã hết field và key bị xóa. Nếu lúc này gọi `HSETNX` với key cũ, nó sẽ tạo Hash mới, mặc định không có TTL.

**Phân biệt khả năng theo phiên bản:** Redis từ phiên bản 7.4 có hỗ trợ các lệnh expiration cho **từng hash field** (chẳng hạn `HEXPIRE` và `HPEXPIRE`). Đây là cơ chế khác với bốn lệnh đang học. Khi triển khai field-level TTL, cần kiểm tra phiên bản Redis và client, cũng như ngữ nghĩa riêng của các lệnh đó. Không giả định `EXPIRE key 600` đặt thời hạn độc lập cho từng field.

Khi quản lý cache, session hay dữ liệu tạm thời:

1. Quy định Hash có TTL cấp key hay field-level TTL phù hợp với yêu cầu.
2. Đặt TTL cùng quy trình khởi tạo một cách nhất quán; một `HSETNX` rồi `EXPIRE` gửi riêng có thể để lại key không TTL nếu client lỗi giữa hai lệnh.
3. Khi xóa field cuối, coi key đã không còn và mọi TTL cũ đã mất.
4. Kiểm tra `TTL`/`PTTL` khi cần chẩn đoán: `-1` là key tồn tại nhưng không có expiration; `-2` là key không tồn tại.
5. Không dùng HSETNX thay cho cơ chế lock phân tán; khóa Redis có yêu cầu về quyền sở hữu, thời hạn lease và điều kiện giải phóng khác với “field chưa có”.

## 10. Ứng dụng thực tế: khởi tạo trạng thái và xóa thuộc tính

### 10.1. Khởi tạo field mặc định trong hồ sơ

Một dịch vụ `shop` muốn field `preferredLanguage` mặc định là `vi` khi người dùng chưa tự chọn:

```redis
HSETNX prod:shop:profile:u42 preferredLanguage "vi"
HGET prod:shop:profile:u42 preferredLanguage
```

Nếu field chưa tồn tại, Redis thêm giá trị mặc định. Nếu người dùng đã lưu `"en"` trước đó, giá trị `"en"` được giữ nguyên.

**Lưu ý phân quyền:** tên key cần chứa đúng định danh người dùng đã được xác thực/ủy quyền; `HSETNX` không kiểm tra quyền ai được chỉnh profile. Nếu muốn thiết lập mặc định cho nhiều field bằng một giao dịch cùng điều kiện, cần thiết kế thêm, vì `HSETNX` chỉ xử lý một field mỗi lệnh.

### 10.2. Loại bỏ thuộc tính cache hết hiệu lực

Giả sử cache sản phẩm có ba field:

```redis
HSET prod:shop:catalog:product:p104 title "Ao thun" price "250000" oldBadge "HOT"
HLEN prod:shop:catalog:product:p104
HDEL prod:shop:catalog:product:p104 oldBadge
HEXISTS prod:shop:catalog:product:p104 oldBadge
HLEN prod:shop:catalog:product:p104
```

Các kết quả chính: trước xóa có 3 field; `HDEL` trả `1`; `HEXISTS` trả `0`; sau xóa `HLEN` trả `2`. Cả `title` và `price` còn nguyên.

### 10.3. Đếm số field đã đánh dấu xử lý

Một Hash có thể dùng field làm ID yêu cầu, value làm trạng thái:

```redis
HSETNX demo:hash:processed-batch req-101 "received"
HSETNX demo:hash:processed-batch req-102 "received"
HLEN demo:hash:processed-batch
```

`HLEN` trả `2`. Gọi lại `HSETNX` cho `req-101` sẽ trả `0`, không tăng số lượng field.

Tuy nhiên, **đã lưu field không đồng nghĩa đã xử lý thành công yêu cầu**. Nếu hệ thống crash ngay sau khi đánh dấu `received`, cơ chế retry phải phân biệt yêu cầu “đã nhận” và “đã hoàn tất”, hoặc có phương án giao dịch/điều phối phù hợp. Tránh coi `HSETNX` là bảo đảm exactly-once cho toàn bộ công việc bên ngoài Redis.

### 10.4. Giao tiếp nhiều dịch vụ và thiết kế namespace

Trong cùng Redis, đừng dùng key chung chung như `user:42` nếu các dịch vụ có thể ghi cùng tên với kiểu khác. Sử dụng mẫu theo quyền sở hữu, ví dụ:

```text
prod:shop:profile:u42
prod:shop:catalog:product:p104
prod:payment:reconciliation:batch:b88
```

Việc chọn Hash hay một kiểu khác phụ thuộc vào nhu cầu truy cập từng field. Prefix là quy ước tổ chức, không tự tạo phân quyền hoặc cách ly tài nguyên; các quyền truy cập và TTL phải được cấu hình riêng.

## 11. Java với Jedis: thao tác an toàn trên Hash

Trong Java, có thể gọi bốn lệnh bằng **Jedis**. Ví dụ dưới đây giả định Redis phục vụ thực hành chạy tại `localhost:6379` và dự án đã thêm dependency Jedis tương thích. Không dùng dữ liệu sản xuất khi chạy demo vì ví dụ có thao tác `DEL` trên key thử nghiệm.

```java
import redis.clients.jedis.Jedis;

public class RedisHashFieldCommands {
    public static void main(String[] args) {
        String key = "demo:hash:java:profile:u42";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Khoi tao trang thai demo co the chay lai
            jedis.del(key);

            long firstInsert = jedis.hsetnx(key, "status", "pending");
            long secondInsert = jedis.hsetnx(key, "status", "approved");

            boolean statusExists = jedis.hexists(key, "status");
            String currentStatus = jedis.hget(key, "status");
            long fieldCount = jedis.hlen(key);

            System.out.println("HSETNX first = " + firstInsert);   // 1
            System.out.println("HSETNX second = " + secondInsert); // 0
            System.out.println("HEXISTS = " + statusExists);       // true
            System.out.println("HGET = " + currentStatus);        // pending
            System.out.println("HLEN = " + fieldCount);           // 1

            long removed = jedis.hdel(key, "status", "missingField");
            System.out.println("HDEL removed = " + removed);       // 1
            System.out.println("HLEN after = " + jedis.hlen(key)); // 0
            System.out.println("Key exists = " + jedis.exists(key)); // false
        }
    }
}
```

Trong ví dụ, `hsetnx` và `hdel` trả về số lượng/biểu thị kết quả tương ứng; `hexists` trả về boolean và `hlen` là số field. Tên phương thức, overload và kiểu trả về cụ thể có thể khác theo phiên bản thư viện: cần đối chiếu API của phiên bản Jedis dùng trong dự án, nhất là khi triển khai kết nối Redis Cluster.

### 11.1. Viết một helper chỉ khởi tạo khi thiếu field

```java
public static boolean initializeIfMissing(
        Jedis jedis, String key, String field, String initialValue) {
    return jedis.hsetnx(key, field, initialValue) == 1L;
}
```

Hàm trả `true` khi **chính lời gọi này** tạo field, `false` khi field đã tồn tại. Không nên diễn giải `false` thành “lỗi”: field có thể đã được khởi tạo hợp lệ bởi client khác.

### 11.2. Không tạo giao dịch nhiều bước giả bằng HEXISTS

Đoạn sau có race condition:

```java
if (!jedis.hexists(key, "createdBy")) {
    jedis.hset(key, "createdBy", "checkout-service");
}
```

Client khác có thể thêm field giữa `hexists` và `hset`. Nếu mục tiêu chỉ là “khởi tạo một lần”, viết:

```java
boolean inserted = jedis.hsetnx(key, "createdBy", "checkout-service") == 1L;
```

Nếu yêu cầu phức tạp hơn, ví dụ “chỉ cập nhật `status` nếu `version` bằng phiên bản mong đợi”, cần cân nhắc `WATCH`/`MULTI`/`EXEC` hoặc script nguyên tử. `HSETNX` chỉ kiểm tra sự tồn tại của **một field**.

### 11.3. Cách xử lý giá trị trả về

Khi mapping kết quả vào nghiệp vụ, hãy diễn giải cụ thể:

| Lệnh Jedis | Điều nên kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `hsetnx` | Trả `1` hay `0`? | `1` = vừa tạo field; `0` = field đã tồn tại |
| `hexists` | `true` hay `false`? | Chỉ là trạng thái tại thời điểm kiểm tra |
| `hdel` | Số field thực tế bị xóa | `0` có thể là yêu cầu xóa lặp lại, không nhất thiết là lỗi |
| `hlen` | Số field hiện tại | Không dùng làm kiểm tra quota nguyên tử nếu sau đó còn ghi |

Phần lớn client Redis ném ngoại lệ khi kết nối lỗi hoặc lệnh trả lỗi Redis như `WRONGTYPE`. Không trộn lỗi giao tiếp/lỗi kiểu dữ liệu với kết quả hợp lệ `0`; hai loại cần được xử lý khác nhau.

## 12. Hiệu năng và vận hành Hash lớn

Các lệnh `HSETNX`, `HEXISTS` và `HLEN` có độ phức tạp danh nghĩa O(1), trong khi `HDEL` với nhiều field là O(N) theo số field chỉ định. Điều này hữu ích khi Hash có nhiều field, nhưng vẫn nên xét:

- **Kích thước value:** field ít nhưng value rất lớn vẫn tốn bộ nhớ và băng thông; `HLEN` không phản ánh kích thước này.
- **Số field trong một Hash:** Hash cực lớn làm nhiều thao tác quản trị, sao lưu, replication và truy xuất toàn bộ phức tạp hơn. Không gọi `HGETALL` bừa bãi trên Hash khổng lồ.
- **Một key tập trung tải:** trong Redis Cluster, một Hash là **một key tại một hash slot**. Không thể chia riêng field của cùng một key Hash ra nhiều slot để phân phối tải bằng hash tag; cần chia thành nhiều Hash key nếu thực sự phải phân tán.
- **Xóa hàng loạt:** `HDEL key f1 f2 ...` có thể xóa nhiều field trong một lệnh, nhưng danh sách quá dài có thể làm một lệnh chạy lâu. Cân nhắc batch vừa phải theo nhu cầu thực tế.
- **Theo dõi key:** dùng `TYPE`, `HLEN`, `TTL` để chẩn đoán; với Hash lớn cần duyệt, ưu tiên `HSCAN` và xử lý khả năng phần tử lặp khi dữ liệu thay đổi.
- **Đồng thời:** một lệnh đơn nguyên tử không đồng nghĩa mọi chuỗi thao tác giữa các service là giao dịch. Xác định rõ phần nào cần bảo vệ điều kiện.

Redis có thể sử dụng encoding nội bộ tiết kiệm bộ nhớ cho Hash nhỏ rồi thay đổi khi Hash phát triển. Chi tiết encoding phụ thuộc phiên bản và cấu hình; không nên dựa vào chúng để định nghĩa hành vi chức năng của `HSETNX`, `HEXISTS`, `HDEL` hoặc `HLEN`.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Sự thật | Cách xử lý |
| --- | --- | --- |
| `HSETNX` chỉ hoạt động khi key đã tồn tại | Key thiếu sẽ được tạo thành Hash | Kiểm tra key/schema đầu vào và quản lý TTL sau khi tạo |
| `HSETNX` sẽ thay value rỗng bằng giá trị mới | Field có value rỗng vẫn **tồn tại** | Dùng cập nhật có điều kiện khác nếu muốn thay giá trị rỗng |
| `HSETNX` giúp thao tác nhiều field nguyên tử | Lệnh chỉ đặt **một field** | Với nhiều điều kiện/field, dùng transaction hoặc script |
| `HEXISTS=0` nghĩa là Hash chắc chắn tồn tại nhưng thiếu field | Key có thể hoàn toàn không tồn tại | Phân biệt qua kiểm tra trạng thái nếu nghiệp vụ cần |
| `HEXISTS=1` chứng minh giá trị đúng hoặc hợp lệ | Chỉ chứng minh field đang tồn tại | Dùng `HGET` và kiểm tra giá trị/schema |
| `HDEL key f1 f2` luôn trả về `2` | Trả về số field **thực sự đã xóa** | Phân tích kết quả theo trạng thái key |
| `HDEL` giống `DEL` | `HDEL` xóa field; `DEL` xóa nguyên key | Chọn đúng phạm vi xóa |
| Hash xóa hết field vẫn tồn tại rỗng | Redis xóa luôn key Hash | Chú ý TTL và tái khởi tạo |
| `HLEN` là số byte | `HLEN` là số field | Dùng công cụ đo kích thước nếu cần bộ nhớ |
| `HLEN` có thể bảo đảm giới hạn field khi theo sau là `HSET` | Trạng thái có thể đổi giữa hai lệnh | Gộp kiểm tra và cập nhật nguyên tử nếu cần |
| Thay field bằng `HSETNX` tự gia hạn TTL | Bốn lệnh trong bài không tự đặt/gia hạn TTL cấp key | Thiết kế chính sách expiration riêng |
| Mọi trường hợp trả `0` đều là lỗi | `0` thường là kết quả hợp lệ của điều kiện không đạt/field vắng mặt | Phân biệt lỗi Redis/transport với kết quả lệnh |

## 14. Bài thực hành: quan sát đủ bốn lệnh

Thực hiện trên Redis dùng cho học tập, chỉ dùng key có prefix `demo:hash:lab:`. Dưới đây là từng bài nhỏ độc lập; có thể xóa key demo trước khi chạy lại để nhận kết quả dự kiến.

### Bài 1: HSETNX chỉ khởi tạo một lần

```redis
DEL demo:hash:lab:init
HSETNX demo:hash:lab:init status "new"
HSETNX demo:hash:lab:init status "processed"
HGET demo:hash:lab:init status
HEXISTS demo:hash:lab:init status
HLEN demo:hash:lab:init
```

**Kỳ vọng:** hai lần `HSETNX` trả `1` rồi `0`; value cuối vẫn là `new`; `HEXISTS` trả `1`; `HLEN` trả `1`.

### Bài 2: HEXISTS với field rỗng và field thiếu

```redis
DEL demo:hash:lab:exists
HSET demo:hash:lab:exists note ""
HEXISTS demo:hash:lab:exists note
HEXISTS demo:hash:lab:exists missing
HEXISTS demo:hash:lab:does-not-exist note
```

**Kỳ vọng:** `1`, `0` và `0`. Phân biệt “có field với value rỗng” với “không có field”.

### Bài 3: HDEL đếm số field thực sự đã xóa

```redis
DEL demo:hash:lab:delete
HSET demo:hash:lab:delete a "1" b "2" c "3"
HDEL demo:hash:lab:delete a unknown
HLEN demo:hash:lab:delete
HDEL demo:hash:lab:delete b c
EXISTS demo:hash:lab:delete
HLEN demo:hash:lab:delete
```

**Kỳ vọng:** lệnh `HDEL` đầu trả `1`; `HLEN` còn `2`; lệnh `HDEL` sau trả `2`; `EXISTS` trả `0`; `HLEN` trả `0`.

### Bài 4: HLEN không tăng khi cập nhật field cũ

```redis
DEL demo:hash:lab:count
HSET demo:hash:lab:count f1 "A" f2 "B"
HLEN demo:hash:lab:count
HSET demo:hash:lab:count f1 "A2"
HLEN demo:hash:lab:count
HSETNX demo:hash:lab:count f3 "C"
HLEN demo:hash:lab:count
```

**Kỳ vọng:** `HLEN` là `2`, `2` rồi `3`. Cập nhật field cũ chỉ đổi value; thêm field mới làm số lượng tăng.

### Bài 5: key sai kiểu

```redis
SET demo:hash:lab:wrong "plain-text"
TYPE demo:hash:lab:wrong
HEXISTS demo:hash:lab:wrong f1
```

**Kỳ vọng:** `TYPE` trả `string`; `HEXISTS` báo `WRONGTYPE`. Hãy giải thích vì sao lỗi kiểu khác với kết quả `0`.

### Bài 6: TTL khi Hash bị xóa hết field

```redis
DEL demo:hash:lab:ttl
HSETNX demo:hash:lab:ttl onlyField "value"
EXPIRE demo:hash:lab:ttl 300
TTL demo:hash:lab:ttl
HDEL demo:hash:lab:ttl onlyField
TTL demo:hash:lab:ttl
HSETNX demo:hash:lab:ttl onlyField "new"
TTL demo:hash:lab:ttl
```

**Kỳ vọng:** lần đầu TTL là số dương gần 300; sau khi xóa field cuối `TTL` là `-2`; sau khi tái tạo Hash mà chưa đặt TTL thì `TTL` là `-1`.

## 15. Bài tập thiết kế: quản lý trạng thái theo đơn hàng

**Tình huống:** Dịch vụ quản lý đơn hàng dùng Redis Hash `prod:shop:order:o77:meta` với các field:

```text
createdBy    -> "checkout-service"
status       -> "pending"
channel      -> "web"
```

Yêu cầu:

1. Khi đơn hàng được tạo, chỉ gán `createdBy` lần đầu; một tác vụ retry không được ghi đè.
2. Trước khi hiển thị nhãn kênh, UI cần biết field `channel` có tồn tại hay không.
3. Khi bỏ tính năng hiển thị `channel`, ứng dụng phải xóa riêng field này.
4. Một công cụ quan sát muốn đếm số field còn lại.

**Lời giải thao tác:**

```redis
HSET prod:shop:order:o77:meta status "pending" channel "web"
HSETNX prod:shop:order:o77:meta createdBy "checkout-service"
HSETNX prod:shop:order:o77:meta createdBy "retry-worker"
HEXISTS prod:shop:order:o77:meta channel
HDEL prod:shop:order:o77:meta channel
HLEN prod:shop:order:o77:meta
HGET prod:shop:order:o77:meta createdBy
```

Nếu key ban đầu chưa tồn tại, `HSET` thêm hai field, `HSETNX` đầu thêm một field, `HSETNX` sau trả `0` và giữ `checkout-service`. `HEXISTS channel` trước khi xóa trả `1`; `HDEL` xóa một field; `HLEN` lúc cuối là `2`.

**Câu hỏi nâng cao:** Nếu trạng thái `status` chỉ được phép chuyển từ `pending` sang `confirmed`, có nên dùng `HSETNX`? **Không**, vì field `status` đã tồn tại. Đây là bài toán *compare-and-set theo giá trị hiện tại*, cần transaction/script hoặc cơ chế cập nhật có điều kiện phù hợp. `HSETNX` chỉ kiểm tra field thiếu, không kiểm tra nội dung.

## 16. Tự kiểm tra trước khi sử dụng trong production

1. **Phạm vi:** code đang thao tác trên field của Hash hay trên cả key Redis? Chọn `HDEL` hoặc `DEL` đúng mục đích.
2. **Giá trị trả về:** ứng dụng phân biệt `1`/`0` của `HSETNX`, `HEXISTS`, số field bị xóa của `HDEL` và số field của `HLEN` chưa?
3. **Trường hợp biên:** key không tồn tại, field không tồn tại, field có value rỗng và key sai kiểu đã được xử lý chưa?
4. **Tính nguyên tử:** điều kiện ghi có thể thực hiện bằng đúng một `HSETNX` không? Nếu có nhiều bước, đã có cơ chế bảo vệ đồng thời phù hợp chưa?
5. **TTL:** Hash được tạo mới cần TTL không? Nếu field cuối bị xóa rồi Hash tái tạo, expiration có được thiết lập lại không?
6. **Mô hình dữ liệu:** việc đếm field bằng `HLEN` có thực sự đúng với khái niệm “số thực thể” trong nghiệp vụ không?
7. **Hiệu năng:** Hash có quá lớn hoặc tập trung quá nhiều truy cập lên một key không? Có gọi `HGETALL` ngoài ý muốn không?
8. **Bảo mật:** key/field có chứa dữ liệu nhạy cảm, định danh tenant hoặc quyền truy cập cần kiểm tra ở lớp ứng dụng không?

`HSETNX` giúp khởi tạo field **một lần** mà không ghi đè, `HEXISTS` trả lời **field có tồn tại không**, `HDEL` xóa **đúng các field được chỉ định**, còn `HLEN` đếm **số field**. Nắm vững phạm vi từng lệnh, kết quả trả về và giới hạn nguyên tử của thao tác đơn lẻ sẽ giúp sử dụng Redis Hash hiệu quả trong cache, trạng thái nghiệp vụ và dịch vụ Java.
