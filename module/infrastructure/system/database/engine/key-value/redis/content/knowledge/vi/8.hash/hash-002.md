# HSET, HGET, HMGET và HGETALL trong Redis Hash

Redis **Hash** lưu nhiều cặp **field → value** bên trong **một key**. Đây là cấu trúc phù hợp khi một đối tượng có nhiều thuộc tính và ứng dụng thường cần cập nhật hoặc đọc từng thuộc tính mà không phải lấy toàn bộ đối tượng ra rồi ghi lại. Bốn lệnh nền tảng là:

- `HSET`: thêm hoặc cập nhật một hay nhiều field.
- `HGET`: đọc giá trị của một field.
- `HMGET`: đọc một nhóm field theo thứ tự yêu cầu.
- `HGETALL`: lấy toàn bộ các cặp field–value của Hash.

Bài thuộc chương **Hash** trong mô-đun học Redis, là nền tảng cho thiết kế khóa, cache, TTL, giao dịch, replication, clustering, kết nối Java và chẩn đoán hiệu năng. Trọng tâm không chỉ là nhớ cú pháp, mà là chọn đúng lệnh theo **số field cần đọc, chi phí truyền dữ liệu và ngữ nghĩa khi dữ liệu thiếu hoặc đang được cập nhật**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **key của Redis** với **field trong Hash**, và hiểu Hash khác String lưu JSON như thế nào.
2. Sử dụng `HSET` để tạo Hash, thêm field, cập nhật field và đọc đúng giá trị trả về.
3. Sử dụng `HGET` và nhận biết kết quả khi field hoặc key không tồn tại.
4. Sử dụng `HMGET` để đọc nhiều field, xử lý vị trí `nil` và giữ liên hệ giữa field yêu cầu với giá trị được trả.
5. Sử dụng `HGETALL` và biết khi nào không nên lấy toàn bộ Hash.
6. So sánh chi phí của từng lệnh với kích thước Hash và số field cần đọc.
7. Kết hợp bốn lệnh với TTL, quy tắc đặt tên khóa, xử lý lỗi `WRONGTYPE` và truy cập Java client.

## 2. Mô hình dữ liệu: một key chứa nhiều field

Ví dụ, ứng dụng lưu hồ sơ người dùng `42`:

```text
Redis database
  |
  +-- key: user:42             (type = hash)
         |
         +-- name          -> "Linh"
         +-- email         -> "linh@example.test"
         +-- tier          -> "gold"
         +-- login_count   -> "7"
```

Trong ví dụ này:

- `user:42` là **key** trong keyspace Redis. Có thể kiểm tra kiểu bằng `TYPE user:42`.
- `name`, `email`, `tier`, `login_count` là **field**, không phải các key độc lập trong keyspace.
- `"Linh"` hoặc `"7"` là **value** của từng field. Về bản chất, field và value được Redis xử lý như chuỗi byte; ứng dụng tự quyết định quy tắc mã hóa, kiểu số và cách diễn giải nội dung.
- Một Hash không tự có schema cố định: các đối tượng khác nhau có thể có tập field khác nhau. Ứng dụng phải tự quy định field bắt buộc, giá trị hợp lệ và version dữ liệu.

Sơ đồ thao tác:

```mermaid
flowchart LR
    Client["Ứng dụng / redis-cli"] -->|"HSET user:42 name Linh"| Redis["Redis server"]
    Client -->|"HMGET user:42 name tier"| Redis
    Redis --> Hash["Key: user:42 · Hash"]
    Hash --> Name["name = Linh"]
    Hash --> Tier["tier = gold"]
    Hash --> Count["login_count = 7"]
    Redis -->|"Giá trị theo lệnh"| Client
```

Hash thích hợp để lưu các thuộc tính liên quan của một đối tượng; không nên hiểu là một bảng quan hệ có truy vấn `JOIN`, index theo mọi field hay kiểm tra schema tự động.

## 3. Tổng quan cú pháp và kết quả

| Lệnh | Cú pháp cơ bản | Công việc | Kết quả chính |
| --- | --- | --- | --- |
| `HSET` | `HSET key field value [field value ...]` | Tạo, thêm hoặc cập nhật field | **Số field mới được thêm** (integer); field có sẵn được cập nhật không tính là mới |
| `HGET` | `HGET key field` | Đọc một field | Giá trị field; `nil` nếu key/field không tồn tại |
| `HMGET` | `HMGET key field [field ...]` | Đọc nhiều field được chỉ định | Danh sách giá trị **đúng thứ tự field được yêu cầu**, `nil` ở các vị trí thiếu |
| `HGETALL` | `HGETALL key` | Đọc tất cả field–value | Toàn bộ các cặp field–value; kết quả rỗng nếu key không tồn tại |

Các lệnh trên thao tác với **key có kiểu Hash**. Nếu một key đã tồn tại với kiểu String hoặc List, gọi những lệnh này trên key đó thường trả lỗi `WRONGTYPE`. Một key chưa tồn tại là trường hợp hợp lệ để `HSET` tạo Hash.

### 3.1. Điều kiện để chạy ví dụ

Các đoạn lệnh sử dụng `redis-cli` trên Redis standalone phục vụ ở `127.0.0.1:6379`. Với Docker Compose có service tên `redis`, có thể thay `redis-cli` bằng `docker compose exec redis redis-cli`. Nếu instance bật ACL/TLS, cấu hình kết nối và quyền tương ứng.

Hãy sử dụng một Redis **thực hành riêng**, bởi các ví dụ sẽ tạo và thay đổi key `demo:hash:*`. Để có kết quả có thể đối chiếu, chọn tiền tố này thay vì đụng vào khóa thực của ứng dụng.

## 4. `HSET` — tạo Hash và thêm hoặc cập nhật field

### 4.1. Thêm một field mới

```bash
redis-cli HSET demo:hash:user:42 name "Linh"
redis-cli TYPE demo:hash:user:42
redis-cli HGET demo:hash:user:42 name
```

Kết quả dự kiến:

```text
HSET ...                 -> (integer) 1
TYPE ...                 -> hash
HGET ... name            -> "Linh"
```

Khi key chưa tồn tại, `HSET` **tạo một Hash** và ghi field đầu tiên. Giá trị `1` cho biết một field mới đã được thêm.

### 4.2. Cập nhật field đã tồn tại

```bash
redis-cli HSET demo:hash:user:42 name "Linh Nguyen"
redis-cli HGET demo:hash:user:42 name
```

Lệnh `HSET` đầu tiên dự kiến trả `0`, vì `name` đã tồn tại và chỉ được **cập nhật giá trị**; `HGET` tiếp theo trả `"Linh Nguyen"`.

Đây là khác biệt quan trọng: **`HSET` trả `0` không có nghĩa thao tác thất bại**. Redis có thể đã cập nhật field thành công, nhưng số field *mới được tạo* là 0.

### 4.3. Thêm hoặc cập nhật nhiều field trong một lệnh

```bash
redis-cli HSET demo:hash:user:42 \
  name "Linh" \
  email "linh@example.test" \
  tier "gold" \
  login_count "7"
```

Cú pháp nhiều dòng với dấu `\` ở cuối dòng dành cho shell hỗ trợ kiểu nối dòng này (ví dụ bash). Trên PowerShell hoặc terminal khác, dùng một dòng:

```text
HSET demo:hash:user:42 name "Linh" email "linh@example.test" tier "gold" login_count "7"
```

Giả sử chỉ field `name` đã tồn tại, ba field `email`, `tier` và `login_count` mới được thêm, lệnh trả `3`. Nếu các field đều đã tồn tại, lệnh vẫn cập nhật giá trị nhưng trả `0`.

**Nhiều cặp field–value trong một `HSET` được thực thi như một lệnh Redis nguyên tử.** Một client khác không quan sát trạng thái khi `name` đã đổi nhưng `tier` của chính lệnh đó còn chưa đổi. Nếu ứng dụng gửi bốn lệnh `HSET` riêng biệt, các client khác có thể thấy trạng thái trung gian giữa các lệnh.

### 4.4. `HSET` không thay cả đối tượng Hash

Ví dụ đang có:

```text
name  = "Linh"
email = "linh@example.test"
tier  = "gold"
```

Chạy:

```bash
redis-cli HSET demo:hash:user:42 tier "silver"
```

Redis chỉ cập nhật `tier`. Field `name` và `email` vẫn được giữ lại.

Nếu muốn xóa một field không còn sử dụng, dùng `HDEL key field`. Việc ghi tập field mới bằng `HSET` **không tự xóa các field cũ chưa được đề cập**, nên không thể coi `HSET` là thao tác thay toàn bộ Hash theo schema mới.

## 5. `HGET` — đọc đúng một field

Cú pháp:

```text
HGET key field
```

Ví dụ:

```bash
redis-cli HGET demo:hash:user:42 name
redis-cli HGET demo:hash:user:42 tier
redis-cli HGET demo:hash:user:42 email
```

Redis đọc trực tiếp field trong Hash; ứng dụng không phải nhận toàn bộ Hash. Đây là lựa chọn hợp lý nếu màn hình chỉ cần một thuộc tính, ví dụ cấp thành viên `tier`.

### 5.1. Key hoặc field không tồn tại

```bash
redis-cli HGET demo:hash:user:42 unknown_field
redis-cli HGET demo:hash:missing name
```

Cả hai trường hợp đều trả **nil / null tương ứng với giao thức hoặc client**. `HGET` riêng lẻ không phân biệt được giữa “key Hash tồn tại nhưng thiếu field” và “key không tồn tại”.

Nếu nghiệp vụ cần biết rõ lý do, có thể kiểm tra thêm:

```bash
redis-cli EXISTS demo:hash:user:42
redis-cli HEXISTS demo:hash:user:42 unknown_field
redis-cli TYPE demo:hash:user:42
```

- `EXISTS` kiểm tra có **key** hay không.
- `HEXISTS` kiểm tra có **field** trong Hash hay không.
- `TYPE` xác định kiểu dữ liệu của key.

Các lệnh kiểm tra riêng rẽ có thể quan sát trạng thái thay đổi giữa hai lần gọi. Nếu cần một kết quả nhất quán phục vụ quyết định quan trọng, hãy thiết kế thao tác nguyên tử phù hợp.

### 5.2. Phân biệt field rỗng với field không tồn tại

```bash
redis-cli HSET demo:hash:user:42 nickname ""
redis-cli HGET demo:hash:user:42 nickname
redis-cli HEXISTS demo:hash:user:42 nickname
```

`nickname` **tồn tại** với value là chuỗi rỗng, khác với `nil` của field thiếu. `HEXISTS` trả `1` cho field này. Trong Java hoặc API khác, cần phân biệt `null` và `""`; nếu nhập nhằng, ứng dụng dễ ghi đè hoặc coi một giá trị hợp lệ là không có dữ liệu.

## 6. `HMGET` — đọc nhiều field được chọn

Cú pháp:

```text
HMGET key field [field ...]
```

Giả sử Hash đang chứa:

```text
name = "Linh"
email = "linh@example.test"
tier = "silver"
```

Đọc hai field:

```bash
redis-cli HMGET demo:hash:user:42 name tier
```

Kết quả theo đúng thứ tự yêu cầu:

```text
1) "Linh"
2) "silver"
```

Đọc thêm một field chưa có:

```bash
redis-cli HMGET demo:hash:user:42 email nickname_not_found name
```

Kết quả:

```text
1) "linh@example.test"
2) (nil)
3) "Linh"
```

**Vị trí trong danh sách là hợp đồng quan trọng của `HMGET`**. Phần tử thứ nhất ứng với `email`, phần tử thứ hai ứng với `nickname_not_found`, phần tử thứ ba ứng với `name`. Ứng dụng không nên xóa các mục `nil` khỏi danh sách rồi mới ghép theo chỉ số, vì làm vậy có thể ghép sai field và value.

### 6.1. Nếu key không tồn tại

```bash
redis-cli HMGET demo:hash:missing name tier email
```

Lệnh trả ba giá trị `nil`, tương ứng ba field đã hỏi. Nó **không** trả một danh sách không có phần tử. Điều này khác với `HGETALL` trên key không tồn tại, vốn trả kết quả rỗng.

### 6.2. Tại sao dùng `HMGET` thay cho nhiều `HGET`?

Nếu cần `name`, `tier` và `email`, có thể gọi ba lệnh `HGET` riêng. `HMGET` thường thuận tiện hơn vì:

1. **Giảm số lượt trao đổi mạng**: một lệnh thay cho ba request–response khi client gửi và chờ tuần tự.
2. **Rõ danh sách field cần đọc**: kết quả gắn với thứ tự đối số.
3. **Một thời điểm thực thi lệnh**: các field được đọc trong cùng một lệnh Redis; với ba `HGET` độc lập, tác vụ ghi khác có thể xen giữa các lệnh.

Tổng chi phí `HMGET` vẫn phụ thuộc **số field được yêu cầu**, nên không gửi hàng nghìn field một cách vô hạn chỉ để tránh gọi lại Redis. Nếu response quá lớn, cần phân lô theo yêu cầu latency và bộ nhớ client.

### 6.3. `HMGET` trả value, không kèm tên field trong kết quả

Redis trả danh sách các value theo thứ tự, không trả cấu trúc field–value đầy đủ như `HGETALL`. Vì vậy, code client phải biết danh sách field đầu vào hoặc dùng API thư viện giữ tương ứng field–value.

## 7. `HGETALL` — lấy toàn bộ Hash

Cú pháp:

```text
HGETALL key
```

```bash
redis-cli HGETALL demo:hash:user:42
```

Nếu đã chạy tuần tự các ví dụ phía trên, Hash còn có `login_count` và `nickname` (chuỗi rỗng). Đầu ra từ CLI ở chế độ RESP2 có thể hiển thị:

```text
1) "name"
2) "Linh"
3) "tier"
4) "silver"
5) "email"
6) "linh@example.test"
7) "login_count"
8) "7"
9) "nickname"
10) ""
```

Đây là **một ví dụ thứ tự có thể xuất hiện**, không phải thứ tự ổn định. Redis không cam kết `HGETALL` sắp field theo thứ tự thêm vào, theo tên hay theo thứ tự schema.

- Với RESP2, các field và value thường được biểu diễn thành danh sách phẳng luân phiên `field, value, field, value, ...`.
- Với RESP3, phản hồi có thể mang kiểu dữ liệu **map**.
- `redis-cli` và các thư viện như Lettuce hoặc Jedis có thể chuyển dạng phản hồi thành cặp field–value hay `Map`. Không viết parser dựa trên thứ tự hiển thị cố định của CLI.

### 7.1. Hash không tồn tại trả gì?

```bash
redis-cli HGETALL demo:hash:missing
```

Kết quả là một **tập rỗng**, không có field–value nào. Điều này thường giống trường hợp key Hash đã bị xóa hết field: khi field cuối cùng bị `HDEL`, key Hash không còn tồn tại. `HGETALL` không dùng để phân biệt các trạng thái xóa trước đó.

### 7.2. Chỉ nên dùng `HGETALL` khi cần toàn bộ đối tượng

Ví dụ một trang hồ sơ cần tất cả thuộc tính của `user:42`, và Hash thường chỉ có 5–15 field ngắn, `HGETALL` giúp lấy đủ dữ liệu qua một lệnh.

Ngược lại, nếu một Hash chứa hàng trăm nghìn field hoặc value rất lớn, `HGETALL` có thể khiến Redis:

- Duyệt toàn bộ Hash và tạo phản hồi lớn.
- Tiêu tốn CPU và thời gian phục vụ một lệnh dài.
- Tăng băng thông mạng và bộ nhớ dùng để nhận/giải mã dữ liệu ở phía client.
- Làm tăng độ trễ của những client khác nếu một lệnh chiếm đường thực thi lệnh chính quá lâu.

Khi chỉ cần ba field, dùng `HMGET`. Khi cần duyệt tuần tự **một Hash lớn** để kiểm kê hoặc xử lý nền, cân nhắc `HSCAN` cùng cơ chế cursor; `HSCAN` có giới hạn về trùng lặp và thay đổi trong lúc duyệt, nên không phải snapshot nhất quán.

## 8. So sánh độ phức tạp và chi phí sử dụng

| Lệnh | Độ phức tạp thời gian điển hình | Số dữ liệu trả về | Gợi ý sử dụng |
| --- | --- | --- | --- |
| `HSET key field value` | O(1) mỗi cặp field–value | Một số nguyên đếm field thêm mới | Ghi/sửa field cụ thể |
| `HSET` với N cặp | O(N) theo số cặp được gửi | Một số nguyên | Cập nhật vài field liên quan trong một lệnh |
| `HGET key field` | O(1) | Một value hoặc nil | Chỉ cần một thuộc tính |
| `HMGET key f1 ... fN` | O(N) theo số field yêu cầu | N value, có thể chứa nil | Chỉ cần một nhóm field đã biết |
| `HGETALL key` | O(M) theo tổng số field có trong Hash | M cặp field–value | Hash nhỏ/vừa và cần mọi field |

Trong bảng này, N là số field **được yêu cầu hoặc cập nhật**, còn M là tổng số field **hiện có trong Hash**. Kích thước byte của value và chi phí mạng vẫn ảnh hưởng độ trễ thực tế; O(1) không có nghĩa mọi `HGET` luôn mất đúng một khoảng thời gian cố định bất kể tải hay kích thước dữ liệu.

### 8.1. Ví dụ lựa chọn trong ứng dụng

Giả sử Hash có 200 field, nhưng trang danh sách người dùng chỉ cần `name` và `tier`.

- `HGETALL` sẽ trả **200 field và 200 value** dù trang chỉ sử dụng hai field.
- Hai lần `HGET` trả hai value, nhưng có thể tốn hai round-trip nếu chờ tuần tự.
- `HMGET key name tier` trả **đúng hai value trong một lần gọi** và thường là phương án phù hợp nhất.

Nếu trang chi tiết dùng 10 field trong một Hash chỉ có 10–12 field, `HGETALL` có thể đơn giản và hợp lý. Quyết định nên dựa trên **tỷ lệ field cần dùng, kích thước dữ liệu, số lần gọi và yêu cầu nhất quán**, không có quy tắc rằng mọi Hash đều phải đọc bằng một lệnh duy nhất.

## 9. Thực hành hoàn chỉnh với `redis-cli`

Bài thực hành sử dụng key `demo:hash:profile:1001` trên Redis dành riêng cho lab.

### 9.1. Khởi tạo đối tượng

```bash
redis-cli HSET demo:hash:profile:1001 name "Mai" email "mai@example.test" tier "basic" login_count "0"
redis-cli TYPE demo:hash:profile:1001
redis-cli HLEN demo:hash:profile:1001
```

Giả sử key chưa tồn tại, lệnh `HSET` trả `4`, `TYPE` trả `hash` và `HLEN` trả `4`. `HLEN` đếm số field trong Hash, không đếm số key thuộc database.

### 9.2. Đọc một phần và đọc toàn bộ

```bash
redis-cli HGET demo:hash:profile:1001 name
redis-cli HMGET demo:hash:profile:1001 email tier phone
redis-cli HGETALL demo:hash:profile:1001
```

Kết quả có ý nghĩa:

- `HGET ... name` trả `"Mai"`.
- `HMGET ... email tier phone` trả `"mai@example.test"`, `"basic"`, `nil`.
- `HGETALL` trả tất cả bốn cặp; thứ tự không xác định.

### 9.3. Cập nhật nhiều field cùng lúc

```bash
redis-cli HSET demo:hash:profile:1001 tier "premium" email "mai.new@example.test" city "Da Nang"
redis-cli HLEN demo:hash:profile:1001
redis-cli HMGET demo:hash:profile:1001 tier email city
```

Vì `tier` và `email` đã có, chỉ `city` là field mới; `HSET` dự kiến trả `1`. `HLEN` trở thành `5`. `HMGET` trả đúng ba value theo thứ tự `premium`, `mai.new@example.test`, `Da Nang`.

### 9.4. Kiểm tra field và xóa field

```bash
redis-cli HEXISTS demo:hash:profile:1001 city
redis-cli HDEL demo:hash:profile:1001 city
redis-cli HEXISTS demo:hash:profile:1001 city
redis-cli HGET demo:hash:profile:1001 city
redis-cli HGETALL demo:hash:profile:1001
```

Trước khi xóa, `HEXISTS` trả `1`; sau `HDEL`, trả `0` và `HGET` trả `nil`. Các field còn lại vẫn tồn tại.

### 9.5. Dọn key lab khi không còn cần dữ liệu

```bash
redis-cli UNLINK demo:hash:profile:1001
```

`UNLINK` gỡ key khỏi keyspace và có thể giải phóng bộ nhớ ở nền với đối tượng đủ phức tạp. Chỉ xóa **đúng key thực hành** đã tạo, tránh dùng `FLUSHDB` hay `FLUSHALL` trên một Redis dùng chung.

## 10. Nguyên tử ở cấp lệnh và xử lý cập nhật đồng thời

Redis thực thi mỗi lệnh `HSET`, `HGET`, `HMGET`, `HGETALL` thông thường như **một thao tác nguyên tử ở cấp lệnh** trên instance. Tuy nhiên, một chuỗi nhiều lệnh của ứng dụng **không tự biến thành một transaction**.

### 10.1. Một `HSET` nhiều field bảo vệ trạng thái trung gian trong lệnh

Giả sử application cần đổi đồng thời `tier` và `discount_rate` để hai giá trị luôn tương ứng:

```bash
redis-cli HSET demo:hash:account:42 tier "premium" discount_rate "0.10"
```

Hai field được cập nhật trong cùng một lệnh. Client khác không đọc được trạng thái đang cập nhật dở **giữa hai cặp field trong lệnh này**.

Nếu thay bằng hai lệnh độc lập:

```bash
redis-cli HSET demo:hash:account:42 tier "premium"
redis-cli HSET demo:hash:account:42 discount_rate "0.10"
```

Một client khác có thể `HMGET` sau lệnh thứ nhất và trước lệnh thứ hai, quan sát `tier = premium` nhưng `discount_rate` vẫn là giá trị cũ.

### 10.2. `HMGET` và `HGETALL` giúp lấy dữ liệu ở một lần đọc

Nếu đọc nhiều field liên quan trong **một `HMGET`**, chúng được lấy trong một lệnh; ứng dụng tránh việc lệnh ghi khác xen giữa hai lần `HGET` độc lập.

Tuy vậy, response có thể **cũ ngay sau khi Redis trả về** nếu client khác tiếp tục cập nhật dữ liệu. `HMGET` không khóa Hash cho những thao tác sau đó của ứng dụng.

### 10.3. Phần xử lý “đọc–tính–ghi” cần xem xét thêm

Giả sử hai client cùng đọc `login_count = 7` bằng `HGET`, tự cộng 1 rồi cùng `HSET` giá trị 8. Lúc này **một lượt cập nhật có thể bị mất**.

Đối với phép tăng số trong field, ưu tiên lệnh Redis chuyên dụng:

```bash
redis-cli HSET demo:hash:counter:42 login_count "7"
redis-cli HINCRBY demo:hash:counter:42 login_count 1
redis-cli HINCRBY demo:hash:counter:42 login_count 1
redis-cli HGET demo:hash:counter:42 login_count
```

Nếu không có thao tác khác, kết quả cuối là `9`. `HINCRBY` thực hiện tăng field số nguyên theo một lệnh nguyên tử; ví dụ trên chỉ mở rộng cách sử dụng Hash, còn trọng tâm bài vẫn là bốn lệnh đọc/ghi cơ bản.

Với nghiệp vụ cần kiểm tra điều kiện rồi cập nhật nhiều key hoặc nhiều field dựa trên trạng thái, có thể cần `WATCH`/`MULTI`/`EXEC`, Lua script hoặc Redis Functions tùy tình huống.

## 11. TTL, vòng đời Hash và field

### 11.1. TTL áp dụng cho key Hash

Một Hash cũng là **một key Redis**, nên có thể đặt TTL cho cả key:

```bash
redis-cli HSET demo:hash:session:7 user_id "42" device "mobile"
redis-cli EXPIRE demo:hash:session:7 600
redis-cli TTL demo:hash:session:7
```

Nếu key hết hạn, toàn bộ Hash không còn được đọc như một key hợp lệ. Gọi `HGET` trả `nil`, `HMGET` trả nil theo từng field và `HGETALL` trả kết quả rỗng.

Trên key Hash đã có TTL, các lệnh cập nhật field như `HSET` thông thường **giữ nguyên hạn sử dụng của key**; chúng không tự gia hạn TTL mỗi khi sửa field:

```bash
redis-cli HSET demo:hash:session:7 device "desktop"
redis-cli TTL demo:hash:session:7
```

Nếu ứng dụng muốn kéo dài thời gian phiên khi có hoạt động, cần chính sách gia hạn riêng bằng `EXPIRE` hoặc một thao tác nguyên tử phù hợp cho yêu cầu nghiệp vụ.

### 11.2. Field không tự có TTL độc lập trong mô hình Hash cơ bản

Ở mô hình cơ bản, `EXPIRE demo:hash:session:7 600` đặt thời hạn cho **key**, không phải riêng field `device` hoặc `user_id`. Những phiên bản Redis mới có hỗ trợ hết hạn ở cấp field Hash bằng nhóm lệnh chuyên biệt; chỉ sử dụng khi phiên bản và thư viện client triển khai hỗ trợ, đồng thời hiểu tương tác giữa TTL key và TTL field.

Không tự suy ra `HSET`, `HGET`, `HMGET` hoặc `HGETALL` sẽ quản lý thời hạn riêng cho từng field.

### 11.3. Xóa hết field cũng ảnh hưởng key

Khi `HDEL` loại bỏ field cuối cùng, Redis sẽ xóa key Hash rỗng. Vì thế `EXISTS key` có thể trả `0` sau khi xóa hết field, và `HGETALL key` trả rỗng; ứng dụng không nên giả định Redis giữ một key Hash trống mãi mãi.

## 12. Lỗi và trường hợp biên cần xử lý

### 12.1. `WRONGTYPE`: key đã mang kiểu khác

```bash
redis-cli SET demo:hash:wrongtype "plain-string"
redis-cli HSET demo:hash:wrongtype name "Linh"
redis-cli HGET demo:hash:wrongtype name
redis-cli TYPE demo:hash:wrongtype
```

Các lệnh Hash trả lỗi `WRONGTYPE` vì key `demo:hash:wrongtype` hiện là **String**. `TYPE` cho kết quả `string`.

Không nên tự động `DEL`/`UNLINK` key này chỉ để lệnh Hash chạy được trong ứng dụng thật; cần xác định vì sao hai luồng nghiệp vụ dùng chung tên key nhưng kỳ vọng kiểu khác nhau, rồi sửa quy ước đặt tên hoặc quá trình migration.

### 12.2. Giá trị có khoảng trắng và chuỗi đặc biệt

Khi chạy trong shell, đặt chuỗi có khoảng trắng trong dấu nháy thích hợp:

```bash
redis-cli HSET demo:hash:quote display_name "Mai Nguyen" note "Hello Redis"
redis-cli HMGET demo:hash:quote display_name note
```

Redis không có kiểu `null` riêng cho một field Hash theo cách của ngôn ngữ Java. Nếu muốn biểu diễn “chưa cung cấp số điện thoại”, thường chọn **không có field**, hoặc một quy ước giá trị rõ ràng; tránh coi chuỗi `"null"` luôn tương đương field thiếu.

### 12.3. Dữ liệu số vẫn là biểu diễn value

```bash
redis-cli HSET demo:hash:profile:11 points "100" active "true"
redis-cli HMGET demo:hash:profile:11 points active
```

`"100"` và `"true"` chỉ là biểu diễn dữ liệu bằng chuỗi; client phải chuyển đổi và kiểm tra kiểu khi sử dụng. `HGET` không tự trả một đối tượng Java `Integer` hoặc `Boolean`. Muốn tăng trường số nguyên theo cách an toàn, xem `HINCRBY` thay vì `HGET` rồi `HSET`.

### 12.4. Cạnh tranh khi key hết hạn giữa hai lệnh

Ứng dụng gọi `HEXISTS` thấy field còn tồn tại nhưng một lúc sau `HGET` trả `nil`. Điều này có thể xảy ra nếu key hết TTL hoặc client khác xóa field trong khoảng giữa hai lệnh. Mỗi lệnh được xử lý riêng, nên ứng dụng phải thiết kế theo giả định dữ liệu **có thể thay đổi giữa các lời gọi**.

## 13. Java Lettuce: dùng đúng API cho một, nhiều và tất cả field

Ví dụ dưới đây minh họa kết nối Redis standalone từ Java, dùng Lettuce đồng bộ. Dự án cần có dependency `lettuce-core` tương thích với bản Java của ứng dụng. Giả sử Redis chạy ở `127.0.0.1:6379` và không yêu cầu xác thực trong môi trường lab.

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.List;
import java.util.Map;

public class RedisHashFourCommands {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> conn =
                     client.connect()) {
            RedisCommands<String, String> redis = conn.sync();
            String key = "demo:hash:java:user:42";

            // HSET: ghi nhiều field trong một thao tác.
            redis.hset(key, Map.of(
                    "name", "Linh",
                    "email", "linh@example.test",
                    "tier", "gold"
            ));

            // HGET: đọc một field. Kết quả null nếu thiếu.
            String name = redis.hget(key, "name");
            System.out.println("name = " + name);

            // HMGET: kết quả ứng với thứ tự các field đã yêu cầu.
            List<KeyValue<String, String>> selected =
                    redis.hmget(key, "email", "phone", "tier");

            for (KeyValue<String, String> item : selected) {
                String value = item.hasValue()
                        ? item.getValue()
                        : "<missing>";
                System.out.println(item.getKey() + " = " + value);
            }

            // HGETALL: có thể đọc toàn bộ field khi Hash nhỏ.
            Map<String, String> profile = redis.hgetall(key);
            System.out.println("All fields = " + profile);
        } finally {
            client.shutdown();
        }
    }
}
```

Những điều cần ghi nhớ khi chuyển từ `redis-cli` sang Java:

- API `hget` có thể trả `null` cho field thiếu, nên không gọi phương thức trên giá trị nhận được khi chưa kiểm tra.
- `hmget` của Lettuce trả danh sách `KeyValue`, giúp giữ quan hệ giữa field và value; `hasValue()` cho biết value có hiện diện hay không.
- `hgetall` trả `Map`; không giả định thứ tự iteration của map là thứ tự Redis lưu field. Nếu UI cần thứ tự nhất định, ứng dụng sắp xếp theo quy tắc riêng.
- String codec trong ví dụ phù hợp cho văn bản đơn giản. Với dữ liệu nhị phân, JSON hoặc object phức hợp, chọn codec/serialization tương ứng và quản lý version dữ liệu.
- Ở Redis Cluster, một key Hash vẫn nằm trong một hash slot của node đang sở hữu key; một lệnh `HGETALL key` không tự động phân tán các field của **cùng key** ra nhiều shard.

Nếu cần đọc cùng vài field của **nhiều user key**, một lệnh `HMGET` chỉ nhận **một key Hash**. Hãy xem xét pipeline/async/batching ở client để giảm round-trip hoặc thiết kế cấu trúc dữ liệu cho nhu cầu đọc nhiều key; không ghép nhiều key vào danh sách field của `HMGET`.

## 14. Mô hình hóa dữ liệu: chọn Hash hay String?

Giả sử người dùng có `name`, `tier`, `city`, `email` và `last_login`:

| Nhu cầu | Gợi ý | Lý do |
| --- | --- | --- |
| Thường xuyên sửa riêng `tier` hoặc `city` | Một Hash `user:42` | `HSET` cập nhật field, `HGET` đọc field |
| Màn hình danh sách chỉ cần `name` và `tier` | `HMGET user:42 name tier` | Không trả các field còn lại |
| Màn hình chi tiết cần hầu hết field của Hash nhỏ | `HGETALL user:42` | Một lệnh lấy toàn bộ đối tượng |
| Lưu nguyên document JSON và luôn đọc/ghi trọn document | String chứa JSON có thể phù hợp | Đơn giản hơn nếu không cần cập nhật field riêng |
| Tìm người dùng theo `tier=gold` | Cần chỉ mục/phương án truy vấn bổ sung | Hash không tự cung cấp index toàn cục theo value của field |
| Cần cập nhật số nguyên trong field | `HINCRBY` | Tránh tranh chấp đọc–sửa–ghi |
| Muốn mỗi thuộc tính có vòng đời rất khác nhau | Cân nhắc tách key hoặc cơ chế field-expiry được hỗ trợ | TTL cấp key của Hash thông thường áp dụng cho toàn bộ đối tượng |

**Không dùng `HGETALL` chỉ vì Hash được xem là một “đối tượng”**. Hãy chọn lệnh theo số field cần dùng; thêm các field mới qua nhiều lần phát triển tính năng có thể khiến một lệnh `HGETALL` từng rẻ trở thành đắt đỏ.

### 14.1. Đặt tên key và field dễ bảo trì

Ví dụ:

```text
key: user:42
fields: name, email, tier, created_at, last_login
```

Nên quy định:

- Prefix key biểu thị đối tượng và ID, ví dụ `user:42`.
- Field theo cách viết thống nhất, ví dụ `created_at` thay vì có nơi dùng `createdAt`.
- Định dạng timestamp rõ ràng (Unix milliseconds, seconds hoặc ISO 8601), tránh hai service hiểu khác nhau.
- Cách thể hiện field tùy chọn: bỏ field khi chưa có, hay dùng giá trị mặc định rõ ràng.
- Chính sách TTL key và migration khi đổi schema.
- Giới hạn độ lớn Hash, số field và khả năng truy vấn để không tạo một Hash phình ra vô hạn.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `HSET` trả `0` nên tưởng ghi thất bại | Field đã tồn tại, được cập nhật | Hiểu `HSET` trả **số field thêm mới**, kiểm tra bằng `HGET` khi cần |
| `HGET` trả nil | Key không tồn tại hoặc field không có | Phân biệt bằng `EXISTS`, `HEXISTS` và yêu cầu nghiệp vụ |
| `HMGET` trả nil giữa danh sách | Một field được yêu cầu không tồn tại | Giữ đúng vị trí kết quả; không tự bỏ nil rồi ghép theo index |
| `HMGET` trên key không tồn tại trả nhiều nil | Trả một mục nil cho mỗi field đã hỏi | Không coi danh sách nil là một lỗi kết nối |
| `HGETALL` trả các field theo thứ tự “lạ” | Thứ tự field không được bảo đảm | Chuyển sang map hoặc sắp xếp ở ứng dụng |
| `HGETALL` gây response lớn | Hash có quá nhiều field/value | Dùng `HMGET` cho field cần thiết hoặc `HSCAN` theo batch |
| `WRONGTYPE` | Key đang chứa String/List/kiểu khác | Sửa xung đột tên key, kiểm tra `TYPE` |
| Gọi `SET` trên tên key vốn là Hash | `SET` ghi một giá trị String thay key | Thống nhất thiết kế, tránh dùng cùng key cho hai kiểu |
| Sau `HSET` field, TTL không được gia hạn | `HSET` không tự reset TTL của key | Đặt lại `EXPIRE` nếu nghiệp vụ cần |
| Hai client `HGET` rồi `HSET` cùng bộ đếm | Race condition dẫn tới mất cập nhật | Dùng `HINCRBY` hoặc thao tác nguyên tử phù hợp |
| `HSET` không xóa field cũ | `HSET` chỉ cập nhật các field nêu tên | Dùng `HDEL` hoặc quy trình migration rõ ràng |
| Đọc `HGETALL` rồi xử lý lâu, dữ liệu đã thay đổi | Không có snapshot kéo dài sau phản hồi | Thiết kế kiểm tra version/điều kiện cho thao tác tiếp theo |

## 16. Bài tập thực hành và đáp án

**Bài 1.** Key `demo:hash:exercise:1` chưa tồn tại. Gọi:

```text
HSET demo:hash:exercise:1 name An tier basic
HSET demo:hash:exercise:1 tier gold phone 0900000000
```

**Hỏi:** Hai lệnh `HSET` lần lượt trả gì? Hash có bao nhiêu field?

**Đáp án:** Lệnh đầu trả `2` (hai field mới). Lệnh sau trả `1` (chỉ `phone` là mới, còn `tier` được cập nhật). Hash có ba field: `name`, `tier` và `phone`.

**Bài 2.** Thực hiện `HMGET demo:hash:exercise:1 email tier name`. Kết quả theo thứ tự nào?

**Đáp án:** `nil`, `gold`, `An`. Field `email` chưa tồn tại và vẫn chiếm một vị trí trong danh sách.

**Bài 3.** Nếu `HGETALL demo:hash:exercise:1` trả `phone` trước `name`, đây có phải lỗi không?

**Đáp án:** Không. `HGETALL` không hứa thứ tự field. Hãy đọc dưới dạng field–value/map và sắp xếp ở tầng ứng dụng khi cần.

**Bài 4.** Hai request đồng thời đọc `login_count=3` rồi tự cộng và cùng `HSET` giá trị 4. Điều gì có thể xảy ra?

**Đáp án:** Mất một lượt tăng. Dùng `HINCRBY key login_count 1` cho mỗi request để tăng nguyên tử.

**Bài 5.** Hash `user:42` có 500 field, API danh sách chỉ cần `name` và `tier`. Nên gọi gì?

**Đáp án:** `HMGET user:42 name tier`. Nó chỉ trả hai value và giảm dữ liệu trả về so với `HGETALL`.

**Bài 6.** Key `session:42` là Hash có TTL còn 30 giây. Gọi `HSET session:42 device desktop` thì sau đó key mặc nhiên có TTL mới 30 giây kể từ thời điểm cập nhật không?

**Đáp án:** Không. `HSET` thông thường giữ deadline key đang có; muốn gia hạn phải thực hiện chính sách cập nhật TTL riêng.

**Bài 7.** `HGET user:missing name` trả nil, còn `HGETALL user:missing` trả gì?

**Đáp án:** `HGETALL` trả kết quả rỗng. Với `HMGET user:missing name tier`, kết quả sẽ có **hai nil** tương ứng hai field đã hỏi.

**Bài 8.** Một service thêm field `city` bằng `HSET`, rồi service khác gọi `HGETALL`. Làm sao tránh service thứ hai suy ra ý nghĩa sai cho field mới?

**Đáp án:** Thống nhất schema/version và cách xử lý field tùy chọn ở ứng dụng. Redis Hash không tự xác thực schema; client nên bỏ qua hoặc xử lý field lạ theo quy tắc rõ ràng.

## 17. Ghi nhớ

- **Hash là một key chứa nhiều field–value.** Các field không phải key Redis độc lập.
- **`HSET` tạo hoặc cập nhật field**; số trả về là **số field mới**, nên `0` vẫn có thể là cập nhật thành công.
- **`HGET` đọc một field** và trả nil khi key hoặc field thiếu.
- **`HMGET` đọc một nhóm field theo đúng thứ tự được yêu cầu**; mỗi field thiếu có một vị trí nil riêng.
- **`HGETALL` đọc toàn bộ Hash**; thuận tiện cho Hash nhỏ khi thực sự cần tất cả field, nhưng chi phí tăng theo kích thước Hash và không có thứ tự field ổn định.
- Mỗi lệnh là một thao tác nguyên tử ở cấp lệnh; nhiều lệnh độc lập không tự nguyên tử. Với phép tăng field số, dùng `HINCRBY` thay cho `HGET` rồi `HSET`.
- **TTL thường gắn với key Hash**; `HSET` không tự làm mới deadline. Hãy xem thêm quy tắc field expiry theo phiên bản khi ứng dụng thực sự cần hạn riêng cho field.
- Khi thiết kế API hoặc Java client, **ưu tiên đọc đúng field cần dùng** và phân biệt field thiếu, chuỗi rỗng, giá trị mặc định và lỗi sai kiểu.

Nắm vững bốn lệnh này giúp xây dựng mô hình đối tượng hiệu quả trên Redis, giảm số lần truy vấn, kiểm soát kích thước phản hồi và chuẩn bị cho các bài tiếp theo về cập nhật Hash, TTL, cache, giao dịch, Java client và tối ưu hiệu năng.

