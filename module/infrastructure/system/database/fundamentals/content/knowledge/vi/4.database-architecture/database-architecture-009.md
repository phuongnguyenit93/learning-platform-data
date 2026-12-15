# Phân biệt cơ sở dữ liệu với bộ nhớ đệm và công cụ tìm kiếm chuyên dụng

> **Chương:** Kiến trúc cơ sở dữ liệu  
> **Module:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình dữ liệu, SQL, giao dịch, truy cập đồng thời, chỉ mục và lựa chọn, kết nối, vận hành các thành phần lưu trữ.  
> **Tình huống xuyên suốt:** Một cửa hàng trực tuyến lưu sản phẩm, phục vụ lượt xem sản phẩm lớn và cho phép khách tìm kiếm bằng từ khóa.

Cơ sở dữ liệu (**database**), bộ nhớ đệm (**cache**) và công cụ tìm kiếm chuyên dụng (**search engine**) có thể cùng lưu một phần thông tin của sản phẩm. Tuy nhiên, chúng giải quyết **ba nhiệm vụ khác nhau**:

- **Cơ sở dữ liệu:** quản lý dữ liệu nghiệp vụ và các thao tác cập nhật nhất quán.
- **Bộ nhớ đệm:** giảm thời gian và chi phí truy cập bằng cách giữ lại kết quả có khả năng được dùng tiếp.
- **Công cụ tìm kiếm chuyên dụng:** xây dựng cấu trúc chỉ mục phục vụ tìm theo nội dung, lọc, xếp hạng độ liên quan và điều hướng kết quả.

Hiểu rõ **nơi nào nắm dữ liệu có thẩm quyền**, **bản sao nào có thể trễ** và **lỗi của mỗi thành phần ảnh hưởng đến nghiệp vụ thế nào** là nền tảng để lựa chọn kiến trúc đúng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò, cách truy cập dữ liệu và đặc điểm nhất quán của database, cache và search engine.
2. Xác định **nguồn dữ liệu có thẩm quyền (source of truth)** trong tình huống cụ thể.
3. Giải thích các chiến lược lưu cache: **cache-aside, read-through, write-through, write-behind**.
4. Hiểu các khái niệm **cache hit/miss**, **TTL**, **eviction**, **invalidation**, dữ liệu cũ và **cache stampede**.
5. Mô tả cách công cụ tìm kiếm dùng **inverted index**, phân tích từ khóa và xếp hạng kết quả.
6. Đề xuất luồng ghi và đồng bộ từ database đến search index bằng **transactional outbox/CDC**.
7. Chọn thành phần phù hợp cho truy vấn SQL, tra cứu nhanh, tìm kiếm văn bản và báo cáo phân tích.

## 2. Một sản phẩm nhưng ba nhu cầu rất khác

Giả sử hệ thống có sản phẩm sau:

| Thuộc tính | Giá trị |
|---|---|
| `product_id` | `P042` |
| `sku` | `MOU-BT-042` |
| `name` | Chuột Bluetooth không dây |
| `description` | Chuột không dây, kết nối Bluetooth, pin sạc |
| `current_price_vnd` | 300.000 |
| `stock_on_hand` | 8 |
| `is_active` | `true` |

Ba yêu cầu đến hệ thống:

**Yêu cầu A — Mua 2 chuột:** Hệ thống phải biết chính xác giá bán đã xác nhận, kiểm tra tồn khả dụng, tạo đơn, trừ hoặc giữ hàng trong một quy trình an toàn khi nhiều người cùng mua. Đây là **nghiệp vụ ghi và kiểm soát tính nhất quán**.

**Yêu cầu B — Xem lại trang sản phẩm:** Trong vài phút, hàng nghìn lượt xem cùng một trang sản phẩm. Nhiều lượt đọc trả lại nội dung tương tự. Đây là cơ hội cho **cache**.

**Yêu cầu C — Tìm “chuột bluetooth sạc pin”:** Người dùng không biết ID sản phẩm; cần tìm theo từ, cụm từ, đôi khi khác thứ tự hoặc có lỗi gõ. Hệ thống phải sắp xếp sản phẩm theo mức độ phù hợp. Đây là nhu cầu của **search engine**.

Ba yêu cầu cùng nhắc tới `P042` nhưng có yêu cầu về **tính đúng**, **độ mới**, **cách tìm** và **độ trễ** rất khác nhau. Vì thế không nên gộp cả ba khái niệm thành “một nơi để lưu dữ liệu”.

## 3. Bảng đối chiếu nhanh

| Tiêu chí | Cơ sở dữ liệu | Bộ nhớ đệm | Công cụ tìm kiếm chuyên dụng |
|---|---|---|---|
| Câu hỏi chính | “Dữ liệu nghiệp vụ hiện có và thay đổi thế nào?” | “Kết quả nào cần đọc lại thật nhanh?” | “Những tài liệu nào phù hợp với ý định tìm kiếm?” |
| Vai trò thường gặp | Nguồn dữ liệu có thẩm quyền | Bản sao/giá trị suy ra để tăng tốc | Chỉ mục và bản biểu diễn tối ưu cho truy vấn tìm kiếm |
| Tổ chức dữ liệu | Bảng, tài liệu, khóa–giá trị, đồ thị... tùy hệ quản trị | Khóa–giá trị, đối tượng, trang, kết quả truy vấn... | Tài liệu, trường, token, chỉ mục đảo... |
| Truy cập nổi bật | Đọc/ghi theo khóa, SQL, quan hệ, giao dịch | `GET` theo khóa, TTL, phục vụ nội dung lặp | Toàn văn, bộ lọc, relevance, autocomplete, facets |
| Độ mới cần thiết | Theo cam kết của hệ quản trị và cách dùng replica/transaction | Có thể cũ trong khoảng được chấp nhận | Chỉ mục có thể trễ so với nguồn cập nhật |
| Khi mất dữ liệu thành phần | Cần phục hồi từ backup/log hoặc cơ chế bền vững | Thường có thể tính hoặc nạp lại từ nguồn | Thường có thể xây dựng lại chỉ mục từ nguồn |
| Kỹ thuật thường gặp | Ràng buộc, transaction, index, backup, replication | TTL, eviction, invalidation, cache-aside | Analyzer, inverted index, scoring, indexing pipeline |

Đây là **vai trò thường dùng trong kiến trúc**, không phải giới hạn tuyệt đối của từng sản phẩm. Redis có khả năng lưu bền vững và có thể được dùng như một cơ sở dữ liệu cho một số bài toán. PostgreSQL hỗ trợ tìm kiếm toàn văn. Một số search engine có tính năng lưu dữ liệu và cập nhật. Ta phân biệt chúng dựa vào **trách nhiệm mà hệ thống giao cho từng thành phần**, thay vì dựa vào tên thương mại.

## 4. Kiến trúc tham chiếu: nguồn chính, cache và search index

```mermaid
flowchart TD
    U["Người dùng / Ứng dụng"] --> API["API / Dịch vụ sản phẩm"]

    API -->|"Đọc theo ID: thử cache"| C[("Cache<br/>product:P042")]
    C -. "cache miss" .-> API

    API -->|"Đọc/ghi nghiệp vụ<br/>đơn hàng, giá, tồn kho"| DB[("Database<br/>nguồn dữ liệu chính")]
    DB -->|"Giao dịch ghi kèm sự kiện"| OB[("Outbox<br/>trong database")]
    OB -->|"Worker / CDC"| SW["Bộ đồng bộ chỉ mục"]
    SW --> SE[("Search index")]

    API -->|"Tìm kiếm từ khóa"| SE
    API -->|"Nạp cache / vô hiệu hóa"| C
```

**Luồng đọc theo ID:** `API → cache`; nếu cache chưa có hoặc không dùng được, `API → database`; có thể ghi lại kết quả vào cache với thời hạn phù hợp.

**Luồng tìm theo nội dung:** `API → search index` để lấy danh sách ứng viên và độ liên quan; sau đó có thể lấy thêm dữ liệu từ database hoặc cache. Ở bước **đặt hàng/thanh toán**, kiểm tra dữ liệu có thẩm quyền trong quy trình nghiệp vụ.

**Luồng cập nhật:** giao dịch ghi dữ liệu chính vào database; sau khi thay đổi được xác nhận, hệ thống vô hiệu hóa cache và chuyển sự kiện cho bộ đồng bộ search. Hai thao tác cập nhật bản sao có thể xảy ra **sau giao dịch**; cần cơ chế retry và giám sát.

Trong sơ đồ, **outbox được lưu trong cùng database và cùng transaction với thay đổi nghiệp vụ**. Mũi tên biểu diễn luồng xử lý logic, không ám chỉ mọi thành phần được cập nhật tức thì.

## 5. Cơ sở dữ liệu: giữ sự thật nghiệp vụ và bảo đảm quy tắc

Cơ sở dữ liệu quản lý thông tin cần tồn tại ổn định, tra cứu có cấu trúc và cập nhật đúng theo quy tắc nghiệp vụ. Ví dụ với PostgreSQL:

```sql
CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    current_price_vnd BIGINT NOT NULL
        CHECK (current_price_vnd >= 0),
    stock_on_hand INTEGER NOT NULL
        CHECK (stock_on_hand >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO products
    (product_id, sku, name, description, current_price_vnd, stock_on_hand)
VALUES (
    'P042',
    'MOU-BT-042',
    'Chuột Bluetooth không dây',
    'Chuột không dây, kết nối Bluetooth, pin sạc',
    300000,
    8
);
```

Trong ví dụ, các quy tắc được cơ sở dữ liệu kiểm soát trực tiếp gồm:

- `product_id` là khóa chính, định danh duy nhất.
- `sku` không trùng do `UNIQUE`.
- Giá không âm và số lượng tồn không âm nhờ `CHECK`.
- Các cột bắt buộc phải có giá trị nhờ `NOT NULL`.

Khi người dùng đặt mua 2 sản phẩm, một cập nhật tồn kho an toàn hơn thao tác “đọc tồn rồi trừ” là:

```sql
BEGIN;

UPDATE products
SET stock_on_hand = stock_on_hand - 2,
    version = version + 1,
    updated_at = now()
WHERE product_id = 'P042'
  AND is_active = TRUE
  AND stock_on_hand >= 2
RETURNING product_id, stock_on_hand, current_price_vnd, version;

-- Ứng dụng phải xác nhận UPDATE trả về đúng một dòng.
-- Nếu không có dòng, ROLLBACK và báo hết hàng/không bán.
-- Nếu có dòng, tiếp tục tạo đơn và chi tiết đơn trong cùng transaction.

COMMIT;
```

Đây là **đoạn minh họa ý tưởng cập nhật tồn**, chưa phải quy trình đặt hàng đầy đủ. Trong ứng dụng thực, chỉ `COMMIT` sau khi tạo đơn, chi tiết và mọi thao tác bắt buộc đều thành công; nếu bất kỳ bước nào lỗi thì `ROLLBACK`. Giá áp dụng cho đơn phải được chốt trong quy trình giao dịch, không tin vào giá được gửi từ phía trình duyệt.

Các cơ chế như khóa, mức cô lập, giao dịch, chỉ mục, backup và restore là trọng tâm của việc **vận hành hệ quản trị cơ sở dữ liệu**. Tùy loại NoSQL, các tính năng tương đương có thể có phạm vi và điều kiện khác nhau.

### Cơ sở dữ liệu cũng có chỉ mục

Có thể tạo chỉ mục B-tree để truy vấn theo SKU:

```sql
CREATE INDEX idx_products_active_price
ON products (is_active, current_price_vnd);
```

PostgreSQL tự tạo chỉ mục cho `PRIMARY KEY` và `UNIQUE` nên không cần thêm một B-tree trùng với `product_id` hoặc `sku`. Chỉ mục là **cấu trúc tăng tốc tìm kiếm trong database**, nhưng **không đồng nghĩa** với một hệ thống search riêng biệt. Một database có thể có nhiều kiểu chỉ mục, bao gồm cả chỉ mục hỗ trợ tìm văn bản.

## 6. Cache: giữ kết quả có thể tái sử dụng để giảm chi phí đọc

Cache thường lưu **bản sao**, **kết quả tính toán** hoặc **biểu diễn đã chuẩn bị sẵn**. Nó hữu ích khi:

- Nhiều người đọc cùng một sản phẩm, danh mục hoặc cấu hình.
- Một phép tính, truy vấn JOIN hoặc tổng hợp lặp lại nhiều lần.
- Chấp nhận được khoảng trễ ngắn trước khi dữ liệu hiển thị được cập nhật.
- Giảm tải database ở luồng đọc có tần suất lớn.

Cache có thể đặt trong **bộ nhớ của tiến trình**, Redis/Memcached dùng chung, trình duyệt hoặc CDN. Mỗi vị trí có phạm vi chia sẻ, thời gian sống, cách vô hiệu hóa và yêu cầu an toàn riêng.

### 6.1. Cache hit, cache miss và TTL

Giả sử khóa cache là `product:v1:P042`.

- **Cache hit:** dữ liệu còn hợp lệ được tìm thấy; hệ thống dùng kết quả cache.
- **Cache miss:** khóa không có, đã hết hạn hoặc không dùng được; hệ thống tìm dữ liệu ở nguồn khác.
- **TTL (time to live):** khoảng thời gian tối đa một bản ghi được giữ theo cơ chế hết hạn, ví dụ 60 giây.
- **Eviction:** cache chủ động loại bớt dữ liệu (chẳng hạn khi đầy bộ nhớ), ngay cả trước khi TTL hết.

Ví dụ lệnh Redis CLI:

```bash
SET product:v1:P042 '{"productId":"P042","name":"Chuột Bluetooth không dây","priceVnd":300000}' EX 60
GET product:v1:P042
TTL product:v1:P042
DEL product:v1:P042
```

Lệnh `EX 60` đặt thời hạn 60 giây, không có nghĩa bản ghi chắc chắn được giữ đủ 60 giây: cơ chế thu hồi bộ nhớ vẫn có thể loại nó sớm. Sau `DEL`, lần đọc tiếp theo sẽ phải lấy lại dữ liệu. Nếu không có Redis, cache cũng có thể chỉ là một cấu trúc map trong bộ nhớ ứng dụng; nguyên lý vẫn tương tự.

### 6.2. Cache-aside: mẫu phổ biến nhất

Ứng dụng tự quyết định truy cập cache và nạp lại khi thiếu:

```mermaid
sequenceDiagram
    participant User as Client
    participant API as API
    participant Cache as Cache
    participant DB as Database

    User->>API: GET /products/P042
    API->>Cache: GET product:v1:P042
    alt Cache hit
        Cache-->>API: Giá trị đã lưu
    else Cache miss
        API->>DB: SELECT product P042
        DB-->>API: Dữ liệu hiện tại
        API->>Cache: SET product:v1:P042 với TTL
    end
    API-->>User: Thông tin sản phẩm
```

Pseudocode minh họa:

```javascript
async function getProduct(productId) {
  const key = "product:v1:" + productId;

  try {
    const cached = await cache.get(key);
    if (cached !== null) return JSON.parse(cached);
  } catch (error) {
    // Cache gián đoạn: đọc từ nguồn chính.
    logCacheFailure(error);
  }

  const product = await db.findProductById(productId);

  if (product !== null) {
    try {
      await cache.set(key, JSON.stringify(product), { EX: 60 });
    } catch (error) {
      logCacheFailure(error);
    }
  }

  return product;
}
```

Đây là pseudocode, không ràng buộc vào một thư viện Node.js cụ thể. Trường hợp `product === null` chưa được cache nhằm giữ ví dụ đơn giản; hệ thống thật có thể dùng **negative caching** với TTL ngắn để giảm nhiều truy vấn cho ID không tồn tại.

**Lưu ý về tính đúng:** ngay cả khi cache trả về dữ liệu, giá hoặc tồn kho để xác nhận thanh toán vẫn phải được kiểm tra và chốt bằng nguồn có thẩm quyền theo quy tắc nghiệp vụ.

### 6.3. Các chiến lược cache khác

| Chiến lược | Ai nạp/ghi cache? | Điểm mạnh | Rủi ro chính |
|---|---|---|---|
| **Cache-aside (lazy loading)** | Ứng dụng đọc cache, miss thì đọc DB rồi nạp | Chỉ cache dữ liệu thực sự được đọc; dễ triển khai | Dữ liệu có thể cũ; miss đầu tiên chậm; cần invalidation |
| **Read-through** | Tầng cache biết cách đọc nguồn khi miss | Ẩn phần logic miss khỏi ứng dụng | Phụ thuộc khả năng tích hợp cache–nguồn |
| **Write-through** | Ghi đi qua tầng cache, thường cập nhật nguồn và cache theo quy tắc đã định | Cache được cập nhật cùng đường ghi | Thêm độ trễ ghi; phải xử lý lỗi giữa hai nơi |
| **Write-behind (write-back)** | Ghi vào cache/hàng đợi trước, chuyển xuống nguồn sau | Có thể giảm độ trễ ghi nếu được thiết kế đúng | Mất dữ liệu đang chờ, lệch thứ tự, khó bảo đảm bền vững |

**Write-through không mặc nhiên là một transaction nguyên tử giữa DB và cache.** Nếu hai hệ thống độc lập, lỗi mạng ở giữa vẫn có thể khiến dữ liệu lệch. **Write-behind** đặc biệt cần hàng đợi bền vững, retry, chống ghi lặp và chiến lược khôi phục; không nên tự ý dùng để xác nhận tiền hoặc giữ tồn kho mà thiếu các bảo đảm cần thiết.

### 6.4. Invalidation và dữ liệu cũ

Giả sử `P042` có giá 300.000 VND và cache chứa mức giá đó trong 60 giây. Quản trị viên cập nhật giá trong database thành 320.000 VND. Nếu cache chưa được vô hiệu hóa, người dùng có thể vẫn thấy 300.000 VND.

Có ba cách thường kết hợp:

1. **TTL ngắn:** giới hạn thời gian dữ liệu có thể cũ trong điều kiện cache hoạt động bình thường.
2. **Xóa hoặc cập nhật cache sau khi DB commit:** ví dụ `DEL product:v1:P042`.
3. **Phiên bản hóa:** lưu và kiểm tra `version`/thời điểm cập nhật, hoặc dùng khóa có version trong nơi cần chống ghi đè bản cũ.

TTL chỉ đặt **giới hạn tuổi theo cấu hình**, không bảo đảm rằng mọi kết quả truy vấn luôn mới. Một bản sao chậm, một luồng xử lý lỗi hoặc một lần cập nhật sau cache invalidation đều có thể làm dữ liệu cũ tồn tại nếu không có thêm bảo vệ.

Đặc biệt chú ý **race condition**:

```text
T1: API-A cache miss, đọc DB được sản phẩm version=4.
T2: API-B cập nhật DB thành version=5 và xóa cache.
T3: API-A mới ghi version=4 vào cache.
T4: Người dùng tiếp theo nhận lại version=4 (cũ).
```

Chỉ “sau mỗi lần ghi DB thì DEL cache” không xóa hết mọi race. Các giải pháp tùy mức độ yêu cầu gồm: kiểm tra phiên bản khi cache fill, dùng cấu trúc cache chỉ cho phép cập nhật phiên bản mới hơn, đồng bộ key/version, vô hiệu hóa có thứ tự, hoặc chấp nhận stale trong giới hạn TTL. Nếu giá/tồn phải đúng tuyệt đối, **không dùng cache làm người ra quyết định cuối cùng**.

### 6.5. Cache stampede và hot key

Khi một sản phẩm “hot” vừa hết hạn cache, hàng nghìn yêu cầu có thể cùng miss và cùng gọi database: **cache stampede**. Các biện pháp có thể cân nhắc:

- **Single-flight / request coalescing:** chỉ một yêu cầu tải lại cùng khóa, các yêu cầu khác dùng kết quả đó.
- **TTL có jitter:** phân tán thời điểm hết hạn để tránh nhiều khóa hết hạn đồng loạt.
- **Stale-while-revalidate:** phục vụ giá trị cũ trong thời gian ngắn và làm mới bất đồng bộ, chỉ áp dụng cho dữ liệu cho phép cũ.
- **Rate limit và tải giảm cấp:** bảo vệ database khi cache tạm mất.
- **Pre-warm:** chủ động nạp những khóa rất phổ biến khi cần.

Cache hit ratio có thể tính:

\[
\text{Hit ratio}=\frac{\text{số lần hit}}{\text{số lần hit}+\text{số lần miss}}
\]

Tỷ lệ hit cao chỉ có giá trị nếu **kết quả đúng về nghiệp vụ** và giảm độ trễ/tải thực tế. Ngoài tỷ lệ hit, hãy theo dõi p95/p99 latency, miss rate, độ trễ nạp lại, số lần eviction, lỗi cache và lượng tải chuyển xuống DB.

## 7. Công cụ tìm kiếm chuyên dụng: tìm theo nội dung và mức độ liên quan

Database có thể trả lời `WHERE product_id = 'P042'` rất nhanh qua chỉ mục. Nhưng với câu “chuột bluetooth sạc pin”, yêu cầu là tìm **nhiều đối tượng có khả năng phù hợp** dù người dùng không biết ID.

Search engine như Elasticsearch hoặc OpenSearch thường tổ chức dữ liệu thành **document** và lập **inverted index (chỉ mục đảo)** cho các trường văn bản.

### 7.1. Inverted index hoạt động theo trực giác nào?

Thay vì đọc toàn bộ từng tài liệu để xem có chứa từ khóa hay không, hệ thống lập bảng ánh xạ gần như sau:

| Token đã xử lý | Danh sách tài liệu chứa token |
|---|---|
| `chuột` | `P042`, `P063` |
| `bluetooth` | `P042`, `P077` |
| `sạc` | `P042`, `P090` |
| `bàn` | `P005` |

Khi người dùng nhập “chuột bluetooth”, hệ thống có thể tra danh sách ứng viên tương ứng với các token rồi đánh giá độ liên quan, thay vì lần lượt đọc mô tả của mọi sản phẩm.

Trong thực tế, search engine có **analyzer** để chuyển văn bản thành token: chuẩn hóa, tách từ, loại từ dừng, xử lý biến thể, v.v. Với tiếng Việt, việc tách từ theo khoảng trắng có thể chưa đủ: “không dây”, “bàn phím” là những cụm có ý nghĩa. Chất lượng tìm kiếm phụ thuộc vào cấu hình analyzer, dữ liệu, đặc thù ngôn ngữ và cách kiểm thử relevance.

### 7.2. Tìm kiếm không chỉ là khớp chuỗi

Công cụ tìm kiếm có thể hỗ trợ:

- **Full-text:** tìm tài liệu theo nội dung từ/ngữ.
- **Relevance scoring:** xếp hạng tài liệu liên quan hơn, thường theo cơ chế như BM25 và cấu hình trường.
- **Autocomplete và prefix:** gợi ý khi mới gõ một phần từ.
- **Fuzzy matching:** cân nhắc những sai khác/ lỗi gõ theo cấu hình.
- **Filters:** lọc theo danh mục, trạng thái bán, khoảng giá.
- **Facets/aggregations:** số lượng kết quả theo thương hiệu, khoảng giá hoặc danh mục.

Các tính năng này đòi hỏi **lược đồ tìm kiếm, analyzer và pipeline đánh chỉ mục** được thiết kế theo nhu cầu; không phải chỉ cài một search engine là có chất lượng tốt ngay.

Ví dụ một document **để tìm kiếm và hiển thị**:

```json
{
  "product_id": "P042",
  "name": "Chuột Bluetooth không dây",
  "description": "Chuột không dây, kết nối Bluetooth, pin sạc",
  "category": "Phụ kiện",
  "is_active": true,
  "display_price_vnd": 300000,
  "source_version": 1
}
```

Trường `display_price_vnd` được đặt tên có chủ đích: đây là giá **để hiển thị/tìm lọc**, có thể chưa kịp đồng bộ khi giá trong database thay đổi. Giá xác nhận đặt hàng phải qua logic giao dịch của nguồn chính.

Ví dụ truy vấn kiểu Elasticsearch/OpenSearch DSL ở mức minh họa:

```json
{
  "size": 10,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "chuột bluetooth",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
```

Truy vấn ưu tiên trường `name` hơn `description` bằng hệ số `^3`. Kết quả phụ thuộc vào mapping, analyzer, scoring và nội dung chỉ mục; không thể suy ra thứ tự thực tế chỉ từ ví dụ JSON. Với bộ lọc giá, số liệu mới nhất có thể chưa xuất hiện ngay trên search index.

### 7.3. Vì sao SQL `LIKE` hoặc chỉ mục thông thường chưa chắc đáp ứng?

Truy vấn SQL đơn giản:

```sql
SELECT product_id, name
FROM products
WHERE name ILIKE '%bluetooth%';
```

Có thể đủ tốt nếu dữ liệu ít và yêu cầu tìm kiếm đơn giản. Tuy nhiên, tìm nhiều token, xếp hạng độ liên quan, kiểm lỗi gõ và faceting ở quy mô lớn có thể đòi hỏi thiết kế phức tạp hơn. PostgreSQL còn có **full-text search** và các kiểu chỉ mục như **GIN**, cũng như extension `pg_trgm` (nếu được cài), nên database quan hệ vẫn có thể giải quyết nhiều bài toán tìm kiếm hiệu quả.

**Không có quy tắc “cứ tìm kiếm là phải thêm Elasticsearch”.** Hãy dựa vào độ phức tạp truy vấn, khối lượng và tốc độ cập nhật dữ liệu, yêu cầu relevance, chi phí vận hành và kết quả đo đạc.

## 8. Đồng bộ database và search index

Một search index thường là **bản biểu diễn được tạo từ dữ liệu nguồn**, không được tự biến thành nơi duy nhất quyết định đơn hàng, giá thanh toán hay tồn kho nếu kiến trúc chưa thiết kế và cam kết điều đó.

Giả sử quản trị viên đổi giá `P042` từ 300.000 lên 320.000 VND:

1. Ứng dụng cập nhật giá trong database và `COMMIT`.
2. Cache sản phẩm cũ cần được xóa hoặc cập nhật an toàn.
3. Search index cần nhận bản cập nhật mới để hiển thị giá và lọc khoảng giá chính xác hơn.
4. Trong khoảng đồng bộ trễ, người dùng **có thể nhìn thấy** giá cũ ở kết quả tìm kiếm.
5. Khi thực sự đặt hàng, hệ thống **đọc/khóa/chốt giá theo nguồn có thẩm quyền** và hiển thị lại tổng tiền nếu giá đã đổi.

Nếu hệ thống ghi database thành công nhưng gửi yêu cầu cập nhật search bị lỗi, dữ liệu tìm kiếm vẫn cũ. Nếu cập nhật search trước rồi database ghi thất bại, chỉ mục có thể hiển thị thay đổi chưa hề được xác nhận. Đây là bài toán **dual-write** khi ghi hai hệ thống độc lập.

### 8.1. Vì sao nên dùng transactional outbox?

Trong một transaction của database, ta vừa cập nhật sản phẩm vừa thêm sự kiện vào bảng outbox. Worker xử lý các sự kiện này sau khi transaction được xác nhận.

```mermaid
sequenceDiagram
    participant Admin as Quản trị viên
    participant API as API
    participant DB as Database + Outbox
    participant Worker as Worker/CDC
    participant Search as Search index
    participant Cache as Cache

    Admin->>API: Cập nhật giá P042
    API->>DB: BEGIN; UPDATE + INSERT outbox; COMMIT
    DB-->>API: Thành công
    API->>Cache: DEL product:v1:P042
    Note over API,Cache: Nếu xóa cache lỗi, cần retry/TTL
    DB-->>Worker: Sự kiện outbox đã commit
    Worker->>Search: Upsert P042 với phiên bản nguồn
    Search-->>Worker: Xác nhận
    Worker->>DB: Đánh dấu sự kiện đã xử lý
```

Ví dụ cấu trúc outbox PostgreSQL:

```sql
CREATE TABLE product_search_outbox (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id TEXT NOT NULL,
    product_version BIGINT NOT NULL,
    event_type TEXT NOT NULL
        CHECK (event_type IN ('upsert', 'delete')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ
);

CREATE INDEX idx_search_outbox_pending
ON product_search_outbox (event_id)
WHERE processed_at IS NULL;
```

Cập nhật giá và phát sự kiện **trong cùng transaction**:

```sql
BEGIN;

WITH changed AS (
    UPDATE products
    SET current_price_vnd = 320000,
        version = version + 1,
        updated_at = now()
    WHERE product_id = 'P042'
    RETURNING product_id, version
)
INSERT INTO product_search_outbox
    (product_id, product_version, event_type)
SELECT product_id, version, 'upsert'
FROM changed;

-- Ứng dụng kiểm tra đã cập nhật đúng một sản phẩm.
COMMIT;
```

Nếu transaction rollback, **cả thay đổi sản phẩm lẫn sự kiện outbox** đều bị hủy. Nếu transaction commit, sự kiện vẫn nằm trong database để worker xử lý lại khi search engine tạm ngừng.

**Outbox không tự bảo đảm chỉ mục sẽ cập nhật đúng một lần.** Thực tế worker có thể áp dụng một sự kiện rồi bị lỗi trước khi đánh dấu `processed_at`; sau khi khởi động lại, worker gửi lại sự kiện đó. Vì vậy bộ đồng bộ phải **idempotent**.

### 8.2. Xử lý thứ tự, ghi lặp và xóa sản phẩm

Một thiết kế tối thiểu cho worker cần:

- **At-least-once + idempotency:** cùng sự kiện xử lý lại không làm sai dữ liệu.
- **Version check:** nếu index đã có phiên bản mới hơn, không cho sự kiện cũ ghi đè. Sử dụng tính năng kiểm soát phiên bản của engine hoặc cơ chế tuần tự hóa cập nhật theo `product_id`.
- **Thứ tự per-entity:** bảo đảm cập nhật v5 không bị v4 đến muộn ghi ngược.
- **Deletion/tombstone:** nếu nguồn ngừng bán hoặc xóa dữ liệu, sự kiện xóa phải được xử lý để sản phẩm cũ không xuất hiện mãi; không cho sự kiện upsert cũ khôi phục tài liệu đã xóa.
- **Retry với backoff, dead-letter/quarantine và cảnh báo:** xử lý sự kiện lỗi kéo dài thay vì âm thầm bỏ.
- **Reindex/reconciliation:** định kỳ hoặc khi cần, so sánh/xây lại chỉ mục từ dữ liệu nguồn để sửa lệch.

Một phương án worker khác là **CDC (Change Data Capture)**, đọc luồng thay đổi từ log của database và xây chỉ mục. CDC cũng cần giải quyết thứ tự, bootstrap/snapshot, offset, ghi lặp, thay đổi schema và mất kết nối.

**Độ trễ đồng bộ** nên được đo bằng thời gian từ lúc cập nhật nguồn thành công đến lúc dữ liệu tương ứng **có thể được tìm thấy** trong search index. Thời gian worker gửi xong không nhất thiết là thời điểm truy vấn search đã thấy dữ liệu mới, vì index còn có giai đoạn refresh.

## 9. Tính nhất quán và độ mới: điều gì được phép chậm?

Không phải mọi màn hình cần cùng một mức nhất quán. Một quyết định kiến trúc tốt phải mô tả cụ thể **dữ liệu nào được phép trễ, trong bao lâu và hệ thống phản ứng thế nào**.

| Tình huống | Nguồn nên dùng tại quyết định cuối cùng | Có thể chấp nhận bản sao trễ? |
|---|---|---|
| Xác nhận giá và số lượng lúc đặt hàng | Database và transaction nghiệp vụ | **Không** cho quyết định chốt đơn |
| Trừ kho, xử lý thanh toán | Nguồn giao dịch có thẩm quyền | **Không** cho quyết định ghi tiền/tồn |
| Trang giới thiệu sản phẩm | DB hoặc cache có giới hạn độ mới | Thường **có**, tùy quy tắc hiển thị |
| Gợi ý “sản phẩm liên quan” | Cache/search, dữ liệu suy ra | Thường **có**, trong ngưỡng cho phép |
| Tìm theo từ khóa và xếp hạng | Search index | Thường chấp nhận trễ ngắn |
| Báo cáo doanh thu đối soát | Nguồn giao dịch đã chốt, ETL theo quy tắc | Dữ liệu phân tích có thể trễ theo kỳ, nhưng cần đối soát |

**Strong consistency** ở phạm vi một thao tác hoặc giao dịch có thể giúp ứng dụng dựa vào trạng thái đã ghi. **Eventual consistency** nghĩa là bản sao sẽ hội tụ khi các thay đổi được chuyển và xử lý thành công; không tự nói rõ **bao lâu**, cũng không cho phép bỏ qua lỗi đồng bộ. Một số hệ thống còn cần **read-your-writes**: người vừa sửa sản phẩm mong thấy thay đổi của chính mình ngay, có thể phải đọc thẳng nguồn hoặc dùng cơ chế bảo đảm phiên bản.

Một cảnh báo quan trọng: database cũng có thể dùng **read replica bất đồng bộ**, nên “đọc từ database” chưa chắc đã có dữ liệu mới nhất nếu ứng dụng đang đọc replica. Cần biết chính xác nơi đọc và cam kết nhất quán của kiến trúc.

## 10. Khi một thành phần gặp lỗi

| Thành phần lỗi | Hậu quả có thể thấy | Chiến lược thường dùng |
|---|---|---|
| **Cache không truy cập được** | Cache miss tăng, API chậm, DB chịu tải lớn | Fallback về DB có giới hạn, timeout ngắn, circuit breaker, rate limit |
| **Search engine tạm ngừng** | Không tìm được theo từ khóa hoặc relevance suy giảm | Trả lỗi/giảm cấp rõ ràng; có thể fallback tìm đơn giản nếu đã thiết kế và thử tải |
| **Database nguồn chính bị lỗi** | Không thể chốt thao tác ghi cần tính nhất quán; đọc nguồn cũng ảnh hưởng | Failover/restore theo thiết kế, không chốt tiền/tồn từ cache cũ |
| **Luồng đồng bộ search ngừng** | Search vẫn hoạt động nhưng dữ liệu ngày càng cũ | Theo dõi backlog/lag, retry, cảnh báo, khôi phục và reindex |
| **Cache đầy/eviction nhiều** | Hit ratio giảm, database chịu thêm tải | Điều chỉnh dung lượng, TTL, chính sách key, kiểm soát hot key |
| **Sự kiện cập nhật đến sai thứ tự** | Chỉ mục có thể quay về dữ liệu cũ | Versioning, idempotency, thứ tự theo thực thể, reconciliation |

Khi database nguồn lỗi, ứng dụng có thể vẫn hiển thị **nội dung công khai cho phép cũ** từ cache hoặc search; nhưng không được diễn giải điều đó thành khả năng hoàn tất an toàn mọi giao dịch. **Khả năng đọc khi lỗi** và **khả năng ghi giao dịch an toàn** là hai yêu cầu riêng.

## 11. Bảo vệ dữ liệu và vận hành

Không nên vì cache/search “chỉ là bản sao” mà bỏ qua bảo mật và vận hành. Chúng có thể chứa cùng dữ liệu nhạy cảm với database.

**Kiểm soát truy cập:** user, tenant và role phải được áp dụng đúng khi lấy dữ liệu từ cache hoặc search. Một cache key chỉ gồm `productId` có thể phù hợp với sản phẩm công khai; đối với giỏ hàng, giá theo khách, tồn theo kho hoặc thông tin cá nhân, key cần chứa đầy đủ phạm vi quyền truy cập hoặc phải kiểm tra lại quyền trước khi trả kết quả.

**Dữ liệu nhạy cảm:** không đưa mật khẩu, token bí mật, thông tin thẻ thanh toán hoặc dữ liệu cá nhân không cần thiết vào chỉ mục tìm kiếm/cached response. Đặt thời hạn phù hợp và có quy trình xóa/ẩn danh đồng bộ giữa các bản sao.

**Khả năng phục hồi:** database chính cần chính sách backup và kiểm thử restore. Cache thường có thể nạp lại, nhưng cần kế hoạch chống quá tải khi cache trống. Search index có thể dựng lại từ nguồn, nhưng thời gian dựng lại và dữ liệu nguồn cần được ước lượng; một số hệ thống vẫn cần snapshot search để khôi phục nhanh.

**Quan sát:** theo dõi truy vấn DB chậm, tranh chấp khóa, p95/p99 của API, cache hit/miss và eviction, search query latency, lỗi chỉ mục, sự kiện outbox tồn đọng và **index freshness lag**. Các ngưỡng cảnh báo nên gắn với yêu cầu người dùng, không chỉ CPU/RAM.

**Chi phí:** thêm cache/search làm tăng hạ tầng, triển khai, quản lý schema, monitoring, phân quyền, sao lưu phù hợp, giải quyết sự cố và công sức kiểm thử. Chỉ thêm khi lợi ích được chứng minh bằng nhu cầu và số đo.

## 12. Chọn công cụ theo dạng truy vấn

| Câu hỏi từ ứng dụng | Lựa chọn ban đầu | Vì sao? |
|---|---|---|
| “Khách hàng `C012` có những đơn nào?” | Database với khóa ngoại/chỉ mục | Truy vấn quan hệ có cấu trúc, gắn dữ liệu nghiệp vụ |
| “Còn 2 sản phẩm `P042` để bán không?” | Database với update có điều kiện trong transaction | Cần quyết định nhất quán khi ghi đồng thời |
| “Trang `P042` vừa được xem hàng nghìn lần?” | Cache trước DB | Truy vấn lặp, có thể giảm tải đọc |
| “Tìm chuột Bluetooth có sạc pin gần đúng từ khóa?” | Search chuyên dụng, hoặc full-text index trong DB ở quy mô phù hợp | Cần phân tích văn bản, ranking và bộ lọc |
| “Tổng doanh thu theo tháng của một năm?” | SQL/OLAP/kho dữ liệu tùy quy mô | Tổng hợp báo cáo, quy tắc đối soát |
| “Ai liên quan đến thiết bị rủi ro qua ba bước?” | DB đồ thị hoặc SQL đệ quy, tùy dữ liệu/truy vấn | Đi theo chuỗi quan hệ nhiều bước |
| “Lọc danh sách sản phẩm đang bán và giá dưới 500.000 VND?” | Database có chỉ mục, có thể cache khi lặp | Điều kiện có cấu trúc; search riêng chưa chắc cần |

Kho dữ liệu phân tích (**data warehouse**) cũng **không đồng nghĩa** với cache hoặc search engine: nó tối ưu cho phân tích dữ liệu nhiều kỳ/nguồn và các truy vấn tổng hợp, thường có chu kỳ nạp dữ liệu và định nghĩa metric riêng.

### Khi chưa cần cache hoặc search riêng

Bắt đầu với database được thiết kế đúng, truy vấn có tham số, chỉ mục hợp lý và giới hạn truy vấn. Đo **tần suất**, **độ trễ**, **độ phức tạp tìm kiếm** và **tải thực**. Nếu vấn đề chỉ là một truy vấn SQL thiếu chỉ mục, việc bổ sung một cụm cache hoặc search có thể không giải quyết đúng nguyên nhân mà còn tăng độ phức tạp.

Khi thêm thành phần, cần viết rõ:

1. Dữ liệu nào ở DB là **source of truth**?
2. Nội dung cache/index nào được **suy ra** từ DB, và bằng luồng nào?
3. Người dùng chịu được **độ trễ** bao nhiêu?
4. Khi bản sao sai, mất hoặc không truy cập được, ứng dụng xử lý thế nào?
5. Sự kiện ghi lặp, sai thứ tự, xóa dữ liệu và phục hồi được bảo vệ bằng gì?
6. Phân quyền và vòng đời dữ liệu được áp dụng thế nào ở mọi bản sao?

## 13. Tình huống thực hành: đổi giá lúc khách đặt hàng

Giả sử cùng một thời điểm:

- `09:00:00`: database, cache và search đều hiển thị `P042 = 300.000 VND`.
- `09:00:02`: quản trị viên đổi giá trong database thành `320.000 VND` và transaction đã commit.
- `09:00:03`: cache chưa xóa xong; search index vẫn chứa bản cũ.
- `09:00:04`: khách bấm “Mua” từ trang tìm kiếm đang hiển thị 300.000 VND.

**Luồng xử lý phù hợp:**

1. Trang tìm kiếm có thể đang dùng bản sao cũ, vì đây là dữ liệu hiển thị.
2. API đặt hàng đọc giá hiện hành có thẩm quyền từ database và kiểm tra tồn kho trong transaction.
3. Nếu giá 320.000 VND khác giá khách vừa nhìn thấy, ứng dụng cần **thông báo và yêu cầu khách chấp nhận lại** theo quy tắc nghiệp vụ; không âm thầm tăng giá.
4. Sau khi khách xác nhận và giữ được hàng, hệ thống chốt giá dòng đơn là 320.000 VND trong quy trình nhất quán.
5. Cache/index nhận cập nhật hoặc hết hạn; hệ thống giám sát độ trễ và lỗi đồng bộ.

**Vấn đề cần tránh:** lấy giá từ cache/search rồi ghi thẳng số tiền thanh toán, hoặc cho phép một kết quả tìm kiếm cũ khẳng định “còn hàng” mà không kiểm tra lại.

## 14. Bài tập có đáp án gợi ý

### Bài 1 — Chọn thành phần

Ứng dụng có 50.000 sản phẩm, phần lớn truy vấn là `GET /products/{id}`, nội dung mô tả ít đổi, hiện database xử lý chậm vào giờ cao điểm. Bạn sẽ thử giải pháp nào trước?

**Gợi ý:** Đo truy vấn và index hiện tại; nếu việc đọc lặp lớn là nguyên nhân, thử **cache-aside** cho thông tin công khai theo ID với TTL và cơ chế invalidation. Kiểm tra p95, cache hit, lỗi và tải DB trước/sau khi áp dụng.

### Bài 2 — Cache có phải nguồn sự thật?

Cache Redis hiển thị `stock_on_hand = 3`, còn database trong transaction đang có `stock_on_hand = 1`. Có nên nhận đơn mua 2 chiếc không?

**Đáp án:** Không thể dựa vào cache để nhận đơn. Phải kiểm tra và cập nhật tồn trong database bằng thao tác nhất quán; với ví dụ này, yêu cầu 2 chiếc sẽ không giữ được hàng.

### Bài 3 — Phân biệt SQL index và search engine

Vì sao việc tạo B-tree trên `product_id` chưa đủ để tự động xử lý truy vấn “chuột không dây pin sạc” có lỗi chính tả?

**Gợi ý:** B-tree theo khóa tối ưu tra cứu/so sánh có cấu trúc. Tìm văn bản cần phân tích token, tương quan từ, có thể fuzzy và xếp hạng độ liên quan; dùng cơ chế full-text search thích hợp trong DB hoặc search engine chuyên dụng.

### Bài 4 — Sự kiện bị gửi lại

Worker đã gửi thành công sự kiện “`P042` version 7” vào search nhưng lỗi trước khi đánh dấu `processed_at`. Sau khi chạy lại, worker gửi cùng sự kiện. Làm sao tránh xử lý sai?

**Đáp án:** Thiết kế phép cập nhật **idempotent** và kiểm tra phiên bản nguồn; cùng version ghi lại không đổi kết quả, version cũ không được ghi đè version mới. Có cơ chế retry và kiểm tra trạng thái lưu.

### Bài 5 — Cache invalidation chưa đủ

Ứng dụng đã xóa cache sau khi đổi giá, nhưng người dùng vẫn nhận lại giá cũ. Hãy nêu một nguyên nhân hợp lý.

**Đáp án:** Một luồng đọc cũ có thể đã cache miss và đọc version 4 trước thời điểm cập nhật; sau khi luồng ghi đã xóa cache, luồng đọc mới ghi version 4 trở lại. Cần cách chống ghi cache lùi phiên bản hoặc giới hạn thời gian stale.

### Bài 6 — Lỗi search engine

Search engine ngừng hoạt động nhưng database vẫn khỏe. Có nên để khách tiếp tục thanh toán các sản phẩm họ đã có trong giỏ hàng?

**Gợi ý:** Có thể tiếp tục **nếu** luồng giỏ hàng/đặt hàng không phụ thuộc search và mọi kiểm tra giá, tồn, giao dịch vẫn được thực hiện an toàn trên nguồn chính. Chức năng tìm theo từ khóa được xử lý lỗi/giảm cấp riêng.

### Bài 7 — Phân quyền khi cache

Hai doanh nghiệp dùng cùng ứng dụng. Bản ghi giá của doanh nghiệp A bị cache theo khóa chỉ gồm `P042`, rồi doanh nghiệp B truy cập ID đó. Nguy cơ là gì?

**Đáp án:** Nguy cơ rò rỉ dữ liệu xuyên tenant. Khóa cache và bước kiểm soát quyền phải phân biệt tenant và ngữ cảnh truy cập; không dùng cache làm đường vòng bỏ qua phân quyền.

## 15. Tổng kết và thuật ngữ cần nhớ

| Thuật ngữ | Nghĩa ngắn |
|---|---|
| **Source of truth** | Nơi có thẩm quyền đối với một loại dữ liệu hoặc quyết định nghiệp vụ |
| **Cache hit/miss** | Tìm thấy/không tìm thấy bản ghi phù hợp trong cache |
| **TTL** | Thời hạn tồn tại theo cơ chế hết hạn của cache |
| **Invalidation** | Vô hiệu hóa bản sao sau khi nguồn thay đổi |
| **Cache stampede** | Nhiều request cùng miss và dồn tải vào nguồn |
| **Inverted index** | Ánh xạ token → các tài liệu chứa token, nền tảng của nhiều hệ tìm kiếm toàn văn |
| **Relevance** | Mức độ tài liệu phù hợp với truy vấn và thứ tự xếp hạng |
| **Eventual consistency** | Bản sao có thể trễ và sẽ hội tụ nếu đồng bộ xử lý thành công |
| **Transactional outbox** | Ghi thay đổi nghiệp vụ và sự kiện chờ phát trong cùng transaction DB |
| **Idempotency** | Xử lý cùng thao tác/sự kiện lặp lại mà không tạo kết quả phụ sai |
| **Index freshness lag** | Độ trễ từ cập nhật nguồn tới khi thay đổi có thể được tìm thấy trong chỉ mục |

**Điều cốt lõi:** Database chịu trách nhiệm cho **sự thật và các bất biến nghiệp vụ**; cache phục vụ **đọc lặp với chi phí thấp**; search engine phục vụ **tìm theo nội dung và xếp hạng**. Khi kết hợp cả ba, phải thiết kế nhất quán cho cả **luồng đọc, luồng ghi, đồng bộ bản sao, xử lý lỗi và phân quyền**. Quyết định thêm cache hoặc search engine nên bắt đầu từ loại truy vấn, yêu cầu độ mới và số đo thực tế, không đơn thuần từ quy mô dữ liệu hay tên công nghệ.
