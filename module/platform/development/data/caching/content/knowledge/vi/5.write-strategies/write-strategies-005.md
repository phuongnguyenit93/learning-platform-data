# Lựa chọn cập nhật giá trị hay xóa mục cache sau khi ghi

> **Chương:** Chiến lược ghi  
> **Module:** DATA_CACHING

Khi một bản ghi ở database thay đổi, bản sao của nó trong cache có thể trở nên lỗi thời ngay lập tức. Ứng dụng phải quyết định **cập nhật giá trị đã cache bằng dữ liệu mới** (*cache update*) hay **xóa mục cache để lần đọc sau tự nạp lại** (*cache invalidation/eviction chủ động*). Hai cách có cùng mục tiêu tránh trả dữ liệu cũ, nhưng khác nhau về chi phí, mức độ phức tạp, độ trễ lần đọc tiếp theo và rủi ro khi các request chạy đồng thời.

Bài học thuộc **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Trọng tâm là quyết định sau **một thao tác ghi thành công vào nguồn có thẩm quyền**, rồi liên hệ với cache key, TTL, eviction, invalidation, cache stampede, hệ thống phân tán và cách thực hiện qua Caffeine, Redis, Spring Cache. Tính đúng đắn của giao dịch phải được đặt trước việc tối ưu hit rate.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **cập nhật giá trị cache** và **xóa mục cache** sau một lần ghi dữ liệu nguồn.
2. Chọn chiến lược theo chi phí tái nạp, tần suất đọc/ghi, số key phụ thuộc và yêu cầu độ mới.
3. Giải thích vì sao thao tác cache phải xét **thời điểm transaction commit** và các cuộc đua đọc–ghi.
4. Xây dựng luồng ghi dữ liệu rồi invalidate hoặc update cache bằng Caffeine, Redis và Spring Cache.
5. Xử lý tác động đến danh sách, kết quả tìm kiếm, negative cache và cache ở nhiều instance.
6. Đo độ trễ, số lần nạp lại, tỷ lệ stale và chi phí vận hành để đánh giá chính sách.

## 2. Bài toán cụ thể: giá sản phẩm thay đổi

Giả sử dịch vụ bán hàng đang cache chi tiết sản phẩm:

~~~text
Cache key: tenant:acme:product:42
Value:     {id: 42, name: "Bàn phím", price: 159000, version: 8}
TTL:       5 phút kể từ lần ghi cache
Source:    Bảng products trong database
~~~

Lúc 10:02, nhân viên sửa giá thành `149000`. Database commit thành công và ghi nhận phiên bản `9`, nhưng cache vẫn chứa bản `8`. Một lần đọc lúc 10:03 có thể trả giá cũ nếu không có chính sách sau ghi.

Có hai lựa chọn chính:

- **Update:** thay giá trị trong cache bằng bản mới `{price: 149000, version: 9}` sau khi nguồn cập nhật thành công.
- **Invalidate:** xóa key `tenant:acme:product:42`; request đọc tiếp theo miss, lấy phiên bản mới từ database và điền lại cache.

~~~mermaid
flowchart TD
    A[Ứng dụng nhận lệnh cập nhật giá] --> B[Kiểm tra quyền và ghi database]
    B --> C{Transaction commit thành công?}
    C -->|Không| D[Trả lỗi; không công bố bản ghi mới]
    C -->|Có| E{Chính sách cho cache}
    E -->|Cập nhật| F[Đặt giá trị và TTL mới]
    E -->|Xóa| G[Invalidate mọi key liên quan]
    F --> H[Request đọc kế tiếp có thể hit bản mới]
    G --> I[Request đọc kế tiếp miss và nạp lại]
    I --> H
~~~

Sơ đồ mô tả luồng mong muốn. **Database commit và thao tác với cache thường không nằm trong một giao dịch nguyên tử chung**; giữa hai bước có cửa sổ ngắn mà cache có thể chưa đồng bộ. Phần sau sẽ giải thích cách giảm thiểu cửa sổ đó và những race condition còn lại.

## 3. Hai chiến lược khác nhau như thế nào?

### 3.1. Cập nhật cache sau ghi nguồn

Ứng dụng cập nhật database thành công, sau đó **ghi đè cache bằng giá trị mới đã xác định**. Nếu key đang tồn tại, bản cũ được thay bằng bản mới; với nhiều API `put`/`SET`, key chưa tồn tại cũng có thể **được tạo mới**.

**Ưu điểm**

- Request đọc kế tiếp có khả năng **hit ngay**, không phải trả chi phí nạp lại.
- Có lợi cho **hot key** được đọc rất thường xuyên, khi giá trị mới đã sẵn có với chi phí thấp.
- Tránh một đợt nhiều request cùng miss sau invalidation, giảm nguy cơ cache stampede.

**Hạn chế**

- Bản ghi cache có thể là một **DTO/tổng hợp** khác với dữ liệu vừa ghi; tạo lại giá trị đầy đủ có thể tốn truy vấn hoặc tính toán.
- Phải xác định đúng **mọi key liên quan**, không chỉ key chi tiết. Một giá thay đổi có thể làm sai danh sách sản phẩm, kết quả tìm kiếm hoặc báo cáo.
- Ghi đồng thời có thể khiến giá trị **cũ ghi đè mới** nếu thứ tự hoàn thành khác thứ tự commit.
- Nếu key chưa từng được đọc, việc ghi vào cache tạo **entry không cần thiết**, tiêu tốn bộ nhớ.
- `put` thường làm mới mốc TTL theo cấu hình; cần hiểu liệu việc cập nhật có nên gia hạn thời gian sống hay không.

### 3.2. Xóa mục cache sau ghi nguồn

Ứng dụng commit database trước, rồi **xóa/đánh dấu không hợp lệ** các key bị ảnh hưởng. Không cần tạo DTO mới ngay trong đường ghi. Lần đọc kế tiếp đi qua đường nạp thông thường.

**Ưu điểm**

- Đơn giản hơn khi đọc nguồn có thể dựng lại giá trị đúng.
- Không cần biết đầy đủ giá trị mới của mọi cache entry; chỉ cần biết **những key đã mất hiệu lực**.
- Không duy trì các entry lạnh vừa được cập nhật nhưng chưa ai cần đọc.
- Hợp với dữ liệu có nhiều phép biến đổi khi đọc và tần suất ghi không quá thấp.

**Hạn chế**

- Request đọc đầu tiên sau xóa bị **cache miss** và trả chi phí nạp; nếu nguồn chậm, độ trễ có thể tăng.
- Nhiều request cùng đọc key vừa bị xóa có thể tạo **cache stampede** nếu thiếu single-flight/giới hạn đồng thời.
- Vẫn cần xác định **key phụ thuộc**; xóa key chi tiết không tự động xóa danh sách hoặc kết quả tổng hợp.
- Race giữa loader cũ và thao tác xóa có thể khiến bản cũ được ghi trở lại sau invalidation.

| Tiêu chí | **Update cache** | **Invalidate cache** |
| --- | --- | --- |
| Sau khi database commit | Ghi value mới vào cache. | Xóa entry bị ảnh hưởng. |
| Lần đọc kế tiếp | Có thể hit value mới. | Miss rồi tải từ nguồn. |
| Có cần dựng value mới? | Thường **có**. | **Không** trong đường ghi. |
| Tác động lên latency của ghi | Có thêm serialize/ghi cache, có thể thêm bước dựng DTO. | Thường chỉ có lệnh xóa, nhưng chi phí vẫn phụ thuộc số key. |
| Rủi ro bộ nhớ | Có thể thêm key mới không được đọc. | Không sinh thêm entry do chính thao tác xóa. |
| Rủi ro đồng thời | Bản cập nhật cũ ghi đè bản mới. | Loader cũ điền cache sau khi bị xóa. |
| Hợp với | Key nóng, value mới đầy đủ và rẻ để tạo. | Giá trị phức tạp, đọc ít, nhiều key dẫn xuất cần làm mới. |

Không có lựa chọn luôn đúng. Đánh giá theo **mẫu truy cập thực tế** và hợp đồng về độ mới/tính đúng đắn của từng loại dữ liệu.

## 4. Ma trận ra quyết định

Hãy trả lời tuần tự cho **một nhóm key cụ thể**:

1. **Giá trị mới có sẵn không?** Lệnh ghi đã trả toàn bộ DTO mà cache cần, hay cần truy vấn/join/tính lại?
2. **Key có nóng không?** Có nhiều request đọc gần như ngay sau ghi, hay key hầu như không được dùng?
3. **Một thao tác ghi ảnh hưởng bao nhiêu key?** Chỉ key chi tiết, hay danh sách tìm kiếm, bảng xếp hạng và báo cáo?
4. **Nguồn có đắt để nạp lại không?** Một query dùng index hay một phép tổng hợp nặng?
5. **Các lần ghi có thể cạnh tranh không?** Có nhiều writer, nhiều instance, sự kiện đến không đúng thứ tự?
6. **Cửa sổ stale có được chấp nhận không?** Cần gần tức thời hay được phép cũ trong vài giây?
7. **Nếu cache không cập nhật được thì sao?** Có retry, outbox, TTL dự phòng hoặc bước đọc xác nhận tại nguồn?

| Tình huống | Xu hướng lựa chọn | Lý do |
| --- | --- | --- |
| Một key chi tiết **rất nóng**, giá trị mới đầy đủ, ít phụ thuộc | **Update** | Giảm miss và nạp lại sau ghi. |
| Dữ liệu hiếm khi được đọc lại | **Invalidate** | Tránh ghi và giữ entry vô ích. |
| Giá trị là phép tổng hợp nhiều bảng, không có kết quả mới ngay ở đường ghi | **Invalidate** hoặc refresh có kiểm soát | Không cố dựng giá trị sai/thiếu trong lúc ghi. |
| Nhiều danh sách theo bộ lọc phụ thuộc vào một bản ghi | **Invalidate các nhóm phụ thuộc**; có thể update key chi tiết | Việc patch mọi danh sách rất dễ bỏ sót hoặc sai thứ tự. |
| Nguồn nạp rất chậm, key cực nóng, có cơ chế version an toàn | **Update** hoặc refresh chủ động | Tránh tải lại bất ngờ và spike độ trễ. |
| Tồn kho/xác nhận giao dịch đòi tính đúng đắn nghiêm ngặt | **Nguồn có thẩm quyền quyết định** | Không dùng bản sao cache thay cho điều kiện cập nhật nguyên tử ở nguồn. |

**Chiến lược lai** thường hiệu quả: cập nhật **key chi tiết** khi đã có DTO mới, đồng thời invalidate **các key tổng hợp/danh sách** có phụ thuộc. Điều kiện là xác định chính xác các mối phụ thuộc và xử lý thứ tự sự kiện.

## 5. Chi phí: cập nhật ngay hay để lần đọc sau tải lại?

Gọi:

- `C_update`: chi phí tạo value mới và ghi cache ngay sau một lần ghi nguồn.
- `C_invalidate`: chi phí xóa những key liên quan.
- `p_read`: xác suất key được đọc lại trong khoảng thời gian mà bản sao còn hữu ích.
- `C_reload`: chi phí miss và nạp lại value.
- `C_risk`: chi phí/rủi ro do sai lệch dữ liệu, điều phối đồng thời hoặc lỗi cập nhật (không phải lúc nào lượng hóa được).

Một mô hình sơ bộ:

~~~text
Chi phí bổ sung sau ghi, chọn update
    ~ C_update + chi phí điều phối nhất quán

Chi phí bổ sung sau ghi, chọn invalidate
    ~ C_invalidate + p_read * C_reload
~~~

Nếu cùng key được đọc rất nhiều lần, chỉ một lượt nạp lại là đủ **khi cache được điền thành công và các lượt đọc sau hit**. Nếu nhiều request miss đồng thời, chi phí nguồn có thể cao hơn một lần nạp nếu không có single-flight. Nếu key không còn được đọc, `p_read` gần 0 và invalidate thường tránh công việc thừa.

Đây là **mô hình định hướng**, không phải công thức tài chính chính xác. Cần đo riêng CPU, I/O, độ trễ và bộ nhớ; không cộng các đại lượng khác đơn vị. Ngoài ra, đường ghi dùng update làm tăng latency của thao tác cập nhật nếu thực hiện đồng bộ, còn invalidate có thể chuyển chi phí sang request đọc sau đó.

### Ví dụ số liệu giả định

Một key được cập nhật 100 lần/giờ:

- Tạo DTO mới và ghi cache tốn 8 ms mỗi lần.
- Invalidate key tốn 1 ms.
- Nếu bị xóa và có request đọc sau đó, nạp lại tốn 40 ms.
- Chỉ 10% lần ghi có phát sinh đọc lại trước khi key trở nên lỗi thời; giả sử tối đa một lượt nạp cho mỗi lần đó.

~~~text
Update ngay:      100 * 8 ms                   = 800 ms công việc/giờ
Invalidate:       100 * 1 ms + 10 * 40 ms     = 500 ms công việc/giờ
~~~

Với giả định này, invalidate tiết kiệm công việc hơn nhưng **10 lượt đọc đầu tiên** chịu miss chậm hơn. Nếu key được đọc sau **100%** lần ghi, invalidate sẽ tốn khoảng `100 + 4.000 = 4.100 ms` và update có tiềm năng tốt hơn. Kết luận phải dựa vào workload, không chỉ số “database query đắt”.

## 6. Thứ tự ghi nguồn và cache: mốc commit rất quan trọng

Database thường là **nguồn sự thật**. Hai thao tác “commit database” và “SET/DEL cache” thường không được một giao dịch ACID chung bảo vệ. Vì vậy cần phân biệt **thứ tự lập trình** với **thứ tự dữ liệu đã commit thực sự có thể được đọc**.

### Lỗi phổ biến: invalidate trước commit

~~~text
T1: Transaction cập nhật giá từ 159000 -> 149000 nhưng CHƯA COMMIT.
T2: Ứng dụng DEL product:42 khỏi cache.
T3: Một request khác miss, đọc database và thấy giá 159000.
T4: Request đó cache lại 159000.
T5: Transaction đầu commit giá 149000.

Kết quả: cache tiếp tục giữ giá cũ.
~~~

**Thực hiện invalidation sau commit thành công** giúp tránh đúng cuộc đua này. Đừng mặc định “phương thức `@Transactional` chạy xong” đồng nghĩa mọi interceptor cache đã nhìn thấy commit; thứ tự interceptor và vị trí transaction boundary cần được xem xét trong cấu hình thật.

### Lỗi khác: cache đã update nhưng transaction rollback

~~~text
T1: Ứng dụng SET cache giá 149000.
T2: Database UPDATE thất bại và transaction rollback.
T3: Database vẫn là 159000; cache lại là 149000.
~~~

Do đó không công bố bản cache mới như dữ liệu đã xác nhận trước khi database commit. Nếu yêu cầu độ chính xác mạnh hơn một cửa sổ stale, cần thiết kế thêm giao thức nhất quán, không thể chỉ dựa vào lệnh SET hoặc DEL.

### Sau commit vẫn có khoảng không đồng bộ

~~~text
Database COMMIT thành công  ->  [khoảng trễ]  ->  Cache DEL/SET
                                   |
                           Request có thể đọc bản cũ
~~~

Nếu tiến trình dừng ngay sau commit mà trước khi cập nhật cache, thao tác đồng bộ cache có thể **bị mất**. TTL giúp chặn thời gian tồn tại tối đa trong nhiều thiết kế, nhưng không bảo đảm người dùng thấy bản mới tức thời. Khi cần đảm bảo sự kiện đồng bộ cuối cùng được phát, cân nhắc **transactional outbox, CDC hoặc luồng sự kiện bền vững** đi cùng retry và xử lý lặp an toàn.

## 7. Cache-aside: ghi database rồi xóa key

Với chiến lược cache-aside phổ biến, ứng dụng tự đọc/ghi cache, còn database giữ vai trò nguồn có thẩm quyền.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as Database
    participant K as Cache
    C->>S: PUT /products/42 (price=149000)
    S->>DB: UPDATE price; COMMIT
    DB-->>S: Đã commit version 9
    S->>K: DEL product:42
    K-->>S: Xác nhận xử lý
    S-->>C: Thành công (theo contract API)
    C->>S: GET /products/42
    S->>K: GET product:42
    K-->>S: MISS
    S->>DB: SELECT product:42
    DB-->>S: Version 9
    S->>K: SET product:42 = version 9 + TTL
    S-->>C: Giá mới
~~~

Sơ đồ lý tưởng hóa với một request; khi có cạnh tranh hoặc lỗi cache cần thêm điều phối. Thao tác **xóa không tự làm mới toàn bộ các bản sao**. Nếu thay giá cũng ảnh hưởng `category:keyboard:products`, `search:price-range` hay `homepage:popular`, phải xử lý các key này nữa.

### Khi nào có thể giữ xóa đơn giản?

- Dữ liệu nguồn đọc lại được với chi phí chấp nhận.
- Sau ghi, không nhất thiết có request đọc ngay.
- Có thể nhận diện các key liên quan.
- Lần miss sau được bảo vệ khỏi đợt thundering herd bằng single-flight, timeout, giới hạn tải.
- Chấp nhận được khoảng không đồng bộ giữa commit và xóa, hoặc đã có cơ chế bảo đảm mạnh hơn.

Nếu chỉ invalidate key chi tiết mà bỏ qua query cache thì người dùng có thể nhận **hai phiên bản mâu thuẫn**: xem sản phẩm thấy giá mới, mở danh sách lại thấy giá cũ.

## 8. Update cache: ghi nguồn rồi đặt value mới

Nếu đã có **bản mới hoàn chỉnh** ngay sau commit, ứng dụng có thể ghi nó vào cache:

~~~text
PUT /products/42 (price=149000)
  -> Database UPDATE và COMMIT thành công -> version 9
  -> Tạo ProductDetails DTO version 9
  -> Cache SET product:42 = DTO version 9, TTL 300s
  -> GET /products/42 tiếp theo có thể HIT version 9
~~~

**Trường hợp phù hợp:** cập nhật một cấu hình nhỏ được nhiều request đọc chung, sau commit đã có tất cả trường của value và việc serialize/ghi cache rẻ hơn tái truy vấn nguồn.

**Thận trọng:** một lệnh cập nhật có thể trả về chỉ vài trường, ví dụ `UPDATE products SET price = ...`. Nếu cache lưu cả danh mục, tồn kho và khuyến mãi, không được ghép một value mới bằng **các trường cũ không chắc còn đúng**. Hãy lấy DTO đầy đủ sau commit hoặc invalidate để lần đọc sau dựng lại.

### Cập nhật giá trị có thể làm mới TTL

Với Redis, `SET key newValue EX 300` thường đặt lại thời hạn còn 300 giây. Với Caffeine, `cache.put` làm thay đổi thời điểm ghi để áp dụng `expireAfterWrite`. Điều này tốt nếu bản mới thật sự có đủ độ mới; nhưng nếu chỉ patch một phần value mà không cập nhật mọi dữ liệu phụ thuộc, TTL có thể kéo dài thời gian tồn tại của các trường cũ.

Đừng coi `put` là một thao tác chỉnh sửa không ảnh hưởng vòng đời. Xác định chính sách TTL dựa trên bản chất dữ liệu và các thành phần của value.

## 9. Caffeine: cập nhật hoặc invalidate cache cục bộ

**Caffeine** là cache trong bộ nhớ của một tiến trình JVM. Có thể thay value hoặc xóa entry:

~~~java
Cache<String, ProductDto> details = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

String key = "tenant:acme:product:42";

// Sau khi database commit và đã có DTO đầy đủ:
details.put(key, updatedProduct);  // Chiến lược update

// Hoặc sau khi commit, chọn xóa:
details.invalidate(key);           // Chiến lược invalidation
~~~

Trong ví dụ, hai câu lệnh cuối là **hai phương án thay thế**, không phải hai bước liên tiếp. `updatedProduct` được giả định là value mới đáng tin cậy, không-null và tương ứng với key. Caffeine không lưu giá trị null trực tiếp; muốn cache not found phải có sentinel không-null với TTL phù hợp.

### Giới hạn khi chạy nhiều instance

Nếu có ba instance Spring Boot dùng Caffeine:

~~~text
Instance A: cache product:42 version 8
Instance B: cache product:42 version 8
Instance C: cache product:42 version 8

UPDATE đi qua instance A
  -> A gọi invalidate("product:42")
  -> B và C vẫn có version 8 nếu không có cơ chế đồng bộ
~~~

Vì thế `invalidate` hoặc `put` của Caffeine **chỉ tác động cache cục bộ**. Nếu sử dụng near-cache nhiều instance, có thể phát sự kiện invalidation/update qua message bus hoặc dùng Redis làm cache chia sẻ; khi đó phải xử lý sự kiện trễ, lặp hoặc sai thứ tự. Không chỉ chọn Caffeine vì nhanh mà bỏ qua yêu cầu nhất quán giữa các node.

## 10. Redis: DEL hoặc SET với TTL

Redis cho phép các instance cùng thao tác một kho cache:

~~~redis
# Giả sử DB đã commit phiên bản mới.

# Phương án A: xóa key, để lần đọc sau tự nạp lại.
DEL tenant:acme:product:42

# Phương án B: ghi đè dữ liệu phiên bản mới đã xác nhận.
SET tenant:acme:product:42 '{"id":42,"price":149000,"version":9}' EX 300
~~~

Hai lệnh trên diễn đạt **lựa chọn khác nhau**. `SET ... EX 300` đặt giá trị cùng TTL trong một lệnh Redis. `DEL` xóa key nếu có, không bắt buộc key phải tồn tại. Không được dùng cả `DEL` và `SET` vô điều kiện mà không xác định mục tiêu.

### Redis dùng chung không có nghĩa cập nhật nguồn và cache là nguyên tử

Database và Redis là hai hệ thống khác nhau: database commit thành công không có nghĩa `DEL` hoặc `SET` sẽ chắc chắn thực hiện. Dùng Redis `MULTI/EXEC` chỉ nhóm **các lệnh trong Redis**, không bao gồm transaction của database. Nếu thao tác cache lỗi, cần cơ chế retry/reconciliation và giới hạn TTL theo yêu cầu nghiệp vụ.

### Khi nhiều người cùng ghi

~~~text
Writer A: DB commit version 9; chuẩn bị SET cache version 9.
Writer B: DB commit version 10; SET cache version 10.
Writer A: do chậm mạng, SET cache version 9 sau B.

Cache lại thành version 9, dù DB đã là version 10.
~~~

Một thao tác Redis `SET` là nguyên tử đối với **chính lệnh đó**, nhưng không bảo đảm **thứ tự version** giữa nhiều writer. Với dữ liệu cần ngăn ghi lùi, cân nhắc compare-and-set theo version/generation tại Redis qua script hoặc giao thức tương đương; chỉ chấp nhận cập nhật có version không cũ hơn entry đang giữ. Đồng thời phải giải quyết tình huống **key đã hết hạn hoặc bị xóa**: chỉ so với version hiện có chưa đủ để biết version mới nhất ở nguồn nếu key trống. Cơ chế fencing/generation, outbox có thứ tự hoặc invalidate theo thiết kế thích hợp giúp giảm rủi ro.

## 11. Spring Cache: @CachePut hay @CacheEvict?

Spring Cache là lớp trừu tượng. Các annotation biểu đạt ý định; TTL/eviction/đồng bộ thực sự phụ thuộc `CacheManager` và provider (Caffeine, Redis...). Hai annotation thường dùng:

- `@CachePut`: **luôn thực thi phương thức**, rồi lưu **kết quả trả về** vào cache theo key.
- `@CacheEvict`: xóa key theo cấu hình; với mặc định `beforeInvocation = false`, xử lý xóa sau khi phương thức trả về thành công.

Ví dụ biểu đạt ý tưởng:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto getProduct(Long id) {
        return repository.findDetail(id);
    }

    // Phương án UPDATE: phương thức phải trả về DTO MỚI đầy đủ.
    @CachePut(cacheNames = "productDetails", key = "#p0")
    public ProductDto updatePriceAndPut(Long id, BigDecimal price) {
        return repository.updatePriceAndReturnDetail(id, price);
    }

    // Phương án INVALIDATE: không cần tạo DTO trong đường ghi.
    @CacheEvict(cacheNames = "productDetails", key = "#p0")
    public void updatePriceAndEvict(Long id, BigDecimal price) {
        repository.updatePrice(id, price);
    }
}
~~~

Hai phương thức cập nhật là **phương án để so sánh**, không được gọi liên tiếp trên cùng request. Mã giả định repository có khả năng ghi dữ liệu hợp lệ. Trong thực tế, **cần gắn thao tác cache với commit database**, đặc biệt nếu có `@Transactional` hoặc transaction được quản lý ở tầng ngoài: annotation `@CachePut`/`@CacheEvict` **không tự bảo đảm** cache chỉ thay đổi sau khi transaction bên ngoài đã commit. Với nhiều cache phụ thuộc, xóa một key chi tiết chưa đủ.

Một lưu ý khác của Spring mặc định dùng proxy: lời gọi một phương thức cache từ **chính cùng object** có thể bỏ qua proxy, khiến annotation không chạy. Cần đi qua bean/proxy phù hợp hoặc đặt điều phối cache ở thành phần riêng.

### Một cách phối hợp invalidation sau commit

Với Spring transaction và event nội bộ, có thể phát sự kiện trong phương thức ghi và xử lý ở pha `AFTER_COMMIT`:

~~~java
public record ProductChanged(String tenantId, Long productId) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void updatePrice(String tenantId, Long id, BigDecimal price) {
        repository.updatePrice(tenantId, id, price);
        publisher.publishEvent(new ProductChanged(tenantId, id));
    }
}

@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    public ProductCacheListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Cache productDetails is not configured");
        }
        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);
    }
}
~~~

Ví dụ giả định Spring đã bật quản lý transaction, phương thức được gọi qua Spring proxy và listener hoạt động trong cùng ứng dụng. `@TransactionalEventListener(AFTER_COMMIT)` giúp tránh xóa cache khi transaction rollback. **Đây chưa phải bảo đảm giao hàng bền vững**: nếu tiến trình sập sau commit trước khi listener xử lý, hoặc cache evict lỗi, sự kiện có thể mất. Muốn đảm bảo eventual convergence qua sự cố tiến trình, cần outbox/event bền vững, retry có idempotency và quan sát lỗi.

Với sự kiện cập nhật cache theo version, còn phải kiểm tra **đúng thứ tự**; không mặc định các event được nhận theo thứ tự commit trên mọi consumer.

## 12. Key phụ thuộc: vấn đề khó hơn cập nhật một entry

Một sản phẩm có thể xuất hiện trong nhiều cache:

~~~text
tenant:acme:product:42
tenant:acme:category:keyboards:page:1
tenant:acme:search:q=mechanical:sort=price
tenant:acme:promotions:featured
tenant:acme:dashboard:inventory-summary
~~~

Khi giá sản phẩm thay đổi:

- **Chi tiết sản phẩm** có thể được update nếu DTO đầy đủ đã sẵn có.
- **Danh sách có sắp xếp theo giá** có thể đổi **thứ tự** hoặc thành viên, nên patch một trường giá trong bản cache thường **chưa đủ**.
- **Kết quả tìm kiếm theo khoảng giá** có thể cần **thêm/bớt** phần tử, không chỉ sửa value.
- **Tổng hợp** như doanh thu, lượng tồn, chương trình khuyến mãi có nguồn phụ thuộc riêng; phải xác định cái gì thật sự bị ảnh hưởng.

### Ba cách quản lý key dẫn xuất

1. **Danh sách phụ thuộc có thể xác định:** ghi nhận mapping loại thay đổi → nhóm cache/key cần evict.
2. **Namespace/generation theo nhóm:** thay một version logic để lần đọc mới dùng key phiên bản khác; cần xử lý dọn key cũ và bộ nhớ.
3. **TTL ngắn cho dữ liệu khó invalidate chính xác:** chấp nhận độ cũ có giới hạn, kết hợp làm mới chủ động nếu cần.

Không xóa bằng pattern quét toàn bộ Redis một cách tùy tiện trên đường request ghi; thao tác diện rộng có thể tốn tài nguyên và ảnh hưởng key không liên quan. Thiết kế key/phụ thuộc ngay từ đầu giúp invalidation có phạm vi rõ.

### Kết quả rỗng và negative cache cũng phụ thuộc vào ghi

Nếu trước đó `product:900` được negative cache là `ABSENT` rồi sản phẩm được tạo mới, **phải invalidate hoặc update entry phủ định** để không tiếp tục trả 404 trong TTL. Tương tự, danh sách rỗng `[]` có thể trở thành danh sách có phần tử sau thao tác thêm mới. Đừng chỉ tìm những key đang chứa DTO hữu hình.

## 13. Race condition đọc–ghi và giới hạn của invalidation

Ngay cả khi xóa cache **sau commit**, vẫn có thể xảy ra **stale repopulation**:

~~~text
T1  Request đọc A miss, bắt đầu tải product:42 version 8 (chậm).
T2  Request ghi B commit product:42 version 9.
T3  B xóa cache product:42.
T4  A hoàn thành lần tải cũ và SET product:42 version 8.
T5  Request C hit cache version 8.
~~~

Lệnh `DEL` ở T3 không thể xóa một giá trị sẽ được ghi ở **T4**. Đây là cuộc đua khác với lỗi “xóa trước commit”. Biện pháp phù hợp tùy yêu cầu:

- **Chấp nhận stale có giới hạn:** TTL, giám sát và đường đọc xác nhận ở bước nghiệp vụ quan trọng.
- **Generation/token:** mỗi lần thay đổi dữ liệu làm tăng generation; loader chỉ được công bố giá trị nếu generation đọc trước khi tải vẫn hợp lệ. Cần thao tác kiểm tra/ghi nguyên tử trong phạm vi lưu trữ tương ứng.
- **Version check:** nạp giá trị có version, chỉ nhận bản không cũ hơn version đã biết; phải xử lý cả trường hợp key trống.
- **Điều phối read–write theo key:** tuần tự hóa load với update nếu phạm vi/cường độ tải cho phép, nhưng đồng bộ cục bộ không bảo vệ nhiều instance.
- **Invalidation lặp hoặc trì hoãn có kiểm soát:** có thể giảm cửa sổ stale trong một số hệ thống, nhưng không phải bảo đảm tuyệt đối nếu thiếu giao thức nhất quán.

Tăng hit rate bằng update cache không loại bỏ race: hai writer cập nhật cache theo thứ tự mạng khác thứ tự commit có thể tạo **stale overwrite**. TTL không tự sửa ngay giá trị sai trước khi hết hạn.

## 14. Phối hợp với cache stampede, TTL và eviction

Xóa một **hot key** vừa commit làm key đó miss. Khi 1.000 request cùng đến trước khi loader đầu tiên ghi kết quả, chúng có thể cùng tải database nếu không phối hợp.

| Kỹ thuật | Mục tiêu |
| --- | --- |
| **Single-flight theo key** | Nhiều request miss đồng thời chia sẻ một tác vụ nạp. |
| **Concurrency limit / backpressure** | Chặn quá nhiều key khác nhau cùng nạp gây nghẽn nguồn. |
| **TTL jitter** | Hạn chế nhiều entry hết hạn đồng loạt. |
| **Refresh chủ động** | Nạp sớm hoặc phân tán tải khi nghiệp vụ cho phép. |
| **Stale fallback có giới hạn** | Giảm tác động nếu nguồn chậm/lỗi, chỉ dùng khi độ mới cho phép. |
| **Update key nóng** | Giảm một lần miss sau ghi, nếu value mới đầy đủ và được công bố đúng thứ tự. |

Phải phân biệt `eviction` do áp lực dung lượng, `expiration` do TTL và `invalidation` do thay đổi nghiệp vụ. Cả ba có thể khiến request đọc tiếp theo miss, nhưng **không có nghĩa dữ liệu nguồn không tồn tại**.

Với Caffeine, `maximumSize` có thể khiến key mới cập nhật bị loại sớm nếu cache chịu áp lực. Với Redis, `maxmemory` và `maxmemory-policy` quyết định phản ứng khi bộ nhớ đầy. Vì vậy, một `SET` thành công không có nghĩa entry chắc chắn sống trọn TTL.

## 15. Khi thao tác cache sau commit thất bại

Giả sử database đã commit giá mới, nhưng Redis đang timeout:

~~~text
Database: version 9 đã được lưu thành công.
Redis DEL/SET: timeout; không biết chắc cache đã đổi hay chưa.
~~~

Không thể rollback dữ liệu database bằng cách trả lỗi từ cache một cách máy móc nếu transaction đã commit. Cần định nghĩa rõ contract của API và chiến lược phục hồi:

1. **Phân loại lỗi:** database write failure khác cache synchronization failure. Ghi log/metric riêng, không báo “chưa ghi” nếu DB đã commit.
2. **Retry có kiểm soát:** hạn chế thời gian, có backoff và bảo đảm thao tác idempotent; tránh bão retry.
3. **Đảm bảo đồng bộ cuối cùng:** với yêu cầu cao, lưu sự kiện vào outbox **cùng transaction database**, consumer thực hiện invalidate/update, retry khi cache phục hồi.
4. **TTL dự phòng:** hạn chế tuổi tối đa của bản sai trong thiết kế cho phép stale hữu hạn.
5. **Bước quyết định nghiệp vụ quan trọng:** đọc/ghi tại nguồn có thẩm quyền thay vì tin bản cache có thể chưa đồng bộ.

**Invalidation thường dễ retry idempotent hơn update theo payload cũ:** `DEL key` lặp lại thường không gây dữ liệu sai do chính lệnh xóa. Nhưng một sự kiện `DEL` đến trễ **sau khi key đã được nạp bản mới** có thể làm tăng miss không cần thiết. Với sự kiện update, thứ tự và version lại quan trọng hơn: gửi bản cũ tới trễ có thể ghi lùi cache. Thiết kế theo tác động thực tế, không mặc định retry nào cũng vô hại.

## 16. Đo hiệu quả và phát hiện dữ liệu cũ

Trước khi chọn một chính sách lâu dài, hãy đo trên nhóm key và lưu lượng tương đương:

| Chỉ số | Điều cần hiểu |
| --- | --- |
| **Write QPS, read QPS theo nhóm key** | Key được đọc lại bao nhiêu lần sau khi ghi? |
| **Cache hit/miss theo endpoint** | Update có giảm miss thật không? Invalidate có tạo spike miss không? |
| **Source load count / load latency** | Bao nhiêu truy vấn nạp lại do xóa cache? |
| **Cache SET/DEL latency, error rate** | Chi phí và độ tin cậy của thao tác sau commit. |
| **p50/p95/p99 độ trễ đọc và ghi** | Chi phí đặt ở đường ghi hay chuyển sang đường đọc? |
| **Stale hit / version mismatch (nếu đo được)** | Cache có trả version cũ so với nguồn không? |
| **Invalidation lag / outbox retry backlog** | Mất bao lâu từ commit tới lúc cache đồng bộ? |
| **Eviction count, memory, key cardinality** | Update có sinh entry lạnh và đẩy mất entry nóng không? |
| **Stampede/coalescing metrics** | Bao nhiêu follower dùng chung tác vụ nạp sau invalidation? |

Ví dụ đo bằng version:

~~~text
DB version:     32
Cache version:  31
Sau commit:     180 ms sau cache mới bị invalidate
Số stale hit:   12 request trong khoảng trễ (đo giả định)
~~~

Không nhất thiết phải đọc DB để đối chiếu **mỗi request** vì điều đó triệt tiêu lợi ích cache; có thể kiểm tra mẫu, telemetry bất đồng bộ hoặc dùng version do luồng ghi phát ra. Quan sát stale phải cân nhắc nguồn dữ liệu có thẩm quyền, thời điểm commit và clock skew. Không ghi key chứa thông tin nhạy cảm hoặc từng ID vô hạn vào metric label.

**Một báo cáo trước/sau tốt** không chỉ nói hit rate tăng, mà nêu thay đổi ở read p95/p99, write p95/p99, số lượt truy vấn nguồn, cache memory, tần suất lỗi, độ trễ invalidation và vi phạm giới hạn độ mới.

## 17. Ba tình huống ra quyết định

### Tình huống A: Cập nhật cấu hình dùng chung

Một cấu hình feature flag nhỏ được đọc hàng chục nghìn lần/phút, nhưng chỉ đổi vài lần/ngày. Dữ liệu mới sau ghi có thể tạo ngay thành một object nhỏ, và có khả năng nhiều request sẽ đọc ngay sau thay đổi.

**Gợi ý lựa chọn:** update cache sau commit có lợi để tránh đợt miss trên hot key. Tuy nhiên, nếu có nhiều instance Caffeine, phải thiết kế thông báo thay đổi đến mọi instance hoặc sử dụng cache dùng chung. Với flag kiểm soát bảo mật, xác định riêng yêu cầu nhất quán; không cho phép bản cũ quá giới hạn nghiệp vụ.

### Tình huống B: Giá sản phẩm và danh sách tìm kiếm

Giá sản phẩm đổi thường xuyên; key chi tiết nóng nhưng còn cache danh sách lọc theo mức giá và sắp xếp tăng dần. Sau ghi, ứng dụng có DTO chi tiết mới đầy đủ nhưng không biết ngay tất cả danh sách mà sản phẩm tham gia.

**Gợi ý lựa chọn:** update key chi tiết có điều kiện version; invalidate các nhóm danh sách phụ thuộc hoặc thiết kế index/generation cho kết quả tìm kiếm. Chỉ sửa thuộc tính giá trong một JSON danh sách có thể vẫn sai thứ tự và sai membership.

### Tình huống C: Báo cáo tổng hợp đắt nhưng hiếm khi đọc

Báo cáo tài chính theo tháng mất 2 giây để tính lại; dữ liệu được ghi cập nhật nhiều lần nhưng người dùng chỉ mở báo cáo vài lần/ngày. Tạo báo cáo mới sau **mọi** thay đổi giao dịch gây nhiều phép tính vô ích.

**Gợi ý lựa chọn:** invalidate key báo cáo theo thay đổi và chỉ nạp lại khi cần; nếu nhiều người mở đồng thời, dùng single-flight để giảm tải. Khi yêu cầu độ mới nghiêm ngặt, bảo đảm query tính lại nhìn thấy dữ liệu đã commit.

## 18. Kiểm thử những đường đi dễ sai

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Database commit thành công rồi invalidate | Key cũ bị xóa; đọc tiếp theo có thể nạp bản mới. |
| Database rollback | Không công bố cache value tương ứng với transaction thất bại. |
| Update cache với DTO đầy đủ | Đọc tiếp theo nhận đúng version mới mà không cần load lại. |
| Update cache với DTO thiếu trường | Được phát hiện hoặc từ chối; không ghép bản nửa cũ nửa mới. |
| Hai writer commit liên tiếp nhưng SET đến sai thứ tự | Không để version cũ ghi đè mới nếu contract yêu cầu. |
| Loader đọc bản cũ trước khi writer invalidate | Không tái đưa bản cũ vào cache trái với chính sách consistency. |
| Thêm sản phẩm có negative cache `ABSENT` | Xóa/cập nhật negative entry; không trả 404 quá giới hạn. |
| Giá đổi làm thay đổi danh sách lọc/sort | Key danh sách bị invalidation/cập nhật toàn vẹn. |
| Redis timeout sau DB commit | Lỗi đồng bộ được ghi nhận và có retry/reconciliation. |
| Một instance Caffeine evict, instance khác đang giữ entry | Phạm vi invalidation được đánh giá rõ; tránh stale kéo dài ngoài hạn. |
| Nhiều request đọc ngay sau DEL hot key | Single-flight/giới hạn tải giữ nguồn trong ngưỡng. |
| Cache gần đầy bộ nhớ | Update không gây eviction bất thường vượt ngân sách. |

Khi thử concurrency, dùng các barrier/latch để sắp xếp chính xác thời điểm **load bắt đầu, commit, invalidate và ghi cache**, rồi kiểm tra version cuối cùng. Test tuần tự thông thường không bắt được race xảy ra giữa các thao tác.

## 19. Bài tập tự đánh giá

**Câu 1.** Một key được update mỗi phút, nhưng chỉ được đọc một lần/ngày. Vì sao invalidate có thể phù hợp hơn update?

*Gợi ý:* Update sẽ liên tục tạo/ghi value khó được tái sử dụng, chiếm bộ nhớ và chi phí đường ghi; invalidate chỉ nạp khi cần.

**Câu 2.** Database commit price = 149000 nhưng cache `SET` tới trễ sau một writer khác đã commit price = 139000. Tại sao `SET` là lệnh nguyên tử vẫn không đủ?

*Gợi ý:* Tính nguyên tử của từng lệnh không bảo đảm thứ tự version giữa nhiều giao dịch; cần version/generation hoặc giao thức sự kiện có thứ tự.

**Câu 3.** Một phương thức `@Transactional` dùng `@CacheEvict` có chắc xóa cache sau commit không?

*Gợi ý:* Không mặc định. Phải xét transaction boundary, interceptor và provider; cân nhắc `AFTER_COMMIT` hoặc cơ chế transaction-aware/outbox phù hợp.

**Câu 4.** Khi xóa `product:42`, liệu `search:category:keyboards` tự động hết hiệu lực?

*Gợi ý:* Không. Cache không tự biết quan hệ phụ thuộc nghiệp vụ; cần invalidation thêm, generation hoặc TTL theo độ mới cho phép.

**Câu 5.** Với hot key, vì sao invalidate sau ghi có thể làm database quá tải dù thao tác DEL rất nhanh?

*Gợi ý:* Nhiều request đọc cùng key trước khi lần nạp đầu hoàn thành; cần gộp tải theo key, giới hạn đồng thời hoặc refresh có kiểm soát.

**Câu 6.** Sau khi DB commit, Redis không phản hồi DEL. Có thể báo dữ liệu chưa được cập nhật không?

*Gợi ý:* Không được khẳng định như vậy: DB đã commit. Cần phân biệt lỗi cache, cách báo kết quả API và cơ chế retry/outbox/TTL tùy mức đảm bảo.

## Tổng kết

Chọn **update cache** khi giá trị mới **đầy đủ, đáng tin cậy, rẻ để ghi** và key có khả năng được đọc ngay; chọn **invalidate** khi dữ liệu phức tạp, ít đọc, có nhiều key phụ thuộc hoặc muốn tránh làm việc thừa trên đường ghi. Cách lai có thể update cache chi tiết và xóa cache danh sách/tổng hợp. Với mọi cách, **thời điểm commit, race đọc–ghi, đồng bộ nhiều instance và lỗi sau commit** mới quyết định dữ liệu có đúng và mới hay không. Caffeine, Redis và Spring Cache cung cấp các thao tác `put`/`SET`/`DEL`/`invalidate`/`@CachePut`/`@CacheEvict`, nhưng không tự giải quyết giao dịch giữa nguồn và cache. Hãy chọn chính sách bằng dữ liệu đọc/ghi thực tế rồi đo **hit rate, miss sau ghi, tải nguồn, p95/p99, dung lượng và độ trễ stale** để xác nhận hiệu quả vận hành.
