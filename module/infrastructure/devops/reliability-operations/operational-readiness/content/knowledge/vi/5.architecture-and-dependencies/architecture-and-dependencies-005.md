# Nhận diện trạng thái lưu trong tiến trình, bộ nhớ đệm và kho dữ liệu

Khi đánh giá mức sẵn sàng vận hành của một dịch vụ, nhóm cần biết **trạng thái nào đang được lưu, nó nằm ở đâu và điều gì xảy ra khi tiến trình hoặc hạ tầng khởi động lại**. Một ứng dụng có thể chạy ổn định trong môi trường thử nghiệm nhưng gặp lỗi khi production mở rộng nhiều instance, chuyển node, triển khai phiên bản mới hoặc khôi phục sau sự cố. Nguyên nhân thường nằm ở trạng thái bị lưu sai nơi, dữ liệu chỉ tồn tại trong bộ nhớ của một tiến trình, cache bị coi nhầm là nguồn dữ liệu chính hoặc kho dữ liệu chưa có quy trình phục hồi phù hợp.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc nhận diện trạng thái là một phần của rà soát kiến trúc và phụ thuộc. Kết quả cần giúp nhóm hiểu ranh giới giữa trạng thái tạm thời và dữ liệu cần lưu bền vững, xác định nguồn dữ liệu có thẩm quyền, biết các thành phần phụ thuộc vào nhau và chuẩn bị cách giám sát, sao lưu, khôi phục và xử lý lỗi trước khi đưa dịch vụ vào production.

## 1. Trạng thái là gì và vì sao vị trí lưu trữ quan trọng?

**Trạng thái (state)** là thông tin mà hệ thống cần giữ lại để tiếp tục xử lý hoặc trả lời yêu cầu ở thời điểm sau. Trạng thái có thể là:

- Dữ liệu nghiệp vụ như đơn hàng, số dư, quyền truy cập và trạng thái thanh toán.
- Tiến độ xử lý như job đang chạy, offset đã tiêu thụ, lần retry và checkpoint.
- Phiên làm việc như thông tin đăng nhập, giỏ hàng hoặc quy trình nhiều bước.
- Dữ liệu dẫn xuất như kết quả truy vấn, cấu hình đã phân giải hoặc kết quả tính toán có thể tạo lại.
- Thông tin vận hành như trạng thái leader, lease, lock và metadata điều phối.

Vị trí lưu trạng thái quyết định phạm vi tồn tại, độ bền, cách chia sẻ giữa các instance, hành vi khi lỗi và công việc vận hành cần thiết. Một biến trong bộ nhớ chỉ tồn tại trong vòng đời tiến trình. Một mục cache có thể bị loại bỏ hoặc hết hạn. Một bản ghi trong kho dữ liệu được thiết kế để lưu bền vững có thể tồn tại qua nhiều lần khởi động, nhưng vẫn phụ thuộc vào replication, backup, cấu hình lưu trữ và quy trình phục hồi.

Không thể kết luận rằng mọi dữ liệu trong database đều an toàn hoặc mọi dữ liệu trong cache đều có thể mất. Cần hiểu cách từng hệ thống được cấu hình và vai trò của dữ liệu trong hành trình nghiệp vụ.

## 2. Phân biệt ba vị trí lưu trạng thái phổ biến

### 2.1. Trạng thái trong tiến trình (in-process state)

Trạng thái trong tiến trình được lưu trong vùng nhớ của một tiến trình ứng dụng: biến, object, map, collection, session local, bộ đếm hoặc cấu trúc dữ liệu được tạo khi ứng dụng chạy.

Đặc điểm:

- Truy cập nhanh vì thường nằm trong RAM của tiến trình.
- Chỉ instance đang chạy nhìn thấy trạng thái đó, trừ khi có cơ chế chia sẻ khác.
- Thường mất khi tiến trình restart, crash, bị thay thế hoặc chạy trên node khác.
- Có thể tạo ra sự khác biệt giữa các instance khi dịch vụ chạy nhiều replica.
- Dễ phát sinh lỗi khi scale out, load balancing, rolling deployment hoặc failover.

Ví dụ:

~~~java
// Minh họa trạng thái chỉ nằm trong bộ nhớ của một instance.
private final Map<String, Cart> cartsByUser = new ConcurrentHashMap<>();

public void saveCart(String userId, Cart cart) {
    cartsByUser.put(userId, cart);
}
~~~

Nếu người dùng lưu giỏ hàng vào instance A, yêu cầu tiếp theo được load balancer gửi đến instance B thì B không có giỏ hàng đó. Nếu A restart, dữ liệu cũng biến mất. ConcurrentHashMap giúp an toàn truy cập đồng thời trong một tiến trình, nhưng không biến dữ liệu thành trạng thái dùng chung hay lưu bền vững.

In-process state phù hợp khi dữ liệu:

- Chỉ cần tồn tại trong một lần xử lý hoặc vòng đời ngắn của tiến trình.
- Có thể tạo lại từ nguồn dữ liệu có thẩm quyền.
- Không cần được chia sẻ giữa instance.
- Mất đi không làm mất giao dịch hoặc vi phạm cam kết với người dùng.

Ví dụ phù hợp là biến cục bộ trong request, bộ đệm tính toán ngắn hạn, metadata tạm có thể tạo lại hoặc cấu trúc theo dõi nội bộ không mang ý nghĩa nghiệp vụ lâu dài.

Không nên chỉ dựa vào in-process state để giữ session quan trọng, trạng thái workflow nhiều bước, lock phân tán, bộ đếm cần chính xác hoặc tiến độ job cần tiếp tục sau khi tiến trình chết.

### 2.2. Bộ nhớ đệm (cache)

Cache lưu bản sao dữ liệu hoặc kết quả đã tính để giảm độ trễ và tải cho hệ thống nguồn. Cache có thể nằm trong bộ nhớ tiến trình, trên dịch vụ cache dùng chung như Redis hoặc Memcached, hoặc tại các lớp như CDN và browser.

Đặc điểm thường gặp:

- Dữ liệu thường được xem là có thể loại bỏ và tạo lại từ nguồn.
- Có thể hết hạn theo TTL, bị eviction khi thiếu bộ nhớ hoặc bị xóa khi triển khai.
- Có thể chứa dữ liệu cũ nếu cơ chế cập nhật hoặc vô hiệu hóa không đầy đủ.
- Nhiều instance có thể chia sẻ một cache tập trung, nhưng cache đó vẫn là một phụ thuộc cần giám sát.
- Khi cache mất hoặc bị làm rỗng, tải đột ngột có thể dồn về kho dữ liệu nguồn.

Ví dụ:

~~~text
Request
  |
  v
Cache lookup
  | hit
  +----------------------> Return cached value
  |
  | miss
  v
Read authoritative store
  |
  v
Populate cache with TTL
  |
  v
Return value
~~~

Cache phù hợp với dữ liệu có thể đọc lại hoặc tính lại, chẳng hạn thông tin danh mục, cấu hình công khai, kết quả truy vấn lặp lại hoặc dữ liệu tham chiếu. Tuy nhiên, nhóm phải xác định mức độ cũ tối đa có thể chấp nhận và cách xử lý khi cache không sẵn sàng.

Không nên mặc định cache luôn là dữ liệu phụ. Một số hệ thống dùng Redis hoặc một dịch vụ tương tự để giữ session, rate limit, distributed lock, queue hoặc trạng thái workflow. Khi đó dữ liệu có thể mang ý nghĩa vận hành hoặc nghiệp vụ quan trọng. Cần xem xét persistence, replication, backup, eviction, failover và khả năng phục hồi theo đúng vai trò thực tế của nó.

### 2.3. Kho dữ liệu (data store)

Kho dữ liệu là hệ thống lưu trữ được dùng để giữ dữ liệu qua nhiều request và vòng đời tiến trình. Ví dụ gồm cơ sở dữ liệu quan hệ, NoSQL, object storage, hệ thống tìm kiếm, kho sự kiện hoặc nền tảng lưu trữ bền vững khác.

Đặc điểm:

- Có thể được chia sẻ giữa nhiều instance và dịch vụ theo cơ chế truy cập đã thiết kế.
- Có các cơ chế lưu bền vững, giao dịch, replication hoặc kiểm soát nhất quán tùy loại hệ thống.
- Có thể giữ dữ liệu có thẩm quyền cho nghiệp vụ, nhưng cũng có thể chỉ là bản sao hoặc chỉ mục dẫn xuất.
- Cần quản lý schema, dung lượng, quyền truy cập, backup, restore, nâng cấp và hiệu năng.
- Có thể gặp lỗi độc lập với ứng dụng: hết dung lượng, cạn connection, replication lag, corruption, mất vùng hoặc lỗi thao tác quản trị.

Ví dụ, database quan hệ có thể là nguồn có thẩm quyền cho đơn hàng và trạng thái thanh toán. Object storage có thể giữ tệp hóa đơn hoặc bản xuất. Search index có thể hỗ trợ tìm kiếm nhưng được tạo lại từ database hoặc event log. Vì vậy, “kho dữ liệu” không tự động đồng nghĩa với “nguồn dữ liệu chính”.

## 3. Phân loại trạng thái theo vai trò và yêu cầu vòng đời

Trước khi chọn nơi lưu, hãy phân loại dữ liệu theo mục đích sử dụng, mức độ quan trọng và khả năng tái tạo.

| Loại trạng thái | Ví dụ | Yêu cầu thường gặp | Vị trí phù hợp có thể xem xét |
|---|---|---|---|
| Tạm thời trong một request | Biến tính toán, dữ liệu parse | Chỉ tồn tại trong lúc xử lý | Bộ nhớ tiến trình |
| Cache có thể tái tạo | Danh mục, kết quả truy vấn, metadata dẫn xuất | Chấp nhận TTL và cache miss; có nguồn để nạp lại | Local cache hoặc shared cache |
| Session dùng chung | Phiên đăng nhập, giỏ hàng cần tồn tại qua nhiều request | Chia sẻ giữa instance, TTL, thu hồi và bảo vệ dữ liệu | Session store hoặc kho dữ liệu phù hợp |
| Trạng thái nghiệp vụ | Đơn hàng, thanh toán, hồ sơ khách hàng | Lưu bền vững, kiểm soát giao dịch, audit và backup | Kho dữ liệu có thẩm quyền |
| Tiến độ xử lý | Job state, workflow, consumer offset | Tiếp tục sau restart, xử lý lặp an toàn, quan sát backlog | Workflow store, database hoặc broker phù hợp |
| Lock và lease | Khóa điều phối, leader lease | Hạn dùng, fencing/ownership và hành vi khi mất kết nối | Cơ chế đồng bộ phân tán chuyên dụng |
| Dữ liệu phân tích hoặc chỉ mục | Search index, materialized view, báo cáo | Có thể tái tạo hoặc đồng bộ từ nguồn; chấp nhận độ trễ xác định | Data store dẫn xuất |
| Dữ liệu lưu trữ dài hạn | Hóa đơn, chứng từ, bản sao lưu | Độ bền, quyền truy cập, retention và khả năng kiểm tra | Object/archive storage hoặc hệ thống lưu trữ chuyên dụng |

Đây là định hướng, không phải quy tắc ánh xạ cứng. Chọn công nghệ sau khi hiểu yêu cầu. Một cache có persistence không tự động thay thế được database giao dịch; một database có thể lưu session nhưng chưa chắc đáp ứng chi phí, độ trễ và vòng đời của session.

### Các thuộc tính cần ghi cho mỗi loại trạng thái

- **Tính quan trọng:** mất dữ liệu có ảnh hưởng đến nghiệp vụ, khách hàng, tài chính hoặc tuân thủ không?
- **Độ bền:** dữ liệu phải tồn tại qua restart, deploy, lỗi node, lỗi vùng hay thảm họa?
- **Phạm vi chia sẻ:** một request, một tiến trình, nhiều instance, nhiều dịch vụ hay nhiều vùng?
- **Thời gian sống:** vài mili giây, một phiên, vài ngày hay nhiều năm?
- **Khả năng tái tạo:** có thể lấy lại từ nguồn nào, mất bao lâu và có mất thông tin không?
- **Tính nhất quán:** đọc cũ trong bao lâu là chấp nhận được? Có cần cập nhật đồng bộ không?
- **Tính toàn vẹn:** có cần giao dịch nguyên tử, ràng buộc duy nhất, thứ tự hoặc chống ghi trùng không?
- **Bảo mật:** dữ liệu có chứa thông tin cá nhân, token, bí mật hoặc dữ liệu nhạy cảm không?
- **Khả năng phục hồi:** ai khôi phục, từ bản nào, trong bao lâu và kiểm chứng bằng cách nào?

## 4. Xác định nguồn dữ liệu có thẩm quyền

Một hệ thống có thể có nhiều bản sao của cùng một dữ liệu: database chính, read replica, cache, search index, local cache và bản sao trong tiến trình. Cần xác định rõ **nguồn nào có quyền quyết định giá trị đúng** cho từng loại dữ liệu. Nguồn đó thường được gọi là source of truth hoặc authoritative store.

Ví dụ với đơn hàng:

- Database giao dịch lưu trạng thái chính thức của đơn.
- Cache giữ bản sao để tra cứu nhanh.
- Search index phục vụ truy vấn và lọc.
- In-process object giữ dữ liệu trong lúc xử lý một request.
- Event log ghi nhận các sự kiện đã xảy ra để phục vụ tích hợp hoặc dựng lại trạng thái.

Nếu cache báo đơn đã thanh toán nhưng database có trạng thái đang chờ, hệ thống phải có quy tắc rõ về nguồn nào được tin cậy và cách sửa bản sao sai. Không nên để mỗi thành phần tự quyết định theo dữ liệu nó đang có.

### Bản đồ nguồn dữ liệu

Với từng entity hoặc nhóm dữ liệu quan trọng, ghi:

| Trường | Nội dung cần xác định |
|---|---|
| Data domain/entity | Đơn hàng, thanh toán, session, cấu hình hoặc job state |
| Authoritative store | Hệ thống có thẩm quyền quyết định trạng thái |
| Read copies | Cache, replica, search index hoặc local copy |
| Writers | Dịch vụ hoặc tiến trình được phép thay đổi dữ liệu |
| Consumers | Các dịch vụ đọc hoặc xử lý dữ liệu |
| Update mechanism | Transaction, event, CDC, refresh hoặc invalidation |
| Consistency expectation | Strong consistency, eventual consistency hoặc giới hạn độ trễ |
| Recovery source | Backup, log, event stream hoặc nguồn có thể tái tạo |
| Owner | Nhóm chịu trách nhiệm về dữ liệu và vận hành |

Quy tắc ghi dữ liệu cần được mô tả rõ. Nếu nhiều dịch vụ có thể cùng ghi một entity, cần xác định quyền sở hữu dữ liệu, cơ chế đồng bộ, xung đột và trách nhiệm khi có ghi sai.

## 5. Những rủi ro khi đặt trạng thái sai nơi

### Trạng thái session chỉ nằm trong một instance

Người dùng đăng nhập vào instance A, nhưng request tiếp theo được gửi đến B. B không có session nên người dùng bị đăng xuất hoặc gặp lỗi. Sticky session có thể giảm khả năng xảy ra nhưng không xử lý được instance chết, scale down hoặc chuyển vùng. Nếu session phải tồn tại xuyên instance, hãy dùng kho session dùng chung hoặc cơ chế token phù hợp, đồng thời xác định TTL, thu hồi và bảo mật.

### Dữ liệu nghiệp vụ chỉ nằm trong RAM

Một worker giữ các giao dịch đang xử lý trong collection. Khi tiến trình bị kill, các giao dịch chưa ghi bền vững biến mất. Nếu dữ liệu có ý nghĩa nghiệp vụ, cần ghi trạng thái đủ sớm vào kho bền vững hoặc broker có cơ chế lưu trữ phù hợp, rồi thiết kế phục hồi và xử lý lặp an toàn.

### Cache trở thành nguồn dữ liệu không được quản lý

Nếu ứng dụng ghi dữ liệu mới chỉ vào cache rồi trả thành công, việc cache bị eviction hoặc restart có thể làm mất dữ liệu đã xác nhận. Nếu đây là hành vi có chủ đích, cache phải được vận hành như một kho dữ liệu quan trọng với chính sách persistence, replication, backup, durability và recovery tương ứng. Nếu không, hãy ghi dữ liệu vào nguồn có thẩm quyền trước khi xác nhận kết quả.

### Cache stampede khi cache mất

Khi một key phổ biến hết hạn hoặc cache restart, nhiều request cùng cache miss và truy vấn database. Database có thể bị quá tải, dẫn đến lỗi lan truyền. Có thể giảm rủi ro bằng request coalescing, jitter TTL, stale-while-revalidate, giới hạn concurrency, circuit breaker và capacity headroom. Cần kiểm chứng các biện pháp này dưới tải.

### Dữ liệu cũ hoặc không nhất quán

Cache invalidation chậm, replica lag hoặc event bị trễ có thể làm người dùng thấy trạng thái cũ. Với dữ liệu như tồn kho, quyền truy cập hoặc trạng thái thanh toán, cần xác định rõ mức stale tối đa và những thao tác bắt buộc đọc nguồn có thẩm quyền.

### Lock trong bộ nhớ không điều phối được nhiều instance

Một biến boolean hoặc mutex trong tiến trình chỉ điều phối thread của tiến trình đó. Khi chạy nhiều replica, mỗi instance có thể nghĩ mình là chủ sở hữu và cùng chạy một tác vụ. Cần dùng cơ chế điều phối phân tán có lease, fencing token hoặc cơ chế idempotency tùy bài toán. Không nên dùng một distributed lock như bảo đảm duy nhất nếu hệ thống không xử lý được lease hết hạn và client cũ tiếp tục ghi.

## 6. Đánh giá hành vi khi restart, scale và failover

Với mỗi loại trạng thái, hãy mô tả điều gì xảy ra trong các tình huống vận hành:

| Sự kiện | In-process state | Cache | Kho dữ liệu bền vững |
|---|---|---|---|
| Restart một instance | Thường mất trạng thái của instance đó | Local cache có thể mất; shared cache có thể còn | Thường còn nếu storage và cấu hình hoạt động bình thường |
| Scale out | Instance mới không tự có trạng thái cũ | Shared cache có thể được dùng chung; local cache cần warm-up | Các instance truy cập cùng nguồn theo thiết kế |
| Scale in | Trạng thái instance bị loại bỏ | Local cache mất; shared cache thường tiếp tục tồn tại | Dữ liệu vẫn ở kho lưu trữ |
| Rolling deployment | Instance mới có bộ nhớ riêng; request chuyển instance có thể gặp thiếu state | Cache có thể dùng chung nhưng cần tương thích key/schema | Cần tương thích schema và thứ tự migration |
| Node hoặc vùng lỗi | Trạng thái trong RAM có thể mất | Cache phụ thuộc replication và failover | Phụ thuộc replication, topology, backup và quy trình DR |
| Cache flush/eviction | Không áp dụng trực tiếp | Miss tăng, tải chuyển về nguồn; có thể mất dữ liệu nếu cache bị dùng sai vai trò | Nguồn có thẩm quyền còn nếu độc lập và khỏe |
| Mất kết nối đến store | Ứng dụng có thể tạm giữ dữ liệu trong RAM nhưng rủi ro mất khi chết | Có thể phục vụ dữ liệu cũ nếu chính sách cho phép | Ghi/đọc có thể lỗi; cần xử lý backpressure và phục hồi |

Các mô tả trên là hành vi phổ biến, không thay thế kiểm tra cấu hình cụ thể. Ví dụ, một database được cấu hình không bền vững hoặc một cache giữ dữ liệu duy nhất vẫn có thể mất trạng thái quan trọng. Nhóm phải kiểm chứng bằng kiến trúc, cấu hình và thử nghiệm của hệ thống thực tế.

### Câu hỏi kiểm tra trước production

- Nếu pod hoặc process bị kill ngay sau khi nhận yêu cầu, dữ liệu nào còn lại?
- Nếu load balancer gửi request tiếp theo đến instance khác, hành trình có tiếp tục đúng không?
- Nếu triển khai rolling update, hai phiên bản có đọc/ghi được cùng cấu trúc state không?
- Nếu cache mất toàn bộ dữ liệu, database có chịu được lượng cache miss không?
- Nếu replica bị trễ, thao tác nào có thể đọc từ replica và thao tác nào phải đọc primary?
- Nếu kho dữ liệu không truy cập được, hệ thống từ chối, xếp hàng hay trả dữ liệu cũ? Hành vi nào an toàn?
- Nếu vùng chính mất, trạng thái nào được khôi phục từ replica hoặc backup và có thể mất bao nhiêu dữ liệu?
- Nếu worker khởi động lại, làm sao biết job nào đã hoàn tất, đang chạy hoặc cần chạy lại?

## 7. Nhất quán, cập nhật cache và xử lý đồng thời

Trạng thái được sao chép giữa nhiều nơi sẽ tạo ra bài toán nhất quán. Cần chọn cách cập nhật dựa trên yêu cầu nghiệp vụ, không chỉ dựa trên hiệu năng.

### Cache-aside

Ứng dụng đọc cache trước. Khi miss, đọc từ nguồn có thẩm quyền, sau đó ghi kết quả vào cache với TTL. Khi dữ liệu nguồn thay đổi, ứng dụng thường xóa hoặc làm mới cache.

Ưu điểm là đơn giản và cache có thể được tái tạo. Rủi ro gồm stale data, race giữa đọc và invalidation, nhiều request cùng nạp một key và dữ liệu cũ được ghi lại sau khi invalidation.

### Write-through

Ứng dụng ghi qua cache layer, và cache layer cập nhật nguồn lưu trữ theo cơ chế được hỗ trợ. Cách này có thể giúp dữ liệu cache mới hơn sau khi ghi, nhưng phụ thuộc vào ngữ nghĩa ghi và bảo đảm giao dịch của sản phẩm cụ thể.

### Write-behind/write-back

Ứng dụng ghi vào cache trước, sau đó dữ liệu được ghi xuống kho bền vững bất đồng bộ. Cách này có thể giảm độ trễ nhưng tạo khoảng thời gian dữ liệu chưa bền vững. Cần biết queue ghi tồn đọng được lưu ở đâu, xử lý khi cache chết, retry thế nào và người dùng có được phép coi thao tác là hoàn tất trước khi flush hay không.

### Event-driven update

Nguồn có thẩm quyền phát sự kiện sau khi thay đổi dữ liệu; consumer cập nhật cache hoặc read model. Cách này tách các dịch vụ nhưng thường có eventual consistency. Cần có cơ chế xử lý sự kiện trùng, sai thứ tự, mất sự kiện, retry và dead-letter.

### Những câu hỏi về nhất quán

- Có thao tác nào cần đọc ngay dữ liệu vừa ghi không?
- Người dùng có chấp nhận nhìn thấy trạng thái cũ trong một khoảng thời gian không?
- Thời gian stale tối đa là bao nhiêu và đo bằng cách nào?
- Cache invalidation có được thực hiện sau commit hay trước commit?
- Điều gì xảy ra nếu cập nhật nguồn thành công nhưng cập nhật cache thất bại?
- Consumer có idempotent không? Làm sao phát hiện event bị bỏ sót?
- Có cách rebuild cache hoặc read model từ nguồn không?

Với trạng thái nhạy cảm như số dư, quyền truy cập hoặc trạng thái thanh toán, phải xác định thao tác nào yêu cầu đọc dữ liệu có thẩm quyền. Không nên dùng eventual consistency mà không có quy tắc xử lý khi người dùng thực hiện hành động dựa trên dữ liệu cũ.

## 8. Vòng đời dữ liệu: hết hạn, xóa và lưu giữ

Mỗi loại trạng thái cần chính sách vòng đời:

- **TTL/expiration:** dữ liệu tồn tại bao lâu, điều gì làm mới TTL và ai xác nhận thời hạn.
- **Eviction:** cache loại bỏ mục nào khi thiếu bộ nhớ; ứng dụng phản ứng ra sao khi key bị mất.
- **Deletion:** xóa do người dùng yêu cầu, hết hạn, nghiệp vụ hoặc chính sách; các bản sao và index được xóa khi nào.
- **Retention:** dữ liệu phải lưu bao lâu để phục vụ nghiệp vụ, audit, pháp lý hoặc điều tra.
- **Archival:** khi nào chuyển sang lưu trữ chi phí thấp và cách truy xuất lại.
- **Rebuild:** dữ liệu dẫn xuất được tái tạo từ nguồn nào, cần bao lâu và có ảnh hưởng production không.

TTL của cache không thay thế retention của dữ liệu nghiệp vụ. Xóa một key cache không có nghĩa đã xóa bản ghi nguồn. Ngược lại, xóa nguồn nhưng quên cache hoặc search index có thể tiếp tục hiển thị dữ liệu đã bị thu hồi.

Với dữ liệu nhạy cảm, cần xét mã hóa, phân quyền, audit, masking trong log, chính sách xóa và cách xử lý bản sao backup. Không ghi token, secret hoặc dữ liệu cá nhân vào cache hay log chỉ vì chúng thuận tiện.

## 9. Bảo vệ dữ liệu và khả năng phục hồi

Một kho dữ liệu chỉ đáp ứng readiness khi nhóm biết cách bảo vệ và khôi phục dữ liệu. Các khái niệm cần phân biệt:

- **Replication:** duy trì bản sao để tăng khả năng sẵn sàng hoặc giảm độ trễ đọc. Replication không thay thế backup vì thao tác xóa hoặc ghi sai có thể được sao chép sang bản sao.
- **Backup:** tạo bản sao phục vụ khôi phục sau mất dữ liệu, lỗi logic hoặc thảm họa. Cần kiểm tra phạm vi, lịch, retention, tính toàn vẹn và khả năng truy cập.
- **Restore:** quy trình thực sự khôi phục dữ liệu từ backup hoặc nguồn dự phòng. Một bản backup thành công chưa chứng minh restore thành công.
- **Point-in-time recovery:** khôi phục về một thời điểm trong phạm vi log và cấu hình lưu trữ hỗ trợ.
- **Disaster recovery:** khôi phục dịch vụ và dữ liệu sau sự cố lớn, có thể liên quan đến vùng hoặc tài khoản hạ tầng khác.

Đánh giá theo RPO và RTO:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường diễn đạt thành khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ hoặc chức năng về mức hoạt động chấp nhận được.

RPO/RTO phải gắn với hành trình và dữ liệu cụ thể. Dịch vụ có thể phục hồi API nhanh nhưng vẫn chưa phục hồi được trạng thái thanh toán hoặc dữ liệu đối soát. Vì vậy cần phân biệt thời điểm hạ tầng hoạt động lại với thời điểm dữ liệu được xác minh và nghiệp vụ được phép tiếp tục.

Các bằng chứng nên có:

- Chính sách backup và phạm vi dữ liệu được bảo vệ.
- Lịch chạy, kết quả backup và cảnh báo khi job thất bại.
- Bằng chứng restore gần nhất, thời gian thực tế và kết quả kiểm tra dữ liệu.
- Hướng dẫn phục hồi, quyền truy cập và người chịu trách nhiệm.
- RPO/RTO được owner nghiệp vụ và kỹ thuật thống nhất.
- Kế hoạch xử lý dữ liệu phát sinh trong thời gian gián đoạn và đối soát sau phục hồi.

## 10. Quan sát trạng thái và các phụ thuộc lưu trữ

Trong production, nhóm cần quan sát cả tình trạng của nơi lưu và chất lượng của dữ liệu được lưu.

| Lớp | Tín hiệu có thể theo dõi | Ý nghĩa vận hành |
|---|---|---|
| In-process | Heap usage, GC pause, số session local, số job đang chạy, restart count | Phát hiện áp lực bộ nhớ, state tăng không giới hạn hoặc trạng thái bị mất khi restart |
| Cache | Hit/miss ratio, eviction, memory usage, latency, connection errors, replication lag | Phát hiện cache không hiệu quả, sắp hết bộ nhớ, lỗi truy cập hoặc dữ liệu bản sao trễ |
| Database/store | Connection pool, query latency, lock wait, storage growth, replication lag, backup status | Phát hiện nghẽn, giới hạn dung lượng, vấn đề đồng bộ và rủi ro phục hồi |
| Workflow/queue | Queue depth, consumer lag, oldest message age, retry và dead-letter count | Phát hiện tiến độ xử lý bị đình trệ hoặc công việc lỗi lặp lại |
| Chất lượng nghiệp vụ | Tỷ lệ đơn trùng, trạng thái không khớp, giao dịch cần đối soát, dữ liệu không truy xuất được | Phát hiện dữ liệu sai dù hạ tầng vẫn báo khỏe |

Không đặt cảnh báo chỉ dựa trên một ngưỡng kỹ thuật nếu không biết tác động. Ví dụ, cache hit ratio giảm có thể chấp nhận trong một đợt deploy; nhưng nếu database latency tăng, connection pool cạn và hành trình đặt hàng vượt SLO thì cần cảnh báo theo tác động.

Mỗi tín hiệu quan trọng phải có owner, ngưỡng hoặc điều kiện cảnh báo, mức độ nghiêm trọng, cách xác nhận và liên kết runbook. Cần theo dõi cả xu hướng tăng trưởng để tránh đầy bộ nhớ, hết dung lượng hoặc vượt giới hạn connection một cách bất ngờ.

## 11. Ví dụ: phân loại trạng thái trong dịch vụ đặt hàng

Giả sử một dịch vụ đặt hàng gồm Order API, worker thanh toán, Redis cache, PostgreSQL và message broker.

| Dữ liệu/trạng thái | Vị trí | Vai trò | Nguồn có thẩm quyền | Hành vi khi mất |
|---|---|---|---|---|
| Biến tính toán của một request | In-process | Tạm thời | Không cần lưu ngoài request | Request được xử lý lại nếu an toàn |
| Giỏ hàng tạm | Redis hoặc store session | Giữ trạng thái giữa các request | Session/cart store theo thiết kế | Có thể khôi phục hoặc yêu cầu người dùng tạo lại theo chính sách |
| Thông tin sản phẩm được cache | Redis/local cache | Giảm tải đọc | Catalog database/service | Cache miss và nạp lại; giới hạn tải nguồn |
| Đơn hàng | PostgreSQL | Trạng thái nghiệp vụ chính | Order database | Phải phục hồi từ backup/replica; không được coi mất là chấp nhận được |
| Kết quả thanh toán | PostgreSQL và/hoặc ledger có thẩm quyền | Trạng thái tài chính | Payment ledger/provider reconciliation theo hợp đồng | Đối soát trước khi cho phép retry hoặc xác nhận đơn |
| Sự kiện cần xử lý | Broker | Chuyển giao công việc bất đồng bộ | Broker log và trạng thái consumer theo thiết kế | Replay từ offset/retention hoặc khôi phục theo quy trình |
| Bộ đếm hiển thị tạm | Cache | Dữ liệu dẫn xuất | Có thể tính lại từ dữ liệu nguồn | Xây dựng lại; xác định sai lệch tạm chấp nhận |
| Trạng thái job đối soát | Workflow store/database | Theo dõi tiến độ và checkpoint | Workflow store | Tiếp tục từ checkpoint; xử lý lại idempotent |

Khi Redis restart, cache sản phẩm có thể được làm nóng lại từ Catalog service, nhưng cần giới hạn tốc độ nạp để tránh làm database quá tải. Nếu Redis đồng thời lưu session giỏ hàng, nhóm phải đánh giá persistence, replication và ảnh hưởng đến trải nghiệm. Nếu worker giữ trạng thái thanh toán chưa ghi vào database mà chỉ nằm trong RAM, tiến trình chết có thể làm mất khả năng xác định giao dịch. Trạng thái đó phải được ghi bền vững hoặc có cơ chế đối soát từ nhà cung cấp.

Ví dụ cho thấy một công nghệ có thể được dùng cho nhiều vai trò. Không thể gán nhãn toàn bộ Redis là “cache có thể mất” nếu nó còn lưu session hoặc trạng thái quan trọng. Phải phân loại theo từng keyspace, loại dữ liệu, chính sách TTL và cơ chế phục hồi.

## 12. Checklist rà soát trạng thái cho ORR

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Các loại trạng thái quan trọng đã được kiểm kê chưa? | State inventory gắn với journey và component |
| Đã phân biệt in-process, cache và kho dữ liệu chưa? | Sơ đồ luồng dữ liệu và mô tả nơi lưu |
| Nguồn dữ liệu có thẩm quyền đã rõ chưa? | Data ownership map và quy tắc đọc/ghi |
| Dữ liệu nào có thể mất hoặc tái tạo đã được xác định chưa? | Phân loại criticality, durability và rebuild source |
| Scale out, restart và rolling deploy có làm mất state không? | Thiết kế session/state và kết quả kiểm thử |
| Cache miss hoặc cache outage có gây quá tải nguồn không? | Capacity test, rate limit, fallback và dashboard |
| Nhất quán và cập nhật bản sao có được xác định không? | TTL, invalidation, event handling, lag threshold |
| Dữ liệu nhạy cảm có được bảo vệ không? | Quyền truy cập, encryption, audit và retention |
| Backup và restore có thể thực hiện được không? | Backup policy, restore evidence, RPO/RTO |
| Có người nhận cảnh báo và runbook không? | Alert routing, on-call owner và hướng dẫn xử lý |

Các câu trả lời phải dẫn đến bằng chứng cụ thể. Nếu chưa biết một trạng thái quan trọng nằm ở đâu hoặc ai sở hữu nó, đó là khoảng trống kiến trúc và vận hành cần được xử lý trước khi kết luận readiness.

## 13. Những sai lầm thường gặp

**Cho rằng mọi biến trong ứng dụng đều vô hại.** Một biến có thể giữ tiến độ job hoặc kết quả nghiệp vụ chưa ghi. Hãy xác định dữ liệu nào chỉ là tạm thời và dữ liệu nào phải sống qua restart.

**Dùng sticky session như giải pháp lưu trạng thái.** Cách định tuyến này không bảo vệ session khi instance chết, deploy hoặc chuyển vùng. Nếu session cần dùng chung, hãy chọn cơ chế lưu trữ phù hợp và kiểm tra vòng đời.

**Coi cache là nguồn dữ liệu chính mà không vận hành như kho dữ liệu.** Nếu mất cache làm mất giao dịch đã xác nhận, cần xem lại thiết kế hoặc vận hành cache với yêu cầu durability và recovery tương ứng.

**Nghĩ replication thay thế backup.** Replication có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu hỏng. Cần backup độc lập và thử restore.

**Không tính tải khi cache mất.** Cache outage có thể làm nguồn dữ liệu quá tải do cache stampede. Cần kiểm thử fallback và giới hạn tải.

**Bỏ qua nhất quán cuối cùng.** Sự kiện hoặc replica trễ có thể khiến trạng thái hiển thị khác nguồn chính. Phải định nghĩa giới hạn stale và hành động khi vượt ngưỡng.

**Dùng lock cục bộ trong môi trường nhiều replica.** Mutex trong một tiến trình không ngăn instance khác chạy cùng tác vụ. Cần cơ chế phân tán hoặc thiết kế xử lý lặp an toàn.

**Có backup nhưng chưa thử khôi phục.** Chỉ có trạng thái backup job thành công chưa đủ. Cần restore test, xác minh dữ liệu và đo thời gian thực tế.

## 14. Tiêu chí hoàn tất bước nhận diện trạng thái

Bước rà soát có thể được xem là hoàn tất khi:

- Trạng thái quan trọng gắn với các hành trình và chức năng cần bảo vệ đã được kiểm kê.
- Mỗi loại dữ liệu được phân loại theo in-process, cache, kho dữ liệu hoặc cơ chế lưu trữ khác.
- Nguồn có thẩm quyền, bản sao đọc, writer, consumer và owner được xác định.
- Yêu cầu về chia sẻ, vòng đời, độ bền, nhất quán, toàn vẹn và bảo mật đã được ghi rõ.
- Hành vi khi restart, scale, rolling deploy, cache outage và failover đã được phân tích hoặc kiểm chứng.
- Có cơ chế xử lý cache miss, dữ liệu cũ, retry, event trùng, lock và trạng thái chưa xác định phù hợp với nghiệp vụ.
- Backup, restore, replication, RPO/RTO và quy trình đối soát có bằng chứng phù hợp với dữ liệu quan trọng.
- Dashboard, cảnh báo, runbook và người chịu trách nhiệm đã được xác định.
- Các rủi ro hoặc giả định chưa được giải quyết có owner, biện pháp giảm thiểu và điều kiện quyết định rõ ràng.

Khi nhóm có thể chỉ ra trạng thái nào đang tồn tại, nó nằm ở đâu, ai có thẩm quyền thay đổi, điều gì xảy ra khi mất nó và cách phục hồi đã được kiểm chứng ra sao, kiến trúc mới có đủ thông tin để được đánh giá trong ORR.
