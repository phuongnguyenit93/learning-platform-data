# Quyết định chiến lược theo yêu cầu nhất quán và độ bền

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **nhất quán khi đọc** (*consistency*), **độ mới dữ liệu** (*freshness*) và **độ bền sau khi ghi** (*durability*); hiểu vì sao tốc độ cache không thể thay thế các bảo đảm này.
- Đặt yêu cầu cho một đường ghi: ai là nguồn chuẩn, thời điểm nào được trả thành công, có chấp nhận dữ liệu cũ hay mất dữ liệu khi sự cố hay không.
- So sánh **cache-aside với invalidation**, **write-through**, **write-around** và **write-behind/write-back** dưới góc nhìn giao dịch, đồng bộ, mất mạng và khôi phục sau lỗi.
- Chọn chiến lược phù hợp với thông tin hiển thị, giá bán, tồn kho, giao dịch tài chính và số liệu tổng hợp.
- Nhận biết điều Caffeine, Redis và Spring Cache có thể hỗ trợ; không nhầm chính sách lưu cache với bảo đảm transaction của nguồn dữ liệu.
- Thiết kế kiểm thử lỗi và metric để xác nhận hiệu năng, độ mới, độ bền và dung lượng trước khi triển khai.

## 1. Điểm khởi đầu: cache phục vụ hiệu năng, nguồn chuẩn chịu trách nhiệm về dữ liệu đúng

Trong hệ thống **DATA_CACHING**, ứng dụng dùng cache để giảm độ trễ và tải nguồn dữ liệu; đồng thời cần quản lý cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và chi phí bộ nhớ. Tuy nhiên, **chọn chiến lược ghi** bắt đầu từ điều kiện nghiệp vụ, không bắt đầu từ việc chọn Redis hay Caffeine.

Giả sử hệ thống có database của Pricing service và một Redis cache chứa `price:tenant-9:product-42`:

| Nơi lưu | Vai trò theo giả thiết | Điều xảy ra khi nơi này lỗi |
| --- | --- | --- |
| Database của Pricing | **Nguồn chuẩn** có transaction và độ bền theo cấu hình | Cần quy trình khôi phục dữ liệu, failover và xác định kết quả transaction |
| Redis | **Bản sao** để đọc nhanh | Có thể cache miss; hệ thống đọc lại từ nguồn nếu nguồn còn hoạt động |
| Caffeine trên từng instance | Bản sao local tùy chọn | Cache có thể biến mất khi process khởi động lại; các instance có thể lệch nhau |

Nếu Pricing đã ghi giá **120.000đ** vào nguồn chuẩn nhưng cache vẫn trả **100.000đ**, đây là vấn đề **nhất quán/độ mới**. Nếu hệ thống trả lời “đã lưu giá 120.000đ” nhưng sau sự cố cả nguồn chuẩn lẫn mọi bản ghi có thể khôi phục đều chỉ còn 100.000đ, đó là vấn đề **độ bền**. Hai vấn đề thường đi cùng nhau nhưng không giống nhau.

**Quy tắc trọng tâm:** cần biết *nơi nào có thẩm quyền*, *sự kiện nào chứng minh ghi thành công* và *bản sao được phép cũ đến mức nào* trước khi tối ưu cách ghi cache.

## 2. Hiểu đúng ba yêu cầu: nhất quán, độ mới và độ bền

### 2.1. Nhất quán là bảo đảm về những gì người đọc có thể quan sát

Một số mức bảo đảm thường được nhắc tới:

| Bảo đảm | Diễn giải theo hành vi | Ví dụ |
| --- | --- | --- |
| **Eventual consistency** | Nếu không còn ghi mới và cơ chế đồng bộ hoạt động, các bản sao cuối cùng hội tụ | Trang danh mục có thể hiển thị mô tả cũ trong một khoảng được chấp nhận |
| **Bounded staleness** | Giá trị cũ được phép tồn tại trong một giới hạn đã định nghĩa và đo được | Giá hiển thị có thể trễ tối đa một ngưỡng theo SLA cụ thể |
| **Read-your-writes** | Sau khi một người dùng ghi thành công, các lượt đọc tiếp theo của chính họ thấy thay đổi đó theo hợp đồng | Người sửa địa chỉ nhận lại địa chỉ mới ở trang hồ sơ |
| **Monotonic reads** | Một phiên đọc không thấy dữ liệu quay lùi về phiên bản đã cũ hơn phiên bản từng thấy | Đã thấy `version=8` thì không quay lại thấy `version=7` trong cùng phiên |
| **Strong consistency / linearizability** | Một thao tác đọc sau khi ghi đã hoàn tất phải thấy trạng thái phù hợp với thứ tự thời gian toàn cục của đối tượng | Quyết định dựa trên số dư phải phản ánh các giao dịch đã được xác nhận |

Các tên gọi trên mô tả **hợp đồng mong muốn**. Chỉ cấu hình TTL hoặc dùng Redis chung chưa bảo đảm những mức nhất quán mạnh. Chẳng hạn, ngay sau commit, read path vẫn có thể hit giá trị cũ cho đến khi invalidation hoàn tất.

**Độ mới** thường được đo bằng khoảng lệch giữa thời điểm nguồn chuẩn thay đổi và thời điểm bản sao phản ánh thay đổi. Một entry vừa được nạp vào cache vẫn có thể là dữ liệu cũ nếu nó đến từ database replica bị trễ hoặc một request đọc từ trước commit. Do đó **tuổi entry** không đồng nghĩa **tuổi dữ liệu so với nguồn chuẩn**.

### 2.2. Độ bền trả lời câu hỏi “sau khi báo thành công, dữ liệu có mất không?”

*Durability* đề cập đến khả năng thay đổi đã xác nhận vẫn có thể được khôi phục sau các loại lỗi thuộc giả thiết thiết kế: process chết, node mất điện, mạng lỗi, máy chủ hỏng hoặc nhiều thành phần lỗi đồng thời. Phải nói rõ **phạm vi sự cố được bảo vệ**; không có câu trả lời chung “lưu vào RAM là bền”.

Một số cách biểu diễn:

- **Điểm xác nhận ghi (acknowledgement boundary):** lúc nào API được trả `200 OK` hoặc trạng thái ghi thành công?
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận khi cần khôi phục sau sự cố, ví dụ về mặt thời gian hoặc lượng dữ liệu.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ theo điều kiện đã thống nhất.
- **Đường khôi phục:** bản ghi nằm trong transaction log, WAL, outbox, durable message log, bản sao đồng bộ hoặc hệ thống khác? Thành phần nào có thể phát lại?

Caffeine local không được coi là kho ghi bền. Redis có các lựa chọn persistence và replication, nhưng **ghi thành công vào Redis không mặc nhiên là đã ghi bền theo mọi loại lỗi**. Snapshot, AOF và sao chép có đặc tính mất dữ liệu, hiệu năng và failover khác nhau; phải xác minh cấu hình và mức bảo đảm thực tế. Không nên coi việc gửi lệnh Redis `SET` thành công là tương đương với một transaction commit bền vững ở database nghiệp vụ.

### 2.3. Những yêu cầu còn lại ảnh hưởng quyết định

- **Độ trễ ghi:** người dùng có thể đợi thêm một lần ghi nguồn và đồng bộ cache không?
- **Tần suất đọc/ghi:** dữ liệu đọc nhiều, ghi ít hay cập nhật liên tục?
- **Khả năng mất kết nối:** khi cache lỗi, API vẫn ghi vào database được không; khi database lỗi, có được tiếp nhận ghi tạm hay phải từ chối?
- **Quy mô:** bao nhiêu instance, bao nhiêu key phụ thuộc, bao nhiêu dữ liệu có thể bị eviction?
- **Thứ tự sự kiện:** có nguy cơ bản cập nhật cũ đến muộn ghi đè bản mới không?
- **Chi phí vận hành:** có đội ngũ quản lý queue bền vững, replay, đối soát, dead-letter và cảnh báo hay không?

## 3. Bốn chiến lược ghi phổ biến

Giả sử **database là nguồn chuẩn** và cache chỉ là bản sao, bảng sau mô tả các chiến lược ở mức khái niệm:

| Chiến lược | Đường ghi chủ đạo | Đường đọc | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- | --- | --- |
| **Cache-aside + invalidate** | Commit nguồn, rồi xóa key cache liên quan | Hit từ cache; miss thì đọc nguồn và nạp lại | Tương đối đơn giản, không phải tính lại mọi value khi ghi | Cửa sổ stale, lỗi invalidation, race giữa read-fill và evict |
| **Write-through** | Đường ghi phối hợp cập nhật nguồn và bản sao cache | Thường đọc cache trước | Cache có thể được làm mới chủ động sau thay đổi | Không có atomic commit giữa hai hệ thống nếu không có cơ chế riêng; xử lý lỗi phức tạp |
| **Write-around** | Ghi thẳng nguồn; bỏ qua cập nhật cache khi ghi, có thể evict các bản sao cũ | Miss thì đọc nguồn và cache theo chính sách | Tránh đưa dữ liệu ghi nhiều nhưng ít đọc vào cache | Nếu không evict đúng key cũ thì vẫn stale; miss đầu tiên sau ghi |
| **Write-behind / write-back** | Ghi trạng thái trung gian (thường là cache/queue) rồi đẩy xuống nguồn bất đồng bộ | Có thể đọc trạng thái vừa ghi từ lớp phía trước | Giảm độ trễ ghi, gộp nhiều thay đổi | Có khoảng chưa ghi bền ở nguồn; dễ mất hoặc đảo thứ tự ghi nếu thiếu log/queue bền vững |

**Lưu ý cách gọi:** các tài liệu có thể mô tả write-through hoặc write-behind theo chi tiết hơi khác nhau. Khi thiết kế hệ thống, cần ghi rõ **thứ tự thao tác, nơi lưu bền và thời điểm trả thành công** thay vì dựa hoàn toàn vào tên chiến lược.

### 3.1. Cache-aside: nguồn chuẩn ghi trước, xóa cache sau

Đường ghi thường thấy:

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant D as Database
    participant K as Cache
    U->>A: Update product
    A->>D: UPDATE trong transaction
    D-->>A: Commit thành công
    A->>K: Invalidate các key liên quan
    K-->>A: Kết quả xóa
    A-->>U: Phản hồi theo hợp đồng ghi
```

Ưu điểm là **giữ nguồn chuẩn là nơi ghi bền**, còn cache không cần nhận mọi lần ghi. Nếu một sản phẩm ít khi được đọc, nó không cần chiếm RAM trong cache ngay sau khi cập nhật.

Nhưng có ít nhất ba tình huống cần xử lý:

1. Database đã commit, cache chưa bị xóa: request khác vẫn có thể thấy giá cũ.
2. Database đã commit, lệnh xóa cache thất bại: giá cũ có thể tồn tại đến khi TTL hết hạn hoặc có cơ chế phục hồi.
3. Request đọc cache miss lấy bản cũ **trước commit**, sau đó ghi bản cũ vào cache **sau khi lệnh xóa hoàn tất**: cache có thể bị tái nhiễm dữ liệu cũ.

Vì vậy “commit rồi evict” là một **chiến lược giảm rủi ro hợp lý**, không phải một transaction nguyên tử giữa database và cache. Với yêu cầu cao hơn, có thể kết hợp transactional outbox/CDC, consumer retry, versioning và đọc nguồn cho quyết định quan trọng.

### 3.2. Write-through: cập nhật nguồn và cache trong một đường ghi

Một luồng cụ thể có thể là:

```text
write(request):
    validate(request)
    source.commit(newValue)      // thay đổi bền ở nguồn
    cache.put(key, newValue)     // làm mới bản sao
    return acknowledgement
```

Trong ví dụ trên, ứng dụng **làm mới cache ngay** sau khi nguồn commit, thay vì chỉ evict. Nếu mọi đường ghi đều đi qua cùng một cơ chế và không có lỗi, lần đọc sau có thể hit ngay value mới, tránh miss đầu tiên. Nhưng:

- **Nguồn commit rồi cache put thất bại:** nguồn đã mới, cache có thể cũ.
- **Cache put trước nguồn commit:** nếu transaction nguồn rollback, cache có thể chứa dữ liệu chưa từng hợp lệ.
- **Hai writer chạy đồng thời:** lệnh put của writer cũ đến muộn có thể ghi đè bản mới hơn nếu không có thứ tự hoặc kiểm tra version nguyên tử.
- **Một value là projection tổng hợp:** không phải lúc nào writer cũng có đủ thông tin để tính lại value chính xác.
- **Thời điểm ack:** nếu chờ cả source và cache, độ trễ ghi tăng và xử lý thất bại một phần khó hơn; nếu trả success ngay sau source commit, cache mới là best effort và tính nhất quán phải được quy định tương ứng.

Write-through chỉ mang lại bảo đảm nhất quán mạnh khi **cơ chế phối hợp thực sự thực thi được bảo đảm đó**. Một cặp lệnh `database.commit(); redis.set(...)` không thể tự trở thành giao dịch nguyên tử xuyên hai hệ thống.

### 3.3. Write-around: không đẩy mọi lần ghi vào cache

Khi workload ghi thường xuyên nhưng ít khi đọc lại, cập nhật cache theo từng lần ghi gây lãng phí CPU, mạng và RAM. Write-around có thể:

1. Commit thay đổi vào nguồn chuẩn.
2. **Không chủ động đưa giá trị mới vào cache**.
3. Nếu có entry cũ, **phải vô hiệu hóa hoặc có chính sách ngăn trả stale**.
4. Lần đọc có nhu cầu mới nạp lại dữ liệu nếu có lợi.

Trong ứng dụng cache-aside, ghi nguồn rồi evict cache có thể được xem là một dạng triển khai write-around. Tên gọi có vùng chồng lấn; điều quan trọng là **không giữ lại bản cũ một cách vô tình**.

Ví dụ nhật ký giao hàng được ghi liên tục nhưng màn hình tra cứu chỉ đọc một tập nhỏ theo shipmentId: không cần đưa ngay tất cả bản ghi mới vào cache; để lần đọc thực sự quyết định key nào được giữ.

### 3.4. Write-behind: ghi nhanh trước, đẩy xuống nguồn sau

Một write-behind đơn giản có thể nhận lệnh ghi vào cache hoặc bộ đệm, trả success ngay và dùng worker ghi nguồn về sau:

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant B as Buffer or cache
    participant W as Writer worker
    participant D as Durable database
    U->>A: Update counter
    A->>B: Ghi tạm
    B-->>A: Đã nhận
    A-->>U: ACK sớm
    Note over B,D: Có một khoảng chưa commit vào database
    B-->>W: Lấy cập nhật để xử lý
    W->>D: Commit cập nhật
    D-->>W: Thành công
```

Write-behind có thể giảm độ trễ ghi và cho phép gom nhiều lần tăng bộ đếm vào một lần ghi nguồn. Đổi lại, tại thời điểm **ACK sớm**, database có thể **chưa có thay đổi**.

Nếu buffer chỉ ở RAM, process/node chết trước flush có thể làm mất các ghi đã được xác nhận. Nếu buffer có persistence, replication hoặc queue bền vững, rủi ro giảm nhưng cần **chứng minh chính xác điểm nào đã được lưu bền trước khi ACK**. Trường hợp durable log là bản ghi chính có thẩm quyền, còn database được dựng lại bất đồng bộ từ log, kiến trúc đã chuyển sang mô hình nguồn chuẩn dựa trên log; phải mô tả lại vai trò của database và cache cho đúng.

Write-behind đòi hỏi giải quyết:

- **Thứ tự:** nhiều lần ghi cùng key phải được áp dụng đúng quy tắc, ví dụ không dùng bản version cũ đè bản mới.
- **At-least-once và idempotency:** worker có thể xử lý lại sau timeout; phép cộng cần eventId/dedup hoặc mô hình bảo đảm riêng để không đếm hai lần.
- **Backpressure:** queue đầy thì từ chối, giảm tốc, hay mất dữ liệu? Chính sách phải rõ.
- **Eviction:** cache bị đuổi khỏi RAM **không được làm mất ghi chưa flush**. Dùng một cache có eviction thông thường làm hàng đợi ghi duy nhất là nguy hiểm.
- **Lỗi vĩnh viễn:** record không hợp lệ hoặc vi phạm ràng buộc database phải có cơ chế retry có giới hạn, dead-letter, điều tra và đối soát.
- **Đọc sau ghi:** người dùng đọc từ node khác có thấy trạng thái vừa ACK không? Nếu nguồn chưa được cập nhật, cần quy tắc riêng.

Với số dư, đơn hàng đã xác nhận hoặc cập nhật quyền truy cập quan trọng, **không nên ACK từ một cache dễ mất** khi nghiệp vụ đòi hỏi độ bền ở nguồn. Write-behind chỉ phù hợp khi yêu cầu cho phép độ trễ ghi nguồn, có quy trình khôi phục được kiểm chứng và chi phí vận hành tương xứng.

## 4. Đưa yêu cầu thành bảng quyết định

Không nên chọn chiến lược theo câu “Redis rất nhanh”. Hãy lập **hợp đồng ghi**:

| Câu hỏi | Ví dụ câu trả lời rõ ràng | Ảnh hưởng đến lựa chọn |
| --- | --- | --- |
| Nguồn chuẩn là gì? | PostgreSQL của Billing | Không được ACK thành công chỉ vì Caffeine có value |
| Sau ACK, có được mất thay đổi không? | Không chấp nhận mất giao dịch đã hoàn tất trong phạm vi bảo đảm của hệ thống | Cần điểm commit bền tại nguồn có thẩm quyền |
| Người vừa ghi phải đọc thấy gì? | Phải thấy thay đổi ngay | Có thể đọc trực tiếp nguồn/giữ phiên bản tối thiểu của session |
| Người khác được thấy cũ bao lâu? | Giá hiển thị chấp nhận trễ ngắn, được đo | Cache-aside + invalidation + TTL/đối soát có thể phù hợp |
| Khi cache không sẵn sàng? | API vẫn được ghi trực tiếp vào database | Cache là thành phần tối ưu, không là điều kiện để ghi bền |
| Khi database không sẵn sàng? | API từ chối xác nhận ghi | Tránh trả success giả khi nguồn không commit |
| Tải ghi so với đọc? | 100.000 lần tăng counter/phút, chỉ đọc số tổng hợp mỗi giây | Xem xét batch/aggregate; chỉ dùng write-behind nếu đủ bảo đảm |
| Ai chịu trách nhiệm retry/sự kiện? | Writer ghi outbox, consumer cache retry và cảnh báo | Xác định cửa sổ không đồng bộ và khả năng phục hồi |

**Không có một ma trận “cache-aside = nhất quán yếu, write-through = nhất quán mạnh” áp dụng trong mọi hệ thống.** Độ mạnh được quyết định bởi **cách triển khai, thứ tự commit, cơ chế phối hợp và đường đọc**, không chỉ bởi tên chiến lược.

## 5. Ví dụ chọn chiến lược theo loại dữ liệu

| Loại dữ liệu | Yêu cầu chủ đạo | Lựa chọn khởi đầu | Vì sao |
| --- | --- | --- | --- |
| Mô tả sản phẩm | Đọc nhiều, ghi ít; chấp nhận stale ngắn | **Cache-aside + evict sau commit**, TTL dự phòng | Dễ áp dụng, nguồn giữ quyền xác định dữ liệu chuẩn |
| Giá hiển thị trên trang | Nhiều lượt đọc; thay đổi cần hiện tương đối nhanh | **Source-first invalidation** kết hợp event/outbox, theo dõi lag | Giảm tải read, có cơ chế phát hiện và khôi phục sai lệch |
| Giá chốt đơn | Không được dựa vào giá cache cũ khi quyết định thanh toán | **Ghi/kiểm tra nguồn theo transaction**, cache chỉ hỗ trợ hiển thị | Tách quyết định nghiệp vụ khỏi cache stale |
| Tồn kho đặt giữ chỗ | Cạnh tranh cao, không bán vượt số lượng hợp lệ | **Thao tác nguyên tử có điều kiện ở nguồn** | TTL hoặc cache hit không bảo đảm chống oversell |
| Hồ sơ người dùng vừa sửa | Cần read-your-writes; các reader khác có thể chấp nhận trễ ngắn | Source-first + evict; phiên của writer đọc nguồn khi cần | Thỏa mãn trải nghiệm người ghi dù invalidation chưa hội tụ toàn hệ thống |
| Bộ đếm lượt xem | Tải ghi cao, có thể chấp nhận chậm cập nhật hoặc mất một phần theo chính sách | **Batch/aggregation**, cân nhắc write-behind có buffer bền | Giảm write amplification nếu rủi ro dữ liệu đã được chấp thuận |
| Số dư tài khoản hoặc bút toán | Bảo đảm ghi bền, thứ tự và tính đúng đắn nghiêm ngặt | **Nguồn giao dịch/ledger có thẩm quyền**, cache không tham gia xác nhận thành công | Không được để mất giao dịch khi cache/queue dễ mất |

Ví dụ cuối bảng **không cấm mọi cache** trong hệ thống tài chính: cache vẫn có thể phục vụ dữ liệu tham khảo. Điều phải bảo vệ là quyết định thay đổi số dư hoặc xác nhận bút toán không dựa vào một bản sao không có bảo đảm cần thiết.

### Trường hợp cần cân bằng hai nhóm người đọc

Một Pricing API đổi giá thành công và trả response mới cho người quản trị. Trong lúc event invalidation đang truyền, khách hàng khác vẫn có thể nhìn thấy giá cũ trong cache. Nếu hợp đồng yêu cầu:

- **Người quản trị vừa ghi:** cần đọc thấy giá mới ngay.
- **Khách xem sản phẩm:** cho phép dữ liệu cũ trong một cửa sổ hữu hạn.
- **Checkout:** phải xác nhận giá được chấp nhận tại nguồn Pricing.

Ta có thể thiết kế ba đường đọc khác nhau thay vì cố dùng một TTL hoặc một cơ chế cache chung cho mọi nhu cầu. Điều này giúp giữ hiệu năng ở đường hiển thị mà không đánh đổi tính đúng đắn của giao dịch.

## 6. Thời điểm xác nhận thành công là quyết định quan trọng nhất

Giả sử write-through ghi vào database rồi vào Redis:

```text
T1: database commit thành công
T2: Redis SET hoặc DEL timeout
T3: API phải phản hồi cho client
```

Không nên coi T2 là “cập nhật đã rollback”: database có thể **đã commit**, trong khi Redis có thể đã nhận lệnh hoặc chưa. Nếu API trả lỗi rồi client retry một thao tác **không idempotent**, nghiệp vụ có nguy cơ được thực hiện hai lần.

Thiết kế cần xác định:

1. **ACK theo nguồn chuẩn:** trả thành công sau commit nguồn, ghi nhận việc đồng bộ cache là nhiệm vụ hậu commit có retry/outbox; chấp nhận cửa sổ stale theo hợp đồng.
2. **ACK theo cả nguồn và cache:** client chỉ được xác nhận sau khi cả hai trả thành công; vẫn phải giải quyết lỗi một phần vì không có rollback nguyên tử mặc định. Có thể phù hợp với yêu cầu cụ thể, nhưng không tự tạo bảo đảm mạnh hơn khi failover.
3. **ACK theo durable queue/log:** chấp nhận ghi khi lệnh đã vào kho sự kiện đủ bền; database nhận bất đồng bộ. Khi đó cần tuyên bố rõ **điểm ghi bền có thẩm quyền** là queue/log, thiết kế replay, dedup, versioning và trạng thái “đang xử lý” cho client.

Nếu dữ liệu phải được đảm bảo ngay trong database, lựa chọn (3) có thể không đáp ứng hợp đồng dù queue có độ bền tốt: database vẫn chưa commit tại thời điểm client nhận thành công. Cần nêu đúng ý nghĩa của trạng thái ACK, ví dụ “đã nhận yêu cầu xử lý” khác với “đã hoàn tất giao dịch”.

## 7. Các cửa sổ lỗi và cách phục hồi

| Điểm gặp lỗi | Trạng thái có thể xảy ra | Phản ứng phù hợp |
| --- | --- | --- |
| Trước commit nguồn | Dữ liệu chuẩn chưa đổi | Rollback, trả lỗi phù hợp; không phát invalidation như một thay đổi đã hoàn tất |
| Sau commit, trước invalidation | Nguồn mới, cache có thể cũ | Event bền/outbox và retry; TTL dự phòng; đo lag |
| Invalidation timeout | Không biết lệnh xóa có tới cache không | Retry idempotent có giới hạn và xác minh theo quy trình |
| Reader tải giá cũ rồi ghi cache sau invalidation | Cache bị tái nhiễm bản cũ | Version/generation, ghi có điều kiện nguyên tử hoặc bảo đảm độ mới ở nguồn |
| Cache write-through thất bại sau source commit | Nguồn mới nhưng cache chưa mới | Phân biệt lỗi cache với trạng thái commit; invalidate lại/đối soát |
| Write-behind buffer chưa ghi bền bị mất | Thay đổi đã ACK có thể mất | Không dùng ACK này cho dữ liệu đòi hỏi bền; dùng log bền và kiểm thử crash |
| Worker write-behind gửi lặp | Có thể áp dụng ghi hai lần | EventId/idempotency hoặc phép cập nhật được thiết kế an toàn |
| Nguồn đọc là replica trễ | Refill từ nguồn đọc phụ có thể nhận value cũ | Đọc primary khi cần, version check hoặc điều chỉnh hợp đồng |
| Cache nhiều instance | Local cache mỗi process khác nhau | Fan-out invalidation hoặc phạm vi cache chung; TTL/đối soát |
| Eviction khi chưa flush | Ghi chưa chuyển xuống nguồn có thể biến mất | Tách durable pending log khỏi cache có thể eviction; backpressure |

### Lưu ý về Redis persistence và replication

Redis có thể dùng snapshot hoặc append-only file, đồng thời replication sang replica; mỗi cấu hình có độ trễ và khả năng mất dữ liệu khác nhau. Ngay cả khi sử dụng những tùy chọn này, **không được mặc nhiên đồng nhất việc ghi Redis thành công với bảo đảm đồng bộ, ghi bền và failover như transaction của nguồn nghiệp vụ**. Các cơ chế xác nhận replication cũng phải được hiểu theo phạm vi riêng: có replica nhận bản ghi không có nghĩa mọi bản sao đã ghi bền hoặc failover không thể mất ghi.

Điểm thực dụng: nếu Redis được thiết kế là **cache**, hãy cho phép dữ liệu cache mất đi và có cách nạp lại từ nguồn chuẩn. Nếu Redis đang mang **dữ liệu duy nhất không thể mất**, đó không còn là câu chuyện “chỉ là cache”; phải đánh giá Redis như kho dữ liệu chính theo yêu cầu độ bền riêng.

## 8. Caffeine, Redis và Spring Cache hỗ trợ được gì?

| Công nghệ | Khả năng hữu ích | Điều cần thiết kế bên ngoài |
| --- | --- | --- |
| **Caffeine** | Cache RAM trong JVM; TTL, eviction, cache loader, tính toán đồng thời theo key trong những API phù hợp | Không giữ dữ liệu qua restart; không tự đồng bộ giữa các instance; không commit cùng database |
| **Redis** | Cache dùng chung, TTL, lệnh ghi/xóa key, hạn mức bộ nhớ và eviction; có lựa chọn persistence | Không tự biết database commit; replication/failover có giới hạn; transaction xuyên Redis–database cần kiến trúc riêng |
| **Spring Cache** | Abstraction `@Cacheable`, `@CacheEvict`, `@CachePut` và `CacheManager` | Không tự quyết định write-through/write-behind bền vững; thứ tự transaction advice và cache advice phải được kiểm tra |

### Spring Cache: ví dụ nguồn là nơi xác nhận ghi

Đoạn code dưới minh họa **commit nguồn trước, phát tín hiệu xóa cache sau commit**. Nó phù hợp với hướng source-first khi cache chỉ là bản sao; **không phải** giải pháp chịu được process crash ngay sau commit nếu chỉ dùng sự kiện trong bộ nhớ:

```java
record PriceChanged(String tenantId, long productId) {}

@Service
class PricingWriteService {
    private final PriceRepository repository;
    private final ApplicationEventPublisher events;

    PricingWriteService(
            PriceRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changePrice(String tenantId, long productId, BigDecimal price) {
        if (price.signum() < 0) {
            throw new IllegalArgumentException("Price must be nonnegative");
        }
        if (repository.updatePrice(tenantId, productId, price) != 1) {
            throw new IllegalArgumentException("Product not found");
        }
        events.publishEvent(new PriceChanged(tenantId, productId));
    }
}

@Component
class PriceCacheInvalidator {
    private final CacheManager cacheManager;

    PriceCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(PriceChanged event) {
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("displayPrice"));
        cache.evict(event.tenantId() + ":" + event.productId());
    }
}
```

Ở đây giả định:

- Có transaction Spring đang hoạt động, lệnh `changePrice` đi qua Spring proxy; mọi đường ghi khác cũng phải phát thay đổi theo hợp đồng.
- Key đọc của `displayPrice` đúng bằng `tenantId:productId`; nếu giá khác nhau theo thị trường hoặc tiền tệ thì phải mở rộng key và phạm vi invalidation.
- `AFTER_COMMIT` thực sự chạy sau commit của transaction được quản lý; lỗi listener sau commit **không làm transaction database rollback**.
- Nếu dùng Caffeine trên nhiều instance, listener chỉ xóa local cache tại instance nhận sự kiện; cần fan-out hoặc mô hình khác.

Nếu việc không mất invalidation là một yêu cầu, hãy ghi **transactional outbox** trong cùng transaction database với lần đổi giá, rồi có publisher/consumer retry thay cho chỉ dựa vào sự kiện nội bộ. Khi xây dựng outbox, hãy đảm bảo ghi sự kiện **chỉ khi UPDATE hợp lệ**, xử lý event trùng và giữ trạng thái để kiểm tra/khôi phục.

### Vì sao không chỉ dùng `@CachePut`?

`@CachePut` yêu cầu phương thức chạy và thường ghi kết quả vào cache sau khi thực thi. Nó hữu ích cho một số luồng cập nhật bản sao, nhưng **không tự tạo giao dịch nguyên tử giữa database và cache**. Khi đặt cùng `@Transactional` cần xem thứ tự interceptor, trạng thái rollback và các cuộc gọi qua proxy. Nếu một lần cập nhật ảnh hưởng nhiều projection, một lời gọi `@CachePut` cũng chưa chắc làm mới tất cả các entry có liên quan.

### Pseudo-code cho đường write-behind có bảo đảm rõ hơn

Thay vì xem Caffeine như hàng đợi ghi bền, có thể mô hình hóa:

```text
acceptChange(command):
    validate(command)
    event = durableLog.append(commandId, key, value, sourceVersion)
    waitUntilDurabilityPolicySatisfied(event)
    return ACCEPTED_FOR_PROCESSING

backgroundWorker:
    for event in durableLog.readUncommitted():
        applyIdempotentlyToSource(event)
        markProcessedAfterSourceCommit(event)
        updateOrInvalidateReadCacheWithVersionChecks(event)
```

**Ý nghĩa:** client nhận “đã tiếp nhận và lưu bền để xử lý” theo chính sách log, **chưa đồng nghĩa database đã hoàn tất thay đổi**. Hợp đồng cần định nghĩa trạng thái chờ/đã thực hiện/thất bại, thứ tự xử lý theo key, eventId, cách làm lại khi crash và điều kiện bão hòa queue. Nếu yêu cầu “ghi thành công nghĩa là database đã commit”, không được dùng phản hồi `ACCEPTED_FOR_PROCESSING` như kết quả cuối cùng.

## 9. Quy trình ra quyết định từng bước

### Bước 1: xác định nguồn chuẩn và điểm ACK

Viết một câu có thể kiểm thử, chẳng hạn: **“Chỉ trả thành công cho việc đổi số dư sau khi transaction ledger đã commit theo chính sách độ bền của hệ thống.”** Hoặc: **“Sự kiện lượt xem được chấp nhận khi đã ghi bền trong log; dashboard có thể cập nhật sau.”**

Nếu không nói rõ ACK nghĩa là gì, việc so sánh chiến lược ghi sẽ trở nên vô nghĩa.

### Bước 2: xác định yêu cầu đọc sau ghi

Nêu rõ người vừa ghi có cần thấy kết quả ngay không, người khác được phép thấy bản cũ bao lâu, các lần đọc có cần snapshot nhất quán giữa nhiều key không. Không ép mọi read path dùng cùng mức bảo đảm: nội dung trang, tổng tiền lúc thanh toán và tác vụ phân quyền có thể khác nhau.

### Bước 3: liệt kê các đường ghi và lỗi có thể xảy ra

Phải bao phủ API, batch, admin, migration, CDC và cả cơ chế failover. Ghi rõ trường hợp database commit rồi cache timeout, process chết sau commit, event đến trùng/sai thứ tự và read-fill race.

### Bước 4: loại chiến lược không đáp ứng điều kiện bắt buộc

Nếu **không được mất bất cứ thay đổi đã xác nhận nào trong phạm vi bảo đảm được chọn**, loại mọi cách ACK khi ghi mới chỉ tồn tại ở cache RAM dễ mất. Nếu **mọi reader phải đọc mới ngay sau commit**, một cache-aside thông thường với invalidation bất đồng bộ không đủ, cần đường đọc/điều phối có bảo đảm mạnh hơn.

### Bước 5: lựa chọn phương án ít phức tạp đáp ứng hợp đồng

- Đọc nhiều, ghi ít, cho phép stale có giới hạn: thử **cache-aside + invalidation sau commit + TTL dự phòng**.
- Ghi nhiều, ít đọc lại: **write-around** hoặc chỉ cache tập dữ liệu thực sự hot.
- Cần cache được cập nhật chủ động và có thể chịu chi phí đồng bộ: xem **write-through** với quy tắc khi lỗi một phần.
- Có thể trì hoãn ghi nguồn, có durable log, replay, backpressure và hợp đồng ACK riêng: cân nhắc **write-behind**.
- Yêu cầu transaction mạnh ở quyết định nghiệp vụ: **đọc/ghi nguồn có thẩm quyền**; cache có thể hỗ trợ đường hiển thị nhưng không xác nhận quyết định.

### Bước 6: chỉ tối ưu sau khi đã đo

Đo latency, hit ratio, QPS nguồn, kích thước cache, eviction và đặc biệt **thời gian dữ liệu cũ tồn tại** cùng **mức mất dữ liệu khi thử lỗi**. Tăng hit ratio mà làm sai giá chốt đơn không phải cải thiện hệ thống.

## 10. Bảng quyết định rút gọn

| Bảo đảm cần ưu tiên | Hướng thiết kế | Điều phải kiểm chứng |
| --- | --- | --- |
| Ghi bền ngay tại nguồn | Source-first: commit nguồn rồi invalidate/update cache | ACK được gửi đúng sau commit; cache lỗi không làm hiểu sai trạng thái ghi |
| Read-your-writes | Đọc nguồn hoặc dùng phiên bản tối thiểu theo session | Lượt đọc sau ghi không quay về bản cũ do cache/replica |
| Stale có giới hạn | Invalidation có retry + TTL + đối soát theo version | p95/p99 stale dưới ngưỡng theo điều kiện xác định |
| Thông báo không bị mất khi app chết | Transactional outbox/CDC với consumer retry | Crash sau commit vẫn còn sự kiện để xử lý |
| Ghi rất nhanh, cho phép cập nhật nguồn bất đồng bộ | Write-behind trên durable queue/log có backpressure | Sau ACK, có thể replay; xử lý lặp và failover đúng |
| Không chấp nhận dữ liệu cache làm sai quyết định | Nguồn transactional/kiểm tra nguyên tử tại lúc quyết định | Không thể dùng stale cache để vượt điều kiện nghiệp vụ |

## 11. Kiểm thử lỗi để đánh giá bảo đảm thực sự

Thiết kế môi trường kiểm thử có khả năng **chặn, làm trễ hoặc gây lỗi** có chủ đích tại từng ranh giới. Kiểm thử chỉ đường đi “mọi thứ thành công” sẽ không phân biệt được các chiến lược ghi.

| Kịch bản | Cách gây lỗi | Kết quả cần quan sát |
| --- | --- | --- |
| Nguồn rollback | Cập nhật xong rồi buộc transaction rollback | Không xác nhận thay đổi; không có value cache mới giả |
| Cache lỗi sau commit | Redis timeout khi invalidate/write-through | Source vẫn có trạng thái đúng; có retry/đối soát và phản hồi API phù hợp |
| Process chết sau commit | Dừng instance trước khi gửi event | Nếu dùng outbox, sự kiện được lưu bền và xử lý lại khi khôi phục |
| Reader ghi bản cũ | Reader load v1, writer commit v2 và evict, reader put v1 | Phát hiện stale-refill; bảo vệ version nếu hợp đồng cần |
| Hai writer cạnh tranh | Cố ý đảo thứ tự event v2/v3 | Không ghi lùi phiên bản khi refresh |
| Redis failover | Ép chuyển vai trò và mô phỏng replica trễ | Bảo đảm persistence/replication đúng với giả thiết; cache có thể nạp lại |
| Write-behind crash trước flush | ACK rồi dừng node khi pending queue còn dữ liệu | Các ACK đã được định nghĩa là bền vẫn replay được; hoặc phát hiện rõ giới hạn mất dữ liệu |
| Write-behind retry lặp | Worker timeout sau khi nguồn commit, chạy lại event | Không nhân đôi bút toán/bộ đếm nếu logic yêu cầu exactly-once effect |
| Queue đầy | Chặn nguồn, tăng tốc ghi vào queue | Có backpressure, giới hạn RAM/disk và trạng thái lỗi/đang chờ rõ ràng |
| Caffeine nhiều instance | Ghi qua A, đọc trên B | B đáp ứng chính sách invalidation hoặc stale đã công bố |
| Mất nguồn lâu | Tắt database, request đọc/ghi vẫn đến | Cache fallback chỉ trả dữ liệu cũ nếu hợp đồng cho phép; ghi không ACK sai |

**Kiểm thử độ bền** cần so sánh cả trạng thái tại nguồn và trạng thái được ứng dụng **đã xác nhận cho client**. Chỉ kiểm tra giá trị cuối sau một run “không lỗi” không chứng minh không mất ghi khi crash.

## 12. Những chỉ số phục vụ quyết định và vận hành

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Hiệu năng đọc | Cache hit/miss ratio, API p95/p99, QPS nguồn | Cache có giảm độ trễ và tải nguồn không? |
| Hiệu năng ghi | Write latency p95/p99, source commit latency, cache update latency | Chiến lược ghi thêm bao nhiêu thời gian? |
| Độ mới | Commit-to-invalidation lag, stale response/version mismatch rate | Bản sao khác nguồn chuẩn bao lâu? |
| Độ bền | Số ACK chưa có durable commit theo hợp đồng, số event chưa flush, thời gian backlog | Có nguy cơ mất ghi đã được xác nhận không? |
| Khả năng phục hồi | Retry count, dead-letter, oldest pending event age, time to converge | Sau lỗi hệ thống có hội tụ và phát hiện được vấn đề không? |
| Tải và dung lượng | Cache memory, eviction, queue bytes, write buffer age | Có tràn bộ nhớ hoặc mất pending write vì eviction không? |
| Nhất quán theo phiên | Số lần read-your-writes vi phạm, version regression | Client có thấy dữ liệu lùi phiên bản không? |

Với write-behind, cần bổ sung **số ghi đã ACK nhưng chưa được áp dụng tại nguồn**, tuổi của bản ghi lâu nhất và ngưỡng backlog cho phép. Với cache-aside, cần đo cả **tỷ lệ invalidation thất bại** lẫn **thời gian stale thực tế**, vì lệnh evict thành công vẫn có thể xảy ra race khiến dữ liệu cũ được nạp lại.

Các chỉ số RPO/RTO phải được diễn giải bằng tình huống thử lỗi có thật. Không nên tuyên bố “RPO bằng 0” chỉ vì có replica hoặc AOF mà chưa chứng minh bảo đảm khi node/zone mất, failover và acknowledgement bị gián đoạn.

## 13. Bài tập thực hành: thiết kế cho ba workload

Một hệ thống thương mại điện tử có ba nhóm dữ liệu:

1. **Catalog:** 800.000 sản phẩm, phần lớn lượt đọc là xem chi tiết, mỗi ngày chỉ một tỷ lệ nhỏ sản phẩm được sửa mô tả. Có thể chấp nhận mô tả cũ tối đa trong một cửa sổ đã thống nhất.
2. **Order:** mỗi đơn hàng phải ghi bền trước khi trả “đã đặt hàng”, có cập nhật đồng thời tồn kho, người vừa đặt hàng phải thấy trạng thái chính xác.
3. **View counter:** ghi hàng chục nghìn lượt xem mỗi giây; báo cáo cho phép trễ vài phút, và nghiệp vụ chấp nhận hoặc không chấp nhận một mức mất đếm nhỏ tùy chính sách được đưa ra.

Hãy tạo một bảng với các cột **nguồn chuẩn, điểm ACK, yêu cầu read-after-write, mức stale, chiến lược, cơ chế phục hồi, metric**. Trả lời:

1. Vì sao Catalog thường phù hợp với cache-aside + invalidation sau commit hơn một cache write-through cho mọi lần sửa?
2. Có được xác nhận đơn hàng chỉ dựa trên `SET redis:order:...` thành công không nếu Redis đang làm cache? Vì sao?
3. Với view counter, nếu chấp nhận mất tối đa một phần số lượt xem, write-behind RAM-only có đáp ứng yêu cầu không? Điều kiện đo và giới hạn mất dữ liệu cần công bố là gì?
4. Nếu chính sách đổi thành **không được mất bản ghi đếm đã ACK**, cần thay đổi điểm ACK hoặc nơi lưu thế nào?
5. Khi consumer invalidation bị chậm 90 giây, khách nhìn thấy giá cũ nhưng Checkout vẫn xác minh giá mới ở Pricing: lỗi nào là vấn đề về độ mới hiển thị, lỗi nào sẽ là vấn đề về tính đúng của giao dịch?
6. Một request đọc dữ liệu v1 trước khi writer commit v2 nhưng ghi cache v1 sau khi writer đã evict: chiến lược ghi nào bị ảnh hưởng, và cần kiểm soát bằng cách nào?

**Gợi ý:** Với Catalog, nguồn chuẩn và outbox/CDC có thể quản lý thay đổi còn Redis/Caffeine làm bản sao; Order cần một nguồn transactional có thẩm quyền; View counter cần định nghĩa rõ mức mất dữ liệu trước khi quyết định bộ đệm RAM hay log bền. Không đánh giá giải pháp chỉ bằng độ trễ trung bình: hãy thử crash đúng khoảng trước khi flush.

## 14. Checklist trước khi chốt chiến lược ghi

- [ ] Đã chỉ định chủ sở hữu dữ liệu, nguồn chuẩn và đường ghi được phép.
- [ ] Đã định nghĩa **ACK nghĩa là gì**, nguồn nào phải commit trước khi trả thành công.
- [ ] Có yêu cầu rõ cho read-your-writes, monotonic reads, stale tối đa và quyết định cần tính nhất quán mạnh.
- [ ] Đã xác định mức mất dữ liệu chấp nhận, RPO/RTO và loại sự cố trong phạm vi bảo đảm.
- [ ] Đã so sánh cache-aside, write-through, write-around, write-behind theo workload thực tế.
- [ ] Không dùng cache dễ mất làm nơi duy nhất chứa ghi đã được xác nhận là bền.
- [ ] Đã xử lý rollback, commit rồi cache timeout và trạng thái “không biết chắc kết quả”.
- [ ] Với invalidation, có TTL dự phòng, retry/outbox/CDC và phạm vi key phụ thuộc chính xác.
- [ ] Với refresh/write-through, đã xét event sai thứ tự, ghi lùi phiên bản và nhiều projection.
- [ ] Với write-behind, có durable queue/log theo hợp đồng, idempotency, backpressure và replay khi crash.
- [ ] Đã xác định sự khác nhau giữa Redis dùng chung, Caffeine local và cache nhiều tầng.
- [ ] Những quyết định nghiệp vụ quan trọng được xác thực bởi nguồn có bảo đảm thích hợp.
- [ ] Đo được latency, tải nguồn, stale, pending writes, retry, eviction, memory và các vi phạm nhất quán.
- [ ] Đã kiểm thử đồng thời đọc/ghi, failover, lỗi một phần và khôi phục sau sự cố.

## Kết luận

Việc chọn chiến lược ghi cache là một quyết định về **hợp đồng dữ liệu**: ai có thẩm quyền, khi nào lời xác nhận ghi có hiệu lực, dữ liệu có thể cũ bao lâu và loại sự cố nào không được làm mất thay đổi đã xác nhận. **Cache-aside** và **write-around** thường hợp với nguồn chuẩn bền vững và lưu bản sao theo nhu cầu đọc; **write-through** cần quản lý lỗi giữa nguồn và cache; **write-behind** chỉ an toàn theo mức độ bền thực tế của buffer/log và cơ chế phục hồi. Caffeine, Redis và Spring Cache giúp thực hiện chiến lược, nhưng không tự thay thế transaction, đồng bộ và đối soát. Chỉ khi kiểm thử được lỗi và đo được cả độ mới, độ bền, độ trễ và dung lượng mới có cơ sở kết luận cache đang tối ưu hệ thống theo đúng yêu cầu nghiệp vụ.
