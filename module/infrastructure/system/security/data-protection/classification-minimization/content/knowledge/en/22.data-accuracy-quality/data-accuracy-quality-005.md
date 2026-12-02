# Duplicate data — Nhận diện và xử lý dữ liệu trùng lặp an toàn

## 1. Duplicate data là gì và vì sao ảnh hưởng đến bảo vệ dữ liệu?

**Duplicate data** là tình trạng nhiều bản ghi, sự kiện hoặc đối tượng dữ liệu cùng biểu diễn **một thực thể hoặc một sự kiện nghiệp vụ** theo tiêu chí đã định, trong khi hệ thống đáng lẽ chỉ lưu hoặc xử lý một đại diện chuẩn cho mục đích đó. Ví dụ một đơn giao hàng bị ghi hai lần sau khi API retry, hoặc một khách hàng có hai hồ sơ vì tên/số liên hệ được nhập khác định dạng.

Trong chương **Accuracy và chất lượng**, duplicate data trước hết là vấn đề **độ chính xác và tính toàn vẹn**: một khách bị đếm thành hai người, một đơn bị tính hai lần doanh thu, hoặc một yêu cầu xóa chỉ áp cho một trong hai hồ sơ. Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, dữ liệu trùng còn tác động đến **phân loại, tối thiểu hóa, phạm vi chia sẻ, masking, retention, xóa, log, bản sao và dữ liệu kiểm thử**.

Ví dụ: cùng một khách hàng có hai hồ sơ:

~~~text
customers
CUST-0142 | tenant_A | "Nguyen Van An"  | contact_ref_1
CUST-0885 | tenant_A | "Nguyễn Văn An"  | contact_ref_1
~~~

Hai dòng có vẻ liên quan, nhưng **không đủ bằng chứng** để tự động khẳng định chúng là cùng một người. Nếu xác minh đúng là hai hồ sơ của cùng chủ thể, việc duy trì cả hai ngoài nhu cầu có thể gây:

- Gửi hai thông báo hoặc ghi nhận hai tài khoản trong thống kê.
- Quyền truy cập và nhãn dữ liệu không đồng nhất.
- Một bản ghi được cập nhật địa chỉ còn bản kia lỗi thời.
- Một hồ sơ đã xóa theo yêu cầu nhưng hồ sơ còn lại vẫn lưu dữ liệu.
- Data warehouse, CRM và nhà cung cấp nhận thông tin trùng làm tăng phạm vi dữ liệu.
- Merge sai dẫn tới **gán đơn hàng hoặc thông tin cá nhân của người này cho người khác**.

**Mục tiêu không phải xóa mọi dữ liệu trông giống nhau**, mà là xác định đúng thế nào là trùng, chứng minh khi nào được hợp nhất, ngăn trùng mới phát sinh và xử lý những dữ liệu liên quan trong suốt vòng đời.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt duplicate record, duplicate event, duplicate delivery, redundant copy và các giá trị lặp hợp lệ.
2. Xác định business key, phạm vi tenant và quy tắc nhận diện trùng theo nghiệp vụ.
3. Thiết kế kiểm tra exact match, normalized match, probabilistic/fuzzy match cùng ngưỡng review.
4. Áp các kỹ thuật SQL như `GROUP BY`, `ROW_NUMBER()`, unique constraint và upsert đúng ngữ cảnh.
5. Thiết kế idempotency cho API, consumer, batch/ETL để ngăn tạo trùng do retry.
6. Hợp nhất hồ sơ bằng quy trình có provenance, xung đột thuộc tính và quyền kiểm tra.
7. Phân tích tác động của dedup đối với classification, purpose, quyền, bản sao, retention và deletion.
8. Thiết kế test và chỉ số đo chất lượng mà không thu hoặc rò rỉ thêm dữ liệu cá nhân.

## 2. Những trường hợp trông giống nhau nhưng không đồng nghĩa trùng

Để xử lý đúng, phải xác định **đơn vị thực thể/sự kiện** và **mục đích** trước khi so sánh.

| Hiện tượng | Ví dụ | Có phải duplicate cần loại? |
|---|---|---|
| **Exact duplicate record** | Hai dòng cùng tenant, cùng external event ID, cùng nội dung đại diện một sự kiện | Thường là có, sau kiểm tra ràng buộc |
| **Semantic duplicate** | Hai hồ sơ khách với tên và liên hệ biến thể, xác minh cùng người | Có thể, nếu đủ bằng chứng và quyền |
| **Duplicate delivery** | Broker gửi cùng event ID nhiều lần do at-least-once | Consumer phải xử lý idempotent |
| **Redundant copy** | Cùng dữ liệu trong staging, cache, warehouse | Đây là bản sao; cần review storage minimization, không nhất thiết merge hàng |
| **Legitimate repetition** | Một khách mua cùng sản phẩm hai lần | Hai giao dịch hợp lệ, không xóa |
| **Shared attribute** | Hai người dùng chung số điện thoại gia đình | Không suy ra cùng một người |
| **Coincidental match** | Hai khách có cùng họ tên | Không đủ chứng cứ hợp nhất |
| **Historical version** | Hai phiên bản địa chỉ trong lịch sử thay đổi | Có thể cần giữ cho mục đích audit/đối soát |
| **Multi-valued relation** | Một user có nhiều role hoặc nhiều đơn | Không được DISTINCT/merge sai quan hệ |
| **Event recurrence** | `page_view` mỗi lần truy cập cùng trang | Có thể là các event độc lập hợp lệ |

### 2.1. “Giống chuỗi” và “cùng thực thể” là hai mệnh đề khác nhau

Hai dòng giống `email` không luôn biểu diễn một người; hai dòng khác `email` cũng có thể thuộc một người. Quyết định phụ thuộc domain: đơn hàng, pháp nhân, tài khoản, người liên hệ, giao dịch và thông báo có **tiêu chí duy nhất khác nhau**.

Trước khi làm dedup, cần trả lời:

- Thực thể nào cần duy nhất: `customer_profile`, `account`, `order`, `shipment` hay `event`?
- Duy nhất trong **tenant**, nhà cung cấp hay toàn nền tảng?
- Duy nhất theo thời điểm hay suốt vòng đời?
- Có trường hợp hợp lệ một người giữ hai tài khoản không?
- Dữ liệu cần giữ lại để chứng minh lịch sử và giao dịch hay không?
- Những ràng buộc nào phụ thuộc purpose hoặc hợp đồng?

**Không đặt unique toàn cục** lên email hoặc số điện thoại chỉ vì muốn “sạch dữ liệu” nếu nghiệp vụ cho phép liên hệ chung hoặc tài khoản nhiều tenant.

## 3. Taxonomy lỗi trùng lặp theo nguồn phát sinh

| Nguồn | Cách phát sinh | Dấu hiệu | Kiểm soát phù hợp |
|---|---|---|---|
| **Form/UI** | User bấm Submit hai lần | Request gần nhau, cùng ý định | Disable duplicate submission + idempotency ở backend |
| **API retry** | Client timeout rồi gửi lại | Cùng idempotency key | Store outcome và trả kết quả cũ |
| **Message broker** | At-least-once delivery, re-delivery sau crash | Cùng event ID, consumer nhận nhiều lần | Inbox/idempotent consumer |
| **ETL replay** | Job backfill lại kỳ đã tải | Trùng source event/business key | Merge key, checkpoint, replay strategy |
| **CDC/replication** | Snapshot + stream overlap | Cùng bản ghi/LSN theo pipeline | Snapshot boundary và ordering |
| **Manual entry** | Nhập lại do tìm kiếm không thấy | Tên/liên hệ gần giống | Search-before-create và review |
| **Data migration** | Hai hệ thống nguồn cấp ID khác nhau | Nhiều profile chỉ một người | Identity resolution với provenance |
| **Normalization** | Unicode, khoảng trắng, dấu, định dạng số | Chuỗi khác nhưng cùng giá trị chuẩn | Canonicalization được kiểm soát |
| **Merge nhiều nguồn** | CRM và support đều lưu contact | Trùng thực thể, khác metadata | Entity resolution và ownership |
| **Join fan-out** | JOIN một-nhiều khiến order thành nhiều dòng | Số dòng tăng sau JOIN | Kiểm tra cardinality/aggregation đúng |
| **Cache và index** | Rebuild không xóa key cũ | Bản biểu diễn tìm kiếm trùng | Versioning, upsert và cleanup |
| **Restore/rollback** | Phục hồi snapshot rồi replay sai mốc | Trùng các event đã áp | Restore gate và replay idempotent |

Phân biệt **trùng nguồn** với **trùng do truy vấn** rất quan trọng. Nếu bảng `orders` có một dòng nhưng JOIN với hai `order_items` làm đơn xuất hiện hai lần trong kết quả, không được kết luận database chứa hai đơn và xóa một `order_item`.

## 4. Data accuracy, quality và duplicate data

Duplicate data ảnh hưởng các chiều chất lượng dữ liệu khác nhau:

| Chiều | Tác động khi trùng | Ví dụ |
|---|---|---|
| **Uniqueness** | Nhiều đại diện cho cùng business entity/event | Một event ID xuất hiện 3 lần |
| **Accuracy** | Giá trị phản ánh sai thực tế | Khách được tính hai lần |
| **Consistency** | Bản trùng chứa thông tin trái nhau | Một profile ghi số cũ, một profile ghi số mới |
| **Completeness** | Có nhiều record nhưng vẫn thiếu một trường quan trọng | Hai hồ sơ không record nào có consent hợp lệ |
| **Timeliness** | Dữ liệu lỗi thời được chọn làm canonical | Địa chỉ cũ ghi đè địa chỉ mới |
| **Validity** | Bản ghi không thỏa chuẩn hoặc khóa hợp lệ | Event thiếu `source_event_id` |
| **Integrity** | Quan hệ tham chiếu bị sai khi xóa/merge | Đơn hàng trỏ đến profile đã bị xóa |

### 4.1. Đừng cải thiện một chỉ số bằng cách làm hỏng chỉ số khác

Xóa hàng loạt các dòng trùng exact có thể tăng uniqueness nhưng làm mất lịch sử audit hoặc phá khóa ngoại. Ngược lại, giữ đủ lịch sử vì nghĩa vụ hợp lệ có thể khiến bảng có nhiều phiên bản cùng business key: lúc đó cần phân biệt **bản ghi phiên bản** và **bản ghi hiện hành** thay vì xóa tất cả ngoại trừ một.

### 4.2. Duplicate rate phải có mẫu số và phạm vi rõ

Ví dụ:

~~~text
duplicate_record_rate =
    number_of_extra_records_beyond_one_per_valid_business_key
    / number_of_records_in_scope

duplicate_key_group_rate =
    number_of_business_key_groups_with_more_than_one_record
    / number_of_valid_business_key_groups
~~~

Hai tỷ lệ khác nhau, đều không có nghĩa phổ quát nếu không xác định **business key, phạm vi tenant, thời điểm, tiêu chí hợp lệ và xử lý giá trị thiếu**.

## 5. Chọn business key: điều kiện tiên quyết của dedup

**Business key** là một tổ hợp thuộc tính nghiệp vụ giúp nhận diện một thực thể/sự kiện trong phạm vi xác định, khác với **surrogate key** chỉ là ID kỹ thuật của một hàng.

| Đối tượng | Surrogate key | Business key có thể phù hợp | Lưu ý |
|---|---|---|---|
| Đơn hàng | `orders.id` UUID | `(tenant_id, external_order_ref)` | Mã nguồn phải có tính duy nhất theo contract |
| Shipment | `shipment_id` | `(provider_id, provider_shipment_ref)` | Cùng order có thể nhiều shipment |
| Payment attempt | `attempt_id` | `(tenant_id, provider, provider_attempt_id)` | Không gộp các lần thanh toán hợp lệ |
| Event | `event_row_id` | `(source_system, source_event_id)` | Cần phân biệt event mới với re-delivery |
| Customer profile | `customer_id` | Thường không có một khóa đơn giản toàn cục | Cần quyết định entity resolution |
| Ticket | `ticket_uuid` | `(tenant_id, external_ticket_id)` | Ticket trùng nội dung chưa chắc cùng vụ việc |

### 5.1. Khóa phải có scope

`order_number = 1001` có thể tồn tại hợp lệ ở tenant A và tenant B. Unique chỉ theo `order_number` có thể tạo collision hoặc làm rò rỉ việc tồn tại đơn của tenant khác qua lỗi đăng ký.

Ví dụ nên xét:

~~~text
business_key = (source_system, tenant_id, external_order_ref)
~~~

Nếu `source_system` và `tenant_id` là thành phần tin cậy có thể xác minh, một chỉ số duy nhất theo ba thành phần này giúp ngăn một mã external được tạo lại ngoài ý muốn **trong đúng phạm vi nguồn**.

### 5.2. Missing/NULL business key

Một giá trị `NULL` không tự bằng `NULL` khác theo nhiều semantics SQL. Không được dùng `GROUP BY COALESCE(email, 'UNKNOWN')` rồi gộp tất cả hồ sơ không có email thành một khách.

Khi một business key bắt buộc, hãy **kiểm tra NOT NULL** hoặc quarantine record thiếu khóa. Nếu không thể có khóa, cần matching theo những thuộc tính khác hoặc workflow review, không cưỡng ép merge thiếu chứng cứ.

### 5.3. Business key có thể thay đổi

Số điện thoại, email, tên và địa chỉ có thể đổi, bị tái sử dụng hoặc dùng chung. Đừng chọn chúng làm khóa canonical bất biến cho một con người nếu không phù hợp nghiệp vụ. Một hệ thống có thể dùng ID nội bộ bền vững, còn email/phone chỉ là **tín hiệu tìm ứng viên trùng**, kèm xác minh bổ sung.

## 6. Exact duplicate: phát hiện trùng theo khóa và nội dung

Exact duplicate thường là trường hợp dễ xác định nhất khi contract quy định một sự kiện chỉ xuất hiện một lần.

Giả sử có bảng staging:

~~~text
raw_order_events(
  ingest_id,
  tenant_id,
  source_system,
  source_event_id,
  order_ref,
  event_type,
  payload_hash,
  observed_at,
  ingested_at
)
~~~

Nếu mỗi `(tenant_id, source_system, source_event_id)` phải duy nhất, có thể tìm nhóm bị lặp:

~~~sql
SELECT
    tenant_id,
    source_system,
    source_event_id,
    COUNT(*) AS copies_count
FROM raw_order_events
WHERE source_event_id IS NOT NULL
GROUP BY tenant_id, source_system, source_event_id
HAVING COUNT(*) > 1;
~~~

**Đọc kết quả:** truy vấn tìm **nhóm khóa lặp** theo giả định contract. Nó chưa chứng minh các payload giống nhau hoặc việc merge có thể an toàn: hai event cùng ID nhưng nội dung khác có thể biểu thị **lỗi nguồn, reuse ID, tấn công hoặc corruption**.

### 6.1. Cùng ID nhưng payload khác

Nếu một event ID lặp với hai payload hash khác nhau, không chọn bản “mới hơn” mù quáng. Cần:

1. Quarantine nhóm xung đột theo chính sách.
2. Kiểm tra version contract, nguồn phát, thời điểm, ordering và chữ ký khi có.
3. Xác định ID bị reuse hay có lỗi cập nhật.
4. Chọn hành động do owner có thẩm quyền phê duyệt.
5. Giữ metadata audit đủ để điều tra nhưng không chép raw PII không cần.

Hash nội dung có ích để nhận biết **có thay đổi hay không**, nhưng hash giống nhau không phải bằng chứng pháp lý tuyệt đối về cùng thực thể, và hash của dữ liệu cá nhân vẫn có thể bị đối chiếu.

### 6.2. Nguyên tắc về giá trị lặp hợp lệ

Cùng `order_total`, cùng `customer_id` hoặc cùng timestamp gần nhau không đủ để gọi là duplicate. Một khách có thể đặt hai đơn giống hệt trong một phút. Chỉ gộp khi business key/idempotency context cho thấy hai record đại diện một hành động duy nhất.

## 7. SQL ROW_NUMBER để chọn ứng viên canonical, không xóa vội

Một cách chọn một dòng đại diện trong nhóm duplicate:

~~~sql
WITH ranked AS (
    SELECT
        ingest_id,
        tenant_id,
        source_system,
        source_event_id,
        payload_hash,
        observed_at,
        ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, source_system, source_event_id
            ORDER BY observed_at DESC NULLS LAST,
                     ingested_at DESC,
                     ingest_id DESC
        ) AS rn
    FROM raw_order_events
    WHERE source_event_id IS NOT NULL
)
SELECT *
FROM ranked
WHERE rn > 1;
~~~

Ở đây `rn > 1` chỉ tạo **danh sách dòng phụ theo luật xếp hạng minh họa**. Chưa được `DELETE` chỉ vì `rn > 1`:

- Event có thể có revision/correction được phép.
- `observed_at` do client khai có thể không đáng tin.
- Payload khác nhau có thể cần review.
- Một số dòng đã được dùng làm tham chiếu bởi job/downstream.
- Nghĩa vụ giữ audit có thể cần giữ lịch sử event.

**Lựa chọn canonical phải ổn định và có thứ tự tiebreaker**, nếu không hai lần chạy có thể chọn hai bản khác nhau. Với hồ sơ con người, không được dùng `ROW_NUMBER` theo ngày mới nhất như tiêu chí xác minh “cùng người”.

### 7.1. Preview trước, thực thi sau

Quy trình giảm rủi ro:

~~~text
Detect candidate groups
    -> inspect key/payload conflicts
    -> classify impact and authorized scope
    -> choose canonical rule
    -> dry-run on synthetic/protected test data
    -> approve remediation
    -> migrate references / handle duplicates
    -> verify quality + rights + lifecycle
~~~

Một câu SQL xóa được N dòng **không đủ để xác nhận thành công** nếu báo cáo BI, API, search hoặc yêu cầu xóa vẫn tham chiếu sai.

## 8. Ngăn trùng từ database: unique constraint và UPSERT

Phòng ngừa tạo duplicate thường ít rủi ro hơn việc xử lý các bản đã nhân rộng.

### 8.1. Unique key cho đối tượng có định danh nghiệp vụ đáng tin

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE external_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    source_system TEXT NOT NULL,
    external_order_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_external_order_per_source
        UNIQUE (tenant_id, source_system, external_order_ref)
);
~~~

**Điều kiện áp dụng:** tổ chức đã xác minh `external_order_ref` thực sự duy nhất cho một đơn trong nguồn và tenant. Nếu một source cho phép tái sử dụng mã theo kỳ, cần thêm thành phần business key tương ứng. Không sao chép constraint này sang mọi domain.

### 8.2. Upsert có điều kiện

~~~sql
INSERT INTO external_orders (
    id, tenant_id, source_system, external_order_ref, status
)
VALUES (
    :new_id, :trusted_tenant_id, :source_system,
    :external_order_ref, :status
)
ON CONFLICT (tenant_id, source_system, external_order_ref)
DO NOTHING;
~~~

`DO NOTHING` phù hợp khi trùng nghĩa là “đã ghi rồi” và không cần cập nhật bản ghi. Nó **không tự chứng minh** payload mới hoàn toàn giống payload cũ. Với sự kiện giao dịch hoặc payment, cần xử lý **cùng key + payload khác** theo conflict policy rõ ràng, không âm thầm bỏ thông tin.

Nếu dùng `DO UPDATE`, phải định nghĩa:

- Những trường được phép thay đổi.
- Điều kiện version/ordering/concurrency.
- Có được sửa `tenant_id`, owner hoặc classification không?
- Có thể làm ghi đè giá trị đúng bằng dữ liệu lỗi thời không?
- Có cần audit trước/sau và quyền actor không?

### 8.3. Unique NULL, soft delete và dữ liệu lịch sử

Trong PostgreSQL và nhiều SQL DB, unique constraint truyền thống có semantics đặc biệt với `NULL`; nhiều giá trị NULL có thể cùng tồn tại. PostgreSQL có khả năng `NULLS NOT DISTINCT` ở các phiên bản hỗ trợ, nhưng chỉ dùng nếu business semantics thực sự coi NULL bằng nhau.

Với soft delete, một partial unique index như “chỉ unique khi `deleted_at IS NULL`” có thể đúng với một số entity, nhưng lại mở khả năng tái tạo cùng mã khi bản cũ bị soft-delete. Cần phân tích identity, retention, restore và việc có được reuse key hay không, không tự dùng partial index chỉ để vượt constraint.

### 8.4. Constraint không thay authorization

Một unique violation có thể bộc lộ rằng một ID hoặc email đã tồn tại. Cần giới hạn thông báo lỗi, rate limiting phù hợp và không cho người dùng suy luận dữ liệu tenant khác từ message chi tiết của DB. Quyền CREATE/UPDATE phải vẫn kiểm tra đúng actor, tenant và purpose.

## 9. Idempotency cho API: retry không tạo nhiều giao dịch

Một request có thể đã thành công ở server nhưng client nhận timeout. Nếu client gửi lại, hệ thống phải biết đây là **cùng một ý định** hay **giao dịch mới hợp lệ**.

### 9.1. Idempotency key

Ví dụ một API tạo đơn có thể nhận:

~~~text
POST /orders
Idempotency-Key: idem-test-7f21

body: {
  tenant_ref: "TENANT-TEST-A",
  cart_ref: "CART-TEST-42",
  delivery_option: "STANDARD"
}
~~~

Idempotency key cần được **scope đúng theo principal/tenant/operation**, không được tin rằng key ngẫu nhiên tự thay authorization. Backend lưu trạng thái yêu cầu và outcome trong thời hạn theo nghiệp vụ.

| Tình huống | Hành vi phù hợp |
|---|---|
| Key mới, payload hợp lệ | Thực hiện đúng một lần theo contract |
| Cùng key, cùng payload, request đã hoàn tất | Trả outcome đã ghi, không tạo đơn thứ hai |
| Cùng key khi request đang chạy | Chặn/đợi hoặc trả trạng thái đang xử lý theo thiết kế |
| Cùng key nhưng payload khác | Báo conflict, không âm thầm tạo hoặc đổi đơn |
| Key hết thời hạn | Cần chính sách rõ về retry, tái sử dụng và hậu quả |
| Key từ tenant khác | Không dùng chung outcome/dữ liệu; vẫn xác thực và authorize |

### 9.2. Giả mã xử lý an toàn

~~~text
function createOrder(request, principal):
    authorize(principal, action="orders.create", tenant=request.tenant)
    key = requireValidIdempotencyKey(request.header)
    scope = (principal.tenantId, principal.subjectId, "orders.create", key)
    payloadDigest = computeSafeCanonicalDigest(request.businessPayload)

    transaction:
        state = lockOrInsertIdempotencyRecord(scope, payloadDigest)

        if state.existsWithDifferentDigest:
            return CONFLICT

        if state.completed:
            return authorizedReplayOfStoredOutcome(state)

        if state.inProgressByAnotherRequest:
            return RETRY_LATER_OR_WAIT

        order = createOnceWithBusinessConstraints(request, principal)
        persistOutcomeAndMarkCompleted(scope, order.reference)

    return minimalOrderResponse(order)
~~~

Đây là **giả mã**, không phải code production. Hệ phân tán có thể cần transaction/outbox/saga; không thể tuyên bố exactly-once end-to-end chỉ vì API có key. Cần xử lý crash ở các mốc commit, timeout và side effects như gửi email, thanh toán hoặc tạo shipment.

### 9.3. Không log body hoặc idempotency token không cần

Khóa idempotency, reference và digest có thể vẫn là metadata nhạy cảm. Không lưu raw credit card/payment fields hoặc request body vào idempotency table chỉ để so sánh. Digest an toàn hơn phải được cân nhắc theo độ dễ đoán của dữ liệu, tránh làm lộ thông tin qua hash công khai.

## 10. Message broker: at-least-once và consumer idempotent

Nhiều broker và pipeline có thể **gửi lại cùng sự kiện** sau timeout, consumer crash hoặc rebalance. “Đã nhận hai lần” không đồng nghĩa “có hai sự kiện nghiệp vụ”.

### 10.1. Event envelope tối thiểu

~~~json
{
  "eventId": "evt-test-1042",
  "eventType": "shipment.delivered",
  "sourceSystem": "shipping-platform",
  "tenantRef": "TENANT-TEST-A",
  "shipmentRef": "SHIP-TEST-42",
  "eventVersion": 3,
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Event thực cần phân loại theo payload và purpose. Ví dụ này **không** chứa tên, email, điện thoại hoặc địa chỉ khách hàng vì consumer đếm số shipment hoàn tất không cần những trường đó.

### 10.2. Inbox/dedup registry theo consumer

~~~text
function onMessage(message):
    validateTrustedProducerAndSchema(message)
    authorizeProcessingPurpose(message)

    transaction:
        inserted = insertInboxIfAbsent(
            consumerName, message.sourceSystem, message.eventId
        )

        if not inserted:
            return ACK_ALREADY_PROCESSED

        updateBusinessStateIdempotently(message)
        writeMinimalOutboxEventIfNeeded(message)

    return ACK_SUCCESS
~~~

Quan trọng:

- `insertInboxIfAbsent` và thay đổi nghiệp vụ phải được đồng bộ giao dịch **trong cùng vùng có khả năng transaction**, hoặc có thiết kế phục hồi tương đương.
- Nếu consumer tạo side effect bên ngoài, cần idempotency ở **đích bên ngoài** hoặc cơ chế outbox/workflow riêng.
- Inbox key phải đủ scope theo nguồn và consumer, tránh collision.
- **Dedup window** phải phù hợp replay/retention và khả năng event đến trễ.
- Không xóa toàn bộ inbox keys quá sớm rồi replay khiến event cũ được áp lại.
- Bất kỳ event ID được reuse với payload xung đột phải được xử lý bằng policy, không mặc định ACK như trùng đúng.

### 10.3. Late arrivals và thứ tự sự kiện

Một shipment có thể phát `IN_TRANSIT`, `DELIVERED` rồi một retry của `IN_TRANSIT` đến sau. Idempotency theo event ID **không đủ** để ngăn trạng thái đi lùi nếu đó là hai event khác nhau. Cần kiểm tra version/sequence/timestamp đáng tin và transition rules.

~~~text
if incoming.eventVersion <= stored.lastAppliedEventVersion:
    ignoreAsStaleOrReview(incoming)
else:
    validateAllowedStateTransition()
    applyAndRecordVersion()
~~~

Event version có thể do producer bảo đảm theo từng aggregate; nếu không có bảo đảm này, cần mô hình ordering khác. Không tự tin rằng `ingested_at` lớn hơn tức nội dung đúng hơn.

## 11. ETL, batch, CDC và lỗi duplicate khi JOIN

### 11.1. Batch replay

Một job chạy lại kỳ tháng có thể ghi thêm các record giống nhau nếu dùng `INSERT` không có merge key hoặc partition strategy.

Phương án:

- Chọn business key và ingestion ID rõ.
- Sử dụng `MERGE`/upsert đúng semantics của engine.
- Có checkpoint và idempotent backfill.
- Phân biệt nguồn snapshot với luồng CDC.
- Rà dữ liệu staging sau khi job fail/retry.
- Kiểm tra dữ liệu được lưu ở queue, landing bucket và DLQ.

Không xóa tất cả rồi ghi lại khi có nghĩa vụ audit, quy tắc access hoặc truy vấn đang hoạt động mà chưa thiết kế transition.

### 11.2. JOIN fan-out không phải duplicate bản ghi nguồn

Giả sử:

~~~text
orders:
ORD-1, total=100

order_items:
ORD-1, ITEM-A
ORD-1, ITEM-B
~~~

Truy vấn:

~~~sql
SELECT o.order_id, o.total, i.item_id
FROM orders o
JOIN order_items i ON i.order_id = o.order_id;
~~~

Sẽ trả hai dòng chứa `ORD-1`, nhưng đây là **hai quan hệ item hợp lệ**. Nếu tính `SUM(o.total)` sau JOIN, doanh thu có thể bị nhân đôi. Cách xử lý là **chọn hạt dữ liệu (grain) phù hợp hoặc pre-aggregate đúng bảng**, không xóa item thứ hai.

Ví dụ:

~~~sql
SELECT SUM(total) AS total_revenue
FROM orders
WHERE status = 'COMPLETED';
~~~

Khi báo cáo cần điều kiện theo item, phải định nghĩa chính xác order-level vs item-level grain, dùng `EXISTS`, pre-aggregation hoặc một chiến lược khác bảo toàn semantics.

### 11.3. Kiểm soát cardinality

~~~text
source_order_rows = count_distinct_orders(orders)
joined_order_rows = count(joined_result)
joined_distinct_orders = count_distinct_orders(joined_result)

if joined_order_rows > joined_distinct_orders:
    investigate_expected_one_to_many_relationship()
~~~

Số dòng tăng sau JOIN có thể là đúng; **cảnh báo khi không phù hợp với contract**, không tự đánh dấu mọi fan-out là dữ liệu trùng cần xóa.

## 12. Normalization và canonicalization — chuẩn hóa trước khi đối sánh

Nhiều bản ghi “không giống chuỗi” vì khác cách biểu diễn. Nhưng chuẩn hóa sai cũng có thể làm hai thực thể khác nhau trông giống nhau.

| Loại dữ liệu | Biến thể thường gặp | Cách tiếp cận |
|---|---|---|
| Unicode | Ký tự tổ hợp hoặc dựng sẵn | Unicode normalization có kiểm thử |
| Tên | Dấu, khoảng trắng, chữ hoa/thường | Chuẩn hóa để sinh ứng viên; không coi tên trùng là chứng minh identity |
| Email | Chữ hoa/thường, khoảng trắng | Đánh giá domain, provider semantics và khả năng liên kết |
| Điện thoại | Prefix nội địa/quốc tế, dấu cách | Chuẩn hóa theo quốc gia/ngữ cảnh; kiểm tra số hợp lệ |
| Địa chỉ | Viết tắt, thứ tự thành phần | Chuẩn hóa theo ngôn ngữ/địa phương, kết hợp bằng chứng khác |
| Mã sản phẩm | Dấu gạch, leading zeros | Tuân theo mã chuẩn và contract nguồn |
| Timestamp | Offset và timezone | Chuyển mốc so sánh nhưng giữ đủ ngữ nghĩa nghiệp vụ |
| Đơn vị đo | kg/g, VND/đơn vị khác | Chuyển đổi có version và quy tắc làm tròn |

### 12.1. Email không phải business key toàn năng

Không mặc định loại bỏ dấu chấm, phần sau dấu cộng hoặc mọi khác biệt chữ hoa cho tất cả email provider: những semantics này **khác nhau theo nhà cung cấp** và một số địa chỉ có thể dùng chung. Nên dùng cách chuẩn hóa có căn cứ, đồng thời giới hạn mục đích xử lý và không dùng email làm khóa nhận diện con người tuyệt đối.

### 12.2. Unicode và tiếng Việt

Tên `Nguyễn Văn An` có thể được biểu diễn bằng Unicode dạng dựng sẵn hoặc tổ hợp dấu. Chuẩn hóa Unicode giúp so sánh nhất quán, nhưng:

- Bỏ toàn bộ dấu có thể làm **hai tên hợp lệ khác nhau** thành một chuỗi.
- Thứ tự tên và tên đệm có thể thay đổi.
- Một người có thể đổi tên.
- Nhiều người có thể cùng họ tên.

Do đó **normalized name chỉ nên là một đặc trưng ghép cặp**, không phải lệnh merge tự động cho hồ sơ khách hàng.

### 12.3. Không ghi bản rõ nhiều hơn vì normalization

Nếu đã có trường tên/email nhạy cảm, chuẩn hóa tạo thêm một dạng dữ liệu có thể liên kết. Hãy xem nó là **dữ liệu cần bảo vệ**, hạn quyền, retention và tránh ghi raw/normalized value vào log hoặc ticket thông thường.

## 13. Fuzzy matching và entity resolution

Khi không có business key đáng tin, hệ thống có thể cần **entity resolution**: quyết định hai record có cùng người, cùng tổ chức hoặc cùng thực thể nghiệp vụ không.

Quy trình thường gồm:

1. **Blocking/candidate generation:** tạo nhóm ứng viên có khả năng trùng thay vì so mọi cặp.
2. **Feature computation:** tính tương đồng từ những thuộc tính được phép (tên, liên hệ, địa chỉ, quan hệ, ID nguồn, bối cảnh).
3. **Scoring:** quy tắc hoặc mô hình ước lượng mức phù hợp.
4. **Thresholding:** phân nhóm high-confidence, ambiguous và non-match.
5. **Human review:** xử lý vùng không chắc chắn theo quyền hạn.
6. **Merge/Link decision:** lưu quyết định, provenance và lý do.
7. **Monitoring:** đánh giá false merges, missed matches và drift khi dữ liệu đổi.

~~~mermaid
flowchart TD
    A["Bản ghi từ nguồn được duyệt"] --> B["Chuẩn hóa trong vùng bảo vệ"]
    B --> C["Candidate blocking<br/>giảm số cặp so sánh"]
    C --> D["Feature matching<br/>theo purpose và quyền"]
    D --> E{"Confidence + risk"}
    E -->|"Độ tin cậy cao<br/>theo policy"| F["Approved automatic link<br/>nếu hợp lệ"]
    E -->|"Không chắc chắn"| G["Human review<br/>evidence tối thiểu"]
    E -->|"Không khớp"| H["Keep separate"]
    G --> I{"Quyết định"}
    I -->|"Same entity"| J["Merge/link plan<br/>provenance + permissions"]
    I -->|"Different"| H
    F --> J
    J --> K["Downstream remediation<br/>test + audit + lifecycle"]
~~~

### 13.1. Confidence không thay bằng chứng và quyền

Một model trả score 0,97 **không tự có nghĩa 97% xác suất đúng** nếu score chưa được hiệu chuẩn và kiểm thử trên dữ liệu đại diện. Đặc biệt với dữ liệu cá nhân, hậu quả **false merge** có thể nghiêm trọng hơn bỏ sót một duplicate: người dùng A có thể thấy giao dịch của B hoặc lịch sử sai bị gán cho tài khoản.

### 13.2. Ngưỡng theo rủi ro

| Kết quả matching | Xử lý tham khảo |
|---|---|
| Match chắc chắn theo khóa được chứng thực | Tự xử lý nếu domain policy cho phép |
| Nhiều bằng chứng phù hợp nhưng không chắc chắn | Đưa vào review, không mở quyền |
| Tên giống nhưng thiếu định danh xác minh | Giữ tách biệt, yêu cầu bằng chứng khác |
| Hai hồ sơ cùng tên nhưng tenant khác | Không cross-merge nếu không có thẩm quyền và mục đích |
| Matching mâu thuẫn về dữ liệu nhạy cảm | Escalate, giữ bảo vệ thận trọng |
| Detector báo “candidate duplicate” | Ghi trạng thái nghi vấn, không gán đã xác nhận |

Không nên dùng một ngưỡng giống nhau cho **event replay** và **hồ sơ người**; mức hậu quả của merge sai khác nhau đáng kể.

### 13.3. Quyền riêng tư khi chạy matching

Entity resolution thường đòi kết hợp dữ liệu từ nhiều nguồn, do đó có rủi ro tạo **profile phong phú hơn**. Trước khi chạy:

- Xác định purpose và người nhận đã được duyệt.
- Chỉ dùng thuộc tính thật sự cần cho matching.
- Giữ xử lý ở vùng có quyền, hạn chế raw export và notebook.
- Không mở rộng quyền đọc chỉ vì hai dataset nằm chung warehouse.
- Giới hạn retention của candidate pairs/features và review evidence.
- Ghi version của matcher và quyết định nhưng không chép toàn bộ hồ sơ vào ticket.

**Đối sánh để khắc phục dữ liệu trùng không tự tạo quyền sử dụng hồ sơ đã nối cho marketing hoặc phân tích mục đích mới.**


## 14. Merge, link và golden record — không phải lúc nào cũng xóa

Với dữ liệu khách hàng, có ba hướng xử lý khác nhau:

| Hành động | Ý nghĩa | Khi có thể phù hợp |
|---|---|---|
| **Ignore replay/duplicate event** | Bỏ qua lần giao nhận lại của cùng event | Event ID và semantics được chứng thực |
| **Link records** | Hai record vẫn tồn tại nhưng cùng tham chiếu thực thể đã xác minh | Cần bảo toàn nguồn gốc/hợp đồng hoặc lịch sử hệ thống |
| **Merge records** | Tạo/chọn hồ sơ canonical và chuyển quan hệ về một đại diện | Nghiệp vụ yêu cầu một hồ sơ hiện hành, có quy tắc xung đột |
| **Retain separate** | Giữ hai hồ sơ riêng | Bằng chứng không đủ hoặc có lý do nghiệp vụ |
| **Quarantine** | Tạm giữ để reviewer quyết định | Xung đột định danh, quyền, mục đích hoặc thông tin nhạy cảm |

### 14.1. Golden record là gì?

**Golden record** là đại diện chuẩn được dùng cho một thực thể trong một ngữ cảnh nghiệp vụ cụ thể. Nó có thể tổng hợp thuộc tính từ nhiều nguồn nhưng phải có **provenance** — trường dữ liệu đến từ đâu, ai duyệt, phiên bản nào, cập nhật khi nào và mức độ tin cậy.

Ví dụ, hai nguồn:

~~~text
CRM:
  customer_ref: CRM-42
  phone: contact_ref_old
  address: address_ref_new
  verified_at: 2026-10-10

Support:
  customer_ref: SPT-105
  phone: contact_ref_new
  address: address_ref_old
  verified_at: 2026-11-20
~~~

Không được chọn **toàn bộ Support** chỉ vì `verified_at` mới hơn. Trường phone và address có thể được xác minh theo các tiêu chí khác nhau. Một số thuộc tính phải hỏi lại chủ thể hoặc đối chiếu nguồn đáng tin theo policy.

### 14.2. Quy tắc survivorship theo từng trường

| Thuộc tính | Quy tắc cân nhắc | Lưu ý |
|---|---|---|
| `tenant_id` | Không tự đổi/gộp tenant | Ranh giới quyền ưu tiên hàng đầu |
| `customer_id` | Chọn canonical ID theo registry và provenance | Giữ alias mapping có kiểm soát |
| `contact_channel` | Chỉ dùng liên hệ đã xác minh và được phép | Không đoán giá trị đúng từ timestamp |
| `delivery_address` | Phụ thuộc shipment/mốc sử dụng | Địa chỉ lịch sử có thể cần cho đối soát |
| `support_consent_or_preference` | Cần provenance, mục đích và thời hạn | Không “lấy bản đồng ý rộng nhất” |
| `classification` | Đánh giá nhạy cảm của kết quả hợp nhất | Không hạ nhãn vì chọn bản canonical |
| `retention` | Xem nghĩa vụ riêng của từng nguồn/trường | Không kéo dài mọi dữ liệu theo record sống lâu nhất |
| `security_notes` | Hạn quyền và phân loại lại | Không tự đưa nội dung bảo mật vào profile chung |

**Không dùng “mới nhất thắng” làm mặc định cho mọi thuộc tính.** Khi giá trị mâu thuẫn, ghi trạng thái cần xác minh và đừng tự tạo dữ liệu trông chính xác nhưng không có căn cứ.

### 14.3. Merge có thể mở rộng quyền ngoài ý muốn

Nếu hồ sơ A chỉ được support team A đọc, còn hồ sơ B thuộc một purpose khác, việc gộp cả hai vào golden record rồi mở quyền cho team A có thể tiết lộ dữ liệu B trái phạm vi. Cần thiết kế **field/record-level provenance, purpose restrictions và tenant/actor scope** ngay khi xét merge.

### 14.4. Khi nào chỉ nên link?

Có trường hợp hai nguồn cần duy trì identity riêng:

- CRM và hệ thống kế toán sử dụng mã theo hợp đồng khác nhau.
- Hồ sơ đã gắn chứng cứ audit không được phép sửa lịch sử.
- Một khách có nhiều account hợp lệ.
- Một mối quan hệ parent/child hoặc hộ gia đình không tương đương một người.
- Cần truy vết original IDs cho yêu cầu xóa, sửa và notification downstream.

**Link** có thể giảm duplicate trong báo cáo mà không xóa record nguồn, nhưng bảng alias/link cũng là dữ liệu có thể liên kết danh tính và phải được phân loại, hạn quyền và có lifecycle.

## 15. Quy trình xử lý duplicate data có phê duyệt và khả năng truy vết

Một workflow an toàn gồm các bước:

1. **Define uniqueness policy:** business entity, key, scope tenant và trường hợp lặp hợp lệ.
2. **Detect:** tạo candidate pairs/groups từ nguồn đã được cấp quyền.
3. **Classify:** exact replay, data-entry duplicate, fuzzy identity, join fan-out, copy redundancy.
4. **Assess impact:** kiểm tra business state, quyền, nhãn, purpose, người nhận, FK, xuất dữ liệu và nghĩa vụ giữ.
5. **Verify evidence:** xác minh match/conflict; xử lý false positives và thiếu dữ liệu.
6. **Decide:** ignore, link, merge, quarantine hoặc keep separate theo thẩm quyền.
7. **Prepare execution:** chọn canonical, mapping, kế hoạch rollback/compensation, migration các tham chiếu.
8. **Apply safely:** dùng transaction/idempotency khi có thể, kiểm soát concurrency.
9. **Propagate:** cập nhật cache, index, BI, CRM, search, vendor và yêu cầu deletion/lifecycle.
10. **Verify:** query assertions, quyền, chất lượng dữ liệu, audit và trạng thái từng đích.
11. **Prevent recurrence:** sửa API, unique key, message consumer hoặc ETL source.
12. **Review metrics:** theo dõi false merges, duplicate recurrence và remediation backlog.

~~~mermaid
flowchart TD
    A["Phát hiện candidate duplicate"] --> B["Kiểm tra business key<br/>tenant + purpose"]
    B --> C{"Loại trùng?"}
    C -->|"Event replay rõ"| D["Idempotency / ignore duplicate"]
    C -->|"Join fan-out"| E["Sửa grain và query logic"]
    C -->|"Identity có thể trùng"| F["Evidence + classification<br/>privacy risk review"]
    F --> G{"Đủ bằng chứng?"}
    G -->|"Không"| H["Quarantine / human review"]
    G -->|"Có"| I{"Merge hay link?"}
    I --> J["Canonical + survivorship plan"]
    J --> K["Reference migration<br/>audit + rollback/compensation"]
    K --> L["Downstream sync<br/>access, index, cache, BI"]
    L --> M{"Verification PASS?"}
    M -->|"Chưa"| N["Open remediation + retry"]
    M -->|"Rồi"| O["Close case + prevent recurrence"]
    D --> O
    E --> O
~~~

### 15.1. Không xóa trước khi rà tham chiếu

Một `customer_id` có thể xuất hiện trong:

- `orders.customer_id` và `payments.customer_id`.
- Support tickets/chat, notifications, subscriptions.
- Warehouse hoặc feature store.
- Search/vector index và cache.
- Vendor exports và partner systems.
- Logs, audit history và backup.

Xóa duplicate record trước khi xử lý mapping có thể phá quan hệ, làm lịch sử giao dịch không truy được hoặc khiến hệ thống tự tạo lại hồ sơ từ nguồn đồng bộ.

### 15.2. Decision record minh họa

~~~yaml
dedup_case_id: dup-review-2026-014
entity_type: customer_profile
scope:
  tenant_ref: TENANT-TEST-A
  source_systems: [crm, support]
candidates:
  - customer_ref: CRM-42
  - customer_ref: SPT-105
matching:
  result: confirmed_same_entity
  evidence_refs:
    - protected-review/dup-review-2026-014/verification
  matcher_version: match-v3
  reviewer_role: data-steward
decision:
  action: link_then_merge_current_profile
  canonical_ref: CRM-42
  link_ref: SPT-105
  conflict_resolution_status: reviewed
  tenant_boundary_review: passed
  purpose_and_recipient_review: required
execution:
  relationship_migration: pending
  access_policy_review: pending
  downstream_verification: pending
  backup_restore_plan: required
closure:
  status: open
  owner: customer-data-owner
~~~

Không chép họ tên, email, điện thoại hoặc thông tin tài khoản thật vào metadata ticket khi **reference bảo vệ** đã đủ. `confirmed_same_entity` trong ví dụ là quyết định giả định đã có evidence; không nên ghi trạng thái này chỉ vì model score vượt ngưỡng.

## 16. Merge bảo toàn integrity, lịch sử và khả năng khôi phục

### 16.1. Kế hoạch ref mapping

Trước khi merge, lập:

~~~text
alias_mapping:
    SPT-105 -> CRM-42

affected references:
    support_tickets.customer_ref
    orders.customer_ref
    notification_preferences.customer_ref
    analytics_customer_mapping.customer_ref
    search_index.customer_ref
~~~

Không nhất thiết **update mọi bản lịch sử** thành canonical ID. Với dữ liệu audit hoặc nguồn hệ thống khác, có thể giữ original ID và join qua bảng alias có provenance. Quyết định phụ thuộc tính đúng của nghiệp vụ và yêu cầu lưu giữ.

### 16.2. Chống merge đồng thời

Nếu hai reviewer cùng merge cùng hồ sơ theo hai hướng khác nhau, có thể tạo alias cycle hoặc split-brain identity. Cần:

- Version/optimistic concurrency của case và entity.
- Lock hoặc transaction phù hợp trên mapping.
- Kiểm tra alias target không tạo vòng.
- Quy tắc không merge cross-tenant trái thẩm quyền.
- Idempotent merge operation khi retry.
- Kế hoạch compensation nếu cập nhật downstream một phần.

Giả mã:

~~~text
function executeApprovedMerge(case):
    require(case.decision == APPROVED)
    requireAuthorizedOperator(case.operator, case.scope)
    requireNoUnresolvedIdentityConflict(case)

    transaction:
        verifyExpectedEntityVersions(case)
        assertSameAuthorizedTenantScope(case.candidates)
        createImmutableMergeDecision(case)
        writeAliasMappingWithoutCycles(case.alias, case.canonical)
        updateApprovedCurrentReferences(case)
        enqueueDownstreamJobsWithIdempotencyKey(case.id)

    return "MERGE_APPROVED_PENDING_DOWNSTREAM_VERIFICATION"
~~~

Với kiến trúc phân tán, `transaction` trên là **ranh giới logic**; không thể giả định DB, search index, SaaS và broker cùng commit nguyên tử. Dùng outbox, retry, idempotency, trạng thái theo đích và compensation khi cần.

### 16.3. Unmerge và sửa quyết định sai

Không phải merge nào cũng đúng. Nếu sau này chứng minh hai hồ sơ thuộc hai người khác nhau, cần khả năng:

1. Xác định record và nguồn ban đầu.
2. Tách mapping theo người có thẩm quyền.
3. Rà các giao dịch đã liên kết sai và quyền đã cấp.
4. Sửa dữ liệu phái sinh, cache, search và report.
5. Đánh giá có disclosure hay quyết định nghiệp vụ sai đã xảy ra không.
6. Giữ lịch sử audit về quyết định và việc sửa sau đó, không xóa dấu vết.

Không cam kết “unmerge hoàn toàn” khi các bên nhận bên ngoài hoặc tác vụ đã chạy không thể đảo ngược một cách chắc chắn; cần báo rõ phần chưa thể xác minh.

## 17. Duplicate data, classification và quyền truy cập

Dữ liệu trùng vẫn cần **được phân loại theo nội dung thực**; hợp nhất không tự làm giảm mức nhạy cảm.

Ví dụ một profile A là Confidential chứa mã khách hàng, profile B là Restricted chứa số liên hệ và ghi chú hỗ trợ. Golden record nối A/B có thể tạo một tập dữ liệu **nhạy cảm hơn** vì khả năng liên kết thông tin.

### 17.1. Các chiều phải đánh giá riêng

| Chiều | Câu hỏi khi dedup/merge | Kiểm soát |
|---|---|---|
| **Classification** | Kết quả có nhạy cảm hơn nguồn riêng lẻ? | Reclassification với evidence |
| **Actor/row scope** | Người xem A có được thấy B không? | Tenant/owner/assignment enforcement |
| **Field scope** | Nhóm vận hành chỉ cần trường nào? | Projection/masking, không tự mở toàn profile |
| **Purpose** | Dữ liệu mới nối có dùng cho mục đích cũ? | Purpose change review nếu khác |
| **Recipient** | Data mart/vendor nào sẽ nhận mapping hoặc merged profile? | Data map và recipient review |
| **Consent/permission metadata** | Quyền/ưu tiên nào còn hiệu lực? | Provenance, không chọn bản “rộng nhất” |
| **Retention** | Mỗi nguồn/trường có nghĩa vụ giữ khác nhau? | Lifecycle theo asset/field và nguồn |
| **Audit** | Cần chứng cứ nào để giải thích merge? | Immutable decision metadata, least privilege |

### 17.2. Không dedup cross-tenant mù quáng

Một người có thể tồn tại ở hai tenant và **cùng email**, nhưng dữ liệu giữa tenant thường có ranh giới truy cập và mục đích khác nhau. Ghép danh tính ở cấp toàn nền tảng có thể làm lộ cho tenant A rằng người đó giao dịch với tenant B.

Ngay cả khi một identity service nội bộ cần mapping cross-tenant, nó phải có **mục đích, scope, thẩm quyền và kỹ thuật bảo vệ** khác với một báo cáo CRM thông thường.

### 17.3. Không đưa toàn bộ match evidence vào dashboard

Một reviewer có thể cần xem bằng chứng hạn quyền để xác minh identity; một analyst chỉ cần số nhóm duplicate theo nguồn. Hãy cung cấp dashboard **số liệu tổng hợp** và chỉ cho reviewer được cấp quyền truy cập chi tiết trong workflow.

## 18. Duplicate data và data minimization trong analytics

Duplicate event hoặc entity có thể làm số liệu sai:

- **Conversion:** retry làm hai conversion thay vì một.
- **Revenue:** JOIN fan-out hoặc duplicate order tăng doanh thu.
- **Unique customers:** một người có hai profile nên bị đếm hai lần nếu không có identity resolution phù hợp.
- **Support tickets:** retry tạo hai ticket, khiến backlog tăng.
- **Fraud/model features:** cùng hành vi được tính nhiều lần.
- **Retention reports:** nhiều bản copy khiến số hồ sơ “đã xóa” gây hiểu nhầm.

### 18.1. Phân biệt event counts và unique entities

~~~sql
SELECT
    report_month,
    COUNT(*) AS source_event_rows,
    COUNT(DISTINCT source_event_id) AS distinct_events
FROM authorized_order_event_summary
GROUP BY report_month;
~~~

Truy vấn trên có ích **nếu** `source_event_id` đủ đáng tin và không NULL. Nó không tự giải quyết hai ID khác nhau nhưng biểu diễn cùng nghiệp vụ, hoặc hai sự kiện hợp lệ cùng order.

Một metric cần ghi rõ **grain**:

~~~text
event_count: số sự kiện duy nhất theo source event ID
order_count: số đơn duy nhất theo business order identity
payment_attempt_count: số lần thử thanh toán hợp lệ
unique_customer_count: số chủ thể theo identity resolution đã phê duyệt
~~~

**Đừng dùng `COUNT(DISTINCT customer_id)` để tuyên bố số người thật** nếu hệ thống cho phép nhiều profile cùng người. Ngược lại, không được gộp khách bằng số điện thoại chung để đạt chỉ tiêu tăng “unique quality”.

### 18.2. Tối thiểu hóa dữ liệu cho dedup reporting

Một dashboard chất lượng có thể chỉ cần:

~~~text
report_month
source_system
tenant_group
candidate_duplicate_groups
confirmed_duplicate_groups
false_merge_cases
remediation_pending
~~~

Không cần truyền danh sách email, số điện thoại hoặc bằng chứng match thô sang BI nếu mục đích chỉ là đo chất lượng.

### 18.3. Identity resolution cho analytics là một use case riêng

Khi marketing muốn “hợp nhất mọi tài khoản để hiểu hành vi”, đây không nhất thiết là mục đích ban đầu của **sửa lỗi duplicate**. Phải review purpose, quyền, tính cần thiết, bên nhận, liên kết dữ liệu và retention. Không dùng việc có bảng canonical ID như giấy phép thu thập mọi lịch sử cá nhân.

## 19. Retention và deletion với nhiều hồ sơ trùng

Một tác vụ xóa dữ liệu có thể thất bại nếu chỉ biết một `customer_id` mà còn hồ sơ duplicate/alias, data mart hoặc bản sao ngoài hệ thống.

### 19.1. Khi xử lý yêu cầu hợp lệ

1. Xác minh chủ thể và phạm vi yêu cầu theo quy trình phù hợp.
2. Tra các **định danh/alias đã được xác minh** thuộc cùng chủ thể trong scope được phép.
3. Phân biệt các dữ liệu phải xóa/hạn chế với dữ liệu còn nghĩa vụ lưu giữ hợp lệ.
4. Truy các vị trí downstream: CRM, warehouse, support, cache, index, vendor, export.
5. Áp điều kiện xóa/hạn chế ở mỗi đích, có retry và xác minh.
6. Ngăn reingest tạo lại profile từ nguồn hoặc retry queue.
7. Xử lý backup theo vòng đời được duyệt, reapply deletion records khi restore.
8. Ghi trạng thái từng đích; không đóng là “đã xóa mọi nơi” khi chưa xác minh.

### 19.2. Bảng trạng thái minh họa

~~~yaml
case_id: lifecycle-2026-029
identity_scope:
  canonical_ref: CUST-TEST-42
  verified_aliases: [CRM-42, SPT-105]
  unresolved_candidates: [CANDIDATE-7]
  unresolved_candidate_action: review_not_automatically_link
processing:
  primary_profile:
    status: verified_under_policy
  verified_alias_profile:
    status: pending_verification
  support_index:
    status: pending_verification
  analytics_personal_features:
    status: pending_verification
  approved_aggregate_report:
    status: evaluated_under_output_policy
  vendor_recipient:
    status: follow_up_required
  backup:
    status: controlled_retention_and_restore_gate
case_status: not_fully_verified
~~~

Trạng thái `unresolved_candidates` không được dùng như lý do tự động xóa dữ liệu **người khác có thể bị match nhầm**. Cần giải quyết identity confidence và quyền xác minh trước hành động có tác động không đảo ngược.

### 19.3. Dữ liệu merge mapping cũng cần retention

Bảng alias và lịch sử merge có thể cần cho bảo toàn integrity, ngăn tái tạo trùng hoặc truy vết yêu cầu xóa. Nhưng nó vẫn là dữ liệu có khả năng liên kết danh tính. Xác định mục đích, thời hạn và cách xử lý khi hết nghĩa vụ; không giữ vô hạn chỉ vì “metadata thôi”.

### 19.4. Legal hold và nghĩa vụ giữ

Nếu một giao dịch hoặc hồ sơ thuộc nghĩa vụ giữ hợp lệ, không tự xóa nó chỉ để giảm duplicate count. Có thể hạn chế truy cập hoặc đánh dấu không dùng trong profile hiện hành, đồng thời giữ bằng chứng có scope và thời hạn theo quy trình. Nhãn “duplicate” **không xóa bỏ nghĩa vụ lưu giữ**.

## 20. Dữ liệu trùng và bản sao trong log, cache, QA, backup, AI

Một chương về duplicate data trong bảo vệ dữ liệu phải phân biệt **data quality** với **storage minimization**.

### 20.1. Trùng bản ghi khác với bản sao vật lý

~~~text
orders table:
  ORD-1 xuất hiện hai dòng vì retry     -> duplicate record

production DB -> read replica            -> data copy có thể cần
production DB -> backup snapshot         -> data copy có thể cần
production DB -> QA full clone            -> copy cần được thẩm định
event source -> log raw request body      -> bản sao không mong muốn
~~~

Không được xóa backup cần thiết chỉ để giảm tỷ lệ duplicate ở dashboard. Ngược lại, không để staging hoặc QA clone tồn tại vô thời hạn chỉ vì chúng không gây trùng `business key` trong bảng chính.

### 20.2. Log và DLQ

- Không log raw PII, secret hoặc toàn bộ candidate pairs để debug matcher.
- Ghi `case_id`, `rule_version`, `source_ref`, `decision`, `conflict_type` và timestamp nếu cần.
- Hạn retention của retry queue/DLQ theo mục đích và nghĩa vụ.
- Khi replay dữ liệu cũ, kiểm tra idempotency và deletion/retention hiện hành.
- Nếu cần evidence gốc, tách kho hạn quyền và ghi truy cập.

### 20.3. QA/test

Tạo synthetic cases mô phỏng:

- Unicode tiếng Việt dạng tổ hợp và dựng sẵn.
- Hai người cùng tên.
- Số điện thoại dùng chung.
- Hai đơn giống nội dung nhưng là hai giao dịch.
- Same event ID với payload khác.
- Tenant A/B có cùng external order ref.
- Event retry sau timeout và re-delivery.
- Identity merge sau đó phát hiện false positive.

Không copy production customer tables vào môi trường QA chỉ để tạo cặp dữ liệu gần giống. Nếu không thể tái hiện lỗi bằng synthetic fixtures, cần ngoại lệ có căn cứ, giảm scope và kế hoạch xóa.

### 20.4. Search và AI index

Khi merge customer profiles:

- Search index có thể vẫn trả cả `CRM-42` và `SPT-105`.
- Vector index/embedding có thể giữ fragment của hồ sơ cũ.
- Chatbot có thể tìm thấy tài liệu trước khi quyền đã đổi.
- Cached answer có thể nhắc lại thông tin đã bị hợp nhất/sửa/xóa.

Cần kiểm soát lineage, reindex/invalidation, quyền retrieval và lifecycle. Không xem việc cập nhật primary DB là đủ.

## 21. Audit, trách nhiệm và quyền trong dedup workflow

### 21.1. Phân vai

| Vai trò | Trách nhiệm phù hợp |
|---|---|
| **Data owner** | Định nghĩa business entity, uniqueness semantics và ảnh hưởng nghiệp vụ |
| **Data steward** | Duy trì data quality rules, case review, catalog và lineage |
| **Engineering** | Constraints, idempotency, ETL/replay, transaction và backfill |
| **Security** | Phạm vi quyền, tenant isolation, logging, integrity và sự cố |
| **Privacy/compliance** | Mục đích, liên kết danh tính, retention, yêu cầu xử lý và nghĩa vụ liên quan |
| **Analytics owner** | Metric grain, quality tests, tránh JOIN fan-out và số liệu sai |
| **Operations/SRE** | Retry, DLQ, restore, monitoring và khắc phục runtime |
| **Auditor** | Kiểm tra bằng chứng và bất biến quy trình mà không cần mở PII thô |

Một người có thể giữ nhiều vai trò ở nhóm nhỏ, nhưng người được lợi từ merge không nên được tùy ý mở quyền cho mình mà thiếu review phù hợp.

### 21.2. Audit event cho quyết định

~~~json
{
  "eventId": "audit-dedup-014",
  "occurredAt": "2026-11-30T08:00:00Z",
  "operation": "customer_profile_link",
  "caseRef": "dup-review-2026-014",
  "actorRef": "steward-opaque-4",
  "tenantRef": "TENANT-TEST-A",
  "sourceRefs": ["CRM-42", "SPT-105"],
  "canonicalRef": "CRM-42",
  "decision": "approved",
  "policyVersion": "identity-resolution-v3",
  "rawPersonalDataIncluded": false
}
~~~

Các `sourceRefs` và `canonicalRef` vẫn có thể liên kết người, do đó audit cần phân quyền, retention và tránh gửi ra chat/email chung. Khi cần bằng chứng chi tiết để xử lý tranh chấp, dùng reference tới kho bảo vệ, không chép raw PII vào alert.

### 21.3. Phân biệt data quality finding và security incident

Một duplicate profile chưa chứng minh có truy cập trái phép. Nhưng **false merge gây lộ đơn của khách A cho khách B** có thể cần xử lý sự cố. Nên ghi rõ:

- `duplicate_detected`: phát hiện ứng viên.
- `confirmed_duplicate`: đã xác minh đúng trùng.
- `merge_error`: xác minh quyết định gộp sai.
- `potential_exposure`: nghi quyền/đầu ra đã vượt phạm vi.
- `confirmed_unauthorized_access`: có bằng chứng đã truy cập/truyền trái phép.

Không dùng một nhãn “duplicate fixed” để che phần điều tra chưa xong; cũng không gọi mọi duplicate là sự cố đã xác nhận.

## 22. Metrics đo chất lượng dedup và tác động nghiệp vụ

### 22.1. Chất lượng matching

Đối với bộ nhãn đánh giá đã được xây theo quy trình có quyền:

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| **Precision** | Trong những cặp được dự đoán trùng, bao nhiêu cặp thực sự trùng? | False merge có thể rất nguy hiểm |
| **Recall** | Trong những cặp trùng thật, phát hiện được bao nhiêu? | Khó biết nếu nhãn thực tế thiếu |
| **False merge rate** | Tỷ lệ những cặp khác người/thực thể bị gộp nhầm | Phải đo theo severity và loại entity |
| **Missed duplicate rate** | Cặp trùng nhưng không phát hiện | Có thể gây số liệu sai hoặc dư dữ liệu |
| **Review workload** | Số case cần người xác minh | Nếu quá lớn cần cải thiện blocking/matching |
| **Time-to-remediation** | Thời gian phát hiện → xác minh → đồng bộ | Phải tách trường hợp khẩn cấp |
| **Recurrent duplicate rate** | Duplicate tái xuất sau khi sửa pipeline | Phản ánh idempotency/quality gốc |
| **Downstream verification** | Phần đích đã áp mapping/xử lý đúng | Metadata ở nguồn chưa chứng minh xong |

Với:

~~~text
TP = dự đoán duplicate và đúng là duplicate
FP = dự đoán duplicate nhưng thực ra khác entity
FN = bỏ sót duplicate thực

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
~~~

Khi mẫu số bằng 0, cần quy tắc báo cáo rõ (N/A hoặc không xác định), không hiển thị 100% một cách gây hiểu nhầm.

### 22.2. Đánh giá ở đúng đơn vị

- **Pair-level metrics:** một cặp record đúng/sai.
- **Entity-cluster metrics:** nhóm nhiều record có được gom đúng?
- **Business-impact metrics:** số giao dịch bị đếm trùng, notification gửi đôi, lỗi quyền.
- **Lifecycle metrics:** alias/copy đã được xử lý/xác minh bao nhiêu đích.

Một hệ thống có pair precision cao vẫn có thể gây hậu quả lớn khi **một cluster sai nối hai nhóm khách hàng**. Cần đánh giá cả mức cluster và rủi ro phân quyền.

### 22.3. Chia chỉ số theo nhóm đặc thù

Dữ liệu có thể khác nhau theo ngôn ngữ, nguồn, loại tài khoản hoặc mức độ đầy đủ. Nếu matcher chỉ hiệu quả với tên không dấu nhưng kém với tên Việt có dấu, cần kiểm thử trên các nhóm dữ liệu đại diện, tránh một chỉ số tổng che sai lệch.

Không thu thêm thuộc tính nhạy cảm không cần chỉ để chia báo cáo chất lượng; các phép đo cần tuân thủ purpose và minimization.

## 23. Kiểm thử xử lý duplicate: từ exact key tới false merge

| Test | Dữ liệu/tình huống | Kỳ vọng |
|---|---|---|
| Exact duplicate event | Cùng source+tenant+event ID, payload tương đương | Xử lý nghiệp vụ một lần |
| Same ID, different payload | Event ID lặp nhưng hash khác | Conflict/quarantine, không âm thầm bỏ |
| Different valid orders | Cùng khách, sản phẩm và thời điểm gần nhau, order refs khác | Giữ hai đơn hợp lệ |
| Cross-tenant key reuse | `ORD-1042` ở hai tenant | Không collision/cross-merge |
| Null key | Hai record thiếu email | Không tự coi cùng identity |
| Unicode equivalent | Tên có dấu dựng sẵn/tổ hợp | Candidate match nhất quán, cần bằng chứng |
| Same name, different people | Hai khách cùng họ tên | Không merge chỉ vì tên |
| Shared phone | Hai thành viên gia đình chung số | Không gộp không có bằng chứng khác |
| Changed email | Một khách đổi email | Giữ identity/alias theo policy, không phá lịch sử |
| API retry after timeout | Client gửi lại cùng key | Không tạo thêm đơn hay side effect |
| Same key, different body | Idempotency key reuse với payload khác | Conflict, không sửa outcome cũ |
| Concurrent requests | Hai request cùng key đến đồng thời | Transaction/lock bảo vệ một lần xử lý |
| Broker redelivery | Consumer crash, message được gửi lại | Không cập nhật nghiệp vụ hai lần |
| Out-of-order events | `IN_TRANSIT` đến sau `DELIVERED` | Không làm trạng thái đi lùi |
| Batch rerun | ETL backfill cùng kỳ | Output idempotent, số liệu không tăng |
| Snapshot+CDC overlap | Một record xuất cả hai đường | Dedup theo source/version boundary |
| JOIN 1:N | Một order có hai items | Không xóa item, doanh thu không nhân đôi |
| Concurrent merge | Hai reviewer đổi canonical khác nhau | Detect conflict, không alias cycle |
| False merge | A/B được gộp rồi có chứng cứ khác người | Correction/unmerge, review quyền và output |
| Assignment changes | Sau merge, quyền support thay đổi | Không mở dữ liệu ngoài nhiệm vụ |
| Classification after merge | Golden record nối thông tin nhạy cảm | Đánh giá lại nhãn và masking |
| Data subject request | Có alias xác minh và candidate chưa rõ | Xử lý đúng phạm vi, không xóa người khác |
| Downstream index | Alias cũ còn ở search | Reindex/update và verify |
| QA clone | Dùng synthetic fixtures | Không có raw production PII |
| Log safety | Matching phát hiện raw contact | Audit chỉ có metadata/reference |
| Backup restore | Snapshot cũ + replay | Không tạo lại duplicate/vi phạm deletion |
| Legal hold | Duplicate thuộc bằng chứng phải giữ | Không xóa trái nghĩa vụ |
| Vendor sync | CRM bên thứ ba giữ alias cũ | Có reconciliation và trạng thái xác minh |

### 23.1. Test theo invariant

~~~text
for each event_id_in_scope:
    assert business_side_effect_occurs_at_most_once_under_retries()

for each canonical_identity:
    assert alias_graph_has_no_cycles()
    assert tenant_authorization_is_preserved()
    assert provenance_and_merge_decision_are_traceable()

for each confirmed_merge:
    assert foreign_key_relationships_are_valid()
    assert no_unauthorized_cross_tenant_links()
    assert downstream_status_is_explicit()

for each deletion_case:
    assert verified_aliases_are_in_scope()
    assert unresolved_matches_are_not_automatically_deleted()
    assert retention_exceptions_are_recorded()
~~~

Đây là **bất biến mục tiêu**, không phải script chạy trực tiếp. Không thể hứa exactly-once ở mọi hệ thống bên ngoài chỉ từ một test; phải thiết kế side-effect idempotency và kiểm tra các trường hợp crash/partial failure.

### 23.2. Test không dùng raw PII

Dùng dữ liệu tổng hợp giả lập, UUID giả, địa chỉ email `.invalid` và mã liên hệ không hoạt động. Đối với matching tên, thử Unicode, khoảng trắng, dấu và các trường hợp đồng âm. Nếu buộc phải xem dữ liệu thật, dùng môi trường được cấp quyền, chỉ lấy mẫu tối thiểu và không chép vào CI/ticket thông thường.

## 24. Tình huống thực hành: duplicate data trong nền tảng thương mại

Một hệ thống thương mại gồm:

~~~text
customers(
  customer_id, tenant_id, full_name,
  contact_ref, verified_at, profile_status
)

orders(
  order_id, tenant_id, customer_id,
  external_order_ref, status, order_total
)

shipments(
  shipment_id, tenant_id, order_id,
  provider_id, provider_shipment_ref, status
)

raw_events(
  ingest_id, tenant_id, source_system,
  source_event_id, entity_ref, event_type,
  observed_at, payload_hash
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  issue_category, opened_at
)
~~~

Nhãn theo chính sách minh họa: thông tin liên hệ và địa chỉ được bảo vệ ở mức cao; `customer_id` liên kết giao dịch là Confidential; thông tin hỗ trợ có thể chứa dữ liệu Restricted tùy nội dung. Các bảng nguồn đi qua queue, ETL, warehouse, search index và backup.

### 24.1. Sáu tình huống

**A — API retry:** sau timeout, một khách đặt hàng gửi lại request tạo đơn. Hai dòng trong `orders` có cùng `external_order_ref`, nhưng chưa rõ backend đã gửi thông báo hoặc tạo shipment mấy lần.

**B — Queue replay:** event `shipment.delivered` xuất hiện ba lần trong `raw_events` cùng event ID và cùng hash. Dữ liệu báo cáo tính ba lần giao thành công.

**C — Join fan-out:** báo cáo doanh thu JOIN `orders` với `shipments`; một đơn có hai lần giao, làm tổng doanh thu bị nhân đôi.

**D — Fuzzy customer match:** hai profile trong cùng tenant có tên gần giống và một trường liên hệ trùng, nhưng còn khác ngày cập nhật và địa chỉ. Support muốn merge ngay để giảm số account.

**E — Cross-tenant identity:** cùng số liên hệ được đăng ký trong hai tenant. Đội analytics muốn hợp nhất thành một người dùng toàn nền tảng.

**F — Deletion request:** một khách có profile chính và alias đã xác minh, một candidate duplicate chưa được xác minh, bản sao ở warehouse và vendor; có backup chứa phiên bản cũ.

### 24.2. Yêu cầu người học

1. Với A–F, phân biệt **exact duplicate, replay, fan-out, possible entity duplicate, legitimate cross-tenant record**.
2. Chọn business key và scope thích hợp cho `orders`, `shipments` và `raw_events`.
3. Viết SQL phát hiện event lặp và một test chống JOIN fan-out.
4. Thiết kế idempotency key và bảng trạng thái outcome cho API tạo đơn.
5. Nêu cách bảo đảm không gửi notification/tạo shipment đôi sau crash.
6. Với D, xây evidence checklist và các điều kiện không được tự merge.
7. Với E, phân tích tenant/purpose boundary và nguy cơ liên kết hành vi.
8. Với F, thiết kế xử lý các alias đã xác minh và candidate còn nghi vấn mà không xóa nhầm dữ liệu người khác.
9. Vẽ lineage từ primary tới cache, queue, BI, search, vendor và backup.
10. Đề xuất luật chọn golden record theo từng field và audit/rollback/compensation.
11. Đề xuất tối thiểu tám test, gồm same-key-different-payload, concurrency, restore và false merge.
12. Thiết kế chỉ số chất lượng: duplicate rate, precision, false merge và downstream verification.
13. Đề xuất cải tiến giảm dữ liệu đưa vào analytics, không xuất danh sách contact để đo chất lượng matching.
14. Xác định người có thẩm quyền duyệt merge, hạ nhãn và mục đích mới.

### 24.3. Hướng giải tham khảo

| Tình huống | Phân tích | Hành động chính |
|---|---|---|
| **A** | Có thể là trùng đơn do retry | Xác minh scope/order intent, idempotency, kiểm tra side effects, không xóa ngay |
| **B** | Có dấu hiệu duplicate delivery cùng event ID | Inbox/idempotent consumer, sửa số liệu, phân biệt event ID reuse |
| **C** | Fan-out do quan hệ một-nhiều | Sửa query/metric grain, không xóa shipment hợp lệ |
| **D** | Candidate semantic duplicate chưa đủ chứng cứ | Review/verification, conflict analysis, link/merge khi được duyệt |
| **E** | Trùng contact xuyên tenant chưa đủ để gộp identity | Giữ ranh giới tenant/purpose, chỉ link khi có căn cứ/thẩm quyền |
| **F** | Lifecycle bao gồm alias và downstream | Xác minh identity, xử lý từng đích, backup restore gate, không xóa candidate chưa rõ |

### 24.4. Ví dụ uniqueness contract

~~~yaml
contract_id: orders-unique-per-source
entity: order
business_key:
  fields: [tenant_id, source_system, external_order_ref]
  missing_key: reject_or_quarantine
idempotency:
  scope: [tenant_id, operation, key]
  same_key_same_payload: reuse_recorded_outcome
  same_key_different_payload: reject_conflict
  concurrency_control: required
data_quality:
  detect_duplicate_keys: required
  detect_conflicting_payloads: required
  monitor_retry_side_effects: required
governance:
  owner: commerce-data-owner
  data_contract_version: 2
  audit_without_raw_pii: true
  review_on: [source_change, schema_change, purpose_change]
~~~

Đây là hợp đồng mẫu; không phải một cấu hình tự hoạt động. Tên và phương thức thực thi cần được ánh xạ vào database, API hoặc ETL hiện hành.

### 24.5. Phương án SQL tránh doanh thu nhân đôi khi cần lọc shipment

Giả sử cần doanh thu của các đơn có ít nhất một shipment trạng thái Delivered:

~~~sql
SELECT SUM(o.order_total) AS delivered_order_revenue
FROM orders AS o
WHERE o.status = 'COMPLETED'
  AND EXISTS (
      SELECT 1
      FROM shipments AS s
      WHERE s.order_id = o.order_id
        AND s.tenant_id = o.tenant_id
        AND s.status = 'DELIVERED'
  );
~~~

`EXISTS` trả về điều kiện tồn tại thay vì nhân bản một dòng order theo số shipment. **Tuy nhiên**, định nghĩa doanh thu và kỳ báo cáo còn tùy nghiệp vụ (refund, tax, partial shipment, currency). Đây là ví dụ grain correctness, không phải logic kế toán production.

### 24.6. Tiêu chí hoàn thành

Một bài làm đạt yêu cầu phải có:

- Business key đúng scope và ví dụ lặp hợp lệ.
- Cơ chế idempotency cho retry, broker và ETL replay.
- Phân biệt duplicate record với fan-out query và redundant copy.
- Quy trình merge/link có evidence, provenance, phân quyền và khả năng sửa sai.
- Kế hoạch downstream/retention/deletion với trạng thái xác minh.
- Test chứng minh dữ liệu không bị gộp nhầm giữa người/tenant.
- Chỉ số chất lượng có định nghĩa và mẫu số rõ ràng.

## 25. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi mọi giá trị giống nhau là duplicate | Xóa giao dịch hoặc quan hệ hợp lệ | Định nghĩa entity/grain/business key |
| Dùng `SELECT DISTINCT` để “sửa dữ liệu” | Che lỗi JOIN/ingestion, mất semantics | Tìm nguyên nhân gốc và dữ liệu đúng |
| Khóa unique chỉ theo email/số điện thoại | Gộp người dùng chung liên hệ | Xác minh domain và scope |
| Dùng ID ngẫu nhiên làm bằng chứng không trùng | Hai IDs khác vẫn có thể cùng entity | Business key và entity resolution |
| Bỏ tenant khỏi key | Collision và nguy cơ rò cross-tenant | Tenant-scoped uniqueness/authorization |
| Gộp mọi record thiếu email | False merge hàng loạt | Missing key → review, không coi NULL là identity |
| Dùng normalized name làm kết luận | Người khác tên giống bị gộp | Nhiều evidence và human review |
| Chọn bản mới nhất không xét nguồn | Giá trị đúng bị ghi đè | Field-level survivorship + provenance |
| Tự merge khi model score cao | False merge gây lộ dữ liệu | Risk thresholds, calibration và review |
| Chạy `DELETE` trên `rn > 1` không dry-run | Phá FK/audit và mất dữ liệu hợp lệ | Preview, decision, migration, verification |
| Dùng `DO NOTHING` cho payload xung đột | Im lặng mất hoặc bỏ qua sự kiện lỗi | Same ID/different payload → conflict |
| Tin API idempotency xử lý mọi side effect | Email/shipments vẫn có thể tạo đôi | Outbox và idempotency ở đích |
| Chỉ dedup theo event ID cho mọi nghiệp vụ | Hai event khác nhau có thể cùng trạng thái/ý định | Event identity và business state transition |
| Không xét replay/restore | Duplicate tái sinh sau backup | Inbox keys, replay boundary, restore gate |
| Dùng `SUM` sau JOIN 1:N | Số liệu nhân đôi | Aggregate theo đúng grain, `EXISTS`/pre-aggregate |
| Merge mở toàn bộ quyền trên golden record | Lộ dữ liệu ngoài purpose/tenant | Policy per scope/field, recipient review |
| Xóa profile cũ mà quên alias | FK, search, vendor còn dữ liệu sai | Lineage, mapping, downstream verification |
| Quên candidate chưa xác minh khi xử lý xóa | Có thể xóa sai người hoặc bỏ sót | Identity review và trạng thái riêng |
| Xem hash/mã hóa là data không nhạy cảm | Dữ liệu vẫn có thể liên kết | Classification theo rủi ro thực |
| Log raw contact để xem match | Log trở thành bản sao PII | Opaque references và evidence hạn quyền |
| Copy production vào QA để test tên trùng | Tăng diện truy cập dữ liệu thật | Synthetic data/controlled exception |
| Đánh đồng lỗi duplicate với sự cố lộ dữ liệu | Báo cáo vượt chứng cứ | Phân biệt quality finding, potential exposure, incident |
| Đo chỉ duplicate rate giảm | Có thể do merge nhầm hoặc mất tín hiệu | Precision, false merges và business impact |

## 26. Checklist triển khai Duplicate data an toàn

- [ ] Xác định entity/event/grain cần duy nhất cho từng nghiệp vụ.
- [ ] Phân biệt exact duplicate, semantic duplicate, event retry, fan-out và data copy.
- [ ] Định nghĩa business key cùng source/tenant/time scope được chứng thực.
- [ ] Xem xét trường hợp NULL, soft delete, key reuse và giá trị lặp hợp lệ.
- [ ] Có unique constraint/upsert hợp lý khi domain cho phép.
- [ ] API tạo tài nguyên có idempotency scope và kiểm soát same-key-different-payload.
- [ ] Side effect ngoài DB có outbox/idempotency/retry được thiết kế.
- [ ] Broker consumer xử lý at-least-once và out-of-order events.
- [ ] ETL/backfill/CDC có checkpoint, merge key và test chạy lại.
- [ ] Dashboard đo theo đúng grain, không tự dùng `DISTINCT` để che JOIN fan-out.
- [ ] Normalization theo ngôn ngữ và nguồn, không dùng tên/email làm bằng chứng duy nhất.
- [ ] Fuzzy matcher có test precision/recall, false merge và dữ liệu đại diện.
- [ ] Các case chưa chắc chắn được review, không tự merge/xóa.
- [ ] Mỗi quyết định merge/link có owner, evidence, policy/model version và audit.
- [ ] Có quy tắc survivorship cho từng trường và provenance nguồn.
- [ ] Có kiểm tra quyền theo tenant, owner, assignment và purpose sau merge.
- [ ] Nhãn của golden record và output phái sinh được đánh giá lại.
- [ ] Không tự mở quyền sử dụng dữ liệu nối cho mục đích mới.
- [ ] Alias mapping và lịch sử merge được bảo vệ như dữ liệu liên kết danh tính.
- [ ] Có kế hoạch migration FK, cache, index, BI, vendor và các downstream khác.
- [ ] Có version/concurrency guard để tránh alias cycle và merge xung đột.
- [ ] Có khả năng correction/unmerge hoặc compensation khi phát hiện sai.
- [ ] Retention và nghĩa vụ giữ được rà trước khi xóa record duplicate.
- [ ] Yêu cầu xóa/sửa dữ liệu xét alias đã xác minh và candidate chưa chắc chắn.
- [ ] Reingest/restore không tự tạo lại duplicate hoặc dữ liệu đã bị hạn chế/xóa hợp lệ.
- [ ] Log/alert/ticket không chứa raw PII/secret không cần.
- [ ] QA dùng synthetic fixtures và test các ca giống nhau nhưng không cùng thực thể.
- [ ] Các chỉ số có mẫu số, business scope và cách lấy ground truth rõ ràng.
- [ ] Theo dõi downstream verification, false merge và recurrence sau khi khắc phục.
- [ ] Mọi ngoại lệ có lý do, phạm vi, quyền phê duyệt và review trigger.

**Điểm cần ghi nhớ:** *Duplicate data* không chỉ làm báo cáo sai; nó có thể làm thông tin cá nhân bị nhân bản, nhãn và quyền không nhất quán, khiến yêu cầu xóa bỏ sót hoặc làm lộ dữ liệu khi hai hồ sơ bị gộp nhầm. Xử lý đúng bắt đầu từ **định nghĩa duy nhất theo nghiệp vụ và tenant**, ngăn trùng qua **constraints/idempotency**, nhận diện trùng có **bằng chứng và độ tin cậy**, rồi **merge/link có trách nhiệm, quyền, provenance và kiểm chứng downstream**. Một hệ thống chất lượng không chỉ có ít duplicate hơn, mà còn **không mất dữ liệu hợp lệ, không hợp nhất sai người và không giữ hay chia sẻ bản sao ngoài mục đích**.


