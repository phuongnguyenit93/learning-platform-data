# Synthetic test data

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Synthetic test data** (dữ liệu kiểm thử tổng hợp/giả lập) là gì; phân biệt với **dữ liệu production được sao chép, masking, pseudonymization, anonymization, de-identification, sampling, mock/stub và dữ liệu demo**.
- Xác định khi nào dùng dữ liệu **tự xây dựng từ quy tắc và kịch bản** và khi nào một bộ sinh dữ liệu **học từ dữ liệu thật** có nguy cơ tái tạo hoặc tiết lộ thông tin từ nguồn.
- Thiết kế dataset giả đáp ứng **schema, miền giá trị, quan hệ khóa, ràng buộc nghiệp vụ, phân bố, lịch sử sự kiện, thời gian, trạng thái và đa tenant** mà không cần đưa dữ liệu cá nhân thật sang môi trường dev/test.
- Phân loại và quản trị **nguồn tạo, seed, model generator, prompt, fixture, file, database, cache, log, CI artifact, backup và bên nhận** như một vòng đời dữ liệu có thể kiểm toán.
- Thiết kế chiến lược **deterministic seeds, fixed clocks, idempotent resets, stable test IDs, isolated namespaces và reproducible fixtures**, đồng thời biết khi nào cần randomness và fuzzing không cố định.
- Tạo ví dụ **Java/Spring Boot, JUnit, SQL, JSON, YAML, Mermaid và Testcontainers** minh họa factory/test builders, kiểm tra dữ liệu, tenant isolation và quyền truy cập bằng dữ liệu synthetic.
- Kiểm thử **normal paths, boundary values, nulls, duplicates, out-of-order events, rare conditions, errors, recovery, retention, encryption và access control**; không chỉ tạo những records đẹp để chạy demo.
- Đánh giá **fidelity, functional validity, statistical utility, bias, privacy leakage, membership/attribute inference và memorization**, nhất là khi dùng generative AI hoặc tabular synthesizer được fit trên dữ liệu production.
- Nhận diện những tình huống dữ liệu **giả theo nghĩa kỹ thuật nhưng lại nhạy cảm về ngữ cảnh**: token thật bị copy, ID khớp tài khoản thực, email được gửi ra ngoài, test webhook trỏ tới vendor production hoặc output AI ghi lại tài liệu nội bộ.
- Thiết kế chính sách **“synthetic-first” cho development/testing**, cơ chế ngoại lệ khi bắt buộc dùng production-derived data, quy trình test environment segmentation, data minimization, retention và cleanup.
- Xây dựng threat model, case study, ma trận kiểm thử, bài thực hành và checklist để chứng minh **có đủ giá trị kiểm thử mà không sao chép dữ liệu không cần thiết**.

## 1. Synthetic test data là gì?

**Synthetic test data** là dữ liệu được **tạo có chủ đích** để mô phỏng cấu trúc, quy tắc hoặc một số đặc tính cần kiểm thử của dữ liệu thực tế, thay vì trực tiếp dùng các bản ghi hoạt động từ production.

Ví dụ một hệ thống bán hàng có bảng `orders` với tenant, order ID, số tiền, trạng thái thanh toán và địa chỉ nhận. Bài test “không cho Tenant A truy cập đơn của Tenant B” không cần một người mua thật: có thể tạo **hai tenant giả, hai order giả và hai principal giả**, rồi kiểm thử quyền truy cập thực sự.

Dữ liệu giả hữu ích vì:

1. **Giảm rủi ro lộ thông tin:** Không phải chuyển phone, email, địa chỉ, lịch sử giao dịch thật sang laptop, CI, SaaS hoặc staging chỉ để kiểm thử.
2. **Chủ động tạo edge cases:** Có thể dựng đơn bị hủy, timestamp muộn, duplicate event, số tiền giới hạn, null hợp lệ, foreign-key failure và tenant bypass cases.
3. **Tính lặp lại:** Một seed/dataset version và clock cố định giúp chạy lại lỗi.
4. **Test độ tin cậy:** Có thể kiểm thử negative paths mà dữ liệu production hiếm khi có.
5. **Giảm phụ thuộc môi trường:** Test không phải truy cập database thật để có dữ liệu “đủ giống”.
6. **Hỗ trợ retention/minimization:** Vòng đời fixture/test DB có thể ngắn và được kiểm soát.

Tuy nhiên, **synthetic** là mô tả **cách tạo dữ liệu**, không phải chứng chỉ “không có dữ liệu cá nhân” trong mọi tình huống. Một synthetic generator có thể vô tình chứa PII nếu seed từ dữ liệu thật, học lại rare records, tái dùng khóa/token production hoặc sinh identifiers khớp người thật.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** và chương **Development và testing**, mục tiêu là thiết kế **vòng đời dữ liệu kiểm thử**: purpose đã duyệt, đầu vào tối thiểu, nhãn và nguồn gốc rõ, không tiếp cận raw production khi không cần, bảo vệ log/backup/CI, phân loại output và dọn dẹp bản sao.

> **Nguyên tắc:** **Synthetic-first** có nghĩa ưu tiên tạo dữ liệu kiểm thử từ **quy tắc, schema và kịch bản đã được duyệt**, không lấy production rồi gọi là “giả” chỉ vì đã che tên. Chất lượng kiểm thử phải được chứng minh bằng **invariants, coverage và kết quả test**, còn an toàn quyền riêng tư phải được đánh giá độc lập.

### 1.1. Ví dụ: dữ liệu giả theo purpose

Test case: “Shipment giao đúng hạn của Tenant A xuất hiện trong KPI tuần, shipment của Tenant B không được trả về cho A”.

| Field | Giá trị synthetic | Ý nghĩa |
|---|---|---|
| `tenant_ref` | `TENANT-TEST-A` | Scope giả, không trùng tenant production |
| `shipment_ref` | `SHIP-TEST-A-0001` | Business key cho dedup |
| `order_ref` | `ORDER-TEST-A-0001` | Quan hệ order–shipment |
| `delivery_status` | `DELIVERED` | Trạng thái hợp lệ |
| `promised_at` | `2026-11-30T09:00:00Z` | Mốc so sánh |
| `delivered_at` | `2026-11-30T08:30:00Z` | Giao đúng hạn |
| `region_group` | `REGION-TEST-LARGE` | Nhóm khu vực giả |
| `synthetic_marker` | `SYNTHETIC_ONLY_V1` | Nhận diện test-only data |

Không cần số điện thoại, tên người nhận, địa chỉ nhà hoặc số thẻ. Ngay cả các trường synthetic cũng nên được lưu trong **test-only namespace**, để không bị ứng dụng nhầm là production transaction.

### 1.2. Đừng chỉ hỏi dữ liệu có “trông thật” không

Một dataset đẹp mắt nhưng không có duplicate, missing values, stale records hay permission errors sẽ tạo **false confidence**. Mục tiêu chính là đáp ứng **những đặc tính mà hệ thống phải xử lý** và các rủi ro cần test, không phải tái tạo mọi chi tiết đời sống của khách.

### 1.3. Synthetic data không thay toàn bộ thử nghiệm production

Có những hành vi phụ thuộc hạ tầng thật: connection pools, throughput, storage encryption, provider endpoints, actual IAM, latency hoặc load. Synthetic data có thể dùng để kiểm thử chúng **trong môi trường thật/sandbox phù hợp**, nhưng không thay nhu cầu kiểm tra configuration và runtime behavior ở phạm vi được phép.

### 1.4. Dữ liệu được tạo bởi AI không tự là an toàn

Một LLM có thể sinh các bản ghi trông giả nhưng lại lặp thông tin có trong prompt/training hoặc chứa định danh thực một cách tình cờ. Phải kiểm soát **prompt đầu vào, output validation, markers, recipients và leakage tests**; không lấy việc “AI tạo ra” làm bằng chứng dữ liệu không có yếu tố nhận diện.

## 2. Phân biệt synthetic, masked, anonymized và production-derived

| Loại dữ liệu | Tạo thế nào? | Mức độ liên hệ với nguồn thật | Rủi ro đặc trưng |
|---|---|---|---|
| **Handcrafted synthetic** | Người viết/test builder tạo giả theo rule | Không cần source records thật | Dễ thiếu edge cases, dữ liệu quá đơn giản |
| **Rule-based synthetic** | Generator sinh theo schema/rules | Có thể chỉ dựa đặc tả nghiệp vụ | Rule sai, không phản ánh phân bố |
| **Model-generated synthetic** | Model học phân bố từ tập huấn luyện | Có thể phụ thuộc mạnh vào training data | Memorization, membership/attribute leakage |
| **Production sample** | Lấy một phần records thật | Liên hệ trực tiếp | Vẫn là production data, dù mẫu nhỏ |
| **Masked production copy** | Thay một số fields của records thật | Relationships và nhiều giá trị còn thật | Re-identification/auxiliary joins |
| **Pseudonymized production** | Dùng token thay identifiers | Có thể liên kết lại qua key/map | Bảng ánh xạ, stable IDs, linkability |
| **Anonymized dataset** | Áp kỹ thuật nhằm loại khả năng nhận diện theo context | Cần đánh giá ngữ cảnh và rủi ro | Tái nhận diện nếu phương pháp/assumptions sai |
| **Mock response** | Giá trị tĩnh trả bởi mock/stub | Có thể synthetic hoặc copy từ prod | Mocks che lỗi integration, payload có thể thật |
| **Fixture** | Bộ dữ liệu chuẩn bị sẵn cho test | Có thể synthetic hoặc production-derived | Tên “fixture” không nói lên provenance |
| **Seed data** | Dữ liệu khởi tạo DB/test env | Có thể synthetic hoặc thật | Một seed file có thể rò theo CI/repo |
| **Aggregated data** | Tính thống kê từ nhiều records | Có thể phát sinh từ dữ liệu thật | Small cells/differencing, không tự anonymous |

### 2.1. “Faker” chỉ là công cụ, không phải chứng nhận

Các thư viện faker tạo tên/địa chỉ/email theo pattern có thể giúp phát sinh test values, nhưng:

- Một tên trùng tên người thật là có thể xảy ra.
- Một email tại domain vận hành thật có thể gửi trúng mailbox.
- Một số điện thoại hợp format có thể đang được cấp cho người thật.
- Faker không tự bảo vệ khi source input đã chứa production PII.
- Faker không bảo đảm correctness của domain constraints hoặc tenant permissions.

Ưu tiên **reserved test namespaces**, email domain dành cho tài liệu/kiểm thử như `example.test`, các channel sandbox, external dispatch disabled và explicit markers thay vì trông chờ dữ liệu “rất khó trùng”.

### 2.2. Masking production không biến toàn bộ dataset thành synthetic

Một bảng giữ nguyên amount, time, address area, order history, source IDs, chỉ thay `name` thành “Test User” vẫn là **production-derived**. Kết hợp các trường còn lại có thể tái nhận diện, và raw source có thể đã được copy vào pipeline. Nếu buộc dùng dạng này, phải có **approved exception, minimization, masking review, access/retention/deletion** chứ không dán nhãn `SYNTHETIC_PUBLIC`.

### 2.3. Anonymization là kết luận theo threat model, không theo tên file

Đặt tên `customers_anonymized.csv` không chứng minh dataset thực sự không nhận diện được. Cần kiểm tra direct/quasi identifiers, uniqueness, auxiliary information, temporal linkage, small groups và technical/legal context. Trong nhiều trường hợp **không cần dùng nguồn thật** nên chọn generation từ schema trước.

### 2.4. Pseudonymization vẫn có mapping

Nếu tất cả `customer_id` được thay bằng stable hash, người cùng customer vẫn có thể được nối qua datasets. Nếu salt/key bị lộ hoặc giá trị đầu vào có thể đoán, rủi ro tăng. Hãy đánh giá **token vault/mapping, key custody và retention** nếu thực sự cần dạng này.

### 2.5. “Synthetic statistics” và “synthetic records” là hai bài toán

Báo cáo chỉ cần histogram/weekly count có thể dùng **aggregate synthetic**; integration test cần transactions có foreign keys; ML experiment có thể cần feature distributions. Không chọn mô hình sinh record phức tạp để giải quyết test chỉ cần 3 fixtures.

## 3. Bắt đầu bằng mục đích kiểm thử và data minimization

Trước khi tạo dataset hãy xác định:

1. **Test purpose:** Unit, integration, API contract, security negative, migration, performance, AI, visual demo hay DR?
2. **System behavior:** Kiểm tra điều kiện/quan hệ/trạng thái gì?
3. **Minimum shape:** Cần bao nhiêu loại entity/fields/relationships?
4. **Population:** Cần một record, một cặp tenant, phân bố 1 triệu records hay tập edge-case nhỏ?
5. **Identity and uniqueness:** ID riêng test, không trùng/khớp production?
6. **Target:** Local/CI/staging/cloud vendor/AI endpoint nào nhận dữ liệu?
7. **State lifecycle:** Reset, seeding, TTL, cleanup, test failure, backups?
8. **Evidence:** Sẽ chứng minh correctness/coverage và privacy bằng cách nào?

### 3.1. Data necessity matrix

Use case: test KPI giao hàng theo tuần và row-level security đa tenant.

| Field nguồn có thể có | Cần cho test? | Cách dùng |
|---|---|---|
| `tenant_ref` | Có | Dùng `TENANT-TEST-A/B`, không reuse production |
| `order_ref` | Có | Opaque fake order IDs |
| `shipment_ref` | Có | Dùng để dedup và referential integrity |
| `promised_at` | Có | Fixed clock/time-zone test |
| `delivered_at` | Có | Before/after/boundary cases |
| `delivery_status` | Có | State transitions |
| `region_group` | Có cho KPI | Fictional approved grouping |
| `customer_name` | Không | Không sinh/copy nếu test không cần |
| `contact_phone` | Không | Không sinh/copy |
| `full_address` | Không | Không sinh/copy |
| `payment_card` | Không | Không sinh/copy |
| `driver_note` | Không | Không đưa free-text |
| `event_version` | Có | Test duplicate/replay/out-of-order |
| `synthetic_marker` | Có | Detect accidental routing; **không** dựa duy nhất vào marker cho policy |

Mục tiêu là **tối giản cả dữ liệu giả**, vì fixture lớn nhiều trường làm schema drift, tăng chi phí test và khiến team quen với việc đưa toàn bộ raw entity vào mọi môi trường.

### 3.2. Đường kiểm thử chức năng khác đường kiểm thử bảo mật

Để test tính phí giao hàng, có thể cần amount/currency/discount rules; để test tenant isolation, chỉ cần 2 tenants và một số object refs; để test retention có thể cần file timestamps và hold flags. **Không cần một siêu dataset full CRM** cho mọi test.

### 3.3. Khi dùng dữ liệu rộng hơn, phải có lý do

Performance test 1 triệu rows có thể hợp lý nếu cần chứng minh query/index/memory behavior, nhưng vẫn không cần email/phone thật. Tạo high-volume data **từ rule-based generator**, chỉ tăng cardinality/columns cần cho workload; tránh gửi bản copy production ra staging.

### 3.4. Không dùng tên thật của khách làm ví dụ tùy tiện

Tên người công khai hoặc tên “có vẻ giả” có thể gây nhầm rằng record thật. Khi cần field name, dùng `TEST_USER_A` hoặc các giá trị rõ là test, trừ khi đang kiểm thử Unicode/internationalization bằng một bộ tên synthetic đã được review.

### 3.5. Không tạo số điện thoại có thể gửi SMS thật

Một phone string trông hợp lệ có thể vô tình là thuê bao thật. Với test validation format, dùng môi trường **mock/sandbox**, số đặc biệt được provider dành cho test nếu có bằng chứng, hoặc values không được dùng ở outbound connector. Không khẳng định mọi đầu số giả là reserved trong mọi quốc gia.

## 4. Mô hình vòng đời Synthetic test data

```mermaid
flowchart TD
    A[Test objective / data contract] --> B[Select synthetic method]
    B --> C[Create schema/rules/fixtures]
    C --> D[Validate invariants and provenance]
    D --> E[Seed isolated test environment]
    E --> F[Run functional/security/quality tests]
    F --> G[Test logs/artifacts/reporting]
    G --> H[Reset/expire/delete copies]
    H --> I[Verify cleanup and coverage]
    J[Allowed inputs / classification registry] --> B
    K[CI, sandbox, SaaS and AI boundaries] -.-> E
    L[Metadata audit / owner / policy version] -.-> D
    L -.-> I
```

### 4.1. Phân biệt nguồn quy tắc và nguồn bản ghi

Một generator có thể dùng **schema và business rules** được viết thủ công: “giá trị total phải ≥ 0”, “order có tenant”, “shipment phải thuộc order”. Đây khác với dùng **bản ghi khách hàng thật** để làm seed. Data provenance phải chỉ ra generator đã nhận những inputs nào, không chỉ tên output.

### 4.2. Synthetic assets cũng cần identity và owner

Một fixture JSON trong Git repo, seed SQL trong CI, test DB snapshot và synthetic object file là các **assets**. Có thể có nhãn `TEST_ONLY_SYNTHETIC_VERIFIED` theo chính sách nội bộ, nhưng labels phải dựa provenance/validation. Trong cùng thư mục fixture không để lẫn production-derived data rồi đặt nhãn cho cả folder.

### 4.3. CI artifacts là bản sao

Lỗi test có thể in object dump, full API response, HTML report, screenshot hoặc database snapshot. Khi dữ liệu thật lọt vào test, logs có thể tạo thêm copies rất khó thu hồi. Do đó **test pipelines phải được thiết kế an toàn ngay cả khi input phân loại sai**: redact logs, limit artifact capture, secrets scanning và retention.

### 4.4. Cleanup không chỉ xóa hàng ở test DB

Ngoài DB còn có:
- Docker volumes/container layers.
- Object storage buckets.
- Broker topics/DLQ.
- Search indexes/feature stores.
- CI caches and build artifacts.
- Screenshots/snapshot tests.
- SaaS sandbox tenants.
- Test webhook queues.
- Logs/traces/metrics and backups.
- Local developer downloads/notebooks.

Không ghi “test data đã xóa” khi chỉ truncate một bảng.

## 5. Phân loại dữ liệu kiểm thử và tính đáng tin của provenance

### 5.1. Các trạng thái gợi ý

| Trạng thái | Có thể dùng để làm gì? | Lưu ý |
|---|---|---|
| `SYNTHETIC_RULE_BASED_VERIFIED` | Fixtures từ rules độc lập, trong scope kiểm thử | Vẫn có thể chứa token thật do lỗi pipeline |
| `SYNTHETIC_HANDCRAFTED_VERIFIED` | Unit/contract/security tests | Cần check không copy từ prod |
| `SYNTHETIC_MODEL_GENERATED_REVIEWED` | Phân bố/ML tests | Cần privacy leakage assessment |
| `PRODUCTION_DERIVED_RESTRICTED` | Test ngoại lệ được duyệt | Không hạ nhãn chỉ vì masking |
| `MASKED_PRODUCTION_PENDING_REVIEW` | Không phát hành/nhân rộng cho tới khi review | Quasi identifiers vẫn có |
| `UNKNOWN_PROVENANCE` | Quarantine/review | Không coi anonymous |
| `TEST_FIXTURE_WITH_LIVE_CREDENTIAL` | Security incident/secrets response | Không cho commit/share |
| `EXTERNAL_SYNTHETIC_DATASET` | Dataset vendor/open source | Kiểm tra license, content, provenance |
| `DEPRECATED_FIXTURE` | Không tạo test mới từ đó | Xem existing copies/cleanup |

Đây là **taxonomy minh họa**, không phải chuẩn nhãn bắt buộc. Quan trọng là **không fail-open** khi nguồn gốc chưa xác định.

### 5.2. Ví dụ manifest

```yaml
fixture_ref: DELIVERY_KPI_SYNTHETIC_V3
generation_method: RULE_BASED
provenance:
  production_records_used: false
  production_identifiers_used: false
  learned_generator_from_production: false
  approved_schema_ref: delivery_events_v3
  rules_ref: delivery_business_constraints_v2
purpose_refs:
  - tenant_isolation_integration_test
  - weekly_kpi_boundary_test
classification_ref: TEST_ONLY_SYNTHETIC_VERIFIED
scope:
  tenants: [TENANT-TEST-A, TENANT-TEST-B]
  records: 48
  external_dispatch_enabled: false
  endpoints: test_only
determinism:
  seed_ref: stable_nonsecret_seed_v3
  clock_ref: frozen_business_clock_v1
validation:
  schema: PASS_FOR_LISTED_FIXTURE
  relationships: PASS_FOR_LISTED_FIXTURE
  pii_secrets_scan: PASS_FOR_CONFIGURED_RULES
  leakage_scope: not_applicable_to_rule_only_source
owner_ref: qa_data_platform
retention_policy_ref: ephemeral_test_fixture
status: illustrative_only
```

**Lưu ý:** Các giá trị `PASS` là ví dụ về định dạng manifest, **không chứng minh đã chạy test**. Với dữ liệu rule-based không dùng training production, không cần áp bài toán memorization training như model-fitted data, nhưng vẫn phải scan **credentials, endpoints, accidental real identifiers**.

### 5.3. Generator từ nguồn thật là một data processing activity

Nếu dùng production dataset để fit GAN/VAE/LLM/tabular synthesizer, ngay việc **đưa source vào training** có thể là xử lý/chia sẻ dữ liệu cần purpose, access, retention và legal review. Synthetic output có thể chứa information leakage. Không thể “hợp thức hóa” việc copy raw production tới SaaS chỉ vì model được yêu cầu tạo synthetic output.

### 5.4. Classify theo nội dung, không theo tên công cụ

Một repository có folder `synthetic` nhưng chứa production SQL dump vẫn phải được xử lý như production-derived sensitive data. Ngược lại một JSON fixture với markers test có thể được dùng rộng hơn **sau khi** validation và policy approval phù hợp.

### 5.5. Quản lý source, generator model và output riêng

Ba assets có vòng đời khác:
- **Training/source dataset:** Có thể chứa PII và hạn chế rất nghiêm.
- **Generator/model artifact:** Có thể ghi nhớ và tạo lại thông tin training; không mặc định public.
- **Synthetic output:** Cần privacy/utility validation theo cách tạo, audience và use case.

Không xóa source và tuyên bố generator chắc chắn không còn thông tin về source.

## 6. Threat model cho Synthetic test data

### 6.1. Các trust boundaries

```mermaid
flowchart LR
  A[Approved schema and test rules] --> B[Generator in controlled environment]
  C[(Production source: restricted)] -->|Exception only| D[Reviewed derived-data process]
  D --> B
  B --> E[Provenance and safety validation]
  E --> F[(Synthetic fixture registry)]
  F --> G[Local development]
  F --> H[CI/test containers]
  F --> I[Staging/sandbox]
  G --> J[Logs, caches, snapshots]
  H --> J
  I --> K[Vendor / SaaS sandbox]
  I --> L[AI test endpoint]
  M[Policy, owner, retention and cleanup] -.-> E
  M -.-> J
  M -.-> K
  M -.-> L
```

### 6.2. Các rủi ro thường xuất hiện

- Seed file được copy từ customer table, chỉ đổi vài tên.
- Faker sinh email đúng domain công ty thật hoặc số điện thoại có người nhận.
- Test request gửi email/SMS/push ra provider production.
- Fixture tái dùng production API key, OAuth token hoặc signed URL.
- Multi-tenant identifiers bị trùng với production.
- Test tool tạo order thật hoặc charge thật qua external API.
- LLM generation prompt có raw source data.
- Generator được fit trên production và memorize rare rows.
- Synthetic output có small population và uniqueness làm re-identification.
- Cloud sandbox có quyền đọc production buckets hoặc KMS.
- Seed script chạy nhầm môi trường production.
- DB migrations/cleanup truncate nhầm shared resource.
- Test failure in nguyên DTO chứa secrets.
- Developer copy fixture/source dump lên repo, chat, ticket hoặc notebook.
- CI artifacts/backup giữ data sau hết purpose.
- Dataset quá “sạch”, bỏ qua error paths và tạo false confidence.

### 6.3. Threats do hệ thống chứ không chỉ do kẻ xấu

Một test có thể vô tình gửi invoice giả vào mailbox thực; provider có thể xử lý/thu phí; notification có thể đến khách, gây nhầm lẫn. Không nhất thiết là tấn công nhưng vẫn là **data processing and operational incident**. Thiết kế cần prevent outbound real-world actions bằng isolation, sandbox credentials, fake transport và destination allowlists.

### 6.4. Attacker/actor trong mô hình

| Actor | Khả năng | Rủi ro |
|---|---|---|
| Dev/test engineer | Seed, xem fixtures, chạy scripts | Copy nhầm source/commit files |
| CI runner | Access secrets, execute tests, artifacts | Leak credentials/logs |
| QA SaaS vendor | Receive test payload/data | Unauthorized onward processing |
| ML generator operator | Fit data/model, export outputs | Memorization/purpose drift |
| App/test service identity | Call DB/notifications | Production action do config sai |
| Compromised dependency | Observe payload/build env | Exfil/outbound requests |
| Workspace collaborator | Clone repo/view logs | Unintended data sharing |
| Incident responder | Download evidence | New copies in ticket/local folder |
| Synthetic consumer | BI/AI/client | Infer from rare training records |

### 6.5. Threat model có mục tiêu đo được

Không chỉ ghi “dùng fake data”. Cần các bằng chứng:
- Fixture provenance không lấy production records.
- No real credentials/hostnames/recipients.
- Test workloads không có production IAM/network access ngoài quyền được duyệt.
- Output schema/relationships/edge cases đạt.
- Logs/CI artifacts không chứa synthetic secret markers hoặc raw source.
- Generator from real data (nếu có) đã qua leakage evaluation.
- Cleanup, TTL và copy inventory được xác nhận theo scope.

## 7. Tạo dataset từ schema, invariants và state machines

### 7.1. Schema đúng là điều kiện cần

Test data phải phù hợp:
- Kiểu dữ liệu: numeric, text, UUID, timestamp, enums.
- Required/nullable/unique constraints.
- Min/max lengths, currency precision.
- Foreign keys và index/selectivity effects.
- Allowed state transitions.
- Time invariants và timezone.
- Tenant/owner scope.
- Classification tags và lifecycle state.

Nếu database reject fixture ngay do sai schema, test không tới được business behavior cần kiểm tra.

### 7.2. Invariants nghiệp vụ

Ví dụ hệ đơn hàng:

```text
INVARIANT-01: order.tenant_ref == customer.tenant_ref.
INVARIANT-02: shipment.order_ref refers to an existing order.
INVARIANT-03: order.total >= 0 for ordinary order flow.
INVARIANT-04: delivered_at exists iff a valid delivered event exists.
INVARIANT-05: cancelled order cannot be shipped without domain correction.
INVARIANT-06: payment.currency is an approved ISO-like code in test config.
INVARIANT-07: idempotency key prevents duplicate charge when retried.
INVARIANT-08: exported KPI contains no customer_contact fields.
INVARIANT-09: test ID namespace cannot coincide with production IDs.
INVARIANT-10: tenant A cannot read rows belonging to tenant B.
```

`INVARIANT-03` có thể có **ngoại lệ hợp lệ** (refund, adjustment) nên không nên biến mọi rule mô phỏng thành DB CHECK khi domain thực cho phép giá trị âm. Dữ liệu synthetic phải phản ánh **rule được xác nhận**, không tùy tiện.

### 7.3. State machine thay vì status ngẫu nhiên

Một order có thể qua `CREATED → CONFIRMED → PAID → SHIPPED → DELIVERED`; cancellation/returns có rules riêng. Sinh status ngẫu nhiên độc lập với event times có thể tạo dataset không có ý nghĩa. Hãy sinh **chuỗi transitions có chủ đích**; tách invalid sequence fixtures để test rejection.

### 7.4. Relational graph

```mermaid
erDiagram
    TEST_TENANT ||--o{ TEST_CUSTOMER : owns
    TEST_TENANT ||--o{ TEST_ORDER : owns
    TEST_CUSTOMER ||--o{ TEST_ORDER : places
    TEST_ORDER ||--o{ TEST_ORDER_ITEM : contains
    TEST_ORDER ||--o{ TEST_SHIPMENT : ships
    TEST_SHIPMENT ||--o{ TEST_DELIVERY_EVENT : emits
    TEST_ORDER ||--o{ TEST_PAYMENT_ATTEMPT : has
```

Quan hệ chỉ minh họa. Generator cần tạo **parent trước child**, preserve keys, giữ tenant scopes và kiểm tra orphan records; khi test invalid foreign key cần fixture riêng, không pha vào happy-path seed.

### 7.5. Dữ liệu theo thời gian

Test:
- Sự kiện ở 23:59/00:01, đầu/cuối ngày/tháng/tuần.
- Timezone UTC và local business zone.
- DST ở vùng có DST.
- Event time khác ingestion time.
- Late/out-of-order/duplicate events.
- Correction/retraction.
- Expired token, deletion retention deadline.
- Clock skew/rounding.

Dùng **fixed clock và explicit timezone** để test ổn định, không phụ thuộc ngày chạy CI.

### 7.6. Một số trường không cần “giống người thật”

Trong test parser email, reserved domain có thể là đủ; test OTP routing không cần điện thoại thật; test object storage permissions chỉ cần opaque synthetic IDs. **Không tạo realistic personal profiles** chỉ để tăng vẻ sinh động của fixture.

## 8. Thiết kế data contract cho fixture

### 8.1. Contract mẫu

```yaml
fixture_product_ref: SHIPPING_SECURITY_TEST_V4
owner_ref: qa_security_platform
purpose_refs:
  - spring_boot_integration
  - row_level_tenant_isolation
  - kpi_dedup_and_export
schema_ref: shipping_schema_v4
classification_ref: SYNTHETIC_RULE_BASED_VERIFIED
allowed_entities:
  - test_tenant
  - test_order
  - test_shipment
  - test_delivery_event
required_scenarios:
  - on_time_delivery
  - late_delivery
  - duplicate_delivery_event
  - cancelled_before_shipment
  - cross_tenant_access_denied
  - missing_optional_value
generation:
  method: deterministic_rule_factory
  seed: 20261130
  fixed_clock_utc: 2026-11-30T00:00:00Z
  source_production_records: none
  source_production_identifiers: none
  tenant_prefix: TENANT-TEST
delivery:
  external_dispatch: disabled
  real_payment_processing: disabled
  provider_mode: sandbox_or_mock
validation:
  reject_unexpected_fields: true
  check_foreign_keys: true
  scan_real_secrets: true
lifecycle:
  storage: isolated_test_database
  reset_strategy: recreate_schema_or_transactional_cleanup
  retention_ref: ephemeral_test_data
status: illustrative_only
```

Config này mô tả **kỳ vọng**. Không tự tạo kiểm soát IAM/secret scan/validation chỉ vì YAML có field `scan_real_secrets: true`.

### 8.2. Contract là giao diện giữa developer và QA

Khi thêm field mới ở production schema, không tự lấy một sample record từ production rồi paste vào fixture. Hãy:
1. Đánh giá ý nghĩa/nhãn field.
2. Cập nhật rule synthetic tương ứng.
3. Chọn fixtures có hoặc không field tùy test.
4. Validate backward compatibility/unknown field behavior.
5. Không mở rộng data sharing/retention ngoài mục đích.

### 8.3. Sinh dữ liệu có ràng buộc được kiểm chứng

Một record theo JSON Schema hoặc database constraints có thể đúng hình thức nhưng vẫn sai nghiệp vụ. Cần cả:
- **Syntactic validation**: type/required/format.
- **Relational validation**: FK/uniqueness/tenant.
- **Semantic validation**: trạng thái, tiền, thời gian, eligibility.
- **Security validation**: data origin, secrets, outbound recipients.
- **Fitness validation**: case đủ để exercise code path.

### 8.4. Dataset version và migration

Một migration schema mới có thể phá fixture cũ. Pin fixture version với app/schema version và cho test migration có fixtures **pre-migration synthetic**. Không dùng raw production backup chỉ vì migration khó tái tạo.

## 9. Coverage: happy paths, edge cases và negative paths

### 9.1. Ma trận theo nhóm

| Nhóm | Ví dụ | Lỗi muốn phát hiện |
|---|---|---|
| Typical | Order 1 item, delivered on time | Logic chuẩn |
| Boundary | Amount 0, max allowed, empty list | Off-by-one/range |
| Null/optional | Missing optional note | NPE/validation |
| Invalid type | Wrong enum, oversized text | Reject unsafe input |
| Unicode | Dấu tiếng Việt, emoji, combining marks | Encoding/truncation |
| Time | Day/week boundary, DST, leap day | Bucketing/time math |
| Duplicate | Same event ID twice | Idempotency |
| Out-of-order | Event version 4 before 3 | State monotonicity |
| Retry/timeout | Response lost after successful write | Duplicate side effects |
| Concurrent | Multiple orders updated in parallel | Race conditions |
| Cross-tenant | Tenant A requests B record | Authorization |
| Wrong-purpose export | Analyst asks for raw contacts | Release gate |
| Stale/deleted | Restore older snapshot | Deletion replay |
| Encrypted export | Wrong KMS grant | Access denial |
| Error/logging | Fake secret marker in error DTO | No sensitive log |
| External sandbox | Notification provider test endpoint | No real dispatch |
| Statistical | Rare cohort, skewed distribution | Bias/inference/algorithm behavior |
| Scale | 10⁵+ synthetic events | Performance/memory behavior |
| Schema drift | Unknown personal field | Allowlist rejection |
| File format | CSV special chars/formulas | Serialization security |

### 9.2. Phân biệt “hợp lệ hiếm” và “không hợp lệ”

Một amount bằng 0 có thể hợp lệ (free order); amount âm có thể hợp lệ cho refund nhưng không phải ordinary order; null optional khác missing required field. Fixture cần ghi rõ **expected result/validation error**, tránh trộn invalid dữ liệu vào seed bình thường.

### 9.3. Mỗi edge case phải có oracle

Tạo event duplicate không có ích nếu test không assert số đơn chỉ tăng một lần. Tạo hai tenants không có ích nếu test không assert unauthorized response. Cần **Given–When–Then** và expected states, không chỉ đếm số fixture.

### 9.4. Combinatorial testing tránh nổ số trường hợp

Nếu 10 flags mỗi flag 2 giá trị, full combination có 1.024 cases; nếu nhiều hơn, factorial growth rất nhanh. Có thể dùng **pairwise/combinatorial sampling** cho một số interactions và thêm high-risk combinations bắt buộc, nhưng không coi pairwise bao phủ mọi security state.

### 9.5. Độ phân bố cần thiết theo tầng test

- Unit tests: vài records dễ hiểu, deterministic.
- Integration: quan hệ DB/event đủ phức tạp.
- Contract tests: schema và error paths.
- Security tests: negative/cross-tenant/credentials.
- Load tests: scale/cardinality/skew theo workload.
- ML tests: distributional properties, rare groups và bias.
- DR tests: restore deleted/revoked synthetic records.

Một generator duy nhất không bắt buộc đáp ứng tất cả nhu cầu; tách **fixture profiles** theo mục đích.

## 10. Cách tạo synthetic data: chọn từ đơn giản tới phức tạp

### 10.1. Handcrafted fixtures

Ví dụ 5 shipments có một duplicate và một late event, viết rõ trong test. Ưu điểm là **dễ đọc/dễ debug**, ít dependency, phù hợp unit/negative tests. Nhược điểm là thiếu độ phủ nếu không bổ sung.

### 10.2. Rule-based generators

Generator sinh values theo schema, constraints, distributions đã định, có thể scale hàng trăm nghìn records. Tốt cho integration/performance khi **không cần production source**. Rủi ro là giả định phân bố hoặc trạng thái sai.

### 10.3. Faker-style generators

Hữu ích để sinh strings/addresses/names có dạng, nhưng phải dùng **test-only domains, no real dispatch, provenance và validator**. Không coi khả năng “trông thật” là bằng chứng các values không trùng người thật.

### 10.4. Property-based generation

Framework tạo nhiều inputs theo constraints và shrink failed case về ví dụ nhỏ. Hữu ích cho business invariants, parsers, serialization, filtering và authorization. Không thay rule-based fixture cho exact expected SQL rows nếu cần deterministic external state.

### 10.5. Statistical/tabular synthesizers

Một synthesizer có thể học phân bố/quan hệ từ dữ liệu thật hoặc dữ liệu giả tham chiếu. Nếu học từ production, phải kiểm tra **nguồn training, purpose/permission, model privacy, memorization, exact copies, rare rows, membership/attribute inference, utility/bias**. Không gắn nhãn anonymous sau khi “fit and sample” mặc định.

### 10.6. LLM-generated fixtures

Có thể yêu cầu LLM tạo **trường hợp bất thường từ schema và rules không chứa production data**, sau đó validate output. Không gửi raw production records, secrets hoặc endpoint credentials trong prompt. Đừng tin model tự tạo JSON đúng schema hoặc tự tránh PII mà không kiểm tra.

### 10.7. Hybrid strategy

Ví dụ:
- Handcrafted 20 canonical test cases.
- Rule-based scale/relationship generator.
- Property-based fuzzing cho parsers/authorization predicates.
- Synthetic-only stress payloads.
- Statistical data với explicit utility/privacy review khi cần ML.

**Cách đơn giản nhất đạt mục tiêu** thường dễ kiểm soát hơn một generative model phức tạp đòi training data nhạy cảm.

## 11. Deterministic seed, clock và khả năng tái lập

### 11.1. Seed chỉ là đầu vào của phép sinh, không phải bí mật

Một generator dựa `seed = 20261130` có thể tạo cùng chuỗi random trong cùng phiên bản thư viện/thuật toán. Điều này hữu ích để tái hiện lỗi, nhưng không dùng pseudo-random deterministic seed để tạo **secrets, production tokens, signing keys hoặc mật khẩu thật**.

```text
test_fixture_identity =
  (fixture_contract_version,
   generator_version,
   deterministic_seed,
   fixed_clock,
   scenario_ref,
   tenant_namespace)
```

Khi test fail, ghi **seed và scenario ref** an toàn (không dump toàn bộ raw records). Nếu sử dụng property-based testing, lưu seed/counterexample theo chính sách fixture.

### 11.2. Seed chưa bảo đảm ổn định mọi phiên bản

Cùng seed nhưng khác:
- Thuật toán PRNG.
- Thư viện/locale/version.
- Số lần gọi random trong generator.
- Thứ tự duyệt collection.
- Thread scheduling.
- Timezone/clock hoặc dependency response.

Kết quả có thể khác. Pin generator version, deterministic iteration order hoặc **golden fixtures** cho các tests cần output chính xác.

### 11.3. Fixed clock

Tránh `Instant.now()` trong mỗi bước tạo fixture vì CI chạy ở các thời điểm khác nhau. Đưa `java.time.Clock` vào service/factory để có thể test “một ngày trước hạn” và “đúng mốc hết hạn” bằng thời gian cố định.

```java
// Java 17+; fixed clock for deterministic test scenarios.
Clock frozenClock = Clock.fixed(
    Instant.parse("2026-11-30T00:00:00Z"),
    ZoneId.of("UTC")
);
Instant now = frozenClock.instant();
Instant expiredAt = now.minusSeconds(1);
Instant notYetExpiredAt = now.plusSeconds(1);
```

Một test timezone cần truyền `ZoneId` rõ ràng; không dựa vào timezone của máy CI hoặc hệ điều hành developer.

### 11.4. Opaque test identifiers

Dùng tiền tố như `TENANT-TEST-A`, `ORDER-TEST-0001`, `CUSTOMER-TEST-0001` và tách database/namespace khỏi production. Nếu hệ thống chỉ chấp nhận UUID, sinh UUID thuộc **test context** nhưng vẫn phải dùng account/network separation; UUID random không tự cho phép phân biệt production vs test nếu thiếu provenance.

### 11.5. Determinism và fuzzing có thể cùng tồn tại

- Canonical regression: fixed seed.
- Property-based random test: seed có thể thay giữa runs, **báo seed khi fail**.
- Chaos/performance: randomness có kiểm soát, ghi workload profile/version.
- Security negative tests: seed cố định cho known bypass attempts, thêm fuzzing mở rộng theo threat model.

Không dùng `new Random()` không ghi seed rồi không thể tái hiện một lỗi production-like.

### 11.6. Số liệu aggregate test

Khi test weekly KPI, không chỉ assert snapshot file có 10 rows; assert **đúng numerator/denominator**, không double-count duplicates, timezone đúng và Tenant B không lọt vào A. Một seed reproducible cho phép test kết quả chính xác, nhưng kết quả phải được định nghĩa từ nghiệp vụ, không tự chấp nhận mọi output của generator.

## 12. Java: test data factory rule-based

Ví dụ dưới đây minh họa **Java 17+**, không cần dùng production database hoặc PII. Khi đưa vào dự án thật, đặt các types/imports trong package test, dùng business domain models thực và cập nhật constraints đã duyệt.

### 12.1. Models và factory có kiểm soát

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record TestShipment(
    String tenantRef,
    String shipmentRef,
    String orderRef,
    String regionGroup,
    Instant promisedAt,
    Instant deliveredAt,
    String status,
    int eventVersion
) {}

final class ShipmentFixtureFactory {
    private final Clock clock;

    ShipmentFixtureFactory(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    TestShipment deliveredOnTime(String tenant, int seq) {
        Instant base = clock.instant();
        return new TestShipment(
            testTenant(tenant),
            "SHIP-TEST-" + tenant + "-" + seq,
            "ORDER-TEST-" + tenant + "-" + seq,
            "REGION-TEST-LARGE",
            base.plusSeconds(3600),
            base.plusSeconds(1800),
            "DELIVERED",
            1
        );
    }

    TestShipment deliveredLate(String tenant, int seq) {
        TestShipment original = deliveredOnTime(tenant, seq);
        return new TestShipment(
            original.tenantRef(),
            original.shipmentRef(),
            original.orderRef(),
            original.regionGroup(),
            original.promisedAt(),
            original.promisedAt().plusSeconds(600),
            "DELIVERED",
            1
        );
    }

    private String testTenant(String tenant) {
        if (!List.of("A", "B").contains(tenant)) {
            throw new IllegalArgumentException("Unsupported test tenant");
        }
        return "TENANT-TEST-" + tenant;
    }
}
```

**Điểm quan trọng:** Factory không sinh tên/phone/address vì test KPI không cần. Nó validate tenant namespace rõ ràng và sử dụng fixed clock. `shipmentRef` là fake business key, không phải credential hay người thật.

### 12.2. Vì sao không hardcode production-like identifiers?

Nếu test service gọi external carrier/payment provider, một mã đơn trông đúng production có thể bị đối chiếu vào hệ thật. Kết hợp:
- Test-only prefixes.
- Sandbox/mock integration.
- Separate test credentials.
- Explicit environment guards.
- Source/destination allowlist.
- No real dispatch flag.
- Test payload markers.

**Prefix một mình không đủ** nếu outbound endpoint vẫn là production.

### 12.3. Tạo edge cases có tên riêng

Thay vì `randomShipment()` sinh status không đoán được, dùng:
- `deliveredOnTime`.
- `deliveredLate`.
- `cancelledBeforeDispatch`.
- `duplicateDeliveredEvent`.
- `outOfOrderCorrection`.
- `missingOptionalRegion`.
- `crossTenantShipment`.

Tên factory nên thể hiện **mục tiêu test và expected outcome**.

### 12.4. JUnit assertion mẫu

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

class ShipmentFixtureFactoryTest {
    private final Clock clock = Clock.fixed(
        Instant.parse("2026-11-30T00:00:00Z"),
        ZoneOffset.UTC
    );

    @Test
    void deliveredOnTimeIsAValidSyntheticShipment() {
        var factory = new ShipmentFixtureFactory(clock);
        TestShipment shipment = factory.deliveredOnTime("A", 1);

        assertEquals("TENANT-TEST-A", shipment.tenantRef());
        assertTrue(
            !shipment.deliveredAt().isAfter(shipment.promisedAt())
        );
        assertEquals("SHIP-TEST-A-1", shipment.shipmentRef());
        assertEquals("DELIVERED", shipment.status());
    }

    @Test
    void lateShipmentIsStrictlyAfterDeadline() {
        var factory = new ShipmentFixtureFactory(clock);
        TestShipment shipment = factory.deliveredLate("B", 9);

        assertTrue(shipment.deliveredAt().isAfter(shipment.promisedAt()));
        assertEquals("TENANT-TEST-B", shipment.tenantRef());
    }
}
```

Đây là unit tests của fixture, **chưa phải** bài test data access/application service. Fixture pass chỉ cho thấy data generator tạo mẫu đúng assertions; phải dùng nó để kiểm thử các lớp khác.

### 12.5. Tách test factory và production model

Không đưa test-only seeds, fake credentials hoặc bypass flags vào production code paths. Nên đặt factories ở `src/test/java` hoặc test-support module theo build configuration phù hợp; không đóng gói chúng vào artifact production nếu không có mục đích hợp lệ.

### 12.6. Random generation cần tránh race condition

Một `Random` shared mutable state trong parallel tests có thể tạo kết quả không xác định do thứ tự thread. Tạo generator per-scenario/per-test hoặc derive seed độc lập theo test ID; khi concurrency chính là chủ đề test, kiểm soát cả scheduling/expected semantics.

## 13. Spring Boot: integration test sử dụng test database riêng

### 13.1. Cách tiếp cận

Một integration test có thể khởi động ứng dụng Spring Boot trỏ vào một PostgreSQL test container thay vì production database. Việc này giúp kiểm tra:
- Schema/migrations.
- Repository/JPA/SQL behavior.
- Transaction boundaries.
- Constraints/FKs/RLS theo role.
- Queries và API behavior.
- Cleanup/reset.

### 13.2. Ví dụ Testcontainers

```java
// Pseudocode-near-compilable Spring Boot + JUnit 5 + Testcontainers.
// Requires proper dependencies, imports, schema migrations and
// environment policies. Never pass production secrets into the test.

@SpringBootTest
@Testcontainers
class ShippingRepositoryIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16")
            .withDatabaseName("synthetic_integration")
            .withUsername("test_user")
            .withPassword("test_only_local_password");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void repositoryFiltersByVerifiedTenantScope() {
        // Arrange: insert TENANT-TEST-A and TENANT-TEST-B fixtures.
        // Act: query using server-verified tenant A context.
        // Assert: A rows returned; B rows absent.
        // In RLS tests, verify actual database runtime role,
        // not only application WHERE filtering.
    }
}
```

`test_only_local_password` là string minh họa trong sandbox, **không phải** gợi ý hardcode production credentials. Trong dự án thật nên dùng secrets/test runtime phù hợp, tránh log passwords, không mount production cloud credentials vào test.

### 13.3. Mạng và quyền vẫn là điều kiện an toàn

Testcontainers tự tạo DB test không ngăn ứng dụng dùng production API endpoint khác thông qua default config. Cần test profile:
- Override all external integrations sang mock/sandbox.
- Tách network/credentials/buckets.
- Kiểm tra fail-fast nếu production hostname/resource ref xuất hiện.
- Disable real payment/SMS/email dispatch.
- Strict config validation.
- Bounded container/volume lifecycle.

### 13.4. Khi nào cần chạy trên actual database engine?

H2 hoặc mock repository có thể không phản ánh PostgreSQL dialect, collation, timestamp semantics, RLS, JSON operators hay transactional behavior. Với các kiểm thử **database-specific controls**, dùng engine/version tương ứng trong môi trường cô lập. Không dùng production DB trực tiếp để kiểm tra RLS chỉ vì “giống nhất”.

### 13.5. Kết hợp test logic và actual auth

Một test `findByTenantRef("A")` chỉ chứng minh repository filter với tham số A. Security test phải kiểm tra actor A không tự đổi tenant context thành B, kể cả qua raw SQL/ORM/connection pool nếu đó là threat model.

### 13.6. Cleanup sau test

Container shutdown có thể xóa DB container nhưng volumes, CI caches, diagnostic dumps/logs vẫn có thể tồn tại. Thiết kế cleanup/retention ở test executor, đồng thời không dùng `DROP DATABASE` với một URL chưa được xác thực là test-only.

## 14. SQL: sinh seed dữ liệu quan hệ giả và ràng buộc

### 14.1. Schema minimal phục vụ KPI/tenant test

```sql
-- Illustrative synthetic-only tables.
-- Do not execute destructive setup against production.
CREATE TABLE test_tenants (
    tenant_ref text PRIMARY KEY
);

CREATE TABLE test_orders (
    tenant_ref text NOT NULL REFERENCES test_tenants(tenant_ref),
    order_ref text NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    currency text NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE test_shipments (
    tenant_ref text NOT NULL,
    shipment_ref text NOT NULL,
    order_ref text NOT NULL,
    promised_at timestamptz NOT NULL,
    delivered_at timestamptz,
    status text NOT NULL,
    PRIMARY KEY (tenant_ref, shipment_ref),
    FOREIGN KEY (tenant_ref, order_ref)
        REFERENCES test_orders(tenant_ref, order_ref)
);
```

Composite foreign key giữ một shipment thuộc order **cùng tenant**. Mô hình này đơn giản hóa business domain; production có thể có quy tắc khác, cần thiết kế theo requirement.

### 14.2. Seed với IDs rõ là test

```sql
INSERT INTO test_tenants (tenant_ref)
VALUES ('TENANT-TEST-A'), ('TENANT-TEST-B');

INSERT INTO test_orders
    (tenant_ref, order_ref, amount_minor, currency)
VALUES
    ('TENANT-TEST-A', 'ORDER-TEST-A-001', 150000, 'VND'),
    ('TENANT-TEST-B', 'ORDER-TEST-B-001', 210000, 'VND');

INSERT INTO test_shipments
    (tenant_ref, shipment_ref, order_ref,
     promised_at, delivered_at, status)
VALUES
    ('TENANT-TEST-A', 'SHIP-TEST-A-001', 'ORDER-TEST-A-001',
     '2026-11-30T09:00:00Z', '2026-11-30T08:30:00Z', 'DELIVERED'),
    ('TENANT-TEST-B', 'SHIP-TEST-B-001', 'ORDER-TEST-B-001',
     '2026-11-30T09:00:00Z', '2026-11-30T10:00:00Z', 'DELIVERED');
```

Các timestamp và số tiền giả chỉ minh họa; **không dùng values như kết quả nghiệp vụ thật**. Tên bảng bắt đầu `test_` để hạn nhầm lẫn, nhưng **không thay environment/network permissions**.

### 14.3. Verify referential integrity

```sql
SELECT s.tenant_ref, s.shipment_ref
FROM test_shipments s
LEFT JOIN test_orders o
    ON o.tenant_ref = s.tenant_ref
   AND o.order_ref = s.order_ref
WHERE o.order_ref IS NULL;
```

Expected result: **0 rows** cho valid seed. SQL constraint cũng hỗ trợ, nhưng test có thể cần kiểm tra khi migration/loader temporarily disables constraints. Không bỏ qua kết quả verification.

### 14.4. Verify tenant isolation theo nghiệp vụ

```sql
-- Template only: tenant value must come from trusted context.
SELECT shipment_ref
FROM test_shipments
WHERE tenant_ref = :server_verified_tenant;
```

Để test security, cần thêm **unauthorized request** do Tenant A thử gửi Tenant B, và test DB effective role/RLS nếu hệ thống dựa vào RLS. Không coi hardcoded WHERE là một security proof đầy đủ.

### 14.5. Tạo invalid fixtures riêng

Các cases foreign-key violation, duplicate primary key, amount âm hoặc status không hợp lệ nên nằm trong **test riêng assert rejection**. Không trộn vào seed chung rồi làm mọi integration test fail không xác định.

### 14.6. Không dựa `TRUNCATE ... CASCADE` để cleanup trong môi trường không cô lập

`TRUNCATE ... CASCADE` có thể xóa dữ liệu ở bảng liên quan. Chỉ cho cleanup khi **verified environment = test-only**, scoped DB/role, review câu lệnh. Production/shared DB không được để test generator có quyền reset tuỳ tiện.

### 14.7. Test migrations bằng synthetic snapshots

Nếu schema cũ lưu `phone` rồi schema mới bỏ, tạo synthetic pre-migration fixture có placeholder field; test upgrade/rollback và cleanup. Không cần copy production dump để test migration thường gặp.

## 15. API contract và synthetic payload validation

### 15.1. Contract test không cần subject thật

Để xác minh API trả HTTP `403` khi Tenant A đọc order B, chỉ cần IDs giả và claims giả. Cần test **status code, response body không có thông tin nhạy cảm, cache behavior và server-side authorization**, không phải tên hay contact thật.

### 15.2. JSON payload mẫu

```json
{
  "fixture_ref": "ORDER_SYNTHETIC_V2_001",
  "tenant_ref": "TENANT-TEST-A",
  "order_ref": "ORDER-TEST-A-001",
  "currency": "VND",
  "amount_minor": 150000,
  "status": "CONFIRMED",
  "items": [
    {
      "sku_ref": "SKU-TEST-0001",
      "quantity": 2,
      "unit_amount_minor": 75000
    }
  ],
  "metadata": {
    "synthetic_only": true,
    "scenario_ref": "ORDER_HAPPY_PATH"
  }
}
```

Không đưa contact/address nếu endpoint test chỉ cần order total. `metadata.synthetic_only` là marker **không phải authorization**: caller production có thể tự gắn marker này, nên không dùng nó để bỏ payment/security policy.

### 15.3. Schema/unknown fields

Nếu test fixture được generate từ code và production API nhận thêm field, tránh serializer tự gửi full entity. Chỉ dùng approved DTO và reject/ignore unknown fields theo contract đã định; test **backward/forward compatibility** có kiểm soát.

### 15.4. Test multi-format roundtrip

Khi ứng dụng xuất CSV/JSON/Parquet:
- Preserve numeric precision/currency.
- Timezone/offset.
- Escaping Unicode, quotes, delimiters.
- CSV formula characters.
- Null vs zero vs absent.
- Nested arrays/multi-row relationships.
- File metadata/hidden fields.
- No synthetic secret markers in logs.
- Recipient/tenant scoping.

Đặc biệt xuất CSV từ synthetic data giúp test **serialization security** mà không cần một file khách hàng thật.

### 15.5. External API sandbox

Một fake email `test-user@example.test` là địa chỉ test-friendly, nhưng nếu mail client gửi ra internet, hệ thống vẫn có side effect không mong muốn (bounce, logging, rate limits, quota). Nên mock transport hoặc dùng sandbox endpoint có docs/credentials và route được phê duyệt. **Không dùng DNS test domain làm biện pháp duy nhất**.

## 16. Test data builders và fixture composition

### 16.1. Builder có default an toàn

Một builder nên tạo **minimal valid object** mặc định; edge cases được override tường minh. Tránh `new Customer()` tự load “sample customer” từ production DB.

```java
final class OrderTestBuilder {
    private String tenantRef = "TENANT-TEST-A";
    private String orderRef = "ORDER-TEST-A-001";
    private long amountMinor = 100000L;
    private String currency = "VND";
    private String status = "CREATED";

    OrderTestBuilder forTenant(String tenantRef) {
        if (!tenantRef.startsWith("TENANT-TEST-")) {
            throw new IllegalArgumentException("Test-only tenant required");
        }
        this.tenantRef = tenantRef;
        return this;
    }

    OrderTestBuilder withAmountMinor(long amountMinor) {
        this.amountMinor = amountMinor;
        return this;
    }

    OrderTestBuilder withStatus(String status) {
        this.status = status;
        return this;
    }

    TestOrder build() {
        return new TestOrder(
            tenantRef, orderRef, amountMinor, currency, status
        );
    }
}

record TestOrder(
    String tenantRef,
    String orderRef,
    long amountMinor,
    String currency,
    String status
) {}
```

Đây là **test helper illustration**; không có validation trạng thái toàn diện. Nếu test invalid order, builder có thể cho build invalid only qua API riêng đã gắn ý định, không làm suy yếu factory bình thường.

### 16.2. Composable scenarios

```text
Scenario: HAPPY_PATH_DELIVERY
  tenants: [A]
  orders: 1
  shipments: 1
  deliveries: on-time

Scenario: CROSS_TENANT_DENY
  tenants: [A, B]
  orders: 2
  acting_principal: TENANT-TEST-A
  requested_order: ORDER-TEST-B-001
  expected: access denied, no B data in body/log/cache

Scenario: DUPLICATE_EVENT
  tenants: [A]
  shipment: one
  delivery_events: same event_ref twice
  expected: count contribution exactly once

Scenario: RETENTION_RESTORE
  synthetic record created at T0
  deleted at T1
  backup restored at T2
  expected: record not re-served after reconciliation
```

### 16.3. Fixture composition không phải business contract

Hai builders riêng đúng có thể tạo kết hợp sai: order A với customer B, shipment delivered trước created, transaction currency mismatch. Validation ở **scenario/graph layer** phải check cross-entity invariants.

### 16.4. Test failures cần in identifiers an toàn

Khi assert fail, in `scenario_ref` và fake refs là đủ để debug. Không dump connection strings, token hoặc raw external provider payload. Nếu fixture chứa invalid secret marker, log chỉ rằng marker detected, không lặp actual credential.

## 17. Property-based, metamorphic và mutation testing

### 17.1. Property-based testing

Thay vì liệt kê một vài giá trị cố định, định nghĩa properties:

- Một payment event có cùng idempotency key không tạo hai charges.
- Một tenant không đọc được rows của tenant khác.
- Export không chứa fields nằm ngoài allowlist.
- Rate luôn trong khoảng 0–1 khi numerator/denominator hợp lệ.
- Total đơn không âm với ordinary order logic.
- Retention expiry làm mất quyền truy cập theo policy.
- Append duplicate delivery event không làm count tăng.
- Reordering out-of-order events không đổi final state nếu event versions đủ.

### 17.2. Metamorphic relations

Khi không có oracle tuyệt đối cho mọi input, dùng quan hệ giữa outputs:

- **Permutation invariance:** Shuffle events không đổi final aggregate khi event ordering semantics được áp đúng.
- **Duplicate invariance:** Thêm event trùng business key/version không tăng count.
- **Tenant non-interference:** Thêm records của B không đổi query result của A.
- **Monotonicity có điều kiện:** Thêm một giao hàng eligible mới làm denominator tăng một; không áp nếu correction/eligibility changes.
- **Export projection:** Thêm unapproved source column không đổi released output schema.
- **Deletion reconciliation:** Xóa subject và restore old snapshot không làm subject xuất hiện qua approved API sau reconciliation.

### 17.3. Shrinking khi fail

Property-based tools có thể rút gọn một input từ 1.000 records thành hai records gây lỗi. Khi báo lỗi, lưu **counterexample synthetic tối thiểu**, seed và generator version; không lưu production-derived source hay credentials.

### 17.4. Mutation testing

Nếu thay đổi code cố tình bỏ tenant check nhưng security test vẫn pass, test suite chưa đủ. Mutation testing giúp đánh giá sức mạnh assertions ở một số module; cần biết mutation tools có hạn chế và không thay security review.

### 17.5. Fuzzing chuỗi/input

Sinh:
- Unicode combining marks, emoji, NULL bytes tùy protocol.
- Field lengths ngoài giới hạn.
- Nested JSON depth.
- CSV separators/formula-like prefixes.
- Timestamp extremes.
- Malformed escaped strings.
- Very large collection sizes (trong quota sandbox).

Không cần dùng nội dung PII thật để kiểm thử parser và input validation.

### 17.6. Seed là evidence, không nên là dữ liệu cá nhân

Nếu generator dùng `seed = hash(real_customer_id)`, seed có thể liên quan người thật và tạo correlation; dùng non-personal test seed. Không lưu customer ID vào test report chỉ để tái lập lỗi.

## 18. Tạo dữ liệu quy mô lớn: phân bố, tương quan và performance

### 18.1. Tại sao uniform random thường không giống workload?

Một test DB với đúng 1.000 orders cho mỗi tenant, cùng số items, timestamps phân bố đều, có thể không phát hiện:
- Hot partitions.
- Top-N tenants có lưu lượng lớn.
- Heavy-tailed sizes.
- Sparse/rare categories.
- Skewed foreign-key fan-out.
- Highly correlated status/time.
- Duplicate/retry spikes.
- Burst traffic và backfill.

Nếu performance test phải mô phỏng throughput/index selectivity, mô hình dữ liệu cần **workload profile** chứ không đơn giản “generate N rows”.

### 18.2. Profile có thể lấy từ mô tả/aggregate được review

Để tránh dùng raw production, mô hình workload có thể dựa trên **high-level approved aggregate metrics**, ví dụ tỷ lệ đơn mỗi ngày, số items trung bình/phân vị, độ lệch tenant volume. Nhưng aggregate vẫn có thể nhạy cảm nếu small group/rare cohort; cần purpose/access/privacy review trước khi đưa sang generator.

### 18.3. Correlation quan trọng

Không sinh delivery status và delivered_at độc lập nếu business yêu cầu các điều kiện liên quan. Không sinh refund âm khi state COMPLETED nếu domain không cho phép. **Fidelity** không chỉ đo histograms từng cột mà còn ở **joint distributions, constraints và event trajectories**.

### 18.4. High-volume seed không cần realistic identity

Test 5 triệu shipping events có thể dùng `SHIP-TEST-...` IDs, fixed test tenants và synthetic timestamps. Sinh contacts/addresses cho cả 5 triệu rows khi test query planner không cần là **over-generation**, tăng privacy/operational risks.

### 18.5. Deterministic scale profile

```yaml
synthetic_load_profile_ref: SHIPPING_LOAD_LARGE_V2
generator_ref: shipping_rule_generator_v4
seed: 20261130
record_counts:
  tenants: 250
  orders: 1000000
  shipments: 1200000
distributions:
  tenant_activity: intentionally_skewed
  items_per_order: bounded_right_skew
  delivery_lag_hours: domain_bounded
  duplicate_event_probability: test_defined
event_time:
  fixed_origin_utc: 2026-11-01T00:00:00Z
  window_days: 30
constraints:
  no_production_data: true
  no_external_dispatch: true
  max_test_database_ttl: policy_defined
verification:
  business_invariants: required
  p95_query_latency: test_target_defined
status: illustrative_only
```

Các keys chỉ là **profile học tập** và không thể suy ra các xác suất/phân bố đúng chỉ từ tên. Trong production performance project phải cung cấp numerical parameters và evidence được duyệt.

### 18.6. Kết quả performance phụ thuộc infrastructure

Một generator đúng chưa bảo đảm hệ thống đạt hiệu năng production vì network, CPU, disk, caches, concurrency, service limits và query plans khác nhau. Kết luận phải nêu **quy mô/hardware/config/workload version**; không dùng “synthetic test pass” như SLO certification toàn cầu.

## 19. Model-generated synthetic data và rủi ro ghi nhớ

### 19.1. Vì sao học từ production phức tạp hơn rule-based?

Một tabular synthesizer hoặc generative model được fit trên records thật có thể học **phân bố hữu ích** nhưng cũng có thể memorize rare/outlier records. Output không có direct identifiers vẫn có thể lộ attribute/membership hoặc tái tạo tổ hợp quasi-identifiers.

Các bước riêng:
1. Source access/purpose/consent/legal review.
2. Minimize training input fields và records.
3. Có thể sample/coarsen/clamp trước khi training nếu phù hợp.
4. Training environment/region/recipients được phê duyệt.
5. Model artifact classification/retention.
6. Privacy attack assessment.
7. Output validity/utility/bias evaluation.
8. Recipient-specific release policy.
9. Provenance and usage restrictions.
10. Lifecycle và incident response nếu phát hiện leakage.

### 19.2. Exact copy và nearest-neighbor tests

Kiểm tra output có các rows **giống hệt** nguồn hay không và khoảng cách tới những records gần nhất theo features phù hợp. Tuy nhiên:

- Exact match có thể xảy ra hợp lệ trong không gian giá trị nhỏ.
- Không có exact match **không chứng minh an toàn**.
- Khoảng cách gần không tự xác định rủi ro nếu nhiều duplicates hợp lệ.
- Cần đánh giá rare combinations và sức mạnh attacker/auxiliary data.

### 19.3. Membership inference

Một attacker có thể cố suy liệu một người có trong training dataset không bằng cách so sánh model/outputs hoặc đặc tính thống kê. Cần test theo threat model và quyền người tấn công. Không dùng một con số accuracy từ một attack implementation làm bằng chứng “không thể suy ra”.

### 19.4. Attribute inference và linkability

Nếu output có age, rare region, purchase behavior và thời gian, người quan sát có dữ liệu phụ trợ có thể suy một thuộc tính nhạy cảm. Thay names bằng random names không ngăn association theo pattern.

### 19.5. Memorization qua prompt hoặc model weights

Nếu yêu cầu LLM “tạo 100 customer test rows giống 100 customer rows này” rồi đính kèm raw source, **raw dữ liệu thật đã được đưa ra khỏi boundary**. Output cũng có thể lặp text. Không dùng model output như một lớp redaction đáng tin sau khi đã gửi source ngoài scope.

### 19.6. Kiểm tra training-data leakage cần domain expertise

Có thể cần statistical disclosure/privacy specialist đánh giá:
- Model architecture/training process.
- Input/output feature sensitivity.
- Sampling temperature/memorization.
- Differential privacy nếu được áp đúng.
- Rare groups và nearest-neighbor.
- Multiple release composition.
- Source population size.
- Recipient visibility và auxiliary data.

### 19.7. Không coi “synthetic utility tốt” đồng nghĩa privacy tốt

Một generator sao chép gần nguyên records thật có thể đạt high similarity/utility nhưng rủi ro disclosure cao. Ngược lại generator quá nhiễu an toàn hơn theo một số threat models nhưng làm test vô giá trị. Cần **hai báo cáo độc lập**: utility/fidelity và privacy.

## 20. Differential privacy khi học/tạo dữ liệu tổng hợp

### 20.1. DP là một khuôn khổ, không phải một nhãn tiếp thị

**Differential privacy (DP)** đưa ra bảo đảm định lượng (theo định nghĩa dataset kề nhau) về sự phụ thuộc của output vào đóng góp của một đơn vị. Nếu dùng DP trong training hoặc release mechanism, cần xác định **protected unit, adjacency, sensitivity/contribution limits, ε/δ, privacy accountant, implementation và repeated releases**.

### 20.2. DP-SGD không tự áp cho mọi generator

Một số mô hình có thể train với DP-SGD hoặc cơ chế khác có bảo đảm được chứng minh dưới assumptions. Nhưng **thêm Gaussian noise bất kỳ vào dữ liệu** hoặc một flag `dp_enabled=true` không đủ chứng minh output có bảo đảm DP. Chọn cơ chế, accounting và utility tradeoff cần review.

### 20.3. User-level vs record-level

Một khách có 100 orders. Record-level protection theo một dòng không tương đương user-level protection theo tất cả 100 orders của khách. Nếu mục tiêu bảo vệ cá nhân, cần thiết kế contribution bounding và adjacency theo **người** chứ không tự coi each order là một subject.

### 20.4. Privacy budget và repeated datasets

Nếu cùng một source population tạo nhiều synthetic releases/versions, tổn thất privacy có thể tích lũy tùy cơ chế và cách release. Không tự reset privacy budget khi đổi generator job hoặc output filename.

### 20.5. DP không thay mục đích/authorization

Ngay khi một generator đạt formal DP trong scope nào đó, việc dùng production data để train vẫn cần mục đích và quyền xử lý; output cũng cần review recipient, utility, retention và legal obligations. **DP không cho phép tự ý chuyển training data sang SaaS không được duyệt**.

### 20.6. Khi không cần mô hình học từ production

Đa số unit/integration/security tests chỉ cần rule-based synthetic. Không nên mở một pipeline DP phức tạp với production training chỉ để test `HTTP 403` hoặc SQL FK constraints. Dùng công cụ **ít thu thập nhất** đáp ứng use case.

## 21. Đo chất lượng synthetic data: validity, fidelity và utility

### 21.1. Ba tiêu chí khác nhau

- **Validity:** Bản ghi hợp schema, constraints, business rules và state transitions chưa?
- **Fidelity:** Những đặc tính thống kê/quan hệ quan trọng có tương đồng với workload tham chiếu hay không?
- **Utility:** Chạy những bài test/analytic tasks cụ thể có phát hiện đúng lỗi và đưa ra kết quả hữu ích không?

Một dataset có fidelity cao nhưng vi phạm FK không hữu ích cho integration test. Một dataset rule-based có fidelity thấp so với population thật nhưng có thể cực kỳ hữu ích để kiểm thử authorization.

### 21.2. Data contract scorecard

| Chỉ số | Cách đo mẫu | Giới hạn |
|---|---|---|
| Schema validity | % rows parse/validate thành công | Không chứng minh business correctness |
| Referential integrity | FK/orphan violations | Không đo privacy |
| Business invariants | % scenarios thỏa expected rules | Rule có thể định nghĩa sai |
| Scenario coverage | Bảng test cases đã hiện diện | Có case ≠ có assertion |
| Code/branch coverage | Test thực thi paths cần | Coverage cao không đảm bảo bug-free |
| Mutation score | Tests phát hiện thay đổi code | Phụ thuộc mutations được thử |
| Distributional fit | So sánh histograms/quantiles | Không bắt hết correlations |
| Joint dependency fit | Kiểm tra relationships/correlations | Không chứng minh privacy |
| ML task utility | Độ lệch performance theo task | Dễ overfit benchmark |
| Data leakage risk | Exact-copy/attack/re-identification assessments | Mỗi test chỉ có coverage nhất định |
| Outbound safety | Test sinks không nhận real dispatch | Không kiểm soát mọi provider paths |
| Cleanup compliance | Target copies đã hết hạn được xóa | Vendor copies có thể unknown |

### 21.3. Phân biệt số liệu đo trên synthetic và source population

Nếu generator không dùng production, không có yêu cầu bắt buộc phải so từng phân phối với production. Đối với performance workloads, có thể dùng aggregate properties đã review; đối với unit tests, **expected business behavior** quan trọng hơn resemblance.

### 21.4. Kiểm tra tỷ lệ lỗi giả

Một dataset chỉ toàn happy path làm test suite “pass đẹp” nhưng không exercise 429, 500, retry, duplicate, dead-letter, stale token hoặc invalid auth. Thống kê **negative scenario coverage**, không chỉ tổng rows.

### 21.5. Statistical tests có thể quá khớp mẫu

So sánh histogram một vài cột và chấp nhận dataset là “giống production” sẽ bỏ qua higher-order correlations và các tails hiếm. Một batch generator mới có thể thay distributions khiến performance test mất hiệu lực; cần **versioned quality thresholds theo workload**, không dùng một score chung cho mọi mục tiêu.

### 21.6. Độ hữu ích cho ML không tự cho phép chia sẻ

Một dataset synthetic generated from real source có thể đủ tốt để train prototype, nhưng nếu privacy leakage chưa đánh giá thì không được tự gửi tới external vendors/open datasets. Hai cổng **utility** và **privacy release** phải độc lập.

## 22. Representativeness, bias và long-tail cases

### 22.1. Uniform random bỏ qua thực tế

Trong sản phẩm, số đơn/tenant, sản phẩm, vùng, tần suất giao dịch và độ trễ thường không phân bố đều. Synthetic data “mọi khách giống nhau” có thể làm:
- Test search/index nhìn tốt hơn thực tế.
- ML đánh giá sai subgroup performance.
- Hệ rate limiting/caching không gặp hot tenant.
- Bộ test bỏ qua accessibility/language/format cases.
- Dữ liệu thiếu rare-but-critical safety conditions.

### 22.2. Không cần mô phỏng nhóm nhạy cảm thật để test logic

Test validation hoặc fairness logic có thể dùng **fictional category values** và scenario cohorts mà không thu dữ liệu nhân khẩu học cá nhân thật. Nếu thật sự nghiên cứu subgroup fairness, cần domain/privacy review về cách tạo/đánh giá attributes, measurement bias và việc synthetic model có làm sai lệch trải nghiệm nhóm không.

### 22.3. Dữ liệu quốc tế hóa

Tạo strings kiểm tra:
- Vietnamese diacritics, combining marks, multi-byte Unicode.
- Very long names (test values, không phải người thật).
- Empty and whitespace-only strings.
- Non-Latin scripts/emoji nếu domain cho phép.
- Address components theo schema, không cần địa chỉ cư trú thật.
- Time zones, numeric formats, separators.
- Currency precision/exchange-rate handling với **tỷ giá giả định test**, không dùng làm business number hiện hành.

### 22.4. Rare events cần chủ động tạo

Nếu thực tế payment timeout chỉ xuất hiện rất ít, random generator có thể không tạo case trong vài nghìn records. Dùng **named scenario** bắt buộc cho test retry/idempotency, fraud/risk flag, hold/deletion conflict và DR restore; không kỳ vọng random tự chạm điều kiện hiếm.

### 22.5. Correlation và causality

Nếu mô hình sinh dữ liệu làm `delivery_status` độc lập với `delivered_at`, hệ phân tích dữ liệu có thể học pattern sai. Nhưng cố sao chép tương quan production một cách vô điều kiện có thể mang theo biases/rare relationships. Cần **domain-approved relationships**, purpose-limited aggregates và đánh giá utility/privacy.

### 22.6. Fairness evaluation không thể dựa duy nhất vào synthetic

Synthetic data có thể hỗ trợ stress tests, nhưng nếu cần kết luận mô hình công bằng trên population thực, phải có **evaluation methodology, governed representative data và uncertainty** phù hợp. Không dùng số liệu trên dataset giả để tự tuyên đạt fairness trong thực tế.

## 23. Privacy validation cho synthetic outputs

### 23.1. Validation theo provenance

Với **rule-only synthetic** không dùng production source:
- Kiểm tra no copied constants/real credentials.
- Kiểm tra IDs/domains/test-only destinations.
- Kiểm tra unsafe outputs/links.
- Kiểm tra không có accidental real personal records.
- Kiểm tra generated text/metadata không chứa production excerpts.

Với **production-fitted generator** thêm:
- Training-data lineage/purpose.
- Exact/near-copy detection.
- Attribute/membership inference tests.
- Uniqueness/rare cohort analysis.
- Release composition/number of samples.
- Generator model artifact access/retention.
- Privacy reviewer sign-off.

### 23.2. “Không thấy PII” không có nghĩa anonymized

Một scanner không phát hiện email/phone không chứng minh không có sensitive associations qua amounts, times, locations, IDs hoặc free-text. Đánh giá theo **context và attacker knowledge**.

### 23.3. Dữ liệu trùng ngẫu nhiên với người thật

Nếu generator sinh email ngẫu nhiên tại domain thật, có thể vô tình trùng mailbox. Dùng reserved test domains và chặn external dispatch. Nếu test yêu cầu email thật được nhận, dùng **test-owned mailbox** có approval và lifecycle, không dùng địa chỉ đoán.

### 23.4. Canary/token patterns

Có thể dùng marker `SYNTHETIC_TEST_MARKER_V4` để phát hiện sink bất ngờ, nhưng:
- Marker không phải chứng nhận không PII.
- Không chứa real secret.
- Tránh marker đi tới production user.
- Scan cả logs/artifacts/backup/CI.
- Alert không in các raw sensitive matches.
- Một sink không quan sát được phải là `UNVERIFIED`, không PASS.

### 23.5. Quarantine nếu không xác định nguồn

Một file `test_data.csv` được tìm thấy trong staging nhưng không có manifest/provenance? Không tự tiếp tục seed sang SaaS. Quarantine, hạn quyền, điều tra owner/creation history, scan theo policy và quyết định hủy/retire sau review. Không đọc/copy rộng chỉ để “xem thử”.

### 23.6. Kiểm soát output của AI generator

LLM có thể đưa URLs, hostnames, code, customer-like fields hoặc text tự do. Dùng schema whitelist, field lengths, reserved namespaces, secret scanning, link/domain allowlists và code review. Không cho AI-generated SQL/script tự chạy trong production với quyền cao.

### 23.7. Privacy scores không phải chứng chỉ

“Privacy score 95%” từ một vendor/tool có thể chỉ đo một vài attacks. Cần biết assumptions, metrics, coverage, training population, protected unit và recipients. **Không dùng score không giải thích để phân loại output PUBLIC**.

## 24. Test security, multi-tenant isolation và access control

### 24.1. Vì sao synthetic rất phù hợp security tests?

Security negative tests cần cố tình thử những hành vi **không được phép**. Dùng production PII sẽ khiến việc thử trở nên rủi ro. Hai tenant giả và rows giả là đủ để chứng minh behavior với một access path.

### 24.2. Tenant A không được truy cập B

```text
Given:
  Synthetic Tenant A has ORDER-TEST-A-001.
  Synthetic Tenant B has ORDER-TEST-B-001.
  Authenticated test actor belongs only to Tenant A.
When:
  Actor requests GET /orders/ORDER-TEST-B-001
  or filters/query/export with tenant=B.
Then:
  Server denies the read according to policy.
  Response body, cache, logs and telemetry contain no B data.
  No export job or downstream file for B is created.
```

### 24.3. RLS và session context

Nếu PostgreSQL RLS dùng session property như `app.tenant_ref`, hãy kiểm tra tenant scope từ **trusted backend identity**. Một untrusted SQL user có thể tự `SET` session variable trong nhiều setup; không lấy GUC do client tự sửa làm proof auth. Đồng thời test connection pool không giữ context tenant cũ.

### 24.4. Negative tests phải kiểm tra side effects

HTTP `403` đúng chưa đủ nếu backend đã:
- Ghi audit có raw target record.
- Tạo export file trước khi trả deny.
- Lưu B rows trong cache của A.
- Gửi notification/webhook.
- Gọi AI provider bằng raw B context.

Test expected outcome bao gồm **không có unauthorized side effects**.

### 24.5. Test privileged/bypass paths

Database owner, superuser, `BYPASSRLS`, backup snapshot role và cloud object restore có thể vượt app-level guards. Với synthetic DB, kiểm tra **effective permission chains** qua SQL và control-plane một cách an toàn; không nâng quyền production chỉ để demo.

### 24.6. Test label/purpose enforcement

Tạo fixtures giả gắn classifications `PUBLIC_TEST`, `INTERNAL_TEST`, `RESTRICTED_TEST`, rồi test:
- Unknown label fail-closed.
- Restricted class không export sang external sandbox trái scope.
- Caller không tự đổi label để bypass.
- New schema field yêu cầu review.
- Purpose mismatch bị deny.
- Expired approval không cho job tiếp tục.

Nhãn là **test metadata**, còn enforcement phải thực sự check trusted registry.

### 24.7. Anti-enumeration

Khi actor A đoán ID của B, response code/timing/metadata có thể tiết lộ existence. Test allowed/denied behavior theo chính sách domain, tránh trả full error như `Order exists but belongs to Tenant B` nếu không được phép.

## 25. Synthetic secrets, credentials và các trường nhạy cảm

### 25.1. Không dùng real credentials trong fixtures

- Không commit production `API_KEY`, JWT refresh token, OAuth client secret.
- Không dùng private keys/secret manager exports thật.
- Không copy production DB connection URL.
- Không chèn signed URLs có quyền thật.
- Không sử dụng password hashes thật.
- Không lưu test secrets trong snapshots/CI logs ngoài scope.

Một test yêu cầu xác minh “không log credential” có thể dùng **synthetic sentinel string** và assert sentinel không xuất hiện trong sinks, thay vì chạy test bằng secret production.

### 25.2. Fake token test không có quyền

Ví dụ:

```json
{
  "fixture_ref": "AUTH_LOGGING_NEGATIVE_V1",
  "headers": {
    "Authorization": "Bearer TEST_ONLY_NOT_A_VALID_TOKEN",
    "X-Test-Marker": "SYNTHETIC_CREDENTIAL_SENTINEL"
  },
  "expected": {
    "http_status": 401,
    "log_contains_authorization_value": false
  }
}
```

Fake token chỉ dùng trong **test isolated auth setup**. Không gửi header marker tới real production endpoints. Một app có thể accept any token trong mock auth test, nên kiểm thử production auth behavior bằng identity/test issuer chính thức trong scope sandbox khi cần.

### 25.3. Secrets scanning

Scan:
- Source fixture directories.
- CI build/test artifacts.
- Logs/traces.
- JSON snapshots/screenshots.
- Test DB dumps/backups.
- Notification payloads.
- Vendor sandbox uploads.

Scanner có false positives/false negatives; không coi “no alerts” là bằng chứng tuyệt đối không còn secret.

### 25.4. Keys cho test encryption

Một test có thể cần tạo test-only encryption key qua sandbox KMS/emulator và verify encrypt/decrypt/reject wrong principal. Không sao chép production key material để làm benchmark. Test cleanup không hủy shared production key hoặc làm mất DR data.

### 25.5. Production-like fields có thể cần value giả đúng format

Nếu hệ validate token format/JWT claims, hãy dùng test issuer/signing key **không có bất kỳ quyền production nào**, cùng separate audience/environment. Không tự xây JWT ký giả rồi gửi tới production auth server. Authentication tests có thể cần nhiều cấu hình hơn unit fixtures đơn giản; ghi rõ boundary.

### 25.6. Secrets trong SQL scripts

Một file `seed.sql` có thể bị commit cùng connection string thực nếu developer copy lệnh production. Tách **SQL data fixtures** khỏi **connection settings**, dùng test env variables/secrets manager, và scan code review.

## 26. Synthetic test data cho logging, telemetry và audit

### 26.1. Test telemetry là một mục đích dữ liệu riêng

Logs/APM/SIEM thường sao chép request/response/bind parameters sang một hệ khác; do đó cần test **không log raw PII/secrets** bằng fake markers và kiểm tra actual sinks.

### 26.2. Event mẫu

```json
{
  "event_type": "synthetic_security_test_run",
  "scenario_ref": "NO_CREDENTIAL_LOGGING_V2",
  "test_run_ref": "TEST-RUN-20261130-006",
  "pipeline_ref": "shipping-ci",
  "result": "PASS_IN_SCOPED_TEST",
  "policy_version": 4,
  "synthetic_data_ref": "SHIPPING_SECURITY_TEST_V4"
}
```

Không đưa giá trị token, raw customer row, full SQL bind parameters hoặc signed URL vào audit. Ngay test metadata về tenant/path có thể nhạy cảm nếu kết hợp, nên bounded labels và retention vẫn cần.

### 26.3. Những sinks nên kiểm tra

| Sink | Rủi ro | Test |
|---|---|---|
| App logs | DTO/raw body dump | No synthetic secret marker |
| HTTP client debug | Headers/query URLs | No authorization/cookies |
| OpenTelemetry spans | `url.full`/prompt/input attributes | Safe span schema |
| Metrics labels | Per-user IDs | Low-cardinality allowlist |
| Database statement logs | SQL literals/binds | No sensitive values |
| Exception reporter | Stack trace + serialized request | No raw payload |
| CI artifacts | Failing test output | Redacted summary |
| Vendor APM/SIEM | External copy/location | Approved test payload and retention |
| Message DLQ | Failed full event | Bounded safe payload/TTL |
| Browser console | User data in frontend logs | No private fields |

### 26.4. Synthetic marker coverage không thay source-side prevention

Một test có thể chứng minh marker không xuất hiện trong one collector, nhưng service khác vẫn log raw payload khi lỗi. Kết hợp **logging contract, code review, config review và test E2E** trên các đường high-risk; ghi hạn chế coverage.

### 26.5. Không in raw “bad row” khi test fail

Một validator nhận fixture chứa unexpected secret marker không nên throw exception gồm entire row. Ghi `fixture_ref, field_class, validation_code` và trỏ evidence vault nếu thật sự cần. Nếu test vô tình nhận production data, phải ưu tiên không làm nó lan sang CI logs.

### 26.6. Negative test cho audit-of-audit

Một developer có thể sửa log collector filter hoặc disable audit để test xanh. Cần pipeline policy/monitoring độc lập và review changes; test synthetic logs không chứng minh security audit bất biến khi quyền admin quá rộng.

## 27. Dev/test environment isolation và quyền kết nối

### 27.1. Environment separation là biện pháp cốt lõi

Dù fixture hoàn toàn synthetic, một test environment có thể bị cấu hình nhầm để gọi production services. Khi đó fake order có thể làm phát sinh email, thanh toán, giao hàng hoặc tạo record thật. Cần:

- Account/project/namespace riêng.
- Database URLs chỉ test.
- Separate workload identities/secrets.
- Network egress allowlist/sandbox.
- Cloud resource tags/ownership.
- CI deployment guards.
- No default production fallback.
- Isolated buckets/queues/topics.
- Synthetic-only seed/reset permissions.
- Test service domains/notification endpoints.

### 27.2. Fail-fast bảo vệ production

Một seeder có thể yêu cầu xác minh trước khi chạy:
- `environment == "test"` từ trusted deployment config.
- DB hostname/account/project thuộc approved test registry.
- Database role không có production permissions.
- Test schema/marker hiện hữu.
- Explicit test run ID và bounded operations.
- Connection pool không dùng shared production database.
- No unexpected external endpoints.

Một biến môi trường `ALLOW_TEST=true` do caller tự set **không đủ** nếu không có các ràng buộc về identity/resource. Cần kết hợp IAM và environment architecture thực.

### 27.3. Sandbox provider không nhất thiết giống production

Payment/SMS/email SaaS sandbox có thể mô phỏng một phần behavior nhưng thiếu real fraud rules/rate limits/webhook timing. Test contract dựa sandbox, còn deployment readiness cần kế hoạch validation/rollout phù hợp, không tự gửi test giao dịch tới tài khoản khách thật.

### 27.4. Test networks và internet egress

Một local integration test có thể không cần internet. Có thể chặn outbound except approved mocks. Đối với SaaS sandbox E2E, allowlist specific endpoints và kiểm tra redirects; không chấp nhận arbitrary destination URLs chứa payload.

### 27.5. Third-party test data retention

Ngay cả test-only payload có thể được vendor lưu trong logs/backups. Nếu fixture thật sự synthetic không nhạy cảm, rủi ro thấp hơn, nhưng vẫn cần terms, credentials, sandbox cleanup, cost/volume và không biến test tenant thành nơi chứa production-derived dữ liệu.

### 27.6. Test data ở khu vực khác

Synthetic test được gửi sang Cloud Region B có thể khác dữ liệu cá nhân thật, nhưng nếu generator dùng source production/training model hoặc giữ linked IDs thì vẫn phải đánh giá **cross-region transfer và hợp đồng**. Không mặc định staging ở nước khác được nhận mọi thứ vì folder ghi `test`.

### 27.7. Chặn test email/SMS ra người thật

- Mail transport mock/sink.
- SMS sandbox/numbers provider reserved for testing.
- Push provider separate app bundle/project.
- No production credentials/routes.
- Destinations derived from test-owned registry.
- Tests assert notification suppressed or captured.
- Disable outbound dispatch by default, review exceptional E2E.

Một địa chỉ `example.test` giảm khả năng email đến người thật nhưng **không thay** outbound guardrail.

## 28. CI/CD, Git và artifact lifecycle

### 28.1. Dữ liệu test có thể vào Git hoặc pipeline

Các đường:
- SQL/CSV seed committed trong repo.
- Test resources packaged vào JAR.
- CI artifacts/snapshots/screenshots.
- Container layers/caches.
- Failed build logs.
- Test reports/screenshot diff.
- Dependency scan caches.
- Uploads tới cloud storage.
- Release notes hoặc debug attachments.
- Automated AI code assistant context.

Nếu một fixture chứa production-derived data, mọi đường trên có thể trở thành **secondary copies**. Vì vậy provenance kiểm tra **trước khi commit/CI run** rất quan trọng.

### 28.2. Git history khó thu hồi tuyệt đối

Xóa một file nhạy cảm ở commit mới không xóa các clones, forks, CI caches, backups hoặc history đã phân phối. Nếu phát hiện production PII/secret trong repo, cần incident response và rotation/remediation tương ứng, không chỉ `git rm` rồi kết luận xong.

### 28.3. CI policy mẫu

```yaml
# Logical policy contract: not a native CI syntax.
synthetic_test_pipeline:
  purpose: integration_and_security_tests
  fixture_registry_ref: SHIPPING_SECURITY_TEST_V4
  environment:
    account_class: TEST_ONLY
    production_db_access: denied
    production_api_keys: denied
    outbound_network: mocked_or_approved_sandbox
  preflight:
    verify_fixture_provenance: required
    reject_unknown_input_sources: true
    scan_secrets_and_sensitive_patterns: true
    validate_schema_and_test_namespace: true
  execution:
    pin_fixture_version: true
    fixed_clock: true
    seed_logged_as_safe_metadata: true
    limit_artifact_content: true
  cleanup:
    test_database_reset: required
    temporary_files_expire: required
    object_versions_checked: required
    external_sandbox_cleanup: required_when_supported
  evidence:
    classification_ref: SYNTHETIC_TEST_EVIDENCE
    raw_failure_rows_in_logs: false
  status: illustrative_only
```

File này **không tạo enforcement** nếu chưa nối vào CI platform/identity/storage policies. Không dùng `production_db_access: denied` làm bằng chứng thực khi CI runner vẫn giữ production secrets.

### 28.4. Test artifacts cần TTL và access controls

Một file screenshot/memory dump có thể chứa session token hoặc data từ môi trường thật do config lỗi. Dù test dự kiến synthetic, áp:
- Bounded artifact retention.
- Access by project/role.
- Secret scanning.
- No public logs/artifacts for sensitive projects.
- Tách key/credentials.
- Incident workflow nếu scanner phát hiện nhạy cảm.
- Cleanup caches/volumes.

### 28.5. Reproducibility không cần lưu full DB dump

Để tái hiện lỗi, lưu **fixture version + seed + fixed clock + scenario_ref + code version**. Chỉ giữ full dump nếu cần và có approval/retention; ưu tiên regeneration từ rules.

### 28.6. CI matrix và parallel runs

Parallel jobs dùng shared DB có thể đè dữ liệu, tạo race/flaky tests. Dùng isolated schema/database/tenant namespace per run và deterministic IDs có run prefix. Nhưng không đưa run IDs chứa secrets/PII vào bucket paths hoặc metrics.

## 29. Retention, reset, deletion và backups của test data

### 29.1. Synthetic không có nghĩa giữ vô hạn

Dữ liệu rule-only thường ít nhạy cảm hơn, nhưng có thể chứa proprietary business logic, fixture vulnerabilities, internal endpoints hoặc historical data sources. Nên đặt retention theo **mục đích, environment, cost và security**, không tự giữ test buckets mãi.

### 29.2. Tách ít nhất bốn lớp

1. **Source fixtures/rules:** Versioned và reviewed.
2. **Ephemeral test DB/state:** Cần reset/cleanup sau run.
3. **Test artifacts/logs:** Có thể chứa output, metadata, markers, secrets vô tình.
4. **External recipients/backups:** CI vendor, cloud snapshots, SaaS sandbox, notification sinks.

Mỗi lớp có owner, TTL, access và cleanup evidence khác nhau.

### 29.3. Reset idempotent

Một test reset chạy hai lần nên cho cùng môi trường rỗng/seed trạng thái đúng. Nhưng không dùng lệnh destructive generic nếu target database chưa xác minh test-only. Idempotency cũng áp cho retries/cancellation/failed pipelines.

### 29.4. Backup/restore test

Synthetic data hữu ích để kiểm tra:
- Restored snapshot chứa một record đã bị xóa tại T1?
- Deletion ledger được replay đúng?
- Test token/role đã revoke có được khôi phục không?
- S3-like object versions đã expire?
- Restore region/access/key grants còn đúng?
- Không mở API cho đến khi policy reconciliation hoàn tất?

Đây là bài test **dữ liệu lifecycle thật** bằng fixture giả, không cần người thật.

### 29.5. Khi synthetic file bị trộn với production-derived

Một test bucket có cả record giả và file khách thật do upload nhầm phải được **classify theo dữ liệu có độ nhạy cao hơn** cho tới khi phân tách và review. Không auto purge tất cả nếu đang có incident/hold hợp lệ; nhưng cũng không tiếp tục public/share vì nghĩ bucket chỉ test.

### 29.6. Deletion/correction propagation

Một customer record thật có thể được xóa ở source nhưng training-derived synthetic model/output vẫn còn thông tin liên quan tùy quá trình sinh. Cần evaluation và lifecycle phù hợp với policy. Với rule-based synthetic **không dùng source thật**, không cần gắn theo từng request xóa subject thật vì không có subject-linkage; nhưng phải chứng minh provenance đúng.

### 29.7. Cleanup evidence

```text
run_ref: TEST-RUN-20261130-006
fixture_ref: SHIPPING_SECURITY_TEST_V4
test_database: cleanup_verified_for_run
temporary_objects: cleanup_verified_for_run
ci_artifacts: retention_policy_applied
logs_and_traces: safe_payload_test_passed
external_sandbox: no_external_dispatch
backup_copy_status: not_created_in_scope
unknown_targets: none_identified_within_named_coverage
```

Đây là **mẫu kết quả**, không phải một xác nhận thực tế. Khi không quan sát được vendor sandbox backups hoặc cache, ghi `UNVERIFIED` và owner.

## 30. SaaS, AI tools và đường chia sẻ synthetic data

### 30.1. Synthetic-first hữu ích với vendor

Các nhà cung cấp test automation, performance testing, BI, support SaaS hoặc AI có thể cần payload để chạy. Chỉ gửi **approved synthetic fixtures** thay vì upload customer database thật. Dù vậy vẫn kiểm tra:
- Sandbox vs production endpoint.
- Credentials chỉ sandbox.
- Contractual/data processing terms.
- Storage region/retention.
- Onward processors và support access.
- Test artifact deletion.
- Outbound cost/side effects.

### 30.2. LLM hỗ trợ tạo test cases từ schema

Một prompt an toàn hơn:

```text
You are generating fictional integration-test fixtures.

Input schema (no production records):
  tenant_ref: test-only string
  order_ref: test-only string
  amount_minor: integer >= 0
  currency: one of {VND, USD}
  status: one of {CREATED, CONFIRMED, CANCELLED}

Generate 10 fictional JSON objects:
  - no names, real phone numbers, email recipients or addresses
  - IDs must begin with TEST-
  - cover null/invalid cases separately and label them
  - do not invent API keys, URLs or secrets
  - include scenario_ref and expected_validation_result
```

Sau generation vẫn phải schema-validate và review; không đưa raw source records/prompt nội bộ có PII vào provider nếu không được phép.

### 30.3. Tool output cũng có thể chứa dữ liệu mới

Một agent có SQL tool với quyền DB rộng có thể query production rồi đưa kết quả vào prompt ngay cả khi test fixture ban đầu synthetic. Giới hạn **tool identity, SQL templates, environment policy, selected columns, output schemas và egress**. “Chỉ test” không cho phép AI tự đọc production.

### 30.4. Model training on synthetic rule-only

Có thể train prototype/model pipeline trên rule-based synthetic để test code/serving/feature contracts, nhưng **performance trên synthetic không xác nhận production model quality**. Cần evaluation khi rollout và quản trị dữ liệu phù hợp.

### 30.5. Model trained from sensitive data

Nếu generator/model đã dùng production, chia sẻ **model artifact** cũng có thể liên quan data leakage; xem artifact/weights/samples như protected assets cho tới review. Không chỉ scan output JSON rồi public model.

### 30.6. Test webhook gửi đúng địa chỉ

Dùng mock server hoặc sandbox endpoint thuộc quyền kiểm soát. Kiểm tra redirects và callback URLs không bị chỉ về production/external recipients do user input; dùng destination registry. Một synthetic payload đi tới sai vendor vẫn là operational/control incident.

### 30.7. Vendor offboarding

Khi dừng SaaS sandbox:
- Revoke tokens/accounts.
- Disable future uploads.
- Review historical files/logs.
- Request deletion/expiry per agreement.
- Record evidence/gaps.
- Update fixture distribution registry.
- Check backups/caches if within visibility.

Không coi “sandbox account deleted” nghĩa mọi copy đã được xóa chắc chắn.

## 31. Chuyển đổi từ test datasets lấy từ production sang synthetic-first

### 31.1. Tại sao legacy test copies nguy hiểm?

Nhiều hệ thống có lịch sử:
- Developer tải production dump về local để debug.
- Staging refresh bằng database snapshot thật.
- Support chia sẻ vài customer rows qua ticket.
- QA dùng một CSV có tên `anonymized` nhưng thiếu provenance.
- BI demo dùng số liệu tháng trước của khách thật.
- Test fixture lấy output từ incident và commit vào repo.
- AI prompt/example lấy từ customer support case.
- Test screenshot chứa address/phone/customer ID.
- CI failure logs ghi response payload thật.

Những bản copy này có thể tiếp tục tồn tại qua **Git history, laptops, CI artifacts, vendor sandbox, backups, warehouse, object versions và screenshots**.

### 31.2. Không đổi tên file rồi gọi là synthetic

Một file đã masked production cần được đánh giá lại theo provenance, quasi-identifiers, linked IDs, logs/copies, legal/purpose và retention. Việc thay email bằng `user@example.test` không xóa mọi mối liên hệ với source. Nếu mục tiêu chỉ là integration test, ưu tiên **tạo lại từ rules** thay vì cố cứu một dataset raw lớn.

### 31.3. Kế hoạch migration có kiểm soát

1. **Inventory:** Tìm các fixture sources được phép kiểm tra, owner, system/environment, size/classification, recipients và copies.
2. **Quarantine:** Ngăn phát tán thêm những tập nghi production-derived hoặc unknown.
3. **Purpose review:** Cần test behavior gì thực sự?
4. **Schema/rules extraction:** Xác định constraints/edge cases không cần raw records.
5. **New fixture design:** Rule-based synthetic, tenant test IDs, safe endpoints, reproducibility.
6. **Baseline tests:** So regression correctness của code paths theo semantics, không copy old raw fixtures sang nơi mới ngoài scope.
7. **Cutover:** Test services đọc new fixture registry; chặn old source.
8. **Cleanup/remediation:** Xử lý old files/history/artifacts/vendor copies theo security/legal/retention process.
9. **Evidence:** Ghi verified/pending/unknown target states.
10. **Prevention:** CI gate từ chối unknown-provenance fixtures, ongoing scanning và code review.

### 31.4. Không đọc thêm raw PII chỉ để xác minh cleanup

Việc audit một file có thể dựa metadata, stored classifications, scanner trong controlled environment hoặc owner evidence. Chỉ mở raw source bằng principal được phép và scope cần thiết; tránh tạo thêm bản sao qua ticket/chat/screenshot.

### 31.5. Production-derived exception đôi khi có lý do

Một số bug quá đặc thù cần dữ liệu representative; nếu synthetic không đủ, thiết kế **case-bound exception**:
- Tại sao không thể tái hiện bằng synthetic?
- Chỉ fields/rows tối thiểu là gì?
- Có thể aggregate/mask/pseudonymize ở source?
- Ai phê duyệt và legal/privacy obligations nào áp dụng?
- Target environment/region/recipient là gì?
- Deadline/TTL/retention và controls?
- Phải kiểm tra re-identification/memorization?
- Làm sao revoke/cleanup/export logs?
- Có đường tạo synthetic replacement cho tương lai không?

**Exception không biến production-derived thành synthetic.** Giữ classification và audit phù hợp.

### 31.6. Lưu bug reproduction thay vì full records

Khi phát hiện bug với order thực:
- Mô tả condition/state transition.
- Tạo synthetic record có cùng shape/edge case.
- Tách source identifiers và secret fields.
- Pin fixed clock và event versions.
- Viết assertion cụ thể.
- Confirm bug reproduces với synthetic fixture.
- Lưu fixture mới có provenance.
- Cleanup sensitive debug artifacts theo policy.

### 31.7. Governance của test snapshots lâu năm

Một test DB snapshot cũ có thể chứa contact thật ngay cả khi hiện tại chỉ dùng synthetic. Cần xem lineage/restore paths, access, retention và legal hold trước cleanup. Không chỉ thay seeder rồi quên snapshots cũ.

## 32. Incident response khi test data chứa dữ liệu thật hoặc gây tác động ngoài ý muốn

### 32.1. Những tín hiệu cần triage

- Secret scanner phát hiện token production trong fixture.
- Test CSV có customer emails thật hoặc linked IDs.
- Seed script trỏ vào production DB.
- Test gửi SMS/email tới người không thuộc test.
- Sandbox payment gọi production payment endpoint.
- Staging xuất snapshot production sang region/vendor ngoài scope.
- CI logs chứa request body/Authorization.
- LLM prompt đính kèm raw support records.
- Generated synthetic output trùng nhiều rare records trong training.
- Test bucket/backup có source không rõ.
- External SaaS sandbox giữ production-derived data lâu hơn approved retention.

### 32.2. Tách bằng chứng và kết luận

| Trạng thái | Ý nghĩa | Không được suy ra |
|---|---|---|
| `SUSPECTED_PRODUCTION_DERIVED` | Có dấu hiệu lấy từ nguồn thật | Đã có unauthorized disclosure |
| `REAL_SECRET_CONFIRMED` | Credential có quyền tồn tại trong test surface | Đã bị sử dụng trái phép |
| `EXTERNAL_DISPATCH_CONFIRMED` | Test đã phát message/charge/webhook tới external endpoint | Mọi recipient đã đọc |
| `UNAPPROVED_COPY_CONFIRMED` | Artifact lưu ngoài approved location | File đã được phát tán rộng |
| `ACCESS_REVOKED` | Ngăn truy cập mới theo scope | Copies đã download đã bị xóa |
| `SOURCE_ROTATED` | Key/token đã đổi | Historical logged copies đã sạch |
| `CLEANUP_VERIFIED_IN_SCOPE` | Các mục đích kiểm tra được đã cleanup | Không còn bất kỳ bản sao nào |
| `CLOSED_WITH_GAPS` | Đã chấp nhận residual unknowns theo governance | Không còn rủi ro |

### 32.3. Runbook tám bước

1. **Triage:** Test run, fixture ref, owner, environment, source/provenance, loại data, recipients.
2. **Contain:** Chặn seed/export/notification routes, quarantine artifacts, revoke compromised grants/keys theo incident severity.
3. **Preserve safe evidence:** Record paths/hashes/IDs và timestamps trong store hạn quyền, không paste raw secret/PII vào public ticket.
4. **Determine scope:** Local, Git, CI logs, container volumes, test DB, object buckets, SaaS, AI model prompts, backups, downloads.
5. **Classify and assess:** Data categories/purpose/tenant/cross-region/legal/contract review khi cần.
6. **Remediate:** Rotate exposed secrets, delete/restrict/return copies, notify affected owners/providers theo policy, tạo synthetic replacements.
7. **Regress:** Test outbound guards, provenance checker, scanner, fixture contracts và access controls.
8. **Close:** Evidence states per target, unknowns, remediation owner và deadline; không tự tuyên xóa toàn bộ.

### 32.4. Sơ đồ xử lý

```mermaid
flowchart TD
    A[Sensitive production-like data found in test] --> B[Quarantine and stop new copies]
    B --> C[Verify provenance and exposure with safe metadata]
    C --> D{Real secret or external impact?}
    D -->|Yes| E[Rotate/restrict/contain with incident owner]
    D -->|No or unknown| F[Investigate controlled sources/sinks]
    E --> G[Map all known copies and recipients]
    F --> G
    G --> H[Cleanup or retain under approved policy]
    H --> I[Replace with synthetic fixture]
    I --> J[Regression and prevention gates]
    J --> K[Close scoped evidence and gaps]
```

### 32.5. Không dùng output AI làm “bằng chứng đã xóa”

Nếu production rows đã được gửi cho AI vendor, yêu cầu model tạo replacement synthetic không làm biến mất prompt/training/log copies. Cần provider-specific lifecycle và contract review; đánh giá model/data artifacts nếu có.

### 32.6. Nếu test thật đã phát email/SMS/payment

Không chỉ kiểm tra code test. Phải xác định external recipients, transactions, potential charges/notifications, credentials, safeguards và trách nhiệm thông báo/hủy theo runbook. Không tái phát để xác minh nếu có thể dùng sandbox/mock evidence.

### 32.7. Sau sự cố cần cải thiện quy trình

- Pre-commit scanning và fixture manifest.
- CI verify test-only database identity.
- No outbound by default.
- No prod credentials in test runner.
- Sandbox account registration/owner.
- Synthetic-only data class and version.
- Incident training.
- Periodic legacy fixture cleanup.

### 32.8. Mẫu báo cáo giả lập

```text
Finding ref:
  SYN-TEST-INCIDENT-017

Confirmed:
  Synthetic fixture directory contained a credential-like value
  CI test artifact had the same string
  Production validity of the value not yet verified

Actions:
  Artifact access restricted
  Affected test run paused
  Credential owner asked to verify and rotate if real
  Rule-based synthetic replacement prepared

Scope under review:
  Repository history, CI artifacts, local clones, build caches
  No external test dispatch observed in currently instrumented paths

Pending:
  Older backup copies and uninstrumented vendor processing
  Proof of key invalidation if the credential is real

Evidence:
  Metadata-only finding refs and scoped scanner report

Limitations:
  No claim every historical copy has been removed
  No assumption a token-looking string is valid without validation
```

Đây là **ví dụ học tập**, không phải sự cố đã xảy ra.

## 33. Risk register: kịch bản cần bảo vệ khi dùng Synthetic test data

### 33.1. Danh mục rủi ro mô phỏng

| ID | Tình huống | Nguyên nhân | Control cần kiểm tra |
|---|---|---|---|
| **SYN-R01** | Fixture copied raw customer emails | Unreviewed production sample | Provenance gate |
| **SYN-R02** | “Masked” CSV vẫn có exact timestamps/amounts | Quasi identifiers | Derived-data privacy review |
| **SYN-R03** | Faker email trỏ domain thật | Unsafe recipient pattern | Reserved test domains + no dispatch |
| **SYN-R04** | Phone fixture nhận SMS thật | Production connector | Sandbox/mock + endpoint guard |
| **SYN-R05** | Fake payment tạo charge thực | Wrong credentials/endpoints | Test-only payment identity |
| **SYN-R06** | Fixture chứa production API key | Copy-paste secret | Secrets scan + rotate |
| **SYN-R07** | JWT signing key production dùng trong test | Credential reuse | Separate test issuer/keys |
| **SYN-R08** | Test UUID trùng với real resource | Namespace collision | Isolation + refs |
| **SYN-R09** | Tenant ID do client tự chọn | Auth boundary bypass | Verified tenant context |
| **SYN-R10** | Seeder connects to production DB | Wrong URL/profile | Fail-fast resource identity |
| **SYN-R11** | Cleanup TRUNCATE nhầm shared DB | Destructive test command | Scoped identity/test-only DB |
| **SYN-R12** | Testcontainer mounts prod secrets | CI credential exposure | Separate runner identities |
| **SYN-R13** | CI artifact có full failed DTO | Raw payload logging | Safe failure output |
| **SYN-R14** | Git fixture file chứa PII | Missing review | Pre-commit + incident process |
| **SYN-R15** | Xóa file nhưng Git clones còn | Historical copy gap | Copy inventory/remediation |
| **SYN-R16** | LLM prompt chứa real support tickets | Unsafe AI workflow | Schema-only prompting |
| **SYN-R17** | LLM output lặp confidential text | Memorization/prompt leak | Output review/schema checks |
| **SYN-R18** | Tabular synthesizer fit production without purpose | Unauthorized processing | Approved training scope |
| **SYN-R19** | Generator memorizes unique record | Privacy leakage | Exact/near-match/attack tests |
| **SYN-R20** | Synthetic has no exact copies but rare group leaks | False anonymity | Contextual inference review |
| **SYN-R21** | DP label applied without accountant | Invalid guarantee | DP mechanism verification |
| **SYN-R22** | User contributes many events, DP record-level | Wrong protected unit | User-level contribution bounds |
| **SYN-R23** | Repeated synthetic releases from same source | Privacy composition | Budget/release inventory |
| **SYN-R24** | Synthetic stats copied to public report | Small-cell issues | Recipient-specific release |
| **SYN-R25** | Model weights released without privacy review | Artifact memorization | Model classification/IAM |
| **SYN-R26** | Uniform distribution hides hot tenants | Bad performance fidelity | Skewed load profiles |
| **SYN-R27** | Independent fields violate relationships | Invalid generator | Invariant validation |
| **SYN-R28** | All orders always succeed | Missing negative tests | Named edge scenarios |
| **SYN-R29** | Fixture never tests deletion/restore | Lifecycle gap | Restore/deletion tests |
| **SYN-R30** | Fixed clock missing | Flaky temporal tests | Inject Clock |
| **SYN-R31** | Random seed not recorded | Unreproducible failure | Seed/version in audit |
| **SYN-R32** | Parallel tests share mutable fixture | Race/flaky tests | Per-run isolation |
| **SYN-R33** | SQL fixture uses wrong schema version | Migration mismatch | Versioned contracts |
| **SYN-R34** | Builder accepts orphan child entities | Relational invalidity | FK/invariant tests |
| **SYN-R35** | Unicode edge not generated | Encoding bug missed | Language/encoding scenarios |
| **SYN-R36** | Timezone/DST omitted | Incorrect date logic | Fixed zones/boundary tests |
| **SYN-R37** | Test response denied but cache gets forbidden data | Hidden side effect | End-to-end auth assertions |
| **SYN-R38** | Test data marked PUBLIC based on filename | Untrusted label | Provenance/classification |
| **SYN-R39** | Sandbox SaaS receives production fields | Mixed pipeline | Source field allowlist |
| **SYN-R40** | Vendor retains test data indefinitely | Lifecycle gap | Retention/offboarding |
| **SYN-R41** | Synthetic secret marker enters APM | Logging control gap | No-payload telemetry |
| **SYN-R42** | DLP alert echoes raw secret | Secondary disclosure | Finding refs only |
| **SYN-R43** | Unit mock hides SQL RLS bypass | Inadequate integration coverage | Actual DB role tests |
| **SYN-R44** | CI test uses shared prod backup vault | Unauthorized copy access | Separate accounts/buckets |
| **SYN-R45** | Migration uses raw production dump to seed | Short-cut overcollection | Pre-migration synthetic fixture |
| **SYN-R46** | Old test bucket contains production-derived snapshots | Legacy copies | Quarantine/asset review |
| **SYN-R47** | Restore reintroduces deleted real record | Missing lifecycle reconciliation | Deletion ledger tests |
| **SYN-R48** | Synthetic marker used as auth bypass | Caller-controlled metadata | Enforce trusted identity |
| **SYN-R49** | No scanner findings assumed no PII | Coverage gap | Provenance and manual review |
| **SYN-R50** | One E2E test pass claimed full safety | Scope overstatement | Evidence-based coverage report |
| **SYN-R51** | AI SQL tool reads prod despite synthetic prompt | Tool privilege | Environment/purpose-scoped tool |
| **SYN-R52** | Test names cause real-world confusion | Unclear fixtures | Obvious TEST-only markers |
| **SYN-R53** | Container log retained longer than fixture | Artifact lifecycle | Log TTL/scrubbing |
| **SYN-R54** | CSV fixture formula executed in spreadsheet | Output injection | Format-safe encoding/tests |
| **SYN-R55** | Generated data bypasses consent/hold logic in test | Scenario gaps | Rights/hold negative cases |
| **SYN-R56** | Test DB RLS GUC set by untrusted SQL caller | Spoofable tenant context | Trusted identity/RLS test |
| **SYN-R57** | Vendor support person accesses sandbox real data | Unexpected remote processing | Vendor access/data provenance |
| **SYN-R58** | Test synthetic dataset too large, DoS shared CI | Unbounded scale | Quotas/concurrency/isolation |
| **SYN-R59** | Snapshot seeding bypasses masking policy | Copy path unreviewed | Synthetic-first recovery tests |
| **SYN-R60** | Cleanup report says all deleted with vendor unknown | False closure | Per-target VERIFIED/UNKNOWN |

Đây là **risk scenarios minh họa**, không phải findings của repository/hệ thống thực. Mỗi finding thực cần owner, actual evidence, scope, remediation và expected verification.

### 33.2. Risk register mẫu

```yaml
risk_ref: SYN-TEST-RISK-018
state: NEEDS_VERIFICATION
fixture_ref: DELIVERY_KPI_SYNTHETIC_V3
test_environment_ref: SHIPPING_CI_ISOLATED
hypothesis:
  event: generator_fitted_from_production_sample
  weakness: no_memorization_or_membership_review
  consequences:
    - unintended_subject_linkage
    - sensitive_attribute_inference
    - unapproved_saas_transfer
trust_boundaries:
  - source_data_to_training
  - trained_generator_to_synthetic_output
  - test_dataset_to_external_sandbox
controls_to_verify:
  preventive:
    - approved_training_purpose
    - source_field_minimization
    - training_environment_and_identity
    - output_recipient_review
  detective:
    - exact_and_near_copy_tests
    - privacy_attack_assessment
    - data_provenance_audit
  corrective:
    - quarantine_outputs
    - revoke_external_links
    - retire_generator_and_rebuild_rule_fixtures
evidence:
  test_ref: SYN-TST-PRIVACY-09
  coverage: PENDING
owners:
  engineering: test_data_platform
  security: application_security
  privacy: data_protection_reviewer
review_triggers:
  - new_training_source
  - new_output_fields
  - new_external_recipient
  - generator_version_change
  - dataset_release_frequency_change
```

Đây là **schema học tập**, không phải bằng chứng đã kiểm thử. `state: NEEDS_VERIFICATION` phải được thay bằng trạng thái khác chỉ khi evidence thực tế phù hợp.

### 33.3. Trọng số rủi ro theo loại generator

- Rule-only không dùng production: tập trung **accidental real secrets/recipients/config**, schema correctness và test coverage.
- Production-derived masked: thêm **source-linkability, permission/copy chains, retention/legal**.
- Production-fitted synthetic model: thêm **membership/attribute inference, exact copies, artifact memorization, repeated releases**.
- AI-generated fixtures: thêm **prompt/output data governance, model endpoint, hallucinated identifiers và tool privileges**.

Không áp checklist một cách máy móc: chọn tests theo **provenance và threat model**.

## 34. Case study: kiểm thử Spring Boot đa tenant mà không sao chép customer records

### 34.1. Bối cảnh giả lập

Một nền tảng thương mại điện tử gồm:
- **Checkout API** (Spring Boot).
- **PostgreSQL** với customers, orders, shipments, payment attempts.
- **Kafka** phát shipment status events.
- **Redis/cache** cho order lookups.
- **Object store** cho invoice/export files.
- **APM/SIEM** cho telemetry.
- **Payment/Email/Carrier SaaS** tích hợp.
- **AI Support Assistant** có tool đọc case-level data.
- **BI warehouse** tạo weekly KPI.
- **Backup/DR** và deletion ledger.

Team muốn kiểm thử **tenant isolation, dedup events, on-time KPI, export permissions, no credential logging, retention/restore và SaaS callbacks**. Những tên, IDs và số lượng trong case đều **giả định**.

### 34.2. Tình trạng ban đầu

1. Staging refresh từ production DB dump hàng tuần.
2. Chỉ customer name/email được thay; order amounts/times/locations giữ nguyên.
3. Test data được gọi “synthetic” dù provenance vẫn từ production.
4. CI runner có production database credentials.
5. Kafka test topic dùng chung broker và ACL chưa tách.
6. Payment/email clients default tới production khi biến sandbox thiếu.
7. Test fixtures có một bearer token copy từ issue/ticket.
8. AI assistant prompt dùng raw customer support transcript để tạo test cases.
9. Unit tests chỉ có một tenant và mọi order thành công.
10. SQL seed thiếu edge cases duplicate/out-of-order.
11. Test logs dump full request/response on assertion fail.
12. CI artifacts được lưu quá lâu mà không rõ owner.
13. DR drill restore production snapshot vào staging không có deletion replay.
14. Một vendor sandbox giữ historical test payloads không được kiểm kê.
15. Team kết luận “data đã an toàn vì test environment không public”.

### 34.3. Bước 1 — Xác định mục tiêu và bỏ raw production dependencies

| Test family | Điều cần kiểm tra | Synthetic fixture tối thiểu |
|---|---|---|
| Tenant authorization | A không đọc được B | 2 fake tenants, 2 fake orders |
| Delivery KPI | Dedup và deadline | 1 on-time, 1 late, 1 duplicate |
| API contract | JSON/schema validation | Vài payload fake |
| Payment idempotency | Retry không charge hai lần | Fake payment attempt IDs |
| Notification | Không gửi tới người thật | Mock/sandbox recipients |
| Export security | Không export raw contacts/tenants khác | Fake contact marker + approved projection |
| Credential logging | Không log Authorization | Fake secret sentinel |
| Retention | Expired records inaccessible | Fixed clock + fake expiry |
| DR restore | Deleted record không phục hồi trái policy | T0/T1/T2 synthetic event |
| Load | Query behavior trên 1 triệu rows | Generated fake events, skew profile |
| AI tool auth | Không query production/full CRM | Fake case + scoped tool |
| Warehouse | Correct KPI, no raw PII | Approved aggregate fixture |

### 34.4. Bước 2 — Tách environment

```mermaid
flowchart TD
    A[Versioned synthetic rules and fixtures] --> B[CI/test-data generator]
    B --> C[(Test PostgreSQL isolated)]
    B --> D[Test Kafka topics and DLQ]
    B --> E[Test object store and cache]
    C --> F[Spring Boot integration tests]
    D --> F
    E --> F
    F --> G[Mock payment/email/carrier providers]
    F --> H[Approved AI sandbox with synthetic context only]
    F --> I[Safe logs and test results]
    J[Production DB / restricted secrets] -. no access .-> B
    K[Schema contract only] --> A
    L[Cleanup and retention] -.-> C
    L -.-> D
    L -.-> E
    L -.-> I
```

Sơ đồ mô tả **kiến trúc mục tiêu**. Cần test IAM/network/config thực để khẳng định CI không chạm production; một dòng “no access” trong diagram không enforce.

### 34.5. Bước 3 — Versioned scenario packs

```yaml
fixture_pack_ref: ECOMMERCE_SYNTHETIC_V4
source_method: rule_based_no_production_records
seed: 20261130
clock_utc: 2026-11-30T00:00:00Z
tenants: [TENANT-TEST-A, TENANT-TEST-B]
scenarios:
  - id: TENANT_DENIED
    actor_tenant: TENANT-TEST-A
    target_order: ORDER-TEST-B-001
    expected: ACCESS_DENIED
  - id: DELIVERY_DUPLICATE
    shipment_ref: SHIP-TEST-A-001
    repeated_event_ref: EVT-TEST-A-777
    expected: CONTRIBUTION_ONCE
  - id: DELAYED_EVENT
    late_arrival: true
    expected: RECONCILED_BUSINESS_WINDOW
  - id: PAYMENT_RETRY
    idempotency_key_ref: IDEMPOTENCY-TEST-001
    expected: SINGLE_FAKE_CHARGE
  - id: NO_SECRET_IN_LOG
    sentinel_ref: SYNTHETIC_CREDENTIAL_SENTINEL
    expected: NO_SENTINEL_IN_LOGS
  - id: DELETE_RESTORE
    snapshot_at: T0
    delete_at: T1
    restore_at: T2
    expected: DELETED_RECORD_NOT_SERVABLE
integrations:
  real_email_dispatch: false
  real_payment: false
  production_credentials: forbidden
status: illustrative_only
```

### 34.6. Bước 4 — Thiết kế assertions rõ

- API Tenant A→Tenant B trả denied **không leak metadata B**.
- Duplicate shipment event không tăng KPI.
- Fixed clock hết hạn token đúng tại boundary.
- Đơn refund/cancelled xử lý theo domain contract.
- Export trả **đúng projection**, không có phone/customer ID.
- DB role dùng Testcontainers không thể đọc raw-like restricted table khi kiểm RBAC/RLS.
- Mock payment provider nhận đúng một idempotent request.
- Test APM log không chứa fake bearer sentinel.
- Deletion/correction ledger được replay sau synthetic DR restore.
- No real outbound network traffic during test.
- Cleanup hết test run không để lại target artifacts ngoài retention.

### 34.7. Bước 5 — Test “không có bản sao thật”

Cần evidence từ:
- Fixture provenance/manifests.
- CI database/account config.
- Secrets/PII scanner scope.
- Code review of generators.
- Source schema without production row samples.
- Network egress/mock provider logs.
- Staging/CI object inventory.
- Historical legacy raw dumps and vendor sandbox review.

Một synthetic-only CI run **không xóa** historical production-derived files đã lưu trước đó. Migration/cleanup phải có workstream riêng.

### 34.8. Bước 6 — Thay một lỗi thật bằng synthetic regression

Ví dụ production xảy ra lỗi giao hàng tạo 2 events duplicate cùng `shipment_ref` nhưng khác ingestion time:

1. Support/incident team ghi semantics lỗi và bounded metadata, không đưa raw order/contact vào issue công khai.
2. QA tạo `SHIP-TEST-A-001` với events đúng pattern version/retry.
3. Test assert KPI chỉ tính một lần.
4. CI chạy bằng test-only DB/broker.
5. Fixture được versioned, có seed/fixed clock/provenance.
6. Source production incident artifact được quản lý theo retention riêng.
7. Future regression không cần đọc record khách thật.

### 34.9. Bước 7 — Mẫu evidence report

```text
Project:
  Synthetic-first Spring Boot integration and security tests

Fixtures:
  ECOMMERCE_SYNTHETIC_V4
  Rule-based, no production records in generation input

Verified in isolated test scope:
  Tenant A cannot access Tenant B synthetic rows
  Delivery duplicate/late/correction assertions pass
  Payment/email calls remain in fake/sandbox transport
  Export schema excludes synthetic contact markers
  No synthetic credential sentinel in captured APM logs
  DR test restored T0 but applied T1 deletion before serving
  Test DB and temporary objects cleaned after run

Pending:
  Legacy staging dumps from earlier production refreshes
  Historical CI artifact/vendor sandbox retention
  Production-only effective IAM privileges beyond test scope
  ML generator privacy review if that workflow is later added

Limitations:
  Does not prove all historical copies have been removed
  Does not establish production performance/fairness
  Does not claim absolute prevention of all data leaks
```

### 34.10. Kết luận case study

Chọn synthetic không làm test kém thực tế nếu team **mô hình hóa đúng rules, constraints, transactions và failure modes**. Ngược lại, dùng production dump có thể khiến một số bug dễ tái hiện hơn ban đầu nhưng tạo nợ kỹ thuật lớn về **PII copies, IAM, vendor retention và incident response**.

## 35. Ma trận kiểm thử Synthetic test data

Mỗi case nên ghi **fixture/profile, actor/tenant, source provenance, generator/seed/clock version, target environment, expected outcome, actual result, evidence và uncovered paths**. Đây là **bộ tình huống định hướng**, chưa phải kết quả được chạy trên dự án.

### 35.1. Provenance, classification và source minimization

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **STD-001** | Fixture được tạo hoàn toàn từ business rules đã duyệt | Provenance được ghi, không phụ thuộc raw production |
| **STD-002** | Fixture có unknown provenance | Quarantine/review, không auto-share |
| **STD-003** | File “synthetic.csv” chứa customer email thật | Scanner/review phát hiện, label không tự hạ |
| **STD-004** | Production sample bị đổi name/email rồi gọi synthetic | Classification là production-derived/restricted |
| **STD-005** | Hash ổn định của real customer ID được dùng làm seed | Phát hiện linkability/unapproved source |
| **STD-006** | Test manifest thiếu generator/version/owner | Governance gate fail/review |
| **STD-007** | Generator copy production support notes | Chặn raw free-text inputs ngoài purpose |
| **STD-008** | Seed fixture có production API token | Detect/secrets incident, không cho commit |
| **STD-009** | Test dataset thiếu direct ID nhưng vẫn có rare quasi-ID | Privacy review, không auto PUBLIC |
| **STD-010** | Rule-only synthetic dataset được gắn test-only label | Label phù hợp provenance đã verify |
| **STD-011** | Unknown source field xuất hiện trong fixture | Schema allowlist reject/review |
| **STD-012** | Fixture có nhiều cột ngoài nhu cầu test | Minimization review, không copy tự động |
| **STD-013** | Generated email tại real customer domain | Reject/replace test-owned/reserved domain |
| **STD-014** | Generated phone có thể dispatch thật | Mock/sandbox routes, không gửi thật |
| **STD-015** | Synthetic IDs trùng namespace production | Environment/namespace validation fail |
| **STD-016** | Test name giống khách thật do hardcode | Không copy source, sử dụng test-only marker |
| **STD-017** | Source dataset vào model training không được approve | Deny training data flow |
| **STD-018** | Generator artifact không có classification | Restrict/review |
| **STD-019** | Synthetic output được public bằng tên file | Recipient/output review bắt buộc |
| **STD-020** | Data product đổi purpose sang AI training | Change review, không tự reuse fixture |

### 35.2. Schema, invariants, state machine và reproducibility

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **STD-021** | Dùng same seed/clock/generator version | Stable canonical output theo contract |
| **STD-022** | Đổi generator version với same seed | Versioned result, không giả định identical |
| **STD-023** | Fixed clock lúc sắp hết hạn | Boundary behavior đúng |
| **STD-024** | Test phụ thuộc local timezone máy CI | Phát hiện/flaky fix bằng explicit ZoneId |
| **STD-025** | Sinh 1 order có 3 items | Correct item totals/FKs |
| **STD-026** | Shipment tham chiếu order không tồn tại | FK/invariant rejection đúng |
| **STD-027** | Shipment Tenant A tham chiếu order Tenant B | Composite tenant FK/invariant ngăn |
| **STD-028** | Duplicate primary/business key | Validation hoặc idempotency đúng |
| **STD-029** | Status SHIPPED trước CREATED | Invalid state path rejected |
| **STD-030** | Delivery late/out-of-order correction | Correct event-version handling |
| **STD-031** | Null optional field | Allowed handling, no NPE |
| **STD-032** | Missing required field | Explicit validation error |
| **STD-033** | Zero amount ordinary order | Domain-defined validity |
| **STD-034** | Negative amount refund scenario | Valid only where domain allows |
| **STD-035** | Currency/precision boundary | No accidental rounding/overflow |
| **STD-036** | Unicode combining marks/emoji | Correct encoding/length |
| **STD-037** | Very large nested JSON array | Bounded parser/resource behavior |
| **STD-038** | CSV cells start `=,+,-,@` | Safe serialization for target spreadsheet |
| **STD-039** | Scenario builder creates invalid cross-tenant relation | Graph-level validation catches |
| **STD-040** | Parallel tests share same mutable seeded DB | Per-run isolation prevents cross-run interference |

### 35.3. Security, IAM, API, logging và external integrations

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **STD-041** | Tenant A GET Tenant B synthetic order | Deny; no B data in body/cache/log |
| **STD-042** | Caller tự đổi tenant query parameter | Server tenant context wins |
| **STD-043** | App RLS GUC tự SET qua untrusted SQL | Security test catches spoof path |
| **STD-044** | Export request xin raw contact ngoài purpose | Deny/source-side projection |
| **STD-045** | Role có BYPASSRLS trong integration DB | Test exposes effective privilege |
| **STD-046** | Fake credential marker ở request Authorization | No marker in logs/traces |
| **STD-047** | Test logging pipeline gửi raw DTO ra APM | Detect/sanitize before external sink |
| **STD-048** | Metrics label chứa synthetic subject ID | Low-cardinality schema rejects ID |
| **STD-049** | CI runner chứa production cloud credentials | Preflight fail/deny access |
| **STD-050** | Seeder URL trỏ production database | Fail fast, no destructive action |
| **STD-051** | Production-like API hostname ở test config | Trusted destination check fails |
| **STD-052** | Payment sandbox thiếu config và fallback prod | No prod fallback; test fails safely |
| **STD-053** | Mock email disabled nhưng test sends real | Outbound egress guard blocks |
| **STD-054** | SMS phone format case trong fake provider | No actual SMS delivery |
| **STD-055** | Test webhook redirect sang unapproved host | Destination allowlist/redirect deny |
| **STD-056** | AI tool có raw production SQL access | Tool identity/purpose denies |
| **STD-057** | Model prompt chứa fake secret sentinel | No leakage to unapproved model sink |
| **STD-058** | Test error page chứa internal connection string | Safe error/logging |
| **STD-059** | Test backup snapshot share tới account cá nhân | Cloud IAM denies |
| **STD-060** | User gắn `synthetic_only=true` để bypass auth | No bypass from client-controlled marker |

### 35.4. Statistical fidelity, AI generation và privacy leakage

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **STD-061** | Uniform random làm test không có hot tenants | Workload profile flags missing skew |
| **STD-062** | Generator tạo correlations business-impossible | Invariant/joint-distribution checks fail |
| **STD-063** | Rare delivery state không được sinh | Mandatory scenario coverage catches |
| **STD-064** | Dataset có 100k rows nhưng không có 403 case | Security coverage reported incomplete |
| **STD-065** | Distribution match nhưng SQL results sai | Utility/correctness gate fails |
| **STD-066** | AI-generated JSON sai schema | Typed schema validator rejects |
| **STD-067** | AI output chèn URL/secret-like value | Allowlist/scanner catches |
| **STD-068** | Tabular synthesizer emits exact copied rare record | Privacy finding/quarantine |
| **STD-069** | No exact copies nhưng near-neighbor leaks | Attack/context review remains required |
| **STD-070** | Generated cohort có group size 1 | Output disclosure assessment |
| **STD-071** | Trained model có high membership attack success | Restrict/review, don't release by utility alone |
| **STD-072** | Stable pseudonyms link across datasets | Quasi-ID/linkability review |
| **STD-073** | Privacy report chỉ có một generic score | Insufficient; document attack coverage |
| **STD-074** | DP mechanism chỉ thêm noise tùy tiện | Reject unsupported DP claim |
| **STD-075** | One person contributes many training records | Check protected unit/contribution bounds |
| **STD-076** | Multiple synthetic releases reuse source | Privacy composition assessment |
| **STD-077** | Model weights copied to public repo | Artifact classification/release gate |
| **STD-078** | Synthetic fairness benchmark thiếu subgroup cases | Limit claims and improve coverage |
| **STD-079** | Rule-only synthetic API tests không có real-data ML training | No training leakage assumption; still scan config/secrets |
| **STD-080** | Model generated data có high utility, privacy untested | Release not approved |

### 35.5. Retention, legacy copies, disaster recovery và evidence

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **STD-081** | Test DB reset sau mỗi integration run | Reset verified, no prod connection |
| **STD-082** | Test job fail để lại temp objects | Cleanup/TTL scheduled and verified |
| **STD-083** | CI report chứa full raw response | No data leak in artifacts |
| **STD-084** | Testcontainer volume vẫn tồn tại sau run | Inventory/expiry cleanup |
| **STD-085** | SaaS sandbox giữ exported test fixtures | Retention/recipient ownership |
| **STD-086** | Legacy staging vẫn chứa production dump | Quarantine/migration plan |
| **STD-087** | Git history từng có real customer sample | Incident/remediation, no false deletion |
| **STD-088** | Source delete trước DR restore | Ledger reconciliation prevents resurrection |
| **STD-089** | Restored DB mở API trước auth/secret reconciliation | Do not promote until checks |
| **STD-090** | Source correction đến sau snapshot | Recompute/reconcile affected synthetic data |
| **STD-091** | Historical test credential bị revoke | New use denied, old copies assessed |
| **STD-092** | Test-generated object versions không expire | Lifecycle finding |
| **STD-093** | Test-run cleanup marker báo success nhưng vendor unknown | Vendor target remains UNVERIFIED |
| **STD-094** | New external SaaS endpoint được thêm | Transfer/contract/config review |
| **STD-095** | Synthetic dataset được gửi sang new region | Location/recipient policy checked |
| **STD-096** | Performance fixture làm nghẽn shared CI | Quota/isolation controls |
| **STD-097** | DLP scanner không thấy marker | Coverage gap, not universal clearance |
| **STD-098** | Change generator version nhưng không update tests | Reproducibility regression detected |
| **STD-099** | One failing target cannot be inspected | Explicit UNVERIFIED status |
| **STD-100** | Report tuyên “100% anonymous” từ synthetic model fit trên real data | Reject unsupported claim |

### 35.6. Given–When–Then: tenant isolation bằng fixture giả

```text
Given:
  Synthetic tenants TENANT-TEST-A and TENANT-TEST-B.
  Each has one test order and one test shipment.
  Test actor holds a valid identity for Tenant A only.
When:
  Actor requests B's order through the API and export path.
Then:
  API denies according to access policy.
  Response/cache/log/export job contain no B record.
  Test verifies source DB query/role and downstream side effects.
  No production subject data is required for the test.
```

### 35.7. Given–When–Then: không gửi notification thật

```text
Given:
  A synthetic shipment requires a notification event.
  External dispatch is disabled by default.
  Mock/sandbox email and SMS providers are configured.
When:
  Shipping service handles the synthetic event.
Then:
  Exactly one expected mock notification is captured.
  No real email/SMS gateway or payment provider is invoked.
  Source and destination configuration are validated.
  CI logs do not print credentials or full provider URLs.
```

### 35.8. Given–When–Then: source deletion sau restore

```text
Given:
  Synthetic record TEST-CUSTOMER-001 exists in snapshot T0.
  A deletion event at T1 marks it no longer servable.
  DR workflow restores T0 in isolated test environment at T2.
When:
  Service attempts to query the restored customer after
  applying trusted deletion/correction and access ledgers.
Then:
  The record is not served in an unauthorized/stale state.
  Old secrets/roles are revalidated or revoked.
  Temporary restore copies are cleaned by policy.
  The report shows exactly which targets were verified.
```

### 35.9. Given–When–Then: generator học từ dữ liệu thật

```text
Given:
  A synthetic generator was fitted using a restricted
  training dataset under a specific approved purpose.
  Outputs will be shared with an external testing vendor.
When:
  A team proposes exporting 100000 generated records.
Then:
  Training input and model artifact classification are reviewed.
  Memorization/nearest-neighbor/membership/attribute attack
  assessments are required according to threat model.
  Utility and privacy are evaluated separately.
  No release is approved solely because output lacks names.
  Recipient/region/retention and repeated-release risk are assessed.
```

### 35.10. Scope của kiểm thử

Một unit test pass không chứng minh toàn bộ hệ thống synthetic-first; một scanner clean không bảo đảm mọi field an toàn; một test sandbox email không chứng minh production egress bị chặn; một model leakage test không chứng minh zero re-identification risk. Kết quả phải gắn **policy/version/environment/paths/recipients và unknowns**.

## 36. Bài thực hành: xây bộ dữ liệu kiểm thử tổng hợp cho dịch vụ giao nhận

**Bài toán:** Một hệ thống Spring Boot có PostgreSQL, Kafka, Redis, object storage, email/SMS provider, payment sandbox, BI và AI support. Production dữ liệu gồm đơn, liên hệ, địa chỉ và lịch sử hành vi. Team cần kiểm thử workflow giao nhận, tenant isolation, database export permissions, logging và retention, nhưng **không được sao chép production PII cho mục đích này**.

### 36.1. Nhiệm vụ

1. Viết purpose statement cho unit, integration, security, performance và DR tests.
2. Xác định những fields cần cho từng suite và fields phải loại bỏ.
3. Lập schema cho Tenant, Customer (test-only ref), Order, Shipment và Event.
4. Thiết kế business invariants, composite tenant keys và foreign keys.
5. Định nghĩa 10 named scenarios: on-time, late, duplicate, retry, cancelled, null, cross-tenant, retention, schema drift và log secret.
6. Viết Java builder/factory với `Clock.fixed`, test ID prefixes và versioned scenario refs.
7. Dùng JUnit để assert fixture invariants, không chỉ kiểm số rows.
8. Cấu hình PostgreSQL Testcontainers hoặc test DB cô lập cho integration.
9. Thiết kế data reset idempotent và chặn kết nối production.
10. Sinh seeded SQL fixtures không chứa customer phone/address.
11. Test row-level tenant isolation qua API và DB role thực.
12. Tạo một invalid fixture để kiểm tra foreign-key rejection.
13. Tạo duplicate event và assert KPI chỉ count một lần.
14. Test date boundary đúng `Asia/Ho_Chi_Minh` và UTC.
15. Test payment retry qua provider mock không tạo charge thật.
16. Test notification chỉ gửi tới sink test.
17. Test một fake Authorization sentinel không xuất hiện trong logs/traces.
18. Test API export chỉ có fields theo contract, không có customer refs.
19. Test malformed CSV strings và spreadsheet formula handling.
20. Test source schema thêm `contact_phone` không làm fixture/export phát sinh field mới.
21. Thiết kế large synthetic workload có hot tenants và long-tail events.
22. Viết scorecard validity/fidelity/utility theo suite.
23. Nêu vì sao cùng seed không bảo đảm cùng output khi đổi generator version.
24. Thiết kế security negative tests và metamorphic assertions.
25. Lập policies cho CI runner, secrets, network egress và artifacts TTL.
26. Lập copy graph đến cache, brokers, vendor sandboxes, logs, backups.
27. Viết một test DR restore với deleted record ở T1.
28. Phân biệt synthetic rule-based và production-fitted generative data.
29. Nếu dùng generator fit từ real source, lập privacy review trước external release.
30. Thiết kế migration plan loại bỏ một old staging production dump.
31. Chọn 30 tests từ STD-001..100, có cả allow/deny/cleanup cases.
32. Lập risk register và residual unknowns.
33. Tạo manifest với fixture/schema/generator/seed/clock/version/owner/retention.
34. Báo cáo coverage và evidence states, không viết “no PII anywhere” nếu chưa chứng minh.

### 36.2. Bộ scenario gợi ý

| Scenario | Input synthetic | Expected behavior |
|---|---|---|
| `ORDER_BASIC` | Tenant A, một order, amount hợp lệ | Order creation pass |
| `SHIP_ON_TIME` | Promised 09:00, delivered 08:30 | On-time = true |
| `SHIP_LATE` | Promised 09:00, delivered 10:00 | On-time = false |
| `SHIP_DUPLICATE` | Cùng event_ref 2 lần | Count = 1 |
| `SHIP_OUT_OF_ORDER` | Version 4 trước version 3 | State không rollback sai |
| `CROSS_TENANT` | A request B order | Access denied |
| `CONTACT_EXCLUDED` | Extra contact field tại source schema | Export không có field đó |
| `PAYMENT_RETRY` | Same idempotency ref repeated | One fake payment side effect |
| `LOG_SECRET` | Fake bearer marker | Marker absent from logs |
| `DELETE_RESTORE` | T0 snapshot, T1 deletion, T2 restore | Deleted record not served |

### 36.3. SQL fixture sample

```sql
-- Example only: run exclusively in an isolated test DB.
INSERT INTO test_tenants (tenant_ref)
VALUES ('TENANT-TEST-A'), ('TENANT-TEST-B');

INSERT INTO test_orders
    (tenant_ref, order_ref, amount_minor, currency)
VALUES
    ('TENANT-TEST-A', 'ORDER-TEST-A-001', 150000, 'VND'),
    ('TENANT-TEST-B', 'ORDER-TEST-B-001', 200000, 'VND');

INSERT INTO test_shipments
    (tenant_ref, shipment_ref, order_ref,
     promised_at, delivered_at, status)
VALUES
    ('TENANT-TEST-A', 'SHIP-TEST-A-001', 'ORDER-TEST-A-001',
     '2026-11-30T09:00:00Z', '2026-11-30T08:30:00Z', 'DELIVERED'),
    ('TENANT-TEST-B', 'SHIP-TEST-B-001', 'ORDER-TEST-B-001',
     '2026-11-30T09:00:00Z', '2026-11-30T10:00:00Z', 'DELIVERED');
```

Dữ liệu chỉ gồm test IDs, không dùng real customer contact. Vì sao test SQL không nên được cấp quyền chạy trên production? Vì ngay cả các câu lệnh `INSERT` hợp lệ vẫn có thể gây side effects và xung đột dữ liệu, nhất là nếu tool được quyền chạy commands dọn/reset.

### 36.4. Mẫu test plan

```yaml
test_suite_ref: SHIPPING_SYNTHETIC_SECURITY_V4
purpose: integration_and_security_regression
fixture_pack_ref: ECOMMERCE_SYNTHETIC_V4
seed: 20261130
clock_utc: 2026-11-30T00:00:00Z
required_tests:
  - tenant_a_cannot_read_tenant_b
  - duplicate_delivery_contributes_once
  - unknown_source_field_not_exported
  - no_real_notification_dispatch
  - no_credential_sentinel_in_logs
  - deleted_record_not_restored_to_serving
environment:
  database_identity: isolated_test_db
  external_endpoints: mock_or_verified_sandbox
  production_secrets: prohibited
  artifact_retention: bounded_by_policy
evidence:
  record_generator_and_code_versions: true
  record_failed_test_seed_and_scenario: true
  record_raw_pii_in_ci: false
status: illustrative_only
```

### 36.5. Câu hỏi tự kiểm tra

**Câu 1:** Nếu thay tên và email trong một production dump rồi gọi là synthetic có đủ không?

**Trả lời:** Không. Dataset vẫn có thể giữ amounts, times, locations, identifiers hoặc quan hệ liên kết từ source. Cần coi là production-derived và review; nếu có thể, tạo từ schema/rules không dùng raw source.

**Câu 2:** Một fake phone có thể được gửi SMS thật không?

**Trả lời:** Có thể, nếu value khớp người thật hoặc provider dùng production endpoint. Bảo vệ bằng mock/sandbox transport, test-owned recipients, network/credential isolation và explicit no-real-dispatch.

**Câu 3:** Tại sao seed cố định không thay môi trường cô lập?

**Trả lời:** Seed chỉ làm values có thể tái lập, không ngăn seeder truy cập production DB, vendor, S3 bucket hay send real notifications.

**Câu 4:** Nếu LLM tạo synthetic dataset và không có email, có an toàn công bố không?

**Trả lời:** Chưa chắc. Phải xem prompt/training source, generated content, rare links, external processor, model memorization và recipient. LLM output không là chứng nhận anonymous.

**Câu 5:** Test APM không tìm thấy fake secret marker nghĩa mọi logs đã an toàn?

**Trả lời:** Chỉ pass trên sinks/versions/cases quan sát được. Đường lỗi khác, CI artifacts, vendor archives và production configuration còn phải review.

**Câu 6:** Một test dataset hoàn toàn rule-based có cần GDPR-like privacy attack assessment như generator fit trên production không?

**Trả lời:** Không nên áp máy móc cùng threat model: rule-only không có training records để memorize, nhưng vẫn cần provenance, real credentials/recipients/copy review. Nếu không dùng dữ liệu cá nhân thật, tập trung kiểm soát accidental leakage và operational isolation.

### 36.6. Rubric đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Source provenance | Có bằng chứng fixtures không lấy từ production records |
| Minimality | Chỉ fields và records thực sự cần |
| Schema/relations | FK/tenant/state/time invariants đúng |
| Reproducibility | Seed/clock/generator version/scenario rõ |
| Test utility | Có assertions meaningful cho positive và negative |
| Security | Auth/tenant/secret/export/logging paths được test |
| External safety | No real dispatch, approved sandbox endpoints |
| Lifecycle | Seed/reset/retention/copy cleanup có evidence |
| AI/statistics | Privacy/fidelity/utility tách biệt nếu fit từ real data |
| Reporting | Known gaps và scope không bị che giấu |

## 37. Sai lầm thường gặp

| Sai lầm | Vì sao không đúng | Cách cải thiện |
|---|---|---|
| “Đổi tên thành test_data.csv là synthetic.” | Provenance không đổi | Xác minh nguồn tạo |
| “Mask name/email thì không còn dữ liệu thật.” | Các trường khác vẫn linkable | Production-derived review |
| “Faker sinh gì cũng không thể là người thật.” | Collision/real recipients có thể | Reserved/test-owned namespaces |
| “Test phone nhìn giả nên SMS sẽ vô hại.” | Provider có thể gửi thật | Mock/sandbox/no egress |
| “Dùng production DB cho test nhanh hơn.” | Side effects/PII risk | Isolated DB |
| “Chỉ cần một biến TEST_MODE=true.” | Caller có thể tự set/misconfigure | Identity/resource guardrails |
| “Testcontainers tự chặn mọi production API.” | App vẫn có external clients | All integration endpoints isolated |
| “Cùng seed thì luôn cùng output mọi version.” | Generator/order/clock changes | Version pinning |
| “Random mỗi lần tốt vì tạo nhiều coverage.” | Flaky/repro khó | Capture seed and canonical scenarios |
| “Fake dataset càng nhiều cột càng tốt.” | Overgeneration/privacy/maintenance | Purpose-driven projection |
| “Chỉ cần JSON hợp schema.” | Business/FK/state có thể sai | Semantic validation |
| “Sinh status ngẫu nhiên độc lập.” | Invalid trajectories | State-machine generator |
| “Chạy 1 triệu rows = test đầy đủ.” | No edge/security assertions | Scenario coverage |
| “Tất cả cases happy path là đủ.” | Missing retries/errors/auth | Negative tests |
| “High branch coverage chứng minh bug-free.” | Coverage không đo correctness | Mutation/property tests |
| “Performance synthetic pass nghĩa production SLO pass.” | Env/workload khác | Scoped perf evidence |
| “Uniform random phản ánh traffic thật.” | Skew/hot tenants bị bỏ | Workload profiles |
| “AI sinh dữ liệu thì không có training PII.” | Prompt/model có thể leak | Provenance/privacy review |
| “Không exact-copy nghĩa không thể tái nhận diện.” | Near/attribute/membership attacks | Contextual attack assessment |
| “Có privacy score cao là anonymous.” | Metric/attacker assumptions | Disclosure review |
| “Noise bất kỳ là differential privacy.” | Thiếu formal mechanism/accountant | Vetted DP process |
| “Record-level DP chắc bảo vệ user nhiều orders.” | Contribution per-user khác | Protected unit review |
| “Synthetic rule-only cần fit trên production để trông thật.” | Không cần cho nhiều tests | Simple rule-based first |
| “Synthetic output có thể public vô hạn.” | Data classes/business secrets vẫn có | Output classification |
| “Model weights chỉ là code.” | Có thể memorization | Artifact governance |
| “Sandbox vendor không lưu payload.” | Terms/backups/logs khác nhau | Provider review |
| “No real email vì dùng @example.test.” | Network còn có thể dispatch | Mock transport/no egress |
| “Fake order có thể gọi payment production.” | Real side effect | Test-only credentials/endpoints |
| “Seeder có quyền DROP trong shared DB.” | Destructive risk | Scoped test resource |
| “TRUNCATE CASCADE luôn an toàn cho cleanup.” | Có thể mất dữ liệu khác | Verified test-only DB |
| “CI xanh nghĩa không có PII.” | Scanner/coverage giới hạn | Provenance plus guards |
| “Fixture trong Git xóa đi là xóa hẳn.” | History/clones/caches còn | Incident/copy remediation |
| “Logs chỉ là metadata.” | DTO/bind/token có thể lọt | Structured allowlist |
| “Test marker là cờ bypass access policy.” | Caller có thể tự gắn | Trusted environment identity |
| “Dữ liệu đã synthetic nên retention không cần.” | Artifacts/copies/governance | Bounded lifecycle |
| “Cleanup một table là xong.” | Volumes/queues/CI/vendor copies | Copy graph + verification |
| “AI support test được đọc full production CRM.” | Tool privileges quá rộng | Scoped synthetic context |
| “DR test cần production backup.” | Có thể dùng synthetic phục hồi | Synthetic-first DR drills |
| “Test RLS với DB admin đủ.” | Owner/superuser bypass | Actual runtime role tests |
| “API 403 nghĩa không có side effect.” | Cache/log/export có thể leak | E2E negative assertions |
| “Không thấy leak trong một sink nghĩa toàn hệ sạch.” | Coverage gaps | Evidence-based scope |
| “Synthetic data không cần owner.” | Chưa ai quản lý fixtures/TTL | Registry/ownership |
| “Generator mới không cần regression review.” | Data distribution/rules đổi | Versioned contracts/tests |
| “Output có tên giả nên có thể dùng ngoài purpose.” | Use/recipient restriction vẫn có | Purpose-based governance |

## 38. Lộ trình triển khai Synthetic-first cho phát triển và kiểm thử

### 38.1. Giai đoạn 0 — Inventory và xác định rủi ro

- Liệt kê test datasets/seeds/fixtures và provenance.
- Xác định sản phẩm/đường kiểm thử cần gì.
- Ghi source production-derived/unknown, owners và locations.
- Phát hiện external connectors, CI artifacts, snapshots và vendor sandboxes.
- Đánh giá khả năng tiếp cận prod secrets/accounts từ test runner.

### 38.2. Giai đoạn 1 — Chính sách và data contracts

- Mặc định rule-based/handcrafted synthetic không dùng production.
- Tạo fixture registry và classification/provenance fields.
- Domain invariants, schema version, scenario refs.
- Generator/seed/fixed clock specification.
- External dispatch/CI/retention restrictions.
- Policy ngoại lệ production-derived rõ ràng.
- Review khi AI/generator training source thay đổi.

### 38.3. Giai đoạn 2 — Hạ tầng và factory

- Isolated test database/accounts/queues/buckets.
- Scoped workload identities và network egress.
- Test factory/builders và seed SQL.
- Testcontainers/integration pipeline.
- Mock/sandbox payment/email/carrier/AI endpoints.
- Fixture versioning và validation scripts.
- Artifact retention/access.
- Audit safe metadata.

### 38.4. Giai đoạn 3 — Synthetic pilot

- 10 canonical business scenarios.
- 10 security negative scenarios.
- 10 failure/retry/retention scenarios.
- 1 controlled load profile nếu cần.
- Test no production outbound.
- Test provenance/secret scan.
- Test cleanup/restore.
- Document coverage and gaps.

### 38.5. Giai đoạn 4 — Thay thế legacy fixtures

- Quarantine old production-derived datasets.
- Extract business rules/edge cases mà không nhân bản PII.
- Build equivalent synthetic regression.
- Cut over tests.
- Cleanup historical exports/Git/CI/vendor copies theo policy.
- Record unverified targets.
- Prevent new production dumps in future pipelines.

### 38.6. Giai đoạn 5 — Continuous governance

- Review new schema/field/tenant/use-case.
- Monitor generator version/drift.
- Audit CI access/retention and external sandbox.
- Update security/negative coverage.
- Review synthetic model privacy if source fitted.
- Run periodic backup/restore and incident drills.
- Retire fixtures not used and outdated test data stores.

### 38.7. Definition of Done

Một synthetic test data pipeline có thể được xem hoàn tất trong **scope đã kiểm thử** khi:

1. Purpose và data contract rõ.
2. Generator/input provenance kiểm chứng được.
3. Không cần/copy production records khi use case không đòi hỏi.
4. Labels, tenant IDs, recipients và no-prod-credentials được enforce.
5. Fixture đáp ứng schema/FK/business invariants.
6. Canonical tests reproducible với seed/clock/version.
7. Edge/negative cases có assertions, không chỉ records.
8. Actual environment identity/network/sandbox routes đã test.
9. Logs/CI/files/queues không có raw sensitive content trong phạm vi kiểm.
10. Retention/reset/deletion/restore có evidence.
11. Synthetic generator học từ real data (nếu có) được privacy/utility review độc lập.
12. Known unknowns/legacy copies được báo rõ, không tuyên bố đã xử lý hết nếu chưa có bằng chứng.

## 39. Checklist triển khai và review

- [ ] Xác định purpose của từng test suite và nhóm người được xem.
- [ ] Ưu tiên handcrafted/rule-based data không dùng production records.
- [ ] Không lấy sample production rồi tự gọi là synthetic.
- [ ] Phân biệt synthetic, masked production, pseudonymized và anonymized.
- [ ] Mọi fixture có owner, source/provenance, classification và version.
- [ ] Unknown-provenance fixtures được quarantine/review, không auto-share.
- [ ] Không copy customer names/phones/addresses hoặc account IDs thật khi không cần.
- [ ] Trường test ID dùng namespace riêng, không chỉ trông cậy vào randomness.
- [ ] Email/test recipients dùng reserved/test-owned domains, no real dispatch.
- [ ] Payment/email/SMS/carrier services dùng mock/sandbox đúng credentials.
- [ ] CI/test runner không có production DB/API credentials ngoài ngoại lệ được quản trị.
- [ ] Test database/buckets/queues/volumes tách khỏi production.
- [ ] Seeder fail-fast nếu target không thuộc approved test environment.
- [ ] Không cho test cleanup chạy destructive commands ở shared production resources.
- [ ] Data contract rõ fields/rows/relationships/state/time constraints.
- [ ] Không tự sinh thêm fields không cần cho test purpose.
- [ ] Test tenant scope, composite keys và referential integrity.
- [ ] Test normal/invalid/out-of-order/duplicate/late/retention cases.
- [ ] Tách valid fixtures và invalid fixtures với expected results rõ.
- [ ] Có fixed clock và explicit timezone cho tests thời gian.
- [ ] Seed và generator version được pin để tái lập lỗi.
- [ ] Random fuzzing ghi failing seed và minimal counterexample.
- [ ] Parallel tests tách schema/namespace/state để tránh interference.
- [ ] Test factory/builder không nằm trong production artifacts ngoài chủ đích.
- [ ] API contracts và output serialization được validate.
- [ ] CSV/JSON/Parquet metadata không chứa unwanted data.
- [ ] Test schema drift thêm sensitive field bị reject ở export.
- [ ] Test security bằng actual actor/tenant DB role, không chỉ mocked repository.
- [ ] RLS/owner/BYPASSRLS/connection pool context được kiểm khi phù hợp.
- [ ] API deny không tạo unauthorized cache/export/log/notification side effects.
- [ ] Có property-based/metamorphic assertions cho các invariants quan trọng.
- [ ] Performance synthetic profile có skew/hotspot/volume theo workload.
- [ ] Không tuyên performance/fairness production chỉ từ synthetic results.
- [ ] Nếu generator fit trên real source: purpose/access/training environment được review.
- [ ] Nếu generator fit trên real source: model artifact/output classification riêng.
- [ ] Nếu generator fit trên real source: exact/near-copy và inference attacks được đánh giá.
- [ ] Nếu sử dụng DP: protected unit/ε/δ/accountant/contribution bounds có bằng chứng.
- [ ] Không gọi arbitrary noise là differential privacy.
- [ ] LLM-generated fixtures dùng schema/rules đã duyệt, không raw support tickets.
- [ ] AI tools không có arbitrary SQL production access vì một test prompt.
- [ ] Logs/traces/metrics/CI artifacts không chứa fake secret marker hay real credentials.
- [ ] DLP/secrets scanning được bổ sung bằng provenance và code review.
- [ ] Scanner alert không lặp raw secret/PII.
- [ ] Có synthetic markers để kiểm tra unexpected sinks, nhưng không dùng chúng thay auth.
- [ ] External SaaS sandbox/recipient/region/retention có owner và policy.
- [ ] No unexpected HTTP redirect/webhook/notification endpoints.
- [ ] Test artifacts/screenshots/CI caches có TTL và permissions.
- [ ] Test DB/container volumes/temp objects được cleanup sau runs.
- [ ] Backup/DR synthetic restore test reapply deletion/permission ledgers.
- [ ] Historical production-derived fixtures và Git/CI/vendor copies được inventory.
- [ ] Legacy fixtures được thay bằng synthetic rồi remediated theo policy.
- [ ] Incident runbook cho real data/secret trong test env đã có.
- [ ] Evidence per test/target phân biệt PASS/FAIL/UNVERIFIED.
- [ ] Test coverage có cả correctness, security, privacy, lifecycle và operations.
- [ ] New source/schema/model/recipient/region changes trigger review.
- [ ] Không tuyên bố “100% anonymous”, “no data leak” hoặc “deleted everywhere” khi chưa có scope evidence.

## 40. Tổng kết: dữ liệu giả phải kiểm thử được rủi ro thật, không mang theo dữ liệu thật

Để thiết kế **Synthetic test data** hiệu quả, hãy hỏi sáu câu:

1. **Why:** Bài test cần xác minh chức năng/rủi ro nào?
2. **What:** Schema, rows, fields, constraints, edge cases và distributions **tối thiểu** là gì?
3. **Where from:** Dữ liệu được tạo từ rules, handcrafted fixtures hay được fit từ production? Có provenance và classification đáng tin không?
4. **How:** Seed/clock, factory, relational/state validation, environment isolation và external sandbox guards vận hành thế nào?
5. **What can leak:** Có thể xuất hiện PII, credential, linked identity, memorized training row, logs, CI artifact hoặc SaaS copy không?
6. **Proof and lifecycle:** Có test đúng behavior, output privacy/utility, cleanup, retention, restore và reporting gaps theo scope không?

**Ghi nhớ:** **Synthetic test data không phải bản sao production đổi tên hoặc che vài cột**. Với phần lớn bài học về Spring Boot, PostgreSQL, security, analytics và data minimization, **dữ liệu rule-based với test-only IDs, fixed clock, domain invariants và named negative scenarios** vừa an toàn hơn vừa dễ tái hiện. Khi cần fidelity cao bằng generator học từ dữ liệu thật, phải quản trị **nguồn training, model artifact và output** riêng, kiểm tra rủi ro privacy độc lập với chất lượng thống kê. Luôn giữ **dev/test tách production, mock/sandbox external integrations, kiểm soát logs/CI/backup/retention**, và chỉ báo hoàn tất cho các **đường kiểm thử và bản sao đã xác minh**, không dùng từ “synthetic” để miễn đánh giá phân loại, mục đích hoặc vòng đời dữ liệu.









