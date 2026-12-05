# Vì sao cache luôn tạo thêm một bài toán đồng bộ dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao việc lưu một bản sao trong cache làm xuất hiện vấn đề nhất quán dữ liệu, kể cả khi cache chỉ dùng để tăng tốc đọc.
- Nhận diện các khoảng thời gian dữ liệu trong cache khác với nguồn dữ liệu gốc, đặc biệt khi có nhiều request và nhiều instance chạy đồng thời.
- Phân biệt vai trò của TTL, eviction, invalidation, versioning và các chiến lược ghi; lựa chọn mức độ nhất quán theo yêu cầu nghiệp vụ.
- Thiết kế quy trình cập nhật cache có tính đến transaction, mất kết nối, cập nhật sai thứ tự và cache stampede.
- Đề xuất cách quan sát, kiểm thử độ mới dữ liệu và đánh giá chi phí của cơ chế đồng bộ.

## 1. Cache làm hệ thống có thêm một bản sao dữ liệu

Giả sử một dịch vụ đọc giá sản phẩm từ cơ sở dữ liệu. Nếu không có cache, các lần đọc đều hỏi cơ sở dữ liệu. Khi thêm cache, dịch vụ thường đọc cache trước; chỉ khi không tìm thấy dữ liệu (*cache miss*) mới đọc cơ sở dữ liệu và lưu kết quả vào cache.

```mermaid
flowchart LR
    C[Client] --> A[API]
    A -->|Đọc trước| K[(Cache)]
    K -->|Hit: trả bản sao| A
    A -->|Miss: đọc dữ liệu gốc| D[(Database)]
    D -->|Kết quả| A
    A -->|Lưu kết quả để đọc sau| K
```

Lợi ích thấy ngay: giảm độ trễ của các lần đọc lặp lại và giảm tải lên cơ sở dữ liệu. Nhưng từ đây hệ thống có **ít nhất hai trạng thái cần phối hợp**: dữ liệu gốc trong database và bản sao trong cache. Khi database thay đổi, cache không tự biết thay đổi ấy trừ khi có một cơ chế cập nhật, xóa hoặc xác minh bản sao.

Trong bài này, **nguồn dữ liệu gốc** (*source of truth*) là nơi quyết định giá trị hợp lệ theo nghiệp vụ, ví dụ bảng sản phẩm trong database. Cache chỉ là bản sao phục vụ truy cập nhanh. Quy tắc này giúp phân định rõ nơi xác thực giá trị khi hai bên khác nhau.

Xét sản phẩm `product:42`:

| Thời điểm | Database | Cache | Điều xảy ra |
| --- | --- | --- | --- |
| T0 | Giá 100.000đ | Giá 100.000đ | Hai bên khớp nhau |
| T1 | Giá 120.000đ | Giá 100.000đ | Giao dịch cập nhật database đã commit |
| T2 | Giá 120.000đ | Giá 100.000đ | Request đọc cache hit và nhận giá cũ |
| T3 | Giá 120.000đ | Không có key | Key được xóa; lần đọc sau phải tải lại |
| T4 | Giá 120.000đ | Giá 120.000đ | Cache được nạp lại từ database |

Khoảng **T1–T3** là cửa sổ dữ liệu cũ (*staleness window*). Trong khoảng này, cache vẫn hoạt động nhanh nhưng câu trả lời có thể sai so với nguồn gốc. Nếu nghiệp vụ chấp nhận giá cũ trong vài giây, đây có thể là sự đánh đổi hợp lý. Nếu dữ liệu là số dư, tồn kho cần đặt giữ chỗ hoặc quyền truy cập vừa bị thu hồi, hậu quả có thể nghiêm trọng.

**Điểm cốt lõi:** cache chuyển một bài toán “đọc dữ liệu ở đâu?” thành hai bài toán đồng thời: “đọc nhanh như thế nào?” và “làm sao biết bản sao còn hợp lệ?”. Tối ưu bài toán thứ nhất thường khiến bài toán thứ hai khó hơn.

## 2. Vì sao đồng bộ không đơn giản là “cập nhật database rồi xóa cache”?

### 2.1. Database và cache thường không có cùng transaction

Một giao dịch database có thể đảm bảo các thay đổi trong database cùng commit hoặc rollback. Nhưng thao tác `DEL product:42` trên Redis hoặc `evict(42)` của Caffeine thường nằm ngoài transaction đó.

Nếu **xóa cache trước khi database commit**, một request khác có thể thấy cache miss, đọc giá cũ trong database rồi nạp lại cache. Nếu **xóa cache sau khi commit**, có một khoảng ngắn cache vẫn trả giá cũ. Nếu database commit thành công nhưng lệnh xóa cache thất bại vì timeout hoặc mất mạng, bản sao cũ có thể tiếp tục tồn tại.

Không có thứ tự hai thao tác nào tự nó bảo đảm cập nhật đồng thời tuyệt đối cho cả hai hệ thống. Muốn đạt bảo đảm cao hơn phải thiết kế thêm cơ chế về transaction, ghi nhận sự kiện, thứ tự cập nhật, phiên bản và khả năng phục hồi.

### 2.2. Request đọc và ghi có thể đan xen nhau

Ngay cả khi mọi thay đổi đều được xóa cache **sau commit**, một race condition vẫn có thể xảy ra với mô hình *cache-aside*:

| Thời điểm | Request đọc R | Request ghi W |
| --- | --- | --- |
| T0 | Cache miss; đọc database được `version=1`, giá 100.000đ | — |
| T1 | Đang xử lý, chưa ghi vào cache | Cập nhật database thành `version=2`, giá 120.000đ và commit |
| T2 | — | Xóa `product:42` trong cache thành công |
| T3 | Ghi kết quả cũ `version=1` vào cache | — |
| T4 | Request khác đọc cache và thấy giá 100.000đ | — |

Ở đây, lệnh invalidation **không bị mất** và vẫn không ngăn được dữ liệu cũ xuất hiện trở lại. Đây là ví dụ điển hình cho thấy thứ tự quan sát được giữa các request có thể khác với thứ tự mong muốn của nghiệp vụ.

TTL sẽ giúp bản sao ấy hết hạn theo thời gian, nhưng không giải quyết ngay lỗi đọc cũ. Với dữ liệu cần nhất quán cao, có thể dùng **phiên bản tăng đơn điệu**, cơ chế chỉ cho phép ghi cache nếu phiên bản còn hợp lệ, hoặc chặn/tuần tự hóa cập nhật theo key. Kiểm tra phiên bản và ghi cache cần được phối hợp an toàn dưới cạnh tranh; một lần `GET` rồi `SET` rời rạc không đủ để tạo bảo đảm nguyên tử.

### 2.3. Cache có thể tồn tại ở nhiều nơi

Trong hệ thống có ba instance API, nếu mỗi instance dùng **Caffeine local**, có thể tồn tại ba bản sao khác nhau của `product:42`. Xóa key trên instance A không xóa bản sao trên B và C. Cần cơ chế phát thông báo invalidation tới các instance, hoặc chấp nhận rằng mỗi instance chỉ cập nhật khi TTL hết hạn.

Với **Redis dùng chung**, các instance nhìn vào một không gian cache chung nên dễ phối hợp thao tác xóa hơn. Tuy vậy Redis và database vẫn là hai hệ thống riêng biệt, nên vấn đề transaction, race condition và mất invalidation vẫn tồn tại. Nếu bổ sung cache local trước Redis để giảm độ trễ, ta lại có thêm một tầng bản sao phải đồng bộ.

### 2.4. Sự kiện thay đổi có thể đến chậm, trùng hoặc sai thứ tự

Nhiều ứng dụng không chỉ cập nhật dữ liệu qua một API. Dữ liệu có thể đổi do batch job, dịch vụ khác, quản trị viên hoặc luồng CDC (*Change Data Capture*). Nếu chỉ xóa cache trong một đường ghi của ứng dụng, các đường khác có thể bỏ sót.

Ngay cả khi dùng message broker, consumer có thể xử lý trễ, nhận lại sự kiện sau retry hoặc nhận sự kiện cập nhật cũ sau sự kiện mới. Nếu sự kiện mang giá trị dữ liệu và được ghi trực tiếp vào cache, sự kiện cũ đến muộn có thể ghi đè giá trị mới. Một cách giảm rủi ro là mang `version` của dữ liệu theo sự kiện và chỉ áp dụng bản mới hơn bằng thao tác có điều kiện phù hợp. Với invalidation, việc xóa lặp thường không nguy hiểm; điều cần chú ý là một lệnh nạp lại hoặc ghi dữ liệu cũ chạy sau lệnh xóa.

### 2.5. Eviction và hết hạn làm trạng thái cache biến động liên tục

**TTL** quy định thời gian tồn tại của một entry; **eviction** có thể loại entry sớm hơn khi thiếu dung lượng hoặc theo chính sách như LRU. Chúng giới hạn tuổi thọ bản sao và mức sử dụng bộ nhớ, nhưng không xác nhận bản sao có còn đúng với database hay không. Một entry mới được nạp cũng có thể đã cũ nếu vừa gặp race condition hoặc đọc từ một replica database bị trễ.

Khi nhiều key hết hạn cùng lúc, nhiều request có thể cùng miss và truy vấn database, gây **cache stampede**. Cơ chế chống stampede (ví dụ gộp các lượt tải cùng key, single-flight, khóa tải có thời hạn, hoặc làm lệch TTL) bảo vệ nguồn dữ liệu gốc, nhưng không tự giải quyết tính nhất quán. Một giá trị cũ được tái sử dụng trong lúc refresh vẫn là một quyết định về độ mới dữ liệu cần được chấp nhận rõ ràng.

## 3. “Đúng” đến mức nào là một yêu cầu nghiệp vụ

Không phải mọi dữ liệu đều cần tính nhất quán tức thời. Trước khi chọn công nghệ, cần viết rõ hợp đồng về độ mới và hành vi khi cache không đồng bộ.

| Loại dữ liệu | Ví dụ | Yêu cầu thường gặp | Hướng thiết kế |
| --- | --- | --- | --- |
| Ít thay đổi, ít rủi ro | Danh mục tỉnh thành, thông tin giới thiệu | Chấp nhận cũ vài phút hoặc vài giờ | TTL tương đối dài, invalidation khi có thay đổi |
| Thay đổi thường xuyên | Giá hiển thị, hồ sơ người dùng | Chấp nhận một cửa sổ trễ nhỏ, cần xóa khi cập nhật | Cache-aside và invalidation sau commit; TTL dự phòng |
| Nhạy cảm về quyền hoặc giao dịch | Quyền truy cập, tồn kho để giữ chỗ, số dư khả dụng | Cần kiểm tra dữ liệu hợp lệ tại thời điểm quyết định | Đọc/kiểm tra tại nguồn có bảo đảm cần thiết; cache chỉ hỗ trợ dữ liệu tham khảo |

Ví dụ, trang sản phẩm có thể chấp nhận giá hiển thị cũ trong 30 giây, nhưng hệ thống thanh toán phải kiểm tra giá hợp lệ theo quy tắc chốt đơn. Tương tự, cache số lượng tồn kho phục vụ hiển thị “còn hàng” không thể thay thế câu lệnh đặt giữ chỗ có tính nguyên tử ở nguồn dữ liệu.

Cần phân biệt ba khái niệm:

- **Tính đúng đắn tại thời điểm quyết định:** thao tác nghiệp vụ dùng trạng thái nào để quyết định; có được phép dùng bản sao cũ không?
- **Độ mới (freshness):** dữ liệu người đọc nhìn thấy lệch nguồn gốc bao lâu. Đây là đặc tính cần đo hoặc ràng buộc theo SLA/SLO.
- **Tính nhất quán (consistency):** các người đọc thấy thứ tự thay đổi như thế nào; ví dụ chỉ chấp nhận dữ liệu không bao giờ lùi về phiên bản cũ, hoặc phải đọc được thay đổi do chính mình vừa ghi.

Một TTL 30 giây **không đồng nghĩa** mọi lần đọc đều chậm tối đa 30 giây so với nguồn trong mọi kiến trúc. Giả thiết ấy chỉ gần đúng khi TTL tính từ lúc nạp, tải lại từ nguồn cập nhật kịp thời, không có cơ chế gia hạn TTL vô hạn và đường đọc không đưa lại dữ liệu cũ. Cơ chế *sliding expiration*, stale-while-revalidate hoặc đọc database replica có độ trễ làm bảo đảm này thay đổi.

## 4. Các chiến lược đồng bộ và giới hạn của chúng

| Chiến lược | Cách hoạt động | Lợi ích | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **TTL-only** | Giữ entry đến khi hết hạn rồi nạp lại | Dễ triển khai, tự phục hồi khi bỏ lỡ thông báo | Trả dữ liệu cũ trong suốt thời gian còn hạn; có thể gây stampede |
| **Cache-aside + invalidate** | Đọc: miss thì lấy từ DB; ghi: cập nhật DB và xóa key | Phổ biến, chỉ cache dữ liệu được dùng | Có cửa sổ không đồng bộ và race giữa read-fill với write-invalidate |
| **Write-through** | Đường ghi cập nhật nguồn và cache theo quy trình thống nhất | Giảm thời gian dữ liệu cũ nếu mọi đường ghi đi qua quy trình này | Hai hệ thống vẫn có thể lỗi giữa chừng; cần quy tắc commit/retry |
| **Write-behind/write-back** | Ghi cache trước rồi đẩy xuống nguồn sau | Giảm độ trễ ghi, có thể gom các lần ghi | Nguy cơ mất dữ liệu/chậm ghi, sai thứ tự; không thích hợp khi cache chỉ là bản sao dễ mất |
| **Sự kiện/CDC invalidation** | Phát sự kiện đổi dữ liệu để xóa hoặc làm mới cache | Bao phủ các thay đổi ngoài một API, dùng được đa instance | Có độ trễ phát/nhận, trùng, bỏ sót; cần retry, thứ tự và đối soát |
| **Versioning/conditional update** | Gắn phiên bản cho dữ liệu; từ chối bản ghi cache quá cũ | Tránh ghi lùi phiên bản nếu cơ chế kiểm tra nguyên tử | Tăng metadata, logic cạnh tranh và yêu cầu quản lý phiên bản |

Không chiến lược nào “đúng cho mọi nơi”. Một thiết kế thực tế thường **kết hợp invalidation chủ động với TTL làm lưới an toàn**, đồng thời dùng kiểm tra tại nguồn cho các thao tác không được phép dựa vào bản sao cũ.

### Ví dụ triển khai với Spring Cache, Caffeine và Redis

Spring Cache cung cấp giao diện thuận tiện để đọc và xóa cache. Một phương thức đọc với cache-aside có thể viết:

```java
@Cacheable(cacheNames = "productById", key = "#id")
public ProductView getProduct(long id) {
    return productRepository.findViewById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));
}
```

Khi cache hit, phần thân phương thức thường không chạy; khi cache miss, kết quả được tính và ghi cache. TTL và dung lượng không được cấu hình bởi `@Cacheable` trong đoạn code này; chúng phải được định nghĩa tại cache provider. Nếu cache cả kết quả “không tồn tại”, cần thiết kế **negative caching** với thời hạn phù hợp, vì một đối tượng vừa được tạo có thể vẫn bị trả là không tồn tại.

Ở đường ghi, nên gắn invalidation với **kết quả commit** của transaction, thay vì xóa trước khi chắc chắn database đã chấp nhận thay đổi. Ví dụ minh họa một cách đăng ký callback sau commit:

```java
@Transactional
public void changePrice(long id, BigDecimal newPrice) {
    productRepository.updatePrice(id, newPrice);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                Cache cache = cacheManager.getCache("productById");
                if (cache != null) {
                    cache.evict(id);
                }
            }
        }
    );
}
```

Đoạn code chỉ mô tả **thời điểm xóa** khi transaction commit thành công; nó chưa giải quyết mất kết nối, thất bại của lệnh `evict`, race ở mục 2.2 hoặc đồng bộ Caffeine giữa nhiều instance. Với yêu cầu phục hồi khi invalidation lỗi, có thể ghi sự kiện vào **transactional outbox** trong cùng transaction database, rồi có worker gửi và retry thông báo sau commit; kèm theo đó là TTL và giám sát số sự kiện xử lý chậm. Cách này cải thiện khả năng giao sự kiện, nhưng vẫn cần xử lý độ trễ và cập nhật đồng thời.

Lưu ý: `@CacheEvict` cũng thường được dùng để xóa cache, nhưng cần hiểu rõ thứ tự thực thi của cache advice với transaction advice trong cấu hình Spring cụ thể. Chỉ đặt `@Transactional` và `@CacheEvict` cùng một phương thức không tự tạo ra một transaction phân tán giữa database và cache. Các annotation qua Spring proxy cũng có giới hạn, chẳng hạn gọi nội bộ từ phương thức này sang phương thức khác trong cùng object có thể bỏ qua lời gọi được proxy chặn.

Nếu provider là **Caffeine**, `evict` trên một instance chỉ ảnh hưởng cache local của instance đó. Nếu provider là **Redis** dùng chung, các instance có thể thấy key bị xóa trên Redis; song không có nghĩa Redis và database tự commit cùng nhau. Việc chọn local hay distributed cache quyết định phạm vi cần gửi invalidation, cách xử lý mất mạng và chi phí vận hành.

## 5. Thiết kế một quy trình đồng bộ khả thi

Với API xem sản phẩm và cập nhật giá, có thể đi theo trình tự sau:

1. **Xác định nguồn gốc và đường ghi:** database là nguồn giá; liệt kê API, batch job và các service có thể thay đổi giá. Nếu bỏ qua một đường ghi, cache có thể âm thầm cũ.
2. **Đặt hợp đồng độ mới:** giá hiển thị được phép trễ tối đa bao lâu trong điều kiện vận hành đã nêu; đường chốt đơn phải xác nhận giá ở nguồn nào. Ghi rõ hành vi khi cache hoặc database lỗi.
3. **Thiết kế cache key:** dùng `productById:{id}` hoặc khóa chứa tenant khi dữ liệu tách theo tenant. Không dùng key chung cho các giá trị chịu quyền truy cập hay ngữ cảnh khác nhau. Xác định serialization và cách thay đổi schema của entry.
4. **Chọn TTL và giới hạn dung lượng:** xuất phát từ mức chấp nhận dữ liệu cũ, tần suất thay đổi và tải database. Với nhiều key, thêm jitter cho TTL để tránh hết hạn đồng loạt; theo dõi hiệu quả eviction và bộ nhớ.
5. **Đồng bộ theo commit:** sau khi database cập nhật thành công, xóa hoặc làm mới key liên quan. Nếu có nhiều đường ghi, cân nhắc sự kiện CDC/outbox; thiết kế retry và xử lý trùng thông báo.
6. **Giải quyết race và thứ tự:** với key có rủi ro cao, kèm version tăng theo mỗi lần cập nhật. Khi nạp lại cache, tránh cho một request cũ ghi đè phiên bản mới. Nếu yêu cầu nhất quán mạnh, chuyển quyết định nghiệp vụ sang thao tác có bảo đảm ở nguồn hoặc dùng cơ chế phối hợp mạnh hơn.
7. **Chống stampede mà không che giấu dữ liệu cũ:** gộp lượt tải cùng key, cân nhắc refresh trước hạn hay dùng giá trị stale có kiểm soát; không bật stale-while-revalidate cho dữ liệu không cho phép cũ.
8. **Thử lỗi có chủ đích:** tạm ngắt Redis, gây chậm đường đọc database, làm lỗi consumer, chạy cập nhật và đọc song song. Kiểm tra hệ thống phục hồi về đúng phiên bản và có số liệu quan sát để phát hiện sai lệch.

### Khi nào nên dùng phiên bản?

Giả sử bản ghi có `version` tăng từ 1 lên 2 sau mỗi lần ghi. Việc lưu `{value, version}` vào cache cho phép phát hiện một nỗ lực ghi lùi phiên bản. Tuy vậy, một entry phiên bản 1 vẫn có thể được nạp vào cache **khi cache đang trống** nếu đường đọc chưa biết database đã lên phiên bản 2. Muốn ngăn điều đó, cần một mốc phiên bản đáng tin cậy hoặc một quy trình ghi có điều kiện được phối hợp nguyên tử với tín hiệu invalidation. Phiên bản là công cụ xây dựng bảo đảm, không phải bảo đảm tự động chỉ bằng cách thêm trường `version`.

Khi yêu cầu chỉ là **read-your-writes** (người vừa cập nhật phải đọc thấy thay đổi của mình), một lựa chọn có thể là đọc trực tiếp nguồn ở lượt đọc ngay sau ghi hoặc dùng cơ chế phiên bản tối thiểu theo phiên người dùng. Cần kiểm tra cách xử lý khi lượt đọc đi tới database replica đang trễ.

## 6. Đo cái gì để biết cache đồng bộ đủ tốt?

Chỉ số **cache hit ratio** cao chưa nói lên rằng dữ liệu đang đúng. Một cache giữ dữ liệu cũ rất lâu thậm chí có thể có hit ratio tuyệt vời. Nên quan sát ít nhất hai nhóm chỉ số:

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Hiệu năng | Hit/miss ratio, p95/p99 latency, số truy vấn nguồn trên giây | Cache có thực sự giảm độ trễ và tải nguồn? |
| Dung lượng | Entry count, dung lượng bộ nhớ, eviction rate | Cache có giữ được dữ liệu hữu ích trong giới hạn tài nguyên? |
| Đồng bộ | Độ trễ từ lúc commit đến lúc invalidation hoàn thành | Cửa sổ dữ liệu cũ do cơ chế thông báo kéo dài bao lâu? |
| Độ mới | Tỷ lệ giá trị cache lệch nguồn trong mẫu đối soát, tuổi phiên bản khi đọc | Người đọc có nhận dữ liệu còn hợp lệ không? |
| Độ tin cậy | Số invalidation lỗi/retry, tuổi sự kiện outbox chưa xử lý | Có nguy cơ bỏ sót cập nhật hay không? |
| Ổn định tải | Số lượt nạp lại đồng thời theo key, tỷ lệ timeout khi nhiều key hết hạn | Có xảy ra cache stampede hay không? |

Phân biệt **tuổi entry** (`now - thời_điểm_nạp_cache`) với **tuổi dữ liệu cũ thực tế** (`now - thời_điểm_nguồn_thay_đổi` khi cache chưa phản ánh cập nhật). Tuổi entry đo được từ cache nhưng không trực tiếp xác nhận độ mới. Muốn đo sai lệch cần đối soát có lấy mẫu với nguồn, theo dõi version, hoặc liên kết thời gian commit và thời gian invalidation; phải cân nhắc chi phí phát sinh khi đo.

Một kịch bản kiểm thử cạnh tranh quan trọng:

1. Cho request R cache miss, đọc `version=1` rồi cố ý dừng ngay trước thao tác ghi cache.
2. Cho request W commit `version=2` và hoàn tất invalidation.
3. Cho R tiếp tục ghi giá trị cũ; gửi request đọc mới.
4. Xác minh hành vi đúng với hợp đồng: hệ thống có thể tạm đọc cũ hay phải ngăn ghi lùi phiên bản? Sau khoảng phục hồi được thiết kế, cache phải hội tụ về giá trị hợp lệ.

Bài test này phát hiện lỗi mà luồng tuần tự “update → evict → get” thường bỏ qua.

## 7. Những ngộ nhận cần tránh

- **“TTL giải quyết đồng bộ.”** TTL giới hạn tuổi thọ một bản sao theo chính sách hết hạn; dữ liệu có thể cũ trước lúc hết hạn, và lần nạp lại cũng có thể nhận dữ liệu đã cũ.
- **“Xóa cache sau commit là an toàn tuyệt đối.”** Vẫn có cửa sổ trễ, lỗi xóa key và race giữa cache miss với invalidation.
- **“Dùng Redis phân tán là các dữ liệu đã nhất quán.”** Redis giúp chia sẻ một không gian key; nó không biến thao tác ghi database và ghi/xóa cache thành một transaction duy nhất.
- **“Cache hit càng cao càng tốt.”** Hit cao vô nghĩa nếu dữ liệu cũ gây quyết định sai hoặc cần giữ bộ nhớ quá lớn.
- **“Spring Cache tự quyết định độ mới.”** Spring Cache là abstraction cho thao tác cache; TTL, eviction, đồng bộ giữa instance và giao dịch phải được thiết kế cùng provider và luồng nghiệp vụ.

## 8. Tự kiểm tra

**Câu 1.** Tại sao `UPDATE database` rồi `DEL cache` vẫn có thể khiến cache chứa giá trị cũ?

*Gợi ý trả lời:* Một request cache miss có thể đọc bản cũ trước khi update commit, nhưng chỉ ghi bản cũ vào cache sau khi lệnh `DEL` hoàn thành. Ngoài ra `DEL` có thể thất bại sau khi database đã commit.

**Câu 2.** Khi nào TTL 60 giây là phương án phù hợp?

*Gợi ý trả lời:* Khi nghiệp vụ chấp nhận khoảng dữ liệu cũ tương ứng trong các giả thiết đã xác định, nguồn chịu được tải do miss và hệ thống có cơ chế hồi phục khi nạp thất bại. TTL cần được đánh giá cùng cách nạp, gia hạn và mức độ trễ của nguồn đọc.

**Câu 3.** Nếu chuyển từ Caffeine sang Redis dùng chung, vấn đề đồng bộ nào được giảm, vấn đề nào còn lại?

*Gợi ý trả lời:* Giảm nhu cầu xóa cùng một key riêng rẽ trên nhiều instance API. Vẫn còn transaction tách biệt giữa database và Redis, race đọc/ghi, mất invalidation, thứ tự sự kiện và độ mới của dữ liệu được nạp.

## Kết luận

Cache tăng tốc bằng cách giữ một bản sao gần nơi đọc hơn; mỗi bản sao làm xuất hiện câu hỏi **khi nguồn thay đổi, ai cập nhật bản sao, theo thứ tự nào và nếu một bước thất bại thì sao?** Đó chính là bài toán đồng bộ dữ liệu. Thiết kế tốt bắt đầu từ giới hạn dữ liệu cũ mà nghiệp vụ chấp nhận, sau đó chọn cơ chế phù hợp (TTL, invalidation, versioning, sự kiện), kiểm soát cạnh tranh và đo cả hiệu năng lẫn độ đúng của thông tin trả về.
