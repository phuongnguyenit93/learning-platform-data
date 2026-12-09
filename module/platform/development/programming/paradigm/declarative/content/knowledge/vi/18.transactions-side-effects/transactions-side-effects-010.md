# Bộ nhớ đệm với dữ liệu thay đổi và điều kiện vô hiệu hóa

Bộ nhớ đệm (*cache*) giữ một bản sao dữ liệu hoặc kết quả tính toán để phục vụ lần đọc tiếp theo nhanh hơn. Cache có thể giảm độ trễ, tải database và chi phí gọi dịch vụ ngoài. Nhưng dữ liệu nguồn có thể thay đổi trong khi bản sao đang được giữ. Nếu cache tiếp tục trả giá trị cũ sau khi dữ liệu đã cập nhật, hệ thống có thể hiển thị sai trạng thái, áp dụng quyết định dựa trên thông tin lỗi thời hoặc vi phạm quy tắc nghiệp vụ.

Vì vậy, thiết kế cache không chỉ là chọn nơi lưu và thời gian sống. Ta cần mô tả **dữ liệu nào được cache, mức độ mới nào được chấp nhận, thay đổi nào làm bản sao mất hiệu lực và cách các tiến trình phối hợp khi cập nhật**. Điều kiện vô hiệu hóa (*invalidation condition*) là một phần của hợp đồng dữ liệu: khi điều kiện xảy ra, cache phải bỏ, thay thế hoặc đánh dấu bản sao cũ để lần đọc tiếp theo không sử dụng nó ngoài chính sách đã định.

Trong lập trình khai báo, có thể mô tả cache key, thời hạn, chính sách làm mới và sự kiện invalidation bằng cấu hình hoặc annotation. Cache engine thực hiện lưu, tra cứu, hết hạn và xóa; ứng dụng chịu trách nhiệm xác định ngữ nghĩa nhất quán phù hợp với dữ liệu nghiệp vụ.

## 1. Cache lưu bản sao của một nguồn dữ liệu

Giả sử một dịch vụ đọc hồ sơ khách hàng từ database. Một request có thể:

1. Tìm hồ sơ theo `customerId`.
2. Nếu có trong cache, trả về bản sao.
3. Nếu chưa có, đọc database.
4. Lưu kết quả vào cache.
5. Trả dữ liệu cho caller.

Luồng này thường được gọi là *cache-aside* hoặc *lazy loading*:

```mermaid
flowchart TD
    A[Request đọc customer] --> B{Cache có key?}
    B -->|Có| C[Trả cached value]
    B -->|Không| D[Đọc database]
    D --> E[Lưu vào cache]
    E --> F[Trả dữ liệu]
```

Cache chứa một bản sao của dữ liệu database. Khi khách hàng đổi tên hoặc địa chỉ, bản sao trong cache có thể vẫn chứa giá trị cũ. Nếu không có quy tắc invalidation, lần đọc tiếp theo có thể trả dữ liệu không còn đúng.

### 1.1. Cache không phải nguồn sự thật

Trong đa số ứng dụng, database hoặc dịch vụ sở hữu dữ liệu là *source of truth*. Cache là bản sao có thể tái tạo từ nguồn đó. Khi cache mất dữ liệu, ứng dụng có thể tải lại; khi cache sai, cần có cách bỏ hoặc làm mới bản sao.

Không nên để dữ liệu cache trở thành nguồn sự thật ngoài ý muốn. Nếu một giá trị chỉ tồn tại trong cache và không có cơ chế phục hồi, cache thực tế đã trở thành kho lưu trữ chính và cần được thiết kế với yêu cầu durability tương ứng.

### 1.2. Cache dữ liệu và cache kết quả tính toán

Cache có thể lưu:

- Bản ghi hoặc DTO đọc từ database.
- Kết quả truy vấn tổng hợp.
- Kết quả tính toán đắt đỏ.
- Response HTTP hoặc fragment giao diện.
- Metadata, cấu hình hoặc quyền truy cập đã tính.
- Kết quả gọi dịch vụ ngoài.

Với kết quả tính toán, invalidation phải xem xét tất cả dữ liệu nguồn tham gia phép tính. Nếu một báo cáo tổng hợp doanh thu phụ thuộc vào đơn hàng, hoàn tiền và tỷ giá, thay đổi bất kỳ nguồn nào cũng có thể làm kết quả cũ mất hiệu lực.

## 2. Hợp đồng freshness: dữ liệu cũ được chấp nhận đến mức nào?

Trước khi chọn TTL hoặc cache technology, hãy xác định mức độ mới mà caller cần. Không phải dữ liệu nào cũng cần mới tuyệt đối; cũng không phải dữ liệu nào có thể chấp nhận stale.

| Loại dữ liệu | Mức freshness thường phù hợp | Rủi ro khi stale |
|---|---|---|
| Ảnh đại diện, nội dung công khai ít đổi | Có thể chấp nhận stale trong vài phút hoặc lâu hơn | Hiển thị nội dung cũ |
| Danh mục sản phẩm và mô tả | Tùy nghiệp vụ, có thể dùng TTL hoặc event invalidation | Giá hoặc thông tin hiển thị chậm cập nhật |
| Tồn kho và chỗ còn trống | Cần freshness cao tại bước xác nhận | Bán vượt số lượng hoặc đặt trùng |
| Số dư và trạng thái thanh toán | Đọc có thẩm quyền khi quyết định ghi/thu tiền | Quyết định tài chính sai |
| Quyền truy cập và membership | Cần invalidation nhanh, có thể kiểm tra lại khi thao tác nhạy cảm | Quyền đã thu hồi vẫn được chấp nhận |
| Báo cáo tổng hợp | Có thể chấp nhận dữ liệu trễ nếu hiển thị thời điểm cập nhật | Người đọc hiểu nhầm kỳ dữ liệu |

Hợp đồng freshness nên nói rõ:

- Caller có thể nhận dữ liệu cũ tối đa bao lâu?
- Có cần đọc sau ghi thấy ngay thay đổi của chính caller (*read-your-writes*) không?
- Có yêu cầu mọi request nhìn cùng một phiên bản không?
- Với thao tác quan trọng, có bước xác nhận lại từ nguồn chính không?
- Khi cache không khả dụng, hệ thống đọc database, trả lỗi hay dùng bản stale cuối cùng?

Định nghĩa freshness theo nghiệp vụ giúp chọn chiến lược. TTL 30 giây có thể hợp lý với danh mục, nhưng không đủ để bảo vệ việc trừ tồn kho hoặc kiểm tra quyền thu hồi.

## 3. Cache key: xác định chính xác dữ liệu nào đang được giữ

Cache key là định danh của một giá trị. Key phải chứa mọi yếu tố làm thay đổi kết quả được cache.

Ví dụ kết quả tìm kiếm sản phẩm phụ thuộc:

- Tenant hoặc vùng dữ liệu.
- Từ khóa tìm kiếm.
- Bộ lọc danh mục và trạng thái.
- Ngôn ngữ.
- Trang và kích thước trang.
- Vai trò hoặc phạm vi nhìn thấy nếu kết quả bị lọc theo quyền.

Một key có thể được mô hình hóa:

\[
K = f(tenant, query, filters, locale, page, visibilityScope)
\]

Nếu bỏ `tenant` khỏi key, hai tenant có thể dùng chung cache entry và làm rò rỉ dữ liệu. Nếu bỏ `locale`, người dùng có thể nhận kết quả đã định dạng theo ngôn ngữ khác. Nếu bỏ phạm vi quyền, kết quả đã lọc cho admin có thể bị trả cho người dùng thường.

### 3.1. Key phải ổn định và chuẩn hóa

Các input tương đương nên tạo key tương đương theo hợp đồng. Ví dụ, nếu từ khóa tìm kiếm không phân biệt hoa thường, có thể chuẩn hóa bằng trim và lowercase trước khi tạo key. Nhưng chỉ chuẩn hóa khi nghiệp vụ thực sự coi các dạng đó là tương đương.

Không nên dùng `toString()` mặc định của object phức tạp làm key vì biểu diễn có thể không ổn định hoặc chứa trường không cần thiết. Hãy tạo key có cấu trúc, serialization xác định hoặc hash từ các trường đã chuẩn hóa.

### 3.2. Tránh key quá dài hoặc chứa dữ liệu nhạy cảm

Key có thể được hash từ tham số chuẩn hóa để giảm kích thước. Không đưa mật khẩu, access token hoặc dữ liệu cá nhân nhạy cảm trực tiếp vào key. Key thường xuất hiện trong metric, log hoặc công cụ quản trị cache.

### 3.3. Cache key và phiên bản schema

Nếu cấu trúc dữ liệu cache thay đổi sau khi deploy, một entry cũ có thể không còn tương thích với code mới. Có thể thêm namespace/version vào key:

```text
customer-profile:v3:tenant-42:customer-1008
```

Đổi version giúp code mới không đọc nhầm entry cũ. Đây là một cách *cache namespace versioning*; các entry cũ sẽ hết hạn hoặc được dọn theo chính sách TTL/eviction.

## 4. Các chiến lược ghi và cập nhật cache

Có nhiều cách phối hợp giữa database và cache. Mỗi cách tạo ra thứ tự cập nhật và failure mode khác nhau.

| Chiến lược | Luồng ghi | Đặc điểm |
|---|---|---|
| Cache-aside | Ghi database; xóa cache; lần đọc sau nạp lại | Phổ biến, dễ triển khai; có race giữa ghi và nạp lại |
| Read-through | Ứng dụng đọc cache; cache loader tự tải nguồn khi miss | Loader tập trung trong cache layer |
| Write-through | Ghi qua cache; cache cập nhật nguồn và entry theo hợp đồng | Giữ luồng ghi tập trung; phụ thuộc cache provider |
| Write-behind/write-back | Ghi cache trước, ghi nguồn sau bất đồng bộ | Nhanh nhưng tăng rủi ro mất dữ liệu và cần queue bền vững |
| Write-around | Ghi trực tiếp nguồn, không đưa ngay vào cache | Tránh cache dữ liệu ít được đọc lại; lần đọc sau miss |

### 4.1. Cache-aside với invalidation sau ghi

Một mẫu phổ biến:

1. Ghi thay đổi vào database và commit.
2. Xóa cache key liên quan.
3. Request đọc tiếp theo thấy miss và nạp phiên bản mới.

```java
public Customer updateCustomer(long id, UpdateCustomer command) {
    Customer updated = repository.update(id, command);
    cache.evict(customerKey(id));
    return updated;
}
```

Đoạn code chỉ minh họa ý tưởng. Trong ứng dụng thực tế, phải bảo đảm việc xóa cache xảy ra sau commit. Nếu xóa trước khi transaction commit rồi transaction rollback, request khác có thể tải dữ liệu cũ và lưu lại trong cache. Nếu xóa sau commit nhưng process chết trước khi xóa, cache cũ có thể tồn tại; cần outbox hoặc một cơ chế retry nếu invalidation phải bền vững.

### 4.2. Write-through

Với write-through, caller ghi qua cache abstraction và cache chịu trách nhiệm cập nhật nguồn cùng entry. Cách này có thể làm luồng ghi rõ hơn, nhưng phải kiểm tra semantics của provider: việc ghi database và cache có thực sự nguyên tử không? Nếu không, vẫn có trạng thái một bên thành công, một bên thất bại.

Tên gọi write-through không tự bảo đảm transaction phân tán giữa database và cache. Cần đọc hợp đồng của sản phẩm cụ thể và kiểm thử lỗi ở từng điểm.

### 4.3. Write-behind

Write-behind ghi vào cache trước rồi đẩy cập nhật nguồn xuống sau. Nó có thể tăng throughput khi gom nhiều lần ghi, nhưng dữ liệu chưa được persist có thể mất nếu cache node hoặc queue gặp sự cố. Chiến lược này chỉ phù hợp khi có cơ chế durability, retry, ordering, deduplication và đối soát đủ mạnh, đồng thời nghiệp vụ chấp nhận độ trễ ghi nguồn.

Với số dư, quyền truy cập hoặc dữ liệu quan trọng, không nên chọn write-behind chỉ vì hiệu năng nếu chưa chứng minh được hợp đồng mất dữ liệu và phục hồi.

## 5. Invalidation condition: khi nào một entry mất hiệu lực?

Điều kiện invalidation mô tả sự kiện hoặc thay đổi làm cache entry không còn đại diện cho dữ liệu nguồn.

Các điều kiện thường gặp:

- Bản ghi được cập nhật hoặc xóa.
- Một bản ghi mới được thêm làm thay đổi kết quả truy vấn tổng hợp.
- Quan hệ giữa các bản ghi thay đổi.
- Quyền truy cập, vai trò hoặc membership thay đổi.
- Cấu hình hoặc policy được cập nhật.
- Một dependency của kết quả tính toán thay đổi.
- Phiên bản schema hoặc thuật toán tính toán thay đổi.
- Entry vượt TTL hoặc bị eviction theo áp lực bộ nhớ.
- Một event từ nguồn khác thông báo dữ liệu đã thay đổi.

### 5.1. Invalidate theo entity

Nếu cache key là `customer:{id}`, cập nhật một khách hàng có thể xóa đúng key đó. Đây là invalidation có phạm vi hẹp và thường dễ kiểm soát.

### 5.2. Invalidate theo query hoặc collection

Một trang danh sách sản phẩm phụ thuộc nhiều bản ghi. Khi một sản phẩm được thêm hoặc chuyển danh mục, nhiều cache entry có thể bị ảnh hưởng:

- Trang danh sách của danh mục cũ.
- Trang danh sách của danh mục mới.
- Kết quả tìm kiếm có chứa sản phẩm.
- Bộ đếm tổng số sản phẩm.
- Các bộ lọc tổng hợp.

Không thể chỉ xóa `product:{id}` nếu các query cache vẫn chứa kết quả cũ. Có thể dùng tag/index theo nhóm, version cho collection, event invalidation hoặc TTL ngắn phù hợp với freshness contract.

### 5.3. Invalidate theo dependency graph

Một kết quả tổng hợp có thể phụ thuộc nhiều nguồn. Ví dụ `customer-dashboard:{id}` phụ thuộc hồ sơ, đơn hàng, điểm thưởng và quyền xem. Có thể mô hình hóa:

```mermaid
flowchart TD
    A[Customer profile] --> E[Customer dashboard cache]
    B[Orders] --> E
    C[Reward balance] --> E
    D[Access policy] --> E
```

Khi bất kỳ nguồn nào thay đổi, dashboard cache cần được xóa hoặc version mới hóa. Dependency graph giúp tránh quên một nguồn làm kết quả stale.

## 6. TTL và expiration

TTL (*time to live*) giới hạn thời gian một entry được coi là còn hiệu lực kể từ lúc được tạo hoặc làm mới, tùy semantics của cache.

TTL có ích khi:

- Không thể nhận event invalidation từ mọi nguồn ghi.
- Dữ liệu thay đổi nhưng mức stale ngắn được chấp nhận.
- Cần giới hạn thời gian tồn tại của dữ liệu nhạy cảm trong cache.
- Muốn tránh entry không bao giờ được làm mới.

TTL không thay thế invalidation chính xác cho dữ liệu quan trọng. Nếu quyền truy cập bị thu hồi nhưng TTL là 30 phút, hệ thống có thể tiếp tục dùng quyền cũ trong 30 phút trừ khi có cơ chế invalidation tức thời hoặc kiểm tra nguồn có thẩm quyền khi quyết định.

### 6.1. TTL cố định và sliding expiration

- **TTL cố định:** hết hạn sau một khoảng thời gian tính từ lúc tạo hoặc refresh.
- **Sliding expiration:** mỗi lần truy cập có thể kéo dài thời hạn entry.

Sliding expiration giúp giữ dữ liệu được truy cập thường xuyên, nhưng entry có thể tồn tại rất lâu nếu luôn có traffic. Nó không phù hợp nếu cần giới hạn tuổi tối đa của dữ liệu; có thể kết hợp absolute expiration và sliding expiration.

### 6.2. Jitter để tránh hết hạn đồng loạt

Nếu hàng triệu key cùng được cache với TTL đúng 10 phút, chúng có thể hết hạn gần cùng lúc và tạo tải lớn lên database. Có thể thêm jitter ngẫu nhiên trong một khoảng nhỏ vào TTL để phân tán thời điểm hết hạn.

Jitter là một phần của chính sách vận hành. Nếu thời gian hết hạn được dùng cho quyết định bảo mật hoặc tuân thủ, không nên làm lệch deadline bắt buộc chỉ để tối ưu tải.

### 6.3. TTL theo loại dữ liệu

Không nên áp dụng một TTL chung cho mọi cache. Hồ sơ công khai, tỷ giá, tồn kho, quyền và báo cáo có yêu cầu freshness khác nhau. Hãy nhóm cache theo semantics và cấu hình TTL riêng, kèm giải thích lý do.

## 7. Invalidation sau commit và transactional outbox

Một lỗi phổ biến là xóa cache trước khi transaction database commit:

1. Request A xóa cache.
2. Request B đọc cache miss và tải dữ liệu cũ từ database vì A chưa commit.
3. B lưu dữ liệu cũ trở lại cache.
4. A commit dữ liệu mới.
5. Cache tiếp tục chứa bản cũ.

Đây là race condition giữa invalidation và read-through. Xóa cache sau commit giảm nguy cơ này, nhưng nếu process chết sau commit trước khi xóa, invalidation vẫn có thể bị mất.

### 7.1. Ghi event invalidation trong cùng transaction

Có thể ghi một outbox event cùng transaction với dữ liệu nguồn:

```sql
BEGIN;

UPDATE customer
SET display_name = :name
WHERE customer_id = :id;

INSERT INTO outbox(event_id, event_type, aggregate_id, payload)
VALUES (:event_id, 'CustomerUpdated', :id, :payload);

COMMIT;
```

Publisher nền đọc outbox và gửi event `CustomerUpdated`. Consumer nhận event rồi xóa các cache key liên quan. Nếu process chết sau commit, event vẫn nằm trong outbox để publisher gửi lại.

### 7.2. Event có thể bị gửi lặp hoặc sai thứ tự

Outbox thường cung cấp delivery ít nhất một lần. Consumer phải idempotent; xóa cùng một key nhiều lần thường an toàn, nhưng áp dụng event cập nhật theo payload có thể cần kiểm tra version.

Nếu event version 12 đến trước version 11, consumer không nên ghi đè cache bằng dữ liệu cũ. Có thể lưu version trong cache entry và chỉ chấp nhận phiên bản mới hơn, hoặc dùng invalidation-only event để xóa entry rồi đọc lại source of truth.

## 8. Race condition khi đọc và ghi cache

Ngay cả khi xóa cache sau commit, vẫn có race:

1. Reader A bắt đầu đọc database và nhận snapshot cũ.
2. Writer B cập nhật database và commit.
3. Writer B xóa cache.
4. Reader A ghi snapshot cũ vào cache sau khi cache đã bị xóa.

Kết quả là cache lại stale sau invalidation. Đây là lý do invalidation và cache fill cần có cơ chế phối hợp nếu yêu cầu freshness nghiêm ngặt.

### 8.1. Versioned cache entry

Một cách là gắn version hoặc revision với dữ liệu nguồn. Reader chỉ được ghi cache nếu version mà nó đọc vẫn là version hiện hành.

```text
cache entry:
  key = customer:42
  version = 18
  value = {...}
```

Khi writer cập nhật, version tăng lên 19. Nếu reader cũ cố ghi version 18 sau đó, cache layer có thể từ chối vì version 18 thấp hơn version hiện hành.

Version phải được cấp phát đơn điệu và được kiểm tra nguyên tử. Nếu version marker và cache value nằm ở hai nơi không đồng bộ, bản thân cơ chế version cũng có thể gặp race.

### 8.2. Delete-then-fill và tombstone

Khi xóa cache key, một marker/tombstone có thể được giữ tạm thời để biểu thị version tối thiểu đã biết. Reader có dữ liệu cũ hơn marker không được phép tái tạo entry. Tombstone cần TTL và chính sách dọn dẹp; nếu xóa marker quá sớm, race có thể quay lại.

### 8.3. Read-your-writes

Sau khi caller cập nhật dữ liệu, họ thường mong lần đọc kế tiếp thấy thay đổi của chính mình. Có thể trả object vừa commit trực tiếp, cập nhật cache với version mới hoặc bypass cache trong một khoảng ngắn. Cách chọn phụ thuộc yêu cầu và topology cache.

## 9. Cache stampede và tải dồn khi hết hạn

Nếu một key phổ biến hết hạn, nhiều request đồng thời có thể cùng cache miss và cùng tải database. Đây là *cache stampede* hoặc *thundering herd*.

Các biện pháp thường dùng:

- **Single-flight/request coalescing:** chỉ một request tải dữ liệu cho một key; các request khác chờ cùng kết quả.
- **Distributed lock:** một tiến trình được chọn làm loader khi cache dùng chung giữa nhiều instance.
- **Refresh ahead:** làm mới trước thời điểm hết hạn.
- **Stale-while-revalidate:** trả bản stale trong giới hạn cho phép trong khi một request làm mới nền.
- **TTL jitter:** phân tán thời điểm hết hạn.
- **Backoff và giới hạn concurrency:** tránh dồn tải vào nguồn khi nó đang suy giảm.

### 9.1. Single-flight trong một tiến trình

Một map chứa future đang tải có thể giúp các request trong cùng JVM chia sẻ một lần nạp. Nhưng cơ chế này không phối hợp giữa nhiều pod. Khi cache phân tán hoặc nhiều instance cùng dùng database, cần cơ chế phối hợp ở phạm vi rộng hơn hoặc chấp nhận nhiều loader với giới hạn tải.

### 9.2. Stale-while-revalidate có điều kiện

Chỉ dùng stale response nếu freshness contract cho phép. Với dữ liệu quyền truy cập, số dư hoặc tồn kho dùng để xác nhận giao dịch, trả stale trong lúc refresh có thể nguy hiểm. Với nội dung công khai hoặc dashboard không mang tính quyết định, stale trong vài giây có thể là đánh đổi chấp nhận được.

## 10. Cache negative result và dữ liệu không tồn tại

Cache không chỉ lưu kết quả tìm thấy. Có thể cache cả kết quả “không tồn tại” (*negative caching*) để tránh truy vấn lặp cho một ID không có bản ghi.

Ví dụ `customer:999` trả về not found. Nếu không cache, bot hoặc client có thể lặp request và liên tục truy vấn database.

Negative cache cần TTL ngắn hoặc invalidation khi bản ghi mới được tạo. Nếu giữ `NOT_FOUND` quá lâu, khách hàng vừa đăng ký có thể tiếp tục bị hệ thống báo không tồn tại.

Phân biệt rõ:

- Không có dữ liệu.
- Nguồn dữ liệu tạm thời không khả dụng.
- Caller không có quyền xem dữ liệu.
- Kết quả chưa được tải hoặc cache miss.

Không cache lỗi tạm thời như thể đó là kết quả “không tồn tại” nếu điều đó làm che giấu sự cố nguồn.

## 11. Invalidation theo tag, namespace và version

Khi một thay đổi ảnh hưởng nhiều cache key, xóa từng key có thể tốn kém hoặc không biết hết tập key.

### 11.1. Tag-based invalidation

Một cache entry có thể gắn tag như `category:books`, `tenant:42` hoặc `customer:42`. Khi danh mục thay đổi, hệ thống xóa hoặc đánh dấu hết hiệu lực các entry có tag tương ứng.

Cache provider không phải lúc nào cũng hỗ trợ tag native. Có thể phải duy trì index key-to-tag; index này cũng cần được cập nhật và dọn đồng bộ. Nếu không, invalidation tag có thể bỏ sót entry.

### 11.2. Namespace versioning

Thay vì xóa hàng loạt key, lưu một version cho namespace:

```text
catalog:version = 27
catalog:v27:category:books:page:1
```

Khi catalog thay đổi, tăng version lên 28. Key mới dùng namespace mới nên không đọc lại entry thuộc version 27. Cách này làm invalidation nhanh, nhưng entry cũ vẫn chiếm bộ nhớ đến khi TTL/eviction dọn chúng.

### 11.3. Versioning theo entity

Một entity có thể có `revision` tăng sau mỗi lần cập nhật. Cache key chứa revision hoặc entry mang revision. Caller có thể xác định bản cache có phù hợp với version đã biết không.

Versioning hữu ích khi nhiều request cần so sánh freshness, nhưng làm tăng chi phí quản lý version và có thể tạo thêm key cũ. Cần có chính sách dọn dẹp và xử lý version khi import/restore dữ liệu.

## 12. Local cache và distributed cache

Cache có thể nằm trong bộ nhớ của từng process hoặc ở một hệ thống dùng chung.

| Thuộc tính | Local/in-process cache | Distributed cache |
|---|---|---|
| Độ trễ | Rất thấp, không qua network | Cao hơn do network và serialization |
| Chia sẻ giữa instance | Không tự chia sẻ | Có thể dùng chung |
| Invalidation | Phải thông báo tới từng instance nếu cần đồng bộ | Có thể xóa entry dùng chung, nhưng replica/client cache vẫn cần xem xét |
| Dung lượng | Giới hạn theo heap/process | Có thể mở rộng riêng |
| Failure mode | Mất khi process restart | Phụ thuộc cluster, network, persistence và eviction |
| Consistency | Dễ lệch giữa các instance | Cần hiểu replication, failover và client-side cache |

### 12.1. Hai tầng cache

Một ứng dụng có thể dùng L1 local cache và L2 distributed cache. Khi ghi dữ liệu, cần invalidation cả hai tầng hoặc có version/event để tránh L1 giữ bản cũ sau khi L2 đã được cập nhật.

Nếu mỗi instance tự giữ L1 mà không có broadcast invalidation, TTL là một giới hạn stale tối đa gần đúng theo chính sách. Đối với dữ liệu nhạy cảm, có thể bỏ L1 hoặc bypass cache ở đường quyết định quan trọng.

### 12.2. Eviction không đồng nghĩa invalidation nghiệp vụ

Eviction loại entry vì giới hạn bộ nhớ hoặc chính sách thay thế như LRU/LFU. Invalidation loại entry vì dữ liệu nguồn đã thay đổi hoặc không còn hợp lệ. Cả hai đều có thể khiến cache miss, nhưng nguyên nhân và yêu cầu correctness khác nhau.

Eviction bất ngờ thường chỉ làm tăng tải đọc; invalidation bị bỏ sót có thể làm dữ liệu sai được sử dụng. Không nên xem việc cache tự evict cuối cùng là chiến lược invalidation đủ mạnh nếu freshness contract ngắn hơn TTL hoặc entry có thể tồn tại lâu.

## 13. Cache và quyền truy cập: dữ liệu cũ có thể là lỗ hổng

Nếu kết quả được cache theo `userId` nhưng quyền truy cập còn phụ thuộc tenant, role, resource ownership hoặc policy version, key có thể thiếu ngữ cảnh. Một response đã được tạo cho người có quyền cao có thể bị trả cho người khác nếu key không phân biệt phạm vi.

Các quy tắc cần kiểm tra:

- Key có bao gồm tenant và visibility scope không?
- Khi role hoặc membership bị thu hồi, cache nào phải bị invalidated?
- Có cần kiểm tra authorization lại trước khi trả cache không?
- Cache response có chứa dữ liệu riêng tư hoặc field bị che theo quyền không?
- Có thể cache dữ liệu dùng chung rồi lọc quyền sau khi lấy không?

Với thao tác nhạy cảm, cache không nên trở thành nguồn quyết định quyền duy nhất. Có thể cache policy trong thời gian ngắn nhưng cần invalidation nhanh hoặc kiểm tra lại nguồn có thẩm quyền khi thực hiện hành động.

## 14. HTTP caching và validator

HTTP có các cơ chế cache ở browser, proxy và CDN. Một số header thường gặp:

- `Cache-Control: max-age=...` xác định thời gian response có thể được dùng fresh.
- `ETag` cung cấp validator đại diện cho phiên bản nội dung.
- `Last-Modified` cho biết thời điểm nội dung được sửa.
- `If-None-Match` và `If-Modified-Since` cho phép client hỏi liệu representation có thay đổi không.
- `Vary` cho biết header request nào ảnh hưởng representation và cần tham gia phân biệt cache key.

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: "product-list-v18"
Vary: Accept-Language
Content-Type: application/json
```

Client có thể gửi `If-None-Match` ở request sau. Nếu representation chưa thay đổi, server trả `304 Not Modified`; client dùng bản đã cache.

### 14.1. Private và public cache

Response chứa dữ liệu riêng theo người dùng cần policy phù hợp, thường là `private` hoặc `no-store` tùy yêu cầu. Không đặt `public` cho response có dữ liệu cá nhân hoặc nội dung phụ thuộc quyền nếu CDN có thể chia sẻ giữa người dùng.

### 14.2. Vary là một phần của cache key

Nếu nội dung thay đổi theo `Accept-Language` nhưng response không có `Vary: Accept-Language` ở nơi cần thiết, cache trung gian có thể trả nhầm ngôn ngữ. Tương tự, mọi header hoặc ngữ cảnh ảnh hưởng representation phải được tính vào cache key hoặc được bảo vệ bằng policy phù hợp.

## 15. Spring Cache: khai báo cache và invalidation bằng annotation

Spring Cache abstraction cho phép mô tả cache behavior bằng annotation, còn cache provider thực hiện lưu trữ.

```java
@Service
public class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "customers", key = "#customerId")
    public CustomerView findCustomer(long customerId) {
        return repository.findViewById(customerId)
            .orElseThrow(() -> new CustomerNotFoundException(customerId));
    }

    @CacheEvict(cacheNames = "customers", key = "#customerId")
    public void updateCustomer(long customerId, UpdateCustomer command) {
        repository.update(customerId, command);
    }
}
```

`@Cacheable` có thể trả kết quả từ cache nếu key đã có. `@CacheEvict` xóa entry sau khi phương thức thực thi theo semantics cấu hình. Ví dụ rút gọn này chưa thể hiện rõ commit database; với transaction, cần bảo đảm invalidation xảy ra sau commit nếu yêu cầu không được xóa trước khi dữ liệu nguồn bền vững.

### 15.1. beforeInvocation

`@CacheEvict` có thuộc tính `beforeInvocation`. Khi đặt true, eviction xảy ra trước khi method được gọi; nếu method thất bại, cache vẫn đã bị xóa. Mặc định, eviction diễn ra sau khi method thực thi thành công theo cơ chế interceptor. Tuy nhiên, “method return” chưa chắc đồng nghĩa transaction database đã commit nếu transaction interceptor và cache interceptor có thứ tự khác nhau.

Với dữ liệu cần invalidation sau commit, nên kiểm tra thứ tự advisor/interceptor và cân nhắc transaction event `AFTER_COMMIT` hoặc outbox. Không dựa vào thứ tự annotation trên source để suy luận chắc chắn thứ tự interceptor.

### 15.2. Self-invocation và proxy

Spring Cache thường dựa vào proxy. Một method gọi method `@Cacheable` khác trong cùng instance có thể bỏ qua proxy và không áp dụng cache. Tương tự, gọi trực tiếp object bằng `new` không đi qua cache interceptor. Hãy kiểm thử qua bean được container quản lý hoặc tách cache boundary thành bean riêng.

### 15.3. Cache provider và cấu hình

Annotation không tự tạo một cache cluster. Ứng dụng cần cache manager/provider như Caffeine, Redis hoặc provider khác và cấu hình TTL, maximum size, serialization, key strategy và failure behavior. Provider khác nhau có semantics về expiration, eviction, atomic operation và replication khác nhau.

### 15.4. condition, unless và sync

`@Cacheable` có thể dùng `condition` để quyết định có thực hiện cache trước khi gọi method hay không; `unless` đánh giá kết quả sau khi method chạy để quyết định có lưu kết quả không. Ví dụ:

```java
@Cacheable(
    cacheNames = "public-products",
    key = "#productId",
    condition = "#productId > 0",
    unless = "#result == null"
)
public ProductView findPublicProduct(long productId) {
    return repository.findPublicView(productId).orElse(null);
}
```

`condition` và `unless` có thể giúp tránh cache đầu vào không phù hợp hoặc kết quả null. Cần cẩn thận với negative caching: nếu muốn cache kết quả không tồn tại, phải định nghĩa rõ biểu diễn kết quả và TTL/invalidation thay vì vô tình loại nó bằng `unless`.

Thuộc tính `sync = true` có thể yêu cầu provider/framework phối hợp để chỉ một lần tính toán cho cùng key khi có nhiều request đồng thời. Phạm vi đồng bộ, giới hạn và hỗ trợ phụ thuộc cache provider; không mặc định nó là distributed lock giữa mọi instance.

`@CachePut` luôn cho phép method chạy và cập nhật cache bằng kết quả trả về, khác với `@Cacheable` có thể bỏ qua method khi hit. `@Caching` nhóm nhiều thao tác cache trên cùng method; `@CacheEvict(allEntries = true)` xóa toàn bộ entry trong một cache name. Các lựa chọn này cần được dùng có chủ đích vì xóa toàn bộ cache có thể tạo tải dồn khi request tiếp theo đồng loạt miss.

## 16. Cache invalidation là một side effect cần thiết kế

Xóa hoặc làm mới cache là một tác động phụ của thao tác ghi. Nó có thể thất bại, bị gửi trùng hoặc đến sai thứ tự. Vì vậy, invalidation cần được xử lý như một bước có hợp đồng và khả năng quan sát.

Ví dụ cập nhật hồ sơ:

```mermaid
sequenceDiagram
    participant API
    participant DB
    participant Outbox
    participant Publisher
    participant Cache
    API->>DB: UPDATE customer
    API->>Outbox: INSERT CustomerUpdated
    API->>DB: COMMIT
    Publisher->>Outbox: Read pending event
    Publisher->>Cache: Evict customer key
    Publisher->>Outbox: Mark delivered
```

Nếu publisher chết sau khi evict nhưng trước khi đánh dấu delivered, event có thể được xử lý lại. Evict lần nữa phải an toàn. Nếu publisher đánh dấu delivered trước khi xóa cache rồi chết, invalidation bị mất; vì vậy thứ tự và semantics của acknowledgment rất quan trọng.

Với invalidation qua event, hãy ưu tiên thao tác idempotent như delete key, hoặc gắn version để consumer bỏ qua event cũ. Theo dõi số event pending và tuổi event để phát hiện cache có thể đang stale.

## 17. Failure mode và fallback khi cache không khả dụng

Cache là một dependency vận hành. Khi cache timeout hoặc cluster lỗi, ứng dụng cần chính sách rõ:

- **Fail open:** bỏ qua cache và đọc nguồn chính.
- **Fail closed:** trả lỗi vì không thể bảo đảm freshness hoặc policy.
- **Serve stale:** trả bản stale cuối cùng trong giới hạn được chấp nhận.
- **Degrade có kiểm soát:** giới hạn concurrency hoặc rate để bảo vệ database khi bypass cache.

Không có lựa chọn chung cho mọi dữ liệu. Cache sản phẩm công khai có thể fail open hoặc serve stale; cache quyền hoặc trạng thái tài chính có thể cần fail closed hoặc đọc nguồn có thẩm quyền.

### 17.1. Tránh cache outage gây database overload

Nếu cache ngừng hoạt động, mọi request có thể dồn vào database. Cần circuit breaker, concurrency limit, rate limit, request coalescing hoặc fallback có giới hạn. Chỉ đơn giản bỏ qua cache có thể biến lỗi cache thành sự cố toàn hệ thống.

### 17.2. Không cache lỗi nguồn như dữ liệu hợp lệ

Nếu database timeout, không lưu một object rỗng hoặc `NOT_FOUND` giả để tránh gọi lại. Phân biệt lỗi tải với kết quả hợp lệ. Nếu cần negative caching, chỉ cache kết quả not-found đã được xác nhận và dùng TTL/invalidation phù hợp.

## 18. Kiểm thử cache và điều kiện invalidation

Kiểm thử cache cần xác minh cả giá trị trả về lẫn thời điểm entry bị bỏ hoặc thay thế.

| Kịch bản | Điều cần xác minh |
|---|---|
| Cache miss | Loader đọc nguồn và lưu đúng key/value |
| Cache hit | Không gọi lại nguồn khi entry còn hợp lệ |
| Update entity | Key tương ứng bị invalidated hoặc cập nhật |
| Delete entity | Cache không tiếp tục trả entity đã xóa |
| Thêm bản ghi vào collection | Query cache liên quan được invalidated/versioned |
| TTL hết hạn | Entry không còn được coi là fresh |
| Negative cache | Tạo mới bản ghi làm kết quả not-found mất hiệu lực |
| Hai request cùng miss | Có single-flight hoặc tải trùng trong giới hạn chấp nhận |
| Reader cũ ghi cache sau invalidation | Version/tombstone ngăn stale refill nếu yêu cầu cần |
| Event invalidation bị gửi lặp | Consumer idempotent |
| Event đến sai thứ tự | Version ngăn ghi đè dữ liệu mới bằng dữ liệu cũ |
| Cache cluster unavailable | Fallback bảo vệ nguồn và đáp ứng freshness contract |
| Tenant/role khác nhau | Không dùng chung entry ngoài phạm vi được phép |
| Deploy schema mới | Namespace/version ngăn deserialize entry không tương thích |

### 18.1. Kiểm thử TTL bằng clock có thể điều khiển

Tránh dùng `sleep` dài trong unit test. Nếu cache abstraction hoặc ứng dụng cho phép tiêm `Clock`/ticker, dùng thời gian giả để tiến nhanh đến thời điểm hết hạn. Với provider cụ thể, cần integration test xác minh semantics expiration thực tế.

### 18.2. Kiểm thử race condition có đồng bộ

Dùng latch/barrier để điều khiển reader đã tải snapshot cũ, writer commit và invalidation, rồi cho reader ghi cache. Xác minh version/tombstone hoặc chính sách đã chọn ngăn entry cũ trở thành giá trị hiệu lực.

### 18.3. Kiểm thử nhiều instance

Local cache có thể hoạt động đúng trong một JVM nhưng stale giữa các instance. Integration test nên mô phỏng hai client cache hoặc hai service instance cùng đọc/ghi, nhận event invalidation và xử lý event trùng.

### 18.4. Fault injection cho invalidation

Chủ động làm publisher dừng sau khi database commit, làm cache backend timeout, làm consumer xử lý event rồi chết trước khi ack và gửi event sai thứ tự. Sau khi khôi phục, xác minh outbox được retry, consumer không áp dụng tác động trùng và dữ liệu stale không vượt freshness contract. Với cache không quan trọng, có thể kiểm tra fallback đọc nguồn; với cache quyền hoặc trạng thái tài chính, xác minh hệ thống từ chối hoặc đọc lại nguồn có thẩm quyền theo policy.

## 19. Quan sát cache trong vận hành

Một cache nhanh nhưng sai dữ liệu không phải cache tốt. Cần theo dõi cả hiệu năng và correctness signals.

Các metric hữu ích:

- Hit rate và miss rate theo cache name.
- Load latency và load failure rate.
- Eviction và expiration count.
- Kích thước cache, memory usage và số entry.
- Thời gian stale ước tính hoặc tuổi của entry.
- Invalidation event lag và số event pending.
- Số lần loader chạy trùng cho cùng key.
- Cache backend timeout, connection error và retry.
- Tỷ lệ request bypass cache hoặc serve stale.

Hit rate cao không chứng minh dữ liệu mới. Nếu invalidation bị lỗi, cache có thể hit 99% nhưng trả dữ liệu sai. Với cache quan trọng, có thể lưu `loadedAt`, source version hoặc event version để quan sát tuổi và độ mới.

Không gắn raw cache key có dữ liệu cá nhân vào metric label vì tạo cardinality cao và có thể lộ thông tin. Dùng cache name, operation type hoặc nhóm key đã chuẩn hóa.

## 20. Checklist thiết kế cache cho dữ liệu thay đổi

1. Nguồn sự thật của dữ liệu là gì?
2. Caller chấp nhận dữ liệu stale tối đa bao lâu?
3. Có yêu cầu read-your-writes hoặc consistency mạnh ở thao tác quan trọng không?
4. Cache key đã bao gồm tenant, locale, filter, quyền và mọi yếu tố ảnh hưởng kết quả chưa?
5. Cache đang lưu entity, collection, query result hay kết quả tổng hợp?
6. Những thay đổi nào làm entry mất hiệu lực: update, delete, create, relation, policy hay dependency khác?
7. Có thể invalidate chính xác theo key, tag, namespace version hay event không?
8. TTL là giới hạn stale hay chỉ là cơ chế dọn bộ nhớ?
9. Ghi database và invalidation có thứ tự đúng sau commit không?
10. Có race khiến reader cũ ghi lại cache sau invalidation không?
11. Cần version, revision hoặc tombstone để ngăn stale refill không?
12. Cache stampede được kiểm soát bằng single-flight, lock, refresh-ahead hay stale-while-revalidate?
13. Negative cache có TTL và invalidation khi dữ liệu mới được tạo không?
14. Local và distributed cache có đồng bộ invalidation không?
15. Event invalidation có idempotent, version-aware và có thể retry không?
16. Khi cache lỗi, hệ thống fail open, fail closed, serve stale hay degrade như thế nào?
17. Cache có thể làm rò dữ liệu giữa tenant hoặc role không?
18. Đã kiểm thử TTL, update/delete, event trùng, sai thứ tự, race và nhiều instance chưa?
19. Metric có theo dõi freshness và invalidation lag bên cạnh hit rate không?

Cache giúp giảm chi phí đọc bằng cách giữ bản sao, nhưng mỗi bản sao tạo thêm một trạng thái cần quản lý. Cache key xác định phạm vi dữ liệu; freshness contract xác định mức stale chấp nhận; invalidation condition xác định khi nào bản sao mất hiệu lực; TTL giới hạn tuổi; version và event xử lý thay đổi đồng thời; test cùng metric xác minh chính sách vận hành. Khi các quy tắc này được mô tả rõ, cache trở thành một tối ưu có thể kiểm soát thay vì một nguồn dữ liệu cũ khó giải thích.
