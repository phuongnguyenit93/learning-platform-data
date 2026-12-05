# Dùng Bloom filter và hiểu giới hạn dương tính giả

> **Chương:** Chống dồn tải  
> **Module:** `DATA_CACHING`

## 1. Vấn đề: rất nhiều request hỏi về dữ liệu không tồn tại

Giả sử dịch vụ danh mục có một triệu sản phẩm, dùng Redis để cache chi tiết sản phẩm và database làm nguồn có thẩm quyền. Mỗi giây hệ thống nhận 5.000 lượt tra cứu, trong đó 40% yêu cầu những mã sản phẩm **không tồn tại**. Mỗi lần tra Redis đều miss; nếu ứng dụng chuyển mọi miss xuống database, nguồn có thể phải xử lý khoảng **2.000 lượt kiểm tra vô ích mỗi giây** chỉ cho nhóm mã không tồn tại.

Đây thường được gọi là **cache penetration**: truy vấn liên tục lọt qua cache vì dữ liệu cần tìm không có ở nguồn, nên cache không thể giữ một bản ghi dương tính bình thường. Trường hợp một **hot key có tồn tại** đồng loạt hết TTL, khiến nhiều request cùng chạy loader, lại là **cache stampede**. Hai vấn đề có thể cùng xuất hiện nhưng **không giống nhau**.

**Bloom filter** là cấu trúc dữ liệu xác suất giúp trả lời nhanh câu hỏi: “Key này **có thể thuộc tập** những ID hợp lệ hay **chắc chắn không thuộc tập đã được nạp vào filter**?”. Nhờ đó, ứng dụng có thể loại phần lớn truy vấn các ID không tồn tại **trước khi đụng đến database**, với mức sử dụng bộ nhớ thấp.

Đổi lại, Bloom filter có **dương tính giả (false positive)**: đôi khi báo “có thể tồn tại” với ID thực tế không thuộc tập. Nó không lưu payload, không phải cache kết quả đầy đủ và không tự ngăn một hot key bị nhiều request đồng thời tải nguồn.

Trong module **DATA_CACHING**, chúng ta thiết kế cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán bằng Caffeine, Redis, Spring Cache để giảm độ trễ/tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bloom filter là **một lớp sàng lọc bổ sung**, không thay thế các cơ chế này.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cache penetration, cache stampede và cache breakdown của hot key.
2. Giải thích cách Bloom filter dùng bit array và nhiều hàm băm để kiểm tra membership.
3. Phân biệt **dương tính giả** với **âm tính giả**, và nêu rõ điều kiện để không có âm tính giả.
4. Tính gần đúng số bit, số hàm băm và tải nguồn còn lại ở một xác suất dương tính giả mục tiêu.
5. Thiết kế đường đọc kết hợp Bloom filter, Redis/Caffeine cache, negative caching, single-flight và rate limit.
6. Xử lý dữ liệu mới tạo, dữ liệu bị xóa, filter chưa sẵn sàng, vượt capacity và đồng bộ nhiều instance.
7. Kiểm thử/giám sát hiệu quả thực tế và phát hiện nguy cơ trả `404` sai do trạng thái filter không đầy đủ.

## 2. Ngữ nghĩa chính xác của Bloom filter

Giả sử tập ID đã đưa vào Bloom filter là:

```text
S = {P01, P02, P03, P04, ...}
```

Khi kiểm tra `P42`, filter cho một trong hai câu trả lời:

- **Definitely not present (chắc chắn không thuộc tập đã được đưa vào filter):** ít nhất một bit cần thiết chưa được bật; trong mô hình Bloom filter chuẩn, chưa từng có một lần thêm ID đó thành công.
- **Possibly present (có thể thuộc tập):** các bit cần thiết đều bật; ID có thể đã được thêm thật, hoặc chỉ trùng các bit do ID khác bật.

| Thực tế so với **tập đã được nạp vào filter** | Bloom trả “không” | Bloom trả “có thể” |
| --- | --- | --- |
| ID đã được thêm đúng cách | **Không xảy ra** với Bloom chuẩn còn nguyên bit | Dương tính thật |
| ID chưa từng được thêm | Âm tính thật | **Dương tính giả** |

Tính chất **“không có âm tính giả” chỉ đúng khi tập filter đại diện đã được nạp đầy đủ, bit không bị xóa/sửa sai và việc kiểm tra dùng cùng chuẩn hóa key/hàm băm**. Nó không tự nói rằng filter luôn đồng bộ với database sống.

### 2.1. Ví dụ dương tính giả

Ba ID khác nhau có thể bật chồng lấn nhiều bit:

```text
Bit array (ví dụ minh họa):
Vị trí:    0 1 2 3 4 5 6 7 8 9 10 11
Trạng thái:0 1 1 0 1 1 0 1 0 1  1  0

Một ID chưa từng được thêm có thể băm tới các vị trí 1, 5, 9.
Các bit này đều là 1 do những ID khác bật.
→ Bloom trả POSSIBLY_PRESENT dù ID thực tế không tồn tại.
```

Điều đó **không có nghĩa API phải trả sản phẩm giả**. Khi Bloom trả “có thể”, ứng dụng vẫn tra cache và/hoặc database để **xác nhận sự tồn tại thật**. Nếu database nói không có thì trả kết quả “không tìm thấy”.

### 2.2. Vì sao không có âm tính giả trong filter chuẩn?

Một Bloom filter chuẩn chỉ **đặt bit từ 0 sang 1** khi thêm một phần tử. Nếu ID đã được thêm, mọi bit của ID đó đều là 1, và việc thêm ID khác không làm các bit này trở lại 0. Do vậy kiểm tra ID đã thêm không thể nhận kết quả “không” trong mô hình chuẩn.

Nhưng một ứng dụng **vẫn có thể tạo ra âm tính giả theo nghĩa nghiệp vụ** khi:

- Sản phẩm vừa được commit vào DB nhưng chưa được thêm vào Bloom filter.
- Một node đang dùng snapshot filter cũ hoặc phục hồi từ bản backup thiếu ID mới.
- Filter bị khởi tạo thiếu dữ liệu, đổi cách chuẩn hóa key hoặc phân vùng tenant sai.
- Có thao tác xóa/sửa bit thủ công, hoặc dùng loại filter hỗ trợ xóa nhưng quản lý counter sai.
- Filter cache bị mất và code coi “không có filter” như “filter trả không”.

Đây là lỗi **đồng bộ hoặc triển khai**, không mâu thuẫn với tính chất toán học của Bloom filter chuẩn. Với API quan trọng, phải thiết kế đường fallback an toàn khi chưa bảo đảm filter chứa mọi ID vừa được tạo.

## 3. Bloom filter hoạt động thế nào?

Bloom filter gồm:

- Một **mảng `m` bit** ban đầu đều bằng 0.
- `k` hàm băm (hoặc cách suy ra nhiều vị trí băm) cho mỗi key.
- Thao tác **add**: đặt `k` bit của key thành 1.
- Thao tác **mightContain**: chỉ trả “có thể” nếu cả `k` bit đều là 1.

```mermaid
flowchart TD
    A[ID sản phẩm đã chuẩn hóa] --> B[Hàm băm h1...hk]
    B --> C[Chọn k vị trí trong mảng bit]
    C --> D{Có bit nào bằng 0?}
    D -- Có --> E[Chắc chắn chưa được thêm vào filter]
    D -- Không --> F[Có thể đã được thêm]
    F --> G[Kiểm chứng qua cache / nguồn]
```

Thời gian tra cứu và thêm có độ phức tạp gần `O(k)` cho mỗi key, không phụ thuộc trực tiếp vào số lượng phần tử đã thêm. Nhưng nó có **chi phí CPU băm, bộ nhớ, network hop nếu đặt trên Redis và chi phí cập nhật filter**; không mặc định nhanh hơn mọi lựa chọn cache trong mọi môi trường.

### 3.1. Key dùng cho filter phải cùng ngữ nghĩa với key nguồn

Nếu có nhiều tenant, locale, loại đối tượng hoặc phân vùng ID, hãy chuẩn hóa định danh trước khi băm:

```text
membershipKey = encode(type, tenantId, canonicalProductId)

Ví dụ: ("PRODUCT", "tenant-A", "P42")
```

Sử dụng encoding **không mơ hồ** giữa các thành phần (chẳng hạn length-prefix hoặc serializer chuẩn) thay vì nối chuỗi tùy tiện có thể va chạm. Không bỏ tenant khỏi phạm vi key để tăng hit rate vì có thể gây nhầm dữ liệu/quyền giữa tenant.

Quy tắc normalize/encode ở **thời điểm build, add và query** phải giống nhau, gồm case, ký tự Unicode và ID định dạng khác nhau. Đổi thuật toán mà không rebuild là nguyên nhân gây âm tính giả ở mức ứng dụng.

## 4. False-positive rate (FPP) và công thức sizing

Đặt:

- `n`: số phần tử **khác nhau dự kiến sẽ thêm** vào filter.
- `m`: tổng số bit dành cho bit array.
- `k`: số vị trí băm được kiểm tra cho mỗi key.
- `p`: xác suất dương tính giả mục tiêu, áp dụng cho các ID **chưa được thêm** dưới các giả định băm/phân phối thích hợp.

Công thức xấp xỉ thông dụng sau khi thêm khoảng `n` phần tử:

```text
p ≈ (1 − exp(−k × n / m)) ^ k

k_opt ≈ (m / n) × ln(2)

m ≈ −n × ln(p) / (ln(2)^2)
```

Để chọn cấu hình, tính `m` rồi làm tròn `k` thành số nguyên hợp lý; đo FPP thực nghiệm trên workload đại diện. Công thức là ước tính xác suất, **không phải hợp đồng chắc chắn “đúng 1% mỗi ngày”**.

### 4.1. Ví dụ: 1 triệu ID, FPP mục tiêu 1%

```text
n = 1.000.000 phần tử
p = 0,01 (1%)

m ≈ −1.000.000 × ln(0,01) / (ln(2)^2)
  ≈ 9.585.059 bit
  ≈ 1.198.133 byte ≈ 1,14 MiB (chỉ tính bit array)

k_opt ≈ (9,585 bit/phần tử) × 0,693 ≈ 6,64
→ Chọn khoảng 7 vị trí băm.
```

So với lưu tất cả một triệu ID dưới dạng chuỗi trong một tập hash, chỉ riêng bit array có thể rất nhỏ. Nhưng số **1,14 MiB không bao gồm** object metadata, cấu trúc provider, Redis/module overhead, replication, allocator hay chi phí truyền và quản lý filter.

### 4.2. Tăng số phần tử mà không tăng mảng bit

Giữ nguyên khoảng `m = 9,59 triệu bit` và `k = 7`; nếu thực tế thêm **2 triệu ID thay vì 1 triệu**, xác suất dương tính giả xấp xỉ:

```text
p ≈ (1 − exp(−7 × 2.000.000 / 9.585.059)) ^ 7
  ≈ 15,7%  (thay vì mục tiêu 1%)
```

Khi càng nhiều bit đã bật, xác suất một ID chưa từng thêm gặp toàn bit 1 càng lớn. **Capacity đặt sai** có thể khiến Bloom filter lọc kém dần, tạo nhiều lượt tra cache/DB vô ích và làm kết quả benchmark ban đầu không còn đúng.

| Mục tiêu FPP | Bit/phần tử xấp xỉ | Số lần băm gần tối ưu | Bit array cho 1 triệu ID |
| --- | ---: | ---: | ---: |
| 10% | 4,79 | 3–4 | ≈ 0,57 MiB |
| 1% | 9,59 | 7 | ≈ 1,14 MiB |
| 0,1% | 14,38 | 10 | ≈ 1,72 MiB |

Đây là ước tính lý thuyết; ngân sách RAM của Redis/JVM phải dự trù overhead và điều kiện triển khai cụ thể.

### 4.3. FPP thấp hơn có luôn tốt hơn?

Không. Giảm FPP thường cần thêm bit và số thao tác băm, ảnh hưởng bộ nhớ, CPU và chi phí phân phối bản filter giữa instance. Mục tiêu nên xuất phát từ **tải nguồn chấp nhận được**:

```text
Nonexistent-key QPS vượt qua Bloom
    ≈ Nonexistent-key request QPS × observed FPP
```

Chỉ số trên mô tả lượng **ứng viên có thể tiếp tục tra cache/nguồn**, không phải luôn là QPS database: negative cache có thể bắt được, rate limit có thể từ chối, hoặc có request trùng key. Đối với lookup thực sự tồn tại, Bloom thường trả “có thể”; nó không giúp giảm trực tiếp số lần đọc DB của các key có thật nhưng đang cache miss.

## 5. Bloom filter nên nằm ở đâu trên đường đọc?

Đường đọc đơn giản:

```mermaid
flowchart TD
    A[Request tra cứu ID] --> B[Kiểm tra định dạng, tenant, quyền truy cập]
    B --> C{Filter đã sẵn sàng và đủ mới theo policy?}
    C -- Không / không chắc --> D[Đường fallback có kiểm soát]
    C -- Có --> E{Bloom mightContain?}
    E -- Chắc chắn không --> F[Trả not found theo hợp đồng]
    E -- Có thể --> G{Cache kết quả hit?}
    G -- Hit --> H[Trả kết quả nếu đúng phạm vi và freshness]
    G -- Miss --> I[Single-flight + giới hạn loader]
    I --> J[Đọc nguồn có thẩm quyền]
    J --> K{Nguồn có dữ liệu?}
    K -- Có --> L[Ghi cache theo TTL/version; trả dữ liệu]
    K -- Không --> M[Negative cache có TTL nếu phù hợp]
    D --> G
```

Đường **Bloom negative → not found** chỉ an toàn nếu ứng dụng có bằng chứng filter là biểu diễn đầy đủ của tập ID phù hợp tại thời điểm cần trả lời, hoặc hợp đồng chấp nhận độ trễ cập nhật đã định. Nếu chưa chắc, một ID mới tạo có thể bị trả `404` sai.

### 5.1. Không để Bloom filter bỏ qua phân quyền

Nếu ID sản phẩm tồn tại nhưng người dùng không được phép truy cập, Bloom trả “có thể” **không phải bằng chứng có quyền**. Cần kiểm tra phân quyền trên đường đọc theo chính sách; đối với tài nguyên riêng tư, việc trả `404`/`403` và sự khác biệt thời gian phản hồi có thể tiết lộ sự tồn tại của ID nếu thiết kế sơ suất.

Nên kiểm tra/chuẩn hóa tenant, vai trò, key và chính sách che giấu sự tồn tại **trước khi sử dụng** kết quả Bloom làm tín hiệu phản hồi; Bloom filter không được dùng làm cơ chế authorization.

### 5.2. Bloom positive không chứng minh đối tượng tồn tại

`mightContain(id) = true` chỉ có nghĩa **nên tiếp tục kiểm tra**. Dữ liệu có thể đã bị xóa, chưa bao giờ tồn tại hoặc tình cờ trùng bit. Trả HTTP 200 dựa trực tiếp trên Bloom positive là lỗi nghiêm trọng.

### 5.3. Bloom negative không thay thế cache invalidation

Bloom có thể cho phép bỏ qua các lượt đọc chắc chắn không thuộc tập, nhưng **không cập nhật bản payload trong Redis hoặc Caffeine** khi giá, quyền hay tồn kho thay đổi. Các entry có thật vẫn cần TTL, invalidation, sourceVersion và quy tắc nhất quán theo endpoint.

## 6. Phân biệt cache penetration và cache stampede

| Tình huống | Nguyên nhân | Bloom filter hữu ích? | Cơ chế bổ sung |
| --- | --- | --- | --- |
| Hàng nghìn ID ngẫu nhiên không tồn tại | Cache luôn miss, DB phải kiểm tra tồn tại | **Rất hữu ích** nếu filter đầy đủ và FPP phù hợp | Rate limit, negative cache, xác thực |
| Một hot ID có thật vừa hết TTL | Nhiều request cùng miss và gọi DB | **Hầu như không giải quyết trực tiếp** vì ID thật luôn Bloom positive | Single-flight, refresh-ahead, TTL jitter |
| Một ID không tồn tại nhưng Bloom **false positive** và bị truy cập liên tục | Bloom cho đi qua; mọi request có thể miss | Không chặn được riêng ID này | Negative caching + single-flight + rate limit |
| 100.000 key có thật cùng lạnh sau deploy | Nhiều distinct keys cache miss | Không giúp vì các ID thật đều positive | Warm-up, loader bulkhead, giới hạn QPS nguồn |
| Redis outage làm mọi request rơi về DB | Cache không sẵn sàng | Có thể loại bớt truy vấn ID không tồn tại **nếu filter riêng vẫn sẵn sàng** | Circuit breaker, fallback budget |
| DB vừa thêm ID mới nhưng filter chưa cập nhật | Filter âm tính giả theo trạng thái nguồn | **Có nguy cơ chặn sai dữ liệu thật** | Synchronous update, version watermark, fallback |

Mặc dù bài nằm trong chương **Chống dồn tải**, cần nói chính xác: Bloom filter chủ yếu chống **cache penetration**, một nguyên nhân tạo tải vô ích. Nó **không phải giải pháp đầy đủ chống cache stampede**. Khi lập kiến trúc, cần nhiều lớp để xử lý các nguồn gây tải khác nhau.

## 7. Kết hợp Bloom, negative caching và single-flight

Ba cơ chế giải quyết ba vấn đề:

1. **Bloom filter:** nhanh chóng chặn phần lớn ID chưa từng nằm trong tập; xác suất dương tính giả khiến một số ID vẫn đi tiếp.
2. **Negative caching:** cache “không tìm thấy” đã **được nguồn xác nhận** trong TTL ngắn; hữu ích cho những ID không tồn tại bị hỏi lặp, kể cả false-positive Bloom.
3. **Single-flight:** khi cùng key cache miss, gộp nhiều request vào một lượt nạp trong phạm vi hỗ trợ; giảm stampede.

```text
ID không tồn tại nhưng Bloom false positive:

Lượt 1  → Bloom positive → negative cache miss
         → single-flight → DB xác nhận không có → cache NOT_FOUND
Lượt 2  → Bloom positive → negative cache hit → trả not found
Lượt 3  → Bloom positive → negative cache hit → trả not found
```

Nếu chỉ có Bloom mà không negative caching, một **false-positive hot key** vẫn có thể bị truy vấn nguồn liên tục. Ngược lại, chỉ negative caching cho các ID ngẫu nhiên không lặp lại có thể tốn rất nhiều key/metadata và không giảm đủ lượt DB đầu tiên; Bloom giải quyết tốt nhóm workload này.

### 7.1. Negative caching cũng có rủi ro độ mới

Nếu một ID từng không tồn tại được tạo mới, negative cache `NOT_FOUND` vẫn còn TTL có thể khiến client tiếp tục nhận 404 cho đến khi hết hạn. Cần invalidation negative cache **sau khi tạo dữ liệu**, hoặc dùng TTL ngắn/read-your-writes theo version nếu nghiệp vụ yêu cầu.

Không cache lỗi `500`, timeout hoặc lỗi phân quyền như thể đó là bằng chứng “không tồn tại”. Nếu dữ liệu bị xóa và cần chặn loader cũ phục hồi, **tombstone có version** là cơ chế riêng, không đồng nhất với negative cache không version.

### 7.2. Single-flight có phạm vi

Caffeine `LoadingCache.get` có thể gộp việc tải **cùng key trong một cache instance/JVM**. Khi có bốn JVM, vẫn có thể có bốn loader cho cùng ID. Redis `GET` và `SET` thông thường không tự gộp lượt nạp database trên nhiều instance. Nếu hot key gây tải nặng, cần cân nhắc adapter điều phối phân tán, lock có lease, double-check và giới hạn concurrency.

Khóa phân tán **không tự bảo đảm tính đúng đắn** sau khi lease hết: worker cũ có thể ghi dữ liệu muộn. Khi có cập nhật/xóa nguồn, dùng version/fencing/tombstone phù hợp. Bloom filter không thay thế bất kỳ cơ chế nào trong số đó.

## 8. Tính toán tải nguồn trước và sau khi thêm Bloom

Quay lại ví dụ API có 5.000 RPS:

- 60% truy vấn ID đang tồn tại: **3.000 RPS**.
- 40% truy vấn ID không tồn tại: **2.000 RPS**.
- Bloom đã nạp đủ ID thực sự tồn tại, có FPP mục tiêu **1%** cho nhóm không tồn tại.

Giả sử để đơn giản: không có negative cache, mọi request không tồn tại lọt qua Bloom đều đi đến DB một lần; chưa xét rate limit, retry và concurrence.

```text
Không Bloom:
  QPS nguồn để xác nhận ID không tồn tại ≈ 2.000

Có Bloom, FPP thực đo gần 1%:
  QPS nguồn cho ID không tồn tại lọt qua Bloom ≈ 2.000 × 0,01
                                             ≈ 20

Số lượt kiểm tra nguồn được tránh (ước tính):
  2.000 − 20 = 1.980 QPS
```

**Không được nói tổng DB QPS chỉ còn 20**. Ba nghìn request tới ID thật vẫn có thể phát sinh cache miss, load nguồn và refresh. Nếu tỷ lệ cache hit của ID thật là 90%, nguồn còn nhận thêm xấp xỉ:

```text
Origin QPS cho ID thật ≈ 3.000 × (1 − 0,90) = 300
Tổng QPS ước tính ≈ 300 + 20 = 320
```

Đây là mô hình trung bình, giả định mỗi miss gọi nguồn một lần. Stampede, retry, refresh nền và kết quả rơi vào negative cache sẽ làm thực tế khác. Hãy đo **origin QPS từ database**, không chỉ số lần Bloom báo positive.

### 8.1. Khi FPP tăng do vượt capacity

Nếu FPP thực tế tăng từ 1% lên gần 15,7% do thêm gấp đôi số ID vào một filter cố định, QPS không tồn tại lọt qua Bloom trong ví dụ tăng từ khoảng **20 lên 314**. Điều này không trực tiếp làm dữ liệu sai, nhưng giảm hiệu quả giảm tải nguồn và có thể gây sự cố dưới lưu lượng lớn.

Vì vậy việc đặt `expectedInsertions`, cấu hình expansion hoặc xây dựng filter mới không phải chỉ là tối ưu memory; nó là một phần **lập ngân sách origin QPS**.

## 9. RedisBloom: sử dụng filter tập trung

Redis có thể cung cấp Bloom filter thông qua **RedisBloom** (module/khả năng Redis Stack hoặc môi trường có extension tương ứng). Lệnh `BF.*` **không có sẵn ở mọi Redis server**; cần kiểm tra phiên bản và module có được triển khai trước khi dùng.

### 9.1. Ví dụ lệnh trên môi trường thử nghiệm

```redis
BF.RESERVE lesson:product:bf 0.01 1000000
BF.ADD lesson:product:bf "tenant-A:P42"
BF.ADD lesson:product:bf "tenant-A:P43"
BF.EXISTS lesson:product:bf "tenant-A:P42"
BF.EXISTS lesson:product:bf "tenant-A:P99"
BF.INFO lesson:product:bf
```

Trong đó:

- `BF.RESERVE key error_rate capacity` tạo filter với FPP kỳ vọng và số phần tử dự kiến.
- `BF.ADD` thêm một membership key.
- `BF.EXISTS` trả `1` khi **có thể tồn tại** và `0` khi **không thuộc tập đã nạp**, theo ngữ nghĩa filter.
- `BF.INFO` cho thông tin cấu hình/hiện trạng; field chính xác tùy phiên bản.

Ví dụ `P99` **không được bảo đảm** trả 0: nó có thể gặp false positive. Không dùng kết quả `1` làm bằng chứng tồn tại trong DB.

### 9.2. Lưu ý về scalable Bloom

Một số implementation RedisBloom hỗ trợ filter có thể mở rộng bằng các sub-filter theo dung lượng. Cần biết rõ cấu hình **initial capacity, expansion và target error rate**: mở rộng làm tăng tài nguyên và có thể tăng số lần kiểm tra, trong khi policy lỗi/hiệu năng còn phụ thuộc module và phiên bản.

Không mặc định `BF.RESERVE` bảo đảm FPP cho mọi tập dữ liệu sau nhiều lần mở rộng mà không đo. Với cấu hình không cho mở rộng hoặc đã chạm giới hạn, thao tác thêm có thể lỗi; ứng dụng **không được bỏ qua lỗi add nhưng vẫn cho phép đường đọc Bloom negative được xem là authoritative**.

### 9.3. Redis lỗi thì Bloom phải có trạng thái UNKNOWN

Nếu Redis không truy cập được, Bloom key bị mất/eviction, hoặc server chưa khôi phục filter hoàn chỉnh, không thể coi đó là kết quả “không có ID”. Giao diện ứng dụng nên thể hiện ba trạng thái:

```text
Membership = DEFINITELY_ABSENT | MAYBE_PRESENT | UNKNOWN
```

Khi `UNKNOWN`, chuyển sang **fallback có ngân sách**: tra cache khác, đọc nguồn với timeout, rate limit, bulkhead hoặc trả lỗi phù hợp nếu không thể đáp ứng hợp đồng. Tuyệt đối không biến timeout Bloom thành `404` vì timeout không chứng minh ID vắng mặt.

## 10. Ví dụ Java: Bloom filter local làm cổng lọc

Có thể dùng Bloom filter local trong JVM, chẳng hạn qua thư viện Guava. Ví dụ minh họa (cần dependency Guava, import tương ứng và một nguồn dữ liệu thực):

```java
import com.google.common.hash.BloomFilter;
import com.google.common.hash.Funnels;
import java.nio.charset.StandardCharsets;

BloomFilter<CharSequence> productIds = BloomFilter.create(
    Funnels.stringFunnel(StandardCharsets.UTF_8),
    1_000_000L,
    0.01
);

// Chỉ thêm các ID được xác nhận là hợp lệ tại snapshot/epoch đang build.
productIds.put("tenant-A:P42");
productIds.put("tenant-A:P43");

boolean maybeExists = productIds.mightContain("tenant-A:P42");
// true: vẫn cần cache/DB để đọc payload và kiểm tra phiên bản.
```

Với filter đặt trong JVM:

- Lookup không phải gọi Redis qua mạng; đổi lại mỗi instance giữ bản bit array riêng.
- Thêm sản phẩm mới ở instance A **không tự cập nhật** Bloom của các instance B, C, D.
- Muốn thay snapshot phải có quy trình **build đầy đủ, catch-up event và cutover theo epoch**; không thay filter bằng một bản chưa hoàn chỉnh.
- Filter local phục hồi sau restart có thể chưa đầy đủ; phải coi là `UNKNOWN`/không sẵn sàng cho đến khi build xong.
- Bloom không chứa payload; cache Caffeine hoặc Redis vẫn có thể được dùng cho kết quả thật.

### 10.1. Giả mã kết hợp Bloom, cache và loader

```text
getProduct(request, productId):
    scope = authorizeAndNormalize(request, productId)
    membership = bloom.check(scope.membershipKey)

    if membership == DEFINITELY_ABSENT
       and bloom.isCompleteForRequiredVersion(scope):
        return NOT_FOUND

    # MAYBE_PRESENT hoặc UNKNOWN / snapshot chưa đủ mới:
    cached = resultCache.get(scope.cacheKey)
    if cached is acceptable under freshness/authorization contract:
        return cached

    return singleFlightLoad(scope.cacheKey, deadline, () -> {
        result = authoritativeSource.read(scope)
        if result == NOT_FOUND:
            negativeCache.put(scope.cacheKey, NOT_FOUND, shortTtl)
            return NOT_FOUND

        outcome = resultCache.putWithVersionGuard(
            scope.cacheKey, result, suitableTtl
        )
        if outcome == REJECTED_STALE_VERSION:
            # Loader có thể đã đọc replica cũ trong khi nguồn đổi.
            # Không được tự trả result cũ khi guard đã từ chối.
            return readCurrentOrFailByConsistencyContract(scope)
        return result
    })
```

Các tên `isCompleteForRequiredVersion`, `singleFlightLoad`, `putWithVersionGuard` và `readCurrentOrFailByConsistencyContract` là **API thiết kế minh họa**, không phải hàm mặc định của Guava, Redis hay Spring Cache. Điều cốt lõi là **không dùng Bloom negative từ một snapshot chưa đủ mới làm kết luận chắc chắn về DB hiện tại**, và không trả dữ liệu cũ khi version guard đã phát hiện lỗi thời.

## 11. Cập nhật Bloom khi dữ liệu thay đổi

### 11.1. Tạo mới: cửa sổ nguy hiểm nhất

Giả sử lúc `t0`, Bloom chưa có ID `P42`. Đến `t1`, ứng dụng commit bản ghi mới trong DB; `t2` một client đọc `P42`; đến `t3` worker mới nhận event và thêm `P42` vào Bloom.

```text
t0   Bloom: P42 = absent
t1   DB: INSERT P42 commit thành công
t2   GET P42 → Bloom negative → 404 sai nếu xem Bloom là nguồn chắc chắn
t3   Worker: BF.ADD P42
```

Về toán học, Bloom không trả false negative đối với **tập ID đã nạp**, nhưng tại `t2` nó **chưa được nạp P42**. Do đó từ góc nhìn DB hiện tại, filter đã tạo ra một **âm tính giả vận hành**.

Các cách xử lý:

1. **Cập nhật trước khi công bố tạo mới:** thêm ID vào Bloom trước khi bản ghi được phép xuất hiện. Nếu DB transaction sau đó rollback, Bloom có thể giữ **dương tính giả dư thừa** (thêm tải kiểm tra, nhưng không trả 404 sai). Cần đánh giá chi phí và rollback/retention phù hợp; không có transaction tự động giữa DB và Redis.
2. **Đồng bộ qua outbox:** ghi event tạo mới trong cùng DB transaction rồi đưa đến Bloom. Phải thừa nhận cửa sổ lag; endpoint cần đọc bản mới ngay phải **bypass filter hoặc kiểm tra version** trong cửa sổ đó.
3. **Snapshot + change feed có watermark:** chỉ coi snapshot filter là đủ mới cho tập dữ liệu đến một mốc đã biết, xử lý cả thay đổi sau snapshot và fail-open những request cần trạng thái mới hơn.
4. **Đường đọc đặc biệt sau tạo:** client mang token/version từ API tạo và đọc nguồn có thẩm quyền nếu Bloom chưa bắt kịp.

Không thể đồng thời có filter chỉ cập nhật bất đồng bộ **và** cam kết “mọi GET sau commit đều không 404 sai” nếu không có thêm cơ chế bảo vệ đường đọc.

### 11.2. Xóa dữ liệu: Bloom chuẩn không hỗ trợ xóa từng key

Trong Bloom filter thông thường, mỗi bit có thể đang được dùng chung bởi nhiều ID. Nếu xóa các bit của `P42`, ta có thể vô tình đặt 0 lên một vị trí mà `P43` cũng cần, khiến `P43` bị **âm tính giả**. Vì vậy **không xóa bit thủ công** khi một sản phẩm bị xóa.

Phương án hợp lý:

- Để ID đã xóa còn nằm trong Bloom: kiểm tra trả “có thể”, cache/DB xác nhận đã xóa rồi trả 404. Đây là **stale positive**, không làm đối tượng đã xóa được tạo lại.
- Xây lại filter từ tập ID hiện hành theo snapshot/epoch, có cơ chế nhận/catch-up các thay đổi phát sinh trong lúc xây.
- Dùng **counting Bloom filter** hoặc cấu trúc hỗ trợ deletion nếu thực sự cần, với điều kiện cập nhật counter và concurrency đúng. Cấu trúc này dùng nhiều bộ nhớ hơn và có thể tạo âm tính giả nếu giảm counter sai hoặc overflow/underflow.

**Lưu ý:** Một Bloom “positive” cho ID đã xóa không phải dữ liệu trả về client; nó chỉ khiến yêu cầu tiếp tục tới tầng kiểm chứng. Muốn bảo vệ khỏi loader/event cũ làm bản ghi đã xóa tái xuất hiện trong cache, dùng **tombstone có version**, invalidation và sourceVersion guard, không dựa riêng vào Bloom.

### 11.3. Snapshot mới: không cutover khi đang nạp dở

Quy trình thay filter theo thế hệ:

```mermaid
flowchart TD
    A[Snapshot có mốc version W] --> B[Build Bloom mới từ tập ID]
    B --> C[Tiêu thụ thay đổi sau W theo thứ tự phù hợp]
    C --> D{Đã bắt kịp watermark cần bảo đảm?}
    D -- Chưa --> E[Tiếp tục catch-up; filter mới chưa được dùng để kết luận absent]
    E --> D
    D -- Rồi --> F[Cutover nguyên tử con trỏ epoch / snapshot]
    F --> G[Theo dõi lag và giữ đường fallback khi có thay đổi mới]
```

Trên hệ thống nhiều instance, mỗi node có thể sử dụng epoch khác nhau trong một khoảng thời gian. Nếu chưa thể chứng minh mỗi epoch bao trùm mọi ID cần phục vụ, chuyển những request nghi ngờ sang đường kiểm chứng nguồn, không đoán rằng tất cả filter đã đồng bộ.

### 11.4. Cache nhiều tầng và update pipeline

Với Caffeine L1 và Redis L2, không được coi việc cập nhật RedisBloom là tự động invalidation mọi L1. Đây là **hai nhóm trạng thái độc lập**:

- **Membership filter:** ID có thể tồn tại trong nguồn hay không.
- **Result cache:** payload/version của ID đang được phục vụ.

Sau INSERT/DELETE/UPDATE, đường xử lý phải đáp ứng hợp đồng nhất quán của từng nhóm. Đường đọc có thể hit L1 cũ **trước khi** đi tới RedisBloom; chỉ đặt Bloom phía L2 không bảo vệ một cache local trả nội dung đã lỗi thời.

## 12. Kết hợp Spring Cache mà không nhầm trách nhiệm

Spring Cache `@Cacheable` giúp cache kết quả phương thức, không tự xây hoặc duy trì Bloom filter:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id", sync = true)
    public ProductView load(String id) {
        return repository.loadView(id);
    }
}
```

Đây là ví dụ phương thức dùng Spring Cache; cần `@EnableCaching` và cấu hình CacheManager phù hợp. `sync = true` yêu cầu provider đồng bộ việc load cùng key **nếu hỗ trợ** và thường có tác dụng trong phạm vi provider, **không phải distributed single-flight mặc định cho mọi JVM**.

Để thêm Bloom, nên đặt bộ kiểm tra membership ở **facade/adapter trước khi gọi service cacheable**, bảo đảm:

- Input đã được chuẩn hóa và kiểm tra phạm vi quyền.
- Bloom `UNKNOWN` hoặc snapshot chưa bắt kịp không được biến thành 404.
- Cả phương thức nạp dữ liệu và negative cache vẫn có timeout, TTL, invalidation và cơ chế giảm duplicate load.
- `@Cacheable` trong chế độ proxy thường không intercept lời gọi từ chính cùng bean (self-invocation); cần kiểm thử đường thực sự chạy.
- CacheManager Caffeine/Redis quyết định TTL, eviction và tính chất loader; annotation không làm RedisBloom xuất hiện tự động.

## 13. Chính sách an toàn khi filter lỗi, mất dữ liệu hoặc bị tấn công

| Tình huống | Hành vi nguy hiểm | Hành vi nên thiết kế |
| --- | --- | --- |
| RedisBloom không sẵn sàng | Mọi kiểm tra lỗi được hiểu là “không tồn tại” | Trả `UNKNOWN`; fallback có giới hạn hoặc lỗi đúng hợp đồng |
| RedisBloom filter key bị xóa / restart chưa phục hồi | Bloom mới rỗng trả absent cho mọi ID | Không đánh dấu ready cho đến khi rebuild/catch-up |
| Outbox/event nạp ID mới chậm | GET ngay sau create nhận 404 sai | Bypass filter theo min-version hoặc bảo đảm đồng bộ |
| FPP cao do vượt capacity | Nhiều ID không tồn tại đi tiếp, nguồn tăng tải | Đo FPP, rebuild/expand, rate limit và negative cache |
| Kẻ tấn công dò false-positive keys | Một số ID không tồn tại liên tục lọt filter | Rate limit theo client/scope; negative cache; theo dõi hot unknown keys |
| Redis cache cũng lỗi | Fallback trực tiếp DB không giới hạn | Circuit breaker, bulkhead, timeout và ngân sách origin QPS |
| Xóa thủ công bit của filter chuẩn | ID còn tồn tại bị trả absent sai | Không xóa bit; rebuild hoặc cấu trúc hỗ trợ deletion được kiểm chứng |
| Filter “positive” bị coi là authenticated | Lộ dữ liệu khác tenant | Authorization độc lập; key được phân vùng đúng |

**Tư duy fail-safe:** một filter không đủ mới phải bị coi là **không có quyền kết luận vắng mặt**. Fallback về nguồn cũng cần giới hạn để không biến sự cố filter thành sự cố database. Với endpoint cần độ chính xác nghiêm ngặt, nếu không thể đọc nguồn có thẩm quyền thì trả lỗi theo hợp đồng thay vì tạo ra 404 sai.

## 14. Quan sát hiệu quả và độ đúng của Bloom

Hit rate của Redis không đủ để đánh giá Bloom. Nên đo:

| Nhóm | Chỉ số | Cách diễn giải |
| --- | --- | --- |
| Bloom outcomes | `definitelyAbsent`, `maybePresent`, `unknown` | Bao nhiêu request bị lọc, bao nhiêu request phải kiểm chứng |
| False positives | `bloomPositiveAndSourceNotFound` trên mẫu kiểm chứng | Ước lượng observed FPP **trên ID không có ở tập nguồn tham chiếu** |
| False negatives vận hành | ID nguồn có thật nhưng filter trả absent | Lỗi nghiêm trọng của sync/build/key normalization; cần alert |
| Filter capacity | Elements added, configured capacity, bit utilization, memory | Đánh giá nguy cơ FPP tăng và cần rebuild/expand |
| Đồng bộ filter | Snapshot epoch, event lag, watermark, build status | Filter có đủ mới để ra quyết định 404 không |
| Cache và nguồn | Redis/Caffeine hit/miss, negative-cache hit, origin QPS | Đo đúng số DB calls tránh được |
| Dồn tải | Loader concurrency, waiters, repeated loads per key | Bloom không thay single-flight; phát hiện stampede |
| SLO | API p50/p95/p99, error rate, stale response/version | Hiệu quả và correctness đầu cuối |
| Tài nguyên | Bloom memory, Redis RSS, CPU hashing, network, JVM heap/GC | Cân bằng FPP và tài nguyên |

### 14.1. Đo FPP đúng mẫu

FPP là xác suất Bloom trả positive **cho một key không được thêm**. Đo bằng tập ID **được xác minh không tồn tại trong snapshot nguồn tương ứng**, rồi kiểm tra tỷ lệ `maybePresent` trong mẫu này. Không lấy:

```text
positive Bloom requests / all requests
```

để gọi là FPP vì phần lớn positive có thể là ID có thật. Không chỉ lấy **tỷ lệ API trả 404** vì Bloom đã chặn một số request trước DB và 404 còn có thể do phân quyền/độ trễ đồng bộ.

Nếu kiểm tra 100.000 ID thực sự không thuộc tập, FPP mục tiêu 1% tạo kỳ vọng khoảng 1.000 false positives, **không bảo đảm chính xác 1.000**. Cần tính biến động thống kê và thử trên phân bố ID có thực tế/đối kháng phù hợp.

### 14.2. Kiểm soát cardinality metric

Không gắn từng ID, user hay tenant tùy ý làm label Prometheus: cardinality có thể tăng theo hàng triệu key và rò thông tin. Dùng namespace, type, epoch, outcome; sử dụng sampling/tracing có kiểm soát và ẩn giá trị nhạy cảm.

## 15. Bài thực hành tích hợp

### 15.1. Bối cảnh và mục tiêu

Xây một dịch vụ tra cứu sản phẩm với:

- Database test chứa **100.000 ID hợp lệ**.
- Redis làm result cache, tùy chọn RedisBloom hoặc filter local Guava.
- Một luồng giả lập ID **không tồn tại**, một luồng hot ID đang có thật và một luồng thêm sản phẩm mới.
- FPP mục tiêu ban đầu **1%**, TTL kết quả 60 giây và negative cache TTL ngắn theo yêu cầu bài test.

Các giá trị là **cấu hình minh họa để học**, không phải chuẩn cho mọi hệ thống.

### 15.2. Các bước thử nghiệm

1. Chạy **baseline không Bloom**, tạo nhiều ID ngẫu nhiên không tồn tại; đo origin QPS, p95/p99 và lỗi.
2. Build Bloom từ **toàn bộ tập ID hiện hữu theo một snapshot đã xác định**; xác nhận trạng thái READY và epoch.
3. Chạy lại cùng workload: đo `bloomDefinitelyAbsent`, observed FPP và origin QPS. Xác nhận mọi ID có thật trong snapshot không bị Bloom trả absent.
4. Bật negative cache TTL ngắn; thử một **false-positive ID được đọc lặp** để xem QPS nguồn giảm thế nào.
5. Dùng 100 request đồng thời cho cùng **hot ID thật** sau khi cache hết hạn; xác nhận Bloom không tự giảm số lượt load, sau đó bật single-flight và so sánh.
6. Tăng số ID thêm vào vượt capacity mục tiêu; đo FPP, bộ nhớ và thời gian mỗi lượt lookup.
7. Tạo sản phẩm mới rồi **cố tình trì hoãn việc add Bloom**; đo khả năng bị 404 sai, thử fallback bằng min-version/epoch.
8. Xóa sản phẩm; giữ Bloom positive và xác nhận API vẫn trả not found từ nguồn/cache phù hợp, không xuất hiện payload cũ.
9. Ngắt RedisBloom hoặc xóa **đúng filter test**; ứng dụng phải trả `UNKNOWN`/fallback, không 404 đồng loạt.
10. Nếu có nhiều JVM, giữ snapshot filter khác epoch giữa hai instance để kiểm tra tính nhất quán của đường đọc và cơ chế replay/catch-up.

### 15.3. Ma trận kiểm thử tối thiểu

| Test | Kỳ vọng |
| --- | --- |
| ID đã thêm vào Bloom | `mightContain = true` trong filter nguyên vẹn |
| ID chưa thêm | Phần lớn nhận negative; một tỷ lệ dương tính giả được chấp nhận |
| Bloom positive, DB không có | API vẫn trả not found; không tự tạo payload |
| Bloom negative, DB mới có nhưng filter chưa cập nhật | Không được 404 sai nếu hợp đồng yêu cầu read-after-write; có fallback |
| Thêm vượt capacity | FPP tăng hoặc filter expand theo đặc tính triển khai; hệ thống đo và xử lý |
| Hai tenant có cùng product ID | Không đánh đồng quyền hoặc membership key giữa tenant |
| Cache hot key hết hạn | Bloom vẫn positive; single-flight/bulkhead mới xử lý stampede |
| Bloom outage | Không coi lỗi là negative; origin QPS có giới hạn |
| Tải lại từ snapshot cũ | Chưa READY hoặc chỉ dùng theo epoch được phép |
| Sản phẩm bị delete | Bloom có thể còn positive; nguồn/version/tombstone ngăn trả payload cũ |
| Negative-cache TTL còn hạn sau create | Được invalidation hoặc read-your-writes bypass phù hợp |
| 100.000 key không tồn tại đã xác minh | Observed FPP xấp xỉ mục tiêu theo sai số chấp nhận của thí nghiệm |

## 16. Sai lầm thường gặp

**Sai lầm 1: “Bloom positive nghĩa là database chắc chắn có ID.”** Bloom trả **có thể**; false positive cần được xác minh ở cache/nguồn.

**Sai lầm 2: “Bloom không có false negative, nên luôn được trả 404 khi filter âm tính.”** Tính chất đó chỉ đúng với tập đã được nạp đầy đủ. DB vừa INSERT nhưng Bloom chưa add có thể khiến API trả 404 sai.

**Sai lầm 3: “Bloom filter giải quyết mọi cache stampede.”** Nó chủ yếu giảm cache penetration do ID không tồn tại; hot key thật vẫn cần single-flight, TTL jitter, refresh hoặc giới hạn loader.

**Sai lầm 4: “FPP 1% nghĩa là 1% mọi request sai.”** FPP áp trên các ID không thuộc tập filter, còn API vẫn kiểm chứng nên không phải tỷ lệ trả dữ liệu sai.

**Sai lầm 5: “Đặt capacity 1 triệu nhưng thêm 2 triệu ID không ảnh hưởng.”** FPP tăng rõ rệt nếu filter cố định, làm tải nguồn tăng.

**Sai lầm 6: “Khi xóa sản phẩm, chỉ cần tắt các bit của nó.”** Các bit có thể được chia sẻ với ID khác, gây âm tính giả.

**Sai lầm 7: “RedisBloom đã được thêm thì mọi Caffeine L1 tự cập nhật.”** Filter membership và result cache là hai trạng thái khác nhau; JVM L1 có thể vẫn giữ payload cũ.

**Sai lầm 8: “Filter timeout nghĩa là ID chắc chắn không tồn tại.”** Lỗi kết nối là `UNKNOWN`, phải fallback an toàn hoặc báo lỗi theo hợp đồng.

**Sai lầm 9: “Negative cache có thể giữ 404 mãi.”** ID có thể được tạo mới; cần TTL/invalidation hoặc version guard.

**Sai lầm 10: “Giảm false positive tới 0% là mục tiêu mặc định.”** Bloom có sự đánh đổi giữa FPP, bit, hash cost và memory. Nếu yêu cầu membership chính xác tuyệt đối, phải chọn dữ liệu/cấu trúc kiểm chứng khác.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Bloom trả positive cho `P99`, nhưng DB không có sản phẩm đó. Hệ thống nên trả gì và đây là lỗi gì?

*Gợi ý:* Trả not found theo hợp đồng. Bloom positive là **false positive** nếu P99 chưa từng thêm; không trả sản phẩm giả.

**Câu 2.** Vì sao Bloom chuẩn có thể không có false negative về mặt toán học nhưng API vẫn trả 404 sai ngay sau khi tạo sản phẩm?

*Gợi ý:* DB và Bloom không cập nhật nguyên tử; snapshot/worker có thể chưa thêm ID vừa commit.

**Câu 3.** Một filter thiết kế cho 1 triệu ID với FPP 1% dùng khoảng bao nhiêu bit và bao nhiêu hash?

*Gợi ý:* Khoảng 9,59 triệu bit, gần 1,14 MiB bit array và 7 vị trí băm theo công thức tối ưu.

**Câu 4.** Nếu số phần tử tăng gấp đôi nhưng giữ nguyên filter cố định, điều gì xảy ra với FPP?

*Gợi ý:* Nó tăng vì nhiều bit là 1; với ví dụ trong bài, từ khoảng 1% lên khoảng 15,7%.

**Câu 5.** Một hot key `P42` có thật vừa hết TTL và 200 request cùng miss. Bloom có giúp chỉ một request đọc DB không?

*Gợi ý:* Không. Vì P42 có thật nên Bloom positive; cần single-flight/request coalescing.

**Câu 6.** Một ID không có thật bị Bloom false positive và được truy cập lặp lại 1.000 lần. Cơ chế nào giúp tránh 1.000 lần gọi DB?

*Gợi ý:* Negative caching có TTL sau khi nguồn xác nhận không tồn tại, kết hợp single-flight và giới hạn tải.

**Câu 7.** Tại sao không được xóa trực tiếp bit của ID khỏi Bloom chuẩn?

*Gợi ý:* Bit được các phần tử khác dùng chung; xóa bit có thể tạo false negative cho ID vẫn thuộc tập.

**Câu 8.** RedisBloom không truy cập được, app nhận timeout. Có nên trả 404 cho mọi ID để bảo vệ DB không?

*Gợi ý:* Không. Timeout không chứng minh không tồn tại; dùng trạng thái UNKNOWN và fallback có budget hoặc lỗi có định nghĩa.

**Câu 9.** 5.000 RPS có 40% ID không tồn tại; Bloom FPP 1% và mọi false positive đều đến DB. Bao nhiêu QPS không tồn tại còn lọt tới DB theo mô hình đơn giản?

*Gợi ý:* `5.000 × 0,40 × 0,01 = 20 QPS`, chưa tính các lượt miss của ID thật.

**Câu 10.** Vì sao tỷ lệ `Bloom positive / tổng request` không phải false-positive rate?

*Gợi ý:* Mẫu số của FPP phải là các ID không thuộc tập; nhiều positive là các key thực sự đã thêm.

## Ghi nhớ

**Bloom filter** là lớp kiểm tra membership tiết kiệm bộ nhớ, giúp chặn phần lớn lượt truy vấn tới **ID không thuộc tập đã nạp**. Nó có thể **dương tính giả**: positive chỉ có nghĩa *có thể tồn tại*, còn kết quả thật phải được xác nhận qua cache/nguồn. Bloom chuẩn không có âm tính giả đối với tập được nạp đầy đủ và không bị sửa sai; **đồng bộ DB–filter không đúng vẫn có thể làm ứng dụng trả 404 sai cho ID vừa tạo**.

Trong **DATA_CACHING**, hãy sizing bit array/số hash theo **FPP và origin QPS mục tiêu**, theo dõi capacity/epoch, xử lý INSERT/DELETE và filter outage an toàn; kết hợp **negative caching** cho ID không tồn tại bị truy vấn lặp và **single-flight, bulkhead, TTL/invalidation** cho các đợt cache miss. Bloom giúp chống **cache penetration**, nhưng **không tự chống cache stampede của hot key có thật**. Hãy đo cả **observed FPP, false negatives vận hành, p95/p99, tải nguồn, độ mới và chi phí bộ nhớ** trước khi kết luận hệ thống đã được bảo vệ.
