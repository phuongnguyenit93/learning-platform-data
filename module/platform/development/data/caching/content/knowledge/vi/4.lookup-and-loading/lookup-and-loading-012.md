# So sánh các chiến lược đọc theo độ trễ và độ phức tạp

> **Chương:** Tra cứu và nạp  
> **Module:** `DATA_CACHING`

## 1. Vì sao phải chọn chiến lược đọc?

Giả sử dịch vụ danh mục nhận hàng nghìn yêu cầu xem cùng một sản phẩm mỗi giây. Đọc trực tiếp database cho mọi yêu cầu dễ hiểu và thường thấy dữ liệu mới nhất theo mức nhất quán của nguồn, nhưng làm tăng thời gian phản hồi và lượng truy vấn. Đưa dữ liệu vào cache có thể cải thiện cả hai chỉ số, đổi lại phải quyết định **ai chịu trách nhiệm nạp dữ liệu khi miss, lúc nào làm mới, có được trả bản cũ hay không và xử lý lỗi thế nào**.

Trong module **DATA_CACHING**, ta học cách giảm độ trễ và tải nguồn bằng cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; các công cụ gồm Caffeine, Redis và Spring Cache. Bài này tập trung vào quyết định quan trọng ở **đường đọc**: chiến lược nào có lợi về latency, chiến lược nào có chi phí triển khai và vận hành cao hơn, và khi nào đánh đổi ấy xứng đáng.

Đánh giá cần tách ít nhất ba độ trễ:

- **Hit latency:** thời gian trả kết quả khi đã có bản cache hợp lệ.
- **Miss latency:** thời gian trả kết quả khi cần đọc nguồn hoặc chờ một lượt nạp đang diễn ra.
- **Tail latency (p95/p99):** thời gian phản hồi của nhóm request chậm nhất, thường nhạy với stampede, timeout, queue, GC và lỗi mạng.

Không có chiến lược đọc nào tối ưu cho tất cả dữ liệu. Một trang nội dung có thể chấp nhận kết quả cũ vài chục giây để giữ p99 thấp; thao tác xác nhận tồn kho hoặc giá thanh toán thường cần kiểm tra nguồn có thẩm quyền.

## 2. Năm kiểu tổ chức đường đọc thường gặp

### 2.1. Đọc trực tiếp nguồn (no-cache / bypass)

Mỗi lần nhận yêu cầu, ứng dụng gọi DB hoặc API nguồn và trả kết quả. Không có bước tra cache, nạp cache hay invalidation.

```text
Client → Service → Database/API nguồn → Service → Client
```

**Ưu điểm:** đường đi dễ hiểu, ít trạng thái thứ cấp, ít logic hết hạn và đồng bộ. **Nhược điểm:** thời gian đọc phụ thuộc trực tiếp nguồn; mọi request tạo tải nguồn, dễ bị ảnh hưởng khi traffic tăng. Ngay cả đọc trực tiếp nguồn cũng **không tự bảo đảm dữ liệu mới tuyệt đối** nếu nguồn là replica chậm hoặc có nhất quán cuối cùng.

Phù hợp với dữ liệu ít truy cập, dữ liệu nhạy cảm cần đọc có thẩm quyền, hoặc endpoint có khả năng cache hit thấp do mỗi request gần như duy nhất.

### 2.2. Cache-aside (lazy loading do ứng dụng điều khiển)

Ứng dụng chủ động kiểm tra cache; nếu miss, tự gọi nguồn rồi ghi cache trước khi trả kết quả:

```mermaid
flowchart TD
    A[Request] --> B{Ứng dụng tra cache}
    B -- Hit --> C[Trả kết quả cache]
    B -- Miss --> D[Ứng dụng gọi nguồn]
    D --> E[Ghi kết quả đủ điều kiện vào cache]
    E --> F[Trả kết quả mới]
```

Pseudo-code:

```text
read(id):
    key = makeKey(id, tenant, locale)
    value = cache.get(key)
    if value exists:
        return value

    value = source.read(id)
    if value is cacheable:
        cache.put(key, value, ttl)
    return value
```

Ứng dụng sở hữu logic miss, có thể quyết định không cache một số dữ liệu, dùng TTL theo nhóm hoặc chọn đường đọc có thẩm quyền cho thao tác đặc biệt. Đổi lại code phải xử lý get/put, lỗi, bất đồng bộ và tranh chấp. Nếu nhiều request cùng miss một key, phiên bản đơn giản phía trên có thể gọi DB nhiều lần.

### 2.3. Read-through (cache hoặc adapter nạp dữ liệu)

Caller chỉ gọi API đọc của cache, chẳng hạn `LoadingCache.get(key)`. Cache hoặc adapter đã cấu hình loader sẽ xử lý miss, đọc nguồn, lưu giá trị rồi trả kết quả:

```text
Client → Service → Cache.get(key)
                    ├─ hit  → trả entry
                    └─ miss → loader → nguồn → cache lưu → trả entry
```

**Độ trễ hit/miss** thường có cùng bản chất với cache-aside nếu sử dụng cùng cache, nguồn và chính sách. Khác biệt chính là **nơi đặt trách nhiệm nạp và phối hợp**, giúp service gọn hơn và tập trung chính sách vào một lớp. Caffeine `LoadingCache` hỗ trợ trực tiếp mô hình này. Redis `GET` thuần không tự truy vấn DB; muốn có giao diện read-through với Redis phải bổ sung adapter/loader ở ứng dụng hoặc hạ tầng.

Read-through không đồng nghĩa với “lúc nào cũng đọc từ cache và luôn mới”; entry hit vẫn có thể cũ cho đến khi bị invalidation hoặc hết hạn.

### 2.4. Refresh-ahead / stale-while-revalidate

Cache giữ giá trị đã nạp và chủ động hoặc theo lượt truy cập làm mới trước khi thực sự cần chặn request để load. Với **stale-while-revalidate (SWR)**, ứng dụng được phép tạm trả phiên bản cũ đang giữ và làm mới ở nền.

```mermaid
flowchart TD
    A[Đọc key] --> B{Có bản tươi?}
    B -- Có --> C[Trả ngay]
    B -- Không --> D{Có bản cũ còn trong giới hạn?}
    D -- Có --> E[Trả bản cũ và kích hoạt refresh có kiểm soát]
    D -- Không --> F[Đọc nguồn hoặc chờ loader]
    F --> G[Trả bản mới hoặc xử lý lỗi]
```

Điểm mạnh là có thể giảm số request phải chờ nguồn trong giai đoạn làm mới hot key. Đổi lại phải quản lý **soft TTL**, **hard TTL**, điều phối background task, khi nào cấm dùng stale và khả năng refresh thất bại. Đây là cách tổ chức làm mới bổ sung cho cache-aside hoặc read-through; không phải một cache server riêng.

**Cảnh báo về ý nghĩa của “nhanh”:** nếu dữ liệu cũ vượt ngân sách freshness mà API vẫn trả thành công, một kết quả nhanh có thể là kết quả **sai theo hợp đồng**. Không nên dùng SWR để xác nhận giao dịch cần dữ liệu hiện hành.

### 2.5. Cache nhiều tầng: L1 local → L2 distributed → nguồn

Ứng dụng tra Caffeine trong JVM (L1), nếu miss tra Redis dùng chung (L2); chỉ khi cả hai đều miss mới gọi nguồn. Luồng điển hình:

```text
              ┌─ L1 hit ───────────────────────→ trả
Request → L1 ┤
              └─ L1 miss → L2 ─ L2 hit ─────────→ điền L1 → trả
                              └─ L2 miss → DB → điền L2 → điền L1 → trả
```

L1 hit thường có độ trễ thấp nhất vì không đi qua mạng; L2 hit chia sẻ được dữ liệu giữa các instance; cả hai miss thì phải trả chi phí lookup của nhiều tầng cộng thời gian nguồn. **Độ phức tạp cao hơn** do hai TTL, hai chính sách eviction, version của entry và việc invalidation đồng thời trên nhiều JVM.

Thiết kế nhiều tầng thường hữu ích khi tải rất cao, có hot key và chi phí mạng tới Redis đáng kể. Nó không mặc nhiên cải thiện mọi request: L1 có tỷ lệ hit thấp hoặc stale có thể làm hệ thống thêm chậm hoặc sai.

## 3. Bảng so sánh trực tiếp

Các nhận định sau áp dụng khi kích thước dữ liệu, nguồn, mạng và thiết lập hợp lý tương đương; mức “thấp/cao” mang tính **định tính**, không thay thế benchmark.

| Đường đọc | Hit latency | Miss latency | Tải nguồn | Độ phức tạp triển khai/vận hành | Điểm dễ sai |
| --- | --- | --- | --- | --- | --- |
| Đọc trực tiếp nguồn | Không có hit | Mỗi request trả chi phí nguồn | Cao nhất nếu không có cơ chế khác | Thấp về caching | Nguồn quá tải; replica có thể trễ |
| Cache-aside | Thấp với local; thêm network nếu Redis | Cache lookup + load nguồn + ghi cache | Giảm theo hit rate | Trung bình; ứng dụng sở hữu miss/load | Race, stampede, invalidation thiếu |
| Read-through | Tương tự cache-aside cùng provider | Tương tự về bản chất; loader có thể gộp miss | Giảm theo hit rate | Trung bình; loader tập trung, tùy provider | Lỗi loader, “null”, scope sync không đúng |
| Refresh-ahead / SWR | Thấp khi còn bản được phép trả | Có thể thấp khi được trả stale; cao khi phải chờ nguồn | Có thêm QPS refresh nền | Cao; có lịch/trigger refresh, stale policy | Trả dữ liệu cũ ngoài hợp đồng, refresh storm |
| L1 Caffeine + L2 Redis | Rất thấp khi L1 hit; L2 hit tốn network | Thêm lookup tầng trước khi tới nguồn | Thấp khi L1/L2 hit đủ cao | Cao; nhiều tầng trạng thái/eviction | Invalidation liên tầng, chênh version, nhân bộ nhớ |

**Không nên hiểu read-through luôn nhanh hơn cache-aside.** Nếu cả hai có cùng hit rate, cùng lệnh Redis, cùng loader và cùng cách gộp miss, latency gần như tương đương; lợi ích khác biệt chủ yếu nằm ở trách nhiệm code, khả năng tái sử dụng và mức hỗ trợ của provider.

### 3.1. So sánh theo trường hợp lỗi

| Tình huống | Đọc nguồn | Cache-aside/read-through | SWR | L1 + L2 |
| --- | --- | --- | --- | --- |
| Nguồn chậm | Mọi request chịu tác động | Hit không cần nguồn; miss chịu tác động | Có thể trả stale được phép, refresh ở nền | L1/L2 hit tránh nguồn |
| Nguồn lỗi | Không thể phục vụ đọc phụ thuộc nguồn | Hit phục vụ được; miss thất bại nếu không có fallback | Có thể dùng stale giới hạn, nếu còn bản và API cho phép | Có thể phục vụ bản còn hợp lệ ở L1/L2 |
| Redis mất kết nối | Không bị ảnh hưởng nếu không dùng Redis | Cần timeout/fallback có giới hạn | Cần kiểm tra nơi lưu stale | L1 hit vẫn có thể đọc; L1 miss phải fallback an toàn |
| Cache lạnh sau deploy | Không có vấn đề cold cache | Nhiều miss đến nguồn | Phải prewarm hoặc nạp khi miss | L1 cold có thể lấy từ L2; cả hai cold thì tải nguồn |

Trong mỗi trường hợp, **availability** chỉ được tính khi kết quả đáp ứng hợp đồng nghiệp vụ. Trả HTTP 200 với dữ liệu stale bị cấm không được xem là thành công.

## 4. Đo độ trễ bằng mô hình đơn giản

### 4.1. Trung bình có trọng số

Giả sử một đường đọc có:

- `h`: tỷ lệ cache hit, nằm trong khoảng 0–1.
- `L_hit`: latency trung bình của hit.
- `L_miss`: latency trung bình của miss, đã bao gồm việc tra cache và load nếu cần.

Khi phân nhóm chỉ có hit/miss, ước tính latency trung bình:

```text
E[L] = h × L_hit + (1 − h) × L_miss
```

Đây là công thức kỳ vọng dựa trên giả định, **không phải công thức p95/p99**. Không được lấy p95 của hit cộng với p95 của miss theo trọng số rồi gọi là p95 toàn hệ thống. Percentile phải được đo trên các request thực tế.

Tải nguồn trong mô hình một key, một lần load/miss:

```text
Origin QPS ≈ Request RPS × (1 − hit ratio) × source calls per miss
             + QPS do refresh, retry và các đường đọc khác
```

**Single-flight** có thể làm số lần load nguồn thực tế thấp hơn số request miss nhờ gộp các miss đồng thời cùng key. Ngược lại, miss có fan-out, refresh và retry làm tải nguồn cao hơn ước tính đơn giản.

### 4.2. Kịch bản 1.000 RPS: trực tiếp, local và Redis

Giả định để so sánh, **không phải số đo benchmark**:

| Thông số | Giá trị minh họa |
| --- | ---: |
| Lưu lượng | 1.000 RPS |
| Đọc nguồn trực tiếp (trung bình) | 80 ms |
| Tỷ lệ hit của các phương án cache | 90% |
| Caffeine L1 hit (trung bình) | 2 ms |
| Caffeine L1 miss đã gồm load + ghi | 90 ms |
| Redis hit (trung bình) | 8 ms |
| Redis miss đã gồm load + ghi | 95 ms |
| Số lần gọi nguồn trên một miss | 1 |

Theo mô hình hai nhóm:

```text
Đọc nguồn trực tiếp:
  E[L] ≈ 80 ms
  Origin QPS ≈ 1.000

Caffeine cache-aside hoặc read-through:
  E[L] ≈ 0,90 × 2 + 0,10 × 90 = 10,8 ms
  Origin QPS ≈ 100

Redis cache-aside hoặc adapter read-through:
  E[L] ≈ 0,90 × 8 + 0,10 × 95 = 16,7 ms
  Origin QPS ≈ 100
```

Với các giả định này, cả hai cách cache đều giảm tải nguồn khoảng 90%; local hit nhanh hơn Redis hit vì không cần thêm network hop. Tuy vậy, **p95/p99 có thể nằm trong nhóm miss**, do miss chiếm tới 10% request. Độ trễ nhóm miss còn có thể xấu đi khi database gặp hàng chờ hoặc nhiều key hết hạn cùng lúc.

Phép so sánh cũng **không chứng minh** Caffeine luôn tốt hơn Redis: Caffeine nhân bộ nhớ trên từng JVM, dễ có các bản cache khác version và không tự chia sẻ dữ liệu giữa instance. Redis làm tăng chi phí mạng nhưng chia sẻ entry cho nhiều instance; workload thật mới quyết định phương án nào hợp lý.

### 4.3. Với SWR, cần đo hai đại lượng riêng

Nếu 90% lượt đọc trả bản tươi, 8% được trả bản stale có giới hạn và 2% phải chờ loader, latency của request có thể giảm; nhưng không thể gộp toàn bộ 98% thành “hit tốt” rồi bỏ qua độ mới.

Nên ghi riêng:

- **Fresh response rate** và latency của bản tươi.
- **Stale response rate**, tuổi bản được trả, ngưỡng stale tối đa và số lần vượt ngưỡng.
- **Blocking load rate** cùng p95/p99 của request phải chờ nguồn.
- **Refresh QPS / refresh failure**, tức chi phí nguồn ngoài những lượt đọc foreground.

Nếu yêu cầu phải mới tuyệt đối, nhóm stale không được tính là thành công dù phản hồi rất nhanh.

## 5. So sánh độ phức tạp theo từng trách nhiệm

Độ phức tạp không chỉ là số dòng code trong controller. Một chiến lược “một dòng annotation” vẫn có thể cần vận hành Redis, cấu hình TTL và xử lý consistency.

| Trách nhiệm | Đọc trực tiếp | Cache-aside | Read-through | SWR/refresh-ahead | Cache L1 + L2 |
| --- | --- | --- | --- | --- | --- |
| Logic nạp khi miss | Không cần | Ứng dụng viết | Loader/provider hoặc adapter | Có loader và cơ chế refresh | Có loader qua nhiều tầng |
| Invalidation khi ghi | Không có cache | Bắt buộc thiết kế nếu cần freshness | Bắt buộc thiết kế nếu cần freshness | Cộng với chính sách stale | Phải truyền qua các tầng |
| Điều phối request trùng key | Ở nguồn nếu cần | Tự bổ sung | Có thể được provider hỗ trợ trong instance | Cần gộp refresh và chặn retry storm | Cần tính cả JVM và Redis |
| Quản lý dung lượng | Tại nguồn | Cache size/TTL/eviction | Cache size/TTL/eviction | Cộng chỗ giữ stale | L1 heap và L2 memory |
| Điểm lỗi mới | Không có cache | Cache phụ thuộc khác | Cache + loader | Refresh worker/queue | L1, L2 và mạng |
| Khả năng kiểm chứng | Query latency, QPS | Thêm hit/miss/eviction | Thêm load duration/failure | Thêm stale age/refresh delay | Thêm hit L1/L2, version lệch tầng |

Hai đội có thể đánh giá “độ phức tạp” khác nhau tùy thư viện và kinh nghiệm. Ví dụ Spring Cache có thể giúp cache-aside ở service ngắn gọn, nhưng yêu cầu đúng version sau ghi và xử lý self-invocation vẫn tồn tại. Nên đánh giá **chi phí code, tính đúng đắn, khả năng vận hành và kiểm thử** thay vì chỉ chấm điểm theo độ dài implementation.

## 6. Điều gì khiến phương án nhanh trên giấy trở nên chậm?

### 6.1. Stampede và tải miss đồng thời

Khi một key nóng hết TTL, nhiều request cùng miss. Nếu 300 request cùng khởi chạy loader, database có thể nhận 300 truy vấn trùng nhau. Hit rate theo ngày vẫn cao, nhưng p99 và error rate tăng vọt trong vài giây.

**Giải pháp:** request coalescing/single-flight theo key, giới hạn số loader toàn cục, TTL jitter để không hết hạn đồng loạt và refresh trước hạn khi phù hợp. Phải phân biệt scope:

- Một Caffeine `LoadingCache` có thể gộp load cùng key **trong chính cache instance**.
- Nhiều JVM dùng các cache local khác nhau vẫn có thể cùng miss và tải nguồn riêng.
- Redis dùng chung chia sẻ entry nhưng **lệnh GET miss không tự gộp việc gọi DB ở các ứng dụng**; cần adapter hoặc điều phối phân tán nếu muốn gộp toàn hệ thống.

Không để mọi request chờ một distributed lock không có deadline. Lock có thể hết lease, chủ lock có thể chết; cần xử lý kết quả cũ và các write đến muộn bằng version hoặc giao thức phù hợp.

### 6.2. Độ trễ đuôi do network, serialization và GC

L1 local tránh network hop đến Redis nhưng dùng heap trong JVM. Một cache object lớn có thể làm GC pause tăng; request hit vẫn chịu ảnh hưởng của GC. Với Redis, lookup có thêm round trip, serialization, connection pool và áp lực network. Payload 50 KB khác rất nhiều với payload 500 B khi có hàng nghìn request/giây.

Mỗi cache miss của kiến trúc nhiều tầng còn có thể tốn thêm lượt đọc L1 và L2 trước khi tới DB. Không giả định thêm tầng cache luôn giảm p99.

### 6.3. Cache key làm hit rate thấp hoặc sai dữ liệu

Cache key quá chi tiết (mọi biến thể tham số không ảnh hưởng kết quả) làm cardinality tăng, hit rate giảm. Key thiếu `tenant`, `locale` hoặc ngữ cảnh quyền có thể cho hai người dùng thấy dữ liệu của nhau. Cả hai lỗi đều tác động đến quyết định chiến lược:

- Key có tính chuẩn hóa, chỉ đưa vào yếu tố thực sự quyết định kết quả.
- Với kết quả nhạy cảm, phải phân tách phạm vi truy cập hoặc không cache chung.
- Không đưa secret thô vào key hoặc log; phải có chính sách bảo mật riêng.
- Theo dõi số key riêng biệt, kích thước entry và tỷ lệ key chỉ được dùng một lần.

### 6.4. Eviction và cold-start

Một cache nhỏ hơn working set thường xuyên đẩy entry ra (eviction), làm tăng số miss dù TTL dài. Một lần triển khai đồng loạt có thể khiến hàng loạt L1 lạnh; nếu Redis cũng lạnh, nguồn phải gánh lượng tải bất thường.

Hãy đo hit rate theo từng giai đoạn warm/cold và giám sát eviction cùng DB QPS, thay vì chỉ đo sau khi đã prewarm.

## 7. Độ mới dữ liệu và chi phí invalidation

Một chiến lược đọc có hit latency thấp vẫn có thể trả dữ liệu cũ vì **hit không gọi loader**. Hãy xem ví dụ sản phẩm:

| Thời điểm | Sự kiện | Kết quả có thể xảy ra |
| --- | --- | --- |
| `t=0` | Nạp giá 100.000 đồng với TTL 60s | Cache đang khớp nguồn |
| `t=1s` | DB cập nhật giá thành 120.000 đồng | Cache chưa tự thấy thay đổi |
| `t=5s` | Người dùng đọc từ cache | Có thể vẫn trả 100.000 đồng rất nhanh |
| `t=60s` | Entry cũ hết hạn | Loader có thể tải giá mới nếu nguồn đọc đã cập nhật |

Đọc trực tiếp nguồn có thể tránh cửa sổ stale do cache, nhưng vẫn cần xem nguồn chính hay replica. Cache-aside, read-through, SWR và nhiều tầng đều cần quyết định **độ cũ được phép**; TTL không đồng nghĩa với bảo đảm luôn mới trong suốt TTL.

### 7.1. Invalidation sau ghi

Một cách làm phổ biến là ghi vào nguồn, chờ transaction commit rồi xóa/update cache. Điều này giảm cửa sổ dữ liệu cũ nhưng **chưa loại bỏ mọi race**. Chẳng hạn:

1. Request A miss và bắt đầu loader đọc version `v1`.
2. Request B ghi `v2` thành công, invalidation entry.
3. Request A hoàn tất muộn, lưu lại `v1` sau invalidation.
4. Request mới có thể đọc `v1` dù DB đã là `v2`.

Với yêu cầu nhất quán mạnh hơn, cân nhắc versioned keys, conditional cache write theo version, kiểm soát thứ tự cập nhật hoặc đọc trực tiếp nguồn có thẩm quyền tại bước quyết định. Đừng suy ra rằng thêm `@CacheEvict` là giải quyết toàn bộ race trên nhiều instance.

### 7.2. Soft TTL và hard TTL của SWR

Phân biệt rõ hai mốc:

- **Soft TTL:** sau mốc này entry đủ điều kiện refresh và có thể được xem là stale.
- **Hard TTL:** sau mốc này entry không còn được phép phục vụ ngay cả trong đường fallback.

Ví dụ dữ liệu nội dung có soft TTL 20 giây, hard TTL 2 phút. Một lượt đọc ở giây thứ 35 có thể trả bản đã cũ 35 giây và đồng thời kích hoạt refresh nếu nghiệp vụ cho phép. Nhưng nếu nguồn thay đổi ngay giây thứ 1, độ trễ cập nhật thực tế không chỉ được quyết định bởi soft TTL; phải đo thời gian version mới xuất hiện. Một hard TTL chỉ giới hạn **tuổi bản được cache**, không bảo đảm nguồn không thay đổi trong khoảng đó.

Không nên áp dụng SWR mặc định cho giá thanh toán, xác nhận tồn kho, số dư hoặc thông tin quyền truy cập cần chính xác tại thời điểm xử lý.

## 8. Caffeine, Redis và Spring Cache: các lựa chọn thực tế

### 8.1. Caffeine: read-through local rất thuận tiện

Caffeine có `LoadingCache` để loader tự chạy khi miss trong một JVM. Đây là lựa chọn hữu ích nếu dữ liệu được đọc nhiều, fit trong heap, và ứng dụng chấp nhận việc mỗi instance giữ bản riêng.

```java
LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(productId -> repository.loadView(productId));

ProductView result = products.get("product-42");
```

Trong ví dụ, `ProductView` và `repository` là kiểu/biến của ứng dụng. `recordStats()` ghi nhận thống kê cache; `maximumSize` giới hạn số entry mục tiêu, không phải byte heap. Khi nhiều luồng trong cùng `LoadingCache` gọi cùng key lúc miss, Caffeine phối hợp việc load, nhưng mỗi JVM có cache riêng.

Nếu cần refresh cho hot key, `refreshAfterWrite` có thể làm entry đủ điều kiện làm mới khi được truy cập sau khoảng thời gian cấu hình. Nó không phải bộ lập lịch quét mọi key đúng mỗi 30 giây. Cần đánh giá hành vi trả bản cũ và lỗi refresh theo hợp đồng API.

### 8.2. Redis: cache chung, loader thường nằm ở ứng dụng

Redis chia sẻ được các entry giữa nhiều instance, phù hợp khi tránh lặp toàn bộ working set trên mỗi JVM hoặc cần trạng thái cache chung. Tuy nhiên Redis `GET` khi miss không tự chạy truy vấn DB. Một service có thể dùng cache-aside hoặc adapter cung cấp giao diện read-through:

```text
getProduct(id):
    key = cacheKey(tenant, locale, id)
    cached = redis.GET(key)
    if cached exists: return decode(cached)
    # Điều phối load / double-check nếu cần
    product = database.read(id)  # có deadline
    redis.SET(key, encode(product), EX=30)
    return product
```

Đây là giả mã đơn giản để diễn giải. Thiết kế production phải xử lý exception, negative caching, concurrent miss, limit tải và race giữa ghi và load. Với Redis còn phải đặt `maxmemory`, eviction policy, connection pool, timeout, bảo mật và giới hạn network. Redis thất bại có thể khiến phần lớn request cùng fallback nguồn: cần bulkhead/rate limit để tránh sập DB.

### 8.3. Spring Cache: giao diện nhất quán, đặc tính phụ thuộc provider

`@Cacheable` giúp service tránh tự viết logic lookup/put trong mỗi phương thức:

```java
@Service
public class CatalogQueryService {
    private final ProductRepository repository;

    public CatalogQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productViews", key = "#productId")
    public ProductView findById(String productId) {
        return repository.loadView(productId);
    }
}
```

Spring Cache kiểm tra cache trước khi gọi phương thức; khi miss, phương thức đóng vai trò loader. Nó **không khiến Redis trở thành native read-through provider**. Thời gian hit, TTL, kích thước, eviction và xử lý lỗi phụ thuộc CacheManager/provider.

Khi sử dụng proxy Spring thông thường, gọi phương thức `@Cacheable` từ **chính đối tượng đó** có thể bỏ qua interception, khiến cache không được sử dụng. `@Cacheable(sync = true)` có thể yêu cầu gộp một số lượt load cùng key nếu provider hỗ trợ, nhưng không được coi là cơ chế single-flight phân tán xuyên nhiều JVM.

### 8.4. Chọn theo tiêu chí nào?

| Điều kiện thực tế | Lựa chọn nên thử trước | Lưu ý |
| --- | --- | --- |
| Ít key, đọc lặp nhiều trong một JVM, cần latency hit rất thấp | Caffeine local | Giới hạn heap, GC và invalidation liên instance |
| Nhiều instance muốn chia sẻ working set | Redis + cache-aside/adapter | Chi phí mạng, tải Redis, timeout và gộp miss liên instance |
| Spring Boot cần áp dụng quy tắc cache đơn giản trên phương thức | Spring Cache + provider phù hợp | Cấu hình cache manager, proxy, TTL và hành vi provider |
| Hot key đòi p99 ổn định, bản cũ được phép dùng có giới hạn | Refresh-ahead/SWR | Có ngân sách freshness và refresh QPS rõ ràng |
| Lưu lượng rất lớn, L1 hit cao và Redis network đắt | L1 Caffeine + L2 Redis | Chi phí vận hành nhiều tầng và nguy cơ stale |
| Thao tác quyết định tài chính/quyền/tồn kho bắt buộc xác nhận nguồn | Đọc nguồn có thẩm quyền tại bước quyết định | Có thể cache dữ liệu để hiển thị riêng, không dùng cho quyết định cuối |

Không lựa chọn phương án chỉ vì số lượng annotation ít hoặc vì một benchmark của máy khác cho kết quả đẹp.

## 9. Quy trình chọn chiến lược và kiểm chứng

### Bước 1. Xác định hợp đồng của endpoint

Viết rõ dữ liệu nào được phép stale, mức độ nhất quán cần có, có được trả fallback khi nguồn lỗi, phân vị latency và cửa sổ đo. Ví dụ cho API xem danh mục: “Ở 1.000 RPS, p95 ≤ 120 ms, 99% bản cập nhật hiển thị trong 30 giây, giới hạn origin QPS ≤ 200 và không trả bản cũ quá 2 phút trong chế độ degraded”. Tất cả số là **giả định để học cách đặt mục tiêu**, không phải chuẩn chung.

### Bước 2. Khảo sát workload và baseline

Đo RPS trung bình/peak/burst, số key riêng biệt, phân bố hot key, tần suất ghi, kích thước payload, DB latency, replica lag và số truy vấn nguồn trên một miss. Sử dụng cùng bộ request khi so sánh các chiến lược.

### Bước 3. Thử phương án đơn giản đủ đáp ứng

Nếu không cần cache, đọc trực tiếp nguồn giúp giảm trạng thái vận hành. Nếu cần giảm tải, thử cache-aside hoặc read-through với TTL, giới hạn dung lượng, invalidation và loader rõ ràng. Chỉ bổ sung refresh-ahead hoặc L1+L2 khi số đo chỉ ra bottleneck cụ thể và hợp đồng cho phép.

### Bước 4. Kiểm tra các trường hợp xấu

Không dừng ở warm-cache benchmark. Cần thử:

1. **Cold start:** cache trống sau deploy; nguồn có chịu được lượng miss ban đầu?
2. **Concurrent miss:** cùng hot key hết hạn; loader có bị gọi trùng trên nhiều instance?
3. **Burst:** tăng RPS đột ngột; p95/p99 và connection pool biến động ra sao?
4. **Write race:** đang load version cũ thì ghi version mới; invalidation có bảo đảm hợp đồng?
5. **Loader lỗi:** timeout, HTTP 5xx, database không truy cập được; có caching nhầm lỗi?
6. **Không tìm thấy:** trả 404; có negative cache hay không và TTL bao lâu?
7. **Cache lỗi:** Redis ngắt kết nối; fallback có đẩy quá nhiều tải lên nguồn?
8. **Áp lực dung lượng:** eviction, memory fragmentation, GC, network; hit rate thay đổi ra sao?
9. **Refresh thất bại:** còn được trả stale đến lúc nào, ai báo lỗi và retry thế nào?

### Bước 5. Theo dõi cùng lúc hiệu năng, độ mới, tải và tài nguyên

| Nhóm | Chỉ số cần quan sát |
| --- | --- |
| End-to-end latency | p50/p95/p99, timeout và tỷ lệ lỗi |
| Cache hit/miss | Hit rate theo key/tầng, miss rate, eviction, expiration |
| Nạp dữ liệu | Loader count, duration p95/p99, failure, in-flight loads, chờ single-flight |
| Nguồn | Origin QPS, CPU, connection pool, retry, refresh QPS |
| Độ mới | Tuổi entry, sourceVersion so với servedVersion, invalidation delay, stale rate |
| Tài nguyên | Caffeine heap/GC, Redis memory, network, client connection, buffer |

Với cache hai tầng, tách riêng **L1 hit**, **L2 hit sau L1 miss** và **origin miss**. Một hit rate tổng đẹp có thể che giấu L1 bị eviction liên tục, khiến mọi request vẫn đi qua Redis.

## 10. Bảng quyết định qua tình huống

**Tình huống A — Tra cứu bài viết:** danh sách bài viết nổi bật ít thay đổi, hàng nghìn lượt xem/giây và chấp nhận chậm cập nhật khoảng một phút. Cache-aside hoặc read-through có thể đủ; nếu p99 tăng khi entry hết hạn, cân nhắc refresh-ahead/SWR với giới hạn stale và đơn vị đo freshness.

**Tình huống B — Giá hiển thị:** giá có thể thay đổi, trang danh mục ưu tiên tốc độ nhưng bước thanh toán phải dùng giá được xác nhận. Dùng cache cho trang xem theo ngân sách độ mới, invalidation sau cập nhật; ở bước quyết định giao dịch, kiểm tra nguồn có thẩm quyền.

**Tình huống C — API tìm kiếm có filter tùy ý:** mỗi request chứa bộ lọc khác nhau, số key khổng lồ và hầu hết không được đọc lại. Cache-aside không chắc cải thiện nhiều; thử bypass hoặc chỉ cache query chuẩn/hot key để tránh tốn bộ nhớ và gây eviction.

**Tình huống D — Dịch vụ nhiều vùng và nhiều instance:** đọc sản phẩm rất nhiều, Caffeine L1 nhanh nhưng từng instance stale khác nhau. Có thể cân nhắc Redis L2 dùng chung và cơ chế invalidation/version, đồng thời đo network, chi phí duy trì bản sao và blast radius khi Redis gặp lỗi.

**Tình huống E — Kiểm tra quyền truy cập:** dữ liệu quyền thay đổi có tác động bảo mật. Không áp dụng stale-if-error mặc định. Cần hợp đồng độ mới nghiêm ngặt; nếu không thể xác minh, xử lý fail closed hoặc cơ chế được phê duyệt cho từng nghiệp vụ.

## 11. Sai lầm thường gặp

- **Đánh giá chỉ bằng hit rate:** hit rate 95% vẫn có thể có p99 tệ do nhóm 5% miss hoặc DB timeout.
- **Cho rằng read-through là thuật toán nhanh hơn cache-aside:** hai cách khác nhau chủ yếu ở việc ai nạp khi miss.
- **Dùng Redis GET rồi cho rằng Redis tự load DB:** phải có adapter/loader ngoài Redis.
- **Dùng SWR mà không đo freshness:** latency đẹp có thể được mua bằng dữ liệu sai hoặc cũ quá giới hạn.
- **Thêm nhiều tầng cache không có kế hoạch invalidation:** tăng độ phức tạp và khả năng đọc bản khác version.
- **Mặc định single-flight trong một JVM hoạt động xuyên cluster:** phải kiểm tra phạm vi đồng bộ thực tế.
- **Không tính cache memory và refresh cost:** hit nhiều có thể đánh đổi bằng heap, Redis memory hoặc QPS nền rất lớn.
- **So p95 của các thành phần rồi cộng lại:** tổng p95 không bằng tổng p95; đo phân vị của request đầu cuối.

## 12. Tự kiểm tra

**Câu 1.** Hai dịch vụ dùng cùng Redis, TTL và DB. Dịch vụ A tự xử lý `get → DB → put`, dịch vụ B dùng adapter `get(key)` có loader. Vì sao không thể khẳng định dịch vụ B có latency thấp hơn?

*Gợi ý:* Tên chiến lược không quyết định số network hop và thời gian nguồn. Bản chất khác nhau là nơi giữ logic miss/load.

**Câu 2.** 1.000 RPS, cache hit 90%, mỗi miss đúng một truy vấn DB. Origin QPS trung bình được ước tính thế nào trước khi tính refresh và retry?

*Gợi ý:* `1.000 × (1 − 0,90) = 100 QPS`. Cần thử concurrent miss để kiểm tra stampede.

**Câu 3.** Cache có hit latency 2 ms, miss latency 90 ms, hit rate 90%. Latency trung bình trong mô hình hai nhóm bằng bao nhiêu, và có kết luận p99 từ đó được không?

*Gợi ý:* `0,9 × 2 + 0,1 × 90 = 10,8 ms`. Không suy ra p99 từ trung bình.

**Câu 4.** Một hệ thống L1 Caffeine + L2 Redis có L1 hit thấp nhưng nhiều request được L2 hit. Cần đo điều gì trước khi thêm memory cho L1?

*Gợi ý:* Phân bố key, working set trong từng JVM, eviction, chi phí network L2, GC, và nguyên nhân L1 hit thấp.

**Câu 5.** Vì sao refresh-ahead/SWR không phù hợp mặc định với kiểm tra số dư để chuyển tiền?

*Gợi ý:* Hệ thống có thể trả bản cũ nhanh nhưng kết quả không đáp ứng yêu cầu nhất quán của giao dịch.

## Ghi nhớ

Chọn chiến lược đọc bằng **hợp đồng dữ liệu và số đo**, không chỉ dựa vào hit rate hoặc số dòng code. Đọc trực tiếp nguồn đơn giản nhưng gây tải; cache-aside cho ứng dụng điều khiển miss; read-through tập trung loader; refresh-ahead/SWR có thể giảm chờ nguồn nếu được phép trả stale; L1 Caffeine + L2 Redis giảm network hit ở hot key nhưng tăng chi phí đồng bộ và tài nguyên. Với mọi phương án, hãy đo **hit/miss latency, p95/p99 đầu cuối, origin QPS, độ mới, eviction, bộ nhớ và lỗi**, đồng thời thiết kế cache key, TTL, invalidation và chống cache stampede theo yêu cầu nghiệp vụ.
