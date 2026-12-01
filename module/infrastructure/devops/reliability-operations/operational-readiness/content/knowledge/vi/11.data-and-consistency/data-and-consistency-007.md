# Thiết kế bộ nhớ đệm cùng quy tắc hết hạn và làm mới

Bộ nhớ đệm (cache) giúp giảm thời gian phản hồi và tải lên hệ thống dữ liệu gốc bằng cách giữ bản sao của dữ liệu thường được đọc. Tuy nhiên, cache cũng tạo thêm một bản dữ liệu có thể cũ, có thể bị mất hoặc không đồng bộ với nguồn chính. Nếu không xác định rõ dữ liệu nào được phép cache, cache tồn tại bao lâu, khi nào phải làm mới và cách xử lý khi cập nhật thất bại, một tối ưu hiệu năng có thể trở thành nguyên nhân trả dữ liệu sai hoặc làm hệ thống quá tải khi cache hết hạn đồng loạt.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, thiết kế cache là một phần của năng lực duy trì hiệu năng và tính nhất quán khi vận hành production. Mỗi cache cần có mục đích, nguồn dữ liệu có thẩm quyền, quy tắc hết hạn, cơ chế làm mới, owner, chỉ số theo dõi và runbook. Operational Readiness Review (ORR) cần xác minh các quy tắc này phù hợp với mức độ mới của dữ liệu mà nghiệp vụ chấp nhận và hệ thống có thể tiếp tục hoạt động an toàn khi cache chậm, mất kết nối hoặc chứa dữ liệu cũ.

## 1. Cache là bản sao có mục đích, không phải nguồn dữ liệu gốc

Cache lưu một bản sao hoặc kết quả đã tính toán để lần truy cập sau nhanh hơn. Nguồn dữ liệu gốc (source of truth) vẫn là hệ thống có thẩm quyền quyết định giá trị đúng, chẳng hạn database giao dịch, service sở hữu dữ liệu hoặc một hệ thống nghiệp vụ chuyên biệt.

Ví dụ, trang sản phẩm có thể cache thông tin mô tả và hình ảnh trong vài phút; giá tồn kho cần được cập nhật thường xuyên hơn; trạng thái thanh toán hoặc quyền truy cập có thể không phù hợp để phục vụ từ cache cũ. Cùng một ứng dụng vì vậy có thể cần nhiều chính sách cache khác nhau theo loại dữ liệu.

Cache thường giúp:

- Giảm latency cho dữ liệu được đọc lặp lại.
- Giảm số truy vấn và tải lên database hoặc dịch vụ phụ thuộc.
- Hấp thụ burst ngắn và giảm công việc tính toán lặp.
- Giảm lưu lượng đến dịch vụ ngoài hoặc CDN.
- Tạo khả năng phục vụ dữ liệu cũ có giới hạn khi nguồn chính tạm thời không sẵn sàng, nếu nghiệp vụ cho phép.

Cache đồng thời tạo ra các rủi ro:

- Dữ liệu cũ được trả sau khi nguồn chính đã thay đổi.
- Nhiều bản sao ở các lớp cache có thời điểm hết hạn khác nhau.
- Cache miss hoặc hết hạn đồng loạt làm tải dồn về nguồn chính.
- Cache bị mất hoặc không truy cập được khiến database quá tải.
- Key thiết kế sai làm lẫn dữ liệu giữa tenant, người dùng hoặc quyền truy cập.
- Cache tăng không kiểm soát gây hết bộ nhớ, eviction hoặc chi phí lớn.

Vì vậy, câu hỏi đầu tiên không phải “dùng Redis hay cache nào?” mà là “dữ liệu này có thể cũ đến mức nào, ai quyết định điều đó và ứng dụng phải làm gì khi cache không đáp ứng được?”.

## 2. Chọn dữ liệu phù hợp để cache

Không phải dữ liệu đọc nhiều đều nên cache. Cần cân nhắc tần suất đọc, chi phí lấy lại, tốc độ thay đổi, mức độ chấp nhận dữ liệu cũ và tác động nếu dữ liệu sai.

### 2.1. Đánh giá theo đặc tính dữ liệu

| Đặc tính | Dấu hiệu phù hợp để cache | Câu hỏi cần trả lời |
|---|---|---|
| Tần suất đọc | Được đọc lặp lại nhiều lần | Tỷ lệ đọc/ghi có đủ cao để giảm tải không? |
| Chi phí tính toán hoặc truy vấn | Tạo kết quả tốn CPU, I/O hoặc nhiều lần gọi dependency | Cache có rẻ hơn việc tính lại không? |
| Độ ổn định | Ít thay đổi hoặc có thể chấp nhận độ trễ cập nhật | Dữ liệu được phép cũ tối đa bao lâu? |
| Khả năng tái tạo | Có thể lấy lại từ source of truth | Nếu cache mất, có thể dựng lại an toàn không? |
| Phạm vi chia sẻ | Nhiều request có thể dùng chung cùng một giá trị | Key có thể phân biệt tenant, locale và quyền không? |
| Độ nhạy cảm | Dữ liệu không cần lưu lâu hoặc có kiểm soát bảo vệ phù hợp | Có được phép lưu trong cache và ở vị trí đó không? |

Những ứng viên thường phù hợp gồm metadata sản phẩm, cấu hình công khai, danh mục, kết quả truy vấn tổng hợp, dữ liệu tham chiếu ít thay đổi, nội dung tĩnh, session theo chính sách bảo mật và kết quả tính toán có thể tái tạo.

Những dữ liệu cần thận trọng gồm số dư tài khoản, trạng thái thanh toán, tồn kho có cạnh tranh cao, quyền truy cập, dữ liệu cá nhân, dữ liệu có yêu cầu xóa hoặc các quyết định nghiệp vụ cần nhất quán mạnh. Có thể cache một phần dữ liệu này, nhưng phải định nghĩa rõ consistency model, thời gian sống và nơi xác minh cuối cùng.

### 2.2. Ước lượng lợi ích trước khi thêm cache

Đo baseline trước khi triển khai:

- Latency và throughput của truy vấn hoặc dependency.
- Tỷ lệ đọc/ghi và mức lặp lại của cùng một key.
- CPU, I/O, connection và chi phí truy vấn ở nguồn gốc.
- Số lượng key, kích thước value và tốc độ tăng dữ liệu.
- Mức độ thay đổi dữ liệu và tác động khi đọc phiên bản cũ.

Một cache có hit ratio cao nhưng giữ dữ liệu ít giá trị hoặc khó invalidation có thể tăng độ phức tạp mà không tạo lợi ích tương xứng. Đánh giá theo latency người dùng, tải nguồn gốc và chi phí vận hành, không chỉ theo tỷ lệ hit.

### 2.3. Xác định mức độ mới dữ liệu theo nghiệp vụ

Đặt câu hỏi cụ thể:

- Người dùng có thể nhìn thấy dữ liệu cũ tối đa bao lâu?
- Nếu một cập nhật vừa được xác nhận, request tiếp theo của chính người cập nhật có phải nhìn thấy giá trị mới không?
- Dữ liệu cũ có thể gây mất tiền, bán vượt tồn kho, cấp quyền sai hoặc vi phạm chính sách không?
- Khi source of truth không truy cập được, có được phép phục vụ giá trị cũ không?
- Có sự kiện nào buộc phải invalidation ngay, bất kể TTL chưa hết?

Kết quả cần được diễn đạt thành một yêu cầu freshness có thể kiểm tra, ví dụ “danh mục sản phẩm có thể trễ tối đa 5 phút”, “người dùng phải thấy thay đổi hồ sơ của chính mình ở lần đọc kế tiếp” hoặc “trạng thái thanh toán phải được xác minh từ nguồn giao dịch trước khi xác nhận đơn”.

## 3. Chọn phạm vi và tầng cache

Cache có thể nằm ở client, CDN, reverse proxy, process ứng dụng hoặc một dịch vụ cache dùng chung. Mỗi tầng có phạm vi chia sẻ, độ trễ, quyền kiểm soát và rủi ro khác nhau.

### 3.1. Các tầng thường gặp

| Tầng cache | Phạm vi | Ví dụ sử dụng | Điểm cần chú ý |
|---|---|---|---|
| Browser/client cache | Một thiết bị hoặc ứng dụng client | Ảnh, CSS, nội dung tĩnh, dữ liệu client được phép lưu | Cache có thể tồn tại sau logout hoặc chuyển người dùng trên cùng thiết bị |
| CDN/edge cache | Nhiều người dùng tại một khu vực hoặc edge location | Nội dung tĩnh, trang công khai, API response được phép chia sẻ | Cache key, header, purge và dữ liệu cá nhân phải được kiểm soát |
| Reverse proxy/API gateway | Nhiều request đi qua gateway | Response công khai hoặc dữ liệu tham chiếu | Phải hiểu cache directive, authorization và vary theo header |
| In-process cache | Trong một process/instance | Metadata, object đã tính toán, cấu hình cục bộ | Mỗi instance có bản riêng; invalidation phân tán khó hơn |
| Distributed cache | Nhiều instance dùng chung | Session, kết quả truy vấn, dữ liệu chia sẻ | Thêm dependency mạng, cluster, quota và failure mode |
| Database/materialized view | Gần nguồn dữ liệu | Kết quả truy vấn hoặc tổng hợp được lưu sẵn | Cần quản lý refresh, lag và tính nhất quán của view |

Một ứng dụng có thể dùng nhiều tầng. Ví dụ, CDN cache ảnh sản phẩm, in-process cache giữ metadata ngắn hạn và distributed cache giữ kết quả truy vấn dùng chung. Khi có nhiều tầng, phải xác định TTL và invalidation xuyên tầng; xóa ở L2 không tự động xóa L1 hoặc browser cache nếu không có cơ chế thông báo.

### 3.2. In-process và distributed cache

**In-process cache** có latency thấp, không cần gọi mạng và thường đơn giản để đọc. Tuy nhiên, mỗi instance có bản sao riêng. Nếu có 10 instance, một thao tác invalidation chỉ tác động một instance sẽ để lại 9 bản cũ. Cache cũng mất khi process restart và bộ nhớ cache cạnh tranh với heap của ứng dụng.

**Distributed cache** chia sẻ dữ liệu giữa nhiều instance và hỗ trợ invalidation tập trung hơn. Đổi lại, nó trở thành một dependency mạng: cần quản lý latency, timeout, authentication, TLS, capacity, replication, failover và hành vi khi cache không truy cập được.

Lựa chọn phụ thuộc vào yêu cầu freshness, quy mô, chi phí và blast radius. Có thể dùng L1 local cache cho dữ liệu ít nhạy cảm, TTL rất ngắn và L2 distributed cache cho bản dùng chung; nhưng cần chấp nhận và kiểm soát độ trễ invalidation giữa hai tầng.

### 3.3. Thiết kế cache key

Key xác định chính xác một giá trị cache. Key không đầy đủ có thể làm trả dữ liệu của tenant hoặc người dùng này cho tenant hoặc người dùng khác.

Một key nên phản ánh mọi yếu tố làm thay đổi kết quả:

- Tên miền dữ liệu hoặc loại tài nguyên.
- Tenant hoặc account scope nếu dữ liệu được phân vùng.
- Định danh bản ghi hoặc truy vấn.
- Locale, currency hoặc phiên bản schema nếu có ảnh hưởng.
- Nhóm quyền hoặc phạm vi dữ liệu nếu response phụ thuộc authorization.
- Phiên bản thuật toán hoặc cấu trúc value khi cần nâng cấp.

Ví dụ:

```text
catalog:v3:tenant-42:locale-vi:product-981
profile:v2:tenant-42:user-7301
pricing:v4:tenant-42:currency-VND:segment-retail:item-981
```

Đây là key minh họa. Không đưa password, access token, session secret hoặc dữ liệu cá nhân trực tiếp vào key. Nếu cần định danh từ giá trị nhạy cảm, dùng mã định danh nội bộ hoặc hash phù hợp và kiểm soát khả năng suy đoán. Cần canonicalize tham số truy vấn để hai request tương đương không tạo nhiều key khác nhau ngoài ý muốn.

### 3.4. Value, serialization và schema version

Cache value cần có định dạng ổn định, kích thước hợp lý và phiên bản schema khi cấu trúc có thể thay đổi. Một cách đóng gói hữu ích là lưu `value`, `source_version`, `created_at` hoặc `refreshed_at`, và `schema_version`.

Không nên lưu object serialized phụ thuộc vào một phiên bản runtime hoặc thư viện mà không có kế hoạch tương thích. Khi rollout phiên bản mới, ứng dụng cũ và mới có thể cùng đọc cache; cần hỗ trợ schema tương thích, dùng key namespace mới hoặc chủ động xóa cache trong một đợt có kiểm soát.

## 4. Chọn cache pattern theo đường đọc và đường ghi

Cache pattern mô tả ứng dụng lấy dữ liệu từ cache và source of truth như thế nào. Mỗi pattern có cách xử lý lỗi và consistency khác nhau.

### 4.1. Cache-aside (lazy loading)

Ứng dụng tự kiểm tra cache. Nếu có dữ liệu hợp lệ thì trả về; nếu miss hoặc hết hạn thì đọc source of truth, ghi kết quả vào cache rồi trả về.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application
    participant K as Cache
    participant D as Source of truth
    C->>A: Request dữ liệu
    A->>K: GET key
    alt Cache hit
        K-->>A: Cached value
    else Cache miss/expired
        K-->>A: Miss
        A->>D: Read current value
        D-->>A: Value + source version
        A->>K: SET value với TTL
    end
    A-->>C: Response
```

Ưu điểm:

- Chỉ cache dữ liệu thực sự được truy cập.
- Ứng dụng chủ động kiểm soát thời điểm đọc nguồn và ghi cache.
- Dễ áp dụng với database hoặc service hiện có.

Rủi ro:

- Cache miss làm tăng latency do phải đọc nguồn.
- Nhiều request miss cùng key có thể cùng truy vấn nguồn (cache stampede).
- Cache có thể được ghi bằng dữ liệu cũ nếu có race giữa đọc nguồn và invalidation.
- Giá trị ít được truy cập có thể không bao giờ được cache, nhưng giá trị cũ vẫn có thể tồn tại đến TTL nếu không invalidation.

Cache-aside thường phù hợp cho dữ liệu đọc nhiều, chấp nhận được một khoảng eventual consistency và có thể lấy lại từ nguồn.

### 4.2. Read-through

Ứng dụng đọc qua một lớp cache. Khi miss, chính lớp cache chịu trách nhiệm lấy dữ liệu từ nguồn và lưu lại trước khi trả về. Pattern này gom logic cache vào một adapter hoặc provider, giúp caller ít phải biết chi tiết.

Read-through hữu ích khi nhiều ứng dụng cần cùng một quy tắc đọc. Cần xác định rõ cache provider xử lý timeout, lỗi nguồn, serialization, TTL và concurrency ra sao. Không nên giả định read-through tự giải quyết invalidation của dữ liệu vừa được ghi.

### 4.3. Write-through

Khi ghi, ứng dụng hoặc cache layer cập nhật source of truth và cache theo một quy trình đồng bộ. Mục tiêu là lần đọc tiếp theo thấy bản cache mới sau khi thao tác ghi hoàn tất.

Ưu điểm là dữ liệu cache thường được làm mới ngay ở đường ghi. Nhược điểm là thao tác ghi có thể chậm hơn và cập nhật database cùng cache không mặc nhiên là một transaction nguyên tử. Nếu database commit thành công nhưng cache update thất bại, hệ thống phải có cách retry hoặc invalidation. Nếu cache update trước rồi database thất bại, cache có thể chứa dữ liệu chưa được commit.

### 4.4. Write-around

Đường ghi cập nhật source of truth nhưng bỏ qua cache. Cache được làm mới khi có lần đọc tiếp theo. Pattern này tránh đưa mọi dữ liệu ghi vào cache, đặc biệt khi dữ liệu chỉ được ghi một lần rồi ít khi đọc.

Sau write-around, cần invalidation key cũ hoặc dùng versioned key để lần đọc tiếp theo không nhận bản cũ. Nếu không, cache vẫn có thể trả giá trị trước khi ghi cho đến khi TTL hết.

### 4.5. Write-behind (write-back)

Ứng dụng ghi vào cache trước, sau đó một worker đồng bộ thay đổi về source of truth bất đồng bộ. Pattern này có thể giảm latency ghi và gom nhiều thay đổi, nhưng tạo rủi ro mất dữ liệu nếu cache hoặc hàng đợi đồng bộ bị mất trước khi ghi bền vững.

Chỉ dùng write-behind khi nghiệp vụ chấp nhận độ trễ ghi và có cơ chế durable queue/log, retry, idempotency, ordering, reconciliation và cảnh báo backlog. Không nên dùng làm mặc định cho thanh toán, số dư hoặc dữ liệu không được phép mất.

### 4.6. So sánh nhanh các pattern

| Pattern | Đường đọc | Đường ghi | Điểm mạnh | Rủi ro chính |
|---|---|---|---|---|
| Cache-aside | Ứng dụng đọc cache, miss thì đọc nguồn | Thường ghi nguồn rồi invalidate cache | Đơn giản, kiểm soát rõ | Stampede và race khi fill/invalidate |
| Read-through | Cache layer tự nạp khi miss | Tùy pattern ghi | Caller đơn giản, gom logic đọc | Phụ thuộc vào provider và policy của cache layer |
| Write-through | Đọc cache | Cập nhật nguồn và cache đồng bộ theo luồng | Bản cache mới sẵn sàng sau ghi thành công | Ghi chậm và lỗi cập nhật chéo hệ thống |
| Write-around | Cache miss thì đọc nguồn | Ghi nguồn, bỏ qua cache | Không cache dữ liệu ghi ít được đọc | Phải invalidation bản cũ |
| Write-behind | Đọc cache | Cache nhận trước, nguồn cập nhật sau | Ghi nhanh, có thể gom batch | Mất dữ liệu, lag và ordering nếu thiết kế yếu |

Không có pattern tốt nhất cho mọi loại dữ liệu. Chọn theo yêu cầu freshness, độ quan trọng của dữ liệu, tỷ lệ đọc/ghi và khả năng khôi phục.

## 5. Thiết kế quy tắc hết hạn

TTL (time to live) quy định khoảng thời gian một entry được xem là còn hiệu lực kể từ một mốc xác định. TTL là một chính sách freshness và capacity, không chỉ là tham số để giảm số lượng key.

### 5.1. TTL cố định

TTL cố định bắt đầu từ lúc entry được tạo hoặc làm mới. Sau thời gian đó, entry được xem là hết hạn và lần đọc tiếp theo phải nạp lại hoặc áp dụng một chiến lược stale phù hợp.

Ví dụ, metadata danh mục có thể dùng TTL vài phút; cấu hình tham chiếu có thể dùng TTL dài hơn nếu có invalidation theo sự kiện. Các giá trị chỉ là ví dụ: TTL thật phải dựa trên tần suất thay đổi và mức dữ liệu cũ nghiệp vụ chấp nhận.

### 5.2. TTL trượt (sliding expiration) và time-to-idle

Với sliding expiration, thời gian hết hạn được gia hạn mỗi khi entry được truy cập. Một số cache gọi chính sách tương tự là time-to-idle (TTI): entry hết hạn nếu không được truy cập trong một khoảng thời gian.

Ưu điểm là giữ dữ liệu nóng và loại bỏ dữ liệu ít dùng. Rủi ro là một key được truy cập liên tục có thể tồn tại rất lâu dù nguồn đã thay đổi. Nếu dùng sliding expiration, nên kết hợp giới hạn tuổi tuyệt đối (maximum age) hoặc invalidation theo sự kiện để không kéo dài dữ liệu cũ vô hạn.

### 5.3. Hết hạn tuyệt đối

Absolute expiration xác định một thời điểm hết hạn cụ thể, ví dụ nội dung khuyến mãi hết hiệu lực lúc 23:59 UTC hoặc token metadata hết hạn theo thời gian xác định. Chính sách này hữu ích khi dữ liệu có deadline nghiệp vụ.

Phải thống nhất timezone, xử lý đồng hồ lệch và hành vi khi thời điểm hết hạn đã qua. Với dữ liệu có hiệu lực theo lịch, không nên chỉ dùng TTL tương đối nếu ứng dụng cần tuân thủ một thời điểm kết thúc cố định.

### 5.4. TTL theo loại dữ liệu

TTL nên phản ánh:

- Tốc độ thay đổi thực tế của dữ liệu.
- Mức độ mới cần thiết cho người dùng hoặc nghiệp vụ.
- Chi phí đọc lại từ source of truth.
- Khả năng invalidation khi có sự kiện ghi.
- Hậu quả nếu dữ liệu cũ được phục vụ.
- Dung lượng cache và tốc độ tạo key.

Không nên dùng một TTL toàn cục cho catalog, tồn kho, session, permission và dữ liệu giao dịch. Mỗi nhóm có thể có freshness objective khác nhau.

### 5.5. Thêm jitter để tránh hết hạn đồng loạt

Nếu hàng triệu key được tạo cùng thời điểm với TTL giống nhau, chúng có thể hết hạn cùng lúc và tạo tải đột biến lên nguồn. TTL jitter thêm một độ lệch ngẫu nhiên có giới hạn:

\[
TTL_{effective}=TTL_{base}+J
\]

Trong đó (J) được chọn trong một khoảng nhỏ, có thể dương hoặc âm tùy chính sách. Ví dụ, TTL cơ sở 300 giây có thể được phân tán quanh giá trị đó trong một khoảng đã định để tránh đồng bộ thời điểm hết hạn. Không dùng jitter nếu dữ liệu phải hết hạn trước một deadline nghiệp vụ chính xác; khi đó cần giữ absolute expiry và chỉ phân tán refresh sớm.

### 5.6. Hết hạn và eviction là hai việc khác nhau

TTL quyết định khi nào entry không còn hợp lệ theo freshness policy. Eviction là việc cache loại bỏ entry để giải phóng bộ nhớ, ví dụ khi đạt giới hạn dung lượng theo LRU, LFU hoặc chính sách khác.

Entry có thể bị eviction trước TTL do thiếu bộ nhớ. Ngược lại, entry đã hết hạn có thể được thu hồi vật lý theo cơ chế lazy hoặc background của cache engine. Ứng dụng phải xem entry đã hết hạn là không hợp lệ kể cả khi bộ nhớ vật lý chưa được thu hồi.

Không dựa vào TTL để thay thế capacity planning. Cần giới hạn kích thước value, số key, tổng memory, eviction policy và theo dõi eviction rate. Nếu key nóng bị eviction liên tục, hit ratio có thể giảm và tải nguồn tăng.

## 6. Làm mới cache và phục vụ dữ liệu cũ có kiểm soát

Hết hạn chỉ xác định entry không còn được coi là mới theo policy. Làm mới (refresh) xác định khi nào và bằng cách nào lấy dữ liệu mới từ nguồn.

### 6.1. Lazy refresh khi có cache miss

Với cache-aside cơ bản, request đầu tiên sau khi hết TTL đọc source of truth rồi nạp cache. Cách này đơn giản và không tốn tài nguyên refresh cho key ít được dùng.

Nhược điểm là request đầu tiên chịu latency của cache miss. Nếu nhiều request cùng đến, tất cả có thể truy vấn nguồn. Cần kết hợp single-flight, lock có lease hoặc cơ chế chống stampede theo key.

### 6.2. Refresh chủ động trước khi hết hạn

Một job hoặc worker làm mới key trước khi TTL hết. Cách này phù hợp với dữ liệu nóng, dữ liệu được biết trước sẽ cần vào giờ cao điểm hoặc dữ liệu có thể lấy trước theo lịch.

Refresh chủ động cần giới hạn concurrency, rate và thời gian chạy. Không nên refresh toàn bộ key cùng lúc. Có thể ưu tiên key nóng, key quan trọng hoặc key sắp hết hạn; key ít dùng để lazy load khi có request.

### 6.3. Stale-while-revalidate

Stale-while-revalidate (SWR) cho phép trả bản cũ trong một khoảng stale window trong khi một request nền làm mới dữ liệu. Mục tiêu là giảm latency cho người dùng mà vẫn cập nhật cache.

Một entry có thể có hai mốc:

- **Fresh TTL:** thời gian entry được xem là mới.
- **Stale window:** khoảng thời gian sau fresh TTL mà entry cũ vẫn có thể được phục vụ trong lúc refresh.

Sau stale window, entry không còn được phép phục vụ và cần đọc nguồn hoặc trả lỗi phù hợp. SWR chỉ phù hợp khi dữ liệu cũ vẫn an toàn cho nghiệp vụ. Không dùng mặc định cho quyền truy cập, trạng thái thanh toán hoặc dữ liệu mà một giá trị cũ có thể gây hậu quả nghiêm trọng.

### 6.4. Stale-if-error

Stale-if-error cho phép dùng bản cũ khi source of truth tạm thời lỗi, nhưng chỉ trong giới hạn đã phê duyệt. Cần phân biệt lỗi nguồn tạm thời với lỗi nghiệp vụ, quyền truy cập hoặc dữ liệu không còn hợp lệ.

Ví dụ, danh mục sản phẩm có thể tiếp tục hiển thị bản cũ trong thời gian ngắn khi catalog service gián đoạn. Tuy nhiên, bước xác nhận giá cuối cùng hoặc tồn kho trước khi đặt hàng có thể cần kiểm tra nguồn chính.

### 6.5. Refresh-ahead

Refresh-ahead dự đoán key sắp được truy cập hoặc sắp hết hạn và làm mới trước. Có thể dùng cho dữ liệu rất nóng, nhưng cần tránh refresh quá nhiều key không còn nhu cầu. Dựa trên hit rate, thời điểm hết hạn và chi phí truy vấn để chọn ứng viên.

### 6.6. Quy tắc quyết định fresh, stale hay source

Một chính sách có thể biểu diễn như sau:

```text
Nếu entry còn trong fresh TTL:
    trả cache
Nếu entry đã stale nhưng còn trong stale window và dữ liệu được phép cũ:
    trả stale, kích hoạt một refresh duy nhất
Nếu entry hết stale window hoặc không được phép stale:
    đọc source of truth
    nếu đọc thành công: cập nhật cache và trả giá trị mới
    nếu đọc thất bại: áp dụng fallback/error policy của nghiệp vụ
```

Đây là logic khái niệm. Hệ thống thật cần xử lý concurrency, timeout, lock expiry, lỗi refresh và trạng thái entry bị xóa trong lúc request đang chạy.

## 7. Invalidation khi dữ liệu nguồn thay đổi

TTL giới hạn tuổi dữ liệu nhưng không thay thế invalidation khi nghiệp vụ yêu cầu cập nhật nhanh. Invalidation làm cho entry không còn được sử dụng sau một sự kiện thay đổi.

### 7.1. Ghi nguồn rồi xóa cache

Một cách phổ biến với cache-aside:

1. Ghi thay đổi vào source of truth.
2. Chờ transaction commit thành công.
3. Invalidate key hoặc nhóm key liên quan.
4. Lần đọc tiếp theo nạp giá trị mới.

Không invalidate trước khi transaction commit nếu thao tác nguồn có thể thất bại, vì request có thể nạp lại giá trị cũ trong lúc dữ liệu chưa được commit. Tuy nhiên, ghi nguồn rồi xóa cache vẫn có race condition nếu một request đang đọc giá trị cũ và ghi nó vào cache sau khi invalidation xảy ra.

### 7.2. Race giữa cache fill và invalidation

Ví dụ:

1. Request A cache miss và đọc giá trị phiên bản 10 từ database.
2. Request B cập nhật database lên phiên bản 11 rồi xóa cache.
3. Request A hoàn tất chậm và ghi giá trị phiên bản 10 vào cache.
4. Request C đọc cache và nhận dữ liệu cũ.

TTL ngắn có thể giới hạn thời gian tồn tại của lỗi nhưng không loại bỏ race. Với dữ liệu quan trọng, có thể dùng version/generation trong key, so sánh source version trước khi ghi cache, fencing token hoặc một cơ chế đồng bộ phù hợp. Nếu yêu cầu read-after-write nghiêm ngặt, request của người vừa ghi có thể đọc trực tiếp nguồn hoặc mang version tối thiểu cần thấy.

### 7.3. Invalidation theo sự kiện

Khi dữ liệu thay đổi, hệ thống nguồn phát sự kiện như `ProductUpdated` hoặc `PriceChanged`; consumer nhận sự kiện và xóa hoặc cập nhật key tương ứng.

Sự kiện cần có:

- Định danh entity và phạm vi tenant.
- Version hoặc sequence để phát hiện sự kiện cũ đến muộn.
- Event ID để xử lý idempotent.
- Thời điểm phát sinh và loại thay đổi.
- Quy tắc retry, dead-letter và quan sát lag.

Nếu sự kiện được gửi sau khi database commit nhưng ứng dụng chết trước khi publish, cache có thể không được invalidation. Transactional outbox giúp ghi sự kiện vào cùng transaction với thay đổi nguồn; một publisher riêng gửi sự kiện sau đó. Consumer phải xử lý trùng lặp và sự kiện đến sai thứ tự.

### 7.4. Invalidation theo tag, namespace hoặc generation

Khi một thay đổi ảnh hưởng nhiều key, xóa từng key có thể tốn kém hoặc không đầy đủ. Có thể dùng tag, namespace version hoặc generation:

- Mỗi key thuộc một nhóm hoặc tag.
- Khi dữ liệu nhóm thay đổi, tăng generation hoặc đánh dấu tag invalid.
- Key mới dùng generation mới; key cũ không còn được truy cập và sẽ được thu hồi theo TTL/eviction.

Phương pháp này hữu ích khi khó liệt kê toàn bộ key liên quan. Cần kiểm soát metadata tag/generation để tránh tạo một điểm nghẽn hoặc làm mất khả năng invalidation.

### 7.5. Invalidation nhiều tầng

Nếu có browser, CDN, gateway, L1 local và L2 distributed cache, phải xác định tầng nào nhận sự kiện và cách propagation. Ví dụ, xóa L2 không tự động xóa object trong L1 của từng instance. Có thể dùng pub/sub invalidation, TTL ngắn cho L1, versioned key hoặc bỏ L1 với dữ liệu cần freshness cao.

Với CDN, cần quy định cache-control, surrogate key/tag, purge API và thời gian propagation. Không cache response riêng tư ở edge nếu cache key hoặc authorization không bảo đảm phân tách người dùng.

## 8. Ngăn các vấn đề thường gặp của cache

### 8.1. Cache stampede (thundering herd)

Stampede xảy ra khi một key nóng hết hạn và nhiều request đồng thời cùng đọc nguồn để nạp lại. Điều này tạo tải dồn vào database đúng lúc cache vừa mất entry.

Biện pháp:

- **Single-flight:** trong một process, chỉ một request nạp key; các request khác chờ kết quả dùng chung.
- **Distributed lock có lease:** một worker được quyền refresh key trong thời gian giới hạn; cần xử lý lock hết hạn và fencing để tránh worker cũ ghi đè.
- **Stale-while-revalidate:** tiếp tục trả bản stale an toàn trong khi một refresh chạy.
- **TTL jitter:** phân tán thời điểm hết hạn giữa các key.
- **Refresh-ahead:** làm mới key nóng trước khi hết hạn.
- **Giới hạn tải nguồn:** semaphore, rate limit hoặc bulkhead cho các lần cache miss.

Lock không nên giữ vô hạn. Nếu worker refresh chết, lease phải hết hạn để worker khác có thể tiếp tục. Nếu refresh hoàn tất sau khi lease đã hết và một worker mới đã ghi dữ liệu mới hơn, cần version/fencing để tránh ghi đè bằng kết quả cũ.

### 8.2. Cache penetration

Penetration xảy ra khi request liên tục hỏi các key không tồn tại hoặc không hợp lệ; cache không giữ được giá trị nên mỗi lần đều chạm nguồn.

Biện pháp:

- Validate input trước khi truy vấn nguồn.
- Negative caching cho kết quả “không tồn tại” với TTL ngắn và có giới hạn.
- Bloom filter hoặc cấu trúc kiểm tra membership khi tập dữ liệu lớn và có thể chấp nhận xác suất false positive.
- Rate limit và bảo vệ trước truy vấn bất thường.

Negative cache phải phân biệt “không tồn tại” với “nguồn đang lỗi”, “không có quyền” hoặc “timeout”. Không cache một lỗi tạm thời thành kết quả không tồn tại. TTL ngắn giúp bản ghi mới được tạo có thể xuất hiện sớm hơn; khi tạo bản ghi, cần invalidation negative key.

### 8.3. Cache avalanche

Avalanche xảy ra khi nhiều key cùng hết hạn hoặc cache node mất khả năng phục vụ, khiến lượng lớn request dồn về source of truth.

Biện pháp gồm TTL jitter, refresh theo batch có giới hạn, warm-up theo mức ưu tiên, capacity headroom, rate limit cache miss và fallback có kiểm soát. Khi cache cluster khởi động lại, không nên nạp đồng loạt mọi key nếu nguồn chính không đủ năng lực.

### 8.4. Hot key

Một key được truy cập với tần suất rất cao có thể làm một shard hoặc node quá tải dù tổng cache còn capacity. Có thể dùng local L1 cache ngắn hạn, replication/read replica, request coalescing, sharding phù hợp hoặc phân mảnh dữ liệu theo một chiều có ý nghĩa.

Không thêm suffix ngẫu nhiên vào key mà không có cách tổng hợp hoặc invalidation nhất quán; việc đó có thể nhân bản dữ liệu và làm tăng tải refresh.

### 8.5. Cache poisoning và key collision

Nếu đầu vào không được chuẩn hóa hoặc cache key không phản ánh quyền và tenant, dữ liệu sai có thể được lưu rồi trả cho nhiều request. Validate tham số, canonicalize key, phân tách namespace và không tin dữ liệu cache như bằng chứng authorization.

Quyền truy cập cần được xác minh theo chính sách hiện hành. Một response được cache từ request có quyền cao không được tái sử dụng cho người dùng quyền thấp chỉ vì URL giống nhau.

## 9. Xử lý cache chậm hoặc không khả dụng

Cache là một dependency và có thể gặp timeout, network partition, failover, eviction bất thường hoặc hết memory. Ứng dụng cần quy định hành vi khi cache không sẵn sàng.

### 9.1. Fail-open và fail-closed

**Fail-open** nghĩa là khi cache lỗi, ứng dụng tiếp tục đọc source of truth. Cách này phù hợp nếu nguồn đủ capacity và dữ liệu có thể lấy trực tiếp. Rủi ro là cache outage tạo tải lớn lên database.

**Fail-closed** nghĩa là ứng dụng từ chối hoặc không thực hiện thao tác nếu cache không khả dụng. Có thể cần cho một số hệ thống mà cache giữ state hoặc token có vai trò trong quyết định an toàn, nhưng phải phân biệt cache dữ liệu có thể tái tạo với kho lưu trữ bền vững. Không nên coi một cache thông thường là nơi lưu duy nhất dữ liệu quan trọng.

Chính sách có thể khác nhau theo luồng: danh mục có thể dùng stale fallback; xác nhận thanh toán cần kiểm tra nguồn giao dịch; session hoặc token cần tuân theo chính sách bảo mật và nguồn danh tính.

### 9.2. Bảo vệ source of truth khi cache outage

Nếu mọi request miss đều đổ về database, cache outage có thể gây cascading failure. Các biện pháp bảo vệ:

- Giới hạn concurrency và rate của truy vấn fallback.
- Bulkhead riêng cho request cache miss.
- Circuit breaker hoặc timeout cho cache và source.
- Admission control, queue hoặc trả lỗi quá tải khi vượt năng lực.
- Phục vụ stale data có giới hạn cho loại dữ liệu được phép.
- Warm-up cache theo batch và mức ưu tiên sau khi phục hồi.
- Giám sát database connection, CPU, latency và error rate trong suốt outage.

Không retry cache hoặc source liên tục mà không có backoff. Retry dồn dập có thể làm kéo dài outage và gây quá tải lần hai.

### 9.3. Không dùng cache làm nguồn dữ liệu bền vững nếu không có thiết kế tương ứng

Cache thường có thể eviction, flush hoặc mất dữ liệu khi node restart. Nếu ứng dụng dùng cache làm nơi ghi duy nhất, cần đánh giá lại liệu đó có thực sự là datastore bền vững và có backup, replication, durability, recovery, consistency và audit phù hợp hay không. Write-behind phải có durable log/queue và quy trình đối soát; một cache volatile đơn thuần không đủ để bảo đảm giao dịch.

## 10. Bảo mật và quyền riêng tư của dữ liệu cache

Cache có thể chứa dữ liệu cá nhân, session, response đã được phân quyền hoặc thông tin nội bộ. Việc dữ liệu được lưu tạm không làm giảm yêu cầu bảo vệ.

Kiểm soát cần xem xét:

- Phân loại dữ liệu trước khi cache; không lưu secret hoặc dữ liệu nhạy cảm nếu không có lý do và biện pháp được phê duyệt.
- Mã hóa khi truyền và khi lưu nếu nền tảng hoặc phân loại dữ liệu yêu cầu.
- Authentication, authorization và network isolation cho cache service.
- Phân tách key theo tenant, user hoặc quyền khi response phụ thuộc phạm vi truy cập.
- Không dùng cache hit để bỏ qua kiểm tra quyền hiện hành.
- TTL và xóa dữ liệu phù hợp với retention, logout, thu hồi quyền và yêu cầu xóa.
- Không ghi value nhạy cảm vào log, trace, metric label hoặc debug dump.
- Giới hạn quyền đọc cache và audit thao tác quản trị, flush hoặc export.

Với dữ liệu theo người dùng, cần xác định điều gì xảy ra khi logout, đổi quyền, khóa tài khoản hoặc xóa dữ liệu. Invalidation phải được thực hiện trên mọi tầng có thể chứa bản sao. TTL chỉ là lớp bảo vệ cuối cùng, không thay thế việc thu hồi ngay khi nghiệp vụ yêu cầu.

## 11. Ví dụ chính sách cache cho dịch vụ checkout

Giả sử checkout sử dụng danh mục sản phẩm, giá, tồn kho, thông tin hồ sơ và trạng thái giao dịch. Các loại dữ liệu này có yêu cầu freshness khác nhau.

| Dữ liệu | Chính sách tham khảo | Quy tắc làm mới/invalidation | Lý do |
|---|---|---|---|
| Tên và mô tả sản phẩm | TTL vài phút, có thể SWR | Invalidate khi `ProductUpdated` | Dữ liệu ít nhạy cảm với độ trễ ngắn |
| Ảnh sản phẩm | CDN TTL dài hơn, có versioned URL | URL mới khi nội dung thay đổi hoặc purge theo tag | Nội dung tĩnh, dễ version hóa |
| Giá hiển thị | TTL ngắn, lưu source version | Invalidate khi `PriceChanged`; xác minh lại lúc chốt đơn | Giá cũ có thể gây sai số tiền |
| Tồn kho hiển thị | TTL rất ngắn hoặc cập nhật theo event | Kiểm tra nguồn tại bước reserve/checkout | Tồn kho có cạnh tranh và thay đổi liên tục |
| Hồ sơ người dùng | Cache theo user/tenant, TTL phù hợp | Invalidate sau khi cập nhật hồ sơ hoặc quyền | Không được lẫn dữ liệu giữa người dùng |
| Trạng thái thanh toán | Không dựa vào cache cũ để xác nhận | Đọc nguồn giao dịch hoặc trạng thái có version mới nhất | Tránh xác nhận sai giao dịch |

Các TTL chỉ là ví dụ để minh họa sự khác nhau giữa các nhóm. Product Owner và Service Owner phải xác nhận mức dữ liệu cũ có thể chấp nhận; Development và Operations đo khả năng thực thi; Data/Security Owner xác nhận kiểm soát dữ liệu.

### Ví dụ cấu hình khai báo

```yaml
cache_policies:
  product_description:
    backend: distributed-cache
    ttl_seconds: 300
    stale_while_revalidate_seconds: 120
    refresh: on_demand
    invalidation_events:
      - ProductUpdated
    owner: catalog-service-owner

  displayed_price:
    backend: distributed-cache
    ttl_seconds: 30
    stale_while_revalidate_seconds: 0
    refresh: on_demand
    invalidation_events:
      - PriceChanged
    source_version_required: true
    owner: pricing-service-owner

  inventory_display:
    backend: distributed-cache
    ttl_seconds: 5
    stale_while_revalidate_seconds: 0
    refresh: event_driven
    verify_source_on_reservation: true
    owner: inventory-service-owner

  payment_status:
    cache_enabled: false
    source_of_truth: payment-ledger
    owner: payment-service-owner
```

Đây là ví dụ minh họa, không phải schema chuẩn của một cache engine. Cấu hình thật cần hỗ trợ đúng semantics TTL, stale window và event delivery; cần định nghĩa rõ đơn vị, xử lý lỗi và quyền thay đổi. Với giá hoặc tồn kho, bước xác nhận cuối cùng phải tuân theo yêu cầu nhất quán của nghiệp vụ, không chỉ dựa trên TTL.

### Luồng cập nhật giá

Khi giá sản phẩm thay đổi, pricing service commit giá mới và ghi sự kiện `PriceChanged` vào transactional outbox trong cùng transaction. Publisher gửi sự kiện; cache consumer xử lý idempotent, so sánh version và invalidate key giá liên quan. Request đọc sau đó nạp giá mới. Trong thời gian sự kiện chưa được xử lý, TTL ngắn giới hạn tuổi cache; bước chốt đơn vẫn xác minh giá và điều kiện áp dụng tại nguồn có thẩm quyền.

Nếu consumer bị dừng, outbox backlog và event lag phải được cảnh báo. Khi consumer phục hồi, cần xử lý sự kiện theo version để sự kiện cũ đến muộn không ghi đè dữ liệu mới. Nếu cần bảo đảm read-after-write cho người vừa cập nhật giá, response có thể mang version mới và request tiếp theo yêu cầu ít nhất version đó.

## 12. Quan sát và vận hành cache trong production

Không thể đánh giá cache chỉ bằng hit ratio. Một cache có hit ratio cao nhưng trả dữ liệu quá cũ hoặc lẫn tenant vẫn là cache không đạt yêu cầu.

### 12.1. Metric cần theo dõi

| Nhóm | Metric gợi ý | Câu hỏi vận hành |
|---|---|---|
| Hiệu quả | Hit, miss, hit ratio theo namespace/keyspace | Cache có giảm tải và latency đúng mục tiêu không? |
| Freshness | Entry age, stale served, source version lag, refresh age | Dữ liệu cũ đến mức nào và có vượt freshness objective không? |
| Refresh | Refresh success/failure, duration, concurrency, retry | Cache có được làm mới đúng hạn không? |
| Invalidation | Event lag, consumer error, invalidation count, dead-letter | Thay đổi nguồn có đến được cache không? |
| Stampede | Concurrent miss, lock contention, source query burst | Một key hết hạn có tạo tải dồn không? |
| Capacity | Memory, key count, value size, eviction, fragmentation | Cache có đủ dung lượng và eviction có bất thường không? |
| Availability | Timeout, connection error, failover, replication lag | Cache dependency có ổn định không? |
| Hiệu năng | Cache latency p95/p99, source latency, network | Cache có nhanh hơn và không tạo bottleneck mới không? |
| Bảo mật | Auth failures, access audit, flush/admin events | Quyền truy cập và thao tác quản trị có bất thường không? |

Nên phân biệt hit cho fresh entry với stale entry nếu có SWR. Theo dõi theo namespace hoặc loại dữ liệu để tìm nhóm có hit ratio thấp, refresh lỗi hoặc eviction cao. Tránh đưa raw cache key, user ID hoặc dữ liệu nhạy cảm vào metric label vì cardinality và quyền riêng tư.

### 12.2. Alert nên gắn với tác động

Ví dụ cảnh báo:

- Cache latency hoặc timeout vượt ngưỡng làm ảnh hưởng request.
- Hit ratio giảm đột ngột đồng thời source query rate tăng.
- Refresh failure hoặc event lag vượt freshness objective.
- Stale-served count tăng hoặc entry age vượt stale window.
- Memory gần giới hạn, eviction tăng hoặc key count tăng bất thường.
- Cache node failover hoặc replication lag vượt ngưỡng.
- Cache miss đồng thời tăng cao cho một namespace nóng.

Alert cần có owner, runbook, mức độ nghiêm trọng và hành động. Một tỷ lệ hit thấp tự nó chưa chắc là sự cố nếu dữ liệu vừa deploy hoặc workload thay đổi; nên kết hợp với source load, latency và freshness.

### 12.3. Runbook cho các tình huống phổ biến

**Cache chậm hoặc timeout:** xác định node/cluster, network, connection pool và latency theo namespace; kiểm tra source load trước khi chuyển toàn bộ request sang database; áp dụng rate limit hoặc giảm chức năng nếu cần.

**Hit ratio giảm đột ngột:** kiểm tra deploy, key schema, TTL, eviction, cache flush và thay đổi workload; xác định có cache cold start hay bug tạo key mới liên tục.

**Refresh/invalidation bị trễ:** kiểm tra outbox backlog, consumer lag, dead-letter và lỗi quyền; xử lý theo version, replay sự kiện idempotent và xác minh source/cache sau khi catch up.

**Cache stampede:** giảm tải cache miss, bật single-flight hoặc stale serving nếu an toàn, giới hạn truy vấn nguồn và refresh theo batch; tránh tăng đồng thời concurrency đến database.

**Dữ liệu sai hoặc lẫn tenant:** xác định keyspace, phạm vi ảnh hưởng và thời điểm; chặn đường phục vụ dữ liệu sai, invalidation các key liên quan, xác minh authorization và đánh giá yêu cầu ứng phó bảo mật nếu có rò rỉ dữ liệu.

**Cache đầy hoặc eviction bất thường:** kiểm tra key cardinality, value size, TTL, hot key và chính sách eviction; không flush toàn bộ cache nếu source of truth không đủ capacity để nạp lại đồng loạt.

## 13. Kiểm thử chính sách cache trước production

Kiểm thử cần xác nhận cả hiệu năng, freshness, concurrency và hành vi khi cache lỗi. Một bài kiểm thử chỉ chứng minh hit nhanh chưa đủ để chứng minh cache an toàn.

### 13.1. Kiểm thử chức năng và thời hạn

- Cache hit trả đúng giá trị và đúng tenant/authorization scope.
- Cache miss đọc source of truth và lưu đúng schema/version.
- TTL hết hạn khiến entry không còn được coi là fresh.
- Sliding expiration không kéo dài dữ liệu vượt maximum age.
- Absolute expiration tuân thủ thời điểm nghiệp vụ.
- Stale window chỉ áp dụng cho loại dữ liệu được phép.
- Negative cache phân biệt not-found với timeout hoặc lỗi nguồn.
- Invalidation làm key hoặc namespace đúng không còn được sử dụng.

### 13.2. Kiểm thử race và nhất quán

Tạo tình huống đồng thời: một request đọc cache miss, một request cập nhật nguồn, một consumer invalidation và một request khác đọc. Xác minh không có giá trị cũ được ghi lại sau invalidation theo yêu cầu consistency đã chọn.

Thử sự kiện trùng, đến sai thứ tự, đến muộn hoặc consumer restart. Xác minh event handler idempotent, version check hoạt động và backlog có thể được xử lý lại.

### 13.3. Kiểm thử tải và lỗi

- Nhiều request cùng miss một hot key.
- Hàng loạt key hết hạn cùng lúc.
- Cache node mất kết nối hoặc failover.
- Source of truth chậm hoặc lỗi khi cache miss.
- Cache memory đầy và eviction tăng.
- Refresh worker dừng hoặc xử lý backlog chậm.
- Cold start sau deploy hoặc cache flush.
- Tenant tạo burst hoặc gửi key cardinality cao.

Đo latency, source query rate, queue lag, freshness, memory và SLI/SLO. Đặt ngưỡng dừng để không làm ảnh hưởng môi trường dùng chung hoặc nguồn dữ liệu thật.

### 13.4. Kiểm thử bảo mật

Kiểm tra key có phân tách tenant và quyền; response riêng tư không bị cache công khai; logout hoặc revoke quyền làm invalidation đúng; dữ liệu nhạy cảm không xuất hiện trong log; cache admin credential có quyền tối thiểu; thao tác flush/export được audit.

## 14. Đưa thiết kế cache vào Operational Readiness Review

ORR cần xác minh cache có chính sách rõ và hành vi được kiểm thử. Bằng chứng nên liên kết với owner và môi trường production.

| Hạng mục | Bằng chứng cần có | Owner thường phù hợp |
|---|---|---|
| Mục đích và dữ liệu cache | Data inventory, source of truth, freshness objective | Service Owner / Data Owner |
| Cache architecture | Sơ đồ tầng cache, phạm vi chia sẻ, dependency và failure domain | Development / Platform |
| Cache key/schema | Quy tắc key, tenant scope, schema version và serialization | Application Owner |
| TTL/expiry | Policy theo loại dữ liệu, stale window, jitter và eviction | Application Owner / Operations |
| Refresh/invalidation | Job, event flow, outbox, consumer lag và retry policy | Data Owner / Development |
| Consistency | Mô hình eventual/read-after-write, versioning và race test | Service Owner / Development |
| Capacity | Memory, key cardinality, value size, throughput và headroom | Platform / Performance Engineering |
| Failure behavior | Cache outage, fallback, stampede và source protection test | Reliability / Operations |
| Security | Access policy, encryption, tenant isolation, retention và audit | Security / Data Owner |
| Observability | Dashboard, freshness metric, alert và runbook | Operations / Observability |
| Recovery | Warm-up, failover, restore/rebuild và kiểm soát cold start | Platform / Operations |

### Checklist readiness

- [ ] Source of truth và owner của từng nhóm dữ liệu đã được xác định.
- [ ] Freshness objective và mức stale tối đa được nghiệp vụ chấp nhận.
- [ ] Cache key bao gồm tenant, locale, version và authorization scope cần thiết.
- [ ] Cache pattern phù hợp với tỷ lệ đọc/ghi và yêu cầu nhất quán.
- [ ] TTL, absolute expiry, sliding expiry và stale window được định nghĩa rõ.
- [ ] TTL jitter, eviction và capacity limit phù hợp với quy mô.
- [ ] Refresh và invalidation có retry, idempotency, versioning và theo dõi lag.
- [ ] Đã kiểm thử race giữa cache fill và source update.
- [ ] Đã kiểm thử stampede, penetration, avalanche và hot key trong phạm vi phù hợp.
- [ ] Cache outage không làm source of truth vượt năng lực an toàn.
- [ ] Dữ liệu nhạy cảm, tenant isolation, quyền và retention được kiểm soát.
- [ ] Dashboard hiển thị hit/miss, freshness, refresh, invalidation, capacity và lỗi.
- [ ] Runbook có hành động cho cache chậm, stale data, miss storm, failover và rebuild.
- [ ] Có kế hoạch warm-up và phục hồi sau cold start hoặc cache flush.
- [ ] Các giới hạn, ngoại lệ và hành động còn mở có owner và thời hạn.

Nếu không thể chứng minh invalidation hoặc freshness cho dữ liệu quan trọng, cần giới hạn loại dữ liệu được cache, giảm stale window, yêu cầu xác minh nguồn ở bước nghiệp vụ cuối hoặc bổ sung kiểm thử trước khi xác nhận readiness.

## 15. Những sai lầm thường gặp

- **Dùng một TTL cho mọi dữ liệu:** danh mục, tồn kho, session và quyền có mức freshness khác nhau. Xây policy theo loại dữ liệu và tác động nghiệp vụ.
- **Coi TTL là cơ chế nhất quán duy nhất:** dữ liệu có thể cũ đến hết TTL. Dùng event invalidation hoặc versioning khi cần cập nhật nhanh.
- **Xóa cache trước khi nguồn commit:** request có thể nạp lại giá trị cũ. Xác định thứ tự ghi và xử lý race.
- **Cho rằng write-through là transaction nguyên tử:** database và cache thường không cùng transaction. Cần retry, outbox hoặc reconciliation.
- **Không có giới hạn queue refresh:** nhiều miss đồng thời tạo stampede. Dùng single-flight, lock có lease và giới hạn tải nguồn.
- **Sliding TTL không có maximum age:** key nóng có thể giữ dữ liệu cũ vô hạn. Kết hợp absolute bound hoặc invalidation.
- **Cache mọi response:** response phụ thuộc quyền hoặc tenant có thể bị chia sẻ sai. Thiết kế key và authorization scope đúng.
- **Dùng cache làm nơi lưu duy nhất:** eviction hoặc restart có thể làm mất dữ liệu. Dữ liệu quan trọng cần datastore bền vững.
- **Không tính eviction và memory:** TTL không bảo đảm cache còn đủ dung lượng. Theo dõi key count, value size và eviction.
- **Flush toàn bộ khi có dữ liệu sai:** có thể tạo avalanche lên source. Xác định namespace/key và invalidation có phạm vi.
- **Chỉ theo dõi hit ratio:** hit cao không bảo đảm freshness hoặc quyền riêng tư. Theo dõi stale age, invalidation lag và lỗi theo luồng.
- **Không thử cold start:** cache trống sau deploy hoặc failover có thể tạo tải nguồn lớn. Kiểm thử warm-up và admission control.

Thiết kế cache đáng tin cậy bắt đầu từ yêu cầu dữ liệu: nguồn nào có thẩm quyền, người dùng chấp nhận dữ liệu cũ bao lâu và điều gì phải xảy ra khi dữ liệu thay đổi. Khi cache pattern, TTL, refresh, invalidation, consistency, capacity và bảo mật được định nghĩa theo từng loại dữ liệu, đội phát triển và vận hành có thể giảm latency mà vẫn kiểm soát được dữ liệu cũ và rủi ro quá tải. Các phép thử, dashboard và runbook biến chính sách cache thành bằng chứng cụ thể để ORR quyết định dịch vụ đã sẵn sàng vận hành production hay chưa.
