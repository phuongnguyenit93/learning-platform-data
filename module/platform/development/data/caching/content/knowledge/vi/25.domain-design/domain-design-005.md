# Cache kết quả tính toán nặng có đầu vào xác định

> **Chương:** Thiết kế nghiệp vụ  
> **Module:** DATA_CACHING

Một dịch vụ tính báo giá cấu hình sản phẩm phải đánh giá hàng nghìn quy tắc giá, kiểm tra tổ hợp linh kiện và tối ưu phương án đóng gói. Mỗi phép tính có thể tốn hàng trăm mili giây CPU. Khi nhiều người dùng yêu cầu **cùng cấu hình, cùng bộ quy tắc và cùng cách làm tròn**, kết quả về mặt nghiệp vụ không đổi: tính đi tính lại chỉ tiêu thụ CPU và làm tăng độ trễ. Đây là ứng viên tốt cho **cache kết quả tính toán nặng có đầu vào xác định**.

Nhưng nếu người lập trình lấy cache key chỉ từ `productId`, trong khi kết quả còn phụ thuộc **tenant, số lượng, currency, bảng giá, chính sách giảm giá, phiên bản thuật toán và thời điểm hiệu lực**, thì hệ thống có thể nhanh hơn nhưng **trả báo giá sai**. Nguy cơ này khác với một cache record thông thường: ở đây điều cần lưu không chỉ là một đối tượng, mà còn là **bằng chứng rằng cùng một lời gọi thực sự có thể tái sử dụng cùng kết quả**.

Bài học thuộc module **DATA_CACHING**: học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; áp dụng **Caffeine, Redis và Spring Cache** rồi đo hiệu quả vận hành. Trong chương **Thiết kế nghiệp vụ**, ta đi từ điều kiện *determinism* đến cấu trúc cache key, phiên bản dữ liệu đầu vào, cách tích hợp Java/Spring, mô hình kinh tế, race và bộ kiểm thử chứng minh **không tái sử dụng kết quả của một bài toán khác**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết phép tính **xác định (deterministic)**, tính thuần (*pure function*) và những **phụ thuộc ẩn** khiến cùng tham số bề ngoài trả kết quả khác.
2. Xác định ranh giới giữa **tải/chuẩn bị snapshot dữ liệu** và **tính toán nặng từ snapshot đã cố định**.
3. Thiết kế cache key đủ **tenant, đầu vào chuẩn hóa, phiên bản thuật toán và fingerprint quy tắc/nguồn**.
4. Chọn cách canonicalize danh sách, tập hợp, số tiền, múi giờ, Unicode và JSON mà không làm thay đổi ngữ nghĩa nghiệp vụ.
5. Dùng Caffeine, Redis và Spring Cache để tái sử dụng kết quả mà không vô tình cache theo tham số thiếu hoặc bypass proxy.
6. Phân biệt **cache bất biến theo phiên bản** với **cache theo TTL và invalidation**, hiểu khi nào cần cả hai.
7. Tránh stampede và kết quả cũ ghi đè kết quả mới khi nhiều request cùng tính; xử lý timeout, retry và lỗi nhất quán.
8. Ước lượng lợi ích từ hit probability, chi phí tính toán, kích thước result và chi phí lưu/truy xuất cache.
9. Kiểm thử determinism, key collision, tenant isolation, thay đổi rule set, rounding, concurrency và triển khai nhiều JVM.

## 2. Bản chất: memoization của một phép tính nghiệp vụ

Xét hàm:

\[
y=f(x,c,v)
\]

Trong đó:

- \(x\): **toàn bộ đầu vào có ý nghĩa**, ví dụ các hạng mục và số lượng của cấu hình.
- \(c\): **ngữ cảnh đã cố định**, ví dụ currency, tenant, bảng giá, rule set hoặc dữ liệu tham chiếu.
- \(v\): **phiên bản thuật toán/schema**, quyết định cách tính và biểu diễn kết quả.
- \(y\): kết quả tính toán.

Phép tính đủ xác định để tái sử dụng nếu, trong phạm vi hợp đồng:

\[
(x_1,c_1,v_1)=(x_2,c_2,v_2)
\quad\Rightarrow\quad
f(x_1,c_1,v_1)=f(x_2,c_2,v_2)
\]

Khi đó có thể lưu:

~~~text
cacheKey = canonical(x, c, v)
cacheValue = f(x, c, v)
~~~

Lần sau gặp **cùng bài toán**, hệ thống lấy kết quả đã tính thay vì chạy lại phần tốn CPU. Ý tưởng này thường được gọi là *memoization*; khi dùng Redis, Caffeine, eviction, TTL và nhiều tiến trình, nó trở thành một thiết kế cache có yêu cầu vận hành riêng.

### Deterministic khác pure function

**Pure function** không tạo side effect và cho cùng output với cùng input. **Deterministic** nhấn mạnh tính lặp lại của kết quả; một hàm có thể deterministic trên dữ liệu bất biến nhưng vẫn ghi log/metrics. Để dùng cache an toàn, cần đặc biệt chú ý:

1. **Result có xác định không?** Hai lần gọi với input đầy đủ có cùng output theo hợp đồng?
2. **Có side effect bắt buộc mỗi lần không?** Nếu phương thức trừ tồn kho, gửi email, thu tiền hoặc audit mỗi lượt request, cache hit sẽ bỏ qua thân method và có thể làm sai nghiệp vụ.

**Chỉ cache phần tính toán**, không cache cả thao tác có side effect phải thực hiện riêng cho mỗi yêu cầu.

## 3. “Đầu vào xác định” không chỉ là tham số Java

Hai lời gọi này có thể trông giống nhau:

~~~java
PriceQuote quote(String productCode, int quantity);
~~~

Nhưng implementation lại đọc:

~~~text
database.product.price
database.discount_rules
current tenant in SecurityContext
currency exchange rate
current time
feature flag
algorithm version
rounding configuration
~~~

Nếu một trong những giá trị đó thay đổi, kết quả có thể khác. Hàm chỉ *trông giống* `quote(productCode, quantity)`; thực chất:

~~~text
quote(
    tenant, product, quantity,
    priceSnapshot, discountRuleSnapshot,
    fxRateSnapshot, effectiveTime,
    featureConfig, engineVersion, roundingPolicy
)
~~~

### Phụ thuộc ẩn là nguồn lỗi thường gặp

| Phụ thuộc ẩn | Vì sao làm kết quả thay đổi? | Cách đưa vào hợp đồng cache |
| --- | --- | --- |
| `Clock.now()` | Quy tắc áp theo ngày/giờ khác | Truyền thời điểm nghiệp vụ hoặc effective period |
| Random number generator | Sampling/tie-break khác | Seed cố định, thuật toán/phiên bản hoặc không cache |
| Bảng giá hiện hành | Giá có thể đổi sau commit | Snapshot ID/version hoặc fingerprint nội dung |
| Discount/tax rules | Thay công thức/bậc thuế | Rule set version và hiệu lực |
| Tenant/market | Quy tắc riêng vùng/khách | Tenant/market trong key hoặc snapshot identity |
| Currency/rounding | Chuyển đổi/làm tròn khác | Currency, scale, rounding mode, FX snapshot |
| Locale/timezone | Format/ranh giới ngày có thể khác | Chỉ đưa vào key nếu ảnh hưởng output |
| Feature flag | Engine rẽ nhánh khác | Experiment/flag configuration version |
| Dữ liệu từ DB replica | Snapshot có thể trễ | Source version/watermark đáng tin |
| Service bên ngoài | Response có thể thay đổi | Materialize và version hóa response hoặc không cache |
| Phần mềm/solver | Thay implementation, thuật toán hoặc bug fix | Engine version và result schema version |

Không cố nhồi tất cả vào một key thủ công từ những giá trị **không đo được**. Thiết kế tốt thường tách bước đọc dữ liệu nguồn khỏi bước tính:

~~~mermaid
flowchart LR
    R[Request] --> V[Validate tenant, permission, input]
    V --> S[Load consistent immutable snapshots]
    S --> N[Normalize inputs + dependency versions]
    N --> K[Derive deterministic cache key]
    K --> C{Cache lookup}
    C -->|Hit hợp lệ| O[Result]
    C -->|Miss| F[Pure expensive computation]
    F --> P[Cache publish]
    P --> O
~~~

**Bước `Load consistent immutable snapshots` có thể vẫn phải đọc nguồn mỗi lần** nếu chưa có version token đủ tin cậy; cache phép tính không có nghĩa bỏ qua mọi source consistency check.

## 4. Khi nào một phép tính là ứng viên tốt?

Một ứng viên có ích thường hội đủ:

- **Tốn kém**: CPU, DB aggregation, rule evaluation, rendering hoặc I/O đến hệ thống tính toán chuyên dụng.
- **Lặp lại đáng kể**: cùng input xuất hiện nhiều lần trong khoảng thời gian cache có thể tái sử dụng.
- **Kết quả đủ xác định**: thay đổi input liên quan làm key/version đổi.
- **Kết quả có kích thước hợp lý**: không lớn đến mức lưu/deserialize tốn hơn tính lại.
- **Không có side effect bắt buộc bên trong phần cache**.
- **Có thể xác định ranh giới version/freshness**: immutable input thì có thể cache lâu; nguồn biến động thì có version/invalidation rõ.
- **Không vi phạm dữ liệu nhạy cảm/quyền** khi nhiều user dùng chung cache.

| Ví dụ | Cơ hội cache | Bẫy cần thiết kế |
| --- | --- | --- |
| Tối ưu đóng gói từ danh sách kiện/kích thước | Cao khi cấu hình lặp lại | Thứ tự đầu vào, seed, solver version |
| Chạy nhiều quy tắc báo giá đã chốt | Cao nếu rule snapshot cố định | Tenant, currency, rounding, bảng giá version |
| Chuyển đổi tài liệu từ source bytes bất biến | Cao nếu file/hash và renderer version cố định | Font/template/version, user permissions |
| Báo cáo tổng hợp từ snapshot dữ liệu cố định | Cao nếu snapshot ID đáng tin | Query membership, isolation level, số liệu mới |
| ML inference ở mode deterministic | Có thể, theo input/model/version | Preprocessing, model weights, nondeterministic hardware |
| Thu tiền hoặc trừ số lượng tồn kho | **Không cache cả thao tác** | Side effects phải chạy mỗi lượt hợp lệ |
| Đọc giá thị trường thời gian thực | Chỉ nếu có quote snapshot/version/TTL | Feed thay đổi liên tục, value chưa xác minh |

Một phép tính **rất đắt nhưng mỗi input chỉ xuất hiện một lần** có thể là ứng viên cache kém. Ngược lại, phép tính chỉ 5 ms nhưng có hàng triệu lượt lặp và result nhỏ có thể đem lại lợi ích lớn.

## 5. Ranh giới nghiệp vụ: tính trước, áp dụng sau

Ví dụ một lệnh tạo đơn:

~~~text
POST /orders
    1. Authenticate/authorize request.
    2. Verify latest price, stock, business rules.
    3. Compute deterministic price breakdown from fixed snapshot.
    4. Validate order acceptance / current stock.
    5. Persist order, reserve stock, charge payment.
~~~

Chỉ bước 3 có thể dùng cache như **pure computation**. Bước 1, 2, 4, 5 vẫn phải thực hiện theo transaction/authorization contract. **Báo giá để xem** có thể chấp nhận snapshot cũ được gắn version, nhưng **giá chốt đơn** phải kiểm tra lại source/rules/stock theo quy định.

### Phân tách service

~~~text
QuotePreparationService:
    authorize -> load source snapshot -> normalize -> build key

CachedQuoteCalculator:
    find result by key -> expensive deterministic engine

OrderCommandService:
    verify quote/current invariants -> commit side effects
~~~

Phân tách tránh lỗi Spring `@Cacheable` hit làm **bỏ qua code có side effects hoặc kiểm quyền nằm trong thân method được cache**.

## 6. Ví dụ xuyên suốt: tính báo giá theo bộ quy tắc đã chốt

Giả sử bộ quy tắc định giá có hàng nghìn phép so điều kiện, phân bổ giảm giá và kiểm tra cấu hình tương thích. Một lần tính hoàn chỉnh mất khoảng 180 ms CPU trong thử nghiệm giả định. Input:

~~~json
{
  "tenantId": "acme",
  "currency": "VND",
  "items": [
    {"sku": "KEY-01", "quantity": 2, "unitPrice": "149000"},
    {"sku": "CASE-05", "quantity": 1, "unitPrice": "390000"}
  ],
  "rulesRevision": "price-rules-2026-12-05-v3",
  "fxSnapshotId": "fx-2026-12-05-am",
  "roundingPolicy": "HALF_EVEN_SCALE_0",
  "engineVersion": "quote-engine-7",
  "resultSchema": "quote-result-v2"
}
~~~

Tại sao nhiều trường?

- `tenantId`: tenant khác có thể có điều khoản giá/khuyến mại khác.
- `currency` và `fxSnapshotId`: tránh trộn quy đổi giữa ngày hay loại tiền.
- `items`: giá trị, số lượng, SKU/thuộc tính ảnh hưởng phép tính.
- `rulesRevision`: hợp đồng định giá được chốt theo **revision thực sự của snapshot**.
- `roundingPolicy`: kết quả tiền phụ thuộc vị trí và quy tắc làm tròn.
- `engineVersion`: thuật toán thay đổi không được dùng result cũ.
- `resultSchema`: consumer mới không deserialize/hiểu sai output cũ.

### Revision phải bất biến

Một chuỗi `rulesRevision` chỉ đáng tin nếu nó **định danh một bộ quy tắc không còn bị sửa nội dung**. Nếu admin chỉnh rule row nhưng giữ nguyên revision, key không đổi mà kết quả khác. Cần revision bất biến được sinh sau commit, content fingerprint hoặc cơ chế quản lý phiên bản nguồn được xác minh.

## 7. Đầu vào có thứ tự hay không? Quyết định trước khi canonicalize

Giả sử engine tính tổng theo **tập mặt hàng**, thứ tự items không ảnh hưởng output:

~~~text
A = [KEY-01 × 2, CASE-05 × 1]
B = [CASE-05 × 1, KEY-01 × 2]
~~~

Khi đó A/B có thể dùng **cùng cache key** nếu engine thật sự không phân biệt thứ tự. Có thể sort theo tuple `(SKU, price, options)` sau khi xác minh semantics.

Nhưng nếu engine áp khuyến mại “mặt hàng đầu tiên được giảm”, hoặc thuật toán phân bổ chiết khấu phụ thuộc thứ tự, **sort làm đổi bài toán**. Khi đó A/B không được canonicalize thành cùng key, trừ khi business rule đã định nghĩa order-independent.

| Kiểu đầu vào | Cách canonicalize có thể phù hợp | Bẫy |
| --- | --- | --- |
| Set tags/flags không thứ tự | Sort + dedupe theo semantics set | Dedupe sai nếu duplicate có nghĩa |
| Multiset hạng mục | Sort nhưng giữ số lần/quantity | Gộp hai dòng có rule per-line sẽ sai |
| Sequence bước xử lý | Giữ nguyên thứ tự | Sort làm đổi kết quả |
| Map thuộc tính | Sort keys, encode value có kiểu | Trộn number `1` và string `"1"` |
| Decimal/amount | Canonical scale theo nghiệp vụ | `1.00` và `1` có thể khác nếu scale mang nghĩa |
| Text | Unicode normalization nếu được quy định | Lowercase sai với ID phân biệt hoa thường |
| Time | Instant/zone/effective period rõ | Ngày địa phương phụ thuộc timezone |

**Canonicalization là quyết định domain**, không chỉ “sort JSON để tối ưu cache”.

## 8. Money, số thực và rounding: determinism phải được định nghĩa

Với tiền, ưu tiên kiểu thập phân `BigDecimal` cùng currency, scale/rounding policy. Đừng dùng `double` cho tiền rồi ghép `Double.toString` thành key nếu yêu cầu kết quả chính xác.

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal total = a.add(b); // 0.30
~~~

Các phép toán floating-point có thể khác theo thứ tự cộng, kết hợp, thư viện/vectorization hoặc phần cứng. Nếu cần bitwise reproducibility, định nghĩa lại phép tính và môi trường thực thi; không chỉ hash input giống nhau rồi cho rằng output luôn giống tuyệt đối.

### Khi nào 1.0 và 1.00 là cùng một input?

- Domain chỉ quan tâm **giá trị số**: có thể dùng `stripTrailingZeros()` rồi serialize theo quy ước ổn định.
- Domain dùng scale/precision trong logic hoặc representation: **không** gộp tùy tiện.
- Quy định khi nào rounding: từng dòng, từng nhóm hay sau tổng, với decimal scale cụ thể.
- `HALF_EVEN` và `HALF_UP` có thể khác ở midpoint, vì vậy là hai chính sách tính khác.
- `BigDecimal.equals` xét cả scale còn `compareTo` so sánh giá trị số; canonicalizer phải chọn theo domain contract.

### Không “chuẩn hóa” mất thông tin

Giả sử engine phân biệt `1.00 kg` và `1.00 unit`, canonicalize chỉ lấy `1.00` là sai. Unit, currency, tax regime và calendar context đều có thể là thành phần quan trọng của phép tính.

## 9. Thời gian, ngẫu nhiên và external data

### Thời điểm hiện tại

~~~java
BigDecimal calculate(List<Item> items) {
    if (LocalDate.now().getDayOfWeek() == DayOfWeek.FRIDAY) {
        // Friday discount...
    }
    ...
}
~~~

Hàm này **không xác định chỉ theo items**. Thay bằng đầu vào tường minh:

~~~java
PriceQuote calculate(
        List<Item> items,
        LocalDate businessDate,
        String marketZoneId,
        RulesSnapshot rules);
~~~

Nếu cả ngày được quy về một bucket, phải xác định **timezone và ranh giới hiệu lực**. Không nên bucket theo UTC ngày khi khuyến mại bắt đầu lúc 00:00 ở múi giờ từng thị trường.

### Randomness

Nếu thuật toán heuristic dùng random tie-break, có thể truyền `seed` và algorithmVersion để tái lập, nhưng chỉ khi phép tính thực sự deterministic với seed và môi trường thực thi. Nếu random phải có **entropy mới mỗi request** vì security/lottery, không cache kết quả từ seed dùng lại.

### External API

Một lời gọi tỷ giá hoặc phí vận chuyển bên ngoài có thể thay đổi giữa hai request. Hãy **materialize response thành versioned snapshot** trước khi vào pure compute, hoặc chỉ cache theo thời hạn/contract của provider nếu snapshot không có version. Đừng tuyên bố phép tính là deterministic khi còn gọi service bên ngoài ngẫu nhiên trong thân calculator.

## 10. Phụ thuộc dữ liệu: snapshot nào đủ?

Ví dụ báo giá phụ thuộc các nguồn:

~~~text
Product prices revision 241.
Discount rules revision 17.
Tax table revision 35.
Exchange-rate snapshot FX-09.
Engine version 7.
~~~

Một **dependency fingerprint** có thể được tạo từ các revision đó:

~~~text
deps = price:241|discount:17|tax:35|fx:FX-09|engine:7
~~~

Nhưng fingerprint chỉ đúng nếu các revision được lấy từ **một snapshot/transaction hợp lệ** theo business contract. Đọc price revision 241 ở replica A, rule revision 17 ở replica B và value cũ ở DB C có thể tạo một tổ hợp **chưa từng tồn tại nhất quán**.

### Những cách đóng băng dependency

1. **Versioned immutable reference tables:** mỗi revision là một snapshot không sửa tại chỗ; commit tạo revision mới.
2. **Transaction/snapshot isolation:** lấy những dữ liệu cần tính trong một nguồn snapshot phù hợp, đồng thời mang source watermark.
3. **Content fingerprint:** hash canonical nội dung thực dùng để tính, không chỉ tên revision.
4. **Configuration release ID:** một deployment/rule bundle ID ánh xạ bất biến tới tập rules.
5. **CDC/outbox generation:** dùng event sau commit để tăng generation của tập dẫn xuất, nếu có consistency path đáng tin.

Nếu input tham chiếu một **query tổng hợp**, chỉ ghi version của các record **đã có trong kết quả** chưa đủ: INSERT/DELETE có thể làm đổi membership mà không đổi version của những record còn nằm trong list. Cần query/snapshot generation, index watermark hoặc dependency tracking phù hợp.

## 11. Cache key phải biểu diễn toàn bộ bài toán

Một định dạng có cấu trúc:

~~~text
calc:{service}:{namespace-version}:{tenant}:{engine-version}:{rules-fingerprint}:{input-digest}
~~~

Ví dụ:

~~~text
calc:quote:v3:acme:e7:rules-a91b2c:sha256-7d3e...
~~~

Đừng lấy ví dụ này làm chuẩn bắt buộc: tên key có thể cần hash/HMAC thay vì đưa tenant/plaintext thông tin nghiệp vụ trực tiếp vào Redis. Quan trọng là **namespace/version/type tags và input identity không nhập nhằng**.

### Các nguyên tắc key correctness

- **Đủ input:** mọi trường có ảnh hưởng result phải hiện diện trực tiếp hoặc qua snapshot identity có thẩm quyền.
- **Ổn định:** input tương đương theo domain cho cùng key, không phụ thuộc thứ tự JSON/object hash table ngẫu nhiên.
- **Phân biệt:** hai input khác semantics phải không trùng key.
- **Versioned:** đổi engine, rule set, serializer/result schema phải đổi key hoặc có đường invalidate.
- **Có giới hạn kích thước:** không nhét nhiều MB raw input vào Redis key; dùng digest từ canonical bytes.
- **Có phạm vi quyền/tenant:** key chung chỉ khi result thực sự chia sẻ được qua users/tenants và kiểm quyền bên ngoài cache luôn đúng.
- **Không lộ bí mật:** Redis key có thể xuất hiện trong logs/metrics/diagnostics.

Một lỗi nổi tiếng:

~~~text
key = tenant + ":" + a + ":" + b
tenant=acme, a=x:y, b=z   -> acme:x:y:z
tenant=acme, a=x, b=y:z   -> acme:x:y:z
~~~

Không dùng string nối ngây thơ nếu giá trị có dấu phân cách. Dùng encoding độ dài/tags, escaping có thể chứng minh, hoặc serializer canonical rồi hash. **Hash không sửa lỗi nếu các canonical bytes ban đầu đã nhập nhằng.**

## 12. Canonical bytes trước, SHA-256 sau

Để chuyển cấu trúc input lớn thành cache key gọn:

1. **Validate** mọi field theo schema và domain constraints.
2. **Normalize** những khác biệt không có ý nghĩa nghiệp vụ, ví dụ thứ tự của một multiset thực sự order-independent.
3. **Encode có cấu trúc, rõ kiểu và độ dài** theo canonical protocol có version.
4. **Hash** các bytes bằng SHA-256, sử dụng namespace/revision riêng.

~~~text
Input raw -> validate -> normalize -> canonical bytes
          -> SHA-256 -> calc:quote:v3:...
~~~

Đừng hash JSON chưa chuẩn hóa khi property order, decimal formatting, map iteration, Unicode normalization hoặc list order có thể khác giữa các process. Cũng đừng nối nhiều giá trị raw bằng dấu `:` khi chúng có thể chứa `:`.

### Ví dụ canonical encoding bằng Java

~~~java
record ItemInput(String sku, int quantity, BigDecimal unitPrice) { }

record QuoteInput(
    String tenantId,
    String currency,
    List<ItemInput> items,
    String rulesDigest,
    String fxSnapshotId,
    String roundingPolicy,
    String engineVersion,
    String resultSchema
) {
    QuoteInput {
        items = List.copyOf(items);
    }
}
~~~

`rulesDigest` phải đến từ **snapshot quy tắc có thẩm quyền**, không nhận tùy tiện từ client. Nếu kết quả phụ thuộc config khác, thêm version/fingerprint vào input schema.

~~~java
final class QuoteCacheKey {
    static String from(QuoteInput input) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);

        field(out, "quote-key-v3"); // phiên bản canonical protocol
        field(out, input.tenantId());
        field(out, input.currency());
        field(out, input.rulesDigest());
        field(out, input.fxSnapshotId());
        field(out, input.roundingPolicy());
        field(out, input.engineVersion());
        field(out, input.resultSchema());

        List<ItemInput> items = new ArrayList<>(input.items());
        // Chỉ sort nếu nghiệp vụ xác nhận order-independent!
        items.sort(Comparator.comparing(ItemInput::sku)
            .thenComparing(i -> canonicalDecimal(i.unitPrice()))
            .thenComparingInt(ItemInput::quantity));
        out.writeInt(items.size());
        for (ItemInput i : items) {
            field(out, i.sku());
            out.writeInt(i.quantity());
            field(out, canonicalDecimal(i.unitPrice()));
        }
        out.flush();

        byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                .digest(bytes.toByteArray());
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
        return "calc:quote:v3:" + HexFormat.of().formatHex(digest);
    }

    static String canonicalDecimal(BigDecimal value) {
        return value.signum() == 0
            ? "0"
            : value.stripTrailingZeros().toPlainString();
    }

    private static void field(DataOutputStream out, String s)
            throws IOException {
        byte[] utf8 = s.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length); // chống nhập nhằng separator
        out.write(utf8);
    }
}
~~~

Code minh họa cho Java có `HexFormat`; bổ sung imports/validation trong dự án thật. Nó **không** là canonical protocol tổng quát cho mọi domain. Trước khi dùng production:

- Reject `null`, số lượng âm, input quá dài, quá nhiều items, duplicate rules không hợp lệ.
- Cố định version `quote-key-v3` và test Golden Vectors giữa các JVM/deploy.
- Chỉ sort nếu thứ tự không có ý nghĩa; nếu `lineId`/per-line discount quan trọng, encode cả `lineId`.
- `canonicalDecimal` bỏ scale có chủ đích; đổi nếu scale mang ý nghĩa.
- Giới hạn input bytes/CPU; không hash JSON khổng lồ trên request/event-loop thread thiếu guard.
- Java record và `List.copyOf` không deep-copy mutable nested fields; giữ snapshot thực sự immutable.

### Hash collision và an toàn thông tin

SHA-256 có xác suất collision thực tế rất nhỏ cho mục đích key thông thường, nhưng **hash không phải mã hóa**. Với input có entropy thấp và nhạy cảm, người có quyền xem Redis keys có thể đoán trước digest. Khi cần che quan hệ giữa input và digest, dùng **HMAC-SHA-256 với secret được bảo vệ**, namespace và ACL; không coi HMAC thay thế authorization/encryption của cached value. Quay vòng HMAC key cần kế hoạch namespace migration.

## 13. Key từ revision và key từ fingerprint

**Versioned key:**

~~~text
calc:quote:rules-v17:engine-v7:tenant-acme:input-hash
~~~

Nếu `rules-v17` là revision **bất biến, đáng tin**, sửa quy tắc phải tạo revision mới. Key cũ có thể để TTL/eviction dọn mà không cần xóa ngay toàn bộ namespace.

**Content-addressed key:**

~~~text
calc:quote:sha256(canonical(input + immutable-rules + engine-version))
~~~

Nếu snapshot lớn, có thể hash nội dung **một lần lúc tạo snapshot** rồi dùng digest đó trong mỗi key. Nhưng không được giả định ID phản ánh snapshot nếu nguồn có thể overwrite dữ liệu dưới cùng ID.

| Khía cạnh | Revision/version key | Content-addressed key |
| --- | --- | --- |
| Chi phí tạo key | Nhẹ nếu đã có revision | Hash canonical bytes hoặc dùng content fingerprint đã tính |
| Khi đổi rules | Bump revision sau commit | Digest đổi khi nội dung đổi |
| Correctness | Phụ thuộc quản trị revision | Phụ thuộc canonicalizer và content identity |
| Debug | Dễ đọc revision | Digest khó đọc, cần trace có kiểm soát |
| Cleanup | TTL/capacity/namespace retirement | TTL/capacity/retention tương tự |
| Tenant isolation | Phải thiết kế rõ | Vẫn phải thiết kế rõ |

Có thể kết hợp hai kiểu: `calc:quote:e7:rules-v17:sha256-input`. **Key versioning giảm nhu cầu invalidation**, nhưng không chứng minh quy tắc hiện hành khi request đòi current revision.

## 14. Result schema và thay đổi thuật toán

Một bug fix có thể thay output dù input và rules không đổi:

~~~text
Engine v7: discount được làm tròn trước tax.
Engine v8: sửa để tính tax rồi mới round discount.
~~~

Nếu key không chứa `engineVersion`, kết quả v7 có thể tiếp tục được trả sau deploy v8. Nếu DTO serializer đổi nhưng key vẫn cũ, service mới có thể deserialize sai, thiếu field hoặc đọc nhầm ngữ nghĩa.

### Những version cần phân biệt

- **Engine semantics version:** bump khi sửa logic ảnh hưởng kết quả.
- **Rule bundle version:** bump khi rules/data references ảnh hưởng phép tính đổi.
- **Canonical key format version:** bump khi thay normalize/encoding.
- **Result schema version:** bump khi thay representation/serialization không tương thích.
- **Experiment/config version:** bump nếu feature flag làm rẽ nhánh logic khác.

Không nhất thiết bump tất cả khi chỉ refactor không đổi behavior; nhưng khi khó chứng minh tương đương, **namespace mới** an toàn hơn dùng nhầm cache cũ.

### Rolling deployment

App A chạy engine v7, App B chạy v8, cả hai cùng dùng Redis. Nếu cache key và result schema được version hóa, một result của A không bị B hiểu sai. Đổi lại, hai namespace có thể cùng tồn tại, tăng memory/CPU warm-up; cần theo dõi cleanup, rollback và Redis capacity.

## 15. Bất biến của result và aliasing trong JVM

Một Caffeine cache hit có thể trả **cùng object reference**:

~~~java
List<QuoteLine> cached = caffeine.getIfPresent(key);
cached.clear(); // Sửa object thuộc cache nếu đó là mutable list!
~~~

Request tiếp theo có thể thấy kết quả rỗng dù key không đổi. Đây là phá vỡ memoization ngay cả khi compute pure.

- Dùng immutable DTO/records, collections `List.copyOf(...)` và deep-immutable nested fields.
- Không trả mutable internal accumulator/array của engine trực tiếp cho caller.
- Cần defensive copy hoặc serialized immutable bytes nếu legacy APIs bắt buộc mutable DTO.
- Đặt `resultSchema`/checksum khi deserialize Redis nếu correctness quan trọng.
- Với dữ liệu tính nhạy cảm, mã hóa/ACL phù hợp; hash key không che payload.

**Domain equality khác byte equality:** hai JSON objects cùng ngữ nghĩa có thể serialize khác thứ tự trường/decimal format. Nếu cached result dùng làm HTTP strong ETag, còn phải xác minh representation serialization ổn định.

## 16. Cache-aside dành cho phép tính nặng

~~~mermaid
sequenceDiagram
    participant U as Caller
    participant P as QuotePreparationService
    participant C as Cache adapter
    participant R as Redis L2
    participant F as Deterministic quote engine
    participant DB as Authoritative rule store
    U->>P: Request + authenticated tenant
    P->>DB: Load/verify immutable rule snapshot
    DB-->>P: rules revision + values
    P->>P: Validate + normalize + derive key
    P->>C: Get result(key)
    C->>R: Read if L1 MISS
    alt Cache HIT và version hợp lệ
        R-->>C: Quote result
        C-->>U: Result
    else Cache MISS
        P->>F: Calculate(snapshot, normalized input)
        F-->>P: Immutable result
        P->>C: Publish result if still valid
        C->>R: Store with TTL/capacity policy
        C-->>U: Result
    end
~~~

Vấn đề chi phí: **đọc full rule snapshot từ DB trước mỗi cache hit** có thể triệt tiêu lợi ích. Một thiết kế tinh chỉnh:

1. Xác minh **cheap authoritative revision token** trước.
2. Tạo input key từ revision và normalized request; lookup cache.
3. Chỉ tải full immutable rules bundle khi miss.
4. Gắn snapshot ID vào tính toán và value; trước publish kiểm tra validity contract.
5. Nếu caller yêu cầu current revision, không trả bản thuộc revision khác chỉ vì cache hit.

Cheap token phải phản ánh nguồn đã commit đủ mới, không được tin một node replica còn trễ và tự khẳng định “đây là revision hiện tại”.

## 17. Java: pure engine và orchestration là hai trách nhiệm

Mô hình tổng quát:

~~~java
record RulesSnapshot(
    String revision,
    String contentDigest,
    List<DiscountRule> rules
) {
    RulesSnapshot {
        rules = List.copyOf(rules);
    }
}

record PreparedQuote(
    QuoteInput canonicalInput,
    RulesSnapshot rules,
    String cacheKey
) { }

record QuoteResult(
    String currency,
    BigDecimal total,
    List<QuoteLine> lines,
    String engineVersion,
    String rulesDigest
) {
    QuoteResult {
        lines = List.copyOf(lines);
    }
}
~~~

`DiscountRule`, `QuoteLine` và calculator implementation là domain types giả định; mục tiêu là thấy **snapshot và version là input tường minh**.

~~~java
final class QuoteEngine {
    QuoteResult calculate(PreparedQuote prepared) {
        QuoteInput request = prepared.canonicalInput();
        RulesSnapshot rules = prepared.rules();

        if (!rules.contentDigest().equals(request.rulesDigest())) {
            throw new IllegalArgumentException("Rule snapshot mismatch");
        }

        // Duyệt rules và tính tiền theo một rounding policy xác định.
        // Không gọi Clock.now(), repository, random không seed,
        // HTTP client hay thực hiện side effects tại đây.
        return runDeterministicRules(request, rules);
    }
}
~~~

Phương thức `runDeterministicRules` là placeholder cho engine thực. Khi triển khai thật, cần giới hạn input, validation của snapshot, rounding và xử lý overflow/CPU. **Không giả định engine hoàn toàn pure chỉ vì tên method là calculate**; có thể dùng static state, feature flags hoặc external lookups bị ẩn trong implementation.

### Orchestrator phải chạy ở mọi request

~~~java
@Service
class QuoteApplicationService {
    private final QuotePreparer preparer;
    private final CachedQuoteCalculator cachedCalculator;

    QuoteApplicationService(QuotePreparer preparer,
                            CachedQuoteCalculator cachedCalculator) {
        this.preparer = preparer;
        this.cachedCalculator = cachedCalculator;
    }

    QuoteResult preview(QuoteRequest request, AuthenticatedPrincipal user) {
        // Quyền và current rule revision phải được kiểm tra mỗi request
        // theo contract, dù cache hit.
        PreparedQuote prepared = preparer.prepareAuthorized(request, user);
        return cachedCalculator.calculate(prepared);
    }
}
~~~

Không cache toàn bộ `preview` nếu nó còn gọi kiểm quyền bắt buộc. Phần có cache đặt trong bean chuyên trách, còn `prepareAuthorized` là boundary quản lý metadata và quyền.

## 18. Caffeine L1: cache theo key, không theo object identity

Một adapter local:

~~~java
final class LocalQuoteCache {
    private final Cache<String, QuoteResult> l1 =
        Caffeine.newBuilder()
            .maximumWeight(128 * 1024 * 1024L)
            .weigher((String key, QuoteResult value) ->
                (int) Math.max(1L, Math.min((long) Integer.MAX_VALUE,
                    estimateBytes(key, value))))
            .expireAfterWrite(Duration.ofMinutes(20))
            .recordStats()
            .build();

    QuoteResult getOrCalculate(PreparedQuote prepared, QuoteEngine engine) {
        return l1.get(prepared.cacheKey(), ignored ->
            engine.calculate(prepared));
    }
}
~~~

`estimateBytes` là helper ứng dụng phải implement, chỉ **ước lượng trọng số**; Caffeine `weigher` nhận giá trị int và không tự đo JVM heap chính xác. Tùy workload cần tính key, object graph, metadata và giới hạn cache theo ngân sách RAM, không chỉ số entries.

### Điều kiện để `Cache.get(key, mappingFunction)` đúng

- Trong một Caffeine cache instance, concurrent callers cùng key có thể được gộp khi mapping function chạy; **không phải single-flight trên nhiều JVM**.
- Nếu `PreparedQuote` của hai callers có cùng key nhưng snapshots khác, bug nằm ở **key identity**; Caffeine sẽ trả chung output và che mất sự sai khác.
- Đặt `expireAfterWrite` không có nghĩa tính toán đã hết hạn nghiệp vụ sau cùng mốc; kiểm tra source version/deadline nếu contract yêu cầu.
- Mapping function phải **không giữ side effects bắt buộc**: cache hit có thể bỏ qua nó hoàn toàn.
- Lỗi compute không nên bị lưu như result hợp lệ; phân loại exception/timeout theo contract.

### Caffeine L1 không có nghĩa Redis L2 đã được dùng

Đoạn code `LocalQuoteCache` chỉ là **local cache**. Để có L2, adapter cần try L1 → Redis → compute/publish; một `CompositeCacheManager` của Spring không tự dựng read-through pipeline hai tầng.

## 19. Redis L2: chia sẻ kết quả giữa tiến trình

Với Redis, một key có thể chứa:

~~~json
{
  "cacheSchema": "quote-result-v2",
  "engineVersion": "quote-engine-7",
  "rulesDigest": "sha256:...",
  "computedAt": "2026-12-05T03:00:00Z",
  "hardDeadline": "2026-12-05T03:20:00Z",
  "value": {"currency": "VND", "total": "688000"}
}
~~~

Đây là **serialization do ứng dụng thiết kế**, Redis không tự cung cấp các field trên. Metadata cần được xác minh trước khi trả value. Nếu rulesDigest/engineVersion không khớp request, coi entry không hợp lệ và recompute đúng phiên bản; không lẳng lặng ép version.

### Lệnh Redis cơ bản

~~~redis
SET calc:quote:v3:7d3e... "{serialized-result}" EX 1200
GET calc:quote:v3:7d3e...
TTL calc:quote:v3:7d3e...
~~~

Key/value ở trên chỉ để minh họa. `EX 1200` là retention limit trong Redis; **không bảo đảm entry sống đủ 20 phút** nếu eviction/memory pressure hoặc xóa chủ động xảy ra. Kết quả đầu vào bất biến có thể vẫn đúng về mặt toán học sau TTL, nhưng TTL giúp giới hạn dung lượng và đổi namespace sau deploy.

### Race khi hai JVM cùng miss

~~~text
App A: Redis MISS key K -> compute K.
App B: Redis MISS key K -> compute K.
App A: SET K result.
App B: SET K result.
~~~

Nếu key thực sự đại diện cùng bài toán xác định, cả hai result phải **tương đương** (modulo representation được quy định) và việc compute trùng chủ yếu lãng phí CPU. Nếu A/B dùng hai nguồn rule khác nhau dưới cùng key, đây là **lỗi correctness**, không phải chỉ duplicate work.

Khi tránh ghi đè result đã tồn tại có thể dùng `SET key value NX EX ...`, nhưng `NX` đơn thuần **không khóa computation từ trước** và không biến Redis thành một distributed lock có fencing.

## 20. Spring Cache: chỉ annotate pure compute trên một bean proxy

Spring Cache giúp tách lookup/put khỏi thân method:

~~~java
@Service
class CachedQuoteCalculator {
    private final QuoteEngine engine;

    CachedQuoteCalculator(QuoteEngine engine) {
        this.engine = engine;
    }

    @Cacheable(
        cacheNames = "quoteResults",
        cacheManager = "redisCacheManager",
        key = "#p0.cacheKey()",
        sync = true
    )
    public QuoteResult calculate(PreparedQuote prepared) {
        return engine.calculate(prepared);
    }
}
~~~

`QuoteApplicationService` ở mục 17 **inject bean** `CachedQuoteCalculator`, nên lời gọi từ bean khác thường đi qua Spring AOP proxy khi `@EnableCaching` và CacheManager được cấu hình đúng.

### Ba giới hạn không được bỏ qua

1. **Self-invocation:** nếu trong cùng `CachedQuoteCalculator` có `this.calculate(prepared)`, lời gọi nội bộ **bỏ qua cache advice** trong proxy mode. Đổi từ JDK proxy sang CGLIB không tự chữa.
2. **Cache key không đáng tin:** `#p0.cacheKey()` đúng chỉ khi `PreparedQuote` được tạo bởi preparer tin cậy và key là fingerprint của **chính những dữ liệu engine dùng**. Không nhận `cacheKey` do client tùy ý gán.
3. **sync=true không phải distributed lock tổng quát:** Spring truyền ý định đồng bộ load cùng key cho provider có hỗ trợ; mức đồng bộ và thời điểm publish phải kiểm thử theo implementation. Không coi nó là exactly-once computation toàn Redis Cluster/mọi JVM.

### `@Cacheable` có thể bỏ qua bước gì?

Trên hit, thân `calculate` có thể không chạy, vì vậy **không đặt kiểm quyền, thu phí, gửi event hoặc cập nhật audit bắt buộc** trong thân ấy. Với `condition` và `unless`, cần lưu ý `sync=true` có giới hạn kết hợp các cache operations/conditions tùy API và phiên bản Spring; đừng chắp các annotation mà chưa kiểm thử.

### Key mặc định không phù hợp với bài toán?

Nếu dùng `@Cacheable("quoteResults")` mà không khai báo `key`, Spring có thể dùng chính `PreparedQuote` làm key khi method có một tham số. Equality/hashCode của record chứa list/snapshot có thể phù hợp hoặc không theo canonical business semantics; khi Redis serialize key, định dạng cũng khác giữa serializer. Dùng **cache key rõ ràng đã version hóa** và test JDK/Caffeine/Redis behavior thay vì dựa ngẫu nhiên vào object equality.

## 21. TTL trong cache kết quả xác định: đúng toán học khác đúng thời điểm

Hai câu hỏi thường bị trộn:

1. **Kết quả này còn đúng cho input/snapshot ban đầu không?** Nếu hàm deterministic, input bất biến và algorithm/version cố định thì có thể vẫn đúng rất lâu.
2. **Request mới có được phép dùng input/snapshot ban đầu không?** Nếu rule set hiện hành đã đổi, request đòi “theo chính sách mới nhất” **không được** chọn cache key cũ.

### Versioned immutable result

~~~text
K_old = hash(cart + rules-v17 + engine-v7)
K_new = hash(cart + rules-v18 + engine-v7)
~~~

Cache `K_old` có thể vẫn đúng cho bài toán lịch sử `rules-v17`. Nó không đáp ứng query mới yêu cầu `rules-v18`. TTL của `K_old` có thể được chọn theo **chi phí bộ nhớ/retention** thay vì để “đổi sang v18”; việc chọn đúng revision phải ở bước chuẩn bị request.

### Input chưa được version hóa đầy đủ

Nếu cache key chỉ có `cartHash` nhưng engine đọc “discount rules hiện hành”, hệ thống buộc phải dựa vào invalidation và TTL để tránh stale. Điều này rủi ro hơn: một event mất hoặc loader cũ hoàn tất muộn có thể làm result cũ tồn tại sau update. **Sửa cấu trúc dependency identity trước khi dùng TTL như biện pháp chữa cháy.**

### TTL không phải bảo đảm tồn tại

Redis có thể xóa key sớm do eviction; Caffeine có thể loại entry do size/weight pressure. Vì vậy TTL là **trần retention/freshness ở tầng tương ứng**, không phải bảo đảm giữ result trong N phút và không phải bảo đảm current business revision.

## 22. Invalidation và namespace theo phiên bản

Khi một bộ quy tắc được commit từ v17 sang v18:

~~~mermaid
flowchart TD
    A[Commit rules revision v18] --> B[Publish revision/version event]
    B --> C[Preparation service resolves current v18]
    C --> D[Derive key containing v18]
    D --> E{Cache v18 available?}
    E -->|Yes| F[Return result computed with v18]
    E -->|No| G[Compute v18 and cache under new key]
    A --> H[Old v17 entries remain for history until eviction/TTL]
~~~

Ưu điểm versioned keys:

- Không phải quét toàn bộ Redis keys để xóa theo một thay đổi quy tắc.
- Giảm race giữa writer và loader cũ: loader v17 có thể hoàn tất, nhưng **chỉ được publish dưới key v17**.
- Hỗ trợ báo giá lịch sử/reproducibility nếu nghiệp vụ cho phép.
- Dễ rollback engine/rules bằng cách chọn revision cụ thể.

### Nhưng “current revision” cũng có cache!

Nếu App A đã biết v18 mà App B vẫn giữ một local `currentRulesRevision=v17` vì Pub/Sub event bị mất, B vẫn có thể xây `K_old` cho request mới. Key versioned **không cứu được một bước resolve version bị stale**.

Chọn consistency cho revision token:

| Contract | Cách lấy revision |
| --- | --- |
| Eventual catalog/preview | Local revision cache có TTL/hard deadline, event fast path |
| Read-your-writes theo admin vừa sửa rules | Mang committed revision/minVersion, từ chối revision thấp |
| Giá chốt đơn theo rules hiện hành | Primary/nguồn authoritative, snapshot/version barrier phù hợp |
| Báo giá lịch sử | Revision được chỉ rõ và immutably retained |

Với outbox/CDC và distributed event relay, vẫn phải xử lý event gap/reconnect và duplicate. Không trông vào một Redis Pub/Sub message để chứng minh mọi JVM đang dùng current revision.

## 23. Invalidation theo dependency graph

Một phép tính có thể phụ thuộc nhiều bảng/nhóm:

~~~text
Quote result K
  ├─ Product price snapshot P-241
  ├─ Discount rules D-17
  ├─ Tax table T-35
  ├─ FX snapshot FX-09
  └─ Engine E-7
~~~

Nếu mọi dependency identity nằm trong key, một thay đổi ở P hoặc D sẽ tự tạo **key khác** khi preparer resolve revision mới. Nếu key **không** mang đủ identity, phải theo dõi những result keys phụ thuộc nguồn để invalidation có mục tiêu.

### Reverse dependency và kết quả tập hợp

Ví dụ caching báo cáo tổng hợp từ các hàng hiện có:

~~~text
Report cache K holds results for rows [1,2,3].
INSERT row 4 changes aggregate result.
~~~

Một reverse index chỉ biết K phụ thuộc rows 1/2/3 **không tự nhận ra** row 4 mới thêm cũng phải làm K stale. Cần fingerprint của **query definition + snapshot version/index watermark/group generation**, không chỉ danh sách row IDs đã đọc.

### Không để business key phụ thuộc tên Redis key một cách mù quáng

Domain event thường nói “giá sản phẩm 42 thay đổi tại revision 242”, chứ không nên nói “hãy xóa toàn bộ key có substring 42”. Một key có thể chứa `142`, tenant khác, schema khác. Dùng namespace/group mapping hoặc version identity tường minh; tránh `KEYS calc:*` và quét mass delete trên production.

## 24. L1 và L2: nên cache cái gì ở mỗi tầng?

Một cấu hình ví dụ:

| Tầng | Dữ liệu | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- | --- |
| Caffeine L1 | Hot `QuoteResult` nhỏ, immutable | Không network, latency thấp | Heap/GC từng JVM, không chia sẻ giữa pods |
| Redis L2 | Result chung được tính tốn CPU | Share giữa JVM/region gần | Serialization, network, Redis RAM, eviction |
| DB/object store | Immutable rules bundle/snapshot | Giữ nguồn và lịch sử version | Query/IO, consistency |
| Client/HTTP cache (nếu có) | Response public, không cá nhân | Giảm requests tới app | Browser/CDN TTL và quyền truy cập độc lập |

### Luồng hai tầng

~~~text
PreparedQuote versioned key K.
  -> Caffeine L1 get(K).
       HIT? Validate result/version -> return.
  -> Redis L2 get(K).
       HIT? Deserialize/validate -> promote immutable value to L1.
  -> Compute pure engine with exact prepared snapshot.
  -> Conditional publish Redis L2.
  -> Populate Caffeine L1.
  -> Return immutable result.
~~~

**L1 HIT không phát Redis GET**; vì vậy Redis hit rate thấp có thể đi cùng hệ thống hoạt động tốt nếu L1 đã hấp thụ request. Mặt khác, khi Redis L2 đã được invalidated nhưng L1 đang giữ key cũ, node có thể tiếp tục dùng key cũ nếu preparer chưa biết revision mới. Đo **revision resolution lag**, không chỉ hit rates.

### Vùng địa lý

Nếu hai regions có rule snapshots/market differences khác nhau, cần đảm bảo key phân biệt market/effective revision. Đồng bộ Redis replica trễ có thể ảnh hưởng visibility của cache writes, nhưng **cache miss chỉ làm tính lại** nếu pure inputs đã được materialized; không được để cache miss tự chuyển sang rule set sai.

## 25. Khi nào nên cache kết quả trung gian?

Một phép tính đắt có thể được mô tả thành DAG:

~~~mermaid
flowchart LR
    A[Input items] --> N[Normalize]
    R[Rules snapshot] --> E[Evaluate rule candidates]
    N --> E
    E --> O[Optimize combinations]
    O --> F[Format quote result]
~~~

Thay vì chỉ cache `F`, có thể cache `E` hoặc `O` khi:

- Nhiều requests chia sẻ tập ứng viên `E` nhưng khác output formatting/locale.
- Result trung gian nhỏ và computation stage rất đắt.
- Có thể tạo **stage-specific key** đủ version/dependencies.
- Cần xử lý nhiều output formats mà không tính lại toàn bộ solver.

Nhưng caching quá nhiều nodes làm tăng memory/cardinality, cần nhiều lần serialize, tăng complexity invalidation và có thể giữ **một stage stale** dù final key đúng.

### Key của stage không được bỏ dependencies

~~~text
candidateKey = H(normalizedItems, rulesRevision, evaluatorVersion)
optimizerKey = H(candidateDigest, constraints, optimizerVersion, seed)
renderKey    = H(optimizerDigest, locale, resultSchemaVersion)
~~~

Nếu `renderKey` chỉ chứa `locale` nhưng optimizer result thay đổi, cached render sẽ sai. Phải định nghĩa input của từng stage như một hợp đồng riêng.

### Chi phí tính toán không nhất thiết tập trung ở stage cuối

Đo latency/CPU theo stage; không tự cho rằng “chỉ cache final result” luôn là tối ưu. Việc tái sử dụng một stage expensive có thể đạt hit rate cao hơn khi final outputs có cardinality lớn.

## 26. Cache stampede: cùng một phép tính bị chạy N lần

Giả sử một key `K` chưa có trong Redis, 20 JVM cùng yêu cầu một bài toán solver tốn 300 ms. Mỗi JVM có thể cache miss và khởi động một computation độc lập:

~~~text
App A: L1 MISS -> Redis MISS -> compute K
App B: L1 MISS -> Redis MISS -> compute K
...
App T: L1 MISS -> Redis MISS -> compute K
~~~

Sau 300 ms, nhiều workers có thể ghi cùng result. Nếu input thật sự xác định và version/key đúng, outputs phải tương đương, nhưng CPU đã bị tiêu thụ gấp nhiều lần. Nếu mỗi compute chiếm một core trong 300 ms, một burst 20 requests có thể chiếm gần 6 core-seconds thay vì 0,3 core-second trong mô hình đơn giản.

### Single-flight ở một JVM

`Caffeine Cache.get(K, loader)` hoặc một in-flight `CompletableFuture` map phù hợp có thể gộp **những yêu cầu đồng thời cùng key trên một process**. Với Spring Cache `sync=true`, hành vi coalescing tùy provider/Cache implementation cần kiểm chứng; không gọi đây là bảo đảm phân tán.

### Phân tán giữa các JVM

Các hướng:

- **Chấp nhận duplicate compute** nếu tải vừa phải và correctness đã bảo đảm.
- Dùng **distributed lease/coordination** trên Redis, có timeout, owner, fencing và fallback.
- Dùng **work queue** có idempotent job identity nếu compute quá nặng/dài; client nhận job ID/poll result.
- Dùng **bounded concurrency + backpressure** để không chạy quá nhiều CPU-heavy jobs khi cache cold.

Không tự coi `SET NX PX` trên Redis là một giao thức distributed lock hoàn chỉnh. Một lock có thể hết lease khi holder vẫn chạy, dẫn tới compute trùng hoặc stale publish. Key correctness dựa trên snapshot/version vẫn cần duy trì.

## 27. Pseudocode: distributed coordination không thay thế fencing

Một ý tưởng đơn giản (chỉ minh họa, không phải production lock library):

~~~text
if cachedResult(K) exists:
    return cachedResult(K)

token = randomUniqueToken()
if SET lease(K) token NX PX 10000 succeeds:
    try:
        result = compute(K)
        verify snapshot/version publication eligibility
        publish result under K if safe
    finally:
        remove lease only if token still owns it (atomic compare-delete)
else:
    wait bounded/backoff for result(K)
    if timeout: fallback/error according to budget
~~~

Giới hạn:

1. Lease 10 giây có thể hết trước khi compute 12 giây; holder khác bắt đầu.
2. Nếu holder cũ ghi sau holder mới, cần **version/fencing** hoặc điều kiện write an toàn.
3. Token ownership chỉ tránh xóa nhầm lease; **không đủ** bảo vệ một DB/Redis side effect từ holder quá hạn.
4. Mất Redis connection/failover có thể gây trạng thái lock khó xác định, cần resilience contract.
5. Một key còn chờ load không nên tạo **unbounded waiter list** hoặc retry storm.
6. Nếu output là immutable deterministic value với đúng key, duplicate computation có thể chấp nhận được; đôi khi coordination phức tạp hơn lợi ích.

### Điều kiện publish version-safe

~~~text
Engine v7 tính từ rule snapshot v17 -> chỉ put vào K(...v17...).
Engine v8 tính từ rule snapshot v18 -> chỉ put vào K(...v18...).
~~~

Điều này ngăn output của v17 ghi đè entry v18 **nếu key mang đầy đủ revision**. Nếu cùng key mà hai computes cho outputs khác nhau, hãy ghi nhận **determinism violation** thay vì chỉ lấy “ai SET trước”.

## 28. Race giữa commit và kết quả tính nặng đang chạy

~~~mermaid
sequenceDiagram
    participant A as Calc App A
    participant S as Rules source
    participant W as Admin writer
    participant R as Redis
    A->>S: Load rules v17
    S-->>A: Immutable v17
    A->>A: Compute(v17) running
    W->>S: COMMIT rules v18
    W->>R: Publish new revision event v18
    A->>R: Put result under key containing v17
~~~

**Kết quả A có sai không?** Câu trả lời phụ thuộc hợp đồng:

- Request **chốt rõ rules v17**: result v17 có thể đúng, dù v18 đã xuất hiện.
- Request yêu cầu **bất kỳ lúc hoàn tất cũng phải dùng current rules**: cần recheck current revision trước khi trả/commit hoặc restart computation, có giới hạn retry và semantics giao dịch rõ.
- Preview eventual trong một cửa sổ stale đã công bố: có thể trả v17 nếu contract cho phép và metadata nói đúng version.

Không gắn nhãn tất cả in-flight v17 là “invalid” tuyệt đối: với báo cáo lịch sử, phiên bản v17 là đầu vào hợp lệ. Nhưng cũng không được dùng cache hit v17 để thực hiện giao dịch đòi v18.

### Trường hợp nguy hiểm: key thiếu revision

~~~text
T1 Calc A bắt đầu với rules v17 -> key K=cartHash.
T2 Admin COMMIT rules v18, evict K.
T3 Calc B tính rules v18, SET K=result18.
T4 Calc A hoàn tất muộn, SET K=result17.
~~~

Đây là **stale repopulation**, làm K chứa result sai. Sửa tốt nhất là đưa revision vào key, cùng kiểm tra hợp đồng hiện hành, không chỉ tăng TTL hoặc dùng single-flight.

## 29. Timeout, cancellation, retry và lỗi tính toán

Kết quả có thể gồm những trạng thái khác nhau:

| Trạng thái | Có cache dưới cùng input/snapshot không? |
| --- | --- |
| `SUCCESS(result)` từ engine deterministic | Có, với schema/version và retention policy |
| `NO_SOLUTION` được chứng minh bởi solver deterministic | **Có thể**, với version và TTL phù hợp |
| `INVALID_INPUT` được xác định bởi validation | Thường xử lý trước cache; không dùng để che auth |
| `TIMEOUT`/deadline exceeded | **Không** coi là `NO_SOLUTION` |
| `CANCELLED` do caller rời đi | Không cache như result thành công |
| `OUT_OF_MEMORY`/process error | Không cache như domain outcome |
| `EXTERNAL_SERVICE_UNAVAILABLE` | Không cache thành giá trị nghiệp vụ |
| `PARTIAL_RESULT` | Chỉ nếu contract định nghĩa partial, completeness/version rõ |

### Một failure mode điển hình

Solver mất 2 giây rồi timeout, code trả `Optional.empty()`. Sau đó người khác với cùng key đọc cached empty và được thông báo “không có phương án hợp lệ”. Đây là **sai nghiệp vụ**: timeout không chứng minh no-solution.

Định nghĩa kiểu kết quả phân biệt:

~~~java
sealed interface SolveOutcome {
    record Found(QuoteResult result) implements SolveOutcome {}
    record Unsatisfiable(String ruleRevision) implements SolveOutcome {}
    record TimedOut(Duration spent) implements SolveOutcome {}
}
~~~

Nếu hệ thống cache `Unsatisfiable`, key phải bao gồm đúng constraints/rules/solver version và việc “không có lời giải” phải là kết luận đáng tin. Đừng cache `TimedOut` như negative result.

### Retry và shared future

Nếu một in-flight future được chia sẻ cho 50 callers, một caller cancel không nhất thiết nên hủy computation của 49 callers còn lại. Nếu compute thất bại, phải complete failure cho mọi waiter và dọn in-flight entry để retry **có backoff/budget**; không giữ failed future vĩnh viễn trừ khi đó là explicit circuit-breaker policy.

## 30. Bài toán chi phí: cache có đáng không?

Ký hiệu:

- \(p\): xác suất cache hit trong workload (0 đến 1).
- \(C_{\mathrm{hit}}\): chi phí một cache hit (lookup + deserialize/return).
- \(C_{\mathrm{missLookup}}\): chi phí lookup miss.
- \(C_{\mathrm{compute}}\): chi phí tính từ đầu.
- \(C_{\mathrm{write}}\): chi phí lưu value khi miss.

Chi phí kỳ vọng theo một request, bỏ qua các chi phí nền:

\[
E[C_{\mathrm{cache}}] =
pC_{\mathrm{hit}}+
(1-p)(C_{\mathrm{missLookup}}+
C_{\mathrm{compute}}+C_{\mathrm{write}})
\]

Không cache:

\[
E[C_{\mathrm{noCache}}] = C_{\mathrm{compute}}
\]

Nếu `E[C_cache]` không thấp hơn `C_compute`, cache có thể không đáng vận hành. Công thức cũng có thể được dùng cho **CPU time, wall latency hoặc chi phí tiền** nhưng **không trộn đơn vị** trong cùng phép tính.

### Ví dụ minh họa tính trên wall latency tuần tự

Giả sử (không phải số đo thực tế):

~~~text
Hit probability p = 0.75
Cache hit = 2 ms
Miss lookup = 2 ms
Compute = 180 ms
Cache write = 3 ms
~~~

\[
E[C_{\mathrm{cache}}] =
0.75(2)+0.25(2+180+3)
=47.75\ \mathrm{ms}
\]

So với 180 ms khi luôn tính lại, latency kỳ vọng giảm khoảng **73,5%** theo mô hình. Nhưng khi có stampede, network tail latency, GC và queueing, **p95/p99** có thể không cải thiện theo trung bình và cần benchmark thực.

### Tổng chi phí vận hành

Còn phải tính:

- Redis memory/RAM cost, network egress, replication/persistence nếu có.
- Caffeine heap/GC, key metadata, fragmentation và object overhead.
- CPU hash/canonicalization, serialize/deserialize, encryption/HMAC.
- Chi phí event/invalidation, version lookups và source snapshot preparation.
- Thời gian warm cache sau deploy/restart và chi phí duplicate computes.
- Chi phí phát triển/debug/security và nguy cơ trả result sai.

**Cache không miễn phí**, dù chỉ là một map trong JVM.

## 31. Admission: không phải input nào cũng xứng đáng cache

Một phép tính nặng có input entropy lớn (ví dụ mỗi request chứa danh sách linh kiện ngẫu nhiên) có thể tạo gần như **một key duy nhất mỗi request**. Hit rate thấp, Redis chỉ trở thành bộ lưu kết quả ít được dùng lại.

### Chính sách admission

- Chỉ cache nếu result nhỏ hơn một giới hạn bytes đã xác định.
- Chỉ cache các phép tính có observed cost vượt ngưỡng hoặc các workload hot đã biết.
- Dùng maximumSize/maximumWeight để ngăn unique keys chiếm hết RAM.
- Cân nhắc doorkeeper/frequency admission cho one-off keys nếu storage cost lớn.
- Không cache kết quả có TTL rất ngắn khi serialize/deserialize còn tốn hơn tính lại.
- Có thể cache **stage trung gian** phổ biến dù final requests đa dạng.

Caffeine có eviction/admission policy hiệu quả tùy cấu hình, nhưng không hiểu **business value** của từng result; với kết quả cực lớn, cần tự quản trị trọng số và giới hạn.

### Cache result size không tỷ lệ với input size

Một request 100 bytes có thể tạo một report 20 MB. Ngược lại input 100 KB có thể tạo kết quả boolean 1 byte. Quyết định admission dựa trên **actual serialized result bytes, recomputation cost và predicted reuse**, không chỉ số lượng input fields.

## 32. Capacity, eviction và giới hạn dung lượng kết quả

Kết quả nặng thường có phân phối kích thước lệch: nhiều quote nhỏ, một ít quote có hàng nghìn dòng. `maximumSize(100_000)` giới hạn **số entries**, nhưng không bảo đảm cache chỉ dùng lượng RAM chấp nhận được.

### Caffeine theo weight

Với `maximumWeight` và `weigher`, phải chọn estimate phản ánh object/serialized size. Caffeine không tự tính deep object graph chính xác, và weight được xác định theo chính sách riêng; nếu mutable result thay đổi sau khi cache, trọng số đã tính có thể không còn phản ánh dung lượng. Vì vậy **immutable result** giúp cả correctness lẫn capacity.

### Redis theo bộ nhớ và eviction

Redis cần cấu hình `maxmemory`/`maxmemory-policy` theo tài nguyên và retention contract. `allkeys-lru`, `allkeys-lfu`, `volatile-ttl` hoặc `noeviction` có hành vi khác nhau; chọn theo workload và loại key. Khi memory pressure, Redis có thể loại result **trước TTL**; đó là cache miss, không phải bằng chứng engine đã trở nên nondeterministic.

Nếu Redis `SET` bị lỗi do noeviction/OOM, một engine đã trả kết quả thành công **không nên bị chuyển thành “không có phương án”**. Ứng dụng có thể trả result tính thật và ghi lỗi cache write, hoặc từ chối request khi contract hệ thống yêu cầu persistence, nhưng phải phân biệt lỗi.

### Đo hiệu quả dung lượng

\[
\mathrm{reuseDensity} =
\frac{\mathrm{successfulCacheHits}}{\mathrm{residentBytes}\cdot\mathrm{time}}
\]

Đây là một chỉ số phân tích nội bộ đề xuất, không phải metric chuẩn của Redis/Caffeine. Hai caches có cùng hit rate nhưng một cache chiếm RAM gấp mười lần có hiệu quả tài nguyên khác nhau. Kết hợp với **CPU-seconds saved per GB-hour** để chọn admission/retention phù hợp.

## 33. Quyền truy cập, tenant và dữ liệu nhạy cảm

Hai users có thể yêu cầu **cùng phép tính toán học** nhưng không nhất thiết được phép xem cùng result. Ví dụ:

~~~text
Tenant A: quote SKU 42, rules version A-17.
Tenant B: quote SKU 42, rules version B-17.
~~~

Không được trộn result nếu hợp đồng giá và quyền khác nhau. Ngay cả khi rules thực chất giống nhau, chia sẻ cache giữa tenants chỉ an toàn nếu:

1. Result không chứa PII, thông tin hợp đồng, mức chiết khấu/khả năng truy cập riêng.
2. Tenant/permission scope được kiểm tra **trước mỗi cache hit**.
3. Key/version identity thực sự đại diện một nguồn chung được phép chia sẻ.
4. Isolation policy và audit không yêu cầu lưu kết quả tách biệt.

### Rủi ro từ content-addressed keys

Hash một email, số điện thoại, identifier hoặc cấu hình giá có entropy thấp không bảo đảm che được giá trị gốc trước kẻ có quyền liệt kê Redis keys. HMAC có thể giảm khả năng đoán digest, nhưng Redis values, logs, response body và quyền subscribe vẫn cần bảo vệ bằng ACL, TLS, encryption/retention policy khi cần.

### Cache poisoning

Nếu client được phép gửi trực tiếp `rulesDigest` và `cacheKey` rồi service tin chúng, attacker có thể gửi một key của người khác hoặc tự buộc result của rules sai được trả về. Input identity phải được **server kiểm tra hoặc tự tạo**, luôn ràng buộc với authenticated principal/tenant và rule snapshot có thẩm quyền.

### Side channel từ latency

Một request cache hit có thể nhanh hơn miss; nếu key/query cho phép đoán sự tồn tại của tài liệu riêng, sự chênh lệch latency có thể rò thông tin. Authorization và rate limits phải hoạt động trước cache, không lấy lợi ích hit rate làm lý do bỏ qua.

## 34. Tính xác định tương đối: ML, heuristic và floating-point

Một engine có cùng input nhưng không bảo đảm bitwise identical:

- ML inference dùng GPU kernels không deterministic ở một số cấu hình.
- Heuristic solver chạy đa luồng chọn solution từ các tie-breaks phụ thuộc race.
- Batch processing sử dụng thứ tự aggregation khác nhau.
- Thư viện toán học/runtime hoặc model weights thay đổi giữa deployments.
- Kết quả phụ thuộc timeout: có thể trả best-so-far khác nhau dù cùng input.

### Chọn mức độ equivalence

| Mức | Định nghĩa | Thích hợp cho |
| --- | --- | --- |
| Bitwise identical | Mọi output bytes giống hệt | Strong ETag, reproducible archive, audit nghiêm |
| Exact numeric equality | Giá trị số bằng nhau theo domain, format có thể khác | Decimal quote với serialization riêng |
| Tolerance bound | Sai lệch trong một ngưỡng đã định nghĩa | Một số bài toán khoa học/ML, không dùng bừa cho tiền |
| Semantically equivalent | Hai lời giải khác chi tiết nhưng cùng thỏa constraints | Optimization với nhiều lời giải tối ưu |
| Best-effort approximate | Output có thể khác theo timeout/seed/trạng thái | Cần policy cache riêng, không giả định deterministic |

Nếu business chấp nhận **một trong nhiều phương án tối ưu**, một cache hit có thể tái sử dụng phương án trước đó khi vẫn thỏa constraints, dù solver nếu chạy lại chọn phương án khác. Nhưng phải ghi rõ **correctness predicate** và kiểm tra context/version, không đồng nhất với “hàm trả y giống hệt”.

### Seed không phải giải pháp vạn năng

Seed cố định cần đi với **model weights, preprocessing code, runtime/solver version, hardware determinism settings** và input canonical. Nếu kết quả chỉ có tính xác định dưới một cụm phần cứng cụ thể, cache key hoặc scope có thể cần phân biệt environment/runtime; hoặc cache theo domain-level equivalence với validation.

### Thời gian chạy làm một biến ngầm

Một solver có chính sách “chạy tối đa 100 ms, trả best-so-far” có thể trả kết quả khác tùy scheduling. Khi đó **deadline/budget và output completeness** là phần của hợp đồng. Đừng cache kết quả timeout như thể solver đã chứng minh tối ưu.

## 35. HTTP caching không thay thế computation cache

Nếu phép tính được expose qua HTTP:

~~~text
POST /quote-preview với body lớn
GET /calculation-results/{immutable-result-id}
~~~

HTTP cache có key/semantics của request/response khác cache key nội bộ. Với POST, một CDN/browser thông thường không tự cache chỉ vì server dùng Redis cho `quotePreview`. Nếu muốn public immutable result URL, có thể cấp `resultId` (fingerprint + scope/version) rồi cho GET có HTTP cache policy phù hợp.

Nhưng `resultId` không nên cho phép user khác đoán/đọc private quote. Với kết quả user-specific, ưu tiên `Cache-Control: private, no-store` hoặc thiết kế quyền/HTTP caching rất cẩn thận. Một GET response HTTP được giữ ở browser/CDN có thể còn sau khi Redis entry đã bị evict; **TTL HTTP và TTL backend độc lập**, cần xét freshness contract.

Nếu kết quả thật sự immutable và public theo URL versioned, có thể tận dụng long HTTP freshness/ETag. Nếu “current quote” thay đổi theo rule revision mà URL không đổi, phải revalidate với source version và tránh HTTP `304` xác nhận một stale result từ Redis.

## 36. Metrics chứng minh cache giúp đúng bài toán

| Metric | Ý nghĩa | Bẫy |
| --- | --- | --- |
| `calc_requests_total` | Tổng số requests gọi phép tính | Không tương đương số engine executions |
| `calc_cache_hit_total` theo L1/L2 | Có bao nhiêu requests được tái sử dụng | Mỗi tầng có mẫu số riêng |
| `calc_engine_executions_total` | Engine thực sự chạy mấy lần | Count cả retries/duplicates |
| `calc_engine_cpu_seconds` | CPU dùng cho compute thật | Khác wall latency khi queue/I/O |
| `calc_duration_seconds` | End-to-end latency của request | p95/p99 mới cho thấy tail |
| `calc_duplicate_load_total` | Có bao nhiêu computes trùng key đồng thời | Cần xác định detection/label không raw key |
| `calc_inflight_count` | Tasks đang chạy/chờ theo service | Nguy cơ queue/memory pressure |
| `calc_timeout_total` | Timeout từ solver/source | Không gộp NO_SOLUTION |
| `calc_cache_publish_failure_total` | Compute thành công nhưng lưu cache lỗi | Không biến thành domain failure |
| `calc_result_bytes` | Độ lớn result được cache | Admission/capacity |
| `calc_key_cardinality_estimate` | Unique keys theo cửa sổ | Hit thấp do input entropy lớn |
| `calc_revision_lag_seconds` | Node nhận current rule revision trễ bao lâu | Key đúng nhưng current pointer sai |
| `calc_version_mismatch_total` | Cache entry không phù hợp engine/rules | Phát hiện rolling/version issues |
| `calc_canonicalization_errors_total` | Input không thể chuẩn hóa | Không âm thầm hash sai |
| `calc_divergence_detected_total` | Cùng key cho kết quả không tương đương | Cảnh báo determinism violation |
| `caffeine_evictions_total`/Redis eviction | Entry bị loại trước TTL | Không nhầm với business invalidation |
| Redis bytes/latency, JVM GC/heap | Chi phí thực của caching | Hit rate cao nhưng cost có thể cao |

### Cách đo hit rate

L1 hit rate = L1 hits / tất cả L1 lookups. L2 conditional hit rate = L2 hits / các L1 misses đi tới L2. Khi chỉ đo Redis hits, các request đã HIT Caffeine không được tính, nên **Redis hit thấp không tự động là vấn đề**.

### Không dùng raw cache key làm metric label

Raw input digest/tenant/algorithm parameters có cardinality cực lớn hoặc tiết lộ thông tin. Chỉ label ở mức cache region, algorithm class, result size bucket, failure type, engine version và môi trường. Event ID/version cụ thể có thể đặt trong sampled tracing/log có quyền truy cập thích hợp.

### Canary recomputation

Với kết quả rất quan trọng và compute cost cho phép, có thể chọn tỷ lệ **nhỏ và có kiểm soát** cache hits để tính lại bằng cùng immutable snapshot, rồi so bằng correctness predicate. Nếu phát hiện divergence, cảnh báo/disable cache region. Không thực hiện recompute mọi hit trên đường nóng vì sẽ loại bỏ chính lợi ích cache.

## 37. Unit test: cùng bài toán thì cùng key

Canonicalization cần được chứng minh bằng **những bộ input tương đương hoặc khác nhau theo domain**. Ví dụ JUnit định hướng:

~~~java
@Test
void unorderedItemsHaveSameKey() throws Exception {
    QuoteInput a = fixture(
        List.of(item("KEY-01", 2, "149000"),
                item("CASE-05", 1, "390000")),
        "rules-v17", "engine-v7");
    QuoteInput b = fixture(
        List.of(item("CASE-05", 1, "390000"),
                item("KEY-01", 2, "149000")),
        "rules-v17", "engine-v7");

    assertEquals(QuoteCacheKey.from(a), QuoteCacheKey.from(b));
}

@Test
void relevantInputChangesKey() throws Exception {
    QuoteInput original = quoteFixture("rules-v17", "engine-v7");
    assertNotEquals(
        QuoteCacheKey.from(original),
        QuoteCacheKey.from(withQuantity(original, 3)));
    assertNotEquals(
        QuoteCacheKey.from(original),
        QuoteCacheKey.from(withRules(original, "rules-v18")));
    assertNotEquals(
        QuoteCacheKey.from(original),
        QuoteCacheKey.from(withEngine(original, "engine-v8")));
}
~~~

Fixture/helpers là mã minh họa, không phải API có sẵn. Chỉ assert A/B cùng key nếu **engine thật sự không quan tâm item order**. Nếu line-level policy có ý nghĩa, không gộp duplicate items khi canonicalizing.

| Input A | Input B | Kỳ vọng theo domain |
| --- | --- | --- |
| Items cùng semantics nhưng đảo thứ tự | Items ban đầu | **Same key** nếu order-independent |
| `"1.00"` | `"1"` | Same key **chỉ nếu** scale không mang nghĩa |
| Quantity 2 | Quantity 3 | Different key |
| Currency VND | Currency USD | Different key |
| Tenant acme | Tenant beta | Different key trừ khi policy chia sẻ có căn cứ |
| Rules v17 | Rules v18 | Different key |
| Engine v7 | Engine v8 | Different key khi semantics đổi |
| Dòng bị duplicate | Quantity tăng tương ứng | Same key chỉ nếu domain coi tương đương |
| Unicode composed | Decomposed | Tùy chính sách normalization |
| Null field | Empty string | Không tự coi tương đương |
| Field chứa dấu colon | Field khác ghép ra cùng string thô | Không collision nhờ length-prefix |
| Timezone A | Timezone B | Different key khi hiệu lực ngày khác |

### Property-based tests

1. Permute order-independent multiset → key bằng.
2. Thay field có ảnh hưởng semantics → key khác, trừ equivalence đã định.
3. Canonicalization idempotent: normalize lần hai không đổi bytes.
4. Key không phụ thuộc iteration order của Map.
5. Canonical bytes từ JVM A/B dùng cùng protocol version phải giống.
6. Input quá dài, null hoặc invalid bị reject rõ, không tạo key trùng mặc định.

**Không chứng minh SHA-256 không bao giờ collision bằng vài test.** Cần kiểm tra chính canonicalizer không trộn những input khác semantics, đồng thời crypto digest được dùng đúng.

## 38. Golden tests: deterministic engine trên frozen snapshot

~~~text
Given:
  Items, currency, rounding, rules snapshot v17 và engine v7.
When:
  Tính result nhiều lần, có thể đổi thread scheduling.
Then:
  Results tương đương theo correctness predicate.
  Calculator không gọi DB/API ẩn bên trong.
  Input/snapshot không bị mutate.
~~~

Các biến quan trọng:

- Đổi system clock, timezone và default locale của JVM nhưng giữ explicit business inputs.
- Reorder map/list nếu domain cho phép; giữ sequence nếu thứ tự có nghĩa.
- Dùng decimal trailing zeros, rounding midpoint, overflow/large quantities.
- Thay global feature flag giữa compute; engine phải dùng **captured config snapshot**.
- Admin commit rules v18 khi compute đang chạy v17; không được sử dụng nửa v17/nửa v18.
- Với solver dùng random seed, xác minh mode thật sự reproducible trên runtime/hardware mục tiêu; nếu không, dùng semantic correctness predicate có ngưỡng hợp đồng.

### Test hidden dependency

Sau khi tạo `PreparedQuote`, đóng fake repository/HTTP provider và kiểm tra `QuoteEngine.calculate(prepared)` không cố đọc thêm nguồn. Nếu engine vẫn gọi service ngoài hoặc `Clock.now()`, đầu vào thực tế chưa được đóng băng đầy đủ.

### Test side effect

Đếm audit/payment/stock mutation riêng. Gọi hai lần preview cùng key chỉ giảm **engine executions**; authorization/validation per-request vẫn phải chạy đúng hai lượt theo contract. Không để cached function giữ một thao tác bắt buộc phải chạy mỗi request.

## 39. Integration test qua Spring, Caffeine và Redis

Một unit test tạo object bằng `new CachedQuoteCalculator(...)` không chứng minh Spring `@Cacheable` hoạt động vì không có Spring proxy. Cần Spring context và CacheManager thật:

~~~text
Given:
  Spring context có @EnableCaching, CacheManager.
  CachedQuoteCalculator là bean được inject từ QuoteApplicationService.
  PreparedQuote v17 được tạo server-side.
When:
  Gọi quoteApplicationService.preview(...) hai lần.
Then:
  Authorization/preparation chạy cả hai lượt.
  QuoteEngine đắt chỉ execute một lần nếu cache hit hợp lệ.
  Key có engine/rules revision và tenant scope đúng.
~~~

### Self-invocation đối chứng

~~~java
@Service
class BrokenService {
    @Cacheable("quoteResults")
    public QuoteResult calculate(PreparedQuote input) {
        return engine.calculate(input);
    }

    QuoteResult preview(PreparedQuote input) {
        return this.calculate(input); // Bypass Spring cache proxy.
    }
}
~~~

Trong proxy mode, `this.calculate` không đi qua CacheInterceptor. Đổi sang Redis remote không tự chữa lời gọi nội bộ. Test phải gọi **Spring-managed bean** qua context và đo số lượt engine thực chạy. Cẩn thận: mẫu trên chỉ là snippet, field `engine`/imports/injection cần bổ sung trong test thật.

### Hai JVM dùng Redis L2 chung

Khởi động **hai Spring Boot processes** A/B với Caffeine L1 riêng:

~~~text
GET A cùng input K -> A L1 MISS, Redis MISS, engine computes K.
GET B cùng input K -> B L1 MISS, Redis HIT K, no compute.
GET B cùng input K -> B L1 HIT K.
Clear only A L1  -> B L1 vẫn có entry.
~~~

Kịch bản khác hai threads trong một JVM: Caffeine memory không chia sẻ. Test cần `processInstanceId`/`cacheInstanceId` khác nhau và HTTP trỏ thẳng A/B, tránh load balancer gửi hai requests tới cùng JVM.

### Serializer/version khi rolling deployment

App A engine v7 ghi result, App B engine v8 đọc cùng Redis. Nếu key chứa engine/schema, B không nên deserialize entry v7. Nếu dùng chung namespace vì có backward compatibility thật, test cả old→new và new→old cùng tenant isolation; không chỉ happy path hai app cùng version.

## 40. Kiểm thử lỗi và race bằng barrier có deadline

### Test 1 — Cùng key bị miss đồng thời

~~~text
Giữ 10 callers ở barrier sau miss.
Release gần đồng thời trên >=2 JVM.
Count actual engine executions.
Assert mọi result thành công cùng snapshot/version đều tương đương.
Measure p95/p99, CPU, timeout và waiters.
~~~

Hai JVM cùng compute **không mặc nhiên là lỗi correctness** khi chưa có distributed single-flight requirement. Nhưng **hai outputs không tương đương dưới cùng key** là bug nghiêm trọng dù một result đã được cache.

### Test 2 — Rules commit giữa lúc compute

~~~text
1. App A chuẩn bị rules v17, bắt đầu compute; chặn hoàn tất.
2. Admin COMMIT rules v18.
3. App B chuẩn bị request current v18, tính/cache result v18.
4. Thả A hoàn tất, publish theo key v17.
5. GET current v18 không được trả result v17.
6. GET historic v17 nếu có quyền có thể reuse result v17.
~~~

Nếu A ghi v17 vào key chung thiếu revision và đè v18, test FAIL. Barriers cần timeout và cleanup trong `finally` để không treo CI.

### Test 3 — Redis timeout/noeviction

~~~text
Engine compute thành công.
Redis SET timeout/OOM/connection error.
~~~

Phải phân biệt **cache write failure** với **engine failure**. Nếu contract cho phép, trả result đã tính và ghi metric/fallback; nếu không, trả lỗi hạ tầng có phân loại. Tuyệt đối không chuyển thành `NO_SOLUTION` hoặc cache null vĩnh viễn.

### Test 4 — Cancellation và retry storm

Một caller timeout khi 50 callers dùng chung in-flight computation. Xác minh cancellation policy không tự làm mọi waiters fail không cần thiết. Khi compute lỗi, in-flight entry phải complete exceptionally, dọn theo lifecycle và retry với bounded backoff; không để 50 requests đồng loạt khởi động lại CPU work.

### Test 5 — Determinism divergence alert

Trong canary, hai independent computes cùng canonical key có result không tương đương. Test phải có counter/alert và policy **không lưu result mâu thuẫn như thành công**. Thu thập key protocol version, engine, rule snapshot, normalized input digest nhưng không log sensitive raw input tràn lan.

### Test 6 — Rule revision pointer offline

App B mất Pub/Sub subscriber, giữ `currentRevision=v17` dù DB đã commit v18. Khi B online:

- Nếu eventual preview contract: B có thể dùng v17 trong cửa sổ đã công bố; cần TTL/reconcile.
- Nếu caller có `minRevision=v18`: B không được trả result v17.
- Nếu chốt đơn yêu cầu current rules: B phải kiểm nguồn/version có thẩm quyền hoặc fail closed.

Key revisioned vẫn có thể bị dùng sai vì **bộ chọn revision** stale. Test phải phân biệt correctness của key với freshness của current pointer.

## 41. Case study: cache báo giá nhanh nhưng sai sau đổi quy tắc

**Bối cảnh giả định:** Một service chạy 16 Spring Boot JVM, mỗi quote cần đánh giá bộ quy tắc phức tạp. Một lần tính tốn khoảng **160 ms CPU**. Người dùng thường xuyên thử cùng vài cấu hình sản phẩm, vì vậy nhóm muốn dùng Caffeine + Redis cache kết quả.

### Thiết kế ban đầu

~~~java
@Cacheable(cacheNames = "quotes", key = "#p0.productId()")
public QuoteResult calculate(QuoteRequest request) {
    Rules rules = repository.loadCurrentRules();
    return engine.calculate(request, rules);
}
~~~

~~~text
Caffeine L1 TTL 10 phút.
Redis L2 TTL 1 giờ.
Key chỉ productId.
Input thực còn tenant, quantity, currency, rule set,
tax revision, rounding mode, feature flag, engine version.
~~~

### Sự cố 1 — Cùng productId, khác bài toán

~~~text
Request A: product 42, quantity 1, tenant acme, VND.
Request B: product 42, quantity 100, tenant beta, USD.
Key cả hai = "42".
~~~

B có thể HIT kết quả của A. Đây là **sai domain identity**; giảm TTL xuống 5 giây không bảo đảm tránh trả sai trong khoảng 5 giây đó.

### Sự cố 2 — Rules thay đổi nhưng key không đổi

~~~text
10:00 Cache chứa quote tính bằng rules v17.
10:02 Admin commit rules v18.
10:02 Invalidation event bị mất ở App B.
10:03 B nhận request cần current rules v18.
10:03 B HIT entry tính từ v17 dưới cùng key.
~~~

Nếu key được version hóa v17/v18 nhưng B resolve current revision=v17 do mất event, B vẫn có thể chọn key sai. Cần cả **key identity** và **current revision freshness**.

### Sự cố 3 — Solver không xác định

Engine dùng random tie-break không seed và feature flag global có thể đổi trong lúc chạy. Hai JVM tính cùng key từ dependency chưa khóa có thể cho outputs khác nhau. `SET NX` chỉ quyết định ai ghi trước, **không biến hai outputs thành tương đương**.

### Thiết kế lại

1. Tách `QuotePreparer` luôn kiểm quyền và resolve rule snapshot theo contract.
2. Dùng immutable `RulesSnapshot` có revision/fingerprint từ nguồn có thẩm quyền.
3. Chuẩn hóa items đúng semantics, gồm tenant, currency, quantity, rounding, FX snapshot, engine và schema version.
4. Tạo key từ canonical bytes có length/type + SHA-256 hoặc HMAC khi cần, không chỉ productId.
5. `CachedQuoteCalculator` chỉ chạy pure compute, trả immutable result; không cache order creation.
6. Caffeine L1 cho hot small results, Redis L2 chia sẻ với weighted capacity và retention.
7. Đưa rules/engine version vào key, xác minh current revision sau commit theo contract.
8. Local single-flight, distributed coordination nếu duplicate CPU thật vượt budget.
9. Phân biệt timeout và no-solution; không cache failure thành business result.
10. Test hai JVM, cross-tenant, canonicalization, commit race, Redis outage và RYW.

### Ước lượng tải

Giả sử 400 lượt compute/s, mỗi compute 160 ms CPU, không cache:

\[
400\times0.160=64\ \text{CPU-seconds/second}
\]

Theo mô hình đơn giản tương ứng khoảng **64 logical core-seconds mỗi giây** cho solver, chưa tính scheduling/overheads. Nếu 70% requests reuse và mỗi miss compute một lần:

\[
(1-0.70)\times400\times0.160
=19.2\ \text{CPU-seconds/second}
\]

Tiết kiệm lý thuyết khoảng **44,8 CPU-seconds mỗi giây**. Chưa tính canonicalization, Redis/network/GC, duplicate computations và chuẩn bị snapshot; phải đo bằng profiler/metrics thật. **Hiệu quả CPU không chứng minh báo giá đúng**.

### Tiêu chí hoàn thành

- Cùng input/snapshot/engine cho equivalent result; inputs khác semantics không dùng chung key.
- Tenant khác không nhận quote riêng tư của nhau.
- Sau commit v18, request yêu cầu v18 không dùng result v17 dù App B missed Pub/Sub.
- Solver v17 hoàn tất muộn chỉ publish key v17, không overwrite v18.
- CPU/QPS và Redis memory trong ngân sách; p95/p99 được đo riêng.
- Quote để chốt đơn phải xác minh giá/rules/stock hiện hành trước transaction, không lấy cached preview làm quyết định cuối.

## 42. Bài tập tình huống và hướng giải

### Bài A — Hàm có thật sự deterministic?

Method `calculateQuote(items)` đọc `Clock.now()`, lấy tỷ giá “latest” và feature flag từ global config. Có được cache chỉ theo `items` không?

**Gợi ý:** không. Thời điểm hiệu lực, FX snapshot và flag config đều là input ẩn. Materialize chúng thành snapshot/explicit arguments rồi đưa version/fingerprint vào key.

### Bài B — Cùng input nhưng có side effect

`calculateAndReserve(items)` vừa tính chi phí vừa trừ tồn kho. Có thể gắn `@Cacheable` lên toàn method không?

**Gợi ý:** không. Hit sẽ bỏ qua reservation. Tách pure compute khỏi thao tác reserve được kiểm soát bởi transaction.

### Bài C — Một product, hai tenants

Tenant A và B đều yêu cầu product 42, nhưng bảng giá riêng. Cache key chỉ `product:42` có đúng không?

**Gợi ý:** không. Tenant/rules/price snapshot ảnh hưởng output; phải phân biệt key và vẫn kiểm quyền.

### Bài D — Delimiter collision

Key được ghép `a + ":" + b`. Cặp `("x:y","z")` và `("x","y:z")` tạo key nào?

**Gợi ý:** cùng chuỗi `x:y:z`, dù cặp input khác. Encode có độ dài/kiểu hoặc dùng canonical serializer không nhập nhằng trước hash.

### Bài E — Multiset và order

Hai requests có items giống nhau nhưng đảo thứ tự. Có bắt buộc cùng key không?

**Gợi ý:** chỉ khi nghiệp vụ và engine không phụ thuộc thứ tự. Nếu first-item discount/sequence rule có nghĩa, hai requests phải được xử lý như khác nhau.

### Bài F — BigDecimal scale

Engine tính tiền theo numerical equality, input gửi `1.0` và `1.00`. Có thể normalize về một key không? Khi nào không?

**Gợi ý:** có thể nếu scale không mang ý nghĩa. Không được gộp nếu scale/precision là một phần kết quả/rules.

### Bài G — Rule revision thay đổi

Key chứa `rules-v17`, admin commit v18. Có cần xóa tất cả cached results v17 ngay không?

**Gợi ý:** không nhất thiết nếu v17 immutable và có nhu cầu historic; request current phải resolve đúng v18. Có thể giữ v17 tới TTL/eviction.

### Bài H — Current pointer stale

Key đầy đủ revision, nhưng App B mất event update currentRevision nên vẫn dùng v17. Versioned key có bảo vệ request đòi v18 không?

**Gợi ý:** không. Cần source watermark/minRevision, reconnect reconciliation hoặc đường xác minh current revision có thẩm quyền.

### Bài I — Loader cũ hoàn tất muộn

App A tính từ rules v17, Admin commit v18, B tính v18. A hoàn tất sau B. Khi nào A publish an toàn?

**Gợi ý:** A chỉ publish dưới key mang v17 và caller được phép dùng v17. Không ghi result v17 vào shared key không có revision hoặc trả cho request bắt buộc v18.

### Bài J — Single-flight và Redis Cluster

`@Cacheable(sync=true)` gộp cache miss trong JVM A. JVM B cùng miss key K. Có được bảo đảm chỉ một computation toàn cluster không?

**Gợi ý:** không. Provider/infrastructure sync không mặc nhiên là distributed leader. Đo duplicate computes; cân nhắc coordination nếu đủ lợi ích.

### Bài K — Redis `SET NX`

Hai JVM đã bắt đầu compute K. Sau đó cả hai dùng `SET K value NX EX 300`. Giải pháp này có tránh được hai lượt CPU work không?

**Gợi ý:** không. `NX` ở lúc publish chỉ chọn writer; CPU work đã xảy ra. Coordination phải diễn ra trước compute và cần xử lý lease/fencing.

### Bài L — Có lời giải hay hết thời gian?

Solver timeout sau 200 ms và trả null, service cache “NO_SOLUTION” trong 1 giờ. Có vấn đề gì?

**Gợi ý:** timeout không chứng minh bài toán không có nghiệm. Cần phân biệt `TimedOut`, `Unsatisfiable` và `Found`.

### Bài M — Cache hit gây thiếu audit

Engine tính giá đồng thời ghi audit bắt buộc cho mỗi lượt preview. Sau cache hit, audit không chạy. Sửa thế nào?

**Gợi ý:** đưa audit và authorization ra orchestration trước/sau cache boundary; chỉ memoize pure calculation.

### Bài N — Immutable records?

`record QuoteResult(List<QuoteLine> lines)` được cache. Caller lấy `lines` rồi `clear()`. Java record có tự bảo vệ không?

**Gợi ý:** không. Record không deep-immutable; cần copy list, immutable elements hoặc defensive copy.

### Bài O — Chi phí cache

Một phép tính 180ms wall time, cache hit 2ms, cache miss lookup 2ms, write 3ms, hit probability 75%. Chi phí kỳ vọng trong mô hình tuần tự?

**Gợi ý:** `0.75×2 + 0.25×(2+180+3) = 47.75ms`; phải kiểm tra p99/CPU/RAM và concurrency thực.

### Bài P — One-off inputs

Mỗi request chứa 10.000 items ngẫu nhiên và hầu như không bao giờ lặp, output 5MB. Có nên giữ tất cả trong Redis 24 giờ không?

**Gợi ý:** có thể rất tốn kém dù compute đắt. Ước lượng key cardinality, reuse probability và result bytes; đặt admission/maximumWeight/retention.

### Bài Q — Data reference bị overwrite

`rulesRevision="v17"` không đổi nhưng admin sửa nội dung rule row tại chỗ. Key có v17 có còn an toàn không?

**Gợi ý:** không. Revision không còn là immutable identity. Cần enforce append-only revision hoặc content fingerprint đáng tin.

### Bài R — ML với random

Model/weights cố định nhưng GPU inference mode không đảm bảo output bitwise identical. Có được cache theo SHA-256 input và coi mọi recompute khác bytes là lỗi không?

**Gợi ý:** cần định nghĩa equivalence/tolerance được chấp nhận và runtime/preprocessing version. Không tự giả định bitwise deterministic.

### Bài S — Hash che dữ liệu nhạy cảm?

Key là `SHA256(email)`. Người có quyền xem Redis keys có chắc không thể đoán email phổ biến không?

**Gợi ý:** không. Digest của input dễ đoán có thể bị dictionary attack. HMAC/ACL/encryption/tenant policies tùy threat model; không coi hash là mã hóa.

### Bài T — Báo cáo tổng hợp sau INSERT

Report cache từ rows [1,2,3], INSERT row 4 đổi tổng. Chỉ theo dõi version của ba rows cũ có đủ không?

**Gợi ý:** không. Query membership thay đổi; cần snapshot/group generation, query fingerprint hoặc dependency tracking bao phủ INSERT/DELETE.

### Bài U — HTTP response của computation

Server GET trả một quote user-specific từ Redis với `Cache-Control: public, max-age=600`. Rủi ro?

**Gợi ý:** response có thể bị browser/CDN chia sẻ sai scope hoặc giữ stale sau thay đổi rules. Cần auth, private/no-store hoặc HTTP policy phù hợp, không mặc định Redis cache hợp lệ nghĩa là public HTTP cache an toàn.

### Bài V — Golden tests và cache correctness

Hai JVM tạo cùng SHA-256 key nhưng kết quả khác. Nên xem đây chỉ là lỗi serializer?

**Gợi ý:** không. Có thể là hidden dependency, nondeterministic solver, rule snapshot khác dưới cùng revision hoặc serializer. Điều tra canonical bytes, engine/version, source inputs, correctness predicate và tạm cô lập cache region nếu cần.

## 43. Checklist thiết kế và triển khai production

### Xác định phép tính thực sự có thể cache

- [ ] Xác định **pure/deterministic computation boundary**, không cache cả transaction, audit, payment hay stock reservation.
- [ ] Liệt kê **mọi input có ảnh hưởng result**: request fields, tenant, market, rules, price, FX, time, locale, rounding, feature flags, engine/model version.
- [ ] Những giá trị ambient như `Clock.now()`, default timezone, mutable globals và external API được đưa thành input/snapshot rõ hoặc có policy không cache.
- [ ] Chọn correctness predicate: byte identical, exact numeric, tolerance hay semantic equivalence.
- [ ] Với solver approximate hoặc timeout-based, có completeness/seed/budget semantics rõ.
- [ ] Authorization và kiểm tra nguồn/phiên bản bắt buộc vẫn chạy **trên mỗi request**.
- [ ] Phân biệt preview có thể stale theo contract với quyết định giao dịch phải kiểm nguồn mới.

### Input canonicalization và cache key

- [ ] Domain xác định input là **set, multiset, ordered sequence hay map** trước khi sort/dedupe.
- [ ] Có canonicalization rule cho number, money, scale, rounding, currency, units, Unicode, timezone.
- [ ] Không nối raw strings tạo delimiter collision; dùng type/length-prefix hoặc canonical serializer.
- [ ] Key chứa engine semantics version, rules snapshot identity, result schema/canonical protocol version.
- [ ] Content fingerprint/revision được tạo và xác minh bởi server/nguồn có thẩm quyền.
- [ ] Không nhận `cacheKey`/`rulesRevision` từ untrusted client rồi dùng như bằng chứng source current.
- [ ] Rule snapshot ID thật sự bất biến; nếu không, dùng content digest hoặc kiểm soát update.
- [ ] Golden tests chứng minh canonical bytes giống giữa hai JVM/versions hỗ trợ.
- [ ] Test same-semantic inputs cho same key và different-semantic inputs cho different key.
- [ ] Input size/cardinality bị giới hạn, không hash request khổng lồ thiếu CPU budget.
- [ ] Hash/HMAC/namespace và ACL phù hợp privacy threat model; không dùng digest như encryption.

### Dữ liệu nguồn và freshness

- [ ] Preparer materialize **consistent immutable snapshots** trước compute.
- [ ] Dependency graph/query membership được bao phủ, kể cả INSERT/DELETE/derived aggregates.
- [ ] “Current revision” được lấy theo consistency contract và không phụ thuộc mù vào Pub/Sub.
- [ ] Request có minRevision/read-your-writes không nhận result thấp hơn commit version.
- [ ] Versioned immutable keys không bị loader v17 ghi đè output v18.
- [ ] Khi rule set/current pointer update, có after-commit event và reconciliation/fallback phù hợp.
- [ ] Outbox/CDC được cân nhắc khi event mất gây vi phạm contract.
- [ ] TTL được chọn cho retention/chi phí và bounded freshness khi nguồn không immutable, không dùng TTL sửa key thiếu dependency.
- [ ] Không reset source snapshot age/hardDeadline khi lấy L2 rồi promote lên L1.
- [ ] Không tuyên bố Caffeine/Redis TTL bảo đảm key tồn tại tới hạn; eviction có thể sớm.

### Kết quả, lỗi và tính đồng thời

- [ ] Cached result immutable, có defensive/deep copying hoặc immutable serialization.
- [ ] `SUCCESS` và `UNSATISFIABLE` được tách khỏi `TIMEOUT`/`CANCELLED`/`ERROR`.
- [ ] Lỗi Redis put/get không bị chuyển thành output nghiệp vụ sai, nhất là `NO_SOLUTION`.
- [ ] Timeout, retry budget, cancellation, executor và circuit breaker được giới hạn.
- [ ] Local in-flight single-flight được kiểm chứng đúng key; không suy là distributed exactly-once.
- [ ] Nếu dùng distributed lease, có owner token, expiry, bounded wait, fencing và failover tests.
- [ ] Same key divergence được coi là lỗi cần báo động, không bị che bằng `SET NX`.
- [ ] Engine result và rule snapshots đủ nhỏ/serializable với schema version rõ.
- [ ] Admission, maximumSize/maximumWeight, TTL và Redis maxmemory được đặt từ cost budget.
- [ ] Có kế hoạch key namespace cleanup và memory overhead trong rolling deployments.

### Spring, Redis, Caffeine và bảo mật

- [ ] `@EnableCaching`, CacheManager, Spring bean proxy và key SpEL được test trong context thật.
- [ ] Không để `this.cachedMethod()` bypass `@Cacheable`, `@CacheEvict` hay transaction advice.
- [ ] Tách orchestration/authorization khỏi `CachedQuoteCalculator` pure compute.
- [ ] Không hiểu nhầm `CompositeCacheManager` tự cung cấp pipeline L1→L2.
- [ ] L1 Caffeine riêng từng JVM, Redis L2 dùng chung; serializer/tenant/version identity nhất quán.
- [ ] Quyền user/tenant được kiểm tra trước cache hit, không để cached result gây cross-tenant leak.
- [ ] Không log raw sensitive inputs/keys hoặc dùng high-cardinality digest làm metric labels.
- [ ] HTTP caching policy cho private result không bị mở public chỉ vì backend Redis đã cache.

### Kiểm chứng và vận hành

- [ ] Có unit/property tests cho canonicalizer, hidden dependencies, rounding, input boundaries.
- [ ] Có golden tests deterministic engine từ frozen snapshot, không gọi external dependencies.
- [ ] Có integration tests với Spring proxy thực, L1 local, Redis L2 và hai JVM độc lập.
- [ ] Có barrier tests về commit rules giữa compute, stale repopulation, retry/cancel và Redis outage.
- [ ] Đo hit rate theo L1/L2, engine executions, CPU-seconds saved, serialized bytes, result cardinality.
- [ ] Đo p95/p99, queue depth, GC/heap, Redis memory/network và source version resolution lag.
- [ ] Có metric/alert khi cùng canonical key sinh outputs không tương đương.
- [ ] Có canary recomputation kiểm soát để phát hiện divergence, không làm mất lợi ích cache.
- [ ] Có runbook rollback engine/rules version, cô lập namespace và xử lý lỗi Redis.
- [ ] Không dùng `FLUSHALL` hoặc mass eviction trên production làm phương án thử nghiệm.

## 44. Tổng kết

**Cache kết quả tính toán nặng có đầu vào xác định** là kỹ thuật memoization ở cấp nghiệp vụ: thay vì tính lại một phép tính đắt tiền, hệ thống nhận ra **đúng cùng bài toán** qua đầu vào, snapshot và phiên bản đã được chuẩn hóa, rồi tái sử dụng một kết quả đã lưu. Lợi ích có thể rất lớn khi tần suất lặp cao và compute tốn CPU, nhưng một **key thiếu tenant, rule revision, currency hay engine version** sẽ biến cache từ công cụ tăng tốc thành nguồn trả dữ liệu sai.

Thiết kế an toàn bắt đầu bằng cách **tách pure computation khỏi authorization, nguồn tham chiếu biến động và side effects**. Materialize các snapshot bất biến, canonicalize theo **ngữ nghĩa domain** thay vì sort bừa JSON, tạo cache key có protocol/version/dependency fingerprint và lưu **immutable result** với schema rõ. Khi rules thay đổi, key phiên bản mới có thể đồng tồn tại với kết quả lịch sử; tuy vậy request đòi **current revision** vẫn cần kiểm tra source watermark, không chỉ nhìn cache hit.

Caffeine L1 giúp giảm network latency; Redis L2 chia sẻ kết quả giữa các JVM; Spring Cache cung cấp abstraction thuận tiện khi lời gọi **đi qua proxy**. Chúng không loại bỏ nguy cơ **stampede, kết quả cũ publish muộn, Redis eviction, timeout bị hiểu nhầm no-solution, cache poisoning hoặc mất sự kiện invalidation**. Chọn coordination, TTL, admission và capacity theo chi phí thực, đồng thời kiểm chứng bằng **unit/property/golden tests, race tests nhiều JVM và metrics CPU/latency**.

**Nguyên tắc cuối:** chỉ cache khi bạn có thể giải thích được *“hai lời gọi nào là cùng một bài toán, tại sao kết quả được phép dùng lại, và khi nào không được dùng lại nữa”*. Khi câu trả lời rõ ràng và được thử nghiệm, cache mới thật sự giảm độ trễ/tải nguồn mà vẫn giữ đúng độ mới, dung lượng và tính đúng đắn của hệ thống.
