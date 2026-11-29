# DEL, UNLINK và lựa chọn cách xóa dữ liệu lớn trong Redis

> **Chương:** Thiết kế khóa  
> **Phạm vi:** Xóa key và dữ liệu có kích thước lớn trên Redis Open Source; mối quan hệ giữa cấu trúc dữ liệu, độ trễ lệnh, giải phóng bộ nhớ, TTL, xóa theo lô, Redis Cluster và Java client.

Trong Redis, xóa một key không chỉ là loại bỏ tên khỏi không gian khóa. Nếu key chứa một Hash hàng triệu field, một Set lớn hoặc một Sorted Set có rất nhiều member, Redis còn phải thu hồi bộ nhớ của cấu trúc dữ liệu đó. Việc chọn sai cách xóa có thể làm tăng độ trễ của các yêu cầu đọc cache, cập nhật session hay xử lý hàng đợi trên cùng instance.

Hai lệnh chủ đạo là **`DEL`** và **`UNLINK`**. Chúng đều khiến key không còn tồn tại với các lệnh truy cập tiếp theo sau khi thao tác hoàn tất, nhưng khác nhau ở cách Redis xử lý công việc giải phóng tài nguyên. Bài này giải thích lúc nào dùng từng lệnh, lúc nào nên để TTL tự hết hạn, và cách tổ chức công việc xóa hàng loạt mà vẫn kiểm soát được tải hệ thống.

Sau bài học, bạn có thể:

- Phân biệt xóa key khỏi keyspace với thu hồi các vùng nhớ của giá trị.
- Giải thích độ phức tạp của `DEL` và `UNLINK` đối với String, Hash, List, Set và Sorted Set.
- Chọn cách dọn cache, dữ liệu tạm, tập dữ liệu lớn và namespace đã hết hạn sử dụng.
- Thiết kế quy trình quét key bằng `SCAN` và xóa theo lô có giới hạn.
- Đánh giá tác động đến p95/p99, bộ nhớ, luồng dọn nền, TTL và Redis Cluster.
- Dùng Jedis thực hiện xóa có kiểm soát và xác định các tình huống xóa nhầm do cạnh tranh với thao tác ghi.

## 1. Xóa logic và giải phóng bộ nhớ là hai việc khác nhau

Giả sử Redis lưu:

```text
cache:catalog:v4:product:17  -> String JSON vài KB
index:tags:shoes             -> Set có 300.000 member
ranking:season:2026          -> Sorted Set có 2.000.000 member
cart:user:17                 -> Hash có 30 field
```

Về mặt ứng dụng, thao tác xóa phải làm cho Redis không trả lại dữ liệu cũ khi client truy cập key. Nhưng phía server còn có nhiệm vụ giải phóng các cấu trúc nội bộ đang chiếm RAM. Tách hai giai đoạn giúp hiểu khác biệt giữa `DEL` và `UNLINK`:

```mermaid
flowchart LR
    A[Key đang tồn tại trong keyspace] --> B[Loại bỏ key khỏi keyspace]
    B --> C[Key không còn truy cập được]
    B --> D[Giải phóng cấu trúc dữ liệu]
    D --> E[Bộ nhớ có thể được tái sử dụng]
```

Với `DEL`, việc giải phóng cấu trúc phức tạp thường diễn ra đồng bộ trong quá trình thực thi lệnh. Với `UNLINK`, Redis tách key khỏi keyspace ngay trong lệnh và có thể chuyển việc giải phóng giá trị tốn chi phí sang tác vụ nền. Sau `UNLINK` thành công, một `GET`, `EXISTS`, `HGET` hoặc `ZSCORE` tiếp theo sẽ thấy key không tồn tại, dù RAM có thể chưa được thu hồi hết.

**Phân biệt ba sự kiện:**

1. **Key đã bị xóa logic:** các lệnh sau không thể đọc giá trị cũ bằng tên key đó.
2. **Đối tượng cũ đã được giải phóng:** bộ nhớ cấu trúc dữ liệu được trả về cho allocator Redis.
3. **RSS của tiến trình giảm:** hệ điều hành thật sự nhận lại trang bộ nhớ. Sự kiện thứ ba có thể xảy ra muộn hoặc không xảy ra ngay vì allocator giữ bộ nhớ để tái sử dụng và do phân mảnh.

Do đó không thể lấy việc `EXISTS key` trả `0` hoặc `UNLINK` trả `1` làm bằng chứng rằng hệ điều hành đã nhận lại toàn bộ RAM.

## 2. `DEL`: xóa key và thu hồi giá trị đồng bộ

Cú pháp:

```redis
DEL key [key ...]
```

Ví dụ:

```redis
SET lab:delete:flag ready
DEL lab:delete:flag
EXISTS lab:delete:flag
```

Kết quả của `DEL` là **số key thực sự tồn tại và bị xóa**. Key không tồn tại không được tính. Vì vậy `DEL lab:delete:missing` trả `0` là kết quả hợp lệ, không phải lỗi của Redis. Có thể truyền nhiều key vào một lệnh:

```redis
DEL cache:user:17 cache:user:18 cache:user:19
```

Với key nhỏ, `DEL` thường đủ nhanh và dễ hiểu. Vấn đề xuất hiện khi giá trị chứa nhiều cấu trúc con cần giải phóng. Tài liệu Redis mô tả độ phức tạp của `DEL` theo hai chiều: số key được truyền vào và công việc xóa giá trị của từng key.

| Dữ liệu bị xóa | Chi phí thuật toán thường được mô tả | Ý nghĩa |
| --- | --- | --- |
| Một key String | `O(1)` theo mô tả lệnh | Dù giá trị String có thể rất lớn, vẫn cần xem chi phí bộ nhớ thực tế |
| Một key Hash | `O(M)` với `M` là số field | Nhiều phần tử có thể cần nhiều công việc thu hồi |
| Một key List | `O(M)` với `M` là số phần tử | Danh sách rất dài có thể gây chậm |
| Một key Set | `O(M)` với `M` là số member | Có thể ảnh hưởng thời gian phản hồi của client khác |
| Một key Sorted Set | `O(M)` với `M` là số member | Phải giải phóng các cấu trúc nội bộ liên quan |
| `DEL` nhiều key | Phụ thuộc số key và tổng chi phí giải phóng | Một lệnh có 10.000 key không được coi là một công việc `O(1)` |

Ký hiệu `M` ở đây là số phần tử **bên trong một key**; khác với số key truyền vào lệnh. Không thể kết luận một `DEL` luôn rẻ chỉ vì câu lệnh có đúng một tên key.

### 2.1. Tại sao `DEL` có thể kéo dài độ trễ?

Redis xử lý logic của phần lớn lệnh trên luồng thực thi chính. Nếu một lệnh đồng bộ cần duyệt và giải phóng rất nhiều phần tử, các yêu cầu khác trên cùng Redis node có thể phải chờ. Ví dụ một service dùng `DEL huge:hash` trong lúc các ứng dụng đang gọi `GET cache:session:*` liên tục; một thao tác dọn dữ liệu lớn có thể kéo dài thời gian phục vụ những lệnh vốn rất nhanh.

Điểm quan trọng là **độ trễ p95/p99**: vài lần xóa dữ liệu lớn trong một phút có thể ít ảnh hưởng đến trung bình nhưng vẫn tạo ra nhiều request chậm bất thường. Độ phức tạp Big-O là công cụ nhận diện rủi ro; thời gian thực tế phụ thuộc số phần tử, biểu diễn nội bộ, allocator, CPU và tải Redis.

### 2.2. Khi nào `DEL` phù hợp?

`DEL` thường là lựa chọn rõ ràng nếu:

- Key nhỏ, ví dụ một flag, một chuỗi ngắn, một Hash vài trường.
- Số key cần xóa ít và đã đánh giá độ lớn của mỗi giá trị.
- Bài toán ưu tiên thao tác đơn giản, công việc thu hồi rất nhỏ, có thể quan sát và kiểm soát thời gian thực thi.
- Ứng dụng cần loại bỏ key ngay và không cần cơ chế dọn nền riêng cho dữ liệu lớn.

`DEL` không sai cho mọi key lớn. Tuy nhiên, với collection có cardinality cao hoặc xóa hàng loạt trong giờ cao điểm, nên cân nhắc `UNLINK` và kiểm soát tốc độ xóa.

## 3. `UNLINK`: loại bỏ key nhanh, dọn bộ nhớ có thể bất đồng bộ

Cú pháp:

```redis
UNLINK key [key ...]
```

`UNLINK` có từ Redis 4.0. Nó loại key khỏi keyspace trong phần xử lý lệnh, còn công việc giải phóng những đối tượng tốn kém có thể chuyển sang **lazy freeing** ở các luồng nền. Theo tài liệu lệnh, chi phí tách key khỏi keyspace khoảng `O(1)` cho mỗi key, trong khi công việc giải phóng dữ liệu ở phía sau vẫn phụ thuộc kích thước đối tượng.

```mermaid
sequenceDiagram
    participant Client as Ứng dụng
    participant Redis as Redis xử lý lệnh
    participant Worker as Lazyfree worker
    Client->>Redis: UNLINK huge:hash
    Redis->>Redis: Loại key khỏi keyspace
    Redis-->>Client: 1 (key đã được loại bỏ)
    Redis->>Worker: Chuyển việc dọn giá trị lớn nếu phù hợp
    Worker->>Worker: Giải phóng bộ nhớ của cấu trúc cũ
    Note over Client,Worker: Phản hồi thành công có thể tới trước khi bộ nhớ được thu hồi xong
```

**Không phải mọi đối tượng đều chắc chắn được chuyển sang background.** Redis có thể giải phóng trực tiếp những giá trị rẻ, trong khi đối tượng phức tạp được lên lịch dọn nền theo cơ chế và phiên bản. Nhưng với một collection cực lớn, `UNLINK` thường là lựa chọn giảm thời gian đồng bộ đáng cân nhắc.

Ví dụ:

```redis
UNLINK index:tags:shoes
EXISTS index:tags:shoes
```

Sau khi `UNLINK` thành công, `EXISTS` trả `0` dù `used_memory_rss` có thể chưa giảm. Giá trị trả về của `UNLINK` cũng là **số key được loại bỏ**, không phải số field/member được giải phóng hoặc số byte RAM thu hồi.

### 3.1. `UNLINK` không làm công việc trở thành miễn phí

Xóa một Set có hàng triệu member vẫn phải giải phóng các đối tượng cuối cùng. `UNLINK` chủ yếu chuyển thời điểm và nơi thực hiện phần việc nặng để giảm chặn luồng lệnh chính. Nếu ứng dụng liên tục `UNLINK` nhiều key khổng lồ, hàng đợi dọn nền có thể phình to và làm tăng tải CPU, bộ nhớ giữ tạm, cạnh tranh tài nguyên và độ trễ thu hồi RAM.

Đặc biệt khi Redis gần giới hạn `maxmemory`, việc xóa logic nhiều key rồi chờ dọn nền có thể khiến bộ nhớ thực tế chưa hạ ngay. Không nên giả định `UNLINK` giải quyết tức thời nguy cơ cạn RAM. Cần kiểm tra tải, cơ chế eviction, lượng memory còn lại và khả năng các job dọn nền theo kịp.

### 3.2. So sánh trực tiếp `DEL` và `UNLINK`

| Tiêu chí | `DEL` | `UNLINK` |
| --- | --- | --- |
| Key biến mất khỏi keyspace | Trong lúc xử lý lệnh | Trong lúc xử lý lệnh |
| Khi lệnh trả thành công | Key đã xóa, phần giải phóng đồng bộ theo đường thực thi `DEL` đã hoàn tất | Key đã tách khỏi keyspace; dọn giá trị lớn có thể còn ở nền |
| Kết quả trả về | Số key đã xóa | Số key đã loại khỏi keyspace |
| Key String/giá trị nhỏ | Thường nhanh | Thường cũng nhanh, lợi ích bất đồng bộ có thể không đáng kể |
| Hash/Set/ZSet/List rất lớn | Có thể giữ luồng xử lý lệnh lâu | Thường giảm thời gian đồng bộ của phần giải phóng lớn |
| Tác động tài nguyên nền | Chủ yếu thực hiện trong quá trình lệnh | Có thể tạo công việc lazyfree ở nền |
| Khi chạy hàng loạt | Phải giới hạn số key và chi phí mỗi key | Vẫn cần batch/rate limit và theo dõi backlog |
| Tính giao dịch của nhiều lệnh xóa | Mỗi lời gọi là lệnh Redis; nhiều batch khác nhau không tự thành một transaction | Tương tự; một batch `UNLINK` không làm toàn bộ chương trình dọn trở nên nguyên tử |

Khi chỉ cần xóa một Hash nhỏ, lựa chọn `DEL` thường không thành vấn đề. Khi cần xóa một Sorted Set vài triệu member để thay thế mùa giải, `UNLINK` thường phù hợp hơn vì giúp Redis tiếp tục phục vụ các lệnh bình thường trong khi dọn dữ liệu cũ.

## 4. Quy tắc chọn lệnh theo mục tiêu nghiệp vụ

| Tình huống | Cách tiếp cận gợi ý | Lý do và điểm cần kiểm tra |
| --- | --- | --- |
| Xóa một key cache String nhỏ | `DEL` hoặc `UNLINK` | Chi phí ít; chọn theo quy ước hệ thống |
| Xóa một Hash/Set/Sorted Set có cardinality rất lớn | Ưu tiên xem xét `UNLINK` | Giảm nguy cơ giải phóng đồng bộ lâu |
| Xóa 500.000 key nhỏ | `SCAN` + xóa theo từng lô có giới hạn | Tổng số key vẫn rất lớn; cần giới hạn băng thông/lệnh |
| Dữ liệu session hoặc cache tự hết hạn | Đặt TTL ngay khi ghi | Giảm nhu cầu chạy job quét thủ công; vẫn cần đánh giá tốc độ hết hạn |
| Cần bỏ cả một phiên bản cache/index | Chuyển ứng dụng sang namespace phiên bản mới rồi dọn phiên bản cũ có kiểm soát | Tránh xóa nhầm dữ liệu mới được tạo lại |
| Dọn một database thử nghiệm riêng hoàn toàn | Có thể cân nhắc `FLUSHDB ASYNC` nếu đúng mục tiêu và có quyền | Xóa **toàn DB**, không phù hợp dọn prefix trong DB dùng chung |
| Redis Cluster có key trải trên nhiều node | Duyệt/xóa theo từng node hoặc API cluster-aware | `SCAN` cục bộ mỗi node; nhiều key cross-slot cần xử lý đúng |
| Memory đã gần giới hạn | Theo dõi `INFO memory`, tốc độ lazyfree và chính sách maxmemory trước/sau | `UNLINK` không bảo đảm RSS giảm ngay |

Quy trình quyết định đơn giản:

```mermaid
flowchart TD
    A[Cần xóa dữ liệu] --> B{Dữ liệu có TTL tự nhiên?}
    B -->|Có| C[Đặt TTL khi tạo dữ liệu]
    B -->|Không / cần xóa ngay| D{Một key hay nhiều key?}
    D -->|Một key| E{Giá trị rất lớn / nhiều phần tử?}
    E -->|Không| F[DEL hoặc UNLINK]
    E -->|Có| G[Ưu tiên UNLINK và theo dõi memory]
    D -->|Nhiều key| H[SCAN đúng phạm vi + xóa theo batch]
    H --> I{Key có thể được ghi lại khi đang quét?}
    I -->|Có| J[Namespace phiên bản hoặc phối hợp vòng đời]
    I -->|Không| K[Giới hạn tốc độ và đo latency]
```

TTL và xóa chủ động không hoàn toàn thay thế nhau. Nếu dữ liệu phải biến mất ngay do yêu cầu ứng dụng, cần xóa logic ngay. Nếu chỉ cần cache hết hạn sau một khoảng thời gian, cấu hình TTL thường đơn giản và ít phải quản lý hơn so với một job gọi `SCAN` mỗi phút.

## 5. TTL, expiration và các kiểu xóa khác

### 5.1. Dữ liệu có vòng đời hữu hạn: dùng TTL từ lúc ghi

Redis hỗ trợ TTL cho các key. Ví dụ đặt cache String tồn tại tối đa 300 giây:

```redis
SET cache:article:17 "{...}" EX 300
TTL cache:article:17
```

TTL là đặc tính của **key**, không phải tùy ý áp dụng cho từng field của Hash trong mọi phiên bản Redis. Với Redis mới có những tính năng field expiration riêng, cần kiểm tra phiên bản và mô hình dữ liệu; không mặc định mọi Hash đều hỗ trợ cùng API TTL cấp field.

Redis kiểm tra hết hạn cả khi key được truy cập và qua cơ chế dọn chủ động. Vì vậy một key có TTL về mặt logic đã hết hạn có thể chưa được dọn vật lý đúng tại mili giây hết hạn, đặc biệt khi tải và số key hết hạn đồng thời lớn. Các tùy chọn lazyfree liên quan đến expiration cũng có thể ảnh hưởng chi phí thu hồi.

### 5.2. `EXPIRE key 0` và `DEL` không giống việc đợi TTL

Ví dụ:

```redis
EXPIRE cache:article:17 0
```

Với timeout không dương, Redis xóa key ngay theo ngữ nghĩa hết hạn tức thời. Đây không phải cách để dàn trải tải dọn dữ liệu trong tương lai. Việc xóa có thể chịu ảnh hưởng các thiết lập lazyfree của server theo phiên bản; khi mục tiêu là kiểm soát xóa collection lớn, gọi `UNLINK` rõ ràng thường dễ truyền đạt ý định hơn.

Đặt rất nhiều key hết hạn cùng một thời điểm cũng có thể tạo đợt công việc expiration mạnh. Với cache số lượng lớn, cân nhắc phân tán TTL một khoảng jitter có kiểm soát để giảm hiện tượng hết hạn đồng loạt, miễn vẫn đáp ứng yêu cầu nghiệp vụ.

### 5.3. Eviction không phải kế hoạch dọn dữ liệu

Nếu đã thiết lập `maxmemory`, Redis có thể áp dụng chính sách loại bỏ key khi đạt ngưỡng. Eviction phụ thuộc cấu hình chính sách, ví dụ `allkeys-lru` hoặc một biến thể khác. Đó là cơ chế bảo vệ bộ nhớ cho workload phù hợp, **không thay thế** việc quản lý vòng đời hoặc xóa theo namespace. Không được kỳ vọng Redis tự quyết định đúng key nghiệp vụ phải xóa khi đạt giới hạn RAM.

## 6. Xóa nhiều key: vì sao không dùng `KEYS` rồi `DEL` một lần?

Một cách làm dễ nghĩ đến là:

```redis
KEYS cache:old:*
```

rồi lấy danh sách trả về để xóa toàn bộ. Vấn đề là `KEYS` quét keyspace trong **một lần thực thi** và có thể trả lượng dữ liệu rất lớn; thao tác có thể ảnh hưởng độ trễ client khác. Chuyển sang `SCAN` giúp trải công việc duyệt qua nhiều lần gọi:

```redis
SCAN 0 MATCH cache:old:* COUNT 200
```

Redis trả về một **cursor mới** và một danh sách key tìm được. Client tiếp tục gọi `SCAN` với cursor mới cho đến khi cursor trả về là `0`. `COUNT 200` chỉ là gợi ý lượng công việc của Redis trên một lượt; không đảm bảo đúng 200 key kết quả. Với `MATCH`, một lượt có thể không trả key nào mà cursor vẫn chưa về `0`.

Độ phức tạp tổng thể để duyệt hết keyspace vẫn tỷ lệ số key cần kiểm tra, khoảng `O(N)` cho vòng scan đầy đủ. Lợi ích là bạn có thể **chia nhỏ, quan sát, dừng và điều tiết tốc độ**, thay vì ép Redis làm tất cả trong một lệnh dài.

### 6.1. Ví dụ quy trình quét và xóa theo lô

Giả sử dịch vụ đã ngừng ghi vào namespace `cache:old-v4:*` và muốn thu hồi key cũ:

```text
cursor = 0
repeat:
    (nextCursor, keys) = SCAN cursor MATCH cache:old-v4:* COUNT 200
    for each chunk of keys with bounded size:
        UNLINK chunk
    record metrics; optionally pause / rate-limit
    cursor = nextCursor
until cursor == 0
```

Đây là **mã giả thuật toán**, không phải cú pháp để dán thẳng vào `redis-cli`.

Những điều kiện để tác vụ an toàn và kiểm soát được:

1. **Xác định đúng database/node và prefix**; thử nghiệm bằng cách chỉ đọc một vài batch trước khi cho phép xóa.
2. **Giới hạn số key mỗi `UNLINK`**, ví dụ bắt đầu với một batch nhỏ rồi đo, thay vì truyền hàng trăm nghìn tên key vào một lệnh.
3. **Giới hạn số batch/giây hoặc số byte/s** để dành tài nguyên cho traffic sản xuất.
4. **Chấp nhận key trùng lặp từ `SCAN`**: `UNLINK` key đã xóa sẽ trả `0`; đếm số key thực tế xóa theo kết quả lệnh, không chỉ theo số key scan thấy.
5. **Không xem SCAN là snapshot**: key được thêm, đổi hoặc xóa trong thời gian quét có thể ảnh hưởng tập kết quả.
6. **Có cơ chế dừng/tiếp tục, audit và giám sát**: số key tìm thấy, số key bị xóa, thời gian mỗi batch, độ trễ Redis và memory.

### 6.2. Cạnh tranh với thao tác ghi: rủi ro xóa nhầm dữ liệu mới

`SCAN` chỉ trả tên key tại thời điểm nó quan sát. Giữa lúc scan thấy `cache:product:17` và lúc job thực hiện `UNLINK cache:product:17`, một request khác có thể **ghi đè key đó bằng dữ liệu mới**. Lệnh xóa sau đó loại cả giá trị mới.

```mermaid
sequenceDiagram
    participant Cleanup as Cleanup worker
    participant App as Application
    participant Redis as Redis
    Cleanup->>Redis: SCAN tìm cache:product:17
    Redis-->>Cleanup: cache:product:17
    App->>Redis: SET cache:product:17 new-value
    Redis-->>App: OK
    Cleanup->>Redis: UNLINK cache:product:17
    Redis-->>Cleanup: 1
    Note over App,Redis: Giá trị vừa ghi cũng bị xóa
```

`UNLINK` giải quyết chi phí dọn bộ nhớ chứ **không giải quyết race condition**. Với những dữ liệu quan trọng hoặc cache nóng đang ghi đồng thời, cần giải pháp theo vòng đời:

- Dùng **namespace có phiên bản**, ví dụ `cache:v4:*` và `cache:v5:*`; cập nhật ứng dụng sang `v5`, ngừng mọi writer tới `v4`, rồi mới quét xóa `v4`.
- Đánh dấu lô dữ liệu cũ không còn được phục vụ và áp dụng TTL phù hợp, để dữ liệu tự hết hạn sau thời gian chuyển đổi.
- Khi phải xóa một key chỉ nếu giá trị/phiên bản vẫn khớp, dùng thao tác so sánh và xóa nguyên tử bằng script/function hoặc cơ chế điều kiện phù hợp; xử lý cụ thể cần kiểm tra quyền, schema và độ phức tạp.

Tuyệt đối không coi prefix `cache:*` là phạm vi an toàn nếu còn nhiều dịch vụ cùng ghi vào đó. **Thiết kế tên key và quyền sở hữu namespace quyết định sự an toàn của tác vụ dọn dữ liệu.**

### 6.3. Vì sao chia batch vẫn cần thiết với `UNLINK`?

Một lệnh `UNLINK` có thể nhận nhiều key, và việc tách khỏi keyspace có chi phí theo số key. Hàng trăm nghìn key trong một lệnh vẫn là công việc lớn, kèm overhead xử lý protocol/input, quản lý metadata và hàng đợi dọn nền. Batch theo giới hạn giúp Redis có cơ hội phục vụ client khác giữa các đợt; tốc độ dọn được điều chỉnh theo số liệu p99 và memory thực tế.

## 7. Redis Cluster, keyspace và phạm vi xóa

Trong Redis Cluster, key phân phối theo **hash slot** trên nhiều node. `SCAN` thực hiện trên kết nối đến một node chỉ duyệt phạm vi key của node đó; không thể quét toàn cluster chỉ với một vòng `SCAN` trên một endpoint bất kỳ.

Khi xóa key trải trên nhiều slot, lệnh nhiều key như `DEL key1 key2` hoặc `UNLINK key1 key2` có thể bị từ chối với lỗi `CROSSSLOT` nếu các key không cùng slot, tùy đường đi và giao thức cluster. Ứng dụng cluster-aware nên nhóm key theo node/slot hoặc dùng lệnh xóa từng key thông qua client có khả năng định tuyến phù hợp. Đừng dùng cú pháp một lệnh nhiều key từ Redis standalone rồi giả định nó chạy trên mọi cụm.

Ví dụ hai key có **hash tag** giống nhau:

```text
cache:{tenant17}:profile:1
cache:{tenant17}:profile:2
```

Chúng thường được hash vào cùng slot, cho phép một số lệnh nhiều key áp dụng cùng nhóm. Tuy nhiên, cố tình đặt **mọi key** vào cùng một hash tag để dễ xóa có thể tạo hot slot và làm giảm phân tán tải. Thiết kế shard/slot cần cân bằng nhu cầu truy cập nhiều key, phân phối bộ nhớ và chiến lược dọn dữ liệu.

Trong quá trình reshard/failover, danh sách key của từng node có thể thay đổi. Một job quét cluster cần có cơ chế phát hiện thay đổi topology, chạy lại vùng còn thiếu và đảm bảo việc xóa lặp là an toàn. Nếu nhiệm vụ yêu cầu tính đầy đủ tuyệt đối, một vòng `SCAN` chạy song song với migration/ghi dữ liệu sẽ không tự đáp ứng yêu cầu đó.

## 8. Các lệnh xóa phạm vi rộng: `FLUSHDB`, `FLUSHALL`

Redis hỗ trợ:

```redis
FLUSHDB ASYNC
FLUSHALL ASYNC
```

`FLUSHDB` xóa mọi key trong **database hiện được chọn** trên instance đó; `FLUSHALL` xóa dữ liệu trên **mọi database** của instance. Tùy chọn `ASYNC` cho phép thu hồi bộ nhớ bất đồng bộ đối với dữ liệu đã có ở thời điểm bắt đầu. Tùy chọn `SYNC` yêu cầu dọn đồng bộ; mặc định còn chịu ảnh hưởng cấu hình lazyfree của phiên bản Redis.

Hai lệnh này có phạm vi ảnh hưởng rộng, không phù hợp với công việc xóa prefix cache trên database dùng chung. Redis Cluster chỉ hỗ trợ database logic mặc định, và thao tác trên một node không đồng nghĩa thao tác mọi node của cluster. Ngay cả `FLUSHDB ASYNC` cũng không phải giải pháp để xóa một tập key được chọn bằng điều kiện nghiệp vụ.

Chỉ chọn `FLUSHDB`/`FLUSHALL` khi **toàn bộ phạm vi dữ liệu** thực sự được phép xóa và đã có quy trình vận hành được phê duyệt; không đưa vào script vệ sinh định kỳ chỉ vì nó nhanh. Trong bài thực hành ở cuối, không sử dụng các lệnh này.

## 9. Cấu hình lazyfree và tác động khi ghi đè/hết hạn

Ngoài `UNLINK`, Redis có các tùy chọn lazy freeing liên quan một số đường xóa tự động hoặc gián tiếp. Các tham số thường gặp:

| Tham số | Tác động thường gặp | Lưu ý |
| --- | --- | --- |
| `lazyfree-lazy-user-del` | Cho phép một số lệnh `DEL` do người dùng gọi dùng cơ chế xóa lazy | Phụ thuộc phiên bản; không coi `DEL` luôn đồng bộ nếu cờ này bật |
| `lazyfree-lazy-expire` | Dọn giá trị của key hết hạn theo cơ chế lazy | Không thay đổi việc key đã hết hạn về mặt logic |
| `lazyfree-lazy-eviction` | Dọn giá trị khi Redis evict key theo cơ chế lazy | Vẫn chịu chính sách `maxmemory` và áp lực RAM |
| `lazyfree-lazy-server-del` | Xử lý một số trường hợp server ngầm xóa/ghi đè key bằng lazy freeing | Cần đo khi workload thay thế giá trị lớn |
| `lazyfree-lazy-user-flush` | Ảnh hưởng lựa chọn mặc định của các lệnh flush không chỉ định `ASYNC`/`SYNC` | Cấu hình/phiên bản quyết định hành vi thực tế |

Để đọc cấu hình đang dùng (với tài khoản có quyền quản trị):

```redis
CONFIG GET lazyfree-*
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

**Không tự động bật tất cả cờ lazyfree.** Bật xử lý nền có thể giảm thời gian lệnh nhưng đẩy công việc sang thread nền và trì hoãn thu hồi memory, ảnh hưởng khả năng vận hành khi batch xóa rất lớn. Cần hiểu mục tiêu latency, memory headroom, tốc độ các worker theo kịp và phiên bản Redis trước khi quyết định.

### 9.1. Một trường hợp không gọi `DEL` nhưng vẫn tạo công việc dọn

Ứng dụng có thể liên tục `SET` cùng một key với giá trị lớn, khiến giá trị cũ được thay thế. Tùy biểu diễn và cấu hình lazyfree, việc giải phóng giá trị cũ có thể làm tăng thời gian xử lý hay backlog dọn nền. Vì vậy giám sát key lớn không chỉ áp dụng khi có `DEL`, mà cả lúc ghi đè, TTL expiration và eviction.

## 10. Ví dụ Java với Jedis: xóa một key hoặc một batch

Với ứng dụng Java dùng Jedis, phương thức `unlink` có thể được gọi trực tiếp nếu phiên bản thư viện hỗ trợ. Ví dụ này giả định `JedisPool` đã được tạo khi ứng dụng khởi động và Redis endpoint/ACL/TLS đã được cấu hình ở nơi khác.

```java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public class CacheCleanup {
    private final JedisPool pool;

    public CacheCleanup(JedisPool pool) {
        this.pool = pool;
    }

    public long evictOneLargeKey(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.unlink(key);
        } // Trả connection lại pool.
    }

    public long evictSmallBatch(List<String> ownedKeys) {
        if (ownedKeys.isEmpty()) {
            return 0L;
        }
        if (ownedKeys.size() > 100) {
            throw new IllegalArgumentException("Only batches up to 100 keys are allowed");
        }
        try (Jedis jedis = pool.getResource()) {
            return jedis.unlink(ownedKeys.toArray(new String[0]));
        }
    }
}
```

Ví dụ cho thấy cần **giới hạn kích thước batch ngay tại ranh giới API**. Đây là mã minh họa trên một Redis standalone, không có tác vụ scan, xác thực quyền sở hữu prefix, retry hay điều phối distributed job. Trong code thật, chỉ cho phép key thuộc namespace mà dịch vụ chịu trách nhiệm; không dùng phương thức xóa nhận tên key tùy ý từ input không tin cậy.

### 10.1. Quét và dọn namespace cũ bằng Jedis trên một Redis standalone

Mẫu sau hữu ích khi dữ liệu **đã ngừng ghi** vào prefix phiên bản cũ. Nó dùng `SCAN`, giới hạn batch và thu thập số key đã xóa. Phần trì hoãn/rate limit và checkpoint giữa các lần chạy sẽ tùy hệ thống job thực tế.

```java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.params.ScanParams;
import redis.clients.jedis.resps.ScanResult;

public class OldNamespaceCleanup {
    private final JedisPool pool;

    public OldNamespaceCleanup(JedisPool pool) {
        this.pool = pool;
    }

    public long removeOldCache() {
        String cursor = ScanParams.SCAN_POINTER_START;
        ScanParams params = new ScanParams().match("cache:retired-v4:*").count(100);
        long removed = 0;

        try (Jedis jedis = pool.getResource()) {
            do {
                ScanResult<String> page = jedis.scan(cursor, params);
                List<String> keys = page.getResult();

                // COUNT chỉ là gợi ý: cắt thành lô <= 100 dù một lượt trả nhiều key.
                for (int from = 0; from < keys.size(); from += 100) {
                    int to = Math.min(from + 100, keys.size());
                    List<String> chunk = keys.subList(from, to);
                    removed += jedis.unlink(chunk.toArray(new String[0]));
                }

                cursor = page.getCursor();
            } while (!"0".equals(cursor));
        }

        return removed;
    }
}
```

Trong triển khai thật, không nên giữ một borrowed connection xuyên suốt job dọn kéo dài hàng giờ nếu pool đang phục vụ request nhạy latency; cân nhắc một connection/job riêng hoặc tách worker. Cần thêm rate limiting, kiểm tra cờ dừng, metric, timeout, retries có giới hạn và quản lý cursor theo từng instance. Vì `SCAN` không có snapshot nhất quán, số `removed` là tổng các lần xóa thành công, **không phải báo cáo chính xác số key trong namespace ở một thời điểm cố định**. Đối với Redis Cluster, ví dụ trên cần thay đổi về cách quét từng node và nhóm key cùng slot trước khi dùng.

## 11. Đo tác động thay vì chỉ suy ra từ Big-O

Để biết `UNLINK` thực sự có lợi cho hệ thống, hãy so sánh với dữ liệu và tải gần sản xuất trên một Redis thử nghiệm. Không benchmark bằng cách xóa dữ liệu người dùng hay chạy `KEYS *` trên Redis đang phục vụ production.

| Câu hỏi | Lệnh/chỉ số có ích | Giới hạn |
| --- | --- | --- |
| Key có cấu trúc gì? | `TYPE key` | Chỉ trả kiểu dữ liệu |
| Cardinality của key? | `HLEN`, `SCARD`, `ZCARD`, `LLEN`, `XLEN` | Đếm phần tử; không cho biết byte bộ nhớ chính xác |
| Key đang dùng bao nhiêu memory? | `MEMORY USAGE key` | Giá trị ước lượng với aggregate mặc định lấy mẫu; `SAMPLES 0` có thể đắt |
| Redis sử dụng bao nhiêu RAM? | `INFO memory` | Phân biệt `used_memory` và `used_memory_rss` |
| Có backlog lazyfree không? | Trường như `lazyfree_pending_objects` trong `INFO memory` nếu phiên bản hỗ trợ | Giá trị có thể thay đổi và chỉ là snapshot |
| Có lệnh chậm không? | `SLOWLOG GET` | Không bao gồm network I/O |
| Độ trễ phát sinh khi xóa? | `LATENCY DOCTOR`, p95/p99 từ client | Cần bật các cơ chế đo phù hợp và tạo workload đại diện |
| Dữ liệu tự hết hạn/bị evict? | `INFO stats` | Thống kê tích lũy; phải so theo khoảng thời gian |

Ví dụ các lệnh đọc trên môi trường thử nghiệm:

```redis
TYPE lab:delete:bigset
SCARD lab:delete:bigset
MEMORY USAGE lab:delete:bigset
INFO memory
INFO stats
SLOWLOG GET 10
```

Để so sánh `DEL` và `UNLINK`, tạo **hai collection tương đương** trên instance test, mỗi collection có cùng kiểu, cardinality và kích thước phần tử. Dùng tải đọc/ghi chạy song song để theo dõi latency của client khác, rồi xóa một collection bằng `DEL`, collection còn lại bằng `UNLINK` trong các lượt thử riêng biệt. Thu thập:

1. Thời gian phản hồi của lệnh xóa và p95/p99 của workload bên cạnh.
2. `used_memory`, `used_memory_rss`, mức CPU và các chỉ số lazyfree nếu có.
3. Độ trễ để hoàn thành thu hồi memory sau `UNLINK`, không chỉ thời gian trả phản hồi.
4. Tình trạng sau nhiều batch xóa: hàng đợi có tăng lâu dài hay không, Redis có gần `maxmemory` không.

Kết luận chỉ có giá trị cho phiên bản Redis, hệ điều hành, allocator và workload đã thử; không lấy một phép đo đơn lẻ để tuyên bố `UNLINK` nhanh hơn `DEL` theo tỷ lệ cố định.

## 12. Bài thực hành ngắn trên Redis test

Mục tiêu là quan sát tính chất xóa logic và kết quả lệnh, sau đó mở rộng thử nghiệm với collection lớn trên instance riêng nếu có môi trường phù hợp. Mọi key đều dùng prefix `lab:delete:`.

### 12.1. `DEL` trên key nhỏ

```redis
SET lab:delete:flag ready
EXISTS lab:delete:flag
DEL lab:delete:flag
EXISTS lab:delete:flag
DEL lab:delete:flag
```

Kỳ vọng: `EXISTS` trước xóa trả `1`; `DEL` đầu trả `1`; sau xóa `EXISTS` trả `0`; gọi `DEL` lần nữa trả `0`.

### 12.2. `UNLINK` trên collection mẫu

```redis
SADD lab:delete:bigset a b c d e f g h i j
SCARD lab:delete:bigset
UNLINK lab:delete:bigset
EXISTS lab:delete:bigset
UNLINK lab:delete:bigset
```

Với 10 member, không nên mong đợi quan sát khác biệt latency rõ rệt giữa `DEL` và `UNLINK`; ví dụ chỉ giúp xác nhận cùng một ngữ nghĩa xóa key. Sự khác biệt về dọn nền thường đáng quan tâm hơn với những aggregate lớn.

### 12.3. Quan sát TTL và SCAN

```redis
SET lab:delete:ttl-item data EX 120
TTL lab:delete:ttl-item
SCAN 0 MATCH lab:delete:* COUNT 10
```

`SCAN` trả cursor mới. Tiếp tục duyệt theo cursor nếu cần; một lần gọi không đảm bảo thấy hết key. Kiểm tra xem `TTL` được cập nhật theo thời gian trong khi key còn tồn tại.

### 12.4. Các câu hỏi cần tự trả lời

- Nếu `UNLINK` trả `1`, có đảm bảo RSS giảm ngay chưa? Vì sao?
- Tại sao `DEL` một Set lớn có thể làm chậm `GET` trên key khác?
- Một vòng `SCAN MATCH lab:delete:*` có đảm bảo trả mỗi key đúng một lần không?
- Nếu ứng dụng tạo lại key vừa được `SCAN` tìm thấy, job xóa có thể xóa nhầm gì?
- Việc đặt TTL có thay thế yêu cầu xóa key ngay khi người dùng yêu cầu không?

Khi kết thúc, chỉ xóa các key còn lại của bài thực hành:

```redis
UNLINK lab:delete:flag lab:delete:bigset lab:delete:ttl-item
```

Không chạy `FLUSHALL`, `FLUSHDB` hay `KEYS *` để dọn bài trên instance dùng chung.

## 13. Các sai lầm cần tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `DEL` cho một Hash hàng triệu field giữa giờ cao điểm | Lệnh đồng bộ có thể gây spike latency | Cân nhắc `UNLINK`, thử nghiệm và điều tiết lịch dọn |
| Tin rằng `UNLINK` đã giải phóng hết RAM khi trả `1` | Kế hoạch memory headroom sai | Quan sát lazyfree và `INFO memory` theo thời gian |
| `KEYS prefix:*` rồi gửi một `DEL` khổng lồ | Quét và xóa làm việc lâu trong một vài lệnh lớn | Duyệt `SCAN`, batch và rate limit |
| Chỉ dựa vào `COUNT 100` của `SCAN` để giới hạn batch | Lượt scan vẫn có thể trả nhiều hơn 100 key | Tự chia danh sách kết quả thành những chunk nhỏ |
| Dọn prefix cache đang có writer ghi dữ liệu mới | Xóa nhầm key vừa được tạo lại | Namespace theo version, dừng writer cũ hoặc so sánh điều kiện |
| Xóa nhiều key cross-slot trong Redis Cluster | Lỗi `CROSSSLOT` hoặc thiếu node | Duyệt theo node/slot và nhóm lệnh phù hợp |
| Coi `maxmemory` eviction là cơ chế dọn lifecycle | Key nghiệp vụ cần giữ có thể bị loại | Thiết kế TTL, key namespace, quota và chiến lược lưu dữ liệu |
| Dùng `FLUSHALL` để xóa một namespace nhỏ | Mất toàn bộ dữ liệu instance | Chỉ xóa prefix được sở hữu bằng quy trình hạn chế phạm vi |
| Chạy dọn nền không giới hạn tốc độ | CPU/memory pressure, backlog, p99 xấu | Có limit theo batch, rate, thời gian và metric |

## 14. Quy trình vận hành an toàn với dữ liệu lớn

1. **Xác định phạm vi dữ liệu:** instance, database, node/cluster, prefix, kiểu dữ liệu, chủ sở hữu key và thời điểm dữ liệu hết giá trị.
2. **Đo trước khi xóa:** dùng lệnh đếm cardinality, lấy mẫu memory và xem tải hiện tại; ước lượng tổng số key và khả năng có collection đặc biệt lớn.
3. **Chọn ngữ nghĩa:** cần xóa ngay một key lớn thì cân nhắc `UNLINK`; có TTL tự nhiên thì để expiration; xóa nhiều key thì `SCAN` + batch.
4. **Chặn dữ liệu cũ được ghi lại:** chuyển prefix theo phiên bản, dừng writer hoặc áp dụng cơ chế kiểm tra điều kiện xóa.
5. **Giới hạn khối lượng công việc:** số key/batch, tần suất batch, connection/job và deadline; tránh cạn pool hoặc dồn mọi việc vào một request HTTP.
6. **Theo dõi cả trong và sau khi xóa:** p95/p99, `INFO memory`, CPU, lazyfree backlog, error rate, `SLOWLOG` và lượng key đã được xóa thực tế.
7. **Kiểm tra kết quả nghiệp vụ:** key cũ không còn được tham chiếu, ứng dụng không tái tạo prefix cũ, dữ liệu mới vẫn đúng; lưu audit kết quả dọn.
8. **Đảm bảo có phương án phục hồi:** dữ liệu quan trọng phải có backup hoặc có thể tái tạo; không mặc định Redis hỗ trợ khôi phục một key đã bị `DEL`/`UNLINK` chỉ bằng một thao tác đảo ngược.

Với cache, xóa được dữ liệu không đồng nghĩa an toàn về hiệu năng: khi nhiều key bị xóa cùng lúc, yêu cầu có thể đồng loạt cache miss và dồn tải sang cơ sở dữ liệu gốc. Cân nhắc warm-up, TTL jitter, giới hạn rebuild/concurrency và rollout dần khi thay phiên bản cache quy mô lớn.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** `DEL` và `UNLINK` giống nhau ở ngữ nghĩa keyspace như thế nào? Khác nhau ở phần giải phóng cấu trúc dữ liệu ra sao?

**Câu 2.** Xóa một key String nhỏ và một Sorted Set có 2 triệu member đều là xóa một key. Vì sao chi phí của `DEL` có thể khác nhau rõ rệt?

**Câu 3.** Sau `UNLINK`, `EXISTS key` trả `0` nhưng RSS tiến trình chưa giảm. Điều này có mâu thuẫn không? Nêu hai nguyên nhân.

**Câu 4.** Vì sao `SCAN` tốt hơn `KEYS` cho job dọn keyspace lớn, nhưng vẫn phải giới hạn batch `UNLINK` và không thể coi kết quả scan là snapshot?

**Câu 5.** Một job đã `SCAN` thấy `cache:profile:17`, ứng dụng ghi giá trị mới vào key đó, rồi job gọi `UNLINK`. Điều gì xảy ra và thiết kế namespace nào giúp tránh lỗi?

**Câu 6.** Trong Redis Cluster, tại sao một chương trình dùng `SCAN` trên một node rồi xóa 100 key bất kỳ có thể vừa thiếu key vừa gặp `CROSSSLOT`?

**Câu 7.** Khi nào nên đặt TTL từ lúc tạo key thay vì chạy job xóa, và vì sao `EXPIRE key 0` không phải cách làm giảm tải dọn dữ liệu theo thời gian?

**Gợi ý đáp án:** (1) Cả hai loại key khỏi keyspace; `DEL` thường giải phóng đồng bộ, `UNLINK` có thể dọn đối tượng lớn ở nền. (2) Độ phức tạp thu hồi collection phụ thuộc số phần tử. (3) Dọn lazyfree còn chờ, hoặc allocator giữ memory nên RSS chưa giảm. (4) `SCAN` chia công việc thành nhiều lượt, vẫn quét tổng thể, trả trùng và không bảo đảm snapshot; xóa batch cần giới hạn riêng. (5) Key mới cũng có thể bị xóa; dùng versioned namespace và ngừng writer cũ. (6) Scan cục bộ node, multi-key cross-slot bị hạn chế. (7) TTL phù hợp dữ liệu hữu hạn; `EXPIRE 0` xóa ngay theo ngữ nghĩa lệnh.

## Tài liệu tham khảo

- [Redis `DEL` — cú pháp, độ phức tạp và kết quả trả về](https://redis.io/docs/latest/commands/del/)
- [Redis `UNLINK` — xóa key và giải phóng dữ liệu bất đồng bộ](https://redis.io/docs/latest/commands/unlink/)
- [Redis `SCAN` — cursor, COUNT, MATCH và bảo đảm của vòng quét](https://redis.io/docs/latest/commands/scan/)
- [Redis `EXPIRE` — TTL và xóa key khi hết hạn](https://redis.io/docs/latest/commands/expire/)
- [Redis `FLUSHDB` — tùy chọn ASYNC và SYNC](https://redis.io/docs/latest/commands/flushdb/)
- [Redis `MEMORY USAGE` — kích thước và lấy mẫu cấu trúc aggregate](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis `INFO` — giám sát memory, CPU và thống kê](https://redis.io/docs/latest/commands/info/)
- [Redis Key eviction — maxmemory và chính sách loại key](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis Cluster specification — hash slots và các ràng buộc multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

Các lựa chọn tối ưu phải dựa trên **phiên bản Redis**, cấu hình lazyfree, biểu diễn dữ liệu thực tế và yêu cầu nghiệp vụ. `UNLINK` thường hữu ích với collection lớn, nhưng không thay thế việc thiết kế key namespace, TTL, giới hạn khối lượng xóa và đo tải trên môi trường tương đương production.
