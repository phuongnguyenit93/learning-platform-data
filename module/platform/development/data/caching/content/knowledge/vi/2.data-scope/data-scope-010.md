# Xác định chủ sở hữu, nguồn chuẩn và trách nhiệm đồng bộ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **chủ sở hữu nghiệp vụ**, **nguồn dữ liệu chuẩn** và **chủ sở hữu cache**.
- Xác định nơi phát sinh thay đổi, đường đọc, đường ghi và đơn vị chịu trách nhiệm đồng bộ cho từng nhóm dữ liệu.
- Định nghĩa hợp đồng cho cache key: phạm vi dữ liệu, điều kiện hết hiệu lực, thời gian chấp nhận dữ liệu cũ, cơ chế phục hồi.
- Phân chia trách nhiệm khi response gồm dữ liệu của nhiều service, hoặc khi dùng Caffeine, Redis và Spring Cache trong nhiều instance.
- Thiết lập kiểm thử và chỉ số giúp đánh giá cả tốc độ, tải nguồn, độ đúng, độ mới và dung lượng.

## 1. Trước khi cache, phải biết ai quyết định dữ liệu đúng

Trong hệ thống **DATA_CACHING**, cache giúp giảm độ trễ truy cập và tải lên nguồn dữ liệu. Nhưng mỗi giá trị trong cache là một **bản sao**. Nếu bản gốc thay đổi, bản sao chỉ được cập nhật khi có cơ chế xóa, làm mới hoặc đối soát. Vì thế thiết kế cache cần ba câu trả lời rõ ràng:

1. **Chủ sở hữu dữ liệu (data owner) là ai?** Nhóm hoặc service nào quyết định ý nghĩa, quy tắc tạo/sửa/xóa, phạm vi được đọc và tính hợp lệ của giá trị?
2. **Nguồn chuẩn (source of truth) nằm ở đâu?** Khi hai nơi trả hai giá trị khác nhau, nơi nào có thẩm quyền phân xử theo nghiệp vụ?
3. **Ai chịu trách nhiệm đồng bộ?** Ai phát thông báo thay đổi, ai nhận, ai xóa/làm mới cache và ai phát hiện hoặc xử lý khi thông báo thất bại?

Các vai trò trên không nhất thiết do cùng một nhóm thực hiện. Ví dụ, Pricing service sở hữu giá bán và commit dữ liệu giá; Product API sở hữu cache phục vụ hiển thị giá; Redis chỉ là nơi lưu bản sao. Product API được phép đọc nhanh, nhưng không được tự quyết định giá bán hợp lệ.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Chủ sở hữu nghiệp vụ | Ai quyết định giá trị hợp lệ? | Pricing team quản lý quy tắc giá |
| Đường ghi được phép | Thành phần nào có quyền commit thay đổi? | Pricing service |
| Nguồn chuẩn | Khi bản sao khác nhau, dựa vào trạng thái nào? | Giá đã commit trong kho dữ liệu chuẩn của Pricing |
| Chủ sở hữu cache | Ai định nghĩa key, TTL, eviction và cách nạp lại? | Product API |
| Chủ sở hữu luồng thông báo | Ai đảm bảo thay đổi được phát tới các bên? | Pricing cùng hệ thống outbox/CDC |
| Chủ sở hữu đồng bộ tại đích | Ai xử lý event, invalidation và retry? | Product API/cache consumer |
| Đầu mối vận hành | Ai nhận cảnh báo và phục hồi khi dữ liệu cũ? | Product API phối hợp Pricing |

**Phân biệt quan trọng:** quyền lưu bản sao để truy cập nhanh không đồng nghĩa quyền chỉnh sửa nguồn chuẩn. Nếu hai service cùng tự sửa một trường mà không có quy tắc phân xử xung đột, đó là lỗi trong thiết kế quyền sở hữu dữ liệu; một TTL ngắn không giải quyết được.

## 2. Lập bản đồ dữ liệu theo trường, nguồn và hành động tiêu thụ

Không nên bắt đầu bằng câu hỏi “cache bảng nào?”, vì response người dùng nhìn thấy có thể ghép từ nhiều nguồn. Thay vào đó, hãy xác định **đơn vị dữ liệu được cache**: một trường, một thực thể, một phép tổng hợp, một danh sách hoặc kết quả tìm kiếm.

### Ví dụ: trang chi tiết sản phẩm

Một trang sản phẩm hiển thị tên, giá, tồn kho và đánh giá:

| Trường hoặc giá trị | Chủ sở hữu | Nguồn chuẩn | Quy tắc dùng cache |
| --- | --- | --- | --- |
| Tên và mô tả | Catalog | Dữ liệu do Catalog commit | Có thể cache tương đối lâu; invalidation khi Catalog thay đổi |
| Giá hiển thị | Pricing | Giá có hiệu lực theo sản phẩm, thị trường, thời điểm | Cache có hạn; cập nhật khi thay đổi giá hoặc quy tắc giá |
| Số lượng khả dụng | Inventory | Tồn kho và trạng thái giữ chỗ ở Inventory | Có thể cache để hiển thị; khi đặt hàng phải xác minh ở nguồn |
| Điểm đánh giá | Reviews | Đánh giá và phép tính tổng hợp do Reviews quản lý | Cho phép trễ có kiểm soát |

Nếu cache nguyên một response thành key **productPage:42**, chỉ cần giá hoặc tồn kho đổi là response có thể lỗi thời. Product API phải biết sự kiện của tất cả nguồn và xác định được mọi key chịu ảnh hưởng. Tách cache theo miền dữ liệu đôi khi dễ đồng bộ hơn, đổi lại có thể tăng số lượt đọc và chi phí ghép response.

Trước khi định nghĩa key, hãy trả lời:

- **Danh tính:** giá trị phụ thuộc productId, userId, tenantId, thị trường, tiền tệ, ngôn ngữ, phân khúc giá hay quyền truy cập nào?
- **Phạm vi thay đổi:** sửa một sản phẩm ảnh hưởng một key, mọi trang tìm kiếm, hay nhiều giỏ hàng?
- **Thời hạn đúng:** dữ liệu được phép lệch nguồn chuẩn bao lâu trong điều kiện bình thường và khi nguồn lỗi?
- **Mục đích sử dụng:** chỉ hiển thị tham khảo hay tham gia quyết định thanh toán, giữ chỗ, phân quyền?
- **Chính sách xóa:** khi đối tượng bị xóa, thu hồi quyền hoặc người dùng yêu cầu xóa dữ liệu, mọi bản sao liên quan có được loại bỏ không?

Ví dụ, key chỉ chứa productId có thể sai nếu cùng sản phẩm có giá khác nhau theo tenant hoặc thị trường. Trường hợp dữ liệu phân quyền, key đủ chi tiết vẫn **không thay thế** việc xác thực người gọi có quyền truy cập dữ liệu.

## 3. Nguồn chuẩn không đồng nghĩa nơi đang có một bản sao

Cùng một giá trị có thể xuất hiện ở primary database, read replica, materialized view, search index, Redis và bộ nhớ local Caffeine. Không phải mọi nơi có dữ liệu đều được quyền quyết định dữ liệu nào đúng.

| Nơi lưu | Vai trò thường gặp | Giới hạn |
| --- | --- | --- |
| Cơ sở dữ liệu ghi của domain | Nguồn chuẩn nếu domain thiết kế như vậy | Chỉ đảm bảo theo mô hình transaction và phạm vi mà hệ thống định nghĩa |
| Read replica | Phục vụ đọc giảm tải | Có thể chậm sau primary; nạp cache từ replica cũng có thể nạp dữ liệu cũ |
| Materialized view/search index | Phục vụ truy vấn tổng hợp hoặc tìm kiếm | Cập nhật thường không đồng thời với nguồn chuẩn |
| Redis cache | Bản sao phân tán để giảm độ trễ | Không tự biết khi database commit, dù nhiều instance cùng dùng Redis |
| Caffeine local | Bản sao nằm trong process | Mỗi instance có trạng thái riêng; xóa ở A chưa xóa ở B |
| Event log | Có thể là nhật ký thay đổi hoặc chính nguồn chuẩn | Phải nêu rõ kiến trúc; không mặc nhiên mọi event đều có thẩm quyền |

Với dữ liệu tổng hợp, một response có thể **không có một nguồn chuẩn duy nhất**. Ví dụ tổng tiền gồm base price của Pricing, khuyến mãi của Promotion và thuế theo khu vực. Mỗi đầu vào có chủ sở hữu; quy tắc tính tổng cũng cần một chủ sở hữu được chỉ định. Khi công thức hoặc một đầu vào thay đổi, kết quả tổng hợp có thể phải bị invalidation.

Nếu có nhiều nơi được phép viết cùng một trường, hợp đồng cần quy tắc hòa giải minh bạch: phân tách quyền ghi theo trường, dùng bộ điều phối, phiên bản hoặc cơ chế phân xử xung đột. Không được để thứ tự ngẫu nhiên của lần cập nhật cache quyết định “sự thật”.

## 4. Liệt kê mọi đường làm dữ liệu thay đổi

Một chiến lược invalidation chỉ đúng khi nó bao phủ được **mọi đường thay đổi**. Chỉ viết lệnh xóa cache sau API cập nhật không đủ nếu còn batch import, thao tác quản trị, sửa trực tiếp hoặc sự kiện từ service khác.

| Đường thay đổi | Ví dụ | Ai cần bảo đảm thông báo? |
| --- | --- | --- |
| API nghiệp vụ | Đổi giá qua Pricing API | Pricing phát tín hiệu cho thay đổi đã commit |
| Batch/import | Import bảng giá đêm | Job phải đi qua luồng ghi được kiểm soát hoặc phát thay đổi qua cơ chế chuẩn |
| Admin/backoffice | Ẩn sản phẩm | Catalog phát thay đổi trạng thái |
| Quy tắc phụ thuộc | Chương trình khuyến mãi hết hạn | Owner của giá tính toán xác định key nào phải làm mới |
| Migration/SQL thủ công | Sửa nhiều bản ghi trực tiếp | Có quy trình backfill/invalidation hoặc CDC bao phủ thao tác |
| Thu hồi quyền/xóa | Người dùng bị khóa, dữ liệu bị xóa | Owner phát sự kiện xóa; cache owner tuân thủ chính sách xóa và quyền truy cập |

Ba cách thường dùng để đóng khoảng trống này:

1. **Tập trung đường ghi** qua service sở hữu dữ liệu, để mọi thay đổi đều đi qua cùng chính sách công bố.
2. **Transactional outbox hoặc CDC** để theo dõi các thay đổi đã commit, kể cả khi publisher tạm thời mất kết nối.
3. **TTL và đối soát định kỳ** nhằm giới hạn thời gian tồn tại của bản sao hoặc phát hiện thay đổi bị bỏ sót.

Các cách có thể kết hợp. TTL chỉ làm key hết hạn theo chính sách; nó không tự kiểm tra bản sao đã lệch nguồn chưa.

## 5. Chia trách nhiệm đồng bộ theo vòng đời dữ liệu

Thay vì nói chung “backend lo cache”, cần mô tả ai chịu trách nhiệm ở từng ranh giới:

| Giai đoạn | Đơn vị chủ trì | Nghĩa vụ cụ thể |
| --- | --- | --- |
| Định nghĩa dữ liệu | Domain owner | Ý nghĩa trường, tính hợp lệ, quyền truy cập và cửa sổ stale cho phép |
| Ghi nguồn chuẩn | Writer được ủy quyền | Transaction, điều kiện ghi, thứ tự và phiên bản |
| Công bố thay đổi | Source owner/publisher | Chỉ công bố thay đổi đã commit, bảo đảm truy vết và khả năng retry |
| Áp dụng sự kiện | Cache owner/consumer | Tìm đúng key, evict/refresh, xử lý trùng và lỗi |
| Nạp lại cache | Read path owner | Đọc đúng nguồn, dùng timeout, tránh cache stampede |
| Theo dõi chất lượng | Cache owner cùng source owner | Đo lag, phát hiện stale, xử lý khi event thiếu hoặc sai thứ tự |
| Thay đổi schema/key | Hai bên thống nhất | Version payload, tương thích khi triển khai từng phần, loại key cũ |

Đầu mối chịu trách nhiệm cuối cùng phải rõ đối với từng công việc. Khi người dùng thấy giá sai, ba sự thật “Pricing đã commit”, “Redis đang chạy tốt” và “Product chưa nhận event” có thể cùng đúng, nhưng hệ thống vẫn không đáp ứng hợp đồng độ mới.

### Caffeine, Redis và nhiều tầng cache

Giả sử Product API chạy ba instance:

- Với **Caffeine local**, mỗi instance có bản sao riêng. Invalidation trên instance A không tự tác động tới B và C. Cache owner phải phát thông báo tới các instance, dùng TTL chấp nhận được hoặc thiết kế khác để kiểm soát độ cũ.
- Với **Redis chung**, các instance nhìn thấy cùng không gian key. Tuy nhiên commit ở Pricing database và xóa Redis vẫn là hai thao tác thuộc hệ thống khác nhau.
- Với **Caffeine trước Redis**, xóa Redis vẫn để lại dữ liệu cũ ở local cache. Hợp đồng cần nói rõ khi nào và bằng cách nào xóa cả hai tầng.

Công nghệ làm thay đổi phạm vi đồng bộ, không làm mất đi yêu cầu phân định trách nhiệm.

## 6. Viết hợp đồng cho từng nhóm cache key

Một hợp đồng nhỏ, đọc được trong code review và runbook, giúp các bên cùng hiểu thế nào là đúng. Ví dụ dưới đây là **tài liệu thiết kế minh họa**, không phải YAML cấu hình có thể đưa thẳng vào Spring:

    cacheContract:
      name: product-display-price
      purpose: "Giá hiển thị tham khảo trên trang sản phẩm"
      domainOwner: Pricing
      sourceOfTruth: "Bản ghi giá đã commit của Pricing"
      allowedWriters: ["Pricing service"]
      cacheOwner: "Product API"
      keyPattern: "displayPrice:v2:{tenantId}:{market}:{currency}:{productId}"
      valueSchema: "DisplayPriceV2 { amount, currency, sourceVersion }"
      acceptableStaleness: "30 giây trong điều kiện vận hành được xác định"
      sourceChangeEvent: "PriceChanged { eventId, productId, tenantId, market, sourceVersion }"
      onSourceChange: "Invalidate key liên quan sau khi commit"
      missedEventRecovery: "TTL và đối soát theo version"
      ttlSeconds: 30
      onCacheFailure: "Đọc Pricing với timeout, giới hạn retry"
      criticalDecision: "Checkout xác minh giá hợp lệ tại Pricing"
      onCall: "Product API phối hợp Pricing"

Phân biệt **yêu cầu về độ mới** với **cơ chế TTL**: đặt TTL 30 giây chưa chắc bảo đảm mọi response lệch nguồn tối đa 30 giây, đặc biệt nếu cache gia hạn hạn dùng, nguồn đọc là replica đang trễ, có race khi nạp lại hoặc cố ý phục vụ dữ liệu stale khi lỗi.

Với cache danh sách/tìm kiếm, thay đổi một sản phẩm có thể ảnh hưởng nhiều key query/sort/page. Hợp đồng phải chọn cách giải quyết: tách cấu phần động, nhóm namespace theo version, index ngược từ product sang danh sách liên quan, hoặc TTL phù hợp. “Xóa key productId” không thể vô hiệu hóa một danh sách nếu không xác định được các key danh sách bị ảnh hưởng.

## 7. Luồng đồng bộ sau khi dữ liệu chuẩn thay đổi

Một quy trình minh họa cho thay đổi giá:

    1. Admin gửi lệnh đổi giá cho Pricing.
    2. Pricing cập nhật giá và tăng sourceVersion trong database.
    3. Trong cùng transaction, Pricing ghi bản ghi outbox PriceChanged.
    4. Transaction commit; publisher chuyển outbox sang event bus.
    5. Product cache consumer nhận sự kiện, xác định key và evict Redis.
    6. Request tiếp theo cache miss, Product đọc Pricing và nạp giá mới.
    7. Hệ thống giám sát lag, retry và đối soát nếu sự kiện không được xử lý.

Outbox giúp không mất ý định phát sự kiện chỉ vì publisher lỗi sau commit, nhưng thông báo vẫn có thể trễ hoặc lặp. Consumer phải thiết kế idempotency. Xóa cùng một key nhiều lần thường an toàn, còn **refresh cache bằng payload sự kiện** phải tránh ghi giá trị phiên bản cũ lên phiên bản mới khi sự kiện đến sai thứ tự.

### Race giữa yêu cầu đọc và invalidation

| Thời điểm | Request đọc R | Request ghi W |
| --- | --- | --- |
| T1 | Cache miss, đọc giá phiên bản 7 | — |
| T2 | Chưa ghi cache | Commit giá phiên bản 8 |
| T3 | Đang xử lý giá cũ | Consumer xóa cache theo event phiên bản 8 |
| T4 | R ghi giá phiên bản 7 vào cache | — |

Cache đã bị xóa đúng lúc nhưng vẫn nhận lại giá cũ. Một cách hạn chế là dùng phiên bản tăng đơn điệu và thao tác ghi có điều kiện **nguyên tử**, hoặc đọc nguồn chuẩn ở những thao tác yêu cầu nhất quán cao. Tuy nhiên chỉ thêm trường sourceVersion không tự chữa được race, nhất là khi cache đang trống và một request cũ nạp lại; cần mốc phiên bản đáng tin cậy hoặc cơ chế phối hợp thứ tự.

### Minh họa với Spring Cache

Product API có thể dùng Spring Cache để cache kết quả đọc từ Pricing:

    @Cacheable(
        cacheNames = "displayPrice",
        key = "#tenantId + ':' + #market + ':' + #productId"
    )
    public DisplayPrice getDisplayPrice(
            String tenantId, String market, long productId) {
        return pricingClient.getCurrentDisplayPrice(tenantId, market, productId);
    }

Ở đây ta giả định tiền tệ được xác định duy nhất từ market. Nếu một market có nhiều loại tiền tệ hoặc nhóm giá, key phải bổ sung các tham số đó. TTL, eviction, serialization và khả năng chịu lỗi được cấu hình tại cache provider, không tự phát sinh từ annotation trên.

Khi consumer nhận sự kiện đã commit:

    public void onPriceChanged(PriceChanged event) {
        Cache cache = cacheManager.getCache("displayPrice");
        if (cache == null) {
            throw new IllegalStateException("Missing displayPrice cache");
        }
        String key = event.tenantId() + ":"
                   + event.market() + ":"
                   + event.productId();
        cache.evict(key);
    }

Handler trên chỉ minh họa thao tác evict, chưa bao gồm retry/ACK, xử lý sự kiện trùng, bảo vệ race, xác thực sự kiện và fan-out tới các instance Caffeine. Với Redis chung, một key bị xóa có hiệu lực với các client dùng cùng cache; với Caffeine local, chỉ xóa trên một instance chưa đủ.

## 8. Phân định trách nhiệm khi dữ liệu đồng bộ lỗi

| Sự cố | Dấu hiệu | Bên xử lý chính |
| --- | --- | --- |
| Pricing đã commit nhưng không có sự kiện | Outbox tồn đọng, publisher/broker lag | Source owner và đơn vị vận hành publisher |
| Sự kiện đến nhưng evict lỗi | Consumer retry tăng, cache key còn cũ | Cache owner khôi phục kết nối và retry |
| Một vài instance vẫn trả dữ liệu cũ | Cache local còn giá cũ sau khi Redis đã xóa | Cache owner sửa fan-out/TTL local |
| Giá quay về phiên bản cũ | Source version trong cache giảm | Source và cache owner điều tra race khi read-fill |
| Batch sửa dữ liệu không phát sự kiện | Cache chỉ đúng lại sau TTL | Source owner bổ sung đường công bố hoặc CDC |
| Checkout dùng giá hiển thị cũ | Giá chốt đơn không đúng chính sách | Checkout xác minh tại nguồn giá có thẩm quyền |
| Hàng loạt key hết hạn cùng lúc | Cache miss và p99 truy vấn nguồn tăng | Cache owner giảm stampede, dùng TTL jitter/gộp tải |

Đo hiệu quả cache phải gắn với cả **hiệu năng** lẫn **độ tin cậy của đồng bộ**:

- **Hit/miss ratio, p95/p99 latency và truy vấn nguồn mỗi giây:** cache có thực sự giảm tải hay không?
- **Dung lượng, số entry và eviction rate:** cache có hoạt động trong giới hạn tài nguyên không?
- **Propagation lag:** từ lúc nguồn chuẩn commit đến khi invalidation hoàn thành mất bao lâu?
- **Version mismatch hoặc tỷ lệ response stale:** bản sao có lệch chuẩn không, bằng cách đối soát lấy mẫu với nguồn?
- **Retry, dead-letter và tuổi sự kiện chưa xử lý:** khi thông báo thất bại, hệ thống có tiến tới phục hồi không?

Một cache giữ giá trị cũ rất lâu có thể có hit ratio cao. Vì vậy hit ratio tự nó không chứng minh dữ liệu đúng. Cũng cần phân biệt **tuổi của entry** (từ khi nạp cache) với **thời gian dữ liệu đã cũ** (từ khi nguồn chuẩn thay đổi).

## 9. Bài tập tình huống: cache giỏ hàng

Cart API lưu một response giỏ hàng gồm tên sản phẩm, giá, số lượng khách chọn và thông báo còn đủ hàng trong Redis. Cart không sở hữu mọi trường: Catalog sở hữu tên, Pricing sở hữu giá, Inventory sở hữu khả năng giữ hàng; Cart chỉ sở hữu nội dung giỏ và phép tổng hợp hiển thị.

Hãy giải quyết các câu hỏi sau:

1. **Ai là nguồn chuẩn cho từng trường?** Lập bảng có cột chủ sở hữu, nơi commit và hành động khi thay đổi.
2. **Những event nào làm cache giỏ cũ?** Xét thay đổi giá, tên, tồn kho, số lượng khách chọn, quy tắc tính tổng.
3. **Một thay đổi tồn kho ảnh hưởng hàng triệu giỏ thì sao?** Cân nhắc tách dữ liệu tồn kho khỏi snapshot giỏ hoặc tải lại khi cần, tránh xóa hàng triệu key không cần thiết.
4. **Ai được quyết định giá và tồn kho khi Checkout đặt hàng?** Giá được xác nhận theo quy tắc của Pricing, khả năng giữ hàng phải qua thao tác nhất quán ở Inventory; response cache của Cart chủ yếu phục vụ trải nghiệm.
5. **Nếu sự kiện invalidation bị lỗi trong 10 phút?** Mô tả cảnh báo, phương án đọc nguồn, retry/đối soát và người chịu trách nhiệm từng bước.

**Sản phẩm cần nộp:** một bản đồ data owner/source of truth cho từng trường; sơ đồ luồng update–event–cache; danh sách key bị ảnh hưởng; hợp đồng stale/TTL; quy trình phục hồi và chỉ số kiểm chứng.

## 10. Checklist trước khi vận hành

- [ ] Mỗi trường được cache đều có owner nghiệp vụ và nguồn chuẩn.
- [ ] Đã nhận diện đường ghi từ API, batch, admin, migration và sự kiện liên quan.
- [ ] Đã chỉ định ai phát thay đổi sau commit, ai nhận, ai evict/refresh, ai nhận cảnh báo.
- [ ] Cache key chứa đủ ngữ cảnh tenant, vùng, loại giá và quyền nếu cần.
- [ ] Đã phân biệt dữ liệu hiển thị có thể stale với quyết định phải xác minh tại nguồn.
- [ ] Có chính sách TTL, eviction, timeout, retry, đối soát và phục hồi khi lỡ event.
- [ ] Đã tính đến nhiều instance, nhiều tầng cache, read replica và race đọc/ghi.
- [ ] Có metric về lag, dữ liệu sai lệch, hit/miss, độ trễ, dung lượng.
- [ ] Đã kiểm thử event trễ/trùng, lỗi cache, đồng thời đọc/ghi và triển khai thay đổi schema.

## Kết luận

Cache chỉ đáng tin cậy khi **nguồn quyết định dữ liệu đúng, người sở hữu bản sao và người chịu trách nhiệm đồng bộ** được xác định rõ. Trước khi tối ưu TTL hay chọn Caffeine, Redis và Spring Cache, hãy khoanh phạm vi dữ liệu, xác định mọi đường thay đổi, thống nhất hợp đồng đồng bộ và phân công đầu mối phục hồi. Khi đó lợi ích giảm độ trễ và tải nguồn mới đi cùng yêu cầu về tính đúng đắn, độ mới và dung lượng trong vận hành thực tế.
