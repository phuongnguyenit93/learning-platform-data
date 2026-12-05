# Thiết kế cơ chế đối soát khi nguồn và cache lệch nhau

> **Chương:** Chiến lược ghi  
> **Module:** DATA_CACHING  
> **Mục đích:** Xây dựng quy trình phát hiện, phân loại và sửa sai lệch giữa nguồn dữ liệu có thẩm quyền và các tầng cache, để lợi ích giảm độ trễ và tải nguồn không đánh đổi bằng dữ liệu sai hoặc quá cũ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả những dạng **lệch dữ liệu** giữa database và cache: cache cũ, cache thiếu, cache thừa, sai phiên bản, sai phạm vi tenant, hoặc giá trị không tương đương về ngữ nghĩa.
2. Phân biệt **phát hiện lệch** bằng sự kiện thay đổi, kiểm tra khi đọc, lấy mẫu, hoặc quét đối soát định kỳ.
3. Thiết kế một cơ chế đối soát có **nguồn chân lý rõ ràng**, định danh phiên bản, thuật toán sửa an toàn, giới hạn tải và khả năng khôi phục.
4. Giải thích tại sao chỉ xóa cache hoặc viết lại giá trị không đủ để chống việc dữ liệu cũ quay trở lại khi nhiều yêu cầu đồng thời.
5. Áp dụng nguyên lý với **Redis, Caffeine và Spring Cache**, đồng thời theo dõi mức độ nhất quán, thời gian sửa và chi phí vận hành.

## 1. Đối soát cache là gì và vì sao cần thiết?

Giả sử hệ thống lưu tên sản phẩm ở PostgreSQL và giữ bản sao trong Redis để các API đọc nhanh hơn. Quản trị viên đổi tên sản phẩm, transaction PostgreSQL commit thành công, nhưng lệnh cập nhật Redis timeout. Một số request sau đó vẫn nhận tên cũ.

**Đối soát (reconciliation)** là quá trình xác định liệu trạng thái mà cache đang phục vụ có phù hợp với **trạng thái được công nhận bởi nguồn dữ liệu** và hợp đồng độ mới hay không; nếu không, hệ thống thực hiện một hành động có kiểm soát để đưa cache trở lại trạng thái hợp lệ.

Đối soát không nhất thiết luôn “ghi giá trị DB đè lên Redis”. Có lúc cách đúng là:

- **Invalidate** một entry cũ và để lần đọc tiếp theo nạp lại.
- **Refresh** entry với phiên bản mới từ nguồn.
- **Bỏ qua** vì lệch hiện tại vẫn nằm trong khoảng stale cho phép.
- **Cách ly hoặc bypass cache** khi không thể chứng minh giá trị an toàn.
- **Điều tra sai phạm vi key/permission**, thay vì sửa dữ liệu đơn lẻ.

Trong module DATA_CACHING, đối soát bổ sung cho cache key, TTL, eviction, invalidation và chiến lược ghi. Nó đặc biệt quan trọng khi cache phân tán, có nhiều replica hoặc một thay đổi đi qua nhiều hệ thống độc lập.

### Các khái niệm phải thống nhất

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Nguồn có thẩm quyền** (source of truth) | Nơi quyết định trạng thái nghiệp vụ hợp lệ; thường là database/transaction chính |
| **Bản cache** | Bản sao, projection hoặc kết quả dẫn xuất có thể nạp lại |
| **Độ mới** (freshness) | Khoảng cách từ thay đổi ở nguồn tới khi hệ thống phục vụ bản phù hợp |
| **Lệch** (divergence) | Cache khác nguồn theo những tiêu chí đang kiểm tra |
| **Hợp đồng nhất quán** | Cam kết cụ thể: ai được đọc bản nào, cũ tối đa bao lâu, ở thao tác nào |
| **Đối soát** | Phát hiện, ra quyết định và xử lý lệch theo hợp đồng |
| **Repair** | Hành động sửa một entry hoặc nhóm entry bị ảnh hưởng |

**Không phải mọi cache miss đều là lỗi.** Entry hết hạn hoặc bị eviction có thể là hành vi bình thường. Chỉ khi hệ thống mong đợi cache phải chứa một giá trị nhưng lại không có, ta mới phân loại là *missing entry cần điều tra hoặc làm nóng lại*. Ngược lại, một cache hit chưa chắc có nghĩa dữ liệu đúng.

## 2. Xác định chính xác thế nào là “lệch”

Giả sử nguồn trả về bản ghi:

```json
{
  "tenantId": "t-42",
  "productId": "p-17",
  "revision": 28,
  "name": "Bàn gỗ"
}
```

Cache có thể gặp nhiều tình huống:

| Trạng thái trong cache | Diễn giải | Hành động thường phù hợp |
| --- | --- | --- |
| Có bản cùng revision 28, nội dung tương đương | Đúng theo tiêu chí so sánh | Giữ entry |
| Có revision 27, nguồn là 28 | Cache cũ | Invalidate hoặc refresh, tùy yêu cầu |
| Không có key | Cache miss/eviction/TTL | Thường để read-through/load; không mặc định là lỗi |
| Có revision 29 trong khi nguồn là 28 | Trạng thái bất thường, có thể so sánh nhầm snapshot, reset version hoặc lỗi thứ tự | Điều tra; tránh ghi đè mù bằng bản 28 |
| Có revision 28 nhưng payload khác | Có thể lỗi serialization, projection hoặc dữ liệu không đồng nhất | Đối chiếu theo canonical schema và xác minh |
| Có key của tenant khác | Lỗi cách tạo key hoặc kiểm tra quyền, nguy cơ rò rỉ dữ liệu | Ngừng phục vụ entry, cô lập phạm vi, xử lý nguyên nhân gốc |
| Còn “not found” sau khi bản ghi mới được tạo | Negative cache lỗi thời | Invalidate/tăng version của biểu diễn vắng mặt |
| Còn bản ghi sau khi đã xóa ở nguồn | Stale delete hoặc loader cũ ghi lại | Invalidate hoặc tombstone có version |

Một cache có thể lưu **projection** (DTO, JSON) chứ không phải bản ghi DB y hệt. Khi đó tiêu chí đối soát phải được định nghĩa theo **kết quả mà API được phép trả**, không phải so chuỗi byte DB với byte cache một cách máy móc.

Ví dụ: nguồn có cột `updated_at` dùng quản trị nội bộ nhưng cache không lưu cột này; thiếu nó không có nghĩa cache sai. Ngược lại, thiếu `tenantId` hoặc một trường quyết định giá có thể khiến cache sai dù hầu hết nội dung vẫn trùng.

## 3. Bắt đầu bằng hợp đồng tính đúng đắn và độ mới

Trước khi viết một reconciliation job, trả lời những câu hỏi:

1. **Nguồn nào có thẩm quyền?** Database giao dịch, snapshot đã phát hành, một dịch vụ upstream hay tập sự kiện?
2. **Đơn vị đối soát là gì?** Một bản ghi theo ID, danh sách theo tenant/locale, tập rule hay kết quả tính toán theo version?
3. **Mốc thay đổi nào được công nhận?** Lúc transaction commit thành công, lúc snapshot được publish hay lúc upstream xác nhận revision?
4. **Độ trễ cho phép?** Sau mốc commit, bao lâu được phép còn thấy bản cũ?
5. **Hậu quả sai dữ liệu?** Chỉ sai nhãn hiển thị hay ảnh hưởng giá, tồn kho, phân quyền hoặc thanh toán?
6. **Làm gì khi không kiểm tra được nguồn?** Tiếp tục trả stale trong giới hạn, bỏ cache, trả lỗi hay chuyển sang chế độ chỉ đọc?

Ba ví dụ về mức độ cam kết:

| Dữ liệu | Hợp đồng ví dụ | Hướng đối soát |
| --- | --- | --- |
| Danh mục nhãn UI | Sau commit tối đa 5 phút có thể cũ | TTL kết hợp audit lấy mẫu và repair |
| Cấu hình tính phí | Mọi lượt tính mới phải thấy rule mới trong 5 giây | Invalidation/version theo sự kiện, theo dõi lag, chặn dùng bản vượt hạn |
| Hạn mức thanh toán | Quyết định không được dựa trên bản cache sai | Đọc/ghi có thẩm quyền với kiểm soát giao dịch; cache chỉ hỗ trợ luồng không quyết định |

Một job chạy 10 phút/lần **không thể tự chứng minh** hợp đồng 5 giây. Job định kỳ có thể là lưới an toàn để phát hiện sự kiện mất, còn đường cập nhật chính phải đáp ứng độ mới ngắn.

## 4. Nguồn gốc của sai lệch

Có nhiều nguyên nhân dù mỗi thành phần đều “hoạt động đúng” khi quan sát riêng lẻ:

- **Dual-write thất bại một phần:** DB commit rồi Redis update thất bại, hoặc cache được cập nhật trước DB rồi transaction rollback.
- **Thông báo thay đổi bị mất/chậm:** tiến trình chết sau DB commit; message broker chậm, consumer lỗi hoặc sự kiện bị bỏ sót.
- **Sự kiện đến sai thứ tự:** event revision 29 xử lý trước revision 28; bản cũ đè bản mới.
- **Loader cũ hoàn tất muộn:** cache miss đọc revision 28; trong lúc đó DB đã commit revision 29; loader ghi revision 28 sau khi cache vừa được sửa.
- **Nhiều tầng cache:** Redis L2 mới nhưng Caffeine L1 ở một replica vẫn có bản cũ.
- **Thay đổi schema/logic:** bản DTO từ ứng dụng phiên bản cũ vẫn còn trong cache; algorithm hoặc feature flag làm kết quả khác.
- **Key sai:** thiếu tenant/locale/quyền, encode nhập nhằng, hoặc trùng namespace giữa các nhóm.
- **Xóa dữ liệu:** cache còn payload sau DELETE; negative-cache vẫn nói “không tồn tại” sau INSERT.
- **Nguồn bên ngoài:** upstream đổi dữ liệu mà ứng dụng không biết mọi đường cập nhật.
- **Đồng hồ và TTL:** expiry và thời gian ứng dụng khác nhau; một số tầng cho phép stale fallback ngoài thời gian đã dự kiến.

```mermaid
flowchart TD
    A["Nguồn dữ liệu thay đổi"] --> B["DB commit / snapshot công bố"]
    B --> C{"Thông báo thay đổi tới mọi nơi?"}
    C -- "Có" --> D["Invalidation / version update"]
    C -- "Không hoặc trễ" --> E["Cache có thể lệch"]
    D --> F{"Loader hay writer cũ có thể ghi lại?"}
    F -- "Có" --> E
    F -- "Không" --> G["Cache ở trạng thái hợp lệ"]
    E --> H["Phát hiện lệch"]
    H --> I["Đối soát có điều kiện"]
    I --> G
```

TTL giới hạn vòng đời một entry, nhưng không sửa được key sai, không bảo đảm update thấy ngay và không bảo vệ tất cả race. Đối soát cần phối hợp với cách xây dựng key, invalidation và quản lý phiên bản.

## 5. Metadata cần thiết để đối soát an toàn

Nếu cache chỉ lưu payload, muốn so sánh với DB có thể phải đọc và tính lại toàn bộ dữ liệu. Khi có thể, nên gắn metadata rõ ràng, ví dụ:

```json
{
  "schemaVersion": 3,
  "tenantId": "t-42",
  "entityId": "p-17",
  "sourceRevision": 28,
  "projectionVersion": "product-detail-v3",
  "payload": {
    "name": "Bàn gỗ",
    "description": "..."
  }
}
```

Ý nghĩa các trường:

- `sourceRevision` là revision/sequence do **nguồn có thẩm quyền** cấp hoặc công nhận, thường tăng đơn điệu trong phạm vi entity.
- `schemaVersion` và `projectionVersion` xác định cách hiểu giá trị được lưu. Nếu đổi logic tạo DTO, phải xử lý các bản từ phiên bản cũ.
- `tenantId/entityId` giúp phát hiện key được tính nhầm; không thay thế kiểm tra quyền.
- `payload` là bản phục vụ đọc. Có thể kèm checksum của **biểu diễn canonical** khi việc so sánh payload tốn kém.

**Đừng dùng đồng hồ wall-clock của mỗi server làm “revision” nếu chưa có quy tắc đáng tin cậy.** Hai máy có thể lệch giờ hoặc event được xử lý chậm. Một `updatedAt` trong DB cũng không mặc định tăng đơn điệu khi có ghi đồng thời hoặc import lại dữ liệu. Nếu không có revision tốt, phải chọn cách đối soát khác và chấp nhận giới hạn đã ghi rõ.

Revision **theo entity** không đủ để so sánh hai kết quả tổng hợp từ nhiều bảng. Với danh sách danh mục, có thể cần version của một snapshot, thế hệ dữ liệu của tenant, hoặc tập revision phụ thuộc. Một revision đơn lẻ do app tự đặt có thể che giấu việc bảng phụ thuộc đã thay đổi.

## 6. Các cách phát hiện cache lệch nhau

Không có một bộ phát hiện duy nhất đáp ứng mọi tải và mọi mức độ đúng đắn.

### 6.1. Theo sự kiện thay đổi (event-driven)

Khi nguồn có một thay đổi đã commit, event chứa định danh đối tượng và revision. Consumer tính những key bị ảnh hưởng, rồi invalidate hoặc refresh.

```text
Database transaction
  -> commit record + outbox event
  -> event publisher
  -> consumer
  -> invalidate / repair affected cache keys
```

**Điểm mạnh:** phản ứng tương đối nhanh, không cần quét toàn bộ cache theo chu kỳ.

**Giới hạn:** phải có đủ event cho mọi đường ghi; delivery có thể trùng, trễ hoặc sai thứ tự. Với outbox, ghi event và dữ liệu nghiệp vụ trong cùng transaction giúp tránh mất ý định phát sự kiện do crash ngay sau commit, nhưng consumer vẫn cần xử lý replay idempotent và lag.

### 6.2. Kiểm tra khi đọc (read validation/read repair)

Ở một số request hoặc khi có nghi ngờ, ứng dụng đọc revision từ nguồn rồi so với bản cache trước khi trả. Nếu cache cũ, invalidate/refresh.

- Hữu ích cho dữ liệu yêu cầu độ mới chặt hoặc sau sự kiện nghi ngờ mất đồng bộ.
- Có chi phí đọc nguồn trong đường request; kiểm tra mọi lượt có thể làm mất phần lớn lợi ích giảm tải nguồn.
- **Read repair chỉ sửa key được đọc**, không thể phát hiện key chưa có request.

Khi có yêu cầu mạnh về tính đúng đắn, đường đọc có thể phải **bypass cache hoàn toàn** hoặc xác minh revision với nguồn mỗi lần. Đây là quyết định bảo đảm nghiệp vụ, không phải một tối ưu cache miễn phí.

### 6.3. Lấy mẫu đối chiếu (shadow comparison)

Lấy một tỷ lệ nhỏ request cache hit, đọc thêm dữ liệu nguồn trong nhánh giám sát rồi so sánh.

- Đo được tỷ lệ mismatch theo nhóm dữ liệu/tenant hoặc phiên bản.
- Không tăng chi phí nguồn cho **mọi** request.
- Có độ lệch mẫu: các key không được đọc, key lạnh hoặc tenant ít traffic có thể bị bỏ qua.
- Cần giới hạn tổng số shadow read để không gây sự cố DB khi lưu lượng tăng.

Để so sánh công bằng, ghi nhận **thời điểm và revision** của bản nguồn. Nếu nguồn đã thay đổi giữa lúc cache được trả và lúc shadow read, kết quả “khác” có thể là lệch ngắn hạn vẫn hợp lệ.

### 6.4. Đối soát định kỳ theo lô (scheduled audit)

Một job quét các key, entity hoặc snapshot theo trang; so sánh với nguồn, sửa phần lệch và lưu checkpoint để chạy tiếp.

- Phù hợp làm lưới an toàn cho event bị mất, dữ liệu bị lệch âm thầm hoặc hệ thống có nguồn ngoài.
- Cần giới hạn batch, request rate, concurrency, retry và mức tải cho từng tenant.
- Quét đồng thời DB và Redis **không cho một snapshot nguyên tử chung**. Nếu dữ liệu thay đổi trong lúc quét, phải có thuật toán xử lý race hoặc đối chiếu lại.

**Lưu ý:** Redis `SCAN` có thể duyệt không gian key theo từng đợt nhưng không phải snapshot ổn định, có thể thấy phần tử lặp hoặc bỏ qua một số thay đổi xảy ra trong lúc quét. Không dùng quét Redis làm bằng chứng duy nhất rằng “đã kiểm tra toàn bộ dữ liệu nguồn”. Quét theo bảng nguồn với cursor/revision được kiểm soát thường phù hợp hơn cho dữ liệu có cấu trúc.

### 6.5. Theo dõi tín hiệu bất thường

Các chỉ số như cache miss tăng đột biến, số event chờ xử lý, lỗi Redis, mismatch trong mẫu, TTL làm mới quá chậm, hay lượng stale trả cho người dùng giúp **phát hiện nghi vấn**. Chúng không thay thế phép so sánh bản nguồn với giá trị cache.

| Cách phát hiện | Tốc độ phát hiện | Chi phí | Khoảng trống thường gặp |
| --- | --- | --- | --- |
| Event-driven | Gần thời gian thực nếu pipeline khỏe | Theo số thay đổi | Event mất, xử lý lỗi hoặc sai phạm vi key |
| Read validation | Khi key được đọc và kiểm tra | Tăng đọc nguồn | Key không được truy cập |
| Sampling | Theo mức lấy mẫu | Có giới hạn cấu hình | Thiên lệch hot key |
| Periodic audit | Theo chu kỳ/batch | Có thể cao nếu quét toàn bộ | Phát hiện chậm, snapshot không đồng thời |
| Metric/anomaly | Tùy luồng metric | Thường thấp | Chỉ chỉ ra dấu hiệu, chưa chứng minh sai lệch |

## 7. Chọn cơ chế repair: xóa, làm mới, phiên bản hóa hay cách ly

Sau khi xác nhận có lệch, không nhất thiết phải ghi đè giá trị mới vào cache.

### Invalidate rồi nạp lại khi đọc

Đối với một key cũ, xóa entry để request sau load dữ liệu nguồn. Dễ triển khai và tránh việc job phải dựng DTO phức tạp.

**Điều kiện:** invalidation phải tới đúng tất cả key/tầng liên quan; loader cũ không được tái đưa bản đã lỗi thời vào cache. Nếu dữ liệu đọc nhiều, nhiều miss đồng thời có thể tạo cache stampede.

### Refresh giá trị mới

Job đọc dữ liệu có thẩm quyền, tạo projection và publish bản cache mới. Giảm cold miss sau repair, phù hợp hot key.

**Điều kiện:** snapshot được đọc phải còn mới khi publish; thao tác publish cần kiểm tra revision/thế hệ theo cách thích hợp. Nếu job đọc revision 28 rồi writer commit 29, job không được ghi 28 đè 29.

### Versioned key / generation switch

Lưu kết quả theo khóa có phiên bản:

```text
catalog:{tenantId}:{locale}:revision-28
catalog:{tenantId}:{locale}:revision-29
```

Reader cần lấy **phiên bản hiện hành** bằng cơ chế đủ tin cậy, rồi đọc key tương ứng. Bản cũ có thể hết hạn/evict; không được để reader tiếp tục sử dụng version cũ vượt hợp đồng độ mới.

Cách này giảm nguy cơ hai revision ghi đè cùng slot, nhưng làm tăng số key và cần quản lý lifecycle. Đặc biệt, nếu con trỏ “current version” cũng được cache sai, key versioned một mình không bảo đảm nhất quán.

### Bypass/cách ly cache khi nguồn hoặc cache bất thường

Khi mismatch ảnh hưởng đến giá, quyền truy cập hoặc tính đúng đắn cao, có thể chuyển một nhóm key sang đọc nguồn có thẩm quyền, tạm vô hiệu hóa caching hoặc trả lỗi theo hợp đồng. Phải giới hạn tải DB trong chế độ fallback và có điều kiện thoát rõ ràng.

## 8. Quy trình đối soát từng bản ghi an toàn

Giả sử nguồn là PostgreSQL, cache là Redis, mỗi sản phẩm có revision do DB tăng đơn điệu. Một reconciliation worker có thể dùng tiến trình khái niệm:

1. **Chọn phạm vi:** tenant, entity ID, projection version và danh sách key phụ thuộc; xác nhận quyền truy cập của worker.
2. **Đọc nguồn:** lấy bản dữ liệu hiện hành và revision được DB công nhận.
3. **Đọc cache:** lấy payload cùng metadata, phân biệt cache miss bình thường với entry lỗi/khác version.
4. **So sánh ngữ nghĩa:** xác minh tenant, entity ID, schema/projection version, source revision và các trường quan trọng.
5. **Quyết định:** giữ nguyên nếu phù hợp; invalidate nếu cache cũ; refresh nếu cần làm nóng; cách ly và cảnh báo nếu sai phạm vi/quyền.
6. **Ghi có điều kiện:** ngăn việc phiên bản thấp hơn ghi đè phiên bản cao hơn; dùng thao tác nguyên tử ở nơi cache và bảo vệ cả đường cache-loader.
7. **Xác minh kết quả:** đọc lại hoặc lấy mẫu kiểm tra theo mức độ rủi ro; lưu kết quả/attempt dưới dạng metric và audit log không chứa payload nhạy cảm.
8. **Retry hoặc escalations:** nếu nguồn/cache không truy cập được, lưu công việc có idempotency và backoff; không đánh dấu đã sửa khi chưa có bằng chứng.

```mermaid
flowchart TD
    A["Nhận event / chọn key audit"] --> B["Đọc revision + projection từ nguồn"]
    B --> C{"Nguồn đọc thành công?"}
    C -- "Không" --> X["Retry có giới hạn / cảnh báo; không suy diễn giá trị"]
    C -- "Có" --> D["Đọc metadata cache"]
    D --> E{"Cache cùng định danh + schema + revision hợp lệ?"}
    E -- "Có" --> F["Giữ nguyên; ghi nhận đã đối chiếu"]
    E -- "Không" --> G{"Loại lệch?"}
    G -- "Cũ hoặc thiếu" --> H["Invalidate / refresh có bảo vệ version"]
    G -- "Sai tenant, payload bất thường" --> I["Cách ly, cảnh báo, điều tra"]
    H --> J["Kiểm tra lại / theo dõi lag"]
    I --> J
    J --> K["Kết thúc có trạng thái cụ thể"]
```

Điều chỉnh theo thực tế: nếu key đang thiếu do eviction bình thường, không nhất thiết ghi lại ngay; nếu dữ liệu đã bị xóa, phép repair có thể là ghi tombstone/version hoặc xóa và chống việc dữ liệu cũ tái xuất hiện.

## 9. Race quan trọng: đối soát có thể làm sai dữ liệu lần nữa

Một lỗi tinh vi:

```mermaid
sequenceDiagram
    participant Job as Reconcile job
    participant DB as Database
    participant Writer as Writer
    participant Cache as Cache
    Job->>DB: Đọc sản phẩm revision 41
    DB-->>Job: Payload revision 41
    Writer->>DB: Commit revision 42
    Writer->>Cache: Publish revision 42
    Cache-->>Writer: OK
    Job->>Cache: Put revision 41 (đến muộn)
    Note over Cache: Nếu put mù, cache lùi về revision 41
```

**Không dùng mô hình “đọc DB → SET Redis” không điều kiện** khi có các writer hoặc loader đồng thời. Cần áp một hoặc nhiều hàng rào nhất quán:

- **Version comparison atomic:** chỉ cho phép ghi revision lớn hơn (hoặc bằng với nội dung tương đương) entry hiện tại, trên cùng thao tác nguyên tử trong Redis.
- **Versioned key:** mỗi revision có slot riêng; reader chọn revision được nguồn xác nhận.
- **Generation/fencing token:** công việc load/repair chỉ có quyền publish nếu vẫn thuộc generation còn hợp lệ.
- **Kiểm tra nguồn trước khi publish:** hữu ích nhưng kiểm tra riêng lẻ vẫn có race sau lần đọc đó; không dùng làm hàng rào duy nhất cho yêu cầu mạnh.
- **Bảo vệ mọi đường ghi cache:** writer, read-through loader, scheduled refresh, repair worker, event consumer đều phải tuân thủ cùng quy tắc.

### Trường hợp cache key đang trống

Ngay cả kiểm tra “chỉ ghi nếu revision không cũ hơn entry hiện có” vẫn có lỗ hổng:

1. Entry revision 42 bị eviction; cache hiện trống.
2. Event rất cũ revision 41 đến lại.
3. Logic so với entry trống cho phép ghi revision 41.
4. Reader có thể nhận bản cũ.

Để giải quyết, phải có **dấu mốc phiên bản tin cậy vẫn tồn tại sau eviction**, hoặc consumer luôn đọc revision hiện hành từ nguồn trước khi materialize; đồng thời read path phải có cơ chế không chọn revision cũ vượt hợp đồng độ mới. Một tombstone/version marker có TTL ngắn không phải hàng rào tuyệt đối sau khi nó hết hạn.

### Xóa bản ghi và tái tạo do loader cũ

Khi DELETE, revision của việc xóa cũng nên được công nhận. Nếu chỉ xóa key Redis mà không giữ thông tin phiên bản xóa ở đâu, loader đã đọc trước DELETE có thể put lại bản ghi vừa xóa. Version/tombstone, kiểm tra generation và điều phối read-loader giúp hạn chế hoặc loại bỏ race này.

Đối soát phải ưu tiên **đúng đắn trước**; một thao tác sửa chỉ được coi là thành công khi không mở ra đường đưa dữ liệu cũ quay lại.

## 10. Pseudocode: reconciler có kiểm soát trạng thái

Ví dụ sau mang tính thuật toán, không phải thư viện có sẵn. Các interface như `SourceRepository` và `VersionedCache` cần được ứng dụng hiện thực với quy tắc đúng đắn đã kiểm chứng.

```java
public enum RepairOutcome {
    MATCHED,
    CACHE_MISSING,
    INVALIDATED,
    REFRESHED,
    SOURCE_UNAVAILABLE,
    IDENTITY_MISMATCH,
    RETRY_REQUIRED
}

public RepairOutcome reconcile(ProductKey key) {
    // Đọc một snapshot có revision từ nguồn có thẩm quyền.
    SourceSnapshot source;
    try {
        source = sourceRepository.loadCurrent(key);
    } catch (TemporarySourceException e) {
        return RepairOutcome.SOURCE_UNAVAILABLE;
    }

    CacheEnvelope current = cache.peek(key);

    if (current == null) {
        // Có thể do TTL/eviction; không mặc định là lỗi dữ liệu.
        return RepairOutcome.CACHE_MISSING;
    }

    if (!current.keyIdentityMatches(key)) {
        // Không trả hay ghi đè mù dữ liệu có nguy cơ sai tenant.
        alertIdentityMismatch(key);
        return RepairOutcome.IDENTITY_MISMATCH;
    }

    if (current.isEquivalentTo(source)) {
        return RepairOutcome.MATCHED;
    }

    // Phương thức phải atomically xóa nếu entry HIỆN TẠI vẫn
    // có cùng identity/version được nhìn thấy; không xóa
    // revision mới do writer khác vừa publish.
    boolean removed = cache.invalidateIfSameEntry(key, current);

    return removed ? RepairOutcome.INVALIDATED
                   : RepairOutcome.RETRY_REQUIRED;
}
```

**Các giả định cần triển khai rõ:**

- `SourceSnapshot` có thể đại diện cả **bản ghi đã xóa**, với revision xóa phù hợp. Không dùng `null` mơ hồ để phân biệt “nguồn lỗi”, “không tồn tại” và “không có quyền”.
- `isEquivalentTo(...)` phải so sánh đúng semantics: schema, tenant, projection, revision và trường nghiệp vụ; không so byte dữ liệu có metadata không liên quan.
- `invalidateIfSameEntry` phải **nguyên tử** với điều kiện so sánh. Trong Redis có thể triển khai bằng thao tác server-side phù hợp; thao tác `GET → so → DEL` tách biệt có race. Với Caffeine, cần áp cơ chế so sánh-and-remove phù hợp với cache đang dùng.
- Ví dụ chủ động **invalidate** thay vì publish payload nguồn được đọc trước đó; điều này giảm một loại race, nhưng không thay thế hàng rào phiên bản trên **đường read-through load**.
- Để xử lý thực tế, cần retry/backoff, timeout, phân loại exception, metrics, idempotency và deadline.

Nếu chọn refresh, API publish cần điều kiện mạnh hơn `cache.put`, và khi cache trống vẫn phải kiểm soát khả năng các event hoặc snapshot cũ ghi lại như đã phân tích.

## 11. Redis: thao tác nguyên tử giúp tránh xóa nhầm bản mới

Giả sử Redis lưu cache envelope trong hash với các trường `revision` và `payload`. Để xóa *chỉ nếu* entry vẫn đang ở revision đã phát hiện lỗi, có thể dùng script Lua đơn giản:

```lua
-- KEYS[1]: khóa cache cụ thể, do ứng dụng tính và kiểm tra tenant
-- ARGV[1]: revision của entry cũ đã đọc
local current = redis.call("HGET", KEYS[1], "revision")

if current == false then
    return 0 -- key đã mất: không có gì để xóa
end

if current == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end

return 0 -- ai đó đã thay đổi entry: không xóa bản mới
```

Lệnh phía server giúp thao tác **kiểm tra rồi xóa** được xử lý nguyên tử đối với key này. Với Redis Cluster, script có nhiều key phải tuân thủ quy tắc hash slot; script trên chỉ dùng một key.

**Giới hạn của ví dụ:**

- So riêng `revision` có thể không đủ nếu hai loại projection hoặc generation dùng chung revision; nên tách namespace/kiểm tra thêm identity hoặc content token theo thiết kế thực tế.
- Script này không giải quyết dual-write DB–Redis, không tự ngăn loader cũ ghi trở lại sau khi xóa và không đảm bảo mọi L1 Caffeine đã invalidated.
- Nếu cache value không nằm dưới dạng Redis hash hoặc mã hóa theo JSON/binary, cần một giao diện thao tác tương thích; không áp dụng `HGET` cho key kiểu string.
- Có thể dùng một mã định danh entry (etag/version token) đại diện chính xác bản đã đọc thay vì so toàn bộ payload; phải định nghĩa cách mã này được cấp và không tái sử dụng nhầm.

Với hoạt động repair hàng loạt, ưu tiên các lệnh có độ phức tạp kiểm soát được, batch nhỏ và giới hạn rate. Không chạy `KEYS *` trên production để “đối soát toàn hệ thống”; ngay cả `SCAN` cũng cần kiểm soát tải và hiểu rằng nó không là snapshot bất biến.

## 12. Tầng Caffeine L1 và Redis L2: cần đối soát ở đâu?

Một kiến trúc nhiều tầng:

```text
API instance A --------> Caffeine L1 (A) ----\
API instance B --------> Caffeine L1 (B) -----+--> Redis L2 --> DB
API instance C --------> Caffeine L1 (C) ----/
```

Redis có thể đã đúng trong khi Caffeine ở instance B vẫn giữ bản cũ. Nếu job đối soát chỉ kiểm tra Redis với DB, kết quả có thể “đều đúng” nhưng người dùng vẫn nhận dữ liệu lỗi thời từ B.

**Cơ chế khả thi:**

1. Khi nguồn thay đổi, phát event invalidation có version tới **mọi** instance giữ L1.
2. Mỗi instance xử lý event idempotent, tránh event cũ ghi đè version mới; đồng thời duy trì TTL phù hợp như một lớp phòng vệ.
3. Nếu instance mất kết nối event, khi khôi phục phải có cách **resync generation/version** hoặc flush phạm vi cache có nguy cơ lỗi thời.
4. Đối soát cần đo trạng thái nhìn thấy từ từng tầng, hoặc ít nhất đo *stale served* tại request path thay vì chỉ trạng thái Redis.
5. Nếu cần freshness chặt mà không đảm bảo L1, cân nhắc bypass L1 cho nhóm dữ liệu đó hoặc dùng cơ chế xác nhận version trước khi đọc.

Lưu ý, “broadcast invalidate xong” không tự có nghĩa mọi instance đã nhận event. Hợp đồng độ mới phải định nghĩa cách xử lý instance chậm/offline và lúc người dùng vẫn có thể gửi request tới nó.

Spring Cache cung cấp cách gọi `@Cacheable`, `@CacheEvict`, `@CachePut` hoặc `CacheManager`, nhưng các abstraction này **không mặc định** thực thi outbox, revision fencing, đối soát nhiều tầng hoặc phát sự kiện liên instance. Các khả năng đó cần xây dựng ở service/provider phù hợp.

## 13. Đối soát dữ liệu tổng hợp và kết quả tính toán

Một entry có thể là kết quả tính toán:

```text
shipping-estimate:{tenant}:{zone}:{packages}:{rulesVersion}
```

Kết quả phụ thuộc bộ quy tắc `rulesVersion`. Nếu rule v17 là snapshot bất biến và thuật toán không đổi, entry theo v17 có thể vẫn đúng **cho v17** dù hệ thống đã chuyển sang v18. Đối soát nên xác nhận request hiện hành đang dùng version nào, thay vì xem mọi entry v17 là lỗi và quét xóa ngay.

Với cache kết quả truy vấn tổng hợp, ví dụ “danh sách sản phẩm đang mở bán theo tenant/locale”, trạng thái có thể thay đổi vì:

- Một sản phẩm được thêm/xóa.
- Trạng thái xuất bản thay đổi.
- Tên hoặc bản dịch thay đổi.
- Quyền hiển thị thay đổi.
- Logic lọc/sắp xếp hoặc schema projection thay đổi.

Vì vậy cần một **dependency map**: sự kiện nào ảnh hưởng key nào, version của toàn tập hoặc snapshot nào đại diện chính xác cho kết quả. Chỉ so revision của một bản ghi không đủ.

### Kiểm tra checksum có ích khi nào?

Nếu tính checksum từ bản nguồn và bản cache theo cùng **biểu diễn canonical**, nó có thể nhanh chóng phát hiện payload khác nhau. Tuy nhiên:

- Cần nhất quán kiểu dữ liệu, thứ tự field, cách chuẩn hóa số, Unicode và null.
- Một checksum giống nhau chỉ là bằng chứng theo sức mạnh thuật toán, không phải bảo đảm tuyệt đối.
- Hash của payload không chứng minh nó thuộc tenant, quyền truy cập hoặc revision đúng nếu những yếu tố này bị bỏ khỏi phạm vi so sánh.
- Với đối soát có hậu quả cao, dùng revision hoặc so sánh danh tính/ngữ nghĩa trực tiếp theo thiết kế.

## 14. Thiết kế job đối soát định kỳ chịu tải lớn

Không nên dùng một vòng lặp đọc toàn bộ DB và Redis trong một lần không giới hạn. Một job vận hành được cần có cấu trúc:

| Thành phần | Cách thiết kế |
| --- | --- |
| **Nguồn liệt kê đối tượng** | DB có chỉ mục hoặc feed snapshot, có cursor/partition rõ ràng |
| **Checkpoint** | Lưu tenant, phân vùng, cursor, mốc snapshot/generation đã xử lý |
| **Batch** | Chia trang với kích thước vừa phải, tránh transaction dài |
| **Throttling** | Giới hạn QPS tới DB/cache, số worker, số byte/giây |
| **Retry** | Exponential backoff có jitter cho lỗi tạm; giới hạn lần thử |
| **Idempotency** | Chạy lặp cùng key/event không làm nguồn đổi sai hoặc tái ghi bản cũ |
| **Giám sát** | Đếm scanned/mismatched/repaired/failed và độ tuổi backlog |
| **Dừng/tiếp tục** | Có checkpoint và cơ chế hủy an toàn để không bắt đầu lại toàn bộ |
| **Quyền/riêng tư** | Không đưa payload nhạy cảm vào metric label hoặc log rộng |
| **Khả năng mở rộng** | Có thể shard theo tenant hoặc khoảng ID, nhưng bảo vệ hot shard |

### Snapshot và race khi quét

Nếu job quét bằng cursor theo ID còn DB liên tục ghi, một trang có thể được đối chiếu trước khi bản ghi được cập nhật, trang khác lại sau cập nhật. Kết quả này **không phải snapshot nhất quán** trừ khi DB thực sự cung cấp snapshot và thuật toán dùng đúng.

Hai hướng:

- Dùng một **snapshot/version nhất quán** hoặc một mốc đọc được DB bảo đảm, nếu chi phí chấp nhận được.
- Chấp nhận quét best-effort, nhưng dùng revision ở từng entity, so sánh có điều kiện và cho phép sửa ở vòng kế tiếp.

Với mục tiêu freshness rất ngắn, scheduled scan chỉ nên là lớp giám sát/sửa lỗi bổ sung; event-driven invalidation hoặc version-aware read path vẫn là luồng chính.

### Ưu tiên đối soát có trọng số

Để giảm tải, có thể ưu tiên:

- Key có write gần đây nhưng thiếu xác nhận cập nhật cache.
- Hot key có tác động lớn đến nhiều request.
- Nhóm dữ liệu có yêu cầu độ mới nghiêm ngặt.
- Key đã xuất hiện mismatch trong sampling.
- Tenant vừa khôi phục sau sự cố event delivery.

Tuy vậy, tránh chỉ kiểm tra hot key: một key lạnh có dữ liệu sai liên quan quyền truy cập vẫn có thể nguy hiểm ngay khi được dùng lại.

## 15. Khi dữ liệu đã xóa hoặc không tồn tại

Đối soát chỉ dùng “DB trả null → xóa Redis” có thể chưa đủ. Cần phân biệt:

- **DB không có bản ghi vì đã xóa:** có thể có delete revision/tombstone.
- **DB không trả dữ liệu vì người đọc không được phép:** lỗi authorization, không đồng nghĩa không tồn tại.
- **DB lỗi/timeout:** không đủ dữ kiện để xóa cache hoặc kết luận record đã bị xóa.
- **Negative cache:** entry ghi “không có bản ghi” với TTL. Nếu bản ghi mới được tạo, entry âm phải được xử lý.

Ví dụ một sự kiện delete revision 30 có thể đến trước một sự kiện update revision 29 được replay sau. Nếu chỉ `DEL` key mà không có generation/version marker, event 29 có thể populate lại payload đã xóa.

Giải pháp có thể gồm tombstone có revision, versioned namespace và cơ chế kiểm tra nguồn hiện hành trước khi publish. Tombstone cũng có lifecycle: khi tombstone hết hạn, **một event cũ tới rất muộn** vẫn có thể gây tái xuất nếu đường publish không có hàng rào khác.

## 16. Độ tin cậy: sự kiện, retry và “đã sửa” nghĩa là gì?

Một hệ thống đối soát thực tế nên dùng trạng thái công việc rõ ràng:

```text
DETECTED
  -> QUEUED
  -> CHECKING_SOURCE
  -> REPAIRING
  -> VERIFYING
  -> RESOLVED / RETRY_PENDING / ESCALATED
```

Không nên tăng metric “repair success” chỉ vì đã gửi lệnh `DEL` hoặc `SET` đi. Thành công có thể có các mức:

1. **Lệnh được cache xác nhận:** thao tác trên key/tầng cụ thể thành công.
2. **Entry đã phù hợp khi kiểm tra lại:** metadata/revision đúng ở tầng được kiểm tra.
3. **Hợp đồng phục vụ đọc đã được bảo đảm:** các tầng và request path nằm trong độ mới/nhất quán yêu cầu.

Mức 1 không tự suy ra mức 3. Cần ghi rõ tiêu chí thành công trong dashboard và runbook.

### Đảm bảo event delivery

Transactional outbox thường tạo mô hình delivery **ít nhất một lần** khi triển khai có retry. Vì vậy consumer cần:

- Xử lý trùng event theo ID/revision.
- Không ghi lùi khi event đến sai thứ tự.
- Bỏ qua event cũ hoặc đọc lại current revision từ nguồn.
- Có dead-letter/quarantine cho bản tin lỗi không khôi phục được.
- Ghi nhận event lag, số lần retry, tuổi sự kiện cũ nhất và mốc checkpoint.
- Có cách replay an toàn sau khi sửa lỗi consumer.

Một event chỉ chứa “bản dữ liệu mới ở thời điểm tạo event” có thể đã cũ khi được replay; nếu dùng event để refresh cache, cần chống stale publish.

## 17. Giám sát, SLO và cảnh báo

Một cơ chế đối soát không có metric sẽ khó biết liệu cache đang sai hay chỉ tăng miss bình thường.

| Metric gợi ý | Diễn giải | Lưu ý |
| --- | --- | --- |
| `cache_reconcile_checked_total` | Số entry/snapshot được đối chiếu | Phân loại theo cache name, nhóm dữ liệu |
| `cache_reconcile_mismatch_total` | Số mismatch theo loại | Không gắn raw key/PII vào nhãn |
| `cache_reconcile_repaired_total` | Số repair đã qua tiêu chí xác nhận | Tách invalidate/refresh/bypass |
| `cache_reconcile_failed_total` | Số lần đối soát/repair lỗi | Phân nhóm source/cache/version/timeout |
| `cache_reconcile_backlog_age_seconds` | Tuổi công việc chờ lâu nhất | Phát hiện consumer/job tụt hậu |
| `cache_revision_lag` | Chênh lệch revision khi có thang đo hợp lệ | Revision tăng không đều nên có thể không đại diện thời gian |
| `cache_stale_age_seconds` | Thời gian từ commit đến thời điểm còn trả bản cũ | Cần đồng hồ/mốc đo đáng tin cậy |
| `cache_reconcile_duration_seconds` | Thời gian một đối soát | Đo p50/p95/p99 và tail |
| `cache_reconcile_source_qps` | Lưu lượng DB/upstream do job tạo | Giữ trong ngân sách nguồn |
| `cache_hit/miss/eviction` | Hành vi cache tổng thể | Không dùng hit rate làm thước đo đúng đắn |

Ví dụ SLO có thể kiểm chứng:

> 99,9% các thay đổi cấu hình đã commit được tất cả đường đọc có phục vụ cache phản ánh trong 10 giây; không dùng bản quá hạn trong thao tác có ảnh hưởng đến tính phí.

Muốn đo SLO này, cần biết **thời điểm commit**, **thời điểm entry hợp lệ được phục vụ** và mẫu đo đủ đại diện. Không thể chứng minh bằng riêng metric “Redis SET thành công”.

Cảnh báo phù hợp khi: mismatch tăng bất thường, backlog quá hạn, nguồn gần đầy connection pool do shadow compare, stale vượt giới hạn, hoặc một replica mất đồng bộ event lâu. Dashboard phải phân biệt độ trễ phát hiện, độ trễ xử lý và độ trễ thực sự người dùng nhìn thấy.

## 18. Đánh giá hiệu quả và chi phí của đối soát

Đối soát tạo thêm DB/API read, CPU, memory, băng thông và cache operations. Phải tính được **ngân sách đối soát** để không phá mục tiêu giảm tải nguồn dữ liệu.

Một phép tính minh họa:

- Hệ thống có 100.000 cache hit/giây.
- Nếu lấy mẫu 0,1% hit để đối chiếu với DB, số shadow read lý thuyết khoảng 100 lần/giây.
- Nếu mỗi lần đối chiếu tạo thêm 2 truy vấn DB, chi phí khoảng 200 truy vấn/giây trước khi xét retry, burst và query shape.

Đây là ví dụ giả định; tỷ lệ lấy mẫu thực tế phải dựa vào tải hiện có, khả năng DB, thời gian quan sát và độ rủi ro của từng nhóm. Lấy mẫu cố định theo phần trăm có thể tăng tải quá mức khi traffic tăng gấp nhiều lần. Cần một **global QPS budget** và cơ chế tạm dừng khi nguồn đang quá tải.

### Không đánh đổi hiệu năng lấy số liệu sai

Nếu job dùng một bản snapshot DB cũ để so với cache đã cập nhật mới, mismatch sẽ bị thổi phồng. Nếu cache payload đã được normalize khác DB, so raw JSON gây false positive. Nếu sampling chỉ tập trung hot key, mismatch rate không phản ánh toàn bộ key space. Phải ghi phạm vi thống kê và giả định của phép đo.

## 19. Kế hoạch triển khai theo giai đoạn

Quy trình phù hợp cho một nhóm dữ liệu:

1. **Đặc tả hợp đồng:** chọn nguồn có thẩm quyền, phạm vi key, dependency, giới hạn stale và mức độ hậu quả nếu sai.
2. **Gắn revision/schema metadata:** đưa vào bản ghi nguồn hoặc snapshot được công nhận, và cache envelope khi phù hợp.
3. **Chuẩn hóa đường write:** transaction DB, outbox/event nếu dùng, quy tắc invalidate/refresh và version fencing.
4. **Quan sát trước khi tự sửa:** triển khai shadow compare có giới hạn, phân loại mismatch, kiểm tra tỷ lệ false positive.
5. **Thử repair trong phạm vi nhỏ:** chọn một tenant/canary, thao tác invalidate có điều kiện, kiểm tra backfill và race.
6. **Bổ sung job định kỳ:** checkpoint/batch/throttling/idempotency, dùng làm lưới an toàn cho các trường hợp bỏ sót event.
7. **Mở rộng từng bước:** tăng phạm vi khi mismatch giảm và QPS/tail latency của DB còn trong ngân sách.
8. **Diễn tập sự cố:** tắt Redis, delay consumer, replay event cũ, crash sau DB commit, mất event ở một replica L1.
9. **Đặt SLO và runbook:** quyết định khi nào bypass cache, ai nhận cảnh báo, khi nào kích hoạt rebuild hoặc rollback.

**Quy tắc an toàn:** ban đầu chạy chế độ *detect-only* nếu có thể; chỉ bật tự động sửa sau khi đã xác nhận thuật toán phân loại, phiên bản và hành vi trước các race phổ biến.

## 20. Ví dụ tổng hợp: Redis L2, Caffeine L1 và cấu hình theo tenant

Một dịch vụ có kiến trúc:

- PostgreSQL lưu cấu hình hiển thị của mỗi tenant theo `tenantId + locale`, có `revision`.
- Ba instance API, mỗi instance dùng Caffeine L1.
- Cả ba cùng đọc Redis L2.
- Quản trị viên sửa cấu hình vài lần/ngày; API được đọc rất nhiều.
- Hợp đồng: sau commit tối đa **10 giây** mọi lượt đọc phải thấy cấu hình mới.

### Thiết kế đề xuất

**Đường ghi:**

1. Trong DB transaction, cập nhật revision và ghi outbox event.
2. Sau commit, cố gắng invalidate/refresh Redis có kiểm tra revision.
3. Consumer nhận event theo revision, thông báo L1 của từng replica; xử lý trùng và sai thứ tự.
4. Nếu một replica mất event, nó có cơ chế phát hiện generation đã thay đổi khi reconnect hoặc theo một nhịp kiểm tra đủ đáp ứng giới hạn 10 giây.
5. API chỉ báo mức “áp dụng xong” theo đúng định nghĩa về mức đồng bộ đã đạt; nếu chưa đầy đủ, trả trạng thái phù hợp và bảo vệ read path.

**Đường đọc:**

- Kiểm tra key đủ tenant/locale và authorization.
- Nếu L1 hợp lệ theo generation mới, trả nhanh.
- Nếu L1 stale hoặc chưa xác minh được trong giới hạn, bỏ qua/invalidate L1 và đọc Redis hoặc nguồn.
- Nếu Redis không có, load từ DB và populate có version guard để không viết lùi.

**Đối soát:**

- Shadow compare một tỷ lệ nhỏ các lần đọc có giới hạn QPS.
- Job định kỳ quét tenant/locale đã thay đổi gần đây và một mẫu các key còn lại.
- Khi thấy L1 lỗi thời nhưng Redis đúng, invalidate L1; khi Redis lỗi thời so với DB, invalidate/refresh Redis rồi thông báo L1.
- Ghi `reconcile_backlog_age`, `mismatch_by_layer`, `stale_age` và số lần repair thất bại.

**Điểm kiểm chứng:** phải chứng minh trong thử tải và fault injection rằng một instance mất event vẫn không tiếp tục trả cấu hình cũ quá 10 giây. Nếu đường đọc cho phép dùng L1 vô thời hạn mà không xác minh generation, thiết kế **không đáp ứng** cam kết đó dù Redis và job định kỳ đều hoạt động tốt.

## 21. Bài thực hành: thiết kế đối soát sau một sự cố

Một hệ thống bán hàng có:

- DB PostgreSQL là nguồn có thẩm quyền, mỗi sản phẩm có revision tăng đơn điệu.
- Redis cache thông tin sản phẩm và tồn kho hiển thị; Caffeine giữ thêm L1.
- Consumer outbox từng dừng 8 phút; sau khi khôi phục nhận các event cũ lẫn mới.
- Redis có 200.000 key; chỉ 15% key được đọc thường xuyên.
- Yêu cầu: tên sản phẩm được phép cũ tối đa 2 phút; tồn kho hiển thị được phép trễ 15 giây, nhưng **xác nhận đơn hàng** phải kiểm tra kho có thẩm quyền.

### Câu hỏi

1. Tại sao chỉ bật lại consumer và replay mọi event theo thứ tự nhận được chưa đủ?
2. Hãy phân loại rủi ro cho ba trường hợp: Redis revision 10/DB revision 12; Redis revision 14/DB revision 12; key đã bị eviction.
3. Chọn hai phương pháp phát hiện lệch bổ sung cho nhau và nêu giới hạn tải.
4. Thiết kế cách sửa mà không để event revision 11 ghi đè cache revision 12.
5. Nếu một bản ghi đã DELETE ở revision 13, làm sao ngăn loader đọc revision 12 trước đó tái tạo entry?
6. Muốn chứng minh giới hạn 15 giây cho tồn kho hiển thị qua L1/L2, cần đo mốc nào? Khi không thể bảo đảm, API nên làm gì?
7. Nếu job chỉ kiểm tra top 15% key, rủi ro nào còn tồn tại?

### Gợi ý đối chiếu

- **Replay:** event có thể trùng/sai thứ tự; cần idempotency và version guard, hoặc đọc current revision từ DB trước khi materialize.
- **Revision nhỏ hơn nguồn:** có dấu hiệu stale; invalidate/refresh theo hợp đồng. **Revision lớn hơn nguồn:** điều tra snapshot/version domain hoặc lỗi ghi, không ghi đè mù. **Key không có:** thường là cache miss hợp lệ do eviction.
- **Phát hiện:** event-driven gần thời gian thực + sampling hoặc scheduled audit có hạn mức DB QPS; scheduled audit toàn bộ key không thể tự đáp ứng SLA 15 giây.
- **Repair:** thao tác conditional theo revision/generation, bảo vệ cả writer, event consumer và read loader; khi entry trống phải dùng hàng rào phiên bản bền hơn việc so với cache hiện có.
- **DELETE:** dùng delete revision/tombstone hoặc versioned key cùng cơ chế không cho load cũ publish; tombstone hết hạn cần xét event đến muộn.
- **Đo:** từ lúc DB commit đến lần đọc thực tế trên từng replica trả bản hợp lệ; theo dõi stale-served và tạm bypass cache nếu không đạt độ mới. Chốt đơn luôn kiểm tra nguồn kho có thẩm quyền.
- **Chỉ kiểm hot key:** bỏ lọt key lạnh đang sai, đặc biệt khi quay lại sử dụng sau thời gian dài; cần kiểm toán mẫu hoặc toàn bộ theo lịch có ngân sách.

### Checklist nghiệm thu

- [ ] Đã định nghĩa nguồn chân lý, phạm vi key và sự khác nhau giữa cache miss với cache sai.
- [ ] Có revision/generation đáng tin cậy và so sánh được trong đúng phạm vi dữ liệu.
- [ ] Toàn bộ write, load, refresh, repair đều có quy tắc ngăn ghi lùi.
- [ ] Có chiến lược xử lý key bị xóa, negative cache và delete tombstone.
- [ ] Có cơ chế theo dõi nhiều tầng cache và instance bị mất event.
- [ ] Đối soát có giới hạn QPS, batch, retry, checkpoint và idempotency.
- [ ] Có tiêu chí xác nhận repair và metric về stale/mismatch/repair lag.
- [ ] Đã kiểm thử crash, replay event sai thứ tự, loader hoàn tất muộn và timeout Redis.
- [ ] Đã đo tải nguồn bổ sung do đối soát và tác động lên p95/p99 API.
- [ ] Có chế độ bypass/fallback an toàn khi không thể xác minh độ mới bắt buộc.

## Kết luận

Đối soát giữa nguồn và cache là một **cơ chế duy trì tính đúng đắn khi vận hành**, bao gồm phát hiện sai lệch, chọn hành động sửa, bảo vệ trước race và xác minh kết quả. Event-driven invalidation phản ứng nhanh; read validation hoặc sampling phát hiện lệch trên đường đọc; audit định kỳ bắt các trường hợp bị bỏ sót. Mỗi cách đều có giới hạn riêng, vì vậy cần chọn theo hợp đồng độ mới và ngân sách tài nguyên.

Thiết kế tốt không dừng ở “phát hiện sai thì ghi lại Redis”. Nó phải dùng đúng nguồn có thẩm quyền, revision/generation có nghĩa, cập nhật có điều kiện, quản lý dữ liệu đã xóa, phối hợp Caffeine/Redis/Spring Cache và quan sát được độ trễ sửa thực tế. Khi thực hiện đúng, đối soát giúp cache giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
