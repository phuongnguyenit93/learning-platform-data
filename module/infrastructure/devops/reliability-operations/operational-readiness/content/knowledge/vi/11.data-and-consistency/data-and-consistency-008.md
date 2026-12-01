# Kiểm chứng hành vi khi bộ nhớ đệm mất dữ liệu hoặc không khả dụng

Bộ nhớ đệm (cache) giúp giảm độ trễ và tải lên hệ thống dữ liệu chính, nhưng nó cũng tạo ra một đường phụ thuộc trong kiến trúc. Khi cache bị mất dữ liệu, khởi động lại, phân vùng mạng hoặc không thể truy cập, dịch vụ có thể đột ngột gửi toàn bộ request về database hay API gốc. Nếu không có giới hạn, một sự cố cache nhỏ có thể tạo cache stampede, làm cạn connection pool và khiến cả nguồn dữ liệu chính ngừng phục vụ. Ngược lại, nếu ứng dụng phụ thuộc cache như nơi lưu dữ liệu duy nhất mà không có cơ chế phục hồi, mất cache có thể trở thành mất dữ liệu nghiệp vụ.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, cần chứng minh rõ cache đang giữ loại dữ liệu nào, dữ liệu đó có thể tái tạo từ đâu, độ cũ nào được chấp nhận, ứng dụng phải hành xử ra sao khi cache mất dữ liệu hoặc không kết nối được, và cách phục hồi mà không gây quá tải nguồn dữ liệu. ORR phải xác minh hành vi thực tế qua thử nghiệm, metric, cảnh báo và runbook. Một cấu hình cache có TTL hoặc một cụm có nhiều node chưa đủ để chứng minh dịch vụ sẵn sàng.

## 1. Xác định vai trò của cache và chủ sở hữu dữ liệu

Trước khi đánh giá failure mode, cần phân biệt cache đang giữ dữ liệu có thể tái tạo hay đang tham gia lưu trữ dữ liệu có giá trị gốc. Quyết định này ảnh hưởng trực tiếp đến cách xử lý khi cache mất dữ liệu.

### Cache như một bản sao có thể tái tạo

Trong mô hình phổ biến, database hoặc hệ thống dữ liệu chính là nguồn có thẩm quyền (source of truth), còn cache chỉ giữ bản sao để đọc nhanh. Nếu cache mất toàn bộ dữ liệu, ứng dụng có thể nạp lại từ nguồn chính. Tuy nhiên, việc nạp lại cần giới hạn tốc độ, xử lý cache miss đồng thời và bảo vệ nguồn chính.

Ví dụ: Catalog API lưu thông tin tên, mô tả và hình ảnh sản phẩm trong Redis. Dữ liệu gốc nằm trong product database. Khi Redis mất dữ liệu, ứng dụng có thể đọc từ database rồi nạp lại cache. Đây là trường hợp cache có thể được làm nóng lại từ nguồn có thẩm quyền.

### Cache có thể chứa dữ liệu chưa được lưu bền vững

Một số hệ thống dùng cache hoặc in-memory store làm nơi nhận ghi tạm thời, giữ session, queue, idempotency record, trạng thái workflow hoặc dữ liệu được cập nhật bất đồng bộ về database. Khi đó, mất cache có thể làm mất thông tin chưa được lưu ở nơi khác.

Ví dụ: ứng dụng dùng Redis để lưu session hoặc giữ job đã nhận nhưng chưa được ghi vào queue bền vững. Nếu Redis bị flush hoặc mất toàn bộ node trước khi dữ liệu được chuyển sang nơi lưu bền vững, ứng dụng có thể mất phiên hoặc mất công việc. Không thể gọi dữ liệu này là “cache có thể bỏ đi” nếu chưa có bản sao hoặc cơ chế tái tạo.

### Bảng phân loại dữ liệu cache

| Loại dữ liệu | Nguồn có thẩm quyền | Hậu quả khi mất cache | Hành vi cần xác định |
|---|---|---|---|
| Nội dung catalog, metadata | Database hoặc content store | Tăng độ trễ và tải đọc | Nạp lại có giới hạn, chấp nhận stale theo chính sách |
| Kết quả truy vấn tổng hợp | Database hoặc dịch vụ tính toán | Tăng tải tính toán | Tính lại, giới hạn concurrency và có thể dùng kết quả cũ trong thời gian cho phép |
| Session người dùng | Identity/session store hoặc cơ chế xác thực khác | Người dùng bị đăng xuất hoặc mất phiên | Yêu cầu xác thực lại, không tạo phiên giả |
| Permission/authorization cache | Identity hoặc policy service | Có thể cấp quyền sai nếu dùng dữ liệu cũ | Định nghĩa TTL, revoke behavior và fail-closed khi không thể xác minh |
| Idempotency record | Database hoặc kho lưu bền vững | Có thể xử lý giao dịch trùng | Phục hồi từ nguồn bền vững; không dựa vào cache duy nhất cho bảo đảm chống trùng |
| Job hoặc message đang chờ | Durable queue hoặc database outbox | Mất công việc nếu chưa lưu bền vững | Chỉ xác nhận nhận việc sau khi ghi bền vững |
| Rate-limit counter | Bộ đếm phân tán hoặc chính sách gateway | Giới hạn có thể bị reset hoặc nới lỏng | Chọn fail-safe, quota dự phòng và cách đồng bộ |
| Dữ liệu giao dịch/tài chính | Ledger hoặc database có thẩm quyền | Sai số dư hoặc mất tính toàn vẹn | Không dùng cache làm nguồn ghi gốc; đối soát và phục hồi từ nguồn chuẩn |

Với từng key hoặc nhóm dữ liệu, hãy ghi owner, nguồn có thẩm quyền, cách tái tạo, độ mới tối đa, thời gian lưu và mức độ ảnh hưởng khi mất. Nếu không xác định được nguồn có thẩm quyền, đó là khoảng trống kiến trúc cần giải quyết trước khi xem cache là có thể tái tạo.

## 2. Các kiểu cache và đường phụ thuộc

Chiến lược truy cập cache quyết định ứng dụng phản ứng ra sao khi cache miss hoặc cache unavailable.

### Cache-aside (lazy loading)

Ứng dụng tự đọc cache. Nếu key không có, ứng dụng đọc nguồn chính, sau đó ghi kết quả vào cache. Đây là mẫu phổ biến vì ứng dụng kiểm soát được dữ liệu nào được cache và khi nào nạp.

~~~text
Client -> Application -> Cache
                         |
                    cache hit?
                      /   \
                    yes    no
                    |       |
                 return   Read source
                            |
                         Set cache
                            |
                          return
~~~

Ưu điểm là dữ liệu chỉ được cache khi có truy cập. Rủi ro là nhiều request cùng miss một key có thể đồng thời đọc nguồn chính; dữ liệu cache có thể cũ nếu invalidation không đúng; và cache outage có thể chuyển toàn bộ tải sang database.

### Read-through

Ứng dụng đọc qua một lớp cache có trách nhiệm tự tải dữ liệu từ nguồn khi miss. Cách này gom logic nạp dữ liệu vào cache provider hoặc thư viện, nhưng vẫn cần kiểm tra concurrency, timeout, retry và cách báo lỗi khi nguồn chính không khả dụng.

### Write-through

Khi ghi, ứng dụng hoặc cache layer cập nhật nguồn bền vững và cache theo một quy trình đồng bộ. Cần xác định thứ tự ghi, transaction boundary và hành vi nếu một bên thành công còn bên kia thất bại. Nếu database commit thành công nhưng cập nhật cache thất bại, hệ thống cần invalidation hoặc cơ chế sửa lại cache.

### Write-behind / write-back

Ứng dụng ghi vào cache trước, sau đó một worker mới chuyển dữ liệu về nguồn bền vững. Mẫu này có thể giảm latency ghi nhưng tạo rủi ro mất dữ liệu nếu cache là nơi giữ bản ghi duy nhất trong khoảng chờ. Chỉ dùng khi có durability, replication, persistence, replay và recovery được kiểm chứng. Nếu không thể chứng minh các điều kiện đó, không nên xác nhận thành công nghiệp vụ chỉ dựa trên việc dữ liệu đã vào cache.

### Write-around

Ghi trực tiếp vào nguồn chính và bỏ qua cache; cache được nạp khi có lần đọc sau. Mẫu này giảm việc cache những dữ liệu ít được đọc, nhưng có thể tạo cache miss ngay sau khi ghi. Cần xử lý invalidation key cũ để tránh trả về dữ liệu trước khi cập nhật.

### So sánh chiến lược

| Chiến lược | Đọc | Ghi | Rủi ro khi cache mất dữ liệu |
|---|---|---|---|
| Cache-aside | Ứng dụng đọc cache, miss thì đọc nguồn | Thường ghi nguồn rồi invalidate/update cache | Miss tăng đột biến và tải dồn về nguồn |
| Read-through | Cache tự nạp khi miss | Tùy cách triển khai | Cache layer có thể tạo nhiều load đồng thời nếu không coalesce |
| Write-through | Đọc cache | Cập nhật nguồn và cache trong luồng ghi | Cần xử lý trạng thái một bên thành công, bên kia lỗi |
| Write-behind | Đọc cache | Cache nhận trước, ghi nguồn sau | Có thể mất dữ liệu chưa flush nếu durability không đủ |
| Write-around | Đọc cache, miss thì đọc nguồn | Ghi thẳng nguồn, thường invalidate cache | Miss sau ghi và dữ liệu cũ nếu invalidation thất bại |

ORR cần biết ứng dụng đang dùng mẫu nào ở từng luồng dữ liệu. Một hệ thống có thể dùng cache-aside cho catalog, write-through cho cấu hình và write-behind cho telemetry. Không nên giả định mọi key có cùng semantics.

## 3. Những failure mode cần đánh giá

“Cache down” không phải một tình huống duy nhất. Cache có thể còn phản hồi nhưng mất một phần key, trả dữ liệu cũ, không ghi được, phân vùng giữa các node hoặc khởi động lại với cache rỗng.

| Failure mode | Biểu hiện | Hậu quả có thể xảy ra |
|---|---|---|
| Mất toàn bộ dữ liệu (flush/eviction/restart) | Cache miss tăng mạnh, hit ratio giảm về thấp | Tải đọc dồn về nguồn chính, latency tăng |
| Mất một phần dữ liệu | Một số key biến mất hoặc shard không sẵn sàng | Lỗi không đồng đều, hot key tạo tải cục bộ |
| Cache không thể truy cập | Timeout, connection refused, DNS/TLS/network error | Request chờ lâu, fallback hoặc fail-fast |
| Cache chỉ đọc được | GET thành công nhưng SET/DEL thất bại | Dữ liệu stale kéo dài, invalidation không hoàn tất |
| Cache chỉ ghi được | SET thành công nhưng GET lỗi hoặc dữ liệu không đọc được | Ứng dụng không thể sử dụng bản vừa ghi, trạng thái không rõ |
| Cache trả dữ liệu sai/corrupt | Deserialize lỗi, schema không tương thích, checksum sai | Request lỗi hoặc dùng dữ liệu không hợp lệ |
| TTL hết đồng loạt | Nhiều key hết hạn cùng thời điểm | Thundering herd lên nguồn chính |
| Cold start | Node hoặc cluster mới chưa có dữ liệu nóng | Latency và tải tăng trong giai đoạn warm-up |
| Network partition | Các client nhìn thấy trạng thái cache khác nhau | Inconsistency, split-brain hoặc failover lặp |
| Hot key/node quá tải | Một key hoặc shard nhận lượng truy cập quá lớn | Latency tăng dù tổng cache vẫn healthy |
| Eviction ngoài dự kiến | Key bị đẩy ra do memory pressure | Cache miss bất thường và dữ liệu biến mất sớm |
| Replication lag/failover | Replica chưa nhận dữ liệu mới được promote | Đọc dữ liệu cũ hoặc mất write gần nhất |

Với từng failure mode, xác định cách phát hiện, phạm vi ảnh hưởng, hành vi ứng dụng, giới hạn tải và tiêu chí phục hồi. Không dùng một health check chỉ kiểm tra TCP port để kết luận cache sẵn sàng; kết nối được không có nghĩa thao tác đọc/ghi, replication hoặc persistence đều hoạt động.

## 4. Phân biệt cache miss, cache unavailable và cache data loss

Ba trạng thái này cần cách xử lý khác nhau:

- **Cache miss:** Key không tồn tại hoặc đã hết hạn. Đây có thể là trạng thái bình thường; ứng dụng đọc nguồn chính và có thể nạp lại.
- **Cache unavailable:** Ứng dụng không thể thực hiện thao tác cache do timeout, lỗi kết nối, quá tải hoặc lỗi xác thực. Không thể biết key có tồn tại hay không.
- **Cache data loss:** Dữ liệu đã có trước đó bị mất do flush, eviction, node failure, replication issue hoặc thao tác sai. Có thể tái tạo từ nguồn chính, nhưng cần kiểm tra tính đầy đủ và tính đúng đắn.

Không nên chuyển mọi lỗi cache thành cache miss một cách âm thầm. Nếu cache unavailable, ứng dụng có thể cố đọc nguồn chính; nhưng phải đo lường và giới hạn fallback. Nếu cache trả dữ liệu corrupt, cần cách ly key hoặc namespace liên quan và phát hiện sự cố, không tiếp tục trả nội dung không xác minh.

### Mô hình xử lý theo trạng thái

| Trạng thái | Hành vi đề xuất | Giới hạn |
|---|---|---|
| Hit và dữ liệu còn hợp lệ | Trả cache | Kiểm tra schema, version và freshness theo yêu cầu |
| Miss bình thường | Đọc nguồn, sau đó nạp cache | Coalesce cùng key, timeout và rate limit |
| Miss hàng loạt sau flush | Nạp lại có kiểm soát | Warm-up theo mức ưu tiên, giới hạn concurrency |
| Cache timeout/unavailable | Bỏ qua cache hoặc trả degraded theo policy | Bulkhead, deadline, circuit breaker, giới hạn tải về nguồn |
| Cache read-only | Đọc dữ liệu còn hợp lệ nếu được phép | Không giả định invalidation/refresh thành công; theo dõi stale age |
| Cache data corrupt | Cách ly key, đọc nguồn nếu an toàn | Không deserialize/serve dữ liệu lỗi; ghi nhận và cảnh báo |
| Không truy cập được nguồn chính | Dùng stale data chỉ trong freshness window được duyệt hoặc từ chối | Không vượt maximum staleness; không dùng stale cho giao dịch nhạy cảm |

## 5. Cache miss storm và cách bảo vệ nguồn dữ liệu

Khi cache mất dữ liệu, lượng request vốn được phục vụ từ cache chuyển sang database hoặc dịch vụ gốc. Nếu nguồn chính không được thiết kế để chịu toàn bộ lưu lượng đó, hệ thống có thể sụp đổ theo chuỗi: database chậm, request chờ lâu, pool đầy, retry tăng và dịch vụ tiếp tục tạo thêm tải.

### Thundering herd

Thundering herd xảy ra khi nhiều request đồng thời phát hiện cùng một key không có trong cache và cùng tải dữ liệu từ nguồn. Ví dụ, một key trang chủ có hàng nghìn request mỗi giây; khi key hết TTL, mọi request cùng truy vấn database.

Các biện pháp giảm herd:

- **Request coalescing/single-flight:** Chỉ một request tải key; các request còn lại chờ cùng kết quả trong giới hạn.
- **Per-key lock có TTL:** Khóa ngắn hạn để tránh nhiều worker cùng refresh; phải xử lý lock owner chết và timeout.
- **Jitter TTL:** Thêm độ lệch ngẫu nhiên để nhiều key không hết hạn cùng thời điểm.
- **Refresh ahead:** Làm mới key nóng trước khi hết hạn khi nguồn còn khỏe.
- **Probabilistic early refresh:** Một số request chọn làm mới sớm theo xác suất được kiểm soát.
- **Stale-while-revalidate:** Trả bản stale còn trong giới hạn trong khi một worker làm mới.
- **Warm-up có ưu tiên:** Nạp key quan trọng trước, tránh quét toàn bộ database cùng lúc.

Request coalescing cần timeout cho người chờ và giới hạn số waiter. Nếu loader thất bại, không giữ khóa vô hạn hoặc khiến tất cả request chờ không thời hạn.

### Bảo vệ nguồn chính

Khi cache miss tăng, ứng dụng cần kiểm soát tải lên nguồn:

1. Giới hạn concurrency theo dependency và loại truy vấn.
2. Đặt timeout ngắn hơn deadline tổng của request.
3. Dùng rate limit hoặc admission control cho truy vấn không thiết yếu.
4. Ưu tiên critical journey; từ chối sớm request có thể trì hoãn.
5. Dùng bulkhead để cache fallback không chiếm toàn bộ connection pool.
6. Giới hạn retry và không retry đồng thời ở nhiều tầng.
7. Đặt circuit breaker cho nguồn chính nếu nguồn đang quá tải.
8. Warm-up theo batch, giới hạn tốc độ và theo dõi tải.

Không nên cho phép fallback đọc database không giới hạn chỉ vì cache được xem là thành phần phụ. Cache outage có thể làm tăng tải nhiều lần; khả năng của nguồn chính cần được kiểm thử trong kịch bản cache miss toàn phần.

### Ví dụ tính tải sau cache loss

Giả sử dịch vụ nhận 4.000 request/giây; bình thường cache hit 95%, nên nguồn chính chỉ nhận khoảng 200 lần đọc/giây cho luồng này. Khi cache rỗng, nếu mọi request đều đi thẳng xuống nguồn, tải đọc có thể tăng từ khoảng 200 lên 4.000 lần/giây, tức khoảng 20 lần. Đây chỉ là phép tính minh họa; tải thực tế còn phụ thuộc coalescing, nhiều key, truy vấn, cache layer và lưu lượng ghi.

ORR cần so sánh năng lực nguồn chính với tải fallback có kiểm soát, không chỉ với lưu lượng bình thường khi cache hoạt động.

## 6. Quy định freshness, TTL và stale-while-revalidate

TTL (time to live) là thời gian một entry được phép tồn tại trong cache trước khi hết hạn. TTL không tự bảo đảm dữ liệu luôn đúng hoặc mới. Dữ liệu có thể bị thay đổi ở nguồn trước TTL; ngược lại, cache có thể mất entry trước TTL do eviction hoặc restart.

### Đặt TTL theo ngữ nghĩa dữ liệu

| Dữ liệu | Cách cân nhắc TTL |
|---|---|
| Nội dung tĩnh ít thay đổi | TTL dài hơn, invalidation khi publish |
| Catalog/metadata | TTL theo tần suất thay đổi và tác động khi stale |
| Kết quả tìm kiếm | TTL ngắn hoặc cache theo query đã chuẩn hóa |
| Giá/khuyến mãi | TTL theo thời điểm hiệu lực và quy tắc nghiệp vụ |
| Tồn kho | Freshness chặt nếu dùng để cam kết đơn; có thể cache chỉ để hiển thị |
| Permission/session | TTL, revocation và thời gian hiệu lực token phải thống nhất |
| Rate-limit counter | Cửa sổ đếm, độ chính xác và hành vi khi reset |
| Dữ liệu giao dịch | Không coi cache là nguồn chuẩn; đọc từ hệ thống có thẩm quyền khi cần chính xác |

### TTL và maximum staleness khác nhau

TTL thường quyết định khi nào cache entry hết hạn. Maximum staleness là giới hạn nghiệp vụ cho phép ứng dụng sử dụng một bản dữ liệu cũ, kể cả trong chế độ stale fallback. Hai giá trị có thể khác nhau.

Ví dụ, entry có TTL 60 giây; khi nguồn chính tạm unavailable, ứng dụng có thể phục vụ stale tối đa thêm 3 phút cho trang mô tả sản phẩm. Sau giới hạn đó, phải dừng dùng dữ liệu cũ hoặc chuyển sang trạng thái không khả dụng. Với số dư tài khoản, stale fallback có thể bị cấm hoàn toàn.

### Stale-while-revalidate

Stale-while-revalidate cho phép trả dữ liệu stale trong một freshness window trong khi làm mới ở nền. Cần xác định:

- Dữ liệu nào được phép stale.
- Tuổi stale tối đa và thời gian degraded tối đa.
- Có bao nhiêu refresh đồng thời trên mỗi key.
- Refresh thất bại thì backoff và cảnh báo ra sao.
- Dữ liệu cũ có còn đáp ứng quyền truy cập hiện tại không.
- Khi quá hạn, ứng dụng từ chối hay dùng một phương án khác.

Không dùng stale-while-revalidate cho dữ liệu cần xác nhận quyền hoặc tính đúng đắn tức thời nếu không có cơ chế kiểm tra phù hợp. Một bản cache có thể còn đúng về nội dung nhưng đã sai về quyền truy cập sau khi user bị thu hồi role.

## 7. Consistency và invalidation

Cache thường tạo thêm một bản sao dữ liệu, vì vậy nhóm cần định nghĩa cách cập nhật và vô hiệu hóa bản sao khi nguồn chính thay đổi.

### Cache invalidation

Khi dữ liệu được cập nhật, ứng dụng có thể:

- Invalidate key để lần đọc tiếp theo nạp lại.
- Cập nhật cache ngay sau khi nguồn chính commit.
- Phát event để consumer cập nhật hoặc xóa key.
- Dùng version/generation để key cũ không còn được đọc.

Invalidation bất đồng bộ có thể bị trễ hoặc mất event. Cần xác định cách retry, dead-letter, replay và phát hiện consumer lag. Nếu event invalidation bị mất, stale data có thể tồn tại lâu hơn TTL dự kiến.

### Race condition giữa ghi và nạp cache

Một tình huống thường gặp:

1. Request A đọc giá trị cũ từ database.
2. Request B cập nhật database và xóa cache.
3. Request A hoàn tất chậm hơn rồi ghi giá trị cũ vào cache.

Kết quả là cache chứa lại dữ liệu cũ sau khi đã invalidated. Có thể giảm rủi ro bằng versioning, compare-and-set, fencing token, write ordering hoặc ghi cache từ kết quả commit đã xác định. Thiết kế cụ thể tùy loại cache và transaction.

### Versioned key

Một cách giảm phụ thuộc vào thao tác xóa là đưa version/generation vào key. Khi dữ liệu thay đổi, ứng dụng tăng version hiện hành; key cũ không còn được tham chiếu và tự hết hạn. Cách này cần quản lý version source đáng tin cậy và tránh việc các instance nhìn thấy generation khác nhau quá lâu.

### Eventual consistency

Nếu cache được cập nhật bất đồng bộ, một khoảng trễ nhất quán có thể tồn tại. Hãy định nghĩa độ trễ tối đa được chấp nhận, cách quan sát consumer lag và hành vi khi trễ vượt ngưỡng. Với hành trình yêu cầu read-your-writes, người dùng vừa cập nhật dữ liệu có thể cần đọc từ nguồn chính hoặc dùng version token để bảo đảm thấy bản ghi mới của chính họ.

Không tuyên bố cache “consistent” chỉ vì có TTL. TTL giới hạn thời gian tồn tại của entry, nhưng không tự xử lý race condition, mất invalidation event hoặc đọc từ replica bị trễ.

## 8. Eviction, memory pressure và chính sách giới hạn bộ nhớ

Cache thường có giới hạn bộ nhớ. Khi vượt ngưỡng, hệ thống có thể evict entry theo policy như LRU, LFU, TTL hoặc policy riêng. Eviction có thể là hoạt động bình thường, nhưng nếu tỷ lệ eviction tăng đột biến thì cache hit ratio giảm và tải nguồn chính tăng.

Các câu hỏi cần trả lời:

- Memory limit và headroom được đặt theo tải nào?
- Policy eviction là gì và key nào được ưu tiên giữ?
- Có phân biệt dữ liệu có TTL và không TTL không?
- Có key lớn hoặc hot key làm chiếm nhiều bộ nhớ không?
- Khi eviction tăng, ứng dụng có bảo vệ nguồn chính không?
- Cache có giới hạn theo tenant hoặc namespace để một nhóm không chiếm hết bộ nhớ?
- Có cảnh báo trước khi chạm ngưỡng memory pressure không?

Không dùng cache làm nơi giữ dữ liệu bền vững nếu eviction policy có thể xóa key mà không có bản sao. Nếu cache chứa session hoặc counter cần độ bền, phải đánh giá persistence, replication, backup và hành vi mất dữ liệu riêng.

## 9. Cache cluster, replication và failover

Cache phân tán có thể dùng primary/replica, sharding, cluster mode hoặc nhiều node độc lập. Các mô hình này có đặc tính mất dữ liệu và consistency khác nhau.

### Replication không đồng nghĩa zero data loss

Replication bất đồng bộ có thể có replication lag. Nếu primary lỗi trước khi replica nhận write gần nhất, failover có thể promote replica thiếu dữ liệu. Với cache có thể tái tạo, đây thường là cache miss bổ sung; với session, idempotency record hoặc write-behind buffer, đây có thể là mất trạng thái quan trọng.

Cần xác định:

- Replication đồng bộ hay bất đồng bộ?
- Replica lag được đo và cảnh báo ra sao?
- Điều kiện promote replica là gì?
- Có thể mất bao nhiêu write khi failover?
- Client có thể đọc replica stale không?
- Sau failover, keyspace có được nạp lại hay không?
- Có nguy cơ split-brain hoặc client ghi vào primary cũ không?

### Failover và client behavior

Client cần biết cách phát hiện endpoint mới, refresh connection pool và xử lý request đang dở. DNS failover hoặc service discovery có thể có cache riêng và thời gian hội tụ. Connection retry quá nhanh trên mọi instance có thể tạo thêm tải khi cluster đang bầu primary hoặc phục hồi.

Dùng timeout, backoff/jitter và giới hạn reconnect. Sau failover, không giả định toàn bộ key đã tồn tại; theo dõi hit ratio, memory, replication health và tải nguồn chính.

### Multi-tier cache

Một số kiến trúc có L1 local cache trong process và L2 distributed cache. Nếu L2 mất, L1 vẫn có thể phục vụ một phần dữ liệu nhưng mỗi instance có thể giữ bản khác nhau. Cần định nghĩa:

- TTL và maximum staleness cho từng tầng.
- Cơ chế invalidation giữa instance.
- Hành vi khi L1 có dữ liệu nhưng L2 unavailable.
- Cách tránh mỗi instance cùng nạp lại key từ nguồn chính.
- Cách xóa dữ liệu nhạy cảm khỏi local cache khi quyền bị thu hồi.

L1 cache có thể giảm tải khi L2 lỗi, nhưng không nên mặc định mọi node có cùng nội dung hoặc cùng freshness.

## 10. Cold start và quy trình warm-up

Cold start xảy ra khi cache mới được tạo, restart hoặc mất phần lớn key nóng. Trong giai đoạn này, hit ratio thấp và nguồn chính phải phục vụ nhiều request hơn. Warm-up là quá trình nạp trước dữ liệu cần thiết để giảm tác động.

### Chọn dữ liệu để warm-up

Không nên quét toàn bộ database để nạp tất cả dữ liệu nếu phần lớn không được sử dụng. Chọn key dựa trên:

- Critical journey cần phục vụ ngay.
- Tần suất truy cập và hot key đã đo.
- Kích thước entry và chi phí nạp.
- Độ mới cần thiết.
- Tính chất dữ liệu và quyền truy cập.
- Khả năng nguồn chính chịu tải warm-up.

Warm-up có thể theo batch, ưu tiên key quan trọng, dùng snapshot hoặc job nền. Phải giới hạn concurrency và tốc độ, có thể dừng khi nguồn chính tăng latency hoặc error rate.

### Warm-up không được tạo một đợt tải mới

Nếu tất cả instance khởi động cùng lúc và cùng nạp cùng danh sách key, warm-up có thể tạo thundering herd. Dùng phân tán thời gian, batch nhỏ, jitter và coordination. Với key nóng, dùng single-flight hoặc precompute một lần rồi chia sẻ.

### Khi nào không nên warm-up?

Không warm-up trước các key có quyền truy cập theo người dùng nếu chưa biết người dùng nào sẽ truy cập. Không nạp toàn bộ dữ liệu nhạy cảm vào cache chỉ vì muốn tăng hit ratio. Với dữ liệu cá nhân hoặc tenant-isolated, warm-up phải giữ đúng partition và access policy.

## 11. Bảo vệ dữ liệu và quyền truy cập trong cache

Cache có thể giữ dữ liệu nhạy cảm trong thời gian ngắn nhưng vẫn là một nơi lưu trữ cần bảo vệ. Cần xem xét:

- Encryption in transit và at rest theo yêu cầu.
- Authentication, ACL, network isolation và least privilege.
- Tách keyspace hoặc namespace theo môi trường/tenant khi cần.
- Không dùng key có thể đoán để truy cập dữ liệu của tenant khác.
- Không log key/value nhạy cảm trong debug hoặc slow log.
- TTL và xóa dữ liệu khi user/session bị thu hồi.
- Backup, snapshot và dump được bảo vệ như dữ liệu gốc.
- Không chia sẻ cache giữa môi trường nếu dữ liệu và quyền không tương thích.

### Cache key phải bao gồm ngữ cảnh quyền phù hợp

Nếu response phụ thuộc vào tenant, user, role, locale hoặc policy, cache key cần phân biệt các ngữ cảnh có ảnh hưởng đến kết quả. Nếu hai người dùng khác quyền dùng chung một key, response của người này có thể được trả cho người kia.

Ví dụ, cache key cho danh sách tài liệu có thể cần tenant ID và policy/version phù hợp. Chỉ dùng URL path làm key có thể không đủ nếu kết quả thay đổi theo danh tính hoặc quyền.

### Thu hồi quyền và dữ liệu cache

Khi quyền bị thu hồi, cache permission hoặc response có thể vẫn còn hiệu lực cho đến khi TTL hết. Cần xác định thời gian revoke tối đa, cơ chế invalidation chủ động và hành vi khi identity provider không truy cập được. Với quyền nhạy cảm, không dùng cache stale để tiếp tục cho phép hành động nếu policy yêu cầu kiểm tra hiện thời.

## 12. Thiết kế fallback khi cache mất dữ liệu hoặc unavailable

Fallback cần được chọn theo loại dữ liệu, nguồn có thẩm quyền và mức tải. Không có một chính sách chung cho mọi cache.

### Các lựa chọn

| Phương án | Phù hợp khi | Rủi ro và giới hạn |
|---|---|---|
| Bỏ qua cache, đọc nguồn chính | Nguồn chính đủ capacity và dữ liệu cần chính xác | Giới hạn concurrency/rate; có thể gây cache miss storm |
| Trả stale data | Dữ liệu được phép cũ trong freshness window | Maximum staleness, hiển thị thời điểm dữ liệu và quyền |
| Tắt chức năng phụ thuộc cache | Chức năng có thể tạm ngừng | Phải thông báo rõ và bảo vệ critical path |
| Read-only/degraded mode | Đọc còn an toàn nhưng ghi hoặc refresh không bảo đảm | Không báo thành công giả; giữ tính toàn vẹn |
| Từ chối sớm | Không có fallback an toàn hoặc nguồn chính quá tải | Mã lỗi rõ, retry-after phù hợp và tránh retry storm |
| Chuyển sang cache replica/region khác | Replica có dữ liệu và capacity phù hợp | Replication lag, consistency, failover và keyspace compatibility |

### Quy tắc chọn fallback

1. Xác định cache là bản sao hay nơi giữ dữ liệu chưa bền vững.
2. Xác định nguồn có thẩm quyền và cách tái tạo dữ liệu.
3. Xác định yêu cầu freshness và tính nhất quán theo hành trình.
4. Đánh giá capacity của nguồn chính khi cache miss toàn phần.
5. Chọn fallback theo loại request; không áp dụng stale data cho mọi thao tác.
6. Đặt timeout, concurrency, rate, thời gian degraded và điều kiện thoát.
7. Xác định metric/cảnh báo, owner và runbook.
8. Kiểm thử cả lúc cache mất dữ liệu lẫn lúc cache phục hồi.

### Fail-open và fail-closed trong cache

Với cache dữ liệu mô tả, ứng dụng có thể fail-open bằng cách đọc nguồn chính hoặc trả stale data đã được duyệt. Với permission cache, authorization cache hoặc dữ liệu quyết định giao dịch, có thể cần fail-closed khi không xác minh được tính đúng đắn. Không dùng cache outage làm lý do bỏ qua authentication, authorization hoặc kiểm soát bắt buộc.

Nếu nguồn chính cũng unavailable, dịch vụ phải chuyển sang hành vi đã xác định: stale trong giới hạn, read-only, pending hoặc từ chối. Không retry vô hạn và không trả thành công khi kết quả chưa được lưu bền vững.

## 13. Phục hồi cache sau khi mất dữ liệu

Phục hồi cache cần được điều phối để không làm nguồn chính quá tải và không đưa dữ liệu sai trở lại. Trình tự phụ thuộc vào việc cache là bản sao có thể tái tạo hay có giữ dữ liệu chưa được ghi bền vững.

### Quy trình phục hồi tham khảo

1. **Xác nhận sự cố:** Xác định cache unavailable, mất một phần key, flush toàn bộ hay failover sang replica.
2. **Khoanh vùng:** Xác định shard, node, namespace, tenant và nhóm key bị ảnh hưởng.
3. **Bảo vệ nguồn chính:** Giới hạn fallback, giảm tải không thiết yếu và theo dõi database capacity.
4. **Kiểm tra tính toàn vẹn:** Với dữ liệu có thể tái tạo, xác nhận nguồn chính đủ mới; với dữ liệu ghi tạm, xác định backup/replication/outbox còn lại.
5. **Khôi phục cluster:** Sửa kết nối, failover hoặc tạo lại node theo runbook; kiểm tra replication và persistence.
6. **Warm-up có kiểm soát:** Nạp key ưu tiên theo batch, giới hạn concurrency và theo dõi nguồn.
7. **Mở lại lưu lượng:** Theo dõi hit ratio, latency, eviction, memory và lỗi deserialize.
8. **Đối soát:** Kiểm tra dữ liệu write-behind, session, idempotency hoặc trạng thái workflow nếu có.
9. **Đóng chế độ degraded:** Chỉ tắt fallback sau khi cache và nguồn chính ổn định, dữ liệu đáp ứng freshness.
10. **Ghi nhận và cải tiến:** Lưu timeline, dữ liệu mất, tác động, thời gian phục hồi và hành động ngăn tái diễn.

Không restore snapshot cache một cách tự động nếu snapshot có thể chứa dữ liệu cũ hơn trạng thái nguồn chính. Với cache-aside, thường an toàn hơn khi tái tạo từ source of truth. Với session hoặc dữ liệu ghi tạm, cần một quy trình phục hồi riêng.

### Snapshot cache có phải backup không?

Snapshot hoặc persistence của cache có thể giúp khôi phục nhanh, nhưng không mặc nhiên tương đương backup dữ liệu nghiệp vụ. Cần xác định:

- Snapshot có nhất quán tại thời điểm nào?
- Replication/persistence có thể mất bao nhiêu write?
- Snapshot có được mã hóa và kiểm soát quyền không?
- Có kiểm thử restore trên phiên bản cache tương thích không?
- Dữ liệu stale sau restore được phát hiện ra sao?
- Nguồn nào có thẩm quyền khi snapshot và database khác nhau?

Nếu cache chỉ là bản sao có thể tái tạo, snapshot có thể là tối ưu thời gian warm-up. Nếu cache giữ dữ liệu chưa flush, snapshot không được kiểm chứng có thể không đáp ứng RPO.

## 14. Quan sát cache và cảnh báo

Không nên chỉ theo dõi cache hit ratio. Một hit ratio cao vẫn có thể trả dữ liệu sai hoặc stale; một hit ratio giảm có thể là hành vi bình thường sau deploy. Cần kết hợp tín hiệu cache, nguồn chính và hành trình người dùng.

| Nhóm | Metric gợi ý | Điều cần phát hiện |
|---|---|---|
| Hiệu quả cache | Hit ratio, miss rate, bypass rate | Cache có giảm tải đúng như kỳ vọng không |
| Khả dụng | Connection error, timeout, command latency, operation success | Ứng dụng có truy cập được cache không |
| Tài nguyên | Memory, CPU, network, connection count, evictions | Cache có gần giới hạn hoặc bị hot key không |
| Dữ liệu | Entry age, TTL remaining, invalidation lag, schema error | Dữ liệu có quá cũ hoặc không tương thích không |
| Replication | Replica lag, failover count, persistence status | Có nguy cơ mất write hoặc đọc stale không |
| Nguồn chính | DB QPS, connection pool, query latency, saturation | Cache miss có làm nguồn chính quá tải không |
| Warm-up | Warm-up progress, batch rate, loader concurrency | Nạp lại có kiểm soát không |
| Ứng dụng | Fallback active, stale response ratio, rejected request | Người dùng đang nhận hành vi degraded nào |

### Cảnh báo có hành động

- Cache connection error hoặc timeout tăng vượt ngưỡng.
- Hit ratio giảm đột ngột cùng với DB QPS/latency tăng.
- Eviction hoặc memory pressure vượt mức dự kiến.
- Replica lag hoặc persistence failure tăng.
- Stale response age sắp vượt freshness window.
- Invalidation consumer lag hoặc dead-letter tăng.
- Warm-up làm DB saturation tăng.
- Cache unavailable nhưng fallback không được kích hoạt hoặc không có owner.

Alert cần liên kết dashboard, dependency owner và runbook. Tránh cảnh báo mỗi cache miss đơn lẻ; miss là trạng thái bình thường trong cache-aside. Cần cảnh báo theo tỷ lệ, xu hướng, tác động và hành động.

## 15. Kiểm thử hành vi khi cache mất dữ liệu

Kiểm thử phải chứng minh cả ứng dụng lẫn nguồn chính xử lý được tình huống cache rỗng hoặc unavailable. Test chỉ restart cache trong môi trường không có tải không đủ để chứng minh readiness.

### Ma trận kiểm thử

| Kịch bản | Cách tạo tình huống | Kết quả cần xác minh |
|---|---|---|
| Cache rỗng hoàn toàn | Dùng namespace/test cluster mới hoặc flush dữ liệu test | Miss tăng nhưng DB không quá tải; warm-up có giới hạn |
| Mất một phần key | Xóa có chọn lọc hoặc evict key test | Ứng dụng nạp lại đúng và không trả dữ liệu sai |
| Cache unavailable | Chặn kết nối hoặc dừng node test | Timeout/fallback/fail-fast hoạt động; request không chờ vô hạn |
| Cache read-only | Từ chối lệnh ghi trong môi trường test | Invalidation/refresh lỗi được phát hiện; stale behavior đúng policy |
| TTL đồng loạt | Cho nhóm key hết hạn cùng thời điểm | Jitter, coalescing và rate limit giảm thundering herd |
| Hot key | Tạo tải tập trung vào một key | Cache và nguồn chính được bảo vệ; không có pool exhaustion |
| Cold start | Tạo cluster mới không có key nóng | Warm-up theo batch, latency và DB load trong giới hạn |
| Replica failover | Mô phỏng primary loss | Client reconnect có backoff; dữ liệu mất được định lượng |
| Dữ liệu corrupt/schema mismatch | Nạp entry test sai version hoặc payload | Entry bị cách ly, không trả dữ liệu không hợp lệ |
| Invalidation event mất/trễ | Dừng consumer hoặc trì hoãn event test | Lag được cảnh báo, stale age có giới hạn, replay hoạt động |
| Nguồn chính unavailable cùng cache miss | Mô phỏng đồng thời trong test | Hành vi stale/deny rõ ràng; không giả thành công |
| Phục hồi sau outage | Khôi phục cache rồi tăng tải từng bước | Warm-up, hit ratio, nguồn chính và dữ liệu ổn định |

### Tiêu chí thành công

Với mỗi test, ghi rõ:

- Phiên bản ứng dụng/cache và cấu hình đang chạy.
- Tải nền, profile request và key distribution.
- Failure injection và thời điểm bắt đầu/kết thúc.
- Hit/miss, cache latency, DB QPS, pool usage và request latency.
- Tỷ lệ lỗi, timeout, fallback và stale response.
- Dữ liệu được trả có đúng nguồn và freshness không.
- Người trực nhận alert và thực hiện được runbook không.
- Nguồn chính có vượt giới hạn hoặc suy giảm dây chuyền không.
- Thời gian phục hồi và kết quả reconciliation.

Chỉ đánh dấu test đạt khi các tiêu chí đã định trước được đáp ứng. Nếu ứng dụng vẫn trả response nhưng DB bị quá tải hoặc dữ liệu stale vượt giới hạn, test không đạt.

### Thử nghiệm an toàn

Thực hiện flush, network block, failover hoặc load test trong môi trường cách ly trước. Với production, chỉ chạy khi có phạm vi, phê duyệt, giám sát, giới hạn tác động và điều kiện dừng. Không xóa cache production để “kiểm tra thử” nếu chưa có kế hoạch bảo vệ nguồn chính và phục hồi.

## 16. Runbook khi cache mất dữ liệu hoặc không khả dụng

Runbook phải giúp người trực phân biệt cache miss bình thường với cache outage, xác định loại dữ liệu bị ảnh hưởng và ngăn tải fallback vượt năng lực nguồn chính.

### Khi phát hiện

1. Kiểm tra cache availability, command latency, connection errors, memory và replication.
2. Đối chiếu hit ratio/miss rate với DB QPS, connection pool và query latency.
3. Xác định cache rỗng toàn phần, mất shard, read-only hay network unavailable.
4. Xác định keyspace và hành trình nghiệp vụ bị ảnh hưởng.
5. Kiểm tra dữ liệu cache có phải bản sao tái tạo được hay có write/session/job chưa bền vững.

### Khi đang suy giảm

- Giới hạn concurrency và request rate đọc nguồn chính.
- Bật circuit breaker hoặc bypass cache theo runbook được phê duyệt.
- Tắt hoặc giảm chức năng không thiết yếu.
- Chỉ phục vụ stale data trong freshness window đã duyệt.
- Theo dõi DB saturation, queue, retry và fallback duration.
- Escalate đến cache owner, database owner và service owner.
- Thông báo cho support/business owner nếu hành vi người dùng thay đổi.

### Khi phục hồi

- Xác nhận cache node/cluster ổn định và client reconnect đúng endpoint.
- Kiểm tra replication, persistence và eviction policy.
- Warm-up key quan trọng theo batch.
- Mở lưu lượng từng bước, theo dõi DB load và cache hit ratio.
- Xác minh invalidation và refresh hoạt động.
- Đối soát session, job, idempotency record hoặc write-behind nếu cache giữ dữ liệu chưa bền vững.
- Tắt fallback khi điều kiện phục hồi đạt.
- Ghi thời gian, tác động, dữ liệu mất và hành động tiếp theo.

Runbook phải chỉ rõ ai được phép flush, failover, đổi TTL, bật bypass hoặc tăng giới hạn. Các thao tác có thể làm mất dữ liệu hoặc dồn tải về database cần quyền và phê duyệt phù hợp.

## 17. Ví dụ thực tế: Catalog cache bị flush trong giờ cao điểm

Một cửa hàng trực tuyến nhận 4.000 request/giây cho các trang catalog. Redis giữ cache-aside cho product detail và category metadata. Database có thể chịu khoảng 700 lần đọc/giây trong điều kiện latency mục tiêu; bình thường cache hit khoảng 95%, nên tải đọc trung bình vào database khoảng 200 lần/giây cho nhóm endpoint này.

Trong giờ cao điểm, một thao tác vận hành flush nhầm keyspace catalog. Cache miss tăng gần 100%, database nhận tải vượt năng lực, query latency tăng và connection pool của Catalog API bắt đầu đầy. Client retry làm tải tăng thêm.

**Hành vi cần có:** Catalog API nhận diện miss storm, dùng request coalescing cho hot key, giới hạn số loader đồng thời và rate limit truy vấn không thiết yếu. Nếu nguồn chính vượt ngưỡng, hệ thống có thể trả stale data trong freshness window đã được phê duyệt hoặc từ chối một phần request. Không dùng cache cũ cho giá/khuyến mãi nếu dữ liệu đã vượt thời điểm hiệu lực.

**Khôi phục:** Nhóm xác nhận database ổn định, khôi phục cache cluster, warm-up các key được truy cập nhiều theo batch và tăng lưu lượng dần. Theo dõi hit ratio, DB QPS, pool usage, p95/p99 và stale age. Sau khi ổn định, điều tra thao tác flush, quyền vận hành và cơ chế bảo vệ keyspace.

**Bằng chứng ORR:** Bài test cache flush chứng minh nguồn chính không bị quá tải; dashboard thể hiện miss rate, DB saturation và fallback; alert đến đúng nhóm; runbook nêu giới hạn warm-up; quyền flush được kiểm soát; và kết quả stale response nằm trong giới hạn đã duyệt.

Ví dụ này không áp dụng nguyên các con số cho mọi hệ thống. Năng lực database, lưu lượng, query cost và phân bố key phải được đo trong môi trường đại diện.

## 18. Mẫu chính sách cache failure

Mẫu YAML sau giúp ghi rõ nguồn dữ liệu, fallback và giới hạn. Các giá trị trong ngoặc vuông phải được xác định từ SLO, tải thực tế và chấp thuận nghiệp vụ.

~~~yaml
cache_read_policy:
  service: "Catalog API"
  cache:
    name: "product-detail-cache"
    pattern: "cache-aside"
    source_of_truth: "product-database"
    owner: "Catalog platform team"
  data:
    category: "product-description"
    maximum_staleness: "[approved freshness window]"
    sensitive: false
  normal:
    on_hit: "return_cached_value"
    on_miss: "coalesced_source_read_then_cache"
  cache_unavailable:
    behavior: "bounded_source_fallback"
    limits:
      source_read_concurrency: "[tested limit]"
      source_read_rate: "[tested rate]"
      request_deadline: "[approved duration]"
      fallback_max_duration: "[approved duration]"
    overload_action: "serve_approved_stale_or_reject"
  cache_data_loss:
    warmup:
      enabled: true
      strategy: "priority_batch"
      batch_concurrency: "[tested limit]"
      stop_when_source_saturated: true
  observability:
    metrics:
      - "cache_hit_ratio"
      - "cache_miss_rate"
      - "cache_operation_latency"
      - "source_read_qps"
      - "source_connection_pool_usage"
      - "stale_response_age"
      - "warmup_progress"
    alert_owner: "Catalog on-call"
  recovery:
    verify_source_freshness: true
    ramp_up_traffic: true
    reconciliation_required: false
~~~

Đây là ví dụ cấu trúc, không phải cấu hình có thể áp dụng trực tiếp cho mọi cache engine. Với session, permission, idempotency hoặc write-behind data, cần policy riêng về durability, consistency, revocation và reconciliation.

## 19. Bằng chứng cần có trong Operational Readiness Review

ORR phải xác nhận cache là một tối ưu hóa có kiểm soát hoặc một kho trạng thái có durability được chứng minh. Reviewer cần truy vết từ dữ liệu đến nguồn có thẩm quyền, failure mode, hành vi ứng dụng và kế hoạch phục hồi.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Data ownership | Danh mục keyspace, data owner và source of truth | Mất cache thì dữ liệu được lấy lại từ đâu? |
| Cache pattern | Thiết kế cache-aside/read-through/write-through/write-behind | Ghi nhận thành công ở thời điểm nào? |
| Freshness | TTL, maximum staleness, invalidation và version | Dữ liệu cũ được phép dùng trong bao lâu? |
| Failure behavior | Code/config, timeout, bypass, stale/fail-closed policy | Cache miss, unavailable và data loss được phân biệt không? |
| Source protection | Capacity test, rate limit, bulkhead, coalescing | Database có chịu được cache loss hoặc miss storm không? |
| Cluster/recovery | Replication, persistence, failover, snapshot và restore test | Mất node/cluster có gây mất dữ liệu không thể tái tạo không? |
| Warm-up | Danh sách key ưu tiên, batch, rate và stop condition | Cache được nạp lại mà không gây quá tải không? |
| Security | ACL, network, tenant keying, encryption và retention | Cache có thể làm lộ dữ liệu hoặc trả nhầm tenant không? |
| Observability | Hit/miss, latency, eviction, DB load, stale age và alert | Nhóm có phát hiện được tác động cache loss không? |
| Runbook | Quyền thao tác, bypass, warm-up, failover và reconciliation | Người trực có thể xử lý mà không gây mất dữ liệu hoặc quá tải? |
| Testing | Flush, unavailable, cold start, hot key, failover và recovery | Hành vi đã được kiểm chứng trên phiên bản phù hợp chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Mỗi nhóm dữ liệu cache có owner và nguồn có thẩm quyền.
- Dữ liệu chỉ tồn tại trong cache được nhận diện và có durability/recovery phù hợp.
- Cache miss, cache unavailable, data loss và data corruption có hành vi riêng.
- TTL, freshness window và invalidation đáp ứng yêu cầu nghiệp vụ.
- Cache loss không làm nguồn chính bị quá tải trong profile đã kiểm thử.
- Coalescing, rate limit, bulkhead hoặc biện pháp bảo vệ phù hợp được xác minh.
- Warm-up và reconnect có giới hạn, có thể dừng và có metric.
- Replication/failover có giới hạn mất dữ liệu được hiểu rõ.
- Cache key và quyền truy cập bảo vệ dữ liệu theo tenant/user.
- Dashboard, alert và runbook đã được bàn giao cho đúng owner.
- Kịch bản mất cache và phục hồi đã được kiểm thử theo mức rủi ro.

Nếu cache chứa session, job, idempotency record hoặc write-behind data mà chưa có nguồn phục hồi đáng tin cậy, không được đánh dấu là cache có thể tái tạo. Cần ghi rõ rủi ro, người sở hữu và quyết định xử lý trước khi ORR kết luận.

## 20. Những sai lầm thường gặp

**Cho rằng cache luôn có thể xóa.** Cache có thể chứa dữ liệu chưa được ghi bền vững. Phân loại từng keyspace và xác định nguồn có thẩm quyền.

**Chuyển mọi lỗi cache thành miss.** Cache unavailable khác với key không tồn tại. Nếu không phân biệt, ứng dụng có thể gửi tải vô hạn xuống database.

**Không kiểm thử cache flush.** Một lần restart nhẹ không mô phỏng mất toàn bộ key hoặc cold start. Thử cache rỗng với tải đại diện và theo dõi nguồn chính.

**Không giới hạn fallback.** Bypass cache vô hạn có thể làm database quá tải. Đặt concurrency, rate, deadline, circuit breaker và overload action.

**Warm-up toàn bộ dữ liệu cùng lúc.** Warm-up không giới hạn có thể tạo ra một đợt tải lớn hơn lưu lượng bình thường. Nạp key ưu tiên theo batch và dừng khi nguồn bão hòa.

**Dùng TTL thay cho consistency design.** TTL không xử lý race condition, invalidation event bị mất hoặc quyền vừa bị thu hồi. Cần versioning, invalidation và freshness policy.

**Coi replica là bản sao hoàn hảo.** Replication lag có thể làm mất write gần nhất khi failover. Định lượng RPO và kiểm thử promotion.

**Cache chung giữa tenant hoặc user.** Key thiếu ngữ cảnh quyền có thể trả dữ liệu sai người. Thiết kế key theo tenant/policy và kiểm thử isolation.

**Không đối soát dữ liệu write-behind.** Cache loss có thể làm mất các write chưa flush. Dùng durable queue/outbox hoặc cơ chế persistence được kiểm chứng.

**Chỉ theo dõi hit ratio.** Hit ratio không thể hiện nguồn chính có bị bão hòa, dữ liệu có stale hay response có sai. Theo dõi cả ứng dụng, cache và nguồn chính.

## 21. Checklist kết thúc đánh giá

Trước khi ORR xác nhận hành vi cache đã sẵn sàng, hãy kiểm tra:

- Vai trò của cache và nguồn có thẩm quyền đã được xác định cho từng loại dữ liệu.
- Cache miss, cache unavailable, data loss và corruption được phân biệt.
- Chiến lược đọc/ghi và thời điểm xác nhận giao dịch đã rõ.
- TTL, maximum staleness, invalidation và versioning phù hợp ngữ nghĩa dữ liệu.
- Cache loss/cold start không tạo miss storm vượt capacity nguồn chính.
- Coalescing, jitter, warm-up, rate limit và bulkhead đã được kiểm thử.
- Read-only, stale fallback, bypass và fail-closed có giới hạn cụ thể.
- Replication, persistence, failover và snapshot có RPO được hiểu rõ.
- Cache key giữ đúng tenant/user/authorization context.
- Dashboard và alert theo dõi hit/miss, eviction, latency, DB load, stale age và warm-up.
- Runbook nêu quyền thao tác, bảo vệ nguồn chính, phục hồi và reconciliation.
- Các kịch bản cache rỗng, mất kết nối, hot key, failover và recovery đã được diễn tập.
- Rủi ro còn lại có owner, thời hạn và quyết định chấp nhận đúng thẩm quyền.

Cache chỉ giúp tăng hiệu năng khi hệ thống vẫn kiểm soát được hành vi lúc cache không tồn tại. Khi dữ liệu có nguồn chuẩn, fallback có giới hạn, nguồn chính được bảo vệ và quá trình warm-up/đối soát đã được kiểm chứng, cache outage có thể được xử lý như một chế độ suy giảm có thể dự đoán thay vì trở thành sự cố lan rộng.
