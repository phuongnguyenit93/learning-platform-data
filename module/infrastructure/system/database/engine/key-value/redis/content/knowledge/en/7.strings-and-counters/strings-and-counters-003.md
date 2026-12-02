# MSET, MGET và truy cập nhiều khóa trong Redis

> **Chương:** Chuỗi và bộ đếm  
> **Phạm vi:** Redis Open Source; lệnh `MSET`, `MGET` và những lựa chọn liên quan khi ứng dụng cần đọc/ghi nhiều key String. Nội dung liên hệ đến TTL, pipeline, Redis Cluster, Java client, cache và hiệu năng.

Redis lưu dữ liệu dưới dạng các **key** trỏ tới giá trị thuộc nhiều kiểu như String, Hash, Set, Sorted Set và Streams. Trong một request HTTP, ứng dụng Java có thể cần đọc nhiều key String: tên hiển thị, hình đại diện, cờ tính năng, giá trị cache hay các bộ đếm. Gọi `GET` lần lượt cho từng key rất dễ viết, nhưng nhiều lần đi lại qua mạng có thể làm tăng độ trễ. Redis cung cấp `MGET` để **lấy nhiều giá trị String bằng một lệnh** và `MSET` để **ghi nhiều cặp key–value String bằng một lệnh**.

Điểm quan trọng không chỉ là giảm số lần gọi. Cần phân biệt **tính nguyên tử của một lệnh Redis**, **số lượng dữ liệu truyền qua mạng**, **cách xử lý key không tồn tại hoặc sai kiểu**, **TTL khi ghi đè**, và **ràng buộc nhiều key trong Redis Cluster**. Một batch lớn không tự động tốt hơn những batch vừa đủ; một thao tác ghép nhiều key cũng không có nghĩa toàn bộ workflow của ứng dụng trở thành transaction.

Sau bài này, người học có thể:

- Giải thích cú pháp, kết quả và chi phí của `MGET`, `MSET`, `MSETNX`.
- Ánh xạ kết quả `MGET` vào đúng key đầu vào, kể cả khi giá trị thiếu.
- Phân biệt `MGET` với `HMGET`, pipeline và các lần gọi `GET` tuần tự.
- Nêu tác động của `MSET` lên TTL của key cũ và chọn cách đặt TTL an toàn.
- Tổ chức truy cập nhiều key trong Redis Cluster với hash tag đúng phạm vi.
- Thiết kế batch có giới hạn và triển khai ví dụ bằng Java Jedis.

## 1. Nền tảng: String trong Redis và đơn vị thao tác

Redis String là một giá trị có thể chứa văn bản, JSON đã tuần tự hóa, số nguyên ở dạng biểu diễn chuỗi hoặc dữ liệu nhị phân. `GET key` trả giá trị của một key kiểu String; `SET key value` tạo mới hoặc thay thế giá trị của một key.

Ví dụ:

```redis
SET user:17:name "An"
SET user:17:city "Hue"
GET user:17:name
GET user:17:city
```

Đây là **hai key riêng biệt**. Redis có thể quản lý TTL riêng trên từng key. So với một Hash `user:17` chứa các field `name`, `city`, mô hình tách thành hai String key cho phép ghi và hết hạn theo key, nhưng cũng tạo thêm metadata và có thể tăng số key phải theo dõi.

| Mục tiêu | Lệnh thường dùng | Phạm vi |
| --- | --- | --- |
| Đọc một String key | `GET key` | Một key |
| Ghi một String key | `SET key value` | Một key, có tùy chọn TTL và điều kiện |
| Đọc nhiều String key | `MGET key1 key2 ...` | Nhiều key độc lập |
| Ghi nhiều String key | `MSET key1 val1 key2 val2 ...` | Nhiều cặp key–value độc lập |
| Ghi nhiều String key chỉ khi tất cả chưa tồn tại | `MSETNX key1 val1 ...` | Điều kiện áp dụng cho toàn bộ nhóm |
| Đọc nhiều field của *một Hash* | `HMGET hash field1 field2 ...` | Nhiều field bên trong một key Hash |

Tên lệnh `MGET`/`MSET` bắt đầu bằng chữ **M (multiple)**: số lượng key được truyền vào tăng nhưng kiểu giá trị trực tiếp mà hai lệnh xử lý vẫn là String. `MGET` không duyệt các member của Set và cũng không đọc từng field của Hash.

## 2. MGET: một lệnh trả các giá trị theo đúng thứ tự key

Cú pháp:

```redis
MGET key [key ...]
```

Ví dụ trên Redis standalone hoặc các key hợp lệ trong cùng hash slot:

```redis
MSET lab:multi:name "An" lab:multi:city "Hue" lab:multi:plan "pro"
MGET lab:multi:city lab:multi:name lab:multi:missing lab:multi:plan
```

Kết quả minh họa:

```text
1) "Hue"
2) "An"
3) (nil)
4) "pro"
```

Redis giữ **vị trí phản hồi tương ứng với vị trí key đầu vào**. Giá trị thứ nhất thuộc `lab:multi:city`, giá trị thứ hai thuộc `lab:multi:name`, v.v. Không được sắp xếp kết quả rồi ghép với danh sách key ban đầu theo thứ tự khác.

### 2.1. Không tồn tại và sai kiểu đều có thể trả nil

Theo tài liệu Redis, `MGET` trả `nil` cho:

1. Key không tồn tại.
2. Key tồn tại nhưng **không chứa giá trị String**, ví dụ là Hash hoặc Set.

Ví dụ:

```redis
HSET lab:multi:profile name "An"
MGET lab:multi:profile lab:multi:missing
TYPE lab:multi:profile
```

`MGET` trả hai giá trị `nil`, còn `TYPE lab:multi:profile` cho biết key thứ nhất là `hash`.

Đối chiếu:

```redis
GET lab:multi:profile
```

`GET` trực tiếp trên key Hash thường trả lỗi `WRONGTYPE`. Vì vậy, nếu ứng dụng cần phân biệt **cache miss** và **sai mô hình dữ liệu**, không nên coi mọi phần tử `nil` của `MGET` đều là key hoàn toàn không tồn tại. Quy ước namespace và kiểu dữ liệu phải nhất quán; trong trường hợp cần chẩn đoán, có thể dùng `TYPE` hoặc các số liệu kiểm tra có chủ đích.

### 2.2. Các trường hợp biên

- Chỉ truyền một key vẫn hợp lệ: `MGET k1` có phản hồi dạng danh sách một phần tử.
- Truyền cùng một key nhiều lần làm kết quả chứa giá trị của key đó ở nhiều vị trí; việc này lãng phí dữ liệu nếu không có lý do.
- Lệnh có nhiều key trả về danh sách có **đúng số vị trí tương ứng số key** trong phạm vi hoạt động hợp lệ; mỗi giá trị có thể là `nil`.
- Redis không bảo đảm kết quả luôn nhỏ: một key có thể chứa String kích thước lớn, khiến toàn bộ phản hồi `MGET` rất nặng.
- Kết quả trong code Java có thể được thư viện chuyển `nil` thành `null`; luôn kiểm tra tài liệu kiểu trả về của phiên bản client.

## 3. MSET: ghi nhiều cặp key–value String bằng một lệnh

Cú pháp:

```redis
MSET key value [key value ...]
```

Ví dụ:

```redis
MSET lab:multi:feature:17 "on" lab:multi:counter:17 "100" lab:multi:theme:17 "dark"
GET lab:multi:feature:17
MGET lab:multi:counter:17 lab:multi:theme:17
```

`MSET` trả `OK` khi thực thi thành công. Nó tạo key chưa tồn tại hoặc **ghi đè toàn bộ giá trị của key đã có**, tương tự `SET`. Nếu key cũ là kiểu khác, việc thay thế sẽ làm key trở thành String.

| Khía cạnh | `SET` | `MSET` |
| --- | --- | --- |
| Số key được ghi trong một lệnh | Một | Một hoặc nhiều |
| Kiểu giá trị trực tiếp | String | String |
| Ghi đè key tồn tại | Có theo cách gọi mặc định | Có |
| Gắn TTL ngay trong cùng lệnh | Có `EX`, `PX`, `EXAT`, `PXAT` | Không có tham số TTL riêng cho từng cặp |
| Giữ TTL cũ khi ghi đè | Có tùy chọn `KEEPTTL` | Không có `KEEPTTL` cho nhóm |
| Điều kiện chỉ ghi khi key chưa tồn tại | `SET ... NX` | Dùng lệnh khác là `MSETNX` |
| Kết quả thông dụng | `OK` hoặc theo tùy chọn | `OK` |

Với các key String nhỏ, `MSET` giảm số round-trip so với nhiều lệnh `SET` liên tiếp. Tuy nhiên, nó không tự sinh TTL, không xác thực schema của giá trị JSON và không ngăn một client khác cập nhật dữ liệu sau khi lệnh hoàn tất.

### 3.1. Atomicity: một lệnh hoàn tất như một đơn vị tại một Redis node

Tài liệu Redis mô tả `MSET` là **atomic**: trong quá trình lệnh thực thi trên cùng Redis node, client khác không quan sát được trạng thái mà chỉ một số key trong nhóm đã được thay thế còn những key khác chưa được thay thế. `MGET` cũng đọc các key trong **một lần thực thi lệnh**, thay vì cho client khác chen lệnh vào giữa từng thao tác đọc nội bộ trên node đó.

Ví dụ:

```text
Trước MSET:  config:version = "v1", config:enabled = "off"
MSET:        config:version "v2" config:enabled "on"
Sau MSET:    config:version = "v2", config:enabled = "on"
```

Một `MGET config:version config:enabled` chạy **trước hoặc sau** `MSET` đó không nhìn thấy tình trạng chỉ có một key đã đổi từ `v1` sang `v2` do lệnh `MSET` đang thực thi. Nhưng atomicity của **một lệnh** không kéo dài qua hai lần gọi riêng biệt: `MGET` có thể đọc trạng thái trước một lần `MSET` sau đó một `GET` khác đọc trạng thái mới.

**Không đánh đồng:**

- *Atomic command*: một lời gọi `MSET` hoặc `MGET` trên cùng Redis node được thực thi như một lệnh độc lập.
- *Atomic workflow*: chuỗi thao tác `MSET → EXPIRE → GET` hoặc `MGET → tính toán → MSET` không tự trở thành transaction.
- *Durability*: phản hồi `OK` không tự bảo đảm dữ liệu đã được đồng bộ bền vững trên đĩa hoặc replica. Cần xem chính sách AOF/RDB, replication và ngữ nghĩa failover riêng.

## 4. MSETNX: chỉ ghi khi tất cả key đều chưa tồn tại

Đôi khi ứng dụng muốn tạo một nhóm key lần đầu và từ chối ghi nếu bất kỳ key nào đã tồn tại. Redis cung cấp:

```redis
MSETNX key value [key value ...]
```

Ví dụ:

```redis
MSETNX lab:multi:once:a "A" lab:multi:once:b "B"
MSETNX lab:multi:once:b "changed" lab:multi:once:c "C"
MGET lab:multi:once:a lab:multi:once:b lab:multi:once:c
```

Trong môi trường thử nghiệm các key ban đầu chưa tồn tại:

- Lần `MSETNX` thứ nhất trả `1` và tạo cả `a`, `b`.
- Lần thứ hai trả `0` vì `b` đã tồn tại; **không** ghi `changed` cho `b` và **không** tạo `c`.
- `MGET` cuối trả `A`, `B`, `nil`.

`MSETNX` có tính nguyên tử cho điều kiện **toàn bộ key chưa tồn tại**. Nó không phải thao tác cập nhật có điều kiện theo phiên bản và cũng không tự làm việc như transaction nhiều lệnh có TTL.

So sánh `SET k v NX` và `MSETNX k1 v1 k2 v2`: lệnh đầu có một điều kiện cho một key; lệnh sau dùng một điều kiện chung cho cả nhóm. Nếu yêu cầu nghiệp vụ là “chỉ sửa khi version đang là 7”, phải thiết kế thêm cơ chế kiểm tra/ghi nguyên tử phù hợp như Lua script, Redis Function hoặc một lệnh điều kiện chuyên dụng nếu phiên bản hỗ trợ.

## 5. Chi phí lệnh, round-trip và kích thước phản hồi

Theo tài liệu lệnh Redis:

| Lệnh | Độ phức tạp | Biến quan trọng |
| --- | --- | --- |
| `GET key` | `O(1)` theo tra cứu key | Kích thước giá trị trả về |
| `SET key value` | `O(1)` theo mô tả lệnh | Byte đầu vào, cấp phát/ghi đè |
| `MGET k1 ... kN` | `O(N)` | **N là số key** và tổng byte phản hồi |
| `MSET k1 v1 ... kN vN` | `O(N)` | **N là số cặp** và tổng byte cần ghi |
| `MSETNX k1 v1 ... kN vN` | `O(N)` | Số key phải kiểm tra và/hoặc ghi |

Big-O không trực tiếp chuyển thành số millisecond. Chẳng hạn `MGET` 100 String, mỗi String 50 byte, có kích thước phản hồi rất khác với `MGET` 100 String, mỗi String 2 MB. Chi phí mạng, bộ nhớ phía client và thời gian giải mã tăng theo byte ngay cả khi số key giống nhau.

### 5.1. So sánh thời gian chờ mạng

Giả định minh họa có 40 key nhỏ, mỗi lần gọi tuần tự qua mạng cần khoảng 3 ms cho một round-trip:

```text
40 GET tuần tự:    khoảng 40 lượt chờ × 3 ms = 120 ms chỉ xét RTT
1 MGET 40 key:     khoảng  1 lượt chờ × 3 ms =   3 ms chỉ xét RTT
```

Phép tính cố ý **bỏ qua** thời gian xử lý, kích thước dữ liệu, queue và thời gian truyền, nên không phải benchmark hay cam kết hiệu năng. Tổng thời gian thực tế phụ thuộc số key, payload, RTT, contention, socket, GC, cấu hình Redis và cách client đọc phản hồi.

`MGET` giảm số lần chờ round-trip và overhead điều phối so với các lần `GET` tuần tự; nó vẫn phải tìm và xuất từng giá trị. Khi số key trong lệnh quá nhiều, chi phí của chính lệnh lớn có thể ảnh hưởng độ trễ request khác trên Redis node.

### 5.2. Một batch lớn không phải lúc nào cũng tốt

Hãy định nghĩa giới hạn theo:

1. **Số key mỗi batch**, ví dụ bắt đầu thử 50–200 key rồi đo theo workload.
2. **Ước lượng tổng byte trả về**, đặc biệt khi có JSON hoặc ảnh được lưu dưới dạng String lớn.
3. **Mục tiêu latency** của API và số request đồng thời.
4. **Giới hạn bộ nhớ** và khả năng xử lý phản hồi của Java client.
5. **Số slot/node** trong Redis Cluster và khả năng gom key hợp lệ.

Các con số trên chỉ là điểm xuất phát để thử nghiệm; batch phù hợp cần được xác định bằng đo p95/p99, CPU, network và heap. Không đưa hàng trăm nghìn key vào một `MGET` trong đường HTTP chỉ để giảm số lệnh.

## 6. MGET/MSET, pipeline và truy cập Hash khác nhau thế nào?

| Giải pháp | Khi nào phù hợp | Đặc tính đáng chú ý |
| --- | --- | --- |
| Nhiều `GET` / `SET` tuần tự | Chỉ vài key, hoặc thao tác sau phụ thuộc kết quả trước | Dễ hiểu, có nhiều lượt chờ mạng |
| `MGET` | Cần giá trị String của nhiều key | Một lệnh, kết quả theo thứ tự, key sai kiểu trả `nil` |
| `MSET` | Cần ghi một nhóm key String đồng thời trên cùng node | Một lệnh atomic, ghi đè giá trị và TTL cũ |
| `MSETNX` | Chỉ tạo cả nhóm nếu chưa key nào tồn tại | Toàn bộ thành công hoặc toàn bộ không ghi |
| `HMGET` | Cần vài field trong *một Hash* | Chỉ một key Hash, không thay thế `MGET` nhiều key |
| Pipeline nhiều `GET`/`SET` | Các lệnh độc lập, có thể nhiều kiểu, cần giảm round-trip | Vẫn là nhiều lệnh; **pipeline không tự tạo atomicity** |
| `MULTI`/`EXEC` hoặc script | Một nhóm thao tác cần quy tắc nguyên tử phức tạp hơn | Cần cùng connection và tuân thủ ràng buộc slot/kiểu lệnh |

Ví dụ một user profile:

**Mô hình nhiều String key:**

```redis
MSET user:17:name "An" user:17:city "Hue" user:17:tier "gold"
MGET user:17:name user:17:tier
```

**Mô hình một Hash:**

```redis
HSET user:17 name "An" city "Hue" tier "gold"
HMGET user:17 name tier
```

Hai mô hình có thể trả cùng dữ liệu cho endpoint, nhưng khác về đơn vị TTL, số key, bộ nhớ metadata, khả năng định tuyến Redis Cluster và quyền mở rộng field. Không nhất thiết dùng nhiều String key chỉ vì có `MGET`. Nếu mọi field cùng vòng đời và luôn thuộc một bản ghi logic, Hash có thể dễ quản lý hơn; nếu các mẩu cache độc lập với TTL riêng, nhiều key có thể hợp lý.

### 6.1. Pipeline có tương đương MGET không?

Giả sử client gửi `GET k1`, `GET k2`, `GET k3` mà không chờ giữa các lệnh. Pipeline giúp giảm round-trip, nhưng Redis vẫn xử lý **ba lệnh GET riêng biệt**. Lệnh của client khác có thể xen vào giữa các lệnh pipeline, nên ba kết quả không có cùng bảo đảm đọc atomic của **một lệnh MGET** trên một node.

Ngược lại, nếu `MGET` không đáp ứng do các key ở slot khác nhau, một cluster-aware client có thể cung cấp phương thức *scatter–gather* (gửi các lệnh riêng đến nhiều node rồi tập hợp kết quả). Đó là **nhiều thao tác**, không phải một `MGET` atomic trên toàn cluster; tính nhất quán phụ thuộc cách driver thực hiện.

## 7. TTL: tác dụng phụ dễ bị bỏ qua của MSET

TTL là thời hạn tồn tại của một key; `TTL` trả số giây còn lại, `-1` nếu key tồn tại nhưng không có hạn và `-2` nếu key không tồn tại. Các lệnh `SET` thành công khi ghi đè thường xóa TTL trước đó, trừ khi dùng tùy chọn như `KEEPTTL`. **`MSET` thay thế giá trị theo ngữ nghĩa `SET` nên cũng có thể làm mất TTL của key bị ghi đè.**

Thử trên Redis test:

```redis
SET lab:multi:ttl "old" EX 120
TTL lab:multi:ttl
MSET lab:multi:ttl "new" lab:multi:other "x"
TTL lab:multi:ttl
```

Lệnh `TTL` cuối dự kiến trả `-1` vì `MSET` đã ghi đè key và loại bỏ thời hạn cũ. Nếu key vốn được dùng làm cache tự hết hạn, điều này có thể làm dữ liệu sống lâu ngoài dự kiến.

**`MGET` chỉ đọc nên không gia hạn TTL.** Đọc thường xuyên bằng `MGET` không tạo sliding expiration. Nếu muốn gia hạn thời hạn khi truy cập, ứng dụng phải thiết kế thao tác riêng, ví dụ `EXPIRE` sau khi đọc hoặc giải pháp nguyên tử phù hợp khi có điều kiện nghiệp vụ.

### 7.1. Muốn ghi nhiều key và áp TTL cho tất cả?

Redis không có tham số `EX seconds` cho từng cặp trong `MSET`. Một số lựa chọn:

- Với một key, dùng `SET key value EX 300` hoặc `SET key value KEEPTTL` nếu muốn giữ TTL hiện tại.
- Với nhiều key và yêu cầu cùng thời hạn, có thể dùng `MULTI`, `MSET`, các lệnh `EXPIRE`, rồi `EXEC` trên cùng Redis node/slot.
- Với API yêu cầu điều kiện phức tạp, xem xét Lua script hoặc Redis Function và xác minh ràng buộc slot.
- Nếu không cần atomicity giữa giá trị và thời hạn, có thể batch/pipeline `SET ... EX` cho từng key và chấp nhận mô hình lỗi của nhiều lệnh độc lập.

Ví dụ transaction đơn giản trên Redis standalone:

```redis
MULTI
MSET lab:multi:exp:a "A" lab:multi:exp:b "B"
EXPIRE lab:multi:exp:a 300
EXPIRE lab:multi:exp:b 300
EXEC
```

Tại `EXEC`, Redis thực thi nhóm lệnh liên tiếp mà không cho lệnh của client khác xen vào. Tuy vậy Redis transaction **không có rollback tổng quát cho lỗi runtime**; phải hiểu điều kiện đầu vào và xử lý lỗi. Trong Redis Cluster, mọi key mà nhóm lệnh truy cập phải tương thích với quy tắc hash slot.

Nếu dùng `SET ... KEEPTTL`, ứng dụng cần kiểm tra phiên bản Redis; tùy chọn này chỉ áp dụng cho từng `SET`, không biến `MSET` thành phương thức giữ TTL hàng loạt.

## 8. Thiết kế tên key và truy cập theo nhóm

Tên key nên thể hiện rõ namespace, loại dữ liệu và định danh nghiệp vụ. Ví dụ:

```text
cache:product:17:price
cache:product:17:currency
cache:product:17:stock
cache:product:18:price
```

Để lấy thông tin hiển thị của hai sản phẩm, ứng dụng có thể dùng `MGET` cho các key cần thiết. Tuy nhiên, mỗi trường độc lập tạo thêm key. Nếu cả price/currency/stock cần cập nhật đồng bộ, nên xem liệu một Hash hoặc một String JSON đại diện cho toàn bộ bản ghi có phù hợp hơn hay không.

Đặt quy ước rõ về:

- **Kiểu dữ liệu:** namespace nào chứa String để tránh `MGET` trả `nil` vì nhầm Hash.
- **TTL:** mỗi key có TTL độc lập hay phải hết hạn cùng nhau; cách refresh có làm mất TTL?
- **Phiên bản schema:** khi đổi cấu trúc cache, cân nhắc dùng `cache:v2:...` để tránh đọc nhầm giá trị cũ.
- **Chủ sở hữu key:** dịch vụ nào được ghi/đọc, có được phép ghi đè hay không.
- **Kích thước dữ liệu:** giá trị String nhỏ giúp `MGET` có phản hồi gọn hơn; dữ liệu lớn nên phân trang/tách phù hợp.

Một key có nhiều người đọc không nhất thiết chậm chỉ vì bị “hot”. Nhưng nếu rất nhiều request đồng thời luôn `MGET` cùng nhóm key hoặc cùng một String lớn, network, cache miss hoặc tải trên Redis node có thể trở thành nút thắt. Hãy đo truy cập thực tế trước khi tái phân mảnh mô hình.

## 9. Redis Cluster: nhiều key phải chú ý hash slot

Redis Cluster chia key vào **16.384 hash slot**. Trong chế độ Redis Open Source Cluster thông thường, một lệnh nhiều key như `MSET`/`MGET` yêu cầu các key thuộc **cùng slot**. Nếu truyền key ở slot khác nhau, server có thể trả:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Hai key có tiền tố giống nhau **không tự động cùng slot**:

```text
user:17:name
user:17:city
```

Muốn buộc các key liên quan vào cùng slot, dùng **hash tag** là phần nằm trong dấu ngoặc nhọn:

```text
user:{17}:name
user:{17}:city
user:{17}:tier
```

Redis tính hash slot dựa trên chuỗi `17` bên trong dấu ngoặc, nên các key này có cùng slot trong Redis Cluster thông thường. Có thể kiểm chứng trên môi trường Cluster:

```redis
CLUSTER KEYSLOT user:{17}:name
CLUSTER KEYSLOT user:{17}:city
```

Hai lệnh trên sẽ trả cùng giá trị slot. Khi đó `MGET user:{17}:name user:{17}:city` và `MSET` trên cùng nhóm key có thể hoạt động theo ràng buộc slot.

### 9.1. Hash tag quá rộng có thể tạo hot slot

Không nên đặt **mọi** dữ liệu của ứng dụng vào `{all}` hoặc một hash tag chung chỉ để tất cả `MGET` đều hợp lệ. Việc đó dồn nhiều key vào một slot, làm giảm phân phối tải/bộ nhớ giữa các node. Hãy chọn tag theo **đơn vị nghiệp vụ cần thao tác nguyên tử cùng nhau**, chẳng hạn một user, một đơn hàng hoặc một aggregate có kích thước được kiểm soát.

Ví dụ:

```text
order:{1001}:header
order:{1001}:status
order:{1002}:header
order:{1002}:status
```

Nhóm theo order hỗ trợ đọc/ghi các key của đơn hàng trong cùng slot mà không buộc toàn bộ đơn hàng của hệ thống về một node. Nhưng nếu một order sinh số key khổng lồ hoặc nhận mọi traffic, chính order đó vẫn tạo hotspot.

### 9.2. Driver Cluster có thể có trợ giúp riêng

Một số client cluster-aware hỗ trợ chia lệnh theo node/slot và gom kết quả. Cần phân biệt rõ:

- **Native `MGET`/`MSET` trên một slot:** một lệnh với các bảo đảm ở phạm vi Redis node đó.
- **Thư viện chia nhiều lệnh vào nhiều node:** có thể thuận tiện hơn về API, nhưng không cung cấp cùng atomicity trên mọi node.
- **Pipeline nhiều node:** giảm overhead chờ mạng nhưng không biến nhiều lệnh thành một transaction toàn cluster.

Hành vi cụ thể của `JedisCluster`, Lettuce hoặc Redis Cloud phụ thuộc phiên bản/client và chế độ triển khai. Khi cần giao dịch nhiều key, hãy xem tài liệu Redis Cluster và tài liệu driver đang sử dụng.

## 10. Java Jedis: đọc/ghi nhiều String key

Ví dụ tối giản với Jedis trên **Redis test standalone** tại `127.0.0.1:6379`. Đặt dependency Jedis phù hợp với phiên bản dự án; ví dụ tập trung vào cách truyền key và xử lý kết quả.

```java
import redis.clients.jedis.Jedis;
import java.util.List;

public class MultiKeyDemo {
    public static void main(String[] args) {
        String nameKey = "lab:multi:{17}:name";
        String cityKey = "lab:multi:{17}:city";
        String missingKey = "lab:multi:{17}:unknown";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // Một lệnh ghi hai key String.
            String status = jedis.mset(
                    nameKey, "An",
                    cityKey, "Hue");
            System.out.println("MSET = " + status);

            // Một lệnh đọc ba key, kết quả theo đúng thứ tự key.
            List<String> values = jedis.mget(nameKey, missingKey, cityKey);
            String[] keys = {nameKey, missingKey, cityKey};

            for (int i = 0; i < keys.length; i++) {
                String value = values.get(i);
                System.out.printf("%s = %s%n",
                        keys[i],
                        value == null ? "<missing or non-string>" : value);
            }

            // Chỉ dọn đúng key do ví dụ tạo ra.
            jedis.unlink(nameKey, cityKey);
        }
    }
}
```

Kết quả minh họa:

```text
MSET = OK
lab:multi:{17}:name = An
lab:multi:{17}:unknown = <missing or non-string>
lab:multi:{17}:city = Hue
```

Ví dụ dùng hash tag nhất quán để các key vẫn có thể cùng slot khi mang sang Cluster; **bản thân `new Jedis(...)` ở trên là client kết nối Redis standalone**, không xử lý tự động topology Cluster. Trong ứng dụng thật, cần cấu hình ACL/TLS, connect timeout, command timeout, pool hoặc client được quản lý theo vòng đời ứng dụng. Không tạo mới một kết nối TCP cho mỗi request HTTP.

### 10.1. Bao kết quả theo key và giới hạn batch

Một API thường cần cấu trúc map thay vì danh sách giá trị. Hàm dưới đây lấy tối đa 100 key/lần, giữ thứ tự, và không vô tình bỏ key có giá trị `null`.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;

public class BatchReader {
    public static Map<String, String> getMany(
            Jedis jedis, List<String> keys) {

        if (keys.isEmpty()) {
            return Map.of();
        }
        if (keys.size() > 100) {
            throw new IllegalArgumentException("Too many keys in one batch");
        }

        List<String> values = jedis.mget(keys.toArray(new String[0]));
        Map<String, String> result = new LinkedHashMap<>();

        for (int i = 0; i < keys.size(); i++) {
            result.put(keys.get(i), values.get(i));
        }
        return result;
    }
}
```

Lưu ý: `Map.of` không cho phép giá trị `null` nhưng ở đây chỉ dùng cho map rỗng; `LinkedHashMap` cho phép giá trị `null`. Đầu vào có key trùng lặp sẽ bị ghi đè tại cùng một entry trong map; nếu cần giữ **mỗi vị trí request**, hãy trả danh sách có key và value hoặc từ chối duplicate key. Với lượng key lớn, chia thành nhiều batch và có giới hạn tổng request. Trên Cluster, hàm này giả định tất cả key trong batch cùng slot và API client hỗ trợ thao tác tương ứng.

## 11. Bài toán thực tế: lấy nhiều cache entry cho trang sản phẩm

Một trang danh sách hiển thị 24 sản phẩm, mỗi sản phẩm có JSON tóm tắt lưu dưới một key:

```text
cache:product:101:summary
cache:product:102:summary
...
cache:product:124:summary
```

Giả sử tất cả ở Redis standalone, ứng dụng có thể:

1. Tạo danh sách 24 key theo đúng thứ tự sản phẩm cần hiển thị.
2. `MGET` 24 key trong một lần.
3. Ghép giá trị theo index; với giá trị `nil`, đánh dấu cache miss.
4. Chỉ truy vấn database nguồn cho các sản phẩm chưa có cache.
5. Ghi cache theo TTL phù hợp và trả kết quả theo thứ tự ban đầu.

Ví dụ luồng xử lý:

```mermaid
flowchart TD
    A[Danh sách 24 product ID] --> B[Tạo danh sách key có thứ tự]
    B --> C[MGET 24 key]
    C --> D[Ghép theo vị trí]
    D --> E{Giá trị có sẵn?}
    E -->|Có| F[Đọc JSON cache]
    E -->|Không| G[Đọc dữ liệu từ DB nguồn]
    G --> H[Cache lại với TTL]
    F --> I[Ghép response]
    H --> I
```

**Bài toán Cluster:** các key của 24 sản phẩm thường không cùng slot. Không thể dựa vào một lệnh native `MGET` cross-slot của Redis Cluster chuẩn. Phương án gồm chia batch theo slot/node qua client cluster-aware hoặc thay đổi mô hình để đọc từng nhóm hợp lệ. Đừng đặt tất cả product ID vào cùng hash tag chỉ để dùng một `MGET` nếu điều đó làm mất khả năng phân tán tải.

**Bài toán TTL:** nếu cache có hạn 5 phút, cần chọn `SET ... EX 300` cho từng key, hoặc quy trình ghi nhiều key + TTL được thiết kế rõ. Dùng `MSET` để refresh 24 key mà quên TTL có thể làm chúng tồn tại vô hạn cho tới khi bị xóa hoặc evict.

**Bài toán stampede:** khi nhiều request cùng thấy `nil` trên một nhóm key, chúng có thể đồng loạt truy vấn database. Có thể dùng TTL jitter, giới hạn số request rebuild cùng lúc hoặc cơ chế phối hợp cache miss. `MGET` giảm round-trip nhưng không tự giải quyết cache stampede.

## 12. Bảo đảm tính đúng đắn khi có cập nhật đồng thời

### 12.1. Một MGET atomic không bảo đảm dữ liệu của hệ thống luôn mới nhất

Trong Redis standalone, `MGET` đọc các key trong một lệnh, tránh việc một client khác thay đổi key giữa các phần đọc nội bộ. Nhưng dữ liệu được trả có thể không còn là dữ liệu mới nhất ngay khi Java nhận phản hồi: một writer khác có thể gửi `MSET` hoặc `SET` sau khi lệnh đọc hoàn thành. Đây là tính chất bình thường của hệ thống đồng thời.

Nếu dữ liệu cần một **phiên bản nhất quán** qua nhiều bước nghiệp vụ, cân nhắc lưu dữ liệu chung thành một aggregate, đưa trường version vào giá trị hoặc dùng transaction/script với kiểm tra điều kiện. Không đọc bằng `MGET`, thay đổi dựa trên giá trị cũ rồi `MSET` mà mặc định không có lost update.

### 12.2. Timeout sau MSET không nói chắc lệnh chưa chạy

Giả sử Java gửi:

```redis
MSET payment:123:state "approved" payment:123:version "2"
```

Sau đó kết nối đứt trước khi client nhận `OK`. Redis có thể đã thực thi toàn bộ lệnh, hoặc lệnh chưa tới server. Từ một lỗi timeout đơn thuần, client không xác định chắc trạng thái.

Retry `MSET` với **cùng giá trị bất biến** có thể có kết quả cuối giống nhau nếu không có writer khác xen vào. Nhưng retry một bản ghi cũ sau khi giao dịch khác đã cập nhật có thể **ghi đè dữ liệu mới**. Với dữ liệu quan trọng, dùng idempotency key, số phiên bản, trạng thái workflow và cơ chế cập nhật có điều kiện phù hợp.

### 12.3. Không coi Redis MSET là transaction phân tán

Một lệnh `MSET` chỉ có hiệu lực trong phạm vi một Redis node/slot và dữ liệu Redis nó xử lý. Nó **không** tự làm transaction cùng PostgreSQL, Kafka, HTTP service hay filesystem. Nếu ghi database rồi `MSET` cache, thất bại giữa hai bước vẫn có thể tạo bất đồng. Giải pháp thường là cache invalidation, versioned key, event/outbox hoặc quy trình eventual consistency theo nghiệp vụ.

## 13. Quan sát hiệu năng và tài nguyên

| Câu hỏi | Chỉ số/công cụ hữu ích | Diễn giải |
| --- | --- | --- |
| Mỗi lệnh MGET/MSET chạy bao nhiêu lần? | `INFO commandstats` | Số lệnh và thống kê thời gian xử lý trên Redis; so delta giữa hai lần đo |
| Có lệnh MGET lớn bất thường? | `SLOWLOG GET` | Chỉ đo thời gian thực thi lệnh server, không gồm network I/O |
| Client bị chậm đọc phản hồi? | `CLIENT LIST` | Xem output buffer và tình trạng connection theo phiên bản |
| Có spike độ trễ Redis? | `LATENCY DOCTOR` | Phụ thuộc bật latency monitor và loại sự kiện |
| Tổng bytes / giây và kết nối? | `INFO stats`, `INFO clients` | Kiểm tra với metric JVM và mạng |
| Tải lớn trên một key? | Phân tích pattern key và số liệu ứng dụng | Redis có thể không cho số lượt đọc riêng từng key; tránh quét production vô tội vạ |
| Java chậm dù Redis xử lý nhanh? | Timer p95/p99, queue, pool wait, GC, RTT | Có thể nghẽn client/network chứ không do Big-O |

Lưu ý khi dùng `SLOWLOG`: một lần `MGET` có thể trả dữ liệu lớn khiến Java chậm đọc/giải mã mà không xuất hiện trong slowlog của Redis, vì slowlog không đo thời gian trao đổi mạng. Cũng cần đo tổng bytes trong response và memory peak của ứng dụng.

Mỗi lần thử benchmark nên ghi **N key**, kích thước từng value, tổng payload, RTT, kết nối đồng thời, tần suất cập nhật, cài đặt Redis, Java client version và p50/p95/p99. Không so `MGET` 10 key nhỏ với `GET` một String 50 MB rồi kết luận lệnh nào “tốt hơn”.

## 14. Thực hành: MSET, MGET, MSETNX và TTL trên Redis test

Thực hiện trên instance Redis **dành riêng cho học tập** hoặc database được phép ghi thử; tất cả key dưới đây có prefix `lab:multi:`.

### 14.1. Viết và đọc nhiều key

```redis
MSET lab:multi:lesson:name "An" lab:multi:lesson:city "Hue" lab:multi:lesson:count "5"
MGET lab:multi:lesson:city lab:multi:lesson:name lab:multi:lesson:missing
```

Hãy ghi lại danh sách kết quả và giải thích tại sao `nil` nằm ở vị trí thứ ba dù key thứ nhất/nhì đều tồn tại.

### 14.2. Kiểm tra key sai kiểu

```redis
HSET lab:multi:lesson:profile name "An"
MGET lab:multi:lesson:profile lab:multi:lesson:name
TYPE lab:multi:lesson:profile
```

Giải thích tại sao phần tử đầu của `MGET` trả `nil` nhưng `TYPE` trả `hash`.

### 14.3. Kiểm tra MSETNX

```redis
MSETNX lab:multi:lesson:new:a "A" lab:multi:lesson:new:b "B"
MSETNX lab:multi:lesson:new:b "B2" lab:multi:lesson:new:c "C"
MGET lab:multi:lesson:new:a lab:multi:lesson:new:b lab:multi:lesson:new:c
```

Dự kiến hai lần `MSETNX` lần lượt trả `1` và `0` khi các key `new:*` ban đầu chưa có. Nếu chạy lại bài trên dữ liệu còn sót, kết quả có thể khác; hãy dọn đúng các key thử nghiệm trước khi thử lại.

### 14.4. Kiểm tra TTL khi MSET ghi đè

```redis
SET lab:multi:lesson:ttl "old" EX 120
TTL lab:multi:lesson:ttl
MSET lab:multi:lesson:ttl "new" lab:multi:lesson:extra "value"
TTL lab:multi:lesson:ttl
```

Giải thích tại sao TTL ban đầu dương, còn TTL cuối có thể là `-1`. Nếu thực hành mất hơn 120 giây trước khi gọi `MSET`, kết quả trung gian có thể đã là `-2`; hãy chạy liên tiếp để kiểm tra đúng hành vi.

### 14.5. Dọn đúng key thực hành

```redis
UNLINK lab:multi:lesson:name lab:multi:lesson:city lab:multi:lesson:count lab:multi:lesson:profile
UNLINK lab:multi:lesson:new:a lab:multi:lesson:new:b lab:multi:lesson:new:c
UNLINK lab:multi:lesson:ttl lab:multi:lesson:extra
```

Không dùng `FLUSHDB`, `FLUSHALL` hoặc `KEYS *` để dọn một bài thực hành trên môi trường dùng chung. Nếu đang có phần Java ví dụ tại mục 10, các key `lab:multi:{17}:*` đã được xóa trong code sau khi thành công; nếu chương trình bị ngắt sớm, chỉ dọn đúng các key bạn đã tạo.

## 15. Sai lầm thường gặp và cách xử lý

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Ghép giá trị MGET sai thứ tự | Gán thông tin người này sang key người khác | Ánh xạ theo chỉ số hoặc API trả key–value đúng quy tắc |
| Coi mọi `nil` đều là key không tồn tại | Che giấu sai kiểu dữ liệu | Kiểm soát namespace và kiểm tra `TYPE` khi chẩn đoán |
| `MSET` ghi đè cache có TTL mà không đặt lại TTL | Cache sống vô hạn ngoài ý định | Dùng `SET ... EX`, transaction/script hoặc chiến lược TTL rõ ràng |
| Nghĩ `MSET` + `EXPIRE` gọi riêng là transaction | Có khoảng thao tác chưa áp TTL | Gói trong `MULTI`/`EXEC` khi cần atomicity và cùng slot |
| Nghĩ pipeline nhiều `SET` là MSET atomic | Có thể thấy một phần thay đổi | Dùng lệnh atomic hoặc transaction khi yêu cầu |
| Gửi hàng chục nghìn key hoặc MB quá lớn vào một lệnh | Buffer/heap cao, p99 tăng | Giới hạn số key và byte mỗi batch, đo đạc |
| Dùng MGET cho các key Hash | Giá trị bị `nil` dù key tồn tại | Dùng `HMGET` cho field của một Hash |
| Dùng nhiều key khác slot trong Redis Cluster | `CROSSSLOT`, lỗi client | Hash tag theo aggregate hoặc chia theo slot |
| Đưa tất cả key vào một hash tag chung | Hot slot, phân phối tải kém | Đặt tag ở đơn vị nghiệp vụ thực sự cần multi-key |
| Retry MSET cũ sau timeout | Có thể ghi đè dữ liệu mới | Idempotency, versioning và cập nhật có điều kiện |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** `MGET a b c` trả `["A", nil, "C"]`. Có thể khẳng định `b` không tồn tại không? Cần làm gì nếu muốn biết lý do `nil`?

**Câu 2.** Vì sao 20 lần `GET` tuần tự có thể chậm hơn một lần `MGET` dù mỗi `GET` tra cứu key khoảng `O(1)`? `MGET` có phải `O(1)` không?

**Câu 3.** `MSET a 1 b 2` có bảo đảm một client khác không nhìn thấy chỉ `a` mới còn `b` cũ trong thời gian thực thi lệnh không? Sau `MSET`, dữ liệu đã chắc chắn bền vững trên đĩa chưa?

**Câu 4.** Redis trả `0` cho `MSETNX a 1 b 2`. Điều đó nói gì về việc các key đã được ghi?

**Câu 5.** Một key có `TTL = 100` trước khi `MSET` ghi đè. Sau `MSET`, điều gì có thể xảy ra với TTL? Nếu muốn ghi hai key có TTL 300 giây và không có trạng thái trung gian, phải thiết kế thế nào?

**Câu 6.** `MGET user:17:name user:17:city` báo `CROSSSLOT` trên Redis Cluster. Vì sao tên key chung prefix không đủ, và hash tag nào có thể dùng?

**Câu 7.** Một pipeline 5 `GET` và một `MGET` 5 key đều giảm lượt chờ mạng so với 5 lệnh tuần tự. Chúng có cùng bảo đảm atomicity và cùng mô hình lỗi không?

**Câu 8.** Khi Java nhận timeout từ `MSET`, có được mặc định gửi lại dữ liệu cũ nếu một service khác có thể đang cập nhật cùng key không?

**Gợi ý đáp án:** (1) Không; key sai kiểu String cũng trả `nil`, cần kiểm tra namespace/`TYPE`. (2) Do round-trip và overhead; `MGET` là `O(N)` theo số key. (3) Có atomicity ở phạm vi lệnh trên một node, nhưng không tự bảo đảm durability. (4) Ít nhất một key đã tồn tại và toàn bộ nhóm **không được ghi**. (5) Ghi đè có thể bỏ TTL; dùng transaction gồm `MSET` và `EXPIRE` hoặc giải pháp nguyên tử phù hợp. (6) Slot dựa vào hash key; dùng `user:{17}:name` và `user:{17}:city`. (7) Không; pipeline vẫn là nhiều lệnh, còn `MGET` là một lệnh. (8) Không; phải xem xét tính cũ/mới, idempotency và điều kiện phiên bản.

## Tài liệu tham khảo

- [Redis MGET — cú pháp, kết quả, `O(N)` và key sai kiểu](https://redis.io/docs/latest/commands/mget/)
- [Redis MSET — ghi nhiều String key, atomicity và ghi đè](https://redis.io/docs/latest/commands/mset/)
- [Redis MSETNX — điều kiện tất cả key chưa tồn tại](https://redis.io/docs/latest/commands/msetnx/)
- [Redis SET — TTL, NX/XX và KEEPTTL](https://redis.io/docs/latest/commands/set/)
- [Redis TTL — kết quả `-1` và `-2`](https://redis.io/docs/latest/commands/ttl/)
- [Redis pipelining — tiết kiệm round-trip, giới hạn batch](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis Cluster specification — hash slots và hash tags](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis multi-key operations — ràng buộc theo chế độ triển khai](https://redis.io/docs/latest/develop/using-commands/multi-key-operations/)
- [Jedis — Java client chính thức trong tài liệu Redis](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis INFO và SLOWLOG — quan sát hiệu năng](https://redis.io/docs/latest/commands/info/) · [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/)

Các nguyên tắc trên áp dụng theo cơ chế Redis Open Source phổ biến. Khi sử dụng Redis Cluster, Redis Software/Cloud hoặc client có tính năng gom lệnh riêng, cần đối chiếu tính năng theo **phiên bản Redis, chế độ triển khai và thư viện Java thực tế**, đặc biệt là bảo đảm nguyên tử và khả năng truy cập nhiều slot.
