# Xác định nguồn dữ liệu chuẩn và vai trò Redis

## 1. Vì sao phải xác định nguồn dữ liệu chuẩn?

Trong một hệ thống có cả Redis và cơ sở dữ liệu khác, cùng một dữ liệu có thể xuất hiện ở nhiều nơi. Ví dụ, giá của sản phẩm 42 được lưu trong PostgreSQL để quản lý đơn hàng và đồng thời lưu trong Redis để trả lời nhanh các yêu cầu xem sản phẩm. Khi hai giá trị khác nhau, hệ thống phải có quy tắc rõ ràng để quyết định **giá trị nào có thẩm quyền** và **bên nào phải được sửa theo bên còn lại**.

Quy tắc đó là cốt lõi của khái niệm **nguồn dữ liệu chuẩn (source of truth, authoritative source)**. Nguồn dữ liệu chuẩn không nhất thiết phải là một máy chủ, một bảng SQL hay một công nghệ duy nhất. Nó là **thành phần hoặc quy trình được hệ thống công nhận có quyền quyết định trạng thái đúng của một loại dữ liệu tại một thời điểm xác định**.

Trong module **DATABASE_ENGINE_KEY_VALUE_REDIS**, Redis cung cấp String, Hash, Set, Sorted Set và Streams; có TTL, RDB/AOF, replication, clustering và Java client. Các tính năng này rất hữu ích nhưng không tự quyết định Redis nên là cache hay hệ thống ghi nhận chính. Cùng một Redis có thể làm cache sản phẩm, lưu session, quản lý bộ đếm hạn mức và chuyển tải Stream sự kiện. **Vai trò của từng nhóm key phải được xác định riêng**.

Bài học này giúp bạn:

1. Đặt tên chính xác nguồn dữ liệu chuẩn cho từng dữ liệu nghiệp vụ, kể cả khi nhiều bản sao cùng tồn tại.
2. Chọn Redis làm cache, nơi lưu trạng thái tạm thời, kho dữ liệu chính hoặc thành phần truyền sự kiện theo điều kiện cụ thể.
3. Thiết lập đường ghi, đường đọc, cơ chế vô hiệu hóa cache, mức nhất quán và phạm vi chấp nhận mất dữ liệu.
4. Phân tích lỗi từng phần giữa Redis, database, worker và ứng dụng Java.
5. Thiết kế kế hoạch đối soát, khôi phục và bằng chứng rằng dữ liệu vẫn đúng sau sự cố.

## 2. Phân biệt các khái niệm dễ bị trộn lẫn

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Nguồn dữ liệu chuẩn** | Khi có xung đột, trạng thái nào được dùng làm căn cứ? | Bảng giá trong DB quan hệ có version nghiệp vụ |
| **Hệ thống ghi có thẩm quyền (system of record)** | Hệ thống nào ghi nhận và bảo toàn trạng thái nghiệp vụ cần lưu lâu dài? | DB đơn hàng được cập nhật qua transaction |
| **Bản sao (replica)** | Bản sao nhận thay đổi từ nguồn nào và trễ bao nhiêu? | Redis replica nhận dữ liệu từ primary |
| **Cache** | Dữ liệu có thể bỏ đi và tạo lại từ đâu? | Key lưu JSON mô tả sản phẩm trong Redis |
| **Projection / read model** | Dữ liệu được tính từ các sự kiện hoặc bản ghi nào? | Sorted Set xếp hạng từ các giao dịch đã xác nhận |
| **Nguồn sự kiện** | Thành phần nào lưu lịch sử thay đổi cần phát lại? | Event log bền vững hoặc Stream được quản trị theo RPO |
| **Trạng thái tạm thời** | Mất hoặc hết hạn trạng thái ảnh hưởng nghiệp vụ đến mức nào? | Token rate limit cho một cửa sổ 60 giây |
| **Bản sao lưu** | Có thể khôi phục trạng thái vào thời điểm nào? | RDB/AOF đã được kiểm tra và restore thử |

**Nguồn chuẩn là vai trò về ngữ nghĩa dữ liệu. Primary là vai trò trong topology Redis.** Redis primary có quyền tiếp nhận ghi trong một nhóm replication nhưng không mặc nhiên là nguồn dữ liệu chuẩn cho mọi key; nếu key được sao từ DB nghiệp vụ, DB có thể vẫn là nguồn chuẩn.

Cũng không thể xác định nguồn chuẩn chỉ qua câu hỏi “bản nào có timestamp mới nhất”. Đồng hồ giữa các máy có thể lệch; hai luồng cập nhật có thể chứa ngữ nghĩa khác nhau. Với số dư hoặc tồn kho, việc lấy giá trị ghi sau cùng theo thời gian nhận có thể làm mất giao dịch hợp lệ. Quyền quyết định thường dựa trên transaction, version nghiệp vụ, thứ tự sự kiện hoặc một chính sách giải quyết xung đột đã được thiết kế trước.

## 3. Nguồn dữ liệu chuẩn là một hợp đồng, không chỉ một nhãn

Để gọi một thành phần là nguồn dữ liệu chuẩn cho dữ liệu X, hãy ghi rõ:

- **Ai được ghi X?** Một service, một DB transaction, một worker hay nhiều writer?
- **Ghi được xác nhận lúc nào?** Khi Redis trả OK, khi DB commit, khi log bền vững nhận sự kiện, hay sau khi cả hai đều cập nhật?
- **Ai được phép đọc X?** Đọc trực tiếp từ chuẩn, đọc qua Redis cache, đọc từ replica hay từ projection?
- **Khi hai bản lệch, bên nào thắng?** Theo version, theo thứ tự transaction, theo event log, hay cần người vận hành xử lý?
- **Có thể tạo lại X từ đâu?** Từ bảng chính, backup, outbox, sự kiện hay không thể tái tạo?
- **Mất X có chấp nhận được không?** RPO, RTO, thời gian dữ liệu cũ được phép xuất hiện và tác động tới người dùng.
- **Chuyển quyền ghi như thế nào?** Nếu failover hay migration, có cơ chế fencing để hai bên không cùng nghĩ mình là nguồn chuẩn?

Mẫu tài liệu tối thiểu:

| Thuộc tính | Ví dụ: giá sản phẩm |
|---|---|
| Đối tượng | ProductPrice |
| Nguồn chuẩn | DB quan hệ, bảng products |
| Chủ sở hữu ghi | CatalogService |
| Ràng buộc ghi | Transaction DB, tăng version đơn điệu |
| Redis | String JSON catalog:product:42:v1; projection phục vụ đọc |
| Đường đọc | Redis hit; miss nạp từ DB |
| Cập nhật cache | Invalidation qua outbox sau DB commit |
| Mức stale | Có giới hạn được xác định riêng cho UI; bước thanh toán xác minh giá theo nguồn giao dịch |
| Khôi phục | Xóa key Redis và nạp lại từ DB |
| Đối soát | So bản ghi/version DB với các key cache được lấy mẫu |

Khi hợp đồng này được áp dụng, nhóm kỹ thuật biết lúc Redis và DB bất đồng nên sửa bản cache theo bản ghi có thẩm quyền, thay vì đoán giá trị nào mới nhất.

## 4. Các vai trò Redis có thể đảm nhận

### 4.1. Redis là cache có thể tái tạo

Đây là cách dùng phổ biến: Redis giữ một bản đọc nhanh, còn dữ liệu chuẩn nằm ở database hoặc dịch vụ khác.

~~~mermaid
flowchart LR
    W[Ứng dụng ghi] --> D[(DB gốc: nguồn chuẩn)]
    D --> E[Sự kiện thay đổi / outbox]
    E --> I[Vô hiệu hóa hoặc cập nhật cache]
    I --> R[(Redis: bản sao)]
    A[Ứng dụng đọc] --> R
    A -->|Cache miss| D
~~~

Ví dụ: thông tin sản phẩm, danh sách bài viết, cấu hình được quản trị trong DB, profile có thể tải lại. Khi Redis bị mất hết key, hệ thống có thể nạp lại dữ liệu từ nguồn chuẩn, dù cần tính toán tải tăng hoặc cache stampede.

Các hệ quả thiết kế:

- Không cho phép chỉ sửa dữ liệu trong cache rồi xem như đã đổi nghiệp vụ.
- TTL, eviction và flush cache có thể chấp nhận nếu dữ liệu gốc còn nguyên và hệ thống được chuẩn bị cho miss.
- Bản sao Redis có thể stale; phải đặt ngưỡng thời gian stale chấp nhận, đường cập nhật/invalidation và cách sửa sai lệch.
- Backup Redis có thể phục vụ tăng tốc khởi động nhưng **không thay thế backup nguồn chuẩn**.

### 4.2. Redis là kho trạng thái tạm thời có thẩm quyền

Một số trạng thái chỉ tồn tại trong Redis. Trong cửa sổ hiệu lực, Redis chính là nơi quyết định trạng thái hợp lệ; mất key có thể gây thay đổi hành vi chấp nhận được hoặc không, tùy nghiệp vụ.

Ví dụ:

- **Session** lưu ở String/Hash với TTL. Redis có thể là nguồn chuẩn của session còn hoạt động; Redis mất session thì người dùng phải đăng nhập lại.
- **Rate limiter** đếm yêu cầu trong cửa sổ thời gian. Redis quyết định còn quota ngắn hạn hay không; mất đếm có thể làm cấp lại quota hoặc gây từ chối.
- **Presence** đánh dấu user online trong thời hạn ngắn. Dữ liệu có thể tái tạo nhờ heartbeat.
- **Distributed coordination** dùng key TTL để biểu diễn khóa hoặc lease. Các client phụ thuộc phải có timeout và fencing phù hợp, bởi mất hoặc hết hạn lease có thể tạo xung đột quyền thực thi.

Không được mặc định “tạm thời” nghĩa là “không quan trọng”. Session mất hàng loạt có tác động trải nghiệm; rate limit mất đếm có thể gây lỗ hổng bảo vệ; khóa phân tán hết hạn nhưng tác vụ cũ vẫn chạy có thể phá tính đúng đắn của dữ liệu phía sau.

### 4.3. Redis là kho dữ liệu chính

Redis cũng có thể được thiết kế làm nơi giữ trạng thái ứng dụng **có thẩm quyền**: ví dụ một trò chơi thời gian thực dùng Sorted Set và Hash làm trạng thái chính, một hệ thống đếm có thể tái dựng có thời hạn, hoặc một dịch vụ có mô hình dữ liệu phù hợp Redis.

Điều này hợp lý khi đã chấp nhận và kiểm chứng:

- Ngữ nghĩa thao tác và transaction Redis đáp ứng ràng buộc nghiệp vụ.
- Chính sách RDB/AOF, replication/failover và backup/restore tương ứng với RPO/RTO.
- Kiểm soát maxmemory, eviction và TTL không vô tình xóa dữ liệu chuẩn.
- Có quy trình upgrade, migration, đối soát, ghi nhận write acknowledgement và giám sát persistence.
- Mỗi key quan trọng có chủ sở hữu, schema, version và cách giải quyết thao tác lỗi hoặc retry.

**Redis là primary của cluster hay bật AOF không tự chứng minh dữ liệu sẽ không thể mất.** Tính bền vững và mức nhất quán phải được đánh giá theo cấu hình, cách client xác nhận ghi và kịch bản failover cụ thể.

### 4.4. Redis là read model / materialized view

Ví dụ, bảng xếp hạng trong Sorted Set được tính từ sự kiện giao dịch được lưu bền ở nơi khác:

~~~redis
ZADD leaderboard:weekly 870 user:21 650 user:35 400 user:18
ZREVRANGE leaderboard:weekly 0 9 WITHSCORES
~~~

Nếu nguồn sự kiện/bảng giao dịch đầy đủ, Sorted Set có thể xóa và dựng lại. Khi sai lệch, giải pháp là so với nguồn bền và tái tính. Nếu chỉ Redis lưu score và không có dữ liệu gốc nào tạo lại được, bảng xếp hạng không còn là projection thuần túy: Redis đang giữ dữ liệu chuẩn cho phần score đó.

### 4.5. Redis Streams làm cơ chế truyền và lưu sự kiện

Streams có entry ID, thứ tự theo Stream, consumer groups và Pending Entries List (PEL). Nhưng cần phân biệt ba trường hợp:

1. **Stream là hàng đợi chuyển tiếp:** sự kiện được DB/outbox ghi nhận trước, Stream chứa bản sao để worker xử lý. Nguồn chuẩn cho nghiệp vụ vẫn là DB/outbox.
2. **Stream là nhật ký có thẩm quyền:** ứng dụng xem một event đã được chấp nhận khi nó được ghi vào Stream theo mức durability quy định. Phải tính RPO, retention, replica lag, backup, xử lý retry và tái phát.
3. **Stream chỉ là tín hiệu thay đổi:** nếu mọi trạng thái có thể dựng lại từ DB, có thể chấp nhận mất tín hiệu trong một cửa sổ và quét để bù, nhưng cần thiết kế đường đối soát.

Redis **Pub/Sub** truyền thông điệp tới subscriber hiện có mà không cung cấp một nhật ký bền vững có thể đọc lại theo kiểu Streams; không dùng Pub/Sub làm nguồn chuẩn cho sự kiện phải phục hồi sau mất kết nối.

## 5. Chọn nguồn chuẩn theo từng loại dữ liệu

Một hệ thống có nhiều nguồn chuẩn tùy đối tượng; điều quan trọng là không tạo ra hai nơi cùng tuyên bố quyền ghi cho *cùng một thực thể* mà không có giao thức hòa giải.

| Đối tượng | Nguồn chuẩn hợp lý trong một thiết kế ví dụ | Redis đảm nhận | Hệ quả nếu Redis bị mất |
|---|---|---|---|
| Giá bán tại thời điểm xác nhận đơn | DB giao dịch sản phẩm/đơn hàng | Cache String/Hash phục vụ trang xem | Có thể tải lại, nhưng tải DB tăng; phải xác nhận lại giá khi checkout |
| Tồn kho có bảo đảm không bán quá số lượng | Cơ chế đặt chỗ/transaction tồn kho có thẩm quyền | Counter hoặc projection để đọc nhanh | Không được dùng count từ cache cũ để chấp nhận đơn vượt tồn |
| Giỏ hàng đã lưu bền | DB theo user và version giỏ | Hash cache | Nạp lại DB; xử lý cập nhật đồng thời theo version |
| Session hoạt động | Có thể là Redis nếu đó là kho session chính | String/Hash TTL | Có thể phải đăng nhập lại; phải chấp nhận trước mức tác động |
| Quota API trong cửa sổ ngắn | Redis hoặc dịch vụ rate limiting chuyên dụng | String/ZSet với TTL | Xác định fail-open/fail-closed khi Redis lỗi |
| Bảng xếp hạng theo đơn hàng | Nhật ký giao dịch được xác nhận | Sorted Set projection | Tái dựng từ các giao dịch |
| Hàng đợi cập nhật thống kê | DB outbox hoặc log bền vững | Stream để phân phối, hoặc log gốc nếu đã chọn rõ | Nếu Stream là bản sao, phát lại; nếu Stream là gốc, mất dữ liệu có thể là mất sự kiện |
| Mã khuyến mãi dùng một lần | DB/transaction hoặc bộ điều phối quyền tiêu thụ có ràng buộc | Cache quyền lợi, bộ đếm phụ trợ | Không thể chấp nhận chỉ vì key cache nói “chưa dùng” |
| Token thu hồi | Nơi quản lý phiên/token có thẩm quyền, có thể là Redis nếu thiết kế cho phép | Set/String với TTL | Mất dấu thu hồi có thể gây rủi ro; cần đánh giá riêng |
| Dữ liệu có thể tải từ API bên ngoài | Dịch vụ nguồn bên ngoài | Cache ngắn hạn | Tạm mất khả năng đáp ứng nếu nguồn ngoài lỗi; cần TTL và fallback |

Bảng trên là **các lựa chọn thiết kế có điều kiện**, không phải quy tắc mọi hệ thống bắt buộc dùng PostgreSQL làm chuẩn. Chẳng hạn, trò chơi có thể chọn Redis làm kho chuẩn cho điểm số trong trận, rồi lưu kết quả cuối vào DB theo một giao thức chuyển quyền cụ thể.

## 6. Xác định đường ghi trước khi xác định đường đọc

Nguồn chuẩn thường thể hiện rõ nhất qua **đường ghi được xác nhận**.

~~~mermaid
flowchart TD
    A[Client gửi lệnh thay đổi] --> B{Ai có quyền quyết định?}
    B -->|DB giao dịch| C[Commit DB và version]
    C --> D[ACK theo hợp đồng DB]
    D --> E[Đồng bộ hoặc vô hiệu hóa Redis]
    B -->|Redis làm nguồn chính| F[Ghi Redis với điều kiện và durability đã chọn]
    F --> G[ACK theo hợp đồng Redis]
    G --> H[Backup / đồng bộ sang hệ khác nếu cần]
    B -->|Log sự kiện có thẩm quyền| I[Ghi eventId vào log]
    I --> J[ACK khi log đạt mức bảo đảm]
    J --> K[Worker cập nhật DB / projection]
~~~

Cần tránh ba nhầm lẫn:

1. **“Ghi trước vào Redis” không đồng nghĩa “Redis là nguồn chuẩn”.** Một ứng dụng write-behind có thể chấp nhận ghi ở Redis trước DB, nhưng có thể vẫn quy định log sự kiện bền là cơ sở để tái phát. Đích đến DB cuối cùng chưa đủ để trả lời dữ liệu nào có thẩm quyền trong thời gian chờ flush.
2. **“Client đã nhận HTTP 200” không chứng minh mọi bản sao đã cập nhật.** Phải ghi rõ response được phát sau mốc nào: Redis OK, DB COMMIT hay nhận event bền vững.
3. **“Ghi thành công ở hai hệ thống” không có nghĩa việc ghi có tính nguyên tử xuyên chúng.** Nếu một thành phần hỏng giữa hai bước, phải có cơ chế phát hiện và sửa.

Quy tắc thiết kế tốt là mỗi đối tượng/aggregate có **một đường ghi quyết định version hoặc thứ tự nghiệp vụ**, rồi các bản khác được cập nhật từ đường đó.

## 7. Cache-aside và read-through khi DB là nguồn chuẩn

### 7.1. Luồng đọc cơ bản

Với giá sản phẩm, DB là nguồn chuẩn nhưng hầu hết request đọc từ Redis:

~~~mermaid
sequenceDiagram
    participant U as API Java
    participant R as Redis cache
    participant D as DB chuẩn
    U->>R: GET catalog:product:42:v1
    alt Cache hit
      R-->>U: Product version 17
    else Cache miss
      R-->>U: nil
      U->>D: SELECT product 42
      D-->>U: Product version 17
      U->>R: SET cache có TTL
    end
    U-->>U: Trả dữ liệu theo freshness contract
~~~

Nếu logic này nằm trong service gọi Redis thì thường gọi là **cache-aside**. Nếu một lớp cache thống nhất chịu trách nhiệm miss/load và ứng dụng chỉ gọi API đọc, đó là **read-through**. Cả hai vẫn phải có quy tắc độ cũ.

Tính nhất quán ở đây thường là **eventual consistency**: cache có thể chậm nhìn thấy thay đổi. Ngưỡng stale thực tế phụ thuộc TTL, invalidation, khả năng worker chạy và lỗi phát sinh. Không nên cam kết “dữ liệu tối đa cũ 5 phút” nếu TTL 5 phút nhưng ứng dụng có thể liên tục gia hạn một entry cũ hoặc một writer không phát invalidation.

### 7.2. Race điền cache cũ sau khi ghi mới

Giả sử:

1. Request A miss Redis, đọc DB giá 120.000, version 17.
2. Request B cập nhật DB lên 125.000, version 18; B xóa cache.
3. A thực hiện SET giá 120.000 vào Redis sau lệnh xóa của B.
4. Các request sau đọc cache version 17 dù DB đã có version 18.

Đây là **stale fill race**; việc xóa key sau cập nhật là cần nhưng không đủ.

Biện pháp tùy mức độ bảo đảm:

- Chấp nhận cửa sổ stale được định nghĩa, kết hợp TTL hữu hạn cho dữ liệu không quá nhạy cảm.
- Sử dụng version/epoch gắn với dữ liệu và bảo đảm không cho payload có version thấp hơn ghi đè version mới hơn.
- Tổ chức loader, invalidator và writer theo cùng key/version; tránh cho request tải DB chậm ghi đè bản cache đã bị vô hiệu hóa.
- Đối với giao dịch cần quyết định chính xác, đọc lại nguồn chuẩn tại điểm xác nhận, thay vì dựa vào cache hiển thị.

**GET version rồi SET qua hai lệnh riêng** vẫn có race. Nếu cần so version và cập nhật nguyên tử phía Redis, dùng Lua/Redis Functions hoặc WATCH/MULTI/EXEC với xử lý retry và kiểm tra ràng buộc Redis Cluster.

### 7.3. Negative caching và ý nghĩa của “không tồn tại”

Khi DB không có sản phẩm 999, có thể cache một marker “không tồn tại” trong thời gian ngắn. Nhưng “không tìm thấy trong Redis” có ba nghĩa khác nhau:

- Key cache chưa được nạp.
- Key đã hết TTL/evicted.
- Nghiệp vụ thực sự không tồn tại ở DB.

Đừng coi **GET nil** là bằng chứng sản phẩm không tồn tại ở nguồn chuẩn. Dùng marker có kiểu/metadata rõ ràng, TTL tương ứng với tần suất tạo bản ghi mới và cơ chế invalidation khi có sản phẩm mới.

## 8. Write-through, write-behind và quyền xác nhận ghi

### 8.1. Write-through: DB commit nằm trong đường ghi

Một lựa chọn phổ biến khi DB là nguồn chuẩn:

~~~text
Client -> Java service -> DB transaction COMMIT
                         -> Redis cache SET/DEL
       <- ACK theo hợp đồng đã định
~~~

Nếu DB commit thành công rồi Redis timeout, DB vẫn giữ dữ liệu mới. Việc rollback transaction DB đã commit chỉ vì Redis không phản hồi không diễn ra tự động. Có thể chọn một trong các hợp đồng:

- **DB commit là mốc thành công:** trả kết quả nghiệp vụ thành công, đồng thời ghi nhận công việc sửa cache theo cơ chế bền vững.
- **Yêu cầu xử lý cả cache trước response:** phải xử lý tình huống trả lỗi dù DB đã commit và client retry; cần idempotency, tra cứu transaction và chính sách phục hồi.

Để không mất yêu cầu sửa cache khi service chết giữa DB COMMIT và gửi sự kiện, có thể ghi **transactional outbox trong cùng transaction DB**. Worker phát sự kiện invalidation/update từ outbox sau commit, retry nếu Redis không sẵn sàng. Khi đó cache cập nhật bất đồng bộ; phải ghi rõ mức độ stale cho phép.

### 8.2. Write-behind: tại thời điểm ACK ai đang có thẩm quyền?

Nếu ứng dụng HSET giá mới trong Redis, trả OK rồi worker ghi xuống DB về sau, cần định nghĩa:

- Redis payload hay **log sự kiện đủ bền** là bản xác nhận thao tác đã tiếp nhận?
- DB gốc chưa cập nhật có được trả kết quả cũ cho client không?
- Nếu worker chết sau DB COMMIT nhưng trước XACK, event xử lý lại ra sao?
- Nếu Redis primary lỗi và replica thiếu một entry đã ACK, RPO thực tế thế nào?
- Nếu queue backlog dài, có ngừng nhận ghi hay tiếp tục hứa hẹn dữ liệu đã lưu?

Một mô hình hợp lệ có thể coi **log sự kiện** là nguồn chuẩn cho thao tác được xác nhận; Redis cache và DB chỉ là hai projection ở những thời điểm khác nhau. Một mô hình khác coi Redis là nguồn chuẩn tạm thời cho tới khi flush thành công. Dù chọn cách nào, phải có **chuyển quyền và ghi dấu đã flush**. Không được đồng thời xem DB cũ là chuẩn và xác nhận ghi mới chỉ tồn tại ở Redis mà không có điều khoản nhất quán rõ ràng.

### 8.3. So sánh các phương án phổ biến

| Phương án | Mốc ACK | Nguồn chuẩn khi có xung đột | Cửa sổ rủi ro |
|---|---|---|---|
| DB write + Redis invalidate | DB COMMIT theo hợp đồng nghiệp vụ | DB | Cache cũ nếu invalidation thất bại hoặc race |
| Read-through cache trên DB | Không tạo mốc ACK ghi | DB | Stale cache, miss storm |
| Redis làm kho chính | Ghi Redis theo durability policy | Redis cho loại dữ liệu đó | Mất ghi do persistence/failover nếu cam kết cao hơn khả năng thực tế |
| Redis write-behind không có log bền | Redis nhận giá trị | Không có nguồn bền bảo đảm cho ghi chưa flush | Mất dữ liệu chưa ghi DB khi Redis lỗi |
| Durable event log + projection Redis/DB | Log xác nhận sự kiện theo chính sách | Log + quy tắc áp dụng sự kiện | Projection chậm, replay trùng hoặc sai thứ tự |

Không có một pattern tự động cung cấp strong consistency cho toàn hệ thống. Tính nhất quán là **thuộc tính của giao thức thao tác trên toàn luồng dữ liệu**.

## 9. Ví dụ Java: DB làm chuẩn, Redis làm cache

Giả sử CatalogService quản lý dữ liệu sản phẩm trong DB PostgreSQL (chỉ là ví dụ). Schema đơn giản:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    price_minor BIGINT NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ
);
~~~

Service ghi DB và outbox trong **cùng transaction**, bảo đảm một thay đổi đã commit sẽ có dấu vết invalidation để worker thử lại:

~~~java
// Giả mã có ý định minh họa giao thức, không phải mã chạy độc lập.
@Transactional
public Product updatePrice(long id, long expectedVersion, long newPriceMinor) {
    Product committed = productRepository.updateIfVersionMatches(
        id, expectedVersion, newPriceMinor
    );
    if (committed == null) {
        throw new ConcurrentModificationException("Product version changed");
    }
    outboxRepository.insert(
        UUID.randomUUID(), "Product", id, committed.version(),
        "ProductPriceChanged"
    );
    return committed;
}
~~~

Phần truy vấn cần thực hiện optimistic locking; ví dụ:

~~~sql
UPDATE products
SET price_minor = :newPriceMinor, version = version + 1
WHERE id = :id AND version = :expectedVersion
RETURNING id, name, price_minor, version;
~~~

Nếu không có dòng trả về, một writer khác đã thay đổi version hoặc id không tồn tại: client phải xử lý xung đột, không tự ghi cache theo version cũ. Cú pháp **RETURNING** là ví dụ cho PostgreSQL; DB khác có cú pháp và cơ chế tương ứng.

Worker đọc outbox sau khi COMMIT và invalidate cache:

~~~java
// Giả mã: xử lý trùng event là hợp lệ nếu delete idempotent.
public void processOutbox(OutboxEvent event) {
    String key = "catalog:product:" + event.aggregateId() + ":v1";
    redis.del(key);
    outboxRepository.markProcessed(event.eventId());
}
~~~

Đoạn worker tối giản này còn một cửa sổ lỗi: **DEL xong nhưng markProcessed chưa thành công** dẫn đến DEL lại; DEL idempotent thường xử lý được. Ngược lại, nếu đánh dấu processed trước khi DEL thì có thể mất invalidation. Cần quy trình polling/retry và giám sát tuổi outbox.

Tuy nhiên, **đến cả việc có outbox cũng chưa loại bỏ hoàn toàn stale fill race**: một loader có thể đang tải version cũ rồi SET sau DEL. Nếu nghiệp vụ yêu cầu bảo đảm mạnh hơn TTL, phải dùng cache version/fencing hoặc đọc nguồn chuẩn tại điểm giao dịch.

### 9.1. Đọc với cache có version

~~~java
// Giả mã: RedisClient, CacheCodec, Repository là các adapter do ứng dụng định nghĩa.
public Product findProduct(long id) {
    String key = "catalog:product:" + id + ":v1";
    Product cached = cache.getProduct(key);
    if (cached != null) return cached;

    Product canonical = repository.findById(id);
    if (canonical == null) {
        cache.putNotFoundWithShortTtl(key);
        return null;
    }

    // Hàm này cần thực thi quy tắc version nguyên tử và chống
    // stale fill sau invalidation nếu hợp đồng yêu cầu mức đó.
    cache.putIfAllowedByVersion(key, canonical, Duration.ofMinutes(5));
    return canonical;
}
~~~

Nếu writer ngoài ứng dụng thay đổi DB mà không phát outbox/CDC, cache sẽ stale đến khi TTL hết hoặc đối soát sửa. Do đó, xác định nguồn chuẩn phải đi cùng **kiểm kê toàn bộ đường ghi**, bao gồm script vận hành, batch job và hệ thống thứ ba.

### 9.2. Chú ý Java client và lỗi không chắc chắn

Một timeout khi gửi lệnh Redis có thể xảy ra **sau khi Redis đã thực thi lệnh nhưng trước khi Java nhận phản hồi**. Retry có thể an toàn với DEL, nhưng có thể ghi trùng với INCR, LPUSH hoặc XADD nếu không có idempotency. Một retry HTTP update cũng có thể chạy lại transaction DB nếu ứng dụng không gắn idempotency key.

Lettuce/Jedis/Spring Data Redis nên được cấu hình timeout, pool và retry theo đặc điểm lệnh. Trong Redis Cluster, cần hỗ trợ MOVED/ASK/topology refresh; trong Sentinel cần kiểm thử đổi primary. Những chi tiết client này không thay thế việc xác định rõ hệ thống nào được quyền xác nhận ghi.

## 10. Redis làm nguồn chuẩn: những ràng buộc phải thiết kế

### 10.1. Atomicity trong Redis không phải transaction xuyên hệ thống

Redis thực thi các command theo mô hình server; nhiều thao tác đơn lẻ như INCR, HSET, ZADD là nguyên tử về mặt thực thi của command trên node liên quan. MULTI/EXEC bảo đảm các lệnh trong transaction được chạy liên tiếp, không xen lệnh của client khác, nhưng **không có rollback tự động cho các lệnh đã thành công khi một lệnh lúc thực thi thất bại**.

Nếu cần kiểm tra điều kiện và cập nhật nhiều cấu trúc, Lua/Redis Functions hoặc WATCH/MULTI/EXEC có thể hỗ trợ logic nguyên tử theo phạm vi phù hợp; cần xử lý kiểu dữ liệu, lỗi và kết quả. Trong Redis Cluster, các key dùng trong thao tác đa key phải nằm cùng hash slot theo quy định của thao tác đó.

Ví dụ bộ đếm quota theo phút dùng Redis làm nguồn quyết định trong cửa sổ:

~~~redis
INCR rate:api:user:123:minute:202611291100
EXPIRE rate:api:user:123:minute:202611291100 60
~~~

Hai lệnh riêng biệt có cửa sổ lỗi: nếu INCR thành công nhưng EXPIRE không chạy, key có thể tồn tại lâu hơn thiết kế. Cần nguyên tử hóa chính sách tạo key + TTL theo script/transaction hoặc chấp nhận và xử lý rủi ro. Một lệnh EXPIRE 60 giây trong ví dụ cũng được gọi lại ở mỗi request thì TTL có thể tiếp tục được gia hạn; thông thường cần thời hạn gắn với **cửa sổ thời gian cố định**, không refresh theo mỗi lượt tăng nếu yêu cầu quota theo phút.

### 10.2. TTL và maxmemory khi Redis là nguồn chuẩn

Một key bị xóa do TTL hoặc eviction **không còn tồn tại trong nguồn chuẩn Redis**. Vì vậy:

- Key session có TTL cố ý; sự biến mất sau hạn là đúng nếu nghiệp vụ cho phép.
- Key chứa đơn hàng chưa lưu nơi khác không nên có TTL ngắn hoặc chịu eviction như cache.
- Cấu hình maxmemory và eviction policy cần tương thích vai trò key. Nếu một instance trộn cache có thể bỏ với state quan trọng, phải phân tích tác động khi hết bộ nhớ và cân nhắc tách instance/cluster hoặc chính sách quản lý bộ nhớ riêng.
- Không dùng EXPIRE cho dữ liệu cần lưu lâu dài nếu không có cơ chế lưu trữ thay thế.
- Khi restore từ backup cũ, key session/token có thể đã hết hạn hoặc tái xuất hiện trạng thái đã bị thu hồi; cần quy tắc phục hồi riêng.

### 10.3. Persistence, replication và RPO

| Cơ chế | Lợi ích | Giới hạn quan trọng |
|---|---|---|
| RDB snapshot | Phục hồi ảnh chụp logic của dữ liệu | Có thể mất ghi sau snapshot nếu không có cơ chế khác |
| AOF | Ghi lại thao tác để phục hồi theo chính sách append/fsync | Có cửa sổ mất ghi tùy cấu hình và tình huống lỗi |
| Redis replica | Tăng khả năng đọc và failover | Replication thường bất đồng bộ; replica có thể chưa nhận ghi đã được primary xác nhận |
| WAIT | Chờ một số replica báo đã nhận ghi trong phạm vi lệnh | Không biến Redis thành hệ thống nhất quán mạnh và không đồng nghĩa replica đã bền trên disk |
| Backup ngoài | Phục hồi khi lỗi vận hành hoặc hạ tầng | Cần thử restore, kiểm tra phiên bản và khoảng cách đến mốc ghi hiện tại |

Ví dụ: Redis primary xác nhận một INCR, nhưng replica chưa nhận, primary lỗi và replica được promote. Giá trị tăng vừa được ACK có thể mất. Nếu nghiệp vụ yêu cầu **RPO = 0 cho mọi lệnh đã xác nhận**, không được suy ra điều đó chỉ từ việc bật replica và AOF; phải đánh giá toàn bộ đường ACK, persistence, failover và kiến trúc bền vững.

RPO là **mức mất dữ liệu chấp nhận**; RTO là **thời gian khôi phục chấp nhận**. Cần đặt chúng riêng cho dữ liệu Redis chuẩn, cache có thể tái tạo, session và Streams. Một ứng dụng có thể chấp nhận mất 30 giây thống kê lượt xem nhưng không chấp nhận mất một cập nhật thanh toán đã xác nhận.

### 10.4. Streams không đồng nghĩa exactly-once

Khi Redis Streams nhận sự kiện, một worker có thể:

1. Đọc entry bằng XREADGROUP.
2. Ghi DB và COMMIT.
3. Chết trước XACK.
4. Sau khởi động, entry pending được xử lý lại.

Vì vậy, cần **idempotency key/eventId** được bảo vệ bằng ràng buộc tại DB hoặc logic nghiệp vụ. PEL cho biết entry chưa ACK; nó không chứng minh side effect chưa được commit. Không nên đánh dấu sự kiện đã xử lý trước khi DB commit.

Nếu Stream là nguồn chuẩn, retention/trimming phải bảo toàn phạm vi dữ liệu cần replay. **XACK chỉ đánh dấu trạng thái consumer group; không tự động xóa entry khỏi Stream**. Một chính sách trim quá sớm có thể làm mất khả năng phục hồi dù worker còn cần đọc lại dữ liệu.

## 11. Độ nhất quán khi nhiều bản sao cùng tồn tại

### 11.1. Các mức bảo đảm thường dùng

| Mức hoặc tính chất | Ý nghĩa thực tế | Ví dụ khi Redis tham gia |
|---|---|---|
| Strong consistency trong phạm vi giao thức | Đọc sau ghi theo thứ tự đã cam kết phải thấy trạng thái phù hợp | Đọc tại DB primary sau transaction; cache phải được phối hợp nếu tham gia bảo đảm |
| Read-after-write | Client vừa cập nhật thành công có thể đọc thấy kết quả của mình | Client đọc lại DB chuẩn hoặc cache có session/version được bảo đảm |
| Eventual consistency | Các bản sao có thể tạm lệch nhưng sẽ hội tụ nếu không có ghi mới và cơ chế đồng bộ hoạt động | Redis projection cập nhật qua outbox |
| Monotonic reads | Trong một chuỗi quan sát, client không thấy version lùi | Tránh chuyển từ replica mới sang replica cũ chưa bắt kịp |
| Bounded staleness | Dữ liệu có thể cũ trong một giới hạn được công bố | Cache TTL và pipeline invalidation có SLA có thể kiểm chứng |
| At-least-once delivery | Event có thể được xử lý nhiều lần; không nên mất nếu log bảo toàn điều kiện đã nhận | Stream consumer group với retry và idempotency |

Bảng chỉ mô tả ý nghĩa. Không được suy rằng dùng Redis tự đạt một mức nhất quán cụ thể: cần xét lệnh nào, instance nào, từ đâu đọc, có failover không và hệ thống có đồng bộ hay không.

### 11.2. Replica đọc chậm hơn primary

Nếu ứng dụng ghi vào Redis primary rồi đọc ngay từ replica, replica có thể chưa áp dụng ghi mới vì replication bất đồng bộ. Đây là **replica lag**, không phải lỗi parse dữ liệu.

Với dữ liệu đòi hỏi read-after-write, có thể route các lượt đọc liên quan về primary theo chính sách, hoặc dùng mốc version/offset có bảo đảm được xác minh. Tăng số replica không tự làm mất độ trễ đồng bộ.

Với Redis Cluster, primary của từng shard có quyền với các slot tương ứng. Một client đọc qua replica cần biết nó đang chấp nhận dữ liệu có thể stale. Dữ liệu cùng một aggregate nên được đặt key và hash slot có chủ đích nếu cần thao tác đa key nguyên tử.

### 11.3. Hai nguồn ghi đồng thời: split-brain ở tầng ứng dụng

Giả sử khi chuyển DB hoặc Redis sang môi trường mới, cả hai endpoint cùng được ứng dụng ghi vì một số Java instance còn giữ connection cũ. Lúc đó có thể xuất hiện hai chuỗi cập nhật khác nhau:

~~~text
DB/Redis cũ: version 40 -> 41A -> 42A
DB/Redis mới: version 40 -> 41B -> 42B
~~~

Không có quy tắc “chọn timestamp lớn nhất” nào tự bảo toàn mọi giao dịch. Phải tránh tình trạng này bằng:

- Một nguồn ghi có thẩm quyền ở mỗi epoch/chặng.
- **Fencing** để tác vụ hoặc client cũ không còn quyền ghi sau cutover.
- Drain connection pool, background worker và scheduler trước khi đổi route.
- Đối soát delta trước khi mở ghi ở nguồn mới.
- Nếu đã phân kỳ, dừng ghi và hòa giải theo transaction/event có thẩm quyền; không ghi đè dữ liệu bằng snapshot tùy tiện.

Thời điểm chuyển quyền phải có thể kiểm chứng, nhất là khi dữ liệu cũ và mới đều được người dùng nhìn thấy.

## 12. Những kịch bản xung đột cần có câu trả lời rõ ràng

### 12.1. Redis có giá 120.000, DB có giá 125.000

Nếu DB là nguồn chuẩn và update đã commit, giá 125.000 là dữ liệu cần được phản ánh trên Redis. Hệ thống phải tìm nguyên nhân: invalidation chưa phát, worker lỗi, request cũ điền lại cache hay đọc sai DB replica. Giải pháp có thể là DEL cache, version fence và kiểm lại đường ghi.

Không chọn giá 125.000 *chỉ vì nó lớn hơn*; căn cứ là **quyền sở hữu và version transaction**. Nếu DB là replica chậm còn Redis là nguồn chính cho dữ liệu đó, hướng giải quyết có thể ngược lại.

### 12.2. Redis mất toàn bộ key session sau failover

Nếu Redis được xác định là nguồn chuẩn của session và business chấp nhận mất session khi có sự cố, người dùng đăng nhập lại. Nếu chính sách bảo mật cần bảo toàn trạng thái thu hồi token, việc mất key thu hồi có thể tạo nguy cơ; phải bố trí nguồn bảo toàn khác hoặc cơ chế token không còn hợp lệ theo cách đáng tin.

Đánh giá nguồn chuẩn phải xét cả **hệ quả của trạng thái vắng mặt**, không chỉ dữ liệu có hay không.

### 12.3. Redis Stream có event, DB chưa có bản ghi tương ứng

Nếu Stream được chọn làm log chuẩn và worker ghi DB bất đồng bộ, sự chênh lệch có thể hợp lệ trong SLA flush. Nhưng nếu event đang chờ quá lâu hoặc đã bị trim trước khi commit, đó là sự cố nghiêm trọng.

Nếu DB/outbox là chuẩn, có thể phát lại event từ outbox khi Stream thiếu; kiểm tra eventId và trạng thái tiến trình. Trong cả hai trường hợp, worker phải an toàn trước retry trùng.

### 12.4. DB đã ghi xong nhưng Redis không cập nhật vì network timeout

Nếu DB là nguồn chuẩn, dữ liệu mới đã được xác nhận trong DB. Java service cần làm rõ kết quả với client: HTTP timeout không nhất thiết nghĩa là transaction chưa chạy. Idempotency key hoặc request ID cho phép xác định thao tác trước đã hoàn tất hay chưa. Outbox giúp phát lại việc cập nhật cache khi Redis trở lại.

### 12.5. Redis làm nguồn chuẩn nhưng bị eviction

Nếu Redis xóa dữ liệu quan trọng vì chính sách bộ nhớ, nguồn chuẩn thực sự đã mất thông tin. Không thể lấy lại chỉ nhờ cache miss. Cần xem RDB/AOF/backup, phục hồi phiên bản đúng, nhận diện khoảng ghi đã mất và điều chỉnh cấu hình/tách dữ liệu để không lặp lại. Điều này cho thấy chọn nguồn chuẩn là một **cam kết vận hành**.

## 13. Đối soát và kiểm toán: làm sao chứng minh nguồn chuẩn đã được tôn trọng?

Một chiến lược tốt phải xác định dữ liệu và bằng chứng có thể thu thập.

### 13.1. Đối soát theo nhóm key

| Nhóm | Cách đối soát hợp lý | Khi phát hiện lệch |
|---|---|---|
| Cache sản phẩm | So ID, version và trường nghiệp vụ với DB chuẩn; mẫu key hot và toàn bộ key critical | DEL/refresh có kiểm soát, xem lại invalidation |
| Cache giỏ hàng | So version, field/value theo user, kể cả các cập nhật đồng thời | Tái tải từ DB, cảnh báo conflict |
| Bảng xếp hạng ZSet | So member và score với kết quả tái tính từ nguồn sự kiện | Rebuild projection hoặc phát lại missing event |
| Session Redis chuẩn | Kiểm trạng thái TTL, lỗi ghi, replication, tần suất mất session | Khôi phục theo chính sách session; không tùy tiện phục hồi token đã hết hạn |
| Rate limiter Redis chuẩn | Kiểm counter, TTL, hành vi sau failover và chính sách fail-open/fail-closed | Sửa script/routing, giảm tác động abuse |
| Stream làm log chuẩn | Kiểm phạm vi entry ID, retention, consumer group và PEL, backlog, bản backup | Dừng trim hoặc ghi nếu nguy cơ mất sự kiện, phục hồi/replay |
| Cache dựa trên DB replica | Kiểm DB replica lag và mốc version khi nạp | Tránh nạp stale hoặc route đọc từ primary đúng yêu cầu |

**DBSIZE bằng nhau không chứng minh hai bản Redis có cùng dữ liệu.** Cần kiểm tập key, giá trị logic, TTL và metadata có ý nghĩa. Với Stream, XLEN bằng nhau cũng chưa chứng minh entry ID và trạng thái consumer group giống nhau.

SCAN hỗ trợ duyệt key theo từng đợt, nhưng không tạo snapshot khi có ghi đồng thời. Trong Redis Cluster phải duyệt đủ các primary/slot; chạy một lần SCAN trên một node không duyệt cả cluster. Đối soát có tính quyết định nên dùng mốc nhất quán, version hoặc cơ chế bù thay đổi có thể kiểm chứng.

### 13.2. Lưu chỉ số vận hành

Có thể theo dõi:

- Cache hit/miss, tỷ lệ cache fill thất bại, p95/p99 của lượt đọc.
- Số cache entry version cũ hoặc lệch với nguồn chuẩn, phân theo prefix.
- Outbox backlog và tuổi sự kiện chưa phát, số lần retry và tỷ lệ lỗi invalidation.
- Số lệnh ghi thành công, timeout với kết quả không chắc chắn, số idempotency conflict.
- Redis INFO persistence/replication, replica lag, failover, evicted_keys và expired_keys.
- Redis Streams consumer lag, pending entries, số event retry và khả năng replay.
- Thời gian khôi phục thực tế và điểm dữ liệu gần nhất có thể phục hồi từ backup.

Đặt cảnh báo theo **mức tác động của dữ liệu**. Một session hết hạn đúng TTL là hành vi bình thường; một key đơn hàng biến mất trước khi giao dịch được lưu có thể là lỗi cần dừng hệ thống. Chỉ số phải phân biệt hai loại.

### 13.3. Mẫu biên bản quyền sở hữu dữ liệu

~~~text
Data domain          : product-price
Authoritative source : PostgreSQL products table
Writer               : CatalogService
Write ordering       : optimistic locking, monotonically increasing version
ACK condition        : DB transaction committed
Redis role           : read cache, replaceable
Cache key            : catalog:product:{id}:v1
Invalidation         : transactional outbox + consumer
Allowed stale window : theo SLO đã thống nhất; checkout đọc nguồn chuẩn
Recovery             : invalidate and refill from DB
Owner                : Catalog team
Verification         : sample ID/version + update/failover test
~~~

Mẫu này đủ cụ thể để một đội khác hiểu phải phục hồi từ đâu khi phát hiện giá sản phẩm lệch.

## 14. Chuyển đổi vai trò Redis qua thời gian

Vai trò của Redis có thể thay đổi khi hệ thống phát triển. Ví dụ:

- Giai đoạn 1: Redis chỉ là cache, DB là nguồn chuẩn cho giỏ hàng.
- Giai đoạn 2: Redis ghi giỏ hàng trước để giảm latency, worker flush DB sau.
- Giai đoạn 3: Redis hoặc log sự kiện được chọn làm chuẩn mới cho trạng thái giỏ đang hoạt động, DB chỉ lưu ảnh chụp định kỳ.

Đây là một **migration quyền dữ liệu**, không chỉ là thay code ghi cache. Cần thiết kế rõ:

1. Thống kê toàn bộ writer, reader, key, TTL, version và luồng đồng bộ.
2. Chọn thời điểm chuẩn mới bắt đầu nhận quyền ghi và cách fencing nguồn cũ.
3. Chụp/đối soát dữ liệu tại mốc nhất quán; xử lý ghi phát sinh trong thời gian copy.
4. Thay hợp đồng ACK và đọc; cập nhật Java clients, job, consumer và runbook.
5. Theo dõi lệch, phục hồi và rollback nếu có lỗi; rollback sau khi nguồn mới đã nhận ghi phải bảo toàn các ghi đó.
6. Chỉ hủy nguồn cũ khi đã chứng minh môi trường mới bảo đảm được RPO/RTO và có backup được restore thử.

Không thể “quay lui” bằng cách đổi lại endpoint cũ nếu Redis mới đã xác nhận thêm dữ liệu mà endpoint cũ không có. Trong trường hợp ấy phải phát lại/hòa giải các ghi mới hoặc khắc phục theo hướng roll-forward.

## 15. Tình huống thực hành: Java e-commerce dùng Redis hỗn hợp

Giả sử một hệ thống bán hàng có bốn thành phần:

- **CatalogService:** lưu giá và mô tả sản phẩm trong PostgreSQL, Redis String/Hash làm cache đọc nhanh.
- **CartService:** lưu giỏ hàng chuẩn trong DB, Redis Hash tăng tốc truy vấn.
- **SessionService:** Redis String TTL là kho session chính; mất session sẽ cần đăng nhập lại.
- **AnalyticsService:** nhận sự kiện xem sản phẩm qua Redis Streams và ghi bảng tổng hợp theo batch; dữ liệu click nguồn có thể được lưu trong log khác nếu nghiệp vụ yêu cầu replay.

Các câu hỏi thiết kế:

**Trường hợp A — Cập nhật giá có race.** Một request đọc sản phẩm version 6 trong DB; request khác commit version 7 và xóa cache; request đầu mới SET version 6. Cần chỉ ra nguồn chuẩn, stale fill race, TTL và cơ chế version/fencing. Nếu checkout bắt buộc đúng giá, quyết định cuối không dùng cache version 6.

**Trường hợp B — Session mất sau failover.** Hai Redis replica không đồng bộ đầy đủ, primary gặp sự cố. Người dùng bị logout hoặc trạng thái revoke mất. Nhóm phải đặt yêu cầu RPO cho session khác với giá sản phẩm cache và mô tả cách phục hồi/thu hồi token đúng chính sách.

**Trường hợp C — Stream mất sự kiện sau ACK.** Nếu chỉ có Redis Stream, primary xác nhận XADD rồi lỗi trước khi replica nhận, có thể mất event. Nếu event là doanh thu phải giữ, cần đổi cơ chế tiếp nhận hoặc yêu cầu durability; không thể mặc nhiên coi XADD thành công là bảo đảm bền vững tuyệt đối.

**Trường hợp D — Hai API ghi giỏ theo hai đường.** WebApp cập nhật DB trước, mobile API chỉ HSET Redis, không có giao thức đồng bộ. Khi hai giá trị lệch, không có cách chọn đúng nếu chưa quy định người sở hữu ghi. Cần thống nhất một đường ghi, version và sửa API lệch.

### Bài tập phân loại

Hãy lập bảng cho các trường dữ liệu sau: mã giảm giá dùng một lần, session, sản phẩm, lượt xem, số dư ví, leaderboard và tác vụ chưa xử lý. Với mỗi loại, ghi **nguồn chuẩn, Redis role, thời điểm ACK, stale cho phép, RPO, TTL/eviction và cách khôi phục**. Sau đó mô phỏng Redis timeout sau INCR và DB commit nhưng trước Redis invalidation để xem chính sách retry có tạo ra sai lệch hoặc ghi trùng hay không.

## 16. Lỗi tư duy thường gặp

1. **“Dữ liệu nằm ở Redis nên Redis là nguồn chuẩn.”** Bản cache và bản dữ liệu chuẩn có thể cùng tồn tại; quyền ghi/khôi phục mới quyết định vai trò.
2. **“Redis primary luôn là nguồn chuẩn.”** Primary chỉ là node nhận ghi trong topology replication Redis.
3. **“Có AOF và replica nghĩa là RPO = 0.”** Cần đánh giá ACK, fsync, replication và failover cùng nhau.
4. **“Hai nơi cùng được ghi sẽ tự đồng bộ.”** Không có cơ chế giao dịch/xung đột thì sẽ phân kỳ khi lỗi.
5. **“TTL có thể dùng cho mọi key.”** TTL/eviction xóa dữ liệu; có thể đúng với cache nhưng nguy hiểm với dữ liệu chuẩn cần tồn tại lâu.
6. **“DEL cache sau DB commit luôn đủ.”** Stale fill race có thể đưa bản cũ trở lại.
7. **“Timestamp mới hơn thì dữ liệu đúng.”** Phải căn cứ version, quyền ghi và ngữ nghĩa thay đổi; timestamp có thể lệch.
8. **“Outbox làm Redis và DB luôn đồng bộ tức thì.”** Outbox bảo toàn ý định phát sự kiện khi cùng transaction DB, nhưng worker cập nhật cache vẫn bất đồng bộ.
9. **“XACK nghĩa là DB chưa từng xử lý event trùng.”** Worker có thể commit rồi chết trước XACK; idempotency cần được thực thi tại nơi có side effect.
10. **“Hỏng Redis thì cứ đọc DB.”** Nếu Redis là nguồn chuẩn cho session hoặc ghi chưa flush, DB có thể không có dữ liệu cần trả.
11. **“Rollback chỉ cần đổi endpoint.”** Sau khi nguồn mới nhận ghi, phải bảo toàn delta hoặc chọn roll-forward.
12. **“Hit rate tốt chứng minh nguồn chuẩn được tôn trọng.”** Cache có thể trả rất nhanh một giá trị đã lỗi thời.

## 17. Checklist rà soát thiết kế

- [ ] Mỗi nhóm dữ liệu có một nguồn chuẩn rõ ràng tại từng giai đoạn vận hành.
- [ ] Đã kiểm kê tất cả thành phần có thể ghi, kể cả batch, worker và script vận hành.
- [ ] Đã định nghĩa mốc ACK và dữ liệu nào có quyền thắng khi xung đột.
- [ ] Đã phân loại Redis là cache, trạng thái tạm thời, dữ liệu chính, projection hay log cho từng nhóm key.
- [ ] Đã viết mức nhất quán/staleness cần có cho các đường đọc nghiệp vụ.
- [ ] Khi DB là nguồn chuẩn, đã có invalidation/update/repair và biện pháp kiểm soát race.
- [ ] Khi Redis là nguồn chuẩn, đã đánh giá TTL, eviction, RDB/AOF, replica lag, backup và RPO/RTO.
- [ ] Những lệnh có tác dụng phụ được xử lý retry với idempotency hoặc phát hiện kết quả không chắc chắn.
- [ ] Nếu dùng Streams, đã định nghĩa event ownership, retention, XACK, PEL, retry và điều kiện replay.
- [ ] Có phép đối soát theo key/version/giá trị, cùng chỉ số cảnh báo dữ liệu sai lệch.
- [ ] Diễn tập Redis restart, failover, DB lỗi, write timeout và chuyển nguồn có fencing.
- [ ] Có tài liệu cho nhóm phát triển Java về route, pool, timeout, failover và quy trình sửa lỗi.

**Điểm cần ghi nhớ:** Nguồn dữ liệu chuẩn là quyết định về quyền xác nhận, thay đổi và khôi phục dữ liệu. Redis có thể là cache để đọc nhanh, kho trạng thái có thời hạn, nguồn chính hoặc Stream truyền sự kiện. Dù dùng vai trò nào, hệ thống chỉ nhất quán khi mọi đường ghi, đọc, retry, failover và phục hồi cùng tuân theo một hợp đồng quyền dữ liệu có thể kiểm chứng.
