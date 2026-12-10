# Ảnh hưởng của cache, queue và trạng thái được lưu

Cache, queue và trạng thái được lưu giúp hệ thống xử lý nhanh hơn, tách các thành phần khỏi nhau và tiếp tục công việc sau khi tiến trình hoặc dependency gặp sự cố. Tuy nhiên, mỗi cơ chế cũng tạo ra một dạng trạng thái riêng cần được quản lý. Cache có thể trả dữ liệu cũ; queue có thể giữ sự kiện quá lâu, giao lặp hoặc mất sự kiện nếu xác nhận sai thời điểm; trạng thái được lưu có thể không đồng bộ với side effect đã xảy ra ở hệ thống khác.

Trong kiểm thử độ tin cậy, không thể chỉ xác nhận API còn phản hồi. Cần hiểu dữ liệu nào là nguồn chuẩn, dữ liệu nào chỉ là bản sao, công việc nào đã được lưu bền vững, thời điểm nào một thao tác được xem là hoàn tất và cách hệ thống hội tụ sau phục hồi. Những câu hỏi này đặc biệt quan trọng khi thử lỗi phụ thuộc, quá tải, failover và khôi phục theo RTO/RPO.

Bài học này giải thích cách cache, queue và trạng thái được lưu ảnh hưởng đến hành vi đầu cuối; cách thiết kế kịch bản kiểm thử cho độ mới, tính nhất quán, độ bền và khả năng phát lại; cùng bằng chứng cần thu thập trước, trong và sau sự cố.

## 1. Ba dạng trạng thái thường gặp trong hệ thống phân tán

| Cơ chế | Vai trò chính | Rủi ro độ tin cậy |
|---|---|---|
| Cache | Giữ bản sao để giảm latency hoặc tải lên nguồn dữ liệu | Dữ liệu stale, invalidation lỗi, cache stampede, mất cache làm quá tải nguồn |
| Queue | Lưu công việc hoặc sự kiện để xử lý bất đồng bộ | Mất message, giao lặp, sai thứ tự, backlog tăng, poison message |
| Trạng thái được lưu | Giữ dữ liệu nghiệp vụ, checkpoint, offset, phiên hoặc tiến độ xử lý | Commit không rõ kết quả, dữ liệu lệch giữa bản sao, phục hồi sai mốc, ghi trùng |

Ba cơ chế có thể kết hợp. Ví dụ, một đơn hàng được commit vào database, sự kiện được ghi vào outbox, worker đọc sự kiện từ queue và cập nhật cache của trang tra cứu. Nếu worker dừng giữa lúc cập nhật cache và xác nhận message, sự kiện có thể được giao lại. Nếu consumer không idempotent, một side effect có thể xảy ra hai lần. Nếu cache không được làm mới, người dùng có thể vẫn thấy trạng thái cũ dù database đã đúng.

Để đánh giá toàn luồng, cần phân biệt:

- **Nguồn dữ liệu chuẩn (source of truth):** nơi xác định trạng thái nghiệp vụ có thẩm quyền.
- **Bản sao hoặc dữ liệu dẫn xuất:** cache, read replica, search index, projection hoặc bản tổng hợp.
- **Công việc chưa hoàn tất:** message đang chờ, message đang xử lý, retry hoặc dead-letter.
- **Checkpoint tiến độ:** offset, cursor, watermark hoặc trạng thái cuối cùng đã xử lý.

Không nên xem cache hoặc queue là nguồn dữ liệu chuẩn nếu kiến trúc không quy định như vậy. Cũng không nên cho rằng một message đã được gửi đồng nghĩa với nghiệp vụ đã hoàn tất; cần biết consumer đã xử lý và commit side effect ở thời điểm nào.

## 2. Cache ảnh hưởng đến độ mới và tính đúng đắn

Cache giữ bản sao dữ liệu ở gần nơi đọc để giảm thời gian truy vấn và tải lên nguồn chính. Khi nguồn dữ liệu thay đổi, cache cần được cập nhật hoặc hết hạn theo một chính sách đã xác định.

### 2.1. Các chiến lược cache phổ biến

| Chiến lược | Luồng xử lý | Điểm cần kiểm thử |
|---|---|---|
| Cache-aside | Ứng dụng đọc cache; nếu miss thì đọc nguồn và ghi lại cache | Cache miss, race condition khi ghi, invalidation |
| Read-through | Cache tự tải dữ liệu từ nguồn khi miss | Lỗi tải, timeout, cache stampede |
| Write-through | Ghi qua cache và cập nhật nguồn theo một quy trình đồng bộ | Thứ tự ghi, lỗi một phía, tính nguyên tử |
| Write-behind / write-back | Ghi vào cache trước, nguồn được cập nhật sau | Mất dữ liệu khi cache hỏng, backlog ghi, thứ tự cập nhật |
| Refresh-ahead | Làm mới dữ liệu trước khi hết hạn | Tải làm mới, dữ liệu lỗi, refresh thất bại |

Mỗi chiến lược có một hợp đồng khác nhau về thời điểm dữ liệu được xem là bền vững. Với write-behind, phản hồi ghi thành công có thể chỉ xác nhận dữ liệu đã được nhận vào cache hoặc buffer; cần xác định rõ liệu dữ liệu đó đã được lưu bền vững hay chưa. Nếu cache mất trước khi ghi xuống nguồn, thay đổi có thể biến mất.

### 2.2. TTL và giới hạn dữ liệu cũ

TTL (time to live) xác định thời gian một mục cache được xem là còn hiệu lực. TTL quá dài có thể khiến người dùng thấy dữ liệu cũ; TTL quá ngắn có thể làm tăng cache miss và tải lên nguồn chính.

Với từng loại dữ liệu, cần xác định:

- TTL hoặc quy tắc hết hạn.
- Mức stale tối đa được phép theo nghiệp vụ.
- Thao tác nào được dùng dữ liệu cũ.
- Hành vi khi cache hết hạn nhưng nguồn chính không khả dụng.
- Cách đo tuổi dữ liệu và xác định thời điểm cập nhật gần nhất.

Ví dụ, trang giới thiệu sản phẩm có thể chấp nhận hiển thị mô tả cũ vài phút. Giá dùng để tính tiền hoặc số lượng tồn kho dùng để xác nhận đơn có thể cần dữ liệu mới hơn và phải được kiểm tra từ nguồn có thẩm quyền. Một chính sách TTL chung cho mọi loại dữ liệu thường không phản ánh đúng rủi ro nghiệp vụ.

### 2.3. Cache invalidation

Invalidation là quá trình làm cho một mục cache không còn được dùng sau khi dữ liệu nguồn thay đổi. Các lỗi thường gặp:

- Ghi nguồn thành công nhưng không xóa hoặc cập nhật cache.
- Xóa cache trước khi transaction nguồn commit, sau đó một request đọc lại giá trị cũ và ghi nó vào cache.
- Một lần refresh chậm ghi đè giá trị mới bằng dữ liệu cũ.
- Sự kiện invalidation bị mất hoặc đến sai thứ tự.
- Nhiều instance có cache cục bộ nhưng chỉ một instance nhận được tín hiệu invalidation.

Một cách kiểm thử là ghi dữ liệu phiên bản N, đọc để tạo cache, cập nhật nguồn lên phiên bản N+1 rồi xác minh tất cả đường đọc tuân thủ giới hạn stale đã công bố. Cần kiểm tra cả cache cục bộ, cache phân tán và read replica nếu chúng cùng tham gia.

### 2.4. Cache stampede và mất cache

Khi một khóa cache hết hạn hoặc cache bị mất, nhiều request có thể đồng thời truy vấn nguồn chính. Hiện tượng này được gọi là cache stampede. Nguồn chính có thể quá tải đúng lúc hệ thống đang phục hồi.

Các biện pháp thường dùng gồm request coalescing, khóa làm mới, jitter cho TTL, giới hạn concurrency và phục vụ stale data trong một khoảng cho phép. Kiểm thử cần xác minh:

- Số request làm mới cùng một khóa có được giới hạn không?
- Nguồn chính có chịu được tải miss tăng đột ngột không?
- Request bị chờ có deadline và timeout không?
- Một lỗi refresh có làm mất dữ liệu cache tốt đang có không?
- Sau khi cache phục hồi, latency và tải nguồn có trở lại ổn định không?

## 3. Queue ảnh hưởng đến độ bền và thời gian hoàn tất

Queue tách bên gửi khỏi bên nhận, giúp hấp thụ biến động tải và cho phép xử lý lại khi consumer tạm thời không hoạt động. Để queue tăng độ tin cậy, cần hiểu rõ thời điểm message được lưu bền vững, xác nhận, giao lại và xóa khỏi hàng đợi.

### 3.1. Vòng đời của một message

~~~mermaid
flowchart LR
    P[Producer tạo message] --> Q[Broker lưu message]
    Q --> C[Consumer nhận message]
    C --> S[Thực hiện side effect]
    S --> K[Commit trạng thái]
    K --> A[Ack message]
~~~

Thứ tự giữa commit side effect và ack rất quan trọng:

- Nếu ack trước khi side effect commit, consumer có thể dừng sau ack và message không được giao lại dù công việc chưa hoàn tất.
- Nếu commit side effect trước khi ack, consumer có thể dừng giữa hai bước và message được giao lại, dẫn đến xử lý lặp.

Vì vậy, hệ thống thường cần consumer idempotent, transaction phối hợp được hỗ trợ hoặc một cơ chế ghi nhận đã xử lý. Không thể giả định mọi hệ thống queue tự cung cấp exactly-once end-to-end cho side effect nằm ngoài broker.

### 3.2. Delivery semantics

| Kiểu giao | Ý nghĩa | Yêu cầu với consumer |
|---|---|---|
| At-most-once | Message có thể mất nhưng không được giao lặp theo cơ chế đó | Chỉ dùng khi mất message được chấp nhận |
| At-least-once | Message được giao lại cho đến khi xác nhận theo chính sách | Phải chịu được xử lý trùng |
| Exactly-once trong phạm vi được hỗ trợ | Hệ thống bảo đảm một hiệu ứng trong ranh giới transaction cụ thể | Phải hiểu rõ phạm vi bảo đảm và phần ngoài ranh giới |

At-least-once thường được chọn vì ưu tiên không mất công việc, nhưng nó đòi hỏi idempotency. Một message có thể được giao lại sau timeout, mất kết nối hoặc consumer restart. Nếu consumer gửi email, tạo hóa đơn hoặc cập nhật số dư, cần xác định khóa nghiệp vụ để tránh tạo hiệu ứng lặp.

### 3.3. Thứ tự và phân vùng

Một số nghiệp vụ yêu cầu thứ tự sự kiện, ví dụ trạng thái đơn hàng phải chuyển từ created sang paid rồi mới fulfilled. Nếu message được xử lý song song hoặc retry, sự kiện cũ có thể đến sau sự kiện mới.

Cần xác định:

- Thứ tự được bảo đảm ở cấp partition, key hay toàn queue.
- Cách chọn partition key để các sự kiện cùng thực thể giữ thứ tự.
- Consumer xử lý thế nào khi nhận phiên bản hoặc sequence number cũ.
- Cách phát hiện khoảng trống sequence hoặc sự kiện bị thiếu.
- Việc retry một message có chặn các message sau hay không.

Không nên dựa vào thứ tự đến tình cờ nếu hợp đồng queue không bảo đảm thứ tự đó.

## 4. Backlog, throughput và thời gian xả hàng đợi

Backlog là công việc đã được tạo nhưng chưa hoàn tất. Chiều dài queue chỉ là một tín hiệu; tuổi của message cũ nhất và thời gian hoàn tất đầu cuối thường quan trọng hơn với nghiệp vụ.

Theo dõi ít nhất:

- Tốc độ message đi vào (ingress rate).
- Tốc độ message được xử lý và commit (completion rate).
- Số message đang chờ và đang xử lý.
- Tuổi message cũ nhất và phân vị thời gian chờ.
- Số lần retry, số message vào dead-letter queue.
- Tỷ lệ xử lý thành công và số side effect bị trùng.

Nếu tốc độ đến là 120 message/giây nhưng consumer chỉ xử lý 100 message/giây, backlog tăng khoảng 20 message/giây trong điều kiện ổn định. Khi producer dừng, consumer cần có năng lực dư để xả backlog. Nếu tốc độ xử lý sau đó là 200 message/giây trong khi vẫn có 100 message/giây mới đến, năng lực xả ròng là 100 message/giây.

Với backlog 60.000 message và năng lực xả ròng 100 message/giây, thời gian lý thuyết để xả là khoảng 600 giây, chưa tính retry, phân phối tải và các giới hạn khác. Đây chỉ là ước tính; kiểm thử cần đo thời gian thực và xác nhận nó nằm trong mục tiêu nghiệp vụ.

Một queue có thể có chiều dài nhỏ nhưng vẫn vi phạm SLO nếu message cũ bị kẹt. Ngược lại, backlog lớn sau một đợt tải có thể chấp nhận được nếu tuổi message và thời gian xả nằm trong giới hạn. Vì vậy, không đặt tiêu chí chỉ dựa vào queue depth.

## 5. Trạng thái được lưu và điểm khôi phục

Trạng thái được lưu có thể là bản ghi nghiệp vụ, trạng thái workflow, session, checkpoint, offset consumer, snapshot hoặc metadata điều phối. Nó cho biết hệ thống đã hoàn tất đến đâu và cần tiếp tục từ vị trí nào sau restart hoặc failover.

Các câu hỏi quan trọng:

- Trạng thái được lưu ở đâu và có phải nguồn chuẩn không?
- Ghi nhận trạng thái có bền vững trước khi phản hồi thành công không?
- Trạng thái và side effect có được commit cùng nhau không?
- Có version, sequence hoặc timestamp để phát hiện ghi cũ không?
- Snapshot/checkpoint được tạo ở thời điểm nào và bao gồm dữ liệu nào?
- Khi phục hồi, hệ thống có thể phát lại an toàn từ checkpoint không?

### 5.1. Commit và phản hồi

Một tình huống thường gặp là database commit thành công nhưng phản hồi commit bị mất. Client thấy timeout, trong khi dữ liệu đã được lưu. Nếu client gửi lại thao tác mà không có idempotency key, hệ thống có thể tạo bản ghi trùng.

Ngược lại, nếu client nhận phản hồi thành công trước khi dữ liệu được lưu bền vững, sự cố ngay sau đó có thể làm mất thay đổi đã được xác nhận. Vì vậy, hợp đồng phản hồi thành công cần gắn với điểm commit có ý nghĩa rõ ràng.

### 5.2. Checkpoint và replay

Checkpoint lưu tiến độ đã xử lý để hệ thống không phải bắt đầu lại từ đầu. Với stream processing, checkpoint có thể gồm offset, trạng thái cửa sổ, watermark và state store. Khi restart, hệ thống cần khôi phục một tập trạng thái nhất quán.

Nếu offset được commit trước khi kết quả xử lý được lưu, message có thể bị bỏ qua sau phục hồi. Nếu kết quả được lưu trước nhưng offset chưa commit, message có thể được phát lại. Consumer cần idempotency hoặc transaction bao trùm state update và offset nếu nền tảng hỗ trợ.

Replay có thể khôi phục dữ liệu dẫn xuất từ log sự kiện, nhưng chỉ an toàn khi:

- Sự kiện nguồn được lưu đủ lâu và không bị thiếu.
- Xử lý có tính xác định hoặc có quy tắc xử lý thay đổi phiên bản.
- Side effect bên ngoài được kiểm soát, không phát lại email hoặc thu tiền lần nữa.
- Có thể chọn điểm bắt đầu, giới hạn phạm vi và theo dõi tiến độ.
- Kết quả sau replay được đối soát với nguồn chuẩn.

### 5.3. Snapshot và bản sao lưu

Snapshot lưu trạng thái tại một thời điểm; backup hỗ trợ khôi phục sau mất dữ liệu hoặc hỏng hệ thống. Cần xác định snapshot có nhất quán với log, transaction và checkpoint hay không. Một snapshot chỉ chứa database nhưng không chứa offset queue tương ứng có thể khiến hệ thống phát lại hoặc bỏ sót sự kiện sau phục hồi.

Kiểm thử khôi phục cần đo:

- Mốc dữ liệu mới nhất có thể khôi phục.
- Khoảng dữ liệu có thể bị mất so với RPO.
- Thời gian từ lúc bắt đầu sự cố đến khi chức năng phục hồi theo RTO.
- Số sự kiện cần replay và thời gian hội tụ.
- Tính toàn vẹn giữa database, queue, cache và các projection.

## 6. Đồng bộ trạng thái giữa database, queue và cache

Một giao dịch nghiệp vụ có thể cập nhật database, phát sự kiện và làm mới cache. Nếu ba thao tác không cùng một transaction, lỗi giữa các bước có thể tạo trạng thái lệch.

Ví dụ:

1. Đơn hàng được ghi vào database.
2. Ứng dụng gửi sự kiện OrderCreated đến broker.
3. Cache trạng thái đơn hàng được làm mới.

Nếu ứng dụng dừng sau bước 1 nhưng trước bước 2, đơn hàng tồn tại nhưng consumer không biết để cập nhật projection. Nếu sự kiện được gửi trước khi database commit và commit sau đó thất bại, consumer có thể xử lý một đơn hàng không tồn tại. Nếu cache cập nhật trước commit, người dùng có thể đọc trạng thái chưa được xác nhận.

### 6.1. Transactional outbox

Transactional outbox giải quyết khoảng trống giữa ghi dữ liệu nghiệp vụ và phát sự kiện bằng cách ghi thay đổi nghiệp vụ cùng bản ghi outbox trong một transaction database. Một publisher riêng đọc outbox và gửi sự kiện lên broker.

~~~mermaid
flowchart TD
    A[Request nghiệp vụ] --> T[Database transaction]
    T --> D[(Bản ghi nghiệp vụ)]
    T --> O[(Outbox event)]
    O --> P[Outbox publisher]
    P --> Q[Message broker]
    Q --> C[Consumer]
    C --> I[(Inbox / processed IDs)]
    C --> S[(Projection hoặc side effect)]
~~~

Outbox giảm nguy cơ mất sự kiện khi ứng dụng dừng giữa commit và publish. Tuy nhiên, publisher có thể gửi cùng một event nhiều lần nếu broker đã nhận message nhưng publisher chưa kịp đánh dấu outbox là đã gửi. Consumer vẫn cần idempotency hoặc inbox để nhận diện event trùng.

### 6.2. Inbox và deduplication

Inbox hoặc bảng processed IDs lưu event ID đã xử lý. Khi consumer nhận message, nó kiểm tra ID; nếu đã xử lý thì không thực hiện side effect lần nữa. Việc ghi processed ID và side effect cần nằm trong cùng ranh giới transaction có thể bảo đảm.

Nếu side effect nằm ở hệ thống bên ngoài, transaction local không thể tự bảo đảm tính nguyên tử với hệ thống đó. Cần idempotency key ở API bên ngoài, quy trình truy vấn trạng thái hoặc đối soát sau lỗi.

### 6.3. Cache invalidation qua sự kiện

Một consumer có thể nhận event cập nhật và xóa cache. Nếu event đến trễ hoặc sai thứ tự, cache có thể bị xóa hoặc ghi lại bằng phiên bản cũ. Có thể dùng version number, sequence hoặc timestamp nguồn để từ chối cập nhật lùi phiên bản.

Kiểm thử cần mô phỏng event trùng, event đến sai thứ tự, consumer dừng trước/sau khi invalidation và cache refresh chậm. Sau cùng, xác minh cache hội tụ về phiên bản nguồn chuẩn.

## 7. Các mẫu lỗi cần kiểm thử

| Thành phần | Fault hoặc tình huống | Rủi ro | Kết quả cần xác minh |
|---|---|---|---|
| Cache | Cache mất hoặc toàn bộ key hết hạn cùng lúc | Cache stampede, nguồn chính quá tải | Giới hạn concurrency, tải nguồn và latency |
| Cache | Invalidation bị mất | Dữ liệu stale kéo dài | Độ tuổi dữ liệu, version và khả năng làm mới |
| Cache | Refresh cũ hoàn tất sau refresh mới | Giá trị mới bị ghi đè | Version guard hoặc quy tắc từ chối ghi lùi |
| Queue | Broker tạm thời không nhận message | Producer lỗi hoặc công việc chưa được lưu | Durability, retry producer và trạng thái nghiệp vụ |
| Queue | Consumer dừng sau side effect nhưng trước ack | Message được giao lại | Idempotency, số side effect và kết quả cuối |
| Queue | Consumer chậm hơn producer | Backlog tăng | Queue age, throughput và thời gian xả |
| Queue | Poison message luôn thất bại | Chặn partition hoặc retry vô hạn | Retry limit, dead-letter và cảnh báo |
| State | Commit thành công nhưng phản hồi mất | Client gửi lại thao tác | Idempotency và truy vấn trạng thái |
| State | Offset commit trước state update | Bỏ qua message khi restart | Checkpoint consistency và đối soát |
| State | Snapshot và queue offset không cùng mốc | Phát lại hoặc bỏ sót sự kiện | Mốc khôi phục, replay và tính hội tụ |
| Kết hợp | Cache stale trong lúc queue backlog | Projection chậm và cache tiếp tục giữ dữ liệu cũ | Freshness, event age và invalidation sau phục hồi |

## 8. Thiết kế kịch bản kiểm thử cache

Một kịch bản cache nên xác định key, dữ liệu nguồn, TTL, chính sách invalidation, mức stale được phép và đường fallback.

### 8.1. Kiểm tra cache-aside

1. Ghi dữ liệu phiên bản N vào nguồn chuẩn.
2. Đọc qua ứng dụng để tạo cache.
3. Cập nhật nguồn lên phiên bản N+1.
4. Kích hoạt invalidation hoặc chờ TTL theo chính sách.
5. Đọc lại từ các instance và kiểm tra phiên bản trả về.
6. Làm mất kết nối cache rồi đo tải, latency và tính đúng đắn khi fallback về nguồn.

Tiêu chí đạt phải nêu rõ thời gian tối đa để dữ liệu mới xuất hiện và thao tác nào không được phép đọc stale data. Nếu kiến trúc cho phép eventual consistency, đo thời gian hội tụ thay vì yêu cầu mọi replica cập nhật tức thì.

### 8.2. Kiểm tra cache stampede

1. Chọn một key có lượng truy cập cao trong dữ liệu thử.
2. Làm hết hạn hoặc xóa key theo phạm vi giới hạn.
3. Tạo nhiều request đồng thời đọc key đó.
4. Đo số lần tải lại từ nguồn, concurrency và latency.
5. Kiểm tra request coalescing, khóa làm mới hoặc stale-while-revalidate.
6. Sau thử nghiệm, xác minh nguồn chính và cache trở lại ổn định.

Không chỉ đo thời gian phản hồi của request đầu tiên. Cần kiểm tra tổng số truy vấn nguồn, mức bão hòa và tác động đến các key khác.

### 8.3. Kiểm tra dữ liệu stale

Tạo một thay đổi nguồn có version tăng dần. Phát sự kiện invalidation trễ hoặc sai thứ tự, sau đó đọc qua nhiều instance. Xác minh hệ thống không ghi lùi version và thời gian stale không vượt ngưỡng đã công bố. Lưu version nguồn, version cache, timestamp và trace của lần refresh.

## 9. Thiết kế kịch bản kiểm thử queue

### 9.1. Kiểm tra độ bền khi producer gửi message

Tạo message có ID duy nhất và ghi nhận phản hồi của producer. Ngắt broker hoặc kết nối tại các thời điểm khác nhau: trước khi broker nhận, sau khi broker nhận nhưng trước khi producer nhận ack, và sau khi ack. Sau phục hồi, đối chiếu message ID trong broker hoặc kết quả consumer với danh sách producer đã xác nhận.

Điểm quan trọng là xác định hợp đồng ack. Nếu producer nhận xác nhận thành công, message phải đáp ứng mức độ bền vững đã cam kết. Nếu kết quả gửi không rõ, producer cần retry an toàn và dùng ID ổn định để phát hiện duplicate.

### 9.2. Kiểm tra consumer và giao lặp

Tạo message thử, cho consumer thực hiện side effect có thể quan sát, rồi dừng consumer trước hoặc sau ack. Khởi động lại và xác minh:

- Message có được giao lại theo delivery semantics không?
- Consumer có nhận diện ID đã xử lý không?
- Side effect chỉ xảy ra một lần theo hợp đồng nghiệp vụ không?
- Offset hoặc ack có phản ánh đúng trạng thái commit không?

### 9.3. Kiểm tra backlog và phục hồi

Tạm dừng consumer trong khi producer tiếp tục gửi một lượng message có giới hạn. Theo dõi queue depth, event age và giới hạn dung lượng. Khởi động consumer, đo tốc độ xử lý và thời gian xả backlog. Xác minh không mất message, không có message bị xử lý vô hạn và các message hết hạn được xử lý theo chính sách.

### 9.4. Kiểm tra poison message và dead-letter

Một message không thể xử lý do schema sai, dữ liệu thiếu hoặc lỗi nghiệp vụ có thể bị retry liên tục. Cần xác minh retry limit, backoff, dead-letter queue, cảnh báo và quy trình sửa dữ liệu rồi replay. Dead-letter không phải nơi lưu trữ để quên; nó cần chủ sở hữu, thời hạn xử lý và bằng chứng rằng message được phục hồi hoặc loại bỏ theo quyết định có kiểm soát.

## 10. Thiết kế kịch bản kiểm thử trạng thái được lưu

### 10.1. Commit không rõ kết quả

Tạo transaction ghi một bản ghi có ID duy nhất. Mô phỏng mất kết nối sau khi database commit nhưng trước khi client nhận phản hồi. Gửi lại cùng idempotency key và xác minh chỉ có một hiệu ứng nghiệp vụ. Đồng thời kiểm tra cách API trả trạng thái cuối và cách người vận hành tra cứu giao dịch.

### 10.2. Restart tại ranh giới xử lý

Với worker hoặc stream processor, dừng tiến trình ở các điểm:

- Trước khi đọc message.
- Sau khi đọc nhưng trước khi xử lý.
- Sau side effect nhưng trước khi commit checkpoint.
- Sau checkpoint nhưng trước khi ack hoặc xác nhận offset, nếu kiến trúc có khoảng tách này.

Sau restart, xác minh message được xử lý lại hoặc tiếp tục đúng theo hợp đồng; không bỏ qua và không tạo side effect trùng.

### 10.3. Snapshot và khôi phục

1. Ghi một tập dữ liệu và sự kiện có sequence tăng dần.
2. Tạo snapshot/checkpoint theo quy trình.
3. Tiếp tục tạo thêm thay đổi và ghi lại các ID đã xác nhận.
4. Mô phỏng mất trạng thái hoặc khôi phục sang môi trường thử nghiệm.
5. Phục hồi snapshot cùng log/offset cần thiết.
6. Replay từ mốc được chọn.
7. Đối soát dữ liệu cuối với nguồn chuẩn và danh sách sự kiện đã xác nhận.

Đo thời gian đến khi chức năng thực sự hoạt động để so với RTO. Xác định mốc dữ liệu mới nhất và lượng thay đổi có thể mất để so với RPO. Nếu queue và database được phục hồi từ các mốc khác nhau, cần xác minh không phát lại thiếu hoặc lặp các sự kiện trong khoảng giao nhau.

## 11. Kiểm tra tính nhất quán giữa cache, queue và state

Một hệ thống có thể trả dữ liệu khác nhau tùy đường đọc. Ví dụ, database đã có trạng thái đơn hàng paid, projection trong read model vẫn là pending, còn cache giữ created. Nếu thiết kế cho phép eventual consistency, trạng thái trung gian có thể được chấp nhận trong giới hạn thời gian; nhưng hệ thống phải hội tụ và không được tạo side effect sai.

Nên xác định các bất biến:

- Mỗi event ID chỉ tạo tối đa một hiệu ứng nghiệp vụ.
- Version của projection không được giảm so với version đã xử lý.
- Cache không được giữ trạng thái cũ vượt quá stale limit.
- Mọi thay đổi nghiệp vụ cần phát sự kiện phải có bản ghi outbox tương ứng.
- Offset/checkpoint không vượt qua message mà side effect chưa được commit.
- Sau replay, trạng thái dẫn xuất khớp với dữ liệu nguồn theo quy tắc chuyển đổi.

Một quy trình đối soát có thể:

1. Chọn các entity thử nghiệm có ID duy nhất.
2. Ghi trạng thái nguồn và sequence/version trước thử nghiệm.
3. Phát sinh cập nhật, retry, lỗi và restart.
4. Thu thập trạng thái database, queue, checkpoint, projection và cache.
5. So sánh từng version, event ID và side effect.
6. Chờ trong giới hạn hội tụ đã định nghĩa rồi đối soát lại.
7. Ghi mọi sai lệch còn tồn tại và nguyên nhân.

Không nên so sánh các bản sao tại một thời điểm tùy ý nếu hệ thống cam kết eventual consistency. Cần đo cả thời gian hội tụ và xác minh trạng thái cuối không vi phạm bất biến.

## 12. SLI/SLO cho cache, queue và trạng thái

Chỉ số cần phản ánh thuộc tính quan trọng của từng cơ chế và kết quả đầu cuối:

| Thành phần | SLI gợi ý | Cách diễn giải |
|---|---|---|
| Cache | Tỷ lệ đọc trong giới hạn stale; cache hit ratio; latency | Hit ratio cao không chứng minh dữ liệu đúng; cần đo freshness |
| Queue | Tỷ lệ message hoàn tất đúng hạn; tuổi message cũ nhất; tỷ lệ dead-letter | Queue depth cần đi cùng tốc độ xử lý và event age |
| Consumer | Tỷ lệ side effect hợp lệ; tỷ lệ duplicate được loại an toàn | Phân biệt số lần giao với số hiệu ứng nghiệp vụ |
| State store | Tỷ lệ commit được xác nhận; số lỗi đối soát; độ trễ replication | Xác định điểm commit và nguồn chuẩn |
| Recovery | Thời gian khôi phục chức năng; dữ liệu mất; thời gian hội tụ | Đo theo RTO/RPO và kiểm tra dữ liệu thực tế |

Ví dụ mục tiêu minh họa:

- 99% cập nhật cache phản ánh version nguồn trong vòng 30 giây.
- 99% message thông báo được xử lý trong vòng 2 phút.
- Không có side effect thanh toán trùng sau khi consumer restart.
- Backlog thử nghiệm được xả trong 10 phút sau khi consumer phục hồi.
- Database và projection hội tụ theo sequence trong giới hạn đã định.

Các ngưỡng này phải được xác định theo yêu cầu nghiệp vụ và tải thực tế. Không dùng cache hit ratio làm chỉ số duy nhất cho chất lượng cache; cache có thể hit 99% nhưng trả dữ liệu sai. Không dùng queue depth làm chỉ số duy nhất cho queue; hàng đợi có thể nhỏ nhưng message đã quá hạn.

## 13. Ví dụ xuyên suốt: cập nhật trạng thái đơn hàng

Giả sử checkout ghi đơn hàng vào database. Trong cùng transaction, hệ thống ghi một outbox event. Publisher gửi event đến broker. Consumer cập nhật read model và phát thông báo. API tra cứu đọc từ cache đặt trước read model.

~~~mermaid
flowchart LR
    A[Checkout] --> DB[(Order DB)]
    DB --> O[(Outbox)]
    O --> P[Publisher]
    P --> Q[Queue]
    Q --> C[Consumer]
    C --> R[(Read model)]
    R --> K[Cache]
    C --> N[Notification]
    U[API tra cứu] --> K
~~~

### 13.1. Publisher dừng sau khi broker nhận message

Broker đã nhận event nhưng publisher chưa đánh dấu outbox đã gửi. Khi publisher restart, event có thể được gửi lại. Consumer cần deduplicate theo event ID để read model chỉ tăng version một lần và notification không bị gửi trùng ngoài hợp đồng.

### 13.2. Consumer dừng sau khi cập nhật read model

Read model đã được cập nhật nhưng consumer chưa ack. Broker giao lại message. Consumer cần nhận diện event đã xử lý hoặc thực hiện cập nhật idempotent. Kiểm tra số lần delivery và số lần thay đổi version; hai con số có thể khác nhau nhưng side effect nghiệp vụ không được lặp.

### 13.3. Cache không nhận invalidation

Read model đã chuyển sang version mới nhưng cache vẫn trả version cũ. Đo tuổi dữ liệu và thời gian hội tụ. Nếu stale limit bị vượt, API phải có hành vi đã định nghĩa, chẳng hạn đọc nguồn mới hơn hoặc thông báo dữ liệu đang cập nhật. Sau khi invalidation được phát lại, xác minh cache không ghi lùi version.

### 13.4. Khôi phục từ snapshot

Phục hồi database, outbox, queue offset và read model cần một chiến lược mốc nhất quán. Nếu read model được khôi phục cũ hơn offset consumer, hệ thống có thể bỏ qua event cần thiết. Nếu offset cũ hơn read model, event có thể được phát lại. Cần replay có kiểm soát, đối soát version và xác minh notification hoặc side effect bên ngoài không bị phát lại ngoài ý muốn.

## 14. Bằng chứng cần lưu trong bài kiểm thử

Một báo cáo đáng tin cậy cần lưu:

- Phiên bản ứng dụng, cấu hình cache/queue/state store và môi trường thử.
- ID entity, request, transaction và event dùng trong thử nghiệm.
- Timestamp nguồn, ingestion và processing; mốc bắt đầu/kết thúc fault.
- Cache key hoặc version, TTL, invalidation và kết quả đọc.
- Producer ack, broker metadata, delivery count, consumer offset và commit state.
- Queue depth, event age, ingress/egress rate, retry và dead-letter.
- Snapshot/checkpoint, mốc backup, sequence và dữ liệu khôi phục.
- Trace, log có correlation ID, metrics trước/trong/sau sự cố.
- Kết quả đối soát, số bản ghi thiếu/trùng và thời gian hội tụ.
- Thời gian phục hồi chức năng và phép đo RTO/RPO.

Nên lưu dữ liệu thô hoặc truy vấn có thể tái hiện kết quả, không chỉ lưu ảnh dashboard. Mỗi kết luận cần gắn với một tiêu chí đã đặt trước. Nếu môi trường thử không mô phỏng được durability thực tế của broker hoặc storage, ghi rõ giới hạn và không suy rộng kết quả sang production.

## 15. Checklist thiết kế kiểm thử

- [ ] Đã xác định nguồn dữ liệu chuẩn và các bản sao dẫn xuất.
- [ ] Cache có TTL, stale limit, invalidation và fallback được mô tả.
- [ ] Đã kiểm tra cache stampede và tải lên nguồn khi cache mất.
- [ ] Queue có delivery semantics, ack point, retry limit và chính sách dead-letter rõ.
- [ ] Consumer chịu được message giao lặp và có idempotency/deduplication.
- [ ] Thứ tự, partition key và version của sự kiện phù hợp với nghiệp vụ.
- [ ] Backlog được đo bằng cả chiều dài, tuổi message và tốc độ xả.
- [ ] State commit, checkpoint, offset và side effect có ranh giới nhất quán.
- [ ] Snapshot/backup có thể khôi phục cùng log hoặc offset tương ứng.
- [ ] Replay không làm mất hoặc lặp side effect bên ngoài.
- [ ] Cache, queue, projection và nguồn chuẩn hội tụ sau phục hồi.
- [ ] SLI/SLO đo freshness, completion, duplicate, durability và recovery phù hợp.
- [ ] Có đối soát dữ liệu và bằng chứng để kiểm tra RTO/RPO.

Cache, queue và trạng thái được lưu giúp hệ thống tiếp tục phục vụ khi một thành phần chậm hoặc tạm ngừng, nhưng chúng cũng tạo ra các bản sao, tiến độ và công việc đang chờ cần được đồng bộ. Kiểm thử độ tin cậy phải chứng minh dữ liệu không cũ quá giới hạn, message không bị mất hoặc tạo hiệu ứng trùng, checkpoint phản ánh đúng phần việc đã commit và hệ thống hội tụ sau phục hồi. Chỉ khi kiểm tra được cả trạng thái trong lúc lỗi lẫn kết quả cuối cùng, nhóm mới có bằng chứng đầy đủ về độ tin cậy của luồng nghiệp vụ.
