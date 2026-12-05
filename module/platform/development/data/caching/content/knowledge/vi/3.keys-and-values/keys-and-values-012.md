# Lưu dấu thời gian và phiên bản nguồn khi cần kiểm tra độ mới

## Mục tiêu học tập

Trong chương **Khóa và giá trị** của module **DATA_CACHING**, bạn sẽ học cách gắn thông tin thời gian và phiên bản của nguồn dữ liệu vào giá trị cache. Sau bài này, bạn có thể:

- Phân biệt **thời điểm dữ liệu gốc được cập nhật**, **thời điểm ghi cache**, **thời điểm kiểm chứng dữ liệu** và **thời điểm entry hết hạn**.
- Giải thích vì sao **TTL không chứng minh dữ liệu còn mới so với nguồn**, và khi nào cần `sourceVersion`, `sourceUpdatedAt` hoặc ETag.
- Thiết kế cấu trúc value chứa dữ liệu và metadata (*cache envelope*) phục vụ kiểm tra độ mới.
- Lựa chọn cách kiểm chứng theo nhu cầu: kiểm tra thời gian, hỏi phiên bản nguồn, invalidation theo sự kiện hoặc làm mới nền có giới hạn.
- Xử lý nguy cơ cập nhật trễ ghi đè bản mới, sự kiện đến sai thứ tự và dữ liệu bị xóa.
- Áp dụng tư duy này với **Caffeine, Redis và Spring Cache**, đồng thời đo độ trễ, tải nguồn, mức dữ liệu cũ và dung lượng cache.

## 1. Vì sao có TTL rồi vẫn cần dấu thời gian hoặc phiên bản?

Giả sử hệ thống cache mô tả sản phẩm `SKU-123` với **TTL 5 phút**.

| Thời điểm | Sự kiện |
| --- | --- |
| 10:00:00 | Ứng dụng đọc sản phẩm từ database, phiên bản `41`, rồi lưu cache với TTL 5 phút |
| 10:01:00 | Người quản trị sửa mô tả trong database; phiên bản trở thành `42` |
| 10:02:00 | Người dùng yêu cầu đọc; cache vẫn còn hạn và trả phiên bản `41` |
| 10:05:00 | Entry có thể hết hạn theo TTL và lần đọc sau sẽ nạp lại từ nguồn |

Tại **10:02**, entry chưa hết TTL nhưng **đã cũ so với nguồn**. TTL giới hạn thời gian sống của bản sao; nó không tự phát hiện sự thay đổi tại database.

Khi hệ thống yêu cầu kiểm soát độ mới, có thể cần lưu thêm:

- **`sourceVersion`:** phiên bản dữ liệu tại nguồn khi tạo value, ví dụ `41`.
- **`sourceUpdatedAt`:** thời điểm dữ liệu gốc được cập nhật, nếu nguồn cung cấp đáng tin cậy.
- **`cachedAt`:** thời điểm entry được ghi vào cache.
- **`validatedAt`:** thời điểm gần nhất ứng dụng đã kiểm chứng bản sao còn khớp nguồn.
- **`expiresAt` hoặc TTL vật lý:** thời hạn sử dụng theo chính sách cache.

Những thông tin này trả lời **các câu hỏi khác nhau**. Một entry ghi cache lúc 10:02 có thể vẫn chứa dữ liệu gốc cập nhật lần cuối từ 09:00, hoặc đã cũ ngay trước khi ghi nếu luồng đọc lấy snapshot cũ. Ngược lại, bản sao được lưu từ 09:00 có thể vẫn chính xác lúc 10:02 nếu nguồn không thay đổi và đã được kiểm chứng.

**Quy tắc cốt lõi:** *entry còn tồn tại* không đồng nghĩa *value bằng trạng thái nguồn hiện tại*. Để khẳng định “đã kiểm chứng là mới” cần một tín hiệu từ nguồn hoặc một cơ chế duy trì nhất quán có bảo đảm rõ ràng.

## 2. Các loại timestamp và version cần phân biệt

| Trường | Nguồn tạo | Ý nghĩa | Không nên suy diễn |
| --- | --- | --- | --- |
| `sourceUpdatedAt` | Database/hệ thống sở hữu dữ liệu | Thời điểm nguồn ghi nhận lần cập nhật của value | Không chắc là thứ tự cập nhật tuyệt đối nếu clock hoặc độ phân giải không đủ |
| `sourceVersion` | Nguồn sở hữu dữ liệu | Mã phiên bản tương ứng với nội dung dữ liệu | Không phải mọi version đều là số để so sánh lớn/bé |
| `cachedAt` | Tiến trình hoặc dịch vụ cache khi lưu | Tuổi bản sao trong cache | Không cho biết nguồn đã thay đổi hay chưa |
| `validatedAt` | Thành phần kiểm tra với nguồn | Lần gần nhất xác nhận bản sao tương ứng phiên bản nguồn quan sát được | Không bảo đảm nguồn không đổi ngay sau khi kiểm tra |
| `expiresAt` / TTL | Chính sách quản lý cache | Khi nào bản sao hết hạn theo cơ chế đã chọn | Không chứng minh value vẫn đúng trước thời điểm hết hạn |
| `schemaVersion` | Ứng dụng/hợp đồng cache | Cách biểu diễn/giải mã value | Không biểu thị lần cập nhật nghiệp vụ của một bản ghi |

### 2.1. Hai chữ “phiên bản” mang nghĩa khác nhau

Ví dụ key:

```text
catalog:prod:product-detail:v3:sku-SKU-123
```

`v3` trong **key** thường là phiên bản **hợp đồng cache/serializer**. Còn `sourceVersion=42` nằm trong **value** là phiên bản của bản ghi sản phẩm trong database. Khi sửa mô tả, có thể tăng `sourceVersion` từ 41 lên 42 mà **không cần** đổi namespace `v3`.

Một `sourceVersion` dạng số tăng đơn điệu theo **từng bản ghi** giúp so sánh phiên bản mới/cũ trong cùng phạm vi. Tuy nhiên, không thể so `version=42` của sản phẩm A với `version=19` của sản phẩm B để kết luận sản phẩm nào mới hơn; đây là hai chuỗi phiên bản độc lập.

Nếu nguồn dùng **ETag** hoặc chuỗi hash nội dung, thông thường chỉ so **bằng/khác**; không giả định có thể xếp thứ tự `ETag-A < ETag-B`. Nếu nguồn dùng `updated_at` dạng timestamp, cần kiểm tra đồng hồ và độ phân giải trước khi coi nó là tín hiệu sắp thứ tự cập nhật.

### 2.2. Dùng cùng một nguồn sự thật cho metadata và dữ liệu

Đọc `product` và đọc `sourceVersion` bằng **hai truy vấn độc lập** có thể tạo cặp không nhất quán:

1. Đọc dữ liệu mô tả phiên bản 41.
2. Transaction khác cập nhật thành phiên bản 42.
3. Đọc riêng metadata và nhận version 42.
4. Lưu value phiên bản 41 nhưng gắn nhãn version 42.

Khi cần phiên bản tương ứng chính xác, hãy lấy **data và version từ cùng một snapshot nhất quán**, chẳng hạn một câu truy vấn hoặc transaction có mức cô lập thích hợp. Nguồn dữ liệu phải phát hành phiên bản sau khi cập nhật được commit theo quy tắc của hệ thống.

## 3. Thiết kế cache envelope

Thay vì chỉ lưu dữ liệu thô, có thể lưu một **envelope** chứa payload và metadata dùng để đánh giá độ mới.

Ví dụ JSON:

```json
{
  "schemaVersion": 3,
  "sourceId": "catalog-db",
  "sourceVersion": 42,
  "sourceUpdatedAt": "2026-12-05T03:01:00Z",
  "cachedAt": "2026-12-05T03:01:02Z",
  "validatedAt": "2026-12-05T03:01:02Z",
  "data": {
    "sku": "SKU-123",
    "title": "Bàn phím cơ",
    "locale": "vi"
  }
}
```

Tất cả timestamp ví dụ dùng **ISO 8601 UTC**. Dữ liệu nghiệp vụ thực tế và phiên bản nguồn cần có chung ngữ cảnh key, chẳng hạn `catalog:prod:product-detail:v3:sku-SKU-123:vi`.

| Thành phần | Khi nào nên lưu? | Chi phí/giới hạn |
| --- | --- | --- |
| `schemaVersion` | Khi có nhiều bản serializer hoặc triển khai song song | Cần quản lý tương thích khi đọc value |
| `sourceId` | Khi cần truy nguồn hoặc đọc nhiều kho dữ liệu | Là metadata, không tự xác minh tính đúng |
| `sourceVersion` | Khi nguồn cung cấp version đáng tin và cần so với phiên bản hiện tại | Cần cơ chế lấy version, xử lý cập nhật đồng thời |
| `sourceUpdatedAt` | Khi cần truy vết thời gian cập nhật từ nguồn | Độ phân giải/clock và cách cập nhật phải đáng tin |
| `cachedAt` | Khi cần đo tuổi bản sao | Chênh lệch đồng hồ giữa các node có thể gây sai số |
| `validatedAt` | Khi có cơ chế xác minh lại với nguồn | Cần định nghĩa rõ “xác minh” đã kiểm tra những gì |
| `data` | Luôn cần nếu cache kết quả đọc | Cần xác định dữ liệu được phép lưu và phân quyền |

Không phải mọi entry đều cần đủ trường. Với dữ liệu ít quan trọng, TTL ngắn và invalidation đã tin cậy có thể đủ; lưu thêm metadata nhưng không ai sử dụng chỉ làm tốn RAM và băng thông.

Metadata nên gắn **cùng một value và được ghi cùng nhau** nếu cần quan hệ nhất quán. Nếu đặt payload và version ở hai key riêng, một lần đọc có thể nhận payload và metadata từ hai thời điểm khác nhau, trừ khi có cơ chế giao dịch/snapshot phù hợp.

### 3.1. Mã Java biểu diễn envelope

Ví dụ Java 17+:

```java
import java.time.Instant;

public record CacheEnvelope<T>(
        int schemaVersion,
        T data,
        long sourceVersion,
        Instant sourceUpdatedAt,
        Instant cachedAt,
        Instant validatedAt
) {}
```

`CacheEnvelope<Product>` giúp ứng dụng đọc cả payload và thông tin phiên bản. Một `sourceVersion` kiểu `long` chỉ phù hợp khi **nguồn thực sự cung cấp số phiên bản tăng đơn điệu**. Nếu nguồn chỉ cung cấp ETag chuỗi hoặc timestamp, nên dùng kiểu dữ liệu đúng với tín hiệu đó, không ép sang số tùy ý.

## 4. Đánh giá độ mới: tuổi cache và trạng thái nguồn là hai phép kiểm khác nhau

Giả sử bây giờ là `now`:

```text
cacheAge     = now - cachedAt
uncheckedAge = now - validatedAt
sourceAge    = now - sourceUpdatedAt
```

- **`cacheAge`:** bản sao đã nằm trong cache bao lâu. Có ích cho TTL và đo warmup.
- **`uncheckedAge`:** đã bao lâu chưa kiểm chứng lại với nguồn. Có thể dùng để quyết định khi nào cần revalidate.
- **`sourceAge`:** thời gian từ lần cập nhật được nguồn ghi nhận. Không phải “độ trễ so với nguồn”: một bản ghi không đổi suốt năm qua vẫn có thể hoàn toàn mới theo trạng thái hiện tại.

Nếu app đọc database lúc 09:00 và kiểm chứng lại lúc 09:10 rằng version vẫn là 42, có thể cập nhật `validatedAt=09:10` mà không cần thay `sourceUpdatedAt` hoặc `sourceVersion`.

**Không có timestamp nội bộ nào tự nói được nguồn đã thay đổi sau lần kiểm chứng.** Nếu nghiệp vụ đòi tính đúng đắn tại thời điểm quyết định, phải dùng chiến lược đảm bảo nhất quán thích hợp tại nguồn hoặc xác minh lại theo hợp đồng rõ ràng.

### 4.1. Phân biệt TTL vật lý và ngân sách độ mới

Giả sử:

- Redis giữ entry tối đa **5 phút** (`TTL=300s`).
- Sản phẩm không được phép dùng bản chưa kiểm chứng quá **30 giây** (`maxUncheckedAge=30s`).

Tại mốc `10:01:00`, entry vẫn có thể còn TTL. Nhưng nếu `validatedAt=10:00:20`, ứng dụng thấy `uncheckedAge=40s` và cần kiểm chứng lại thay vì mặc định coi cache hit là đủ mới.

Ngân sách kiểm chứng 30 giây là một **chính sách tự đặt**, không phải bằng chứng bản sao luôn đúng trong 30 giây đó. Nếu dữ liệu được cập nhật ngay sau lần kiểm chứng, bản sao có thể cũ trong phần thời gian chưa kiểm chứng tiếp theo. Nên mô tả chính xác lời hứa với người dùng: “kiểm tra phiên bản tối thiểu mỗi 30 giây” khác với “dữ liệu luôn chính xác ở mọi thời điểm”.

### 4.2. Có thể dựa vào clock đến mức nào?

Với cache phân tán, `cachedAt` do instance A ghi và `now` do instance B lấy có thể bị sai lệch đồng hồ (*clock skew*). Những lưu ý:

- Lưu timestamp UTC rõ múi giờ; không dựa vào chuỗi giờ địa phương thiếu offset.
- Đồng bộ đồng hồ và theo dõi sai số; xử lý trường hợp `now < cachedAt` như tín hiệu bất thường thay vì âm thầm coi là còn rất mới.
- Dùng TTL do cache server/provider quản lý cho vòng đời entry; không tự thay thế mọi phép kiểm TTL bằng việc so đồng hồ ứng dụng.
- Với logic thời gian **trong cùng một tiến trình** (ví dụ đo khoảng thời gian), đồng hồ monotonic hữu ích hơn wall clock. Giá trị monotonic không dùng để so trực tiếp giữa các host.
- Với sự kiện nhiều nguồn, timestamp không bảo đảm thứ tự tuyệt đối nếu các đồng hồ hoặc độ phân giải khác nhau. Ưu tiên sequence/version do cùng nguồn sở hữu phát hành khi cần chống ghi lùi.

`sourceUpdatedAt` chỉ đáng tin nếu nguồn cập nhật trường này theo quy tắc nhất quán. Trường có độ phân giải giây có thể nhận cùng một giá trị dù có hai cập nhật trong một giây.

## 5. Các chiến lược kiểm tra độ mới

Không có một phương án tối ưu cho mọi domain. Chọn theo **mức độ chấp nhận dữ liệu cũ, chi phí truy cập nguồn và tải hệ thống**.

### 5.1. Chỉ dùng TTL và invalidation

Khi nguồn cập nhật ít và nghiệp vụ chấp nhận độ cũ giới hạn, ứng dụng có thể:

1. Dùng cache-aside với TTL.
2. Xóa entry khi sự kiện cập nhật xảy ra, nếu luồng cập nhật cho phép.
3. Để các lần miss nạp lại dữ liệu.

Cách này đơn giản nhưng phải đánh giá **sự kiện invalidation bị mất, trễ hoặc đến sai thứ tự**. TTL đóng vai trò giới hạn thời gian tồn tại của bản sao khi không có cập nhật. Nó không bảo đảm dữ liệu không cũ trước khi hết TTL.

### 5.2. Kiểm tra phiên bản nguồn khi cần (revalidation)

Với nguồn cung cấp version có chi phí đọc nhỏ, khi `uncheckedAge` vượt ngưỡng:

1. Đọc version hiện tại của cùng key ở nguồn.
2. Nếu **version bằng version cache**, giữ payload và cập nhật `validatedAt` theo quy tắc an toàn.
3. Nếu **version khác**, đọc lại dữ liệu và version từ snapshot nhất quán, rồi cập nhật cache.
4. Nếu đọc phiên bản bị lỗi, áp chính sách: từ chối sử dụng, fallback hoặc dùng stale có thời hạn nếu nghiệp vụ cho phép.

```mermaid
flowchart TD
    A[Nhận yêu cầu đọc] --> B{Có entry trong cache?}
    B -->|Không| C[Đọc data và version nhất quán từ nguồn]
    B -->|Có| D{Còn trong khoảng chưa cần kiểm chứng?}
    D -->|Có| E[Trả bản sao theo chính sách độ mới]
    D -->|Không| F[Đọc version hiện tại từ nguồn]
    F --> G{Version có khớp?}
    G -->|Có| H[Cập nhật validatedAt có điều kiện]
    H --> E
    G -->|Không| C
    C --> I[Chỉ ghi cache nếu không ghi lùi version]
    I --> J[Trả dữ liệu vừa đọc]
```

**Chi phí cần tính:** nếu kiểm tra version ở database cho *mọi* cache hit, hệ thống vẫn phát sinh một truy vấn nguồn cho mỗi request; mục tiêu giảm tải có thể không đạt. Nên cân nhắc khoảng kiểm chứng, cập nhật theo sự kiện, cache phiên bản chung có vòng đời phù hợp hoặc một dịch vụ metadata hiệu quả, tùy yêu cầu nghiệp vụ.

### 5.3. HTTP ETag / Last-Modified

Khi nguồn là HTTP API:

- **ETag** thường đại diện cho phiên bản của representation.
- Client gửi `If-None-Match` với ETag đã lưu; nguồn có thể trả `304 Not Modified` nếu representation chưa thay đổi theo điều kiện.
- Với `Last-Modified`, client có thể dùng `If-Modified-Since` khi nguồn hỗ trợ.

Ví dụ:

```http
GET /api/products/SKU-123 HTTP/1.1
If-None-Match: "product-42"
```

Nếu nhận `304`, ứng dụng có thể giữ payload cũ và ghi lại thời điểm đã kiểm chứng, tuân theo hợp đồng HTTP và header trả về. Nếu nhận `200` với representation mới, cập nhật data và ETag tương ứng. ETag thường là **mã opaque**: chỉ so khớp bằng/khác, không so thứ tự số học; ETag yếu/mạnh có ngữ nghĩa HTTP khác nhau, cần tuân thủ đúng yêu cầu so sánh.

`304` vẫn là một round trip mạng; kiểm chứng có thể tiết kiệm băng thông và serialization nhưng không mặc nhiên loại bỏ mọi chi phí truy cập dịch vụ nguồn.

### 5.4. Invalidation theo sự kiện kèm phiên bản

Nếu nguồn phát sự kiện sau khi commit:

```json
{
  "entityId": "SKU-123",
  "sourceVersion": 43,
  "eventType": "PRODUCT_UPDATED"
}
```

Consumer có thể invalidation hoặc làm mới key liên quan. Metadata phiên bản giúp nhận diện sự kiện trùng/lỗi thứ tự. Tuy nhiên:

- Sự kiện `v43` có thể đến trước `v42`. Không để một event cũ khiến cache đang chứa `v43` bị ghi đè bằng payload `v42`.
- Consumer cần chính sách khi **bỏ lỡ sự kiện**: TTL, đối chiếu định kỳ, hoặc cơ chế replay/reconciliation.
- Xử lý xóa phải đặc biệt chú ý: nếu entity bị xóa ở `v44`, một request nạp `v43` chạy chậm không được tạo lại value đã bị xóa.

Phiên bản chỉ giúp khi **nó cùng phạm vi và có quy tắc so sánh rõ ràng**. Sequence cục bộ của một partition không thể dùng để so trực tiếp với sequence thuộc partition khác nếu không có hợp đồng về thứ tự.

### 5.5. Làm mới nền và stale-while-revalidate

Một số ứng dụng dùng hai ngưỡng:

- **Soft TTL:** sau ngưỡng này kích hoạt revalidation/refresh.
- **Hard TTL / giới hạn stale:** sau ngưỡng này không phục vụ entry chưa được kiểm chứng, hoặc entry bị loại.

Khi vượt soft TTL nhưng chưa vượt hard TTL, có thể trả bản sao cũ **nếu nghiệp vụ cho phép** và chỉ một tác vụ nền làm mới. Điều này giảm request bị chặn bởi nguồn, nhưng người dùng vẫn có thể nhận dữ liệu cũ. Cần quy định hành vi khi nguồn lỗi hoặc làm mới kéo dài; không dùng stale vô hạn.

Một biểu diễn logic:

```text
validatedAt + softInterval   -> cần bắt đầu kiểm chứng/làm mới
validatedAt + maxStaleBudget -> ngừng dùng stale theo chính sách
cacheProviderTTL             -> lúc provider thực sự loại entry
```

Ba mốc không buộc phải trùng nhau. Nếu provider đã xóa entry trước thời điểm cần làm mới, ứng dụng không còn payload để phục vụ stale.

## 6. Tránh ghi lùi phiên bản khi có truy cập đồng thời

Một lỗi khó phát hiện xảy ra dù dữ liệu có `sourceVersion`:

| Thời điểm | Request A | Request B |
| --- | --- | --- |
| T1 | Bắt đầu đọc nguồn, thấy `v41` | |
| T2 | | Bắt đầu sau cập nhật, thấy `v42` |
| T3 | Đang chờ xử lý mạng | Ghi `v42` vào cache |
| T4 | Ghi trễ `v41` vào cache | |
| T5 | | Người dùng nhận `v41` dù `v42` đã từng được lưu |

Nếu chỉ `SET` theo kiểu ghi sau thắng, cache có thể **đi lùi**. Kiểm tra version ở ứng dụng rồi ghi bằng một thao tác tách rời cũng có thể mắc lỗi *check-then-act*.

### 6.1. Nguyên tắc cập nhật có điều kiện

Khi nguồn cấp **version số tăng đơn điệu theo key**, có thể đặt quy tắc:

```text
Chỉ thay entry hiện có nếu:
- Key chưa có, và dữ liệu ứng viên còn hợp lệ theo chính sách; hoặc
- incoming.sourceVersion > cached.sourceVersion.

Không ghi payload phiên bản thấp hơn.
Với cùng phiên bản, xác định rõ có cho phép làm mới validatedAt hay không.
```

Phép so và ghi cần **nguyên tử theo key** tại nơi lưu cache. Nếu dùng nhiều tầng cache hoặc nhiều node, bảo vệ một tầng chưa đồng nghĩa toàn bộ hệ thống không thể nhận payload cũ. Khi yêu cầu đúng đắn nghiêm ngặt, phối hợp với kiểm soát phiên bản và logic cập nhật ở nguồn dữ liệu có thẩm quyền.

**Xóa là một loại thay đổi:** nếu `v44` là phiên bản “đã xóa”, một entry tombstone/metadata phiên bản `44` hoặc cơ chế fencing thích hợp có thể ngăn tác vụ tải `v43` tạo lại dữ liệu. Chỉ `DEL` mà không ghi nhớ phiên bản xóa có thể không đủ để chống race tái tạo cache.

### 6.2. Minh họa Caffeine: cập nhật nguyên tử trong một tiến trình

Ví dụ Java dùng `asMap().compute` để lựa chọn version ngay tại key:

```java
import com.github.benmanes.caffeine.cache.Cache;

static <T> void putIfNewer(
        Cache<String, CacheEnvelope<T>> cache,
        String key,
        CacheEnvelope<T> candidate) {

    cache.asMap().compute(key, (ignored, existing) -> {
        if (existing == null
                || candidate.sourceVersion() > existing.sourceVersion()) {
            return candidate;
        }
        return existing;
    });
}
```

`compute` đảm bảo cập nhật có điều kiện theo key trong **cache object đang thao tác**; nó không đồng bộ các instance JVM khác nhau. Nếu có dữ liệu bị xóa, cần một cơ chế ghi nhớ version xóa hoặc điều phối khác; code trên chỉ minh họa đối tượng còn tồn tại.

### 6.3. Minh họa Redis: so version và ghi trong một script

Redis có thể thực hiện đoạn Lua nguyên tử tại server cho một key; ví dụ sau dành riêng cho envelope JSON có `sourceVersion` là số nguyên tăng đơn điệu:

```lua
-- KEYS[1]: cache key
-- ARGV[1]: envelope JSON mới
-- ARGV[2]: sourceVersion mới (số nguyên)
-- ARGV[3]: TTL tính bằng giây
local existing = redis.call('GET', KEYS[1])
if existing then
    local old = cjson.decode(existing)
    local oldVersion = tonumber(old.sourceVersion)
    local nextVersion = tonumber(ARGV[2])
    if not oldVersion or not nextVersion then
        return redis.error_reply('invalid sourceVersion')
    end
    if nextVersion <= oldVersion then
        return 0 -- bỏ qua bản cũ hoặc bằng version hiện tại
    end
end

redis.call('SET', KEYS[1], ARGV[1], 'EX', tonumber(ARGV[3]))
return 1
```

Đoạn script giả định value hiện tại là JSON hợp lệ cùng schema, version không vượt phạm vi số mà Lua có thể biểu diễn chính xác, TTL hợp lệ, và `ARGV[1]` có version đúng bằng `ARGV[2]`. **Trong production phải validate đầy đủ các giả định này**, tính cả tombstone và quyền thực thi. Đây là ví dụ cơ chế, chưa phải thư viện Redis hoàn chỉnh.

Script nguyên tử giúp ngăn ghi lùi giữa nhiều client ghi **cùng một Redis key**. Nó không sửa được tình trạng ghi lùi ở Caffeine L1 trên các instance hoặc lỗi nguồn phát phiên bản sai. Redis TTL còn có thể khiến metadata version biến mất sau khi key hết hạn; nếu tác vụ cũ vẫn chạy, cần thêm cơ chế chống “hồi sinh” dữ liệu tùy yêu cầu nhất quán.

## 7. Cách dùng với Caffeine, Redis và Spring Cache

### 7.1. Caffeine

Caffeine lưu dữ liệu trong tiến trình Java, rất phù hợp để gắn `CacheEnvelope<T>` vào value. Bạn có thể đặt `expireAfterWrite` để giới hạn tuổi vật lý, trong khi code ứng dụng kiểm tra `validatedAt` hoặc `sourceVersion` trước khi chấp nhận bản sao.

Ví dụ:

```java
Cache<String, CacheEnvelope<Product>> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .build();
```

`expireAfterWrite` quản lý thời gian tồn tại theo **lần ghi**; nó không tự so `sourceVersion` với database. Với nhiều instance, mỗi JVM có cache và đồng hồ riêng; phải có cơ chế thông báo thay đổi hoặc chấp nhận một cửa sổ dữ liệu cũ được định nghĩa rõ.

Nếu sử dụng loader/refresh, chú ý **request đến đồng thời**, kết quả async tải lại trễ và cách provider xử lý lỗi. Vẫn cần giữ quan hệ nhất quán giữa payload và metadata.

### 7.2. Redis

Redis cho phép nhiều instance đọc cùng bản envelope, với TTL do server quản lý:

```text
SET catalog:prod:product-detail:v3:sku-SKU-123:vi "<envelope-json>" EX 300
GET catalog:prod:product-detail:v3:sku-SKU-123:vi
TTL catalog:prod:product-detail:v3:sku-SKU-123:vi
```

Chuỗi `<envelope-json>` chỉ là placeholder cho JSON đã serialize. Một lần `SET ... EX` ghi payload/metadata cùng nhau và thiết lập TTL; nhưng **SET trực tiếp không tránh kết quả cũ ghi đè kết quả mới**. Khi nguồn có version monotonic và các writer cạnh tranh, cần thao tác cập nhật có điều kiện như script ở trên hoặc giải pháp tương đương.

Không đặt dữ liệu nhạy cảm vào key hoặc log metadata. Quyết định có mã hóa value, tách quyền truy cập hay không cần dựa trên phân loại dữ liệu. Metadata cũng chiếm RAM và băng thông; đo tổng kích thước serialized envelope trước khi chọn ngân sách bộ nhớ.

### 7.3. Spring Cache

Spring Cache có các annotation như `@Cacheable` và `@CacheEvict`, giúp quản lý cache phương thức. Ví dụ:

```java
@Cacheable(cacheNames = "product-detail-v3", key = "#sku + ':' + #locale")
public CacheEnvelope<Product> loadProduct(
        String sku, String locale) {
    return repository.loadWithVersion(sku, locale);
}
```

Mẫu này có thể cache cả dữ liệu và metadata. **Tuy nhiên, `@Cacheable` thông thường chỉ quyết định dựa trên lookup tại provider; nó không tự gọi database để so `sourceVersion` hay `validatedAt` ở mỗi hit.** Nếu cần revalidation theo thời gian, phải thiết kế luồng đọc/refresh riêng, cơ chế evict có điều kiện hoặc một lớp cache tùy biến.

Với Spring dùng Redis, có thể quy định TTL, serialization và prefix bằng `RedisCacheManager`. Với Spring dùng Caffeine, có thể cấu hình mỗi cache name theo chính sách riêng. Dù provider nào, cần bảo đảm key phản ánh tenant, locale và các tham số thay đổi kết quả. **Không lấy thời điểm lúc phương thức chạy gần đây nhất làm bằng chứng dữ liệu nguồn còn mới.**

## 8. Những trường hợp dữ liệu phức tạp cần đặc biệt chú ý

### 8.1. Kết quả tổng hợp từ nhiều nguồn

Ví dụ “trang chi tiết sản phẩm” ghép từ:

- Thông tin sản phẩm trong catalog (`catalogVersion=42`).
- Giá trong pricing (`priceVersion=15`).
- Số lượng tồn kho trong inventory (`stockVersion=108`).

Một trường `sourceVersion=42` không thể đại diện đầy đủ cho cả ba. Có thể lưu **version vector** hoặc một fingerprint đại diện cho bộ phiên bản:

```json
{
  "versions": {
    "catalog": 42,
    "pricing": 15,
    "inventory": 108
  },
  "validatedAt": "2026-12-05T03:10:00Z"
}
```

Cần biết phần nào của kết quả phụ thuộc từng nguồn để invalidation đúng. Nếu không thể chụp snapshot nhất quán giữa nhiều nguồn, tổ hợp version không tự tạo ra **giao dịch phân tán** hoặc bảo đảm dữ liệu nhất quán cùng một thời điểm.

### 8.2. Bản ghi không tồn tại và đã bị xóa

**Negative caching** có thể lưu kết quả “không tìm thấy” để giảm tải. Khi key chưa tồn tại được tạo mới, bản sao “không thấy” trở nên cũ. Nếu nguồn cho phép, có thể lưu tombstone hoặc trạng thái không tồn tại với version và TTL ngắn phù hợp.

Khi xóa một bản ghi đã tồn tại, chỉ xóa entry cache chưa chắc đủ nếu có yêu cầu đọc trước thời điểm xóa đang chạy chậm. Kết quả đọc cũ có thể ghi lại bản ghi. Với nghiệp vụ quan trọng, cần quy tắc version/fencing, kiểm soát thứ tự sự kiện hoặc xác minh tại nguồn ở thời điểm cần thiết.

### 8.3. Quyền truy cập và thay đổi ngữ cảnh

Dữ liệu có cùng version nhưng người dùng khác nhau **không nhất thiết được dùng chung cache**. Khi dữ liệu phụ thuộc tenant, vai trò, locale hoặc chính sách giá, key phải có phạm vi thích hợp; kiểm tra quyền vẫn cần được thực hiện khi phục vụ yêu cầu. `sourceVersion` chỉ cho biết trạng thái nguồn của **đúng đối tượng đã định danh**, không thay thế phân quyền.

### 8.4. Dữ liệu có yêu cầu đúng đắn tức thời

Số dư, quyền truy cập, xác nhận thanh toán và kiểm tra tồn kho tại thời điểm đặt hàng có thể yêu cầu xác minh hoặc thực hiện quyết định **tại nguồn có thẩm quyền** trong giao dịch. Không dùng timestamp cache để suy đoán “chắc chắn còn đúng” cho những quyết định đòi tính nhất quán nghiêm ngặt.

## 9. Kiểm thử và đo hiệu quả thực tế

Mục tiêu module DATA_CACHING không chỉ là giảm độ trễ hoặc nguồn tải; hệ thống phải **đúng, đủ mới và dùng bộ nhớ hợp lý**. Khi thêm envelope/version, hãy đo cả lợi ích và chi phí mới.

| Chỉ số | Điều cho biết | Lưu ý diễn giải |
| --- | --- | --- |
| **Cache hit ratio** | Bao nhiêu lookup tìm thấy entry | Hit chưa chắc là dữ liệu đủ mới |
| **Fresh hit ratio** | Bao nhiêu lookup trả entry đã vượt qua chính sách độ mới | Cần định nghĩa rõ “fresh” là chưa cần kiểm tra hay đã xác minh với nguồn |
| **Revalidation rate** | Số lần hỏi metadata nguồn/giây | Đọc version quá thường có thể giảm lợi ích cache |
| **Version mismatch rate** | Tỷ lệ kiểm chứng phát hiện phiên bản khác | Phản ánh dữ liệu thay đổi và hiệu quả của invalidation |
| **Stale served / stale duration** | Tỷ lệ/lượng thời gian đã phục vụ bản sao cũ | Chỉ đo chính xác nếu có đối chứng tin cậy từ nguồn |
| **Origin QPS** | Tổng truy cập đến database/API gốc, gồm cả kiểm tra version | Phải tính cả truy vấn metadata và tải lại payload |
| **p50/p95/p99** | Độ trễ trải nghiệm của người dùng | Revalidation đồng bộ có thể làm p99 tăng |
| **Memory, value size, eviction** | Chi phí envelope và áp lực dung lượng | Metadata có thể làm giảm số entry lưu được |

### 9.1. Ma trận tình huống cần kiểm chứng

| Tình huống | Hành vi mong muốn |
| --- | --- |
| TTL chưa hết nhưng version nguồn tăng | Phát hiện qua revalidation/event theo chính sách; không mặc định entry còn mới |
| Version không đổi sau revalidation | Giữ payload, cập nhật `validatedAt` theo quy tắc nhất quán |
| Clock ứng dụng lệch hoặc chạy lùi | Không coi timestamp âm là bằng chứng dữ liệu mới |
| Response phiên bản cũ đến sau response mới | Không ghi lùi payload đã lưu |
| Event cập nhật đến lặp hoặc sai thứ tự | Không làm hồi sinh phiên bản cũ |
| Nguồn xóa entity trong khi có request cũ đang nạp | Không khôi phục bản ghi cũ trái chính sách |
| Provider cache mất kết nối | Có timeout/fallback rõ ràng, không gây stampede không kiểm soát |
| Mở rộng thành nhiều instance/L1+L2 | Không áp dụng bảo đảm cập nhật nguyên tử của một tiến trình cho toàn hệ thống |
| Đổi schema cache | Phân biệt `schemaVersion` với `sourceVersion`, giải mã an toàn |

Nên chạy thử với workload đại diện, so sánh trước/sau có cùng mẫu lưu lượng. Đặc biệt quan sát sự kiện hot key hết hạn đồng loạt: một nghìn request cùng kiểm tra version vẫn có thể tạo **stampede ở nguồn metadata**. Có thể dùng single-flight, phân tán thời điểm refresh hoặc giới hạn revalidation đồng thời theo key khi phù hợp.

### 9.2. Thỏa thuận “độ mới” phải cụ thể

Thay vì ghi “cache luôn mới”, nên mô tả:

- **Bản sao được kiểm chứng tối thiểu mỗi 30 giây** trong điều kiện nguồn khả dụng.
- **Khi nguồn không khả dụng**, hệ thống có thể phục vụ dữ liệu cũ tối đa 2 phút **chỉ với domain cho phép**, sau đó trả lỗi hoặc chọn fallback.
- **Khi có sự kiện cập nhật**, mục tiêu là xóa/làm mới cache trong một khoảng xác định, có cơ chế phát hiện event bị bỏ lỡ.
- **Với thao tác giao dịch**, kết quả vẫn được đối chiếu tại nguồn có thẩm quyền.

Đây là **ví dụ hợp đồng vận hành**, cần được điều chỉnh theo SLA và mức rủi ro của domain. Một giá trị `validatedAt` cho phép đo “thời gian từ lần kiểm chứng”; để biết **độ cũ thực sự so với nguồn**, cần lấy mẫu hoặc đối chiếu phiên bản nguồn.

## 10. Bài tập tình huống

Dịch vụ `catalog` lưu một sản phẩm vào Redis với cấu trúc:

```json
{
  "sourceVersion": 41,
  "sourceUpdatedAt": "2026-12-05T03:00:00Z",
  "cachedAt": "2026-12-05T03:00:10Z",
  "validatedAt": "2026-12-05T03:00:10Z",
  "data": { "sku": "SKU-123", "title": "Bàn phím" }
}
```

Redis TTL là **300 giây**. Ứng dụng đặt ngưỡng phải revalidate nếu quá **30 giây** từ `validatedAt`. Lúc `03:01:00Z`, database commit bản cập nhật với `sourceVersion=42`. Một request khác ở `03:01:20Z` đọc cache.

**Câu hỏi:**

1. Tại `03:01:20Z`, TTL 300 giây của key ban đầu đã hết chưa? Entry có nhất thiết còn mới so với database không?
2. `uncheckedAge` lúc này là bao nhiêu? Ứng dụng nên làm gì theo ngưỡng revalidation 30 giây?
3. Giả sử việc hỏi version lúc `03:01:20Z` trả `42`. Có thể chỉ sửa `validatedAt` rồi giữ nguyên payload `v41` không?
4. Request A bắt đầu trước khi database cập nhật và đọc `v41` nhưng trả kết quả rất chậm; request B đọc `v42` rồi ghi cache trước A. Cần thao tác nào để A không ghi đè phiên bản mới?
5. Nếu nguồn dùng ETag `"rev-a7"` thay cho số tăng, có thể so sánh bằng toán tử lớn hơn để chọn bản mới không?
6. Nếu chỉ có hai loại dữ liệu là **mô tả sản phẩm** và **số dư tài khoản**, có nên áp cùng chính sách stale-while-revalidate không? Vì sao?

**Gợi ý đối chiếu:**

- Key lưu lúc `03:00:10Z` có thời gian tồn tại đến khoảng `03:05:10Z` nếu không bị eviction hoặc thay đổi TTL; tại `03:01:20Z` nó **còn trong khoảng TTL** nhưng đã cũ so với phiên bản 42.
- `uncheckedAge = 70 giây`, vượt ngưỡng 30 giây; cần kiểm tra nguồn theo chính sách, không tự coi đây là fresh hit.
- Nếu version hiện tại là 42 mà bản sao chứa 41, phải đọc lại **payload và version nhất quán** hoặc xử lý theo chính sách lỗi; đổi `validatedAt` đơn thuần sẽ gắn nhãn mới cho dữ liệu cũ.
- Cần so version và ghi **nguyên tử theo key**, hoặc một cơ chế fencing/invalidation tương đương; nếu có delete, cần xử lý tombstone/race tái tạo.
- ETag opaque thường chỉ hỗ trợ so **bằng/khác** theo HTTP; không có thứ tự số học để suy phiên bản mới hơn.
- Mô tả sản phẩm có thể chấp nhận độ trễ cập nhật có giới hạn; số dư trong quyết định giao dịch cần kiểm tra tại nguồn có thẩm quyền theo yêu cầu nghiệp vụ.

## Ghi nhớ

**TTL giới hạn tuổi của entry, còn phiên bản nguồn và lần kiểm chứng giúp đánh giá bản sao có còn phù hợp hay không.** Hãy phân biệt rõ `sourceUpdatedAt`, `cachedAt`, `validatedAt`, `sourceVersion` và `schemaVersion`; lưu chúng cùng payload khi có nhu cầu kiểm tra độ mới. Khi đọc lại, chọn chiến lược theo ngân sách stale và chi phí nguồn; khi ghi lại, kiểm soát cập nhật đồng thời để dữ liệu cũ không ghi đè bản mới. Caffeine, Redis và Spring Cache hỗ trợ lưu bản sao nhưng **không tự đưa ra bảo đảm mới/đúng cho mọi nghiệp vụ**. Chỉ coi cache có hiệu quả khi đồng thời đo được độ trễ, tải nguồn dữ liệu, mức độ mới, bộ nhớ và các tình huống lỗi.
