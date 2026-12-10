# Khảo sát tập dữ liệu khách hàng, đơn hàng và thanh toán có lỗi

Một báo cáo thanh toán có thể cho thấy **tổng tiền đã thu khớp tổng đơn hàng**, nhưng vẫn có khách hàng trùng mã, đơn hàng tham chiếu người không tồn tại, thanh toán được ghi nhận cho đơn ở trạng thái DRAFT, dữ liệu thời gian sai và khoản thanh toán muộn phát sinh sau khi báo cáo được chốt. Nếu chỉ đếm tổng số dòng hoặc kiểm cột có đúng kiểu hay không, các sai sót này rất dễ bị bỏ qua. Ngược lại, nếu cộng tất cả phát hiện lỗi để gọi là “số giao dịch sai”, một giao dịch có nhiều lỗi sẽ bị đếm nhiều lần.

Bài **“Khảo sát tập dữ liệu khách hàng, đơn hàng và thanh toán có lỗi”** thuộc chương **Thực hành tổng hợp** của module **DATA_QUALITY**. Đây là một bài thực hành có thể đọc độc lập, xây từ **ba tập dữ liệu giả lập Customer – Order – Payment** và đi qua toàn bộ chu trình: hiểu nguồn, lập hồ sơ dữ liệu (*data profiling*), phân biệt sai kiểu với sai nghiệp vụ, đo sáu chiều chất lượng, kiểm quan hệ tham chiếu, đối soát đa bảng, xử lý lỗi, phát cảnh báo, đánh giá lại và công bố số liệu có nguồn gốc. Người học có ví dụ PostgreSQL và Java 17, bài tập tự làm với đáp án, các bất biến kiểm thử và checklist.

> **Nguyên tắc cốt lõi:** Một tập dữ liệu chỉ được đánh giá đáng tin khi ta xác định được **đơn vị đếm (grain), phạm vi nguồn, định nghĩa đúng của từng quy tắc, nguồn tham chiếu có thẩm quyền, kỳ thời gian, trạng thái phép kiểm và cách xử lý các kết quả chưa biết**. Một câu lệnh SQL trả về 0 lỗi không tự chứng minh data quality tốt nếu phép kiểm đã bỏ sót dữ liệu hoặc chưa chạy được.

Tất cả mã khách hàng, đơn hàng, thanh toán và số tiền trong bài **đều do bài học tạo ra**, không phải thông tin thật. Kỳ dữ liệu minh họa là **ngày 09/12/2026 theo `Asia/Ho_Chi_Minh`**. Các ngưỡng, quy tắc và trạng thái mô phỏng dùng cho thực hành, không phải quy định chung của một hệ thống thanh toán thực. Mã SQL/Java là tài liệu học tập; **không được coi đã thực thi và kiểm thử ở bước viết nội dung STEP 4**.

## 1. Mục tiêu học tập và sản phẩm đầu ra

Sau bài, người học có thể:

1. Giải thích quan hệ dữ liệu **Customer (1) → (n) Order (1) → (n) Payment**, phân biệt một thực thể với một dòng nguồn hoặc một lần giao message.
2. Xác định nguồn, schema, khóa nghiệp vụ, **physical/logical grain**, phạm vi nghiệp vụ và điều kiện chốt tập dữ liệu.
3. Bảo quản raw values và provenance trước khi chuẩn hóa, ép kiểu, khử trùng lặp hoặc sửa dữ liệu.
4. Khảo sát **số dòng, NULL/blank, distinct count, frequency, min/max, range, outlier, trạng thái, phân phối, thời gian và số bản ghi trùng**.
5. Phân biệt **lỗi hiện diện**, **lỗi biểu diễn/chuyển kiểu**, **lỗi nghiệp vụ**, **lỗi tham chiếu**, **xung đột đa bản ghi** và **lỗi thực thi phép kiểm**.
6. Viết PostgreSQL dùng `COUNT FILTER`, `GROUP BY`, `NULLIF`, `NOT EXISTS`, `LEFT JOIN`, `ROW_NUMBER`, `LATERAL` và các kiểu thời gian/số tiền phù hợp.
7. Phân biệt **không có parent vật lý**, **parent INACTIVE**, **parent không có ngày hợp lệ**, **parent trùng** và **lookup UNKNOWN** vì nguồn chuẩn chưa hoàn tất.
8. Kiểm các điều kiện của một Order: status, customer ID, amount, currency, thời điểm và chronology với Customer.
9. Phân biệt **payment deliveries**, **logical payments**, **settled/payment-success events** và các lần FAILED/REFUNDED; tránh nhân số tiền do JOIN.
10. Đối soát một đơn hàng trả nhiều lần, khoản thanh toán muộn, đơn có bản ghi trùng và giao dịch chưa xác minh.
11. Tính chỉ số **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** với tử/mẫu, scope và evaluation coverage minh bạch.
12. Giải thích vì sao kiểm tra định dạng/tham chiếu thành công **chưa xác nhận độ chính xác thực tế** nếu thiếu nguồn sự thật độc lập.
13. Viết Java 17 sử dụng immutable `record`, `long`, `Instant`, `OffsetDateTime`, kết quả chuyển đổi có cấu trúc và sổ findings.
14. Phân loại **PASS / FAIL / UNKNOWN / NOT_EVALUATED / CHECK_ERROR** theo từng rule, không dùng một boolean chung.
15. Thiết kế quarantine, approved correction, idempotent replay, re-evaluation và publication với version.
16. Tạo dashboard gồm số lượng lỗi **theo chiều**, **theo rule**, **theo thực thể** và **độ phủ đánh giá**, không đếm trùng.
17. Đưa ra runbook triage cho nhóm nguồn, parser, customer reference, thanh toán, tính kịp thời và pipeline.
18. Giải bộ bài tập độc lập và xây golden tests chống false PASS do trùng dữ liệu, sai tenant, sai thời gian hoặc dữ liệu chưa chốt.

**Sản phẩm đầu ra của bài thực hành** là một bộ **data-profile report + rule/evidence ledger + reconciliation report + action plan**. Khi áp dụng thật, bốn sản phẩm này phải dùng cùng source snapshots và rule policy version.

## 2. Mô hình nghiệp vụ và đơn vị đếm

### 2.1. Quan hệ Customer → Order → Payment

~~~mermaid
flowchart LR
 C["Customer\ncustomer_id"] -->|"1:n (logical)"| O["Order\norder_id, customer_id"]
 O -->|"1:n (logical)"| P["Payment\npayment_id, order_id"]
 C --> R["Customer master/profile"]
 O --> V["Order validation"]
 P --> S["Payment status and settlement"]
 R --> D["Referential & chronology"]
 V --> D
 S --> T["Reconciliation and reporting"]
 D --> T
 T --> F["DQ findings & metrics"]
~~~

**Customer** biểu diễn một khách hàng trong phạm vi một nguồn định danh. **Order** là cam kết mua hàng có thể được trả nhiều đợt. **Payment** là một sự kiện trả tiền hoặc thay đổi trạng thái trả tiền, không đồng nghĩa mỗi dòng là khoản tiền đã quyết toán.

Trong production, khóa thật có thể là **`(tenant_id,identity_namespace,customer_id)`**, **`(tenant_id,source_system,order_id,order_version)`** và **`(tenant_id,payment_id,source_version)`**. Fixture đơn giản hóa bằng một tenant `T1`, một namespace và một snapshot cố định để tập trung vào kỹ thuật.

### 2.2. Bốn loại grain không được hoán đổi

| Grain | Khóa trong ví dụ | Đo điều gì? |
|---|---|---|
| **Physical Customer row** | `customer_row_id` | Số dòng nguồn Customer, kể cả trùng |
| **Logical Customer** | `customer_id` đã chuẩn hóa + namespace | Một customer identity; có thể ambiguous khi hai dòng cùng ID |
| **Physical Order row** | `order_row_id` | Số dòng nguồn Order, kể cả exact duplicate |
| **Logical Order** | `order_id` theo tenant/source | Một Order; chỉ được canonicalize khi đủ evidence |
| **Physical Payment row/delivery** | `payment_row_id` | Số dòng giao nhận, kể cả duplicate delivery |
| **Logical Payment** | `payment_id` và source version | Một thanh toán logic, không tự nhân tiền |
| **Rule finding** | `(entity,rule,policy,generation)` | Một vi phạm quy tắc cụ thể |
| **Affected entity** | distinct logical identity | Số thực thể bị ảnh hưởng bởi ≥1 rule |

Một Order có **hai Payment SUCCESS** không phải tự động lỗi uniqueness: trả nhiều lần là tình huống hợp lệ theo business contract. Nhưng **hai bản giao nhận cùng payment ID và payload giống hệt** là duplicate physical deliveries; nếu cộng cả hai sẽ làm sai doanh thu. Một **Customer có hai dòng cùng customer ID nhưng email khác nhau** là identity conflict, không thể arbitrarily chọn `LIMIT 1` rồi tuyên bố dữ liệu sạch.

### 2.3. Scope và kỳ nghiệp vụ của bài

- `tenant_id='T1'`; thời gian báo cáo `business_day=2026-12-09` theo `Asia/Ho_Chi_Minh`.
- Order **eligible** cho kiểm doanh thu đơn hàng là những Order có `status='CONFIRMED'`. Các Order `DRAFT`/`CANCELLED` vẫn phải được lưu để kiểm **phát sinh Payment SUCCESS trên trạng thái không đủ điều kiện**.
- Customer được ghi nhận là `ACTIVE` hoặc `INACTIVE`; Order CONFIRMED phải tham chiếu **đúng một** Customer ACTIVE tại thời điểm Order xảy ra. Với dữ liệu raw Customer có time invalid, không được tự đánh PASS điều kiện as-of.
- Payment có trạng thái `SUCCESS`, `FAILED`, `REFUNDED`. Chỉ SUCCESS đã được authority đối chiếu mới được dùng làm settled amount production; fixture **giả định SUCCESS là paid signal để thực hành**, không chứng minh bank settlement.
- Amount dùng **VND nguyên** trong bài, có thể parse bằng signed `BIGINT/long` nhưng amount của CONFIRMED Order và SUCCESS Payment phải **>0**.
- Currency chỉ cho phép **VND** trong data product ví dụ. Một USD amount vẫn có thể parse thành số nhưng sai rule của feed.
- Payment deadline minh họa là **≤10 phút sau order_at**, tính bằng `Instant`. Khoản thanh toán sau deadline được ghi `LATE_AFTER_SLA`; chính sách có cho nhận và restate hay không là quyết định khác.
- Raw source snapshots được giả định **CLOSED** cho ba tập fixture. Nếu production chưa CLOSED hoặc coverage chưa đủ, **phát hiện “không tồn tại” không được chốt FINAL**.

### 2.4. Phân biệt thời điểm

| Time | Ý nghĩa |
|---|---|
| `customer_created_at` | Khi Customer có hiệu lực/được tạo theo contract |
| `order_at` | Khi Order phát sinh |
| `payment_at` | Khi Payment thực hiện/được ghi nhận nghiệp vụ |
| `received_at` | Khi nguồn được pipeline nhận; có thể khác event-time |
| `evaluated_at` | Khi DQ rule chạy |
| `source_closed_at` | Khi publisher xác nhận nguồn đủ |
| `correction_recorded_at` | Khi một thay đổi được ghi vào hệ kiểm toán |

Một Order tạo trước ngày Customer tồn tại **có thể là quan hệ thời gian sai** dù Customer row hiện nay tồn tại. Một Payment đến muộn sau kỳ đóng có thể phải lưu bằng **correction generation**, không được sửa giờ gốc thành giờ nhận để né SLA.

## 3. Tổng quan ba tập raw dữ liệu của tình huống

**Khối dữ liệu cố định (golden fixture): 12 Customer rows, 18 Order rows và 23 Payment rows.** Có các lỗi cố ý được cài vào để người học phải khám phá bằng profiling, không được cho trước outcome như thể đã có bảng dữ liệu sạch.

| Tập | Số dòng vật lý | Khóa business | Những điều cần tìm |
|---|---:|---|---|
| `customer_raw` | **12** | `customer_id` | ID blank; duplicate conflicting ID; email null/bad; country invalid; created_at không parse; parent inactive/created after order |
| `order_raw` | **18** | `order_id` | Exact duplicate; customer missing/orphan/ambiguous; amount sai kiểu/âm/0; USD; time invalid; DRAFT/CANCELLED |
| `payment_raw` | **23** | `payment_id` | Exact duplicate delivery; FAILED/REFUNDED khác SUCCESS; amount invalid; SUCCESS âm/0; orphan payment; trả cho DRAFT; split payment và late payment |

Không cố tạo mỗi lỗi vào một bản ghi riêng hoàn toàn: một khách hàng có email sai vẫn có thể được Order tham chiếu; một Order có lỗi customer ref vẫn có thể xuất hiện ở Payment; một Payment có tham chiếu đúng Order chưa chứng minh Order hợp lệ. **Các findings được phép overlap**, nên các metric tổng hợp phải dùng đúng grain/denominator.

## 4. Tập Customer: 12 dòng và các dấu hiệu cần khám phá

Bảng dưới hiển thị chính xác dữ liệu sẽ được nạp vào PostgreSQL ở phần thực hành. Các email dùng miền giả lập `example.test`.

| Raw row | customer_id | email | country | status | created_at (giờ +07, trừ nơi ghi khác) |
|---|---|---|---|---|---|
| C01 | CU001 | an@example.test | VN | ACTIVE | 01/12 08:00 |
| C02 | CU002 | binh@example.test | VN | ACTIVE | 02/12 08:00 |
| **C03** | CU003 | `chi.example.test` | VN | ACTIVE | 03/12 08:00 |
| **C04** | CU004 | dung@example.test | VN | **INACTIVE** | 03/12 08:00 |
| **C05** | CU005 | **SQL NULL** | VN | ACTIVE | 03/12 09:00 |
| **C06** | CU006 | em@example.test | **XX** | ACTIVE | 03/12 10:00 |
| **C07** | CU007 | phuong@example.test | VN | ACTIVE | 04/12 08:00 |
| **C08** | CU007 | **phuong2@example.test** | VN | ACTIVE | 04/12 08:00 |
| **C09** | CU008 | gia@example.test | VN | ACTIVE | **2026-02-30 09:00** (ngày không tồn tại) |
| C10 | CU009 | han@example.test | VN | ACTIVE | 05/12 08:00 |
| **C11** | **ba dấu cách** | noid@example.test | VN | ACTIVE | 05/12 09:00 |
| **C12** | CU010 | kiet@example.test | VN | ACTIVE | **10/12 08:00** |

Kết quả profiling cơ bản cần khám phá:

- **12 physical rows**, **1 blank Customer ID**, **11 dòng có ID nonblank**.
- Có **10 distinct customer IDs nonblank** (`CU001–CU010`), và **1 key CU007 xuất hiện 2 lần**. Không được tùy ý lấy C07 hoặc C08 để tạo một “Customer sạch”.
- **1 email missing** (C05) và **1 email không đạt regex đơn giản của fixture** (C03). Đây là hai loại finding khác nhau.
- **1 country outside allowlist `{VN}`** (C06). Không kết luận người dùng quốc tịch/cư trú thực sự sai nếu business policy không phải VN-only.
- **1 customer_created_at không parse được** (C09); không tự gán ngày tháng khác.
- C12 có timestamp hợp lệ nhưng xảy ra **sau** thời gian Order ORD015 tham chiếu CU010; đó là **cross-entity chronology** chứ không phải date parsing error.
- `INACTIVE` của C04 là một trạng thái đã hiểu được về domain; lỗi chỉ xuất hiện khi business rule yêu cầu **ACTIVE at order time**.

**Câu hỏi profiling:** Trong 12 dòng này, số “khách hàng thật” là 12, 11 hay 10? **Không đủ chứng cứ để kết luận.** Có 10 distinct **nonblank IDs**, nhưng CU007 là identity conflict; một ID có thể sai gán cho hai người, hoặc một người có email cập nhật. Chỉ MDM/source authority mới quyết định có một hay nhiều logical entities.

## 5. Tập Order: 18 dòng và một exact duplicate

Mỗi Order có `order_row_id`, `order_id`, `customer_id`, `order_at_text`, `gross_amount_text`, `currency`, `order_status`. Nếu không ghi khác, currency là VND, status CONFIRMED và order time thuộc ngày 09/12/2026 theo +07.

| Raw row | order_id | Customer | Order time (+07) | Gross amount text | Status/currency | Dấu hiệu |
|---|---|---|---|---|---|---|
| O01 | ORD001 | CU001 | 09:00 | 120000 | CONFIRMED VND | Tình huống chuẩn |
| O02 | ORD002 | CU002 | 09:10 | 250000 | CONFIRMED VND | Cho phép split payment |
| O03 | ORD003 | CU003 | 09:20 | 70000 | CONFIRMED VND | Customer email invalid, ref vẫn tồn tại |
| **O04** | ORD004 | CU004 | 09:30 | 80000 | CONFIRMED VND | Customer INACTIVE |
| **O05** | ORD005 | **CU999** | 09:40 | 99000 | CONFIRMED VND | Customer physical orphan |
| **O06** | ORD006 | **blank** | 09:45 | 50000 | CONFIRMED VND | Missing child key |
| **O07** | ORD007 | CU005 | 10:00 | **12x00** | CONFIRMED VND | Không parse được amount |
| **O08** | ORD008 | CU006 | 10:10 | **−500** | CONFIRMED VND | Parse được, amount không dương |
| **O09** | ORD009 | **CU007** | 10:20 | 50000 | CONFIRMED VND | Hai physical Customer versions/rows |
| **O10** | ORD010 | CU001 | 10:30 | 200000 | CONFIRMED **USD** | Wrong currency for VND feed |
| **O11** | ORD011 | CU002 | 10:40 | 300000 | **CANCELLED** VND | Ngoài confirmed population |
| **O12** | ORD012 | CU001 | **2026-02-30 12:00** | 40000 | CONFIRMED VND | Invalid date |
| **O13** | ORD013 | CU001 | 12:00 | **0** | CONFIRMED VND | Nonpositive amount |
| O14 | ORD014 | CU009 | 12:10 | 150000 | CONFIRMED VND | Bản gốc |
| **O15** | **ORD014** | CU009 | 12:10 | **150000** | CONFIRMED VND | **Exact duplicate** O14 |
| **O16** | ORD015 | **CU010** | 12:20 | 90000 | CONFIRMED VND | Customer created ngày 10/12 |
| **O17** | ORD016 | CU008 | 13:00 | 110000 | CONFIRMED VND | Parent created_at invalid |
| **O18** | ORD017 | CU001 | 14:00 | 100000 | **DRAFT** VND | Chưa đủ điều kiện nhận SUCCESS theo policy |

Trong **18 physical Order rows**, **16 có status CONFIRMED**, **2 ngoài scope** (ORD011 CANCELLED, ORD017 DRAFT). Có **17 distinct order_ids** toàn nguồn, và **15 distinct order_ids CONFIRMED** sau khi xem O14/O15 là exact duplicate physical rows. **Chỉ khử trùng theo bản ghi chính xác sau khi xác nhận source/version**, không `GROUP BY order_id MAX(amount)` để che trường hợp cùng key nhưng dữ liệu mâu thuẫn.

### 5.1. Các lỗi không được đếm thành cùng một nhóm

- ORD006 thiếu `customer_id`: **COMPLETENESS / MISSING_CHILD_KEY**.
- ORD005 `customer_id=CU999` nonblank, parent không tồn tại trong Customer snapshot CLOSED: **REFERENTIAL / ORPHAN_NO_PARENT**.
- ORD004 parent CU004 tồn tại nhưng `INACTIVE`: **PARENT_INACTIVE**, không phải physical orphan.
- ORD009 parent CU007 có **hai raw rows cùng identity**: **AMBIGUOUS_REFERENCE**, không chọn một bản tùy tiện.
- ORD007 `12x00`: **CONVERSION_ERROR**; không phát business finding “amount<=0”.
- ORD008 amount -500 và ORD013 amount 0: **BUSINESS_AMOUNT_NOT_POSITIVE** sau khi parse.
- ORD010 USD: currency là chuỗi hợp lệ, nhưng **BUSINESS_CURRENCY_NOT_ALLOWED**.
- ORD012 timestamp không tồn tại: **TIME_CONVERSION_ERROR**; không chấm timeliness khi chưa có `Instant`.
- ORD015 parent CU010 tạo sau Order: **CUSTOMER_CREATED_AFTER_ORDER**, còn timestamp tự nó hợp lệ.
- ORD016 Customer CU008 có date sai: **TEMPORAL_REFERENCE_NOT_EVALUATED**, không tự báo “Customer tạo sau Order” khi không biết created_at.

## 6. Tập Payment: 23 deliveries, nhiều trạng thái và một khoản đến rất muộn

Các bảng `Payment` lưu `payment_row_id` vật lý, `payment_id` nghiệp vụ, `order_id`, `payment_at_text`, `amount_text`, `currency` và `payment_status`. Dòng có thời gian ghi `09:05` nghĩa là `2026-12-09T09:05:00+07:00`, trừ chỗ ghi ngày riêng.

| Raw row | payment_id | order_id | Amount text | Time | Status | Mục đích kiểm |
|---|---|---|---:|---|---|---|
| P01 | PAY001 | ORD001 | 120000 | 09:05 | SUCCESS | Khớp |
| P02 | PAY002 | ORD002 | 100000 | 09:15 | SUCCESS | Trả lần 1 |
| P03 | PAY003 | ORD002 | 150000 | 09:18 | SUCCESS | Trả lần 2; cộng đúng 250000 |
| P04 | PAY004 | ORD003 | 70000 | 09:30 | SUCCESS | Order có customer email lỗi |
| P05 | PAY005 | ORD004 | 80000 | 09:35 | SUCCESS | Order tham chiếu INACTIVE |
| P06 | PAY006 | ORD005 | 99000 | 09:50 | SUCCESS | Order orphan customer |
| P07 | PAY007 | ORD006 | 50000 | 09:50 | SUCCESS | Order missing customer ID |
| P08 | PAY008 | ORD007 | 12000 | 10:05 | SUCCESS | Order gross amount invalid |
| **P09** | PAY009 | ORD008 | **−500** | 10:15 | SUCCESS | SUCCESS amount không dương |
| P10 | PAY010 | ORD009 | 50000 | 10:25 | SUCCESS | Customer ambiguous |
| **P11** | PAY011 | ORD010 | 200000 | 10:35 | SUCCESS **USD** | Currency outside VND feed |
| P12 | PAY012 | ORD012 | 40000 | 12:10 | SUCCESS | Order time invalid |
| **P13** | PAY013 | ORD013 | **0** | 12:05 | SUCCESS | SUCCESS amount bằng 0 |
| P14 | PAY014 | ORD014 | 150000 | 12:20 | SUCCESS | Bản thanh toán gốc |
| **P15** | **PAY014** | ORD014 | 150000 | 12:20 | SUCCESS | **Exact duplicate delivery** của P14 |
| P16 | PAY015 | ORD015 | 90000 | 12:25 | SUCCESS | Customer created next day |
| P17 | PAY016 | ORD016 | 110000 | 13:05 | SUCCESS | Parent created_at invalid |
| **P18** | PAY017 | **ORD017** | 100000 | 14:05 | SUCCESS | DRAFT Order nhận SUCCESS |
| **P19** | PAY018 | **ORD999** | 60000 | 14:30 | SUCCESS | **Payment orphan Order** |
| **P20** | PAY019 | ORD001 | **abc** | 09:07 | FAILED | Amount parse error, không là SUCCESS revenue |
| **P21** | PAY020 | ORD002 | **40000** | **10/12 10:00** | SUCCESS | **Late after SLA; may cause 40000 overpay** |
| P22 | PAY021 | ORD001 | 20000 | 09:08 | FAILED | Valid amount nhưng không là SUCCESS |
| P23 | PAY022 | ORD017 | 30000 | 14:15 | REFUNDED | Không cộng như SUCCESS |

Kết quả profiling thô:

- **23 physical Payment rows**, trong đó **20 SUCCESS**, **2 FAILED**, **1 REFUNDED**.
- Có **22 distinct payment_ids**; `PAY014` xuất hiện hai lần hoàn toàn giống nhau trong cùng source version. Sau khi xác nhận exact duplicate, có **19 logical SUCCESS payments**, không phải 20.
- Có **1 SUCCESS Payment không tìm thấy Order**: PAY018 → ORD999.
- Có **1 SUCCESS Payment trả cho Order DRAFT**: PAY017 → ORD017.
- Có **2 SUCCESS payments với amount không dương**: PAY009 (-500), PAY013 (0); là lỗi business, không phải parse.
- Có **1 SUCCESS payment thuộc USD trong VND-only feed**: PAY011.
- Có **1 payment amount text sai kiểu**: PAY019 `abc`, dù status FAILED. Việc amount của failed attempt có bắt buộc kiểm hay không tùy schema contract; fixture chọn kiểm conversion cho mọi payment amount có mặt.
- PAY020 thuộc Order ORD002 nhưng phát sinh **ngày hôm sau**, khoảng 24 giờ 50 phút sau Order; cần xét deadline/grace policy và correction. Không được tự biến tiền này thành doanh thu ngày 09/12 chỉ vì có Order ID hợp lệ.

### 6.1. Đừng cộng các dòng Payment mà chưa chốt grain

Với ORD014:

~~~text
Order ORD014:
  physical order rows       = 2 (O14, O15)
  logical order count       = 1 sau exact duplicate verification
Payment PAY014:
  physical payment rows     = 2 (P14, P15)
  logical SUCCESS payments  = 1
  confirmed amount          = 150000 VND
~~~

Nếu ghép Order raw trực tiếp với Payment raw theo `order_id`, ORD014 sẽ cho **2×2=4 dòng JOIN** và tổng amount `4×150000=600000`. Đó là **sai lầm fan-out**, không phải thực tế đã thu 600000. Cần canonicalization có audit **trước khi aggregate** hoặc dùng nguồn logical payment identities đáng tin.

### 6.2. Một Order có thể trả nhiều lần hợp lệ

ORD002 có PAY002 (100000) và PAY003 (150000), tổng **250000 VND**, bằng `gross=250000`. Đây là split payment hợp lệ theo policy. PAY020 (40000) ngày 10/12 là **một SUCCESS thêm sau SLA**. Nếu tính mọi success theo current snapshot, tổng **290000** và lệch **+40000** so gross. Nếu báo cáo “đã thanh toán đúng SLA” tại 09/12, chỉ 250000 được tính **đúng kỳ**; PAY020 cần một **late/correction finding** riêng, không ghi đè kết quả lịch sử âm thầm.

## 7. Phương pháp khảo sát không làm mất bằng chứng

### 7.1. Trình tự khuyến nghị

~~~mermaid
flowchart TD
 A["Source manifest + raw snapshots C/O/P"] --> B["Inventory & physical profiling"]
 B --> C["Schema / presence / representation checks"]
 C --> D["Typed fields + exact-duplicate analysis"]
 D --> E["Rule applicability and business validation"]
 E --> F["Reference joins with authority / as-of"]
 F --> G["Temporal + multi-record consistency"]
 G --> H["Payment reconciliation / source-of-truth"]
 H --> I["Metrics with grain and coverage"]
 I --> J["Findings / quarantine / incidents"]
 J --> K["Approved corrections + versioned re-evaluation"]
 K --> L["Publication + consumer ACK"]
~~~

**Bước 1 — Inventory.** Chốt tên data product, source/snapshot, expected rows, schema version, các partitions, business day và ownership. Không lấy `COUNT(*)` ở sink làm bằng chứng source đủ.

**Bước 2 — Raw profiling.** Đếm physical rows, phân phối values, distinct keys, NULL/blank, duplicate groups, thời gian raw, sample anomalies. Chưa xóa duplicate hay sửa text.

**Bước 3 — Parse và chuẩn hóa có version.** Dựng các typed fields (`BIGINT/long`, `TIMESTAMPTZ/Instant`), tách conversion errors khỏi domain failures. Không ép `"abc"` thành 0 hoặc `2026-02-30` thành ngày khác.

**Bước 4 — Quality rules trong cùng bảng.** Amount >0, currency VND, required keys, valid status và phạm vi reporting day. Rule nào thiếu typed input thì `NOT_EVALUATED_DEPENDENCY`.

**Bước 5 — Quality rules liên bảng.** Check `Order.customer_id→Customer` và `Payment.order_id→Order`, uniqueness, Customer ACTIVE, chronology, state transition, payment deadline và multi-payment sums. Không dùng một JOIN có fan-out để tính doanh thu.

**Bước 6 — Evidence ledger và metrics.** Một finding có rule/policy/source version/row key/field/reason, một affected logical entity có thể có nhiều findings. Metrics cần numerator/denominator và `not_evaluated/unknown`.

**Bước 7 — Repair và công bố.** Chỉ source owners sửa dữ liệu có chứng cứ; re-evaluate và đối soát downstream, lưu kết quả cũ và correction version.

### 7.2. Kỷ luật về số liệu

Có ba câu hỏi **khác nhau**:

1. **Tỷ lệ có vấn đề trên raw rows**: denominator là physical records, có thể bao gồm exact duplicate deliveries.
2. **Tỷ lệ có vấn đề trên logical entities**: denominator sau canonicalization đã được xác minh, không mặc định bằng raw rows.
3. **Tỷ lệ FAIL trong những records/rules đã đánh giá**: denominator là completed applicable checks, còn UNKNOWN/NOT_EVALUATED phải công bố coverage riêng.

Với `CU007`, distinct ID count chỉ có 1 nhưng hai physical customer rows có email khác nhau; **không được chọn một trong hai** và tuyên bố unique customer verified. Với `PAY014`, có thể collapse exact duplicate delivery khi source identity/version/hash bằng nhau và contract cho phép, nhưng phải giữ evidence có hai attempts.

### 7.3. Trường hợp UNKNOWN không đồng nghĩa FAIL

- Customer MDM chưa CLOSED ⇒ không kết luận `CU999` không tồn tại thực tế; chỉ “không thấy trong snapshot chưa đủ”.
- Order amount `12x00` ⇒ không biết value typed; chưa chấm numeric positivity.
- Customer created_at 30/2 ⇒ không biết chronology với Order, dù physical parent CU008 có tồn tại.
- Payment PAY020 đến sau kỳ chốt ⇒ cần late/correction policy trước khi gán cho period revenue.
- Rule execution timeout ⇒ không có data-quality outcome, cần CHECK_ERROR và gate phù hợp.

**Ngữ nghĩa UNKNOWN phải được giữ xuyên SQL, Java, alerting và dashboard.** Một hệ báo 100% PASS chỉ vì đã bỏ các trường hợp không thể kiểm chưa phải hệ đo chất lượng đáng tin.


## 8. Checklist profiling trước khi viết bất kỳ rule phức tạp nào

### 8.1. Khảo sát cấu trúc và tỷ lệ thiếu

Đối với từng dataset, người khảo sát cần ghi:

| Nhóm kiểm | Customer | Order | Payment |
|---|---|---|---|
| Physical rows | 12 | 18 | 23 |
| Có key null/blank? | C11 customer_id | O06 customer_id | Không có payment_id missing |
| Có duplicate identity? | CU007 2 physical rows | ORD014 2 physical rows | PAY014 2 deliveries |
| Có conversion errors? | C09 created_at | O07 amount; O12 time | P20 amount |
| Numeric bounds/ranges | Không có tiền | −500 đến 300000 trong values parseable | −500 đến 200000 trong values parseable, chưa tính USD semantics |
| Categorical status | ACTIVE/INACTIVE | CONFIRMED/CANCELLED/DRAFT | SUCCESS/FAILED/REFUNDED |
| Currency | Không áp dụng | VND/USD | VND/USD |
| Parent references | Identity master self-scope | Customer | Order |
| Cross-row invariants | Unique customer identity | Unique order ID, status chronology | Unique payment ID, aggregation by Order |
| Time business | Created_at | Order_at | Payment_at, deadline/late |
| Additional authority | CRM/MDM, identity verification | Contract/order service | Settlement ledger/PSP |

**Cảnh báo về min/max:** Giá trị nhỏ nhất/lớn nhất chỉ có nghĩa trên **tập đã parse được**, có đơn vị giống nhau và đã định nghĩa filter. Nếu lấy `min(gross_amount)` sau khi loại `12x00` mà không công bố conversion coverage, report có thể trông sạch giả. Không cộng USD và VND như cùng một đại lượng để tạo trung bình.

### 8.2. Thống kê theo domain thay vì một tỷ lệ chung

Với Customer, cần phân bố theo `country`, `status`, tỷ lệ email missing/invalid, distinct ID, source version và age. Với Order, kiểm amount by status, currency, customer key, order time, số lượng Order mỗi Customer và duplicate key. Với Payment, kiểm status, số lần trả mỗi Order, latency Order→Payment, currency, amount, orphan, refund và duplicate delivery.

**Ví dụ đối nghịch:** Một field `status` có 100% values parse được thành `String`, nhưng một dòng `SUCCESS` trong Payment lại tham chiếu Order `DRAFT`. Lỗi là **consistency giữa hai entities**, không phải failure của String parser.

### 8.3. Missing, zero, negative và invalid text

Cho `gross_amount_text`:

- `NULL`, `""`, toàn whitespace: **missing/blank**.
- `"12x00"`: **conversion/representation invalid**; không thể chấm `gross>0`.
- `"-500"` hoặc `"0"`: **typed value có thể tạo**, nhưng FAIL rule amount dương.
- `"300000"`: typed and positive, nhưng còn phụ thuộc currency, Order status và payment reconciliation.
- `"200000"` với currency USD: không được cộng vào VND revenue.
- `"9223372036854775808"` (tình huống mở rộng): cú pháp nguyên có thể đúng, nhưng tràn signed 64-bit; không biến thành business upper-limit FAIL chỉ bằng lỗi Long parser.

**Đo đếm theo lớp:** Nếu một Order có amount invalid, đó là **một Order chịu conversion finding**; các rule sử dụng amount có `NOT_EVALUATED_DEPENDENCY`. Nếu một Order có cả currency USD và Customer ID null, đó có thể là **hai findings độc lập**, nhưng vẫn một affected logical Order.

## 9. Quy tắc chốt dữ liệu và điều kiện không được tuyên bố PASS

### 9.1. Source manifest và khả năng đối soát

Giả định ba bảng raw đã được publisher chốt và có source snapshot IDs:

~~~text
CUSTOMER_SNAPSHOT = CUST-20261210-01 (CLOSED / EXHAUSTIVE)
ORDER_SNAPSHOT    = ORD-20261210-01  (CLOSED / EXHAUSTIVE)
PAYMENT_SNAPSHOT  = PAY-20261210-01  (CLOSED / EXHAUSTIVE)
BUSINESS_DAY      = 2026-12-09 Asia/Ho_Chi_Minh
RULE_POLICY       = DQ-INTEGRATED-V1
EVALUATION_RUN    = RUN-20261210-01
~~~

Đây là **nhãn giả định của fixture**, không phải bằng chứng production đã đóng. Trong hệ thật, mỗi manifest phải chứa **expected partitions, count/key coverage, close/watermark evidence và owner**.

Đặc biệt, nguồn Customer chưa CLOSED thì không thể xác nhận CU999 vĩnh viễn không tồn tại; nguồn Payment chưa CLOSED thì không thể kết luận Order không có Payment; một phần dữ liệu ingest thiếu sẽ gây **false missing**.

### 9.2. Ba tầng outcome cần giữ riêng

| Tầng | Các trạng thái ví dụ | Không được suy |
|---|---|---|
| **Parsing/representation** | `PARSED, MISSING, INVALID_TEXT, INVALID_DATE, OVERFLOW` | PARSED không là BUSINESS_PASS |
| **Data quality rule** | `PASS, FAIL, UNKNOWN, NOT_EVALUATED` | UNKNOWN không là FAIL/PASS |
| **Rule execution/publication** | `COMPLETED, TIMEOUT, PARTIAL, HOLD, PROVISIONAL, FINAL` | TIMEOUT không là dữ liệu sai |

Khi `Customer.created_at` invalid, `Order.customer_created_before_order` chưa thể có PASS/FAIL. Nhưng `Order.customer_id` có nonblank value và parent physical match, nên **physical reference presence** vẫn có evidence riêng.

### 9.3. Sơ đồ dependencies

~~~mermaid
flowchart TD
 R["Raw input"] --> N["Presence + lexical parsing"]
 N --> T["Typed values"]
 T --> B["Single-row business rules"]
 T --> X["As-of / chronology"]
 R --> K["Identity keys + source versions"]
 K --> J["Customer→Order→Payment joins"]
 J --> X
 B --> S["Payment status & currency"]
 J --> S
 S --> A["Paid sum by canonical Order"]
 A --> F["Reconciliation vs gross amount"]
 B --> F
 X --> G["DQ status & coverage"]
 F --> G
 G --> P["Publish / quarantine / correction"]
~~~

Khi parent rule chưa hoàn tất, chỉ các rules **phụ thuộc parent** bị UNKNOWN; các rules độc lập như amount text conversion vẫn có thể chạy. Tránh cả hai cực đoan: **ngừng mọi kiểm tra khi một field sai**, hoặc **chấm FAIL cho mọi rule dù thiếu đầu vào**.

## 10. Danh mục rule cho ca thực hành

| Rule ID | Dimension | Đơn vị | Predicate / ngữ nghĩa |
|---|---|---|---|
| `CUST-ID-REQ` | Completeness | Customer raw row | customer_id nonblank |
| `CUST-ID-UNIQUE` | Uniqueness | Customer business ID | Đúng một canonical identity per key |
| `CUST-EMAIL-REQ` | Completeness | Customer row | email required |
| `CUST-EMAIL-FMT` | Validity | Customer email có mặt | Meets approved format policy (không chứng minh mail tồn tại) |
| `CUST-COUNTRY` | Validity/domain | Customer row | country allowed theo source VN-only |
| `CUST-CREATED-PARSE` | Validity | Customer row | created_at có timezone, là ngày hợp lệ |
| `ORDER-ID-UNIQUE` | Uniqueness | Order business ID | Không có conflicting duplicate; exact retry được gắn lineage |
| `ORDER-CUST-REQ` | Completeness | CONFIRMED Order | Customer key nonblank |
| `ORDER-CUST-REF` | Referential | CONFIRMED Order with key | Có physical customer trong authoritative snapshot |
| `ORDER-CUST-ACTIVE` | Referential/business | Order with resolved parent | Parent ACTIVE tại order time |
| `ORDER-CUST-TIME` | Temporal consistency | Order + valid parent created_at | Customer created_at ≤ order_at |
| `ORDER-AMT-PARSE` | Validity | Order raw row | VND integer text → long/BIGINT |
| `ORDER-AMT-POS` | Business validity | CONFIRMED Order with typed amount | amount>0 |
| `ORDER-CURRENCY` | Business validity | CONFIRMED Order | currency VND |
| `ORDER-TIME-PARSE` | Validity | Order raw row | ISO offset timestamp hợp lệ |
| `PAY-ID-UNIQUE` | Uniqueness | Payment business ID | Mỗi logical payment chỉ một canonical payload/version |
| `PAY-ORDER-REF` | Referential | Payment with order_id | Có Order theo đúng key và snapshot |
| `PAY-ORDER-STATUS` | Consistency | SUCCESS Payment | Order đủ trạng thái nhận payment, ví dụ CONFIRMED |
| `PAY-AMT-PARSE` | Validity | Payment raw row | amount text parse được; không che FAILED |
| `PAY-AMT-POS` | Business validity | SUCCESS Payment with typed amount | amount>0 |
| `PAY-CURRENCY` | Business validity | SUCCESS Payment | currency VND |
| `PAY-TIME-PARSE` | Validity | Payment raw row | Timestamp với offset hợp lệ |
| `PAY-AFTER-ORDER` | Temporal consistency | Payment+Order time parsed | payment_at≥order_at, trừ chính sách ngoại lệ |
| `PAY-WITHIN-SLA` | Timeliness | SUCCESS + valid times | payment_at−order_at ≤10 phút |
| `ORDER-PAID-SUM` | Consistency/accuracy proxy | Confirmed logical Order | SUM SUCCESS VND canonical payments vs gross |
| `LEDGER-ACCURACY` | Accuracy | Payment + external authority | So amount/status với settlement ledger thật |
| `DQ-COVERAGE` | Evaluation completeness | Rule×eligible cohort | Completed checks / planned checks |

**Không thay `LEDGER-ACCURACY` bằng `ORDER-PAID-SUM`.** Hai bảng cùng do một producer sinh ra có thể khớp nhau nhưng cùng sai so với tiền thật; đó là consistency nội bộ, chưa là accuracy có authority độc lập.

### 10.1. Applicability và severity không áp cứng

`ORDER-AMT-POS` chỉ áp dụng cho CONFIRMED trong fixture. ORD011 CANCELLED không phải lỗi chỉ vì nó không có SUCCESS payments; ORD017 DRAFT là đối tượng của **rule trạng thái Payment**, không tính vào doanh thu confirmed. Việc một Order DRAFT có `gross_amount_text` vẫn có thể được profiling raw như các Order khác.

Các lỗi ảnh hưởng settlement, identity hoặc financial reporting có thể dẫn đến **HOLD/QUARANTINE** theo rủi ro. Email format sai có thể chỉ là warning, còn thiếu customer key của thanh toán cần xác minh danh tính có thể critical. Không suy severity chỉ từ số lỗi.

### 10.2. Phân biệt coverage và quality

Ví dụ với `ORDER-AMT-POS`: có 16 **physical CONFIRMED rows** nhưng hai row ORD014 là exact duplicate. Nếu đã hợp thức hóa 15 **logical CONFIRMED Orders**, có **14 order amounts parseable** và **1 conversion error** (ORD007), hai amounts **≤0** (ORD008, ORD013).

\[
\mathrm{AmountParseCoverage}=\frac{14}{15}\approx93{,}33\%.
\]

\[
\mathrm{NonPositiveAmongParsed}=\frac{2}{14}\approx14{,}29\%.
\]

\[
\mathrm{KnownPositiveAmongAllConfirmed}
=\frac{12}{15}=80\%.
\]

Ba tỷ lệ nói về **ba câu hỏi khác nhau**. Không chuyển ORD007 thành amount business FAIL vì chưa có số typed; không lấy mẫu số 16 physical rows nếu đã tuyên bố metric áp dụng cho logical Order population 15.

## 11. Mô hình kiểm tham chiếu: physical match, ACTIVE và chronology

### 11.1. Đếm không chỉ một boolean EXISTS

Với các Order đặc biệt:

| Order | Child key | Physical Customer rows | ACTIVE physical rows | Temporal evidence | Kết luận riêng |
|---|---|---:|---:|---|---|
| ORD004 | CU004 | 1 | **0** | Valid parent timestamp | `PARENT_INACTIVE` |
| ORD005 | CU999 | **0** | 0 | Không có parent | `ORPHAN_NO_PARENT` |
| ORD006 | blank | N/A | N/A | Không lookup | `MISSING_CHILD_KEY` |
| ORD009 | CU007 | **2** | **2** | Cả hai created 04/12 | `AMBIGUOUS_PARENT` |
| ORD015 | CU010 | 1 | 1 | Created 10/12, Order 09/12 | `CUSTOMER_CREATED_AFTER_ORDER` |
| ORD016 | CU008 | 1 | 1 | Created_at không parse được | `TEMPORAL_REFERENCE_NOT_EVALUATED` |

Các Order khác có parent physical, nhưng không nên tuyên bố toàn bộ identity verification PASS chỉ dựa trên customer_id. CU003 có email sai, CU005 email thiếu, CU006 country XX: đó là **findings thuộc Customer**, không tự làm Order foreign key trở thành orphan.

### 11.2. Chiều phụ thuộc giữa Order và Payment

Nếu `PAY018.order_id=ORD999` và Order source CLOSED, đó là **payment orphan**. Nếu Payment đã tới nhưng Order source còn OPEN, chỉ có thể gọi **reference not ready**. Nếu Payment tham chiếu ORD014 có hai raw Order rows exact duplicate, một JOIN trực tiếp cho hai matches nhưng **không nhất thiết có hai business Orders**; cần xác nhận canonical order. Nếu duplicate Order có amount khác nhau, phải chuyển sang `AMBIGUOUS_ORDER_REFERENCE`, không dùng MAX/LIMIT.

### 11.3. Không đồng nhất FK vật lý với business truth

Cơ sở dữ liệu có thể áp foreign key từ Order sang Customer nếu cả hai bảng nằm trong cùng DB và có unique key. Nhưng **FK chỉ bảo đảm tồn tại khóa trong bảng được ràng buộc**, không tự bảo đảm Customer ACTIVE, hợp lệ tại thời điểm Order, đúng người thật hoặc đúng snapshot ngoài hệ. Với dữ liệu đa nguồn, batch/stream và SCD2, cần thêm DQ rules ngoài physical FK.

## 12. Đối soát Order–Payment và vấn đề thời gian

### 12.1. Chọn đúng tập Payment để cộng

Trong fixture:

\[
\mathrm{PaidSignalSum(order)}=
\sum_{\substack{\text{logical Payment}\\status=\text{SUCCESS}\\currency=\text{VND}\\amount>0}}
\mathrm{amount}.
\]

Đây là **paid signal từ nguồn mô phỏng**, chưa phải settlement có chứng từ ngân hàng. Cần giữ thêm:

- **Tập SUCCESS không đạt quality** (amount≤0, USD, orphan, DRAFT) ở sổ evidence, không âm thầm xóa rồi tuyên bố all payment quality PASS.
- **FAILED/REFUNDED** ở luồng riêng, không mặc định cộng vào SUCCESS. REFUNDED cần xác định dấu tiền và liên kết reversal để tính **net revenue**.
- **Các duplicate deliveries** bị khử theo payment identity/version/hash có bằng chứng, không nhân tiền.
- **Late SUCCESS** sau deadline được ghi riêng, có as-of cutoff và policy restatement; không tự phân loại cả late là mất tiền/sai tiền.

### 12.2. Những Order có thể đối soát đơn giản

| Order | Gross typed / currency | SUCCESS logical payments | Tổng tương ứng | Kết luận giới hạn |
|---|---|---|---:|---|
| ORD001 | 120000 VND | PAY001 | 120000 | Khớp; FAILED payments không cộng |
| ORD002 | 250000 VND | PAY002 + PAY003 | **250000** trong SLA | Khớp đúng SLA, nhưng PAY020 tới sau |
| ORD003 | 70000 VND | PAY004 | 70000 | Khớp tiền; customer email invalid riêng |
| ORD004 | 80000 VND | PAY005 | 80000 | Khớp tiền; Customer INACTIVE |
| ORD005 | 99000 VND | PAY006 | 99000 | Khớp tiền; Customer CU999 orphan |
| ORD006 | 50000 VND | PAY007 | 50000 | Khớp tiền; thiếu Customer ID |
| ORD007 | **INVALID amount** | PAY008=12000 | N/A | Không kết luận đã trả đủ/thiếu |
| ORD008 | **−500 VND** | PAY009=−500 | N/A | Cả Order và Payment amount không dương |
| ORD009 | 50000 VND | PAY010=50000 | 50000 | Khớp tiền; CU007 ambiguous |
| ORD010 | **200000 USD** | PAY011=200000 USD | Không thuộc VND report | Không cộng USD như VND |
| ORD012 | 40000 VND | PAY012=40000 | 40000 | Khớp amount; Order time invalid |
| ORD013 | **0 VND** | PAY013=0 | N/A | Không coi “0=0” là Quality PASS |
| ORD014 | 150000 VND | PAY014=150000 | 150000 | Chỉ khớp sau canonicalize cả Order và Payment |
| ORD015 | 90000 VND | PAY015=90000 | 90000 | Khớp tiền; Customer tạo sau Order |
| ORD016 | 110000 VND | PAY016=110000 | 110000 | Khớp tiền; chronology chưa kiểm được |

**“Khớp tiền” trong bảng không phải kết luận global PASS**. Một Order có thể khớp tổng nhưng sai Customer, currency, time hoặc status. Đây là ví dụ điển hình của nhiều chiều chất lượng khác nhau.

### 12.3. Pay-late và double counting với ORD002

~~~text
Order ORD002 gross amount       = 250000 VND
Payment PAY002 (09:15)          = 100000 VND
Payment PAY003 (09:18)          = 150000 VND
Paid within 10-minute SLA       = 250000 VND
Payment PAY020 (next day 10:00) =  40000 VND
All SUCCESS logical payments    = 290000 VND
Difference to gross             = +40000 VND
~~~

Lưu ý **SLA của từng Payment** và **tổng paid within window** là hai kiểm tra khác nhau. PAY020 là một paid signal đến sau Order khoảng **24 giờ 50 phút**. Nếu hợp đồng chỉ cho thu tiền trong 10 phút, đây có thể là overpayment hoặc duplicate business action; nếu có bổ sung thanh toán hợp lệ của khách hàng, có thể là correction/adjustment. Không tự gán nguyên nhân. Cần **settlement ledger và payment authority** xác nhận trạng thái tài chính cuối cùng.

### 12.4. Hai câu hỏi ở hai mốc khác nhau

**Tại cutoff cuối kỳ**: “Theo source đã chốt khi công bố báo cáo ngày 09/12, ORD002 được ghi nhận đủ 250000 chưa?” Có thể PASS với hai payments đầu và coverage đầy đủ.

**Sau khi PAY020 phát sinh ngày 10/12**: “Có 40000 mới tác động đến ORD002 không, tại sao, được phép gộp vào báo cáo cũ hay phải ghi một correction?” Đây là bài toán **timeliness, reconciliation, versioning và restatement**, không phải sửa lại bảng lịch sử mà không thông báo.


## 13. PostgreSQL: tạo raw Customer, Order và Payment đúng nguyên trạng

Các câu SQL ở các mục tiếp theo là **bài thực hành cho PostgreSQL**. Chạy trong **cùng một session** để các `TEMP TABLE` và `TEMP VIEW` được giữ lại; có thể chạy ở một DB thử nghiệm có quyền tạo temporary objects. **Không chạy trực tiếp trên production**, và không cần quyền sửa bất kỳ bảng nghiệp vụ nào.

### 13.1. Bảng Customer raw

~~~sql
CREATE TEMP TABLE dq_ip_customers (
    customer_row_id TEXT PRIMARY KEY,
    customer_id TEXT,
    email TEXT,
    country_code TEXT,
    customer_status TEXT NOT NULL,
    created_at_text TEXT,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'CUST-20261210-01'
);

INSERT INTO dq_ip_customers (
    customer_row_id,customer_id,email,country_code,
    customer_status,created_at_text
) VALUES
('C01','CU001','an@example.test','VN','ACTIVE',
 '2026-12-01T08:00:00+07:00'),
('C02','CU002','binh@example.test','VN','ACTIVE',
 '2026-12-02T08:00:00+07:00'),
('C03','CU003','chi.example.test','VN','ACTIVE',
 '2026-12-03T08:00:00+07:00'),
('C04','CU004','dung@example.test','VN','INACTIVE',
 '2026-12-03T08:00:00+07:00'),
('C05','CU005',NULL,'VN','ACTIVE',
 '2026-12-03T09:00:00+07:00'),
('C06','CU006','em@example.test','XX','ACTIVE',
 '2026-12-03T10:00:00+07:00'),
('C07','CU007','phuong@example.test','VN','ACTIVE',
 '2026-12-04T08:00:00+07:00'),
('C08','CU007','phuong2@example.test','VN','ACTIVE',
 '2026-12-04T08:00:00+07:00'),
('C09','CU008','gia@example.test','VN','ACTIVE',
 '2026-02-30T09:00:00+07:00'),
('C10','CU009','han@example.test','VN','ACTIVE',
 '2026-12-05T08:00:00+07:00'),
('C11','   ','noid@example.test','VN','ACTIVE',
 '2026-12-05T09:00:00+07:00'),
('C12','CU010','kiet@example.test','VN','ACTIVE',
 '2026-12-10T08:00:00+07:00');
~~~

`customer_row_id` đại diện physical source row; **không đặt UNIQUE(customer_id)** trong bảng raw vì mục tiêu là **quan sát** C07/C08 trùng ID. Một bảng canonical đã được xác minh mới phù hợp để áp business-key constraints theo policy.

### 13.2. Bảng Order raw

~~~sql
CREATE TEMP TABLE dq_ip_orders (
    order_row_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT,
    order_at_text TEXT,
    gross_amount_text TEXT,
    currency TEXT,
    order_status TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'ORD-20261210-01'
);

INSERT INTO dq_ip_orders (
    order_row_id,order_id,customer_id,
    order_at_text,gross_amount_text,currency,order_status
) VALUES
('O01','ORD001','CU001',
 '2026-12-09T09:00:00+07:00','120000','VND','CONFIRMED'),
('O02','ORD002','CU002',
 '2026-12-09T09:10:00+07:00','250000','VND','CONFIRMED'),
('O03','ORD003','CU003',
 '2026-12-09T09:20:00+07:00','70000','VND','CONFIRMED'),
('O04','ORD004','CU004',
 '2026-12-09T09:30:00+07:00','80000','VND','CONFIRMED'),
('O05','ORD005','CU999',
 '2026-12-09T09:40:00+07:00','99000','VND','CONFIRMED'),
('O06','ORD006','   ',
 '2026-12-09T09:45:00+07:00','50000','VND','CONFIRMED'),
('O07','ORD007','CU005',
 '2026-12-09T10:00:00+07:00','12x00','VND','CONFIRMED'),
('O08','ORD008','CU006',
 '2026-12-09T10:10:00+07:00','-500','VND','CONFIRMED'),
('O09','ORD009','CU007',
 '2026-12-09T10:20:00+07:00','50000','VND','CONFIRMED'),
('O10','ORD010','CU001',
 '2026-12-09T10:30:00+07:00','200000','USD','CONFIRMED'),
('O11','ORD011','CU002',
 '2026-12-09T10:40:00+07:00','300000','VND','CANCELLED'),
('O12','ORD012','CU001',
 '2026-02-30T12:00:00+07:00','40000','VND','CONFIRMED'),
('O13','ORD013','CU001',
 '2026-12-09T12:00:00+07:00','0','VND','CONFIRMED'),
('O14','ORD014','CU009',
 '2026-12-09T12:10:00+07:00','150000','VND','CONFIRMED'),
('O15','ORD014','CU009',
 '2026-12-09T12:10:00+07:00','150000','VND','CONFIRMED'),
('O16','ORD015','CU010',
 '2026-12-09T12:20:00+07:00','90000','VND','CONFIRMED'),
('O17','ORD016','CU008',
 '2026-12-09T13:00:00+07:00','110000','VND','CONFIRMED'),
('O18','ORD017','CU001',
 '2026-12-09T14:00:00+07:00','100000','VND','DRAFT');
~~~

Hai physical rows O14/O15 có cùng các trường nghiệp vụ trong fixture. Ở hệ thực tế, cũng cần so `source_version`, `producer_event_id`, source manifest và payload hash trước khi gộp. **Cùng `order_id` nhưng amount/status khác** phải là **conflicting duplicate**, không dùng `MIN/MAX` âm thầm.

### 13.3. Bảng Payment raw

~~~sql
CREATE TEMP TABLE dq_ip_payments (
    payment_row_id TEXT PRIMARY KEY,
    payment_id TEXT NOT NULL,
    order_id TEXT,
    payment_at_text TEXT,
    amount_text TEXT,
    currency TEXT,
    payment_status TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL
        DEFAULT 'PAY-20261210-01'
);

INSERT INTO dq_ip_payments (
    payment_row_id,payment_id,order_id,
    payment_at_text,amount_text,currency,payment_status
) VALUES
('P01','PAY001','ORD001',
 '2026-12-09T09:05:00+07:00','120000','VND','SUCCESS'),
('P02','PAY002','ORD002',
 '2026-12-09T09:15:00+07:00','100000','VND','SUCCESS'),
('P03','PAY003','ORD002',
 '2026-12-09T09:18:00+07:00','150000','VND','SUCCESS'),
('P04','PAY004','ORD003',
 '2026-12-09T09:30:00+07:00','70000','VND','SUCCESS'),
('P05','PAY005','ORD004',
 '2026-12-09T09:35:00+07:00','80000','VND','SUCCESS'),
('P06','PAY006','ORD005',
 '2026-12-09T09:50:00+07:00','99000','VND','SUCCESS'),
('P07','PAY007','ORD006',
 '2026-12-09T09:50:00+07:00','50000','VND','SUCCESS'),
('P08','PAY008','ORD007',
 '2026-12-09T10:05:00+07:00','12000','VND','SUCCESS'),
('P09','PAY009','ORD008',
 '2026-12-09T10:15:00+07:00','-500','VND','SUCCESS'),
('P10','PAY010','ORD009',
 '2026-12-09T10:25:00+07:00','50000','VND','SUCCESS'),
('P11','PAY011','ORD010',
 '2026-12-09T10:35:00+07:00','200000','USD','SUCCESS'),
('P12','PAY012','ORD012',
 '2026-12-09T12:10:00+07:00','40000','VND','SUCCESS'),
('P13','PAY013','ORD013',
 '2026-12-09T12:05:00+07:00','0','VND','SUCCESS'),
('P14','PAY014','ORD014',
 '2026-12-09T12:20:00+07:00','150000','VND','SUCCESS'),
('P15','PAY014','ORD014',
 '2026-12-09T12:20:00+07:00','150000','VND','SUCCESS'),
('P16','PAY015','ORD015',
 '2026-12-09T12:25:00+07:00','90000','VND','SUCCESS'),
('P17','PAY016','ORD016',
 '2026-12-09T13:05:00+07:00','110000','VND','SUCCESS'),
('P18','PAY017','ORD017',
 '2026-12-09T14:05:00+07:00','100000','VND','SUCCESS'),
('P19','PAY018','ORD999',
 '2026-12-09T14:30:00+07:00','60000','VND','SUCCESS'),
('P20','PAY019','ORD001',
 '2026-12-09T09:07:00+07:00','abc','VND','FAILED'),
('P21','PAY020','ORD002',
 '2026-12-10T10:00:00+07:00','40000','VND','SUCCESS'),
('P22','PAY021','ORD001',
 '2026-12-09T09:08:00+07:00','20000','VND','FAILED'),
('P23','PAY022','ORD017',
 '2026-12-09T14:15:00+07:00','30000','VND','REFUNDED');
~~~

**Có chủ ý giữ `PAY019.amount_text='abc'` dù status FAILED:** raw profiling phải nhận thấy text sai. Nhưng business rule **“SUCCESS amount phải dương”** không áp dụng cho FAILED trong fixture, do đó lỗi parser và business applicability được báo riêng.

### 13.4. Xác nhận đúng tổng raw rows

~~~sql
SELECT 'CUSTOMER' AS entity,COUNT(*) AS raw_rows
FROM dq_ip_customers
UNION ALL
SELECT 'ORDER',COUNT(*)
FROM dq_ip_orders
UNION ALL
SELECT 'PAYMENT',COUNT(*)
FROM dq_ip_payments
ORDER BY entity;
~~~

Kỳ vọng:

~~~text
CUSTOMER | 12
ORDER    | 18
PAYMENT  | 23
~~~

Nếu số dòng không đúng, dừng và kiểm lại lệnh INSERT trong **session tạm**. Không tự sửa số kỳ vọng để hợp thức hóa một nguồn thiếu; trong production hãy so với source manifests đã CLOSED.

## 14. PostgreSQL: profiling raw key, NULL, duplicate và trạng thái

### 14.1. Profile Customer không làm rơi dòng raw

~~~sql
SELECT
    COUNT(*) AS physical_rows,
    COUNT(*) FILTER (
      WHERE NULLIF(btrim(customer_id),'') IS NULL
    ) AS missing_customer_id_rows,
    COUNT(DISTINCT NULLIF(btrim(customer_id),''))
      AS distinct_nonblank_customer_ids,
    COUNT(*) FILTER (
      WHERE email IS NULL OR btrim(email)=''
    ) AS missing_email_rows,
    COUNT(*) FILTER (
      WHERE email IS NOT NULL AND btrim(email)<>''
        AND email !~
          '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'
    ) AS malformed_email_rows,
    COUNT(*) FILTER (
      WHERE country_code IS DISTINCT FROM 'VN'
    ) AS country_outside_vn_rows,
    COUNT(*) FILTER (
      WHERE customer_status='INACTIVE'
    ) AS inactive_rows
FROM dq_ip_customers;
~~~

Kỳ vọng:

~~~text
physical_rows                   = 12
missing_customer_id_rows        = 1
distinct_nonblank_customer_ids  = 10
missing_email_rows              = 1
malformed_email_rows            = 1
country_outside_vn_rows         = 1
inactive_rows                   = 1
~~~

`btrim` mặc định xử lý dấu cách thông thường theo PostgreSQL, chưa nhất thiết giống `String.isBlank` của Java ở mọi Unicode whitespace. Golden fixture chỉ dùng dấu cách ASCII, nên không dùng kết quả này để tuyên bố normalization policy toàn diện. Regex email chỉ để minh họa **shape validation**, không xác nhận mailbox tồn tại hay thuộc đúng Customer.

### 14.2. Khảo sát duplicate Customer IDs

~~~sql
SELECT
    NULLIF(btrim(customer_id),'') AS customer_key,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT email) AS distinct_nonnull_emails,
    ARRAY_AGG(customer_row_id ORDER BY customer_row_id)
      AS source_row_ids
FROM dq_ip_customers
WHERE NULLIF(btrim(customer_id),'') IS NOT NULL
GROUP BY NULLIF(btrim(customer_id),'')
HAVING COUNT(*)>1;
~~~

Kỳ vọng chỉ có `CU007` với **2 physical rows**, **2 distinct emails**, `{C07,C08}`. Vì email khác nhau và không có correction/version authority, đây là **AMBIGUOUS_CUSTOMER_IDENTITY**, không thể chỉ dùng `ROW_NUMBER ORDER BY row_id` để chọn Customer chính thức.

### 14.3. Khảo sát Order theo status và số dòng trùng

~~~sql
SELECT
    order_status,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids
FROM dq_ip_orders
GROUP BY order_status
ORDER BY order_status;
~~~

Kỳ vọng:

| Status | Physical | Distinct order IDs |
|---|---:|---:|
| CANCELLED | 1 | 1 |
| CONFIRMED | **16** | **15** |
| DRAFT | 1 | 1 |

~~~sql
SELECT order_id,COUNT(*) AS physical_rows,
       ARRAY_AGG(order_row_id ORDER BY order_row_id)
         AS rows
FROM dq_ip_orders
GROUP BY order_id
HAVING COUNT(*)>1;
~~~

Trả `ORD014: 2 rows O14/O15`. Cần xác minh **canonical fields và source version** có giống nhau, không xóa một row trước khi ghi evidence duplicate.

### 14.4. Profile Payment và các trạng thái

~~~sql
SELECT
    payment_status,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT payment_id) AS distinct_payment_ids
FROM dq_ip_payments
GROUP BY payment_status
ORDER BY payment_status;
~~~

Kỳ vọng:

| Payment status | Physical rows | Distinct payment IDs |
|---|---:|---:|
| FAILED | 2 | 2 |
| REFUNDED | 1 | 1 |
| SUCCESS | **20** | **19** |

~~~sql
SELECT payment_id,COUNT(*) AS deliveries,
       ARRAY_AGG(payment_row_id ORDER BY payment_row_id)
         AS source_rows
FROM dq_ip_payments
GROUP BY payment_id
HAVING COUNT(*)>1;
~~~

Trả `PAY014: 2 deliveries P14/P15`. **Một payment ID trùng với cùng amount/status/timestamp** có thể là retry, nhưng nếu payload khác nhau là **conflicting duplicate**. `COUNT(DISTINCT payment_id)` không thay thế bài toán xác minh canonical payload.

### 14.5. Count by group không chứng minh tính chính xác

Một Order có `status=CONFIRMED` và amount hợp lệ vẫn có thể sai customer relation; một Payment có `status=SUCCESS` vẫn có thể chưa settled ở ngân hàng. SQL `GROUP BY` chỉ mô tả dữ liệu đã quan sát, không xác nhận nghiệp vụ. Mỗi metric cần nêu rõ **source authority**, hoặc ghi “source self-report” thay vì “accuracy verified”.


## 15. PostgreSQL: giữ conversion error ledger và tạo typed views an toàn cho fixture

Một câu SQL kiểu:

~~~sql
-- SAI cho tập raw: gặp O07 sẽ lỗi cả statement.
SELECT order_id,gross_amount_text::BIGINT
FROM dq_ip_orders;
~~~

không phải cách khảo sát đúng vì `'12x00'` không thể cast. Một tập có timestamp 30/2 cũng không thể `::timestamptz` một cách vô điều kiện. Hệ thống thực cần **lớp parser/validator** giữ kết quả theo từng row/field; SQL phía sau chỉ sử dụng **typed values đã được xác nhận**.

### 15.1. Sổ lỗi parse giả lập trên bốn trường sai

Ở fixture, **bốn physical rows có lỗi chuyển đổi**: Customer C09, Order O07/O12 và Payment P20. Ta nạp các kết quả **đã được phân loại bằng policy chuẩn** vào một temporary evidence table:

~~~sql
CREATE TEMP TABLE dq_ip_parse_errors (
    entity_type TEXT NOT NULL,
    physical_row_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    parser_policy TEXT NOT NULL,
    PRIMARY KEY (entity_type,physical_row_id,field_name)
);

INSERT INTO dq_ip_parse_errors (
    entity_type,physical_row_id,field_name,
    reason_code,parser_policy
)
VALUES
('CUSTOMER','C09','created_at_text',
 'INVALID_OFFSET_DATETIME','STRICT_ISO_V1'),
('ORDER','O07','gross_amount_text',
 'INVALID_INTEGER_TEXT','ASCII_INTEGER_V1'),
('ORDER','O12','order_at_text',
 'INVALID_OFFSET_DATETIME','STRICT_ISO_V1'),
('PAYMENT','P20','amount_text',
 'INVALID_INTEGER_TEXT','ASCII_INTEGER_V1');
~~~

**Điều cần hiểu:** sổ parse này là **golden evidence của synthetic fixture**, không phải kết quả một parser SQL tổng quát chạy trên bất kỳ input nào. Trong production, Java 17 hoặc parser chuẩn hóa phải ghi **field-level outcomes có version**, và sink SQL chỉ cast những raw fields được gắn `PARSED`. Không hardcode ID record bị lỗi trong production.

### 15.2. View Customer có typed timestamp chỉ ở row đã qua parser

~~~sql
CREATE TEMP VIEW dq_ip_customers_typed AS
SELECT
    c.*,
    NULLIF(btrim(c.customer_id),'') AS customer_key,
    CASE
      WHEN e.physical_row_id IS NULL
        THEN c.created_at_text::TIMESTAMPTZ
      ELSE NULL::TIMESTAMPTZ
    END AS created_at,
    CASE
      WHEN e.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE e.reason_code
    END AS created_parse_state
FROM dq_ip_customers AS c
LEFT JOIN dq_ip_parse_errors AS e
  ON e.entity_type='CUSTOMER'
 AND e.physical_row_id=c.customer_row_id
 AND e.field_name='created_at_text';
~~~

Trong fixture, view có **12 rows**, **11 created_at parsed**, **1 parse error**. Một row có `created_at IS NULL` có thể là **MISSING_REQUIRED_FIELD** hoặc **INVALID_TEXT** tùy raw và ledger; `NULL` của typed field không phải mã nguyên nhân đầy đủ.

### 15.3. View Order tách typed amount và typed time

~~~sql
CREATE TEMP VIEW dq_ip_orders_typed AS
SELECT
    o.*,
    NULLIF(btrim(o.customer_id),'') AS customer_key,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN o.gross_amount_text::BIGINT
      ELSE NULL::BIGINT
    END AS gross_amount_vnd_or_raw_unit,
    CASE
      WHEN time_error.physical_row_id IS NULL
        THEN o.order_at_text::TIMESTAMPTZ
      ELSE NULL::TIMESTAMPTZ
    END AS order_at,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE money_error.reason_code
    END AS amount_parse_state,
    CASE
      WHEN time_error.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE time_error.reason_code
    END AS time_parse_state
FROM dq_ip_orders AS o
LEFT JOIN dq_ip_parse_errors AS money_error
  ON money_error.entity_type='ORDER'
 AND money_error.physical_row_id=o.order_row_id
 AND money_error.field_name='gross_amount_text'
LEFT JOIN dq_ip_parse_errors AS time_error
  ON time_error.entity_type='ORDER'
 AND time_error.physical_row_id=o.order_row_id
 AND time_error.field_name='order_at_text';
~~~

Cột `gross_amount_vnd_or_raw_unit` được đặt tên cố ý để **không gọi USD là VND**: khi `currency='USD'`, integer 200000 chỉ là amount in USD units, không được cộng với VND. **Tính đúng kiểu không đồng nghĩa đúng currency.**

Kỳ vọng: **18 rows**, **17 amount parsed**, **17 time parsed**; đó là counts theo physical Order rows. Trên **15 logical confirmed Orders**, có **14 amount parsed**, **14 order-time parsed** vì exact duplicate O15 không đóng thêm một business Order.

### 15.4. View Payment typed

~~~sql
CREATE TEMP VIEW dq_ip_payments_typed AS
SELECT
    p.*,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN p.amount_text::BIGINT
      ELSE NULL::BIGINT
    END AS payment_amount_raw_unit,
    p.payment_at_text::TIMESTAMPTZ AS payment_at,
    CASE
      WHEN money_error.physical_row_id IS NULL
        THEN 'PARSED'
      ELSE money_error.reason_code
    END AS amount_parse_state
FROM dq_ip_payments AS p
LEFT JOIN dq_ip_parse_errors AS money_error
  ON money_error.entity_type='PAYMENT'
 AND money_error.physical_row_id=p.payment_row_id
 AND money_error.field_name='amount_text';
~~~

Toàn bộ 23 payment timestamps trong fixture đều là ISO offset hợp lệ. `amount_text='abc'` ở P20 được bảo vệ bằng evidence ledger nên view **không cast chuỗi sai**. Kỳ vọng **23 rows, 22 amount parsed, 1 invalid**. Trên 22 logical payments sau canonicalization, **21 amount parsed**.

### 15.5. Đếm conversion coverage, không đổi kết quả sai thành 0

~~~sql
SELECT
    COUNT(*) AS physical_order_rows,
    COUNT(*) FILTER (
      WHERE amount_parse_state='PARSED'
    ) AS parsed_amount_rows,
    COUNT(*) FILTER (
      WHERE time_parse_state='PARSED'
    ) AS parsed_time_rows
FROM dq_ip_orders_typed;

SELECT
    COUNT(*) AS physical_payment_rows,
    COUNT(*) FILTER (
      WHERE amount_parse_state='PARSED'
    ) AS parsed_amount_rows
FROM dq_ip_payments_typed;
~~~

Kỳ vọng Order `18/17/17`, Payment `23/22`. Không tạo `COALESCE(gross_amount_vnd_or_raw_unit,0)` để “cho phép thống kê”, vì sẽ biến O07 chưa parse được thành Order amount 0 giả và gây một business finding không có evidence.

### 15.6. Những giới hạn phải ghi rõ

- PostgreSQL `::TIMESTAMPTZ` có thể khác `OffsetDateTime.parse` của Java ở acceptance lexical formats/timezone settings. Chỉ dùng typed values được parser contract chung chứng nhận, hoặc kiểm parity bằng golden fixtures.
- Một `CASE` chọn cast theo ledger ở đây phụ thuộc vào ledger **đầy đủ, không stale và đúng input snapshot**. Nếu parser ledger thiếu một row lỗi, query vẫn có thể fail; đó là vấn đề evaluation execution/coverage, không phải lý do catch-all rồi báo mọi record lỗi.
- Source rows có NULL/blank không xuất hiện trong bốn parse errors vì fixture không có required numeric/time missing. Ở production phải tách **MISSING_REQUIRED_FIELD** khỏi `INVALID_INTEGER_TEXT`/`INVALID_OFFSET_DATETIME`.
- Nếu một long integer hợp lệ về chữ số nhưng vượt signed 64-bit, SQL cast cũng có thể fail; parser phải phân loại overflow trước typed write.
- Dù typed amount parsed, `currency='USD'` làm amount không thuộc VND aggregation; không có phép đổi tiền tự phát.
- Không tự coi `created_at` hợp lệ là customer identity verified. Parsing và authority là hai tầng khác nhau.

## 16. PostgreSQL: chỉ canonicalize khi payload duplicate đã được chứng minh giống nhau

### 16.1. Chứng minh một business key không có nhiều payload khác nhau

~~~sql
CREATE TEMP VIEW dq_ip_order_identity_profile AS
SELECT
    order_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
       customer_id,order_at_text,gross_amount_text,
       currency,order_status,source_snapshot_id
    )) AS distinct_payloads
FROM dq_ip_orders
GROUP BY order_id;

CREATE TEMP VIEW dq_ip_payment_identity_profile AS
SELECT
    payment_id,
    COUNT(*) AS delivery_rows,
    COUNT(DISTINCT (
       order_id,payment_at_text,amount_text,
       currency,payment_status,source_snapshot_id
    )) AS distinct_payloads
FROM dq_ip_payments
GROUP BY payment_id;
~~~

Trong fixture:

- `ORD014` có `physical_rows=2`, `distinct_payloads=1`.
- `PAY014` có `delivery_rows=2`, `distinct_payloads=1`.
- Các keys khác có một row và một payload variant.

**Cảnh báo:** Composite row equality ở PostgreSQL giữ semantics theo các columns được liệt kê; **chỉ được xem là exact duplicate khi mọi trường phân biệt canonical business event thực sự đã được đưa vào**, bao gồm source version/producer event ID nếu contract cần. Nếu hai events có same ID nhưng payload fields khác, `distinct_payloads>1` và phải **HOLD identity**; không dùng first/last/max tùy tiện.

### 16.2. Canonical Order view (chỉ sau conflict guard)

~~~sql
CREATE TEMP VIEW dq_ip_orders_canonical AS
WITH ranked AS (
    SELECT
      t.*,
      i.physical_rows,
      i.distinct_payloads,
      ROW_NUMBER() OVER (
        PARTITION BY t.order_id
        ORDER BY t.order_row_id
      ) AS rn
    FROM dq_ip_orders_typed AS t
    JOIN dq_ip_order_identity_profile AS i
      ON i.order_id=t.order_id
)
SELECT *
FROM ranked
WHERE rn=1
  AND distinct_payloads=1;
~~~

### 16.3. Canonical Payment view

~~~sql
CREATE TEMP VIEW dq_ip_payments_canonical AS
WITH ranked AS (
    SELECT
      t.*,
      i.delivery_rows,
      i.distinct_payloads,
      ROW_NUMBER() OVER (
        PARTITION BY t.payment_id
        ORDER BY t.payment_row_id
      ) AS rn
    FROM dq_ip_payments_typed AS t
    JOIN dq_ip_payment_identity_profile AS i
      ON i.payment_id=t.payment_id
)
SELECT *
FROM ranked
WHERE rn=1
  AND distinct_payloads=1;
~~~

Kỳ vọng:

~~~sql
SELECT
  (SELECT COUNT(*) FROM dq_ip_orders) AS order_physical,
  (SELECT COUNT(*) FROM dq_ip_orders_canonical) AS order_logical,
  (SELECT COUNT(*) FROM dq_ip_orders_canonical
   WHERE order_status='CONFIRMED') AS confirmed_logical,
  (SELECT COUNT(*) FROM dq_ip_payments) AS payment_physical,
  (SELECT COUNT(*) FROM dq_ip_payments_canonical) AS payment_logical,
  (SELECT COUNT(*) FROM dq_ip_payments_canonical
   WHERE payment_status='SUCCESS') AS success_logical;
~~~

~~~text
order_physical=18
order_logical=17
confirmed_logical=15
payment_physical=23
payment_logical=22
success_logical=19
~~~

### 16.4. Bất biến chống che xung đột

~~~sql
SELECT order_id,physical_rows,distinct_payloads
FROM dq_ip_order_identity_profile
WHERE distinct_payloads>1;

SELECT payment_id,delivery_rows,distinct_payloads
FROM dq_ip_payment_identity_profile
WHERE distinct_payloads>1;
~~~

Fixture trả **0 rows** ở cả hai queries. Nhưng không được **mặc định** điều này luôn đúng trong dữ liệu khác. Nếu xuất hiện conflict, `dq_ip_*_canonical` sẽ loại key ấy và cần ghi **CONFLICTING_DUPLICATE/NOT_EVALUATED**, không âm thầm cho số lượng entity biến mất khỏi denominator. Canonicalization phải có **coverage report**:

~~~sql
SELECT
    (SELECT COUNT(DISTINCT order_id) FROM dq_ip_orders)
      AS distinct_order_keys,
    (SELECT COUNT(*) FROM dq_ip_orders_canonical)
      AS canonicalized_order_keys,
    (SELECT COUNT(*) FROM dq_ip_order_identity_profile
     WHERE distinct_payloads>1)
      AS conflicting_order_keys;
~~~

Kỳ vọng `17,17,0`. Khi có conflict, denominator kiểm sau canonicalization cần nói rõ **not-resolved keys**, không gọi số còn lại là 100% source completeness.

### 16.5. Vì sao không canonical Customer CU007?

Customer C07/C08 có cùng `customer_id` nhưng **email khác**, nên không có đủ bằng chứng đây là delivery retry, approved update hay hai thực thể bị gán chung ID. `dq_ip_customers_typed` cố ý giữ **cả hai rows**, để referential check phát hiện `2 ACTIVE candidates` cho ORD009. Nếu chọn một, sẽ tạo **false PASS** cho Customer uniqueness và mất manh mối sửa source.

## 17. PostgreSQL: tham chiếu Order → Customer theo full scope và ngữ nghĩa rõ

### 17.1. Đếm parent candidates mà không nhân Order rows

~~~sql
CREATE TEMP VIEW dq_ip_order_customer_eval AS
SELECT
    o.order_id,
    o.customer_key,
    o.order_status,
    o.order_at,
    o.time_parse_state,
    refs.physical_parents,
    refs.active_parents,
    refs.invalid_parent_dates,
    refs.active_created_at,
    CASE
      WHEN o.customer_key IS NULL
        THEN 'MISSING_CHILD_KEY'
      WHEN refs.physical_parents=0
        THEN 'ORPHAN_NO_PARENT'
      WHEN refs.active_parents=0
        THEN 'PARENT_INACTIVE'
      WHEN refs.active_parents>1
        THEN 'AMBIGUOUS_PARENT'
      WHEN o.order_at IS NULL
        THEN 'ORDER_TIME_NOT_EVALUATED'
      WHEN refs.invalid_parent_dates>0
        THEN 'PARENT_TIME_NOT_EVALUATED'
      WHEN refs.active_created_at>o.order_at
        THEN 'CUSTOMER_CREATED_AFTER_ORDER'
      ELSE 'PASS'
    END AS relationship_outcome
FROM dq_ip_orders_canonical AS o
LEFT JOIN LATERAL (
    SELECT
       COUNT(*) AS physical_parents,
       COUNT(*) FILTER (
         WHERE c.customer_status='ACTIVE'
       ) AS active_parents,
       COUNT(*) FILTER (
         WHERE c.customer_status='ACTIVE'
           AND c.created_parse_state<>'PARSED'
       ) AS invalid_parent_dates,
       MAX(c.created_at) FILTER (
         WHERE c.customer_status='ACTIVE'
       ) AS active_created_at
    FROM dq_ip_customers_typed AS c
    WHERE c.customer_key=o.customer_key
) AS refs ON TRUE
WHERE o.order_status='CONFIRMED';
~~~

`LEFT JOIN LATERAL` trả một aggregate row cho mỗi canonical Order, kể cả khi **không có Customer**, nên tránh tạo hai Order rows cho CU007. **Order-time** và **Customer-time** là các checks riêng: nếu order timestamp invalid thì không thể chấm chronology, dù physical/ACTIVE candidates vẫn quan sát được.

Trong hệ thật phải thêm `tenant_id,identity_namespace,reference_snapshot_id,valid_from,valid_to` và source readiness gate. Fixture có một tenant và một Customer status snapshot được giả định **có ý nghĩa cho as-of**; production không nên dùng status “hiện tại” để chấm lịch sử nếu thiếu effective-time records.

### 17.2. Phân bố kết quả referential/chronology

~~~sql
SELECT relationship_outcome,
       COUNT(*) AS confirmed_logical_orders
FROM dq_ip_order_customer_eval
GROUP BY relationship_outcome
ORDER BY relationship_outcome;
~~~

Kỳ vọng:

| Outcome | Logical confirmed Orders | Ví dụ |
|---|---:|---|
| PASS | **8** | ORD001, ORD002, ORD003, ORD007, ORD008, ORD010, ORD013, ORD014 |
| MISSING_CHILD_KEY | 1 | ORD006 |
| ORPHAN_NO_PARENT | 1 | ORD005 |
| PARENT_INACTIVE | 1 | ORD004 |
| AMBIGUOUS_PARENT | 1 | ORD009 |
| ORDER_TIME_NOT_EVALUATED | 1 | ORD012 |
| PARENT_TIME_NOT_EVALUATED | 1 | ORD016 |
| CUSTOMER_CREATED_AFTER_ORDER | 1 | ORD015 |
| **Tổng** | **15** | Một terminal relationship outcome/Order |

Lưu ý `ORD007` có relationship PASS nhưng **amount text invalid**; `ORD008` relationship PASS nhưng **amount âm**; `ORD010` relationship PASS nhưng **currency USD**. Không nhầm relationship PASS với **overall Order PASS**.

### 17.3. Physical orphan bằng NOT EXISTS

~~~sql
SELECT o.order_id,o.customer_key
FROM dq_ip_orders_canonical AS o
WHERE o.order_status='CONFIRMED'
  AND o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_ip_customers_typed AS c
      WHERE c.customer_key=o.customer_key
  );
~~~

Kỳ vọng duy nhất `ORD005/CU999`. `ORD006` bị thiếu child key nên không tính là strict orphan; `ORD004` có inactive Customer, `ORD009` có hai parent rows: đều không phải **không có parent vật lý**.

### 17.4. Detect missing child riêng

~~~sql
SELECT order_id,customer_id
FROM dq_ip_orders_canonical
WHERE order_status='CONFIRMED'
  AND customer_key IS NULL;
~~~

Kỳ vọng `ORD006`. Nếu một nguồn dùng literal string `'NULL'` thay SQL NULL, phải có representation policy riêng; `btrim` không tự biến chuỗi đó thành NULL.

### 17.5. Tách Customer row quality và Order relation quality

SQL sau chỉ tìm các Order tham chiếu Customer có email thiếu/bad-format:

~~~sql
SELECT DISTINCT
    o.order_id,c.customer_key,c.customer_row_id,
    c.email
FROM dq_ip_orders_canonical AS o
JOIN dq_ip_customers_typed AS c
  ON c.customer_key=o.customer_key
WHERE o.order_status='CONFIRMED'
  AND (
       c.email IS NULL OR btrim(c.email)=''
       OR c.email !~
       '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'
  )
ORDER BY o.order_id,c.customer_row_id;
~~~

Kỳ vọng `ORD003→C03` (email malformed) và `ORD007→C05` (email missing). **Customer email finding** có thể ảnh hưởng độ tin cậy liên lạc, nhưng không tự đồng nghĩa Order thiếu Customer reference. Nếu accuracy/identity verification là yêu cầu critical, cần authority khác.

## 18. PostgreSQL: kiểm Payment → Order và không làm sai số lượng Payment

### 18.1. Có Order parent nhưng chưa chắc Order hợp lệ

~~~sql
CREATE TEMP VIEW dq_ip_payment_order_eval AS
SELECT
    p.payment_id,
    p.order_id,
    p.payment_status,
    p.payment_amount_raw_unit,
    p.amount_parse_state,
    p.currency AS payment_currency,
    p.payment_at,
    o.order_status,
    o.order_at,
    o.gross_amount_vnd_or_raw_unit,
    CASE
      WHEN o.order_id IS NULL
        THEN 'ORPHAN_ORDER'
      WHEN p.payment_status='SUCCESS'
       AND o.order_status<>'CONFIRMED'
        THEN 'SUCCESS_ON_UNCONFIRMED_ORDER'
      ELSE 'REFERENCE_OR_STATUS_OK'
    END AS reference_status_outcome,
    CASE
      WHEN o.order_id IS NULL
        THEN 'NOT_EVALUATED_NO_ORDER'
      WHEN o.order_at IS NULL
        THEN 'NOT_EVALUATED_ORDER_TIME'
      WHEN p.payment_at<o.order_at
        THEN 'PAYMENT_BEFORE_ORDER'
      WHEN p.payment_status<>'SUCCESS'
        THEN 'NOT_APPLICABLE_NON_SUCCESS'
      WHEN o.order_status<>'CONFIRMED'
        THEN 'NOT_APPLICABLE_NON_CONFIRMED'
      WHEN p.payment_at-o.order_at
           > INTERVAL '10 minutes'
        THEN 'LATE_AFTER_SLA'
      ELSE 'WITHIN_SLA'
    END AS timing_outcome
FROM dq_ip_payments_canonical AS p
LEFT JOIN dq_ip_orders_canonical AS o
  ON o.order_id=p.order_id;
~~~

**Các chi tiết cần đọc:** Query vẫn giữ `PAY018` dù nó không có Order, vì dùng `LEFT JOIN` và parent-null classification. `PAY014` chỉ nối **một canonical Order ORD014** sau duplicate verification, không nhân Payment. Time comparison dùng `TIMESTAMPTZ` có offset, không lấy `substring` từ raw text.

### 18.2. Trường hợp tham chiếu và trạng thái

~~~sql
SELECT
    reference_status_outcome,
    COUNT(*) AS logical_payments
FROM dq_ip_payment_order_eval
GROUP BY reference_status_outcome
ORDER BY reference_status_outcome;
~~~

Kỳ vọng:

~~~text
ORPHAN_ORDER                      = 1  (PAY018)
SUCCESS_ON_UNCONFIRMED_ORDER      = 1  (PAY017)
REFERENCE_OR_STATUS_OK            = 20
TOTAL                             = 22
~~~

`PAY022` là REFUNDED trên ORD017 DRAFT; fixture rule `SUCCESS_ON_UNCONFIRMED_ORDER` chỉ áp dụng với SUCCESS. REFUNDED có thể cần **rule refund lifecycle riêng**, nhưng không tự gọi nó SUCCESS hoặc cộng như paid amount.

### 18.3. Kiểm thời hạn dành cho SUCCESS trên CONFIRMED Order

~~~sql
SELECT
    timing_outcome,
    COUNT(*) AS logical_payments
FROM dq_ip_payment_order_eval
WHERE payment_status='SUCCESS'
GROUP BY timing_outcome
ORDER BY timing_outcome;
~~~

Kỳ vọng:

| Timing outcome | Count | Evidence |
|---|---:|---|
| WITHIN_SLA | **15** | SUCCESS, có CONFIRMED Order, times valid, ≤10 phút |
| LATE_AFTER_SLA | **1** | PAY020 → ORD002 |
| NOT_EVALUATED_NO_ORDER | 1 | PAY018 |
| NOT_EVALUATED_ORDER_TIME | 1 | PAY012 → ORD012 |
| NOT_APPLICABLE_NON_CONFIRMED | 1 | PAY017 → ORD017 DRAFT |
| **Tổng SUCCESS logical** | **19** | Không nhân physical delivery |

Bộ đếm ở đây tính **rule timeliness cho các SUCCESS Payment có Order CONFIRMED và timestamps hợp lệ**, không phải tất cả 22 Payments. Nếu business SLA không áp dụng cho FAILED/REFUNDED, chúng phải ghi `NOT_APPLICABLE`, không tính vào numerator/denominator của SLA rate.

### 18.4. Vấn đề thứ tự điều kiện trong CASE

`PAY017` có Order DRAFT và time hợp lệ, đúng predicate status nên `NOT_APPLICABLE_NON_CONFIRMED`. `PAY018` không có Order, phải ưu tiên `NOT_EVALUATED_NO_ORDER` thay vì so `p.payment_at-o.order_at` với SQL NULL rồi gọi on-time. `PAY012` có Order nhưng invalid Order time, nên `NOT_EVALUATED_ORDER_TIME`. **Một điều kiện trong CASE trả NULL/UNKNOWN không tự là FALSE business**, vì vậy cần trạng thái thiếu tiền đề rõ ràng.

### 18.5. Kiểm SUCCESS amount positive và currency riêng

~~~sql
SELECT
    payment_id,order_id,
    payment_amount_raw_unit,currency,payment_status
FROM dq_ip_payments_canonical
WHERE payment_status='SUCCESS'
  AND (
    payment_amount_raw_unit<=0
    OR currency IS DISTINCT FROM 'VND'
  )
ORDER BY payment_id;
~~~

Kỳ vọng ba payments: `PAY009 (-500)`, `PAY011 (USD)` và `PAY013 (0)`. `PAY019 amount invalid` là FAILED nên **không có kết luận FAIL của rule SUCCESS amount>0**, nhưng vẫn có parse finding. **PAY020 late** không tự sai amount positivity/currency.


## 19. PostgreSQL: đối soát đa Payment với Order mà không fan-out

### 19.1. Cách sai: JOIN raw rồi SUM

~~~sql
-- CHỈ MINH HỌA BUG: không dùng cho doanh thu.
SELECT
    o.order_id,
    COUNT(*) AS physical_join_rows,
    SUM(p.amount_text::BIGINT)
        AS WRONG_paid_vnd
FROM dq_ip_orders AS o
JOIN dq_ip_payments AS p
  ON p.order_id=o.order_id
WHERE o.order_id='ORD014'
GROUP BY o.order_id;
~~~

Với ORD014, có 2 rows Order × 2 rows Payment = **4 JOIN rows**. Tính sai `WRONG_paid_vnd=600000`, gấp **4 lần** tín hiệu trả tiền logic `150000`. Đây là ví dụ cực rõ của **fan-out** và duplicate deliveries.

Không khắc phục bằng `SUM(DISTINCT amount)`. Nếu một Order có **hai payments hợp lệ cùng giá trị 100000**, `SUM(DISTINCT amount)` sẽ đếm **100000 thay vì 200000**. Phải khử theo **payment identity/version**, không phải theo amount.

### 19.2. Đếm physical fan-out và canonical count

~~~sql
SELECT
    COUNT(*) AS physical_join_rows,
    COUNT(DISTINCT o.order_id)
      AS distinct_order_ids,
    COUNT(DISTINCT p.payment_id)
      AS distinct_payment_ids
FROM dq_ip_orders AS o
JOIN dq_ip_payments AS p
  ON p.order_id=o.order_id
WHERE o.order_id='ORD014';
~~~

Kỳ vọng `4, 1, 1`. Nhưng `COUNT(DISTINCT payment_id)` chỉ là một count: cần kiểm `PAY014` không có conflicting payload trước khi aggregate. Hai arrivals có same ID nhưng khác amount có thể là correction hay dữ liệu xung đột, không được tự chọn.

### 19.3. Aggregate từng logical Payment trước khi so Order

~~~sql
CREATE TEMP VIEW dq_ip_positive_vnd_paid_by_order AS
SELECT
    order_id,
    COUNT(*) AS success_positive_vnd_payment_n,
    SUM(payment_amount_raw_unit)::BIGINT
      AS paid_signal_sum_vnd
FROM dq_ip_payments_canonical
WHERE payment_status='SUCCESS'
  AND currency='VND'
  AND amount_parse_state='PARSED'
  AND payment_amount_raw_unit>0
GROUP BY order_id;
~~~

View này đo **tín hiệu SUCCESS VND có amount dương** và **không tự chứng minh bank settlement**. Các failed/refund, SUCCESS âm/0, USD và parse invalid không đóng góp vào phép tổng, nhưng phải giữ các findings riêng. Số `paid_signal_sum_vnd` tại Order có thể vẫn bao gồm Payment late, orphan/status issues — để đánh giá cần join và rule khác.

### 19.4. Chỉ đối soát amount trên Order đáp ứng điều kiện về tiền

~~~sql
CREATE TEMP VIEW dq_ip_order_amount_reconciliation AS
SELECT
    o.order_id,
    o.gross_amount_vnd_or_raw_unit AS gross_vnd,
    COALESCE(p.success_positive_vnd_payment_n,0)
      AS payment_count,
    COALESCE(p.paid_signal_sum_vnd,0)
      AS paid_signal_sum_vnd,
    COALESCE(p.paid_signal_sum_vnd,0)
      -o.gross_amount_vnd_or_raw_unit
      AS paid_minus_gross_vnd,
    CASE
      WHEN p.paid_signal_sum_vnd IS NULL
        THEN 'NO_SUCCESS_PAID_SIGNAL'
      WHEN p.paid_signal_sum_vnd
           =o.gross_amount_vnd_or_raw_unit
        THEN 'AMOUNT_MATCHED'
      WHEN p.paid_signal_sum_vnd
           >o.gross_amount_vnd_or_raw_unit
        THEN 'PAID_SIGNAL_ABOVE_GROSS'
      ELSE 'PAID_SIGNAL_BELOW_GROSS'
    END AS amount_outcome
FROM dq_ip_orders_canonical AS o
LEFT JOIN dq_ip_positive_vnd_paid_by_order AS p
  ON p.order_id=o.order_id
WHERE o.order_status='CONFIRMED'
  AND o.currency='VND'
  AND o.amount_parse_state='PARSED'
  AND o.gross_amount_vnd_or_raw_unit>0;
~~~

Đây là **amount-only reconciliation** trên 11 Order đủ điều kiện về amount/currency/status; nó chưa áp đầy đủ Customer/master/time/publish-gate. Vì vậy `AMOUNT_MATCHED` không phải `GLOBAL_DATA_QUALITY_PASS`.

### 19.5. Kết quả kỳ vọng từ reconciliation

~~~sql
SELECT
    order_id,gross_vnd,payment_count,
    paid_signal_sum_vnd,
    paid_minus_gross_vnd,amount_outcome
FROM dq_ip_order_amount_reconciliation
ORDER BY order_id;
~~~

Kỳ vọng:

| Order | Gross VND | Số SUCCESS VND dương | Sum paid signal | Amount outcome |
|---|---:|---:|---:|---|
| ORD001 | 120.000 | 1 | 120.000 | MATCHED |
| ORD002 | 250.000 | **3** | **290.000** | **ABOVE by 40.000** |
| ORD003 | 70.000 | 1 | 70.000 | MATCHED |
| ORD004 | 80.000 | 1 | 80.000 | MATCHED |
| ORD005 | 99.000 | 1 | 99.000 | MATCHED |
| ORD006 | 50.000 | 1 | 50.000 | MATCHED |
| ORD009 | 50.000 | 1 | 50.000 | MATCHED |
| ORD012 | 40.000 | 1 | 40.000 | MATCHED amount; time unverified |
| ORD014 | 150.000 | **1** | 150.000 | MATCHED sau dedup |
| ORD015 | 90.000 | 1 | 90.000 | MATCHED; Customer chronology FAIL |
| ORD016 | 110.000 | 1 | 110.000 | MATCHED; Customer time UNKNOWN |
| **Tổng** | **1.109.000** | **13** | **1.149.000** | **+40.000** |

Với 11 Orders, tổng payment count bằng **13** vì ORD002 có ba SUCCESS; các Order khác mỗi đơn có một. Đây là count của **logical SUCCESS Payment VND dương** thuộc 11 Order này, không bao gồm PAY018 orphan, PAY017 trên DRAFT hoặc PAY008 thuộc Order có gross invalid.

### 19.6. Aggregation assertions

~~~sql
SELECT
    COUNT(*) AS reconcilable_order_n,
    COUNT(*) FILTER (
      WHERE amount_outcome='AMOUNT_MATCHED'
    ) AS matched_n,
    COUNT(*) FILTER (
      WHERE amount_outcome='PAID_SIGNAL_ABOVE_GROSS'
    ) AS above_n,
    COUNT(*) FILTER (
      WHERE amount_outcome='PAID_SIGNAL_BELOW_GROSS'
    ) AS below_n,
    SUM(gross_vnd) AS total_gross_vnd,
    SUM(paid_signal_sum_vnd) AS total_paid_signal_vnd
FROM dq_ip_order_amount_reconciliation;
~~~

Kỳ vọng `11,10,1,0,1109000,1149000`. **Không nói “10/11 đơn hoàn toàn đúng”** vì trong 10 matched Orders vẫn có Customer inactive, orphan, missing ID, Customer time invalid và Order date invalid.

### 19.7. Sổ thanh toán mọi SUCCESS VND dương khác scope

~~~sql
SELECT
    COUNT(*) AS logical_success_vnd_positive_n,
    SUM(payment_amount_raw_unit)::BIGINT AS amount_vnd
FROM dq_ip_payments_canonical
WHERE payment_status='SUCCESS'
  AND currency='VND'
  AND amount_parse_state='PARSED'
  AND payment_amount_raw_unit>0;
~~~

Kỳ vọng **16 logical payments**, tổng **1.321.000 VND**. Chênh **172.000 VND** so với `1.149.000` của 11 eligible-reconcilable Orders gồm **PAY008=12.000** (Order gross invalid), **PAY017=100.000** (DRAFT) và **PAY018=60.000** (orphan Payment). Đây **không phải số tiền mất**; đó là phần **ngoài amount-only reconciliation scope**, cần kiểm riêng.

### 19.8. Đối soát “đúng hạn” không được lẫn với toàn bộ SUCCESS

~~~sql
SELECT
    p.order_id,
    SUM(p.payment_amount_raw_unit)::BIGINT
      AS paid_within_sla_signal_vnd
FROM dq_ip_payments_canonical AS p
JOIN dq_ip_orders_canonical AS o
  ON o.order_id=p.order_id
WHERE p.payment_status='SUCCESS'
  AND p.currency='VND'
  AND p.payment_amount_raw_unit>0
  AND o.order_status='CONFIRMED'
  AND o.order_at IS NOT NULL
  AND p.payment_at>=o.order_at
  AND p.payment_at<=o.order_at
       + INTERVAL '10 minutes'
GROUP BY p.order_id
ORDER BY p.order_id;
~~~

Ở ORD002, kết quả **250000** từ PAY002+PAY003; PAY020 không nằm trong SLA. Ở ORD012, query không trả row vì order_at invalid. Không tự lấy absence của ORD012 trong query này làm bằng chứng **không có payment**; đúng trạng thái là `NOT_EVALUATED_ORDER_TIME` đối với SLA.

### 19.9. Thay đổi population phải tính lại KPI

Nếu producer sửa O07 từ `"12x00"` thành `"12000"` có authority, ORD007 có thể gia nhập amount-reconcilable scope trong một input version mới; denominator tăng từ 11 lên 12. Nếu source gửi thêm Payment để sửa ORD002, paid sums và outcome sẽ đổi. **Không so tỷ lệ trước/sau mà không nói rõ input snapshots, policy, source versions và thay đổi denominator.**

## 20. Chỉ số tổng hợp và cách tránh đếm trùng findings

### 20.1. Một bảng chỉ số “có thể xác minh” ở từng phạm vi

| Metric | Numerator | Denominator | Giá trị | Ghi chú |
|---|---:|---:|---:|---|
| Customer ID missing physical | 1 | 12 physical rows | **8,33%** | C11 blank |
| Customer ID duplicate-group count | 1 | 10 distinct nonblank IDs | **10,00% IDs có duplicate** | CU007 |
| Customer email missing physical | 1 | 12 | **8,33%** | C05 |
| Customer email malformed among populated | 1 | 11 nonmissing email rows | **9,09%** | C03 |
| Customer created_at parse failure | 1 | 12 | **8,33%** | C09 |
| Confirmed Order distinct IDs | 15 | 17 distinct Order IDs all statuses | **15 IDs** | Đây là population count, không phải quality rate |
| Order amount conversion failure | 1 | 15 logical confirmed | **6,67%** | ORD007 |
| Order amount nonpositive among parsed | 2 | 14 parsed confirmed | **14,29%** | ORD008/ORD013 |
| Order missing Customer key | 1 | 15 logical confirmed | **6,67%** | ORD006 |
| Physical Customer orphan among populated keys | 1 | 14 nonblank confirmed | **7,14%** | ORD005 |
| Ambiguous Customer parent among populated | 1 | 14 | **7,14%** | ORD009 |
| Customer relationship FULL PASS | 8 | 15 logical confirmed | **53,33%** | Chỉ rule family relationship, chưa là global PASS |
| Payment exact duplicate ID groups | 1 | 22 distinct payment IDs | **4,55%** | PAY014 |
| Payment amount parse failure | 1 | 22 logical payments | **4,55%** | PAY019 FAILED |
| SUCCESS amount nonpositive | 2 | 19 logical SUCCESS | **10,53%** | PAY009/PAY013 |
| SUCCESS wrong currency | 1 | 19 logical SUCCESS | **5,26%** | PAY011 |
| SUCCESS orphan Order | 1 | 19 logical SUCCESS | **5,26%** | PAY018 |
| SUCCESS on unconfirmed Order | 1 | 19 logical SUCCESS | **5,26%** | PAY017 |
| SUCCESS SLA eval coverage | 16 | 19 logical SUCCESS | **84,21%** | Exclude orphan, DRAFT, invalid order time |
| SLA late among evaluated | 1 | 16 eligible/checkable SUCCESS | **6,25%** | PAY020 |
| Amount reconciliation MATCHED | 10 | 11 reconcilable Orders | **90,91%** | Không tính global quality |
| Amount reconciliation ABOVE | 1 | 11 | **9,09%** | ORD002, +40000 |

Mỗi tỷ lệ phải gắn **run/source snapshots, rule version, time window, eligibility, data grain và evaluation state**. `8/15=53,33% relationship PASS` không thể thay cho `10/11=90,91% amount reconciliation matched`; hai phép kiểm đang trả lời **hai câu hỏi khác nhau**.

### 20.2. Lỗi chồng lấn không được cộng thẳng

Ví dụ:

- ORD007 có Order amount conversion error **và** Customer CU005 email missing.
- ORD008 có amount âm **và** Customer CU006 country XX.
- ORD002 có paid-sum overage sau late PAY020 nhưng Customer relation vẫn PASS.
- ORD014 có duplicate physical Order và duplicate Payment delivery, nhưng một logical Order/Payment sau exact dedup.
- ORD016 có Customer created_at parse error; Order parent physical exists nhưng chronology chưa thể chốt.

Nếu cộng `Order-invalid + Customer-invalid + Payment-invalid` sẽ **nhân các thực thể bị ảnh hưởng**, và có thể lẫn ba entity types vào một denominator. Cần báo:

\[
\mathrm{AffectedOrders}
=\left|
\bigcup_{\text{applicable rules}}
\{\text{distinct order keys with confirmed FAIL}\}
\right|.
\]

Nếu một rule còn UNKNOWN/NOT_EVALUATED, nó không nằm trong tập **confirmed failing keys**, nhưng phải xuất hiện ở **evaluation coverage và unresolved risks**.

### 20.3. Không cộng các mẫu số khác grain

Không cộng 12 Customer rows + 18 Order rows + 23 Payment rows rồi tính một tỷ lệ “55% dữ liệu tốt” nếu chưa định nghĩa **composite scoring model**. Nếu doanh nghiệp muốn score tổng, phải công bố **weights, eligibility, dependency dedup, unknown handling, impact** và tránh việc một lỗi Customer kéo theo hàng nghìn Orders bị chấm lỗi trùng không công bằng.

### 20.4. Dữ liệu nguồn không chứng minh accuracy ngoài hệ

Tập Customer–Order–Payment tự đối soát với nhau vẫn có thể **cùng sai**. Để kiểm accuracy cần thêm:

- Identity/KYC/CRM authoritative records để xác minh Customer thuộc đúng người.
- Order contract/version và price catalog để xác nhận item quantity/price/discount.
- PSP/bank settlement ledger để xác nhận Payment thực sự settled, refunded hoặc chargeback.
- FX rates/rounding/tax policy có hiệu lực để đổi tiền.
- Source manifest để kiểm completeness chứ không dựa vào observed raw rows.
- Audit trail và approval của corrections.

Nếu không có các nguồn này, dashboard nên dùng nhãn **internally consistent amount / source-declared SUCCESS**, không tự gọi **bank-settled accurate revenue**.

## 21. PostgreSQL: ghi findings theo rule và identity có thể kiểm toán

### 21.1. Bảng evidence ledger

~~~sql
CREATE TEMP TABLE dq_ip_findings (
    run_id TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    dimension TEXT NOT NULL,
    source_snapshot_ref TEXT NOT NULL,
    evidence_ref TEXT,
    evaluation_status TEXT NOT NULL
        CHECK (evaluation_status IN (
            'FAIL','UNKNOWN','NOT_EVALUATED'
        )),
    PRIMARY KEY (
      run_id,entity_type,entity_key,
      rule_id,policy_version
    )
);
~~~

Một row có thể đại diện một rule outcome trên một entity trong một run; production thường cần **source version, input hash, reference snapshot, time, owner, severity, approval, issue generation, correction link và audit data**. Bảng demo không được xem là thay thế đầy đủ của production finding ledger.

### 21.2. Thêm lỗi từ parse evidence

~~~sql
INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01',
    e.entity_type,e.physical_row_id,
    CASE
      WHEN e.field_name LIKE '%at_text'
        THEN 'TIMESTAMP_PARSE'
      ELSE 'AMOUNT_PARSE'
    END,
    'DQ-INTEGRATED-V1',
    e.reason_code,'VALIDITY',
    CASE e.entity_type
      WHEN 'CUSTOMER' THEN 'CUST-20261210-01'
      WHEN 'ORDER' THEN 'ORD-20261210-01'
      ELSE 'PAY-20261210-01'
    END,
    e.field_name,
    'FAIL'
FROM dq_ip_parse_errors AS e;
~~~

**Chú ý grain:** Parse finding key dùng **physical row ID** để giữ chính xác raw lỗi. Entity/business findings bên dưới dùng **logical Order/Payment IDs** sau canonicalization. Trong production nên lưu **`physical_raw_ref + logical_entity_ref`** đồng thời, tránh nhầm khi drill-down.

### 21.3. Thêm các relationship findings

~~~sql
INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01','ORDER',
    x.order_id,'ORDER_CUSTOMER_RELATION',
    'DQ-INTEGRATED-V1',
    x.relationship_outcome,
    CASE
      WHEN x.relationship_outcome IN (
        'MISSING_CHILD_KEY'
      ) THEN 'COMPLETENESS'
      WHEN x.relationship_outcome IN (
        'ORDER_TIME_NOT_EVALUATED',
        'PARENT_TIME_NOT_EVALUATED'
      ) THEN 'CONSISTENCY'
      ELSE 'REFERENTIAL'
    END,
    'ORD-20261210-01 + CUST-20261210-01',
    x.customer_key,
    CASE
      WHEN x.relationship_outcome IN (
        'ORDER_TIME_NOT_EVALUATED',
        'PARENT_TIME_NOT_EVALUATED'
      ) THEN 'NOT_EVALUATED'
      ELSE 'FAIL'
    END
FROM dq_ip_order_customer_eval AS x
WHERE x.relationship_outcome<>'PASS';
~~~

Ở đây `ORD012` và `ORD016` được lưu là **NOT_EVALUATED** cho family chronology, không biến thành confirmed data FAIL. `ORD005` physical orphan, `ORD006` missing key, `ORD009` ambiguous và `ORD015` created-after-order giữ chính xác reason codes.

### 21.4. Thêm Payment timing và status findings

~~~sql
INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01','PAYMENT',
    x.payment_id,'PAYMENT_REFERENCE_STATUS',
    'DQ-INTEGRATED-V1',
    x.reference_status_outcome,
    'CONSISTENCY',
    'PAY-20261210-01 + ORD-20261210-01',
    x.order_id,'FAIL'
FROM dq_ip_payment_order_eval AS x
WHERE x.reference_status_outcome
    <>'REFERENCE_OR_STATUS_OK';

INSERT INTO dq_ip_findings (
    run_id,entity_type,entity_key,rule_id,
    policy_version,reason_code,dimension,
    source_snapshot_ref,evidence_ref,evaluation_status
)
SELECT
    'RUN-20261210-01','PAYMENT',
    x.payment_id,'PAYMENT_SLA',
    'DQ-INTEGRATED-V1',
    x.timing_outcome,
    'TIMELINESS',
    'PAY-20261210-01 + ORD-20261210-01',
    x.order_id,
    CASE
      WHEN x.timing_outcome='LATE_AFTER_SLA'
        THEN 'FAIL'
      ELSE 'NOT_EVALUATED'
    END
FROM dq_ip_payment_order_eval AS x
WHERE x.payment_status='SUCCESS'
  AND x.timing_outcome IN (
    'LATE_AFTER_SLA',
    'NOT_EVALUATED_NO_ORDER',
    'NOT_EVALUATED_ORDER_TIME'
  );
~~~

**Quan trọng:** `NOT_APPLICABLE_NON_CONFIRMED` được loại khỏi bảng findings này và phải được ghi vào **rule-evaluation ledger riêng có trạng thái NOT_APPLICABLE**, không được gộp với `NOT_EVALUATED` trong metric coverage. `PAY017` là Order DRAFT, nên rule SLA **không áp dụng**, khác với `PAY018` thiếu Order và `PAY012` thiếu typed Order time. Rule-evaluation ledger đầy đủ được giải thích ở mục tiếp theo.

### 21.5. Đếm theo findings và theo thực thể

~~~sql
SELECT
    entity_type,evaluation_status,
    COUNT(*) AS finding_rows,
    COUNT(DISTINCT entity_key)
      AS affected_entity_keys
FROM dq_ip_findings
GROUP BY entity_type,evaluation_status
ORDER BY entity_type,evaluation_status;
~~~

Do một Payment có thể đồng thời có `PAYMENT_REFERENCE_STATUS` và `PAYMENT_SLA` findings, **`COUNT(*)` có thể lớn hơn `COUNT(DISTINCT entity_key)`**. Dùng `COUNT(DISTINCT)` chỉ sau khi quyết định grain và rule version; nếu muốn theo business Order impact từ Payment findings, cần map Payment→Order với reference resolution và tránh orphan.

### 21.6. Sổ phiên bản và quy tắc idempotency

Một evaluation key production có thể là:

~~~text
(run_id,source_snapshot_id,
 entity_type,tenant_id,entity_business_key,
 source_version,rule_id,policy_version,
 evaluation_generation)
~~~

Điểm ghi bất biến: **cùng key/generation không tạo hai terminal results**. Một correction được duyệt có new source version + evaluation generation, giữ `superseded_evaluation_id` và `approved_correction_id`. Các lần retry cùng input không được làm tăng affected-entity count hoặc tạo incident mới vô hạn.

**Không cập nhật một finding cũ từ FAIL sang PASS mà mất history.** Khi sửa đúng, tạo **new evaluation**, so old/new key sets và đóng issue khi đủ nguồn, kiểm lại và downstream reconciliation.


## 22. Sổ đánh giá quy tắc: PASS, FAIL, UNKNOWN, NOT_EVALUATED và NOT_APPLICABLE

Sổ findings ở mục 21 lưu **những vấn đề và điều kiện chưa chốt**. Để tính **rule coverage** chuẩn, cần có sổ trạng thái theo **tất cả planned/applicable rule evaluations**, bao gồm PASS. Nếu chỉ lưu finding FAIL thì SQL `COUNT(*)=0` có thể có nghĩa dữ liệu sạch hoặc **không chạy phép kiểm nào**.

### 22.1. Mô hình trạng thái đầy đủ

| State | Ý nghĩa | Có tính vào completed PASS/FAIL? |
|---|---|---|
| **PASS** | Rule đã chạy đủ evidence và điều kiện đạt | Có |
| **FAIL** | Rule đã chạy đủ evidence và có vi phạm | Có |
| **NOT_EVALUATED** | Rule phụ thuộc field/reference chưa đủ; hoặc bị skip có lý do | Không |
| **UNKNOWN** | Không đủ authority/source readiness để quyết định | Không |
| **CHECK_ERROR** | Validator bị timeout/failed/partial | Không |
| **NOT_APPLICABLE** | Chính sách chứng minh rule không áp dụng | Không tính planned-applicable denominator |
| **EXEMPTED** | Ngoại lệ được duyệt, giữ evidence gốc và expiry | Không biến data FAIL thành PASS |

Ví dụ PAY017 là SUCCESS trên Order DRAFT. Nó có **FAIL ở rule trạng thái**, nhưng **NOT_APPLICABLE ở rule SLA dành cho CONFIRMED Orders**. Đây không phải vì checker thiếu dữ liệu. PAY018 không có Order parent nên **UNKNOWN/NOT_EVALUATED ở SLA**, không được tự gọi on-time. PAY012 có Order nhưng `order_at` invalid nên SLA cũng chưa đánh giá được.

### 22.2. SQL minh họa rule-evaluation states cho SLA

~~~sql
CREATE TEMP VIEW dq_ip_payment_sla_states AS
SELECT
    payment_id,order_id,payment_status,
    timing_outcome,
    CASE
      WHEN payment_status<>'SUCCESS'
        THEN 'NOT_APPLICABLE'
      WHEN timing_outcome='NOT_APPLICABLE_NON_CONFIRMED'
        THEN 'NOT_APPLICABLE'
      WHEN timing_outcome IN (
        'NOT_EVALUATED_NO_ORDER',
        'NOT_EVALUATED_ORDER_TIME'
      ) THEN 'NOT_EVALUATED'
      WHEN timing_outcome='WITHIN_SLA'
        THEN 'PASS'
      WHEN timing_outcome IN (
        'LATE_AFTER_SLA',
        'PAYMENT_BEFORE_ORDER'
      ) THEN 'FAIL'
      ELSE 'CHECK_ERROR'
    END AS rule_state
FROM dq_ip_payment_order_eval;
~~~

~~~sql
SELECT rule_state,COUNT(*) AS logical_payments
FROM dq_ip_payment_sla_states
GROUP BY rule_state
ORDER BY rule_state;
~~~

Kỳ vọng:

~~~text
PASS           15
FAIL            1
NOT_EVALUATED   2
NOT_APPLICABLE  4
TOTAL          22
~~~

Trong bốn NOT_APPLICABLE có **2 FAILED, 1 REFUNDED và 1 SUCCESS trên DRAFT Order**. Hai NOT_EVALUATED là **PAY018 orphan Order** và **PAY012 invalid Order time**.

### 22.3. Hai định nghĩa coverage cần gọi đúng tên

**Tỷ lệ đã đánh giá trên tất cả SUCCESS payments:**

\[
\mathrm{CompletedAmongSuccess}=\frac{16}{19}
\approx\boxed{84{,}21\%}.
\]

Nó bao gồm 1 SUCCESS trên DRAFT ở mẫu số rộng, nên đây **không phải mẫu số của rule chỉ áp dụng cho Order CONFIRMED**.

**Required/potentially applicable SLA rule coverage** (giả định loại 1 SUCCESS trên DRAFT là NOT_APPLICABLE, nhưng giữ 1 orphan chưa đủ bằng chứng trong tập planned):

\[
\mathrm{SlaRuleEvaluationCoverage}
=\frac{15\ \mathrm{PASS}+1\ \mathrm{FAIL}}
{19\ \mathrm{SUCCESS}-1\ \mathrm{known\ NOT\_APPLICABLE}}
=\frac{16}{18}
\approx\boxed{88{,}89\%}.
\]

Trong 16 evaluations hoàn tất:

\[
\mathrm{SlaPassGivenCompleted}=\frac{15}{16}
=\boxed{93{,}75\%}.
\]

**Không công bố “93,75% toàn bộ Payment đúng hạn”**: còn 2 cases chưa đủ điều kiện đánh giá và 1 known not-applicable. Khi resolution của PAY018 cho biết không phải Order CONFIRMED, planned denominator phải cập nhật theo policy version với evidence; không tự để số 18 là vĩnh viễn.

### 22.4. Điều kiện bảo toàn per-rule evaluation

Mỗi `(run,entity,rule,policy,source_version)` phải có **đúng một** terminal evaluation state hoặc một trạng thái pending có giới hạn/owner. Các retry attempts không được tạo hai terminal outcomes. Nếu pipeline dừng giữa chừng, cần có `planned_rules−completed_rules` để báo coverage gap.

Một điều kiện chốt publishing có thể là:

~~~text
required_rule_coverage >= approved_minimum
AND no_critical_unresolved_FAIL
AND no_critical_UNKNOWN_or_CHECK_ERROR
AND source_and_reference_snapshots_approved
AND consumer_contract_allows_publication
~~~

Đây là ví dụ **policy expression**, không phải áp đặt universal threshold. Có consumer vẫn có thể nhận PROVISIONAL dữ liệu chưa đầy đủ theo thỏa thuận, nhưng họ phải được thông báo rõ scope, exceptions và rủi ro.

## 23. PostgreSQL: numeric profiling, phân vị và anomaly candidates

Sau khi giữ data-quality dimensions riêng, vẫn cần khảo sát **phân phối giá trị** để phát hiện outliers và drift. Không được suy outlier là dữ liệu sai; đây là một **tín hiệu cần điều tra**.

### 23.1. Tập amount phù hợp để so thống kê

Ta chỉ lấy **logical CONFIRMED Orders** có gross amount parse được, currency VND và amount dương. Tập gồm 11 amounts:

~~~text
40000, 50000, 50000, 70000, 80000,
90000, 99000, 110000, 120000, 150000, 250000
~~~

Đây là population **amount-eligible**, không phải toàn bộ 18 raw Order rows. ORD007 invalid, ORD008 âm, ORD010 USD, ORD013 zero bị loại khỏi tập tính percentiles theo mục đích này nhưng vẫn cần findings/coverage report.

### 23.2. Query PostgreSQL

~~~sql
SELECT
    COUNT(*) AS order_count,
    MIN(gross_amount_vnd_or_raw_unit) AS min_amount,
    PERCENTILE_CONT(0.25) WITHIN GROUP (
      ORDER BY gross_amount_vnd_or_raw_unit
    ) AS p25,
    PERCENTILE_CONT(0.50) WITHIN GROUP (
      ORDER BY gross_amount_vnd_or_raw_unit
    ) AS median,
    PERCENTILE_CONT(0.75) WITHIN GROUP (
      ORDER BY gross_amount_vnd_or_raw_unit
    ) AS p75,
    MAX(gross_amount_vnd_or_raw_unit) AS max_amount
FROM dq_ip_orders_canonical
WHERE order_status='CONFIRMED'
  AND currency='VND'
  AND amount_parse_state='PARSED'
  AND gross_amount_vnd_or_raw_unit>0;
~~~

Kỳ vọng:

| n | Min | P25 | Median | P75 | Max |
|---:|---:|---:|---:|---:|---:|
| 11 | 40.000 | **60.000** | **90.000** | **115.000** | 250.000 |

IQR:

\[
\mathrm{IQR}=115000-60000=\boxed{55000}.
\]

Ngưỡng upper Tukey \(Q_3+1{,}5\times IQR=115000+82500=197500\). `ORD002=250000` vượt 197500 và có thể được gắn **OUTLIER_CANDIDATE**. Tuy nhiên ORD002 có **hai khoản thanh toán hợp lệ cộng đúng 250000 trong 10 phút**; giá trị lớn tự nó **không phải lỗi**.

### 23.3. Phân vị không thay thế domain rule

Nếu data product có business max 1 triệu VND và một Order giá 250000, nó **không vi phạm max** dù vượt Tukey outlier threshold. Ngược lại, Order amount -500 có thể không bị flag bởi một số thuật toán thống kê nếu bị exclude khỏi sample, nhưng vẫn **vi phạm positivity rule**. Cần giữ hai nhóm checks:

- **Deterministic business rules**: constraints đã phê duyệt.
- **Statistical anomaly signals**: cần baseline, sample size, seasonality, segmentation và human/business review.

Không dùng IQR/PSI làm “sự thật khách hàng thanh toán sai”. Cũng không trộn USD vào VND phân vị bằng cách coi chúng cùng đơn vị.

### 23.4. Drift giữa các kỳ cần baseline hợp lệ

Nếu tháng này có nhiều Order 250000 hơn tháng trước, phân phối có thể dịch chuyển vì promotion, channel mix, producer unit bug hoặc mất phân vùng. Trước khi dùng PSI/KS/quantile shift:

1. Kiểm kỳ và population CLOSED/EXHAUSTIVE.
2. Chọn cùng policy currency/status/tenant.
3. Giữ bins/normalization/baseline version.
4. Kiểm sample size và low-count bins.
5. So source/channel/customer cohort để tránh Simpson's paradox.
6. Nêu rõ drift là **tín hiệu**, không phải số records sai.
7. Chỉ cập nhật baseline sau business review.

## 24. Những bất biến giúp phát hiện lỗi tính toán hoặc lỗi pipeline

Các bất biến không thay thế data quality rules, nhưng giúp phát hiện **phép đo sai**, fan-out hoặc ghi kết quả thiếu.

| Invariant | Vì sao quan trọng | Expected fixture |
|---|---|---|
| Source rows được chốt đúng | Không tự đo trên phần dữ liệu thiếu | Customer 12, Order 18, Payment 23 |
| Order business identity conservation | Physical vs canonical | 18 physical / 17 logical, 1 exact extra |
| Payment business identity conservation | Không nhân arrivals | 23 physical / 22 logical, 1 exact extra |
| Confirmed Order scope | Không đếm DRAFT/CANCELLED | 16 physical / 15 logical |
| Customer ID missing/duplicate | Không giả unique | 1 blank, CU007 duplicate 2 rows |
| Parser coverage trên raw | Không dùng COALESCE(0) | Customer time 11/12; Order amount 17/18; Order time 17/18; Payment amount 22/23 |
| Order relationship outcome conservation | Một terminal relationship outcome/confirmed logical Order | 8 PASS + 7 other =15 |
| Payment status physical counts | FAILED không tính SUCCESS amount | 20 SUCCESS, 2 FAILED, 1 REFUNDED |
| Payment status canonical counts | Một logical Payment ID | 19 SUCCESS, 2 FAILED, 1 REFUNDED |
| Payment ref status outcomes | Không bỏ Payment orphan | 20 ref/status okay +1 orphan +1 DRAFT SUCCESS=22 |
| SLA evaluation states | Không biến UNKNOWN thành PASS | 15 PASS +1 FAIL +2 NOT_EVALUATED +4 NOT_APPLICABLE=22 |
| Money reconciliation scope | Không cộng foreign currency | 11 Orders; gross1109000, signal paid1149000 |
| Amount matches vs mismatches | Không lấy match=GLOBAL PASS | 10 matched,1 above |
| Positive VND SUCCESS signals across all logical payments | Không nhân duplicate | 16 payments, total1321000 |
| Full source authority | “Not found” cần CLOSED reference | Fixture giả CLOSED, production phải chứng minh |
| Output transaction | Findings+metrics+publication nhất quán | Không tự khẳng định từ bảng raw |
| Replay idempotency | Same event/source version không nhân issue | Same evaluation key không có 2 terminal states |

### 24.1. SQL golden assertions

~~~sql
DO $check$
DECLARE
  nc INTEGER;
  no INTEGER;
  np INTEGER;
  logical_order_n INTEGER;
  logical_payment_n INTEGER;
  confirmed_order_n INTEGER;
  success_payment_n INTEGER;
  relationship_pass INTEGER;
  recon_order_n INTEGER;
  matched_n INTEGER;
  above_n INTEGER;
  gross_sum BIGINT;
  paid_sum BIGINT;
BEGIN
  SELECT COUNT(*) INTO nc FROM dq_ip_customers;
  SELECT COUNT(*) INTO no FROM dq_ip_orders;
  SELECT COUNT(*) INTO np FROM dq_ip_payments;

  SELECT COUNT(*) INTO logical_order_n
  FROM dq_ip_orders_canonical;

  SELECT COUNT(*) INTO logical_payment_n
  FROM dq_ip_payments_canonical;

  SELECT COUNT(*) INTO confirmed_order_n
  FROM dq_ip_orders_canonical
  WHERE order_status='CONFIRMED';

  SELECT COUNT(*) INTO success_payment_n
  FROM dq_ip_payments_canonical
  WHERE payment_status='SUCCESS';

  SELECT COUNT(*) INTO relationship_pass
  FROM dq_ip_order_customer_eval
  WHERE relationship_outcome='PASS';

  SELECT
    COUNT(*),
    COUNT(*) FILTER (
      WHERE amount_outcome='AMOUNT_MATCHED'
    ),
    COUNT(*) FILTER (
      WHERE amount_outcome='PAID_SIGNAL_ABOVE_GROSS'
    ),
    SUM(gross_vnd),
    SUM(paid_signal_sum_vnd)
  INTO
    recon_order_n,matched_n,above_n,
    gross_sum,paid_sum
  FROM dq_ip_order_amount_reconciliation;

  IF nc<>12 OR no<>18 OR np<>23
     OR logical_order_n<>17
     OR logical_payment_n<>22
     OR confirmed_order_n<>15
     OR success_payment_n<>19
     OR relationship_pass<>8
     OR recon_order_n<>11
     OR matched_n<>10
     OR above_n<>1
     OR gross_sum<>1109000
     OR paid_sum<>1149000
  THEN
    RAISE EXCEPTION
      'Integrated DQ fixture or rule mismatch';
  END IF;
END
$check$;
~~~

Đây là **golden fixture assertions**, không phải target values cố định cho dữ liệu thật. Trong production expected population và rule results phải dựa trên approved manifest/rule catalog; không đặt `expected PASS=8` rồi chỉnh nguồn cho hợp.

### 24.2. Negative tests quan trọng hơn một PASS test

Một hệ `PASS` khi data sạch nhưng cũng PASS khi source thiếu bảng, query bị timeout hoặc parser bỏ qua malformed records là không an toàn. Golden tests cần chứng minh:

- Không có Customer source snapshot ⇒ referential UNKNOWN, không cho tất cả Orders PASS.
- Parse thất bại ⇒ dependent amount/time rules NOT_EVALUATED, không business FAIL giả.
- Customer CU007 conflict ⇒ không chọn arbitrary parent.
- Order ORD014/PAY014 duplicates ⇒ không nhân 4× amount.
- Payment PAY018 orphan ⇒ vẫn giữ một finding, không biến mất do INNER JOIN.
- Payment PAY017 trên DRAFT ⇒ state inconsistency, không chấm SLA áp dụng như confirmed Order.
- Payment PAY020 late ⇒ có flag và reconciliation thay đổi nếu tính toàn bộ current snapshot.
- Same source correction retry ⇒ không tạo hai logical payments hoặc hai findings cùng generation.
- Source/consumer version mismatch ⇒ hold/provisional, không publish new FINAL từ stale metric.


## 25. Java 17: khảo sát ba tập và đối soát theo logical identity

Bài SQL cho thấy cách triển khai theo tập hợp. Ví dụ `IntegratedDataQualityDemo.java` dùng **JDK 17 chuẩn, không có dependency bên ngoài**, minh họa cùng bộ synthetic 12 Customer, 18 Order, 23 Payment, parser có mã lỗi, duplicate-identity guard và các chỉ số ở đúng grain.

**Giới hạn:** Java demo giữ toàn bộ source trong memory, không có DB transaction, schema registry, MDM authority, PSP settlement, streaming checkpoint hoặc RBAC. Nó không bảo đảm crash recovery; production cần source manifests, persistent ledger, idempotent outbox và quy trình QA riêng. **Trong STEP 4 không thực thi mã**, kết quả bên dưới là output mong đợi khi người học chạy.

### 25.1. Mã nguồn tự chứa — dữ liệu và model

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class IntegratedDataQualityDemo {

    record Customer(
        String sourceRow,
        String id,
        String email,
        String country,
        String status,
        String createdText
    ) {}

    record Order(
        String sourceRow,
        String id,
        String customerId,
        String orderAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record Payment(
        String sourceRow,
        String id,
        String orderId,
        String paymentAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record OrderPayload(
        String customerId,
        String orderAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record PaymentPayload(
        String orderId,
        String paymentAtText,
        String amountText,
        String currency,
        String status
    ) {}

    record Parsed<T>(
        T value,
        String errorCode
    ) {
        boolean ok() {
            return errorCode==null;
        }

        static <T> Parsed<T> success(T value) {
            return new Parsed<>(value,null);
        }

        static <T> Parsed<T> failure(String code) {
            return new Parsed<>(null,code);
        }
    }

    static String at(String day,String hhmm) {
        return day+"T"+hhmm+":00+07:00";
    }

    static String atDay(String hhmm) {
        return at("2026-12-09",hhmm);
    }

    static String inputTime(String value) {
        return value.contains("T")
            ? value
            : atDay(value);
    }

    static Customer c(
        String row,String id,String email,
        String country,String status,
        String day,String hhmm
    ) {
        return new Customer(
            row,id,email,country,status,at(day,hhmm));
    }

    static Order o(
        String row,String id,String customerId,
        String time,String amount,
        String currency,String status
    ) {
        return new Order(
            row,id,customerId,inputTime(time),
            amount,currency,status);
    }

    static Payment p(
        String row,String id,String orderId,
        String time,String amount,
        String currency,String status
    ) {
        return new Payment(
            row,id,orderId,inputTime(time),
            amount,currency,status);
    }

    static List<Customer> customers() {
        return List.of(
            c("C01","CU001","an@example.test",
                "VN","ACTIVE","2026-12-01","08:00"),
            c("C02","CU002","binh@example.test",
                "VN","ACTIVE","2026-12-02","08:00"),
            c("C03","CU003","chi.example.test",
                "VN","ACTIVE","2026-12-03","08:00"),
            c("C04","CU004","dung@example.test",
                "VN","INACTIVE","2026-12-03","08:00"),
            c("C05","CU005",null,
                "VN","ACTIVE","2026-12-03","09:00"),
            c("C06","CU006","em@example.test",
                "XX","ACTIVE","2026-12-03","10:00"),
            c("C07","CU007","phuong@example.test",
                "VN","ACTIVE","2026-12-04","08:00"),
            c("C08","CU007","phuong2@example.test",
                "VN","ACTIVE","2026-12-04","08:00"),
            c("C09","CU008","gia@example.test",
                "VN","ACTIVE","2026-02-30","09:00"),
            c("C10","CU009","han@example.test",
                "VN","ACTIVE","2026-12-05","08:00"),
            c("C11","   ","noid@example.test",
                "VN","ACTIVE","2026-12-05","09:00"),
            c("C12","CU010","kiet@example.test",
                "VN","ACTIVE","2026-12-10","08:00")
        );
    }

    static List<Order> orders() {
        return List.of(
            o("O01","ORD001","CU001","09:00",
                "120000","VND","CONFIRMED"),
            o("O02","ORD002","CU002","09:10",
                "250000","VND","CONFIRMED"),
            o("O03","ORD003","CU003","09:20",
                "70000","VND","CONFIRMED"),
            o("O04","ORD004","CU004","09:30",
                "80000","VND","CONFIRMED"),
            o("O05","ORD005","CU999","09:40",
                "99000","VND","CONFIRMED"),
            o("O06","ORD006","   ","09:45",
                "50000","VND","CONFIRMED"),
            o("O07","ORD007","CU005","10:00",
                "12x00","VND","CONFIRMED"),
            o("O08","ORD008","CU006","10:10",
                "-500","VND","CONFIRMED"),
            o("O09","ORD009","CU007","10:20",
                "50000","VND","CONFIRMED"),
            o("O10","ORD010","CU001","10:30",
                "200000","USD","CONFIRMED"),
            o("O11","ORD011","CU002","10:40",
                "300000","VND","CANCELLED"),
            o("O12","ORD012","CU001",
                "2026-02-30T12:00:00+07:00",
                "40000","VND","CONFIRMED"),
            o("O13","ORD013","CU001","12:00",
                "0","VND","CONFIRMED"),
            o("O14","ORD014","CU009","12:10",
                "150000","VND","CONFIRMED"),
            o("O15","ORD014","CU009","12:10",
                "150000","VND","CONFIRMED"),
            o("O16","ORD015","CU010","12:20",
                "90000","VND","CONFIRMED"),
            o("O17","ORD016","CU008","13:00",
                "110000","VND","CONFIRMED"),
            o("O18","ORD017","CU001","14:00",
                "100000","VND","DRAFT")
        );
    }

    static List<Payment> payments() {
        return List.of(
            p("P01","PAY001","ORD001","09:05",
                "120000","VND","SUCCESS"),
            p("P02","PAY002","ORD002","09:15",
                "100000","VND","SUCCESS"),
            p("P03","PAY003","ORD002","09:18",
                "150000","VND","SUCCESS"),
            p("P04","PAY004","ORD003","09:30",
                "70000","VND","SUCCESS"),
            p("P05","PAY005","ORD004","09:35",
                "80000","VND","SUCCESS"),
            p("P06","PAY006","ORD005","09:50",
                "99000","VND","SUCCESS"),
            p("P07","PAY007","ORD006","09:50",
                "50000","VND","SUCCESS"),
            p("P08","PAY008","ORD007","10:05",
                "12000","VND","SUCCESS"),
            p("P09","PAY009","ORD008","10:15",
                "-500","VND","SUCCESS"),
            p("P10","PAY010","ORD009","10:25",
                "50000","VND","SUCCESS"),
            p("P11","PAY011","ORD010","10:35",
                "200000","USD","SUCCESS"),
            p("P12","PAY012","ORD012","12:10",
                "40000","VND","SUCCESS"),
            p("P13","PAY013","ORD013","12:05",
                "0","VND","SUCCESS"),
            p("P14","PAY014","ORD014","12:20",
                "150000","VND","SUCCESS"),
            p("P15","PAY014","ORD014","12:20",
                "150000","VND","SUCCESS"),
            p("P16","PAY015","ORD015","12:25",
                "90000","VND","SUCCESS"),
            p("P17","PAY016","ORD016","13:05",
                "110000","VND","SUCCESS"),
            p("P18","PAY017","ORD017","14:05",
                "100000","VND","SUCCESS"),
            p("P19","PAY018","ORD999","14:30",
                "60000","VND","SUCCESS"),
            p("P20","PAY019","ORD001","09:07",
                "abc","VND","FAILED"),
            p("P21","PAY020","ORD002",
                "2026-12-10T10:00:00+07:00",
                "40000","VND","SUCCESS"),
            p("P22","PAY021","ORD001","09:08",
                "20000","VND","FAILED"),
            p("P23","PAY022","ORD017","14:15",
                "30000","VND","REFUNDED")
        );
    }


    static String key(String value) {
        if (value==null) return null;
        String trimmed=value.trim();
        return trimmed.isEmpty()?null:trimmed;
    }

    static Parsed<Long> parseMoney(String value) {
        if (value==null || value.trim().isEmpty()) {
            return Parsed.failure(
                "MISSING_REQUIRED_AMOUNT");
        }

        String text=value.trim();

        if (!text.matches("-?[0-9]+")) {
            return Parsed.failure(
                "INVALID_INTEGER_TEXT");
        }

        try {
            return Parsed.success(
                Long.parseLong(text));
        } catch (NumberFormatException overflow) {
            return Parsed.failure(
                "OUT_OF_RANGE_LONG");
        }
    }

    static Parsed<Instant> parseTime(String value) {
        if (value==null || value.trim().isEmpty()) {
            return Parsed.failure(
                "MISSING_REQUIRED_TIME");
        }

        String text=value.trim();
        boolean hasOffset=text.endsWith("Z")
            || text.matches(
                ".*[+-][0-9]{2}:[0-9]{2}$");

        if (!hasOffset) {
            return Parsed.failure("MISSING_OFFSET");
        }

        try {
            return Parsed.success(
                OffsetDateTime.parse(
                    text,
                    DateTimeFormatter.ISO_OFFSET_DATE_TIME
                ).toInstant());
        } catch (DateTimeParseException invalid) {
            return Parsed.failure(
                "INVALID_OFFSET_DATETIME");
        }
    }

    static OrderPayload content(Order o) {
        return new OrderPayload(
            o.customerId(),o.orderAtText(),
            o.amountText(),o.currency(),o.status());
    }

    static PaymentPayload content(Payment p) {
        return new PaymentPayload(
            p.orderId(),p.paymentAtText(),
            p.amountText(),p.currency(),p.status());
    }

    static Map<String,Order> canonicalOrders(
        List<Order> raw
    ) {
        Map<String,Order> out=new LinkedHashMap<>();

        for (Order o : raw) {
            Order old=out.putIfAbsent(o.id(),o);

            if (old!=null
                && !content(old).equals(content(o))) {
                // An actual pipeline would quarantine
                // the conflicting key and retain both.
                throw new IllegalStateException(
                    "CONFLICTING_ORDER "+o.id());
            }
        }

        return out;
    }

    static Map<String,Payment> canonicalPayments(
        List<Payment> raw
    ) {
        Map<String,Payment> out=new LinkedHashMap<>();

        for (Payment p : raw) {
            Payment old=out.putIfAbsent(p.id(),p);

            if (old!=null
                && !content(old).equals(content(p))) {
                throw new IllegalStateException(
                    "CONFLICTING_PAYMENT "+p.id());
            }
        }

        return out;
    }

    static Map<String,List<Customer>> customersById(
        List<Customer> raw
    ) {
        Map<String,List<Customer>> refs=
            new LinkedHashMap<>();

        for (Customer c : raw) {
            String id=key(c.id());

            if (id!=null) {
                refs.computeIfAbsent(
                    id,k -> new ArrayList<>()).add(c);
            }
        }

        return refs;
    }

    enum Relationship {
        PASS,
        MISSING_CHILD_KEY,
        ORPHAN_NO_PARENT,
        PARENT_INACTIVE,
        AMBIGUOUS_PARENT,
        ORDER_TIME_NOT_EVALUATED,
        PARENT_TIME_NOT_EVALUATED,
        CUSTOMER_CREATED_AFTER_ORDER
    }

    static Relationship relationship(
        Order order,
        Map<String,List<Customer>> references
    ) {
        String customerKey=key(order.customerId());

        if (customerKey==null) {
            return Relationship.MISSING_CHILD_KEY;
        }

        List<Customer> candidates=
            references.getOrDefault(
                customerKey,List.of());

        if (candidates.isEmpty()) {
            return Relationship.ORPHAN_NO_PARENT;
        }

        List<Customer> active=candidates.stream()
            .filter(c ->
                "ACTIVE".equals(c.status()))
            .toList();

        if (active.isEmpty()) {
            return Relationship.PARENT_INACTIVE;
        }

        if (active.size()>1) {
            return Relationship.AMBIGUOUS_PARENT;
        }

        Parsed<Instant> orderTime=
            parseTime(order.orderAtText());

        if (!orderTime.ok()) {
            return Relationship.ORDER_TIME_NOT_EVALUATED;
        }

        Parsed<Instant> customerTime=
            parseTime(active.get(0).createdText());

        if (!customerTime.ok()) {
            return Relationship.PARENT_TIME_NOT_EVALUATED;
        }

        if (customerTime.value().isAfter(
            orderTime.value())) {
            return Relationship.CUSTOMER_CREATED_AFTER_ORDER;
        }

        return Relationship.PASS;
    }

    enum Sla {
        PASS,
        FAIL_LATE,
        FAIL_BEFORE_ORDER,
        NOT_EVALUATED_NO_ORDER,
        NOT_EVALUATED_ORDER_TIME,
        NOT_APPLICABLE
    }

    static Sla sla(
        Payment payment,
        Map<String,Order> orders
    ) {
        if (!"SUCCESS".equals(payment.status())) {
            return Sla.NOT_APPLICABLE;
        }

        Order order=orders.get(payment.orderId());

        if (order==null) {
            return Sla.NOT_EVALUATED_NO_ORDER;
        }

        if (!"CONFIRMED".equals(order.status())) {
            return Sla.NOT_APPLICABLE;
        }

        Parsed<Instant> orderTime=
            parseTime(order.orderAtText());

        if (!orderTime.ok()) {
            return Sla.NOT_EVALUATED_ORDER_TIME;
        }

        Parsed<Instant> paymentTime=
            parseTime(payment.paymentAtText());

        if (!paymentTime.ok()) {
            // The fixture has no invalid payment time.
            throw new IllegalStateException(
                "PAYMENT_TIME_UNAVAILABLE "+
                payment.id());
        }

        Duration delay=Duration.between(
            orderTime.value(),paymentTime.value());

        if (delay.isNegative()) {
            return Sla.FAIL_BEFORE_ORDER;
        }

        if (delay.compareTo(
            Duration.ofMinutes(10))>0) {
            return Sla.FAIL_LATE;
        }

        return Sla.PASS;
    }

    static void require(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual);
        }
    }

    static void require(
        boolean condition,String label
    ) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static String pct(
        int numerator,int denominator
    ) {
        if (denominator==0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }


    public static void main(String[] args) {
        List<Customer> customerRaw=customers();
        List<Order> orderRaw=orders();
        List<Payment> paymentRaw=payments();

        Map<String,List<Customer>> customerRefs=
            customersById(customerRaw);
        Map<String,Order> orderById=
            canonicalOrders(orderRaw);
        Map<String,Payment> paymentById=
            canonicalPayments(paymentRaw);

        int customerBlankIds=0;
        int customerDateParsed=0;
        int orderAmountParsed=0;
        int orderTimeParsed=0;
        int paymentAmountParsed=0;

        for (Customer c : customerRaw) {
            if (key(c.id())==null) customerBlankIds++;
            if (parseTime(c.createdText()).ok()) {
                customerDateParsed++;
            }
        }

        for (Order o : orderRaw) {
            if (parseMoney(o.amountText()).ok()) {
                orderAmountParsed++;
            }
            if (parseTime(o.orderAtText()).ok()) {
                orderTimeParsed++;
            }
        }

        for (Payment p : paymentRaw) {
            if (parseMoney(p.amountText()).ok()) {
                paymentAmountParsed++;
            }
        }

        int confirmed=0;
        int confirmedAmountParsed=0;
        int confirmedAmountNonpositive=0;

        Map<String,Relationship> relationshipByOrder=
            new LinkedHashMap<>();
        Map<Relationship,Integer> relationshipCounts=
            new LinkedHashMap<>();

        for (Relationship relationship :
            Relationship.values()) {
            relationshipCounts.put(relationship,0);
        }

        for (Order order : orderById.values()) {
            if (!"CONFIRMED".equals(order.status())) {
                continue;
            }

            confirmed++;

            Parsed<Long> amount=
                parseMoney(order.amountText());

            if (amount.ok()) {
                confirmedAmountParsed++;

                if (amount.value()<=0) {
                    confirmedAmountNonpositive++;
                }
            }

            Relationship relationship=
                relationship(order,customerRefs);

            relationshipByOrder.put(
                order.id(),relationship);
            relationshipCounts.merge(
                relationship,1,Integer::sum);
        }

        int successLogical=0;
        int successNonpositive=0;
        int successWrongCurrency=0;
        int successOrphanOrder=0;
        int successOnDraft=0;
        int positiveSuccessVndCount=0;

        BigInteger positiveSuccessVndSum=
            BigInteger.ZERO;

        Map<String,BigInteger> paidByOrder=
            new HashMap<>();

        Map<String,Sla> slaByPayment=
            new LinkedHashMap<>();
        Map<Sla,Integer> slaCounts=
            new LinkedHashMap<>();

        for (Sla state : Sla.values()) {
            slaCounts.put(state,0);
        }

        for (Payment payment : paymentById.values()) {
            Sla state=sla(payment,orderById);

            slaByPayment.put(payment.id(),state);
            slaCounts.merge(state,1,Integer::sum);

            if (!"SUCCESS".equals(payment.status())) {
                continue;
            }

            successLogical++;
            Parsed<Long> amount=
                parseMoney(payment.amountText());

            if (amount.ok()
                && amount.value()<=0) {
                successNonpositive++;
            }

            if (!"VND".equals(payment.currency())) {
                successWrongCurrency++;
            }

            Order parent=
                orderById.get(payment.orderId());

            if (parent==null) {
                successOrphanOrder++;
            } else if (!"CONFIRMED".equals(
                parent.status())) {
                successOnDraft++;
            }

            if (amount.ok()
                && amount.value()>0
                && "VND".equals(payment.currency())) {
                BigInteger money=BigInteger.valueOf(
                    amount.value());

                positiveSuccessVndCount++;
                positiveSuccessVndSum=
                    positiveSuccessVndSum.add(money);

                paidByOrder.merge(
                    payment.orderId(),money,
                    BigInteger::add);
            }
        }

        int reconcilableOrders=0;
        int amountMatched=0;
        int paidAbove=0;
        int paidBelow=0;

        BigInteger grossSum=BigInteger.ZERO;
        BigInteger paidSum=BigInteger.ZERO;

        for (Order order : orderById.values()) {
            Parsed<Long> gross=
                parseMoney(order.amountText());

            if (!"CONFIRMED".equals(order.status())
                || !"VND".equals(order.currency())
                || !gross.ok()
                || gross.value()<=0) {
                continue;
            }

            reconcilableOrders++;
            BigInteger expected=BigInteger.valueOf(
                gross.value());
            BigInteger paid=paidByOrder.getOrDefault(
                order.id(),BigInteger.ZERO);

            grossSum=grossSum.add(expected);
            paidSum=paidSum.add(paid);

            int comparison=paid.compareTo(expected);

            if (comparison==0) {
                amountMatched++;
            } else if (comparison>0) {
                paidAbove++;
            } else {
                paidBelow++;
            }
        }

        // Fixture-size invariants.
        require(customerRaw.size(),12,"customer raw rows");
        require(orderRaw.size(),18,"order raw rows");
        require(paymentRaw.size(),23,"payment raw rows");
        require(customerRefs.size(),10,"distinct customer IDs");
        require(customerBlankIds,1,"blank customer IDs");
        require(
            customerRefs.get("CU007").size(),2,
            "CU007 physical refs");
        require(orderById.size(),17,"logical orders");
        require(paymentById.size(),22,"logical payments");
        require(confirmed,15,"confirmed logical orders");
        require(successLogical,19,"logical SUCCESS payments");

        // Parser coverage invariants.
        require(customerDateParsed,11,"customer time parsed");
        require(orderAmountParsed,17,"order amount parsed");
        require(orderTimeParsed,17,"order time parsed");
        require(paymentAmountParsed,22,"payment amount parsed");
        require(
            confirmedAmountParsed,14,
            "confirmed amount parsed");
        require(
            confirmedAmountNonpositive,2,
            "confirmed nonpositive amounts");

        // Referential and temporal invariants.
        require(
            relationshipCounts.get(Relationship.PASS),
            8,"relationship PASS");
        require(
            relationshipCounts.get(
                Relationship.MISSING_CHILD_KEY),
            1,"missing customer key");
        require(
            relationshipCounts.get(
                Relationship.ORPHAN_NO_PARENT),
            1,"physical customer orphan");
        require(
            relationshipCounts.get(
                Relationship.PARENT_INACTIVE),
            1,"inactive parent");
        require(
            relationshipCounts.get(
                Relationship.AMBIGUOUS_PARENT),
            1,"duplicate parent");
        require(
            relationshipCounts.get(
                Relationship.ORDER_TIME_NOT_EVALUATED),
            1,"bad order time");
        require(
            relationshipCounts.get(
                Relationship.PARENT_TIME_NOT_EVALUATED),
            1,"bad parent time");
        require(
            relationshipCounts.get(
                Relationship.CUSTOMER_CREATED_AFTER_ORDER),
            1,"customer created after order");

        require(
            relationshipByOrder.get("ORD005")
                ==Relationship.ORPHAN_NO_PARENT,
            "ORD005 orphan");
        require(
            relationshipByOrder.get("ORD006")
                ==Relationship.MISSING_CHILD_KEY,
            "ORD006 missing key");
        require(
            relationshipByOrder.get("ORD009")
                ==Relationship.AMBIGUOUS_PARENT,
            "ORD009 ambiguous parent");
        require(
            relationshipByOrder.get("ORD015")
                ==Relationship.CUSTOMER_CREATED_AFTER_ORDER,
            "ORD015 created-after-order");
        require(
            relationshipByOrder.get("ORD016")
                ==Relationship.PARENT_TIME_NOT_EVALUATED,
            "ORD016 date UNKNOWN");

        // Payment status/SLA invariants.
        require(successNonpositive,2,"nonpositive SUCCESS");
        require(successWrongCurrency,1,"wrong currency");
        require(successOrphanOrder,1,"orphan payment");
        require(successOnDraft,1,"SUCCESS on DRAFT");
        require(
            slaCounts.get(Sla.PASS),15,
            "SLA PASS");
        require(
            slaCounts.get(Sla.FAIL_LATE),1,
            "late payment");
        require(
            slaCounts.get(Sla.FAIL_BEFORE_ORDER),0,
            "before-order payment");
        require(
            slaCounts.get(Sla.NOT_EVALUATED_NO_ORDER),
            1,"SLA missing Order");
        require(
            slaCounts.get(Sla.NOT_EVALUATED_ORDER_TIME),
            1,"SLA invalid Order time");
        require(
            slaCounts.get(Sla.NOT_APPLICABLE),
            4,"SLA not applicable");

        require(
            slaByPayment.get("PAY020")
                ==Sla.FAIL_LATE,
            "PAY020 very late");
        require(
            slaByPayment.get("PAY017")
                ==Sla.NOT_APPLICABLE,
            "PAY017 DRAFT");
        require(
            slaByPayment.get("PAY018")
                ==Sla.NOT_EVALUATED_NO_ORDER,
            "PAY018 orphan");

        // Money must be counted only once per
        // logical payment; no raw JOIN fan-out.
        require(
            positiveSuccessVndCount,16,
            "positive VND SUCCESS logical payments");
        require(
            positiveSuccessVndSum.longValueExact(),
            1_321_000L,
            "positive VND success source signal sum");
        require(
            reconcilableOrders,11,
            "amount-reconcilable Orders");
        require(amountMatched,10,"matched amount Orders");
        require(paidAbove,1,"above-gross Orders");
        require(paidBelow,0,"below-gross Orders");
        require(
            grossSum.longValueExact(),1_109_000L,
            "gross amount total");
        require(
            paidSum.longValueExact(),1_149_000L,
            "paid source signal total");
        require(
            paidByOrder.get("ORD002").longValueExact(),
            290_000L,
            "ORD002 after late payment");

        System.out.printf(Locale.ROOT,
            "customer_raw=%d order_raw=%d "+
            "payment_raw=%d%n",
            customerRaw.size(),orderRaw.size(),
            paymentRaw.size());

        System.out.printf(Locale.ROOT,
            "customer_ids=%d order_logical=%d "+
            "confirmed_logical=%d payment_logical=%d "+
            "success_logical=%d%n",
            customerRefs.size(),orderById.size(),
            confirmed,paymentById.size(),
            successLogical);

        System.out.printf(Locale.ROOT,
            "customer_time_parsed=%d/12 "+
            "order_amount_parsed=%d/18 "+
            "order_time_parsed=%d/18 "+
            "payment_amount_parsed=%d/23%n",
            customerDateParsed,orderAmountParsed,
            orderTimeParsed,paymentAmountParsed);

        System.out.printf(Locale.ROOT,
            "relationship_pass=%d/15 "+
            "missing=1 orphan=1 inactive=1 "+
            "ambiguous=1 time_unknown=2 "+
            "created_after=1%n",
            relationshipCounts.get(Relationship.PASS));

        System.out.printf(Locale.ROOT,
            "sla_pass=%d sla_late=%d "+
            "sla_not_evaluated=%d "+
            "sla_not_applicable=%d%n",
            slaCounts.get(Sla.PASS),
            slaCounts.get(Sla.FAIL_LATE),
            slaCounts.get(Sla.NOT_EVALUATED_NO_ORDER)
              +slaCounts.get(
                Sla.NOT_EVALUATED_ORDER_TIME),
            slaCounts.get(Sla.NOT_APPLICABLE));

        System.out.printf(Locale.ROOT,
            "positive_vnd_success_n=%d "+
            "positive_vnd_success_sum=%s%n",
            positiveSuccessVndCount,
            positiveSuccessVndSum);

        System.out.printf(Locale.ROOT,
            "reconciliation_orders=%d matched=%d "+
            "above=%d gross=%s paid=%s%n",
            reconcilableOrders,amountMatched,
            paidAbove,grossSum,paidSum);

        System.out.printf(Locale.ROOT,
            "amount_parse_coverage_confirmed=%s "+
            "sla_pass_given_evaluated=%s%n",
            pct(confirmedAmountParsed,confirmed),
            pct(
                slaCounts.get(Sla.PASS),
                slaCounts.get(Sla.PASS)
                  +slaCounts.get(Sla.FAIL_LATE)));
    }
}
~~~

### 25.2. Đầu ra kỳ vọng

~~~text
customer_raw=12 order_raw=18 payment_raw=23
customer_ids=10 order_logical=17 confirmed_logical=15 payment_logical=22 success_logical=19
customer_time_parsed=11/12 order_amount_parsed=17/18 order_time_parsed=17/18 payment_amount_parsed=22/23
relationship_pass=8/15 missing=1 orphan=1 inactive=1 ambiguous=1 time_unknown=2 created_after=1
sla_pass=15 sla_late=1 sla_not_evaluated=2 sla_not_applicable=4
positive_vnd_success_n=16 positive_vnd_success_sum=1321000
reconciliation_orders=11 matched=10 above=1 gross=1109000 paid=1149000
amount_parse_coverage_confirmed=93.33% sla_pass_given_evaluated=93.75%
~~~

### 25.3. Vì sao mô hình Java 17 này hữu ích?

- `record` mô tả source rows bất biến; `OrderPayload/PaymentPayload` so **business content**, không xem `sourceRow` khác là business entity mới.
- `Parsed<T>` mang typed value hoặc `errorCode`; `parseMoney("12x00")` khác `parseMoney("-500")`, `parseTime("2026-02-30...")` không cho phép chronology giả.
- `Map<String,List<Customer>>` giữ **hai Customer rows CU007**, để phát hiện ambiguous reference.
- `canonicalOrders/canonicalPayments` chỉ collapse when payload identical. Nếu một source version sinh conflicting payloads, demo **ném exception rõ ràng**; production cần quarantine và ghi conflict finding, không để toàn job crash mà mất evidence.
- `relationship` trả một reason code đúng cấp ưu tiên; một PASS ở relation **không thay thế** amount/currency/accuracy PASS.
- `sla` kiểm `SUCCESS` trên CONFIRMED Order, có typed time, rồi so `Duration`; PAY020 bị late, PAY018/PAY012 không bị chấm on-time giả.
- `BigInteger` dùng khi cộng tổng nguồn giả lập để không gây overflow ngoài dự kiến; nếu thực tế tiền có phần thập phân phải dùng `BigDecimal`/integer minor-unit contract.
- Các assertions neo **logical vs physical counts** và kết quả theo từng key. Một sai lệch fan-out hoặc thay đổi fixture gây mismatch thay vì làm dashboard đẹp giả.
- **Không tự dùng code này để điều chỉnh khoản tiền thật**: thiếu nguồn settlement, FX, chargeback/refund, time-effective Customer status và persistence.

### 25.4. Giới hạn implementation so với production

1. Không có `tenant_id` trong Java records; production cần scoped typed keys, không nối tất cả cùng một `customer_id` khi có nhiều tenants.
2. Không có source/customer SCD2 version/effective interval; status ACTIVE được hiểu theo snapshot fixed cho bài, không tự đúng lịch sử.
3. Không có full JSON schema/presence distinction, Unicode normalization thống nhất và strict source manifests.
4. Không có reference source readiness; production phải dùng `UNKNOWN_REFERENCE` khi MDM chưa hoàn tất.
5. Không có pay-success verification từ bank/PSP, nên output là **source-declared paid signals**.
6. `LinkedHashMap` chỉ lưu trong process; restart mất state, không có exactly-once effect.
7. `throw IllegalStateException` cho conflicting duplicates giúp lộ bug trong demo nhưng production cần **quarantine + continue safely** theo business contract.
8. `parseTime` dùng ISO with offset, `trim()` trên ASCII fixture; nên test thêm Unicode whitespace, DST, timezone default và parser policies của SQL.
9. Không có audit approvals, incidents, public metric publication, transactional outbox hay consumer ACK.
10. Mã trong bài là **hướng dẫn học**, chưa được biên dịch/chạy kiểm thử ở STEP 4; QA chuyên môn và integration tests là giai đoạn khác.


## 26. Vận hành, làm sạch và xử lý lỗi trong pipeline tích hợp

Một phát hiện chỉ tạo giá trị khi có **owner, mức độ ảnh hưởng, biện pháp tạm thời, đường khắc phục, evidence và re-evaluation**. Không có một cách “auto-fix” an toàn cho mọi lỗi Customer/Order/Payment.

### 26.1. Bảng phân công xử lý trên fixture

| Finding / nhóm | Bên cần xác minh | Điều được phép làm sau phê duyệt | Điều không được làm |
|---|---|---|---|
| C11 blank Customer ID | CRM/source owner | Bổ sung đúng ID với source evidence | Sinh ID tùy ý rồi coi là đúng người |
| CU007 duplicate conflicting emails | MDM/data steward | Kiểm phiên bản/identity, hợp nhất hoặc sửa mapping có lịch sử | `LIMIT 1` theo row ID |
| C03 invalid email | Customer producer/contract owner | Sửa địa chỉ từ nguồn xác minh | Tự thêm `@example.test` |
| C05 email NULL | CRM owner | Correction nếu bắt buộc theo policy | Gắn email của khách hàng khác |
| C06 country XX | Country/code catalog steward | Xác định XX là code sai hay contract VN-only lỗi | Tự đổi XX→VN |
| C09 invalid created_at | CRM source/time owner | Sửa timestamp theo event evidence | Đổi 30/2 thành 02/03 không có bằng chứng |
| C04 INACTIVE/ORD004 | Customer/status business owner | Xác minh status hiệu lực lúc order, exception nếu hợp lệ | Tự set ACTIVE để Payment PASS |
| ORD005 Customer CU999 orphan | Order producer + MDM owner | Xác minh đúng ID/authority, source correction | Tạo “ghost Customer” |
| ORD006 missing child key | Order producer | Bổ sung key có provenance | Gán CU001 mặc định |
| ORD007 gross text `12x00` | Order producer/parser owner | Sửa raw representation, kiểm lại amount | Đổi thành 12000 không bằng chứng |
| ORD008 −500 / ORD013 0 | Business rule owner | Xem có đúng feed refund/adjustment không, re-route nếu cần | Ép `ABS()`/đổi 0 thành 1 |
| ORD010 USD | Currency/payment owner | Route đúng currency hoặc FX theo authority/time | Gắn nhãn VND và cộng thẳng |
| ORD012 invalid timestamp | Order producer | Sửa theo source event-time evidence | Điền `now()` để qua check |
| ORD014 exact physical dup | Ingestion/idempotency owner | Canonicalize một logical Order, giữ raw attempts | Xóa raw history không audit |
| ORD015 Customer created after Order | CRM+Order owner | Điều tra onboarding/backfill/clock/version | Đổi order_at cho hợp diễn giải |
| ORD016 parent created time unknown | CRM source owner | Sửa Customer time rồi đánh giá lại chronology | Chấm temporal PASS khi parent invalid |
| PAY014 exact delivery dup | Payment platform owner | Dedup theo payment ID+payload+version | `SUM(DISTINCT amount)` trên mọi Payment |
| PAY017 SUCCESS trên DRAFT | Order/payment lifecycle owner | Xác minh state transition, hold/reconcile side effects | Đổi Order DRAFT thành CONFIRMED không quyền |
| PAY018 Order ORD999 missing | Order producer/payment owner | Kiểm source completeness, mapping, re-evaluate | Tự tạo Order zero amount |
| PAY019 amount `abc` (FAILED) | Payment parser/source owner | Ghi parse finding, sửa nếu field required | Cộng 0 hoặc tính vào SUCCESS |
| PAY020 late +40.000 | Payment/settlement owner | Kiểm refund/duplicate/extra charge, restatement | Âm thầm xóa Payment hoặc đổi event time |

### 26.2. Bốn hành vi kiểm soát khi chưa sửa được

1. **HOLD:** không phát hành hành động tài chính/identity-critical khi thiếu required evidence, có conflict hoặc đã phát hiện lỗi có nguy cơ side effects.
2. **QUARANTINE:** tách affected raw entities khỏi pipeline downstream, giữ source refs và điều kiện replay. Không xóa input.
3. **PROVISIONAL:** cho phép consumer nhận subset đã xác minh với **scope, gap, unknown, expiry và residual risk** rõ, nếu contract cho phép.
4. **CONTINUE_WITH_APPROVED_EXCEPTION:** ghi exception ID, owner, reason, valid-time, expiry, accepted risk. Ngoại lệ **không chuyển FAIL thành dữ liệu đúng**.
5. **RETRY/RE-EVALUATE:** dành cho transient execution/source-readiness issues; bounded backoff, absolute deadline, idempotency. Không retry vô hạn chuỗi `"12x00"` không đổi.

Từng hành vi phải có **quyền phê duyệt**. Ví dụ giữ PAY020 để đối soát không đồng nghĩa tự hủy thanh toán; đảo giao dịch tài chính là hành động nghiệp vụ cần authority.

### 26.3. Quy trình sửa có audit

~~~mermaid
flowchart TD
 A["Rule finding + source evidence"] --> B{"Nguồn/authority đủ?"}
 B -- "Không" --> C["UNKNOWN / hold / restore source"]
 B -- "Có" --> D["Assign producer/MDM/payment owner"]
 D --> E["Root cause verified"]
 E --> F["Approved correction or policy change"]
 F --> G["New source version, immutable history"]
 G --> H["Parse + business + referential + time"]
 H --> I["Reconcile payment & consumer state"]
 I --> J{"All required checks and ACK pass?"}
 J -- "Không" --> D
 J -- "Có" --> K["Resolve issue + monitor + prevent recurrence"]
 C --> B
~~~

Một correction phải ghi tối thiểu:

~~~text
correction_id, correction_type
source_system, tenant_id, entity_type, entity_business_key
before_source_version, after_source_version
before_raw_evidence_ref, after_raw_evidence_ref
reason_code, root_cause_evidence, authorized_actor
business_valid_time, correction_recorded_time
rule_policy_version, reference_snapshot_id
old_evaluation_id, new_evaluation_generation
downstream_impacts, replay_idempotency_key
publication_version, consumer_ACKs, approval_and_residual_risk
~~~

**Không xóa kết quả cũ**: số lượng lỗi thực sự xảy ra ở phiên bản nguồn trước vẫn phải tái lập được. Khi correction làm thay population hoặc eligibility, cần tính lại cả **tử số và mẫu số** của KPIs.

### 26.4. Dữ liệu chưa có nguồn sự thật độc lập

Nếu không có settlement ledger/bank evidence, ta chỉ biết source Payment tự nói `SUCCESS`. Dù gross và paid signal SUM khớp, đó **không phải bằng chứng chắc chắn tiền đã về tài khoản**. Nên giữ `ACCURACY_NOT_VERIFIED_EXTERNALLY` là metadata/coverage gap, thay vì tự tạo một data FAIL hoặc PASS.

### 26.5. Báo cáo cho hai đối tượng khác nhau

**Data/engineering on-call** cần raw row refs, parser errors, source manifests, affected keys, query plans, rule execution states và remediation owner.

**Business/finance consumer** cần số nguồn đã xác minh, số bị HOLD, những Order có ảnh hưởng tiền, thời điểm cutoff, độ phủ reference, khả năng restatement, residual risk và quyết định **đã được phê duyệt**. Không nên chuyển cho họ một số tổng “sai 17 records” không có ngữ nghĩa.

## 27. Giám sát và cảnh báo từ ca thực hành

### 27.1. Alert taxonomy đề xuất

| Alert ID | Nhóm | Điều kiện minh họa | Hướng xử lý |
|---|---|---|---|
| `DQ.CUST.ID_MISSING` | Completeness | Customer key blank >0 | CRM source; ID correction |
| `DQ.CUST.IDENTITY_CONFLICT` | Uniqueness | Một Customer key có ≥2 conflicting payloads | MDM steward; hold identity matching |
| `DQ.ORDER.AMT_PARSE` | Validity | Amount text không parse | Producer/parser; quarantine |
| `DQ.ORDER.CUSTOMER_ORPHAN` | Referential | Parent không có trong CLOSED authority | Order producer/MDM; inspect full keys |
| `DQ.ORDER.CUSTOMER_INACTIVE` | Consistency | Inactive at as-of order | Customer business owner |
| `DQ.ORDER.CUSTOMER_CREATED_LATE` | Temporal | Customer created after order | Temporal/source RCA |
| `DQ.PAY.SUCCESS_ON_DRAFT` | Consistency | SUCCESS references DRAFT Order | Lifecycle/payment owner |
| `DQ.PAY.DUPLICATE_DELIVERY` | Uniqueness | Same payment ID/source version payload repeated | Idempotency owner |
| `DQ.PAY.SLA_LATE` | Timeliness | SUCCESS outside 10-min deadline | Payment pipeline/business |
| `DQ.PAY.PAID_ABOVE_GROSS` | Consistency/accuracy investigation | Valid paid signal sum > gross | Finance/settlement reconciliation |
| `DQ.REFERENCE.NOT_READY` | Source readiness | Authority shard/snapshot incomplete | MDM/platform |
| `DQ.RULE.NOT_EVALUATED` | Check execution | Critical rule skipped/timeout | DQ runner/DBA |
| `DQ.PUBLICATION.STALE` | Publication | Old snapshot shown as FINAL | Publication owner |

**Không gán ngưỡng số lượng chung cho mọi rule.** Một conflicting duplicate có thể lập tức critical nếu side effects không idempotent; email malformed có thể xử lý theo chu kỳ; source checker unavailable có thể HOLD dù chưa có confirmed data failures.

### 27.2. Mẫu alert contract

~~~yaml
alert_id: DQ.PAY.PAID_ABOVE_GROSS
rule_id: ORDER-PAID-SUM
asset: ORDER_PAYMENT_INTEGRATED
primary_group: CONSISTENCY
scope:
  tenant: T1
  business_date: "2026-12-09"
  currency: VND
entity_grain: logical_order_id
source_snapshots:
  customer: CUST-20261210-01
  order: ORD-20261210-01
  payment: PAY-20261210-01
policy_version: DQ-INTEGRATED-V1
metric:
  numerator: reconciled_orders_paid_above_gross
  denominator: amount_reconcilable_confirmed_orders
  observed_numerator: 1
  observed_denominator: 11
business_gate: APPROVAL_REQUIRED_FOR_CRITICAL_ACTION
primary_owner: PAYMENT_FINANCE_OWNER
secondary_owner: DATA_QUALITY_ONCALL
runbook_id: RUNBOOK-ORDER-PAYMENT-RECONCILIATION
close_requires:
  - VERIFIED_CAUSE
  - VERSIONED_CORRECTION_OR_APPROVED_EXCEPTION
  - FULL_REVALIDATION
  - DOWNSTREAM_RECONCILIATION
  - CONSUMER_ACK
~~~

Đây là cấu hình minh họa; role names và thresholds chỉ là giả lập. Trong hệ thật còn cần `first_seen`, `last_seen`, confidence, severity, source-close evidence, min denominator, correlation/incident key và routing theo rota.

### 27.3. Sự cố theo nhóm cần owner riêng

- **C09 invalid date**: sửa Customer time ở CRM, không sửa Order time để né chronology.
- **CU007 conflicting identity**: data steward xác định Customer thực và lịch sử cập nhật; không hủy một payment vì customer row trùng.
- **ORD005 orphan**: cần Customer authority closed, kiểm CU999 có tồn tại trong namespace khác hay producer mapping lỗi.
- **ORD014/PAY014 duplicates**: bảo vệ idempotency, phân biệt transport retry với business duplicate.
- **PAY020 overage**: phải điều tra settlement/refund/correction; **không khẳng định đã thu thừa tiền thật** dựa trên synthetic signal.
- **Checker timeout khi đọc Reference**: UNKNOWN, không coi toàn bộ customer keys orphan hay PASS.

### 27.4. Hysteresis và incident key

Metric theo tỷ lệ có thể cần persistence: ví dụ mở khi `missing_rate>0,5%` trong hai kỳ hoàn chỉnh, đóng khi xuống dưới `0,3%` trong ba kỳ và đã đủ correction evidence. Critical synchronous gate **không** được đợi hai kỳ nếu rủi ro mất tiền xảy ra ngay.

Incident key nên có `(alert_id,tenant,asset,window,policy_version)`; alert occurrence key thêm `(checkpoint/evaluation_generation)`. Retry cùng checkpoint chỉ cập nhật occurrence metadata, không tạo ticket mới; new checkpoint vi phạm liên tục cập nhật incident đang OPEN. Nếu issue RESOLVED rồi tái phát, có thể REOPEN hoặc incident generation mới theo policy.

## 28. Ma trận kiểm thử tổng hợp bắt buộc

| Test | Fixture/scenario | Kết luận đúng |
|---|---|---|
| 1 | Customer C11 ID blank | MISSING_CHILD/IDENTITY_REQUIRED, không tự ID |
| 2 | Customer CU007 có 2 email | AMBIGUOUS_IDENTITY, không LIMIT 1 |
| 3 | Customer C03 email thiếu `@` | INVALID_EMAIL_SHAPE, không chứng minh identity sai |
| 4 | Customer C05 email NULL | MISSING_EMAIL, không parse error |
| 5 | Customer C06 country XX | COUNTRY_OUTSIDE_POLICY theo VN-only |
| 6 | Customer C09 ngày 30/2 | DATE_CONVERSION_ERROR |
| 7 | Customer CU010 tạo ngày 10/12, ORD015 ngày 09/12 | CUSTOMER_CREATED_AFTER_ORDER |
| 8 | ORD005 CU999 physical orphan | ORPHAN khi reference CLOSED |
| 9 | ORD006 customer_id blank | MISSING_CHILD_KEY, không ORPHAN |
| 10 | ORD004 CU004 INACTIVE | PARENT_INACTIVE, không physical orphan |
| 11 | ORD009 CU007 có hai parent candidates | AMBIGUOUS_PARENT, không PASS |
| 12 | ORD016 parent created date invalid | CHRONOLOGY_NOT_EVALUATED |
| 13 | ORD007 amount `12x00` | INVALID_INTEGER_TEXT, positivity NOT_EVALUATED |
| 14 | ORD008 gross −500 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 15 | ORD013 gross=0 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 16 | ORD010 gross USD | BUSINESS_CURRENCY_NOT_ALLOWED |
| 17 | ORD012 order time 30/2 | TIME_CONVERSION_ERROR, SLA NOT_EVALUATED |
| 18 | ORD011 CANCELLED | Không thuộc confirmed revenue scope |
| 19 | ORD017 DRAFT | Không thuộc confirmed revenue scope |
| 20 | O14/O15 cùng ORD014 | 2 physical, 1 logical nếu exact |
| 21 | P14/P15 cùng PAY014 | 2 physical, 1 logical nếu exact |
| 22 | Raw JOIN O14/O15×P14/P15 | 4 rows sai; canonical SUM 150000 |
| 23 | ORD002 PAY002+PAY003 | Split payment 250000 hợp lệ |
| 24 | ORD002 thêm PAY020 40000 ngày sau | Late, paid signal total 290000, over by40000 |
| 25 | PAY019 FAILED amount `abc` | Parse error; không tính SUCCESS amount |
| 26 | PAY021 FAILED amount20000 | Không cộng revenue |
| 27 | PAY022 REFUNDED amount30000 | Không cộng SUCCESS, cần refund policy riêng |
| 28 | PAY009 SUCCESS amount−500 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 29 | PAY013 SUCCESS amount0 | BUSINESS_AMOUNT_NOT_POSITIVE |
| 30 | PAY011 SUCCESS USD | Không cộng như VND |
| 31 | PAY017 SUCCESS on DRAFT | State consistency FAIL; SLA NOT_APPLICABLE |
| 32 | PAY018 references ORD999 | PAYMENT_ORPHAN; timing NOT_EVALUATED |
| 33 | PAY012 references Order invalid time | SLA NOT_EVALUATED |
| 34 | Reference Customer manifest OPEN | Referential UNKNOWN, không physical orphan FINAL |
| 35 | Payment source manifest OPEN | Missing Payment chưa kết luận |
| 36 | One-sided left join missing parent | Giữ rows unmatched, không INNER JOIN |
| 37 | Identical payment amount, different payment IDs | Không SUM(DISTINCT amount) |
| 38 | Same payment ID conflicting amount | HOLD identity, không pick first |
| 39 | Parser throws error on unrelated DB outage | CHECK_ERROR, không Data FAIL |
| 40 | Source publishes one correction twice | Idempotent evaluation, không nhân issue |
| 41 | Correction changes denominator | Recompute numerator and denominator |
| 42 | Bank ledger absent | Accuracy UNKNOWN/NOT_VERIFIED, không tự PASS |
| 43 | Drift in amount but valid business campaign | Review baseline, không tự quarantine |
| 44 | UTC offset khác nhưng same Instant | Same business-day membership |
| 45 | Clock skew và watermark stalled | SOURCE/TIMELINESS triage, không đổi event_at |
| 46 | Amount SUM vượt long | Aggregation type capacity issue, không blame mỗi record |
| 47 | Source rows = expected nhưng duplicate bù missing | Exact key-set comparison bắt lỗi |
| 48 | Alert re-sent same checkpoint | One incident occurrence, no duplicate paging |
| 49 | Data repaired nhưng consumer chưa ACK | Không RESOLVED premature |
| 50 | Required DQ rule NOT_EVALUATED | HOLD/UNKNOWN theo criticality, không dashboard xanh |

### 28.1. Kết quả PASS của phép thử không phải PASS của dữ liệu

Một unit test PASS vì engine **đúng khi phát hiện lỗi** không làm Order/Payment đang được kiểm trở thành dữ liệu tốt. Ví dụ test ORD005 PASS nghĩa là SQL/Java **đúng khi gắn ORPHAN_NO_PARENT**, không có nghĩa ORD005 đạt referential integrity. Báo cáo thử nghiệm phải tách **test execution PASS** khỏi **data-quality rule FAIL**.

### 28.2. Boundary tests cần bổ sung khi đổi input contract

- `Long.MIN_VALUE/MAX_VALUE` và ±1 ngoài range.
- Decimal/currency scale, leading zeros, dấu `+`, Unicode digits, locale.
- `NULL`/empty/whitespace/từ `"NULL"` trong keys.
- ISO offset `Z`, `+07:00`, thiếu offset, ngày nhuận và ngày không tồn tại.
- `≤10 phút` đúng boundary; `10 phút+1 giây` late.
- Payment SUCCESS trả trước Order; late correction vượt kỳ đóng.
- Order DRAFT chuyển CONFIRMED qua event sequence, source version/recorded-time.
- Same Order/Payment ID nhưng payload thay đổi và authority không rõ.
- Customer ACTIVE/INACTIVE theo valid-time, SCD2 overlapping/gap.
- Dataset empty, source manifest incomplete, rule timeout, consumer no ACK.

### 28.3. Giới hạn kiểm thử trong bài

Bài trình bày **golden input và expected outcomes**, không tự xác nhận Java/SQL đã được chạy trong STEP 4. Khi triển khai một workflow thật, hãy chạy trong môi trường thử, so per-entity/per-rule outputs và kiểm các failure modes bằng integration tests, fault injection, source manifest và consumer reconciliation. QA chuyên môn của toàn bộ module là một quy trình riêng.


## 29. Bài tập độc lập: khảo sát một chuỗi cửa hàng khác

Một cửa hàng thử nghiệm `SHOP_B` cung cấp **8 Customer rows, 11 Order rows và 15 Payment rows**. Ba source snapshots được **giả định CLOSED/EXHAUSTIVE**; ngày nghiệp vụ `2026-12-09 Asia/Ho_Chi_Minh`, tất cả giá trị money trong **VND nguyên**, status và source versions giữ cố định. Chỉ CONFIRMED Orders thuộc revenue population. Mỗi Payment có một ID nghiệp vụ, nhưng có thể có nhiều physical deliveries. Thời hạn Payment SUCCESS là **≤10 phút sau Order CONFIRMED**, tính theo event-time.

### 29.1. Tập Customer của SHOP_B

| Raw | customer_id | status | email | created_at |
|---|---|---|---|---|
| K01 | B001 | ACTIVE | bao@example.test | 01/12 08:00+07 |
| K02 | B002 | ACTIVE | linh@example.test | 01/12 09:00+07 |
| K03 | B003 | **INACTIVE** | mai@example.test | 02/12 08:00+07 |
| K04 | B004 | ACTIVE | **SQL NULL** | 02/12 09:00+07 |
| K05 | B005 | ACTIVE | ngan@example.test | 03/12 08:00+07 |
| K06 | **B005** | ACTIVE | **ngan2@example.test** | 03/12 08:00+07 |
| K07 | B006 | ACTIVE | oi@example.test | **2026-02-30 09:00+07** |
| K08 | **blank** | ACTIVE | phong@example.test | 04/12 08:00+07 |

Tất cả Customer trong fixture là thuộc cùng tenant/namespace giả lập; không đủ chứng cứ để gộp K05/K06 thành một Customer canonical vì email khác nhau.

### 29.2. Tập Order của SHOP_B

| Raw | order_id | customer_id | gross_amount_text | order_at | status |
|---|---|---|---|---|---|
| J01 | Q001 | B001 | 100000 | 09:00 | CONFIRMED |
| J02 | Q002 | B002 | 200000 | 09:10 | CONFIRMED |
| J03 | Q003 | B003 | 50000 | 09:20 | CONFIRMED |
| J04 | Q004 | **B999** | 80000 | 09:30 | CONFIRMED |
| J05 | Q005 | **blank** | 60000 | 09:40 | CONFIRMED |
| J06 | Q006 | **B005** | 90000 | 09:50 | CONFIRMED |
| J07 | Q007 | B004 | **ab12** | 10:00 | CONFIRMED |
| J08 | Q008 | B001 | **−100** | 10:10 | CONFIRMED |
| J09 | Q009 | B002 | 150000 | 10:20 | CONFIRMED |
| J10 | **Q009** | B002 | 150000 | 10:20 | CONFIRMED, exact duplicate J09 |
| J11 | Q010 | B006 | 120000 | 10:30 | **DRAFT** |

Các giờ không ghi ngày theo mẫu ISO với offset `+07:00`, chẳng hạn 09:00 là `2026-12-09T09:00:00+07:00`. Không ép kiểu amount `ab12`; Customer K07/B006 có invalid created time nhưng Q010 là DRAFT nên không thuộc Customer relationship cohort của CONFIRMED Orders.

### 29.3. Tập Payment của SHOP_B

| Raw | payment_id | order_id | amount_text | payment_at | status |
|---|---|---|---|---|---|
| Z01 | PM001 | Q001 | 100000 | 09:05 | SUCCESS |
| Z02 | PM002 | Q002 | 120000 | 09:15 | SUCCESS |
| Z03 | PM003 | Q002 | 80000 | 09:18 | SUCCESS |
| Z04 | PM004 | Q003 | 50000 | 09:25 | SUCCESS |
| Z05 | PM005 | Q004 | 80000 | 09:35 | SUCCESS |
| Z06 | PM006 | Q005 | 60000 | 09:45 | SUCCESS |
| Z07 | PM007 | Q006 | 90000 | 09:55 | SUCCESS |
| Z08 | PM008 | Q007 | 12000 | 10:05 | SUCCESS |
| Z09 | PM009 | Q008 | **−100** | 10:15 | SUCCESS |
| Z10 | PM010 | Q009 | 150000 | 10:25 | SUCCESS |
| Z11 | **PM010** | Q009 | 150000 | 10:25 | SUCCESS, exact duplicate Z10 |
| Z12 | PM011 | **Q010** | 120000 | 10:35 | SUCCESS trên DRAFT |
| Z13 | PM012 | **Q999** | 30000 | 10:45 | SUCCESS orphan |
| Z14 | PM013 | Q002 | **20000** | **10/12 10:00+07** | SUCCESS late |
| Z15 | PM014 | Q001 | **bad** | 09:07 | FAILED |

Bộ dữ liệu không có REFUNDED, USD hoặc Payment timestamp invalid; nhưng người học vẫn phải giải thích chúng ảnh hưởng design ra sao. Những rows duplicate cần được kiểm same payload/source version, không phải tự `DROP DUPLICATES` trước profiling.

## 30. 50 câu hỏi thực hành từ dữ liệu SHOP_B

### 30.1. Data inventory và Customer profiling

1. Có bao nhiêu physical rows ở mỗi bảng và tổng physical rows?
2. Có bao nhiêu nonblank Customer ID rows và distinct nonblank IDs?
3. Có bao nhiêu duplicate Customer ID key groups, và ID nào?
4. Một Customer ID bị trùng với email khác nên được phân loại thế nào?
5. Có bao nhiêu Customer thiếu ID, thiếu email, inactive và created_at không parse được?
6. Có thể gọi “6 Customer IDs = 6 khách hàng thật duy nhất đã xác minh” không?
7. Nếu source Customer chưa CLOSED, có được kết luận B999 chắc chắn không tồn tại không?
8. Vì sao Customer created_at invalid là lỗi conversion nhưng một Order tạo trước Customer có timestamp hợp lệ là lỗi nghiệp vụ?
9. Vì sao không thể chỉ dùng regex email để kết luận khách hàng có thật?
10. Cần thêm những trường nào trong Customer source nếu triển khai đa tenant và SCD2?

### 30.2. Order scope và quan hệ Customer

11. Có bao nhiêu physical Order rows và distinct Order IDs toàn nguồn?
12. Có bao nhiêu physical CONFIRMED Orders và logical CONFIRMED Orders?
13. Order key nào exact duplicate; tại sao phải giữ raw evidence?
14. CONFIRMED Orders nào thiếu Customer key và physical orphan?
15. Order nào tham chiếu Customer INACTIVE?
16. Order nào có ambiguous parent Customer?
17. Có bao nhiêu CONFIRMED Orders PASS relationship check theo simplified policy?
18. Trong 9 logical CONFIRMED Orders, bao nhiêu gross amount parse được?
19. Bao nhiêu CONFIRMED Orders có gross amount không dương sau parse?
20. Bao nhiêu CONFIRMED Orders gross amount dương, currency VND, đủ điều kiện amount reconciliation?
21. Vì sao Q007 không được chấm `AMOUNT_NOT_POSITIVE` khi raw `ab12`?
22. Q010 là DRAFT: có nên đưa vào denominator confirmed revenue không?
23. Vì sao không được chọn `MAX(email)` của K05/K06 để chứng minh Q006 đúng Customer?
24. Tính missing Customer key rate và strict physical orphan rate trên logical CONFIRMED scope.
25. Tính relationship PASS rate trên logical CONFIRMED scope.

### 30.3. Payment profiling và reconciliation

26. Có bao nhiêu physical Payment rows, unique Payment IDs và logical SUCCESS Payments?
27. Payment nào exact duplicate, và JOIN raw có thể nhân paid amount của Q009 thế nào?
28. Có bao nhiêu SUCCESS Payments với amount ≤0 và payment nào?
29. Payment nào SUCCESS trên DRAFT và payment nào orphan Order?
30. Có bao nhiêu amount conversion errors trong Payment raw? Có phải SUCCESS business error không?
31. Bao nhiêu SUCCESS Payments đủ điều kiện đánh giá 10-minute SLA? Bao nhiêu PASS/LATE?
32. Trong toàn bộ canonical Payments, bao nhiêu NOT_APPLICABLE và NOT_EVALUATED đối với SLA?
33. Q002 có tổng SUCCESS paid signal bao nhiêu trong 10 phút? Bao nhiêu nếu tính late PM013?
34. Đúng bao nhiêu Orders đủ điều kiện amount reconciliation (CONFIRMED, VND, parsed gross>0)?
35. Trong các Orders đó, có bao nhiêu matched và bao nhiêu paid above gross?
36. Tổng gross VND của các Orders reconcilable là bao nhiêu?
37. Tổng paid signal VND trên các Orders reconcilable là bao nhiêu?
38. Có bao nhiêu logical SUCCESS VND payments có amount dương trên toàn tập?
39. Tổng positive SUCCESS VND signal toàn Payment là bao nhiêu? Vì sao khác tổng paid trên 7 Orders reconcilable?
40. Vì sao `SUM(DISTINCT amount)` không phải cách khử duplicate Payment an toàn?

### 30.4. Viết SQL, quản trị và vận hành

41. Viết SQL phác thảo tìm logical CONFIRMED Orders orphan Customer, tách missing child key.
42. Viết SQL phát hiện duplicate Order và conflicting payload variants.
43. Viết SQL đếm SUCCESS Payments theo Order mà không nhân raw JOIN.
44. Viết SQL tìm Payment SUCCESS có Order DRAFT hoặc không có Order.
45. Viết cách so Payment time với Order time bằng `Instant` hoặc `TIMESTAMPTZ`, xử lý thiếu reference/time.
46. Nếu nguồn Customer sửa email B005 và merge hai physical rows qua một correction, cần audit những gì?
47. Nếu `PM013` là duplicate business charge, phải kiểm gì trước refund/replay?
48. Nếu source PAYMENT chưa CLOSED, báo cáo “Q002 chưa trả thêm” có thể FINAL không?
49. Đề xuất ít nhất 12 golden tests cho toàn ba bảng, gồm NULL, duplicate, referential, parse, timing và publication.
50. Viết tóm tắt DQ dashboard trung thực: population, số lỗi chính, amount reconciliation và những giới hạn accuracy/coverage.

**Lưu ý cho người học:** Các câu số liệu chỉ có một đáp án theo **fixture và policy cố định**. Khi đổi source snapshots, business statuses, currency, validity intervals hoặc correction rules, phải tính lại population và outcomes; không coi đáp án số cố định là một quy định nghiệp vụ.


## 31. Đáp án và lời giải cho 50 câu thực hành SHOP_B

### 31.1. Customer inventory và nguồn tham chiếu

**Câu 1.** Physical rows: **Customer=8, Order=11, Payment=15**, tổng **34 raw rows**. Đây là tổng physical lines trên ba entity types, không phải 34 nghiệp vụ hợp lệ hoặc 34 logical business entities.

**Câu 2.** Có **7 Customer rows nonblank ID**, nhưng chỉ **6 distinct nonblank IDs**: B001, B002, B003, B004, B005, B006.

**Câu 3.** **Một duplicate ID group `B005`**, gồm K05/K06. Có hai physical rows cho một key và hai emails khác nhau.

**Câu 4.** Gắn **AMBIGUOUS_CUSTOMER_IDENTITY** hoặc `CONFLICTING_DUPLICATE` và chuyển MDM steward xác minh identity/source versions. Không chọn email theo thứ tự alphabet hoặc `MAX(email)` để che conflict.

**Câu 5.** **Missing Customer ID=1** (K08); **missing email=1** (K04); **INACTIVE=1** (K03); **invalid created_at=1** (K07/B006).

**Câu 6.** Không. Sáu nonblank IDs là tập **định danh quan sát được**, chưa phải sáu khách hàng thật verified: B005 conflict và có thể có mapping lỗi, alias, merge/split identity. Cần Customer/MDM authority.

**Câu 7.** Không. Nếu Customer source chưa CLOSED/EXHAUSTIVE, absence của B999 không đủ chứng minh physical orphan FINAL. Kết quả cần `UNKNOWN_REFERENCE_NOT_READY`, giữ Order và retry sau source-close.

**Câu 8.** `2026-02-30` không parse được thành thời điểm hợp lệ, thuộc conversion/validity. Order tạo trước một Customer **có timestamp typed hợp lệ** là vi phạm chronology/business temporal rule, không phải lỗi parse. Ở SHOP_B, Q010 DRAFT không thuộc confirmed relationship population, nhưng created_at của B006 vẫn sai độc lập.

**Câu 9.** Regex chỉ xác nhận hình dạng email tối thiểu, không kiểm mailbox có thật, người sở hữu, identity dedup hoặc nguồn sự thật. Email đúng dạng có thể vẫn gửi cho người khác hoặc chưa verify.

**Câu 10.** Tối thiểu cần `tenant_id, identity_namespace, customer_business_key, customer_source_system, source_version, valid_from, valid_to, recorded_at, status_effective_at, source_snapshot_id, identity_merge_id, approved_correction_id`; xác định SCD2 overlap/gap và authority readiness.

### 31.2. Order scope và quan hệ tham chiếu

**Câu 11.** **11 physical Order rows**, **10 distinct Order IDs** Q001–Q010. Q009 có hai physical rows.

**Câu 12.** **10 physical CONFIRMED rows**, sau exact duplicate Q009 còn **9 logical CONFIRMED Orders**. Q010 DRAFT không thuộc confirmed revenue population.

**Câu 13.** Q009 (J09/J10). Giữ cả hai raw source rows để phát hiện retry/duplicate delivery; chỉ canonicalize khi tất cả identity/content/version fields cần thiết giống nhau và có audit. Không xóa raw evidence.

**Câu 14.** Q005 có **missing Customer key** (blank). Q004 có **physical orphan B999** nếu Customer snapshot CLOSED. Hai lỗi có remediation owners khác nhau.

**Câu 15.** Q003 tham chiếu B003/K03 `INACTIVE`.

**Câu 16.** Q006 tham chiếu B005 có **hai ACTIVE physical Customer rows** K05/K06 với emails khác nhau → `AMBIGUOUS_PARENT`.

**Câu 17.** Có **5/9 relationship PASS**: Q001, Q002, Q007, Q008, Q009. Bốn kết quả khác: Q003 INACTIVE, Q004 ORPHAN, Q005 MISSING_CHILD_KEY, Q006 AMBIGUOUS_PARENT.

**Câu 18.** **8/9** amounts parse được, trừ Q007 `ab12`.

**Câu 19.** **1** typed amount không dương: Q008 `-100`. Q007 không nằm trong mẫu số parsed amounts vì chưa có typed number.

**Câu 20.** **7** Orders eligible amount reconciliation: Q001, Q002, Q003, Q004, Q005, Q006, Q009. Q007 conversion error; Q008 amount<0; Q010 DRAFT ngoài population.

**Câu 21.** `ab12` không chuyển được sang integer theo contract, nên có `INVALID_INTEGER_TEXT`; amount positivity **NOT_EVALUATED_DEPENDENCY**. Không có typed amount để chứng minh `≤0`.

**Câu 22.** Không. Q010 DRAFT là raw Order có thể được profiling và dùng để kiểm sự kiện Payment SUCCESS không phù hợp trạng thái, nhưng **không phải CONFIRMED Order** và không tính vào confirmed gross/revenue denominator.

**Câu 23.** B005 có hai email khác nhau; `MAX(email)` chỉ chọn một chuỗi theo thứ tự, không xác nhận người thật hay version nào có hiệu lực. Q006 cần authority resolution và identity conflict finding.

**Câu 24.** Missing key rate trên 9 confirmed logical Orders:

\[
\frac1{9}=\boxed{11{,}11\%}.
\]

Có 8 Orders có nonblank Customer key. **Strict physical orphan rate among populated keys**:

\[
\frac1{8}=\boxed{12{,}50\%}.
\]

Nếu báo orphan share across all 9 confirmed Orders, là `1/9=11,11%`; tên metric và denominator phải khác, không dùng một tên cho hai chỉ số.

**Câu 25.** Relationship PASS rate:

\[
\frac5{9}\times100
=\boxed{55{,}56\%}.
\]

Đó chỉ là family relationship theo policy đơn giản, không chứng minh toàn bộ Orders đúng dữ liệu/tiền.

### 31.3. Payment identity, trạng thái và tổng tiền

**Câu 26.** **15 physical Payment rows**, **14 distinct Payment IDs**, trong đó **13 logical SUCCESS Payments**; có 1 logical FAILED Payment PM014.

**Câu 27.** PM010 có hai physical deliveries Z10/Z11. Raw JOIN với Q009 có 2 physical Order rows ×2 Payment rows = **4 JOIN rows**. `SUM(p.amount)` trên raw JOIN ra `4×150000=600000` sai; canonical amount chỉ **150000**.

**Câu 28.** **1 logical SUCCESS amount ≤0**: PM009 `-100`. Đây là typed business FAIL, không phải conversion failure.

**Câu 29.** PM011 SUCCESS tham chiếu Q010 DRAFT. PM012 SUCCESS tham chiếu Q999 không có Order parent.

**Câu 30.** **Một Payment amount conversion error**: PM014 `bad`, status FAILED. Vẫn là field validity issue nếu amount required, nhưng không chấm **SUCCESS amount>0** vì rule ấy không áp dụng cho FAILED.

**Câu 31.** **11 logical SUCCESS Payments đủ điều kiện kiểm SLA**: 13 SUCCESS trừ 1 DRAFT (NOT_APPLICABLE) và 1 orphan Order (NOT_EVALUATED). Có **10 PASS**, **1 FAIL_LATE** là PM013.

**Câu 32.** Trong 14 canonical Payment records, **NOT_APPLICABLE=2** (PM011 SUCCESS on DRAFT, PM014 FAILED), **NOT_EVALUATED=1** (PM012 orphan). Còn **10 PASS và 1 FAIL_LATE**, tổng `2+1+10+1=14`.

**Câu 33.** Q002 có PM002=120000 và PM003=80000 trong hạn 10 phút → **200000 VND**, khớp gross. PM013 ngày hôm sau thêm 20000 → **220000 VND**, lệch **+20000** nếu tính mọi current SUCCESS signal.

**Câu 34.** **7 amount-reconcilable confirmed Orders**: Q001,Q002,Q003,Q004,Q005,Q006,Q009.

**Câu 35.** **6 matched**, **1 paid above gross** (Q002, +20000). Không có paid below trong subset.

**Câu 36.** Tổng gross eligible:

\[
100000+200000+50000+80000+60000+90000+150000
=\boxed{730000\ \mathrm{VND}}.
\]

**Câu 37.** Tổng paid signal cho bảy Orders, tính cả late PM013:

\[
730000+20000=\boxed{750000\ \mathrm{VND}}.
\]

**Câu 38.** Có **12 logical SUCCESS VND payments có amount dương**. Tổng SUCCESS logic 13 trừ PM009 amount−100. Failed PM014 không được cộng.

**Câu 39.** Tổng positive SUCCESS VND signal toàn Payment:

\[
\boxed{912000\ \mathrm{VND}}.
\]

Chênh so với `750000` của bảy eligible-reconcilable Orders là `162000` gồm PM008/Q007=12000 (gross invalid), PM011/Q010=120000 (DRAFT) và PM012/Q999=30000 (orphan Payment). **Không gọi 162000 là số tiền thất thoát/thu thừa đã xác minh**, vì còn cần settle ledger và business classification.

**Câu 40.** `SUM(DISTINCT amount)` khử theo **giá trị**, không theo Payment identity. Hai Payment khác ID cùng 100000 phải được cộng thành 200000, trong khi `SUM(DISTINCT)` chỉ cộng 100000. Dedupe cần `payment_id+version+payload evidence` rồi mới SUM.

### 31.4. SQL, điều phối và đánh giá lại

**Câu 41.** Với bảng `shop_b_orders_canonical` và `shop_b_customers` là schema giả định đã canonicalize có evidence:

~~~sql
SELECT o.order_id,o.customer_key
FROM shop_b_orders_canonical AS o
WHERE o.order_status='CONFIRMED'
  AND o.customer_key IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM shop_b_customers AS c
      WHERE c.customer_key=o.customer_key
  );

SELECT order_id
FROM shop_b_orders_canonical
WHERE order_status='CONFIRMED'
  AND customer_key IS NULL;
~~~

Kỳ vọng query đầu trả Q004; query hai trả Q005. Trên production phải thêm tenant/namespace/source snapshot/reference readiness.

**Câu 42.** SQL phát hiện duplicate keys và payload variants:

~~~sql
SELECT
    order_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
      customer_id,order_at_text,gross_amount_text,
      currency,order_status,source_snapshot_id
    )) AS payload_variants
FROM shop_b_order_raw
GROUP BY order_id
HAVING COUNT(*)>1;
~~~

Kỳ vọng Q009: 2 rows, 1 payload variant. Nếu `payload_variants>1`, không chọn một row tùy tiện; HOLD canonicalization cho key ấy.

**Câu 43.** Trước hết dùng `shop_b_payments_canonical` đã xác minh duplicate deliveries, aggregate theo logical key:

~~~sql
SELECT order_id,
       COUNT(*) AS successful_logical_payment_n,
       SUM(amount_vnd) AS paid_signal_vnd
FROM shop_b_payments_canonical
WHERE payment_status='SUCCESS'
  AND currency='VND'
  AND amount_vnd>0
GROUP BY order_id;
~~~

Khi so với Order, join **từ canonical Order một row per order_id** tới aggregate một row per order_id. Không join raw↔raw rồi SUM.

**Câu 44.** Query dùng LEFT JOIN để giữ orphan:

~~~sql
SELECT
    p.payment_id,p.order_id,
    CASE
      WHEN o.order_id IS NULL
        THEN 'ORPHAN_ORDER'
      WHEN o.order_status<>'CONFIRMED'
        THEN 'SUCCESS_ON_UNCONFIRMED_ORDER'
    END AS reason
FROM shop_b_payments_canonical AS p
LEFT JOIN shop_b_orders_canonical AS o
  ON o.order_id=p.order_id
WHERE p.payment_status='SUCCESS'
  AND (
    o.order_id IS NULL
    OR o.order_status<>'CONFIRMED'
  );
~~~

Kỳ vọng PM012 orphan và PM011 SUCCESS on DRAFT.

**Câu 45.** Dùng typed `TIMESTAMPTZ`/`Instant`; sau khi xác định Order tồn tại, CONFIRMED và cả hai thời điểm parse thành công, kiểm:

~~~sql
p.payment_at >= o.order_at
AND p.payment_at <= o.order_at
                   + INTERVAL '10 minutes'
~~~

Nếu Order thiếu → `NOT_EVALUATED_NO_ORDER`; Order time invalid → `NOT_EVALUATED_ORDER_TIME`; DRAFT → `NOT_APPLICABLE`; payment time invalid → parser failure + SLA NOT_EVALUATED, không tự on-time.

**Câu 46.** Cần Customer source version cũ/mới, K05/K06 raw refs, identity authority quyết định, email provenance, valid-time/recorded-time, approved correction ID, affected Orders Q006, old/new relation findings, re-evaluation generation, consumer impact và supersession history. Không xóa record gây conflict trước khi được kiểm chứng.

**Câu 47.** Kiểm Payment PM013 có thật sự settled hay không, PSP/bank ledger và duplicate business charge, refund/chargeback status, idempotency key, earlier two installments, source/correction versions, as-of reporting policy, downstream side effects và approvals. **Không tự refund** chỉ vì source signals cộng 220000 > gross200000.

**Câu 48.** Không. Nếu Payment source chưa CLOSED, absence hoặc completeness của payments chưa đủ bằng chứng FINAL; kết quả cần `PROVISIONAL/UNKNOWN_SOURCE_NOT_READY` theo business gate. Khác với trường hợp PM013 có event source đã chốt nhưng phát sinh sau deadline.

**Câu 49.** Golden tests nên có: customer missing ID; duplicate B005 conflicting email; parent INACTIVE B003; B999 orphan khi MDM CLOSED; reference UNKNOWN khi OPEN; Order customer ID blank; Order amount `ab12` không parse; Order amount −100 business FAIL; exact duplicate Q009; PM010 exact delivery duplicate; PM009 SUCCESS âm; PM011 on DRAFT; PM012 orphan; PM013 late; PM014 FAILED amount invalid; split payments Q002; sum after late +20000; source full count vs key-set equality; per-rule NOT_EVALUATED/NOT_APPLICABLE; correction replay idempotency; consumer ACK before closure; SQL–Java parity theo từng entity/reason.

**Câu 50.** Báo cáo đúng scope:

> `SHOP_B`, kỳ 09/12/2026, dữ liệu giả lập đã chốt: **8 Customer raw rows, 11 Order raw rows, 15 Payment raw rows**. Có **6 distinct Customer IDs nonblank** nhưng B005 identity conflict; một Customer ID missing và một created_at invalid. Có **9 logical CONFIRMED Orders** từ 10 physical CONFIRMED rows; relationship PASS **5/9**, còn một inactive, một orphan, một missing child ID và một ambiguous parent. Có **14 logical Payments**, gồm **13 SUCCESS**, một FAILED; PM010 duplicate delivery đã được giữ evidence; PM014 có amount parse error. Kiểm SLA có **10 PASS, 1 LATE, 1 NOT_EVALUATED và 2 NOT_APPLICABLE**. Trong **7 Orders đủ điều kiện so tiền**, **6 amount matched**, Q002 có paid signal nhiều hơn gross **20.000 VND** sau Payment đến muộn. Tổng gross **730.000 VND**, nguồn tự khai SUCCESS paid signals **750.000 VND** trong subset; nguồn settlement bên ngoài chưa được xác minh nên **không tuyên bố doanh thu thực tế chính xác**. Những lỗi identity/Payment cần owner, correction/revalidation và downstream reconciliation.

Báo cáo này có **population, scope, unknowns, numerator/denominator và giới hạn nguồn tham chiếu**; không dùng một tỷ lệ “tất cả đều đúng” để che các lỗi đa chiều.


## 32. Checklist triển khai thực hành tổng hợp Customer – Order – Payment

### 32.1. Trước khi profiling

- [ ] Đã xác định **tên data product, source system, tenant/namespace, business-day/timezone và owner** cho cả ba datasets.
- [ ] Có source manifest gồm **expected partitions/keys, snapshot ID, close status, watermark và thời điểm nhận dữ liệu**.
- [ ] Đã xác định logical grain của Customer, Order, Payment **riêng** với physical ingestion row/delivery grain.
- [ ] Đã biết Order status nào thuộc revenue cohort; Payment status nào được coi là paid signal; Refund/chargeback xử lý thế nào.
- [ ] Đã ghi source version và schema contract, bao gồm NULL, blank, type, currency và timestamp offset.
- [ ] Đã biết source of truth nào có thể xác minh **Customer identity, Order contract và bank/PSP settlement**.
- [ ] Có giới hạn/quyền đọc raw data và chính sách bảo mật PII/financial payload.
- [ ] Có quy tắc canonicalize exact duplicates, conflict case và correction versions.
- [ ] Đã công bố tiêu chí source/reference readiness; không chấm absent rows như data FAIL khi snapshot OPEN.
- [ ] Không cần đọc hoặc sửa các file/module ngoài scope bài thực hành để tự đoán metadata.

### 32.2. Profiling từng bảng

- [ ] Đếm physical rows, distinct business IDs, NULL/blank và key duplicates theo từng bảng.
- [ ] Customer: email shape/missing, country code, status, created time, identity conflict và valid-time.
- [ ] Order: status distribution, customer key, amount text, currency, order time, duplicate business ID.
- [ ] Payment: status distribution, payment/order ID, amount/currency, event-time, duplicate delivery, split payment và refunds.
- [ ] Dùng `COUNT(DISTINCT logical_key)` sau khi biết grain; không mặc định một physical row là một business entity.
- [ ] Khảo sát typed min/max/quantiles với **currency, status và conversion coverage** kèm theo.
- [ ] Có `conversion_error_count, missing_required_count, not_evaluated_dependency_count` riêng.
- [ ] Không bỏ malformed raw rows khỏi denominator rồi công bố data quality tăng.
- [ ] Không tự ép invalid amount=0, timestamp=now hoặc blank Customer ID=UNKNOWN để đi qua rule.
- [ ] Phân phối có source/baseline/sampling scopes, không gọi PSI hoặc IQR candidate là data FAIL.

### 32.3. Quy tắc một bảng và liên bảng

- [ ] Customer required key, nonblank identity và uniqueness được kiểm; conflicting duplicate không arbitrarily chọn một row.
- [ ] Parent Customer ACTIVE và valid-time được áp đúng as-of business; source readiness CLOSED khi kết luận orphan.
- [ ] Order CONFIRMED population được canonicalize, có coverage cho unresolved duplicates.
- [ ] Order amount parsed và amount>0 là **hai quy tắc riêng**.
- [ ] Amount currency được kiểm trước SUM; không cộng USD vào VND mà không có approved FX semantics.
- [ ] Payment order reference dùng `LEFT JOIN/NOT EXISTS` không làm rơi orphan rows.
- [ ] Payment SUCCESS trên DRAFT/CANCELLED được kiểm status consistency.
- [ ] Payment FAILED/REFUNDED không tự cộng vào SUCCESS revenue.
- [ ] Split payments hợp lệ không bị gọi duplicate chỉ vì một Order có nhiều payments.
- [ ] Same payment ID/payload/version có idempotency handling; conflicting duplicate có conflict finding.
- [ ] Chuẩn hóa event-time sang `Instant/TIMESTAMPTZ`, so SLA bằng khoảng thời gian, không so chuỗi.
- [ ] Check Customer-before-Order và Payment-after-Order chỉ khi timestamps/reference đủ evidence.
- [ ] `PASS/FAIL/NOT_EVALUATED/UNKNOWN/NOT_APPLICABLE/CHECK_ERROR` được phân biệt.
- [ ] Không có LEFT JOIN fan-out làm nhân affected entities hoặc tổng amount.
- [ ] Reconciliation chỉ được tính trong scope đã định nghĩa; amount matched không là global quality PASS.
- [ ] External ledger/identity authority cần để chấm accuracy; self-consistency không đủ.

### 32.4. PostgreSQL và Java 17

- [ ] Chạy SQL theo thứ tự các phần 13–24 trong **cùng session test**, không dùng câu cast raw hàng loạt chưa parse.
- [ ] TEMP raw tables bảo toàn original values, source row IDs và snapshot refs.
- [ ] Typed views chỉ cast trường đã có parse evidence; mọi parse/error ledger phải đúng generation.
- [ ] Canonical Order/Payment chỉ cho keys có một payload variant được xác minh.
- [ ] Customer CU007 giữ hai rows cho tới khi steward giải identity.
- [ ] SQL aggregate theo logical payment ID trước join Order; không dùng `SUM(DISTINCT amount)` để dedupe.
- [ ] SQL có explicit denominators, `NULLIF` cho zero denominators, và missing coverage state.
- [ ] Java 17 phân biệt `NumberFormatException` do conversion với typed-domain failure.
- [ ] Java `OffsetDateTime/Instant` không tự gán timezone cho nguồn thiếu offset.
- [ ] Java có typed key/record và duplicate conflict guard, không ép unmatched references thành PASS.
- [ ] Số liệu Java–SQL được đối chiếu **theo từng key/reason và snapshot/policy**, không chỉ cùng tổng.
- [ ] Golden assertions trên synthetic fixture có expected outputs đã tính, không dùng làm target production.

### 32.5. Cải tiến, khắc phục và công bố

- [ ] Mỗi finding có `entity_key, rule_id, reason_code, source/ref snapshot, policy_version, evidence_ref`.
- [ ] Một affected logical entity có nhiều findings nhưng chỉ đếm một lần khi báo entity impact.
- [ ] Metric vừa có **tỷ lệ/độ tin cậy** vừa có **evaluation coverage/unknown**.
- [ ] Critical missing checks hoặc unresolved duplicates có HOLD/PROVISIONAL theo policy, không bỏ qua.
- [ ] Runbook nêu owner, severity, triage queries, containment, remediation, re-evaluation và close criteria.
- [ ] Quarantine giữ raw, correction có approval và source version, replay idempotent.
- [ ] Late Payment/after-close correction có publication generation mới và restatement policy.
- [ ] Refund/chargeback không bị xem tự động là payment âm hợp lệ trong bất kỳ feed nào.
- [ ] Downstream consumer ACK/reconciliation được kiểm trước khi đóng incident có side effects.
- [ ] Report ghi rõ **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** theo từng dimension, không dùng một chỉ số tổng vô danh.
- [ ] Dùng golden tests, tabletop/fault injection và post-incident review để cập nhật quy tắc/phòng ngừa.
- [ ] Khi đổi ngưỡng, baseline hoặc status policy, phải có change-control/version và so dữ liệu theo cùng semantics.

### 32.6. Năm câu hỏi cuối khi báo cáo chất lượng toàn chuỗi

1. **Đã nhận đủ nguồn chưa?** Nếu Customer/Order/Payment snapshot chưa CLOSED, những negative findings nào chưa thể kết luận?
2. **Đang đếm đơn vị nào?** Physical row, logical entity, Payment delivery, rule finding hay affected Order?
3. **Lỗi nằm ở tầng nào?** Thiếu dữ liệu, parse sai, business value sai, reference chưa khớp, temporal inconsistency hay checker thất bại?
4. **Đã đối soát đúng tiền và thời điểm chưa?** Payment SUCCESS, refund, duplicate, split, late, currency và authority được xử lý đúng policy chưa?
5. **Kết quả có thể tái lập và hành động an toàn không?** Có source/ref/policy version, evidence, owner, approved correction, re-evaluation và consumer ACK không?

Một báo cáo không trả lời được những câu hỏi này nên được ghi **PROVISIONAL/INCOMPLETE** thay vì dùng chữ **CERTIFIED**.

## 33. Tổng kết: khảo sát ba bảng là một bài toán bằng chứng xuyên hệ thống

1. **Profiling phải bắt đầu từ raw và grain:** bộ chính có **12 Customer, 18 Order và 23 Payment physical rows**; không được coi 53 dòng là 53 logical business transactions.
2. **Identity uniqueness không tự giải được bằng DISTINCT:** CU007 có hai Customer rows với emails khác; cần steward xác minh, không pick một bản.
3. **Exact delivery duplicates không được nhân tiền:** ORD014 hai physical rows và PAY014 hai physical deliveries; JOIN raw có thể tạo **4 dòng/600.000 VND giả** thay vì **1 logical paid signal 150.000 VND**.
4. **Completeness và referential integrity là hai chiều riêng:** ORD006 missing child key, ORD005 orphan CU999; hai loại cần nguồn sửa khác nhau.
5. **Parent exists không bảo đảm active/as-of:** ORD004 có parent INACTIVE; ORD015 Customer tạo sau Order; ORD016 chronology chưa kiểm được vì Customer timestamp invalid.
6. **Parse success không là business validity:** `-500` và `0` chuyển được nhưng vi phạm amount>0; `12x00` và ngày 30/2 thì chưa chuyển được.
7. **Currency là một phần của semantics:** ORD010/PAY011 dùng USD không được cộng vào VND report, dù numeric values đều parse được.
8. **Không gộp SUCCESS, FAILED và REFUNDED:** Payment raw có **20 SUCCESS, 2 FAILED, 1 REFUNDED**; sau xác minh duplicate PAY014, chỉ **19 logical SUCCESS**.
9. **Một Order có nhiều Payment là bình thường:** ORD002 trả hai lần 100.000 và 150.000 trong SLA; split payment không phải duplicate.
10. **Thanh toán muộn phải ghi tách:** PAY020 thêm 40.000 VND vào ORD002 ngày hôm sau, làm paid signal current 290.000 và lệch +40.000 so gross; cần settlement/correction evidence.
11. **Payment orphan không được biến mất do INNER JOIN:** PAY018→ORD999 và PAY017 SUCCESS trên DRAFT ORD017 cần xử lý riêng.
12. **Timeliness cần typed event times và applicability:** từ 19 logical SUCCESS, **15 PASS SLA, 1 LATE, 2 NOT_EVALUATED, 1 NOT_APPLICABLE**, cùng 3 non-SUCCESS không áp dụng.
13. **Relationship PASS có scope giới hạn:** trong 15 logical CONFIRMED Orders, **8 PASS relationship**, 7 khác; trong đó 2 chronology chưa đánh giá được.
14. **Amount reconciliation không là global quality:** trong 11 amount-reconcilable Orders, **10 matched, 1 above gross**; một Order matched vẫn có thể sai Customer/time/status.
15. **Tổng tiền cần provenance:** 11 Orders có gross1.109.000 VND và paid-source signal1.149.000 VND; toàn bộ positive SUCCESS VND signal nguồn là 1.321.000 VND, không phải automatically settled bank revenue.
16. **Tử số và mẫu số khác nhau tạo insight khác nhau:** business FAIL among evaluated, known PASS across raw và required-rule coverage không thay thế nhau.
17. **Data quality gồm sáu chiều bổ trợ:** completeness, validity, accuracy, consistency, uniqueness, timeliness, cùng referential integrity, drift, monitoring và source readiness.
18. **Không đếm chồng:** một Order có thể vướng nhiều rule findings; số affected logical entities phải dùng union keys, không cộng số findings.
19. **SQL PostgreSQL** giúp profiling, anti-join, canonicalization, aggregation, temporal checks và evidence ledger; phải có snapshot/policy semantics.
20. **Java 17** giúp xây typed parsers, immutable model, duplicate guards và rule outcomes; kết quả in-memory chưa là production-grade pipeline.
21. **Dữ liệu nguồn tự nhất quán chưa chứng minh accuracy**: cần PSP/bank ledger, CRM/MDM authority và nguồn giá/contract đúng thời điểm.
22. **Correction/replay không được xóa lịch sử:** sửa lỗi phải có owner, approval, version, old/new evaluation và downstream reconciliation.
23. **Monitoring tốt phát hiện cả phép kiểm chưa chạy**, nguồn chưa đầy đủ và publication stale; dashboard “0 FAIL” không đồng nghĩa “mọi rule PASS”.
24. **Bài tập SHOP_B** kiểm lại cùng nguyên lý trên một fixture độc lập: distinct keys khác physical rows, missing/orphan khác nhau, paid-late không được nhập vào báo cáo cũ không dấu vết.
25. Mục tiêu của **DATA_QUALITY** là tạo khả năng giải thích và sửa lỗi **có bằng chứng**, không chỉ làm cho các truy vấn chạy thành công hoặc dashboard chuyển màu xanh.

**Tự kiểm tra cuối bài:** *“Nếu Customer có định danh trùng, Order bị nhân bản, Payment trả làm nhiều đợt, một khoản phát sinh sau cutoff và một nguồn tham chiếu chưa đủ, tôi có thể công bố bao nhiêu Order và bao nhiêu VND đã được xác minh — kèm đúng phạm vi, thời điểm, nguồn sự thật và các kết quả chưa đánh giá — mà không tự tạo ra tiền, xóa bằng chứng hay kết luận quá mức không?”*

Khi trả lời được bằng **data profiling, rule catalog, PostgreSQL, Java 17, sổ findings, reconciliation và versioned remediation**, người học đã nắm được cách khảo sát một chuỗi dữ liệu **khách hàng – đơn hàng – thanh toán có lỗi** một cách có hệ thống, kiểm toán được và có thể chuyển thành hành động cải tiến.
