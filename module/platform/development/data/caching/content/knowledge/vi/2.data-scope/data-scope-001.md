# Xác định nút thắt trước khi quyết định thêm cache

> **Chương:** Phạm vi dữ liệu · **Học phần:** DATA_CACHING

Cache có thể giảm độ trễ và giảm số lần truy cập nguồn dữ liệu, nhưng chỉ hiệu quả khi nó loại bỏ được một phần công việc **thực sự tốn kém, lặp lại và có thể tái sử dụng kết quả**. Nếu API chậm vì thiếu chỉ mục, khóa giao dịch, nghẽn kết nối hay một dịch vụ bên ngoài, thêm Redis hoặc Caffeine ngay lập tức có thể chỉ che giấu triệu chứng, đồng thời tạo thêm bài toán dữ liệu cũ, dung lượng, vô hiệu hóa và vận hành.

Bài này hướng dẫn cách dùng số liệu để xác định nút thắt, khoanh vùng phần dữ liệu đáng cache và đưa ra quyết định có thể kiểm chứng **trước khi** triển khai Spring Cache, Caffeine hay Redis.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Đặt mục tiêu độ trễ và tải hệ thống có thể đo được cho một API hoặc luồng đọc dữ liệu.
2. Phân biệt **nơi tốn thời gian** với **nguyên nhân gây nghẽn** bằng metrics, distributed tracing và dữ liệu từ nguồn lưu trữ.
3. Kiểm tra các phương án tối ưu trực tiếp trước khi thêm một tầng cache.
4. Ước lượng mức độ lặp lại của truy cập, tỷ lệ hit khả thi, dung lượng và yêu cầu về tính mới của dữ liệu.
5. Thiết kế phép thử so sánh trước/sau với tiêu chí chấp nhận hoặc dừng rõ ràng.

## 2. Vì sao không nên bắt đầu bằng câu hỏi “Dùng Redis hay Caffeine?”

Hãy xét API `GET /api/products?category=42` có p95 là 480 ms trong giờ cao điểm. Có ít nhất năm khả năng:

| Nguyên nhân thực tế | Biện pháp nên xem xét đầu tiên | Cache có phù hợp ngay không? |
| --- | --- | --- |
| Truy vấn cơ sở dữ liệu quét nhiều hàng do thiếu chỉ mục | Đọc execution plan, kiểm tra chỉ mục và câu SQL | Chưa; sửa truy vấn có thể giải quyết tận gốc |
| Một request gọi hàng chục câu SQL do vấn đề N+1 | Batch fetch, join hoặc thiết kế lại truy vấn | Chưa; cache có thể che giấu N+1 |
| CPU tốn nhiều thời gian dựng cùng một kết quả không đổi | Tối ưu thuật toán, profile CPU, xem xét tái sử dụng kết quả | Có thể, nếu đầu vào lặp lại |
| Kết nối DB hoặc hàng đợi đã bão hòa | Đo thời gian chờ, kiểm tra pool, giới hạn đồng thời và tải | Chỉ khi cache cắt giảm đủ lượt truy cập nguồn |
| Dịch vụ bên ngoài có độ trễ biến động | Timeout, giới hạn retry, phối hợp với bên cung cấp | Có thể, nếu hợp đồng dữ liệu cho phép trả kết quả cũ |

Thêm cache còn phát sinh thời gian tra cứu, truyền mạng, serialize/deserialize, bộ nhớ, logic miss, invalidation, nguy cơ *cache stampede* và rủi ro dữ liệu không đúng hoặc không đủ mới. Vì vậy, **“API chậm” là triệu chứng, chưa phải bằng chứng cần cache**.

## 3. Xác định đúng chỉ tiêu và phạm vi đo

### 3.1. Bắt đầu từ hành vi người dùng

Ví dụ một đội vận hành hệ thống danh mục sản phẩm đặt mục tiêu minh họa:

- Với `GET /api/products`, **p95 ≤ 300 ms** trong giờ cao điểm 120 request/giây, tỷ lệ lỗi máy chủ dưới 1%.
- Danh mục có thể cập nhật; nội dung hiển thị phải phản ánh thay đổi trong thời gian tối đa 60 giây.
- Các request được phân biệt theo loại truy vấn (danh sách, chi tiết, tìm kiếm), tenant và nhóm đầu vào. Không kết luận dựa trên một con số trung bình cho toàn bộ hệ thống.

Ba nhóm chỉ tiêu cần theo dõi cùng nhau:

| Nhóm | Ví dụ đo lường | Ý nghĩa |
| --- | --- | --- |
| Trải nghiệm | p50, p95, p99 end-to-end; lỗi; timeout | Người dùng chịu trễ và lỗi đến mức nào |
| Lưu lượng | Request/giây, phân bố endpoint, tỷ lệ đọc/ghi, số request đồng thời | Đầu vào hiện tại và lúc cao điểm có đại diện không |
| Tài nguyên | CPU, RAM, GC, thread pool, connection pool, DB CPU/I/O, số query, thời gian chờ khóa | Tài nguyên nào bão hòa hoặc tạo hàng đợi |

**p95 = 480 ms** nghĩa là khoảng 95% số request trong tập đo hoàn thành trong tối đa 480 ms; 5% còn lại lâu hơn. p95 không cho biết mọi request tốn 480 ms và **không bằng tổng các p95 của từng dependency**.

### 3.2. Vẽ đường đi của request

~~~text
Client
   |
Gateway / Load balancer
   |
Spring Boot API
   |-- Parse, validate, authorize
   |-- Business logic
   |-- Database queries --------> PostgreSQL
   |-- Search / remote calls ---> External services
   |-- Serialize response
   |
Response
~~~

Trên trace của từng request chậm, tìm bước nằm trên **đường tới hạn** (*critical path*): nếu giảm thời gian bước đó, thời gian trả lời có giảm theo không? Hai lời gọi song song mỗi lời gọi 150 ms không nhất thiết tạo tổng độ trễ 300 ms. Các span cha và con cũng có thời gian chồng nhau; không cộng thẳng độ dài của chúng.

Một trace đơn lẻ có thể cho thấy:

| Bước trong request chậm | Thời gian quan sát |
| --- | ---: |
| Toàn bộ request | 450 ms |
| Chờ lấy DB connection | 8 ms |
| Một truy vấn sản phẩm | 330 ms |
| Dựng DTO và serialize | 35 ms |

Trace này cho thấy truy vấn DB đáng được điều tra trước; nó **chưa chứng minh** cache là giải pháp. Cần kiểm tra nhiều trace thuộc các thời điểm và nhóm request khác nhau, cũng như số liệu tổng hợp của DB.

## 4. Thu thập bằng chứng theo quy trình

### Bước 1 — Có baseline tái lập được

Ghi lại phiên bản ứng dụng, cấu hình tài nguyên, dữ liệu thử, kiểu tải, tỷ lệ đọc/ghi, các tham số request phổ biến và thời gian đo. Lấy mẫu ở cả tải thường ngày lẫn cao điểm; so sánh các lần chạy có cùng đặc điểm tải. Với phép thử có kiểm soát, có thể chạy từng mức tải 15–30 phút sau khi hệ thống ổn định, nhưng khoảng thời gian thực tế phải đủ cho số mẫu và chu kỳ tải của hệ thống.

Phân biệt trạng thái **cold** (chưa làm nóng JVM, DB buffer hay cache) và **warm**. Không lấy kết quả warm của một phương án so với cold của phương án khác.

### Bước 2 — Quan sát request và dependency

Trong ứng dụng Spring Boot, có thể dùng Micrometer/Actuator và tracing (ví dụ OpenTelemetry) để thu:

- Histogram độ trễ HTTP theo route template, status, method.
- Span của request, câu SQL và các lời gọi ra ngoài; dấu thời gian bắt đầu/kết thúc và lỗi.
- Số request đang xử lý, thời gian đợi DB connection, số kết nối đang dùng, hàng đợi thread pool.

Ví dụ cấu hình **minh họa** để xuất histogram HTTP qua Prometheus; cần có dependency Actuator và Prometheus registry tương ứng với phiên bản Spring Boot đang dùng:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

Một số truy vấn PromQL tham khảo, với giả định metric xuất ra là `http_server_requests_seconds` và nhãn route là `uri="/api/products"`:

~~~promql
# p95 của độ trễ request theo cửa sổ 5 phút
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{uri="/api/products"}[5m])
  )
)
~~~

~~~promql
# Số request mỗi giây
sum(rate(http_server_requests_seconds_count{uri="/api/products"}[5m]))
~~~

~~~promql
# Tỷ lệ response 5xx (chỉ đánh giá khi có lưu lượng đủ lớn)
sum(rate(http_server_requests_seconds_count{uri="/api/products",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count{uri="/api/products"}[5m]))
~~~

Tên metric, nhãn route và việc bật histogram phụ thuộc phiên bản/thư viện quan sát. Hãy kiểm tra dữ liệu thực tế ở `/actuator/prometheus` trước khi áp dụng truy vấn. Số request ít làm p95/p99 dao động mạnh; không coi một cửa sổ 5 phút là đủ chứng cứ cho mọi hệ thống. Giới hạn nhãn có cardinality cao; không đưa user ID, token hoặc toàn bộ query string vào metric label.

### Bước 3 — Điều tra nguồn dữ liệu

Khi trace cho thấy DB là bước chiếm thời gian, kiểm tra đồng thời:

1. **Số lượt gọi:** một request gọi mấy câu SQL? Có N+1 không?
2. **Chi phí mỗi truy vấn:** execution plan, số hàng được đọc/trả về, sort, temp data, buffer hit/read.
3. **Chờ đợi:** lock, I/O, connection pool, transaction kéo dài.
4. **Khả năng chịu tải:** độ trễ có tăng mạnh khi số request đồng thời tăng không?

Với PostgreSQL, ví dụ:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, name, price
FROM product
WHERE tenant_id = 17
  AND category_id = 42
  AND active = TRUE
ORDER BY updated_at DESC
LIMIT 20;
~~~

Nếu plan cho thấy quét/sắp xếp nhiều hàng để trả 20 sản phẩm, cân nhắc chỉ mục phù hợp với điều kiện lọc và sắp xếp, phân trang đúng cách hoặc thay đổi truy vấn. Xác minh lại plan và thời gian thực thi sau khi sửa. `EXPLAIN ANALYZE` **thực sự chạy truy vấn**, nên kiểm soát chi phí của câu lệnh khi dùng trên môi trường thật.

Nếu CPU ứng dụng cao, dùng profiler để phân biệt tính toán nghiệp vụ, encode JSON, GC và contention; nếu chậm do downstream, phân tích thời gian chờ, retry và timeout. Không suy luận “DB là nút thắt” chỉ vì DB là thành phần lớn nhất trong sơ đồ kiến trúc.

### Bước 4 — Phân biệt nguyên nhân gốc với nơi biểu hiện

| Dấu hiệu đo được | Câu hỏi kiểm chứng | Hành động trước cache |
| --- | --- | --- |
| SQL chậm ngay cả khi tải thấp | Scan? Sort? Thiếu index? Trả dư cột? | Tối ưu SQL, chỉ mục và schema |
| SQL riêng lẻ nhanh, nhưng một request gọi rất nhiều câu | N+1 hoặc gọi trùng? | Batch/join, gộp các lần đọc |
| Chờ connection cao dù query nhanh | Pool bị bão hòa? Transaction giữ connection lâu? | Rút ngắn transaction, xem giới hạn pool/tải |
| CPU ứng dụng cao | Hàm nào tốn CPU? Có tính đi tính lại cùng dữ liệu? | Tối ưu thuật toán, sau đó cân nhắc memoization/cache |
| Ứng dụng chậm khi downstream lỗi | Retry cộng dồn? Thiếu timeout? | Sửa timeout, retry, circuit breaker |
| DB I/O tăng tỷ lệ thuận số lần đọc cùng một nhóm bản ghi | Có nhiều request đọc lại dữ liệu không đổi? | Đây là ứng viên tốt để **đánh giá** cache |
| Chậm chủ yếu ở các lệnh ghi | Khóa, transaction, log/disk? | Tối ưu ghi; cache đọc thường không xử lý nút thắt này |

Một tài nguyên đạt CPU cao chưa đủ để kết luận nó là nút thắt: hãy quan sát **mối liên hệ giữa tải, thời gian chờ và throughput**. Nếu tăng tải mà throughput gần như không tăng, hàng đợi tăng và độ trễ vọt lên, đã có dấu hiệu bão hòa. Theo định luật Little, tại trạng thái ổn định, số request đang ở hệ thống xấp xỉ **throughput × thời gian lưu trong hệ thống**; thời gian chờ kéo dài sẽ làm số request đồng thời tăng.

## 5. Khoanh đúng **phạm vi dữ liệu** có thể cache

Sau khi tìm được bước tốn kém, câu hỏi tiếp theo không phải “cache cả endpoint chứ?”, mà là: **đầu vào và kết quả nào được phép chia sẻ, lặp lại đủ nhiều, có vòng đời rõ ràng?**

### 5.1. Tìm tập khóa truy cập lặp lại

Một cache hit chỉ xảy ra khi request mới truy cập cùng **khóa logic** với dữ liệu đã có và dữ liệu đó còn hiệu lực. Vì vậy cần đo, trên cùng cửa sổ thời gian:

- Số lượt đọc so với số khóa duy nhất; top khóa chiếm bao nhiêu phần trăm lưu lượng.
- Phân bố theo endpoint, tenant, bộ lọc, phân trang, ngôn ngữ, phiên bản dữ liệu.
- Tần suất ghi/cập nhật những bản ghi được đọc nhiều.
- Số khóa còn được truy cập lại **trước khi TTL hết hạn**, không chỉ tổng lần trùng trong cả ngày.

Ví dụ: 10.000 request tới 9.500 khóa khác nhau trong một cửa sổ, mỗi khóa hầu như chỉ xuất hiện một lần, khó tạo hit rate cao. Ngược lại, 10.000 request dồn vào 200 mã sản phẩm phổ biến có cơ hội tái sử dụng lớn hơn, nếu dữ liệu ít thay đổi và dung lượng đủ.

Để khảo sát phân bố, ưu tiên thống kê/tổng hợp khóa hoặc fingerprint có bảo vệ thay vì lưu trực tiếp dữ liệu cá nhân hay token.

### 5.2. Xác định ranh giới đúng đắn của từng kết quả

Một kết quả tưởng như cùng URL có thể khác theo quyền truy cập, tenant, giá theo khách hàng, tồn kho hoặc thời điểm. Bỏ một chiều quan trọng khỏi cache key có thể trả dữ liệu của người khác.

| Kiểu dữ liệu | Câu hỏi trước khi cache | Nhận định ban đầu |
| --- | --- | --- |
| Metadata danh mục công khai, cập nhật ít | Cho phép cũ tối đa bao lâu? Có sự kiện cập nhật không? | Thường dễ thử nghiệm |
| Chi tiết sản phẩm được đọc nhiều | Giá và tồn kho có cần tươi hơn mô tả không? | Có thể tách trường/đường đọc theo tính mới |
| Kết quả tìm kiếm nhiều bộ lọc và phân trang | Bao nhiêu tổ hợp lặp lại? Kích thước tập khóa? | Có nguy cơ hit thấp, chiếm nhiều bộ nhớ |
| Hồ sơ theo người dùng/tenant | Key đã bao hàm phân quyền? Khi thu hồi quyền thì sao? | Chỉ cân nhắc với cơ chế cách ly và vô hiệu hóa chặt |
| Số dư, hạn mức, quyết định cấp quyền | Dữ liệu sai/cũ gây hậu quả gì? Có cần đọc nhất quán ngay không? | Ưu tiên tính đúng đắn; không mặc định dùng cache |

Với mỗi ứng viên, ghi ít nhất: **dữ liệu được lưu, thành phần tạo key, kích thước ước lượng, mức độ lặp lại, chủ thể được phép đọc, ngưỡng stale chấp nhận, sự kiện cập nhật và quy tắc invalidation**. TTL chỉ giới hạn tuổi kể từ khi ghi; TTL không tự bảo đảm rằng mọi thay đổi nguồn đều được phản ánh ngay.

### 5.3. Phân biệt nơi triển khai cache

- **Caffeine (in-process):** giảm một lần gọi mạng, phù hợp working set nhỏ và kết quả đọc rất thường xuyên trên từng instance; mỗi instance có bản sao riêng, khó đồng bộ invalidation.
- **Redis (shared/distributed):** chia sẻ dữ liệu giữa nhiều instance, có TTL và cấu trúc dữ liệu phong phú; vẫn có độ trễ mạng, giới hạn dung lượng và yêu cầu vận hành.
- **Spring Cache:** là cơ chế trừu tượng để áp dụng caching vào lời gọi ứng dụng; provider phía dưới có thể là Caffeine hoặc Redis. Annotation không thay thế quyết định về khóa, tính mới và quyền truy cập.

Chọn công nghệ **sau khi** phạm vi dữ liệu và yêu cầu nhất quán đã rõ; bài này chỉ dùng các lựa chọn trên để làm rõ chi phí và ranh giới, chưa triển khai chúng.

## 6. Ước lượng lợi ích bằng số liệu

### 6.1. Mô hình thời gian trung bình

Giả sử một request đọc có:

- `T_khác = 70 ms`: xác thực, xử lý và serialize.
- `T_nguồn = 210 ms`: đọc dữ liệu tại nguồn.
- `T_cache = 4 ms`: tra cứu cache ở cả hit và miss.
- `h = 0,80`: hit rate dự kiến trên những request đủ điều kiện.

Nếu miss phải đọc nguồn như cũ và tạm bỏ qua chi phí ghi cache, mô hình đơn giản là:

~~~text
T_trước ≈ T_khác + T_nguồn
        ≈ 70 + 210 = 280 ms

E[T_sau] ≈ T_khác + T_cache + (1 - h) × T_nguồn
         ≈ 70 + 4 + 0,20 × 210 = 116 ms
~~~

Đây là ước lượng **trung bình**, không phải cam kết p95 giảm xuống 116 ms. Khi miss chiếm 20% request, các request miss vẫn có thể nằm ở vùng p95/p99; cold start, hết hạn cùng lúc, thời gian ghi cache và tranh chấp khóa cũng có thể làm tail latency tăng. Cần đo phân bố độ trễ thật.

Nếu chỉ 30% thời gian request đến từ đoạn có thể loại bỏ, giới hạn cải thiện tổng thể cũng sẽ nhỏ dù bản thân đoạn đó nhanh hơn rất nhiều (ý tưởng của định luật Amdahl). Hãy ưu tiên các đoạn nằm trên đường tới hạn và có tỷ trọng đáng kể.

### 6.2. Ước lượng giảm tải nguồn

Nếu hệ thống có 120 request/giây, 70% request đi qua đoạn đọc đang xét, và trong số đó đạt hit rate 80%, số lần đọc nguồn có thể tránh xấp xỉ:

~~~text
120 × 0,70 × 0,80 = 67,2 lần đọc/giây
~~~

Phép tính giả định mỗi request đủ điều kiện vốn tạo một lần đọc nguồn và một hit thay được lần đọc ấy. Nó không áp dụng nguyên xi nếu một request có nhiều query, cache bị bypass, hoặc traffic tăng do hệ thống nhanh hơn.

Kiểm tra thêm chi phí dung lượng. Chẳng hạn 100.000 entry × 2 KB payload = khoảng **200 MB dữ liệu thô**; còn phải cộng key, metadata, cấu trúc lưu trữ, fragmentation, dự phòng và bản sao/replica. Dữ liệu có cardinality cao có thể lấp đầy cache nhưng ít lượt hit.

### 6.3. Điểm hòa vốn

Cache có giá trị nếu **lợi ích thực đo** (độ trễ, tải DB, khả năng chịu tải) lớn hơn tổng chi phí (lookup, ghi, bộ nhớ, vận hành, đồng bộ và sai lệch dữ liệu). Với read path rất rẻ hoặc hit rate thấp, thêm một tầng cache có thể khiến hệ thống chậm hơn.

Để ước lượng hit rate trước khi triển khai, có thể phân tích phân bố tần suất của khóa từ log đã giảm nhạy cảm, hoặc chạy một **shadow key counter** chỉ ghi nhận thống kê trong cửa sổ TTL mà không phục vụ kết quả từ cache. Kết quả vẫn cần kiểm chứng bằng lưu lượng thật.

## 7. Cách ra quyết định “tối ưu nguồn hay thêm cache?”

| Tiêu chí | Nghiêng về tối ưu nguồn trước | Nghiêng về thử cache có kiểm soát |
| --- | --- | --- |
| Truy vấn | Scan lớn, N+1, sort thừa, chỉ mục sai | Truy vấn đã hợp lý nhưng đọc lặp lại tốn tài nguyên |
| Tần suất key | Phần lớn khóa chỉ truy cập một lần | Nhóm khóa nóng được truy cập nhiều lần trong TTL |
| Tính mới | Phải thấy mọi cập nhật ngay | Có giới hạn stale rõ ràng hoặc invalidation đáng tin |
| Quyền truy cập | Key khó bao quát ngữ cảnh bảo mật | Phạm vi chia sẻ dữ liệu và key được xác định rõ |
| Dung lượng | Working set lớn, giá trị lưu thấp | Working set vừa khả năng lưu và hit đủ cao |
| Kết quả đo | P95 đạt SLO sau khi sửa query | SLO/tải nguồn vẫn không đạt sau tối ưu phù hợp |

Không có ngưỡng hit rate “tốt” chung cho mọi sản phẩm: 30% hit có thể đáng giá với phép tính rất đắt, trong khi 90% hit vẫn không đủ nếu sai lệch kết quả không được phép.

**Ví dụ quyết định:** p95 `GET /api/products` là 480 ms, query thường đọc nhiều hàng rồi sắp xếp. Sau khi sửa truy vấn và đánh giá chỉ mục, p95 giảm còn 250 ms ở cùng mức 120 request/giây, lỗi và tài nguyên đều trong ngưỡng. Với SLO 300 ms, **chưa cần thêm cache**. Nếu sau tối ưu p95 vẫn cao do hàng nghìn lượt đọc lặp lại 200 bản ghi gần như tĩnh, mới chuyển sang thử cache theo nhóm bản ghi này.

## 8. Thử nghiệm nhỏ trước khi mở rộng

Một phép thử có ý nghĩa cần trả lời: “Cache này có giải quyết đúng nút thắt với chi phí và rủi ro chấp nhận được không?”

1. **Khóa baseline:** giữ tương đương workload, dữ liệu, cấu hình, số instance, mức tải và thời gian quan sát; lưu lại p50/p95/p99, throughput, lỗi, DB query/s, CPU, connection wait.
2. **Chọn một ứng viên:** ví dụ chỉ cache metadata sản phẩm công khai, thay vì toàn bộ response có giá cá nhân hóa hoặc tồn kho tức thời.
3. **Định nghĩa hành vi:** key có tenant/ngôn ngữ/phiên bản nếu cần; thời hạn hợp lệ; quy tắc invalidation; cách xử lý miss, lỗi cache và nhiều miss đồng thời. Khi rất nhiều request cùng miss một key, có thể phát sinh **cache stampede** và nguồn bị quá tải.
4. **Chạy đối chứng:** cùng phân bố lưu lượng, thử ở mức nhỏ với cơ chế bật/tắt rõ ràng; đo cả thời kỳ cold và warm.
5. **Đọc kết quả:** ngoài hit rate phải xét p95/p99, số truy vấn thật sự được loại bỏ, bộ nhớ, lỗi, dữ liệu stale và tỷ lệ lỗi khi cache không sẵn sàng.

Mẫu bảng đánh giá (các ngưỡng bên dưới chỉ là **ví dụ**, phải điều chỉnh theo SLO thật):

| Chỉ tiêu | Trước thử | Tiêu chí chấp nhận |
| --- | --- | --- |
| API p95 tại 120 req/s | 380 ms | ≤ 300 ms |
| API p99 | 850 ms | Không xấu đi do stampede/timeout |
| Số lần đọc DB/giây của đoạn được cache | 90 | Giảm đáng kể, xác nhận tại DB |
| Lỗi 5xx | 0,2% | < 1%, không tăng bất thường |
| Độ cũ dữ liệu | Đọc trực tiếp nguồn | Trong giới hạn sản phẩm đã cam kết |
| Memory/cache eviction | Chưa có | Trong budget và không thrash |

Nếu hit rate thấp hơn dự kiến, response sai ngữ cảnh, dữ liệu cũ quá ngưỡng, p99 tăng hoặc lỗi hệ thống tăng, dừng thử nghiệm và quay lại nguyên nhân đã đo. Một dashboard hit rate cao **không đủ** để kết luận thành công nếu DB, latency hoặc tính đúng đắn không cải thiện.

## 9. Bài tập tình huống

Giả sử có bốn luồng với số liệu minh họa sau (các độ trễ là p95 của endpoint, thời gian dependency chỉ là dấu hiệu cần kiểm tra thêm):

| Luồng | Dữ liệu quan sát | Hướng điều tra đầu tiên |
| --- | --- | --- |
| A. `GET /products/{id}` | 150 req/s; 70% lượt đọc tập trung vào 5% sản phẩm; metadata đổi mỗi ngày; DB tốn tài nguyên | Đọc plan, đo mức lặp trong TTL, xem xét cache metadata |
| B. `GET /search?q=...` | 50 req/s; 95% tổ hợp query chỉ xuất hiện một lần; p95 cao khi search index bận | Tối ưu search/index và tải trước |
| C. `POST /checkout` | p95 650 ms; trong trace, thanh toán bên ngoài chậm 520 ms | Timeout/retry và phối hợp downstream; không cache kết quả thanh toán |
| D. `GET /orders` | p95 500 ms; một request chạy 45 truy vấn nhỏ | Tìm và sửa N+1, đo lại |

**Câu hỏi:** Luồng nào nên được ưu tiên **đánh giá cache** sau các kiểm tra cơ bản? Bạn cần thêm dữ liệu nào trước khi quyết định?

**Gợi ý đáp án:** A có tín hiệu tốt nhất vì nhiều lượt đọc lặp và metadata đổi ít; trước khi triển khai cần đo query plan, key gồm tenant/ngữ cảnh nào, hit rate trong TTL, dung lượng, sự kiện cập nhật và độ cũ được phép. B có cardinality cao nên hit có thể thấp; C nằm ở dependency nhạy cảm về kết quả; D có vấn đề N+1 cần sửa tại nguồn trước. Không luồng nào nên được cấp cache chỉ từ một số p95.

## 10. Phiếu quyết định có thể dùng trong dự án

Điền các mục sau trước khi đề xuất cache trong review thiết kế:

~~~text
Endpoint / luồng đọc:
SLO (p95/p99, lỗi, tải cao điểm):
Baseline và điều kiện đo:
Đoạn trên critical path đang tốn thời gian:
Bằng chứng từ trace / metrics / query plan:
Các tối ưu nguồn đã thử và kết quả:
Dữ liệu hoặc phép tính ứng viên:
Key logic (tenant, quyền, tham số, phiên bản...):
Tần suất trùng key trong TTL; hit rate dự kiến:
Số lần đọc/tính toán nguồn có thể tránh:
Kích thước working set và ngân sách bộ nhớ:
Giới hạn stale, sự kiện invalidation, hậu quả dữ liệu sai:
Cách xử lý miss, stampede và lỗi tầng cache:
Tiêu chí thử nghiệm và điều kiện dừng:
Quyết định: tối ưu nguồn / thử cache / không cache
~~~

Khi phiếu này có số liệu rõ ràng, việc lựa chọn Caffeine, Redis, Spring Cache, TTL, eviction hay chiến lược invalidation ở các bài sau sẽ dựa trên **phạm vi dữ liệu và mục tiêu vận hành xác thực**. Nguyên tắc cốt lõi: **đo → xác định nguyên nhân → tối ưu nguồn → kiểm tra mức lặp của dữ liệu → thử cache → đo lại**.
