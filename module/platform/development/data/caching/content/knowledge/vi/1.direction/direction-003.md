# Phân biệt cache với kho lưu trữ chính, bộ đệm và bản sao dữ liệu

Trong hệ thống dữ liệu, cùng một công nghệ như Redis có thể được dùng làm **cache**, **bộ đệm**, thậm chí **kho lưu trữ chính**. Vì vậy, không nên phân loại chỉ dựa vào tên sản phẩm hay dữ liệu nằm trên RAM/đĩa. Điều cần xác định là **vai trò của bản dữ liệu, ai chịu trách nhiệm về tính đúng đắn, dữ liệu được sử dụng theo cách nào và điều gì xảy ra khi thành phần đó mất dữ liệu**.

Bài học thuộc phần **Định hướng** của module **DATA_CACHING**. Phân biệt bốn vai trò này là nền tảng trước khi thiết kế cache key, TTL, eviction, invalidation, xử lý cache stampede, cache phân tán hoặc triển khai Caffeine, Redis và Spring Cache. Mục tiêu cuối cùng là giảm độ trễ và tải lên nguồn dữ liệu **mà vẫn kiểm soát được tính đúng đắn, độ mới và dung lượng**.

## 1. Bốn vai trò giải quyết bốn vấn đề khác nhau

| Thành phần | Câu hỏi nó giải quyết | Cách sử dụng điển hình | Cam kết quan trọng |
| --- | --- | --- | --- |
| **Kho lưu trữ chính (primary store, source of truth)** | *Dữ liệu chính thức hiện là gì?* | Lưu bản ghi nghiệp vụ, nhận các thay đổi có thẩm quyền | Phải bảo vệ tính toàn vẹn và khả năng khôi phục theo yêu cầu nghiệp vụ |
| **Cache** | *Có thể phục vụ lại kết quả đã biết nhanh hơn không?* | Giữ bản sao hoặc kết quả tính toán để tái sử dụng khi đọc | Có thể hết hạn hoặc bị loại bỏ; phải xác định độ cũ chấp nhận được và cách lấy lại dữ liệu |
| **Bộ đệm (buffer)** | *Làm sao tạm giữ dữ liệu khi hai giai đoạn xử lý có tốc độ khác nhau?* | Giữ các byte, yêu cầu, sự kiện hoặc lô dữ liệu đang chờ xử lý | Phải xác định giới hạn dung lượng, thứ tự, mất mát, retry và backpressure |
| **Bản sao dữ liệu (replica)** | *Làm sao duy trì thêm bản dữ liệu để tăng khả năng đọc hoặc sẵn sàng?* | Sao chép dữ liệu từ một nguồn sang nút khác để đọc, dự phòng hoặc chuyển vai trò | Phải xác định độ trễ sao chép, tính nhất quán và quy trình failover |

**Điểm nhận diện nhanh:** cache tối ưu **đọc lại**, buffer hỗ trợ **chuyển tiếp**, replica hỗ trợ **nhân bản và tính sẵn sàng**, còn kho chính giữ **sự thật có thẩm quyền**. Đây là các **vai trò logic**, không phải bốn loại thiết bị vật lý loại trừ nhau.

### Một phép thử quan trọng: nếu thành phần biến mất thì sao?

- Mất **cache**: có thể nạp lại từ nguồn gốc hoặc tính toán lại; hệ thống thường chậm hơn và có nguy cơ quá tải nguồn trong lúc cache lạnh.
- Mất **buffer**: dữ liệu đang chờ xử lý có thể biến mất nếu bộ đệm không bền vững; có thể cần phát lại sự kiện hoặc xử lý lại công việc.
- Mất **replica**: thường có thể xây dựng lại từ bản còn tồn tại; trong thời gian đó giảm khả năng đọc hoặc dự phòng. Nếu bản chính cũng mất, mức độ khôi phục phụ thuộc chế độ replication, backup và điểm đã đồng bộ.
- Mất **kho chính**: có nguy cơ mất dữ liệu nghiệp vụ có thẩm quyền; phải dựa vào cơ chế độ bền, bản sao phù hợp, nhật ký và backup để khôi phục.

Lưu ý: “cache có thể mất” là một **yêu cầu thiết kế** đối với một cache đúng nghĩa, không phải bảo đảm rằng mọi hệ thống mang nhãn cache đều có thể mất dữ liệu an toàn.

## 2. Cache khác kho lưu trữ chính ở quyền quyết định dữ liệu đúng

Giả sử hệ thống bán hàng lưu sản phẩm trong PostgreSQL và giữ chi tiết sản phẩm phổ biến trong Redis:

```text
PostgreSQL (kho chính): product:42 = {name: "Balo", price: 500000}
Redis (cache):         product:42 = {name: "Balo", price: 500000}, TTL 60 giây
```

Khi người dùng xem sản phẩm, ứng dụng có thể lấy từ Redis để tránh truy vấn PostgreSQL. Nếu khóa không có trong Redis, ứng dụng truy vấn PostgreSQL rồi nạp lại cache. Đây là mẫu **cache-aside** (lazy loading):

```mermaid
flowchart TD
    A[Ứng dụng cần đọc sản phẩm] --> B{Cache có dữ liệu hợp lệ?}
    B -->|Có: cache hit| C[Trả kết quả từ cache]
    B -->|Không: cache miss| D[Đọc kho chính]
    D --> E[Đưa kết quả vào cache với TTL]
    E --> F[Trả kết quả]
```

Trong cách thiết kế này:

1. **PostgreSQL quyết định giá chính thức.** Redis chỉ giữ một phiên bản giúp đọc nhanh hơn.
2. **TTL** đặt giới hạn lưu trữ theo thời gian cho một mục cache, nhưng không làm dữ liệu đang nằm trong cache luôn chính xác. Nếu giá đổi ở giây thứ 5, mục cache TTL 60 giây vẫn có thể chứa giá cũ.
3. **Invalidation** xóa hoặc làm mất hiệu lực bản cache khi nguồn đổi; một số hệ thống cập nhật cache chủ động thay vì xóa. Cần tính tới thứ tự commit, các yêu cầu đồng thời và sự cố khi phát thông báo invalidation.
4. **Eviction** loại mục cache vì giới hạn dung lượng hoặc chính sách thay thế, kể cả khi mục đó chưa hết TTL. Ứng dụng phải xử lý cache miss bình thường.

Ví dụ minh họa luồng sửa giá:

```text
T0  PostgreSQL = 500.000đ; Redis = 500.000đ
T1  Giao dịch cập nhật PostgreSQL thành 450.000đ và commit
T2  Nếu chưa xóa/cập nhật Redis, một số lượt đọc vẫn thấy 500.000đ
T3  Khi cache được làm mất hiệu lực, lượt đọc kế tiếp lấy 450.000đ từ nguồn
```

Đó là vấn đề **độ mới dữ liệu (freshness)**. Cache có thể giúp giảm latency và số truy vấn, nhưng muốn bảo đảm tính đúng đắn phải có chiến lược nhất quán phù hợp với từng loại dữ liệu.

> Với thông tin nhạy cảm về tính đúng đắn như số dư có thể chi tiêu, tồn kho được dùng để xác nhận đơn hoặc hạn mức giao dịch, không nên xem một giá trị cache có thể cũ là bằng chứng cuối cùng để chấp nhận nghiệp vụ. Quyết định có tính ràng buộc nên được kiểm tra bằng cơ chế giao dịch/đồng bộ tại nơi có thẩm quyền.

### Khi dữ liệu chỉ có trong Redis, nó còn là cache không?

Nếu một phiên đăng nhập hoặc giỏ hàng **chỉ** được lưu trong Redis, không thể tái tạo sau khi Redis mất dữ liệu, Redis đang là **kho lưu trữ có thẩm quyền cho trạng thái đó**, dù có TTL và dù nhóm phát triển gọi là “session cache”. Khi ấy cần thiết kế độ bền, sao lưu, phục hồi và mức mất dữ liệu chấp nhận được tương ứng. Tên lớp `CacheService` hoặc cấu hình Redis không quyết định trách nhiệm dữ liệu.

Một biến thể đáng chú ý là **write-behind/write-back cache**: ứng dụng ghi vào cache trước và trì hoãn ghi xuống kho chính. Trong khoảng chờ, bản cache có thể đang giữ **bản ghi mới nhất duy nhất**. Mất cache có thể làm mất giao dịch chưa được đẩy xuống. Không thể áp dụng giả định “cache mất cũng không sao” cho khoảng dữ liệu này nếu chưa có nhật ký bền vững hoặc cơ chế khôi phục tương đương.

## 3. Cache khác bộ đệm ở mục tiêu giữ và dùng lại dữ liệu

Một **buffer** giữ dữ liệu để điều hòa nhịp độ giữa bên tạo (producer) và bên xử lý (consumer). Ví dụ: API nhận hàng nghìn sự kiện click mỗi giây, trong khi worker chỉ ghi được một phần số đó xuống cơ sở dữ liệu trong cùng thời gian. Thay vì bắt người dùng chờ ghi từng sự kiện, hệ thống đưa sự kiện vào bộ đệm rồi xử lý thành lô.

```mermaid
flowchart LR
    P[API nhận sự kiện] -->|Đưa vào| B[[Buffer / hàng đợi]]
    B -->|Lấy ra khi sẵn sàng| W[Worker xử lý]
    W --> D[(Kho dữ liệu)]
```

Trong luồng này, mỗi sự kiện được đưa tới nơi xử lý. Consumer thường **tiêu thụ hoặc đánh dấu đã xử lý** thông điệp; hệ thống quan tâm đến dung lượng hàng chờ, tốc độ tiêu thụ, sự kiện trùng và retry. Ngược lại, mục `product:42` trong cache có thể được **đọc lặp đi lặp lại** bởi hàng nghìn yêu cầu mà không biến mất chỉ vì đã được đọc.

| Tình huống | Cache | Buffer |
| --- | --- | --- |
| 100 yêu cầu cùng đọc thông tin `product:42` | Có thể tái sử dụng một kết quả cho nhiều lượt đọc | Không phải mục đích chính |
| 100 sự kiện thanh toán cần gửi tới worker | Không tự đảm bảo chuyển đủ từng sự kiện | Phù hợp nếu có cơ chế bàn giao, xác nhận và retry |
| Consumer xử lý chậm hơn producer | Không giải quyết hàng chờ công việc | Cần giới hạn hàng chờ và backpressure |
| Mục dữ liệu bị loại khi thiếu RAM | Thường là cache miss, có thể lấy lại | Có thể làm mất công việc chưa xử lý nếu buffer không bền vững |

**Buffer không đồng nghĩa với RAM không bền vững.** Buffer socket có thể ở bộ nhớ, còn một hệ thống hàng đợi bền vững có thể ghi thông điệp xuống đĩa. Kafka, RabbitMQ hoặc Redis Streams có thể tham gia luồng đệm/truyền sự kiện, nhưng mỗi hệ thống có ngữ nghĩa lưu giữ, xác nhận và phát lại khác nhau. Kafka còn có thể là **kho lưu trữ sự kiện có thẩm quyền** nếu kiến trúc event sourcing dựa vào log của nó; vai trò phụ thuộc thiết kế.

Hai khái niệm đôi khi giao thoa ở cấp thấp: **page cache** của hệ điều hành tái sử dụng trang dữ liệu đã đọc, trong khi một **write buffer** giữ các thao tác đang chờ ghi. Cả hai có thể nằm trên RAM nhưng giải quyết hai bài toán khác nhau.

### Câu hỏi vận hành riêng của buffer

- **Backpressure:** hệ thống làm gì khi producer liên tục nhanh hơn consumer — chặn, làm chậm, giới hạn, hay từ chối yêu cầu?
- **Delivery:** sau khi consumer lỗi, thông điệp được gửi lại như thế nào? Handler có cần xử lý **idempotent** để chịu được việc nhận lặp không?
- **Thứ tự:** có yêu cầu giữ thứ tự của các sự kiện cùng một đơn hàng hoặc tài khoản không?
- **Độ bền:** thông điệp đã được xác nhận nhận vào buffer có sống sót sau sự cố nút không?

Đây là các vấn đề trọng tâm của hệ thống đệm/truyền thông điệp. Không thể thay chúng bằng một TTL cache.

## 4. Cache khác bản sao dữ liệu ở phạm vi và hợp đồng đồng bộ

Một **replica** được tạo bằng cơ chế sao chép từ nguồn, thường để mở rộng số lượt đọc, tăng tính sẵn sàng hoặc làm điểm dự phòng. Ví dụ PostgreSQL primary gửi thay đổi sang một read replica:

```mermaid
flowchart LR
    A[Ứng dụng] -->|Ghi và đọc cần dữ liệu mới nhất| P[(PostgreSQL primary)]
    P -->|Luồng replication| R[(Read replica)]
    A -->|Đọc cho phép trễ| R
```

Điểm khác biệt cần nhớ:

- **Cache** thường chỉ chứa các khóa hoặc kết quả được yêu cầu, có TTL và chính sách eviction, và có thể được nạp lại từng mục khi miss.
- **Database replica** thường duy trì dữ liệu theo cơ chế sao chép của hệ quản trị, thay vì chờ người dùng truy cập từng khóa. Một replica có thể chứa toàn bộ hoặc một phần tập dữ liệu được chỉ định; không phải cứ replica là bản sao đầy đủ.
- Cache giảm chi phí **tính lại hoặc đọc lại** một kết quả. Replica có thể chia tải đọc, nhưng truy vấn trên replica vẫn có chi phí thực thi, chỉ được chuyển khỏi primary.
- Replica có thể được **promote** lên vai trò primary nếu kiến trúc và quy trình failover cho phép. Một cache thông thường không được coi là nguồn đầy đủ, tin cậy để phục hồi primary.

### Replica không bảo đảm luôn đọc được bản mới nhất

Với **asynchronous replication**, replica có thể chậm hơn primary:

```text
T0  Primary: order-7 = PENDING     Replica: order-7 = PENDING
T1  Primary commit: order-7 = PAID
T2  Đọc replica vẫn có thể thấy PENDING
T3  Replica nhận và áp dụng thay đổi, sau đó thấy PAID
```

Đây là **replication lag**. Đọc qua replica khi cần “read your writes” hoặc kiểm tra một quyết định vừa commit phải có cơ chế thích hợp, chẳng hạn định tuyến tới primary hoặc đợi replica đạt vị trí đồng bộ yêu cầu. **Synchronous replication** có thể tăng mức xác nhận sao chép, nhưng thuộc tính nhất quán và mức mất dữ liệu vẫn tùy cấu hình; không nên mặc định mọi replica đều nhất quán mạnh.

Một bản sao phục vụ đọc cũng có thể hoạt động như **cache về mặt công dụng tăng tốc**, nhưng về mặt kiến trúc, nó có hợp đồng sao chép, tính bền vững và failover khác với cache-aside. Khi thiết kế, hãy gọi rõ **vai trò đang cần đảm bảo** thay vì cho rằng hai từ có thể thay thế nhau.

## 5. Nhìn toàn cảnh qua một hệ thống bán hàng

Xét các thành phần trong cùng một ứng dụng:

```mermaid
flowchart TB
    U[Ứng dụng bán hàng] -->|Đọc chi tiết sản phẩm| C[(Caffeine / Redis cache)]
    U -->|Đọc khi miss, ghi giao dịch| P[(PostgreSQL primary)]
    P -->|Thay đổi đã ghi| R[(PostgreSQL replica)]
    U -->|Phát sự kiện đã đặt hàng| Q[[Hàng đợi bền vững / buffer]]
    Q -->|Nhận sự kiện| W[Worker gửi thông báo]
    W --> E[Dịch vụ gửi email]
```

Trong ví dụ này:

1. **PostgreSQL primary** là nơi quyết định bản ghi sản phẩm và giao dịch đơn hàng. Điều kiện mua hàng và thay đổi tồn kho cần được đảm bảo tại đường ghi có thẩm quyền.
2. **Caffeine** (cache trong tiến trình) hoặc **Redis** (cache dùng chung qua mạng) giúp giảm số lần truy vấn thông tin sản phẩm. Mỗi cache cần key ổn định, TTL và chính sách invalidation/eviction. Nhiều instance dùng Caffeine phải tính tới cache riêng và việc làm mất hiệu lực trên từng instance.
3. **Read replica** tiếp nhận một phần truy vấn đọc được phép trễ, nhưng không đương nhiên thay thế cache: truy vấn vẫn chạy trên cơ sở dữ liệu và có replication lag.
4. **Hàng đợi/buffer** bàn giao công việc gửi thông báo tới worker. Nếu đã xác nhận đơn hàng nhưng sự kiện chưa được ghi bền vững, hệ thống có thể bỏ sót thông báo; một giải pháp thường dùng là **transactional outbox**, trong đó sự kiện được lưu cùng giao dịch rồi phát đi đáng tin cậy.

Một đoạn mã giả cho nhánh đọc cache-aside:

```python
def get_product(product_id):
    cache_key = f"product:{product_id}"
    product = cache.get(cache_key)
    if product is not None:
        return product            # hit: tái sử dụng kết quả

    product = primary_db.find_product(product_id)
    if product is not None:
        cache.set(cache_key, product, ttl_seconds=60)
    return product                # miss: kho chính quyết định dữ liệu
```

Đây là **mã minh họa**, chưa xử lý đầy đủ các vấn đề đồng thời và lỗi. Trong triển khai thực tế còn phải xét cache stampede khi nhiều yêu cầu miss cùng lúc, cập nhật cache bị đua với giao dịch ghi, lỗi Redis, cache dữ liệu không tồn tại (negative caching) và cách giữ chỉ số vận hành. Nếu dùng **Spring Cache**, `@Cacheable` và `@CacheEvict` là công cụ hỗ trợ mẫu này; chúng không tự giải quyết toàn bộ bài toán nhất quán, nhất là lúc commit giao dịch và trong hệ thống phân tán.

## 6. Chọn đúng vai trò bằng các câu hỏi thiết kế

| Khi cần... | Vai trò ưu tiên xem xét | Điều cần thiết kế rõ |
| --- | --- | --- |
| Lưu đơn hàng, số dư hoặc bản ghi gốc | **Kho lưu trữ chính** | Giao dịch, ràng buộc, backup, khả năng phục hồi |
| Giảm p95/p99 latency và tải đọc của truy vấn lặp lại | **Cache** | Cache key, TTL, invalidation, eviction, giới hạn stale |
| Hấp thụ lưu lượng đột biến hoặc xử lý việc bất đồng bộ | **Buffer / hàng đợi** | Backpressure, retry, idempotency, độ bền và thứ tự |
| Phân tải truy vấn đọc hoặc dự phòng sự cố nút lưu trữ | **Replica** | Replication lag, nhất quán khi đọc, failover, RPO/RTO |
| Nhiều ứng dụng cùng cần đọc kết quả đã tính sẵn | **Cache chia sẻ** (ví dụ Redis) | Chi phí mạng, key namespace, invalidation và chống stampede |
| Mỗi instance cần đọc cực nhanh một tập dữ liệu nhỏ | **Cache cục bộ** (ví dụ Caffeine) | Giới hạn bộ nhớ, eviction và đồng bộ hiệu lực giữa các instance |

**Năm câu hỏi để xác định bản chất một thành phần:**

1. **Ai là nguồn có thẩm quyền?** Nếu hai bản mâu thuẫn, bản nào được dùng để đưa ra quyết định nghiệp vụ?
2. **Có thể dựng lại dữ liệu không?** Nếu mất toàn bộ thành phần này, hệ thống có thể truy xuất hoặc tái tạo từ nguồn nào và với chi phí bao nhiêu?
3. **Dữ liệu được đọc lại hay chuyển tiếp?** Một bản ghi phục vụ nhiều lượt đọc, hay một công việc phải được bàn giao, xử lý và xác nhận?
4. **Cam kết về thời gian và thứ tự là gì?** Chấp nhận stale bao lâu, có cần read-your-writes, có cần xử lý đúng thứ tự, có mất sự kiện nào được phép không?
5. **Thành phần có phục vụ failover không?** Có thể nâng lên thành nguồn ghi có thẩm quyền theo quy trình đã kiểm thử, hay chỉ có thể làm lạnh và nạp lại?

### Khi một công nghệ mang nhiều vai trò

| Công nghệ hoặc thành phần | Vai trò có thể đảm nhiệm | Cách nhận biết qua hợp đồng dữ liệu |
| --- | --- | --- |
| **Redis** | Cache, hàng đợi/stream, kho chính cho một số trạng thái | Nếu mất khóa có thể lấy lại từ PostgreSQL → cache; nếu thông điệp phải được giao đủ → buffer có yêu cầu độ bền; nếu dữ liệu gốc chỉ tồn tại ở Redis → kho chính cho dữ liệu đó |
| **Caffeine** | Cache cục bộ trong JVM | Dữ liệu được tính hoặc lấy lại khi miss; eviction là hoạt động bình thường |
| **PostgreSQL** | Kho chính, read replica | Primary chịu trách nhiệm ghi có thẩm quyền; replica theo cơ chế sao chép và hợp đồng nhất quán |
| **CDN edge** | Cache nội dung gần người đọc | Có thể xóa nội dung edge rồi tải lại từ origin; phải xử lý thời hạn sống và làm mới nội dung |
| **Kafka log** | Bộ đệm/luồng sự kiện hoặc kho sự kiện gốc | Nếu log chỉ trung chuyển sự kiện thì là khâu bàn giao; nếu event sourcing xem log là dữ liệu có thẩm quyền thì phải bảo vệ như kho chính |

Điểm tinh tế là **hạ tầng bền vững không tự biến buffer thành kho chính**, và **có nhiều bản copy không tự biến cache thành replica theo nghĩa cơ sở dữ liệu**. Phân loại theo trách nhiệm dữ liệu và hợp đồng lỗi, không theo nhãn công nghệ.

## 7. Quan sát hiệu quả và lỗi đúng với từng loại

Chọn sai vai trò thường dẫn đến đo sai chỉ số. Cache hit rate cao có thể che khuất dữ liệu cũ; replica hoạt động tốt vẫn có thể có replication lag; buffer xử lý nhanh trung bình vẫn có thể tích tụ hàng chờ lúc cao điểm.

| Vai trò | Chỉ số nên quan sát | Rủi ro điển hình |
| --- | --- | --- |
| **Kho chính** | Độ trễ giao dịch, lỗi ghi, thông lượng, trạng thái backup/restore | Mất dữ liệu gốc, lỗi ràng buộc, không khôi phục được |
| **Cache** | Hit/miss rate, p95/p99 latency, tải nguồn, eviction, bộ nhớ, độ cũ dữ liệu | Stale data, cache stampede, cache lạnh gây quá tải, cache key sai |
| **Buffer** | Queue depth, tuổi thông điệp cũ nhất, tốc độ producer/consumer, retry, dead-letter | Backlog tăng mãi, trùng hoặc mất xử lý, tràn buffer |
| **Replica** | Replication lag, độ trễ truy vấn, trạng thái đồng bộ, khả năng failover | Đọc dữ liệu cũ, lệch dữ liệu, mất các thay đổi chưa sao chép khi chuyển vai trò |

Ví dụ, nếu mục tiêu là **giảm tải PostgreSQL**, một read replica có thể chia truy vấn sang nút khác, nhưng tổng khối lượng xử lý truy vấn cơ sở dữ liệu không nhất thiết giảm. Cache hiệu quả có thể loại bỏ nhiều truy vấn lặp hoàn toàn, đổi lại phải quản lý độ mới và dung lượng. Nếu mục tiêu là **không mất một sự kiện đặt hàng**, hit rate cache không liên quan; độ bền và cơ chế xác nhận của buffer mới là trọng tâm.

## 8. Những nhầm lẫn cần tránh

1. **“Có TTL nghĩa là cache.”** Sai: trạng thái chỉ lưu ở một nơi vẫn có thể là dữ liệu có thẩm quyền với thời hạn sử dụng. TTL chỉ là chính sách hết hạn.
2. **“Redis là cache, PostgreSQL là database.”** Không đủ: Redis có thể giữ dữ liệu gốc, PostgreSQL có thể chứa bản sao hoặc dữ liệu tạm. Phải xem vai trò triển khai.
3. **“Cache và replica đều là copy nên thay được nhau.”** Không đúng trong đa số thiết kế: cache thường có eviction/miss/fill, replica có cơ chế đồng bộ và mục tiêu khả dụng riêng.
4. **“Buffer luôn có thể mất.”** Sai: nhiều công việc bắt buộc phải được ghi bền vững trước khi producer nhận thành công. Cần xác định cam kết nhận và giao thông điệp.
5. **“Replica luôn nhất quán ngay sau ghi.”** Sai nếu có độ trễ sao chép; hãy kiểm tra mô hình consistency và đường đọc.
6. **“Đã có cache thì kho chính không cần tối ưu.”** Sai: cache miss, cold start, lỗi cache và ghi dữ liệu vẫn đổ về nguồn; nguồn phải chịu được tải đã dự phòng và được giám sát.

Khi thiết kế một hệ thống mới, hãy viết trước **bản nào có thẩm quyền, dữ liệu nào được phép mất, mức stale cho phép và đường khôi phục khi từng thành phần hỏng**. Từ đó mới quyết định có cần cache để giảm độ trễ, buffer để hấp thụ tải, replica để tăng sẵn sàng hay kết hợp cả ba quanh kho lưu trữ chính. Đây là cơ sở để những lựa chọn sau về Caffeine, Redis, Spring Cache, TTL, eviction, invalidation và chống cache stampede mang lại hiệu quả mà không đánh đổi tính đúng đắn ngoài ý muốn.
