# Xử lý lặp, thử lại và đối soát khi cập nhật sau commit

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **database commit thành công** nhưng thao tác cập nhật/vô hiệu hóa cache **sau commit** vẫn có thể thất bại, bị lặp, đến trễ hoặc đảo thứ tự.
- Phân biệt **thử lại thao tác nghiệp vụ** với **thử lại một tác vụ hậu commit**, và thiết kế idempotency cho đúng từng phạm vi.
- Thiết kế luồng **transactional outbox → publisher → broker → consumer → cache**, biết tại đâu cần ACK, retry, timeout, backoff và dead-letter.
- So sánh độ an toàn của **evict lặp lại** với **ghi value từ sự kiện lặp hoặc cũ**, biết khi nào cần version/CAS/generation.
- Xây dựng cơ chế **đối soát** (*reconciliation/anti-entropy*) để sửa cache lệch nguồn kể cả khi thông báo bị mất.
- Áp dụng các nguyên tắc trên với **Spring Cache, Caffeine, Redis**, đo được độ mới, độ trễ, tải nguồn và tác động dung lượng.
- Viết test cho trường hợp process chết giữa commit và invalidation, timeout không rõ kết quả, event lặp/sai thứ tự và lỗi kéo dài.

## 1. Bài toán hậu commit khác một transaction SQL như thế nào?

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng phải giữ **tính đúng đắn, độ mới và dung lượng**. Với cache-aside, đường ghi thường thực hiện:

1. Cập nhật **nguồn chuẩn** trong transaction database.
2. Chỉ khi **commit thành công**, gửi yêu cầu xóa hoặc làm mới những bản sao liên quan.
3. Lượt đọc tiếp theo gặp cache miss sẽ nạp lại từ nguồn theo TTL, admission và giới hạn tải đã thiết kế.

Tuy nhiên, database và cache không mặc nhiên nằm trong cùng một transaction. Một khi database đã commit, **lệnh cập nhật cache có thể lỗi mà thay đổi nghiệp vụ không thể rollback theo cách thông thường**.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Product API
    participant D as Database
    participant C as Redis/Caffeine
    U->>A: Đổi giá sản phẩm 42
    A->>D: UPDATE trong transaction
    D-->>A: COMMIT v18 thành công
    A->>C: DEL price:t9:42
    Note over A,C: Timeout: không biết DEL đã chạy chưa
    A-->>U: Phản hồi theo hợp đồng commit nguồn
```

Ở bước timeout, có thể xảy ra **hai thực tế khác nhau**:

- Redis chưa nhận lệnh `DEL`; bản sao cũ vẫn còn.
- Redis đã xóa key nhưng phản hồi bị mất; caller tưởng rằng lệnh chưa thành công.

Không thể dùng riêng ngoại lệ timeout để biết chắc cache đang ở trạng thái nào. Do đó, cơ chế phục hồi phải **chịu được thực thi lặp** và có cách **kiểm tra/hội tụ** khi không thể xác nhận kết quả từng lệnh.

### Thuật ngữ

| Khái niệm | Diễn giải |
| --- | --- |
| **Post-commit action** | Công việc thực hiện vì một thay đổi ở nguồn đã commit, chẳng hạn invalidate key |
| **At-least-once delivery** | Một sự kiện có thể được giao **một hoặc nhiều lần**; consumer phải chịu được giao lặp |
| **Idempotent effect** | Lặp thao tác với cùng ngữ nghĩa không tạo thêm thay đổi nghiệp vụ sai |
| **Retry** | Thử lại công việc lỗi/tạm không rõ kết quả theo chính sách có giới hạn |
| **Reconciliation** | Đối chiếu trạng thái cache/tiến độ sự kiện với trạng thái nguồn có thẩm quyền, rồi sửa chỗ lệch |
| **Eventual consistency** | Sau khi dừng ghi mới, nếu các cơ chế hội tụ hoạt động và lỗi được giải quyết, các bản sao cuối cùng tiến về trạng thái đúng |
| **Outbox** | Bản ghi ý định gửi sự kiện được commit **cùng transaction** với thay đổi nguồn |
| **DLQ / dead-letter** | Nơi giữ sự kiện không xử lý được sau chính sách retry, để điều tra/sửa và phát lại |

## 2. Phân biệt ba việc thường bị gọi chung là “retry”

Xét thao tác đổi giá sản phẩm từ 100.000đ lên 120.000đ.

| Thứ được thử lại | Điều kiện | Rủi ro khi lặp | Biện pháp chính |
| --- | --- | --- | --- |
| **HTTP command cập nhật nghiệp vụ** | Client timeout, không rõ nguồn đã commit chưa | Tạo đơn hai lần, trừ tiền hai lần, tăng counter hai lần | Idempotency key/unique constraint, version hoặc tra cứu kết quả |
| **Publish event sau commit** | Broker timeout, có thể đã nhận event | Broker/consumer thấy cùng event nhiều lần | Event ID ổn định, publish retry, consumer idempotent |
| **Invalidate cache** | Redis timeout hoặc instance offline | Xóa lặp thường chỉ thêm miss; có thể gây đợt refill | Evict idempotent, backoff, giới hạn cạnh tranh, đối soát |

Đây là **ba ranh giới khác nhau**. Một event ID giúp deduplicate consumer **không tự ngăn** API thực hiện nghiệp vụ hai lần nếu client gửi lại command với ID mới. Ngược lại, idempotency key ở API cũng không khiến Redis chắc chắn nhận một lần `DEL`.

### Ví dụ: thử lại tạo đơn hàng

Giả sử client gửi `POST /orders`, transaction nguồn đã tạo đơn `order-17` rồi phản hồi HTTP bị mất. Nếu client gửi lại như một lệnh mới, database có thể tạo `order-18`. Với yêu cầu chỉ tạo một đơn, API cần liên kết request với một **idempotency key có phạm vi người dùng/tenant**, lưu kết quả xử lý tương ứng trong nguồn bền và kiểm tra tính tương đương của payload trước khi áp dụng lại. Không lấy `SETNX` ở cache RAM dễ mất làm chứng cứ duy nhất rằng nghiệp vụ đã xử lý đúng một lần.

Nếu mục tiêu chỉ là **cập nhật bản sao sau commit**, việc lặp `DEL` đúng key có thể chấp nhận được: xóa một key đang không tồn tại vẫn dẫn tới trạng thái không có key. Nhưng lặp sự kiện cũ sau khi key mới được nạp có thể xóa luôn bản sao mới, tạo **miss không cần thiết**; phải đo chi phí này.

## 3. Phân loại lỗi hậu commit trước khi chọn cách phục hồi

| Trường hợp lỗi | Source of truth | Cache/sự kiện | Hướng xử lý |
| --- | --- | --- | --- |
| Rollback trước commit | Nguồn chưa thay đổi | Không được phát “đã thay đổi” | Không thực hiện invalidation hậu commit như thể có commit |
| Commit thành công, process chết trước callback | Nguồn đã mới | Sự kiện chỉ nằm trong RAM có thể mất | Outbox/CDC hoặc đối soát có thẩm quyền |
| Broker timeout khi publish | Nguồn và outbox đã commit | Không chắc broker đã nhận | Publish lại **cùng event ID**, consumer idempotent |
| Consumer nhận event hai lần | Nguồn đã mới | Trùng delivery | Kiểm soát tác dụng lặp; ACK phù hợp |
| Redis timeout khi DEL | Nguồn đã mới | Không chắc key đã xóa | Retry idempotent, backoff, quan sát và đối soát |
| Event đến sai thứ tự | Nguồn đã có version cao hơn | Event cũ đến sau event mới | Version guard, không ghi value cũ lên cache |
| Consumer không thể xử lý lâu | Nguồn đã mới | Backlog/DLQ | Cảnh báo, giữ sự kiện, sửa lỗi rồi replay |
| Cache refill đọc replica trễ | Nguồn primary đã mới | Bản cũ được nạp trở lại | Read version/fencing hoặc nguồn đủ mới |
| Caffeine process bỏ lỡ event | Nguồn và Redis đã mới | L1 cũ của một instance vẫn còn | Fan-out bền/đối soát generation hoặc TTL có giới hạn |

**Không đánh đồng “không còn sự kiện pending” với “mọi cache đều đúng”.** Một publisher có thể đã gửi broker thành công, nhưng consumer đang lỗi hoặc một Caffeine instance offline. Cần định nghĩa rõ **cột mốc hoàn tất** của pipeline.

## 4. Transactional outbox: giữ ý định cập nhật cache bền cùng nguồn

Mẫu chỉ gọi `cache.evict` trực tiếp trong callback `AFTER_COMMIT` có thể giải quyết thứ tự commit, nhưng nếu process chết ngay sau commit, sự kiện nằm trong bộ nhớ có thể mất. **Transactional outbox** khép khoảng trống đó bằng một bản ghi được commit cùng thay đổi nghiệp vụ.

```mermaid
sequenceDiagram
    participant U as Client
    participant W as Write service
    participant DB as DB + Outbox
    participant P as Outbox publisher
    participant B as Broker
    participant I as Invalidator
    participant R as Redis/Caffeine
    U->>W: Đổi giá
    W->>DB: UPDATE + INSERT outbox trong cùng transaction
    DB-->>W: COMMIT thành công
    W-->>U: Kết quả ghi đã commit
    P->>DB: Đọc event pending đã commit
    P->>B: Publish eventId cố định
    B-->>P: ACK publish
    P->>DB: Ghi nhận đã publish
    B->>I: Deliver event (có thể lặp)
    I->>R: Evict / cập nhật có điều kiện
    R-->>I: Xác nhận thao tác theo provider
    I-->>B: ACK xử lý thành công
```

Trong **một transaction database**, có thể thực hiện:

```sql
BEGIN;

UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId
  AND id = :productId;

-- Chỉ thêm sự kiện sau khi đã xác nhận UPDATE tác động đúng 1 bản ghi.
INSERT INTO outbox (
    event_id, event_type, tenant_id,
    aggregate_id, source_version, payload,
    created_at, publish_status
) VALUES (
    :eventId, 'ProductChanged', :tenantId,
    :productId, :newSourceVersion, :payload,
    CURRENT_TIMESTAMP, 'PENDING'
);

COMMIT;
```

Đây là **SQL minh họa**, không phải script production hoàn chỉnh. Ứng dụng phải kiểm tra số dòng UPDATE, version cạnh tranh, ràng buộc unique của `event_id`, định dạng payload và cách lấy `newSourceVersion` chính xác trong transaction. Nếu cùng database còn cập nhật trạng thái khác, mọi thay đổi cần tham gia cùng transaction theo hợp đồng.

### Hai ACK khác nhau

1. **Publisher nhận broker ACK:** sự kiện đã được broker xác nhận theo độ bền/cấu hình broker. Nó **chưa chứng minh** cache được xóa.
2. **Consumer ACK sau khi xử lý thành công:** consumer đã thực hiện bước invalidate/refresh trong phạm vi hệ thống nó điều khiển. Nó vẫn **chưa chứng minh** mọi instance Caffeine đang offline đã được cập nhật.

Vì publish và việc đánh dấu outbox “đã gửi” không nằm trong một transaction chung với broker theo thiết kế phổ biến, publisher có thể publish thành công rồi crash trước khi ghi trạng thái. Lần chạy sau sẽ publish **lại cùng event**. Đây là lý do consumer phải idempotent.

**Không xóa sự kiện khỏi khả năng phục hồi trước khi đạt cột mốc theo hợp đồng.** Nếu chỉ cần biết broker đã nhận, outbox có thể được đánh dấu published sau broker ACK; nếu cần biết mọi cache đã hội tụ, phải có quan sát/đối soát phía consumer thay vì coi trạng thái published là hoàn tất end-to-end.

## 5. Thiết kế định danh sự kiện và dữ liệu cần mang

Sự kiện hậu commit nên có dữ liệu đủ để consumer biết **cái gì đã thay đổi**, **đã commit phiên bản nào** và **cần cập nhật phạm vi nào**:

```json
{
  "eventId": "evt-7db0",
  "eventType": "ProductChanged",
  "schemaVersion": 1,
  "tenantId": "tenant-9",
  "productId": 42,
  "sourceVersion": 18,
  "committedAt": "2026-12-05T02:00:00Z"
}
```

Đây là payload minh họa. Những trường quan trọng:

- **`eventId`:** không đổi khi publish/retry cùng một sự kiện; làm khóa dedup ở consumer nếu cần.
- **`tenantId` + `productId`:** đủ để định vị aggregate và tránh xóa nhầm dữ liệu tenant khác.
- **`sourceVersion`:** số tăng theo thứ tự commit **trong phạm vi aggregate**; cần thiết khi consumer ghi value hoặc chống ghi lùi.
- **`schemaVersion`:** giúp consumer biết cách giải mã sự kiện, không phải version của dữ liệu nguồn.
- **`committedAt`:** hữu ích để đo lag, nhưng timestamp từ nhiều service không tự cung cấp thứ tự tuyệt đối nếu đồng hồ lệch.

Nên phân biệt **source record version**, **namespace generation** và **event ID**. `eventId` là định danh để phát hiện lặp, không phải số thứ tự version. Với nhiều sản phẩm khác nhau, `sourceVersion=18` của sản phẩm A không so trực tiếp với `18` của sản phẩm B.

Khi cần invalidate nhiều projection, event có thể chứa loại thay đổi và consumer của từng cache tự quyết định mapping key. Tránh buộc Pricing service biết chi tiết mọi key trong hệ thống tìm kiếm, giỏ hàng hoặc gợi ý.

## 6. Tính idempotent: xóa key dễ hơn ghi lại value

### 6.1. Lặp invalidation

Với một key Redis:

```redis
DEL price:v2:t9:42
DEL price:v2:t9:42
```

Ở mức trạng thái **key không tồn tại**, hai lệnh `DEL` tạo hiệu ứng giống một lệnh khi không có writer xen giữa. Tương tự, lặp `cache.evict(key)` thường an toàn theo nghĩa xóa entry.

Tuy nhiên tính idempotent phải hiểu cùng bối cảnh:

- Nếu event cũ đến sau khi một reader đã nạp **value mới**, lệnh evict lặp có thể xóa value mới, làm giảm hit ratio và gây tải nguồn. Nó không tự ghi dữ liệu cũ, nhưng gây churn.
- Nếu event cũ và event mới cùng tham gia thay đổi con trỏ **generation**, **không được INCR thêm một lần** cho event bị giao lặp; phải gắn generation đã commit và áp dụng theo quy tắc không quay lùi.
- Nếu consumer gửi tín hiệu fan-out tới nhiều Caffeine instance, lặp thông báo cần được xử lý độc lập, không giả định một ACK ở Redis bao phủ tất cả instance.

### 6.2. Lặp cập nhật value

Nguy cơ lớn hơn khi consumer thực hiện `SET` bằng value lấy từ sự kiện:

```text
W1 COMMIT product42 version=18
W2 COMMIT product42 version=19

event v19 đến trước -> cache SET v19
event v18 đến sau   -> cache SET v18   (SAI: ghi lùi)
```

Muốn cập nhật value an toàn, cần so `incomingVersion` với **mốc phiên bản đáng tin cậy** rồi ghi có điều kiện **nguyên tử tại nơi lưu**. Chỉ chạy `GET`, so sánh trong Java rồi `SET` là không đủ vì một worker khác có thể ghi xen vào. Redis có thể dùng script hoặc giao thức CAS phù hợp; Caffeine dùng thao tác cập nhật nguyên tử theo key tại một JVM.

**Cẩn thận khi cache trống:** chỉ so incomingVersion với value đang có sẽ không ngăn v18 được put sau khi v19 đã bị invalidation. Có thể cần **tombstone/minimum-version marker**, generation token, version floor hoặc điều phối với nguồn có thẩm quyền; marker cũng phải có vòng đời và độ bền được thiết kế.

### 6.3. Dedup xử lý event không thay thế version guard

Một consumer có thể lưu `processed(eventId)` để tránh chạy lại cùng sự kiện. Nhưng **hai event khác nhau** của cùng sản phẩm vẫn có thể đến sai thứ tự, nên dedup theo event ID **không ngăn ghi lùi value**.

Ngược lại, chỉ dùng `sourceVersion` để quyết định đã xử lý xong cũng cần cân nhắc: nếu một event thay đổi nhiều projection và chỉ có một projection đã được cập nhật, ghi watermark “đã xử lý” quá sớm có thể làm mất các hành động còn lại. Đơn vị idempotency phải khớp với **tác dụng phụ** cần bảo vệ (ví dụ consumer + eventId + projection) hoặc có quy trình xử lý lại đến khi mọi bước cần thiết hoàn tất.

## 7. Thử lại có kiểm soát, không tạo retry storm

Một vòng lặp “lỗi thì retry ngay vô hạn” có thể phá hệ thống nguồn/cache hơn cả lỗi ban đầu. Với công việc hậu commit, nên phân loại lỗi:

| Lỗi | Khả năng hồi phục | Hướng xử lý |
| --- | --- | --- |
| Timeout mạng, Redis tạm không kết nối | Có thể tạm thời | Retry với exponential backoff và jitter, hạn thời gian |
| Redis đang quá tải | Có thể tạm thời nhưng nhạy với tải | Hạn concurrency, backoff/circuit breaker; không dồn retry |
| Schema sự kiện không nhận diện được | Thường không tự hết | Đưa vào trạng thái xử lý đặc biệt/DLQ, sửa schema hoặc chuyển đổi |
| Key không hợp lệ do bug mapping | Không tự hết | Cảnh báo, sửa code, replay sự kiện sau khi xác minh |
| Thiếu quyền truy cập hệ thống cache | Cần sửa cấu hình/quyền | Cảnh báo và dừng retry dồn dập |
| Không tồn tại key khi DEL | **Không phải lỗi** với mục tiêu evict | Có thể coi xóa thành công |
| Event trùng đã xử lý đầy đủ | Không phải lỗi | ACK theo chính sách dedup/idempotent |

Pseudocode cho retry có giới hạn:

```text
process(event):
    if eventAlreadyFullyApplied(event.eventId):
        ackMessage()
        return

    try:
        applyIdempotentCacheEffect(event)
        markEventAppliedIfRequired(event.eventId)
        ackMessage()
    catch transientError:
        attempts = attempts + 1
        if withinRetryBudget(attempts, elapsedTime):
            retryAfter(backoffWithJitter(attempts))
        else:
            moveToRecoverableDeadLetter(event, errorContext)
            alertOperator()
    catch permanentError:
        moveToRecoverableDeadLetter(event, errorContext)
        alertOperator()
```

**Lưu ý về ACK khi chuyển DLQ:** chỉ ACK thông điệp gốc **sau khi** cơ chế DLQ/đường phục hồi đã giữ bền sự kiện theo hợp đồng. Nếu hệ thống không thể bảo đảm chuyển giao đó, cần dùng giao thức replay/offset phù hợp để không đánh mất công việc.

### Backoff và jitter minh họa

Giả sử khoảng chờ cơ sở 200 ms, hệ số 2, trần 30 giây:

\[
\operatorname{delay}(n) = \min(30\,000,\ 200\times 2^{n-1})\ \text{ms}
\]

Sau đó thêm jitter (ví dụ full jitter trong khoảng từ 0 đến delay) để nhiều consumer không đồng loạt thử lại. Đây chỉ là **điểm khởi đầu để thử nghiệm**: trong hệ thống thật, hãy xác định retry budget theo SLO độ mới, thông lượng broker và năng lực Redis; giới hạn cả **số lần**, **tổng tuổi sự kiện** và **số tác vụ đồng thời**. Một lần retry khi kết quả trước đó không rõ vẫn phải an toàn theo idempotency.

## 8. Đối soát: sửa sai lệch kể cả khi sự kiện không đến

Retry giải quyết các lỗi **đã được nhận diện và còn sự kiện để thử lại**. Nhưng nếu một luồng cập nhật không phát event, lỗi ở quá khứ làm mất một phần dữ liệu hoặc Caffeine instance offline bỏ lỡ pub/sub, chỉ trông vào retry của consumer là chưa đủ.

**Đối soát** là quy trình định kỳ hoặc theo sự kiện:

1. Xác định **nguồn chuẩn và phạm vi so sánh**.
2. Lấy **mốc phiên bản/generation** đáng tin cậy từ nguồn.
3. Kiểm tra mẫu hoặc tập key cache có khả năng sai lệch, theo ngân sách rõ ràng.
4. Nếu cache thấp hơn version hợp lệ hoặc không đúng namespace, **evict** hoặc refresh theo cơ chế chống ghi lùi.
5. Ghi nhận sai lệch, trạng thái đã sửa, số key còn pending và nguyên nhân gốc.

```mermaid
flowchart TD
    A[Đối soát theo lịch / cảnh báo backlog] --> B[Đọc nguồn version có thẩm quyền]
    B --> C[Chọn phạm vi key/namespace/tenant cần kiểm]
    C --> D[Đọc metadata cache hoặc sample]
    D --> E{Cache có phiên bản hợp lệ?}
    E -->|Có| F[Không thao tác hoặc chỉ ghi metric]
    E -->|Không| G[Evict / refresh có điều kiện]
    G --> H[Kiểm tra lại có giới hạn]
    H --> I[Ghi metric và báo sai lệch chưa sửa]
```

**Đối soát khác TTL:** một key có TTL còn 5 phút vẫn có thể cũ so với nguồn; việc xem version giúp phát hiện trước khi hết TTL. TTL là lưới an toàn, nhưng không chứng minh “không bao giờ stale quá TTL” nếu cache có thể nạp từ replica trễ hoặc bị ghi lại sau invalidation.

### Ba cách đối soát thường gặp

| Cách | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| **Sample cache–source version** | Cache lớn, muốn ước lượng tỷ lệ stale | Chỉ có độ tin cậy thống kê, không chứng minh đã sửa hết |
| **Quét các aggregate thay đổi theo watermark/CDC** | Nguồn có event log/version thay đổi và biết key phụ thuộc | Cần quản lý checkpoint, backfill và mapping projection |
| **Namespace generation/version đối soát** | Một thay đổi ảnh hưởng rất nhiều key | Chuyển generation tạo miss rộng, tốn memory và tải refill |

Không mặc nhiên chạy `KEYS *` trên Redis production hoặc dump toàn bộ database để so từng key mỗi phút. Với Redis lớn, cần giới hạn tải, dùng `SCAN` theo node/shard nếu thật sự cần, hiểu rằng `SCAN` không cung cấp snapshot nguyên tử và có thể gặp key thay đổi trong khi duyệt. Nhiều hệ thống nên đối soát **từ danh sách aggregate đã thay đổi** thay vì scan toàn bộ cache.

## 9. Giữ checkpoint và watermark của đối soát

Nếu muốn sửa những event bị bỏ qua trong một khoảng, hệ thống có thể dùng `sourceVersion`, commit sequence, CDC offset hoặc checkpoint của outbox.

Ví dụ:

```text
lastReconciledCommitSequence = 1500
source changed records:
  seq=1501 product42 version18
  seq=1502 product77 version6
  seq=1503 product42 version19
```

Đối soát phải xử lý **mọi record liên quan đã commit** theo phạm vi và không được “nhảy checkpoint” qua công việc chưa hoàn tất:

- Nếu fail khi xử lý `seq=1502` nhưng checkpoint đã ghi 1503, sự kiện của product77 có thể bị bỏ sót mãi.
- Nếu checkpoint ghi sau khi thực hiện cache effect, crash có thể khiến cùng sự kiện được thực hiện lại; vì vậy cache effect phải idempotent.
- Nếu mỗi key có version riêng, đừng nhầm `productVersion` với **commit sequence** toàn cục. Một số thứ tự chỉ có ý nghĩa theo aggregate.
- Nếu dùng CDC, cần kiểm tra khả năng re-read log và chính sách retention; một consumer bị dừng lâu hơn retention cần **backfill/đối soát lại**.

Checkpoint nên tồn tại ở kho phù hợp với yêu cầu phục hồi, không chỉ trong Caffeine process RAM. Khi nhiều worker cùng xử lý các partition, checkpoint phải theo partition hoặc theo cơ chế có thể chứng minh không bỏ sót sự kiện.

## 10. Ví dụ Spring: ghi nguồn cùng outbox

Ví dụ giả định ứng dụng có repository hỗ trợ tăng `sourceVersion` trong database và lưu outbox. Những class/symbol như `ProductRepository`, `OutboxRepository`, `ProductChangeCommand` là abstraction do ứng dụng định nghĩa; ví dụ tập trung vào **ranh giới transaction**.

```java
record ProductChanged(
    String eventId,
    String tenantId,
    long productId,
    long sourceVersion
) {}

@Service
public class ProductWriteService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriteService(
            ProductRepository products,
            OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void changePrice(
            String tenantId, long productId, BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        // Repository thực hiện UPDATE và trả sourceVersion mới đã được
        // xác định trong transaction; ném lỗi nếu record không tồn tại.
        long newVersion = products.updatePriceAndBumpVersion(
            tenantId, productId, newPrice);

        ProductChanged event = new ProductChanged(
            UUID.randomUUID().toString(),
            tenantId, productId, newVersion
        );
        outbox.insertPending(event);
        // Spring transaction manager commit cả dữ liệu và outbox
        // khi phương thức kết thúc thành công và commit không lỗi.
    }
}
```

Điểm cần chú ý:

1. `outbox.insertPending` phải sử dụng **cùng transaction/database** với `products.updatePriceAndBumpVersion`. Nếu ghi vào hệ thống khác ngoài transaction, lại xuất hiện cửa sổ mất sự kiện.
2. Nếu method gọi nội bộ cùng bean mà bỏ qua Spring proxy, `@Transactional` có thể không hoạt động như mong đợi.
3. UUID mới mỗi lần **thử lại method nghiệp vụ** không làm lệnh nghiệp vụ idempotent. Nếu client có thể retry, cần command/idempotency key và unique constraint hoặc quy trình nhận diện cùng một lệnh.
4. Việc return thành công của method Java không phải bằng chứng duy nhất; transaction interceptor còn phải commit. Nếu commit fail, API không được công bố sự kiện như đã commit.
5. Nếu thay đổi bắt nguồn từ batch job/SQL ngoài service này, phải bảo đảm các đường ghi khác cũng tạo event hoặc được CDC bao phủ.

### Publisher và consumer tách biệt

Một publisher đọc các outbox record `PENDING`, claim với cơ chế cạnh tranh phù hợp, publish **cùng event ID** và đánh dấu published **sau broker ACK**. Nếu publish xong rồi crash trước khi đánh dấu, sẽ có delivery lặp — đây là hành vi phải chấp nhận.

Consumer nhận `ProductChanged` và thực hiện cache effect:

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    public void onMessage(ProductChanged event) {
        Cache cache = Objects.requireNonNull(
            cacheManager.getCache("productById"),
            "Cache productById is not configured"
        );

        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);

        // Broker ACK chỉ nên được thực hiện sau khi hệ thống
        // xác định effect cần thiết đã thành công theo hợp đồng.
        // Nếu evict timeout/lỗi, để adapter consumer retry.
    }
}
```

**Không giả định `Cache.evict` có bảo đảm xóa cùng lúc trên tất cả instance.** Với Redis, eviction thực tế là lệnh tới provider/network; với Caffeine là thao tác local trên một JVM. Khi có L1/L2, cần fan-out hoặc version/generation để tránh instance khác vẫn hit bản cũ. Trong mã minh họa, phần broker listener/ACK, outbox schema, key mapping và kiểm soát retry được tách riêng, không phải một ứng dụng có thể chạy độc lập chỉ bằng hai class này.

## 11. Trường hợp cần ghi value mới thay vì chỉ evict

Trong **cache-aside**, xóa key sau commit thường dễ giữ tính đúng hơn **đẩy ngay payload của event lên cache**. Vì event cũ có thể đến sau, một lần `SET` vô điều kiện sẽ ghi lùi version.

Nếu chọn *write-through* hoặc materialized projection cập nhật theo event, nên định nghĩa:

```text
apply(event):
    validate schema + tenant
    if event.sourceVersion < authoritativeMinimumVersion:
        ignore stale payload (hoặc xác minh tại nguồn)
    else:
        atomically update only if incoming version is newer
```

Những điều cần thêm:

- **Version comparison phải nguyên tử** tại nơi lưu value; dùng Redis Lua/CAS hoặc API update phù hợp, không GET + SET rời rạc.
- Nếu cache không có value, phải có cách biết **version floor**: một event v18 có thể đến sau khi v19 đã evict entry, nên “cache đang trống” không có nghĩa v18 được phép ghi.
- Một số sự kiện **không chứa toàn bộ dữ liệu**, chỉ báo thực thể thay đổi; việc refresh phải đọc nguồn mới nhất và kiểm tra replica lag.
- Nếu event v18/v19 chỉ chứa các delta không giao hoán (ví dụ cộng/trừ), không được áp dụng bừa theo thứ tự nhận; cần event ordering, dedup và nguồn có thẩm quyền.
- Nếu dùng **namespace generation**, đổi con trỏ thế hệ phải dùng version đã commit và điều kiện không quay lùi, không `INCR` theo số lần delivery.

Với nghiệp vụ như chốt giá, tồn kho hay quyền truy cập, cache vẫn không thay thế thao tác tại nguồn có bảo đảm giao dịch thích hợp.

## 12. Khi đối soát cần xem nhiều tầng cache

Kiến trúc ví dụ:

```text
Client -> Caffeine L1 instance A/B/C -> Redis L2 -> Pricing database
```

| Nơi có thể lệch | Nguyên nhân | Cách phát hiện/khắc phục |
| --- | --- | --- |
| **L1 Caffeine A** | A bỏ lỡ event, hoặc nạp từ trước commit | Fan-out có độ bền phù hợp, TTL L1, version watermark |
| **L1 Caffeine B** | B chưa chạy khi publish pub/sub | On-start/reconnect đối soát generation/version |
| **L2 Redis** | Timeout hoặc evict thất bại | Retry/backoff, đối soát version, TTL |
| **Source read replica** | Replica lag sau commit primary | Đọc primary khi cần version đủ mới hoặc chờ replication có giới hạn |
| **Publisher/broker** | Backlog, event bị giao lại | Theo dõi outbox pending và consumer lag/offset |
| **Projection cache phụ thuộc** | Giá sản phẩm đổi nhưng danh sách/giỏ chưa được invalidation | Mapping phụ thuộc, event theo domain, reconciliation theo namespace |

**Đối soát L2 không tự chứng minh L1 đúng.** Nếu L1 trả hit trước khi hỏi Redis, cache Redis mới không ngăn B phục vụ value cũ. Khi triển khai event invalidation theo nhiều instance, xác định rõ thời điểm một consumer ACK có ý nghĩa gì: đã xóa một cache dùng chung, đã gửi tín hiệu cho các instance, hay đã nhận xác nhận từ mọi instance đang hoạt động?

Một event bus có message delivery bền có thể giúp consumer catch up sau restart, nhưng một **instance mới** vẫn cần trạng thái generation/đồng bộ phù hợp; tránh giữ cache local không giới hạn sau khi mất kết nối dài.

## 13. Không nên chỉ dựa vào TTL để “tự sửa”

TTL là đường phòng thủ bổ sung khi invalidation lỗi. Ví dụ L2 Redis TTL 5 phút và L1 Caffeine TTL 30 giây có thể hạn chế thời gian bản sao vật lý còn được coi là hit theo provider. Tuy vậy:

- Nếu reader **nạp lại value cũ từ replica trễ**, TTL mới có thể được tính từ lần nạp mới, dù dữ liệu nguồn đã cũ.
- Nếu cache sử dụng **expire-after-access**, mỗi lượt đọc có thể gia hạn entry, không giới hạn tuổi tính từ lần nguồn ghi.
- Nếu hệ thống dùng **stale-while-revalidate/stale-if-error**, đường đọc có thể trả stale theo một chính sách khác TTL vật lý.
- Nếu key nhạy với **thu hồi quyền**, không thể tùy tiện nói “tối đa chờ TTL” khi nghiệp vụ bảo mật yêu cầu hiệu lực sớm hơn.

**Chốt độ mới theo nguồn** bằng version/checkpoint, lag và hợp đồng staleness; đừng suy TTL tự đủ để bảo đảm “mọi cache đúng sau N giây”.

## 14. Chống cache stampede khi phải xử lý lại nhiều sự kiện

Giả sử broker phục hồi sau 10 phút gián đoạn và phát lại 100.000 sự kiện invalidation. Nếu mỗi event xóa key, nhiều key nóng sẽ miss gần như đồng thời, gây tải database/search service.

Các biện pháp:

1. **Gộp sự kiện trùng theo aggregate** khi hợp đồng cho phép; một lần evict sau nhiều cập nhật cùng key có thể đủ, nhưng không bỏ qua thay đổi có ảnh hưởng đến projection khác.
2. **Giới hạn consumer concurrency/rate:** không để retry và replay quét dồn mọi key một lúc; vẫn theo dõi lag.
3. **Single-flight cho read-through/cache-aside:** nhiều request cùng miss một key nên chia sẻ tải nguồn trong phạm vi thích hợp.
4. **Batch load và backpressure:** gom các key miss để đọc nguồn theo lô giới hạn, không gây N+1 hoặc quá nhiều truy vấn song song.
5. **Warm-up có chọn lọc:** sau đợt invalidation lớn, chỉ nạp nhóm key nóng, không warm-up tất cả key từng có.
6. **Admission/eviction:** tránh đẩy key một lần hoặc value quá lớn vào RAM lúc hệ thống đang phục hồi.
7. **Theo dõi phiên bản:** khi replay nhiều event cũ, tránh cache churn không cần thiết nếu đã có chứng cứ rằng cache ở version mới hợp lệ.

Lưu ý giảm tần suất invalidation **không được làm mất cập nhật cần thiết**. Nếu trạng thái cần hủy cache ngay vì quyền truy cập đã bị thu hồi, việc trì hoãn replay để bảo vệ QPS có thể không được chấp nhận; phải dùng đường xác minh quyền theo nguồn có thẩm quyền.

## 15. Thiết kế đối soát theo mức độ quan trọng

Một cách phân tầng:

| Nhóm | Yêu cầu điển hình | Giải pháp |
| --- | --- | --- |
| **Catalog mô tả** | Chấp nhận stale ngắn | Outbox + retry, TTL, sampling reconciliation |
| **Giá hiển thị** | Cần tương đối mới, có SLO lag | Outbox/CDC, theo dõi commit-to-evict, đối soát version |
| **Giá chốt đơn** | Không chấp nhận giá cache sai làm quyết định | Xác minh/commit tại Pricing có thẩm quyền |
| **Số dư/ledger** | Không được mất ghi đã ACK theo chính sách nguồn | Transaction nguồn chuẩn; cache chỉ phục vụ dữ liệu tham khảo |
| **Quyền truy cập** | Thu hồi theo thời hạn nghiệp vụ/bảo mật | Decision path kiểm tra nguồn có bảo đảm phù hợp; invalidate/bypass |

Khi thiết kế lịch đối soát, hãy trả lời:

- Có thể quét **toàn bộ aggregate thay đổi** theo commit sequence, hay chỉ sample cache?
- Bao lâu phải phát hiện và sửa **một event bị mất**?
- Khi đối soát nhận biết record khác version nhưng Redis có key trống, có cần refresh hay chỉ cần xác nhận cache miss đã an toàn?
- Khi source gặp lỗi, có được trả stale không, và trong bao lâu?
- Mỗi tenant/namespace chịu được bao nhiêu QPS đối soát và bao nhiêu key scan mỗi đợt?

Đối soát nhằm **phục hồi tính đúng theo hợp đồng**, không phải một job khổng lồ chạy không giới hạn rồi làm sập nguồn trong lúc sự cố.

## 16. Bộ metric cho retry, idempotency và đối soát

| Metric | Điều cần biết |
| --- | --- |
| `outbox_pending_count`, `oldest_pending_age` | Có ý định phát sự kiện nào bị giữ quá lâu sau commit? |
| `publisher_attempts/retries/failures` | Broker có nhận event đều không? |
| `consumer_delivery_count`, `duplicate_event_count` | Delivery lặp bao nhiêu lần, dedup có hiệu quả không? |
| `cache_invalidation_attempts/failures` | Redis/L1 evict có bị lỗi, timeout, không rõ kết quả? |
| `retry_attempts_by_reason`, `retry_queue_age` | Lỗi tạm thời hay bug vĩnh viễn? Retry có tạo bão? |
| `dlq_size`, `oldest_dlq_event_age` | Có sự kiện chưa sửa được, sắp vượt SLO không? |
| `commit_to_invalidation_lag_ms` | Từ commit tới các cache liên quan hội tụ mất bao lâu? |
| `reconciliation_scanned/checked/repaired` | Đối soát đã kiểm tra được bao nhiêu và sửa bao nhiêu? |
| `version_mismatch_rate` | Tỷ lệ cache/sample cũ so với nguồn đáng tin cậy |
| `source_qps`, `source_latency_p95/p99` | Retry/evict/refill có làm nguồn quá tải? |
| `cache_hit_ratio`, `evictions`, `memory_used` | Churn và chi phí bộ nhớ khi replay |
| `post_commit_unresolved_age` | Tuổi lớn nhất của cập nhật đã commit nhưng chưa có bằng chứng được xử lý theo hợp đồng |

**Phân biệt hai metric:**

- **Event delivered/ACKed:** chứng minh đạt mốc của broker/consumer theo giao thức.
- **Cache/source version mismatch:** chứng minh mức lệch dữ liệu được **đối soát**, thường trên phạm vi mẫu hoặc tập aggregate.

Không tuyên bố toàn bộ cache đúng nếu chỉ có `outbox_pending_count=0`. Đối soát mẫu có thể bỏ sót lỗi hiếm, nên phải công bố phạm vi và độ tin cậy phép đo. Tránh đưa `eventId`, `productId` hoặc toàn bộ cache key vào label metric vì cardinality bùng nổ; dùng log/trace lấy mẫu và nhóm theo namespace/loại lỗi.

Độ trễ `commit_to_invalidation` cần ghi rõ **điểm kết thúc đo**: Redis evict, L1 các instance đã nhận, hay read path không còn trả version cũ. Các mức này khác nhau và cần phân biệt khi báo SLO.

## 17. Kiểm thử hành vi lỗi và thử lại

Các test quan trọng phải **điều khiển thời điểm** commit, publish, ACK, cache effect và crash; chạy tuần tự “UPDATE rồi GET” là chưa đủ.

| Test | Tình huống cưỡng bức | Kết quả mong muốn |
| --- | --- | --- |
| **Rollback** | DB update rồi rollback | Không có event outbox đã commit hay invalidation như một thay đổi thành công |
| **Crash sau commit** | DB commit, dừng API trước callback | Outbox vẫn giữ ý định đã commit; publisher sau restart tiếp tục |
| **Publish timeout không rõ kết quả** | Broker đã nhận nhưng publisher mất ACK | Event có thể publish lại cùng `eventId`; consumer chịu được lặp |
| **Crash trước ghi published** | Broker ACK nhưng DB outbox chưa đổi trạng thái | Sau restart publish lại; không mất sự kiện |
| **Duplicate DEL** | Giao hai lần cùng event | Cache vẫn hợp lệ theo mục tiêu evict; không phát sinh sai nghiệp vụ |
| **Redis timeout sau DEL** | DEL chạy nhưng response mất | Retry không làm giá trị cũ tái xuất hiện chỉ vì retry |
| **Event đảo thứ tự** | v19 đến trước v18 | Không ghi v18 đè v19 |
| **Cache key trống** | Evict v19 xong, event v18 mới đến | Không được dùng việc key trống làm cớ put value v18 |
| **DLQ** | Event schema lỗi vĩnh viễn | Sự kiện vẫn được giữ trong đường khôi phục, có cảnh báo và replay |
| **Checkpoint lỗi giữa batch** | Một event trong batch fail | Không nhảy checkpoint qua event chưa xử lý |
| **Read-fill race** | Reader load v18, writer commit v19/evict, reader put v18 | Bảo vệ theo version/generation hoặc chứng minh giới hạn stale |
| **Multi-instance Caffeine** | Instance B offline khi A xử lý event | B đối soát/catch-up khi quay lại hoặc không trả stale quá hợp đồng |
| **Replay storm** | Phát lại 100.000 event cùng lúc | Consumer và source có rate/concurrency limit |
| **Client retry command** | DB commit nhưng HTTP response mất | Không tạo nghiệp vụ trùng nếu API hứa idempotency |
| **Nguồn replica trễ** | Cache miss sau commit nhưng loader đọc version cũ | Không ghi version cũ như đã đạt mốc mới nếu hợp đồng cấm |

### Test timeline cho retry sau timeout

```text
Given:
    DB.product42 = version 18
    Redis.product42 = version 17
    Outbox contains ProductChanged(eventId=E, version=18)

When:
    Consumer sends DEL and Redis executes it
    Network drops DEL response
    Consumer retries the same event E

Then:
    Redis key remains absent after repeated DEL
    Consumer can ACK after the operation is considered complete
    Source remains version 18
    No duplicate business UPDATE has happened
```

Nếu một reader kịp nạp version 18 giữa hai lần DEL, retry DEL sẽ xóa entry **đúng nhưng không cần thiết**; test cũng nên đo thêm miss/refill. Đừng mô tả điều đó là “idempotency của toàn hệ thống” khi có các tác nhân xen giữa.

## 18. Bài tập thực hành: hậu commit bị gián đoạn

Một Pricing service chạy ba instance. Nguồn chuẩn là PostgreSQL, Redis L2 lưu giá hiển thị với TTL 5 phút, mỗi instance có Caffeine L1 TTL 30 giây. Một outbox publisher phát `PriceChanged(eventId, tenantId, productId, version)` và consumer xóa key giá. Đơn hàng chốt giá bằng Pricing source, không dựa vào cache hiển thị.

**Kịch bản:**

1. Pricing commit thay đổi giá sản phẩm 42 từ `v17` sang `v18` và thêm event `E18` vào outbox.
2. Publisher gửi `E18` tới broker nhưng crash **trước khi đánh dấu outbox đã publish**.
3. Consumer đầu tiên nhận `E18`, gọi Redis `DEL` thành công nhưng **mất phản hồi**.
4. Publisher phục hồi và gửi lại `E18`, consumer retry invalidation.
5. Sau đó Pricing commit `v19`, nhưng vì một worker bị chậm, consumer nhận event `E19` **trước** event `E18` ở một nhánh replay khác.
6. Instance B offline suốt quá trình, sau đó khởi động lại.

**Yêu cầu:**

1. Chỉ ra vì sao outbox phải nằm trong **cùng transaction** với update và vì sao `E18` có thể xuất hiện nhiều lần mà không phải bug của broker.
2. Phân biệt **ACK publish** và **ACK xử lý cache**. Tại bước 3, mất phản hồi `DEL` có chứng minh key vẫn tồn tại không?
3. Giải thích vì sao retry `DEL` cùng key thường an toàn hơn gửi `SET` với value từ `E18`.
4. Đề xuất cách consumer ngăn `E18` làm ghi lùi `v19` nếu chọn update value thay vì evict.
5. Đặt thời hạn retry, backoff/jitter, số task đồng thời và trạng thái DLQ; xác định khi nào một sự kiện không được ACK/đánh dấu hoàn tất.
6. Với instance B, cần cơ chế nào để không tiếp tục trả value L1 cũ khi quay lại? Việc Redis đã evict đủ chưa?
7. Thiết kế một vòng đối soát version theo danh sách sản phẩm có thay đổi kể từ checkpoint; nêu cách không bỏ sót event khi xử lý batch bị lỗi.
8. Viết ít nhất bảy metric để phát hiện outbox tồn đọng, invalidation lỗi, sự kiện trùng, version mismatch, bộ nhớ và QPS nguồn.
9. Nếu client timeout sau khi Pricing commit `v19` rồi retry request đổi giá, event dedup có đủ ngăn nghiệp vụ thực hiện lại không? Cần bổ sung gì ở API?

**Gợi ý:** Outbox có thể publish lặp vì crash sau broker ACK; consumer chịu được lặp và ACK sau effect phù hợp. Redis `DEL` lặp không tái tạo giá cũ, nhưng có thể tăng miss khi một value mới đã được nạp giữa hai lần xóa. Event cũ dùng để `SET` phải chịu quy tắc version, kể cả khi key trống. L1 B cần đồng bộ/đối soát; đối soát nguồn theo version/checkpoint giúp phát hiện sai lệch ngay cả khi luồng event gặp sự cố.

## 19. Checklist trước khi đưa vào production

- [ ] Nguồn chuẩn và điểm **commit** nghiệp vụ được xác định rõ.
- [ ] Đã tách retry **lệnh nghiệp vụ**, retry **publish event** và retry **cache effect**.
- [ ] Có command idempotency khi client có thể gửi lại một ghi không idempotent.
- [ ] Outbox lưu cùng transaction với thay đổi nguồn; eventId ổn định khi publish lại.
- [ ] Publisher chỉ đánh dấu published sau broker ACK theo hợp đồng; hiểu rằng published không chứng minh cache đã hội tụ.
- [ ] Consumer chịu được at-least-once/duplicate delivery và có chính sách ACK sau khi effect cần thiết hoàn tất.
- [ ] Evict lặp có hành vi chấp nhận được; nếu update value thì có kiểm soát thứ tự/sourceVersion nguyên tử.
- [ ] Không dùng cache key đang trống làm bằng chứng một event cũ được phép ghi.
- [ ] Có retry budget, exponential backoff, jitter, concurrency limit và đường DLQ/replay bền.
- [ ] Không bỏ qua checkpoint/offset của event chưa hoàn tất khi cần bảo đảm không mất.
- [ ] Có đối soát dựa trên version/commit sequence hoặc sampling thích hợp; không chỉ trông vào TTL.
- [ ] Đã thiết kế invalidation/đối soát cho Redis, Caffeine nhiều instance và các projection phụ thuộc.
- [ ] Khi replica chậm hoặc read-fill race, không nạp value sai phiên bản vào cache theo hợp đồng.
- [ ] Replay/batch invalidation có giới hạn tải nguồn và chống cache stampede.
- [ ] Có test rollback, crash sau commit, timeout không rõ kết quả, event lặp/sai thứ tự, DLQ và multi-instance.
- [ ] Theo dõi outbox age, consumer lag, retry/DLQ, version mismatch, stale, latency, QPS nguồn và memory.

## Kết luận

**Cập nhật cache sau commit là một quy trình có thể thất bại độc lập với transaction nguồn.** Để bảo đảm dữ liệu dần hội tụ mà không làm sai nghiệp vụ, cần thiết kế **phát lại an toàn**, **thử lại có giới hạn** và **đối soát có thẩm quyền**. Transactional outbox giúp giữ ý định hậu commit; eventId và idempotency xử lý giao lặp; sourceVersion và thao tác có điều kiện ngăn ghi lùi; retry/backoff/DLQ giúp xử lý lỗi dài; còn reconciliation phát hiện sai lệch khi thông báo bị bỏ sót. Caffeine, Redis và Spring Cache là những thành phần thực thi bản sao, không thay thế điểm commit của nguồn. Hiệu quả cuối cùng cần được chứng minh bằng độ mới, độ trễ, tải nguồn, khả năng phục hồi và ngân sách dung lượng.
