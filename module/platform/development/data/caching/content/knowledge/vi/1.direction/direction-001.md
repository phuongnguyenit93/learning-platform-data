# Bộ nhớ đệm (cache) là gì và giải quyết vấn đề nào

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cache là gì, phân biệt **cache** với **nguồn dữ liệu gốc (source of truth)** và mô tả đường đi của một yêu cầu khi cache hit hoặc cache miss.
- Nhận ra những bài toán cache giải quyết tốt: giảm độ trễ, giảm truy cập lặp lại tới cơ sở dữ liệu/dịch vụ ngoài, tiết kiệm tài nguyên và hỗ trợ mở rộng hệ thống.
- Phân tích các đánh đổi về **tính đúng đắn, độ mới, dung lượng và độ phức tạp vận hành** trước khi đưa dữ liệu vào cache.
- Nêu được vai trò cơ bản của cache key, TTL, eviction, invalidation, chống cache stampede; xác định khi nào nên cân nhắc Caffeine, Redis hoặc Spring Cache.

## 1. Vì sao một hệ thống cần cache?

Giả sử một website thương mại điện tử phục vụ trang chi tiết sản phẩm. Trong một phút, hàng nghìn người có thể yêu cầu thông tin của cùng một sản phẩm. Nếu mỗi yêu cầu đều đọc cơ sở dữ liệu, hệ thống liên tục thực hiện cùng một công việc dù tên, mô tả và hình ảnh sản phẩm ít thay đổi.

Một số thao tác thường tốn kém hơn việc đọc dữ liệu đã có sẵn trong bộ nhớ:

| Thao tác lặp lại | Chi phí có thể phát sinh |
| --- | --- |
| Truy vấn cơ sở dữ liệu | Kết nối, xử lý câu truy vấn, đọc đĩa, cạnh tranh tài nguyên |
| Gọi API của dịch vụ khác | Độ trễ mạng, giới hạn tốc độ, phí theo lượt gọi |
| Tính toán kết quả phức tạp | CPU, bộ nhớ, thời gian thực thi |
| Kết xuất nội dung ít thay đổi | Tính toán và truy cập nhiều nguồn dữ liệu để tạo cùng kết quả |

**Ý tưởng của cache:** giữ tạm một bản sao của dữ liệu hoặc kết quả tính toán ở nơi có thể truy cập nhanh hơn, để những lần yêu cầu sau tận dụng lại kết quả. Cache có thể nằm trong tiến trình ứng dụng, trên một máy chủ riêng, trong trình duyệt hoặc tại CDN. Bài học này tập trung vào cache dữ liệu phía ứng dụng/backend.

Cache là một **cơ chế tối ưu hóa**, không phải nơi mặc định lưu trữ dữ liệu có thẩm quyền. Nếu có xung đột, quy tắc nghiệp vụ thường cần dựa vào nguồn dữ liệu gốc như cơ sở dữ liệu hoặc dịch vụ sở hữu dữ liệu đó.

## 2. Cache hoạt động như thế nào?

Một cache thường có bốn thành phần dễ quan sát:

- **Key:** định danh kết quả cần tìm, chẳng hạn `product:v1:SKU-123:vi`.
- **Value:** dữ liệu được lưu tạm, chẳng hạn thông tin sản phẩm đã chuyển thành đối tượng hoặc JSON.
- **Cache hit:** tìm thấy giá trị hợp lệ trong cache và có thể trả về mà không phải đọc nguồn gốc.
- **Cache miss:** không tìm thấy giá trị dùng được; ứng dụng cần đọc nguồn gốc, có thể đưa kết quả vào cache rồi trả về.

Với chiến lược **cache-aside** (ứng dụng chủ động đọc/ghi cache), luồng cơ bản như sau:

```mermaid
flowchart TD
    A[Ứng dụng nhận yêu cầu đọc] --> B[Tìm key trong cache]
    B -->|Cache hit| C[Trả dữ liệu đã lưu]
    B -->|Cache miss| D[Đọc database hoặc API gốc]
    D --> E[Lưu kết quả phù hợp vào cache với TTL]
    E --> F[Trả dữ liệu vừa đọc]
```

Ví dụ bằng mã giả Java (API `cache` chỉ mang tính minh họa, không gắn với một thư viện cụ thể):

```java
Product getProduct(String id) {
    String key = "product:v1:" + id;

    Product cached = cache.get(key);
    if (cached != null) {
        return cached;               // Cache hit
    }

    Product product = repository.findProductById(id); // Cache miss
    if (product != null) {
        cache.put(key, product, Duration.ofMinutes(5));
    }
    return product;
}
```

Ở lần đọc đầu tiên, cache có thể trống (**cold cache**) nên yêu cầu vẫn chạm nguồn gốc. Khi giá trị đã được lưu, các lần đọc tiếp theo có cơ hội nhanh hơn. Nếu key hết hạn, bị xóa hoặc bị đẩy khỏi cache, yêu cầu sau lại có thể trở thành miss. Không nên mặc định mọi request đều hit sau lần đầu.

Một điểm cần chú ý: trong ví dụ trên, kết quả `null` không được lưu. Nếu người dùng thường xuyên tìm những ID không tồn tại, các lần tìm đó vẫn đánh vào cơ sở dữ liệu. **Negative caching** là kỹ thuật lưu ngắn hạn kết quả “không tìm thấy” khi phù hợp, nhưng phải cân nhắc việc dữ liệu mới có thể xuất hiện ngay sau đó.

## 3. Cache giải quyết những vấn đề nào?

### 3.1. Giảm độ trễ phản hồi

Lấy dữ liệu từ RAM của ứng dụng hoặc một dịch vụ cache thường nhanh hơn việc truy vấn dữ liệu gốc hoặc gọi API ở xa. Điều này có thể giúp giảm thời gian người dùng chờ và thời gian thực thi của các request có dữ liệu lặp lại.

Ví dụ giả định:

- Ứng dụng nhận **1.000 yêu cầu/giây** để đọc một nhóm sản phẩm.
- Đọc cơ sở dữ liệu mất trung bình **100 ms**; tra cứu cache mất **5 ms**.
- **80%** yêu cầu tìm thấy dữ liệu trong cache; 20% còn lại phải đọc cơ sở dữ liệu.
- Với miss, ứng dụng tra cache trước rồi mới truy vấn cơ sở dữ liệu; tạm bỏ qua các chi phí khác.

Khi chưa có cache, độ trễ trung bình của thao tác đọc là khoảng `100 ms`. Khi có cache:

```text
Hit:  5 ms
Miss: 5 ms + 100 ms = 105 ms

Độ trễ trung bình ≈ 0,8 × 5 + 0,2 × 105 = 25 ms
```

Trong điều kiện giả định này, độ trễ đọc trung bình giảm từ **100 ms xuống khoảng 25 ms**. Đây là phép tính minh họa, không phải cam kết hiệu năng: kết quả thực tế phụ thuộc mạng, kích thước dữ liệu, phân bố request, xử lý đồng thời và các phân vị độ trễ như p95/p99.

### 3.2. Giảm tải cho nguồn dữ liệu gốc

Cũng với ví dụ trên, số lần đọc cơ sở dữ liệu do nhóm request này gây ra giảm xấp xỉ từ `1.000` xuống `200 lần/giây` nếu tỷ lệ hit là 80% và mỗi miss tương ứng một lần đọc. Điều đó giúp cơ sở dữ liệu dành tài nguyên cho truy vấn khác, giảm nguy cơ quá tải trong thời gian cao điểm.

Cache cũng có thể giảm số lượt gọi API có thu phí hoặc bị giới hạn tốc độ, giảm thời gian tính toán và giảm lưu lượng mạng tới nguồn dữ liệu. Hiệu quả kinh tế chỉ có khi phần tiết kiệm này lớn hơn chi phí bộ nhớ, hạ tầng cache, vận hành và xử lý dữ liệu không còn mới.

### 3.3. Hỗ trợ khả năng mở rộng và hấp thụ lượt đọc tăng đột biến

Khi nhiều người cùng xem một bộ dữ liệu phổ biến, cache có thể hấp thụ lượng lớn lượt đọc mà không đẩy toàn bộ tải xuống cơ sở dữ liệu. Tuy nhiên, **cache không tự bảo đảm hệ thống luôn chịu được đột biến**: khi một key nóng hết hạn, nhiều request đồng thời có thể cùng truy vấn nguồn gốc. Hiện tượng này gọi là **cache stampede**, cần cơ chế phối hợp làm mới phù hợp.

### 3.4. Hỗ trợ khả năng chịu lỗi trong phạm vi giới hạn

Một số kiến trúc có thể tiếp tục cung cấp dữ liệu đã lưu khi nguồn gốc tạm chậm hoặc không khả dụng, nếu nghiệp vụ **cho phép phục vụ dữ liệu cũ**. Đây là lựa chọn có điều kiện, vì dữ liệu cũ có thể gây sai lệch. Cache không thay thế sao lưu, tính bền vững dữ liệu hay kế hoạch khôi phục khi nguồn dữ liệu gốc gặp sự cố.

## 4. Đánh đổi quan trọng: nhanh hơn nhưng phải kiểm soát điều gì?

Một kết quả trong cache có thể không còn giống dữ liệu ở nguồn gốc ngay sau khi nguồn gốc được cập nhật. Do đó, thiết kế cache phải trả lời hai câu hỏi khác nhau: **“Đọc nhanh đến mức nào?”** và **“Có thể chấp nhận dữ liệu cũ đến mức nào?”**.

| Khái niệm | Chức năng | Vấn đề nếu xử lý sai |
| --- | --- | --- |
| **Cache key** | Xác định dữ liệu nào thuộc về yêu cầu nào | Trả nhầm ngôn ngữ, tài khoản, tenant hoặc phiên bản dữ liệu |
| **TTL (time to live)** | Quy định thời gian sống của mục cache | TTL quá dài khiến dữ liệu cũ; quá ngắn làm tăng miss |
| **Invalidation** | Chủ động làm mất hiệu lực dữ liệu khi nguồn thay đổi | Người dùng vẫn thấy dữ liệu cũ sau cập nhật |
| **Eviction** | Loại mục khỏi cache khi thiếu dung lượng hoặc theo chính sách | Mất các giá trị hữu ích, tăng tải nguồn gốc |
| **Giới hạn dung lượng** | Kiểm soát số mục hoặc bộ nhớ cache được phép dùng | Tràn bộ nhớ, chi phí tăng, ứng dụng kém ổn định |
| **Chống stampede** | Tránh nhiều yêu cầu cùng tải lại một giá trị vừa hết hạn | Đột biến truy vấn vào database/API |

**TTL khác invalidation và eviction:** TTL làm mục cache hết hạn theo thời gian; invalidation là hành động xóa hoặc đánh dấu không còn hợp lệ do dữ liệu thay đổi; eviction là việc loại bỏ mục để giải phóng dung lượng, có thể xảy ra trước khi TTL hết. Các kỹ thuật thường được kết hợp.

Ví dụ: mô tả sản phẩm được cache với TTL 5 phút vào lúc 10:00. Nếu mô tả đổi lúc 10:01 mà không có invalidation, người dùng có thể tiếp tục thấy mô tả cũ trong phần thời gian còn lại. Với giá bán, số dư hoặc số lượng tồn kho, khoảng trễ này có thể không phù hợp. TTL chỉ giới hạn thời gian lưu theo cấu hình; **không tự mang lại tính nhất quán tức thời**.

Đối với dữ liệu phân theo người dùng hoặc tổ chức, key phải bao gồm các thành phần ảnh hưởng đến kết quả. Chẳng hạn, `price:v2:tenant-7:SKU-123:VND` an toàn về mặt phân biệt ngữ cảnh hơn một key chung `price:SKU-123` nếu giá phụ thuộc tenant và tiền tệ. Đồng thời cần phân quyền truy cập và bảo vệ dữ liệu nhạy cảm ngay cả khi dữ liệu đã nằm trong cache.

## 5. Khi nào nên cache và khi nào cần thận trọng?

| Tình huống | Nhận định | Lý do |
| --- | --- | --- |
| Danh mục sản phẩm, cấu hình ít thay đổi | **Thường phù hợp** | Nhiều lượt đọc lặp lại; có thể dùng TTL và xóa khi cập nhật |
| Kết quả truy vấn hoặc tính toán tốn kém, đầu vào xác định | **Thường phù hợp** | Tái sử dụng kết quả theo key mô tả đầy đủ đầu vào |
| Hồ sơ công khai được đọc thường xuyên | **Có thể phù hợp** | Cần cân nhắc độ mới, phân quyền và chính sách cập nhật |
| Số dư tài khoản, xác thực quyền truy cập, quyết định giao dịch | **Cần đặc biệt thận trọng** | Dữ liệu cũ có thể gây lỗi nghiệp vụ hoặc bảo mật |
| Kết quả luôn khác nhau, chỉ đọc một lần | **Thường ít lợi ích** | Chi phí tạo, lưu và quản lý cache có thể vượt lợi ích |
| Dữ liệu quá lớn, key có số lượng gần như vô hạn | **Phải giới hạn rõ** | Nguy cơ tiêu tốn bộ nhớ và tỷ lệ eviction cao |

Không có quy tắc “mọi truy vấn chậm đều nên cache”. Trước hết cần kiểm tra nguyên nhân chậm: truy vấn thiếu chỉ mục, thuật toán kém, API trả dữ liệu quá lớn hoặc khóa tài nguyên có thể cần được khắc phục trực tiếp. Cache có giá trị khi **kết quả được dùng lại đủ nhiều** và **rủi ro dữ liệu cũ được quản lý rõ ràng**.

Một số câu hỏi nên trả lời trước khi triển khai:

1. Có bao nhiêu request lặp lại cùng một dữ liệu? Key có thể biểu diễn chính xác mọi đầu vào ảnh hưởng tới kết quả không?
2. Dữ liệu được phép cũ trong bao lâu? Điều gì xảy ra ngay sau khi dữ liệu gốc cập nhật?
3. Mục cache tối đa lớn bao nhiêu, có bao nhiêu key, và có chính sách giới hạn dung lượng không?
4. Nếu cache trống, hết hạn đồng loạt hoặc dịch vụ cache không truy cập được thì nguồn gốc chịu tải thế nào?
5. Đo hiệu quả bằng chỉ số gì, và có cách phát hiện người dùng đang nhận dữ liệu sai/cũ không?

## 6. Các lựa chọn cache sẽ gặp trong module

Trong thực tế có nhiều tầng cache; mỗi tầng đánh đổi độ trễ, phạm vi chia sẻ và độ phức tạp khác nhau.

| Lựa chọn | Dữ liệu nằm ở đâu? | Đặc điểm cần nhớ |
| --- | --- | --- |
| **Caffeine** | Bộ nhớ của từng tiến trình Java | Truy cập nhanh, hỗ trợ giới hạn kích thước/TTL và eviction; mỗi instance có bản cache riêng |
| **Redis** | Dịch vụ cache dùng chung qua mạng | Nhiều instance có thể dùng chung dữ liệu; cần quản lý kết nối, bộ nhớ, khả dụng và chính sách hết hạn |
| **Spring Cache** | Lớp trừu tượng tích hợp vào ứng dụng Spring | Dùng các annotation như `@Cacheable`, `@CacheEvict` để mô tả hành vi; cần cấu hình cache provider bên dưới, chẳng hạn Caffeine hoặc Redis |

Ví dụ, một hệ thống nhiều instance sử dụng Caffeine riêng lẻ có thể gặp tình trạng instance A đã cập nhật cache nhưng instance B vẫn giữ giá trị cũ. Redis giúp các instance đọc cùng một kho cache, nhưng thêm một lượt mạng và một thành phần hạ tầng cần vận hành. Có hệ thống phối hợp **L1 (Caffeine tại ứng dụng)** và **L2 (Redis dùng chung)**; cách này cần chiến lược invalidation nhất quán giữa các tầng.

Trong Spring, annotation `@Cacheable` giúp đặt điểm đọc cache tại phương thức, nhưng **không tự quyết định TTL, giới hạn bộ nhớ, chính sách eviction hay bảo đảm nhất quán**. Những điều đó phụ thuộc cấu hình và đặc tính của cache provider. Các phần tiếp theo của module sẽ đi sâu vào thiết kế key, TTL, eviction, invalidation, chống stampede, cache phân tán và cách thực hành với Caffeine, Redis, Spring Cache.

## 7. Đo cache bằng gì để biết có thực sự hiệu quả?

Đưa cache vào hệ thống chưa đồng nghĩa với tối ưu thành công. Nên đo **trước và sau** trong điều kiện tải và bộ dữ liệu tương đương.

| Chỉ số | Ý nghĩa | Cần quan sát |
| --- | --- | --- |
| **Hit ratio** | `hits / (hits + misses)` trong một khoảng đo | Cache có phục vụ được các lượt đọc lặp lại không? |
| **Latency p50, p95, p99** | Phân vị thời gian phản hồi | Trung bình có thể giảm nhưng những request miss vẫn chậm |
| **Origin QPS / số lần gọi API gốc** | Mức tải nguồn dữ liệu gốc | Cache có thực sự giảm tải hay chỉ thêm một tầng xử lý? |
| **Dung lượng, số key, eviction** | Áp lực bộ nhớ và vòng đời dữ liệu | Cache có tăng vô hạn hoặc đẩy dữ liệu hữu ích ra liên tục không? |
| **Thời gian làm mới, dữ liệu cũ, lỗi cache** | Chất lượng vận hành và tính đúng đắn | Người dùng có nhận dữ liệu quá cũ hoặc lỗi khi cache gặp sự cố không? |

Hit ratio cao không tự động có nghĩa hệ thống nhanh và đúng. Chẳng hạn, phần lớn request hit cache, nhưng nhóm miss lại là những request quan trọng hoặc đắt đỏ nhất; hoặc cache hit tốt nhưng giữ dữ liệu sai. Khi đo cần xem đồng thời **độ trễ, tải nguồn gốc, chi phí và tính đúng đắn/độ mới**.

## 8. Bài tập suy nghĩ

Một API trả danh sách 20 bài viết phổ biến. Kết quả được truy cập 2.000 lần/phút và chỉ thay đổi vài lần mỗi giờ. Nhóm muốn sử dụng cache để giảm tải database.

Hãy thử tự trả lời:

1. Nguồn dữ liệu gốc là gì? Đâu là key tối thiểu nếu danh sách thay đổi theo ngôn ngữ và khu vực?
2. Nếu chấp nhận danh sách chậm cập nhật 1 phút, TTL nào là điểm bắt đầu để thử nghiệm? Khi biên tập viên thay đổi danh sách, có cần invalidation không?
3. Với 90% cache hit, tối đa có thể giảm bao nhiêu lượt đọc nguồn gốc cho nhóm request này nếu mỗi miss chỉ đọc nguồn một lần?
4. Nếu tất cả key hết hạn đúng vào đầu mỗi phút, nguy cơ nào xuất hiện khi lưu lượng tăng đột biến?

**Gợi ý đối chiếu:** key cần phân biệt ít nhất ngôn ngữ và khu vực; TTL 1 phút là giả thiết ban đầu cần đo và cân nhắc với thao tác invalidation; nếu hit 90% thì 2.000 lượt đọc/phút còn khoảng **200 lượt đọc nguồn/phút** trong điều kiện giả định; đồng loạt hết hạn có thể gây **cache stampede**, cần cân nhắc dàn đều TTL hoặc phối hợp một luồng tải lại cho mỗi key.

## Ghi nhớ

Cache giữ tạm **bản sao hoặc kết quả đã tính** để phục vụ các lần đọc lặp lại nhanh hơn và giảm tải nguồn dữ liệu gốc. Mỗi cache hit đem lại cơ hội tiết kiệm thời gian, nhưng mỗi bản sao cũng đặt ra câu hỏi về **độ mới, tính đúng đắn và chi phí bộ nhớ**. Một thiết kế cache tốt bắt đầu bằng việc xác định dữ liệu nào được phép lưu, độ cũ nào chấp nhận được, cách tạo key và làm mất hiệu lực, rồi xác minh bằng số liệu vận hành thay vì chỉ dựa vào tỷ lệ hit.
