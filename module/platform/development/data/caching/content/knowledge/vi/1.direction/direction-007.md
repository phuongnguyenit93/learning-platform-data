# Phân biệt hiệu năng, độ mới dữ liệu và tính sẵn sàng

> **Chương:** Định hướng  
> **Module:** `DATA_CACHING`

## 1. Vì sao cần phân biệt ba mục tiêu?

Cache giữ lại kết quả đã tính hoặc đã đọc để phục vụ những lần truy cập sau mà không phải luôn gọi nguồn dữ liệu. Trong module **DATA_CACHING**, chúng ta học cách thiết kế cache nhằm giảm độ trễ và tải lên nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Ba mục tiêu cần được nói rõ ngay từ đầu là:

1. **Hiệu năng (performance):** người dùng nhận phản hồi nhanh đến đâu và hệ thống xử lý được bao nhiêu yêu cầu.
2. **Độ mới dữ liệu (freshness):** kết quả trả về phản ánh bản cập nhật gần nhất của nguồn dữ liệu đến mức nào.
3. **Tính sẵn sàng (availability):** hệ thống có tiếp tục phục vụ được một yêu cầu **đúng theo hợp đồng nghiệp vụ** khi một thành phần chậm hoặc hỏng hay không.

Ví dụ, trang sản phẩm hiển thị trong 15 ms nhờ Redis nhưng vẫn báo giá cũ sau khi giá đã thay đổi: **nhanh nhưng không đủ mới**. Khi cơ sở dữ liệu ngừng hoạt động, trang vẫn hiển thị mô tả từ cache: **có thể sẵn sàng cho mục đích xem thông tin**, nhưng giá và khả năng đặt hàng phải tuân theo quy tắc riêng. Ngược lại, kiểm tra tồn kho trực tiếp tại nguồn có thể đưa ra số lượng chính xác hơn nhưng làm tăng độ trễ và phụ thuộc vào nguồn.

Không thể kết luận một hệ thống có cache là “tốt” chỉ từ tỷ lệ cache hit cao. Cần xác định **nhanh đến mức nào**, **được phép cũ bao lâu**, và **điều gì được phép xảy ra khi nguồn gặp sự cố**.

## 2. Định nghĩa và cách đo

| Khía cạnh | Câu hỏi cần trả lời | Chỉ số điển hình | Ví dụ rủi ro |
| --- | --- | --- | --- |
| **Hiệu năng** | Một yêu cầu mất bao lâu; hệ thống chịu được lưu lượng nào? | Latency p50/p95/p99 (ms), requests/s, số truy vấn tới DB, CPU | Hit nhanh nhưng miss đồng loạt làm p99 tăng vọt |
| **Độ mới** | Bản cập nhật ở nguồn mất bao lâu để xuất hiện trong phản hồi? | Độ trễ cập nhật, tuổi bản ghi trong cache, tỷ lệ phản hồi vượt ngưỡng cũ cho phép | Cache trả giá hoặc trạng thái cũ dù vẫn còn TTL |
| **Tính sẵn sàng** | Yêu cầu có nhận được kết quả hợp lệ khi có lỗi không? | Tỷ lệ yêu cầu thành công theo hợp đồng, lỗi/timeout, thời gian gián đoạn | DB hỏng, cache hết hạn, dịch vụ không có đường dự phòng |

### 2.1. Hiệu năng: tốc độ và tải

**Latency** là thời gian từ lúc yêu cầu được gửi đến lúc nhận phản hồi. Với API, nên đo **đầu cuối của yêu cầu**, bao gồm tra cache, xử lý ứng dụng, kết nối mạng, truy vấn nguồn và tuần tự hóa dữ liệu. Thời gian `cache.get()` chỉ là một phần của độ trễ người dùng quan sát.

- **p50:** một nửa số yêu cầu có độ trễ không vượt quá giá trị này.
- **p95:** 95% yêu cầu có độ trễ không vượt quá giá trị này.
- **p99:** nhấn mạnh nhóm yêu cầu chậm nhất, thường gồm cache miss, tranh chấp khóa, lỗi mạng hoặc phải gọi nguồn.
- **Throughput:** lượng yêu cầu hoàn tất trong một đơn vị thời gian; cần đối chiếu với CPU, bộ nhớ, kết nối DB và tỷ lệ lỗi.

Giả sử API nhận **1.000 yêu cầu/giây**, tỷ lệ hit là **90%**, hit trung bình **5 ms**, miss trung bình **85 ms**. Nếu mỗi miss cần đúng một lần đọc DB và bỏ qua các nguồn tải khác, ước tính:

```text
Số lần đọc DB/giây ≈ 1.000 × (1 − 0,90) = 100
Latency trung bình ≈ 0,90 × 5 ms + 0,10 × 85 ms = 13 ms
```

Đây chỉ là **ước tính kỳ vọng trung bình theo hai nhóm hit/miss**, không phải công thức tính p95 hoặc p99. Không thể lấy p95 của hit và p95 của miss rồi nhân trọng số để có p95 toàn hệ thống. Khi lượng miss dồn trong một đợt hết hạn, hàng chờ DB và độ trễ đuôi có thể tăng rất mạnh dù hit rate trung bình cả ngày vẫn cao.

**Hiệu năng tốt** cần thể hiện ở độ trễ thực tế lẫn mức tải lên nguồn, trong điều kiện bình thường và khi tải tăng đột biến.

### 2.2. Độ mới: dữ liệu còn phù hợp với thời điểm hiện tại không?

Phân biệt ba khái niệm liên quan:

- **Độ mới (freshness):** dữ liệu được trả về gần với trạng thái nguồn mới nhất đến mức nào. Một cách đo là thời gian từ lúc thay đổi được ghi nhận ở nguồn đến lúc các lần đọc nhìn thấy thay đổi đó.
- **Tính nhất quán (consistency):** các lần đọc, ghi và các bản sao quan sát trạng thái theo những bảo đảm nào, chẳng hạn có bắt buộc thấy ngay lần ghi vừa hoàn tất hay không.
- **Tính đúng đắn nghiệp vụ (correctness):** phản hồi có phù hợp quy tắc của thao tác không. Ví dụ, số lượng tồn kho xấp xỉ có thể dùng để gợi ý trên trang danh mục nhưng **không đủ** để xác nhận đơn hàng.

**TTL (time to live)** là thời gian một entry được giữ trước khi bị coi là hết hạn theo chính sách cache. TTL **không đồng nghĩa** với cam kết “dữ liệu luôn mới trong khoảng đó”. Một bản ghi có thể cũ ngay sau khi được cache, vì nguồn đã thay đổi; cache cũng có thể đọc từ replica đang trễ so với nguồn chính.

Với cache có `expireAfterWrite = 60s`, không phục vụ dữ liệu sau khi hết hạn, nguồn đọc là nhất quán và không có cơ chế giữ stale, một bản cập nhật xảy ra ngay sau lúc cache được điền có thể chưa hiển thị cho đến gần **60 giây** sau. Đây là tình huống minh họa, **không phải bảo đảm tuyệt đối** trong mọi kiến trúc. Nếu dùng `expireAfterAccess` để gia hạn mỗi khi có lượt đọc, một khóa được truy cập liên tục có thể tiếp tục tồn tại rất lâu; nếu bật `stale-while-revalidate` hoặc `stale-if-error`, kết quả có thể được phục vụ sau mốc TTL “tươi”.

Cần định nghĩa **ngân sách độ cũ** cho từng loại dữ liệu, ví dụ: “Sau khi giá được cập nhật thành công, 99% lượt xem danh mục phản ánh giá mới trong 30 giây”; “Bước xác nhận thanh toán phải kiểm tra trạng thái có thẩm quyền, không dựa vào bản sao cache cũ”. Hai trường hợp dẫn đến cơ chế cache khác nhau.

### 2.3. Tính sẵn sàng: thành công theo hợp đồng, không chỉ trả HTTP 200

Tính sẵn sàng là khả năng hoàn thành yêu cầu được định nghĩa rõ. Một phản hồi thành công phải đáp ứng **độ tin cậy và độ mới mà nghiệp vụ chấp nhận**. Trả về HTTP 200 với số dư tài khoản sai không được tính là sẵn sàng cho thao tác chuyển tiền.

Cache có thể giúp dịch vụ vẫn trả dữ liệu đọc khi DB hoặc API nguồn tạm thời không truy cập được, **nếu** dữ liệu cũ còn nằm trong giới hạn được phép. Nhưng cache cũng là một phụ thuộc có thể hỏng: Redis mất kết nối, bộ nhớ đầy, cache miss khi nguồn đang ngừng hoạt động hoặc một đợt reconnect gây quá tải DB. Vì vậy phải xác định trước:

- **Fail open có kiểm soát:** cho phép đọc bản lưu cũ, kèm giới hạn tuổi dữ liệu, dấu hiệu dữ liệu cũ và phạm vi API được áp dụng.
- **Fail closed:** từ chối yêu cầu nếu không thể xác minh trạng thái mới cần thiết; thường phù hợp thao tác thanh toán, cấp quyền hoặc chốt tồn kho.
- **Graceful degradation:** trả một phần chức năng vẫn hữu ích, ví dụ xem nội dung sản phẩm nhưng vô hiệu hóa thao tác xác nhận đặt hàng khi không kiểm tra được tồn kho.

**Độ trễ thấp không đồng nghĩa với sẵn sàng cao**: một lỗi timeout có thể bắt nguồn từ quá tải, còn một phản hồi rất nhanh với dữ liệu không hợp lệ vẫn là thất bại về nghiệp vụ.

## 3. Dòng thời gian: cùng một cache, ba kết quả khác nhau

Giả sử `product:42` chứa giá **100.000 đ**, cache sử dụng TTL 60 giây và không có invalidation chủ động.

| Thời điểm | Sự kiện | Điều quan sát được |
| --- | --- | --- |
| `t = 0s` | Cache được điền giá 100.000 đ | Đọc rất nhanh; dữ liệu đang khớp nguồn |
| `t = 1s` | Nguồn cập nhật giá thành 120.000 đ | Cache có thể vẫn trả 100.000 đ: nhanh nhưng đã cũ |
| `t = 10s` | DB ngừng phản hồi | Hit cache vẫn phục vụ được trang xem sản phẩm; miss có thể thất bại |
| `t ≈ 60s` | Entry hết hạn | Đọc tiếp phải gọi DB; nếu DB vẫn hỏng, API có thể không sẵn sàng |

Tại `t ≈ 60s`, có ba lựa chọn thường gặp:

1. **Chỉ trả dữ liệu tươi:** từ chối yêu cầu khi không đọc được DB. Phù hợp với dữ liệu đòi hỏi xác nhận chính xác.
2. **Giữ bản cũ có hạn:** phục vụ bản lưu trong một khoảng bổ sung nếu nghiệp vụ cho phép; chấp nhận giảm độ mới để tăng tính sẵn sàng.
3. **Giảm chức năng:** vẫn hiển thị mô tả/tên sản phẩm đã lưu nhưng không cho phép mua hàng dựa trên giá hoặc tồn kho chưa xác minh.

Lựa chọn phải phụ thuộc vào ý nghĩa dữ liệu và hành động của người dùng, không chỉ vào việc Redis còn trả được giá trị.

```mermaid
flowchart TD
    A[Nhận yêu cầu đọc] --> B{Có bản cache đủ mới?}
    B -- Có --> C[Trả bản cache]
    B -- Không --> D[Đọc nguồn dữ liệu]
    D -- Thành công --> E[Cập nhật cache và trả kết quả]
    D -- Thất bại --> F{Có bản cũ và nghiệp vụ cho phép?}
    F -- Có --> G[Trả bản cũ có đánh dấu và giới hạn]
    F -- Không --> H[Trả lỗi hoặc giảm chức năng an toàn]
```

Sơ đồ là cách ra quyết định, chưa bao gồm đồng bộ luồng, giới hạn tải hoặc xử lý truy cập song song. Một thiết kế chạy thật cần xét thêm các yếu tố đó.

## 4. Đánh đổi phụ thuộc vào loại dữ liệu

Các con số dưới đây là **ví dụ để thảo luận thiết kế**, không phải tiêu chuẩn áp dụng cho mọi hệ thống.

| Trường hợp | Ưu tiên chính | Ngân sách độ cũ minh họa | Hành vi hợp lý khi nguồn lỗi |
| --- | --- | --- | --- |
| Mô tả và ảnh sản phẩm | Đọc nhanh, giảm tải | Vài phút | Có thể hiển thị bản cũ có giới hạn nếu được chấp nhận |
| Danh sách bài viết nổi bật | Nhanh và sẵn sàng khi tải cao | 30–120 giây | Có thể phục vụ danh sách cũ trong thời gian ngắn |
| Giá hiển thị trên danh mục | Cân bằng tốc độ và độ mới | Vài giây đến vài chục giây tùy cam kết | Có thể hiển thị kèm thời điểm cập nhật; giá đặt hàng phải xác minh lại |
| Tồn kho khi **xác nhận đơn** | Đúng đắn nghiệp vụ | Không dựa trên snapshot cache cũ | Từ chối hoặc chờ kiểm tra nguồn có thẩm quyền |
| Số dư và trạng thái chuyển tiền | Đúng đắn và xác nhận giao dịch | Không chấp nhận bản cũ để quyết định chuyển tiền | Fail closed hoặc chuyển sang quy trình xử lý có xác nhận |

Một thực thể có thể cần **nhiều chính sách cache theo mục đích sử dụng**. Số lượng tồn kho “còn hàng/đã hết” trên trang tìm kiếm không có cùng yêu cầu với bước trừ hàng trong giao dịch. Việc chia mục đích đọc thường rõ ràng hơn là dùng một TTL chung cho mọi API.

### Một bộ yêu cầu có thể kiểm chứng

Giả sử đội phát triển định nghĩa cho `GET /catalog/products/{id}`:

| Mục tiêu | SLO minh họa | Cách kiểm tra |
| --- | --- | --- |
| Hiệu năng | p95 của API ≤ 120 ms ở tải dự kiến | Đo độ trễ đầu cuối qua load test và production telemetry |
| Độ mới | 99% lần kiểm tra sau cập nhật phản ánh thay đổi trong ≤ 30 s | Đối chiếu version/thời điểm ghi của nguồn với phản hồi từ nhiều instance |
| Sẵn sàng | ≥ 99,9% yêu cầu đọc được đáp ứng đúng hợp đồng trong cửa sổ 30 ngày | Đo success theo quy tắc nghiệp vụ, bao gồm timeout và giới hạn stale |

Ba SLO này cần được **theo dõi riêng**. Cải thiện p95 bằng TTL dài có thể khiến SLO độ mới thất bại. Cho phép trả stale vô thời hạn có thể làm tỷ lệ HTTP 200 đẹp hơn nhưng không đáp ứng hợp đồng đã định nghĩa.

## 5. Các cơ chế cache ảnh hưởng đến từng mục tiêu ra sao?

### 5.1. Cache key và phạm vi dữ liệu

Key phải biểu diễn đầy đủ ngữ cảnh làm thay đổi kết quả, chẳng hạn `tenant`, định danh sản phẩm, ngôn ngữ, phiên bản schema hoặc phạm vi quyền truy cập. Nếu hai người có quyền khác nhau cùng dùng một key cho kết quả cá nhân hóa, cache có thể vừa **nhanh**, vừa **sai**, thậm chí làm lộ dữ liệu.

Ví dụ: `catalog:v2:tenant-17:vi:product-42` mô tả rõ hơn `product-42`. Không tự đưa thông tin nhạy cảm thô vào key hoặc log; thiết kế key còn phải cân nhắc độ dài, số lượng entry và cách vô hiệu hóa chúng.

### 5.2. TTL, invalidation và eviction

- **TTL:** thời điểm cache không còn xem entry là hợp lệ theo chính sách thời gian. TTL ngắn thường tăng độ mới kỳ vọng nhưng tăng miss và tải lên nguồn.
- **Invalidation:** xóa hoặc đánh dấu entry không hợp lệ khi nguồn thay đổi. Có thể giảm cửa sổ dữ liệu cũ so với chỉ chờ TTL, nhưng cần xử lý sự kiện thất lạc, thứ tự cập nhật và race condition giữa đọc/ghi.
- **Eviction:** loại entry vì thiếu dung lượng hoặc theo chính sách kích thước/tần suất truy cập (như LRU). Eviction **không có nghĩa dữ liệu đã cũ**; nó làm giảm hit rate và có thể tăng tải nguồn.

Ví dụ: cập nhật DB thành công rồi phát lệnh xóa key Redis. Nếu lệnh xóa thất bại, bản cũ vẫn tồn tại đến TTL hoặc lần sửa tiếp theo. Nếu nhiều ứng dụng có **cache local** riêng, việc xóa tại một instance không tự động xóa bản của các instance khác. Với các thao tác cần `read-your-writes` hoặc nhất quán mạnh, chỉ dùng TTL và xóa key đơn giản chưa đủ để cam kết.

**Dung lượng cũng tham gia vào đánh đổi:** tăng TTL để tăng hit rate có thể làm lớn bộ nhớ; eviction nhiều làm tăng miss; tăng sức chứa cache làm tăng chi phí. Cần đo kích thước dữ liệu, cardinality của key và tỷ lệ eviction thay vì tăng TTL theo cảm tính.

### 5.3. Chống cache stampede

Khi một hot key hết hạn, hàng trăm request có thể đồng thời miss và truy vấn DB. Hệ thống gặp **cache stampede**: hiệu năng và tính sẵn sàng cùng suy giảm dù trước đó cache hoạt động rất tốt. Một số biện pháp thường dùng:

- **Request coalescing / single-flight:** chỉ một luồng làm mới cùng một key; các luồng khác dùng kết quả đó hoặc chờ có giới hạn.
- **TTL jitter:** thêm biến thiên vào thời điểm hết hạn để nhiều key không hết hạn cùng lúc.
- **Refresh trước hạn:** chủ động cập nhật hot key khi còn hợp lệ; phải giới hạn số tác vụ làm mới.
- **Giữ stale trong giới hạn:** nếu hợp đồng cho phép, trả bản cũ tạm thời khi nguồn chậm hoặc lỗi, kèm giới hạn tuổi bản ghi và số lần thử lại.

Những kỹ thuật này không thay thế việc phân loại độ mới dữ liệu. Không được dùng stale để xác nhận một giao dịch cần kiểm tra trạng thái mới nhất.

### 5.4. Caffeine, Redis và Spring Cache đứng ở đâu?

| Công cụ | Vai trò thông dụng | Tác động cần nhớ |
| --- | --- | --- |
| **Caffeine** | Cache trong bộ nhớ **của một tiến trình** Java | Độ trễ rất thấp; mỗi instance có trạng thái riêng nên invalidation giữa các instance cần thiết kế bổ sung |
| **Redis** | Cache dùng chung qua mạng cho nhiều instance | Chia sẻ trạng thái thuận tiện hơn; phải xử lý độ trễ mạng, mất kết nối, eviction, TTL và quá tải Redis |
| **Spring Cache** | Abstraction dùng annotation/API để đọc, ghi, evict cache | Giúp thống nhất cách gọi cache; TTL, giới hạn dung lượng và phần lớn cơ chế lỗi phụ thuộc cache provider/cấu hình hoặc mã ứng dụng |

Chẳng hạn, `@Cacheable` của Spring giúp tái sử dụng kết quả đọc, còn `@CacheEvict` có thể xóa entry khi phương thức ghi thành công. **Chỉ thêm annotation không tự bảo đảm** TTL cụ thể, invalidation nhất quán trên mọi lớp cache, trả stale an toàn hoặc vận hành tốt khi cache mất kết nối. Các điều đó phải được thiết kế và kiểm chứng riêng.

## 6. Minh họa chính sách “tươi trước, cũ có hạn khi lỗi”

Đoạn giả mã sau làm rõ ba nhánh xử lý. Một entry được giữ đến **hard TTL** để có thể dùng khi nguồn lỗi; **soft TTL** ngắn hơn là thời gian được xem là còn tươi trong cache.

```text
readCatalogProduct(productId):
    key = makeKey(tenant, locale, productId)
    entry = cache.get(key)  # entry gồm value, fetchedAt, freshUntil
    now = clock.now()

    if entry != null and now < entry.freshUntil:
        return ok(entry.value, stale=false)

    try:
        fresh = source.getProduct(productId)
        cache.put(
            key,
            value=fresh,
            fetchedAt=now,
            freshUntil=now + 30s,
            hardTtl=5m
        )
        return ok(fresh, stale=false)
    catch SourceUnavailable:
        if entry != null
           and policy.catalogAllowsStale
           and now - entry.fetchedAt <= 5m:
            return ok(entry.value, stale=true, fetchedAt=entry.fetchedAt)
        return unavailable(503)
```

Ở trạng thái bình thường, request đọc nhanh khi entry còn trong `freshUntil`. Khi hết soft TTL, request thử đọc nguồn để cải thiện độ mới. Khi nguồn lỗi, bản cũ chỉ được dùng nếu API cho phép và **tuổi entry từ lúc được lấy về** chưa vượt giới hạn đã định.

Đây là **giả mã để giải thích chính sách**, chưa phải mã chạy production. Khi hiện thực cần giải quyết truy cập đồng thời, timeout, retry có giới hạn, cách giữ bản sau soft TTL, đồng bộ đồng hồ, phân biệt lỗi “không tìm thấy” và lỗi nguồn, cùng trường hợp ghi cache thất bại. Đặc biệt, giới hạn `now - fetchedAt ≤ 5m` chỉ giới hạn **tuổi bản cache**, **không chứng minh** nguồn không bị thay đổi trong 5 phút đó. Nếu yêu cầu giới hạn độ trễ cập nhật thực sự, phải đối chiếu version/thời điểm cập nhật hoặc có cơ chế invalidation và kiểm chứng tương ứng.

### Khi cache hoặc nguồn gặp lỗi

| Cache | Nguồn | Hướng xử lý |
| --- | --- | --- |
| Hoạt động | Hoạt động | Hit trả nhanh; miss đọc nguồn và làm đầy cache |
| Hỏng | Hoạt động | Có thể đọc nguồn theo đường dự phòng, đi kèm giới hạn lưu lượng để tránh dồn tải |
| Hoạt động | Hỏng | Chỉ phục vụ hit/stale nằm trong hợp đồng; miss không có dữ liệu hợp lệ thì báo lỗi hoặc giảm chức năng |
| Hỏng | Hỏng | Từ chối thao tác cần dữ liệu xác thực; chỉ dùng chế độ dự phòng đã thiết kế rõ |

Việc thêm cache như một thành phần mới cũng có thể **làm giảm** availability nếu mọi request chờ Redis timeout dài và không có đường xử lý lỗi. Timeout và circuit breaker cần phù hợp mức tải và tính chất endpoint.

## 7. Đo hiệu quả thay vì chỉ nhìn cache hit rate

Nên quan sát cùng lúc ba nhóm chỉ số trước và sau khi thêm cache, tại tải tương đương:

| Nhóm | Nên thu thập | Cảnh báo cần điều tra |
| --- | --- | --- |
| Hiệu năng | Latency p50/p95/p99 của API, hit/miss, DB QPS, số connection, CPU, throughput, eviction | Hit rate cao nhưng p99 tệ; eviction liên tục; DB QPS đột ngột tăng khi hết TTL |
| Độ mới | `sourceVersion` so với `servedVersion` trên mẫu kiểm tra, độ trễ lan truyền bản cập nhật, tuổi cache, lỗi invalidation | Cache trả version cũ quá ngân sách; một instance giữ dữ liệu cũ sau ghi |
| Sẵn sàng | Success theo hợp đồng, lỗi/timeout, tỷ lệ trả stale có kiểm soát, thời gian phụ thuộc mất kết nối | HTTP 200 vẫn trả dữ liệu quá cũ; failover dồn tải làm DB sập |

Một phép đo tối thiểu có ý nghĩa:

1. **Baseline:** thử cùng bộ request khi chưa sử dụng cache (hoặc đã tắt theo cấu hình thử nghiệm); ghi lại latency và DB QPS.
2. **Normal load:** bật cache; đo hit/miss, p95/p99, bộ nhớ và DB QPS; thay đổi dữ liệu nguồn để kiểm tra thời gian cache phản ánh bản cập nhật.
3. **Burst và key nóng:** tăng truy cập đồng thời ngay lúc entry hết hạn; xem có stampede, lỗi timeout hay không.
4. **Fault injection:** làm Redis chậm/ngắt kết nối hoặc cho nguồn lỗi trong môi trường thử nghiệm; kiểm tra endpoint nào được trả stale, endpoint nào phải báo lỗi, và giới hạn stale có được thực thi không.
5. **Kết luận theo từng SLO:** một phương án chỉ được coi là đạt khi không vi phạm yêu cầu độ mới và đúng đắn để đổi lấy chỉ số latency đẹp.

Để đo độ mới, gắn **version tăng dần** hoặc thời điểm cập nhật của nguồn lên bản ghi và đối chiếu trên lượt đọc kiểm tra. Chỉ đo `age` từ lúc cache được điền là chưa đủ để nhận biết dữ liệu đã lỗi thời so với nguồn.

## 8. Câu hỏi tự kiểm tra

**Tình huống A.** API có hit rate 98% nhưng mỗi lần hot key hết hạn, p99 tăng từ 40 ms lên 2 s. Nên kết luận gì?

**Gợi ý:** Hit rate trung bình không phản ánh các đợt miss đồng thời. Cần xem phân bố độ trễ, DB QPS theo thời gian, single-flight, TTL jitter và chính sách làm mới.

**Tình huống B.** Một giá sản phẩm đã thay đổi, nhưng Redis vẫn trả giá trước đó khi TTL còn 20 giây. Dịch vụ trả trong 3 ms và HTTP 200. Ba thuộc tính đang ở trạng thái nào?

**Gợi ý:** Hiệu năng tốt; độ mới chưa đạt nếu vượt ngân sách cập nhật; tính sẵn sàng chỉ đạt nếu hợp đồng endpoint cho phép trả giá cũ. Với bước thanh toán, cần xác minh giá có thẩm quyền.

**Tình huống C.** DB gián đoạn 3 phút. Nên bật `stale-if-error` chung cho mọi API không?

**Gợi ý:** Không. Cần phân loại mục đích dữ liệu: nội dung tham khảo có thể được phép phục vụ cũ có hạn; ghi giao dịch, xác nhận tồn kho và kiểm tra quyền quan trọng cần bảo đảm khác.

## Ghi nhớ

Khi thiết kế cache, hãy luôn phát biểu ba câu riêng biệt: **phản hồi phải nhanh đến mức nào, dữ liệu được phép cũ bao lâu, và khi nguồn không phục vụ được thì hệ thống được phép trả kết quả gì**. Từ đó mới chọn cache key, TTL, invalidation, eviction, cơ chế chống stampede, cache local bằng Caffeine, cache phân tán qua Redis hoặc tích hợp Spring Cache. Hiệu quả cuối cùng phải được chứng minh bằng độ trễ, độ mới thực tế và tỷ lệ yêu cầu hoàn thành **đúng hợp đồng nghiệp vụ**.
