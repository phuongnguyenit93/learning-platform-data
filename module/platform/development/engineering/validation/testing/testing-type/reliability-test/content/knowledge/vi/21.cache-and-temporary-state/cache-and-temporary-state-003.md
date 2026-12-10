# Cache stampede khi nhiều yêu cầu cùng tái tạo dữ liệu

Cache giúp giảm tải cho database và dependency bằng cách lưu tạm kết quả để nhiều request có thể đọc nhanh. Tuy nhiên, khi một cache key hết hạn hoặc bị mất cùng lúc có nhiều request cần dữ liệu đó, các request có thể đồng loạt truy vấn nguồn dữ liệu và cùng tái tạo giá trị. Hiện tượng này gọi là **cache stampede**. Nó có thể biến một lần cache miss bình thường thành một đợt tải đột biến lên database, làm tăng latency, cạn connection pool, kích hoạt retry dây chuyền và khiến dịch vụ suy giảm diện rộng.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Cache và trạng thái tạm, nội dung đi sâu vào cách cache stampede xuất hiện khi nhiều yêu cầu cùng tái tạo dữ liệu, cách nhận diện và giới hạn tác động, cũng như cách thiết kế thử nghiệm để xác minh hệ thống vẫn bảo vệ được dependency khi cache hết hạn, bị xóa hoặc không thể truy cập.

## 1. Cache stampede là gì?

Cache stampede xảy ra khi nhiều request cùng nhận cache miss cho một hoặc nhiều key có chi phí tái tạo cao, rồi đồng thời thực hiện cùng một công việc đọc hoặc tính toán ở nguồn. Ví dụ, một trang tổng hợp cần truy vấn nhiều bảng và tính toán trong 2 giây. Cache của trang này hết hạn. Nếu 2.000 request đến trong một khoảng ngắn và tất cả đều truy vấn database để tạo lại cùng kết quả, database có thể nhận 2.000 truy vấn nặng thay vì một truy vấn.

Một chuỗi sự kiện điển hình:

1. Một key đang được nhiều request đọc từ cache.
2. TTL của key hết hạn hoặc cache entry bị eviction.
3. Nhiều request đồng thời đọc cùng key và đều nhận miss.
4. Mỗi request gọi nguồn dữ liệu hoặc chạy phép tính tái tạo.
5. Tải lên dependency tăng đột ngột, làm truy vấn chậm hoặc timeout.
6. Request retry làm tăng tải thêm; các key khác cũng bắt đầu miss.
7. Dịch vụ có thể mất khả năng phục vụ cả request không liên quan đến key ban đầu.

Điểm nguy hiểm là cache stampede thường xảy ra đúng lúc cache không còn hấp thụ được tải. Nguồn dữ liệu phải chịu tải đồng thời từ những request vốn được kỳ vọng sẽ được phục vụ bằng cache.

### 1.1. Phân biệt cache stampede với cache miss thông thường

Cache miss đơn lẻ là hành vi bình thường: key chưa tồn tại, hết hạn hoặc không được cache; một request truy vấn nguồn và có thể lưu kết quả mới. Cache stampede là vấn đề đồng thời và khuếch đại: nhiều request cùng tái tạo cùng dữ liệu trong một khoảng thời gian ngắn.

| Tình huống | Đặc điểm | Tác động thường thấy |
|---|---|---|
| Cache miss thông thường | Một hoặc ít request tái tạo key | Tăng tải nhỏ, có thể nằm trong capacity |
| Cache stampede | Nhiều request đồng thời tái tạo cùng key | Tải nguồn tăng theo concurrency |
| Cache avalanche | Nhiều key hết hạn hoặc mất cùng lúc | Nhiều nhóm dữ liệu đồng loạt miss, tải tăng diện rộng |
| Cache penetration | Request liên tục hỏi key không tồn tại hoặc không cache được | Nguồn bị truy vấn lặp cho dữ liệu không có |
| Hot key | Một key có tỷ lệ truy cập rất cao | Một entry hoặc partition trở thành điểm nóng; khi miss có thể dẫn tới stampede |

Các hiện tượng có thể kết hợp. Ví dụ, một đợt deploy làm cache flush nhiều key (avalanche), trong đó một số key có traffic rất cao (hot key) và cùng tạo ra stampede.

## 2. Vì sao nhiều request cùng tái tạo một key?

### 2.1. TTL đồng nhất

Nếu nhiều key được tạo trong cùng một batch với TTL giống nhau, chúng có thể hết hạn gần như đồng thời. Nếu traffic tăng theo chu kỳ, nhiều request sẽ chạm vào các key đó cùng lúc.

Ví dụ, một tác vụ warm-up tạo cache cho 5.000 sản phẩm lúc 09:00 và tất cả entry có TTL 30 phút. Gần 09:30, một lượng lớn key hết hạn trong cùng khoảng. Nếu nhiều trang sản phẩm được truy cập thường xuyên, nguồn dữ liệu có thể nhận một burst lớn.

### 2.2. Một key có fan-in lớn

Một key có thể được nhiều endpoint hoặc nhiều người dùng cùng đọc. Ví dụ, cấu hình giá, danh sách quyền, metadata tenant hoặc dữ liệu dashboard tổng hợp. Khi key hết hạn, tất cả consumer có thể cùng tái tạo nó.

Fan-in cao khiến một key duy nhất có khả năng tạo tải lớn hơn nhiều key ít truy cập. Do đó, số lượng cache miss tổng chưa chắc phản ánh đúng rủi ro; cần đo số request miss theo key hoặc nhóm key nóng ở log/tracing có kiểm soát.

### 2.3. Cache cold start hoặc cache flush

Khi service restart, node mới được scale out, cache cluster failover hoặc cache bị flush, nhiều key không còn dữ liệu. Một lượng traffic bình thường có thể trở thành tải cold-cache lớn. Nếu tất cả instance cùng warm-up một danh sách key theo cùng thứ tự, chúng có thể tạo thêm burst truy vấn.

### 2.4. Lỗi nguồn dữ liệu làm cache không được tái tạo

Nếu database chậm hoặc lỗi trong lúc nhiều request cùng miss, các request có thể tiếp tục thử lại. Nếu mỗi retry lại truy vấn nguồn mà không có giới hạn, tải tăng ngay cả khi dependency đang mất khả năng phục vụ. Cache stampede có thể chuyển thành retry storm.

### 2.5. Nhiều instance không chia sẻ cơ chế phối hợp

Một service chạy 20 instance có thể dùng local cache riêng. Dù mỗi instance có singleflight nội bộ, cả 20 instance vẫn có thể cùng tái tạo một key, tạo 20 truy vấn nguồn. Nếu cache phân tán nhưng lock chỉ tồn tại trong bộ nhớ tiến trình, nó cũng không phối hợp được giữa các node.

## 3. Mô hình tải khi cache stampede xảy ra

Giả sử một key có (N) request đến trong khoảng thời gian ngắn. Nếu không có cơ chế phối hợp, mỗi request có thể phát một truy vấn nguồn. Khi đó số truy vấn tái tạo có thể tiến gần (N), tùy theo thời điểm đến, thời gian truy vấn và việc cache được ghi trước khi request khác kiểm tra.

Với cơ chế singleflight trong một tiến trình, các request đồng thời cho cùng key có thể cùng chờ một tác vụ tái tạo. Số truy vấn nguồn trong tiến trình đó giảm về gần 1 cho một đợt miss. Tuy nhiên, nếu có (M) instance độc lập, số truy vấn nguồn vẫn có thể tiến gần (M) cho cùng một đợt miss.

Ví dụ minh họa:

| Cấu hình | Request đồng thời | Số instance | Truy vấn tái tạo ước tính |
|---|---:|---:|---:|
| Không phối hợp | 1.000 | 1 | Có thể gần 1.000 |
| Singleflight cục bộ | 1.000 | 1 | Gần 1 |
| Singleflight cục bộ | 1.000 | 10 | Có thể gần 10 |
| Phối hợp phân tán đúng | 1.000 | 10 | Gần 1 cho mỗi key trong phạm vi lock chung |

Đây là mô hình đơn giản để hiểu mức khuếch đại. Số thực tế còn phụ thuộc cache write latency, thời gian truy vấn nguồn, key distribution, retry, lock expiry và việc request đến trong lúc giá trị đang được ghi.

### 3.1. Tải lên nguồn dữ liệu

Nếu một truy vấn tái tạo tiêu thụ 100 ms CPU database và 20 MB dữ liệu đọc, 500 truy vấn đồng thời có thể gây áp lực lớn lên CPU, I/O, connection pool và network. Khi database chậm, thời gian mỗi truy vấn tăng; cửa sổ mà các request khác vẫn nhìn thấy cache miss cũng kéo dài. Điều này tạo vòng khuếch đại: miss nhiều hơn, truy vấn lâu hơn, concurrency cao hơn và timeout tăng.

### 3.2. Hàng đợi và concurrency

Nếu request handler tạo một tác vụ tái tạo cho mỗi cache miss, concurrency của công việc nguồn có thể tăng theo số request. Một queue không giới hạn có thể biến stampede thành backlog lớn. Queue có giới hạn và backpressure có thể bảo vệ nguồn, nhưng cần định nghĩa request chờ, từ chối hoặc nhận dữ liệu stale như thế nào.

## 4. Các chiến lược ngăn cache stampede

Không có một biện pháp phù hợp cho mọi loại cache. Cần chọn theo mức độ quan trọng của dữ liệu, độ mới được phép, chi phí tái tạo, phạm vi nhiều instance và khả năng chịu tải của nguồn.

### 4.1. Request coalescing / singleflight

Request coalescing gộp nhiều request đồng thời cho cùng một key thành một công việc tái tạo. Request đầu tiên bắt đầu truy vấn nguồn; các request đến sau chờ cùng kết quả. Khi giá trị mới sẵn sàng, kết quả được chia sẻ cho các request đang chờ.

Ưu điểm:

- Giảm số truy vấn nguồn trùng lặp cho cùng key.
- Không cần một lock phân tán nếu phạm vi chỉ là một tiến trình.
- Dễ áp dụng cho hàm lấy dữ liệu hoặc tính toán có thể chia sẻ kết quả.

Giới hạn:

- Singleflight trong bộ nhớ chỉ phối hợp các request trong cùng process.
- Nếu tác vụ tái tạo bị treo, mọi request chờ có thể bị giữ lại.
- Cần xử lý cancellation của từng waiter mà không vô tình hủy tác vụ chung khi những waiter khác vẫn cần kết quả.
- Cần giới hạn thời gian và concurrency của tác vụ leader.

Một thiết kế tốt dùng map từ cache key đến future/promise đang chạy. Request đầu tiên tạo future; request sau tham gia chờ. Khi hoàn tất hoặc lỗi, entry phối hợp được xóa đúng cách để lần miss tiếp theo có thể thử lại.

### 4.2. Distributed lock hoặc lease

Nếu nhiều instance cùng dùng một cache key và nguồn dữ liệu, distributed lock có thể bảo đảm chỉ một instance được quyền tái tạo key tại một thời điểm. Instance giữ lock thực hiện truy vấn; các instance khác chờ, đọc lại cache sau một khoảng ngắn hoặc phục vụ stale value nếu chính sách cho phép.

Một lock cần có:

- Lock key gắn với cache key hoặc nhóm tài nguyên.
- Owner token duy nhất để chỉ chủ sở hữu được giải phóng lock.
- Lease/TTL để lock không tồn tại vô hạn khi owner crash.
- Timeout chờ lock và giới hạn số waiter.
- Cơ chế fencing hoặc version để ngăn owner cũ ghi đè kết quả mới sau khi lease hết hạn.
- Hành vi fallback khi lock service không sẵn sàng.

Không dùng thao tác `SETNX` đơn giản rồi xóa key lock vô điều kiện. Nếu lease của owner A hết hạn và owner B lấy lock mới, A có thể tiếp tục chạy chậm rồi xóa lock của B hoặc ghi kết quả cũ. Owner token và fencing/version giúp ngăn các hành vi này.

### 4.3. Stale-while-revalidate

Stale-while-revalidate giữ giá trị cũ trong một khoảng grace period sau soft expiration. Request có thể nhận giá trị cũ trong khi một tác vụ nền duy nhất tái tạo dữ liệu mới. Khi giá trị mới sẵn sàng, cache được cập nhật.

Mô hình này phù hợp khi dữ liệu có thể cũ trong một giới hạn được nghiệp vụ chấp nhận, ví dụ danh mục sản phẩm, cấu hình hiển thị hoặc dashboard tổng hợp. Không phù hợp nếu dữ liệu cần tính đúng tức thời như số dư, quyền truy cập nhạy cảm hoặc trạng thái giao dịch mà việc dùng giá trị cũ có thể gây sai nghiệp vụ.

Nên phân biệt:

- **Fresh TTL:** khoảng thời gian giá trị được xem là mới.
- **Stale grace:** khoảng thời gian giá trị cũ vẫn được phép phục vụ.
- **Hard expiry:** thời điểm sau đó không được phép trả stale và phải tái tạo hoặc báo lỗi.

Nếu nguồn không phục hồi trước hard expiry, cần có hành vi rõ ràng: từ chối có kiểm soát, trả lỗi phù hợp hoặc dùng fallback đã được phê duyệt. Không giữ stale vô thời hạn mà không có giới hạn.

### 4.4. TTL jitter

TTL jitter thêm một lượng biến thiên ngẫu nhiên vào thời hạn cache để các key không hết hạn đồng loạt. Ví dụ, thay vì mọi key có TTL 30 phút, có thể chọn TTL trong một khoảng quanh giá trị mục tiêu.

Jitter giúp giảm cache avalanche khi nhiều key được tạo cùng lúc. Nó không ngăn nhiều request cùng truy cập một hot key khi chính key đó hết hạn. Vì vậy, thường cần kết hợp jitter với singleflight, stale-while-revalidate hoặc lock.

Jitter cần có seed/giới hạn phù hợp để có thể kiểm tra. Nếu jitter quá rộng, độ mới dữ liệu có thể không đáp ứng yêu cầu; nếu quá nhỏ, các key vẫn có thể hết hạn thành cụm.

### 4.5. Probabilistic early expiration

Probabilistic early expiration chọn làm mới một key trước khi TTL cứng hết hạn dựa trên xác suất tăng dần theo độ gần expiration và chi phí tái tạo. Cách này phân tán thời điểm refresh thay vì chờ mọi request cùng chạm vào cache miss.

Một công thức minh họa có thể chọn refresh sớm khi một giá trị ngẫu nhiên thỏa điều kiện dựa trên thời gian còn lại và ước lượng chi phí tái tạo. Các biến thể thuật toán khác nhau; không có một công thức duy nhất áp dụng cho mọi cache. Cần bảo đảm refresh sớm vẫn được phối hợp để nhiều request không cùng khởi động nhiều refresh.

### 4.6. Background refresh và cache warming

Một worker nền có thể làm mới các key quan trọng trước khi hết hạn hoặc khi nhận sự kiện invalidation. Cách này giảm việc request người dùng phải chờ tái tạo. Tuy nhiên, refresh quá nhiều key có thể tạo tải nền lớn, đặc biệt sau deploy hoặc khi cache cluster restart.

Cache warming nên:

- Chọn tập key dựa trên mức độ truy cập và độ quan trọng.
- Giới hạn concurrency và tốc độ gọi nguồn.
- Phân tán lịch refresh, tránh mọi instance chạy cùng lúc.
- Có deadline và retry budget.
- Dừng hoặc giảm tốc khi dependency đang suy giảm.
- Ghi nhận key không warm được và có phương án fallback.

## 5. So sánh chiến lược và cách kết hợp

| Chiến lược | Phạm vi phối hợp | Ưu điểm | Hạn chế/điều kiện |
|---|---|---|---|
| Singleflight | Một process | Đơn giản, giảm truy vấn trùng trong instance | Không phối hợp giữa nhiều instance |
| Distributed lock/lease | Nhiều process/node | Một owner tái tạo key trong phạm vi lock | Cần xử lý lease, fencing, lock service failure |
| Stale-while-revalidate | Cache và request path | Giữ latency thấp khi refresh nền | Chỉ dùng khi stale được nghiệp vụ cho phép |
| TTL jitter | Nhiều key | Phân tán expiration | Không giải quyết stampede của một hot key |
| Probabilistic early refresh | Một key hoặc nhóm key | Làm mới trước expiration cứng | Cần hiệu chỉnh xác suất và phối hợp refresh |
| Background warming | Worker/job nền | Chủ động làm mới dữ liệu quan trọng | Có thể tạo tải nền và cache warm-up burst |
| Rate limit/bulkhead | Dependency hoặc key group | Giới hạn tải tối đa lên nguồn | Request có thể phải chờ, stale hoặc bị từ chối |

Trong thực tế, một thiết kế thường kết hợp nhiều biện pháp. Ví dụ, TTL jitter giảm expiration đồng loạt; stale-while-revalidate giữ trải nghiệm; singleflight trong process giảm trùng lặp cục bộ; distributed lease phối hợp giữa instance; semaphore giới hạn concurrency lên database.

## 6. Thiết kế hành vi khi tái tạo thất bại

Ngăn stampede không đủ nếu tác vụ tái tạo có thể lỗi. Cần xác định trạng thái cache và hành vi request khi nguồn dữ liệu timeout, trả lỗi hoặc không nhất quán.

Các câu hỏi cần trả lời:

- Giá trị cũ có còn được phục vụ không và trong bao lâu?
- Leader tái tạo lỗi thì waiter nhận lỗi ngay hay được retry?
- Có cho phép một waiter trở thành leader tiếp theo không?
- Lock có được giải phóng khi exception hoặc process crash không?
- Có giới hạn số lần retry và tổng thời gian retry không?
- Nếu nhiều instance cùng mất lock service, chúng có đồng loạt truy vấn nguồn không?
- Cache entry mới có được ghi nguyên tử để tránh giá trị một phần không?
- Làm sao ngăn kết quả cũ ghi đè kết quả mới hơn?

### 6.1. Retry có giới hạn và backoff

Retry nên có giới hạn số lần, deadline và backoff có jitter. Không để mọi waiter tự retry nguồn cùng lúc khi leader thất bại. Một cơ chế phối hợp có thể chỉ định một lần tái tạo tiếp theo, trong khi các request khác nhận stale hoặc lỗi có kiểm soát.

Nếu dependency trả lỗi 503 hoặc timeout, tăng retry ngay lập tức có thể làm quá tải nặng hơn. Circuit breaker và bulkhead giúp ngăn một nhóm cache miss chiếm hết connection pool hoặc worker của các chức năng khác.

### 6.2. Giới hạn concurrency theo key và toàn hệ thống

Singleflight giới hạn một tác vụ cho mỗi key, nhưng nếu 10.000 key khác nhau cùng miss, hệ thống vẫn có thể tạo 10.000 tác vụ tái tạo. Cần cả:

- Giới hạn per-key để tránh nhiều công việc trùng cho một key.
- Giới hạn global hoặc theo dependency để bảo vệ nguồn.
- Queue có kích thước giới hạn và chính sách từ chối/backpressure.
- Ưu tiên key hoặc chức năng cốt lõi.
- Giới hạn số waiter và thời gian chờ.

### 6.3. Ghi cache nguyên tử và chống stale overwrite

Một tác vụ tái tạo chậm có thể hoàn tất sau một tác vụ mới hơn và ghi đè cache bằng dữ liệu cũ. Có thể dùng version, source sequence, generation token hoặc compare-and-set để chỉ chấp nhận kết quả mới hơn.

Khi một lock lease hết hạn, owner cũ vẫn có thể đang chạy. Fencing token tăng dần theo mỗi lần cấp quyền giúp cache/storage từ chối kết quả của owner cũ. Chỉ dựa vào lock TTL mà không kiểm soát quyền ghi có thể để lại race condition.

## 7. Đo lường cache stampede

Không chỉ đo cache hit ratio. Một hệ thống có hit ratio 99% vẫn có thể bị stampede ở một hot key nếu 1% miss tập trung trong vài giây. Cần đo concurrency, nguồn tải và kết quả nghiệp vụ.

### 7.1. Các chỉ số quan trọng

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Cache | Hit, miss, stale hit, eviction, expiration | Cache đang phục vụ bao nhiêu request và vì sao miss? |
| Rebuild | Rebuild started/completed/failed, duration | Có bao nhiêu lần tái tạo và mất bao lâu? |
| Coalescing | Waiter count, coalesced request count, singleflight leader count | Bao nhiêu request được gộp vào một lần tái tạo? |
| Lock | Lock acquire success/failure, wait time, lease expiry, fencing rejection | Cơ chế phối hợp có hoạt động ổn định không? |
| Dependency | Query rate, connection pool, CPU, I/O, timeout, 5xx | Nguồn có bị khuếch đại tải không? |
| Queue | Pending rebuild, queue age, worker saturation | Công việc tái tạo có tồn đọng không? |
| User-facing | Request success, p95/p99 latency, timeout, stale response | Người dùng có bị ảnh hưởng không? |
| Correctness | Version regression, stale overwrite, duplicate rebuild side effect | Dữ liệu có bị cũ hoặc ghi sai không? |

Tránh dùng cache key đầy đủ làm nhãn metric nếu số lượng key lớn hoặc có dữ liệu nhạy cảm. Có thể phân nhóm theo namespace, loại dữ liệu, độ nóng hoặc endpoint; dùng trace/log sampling để điều tra key cụ thể.

### 7.2. Đo mức khuếch đại tải

Một chỉ số hữu ích là số lần gọi nguồn để phục vụ một logical cache rebuild. Nếu một key được làm mới một lần nhưng 1.000 request cùng nhận kết quả, hệ số khuếch đại thấp. Nếu 1.000 request gây 1.000 truy vấn nguồn, hệ số khuếch đại cao.

Có thể định nghĩa:

\[
Amplification = \frac{\text{Số lần gọi nguồn để tái tạo}}{\text{Số logical refresh cần thiết}}
\]

Mẫu số phải được định nghĩa theo key/version và cửa sổ thời gian. Một key có thể cần refresh nhiều lần nếu nguồn thay đổi trong lúc thử; không nên xem mọi refresh hợp lệ là duplicate.

### 7.3. Phân tích theo hot key

Đo phân bố request theo key hoặc nhóm key trong trace có sampling. Tìm key có fan-in cao, rebuild duration dài và số waiter lớn. Phân tích theo key giúp xác định một hot key gây stampede hay nhiều key hết hạn cùng lúc.

Không đưa ID khách hàng hoặc giá trị cache có chứa thông tin cá nhân vào metric. Dùng hash/ID thử nghiệm và giới hạn retention cho log chi tiết.

## 8. Thiết kế SLI/SLO cho cache và dependency

SLI cần phản ánh điều người dùng quan tâm, đồng thời giúp xác định cache stampede có ảnh hưởng đến nguồn dữ liệu và chức năng cốt lõi hay không.

Ví dụ SLI:

- Tỷ lệ request hợp lệ hoàn tất đúng trong deadline.
- p95/p99 latency của endpoint có cache.
- Tỷ lệ request được phục vụ từ cache hoặc stale cache trong chính sách cho phép.
- Tỷ lệ logical rebuild hoàn tất thành công.
- Tỷ lệ rebuild không tạo truy vấn nguồn trùng lặp vượt ngưỡng.
- Tỷ lệ request gây tải lên dependency trong thời điểm cache expiration.

Không đặt SLO chỉ cho hit ratio. Hit ratio cao không đảm bảo correctness hoặc latency; hit ratio giảm có thể là hành vi bình thường khi key mới được tạo. SLO nên gắn với endpoint và dữ liệu cụ thể.

### 8.1. SLO freshness và stale response

Nếu stale-while-revalidate được dùng, cần định nghĩa tuổi tối đa của dữ liệu được phép phục vụ. Ví dụ, danh mục sản phẩm có thể chấp nhận dữ liệu cũ tối đa 2 phút; quyền truy cập hoặc số dư không được phép dùng stale theo chính sách nghiệp vụ.

Đo `data_age` hoặc source version ở response. Một stale hit chỉ được tính là đáp ứng đúng khi tuổi dữ liệu nằm trong giới hạn và loại dữ liệu cho phép.

### 8.2. SLO bảo vệ dependency

Đặt giới hạn concurrency, query rate hoặc CPU budget cho các tác vụ rebuild. Khi cache stampede xảy ra, dependency không được mất capacity dành cho giao dịch cốt lõi. Theo dõi cả latency của chức năng cache lẫn chức năng không dùng cache để phát hiện sự cố lan rộng.

## 9. Thiết kế fault injection cho cache stampede

Fault injection nên tạo ra điều kiện cache miss đồng thời một cách có kiểm soát, sau đó xác minh hệ thống giảm số lần tái tạo và giữ dependency trong giới hạn. Dùng namespace/tenant thử nghiệm, key riêng và nguồn dữ liệu có thể kiểm soát.

### 9.1. Các kịch bản cơ bản

| Kịch bản | Cách tạo điều kiện | Điều cần kiểm tra |
|---|---|---|
| Một hot key hết hạn | Đặt TTL ngắn cho một key có nhiều request đồng thời | Số rebuild, waiter, latency và query nguồn |
| Nhiều key hết hạn cùng lúc | Tạo batch key có TTL giống nhau | Cache avalanche, global concurrency và dependency saturation |
| Cache cluster restart | Làm cache node thử nghiệm mất trạng thái | Cold start, warm-up rate và load lên nguồn |
| Cache unavailable | Từ chối kết nối cache trong thời gian giới hạn | Fallback có tạo bypass storm không? |
| Rebuild leader chậm | Tăng latency nguồn cho một key | Waiter timeout, lock lease và stale policy |
| Rebuild leader crash | Dừng process đang giữ lock | Lease expiry, leader mới và duplicate rebuild |
| Lock service unavailable | Làm lock dependency lỗi trong môi trường thử | Fallback có mở flood tới nguồn không? |
| Kết quả rebuild lỗi | Cho nguồn trả 5xx/timeout | Retry budget, stale response và circuit breaker |
| Owner cũ hoàn tất muộn | Làm rebuild A chậm, để lease hết và B tái tạo | Fencing/version ngăn stale overwrite không? |
| Deploy nhiều instance | Khởi động nhiều node cùng lúc với cache rỗng | Warm-up có được phân tán và giới hạn không? |

### 9.2. Kiểm tra singleflight trong một instance

1. Tạo một key thử nghiệm chưa có trong cache.
2. Gửi một burst request đồng thời đến cùng một instance.
3. Làm chậm hàm tái tạo để giữ các request trong cùng cửa sổ miss.
4. Đếm số lần gọi nguồn và số waiter cùng chờ.
5. Xác minh chỉ có một rebuild leader cho key đó trong phạm vi process.
6. Xác minh tất cả request nhận kết quả đúng hoặc hành vi lỗi được định nghĩa.

Không chỉ dựa vào log “singleflight joined”. Cần đối chiếu số query nguồn và version được ghi vào cache.

### 9.3. Kiểm tra phối hợp nhiều instance

Chạy nhiều instance sau một cache miss chung. Xác minh singleflight cục bộ có thể tạo một leader trên mỗi instance. Nếu mục tiêu là một rebuild trên toàn cụm, cần thử cơ chế distributed coordination.

Tiêm lỗi vào lock service hoặc làm owner process crash. Kiểm tra lease tự hết hạn, owner mới được chọn, owner cũ không thể ghi đè dữ liệu mới và dependency vẫn được bảo vệ khi lock service mất khả năng phục vụ.

### 9.4. Kiểm tra stale-while-revalidate

Tạo entry có soft TTL và stale grace. Khi entry hết soft TTL, gửi burst request. Xác minh request được phục vụ bằng stale value trong giới hạn cho phép trong khi chỉ một refresh chạy. Sau khi refresh thành công, xác minh version mới được dùng. Sau hard expiry, kiểm tra hành vi fallback hoặc lỗi theo hợp đồng.

### 9.5. Kiểm tra TTL jitter và avalanche

Tạo nhiều key trong cùng batch. Chạy hai lần thử: TTL đồng nhất và TTL có jitter. So sánh phân bố expiration, số rebuild đồng thời, peak query rate và dependency saturation. Jitter cần làm giảm đỉnh tải nhưng không làm dữ liệu vượt quá freshness policy.

## 10. Ví dụ: cache dashboard tổng hợp

Một dashboard tổng hợp dữ liệu từ nhiều bảng và dependency, mất 1,5 giây để tái tạo. Kết quả được cache 5 phút. Trong giờ cao điểm, 800 request/giây đọc cùng một key cho dashboard của một tenant lớn.

### 10.1. Không có phối hợp

Khi key hết hạn, nhiều request cùng miss. Nếu mỗi request truy vấn nguồn, database nhận một burst truy vấn tổng hợp. CPU và connection pool tăng, thời gian truy vấn có thể lên 8 giây. Client timeout sau 3 giây rồi retry, làm số request tăng thêm. Các endpoint khác dùng cùng database cũng bắt đầu chậm.

### 10.2. Singleflight và stale-while-revalidate

Thiết kế mới giữ bản cache cũ trong stale grace 60 giây. Request đầu tiên sau soft expiry khởi động refresh; request khác nhận stale value theo chính sách và tham gia chờ kết quả mới nếu cần. Singleflight bảo đảm một refresh trong mỗi instance. Một distributed lease phối hợp giữa các instance để chỉ một owner toàn cụm thực hiện rebuild.

Refresh có timeout 2 giây, concurrency giới hạn và retry tối đa theo budget. Owner ghi kết quả kèm version/fencing token. Nếu lease hết hạn trong khi owner cũ vẫn chạy, storage từ chối ghi từ fencing token cũ.

### 10.3. Kết quả cần đo

Nhóm so sánh:

- Số lần gọi database trên mỗi logical refresh.
- Peak query rate và connection pool utilization.
- p95/p99 latency của dashboard.
- Tuổi dữ liệu stale được phục vụ.
- Tỷ lệ refresh thành công/thất bại.
- Số request chờ, nhận stale, timeout hoặc bị từ chối.
- Latency của các endpoint khác dùng cùng database.

Một kết quả tốt không chỉ là dashboard nhanh hơn. Nó phải chứng minh nguồn dữ liệu không bị quá tải, stale response nằm trong giới hạn nghiệp vụ và refresh mới không bị ghi đè bởi owner cũ.

## 11. Các trường hợp biên và race condition

### 11.1. Request đến đúng lúc cache được ghi

Một request có thể kiểm tra cache ngay trước khi refresh leader ghi giá trị mới. Nếu nó đã quyết định miss, nó có thể tiếp tục truy vấn nguồn dù giá trị mới vừa được lưu. Có thể đọc lại cache sau khi lấy lock hoặc sau khi join singleflight để tránh công việc thừa.

### 11.2. Leader bị treo nhưng lock chưa hết hạn

Waiter có thể chờ đến hết timeout trong khi leader không còn tiến triển. Cần timeout cho rebuild, lease có giới hạn và health signal cho owner. Khi leader bị coi là mất, owner mới có thể tiếp quản; fencing bảo vệ dữ liệu khỏi owner cũ hoàn tất muộn.

### 11.3. Lock hết hạn trước khi rebuild hoàn tất

Nếu rebuild mất nhiều thời gian hơn lease, owner thứ hai có thể lấy lock và bắt đầu một rebuild khác. Gia hạn lease có thể giảm trường hợp này nhưng không giải quyết hoàn toàn network partition hoặc process pause. Fencing token và điều kiện ghi theo version vẫn cần thiết.

### 11.4. Cache write thất bại sau khi nguồn đã được truy vấn

Nếu truy vấn nguồn thành công nhưng cache write lỗi, request tiếp theo tiếp tục miss và tái tạo lại. Cần theo dõi cache write failure, có thể dùng local fallback hoặc queue refresh theo policy, nhưng không để request tự động lặp truy vấn vô hạn.

### 11.5. Invalidation xảy ra trong lúc rebuild

Một event mới có thể làm invalidation key trong lúc rebuild cũ đang chạy. Nếu rebuild cũ ghi sau invalidation, cache có thể chứa dữ liệu đã lỗi thời. Dùng generation/version hoặc compare-and-set để chỉ chấp nhận kết quả dựa trên source version hợp lệ.

### 11.6. Cancellation của waiter và leader

Một request waiter bị client disconnect không nên hủy tác vụ refresh chung nếu còn waiter khác hoặc refresh được thiết kế chạy nền. Ngược lại, leader cần có deadline riêng và phải giải phóng lock khi kết thúc. Quản lý cancellation theo từng waiter và theo lifecycle của shared refresh.

## 12. Bảo vệ dependency và chức năng cốt lõi

Cache stampede thường tác động tới nguồn dữ liệu dùng chung. Nếu không có giới hạn, một key nóng có thể chiếm hết connection pool và làm hỏng chức năng không liên quan.

Các biện pháp bảo vệ:

- **Bulkhead:** dành pool hoặc concurrency budget riêng cho rebuild và giao dịch cốt lõi.
- **Rate limit:** giới hạn tốc độ truy vấn tái tạo theo dependency hoặc key group.
- **Bounded queue:** không cho backlog rebuild tăng vô hạn.
- **Circuit breaker:** tạm ngừng gọi nguồn khi dependency có tỷ lệ lỗi cao.
- **Backpressure:** giảm tốc hoặc từ chối công việc mới khi queue/capacity vượt ngưỡng.
- **Priority:** ưu tiên refresh dữ liệu quan trọng và chức năng nghiệp vụ cốt lõi.
- **Stale fallback:** phục vụ dữ liệu cũ trong giới hạn được chấp nhận.
- **Jittered retry:** tránh các instance cùng retry tại một thời điểm.

Khi dependency suy giảm, hành vi có thể là trả stale, trả lỗi nhanh hoặc chờ trong giới hạn. Quyết định phụ thuộc dữ liệu và nghiệp vụ. Không mặc định stale luôn an toàn; dữ liệu về quyền, giá, số dư hoặc trạng thái giao dịch có thể cần freshness nghiêm ngặt.

## 13. Ma trận kiểm thử và tiêu chí chấp nhận

| Điều kiện | Tiêu chí kỹ thuật | Tiêu chí nghiệp vụ |
|---|---|---|
| Hot key hết hạn | Một logical rebuild trong phạm vi phối hợp; concurrency nguồn nằm trong budget | Request hoàn tất hoặc nhận stale trong giới hạn |
| Cache cluster restart | Warm-up rate bị giới hạn, không tạo query burst vượt ngưỡng | Chức năng cốt lõi vẫn đáp ứng SLO |
| Lock service lỗi | Fallback có giới hạn, không mở flood lên nguồn | Request có kết quả rõ ràng, không tạo dữ liệu sai |
| Rebuild timeout | Leader dừng hoặc bị thay thế an toàn; lock được xử lý | Không trả kết quả sai hoặc stale vượt hard expiry |
| Owner cũ hoàn tất muộn | Fencing/version từ chối stale write | Cache không lùi về dữ liệu cũ |
| Nhiều key hết hạn | TTL jitter phân tán rebuild; global concurrency có giới hạn | Latency và availability của chức năng quan trọng giữ trong SLO |
| Dependency quá tải | Circuit breaker/backpressure hoạt động; queue bounded | Có fallback hoặc lỗi có kiểm soát |
| Cache write failure | Có metric và retry budget; không lặp rebuild vô hạn | Dữ liệu trả về vẫn đúng theo hợp đồng |
| Invalidation trong rebuild | Version/generation ngăn kết quả cũ ghi sau invalidation | Người dùng không nhận dữ liệu cũ ngoài giới hạn |
| Soak test | Không tăng dần waiter, lock mồ côi hoặc backlog | SLI ổn định và dependency không suy giảm theo thời gian |

## 14. Quy trình kiểm thử cache stampede

1. **Chọn dữ liệu và key:** xác định endpoint, cache namespace, hot key, chi phí tái tạo và mức freshness được phép.
2. **Định nghĩa SLI/SLO:** request success, latency, data age, rebuild success và dependency capacity.
3. **Đo baseline:** hit/miss, rebuild rate, source query rate, latency, queue và tài nguyên.
4. **Chuẩn bị trạng thái cache:** tạo key, đặt TTL hoặc làm cache rỗng trong namespace thử nghiệm.
5. **Tạo concurrency:** phát burst request đồng thời đến cùng key hoặc nhiều key theo kịch bản.
6. **Tiêm fault:** làm chậm nguồn, dừng cache node, lỗi lock service hoặc làm leader crash.
7. **Quan sát phối hợp:** đo leader, waiter, lock lease, rebuild count và source query amplification.
8. **Đối soát dữ liệu:** kiểm tra version, stale age, invalidation và duplicate side effect.
9. **Khôi phục:** gỡ fault, drain queue, xác minh cache được tái tạo và dependency trở về baseline.
10. **Báo cáo:** nêu số request, số logical rebuild, tải nguồn, SLI/SLO, giới hạn và hành động khắc phục.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn key và freshness policy] --> B[Đo baseline cache và dependency]
    B --> C[Thiết lập TTL/cache state]
    C --> D[Phát burst request đồng thời]
    D --> E[Quan sát miss và rebuild coordination]
    E --> F[Tiêm lỗi cache/lock/source]
    F --> G[Đo waiter, source load và user SLI]
    G --> H[Đối soát version và stale age]
    H --> I[Khôi phục, drain và xác minh]
    I --> J[Báo cáo bằng chứng]
```

## 15. Những sai lầm thường gặp

- **Chỉ theo dõi cache hit ratio:** không thấy concurrency và tải nguồn do một hot key.
- **Dùng singleflight cục bộ rồi cho rằng toàn cụm chỉ có một rebuild:** mỗi instance vẫn có thể tạo một leader riêng.
- **Dùng lock không có owner token:** một worker có thể xóa lock do worker khác sở hữu.
- **Không có fencing hoặc version:** owner cũ hoàn tất muộn và ghi đè kết quả mới.
- **Chỉ thêm TTL jitter:** giảm avalanche nhưng không giải quyết stampede trên một hot key.
- **Phục vụ stale không có hard expiry:** dữ liệu cũ có thể tồn tại ngoài giới hạn nghiệp vụ.
- **Để mọi waiter tự retry nguồn:** retry storm làm dependency suy giảm thêm.
- **Không giới hạn số key rebuild đồng thời:** singleflight per-key vẫn có thể tạo tải lớn trên nhiều key.
- **Hủy refresh khi một waiter disconnect:** request khác bị ảnh hưởng dù tác vụ chung vẫn cần thiết.
- **Không kiểm tra cache write failure:** nguồn bị truy vấn lặp dù rebuild đã tính toán thành công.
- **Không kiểm tra invalidation race:** kết quả cũ ghi lại sau khi dữ liệu nguồn đã đổi.
- **Chỉ thử một instance:** bỏ sót race giữa các node và lock service.
- **Không đối chiếu chức năng không dùng cache:** stampede có thể làm cạn dependency chung và gây lỗi lan rộng.

## 16. Tiêu chí hoàn tất và báo cáo

Một bài kiểm thử cache stampede có thể xem xét lại cần ghi:

1. Cache key/namespace hoặc nhóm key được thử, loại dữ liệu và freshness policy.
2. Workload, request rate, concurrency, số instance và phân bố hot key.
3. TTL, jitter, stale grace, hard expiry và cơ chế refresh được cấu hình.
4. Cơ chế phối hợp: singleflight, distributed lock/lease, fencing/version và fallback.
5. Số cache miss, logical rebuild, waiter, source query và amplification factor.
6. Dependency query rate, connection pool, CPU/I/O, queue và lỗi trong lúc stampede.
7. User-facing success, latency p95/p99, stale response age và request timeout.
8. Kết quả fault injection: cache restart, lock loss, leader crash, source latency và invalidation race.
9. Bằng chứng dữ liệu không bị stale overwrite, version regression hoặc tác dụng phụ trùng.
10. Thời gian drain/khôi phục, cleanup và mọi giới hạn telemetry.

Không kết luận hệ thống đã chống stampede chỉ vì số cache miss thấp. Cần chứng minh số logical rebuild được giới hạn, dependency không bị quá tải, request có hành vi đúng trong giới hạn freshness và kết quả cache không bị ghi lùi. Nếu thử nghiệm chỉ chạy trên một instance, phải ghi rõ chưa kiểm chứng phối hợp giữa nhiều instance.

Cache stampede là vấn đề đồng thời: nhiều yêu cầu cùng tái tạo một dữ liệu có thể khuếch đại tải lên nguồn và tạo sự cố lan rộng. Khi kết hợp request coalescing, lock/lease có fencing, stale-while-revalidate, TTL jitter, giới hạn concurrency và đo lường theo logical rebuild, nhóm có thể giữ dependency trong capacity, duy trì SLI/SLO và chứng minh dữ liệu được làm mới an toàn khi cache hết hạn hoặc gặp sự cố.
