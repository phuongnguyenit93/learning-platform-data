# Kiểm thử tích hợp với nguồn, nơi lưu và dữ liệu tham chiếu

Một bộ kiểm tra dữ liệu có thể vượt qua mọi unit test nhưng vẫn làm mất bản ghi trong môi trường thật: API nguồn trả nhiều lần một event sau retry, database ghi một nửa giao dịch trước khi lỗi mạng, hoặc bảng tham chiếu thay đổi hiệu lực khiến một mã merchant đang được dùng trở thành không hợp lệ. Vì thế, một pipeline báo `job_status=SUCCESS` chưa đủ để kết luận dữ liệu có **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**.

Bài **“Kiểm thử tích hợp với nguồn, nơi lưu và dữ liệu tham chiếu”** thuộc chương **Kiểm thử chất lượng** của mô-đun **DATA_QUALITY**. Mô-đun hướng tới data profiling, quy tắc và chỉ số chất lượng, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java** thay vì chỉ kiểm tra định dạng. Ở bài này, trọng tâm là chứng minh **các thành phần hoạt động đúng khi nối lại với nhau**, từ đầu vào đến bản ghi cuối cùng có thể sử dụng.

> **Nguyên tắc:** Kiểm thử tích hợp phải xác minh **hợp đồng giữa các ranh giới**, trạng thái dữ liệu trước/sau lỗi và bằng chứng đối soát. **Một testcase PASS có thể cố ý xác nhận một bản ghi bị cách ly đúng quy tắc; điều đó không đồng nghĩa lô đã READY cho mọi consumer.**

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt unit test, contract test, integration test, end-to-end test và kiểm tra vận hành sau phát hành.
2. Xác định hợp đồng giữa **source adapter**, **storage transaction** và **reference-data lookup** với grain, version, thời gian và owner.
3. Dựng fixture có **retry trùng hợp lệ**, **payload conflict**, **tham chiếu thiếu**, **tham chiếu hết hiệu lực**, **NULL**, và lỗi database.
4. Đối soát theo **manifest→raw unique→accepted/quarantine→fact**, không nhầm delivery attempts với business events.
5. Kiểm tra join dữ liệu tham chiếu theo khoảng **[valid_from, valid_to)** và version/snapshot, tránh chọn bản ghi mới nhất một cách tùy tiện.
6. Kiểm tính toàn vẹn **transaction**, retry/idempotency, concurrent writers, constraint, commit và rollback.
7. Tính đúng expected count, matching keys, amount theo currency, coverage và các trạng thái **PASS/BLOCK/UNKNOWN**.
8. Viết SQL PostgreSQL 15+ để dựng bảng thử, seed data và thực hiện các assertion sau chạy pipeline.
9. Viết Java 17/JDBC để chạy các phép kiểm xác minh kết quả tích hợp, sử dụng test database được cô lập.
10. Thiết kế kiểm thử lỗi kết nối, reference drift, migration, replay, quyền truy cập và consumer readiness.

## 2. Kiểm thử ở ranh giới nào?

Một luồng kiểm soát chất lượng thường có ba ranh giới chính:

```text
     NGUỒN                         NƠI LƯU / XỬ LÝ
  API / broker / file                   PostgreSQL
          │                                  │
          │ source contract                  │ transaction/constraints
          ▼                                  ▼
  [CP1: RECEIPT] ──────► [CP2: VALIDATE & STAGE]
     manifest, retry,                  │
     type, event ID,                   ├────► REFERENCE DATA
     raw hash                          │      merchant, currency,
                                       │      time-effective version
                                       ▼
                              ACCEPTED / QUARANTINE
                                       │
                                       ▼
                               [CP3: PUBLICATION]
                                  fact + outbox
                                       │
                                       ▼
                               CONSUMER READINESS
```

Kiểm thử ở **CP1** trả lời “nguồn có gửi đúng, đủ và có thể xác minh identity không?”. Kiểm thử ở **CP2** trả lời “dữ liệu có được kiểm bằng đúng quy tắc và reference hiệu lực không?”. Kiểm thử ở **CP3** trả lời “những gì được chấp nhận có thực sự được commit/công bố đúng một lần về tác động nghiệp vụ không?”.

### 2.1. Những bài kiểm thử khác nhau không thay thế nhau

| Cấp kiểm thử | Thử điều gì? | Ví dụ |
|---|---|---|
| **Unit** | Một hàm/quy tắc cô lập | `isValidCurrency("VND")` |
| **Contract** | Producer/consumer thống nhất schema, nghĩa, version | API thay `amount_minor` từ integer thành string |
| **Component** | Một adapter với parser và dependency giả | Mock API trả `429` rồi `200` |
| **Integration** | Các thành phần thật ở ranh giới được chọn | Source adapter thật + PostgreSQL thật + reference table |
| **End-to-end** | Toàn bộ đường đi gồm broker, DB, publisher, consumer | Một event tới API và xuất hiện đúng fact |
| **Production monitoring** | Bảo vệ dữ liệu khi môi trường biến đổi liên tục | Merchant reference thiếu, backlog source, late arrivals |

Integration test không cần gọi mọi hệ thống thật của production; nhưng **phải dùng thành phần thật cho ranh giới được kiểm tra**. Nếu kiểm PostgreSQL transaction, thay nó bằng `HashMap` là chưa kiểm được transaction. Nếu kiểm source authentication/retry, chỉ gọi một hàm parse thuần túy là chưa kiểm HTTP/broker behavior.

### 2.2. Đừng dùng “cùng kết quả” làm bằng chứng correctness tuyệt đối

Nếu pipeline và expected output đều dùng **cùng một hàm tính sai**, bài kiểm thử có thể PASS vì hai bên cùng sai. Cần xây **test oracle độc lập**:

- source manifest hoặc bảng khóa nguồn đã chốt;
- fixture expected output viết riêng từ yêu cầu nghiệp vụ;
- reference snapshot có thẩm quyền;
- invariants theo event key/currency/amount;
- kết quả thủ công đã được xác minh.

Không lấy output của code đang kiểm thử rồi sao chép làm expected fixture.

## 3. Ví dụ xuyên suốt: tám lần giao, sáu sự kiện duy nhất

Giả sử nguồn `ORDER_API` gửi batch `B1` cho tenant `T1` trong cửa sổ `[09:00,10:00) UTC` ngày **10/12/2026**. Source manifest đã đóng và xác minh:

```text
batch_id               = B1
tenant_id              = T1
source_system          = ORDER_API
source_snapshot_id     = source-B1-v1
expected_unique_events = 6
manifest_closed        = true
manifest_verified      = true
schema_version         = order-event-v1
rule_version           = dq-order-v3
reference_snapshot_id  = ref-20261210-v1
```

Tất cả amounts trong fixture là **số nguyên đơn vị nhỏ nhất của đúng currency ghi trên từng event**. Event zero amount có thể hợp lệ theo chính sách đơn hàng khuyến mại trong ví dụ; không mặc định mọi event zero đều hợp lệ trong production.

### 3.1. Dữ liệu nguồn

| Event | Merchant | Currency | Amount minor | Event time UTC | Ý nghĩa kỳ vọng |
|---|---|---|---:|---|---|
| **E101** | M01 | VND | 100.000 | 09:10 | ACCEPTED |
| **E102** | M01 | VND | 200.000 | 09:12 | ACCEPTED |
| **E103** | M99 | VND | 75.000 | 09:14 | QUARANTINED: không có merchant |
| **E104** | M02 | USD | 5.000 | 09:16 | QUARANTINED: USD reference hết hiệu lực |
| **E105** | M02 | VND | 0 | 09:18 | ACCEPTED: zero hợp lệ |
| **E106** | M02 | VND | 50.000 | 09:20 | ACCEPTED |

Có **8 delivery attempts**: mỗi E101 và E106 được gửi lại **một lần** với cùng event ID và **cùng raw payload fingerprint**. Như vậy:

\[
\text{delivery attempts}=8,\qquad
\text{unique events}=6,\qquad
\text{identical retry deliveries}=2.
\]

Không có cùng event ID nhưng payload khác trong ca chuẩn.

### 3.2. Dữ liệu tham chiếu tại đúng thời điểm event

| Reference | Hiệu lực UTC | Trạng thái | Tác động |
|---|---|---|---|
| Merchant **M01** | `[2026-01-01,+∞)` | ENABLED | E101, E102 hợp lệ |
| Merchant **M02** | `[2026-01-01,+∞)` | ENABLED | E104–E106 qua merchant check |
| Merchant **M99** | Không có | — | E103 bị cách ly |
| Currency **VND** | `[2026-01-01,+∞)` | ENABLED | Các event VND có tham chiếu |
| Currency **USD** | `[2026-01-01,2026-12-01)` | ENABLED trong thời hạn | E104 ngày 10/12 ngoài hiệu lực |

Đây là **fixture cố ý tạo lỗi dữ liệu tham chiếu**, không mô tả trạng thái thực tế của đồng USD hay các thương nhân.

### 3.3. Kết quả đúng sau khi chạy pipeline

```text
receipt:
  delivery_attempts        = 8
  unique_event_ids         = 6
  identical_retry_attempts = 2
  payload_conflict_events  = 0
  manifest_coverage        = 6/6 = 100%

staging:
  accepted_events          = 4  [E101,E102,E105,E106]
  quarantined_events       = 2  [E103,E104]

storage:
  published_fact_events    = 4
  accepted/published_keys  = identical
  accepted VND total       = 350000 minor units
```

**Lưu ý:** một suite kiểm thử đúng sẽ **PASS** khi E103/E104 bị cách ly đúng nguyên nhân; nhưng nếu Finance yêu cầu **mọi giao dịch nguồn** trước quyết toán, batch `B1` vẫn **NOT_READY** cho Finance. **Test pass ≠ business readiness.**

## 4. Hợp đồng tích hợp và những bất biến phải giữ

Trước khi viết testcase, định nghĩa **hợp đồng của mỗi ranh giới**:

| Ranh giới | Input contract | Output/evidence contract |
|---|---|---|
| Source→receipt | Schema version, event ID, source offset, manifest, raw bytes | Unique event identity, payload hash, source snapshot, delivery attempts |
| Receipt→stage | Typed fields, event time, tenant, currency, amount | Một decision cho mỗi unique event, version của rule/reference |
| Stage→reference | Merchant/currency key, event time, reference snapshot | **0/1/>1** effective matches, trạng thái ENABLED, lý do nếu không đúng |
| Stage→fact | Chỉ ACCEPTED, đúng key/amount/currency | Fact unique; không có quarantined key trong fact |
| Fact→publisher | Fact commit + outbox/publication version | Bản đã commit đúng version, consumer biết revision |
| All layers | Same batch/snapshot/rule/access scope | Audit, status, metrics, repeatable evidence |

### 4.1. Các invariant cốt lõi

Với unique raw source events `R`, accepted decisions `A` và quarantine decisions `Q`:

\[
|R|=|A|+|Q|+|U|
\]

Trong đó `U` là **decision chưa có hoặc UNKNOWN** nếu có. Trong fixture hoàn chỉnh, `U=0` và `6=4+2`.

Với published facts `F`:

\[
\operatorname{keys}(F)=\operatorname{keys}(A)
\]

chỉ khi policy quy định mọi accepted event trong batch phải publish và publication đã commit. Ngoài **keys**, phải kiểm:

\[
F[k].amount=A[k].amount,\quad
F[k].currency=A[k].currency,\quad
F[k].merchant=A[k].merchant.
\]

**Không chỉ so `COUNT(A)=COUNT(F)`.** Một key bị bỏ và một key khác ghi thừa có thể khiến counts bằng nhau.

### 4.2. Từ “1 event” tới khóa duy nhất

Trong ví dụ, grain là:

```text
(tenant_id, source_system, event_id)
```

Nếu producer tái sử dụng event IDs cho nhiều source systems, **chỉ dùng `event_id` làm dedup key là sai**. Trong batch `B1` đơn nguồn, unique key thể hiện đơn giản là `(batch_id,event_id)`; production cần namespace source/tenant/operation phù hợp.

### 4.3. Tính đúng thời gian và phiên bản

Một reference row có hiệu lực theo **event time** chứ không phải thời điểm job chạy:

\[
valid\_from \le event\_at <
valid\_to
\]

và `valid_to=NULL` biểu diễn không có hạn trên. Cần pin:

- source snapshot và manifest version;
- schema/semantic/rule version;
- reference snapshot và effective-time policy;
- published fact version;
- test run ID, code commit và database migration version.

Nếu reference thay đổi giữa lúc lookup và publish, phải kiểm transaction/snapshot isolation và xác minh version trước commit; không dùng trạng thái mới nhất không có bằng chứng.

## 5. Thiết kế test fixture độc lập và có thể tái lập

Một fixture tốt phải trả lời được **tại sao expected result đúng**, không chỉ cung cấp một tập JSON.

```text
Fixture B1
├── source_manifest.json / source snapshot stub
├── eight delivery attempts with six unique identities
├── approved schema contract order-event-v1
├── merchant reference ref-v1 (M01,M02)
├── currency reference ref-v1 (VND, expired USD)
├── expected decision mapping:
│      E101 ACCEPTED
│      E102 ACCEPTED
│      E103 QUARANTINED REF_MERCHANT_MISSING
│      E104 QUARANTINED REF_CURRENCY_NOT_EFFECTIVE
│      E105 ACCEPTED
│      E106 ACCEPTED
└── expected fact keys and VND total 350000
```

### 5.1. Mỗi testcase phải độc lập

- Dùng **database riêng, schema riêng hoặc transaction rollback**; không phụ thuộc dữ liệu từ testcase trước.
- Pin đồng hồ: test dùng **event timestamps cố định**, không dựa `NOW()` để tạo hiệu lực reference.
- Không gọi một API production thật rồi giả định nó luôn trả cùng dữ liệu.
- Dọn test resources, nhưng **chỉ trong môi trường test đã xác thực**, không reset nhầm DB thật.
- Test failure injection phải xác minh **trạng thái sau khi lỗi**, không chỉ mong exception xuất hiện.
- Test chạy song song cần batch/tenant IDs riêng hoặc isolation đủ mạnh.
- Golden expected data nên được review độc lập với logic transform.

### 5.2. Tách test có mạng thật với test có test double

**Hermetic integration tests** có thể dùng một HTTP mock server thật, message broker container và PostgreSQL container để kiểm toàn bộ protocol, retry và transaction **mà không cần phụ thuộc dịch vụ ngoài**. Một số testcase đòi contract verification với **staging endpoint** của upstream; chạy riêng, giới hạn timeout, secrets và rate limit.

Gọi **“integration với storage”** khi thật sự chạy PostgreSQL transaction/constraints. Gọi **“adapter contract test”** khi source là mock dựa trên OpenAPI/AsyncAPI/schema đã được producer xác nhận. Không tuyên bố đã kiểm môi trường production khi chỉ chạy mock.

## 6. Kiểm thử tích hợp với nguồn dữ liệu

### 6.1. Những rủi ro ngoài JSON schema

1. **Authentication/authorization:** token hết hạn, quyền sai tenant, headers thiếu.
2. **Pagination/continuation:** bỏ trang, lấy trang hai lần, cursor hết hạn, dữ liệu thay đổi trong lúc phân trang.
3. **Broker partition/offset:** message retry, rebalancing, offset commit trước khi DB commit.
4. **Timeout/retry:** response mất nhưng server đã gửi thành công, client gửi lại.
5. **Rate limit/backoff:** `429` và `Retry-After`; không retry vô hạn gây bão tải.
6. **Source manifest:** expected count, closed flag, partition inventory và checksum.
7. **Schema version:** nguồn đổi kiểu, ngôn ngữ thời gian, timezone hoặc ý nghĩa.
8. **Partial delivery:** một partition/file đến thiếu; count của phần đã nhận vẫn đúng.
9. **Clock skew/event-time:** event timestamp tương lai, late-arrival và reference effective-time.
10. **Duplicate identity conflict:** cùng event ID nhưng **payload khác**, không được tự chọn bản cuối.
11. **Compression/encoding:** gzip lỗi, UTF-8 lỗi, CSV delimiter/quote thay đổi.
12. **Source zero event:** manifest 0 hợp lệ khác với nguồn chưa trả manifest.

### 6.2. Ma trận source test

| Case | Kích thích | Kết quả mong đợi |
|---|---|---|
| S01 | 6 unique events, 8 deliveries, hash retries giống | 6 unique, 2 retry, 0 conflict |
| S02 | Retry E101 với hash khác | `BLOCK_PAYLOAD_CONFLICT`, không ghi đè E101 |
| S03 | Thiếu E106 nhưng manifest expected=6 | Receipt coverage `5/6`, chưa READY |
| S04 | Manifest chưa đóng | `UNKNOWN_SOURCE_FINALITY`, không tự PASS |
| S05 | Cursor API lặp một trang | Dedup và cảnh báo repeated page; không nhân rows |
| S06 | HTTP 429 rồi 200 | Backoff theo contract, một business effect |
| S07 | Timeout sau khi source phản hồi nhưng trước ACK | Retry idempotent, không mất/nhân fact |
| S08 | Schema version chưa đăng ký | Quarantine/UNKNOWN, không tự dùng schema gần nhất |
| S09 | Event ID trống hoặc timezone sai | Validate/quarantine trước reference join |
| S10 | Bản tin thuộc tenant khác | Chặn cross-tenant mix/authorization |
| S11 | Partial partition file | Detect bằng partition inventory/manifest |
| S12 | Raw payload chứa duplicate JSON keys | Raw parser báo integrity failure |

**Kiểm source không được tự sửa dữ liệu.** Dùng `COALESCE(NULL,0)` hay tự đặt event ID mới làm bài kiểm thử “đạt” sẽ che lỗi nguyên nhân gốc.

### 6.3. Điểm commit source và storage

Khi đọc broker, quy tắc an toàn thường là:

```text
receive message
    │
    ├── verify/deduplicate identity
    ├── validate and persist decision/fact/outbox
    ├── COMMIT durable transaction
    └── acknowledge source offset only after committed effect
```

Nếu ACK/commit offset xảy ra **trước** khi ghi DB thành công, crash có thể làm mất event. Nếu ACK xảy ra **sau** DB commit, crash có thể dẫn đến broker giao lại event; **idempotency ở storage** phải biến retry thành no-op phù hợp.

Không tuyên bố hệ thống có **exactly-once end-to-end** chỉ vì message broker hoặc DB có một tùy chọn exactly-once. Cần phân tích hiệu ứng ở **toàn bộ ranh giới**, transaction, outbox, consumer và retry.

## 7. Kiểm thử tích hợp với nơi lưu trữ

### 7.1. Tập trung vào trạng thái sau sự cố

| Rủi ro | Kiểm thử | Assertion |
|---|---|---|
| Partial commit | Ném lỗi sau decision, trước fact | Không có decision/fact/publication nửa chừng |
| Duplicate write | Gửi lại E101 cùng payload | Một decision + một fact theo key |
| Conflicting retry | Cùng event ID nhưng hash khác | Conflict được ghi và BLOCK, không sửa bản cũ |
| Unique key race | Hai workers ghi E106 đồng thời | Một business effect; worker thua biết trạng thái |
| Constraint violation | Amount/currency sai miền | Không có bản ghi bất hợp lệ được commit |
| Isolation | Reference thay đổi đồng thời | Mọi decision cùng snapshot hoặc fail/retry có phiên bản |
| Stale update | Replay run cũ chạy sau run mới | Không ghi đè generation/publication mới |
| Deadlock/serialization failure | Hai transactions tranh resource | Retry **toàn bộ transaction** có bounded policy |
| Publisher failure | Fact commit thành công, broker publish lỗi | Outbox còn pending, retry không nhân effect |
| Storage recovery | DB restart giữa batch | Replay từ checkpoint, không thiếu/thừa |
| Migration | Thêm NOT NULL/unique/reference field | Reader/writer cũ và mới tương thích theo policy |

**Cần kiểm nơi lưu thực** để thấy unique/foreign key/check constraints, isolation, rollback và transaction semantics. Fake repository có thể giúp test logic nhưng không thay thế integration test của PostgreSQL.

### 7.2. Atomicity và quarantine

Một thiết kế có thể ghi **accepted decisions, quarantined decisions, fact và outbox** trong **một transaction theo batch**; thiết kế khác dùng **một transaction theo event** rồi tổng hợp reconciliation cuối kỳ. Cả hai đều có thể đúng nếu contract rõ:

- Không có accepted decision được xem là published nếu fact/outbox liên quan chưa commit.
- Quarantine không bị xóa khi pipeline retry.
- Reconciliation có thể phân biệt **đang xử lý** với **đã hoàn tất**.
- Publication chỉ được đánh dấu FINAL khi source/decision/fact evidence thỏa policy.

Nếu business cho phép xử lý partial, phải ghi **scope, version, consumer limitations và expiry**; không gọi một bản ghi dở là hoàn tất.

## 8. Kiểm thử dữ liệu tham chiếu: không chỉ là foreign key

Một FK đơn giản chỉ xác nhận mã **có hàng** trong bảng cha tại thời điểm kiểm. Nó không chứng minh rằng:

- Merchant thuộc **đúng tenant**.
- Merchant **được phép hoạt động**.
- Mã có hiệu lực ở **event time**.
- Currency được hỗ trợ trong khoảng thời gian đó.
- Không có **hai reference rows cùng hiệu lực** do SCD overlap.
- Data owner đã phê duyệt **reference snapshot**.
- Reference không bị xóa/đổi giữa lúc kiểm và lúc publish.

### 8.1. Lookup theo điểm thời gian

Với một event `e`, bản ghi reference `r` hợp lệ khi:

\[
e.tenant=r.tenant,\qquad
e.merchant\_id=r.merchant\_id
\]

\[
r.valid\_from\le e.event\_at
\quad\land\quad
(r.valid\_to\ \text{IS NULL}\ \lor\ e.event\_at<r.valid\_to).
\]

Cửa sổ hiệu lực là **nửa mở** `[valid_from, valid_to)`. Một event ở đúng `valid_to` **không được sử dụng row đã hết hạn**.

### 8.2. Phải phân biệt 0, 1 và nhiều match

| Số reference rows hiệu lực | Kết quả |
|---:|---|
| **0** | `REF_NOT_FOUND_OR_NOT_EFFECTIVE` |
| **1**, enabled | Có thể PASS reference gate |
| **1**, disabled | `REF_DISABLED` |
| **≥2** | `REF_AMBIGUOUS_OVERLAP`, không chọn bằng `LIMIT 1` |

Không dùng `INNER JOIN` rồi âm thầm làm rơi bản ghi không có reference. Không dùng `LEFT JOIN` vào bảng SCD có overlap rồi vô tình **nhân tiền**. Cần đo số match trước khi quyết định.

### 8.3. Reference snapshot và source event time

Nếu batch chạy lại sau một tháng, bản ghi reference “mới nhất” có thể khác thời điểm event xảy ra. Để tái lập:

- pin `reference_snapshot_id` hoặc registry release version;
- dùng `event_at` hoặc business effective date theo contract;
- ghi reference row ID/version đã match;
- kiểm source/reference cùng tenant và domain;
- không sửa lịch sử cũ bằng cách dùng `NOW()` làm điều kiện hiệu lực.

Snapshot của **dữ liệu tham chiếu** khác với **ngày chạy test**. Trong production, cần hợp đồng về retroactive corrections (thay đổi reference hồi tố) và quy trình replay/restatement.

## 9. Oracle thử nghiệm: trạng thái lỗi là kết quả hợp lệ của testcase

Với fixture `B1`, expected decisions **được khai báo trước khi chạy pipeline**:

| Event | Expected decision | Expected reason | Expected fact |
|---|---|---|---|
| E101 | ACCEPTED | — | 100.000 VND |
| E102 | ACCEPTED | — | 200.000 VND |
| E103 | QUARANTINED | REF_MERCHANT_MISSING | Không có |
| E104 | QUARANTINED | REF_CURRENCY_NOT_EFFECTIVE | Không có |
| E105 | ACCEPTED | — | 0 VND |
| E106 | ACCEPTED | — | 50.000 VND |

Một integration test được coi là **đạt** khi pipeline thực tế tạo **đúng sáu decisions**, **đúng bốn fact keys**, đúng amount/currency/merchant và **đúng reasons**. Một event không xuất hiện trong fact **chưa phải lỗi kiểm thử** nếu nó được ghi quarantine đúng contract.

### 9.1. Test oracle không được dựa vào code đang thử

Sai lầm:

```text
actual = pipeline.run(input)
expected = pipeline.run(input)
assert expected == actual
```

Đây chỉ là phép so hai lần gọi cùng logic. Golden fixtures cần được tính độc lập dựa trên yêu cầu, có **con số kiểm tra thủ công và phân biệt zero/missing/ref-invalid**.

### 9.2. Bài kiểm thử đạt nhưng batch chưa sẵn sàng sử dụng

Ví dụ Finance yêu cầu 100% sự kiện nguồn được xử lý và **không có quarantine** trước settlement. Pipeline đúng khi cách ly E103/E104, nhưng:

```text
INTEGRATION_TEST_RESULT = PASS
DATASET_QUALITY_GATE    = NOT_READY_FOR_FINANCE
reason                  = TWO_QUARANTINED_EVENTS
source_receipt          = COMPLETE
pipeline_correctness    = AS_EXPECTED
```

Nếu một dashboard Ops được duyệt dùng riêng các event accepted, có thể `READY_WITH_LIMITATIONS` với disclosure, owner, expiry và phạm vi metric. Không dùng status **PASS test** để tự bật publication Finance.

## 10. Chuẩn bị môi trường PostgreSQL 15+ để kiểm thử

Các đoạn SQL sau mô tả một **test fixture** độc lập, dành cho database/schema test. **Không chạy trên production**, không dùng lệnh xóa toàn bộ schema hoặc reset dữ liệu ngoài phạm vi test đã cô lập. Các đoạn seed giữ ví dụ đủ đơn giản để có thể xác minh bằng tay.

### 10.1. Manifest và delivery attempts

```sql
CREATE TABLE dq_it_batch (
    batch_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    CHECK (expected_unique_events >= 0)
);

CREATE TABLE dq_it_delivery (
    batch_id TEXT NOT NULL REFERENCES dq_it_batch(batch_id),
    delivery_id TEXT NOT NULL,
    partition_id INT NOT NULL,
    source_offset BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    merchant_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,delivery_id),
    UNIQUE (batch_id,partition_id,source_offset),
    CHECK (partition_id >= 0),
    CHECK (source_offset >= 0),
    CHECK (amount_minor >= 0),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(payload_fingerprint) <> '')
);
```

`dq_it_delivery` lưu cả **delivery retries**. Bảng typed được dùng sau một bước parser/receipt validation, không thay thế lưu **raw bytes, schema version, event ID namespace và checksums thật**. Trong production, cùng event có thể lặp ở **offset mới**; ví dụ dưới tạo offset khác nhau cho retries.

### 10.2. Dữ liệu tham chiếu có hiệu lực theo thời gian

```sql
CREATE TABLE dq_it_merchant_ref (
    reference_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    enabled BOOLEAN NOT NULL,
    PRIMARY KEY (
        reference_snapshot_id,tenant_id,
        merchant_id,valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

CREATE TABLE dq_it_currency_ref (
    reference_snapshot_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    enabled BOOLEAN NOT NULL,
    minor_unit_scale INT NOT NULL,
    PRIMARY KEY (
        reference_snapshot_id,currency_code,valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (minor_unit_scale BETWEEN 0 AND 9)
);
```

PK trong hai bảng **không chặn mọi trường hợp SCD overlap**, vì hai rows cùng key có thể bắt đầu ở hai thời điểm khác nhau và chồng lấn hiệu lực. Cần kiểm overlap hoặc exclusion constraint phù hợp; bài sẽ kiểm match count và tình huống overlap ở phần sau.

### 10.3. Decisions, fact và expected outcomes

```sql
CREATE TABLE dq_it_decision (
    batch_id TEXT NOT NULL REFERENCES dq_it_batch(batch_id),
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    decision TEXT NOT NULL,
    reason_code TEXT,
    reference_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    evaluation_id TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    CHECK (decision IN ('ACCEPTED','QUARANTINED')),
    CHECK (amount_minor >= 0),
    CHECK (
        (decision='ACCEPTED' AND reason_code IS NULL)
        OR
        (decision='QUARANTINED' AND reason_code IS NOT NULL)
    )
);

CREATE TABLE dq_it_fact (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    publication_version BIGINT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    FOREIGN KEY (batch_id,event_id)
        REFERENCES dq_it_decision(batch_id,event_id),
    CHECK (amount_minor >= 0),
    CHECK (publication_version > 0)
);

CREATE TABLE dq_it_expected_decision (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_decision TEXT NOT NULL,
    expected_reason TEXT,
    expected_amount_minor NUMERIC(20,0) NOT NULL,
    expected_currency TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id)
);
```

**Quan trọng:** FK `dq_it_fact→dq_it_decision` chỉ bảo đảm decision tồn tại, **không** tự bảo đảm decision là `ACCEPTED`. Bước kiểm tích hợp phải xác minh **không có fact cho quarantined decisions**; production nên có cơ chế transaction/gate ngăn insert sai.

Bảng `dq_it_expected_decision` là **oracle của test**, không phải bảng production do job đang thử tự điền.

## 11. SQL: seed fixture nguồn và tham chiếu

### 11.1. Manifest và reference rows

```sql
INSERT INTO dq_it_batch VALUES (
    'B1','T1','ORDER_API',
    'source-B1-v1',6,TRUE,TRUE
);

INSERT INTO dq_it_merchant_ref VALUES
('ref-20261210-v1','T1','M01',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('ref-20261210-v1','T1','M02',
 '2026-01-01T00:00:00Z',NULL,TRUE);

INSERT INTO dq_it_currency_ref VALUES
('ref-20261210-v1','VND',
 '2026-01-01T00:00:00Z',NULL,TRUE,0),
('ref-20261210-v1','USD',
 '2026-01-01T00:00:00Z',
 '2026-12-01T00:00:00Z',TRUE,2);
```

`minor_unit_scale` ở bảng trên là thông tin policy minh họa cho **số chữ số thập phân của major→minor**, không dùng để tự thực hiện FX conversion. Không cộng VND và USD vào cùng một tổng.

### 11.2. Tám delivery attempts

```sql
INSERT INTO dq_it_delivery (
    batch_id,delivery_id,partition_id,source_offset,
    event_id,tenant_id,event_at,merchant_id,
    currency_code,amount_minor,payload_fingerprint,
    received_at
)
VALUES
('B1','D01',0,101,'E101','T1',
 '2026-12-10T09:10:00Z','M01','VND',100000,'hash-E101',
 '2026-12-10T09:10:02Z'),
('B1','D02',0,102,'E102','T1',
 '2026-12-10T09:12:00Z','M01','VND',200000,'hash-E102',
 '2026-12-10T09:12:03Z'),
('B1','D03',0,103,'E103','T1',
 '2026-12-10T09:14:00Z','M99','VND',75000,'hash-E103',
 '2026-12-10T09:14:03Z'),
('B1','D04',0,104,'E104','T1',
 '2026-12-10T09:16:00Z','M02','USD',5000,'hash-E104',
 '2026-12-10T09:16:03Z'),
('B1','D05',0,105,'E105','T1',
 '2026-12-10T09:18:00Z','M02','VND',0,'hash-E105',
 '2026-12-10T09:18:02Z'),
('B1','D06',0,106,'E106','T1',
 '2026-12-10T09:20:00Z','M02','VND',50000,'hash-E106',
 '2026-12-10T09:20:02Z'),
-- Hai retries cùng event ID và cùng fingerprint
('B1','D07',0,107,'E101','T1',
 '2026-12-10T09:10:00Z','M01','VND',100000,'hash-E101',
 '2026-12-10T09:21:00Z'),
('B1','D08',0,108,'E106','T1',
 '2026-12-10T09:20:00Z','M02','VND',50000,'hash-E106',
 '2026-12-10T09:22:00Z');
```

`hash-E101` và các chuỗi tương tự là **nhãn test mô phỏng fingerprint**, không phải SHA-256 được tính từ raw bytes. Trong production phải tính hash đáng tin từ payload **đầy đủ và canonical policy rõ**, và so các field đã parse với raw. Hai payload khác nhau mà có cùng nhãn test không thể coi là chứng cứ về integrity.

### 11.3. Oracle outcomes

```sql
INSERT INTO dq_it_expected_decision
VALUES
('B1','E101','ACCEPTED',NULL,100000,'VND'),
('B1','E102','ACCEPTED',NULL,200000,'VND'),
('B1','E103','QUARANTINED',
 'REF_MERCHANT_MISSING',75000,'VND'),
('B1','E104','QUARANTINED',
 'REF_CURRENCY_NOT_EFFECTIVE',5000,'USD'),
('B1','E105','ACCEPTED',NULL,0,'VND'),
('B1','E106','ACCEPTED',NULL,50000,'VND');
```

**Không chèn expected outcomes vào `dq_it_decision` hoặc `dq_it_fact` trong kiểm thử thật.** Hai bảng đó phải được **pipeline đang kiểm thử** ghi sau khi đọc fixtures. Nếu tự seed luôn actual=expected, suite chỉ tự so dữ liệu mẫu, chưa kiểm integration.

## 12. SQL: kiểm nguồn, retry và tính đầy đủ

### 12.1. Kiểm hồ sơ delivery và xung đột payload

```sql
WITH per_event AS (
    SELECT
        batch_id,tenant_id,event_id,
        COUNT(*) AS attempts,
        COUNT(DISTINCT payload_fingerprint) AS distinct_hashes
    FROM dq_it_delivery
    WHERE batch_id='B1'
    GROUP BY batch_id,tenant_id,event_id
),
counts AS (
    SELECT
        COUNT(*)::BIGINT AS unique_events,
        COALESCE(SUM(attempts),0)::BIGINT
            AS delivery_attempts,
        COALESCE(SUM(attempts-1),0)::BIGINT
            AS extra_delivery_attempts,
        COUNT(*) FILTER (
            WHERE distinct_hashes>1
        )::BIGINT AS payload_conflict_event_ids
    FROM per_event
)
SELECT
    b.batch_id,
    b.expected_unique_events,
    b.manifest_closed,
    b.manifest_verified,
    c.unique_events,
    c.delivery_attempts,
    c.extra_delivery_attempts,
    c.payload_conflict_event_ids,
    CASE
      WHEN b.manifest_closed IS DISTINCT FROM TRUE
        OR b.manifest_verified IS DISTINCT FROM TRUE
        THEN 'UNKNOWN_SOURCE_FINALITY'
      WHEN c.payload_conflict_event_ids>0
        THEN 'BLOCK_PAYLOAD_CONFLICT'
      WHEN c.unique_events<>b.expected_unique_events
        THEN 'BLOCK_SOURCE_COVERAGE_MISMATCH'
      ELSE 'PASS_RECEIPT'
    END AS receipt_gate
FROM dq_it_batch AS b
CROSS JOIN counts AS c
WHERE b.batch_id='B1';
```

Kỳ vọng: `unique=6`, `attempts=8`, `extra=2`, `conflicts=0`, `receipt_gate=PASS_RECEIPT`.

**Giới hạn:** so `COUNT(DISTINCT hash)` chưa đủ nếu raw hash được tính không đáng tin hoặc metadata typed đổi trong khi raw fingerprint giống. Production cần so raw integrity, event namespace, schema version và field-level identity; fixture giả định fingerprint đủ để phát hiện payload change.

### 12.2. Không cho dedup che xung đột

Trước khi chọn một attempt đại diện, phải chạy `payload_conflict_event_ids`. Nếu lớn hơn 0, **BLOCK** hoặc quarantine những event IDs bị xung đột. Không làm:

```sql
-- Không làm thế này trên dữ liệu chưa kiểm conflict:
SELECT DISTINCT ON (event_id) *
FROM dq_it_delivery
ORDER BY event_id,received_at DESC;
```

Vì nó chọn “last arrived” tùy ý, có thể làm biến mất payload/tiền sai và khiến việc replay ra kết quả khác.

### 12.3. Chỉ lấy bản unique sau receipt gate

```sql
WITH unique_events AS (
    SELECT DISTINCT ON (batch_id,tenant_id,event_id)
        batch_id,tenant_id,event_id,
        event_at,merchant_id,currency_code,
        amount_minor,payload_fingerprint
    FROM dq_it_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,tenant_id,event_id,
             received_at,delivery_id
)
SELECT *
FROM unique_events
ORDER BY event_id;
```

Truy vấn này **phải chạy sau** gate không có conflict và manifest xác minh, hoặc trong transaction/cùng snapshot đã pin. Nếu chạy trước gate, tính unique không chứng minh dữ liệu nguồn đã đầy đủ.

## 13. SQL: kiểm reference effective-time không nhân bản bản ghi

Đây là phép kiểm quan trọng của bài: không dùng `INNER JOIN` để làm rơi E103 hay tạo hai bản ghi nếu SCD overlap.

### 13.1. Đếm effective matches theo event

```sql
WITH unique_events AS (
    SELECT DISTINCT ON (batch_id,tenant_id,event_id)
        batch_id,tenant_id,event_id,event_at,
        merchant_id,currency_code,amount_minor
    FROM dq_it_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,tenant_id,event_id,
             received_at,delivery_id
)
SELECT
    e.event_id,e.merchant_id,e.currency_code,
    m.merchant_matches,
    m.enabled_merchant_matches,
    c.currency_matches,
    c.enabled_currency_matches,
    CASE
      WHEN m.merchant_matches=0
        THEN 'REF_MERCHANT_MISSING'
      WHEN m.merchant_matches>1
        THEN 'REF_MERCHANT_AMBIGUOUS'
      WHEN m.enabled_merchant_matches<>1
        THEN 'REF_MERCHANT_DISABLED'
      WHEN c.currency_matches=0
        THEN 'REF_CURRENCY_NOT_EFFECTIVE'
      WHEN c.currency_matches>1
        THEN 'REF_CURRENCY_AMBIGUOUS'
      WHEN c.enabled_currency_matches<>1
        THEN 'REF_CURRENCY_DISABLED'
      ELSE 'ACCEPTED_BY_REFERENCE'
    END AS reference_gate
FROM unique_events AS e
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS merchant_matches,
        COUNT(*) FILTER (
            WHERE enabled
        ) AS enabled_merchant_matches
    FROM dq_it_merchant_ref AS r
    WHERE r.reference_snapshot_id='ref-20261210-v1'
      AND r.tenant_id=e.tenant_id
      AND r.merchant_id=e.merchant_id
      AND e.event_at>=r.valid_from
      AND (
          r.valid_to IS NULL
          OR e.event_at<r.valid_to
      )
) AS m
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS currency_matches,
        COUNT(*) FILTER (
            WHERE enabled
        ) AS enabled_currency_matches
    FROM dq_it_currency_ref AS r
    WHERE r.reference_snapshot_id='ref-20261210-v1'
      AND r.currency_code=e.currency_code
      AND e.event_at>=r.valid_from
      AND (
          r.valid_to IS NULL
          OR e.event_at<r.valid_to
      )
) AS c
ORDER BY e.event_id;
```

Kết quả:

```text
E101  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
E102  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
E103  0 merchant / 1 currency  REF_MERCHANT_MISSING
E104  1 merchant / 0 currency  REF_CURRENCY_NOT_EFFECTIVE
E105  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
E106  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
```

**Bài test cố tình cho E103 và E104 thất bại theo đúng lý do.** Nếu pipeline `INNER JOIN` và trả `accepted=4` nhưng **không có quarantine record E103/E104**, phải coi là **FAIL_DATA_LOSS**, dù số fact cuối tình cờ đúng.

### 13.2. Kiểm overlap reference bằng khoảng nửa mở

Ví dụ hai rows cùng merchant và snapshot:

```text
row A: [2026-01-01, 2026-12-20)
row B: [2026-12-01, +∞)
```

Ngày 10/12, cả hai cùng hiệu lực. Nếu trực tiếp join, E101 có thể bị **nhân đôi**. Truy vấn tìm overlap theo key:

```sql
SELECT
    a.reference_snapshot_id,
    a.tenant_id,a.merchant_id,
    a.valid_from AS from_a,
    a.valid_to AS to_a,
    b.valid_from AS from_b,
    b.valid_to AS to_b
FROM dq_it_merchant_ref AS a
JOIN dq_it_merchant_ref AS b
  ON b.reference_snapshot_id=a.reference_snapshot_id
 AND b.tenant_id=a.tenant_id
 AND b.merchant_id=a.merchant_id
 AND a.valid_from<b.valid_from
WHERE a.valid_from<
    COALESCE(
        b.valid_to,'infinity'::TIMESTAMPTZ
    )
  AND b.valid_from<
    COALESCE(
        a.valid_to,'infinity'::TIMESTAMPTZ
    );
```

Nếu trả hàng, `BLOCK_REF_OVERLAP` với các keys/periods bị ảnh hưởng. Có thể dùng PostgreSQL range/exclusion constraint cho môi trường production để ngăn overlap từ đầu, nhưng phải chuẩn hóa cách xử lý `valid_to=NULL` và version; không chỉ đặt unique trên `valid_from`.

### 13.3. Kiểm boundary đúng `valid_to`

Với currency USD reference có `valid_to=2026-12-01T00:00:00Z`:

- Event `2026-11-30T23:59:59.999Z` có thể match.
- Event `2026-12-01T00:00:00Z` **không** match row cũ.
- Event `2026-12-10T09:16:00Z` (E104) **không** match.

Không dùng `BETWEEN valid_from AND valid_to`, vì `BETWEEN` đóng cả hai biên và sẽ cho phép event đúng lúc row hết hiệu lực.

## 14. SQL: kiểm actual decisions với oracle độc lập

Sau khi source adapter/pipeline đang test thực sự ghi `dq_it_decision`, chạy:

```sql
WITH expected AS (
    SELECT *
    FROM dq_it_expected_decision
    WHERE batch_id='B1'
),
actual AS (
    SELECT *
    FROM dq_it_decision
    WHERE batch_id='B1'
),
diff AS (
    SELECT
        COALESCE(e.event_id,a.event_id) AS event_id,
        e.expected_decision,
        a.decision AS actual_decision,
        e.expected_reason,
        a.reason_code AS actual_reason,
        e.expected_amount_minor,
        a.amount_minor,
        e.expected_currency,
        a.currency_code,
        CASE
          WHEN e.event_id IS NULL THEN 'EXTRA_DECISION'
          WHEN a.event_id IS NULL THEN 'MISSING_DECISION'
          WHEN e.expected_decision IS DISTINCT FROM a.decision
            OR e.expected_reason IS DISTINCT FROM a.reason_code
            OR e.expected_amount_minor IS DISTINCT FROM a.amount_minor
            OR e.expected_currency IS DISTINCT FROM a.currency_code
            THEN 'DECISION_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM expected AS e
    FULL OUTER JOIN actual AS a
      ON a.batch_id=e.batch_id
     AND a.event_id=e.event_id
)
SELECT
    COUNT(*) AS union_event_ids,
    COUNT(*) FILTER (WHERE result='MATCH')
        AS matched_decisions,
    COUNT(*) FILTER (WHERE result='MISSING_DECISION')
        AS missing_decisions,
    COUNT(*) FILTER (WHERE result='EXTRA_DECISION')
        AS extra_decisions,
    COUNT(*) FILTER (WHERE result='DECISION_MISMATCH')
        AS mismatched_decisions
FROM diff;
```

Kỳ vọng sau successful pipeline run:

```text
union_event_ids      = 6
matched_decisions    = 6
missing_decisions    = 0
extra_decisions      = 0
mismatched_decisions = 0
```

**Không so mỗi `decision` mà bỏ `reason_code`**: E103 và E104 có thể cùng được quarantine nhưng lý do sai, dẫn tới remediation sai.

### 14.1. Kiểm version và evidence của actual decisions

```sql
SELECT
    event_id,decision,reason_code,
    reference_snapshot_id,rule_version,evaluation_id
FROM dq_it_decision
WHERE batch_id='B1'
  AND (
       reference_snapshot_id<>'ref-20261210-v1'
       OR rule_version<>'dq-order-v3'
       OR evaluation_id IS NULL
       OR BTRIM(evaluation_id)=''
  );
```

Phải trả **0 hàng**. Nếu job dùng reference version khác với oracle, dù kết quả hiện tại tình cờ giống nhau, cần báo **WRONG_EVIDENCE_VERSION** và đánh giá khả năng so sánh.

## 15. SQL: accepted→fact theo khóa và giá trị

**Đã quyết định ACCEPTED** chưa đủ; dữ liệu cần được lưu ở fact đúng khóa, số tiền và currency. Dùng `FULL OUTER JOIN` hai chiều, vì một event vừa thiếu vừa có event thừa có thể khiến counts bằng nhau.

```sql
WITH accepted AS (
    SELECT
        batch_id,event_id,tenant_id,merchant_id,
        currency_code,amount_minor
    FROM dq_it_decision
    WHERE batch_id='B1' AND decision='ACCEPTED'
),
fact AS (
    SELECT
        batch_id,event_id,tenant_id,merchant_id,
        currency_code,amount_minor
    FROM dq_it_fact
    WHERE batch_id='B1'
),
paired AS (
    SELECT
        COALESCE(a.event_id,f.event_id) AS event_id,
        CASE
          WHEN a.event_id IS NULL
            THEN 'FACT_WITHOUT_ACCEPTED'
          WHEN f.event_id IS NULL
            THEN 'ACCEPTED_NOT_PUBLISHED'
          WHEN a.tenant_id IS DISTINCT FROM f.tenant_id
            OR a.merchant_id IS DISTINCT FROM f.merchant_id
            OR a.currency_code IS DISTINCT FROM f.currency_code
            OR a.amount_minor IS DISTINCT FROM f.amount_minor
            THEN 'FACT_VALUE_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM accepted AS a
    FULL OUTER JOIN fact AS f
      ON f.batch_id=a.batch_id
     AND f.event_id=a.event_id
)
SELECT
    COUNT(*) FILTER (WHERE result='MATCH')
        AS matched_fact_keys,
    COUNT(*) FILTER (
        WHERE result='FACT_WITHOUT_ACCEPTED'
    ) AS unauthorized_or_extra_facts,
    COUNT(*) FILTER (
        WHERE result='ACCEPTED_NOT_PUBLISHED'
    ) AS missing_facts,
    COUNT(*) FILTER (
        WHERE result='FACT_VALUE_MISMATCH'
    ) AS value_mismatch_facts
FROM paired;
```

Kỳ vọng: **4 matched**, **0 extra**, **0 missing**, **0 value mismatch**.

### 15.1. Tổng tiền theo currency

```sql
SELECT
    'DECISION' AS layer,
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS total_minor
FROM dq_it_decision
WHERE batch_id='B1'
  AND decision='ACCEPTED'
GROUP BY currency_code

UNION ALL

SELECT
    'FACT' AS layer,
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS total_minor
FROM dq_it_fact
WHERE batch_id='B1'
GROUP BY currency_code
ORDER BY currency_code,layer;
```

Kết quả mẫu:

```text
DECISION | VND | 4 | 350000
FACT     | VND | 4 | 350000
```

**Không cộng giá trị 5.000 minor units USD của E104** vào VND; event này đang bị cách ly vì reference không hiệu lực. Không làm một `SUM` chung khi currencies khác nhau.

### 15.2. Một query chống mất event ở quarantine

```sql
WITH raw_unique AS (
    SELECT DISTINCT batch_id,tenant_id,event_id
    FROM dq_it_delivery
    WHERE batch_id='B1'
),
decisions AS (
    SELECT batch_id,tenant_id,event_id
    FROM dq_it_decision
    WHERE batch_id='B1'
)
SELECT
    r.event_id AS raw_event_without_decision
FROM raw_unique AS r
LEFT JOIN decisions AS d
  ON d.batch_id=r.batch_id
 AND d.tenant_id=r.tenant_id
 AND d.event_id=r.event_id
WHERE d.event_id IS NULL;
```

Kỳ vọng **0 hàng** sau khi batch hoàn tất. Nếu có E103/E104, hệ thống đã **làm rơi record** thay vì tạo quarantine. Một report có `accepted=4` không thể tự thay thế phép kiểm này.

## 16. Negative tests cho database và rollback

### 16.1. Phản ví dụ nguy hiểm

Luồng ghi:

```text
INSERT decision(E101, ACCEPTED)
COMMIT
INSERT fact(E101)
network fails
```

Lúc này decision báo accepted nhưng fact chưa tồn tại. Nếu source offset đã ACK, E101 có thể không được nhận lại; nếu offset chưa ACK thì retry phải có idempotency.

### 16.2. Thiết kế transaction an toàn

Một mẫu **theo event**:

```text
BEGIN TRANSACTION
  verify source identity and reference snapshot
  write or compare immutable decision by event ID
  if ACCEPTED:
      write/compare fact by event ID
      append publication outbox event
COMMIT
only then ACK source offset
```

Nếu thất bại giữa các bước trước `COMMIT`, transaction phải **ROLLBACK toàn bộ**. Nếu có outbox, publisher xử lý bất đồng bộ nhưng audit biết fact đã commit và outbox chưa được gửi; không tuyên bố consumer đã nhận chỉ vì fact có trong DB.

### 16.3. Cách thực hiện failure injection đúng

1. Tạo DB test mới từ migrations, seed B1 và reference.
2. Bật hook trong code test: **throw after decision insert, before fact insert**.
3. Chạy pipeline với một event, kỳ vọng transaction fail.
4. Dùng connection mới kiểm `COUNT(decision)=0`, `COUNT(fact)=0`, `outbox=0` trong phạm vi event chưa commit.
5. Tắt hook, retry cùng source event.
6. Xác minh **một decision, một fact, một outbox effect**, cùng đúng amount.
7. Retry lần nữa; mọi business effects giữ nguyên, attempts/audit có thể tăng.

**Không bắt exception là đủ.** Nếu DB đã commit một phần, testcase phải FAIL.

### 16.4. Concurrent writers và isolation

Hai worker có thể cùng đọc `E106` “chưa tồn tại” và cùng định insert. Cần **database unique constraints và transaction** — phép `SELECT not exists` ở ứng dụng **không phải** khóa chống race.

Các cách thường dùng:

- unique key `(batch_id,event_id)`;
- `INSERT ... ON CONFLICT DO NOTHING` **chỉ khi** đã xác minh retry cùng identity/payload/rule version;
- `ON CONFLICT DO UPDATE` có điều kiện kiểm generation/hash; nếu khác payload phải báo conflict;
- transaction isolation phù hợp, xử lý serialization failures;
- idempotent outbox và consumer dedup.

**Exactly-once effect** là thuộc tính của toàn hệ thống, cần test cả restart/retry và publication, không tự suy từ một lệnh `UPSERT`.

## 17. Kiểm thử reference drift, thiếu và mơ hồ

### 17.1. Thay đổi reference trong lúc pipeline chạy

Mô phỏng:

```text
T1: pipeline reads merchant M02 from ref snapshot R1
T2: reference service publishes R2, disables M02
T1: pipeline writes decision but logs snapshot "latest"
```

Nếu không pin version, kết quả có thể không tái hiện được. Trong integration test:

1. Lấy reference snapshot/version `R1`.
2. Pause sau lookup.
3. Thay đổi reference `R2` trong một transaction khác hoặc mock service response.
4. Resume pipeline.
5. Assert: decision dùng **R1 đã pin**, hoặc hệ thống phát hiện version changed và **retry toàn bộ evaluation**; không được ghi “latest” mơ hồ.
6. Re-run với R2 dưới run/version mới và lưu cả hai attempts.

Một transaction `REPEATABLE READ` giúp ổn định snapshot **trong PostgreSQL**, nhưng không tự pin dữ liệu của **reference service bên ngoài**. Với nguồn ngoài, phải có API version/ETag/snapshot reference hoặc cơ chế kiểm lại.

### 17.2. Khi reference mất kết nối

Nếu merchant reference API timeout:

- **Không** biến timeout thành `REF_MERCHANT_MISSING`. Đây là **UNKNOWN_REFERENCE_UNAVAILABLE**, chưa có bằng chứng merchant không tồn tại.
- Dùng bounded retries/circuit breaker theo contract.
- Nếu cho fallback cache, kiểm **cache version/TTL và business approval**.
- Với Finance, không thể cho ACCEPTED chỉ vì “không có phản hồi lỗi”.
- Ghi latency, attempts và dependency health.

### 17.3. Thay đổi hồi tố

Nếu reference correction làm M99 hợp lệ cho ngày 10/12 theo một snapshot mới, E103 có thể được đánh giá lại. Đây là **new evaluation run/replay**, không phải bằng chứng quyết định quarantine của snapshot R1 đã “sai” khi thực hiện theo contract R1.

Giữ `old_decision, new_decision, old/new reference versions, authorization, reason, publication supersedes` để kiểm toán.

## 18. Java 17: bộ assertion đọc trạng thái PostgreSQL thật

Đoạn Java dùng **JDBC**, chỉ phụ thuộc vào **PostgreSQL JDBC driver trong runtime** và Java 17. Nó được gọi **sau khi integration runner đã thực sự khởi động pipeline trên fixture B1 và pipeline đã commit**. Không chèn expected outputs vào actual tables; đó là trách nhiệm của code đang được kiểm thử.

Mục tiêu Java: đọc số liệu từ DB, kiểm đúng **delivery/unique/decision/fact** và truy vấn lỗi theo **key**, dùng `BigDecimal` cho amount. Không dùng `double` để đối soát tiền.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class IntegratedQualityAssertions {
    record Counts(
        long sourceExpected,
        long attempts,
        long rawUnique,
        long accepted,
        long quarantined,
        long factRows,
        BigDecimal acceptedVndMinor,
        BigDecimal factVndMinor
    ) {}

    static long count(
            Connection db, String sql, String batchId)
            throws SQLException {
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1,batchId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new IllegalStateException(
                    "Count query returned no row"
                );
                return rs.getLong(1);
            }
        }
    }

    static BigDecimal amount(
            Connection db, String tableName,
            boolean acceptedOnly, String batchId)
            throws SQLException {
        // TableName is an internal constant, not user input.
        if (!tableName.equals("dq_it_decision")
                && !tableName.equals("dq_it_fact"))
            throw new IllegalArgumentException(
                "Unexpected tableName"
            );

        String sql =
            "SELECT SUM(amount_minor) FROM " + tableName
            + " WHERE batch_id=? AND currency_code='VND'"
            + (acceptedOnly ? " AND decision='ACCEPTED'" : "");

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1,batchId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new IllegalStateException(
                    "Amount query returned no row"
                );
                BigDecimal value = rs.getBigDecimal(1);
                return value == null ? BigDecimal.ZERO : value;
            }
        }
    }

    static Counts load(Connection db, String batchId)
            throws SQLException {
        String manifestSql =
            "SELECT expected_unique_events FROM dq_it_batch"
            + " WHERE batch_id=?";
        long expected;
        try (PreparedStatement ps =
                 db.prepareStatement(manifestSql)) {
            ps.setString(1,batchId);
            try (ResultSet rs=ps.executeQuery()) {
                if (!rs.next()) throw new IllegalStateException(
                    "Missing manifest"
                );
                expected=rs.getLong(1);
            }
        }

        long attempts=count(db,
            "SELECT COUNT(*) FROM dq_it_delivery"
            + " WHERE batch_id=?",batchId);

        long rawUnique=count(db,
            "SELECT COUNT(*) FROM ("
            + " SELECT tenant_id,event_id FROM dq_it_delivery"
            + " WHERE batch_id=?"
            + " GROUP BY tenant_id,event_id"
            + ") AS grouped",batchId);

        long accepted=count(db,
            "SELECT COUNT(*) FROM dq_it_decision"
            + " WHERE batch_id=? AND decision='ACCEPTED'",
            batchId);

        long quarantined=count(db,
            "SELECT COUNT(*) FROM dq_it_decision"
            + " WHERE batch_id=? AND decision='QUARANTINED'",
            batchId);

        long factRows=count(db,
            "SELECT COUNT(*) FROM dq_it_fact WHERE batch_id=?",
            batchId);

        return new Counts(
            expected,attempts,rawUnique,
            accepted,quarantined,factRows,
            amount(db,"dq_it_decision",true,batchId),
            amount(db,"dq_it_fact",false,batchId)
        );
    }

    static void verify(Counts c) {
        if (c.sourceExpected()!=6)
            throw new AssertionError("Manifest expected != 6");
        if (c.attempts()!=8)
            throw new AssertionError("Delivery attempts != 8");
        if (c.rawUnique()!=6)
            throw new AssertionError("Unique raw != 6");
        if (c.accepted()!=4 || c.quarantined()!=2)
            throw new AssertionError("Decision counts mismatch");
        if (c.factRows()!=4)
            throw new AssertionError("Fact rows mismatch");
        if (c.accepted()+c.quarantined()
                !=c.rawUnique())
            throw new AssertionError("Unclassified raw events");
        if (c.acceptedVndMinor().compareTo(
                new BigDecimal("350000"))!=0)
            throw new AssertionError("Accepted amount mismatch");
        if (c.factVndMinor().compareTo(
                new BigDecimal("350000"))!=0)
            throw new AssertionError("Fact amount mismatch");
    }

    static void verifyOracleAndFact(
            Connection db) throws SQLException {
        String oracleDiff =
            "WITH expected AS (SELECT * FROM"
            + " dq_it_expected_decision WHERE batch_id=?),"
            + " actual AS (SELECT * FROM"
            + " dq_it_decision WHERE batch_id=? )"
            + " SELECT COUNT(*) FROM expected e"
            + " FULL OUTER JOIN actual a"
            + " ON e.batch_id=a.batch_id"
            + " AND e.event_id=a.event_id"
            + " WHERE e.event_id IS NULL"
            + " OR a.event_id IS NULL"
            + " OR e.expected_decision IS DISTINCT FROM a.decision"
            + " OR e.expected_reason IS DISTINCT FROM a.reason_code"
            + " OR e.expected_amount_minor"
            + " IS DISTINCT FROM a.amount_minor"
            + " OR e.expected_currency"
            + " IS DISTINCT FROM a.currency_code";

        try (PreparedStatement ps=db.prepareStatement(oracleDiff)) {
            ps.setString(1,"B1");
            ps.setString(2,"B1");
            try (ResultSet rs=ps.executeQuery()) {
                rs.next();
                if (rs.getLong(1)!=0)
                    throw new AssertionError(
                        "Actual decisions differ from oracle"
                    );
            }
        }

        String factDiff =
            "WITH a AS (SELECT * FROM dq_it_decision"
            + " WHERE batch_id=? AND decision='ACCEPTED'),"
            + " f AS (SELECT * FROM dq_it_fact WHERE batch_id=?)"
            + " SELECT COUNT(*) FROM a"
            + " FULL OUTER JOIN f"
            + " ON a.batch_id=f.batch_id"
            + " AND a.event_id=f.event_id"
            + " WHERE a.event_id IS NULL OR f.event_id IS NULL"
            + " OR a.amount_minor IS DISTINCT FROM f.amount_minor"
            + " OR a.currency_code IS DISTINCT FROM f.currency_code"
            + " OR a.merchant_id IS DISTINCT FROM f.merchant_id"
            + " OR a.tenant_id IS DISTINCT FROM f.tenant_id";

        try (PreparedStatement ps=db.prepareStatement(factDiff)) {
            ps.setString(1,"B1");
            ps.setString(2,"B1");
            try (ResultSet rs=ps.executeQuery()) {
                rs.next();
                if (rs.getLong(1)!=0)
                    throw new AssertionError(
                        "Accepted/fact mismatch"
                    );
            }
        }
    }

    public static void main(String[] args) throws Exception {
        // TEST_DB_URL/USER/PASSWORD must target an isolated test DB.
        String url=System.getenv("TEST_DB_URL");
        String user=System.getenv("TEST_DB_USER");
        String password=System.getenv("TEST_DB_PASSWORD");
        if (url==null || user==null || password==null)
            throw new IllegalStateException(
                "Isolated test DB credentials required"
            );

        try (Connection db=DriverManager.getConnection(
                url,user,password)) {
            db.setReadOnly(true);
            Counts snapshot=load(db,"B1");
            verify(snapshot);
            verifyOracleAndFact(db);
            System.out.println(
                "PASS: B1 source/decisions/fact"
            );
        }
    }
}
```

### 18.1. Bộ assertion này kiểm được gì và chưa kiểm gì?

Được kiểm:

- 6 unique events trong 8 delivery attempts;
- 4 accepted + 2 quarantined;
- amount VND 350.000;
- decisions **khớp expected theo event key, reason và amount**;
- accepted→fact **khớp khóa, merchant, tenant, currency và amount**.

Chưa đủ nếu chỉ chạy riêng Java:

- Không tự khởi động pipeline/source adapter hoặc seed DB; runner phải làm việc đó **trước**.
- Không chứng minh source manifest được **ký/xác minh** hay raw hashes đúng.
- Không tự đo reference snapshot, ambiguity, timeout và clock-skew — cần các test ở mục 6–7, 13, 17.
- Không thử transaction rollback hay concurrency — cần test injection thật.
- Không chứng minh publisher đã giao thông báo cho consumer, nếu chỉ đọc fact.
- Không được dùng kết quả này để đánh dấu **Finance READY**, vì E103/E104 vẫn quarantined.

### 18.2. Testcontainers và JUnit 5 dùng ở đâu?

Trong dự án Java, nên xây một test runner:

```text
JUnit 5
  @BeforeAll:
    start disposable PostgreSQL container
    apply DDL/migrations
    insert fixture B1 + reference + expected decisions
    start source mock/broker test endpoint
  @Test:
    invoke real ingestion/staging/storage pipeline
    run IntegratedQualityAssertions
  @Test:
    rerun E101/E106 (same hash) and verify idempotency
  @Test:
    inject transaction failure and verify rollback
  @Test:
    inject reference overlap and assert quarantine
  @AfterAll:
    stop isolated containers
```

Cần các dependency JUnit/Testcontainers/PostgreSQL JDBC theo **version đã được dự án phê duyệt**; đoạn minh họa không buộc một artifact version cụ thể. Không chạy test với connection string trỏ production. Một DB in-memory thường không thay thế được PostgreSQL khi kiểm `TIMESTAMPTZ`, transaction isolation, unique constraints và SQL dialect.

## 19. Ma trận test lỗi và bằng chứng mong đợi

| ID | Lỗi đưa vào môi trường test | Expected behavior | Điều phải kiểm **sau** test |
|---|---|---|---|
| I01 | Hai retries cùng hash | Dedup hợp lệ | 8 attempts, 6 unique, fact không tăng |
| I02 | E101 retry đổi hash | BLOCK_CONFLICT | Không ghi đè fact E101 |
| I03 | Manifest expected 6, chỉ nhận 5 | NOT_READY_SOURCE | Một key thiếu được báo rõ |
| I04 | API timeout rồi retry thành công | Bounded retry | Không mất/nhân event |
| I05 | DB lỗi sau decision, trước fact | ROLLBACK | Không có partial committed state |
| I06 | Hai writers cùng insert E106 | Idempotent/unique | Một business effect |
| I07 | Merchant M99 không có | QUARANTINED | Reason đúng; raw vẫn có |
| I08 | USD reference hết hiệu lực | QUARANTINED | E104 không vào fact |
| I09 | Hai merchant rows overlap | BLOCK_REF_AMBIGUOUS | Không nhân amount/event |
| I10 | Reference service timeout | UNKNOWN_REF | Không biến timeout thành “not found” |
| I11 | Reference snapshot đổi giữa lookup và commit | Pin hoặc fail/retry | Decision ghi đúng version |
| I12 | Event đúng `valid_to` | Không match row cũ | Boundary đúng nửa mở |
| I13 | Fact ghi thừa một quarantine key | BLOCK_PUBLISH | Fact extra phát hiện bằng FULL OUTER JOIN |
| I14 | Fact cùng số dòng nhưng sai event key | BLOCK_PUBLISH | Missing và extra đều được báo |
| I15 | Fact E105 amount 0 biến thành NULL | BLOCK_VALUE | NULL khác 0 |
| I16 | Currency USD bị cộng vào VND | BLOCK_SEMANTIC | Totals nhóm riêng currency |
| I17 | Outbox gửi cùng revision hai lần | Idempotent | Consumer nhận một hiệu ứng |
| I18 | Re-run rule mới | New evaluation/revision | Không ghi đè audit cũ |
| I19 | Reference tenant T2 có cùng M01 | Không cross-tenant lookup | T1 không đọc T2 |
| I20 | Một reference row disabled | QUARANTINED | Reason DISABLED, không NOT_FOUND |
| I21 | Raw JSON schema thêm field bắt buộc | Contract FAIL | Chặn trước stage |
| I22 | Source event có timestamp tương lai | CLOCK_SKEW/UNKNOWN | Không tra sai SCD hiệu lực |
| I23 | Broker offset commit trước DB commit bị crash | Recovery test phát hiện mất event | Source expected vẫn đối soát |
| I24 | Publication sau deadline | TIMELINESS_FAIL | Test logic và SLA tách biệt |

Một test case nên ghi **fixture version, injected fault, assertion query, expected reason, evidence ID, owner và cleanup**; tránh chỉ ghi “nếu exception thì PASS”.

## 20. Kiểm thử tích hợp dữ liệu tham chiếu đa điều kiện

### 20.1. Tham chiếu disabled khác với không tìm thấy

Khi merchant M02 có một reference row hiệu lực nhưng `enabled=false`, kết luận đúng là **REF_MERCHANT_DISABLED**, không phải **REF_MERCHANT_MISSING**. Hai lý do cần quy trình xử lý khác nhau:

- Missing: yêu cầu đồng bộ reference/source keys.
- Disabled: kiểm quyền/hiệu lực nghiệp vụ, có thể cần chặn quyết toán.
- Ambiguous: sửa SCD overlap/duplicate reference.
- Unavailable: dependency timeout, trạng thái UNKNOWN; chưa biết nghiệp vụ đúng/sai.

### 20.2. Reference cardinality phải được kiểm

Một JOIN từ một event tới hai reference rows tạo fan-out:

```text
source:
  E101 amount=100000

reference overlaps:
  M01 row A
  M01 row B

wrong INNER JOIN output:
  E101 / row A / 100000
  E101 / row B / 100000
total = 200000   <-- bị nhân đôi
```

Nếu downstream chỉ dùng `DISTINCT` trên event ID, có thể che source of error, nhưng khi các thuộc tính tham chiếu khác nhau vẫn không biết nên chọn dòng nào. **Fail closed với cardinality>1**, sửa reference trước hoặc dùng rule nghiệp vụ có căn cứ xác định duy nhất.

### 20.3. Đừng gọi test PASS chỉ vì tra “bản mới nhất”

```sql
-- Rủi ro: có thể chọn sai reference tại event time
SELECT *
FROM dq_it_merchant_ref
WHERE tenant_id='T1'
  AND merchant_id='M01'
ORDER BY valid_from DESC
LIMIT 1;
```

Query này không kiểm event time hoặc snapshot. Nếu row mới nhất có hiệu lực **sau** event time, sẽ gây sai. Test phải có dữ liệu ở **trước biên, đúng biên và sau biên** để phát hiện.

## 21. Quy tắc quyết định khi test FAIL, BLOCK hoặc UNKNOWN

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **TEST_PASS** | Actual hành xử đúng expected behavior | E103 được quarantine đúng |
| **TEST_FAIL** | Actual khác golden oracle | E103 mất dấu, E104 được ACCEPTED |
| **BLOCK_DATA_QUALITY** | Lỗi data đã xác nhận ảnh hưởng consumer | Fact sai key/amount hoặc ref ambiguous |
| **UNKNOWN_EVIDENCE** | Không đủ chứng cứ để xác định dữ liệu đúng | Source manifest chưa chốt, reference timeout |
| **NOT_COMPARABLE** | Snapshot/rule/reference versions khác nhau | Oracle R1 nhưng pipeline dùng R2 |
| **READY_WITH_LIMITATIONS** | Consumer được phép dùng projection giới hạn, có approval/expiry | Ops dùng accepted subset đã kiểm |
| **NOT_READY** | Không đủ điều kiện công bố chính thức | Finance cần đủ 6 nhưng có 2 quarantine |

Các trạng thái ở hai trục khác nhau:

```text
TEST_EXECUTION: PASS | FAIL | SKIPPED | INFRA_ERROR
DATA_READINESS:  READY | READY_WITH_LIMITATIONS
                 | BLOCK | UNKNOWN | NOT_READY
```

**Không đổi `INFRA_ERROR` thành `TEST_PASS`** khi database container không khởi động hoặc reference endpoint không phản hồi. Hạ tầng test lỗi nghĩa là **chưa đo được**, cần điều tra.

### 21.1. Một lỗi không được xóa lý do khác

Giả sử cùng batch đã xác nhận E103 thiếu reference, còn source manifest một partition chưa được xác minh. Hệ thống có thể trả `BLOCK` vì có lỗi đã biết, nhưng phải giữ thêm `UNKNOWN_PARTITION_COVERAGE`. Một cờ tổng không thể thay thế **danh sách failures/unknowns** cần khắc phục.

## 22. CI/CD: test gì ở bước nào?

| Pipeline stage | Nội dung | Hành động khi lỗi |
|---|---|---|
| Pull request | Unit + schema/contract tests + small hermetic integration | Chặn merge |
| Build/release candidate | DB migration, transaction, source adapter/retry + SCD fixtures | Chặn release |
| Preproduction | Consumer/provider contract verification, load/chaos nhỏ, permissions | Chặn rollout hoặc yêu cầu approval |
| Canary | Source/version distribution, accepted/quarantine drift, reference coverage | Pause/rollback có điều kiện |
| Production | Manifest/partition health, key/amount reconciliation, SLA, queue backlog | Incident/gate theo use case |
| Restatement | Replay from immutable source, old/new diff, versioned publication | Chỉ phát bản mới khi approved |

### 22.1. Chọn mẫu test đủ đa dạng

- **Happy path** phải có data hợp lệ, zero amount được phép, mixed merchant/currency.
- **Negative path** phải có missing reference, expired/disabled/overlapping reference, unknown source version, payload hash conflict.
- **Recovery path** phải có crash trước/giữa/sau DB commit, broker retry, replay và stale attempts.
- **Time boundary** cần kiểm `valid_to`, event time timezone, late events, source watermark/cutoff.
- **Security path** cần cross-tenant reference, secrets, raw PII logging và output projection.
- **Performance path** cần batch lớn, reference index/use và timeout đúng SLA; không dùng kiểm benchmark mơ hồ để kết luận correctness.

### 22.2. Test không được quá phụ thuộc môi trường

Test chạy “flaky” vì dùng `NOW()`, reference staging thay đổi, hoặc chia sẻ database với test khác sẽ khó phân biệt lỗi thật. Khắc phục bằng **fixed clock, immutable fixtures, pinned versions, isolated schema/containers, deterministic partition sequences và cleanup trong đúng test scope**.

Tuy nhiên, **không loại bỏ tất cả tests có môi trường thật**: contract verification và staging smoke tests giúp phát hiện khác biệt giữa mock contract và upstream thực tế. Tách chúng khỏi suite hermetic để quản lý độ ổn định và giới hạn tác động.

## 23. Metrics và báo cáo chất lượng kiểm thử tích hợp

| Metric | Mẫu số/định nghĩa | Nguy cơ nếu thiếu |
|---|---|---|
| `source_receipt_coverage` | Observed unique / verified expected unique | Nhầm retry với dữ liệu đủ |
| `payload_conflict_event_ids` | Unique identities có ≥2 fingerprints | Che dữ liệu nguồn mâu thuẫn |
| `decision_coverage` | Accepted+quarantine+unknown decisions / raw unique | Mất event trong pipeline |
| `reference_missing_events` | Unique events không có valid reference | Reference thiếu |
| `reference_ambiguous_events` | Unique events có >1 matches | Fan-out và nhân amount |
| `reference_unavailable_rate` | Failed lookup attempts / attempted lookups | Chưa đo được validity |
| `quarantine_rate` | Quarantined unique / raw unique | Dữ liệu không dùng được |
| `accepted_fact_key_diff` | Accepted⊕published key count | Missing/extra output |
| `value_mismatch_keys` | Accepted keys có amount/currency khác fact | Accuracy |
| `transaction_rollback_failures` | Số testcase lỗi vẫn để partial commit | Atomicity |
| `idempotency_violations` | Retry sinh thêm business effect | Uniqueness |
| `replay_version_conflicts` | Old run ghi đè decision/publication mới | History correctness |
| `test_case_coverage` | Assertions chạy đủ / planned cases | Che tests không chạy |
| `integration_test_flakiness` | Non-deterministic rerun failures | Fixture/infra bất ổn |
| `consumer_readiness` | Trạng thái theo policy, evidence version | Nhầm test PASS với data READY |

**Mọi metric phải gắn** `batch_id,tenant,source,source_snapshot,reference_snapshot,rule_version,test_run,evaluated_at`. Báo cáo nên nêu **tử số, mẫu số, tình trạng nguồn đã chốt và các cổng chưa đo**.

### 23.1. Số liệu B1 và cách diễn giải

- Receipt coverage `6/6=100%`.
- Duplicate retry deliveries `2`, không phải 2 duplicate business events được publish.
- Decision coverage `(4+2)/6=100%`.
- Quarantine rate `2/6≈33,33%`.
- Accepted fact parity `4/4=100%` và VND total `350.000`.
- Finance readiness có thể là **NOT_READY**, vì 2 events không đủ điều kiện settlement.

**33,33% của batch thử nhỏ không phải baseline production.** Chỉ dùng con số này để kiểm logic và mẫu số. Ngưỡng production cần căn cứ risk/volume/source cohort.

## 24. Runbook khi kiểm thử tích hợp phát hiện lỗi

1. **Khóa phạm vi:** testcase ID, run ID, batch, source snapshot, tenant, reference version, DB migration version.
2. **Phân loại:** source contract, raw integrity, manifest, reference, transaction, outbox, sink hoặc consumer.
3. **Đóng băng bằng chứng:** raw/hash/offsets, rule/reference snapshots, decision/fact states, transaction logs và trace IDs.
4. **Kiểm oracle:** expected results có độc lập và đúng hiệu lực nghiệp vụ không?
5. **Tách dữ liệu lỗi khỏi lỗi test:** infrastructure timeout, flaky fixture, stale cache, unknown source.
6. **Kiểm phạm vi tác động:** những event keys, currency, merchant, partitions và consumer có liên quan.
7. **Chặn rủi ro:** không công bố Finance khi thiếu/nhân/sai tiền; không xóa raw/quarantine.
8. **Sửa đúng layer:** source adapter, reference registry, parser, transaction, schema migration hay publisher.
9. **Chạy lại test trên fixture đã pin**, không thay oracle để “cho xanh” nếu không có thay đổi yêu cầu được duyệt.
10. **Dry-run replay** affected events theo đúng source/ref versions; so old/new decisions, keys và values.
11. **Phát version mới nếu cần restatement**, lưu `supersedes` và thông báo consumer sử dụng bản cũ.
12. **Regression test** các trường hợp thất bại và giám sát production để bảo đảm không tái phát.

Nếu cần sửa reference M99 hoặc USD hiệu lực hồi tố, phải có **owner approval và effective date**, không cập nhật reference test/production tùy ý chỉ để PASS.

## 25. Bài thực hành có đáp án

### 25.1. Bài tập A — Delivery count khác business event count

Nguồn gửi 8 delivery attempts, gồm E101 và E106 mỗi event bị retry 1 lần với hash giống; manifest expected 6 unique events.

**Yêu cầu:** Tính số unique, số retry, receipt coverage, và quyết định nếu không có payload conflict.

**Đáp án A:** `unique=8−2=6`, `retry=2`, `coverage=6/6=100%`. Nếu manifest đã đóng/xác minh và identity/hash đúng, receipt có thể **PASS**. Không publish 8 business events.

### 25.2. Bài tập B — Quarantine có làm test thất bại không?

Pipeline xử lý B1: 4 accepted, 2 quarantined đúng expected reasons, tạo 4 fact rows với amount chính xác.

**Yêu cầu:** Kết quả test và trạng thái Finance khi yêu cầu không có quarantine?

**Đáp án B:** **Integration test PASS** vì actual khớp golden oracle. **Finance NOT_READY** vì dữ liệu còn 2 sự kiện cách ly. Hai trục khác nhau; cần correction/reference approval và replay nếu muốn tất cả 6 có thể dùng.

### 25.3. Bài tập C — Missing reference hay timeout?

E103 tra M99 trả không có row (reference snapshot đầy đủ). E104 lookup currency trả HTTP timeout, không có câu trả lời.

**Yêu cầu:** Gắn reason nào cho mỗi trường hợp?

**Đáp án C:** E103 có thể là **REF_MERCHANT_MISSING** nếu snapshot có thẩm quyền và đã xác minh; E104 lúc timeout phải **UNKNOWN_REFERENCE_UNAVAILABLE**. Không được ghi `REF_CURRENCY_NOT_EFFECTIVE` chỉ vì dependency không phản hồi. Trong fixture chuẩn, USD hết hiệu lực vì reference được truy vấn thành công; đó là hoàn cảnh **khác** timeout.

### 25.4. Bài tập D — Biên thời gian SCD

Reference USD có hiệu lực `[2026-01-01,2026-12-01)`. Các event ở:

1. 2026-11-30T23:59:59Z.
2. 2026-12-01T00:00:00Z.
3. 2026-12-10T09:16:00Z.

**Đáp án D:** Event 1 nằm trong khoảng hiệu lực; event 2 và 3 **ngoài** vì `valid_to` là biên **loại trừ**. `BETWEEN` dễ sai ở đúng biên; dùng `event_at >= valid_from AND event_at < valid_to`.

### 25.5. Bài tập E — JOIN tham chiếu bị nhân hàng

Một event E101 amount 100.000 match hai rows reference M01 chồng lấn hiệu lực. JOIN trực tiếp tạo hai rows mỗi row 100.000.

**Yêu cầu:** Nếu cộng amount sau join, kết quả? Cách sửa?

**Đáp án E:** Tổng giả **200.000**, thay vì 100.000. Kiểm **reference match count >1** và trả `REF_AMBIGUOUS_OVERLAP`. Sửa source reference/constraint/version hoặc chọn rule duy nhất có phê duyệt; không dùng `LIMIT 1` tùy ý hay `DISTINCT` để che lỗi.

### 25.6. Bài tập F — Partial commit

Job commit decision E101=ACCEPTED nhưng lỗi trước khi insert fact, sau đó ACK offset.

**Yêu cầu:** Vi phạm invariant nào? Test phải xác nhận gì?

**Đáp án F:** Vi phạm accepted→fact correspondence, có nguy cơ mất event vì offset đã ACK. Test phải inject failure và xác minh **transaction rollback** toàn bộ decision/fact/outbox trước commit, hoặc có cơ chế durability/compensation đúng thiết kế; không ACK nguồn trước durable effect. Sau retry, chỉ một effect theo event key.

### 25.7. Bài tập G — Count bằng nhau nhưng khóa khác

Accepted keys là `{E101,E102,E105,E106}`. Fact keys là `{E101,E102,E105,E999}`.

**Yêu cầu:** `COUNT` nói gì? FULL OUTER JOIN tìm gì?

**Đáp án G:** Hai counts đều **4** nhưng `E106` **ACCEPTED_NOT_PUBLISHED**, `E999` **FACT_WITHOUT_ACCEPTED**. Hai mismatch keys, phải **BLOCK** publication; không suy parity từ count.

### 25.8. Bài tập H — Currency và zero amount

Accepted facts gồm `E101=100000 VND`, `E102=200000 VND`, `E105=0 VND` và `E106=50000 VND`. E104 là `5000 USD` nhưng quarantined.

**Yêu cầu:** Tổng accepted VND và có nên cộng USD?

**Đáp án H:** Tổng accepted VND **350.000** minor units. `E105=0` không được xem là missing; E104 USD quarantined **không** được cộng, và hai currency không thể cộng trực tiếp khi không có FX contract.

### 25.9. Bài tập I — Thay reference snapshot khi đang xử lý

Pipeline lookup merchant theo `R1`, giữa transaction bảng reference được đổi thành `R2` và pipeline log `reference_version=latest`.

**Yêu cầu:** Lỗi gì? Hai hướng xử lý hợp lệ?

**Đáp án I:** **Không tái hiện được quyết định**; có thể lookup theo R1 nhưng audit lại trỏ R2. Hướng 1: pin immutable snapshot R1 và ghi đúng ID/row version. Hướng 2: nhận biết version change, **fail/retry toàn bộ evaluation** theo R2. Không dùng từ “latest” không xác định trong audit.

### 25.10. Bài tập J — Test oracle phụ thuộc code

Nhóm phát triển lấy output cũ của pipeline làm expected fixtures, rồi sau khi sửa code và output đổi, nhóm tự sửa expected thành output mới mà không xem yêu cầu.

**Yêu cầu:** Vấn đề là gì?

**Đáp án J:** Test chỉ xác nhận code khớp **chính nó**, có thể củng cố lỗi sai. Oracle cần dựa trên contract, source manifest, reference và ví dụ độc lập được domain owner xác minh. Khi yêu cầu thay đổi, cập nhật oracle với **lý do, version và review** chứ không phải chỉ để build xanh.

### 25.11. Bài tập K — Thiết kế bộ test tối thiểu

Bạn cần kiểm pipeline source→PostgreSQL→reference cho một dịch vụ đặt hàng. Hãy đề xuất ít nhất mười tình huống để chạy trước release.

**Đáp án K tham khảo:**

1. Happy path với event hợp lệ và exact amount.
2. Retry cùng event/hash nhưng không nhân fact.
3. Cùng event ID khác hash gây conflict.
4. Source thiếu một partition, manifest không đạt.
5. Manifest chưa final nhưng job đã chạy xong.
6. Source 429/timeout/backoff + retry.
7. Reference merchant thiếu.
8. Reference disabled và outside effective interval.
9. Hai reference rows overlap.
10. Exact boundary `valid_to`.
11. Transaction fail sau decision, không để partial commit.
12. Concurrent writers và unique constraint.
13. Accepted→fact missing/extra keys và amount mismatch.
14. Multiple currencies + zero amount + NULL khác nhau.
15. Reference snapshot đổi giữa lookup và commit.
16. Publisher retry/revision conflict.
17. Stale replay không ghi đè version mới.
18. Cross-tenant permissions và field-level security.

### 25.12. Bài tập L — Quyết định phát hành

Fixture B1 chạy đúng: 6 unique, 4 accepted và 2 quarantined có lý do. Dashboard Ops dùng chỉ những event accepted và hiển thị “dữ liệu tạm”; Finance cần đủ sáu events để lập settlement cuối kỳ.

**Yêu cầu:** Đưa ra hai quyết định và tối thiểu ba trường evidence cần lưu.

**Đáp án L:** Ops **có thể READY_WITH_LIMITATIONS** nếu được owner phê duyệt, projection không lẫn quarantine, có disclosure/expiry và deadline. Finance **NOT_READY** cho tới khi reference issues được xử lý, dữ liệu replay/đối soát đủ. Evidence cần `batch/source_snapshot_id`, `reference_snapshot_id`, `rule_version`, `accepted/quarantine keys/reasons`, `publication_version`, `owner/approval` và `evaluated_at`.

## 26. Sai lầm cần tránh

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| Test chỉ gọi validator, không gọi DB thật | Không phát hiện rollback/constraint lỗi | Integration DB thực cô lập |
| Chạy test trên production schema | Rủi ro dữ liệu thật | Disposable DB/test schema |
| Golden output sinh từ pipeline đang test | Có thể cùng sai | Oracle độc lập |
| Xem retry attempts là unique events | Nhân count/completeness | Identity+hash dedup |
| Dedup cùng ID không so payload | Giấu conflicting event | Payload integrity gate |
| Dùng `INNER JOIN` tham chiếu | Làm rơi bản ghi invalid | Đếm reference matches, quarantine |
| Chỉ kiểm FK existence | Không thấy disabled/expired SCD | Event-time effective lookup |
| Dùng reference “latest” | Replay kết quả khác | Pin snapshot/version |
| Chọn một SCD row bằng `LIMIT 1` | Che reference overlap | Cardinality check |
| `NULL` reference timeout thành missing | Sai nguyên nhân và điều tra | UNKNOWN_UNAVAILABLE |
| Commit offset trước storage transaction | Mất event khi crash | Commit durable rồi ACK |
| Dùng `ON CONFLICT DO NOTHING` cho mọi retry | Che payload/version conflict | Compare immutable identity |
| Bài test PASS ⇒ Finance READY | Bỏ qua quarantine/consumer risk | Test execution vs readiness |
| So accepted/fact counts | Che missing/extra key | FULL OUTER JOIN + value |
| Cộng nhiều currency chung | Tổng không có ý nghĩa | Group by currency/unit |
| `COALESCE(NULL,0)` vô điều kiện | Che missing dữ liệu | Nullability/domain contract |
| Không kiểm một event amount=0 hợp lệ | False positives | Business-specific zero rule |
| Không kiểm rollback sau exception | Partial write vẫn qua test | Query durable state after failure |
| Test dùng `NOW()` và shared DB | Flaky/khó tái lập | Fixed time, immutable fixture |
| Một suite chỉ có happy path | Không bắt retry/outage/SCD issues | Negative/failure injection |
| Không kiểm output/outbox | Fact đúng nhưng consumer sai | End-to-end publication evidence |
| Xóa audit khi replay | Không giải thích quyết định lịch sử | Append-only versioned attempts |
| Chỉ xem số tests PASS | Test chưa chạy không hiển thị | Expected test coverage, INFRA_ERROR |

## 27. Ghi nhớ

**Kiểm thử tích hợp với nguồn, nơi lưu và dữ liệu tham chiếu** kiểm xem các **hợp đồng giữa thành phần** có được giữ khi gặp retry, dữ liệu thiếu, mất kết nối, SCD hết hiệu lực, concurrency và rollback. Bắt đầu từ **source manifest/identity/hash**, pin **source, schema, rule và reference snapshot**, đo **0/1/n effective reference matches** theo event time, rồi đối soát **raw unique→accepted/quarantine→fact/outbox** theo **key và giá trị**, không chỉ theo count. Chạy PostgreSQL thật trong môi trường test cô lập, tạo fault injection và **kiểm trạng thái durable sau lỗi**, đồng thời dùng expected fixtures độc lập. Với B1, **8 attempts→6 unique→4 accepted+2 quarantined→4 facts, VND total 350.000** là *hành vi kiểm thử đúng*, nhưng chưa đủ để khẳng định toàn bộ lô đã sẵn sàng cho quyết toán. Khi test PASS, dữ liệu chỉ được sử dụng nếu **hard gates của consumer, bằng chứng phiên bản, quyền truy cập, tính kịp thời và khả năng replay/audit** cũng đạt.
