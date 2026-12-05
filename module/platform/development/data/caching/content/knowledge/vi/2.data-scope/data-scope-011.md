# Đặt mục tiêu độ trễ, tải nguồn và giới hạn tài nguyên

> **Chương:** Phạm vi dữ liệu  
> **Module:** `DATA_CACHING`

## 1. Bắt đầu từ yêu cầu vận hành

Thiết kế cache cần bắt đầu bằng câu hỏi hệ thống phải phục vụ ai, ở mức tải nào và với chất lượng ra sao. Cache giúp giảm độ trễ và số lần gọi nguồn dữ liệu, nhưng bản thân cache cũng tiêu thụ bộ nhớ, CPU, mạng và công sức vận hành. Một cấu hình có hit rate cao vẫn có thể thất bại nếu chiếm hết heap của ứng dụng, làm Redis quá tải hoặc giữ quá nhiều dữ liệu không còn giá trị.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải lên nguồn dữ liệu trong khi kiểm soát tính đúng đắn, độ mới và dung lượng. Vì vậy, trước khi chọn cache key, TTL, eviction, invalidation hay công nghệ như Caffeine và Redis, cần chuyển yêu cầu sản phẩm thành các ngân sách có thể đo:

- **Ngân sách độ trễ:** thời gian phản hồi tối đa mong muốn ở các phân vị p50, p95, p99 và điều kiện tải tương ứng.
- **Ngân sách tải nguồn:** số truy vấn/giây, số kết nối đồng thời, CPU hoặc I/O mà database hay dịch vụ nguồn có thể dành cho luồng đọc đang xét.
- **Ngân sách tài nguyên cache:** bộ nhớ tối đa, CPU, băng thông mạng, số kết nối, số entry và chi phí làm mới.
- **Ngân sách độ mới:** thời gian tối đa mà dữ liệu được phép chậm so với nguồn, theo mục đích sử dụng.
- **Ngân sách lỗi:** tỷ lệ lỗi và thời gian gián đoạn có thể chấp nhận; cách xử lý khi cache hoặc nguồn không hoạt động.

Các ngân sách phải được xác định cùng nhau. TTL dài hơn có thể tăng hit rate nhưng cũng tăng tuổi dữ liệu và lượng bộ nhớ cần giữ. Giới hạn cache nhỏ hơn có thể giảm chi phí bộ nhớ nhưng làm eviction và cache miss tăng, khiến tải nguồn cao hơn.

## 2. Mô tả workload trước khi đặt con số

Không thể chọn mục tiêu hợp lý nếu chỉ biết “API có nhiều lượt đọc”. Hãy lập hồ sơ lưu lượng cho từng endpoint hoặc nhóm dữ liệu.

| Thuộc tính workload | Cần thu thập | Vì sao ảnh hưởng đến cache |
| --- | --- | --- |
| Lưu lượng | RPS trung bình, peak RPS, burst, mùa vụ và thời gian duy trì peak | Xác định tải cần chịu và quy mô miss có thể dồn về nguồn |
| Phân bố key | Số key khác nhau, tỷ lệ truy cập vào top key, độ lệch giữa key nóng và key lạnh | Quyết định cache có giữ được working set hay không |
| Mẫu đọc/ghi | Tỷ lệ đọc/ghi, số lần cập nhật, batch update, invalidation mỗi giây | Ảnh hưởng TTL, chi phí làm mới và nguy cơ dữ liệu cũ |
| Kích thước dữ liệu | Kích thước key, payload, metadata và phân bố kích thước | Quyết định memory footprint và băng thông |
| Đường đi yêu cầu | Số lần đọc nguồn cho một cache miss, fan-out tới nhiều service, truy vấn phụ | Một miss có thể tạo nhiều truy vấn nguồn |
| Phạm vi phân tách | Tenant, người dùng, locale, quyền, phiên bản dữ liệu | Làm tăng cardinality và ảnh hưởng an toàn của cache key |
| Độ mới | Tốc độ thay đổi của dữ liệu, thời gian lan truyền sự kiện, yêu cầu read-after-write | Giới hạn TTL và lựa chọn invalidation |

### 2.1. Đo tải thật thay vì chỉ dùng trung bình

RPS trung bình che khuất các đợt tải ngắn. Ví dụ một API trung bình có 400 request/giây nhưng tăng lên 2.000 request/giây trong 30 giây sau khi gửi thông báo. Nếu chỉ sizing theo mức trung bình, cache và nguồn có thể không chịu được burst.

Nên phân biệt:

- **Average load:** tải trung bình trong cửa sổ đủ dài, hữu ích để ước tính chi phí vận hành.
- **Peak load:** tải cao nhất theo cửa sổ đo đã chọn, hữu ích để sizing năng lực phục vụ.
- **Burst:** lưu lượng tăng đột ngột trong khoảng thời gian ngắn, hữu ích để kiểm tra queue, connection pool và cache stampede.
- **Sustained peak:** tải cao được duy trì đủ lâu để bộ nhớ, GC, CPU, kết nối và nguồn bộc lộ giới hạn.

Ghi lại cả tốc độ tăng tải và thời gian giữ tải. Hai hệ thống có cùng peak RPS nhưng một hệ thống chỉ tăng trong 2 giây, hệ thống còn lại giữ trong 20 phút sẽ tạo ra áp lực vận hành khác nhau.

### 2.2. Phân bố key quyết định working set

Nếu 90% request tập trung vào 5% key, một cache có thể đạt hit rate tốt với dung lượng vừa phải. Nếu request phân bố gần như đồng đều trên hàng triệu key, cùng dung lượng đó có thể không giữ được tập dữ liệu đang hoạt động.

Đừng chỉ đếm tổng số bản ghi trong database. Hãy đo số key được truy cập trong một cửa sổ thời gian phù hợp với TTL dự kiến, tần suất truy cập theo key và kích thước thực tế của từng nhóm. Đây là **working set** mà cache cần giữ để phục vụ phần lớn lượt đọc.

## 3. Đặt ngân sách độ trễ

### 3.1. Xác định SLO ở đầu API

Độ trễ mà người dùng cảm nhận là độ trễ đầu cuối của request. Nó bao gồm thời gian ở gateway, ứng dụng, cache, mạng, nguồn dữ liệu, xử lý và tuần tự hóa phản hồi. Không nên đặt SLO dựa riêng vào thời gian gọi `cache.get()`.

Một mục tiêu cần ghi rõ ít nhất:

1. Endpoint hoặc hành động nào được đo.
2. Phân vị nào được cam kết, chẳng hạn p95 hoặc p99.
3. Mức tải và loại workload áp dụng.
4. Cửa sổ thời gian đánh giá.
5. Điều kiện dữ liệu và lỗi có được tính vào hay không.

Ví dụ: “Với `GET /catalog/products/{id}` ở peak 1.500 RPS trong 15 phút, p95 dưới 120 ms và p99 dưới 250 ms; request thành công được tính theo hợp đồng API”. Câu này có thể kiểm chứng hơn câu “API phải nhanh”. Các con số là ví dụ minh họa, cần được xác nhận bằng yêu cầu sản phẩm và đo baseline.

### 3.2. Chia latency budget theo từng đoạn

Giả sử mục tiêu đầu cuối là 120 ms. Nhóm phát triển có thể lập ngân sách nội bộ như sau:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Gateway và mạng vào | 10 ms |
| Xử lý ứng dụng trước/sau cache | 20 ms |
| Cache lookup (bao gồm mạng nếu dùng Redis) | 5 ms |
| Đọc nguồn khi miss | 70 ms |
| Tuần tự hóa và trả phản hồi | 10 ms |
| Dự phòng biến động | 5 ms |
| **Tổng** | **120 ms** |

Đây là ngân sách lập kế hoạch, không phải phép cộng các p95 độc lập để suy ra p95 đầu cuối. Độ trễ các thành phần có phân bố và tương quan khác nhau; muốn xác nhận SLO vẫn phải đo toàn bộ request. Khi có cache local Caffeine, cache lookup có thể rất nhanh nhưng không được giả định là bằng 0. Với Redis, cần tính thêm mạng, connection pool và tải Redis.

Đường cache hit và cache miss cần được theo dõi riêng. Nếu miss chỉ chiếm 5% request, p95 đầu cuối có thể nằm trong nhóm miss tùy phân bố thực tế; vì vậy p95 của cache hit đẹp không đảm bảo p95 của API đạt mục tiêu.

### 3.3. Không dùng trung bình để thay cho percentile

Giả sử 92% request là hit mất 4 ms và 8% là miss mất 75 ms. Trung bình có trọng số là:

```text
Latency trung bình ≈ 0,92 × 4 ms + 0,08 × 75 ms
                  ≈ 9,68 ms
```

Con số 9,68 ms không có nghĩa p95 là 9,68 ms. Vì miss chiếm 8%, p95 có thể nằm trong nhóm miss và gần vùng độ trễ miss. Hãy thu thập histogram hoặc phân vị ở cấp request thay vì suy ra percentile từ trung bình.

Cache nên được đánh giá ở cả điều kiện warm (cache đã có working set) và cold (cache rỗng hoặc vừa khởi động). Khởi động lại toàn bộ instance, deploy đồng loạt hoặc mất Redis có thể làm nhiều request chuyển sang miss trong cùng thời điểm.

## 4. Đặt ngân sách tải cho nguồn dữ liệu

Mục tiêu quan trọng của cache là giới hạn tải lên database hoặc dịch vụ nguồn. Để sizing, cần biết nguồn chịu được bao nhiêu truy vấn/giây sau khi đã trừ tải của các luồng khác.

### 4.1. Ước lượng miss rate và origin QPS

Với giả định mỗi request cần một cache key và mỗi miss gọi nguồn đúng một lần:

```text
Miss RPS = Request RPS × (1 − Hit ratio)
Origin QPS = Miss RPS × Số lần gọi nguồn trên mỗi miss
```

Nếu một miss cần nhiều truy vấn hoặc gọi nhiều dịch vụ, phải tính số lần gọi nguồn thực tế. Cũng cần cộng tải từ refresh nền, prewarm, retry và các luồng không đi qua cache.

**Ví dụ:** API nhận 2.000 request/giây. Hit ratio mục tiêu 92%. Mỗi miss tạo trung bình 1,5 truy vấn tới nguồn do endpoint cần đọc thêm dữ liệu liên quan.

```text
Miss RPS = 2.000 × (1 − 0,92) = 160
Origin QPS từ miss = 160 × 1,5 = 240
```

Như vậy nguồn phải xử lý khoảng 240 truy vấn/giây cho luồng này, chưa tính refresh nền, retry, ghi dữ liệu và các consumer khác. Hit ratio 92% chỉ có ý nghĩa khi được đo trên workload và cửa sổ thời gian đã định.

### 4.2. Tính hit ratio tối thiểu từ ngân sách nguồn

Có thể đảo công thức để ước tính hit ratio cần đạt. Nếu nguồn chỉ có ngân sách 300 QPS cho luồng đọc này, request rate là 2.000 RPS và mỗi miss tạo 1,5 truy vấn:

```text
Origin QPS = Request RPS × (1 − h) × Calls per miss
300       ≥ 2.000 × (1 − h) × 1,5
1 − h     ≤ 300 / 3.000
h         ≥ 0,90  (90%)
```

Hit ratio tối thiểu theo mô hình đơn giản là 90%. Nếu đặt mục tiêu 92%, tải nguồn ước tính là 240 QPS, để lại 60 QPS trong ngân sách 300 QPS cho biến động. Phần dự phòng này không thay thế việc dành ngân sách riêng cho các luồng khác.

Không nên biến hit ratio thành mục tiêu duy nhất. Một cache có thể tăng hit ratio bằng cách giữ dữ liệu quá lâu, làm sai ngân sách độ mới; hoặc lưu quá nhiều key để đạt hit cao, vượt giới hạn bộ nhớ. Mục tiêu đúng là **giữ tải nguồn trong ngân sách trong khi vẫn đạt yêu cầu độ mới và tài nguyên**.

### 4.3. Dự phòng cho stampede, retry và refresh

Origin QPS tính theo hit ratio bình thường chưa phản ánh trường hợp nhiều request cùng miss một hot key. Nếu 500 request đồng thời đọc một key vừa hết hạn và không có request coalescing, nguồn có thể nhận hàng trăm truy vấn cho cùng dữ liệu.

Khi lập ngân sách, phải tính đến:

- **Concurrent miss:** số request đồng thời có thể miss cùng key hoặc cùng nhóm key.
- **Retry amplification:** retry từ ứng dụng, gateway và thư viện client có thể nhân số lần gọi nguồn.
- **Refresh traffic:** tác vụ làm mới trước hạn hoặc prewarm cũng tiêu thụ QPS.
- **Cold start:** nhiều instance mới khởi động cùng lúc có thể cùng tải dữ liệu vào cache local.
- **Fallback:** khi cache hỏng hoặc timeout, lượng đọc có thể dồn trực tiếp về database.

Giới hạn concurrency, single-flight, TTL jitter, timeout và circuit breaker giúp kiểm soát các tình huống này. Khi cache lỗi, không nên cho mọi request fallback vô hạn vào nguồn; cần bulkhead, rate limit hoặc cơ chế từ chối sớm theo hợp đồng.

## 5. Đặt giới hạn bộ nhớ cache

### 5.1. Ước lượng footprint theo entry

Payload trong JSON hoặc object không phải toàn bộ bộ nhớ mà cache sử dụng. Một entry còn có key, metadata, cấu trúc dữ liệu nội bộ, tham chiếu object, alignment và overhead của runtime hoặc provider. Redis còn có overhead của cấu trúc dữ liệu và allocator; Caffeine chịu overhead object trên JVM.

Ước lượng ban đầu:

```text
Cache memory ≈ Entry count × Measured resident size per entry
```

Trong đó `Measured resident size per entry` nên lấy từ thử nghiệm trên đúng phiên bản runtime, cấu trúc dữ liệu và provider. Không lấy kích thước payload tuần tự hóa làm con số resident chính xác.

**Ví dụ:** đo trên môi trường thử nghiệm cho thấy một entry trung bình chiếm khoảng 4 KB trong cache local. Nếu cần giữ 100.000 entry:

```text
100.000 × 4 KB ≈ 400.000 KB ≈ 400 MB (xấp xỉ)
```

Nếu triển khai 4 instance Caffeine và mỗi instance giữ cùng working set, tổng bộ nhớ ứng dụng dành cho cache có thể xấp xỉ 1,6 GB. Mỗi JVM vẫn phải tự đủ bộ nhớ cho cache của nó; không thể lấy tổng RAM bốn máy để kết luận một JVM có đủ heap.

Nếu dự phòng thêm 30% cho dao động kích thước và vận hành, mục tiêu lập kế hoạch sẽ khoảng 520 MB mỗi instance trong ví dụ này. 30% chỉ là giả định minh họa, cần điều chỉnh theo GC, heap còn lại và tải thực tế.

### 5.2. Dùng giới hạn cứng và headroom

Cache nên có giới hạn kích thước hoặc trọng số rõ ràng. Với Caffeine, có thể dùng `maximumSize` hoặc `maximumWeight` cùng `weigher`. Với Redis, cần cấu hình `maxmemory` và chính sách `maxmemory-policy` phù hợp. TTL không thay thế giới hạn dung lượng: nếu key được tạo nhanh hơn tốc độ hết hạn, cache vẫn có thể tăng bộ nhớ rất lớn trước khi entry cũ hết hạn.

Headroom là phần tài nguyên để hệ thống chịu được dao động và thao tác vận hành. Ví dụ, không nên đặt `maxmemory` của Redis bằng toàn bộ RAM máy vì Redis còn cần bộ nhớ cho tiến trình, replication, client buffer, persistence và hệ điều hành. Tương tự, không dành toàn bộ JVM heap cho Caffeine vì ứng dụng còn cần object nghiệp vụ, request, thread và GC.

Hãy đặt cảnh báo trước ngưỡng cạn tài nguyên, theo dõi xu hướng tăng và xác định hành động khi chạm giới hạn: eviction, giảm admission, giảm TTL, từ chối một số nhóm key hay tăng capacity. Hành động phải phù hợp mục tiêu độ mới và tải nguồn.

### 5.3. Cardinality, kích thước và TTL cùng quyết định dung lượng

Số lượng entry có thể tăng nhanh nếu key chứa nhiều chiều như tenant, locale, người dùng, bộ lọc tìm kiếm và phiên bản. Một API có vài nghìn sản phẩm nhưng cache mọi tổ hợp bộ lọc tùy ý có thể tạo ra hàng triệu key.

Ước lượng dung lượng cần xét:

- Số key khác nhau được tạo trong một cửa sổ TTL.
- Kích thước trung bình và phân vị cao của entry.
- Tỷ lệ key thực sự được truy cập lại trước khi hết hạn.
- Số bản sao trên các instance hoặc replica.
- Metadata, cấu trúc nội bộ và buffer của provider.
- Tốc độ tạo key mới so với eviction và expiration.

TTL dài làm entry tồn tại lâu hơn và thường tăng working set. TTL ngắn làm entry rời cache sớm, có thể giảm bộ nhớ nhưng tăng miss. Eviction giúp giữ giới hạn cứng, nhưng eviction quá thường xuyên có thể làm nguồn nhận tải cao hơn.

## 6. Giới hạn CPU, mạng và kết nối

### 6.1. CPU và chi phí xử lý

Cache lookup không phải lúc nào cũng rẻ như nhau. Serialize/deserialize object lớn, nén dữ liệu, tính cache key phức tạp, sao chép object và xử lý nhiều cache miss có thể tiêu thụ CPU đáng kể. Refresh nền cũng dùng CPU trong lúc hệ thống đang phục vụ request.

Theo dõi CPU theo tiến trình và theo node cache, thời gian serialize, thời gian xử lý miss, GC pause, số tác vụ refresh và độ dài hàng đợi. Nếu CPU tăng sau khi bật cache, hãy kiểm tra kích thước payload, số lần serialize, contention và cách dùng client trước khi kết luận cache đã giảm tải.

### 6.2. Băng thông và độ trễ mạng

Cache phân tán như Redis có thêm một lượt giao tiếp qua mạng. Với dữ liệu nhỏ, chi phí mạng có thể chiếm phần lớn latency lookup; với payload lớn hoặc RPS cao, băng thông và copy buffer trở thành giới hạn.

Ước lượng lưu lượng thô:

```text
Network throughput ≈ Requests to cache per second × Average bytes transferred
```

Phải tính cả chiều đọc và ghi, overhead giao thức, replication và refresh. Ví dụ 5.000 lượt đọc/giây, mỗi lượt truyền trung bình 8 KB, tạo ra khoảng 40 MB/s dữ liệu payload theo chiều đọc, chưa tính overhead. Đây là ước lượng băng thông, không phải phép đo mạng thực tế.

Cache local Caffeine tránh một network hop đến cache nhưng nhân bộ nhớ trên từng JVM và cần cơ chế invalidation giữa instance. Redis chia sẻ cache qua mạng, giảm việc nhân toàn bộ dữ liệu trong mỗi JVM nhưng tạo phụ thuộc vào Redis và mạng. Lựa chọn cần dựa trên ngân sách độ trễ, tài nguyên và cách đồng bộ dữ liệu.

### 6.3. Connection pool và concurrency

Tăng số connection tới Redis hoặc database không tự động tăng throughput. Quá nhiều connection có thể làm tăng context switching, bộ nhớ và tranh chấp ở server. Quá ít connection có thể tạo hàng chờ và tăng p99.

Hãy xác định timeout kết nối, timeout lệnh, giới hạn pool, concurrency tối đa và thời gian chờ. Đối với đường fallback từ cache sang database, cần giới hạn số request đồng thời để bảo vệ connection pool của nguồn. Khi nguồn đã quá tải, retry liên tục thường làm tình hình xấu hơn.

## 7. Ví dụ thiết kế ngân sách tổng hợp

Giả sử nhóm phát triển phục vụ API đọc thông tin danh mục. Các con số sau là giả định để minh họa cách biến yêu cầu thành chỉ tiêu đo lường.

### 7.1. Yêu cầu và workload

| Thuộc tính | Giả định |
| --- | ---: |
| Peak request rate | 2.000 RPS |
| Thời gian peak cần chịu | 15 phút |
| Cache hit ratio mục tiêu | ≥ 92% |
| Số truy vấn nguồn trung bình trên mỗi miss | 1,5 |
| Ngân sách nguồn cho luồng này | 300 QPS |
| Kích thước entry resident đã đo | 4 KB |
| Working set cần giữ | 100.000 entry |
| Số instance ứng dụng | 4 |

### 7.2. Mục tiêu vận hành

| Mục tiêu | Chỉ tiêu minh họa | Cách xác minh |
| --- | --- | --- |
| Độ trễ | p95 ≤ 120 ms, p99 ≤ 250 ms tại 2.000 RPS | Load test đầu cuối, tách hit/miss và quan sát histogram |
| Tải nguồn | ≤ 300 QPS cho luồng đọc danh mục | Đếm truy vấn nguồn, gồm miss, refresh và retry |
| Độ mới | 99% cập nhật danh mục xuất hiện trong ≤ 30 giây | Ghi version ở nguồn và so sánh version được phục vụ |
| Bộ nhớ Caffeine | Khoảng 400 MB/instance cho working set, cộng headroom đã duyệt | Đo resident heap, GC và số entry trên từng JVM |
| Burst | Không vượt concurrency nguồn đã phân bổ khi key nóng hết hạn | Kiểm thử đồng thời và quan sát DB connection/QPS |

Với hit ratio 92%, origin QPS ước tính là 240, thấp hơn ngân sách 300 QPS. Phần chênh 60 QPS cần được giữ cho refresh, dao động và tải phát sinh trong phạm vi đã phân bổ; nếu các luồng khác cũng dùng chung nguồn thì phải trừ tải của chúng trước.

Nếu cache local được nhân trên bốn instance, mỗi instance có thể cần khoảng 400 MB cho cùng working set theo số đo giả định. Khi cộng headroom 30%, mục tiêu lập kế hoạch xấp xỉ 520 MB mỗi instance. Nhóm cần xác nhận heap khả dụng và tác động GC trước khi chấp nhận cấu hình.

### 7.3. Khi một mục tiêu không đạt

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng điều chỉnh có kiểm soát |
| --- | --- | --- |
| p95 đạt nhưng p99 tăng cao | Miss đồng thời, hot key, Redis timeout, hàng chờ pool | Single-flight, TTL jitter, timeout hợp lý, giới hạn concurrency |
| Origin QPS vượt ngân sách | Hit ratio thấp, key cardinality lớn, eviction, retry hoặc refresh quá nhiều | Xem working set, admission, refresh rate, cache key và retry policy |
| Bộ nhớ tăng liên tục | Key không giới hạn, TTL quá dài, payload lớn, entry không hết hạn | Giới hạn size/weight, rà soát cardinality, đo kích thước resident và TTL |
| Độ mới không đạt | TTL dài, invalidation thất lạc, replica trễ, cache local chưa đồng bộ | Đo version, kiểm tra event flow, rút ngắn cửa sổ stale hoặc đổi đường đọc |
| Cache làm CPU/GC tăng | Nhiều object lớn, serialize, copy hoặc heap pressure | Giảm payload, điều chỉnh cấu trúc dữ liệu, giới hạn cache và đo GC |
| Redis network trở thành bottleneck | Payload lớn, RPS cao, nhiều round trip, connection pool không phù hợp | Batch có giới hạn, giảm payload, đặt cache gần ứng dụng và đo băng thông |

Không điều chỉnh TTL hoặc tăng dung lượng một cách độc lập. Mỗi thay đổi phải được kiểm tra lại trên cả bốn nhóm: latency, origin load, freshness và resource usage.

## 8. Chuyển ngân sách thành cấu hình cache

Sau khi có workload và ngân sách, mới chọn cấu hình cho từng lớp cache.

### 8.1. Caffeine trong ứng dụng

Caffeine phù hợp khi cần cache local với độ trễ thấp. Cần chọn giới hạn `maximumSize` hoặc `maximumWeight`, chính sách expiration, cách nạp dữ liệu và cách xử lý invalidation giữa các instance. Một cấu hình minh họa:

```java
Cache<String, ProductView> productCache = Caffeine.newBuilder()
    .maximumWeight(400_000_000L)
    .weigher((String key, ProductView value) -> estimateWeight(key, value))
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Đây là ví dụ API Caffeine; `maximumWeight` ở đây là trọng số do `weigher` trả về, không mặc nhiên là số byte heap chính xác. Hàm `estimateWeight` cần được định nghĩa và hiệu chỉnh bằng đo đạc. Nếu cần giới hạn bộ nhớ nghiêm ngặt, hãy theo dõi heap thực tế và giữ headroom cho JVM.

### 8.2. Redis dùng chung

Với Redis, cần xác định `maxmemory`, eviction policy, TTL theo nhóm dữ liệu, timeout, connection pool và yêu cầu replication. Theo dõi memory used, fragmentation, evicted keys, expired keys, command latency, connected clients và network throughput.

Một key có TTL không đảm bảo Redis sẽ chỉ dùng lượng bộ nhớ đã dự tính: số key tạo mới, kích thước value, replication và buffer đều ảnh hưởng. Cần kiểm tra chính sách khi chạm `maxmemory`, đặc biệt nếu cùng Redis còn chứa dữ liệu không thể eviction.

### 8.3. Spring Cache là lớp tích hợp

Spring Cache cung cấp abstraction như `@Cacheable`, `@CachePut` và `@CacheEvict`. Annotation giúp tổ chức thao tác cache trong ứng dụng, nhưng ngân sách tài nguyên phụ thuộc cache provider và cấu hình thực tế. Cùng một annotation có thể chạy với Caffeine local hoặc Redis phân tán và có đặc tính latency, memory, failure khác nhau.

Do đó, khi đặt mục tiêu, hãy ghi rõ provider, cache manager, TTL, giới hạn dung lượng và hành vi khi provider lỗi. Đừng xem việc thêm `@Cacheable` là bằng chứng rằng tải nguồn, bộ nhớ hoặc độ trễ đã nằm trong ngân sách.

## 9. Quy trình kiểm chứng và điều chỉnh

Một chu kỳ kiểm chứng nên có các bước sau:

1. **Đo baseline:** chạy workload đại diện khi chưa bật cache hoặc dùng cấu hình đối chứng; ghi latency p50/p95/p99, origin QPS, CPU, memory và lỗi.
2. **Warm cache:** nạp working set, chạy tải ổn định và đo hit ratio, origin QPS, độ trễ, memory resident và network.
3. **Peak và burst:** tăng tải tới peak đã định, sau đó tạo burst; kiểm tra hot key, queue, connection pool và stampede.
4. **Thử dữ liệu thay đổi:** cập nhật nguồn, đo thời gian version mới xuất hiện qua từng instance và xác nhận ngân sách độ mới.
5. **Thử giới hạn tài nguyên:** đưa cache gần ngưỡng size/memory, quan sát eviction, GC, Redis maxmemory và tác động tới nguồn.
6. **Thử lỗi phụ thuộc:** làm cache chậm hoặc mất kết nối, rồi mô phỏng nguồn chậm/hỏng; xác nhận timeout, fallback, circuit breaker và giới hạn stale theo từng endpoint.
7. **Chốt SLO và cảnh báo:** chỉ chấp nhận cấu hình khi các mục tiêu đạt đồng thời trong workload đã thống nhất; tạo cảnh báo có ngưỡng và người chịu trách nhiệm xử lý.

Đo trước và sau phải dùng cùng dữ liệu, cùng tỷ lệ đọc/ghi, cùng phân bố key và cùng mức tải. Nếu chỉ so sánh một bài test warm cache với một bài test cold database, kết quả sẽ không cho thấy tác động thực tế.

### Dashboard tối thiểu

| Nhóm | Chỉ số nên theo dõi |
| --- | --- |
| Độ trễ | API p50/p95/p99, cache hit latency, miss latency, Redis command latency, timeout |
| Tải nguồn | Origin QPS, query latency, connection pool usage, retry, fallback, refresh QPS |
| Cache | Hit/miss ratio, entry count, eviction, expiration, refresh failure, stampede waiters |
| Tài nguyên | JVM heap và GC pause, Caffeine estimated size/weight, Redis memory và fragmentation, CPU, network throughput |
| Độ mới | Tuổi entry, source version so với served version, invalidation delay, số phản hồi stale |
| Sẵn sàng | Success theo hợp đồng, lỗi theo dependency, thời gian circuit breaker mở, tỷ lệ fallback thành công |

Không chỉ đặt cảnh báo theo một ngưỡng cố định. Ví dụ, memory tăng nhanh cùng eviction và origin QPS tăng là tín hiệu khác với memory ổn định nhưng Redis latency tăng do mạng. Kết hợp nhiều chỉ số giúp tìm nguyên nhân và tránh hành động sai.

## 10. Checklist trước khi đưa cache vào vận hành

- [ ] Đã mô tả peak RPS, burst, thời gian peak và phân bố key.
- [ ] Đã đo baseline và xác định latency SLO ở đầu API.
- [ ] Đã tính origin QPS từ miss rate, fan-out, refresh và retry.
- [ ] Đã dành headroom cho database và các luồng dùng chung nguồn.
- [ ] Đã đo kích thước resident của entry và working set cần giữ.
- [ ] Đã đặt giới hạn size/weight hoặc `maxmemory` và ngưỡng cảnh báo.
- [ ] Đã tính bộ nhớ nhân bản trên các JVM hoặc replica.
- [ ] Đã xác định timeout, concurrency, connection pool và fallback.
- [ ] Đã đặt ngân sách độ mới và quy tắc invalidation theo nghiệp vụ.
- [ ] Đã thử cold start, hot key, burst, eviction và lỗi cache/nguồn.
- [ ] Đã có dashboard cho latency, origin load, freshness và tài nguyên.

## 11. Câu hỏi tự kiểm tra

**Tình huống A.** Một API nhận 1.000 RPS, hit ratio 85%, mỗi miss tạo hai truy vấn nguồn. Origin QPS ước tính là bao nhiêu?

**Gợi ý:** Miss RPS là `1.000 × 0,15 = 150`; origin QPS là `150 × 2 = 300`, chưa tính refresh và retry.

**Tình huống B.** Hit ratio tăng từ 90% lên 98% nhưng memory của Redis tăng gấp đôi và độ mới không còn đạt. Có nên tiếp tục tăng TTL?

**Gợi ý:** Chưa. Kiểm tra cardinality, working set, kích thước entry và nguyên nhân dữ liệu cũ. Hit ratio chỉ là một chỉ số; phải giữ ngân sách bộ nhớ và freshness.

**Tình huống C.** p50 giảm rõ rệt sau khi bật Caffeine nhưng p99 không đổi. Cần xem gì tiếp theo?

**Gợi ý:** Tách hit/miss latency, kiểm tra hot key, cold start, eviction, GC pause và các request phải đọc nguồn. p50 tốt không chứng minh tail latency đã đạt SLO.

**Tình huống D.** Bốn instance ứng dụng đều có cache local 500 MB. Có thể coi hệ thống chỉ dùng 500 MB cho cache không?

**Gợi ý:** Không. Mỗi instance giữ bộ nhớ riêng; tổng footprint trên bốn instance xấp xỉ 2 GB, chưa tính overhead và headroom. Mỗi JVM cũng phải đủ heap riêng.

## Ghi nhớ

Hãy đặt mục tiêu cache từ workload và hợp đồng dịch vụ: **độ trễ đầu cuối cần đạt, tải nguồn được phép tạo ra, dữ liệu được phép cũ bao lâu và tài nguyên cache được phép tiêu thụ**. Dùng peak và burst để sizing, phân bố key để ước lượng working set, miss rate để tính origin QPS, và số đo resident để giới hạn bộ nhớ. Sau đó kiểm chứng cùng lúc latency, origin load, freshness và resource usage trên Caffeine, Redis hoặc Spring Cache. Một cấu hình chỉ phù hợp khi tất cả ngân sách quan trọng cùng được đáp ứng trong điều kiện vận hành dự kiến.
