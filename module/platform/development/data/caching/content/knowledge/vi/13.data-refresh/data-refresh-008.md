# Giữ bản cũ hay bỏ mục cache khi làm mới thất bại

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **refresh thất bại** với **dữ liệu nguồn đã thay đổi, bị xóa hoặc bị vô hiệu hóa**; từ đó quyết định giữ bản cũ, bỏ cache hay báo lỗi.
- Viết hợp đồng *stale-if-error* theo **loại dữ liệu, nguyên nhân lỗi, thời hạn cứng, quyền truy cập và mức nhất quán**.
- Thiết kế đường đọc với **soft TTL**, **hard TTL**, thời điểm nạp thành công cuối cùng và lịch thử lại độc lập.
- Giải thích vì sao xóa ngay sau một timeout có thể làm tăng **cache stampede**, còn giữ stale vô hạn có thể gây lỗi nghiệp vụ.
- Áp dụng quyết định này với **Caffeine**, **Redis**, **Spring Cache**, kể cả cache L1/L2 và nhiều instance.
- Ngăn một refresh chậm hoặc thất bại gây **ghi lùi phiên bản**, làm sống lại key đã invalidation hoặc gia hạn sai thời hạn bản cũ.
- Thiết kế test lỗi, retry/backoff, quan sát tỷ lệ stale, nguồn QPS, tail latency và ngân sách bộ nhớ để kiểm chứng chính sách.

## 1. Câu hỏi thực sự khi refresh bị lỗi

Trong module **DATA_CACHING**, cache giảm độ trễ và tải nguồn dữ liệu, nhưng bản sao phải được phục vụ theo hợp đồng về **tính đúng đắn, độ mới và dung lượng**. Khi một entry cần làm mới mà nguồn trả timeout hoặc HTTP 503, hai phản ứng thường gặp là:

1. **Giữ bản đang có**, có thể tiếp tục trả cho người đọc trong một khoảng được chấp thuận; sau đó thử refresh lại.
2. **Loại bỏ entry** và coi request tiếp theo là cache miss, buộc đọc nguồn hoặc trả lỗi.

Hai phản ứng đều có thể hợp lý trong những tình huống khác nhau. Quyết định không nên chỉ dựa vào ngoại lệ `TimeoutException` hay `500`, mà trước tiên phải trả lời:

> **Bản cũ còn được phép phục vụ không, trong bao lâu, cho ai và với mục đích gì?**

Giả sử trang giới thiệu một sản phẩm đang hiển thị mô tả từ 30 giây trước. Catalog service bị timeout khi refresh. Trả mô tả cũ thêm 90 giây có thể vẫn hữu ích. Nhưng nếu quyền truy cập của người dùng đã bị thu hồi hoặc giá thanh toán buộc phải được xác minh mới nhất, trả bản cũ có thể vi phạm nghiệp vụ dù cache còn TTL.

**Nguyên tắc trọng tâm:** một lần **không tải được giá trị mới** không tự chứng minh **giá trị cũ sai**; đồng thời, nó cũng không chứng minh **giá trị cũ vẫn an toàn để dùng**. Cần phân biệt sự không chắc chắn kỹ thuật với bằng chứng nguồn hoặc nghiệp vụ đã làm bản cũ mất hiệu lực.

## 2. Bốn kết quả refresh phải được xử lý khác nhau

| Kết quả tải nguồn | Có thể kết luận gì? | Phản ứng khởi đầu nên cân nhắc |
| --- | --- | --- |
| **Tải thành công, value hợp lệ và đạt phiên bản cần thiết** | Có dữ liệu mới đủ điều kiện dùng | Thay cache có kiểm soát; tính lại mốc soft/hard |
| **Lỗi tạm thời**: timeout, 5xx, giới hạn tốc độ | Chưa biết dữ liệu mới; lỗi không chứng minh bản cũ sai | Giữ stale **nếu** chưa quá giới hạn và được phép; retry có backoff |
| **Tín hiệu nguồn có thẩm quyền rằng bản cũ không hợp lệ**: xóa, thu hồi, hiệu lực kết thúc | Bản cũ không còn được phép phục vụ theo hợp đồng | Invalidate/bỏ bản cũ; dùng tombstone hoặc trạng thái thay thế hợp lệ |
| **Value mới không đáng tin**: sai schema, phiên bản thấp hơn floor, kết quả chưa sẵn sàng | Không được nhận value mới như một bản cập nhật hợp lệ | Không ghi đè cache; quyết định có trả bản cũ không theo deadline và chính sách |

Đặc biệt, **HTTP 404 không luôn tương đương “đã xóa có thẩm quyền”**. Một read replica bị trễ có thể chưa thấy record vừa tạo; một proxy có thể trả lỗi định tuyến; một yêu cầu không đủ quyền có thể che thông tin bằng 404. Cần hiểu nguồn, ngữ nghĩa API và độ tin cậy trước khi xóa dữ liệu cache dựa trên 404.

## 3. Soft TTL, hard TTL và thời điểm tải thành công cuối

Một chính sách rõ ràng thường có hai mốc:

- **Soft TTL:** sau mốc này nên thử refresh; bản cũ vẫn có thể được đọc nếu chính sách cho phép.
- **Hard TTL:** sau mốc này **không được phục vụ phiên bản ấy** theo hợp đồng; phải nạp mới, dùng fallback khác đã duyệt hoặc trả lỗi.

Ví dụ sản phẩm được tải thành công lúc **09:00:00**:

| Mốc | Thời điểm | Ý nghĩa |
| --- | --- | --- |
| `loadedAt` | 09:00:00 | Bản sao được tải thành công |
| `softExpiresAt` | 09:01:00 | Có thể bắt đầu làm mới nền |
| `hardExpiresAt` | 09:05:00 | Không trả bản đã nạp 09:00 nữa |

```text
09:00                  09:01                         09:05
  |----------------------|-----------------------------|
  | FRESH                | STALE-ELIGIBLE             | HARD-EXPIRED
  | Trả cache             | Có thể trả cache + refresh  | Không trả bản cũ
```

Tình huống refresh liên tục thất bại:

| Lúc request | Refresh gần nhất | Trạng thái bản 09:00 | Hành vi nếu mô tả sản phẩm được phép stale đến hard |
| --- | --- | --- | --- |
| 09:00:45 | Chưa cần | Fresh | Trả ngay |
| 09:01:20 | Lỗi timeout lúc 09:01:10 | Đã qua soft, chưa hard | Trả bản cũ; không refresh vô hạn |
| 09:03:00 | HTTP 503 lúc 09:02:50 | Vẫn trước hard | Trả bản cũ nếu không có invalidation và đến hạn retry mới |
| 09:04:59 | Vẫn chưa tải được | Còn dưới hard | Có thể trả stale hợp lệ |
| **09:05:00** | Vẫn chưa tải được | **Hard-expired** | Không trả bản 09:00; đọc nguồn hoặc xử lý lỗi |

**Không đặt lại `loadedAt` hoặc `hardExpiresAt` khi refresh thất bại.** Nếu làm vậy, một key có thể được sống thêm 5 phút sau *mỗi* timeout và tồn tại vô hạn khi nguồn liên tục lỗi.

Nếu refresh **thành công lúc 09:02:30**, mốc mới có thể là soft 09:03:30 và hard 09:07:30 theo chính sách “tính từ lần tải thành công cuối”. Nếu sản phẩm có **businessValidUntil=09:04:00**, thời hạn thực tế phải kết thúc không muộn hơn 09:04:00 dù lần refresh mới xảy ra.

### Tuổi cache khác độ mới của dữ liệu nguồn

`loadedAt` mới không đồng nghĩa snapshot mới hơn nguồn chuẩn. Nếu refresh đọc từ replica còn `sourceVersion=17` trong khi primary đã commit v18, value vừa nạp vẫn cũ. TTL chỉ cho biết **tuổi entry tại cache**, không tự chứng minh **độ trễ giữa cache và commit nguồn**. Với yêu cầu chặt, cần version, invalidation, đọc nguồn phù hợp hoặc đối soát.

## 4. Quyết định giữ hay bỏ theo nghiệp vụ

### 4.1. Dữ liệu có thể suy giảm chất lượng nhẹ

Ví dụ: mô tả sản phẩm, bài viết, số lượt xem, số liệu thống kê dùng để hiển thị. Nếu nguồn lỗi tạm thời, bản cũ chưa quá hạn và người đọc được phép thấy dữ liệu hơi trễ, **giữ stale** thường là lựa chọn hợp lý:

- Request hiện tại không phải chờ nguồn.
- Bản cũ vẫn hữu ích.
- Giảm các đợt cache miss đồng loạt.
- Có thời gian để nguồn hồi phục và refresh nền chạy lại.

Tuy nhiên vẫn cần biết **thời gian tối đa cho phép**, phạm vi tenant, locale, dữ liệu thuộc người dùng nào và tín hiệu invalidation nào phải làm mất quyền sử dụng stale ngay lập tức.

### 4.2. Dữ liệu tham gia quyết định giao dịch

Với tồn kho giữ chỗ, giá chốt đơn, số dư khả dụng hoặc hạn mức tín dụng, một bản cũ có thể dẫn đến kết quả sai. Không nên dùng chiến lược “giữ stale vì API nhanh” cho **bước quyết định**. Một UI có thể hiển thị thông tin tham khảo từ cache, nhưng Checkout/Inventory/Ledger cần xác minh và cập nhật tại nguồn có thẩm quyền.

### 4.3. Dữ liệu có hiệu lực hoặc quyền truy cập thay đổi

Một chứng nhận hết hạn, policy bảo mật mới, quyền truy cập bị thu hồi, hoặc dữ liệu đã bị xóa có thể yêu cầu **bỏ/không phục vụ** bản cache ngay khi có bằng chứng hợp lệ. Hard TTL dài không tự cho phép tiếp tục sử dụng dữ liệu đã bị tuyên bố không hợp lệ.

Khi một yêu cầu bị **401/403 theo kiểm tra quyền hiện hành**, không được trả cache cũ để “bù” cho việc người dùng không còn được phép truy cập. Nếu lỗi 401 đến từ **credential kết nối của service tới nguồn**, đó là lỗi hạ tầng khác, nhưng bản cache vẫn chỉ được trả nếu chính sách bảo mật và thời hạn cho phép.

### Ma trận chọn chính sách

| Đường đọc | Bản cũ khi timeout/5xx | Khi nguồn xác nhận xóa/hết hiệu lực | Sau hard TTL |
| --- | --- | --- | --- |
| Catalog mô tả | Giữ trong cửa sổ stale đã duyệt | Invalidate hoặc chuyển sang trạng thái xóa hợp lệ | Không trả stale cũ |
| Dashboard thống kê | Có thể giữ, ghi rõ thời điểm cập nhật | Tùy hợp đồng dữ liệu | Trả fallback/không khả dụng |
| Giá hiển thị | Chỉ khi cho phép, thông báo tính tham khảo | Invalidate; áp dụng quy tắc giá mới | Không coi stale là giá hiện hành |
| Giá chốt đơn | Không dùng stale để chốt | Xác minh lại Pricing | Từ chối/đợi nguồn |
| Tồn kho giữ chỗ | Không dùng stale để trừ kho | Dựa trên Inventory có transaction | Không giữ hàng dựa vào stale |
| Quyết định truy cập | Không bypass quyền bằng cache | Thu hồi theo chính sách bảo mật | Không trả dữ liệu không được phép |

## 5. Vì sao xóa cache ngay khi refresh timeout có thể gây stampede?

Giả sử một hot key được đọc 2.000 lần/giây. Refresh nền gặp HTTP 503. Nếu ứng dụng **xóa ngay key** sau lỗi, tất cả request tiếp theo có thể nhìn thấy miss và cùng nạp từ nguồn đang lỗi.

```mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant A as API
    participant C as Cache
    participant D as Nguồn
    A->>D: Refresh key nóng
    D-->>A: Timeout/503
    A->>C: DEL key vì refresh lỗi
    R1->>A: GET
    R2->>A: GET
    A->>C: Cache miss
    C-->>A: Không có bản sao
    A->>D: Load miss
    A->>D: Load miss
    Note over D: Dồn tải vào nguồn đang lỗi
```

Việc giữ bản cũ **trong giới hạn được phép** cho phép request tiếp tục hit, còn refresh có thể được **gộp theo key** và thử lại với backoff. Điều này giúp giảm *thundering herd* trong cửa sổ lỗi ngắn.

Ngược lại, nếu ứng dụng tiếp tục trả bản cũ **sau khi hard TTL đã hết** chỉ để tránh miss, nó đang đổi tính đúng của nghiệp vụ lấy hit ratio. Khi hard TTL tới, phải dùng single-flight, giới hạn truy vấn nguồn, circuit breaker, fallback được duyệt hoặc trả lỗi — **không lén kéo dài stale**.

## 6. Phân biệt stale-while-revalidate và stale-if-error

Hai khái niệm có liên hệ nhưng không trùng nhau:

| Chính sách | Khi nào áp dụng? | Nhiệm vụ chính |
| --- | --- | --- |
| **Stale-while-revalidate (SWR)** | Bản đã qua soft TTL nhưng vẫn hợp lệ trước hard; refresh đang chạy | Trả nhanh cho người đọc, refresh nền |
| **Stale-if-error (SIE)** | Lần tải mới gặp lỗi và bản cũ vẫn được phép dùng | Duy trì khả dụng trong sự cố đã định nghĩa |
| **Fail closed** | Không có bản đủ điều kiện hoặc chính sách không cho stale | Không trả value cũ; báo lỗi hoặc kiểm tra nguồn có thẩm quyền |
| **Fallback khác** | Nguồn lỗi, cache không hợp lệ | Trả giá trị thay thế đã được nghiệp vụ phê duyệt, *không giả rằng nó là bản cache mới* |

SWR có thể trả stale **ngay khi refresh bắt đầu**, chưa cần chờ refresh thất bại. SIE chỉ cho phép dùng stale **khi có lỗi tải mới**, theo cửa sổ và điều kiện đã xác định.

Một số hệ thống muốn cho phép stale-if-error **lâu hơn hard TTL bình thường**. Khi đó phải định nghĩa **hạn cuối phục vụ stale trong lỗi** mới, có phê duyệt nghiệp vụ và giới hạn tuyệt đối. Không được vừa công bố “không trả bản quá 5 phút” vừa thực tế trả bản cũ 30 phút trong lỗi mà không sửa hợp đồng.

## 7. Mô hình trạng thái của một entry khi refresh

```mermaid
stateDiagram-v2
    [*] --> Missing
    Missing --> Fresh: Load nguồn thành công
    Fresh --> SoftExpired: Qua soft TTL
    SoftExpired --> Refreshing: Bắt đầu refresh nền
    Refreshing --> Fresh: Nạp value mới hợp lệ
    Refreshing --> SoftExpired: Lỗi tạm thời; trước hard
    Refreshing --> Invalidated: Nguồn xác nhận không còn hợp lệ
    Fresh --> Invalidated: Invalidation bắt buộc
    SoftExpired --> Invalidated: Invalidation bắt buộc
    SoftExpired --> HardExpired: Qua hard TTL
    Refreshing --> HardExpired: Qua hard TTL
    Invalidated --> Missing: Không còn phục vụ value cũ
    HardExpired --> Missing: Không còn phục vụ value cũ
    Missing --> Missing: Nguồn lỗi; không có stale hợp lệ
```

**Trạng thái logic** và trạng thái lưu vật lý có thể khác nhau. Redis key có thể còn tồn tại một thời gian ngắn trong bộ nhớ trước khi dọn; Caffeine có thể dọn lazy. Quy tắc trả dữ liệu phải **kiểm tra deadline và invalidation**, không chỉ dựa vào việc object còn nằm trong RAM.

### Metadata cần thiết

Một envelope bất biến có thể chứa:

```text
CachedEnvelope<T>:
    value
    sourceVersion             # thứ tự do nguồn chuẩn cấp, nếu có
    schemaVersion             # định dạng value/key
    loadedAt
    softExpiresAt
    hardExpiresAt
    businessValidUntil        # nếu có hạn nghiệp vụ riêng
    generation                # nếu dùng namespace generation

RefreshState (theo key, riêng khỏi value):
    inFlight
    failedAttempts
    lastFailureReason
    nextRetryAt
```

**Để `RefreshState` tách khỏi thời hạn của bản sao**: một lần lỗi có thể đổi `nextRetryAt`, nhưng không được cập nhật `loadedAt` hoặc `hardExpiresAt`. Nếu cần lưu trạng thái retry giữa nhiều instance, phải thiết kế ranh giới Redis/session riêng và có hạn mức memory.

## 8. Thuật toán quyết định: giữ, bỏ hay trả lỗi

Pseudocode dưới đây thể hiện ranh giới chính sách tại đường đọc. `mayServeStale` phải bao gồm kiểm tra loại dữ liệu, quyền, thời hạn nghiệp vụ và ngữ cảnh request:

```text
get(key, callerContext):
    authorizeCurrentRequest(callerContext, key)
    now = clock.now()
    entry = cache.get(key)

    if entry == null:
        return loadRequiredWithSingleFlight(key, callerContext)

    if entry.isInvalidated or now >= effectiveHardDeadline(entry):
        cache.removeIfStillMatches(key, entry)
        return loadRequiredWithSingleFlight(key, callerContext)

    if now < entry.softExpiresAt:
        return entry.value

    if policy.mayServeStale(key, entry, callerContext):
        if retryBudgetAllows(key, now):
            scheduleOneRefresh(key, expectedGeneration=entry.generation)
        return entry.value

    return loadRequiredWithSingleFlight(key, callerContext)

onRefreshSuccess(key, newValue):
    validateSourceResult(newValue)
    newEntry = envelopeFromSuccessfulLoad(newValue)
    cache.putOnlyIfNotOlderAndGenerationCurrent(key, newEntry)
    resetRetryState(key)

onRefreshTransientFailure(key, cause):
    recordFailureAndBackoff(key, cause)
    # Giữ entry cũ nếu còn hợp lệ; không đặt lại hard TTL.

onAuthoritativeInvalidation(key, reason, version):
    recordMinimumValidVersionOrGeneration(key, version)
    cache.invalidateMatchingGeneration(key)
    # Không phục vụ bản cũ sau khi invalidation có hiệu lực.
```

Đoạn này là **pseudocode thiết kế**. `removeIfStillMatches` và `putOnlyIfNotOlderAndGenerationCurrent` cần thao tác có điều kiện/điều phối thực sự, tránh một worker đọc bản cũ rồi xóa nhầm bản mới hoặc ghi lùi value. Đừng sử dụng một loạt `GET` rồi `SET` không nguyên tử tại Redis và coi như đã giải quyết race.

### Khi load bắt buộc cũng lỗi

Nếu key chưa có, đã hard-expired hoặc bị invalidation bắt buộc, một lần tải mới có thể thất bại. Khi đó lựa chọn theo hợp đồng là:

- **Trả lỗi tạm thời** có timeout và retry hint phù hợp.
- **Trả fallback được phê duyệt**, ví dụ thông báo “dữ liệu chưa khả dụng” chứ không giả mạo dữ liệu gốc.
- **Đọc nguồn có thẩm quyền khác**, nếu thật sự đáp ứng version/độ mới theo yêu cầu.
- **Thất bại an toàn** đối với quyền truy cập, giao dịch tài chính, tồn kho.

Không nên dùng đường tải bắt buộc để tự động “móc lại” value cache đã bị tuyên bố không hợp lệ.

## 9. Lỗi tạm thời: giữ stale nhưng thử lại có giới hạn

Một nguồn bị lỗi 503 có thể thu hút hàng nghìn key cùng refresh lại. Nếu mỗi request qua soft TTL đều retry ngay, chính cơ chế làm mới gây **retry storm**.

### Ví dụ backoff

Giả sử delay cơ sở 250 ms, nhân đôi và có trần 30 giây:

\[
\operatorname{baseDelay}(n) = \min(30\,000,\;250\times 2^{n-1})\ \text{ms}
\]

Để tránh các worker đồng bộ cùng nhịp, thêm **jitter** ngẫu nhiên theo một quy tắc rõ (ví dụ toàn phần trong khoảng 0 đến delay). Đây là cấu hình để thử nghiệm, không phải giá trị mặc định phù hợp cho mọi cache.

| Mảnh ghép | Tại sao cần |
| --- | --- |
| **Single-flight theo key** | Các request cùng key không tạo nhiều tác vụ refresh |
| **Giới hạn refresh đồng thời toàn instance** | Nhiều key đồng loạt qua soft TTL không làm cạn thread/connection |
| **Queue có sức chứa hữu hạn** | Không tích tụ vô hạn công việc nền khi nguồn lỗi |
| **Retry budget** | Chặn retry quá số lần/tổng thời gian cho phép |
| **Exponential backoff + jitter** | Phân tán retry, giảm tải bão |
| **Timeout / cancellation** | Tác vụ bị treo không chiếm quyền refresh mãi |
| **Circuit breaker** | Khi nguồn đang lỗi diện rộng, ngừng làm mới vô ích theo ngưỡng |
| **Hard deadline độc lập** | Lỗi liên tục không làm entry stale sống mãi |

Nếu giá trị vẫn trong cửa sổ stale hợp lệ, một refresh bị bỏ qua do queue đầy **không nhất thiết phải xóa entry**. Có thể tiếp tục trả stale trong phạm vi, ghi nhận `refresh_skipped_due_to_capacity` và thử lại theo chính sách.

## 10. Không ghi đè bản mới bằng kết quả của refresh chậm

Đây là một lỗi khác với quyết định giữ hay bỏ sau lỗi nguồn: một refresh **có thể hoàn tất thành công về mặt network** nhưng bản dữ liệu nó đọc đã lỗi thời.

### Timeline điển hình

| Thời điểm | Refresh worker R | Writer W |
| --- | --- | --- |
| T1 | Đọc `product42` từ nguồn, được v17 | — |
| T2 | Bị pause sau khi đọc | Commit thay đổi sang v18 |
| T3 | — | Invalidate `product42` |
| T4 | R tiếp tục `SET cache = v17` | — |

Nếu R ghi vô điều kiện, entry v17 được **tái tạo sau khi đã invalidation**. Ngay cả khi tại T4 R gọi `GET` và thấy key trống, điều đó không chứng minh v17 hợp lệ.

```mermaid
sequenceDiagram
    participant R as Refresh R
    participant DB as Database
    participant W as Writer W
    participant C as Cache
    R->>DB: SELECT product42
    DB-->>R: version 17
    Note over R: Pause
    W->>DB: UPDATE + COMMIT version 18
    W->>C: DEL key
    R->>C: SET key = version 17
    Note over C: Stale refill nếu không có guard
```

Để giảm rủi ro:

- Gắn **`sourceVersion`** cho kết quả được tải và cache envelope.
- Giữ **mốc phiên bản tối thiểu/tombstone** hoặc **namespace generation** từ event invalidation, không chỉ so với value đang có.
- Ghi value theo **CAS/version check nguyên tử** ở nơi nhận ghi và đúng phạm vi tenant/key.
- Khi nguồn đọc là replica trễ, yêu cầu version đáp ứng mốc hoặc chuyển sang nguồn có thẩm quyền.
- Với quyết định không cho stale, đọc/kiểm tra nguồn trực tiếp thay vì coi retry cache là bảo đảm nhất quán.

Một Redis lease để giảm refresh trùng có thể hết hạn trong lúc worker pause; worker cũ vẫn có thể tiếp tục `SET`. TTL của khóa **không tự ngăn stale writer**. Cần version/generation/fencing phù hợp tại nơi nhận ghi.

## 11. Caffeine: giữ giá trị khi refresh lỗi nhưng vẫn có expiration

Caffeine là cache trong bộ nhớ của JVM. Khi dùng `LoadingCache` với loader thích hợp:

- `refreshAfterWrite` xác định entry đủ điều kiện refresh sau một khoảng từ lần ghi; thông thường việc làm mới được kích hoạt **khi entry được truy cập**, không quét tất cả key đúng thời điểm soft TTL.
- Khi refresh đang chạy, cache có thể tiếp tục trả bản hiện tại.
- Khi refresh gặp lỗi, Caffeine thường **giữ giá trị cũ** thay vì thay bằng kết quả lỗi; lỗi refresh được xử lý/log theo cơ chế thư viện.
- `expireAfterWrite` vẫn là chính sách expiration khác: entry hết hạn **không được dùng mãi** chỉ vì refresh thất bại.

Ví dụ:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> productCache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .refreshAfterWrite(Duration.ofSeconds(60))
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build(key -> catalogRepository.load(
            key.tenantId(), key.productId()));

ProductView view =
    productCache.get(new ProductKey("tenant-9", 42L));
```

Ở đây `ProductKey` và `ProductView` do ứng dụng định nghĩa. Ví dụ cho thấy **cấu hình refresh và expiration khác nhau**, không tự giải quyết đầy đủ mọi điều kiện nghiệp vụ:

1. Caffeine không tự biết một phiên bản đã bị thu hồi, nguồn đã commit thay đổi hay quyền truy cập đã đổi; invalidation vẫn cần được thiết kế.
2. Nếu loader đọc replica chậm, refresh có thể thành công nhưng ghi lại sourceVersion cũ; có thể cần kiểm tra version tại loader hoặc service.
3. Nếu entry bị eviction do `maximumSize` trước hard TTL, bản stale không còn để phục vụ; fallback phải xử lý cache miss.
4. Caffeine ở instance A không đồng bộ tự động với Caffeine ở B.
5. Muốn **hard deadline tuyệt đối theo nghiệp vụ**, có thể cần metadata và kiểm tra ở đường đọc ngoài thời hạn mặc định của provider.

**Không nhầm `expireAfterAccess` với tuổi cứng từ lần tải thành công**: expire-after-access có thể kéo dài đời entry sau mỗi lần hit. Chỉ dùng cơ chế ấy để đặt giới hạn stale có thể khiến key nóng sống lâu quá mức nghiệp vụ.

## 12. Redis: giữ key cũ không có nghĩa kéo dài TTL

Redis hỗ trợ TTL vật lý cho cache key, ví dụ:

```redis
SET catalog:v3:t9:product42 "<serialized-envelope>" EX 300
```

Một envelope có thể lưu:

```json
{
  "sourceVersion": 18,
  "value": {
    "productId": 42,
    "name": "Áo khoác",
    "description": "Chống gió"
  },
  "loadedAtEpochMs": 1790000000000,
  "softExpiresAtEpochMs": 1790000060000,
  "hardExpiresAtEpochMs": 1790000300000
}
```

Lưu ý các mốc số trong JSON là ví dụ cấu trúc, không phải timestamp gắn với mốc 09:00 trong bảng trước.

### Phản ứng với refresh timeout

Nếu Redis vẫn còn key và envelope chưa qua hard deadline, một lần timeout khi tải Catalog **không bắt buộc phải chạy `DEL`**. Giữ key nguyên như cũ giúp tránh miss và không đổi expiry; chỉ cập nhật retry metadata riêng.

**Không gọi `EXPIRE key 300` mỗi khi refresh lỗi**, vì thao tác ấy có thể kéo dài TTL vật lý mà giá trị chưa được tải lại từ nguồn. Nếu chỉ metadata hard không thay đổi nhưng TTL Redis bị gia hạn, đường đọc cần kiểm tra hard deadline; tránh dựa vào một phía.

Nếu Redis đã xóa key do hết TTL hoặc eviction, ứng dụng **không thể trả stale từ key ấy**. Muốn có một kho stale dự phòng riêng, cần thiết kế thời hạn riêng, quyền và rủi ro không nhất quán; không tự tạo một key vô hạn TTL cho mục tiêu “có fallback”.

### Redis Cluster, bộ nhớ và nhiều instance

- Từng Redis node/shard có hạn mức memory; một cache đầy có thể eviction bản cũ trước khi hard TTL đến.
- Với cache L1 Caffeine + L2 Redis, Redis đã evict không đảm bảo Caffeine ở mỗi instance cũng ngừng phục vụ bản cũ.
- Redis replication/failover có thể tạo độ trễ hoặc mất thay đổi tùy cấu hình; không dùng bản replica trễ làm bằng chứng về sourceVersion mới nhất.
- Distributed lock giúp giảm refresh trùng, nhưng khi lease hết hạn, worker cũ có thể put value stale. Lock ownership và kiểm tra version là hai yêu cầu khác nhau.
- Để bảo vệ một thao tác check-and-set nhiều key ở Redis Cluster, cần hiểu ràng buộc hash slot; không thiết kế Lua đa key vượt slot rồi giả định nó luôn nguyên tử.

## 13. Spring Cache: annotation không tự quyết định giữ stale hay evict

Spring Cache có các abstraction `@Cacheable`, `@CacheEvict`, `@CachePut` và `CacheManager`. Ví dụ:

```java
@Cacheable(
    cacheNames = "productDescription",
    key = "#tenantId + ':' + #productId"
)
public ProductView getDescription(
        String tenantId, long productId) {
    return catalogRepository.load(tenantId, productId);
}
```

Khi cache hit, method thường không chạy. Khi cache miss, Spring gọi method và cache kết quả theo cấu hình. **Annotation không tự biểu diễn** các yêu cầu:

> “Giữ value cũ sau timeout nếu trước hard TTL, ngừng trả khi có event xóa, thử lại nền không đồng loạt, và không nhận sourceVersion thấp hơn watermark.”

Một thiết kế thực tế có thể tách:

1. **`CacheManager`/provider:** lưu value, TTL, eviction và giới hạn dung lượng.
2. **`RefreshCoordinator`:** single-flight, retry/backoff, timeout, concurrency và queue.
3. **`RefreshPolicy`:** phân loại lỗi, hard deadline, quyền truy cập và điều kiện stale-if-error.
4. **`InvalidationConsumer`:** nhận event sau commit, xóa hoặc đổi generation theo phạm vi.
5. **`VersionGuard`:** ngăn nạp giá trị cũ sau khi nguồn đổi.

Khi dùng Caffeine qua Spring Cache, `refreshAfterWrite` chỉ có ý nghĩa refresh đúng như mong muốn nếu cấu hình **loading cache/loader** phù hợp; một cấu hình `@Cacheable` thuần túy không tự tạo worker refresh theo chính sách hai mốc.

### Java minh họa một đường đọc stale-aware

```java
record CachedProduct(
    ProductView value,
    long sourceVersion,
    Instant softExpiresAt,
    Instant hardExpiresAt,
    Instant businessValidUntil
) {
    boolean hardExpired(Instant now) {
        return !now.isBefore(hardExpiresAt)
            || !now.isBefore(businessValidUntil);
    }

    boolean softExpired(Instant now) {
        return !now.isBefore(softExpiresAt);
    }
}

@Service
class ProductReadFacade {
    private final StaleAwareProductCache cache;
    private final RefreshCoordinator refresh;
    private final ProductReadPolicy policy;
    private final Clock clock;

    ProductReadFacade(
            StaleAwareProductCache cache,
            RefreshCoordinator refresh,
            ProductReadPolicy policy,
            Clock clock) {
        this.cache = cache;
        this.refresh = refresh;
        this.policy = policy;
        this.clock = clock;
    }

    ProductView readDescription(
            String tenantId, long productId, UserContext user) {
        policy.requireCurrentPermission(tenantId, productId, user);
        var key = new ProductKey(tenantId, productId);
        var existing = cache.get(key);
        Instant now = clock.instant();

        if (existing == null
                || existing.hardExpired(now)
                || policy.isInvalidated(key, existing)) {
            return refresh.loadRequired(key);
        }
        if (existing.softExpired(now)) {
            if (!policy.mayServeStaleDescription(user, existing)) {
                return refresh.loadRequired(key);
            }
            refresh.scheduleOnceWithBackoff(key, existing.sourceVersion());
            return existing.value();
        }
        return existing.value();
    }
}
```

Đây là **mã minh họa chính sách**, không phải ứng dụng Java đã đầy đủ: `ProductView`, `StaleAwareProductCache`, `RefreshCoordinator`, `ProductReadPolicy`, `UserContext` và `ProductKey` là abstraction giả định. Triển khai cần:

- `loadRequired` có single-flight, timeout, giới hạn concurrency và xử lý lỗi không trả value đã quá hard.
- `scheduleOnceWithBackoff` không tạo thread/queue vô hạn, chỉ refresh có điều kiện.
- `RefreshCoordinator` kiểm tra version/generation khi ghi cache, không chỉ làm mới khi Redis timeout.
- `policy.requireCurrentPermission` phải thực thi theo hợp đồng bảo mật; cache không thay thế phân quyền.
- Các loại sản phẩm, tenant hoặc endpoint khác có policy riêng; ví dụ này chỉ dành cho **mô tả được phép stale**.

## 14. Khi nào nên xóa cache ngay sau refresh thất bại?

Lưu ý: **“thất bại” có thể là thất bại kỹ thuật hoặc không đạt điều kiện nghiệp vụ**. Bảng quyết định:

| Tình huống | Giữ entry hiện tại? | Vì sao |
| --- | --- | --- |
| Nguồn trả 503 tạm thời, bản cũ còn hạn và được phép stale | **Có thể giữ** | Không có bằng chứng bản cũ sai, giảm dồn tải |
| Loader timeout, entry đã qua hard TTL | **Không phục vụ bản đó** | Hợp đồng hết hạn cứng đã kết thúc |
| Nguồn chuẩn xác nhận record bị xóa | **Không giữ để phục vụ** | Đã có bằng chứng giá trị cũ không hợp lệ |
| Quyền đọc của client hiện tại bị thu hồi | **Không trả** | An toàn/quyền ưu tiên hơn cache availability |
| Business deadline của giá khuyến mãi đã qua | **Không trả như giá đang hiệu lực** | Hạn nghiệp vụ độc lập với TTL |
| Deserialization cache bị lỗi, schema không tương thích | **Không dùng entry hỏng** | Không thể xác minh giá trị đúng; cần evict/repair |
| Refresh trả version thấp hơn required floor | **Không chấp nhận value mới** | Nguồn đọc có thể trễ; giữ bản hiện tại chỉ nếu nó còn đủ điều kiện |
| Redis storage gần đầy, entry bị evict | **Không còn bản để giữ** | Memory eviction khác quyết định nghiệp vụ |
| Lỗi hạ tầng không xác định lâu dài | **Theo hard cap và policy** | Không nên “giữ mãi để tránh lỗi” |

Đối với **404/410** từ một nguồn được xác định là có thẩm quyền, có thể thay cache value cũ bằng **versioned tombstone** hoặc xóa key. Nếu dùng negative caching, phải có TTL và invalidation khi đối tượng được tạo lại. Không cache timeout, lỗi 5xx hoặc response chưa có version thành **NOT_FOUND**.

### Không xóa key mới vì lỗi của refresh cũ

Một worker R đang refresh v17 có thể lỗi sau khi một worker khác đã ghi v18. Nếu R thấy lỗi rồi gọi `cache.evict(key)` vô điều kiện, nó có thể xóa v18 mới, gây miss không cần thiết. Khi cần xóa theo kết quả refresh cũ, hãy dùng **compare-and-delete/conditional invalidation** hoặc xác minh generation/version phù hợp trước thao tác; không biến error handler thành nguồn cache churn.

## 15. Cache nhiều tầng: giữ stale ở đâu?

Giả sử hệ thống:

```text
Client -> Caffeine L1 từng instance -> Redis L2 -> Catalog database
```

| Trạng thái | Vấn đề có thể gặp | Thiết kế cần xem xét |
| --- | --- | --- |
| L1 stale hợp lệ, L2 còn fresh | Đọc L1 trước nên không nhìn thấy L2 mới | Quy định soft/hard L1, refresh/đối soát phù hợp |
| L1 còn entry, L2 đã hard-expired | L1 có thể tiếp tục trả value cũ | L1 phải tuân theo hạn tổng thể chứ không tự gia hạn từ hit |
| L1 lỗi refresh, L2 có bản mới | Worker L1 có thể tiếp tục giữ bản cũ | Có đường refresh từ L2 nhưng kiểm tra `sourceVersion` |
| L2 đã invalidation vì commit nguồn | L1 instance B vẫn có entry cũ | Fan-out event, version/generation hoặc TTL L1 đủ chặt |
| Redis lỗi nhưng Caffeine còn dữ liệu | Có thể trả nhanh nếu nghiệp vụ cho phép | Không vượt hard TTL/permission/invalidation hợp lệ |
| Process B offline lúc pub/sub | B bỏ lỡ tín hiệu | On-reconnect đối soát hoặc durable event; không tin pub/sub là bền |

**Không thể suy ra “hệ thống có TTL 5 phút” chỉ từ Redis L2 nếu Caffeine L1 không bị ràng buộc tương ứng.** Cần thiết kế hạn hợp lệ **end-to-end**, tránh việc một tầng nạp lại cùng một bản cũ từ tầng khác rồi coi như dữ liệu mới do timestamp nạp cache thay đổi.

## 16. Độ bền và nhất quán khi nguồn cập nhật sau commit

Một lỗi refresh do nguồn không kết nối khác với việc **nguồn đã commit version mới** nhưng invalidation chưa tới. Tình huống:

```text
T1: Cache price v18 được tải.
T2: Pricing commit price v19.
T3: Outbox/consumer invalidation bị chậm.
T4: Refresh cố lấy nguồn mới nhưng timeout.
T5: Ứng dụng phải quyết định có được trả v18 không.
```

Chỉ dựa trên T4 là timeout thì không biết v18 đã thành sai. Nhưng nếu đường đọc có **requiredVersion=19**, nhận event thay đổi có thẩm quyền hoặc nghiệp vụ không cho stale sau commit, thì **không được trả v18**. Một hệ thống cho phép staleness hữu hạn có thể tiếp tục trả v18 trong cửa sổ đã công bố, nhưng phải đo **commit-to-invalidation lag** và tỷ lệ response stale.

### Mẫu khôi phục invalidation

- **Database commit trước**, rồi phát invalidation theo hợp đồng.
- **Transactional outbox/CDC** nếu cần khôi phục sự kiện khi process chết sau commit.
- **Consumer retry idempotent** với backoff; event có thể bị gửi lặp/sai thứ tự.
- **Version/generation guard** để worker refresh cũ không ghi lại giá trị lỗi thời.
- **Đối soát** giữa cache và nguồn chuẩn để phát hiện sự kiện bị bỏ lỡ, không chỉ trông vào TTL.

Không có một lệnh `Redis DEL` hay `@CacheEvict` nào khiến cache và database trở thành một transaction chung. Nếu quyết định phải dùng trạng thái hiện hành, hãy kiểm tra ở nguồn có thẩm quyền theo mức bảo đảm nghiệp vụ.

## 17. Dung lượng: giữ bản cũ cũng có chi phí

Giữ stale giúp availability nhưng làm entry tiếp tục chiếm RAM; đặc biệt nguy hiểm khi workload có hàng triệu key hiếm được đọc.

Giả sử cache đang giữ **80.000 entry**, mỗi entry theo ước lượng chiếm **1,5 KiB**:

\[
80\,000 \times 1.5\ \text{KiB}
= 120\,000\ \text{KiB}
\approx 117.2\ \text{MiB}
\]

Nếu đồng thời giữ thêm một thế hệ dữ liệu mới cùng quy mô, nhu cầu lý tưởng tăng gần gấp đôi trước overhead khác. Đây là phép tính sizing, không phải số byte chính xác trong Redis/JVM.

Để tránh “giữ stale” biến thành “giữ mọi thứ”:

- **TTL cứng hữu hạn**, có hạn nghiệp vụ riêng nếu cần.
- **Admission policy:** không cache truy vấn chỉ đọc một lần, response khổng lồ hoặc dữ liệu không được phép lưu.
- **Eviction/memory cap:** Caffeine `maximumSize`/`maximumWeight`, Redis `maxmemory` và policy phù hợp.
- **Không gia hạn value cũ chỉ vì retry**; đồng hồ phục vụ stale dựa trên lần tải thành công cuối.
- **Phân tách cache name/tenant** nếu một nhóm dữ liệu gây noisy neighbor.
- **Quan sát hot set:** bảo vệ key được tái sử dụng, không cố lưu tất cả key lạnh.

Eviction có thể xóa entry **trước hard TTL**, nghĩa là ứng dụng không còn stale hợp lệ để phục vụ dù chính sách cho phép. “Cho phép stale” không có nghĩa “bảo đảm luôn có stale”.

## 18. Metric phải chứng minh cả khả dụng và tính đúng

| Metric | Diễn giải | Khi bất thường |
| --- | --- | --- |
| `refresh_success_total` / `failure_total` theo loại lỗi | Có bao nhiêu lần refresh thành công/thất bại? | Lỗi nguồn, lỗi mapping, schema không tương thích |
| `stale_serve_ratio` | Tỷ lệ request trả stale hợp lệ | Nguồn chậm, backoff kéo dài hoặc soft TTL quá ngắn |
| `stale_age_at_serve_ms` | Tuổi bản được phục vụ kể từ `loadedAt` | Gần/qua hard deadline |
| `hard_expired_reject_total` | Bao nhiêu lần ngăn trả bản quá hard? | Cần xem tải nguồn/fallback |
| `refresh_inflight` / `queue_depth` | Số refresh đang chạy và chờ | Dồn tải, thiếu giới hạn concurrent |
| `retry_attempt_total` / `backoff_skipped_total` | Thử lại và tránh thử lại thừa | Retry storm hoặc retry quá chặt |
| `cache_evicted_on_refresh_error_total` | Xóa key vì lỗi refresh | Xóa nhầm khi timeout gây churn |
| `cache_invalidation_total` theo lý do | Xóa vì nguồn đổi/hết hiệu lực | Không được gộp chung với refresh timeout |
| `cache_source_version_mismatch` | Bản cache thấp hơn version nguồn hợp lệ | Invalidation trễ, replica lag, stale refill |
| `origin_qps` và `origin_p95/p99` | Cache có bảo vệ nguồn khi lỗi không? | Refresh và cold miss làm quá tải |
| `api_p95/p99_latency` và error rate | Người dùng thực sự nhận kết quả thế nào? | Stale mask lỗi nhưng hard expiry gây spike |
| `cache_hit_ratio` / `eviction_rate` | Cache còn giữ được hot set không? | Dung lượng thiếu hoặc admission sai |
| `invalidation_lag_ms` | Commit nguồn đến lúc bản cũ bị loại khỏi đường đọc | Outbox/consumer L1/L2 chậm |

**Phân biệt metric “thử trả stale nhưng bị từ chối” và “thực sự trả stale trái hợp đồng”.** Một read path chặn value quá hard là hành vi bảo vệ thành công, không phải vi phạm đã xảy ra.

Nguồn metric cần xác định phạm vi: một `DEL` ở Redis được xác nhận không chứng minh rằng các Caffeine instance đã ngừng trả bản cũ, hoặc một refresh read replica đã thấy commit mới.

Tránh gắn từng productId, sessionId hoặc cache key đầy đủ làm label metric; dùng nhóm cache name, failure type, tenant bucket và trace có lấy mẫu để không bùng nổ cardinality.

## 19. Kiểm thử bằng fault injection

Các test sau phải có **thời gian kiểm soát** (fake clock/latch) để tái hiện chính xác thời điểm soft/hard và cạnh tranh; test chỉ kiểm tra đường đi thành công không đủ:

| Kịch bản | Cách tạo lỗi | Điều cần xác nhận |
| --- | --- | --- |
| Timeout trước hard | Refresh 503 lúc 09:02, entry nạp 09:00/hard 09:05 | Vẫn được trả stale nếu policy cho phép |
| Timeout đúng hard | Bắt lỗi nguồn tại 09:05 | Không trả bản cũ quá hard |
| Refresh lỗi liên tục | Gây 503 lặp qua nhiều lần retry | `loadedAt`/`hardExpiresAt` không đổi |
| Refresh thành công | Nạp value mới ở 09:02 | Mốc TTL chỉ đổi sau thành công |
| Xóa có thẩm quyền | Nguồn xác nhận tombstone/version mới | Không tiếp tục trả bản cũ |
| Permission revoke | User bị thu hồi quyền khi cache còn bản cũ | Không bypass quyền bằng stale |
| Replica chậm | Refresh trả v17 trong khi floor=18 | Không put bản cũ thành mới |
| Reader/writer race | Reader load v17, writer commit v18 rồi evict, reader put v17 | Version/generation guard chặn ghi lùi |
| Event đến sai thứ tự | Invalidation v19 đến trước update payload v18 | Không ghi lùi cache |
| Error handler cũ | R lỗi sau khi B đã put v18 | R không xóa nhầm entry v18 mới |
| Lỗi Redis | Cache store không sẵn, nguồn còn hoạt động | Fallback theo policy, không giả có stale |
| L1/L2 lệch | L1 v17, L2 v18 | Reader không vi phạm bảo đảm độ mới theo hợp đồng |
| Queue refresh đầy | Hàng nghìn key qua soft cùng lúc | Không tạo task vô hạn; stale hợp lệ vẫn có thể phục vụ |
| Cache eviction | Entry bị loại trước hard | Chuyển sang cold miss đúng; không trả value không còn |
| Negative cache | 404 từ replica trễ rồi record xuất hiện | Không giữ NOT_FOUND sai; có invalidation phù hợp |

### Test timeline mẫu

```text
Given:
  cache(product42) = v17
  loadedAt=09:00:00, soft=09:01:00, hard=09:05:00
  mayServeStale(productDescription)=true
When:
  At 09:02:00 refresh throws 503
  At 09:03:00 the user reads product42
Then:
  Response may return v17 if no authoritative invalidation exists
  Cache retains original loadedAt and hardExpiresAt
  Refresh scheduling respects backoff and single-flight

When:
  At 09:05:00 the user reads product42 and origin still throws 503
Then:
  Response does NOT return the old v17 envelope
  Application returns documented error or approved fallback
```

Với test race, hãy **pause sau khi loader đọc nguồn nhưng trước khi put cache**, cho writer commit version mới rồi invalidate. Tiếp tục loader cũ và xác minh nó không thể làm dữ liệu cũ quay lại.

## 20. Bài tập thực hành: Catalog lỗi trong đợt cao điểm

Một Catalog API dùng Redis L2 với TTL 5 phút và Caffeine L1 trên bốn instance. Mỗi entry là bản mô tả sản phẩm, có `sourceVersion`, `loadedAt`, `softExpiresAt` và `hardExpiresAt`. Soft TTL 60 giây, hard TTL 300 giây. Nguồn Catalog có một replica đôi lúc trễ 15 giây; một sản phẩm hot nhận **3.000 request/giây**.

**Diễn biến:**

1. 10:00:00 nạp bản mô tả `v27` thành công.
2. 10:01:05 refresh bắt đầu rồi bị timeout.
3. 10:02:00 nguồn trả HTTP 503 khi một request khác thử làm mới.
4. 10:03:00 Catalog primary commit `v28` và phát sự kiện thay đổi, nhưng consumer invalidation bị trễ.
5. 10:03:10 một refresh đọc replica vẫn trả `v27`.
6. 10:05:00 chưa có lần refresh hợp lệ khác.

Hãy trả lời:

1. Tại 10:01:20, bản `v27` có thể được trả hay không? Điều kiện nghiệp vụ nào phải đúng?
2. Vì sao refresh timeout ở bước 2 và 503 ở bước 3 **không tự buộc xóa** cache?
3. Nếu ở bước 4 ứng dụng đã nhận **requiredVersion=28**, có được trả v27 vì vẫn chưa quá hard không?
4. Một refresh đọc từ replica v27 ở bước 5 có được tính là refresh thành công để gia hạn TTL nếu hợp đồng yêu cầu v28? Giải thích.
5. Tại đúng 10:05:00, có được trả lại envelope nạp từ 10:00:00 nếu nguồn vẫn lỗi? Vì sao?
6. Thiết kế single-flight, retry/backoff và giới hạn refresh concurrent để tránh 3.000 request/giây tạo tương ứng 3.000 lượt tải nguồn.
7. Nếu Redis entry đã bị invalidation nhưng Caffeine L1 ở instance B còn v27, cần thêm cơ chế gì để đáp ứng hạn stale?
8. Nếu Catalog xác nhận record đã bị xóa ở sourceVersion 29, bạn chọn evict, tombstone hay giữ stale? Phân biệt nguồn có thẩm quyền với replica lag.
9. Đề xuất metric cho stale serve, hard reject, refresh failures, sourceVersion mismatch, source QPS/p99 và dung lượng.
10. Nêu một trường hợp phải **fail closed** dù điều đó làm API tăng lỗi trong sự cố.

**Gợi ý:** Các lỗi ở 10:01:05 và 10:02:00 có thể cho phép giữ v27 **trong cửa sổ thời gian được duyệt**. Nhưng một khi đường đọc biết version floor v28, không được trả v27 nếu hợp đồng yêu cầu đạt v28. Một lần nạp lại v27 từ replica không được xem là bản mới hợp lệ trong trường hợp ấy. Tại 10:05:00, bản 10:00 đã chạm hard TTL; phải xử lý như expired thay vì tự gia hạn vì nguồn lỗi.

## 21. Checklist trước khi vận hành

- [ ] Phân biệt refresh thành công, lỗi tạm thời, lỗi dữ liệu mới không hợp lệ và invalidation từ nguồn.
- [ ] Đã xác định nguồn chuẩn, loại dữ liệu nào được phép stale và quyết định nào không được dùng stale.
- [ ] Có soft TTL và hard TTL rõ ràng; một lần refresh lỗi **không đặt lại** deadline.
- [ ] Có hạn hiệu lực nghiệp vụ và kiểm tra quyền riêng, không bị stale policy bỏ qua.
- [ ] Có xử lý 404/410, tombstone, negative caching và lỗi replica mà không coi tất cả là cùng một kết quả.
- [ ] Mã kiểm tra **hard deadline tại lúc trả dữ liệu**, không chỉ phụ thuộc entry còn trong RAM.
- [ ] Có single-flight, giới hạn concurrent, queue bounded, timeout, circuit breaker và retry backoff/jitter.
- [ ] Không evict mọi key chỉ vì timeout refresh; không giữ stale quá hạn để giấu lỗi nguồn.
- [ ] Có version/generation hoặc nguồn đủ mới để ngăn stale refill sau invalidation.
- [ ] Một error handler cũ không xóa nhầm bản mới nếu refresh khác đã thành công.
- [ ] Đã hiểu refreshAfterWrite/expireAfterWrite của Caffeine và TTL vật lý Redis; không kéo dài Redis TTL khi refresh lỗi.
- [ ] Spring Cache được bổ sung service orchestration khi cần chính sách stale và retry phức tạp.
- [ ] Caffeine L1, Redis L2, multi-instance và replica lag được kiểm soát theo hợp đồng end-to-end.
- [ ] Đã tính dung lượng giữ stale, admission, eviction và tải nguồn khi hết hard TTL hàng loạt.
- [ ] Có metric refresh error theo loại, stale serve, stale age, hard reject, version mismatch, source QPS/p99, memory và invalidation lag.
- [ ] Đã chạy fault injection cho timeout, rollback/commit, pause worker, race, permission revoke, hard expiry và failover.

## Kết luận

**Làm mới thất bại không đồng nghĩa bản cache cũ phải bị xóa, cũng không có nghĩa bản cũ được phép phục vụ mãi.** Với dữ liệu hiển thị được phép stale, giữ bản hợp lệ trong một cửa sổ hữu hạn có thể giảm lỗi, giảm cache stampede và bảo vệ nguồn; refresh nền được thử lại với single-flight và backoff. Với dữ liệu đã bị thu hồi, hết hạn cứng, sai phiên bản bắt buộc hoặc liên quan quyết định an toàn, phải bỏ bản cũ khỏi đường phục vụ và xử lý lỗi theo hợp đồng. Caffeine, Redis và Spring Cache cung cấp các công cụ lưu/expire/refresh, nhưng quyết định cuối cùng phải kết hợp chính sách nghiệp vụ, invalidation hậu commit, kiểm soát race/version và quan sát độ mới, latency, tải nguồn, dung lượng.
